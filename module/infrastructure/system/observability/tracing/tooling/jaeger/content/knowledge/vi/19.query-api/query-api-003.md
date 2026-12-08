# API JSON/HTTP v3 và hợp đồng OpenAPI theo phiên bản

Jaeger v2 cung cấp API truy vấn để ứng dụng, dashboard và công cụ vận hành đọc trace đã lưu. Khi tích hợp qua JSON/HTTP v3, client cần hiểu đường dẫn API, cấu trúc request/response, cách biểu diễn dữ liệu trace, quy tắc lỗi và khả năng tương thích của phiên bản server. OpenAPI là hợp đồng máy có thể đọc được mô tả những điều đó; nó giúp người dùng kiểm tra endpoint, sinh client và phát hiện thay đổi trước khi nâng cấp.

Có ba khái niệm phiên bản cần tách biệt:

- **Jaeger release version:** phiên bản phần mềm server, ví dụ một bản Jaeger v2.x.
- **HTTP API version:** phiên bản giao diện mà client gọi, ví dụ đường dẫn có namespace `/api/v3`.
- **OpenAPI specification version:** phiên bản định dạng dùng để viết tài liệu OpenAPI, chẳng hạn `3.0.x` hoặc `3.1.x`.

API v3 không đồng nghĩa server phải có release version 3, và OpenAPI 3.1 cũng không có nghĩa HTTP API là v3. Client phải pin theo API contract thực tế được server phát hành, không suy luận từ tên sản phẩm.

Jaeger v2 dựa trên mô hình component của OpenTelemetry Collector. Query Service cung cấp API đọc dữ liệu từ storage; UI thường gọi API này. Endpoint, schema, OpenAPI artifact và mức tương thích có thể thay đổi theo Jaeger release, distribution hoặc cách đóng gói. Vì vậy, tài liệu OpenAPI đi kèm đúng bản triển khai là nguồn quyết định cho request và response cụ thể.

## 1. API v3 nằm ở đâu trong kiến trúc?

Luồng truy vấn thường có dạng:

~~~text
Client / Jaeger UI / Dashboard
          |
          | HTTP + JSON
          v
Ingress / Gateway / Authentication
          |
          v
Jaeger Query Service
          |
          | storage query
          v
Trace storage
          |
          v
Trace / Resource / Span data
~~~

Query Service nhận HTTP request, xác thực và kiểm tra tham số theo cấu hình, truy vấn storage rồi trả response. Ingest path và query path là hai luồng riêng: collector/ingester ghi trace, còn Query Service đọc trace đã lưu.

API truy vấn có thể phục vụ nhiều nhu cầu:

- Lấy một trace đã biết trace ID.
- Tìm trace theo service, operation và khoảng thời gian.
- Lọc theo duration hoặc attributes nếu endpoint hỗ trợ.
- Liệt kê service và operation có dữ liệu.
- Lấy dữ liệu phụ thuộc service nếu backend và tính năng triển khai hỗ trợ.

Không phải mọi Jaeger v2 distribution đều bật mọi endpoint hoặc tính năng. Hãy dùng OpenAPI contract của server đang chạy để xác định phần nào có sẵn.

## 2. JSON/HTTP v3 và mô hình dữ liệu trace

Một trace là tập hợp span được liên kết bằng trace context. Mỗi span mô tả một thao tác, có định danh, thời gian, kind, status, attributes, events và links. Trong hệ sinh thái OpenTelemetry, span thuộc resource và scope; resource mô tả service/process/deployment tạo telemetry, còn instrumentation scope mô tả thư viện hoặc instrumentation tạo span.

API v3 hướng đến mô hình dữ liệu OpenTelemetry/OTLP. Điều này quan trọng khi client chuyển từ một mô hình JSON cũ mang cấu trúc riêng của Jaeger sang cấu trúc dựa trên OTLP. Các khái niệm như resource spans, scope spans, trace ID, span ID, parent span ID, status và attributes cần được đọc theo schema thực tế của API.

Một cấu trúc khái niệm:

~~~text
Trace
  ResourceSpans
    Resource
      service.name
      service.version
      deployment.environment.name
    ScopeSpans
      InstrumentationScope
      Span
        trace_id
        span_id
        parent_span_id
        name
        kind
        start_time
        end_time
        attributes
        events
        links
        status
~~~

Đây là sơ đồ khái niệm, không phải JSON schema hoàn chỉnh. Hợp đồng OpenAPI và schema OTLP được dùng bởi bản triển khai quyết định tên field, kiểu dữ liệu, trường bắt buộc và cách biểu diễn giá trị.

### Khác biệt khi chuyển từ model Jaeger cũ

