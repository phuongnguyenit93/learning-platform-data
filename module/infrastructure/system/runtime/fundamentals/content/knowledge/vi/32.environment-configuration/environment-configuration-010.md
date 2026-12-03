# Ghi nhận cấu hình hiệu lực để tái hiện hành vi chương trình

Một chương trình có thể nhận cấu hình từ nhiều nơi: giá trị mặc định được đóng gói cùng ứng dụng, file cấu hình, biến môi trường, tham số dòng lệnh, hệ thống quản lý cấu hình từ xa, secret manager, service discovery và các giá trị được runtime tự suy ra. Những nguồn này có thể ghi đè hoặc bổ sung cho nhau. Vì vậy, chỉ lưu lại một file cấu hình thường không đủ để biết chương trình thực sự đã chạy với những giá trị nào.

**Cấu hình hiệu lực** (*effective configuration*) là tập giá trị cuối cùng mà runtime đã phân giải, kiểm tra, chuẩn hóa và áp dụng cho một thành phần tại một thời điểm. Ghi nhận cấu hình hiệu lực giúp điều tra sự cố, so sánh hai lần chạy, kiểm toán thay đổi và tái hiện hành vi trong môi trường kiểm thử.

Tuy nhiên, hành vi chương trình còn phụ thuộc vào phiên bản artifact, runtime, hệ điều hành, dependency, dữ liệu đầu vào, trạng thái bên ngoài và yếu tố thời gian. Một bản ghi cấu hình tốt cần đi cùng thông tin môi trường và nguồn gốc giá trị, đồng thời bảo vệ secret và dữ liệu nhạy cảm.

Bài học thuộc chương **Cấu hình môi trường** của **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Trọng tâm là cách ghi nhận cấu hình thực sự được áp dụng để giải thích và tái hiện hành vi chương trình.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt cấu hình đầu vào, cấu hình đã phân giải và cấu hình hiệu lực.
2. Giải thích cách nhiều nguồn cấu hình được hợp nhất theo precedence và merge policy.
3. Ghi nhận provenance của từng giá trị cấu hình.
4. Thiết kế snapshot cấu hình có version, generation và thời điểm áp dụng.
5. Phân biệt cấu hình tĩnh với cấu hình có thể thay đổi khi chương trình đang chạy.
6. Xác định thông tin môi trường, artifact và dependency cần ghi nhận để tái hiện hành vi.
7. Bảo vệ secret và dữ liệu nhạy cảm trong snapshot, log và telemetry.
8. Sử dụng fingerprint hoặc hash để so sánh cấu hình mà không làm lộ dữ liệu.
9. Hiểu giới hạn của reproducibility khi có trạng thái bên ngoài và tính không xác định.
10. Thiết kế quy trình capture, replay, kiểm thử và lưu trữ cấu hình hiệu lực.

## 1. Cấu hình hiệu lực là gì?

Cấu hình là dữ liệu điều khiển cách một thành phần hoạt động. Nó có thể quyết định:
- Cổng mạng mà service lắng nghe.
- Địa chỉ dependency cần kết nối.
- Giới hạn worker, queue và timeout.
- Feature nào được bật.
- Đường dẫn file hoặc thư mục dữ liệu.
- Chính sách retry, cache và logging.
- Locale, timezone hoặc định dạng đầu ra.
- Giới hạn tài nguyên và mức độ đồng thời.

Một chương trình có thể nhận nhiều giá trị cho cùng một khóa. Ví dụ, file cấu hình đặt timeout là 5 giây, biến môi trường đặt là 8 giây và tham số khởi chạy đặt là 10 giây. Runtime cần một quy tắc rõ để quyết định giá trị nào có hiệu lực.

### 1.1. Ba lớp cần phân biệt

- **Raw configuration inputs:** các giá trị thô lấy từ file, environment, command line, remote store hoặc nguồn khác.
- **Resolved configuration:** kết quả sau khi áp dụng precedence, merge policy, default và chuyển đổi kiểu.
- **Effective configuration:** cấu hình đã được xác thực và thực sự được thành phần runtime áp dụng.

Một giá trị đã được phân giải chưa chắc đã được áp dụng. Ví dụ, reload cấu hình có thể parse thành công nhưng component chưa chuyển sang generation mới. Vì vậy, cần phân biệt snapshot được tạo, snapshot được chấp nhận và snapshot đang active.

### 1.2. Ví dụ

Giả sử service có cấu hình timeout:

| Nguồn | Giá trị |
| --- | ---: |
| Default trong ứng dụng | 3 giây |
| File cấu hình | 5 giây |
| Environment | 8 giây |
| Command line | 10 giây |
| Effective value | 10 giây nếu command line có precedence cao nhất |

Trong trường hợp này, ghi lại file cấu hình với giá trị 5 giây sẽ không giải thích được hành vi timeout 10 giây của process. Snapshot hiệu lực cần ghi giá trị cuối cùng và nguồn đã thắng.

### 1.3. Cấu hình hiệu lực có phạm vi

Cấu hình có thể áp dụng ở nhiều cấp:
- Toàn process.
- Một service hoặc subsystem.
- Một worker hoặc thread pool.
- Một tenant.
- Một request hoặc job.
- Một connection hoặc session.
- Một plugin hoặc module.

Không nên mặc định một snapshot process-level mô tả mọi request. Nếu có override theo tenant hoặc request, cần ghi nhận scope và generation tương ứng.

## 2. Nguồn cấu hình và quy tắc precedence

Runtime có thể nhận cấu hình từ nhiều nguồn. Các nguồn phổ biến gồm:

