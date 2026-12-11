# Đọc lỗi dạng Problem Details hoặc cấu trúc riêng của nhà cung cấp

> **Chương:** Phản hồi và lỗi  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ: URI, header, phương thức, phản hồi, xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử mạng bất thường.  
> **Thực hành:** JDK `HttpClient`, Spring `RestClient` và `WebClient`.

## 1. Vì sao chỉ kiểm tra status code là chưa đủ?

Khi một HTTP client gọi dịch vụ bên ngoài và nhận `400`, `409`, `422`, `429` hoặc `503`, mã trạng thái giúp biết *nhóm kết quả* nhưng không đủ giải thích hành động tiếp theo. Hai request cùng nhận `422 Unprocessable Content` có thể sai hai trường dữ liệu khác nhau. Hai response `503 Service Unavailable` có thể đến từ gateway hoặc dịch vụ đích, có hoặc không có hướng dẫn thử lại.

Ví dụ dịch vụ thanh toán gọi API tạo hóa đơn:

```http
POST /v1/invoices HTTP/1.1
Host: billing.example.test
Content-Type: application/json
Accept: application/json, application/problem+json

{"customerId":"C-42","amount":-100}
```

Máy chủ có thể trả một trong hai cấu trúc:

**Problem Details theo chuẩn HTTP API:**

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://billing.example.test/problems/invalid-invoice",
  "title": "Hóa đơn không hợp lệ",
  "status": 422,
  "detail": "amount phải lớn hơn 0",
  "instance": "/v1/requests/req-729",
  "invalid-params": [
    {"name": "amount", "reason": "must be positive"}
  ]
}
```

**Cấu trúc JSON riêng của nhà cung cấp:**

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json

{
  "error": {
    "code": "INVALID_AMOUNT",
    "message": "amount must be positive",
    "requestId": "req-729",
    "details": [
      {"field": "amount", "rule": "POSITIVE"}
    ]
  }
}
```

Cả hai cùng biểu thị một lỗi xử lý dữ liệu, nhưng **đường dẫn JSON, định danh loại lỗi và metadata** khác nhau. HTTP client không nên lặp lại logic đọc các dạng lỗi ở mọi chỗ gọi API. Một **bộ giải mã lỗi** tại ranh giới tích hợp nên đọc status, headers, body rồi chuẩn hóa thành một kết quả lỗi mà phần nghiệp vụ sử dụng được.

Sau bài này, bạn có thể:

- Đọc chính xác các trường chuẩn của **Problem Details** theo RFC 9457.
- Phân biệt cấu trúc lỗi chuẩn với JSON lỗi do nhà cung cấp tự thiết kế.
- Kết hợp status thực tế, `Content-Type`, `Retry-After`, request ID và response body khi phân loại lỗi.
- Xây bộ giải mã lỗi có fallback an toàn trong JDK `HttpClient`, `RestClient` và `WebClient`.
- Kiểm thử response lỗi bị cắt, không phải JSON, body lớn, thiếu field, sai media type và lỗi mạng không có HTTP response.

## 2. Ba lớp thông tin trong một response lỗi

Nên tách một lỗi HTTP thành ba lớp để không mất ý nghĩa:

| Lớp | Nguồn | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- | --- |
| **Kết quả HTTP** | Status line / `:status` | HTTP request này được xử lý ra sao? | `422`, `429`, `503` |
| **Metadata giao thức** | Headers | Payload có định dạng gì? Đợi bao lâu? Dấu vết ở đâu? | `Content-Type`, `Retry-After`, `X-Request-ID` |
| **Mô tả lỗi** | Body nếu có | Lỗi cụ thể là loại nào, trường nào và cần hành động gì? | Problem Details `type`; vendor `error.code` |

Lớp thứ ba **có thể không tồn tại**. Một reverse proxy có thể trả `502` với trang HTML, một gateway có thể trả `429` không body, hoặc kết nối có thể đứt trước khi client nhận status. Một bộ xử lý lỗi tin cậy cần bao trùm cả những trường hợp này.

```mermaid
flowchart TD
    A["HTTP client gọi upstream"] --> B{"Đã nhận response HTTP?"}
    B -- "Không" --> T["Lỗi transport/timeout/TLS<br/>không có status và body"]
    B -- "Có" --> C["Lấy status + headers"]
    C --> D{"Có body và media type phù hợp?"}
    D -- "Không" --> F["Lỗi HTTP với metadata tối thiểu<br/>và fallback an toàn"]
    D -- "Có" --> E{"Định dạng lỗi?"}
    E -- "application/problem+json" --> P["Đọc Problem Details"]
    E -- "JSON riêng của vendor" --> V["Đọc schema do vendor công bố"]
    E -- "Khác hoặc không hợp lệ" --> F
    P --> N["Chuẩn hóa RemoteError"]
    V --> N
    F --> N
    T --> U["Phân loại transport failure<br/>hoặc outcome unknown"]
    N --> R["Policy nghiệp vụ: sửa input,<br/>đối soát, retry hoặc báo lỗi"]
```

**Một lỗi HTTP được nhận đầy đủ khác một lỗi mạng.** Với status `503`, client có phản hồi từ một thành phần HTTP. Với read timeout/reset không có phản hồi hoàn chỉnh, client có thể không biết server đã thực hiện thao tác nghiệp vụ hay chưa. Sự khác biệt này quyết định tính an toàn của retry.

## 3. Problem Details là gì?

**RFC 9457 — Problem Details for HTTP APIs** quy định cách trình bày thông tin lỗi có thể đọc bằng máy cho HTTP API, thay thế RFC 7807 trước đó. Định dạng JSON dùng media type:

```http
Content-Type: application/problem+json
```

Một Problem Details object là một **JSON object** chứa các field chuẩn có tên cố định và có thể có **extension members** do ứng dụng định nghĩa. Nó thường dùng cho lỗi 4xx/5xx, nhưng cần dựa vào status thực tế và ngữ nghĩa endpoint thay vì khẳng định media type tự quyết định status.

### 3.1. Năm trường chuẩn quan trọng

| Trường | Kiểu dữ liệu | Ý nghĩa | Quy tắc đọc |
| --- | --- | --- | --- |
| `type` | String, URI reference | Định danh **loại vấn đề**; thường là URI có thể xem tài liệu mô tả lỗi | Nếu thiếu, mặc định là `about:blank`. Nên dùng URI tuyệt đối ổn định khi API định nghĩa loại lỗi riêng |
| `title` | String | Mô tả ngắn gọn, dễ đọc của **loại vấn đề** | Thông thường ổn định cho cùng `type` (trừ bản địa hóa); không dùng để phân nhánh logic |
| `status` | Number, số nguyên HTTP status | Status mà máy chủ tạo problem muốn thông báo | Là **thông tin bổ sung/advisory**; HTTP status thực tế của response vẫn là nguồn quyết định |
| `detail` | String | Giải thích cụ thể cho **lần phát sinh lỗi này** | Dành cho con người; không parse chuỗi để xác định mã lỗi hoặc quyết định retry |
| `instance` | String, URI reference | Định danh một **lần xảy ra vấn đề** | Có thể là URI tương đối; không giả định luôn là URL có thể truy cập hoặc tự gửi credential để GET |

