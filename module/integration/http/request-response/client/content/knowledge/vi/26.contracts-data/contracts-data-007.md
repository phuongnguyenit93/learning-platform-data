# Ánh xạ mã lỗi nhà cung cấp sang lỗi của ứng dụng

Một dịch vụ đặt hàng tích hợp ba nhà cung cấp: API kho hàng dùng HTTP 409 với mã JSON STOCK_RESERVED, API thanh toán dùng HTTP 422 với code PAYMENT_DECLINED, còn API vận chuyển trả HTTP 200 nhưng body có success=false và errorCode=ADDRESS_INVALID. Ứng dụng phía trên không nên buộc mọi module nghiệp vụ hiểu ba schema riêng. Nhưng nếu gom tất cả thành một lỗi chung UPSTREAM_FAILED, ứng dụng sẽ mất khả năng phân biệt dữ liệu đầu vào sai, thiếu quyền, xung đột trạng thái, hết quota, lỗi tạm thời và lỗi hợp đồng.

**Error mapping** là việc chuyển tín hiệu lỗi từ một upstream/provider sang mô hình lỗi ổn định mà ứng dụng sở hữu. Việc chuyển đổi cần giữ lại đủ thông tin để xử lý nghiệp vụ, retry, quan sát và hỗ trợ vận hành, đồng thời tránh để mã lỗi proprietary của nhà cung cấp lan khắp codebase.

Bài học thuộc chương **Hợp đồng và dữ liệu** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module hướng tới thiết kế HTTP client đáng tin cậy cho tích hợp dịch vụ, từ URI, headers, methods và responses đến authentication, timeout, retry, connection management, observability và kiểm thử tình huống mạng bất thường. Trọng tâm bài này là **Ánh xạ mã lỗi nhà cung cấp sang lỗi của ứng dụng**.

Sau bài học, bạn có thể:

1. Phân biệt **HTTP status**, vendor error code, transport failure và lỗi nghiệp vụ của ứng dụng.
2. Xây dựng **error taxonomy** ổn định, có category, retryability và thông tin chẩn đoán.
3. Ánh xạ nhiều schema lỗi JSON/XML/Problem Details về một mô hình nội bộ.
4. Xác định thứ tự ưu tiên giữa HTTP status, provider code và business contract.
5. Xử lý API trả lỗi trong HTTP 2xx theo contract, không suy đoán từ tên field.
6. Phân biệt lỗi retry được, lỗi không retry được, lỗi cần refresh credential và lỗi cần can thiệp vận hành.
7. Cài đặt mapping ở adapter dùng JDK HttpClient, Spring RestClient và WebClient.
8. Giữ nguyên cause/status/vendor metadata nhưng không rò secrets hoặc PII.
9. Kiểm thử mapping, unknown codes, schema evolution và các lỗi mạng bằng HTTP test servers.

> **Phạm vi tham chiếu:** Java 17+, Spring Framework 6.x, Jackson 2.x và HTTP semantics theo RFC 9110. RFC 9457 Problem Details là một định dạng lỗi chuẩn hóa có thể được API sử dụng; nó không bắt buộc mọi provider phải trả cùng schema. Các mã lỗi như STOCK_RESERVED và PAYMENT_DECLINED trong bài là dữ liệu giả minh họa, không phải mã của nhà cung cấp cụ thể.

## 1. Vì sao cần một mô hình lỗi thuộc quyền sở hữu của ứng dụng?

Giả sử ba adapters cùng phục vụ use case checkout:

~~~text
Inventory provider:
  HTTP 409
  {"code":"STOCK_RESERVED","message":"Item is reserved"}

Payment provider:
  HTTP 422
  {"errorCode":"PAYMENT_DECLINED","reason":"issuer_rejected"}

Shipping provider:
  HTTP 200
  {"success":false,"error":{"id":"ADDRESS_INVALID"}}
~~~

Nếu code nghiệp vụ trực tiếp so sánh các chuỗi vendor:

~~~java
if ("STOCK_RESERVED".equals(code)) {
    // ...
} else if ("PAYMENT_DECLINED".equals(errorCode)) {
    // ...
}
~~~

thì các module domain dần phụ thuộc vào schema và cách đặt tên của từng đối tác. Khi provider đổi code, thêm version hoặc thay format, thay đổi lan ra mọi nơi. Nếu adapter ánh xạ sai, một lỗi thanh toán bị biến thành lỗi dữ liệu hoặc ngược lại.

Thay vào đó, application layer có thể làm việc với các lỗi ổn định:

~~~text
INVENTORY_CONFLICT
PAYMENT_REJECTED
INVALID_ADDRESS
UPSTREAM_RATE_LIMITED
UPSTREAM_UNAVAILABLE
UPSTREAM_PROTOCOL_ERROR
~~~

Adapter chịu trách nhiệm hiểu provider; application chịu trách nhiệm định nghĩa lỗi có ý nghĩa trong hệ thống của mình.

### 1.1. Mục tiêu không phải xóa hết thông tin gốc

Một mapping tốt cần hai lớp thông tin:

- **Stable application classification:** category, code, retry policy, safe message, HTTP semantics.
- **Diagnostic context:** upstream name, original status, vendor code, request/correlation ID, sanitized details và exception cause.

Không nên ném mất mã gốc vì nó hữu ích khi đối chiếu tài liệu provider hoặc mở support case. Nhưng không nên buộc domain service phải biết mã đó.

### 1.2. Mapping không phải dịch message text

Không dùng nội dung message làm khóa chính:

~~~text
"Payment declined"
"Your card was rejected"
"Issuer has declined the transaction"
~~~

Message có thể đổi ngôn ngữ, wording, punctuation hoặc bị bỏ hẳn. Ưu tiên **machine-readable vendor code**, HTTP status và schema version. Message chỉ dùng hỗ trợ chẩn đoán sau khi đã sanitize, không dùng để quyết định retry hay business flow.

### 1.3. Đừng làm mất ranh giới trách nhiệm

| Tầng | Câu hỏi cần trả lời | Trách nhiệm |
| --- | --- | --- |
| **Transport** | Có thiết lập được request/đọc response không? | DNS, TLS, connect, timeout, cancellation, connection reset. |
| **HTTP protocol** | Server trả status/header gì? | 2xx/4xx/5xx, Retry-After, content type, response framing. |
| **Provider contract** | Payload lỗi có nghĩa gì theo API này? | Vendor code, error schema/version, provider-specific semantics. |
| **Application/domain** | Use case phải xử lý thế nào? | Inventory conflict, payment rejected, invalid address. |
| **Presentation/API boundary** | Trả lỗi nào cho caller? | HTTP response hoặc message/event contract của ứng dụng. |

Một DNS timeout không phải vendor code. Một HTTP 422 không tự nói rằng mọi lỗi 422 đều là validation của ứng dụng. Một domain exception cũng không nhất thiết được chuyển thẳng thành HTTP 422 ở public API.

## 2. Bốn loại lỗi cần phân biệt

### 2.1. Transport failures: chưa có HTTP response đáng tin

Ví dụ:

- DNS resolution failure.
- TCP connection refused/reset.
- TLS certificate/handshake failure.
- Connection pool acquisition timeout.
- Request timeout hoặc response body read timeout.
- Caller cancellation.

Những trường hợp này thường **không có HTTP status từ upstream**. Không đặt status mặc định 500 vào metadata rồi ghi như thể provider đã trả 500. Cần một failure kind riêng, ví dụ TRANSPORT_TIMEOUT hoặc TLS_FAILURE.

### 2.2. HTTP response errors

Client nhận được response như:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 10
Content-Type: application/problem+json
~~~

HTTP status là tín hiệu protocol. Nó giúp phân loại nhưng không chứa toàn bộ business meaning. HTTP 503 thường biểu thị service tạm thời không thể xử lý request; provider-specific code có thể chi tiết hơn, nhưng phải tôn trọng semantics và retry contract.

### 2.3. Provider-level error codes

Một response có thể trả:

~~~json
{
  "code": "STOCK_RESERVED",
  "message": "The item is reserved",
  "requestId": "req-example-123"
}
~~~

Code có thể giải thích vì sao provider từ chối. Cùng một HTTP status 409 ở provider A và provider B có thể mang những code và hành động khác nhau.

### 2.4. Application/domain errors

Domain có thể biểu diễn:

~~~text
InventoryUnavailable
PaymentRejected
CustomerNotEligible
OrderStateConflict
~~~

Đây là ý nghĩa trong hệ thống của mình. Không phải mọi domain error đều bắt nguồn từ HTTP; một số được tạo từ business validation nội bộ. Không nên ép mọi domain exception thành lỗi upstream.

### 2.5. Bảng phân biệt nhanh

| Tín hiệu | Có HTTP response? | Ví dụ | Phân loại ban đầu |
| --- | --- | --- | --- |
| DNS/TLS/connect failure | Không | Unknown host, certificate invalid | Transport failure |
| Timeout | Có thể không, hoặc response body chưa hoàn tất | Read timeout | Timeout |
| HTTP 401 | Có | Unauthorized | Authentication/credential |
| HTTP 409 + code | Có | STOCK_RESERVED | Conflict theo provider contract |
| HTTP 422 + code | Có | PAYMENT_DECLINED | Business rejection theo contract |
| HTTP 503 | Có | Service unavailable | Upstream availability |
| HTTP 200 + error envelope | Có | success=false | Chỉ là lỗi nếu contract định nghĩa |
| JSON sai schema | Có | Thiếu field bắt buộc | Provider protocol/contract error |

## 3. HTTP status là lớp tín hiệu đầu tiên

Theo HTTP Semantics, status code thuộc các nhóm:

| Nhóm | Khoảng | Diễn giải tổng quát | Mapping cần thận trọng |
| --- | --- | --- | --- |
| **1xx** | 100–199 | Informational | Thường không phải final application result. |
| **2xx** | 200–299 | Request thành công ở tầng HTTP | Body vẫn có thể chứa business error nếu contract nói vậy. |
| **3xx** | 300–399 | Redirection/other control semantics | Không mặc định là retry hoặc business failure. |
| **4xx** | 400–499 | Request/client-side condition theo semantics | Có thể là invalid input, auth, conflict, rate limit; không phải mọi 4xx đều do caller cuối. |
| **5xx** | 500–599 | Server-side failure theo semantics | Có thể tạm thời hoặc permanent; không retry mù quáng. |

### 3.1. Một số status hay gặp trong integrations

| Status | Nghĩa HTTP tổng quát | Hành động thường cân nhắc |
| --- | --- | --- |
| **400 Bad Request** | Request không hợp lệ/cú pháp sai. | Kiểm tra contract, encoding, required parameters. |
| **401 Unauthorized** | Thiếu/không hợp lệ authentication credentials theo challenge. | Refresh/acquire token đúng flow nếu có thể; không retry cùng credential vô hạn. |
| **403 Forbidden** | Server hiểu request nhưng từ chối quyền. | Kiểm tra scope/role/tenant; thường không retry cùng quyền. |
| **404 Not Found** | Resource không được tìm thấy hoặc không được tiết lộ. | Map resource absence theo contract; có thể upstream hide authorization. |
| **409 Conflict** | Xung đột với trạng thái hiện tại của resource. | Có thể business conflict hoặc version conflict; không mặc định retry. |
| **410 Gone** | Resource không còn và tình trạng có thể được xem là vĩnh viễn. | Cursor/resource expired theo contract; thường cần restart/reconcile. |
| **412 Precondition Failed** | Điều kiện request như If-Match không thỏa. | Re-read/version conflict, không retry cùng precondition. |
| **422 Unprocessable Content** | Content được hiểu nhưng chỉ dẫn không thể xử lý theo semantics. | Validation/business rejection theo provider contract. |
| **423 Locked** | Resource bị khóa theo extension semantics. | Xem provider contract, có thể retry sau điều kiện. |
| **425 Too Early** | Server không muốn xử lý request quá sớm theo semantics. | Xem retry safety và request replayability. |
| **428 Precondition Required** | Server yêu cầu precondition. | Thêm điều kiện như If-Match theo contract. |
| **429 Too Many Requests** | Rate limiting. | Tôn trọng Retry-After/quota và retry budget. |
| **500 Internal Server Error** | Lỗi server chung. | Có thể transient, nhưng cần retry policy có giới hạn. |
| **502 Bad Gateway** | Gateway nhận phản hồi không hợp lệ từ upstream. | Có thể transient; kiểm tra gateway/route. |
| **503 Service Unavailable** | Service tạm thời không thể xử lý. | Retry bounded, Retry-After nếu có. |
| **504 Gateway Timeout** | Gateway không nhận response kịp. | Không biết upstream đã thực hiện side effect hay chưa. |

