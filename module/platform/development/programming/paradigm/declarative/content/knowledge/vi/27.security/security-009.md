# Kiểm soát schema, nguồn cấu hình và các phần mở rộng được tải vào

Một hệ thống khai báo thường nhận specification từ nhiều nguồn: schema định nghĩa cấu trúc dữ liệu, file cấu hình mô tả trạng thái mong muốn, biến môi trường cung cấp giá trị triển khai, và extension/plugin bổ sung function hoặc operator cho DSL. Những thành phần này quyết định engine được phép hiểu dữ liệu nào, đọc cấu hình nào và thực thi những khả năng nào.

Nếu hệ thống tin mọi schema, cấu hình hoặc plugin mà nó nhận được, một nguồn không đáng tin có thể làm thay đổi semantics, mở rộng quyền truy cập, nạp code không an toàn hoặc khiến các instance chạy những phiên bản quy tắc khác nhau. Bảo mật vì vậy cần bắt đầu trước lúc compile và execute: xác định nguồn tin cậy, xác minh tính toàn vẹn, giới hạn capability, kiểm soát version và ghi nhận provenance.

Bài này tập trung vào ba ranh giới: schema là hợp đồng dữ liệu nào được chấp nhận; configuration source là ai được phép quyết định giá trị runtime; extension loading là code hoặc function nào được phép tham gia vào engine. Ba ranh giới có liên hệ nhưng không thay thế nhau. Schema hợp lệ không chứng minh caller có quyền; cấu hình được parse thành công không chứng minh nguồn của nó đáng tin; plugin có chữ ký hợp lệ không tự động chứng minh plugin không có hành vi nguy hiểm.

## 1. Xác định trust boundary trước khi thiết kế

Một DSL service có thể nhận dữ liệu từ:

- API client hoặc người dùng cuối.
- Tenant-specific configuration.
- Repository hoặc artifact registry.
- Environment variables và command-line arguments.
- Secret manager.
- Database schema registry.
- Plugin catalog hoặc package repository.
- Build pipeline và deployment controller.

Mỗi nguồn có mức tin cậy và quyền khác nhau. Ví dụ, người dùng có thể được phép gửi biểu thức lọc trong một tập field công khai nhưng không được phép thay schema hệ thống, bật extension mới hoặc đổi policy tenant.

Hãy vẽ rõ ranh giới:

~~~text
Untrusted request
      |
      v
Input validation / DSL parser
      |
      v
Tenant policy + approved schema
      |
      v
Configuration snapshot
      |
      v
Approved extension registry
      |
      v
Compiler / planner / executor
~~~

Mỗi mũi tên là một điểm cần xác minh. Không để request tự chọn đường dẫn schema, class name, plugin URL hoặc quyền thực thi tùy ý.

## 2. Schema là hợp đồng dữ liệu, không phải cơ chế authorization

Schema mô tả cấu trúc và kiểu dữ liệu:

- Field nào tồn tại.
- Field có kiểu gì.
- Field có nullable hay không.
- Collection chứa phần tử kiểu nào.
- Constraint như min/max, format hoặc cardinality.
- Version và compatibility rules.

Ví dụ schema Order có thể công khai status, total và createdAt. Việc field internalRiskScore không nằm trong schema DSL giúp ngăn expression truy cập field đó qua đường thông thường.

Tuy nhiên, schema validation không thay authorization. Một field có thể được expose trong schema nhưng chỉ một số principal được phép đọc. Quyền truy cập cần được kiểm tra theo identity, tenant, resource và action tại server.

Nên tách:

1. Schema validation: dữ liệu có đúng cấu trúc và kiểu không?
2. Name resolution: symbol có nằm trong schema context không?
3. Authorization: caller có quyền dùng symbol hoặc operation đó không?
4. Runtime validation: quyền và điều kiện dữ liệu còn đúng tại thời điểm thực thi không?

Không suy ra quyền chỉ từ việc field tồn tại.

## 3. Dùng allowlist schema thay cho reflection tự do

Một cách nguy hiểm là expose toàn bộ object graph của ứng dụng cho DSL bằng reflection. Khi đó người viết expression có thể vô tình hoặc cố ý truy cập:

- Field nội bộ hoặc dữ liệu bí mật.
- Lazy relation gây query không dự kiến.
- Getter có side effect hoặc gọi service.
- Class metadata, method hoặc object không dành cho DSL.
- Quan hệ vòng làm resolution hoặc serialization lặp sâu.

Thay vào đó, định nghĩa schema công khai theo allowlist:

~~~yaml
schemaId: commerce.order-filter
version: 3
fields:
  id:
    type: String
    readable: true
  status:
    type: OrderStatus
    readable: true
  total:
    type: Money<VND>
    readable: true
  internalRiskScore:
    exposed: false
~~~

Đây là schema minh họa. Schema công khai chỉ nên chứa field và operation thực sự cần cho DSL. Không tự động expose field mới khi domain object được mở rộng.

## 4. Schema cần version và compatibility policy

Schema có thể thay đổi theo thời gian:

- Thêm field optional.
- Xóa field.
- Đổi kiểu.
- Đổi nullability.
- Đổi enum values.
- Thay đổi ý nghĩa hoặc unit.

Không phải mọi thay đổi đều tương thích. Thêm field optional có thể tương thích với reader cũ; đổi Money thành Decimal hoặc đổi nullability thường có thể phá expression đã lưu.

Mỗi compiled specification hoặc saved expression nên tham chiếu schema version. Khi execute, engine kiểm tra schema hiện tại có tương thích với version lúc compile không. Nếu không, compile lại theo migration rõ ràng hoặc từ chối với diagnostic.

Không âm thầm dùng schema mới để diễn giải expression cũ khi semantics có thể thay đổi.

## 5. Phân biệt schema version với schema content hash

Version là nhãn quản lý thay đổi; content hash xác nhận nội dung cụ thể. Hai schema có thể cùng version do lỗi phát hành nhưng khác nội dung. Ngược lại, schema có thể được serialize khác thứ tự field nhưng semantics không đổi.

Một artifact compile có thể lưu:

- Schema ID.
- Schema version.
- Canonical schema hash.
- Language version.
- Extension registry fingerprint.
- Compiler version.

Canonicalization phải ổn định: thứ tự key, whitespace và format không nên làm hash đổi nếu semantics không đổi. Nhưng canonicalization không được loại bỏ khác biệt như required, nullable, enum set hoặc field visibility.

## 6. Kiểm tra schema trước khi sử dụng

Schema registry hoặc loader nên xác minh:

- Schema parse thành công.
- Schema tuân thủ meta-schema hoặc schema definition được tin cậy.
- ID và version không xung đột.
- Reference chỉ trỏ tới schema được phép.
- Không có reference cycle ngoài policy.
- Kích thước, depth và số lượng field nằm trong budget.
- Type, format và constraint nằm trong tập hỗ trợ.
- Canonical hash khớp metadata đã phát hành.
- Signature/provenance hợp lệ nếu schema đến từ artifact bên ngoài.

Schema không hợp lệ phải bị từ chối trước khi dùng để compile query. Không tự động bỏ qua constraint không hiểu vì điều đó có thể làm nới lỏng validation.

## 7. External schema references và nguy cơ truy cập ngoài ý muốn

Một schema có thể tham chiếu schema khác. Nếu loader tự fetch URL bất kỳ từ schema input, nó có thể tạo SSRF hoặc truy cập file/network không được phép.

Các biện pháp:

- Chỉ resolve reference từ registry hoặc namespace allowlist.
- Không cho request tự cung cấp arbitrary URL/path.
- Tắt remote reference resolution mặc định.
- Giới hạn số reference, depth và tổng kích thước graph.
- Phát hiện cycle.
- Cache theo immutable version/hash.
- Ghi lại provenance của từng dependency.

Nếu cần remote registry, dùng endpoint được cấu hình trước, xác thực TLS và identity của registry, áp dụng timeout, response size limit và policy mạng.

## 8. Schema validation không thay input sanitization ở từng boundary

Schema có thể xác nhận total là Decimal và status là enum, nhưng vẫn cần kiểm soát:

- String length và character policy.
- Numeric range và overflow.
- Collection size.
- Nested object depth.
- Encoding và Unicode normalization.
- Format parser và resource cost.
- Unknown fields.

Không dùng schema chỉ để kiểm tra kiểu rồi cho phép payload lớn hoặc lồng sâu vô hạn. Validation cần resource budget để tránh memory/CPU exhaustion.