1. Giá trị mặc định được đóng gói trong artifact.
2. File cấu hình cục bộ.
3. Environment variables.
4. Tham số command line.
5. Remote configuration service.
6. Secret manager hoặc credential provider.
7. Service discovery và metadata từ nền tảng triển khai.
8. Giá trị được tính từ môi trường hoặc trạng thái runtime.
9. Override theo tenant, request hoặc feature flag.

### 2.1. Precedence

Precedence xác định nguồn nào thắng khi nhiều nguồn cung cấp cùng một khóa. Một quy tắc minh họa:

```text
built-in defaults
    < configuration files
    < environment variables
    < command-line arguments
    < explicit runtime override
```

Đây chỉ là một ví dụ. Hệ thống thực tế có thể đặt remote configuration hoặc deployment policy ở vị trí khác. Điều quan trọng là precedence phải được định nghĩa, kiểm thử và ghi nhận.

### 2.2. Precedence có thể khác theo từng khóa

Không phải mọi khóa đều nên cho phép ghi đè từ mọi nguồn. Ví dụ:
- Port có thể do deployment platform cấp.
- Secret chỉ được lấy từ secret manager.
- Security policy có thể bị khóa bởi administrator.
- Log level có thể cho phép override tạm thời.
- Feature flag có thể do control plane quản lý.

Một policy theo khóa giúp tránh việc một nguồn ít tin cậy ghi đè giá trị bảo mật quan trọng.

### 2.3. Merge policy

Khi hai nguồn cùng có một object hoặc collection, runtime cần biết cách hợp nhất:
- Replace: nguồn ưu tiên cao thay toàn bộ giá trị cũ.
- Deep merge: hợp nhất từng trường con.
- Append: nối phần tử vào danh sách.
- Set union: hợp nhất phần tử không trùng.
- Reject conflict: từ chối khi nhiều nguồn cùng khai báo.
- Keyed merge: hợp nhất danh sách theo một định danh.

Merge policy không rõ có thể tạo cấu hình khác nhau giữa các phiên bản runtime. Ví dụ thay toàn bộ danh sách plugin và nối thêm plugin là hai semantics khác nhau.

### 2.4. Missing, null và empty

Cần phân biệt:
- Không khai báo khóa.
- Khai báo giá trị null.
- Chuỗi rỗng.
- Danh sách rỗng.
- Giá trị mặc định.
- Giá trị bị vô hiệu hóa có chủ đích.

Nếu tất cả bị coi như nhau, runtime có thể không biết người vận hành muốn kế thừa default hay chủ động xóa giá trị.

### 2.5. Precedence phải có thể giải thích

Khi điều tra một giá trị bất ngờ, người vận hành cần biết:
- Những nguồn nào đã cung cấp khóa.
- Nguồn nào có quyền ghi đè.
- Nguồn nào thắng.
- Có merge hoặc transform nào xảy ra không.
- Giá trị có bị normalize hay clamp không.

Ghi lại kết quả cuối mà không ghi provenance sẽ giúp biết chương trình đã dùng gì, nhưng khó giải thích vì sao.

## 3. Phân giải, xác thực và áp dụng cấu hình

Quá trình tạo cấu hình hiệu lực nên có các bước rõ ràng.

### 3.1. Pipeline cấu hình

```mermaid
flowchart TD
    A["Đọc các nguồn cấu hình"] --> B["Chuẩn hóa tên khóa và kiểu"]
    B --> C["Áp dụng default, precedence và merge"]
    C --> D["Tạo resolved snapshot"]
    D --> E["Validate schema và invariant"]
    E -->|Hợp lệ| F["Prepare component updates"]
    E -->|Không hợp lệ| X["Từ chối và báo lỗi"]
    F --> G["Commit / activate generation"]
    G --> H["Ghi effective snapshot và provenance"]
```

### 3.2. Parse và normalize

Nguồn thô có thể chứa chuỗi, số, boolean hoặc cấu trúc. Runtime cần chuyển về kiểu nội bộ:
- "5000" có thể được chuyển thành duration 5 giây hoặc integer 5000.
- Tên khóa có thể được chuẩn hóa về một quy ước.
- Đường dẫn tương đối có thể được resolve thành đường dẫn tuyệt đối.
- Địa chỉ có thể được chuẩn hóa.
- Enum hoặc flag cần được kiểm tra miền giá trị.

Normalization phải giữ semantics rõ ràng. Không nên âm thầm chuyển giá trị sai thành default mà không ghi cảnh báo hoặc provenance.

### 3.3. Schema validation

Schema có thể xác định:
- Kiểu dữ liệu.
- Field bắt buộc.
- Miền giá trị.
- Pattern hoặc format.
- Quan hệ giữa các trường.
- Field deprecated hoặc unknown.
- Version của cấu trúc cấu hình.

Ví dụ, timeout phải lớn hơn 0; min worker không được lớn hơn max worker; queue capacity phải đủ cho policy; endpoint bắt buộc có scheme hợp lệ.

### 3.4. Semantic validation

Một cấu hình có thể đúng schema nhưng vẫn không hợp lệ về mặt vận hành:
- Port hợp lệ về số nhưng đã bị process khác chiếm.
- Đường dẫn tồn tại nhưng process không có quyền đọc.
- TLS được bật nhưng thiếu certificate.
- Worker count vượt giới hạn tài nguyên.
- Timeout của bước con lớn hơn deadline tổng.
- Feature flag bật một module dependency chưa được cài.

Semantic validation cần kiểm tra các điều kiện liên quan tới môi trường thực thi và dependency.

### 3.5. Prepare và commit

Với cấu hình động, không nên cập nhật từng field một cách tùy tiện. Component có thể quan sát trạng thái nửa cũ nửa mới.