**Status code không phải retry policy.** HTTP method, idempotency, request body replayability, provider contract, Retry-After, deadline và retry budget cùng quyết định có được thử lại không.

### 3.2. Không suy mọi 4xx là lỗi caller của ứng dụng

Một service backend có thể gửi request đúng nhưng bị upstream trả 401 do client credentials hết hạn; caller cuối không làm gì sai. Nếu public API trả 400 cho end user trong trường hợp này, hệ thống che giấu lỗi cấu hình/tích hợp. Cần phân biệt **caller input error** với **upstream authentication failure**.

### 3.3. Không suy mọi 5xx là retry được

HTTP 501 Not Implemented hoặc một provider code chỉ ra feature không được hỗ trợ thường không tự biến mất khi retry. HTTP 500 có thể phát sinh từ bug deterministic. Retry chỉ phù hợp khi lỗi được phân loại transient và operation replay-safe.

## 4. Schema lỗi: vendor JSON, Problem Details và error envelope

### 4.1. Các provider có thể dùng cấu trúc khác nhau

~~~json
{
  "code": "INVALID_ACCOUNT",
  "message": "Account is invalid"
}
~~~

~~~json
{
  "error": {
    "type": "payment_declined",
    "reason": "issuer_rejected",
    "message": "The issuer rejected this payment"
  }
}
~~~

~~~json
{
  "errors": [
    {"field": "postalCode", "code": "INVALID_FORMAT"}
  ],
  "trace": "trace-example"
}
~~~

~~~json
{
  "success": false,
  "errorCode": "ADDRESS_INVALID",
  "errorMessage": "Address cannot be verified"
}
~~~

Không thể có một DTO vendor duy nhất dùng an toàn cho mọi upstream nếu schema khác nhau. Tạo **adapter/decoder riêng theo provider và API version**, sau đó chuẩn hóa về internal error model.

### 4.2. RFC 9457 Problem Details

Một response có thể dùng:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-address",
  "title": "Invalid address",
  "status": 422,
  "detail": "Postal code is not accepted",
  "instance": "/requests/abc",
  "code": "ADDRESS_INVALID"
}
~~~

**RFC 9457** chuẩn hóa các members như type, title, status, detail và instance cho Problem Details. Provider có thể mở rộng bằng extension members như code hoặc errors. Client nên đọc các fields chuẩn và extension đã được contract công bố, nhưng không giả định mọi body JSON đều là Problem Details.

Giá trị **status** bên trong body là advisory representation theo RFC 9457; HTTP status line thực tế vẫn là response protocol status. Nếu body status không khớp HTTP status, ghi nhận **protocol inconsistency** và áp precedence đã định nghĩa, không âm thầm thay status line bằng body field.

### 4.3. Content-Type và encoding là một phần của contract

Có thể nhận:

- application/problem+json
- application/json
- application/vnd.partner.error+json
- application/xml hoặc text/xml
- text/plain hoặc HTML từ gateway/proxy

Không gọi Jackson parse mọi body như JSON. Nếu content type không hỗ trợ, giữ status và một đoạn diagnostic body đã giới hạn/redact, phân loại **UNSUPPORTED_ERROR_MEDIA_TYPE** hoặc **UPSTREAM_PROTOCOL_ERROR**. Không trả raw HTML proxy page cho caller như message nghiệp vụ.

### 4.4. Error body có thể không có hoặc không đọc được

HTTP 503 có thể không có body; một proxy có thể đóng connection khi đang đọc; payload có thể là JSON lỗi cú pháp. Mapping cần có fallback dựa trên HTTP status và transport outcome. **Không để lỗi parser che mất status gốc**: lưu parse failure như diagnostic cause, giữ original HTTP status.

### 4.5. Error payload cũng không đáng tin

Error body do provider/gateway trả vẫn là input bên ngoài. Giới hạn bytes, nesting, string lengths, số errors, không thực thi HTML/markup, không đưa message vào SQL/log format không an toàn. Một field message có thể chứa dữ liệu cá nhân, token, stack trace hoặc CR/LF log injection.

## 5. Xây dựng error taxonomy thuộc quyền sở hữu của ứng dụng

Taxonomy nên ổn định qua nhiều vendors nhưng vẫn đủ chi tiết cho use cases. Không tạo một enum cho từng vendor code trong domain package; cũng không gom mọi thứ vào UNKNOWN.

### 5.1. Phân nhóm lỗi ở mức application

| Category | Ý nghĩa | Ví dụ application code |
| --- | --- | --- |
| **VALIDATION** | Input/business data không thỏa điều kiện. | INVALID_ADDRESS, INVALID_ORDER |
| **AUTHENTICATION** | Credential thiếu, hết hạn hoặc không hợp lệ. | UPSTREAM_CREDENTIAL_INVALID |
| **AUTHORIZATION** | Principal có credential nhưng không đủ quyền. | UPSTREAM_ACCESS_DENIED |
| **NOT_FOUND** | Resource được yêu cầu không tồn tại theo contract. | CUSTOMER_NOT_FOUND |
| **CONFLICT** | Trạng thái resource xung đột. | INVENTORY_CONFLICT, VERSION_CONFLICT |
| **BUSINESS_REJECTED** | Provider từ chối nghiệp vụ. | PAYMENT_REJECTED |
| **RATE_LIMITED** | Quota/rate policy chặn request. | UPSTREAM_RATE_LIMITED |
| **UPSTREAM_UNAVAILABLE** | Provider/gateway không sẵn sàng. | UPSTREAM_UNAVAILABLE |
| **TIMEOUT** | Hết thời gian ở network hoặc upstream. | UPSTREAM_TIMEOUT |
| **TRANSPORT_FAILURE** | DNS/connect/TLS/reset không có response hợp lệ. | UPSTREAM_CONNECT_FAILED |
| **PROTOCOL_ERROR** | Status/body/header/schema không tuân contract. | UPSTREAM_PROTOCOL_ERROR |
| **CONFIGURATION_ERROR** | URL, credentials, certificate hoặc client config sai. | INTEGRATION_CONFIGURATION_ERROR |
| **UNKNOWN_UPSTREAM** | Provider báo lỗi chưa được biết. | UPSTREAM_UNKNOWN_ERROR |
| **CANCELLED** | Caller/job chủ động hủy. | REQUEST_CANCELLED |

Taxonomy là **mô hình tham khảo**, không bắt buộc dùng toàn bộ category. Chọn nhóm phù hợp với domain, nhưng đừng đánh đồng:

- **VALIDATION** do caller gửi dữ liệu sai với **PROTOCOL_ERROR** do adapter serialize sai.
- **AUTHENTICATION** của service-to-service với authentication của end user.
- **NOT_FOUND** từ resource API với DNS hostname không tồn tại.
- **TIMEOUT** với HTTP 504; chúng có thể tương tự về hành động nhưng có nguồn gốc khác.
- **BUSINESS_REJECTED** với lỗi transient của provider.

### 5.2. Error code ổn định không nên chứa tên vendor

Tốt:

~~~text
PAYMENT_REJECTED
INVENTORY_CONFLICT
UPSTREAM_RATE_LIMITED
UPSTREAM_PROTOCOL_ERROR
~~~

Kém bền vững nếu lan ra domain:

~~~text
STRIPE_CARD_DECLINED
ACME_STOCK_RESERVED
PARTNER_V3_ERR_00017
~~~

Vendor code vẫn được giữ trong **diagnostic metadata**, còn application code mô tả điều mà hệ thống mình cần xử lý. Nếu domain thực sự phụ thuộc một khả năng đặc thù của provider, biểu diễn khả năng đó bằng domain concept có ý nghĩa thay vì rò chuỗi proprietary.

### 5.3. Retry disposition nên chi tiết hơn boolean

Một trường retryable=true quá mơ hồ: có thể cần refresh token trước, đợi Retry-After, xác minh trạng thái thanh toán hoặc không retry bao giờ. Một enum rõ hơn:

| Disposition | Hành động |
| --- | --- |
| **NEVER** | Không tự retry. |
| **AFTER_CREDENTIAL_REFRESH** | Refresh/reacquire credential đúng flow, rồi thử lại hữu hạn. |
| **AFTER_BACKOFF_IF_REPLAY_SAFE** | Backoff/jitter, chỉ retry khi operation/body replay-safe và budget còn. |
| **RECONCILE_BEFORE_RETRY** | Kiểm tra trạng thái side effect trước khi gửi lại. |
| **MANUAL_INTERVENTION** | Cần operator/business decision. |

Retry disposition là gợi ý policy, không tự thực hiện retry. Một GET thường idempotent về HTTP semantics nhưng vẫn có thể đọc một snapshot khác; một POST có idempotency key vẫn cần provider contract xác nhận khóa được hỗ trợ.

### 5.4. Mapping giữ cả application và provider identity

Một lỗi nội bộ có thể chứa:

~~~text
applicationCode = PAYMENT_REJECTED
category = BUSINESS_REJECTED
upstream = payment-provider
httpStatus = 422
vendorCode = PAYMENT_DECLINED
providerRequestId = req-9f...
retryDisposition = NEVER
~~~

Domain xử lý **PAYMENT_REJECTED**. Support/observability có thể dùng **payment-provider + PAYMENT_DECLINED + providerRequestId** để tra cứu upstream.

## 6. Chính sách ưu tiên khi ánh xạ

Không nên viết một bảng switch chỉ dựa trên HTTP status rồi bỏ qua provider code. Cũng không nên tin vendor code bất kể status/body. Xác định thứ tự xử lý tường minh.

### 6.1. Thứ tự đề xuất

1. **Transport outcome:** nếu chưa có HTTP response (DNS/TLS/connect/timeout/cancel), phân loại transport trước.
2. **HTTP control status:** xử lý 3xx/redirect riêng, không map thành business error.
3. **HTTP status class and exact status:** giữ status line thực tế.
4. **Content-Type and bounded body parsing:** chọn decoder đúng provider/version.
5. **Explicit provider error signal:** map vendor code theo allowlisted code table.
6. **Consistency check:** kiểm tra code/status/body có tương thích contract không.
7. **Fallback:** unknown provider code hoặc schema lỗi thành stable unknown/protocol error, giữ metadata an toàn.

Thứ tự này không có nghĩa status luôn ghi đè code. **HTTP status là protocol fact**; provider code có thể tinh chỉnh **application category** khi contract định nghĩa rõ. Nếu code nói PAYMENT_DECLINED nhưng status là 503, đây là mismatch đáng điều tra, không tự đổi 503 thành 422 rồi bỏ qua availability signal.

### 6.2. Ma trận status và code

| HTTP response | Vendor signal | Mapping khởi điểm | Xử lý |
| --- | --- | --- | --- |
| 409 | STOCK_RESERVED | CONFLICT / INVENTORY_CONFLICT | Không retry tự động; có thể refresh availability. |
| 422 | PAYMENT_DECLINED | BUSINESS_REJECTED / PAYMENT_REJECTED | Không retry cùng payment method trừ business flow khác. |
| 422 | ADDRESS_INVALID | VALIDATION / INVALID_ADDRESS | Caller/business sửa địa chỉ. |
| 429 | RATE_LIMIT | RATE_LIMITED / UPSTREAM_RATE_LIMITED | Retry theo Retry-After và budget. |
| 503 | MAINTENANCE | UPSTREAM_UNAVAILABLE | Backoff nếu request replay-safe. |
| 401 | TOKEN_EXPIRED | AUTHENTICATION | Refresh credential một lần theo provider flow. |
| 403 | INSUFFICIENT_SCOPE | AUTHORIZATION | Sửa scope/role; không retry cùng token. |
| 500 | UNKNOWN_VENDOR_CODE | UPSTREAM_UNAVAILABLE hoặc UNKNOWN_UPSTREAM tùy policy | Giữ status 500 và code gốc. |
| 200 | success=false + ADDRESS_INVALID | Chỉ map lỗi nếu body contract định nghĩa envelope này. | Không suy từ field tên error chung. |
| 200 | body thiếu required fields | PROTOCOL_ERROR | Response thành công HTTP nhưng vi phạm schema. |
| 302 | Location=/login | REDIRECT/AUTH_FLOW | Xử lý redirect/session riêng, không coi là payment rejection. |

