# Kiểm thử hợp đồng API, schema và quy tắc kiểm tra dữ liệu

Internal Developer Platform (IDP) kết nối nhiều nhóm developer với các capability như tạo service, cấp database, quản lý secret, triển khai workload và theo dõi operation. Các capability này được truy cập qua portal, CLI, pipeline và API. Nếu mỗi client tự suy đoán request format, kiểu dữ liệu, giá trị mặc định và cách xử lý lỗi, các thành phần sẽ nhanh chóng lệch nhau. Một thay đổi nhỏ ở server có thể làm hỏng template, SDK hoặc pipeline mà platform team không nhận ra trước khi phát hành.

**Kiểm thử hợp đồng API (API contract testing)** xác minh các bên giao tiếp tuân thủ một thỏa thuận đã công bố về request, response, trạng thái, lỗi và hành vi. **Schema testing** kiểm tra cấu trúc và kiểu dữ liệu của thông điệp. **Validation testing** xác minh các quy tắc nghiệp vụ, quyền và điều kiện dữ liệu được chấp nhận hoặc từ chối đúng cách.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, ba lớp kiểm thử này giúp bảo vệ ranh giới giữa developer experience, platform API, adapter và hệ thống bên dưới. Chúng cần xác nhận cả trường hợp hợp lệ lẫn trường hợp bị từ chối, bảo đảm contract tương thích qua các phiên bản và cung cấp phản hồi đủ rõ để developer sửa request mà không cần đoán.

## Phân biệt contract, schema và validation rule

Ba khái niệm có liên quan nhưng giải quyết các câu hỏi khác nhau.

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| API contract | Hai bên thống nhất giao tiếp và hành vi ra sao? | POST tạo service trả 202, operation ID và status URL |
| Schema | Cấu trúc dữ liệu gồm field nào, kiểu gì và giới hạn cú pháp nào? | replicas là integer từ 1 đến 10 |
| Validation rule | Dữ liệu có hợp lệ trong ngữ cảnh nghiệp vụ và policy hiện tại không? | Production database phải bật backup và private network |

Một request có thể đúng schema nhưng vi phạm rule. Ví dụ field replicas là số nguyên hợp lệ, nhưng service tier chỉ cho phép tối đa 4 replica. Ngược lại, một request có thể thỏa nghiệp vụ nhưng sai contract vì client gửi field vào sai vị trí hoặc dùng HTTP method không được hỗ trợ.

Contract còn bao gồm những phần ngoài JSON body:

- HTTP method, path và query parameters.
- Header bắt buộc, content type và version.
- Authentication và authorization requirements.
- Status code và response schema.
- Error format, error code và retry semantics.
- Pagination, filtering và sorting.
- Idempotency và concurrency behavior.
- Async operation lifecycle.
- Rate limit, timeout và deprecation policy.

Vì vậy, chỉ validate JSON body không đủ để kết luận API tương thích.

## Contract-first cho API của IDP

Contract-first là cách thiết kế API bằng cách mô tả interface và semantics trước khi triển khai server hoặc client. Contract trở thành nguồn chuẩn để sinh tài liệu, client SDK, mock server và test.

Một quy trình contract-first thường gồm:

1. Xác định consumer và user journey: portal, CLI, template, pipeline hoặc adapter.
2. Mô tả resource và operation theo ngôn ngữ domain của platform.
3. Định nghĩa request, response, error và lifecycle.
4. Định nghĩa schema và validation constraints.
5. Review security, ownership, versioning và backward compatibility.
6. Sinh mock/client từ contract nếu phù hợp.
7. Viết consumer contract và provider verification.
8. Triển khai API theo contract đã duyệt.
9. Chạy contract suite trong CI và trước release.
10. Công bố thay đổi, deprecation và migration guide.

Contract nên mô tả hành vi có thể quan sát được, không khóa consumer vào implementation nội bộ. Ví dụ client cần biết operation có thể ở trạng thái Queued hoặc Running, nhưng không cần biết server dùng Redis hay database để lưu queue.

### Các artifact thường dùng

| Artifact | Mục đích |
|---|---|
| OpenAPI | Mô tả HTTP API, operation, parameters, schema và response |
| JSON Schema | Xác định cấu trúc và constraint của JSON document |
| AsyncAPI | Mô tả message-driven API, channel, message và protocol |
| Protobuf / gRPC IDL | Mô tả service và message có kiểu cho RPC |
| Consumer contract | Ghi lại tương tác mà một consumer thực sự phụ thuộc |
| Example payload | Cung cấp request/response đại diện để test và onboarding |
| Conformance suite | Bộ test dùng chung để xác minh implementation tuân thủ contract |

Một API có thể dùng nhiều artifact. Ví dụ OpenAPI mô tả REST endpoint, JSON Schema định nghĩa resource document được lưu, còn AsyncAPI mô tả event phát ra sau khi operation hoàn tất. Cần tránh duy trì các bản schema trùng lặp nhưng không có quy trình đồng bộ.

## Xác định ranh giới producer và consumer

Trong API contract testing, producer là thành phần cung cấp API; consumer là thành phần gọi API và phụ thuộc vào một phần hành vi. Một platform API có thể có nhiều consumer: portal, CLI, Backstage plugin, Terraform provider, pipeline và integration adapter.