Client cũ có thể mong đợi một object trace chứa danh sách process và span theo cấu trúc Jaeger. API v3 có thể trả dữ liệu theo cấu trúc OTLP với resource/scope grouping. Không nên dùng cùng một parser cho hai mô hình chỉ vì cả hai đều là JSON.

Khi migrate:

- Xác định client đang gọi API nào.
- Ghi lại schema response cũ mà client đang phụ thuộc.
- Đọc schema response v3 trong OpenAPI.
- Ánh xạ service/resource, span, event, link và status.
- Kiểm tra trace có nhiều resource hoặc instrumentation scope.
- Cập nhật parser và contract test trước khi đổi endpoint production.

## 3. Ba lớp phiên bản phải ghi rõ

| Lớp phiên bản | Ví dụ | Ý nghĩa | Không được nhầm với |
|---|---|---|---|
| Jaeger release | `v2.x.y` | Bản server và component được đóng gói | Phiên bản HTTP API |
| HTTP API | `v3` trong `/api/v3` | Hợp đồng endpoint mà client gọi | Jaeger release major |
| OpenAPI format | `3.0.3`, `3.1.0` | Cú pháp tài liệu hợp đồng | HTTP API v3 |
| OTLP/protobuf schema | Phiên bản schema tương ứng | Cấu trúc telemetry được trao đổi | OpenAPI format version |

Một release Jaeger v2 có thể cung cấp API v3. Một OpenAPI document phiên bản 3.0 có thể mô tả API path `/api/v3`. Khi ghi tài liệu tích hợp, luôn ghi cả Jaeger release, API version và OpenAPI format version.

## 4. OpenAPI là hợp đồng cho client

OpenAPI mô tả API bằng một tài liệu có cấu trúc. Tùy bản OpenAPI, tài liệu thường có các phần:

- `openapi`: phiên bản định dạng OpenAPI.
- `info`: tên API, mô tả và version do tài liệu công bố.
- `servers`: base URL hoặc server variables.
- `paths`: endpoint, HTTP method và operation.
- `parameters`: path, query, header hoặc cookie parameters.
- `requestBody`: schema của request body.
- `responses`: status code, headers và response schema.
- `components`: reusable schemas, parameters, responses và security schemes.
- `security`: yêu cầu xác thực ở cấp API hoặc operation.

Client generator đọc hợp đồng để tạo method, kiểu dữ liệu và mô hình lỗi. Reviewer cũng có thể so sánh hai bản OpenAPI để nhận ra endpoint bị xóa, field đổi kiểu hoặc response thay đổi.

### OpenAPI không phải implementation

Tài liệu mô tả hợp đồng được công bố, còn server code thực thi hợp đồng đó. Nếu OpenAPI artifact bị cũ hoặc không khớp binary đang chạy, client sinh ra có thể gọi sai endpoint hoặc giải mã sai response.

Hãy xác định nguồn artifact:

1. Tài liệu/API specification được phát hành cùng Jaeger release.
2. Artifact do distribution hoặc image build tạo ra.
3. Endpoint phục vụ OpenAPI ở runtime nếu bản triển khai có expose endpoint đó.
4. Bản OpenAPI được đội nền tảng lưu cùng cấu hình deployment.

Không giả định mọi Query Service đều expose file OpenAPI tại một URL cố định. Tìm vị trí trong tài liệu của release/distribution hoặc kiểm tra artifact được đóng gói. Nếu gateway rewrite path, server URL trong OpenAPI cũng có thể cần điều chỉnh cho client.

## 5. Xác định đúng base URL và API path

Một request thường kết hợp base URL, API path, query parameters và headers:

~~~text
https://tracing.example.internal
  + /api/v3
  + /traces/{trace_id}
~~~

Trong đó:

- **Base URL:** địa chỉ Query Service hoặc gateway mà client truy cập.
- **API path:** namespace và resource path theo OpenAPI.
- **Path parameter:** giá trị định danh nằm trong URL.
- **Query parameter:** điều kiện lọc, phân trang hoặc giới hạn kết quả.
- **Header:** content negotiation, authentication, request correlation và metadata cần thiết.

Đường dẫn ví dụ `GET /api/v3/traces/{trace_id}` chỉ minh họa kiểu truy xuất một trace. Hãy xác nhận operation, parameter name, định dạng trace ID và response schema trong OpenAPI artifact của server. Nếu reverse proxy đặt API dưới một prefix bổ sung, phải cấu hình base path tương ứng.

### Không ghép URL bằng chuỗi tùy tiện