Không trường nào trong năm trường trên là bắt buộc xuất hiện trong mọi Problem Details object. Nếu thiếu `type`, ý nghĩa mặc định là `about:blank`; với `about:blank`, title thường phản ánh cụm mô tả của HTTP status. Nếu server đưa giá trị field **sai kiểu**, client nên bỏ qua hoặc coi body không hợp lệ theo policy thay vì để một `ClassCastException` phá toàn bộ luồng xử lý.

### 3.2. `type` là mã loại lỗi ổn định

Ví dụ:

```json
{
  "type": "https://api.example.test/problems/insufficient-balance",
  "title": "Không đủ số dư",
  "status": 409,
  "detail": "Ví nguồn không đủ để thực hiện giao dịch",
  "instance": "/requests/req-728"
}
```

Trong ứng dụng, giá trị `type` như `https://api.example.test/problems/insufficient-balance` có thể dùng để ánh xạ thành `INSUFFICIENT_BALANCE` nếu hợp đồng của nhà cung cấp cam kết URI đó ổn định. Không nên phân loại bằng văn bản tiếng Việt của `title` hoặc `detail` vì văn bản có thể được dịch, đổi nội dung hoặc chứa dữ liệu động.

Không **bắt buộc** `type` phải là đường dẫn HTTP có thể mở; nó là URI reference. Tuy nhiên, dùng URI tuyệt đối, ổn định và có tài liệu khi có thể giúp các bên tích hợp. **Không tự động HTTP GET một `type` hoặc `instance` chưa được xác minh**: một URI do upstream trả về không phải quyền cho client gửi token hoặc truy cập mạng tùy ý.

### 3.3. `status` trong body không thay thế status HTTP

Xét response mâu thuẫn:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json

{"type":"https://api.example.test/problems/rate-limit",
 "title":"Quá nhiều yêu cầu","status":429}
```

HTTP client phải ghi nhận **HTTP status thực tế là 503**. Trường `status: 429` trong body là thông tin được server khai báo, có thể đã lỗi hoặc bị thay đổi khi qua proxy/gateway. Nên ghi nhận **mismatch để điều tra**, không âm thầm thay `503` bằng `429` khi quyết định backoff và retry.

Nếu Problem Details không có trường `status` thì vẫn có thể là response hợp lệ. Đừng coi thiếu `status` là lỗi parse. Nếu nó hiện diện nhưng là chuỗi `"422"` thay vì số `422`, đó không phải kiểu dữ liệu chuẩn; không nên ép kiểu trong im lặng rồi coi như đáp ứng RFC.

### 3.4. Extension members không thuộc năm trường chuẩn

RFC 9457 cho phép mở rộng object với các field bổ sung phù hợp từng loại problem. Ví dụ:

```json
{
  "type": "https://api.example.test/problems/invalid-parameters",
  "title": "Tham số không hợp lệ",
  "status": 422,
  "detail": "Một hoặc nhiều trường dữ liệu chưa hợp lệ",
  "instance": "/requests/req-729",
  "invalid-params": [
    {"name": "email", "reason": "invalid format"},
    {"name": "quantity", "reason": "must be positive"}
  ],
  "errorCode": "INV_422_01"
}
```

Ở đây `invalid-params` và `errorCode` **là extension của API minh họa**, không phải các field chuẩn mà mọi server Problem Details phải hỗ trợ. Một API khác có thể đặt `violations`, `errors`, `fieldErrors` hoặc không trả trường phụ nào.

Để tương thích rộng, các tên extension mới nên tuân thủ khuyến nghị đặt tên của RFC (bắt đầu bằng chữ cái, dùng ký tự chữ/số/`_` và có độ dài ít nhất ba ký tự). Những API sẵn có có thể dùng tên khác; khi tích hợp cần đọc **đúng contract hiện hành**, không đoán tên.

**Không được ghi đè nghĩa của năm trường chuẩn** bằng extension có cùng tên. Một nhà cung cấp dùng `status: "INVALID_INPUT"` là schema riêng hoặc một Problem Details không đúng chuẩn, chứ không phải biến thể được RFC định nghĩa.

### 3.5. Trường nào phù hợp cho logic máy?

| Nhu cầu | Dùng thông tin gì? | Tránh |
| --- | --- | --- |
| Phân loại nhóm lỗi HTTP | **Status thực tế** | Chỉ dựa vào `status` trong body |
| Nhận diện loại lỗi ổn định | `type` theo hợp đồng API, hoặc extension code đã cam kết | So chuỗi `title`/`detail` bằng ngôn ngữ tự nhiên |
| Hiển thị lỗi cho người dùng | Mã lỗi chuẩn hóa và thông điệp an toàn do ứng dụng kiểm soát | Hiển thị thẳng `detail` có thể chứa dữ liệu nhạy cảm hoặc không phù hợp |
| Tra cứu log phía nhà cung cấp | `instance` hoặc request ID được tài liệu hóa | Cho rằng `instance` luôn là URL public |
| Xác định có thể retry không | Status, method, idempotency, deadline, `Retry-After` và quy tắc vendor | Retry chỉ vì `title` chứa từ “temporary” |
| Tìm trường nhập sai | Extension validation theo **schema cụ thể** | Giả định mọi `application/problem+json` đều có `invalid-params` |

## 4. Cấu trúc lỗi riêng của nhà cung cấp

Nhiều API chưa dùng Problem Details, hoặc cung cấp định dạng riêng vì lịch sử và hệ sinh thái. Các dạng sau đều phổ biến trong thiết kế API, nhưng **không phải chuẩn chung**:

**Một object `error` lồng bên trong:**

```json
{
  "error": {
    "code": "CARD_DECLINED",
    "message": "Card was declined",
    "requestId": "pay-req-731"
  }
}
```

**Mã và thông điệp ở cấp cao nhất:**

```json
{
  "code": "ORDER_NOT_FOUND",
  "message": "Order 42 does not exist",
  "traceId": "8b79..."
}
```

**Danh sách lỗi validation:**

```json
{
  "errors": [
    {"field": "email", "code": "INVALID_FORMAT"},
    {"field": "quantity", "code": "OUT_OF_RANGE"}
  ]
}
```

**Cấu trúc chỉ có thông báo:**

```json
{"message": "Unable to process the request"}
```

Không có quy tắc “mọi JSON lỗi phải có `error.message`”. Để tích hợp ổn định, cần lập bản đồ **đúng phiên bản API đối tác**:

| Đặc điểm cần xác minh | Câu hỏi |
| --- | --- |
| Media type | `application/json`, `application/problem+json` hay `application/vnd.vendor.error+json`? |
| Vị trí mã lỗi | `error.code`, `code`, `errors[].code` hay header riêng? |
| Mã ổn định | Mã như `CARD_DECLINED` có được cam kết giữa các phiên bản không? |
| Ngôn ngữ | `message` có được bản địa hóa hoặc thay đổi theo môi trường? |
| Validation | Nhiều lỗi theo mảng hay chỉ trả lỗi đầu tiên? Field path dùng dấu chấm, JSON Pointer hay định dạng riêng? |
| Retry | Có `retryable`, `Retry-After`, tài liệu rate limit, mã vendor dành cho lỗi tạm thời không? |
| Dấu vết | Request ID nằm ở response header, body hay cả hai? |
| Tương thích | Có thể thêm field mới, bỏ field, thay kiểu dữ liệu hoặc thay wrapper không? |
| Độ nhạy cảm | Body lỗi có lộ email, token, SQL, stack trace, dữ liệu của tenant khác không? |

Một API có thể trả **nhiều schema lỗi** ở các tầng: ứng dụng đích trả Problem Details cho lỗi validation, nhưng gateway trả JSON riêng cho `429` hoặc HTML cho `502`. Phải kiểm tra bằng thực tế, không suy ra từ tài liệu endpoint thành công.

### 4.1. Mã lỗi vendor và HTTP status có vai trò khác nhau

Giả sử response:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json

{"error":{"code":"ORDER_ALREADY_PAID","message":"Already paid"}}
```

