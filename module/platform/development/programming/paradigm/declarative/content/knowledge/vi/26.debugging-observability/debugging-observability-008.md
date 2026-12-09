# Ghi nhận phiên bản đặc tả, dữ liệu và môi trường để tái hiện

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích vì sao muốn tái hiện một lỗi của hệ thống khai báo cần lưu cả đặc tả, dữ liệu và môi trường thực thi.
- Phân biệt phiên bản nội dung với phiên bản schema, runtime, dependency và execution plan.
- Xác định những thông tin cần ghi nhận cho một lần chạy query, DSL, stream pipeline hoặc desired-state reconciler.
- Tạo reproduction bundle có định danh, timestamp, cấu hình hiệu lực, data snapshot và dấu vết thực thi.
- Phân biệt exact replay, semantic replay và approximate replay.
- Dùng hash và immutable artifact reference để xác định đúng đầu vào.
- Kết hợp log, metric và distributed trace để lần theo một execution.
- Bảo vệ dữ liệu nhạy cảm khi lưu fixture và chia sẻ reproduction bundle.
- Replay một execution an toàn khi hệ thống có side effect.
- Xây dựng quy trình thu thập bằng chứng để lỗi có thể tái hiện trên máy khác và trong CI.

## 1. Vì sao cần ghi nhận đặc tả, dữ liệu và môi trường?

Một chương trình khai báo mô tả kết quả, điều kiện hoặc trạng thái mong muốn. Engine diễn giải mô tả đó trên dữ liệu và môi trường cụ thể. Khi kết quả sai, chỉ lưu thông báo lỗi thường không đủ để tìm nguyên nhân.

Ví dụ một query trả về tổng doanh thu thấp hơn mong đợi. Nguyên nhân có thể nằm ở nhiều lớp:

- Đặc tả query đã thay đổi giữa hai lần chạy.
- Schema đổi kiểu hoặc đổi ý nghĩa một field.
- Một số payment chưa được commit tại thời điểm đọc.
- Query dùng timezone khác để xác định ngày.
- Optimizer chọn execution plan khác sau khi statistics thay đổi.
- Một filter phụ thuộc feature flag hoặc tenant context.
- Một event bị trễ, duplicate hoặc xử lý từ offset khác.
- Runtime hoặc database version có semantics khác.

Nếu chỉ lưu query text và stack trace, ta có thể không biết lần chạy lỗi đã dùng dữ liệu nào, cấu hình nào hoặc phiên bản engine nào.

Muốn tái hiện đáng tin cậy, cần ghi lại **đầu vào có ảnh hưởng đến kết quả**, cùng phiên bản các thành phần diễn giải đầu vào đó.

~~~text
                 Reproduction context
                         |
       +-----------------+-----------------+
       |                 |                 |
       v                 v                 v
  Specification       Data state       Environment
       |                 |                 |
       +-----------------+-----------------+
                         |
                         v
                    Execution
                         |
             +-----------+-----------+
             |                       |
             v                       v
          Result                 Observability
                              logs / metrics / traces
~~~

### 1.1. Một lần chạy có nhiều lớp đầu vào

Có thể mô hình hóa kết quả:

~~~text
Result = Execute(
    specification,
    data snapshot,
    effective configuration,
    runtime and dependencies,
    clock and time zone,
    execution plan,
    external service responses
)
~~~

Không phải mọi hệ thống đều cần lưu toàn bộ thành phần này cho mọi lần chạy. Nhưng khi một yếu tố có thể thay đổi semantics hoặc kết quả, cần có cách xác định chính xác giá trị đã dùng.

### 1.2. Reproduction là khả năng dựng lại bối cảnh

Tái hiện không chỉ là chạy lại cùng câu lệnh. Một reproduction tốt phải trả lời:

- Đặc tả nào đã được thực thi?
- Dữ liệu nào đã được đọc?
- Cấu hình hiệu lực là gì?
- Runtime và dependency ở phiên bản nào?
- Clock và timezone đang ở trạng thái nào?
- Engine đã chọn plan hoặc chiến lược thực thi nào?
- Những dependency bên ngoài trả response gì?
- Output và side effect quan sát được là gì?

Câu trả lời càng đầy đủ, phạm vi tìm nguyên nhân càng hẹp.

## 2. Phân biệt các loại phiên bản

Không nên gom mọi thông tin vào một trường version chung. Mỗi lớp có vòng đời và ý nghĩa riêng.

| Lớp | Ví dụ | Điều cần xác định |
|---|---|---|
| Specification | SQL, DSL, rule, desired-state document | Nội dung và phiên bản logic |
| Schema | JSON Schema, database schema, event schema | Cách diễn giải dữ liệu |
| Application | Service build, commit SHA | Mã thực thi |
| Engine | Query engine, rule engine, reconciler | Semantics và thuật toán |
| Runtime | Java, JVM, operating system | Nền tảng thực thi |
| Dependency | Driver, library, plugin | Hành vi thành phần phụ thuộc |
| Configuration | Timeout, feature flag, timezone | Giá trị hiệu lực lúc chạy |
| Data | Snapshot, fixture, source offset | Tập dữ liệu được quan sát |
| Execution plan | Query plan, DAG, workflow graph | Cách engine thực thi |
| External contract | API version, provider response | Dữ liệu và hành vi bên ngoài |