Consumer không nhất thiết dùng mọi field của response. Contract test nên tập trung vào những tương tác mà consumer thực sự dựa vào. Nếu test buộc consumer kiểm tra toàn bộ response implementation detail, một thay đổi nội bộ vô hại cũng có thể làm test thất bại.

### Provider contract và consumer-driven contract

Có hai hướng kiểm thử bổ sung cho nhau:

- **Provider contract test:** xác minh server tuân thủ contract công khai, gồm schema, status, headers, errors và lifecycle.
- **Consumer-driven contract test:** consumer mô tả request/response mà nó cần; provider xác minh các tương tác đó vẫn được đáp ứng.

Consumer-driven contract hữu ích khi nhiều client phát triển độc lập. Ví dụ CLI cần field operationId và statusUrl; portal cần status, progress và reason; Terraform provider cần resource ID và state attributes. Các consumer có thể công bố kỳ vọng của mình để provider xác minh trước khi deploy.

Không nên để consumer-driven contract trở thành quyền yêu cầu server giữ lại mọi implementation detail. Platform team vẫn cần review contract để bảo đảm nhiều consumer không tạo ra một API phức tạp hoặc mâu thuẫn.

### Contract ownership

Mỗi API contract cần có owner chịu trách nhiệm:

- Định nghĩa semantics và version.
- Review thay đổi breaking.
- Duy trì schema và example.
- Chạy provider verification.
- Thông báo consumer và quản lý deprecation.
- Xử lý incident do contract regression.

Consumer cũng cần có owner cho test và việc nâng cấp SDK hoặc integration. Một contract không có owner dễ trở thành tài liệu lỗi thời.

## Thiết kế schema rõ ràng

Schema mô tả cấu trúc dữ liệu và constraint có thể kiểm tra một cách nhất quán. Với JSON API, JSON Schema là lựa chọn phổ biến; OpenAPI có thể tham chiếu schema để mô tả request và response.

Một schema tốt cần định nghĩa:

- Field bắt buộc và tùy chọn.
- Kiểu dữ liệu, enum và format.
- Minimum/maximum, length và pattern.
- Nullability và semantics của field bị thiếu.
- Object nesting và array item constraints.
- Additional properties có được phép không.
- Các lựa chọn cấu trúc như oneOf/anyOf/allOf.
- Default và read-only/write-only fields.
- Schema version và compatibility expectations.

Ví dụ schema cho yêu cầu tạo workload:

~~~yaml
$schema: https://json-schema.org/draft/2020-12/schema
title: CreateWorkloadRequest
type: object
additionalProperties: false
required:
  - name
  - owner
  - environment
  - runtime
properties:
  name:
    type: string
    minLength: 2
    maxLength: 50
    pattern: "^[a-z][a-z0-9-]+$"
  owner:
    type: string
    minLength: 2
    maxLength: 80
  environment:
    type: string
    enum:
      - development
      - staging
      - production
  runtime:
    type: object
    additionalProperties: false
    required:
      - profile
    properties:
      profile:
        type: string
        enum:
          - web-standard
          - web-high-availability
          - worker-standard
      replicas:
        type: integer
        minimum: 1
        maximum: 10
  labels:
    type: object
    additionalProperties:
      type: string
~~~

Đây là schema minh họa. Các constraint như owner, environment và replica range có thể cần được điều chỉnh theo platform policy. Schema không thể tự chứng minh caller có quyền dùng owner đó hoặc production có capacity.

### Missing, null và default

Một lỗi thiết kế thường gặp là không phân biệt field bị thiếu với field có giá trị null. Ba trường hợp có thể mang semantics khác nhau:

- Field bị thiếu: consumer không cung cấp, server dùng default hoặc giữ giá trị hiện tại.
- Field có null: consumer chủ động yêu cầu xóa hoặc unset nếu contract cho phép.
- Field có giá trị: consumer muốn đặt một giá trị cụ thể.

Với PATCH, phân biệt này đặc biệt quan trọng. Nếu server coi null và missing giống nhau, client có thể vô tình xóa cấu hình hoặc không thể yêu cầu xóa field. Contract phải mô tả rõ semantics.

Default cũng cần được công bố và kiểm thử. Không nên để mỗi SDK tự đặt một default khác nhau. Nếu default thay đổi, đó có thể là thay đổi hành vi dù schema không đổi; cần xem xét compatibility và release notes.

### Unknown fields và strictness

Nếu schema từ chối mọi unknown field, client mới gửi field mới có thể không tương thích với server cũ. Nếu server âm thầm bỏ qua mọi field lạ, lỗi chính tả hoặc field quan trọng có thể bị bỏ qua mà client tưởng đã được áp dụng.

Có thể chọn chiến lược theo loại API:

- Strict validation cho command request quan trọng, để phát hiện field sai hoặc không được hỗ trợ.
- Tolerant reader cho response và event consumer, để bỏ qua field bổ sung không ảnh hưởng semantics.
- Versioned schema cho payload có contract cứng hoặc cần kiểm soát chính xác.
- Warning hoặc validation report cho extension metadata có namespace rõ.