`409` cho biết **xung đột** ở mức HTTP. `ORDER_ALREADY_PAID` cho phép caller thực hiện nhánh nghiệp vụ cụ thể nếu vendor cam kết mã ổn định. Khi chuyển nhà cung cấp, có thể chuẩn hóa thành lỗi miền `AlreadyPaid` mà không bắt mọi service biết chuỗi của vendor.

Đừng dùng `message` để phân nhánh `if (message.contains("paid"))`: văn bản có thể được bản địa hóa, thay đổi dấu câu hoặc được sửa mà không đổi contract.

### 4.2. Không mọi API đều dùng đúng mã HTTP

Đôi khi server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":false,"error":{"code":"VALIDATION_FAILED"}}
```

Theo HTTP, request nhận `200`; theo **hợp đồng ứng dụng**, body biểu diễn một lỗi. Adapter phải nhận diện nếu endpoint quy định cách này. Tuy nhiên, không nên tự coi mọi body có field `error` là thất bại khi API chưa quy định, vì field đó có thể là dữ liệu nghiệp vụ hợp lệ.

Một API mới nên chọn status phản ánh kết quả request đúng ngữ nghĩa HTTP. Với API đã tồn tại, client cần xử lý contract thực tế và ghi rõ **lỗi kiểu envelope dưới 200** để vận hành đo được thành công/thất bại nghiệp vụ chính xác.

## 5. Quy trình đọc response lỗi có khả năng chịu lỗi

### Bước 1 — Phân biệt lỗi HTTP và lỗi không có response

Một client có thể gặp:

- **Có response:** `400`, `401`, `403`, `404`, `409`, `422`, `429`, `500`, `502`, `503`, `504` — có thể đọc status, headers và đôi khi body.
- **Không có response hợp lệ:** lỗi DNS, connect timeout, TLS handshake, reset kết nối, read/request timeout, cancellation hoặc dữ liệu response không hoàn chỉnh.

Với POST có side effect, timeout **không chứng minh** server chưa xử lý. Cần chính sách idempotency, mã tham chiếu hoặc đối soát theo hợp đồng. Không tự chuyển mọi `IOException` thành “server trả 500”.

### Bước 2 — Đọc status và các header có ích trước

Những header thường cần quan tâm:

| Header | Tác dụng | Điều không nên giả định |
| --- | --- | --- |
| `Content-Type` | Cho biết định dạng body hiện diện | Không có hoặc sai media type vẫn có thể xảy ra; không ép parse JSON |
| `Retry-After` | Có thể hướng dẫn khoảng đợi khi `429`, `503` hoặc tình huống API định nghĩa | Không đảm bảo retry an toàn cho POST, không đảm bảo lần sau thành công |
| `WWW-Authenticate` | Challenge hoặc gợi ý xác thực khi `401` | Không nhất thiết việc lấy token mới sẽ sửa lỗi scope/audience |
| `Proxy-Authenticate` | Thông tin xác thực proxy ở `407` | Không đồng nhất với credential origin |
| `X-Request-ID` / ID vendor | Cho phép đối chiếu log với nhà cung cấp | Không bảo đảm đáng tin cậy nếu bắt nguồn từ client ngoài |
| `traceparent` và context tracing | Liên kết các span nếu hạ tầng hỗ trợ | Không dùng trace ID làm token hoặc metric label có cardinality cao |
| `Location` | Có thể chỉ tài nguyên hoặc điểm theo dõi theo contract | Không tự theo URL chưa xác minh, nhất là khi có credential |

Không có header nào mặc định biến lỗi thành **có thể retry**. Quyết định retry phải kết hợp trạng thái thực tế, ngữ nghĩa method, tính idempotent và deadline.

### Bước 3 — Chọn parser bằng Content-Type và contract

Ví dụ:

```text
application/problem+json                 -> Problem Details parser
application/problem+json; charset=utf-8  -> Problem Details parser
application/json                         -> Vendor parser theo endpoint
application/vnd.partner.error+json       -> Vendor parser đã cấu hình
text/html                                -> Fallback HTTP error
không có Content-Type                    -> Fallback, hoặc sniff có kiểm soát nếu contract yêu cầu
```

Tên media type **không phân biệt chữ hoa/chữ thường** về ngữ nghĩa; tham số `; charset=...` không phải một phần của tên loại nội dung. Không so sánh chuỗi `Content-Type` nguyên xi với `"application/problem+json"` mà bỏ qua tham số. Cũng không coi mọi loại `+json` đều là Problem Details: `application/vnd.partner.error+json` là một media type JSON riêng.

Nếu server trả `application/problem+json` nhưng payload JSON không đúng cấu trúc, phải có fallback. Ngược lại, nếu server trả `application/json` chứa các field giống Problem Details, chỉ diễn giải thành Problem Details khi **hợp đồng endpoint** cho phép; không nên suy đoán toàn bộ JSON cùng tên field đều mang ngữ nghĩa RFC.

### Bước 4 — Giới hạn dữ liệu trước khi parse

Body lỗi là dữ liệu **không đáng tin**. Server hoặc gateway có thể trả một trang HTML nhiều megabyte, JSON lồng sâu hoặc nội dung không hợp lệ. Nên:

1. Có giới hạn số **byte** đọc từ response lỗi và giới hạn bộ nhớ của transport/decoder.
2. Có giới hạn độ sâu JSON, số lượng field/extension và độ dài chuỗi theo nhu cầu ứng dụng.
3. Phân loại “body bị cắt” thành lỗi không đủ dữ liệu, không tự sửa thành JSON hợp lệ.
4. Không log toàn bộ body lỗi hoặc stack trace upstream nếu chứa PII, credential hay thông tin hạ tầng.
5. Áp bộ mã/decoder đúng media type và contract; với JSON thông thường dùng UTF-8 khi không có yêu cầu đặc thù.

Một đoạn mã chỉ kiểm tra `body.length()` **sau khi đã đọc toàn bộ body vào RAM** không thay thế giới hạn ở tầng transport. Điều đó chỉ giúp tránh parse quá nhiều ký tự, không bảo vệ khỏi body khổng lồ đã tải về.

### Bước 5 — Chuẩn hóa thành kiểu lỗi trong ứng dụng

Một cấu trúc trung gian có thể như sau:

```text
RemoteError
  httpStatus        : trạng thái HTTP thực nhận
  origin            : tên downstream / gateway nếu xác định được
  format            : PROBLEM / VENDOR / UNSTRUCTURED
  stableCode        : mã lỗi nội bộ hoặc vendor code đã chuẩn hóa
  problemType       : URI type, nếu có
  humanTitle        : title/message để hỗ trợ điều tra, có thể bỏ khi hiển thị
  occurrenceId      : instance/request ID đã kiểm tra
  retryAfter        : thông tin từ header, nếu hợp lệ
  statusMismatch    : body.status khác HTTP status?
  retryPolicy       : quyết định ở tầng chính sách, không tự suy từ body