Một query text không đổi nhưng database schema hoặc collation thay đổi vẫn có thể trả kết quả khác. Một DSL file không đổi nhưng semantics của function được nâng version cũng có thể thay đổi ý nghĩa.

### 2.1. Content version và semantic version

Content version định danh nội dung được lưu, ví dụ revision của một policy file.

Semantic version mô tả mức tương thích của hành vi hoặc contract. Hai nội dung khác nhau có thể tương đương về semantics; ngược lại, cùng source text có thể chạy khác khi function implementation hoặc engine semantics thay đổi.

Do đó, reproduction bundle nên ghi cả định danh nội dung và phiên bản thành phần diễn giải.

### 2.2. Hash không thay thế artifact

Hash giúp kiểm tra hai nội dung có giống nhau hay không, nhưng không tự cung cấp nội dung để tái hiện.

Một hash như SHA-256 của query hoặc configuration chỉ hữu ích nếu artifact tương ứng vẫn có thể truy xuất từ version control, artifact store hoặc immutable registry.

Nên lưu cả:

- Artifact reference bất biến.
- Content hash.
- Schema/version tương ứng.
- Nguồn lưu trữ và quyền truy cập.

Không dùng tên file hoặc branch hiện tại làm định danh duy nhất vì nội dung ở đó có thể bị thay đổi.

## 3. Ghi nhận phiên bản đặc tả

Đặc tả có thể là SQL, DSL, rule set, Java Stream pipeline được cấu hình, JSON/YAML configuration hoặc desired-state document.

### 3.1. Nội dung gốc và dạng chuẩn hóa

Nên giữ source artifact gốc để người phát triển có thể đọc đúng nội dung đã chạy.

Có thể bổ sung dạng chuẩn hóa:

- SQL đã format và parameter schema.
- DSL đã parse thành normalized AST.
- Configuration sau khi merge default và override.
- Rule set sau khi resolve import hoặc reference.

Dạng chuẩn hóa hữu ích để so sánh và chẩn đoán, nhưng không thay thế source gốc nếu comment, source location hoặc thứ tự khai báo có ý nghĩa với tooling.

### 3.2. Ghi nhận content hash

Hash có thể phát hiện artifact bị thay đổi:

~~~text
specification:
  artifact: policies/discount-rule@revision-42
  sha256: 8c...f1
  languageVersion: 3
~~~

Đây là ví dụ cấu trúc; giá trị hash phải được tính từ bytes theo quy tắc canonicalization đã định nghĩa.

Cần thống nhất:

- Hash bytes gốc hay canonical representation?
- Encoding là UTF-8 hay encoding khác?
- Line ending có được chuẩn hóa không?
- Có loại bỏ comment hoặc whitespace không?
- Tham chiếu import được hash riêng hay nằm trong bundle?

Nếu canonicalization không rõ, hai hệ thống có thể tính hash khác nhau cho nội dung có cùng semantics.

### 3.3. Ghi nhận dependency của đặc tả

Một DSL có thể tham chiếu function, schema hoặc module khác:

~~~text
rule: discount-policy
imports:
  - customer-functions@2.4
  - money-types@1.8
schema:
  - order-schema@7
~~~

Nếu chỉ lưu file rule mà không lưu version dependency, replay có thể gọi implementation khác.

Với query, dependency có thể là view, stored procedure, UDF, collation hoặc schema. Với desired state, dependency có thể là CRD/API version, controller version và policy admission.

### 3.4. Ghi nhận parameter riêng khỏi source

Không nên nhúng mọi giá trị runtime vào source text. Lưu parameter có kiểu và giá trị theo chính sách bảo mật:

~~~json
{
  "parameters": {
    "tenantId": {
      "type": "TEXT",
      "valueRef": "protected-fixture/tenant-17"
    },
    "minimumTotal": {
      "type": "DECIMAL",
      "value": "1000.00"
    }
  }
}
~~~

Giá trị định danh hoặc bí mật có thể dùng reference tới fixture được kiểm soát quyền. Khi đó cần bảo đảm reference vẫn tồn tại và không trỏ tới dữ liệu đã thay đổi.

## 4. Ghi nhận schema và data contract

Cùng một payload có thể được diễn giải khác nhau nếu schema đổi.

Ví dụ field amount từng là integer theo đơn vị đồng, sau đó đổi thành decimal theo đơn vị tiền lớn. Source query không đổi nhưng kết quả có thể sai hệ số nếu consumer không biết schema version.

Nên ghi nhận:

- Schema identifier và version.
- Compatibility mode.
- Data type và precision.
- Nullability.
- Default value.
- Enum version.
- Timezone và timestamp semantics.
- Field mapping hoặc transformation version.

### 4.1. Schema version không đồng nghĩa data snapshot

Schema nói dữ liệu có cấu trúc và ý nghĩa nào. Snapshot nói dữ liệu cụ thể nào được dùng.

Để tái hiện một lỗi dữ liệu, cần cả hai. Cùng snapshot với schema khác có thể tạo kết quả khác; cùng schema với snapshot khác cũng vậy.

### 4.2. Schema registry và event source

Với event stream, lưu:

- Event type.
- Schema ID/version.
- Producer version.
- Partition và offset.
- Event timestamp.
- Ingestion timestamp nếu có.
- Event ID hoặc idempotency key.

Điều này giúp xác định message nào đã đi vào pipeline và consumer đã diễn giải message theo contract nào.

## 5. Ghi nhận đúng dữ liệu đã được đọc

Dữ liệu nguồn thường thay đổi. Muốn replay cần biết lần chạy đã nhìn thấy trạng thái nào.

Có nhiều cách định danh data state tùy hệ thống:

- Database snapshot hoặc transaction snapshot.
- Backup/restore point.
- Dataset fixture có version.
- Object storage version ID.
- Event log offset range.
- CDC checkpoint.
- Table partition và ingestion batch ID.
- Immutable file manifest.

Không phải nguồn nào cũng hỗ trợ snapshot bất biến. Khi không thể giữ nguyên dữ liệu, cần ghi rõ mức tái hiện có thể đạt được.

### 5.1. Database snapshot

Một query có thể đọc nhiều bảng trong transaction. Nếu các lần đọc không cùng snapshot, kết quả có thể phản ánh trạng thái ghép từ nhiều thời điểm.

Reproduction record nên ghi:

- Database engine và version.
- Database/schema identifier.
- Transaction isolation level.
- Snapshot hoặc transaction timestamp nếu engine cung cấp.
- Migration/schema version.
- Query parameters.
- Read replica hoặc endpoint đã dùng nếu điều đó ảnh hưởng dữ liệu.
- Những table/view liên quan.

Snapshot identifier chỉ có ý nghĩa theo cơ chế cụ thể của database. Không nên giả định một timestamp tùy ý đủ để khôi phục snapshot.

### 5.2. Fixture có version

Với test hoặc bug report, có thể tạo fixture nhỏ đại diện:

~~~text
fixture:
  id: paid-orders-edge-case-04
  revision: 3
  contentHash: sha256:...
  schema: order-schema@7
  records: 12
~~~

Fixture cần giữ quan hệ khóa ngoại, duplicate, null và timestamp quan trọng. Nếu fixture được sửa, tăng revision hoặc tạo artifact mới; không âm thầm thay nội dung của một fixture đã dùng trong regression.

### 5.3. Không sao chép tùy tiện dữ liệu production

Dữ liệu production có thể chứa thông tin cá nhân, bí mật hoặc dữ liệu bị giới hạn quyền truy cập.

Các lựa chọn an toàn hơn:

- Synthetic data tạo từ schema.
- Fixture đã khử nhận dạng có kiểm soát.
- Snapshot chỉ chứa các field tối thiểu.
- Reference tới secure artifact store với quyền hạn và thời hạn.
- Hash hoặc thống kê khi không cần lưu giá trị gốc.

Khử nhận dạng cần giữ những đặc tính liên quan tới lỗi, chẳng hạn phân phối, quan hệ, độ dài và pattern. Nếu biến đổi làm mất điều kiện gây lỗi, fixture sẽ không còn hữu ích.

## 6. Ghi nhận nguồn stream và offset

Với stream processing, timestamp đơn lẻ không đủ để xác định input đã tiêu thụ. Cần biết vị trí trong log hoặc nguồn phát.

Ví dụ:

~~~yaml
source:
  topic: payments
  partitions:
    "0":
      startOffset: 1200
      endOffset: 1450
    "1":
      startOffset: 800
      endOffset: 940
  eventSchema: payment-event@5
  watermarkPolicy: bounded-out-of-orderness-30s
~~~

Offset range cần được diễn giải theo semantics của source connector, bao gồm end offset inclusive hay exclusive và checkpoint đã commit hay chưa.

### 6.1. Offset và event time là hai chiều khác nhau

Offset xác định vị trí message trong log. Event time xác định lúc nghiệp vụ xảy ra.

Replay cùng offset range có thể tạo cùng tập message, nhưng kết quả vẫn có thể khác nếu:

- Watermark policy thay đổi.
- Processing-time timer thay đổi.
- External lookup trả dữ liệu khác.
- Deduplication state không được khôi phục.
- Schema hoặc function implementation đổi.

Vì vậy, cần ghi cả offset và event-time policy.

### 6.2. Ghi nhận checkpoint

Một checkpoint có thể chứa:

- Source offsets.
- Operator state.
- Watermark.
- Timer state.
- Sink transaction metadata.
- Runtime/operator version.

Nếu replay từ đầu mà không khôi phục state, kết quả có thể khác replay từ checkpoint. Reproduction record cần nói rõ điểm bắt đầu.

## 7. Ghi nhận môi trường thực thi

Môi trường gồm runtime, hệ điều hành, dependency, database driver, engine plugin và cấu hình.

Ví dụ:

~~~yaml
runtime:
  applicationBuild: "service-2026.12.09+8f31c2"
  javaVersion: "21.0.x"
  os: "linux-amd64"
  engine: "query-engine-4.2.1"
  databaseDriver: "jdbc-driver-9.1"
  locale: "en-US"
  timeZone: "UTC"
~~~

Giá trị trong ví dụ chỉ minh họa cấu trúc. Một reproduction bundle thực tế phải lấy từ runtime đã chạy, không điền theo cấu hình mong muốn.