Điều quan trọng là hành vi phải nhất quán và được test. Không nên vừa tuyên bố unknown field bị từ chối vừa triển khai server âm thầm bỏ qua.

## Validation nhiều lớp

Validation nên được thực hiện ở nơi phù hợp với loại quy tắc. Một request đi qua nhiều lớp trước khi tạo side effect.

| Lớp | Kiểm tra | Ví dụ |
|---|---|---|
| Transport | HTTP framing, content type, body size | JSON request có Content-Type phù hợp |
| Parsing | Cú pháp và decoding | JSON hợp lệ, UTF-8 hợp lệ |
| Schema | Kiểu, required, enum, range, pattern | replicas là integer |
| Semantic | Quan hệ giữa các field | minReplicas không lớn hơn maxReplicas |
| Authorization | Caller có quyền với action và resource không? | Developer chỉ tạo service trong team mình |
| Policy | Yêu cầu có đáp ứng guardrails không? | Production cần backup và private network |
| State transition | Hành động có hợp lệ ở trạng thái hiện tại không? | Không resize database đang Deleting |
| Provider constraint | Hệ thống đích có hỗ trợ không? | Region không hỗ trợ plan đã chọn |
| Persistence integrity | Quan hệ và invariant có được bảo đảm không? | Resource name duy nhất trong tenant |

### Thứ tự validation

Một thứ tự thực tế:

1. Giới hạn kích thước request và xác thực content type.
2. Parse payload và xác thực schema.
3. Xác thực authentication và resolve actor.
4. Resolve resource, owner, tenant và environment từ nguồn tin cậy.
5. Kiểm tra authorization.
6. Kiểm tra semantic rules và policy.
7. Kiểm tra state transition, quota và provider capability.
8. Ghi operation hoặc transaction.
9. Trước side effect, kiểm tra lại preconditions có thể thay đổi.

Thứ tự có thể khác tùy kiến trúc và threat model. Ví dụ một số API xác thực token trước khi parse body để tránh tiêu tốn tài nguyên cho request không xác thực; một số lỗi schema có thể được trả trước khi tiết lộ resource có tồn tại hay không. Security review cần quyết định điều gì được lộ ra cho caller.

### Validation phía client và server

Client-side validation cải thiện trải nghiệm bằng cách phản hồi nhanh khi field sai. Tuy nhiên, client có thể bị sửa đổi hoặc bỏ qua. Server-side validation là nguồn quyết định cuối cùng trước khi lưu hoặc thực thi.

Một portal có thể hiển thị replicas tối đa là 4 theo service tier, nhưng API vẫn phải kiểm tra policy vì caller có thể gửi request trực tiếp với replicas=9. Không dựa vào disabled button hoặc form constraint để bảo vệ tài nguyên.

## Kiểm thử quy tắc dữ liệu và semantic validation

Schema kiểm tra cấu trúc; semantic validation kiểm tra ý nghĩa của dữ liệu trong ngữ cảnh. Những rule này thường nằm trong domain service hoặc policy engine và cần được kiểm thử độc lập.

Ví dụ:

- Service name duy nhất trong tenant và không xung đột với reserved name.
- Owner phải tồn tại và caller có quyền đại diện.
- Production workload phải có owner, runbook và health endpoint.
- Min replica không vượt max replica.
- Region phải tương thích với data residency policy.
- Secret reference phải thuộc đúng service/environment.
- Storage size phải nằm trong range của plan.
- Retention period không vượt giới hạn compliance.
- Database không thể xóa khi còn binding quan trọng nếu policy cấm.
- API version và schema version phải tương thích.

### Cross-field validation

Một field riêng lẻ có thể hợp lệ nhưng tổ hợp field lại sai.

Ví dụ:

~~~yaml
runtime:
  minReplicas: 4
  maxReplicas: 2
network:
  exposure: public
data:
  classification: restricted
~~~

Mỗi giá trị có thể đúng kiểu và thuộc enum, nhưng tổ hợp minReplicas > maxReplicas là vô nghĩa; public exposure có thể bị cấm với dữ liệu restricted. Test cần bao gồm rule giữa các field và các rule phụ thuộc metadata bên ngoài.

### Deterministic validation

Cùng một input và cùng một policy/context nên cho cùng một decision. Nếu rule phụ thuộc thời gian, quota hoặc external state, test cần cố định clock và fixture để kết quả có thể lặp lại.

Nên inject clock, identity provider, quota service và provider capability client qua interface testable. Tránh test dựa trên thời gian thực, account thật hoặc dữ liệu thay đổi liên tục nếu mục tiêu là kiểm tra logic deterministic.

## Bộ kỹ thuật kiểm thử contract và validation

Không có một loại test duy nhất đủ bảo vệ API. Nên kết hợp các kỹ thuật theo rủi ro và chi phí.

### Positive tests

Kiểm tra request hợp lệ được chấp nhận và response tuân thủ contract.

Ví dụ:

- Tạo service với tên hợp lệ và plan được hỗ trợ.
- Gửi PATCH thay đổi field cho phép.
- List resources với pagination.
- Retry cùng idempotency key.
- Lấy operation status khi đang chạy và khi hoàn tất.