```

Kiểu trên là mô hình thiết kế, **không phải class chuẩn của JDK hoặc Spring**. Nó giúp caller không phụ thuộc trực tiếp vào `JsonNode`, `RestClientResponseException`, `WebClientResponseException` hoặc từng biến thể JSON của đối tác.

### Bước 6 — Quyết định hành động theo chính sách

| Status thường gặp | Hành động khởi đầu hợp lý | Dữ liệu body dùng để làm gì? |
| --- | --- | --- |
| `400` / `422` | Xác minh request/validation, thường không retry y nguyên | Error type/code và trường không hợp lệ |
| `401` | Kiểm tra credential, challenge, có thể refresh token đúng hợp đồng | Mã lỗi rõ hơn nếu vendor cung cấp |
| `403` | Kiểm tra quyền, scope, tenant; không retry mù | Mã chính sách hoặc giới hạn truy cập |
| `404` | Xử lý không tìm thấy; kiểm tra contract resource/operation | Phân biệt tài nguyên vắng mặt với lỗi route |
| `409` / `412` | Xử lý xung đột nghiệp vụ, ETag/điều kiện tiên quyết | Mã conflict ổn định |
| `429` | Giới hạn tải; có thể tôn trọng `Retry-After`, backoff và deadline | Phân biệt quota, rate limit, tạm khóa theo vendor |
| `500` / `502` / `503` / `504` | Theo dõi sự cố upstream; retry có điều kiện khi an toàn | Thông tin hỗ trợ điều tra, không hiển thị stack trace |
| `200` kèm error envelope riêng | Áp hợp đồng vendor, phân loại lỗi nghiệp vụ | Đọc `success`/`error.code` khi hợp đồng quy định |
| Timeout hoặc reset sau POST | Đánh dấu **outcome unknown**, không khẳng định thất bại | Không có body HTTP đáng tin để đọc |

**Không có quy tắc “đọc thấy `retryable: true` thì cứ retry”.** Một vendor field như vậy chỉ là một tín hiệu; nếu thao tác có side effect, server đã thực hiện một phần hay client sắp hết deadline, retry vẫn có thể sai.

## 6. Ví dụ Java: bộ giải mã lỗi dùng chung

JDK `HttpClient` cung cấp status, headers và body nhưng **không tích hợp sẵn JSON parser**. Ví dụ dưới dùng **Jackson Databind 2.x** (dependency ngoài JDK) và cú pháp Java 11+. Nó chỉ giải mã các field quan trọng, giữ HTTP status thực tế, cho phép fallback khi body không đọc được và không đưa `detail/message` chưa kiểm duyệt vào exception message.

> **Giả định:** Trước khi gọi decoder, tầng HTTP đã giới hạn kích thước body nhận vào. Ngưỡng ký tự trong ví dụ chỉ là hàng rào bổ sung; ứng dụng production phải cấu hình giới hạn **byte** và độ sâu JSON từ phía nhận.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Locale;

public final class ApiErrorDecoder {
    private static final int MAX_TEXT_CHARS = 8192;
    private final ObjectMapper mapper = new ObjectMapper();

    public static final class RemoteError {
        public final int httpStatus;
        public final String format;
        public final String stableCode;
        public final String problemType;
        public final String diagnosticText;
        public final String occurrence;
        public final boolean statusMismatch;

        public RemoteError(int httpStatus, String format,
                String stableCode, String problemType, String diagnosticText,
                String occurrence, boolean statusMismatch) {
            this.httpStatus = httpStatus;
            this.format = format;
            this.stableCode = stableCode;
            this.problemType = problemType;
            this.diagnosticText = diagnosticText;
            this.occurrence = occurrence;
            this.statusMismatch = statusMismatch;
        }

        // Chỉ dùng mã đã giới hạn ký tự/độ dài khi tạo thông điệp log.
        public String safeMessage() {
            return "Upstream HTTP " + httpStatus + " (" + stableCode + ")";
        }
    }

    public RemoteError decode(int httpStatus, String contentType,
                              String body) {
        RemoteError fallback = new RemoteError(
                httpStatus, "UNSTRUCTURED", "HTTP_" + httpStatus,
                null, null, null, false);

        if (!isJson(contentType) || body == null || body.isBlank()
                || body.length() > MAX_TEXT_CHARS) {
            return fallback;
        }

        try {
            JsonNode root = mapper.readTree(body);
            if (root == null || !root.isObject()) {
                return fallback;
            }

            if (baseMediaType(contentType).equals("application/problem+json")) {
                String type = stringField(root, "type");
                if (type == null) {
                    type = "about:blank";
                }
                String title = stringField(root, "title");
                String instance = stringField(root, "instance");
                JsonNode declaredStatus = root.get("status");
                boolean mismatch = declaredStatus != null
                        && declaredStatus.isIntegralNumber()
                        && declaredStatus.intValue() != httpStatus;

                // Branch theo type hoặc extension code chỉ khi contract
                // của upstream cam kết chúng ổn định.
                return new RemoteError(httpStatus, "PROBLEM",
                        safeCode(stringField(root, "errorCode"),
                                 "PROBLEM"),
                        type, title, instance, mismatch);
            }

            JsonNode payload = root.path("error");
            if (!payload.isObject()) {
                payload = root;
            }
            String code = stringField(payload, "code");
            String message = stringField(payload, "message");
            String requestId = stringField(payload, "requestId");

            return new RemoteError(httpStatus, "VENDOR",
                    safeCode(code, "VENDOR_UNKNOWN"),
                    null, message, requestId, false);
        } catch (JsonProcessingException ex) {
            // JSON không hợp lệ hoặc quá phức tạp: giữ status thật.
            return fallback;
        }
    }

    private static String baseMediaType(String value) {
        if (value == null) {
            return "";
        }
        return value.split(";", 2)[0].trim().toLowerCase(Locale.ROOT);
    }

    private static boolean isJson(String contentType) {
        String type = baseMediaType(contentType);
        return type.equals("application/json") || type.endsWith("+json");
    }

    private static String stringField(JsonNode node, String field) {
        JsonNode child = node.get(field);
        return child != null && child.isTextual() ? child.textValue() : null;
    }

    private static String safeCode(String code, String fallback) {
        return code != null && code.matches("[A-Za-z0-9_.:-]{1,80}")
                ? code : fallback;
    }
}
```

