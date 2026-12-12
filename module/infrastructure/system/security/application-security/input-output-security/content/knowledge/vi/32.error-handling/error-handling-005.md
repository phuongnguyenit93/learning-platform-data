# Status code nhất quán theo loại lỗi

HTTP status code là tín hiệu đầu tiên mà client, proxy, monitoring và người vận hành dùng để hiểu kết quả của một request. Nếu cùng một lỗi nghiệp vụ lúc trả `400`, lúc trả `404`, lúc trả `500`, client khó quyết định có nên sửa request, xác thực lại, retry hay báo lỗi cho người dùng. Monitoring cũng khó phân biệt lỗi từ client, lỗi do chính sách truy cập, sự cố phụ thuộc và bug nội bộ.

**Status code nhất quán theo loại lỗi** nghĩa là ánh xạ mỗi nhóm kết quả đã được định nghĩa trong ứng dụng sang một HTTP status phù hợp, ổn định và được dùng giống nhau ở mọi endpoint. Status code phải phản ánh ngữ nghĩa giao thức; response body cung cấp mã lỗi máy đọc được và thông tin an toàn để xử lý. Chi tiết nội bộ như stack trace, SQL, tên class, hostname, token hoặc dữ liệu nhạy cảm không được đưa vào response.

Trong module kiểm soát dữ liệu vào/ra, error mapping cũng là một ranh giới bảo mật. Lỗi parse, validation, authentication, authorization, conflict, rate limit và lỗi dependency cần được phân loại trước khi ghi log hoặc trả response. Không để exception bất kỳ tự quyết định status code bằng một handler mặc định khó đoán.

## 1. Status code là một phần của API contract

HTTP status code thuộc các nhóm có ý nghĩa khác nhau:

| Nhóm | Ý nghĩa tổng quát | Cách client thường xử lý |
|---|---|---|
| `2xx` | Request được xử lý thành công | Đọc representation hoặc xác nhận thao tác |
| `3xx` | Cần hoặc có thể thực hiện điều hướng | Xử lý `Location` và chính sách redirect |
| `4xx` | Request không thể được xử lý như đã gửi do vấn đề từ request, danh tính, quyền hoặc trạng thái tài nguyên | Sửa request, xác thực, kiểm tra quyền hoặc chờ điều kiện phù hợp |
| `5xx` | Server hoặc gateway không thể hoàn tất request do lỗi phía server/hệ thống phụ thuộc | Có thể retry theo chính sách, báo lỗi hoặc chuyển sang fallback |

Status code không phải nơi chứa toàn bộ chi tiết nghiệp vụ. Ví dụ, `409 Conflict` cho biết request xung đột với trạng thái hiện tại của resource; response body có thể cho biết mã lỗi cụ thể như `ORDER_ALREADY_CLOSED`. Client không nên phải phân tích câu tiếng Việt hoặc stack trace để quyết định hành động.

### 1.1. Đừng trả `200 OK` cho mọi kết quả

Một API có thể trả HTTP `200` với body `{ "success": false }` cho cả lỗi validation, lỗi quyền và lỗi server. Cách này làm client, cache, gateway, tracing và monitoring hiểu sai kết quả. Các công cụ retry có thể coi lỗi là thành công; dashboard tỷ lệ lỗi cũng không đếm đúng.

Hãy dùng status code HTTP tương ứng, sau đó dùng error code ổn định trong body để phân biệt chi tiết. Với một số giao thức legacy có hợp đồng riêng, cần tài liệu hóa rõ và có kế hoạch migration; không tự tạo semantics mới mà client không thể đoán được.

### 1.2. Cùng một loại lỗi phải có cùng semantics

Nếu hai endpoint cùng gặp lỗi `UNAUTHENTICATED`, cả hai nên trả status và cấu trúc error response tương thích. Không để controller tự chọn tùy ý giữa `400`, `401` và `403`. Định nghĩa error taxonomy ở lớp ứng dụng, rồi dùng một mapper tập trung chuyển domain/application error thành HTTP response.

## 2. Bảng ánh xạ status code theo loại lỗi

Bảng sau là baseline thực tế cho HTTP API. Endpoint có thể cần điều chỉnh theo semantics cụ thể của tài nguyên, nhưng thay đổi phải được tài liệu hóa và nhất quán.