Positive test nên xác minh cả status code, headers, response schema và side effect cần thiết. Không chỉ kiểm tra HTTP 200/202.

### Negative tests

Kiểm tra request không hợp lệ hoặc không được phép bị từ chối đúng cách.

- Thiếu required field.
- Sai kiểu dữ liệu.
- Enum không được hỗ trợ.
- Field không được phép.
- Caller không có quyền.
- Resource thuộc tenant khác.
- Version conflict.
- State transition không hợp lệ.
- Quota exceeded.
- Provider capability không hỗ trợ.

Negative test cần xác minh không có side effect ngoài ý muốn. Ví dụ request bị Forbidden không được tạo resource dở dang hoặc phát sinh provider operation.

### Boundary-value analysis

Kiểm tra giá trị tại biên và ngay ngoài biên thường tìm được nhiều lỗi hơn việc chọn ngẫu nhiên.

Với replicas từ 1 đến 10, test các giá trị 0, 1, 2, 9, 10 và 11. Với tên dài tối đa 50 ký tự, test 49, 50 và 51 ký tự. Với retention tối đa 35 ngày, test 34, 35 và 36.

Cần test cả biên theo byte và ký tự Unicode nếu contract có giới hạn độ dài. Một chuỗi tiếng Việt có dấu hoặc emoji có thể có số byte UTF-8 khác số ký tự hiển thị.

### Equivalence partitioning

Chia input thành các nhóm có cùng cách xử lý, sau đó chọn đại diện mỗi nhóm:

- Tên hợp lệ, tên sai format, tên reserved.
- Environment được hỗ trợ và environment không hỗ trợ.
- Owner thuộc caller và owner không thuộc caller.
- Plan khả dụng và plan đã deprecated.
- Secret reference đúng scope và sai scope.

Cách này giảm số lượng test nhưng vẫn bao phủ các nhóm hành vi quan trọng.

### Property-based testing

Thay vì chỉ viết một vài input cố định, property-based testing sinh nhiều input và kiểm tra invariant.

Ví dụ property:

- Mọi replica count được chấp nhận phải nằm trong range hiệu lực.
- Resource ID không thay đổi sau update metadata.
- Một idempotency key với cùng payload không tạo resource trùng.
- Request không hợp lệ không tạo provider side effect.
- Response của mọi trạng thái operation đều tuân thủ schema.
- Serialization rồi parsing không làm thay đổi dữ liệu có semantics ổn định.

Khi test tìm được input gây lỗi, framework có thể shrink input thành trường hợp nhỏ hơn để dễ debug. Seed cần được lưu để tái hiện lỗi.

### Fuzz testing

Fuzzing gửi payload bất thường hoặc biến đổi cấu trúc nhằm phát hiện parser crash, denial of service, bypass validation hoặc lỗi xử lý encoding.

Nên tập trung vào:

- JSON nesting quá sâu.
- Chuỗi rất dài.
- Unicode normalization và invalid encoding.
- Number overflow hoặc giá trị rất lớn.
- Duplicate JSON keys.
- Array/object thay thế nhau.
- Null ở vị trí không được phép.
- Content type và body không khớp.
- Query parameter lặp hoặc encoding khác nhau.

Fuzz test cần giới hạn tài nguyên và chạy trong môi trường cách ly. Không dùng payload gây tải không kiểm soát trên production.

### Mutation testing

Mutation testing thay đổi nhỏ trong code validation, ví dụ đổi điều kiện <= thành < hoặc bỏ một authorization check. Nếu test vẫn pass, có thể bộ test chưa phát hiện được lỗi quan trọng.

Mutation testing có chi phí cao; nên áp dụng cho module policy, authorization và validation cốt lõi thay vì mọi đoạn code. Mục tiêu là đánh giá sức mạnh của test, không chạy để đạt một con số coverage hình thức.

## Consumer-driven contract testing

Consumer-driven contract test ghi nhận các tương tác mà client thực sự dùng và xác minh provider đáp ứng chúng.

Ví dụ CLI gọi:

~~~http
POST /v1/workloads
Authorization: Bearer <token>
Content-Type: application/json
Idempotency-Key: create-orders-api-001
~~~

~~~json
{
  "name": "orders-api",
  "owner": "team-commerce",
  "environment": "development",
  "runtime": {
    "profile": "web-standard"
  }
}
~~~

CLI phụ thuộc vào response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-123
Content-Type: application/json
~~~

~~~json
{
  "operationId": "op-123",
  "status": "QUEUED",
  "statusUrl": "/v1/operations/op-123"
}
~~~

Contract test cần xác minh:

- Request được server chấp nhận theo schema.
- Response status là 202 khi operation bất đồng bộ.
- Location và statusUrl đúng định dạng.
- operationId không rỗng và ổn định cho operation.
- Response không lộ secret hoặc internal credential.
- Consumer có thể truy vấn status bằng operation ID.
- Provider giữ đúng error behavior khi request không hợp lệ.

Nếu server đổi tên statusUrl thành operationUrl, contract test sẽ phát hiện client phụ thuộc field cũ. Platform team có thể thêm field mới trước, migrate consumer, rồi deprecate field cũ theo lộ trình.

