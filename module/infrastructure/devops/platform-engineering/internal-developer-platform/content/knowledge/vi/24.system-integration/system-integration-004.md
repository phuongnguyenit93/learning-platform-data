# Phiên bản hóa hợp đồng tích hợp và kiểm tra khả năng tương thích

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Để các thành phần này phối hợp được, IDP phải tích hợp với source control, CI/CD, cloud provider, Kubernetes, service catalog, secret manager, identity provider, hệ thống quan sát và nhiều dịch vụ nội bộ khác. Mỗi tích hợp đều dựa trên một hợp đồng: cấu trúc request/response, message schema, protocol, quyền truy cập và hành vi được cam kết.

Khi provider hoặc consumer thay đổi, hợp đồng có thể không còn tương thích. Một API thêm trường bắt buộc, một event đổi kiểu dữ liệu hoặc một webhook thay đổi cách retry đều có thể làm hỏng tích hợp dù các service vẫn chạy. Vì vậy, hợp đồng cần có version rõ ràng, owner, nguồn sự thật, chính sách thay đổi và kiểm tra tự động trước khi phát hành.

## 1. Hợp đồng tích hợp là gì?

Hợp đồng tích hợp (integration contract) mô tả cách hai hoặc nhiều hệ thống trao đổi dữ liệu và phối hợp hành vi. Hợp đồng không chỉ là danh sách endpoint hoặc schema; nó còn bao gồm các quy tắc mà consumer có thể dựa vào.

Một hợp đồng có thể xác định:

- Operation, endpoint, method và protocol.
- Request, response, headers, query parameters và payload schema.
- Event name, message envelope, schema và delivery semantics.
- Authentication, authorization và permission scope.
- Error codes, retryability và idempotency behavior.
- Timeout, rate limit, pagination và ordering guarantees.
- Versioning, compatibility policy và deprecation timeline.
- SLO hoặc các giới hạn vận hành mà consumer cần biết.

Ví dụ, một API `CreateEnvironment` không chỉ cần định nghĩa các trường `name` và `region`. Consumer còn cần biết request có idempotent không, khi nào trả `202 Accepted`, cách theo dõi provisioning, lỗi quota được biểu diễn thế nào và một request có thể chạy trong bao lâu.

### Producer, consumer và contract owner

- **Producer/provider:** hệ thống cung cấp API, event hoặc capability.
- **Consumer/client:** hệ thống gọi API, nhận event hoặc phụ thuộc vào capability.
- **Contract owner:** nhóm chịu trách nhiệm định nghĩa, công bố và duy trì hợp đồng.
- **Integration owner:** người hoặc nhóm chịu trách nhiệm triển khai kết nối ở một phía.

Một service có thể vừa là producer vừa là consumer. Ví dụ, IDP cung cấp API tạo environment cho portal, đồng thời gọi Kubernetes API để thực hiện cấp phát. Cần ghi nhận owner ở cả hai đầu để biết ai đánh giá thay đổi và ai xử lý khi compatibility test thất bại.

## 2. Các loại hợp đồng thường gặp trong IDP

IDP thường tích hợp qua nhiều kiểu giao tiếp; mỗi kiểu có cách version hóa và kiểm tra riêng.

| Loại hợp đồng | Ví dụ | Định dạng mô tả phổ biến |
|---|---|---|
| Synchronous HTTP API | Tạo service, lấy catalog, kiểm tra policy | OpenAPI |
| Asynchronous event | `ServiceCreated`, `DeploymentFailed`, `EnvironmentDeleted` | AsyncAPI, JSON Schema, Avro, Protobuf |
| Webhook | CI/CD thông báo pipeline completion hoặc repository event | OpenAPI/schema riêng và webhook delivery rules |
| RPC | Service-to-service qua gRPC | Protobuf service/message definitions |
| Resource/configuration API | Khai báo desired state cho environment hoặc runtime profile | JSON Schema, CRD OpenAPI schema |
| File/artifact exchange | SBOM, deployment manifest, package metadata | JSON, YAML, OCI metadata hoặc schema chuyên biệt |