### 6.3. Status/body mismatch

Một số provider có error envelope với field status bên trong:

~~~json
{
  "status": 422,
  "code": "PAYMENT_DECLINED"
}
~~~

Nếu actual HTTP status là 500, không nên chỉ nhìn JSON status 422 rồi hạ lỗi xuống business rejection. Lưu **actualHttpStatus=500**, **declaredBodyStatus=422**, đánh dấu contract mismatch và áp policy an toàn (thường protocol/upstream error). Nếu contract chính thức nói body field khác HTTP status có semantics riêng, ghi rõ ngoại lệ cho provider adapter.

### 6.4. Code được biết nhưng status không phù hợp

Provider có thể vô tình trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"code":"PAYMENT_DECLINED"}
~~~

Nếu contract nói **mọi lỗi đều dùng HTTP non-2xx**, body này là **protocol violation**. Nếu contract nói provider dùng HTTP 200 với error envelope, adapter phải phát hiện envelope theo schema version và map. Không áp một quy tắc chung cho mọi provider.

### 6.5. Code unknown không phải lỗi mapping vô hình

Khi provider thêm code mới, client cũ phải:

- Không crash parser chỉ vì unknown enum.
- Không giả định code mới retry được.
- Giữ HTTP status và raw code **đã giới hạn/sanitize**.
- Map fallback **UPSTREAM_UNKNOWN_ERROR** hoặc **UPSTREAM_PROTOCOL_ERROR** theo status/schema.
- Phát metric unknown_vendor_code và cảnh báo theo ngưỡng.
- Thêm mapping có kiểm soát sau khi hiểu semantics chính thức.

Không map unknown code vào SUCCESS chỉ vì response body parse được.

## 7. Mô hình lỗi nội bộ cho Java

Một mô hình hữu ích tách **category**, **application code**, **upstream**, **HTTP status**, **vendor code**, **request ID**, **retry disposition**, **Retry-After** và **safe message**.

### 7.1. Enum category và retry disposition

~~~java
public enum FailureCategory {
    VALIDATION,
    AUTHENTICATION,
    AUTHORIZATION,
    NOT_FOUND,
    CONFLICT,
    BUSINESS_REJECTED,
    RATE_LIMITED,
    UPSTREAM_UNAVAILABLE,
    TIMEOUT,
    TRANSPORT_FAILURE,
    PROTOCOL_ERROR,
    CONFIGURATION_ERROR,
    UNKNOWN_UPSTREAM,
    CANCELLED
}

public enum RetryDisposition {
    NEVER,
    AFTER_CREDENTIAL_REFRESH,
    AFTER_BACKOFF_IF_REPLAY_SAFE,
    RECONCILE_BEFORE_RETRY,
    MANUAL_INTERVENTION
}
~~~

### 7.2. IntegrationFailure immutable record

~~~java
import java.time.Duration;

public record IntegrationFailure(
        String upstream,
        FailureCategory category,
        String applicationCode,
        Integer httpStatus,
        String vendorCode,
        String providerRequestId,
        RetryDisposition retryDisposition,
        Duration retryAfter,
        String safeMessage) {

    public IntegrationFailure {
        if (upstream == null || upstream.isBlank()) {
            throw new IllegalArgumentException("upstream required");
        }
        if (category == null || applicationCode == null
                || retryDisposition == null || safeMessage == null) {
            throw new IllegalArgumentException(
                    "failure classification is incomplete");
        }
        if (httpStatus != null
                && (httpStatus < 100 || httpStatus > 599)) {
            throw new IllegalArgumentException("invalid HTTP status");
        }
        if (retryAfter != null && retryAfter.isNegative()) {
            throw new IllegalArgumentException("negative retryAfter");
        }
    }
}
~~~

**httpStatus=null** biểu thị không có HTTP response (ví dụ DNS/TLS/connect failure). Đừng điền 500 giả. **vendorCode** và **providerRequestId** có thể null nếu không có. Không đưa raw response body vào record.

### 7.3. Exception giữ metadata và cause

~~~java
public final class IntegrationException extends RuntimeException {
    private final IntegrationFailure failure;

    public IntegrationException(
            IntegrationFailure failure, Throwable cause) {
        super(failure.safeMessage(), cause);
        this.failure = failure;
    }

    public IntegrationFailure failure() {
        return failure;
    }
}
~~~

Exception nội bộ giữ **cause** gốc để debug stack/transport. Public API không nên serialize toàn bộ exception/cause ra ngoài; chỉ expose một error response an toàn theo boundary contract.

### 7.4. Không nhồi mọi thông tin vào message

Không làm:

~~~java
throw new RuntimeException(
    "payment-provider 422 PAYMENT_DECLINED req=... body=...");
~~~

Message không có cấu trúc ổn định, khó phân loại, dễ rò body/PII và làm log query mong manh. Dùng fields có kiểu rõ ràng; message chỉ dành cho con người và safe.

## 8. Provider adapter và bảng mapping có kiểm soát

Mỗi provider nên có adapter chịu trách nhiệm:

1. Gửi request đúng API contract.
2. Phân loại transport outcome và HTTP response.
3. Đọc error payload theo Content-Type/version.
4. Chuyển vendor code sang stable application failure.
5. Giữ provider metadata đã sanitize.
6. Chuyển failure về application qua một abstraction chung.

Domain/use case không nên parse JSON lỗi trực tiếp.

### 8.1. Vendor payload DTO riêng

Ví dụ inventory provider:

~~~java
public record InventoryErrorPayload(
        String code,
        String message,
        String requestId) {}
~~~

Payment provider có schema khác:

~~~java
public record PaymentErrorPayload(
        String errorCode,
        String reason,
        String message,
        String requestReference) {}
~~~

Đừng tạo một DTO có 25 optional fields cho mọi provider rồi dựa vào field nào khác null. DTO theo contract giúp phát hiện schema/version mismatch và làm mapping dễ review.

### 8.2. Mapping rule có expected statuses

~~~java
import java.util.Set;

public record VendorMappingRule(
        FailureCategory category,
        String applicationCode,
        RetryDisposition retryDisposition,
        String safeMessage,
        Set<Integer> allowedStatuses) {}
~~~

Ví dụ bảng inventory:

~~~java
import java.util.Map;
import java.util.Set;

Map<String, VendorMappingRule> inventoryRules = Map.of(
    "STOCK_RESERVED",
    new VendorMappingRule(
        FailureCategory.CONFLICT,
        "INVENTORY_CONFLICT",
        RetryDisposition.NEVER,
        "Sản phẩm đang được giữ chỗ.",
        Set.of(409)),
    "WAREHOUSE_BUSY",
    new VendorMappingRule(
        FailureCategory.UPSTREAM_UNAVAILABLE,
        "INVENTORY_TEMPORARILY_UNAVAILABLE",
        RetryDisposition.AFTER_BACKOFF_IF_REPLAY_SAFE,
        "Dịch vụ kho hàng đang bận.",
        Set.of(503))
);
~~~

**allowedStatuses** ngăn một code bị dùng sai ngữ cảnh mà adapter vẫn map như bình thường. Nếu provider công bố một code có thể xuất hiện ở nhiều status, liệt kê các status chính thức. Không mở tập này thành mọi status chỉ để test pass.

So sánh **vendorCode** theo đúng case/normalization được provider công bố. Không tự trim, uppercase, lowercase hoặc thay dấu gạch chỉ để tăng tỷ lệ match: hai codes có thể phân biệt chữ hoa/thường hoặc có semantics khác nhau. Nếu provider định nghĩa case-insensitive, normalize ở một hàm riêng có unit tests.

### 8.3. Mapper giữ actual HTTP status

~~~java
import java.time.Duration;
import java.util.Map;
import java.util.Set;

public final class InventoryErrorMapper {
    private final Map<String, VendorMappingRule> rules;

    public InventoryErrorMapper(
            Map<String, VendorMappingRule> rules) {
        this.rules = Map.copyOf(rules);
    }

    public IntegrationFailure map(
            int status,
            InventoryErrorPayload payload,
            Duration retryAfter) {
        String vendorCode = payload == null
                ? null : payload.code();
        String requestId = payload == null
                ? null : payload.requestId();

        VendorMappingRule rule = vendorCode == null
                ? null : rules.get(vendorCode);

        if (rule != null) {
            if (!rule.allowedStatuses().contains(status)) {
                return new IntegrationFailure(
                        "inventory",
                        FailureCategory.PROTOCOL_ERROR,
                        "UPSTREAM_ERROR_CONTRACT_MISMATCH",
                        status, vendorCode, requestId,
                        RetryDisposition.MANUAL_INTERVENTION,
                        null,
                        "Dịch vụ kho hàng trả lỗi không nhất quán.");
            }
            return new IntegrationFailure(
                    "inventory", rule.category(),
                    rule.applicationCode(), status,
                    vendorCode, requestId,
                    rule.retryDisposition(),
                    retryAfter,
                    rule.safeMessage());
        }

        return fallback(status, vendorCode, requestId, retryAfter);
    }

    private IntegrationFailure fallback(
            int status, String vendorCode, String requestId,
            Duration retryAfter) {
        FailureCategory category;
        String code;
        RetryDisposition retry;
        String message;

        if (status == 401) {
            category = FailureCategory.AUTHENTICATION;
            code = "UPSTREAM_AUTHENTICATION_FAILED";
            retry = RetryDisposition.NEVER;
            message = "Không xác thực được với dịch vụ kho hàng.";
        } else if (status == 403) {
            category = FailureCategory.AUTHORIZATION;
            code = "UPSTREAM_ACCESS_DENIED";
            retry = RetryDisposition.NEVER;
            message = "Dịch vụ kho hàng từ chối quyền truy cập.";
        } else if (status == 429) {
            category = FailureCategory.RATE_LIMITED;
            code = "UPSTREAM_RATE_LIMITED";
            retry = RetryDisposition.AFTER_BACKOFF_IF_REPLAY_SAFE;
            message = "Dịch vụ kho hàng đang giới hạn tốc độ.";
        } else if (status == 408 || status == 504) {
            category = FailureCategory.TIMEOUT;
            code = "UPSTREAM_TIMEOUT";
            retry = RetryDisposition.AFTER_BACKOFF_IF_REPLAY_SAFE;
            message = "Dịch vụ kho hàng phản hồi quá thời hạn.";
        } else if (status == 501 || status == 505) {
            category = FailureCategory.UNKNOWN_UPSTREAM;
            code = "UPSTREAM_FEATURE_UNSUPPORTED";
            retry = RetryDisposition.NEVER;
            message = "Dịch vụ kho hàng không hỗ trợ yêu cầu này.";
        } else if (status >= 500 && status <= 599) {
            category = FailureCategory.UPSTREAM_UNAVAILABLE;
            code = "UPSTREAM_UNAVAILABLE";
            retry = RetryDisposition.AFTER_BACKOFF_IF_REPLAY_SAFE;
            message = "Dịch vụ kho hàng tạm thời không khả dụng.";
        } else {
            category = FailureCategory.UNKNOWN_UPSTREAM;
            code = "UPSTREAM_UNKNOWN_ERROR";
            retry = RetryDisposition.NEVER;
            message = "Dịch vụ kho hàng từ chối yêu cầu.";
        }
        return new IntegrationFailure(
                "inventory", category, code, status,
                vendorCode, requestId, retry,
                (status == 429 || status == 503 || status == 504)
                        ? retryAfter : null,
                message);
    }
}
~~~

Ví dụ fallback cố ý đơn giản và **provider-specific**. 401 không tự bật retry/refresh trong fallback: chỉ thêm **AFTER_CREDENTIAL_REFRESH** khi WWW-Authenticate/provider code xác nhận token có thể refresh; 401 invalid_client hoặc sai registration cần xử lý cấu hình. Trong hệ thống thật, thêm mapping cho 404/409/412/422 theo endpoint contract, xử lý 3xx riêng và phân biệt 500 transient với 501/505 permanent khi cần. Không map mọi 4xx thành validation của caller; một request sai do adapter serialize có thể là integration defect.

### 8.4. Mapping body-level error trong HTTP 2xx

Nếu provider contract dùng envelope:

~~~json
{
  "success": false,
  "data": null,
  "error": {
    "code": "ADDRESS_INVALID",
    "message": "Address is not serviceable"
  }
}
~~~