**Những điều ví dụ làm được:**

- Phân biệt `application/problem+json` với JSON vendor, kể cả khi `Content-Type` có tham số như `charset=utf-8`.
- Đặt `httpStatus` theo **response thực tế**, chỉ ghi `statusMismatch` nếu body Problem Details khai báo một trạng thái số nguyên khác.
- Dùng mặc định `about:blank` nếu problem không có `type`.
- Đọc schema vendor dạng `error.code` hoặc `code` ở cấp gốc.
- Không đưa body thô hoặc `detail`/`message` không kiểm tra vào thông điệp log mặc định.
- Fallback `UNSTRUCTURED` khi media type không phù hợp, body không phải JSON object hoặc JSON không hợp lệ.

**Những điều cần bổ sung theo hợp đồng thực tế:**

- Ánh xạ các giá trị `type` và vendor `code` đã cam kết thành mã domain; ví dụ trên chỉ gắn `PROBLEM` chung khi không có `errorCode`.
- Parser dành riêng cho `errors[]`, `violations[]` và extension validation với giới hạn số trường.
- Giới hạn **byte/độ sâu JSON trước khi parse**, xử lý mã hóa dữ liệu, schema validation và theo dõi nội dung bị cắt.
- Kiểm tra `status` trong body nếu sai kiểu; ví dụ giữ dữ liệu tối giản thay vì ném lỗi.
- Sanitize và phân loại `problemType`, `diagnosticText`, `occurrence` khi lưu log, hiển thị hoặc xuất telemetry.
- Chính sách riêng cho `Retry-After` và từng endpoint; decoder không tự kích hoạt retry.

### 6.1. Một ngoại lệ ứng dụng không phụ thuộc thư viện HTTP

```java
public final class RemoteApiException extends RuntimeException {
    private final ApiErrorDecoder.RemoteError error;

    public RemoteApiException(ApiErrorDecoder.RemoteError error,
                              Throwable cause) {
        super(error.safeMessage(), cause);
        this.error = error;
    }

    public ApiErrorDecoder.RemoteError error() {
        return error;
    }
}
```

Ở đây exception có thể giữ metadata đã được chuẩn hóa cho xử lý nội bộ, nhưng message mặc định chỉ đưa **HTTP status và stable code đã giới hạn**. Nếu cần cung cấp thông điệp người dùng, nên tạo thông điệp an toàn từ **mã lỗi được biết trước**, không trả nguyên `detail` của upstream.

## 7. Đọc lỗi bằng JDK HttpClient

Với `java.net.http.HttpClient.send`, các mã HTTP 4xx/5xx vẫn thường trả một đối tượng `HttpResponse`. `send()` ném ngoại lệ chủ yếu khi có lỗi transport, timeout hoặc bị ngắt; ứng dụng phải **tự kiểm tra statusCode()**.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class CatalogClient {
    private final ApiErrorDecoder decoder = new ApiErrorDecoder();
    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public String getProduct(long id)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(
                        URI.create("https://catalog.example.test/v1/products/" + id))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json, application/problem+json")
                .GET()
                .build();

        HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() >= 200
                && response.statusCode() < 300) {
            // Contract thực tế cần kiểm tra Content-Type/schema riêng.
            return response.body();
        }

        String type = response.headers()
                .firstValue("Content-Type")
                .orElse("");
        ApiErrorDecoder.RemoteError error = decoder.decode(
                response.statusCode(), type, response.body());
        throw new RemoteApiException(error, null);
    }
}
```

Đây là ví dụ đọc lỗi rõ ràng, **không phải bản client production hoàn chỉnh**. Cần thêm giới hạn body trên transport, response DTO validation, kiểm tra status 204 khi không có body, auth, TLS/proxy và phân biệt redirect. Với `BodyHandlers.ofString()`, body đã được thu nhận vào bộ nhớ trước khi decoder xét độ dài — **không dùng nguyên mẫu này cho endpoint có thể trả payload lớn hoặc không tin cậy** nếu chưa có giới hạn nhận dữ liệu phù hợp.

Nếu một POST gặp `IOException` sau khi request có thể đã tới server, không được tự coi đó là `RemoteApiException(500)`: không có HTTP status chứng minh kết quả. Hãy xử lý kết quả **chưa biết** qua idempotency key, tra cứu trạng thái hoặc đối soát.

## 8. Spring RestClient: chú ý ngoại lệ mặc định cho 4xx/5xx

`RestClient.retrieve()` trong Spring thường phát sinh ngoại lệ khi response là 4xx/5xx. Nếu không xử lý, tầng nghiệp vụ có thể chỉ thấy `RestClientResponseException` mà không đọc được problem body theo contract. Có thể đọc status, header, body từ ngoại lệ và gọi bộ giải mã dùng chung.

```java
import org.springframework.http.MediaType;
import org.springframework.http.HttpHeaders;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

public final class SpringCatalogClient {
    private final ApiErrorDecoder decoder = new ApiErrorDecoder();
    private final RestClient rest = RestClient.create(
            "https://catalog.example.test");

    public String getProduct(long id) {
        try {
            return rest.get()
                    .uri("/v1/products/{id}", id)
                    .accept(MediaType.APPLICATION_JSON,
                            MediaType.parseMediaType("application/problem+json"))
                    .retrieve()
                    .body(String.class);
        } catch (RestClientResponseException ex) {
            HttpHeaders headers = ex.getResponseHeaders();
            String type = headers != null
                    && headers.getContentType() != null
                    ? headers.getContentType().toString() : "";

            ApiErrorDecoder.RemoteError error = decoder.decode(
                    ex.getStatusCode().value(),
                    type, ex.getResponseBodyAsString());
            throw new RemoteApiException(error, ex);
        }
    }
}
```

**Lưu ý khi áp dụng:**

- Ví dụ bắt **HTTP response error**, không bắt mọi lỗi Spring. Lỗi DNS, connect, TLS, timeout có thể đi qua các ngoại lệ request/transport khác; chúng cần nhánh xử lý riêng.
- `retrieve()` có cơ chế status handler tùy biến bằng `onStatus(...)`; có thể dùng nó để chuẩn hóa lỗi gần chỗ gọi, miễn là body stream được đọc/giải phóng đúng và có giới hạn kích thước.
- `exchange(...)` có thể cung cấp quyền truy cập thấp hơn tới response và thay đổi cách status handler mặc định được áp dụng. Khi đổi API, phải kiểm thử phân loại lại.
- Các phiên bản Spring hỗ trợ lớp `ProblemDetail`, nhưng điều này **không có nghĩa RestClient tự động xử lý mọi error body thành domain error mong muốn**. Vẫn phải định nghĩa contract, mapping và xử lý ngoại lệ.
- Cấu hình HTTP transport, timeout, TLS, proxy, pool và response body buffering phụ thuộc request factory của `RestClient`; hãy kiểm tra stack thực tế.

## 9. Spring WebClient: đọc lỗi trong luồng reactive

`WebClient.retrieve()` thường phát ra `WebClientResponseException` cho response 4xx/5xx. Body lỗi có thể đọc từ exception, rồi biến thành lỗi ứng dụng bằng `onErrorMap`:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;

public final class ReactiveCatalogClient {
    private final ApiErrorDecoder decoder = new ApiErrorDecoder();
    private final WebClient web = WebClient.create(
            "https://catalog.example.test");

    public Mono<String> getProduct(long id) {
        return web.get()
                .uri("/v1/products/{id}", id)
                .accept(MediaType.APPLICATION_JSON,
                        MediaType.parseMediaType("application/problem+json"))
                .retrieve()
                .bodyToMono(String.class)
                .onErrorMap(WebClientResponseException.class, ex -> {
                    HttpHeaders headers = ex.getHeaders();
                    String type = headers.getContentType() != null
                            ? headers.getContentType().toString() : "";
                    ApiErrorDecoder.RemoteError error = decoder.decode(
                            ex.getStatusCode().value(),
                            type, ex.getResponseBodyAsString());
                    return new RemoteApiException(error, ex);
                });
    }
}
```