Không nên dùng cùng một chiến lược version cho mọi loại hợp đồng. HTTP API có thể dùng URL path hoặc media type; event có thể version schema trong registry; Protobuf có quy tắc field number; resource API có thể version `apiVersion`. Điều quan trọng là consumer biết cách xác định version và hệ thống có quy tắc tương thích được kiểm thử.

## 3. Nguồn sự thật và quản lý contract

Hợp đồng nên được quản lý như một artifact có phiên bản trong repository hoặc contract registry. Không nên để tài liệu, code và cấu hình gateway tự phát triển thành ba định nghĩa khác nhau.

Một contract registry hoặc repository có thể lưu:

- Contract ID và version.
- Loại giao tiếp và protocol.
- Producer, consumer chính và owner.
- Schema hoặc API definition.
- Compatibility policy.
- Changelog và migration guide.
- Trạng thái: draft, active, deprecated hoặc retired.
- Test evidence và thời điểm xác minh gần nhất.
- Liên kết tới source code, pipeline và service catalog.

### Contract-first và code-first

**Contract-first** bắt đầu từ định nghĩa hợp đồng, review schema và semantics rồi mới triển khai producer/consumer. Cách này hữu ích khi nhiều team cùng phát triển hoặc API là sản phẩm dùng chung.

**Code-first** bắt đầu từ code hoặc interface rồi sinh contract. Cách này có thể phù hợp với một số framework, nhưng cần kiểm tra artifact được sinh có đầy đủ semantics và không bị lệch khỏi hành vi thực tế.

Hai cách có thể kết hợp. Dù chọn cách nào, pipeline nên kiểm tra contract đã công bố so với contract mới và kiểm tra implementation có đáp ứng contract đó không.

### Ví dụ OpenAPI

```yaml
openapi: 3.1.0
info:
  title: IDP Environment API
  version: 2.1.0
paths:
  /v2/environments:
    post:
      operationId: createEnvironment
      summary: Tạo môi trường cho một service
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [serviceId, environmentType]
              properties:
                serviceId:
                  type: string
                environmentType:
                  type: string
                  enum: [development, test, staging]
                region:
                  type: string
      responses:
        "202":
          description: Yêu cầu đã được tiếp nhận
          content:
            application/json:
              schema:
                type: object
                required: [requestId, statusUrl]
                properties:
                  requestId:
                    type: string
                  statusUrl:
                    type: string
                    format: uri-reference
        "400":
          description: Request không hợp lệ
        "403":
          description: Không đủ quyền
        "409":
          description: Xung đột idempotency hoặc trạng thái tài nguyên
        "429":
          description: Vượt rate limit
```

Đây là ví dụ rút gọn. Contract thực tế cần mô tả security scheme, error body, pagination, timeout, retry, rate limit và semantics của từng trường. `info.version` mô tả phiên bản tài liệu/API theo quy ước của dự án; URL `/v2` là một lựa chọn versioning riêng và cần được quản lý đồng bộ.

## 4. Version hóa hợp đồng

Version giúp producer và consumer biết đang dùng hợp đồng nào, thay đổi nào được hỗ trợ và khi nào cần migration. Có nhiều chiến lược; không có một cách duy nhất phù hợp cho mọi API.

### Version trong URL path

Ví dụ `/v1/services` và `/v2/services`. Cách này dễ nhận biết, định tuyến và quan sát. Nó thường phù hợp khi có thay đổi lớn về semantics hoặc schema và cần chạy song song hai contract. Nhược điểm là có thể tạo nhiều endpoint version cần duy trì và dễ làm người dùng nghĩ mọi thay đổi nhỏ đều cần path mới.

### Version trong header hoặc media type

Consumer có thể gửi version trong header hoặc media type, ví dụ `Accept: application/vnd.platform.environment-v2+json`. Cách này giữ URL ổn định nhưng cần công cụ, gateway và client xử lý rõ ràng. Version phải xuất hiện trong tài liệu và telemetry để operator biết consumer nào còn dùng contract cũ.

### Version trong schema hoặc message envelope

Với event, version có thể nằm trong schema registry subject, message envelope hoặc metadata. Ví dụ:

```json
{
  "eventId": "evt-831a",
  "eventType": "EnvironmentReady",
  "schemaVersion": "2.0",
  "occurredAt": "2026-12-01T10:00:00Z",
  "data": {
    "environmentId": "env-91a2",
    "serviceId": "svc-orders",
    "region": "region-a"
  }
}
```

Version trong envelope giúp consumer biết cách giải mã và xử lý payload. Nếu schema registry đã quản lý version, envelope có thể chứa schema ID thay vì lặp lại toàn bộ thông tin. Cần xác định nguồn sự thật để tránh hai version không đồng bộ.

### Version hóa resource API

Với Kubernetes CRD hoặc resource API, version như `platform.example/v1` cho biết schema của resource. Controller có thể hỗ trợ nhiều version và chuyển đổi về storage version nội bộ. Khi deprecate một version, cần migration và kiểm tra các manifest/client còn sử dụng version đó.

### Semantic Versioning và contract version

SemVer (`MAJOR.MINOR.PATCH`) có thể hữu ích cho schema package, SDK hoặc API contract:

- `MAJOR`: thay đổi không tương thích theo policy.
- `MINOR`: mở rộng tương thích theo policy.
- `PATCH`: sửa lỗi tài liệu/schema mà không thay đổi semantics tương thích.

SemVer không tự quyết định compatibility. Ví dụ, thêm một giá trị enum có thể là thay đổi additive đối với producer nhưng phá consumer có switch exhaustive. Vì vậy, quy tắc version phải đi cùng chính sách schema và test consumer.

## 5. Backward, forward và full compatibility

Khả năng tương thích cần được mô tả từ góc nhìn reader/writer và thứ tự triển khai.

- **Backward compatibility:** consumer hoặc reader cũ tiếp tục xử lý dữ liệu/hành vi từ producer mới trong phạm vi đã cam kết.
- **Forward compatibility:** consumer hoặc reader mới có thể xử lý dữ liệu được tạo bởi producer cũ.
- **Full compatibility:** đáp ứng cả backward và forward compatibility theo định nghĩa của contract/schema policy.
- **Transitive compatibility:** tính tương thích được duy trì qua nhiều version trong chuỗi, không chỉ giữa hai version liền kề.

Các thuật ngữ này thường được dùng trong schema registry, nhưng semantics cụ thể có thể khác theo định dạng và công cụ. Cần công bố rõ policy mà pipeline thực thi.

### Thay đổi thường có thể tương thích

Một số thay đổi thường ít rủi ro hơn nếu schema và consumer tuân thủ quy tắc:

- Thêm field optional có default hợp lệ.
- Thêm operation hoặc endpoint mới mà không đổi operation cũ.
- Thêm response metadata mà consumer được yêu cầu bỏ qua field chưa biết.
- Thêm header tùy chọn không làm thay đổi semantics hiện tại.
- Mở rộng tài liệu hoặc thêm error detail theo cấu trúc đã cam kết.

Tuy nhiên, “thêm field” không tự động an toàn. Consumer dùng strict schema validation có thể từ chối field mới; enum client có thể không chấp nhận giá trị mới; response payload có thể được ký hoặc hash toàn bộ; field optional có thể bị hiểu khác khi default thay đổi. Phải kiểm tra consumer thực tế và policy trước khi phân loại.

### Thay đổi thường có nguy cơ phá vỡ tương thích

- Xóa field, operation, endpoint hoặc event type.
- Đổi tên field hoặc đổi kiểu dữ liệu.
- Biến field optional thành required.
- Đổi đơn vị hoặc ý nghĩa của một giá trị mà không đổi tên/version.
- Đổi enum value hoặc thêm giá trị mà consumer không thể xử lý.
- Đổi error code hoặc retry semantics.
- Đổi authentication requirement hoặc permission scope.
- Giảm timeout, rate limit hoặc giới hạn payload mà consumer đang dựa vào.
- Thay đổi ordering, delivery hoặc idempotency guarantees.

Một thay đổi có thể không phá schema nhưng vẫn phá behavior. Do đó, contract cần bao gồm semantics và operational behavior quan trọng, không chỉ kiểu dữ liệu.

## 6. Quy tắc schema evolution cho API và event