adapter cần kiểm tra **success** và error schema theo contract. Có thể trả **IntegrationFailure** dù actual HTTP status là 200; metadata cần thể hiện **httpStatus=200** và **bodyLevelError=true** (nếu model có field này) để không nhầm HTTP protocol success với business success. Không biến mọi JSON có field error thành failure nếu API có thể trả warnings/partial results.

### 8.5. Unknown code phải có telemetry

Khi provider phát code mới:

~~~text
upstream=inventory
http_status=422
vendor_code=NEW_RESERVATION_STATE
application_code=UPSTREAM_UNKNOWN_ERROR
mapping_version=inventory-v3
~~~

Ghi metric/structured event cho unknown code đã sanitize. Tăng cảnh báo khi rate tăng, nhưng không tạo metric label chứa full request ID hoặc message. Sau khi đọc tài liệu/version release của provider, bổ sung mapping và tests.

## 9. Retry-After: chuyển header thành retry hint an toàn

HTTP Retry-After có thể biểu diễn:

~~~http
Retry-After: 8
~~~

hoặc:

~~~http
Retry-After: Fri, 11 Dec 2026 05:00:00 GMT
~~~

Giá trị thứ nhất là **delta-seconds**; giá trị thứ hai là **HTTP-date**. Header là hint từ server, không phải lệnh bỏ qua overall deadline hoặc retry budget.

### 9.1. Parser có giới hạn

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Optional;

public final class RetryAfterParser {
    private RetryAfterParser() {}

    public static Optional<Duration> parse(
            String value, Clock clock, Duration maximum) {
        if (value == null || value.isBlank()
                || maximum.isNegative()) {
            return Optional.empty();
        }
        String candidate = value.trim();
        try {
            long seconds = Long.parseLong(candidate);
            if (seconds < 0) {
                return Optional.empty();
            }
            return Optional.of(Duration.ofSeconds(seconds)
                    .compareTo(maximum) > 0
                    ? maximum : Duration.ofSeconds(seconds));
        } catch (NumberFormatException ignored) {
            // Thử HTTP-date bên dưới.
        }
        try {
            Instant at = ZonedDateTime.parse(
                    candidate,
                    DateTimeFormatter.RFC_1123_DATE_TIME)
                    .toInstant();
            Duration delay = Duration.between(
                    clock.instant(), at);
            if (delay.isNegative()) {
                delay = Duration.ZERO;
            }
            return Optional.of(
                    delay.compareTo(maximum) > 0
                            ? maximum : delay);
        } catch (DateTimeParseException ex) {
            return Optional.empty();
        }
    }
}
~~~

Parser này xử lý delta-seconds và định dạng HTTP-date phổ biến qua RFC_1123_DATE_TIME, trả Optional rỗng khi malformed và clamp thời gian chờ vào maximum. Production có thể cần parser tương thích chính xác hơn với HTTP-date grammar được hỗ trợ trong stack; không dùng thời gian không giới hạn.

### 9.2. Retry hint không quyết định có được retry

Ví dụ:

| Tình huống | Retry-After | Có retry? |
| --- | --- | --- |
| GET inventory, 429, còn deadline | 10s | Có thể, sau delay và quota check. |
| POST charge, 503, không có idempotency contract | 10s | Không tự replay; reconcile trước. |
| GET, 401 token expired | 10s | Token refresh policy, không phải backoff thông thường. |
| 403 insufficient scope | 10s | Không retry cùng credential. |
| 400 malformed request | 10s | Sửa request, không retry. |
| 429 nhưng deadline còn 2s, Retry-After 10s | 10s | Không chờ vượt deadline; báo partial/timeout. |

### 9.3. Backoff, jitter và tổng attempts

Nếu provider không gửi Retry-After hoặc policy yêu cầu thêm backoff:

~~~text
baseDelay = min(maxDelay, initialDelay * 2^attempt)
actualDelay = random(0, baseDelay)  // full jitter
wait = max(actualDelay, boundedRetryAfter)
~~~

Đây là mô hình minh họa. Chọn full/equal/decorrelated jitter theo retry framework; **không cộng backoff mù quáng với Retry-After** nếu làm vượt deadline. Có max attempts, max total elapsed time, per-upstream retry budget và cancellation.

## 10. Error response handling: đọc có giới hạn, không làm mất status

Một error response có thể lớn, malformed hoặc chứa stack trace/PII. Không parse bằng cách đọc body vô hạn vào String rồi ném message ra exception.

### 10.1. Quy tắc xử lý

1. Lấy **actual HTTP status** trước khi parse body.
2. Đọc Content-Type và chọn decoder theo provider contract.
3. Giới hạn body bytes, string fields, list validation errors và nesting.
4. Nếu parse lỗi, giữ status và tạo diagnostic parse failure.
5. Không log raw body mặc định.
6. Đóng/release body để connection pool có thể quản lý tài nguyên.
7. Tách **safeMessage** cho caller khỏi **diagnostic details** nội bộ.

### 10.2. Error body DTO chỉ lấy field cần thiết

~~~java
public record ProviderError(
        String code,
        String message,
        String requestId) {}
~~~

Nếu payload có fields khác như debugTrace, sql, accessToken, customerDetails, adapter không cần deserialize/serialize chúng vào application error. Jackson có thể bỏ qua unknown fields theo cấu hình; nhưng không có nghĩa raw body được log an toàn.

### 10.3. Bounded body reader

~~~java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;

public final class BoundedBodyReader {
    private BoundedBodyReader() {}

    public static byte[] read(InputStream input, int maxBytes)
            throws IOException {
        if (maxBytes <= 0) {
            throw new IllegalArgumentException("maxBytes must be positive");
        }
        ByteArrayOutputStream out =
                new ByteArrayOutputStream(Math.min(maxBytes, 8192));
        byte[] buffer = new byte[4096];
        int total = 0;
        int read;
        while ((read = input.read(buffer)) != -1) {
            if (read > maxBytes - total) {
                throw new IOException("Response body exceeds limit");
            }
            out.write(buffer, 0, read);
            total += read;
        }
        return out.toByteArray();
    }
}
~~~

Reader giới hạn bytes được đọc vào memory nhưng không tự tạo timeout cho một stream đứng yên; transport/orchestrator phải đặt body-read deadline/cancellation. Với compressed responses, giới hạn cần áp lên **decompressed bytes** tại đúng tầng decoder, vì compressed Content-Length không biểu thị kích thước sau giải nén.

Nếu JSON parser ném exception có message chứa đoạn input, không log nguyên exception message/cause chain theo mặc định. Có thể ghi **exception class, parse stage, upstream/status và correlation ID**; raw body chỉ được giữ trong một forensic channel được phê duyệt và có redaction/retention rõ.

## 11. JDK HttpClient: giữ status, map body và giữ cause

JDK HttpClient trả status, headers và body riêng biệt. Đối với error mapping, chọn **BodyHandlers.ofInputStream()** để có thể áp byte limit và đóng stream rõ ràng. Không dùng BodyHandlers.ofString() vô điều kiện cho error bodies không tin cậy.

### 11.1. Một adapter inventory dùng bounded reader

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Clock;
import java.time.Duration;
import java.util.Optional;

public final class InventoryHttpAdapter {
    private static final int MAX_ERROR_BYTES = 64 * 1024;
    private static final int MAX_SUCCESS_BYTES = 1024 * 1024;
    private final HttpClient http;
    private final ObjectMapper json;
    private final InventoryErrorMapper mapper;
    private final Clock clock;

    public InventoryHttpAdapter(
            HttpClient http, ObjectMapper json,
            InventoryErrorMapper mapper, Clock clock) {
        this.http = http;
        this.json = json;
        this.mapper = mapper;
        this.clock = clock;
    }

    public InventoryResult reserve(
            URI uri, String token, ReserveRequest command)
            throws Exception {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json, application/problem+json")
                .header("Authorization", "Bearer " + token)
                .header("Content-Type", "application/json")
                .timeout(Duration.ofSeconds(5))
                .POST(HttpRequest.BodyPublishers.ofByteArray(
                        json.writeValueAsBytes(command)))
                .build();

        HttpResponse<InputStream> response = http.send(
                request, HttpResponse.BodyHandlers.ofInputStream());
        try (InputStream body = response.body()) {
            int status = response.statusCode();
            if (status >= 300 && status <= 399) {
                throw new IllegalStateException(
                        "Unexpected redirect from inventory API");
            }

            int maxBytes = status >= 200 && status <= 299
                    ? MAX_SUCCESS_BYTES : MAX_ERROR_BYTES;
            byte[] bytes = BoundedBodyReader.read(body, maxBytes);

            if (status >= 200 && status <= 299) {
                return json.readValue(bytes, InventoryResult.class);
            }

            InventoryErrorPayload payload = null;
            RuntimeException parseFailure = null;
            String contentType = response.headers()
                    .firstValue("Content-Type").orElse("");
            if (isSupportedJson(contentType) && bytes.length > 0) {
                try {
                    payload = json.readValue(
                            bytes, InventoryErrorPayload.class);
                } catch (Exception ex) {
                    parseFailure = new IllegalStateException(
                            "Could not decode inventory error payload", ex);
                }
            }

            Duration retryAfter = RetryAfterParser.parse(
                    response.headers()
                            .firstValue("Retry-After").orElse(null),
                    clock, Duration.ofMinutes(2))
                    .orElse(null);

            IntegrationFailure failure = mapper.map(
                    status, payload, retryAfter);
            throw new IntegrationException(failure, parseFailure);
        }
    }

    private static boolean isSupportedJson(String contentType) {
        String value = contentType.toLowerCase(
                java.util.Locale.ROOT);
        return value.startsWith("application/json")
                || value.startsWith("application/problem+json")
                || value.startsWith("application/vnd.inventory.error+json");
    }
}
~~~

**InventoryResult** và **ReserveRequest** là DTO nghiệp vụ minh họa. Ví dụ dùng **MAX_ERROR_BYTES=64KB** cho error body và **MAX_SUCCESS_BYTES=1MiB** cho success body; production cần chọn limits riêng theo endpoint hoặc streaming decoder. Ví dụ tập trung vào error response và status mapping.

### 11.2. Điểm cần hoàn thiện theo API thực tế

- **3xx:** ví dụ từ chối redirect; nếu API có redirect contract, xử lý từng hop với URL/credential validation riêng.
- **2xx body-level error:** ví dụ trên giả định 2xx là success JSON; nếu provider dùng error envelope trong 2xx, parse schema cụ thể và map theo contract trước khi return.
- **Content-Type:** whitelist media types theo version; không parse HTML proxy pages thành DTO lỗi.
- **Malformed JSON:** giữ status gốc và parse failure cause, không biến thành lỗi transport.
- **Body size:** nếu vượt byte limit, giữ status và phân loại payload-too-large/protocol error; không retry vô hạn.
- **Timeout:** HttpRequest.timeout không bảo đảm toàn bộ InputStream read được hủy theo cùng deadline; cần body-read watchdog/cancellation.
- **Command POST:** không retry reserve nếu không có idempotency contract; nếu response bị mất sau khi server đã reserve, cần reconcile reservation state.

### 11.3. Phân biệt HTTP 200 body-level error

Nếu provider contract dùng:

~~~java
public record InventoryEnvelope<T>(
        Boolean success, T data, InventoryErrorPayload error) {}
~~~

thì adapter phải xử lý rõ:

~~~java
InventoryEnvelope<InventoryResult> envelope =
        json.readValue(bytes, inventoryEnvelopeType);

if (Boolean.FALSE.equals(envelope.success())) {
    InventoryErrorPayload error = envelope.error();
    if (error == null || error.code() == null) {
        throw new IntegrationException(
                protocolFailure(200, "Missing body error code"), null);
    }
    throw new IntegrationException(
            mapper.mapBodyError(error), null);
}
if (!Boolean.TRUE.equals(envelope.success())
        || envelope.data() == null) {
    throw new IntegrationException(
            protocolFailure(200, "Invalid success envelope"), null);
}
return envelope.data();
~~~

**protocolFailure** và **mapBodyError** là các hàm ứng dụng cần triển khai theo taxonomy; chúng không phải API JDK. Phần này minh họa rằng HTTP 200 có thể chứa business failure **chỉ khi provider contract định nghĩa success envelope**. Không dùng một field success chung cho tất cả providers.

## 12. Spring RestClient: ErrorHandler/status mapping tại adapter

RestClient dùng được với request factories khác nhau. Cần biết response được xử lý ở đâu và không để default exception làm mất provider code. Với endpoint cần đọc error body, **onStatus** hoặc custom status handler là nơi phù hợp để chuyển response sang IntegrationException.