## Provider verification và contract conformance

Provider verification chạy các contract của consumer hoặc bộ conformance chung trên implementation của server. Nó cần được chạy trên build candidate trước release.

Một conformance suite có thể kiểm tra:

- Mọi endpoint công bố đều có response theo schema.
- Required headers và status code đúng.
- Authentication và authorization được áp dụng.
- Error response có cấu trúc nhất quán.
- Pagination không lặp hoặc bỏ sót item khi dataset ổn định.
- Idempotency giữ semantics khi retry.
- Async operation có state transition hợp lệ.
- Resource lifecycle tuân thủ contract.
- Unknown field và version behavior đúng tài liệu.
- Rate limit và Retry-After hoạt động.
- Deprecated endpoint phát cảnh báo hoặc header đúng contract.

Conformance suite nên độc lập với implementation để adapter hoặc provider mới có thể chạy cùng bộ test. Fixture và expected behavior phải được version hóa.

## Kiểm thử API bất đồng bộ và state machine

Nhiều operation trong IDP kéo dài: provision database, cấp certificate, tạo namespace, deploy workload hoặc rotate secret. Contract cần mô tả trạng thái operation và transition hợp lệ.

Ví dụ state machine:

~~~mermaid
stateDiagram-v2
    [*] --> Accepted
    Accepted --> Validating
    Validating --> Rejected
    Validating --> Queued
    Queued --> Running
    Running --> Verifying
    Verifying --> Succeeded
    Verifying --> Failed
    Running --> PartiallySucceeded
    Running --> CancelRequested
    CancelRequested --> Cancelled
    Running --> Failed
    Succeeded --> [*]
    Failed --> [*]
    Rejected --> [*]
    Cancelled --> [*]
~~~

Test cần kiểm tra:

- Transition được phép và transition bị cấm.
- Operation ID duy nhất và có thể truy vấn.
- Polling trả status schema đúng.
- Retry không tạo operation trùng.
- Cancel chỉ có hiệu lực ở trạng thái hỗ trợ.
- Timeout không bị nhầm với failure của provider.
- Partial success được biểu diễn rõ.
- Event hoặc webhook có thể đến trùng và sai thứ tự.
- Resource state cuối cùng khớp với observed state.
- Operation terminal state không bị đổi trái contract.

Không nên giả định mọi provider có cùng state machine. Adapter có thể ánh xạ provider state sang platform state, nhưng cần giữ provider-specific reason khi nó có ý nghĩa cho operator.

## Kiểm thử schema evolution và backward compatibility

Schema thường thay đổi khi platform bổ sung field, loại bỏ field cũ hoặc thay đổi semantics. Một thay đổi không tương thích có thể làm hỏng client đã triển khai từ trước.

Các thay đổi thường gặp:

| Thay đổi | Rủi ro tương thích | Hướng xử lý |
|---|---|---|
| Thêm optional response field | Thường thấp với tolerant reader | Test client bỏ qua field lạ |
| Thêm required request field | Cao với client cũ | Default, version mới hoặc migration |
| Xóa response field | Cao với consumer đang dùng | Deprecate, đo usage rồi mới xóa |
| Đổi kiểu dữ liệu | Breaking | Version mới và migration |
| Thêm enum value | Có thể breaking với client strict | Open enum hoặc versioned contract |
| Đổi default | Có thể đổi hành vi âm thầm | Release note và explicit value |
| Thu hẹp range | Có thể từ chối request trước đây hợp lệ | Compatibility analysis |
| Đổi error code/status | Có thể làm client xử lý sai | Giữ semantics hoặc version |

### Tolerant reader và strict writer

Tolerant reader giúp consumer bỏ qua field response mới mà nó chưa biết. Strict writer giúp server không nhận request field sai hoặc không hỗ trợ. Tuy nhiên, chiến lược này cần được cân nhắc với enum, security-sensitive fields và data loss.

Không nên bỏ qua field lạ nếu consumer tin rằng field đó đã được áp dụng. Với command API, server có thể từ chối unknown field để tránh typo. Với response, client thường nên bỏ qua field bổ sung nhưng vẫn phải xử lý unknown enum hoặc state một cách an toàn.

### Expand-and-contract

Khi thay đổi schema breaking, có thể dùng chiến lược expand-and-contract:

1. Thêm field mới và hỗ trợ song song field cũ.
2. Server đọc cả hai theo precedence được định nghĩa.
3. Client chuyển sang field mới.
4. Theo dõi usage của field cũ.
5. Thông báo deprecation và thời hạn.
6. Ngừng phát field cũ sau khi consumer đã chuyển.
7. Xóa compatibility code trong một phiên bản phù hợp.

Cần test cả phiên bản server mới với client cũ, server cũ với client mới nếu deployment order có thể xảy ra, và các tổ hợp trong compatibility matrix.

## Kiểm thử validation trong môi trường có policy và quyền

Một API platform không chỉ kiểm tra dữ liệu mà còn quyết định ai được phép tạo hoặc thay đổi resource. Contract test cần bao phủ authorization và policy boundary.

Các tình huống quan trọng:

- Developer thuộc Team A gửi owner Team B.
- Caller có quyền đọc nhưng không có quyền update.
- Token có audience sai hoặc hết hạn.
- Resource nằm ở environment production nhưng caller chỉ có quyền development.
- Request chứa field mass-assignment như admin, owner override hoặc privileged role.
- Secret reference trỏ sang namespace khác.
- Request hợp lệ về schema nhưng vượt quota.
- Policy engine unavailable trong thao tác cần kiểm soát bắt buộc.
- Approval cũ được dùng với resource version hoặc parameters mới.

Test cần xác minh cả response lẫn việc không phát sinh side effect. Một request bị Forbidden nhưng đã tạo database rồi mới báo lỗi vẫn là lỗi nghiêm trọng.

### Validation và chống mass assignment

Không bind toàn bộ JSON body trực tiếp vào persistence model. Client có thể gửi field nội bộ như status, owner override, createdBy hoặc privileged flag. Server cần allowlist field có thể ghi từ client, tách request DTO khỏi internal model và kiểm tra authorization cho từng operation.

Test nên gửi thêm field nhạy cảm hoặc field không được công bố và xác minh server từ chối hoặc bỏ qua theo contract. Với các field bị bỏ qua, response cần tránh tạo ấn tượng rằng giá trị đã được áp dụng.

## Kiểm thử dữ liệu và persistence

Một API có thể validate đúng request nhưng lưu sai dữ liệu hoặc làm mất invariant trong database. Cần kiểm tra cả boundary giữa API và persistence.

Ví dụ:

- Unique constraint theo tenant.
- Foreign key tới owner hoặc service catalog record.
- Transaction atomicity khi tạo resource và operation record.
- Optimistic concurrency qua ETag/resource version.
- Decimal precision và unit conversion.
- Timestamp UTC và timezone semantics.
- Unicode normalization cho tên và identifier.
- Soft delete và retention policy.
- Pagination cursor khi dữ liệu thay đổi.
- Idempotency record và deduplication.

### Kiểm tra unit, timestamp và identifier

Đơn vị phải được ghi rõ. 50 GB và 50 GiB không tương đương; milliseconds và seconds không thể hoán đổi. Test cần xác minh conversion và rounding.

Timestamp nên có timezone rõ, thường lưu UTC và chuyển sang timezone hiển thị ở client. Test daylight saving có thể quan trọng với maintenance window ở các khu vực có thay đổi giờ. Không nên parse chuỗi thời gian mơ hồ như 01/02/2026 nếu contract không định nghĩa format.

Identifier cần có quy tắc normalization và case sensitivity. Nếu service name không phân biệt hoa thường, database unique constraint phải áp dụng cùng semantics. Không để API và database coi hai chuỗi là cùng một tên theo hai cách khác nhau.

## Test environment, mock và provider sandbox

Contract test có thể chạy bằng mock server, fake provider, sandbox hoặc hệ thống thật. Mỗi loại phù hợp một mục tiêu.

| Môi trường | Phù hợp | Giới hạn |
|---|---|---|
| Unit/fake | Mapping, validation và error branch deterministic | Không chứng minh provider thật hoạt động như mock |
| Mock server từ contract | Consumer development và schema conformance | Có thể không mô phỏng side effect đầy đủ |
| Provider sandbox | Auth, API semantics và lifecycle thực tế | Có quota, latency và dữ liệu không ổn định |
| Ephemeral environment | Integration giữa API, DB, queue và controller | Tốn thời gian provision và cleanup |
| Staging | End-to-end gần production | Có thể bị chia sẻ, dữ liệu và cấu hình drift |
| Production synthetic | Xác minh đường đi thật với resource an toàn | Phạm vi rất nhỏ, cần guardrails và không thay test suite |

Không nên chỉ dùng mock cho adapter quan trọng. Mock có thể phản ánh giả định của chính đội viết adapter thay vì behavior thật của provider. Cần chạy một tập integration test với sandbox hoặc test account.

### Test data isolation

Mỗi test hoặc test run nên có tenant, resource prefix hoặc namespace riêng. Cleanup cần idempotent và có TTL để tránh resource rác khi test thất bại.

Không dùng dữ liệu cá nhân hoặc secret production. Test fixture nên được tạo mới, reset hoặc snapshot theo cách deterministic. Nếu test cần data classification, dùng synthetic data có cùng shape nhưng không chứa thông tin thật.

### Test determinism

Để giảm flaky test:

- Cố định clock và random seed khi có thể.
- Không phụ thuộc thứ tự trả về nếu contract không cam kết ordering.
- Poll async operation theo deadline thay vì sleep cố định.
- Dùng condition-based wait và retry có giới hạn.
- Isolate resource và account.
- Ghi lại request/response metadata cùng correlation ID.
- Phân biệt test failure với environment unavailable.

Flaky test làm giảm niềm tin vào CI; nếu test thất bại ngẫu nhiên, developer có xu hướng rerun cho đến khi pass và có thể bỏ qua regression thật.

## Tích hợp vào CI/CD và release gates

Contract và schema test cần chạy sớm, trước khi code đến staging hoặc production. Chi phí sửa lỗi thấp hơn khi phát hiện ngay trong pull request.