Schema evolution là thay đổi cấu trúc dữ liệu theo thời gian mà vẫn kiểm soát khả năng đọc/ghi giữa các phiên bản.

### Field optional và required

Thêm field mới thường nên bắt đầu dưới dạng optional hoặc có default có ý nghĩa. Producer có thể phát field sau khi consumer đã được cập nhật để hiểu nó. Chỉ chuyển thành required khi đã xác nhận tất cả consumer liên quan gửi field và có version boundary rõ.

Khi bỏ field, quy trình an toàn thường gồm:

1. Ngừng khuyến khích consumer mới dùng field cũ.
2. Thêm field thay thế theo cách tương thích.
3. Producer có thể ghi cả hai trong giai đoạn chuyển tiếp.
4. Chuyển consumer sang field mới.
5. Đo usage và xác nhận không còn consumer quan trọng dùng field cũ.
6. Deprecate rồi mới loại bỏ field cũ trong version phù hợp.

### Kiểu dữ liệu và semantics

Không nên đổi `integer` thành `string` chỉ vì một client muốn định dạng khác. Cần xác định semantics trước, ví dụ ID là opaque string hay số có thứ tự. Tương tự, đổi timestamp từ local time sang UTC, đổi đơn vị `seconds` sang `milliseconds` hoặc đổi ý nghĩa `status=ready` đều là thay đổi contract dù schema có thể vẫn hợp lệ.

Nếu cần thay đổi, hãy thêm field mới có tên và semantics rõ, hỗ trợ giai đoạn chuyển tiếp rồi deprecate field cũ. Đừng tái sử dụng field đã bỏ cho ý nghĩa khác.

### Enum và giá trị chưa biết

Consumer nên có chiến lược xử lý giá trị enum chưa biết nếu contract cho phép mở rộng. Ví dụ, API có thể thêm `SUSPENDED` vào trạng thái environment. Client dùng exhaustive switch có thể lỗi hoặc xử lý sai. Có thể dùng string extensible, unknown/default branch và contract test để kiểm tra behavior.

### Null, missing và default

`null`, field bị thiếu và field có default không nhất thiết tương đương. Schema cần nói rõ:

- Field không xuất hiện nghĩa là giữ giá trị cũ, dùng default hay không xác định?
- `null` có nghĩa xóa, không biết hay không áp dụng?
- Default được áp dụng ở producer, server hay client?
- Khi default thay đổi, consumer cũ có thấy hành vi khác không?

Những semantics này đặc biệt quan trọng với PATCH API và resource declarative. Một thay đổi default có thể làm thay đổi hạ tầng dù không có field nào trong request thay đổi.

## 7. Hợp đồng cho event và webhook

Event-driven integration có producer và consumer triển khai độc lập. Producer có thể phát event khi resource được tạo, deploy hoàn tất hoặc secret bị revoke. Consumer cần biết schema và delivery behavior.

Một event contract nên định nghĩa:

- Event type và schema version.
- Event ID duy nhất và correlation/causation ID.
- Timestamp và quy tắc timezone.
- Producer identity và resource reference.
- Ordering guarantee, partition key và duplicate behavior.
- Delivery semantics: at-most-once, at-least-once hoặc cơ chế cụ thể.
- Retry, backoff, dead-letter và replay policy.
- Retention và schema compatibility mode.

### Event versioning

Có thể giữ một event type và tiến hóa schema tương thích, hoặc tạo event type/version mới khi semantics thay đổi lớn. Không nên thay đổi ý nghĩa của `DeploymentSucceeded` thành “deployment được yêu cầu” thay vì “deployment đã hoàn tất”; nếu semantics thay đổi, cần event type mới.

### Webhook compatibility

Webhook contract cần định nghĩa payload, signature, timestamp, retry policy, timeout, delivery ID và cách xử lý duplicate. Consumer nên xác minh chữ ký, kiểm tra timestamp/replay protection và xử lý idempotently theo delivery ID. Producer cần công bố cách retry và thời gian giữ event trước khi bỏ vào dead-letter hoặc kết thúc delivery.

Thêm header mới thường có thể tương thích, nhưng đổi cách ký payload hoặc đổi thuật toán signature là thay đổi security contract và cần migration. Consumer cần có thời gian hỗ trợ cả cách cũ và mới nếu rollout không đồng thời.