### 12.1. Đọc error body bằng onStatus

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Clock;
import java.time.Duration;
import org.springframework.http.HttpStatusCode;
import org.springframework.web.client.RestClient;

public final class PaymentRestAdapter {
    private final RestClient client;
    private final ObjectMapper json;
    private final PaymentErrorMapper mapper;
    private final Clock clock;

    public PaymentRestAdapter(
            RestClient client, ObjectMapper json,
            PaymentErrorMapper mapper, Clock clock) {
        this.client = client;
        this.json = json;
        this.mapper = mapper;
        this.clock = clock;
    }

    public PaymentResult charge(
            PaymentCommand command, String token) {
        return client.post()
                .uri("/v1/charges")
                .headers(h -> h.setBearerAuth(token))
                .body(command)
                .retrieve()
                .onStatus(HttpStatusCode::isError,
                        (request, response) -> {
                            int status = response.getStatusCode().value();
                            byte[] body = response.getBody()
                                    .readNBytes(64 * 1024 + 1);
                            if (body.length > 64 * 1024) {
                                throw new IntegrationException(
                                        mapper.payloadTooLarge(status),
                                        null);
                            }
                            PaymentErrorPayload payload = null;
                            Throwable parseFailure = null;
                            try {
                                if (body.length > 0) {
                                    payload = json.readValue(
                                            body, PaymentErrorPayload.class);
                                }
                            } catch (Exception ex) {
                                parseFailure = ex;
                            }
                            Duration retryAfter = RetryAfterParser.parse(
                                    response.getHeaders()
                                            .getFirst("Retry-After"),
                                    clock, Duration.ofMinutes(2))
                                    .orElse(null);
                            throw new IntegrationException(
                                    mapper.map(status, payload, retryAfter),
                                    parseFailure);
                        })
                .body(PaymentResult.class);
    }
}
~~~

**PaymentCommand, PaymentResult, PaymentErrorPayload, PaymentErrorMapper** là types riêng của ứng dụng. **onStatus** callback phải throw exception phù hợp; ở một số phiên bản API callback có kiểu trả về khác hoặc cần cấu hình status handler tương ứng, nên kiểm tra Spring Framework version/BOM. Đoạn đọc body minh họa giới hạn bytes; adapter thực tế cần xử lý content type, response stream cleanup và body-read timeout theo request factory.

### 12.2. Vì sao không dùng default error message?

RestClient có thể tạo exception mặc định cho 4xx/5xx. Nếu application chỉ lấy **getMessage()**, provider code, request ID và Retry-After có thể bị mất. Nếu chỉ bắt **RestClientResponseException**, vẫn phải decode body theo provider schema và giữ actual status; đừng parse message text.

### 12.3. Có thể cấu hình RestClient status handler dùng chung

Một adapter có nhiều endpoints cùng provider có thể dùng **defaultStatusHandler** hoặc một custom **ResponseErrorHandler** tùy request factory/RestTemplate. Tuy nhiên, status handler dùng chung phải biết **provider/endpoint contract**. Không dùng một global handler ánh xạ mọi 422 của mọi upstream thành INVALID_INPUT.

Nếu một endpoint dùng 2xx error envelope, status handler không chạy; body decoder/adapter success path phải nhận biết envelope theo schema. Đây là lý do mapping cần nằm trong **provider adapter**, không chỉ dựa vào HTTP error callback.

## 13. Spring WebClient: mapping lỗi trong reactive flow

WebClient không ném mọi HTTP status lỗi theo cùng cách như RestClient. Dùng **onStatus** hoặc **exchangeToMono** để quyết định cách đọc body và phát IntegrationException. Nếu cần nhận biết cả lỗi body trong 2xx, exchangeToMono giúp kiểm soát toàn bộ response path.

### 13.1. Ví dụ exchangeToMono cho payment provider

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Clock;
import java.time.Duration;
import org.springframework.http.HttpStatusCode;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class PaymentWebClientAdapter {
    private final WebClient client;
    private final ObjectMapper json;
    private final PaymentErrorMapper mapper;
    private final Clock clock;

    public PaymentWebClientAdapter(
            WebClient client, ObjectMapper json,
            PaymentErrorMapper mapper, Clock clock) {
        this.client = client;
        this.json = json;
        this.mapper = mapper;
        this.clock = clock;
    }

    public Mono<PaymentResult> charge(
            PaymentCommand command, String token) {
        return client.post()
                .uri("/v1/charges")
                .headers(h -> h.setBearerAuth(token))
                .bodyValue(command)
                .exchangeToMono(response -> {
                    HttpStatusCode status = response.statusCode();
                    if (status.is3xxRedirection()) {
                        return response.releaseBody().then(
                                Mono.error(new IllegalStateException(
                                        "Unexpected payment redirect")));
                    }
                    if (status.isError()) {
                        return response.bodyToMono(byte[].class)
                                .defaultIfEmpty(new byte[0])
                                .flatMap(bytes -> {
                                    if (bytes.length > 64 * 1024) {
                                        return Mono.error(
                                                new IntegrationException(
                                                        mapper.payloadTooLarge(
                                                                status.value()),
                                                        null));
                                    }
                                    PaymentErrorPayload payload = null;
                                    Throwable parseFailure = null;
                                    try {
                                        if (bytes.length > 0) {
                                            payload = json.readValue(
                                                    bytes,
                                                    PaymentErrorPayload.class);
                                        }
                                    } catch (Exception ex) {
                                        parseFailure = ex;
                                    }
                                    Duration retryAfter =
                                            RetryAfterParser.parse(
                                                response.headers()
                                                    .asHttpHeaders()
                                                    .getFirst("Retry-After"),
                                                clock,
                                                Duration.ofMinutes(2))
                                            .orElse(null);
                                    return Mono.error(
                                            new IntegrationException(
                                                mapper.map(
                                                    status.value(),
                                                    payload, retryAfter),
                                                parseFailure));
                                });
                    }
                    return response.bodyToMono(PaymentEnvelope.class)
                            .switchIfEmpty(Mono.error(
                                    new IntegrationException(
                                            mapper.protocolFailure(
                                                    status.value(),
                                                    "Empty payment response"),
                                            null)))
                            .flatMap(envelope -> {
                                if (Boolean.FALSE.equals(
                                        envelope.success())) {
                                    if (envelope.error() == null) {
                                        return Mono.error(
                                                new IntegrationException(
                                                    mapper.protocolFailure(
                                                        status.value(),
                                                        "Missing error object"),
                                                    null));
                                    }
                                    return Mono.error(
                                            new IntegrationException(
                                                mapper.mapBodyError(
                                                    envelope.error(),
                                                    status.value()),
                                                null));
                                }
                                if (!Boolean.TRUE.equals(
                                        envelope.success())
                                        || envelope.data() == null) {
                                    return Mono.error(
                                            new IntegrationException(
                                                mapper.protocolFailure(
                                                    status.value(),
                                                    "Invalid success envelope"),
                                                null));
                                }
                                return Mono.just(envelope.data());
                            });
                })
                .timeout(Duration.ofSeconds(8));
    }
}
~~~

**PaymentEnvelope, PaymentErrorMapper** và các DTO là types do adapter định nghĩa. Đây là minh họa control flow; bodyToMono(byte[]) bị giới hạn bởi codec maxInMemorySize đã cấu hình, và code vẫn kiểm tra thêm 64 KiB. Đừng tắt codec limit. Nếu provider error body lớn hơn policy, không parse vô hạn.

### 13.2. Reactive errors: không map mọi exception thành upstream unavailable

Transport errors có thể xuất hiện dưới nhiều exception types tùy Reactor Netty/JDK connector và phiên bản. Có thể phân loại ở ranh giới adapter:

~~~java
import java.net.UnknownHostException;
import java.util.concurrent.TimeoutException;
import javax.net.ssl.SSLException;
import reactor.core.publisher.Mono;

Mono<PaymentResult> result = adapter.charge(command, token)
        .onErrorMap(UnknownHostException.class,
                ex -> transportFailure("UPSTREAM_DNS_FAILED", ex))
        .onErrorMap(TimeoutException.class,
                ex -> timeoutFailure(ex))
        .onErrorMap(SSLException.class,
                ex -> configurationFailure("UPSTREAM_TLS_FAILED", ex));
~~~

Các helper ở trên là application functions minh họa. Reactor Netty có thể wrap root cause; production classifier cần duyệt cause chain một cách giới hạn và phân biệt **pool acquire timeout, connect timeout, response timeout, read timeout, cancellation**. Không map mọi **WebClientRequestException** thành timeout: DNS, TLS, connection refused và cancellation có nghĩa khác.

**Cancellation** thường là lifecycle signal của caller/job, không nên biến thành UPSTREAM_UNAVAILABLE và retry lại sau khi caller đã hủy. Khi timeout publisher, phân biệt timeout do app đặt với timeout do upstream báo.

### 13.3. Cleanup response body

Nếu từ chối status trước khi decode body, cần release:

~~~java
return response.releaseBody()
        .then(Mono.error(new IntegrationException(
                mapper.redirectRejected(), null)));
~~~

Nếu đã dùng bodyToMono(byte[]) thì body đã được consume. Nếu parser hoặc decoder fail giữa chừng, bảo đảm connector cleanup theo API semantics. **Không bỏ qua body rồi tiếp tục dùng response** như thể stream chưa được đọc.

### 13.4. Retry không nên đặt ẩn trong mọi WebClient filter

Một ExchangeFilterFunction retry mọi 5xx có thể áp dụng cả cho POST payment, làm nhân đôi side effects. Đặt retry ở **use-case/operation policy** hoặc adapter method có knowledge về idempotency/replayability, và giữ retry budget trên toàn logical operation. Mapping lỗi trước, quyết định retry sau.

## 14. Domain/application boundary: provider errors không rò vào mọi layer

Một kiến trúc adapter có thể:

~~~mermaid
flowchart TD
    A["Provider HTTP API"] --> B["Provider adapter"]
    B --> C["Decode vendor status/body"]
    C --> D["Map to IntegrationFailure"]
    D --> E["Application use case"]
    E --> F["Domain decision / compensation"]
    E --> G["API boundary / event boundary"]
~~~

### 14.1. Domain cần hành vi, không cần JSON vendor

Use case có thể:

~~~java
try {
    inventory.reserve(command);
} catch (IntegrationException ex) {
    if ("INVENTORY_CONFLICT".equals(
            ex.failure().applicationCode())) {
        return CheckoutResult.outOfStock();
    }
    throw ex;
}
~~~

Đây là ví dụ use case. Nếu domain cần phản ứng với inventory conflict, nên cân nhắc **domain port trả Result/typed error** thay vì exception string checks. Điểm chính là domain chỉ biết **INVENTORY_CONFLICT**, không biết STOCK_RESERVED hay JSON path.

### 14.2. Không biến lỗi kỹ thuật thành business success

Một fallback kiểu:

~~~java
catch (IntegrationException ex) {
    return PaymentResult.declined();
}
~~~

là nguy hiểm nếu ex thực ra là DNS timeout, HTTP 503 hoặc JSON parse failure. Payment decline là kết quả nghiệp vụ; payment status **unknown** vì timeout sau khi gửi POST có thể yêu cầu reconciliation, không thể báo decline.

### 14.3. Public API mapping là boundary thứ hai

Nếu ứng dụng của mình cung cấp REST API cho caller, có thể ánh xạ internal failure sang response contract riêng:

| Internal application failure | Public HTTP response có thể chọn | Lưu ý |
| --- | --- | --- |
| INVALID_ADDRESS | 400/422 | Caller có thể sửa input. |
| PAYMENT_REJECTED | 409/422 tùy API contract | Không tiết lộ issuer/provider internals. |
| INVENTORY_CONFLICT | 409 | Có thể trả trạng thái resource an toàn. |
| UPSTREAM_RATE_LIMITED | 503 hoặc 429 tùy quota thuộc ai | Không giả vờ caller trực tiếp vượt quota của provider. |
| UPSTREAM_UNAVAILABLE | 503 | Có thể kèm retry guidance phù hợp. |
| UPSTREAM_TIMEOUT | 504 trong gateway-style API hoặc 503 theo contract | Giữ trace/correlation ID. |
| INTEGRATION_CONFIGURATION_ERROR | 500 | Đây là lỗi vận hành của service, không đổ cho caller. |