| Loại lỗi | Status thường phù hợp | Ví dụ |
|---|---:|---|
| Request syntax sai, JSON/XML không parse được, header/request không hợp lệ | `400 Bad Request` | JSON thiếu dấu ngoặc, query parameter không đúng grammar |
| Chưa xác thực hoặc credential không hợp lệ | `401 Unauthorized` | Thiếu/expired bearer token |
| Đã xác thực nhưng không đủ quyền | `403 Forbidden` | Principal không có quyền sửa tài liệu |
| Resource không tồn tại hoặc không được tiết lộ theo policy | `404 Not Found` | ID không tìm thấy trong phạm vi truy cập |
| Method không được resource hỗ trợ | `405 Method Not Allowed` | Gọi `DELETE` trên endpoint chỉ hỗ trợ `GET` |
| Representation không được chấp nhận theo negotiation | `406 Not Acceptable` | Không có response representation phù hợp với `Accept` |
| Conflict với trạng thái hiện tại | `409 Conflict` | Tạo resource trùng unique key hoặc chuyển trạng thái không hợp lệ |
| Resource không còn tồn tại vĩnh viễn | `410 Gone` | Endpoint/resource đã bị gỡ theo hợp đồng |
| Precondition không thỏa | `412 Precondition Failed` | `If-Match` không khớp ETag hiện tại |
| Body vượt giới hạn | `413 Content Too Large` | Upload hoặc JSON body quá lớn |
| Media type không được endpoint hỗ trợ | `415 Unsupported Media Type` | Gửi XML vào endpoint chỉ nhận JSON |
| Nội dung parse được nhưng instruction không thể xử lý theo ngữ nghĩa | `422 Unprocessable Content` | JSON hợp lệ nhưng field/value không thỏa quy tắc validation |
| Quá nhiều request trong một khoảng thời gian | `429 Too Many Requests` | Rate limit theo principal hoặc client |
| Lỗi không dự kiến trong ứng dụng | `500 Internal Server Error` | Bug, invariant bị vi phạm hoặc lỗi không phân loại được |
| Gateway nhận response không hợp lệ từ upstream | `502 Bad Gateway` | Upstream đóng kết nối hoặc trả response sai giao thức |
| Service tạm thời không khả dụng | `503 Service Unavailable` | Quá tải, maintenance hoặc dependency tạm ngừng |
| Gateway không nhận response kịp thời từ upstream | `504 Gateway Timeout` | Upstream vượt timeout của gateway |

Không dùng bảng này như một phép thay thế cho hiểu biết về endpoint. Hãy chọn status theo ngữ nghĩa HTTP và hợp đồng resource, sau đó giữ mapping ổn định qua các phiên bản.

## 3. Phân biệt các lỗi 4xx thường bị nhầm

### 3.1. `400 Bad Request`: request không hợp lệ ở tầng cú pháp hoặc cấu trúc cơ bản

Dùng `400` khi server không thể hiểu hoặc xử lý request theo grammar/contract ở tầng request. Ví dụ:

- JSON/XML malformed hoặc body không thể parse.
- Header hoặc query parameter có định dạng không hợp lệ.
- Trường bắt buộc ở mức protocol/endpoint bị thiếu nếu API định nghĩa đó là lỗi request.
- Request target hoặc encoding không hợp lệ.

Không dùng `400` cho mọi lỗi. Nếu media type không hỗ trợ, `415` mô tả đúng hơn. Nếu body parse được nhưng các giá trị không thể xử lý theo semantics của nội dung, `422` có thể phù hợp hơn. Nếu principal không có quyền, trả `403` hoặc `404` theo policy thay vì `400`.

### 3.2. `401 Unauthorized` và `403 Forbidden`

Tên `401 Unauthorized` dễ gây nhầm: status này dùng khi request thiếu hoặc có credential không hợp lệ và cần xác thực. Response `401` phải có `WWW-Authenticate` challenge phù hợp với authentication scheme theo HTTP semantics.

`403 Forbidden` dùng khi server hiểu request nhưng từ chối thực hiện vì principal đã xác thực không có quyền. Không yêu cầu client đăng nhập lại nếu việc xác thực lại không thể giải quyết vấn đề quyền.