## 8. Contract testing: kiểm tra cả hai phía

Contract testing xác minh producer và consumer tuân thủ hợp đồng đã công bố. Nó bổ sung cho unit test và end-to-end test bằng cách tập trung vào ranh giới tích hợp.

### Consumer-driven contract testing

Consumer-driven contract (CDC) bắt đầu từ nhu cầu thực tế của consumer. Consumer mô tả request/response hoặc message mà nó phụ thuộc; producer chạy verification để xác nhận implementation vẫn đáp ứng các expectations đó.

Ví dụ, portal cần gọi API tạo environment và mong đợi:

- Request có `serviceId` và `environmentType`.
- API trả `202 Accepted` cùng `requestId` và `statusUrl`.
- Lỗi thiếu quyền trả `403` với error code ổn định.
- Lỗi quota có thể được phân loại và hiển thị cho người dùng.

Consumer contract không nên mô tả mọi chi tiết nội bộ của producer. Nó chỉ nên ghi những tương tác mà consumer thực sự cần để tránh khóa chặt implementation.

### Provider contract verification

Producer chạy test với các contract đã đăng ký để xác nhận implementation đáp ứng tất cả consumer được hỗ trợ. Verification có thể dùng provider state setup, test fixture hoặc sandbox. Kết quả cần gắn với provider build, contract version và consumer version.

### Schema compatibility test

Schema registry hoặc CI tool có thể so sánh schema mới với version đã phát hành và áp dụng compatibility mode. Ví dụ:

- Backward: consumer mới đọc dữ liệu cũ.
- Forward: consumer cũ đọc dữ liệu mới.
- Full: đáp ứng cả hai hướng.
- Transitive: so sánh với nhiều version trước đó theo policy.

Các mode này cần được hiểu theo schema format và registry cụ thể. Với OpenAPI, Protobuf, JSON Schema và Avro, quy tắc so sánh không hoàn toàn giống nhau.

### Contract tests không thay thế mọi loại test

Contract test thường không chứng minh latency, throughput, failover, security posture hoặc end-to-end business behavior. Cần bổ sung integration, performance, resilience và security test theo rủi ro. Mock server cũng không thể chứng minh provider production thực sự hoạt động đúng nếu mock không được xác minh với implementation.

## 9. Compatibility gate trong CI/CD

Compatibility check nên là một gate tự động trong pipeline để phát hiện breaking change trước khi publish hoặc deploy.

Một pipeline có thể gồm:

```mermaid
flowchart TD
    CHANGE["Contract change / code change"] --> LINT["Lint and schema validation"]
    LINT --> DIFF["Compare with released contract"]
    DIFF --> COMPAT["Compatibility policy check"]
    COMPAT --> CDC["Consumer contract verification"]
    CDC --> PROVIDER["Provider implementation tests"]
    PROVIDER --> SECURITY["Auth / security contract tests"]
    SECURITY --> PUBLISH["Publish versioned contract"]
    PUBLISH --> DEPLOY["Deploy provider / consumer"]
    COMPAT -. "breaking" .-> REVIEW["Migration plan + approval"]
    CDC -. "failed" .-> FIX["Fix contract or implementation"]
    REVIEW --> MAJOR["New major contract / dual support"]
    FIX --> CHANGE
    MAJOR --> PUBLISH
```

### Các bước kiểm tra

1. Validate syntax và schema.
2. Lint naming, descriptions, examples và security declarations.
3. So sánh với contract đã publish.
4. Phân loại thay đổi tương thích hoặc breaking theo policy.
5. Chạy consumer contract tests.
6. Chạy provider verification và integration tests.
7. Kiểm tra auth, error, retry, idempotency và rate limit behavior.
8. Yêu cầu migration plan/approval nếu thay đổi phá vỡ.
9. Publish artifact bất biến cùng changelog và compatibility report.

Không nên cho phép bỏ qua compatibility gate bằng cách đổi version string hoặc xóa baseline. Exception phải có owner, lý do, phạm vi, thời hạn và người phê duyệt; pipeline cần lưu audit.

### Branch và release policy