Nếu muốn đọc trực tiếp **status và body** để quyết định response nào là lỗi, có thể dùng `exchangeToMono(...)` và tiêu thụ/giải phóng body theo nhánh tương ứng. Đừng quên `Mono` chỉ thực thi khi được subscribe. `WebClientRequestException` do lỗi kết nối/transport **khác** `WebClientResponseException` do HTTP status; cần phân loại và kiểm thử riêng.

Với WebClient, cấu hình **`maxInMemorySize`**, codec/connector và giới hạn body phù hợp rất quan trọng. Khi response lỗi quá lớn, hành vi xử lý có thể khác trường hợp JSON lỗi nhỏ; đừng giả định luôn có body đầy đủ để parse. Các operator retry chỉ nên áp dụng cho lỗi đủ điều kiện sau khi đã xét **idempotency, deadline và backoff**. Tránh gọi `block()` trong đường xử lý non-blocking.

### 9.1. Cùng một lỗi, ba cách lấy dữ liệu

| Phương án | Khi nhận HTTP `422` | Cách lấy error body | Điểm cần chú ý |
| --- | --- | --- | --- |
| JDK `HttpClient` | `send` thường trả `HttpResponse` | `response.body()` theo `BodyHandler` | Tự kiểm tra `statusCode()` và giới hạn body |
| Spring `RestClient.retrieve()` | Thường ném `RestClientResponseException` | `getResponseBodyAsString()`, headers, status | Đừng bắt ngoại lệ rồi chỉ trả `null`; vẫn cần map lỗi và transport failures |
| Spring `WebClient.retrieve()` | Thường tạo error signal `WebClientResponseException` | Body trong exception hoặc `exchangeToMono` | Cần propagation, cancellation, bộ nhớ codec và chính sách retry |

Ba lựa chọn đều phải xử lý **HTTP status thực tế**, **media type**, **body có thể thiếu/sai**, **retry policy**, và trường hợp **không có response**. Khác biệt API không thay đổi hợp đồng HTTP của đối tác.

## 10. Retry-After, idempotency và lỗi chưa biết kết quả

Một body Problem Details có thể mô tả lỗi giới hạn tần suất:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 10

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Quá giới hạn yêu cầu",
  "status": 429,
  "detail": "Thử lại sau một khoảng thời gian"
}
```

`Retry-After` có thể là **số giây không âm** hoặc **HTTP-date**. Khi hiện diện và hợp lệ, client có thể dùng nó làm thông tin cho lịch thử lại, kết hợp với deadline, giới hạn attempt và chính sách của API. Không nên dùng `Thread.sleep(10000)` tùy tiện ở event loop hoặc giữ thread đồng bộ quá lâu.

| Tình huống | Nhận diện từ status/body/header | Hướng xử lý |
| --- | --- | --- |
| `429` khi GET | `Retry-After` và rate-limit code nếu có | Giảm tốc, backoff/jitter có giới hạn |
| `503` với Problem Details | `type` của lỗi quá tải, status thực tế 503 | Xét retry nếu thao tác an toàn và còn deadline |
| `401` với body `TOKEN_EXPIRED` | Status, `WWW-Authenticate`, mã vendor | Có thể refresh token **có kiểm soát** nếu được phép |
| `403` với `INSUFFICIENT_SCOPE` | Quyền không đủ | Sửa quyền/cấu hình; retry y nguyên thường vô ích |
| `409` với `ORDER_ALREADY_PAID` | Mã nghiệp vụ vendor | Xử lý như conflict miền, không retry mù |
| POST tạo giao dịch bị timeout | **Không có response chắc chắn** | Xử lý outcome unknown, idempotency hoặc đối soát |
| POST nhận `202` | Request đã được tiếp nhận | Theo dõi operation theo contract; không retry POST chỉ vì chưa hoàn tất |

**Idempotency key không phải header tiêu chuẩn do mọi API tự hiểu.** Nó chỉ có tác dụng nếu server cam kết cách nhận diện, lưu và lặp lại kết quả cho cùng khóa theo tài liệu API. Cũng không lấy một correlation ID từ Problem Details `instance` để thay cho idempotency key.

## 11. Bảo mật khi đọc error response

Lỗi từ upstream là **đầu vào không đáng tin cậy** dù kết nối HTTPS thành công. Một gateway, reverse proxy hoặc dịch vụ bị lỗi có thể trả thông điệp chứa đường dẫn nội bộ, stack trace, truy vấn database, dữ liệu người dùng hay thông tin hệ thống. Client không nên hiển thị nguyên văn mọi trường lỗi.

### 11.1. Không lộ thông tin qua detail, instance và log

Các rủi ro:

- `detail` có thể chứa email, thông tin thanh toán hoặc dữ liệu do người dùng khác tạo.
- `instance` có thể chứa query string hoặc URL với token nếu upstream thiết kế sai.
- Vendor `message` có thể chứa stack trace, SQL, hostname hoặc ID nội bộ.
- `requestId` không nhất thiết sạch; nếu do bên ngoài ảnh hưởng, cần giới hạn ký tự/độ dài trước khi ghi log.
- Header như `Authorization`, `Cookie` và `Proxy-Authorization` **không được log nguyên giá trị** khi chẩn đoán.

Quy tắc an toàn: **map lỗi từ một tập mã được biết trước** sang thông điệp hiển thị cho người dùng. Với lỗi không biết, hiển thị thông điệp trung tính và ID hỗ trợ đã kiểm tra. Lưu thông tin điều tra trong hệ thống logging đã có redaction/kiểm soát truy cập, và chỉ giữ mức chi tiết thực sự cần.

### 11.2. Không tin URL từ response body để truy cập tiếp

`type` và `instance` của Problem Details có thể là URI references. Chúng **không phải lời mời** để HTTP client tự gọi tiếp.

Ví dụ một phản hồi:

```json
{
  "type": "https://unknown.example.test/problem",
  "instance": "http://127.0.0.1:8080/internal/status"
}
```

Tự động GET `instance` có thể tạo rủi ro **SSRF** hoặc làm lộ credential. Nếu cần hỗ trợ một URI status/documentation do vendor trả, hãy kiểm tra **scheme, host, port và allowlist** và không tự forward token sang domain khác. Phần lớn trường hợp, chỉ cần giữ chuỗi cho mục đích phân loại/đối soát.

### 11.3. Body JSON không thể thay cơ chế phân quyền

Không dùng `error.code`, `type` hoặc `instance` để quyết định người gọi có quyền truy cập dữ liệu nào. Danh tính và quyền phải được xác minh theo cơ chế auth, token scope/claims đã kiểm tra và chính sách dịch vụ. HTTP client chỉ **tiếp nhận mô tả lỗi**, không biến phản hồi không tin cậy thành nguồn cấp quyền.

## 12. Quan sát và chẩn đoán trong kiến trúc nhiều hop

Ví dụ đường đi:

```mermaid
sequenceDiagram
    participant C as Caller / HTTP client
    participant G as Gateway
    participant U as Upstream API
    C->>G: GET /v1/orders/42 + trace context
    G->>U: Chuyển tiếp
    alt Lỗi nghiệp vụ tại upstream
        U-->>G: 422 application/problem+json
        G-->>C: 422 + problem body
    else Gateway không nhận được phản hồi từ upstream
        G-->>C: 502/504 + JSON riêng hoặc HTML
    end