Ví dụ:

- Không có bearer token hoặc token hết hạn: `401`.
- Token hợp lệ nhưng không có scope `document:write`: `403`.
- User đã xác thực nhưng không thuộc tenant sở hữu resource: có thể trả `404` nếu chính sách không tiết lộ sự tồn tại của resource; nếu resource được biết và chỉ thiếu quyền, `403` thường rõ nghĩa hơn.

Không tiết lộ quá nhiều thông tin về tài nguyên hoặc quyền nội bộ trong response. Dù trả `403` hay `404`, body nên dùng mã lỗi ổn định và thông báo an toàn.

### 3.3. `404 Not Found` và `405 Method Not Allowed`

`404` cho biết server không tìm thấy representation/resource tương ứng hoặc không muốn tiết lộ sự tồn tại của nó. `405` cho biết method được nhận diện nhưng không được resource hỗ trợ. Với `405`, server phải gửi header `Allow` liệt kê các method được hỗ trợ.

Không trả `404` cho mọi lỗi route nếu endpoint tồn tại nhưng method không hợp lệ. Ngược lại, nếu chính sách bảo mật cố ý che giấu resource ngoài tenant, có thể dùng `404` cho cả resource không tồn tại và resource mà principal không được phép biết.

### 3.4. `409 Conflict` và `412 Precondition Failed`

`409` mô tả xung đột với trạng thái hiện tại của resource hoặc thao tác. Ví dụ, client muốn chuyển đơn hàng đã đóng sang trạng thái đang xử lý, hoặc tạo username đã tồn tại.

`412` phù hợp khi request có precondition HTTP như `If-Match` hoặc `If-Unmodified-Since` nhưng điều kiện không đúng. Ví dụ, client gửi ETag cũ khi cập nhật resource có version mới.

Nếu API dùng optimistic concurrency bằng ETag, hãy dùng `If-Match` và trả `412` khi precondition thất bại. Nếu API không dùng HTTP precondition nhưng business state không cho phép thao tác, `409` thường dễ hiểu hơn.

### 3.5. `422 Unprocessable Content` và validation

`422` phù hợp khi server hiểu content type và cú pháp request, nhưng không thể xử lý nội dung theo semantics của nó. Ví dụ JSON parse thành công, nhưng `startDate` muộn hơn `endDate`, số lượng vượt hạn mức hoặc một tổ hợp field không hợp lệ.

Một số API chọn trả `400` cho mọi validation error để đơn giản hóa contract. Điều đó có thể chấp nhận nếu được tài liệu hóa và dùng nhất quán. Không trộn hai quy tắc giữa endpoint mà không có lý do.

Không trả chi tiết validator nội bộ hoặc schema implementation không cần thiết. Có thể trả danh sách lỗi field đã được lọc, ví dụ `field`, `code` và thông điệp hướng dẫn an toàn; tránh echo toàn bộ input hoặc secret.

## 4. Phân biệt lỗi 5xx và lỗi dependency

### 4.1. `500 Internal Server Error`

Dùng `500` cho lỗi không dự kiến mà server không thể phân loại chính xác hơn. Ví dụ bug, invariant bị vi phạm, exception không được xử lý hoặc lỗi serialization response.

Không chuyển nguyên message của exception vào response. Client chỉ cần mã lỗi công khai và correlation ID. Log nội bộ có thể chứa stack trace đã kiểm soát, nhưng không được ghi password, token, cookie, raw body nhạy cảm hoặc dữ liệu cá nhân không cần thiết.

### 4.2. `502 Bad Gateway`

Gateway hoặc reverse proxy trả `502` khi nhận response không hợp lệ hoặc không thể sử dụng từ upstream. Ví dụ upstream reset kết nối, trả dữ liệu không đúng giao thức hoặc không hoàn tất handshake theo cách gateway chờ đợi.

Nếu ứng dụng trực tiếp gọi dependency trong process, lỗi đó có thể được map thành `500`, `503` hoặc một status nghiệp vụ tùy contract. Không tự động dùng `502` ở mọi tầng chỉ vì có một service khác tham gia; `502` có semantics gateway.

### 4.3. `503 Service Unavailable`