Một quy trình an toàn thường:
1. Parse và validate snapshot mới.
2. Chuẩn bị resource mới nếu cần.
3. Kiểm tra component có thể chuyển đổi không.
4. Commit một generation mới.
5. Cho request/task mới dùng generation mới.
6. Drain borrower dùng generation cũ.
7. Cleanup resource cũ.

Nếu prepare thất bại, runtime tiếp tục dùng generation hiện tại hoặc chuyển trạng thái theo policy đã định.

## 4. Provenance: nguồn gốc của từng giá trị

**Configuration provenance** mô tả một giá trị đến từ đâu và đã trải qua những biến đổi nào trước khi được áp dụng.

### 4.1. Thông tin provenance hữu ích

Với mỗi khóa, có thể ghi:
- Tên khóa đã chuẩn hóa.
- Giá trị hiệu lực hoặc dạng redacted.
- Source category.
- Source identifier, ví dụ tên file hoặc tên secret reference.
- Precedence rank hoặc policy.
- Có bị override không.
- Có qua transform/normalization không.
- Schema version.
- Thời điểm resolve.
- Component và scope áp dụng.

### 4.2. Ví dụ provenance

| Key | Effective value | Source | Transformation |
| --- | --- | --- | --- |
| request_timeout | 10 s | Command line | Parse duration |
| worker_limit | 24 | Environment | Parse integer |
| log_level | info | Config file | Normalize lowercase |
| tls_certificate | Redacted | Secret manager reference | Resolve secret handle |
| cache_enabled | true | Built-in default | None |

Bảng này giúp trả lời cả “đang dùng giá trị nào?” và “vì sao giá trị đó được chọn?”.

### 4.3. Provenance không nhất thiết lưu toàn bộ raw input

File cấu hình có thể chứa nhiều thông tin không liên quan hoặc nhạy cảm. Thay vì sao chép nguyên file vào log, hệ thống có thể lưu:
- Source identifier.
- Source revision hoặc version.
- Các khóa đã tham gia resolve.
- Winning source cho mỗi khóa.
- Fingerprint của snapshot không chứa secret.

Nếu cần giữ raw input để audit, hãy lưu trong kho có kiểm soát quyền, retention và encryption riêng.

### 4.4. Provenance của giá trị được tính

Một số giá trị được runtime tính từ nhiều yếu tố. Ví dụ worker count có thể dựa trên CPU quota, memory limit và policy. Provenance nên ghi các input liên quan và công thức hoặc policy version, không chỉ ghi kết quả cuối.

## 5. Effective configuration snapshot

**Snapshot** là bản ghi nhất quán của cấu hình đã được resolve và áp dụng tại một thời điểm hoặc generation.

### 5.1. Snapshot nên chứa gì?

- Snapshot ID.
- Configuration generation.
- Component/service identity.
- Scope: process, tenant, worker hoặc request.
- Schema version.
- Snapshot creation time.
- Activation time.
- Effective values đã được redacted phù hợp.
- Provenance theo khóa.
- Source revision/version.
- Validation result.
- Fingerprint.
- Reference tới artifact và environment manifest.

### 5.2. Ví dụ snapshot đã redacted

```json
{
  "snapshot_id": "cfg-2026-04-18-00042",
  "generation": 42,
  "component": "document-service",
  "scope": "process",
  "schema_version": 3,
  "activated_at": "2026-04-18T10:30:00Z",
  "values": {
    "request_timeout_ms": 8000,
    "worker_limit": 24,
    "log_level": "info",
    "tls_enabled": true,
    "database_password": "[REDACTED]"
  },
  "provenance": {
    "request_timeout_ms": "environment",
    "worker_limit": "deployment-policy",
    "log_level": "config-file",
    "tls_enabled": "built-in-default",
    "database_password": "secret-manager:db-prod/version-17"
  },
  "artifact_digest": "sha256:...",
  "environment_id": "env-7f2a",
  "fingerprint": "sha256:..."
}
```

Đây là cấu trúc minh họa. Snapshot không nên chứa secret value thật. Tên service, thời gian và ID cần được thay bằng giá trị thực của hệ thống triển khai.

### 5.3. Created, validated và active snapshot

Có thể có nhiều trạng thái:
- Candidate: snapshot vừa được resolve.
- Validated: schema và semantic checks đã đạt.
- Prepared: resource cần thiết đã sẵn sàng.
- Active: component đã commit generation.
- Superseded: generation mới đã thay thế.
- Rejected: snapshot không được áp dụng.

Ghi nhận trạng thái giúp tránh nhầm một file cấu hình đã được tải với cấu hình thực sự đang điều khiển hành vi.

### 5.4. Atomic snapshot

Một snapshot nên đại diện cho một trạng thái nhất quán. Nếu runtime đọc một nửa khóa trước khi reload và nửa còn lại sau reload, snapshot có thể mô tả một tổ hợp chưa từng được áp dụng.

Dùng immutable configuration object, version pointer hoặc cơ chế atomic swap giúp component nhìn thấy trọn một generation. Request đang chạy có thể tiếp tục dùng snapshot cũ theo policy, trong khi request mới dùng snapshot mới.

### 5.5. Fingerprint

Fingerprint là hash của biểu diễn canonical của snapshot. Nó giúp:
- So sánh hai process có cùng cấu hình hiệu lực không.
- Nhận diện cấu hình thay đổi.
- Gắn log/trace với một generation.
- Phát hiện config drift.
- Tránh ghi toàn bộ cấu hình vào mỗi event.

Canonicalization cần quy định thứ tự key, encoding, kiểu số, cách biểu diễn duration và giá trị mặc định. Không hash secret trực tiếp nếu điều đó có thể cho phép đoán giá trị; dùng secret version reference hoặc fingerprint an toàn theo policy.