Một pipeline minh họa:

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Lint OpenAPI and schemas"]
    B --> C["Schema and example validation"]
    C --> D["Unit tests for validation rules"]
    D --> E["Consumer contract tests"]
    E --> F["Provider verification"]
    F --> G["Security and negative tests"]
    G --> H["Integration tests with sandbox"]
    H --> I["Compatibility matrix"]
    I --> J{"Required gates pass?"}
    J -->|No| K["Block merge or release with reasons"]
    J -->|Yes| L["Build candidate and publish test evidence"]
    L --> M["Staging / canary verification"]
~~~

Có thể phân chia theo thời gian:

- **Pull request:** lint schema, validate examples, unit test, consumer contract và negative tests quan trọng.
- **Merge/build:** provider verification, integration test, database contract và security tests.
- **Nightly:** fuzz/property-based tests, compatibility matrix, sandbox lifecycle và longer-running async tests.
- **Pre-release:** end-to-end, migration compatibility, performance smoke và release gate.
- **Canary/production:** synthetic checks và telemetry guardrails sau deploy.

Không phải test nào cũng cần chạy ở mọi commit. Nhưng contract breaking, authorization regression và schema invalidity cần chặn sớm. Release gate phải dựa trên evidence của đúng build/artifact và test suite version.

### Test evidence

Một test result cần liên kết với:

- Repository và source revision.
- Build ID và artifact digest.
- Contract/schema version.
- Test suite version và runner identity.
- Environment/provider sandbox.
- Thời điểm, kết quả và log reference.
- Policy gate đã áp dụng.

Nếu artifact được build lại, evidence của build cũ không tự động chứng minh artifact mới đã được kiểm tra. Evidence cần bất biến và có thể xác minh.

## Chuẩn hóa lỗi validation và phản hồi cho developer

Một API nên trả lỗi có cấu trúc, ổn định và có thể hành động. Có thể dùng Problem Details theo RFC 9457 hoặc một error envelope nội bộ có semantics tương đương.

Ví dụ response:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
~~~

~~~json
{
  "type": "https://platform.example/problems/validation-error",
  "title": "Request validation failed",
  "status": 422,
  "detail": "The requested runtime profile is not valid for this environment.",
  "instance": "/v1/workloads",
  "code": "PLATFORM_VALIDATION_FAILED",
  "correlationId": "corr-82a1",
  "errors": [
    {
      "field": "runtime.profile",
      "code": "PROFILE_NOT_ALLOWED",
      "message": "web-high-availability is not enabled for development."
    }
  ]
}
~~~

Lỗi nên có:

- Status code và machine-readable error code.
- Field/path liên quan nếu phù hợp.
- Message ngắn và cách khắc phục.
- Correlation ID để support tra cứu.
- Retryable flag hoặc Retry-After khi cần.
- Không lộ secret, stack trace, provider credential hoặc internal topology.

Validation error khác authorization error. Không nên trả thông tin chi tiết về resource thuộc tenant khác chỉ để giải thích vì sao caller không được phép truy cập. Security policy có thể yêu cầu trả NotFound thay Forbidden để tránh resource enumeration.

## Ví dụ end-to-end: tạo workload và database cho orders-api

Giả sử team-commerce tạo orders-api qua IDP. Request bao gồm service name, owner, environment, runtime profile và database offering. API cần kiểm tra schema, policy và khả năng của provider adapter.

### Request

~~~http
POST /v1/workloads
Authorization: Bearer <token>
Content-Type: application/json
Idempotency-Key: create-orders-api-2026-12
~~~

~~~json
{
  "name": "orders-api",
  "owner": "team-commerce",
  "environment": "development",
  "runtime": {
    "profile": "web-standard",
    "replicas": 2
  },
  "dependencies": [
    {
      "type": "postgresql",
      "plan": "development-small",
      "storageGiB": 50
    }
  ]
}
~~~

### Các bước kiểm tra

1. Transport layer kiểm tra content type và body size.
2. Parser xác minh JSON hợp lệ.
3. Schema validator kiểm tra required fields, kiểu, enum, pattern và range.
4. Identity layer xác thực token và resolve actor.
5. Authorization layer xác minh developer thuộc team-commerce và có quyền tạo workload.
6. Semantic validator kiểm tra service name chưa tồn tại trong tenant và runtime profile phù hợp environment.
7. Policy engine kiểm tra quota, private network, backup và data classification.
8. Capability validator kiểm tra adapter hỗ trợ PostgreSQL plan ở region đã chọn.
9. Operation service tạo record và lưu idempotency key.
10. Orchestrator gọi adapter để provision workload và database.
11. Provider verification theo dõi operation đến khi resource Ready.
12. Contract test xác minh response, operation status và service catalog record.

### Response

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-982
Content-Type: application/json
~~~

~~~json
{
  "operationId": "op-982",
  "status": "QUEUED",
  "statusUrl": "/v1/operations/op-982",
  "resource": {
    "id": "svc-204",
    "name": "orders-api"
  }
}
~~~

Test suite cần xác minh response 202, Location header, operation ID và resource reference hợp lệ. Sau đó truy vấn operation status đến terminal state. Khi operation hoàn tất, GET resource phải trả observed state và endpoint/database binding theo contract.