Contract chưa publish có thể thay đổi tự do trong nhánh phát triển, nhưng sau khi consumer đã phụ thuộc hoặc version được công bố, thay đổi cần tuân theo compatibility policy. Contract registry nên phân biệt draft, candidate và released để tránh consumer vô tình dùng schema chưa ổn định.

## 10. Versioning và rollout không đồng thời

Trong hệ thống phân tán, producer và consumer thường không deploy cùng lúc. Vì vậy, hợp đồng cần hỗ trợ giai đoạn chạy song song.

Một chiến lược thường dùng:

1. **Expand:** producer hỗ trợ cả contract cũ và mới, hoặc phát thêm field/event mới mà không phá consumer cũ.
2. **Migrate consumers:** nâng cấp consumer theo nhóm, xác minh telemetry và contract tests.
3. **Observe:** theo dõi traffic, version usage, error rate và consumer còn dùng contract cũ.
4. **Deprecate:** công bố mốc ngừng hỗ trợ và hướng dẫn migration.
5. **Contract:** loại bỏ contract cũ sau khi điều kiện đã đạt.

Đây là nguyên tắc expand-and-contract áp dụng cho API/event contract. Với một số thay đổi, có thể cần endpoint hoặc topic song song thay vì một schema mở rộng. Cần tránh dual-write không kiểm soát vì có thể tạo dữ liệu lệch giữa hai phiên bản.

### Version negotiation và capability discovery

Consumer có thể khai báo version hỗ trợ hoặc query capability endpoint để biết provider hỗ trợ gì. Nếu dùng negotiation, cần xác định quy tắc chọn version, fallback và hành vi khi không có giao nhau. Không nên tự động chọn version mới nhất nếu consumer chưa xác nhận tương thích.

### Theo dõi consumer cũ

Telemetry có thể ghi contract version, client version hoặc user-agent đã chuẩn hóa. Với event, có thể theo dõi schema ID và consumer group. Với API, gateway có thể ghi version path/header. Dữ liệu này giúp xác định consumer nào cần migration, nhưng cần tránh ghi thông tin định danh nhạy cảm không cần thiết.

## 11. Deprecation và retirement

Deprecation là thông báo một contract/version sẽ ngừng được khuyến nghị hoặc hỗ trợ. Retirement là thời điểm ngừng phục vụ. Một quy trình rõ ràng giúp consumer có thời gian thay đổi và nhóm nền tảng tránh duy trì vô hạn nhiều version.

Thông báo deprecation nên có:

- Contract ID và version bị deprecate.
- Lý do: security, maintainability, upstream support hoặc semantics.
- Version thay thế và khác biệt quan trọng.
- Migration guide, sample code và test fixture.
- Ngày bắt đầu deprecation và ngày retirement.
- Owner producer và danh sách consumer bị ảnh hưởng.
- Cách xin exception có thời hạn.
- Kênh hỗ trợ và escalation.

Không nên retirement chỉ vì đã phát hành version mới. Cần có bằng chứng consumer đã di chuyển, traffic cũ đã giảm về mức chấp nhận được và không còn dependency quan trọng chưa xử lý. Nếu consumer không có owner hoặc chưa rõ trạng thái, cần đánh dấu unresolved thay vì giả định không còn dùng.

## 12. Bảo mật là một phần của contract

Contract cần mô tả cách xác thực và ủy quyền, không chỉ payload. Một API có thể giữ schema nhưng thay đổi scope từ `environment.create` sang `platform.admin`; đây là thay đổi rất lớn về security semantics.

Những nội dung nên được công bố:

- Authentication mechanism và token audience.
- Permission scope hoặc role cần có.
- Resource ownership và tenant boundary.
- TLS requirement, certificate validation và mTLS nếu áp dụng.
- Secret handling và cách rotate credential.
- Rate limit, abuse protection và audit requirement.
- Data classification và trường nhạy cảm trong payload/log.
- Error behavior không tiết lộ thông tin nội bộ.

Compatibility test cần kiểm tra principal hợp lệ, principal thiếu quyền, token hết hạn, scope sai và truy cập chéo tenant. Một thay đổi permission có thể là breaking change ngay cả khi tất cả API schema tests đều pass.