### 7.1. Ghi nhận build identity

Nên lưu:

- Git commit hoặc immutable build ID.
- Container image digest.
- Build tool và dependency lock.
- Compiler/runtime version.
- Plugin/module versions.
- Feature flags.
- Migration version.

Tag container có thể bị trỏ sang image khác. Digest là định danh tốt hơn cho image bất biến.

### 7.2. Ghi nhận cấu hình hiệu lực

Cấu hình được tạo từ nhiều nguồn: default, file, environment variable, command line, remote config hoặc feature flag service.

Chỉ lưu file cấu hình gốc có thể chưa đủ. Cần lưu **effective configuration** sau khi merge, hoặc một bản manifest thể hiện nguồn và precedence của từng giá trị.

~~~yaml
effectiveConfig:
  timeoutMs:
    value: 5000
    source: environment
  maxRows:
    value: 10000
    source: application-default
  newPlanner:
    value: false
    source: feature-flag
~~~

Không lưu secret trực tiếp. Dùng secret reference/version hoặc một fingerprint an toàn để biết credential version nào được dùng mà không lộ giá trị.

### 7.3. Ghi nhận timezone, locale và encoding

Các default này thường đến từ máy chạy và có thể khác giữa local, CI và production.

Ghi nhận:

- ZoneId.
- Locale.
- Charset mặc định nếu code phụ thuộc nó.
- Calendar hoặc tzdb version nếu lịch có ảnh hưởng.
- Decimal/rounding policy.
- Collation nếu query phụ thuộc so sánh chuỗi.

Tốt hơn là code khai báo rõ các giá trị cần thiết thay vì dựa vào default runtime.

## 8. Ghi nhận clock và randomness

Thời gian và random có thể làm kết quả khác nhau dù source và data giống nhau.

### 8.1. Clock

Với một execution, ghi:

- Instant bắt đầu.
- Instant kết thúc.
- Clock source.
- Timezone dùng cho lịch nghiệp vụ.
- Virtual clock hoặc timer schedule nếu test.
- Event-time watermark nếu xử lý stream.

Một timestamp bắt đầu/kết thúc không thay thế được clock sequence nếu chương trình gọi clock nhiều lần và kết quả phụ thuộc thứ tự các lần gọi. Với test cần tái hiện chính xác, dùng fixed hoặc controllable clock và ghi lại lịch tiến thời gian.

### 8.2. Random seed

Nếu execution dùng random để sampling, jitter, phân phối dữ liệu hoặc chọn nhánh, lưu seed và thuật toán random generator.

Seed giống nhau chỉ bảo đảm cùng chuỗi random nếu:

- Cùng thuật toán và phiên bản generator.
- Cùng thứ tự lời gọi.
- Cùng cách chia luồng/thread.
- Không có nguồn randomness khác.

Parallel execution có thể tiêu thụ random theo thứ tự khác. Khi đó cần ghi strategy hoặc stream partition seed, không chỉ một con số seed.

### 8.3. ID và thứ tự không xác định

UUID ngẫu nhiên, hash iteration order hoặc concurrent scheduling có thể làm output khác giữa hai lần chạy.

Cần phân biệt:

- Giá trị thực sự thuộc semantics.
- Giá trị chỉ phục vụ tracing.
- Thứ tự không được contract bảo đảm.

Nếu thứ tự không quan trọng, so sánh kết quả theo set/multiset phù hợp. Không ép engine tạo thứ tự giả chỉ để test pass nếu contract không yêu cầu.

## 9. Ghi nhận execution plan

Đặc tả khai báo không quy định toàn bộ cách thực thi. Engine có thể chọn plan khác theo statistics, index, configuration hoặc version.

Với query engine, ghi nhận:

- Logical plan.
- Physical plan nếu có.
- Optimizer version.
- Statistics hoặc catalog version liên quan.
- Index và schema metadata.
- Estimated/actual row counts khi có.
- Operator metrics như scan, join, sort, spill.
- Query fingerprint.

Với DSL engine, có thể lưu:

- Parsed AST hoặc normalized AST.
- Semantic model.
- Function registry version.
- Compiled/interpreted mode.
- Plan hash.

Với desired-state reconciler, có thể lưu:

- Desired revision.
- Observed generation/resource version.
- Dependency state.
- Reconciliation diff hoặc action plan.
- Controller build và policy version.

### 9.1. Plan khác nhau không luôn là lỗi

Hai physical plan có thể khác nhưng vẫn cho kết quả tương đương. Optimizer được phép chọn cách thực thi khác để giảm chi phí.

Khi tái hiện lỗi correctness, so sánh semantics và dữ liệu. Khi tái hiện lỗi performance, execution plan, statistics và runtime trở nên quan trọng hơn.

### 9.2. Plan capture có chi phí

Không nhất thiết lưu plan đầy đủ cho mọi lần chạy. Có thể:

- Lưu query fingerprint và plan hash cho mọi execution.
- Lưu full plan khi có sampling hoặc lỗi.
- Lưu plan và operator metrics khi latency vượt ngưỡng.
- Giới hạn kích thước artifact.
- Redact literal hoặc tên field nhạy cảm.

Cần bảo đảm việc capture không làm thay đổi đáng kể latency hoặc lộ thông tin.