## 6. Cấu hình tĩnh và cấu hình động

Không phải mọi cấu hình đều bất biến trong suốt lifetime process.

### 6.1. Static configuration

Static configuration thường được đọc lúc startup hoặc load module. Thay đổi có thể yêu cầu restart:
- Listener address/port.
- Runtime memory limit.
- Native library path.
- Thread model.
- Một số tùy chọn TLS hoặc allocator.
- Cấu trúc queue không thể thay khi đang hoạt động.

Cần ghi nhận snapshot lúc startup và xác định rõ khóa nào chỉ có hiệu lực sau restart.

### 6.2. Dynamic configuration

Dynamic configuration có thể được cập nhật khi process đang chạy:
- Log level.
- Feature flag.
- Retry policy.
- Rate limit.
- Cache TTL.
- Một số timeout.
- Routing hoặc endpoint configuration.

Update động cần có validation, activation time, generation và rollback policy.

### 6.3. Không phải khóa nào cũng an toàn để reload

Một số giá trị có thể thay ngay; một số chỉ thay khi không có operation đang dùng; một số cần restart. Config schema nên phân loại:
- Dynamic-safe.
- Requires-drain.
- Requires-restart.
- Immutable-after-startup.

Nếu runtime âm thầm nhận khóa nhưng không áp dụng được, snapshot phải thể hiện trạng thái đó.

### 6.4. Timeline thay đổi cấu hình

Với cấu hình động, một snapshot duy nhất không đủ để tái hiện toàn bộ incident. Cần timeline:
- Generation cũ.
- Thay đổi được nhận.
- Validation result.
- Thời điểm activate.
- Process/worker nào đã nhận generation.
- Thời điểm generation cũ được drain.
- Rollback hoặc supersede nếu có.

```mermaid
sequenceDiagram
    participant C as Config control plane
    participant R as Runtime
    participant W as Workers
    C->>R: Publish candidate generation 43
    R->>R: Parse and validate
    R->>R: Prepare resources
    R->>W: Activate generation 43
    W-->>R: Acknowledge activation
    R->>R: Mark generation 42 superseded
    R->>R: Drain old borrowers
```

### 6.5. Per-request snapshot

Nếu cấu hình có thể đổi giữa lúc một request đang chạy, request có thể đọc giá trị ở nhiều generation khác nhau. Điều này có thể tạo hành vi không nhất quán.

Một cách thiết kế là gắn request với snapshot generation tại lúc bắt đầu. Các bước con dùng cùng snapshot hoặc truyền config context rõ ràng. Khi request hoàn tất, runtime giải phóng reference tới generation cũ.

## 7. Thông tin môi trường cần ghi nhận

Cấu hình không phải yếu tố duy nhất ảnh hưởng hành vi. Cần ghi nhận môi trường thực thi ở mức phù hợp.

### 7.1. Runtime và artifact

- Artifact/build ID.
- Digest của binary, package hoặc container image.
- Runtime/VM version.
- Compiler/JIT/AOT mode nếu liên quan.
- Runtime flags.
- ABI và architecture.
- Module/plugin versions.
- Dependency lockfile hoặc package manifest identity.

Tên version không phải lúc nào cũng đủ; digest giúp xác định chính xác artifact đã chạy.

### 7.2. Hệ điều hành và phần cứng

- OS name và version.
- Kernel version.
- CPU architecture và feature liên quan.
- Memory limit và CPU quota.
- Container/cgroup hoặc sandbox limit.
- Filesystem và mount options nếu ảnh hưởng.
- Process user/group và permission context ở mức an toàn.

Không cần thu mọi chi tiết phần cứng cho mọi ứng dụng. Chỉ ghi những yếu tố có thể ảnh hưởng semantics, hiệu năng hoặc khả năng tái hiện.

### 7.3. Locale, timezone và clock

- Locale.
- Timezone.
- Encoding mặc định nếu runtime sử dụng.
- Clock source hoặc clock policy khi liên quan.
- Timestamp và độ lệch thời gian đã biết trong hệ thống phân tán.

Một chương trình parse ngày tháng hoặc format số có thể cho kết quả khác theo locale/timezone dù cấu hình nghiệp vụ giống nhau.

### 7.4. Network và dependency

- Endpoint logical hoặc service identity.
- Dependency version.
- TLS policy/certificate identity reference.
- DNS/service discovery revision nếu liên quan.
- Protocol version.
- Feature/capability negotiated.
- Timeout và retry policy thực tế.

Tránh lưu token, credential hoặc payload nhạy cảm. Ghi service identity, version và reference an toàn thay vì secret.

### 7.5. Dữ liệu đầu vào và trạng thái bên ngoài

Để tái hiện lỗi có thể cần:
- Request/job ID.
- Input schema/version.
- Fixture hoặc dữ liệu đã được ẩn danh.
- Database schema version.
- Snapshot/checkpoint ID.
- Message ID hoặc sequence.
- Trạng thái cache hoặc dependency có liên quan.

Không nên sao chép dữ liệu cá nhân hoặc bí mật vào diagnostics chỉ để tăng khả năng tái hiện. Dùng ID, fixture đã ẩn danh hoặc bản ghi có kiểm soát truy cập.

## 8. Môi trường tái hiện và mức độ reproducibility

**Reproducibility** là khả năng tạo lại một hành vi hoặc kết quả khi sử dụng điều kiện đủ tương đương. Không phải mọi hệ thống đều có thể tái hiện bit-for-bit.

### 8.1. Các mức tái hiện