Client nên dùng URL builder để encode path/query values đúng cách. Giá trị tag có dấu cách, ký tự Unicode, dấu `&`, `=` hoặc JSON cần được encode theo quy tắc URL. Nếu nối chuỗi trực tiếp, một giá trị có ký tự đặc biệt có thể biến thành query parameter khác hoặc làm request sai.

Không đưa secret, token hoặc dữ liệu cá nhân vào query string. URL thường xuất hiện trong proxy log, browser history và telemetry của gateway.

## 6. Content negotiation và JSON encoding

HTTP client thường dùng `Accept` để chỉ định response format và `Content-Type` để mô tả request body. Với API JSON, các header phổ biến có dạng:

~~~http
Accept: application/json
Content-Type: application/json
~~~

Chỉ gửi `Content-Type` khi request có body. Một số operation có thể không nhận JSON body hoặc có encoding khác; OpenAPI operation là nguồn xác định.

Nếu JSON schema được ánh xạ từ Protocol Buffers, cách biểu diễn JSON có thể tuân theo ProtoJSON:

- Tên field có thể dùng lowerCamelCase.
- Enum có thể được biểu diễn bằng tên enum.
- Field kiểu bytes thường được biểu diễn dưới dạng base64.
- Một số trường số nguyên 64-bit có thể được biểu diễn dưới dạng chuỗi thập phân.
- Field mặc định hoặc field không hiện diện có thể có quy tắc khác nhau tùy schema/runtime.

Không tự chuyển trace ID hoặc span ID giữa hex và base64 nếu chưa xác định field đang nói đến. Giá trị định danh trong URL có thể dùng dạng hex, trong khi field bytes trong JSON body tuân theo quy tắc protobuf JSON. Hai representation có thể khác nhau nhưng biểu diễn cùng dữ liệu nhị phân.

### Timestamp và duration

Timestamp trong telemetry thường có độ chính xác cao hơn millisecond. Client không nên parse thành số JavaScript thông thường nếu schema yêu cầu giữ giá trị 64-bit hoặc độ chính xác nanosecond. Dùng kiểu dữ liệu phù hợp như integer 64-bit, decimal string hoặc thư viện thời gian có độ chính xác cần thiết.

Duration có thể được biểu diễn bằng nanoseconds hoặc kiểu duration theo schema. Không giả định mọi API trả duration theo millisecond. Đọc `type`, `format`, description và example trong OpenAPI trước khi chuyển đổi.

## 7. Các nhóm operation thường gặp

Tên operation và route chính xác phải lấy từ OpenAPI của bản triển khai. Về mặt chức năng, API truy vấn thường có thể được chia thành:

| Nhóm | Mục đích | Dữ liệu client cần xử lý |
|---|---|---|
| Trace retrieval | Lấy trace theo định danh | Trace ID, resource, scope và spans |
| Trace search | Tìm trace theo service, thời gian hoặc điều kiện | Kết quả nhiều trace, giới hạn và pagination nếu có |
| Service listing | Lấy danh sách service có dữ liệu | Service names và metadata nếu có |
| Operation listing | Liệt kê operation theo service | Operation names và các bộ lọc |
| Dependency query | Xem quan hệ giữa service | Cạnh, khoảng thời gian và số liệu phụ thuộc nếu được hỗ trợ |
| Health/readiness | Kiểm tra trạng thái endpoint | Health status theo contract triển khai |

Không giả định tất cả operation đều có trong mọi storage backend. Một số truy vấn phụ thuộc index, dependency data hoặc tính năng được bật. OpenAPI mô tả endpoint công khai, còn tài liệu storage/backend giải thích giới hạn vận hành.

## 8. Truy vấn trace theo ID

Trace ID thường là điểm bắt đầu khi log ứng dụng hoặc lỗi đã cung cấp trace ID. Client cần:

1. Kiểm tra trace ID có đúng độ dài và encoding theo API.
2. Encode giá trị vào path an toàn.
3. Gửi request đến operation lấy trace.
4. Xử lý status code theo hợp đồng.
5. Parse response theo schema v3.
6. Kiểm tra trace có resource và span như mong đợi.

Ví dụ request minh họa:

~~~bash
curl --fail-with-body \
  -H 'Accept: application/json' \
  -H 'Authorization: Bearer <TOKEN>' \
  'https://tracing.example.internal/api/v3/traces/<TRACE_ID>'
~~~

Đường dẫn, kiểu authentication và việc endpoint có yêu cầu gateway prefix hay không cần được điều chỉnh theo OpenAPI và cấu hình triển khai. Không đưa token thật vào shell history hoặc tài liệu chia sẻ.

Một trace có thể có nhiều resource groups hoặc scope groups. Client không nên giả định một trace chỉ có một service hoặc một danh sách span phẳng. Khi render timeline, giữ parent span relationship, links, events và resource attributes nếu UI cần phân tích đầy đủ.