## 10. Reproduction bundle

Một reproduction bundle là tập artifact và metadata đủ để dựng lại bối cảnh một lần chạy.

Ví dụ manifest:

~~~yaml
reproduction:
  id: run-7f31a2
  createdAt: "2026-12-09T10:15:30Z"
  purpose: "Investigate incorrect paid-order total"

specification:
  artifact: "queries/paid-total@revision-42"
  sha256: "sha256:..."
  languageVersion: "sql-dialect-v3"

data:
  snapshotRef: "secure-fixtures/payments-snapshot-18"
  schemaVersion: "payment-schema@5"
  contentHash: "sha256:..."

environment:
  applicationBuild: "service@8f31c2"
  engineVersion: "query-engine@4.2.1"
  databaseVersion: "database@16.x"
  driverVersion: "jdbc@9.1"
  timeZone: "UTC"
  locale: "en-US"

execution:
  startedAt: "2026-12-09T10:15:00Z"
  clockMode: "fixed"
  randomSeed: 41821
  planHash: "sha256:..."
  isolationLevel: "REPEATABLE_READ"

observability:
  traceId: "4bf92f..."
  correlationId: "incident-2031"
  logArtifact: "artifacts/logs/run-7f31a2"
~~~

Đây là ví dụ minh họa. Bundle thực tế cần theo schema có version, validation và quyền truy cập. Không đưa secret, token hoặc dữ liệu nhạy cảm trực tiếp vào manifest.

### 10.1. Manifest không phải toàn bộ dữ liệu

Manifest thường chứa reference tới artifact:

- Source specification.
- Fixture hoặc snapshot.
- Runtime image.
- Execution plan.
- Log và trace.
- External response recording.

Mỗi reference cần có retention policy. Một manifest trỏ tới file đã bị xóa không thể giúp tái hiện.

### 10.2. Bundle cần bất biến

Khi bundle đã được tạo cho một incident, không sửa nội dung tại cùng ID. Nếu bổ sung artifact hoặc sửa fixture, tạo revision mới và giữ quan hệ với bundle gốc.

Điều này giúp người khác biết chính xác bằng chứng nào đã được dùng để đưa ra kết luận.

## 11. Ba mức độ tái hiện

Không phải lỗi nào cũng có thể replay chính xác trên máy khác. Có thể phân biệt ba mức:

### 11.1. Exact replay

Exact replay cố gắng khôi phục đúng:

- Source và dependency.
- Data snapshot.
- Configuration.
- Runtime.
- Clock và random.
- Source offsets/checkpoint.
- External responses.
- Execution mode.

Mục tiêu là tái tạo cùng hành vi quan sát được. Đây là mức khó nhất, nhất là với hệ thống distributed hoặc side effect bên ngoài.

### 11.2. Semantic replay

Semantic replay giữ nguyên ý nghĩa đầu vào và contract nhưng cho phép runtime hoặc physical plan khác.

Ví dụ query chạy trên database version mới có plan khác, nhưng test xác minh result multiset và semantics vẫn giống.

Mức này phù hợp để xác minh correctness, compatibility hoặc regression của logic.

### 11.3. Approximate replay

Approximate replay dùng dữ liệu hoặc môi trường đại diện khi không thể khôi phục chính xác bản gốc.

Ví dụ dùng synthetic fixture giữ phân phối và quan hệ dữ liệu để tái hiện memory pressure. Kết quả có thể không giống từng byte nhưng vẫn giúp điều tra một nhóm nguyên nhân.

Phải ghi rõ đây là approximate replay để không nhầm nó với bằng chứng exact.

| Mức | Đầu vào | Mục tiêu | Giới hạn |
|---|---|---|---|
| Exact | Cùng artifact và state | Tái tạo hành vi ban đầu | Khó với dependency động |
| Semantic | Cùng semantics và contract | Kiểm tra kết quả tương đương | Plan/runtime có thể khác |
| Approximate | Dữ liệu/môi trường đại diện | Tái tạo đặc tính hoặc lỗi tương tự | Không chứng minh output giống hệt |

## 12. Log, metric và trace hỗ trợ tái hiện thế nào?

Ba tín hiệu observability trả lời những câu hỏi khác nhau.

- Log ghi lại sự kiện và chi tiết tại một thời điểm.
- Metric đo xu hướng và số liệu tổng hợp theo thời gian.
- Trace nối các bước của một request hoặc workflow qua nhiều service.

Chúng cần được liên kết bằng execution ID, trace ID, correlation ID hoặc domain identifier đã được kiểm soát.

### 12.1. Structured logging

Log có cấu trúc giúp tìm kiếm và nhóm theo trường:

~~~json
{
  "timestamp": "2026-12-09T10:15:30Z",
  "level": "ERROR",
  "event": "query_execution_failed",
  "executionId": "run-7f31a2",
  "traceId": "4bf92f...",
  "specRevision": "revision-42",
  "dataSnapshot": "payments-snapshot-18",
  "engineVersion": "4.2.1",
  "errorCode": "TYPE_MISMATCH"
}
~~~

Không cần log toàn bộ query parameter hoặc payload nếu chúng chứa dữ liệu nhạy cảm. Có thể log type, field path, hash hoặc protected reference.

### 12.2. Metrics