| Mức | Mục tiêu | Điều kiện thường cần |
| --- | --- | --- |
| Config reproduction | Dùng lại cấu hình hiệu lực. | Snapshot, provenance và schema version. |
| Environment reproduction | Dựng môi trường gần giống. | Artifact digest, runtime, OS/architecture, dependency và resource limits. |
| Behavioral reproduction | Tái hiện lỗi hoặc kết quả quan sát. | Cấu hình, môi trường, input, external state và timeline. |
| Deterministic replay | Tái chạy cùng chuỗi sự kiện theo thứ tự xác định. | Event/input log, clock control, random seed, state snapshot và kiểm soát concurrency. |
| Bit-for-bit reproduction | Tạo artifact hoặc output byte-for-byte giống nhau. | Toolchain, build inputs, timestamps, ordering và nguồn không xác định được kiểm soát chặt. |

Mức cần thiết phụ thuộc mục tiêu. Điều tra một timeout thường cần behavioral reproduction; xác minh build reproducible cần điều kiện nghiêm ngặt hơn.

### 8.2. Cấu hình giống nhau chưa chắc hành vi giống nhau

Hai process có cùng effective config vẫn có thể khác do:
- Artifact digest khác.
- Dependency version khác.
- Input hoặc database state khác.
- Thời điểm gọi external service khác.
- Random seed khác.
- Thread scheduling khác.
- Clock hoặc timezone khác.
- CPU feature hoặc resource quota khác.

Vì vậy, snapshot cấu hình là một phần của reproduction bundle, không phải toàn bộ bundle.

### 8.3. External state

Database, cache, message broker và service bên ngoài có thể thay đổi sau incident. Nếu không có snapshot hoặc event log, replay có thể nhận dữ liệu khác dù config giống nhau.

Cần xác định nguồn sự thật và khả năng tạo fixture, checkpoint hoặc môi trường staging an toàn. Không nên replay side effect trực tiếp lên production chỉ để tái hiện lỗi.

### 8.4. Nondeterminism

Một số hành vi phụ thuộc:
- Thread interleaving.
- Race condition.
- Network latency.
- Distributed ordering.
- Randomness.
- Clock timing.
- Kernel scheduling.
- Hardware behavior.

Deterministic replay cần ghi hoặc kiểm soát những nguồn này ở mức phù hợp. Ghi log thông thường không nhất thiết đủ để tái tạo thứ tự chính xác.

## 9. Ghi nhận cấu hình và môi trường trong quá trình chạy

Capture chỉ lúc startup có thể bỏ lỡ thay đổi động. Runtime cần biết khi nào tạo snapshot và gắn snapshot với hoạt động nào.

### 9.1. Startup capture

Khi process khởi động:
1. Ghi artifact/runtime identity.
2. Resolve nguồn cấu hình.
3. Validate và normalize.
4. Tạo snapshot candidate.
5. Activate generation đầu tiên.
6. Ghi effective snapshot ID/fingerprint.
7. Bắt đầu nhận traffic sau readiness.

Nếu startup fail trước activation, diagnostics nên cho biết snapshot candidate đã bị từ chối ở bước nào.

### 9.2. Change capture

Khi cấu hình thay đổi:
- Ghi source revision.
- Ghi generation cũ và mới.
- Ghi các key thay đổi theo dạng redacted.
- Ghi validation result.
- Ghi activation time.
- Ghi component đã acknowledge.
- Ghi rollback hoặc failure nếu có.

### 9.3. Gắn snapshot với request/job

Log, trace hoặc job record có thể chứa:
- Configuration generation.
- Snapshot fingerprint.
- Artifact/build ID.
- Environment ID.
- Feature flag revision.

Nhờ vậy, một request có thể được truy về đúng cấu hình mà nó đã sử dụng, kể cả khi process đã reload cấu hình sau đó.

### 9.4. Sampling và retention

Không phải request nào cũng cần lưu toàn bộ context. Có thể:
- Gắn ID/fingerprint vào mọi trace.
- Lưu snapshot đầy đủ theo generation.
- Ghi chi tiết hơn cho error hoặc sampled request.
- Lưu event timeline khi incident được kích hoạt.
- Áp dụng retention theo mức nhạy cảm và nhu cầu audit.

Snapshot cần được lưu đủ lâu để phục vụ điều tra nhưng không giữ dữ liệu nhạy cảm lâu hơn cần thiết.

## 10. Secret và dữ liệu nhạy cảm

Cấu hình hiệu lực có thể chứa password, token, private key, certificate material, connection string hoặc thông tin định danh. Ghi toàn bộ snapshot vào log có thể tạo rủi ro bảo mật.

### 10.1. Không ghi secret value

Snapshot thường nên ghi:
- Tên secret reference.
- Secret manager identity.
- Version hoặc revision.
- Thời điểm resolve.
- Trạng thái có/không.
- Policy hoặc scope liên quan.

Không ghi plaintext secret. Cũng không nên hash secret có entropy thấp bằng hash không khóa rồi công khai; người khác có thể dò giá trị bằng dictionary.

### 10.2. Redaction theo schema

Redaction nên dựa trên metadata của khóa:
- Secret/password/token/private_key: không xuất giá trị.
- Personal data: mask hoặc omit theo policy.
- Endpoint nội bộ: chỉ ghi khi được phép.
- Non-sensitive operational value: có thể ghi đầy đủ.
- Free-form string: cần phân loại thận trọng vì có thể chứa credential.

Không chỉ dựa vào tên khóa; secret có thể nằm trong connection string hoặc nested object.

### 10.3. Fingerprint an toàn