## 13. Ví dụ thực tế: thay đổi API tạo environment

Giả sử API hiện tại nhận `serviceId`, `environmentType` và trường tùy chọn `region`. Nhóm nền tảng muốn thêm lựa chọn runtime profile và sau đó thay `region` bằng cấu trúc placement.

### Giai đoạn 1: thêm field tùy chọn

Thêm `runtimeProfile` optional với default đã công bố. Consumer cũ không gửi field vẫn hoạt động; consumer mới có thể chọn profile. Pipeline chạy schema diff, CDC và provider verification. Cần xác nhận default không làm thay đổi hành vi hiện tại.

### Giai đoạn 2: giới thiệu placement object

Thêm `placement.region` và hỗ trợ đồng thời trường `region` cũ. Nếu cả hai được gửi, contract định nghĩa precedence hoặc trả validation error khi giá trị xung đột. Consumer chuyển sang `placement.region`.

### Giai đoạn 3: deprecate region cũ

Gateway/telemetry theo dõi consumer còn gửi `region`. Tài liệu thông báo deprecation và migration guide. Khi tất cả consumer quan trọng đã chuyển, trường cũ có thể được loại bỏ trong major contract version hoặc sau support window đã công bố.

Ví dụ request chuyển tiếp:

```json
{
  "serviceId": "svc-orders",
  "environmentType": "staging",
  "region": "region-a",
  "placement": {
    "region": "region-a"
  },
  "runtimeProfile": "standard-service"
}
```

Trong giai đoạn chuyển tiếp, server cần xác định rõ xử lý khi `region` và `placement.region` khác nhau. Không nên âm thầm chọn một giá trị vì điều đó có thể cấp tài nguyên sai vị trí dữ liệu.

## 14. Ví dụ contract test

Một consumer contract có thể mô tả tương tác quan trọng ở dạng JSON/YAML hoặc qua framework CDC. Ví dụ pseudo-test:

```yaml
consumer: developer-portal
provider: idp-environment-api
contract: create-environment
version: 2.1.0
interactions:
  - description: accepted request returns tracking reference
    request:
      method: POST
      path: /v2/environments
      headers:
        Idempotency-Key: request-123
      body:
        serviceId: svc-orders
        environmentType: staging
    response:
      status: 202
      body:
        requestId: req-abc
        statusUrl: /v1/requests/req-abc
  - description: unauthorized caller is rejected
    request:
      method: POST
      path: /v2/environments
      auth: missing-permission
    response:
      status: 403
      body:
        code: FORBIDDEN
```

Đây là ví dụ khái niệm, không phải định dạng bắt buộc của một công cụ CDC. Test thực tế nên tránh khẳng định chi tiết implementation không phải cam kết công khai. Provider verification cần kiểm tra cả response semantics, error mapping và idempotency behavior.

## 15. Quản trị contract và trách nhiệm tổ chức

Một contract cần có owner chịu trách nhiệm về chất lượng và vòng đời. Vai trò có thể gồm:

- **Producer owner:** định nghĩa semantics, phát hành version và duy trì compatibility.
- **Consumer owner:** đăng ký dependency, chạy consumer tests và migration khi cần.
- **Platform integration team:** duy trì registry, tooling, CI gate và template.
- **Security reviewer:** xem xét auth, data classification và security breaking changes.
- **Architecture/API governance:** duy trì naming, versioning và deprecation policy chung.

Không nên để một nhóm governance duyệt mọi thay đổi nhỏ. Có thể tự động hóa thay đổi tương thích theo policy và chỉ yêu cầu review thủ công cho breaking change, security semantics hoặc contract có blast radius lớn.

### Quy tắc quản trị tối thiểu

1. Mọi contract production có owner và nguồn sự thật.
2. Version đã publish là immutable; thay đổi tạo version mới.
3. Compatibility policy được khai báo theo loại contract.
4. Breaking change có migration plan và support window.
5. Consumer quan trọng có contract test hoặc bằng chứng xác minh tương đương.
6. Deprecation có ngày, owner và cách theo dõi consumer.
7. Exception có phạm vi, lý do, approval và expiry.
8. Contract registry và service catalog liên kết hai chiều tới producer/consumer.