Metrics giúp phát hiện pattern:

- Error rate theo engine version.
- Latency theo query fingerprint.
- Số lần retry.
- Cache hit/miss.
- Rows scanned và rows returned.
- Watermark lag.
- Reconciliation drift.
- Plan change rate.
- Số lần timeout hoặc spill.

Không dùng user ID, raw SQL hoặc execution ID có cardinality cao làm metric label tùy tiện. Những giá trị đó phù hợp hơn với log hoặc trace attribute có sampling và retention phù hợp.

### 12.3. Distributed tracing

Một trace có thể cho thấy:

~~~text
API request
    |
    v
Parse specification
    |
    v
Resolve schema
    |
    v
Build execution plan
    |
    v
Read database snapshot
    |
    v
Execute operators
    |
    v
Write result
~~~

Mỗi span nên ghi thông tin vừa đủ: component, operation, version, duration, status và reference tới reproduction bundle.

Trace giúp xác định chậm hoặc lỗi ở đâu. Nó không tự lưu đầy đủ dữ liệu để replay; cần liên kết tới snapshot, spec và configuration artifact.

### 12.4. Correlation ID và execution ID

Correlation ID liên kết các log hoặc message của một workflow nghiệp vụ. Execution ID định danh một lần chạy cụ thể.

Một workflow có thể có nhiều execution do retry hoặc reconciliation. Không nên dùng một ID chung cho tất cả lần chạy nếu cần phân biệt input và output từng lần.

## 13. Debugging theo lớp

Khi một execution cho kết quả sai, điều tra theo thứ tự giúp khoanh vùng:

1. **Input identity**: có đúng spec revision, parameter và schema không?
2. **Data identity**: snapshot, offset hoặc fixture có đúng không?
3. **Environment**: build, engine, dependency, timezone và config nào đã được dùng?
4. **Semantic analysis**: parser/type checker/validator diễn giải expression ra sao?
5. **Execution plan**: optimizer chọn plan nào, có thay đổi so với lần chạy tốt không?
6. **Runtime state**: operator state, cache, watermark hoặc checkpoint có đúng không?
7. **External dependency**: API hoặc service trả dữ liệu gì?
8. **Side effect**: transaction, retry hoặc sink có thực hiện lặp không?

### 13.1. So sánh lần chạy tốt và lần chạy lỗi

Tạo bảng diff giữa hai reproduction bundle:

| Thành phần | Lần chạy tốt | Lần chạy lỗi |
|---|---|---|
| Spec hash | A | A |
| Schema version | 5 | 5 |
| Data snapshot | S18 | S19 |
| Engine version | 4.2.0 | 4.2.1 |
| Time zone | UTC | UTC |
| Feature flag | false | true |
| Plan hash | P10 | P12 |

Trong ví dụ, có nhiều yếu tố thay đổi cùng lúc. Không thể kết luận engine version là nguyên nhân nếu chưa cô lập data snapshot và feature flag.

Dùng reproduction bundle để chạy các thí nghiệm thay đổi từng yếu tố hoặc theo thiết kế experiment có kiểm soát.

### 13.2. Bisection và controlled experiment

Nếu có lịch sử artifact, có thể chạy lại cùng fixture với các revision khác nhau để tìm thay đổi đầu tiên làm lỗi xuất hiện.

Giữ cố định:

- Data fixture.
- Clock.
- Configuration.
- Runtime khi có thể.
- External response.

Sau đó thay từng yếu tố có chủ đích. Cách này giảm nguy cơ nhầm tương quan với nguyên nhân.

## 14. Tái hiện lỗi của từng loại engine

### 14.1. SQL và query engine

Ghi:

- Query source và parameters.
- Schema/migration version.
- Database version và driver.
- Transaction isolation/snapshot.
- Statistics và index metadata quan trọng.
- Execution plan.
- Timezone, collation và session settings.

Nếu lỗi chỉ xuất hiện trên production data, tạo fixture đã khử nhận dạng hoặc snapshot có kiểm soát để giữ cardinality, null và duplicate gây lỗi.

### 14.2. Java Stream pipeline

Ghi:

- Application build và JDK.
- Source collection hoặc dataset fixture.
- Parallel/sequential mode.
- Comparator và collector implementation.
- Locale/clock nếu mapper phụ thuộc chúng.
- Random seed nếu có sampling.
- Thứ tự đầu vào khi semantics phụ thuộc encounter order.

Một Stream pipeline có side effect trong lambda có thể nhạy với parallel execution và thứ tự gọi. Khi tái hiện, ghi rõ execution mode và tránh dựa vào thứ tự không được API bảo đảm.

### 14.3. DSL và rule engine

Ghi:

- Source file và content hash.
- Language/grammar version.
- Parsed hoặc normalized AST.
- Function registry/plugin version.
- Symbol table/schema.
- Type checker diagnostics.
- Interpreter/compiler version.
- Runtime context và allowed capabilities.

Nếu parser và evaluator dùng version khác nhau, cùng source có thể được hiểu khác. Bundle cần xác định chúng như một bộ tương thích.

### 14.4. Constraint solver

Ghi:

- Variable declarations và domains.
- Constraint set và version.
- Objective function.
- Solver/version.
- Search strategy hoặc configuration.
- Random seed nếu solver dùng heuristic.
- Time limit và termination reason.
- Solution hoặc proof artifact nếu solver hỗ trợ.

Một solver dừng vì timeout không đồng nghĩa UNSAT. Reproduction cần phân biệt SAT, UNSAT, UNKNOWN, timeout và resource exhaustion.

### 14.5. Desired-state reconciler

Ghi:

- Desired spec revision.
- Actual state snapshot/resource version.
- Controller build.
- API/schema version.
- Policy và admission configuration.
- Dependency readiness.
- Reconciliation diff/action plan.
- Retry count và event trigger.

Nếu actual state tiếp tục thay đổi bởi controller khác, replay một lần chạy cũ trên cluster hiện tại không phải exact replay. Nên dùng fixture hoặc sandbox để dựng lại trạng thái tương ứng.

## 15. Replay an toàn khi có side effect

Không nên phát lại một execution production trực tiếp nếu nó có thể:

- Trừ tiền hoặc tạo giao dịch.
- Gửi email/SMS.
- Phát message ra topic thật.
- Thay đổi hạ tầng.
- Gọi API có tính phí.
- Xóa hoặc ghi đè dữ liệu.

Replay cần một chế độ an toàn.

### 15.1. Dry-run

Dry-run tạo plan hoặc dự đoán thay đổi nhưng không apply side effect.

Với desired-state controller, dry-run có thể hiển thị resource nào sẽ tạo, sửa hoặc xóa. Với query, có thể dùng EXPLAIN hoặc plan-only mode. Với workflow, có thể chạy tới effect boundary rồi thay effect handler bằng recorder.

Dry-run phải được định nghĩa rõ: có đọc dữ liệu thật không, có gọi API ngoài không, có ghi audit event không?

### 15.2. Sandbox và fake sink

Có thể chuyển output sang:

- Database riêng.
- Broker test topic.
- Mock HTTP server.
- Email sink giả.
- Resource namespace riêng.
- Effect recorder lưu action thay vì thực hiện.

Như vậy có thể kiểm tra payload và thứ tự effect mà không tác động hệ thống thật.

### 15.3. Idempotency và deduplication

Nếu cần replay side effect, sử dụng idempotency key hoặc deduplication boundary theo contract của sink.

Một execution ID mới cho replay không nên tự động làm side effect được xem là giao dịch mới nếu mục tiêu là mô phỏng cùng command. Cần giữ domain command ID hoặc tạo replay namespace riêng.

### 15.4. Replay không phải rollback

Rollback transaction database không thể thu hồi email đã gửi hoặc API bên ngoài đã thực hiện. Với workflow nhiều side effect, cần compensation hoặc saga semantics. Reproduction nên ưu tiên sandbox và recorded response.

## 16. Bảo mật và quyền truy cập của reproduction bundle

Reproduction bundle có thể chứa query, data snapshot, configuration, log, trace và metadata nội bộ. Nó cần được bảo vệ như một artifact có thể nhạy cảm.

Các nguyên tắc:

- Chỉ thu thập field cần thiết.
- Redact token, password, private key và secret.
- Khử nhận dạng PII khi tạo fixture.
- Dùng reference có quyền truy cập thay vì nhúng dữ liệu thô.
- Đặt retention và expiration.
- Audit ai tạo, đọc và tải bundle.
- Mã hóa khi lưu và truyền theo chính sách.
- Không ghi secret vào hash input hoặc log.
- Giới hạn khả năng replay trên production.
- Tách quyền đọc artifact khỏi quyền thực thi side effect.

### 16.1. Hash không phải biện pháp ẩn dữ liệu

Hash một giá trị có miền nhỏ, chẳng hạn trạng thái hoặc mã vùng, có thể bị dò bằng dictionary. Không dùng hash không khóa để thay thế cơ chế bảo vệ dữ liệu nhạy cảm.

Nếu cần xác minh mà không tiết lộ nội dung, dùng cơ chế phù hợp như keyed HMAC, access-controlled artifact hoặc token hóa theo policy.

### 16.2. Fixture đã khử nhận dạng

Khử nhận dạng cần bảo toàn những đặc tính gây lỗi:

- Cardinality.
- Duplicate.
- Null distribution.
- Quan hệ khóa.
- Kích thước chuỗi.
- Timestamp tương đối.
- Skew hoặc outlier.
- Phân phối key.

Một fixture chỉ thay tên người dùng nhưng giữ email, số điện thoại hoặc token có thể vẫn lộ dữ liệu. Cần review theo chính sách dữ liệu của tổ chức.

## 17. Kiểm thử reproduction bundle

Bundle cũng là một artifact cần test.

Có thể kiểm tra:

- Manifest schema hợp lệ.
- Mọi artifact reference đều tồn tại.
- Hash khớp bytes hoặc canonical form đã định nghĩa.
- Version dependency được resolve.
- Secret không xuất hiện trong manifest/log.
- Fixture có thể load trong sandbox.
- Clock và seed được áp dụng đúng.
- Plan/trace reference truy xuất được.
- Replay báo rõ exact, semantic hay approximate.
- Bundle hết hạn được từ chối theo policy.

### 17.1. Round-trip manifest

~~~text
manifest
   |
   v
serialize
   |
   v