Nếu cần so sánh secret version, ưu tiên reference/version ID do secret manager cấp. Nếu cần fingerprint nội bộ, dùng cơ chế keyed và giới hạn quyền truy cập theo threat model. Không dùng fingerprint như bằng chứng rằng secret value có thể công khai.

### 10.4. Access, encryption và retention

Snapshot có thể chứa thông tin topology, endpoint, policy hoặc dữ liệu vận hành nhạy cảm. Cần:
- Access control theo role.
- Encryption at rest và in transit.
- Audit việc đọc/export.
- Retention và deletion policy.
- Phân tách snapshot công khai vận hành với secret store.
- Redaction trước khi gửi log/telemetry ra ngoài.

### 10.5. Replay với secret

Môi trường replay không nên cần secret production nếu có thể dùng credential riêng cho test. Nếu phải tham chiếu secret, dùng reference tới secret được cấp quyền trong môi trường replay và bảo đảm không copy secret thật vào bundle.

## 11. Config drift và so sánh môi trường

**Config drift** là trạng thái các instance hoặc môi trường không còn dùng cấu hình dự kiến giống nhau. Drift có thể là có chủ đích hoặc do một instance không nhận update.

### 11.1. Các loại drift

- Instance có generation khác nhau.
- Environment variable khác.
- File cấu hình khác revision.
- Remote config update không được nhận.
- Secret version không đồng nhất.
- Feature flag khác scope.
- Runtime flag hoặc resource limit khác.
- Một node chạy artifact cũ.

### 11.2. So sánh fingerprint

Fingerprint giúp phát hiện snapshot khác nhau. Tuy nhiên, cần so sánh theo scope:
- Những key nào bắt buộc đồng nhất?
- Những key nào được phép khác theo region/instance?
- Secret reference có cần đồng nhất version không?
- Runtime-generated value nào được loại khỏi comparison?
- Có normalize timestamp hoặc đường dẫn trước khi hash không?

Một hash khác không tự nói khác biệt là lỗi. Cần diff có kiểm soát để biết key nào khác và vì sao.

### 11.3. Drift detection

Có thể định kỳ:
1. Thu snapshot active từ từng instance.
2. So sánh với desired configuration.
3. Phân loại khác biệt được phép và không được phép.
4. Cảnh báo instance không acknowledge generation.
5. Reconcile hoặc rollback theo policy.

### 11.4. Desired state và effective state

- Desired state là cấu hình control plane mong muốn.
- Effective state là cấu hình instance đã thực sự áp dụng.

Hai trạng thái có thể lệch trong lúc rollout hoặc khi instance lỗi. Observability cần hiển thị cả hai, không chỉ báo control plane đã publish thành công.

## 12. Versioning và schema evolution

Cấu hình thay đổi theo thời gian. Nếu schema không được version hóa, runtime mới có thể hiểu sai file cũ hoặc runtime cũ có thể bỏ qua field quan trọng.

### 12.1. Schema version

Schema version mô tả cấu trúc và semantics của cấu hình. Nó giúp runtime:
- Chọn parser/validator phù hợp.
- Áp dụng migration.
- Từ chối format không hỗ trợ.
- Xác định field deprecated.
- Ghi nhận version trong snapshot.

### 12.2. Migration

Migration có thể chuyển cấu hình cũ sang cấu trúc mới:
- Đổi tên key.
- Chuyển đơn vị.
- Tách một field thành nhiều field.
- Đổi default.
- Thay đổi merge policy.
- Chuẩn hóa enum.

Migration cần rõ ràng và có thể kiểm thử. Không nên âm thầm đổi ý nghĩa của một giá trị cũ.

### 12.3. Unknown field

Policy với field không biết có thể là:
- Reject: phù hợp khi unknown field có thể làm thay đổi semantics hoặc bảo mật.
- Ignore with warning: phù hợp với field optional và forward compatibility đã được thiết kế.
- Preserve: giữ field để proxy/forward sang thành phần khác.
- Feature-gated: chỉ chấp nhận khi capability được bật.

### 12.4. Backward và forward compatibility

Runtime mới có thể đọc schema cũ nếu có migration. Runtime cũ chỉ nên đọc schema mới khi quy tắc forward compatibility bảo đảm field mới không làm thay đổi semantics bắt buộc.

Version number đơn lẻ không thay thế hợp đồng về default, unknown field và migration.

## 13. Tái hiện sự cố bằng configuration bundle

Một **reproduction bundle** là tập thông tin tối thiểu cần thiết để dựng lại điều kiện xảy ra sự cố.

### 13.1. Thành phần bundle

- Effective configuration snapshot đã redacted.
- Provenance và source revision.
- Schema version.
- Artifact/build digest.
- Runtime, OS và architecture.
- Dependency identity/version.
- Runtime flags và resource limits.
- Locale/timezone/clock policy nếu liên quan.
- Feature flag revision.
- Input fixture hoặc request metadata đã ẩn danh.
- External state checkpoint/reference nếu được phép.
- Event timeline, correlation ID và trace.
- Random seed hoặc scheduler control nếu có thể tái hiện.

### 13.2. Quy trình replay

```mermaid
flowchart TD
    A["Chọn incident / request ID"] --> B["Tìm snapshot generation"]
    B --> C["Lấy artifact và environment identity"]
    C --> D["Dựng môi trường cô lập"]
    D --> E["Khôi phục fixture / external state"]
    E --> F["Nạp cấu hình đã redacted và secret test"]
    F --> G["Replay input / event timeline"]
    G --> H["So sánh output, error và trace"]
    H --> I["Ghi nhận khác biệt và giới hạn replay"]
```

### 13.3. Không replay side effect vào production