Với dữ liệu JSON, cần quyết định rõ unknown property bị từ chối, bỏ qua hay giữ lại. Với cấu hình bảo mật, từ chối field không biết thường an toàn hơn vì typo ở key như requireSignature có thể vô tình làm policy yếu đi.

## 9. Nguồn cấu hình cũng là một trust boundary

Một ứng dụng thường hợp nhất cấu hình từ nhiều nguồn:

~~~text
Built-in defaults
      |
      v
Configuration file
      |
      v
Environment variables
      |
      v
Command-line arguments
      |
      v
Runtime configuration service
      |
      v
Effective configuration
~~~

Đây chỉ là một ví dụ về precedence, không phải thứ tự phù hợp cho mọi hệ thống. Điều quan trọng là phải công bố nguồn nào được phép override nguồn nào, ai có quyền thay đổi và thay đổi có hiệu lực từ thời điểm nào.

Không nên để một nguồn có mức tin cậy thấp ghi đè policy bảo mật do nguồn có mức tin cậy cao hơn quản lý.

## 10. Precedence không đồng nghĩa với trust

Thứ tự ưu tiên chỉ trả lời giá trị nào thắng khi có nhiều giá trị cùng key. Nó không chứng minh nguồn thắng là nguồn được phép quyết định key đó.

Ví dụ:

- Environment variable có thể override log level.
- Tenant config có thể chọn locale hoặc page size trong giới hạn.
- Tenant config không được override authorization policy toàn hệ thống.
- User request không được bật extension chưa được operator phê duyệt.
- Secret chỉ được lấy từ secret manager hoặc nguồn được quản trị rõ ràng.

Nên chia configuration key theo ownership và sensitivity:

| Nhóm | Ví dụ | Nguồn có quyền |
|---|---|---|
| Presentation | Locale, display format | User/tenant trong giới hạn |
| Workload | Page size, feature preference | Tenant policy |
| Operations | Log level, timeout | Operator/deployment |
| Security policy | Allowed fields, extension allowlist | Security/platform owner |
| Secret | API key, private credential | Secret manager |
| Immutable identity | Service ID, environment ID | Deployment/platform |

Không dùng một precedence chain chung cho mọi loại key.

## 11. Gắn provenance cho từng giá trị cấu hình

Effective configuration chỉ cho biết giá trị cuối. Để điều tra, cần biết giá trị đến từ đâu:

~~~text
effective:
  query.timeout = 2s
  source = deployment environment
  config_version = cfg-104
  changed_by = release pipeline
  loaded_at = timestamp
~~~

Provenance có thể ghi:

- Source name/type.
- Source version hoặc revision.
- Actor hoặc deployment identity.
- Thời điểm load.
- Override chain.
- Validation result.
- Signature/hash.

Không đưa secret value vào provenance. Chỉ ghi secret reference/version hoặc fingerprint an toàn, tùy policy.

Provenance giúp trả lời vì sao service đang dùng một timeout, schema hoặc plugin setting cụ thể; cũng giúp xác định thay đổi đến từ deployment, tenant hay runtime config service.

## 12. Hợp nhất cấu hình cần semantics rõ

Các kiểu merge khác nhau có thể tạo kết quả rất khác:

- Scalar: thường thay thế toàn bộ giá trị.
- Map/object: merge đệ quy hoặc thay toàn bộ object.
- List: append, replace hoặc merge theo key.
- Set: union hoặc replace.
- Null: xóa key, gán null hay bỏ qua.

Ví dụ:

~~~yaml
base:
  extensions:
    - core.equals
    - core.contains

tenant:
  extensions:
    - tenant.shipping-status
~~~

Nếu list được append, tenant nhận cả hai extension lõi và extension riêng. Nếu list được replace, tenant có thể vô tình bỏ mất extension lõi. Với allowlist bảo mật, merge semantics cần được chọn tường minh và test; không dựa vào hành vi mặc định của thư viện config.

Một số key nên chỉ cho phép thu hẹp quyền. Ví dụ tenant policy có thể loại field khỏi tập được phép nhưng không thể thêm field nhạy cảm ngoài policy tối đa của hệ thống.

## 13. Fail closed với cấu hình bảo mật

Nếu config chứa key không hợp lệ hoặc policy không thể parse, hệ thống cần có hành vi xác định:

- Từ chối startup hoặc reload nếu policy cốt lõi không hợp lệ.
- Giữ snapshot hợp lệ gần nhất nếu policy vận hành cho phép và có cảnh báo rõ.
- Không tự chuyển sang permissive default.
- Không bỏ qua signature failure.
- Không tự bỏ qua unknown security setting.

Fail closed không có nghĩa mọi lỗi config đều phải tắt toàn bộ service. Có thể giữ last-known-good snapshot nếu nó còn hợp lệ, nhưng phải ghi nhận trạng thái stale, cảnh báo và quy định thời gian tối đa được phép dùng.

## 14. Secret không phải cấu hình thông thường

Secret như API key, password, private key và credential database cần lifecycle riêng:

- Lưu trong secret manager hoặc kho được quản trị.
- Cấp quyền theo workload identity và nguyên tắc least privilege.
- Không commit vào source control hoặc file cấu hình công khai.
- Không ghi vào log, trace, error message hoặc metric.
- Hạn chế thời gian sống và hỗ trợ rotation.
- Không đưa secret vào cache key hoặc compiled AST.
- Không serialize secret vào debug dump.

Configuration file nên giữ reference tới secret, không chứa raw value nếu có thể. Khi resolve, secret chỉ nên tồn tại trong memory ở phạm vi cần thiết và được bảo vệ khỏi accidental logging.

## 15. Rotation và reload secret

Khi secret được rotate:

1. Secret manager phát version mới.
2. Workload có quyền lấy version mới.
3. Client tạo hoặc refresh credential theo lifecycle hỗ trợ.
4. Health check xác nhận credential mới hoạt động.
5. Credential cũ được thu hồi theo policy.

Không log secret để chứng minh rotation thành công. Ghi secret version/reference và kết quả xác thực an toàn.

Nếu một transaction hoặc connection pool giữ credential cũ, cần quy định cách refresh connection. Rotation không nhất thiết có hiệu lực ngay trên mọi connection đang mở.

## 16. Signed configuration và artifact integrity

Khi schema/config/plugin artifact được phát hành qua pipeline, chữ ký số hoặc attestation có thể giúp xác minh artifact đến từ publisher được chấp nhận và chưa bị thay đổi.

Một quy trình khái niệm:

~~~text
Trusted build/release pipeline
          |
          v
Canonical artifact + metadata
          |
          v
Sign / attest
          |
          v
Artifact registry
          |
          v
Runtime verifies publisher + digest + policy
          |
          v
Load approved artifact
~~~

Signature verification cần kiểm tra trust root, algorithm policy, key status, artifact digest và metadata ràng buộc. Chỉ kiểm tra chữ ký mà không kiểm tra publisher identity hoặc artifact identity là chưa đủ.

Signature hợp lệ chứng minh artifact được ký bởi một key được tin cậy theo policy; nó không chứng minh nội dung an toàn hoặc không có bug. Review, testing và least privilege vẫn cần thiết.

## 17. Kiểm soát nguồn cấu hình trong deployment

Một deployment nên có nguồn sự thật rõ:

- Infrastructure/deployment configuration được review.
- Runtime config service có authentication và authorization.
- Tenant config được scope theo tenant.
- Feature flag có owner, expiry và audit.
- Security policy được quản lý bởi nhóm có quyền.
- Secret được tham chiếu từ secret manager.

Không cho application tự tải file từ đường dẫn do request truyền vào. Không cho tenant thay đổi global config. Không để feature flag tắt validation hoặc authorization nếu không có quy trình đặc biệt được kiểm soát.

## 18. Snapshot cấu hình bất biến cho một lần thực thi

Nếu cấu hình thay đổi giữa lúc compile và execute, một query có thể được compile theo schema/extension version A nhưng chạy bằng registry B.

Nên tạo immutable configuration snapshot:

~~~text
Request accepted
      |
      v
Capture config snapshot C42
      |
      +--> schema version 8
      +--> extension registry hash H9
      +--> policy version 17
      +--> backend capability version 4
      |
      v
Compile and execute against C42
~~~

Mọi bước của một logical operation nên dùng cùng snapshot hoặc xác minh tương thích khi chuyển phase. Nếu snapshot hết hạn hoặc dependency bị thu hồi khẩn cấp, engine cần có policy cancellation/revalidation.