Dùng `503` khi server tạm thời không thể phục vụ, chẳng hạn đang maintenance, quá tải hoặc dependency thiết yếu không khả dụng. Có thể gửi `Retry-After` nếu server biết thời điểm hoặc khoảng thời gian phù hợp để client thử lại.

Không trả `503` cho mọi lỗi business hoặc lỗi validation. Client có thể retry và tạo thêm tải nếu status bị dùng sai. Nếu một dependency không thiết yếu lỗi nhưng request vẫn có thể hoàn thành một phần theo contract, hãy xử lý fallback phù hợp thay vì tự động trả `503`.

### 4.4. `504 Gateway Timeout`

`504` là timeout khi gateway/proxy không nhận được response kịp thời từ upstream. Timeout ở application server khi không đóng vai trò gateway có thể cần mapping khác theo API contract. Dù status nào, timeout không chứng minh thao tác upstream chưa xảy ra: client retry một thao tác ghi có thể tạo duplicate nếu không có idempotency strategy.

## 5. Error response có cấu trúc ổn định

Status code cho biết nhóm kết quả; response body cần một schema ổn định để client xử lý chi tiết. Một lựa chọn chuẩn là Problem Details for HTTP APIs (RFC 9457), thường dùng media type `application/problem+json`.

Ví dụ response validation:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
```

```json
{
  "type": "https://api.example.test/problems/validation-error",
  "title": "Request content is not valid",
  "status": 422,
  "detail": "One or more fields do not satisfy the request rules.",
  "instance": "/v1/orders",
  "code": "VALIDATION_FAILED",
  "requestId": "8b6c4a34-3e30-4a87-b9e8-4b4f0d5e3d11",
  "errors": [
    { "field": "quantity", "code": "OUT_OF_RANGE" }
  ]
}
```

Các field `type`, `title`, `status`, `detail` và `instance` là những thành phần chuẩn của Problem Details; `code`, `requestId` và `errors` là extension do API định nghĩa. `detail` không nên chứa stack trace, SQL, đường dẫn nội bộ hoặc raw input. `requestId` phải được tạo/kiểm tra theo policy nội bộ và không dùng làm credential.

### 5.1. Không để body mâu thuẫn với status line

Nếu HTTP response là `422`, trường `status` trong Problem Details cũng phải là `422`. Không trả HTTP `200` với body `status: 500`, hoặc HTTP `500` với body nói request không hợp lệ. Client, cache và monitoring cần nhận cùng một kết quả.

### 5.2. Error code ổn định, message có thể thay đổi

Client nên dựa vào `code` như `VALIDATION_FAILED`, `UNAUTHENTICATED`, `RESOURCE_CONFLICT` hoặc `RATE_LIMITED`, không dựa vào nội dung câu chữ có thể được dịch hoặc chỉnh sửa. Error code phải được tài liệu hóa và không tái sử dụng cho một nghĩa khác.

Thông điệp hướng người dùng có thể thay đổi theo ngôn ngữ. Message vận hành nội bộ có thể chi tiết hơn nhưng chỉ xuất hiện trong log/trace được bảo vệ.

### 5.3. Không echo dữ liệu nguy hiểm

Khi trả lỗi validation, không phản chiếu toàn bộ input vào `detail` hoặc `errors`. Một field có thể chứa password, token, HTML, newline hoặc payload rất lớn. Chỉ trả tên field đã được allowlist, mã lỗi và thông tin sửa request cần thiết. Nếu phải hiển thị giá trị, áp dụng encoding theo context ở client và giới hạn độ dài.

## 6. Header đi kèm status code

Một số status cần hoặc thường cần header bổ sung:

| Status | Header | Mục đích |
|---:|---|---|
| `401` | `WWW-Authenticate` | Cho biết authentication challenge/scheme phù hợp |
| `405` | `Allow` | Liệt kê method được resource hỗ trợ |
| `412` | `ETag`/precondition metadata nếu phù hợp | Hỗ trợ client lấy version mới và retry có kiểm soát |
| `429` | `Retry-After` khi xác định được | Gợi ý thời điểm client có thể thử lại |
| `503` | `Retry-After` khi phù hợp | Cho biết thời gian dự kiến service tạm ngừng |
| Error response nói chung | `Content-Type: application/problem+json` | Khai báo format Problem Details |

Không gửi header retry cho mọi lỗi. `Retry-After` cần phù hợp với rate-limit window hoặc thời gian service dự kiến phục hồi. Nếu client retry quá sớm, hệ thống có thể tiếp tục quá tải.

## 7. Ánh xạ lỗi tập trung trong ứng dụng

Không để mỗi controller tự viết `res.status(...)` cho mọi exception. Hãy định nghĩa error type ở lớp application/domain, rồi ánh xạ tập trung sang HTTP.

Ví dụ TypeScript:

```ts
type AppErrorCode =
  | 'INVALID_REQUEST'
  | 'UNAUTHENTICATED'
  | 'FORBIDDEN'
  | 'NOT_FOUND'
  | 'CONFLICT'
  | 'PRECONDITION_FAILED'
  | 'UNPROCESSABLE_CONTENT'
  | 'RATE_LIMITED'
  | 'DEPENDENCY_UNAVAILABLE'
  | 'INTERNAL_ERROR';