## 9. Tìm trace theo điều kiện

Search API thường cần giới hạn phạm vi để tránh truy vấn quá rộng. Những điều kiện có thể xuất hiện trong contract gồm:

- Service hoặc resource identity.
- Operation name.
- Start/end time hoặc time range.
- Duration minimum/maximum.
- Span status hoặc error attribute.
- Tags/attributes được backend hỗ trợ tìm kiếm.
- Giới hạn số trace hoặc pagination token.

Đây là nhóm khái niệm truy vấn, không phải danh sách parameter bắt buộc. Tên field, kiểu dữ liệu, đơn vị thời gian, cách biểu diễn tags và quy tắc pagination phải đọc từ OpenAPI.

### Time range

Client cần thống nhất timezone và đơn vị timestamp. Nên gửi thời gian tuyệt đối theo định dạng contract yêu cầu, tránh dựa vào timezone máy chạy client. Nếu API dùng Unix timestamp, xác định rõ seconds, milliseconds hay nanoseconds.

### Duration filter

Duration thường được dùng để tìm trace chậm. Kiểm tra schema có nhận duration string, integer hoặc cặp min/max không. Đừng tự giả định `1s` tương đương một đơn vị số nguyên nếu OpenAPI mô tả nanoseconds.

### Tag/attribute filter

Attribute có thể là string, boolean, integer, double hoặc kiểu phức hợp tùy OTLP schema. Client phải giữ kiểu dữ liệu và escape JSON đúng cách. Một backend có thể chỉ hỗ trợ tìm kiếm trên một tập field hoặc index nhất định; API hợp lệ không đồng nghĩa mọi attribute đều searchable.

## 10. Pagination, giới hạn kết quả và timeout

Truy vấn search có thể trả nhiều trace. Nếu API hỗ trợ pagination, client phải theo đúng cơ chế trong OpenAPI: page token, cursor, offset/limit hoặc một dạng continuation khác.

Các nguyên tắc:

- Đặt giới hạn kết quả hợp lý.
- Không giả định response đã chứa toàn bộ kết quả nếu có continuation token.
- Giữ nguyên token khi tiếp tục trang kế tiếp.
- Dừng khi không còn token hoặc đã đạt mục tiêu.
- Tránh tăng limit quá lớn để thay thế pagination.
- Đặt timeout theo loại truy vấn và kích thước response.

Nếu API không hỗ trợ pagination cho operation đang dùng, client phải giới hạn time range và điều kiện lọc để tránh tải response quá lớn. Đừng tự tạo parameter `page` hoặc `offset` nếu contract không định nghĩa.

Một request search rộng có thể tốn CPU, memory và storage I/O. Gateway hoặc Query Service có thể áp dụng timeout, rate limit hoặc giới hạn concurrency. Client cần xử lý timeout như một kết quả riêng, tránh retry đồng loạt không giới hạn.

## 11. HTTP status và cấu trúc lỗi

Client phải xử lý cả HTTP status lẫn error body. Các mã thường gặp trong API HTTP:

| Status | Ý nghĩa chung | Hướng xử lý |
|---|---|---|
| 200 | Request thành công | Parse response theo schema |
| 400 | Request không hợp lệ | Sửa path/query/body theo contract |
| 401 | Chưa xác thực hoặc credential không hợp lệ | Cấp/refresh credential |
| 403 | Đã xác thực nhưng không có quyền | Kiểm tra authorization |
| 404 | Resource/route không tồn tại hoặc không tìm thấy theo semantics endpoint | Phân biệt route sai với trace không có dữ liệu |
| 405 | HTTP method không được hỗ trợ | Dùng method trong OpenAPI |
| 406 | Không có response representation phù hợp | Kiểm tra `Accept` |
| 429 | Rate limit/quota | Backoff và tôn trọng retry guidance nếu có |
| 5xx | Lỗi server hoặc dependency | Retry có giới hạn nếu lỗi transient |

Đây là bảng định hướng HTTP chung. API có thể dùng status cụ thể khác hoặc response body riêng. OpenAPI operation và response definitions là nguồn xác định.

### Không coi mọi 404 là trace không tồn tại

404 có thể có nghĩa route không tồn tại, API version không được bật, gateway rewrite sai hoặc trace không có trong storage, tùy endpoint. Client nên ghi nhận request path, server version và response body đã làm sạch secret để phân biệt.

### Retry theo loại lỗi