Đây là **quyết định API design**, không phải một bảng chuyển status bắt buộc. Đừng phản chiếu status upstream trực tiếp ra public caller nếu làm lộ topology, provider codes, credential details hoặc khiến caller hiểu nhầm lỗi thuộc request của họ.

### 14.4. RFC 9457 ở public boundary

Public API có thể dùng Problem Details:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/upstream-unavailable",
  "title": "A dependent service is temporarily unavailable",
  "status": 503,
  "detail": "The operation could not be completed at this time",
  "code": "DEPENDENCY_UNAVAILABLE",
  "traceId": "trace-example"
}
~~~

Không expose raw vendor message, stack trace, hostnames nội bộ, token, provider request body hoặc raw provider request ID nếu không có lý do. Có thể giữ provider request ID trong log nội bộ để support đối chiếu.

## 15. Retry, idempotency và trạng thái nghiệp vụ không xác định

Mapping lỗi là đầu vào cho retry policy; **nó không được tự quyết định retry chỉ từ category**. Cùng một UPSTREAM_UNAVAILABLE có thể đến từ GET replay-safe hoặc POST có side effect chưa biết kết quả.

### 15.1. Ma trận retry theo operation

| Operation | Failure | Quyết định khởi điểm |
| --- | --- | --- |
| GET order | 503/504, connect reset | Retry bounded với backoff nếu deadline còn. |
| GET inventory | 429 + Retry-After | Chờ theo quota, retry nếu budget còn. |
| GET customer | 401 invalid token | Refresh credential một lần, thử lại nếu token audience đúng. |
| GET customer | 403 insufficient scope | Không retry cùng credential; sửa quyền. |
| POST reserve | 503 sau khi request gửi | Reconcile reservation hoặc dùng idempotency key đã được provider hỗ trợ. |
| POST charge | Timeout/connection reset | Trạng thái payment có thể UNKNOWN; query trạng thái trước khi charge lại. |
| POST create shipment | 409 duplicate reference | Kiểm tra existing shipment; không retry tạo mới vô hạn. |
| PATCH update | 412 ETag mismatch | Re-read resource và giải quyết version conflict. |
| Any method | Invalid cursor / malformed body | Không retry cùng input. |
| Any method | TLS certificate invalid | Sửa trust/config; không retry và không trust-all. |

### 15.2. Timeout không chứng minh server chưa thực hiện side effect

~~~text
Client -> POST /charges
Provider -> ghi nhận charge
Provider -> response 201 bị mất trên mạng
Client -> timeout
~~~

Client không biết charge đã thành công hay chưa. Nếu map TIMEOUT thành PAYMENT_REJECTED rồi gửi lại một POST mới, khách hàng có thể bị charge hai lần. Cần:

- Provider hỗ trợ **idempotency key** và cam kết semantics rõ ràng.
- Gửi lại cùng key cho cùng logical operation, không sinh key mới khi retry.
- Có endpoint query trạng thái theo merchant reference/payment ID.
- Biểu diễn trạng thái **PENDING/UNKNOWN** và reconciliation khi không thể kết luận.
- Có timeout/attempt budget, không retry mãi.

### 15.3. Retry chỉ khi request có thể replay

Một request body từ InputStream có thể chỉ đọc được một lần. Dù method GET/POST có thể retry theo policy, body publisher phải replayable hoặc được tạo mới từ durable command. Không retry body stream đã tiêu thụ một phần. Với multipart/file upload, cần resumable upload protocol hoặc checkpoint của provider.

### 15.4. Refresh token chỉ cho authentication failure phù hợp

Một HTTP 401 có thể báo invalid/expired token; chỉ refresh khi:

1. Error challenge/provider code cho biết token hết hạn/invalid có thể refresh.
2. Token provider dùng đúng client registration, audience và scope.
3. Chỉ thực hiện một số lần refresh giới hạn để tránh vòng lặp.
4. Operation có thể được gửi lại an toàn sau refresh.

**403 insufficient_scope** thường không được giải quyết bằng refresh cùng quyền. **401 invalid_client** có thể là cấu hình client credentials sai, không phải user access token hết hạn. Mapping cần phân biệt code.

### 15.5. Retry-After phải nằm trong deadline

Nếu Retry-After đề nghị 120 giây nhưng overall operation còn 5 giây, không chờ 120 giây rồi vượt SLA. Trả failure có retry disposition phù hợp, hoặc defer job sang scheduler/queue nếu nghiệp vụ hỗ trợ. Không sleep trên Netty event loop; dùng scheduler/delayed queue phù hợp.

## 16. Circuit breaker, bulkhead và metrics cần dựa trên classification

Circuit breaker bảo vệ hệ thống khỏi upstream lỗi kéo dài; nó không phải công cụ xử lý mọi provider error.

### 16.1. Những lỗi thường nên tính là dependency failure

| Failure | Có tính là upstream availability failure? | Lý do |
| --- | --- | --- |
| DNS/connect failure | Thường có | Không thiết lập được dependency. |
| TLS handshake/certificate failure | Thường có, nhưng phân loại cấu hình riêng | Có thể lỗi trust/config cố định. |
| Connect/response timeout | Có | Dependency không đáp ứng đúng SLA. |
| HTTP 502/503/504 | Thường có | Gateway/dependency unavailable. |
| HTTP 500 | Tùy provider/policy | Có thể transient hoặc bug. |
| HTTP 429 | Thường theo rate limiter/quota; tùy breaker policy | Dependency còn sống nhưng giới hạn tải. |
| HTTP 400/422 validation | Thường không | Không phản ánh availability. |
| HTTP 401/403 | Thường không tính availability | Authentication/configuration path riêng. |
| HTTP 404 business resource | Không | Resource không có không có nghĩa service down. |
| HTTP 409 business conflict | Không | Business state conflict. |
| Invalid JSON/schema | Có thể tính contract failure riêng | Dependency không tuân protocol. |
| Caller cancellation | Không | Caller chủ động hủy. |

### 16.2. Không mở circuit vì mọi IntegrationException

Nếu CircuitBreaker ghi nhận tất cả IntegrationException là failure, một chiến dịch thanh toán bị declined hàng loạt có thể mở circuit payment provider dù hạ tầng đang hoạt động bình thường. Tách **recordException/ignoreException** theo category, upstream và operation. Tương tự, không bỏ qua mọi 5xx nếu provider code cho thấy outage thực sự.

### 16.3. Bulkhead và rate limiter

Một provider có quota thấp không nên chiếm hết worker threads/connection pool của mọi integrations. Có thể dùng:

- Per-upstream connection pool/connection limits.
- Bulkhead giới hạn concurrent calls.
- Rate limiter theo API key/tenant/account.
- Bounded queue và rejection policy rõ ràng.
- Retry budget chia sẻ để tránh retry storm.

HTTP/2 multiplexing không làm biến mất quota và server stream limits. Error mapping nên cho biết **RATE_LIMITED** để rate limiter/metrics phản ứng đúng, không coi nó như JSON parser error.

### 16.4. Metrics nên theo dõi

~~~text
integration.requests{upstream="payment",operation="charge"}
integration.failures{category="BUSINESS_REJECTED",code="PAYMENT_REJECTED"}
integration.unknown_vendor_codes{upstream="inventory"}
integration.protocol_mismatches{upstream="shipping"}
integration.retries{reason="UPSTREAM_UNAVAILABLE"}
integration.retry_after_seconds
integration.circuit_breaker.state
~~~

Đây là **mô hình tên metrics**, không phải metrics mặc định của Spring. Labels nên low-cardinality: upstream, operation template, category, stable application code, status family. Không dùng vendor request ID, raw vendor code có thể vô hạn, customer ID, error message hoặc full URL làm label.

### 16.5. Log có cấu trúc

Nên có:

~~~json
{
  "event": "upstream_failure",
  "upstream": "payment",
  "operation": "charge",
  "applicationCode": "PAYMENT_REJECTED",
  "category": "BUSINESS_REJECTED",
  "httpStatus": 422,
  "vendorCode": "PAYMENT_DECLINED",
  "providerRequestId": "req-example",
  "retryDisposition": "NEVER",
  "traceId": "trace-example"
}
~~~

Không log raw response body, Authorization, cookies, payment data hoặc full error detail. **providerRequestId** cũng có thể nhạy cảm theo chính sách tổ chức; giữ retention/access phù hợp. Sanitize CR/LF/control characters để chống log injection.

### 16.6. Alert cho drift của provider contract

Các dấu hiệu:

- Tăng unknown vendor codes sau provider release.
- HTTP 200 nhưng body-level failure tăng bất thường.
- HTTP status không khớp code/status body.
- Content-Type đổi từ application/problem+json sang HTML.
- Tỷ lệ error payload parse failure tăng.
- Retry-After malformed hoặc vượt giới hạn thường xuyên.
- Request ID/header correlation bị thiếu.

Đây có thể là **contract drift** dù provider vẫn trả 2xx/4xx. Alert theo tỷ lệ và upstream version, không chờ tới khi mọi request thất bại.

## 17. Kiểm thử error mapping bằng unit tests và HTTP test server

Một test chỉ kiểm tra status 422 đã ném exception là chưa đủ. Cần xác minh **category, application code, vendor code, actual HTTP status, retry disposition và safe message** đúng; unknown code/schema mới cũng không được làm client crash.

### 17.1. JUnit 5: known, unknown và mismatched code

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;

class InventoryErrorMapperTest {
    private InventoryErrorMapper mapper() {
        Map<String, VendorMappingRule> rules = Map.of(
                "STOCK_RESERVED",
                new VendorMappingRule(
                        FailureCategory.CONFLICT,
                        "INVENTORY_CONFLICT",
                        RetryDisposition.NEVER,
                        "Sản phẩm đang được giữ chỗ.",
                        Set.of(409)),
                "WAREHOUSE_BUSY",
                new VendorMappingRule(
                        FailureCategory.UPSTREAM_UNAVAILABLE,
                        "INVENTORY_TEMPORARILY_UNAVAILABLE",
                        RetryDisposition.AFTER_BACKOFF_IF_REPLAY_SAFE,
                        "Dịch vụ kho hàng đang bận.",
                        Set.of(503)));
        return new InventoryErrorMapper(rules);
    }

    @Test
    void mapsKnownVendorCodeWithoutLosingHttpStatus() {
        IntegrationFailure failure = mapper().map(
                409,
                new InventoryErrorPayload(
                        "STOCK_RESERVED", "vendor wording", "req-123"),
                null);
        assertEquals(FailureCategory.CONFLICT, failure.category());
        assertEquals("INVENTORY_CONFLICT", failure.applicationCode());
        assertEquals(409, failure.httpStatus());
        assertEquals("STOCK_RESERVED", failure.vendorCode());
        assertEquals("req-123", failure.providerRequestId());
        assertEquals(RetryDisposition.NEVER,
                failure.retryDisposition());
    }

    @Test
    void unknownCodeFallsBackAndPreservesOriginalCode() {
        IntegrationFailure failure = mapper().map(
                422,
                new InventoryErrorPayload(
                        "NEW_PROVIDER_CODE", "new wording", "req-456"),
                null);
        assertEquals(FailureCategory.UNKNOWN_UPSTREAM,
                failure.category());
        assertEquals("UPSTREAM_UNKNOWN_ERROR",
                failure.applicationCode());
        assertEquals("NEW_PROVIDER_CODE", failure.vendorCode());
        assertEquals(422, failure.httpStatus());
    }

    @Test
    void knownCodeOnWrongStatusIsProtocolMismatch() {
        IntegrationFailure failure = mapper().map(
                503,
                new InventoryErrorPayload(
                        "STOCK_RESERVED", "reserved", "req-789"),
                null);
        assertEquals(FailureCategory.PROTOCOL_ERROR,
                failure.category());
        assertEquals("UPSTREAM_ERROR_CONTRACT_MISMATCH",
                failure.applicationCode());
        assertEquals(503, failure.httpStatus());
        assertEquals("STOCK_RESERVED", failure.vendorCode());
    }
}
~~~