type ErrorMapping = {
  status: number;
  publicCode: string;
  title: string;
};

const errorMappings: Record<AppErrorCode, ErrorMapping> = {
  INVALID_REQUEST: { status: 400, publicCode: 'INVALID_REQUEST', title: 'Bad request' },
  UNAUTHENTICATED: { status: 401, publicCode: 'UNAUTHENTICATED', title: 'Authentication required' },
  FORBIDDEN: { status: 403, publicCode: 'FORBIDDEN', title: 'Forbidden' },
  NOT_FOUND: { status: 404, publicCode: 'NOT_FOUND', title: 'Not found' },
  CONFLICT: { status: 409, publicCode: 'CONFLICT', title: 'Conflict' },
  PRECONDITION_FAILED: { status: 412, publicCode: 'PRECONDITION_FAILED', title: 'Precondition failed' },
  UNPROCESSABLE_CONTENT: { status: 422, publicCode: 'UNPROCESSABLE_CONTENT', title: 'Unprocessable content' },
  RATE_LIMITED: { status: 429, publicCode: 'RATE_LIMITED', title: 'Too many requests' },
  DEPENDENCY_UNAVAILABLE: { status: 503, publicCode: 'DEPENDENCY_UNAVAILABLE', title: 'Service unavailable' },
  INTERNAL_ERROR: { status: 500, publicCode: 'INTERNAL_ERROR', title: 'Internal server error' }
};