Snapshot giúp tái lập và audit; nó không thay thế kiểm tra authorization tại thời điểm cần thiết nếu quyền có thể bị thu hồi.

## 19. Extension/plugin làm tăng bề mặt tấn công

Extension có thể bổ sung:

- Function hoặc operator DSL.
- AST node và visitor.
- SQL renderer.
- Data source connector.
- Custom serializer.
- Rule action hoặc controller hook.

Extension chạy trong process có thể có quyền tương đương application nếu không được giới hạn. Một plugin không đáng tin có thể đọc dữ liệu, truy cập network/filesystem, tiêu thụ CPU/memory hoặc can thiệp vào classpath.

Chỉ nạp extension cần thiết, từ nguồn được phê duyệt, với version và capability cụ thể. Không cho user DSL chỉ định class name hoặc URL để runtime tải plugin tùy ý.

## 20. Plugin allowlist và registry

Extension registry nên là danh sách được quản lý:

~~~yaml
extensions:
  - id: core.equals
    version: 1.2.0
    artifact: registry.example/core-equals
    digest: sha256:...
    capabilities:
      - expression.operator
  - id: commerce.interval-overlap
    version: 2.0.1
    artifact: registry.example/commerce-interval
    digest: sha256:...
    capabilities:
      - expression.operator
      - sql.postgresql
~~~

Đây là ví dụ cấu hình, không phải format chuẩn bắt buộc. Registry cần:

- Extension ID ổn định và namespace.
- Version chính xác hoặc range đã được policy cho phép.
- Artifact digest.
- Publisher identity.
- Capability list.
- Dependency list.
- Compatibility metadata.
- Approval status và revocation state.

Từ chối extension không có trong allowlist. Không resolve dependency theo latest ở runtime vì cùng một deployment có thể nạp các phiên bản khác nhau theo thời điểm.

## 21. Supply-chain security cho extension

Trước khi nạp plugin, xác minh:

- Artifact đến từ registry được phép.
- Digest khớp artifact đã phê duyệt.
- Signature/attestation hợp lệ.
- Publisher key còn trusted và chưa bị revoke.
- Dependency graph không chứa package bị cấm.
- Version không vi phạm policy.
- Vulnerability/license policy đã được áp dụng.
- Artifact đã qua build/test/review phù hợp.

Lockfile hoặc manifest bất biến giúp tái lập chính xác tập plugin. Không dùng tên package đơn thuần làm identity vì artifact cùng tên có thể thay đổi nội dung.

Nếu registry hoặc network không khả dụng, không tải một bản thay thế tùy ý. Dùng artifact đã cache nếu digest/signature còn hợp lệ và policy cho phép; nếu không, từ chối load.

## 22. Chữ ký không thay sandbox

Chữ ký xác minh nguồn gốc và tính toàn vẹn. Nó không hạn chế hành vi runtime của plugin.

Một plugin được ký bởi publisher hợp lệ vẫn có thể:

- Có lỗi bảo mật.
- Gọi network ngoài dự kiến.
- Đọc dữ liệu quá rộng.
- Tạo thread không giới hạn.
- Giữ memory hoặc file handle.
- Thực hiện side effect ngoài contract.

Cần kết hợp publisher trust với capability restriction, process isolation, resource quotas, review và monitoring.

## 23. Java ClassLoader không phải sandbox bảo mật

ClassLoader giúp quản lý namespace và phiên bản class; nó không phải ranh giới cô lập đủ mạnh cho code không tin cậy. Một plugin chạy trong cùng JVM thường có thể truy cập các API và tài nguyên mà process có quyền.

Các biện pháp phù hợp:

- Chỉ nạp code tin cậy trong cùng process.
- Chạy extension không tin cậy trong process/container riêng.
- Giới hạn filesystem, network, identity và syscall ở cấp OS/container.
- Dùng protocol dữ liệu hẹp giữa host và plugin process.
- Đặt CPU/memory/time budget.
- Có health check, restart và termination policy.

Không dựa vào việc ẩn class hoặc dùng package-private để coi plugin là an toàn.

## 24. Capability-based extension API

Thay vì cấp plugin quyền truy cập toàn bộ application context, truyền vào capability cụ thể:

~~~java
interface ExtensionContext {
    Clock clock();
    ApprovedDataReader dataReader();
    StructuredLogger logger();
}
~~~

Đây là interface minh họa. Plugin chỉ nhận những capability cần cho chức năng của nó. Nếu extension chỉ tính toán trên input, không cấp network client, filesystem hoặc database connection.

Capability nên:

- Có scope rõ theo tenant/request nếu cần.
- Kiểm tra authorization ở host.
- Áp dụng timeout và resource budget.
- Không cho plugin tự nâng quyền.
- Ghi nhận truy cập nhạy cảm.
- Có versioned contract.

Nếu plugin cần truy cập dữ liệu, host nên cung cấp API đã lọc và kiểm soát thay vì object repository tổng quát.

## 25. Function metadata và effect classification

Extension function nên khai báo metadata:

| Thuộc tính | Ý nghĩa |
|---|---|
| ID/version | Định danh ổn định |
| Signature | Kiểu tham số và kết quả |
| Pure | Không tạo side effect |
| Deterministic | Cùng input/context cho cùng output |
| Context-dependent | Phụ thuộc clock, principal hoặc environment |
| Capabilities | Quyền cần thiết |
| Backend support | Evaluator/renderer được hỗ trợ |
| Resource cost | Budget hoặc complexity estimate |
| Null policy | Cách xử lý null/missing |

Optimizer có thể reorder, cache hoặc bỏ qua function thuần/deterministic theo semantics. Function đọc clock hoặc gọi network không được đánh dấu pure chỉ để được tối ưu.

Nếu một function có side effect, nên chuyển nó thành action command riêng và thực thi tại effect boundary có retry/idempotency policy.

## 26. Không để DSL input điều khiển class loading

Một expression chỉ nên tham chiếu function/operator đã đăng ký trong schema/registry:

~~~text
commerce.overlaps(slot, requestedRange)
~~~

Không nên cho phép cú pháp kiểu:

~~~text
invoke("some.package.Class", "methodName", arguments)
~~~

hoặc nhận class name, file path, URL từ user rồi nạp vào runtime. Cách đó biến DSL thành cơ chế thực thi code tổng quát và phá vỡ allowlist/capability boundary.

Tên extension phải được resolve qua registry bất biến của configuration snapshot, không qua reflection tự do theo từng request.

## 27. Dependency graph và compatibility của plugin

Plugin có thể phụ thuộc extension khác hoặc API host:

~~~text
commerce.shipping-rule
      |
      +--> core.expression-api >= 2
      |
      +--> commerce.address-types = 3.1
~~~

Loader cần xác minh:

- Dependency tồn tại.
- Version range được thỏa.
- Không có dependency cycle ngoài policy.
- API contract tương thích.
- Tập plugin không có ID collision.
- Thứ tự khởi tạo xác định nếu có dependency.

Không cho plugin tự thay thế core operator cùng ID. Collision phải làm registry load thất bại hoặc yêu cầu namespace/priority đã được phê duyệt.

## 28. Atomic loading và immutable registry

Không cập nhật registry đang được request sử dụng từng phần. Một cách an toàn:

1. Tải manifest và artifacts vào staging.
2. Xác minh signature, digest và dependency.
3. Kiểm tra API compatibility và capability.
4. Khởi tạo extension trong môi trường kiểm soát.
5. Chạy conformance/smoke tests.
6. Tạo registry snapshot mới.
7. Atomically chuyển traffic sang snapshot mới.
8. Giữ snapshot cũ cho request đang chạy hoặc rollback theo policy.

Nếu bất kỳ bước bắt buộc nào thất bại, không publish registry một phần. Request nên dùng một snapshot nhất quán trong suốt lifecycle.

## 29. Revocation và xử lý extension bị thu hồi

Một extension có thể bị thu hồi do lỗ hổng hoặc publisher key bị compromise. Cần policy:

- Ngừng nhận request compile mới dùng extension đó.
- Đánh dấu compiled artifact phụ thuộc extension là invalid.
- Hủy hoặc cho phép request đang chạy hoàn tất theo mức độ rủi ro.
- Chặn tải artifact từ cache nếu digest bị revoke.
- Triển khai phiên bản thay thế đã được phê duyệt.
- Audit các operation đã chạy với extension bị ảnh hưởng.