### 17.2. Test Retry-After delta, date và malformed

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class RetryAfterParserTest {
    private final Clock clock = Clock.fixed(
            Instant.parse("2026-12-11T04:00:00Z"),
            ZoneOffset.UTC);

    @Test
    void parsesAndCapsDeltaSeconds() {
        assertEquals(Duration.ofSeconds(8),
                RetryAfterParser.parse(
                        "8", clock, Duration.ofMinutes(1))
                        .orElseThrow());
        assertEquals(Duration.ofSeconds(60),
                RetryAfterParser.parse(
                        "600", clock, Duration.ofSeconds(60))
                        .orElseThrow());
    }

    @Test
    void parsesHttpDateAndRejectsInvalidValue() {
        assertEquals(Duration.ofSeconds(10),
                RetryAfterParser.parse(
                        "Fri, 11 Dec 2026 04:00:10 GMT",
                        clock, Duration.ofMinutes(1))
                        .orElseThrow());
        assertTrue(RetryAfterParser.parse(
                "tomorrow", clock, Duration.ofMinutes(1)).isEmpty());
    }
}
~~~

Test dùng **Clock.fixed** để không phụ thuộc giờ chạy. Với parser production, cần test timezone/date parsing, past dates, overflow và clamp maximum.

### 17.3. MockWebServer: kiểm tra HTTP status và vendor body

~~~java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class InventoryErrorHttpTest {
    @Test
    void mapsProviderErrorReceivedOverHttp() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(409)
                    .setHeader("Content-Type", "application/json")
                    .setBody("{\"code\":\"STOCK_RESERVED\","
                            + "\"message\":\"reserved\","
                            + "\"requestId\":\"req-123\"}"));

            HttpClient client = HttpClient.newBuilder().build();
            HttpRequest request = HttpRequest.newBuilder(
                            server.url("/reserve").uri())
                    .header("Authorization", "Bearer synthetic-token")
                    .POST(HttpRequest.BodyPublishers.noBody())
                    .build();
            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            assertEquals(409, response.statusCode());
            InventoryErrorPayload payload = new ObjectMapper()
                    .readValue(response.body(),
                            InventoryErrorPayload.class);
            Map<String, VendorMappingRule> rules = Map.of(
                    "STOCK_RESERVED",
                    new VendorMappingRule(
                            FailureCategory.CONFLICT,
                            "INVENTORY_CONFLICT",
                            RetryDisposition.NEVER,
                            "Sản phẩm đang được giữ chỗ.",
                            Set.of(409)));
            IntegrationFailure failure =
                    new InventoryErrorMapper(rules).map(
                            response.statusCode(), payload, null);

            assertEquals("INVENTORY_CONFLICT",
                    failure.applicationCode());
            assertEquals(409, failure.httpStatus());
            RecordedRequest recorded =
                    server.takeRequest(2, TimeUnit.SECONDS);
            assertNotNull(recorded);
            assertEquals("Bearer synthetic-token",
                    recorded.getHeader("Authorization"));
        } finally {
            server.shutdown();
        }
    }
}
~~~

Ví dụ dùng **BodyHandlers.ofString()** và body nhỏ do test tự tạo. Đây không phải pattern đọc error body không giới hạn ở production. Test xác nhận response wire có HTTP 409 và vendor code được map đúng; các tests khác phải kiểm tra malformed/oversized body, headers và cleanup.

### 17.4. Test 200 body-level failure khác 409

Fixture:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":false,"error":{"code":"ADDRESS_INVALID"}}
~~~

Assert adapter không trả success DTO, tạo application failure theo **body-level error contract**, giữ **actual HTTP status=200** trong diagnostic metadata và không coi mọi response 200 có field error optional là lỗi.

### 17.5. Test schema evolution và unknown codes

Tạo fixture version mới có fields chưa biết, message đổi ngôn ngữ hoặc provider thêm error code. Client nên:

- Bỏ qua unknown fields nếu contract cho phép.
- Không crash chỉ vì vendor code mới.
- Phát unknown-code metric.
- Không retry code mới khi semantics chưa biết.
- Giữ actual status và safe fallback.

### 17.6. Test không rò dữ liệu

Assert logs/traces/API errors không chứa Authorization Bearer token/API key, password, payment data, full customer address, raw response body/stack trace hoặc untrusted message có CR/LF chưa sanitize. Dùng **synthetic values** và capture test logs; không dán production payload vào fixtures.

## 18. Quản lý contract versions và mapping table theo provider

Mapping code là một phần của **provider contract**. Khi API version thay đổi, semantics có thể đổi dù tên code giữ nguyên; ngược lại, cùng một code có thể bị provider tái sử dụng với ý nghĩa khác trong version mới.

### 18.1. Phân biệt provider, API version và operation

Không nên có một global Map:

~~~text
ERROR_CODE -> APPLICATION_ERROR
~~~

vì code **INVALID_STATE** ở payment có thể khác inventory. Khóa mapping nên được xác định theo:

~~~text
provider = payment-provider
apiVersion = v2
operation = createCharge
vendorCode = PAYMENT_DECLINED
expectedHttpStatus = 422
~~~

Không phải provider nào cũng cần mapping theo operation; chỉ thêm chiều này khi contract có semantics khác nhau. Tránh làm một registry phức tạp nếu code table thực tế chỉ khác theo provider/version.

### 18.2. Versioned adapter

Một cách tổ chức:

~~~text
integration/
  inventory/
    v1/
      InventoryV1Client
      InventoryV1ErrorDecoder
      InventoryV1ErrorMappings
    v2/
      InventoryV2Client
      InventoryV2ErrorDecoder
      InventoryV2ErrorMappings
  payment/
    v1/
      PaymentV1ErrorDecoder
      PaymentV1ErrorMappings
application/
  IntegrationFailure
  FailureCategory
  RetryDisposition
~~~

Đây là ví dụ package layout. Application model ổn định; provider adapters có thể thay đổi độc lập. Không nhất thiết tạo package version nếu provider không version schema, nhưng cần nơi ghi rõ mapping thuộc contract nào.

### 18.3. Đừng đổi nghĩa application code âm thầm

Nếu code cũ **PAYMENT_REJECTED** trước đây có nghĩa issuer từ chối, còn provider version mới dùng cùng vendor code cho risk review pending, không map vào cùng hành động decline mà không xem xét. Có thể cần application code mới như **PAYMENT_REVIEW_REQUIRED** hoặc **PAYMENT_STATUS_UNKNOWN**. Stable code không có nghĩa là bất biến bất chấp semantics; nó phải được version/change-controlled.

### 18.4. Mapping table là executable documentation

Với mỗi vendor code được hỗ trợ, ghi:

| Trường | Câu hỏi |
| --- | --- |
| **Vendor code** | Chuỗi chính xác, case sensitivity? |
| **HTTP statuses** | Status nào được phép đi cùng code? |
| **Operation** | Endpoint/operation nào phát code? |
| **Meaning** | Provider định nghĩa chính thức điều gì? |
| **Application code/category** | Hệ thống nội bộ hiểu nó ra sao? |
| **Retry disposition** | Never, refresh, backoff hay reconcile? |
| **Side effect** | Request có thể đã thay đổi state không? |
| **User-safe message** | Có thể hiển thị điều gì? |
| **Support context** | Request ID/reference nào để tra cứu? |
| **Contract version** | Mapping áp dụng với API/schema version nào? |

Một bảng mapping được review/test giúp tránh code branch rải rác trong service.

### 18.5. Dynamic mapping configuration có rủi ro

External configuration có thể giúp thay mapping không cần deploy, nhưng:

- Chỉ cho phép map sang **application codes/category/retry dispositions đã allowlist**.
- Không cho config biến mọi code thành retryable.
- Version, audit và review changes.
- Validate expected HTTP statuses và provider/operation scope.
- Rollback nhanh nếu mapping gây lỗi nghiệp vụ.
- Không tải mapping không xác thực từ provider response.

Đặc biệt, **retry policy là control plane quan trọng**: một config sai có thể tạo retry storm hoặc charge trùng. Dynamic mapping cần security/change governance.

### 18.6. Provider schema changes cần contract tests

Giữ fixtures nhỏ, không chứa production PII:

~~~text
fixtures/
  inventory/
    v1/
      stock-reserved-409.json
      warehouse-busy-503.json
      unknown-code-422.json
  payment/
    v2/
      payment-declined-422.json
      invalid-token-401.json
      malformed-error.json
~~~

Tên file chỉ là ví dụ. Contract test xác nhận decoder và mapping table hiểu đúng fixtures; khi provider phát version mới, thêm fixture trước khi release adapter.

## 19. Các tình huống tích hợp điển hình

### 19.1. Inventory 409 là business conflict, không phải dependency outage

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json

{"code":"STOCK_RESERVED","requestId":"inv-123"}
~~~

Ứng dụng map thành **INVENTORY_CONFLICT**, category **CONFLICT**, retry disposition **NEVER**. Use case có thể hiển thị “Sản phẩm đang được giữ chỗ” hoặc refresh availability. Circuit breaker thường không tính lỗi business này là provider unavailable.

### 19.2. Payment 422 không đồng nghĩa mọi request input sai

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{"type":"...","title":"Payment declined","status":422,
 "code":"PAYMENT_DECLINED","reason":"issuer_rejected"}
~~~

Map **PAYMENT_REJECTED** nếu contract xác nhận đây là từ chối thanh toán. Không hiển thị raw issuer details cho người dùng nếu policy không cho; có thể gợi ý dùng phương thức thanh toán khác. Không retry cùng charge payload tự động.

### 19.3. Payment timeout sau POST có trạng thái UNKNOWN

~~~text
POST /charges sent
Connection reset before response
~~~

Không có HTTP status. Map **TIMEOUT/TRANSPORT_FAILURE** với application code **PAYMENT_RESULT_UNKNOWN**, disposition **RECONCILE_BEFORE_RETRY**. Query provider bằng idempotency key/merchant reference; không gửi một charge mới với key mới.

### 19.4. 401 token expired và 403 insufficient scope

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
~~~

Có thể map **UPSTREAM_CREDENTIAL_INVALID** và thử refresh token một lần theo token provider. Nhưng:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{"code":"INSUFFICIENT_SCOPE"}
~~~

map **UPSTREAM_ACCESS_DENIED**, thường cần thay đổi registration/role/scope. Refresh cùng credential không giải quyết.

### 19.5. 429 quota và nhiều workers

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/json

{"code":"ACCOUNT_QUOTA_EXCEEDED"}
~~~

Không để mỗi worker ngủ 30 giây rồi đồng loạt thức dậy tạo burst mới. Shared rate limiter/quota coordinator, jitter phù hợp và retry budget giúp tránh synchronized retries. Nếu quota thuộc API key/account chung, per-thread limiter không đủ.

### 19.6. 503 maintenance và status code trong body không khớp

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 60

{"status":422,"code":"INVALID_INPUT"}
~~~

Actual HTTP status là 503 nhưng body tuyên bố 422. Adapter nên đánh dấu **UPSTREAM_ERROR_CONTRACT_MISMATCH**, giữ cả hai values trong diagnostic, không tự map thành validation rồi trả caller 400. Cần xem provider/gateway version và alert contract drift.

### 19.7. API trả 200 với business error envelope

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":false,"error":{"code":"ADDRESS_INVALID"}}
~~~

Nếu contract chính thức quy định envelope này, map **INVALID_ADDRESS** với **httpStatus=200** và ghi nhận body-level error source. Nếu API không có quy tắc như vậy, response có thể là malformed success payload; không suy từ tên error.

### 19.8. Gateway trả HTML 502

~~~http
HTTP/1.1 502 Bad Gateway
Content-Type: text/html

<html><body>proxy upstream connection failed</body></html>
~~~

Không cố deserialize thành provider JSON error. Map **UPSTREAM_UNAVAILABLE** hoặc **GATEWAY_FAILURE**, giữ status 502 và media type, không expose HTML proxy internals. Đây có thể là gateway không kết nối được origin; cần observability ở cả proxy layer.

### 19.9. Provider thêm vendor code mới

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json

{"code":"PAYMENT_REVIEW_PENDING","requestId":"pay-789"}
~~~

Nếu code chưa biết, map **UPSTREAM_UNKNOWN_ERROR** (hoặc category fallback phù hợp), retry **NEVER/MANUAL** mặc định, metric unknown code và support alert. Sau khi hiểu semantics, bổ sung mapping/version. Không tự suy “pending” nghĩa là retry charge.

### 19.10. Provider trả lỗi JSON nhưng body quá lớn

Một gateway lỗi có thể trả HTML stack trace nhiều MB. Client phải dừng đọc ở **error body byte limit**, đóng stream, giữ HTTP status và báo payload-too-large/protocol error. Không đưa toàn bộ payload vào IntegrationException hoặc logs để debug.