function toProblemDetails(error: AppError, requestId: string) {
  const mapping = errorMappings[error.code] ?? errorMappings.INTERNAL_ERROR;
  return {
    type: `https://api.example.test/problems/${mapping.publicCode.toLowerCase()}`,
    title: mapping.title,
    status: mapping.status,
    code: mapping.publicCode,
    requestId
  };
}
```

Đây là ví dụ rút gọn. Trong ứng dụng thực tế, response builder cần thiết lập `Content-Type`, các header bắt buộc như `WWW-Authenticate` cho `401`, `Allow` cho `405` và `Retry-After` khi phù hợp. Không đưa `error.message` hoặc `error.stack` tùy ý vào body. Lỗi không nhận diện phải rơi về `500` và được log nội bộ.

### 7.1. Giữ domain error độc lập HTTP

Domain layer không nên phụ thuộc trực tiếp vào status code. Ví dụ, domain có thể phát `OrderAlreadyClosed`; HTTP adapter ánh xạ thành `409`. Nếu cùng logic được gọi từ message consumer, CLI hoặc job nền, nó không cần giả lập HTTP response.

Tách domain error khỏi transport giúp mapping nhất quán giữa REST, GraphQL adapter, webhook và internal API. Mỗi transport vẫn có thể có semantics riêng, nhưng phải có contract rõ ràng.

## 8. Không làm lộ tài nguyên và chi tiết nội bộ qua status

Status code cũng có thể tiết lộ thông tin. Ví dụ, trả `403` cho ID tồn tại nhưng `404` cho ID không tồn tại có thể giúp attacker dò resource. Nếu policy yêu cầu che giấu sự tồn tại của tài nguyên ngoài tenant, trả cùng `404` cho cả hai trường hợp và bảo đảm thời gian xử lý không tạo khác biệt rõ rệt nếu threat model cần.

Một số nguyên tắc:

- Không trả `500` kèm stack trace hoặc message từ database/parser.
- Không dùng status khác nhau để tiết lộ email có đăng ký hay không nếu sản phẩm cần chống account enumeration.
- Không trả chi tiết role, permission nội bộ hoặc tên tenant trong lỗi `403`.
- Không echo token, cookie, password, raw XML/JSON hoặc payload XSS trong error body.
- Dùng request/correlation ID an toàn để hỗ trợ tra cứu log; ID không được chứa input tùy ý.
- Log nội bộ có phân quyền, retention và redaction phù hợp.

Không phải lúc nào cũng cần che giấu `403` thành `404`. Hãy chọn theo threat model và tài liệu hóa để client hiểu hành vi. Điều quan trọng là không vô tình tiết lộ thông tin qua sự khác biệt không có chủ đích.

## 9. Retry, idempotency và status code

Client thường dùng status code để quyết định retry. Mapping sai có thể gây duplicate operation hoặc tạo retry storm.

| Kết quả | Retry mặc định? | Ghi chú |
|---|---|---|
| `400`, `401`, `403`, `404`, `405`, `415`, `422` | Thường không | Client cần sửa request, credential, quyền hoặc endpoint |
| `409` | Không tự động | Có thể cần đọc trạng thái mới hoặc giải quyết conflict |
| `412` | Không với representation cũ | Fetch ETag/version mới rồi tạo request mới |
| `429` | Có điều kiện | Tuân theo `Retry-After` và backoff |
| `500` | Có điều kiện | Chỉ retry thao tác an toàn/idempotent hoặc có idempotency key |
| `502`, `503`, `504` | Có điều kiện | Exponential backoff, jitter, giới hạn số lần; thao tác ghi cần idempotency |

Timeout không chứng minh server chưa thực hiện thao tác. Ví dụ client gửi lệnh thanh toán, upstream đã xử lý nhưng gateway timeout trước khi nhận response. Retry mà không có idempotency key hoặc cơ chế deduplication có thể tạo giao dịch hai lần.

Định nghĩa idempotency theo operation và principal; không dùng request ID hoặc correlation ID thay thế nếu semantics không tương ứng. Response status cần nhất quán để client có thể áp dụng retry policy an toàn.

## 10. Kiểm thử status code contract

Mỗi endpoint nên có test cho success path và các nhóm lỗi quan trọng. Kiểm tra status line, header, error body và side effect; không chỉ assert rằng response có lỗi.

| Test case | Kết quả mong đợi | Kiểm tra bổ sung |
|---|---|---|
| JSON malformed | `400` | Không gọi business service, không ghi một phần dữ liệu |
| Content-Type không hỗ trợ | `415` | Response có error code ổn định |
| Thiếu/expired credential | `401` | Có `WWW-Authenticate` phù hợp; không tiết lộ token |
| Principal thiếu quyền | `403` hoặc `404` theo policy | Không có side effect; không lộ resource ngoài phạm vi |
| Resource không tồn tại | `404` | Cùng semantics với policy che giấu resource nếu áp dụng |
| Method không hỗ trợ | `405` | Có `Allow` |
| Body quá lớn | `413` | Từ chối sớm trước khi buffer toàn bộ |
| Body parse được nhưng field không hợp lệ | `422` hoặc policy `400` đã công bố | Body không echo raw input; field errors có allowlist |
| State conflict | `409` | Resource không chuyển trạng thái sai |
| ETag mismatch | `412` | Không ghi dữ liệu; trả metadata phù hợp nếu cần |
| Rate limit | `429` | `Retry-After` hoặc metadata rate-limit theo contract |
| Lỗi không dự kiến | `500` | Response chung, log nội bộ có request ID |
| Dependency unavailable | `503`/`502` theo vai trò | Retry policy và circuit breaker hoạt động |
| Gateway timeout | `504` ở gateway | Kiểm tra idempotency trước retry thao tác ghi |

### 10.1. Contract test xuyên endpoint

Tạo bộ test dùng chung cho error handler để xác minh mọi endpoint trả đúng Problem Details schema, content type, error code và status. Có thể dùng test matrix hoặc OpenAPI response definitions để so sánh implementation với contract.

Khi thêm error code mới, cần cập nhật mapping, API documentation, client handling và monitoring classification. Không để controller mới tự tạo một response envelope khác với phần còn lại của API.

### 10.2. Monitoring và alerting

Theo dõi tỷ lệ 4xx theo error code và endpoint để phát hiện client regression, credential issue hoặc probing. Theo dõi 5xx theo service/dependency, latency, timeout và saturation. Không gộp mọi 4xx thành lỗi server; cũng không bỏ qua 5xx chỉ vì response body có một `code` nghiệp vụ.

Alert nên dựa vào tỷ lệ, mức độ ảnh hưởng và xu hướng thay vì một status đơn lẻ. Ví dụ, tăng `401` có thể là token expiry sau deploy; tăng `429` có thể là client retry quá mức; tăng `502/504` có thể là dependency hoặc network issue.

## 11. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Trả `200` cho mọi lỗi | Client/monitoring hiểu nhầm thành công | Dùng status HTTP đúng semantics |
| Dùng `400` cho mọi lỗi | Không phân biệt validation, auth, conflict và dependency | Error taxonomy và mapper tập trung |
| Nhầm `401` với `403` | Client refresh token hoặc login lại không cần thiết | `401` cho authentication; `403` cho authorization |
| Trả `404`/`403` không nhất quán | Resource enumeration hoặc client khó hiểu | Quy định masking theo threat model |
| Dùng `500` cho lỗi validation | Monitoring nhiễu, client retry sai | Phân loại 4xx phù hợp |
| Trả `500` với stack trace | Rò rỉ path, SQL, dependency và dữ liệu nội bộ | Problem Details an toàn, log riêng |
| Không gửi `WWW-Authenticate`/`Allow` | Response thiếu semantics HTTP cần thiết | Thiết lập header theo status |
| Retry mọi `5xx` vô điều kiện | Duplicate writes và retry storm | Backoff, jitter, timeout budget và idempotency |
| Echo raw request trong validation error | XSS, log/data leakage hoặc response quá lớn | Trả field/code đã lọc và giới hạn |
| Mapping riêng ở từng controller | Status/error envelope không nhất quán | Central error taxonomy và adapter |

## 12. Checklist triển khai

- [ ] Mỗi loại lỗi có error code nội bộ/public ổn định và HTTP mapping được tài liệu hóa.
- [ ] `400`, `401`, `403`, `404`, `405`, `409`, `412`, `413`, `415`, `422`, `429` được dùng theo đúng semantics.
- [ ] Lỗi nội bộ và dependency được phân biệt giữa `500`, `502`, `503`, `504` theo vai trò server/gateway.
- [ ] `401` có `WWW-Authenticate`; `405` có `Allow`; `Retry-After` được dùng khi phù hợp.
- [ ] Status line và field `status` trong Problem Details không mâu thuẫn.
- [ ] Error response có schema ổn định, mã máy đọc được và không chứa stack trace/raw input/secret.
- [ ] Unknown exception rơi về `500` an toàn và được log nội bộ.
- [ ] Chính sách `403`/`404` bảo vệ thông tin resource và tenant được áp dụng nhất quán.
- [ ] Client retry dựa trên status, backoff và idempotency; timeout không bị hiểu là thao tác chưa xảy ra.
- [ ] Domain/application error được tách khỏi HTTP adapter khi có nhiều transport.
- [ ] Contract test kiểm tra status, header, body và side effect trên các endpoint.
- [ ] Monitoring phân loại 4xx/5xx theo endpoint, error code và dependency.
- [ ] Log có request ID an toàn nhưng không ghi token, cookie, password hoặc payload nhạy cảm.

Status code nhất quán giúp client hiểu cần sửa request, xác thực, kiểm tra quyền, xử lý conflict hay retry sau sự cố. Hãy định nghĩa error taxonomy, ánh xạ tập trung theo semantics HTTP, trả Problem Details có cấu trúc và bảo vệ thông tin nội bộ. Khi status, header, error code và side effect cùng phản ánh một kết quả, API dễ tích hợp, dễ vận hành và ít tạo ra retry hoặc rò rỉ thông tin ngoài ý muốn.