### Negative cases

- Owner không thuộc caller: Forbidden, không provision.
- Environment không được phép: validation/policy error.
- Replica count vượt tier: 422 hoặc policy denial theo contract.
- Plan không khả dụng ở region: CapabilityNotSupported.
- Idempotency key được gửi lại cùng payload: trả cùng operation/resource.
- Idempotency key được dùng với payload khác: Conflict.
- Caller gửi field admin hoặc provider account: từ chối theo strict schema.
- Adapter timeout sau khi provider nhận create: UnknownOutcome và reconcile trước retry.
- Resource version cũ khi update: PreconditionFailed/Conflict.
- Provider trả trạng thái không biết: không tự ánh xạ thành Ready.

Mỗi negative test cần xác minh không có database hoặc workload ngoài ý muốn được tạo, và audit ghi nhận đúng actor, operation và reason code.

## Những sai lầm thường gặp

- **Chỉ test happy path:** không phát hiện bypass authorization, boundary hoặc invalid state.
- **Coi schema là toàn bộ validation:** request đúng cấu trúc vẫn có thể vi phạm policy hoặc nghiệp vụ.
- **Chỉ validate ở client:** API có thể bị gọi trực tiếp với payload tùy ý.
- **Schema và implementation lệch nhau:** OpenAPI nói một kiểu nhưng server thực thi kiểu khác.
- **Không phân biệt missing và null:** PATCH vô tình xóa hoặc giữ giá trị sai.
- **Đổi default mà không test compatibility:** client cũ có hành vi khác dù contract trông không đổi.
- **Từ chối mọi field mới trong response:** client cũ dễ hỏng khi provider bổ sung metadata.
- **Bỏ qua unknown request field:** typo hoặc field nhạy cảm có thể bị xử lý sai.
- **Chỉ dùng mock:** bỏ lỡ khác biệt thực tế của provider.
- **Không test side effect khi request bị từ chối:** resource vẫn có thể được tạo dở dang.
- **Không test idempotency:** retry sau timeout tạo resource trùng.
- **Test phụ thuộc dữ liệu dùng chung:** kết quả flaky và khó tái hiện.
- **Error message lộ thông tin nội bộ:** giúp attacker dò resource hoặc topology.
- **Không liên kết test evidence với artifact:** không chứng minh build đang phát hành đã được kiểm tra.
- **Đo coverage thay cho chất lượng contract:** nhiều dòng test không đồng nghĩa các semantics quan trọng đã được bảo vệ.

## Checklist kiểm thử API contract, schema và validation

| Nhóm | Câu hỏi cần xác nhận |
|---|---|
| Contract ownership | Có owner cho API contract và consumer không? |
| Contract definition | Method, path, headers, status, errors và lifecycle đã được mô tả chưa? |
| Schema | Required, type, enum, format, range, nullability và unknown field policy đã rõ chưa? |
| Examples | Request/response examples có validate bằng schema không? |
| Semantic rules | Cross-field, owner, quota, environment và state rules có test không? |
| Authorization | Có negative test cho cross-tenant, object-level access và privilege fields không? |
| Consumer | Các client thực sự phụ thuộc vào field/hành vi nào đã được mô tả chưa? |
| Provider | Server có chạy provider verification và conformance suite không? |
| Boundary | Có test min/max, ngay ngoài biên, Unicode, unit và timestamp không? |
| Property/fuzz | Có property-based, fuzz hoặc mutation test cho vùng rủi ro cao không? |
| Async | State transition, retry, cancel, idempotency và unknown outcome có được test không? |
| Compatibility | Có matrix server/client/schema version và expand-contract tests không? |
| Persistence | Unique constraint, transaction, concurrency và pagination có được xác minh không? |
| Environment | Mock, sandbox, ephemeral và staging có vai trò rõ không? |
| Test data | Data có synthetic, isolated và cleanup an toàn không? |
| Errors | Error code, field path, correlation ID và redaction có nhất quán không? |
| CI gates | Test bắt buộc có chạy trước merge/release và tạo evidence không? |
| Evidence | Kết quả có gắn source revision, artifact digest và contract version không? |
| Observability | Có đo contract failure, validation rejection và false acceptance không? |

## Kết luận

Kiểm thử hợp đồng API, schema và quy tắc kiểm tra dữ liệu bảo vệ những ranh giới mà IDP dựa vào để cung cấp self-service nhất quán. Contract xác định hai bên giao tiếp như thế nào; schema xác định dữ liệu có cấu trúc hợp lệ hay không; validation rules xác định yêu cầu có đúng trong ngữ cảnh nghiệp vụ, quyền và trạng thái hệ thống hay không.

Đội platform engineering nên quản lý contract như một sản phẩm có owner và version, kết hợp provider verification với consumer-driven tests, schema validation, semantic rules, negative/boundary/property-based tests và compatibility checks. Khi các test chạy trong CI, được gắn với đúng artifact và trả lỗi có thể hành động, platform có thể tiến hóa API mà không làm hỏng portal, CLI, template, pipeline hoặc adapter của các nhóm đang sử dụng.