## 20. Những anti-pattern khi ánh xạ lỗi

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| **Một enum chứa mọi vendor codes** trong domain | Domain phụ thuộc provider và schema version. | Provider adapter map về application taxonomy. |
| **Một UNKNOWN_ERROR cho mọi failure** | Mất khác biệt auth, conflict, rate limit, timeout. | Taxonomy có category và application code rõ. |
| **Chỉ map theo HTTP status** | Không phân biệt STOCK_RESERVED với code khác cùng 409. | Kết hợp status và provider code theo contract. |
| **Chỉ tin vendor code, bỏ status** | 503 có thể bị biến thành business rejection. | Giữ actual status và kiểm tra compatibility. |
| **Dùng message text làm key** | Ngôn ngữ/wording thay đổi làm mapping vỡ. | Dùng machine-readable code/version. |
| **Map mọi 422 thành caller validation** | Upstream integration defect bị đổ cho caller. | Chỉ map khi code/contract xác nhận. |
| **Map mọi 5xx thành retryable** | Retry storm hoặc lặp side effects. | Retry theo operation, code, idempotency và budget. |
| **Map timeout thành business decline** | Payment/order có thể đã được xử lý. | Trạng thái UNKNOWN + reconcile. |
| **Retry POST chỉ vì status 503** | Duplicate charge/reservation. | Idempotency key/provider status query. |
| **Retry mọi 401 vô hạn** | Credential refresh loop. | Refresh hữu hạn, audience/scope đúng. |
| **Refresh token cho 403 insufficient_scope** | Không sửa được quyền và tạo tải thừa. | Phân loại authorization/configuration. |
| **Bỏ qua Retry-After** | Vượt quota hoặc synchronized retries. | Parse, clamp, deadline và shared limiter. |
| **Retry-After vượt deadline vẫn sleep** | Request/job treo quá SLA. | Chặn theo remaining budget hoặc defer job. |
| **Parse mọi body như JSON** | HTML proxy page làm decoder crash/mất status. | Chọn decoder theo Content-Type. |
| **Đọc error body không giới hạn** | Heap exhaustion/DoS. | Bounded byte/decompression limits. |
| **Parse lỗi làm mất HTTP status gốc** | Không phân biệt 503 với malformed payload. | Giữ status và parse failure riêng. |
| **Nối header fields sai cách** | Parser hiểu sai Link/Set-Cookie/error metadata. | Dùng HTTP headers APIs/parser phù hợp. |
| **Serialize toàn bộ vendor payload vào error object** | PII/token/stack trace bị lan truyền. | Chỉ giữ allowlisted fields đã sanitize. |
| **Expose raw vendor message cho public API** | Lộ internal details/PII và tạo contract bất ổn. | Safe application message + trace ID. |
| **Bỏ vendor code gốc** | Support không đối chiếu được provider logs. | Giữ metadata nội bộ đã giới hạn. |
| **Log Authorization và raw body để debug** | Lộ credentials và dữ liệu khách hàng. | Redaction, synthetic fixtures và access controls. |
| **Unknown code mặc định retry** | Code mới có thể là terminal business rejection. | Fallback conservative, alert và review. |
| **Unknown code mặc định success** | Mất giao dịch/lỗi bị che giấu. | Unknown upstream/protocol failure. |
| **Một global mapper cho mọi provider** | Code trùng tên có semantics khác. | Scope theo provider/version/operation. |
| **Mapping config thay đổi không audit** | Một thay đổi có thể bật retry vô hạn. | Versioned, reviewed, validated mapping. |
| **Circuit breaker ghi mọi exception là failure** | Business declines mở circuit giả. | Record availability/technical failures có chọn lọc. |
| **Catch Exception rồi return null/empty** | Caller không biết kết quả partial/failure. | Typed failure và status rõ. |
| **Trả nguyên upstream HTTP status cho caller** | Rò provider topology và sai trách nhiệm API. | Map tại public boundary theo contract. |
| **HTTP 200 luôn là business success** | Body-level error envelope bị bỏ qua. | Parse envelope chỉ khi contract quy định. |
| **HTTP 200 có field error luôn là failure** | Warnings/partial-result schemas bị hiểu sai. | Theo schema/version cụ thể. |
| **Mọi IntegrationException mở circuit breaker** | 409/422 business errors làm dependency bị đánh dấu down. | Category-aware breaker policy. |
| **Dùng vendor request ID làm metric label** | Cardinality bùng nổ. | Log field có retention; metric low-cardinality. |
| **Dùng vendor code làm public API code** | Public contract phụ thuộc provider. | Stable application error codes. |

### 20.1. Cách kiểm tra một mapping đáng ngờ

Với mỗi mapping, hỏi:

1. Có tài liệu/fixture provider xác nhận code và status không?
2. Code có chỉ xuất hiện ở operation/version này không?
3. Caller/application cần hành vi nào?
4. Có side effect đã xảy ra trước khi response lỗi không?
5. Retry disposition có phù hợp method, idempotency và deadline không?
6. Có giữ actual status/vendor code/request ID để chẩn đoán không?
7. Safe message có thể expose cho user/caller không?
8. Unknown code/schema mới sẽ fallback thế nào?

Nếu chưa biết semantics, mapping conservative **UNKNOWN/PROTOCOL_ERROR + no automatic retry** thường an toàn hơn tự đoán.

## 21. Checklist triển khai và câu hỏi tự kiểm tra

### 21.1. Checklist production

1. **Định nghĩa application error taxonomy** độc lập với vendor naming.
2. **Tách transport, HTTP protocol, provider contract và domain failures.**
3. **Giữ actual HTTP status** kể cả khi body chứa declared status khác.
4. **Tạo DTO/decoder riêng theo provider và schema version** khi cấu trúc khác nhau.
5. **Đọc Content-Type trước khi parse**; không parse HTML/text thành JSON mặc định.
6. **Giới hạn error body bytes, decompressed bytes, nesting và field lengths.**
7. **Ưu tiên machine-readable vendor codes**, không dùng message làm mapping key.
8. **Ràng buộc mapping với provider/version/operation và expected HTTP statuses.**
9. **Giữ unknown vendor code đã sanitize** và phát telemetry.
10. **Fallback conservative**, không tự retry unknown codes.
11. **Phân biệt lỗi HTTP non-2xx với business error envelope trong 2xx** theo contract.
12. **Kiểm tra status/body consistency** và phát hiện contract mismatch.
13. **Có application code, category, retry disposition và safe message ổn định.**
14. **Giữ vendor code/request ID/cause** ở diagnostic context có quyền truy cập hạn chế.
15. **Không đưa raw body, token, PII hoặc stack trace vào public error.**
16. **Parse Retry-After** theo delta-seconds/HTTP-date, clamp và xét remaining deadline.
17. **Retry theo method, replayable body, idempotency, provider contract và attempt budget.**
18. **Xử lý 401 refresh hữu hạn**, phân biệt invalid token với invalid client và insufficient scope.
19. **Reconcile side effects** khi POST timeout/response bị mất; không biến UNKNOWN thành decline.
20. **Chỉ tính technical availability failures** vào circuit breaker theo policy.
21. **Dùng rate limiter/bulkhead theo upstream/account quota.**
22. **Map public API errors tại boundary riêng**, không phản chiếu vendor status/code mù quáng.
23. **Có contract fixtures** cho known, unknown, malformed và new provider codes.
24. **Unit test mapping table** gồm status mismatch và retry disposition.
25. **HTTP integration test** bằng MockWebServer/WireMock với actual headers/status/body.
26. **Test HTTP 2xx body-level error** và HTML login/proxy responses.
27. **Test oversized/malformed body**, đảm bảo status gốc không mất và stream được cleanup.
28. **Test log redaction** cho token, PII, raw message và provider IDs.
29. **Monitor unknown code, schema drift, status mismatch và parse failure.**
30. **Version/review mapping changes** như một phần API contract release.

### 21.2. Decision tree ánh xạ lỗi

~~~mermaid
flowchart TD
    A["HTTP client operation"] --> B{"Có HTTP response?"}
    B -->|Không| C["Classify transport / timeout / cancellation"]
    B -->|Có| D{"3xx redirect?"}
    D -->|Có| E["Apply redirect policy; không map business error"]
    D -->|Không| F["Read actual status + Content-Type"]
    F --> G{"Contract defines 2xx error envelope?"}
    G -->|Có| H["Inspect envelope success/error"]
    G -->|Không| I{"HTTP status is error?"}
    H --> J["Decode provider code"]
    I -->|Không| K["Decode success schema"]
    I -->|Có| J
    J --> L{"Known code and compatible status?"}
    L -->|Có| M["Map stable application failure"]
    L -->|Không| N["Unknown/protocol fallback + diagnostics"]
    M --> O["Apply retry/idempotency policy"]
    N --> O
    C --> O
    E --> O
    K --> P["Return domain result"]
    O --> Q["Caller/use case handles outcome"]
~~~

### 21.3. Câu hỏi tự kiểm tra

1. Vì sao DNS failure không nên được lưu như HTTP 500?
2. HTTP 422 và vendor code PAYMENT_DECLINED bổ sung cho nhau thế nào?
3. Khi actual HTTP status 503 nhưng body status=422, nên giữ giá trị nào và vì sao?
4. Vì sao không dùng vendor message text làm mapping key?
5. Khi nào unknown vendor code nên thành UNKNOWN_UPSTREAM thay vì retry?
6. Error category khác application error code ở điểm nào?
7. Vì sao retry disposition cần nhiều trạng thái hơn boolean retryable?
8. Một POST payment timeout có chứng minh payment chưa được thực hiện không?
9. Idempotency key cần do ai hỗ trợ và phải giữ ổn định qua retry thế nào?
10. 401 invalid_token khác 403 insufficient_scope ra sao?
11. Retry-After có thể có những dạng nào? Vì sao cần clamp theo deadline?
12. Vì sao error body phải có byte limit và Content-Type check?
13. Nếu JSON error parse thất bại, làm sao giữ HTTP status ban đầu?
14. Khi nào 200 response body có thể được xem là business failure?
15. Vì sao một global mapper cho tất cả vendors dễ gây lỗi?
16. Provider thêm code mới, client cũ nên xử lý và cảnh báo thế nào?
17. Tại sao circuit breaker không nên tính mọi 409/422 là dependency unavailable?
18. Những dữ liệu nào không nên xuất hiện trong public error message hoặc metrics labels?
19. RestClient onStatus và WebClient exchangeToMono khác nhau thế nào về cách xử lý error body?
20. Làm thế nào kiểm thử unknown code không bị map nhầm thành success?
21. Vì sao error body HTML của gateway không nên deserialize như vendor JSON?
22. Một status handler có đủ xử lý 2xx error envelope không?
23. Khi nào cần reconcile trước khi retry?
24. Public API nên phản ánh upstream HTTP status nguyên trạng hay application error contract?
25. Một mapping rule cần lưu những thông tin nào để review và version control?

**Kết luận:** **Mã lỗi của nhà cung cấp là tín hiệu đầu vào, không phải mô hình lỗi của ứng dụng.** HTTP client đáng tin cậy cần giữ riêng transport outcome, actual HTTP status, provider error code và domain meaning; ánh xạ chúng bằng adapter/versioned contract sang **application category/code ổn định**. Retry phải dựa trên idempotency, replayability, credential flow, Retry-After và deadline, không chỉ dựa vào 4xx/5xx. Khi provider thay schema hoặc phát code chưa biết, fallback an toàn, giữ metadata đã sanitize và phát telemetry. Public API chỉ expose thông tin phù hợp với contract của ứng dụng; provider details được giữ trong diagnostic context có kiểm soát.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — status codes, methods, Retry-After và HTTP response semantics.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — application/problem+json và error representation.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — caching semantics liên quan response metadata.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750) — invalid token, Authorization và token disclosure.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585) — 429 Too Many Requests.
- [OWASP — Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html) — xử lý lỗi và tránh lộ thông tin nhạy cảm.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — log redaction, sanitization và security events.
- [Java SE 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — gửi requests và xử lý responses.
- [Java SE 21 — HttpResponse](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html) — status, headers, body và response URI.
- [Java SE 21 — HttpHeaders](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpHeaders.html) — đọc HTTP response headers.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient, status handlers và request factories.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — onStatus, exchangeToMono và reactive error handling.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — response timeout, connection behavior và transport errors.
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/) — error operators, cancellation, retry và backpressure.
- [Jackson Databind](https://github.com/FasterXML/jackson-databind) — JSON deserialization và schema evolution.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/) — kiểm thử HTTP status/header/body và provider error mapping.