Replay nên chạy trong môi trường cô lập hoặc với dependency giả lập. Nếu thao tác có side effect như gửi email, thanh toán, tạo tài nguyên hoặc publish message, cần mock/sandbox hoặc idempotency key riêng.

### 13.4. Bundle có thể không đủ

Nếu incident phụ thuộc vào race hiếm, external service đã thay đổi hoặc dữ liệu không thể lưu, bundle có thể chỉ tái hiện gần đúng. Cần ghi rõ:
- Điều kiện nào đã tái tạo.
- Điều kiện nào được mô phỏng.
- Dữ liệu nào đã redacted.
- Dependency nào không còn cùng version.
- Kết quả nào có thể so sánh chính xác.

## 14. Observability và điều tra

Configuration snapshot trở nên hữu ích khi có thể nối nó với log, metric, trace và trạng thái deployment.

### 14.1. Các trường nên gắn vào telemetry

- Service/component identity.
- Process/instance ID.
- Build/artifact digest.
- Configuration generation.
- Snapshot fingerprint.
- Environment ID.
- Dependency version hoặc logical identity.
- Request/job/correlation ID.
- Feature flag revision nếu liên quan.

### 14.2. Metrics về cấu hình

- Active generation theo instance.
- Thời điểm config update cuối.
- Config validation failure count.
- Activation success/failure.
- Instance chưa acknowledge generation.
- Config drift count.
- Reload duration.
- Số request đang dùng generation cũ.
- Snapshot capture failure.
- Secret reference resolution failure.

### 14.3. Log thay đổi cấu hình

Một config change event nên ghi:
- Generation trước/sau.
- Actor hoặc source system.
- Change request/revision ID.
- Key thay đổi ở dạng redacted.
- Validation result.
- Activation result.
- Thời điểm và scope.
- Rollback reason nếu có.

Không ghi raw config hoặc secret value vào log chỉ để có audit trail.

### 14.4. Điều tra theo timeline

Khi request lỗi, ghép:
1. Artifact và environment identity.
2. Config generation request đã dùng.
3. Config change trước/sau thời điểm request.
4. Feature flag revision.
5. Dependency health/version.
6. Input metadata.
7. Event/trace timeline.
8. Resource metrics và process state.

Điều này giúp phân biệt lỗi do thay đổi cấu hình, deployment, dependency, dữ liệu hoặc tải.

## 15. Kiểm thử capture và reproducibility

Kiểm thử không chỉ xác nhận snapshot được ghi ra. Cần chứng minh snapshot phản ánh đúng cấu hình đã áp dụng và có thể dùng lại theo hợp đồng.

### 15.1. Kiểm thử precedence và merge

- Hai nguồn cùng cung cấp một key.
- Mỗi nguồn lần lượt thắng theo precedence.
- Nested object deep merge.
- List replace/append.
- Missing, null và empty.
- Unknown key.
- Transform và default.
- Per-key override policy.

### 15.2. Kiểm thử snapshot

- Snapshot chỉ ghi effective value sau validation.
- Snapshot ID và generation duy nhất trong scope.
- Fingerprint ổn định với canonical serialization.
- Provenance chỉ ra đúng winning source.
- Candidate bị reject không được đánh dấu active.
- Snapshot không trộn hai generation.
- Request giữ đúng snapshot đã chọn khi reload xảy ra.

### 15.3. Kiểm thử dynamic update

- Update hợp lệ được activate atomically.
- Update không hợp lệ bị reject.
- Component không hỗ trợ hot reload báo requires-restart.
- Worker acknowledge generation.
- Request đang chạy tiếp tục theo policy.
- Rollback tạo generation mới hoặc trạng thái rollback rõ.
- Resource generation cũ chỉ được cleanup sau drain.

### 15.4. Kiểm thử bảo mật

- Secret value không xuất hiện trong snapshot/log/trace.
- Nested connection string được redacted.
- Snapshot access được kiểm soát.
- Export bundle không chứa credential production.
- Retention và deletion được áp dụng.
- Fingerprint không làm lộ secret có entropy thấp.

### 15.5. Kiểm thử replay

- Cùng artifact, config và fixture cho kết quả tương đương trong điều kiện deterministic.
- Khác generation tạo khác biệt được giải thích.
- External dependency được sandbox hoặc version pin.
- Random seed và clock được điều khiển khi cần.
- Side effect không đi tới production.
- Replay report nêu rõ phần không tái tạo được.

## 16. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| "Lưu file config là biết chương trình đã chạy thế nào." | Runtime có thể nhận override từ nhiều nguồn; cần snapshot hiệu lực và provenance. |
| "Resolved config chắc chắn đã được áp dụng." | Candidate có thể bị reject hoặc chưa activate; cần phân biệt active generation. |
| "Giá trị hiệu lực đủ để giải thích vì sao nó được chọn." | Provenance cho biết source, precedence và transform của từng key. |
| "Mọi nguồn cấu hình có cùng quyền ghi đè." | Precedence và policy có thể khác theo từng key và mức tin cậy. |
| "Hai process cùng config thì hành vi chắc chắn giống nhau." | Artifact, runtime, dependency, input, external state và scheduling cũng ảnh hưởng. |
| "Fingerprint giống nhau chứng minh mọi điều kiện giống nhau." | Fingerprint chỉ đại diện cho những field được đưa vào canonical snapshot. |
| "Có thể hash secret rồi ghi vào log." | Hash secret yếu có thể bị dò; nên ghi secret reference/version và bảo vệ fingerprint theo policy. |
| "Reload config chỉ cần cập nhật từng biến." | Update từng phần có thể tạo trạng thái trộn generation; cần prepare và atomic activation. |
| "Mọi config đều có thể hot reload." | Một số khóa cần drain hoặc restart; phải khai báo khả năng áp dụng. |
| "Snapshot startup đủ cho mọi incident." | Dynamic config và per-request override cần timeline/generation tương ứng. |
| "Desired config giống effective config." | Instance có thể chưa nhận, chưa validate hoặc chưa activate desired generation. |
| "Reproduction bundle luôn tái hiện chính xác." | External state, race, clock và nondeterminism có thể không được tái tạo đầy đủ. |
| "Ghi toàn bộ environment variables là tốt nhất." | Environment có thể chứa secret và dữ liệu nhạy cảm; cần allowlist/redaction. |
| "Config drift luôn là lỗi." | Một số khác biệt theo region, tenant hoặc instance là có chủ đích; cần policy so sánh theo scope. |