Không chỉ xóa package khỏi registry rồi giả định mọi process đã ngừng sử dụng class đã load. Một số runtime không unload class hoặc plugin an toàn; có thể cần restart process/container để loại bỏ code đã nạp.

## 30. Resource isolation cho plugin

Plugin có thể gây cạn tài nguyên dù không truy cập dữ liệu nhạy cảm. Áp dụng:

- CPU time hoặc execution deadline.
- Memory limit.
- Số thread/task.
- Số network call và byte.
- File descriptor và storage quota.
- AST node hoặc output size limit.
- Queue/concurrency limit.
- Cancellation và forced termination.

Giới hạn phải được thực thi ở lớp có thể cưỡng chế. Một counter trong plugin tự khai báo không đủ nếu plugin có thể bỏ qua nó. Với code không tin cậy, process/container boundary cho phép OS áp dụng quota mạnh hơn.

## 31. Cấu hình feature flag và extension rollout

Feature flag có thể bật/tắt extension theo tenant hoặc environment. Cần:

- Owner rõ ràng.
- Default an toàn.
- Scope và targeting rule.
- Expiry/cleanup date.
- Audit ai thay đổi.
- Rollout percentage nếu phù hợp.
- Rollback procedure.
- Compatibility với saved expression.

Không dùng feature flag để bypass authorization hoặc signature verification. Nếu flag làm thay đổi semantics của expression đã lưu, version hoặc snapshot phải ghi nhận trạng thái flag được dùng khi compile/execute.

## 32. Audit và provenance cho schema/config/extension

Đối với mỗi lần load hoặc thay đổi, nên ghi:

- Artifact ID và version.
- Digest/hash.
- Publisher/source identity.
- Signature verification result.
- Actor/deployment identity.
- Approval/change reference.
- Load time và active snapshot ID.
- Dependency versions.
- Validation result.
- Rollback/revocation event.

Audit không cần chứa raw secret hoặc toàn bộ plugin binary. Ghi metadata đủ để tái lập artifact và xác định nguồn.

## 33. Ví dụ Java: chỉ đăng ký extension đã được phê duyệt

Pseudocode:

~~~java
ExtensionManifest manifest = manifestStore.load(extensionId);

approvalPolicy.requireApproved(manifest.id(), manifest.version());
signatureVerifier.verify(manifest.artifact(), manifest.signature());
digestVerifier.requireMatch(manifest.artifact(), manifest.sha256());
compatibilityChecker.requireCompatible(manifest, hostApiVersion);
capabilityPolicy.requireAllowed(manifest.capabilities());

Extension extension = trustedExtensionLoader.load(manifest.artifact());
extensionRegistryBuilder.register(manifest.id(), manifest.version(), extension);
~~~

Đây là pseudocode minh họa thứ tự kiểm tra, không phải API thư viện cụ thể. Trong production, verification phải áp dụng cho đúng bytes được load; tránh tình trạng kiểm tra file một lần rồi loader đọc một file khác đã bị thay thế. Registry chỉ được publish sau khi toàn bộ staging thành công.

## 34. Ví dụ cấu hình policy có nguồn và version

~~~yaml
configuration:
  id: declarative-runtime
  version: 42
  schema:
    id: commerce.order-filter
    version: 3
    digest: sha256:...
  extensions:
    allowlist:
      - core.equals@1.2.0
      - commerce.interval-overlap@2.0.1
  security:
    rejectUnknownFields: true
    allowDynamicClassLoading: false
    requireSignedExtensions: true
  provenance:
    source: deployment-release
    revision: release-2026-12-09
~~~

Đây là ví dụ minh họa. Security policy nên được quản lý bởi nguồn có quyền, validate bằng schema tin cậy và không cho tenant override các key như allowDynamicClassLoading hoặc requireSignedExtensions.

## 35. Kiểm thử schema và configuration security

Test nên bao gồm:

- Schema hợp lệ và không hợp lệ.
- Field không nằm trong allowlist.
- Unknown property và nullability.
- Reference ngoài registry hoặc reference cycle.
- Schema version/hash mismatch.
- Breaking schema migration.
- Configuration precedence theo từng key class.
- Tenant config cố override global security policy.
- Merge list/object và null semantics.
- Invalid security key phải fail closed.
- Secret không xuất hiện trong log, trace hoặc error.
- Provenance được giữ qua reload.
- Snapshot không đổi trong một logical operation.