stored artifact
   |
   v
deserialize
   |
   v
validate references and hashes
~~~

Nếu manifest được serialize theo JSON/YAML, kiểm tra field bắt buộc, version và unknown-field policy. Không nên để parser âm thầm bỏ field quan trọng mà không có compatibility rule.

### 17.2. Reproduction smoke test

Trong CI hoặc môi trường debug riêng, có thể chạy một tập bundle mẫu để xác minh:

- Artifact store còn truy cập được.
- Runtime image còn tồn tại.
- Fixture load thành công.
- Engine có thể parse spec.
- Kết quả khớp baseline theo semantics.
- Side effect được chuyển vào fake sink.

Đây là cách phát hiện sớm việc một bundle cũ không còn tái hiện được do artifact bị xóa hoặc dependency không còn sẵn.

## 18. Những hiểu lầm thường gặp

**"Chỉ cần lưu stack trace là đủ."** Không đúng. Stack trace không xác định spec, data snapshot, config và runtime đã tạo ra lỗi.

**"Lưu query text là tái hiện được query."** Không đủ. Cần parameters, schema, snapshot, session settings và engine context.

**"Cùng source hash nghĩa là cùng kết quả."** Không đúng. Dữ liệu, dependency, clock, config và execution plan có thể khác.

**"Lưu timestamp bắt đầu là đủ để tái hiện thời gian."** Không đủ nếu chương trình gọi clock nhiều lần hoặc dùng timer. Cần clock mode hoặc lịch thời gian có thể replay.

**"Cùng random seed luôn tạo cùng output."** Không bảo đảm nếu generator version, call order hoặc parallel scheduling khác.

**"Cùng offset range bảo đảm cùng kết quả stream."** Không đủ nếu watermark, state, schema, external lookup hoặc sink semantics khác.

**"Execution plan khác nhau nghĩa là optimizer sai."** Không đúng. Plan có thể khác nhưng vẫn tương đương về semantics.

**"Hash là đủ để lưu artifact."** Không đúng. Hash xác minh nội dung; cần artifact reference để lấy lại nội dung.

**"Có thể replay production để kiểm tra side effect."** Nguy hiểm. Replay cần dry-run, sandbox, fake sink hoặc idempotency boundary.

**"Khử nhận dạng chỉ cần xóa tên."** Không đủ. Các trường khác và quan hệ dữ liệu vẫn có thể nhận diện cá nhân.

**"Exact replay luôn khả thi."** Không phải lúc nào. Dependency bên ngoài, clock, distributed scheduling và dữ liệu đã bị xóa có thể khiến chỉ semantic hoặc approximate replay thực hiện được.

## 19. Quy trình tạo reproduction bundle

Khi một execution có kết quả sai hoặc lỗi khó tái hiện, hãy thực hiện:

1. **Định danh execution**: tạo execution ID, correlation ID và incident reference.
2. **Đóng băng đặc tả**: lưu source artifact, revision, hash và language version.
3. **Ghi schema**: lưu schema ID/version, migration và contract dependency.
4. **Định danh dữ liệu**: snapshot, fixture, object version hoặc source offset/checkpoint.
5. **Ghi cấu hình hiệu lực**: default, override, feature flag và nguồn của từng giá trị.
6. **Ghi runtime**: application build, engine, JDK/OS, driver và dependency version.
7. **Ghi thời gian**: start/end, clock mode, ZoneId, locale, watermark và timer state.
8. **Ghi randomness**: seed và generator strategy nếu có.
9. **Ghi execution plan**: AST, logical/physical plan, plan hash hoặc reconciliation diff.
10. **Liên kết observability**: trace ID, log artifact và metric window.
11. **Bảo vệ dữ liệu**: redact secret, minimize PII và áp dụng access control.
12. **Chọn replay level**: exact, semantic hoặc approximate.
13. **Chạy trong sandbox**: thay external effect bằng fake hoặc dry-run.
14. **So sánh kết quả**: correctness, side effect log, latency và resource metrics.
15. **Lưu regression artifact**: giữ bundle bất biến cùng test tái hiện lỗi.

## Kết luận

Tái hiện một lỗi của hệ thống khai báo đòi hỏi nhiều hơn source code và stack trace. Kết quả phụ thuộc vào phiên bản đặc tả, schema, dữ liệu đã đọc, cấu hình hiệu lực, runtime, clock, randomness, execution plan và dependency bên ngoài. Nếu không định danh các yếu tố này, hai lần chạy có thể trông giống nhau nhưng thực tế dùng những đầu vào khác nhau.

Hãy tạo reproduction bundle bất biến với artifact reference và hash, data snapshot hoặc source offset, cấu hình hiệu lực, runtime version, clock/timezone, seed và trace context. Phân biệt exact replay với semantic hoặc approximate replay; ghi rõ giới hạn khi không thể khôi phục đầy đủ môi trường.

Observability giúp phát hiện và lần theo execution, còn reproduction bundle giữ bối cảnh cần thiết để dựng lại nó. Khi replay có side effect, dùng dry-run, sandbox, fake sink và idempotency boundary. Một quy trình ghi nhận có cấu trúc giúp lỗi được tái hiện, so sánh và sửa chữa bằng bằng chứng thay vì phỏng đoán.