```

Client có thể nhận **cùng một loại lỗi HTTP nhưng khác schema** tùy tầng phát sinh. Khi chẩn đoán, nên ghi:

| Thuộc tính | Ví dụ | Cách sử dụng |
| --- | --- | --- |
| Downstream name | `billing-api` | Gom metrics theo nhà cung cấp |
| Method + route template | `POST /v1/invoices` | Tránh path chứa ID cá nhân hoặc high cardinality |
| HTTP status thực tế | `422`, `429`, `503` | Số liệu HTTP lỗi |
| Normalized error code | `INVALID_AMOUNT`, `RATE_LIMITED` | Theo dõi loại lỗi nghiệp vụ **ổn định** |
| Response format | `PROBLEM`, `VENDOR`, `UNSTRUCTURED` | Phát hiện gateway đổi schema |
| Problem type | URI được allowlist/chuẩn hóa | Chỉ dùng làm metrics label nếu tập giá trị được kiểm soát |
| Correlation/trace ID | `traceId`, `requestId` đã kiểm tra | Tìm log/span, không gắn mỗi ID thành metric label |
| Retry count và latency | `attempt=2`, `p95 latency` | Phát hiện retry amplification và nghẽn |
| Status mismatch | HTTP `503` nhưng body `status=429` | Cảnh báo lỗi hợp đồng hoặc biến đổi ở proxy |
| Decode fallback reason | missing body, invalid JSON, content type mismatch | Theo dõi chất lượng phản hồi của vendor |

**Không giả định status code chỉ ra chắc chắn nơi phát sinh.** `503` có thể do upstream quá tải hoặc gateway không còn backend khỏe; `502` thường liên quan gateway/proxy nhưng vẫn cần xem trace và access log. `Problem Details` cung cấp mô tả hữu ích chứ không thay thế distributed tracing.

## 13. Kiểm thử: chứng minh decoder và client xử lý được lỗi không hoàn hảo

Một bộ test tốt bao gồm unit test cho parser, integration test có HTTP server cục bộ, và fault injection cho lỗi mạng không có response. Mục tiêu là kiểm tra **đầu ra đã chuẩn hóa** và **hành động của caller**, không chỉ kiểm tra số dòng mã.

### 13.1. Ma trận test cần có

| Tình huống | Response đầu vào | Kỳ vọng |
| --- | --- | --- |
| Problem Details hợp lệ | `422`, `application/problem+json`, đủ năm field | Đọc type, title, status thực tế, instance, extension theo contract |
| Problem Details tối thiểu | `404`, body `{}` với đúng media type | Giữ status 404; type mặc định `about:blank` |
| Thiếu `status` trong body | `400` + JSON problem không có status | Không lỗi parse; giữ HTTP 400 |
| Status mâu thuẫn | HTTP `503` + body `status:429` | Gắn mismatch, **không đổi** status thành 429 |
| Sai kiểu field | `status:"422"` hoặc `detail:{"x":1}` | Bỏ qua hoặc báo lỗi schema theo policy; không crash |
| Extension validation | `invalid-params` nhiều phần tử | Dùng parser riêng nếu endpoint đã cam kết; giới hạn số trường |
| Vendor wrapper | `{"error":{"code":"...","message":"..."}}` | Đọc code và message đúng vị trí |
| Vendor top level | `{"code":"...","message":"..."}` | Đọc được mà không đòi wrapper |
| Vendor array | `{"errors":[...]}` | Theo schema vendor; không tùy tiện lấy lỗi đầu làm toàn bộ |
| Không có Content-Type | HTTP `500` + body bất kỳ | Có fallback theo policy |
| Proxy HTML | HTTP `502` + `text/html` | Không cố JSON parse hoặc log toàn bộ HTML |
| JSON sai cú pháp | HTTP `429` + body cắt giữa chừng | Không crash; giữ status và headers |
| Error body quá lớn | HTTP `500` + nhiều MB | Transport giới hạn bytes/buffer; không đọc vô hạn |
| Response 204 không body | `204 No Content` | Không chạy decoder lỗi hoặc JSON parser vô nghĩa |
| Lỗi 200 dạng envelope | `{"success":false,"error":...}` | Chỉ phân loại lỗi nếu **contract** quy định |
| `Retry-After` hợp lệ | `429` với `Retry-After: 10` | Backoff có giới hạn, không retry vô tận |
| `Retry-After` hỏng | `429` với `Retry-After: soon` | Không crash; fallback vào policy |
| 401 với challenge | `401` + `WWW-Authenticate` | Không nhầm với lỗi proxy 407; refresh có giới hạn |
| Timeout sau POST | Server nhận và thực thi nhưng mất response | Outcome unknown; không kết luận 500 hoặc retry mù |
| Lỗi TLS/proxy | Không có HTTP response hoàn chỉnh | Phân loại transport failure, không giả lập body problem |
| Header và body chứa bí mật | Credential/PII test | Không xuất hiện nguyên văn trong logs, traces hoặc error message |

### 13.2. Unit test cho decoder

Ví dụ JUnit Jupiter (cần Jackson như class `ApiErrorDecoder` ở trên):

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class ApiErrorDecoderTest {
    private final ApiErrorDecoder decoder = new ApiErrorDecoder();

    @Test
    void readsProblemAndPreservesActualHttpStatus() {
        String body = "{"
                + "\"type\":\"https://api.example.test/problems/rate-limit\","
                + "\"title\":\"Rate limited\","
                + "\"status\":429,"
                + "\"instance\":\"/requests/req-123\""
                + "}";

        ApiErrorDecoder.RemoteError error = decoder.decode(
                503, "application/problem+json; charset=utf-8", body);

        assertEquals(503, error.httpStatus);
        assertEquals("PROBLEM", error.format);
        assertEquals(
                "https://api.example.test/problems/rate-limit",
                error.problemType);
        assertTrue(error.statusMismatch);
    }

    @Test
    void missingTypeDefaultsToAboutBlank() {
        var error = decoder.decode(
                404, "application/problem+json", "{}");

        assertEquals(404, error.httpStatus);
        assertEquals("about:blank", error.problemType);
    }

    @Test
    void parsesVendorCodeWithoutUsingMessageForLogic() {
        var error = decoder.decode(422, "application/json",
                "{\"error\":{\"code\":\"INVALID_AMOUNT\","
                + "\"message\":\"amount must be positive\"}}");

        assertEquals("VENDOR", error.format);
        assertEquals("INVALID_AMOUNT", error.stableCode);
        assertEquals("Upstream HTTP 422 (INVALID_AMOUNT)",
                error.safeMessage());
    }

    @Test
    void fallsBackForHtmlAndMalformedJson() {
        var html = decoder.decode(
                502, "text/html", "<html>gateway error</html>");
        var broken = decoder.decode(
                500, "application/problem+json", "{broken");

        assertEquals("UNSTRUCTURED", html.format);
        assertEquals(502, html.httpStatus);
        assertEquals("UNSTRUCTURED", broken.format);
        assertEquals(500, broken.httpStatus);
    }
}
```