## 16. Đo lường chất lượng quản lý contract

Nhóm nền tảng có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Contract inventory coverage | Tỷ lệ integration quan trọng có contract và owner |
| Consumer mapping coverage | Tỷ lệ contract có danh sách consumer hoặc dependency được nhận diện |
| Compatibility test coverage | Tỷ lệ contract có schema diff/consumer/provider verification |
| Breaking change escape rate | Tỷ lệ breaking change lọt qua pipeline và gây lỗi sau phát hành |
| Contract test pass rate | Tỷ lệ consumer/provider verification thành công |
| Deprecated version usage | Số request/message còn dùng version bị deprecate |
| Migration lead time | Thời gian consumer cần để chuyển version |
| Compatibility incident count | Số incident do contract/schema/protocol mismatch |
| Exception age | Thời gian exception còn hiệu lực và chưa được xử lý |
| Contract publication lead time | Thời gian từ thay đổi được review tới khi contract sẵn sàng dùng |

Không nên chỉ tối ưu số lượng contract test. Test quá chặt vào implementation detail có thể tạo false positive và làm consumer khó thay đổi. Chất lượng cần phản ánh việc phát hiện lỗi có ý nghĩa, giảm incident và giúp producer/consumer phối hợp nhanh.

## 17. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Không version hóa contract | Consumer không biết semantics nào đang được cung cấp | Contract ID/version và changelog rõ ràng |
| Coi mọi thay đổi additive là an toàn | Strict client hoặc enum handling có thể bị lỗi | Kiểm tra schema và consumer behavior |
| Chỉ version API path nhưng không version event schema | Consumer event vẫn bị phá vỡ | Version từng contract type phù hợp |
| Dùng tài liệu làm nguồn sự thật nhưng không test implementation | Contract và behavior thực tế lệch nhau | CI validation và provider verification |
| Chỉ test producer hoặc chỉ test consumer | Không phát hiện mismatch ở ranh giới | Consumer-driven và provider verification |
| Không lưu consumer inventory | Không biết ai bị ảnh hưởng khi deprecate | Service catalog, registry và telemetry |
| Thay semantics nhưng giữ tên field/event | Consumer hiểu sai dữ liệu | Field/event mới hoặc major contract version |
| Không định nghĩa null/default/error/retry behavior | Client có cách hiểu khác nhau | Ghi rõ semantics và test các trường hợp biên |
| Bỏ qua security contract | Scope hoặc auth thay đổi mà schema test vẫn pass | Security contract tests và review |
| Retirement khi vẫn còn consumer | Gây gián đoạn tích hợp | Theo dõi usage, owner và migration evidence |

## Câu hỏi tự kiểm tra

1. Integration contract bao gồm những phần nào ngoài request/response schema?
2. Producer, consumer và contract owner có trách nhiệm gì?
3. Khi nào nên dùng URL version, header/media type, schema version hoặc resource `apiVersion`?
4. Backward, forward, full và transitive compatibility khác nhau như thế nào?
5. Vì sao thêm field hoặc enum value vẫn có thể phá consumer?
6. `null`, missing và default cần được định nghĩa ra sao trong contract?
7. Consumer-driven contract testing bổ sung gì cho provider verification?
8. Compatibility gate trong CI/CD nên chạy những bước nào trước khi publish contract?
9. Làm thế nào để rollout contract mới khi producer và consumer không deploy đồng thời?
10. Deprecation và retirement cần evidence nào để tránh xóa contract còn được sử dụng?
11. Vì sao authentication, permission scope, retry và rate limit cũng là một phần của contract?
12. Những metric nào cho biết việc version hóa đang giảm compatibility incident?

Phiên bản hóa hợp đồng tích hợp giúp producer và consumer thay đổi độc lập mà vẫn có quy tắc phối hợp rõ ràng. Khi contract được quản lý như artifact có owner, version và compatibility policy; khi CI kiểm tra schema, consumer expectation và provider implementation; và khi deprecation dựa trên usage thực tế, IDP có thể giảm lỗi tích hợp, hỗ trợ nâng cấp an toàn và duy trì các workflow self-service ổn định.