- Không retry vô hạn lỗi 400, 401, 403 hoặc 404.
- Với 429, dùng backoff và header hướng dẫn nếu server có cung cấp.
- Với timeout hoặc 5xx transient, retry có giới hạn, exponential backoff và jitter.
- Không retry request search đắt tiền liên tục khi Query Service đang quá tải.
- Với request không idempotent, xác minh semantics trước khi retry.

## 12. Authentication, authorization và bảo vệ dữ liệu

Query API có thể trả dữ liệu nhạy cảm: tên service nội bộ, URL, exception, SQL metadata, tenant attributes hoặc thông tin nghiệp vụ. Cần bảo vệ API ở gateway và backend.

Các câu hỏi cần trả lời:

- API có yêu cầu bearer token, basic auth, mTLS hay cơ chế khác không?
- TLS được kết thúc ở ingress hay Query Service?
- Có phân quyền theo tenant, project, namespace hoặc environment không?
- Query Service dùng credential storage với quyền read tối thiểu nào?
- Có rate limit theo user/client không?
- Log access có loại bỏ token và query chứa dữ liệu nhạy cảm không?

OpenAPI có thể mô tả `securitySchemes` và security requirements. Tuy nhiên, một contract có bearer authentication không tự định nghĩa đầy đủ RBAC hoặc tenant isolation; các chính sách đó thường cần tài liệu triển khai của gateway và hệ thống identity.

Không để token trong URL, query parameter hoặc source code. Dùng secret manager, token ngắn hạn khi có thể, TLS và rotation. CORS chỉ điều khiển browser cross-origin; nó không thay thế authentication hoặc authorization.

## 13. Đọc OpenAPI trước khi viết client

Quy trình đọc hợp đồng:

1. Lấy OpenAPI artifact đúng Jaeger release/distribution.
2. Kiểm tra `openapi` để biết format version.
3. Kiểm tra `info.version` và mô tả API được công bố.
4. Kiểm tra `servers` và base URL.
5. Tìm operation trong `paths`.
6. Đọc HTTP method, operation ID, parameters và request body.
7. Đọc tất cả response status và content schema.
8. Theo `$ref` đến `components.schemas`.
9. Kiểm tra security schemes và security requirements.
10. Ghi lại những operation client thực sự sử dụng.

### Những field cần xem kỹ

| Thành phần OpenAPI | Điều cần xác minh |
|---|---|
| `servers` | Base URL có bao gồm API prefix không |
| `paths` | Route và method chính xác |
| `operationId` | Tên ổn định dùng cho code generation nếu có |
| `parameters` | Required, location, type, format, default và enum |
| `requestBody` | Required, content type và schema |
| `responses` | Status, content type và error schema |
| `schemas` | Required fields, nullable, enum, array và nested objects |
| `securitySchemes` | Bearer, basic, API key hoặc mTLS qua gateway |
| `deprecated` | Operation/field có đang trong giai đoạn loại bỏ không |

Không chỉ đọc example. Example có thể minh họa một trường hợp đơn giản; schema và required fields mới xác định hợp đồng.

## 14. Sinh client từ OpenAPI

Code generator có thể tạo client cho Go, Java, TypeScript, Python hoặc ngôn ngữ khác tùy công cụ. Sinh client giúp giảm lỗi tên field và serialization, nhưng không bảo đảm client tương thích hoàn toàn với server.

Trước khi sinh:

- Chọn generator version đã được tổ chức hỗ trợ.
- Pin OpenAPI artifact bằng release/tag hoặc checksum.
- Kiểm tra `operationId` và tên schema có ổn định.
- Xem generator xử lý `oneOf`, `anyOf`, `allOf`, nullable và enum ra sao.
- Kiểm tra protobuf JSON mapping nếu schema được sinh từ protobuf.
- Xác định cách client cấu hình TLS, proxy, timeout và auth.

Sau khi sinh:

- Compile client trong project.
- Viết contract test cho các operation quan trọng.
- Kiểm tra response có nhiều resource/scope groups.
- Kiểm tra field không biết và enum mới.
- Xử lý status/error theo schema.
- Kiểm tra generated code không log token hoặc dữ liệu trace nhạy cảm.

Không sửa generated client bằng tay nếu lần sinh tiếp theo sẽ ghi đè. Nếu cần behavior tùy chỉnh, tạo wrapper/adapter bên ngoài.

## 15. Versioning và quy tắc tương thích

Một API version có thể được giữ qua nhiều Jaeger release. Server release mới có thể thêm operation hoặc field tùy chọn mà không đổi URL API. Thay đổi phá vỡ client cần được xử lý theo chính sách versioning/deprecation của dự án.

Phân loại thay đổi:

| Thay đổi | Tác động có thể có | Cần làm |
|---|---|---|
| Thêm endpoint mới | Client cũ thường không bị ảnh hưởng | Kiểm tra auth và gateway route |
| Thêm field response tùy chọn | Parser nghiêm ngặt có thể lỗi | Cho phép unknown fields nếu phù hợp |
| Thêm enum value | Client exhaustive switch có thể lỗi | Có nhánh unknown/default |
| Đổi field type | Thường là breaking | Tạo version/contract migration |
| Xóa field hoặc endpoint | Breaking | Deprecation và migration |
| Đổi semantics filter | Có thể đổi kết quả dù schema không đổi | Contract/behavior test |
| Đổi error status/body | Có thể làm retry logic sai | Cập nhật error handling |
| Đổi auth requirement | Client có thể mất truy cập | Kiểm thử identity và rollout |

Không phải mọi thay đổi schema đều là breaking theo cùng một quy tắc. Ví dụ thêm field response thường tương thích với client bỏ qua field lạ, nhưng có thể phá client dùng strict deserialization. Thêm enum value cũng có thể phá code generator tạo kiểu đóng.

### Pin server và contract

Trong môi trường production, ghi lại:

- Jaeger image tag/digest.
- HTTP API version.
- OpenAPI artifact version hoặc checksum.
- Client generator version.
- Ngày contract được kiểm tra.
- Operation mà client sử dụng.

Không dùng tài liệu `latest` làm hợp đồng cho server đã pin release cũ. Khi nâng server, lấy artifact mới và chạy contract test trước rollout.

## 16. So sánh OpenAPI giữa hai release

Có thể dùng công cụ diff OpenAPI để phát hiện thay đổi:

~~~bash
# Ví dụ khái niệm; cần cài công cụ diff đã được tổ chức phê duyệt.
oasdiff breaking openapi-old.yaml openapi-new.yaml
~~~

Kết quả diff cần được review thủ công. Tool có thể báo breaking change theo schema nhưng không phát hiện mọi thay đổi semantics, performance hoặc authorization.

Checklist review:

- Path hoặc method bị xóa/đổi.
- Required parameter mới.
- Parameter đổi type/format/default.
- Request body đổi schema.
- Response status hoặc content type thay đổi.
- Field bị xóa, đổi type hoặc đổi required.
- Enum value bị xóa hoặc thêm.
- Security requirement thay đổi.
- Operation đánh dấu deprecated.
- Server/base path thay đổi.

Sau diff, chạy test với server cũ và server mới nếu có thể. Contract diff là tín hiệu để điều tra, không thay thế kiểm thử runtime.

## 17. Viết contract test cho Query API

Contract test xác minh client và server hiểu cùng một hợp đồng. Test nên tập trung vào những operation client thực sự gọi, không cần lặp lại toàn bộ schema trong mỗi test.

Một bộ test cơ bản:

1. Health/readiness endpoint phản hồi theo contract nếu deployment cung cấp.
2. Lấy trace đã biết ID trả đúng content type và schema.
3. Trace ID không tồn tại xử lý theo response semantics đã công bố.
4. Search có bộ lọc hợp lệ trả response đúng cấu trúc.
5. Query sai kiểu hoặc thiếu parameter required bị từ chối theo contract.
6. Authentication thiếu/sai được xử lý đúng.
7. Principal không đủ quyền bị từ chối.
8. Response lớn hoặc nhiều resource groups được parse đầy đủ.
9. Client xử lý unknown fields và enum theo chính sách.
10. Timeout/429/5xx kích hoạt retry có giới hạn.

Sử dụng fixture trace tổng hợp để test. Không đưa trace production có thông tin nhạy cảm vào repository test.

### Contract test và integration test

Contract test xác minh format, status và schema. Integration test xác minh Query Service thực sự đọc được dữ liệu từ storage và trả kết quả đúng. Cả hai đều cần thiết:

- OpenAPI hợp lệ không chứng minh storage có dữ liệu.
- Trace query thành công một lần không chứng minh mọi response tuân theo schema.
- Gateway có thể thay đổi path/header/status trước khi request đến Query Service.

## 18. Gateway và reverse proxy

Trong production, client thường truy cập Query Service qua ingress hoặc API gateway. Gateway có thể:

- Thêm prefix URL.
- Kết thúc TLS.
- Xác thực token.
- Áp dụng authorization/rate limit.
- Rewrite path.
- Thay đổi response header.
- Giới hạn request/response size và timeout.

OpenAPI `servers` có thể mô tả URL nội bộ của Query Service trong khi client truy cập URL công khai qua gateway. Cần cung cấp base URL đúng cho client mà không sửa path operation tùy tiện.

Khi debug:

1. Gọi qua gateway bằng credential của client.
2. Gọi trực tiếp Query Service trong môi trường được phép.
3. So sánh status, path, headers và response body đã làm sạch.
4. Kiểm tra rewrite rule và forwarded headers.
5. Xác nhận CORS nếu client chạy trong browser.

Không mở Query Service trực tiếp ra Internet chỉ để tránh lỗi gateway. Sửa route/auth ở gateway theo kiến trúc bảo mật.

## 19. Giới hạn truy vấn và bảo vệ Query Service

Search API có thể tạo tải đáng kể lên storage. Một client gửi time range quá rộng, không lọc service hoặc yêu cầu quá nhiều trace có thể làm tăng CPU, disk I/O và memory.

Các biện pháp:

- Giới hạn số trace tối đa mỗi request.
- Đặt timeout phía gateway và Query Service.
- Áp dụng rate limit theo client/user/tenant.
- Giới hạn concurrency cho truy vấn đắt.
- Dùng time range hẹp và filter phù hợp.
- Theo dõi query latency, timeout và storage load.
- Trả 429 hoặc lỗi phù hợp theo contract khi vượt quota.
- Tránh retry search không giới hạn khi server đang quá tải.

Client nên có timeout riêng cho trace ID lookup và search rộng. Không đặt timeout vô hạn. Với 429/503, dùng exponential backoff và jitter, đồng thời tôn trọng `Retry-After` nếu server cung cấp và contract/gateway cho phép.

## 20. Chẩn đoán lỗi tích hợp API v3

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| 404 ngay ở mọi request | Sai API version, base path hoặc gateway rewrite | So sánh `servers`, `paths` và route thực tế |
| 404 chỉ với một trace ID | Trace không có trong storage hoặc retention đã hết | Xác minh trace ID và dữ liệu backend |
| 400 | Query parameter, encoding hoặc body không hợp lệ | Đọc schema và error response |
| 401/403 | Credential hoặc authorization sai | Kiểm tra security scheme và role |
| 406 | `Accept` không được hỗ trợ | Gửi content type đúng contract |
| 429 | Rate limit hoặc quota | Backoff và kiểm tra quota |
| 5xx | Query Service hoặc storage gặp lỗi | Xem server log, storage health và timeout |
| JSON parse error | Client dùng model cũ hoặc sai ProtoJSON mapping | So sánh response với schema v3 |
| Trace thiếu resource/span | Parser bỏ qua nested groups hoặc response bị giới hạn | Kiểm tra raw response và pagination |
| Timestamp sai lệch | Nhầm seconds/milliseconds/nanoseconds | Kiểm tra schema type/format |
| Client compile nhưng runtime lỗi | Generated client không tương thích contract thực | Pin OpenAPI artifact và chạy contract test |

### Quy trình điều tra

1. Ghi Jaeger release, API version, client version và OpenAPI checksum.
2. Ghi method, base URL và path sau khi loại bỏ token/query nhạy cảm.
3. Kiểm tra gateway response trước.
4. So sánh request với parameters/body trong OpenAPI.
5. Đọc status và error body theo contract.
6. Nếu server trả 2xx, lưu response fixture đã làm sạch và kiểm tra schema.
7. Kiểm tra Query Service log và storage health khi truy vấn không có dữ liệu.
8. Chạy lại contract test bằng cùng artifact và server release.

Không đổi endpoint hoặc response parser theo phỏng đoán chỉ từ một lỗi 404/parse. Trước tiên xác định request thực tế đang đến component nào và contract nào được triển khai.

## 21. Kế hoạch chuyển client từ API cũ sang v3

Một migration an toàn cần làm theo từng bước:

1. **Inventory:** liệt kê ứng dụng, dashboard, script và integration đang gọi API cũ.
2. **Capture contract:** lưu request/response fixture đã làm sạch và operation được dùng.
3. **Read v3 OpenAPI:** lấy artifact đúng server release và lập bảng ánh xạ endpoint/schema.
4. **Update client model:** chuyển parser sang cấu trúc response v3, đặc biệt resource/scope grouping.
5. **Compatibility tests:** kiểm tra trace lookup, search, error, auth và pagination.
6. **Parallel validation:** nếu kiến trúc cho phép, so sánh kết quả API cũ và v3 trên cùng tập trace.
7. **Canary:** chuyển một client hoặc nhóm người dùng nhỏ trước.
8. **Observe:** theo dõi error rate, latency, query volume và response size.
9. **Rollout:** chuyển các client còn lại sau khi đạt tiêu chí.
10. **Retire old path:** chỉ ngừng API cũ khi chính sách deprecation và toàn bộ consumer đã được xác nhận.