Các test này kiểm tra **thuật toán decoder**. Chúng chưa chứng minh request/response thật đi qua transport, hạn chế body size hay behavior của Spring error handler.

### 13.3. Integration test có HTTP server cục bộ

Ý tưởng kiểm thử:

```text
Mock HTTP server: GET /v1/orders/42
  -> 422
     Content-Type: application/problem+json
     body: {"type":".../invalid-order","status":422,...}

Client JDK:
  -> nhận HttpResponse với status 422
  -> ApiErrorDecoder.decode(...)
  -> RemoteApiException với httpStatus=422

Client RestClient:
  -> nhận RestClientResponseException từ retrieve()
  -> extract status/headers/body
  -> cùng RemoteApiException/httpStatus=422

Client WebClient:
  -> nhận WebClientResponseException trong error signal
  -> mapping async vào cùng RemoteApiException/httpStatus=422
```

Cho server lần lượt trả các biến thể:

1. `application/problem+json` hợp lệ.
2. `application/problem+json; charset=utf-8`.
3. `application/json` với schema vendor.
4. `text/html` từ gateway.
5. `503` không body.
6. Body lỗi chậm, reset trước khi gửi hết, và body vượt giới hạn.

Đo **status được giữ nguyên**, số byte đã tải, kiểu lỗi trả lên caller và việc redaction. Với WebClient, kiểm tra cả cancellation và việc subscription không làm gửi request lặp ngoài ý muốn.

## 14. Bài thực hành tổng hợp

Một service `InvoiceSync` cần gọi ba nhà cung cấp:

- **Vendor A** trả `422 application/problem+json` với `type` `https://a.example.test/problems/invalid-invoice` và extension `invalid-params`.
- **Vendor B** trả `429 application/json` với `{"error":{"code":"TOO_MANY_REQUESTS","message":"Try later"}}` và `Retry-After: 5`.
- **Vendor C** đôi khi trả `502 text/html` do gateway, rồi một request POST khác bị reset kết nối sau khi upstream đã nhận body.

**Nhiệm vụ:**

1. Thiết kế một `RemoteError` chung: field nào lấy từ status/header, field nào từ body? Field nào **không được dùng làm khóa quyết định**?
2. Chỉ ra cách nhận diện loại lỗi của A nếu `title` được dịch sang tiếng Việt hoặc tiếng Anh.
3. Với B, mô tả điều kiện retry, giới hạn attempt, backoff, deadline và khi nào `Retry-After` là hữu ích.
4. Với C, giải thích vì sao không được biến response HTML `502` thành Problem Details, và vì sao reset sau POST có thể là **outcome unknown**.
5. Viết ít nhất bốn test: Problem Details đầy đủ, schema vendor, gateway HTML, timeout sau side effect.

**Hướng giải:** A dùng `type` đã công bố làm mã loại lỗi, còn `invalid-params` chỉ đọc theo schema A. B giữ HTTP status 429, lấy vendor code và `Retry-After`, áp retry có điều kiện theo method và deadline. C fallback `UNSTRUCTURED` cho HTML 502, còn reset sau POST cần idempotency/đối soát. Không dùng `detail` hoặc `message` làm cơ sở phân nhánh vì đây là chuỗi văn bản dành cho người đọc.

## 15. Checklist trước khi đưa bộ xử lý lỗi HTTP vào production

- [ ] Phân biệt **HTTP response có status** với **lỗi transport không có response**.
- [ ] Giữ **HTTP status thực tế** làm nguồn chính; ghi nhận `status` khác trong Problem Details nếu có.
- [ ] Chọn parser theo `Content-Type`, bỏ qua tham số media type khi so sánh tên loại.
- [ ] Hiểu năm trường chuẩn `type`, `title`, `status`, `detail`, `instance`; `type` mặc định `about:blank` nếu thiếu.
- [ ] Chỉ đọc extension và JSON vendor theo **hợp đồng** đã xác minh; không mặc định mọi API có cùng `error.code`.
- [ ] Có fallback cho body rỗng, HTML, JSON sai, response bị cắt hoặc field sai kiểu.
- [ ] Giới hạn số byte body, bộ nhớ/độ sâu JSON và độ dài metadata trước khi parse/log.
- [ ] Không log token/PII/stack trace upstream; không hiển thị thẳng `detail`, vendor `message` cho người dùng.
- [ ] Không tự truy cập `type`/`instance` hoặc `Location` chưa kiểm tra allowlist và phạm vi credential.
- [ ] Kết hợp `Retry-After` với method, idempotency, backoff và deadline; không retry mọi 4xx/5xx.
- [ ] Với POST có side effect bị timeout/reset, có **outcome unknown** và cơ chế idempotency/tra cứu/đối soát.
- [ ] Chuẩn hóa lỗi vào kiểu ứng dụng, tách HTTP/transport/business failure.
- [ ] Kiểm thử bằng HTTP server thật cho JDK, Spring RestClient và WebClient, kèm lỗi mạng và gateway.
- [ ] Observability lưu status, format, stable code, downstream, latency, retry count và correlation ID đã kiểm tra, không tạo metric labels vô hạn.

**Ghi nhớ:** Problem Details chuẩn hóa *cách mô tả vấn đề*, còn lỗi JSON riêng do hợp đồng của từng nhà cung cấp quyết định. Dù body giàu thông tin đến đâu, client vẫn phải giữ **status HTTP thực tế**, kiểm tra media type, giới hạn dữ liệu nhận, xử lý fallback và không nhầm lỗi có response với lỗi mạng chưa biết kết quả. Bộ giải mã lỗi tốt giúp tầng nghiệp vụ quyết định **sửa yêu cầu, báo xung đột, chờ, thử lại an toàn hay đối soát**, thay vì phụ thuộc vào một thông điệp lỗi tùy ý từ upstream.