Fuzz test parser/schema validator và kiểm tra resource limits với input sâu/lớn. Integration test xác minh runtime thực sự dùng schema/config snapshot đã được phê duyệt.

## 36. Kiểm thử extension loading và supply chain

Các ca cần kiểm tra:

- Extension nằm trong allowlist và signature hợp lệ.
- Artifact digest không khớp.
- Signature không hợp lệ hoặc key bị revoke.
- Publisher không được tin cậy.
- Dependency thiếu hoặc version conflict.
- Extension ID collision.
- Host API không tương thích.
- Capability vượt policy.
- Plugin khởi tạo thất bại.
- Plugin vượt CPU/memory/deadline.
- Registry staging lỗi không làm hỏng registry đang active.
- Rollback trở lại snapshot hợp lệ.
- Revocation chặn load mới và invalidate compiled artifact phù hợp.

Test phải xác minh bytes được kiểm tra chính là bytes được load. Cũng cần test khi registry/network unavailable để đảm bảo hệ thống không tải package thay thế tùy ý.

## 37. Những lỗi thiết kế thường gặp

- Dùng reflection để expose toàn bộ domain object cho DSL.
- Coi schema hợp lệ đồng nghĩa caller được phép đọc field.
- Không version hóa schema và extension registry.
- Resolve schema reference từ URL/path tùy ý.
- Dùng một precedence chain cho mọi config key.
- Để tenant override security policy toàn hệ thống.
- Merge allowlist list theo cách không được định nghĩa.
- Dùng permissive default khi security config parse lỗi.
- Lưu secret trong file cấu hình, log hoặc compiled artifact.
- Chỉ kiểm tra chữ ký mà không kiểm tra publisher và digest.
- Coi signed plugin là code an toàn.
- Coi Java ClassLoader là sandbox.
- Cho request truyền class name hoặc plugin URL.
- Resolve dependency theo latest tại runtime.
- Publish registry mới từng phần.
- Không có revocation/rollback cho extension.
- Không giới hạn resource của plugin.
- Cache compiled plan mà không gắn schema/policy/registry version.

## 38. Checklist kiểm soát schema, config và extension

Trước khi đưa engine vào production, hãy xác nhận:

1. Schema công khai có allowlist field/type rõ không?
2. Schema validation, name resolution và authorization có tách riêng không?
3. Schema có ID, version, canonical hash và compatibility policy không?
4. External reference chỉ resolve từ registry/namespace được phép không?
5. Input có giới hạn size, depth, cardinality và format cost không?
6. Configuration key có owner, sensitivity và source precedence riêng không?
7. Tenant/user config có bị giới hạn khỏi global security policy không?
8. Merge semantics cho scalar, map, list, null đã được định nghĩa chưa?
9. Secret có nằm trong secret manager và được redaction không?
10. Provenance có ghi source, revision, actor và active snapshot không?
11. Config snapshot có bất biến trong một logical operation không?
12. Extension có allowlist, namespace, exact version và digest không?
13. Signature/publisher/dependency compatibility đã được xác minh chưa?
14. Plugin capability có được giới hạn theo nguyên tắc least privilege không?
15. Code không tin cậy có được cô lập bằng process/OS boundary không?
16. Dynamic class loading từ DSL input có bị cấm không?
17. Registry loading có atomic, có rollback và revocation không?
18. CPU/memory/network/output budget của plugin có được cưỡng chế không?
19. Schema/config/extension có audit và conformance tests không?
20. Compiled artifact có ràng buộc schema, policy và registry fingerprint không?

Kiểm soát schema, nguồn cấu hình và extension loading là nền tảng bảo mật của một engine khai báo. Schema allowlist giới hạn cấu trúc và symbol được expose; authorization quyết định principal nào được dùng chúng; configuration provenance cho biết giá trị đến từ nguồn nào; immutable snapshot giữ semantics nhất quán; extension registry xác định code nào được phép tham gia. Kết hợp versioning, signature/digest verification, capability restriction, isolation, audit và rollback giúp hệ thống mở rộng DSL mà không biến cấu hình hoặc plugin thành một con đường vượt qua ranh giới tin cậy.