## 17. Bài tập tự kiểm tra

### Bài 1. Xác định cấu hình hiệu lực

Default timeout là 3 giây, file cấu hình đặt 5 giây, environment đặt 8 giây và command line đặt 10 giây. Precedence của hệ thống ưu tiên command line cao nhất.

- Effective timeout là bao nhiêu?
- Vì sao chỉ lưu file cấu hình không đủ?
- Provenance cần ghi gì?

**Gợi ý:** Giá trị hiệu lực là 10 giây. Cần ghi winning source là command line, các nguồn tham gia và quy tắc precedence.

### Bài 2. Candidate và active snapshot

Runtime parse một config generation mới thành công nhưng component không thể tạo listener mới vì port đã bị chiếm.

- Snapshot mới có nên được đánh dấu active không?
- Process tiếp tục dùng generation nào?
- Cần ghi nhận những trạng thái nào?

**Gợi ý:** Không. Candidate có thể validated nhưng prepare/activation thất bại; generation cũ tiếp tục active nếu policy cho phép. Ghi candidate, validation, prepare failure và active generation.

### Bài 3. Dynamic config giữa request

Một request bắt đầu với generation 10. Trong lúc xử lý, runtime activate generation 11; request đọc timeout trước reload và retry policy sau reload.

- Hành vi nào có thể không nhất quán?
- Per-request snapshot giúp gì?
- Khi nào generation 10 được giải phóng?

**Gợi ý:** Request trộn hai policy. Gắn request với generation 10 từ đầu; chỉ giải phóng snapshot cũ khi mọi borrower đã hoàn tất.

### Bài 4. Secret trong snapshot

Effective config có database password và token của dịch vụ ngoài.

- Snapshot nên ghi những gì?
- Vì sao không nên hash plaintext secret rồi log?
- Replay cần credential nào?

**Gợi ý:** Ghi secret reference/version và trạng thái resolve; hash có thể bị dò nếu secret yếu. Dùng credential riêng cho môi trường replay.

### Bài 5. Config drift

Ba instance có cùng artifact nhưng fingerprint cấu hình khác nhau.

- Những khác biệt nào có thể có chủ đích?
- Cần diff theo scope ra sao?
- Làm thế nào biết instance nào chưa nhận update?

**Gợi ý:** Region, tenant hoặc resource limit có thể khác có chủ đích. So sánh desired/effective theo key policy và generation; theo dõi acknowledge timestamp.

### Bài 6. Tái hiện timeout

Một request timeout trong production. Bạn có artifact digest, config snapshot và request ID nhưng không có database snapshot.

- Có thể tái hiện được phần nào?
- Vì sao chưa thể khẳng định replay giống production?
- Cần bổ sung gì?

**Gợi ý:** Có thể tái tạo binary, config và input metadata; database state và dependency timing vẫn khác. Cần fixture/checkpoint an toàn, dependency version và event timeline nếu có.

### Bài 7. Fingerprint và canonicalization

Hai snapshot có cùng giá trị nhưng thứ tự key khác nhau nên hash khác.

- Nguyên nhân là gì?
- Canonicalization cần quy định gì?
- Những field nào có thể cần loại khỏi fingerprint?

**Gợi ý:** Serialization không ổn định. Chuẩn hóa thứ tự key, encoding, kiểu số, duration và default; loại timestamp hoặc secret value theo policy.

### Bài 8. Reproduction bundle an toàn

Một incident liên quan tới kết nối database và feature flag.

- Bundle cần thành phần nào?
- Làm sao bảo vệ credential?
- Replay nên chạy ở đâu?

**Gợi ý:** Artifact digest, config/provenance, schema, dependency identity, flag revision, input fixture và trace. Dùng secret test và môi trường cô lập, không replay side effect vào production.

## Ghi nhớ

- Cấu hình đầu vào, resolved configuration và effective configuration là ba trạng thái khác nhau.
- Effective configuration là giá trị đã được resolve, validate và thực sự activate trong một scope/generation.
- Precedence và merge policy cần rõ ràng, có thể khác theo từng khóa.
- Provenance giải thích nguồn, precedence và transform của từng giá trị.
- Snapshot cần ID, generation, schema version, activation time, effective values, provenance và fingerprint.
- Dynamic config cần prepare, validate, atomic activation, drain borrower và rollback policy.
- Request/job nên gắn với generation cụ thể nếu cần hành vi nhất quán.
- Tái hiện hành vi cần thêm artifact, runtime, OS, dependency, input, external state và event timeline phù hợp.
- Secret snapshot chỉ nên giữ reference/version hoặc dạng redacted; không ghi plaintext credential.
- Config drift cần được so sánh theo scope và desired/effective state.
- Reproduction bundle cần được bảo vệ và replay trong môi trường cô lập.
- Các nguyên tắc này áp dụng cho **runtime của chương trình và phần mềm nói chung**, không gắn riêng với một ngôn ngữ lập trình.