Kết quả API cũ và v3 có thể khác cấu trúc hoặc semantics dù cùng trace data. Khi so sánh, chuẩn hóa các trường tương ứng thay vì so sánh JSON raw. Ghi nhận rõ những trường cũ không có ánh xạ trực tiếp.

## 22. Ví dụ wrapper client

Ứng dụng nên gom base URL, authentication, timeout và version path vào một client module. Các method bên ngoài dùng model nội bộ của ứng dụng, còn adapter chịu trách nhiệm ánh xạ response API v3.

~~~typescript
type JaegerQueryConfig = {
  baseUrl: string;
  accessToken: string;
  timeoutMs: number;
};

class JaegerQueryClient {
  constructor(private readonly config: JaegerQueryConfig) {}

  async getTrace(traceId: string): Promise<unknown> {
    const url = new URL(
      "/api/v3/traces/" + encodeURIComponent(traceId),
      this.config.baseUrl
    );

    const response = await fetch(url, {
      method: "GET",
      headers: {
        Accept: "application/json",
        Authorization: "Bearer " + this.config.accessToken,
      },
      signal: AbortSignal.timeout(this.config.timeoutMs),
    });

    if (!response.ok) {
      throw new Error("Jaeger Query API returned HTTP " + response.status);
    }

    return response.json();
  }
}
~~~

Đây là ví dụ wrapper minh họa cách tập trung base URL, encoding, auth và timeout; kiểu trả về `unknown` có chủ đích vì response type phải được sinh hoặc định nghĩa từ OpenAPI artifact đúng phiên bản. Đường dẫn minh họa cần được xác nhận trong `paths` trước khi sử dụng.

Trong ứng dụng thực tế:

- Dùng generated type thay cho `unknown` sau khi pin OpenAPI.
- Không đưa access token vào error message.
- Thêm timeout/cancellation phù hợp runtime.
- Chuẩn hóa lỗi HTTP thành kiểu lỗi nội bộ.
- Kiểm thử URL encoding và base path có gateway prefix.
- Không retry 4xx không thể phục hồi.

## 23. Checklist triển khai client v3

Trước khi phát hành integration, xác nhận:

- Đã ghi chính xác Jaeger release và API version.
- Đã lấy OpenAPI artifact từ đúng distribution/build.
- Đã phân biệt OpenAPI format version với HTTP API version.
- `servers`, base URL và gateway prefix đã được xác nhận.
- Endpoint và HTTP method khớp `paths`.
- Parameters, request body và response schema đã được đọc đầy đủ.
- Content-Type/Accept phù hợp.
- Trace ID, span ID, timestamp và duration được parse đúng representation.
- Client hỗ trợ resource/scope grouping và unknown fields theo chính sách.
- Authentication, authorization và tenant scope đã được kiểm thử.
- Pagination, timeout, rate limit và retry có giới hạn.
- Generated client được pin theo artifact và generator version.
- Contract test chạy với server release mục tiêu.
- Integration test xác minh Query Service đọc đúng storage.
- Migration có canary, quan sát và rollback.

## 24. Nguyên tắc cần nhớ

- Jaeger release, HTTP API version và OpenAPI specification version là ba lớp độc lập.
- API v3 của Jaeger v2 cần được đọc theo contract phát hành cùng distribution/version đang chạy.
- API v3 dựa trên mô hình OpenTelemetry/OTLP; client phải xử lý resource, scope, span, events, links và status theo schema.
- OpenAPI mô tả path, method, parameters, request/response, security và schema; artifact phải khớp binary đang chạy.
- Không giả định mọi server expose OpenAPI ở cùng một runtime URL hoặc bật mọi operation.
- JSON được ánh xạ từ protobuf có thể có quy tắc riêng cho bytes, enum và số nguyên 64-bit.
- Không nhầm trace ID trong URL với representation bytes trong JSON body.
- Search cần giới hạn time range, kết quả, concurrency và timeout.
- Xử lý status/error theo operation; retry có giới hạn và phân biệt lỗi transient với lỗi cấu hình.
- Generated client cần contract test, integration test và version pinning.
- Migration API cũ sang v3 phải kiểm tra schema, semantics, auth và response grouping trước rollout.

API JSON/HTTP v3 là hợp đồng tích hợp giữa client và Jaeger Query Service. Hãy pin OpenAPI artifact theo đúng Jaeger distribution, xác minh base URL và operation, hiểu cách dữ liệu OTLP được biểu diễn trong JSON, rồi kiểm thử request, response, lỗi và quyền truy cập. Khi versioning được ghi rõ và client được kiểm tra bằng contract test, việc nâng Jaeger hoặc chuyển API sẽ có thể được thực hiện có kiểm soát mà không dựa vào giả định về endpoint hay schema.
