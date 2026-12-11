# Kiểm tra status lỗi, body rỗng và body không giải mã được

Một HTTP client gọi API đơn hàng và nhận **404 Not Found** cùng JSON mô tả lỗi; request khác nhận **204 No Content**; request thứ ba nhận **200 OK** nhưng body là chuỗi JSON bị cắt dở. Cả ba tình huống đều không thể xử lý bằng quy tắc đơn giản “có response là thành công” hoặc “không parse được JSON thì trả về null”. Nếu nhầm **404** thành dữ liệu không có, hệ thống che lỗi xác thực; nếu coi **204** là JSON lỗi, một thao tác xóa hợp lệ sẽ bị báo thất bại; nếu nuốt lỗi giải mã ở **200**, hệ thống có thể ghi dữ liệu trống vào database rồi đánh dấu đồng bộ hoàn tất.

**Kiểm thử HTTP client ở biên phản hồi** cần xác nhận đồng thời: status thực, headers và media type, sự hiện diện hoặc vắng mặt của body, khả năng đọc đầy đủ body, quá trình giải mã, schema/semantic validation và hành động tiếp theo của ứng dụng. Mỗi nhánh thất bại phải có **outcome quan sát được**, giữ đủ ngữ cảnh kỹ thuật, không rò thông tin nhạy cảm và không tự retry vô hạn.

Bài học thuộc chương **Kiểm thử client** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**: thiết kế HTTP client Java đáng tin cậy cho tích hợp dịch vụ, từ URI, header, phương thức và response đến authentication, timeout, retry, connection pool, observability và mô phỏng các mạng bất thường. Bài tập trung vào đúng ba nhóm biên **status lỗi, body rỗng và body không giải mã được**, với JDK HttpClient, Spring RestClient, WebClient và HTTP test server.

Sau bài học, bạn có thể:

1. Thiết kế test oracle phân biệt **HTTP failure**, **valid no-content**, **unexpected empty content**, **decode failure** và **transport failure**.
2. Kiểm tra chính xác các status **400/401/403/404/409/422/429/500/502/503/504**, kể cả Retry-After và error body.
3. Phân biệt **200 với zero bytes**, **JSON null**, **JSON object rỗng**, **JSON array rỗng**, **204**, **205**, **304** và response **HEAD**.
4. Tạo fixtures malformed JSON, unsupported Content-Type, wrong charset, truncated body, gzip bất thường và schema mismatch.
5. Viết JUnit 5 + MockWebServer tests quan sát **request thực**, status, body, cause chain và số attempts.
6. Xác minh cách xử lý lỗi khác nhau giữa **JDK HttpClient**, **Spring RestClient** và **Spring WebClient**.
7. Bảo đảm response body/connection resources được release cả khi decode hoặc mapping ném exception.
8. Kiểm thử cancellation, timeout, retry safety, giới hạn kích thước và ngăn tiết lộ credential/error payload.

> **Giả định:** Java 17+; ví dụ dùng JUnit Jupiter 5, OkHttp MockWebServer 4.x và Jackson databind 2.x. Ví dụ Spring dùng Spring Framework 6.x (RestClient từ Spring 6.1), WebClient/Reactor Netty và Reactor Test ở phần tương ứng. Domain/API paths, records và error codes là **giả định minh họa**, không phải cú pháp bắt buộc của HTTP. Các tests chạy trên loopback với credential giả; production phải có TLS/hostname verification và credential management riêng. Không chạy STEP 6 Content QA trong bước soạn bài.

## 1. Định nghĩa đúng những gì đang được kiểm thử

### 1.1. Một HTTP exchange có nhiều lớp kết quả

~~~mermaid
flowchart TD
    A["Tạo request"] --> B{"Gửi và nhận HTTP response?"}
    B -->|Không| C["Transport failure: DNS/TLS/connect/timeout/cancel"]
    B -->|Có| D["Đọc actual HTTP status + headers"]
    D --> E{"Status được contract chấp nhận?"}
    E -->|Không| F["HTTP error mapping + bounded error body"]
    E -->|Có| G{"Response có phải no-content hợp lệ?"}
    G -->|Có| H["No-content success hoặc cached handling"]
    G -->|Không| I["Đọc body đầy đủ có giới hạn"]
    I --> J{"Body có bytes hợp lệ?"}
    J -->|Không| K["Unexpected empty/truncated body"]
    J -->|Có| L["Content-Type, charset, JSON decode"]
    L --> M{"Schema/semantics hợp contract?"}
    M -->|Không| N["Decode/contract failure"]
    M -->|Có| O["Typed success result"]
~~~

Đây là logic kiểm thử, không phải một khẳng định “mọi API phải có JSON response”. Với endpoint nhị phân, file download, NDJSON, SSE hoặc HTTP HEAD, phần “giải mã” và điều kiện thành công có hình dạng khác.

### 1.2. Bốn trục quan sát độc lập

| Trục | Ví dụ | Test cần assert |
| --- | --- | --- |
| **Protocol status** | 200, 204, 404, 429, 503 | Status thực, không nhầm với body code. |
| **Body presence/completeness** | zero bytes, JSON null, EOF, truncation | Đúng điều kiện được phép có/không có dữ liệu. |
| **Representation/decode** | application/json, malformed JSON, invalid schema | Content type, decoder result, exception cause. |
| **Operational behavior** | retry, cancellation, release resources | Attempts, delay/deadline, không lộ token, cleanup. |

Một HTTP 200 có JSON đúng cú pháp nhưng thiếu trường **orderId** có thể là **contract failure**, không phải success. Một HTTP 503 có JSON lỗi hợp lệ vẫn là **HTTP failure**, không nên decode thành success DTO.

### 1.3. Phân loại outcome ổn định

| Outcome của ứng dụng | Khi nào sử dụng | Điều không được nhầm |
| --- | --- | --- |
| **SUCCESS_WITH_BODY** | Expected success status và DTO hợp lệ. | Không suy chỉ từ 2xx. |
| **SUCCESS_NO_CONTENT** | Endpoint contract cho phép không có representation. | Không đồng nghĩa 200 bị mất body. |
| **HTTP_ERROR** | Nhận HTTP response có status lỗi theo contract. | Không phải DNS timeout. |
| **UNEXPECTED_EMPTY_BODY** | Status/operation đòi body nhưng thực tế không có. | Không tự trả empty DTO/null. |
| **DECODE_ERROR** | Body hiện diện nhưng parse/media/schema không hợp lệ. | Không đổi thành HTTP 404. |
| **TRANSPORT_ERROR** | Không hoàn tất HTTP exchange do mạng/timeout/cancel. | Không tự giả định provider trả HTTP 500. |

Trong code, có thể dùng typed result, sealed hierarchy hoặc exceptions; điều quan trọng là **không mất category, HTTP status, cause và điều kiện retry**.

### 1.4. Cần đặt kỳ vọng theo từng endpoint

Giả sử contract của ứng dụng:

~~~text
GET    /v1/orders/{id}       -> 200 JSON Order; 404 JSON error
DELETE /v1/orders/{id}       -> 204 No Content khi xóa thành công
POST   /v1/orders            -> 201 JSON Order; 409 JSON conflict
HEAD   /v1/orders/{id}       -> 200/404 không có response body
GET    /v1/orders/stream     -> 200 NDJSON (có thể nhiều records)
~~~

Không dùng một quy tắc **mọi 2xx phải có JSON** cho tất cả endpoints. Với **GET /v1/orders/{id}**, 200 zero bytes là lỗi; với **DELETE** đã ký kết trả 204, zero bytes là bình thường. Kiểm thử phải phản ánh contract cụ thể, kể cả khi status nằm trong cùng class.

## 2. Status lỗi: kiểm tra trước khi giải mã success body

### 2.1. Đừng để JSON decoder quyết định status

Một provider có thể trả:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-not-found",
  "title": "Order not found",
  "status": 404
}
~~~

Nếu client luôn gọi **Order.class decoder** trước khi nhìn status, lỗi có thể biến thành Jackson mismatch, khiến ứng dụng không biết resource không tồn tại. Quy trình hợp lý:

1. Nhận actual HTTP status và headers.
2. Kiểm tra status có thuộc tập **thành công được endpoint cho phép** không.
3. Với non-success, đọc **error body có giới hạn**, dùng error decoder riêng khi contract cung cấp.
4. Tạo lỗi có kiểu rõ ràng, giữ status, safe vendor code và request ID nếu có.
5. Không chạy success DTO decoder cho HTML/problem JSON lỗi.

### 2.2. Status và error payload là hai dữ kiện khác nhau

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 3
Content-Type: application/json

{"code":"WAREHOUSE_UNAVAILABLE","message":"Temporarily busy"}
~~~

**503** là dữ kiện HTTP. **WAREHOUSE_UNAVAILABLE** là mã theo provider contract, có thể hỗ trợ ánh xạ. Nếu body không có hoặc không parse được, client vẫn phải giữ **503**. Nếu body ghi **status=200** nhưng actual HTTP là 503, đây là mismatch cần chẩn đoán.

### 2.3. Ma trận các status cần bao phủ

| Status | Ví dụ kết quả mong đợi | Điều cần tránh |
| --- | --- | --- |
| **400** | Request/validation problem theo contract. | Retry cùng payload không đổi vô hạn. |
| **401** | Authentication failure; có thể refresh token hữu hạn nếu đúng challenge. | Biến thành 404 hoặc refresh mọi 401. |
| **403** | Authorization failure; kiểm tra quyền/scope. | Retry cùng credential hoặc công khai chi tiết quyền. |
| **404** | Resource not found khi contract định nghĩa. | Mặc định 404 cho mọi API là empty List. |
| **409** | State/version conflict; giữ provider code. | Đánh dấu upstream outage. |
| **412** | If-Match/ETag precondition failed. | Retry y nguyên một update xung đột. |
| **422** | Semantically invalid request/business rejection. | Suy mọi 422 là lỗi caller. |
| **429** | Rate limited; Retry-After khi có. | Dừng “hết dữ liệu”, retry storm. |
| **500** | Provider internal error. | Giấu status vì parser lỗi. |
| **502** | Bad gateway, thường HTML hoặc body rỗng. | Cố parse HTML thành success DTO. |
| **503** | Unavailable; có thể Retry-After. | Retry POST gây trùng side effects. |
| **504** | Gateway timeout; chưa biết side effects. | Kết luận upstream chưa thực hiện operation. |

**Không mặc định retry mọi 5xx hoặc 429.** Test phải assert cả status classification lẫn **số attempts** theo method/idempotency/retry budget.

### 2.4. Error body có thể rỗng

~~~http
HTTP/1.1 503 Service Unavailable
Content-Length: 0
Retry-After: 2
~~~

Client vẫn có status và Retry-After; body rỗng chỉ làm thiếu chi tiết provider code. Kỳ vọng:

- Lỗi ứng dụng là **UPSTREAM_UNAVAILABLE**, không phải Jackson EOF gây mất status.
- Diagnostic metadata chứa **httpStatus=503**.
- Không log raw body rỗng thành “unexpected success”.
- Nếu policy cho phép, retry dựa trên status/header và idempotency, không dựa vào JSON code bắt buộc.

### 2.5. HTTP status không phải business error envelope

Có provider trả 200 với:

~~~json
{"success":false,"error":{"code":"LIMIT_EXCEEDED"}}
~~~

Chỉ map 200 này thành business failure **nếu endpoint contract quy định error envelope**. Không suy rằng bất kỳ JSON có trường **error** đều là lỗi: response có thể chứa warnings/partial-success metadata.

### 2.6. Redirect khác HTTP status lỗi

~~~http
HTTP/1.1 302 Found
Location: /login
~~~

Một client tự follow có thể nhận **200 HTML login page**. Test cần kiểm tra **final URI, Content-Type, authentication state** và redirect policy; không coi 200 HTML là dữ liệu Order hợp lệ. Với integration HTTP client nhạy cảm, tắt automatic redirects hoặc validate từng hop, không copy token/cookie ra origin khác.

## 3. Body rỗng: phải phân biệt ít nhất sáu trạng thái

### 3.1. Zero bytes không giống JSON null

Các response bodies:

~~~text
Case A: zero bytes      -> không có ký tự nào.
Case B: "null"          -> JSON value null (4 bytes ASCII).
Case C: "{}"            -> JSON object rỗng.
Case D: "[]"            -> JSON array rỗng.
Case E: "   "           -> chỉ whitespace.
Case F: "\"\""          -> JSON string rỗng, literal JSON.
~~~

Các trường hợp này **không tương đương**. Một API trả danh sách có thể cho phép **[]**, nhưng không cho phép zero bytes. Một GET resource có thể dùng **404** để báo vắng resource; JSON null tại 200 có thể vi phạm contract. Body chỉ có whitespace hợp lệ trong một số định dạng/semantics nhưng nếu endpoint yêu cầu JSON value, Jackson có thể không trả đối tượng và client phải phân loại rõ.

### 3.2. 204 No Content

**204** báo request thành công và không có response content. Một API có thể dùng cho DELETE/PUT/PATCH không cần representation. Test nên xác nhận:

- Actual status **204**.
- Không yêu cầu JSON body.
- Không deserialize **Order.class** từ zero bytes.
- Không coi no-content là failed decode.
- Không suy rằng resource đã được xóa khỏi mọi replica nếu provider contract không bảo đảm read-after-write consistency.

### 3.3. 205 Reset Content

**205** chỉ dẫn user agent reset document view theo HTTP semantics và **server không được tạo content trong response**. Không thể mặc định biến 205 thành 200 JSON success. Nếu API không sử dụng 205 theo contract, nên ghi nhận unexpected status thay vì ngầm chấp nhận mọi 2xx.

### 3.4. 304 Not Modified

**304** xuất hiện trong conditional request khi có cache validator như If-None-Match/If-Modified-Since; nó **không chứa response body** theo HTTP semantics. Một HTTP cache hợp lệ có thể dùng representation cũ đã lưu. Client JSON thuần không có cache, khi nhận 304 bất ngờ, không được coi nó là resource rỗng hay success object mới.

~~~http
GET /v1/catalog/sku-7 HTTP/1.1
If-None-Match: "rev-2"

HTTP/1.1 304 Not Modified
ETag: "rev-2"
~~~

Test phải xác minh đường **cache hit/revalidation** hoặc báo unexpected 304 theo client contract. Không lấy 304 như 200 và parse zero bytes thành empty map.

### 3.5. HEAD có semantics không kèm content

**HEAD** yêu cầu metadata như GET nhưng response **không có content**, ngay cả khi server trả **Content-Length** mô tả nội dung GET tương đương. Test HEAD không được dựa vào Content-Length>0 rồi đòi body bytes tương ứng. Nếu cần entity, dùng GET và kiểm tra decoder của GET.

### 3.6. 200 OK không có body

Với endpoint **GET /v1/orders/{id}** cam kết trả Order JSON khi 200, body zero bytes là **UPSTREAM_EMPTY_BODY** hoặc **PROTOCOL_ERROR**. Không tự trả Optional.empty() rồi để application hiểu đơn hàng không tồn tại, vì điều đó chỉ đúng nếu contract thiết kế rõ 200-empty mang nghĩa absence.

Với endpoint **GET /v1/search** cam kết **[]** khi không có kết quả, zero bytes cũng là lỗi. Với endpoint được mô tả cho phép 200 không có nội dung, có thể chấp nhận nhưng phải viết test oracle riêng.

### 3.7. Content-Length không luôn là đủ bằng chứng

~~~http
HTTP/1.1 200 OK
Transfer-Encoding: chunked

0
~~~

Response có thể kết thúc body hợp lệ bằng zero chunks, không cần Content-Length. HTTP/2 dùng frames khác HTTP/1.1 chunked. Trong test, nên assert **bytes thực tế mà decoder nhận**, status/headers và EOF hoàn tất; không chỉ assert Content-Length header.

### 3.8. No body và body chưa tải xong khác nhau

Nếu server tuyên bố Content-Length: 1000 nhưng đóng connection sau 10 bytes, đây có thể là **truncated entity/transport read error**, không phải valid empty body. Với chunked response chưa kết thúc đúng framing, client có thể ném IOException, premature close hoặc decoder error tùy transport và body handler. Test cần chấp nhận **đúng loại failure được contract client định nghĩa**, không ép mọi truncation vào Jackson EOF.

## 4. Body không giải mã được: những nguyên nhân cần tách riêng

### 4.1. JSON sai cú pháp

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"ord-17","totalCents":
~~~

HTTP status có thể là 200 nhưng JSON bị thiếu phần cuối, thiếu dấu ngoặc hoặc dấu phẩy sai vị trí. Jackson thường ném JsonProcessingException hoặc subtype; application nên ánh xạ thành **UPSTREAM_DECODE_ERROR**, giữ actualHttpStatus=200, Content-Type và safe cause class. Không biến thành 400 lỗi caller.

### 4.2. JSON đúng cú pháp nhưng sai schema

~~~json
{
  "id": null,
  "totalCents": "not-an-integer"
}
~~~

Một DTO có thể được Jackson map thất bại vì type mismatch. Hoặc Jackson map thành record với **id=null** mà không ném exception (tùy cấu hình), nhưng validation nghiệp vụ phải từ chối nếu id bắt buộc. **Decode success** ở tầng parser không tự nghĩa contract success.

### 4.3. Wrong top-level shape

API mong JSON object:

~~~json
{"id":"ord-17","totalCents":1500}
~~~

Nhưng server trả:

~~~json
[{"id":"ord-17","totalCents":1500}]
~~~

Đây có thể là schema mismatch ngay cả khi body là JSON hợp lệ. Test phải assert top-level object/array đúng contract. Không âm thầm lấy phần tử đầu mảng để “chữa” payload upstream trừ khi adapter có migration rule chính thức.

### 4.4. Unsupported Content-Type

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<html>Session expired</html>
~~~

HTTP 200 không biến HTML thành JSON. Nếu endpoint yêu cầu **application/json**, hãy kiểm tra media type trước hoặc kết hợp với decoder contract; lỗi nên là **UNEXPECTED_CONTENT_TYPE** hoặc **UPSTREAM_PROTOCOL_ERROR**, không phải business OrderNotFound.

Một vendor có thể trả **application/problem+json** ở error status hoặc **application/vnd.vendor+json** theo contract. Không reject vendor-specific JSON media type nếu contract đã cho phép; cũng không accept mọi **text/** tùy tiện.

### 4.5. Charset và bytes invalid

Với JSON trao đổi hiện đại qua HTTP, nên xử lý encoding theo JSON standard và provider contract; **UTF-8 là encoding thường dùng cho JSON interoperable**, và default Jackson byte parser xử lý các encoding JSON được hỗ trợ. Cần test:

- Byte sequence UTF-8 không hợp lệ.
- BOM và encoding nếu provider thực sự dùng.
- Content-Type charset=... không tương thích thực tế.
- Unicode surrogate bất thường hoặc text bị cắt giữa multibyte sequence.
- Không dùng **new String(bytes)** với default platform charset rồi cho rằng đó luôn là JSON hợp lệ.

**Không kết luận “charset=iso-8859-1 thì mọi JSON phải decode ISO-8859-1”**: JSON media type có quy tắc encoding riêng; nếu provider vi phạm, ghi nhận contract violation hoặc adapter ngoại lệ có test.

### 4.6. Compressed entity không giải nén được

~~~http
HTTP/1.1 200 OK
Content-Encoding: gzip
Content-Type: application/json

[gzip bytes bị lỗi checksum hoặc bị cắt]
~~~

Error có thể xuất hiện ở **decompression/transport layer trước JSON parser**. Cần phân biệt:

- Không giải nén được gzip/deflate.
- Giải nén được nhưng JSON malformed.
- Zip bomb: compressed body nhỏ, decompressed body khổng lồ.
- Transport tự decompress nhưng code lại decompress lần nữa.

Test theo **transport thực**: JDK HttpClient, Reactor Netty và Apache/OkHttp có behavior về compression khác nhau theo cấu hình, headers và version. Không mock method deserialize đơn thuần rồi khẳng định đã kiểm chứng gzip qua HTTP.

### 4.7. Premature EOF và Content-Length mismatch

Nếu body bị cắt ở tầng framing, HTTP library có thể ném IOException trước khi trả body. Nếu server truyền đủ framing nhưng nội dung JSON bản thân thiếu dấu ngoặc, HTTP đọc thành công còn Jackson thất bại. Hai trường hợp cần test khác nhau:

~~~text
Case A — network truncation:
  Declared length=200, transmitted=20, socket closed.
  Expected: transport/body read failure.

Case B — complete HTTP entity, malformed JSON:
  Declared length=20, transmitted=20, valid framing.
  Expected: JSON decode failure.
~~~

Tránh gộp tất cả vào **EmptyBodyException** vì nguyên nhân và retry diagnostics khác nhau.

### 4.8. Payload vượt giới hạn

Một response hàng trăm MB có thể là JSON đúng cú pháp nhưng **không phù hợp với contract**. Test nên kiểm tra:

- Max bytes khi đọc response hoặc error body.
- Max decompressed bytes.
- Max JSON nesting depth, string length và number length.
- Max records / array length nếu endpoint có phân trang.
- Max total time cho body consumption.

Đừng chỉ dựa vào header Content-Length; streaming/chunked HTTP hoặc compression có thể khiến nó vắng mặt/không phản ánh bytes đã decode.

### 4.9. Unknown JSON fields và backward compatibility

Một provider thêm field mới:

~~~json
{
  "id":"ord-17",
  "totalCents":1500,
  "loyaltyTier":"gold"
}
~~~

Có API cho phép bỏ qua unknown fields để giữ compatibility; có API strict schema buộc client kiểm tra. **Cấu hình ObjectMapper và contract test phải thống nhất**. Đừng tự gán mọi unknown field là decode error; cũng không tắt validation mọi required field chỉ để vượt lỗi phiên bản.

## 5. Test oracle: viết ma trận từ contract trước khi viết code

### 5.1. Một contract ví dụ

~~~text
GET /v1/orders/{id}
200 -> application/json, non-null Order object, id required, totalCents>=0
404 -> application/problem+json hoặc empty body theo API, mapped OrderNotFound
401/403 -> auth/authorization failure
429 -> rate limited, Retry-After optional
503 -> upstream unavailable, body có thể empty/malformed
Else -> explicit unexpected status, không success

DELETE /v1/orders/{id}
204 -> no-content success
404 -> mapped OrderNotFound nếu contract yêu cầu
Else -> explicit status mapping
~~~

**Tập allowed statuses là thuộc từng operation**. Cùng 204 ở DELETE có thể hợp lệ; 204 ở GET Order mà contract cam kết 200 JSON phải được coi là bất thường. Đừng dựa riêng vào status family 2xx.

### 5.2. Ma trận ba trục

| Actual status | Body | Kỳ vọng GET Order |
| --- | --- | --- |
| 200 | JSON Order đúng schema | Success with Order. |
| 200 | Zero bytes | Unexpected empty body. |
| 200 | Whitespace-only | Unexpected empty/missing JSON value. |
| 200 | JSON **null** | Unexpected null representation. |
| 200 | JSON **{}** | Validation failure nếu id/total bắt buộc. |
| 200 | JSON **[]** | Wrong top-level JSON type. |
| 200 | JSON malformed | Decode error, giữ status 200. |
| 200 | HTML login | Unsupported media/protocol error. |
| 204 | No body | Unexpected status nếu GET contract chỉ cho 200/404. |
| 404 | JSON problem | Mapped OrderNotFound, không parse Order DTO. |
| 404 | Zero bytes | OrderNotFound dựa trên status nếu contract cho phép. |
| 429 | JSON hoặc zero bytes | RateLimited với retry hints/budget. |
| 503 | HTML/zero/malformed JSON | UpstreamUnavailable, giữ 503 và parse diagnostics. |
| 304 | No body | Không phải Order; cache revalidation nếu được hỗ trợ. |

### 5.3. Test có hai trách nhiệm

1. **Behavioral correctness:** classification, status, DTO validation, error metadata.
2. **Resource correctness:** body được consume/release, không giữ socket/pool lease; attempts hữu hạn; không rò token khi lỗi; không tạo request ngoài origin cho redirect bất thường.

Một test chỉ assert **throws(Exception.class)** không giúp biết code có ném lỗi đúng hay do test environment hỏng. Cần assert **loại lỗi và fields**, đồng thời kiểm tra recorded requests.

### 5.4. Phân biệt test tầng parser và test qua socket

**Unit test**:

~~~java
assertThrows(JsonProcessingException.class, () ->
        mapper.readTree("{\"id\":"));
~~~

Test này chứng minh Jackson từ chối JSON sai cú pháp, **không chứng minh HTTP client giữ status 200, đóng stream hay không retry**. Muốn kiểm chứng behavior tích hợp, server giả phải gửi response thực qua socket và client thực đọc/giải mã.

### 5.5. Không dùng sleep dài để chờ request

Với MockWebServer, dùng **takeRequest(timeout, TimeUnit)**, scripted responses và event/latch phù hợp. Với Reactor, dùng StepVerifier timeout/virtual time chỉ khi logic thực sự do scheduler kiểm soát; virtual time không làm socket HTTP, DNS, TCP hoặc server sleep trôi nhanh.

## 6. JDK HttpClient: tách HTTP status khỏi success decoder

JDK HttpClient **không tự throw vì 404/503** chỉ do status; nếu dùng **send**, ứng dụng nhận HttpResponse và phải kiểm tra status. Điều này khác với một số cách dùng Spring **retrieve()** có error status handler mặc định.

### 6.1. Mô hình lỗi tối thiểu cho bài test

~~~java
public class UpstreamHttpException extends RuntimeException {
    private final int status;

    public UpstreamHttpException(int status) {
        super("Unexpected upstream HTTP status " + status);
        this.status = status;
    }

    public int status() { return status; }
}

public class UpstreamResponseException extends RuntimeException {
    private final int status;
    private final String kind;

    public UpstreamResponseException(
            int status, String kind, Throwable cause) {
        super("Invalid upstream response: " + kind, cause);
        this.status = status;
        this.kind = kind;
    }

    public int status() { return status; }
    public String kind() { return kind; }
}
~~~

Đây là **ví dụ phân loại tối thiểu**, không phải hierarchy bắt buộc cho production. Mỗi public class cần đặt trong tệp .java riêng. Production có thể dùng sealed interfaces, error codes, RetryAfter, correlation ID, operation ID và safe message theo exception policy.

### 6.2. Success DTO cần validation

~~~java
public record OrderDto(String id, Long totalCents) {
    public void validate() {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Missing order id");
        }
        if (totalCents == null || totalCents < 0) {
            throw new IllegalArgumentException("Invalid totalCents");
        }
    }
}
~~~

Dùng **Long** thay vì **long** để phân biệt missing/null với numeric zero trong ví dụ này. Jackson có thể map missing field thành null; validation phát hiện trước khi domain xử lý.

### 6.3. Bounded reader: không cấp phát body vô hạn

~~~java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;

public final class BoundedRead {
    private BoundedRead() {}

    public static byte[] bytes(InputStream input, int maxBytes)
            throws IOException {
        if (maxBytes < 1) {
            throw new IllegalArgumentException("maxBytes must be > 0");
        }
        ByteArrayOutputStream out =
                new ByteArrayOutputStream(Math.min(maxBytes, 8192));
        byte[] buffer = new byte[4096];
        int count;
        int total = 0;
        while ((count = input.read(buffer)) != -1) {
            if (count > maxBytes - total) {
                throw new IOException("HTTP body exceeds limit");
            }
            out.write(buffer, 0, count);
            total += count;
        }
        return out.toByteArray();
    }
}
~~~

Reader này giới hạn **bytes nạp vào bộ nhớ**, nhưng vẫn cần timeout/watchdog cho **toàn bộ thời gian đọc InputStream**. Đừng nghĩ **HttpRequest.timeout** bao chắc toàn bộ body read khi dùng **BodyHandlers.ofInputStream()**: send có thể hoàn thành khi trả stream, rồi body consumption diễn ra sau đó.

### 6.4. Classifier chỉ cho GET 200 JSON

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;

public final class OrderLookupClient {
    private static final int MAX_SUCCESS = 256 * 1024;
    private static final int MAX_ERROR = 16 * 1024;
    private final HttpClient http;
    private final ObjectMapper json;

    public OrderLookupClient(HttpClient http, ObjectMapper json) {
        this.http = http;
        this.json = json;
    }

    public OrderDto get(URI uri)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .GET()
                .build();
        HttpResponse<InputStream> response = http.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        int status = response.statusCode();
        try (InputStream body = response.body()) {
            if (status != 200) {
                // Dù body lỗi rỗng vẫn giữ actual HTTP status.
                // Có thể parse bounded error payload riêng.
                try {
                    BoundedRead.bytes(body, MAX_ERROR);
                } catch (IOException diagnosticReadError) {
                    // Không thay thế status bằng lỗi JSON;
                    // có thể giữ diagnosticReadError trong logger an toàn.
                }
                throw new UpstreamHttpException(status);
            }

            String mediaType = response.headers()
                    .firstValue("Content-Type").orElse("");
            if (!mediaType.toLowerCase(Locale.ROOT)
                    .matches("^application/json(?:\\s*;.*)?$")) {
                throw new UpstreamResponseException(
                        status, "UNEXPECTED_CONTENT_TYPE", null);
            }

            byte[] bytes;
            try {
                bytes = BoundedRead.bytes(body, MAX_SUCCESS);
            } catch (IOException ex) {
                throw new UpstreamResponseException(
                        status, "BODY_READ_FAILED", ex);
            }
            if (bytes.length == 0 || isWhitespace(bytes)) {
                throw new UpstreamResponseException(
                        status, "UNEXPECTED_EMPTY_BODY", null);
            }
            try {
                OrderDto order = json.readValue(bytes, OrderDto.class);
                if (order == null) {
                    throw new IllegalArgumentException(
                            "JSON null is not an Order");
                }
                order.validate();
                return order;
            } catch (Exception ex) {
                throw new UpstreamResponseException(
                        status, "JSON_OR_SCHEMA_INVALID", ex);
            }
        }
    }

    private static boolean isWhitespace(byte[] bytes) {
        for (byte value : bytes) {
            // Contract demo: chỉ coi whitespace ASCII là empty.
            if (value != ' ' && value != '\t'
                    && value != '\n' && value != '\r') {
                return false;
            }
        }
        return true;
    }
}
~~~

**Lưu ý:** Kiểm tra ASCII whitespace ở đây là bước bảo vệ theo contract minh họa, không thay thế JSON parser đầy đủ. Việc dùng literal ký tự tab, newline và carriage return theo cú pháp Java giúp phân biệt zero bytes/whitespace-only với JSON value hợp lệ.

Code này chủ động **không auto-retry**, **không coi 204 là success** cho GET Order và **không dựa trên Jackson exception để xác định HTTP 404**. Với API thật, thêm auth/URL allowlist/RetryAfter và error code mapping có bounds. Regex Content-Type được dùng để minh họa; production có thể parse media type bằng library thích hợp và chấp nhận vendor JSON media types theo contract.

### 6.5. Đọc body lỗi phải giữ status, kể cả khi decode lỗi

Đoạn ví dụ không parse error JSON; chỉ đọc có giới hạn rồi throw **UpstreamHttpException(status)**. Nếu cần chi tiết vendor:

~~~text
Actual status = 422
Content-Type = application/problem+json
Body decode = malformed
Outcome = HTTP_ERROR(status=422) + diagnostic(DECODE_ERROR)
~~~

Không thay **HTTP_ERROR(422)** bằng **DECODE_ERROR(status absent)**. Một body parse failure được lưu như diagnostic cause/metadata khi response status đã biết. Nếu request mất kết nối trước status line, đó mới là transport failure.

## 7. JUnit 5 + MockWebServer: kiểm tra status, body rỗng và JSON hỏng

**MockWebServer** mở một HTTP server loopback thực, nhận request từ JDK HttpClient và trả responses được script trong test. Nó hữu ích để chứng minh client quan sát **actual status/headers/body** chứ không chỉ test ObjectMapper hoặc mock HttpResponse bằng Java objects.

### 7.1. Chuẩn bị test fixture độc lập

Ví dụ dùng **JUnit Jupiter 5**, **com.squareup.okhttp3:mockwebserver 4.x** và **com.fasterxml.jackson.core:jackson-databind 2.x**. Các tệp source minh họa nên ở cùng package test hoặc import các classes tương ứng. Không hard-code port.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpClient.Redirect;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class OrderLookupClientTest {
    private MockWebServer server;
    private OrderLookupClient orders;

    @BeforeEach
    void start() throws Exception {
        server = new MockWebServer();
        server.start();
        HttpClient http = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(1))
                .followRedirects(Redirect.NEVER)
                .build();
        orders = new OrderLookupClient(http, new ObjectMapper());
    }

    @AfterEach
    void stop() throws Exception {
        server.shutdown();
    }

    private URI orderUri() {
        return server.url("/v1/orders/ord-17").uri();
    }

    private void enqueue(int status, String contentType, String body) {
        server.enqueue(new MockResponse()
                .setResponseCode(status)
                .setHeader("Content-Type", contentType)
                .setBody(body));
    }

    @Test
    void valid200DecodesOrderAndSendsCorrectRequest()
            throws Exception {
        enqueue(200, "application/json",
                "{\"id\":\"ord-17\",\"totalCents\":1500}");
        OrderDto result = orders.get(orderUri());

        assertEquals("ord-17", result.id());
        assertEquals(1500L, result.totalCents());
        RecordedRequest recorded =
                server.takeRequest(2, TimeUnit.SECONDS);
        assertNotNull(recorded);
        assertEquals("GET", recorded.getMethod());
        assertEquals("/v1/orders/ord-17", recorded.getPath());
        assertEquals("application/json",
                recorded.getHeader("Accept"));
        assertEquals(1, server.getRequestCount());
    }

    @Test
    void status404WithProblemBodyIsNotOrderDecodeError()
            throws Exception {
        enqueue(404, "application/problem+json",
                "{\"title\":\"Not found\",\"status\":404}");
        UpstreamHttpException error = assertThrows(
                UpstreamHttpException.class,
                () -> orders.get(orderUri()));

        assertEquals(404, error.status());
        assertEquals(1, server.getRequestCount());
    }

    @Test
    void status503WithZeroLengthBodyRetainsActualStatus()
            throws Exception {
        enqueue(503, "application/json", "");
        UpstreamHttpException error = assertThrows(
                UpstreamHttpException.class,
                () -> orders.get(orderUri()));

        assertEquals(503, error.status());
        assertEquals(1, server.getRequestCount());
    }

    @Test
    void response200WithNoBytesFailsExplicitly()
            throws Exception {
        enqueue(200, "application/json", "");
        UpstreamResponseException error = assertThrows(
                UpstreamResponseException.class,
                () -> orders.get(orderUri()));
        assertEquals(200, error.status());
        assertEquals("UNEXPECTED_EMPTY_BODY", error.kind());
    }

    @Test
    void jsonNullIsNotAValidOrder()
            throws Exception {
        enqueue(200, "application/json", "null");
        UpstreamResponseException error = assertThrows(
                UpstreamResponseException.class,
                () -> orders.get(orderUri()));
        assertEquals("JSON_OR_SCHEMA_INVALID", error.kind());
        assertNotNull(error.getCause());
    }

    @Test
    void malformedJsonProducesDecodeFailureWithStatus200()
            throws Exception {
        enqueue(200, "application/json",
                "{\"id\":\"ord-17\",\"totalCents\":");
        UpstreamResponseException error = assertThrows(
                UpstreamResponseException.class,
                () -> orders.get(orderUri()));
        assertEquals(200, error.status());
        assertEquals("JSON_OR_SCHEMA_INVALID", error.kind());
        assertNotNull(error.getCause());
        assertEquals(1, server.getRequestCount());
    }

    @Test
    void htmlBodyIsRejectedBeforeJsonDecode()
            throws Exception {
        enqueue(200, "text/html", "<html>login</html>");
        UpstreamResponseException error = assertThrows(
                UpstreamResponseException.class,
                () -> orders.get(orderUri()));
        assertEquals(200, error.status());
        assertEquals("UNEXPECTED_CONTENT_TYPE", error.kind());
    }

    @Test
    void missingRequiredFieldIsSchemaFailure()
            throws Exception {
        enqueue(200, "application/json",
                "{\"totalCents\":1500}");
        UpstreamResponseException error = assertThrows(
                UpstreamResponseException.class,
                () -> orders.get(orderUri()));
        assertEquals("JSON_OR_SCHEMA_INVALID", error.kind());
    }
}
~~~

### 7.2. Điều gì đã được chứng minh?

- **404** và **503** được phân loại theo HTTP status, không phụ thuộc error body có parse được hay không.
- **200 zero bytes** khác **200 null**, khác JSON malformed.
- **200 HTML** bị từ chối trước khi cố deserialize thành OrderDto.
- Một **200 hợp lệ** phải được decode, validate và có field values mong đợi.
- **RecordedRequest** xác nhận đường đi, method, Accept header và số requests; code không tự retry ngoài dự kiến.

### 7.3. Không nhầm test giả với behavior production hoàn chỉnh

Ví dụ dùng plaintext HTTP tại loopback; **không bỏ TLS/hostname validation ở production**. JDK client production cần authentication và outbound allowlist. **BoundedRead** và request.timeout có trong mẫu, nhưng hard end-to-end deadline cho body stream vẫn cần watchdog/transport policy; fixture ở trên không chứng minh điều đó.

### 7.4. Test 204 đúng với DELETE, sai với GET Order

~~~java
@Test
void getOrder204IsUnexpectedStatusForThisEndpoint()
        throws Exception {
    server.enqueue(new MockResponse().setResponseCode(204));
    UpstreamHttpException error = assertThrows(
            UpstreamHttpException.class,
            () -> orders.get(orderUri()));
    assertEquals(204, error.status());
}
~~~

Đây không phải khẳng định **204 luôn là lỗi**. Nó chỉ là lỗi **đối với GET Order contract yêu cầu 200 JSON khi thành công**. Bài test tiếp theo xác nhận DELETE chấp nhận 204.

## 8. Test no-content theo method và status

### 8.1. DELETE 204: success không có JSON

Ví dụ test HTTP trực tiếp:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class NoContentStatusTest {
    @Test
    void delete204IsNoContentSuccess() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(204));

            HttpRequest request = HttpRequest.newBuilder(
                            server.url("/v1/orders/ord-17").uri())
                    .DELETE()
                    .build();
            HttpResponse<byte[]> response =
                    HttpClient.newHttpClient().send(
                            request,
                            HttpResponse.BodyHandlers.ofByteArray());

            assertEquals(204, response.statusCode());
            assertEquals(0, response.body().length);
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
~~~

**BodyHandlers.ofByteArray()** dùng ở đây vì server test chỉ gửi zero bytes có kiểm soát. Đừng dùng nó mặc định cho responses không giới hạn nếu production contract cho phép data lớn.

**Tương thích thư viện:** Ví dụ dùng lifecycle **server.start()** và **server.shutdown()** rõ ràng, không phụ thuộc cách các phiên bản MockWebServer expose Closeable/AutoCloseable. Với test suite lớn, đưa chúng vào @BeforeEach/@AfterEach để bảo đảm cleanup cả khi assertion thất bại.

### 8.2. HEAD: không có body dù Content-Length có thể lớn

~~~text
HEAD /v1/orders/ord-17
HTTP 200 OK
Content-Type: application/json
Content-Length: 123
[không có message content]
~~~

Client test nên assert status/headers, không assert 123 body bytes. Nếu server giả phát content bytes trong HEAD response trái semantics, client có thể ignore hoặc xử lý khác theo transport; đây là **server protocol violation**, không nên dựa vào đó để kiểm chứng JSON body.

### 8.3. 304 không được coi là empty Order

~~~text
GET /v1/catalog/sku-7
If-None-Match: "rev-2"

304 Not Modified
ETag: "rev-2"
[no body]
~~~

Test cache-enabled client: nếu đã có cached representation phù hợp, dùng nó theo cache semantics. Test no-cache client: 304 ngoài expected contract phải được phân loại explicit, không tạo OrderDto rỗng và không ngầm trả null thành success.

### 8.4. JSON empty array có thể là success

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

[]
~~~

Với GET /v1/orders?status=open cam kết array, đây có thể là **danh sách rỗng hợp lệ**. Với GET /v1/orders/{id} cam kết object, **[]** là schema error. Test phải dùng đúng DTO/generic type (ví dụ **List<OrderDto>** vs **OrderDto**) và validate collection limits.

### 8.5. Whitespace-only và empty string

Nếu body là zero bytes hoặc chỉ có ASCII whitespace, endpoint mong JSON value nên báo unexpected empty. Nếu body là **""** (hai dấu nháy theo JSON syntax), đó là một **JSON string hợp lệ nhưng sai schema** cho Order object. Không coi cả hai là “cùng một empty body” khiến khó chẩn đoán.

## 9. Spring RestClient: kiểm tra cả default status handler và explicit exchange

**RestClient** là HTTP client blocking được Spring Framework giới thiệu từ 6.1. Dùng **retrieve()** thường áp status handlers cho 4xx/5xx; dùng **exchange()** cho quyền truy cập response trực tiếp và chủ động kiểm tra status/body. Hai đường đi phải có tests khác nhau để không đánh đồng default behavior.

### 9.1. Với retrieve, lỗi 4xx/5xx thường được ánh xạ thành exception

~~~java
RestClient client = RestClient.builder()
        .baseUrl("https://api.example.com")
        .build();

OrderDto order = client.get()
        .uri("/v1/orders/{id}", "ord-17")
        .retrieve()
        .body(OrderDto.class);
~~~

Theo default behavior của RestClient, lỗi 4xx/5xx thường bị ném dưới dạng **RestClientResponseException** hoặc subtype tương ứng khi body được đọc. Nếu code chỉ test result null, nó không kiểm tra status 404 đúng. Đồng thời, với 200 body rỗng hoặc 204, **body(...) có thể trả null** thay vì ném đúng lỗi contract mà ứng dụng mong muốn. Phải có validation sau decode hoặc custom mapping.

### 9.2. Ví dụ RestClient.exchange kiểm soát rõ status/body

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class RestOrderLookup {
    private final RestClient restClient;
    private final ObjectMapper mapper;

    public RestOrderLookup(
            RestClient restClient, ObjectMapper mapper) {
        this.restClient = restClient;
        this.mapper = mapper;
    }

    public OrderDto get(String orderId) {
        return restClient.get()
                .uri("/v1/orders/{id}", orderId)
                .accept(MediaType.APPLICATION_JSON)
                .exchange((request, response) -> {
                    int status = response.getStatusCode().value();
                    try (InputStream stream = response.getBody()) {
                        if (status != 200) {
                            // Không parse error body thành Order.
                            // Production: bounded error decoder ở đây.
                            throw new UpstreamHttpException(status);
                        }
                        MediaType type =
                                response.getHeaders().getContentType();
                        if (type == null
                                || !MediaType.APPLICATION_JSON
                                        .isCompatibleWith(type)) {
                            throw new UpstreamResponseException(
                                    status, "UNEXPECTED_CONTENT_TYPE", null);
                        }
                        byte[] bytes;
                        try {
                            bytes = BoundedRead.bytes(
                                    stream, 256 * 1024);
                        } catch (IOException ex) {
                            throw new UpstreamResponseException(
                                    status, "BODY_READ_FAILED", ex);
                        }
                        if (bytes.length == 0) {
                            throw new UpstreamResponseException(
                                    status, "UNEXPECTED_EMPTY_BODY", null);
                        }
                        try {
                            OrderDto order = mapper.readValue(
                                    bytes, OrderDto.class);
                            if (order == null) {
                                throw new IllegalArgumentException(
                                        "JSON null not allowed");
                            }
                            order.validate();
                            return order;
                        } catch (Exception ex) {
                            throw new UpstreamResponseException(
                                    status, "JSON_OR_SCHEMA_INVALID", ex);
                        }
                    }
                });
    }
}
~~~

**RestClient.exchange** cho quyền kiểm soát status/headers/body trực tiếp, và **không áp dụng các status handlers của retrieve() theo cùng cơ chế**; vì thế ví dụ **phải kiểm tra status thủ công**. Production cần phân loại status 404/429/503 thành application codes, giới hạn cả error body và bảo đảm error-body consumption/release khi không đọc. Ở đây, response sẽ được Spring quản lý/đóng theo exchange lifecycle, đồng thời code đóng stream trong try-with-resources.

### 9.3. JUnit test RestClient với MockWebServer

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class RestClientStatusTest {
    @Test
    void exchangeKeeps404EvenWhenBodyCannotDecode()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(404)
                    .setHeader("Content-Type", "application/json")
                    .setBody("{not-json"));

            RestClient restClient = RestClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();
            RestOrderLookup lookup = new RestOrderLookup(
                    restClient, new ObjectMapper());

            UpstreamHttpException error = assertThrows(
                    UpstreamHttpException.class,
                    () -> lookup.get("ord-17"));
            assertEquals(404, error.status());
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }

    @Test
    void response200WithoutBodyFailsSchemaContract()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setHeader("Content-Type", "application/json")
                    .setBody(""));

            RestClient restClient = RestClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();
            RestOrderLookup lookup = new RestOrderLookup(
                    restClient, new ObjectMapper());

            UpstreamResponseException error = assertThrows(
                    UpstreamResponseException.class,
                    () -> lookup.get("ord-17"));
            assertEquals(200, error.status());
            assertEquals("UNEXPECTED_EMPTY_BODY", error.kind());
        } finally {
            server.shutdown();
        }
    }
}
~~~

**Chú ý:** RestClient có thể chọn request factory theo classpath; nếu cần test chính xác Apache HttpClient 5, JDK ClientHttpRequestFactory hoặc SimpleClientHttpRequestFactory, hãy cấu hình **requestFactory()** rõ và chạy cùng fixtures cho transport đó. Một test RestClient abstraction không chứng minh mọi client factory xử lý connection pooling/read timeout giống nhau.

### 9.4. Test default retrieve error behavior riêng

~~~java
import org.springframework.web.client.RestClientResponseException;

server.enqueue(new MockResponse()
        .setResponseCode(503)
        .setHeader("Content-Type", "text/html")
        .setBody("<html>unavailable</html>"));

RestClientResponseException error = assertThrows(
        RestClientResponseException.class,
        () -> restClient.get()
                .uri("/v1/orders/ord-17")
                .retrieve()
                .body(OrderDto.class));
assertEquals(503, error.getStatusCode().value());
~~~

Đây là đoạn code bổ sung **trong fixture đã khởi tạo server/restClient**. Dùng nó để chứng minh default retrieve không map HTML thành Order. Nếu ứng dụng dùng custom status handler, test phải assert **loại IntegrationException thực tế do handler tạo**, không cố chờ default exception.

### 9.5. RestClient.toBodilessEntity cho 204

~~~java
ResponseEntity<Void> response = restClient.delete()
        .uri("/v1/orders/ord-17")
        .retrieve()
        .toBodilessEntity();

if (response.getStatusCode().value() != 204) {
    throw new UpstreamHttpException(
            response.getStatusCode().value());
}
~~~

Đường này phù hợp **DELETE contract chỉ chấp nhận 204**. Nếu upstream trả 200 JSON mặc dù client chỉ kỳ vọng 204, code cần report unexpected status theo policy thay vì ngầm coi mọi 2xx là cùng một thành công.

## 10. Spring WebClient: Mono.empty, bodyToMono và error signal

**WebClient** trả một reactive publisher. Khi response không có content, **bodyToMono(OrderDto.class)** có thể hoàn tất **không phát phần tử**, khác hoàn toàn với một Mono chứa giá trị null (Reactor không cho phát null) hoặc Mono phát **onError**. Đây là nơi dễ sinh bug nếu use case coi empty publisher là “không có đơn hàng” trong mọi trường hợp.

### 10.1. Phân biệt ba kết quả của publisher

~~~text
onNext(OrderDto) -> onComplete : typed data success
onComplete without onNext      : publisher empty completion
onError(IntegrationException)  : explicit failure
~~~

Một **200 body rỗng** từ GET Order mà contract yêu cầu JSON nên phát **onError(UPSTREAM_EMPTY_BODY)**. Một **204 hợp lệ** cho DELETE có thể hoàn thành **Mono<Void>** không phát giá trị. Một **404** nên phát lỗi typed hoặc outcome NOT_FOUND theo API contract, không được bị **onErrorResume(ex -> Mono.empty())** bắt hết.

### 10.2. WebClient có giới hạn codec memory

~~~java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.ExchangeStrategies;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import java.time.Duration;

HttpClient reactorHttp = HttpClient.create()
        .followRedirect(false)
        .responseTimeout(Duration.ofSeconds(3));

ExchangeStrategies strategies = ExchangeStrategies.builder()
        .codecs(c -> c.defaultCodecs()
                .maxInMemorySize(256 * 1024))
        .build();

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .clientConnector(
                new ReactorClientHttpConnector(reactorHttp))
        .exchangeStrategies(strategies)
        .build();
~~~

**maxInMemorySize** hạn chế buffering của các codecs áp dụng; nó **không thay thế** giới hạn HTTP headers, decompressed bytes trong mọi cấu hình, max JSON nesting và hard end-to-end deadline. Test cần chạy theo actual connector/codec setup mà production sử dụng.

### 10.3. Một reactive classifier cho GET Order

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Duration;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactiveOrderLookup {
    private final WebClient webClient;
    private final ObjectMapper json;

    public ReactiveOrderLookup(WebClient webClient, ObjectMapper json) {
        this.webClient = webClient;
        this.json = json;
    }

    public Mono<OrderDto> get(String orderId) {
        return webClient.get()
                .uri("/v1/orders/{id}", orderId)
                .accept(MediaType.APPLICATION_JSON)
                .exchangeToMono(response -> {
                    int status = response.statusCode().value();

                    if (status != 200) {
                        // Khi không cần parse error body,
                        // release để tránh giữ connection resources.
                        return response.releaseBody()
                                .then(Mono.<OrderDto>error(
                                        new UpstreamHttpException(status)));
                    }

                    MediaType type = response.headers()
                            .contentType().orElse(null);
                    if (type == null
                            || !MediaType.APPLICATION_JSON
                                    .isCompatibleWith(type)) {
                        return response.releaseBody()
                                .then(Mono.<OrderDto>error(
                                        new UpstreamResponseException(
                                            status,
                                            "UNEXPECTED_CONTENT_TYPE",
                                            null)));
                    }

                    return response.bodyToMono(byte[].class)
                            .switchIfEmpty(Mono.error(
                                    new UpstreamResponseException(
                                        status,
                                        "UNEXPECTED_EMPTY_BODY", null)))
                            .flatMap(bytes -> {
                                if (bytes.length == 0) {
                                    return Mono.error(
                                            new UpstreamResponseException(
                                                status,
                                                "UNEXPECTED_EMPTY_BODY",
                                                null));
                                }
                                try {
                                    OrderDto order = json.readValue(
                                            bytes, OrderDto.class);
                                    if (order == null) {
                                        throw new IllegalArgumentException(
                                                "JSON null is not Order");
                                    }
                                    order.validate();
                                    return Mono.just(order);
                                } catch (Exception ex) {
                                    return Mono.error(
                                            new UpstreamResponseException(
                                                status,
                                                "JSON_OR_SCHEMA_INVALID",
                                                ex));
                                }
                            });
                })
                .timeout(Duration.ofSeconds(5));
    }
}
~~~

**Vì sao dùng exchangeToMono?** Vì nó cho phép kiểm tra status, Content-Type và body rồi phát một outcome rõ ràng. Cần **releaseBody** cho nhánh không decode body, còn **bodyToMono(byte[])** consume body ở nhánh khác. WebClient quản lý các DataBuffers theo connector, nhưng nếu bạn tự dùng **bodyToFlux(DataBuffer.class)**, phải tuân thủ ownership/release của DataBuffers, không giữ hoặc bỏ dở tùy tiện.

**Giới hạn của mẫu:** byte[] được buffer bởi codec, nên kích thước bị ràng buộc bởi configured **maxInMemorySize** (khi codec đó thực thi giới hạn). Với upstream không tin cậy, còn cần timeout/streaming policy, content encoding limits, JSON nesting constraints và auth. Đoạn code phân loại các non-200 là UpstreamHttpException chung để làm test; production nên map 401, 404, 429, 503 thành taxonomy riêng.

### 10.4. StepVerifier test HTTP response thực

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import com.fasterxml.jackson.databind.ObjectMapper;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.test.StepVerifier;

class ReactiveOrderLookupTest {
    private MockWebServer server;
    private ReactiveOrderLookup lookup;

    @BeforeEach
    void start() throws Exception {
        server = new MockWebServer();
        server.start();
        WebClient client = WebClient.builder()
                .baseUrl(server.url("/").toString())
                .build();
        lookup = new ReactiveOrderLookup(
                client, new ObjectMapper());
    }

    @AfterEach
    void stop() throws Exception {
        server.shutdown();
    }

    @Test
    void http404ProducesTypedErrorNotMonoEmpty() {
        server.enqueue(new MockResponse()
                .setResponseCode(404)
                .setHeader("Content-Type", "application/json")
                .setBody("{\"error\":\"not found\"}"));

        StepVerifier.create(lookup.get("ord-17"))
                .expectErrorSatisfies(ex -> {
                    assertInstanceOf(
                            UpstreamHttpException.class, ex);
                    assertEquals(404,
                            ((UpstreamHttpException) ex).status());
                })
                .verify(Duration.ofSeconds(5));
        assertEquals(1, server.getRequestCount());
    }

    @Test
    void http200EmptyMustBeErrorNotSilentCompletion() {
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .setHeader("Content-Type", "application/json")
                .setBody(""));

        StepVerifier.create(lookup.get("ord-17"))
                .expectErrorSatisfies(ex -> {
                    assertInstanceOf(
                            UpstreamResponseException.class, ex);
                    assertEquals("UNEXPECTED_EMPTY_BODY",
                            ((UpstreamResponseException) ex).kind());
                })
                .verify(Duration.ofSeconds(5));
    }

    @Test
    void malformedJsonMustNotBecomeOrder() {
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .setHeader("Content-Type", "application/json")
                .setBody("{\"id\":"));

        StepVerifier.create(lookup.get("ord-17"))
                .expectErrorSatisfies(ex -> {
                    assertInstanceOf(
                            UpstreamResponseException.class, ex);
                    UpstreamResponseException error =
                            (UpstreamResponseException) ex;
                    assertEquals(200, error.status());
                    assertEquals("JSON_OR_SCHEMA_INVALID", error.kind());
                })
                .verify(Duration.ofSeconds(5));
    }
}
~~~

**StepVerifier** kiểm tra onNext/onError/onComplete của publisher; **verify(Duration)** giúp tránh test chạy vô hạn khi response bị kẹt. Dùng MockWebServer với nonblocking connector để xác nhận behavior HTTP thực. Các tests này không kiểm tra được toàn bộ pool/timeout policy nếu fixture thiếu các loại mạng bất thường.

### 10.5. Không nuốt tất cả errors bằng onErrorResume

~~~java
// Anti-pattern nếu lỗi 401/500/decoder cũng bị coi là not found:
return lookup.get("ord-17")
        .onErrorResume(ex -> Mono.empty());
~~~

Nó biến mất thông tin lỗi và làm job có thể ghi “không có đơn hàng” mặc dù upstream đang bị 503. Chỉ chuyển 404 sang Optional.empty hoặc Mono.empty khi **business contract muốn như vậy**, và predicate phải xác nhận **đúng loại lỗi/status**:

~~~java
return lookup.get("ord-17")
        .onErrorResume(UpstreamHttpException.class, error -> {
            if (error.status() == 404) {
                return Mono.empty(); // Chỉ khi business cho phép.
            }
            return Mono.error(error);
        });
~~~

### 10.6. DELETE 204 với WebClient là Mono<Void> hợp lệ

~~~java
Mono<Void> delete = webClient.delete()
        .uri("/v1/orders/{id}", "ord-17")
        .exchangeToMono(response -> {
            int status = response.statusCode().value();
            if (status == 204) {
                return response.releaseBody(); // completes empty
            }
            return response.releaseBody()
                    .then(Mono.error(
                            new UpstreamHttpException(status)));
        });
~~~

Ở đây **Mono<Void> hoàn tất không phát item là thành công**, vì endpoint contract yêu cầu 204. Với GET Order yêu cầu 200 JSON, Mono.empty bị biến thành exception. Cùng một reactive signal có thể mang ý nghĩa khác tùy **API contract**, không nên gắn semantics toàn cục.

### 10.7. Decoder errors và Reactor Netty transport errors

Không map mọi **WebClientRequestException** thành JSON decode error; các nguyên nhân có thể là DNS, TLS, pool acquire, connect timeout, connection reset. Ngược lại, **DecodingException**/Jackson exception và **DataBufferLimitException** là tình huống response body hoặc codec không hợp contract. Nếu exception được wrap, test cause chain theo classifier do ứng dụng định nghĩa, không phụ thuộc một exception subclass duy nhất cho mọi connector version.

## 11. Jackson và schema validation: JSON parse thành công vẫn có thể sai

### 11.1. Ba tầng validation

| Tầng | Ví dụ | Kết quả lỗi nên trả |
| --- | --- | --- |
| **Cú pháp JSON** | Thiếu ngoặc, token bất hợp lệ. | JSON_SYNTAX_ERROR. |
| **Ánh xạ schema** | totalCents là object, endpoint mong Long. | JSON_TYPE_MISMATCH. |
| **Business/contract constraints** | id null, totalCents âm. | UPSTREAM_SCHEMA_INVALID / CONTRACT_VIOLATION. |

Khi API trả HTTP 200, cần giữ status 200 trong các trường hợp này để biết provider trả **protocol success** nhưng representation không đúng hợp đồng.

### 11.2. Vì sao DTO mặc định có thể chấp nhận field thiếu?

~~~java
public record OrderDto(String id, Long totalCents) {}
~~~

Với một số cấu hình Jackson, payload:

~~~json
{"id":"ord-17"}
~~~

có thể ánh xạ thành OrderDto(id="ord-17", totalCents=null). **Không ném JsonProcessingException** là hoàn toàn có thể; vì vậy test phải gọi validation:

~~~java
OrderDto order = mapper.readValue(bytes, OrderDto.class);
if (order == null) {
    throw new UpstreamResponseException(
            200, "UNEXPECTED_JSON_NULL", null);
}
order.validate();
~~~

Nếu dùng Bean Validation, có thể kết hợp **@NotNull**, **@NotBlank**, **@PositiveOrZero** và Validator tại adapter boundary; không cho domain nhận DTO thiếu required fields.

### 11.3. Cấu hình strict parsing có kiểm soát

~~~java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;

ObjectMapper strictJson = JsonMapper.builder()
        .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
        .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES)
        .build();
~~~

**FAIL_ON_TRAILING_TOKENS** giúp phát hiện body có một JSON value hợp lệ rồi còn token ngoài ý muốn:

~~~text
{"id":"ord-17","totalCents":1500} {"id":"extra"}
~~~

Với JSON document endpoint chỉ cho **một top-level value**, trailing token là contract violation. **FAIL_ON_NULL_FOR_PRIMITIVES** tránh Jackson tự biến JSON null thành primitive default như 0/false; nhưng **không thay validation** trên reference types như Long/String hoặc missing required fields.

**Không bật FAIL_ON_UNKNOWN_PROPERTIES cho mọi upstream một cách máy móc** nếu provider contract cho phép additive fields. Strictness nên dựa vào versioned API contract và test schema evolution.

### 11.4. Giới hạn JSON nesting/string length

Nếu dự án dùng Jackson phiên bản hỗ trợ **StreamReadConstraints** (Jackson 2.15+), có thể giới hạn độ sâu và độ dài string ở JSON parser:

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.ObjectMapper;

StreamReadConstraints limits = StreamReadConstraints.builder()
        .maxNestingDepth(64)
        .maxStringLength(16_384)
        .build();

JsonFactory factory = JsonFactory.builder()
        .streamReadConstraints(limits)
        .build();
ObjectMapper boundedJson = new ObjectMapper(factory);
~~~

Ví dụ **phụ thuộc phiên bản Jackson** và các giá trị phải chọn theo dữ liệu thật. Parser constraints không thay **HTTP response max bytes**, decompression limit, max array items hoặc body-read deadline.

### 11.5. Test strictness và compatibility độc lập

~~~java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;

class JsonContractTest {
    @Test
    void rejectsTwoConcatenatedJsonValues() {
        byte[] payload = (
                "{\"id\":\"ord-17\",\"totalCents\":1500}"
                + "{\"id\":\"ord-18\",\"totalCents\":2000}")
                .getBytes(java.nio.charset.StandardCharsets.UTF_8);

        assertThrows(com.fasterxml.jackson.core.JsonProcessingException.class,
                () -> strictJson.readValue(payload, OrderDto.class));
    }

    @Test
    void distinguishesNullAndEmptyObject() throws Exception {
        OrderDto nullResult = strictJson.readValue(
                "null", OrderDto.class);
        assertNull(nullResult);

        OrderDto emptyRecord = strictJson.readValue(
                "{}", OrderDto.class);
        assertNotNull(emptyRecord);
        assertThrows(IllegalArgumentException.class,
                emptyRecord::validate);
    }
}
~~~

Đây là test fragments đặt **trong class/fixture có strictJson được khởi tạo** như mục 11.3. Kết quả có thể khác nếu bật custom deserializers/null handling; test behavior thực của ObjectMapper cấu hình production, không chỉ default Jackson trong unit test.

### 11.6. Malformed error body không che HTTP failure

Một HTTP 422 trả JSON sai:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{"type":"invalid-address","status":
~~~

Tại adapter, nên có:

~~~text
primary failure:
  kind=HTTP_ERROR
  httpStatus=422
  applicationCode=UPSTREAM_REQUEST_REJECTED

secondary diagnostic:
  errorBodyDecode=FAILED
  causeType=JsonParseException
~~~

Không thay toàn bộ outcome thành **JSON_SYNTAX_ERROR với httpStatus=null**, vì upstream status đã được nhận thành công.

## 12. Tạo lỗi mạng bất thường mà không nhầm với JSON hỏng

### 12.1. Ba nơi một response có thể thất bại

~~~mermaid
flowchart LR
    A["Server writes status+headers"] --> B["Server writes encoded body"]
    B --> C["Transport delivers full entity"]
    C --> D["HTTP decoder/codec decompresses"]
    D --> E["JSON parser + DTO validation"]
~~~

**Lỗi ở A/B/C** có thể là IOException, connection reset hoặc truncated entity. **Lỗi ở D** có thể là gzip checksum/decompression failure. **Lỗi ở E** là JSON syntax/schema error. Cùng một body nhìn từ application có thể thành nhiều exception types tùy transport/handler, nhưng classification phải giữ tầng lỗi phù hợp.

### 12.2. MockWebServer: response body được gửi chậm

~~~java
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;

server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody("{\"id\":\"ord-17\",\"totalCents\":1500}")
        .setBodyDelay(700, TimeUnit.MILLISECONDS));
~~~

Đây là **fixture cho test thời gian**, không phải cả test. Một client có deadline đọc body **ngắn hơn** body delay cần báo timeout/cancellation theo policy. **HttpRequest.timeout** trong ví dụ JDK dùng **ofInputStream()** không đủ để chứng minh hard deadline trên read sau send; cần watchdog/orchestrator timeout trực tiếp bao body consumption hoặc transport read timeout hỗ trợ.

### 12.3. MockWebServer: ngắt socket giữa body

~~~java
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.SocketPolicy;

server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody("{\"id\":\"ord-17\",\"totalCents\":1500}")
        .setSocketPolicy(
                SocketPolicy.DISCONNECT_DURING_RESPONSE_BODY));
~~~

Socket policy mô phỏng mất kết nối khi server chưa gửi xong body. **Đừng assert Jackson JsonParseException là kết quả duy nhất**: JDK hoặc Reactor Netty có thể phát lỗi đọc body/HTTP framing trước khi JSON parser chạy. Assert rằng:

- Call **không trả OrderDto hợp lệ**.
- Failure được phân loại **BODY_READ_FAILED/TRANSPORT_ERROR** hoặc decoder failure theo abstraction đã định nghĩa.
- Error cause thực được giữ; body không bị giả thành rỗng hợp lệ.
- Resources được release/cancel; không lặp vô hạn.

**Lưu ý độ ổn định:** SocketPolicy và behavior khi ngắt giữa body phụ thuộc kích thước payload, buffers, protocol và MockWebServer version. Nếu fixture luôn gửi xong body trước khi ngắt, dùng body lớn hơn/throttling hoặc fault proxy để tạo deterministic truncation. Không đặt assertions vào một exception text hoặc thời điểm reset cụ thể.

### 12.4. Complete HTTP entity chứa JSON hỏng

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody("{\"id\":\"ord-17\","));
~~~

Fixture này để server hoàn tất framing bình thường nhưng body JSON thiếu dữ liệu. Expected **JSON_OR_SCHEMA_INVALID**, không phải network timeout. Đặt hai tests **truncation ở HTTP framing** và **JSON body malformed nhưng HTTP complete** cạnh nhau để ngăn classifier đánh đồng.

### 12.5. Server trả error status rồi body không đọc được

Một 503 có response headers đầy đủ nhưng body bị reset. Client đã biết actual status 503; khi đọc thêm có thể gặp IOException. Có hai dữ kiện:

~~~text
httpStatus = 503
errorBodyRead = FAILED
networkCause = connection_reset
~~~

Thiết kế mapping có thể coi primary outcome là **UPSTREAM_UNAVAILABLE(503)** và giữ body-read error ở diagnostic; với stream processing đặc thù có thể ưu tiên **BODY_READ_FAILED** nhưng vẫn giữ status. Không biến thành **HTTP 200** hoặc mất status vì một parser exception.

### 12.6. Connection reset trước status line

Nếu server đóng socket trước khi gửi status line hợp lệ, client **không có actual HTTP status**. Đây là transport failure, không phải 503 hay 400. Dù test có thể dùng MockWebServer **DISCONNECT_AT_START**, phải dự kiến một số HTTP libraries có thể tự retry connection attempt; nếu cần kiểm tra **exact attempt count**, cần cấu hình transport retry behavior minh bạch và kiểm thử theo version.

### 12.7. Đừng phụ thuộc vào sleep/đếm milliseconds chính xác

Tốt hơn một test như:

~~~text
sleep(1000)
assert elapsed==1000ms
~~~

là dùng **latches/events/timeouts có bounds**, assert không success, đúng failure category và resources released. Real network tests có scheduling jitter; không suy performance SLA từ một loopback test. Với Reactor **StepVerifier.withVirtualTime**, chỉ ảo hóa scheduler-controlled delays, không phải OS socket, DNS hoặc MockWebServer body delay.

## 13. Error body, Content-Type, headers và redaction

### 13.1. Error payload cũng không đáng tin

Một HTTP 500 có thể trả HTML stack trace nhiều MB hoặc JSON với field message chứa CR/LF, PII, token. Không viết:

~~~java
throw new IllegalStateException(responseBody);
~~~

và không log nguyên error body mặc định. Dùng **max error bytes**, media type allowlist, parse errors với cause có chọn lọc và safe error code.

### 13.2. HTTP status và body code khác nhau

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json

{"status":422,"code":"INVALID_ADDRESS"}
~~~

Test nên assert actualHttpStatus=503, bodyDeclaredStatus=422, **CONTRACT_MISMATCH** hoặc fallback appropriate. Không biến 503 thành client validation 422 chỉ vì body field, cũng không giả success khi body trống.

### 13.3. Retry-After với body rỗng

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
Content-Length: 0
~~~

Body rỗng không làm mất Retry-After. Test phân loại **RATE_LIMITED(429)**, parse retry hint theo HTTP delta-seconds/HTTP-date, và kiểm tra **remaining deadline**, max attempts và per-upstream quota. Với POST có side effect, Retry-After **không tự cấp phép replay**.

### 13.4. Authentication và redirects

- 401 với **WWW-Authenticate** phải được xử lý theo auth contract; không tự refresh bất kỳ HTTP 401 nào vô hạn.
- 403 phải phân biệt insufficient scope với expired credential.
- 302 tới login page có thể trả **200 text/html** ở cuối khi client auto-follow; test cần kiểm tra redirect policy và final URI, không chỉ status cuối 200.
- Không sao chép **Authorization/Cookie** từ request ban đầu sang origin lạ trên 3xx.

### 13.5. Không leak dữ liệu qua exception và test reports

Một thất bại decoder có thể ghi raw JSON vào exception message/cause chain. Khi logger in stack trace, có thể lộ dữ liệu khách hàng. Test nên dùng **synthetic secrets**, kiểm tra redaction ở API boundary/logging, và chỉ log:

~~~text
upstream=orders
operation=getOrder
failureKind=JSON_OR_SCHEMA_INVALID
httpStatus=200
contentType=application/json
providerRequestId=synthetic-req-17
traceId=synthetic-trace
~~~

Không log full body, bearer token, Set-Cookie, signed URL, customer identifiers nếu chính sách không cho phép. Metrics labels nên low-cardinality; không dùng full JSON error message làm label.

### 13.6. Phân biệt public error và diagnostic context

Public caller có thể nhận:

~~~json
{
  "code": "DEPENDENCY_RESPONSE_INVALID",
  "message": "Không thể hoàn tất yêu cầu lúc này.",
  "traceId": "trace-example"
}
~~~

Internal diagnostics lưu actual status, content type, decoder cause class, upstream operation; không trả raw vendor body hoặc stack trace ra public API. Việc mapping sang HTTP 502/503 tại public API boundary là một quyết định contract riêng, không phải cứ upstream trả 200 malformed thì public cũng trả 200.

## 14. Ma trận kiểm thử: status lỗi, body rỗng và body không giải mã được

Ma trận dưới đây sử dụng **GET Order yêu cầu 200 JSON object** làm mặc định, trừ khi dòng ghi rõ endpoint/method khác. Mỗi dòng là **một tình huống độc lập**, không phải yêu cầu tất cả clients phải dùng đúng tên exception; test nên xác minh **application failure taxonomy và metadata** đã thiết kế.

| # | Request/response hoặc fixture | Kỳ vọng chính |
| --- | --- | --- |
| 1 | GET Order, 200 + Order JSON hợp lệ | Trả Order DTO, không retry. |
| 2 | GET Order, 200 + zero bytes | Unexpected empty body, status=200. |
| 3 | GET Order, 200 + whitespace-only | Không giả success/null; failure theo contract. |
| 4 | GET Order, 200 + literal JSON null | Reject null Order, không coi là 404. |
| 5 | GET Order, 200 + **{}** | Schema validation phát hiện id/totalCents thiếu. |
| 6 | GET Order, 200 + **[]** | Wrong top-level JSON type. |
| 7 | GET Order, 200 + JSON string **""** | Wrong JSON type, khác zero bytes. |
| 8 | GET Order, 200 + malformed syntax | Decode failure có cause, status=200. |
| 9 | GET Order, 200 + JSON thiếu dấu ngoặc nhưng framing complete | Parser error, không phải network truncation. |
| 10 | GET Order, 200 + totalCents dạng object | Type/schema failure. |
| 11 | GET Order, 200 + id=null | Application-level required-field validation. |
| 12 | GET Order, 200 + totalCents âm | Contract/business validation failure. |
| 13 | GET Order, 200 + unknown additive field | Theo strict/forward-compatible policy của schema. |
| 14 | GET Order, 200 + hai JSON values nối nhau | Strict reader reject trailing token. |
| 15 | GET Order, 200 + text/html login | Unexpected Content-Type, không Order DTO. |
| 16 | GET Order, 200 + Content-Type bị thiếu | Reject hoặc fallback chỉ khi contract có ngoại lệ rõ. |
| 17 | GET Order, 200 + vendor JSON media type | Chấp nhận chỉ khi được contract cho phép. |
| 18 | GET Order, 200 + invalid UTF-8 | Decoder/encoding failure theo parser config. |
| 19 | GET Order, 200 + corrupt gzip | Decompression/body-read failure, không success. |
| 20 | GET Order, 200 + decompressed body quá giới hạn | Bounded failure, không OOM hoặc return partial DTO. |
| 21 | GET Order, 200 + response bytes vượt max | Fail có giới hạn, release connection. |
| 22 | GET Order, 200 + JSON nesting vượt limit | Parser security limit enforced. |
| 23 | GET Order, 200 + body chậm hơn body-read budget | Timeout/cancel, không success giả. |
| 24 | GET Order, 200 + socket reset giữa body | Body/transport failure, không parse partial thành success. |
| 25 | GET Order, 200 + Content-Length lớn hơn bytes thực | Truncated entity được nhận diện. |
| 26 | GET Order, 200 + chunked body hoàn tất zero chunks | Body thực zero; unexpected empty theo contract. |
| 27 | GET Order, 204 + no content | Unexpected status theo contract GET Order. |
| 28 | DELETE Order, 204 + no content | Valid no-content success. |
| 29 | DELETE Order, 200 JSON trong khi contract chỉ nhận 204 | Unexpected status, không ngầm accept. |
| 30 | Endpoint theo contract trả 205 no content | Không cố decode JSON. |
| 31 | HEAD, 200 + Content-Length > 0, no body | Hợp lệ về HEAD semantics. |
| 32 | Conditional GET, 304 + ETag, no body | Cache revalidation hoặc unexpected status nếu không có cache contract. |
| 33 | GET List, 200 + **[]** | Valid empty collection. |
| 34 | GET List, 200 + zero bytes | Unexpected empty nếu contract mong JSON array. |
| 35 | GET Order, 404 + Problem JSON | HTTP NOT_FOUND, không Order parser error. |
| 36 | GET Order, 404 + zero bytes | Vẫn NOT_FOUND nếu contract định nghĩa. |
| 37 | GET Order, 401 + WWW-Authenticate | Authentication error, refresh policy hữu hạn. |
| 38 | GET Order, 403 + zero bytes | Authorization error, không coi là empty Order. |
| 39 | PUT/PATCH, 409 hoặc 412 | State/precondition conflict, không retry mù quáng. |
| 40 | POST, 422 + validation error JSON | Mapped error theo contract, không success DTO. |
| 41 | POST, 422 + malformed error JSON | Giữ actual status=422 và parse diagnostic. |
| 42 | GET Order, 429 + empty body + Retry-After | RATE_LIMITED; retry budget/header không mất. |
| 43 | GET Order, 500 + valid JSON error | Actual 500 giữ nguyên, không parse Order. |
| 44 | GET Order, 502 + HTML gateway page | HTTP gateway error, không lộ HTML trong public error. |
| 45 | GET Order, 503 + zero bytes | UPSTREAM_UNAVAILABLE, không EmptyBody success. |
| 46 | GET Order, 503 + malformed JSON body | Giữ 503 + decode diagnostic; không đổi thành 200. |
| 47 | POST, 504 sau khi request gửi | Trạng thái side effect chưa chắc biết; cần reconcile. |
| 48 | 302 Location sang host khác | Redirect policy kiểm tra từng hop; không rò Authorization. |
| 49 | Socket đóng trước status line | Transport failure, không bịa status 500. |
| 50 | Caller cancel giữa body | Không phát success, cancel/release resources, không retry sau cancel. |
| 51 | WebClient 200 empty publisher | Phát typed error cho GET Order, không silent Mono.empty. |
| 52 | WebClient DELETE 204 -> Mono<Void> complete | Complete rỗng là success đúng contract. |
| 53 | RestClient retrieve 404 | Default/custom handler nhận status, không success DTO. |
| 54 | RestClient exchange 404 | Adapter tự kiểm tra status, không phụ thuộc default retrieve handler. |
| 55 | JDK HttpClient 503 + malformed error body | Không mất status khi error decoder thất bại. |
| 56 | 429 retry với maxAttempts=2 | Không vượt attempts/deadline, không thổi quota. |
| 57 | Provider request ID có CR/LF trong header | Sanitize, không log injection. |
| 58 | Error JSON chứa token/PII | Không xuất raw body trong logs/public error. |
| 59 | HTTP/2 stream reset đang đọc body | Bảo toàn failure classification và cleanup. |
| 60 | Response 200 JSON đúng nhưng order ID ngoài tenant scope | Authorization/semantic validation, không tin body chỉ vì decode được. |

### 14.1. Tách ma trận thành những test suites nhỏ

- **Status suite:** 400/401/403/404/409/422/429/5xx, header mapping và status/body mismatch.
- **No-content suite:** 200 empty, 204, 205, 304, HEAD, JSON null và empty collections.
- **Decode suite:** malformed JSON, wrong type/schema, charset, gzip và body limits.
- **Network suite:** delayed headers/body, connection reset, incomplete framing, cancellation.
- **Security suite:** token redaction, redirect origin, oversized error body, response from wrong tenant.
- **Resource/retry suite:** connection reuse/release, max attempts, deadline và backpressure.

Không cần 60 tests trong cùng một class; phân nhỏ để mỗi test có **một oracle rõ ràng**, deterministic fixture và failure message dễ chẩn đoán.

### 14.2. Assert không chỉ exception class

Với một 200 malformed JSON:

~~~text
assert outcome.category == DECODE_ERROR
assert outcome.actualHttpStatus == 200
assert outcome.safeCode == UPSTREAM_RESPONSE_INVALID
assert outcome.cause != null
assert no domain order was returned
assert recorded request count == expected
~~~

Nếu implementation dùng exception khác nhưng application taxonomy giữ nguyên đúng contract, test nên tránh phụ thuộc chặt vào tên subclass của thư viện HTTP. Với các unit tests trực tiếp cho Jackson parser, mới nên assert exception type của Jackson theo phiên bản được pin.

### 14.3. Đừng gộp 200 empty và 404 empty vào một test

Hai cases này có thể cùng **zero bytes**, nhưng expected outcomes khác nhau. Nếu một helper **readJsonOrEmpty()** biến cả hai thành Optional.empty(), test sẽ không phát hiện sự che mất status. Thiết kế test data sao cho cùng body nhưng khác HTTP status, và cùng status 200 nhưng khác body, để kiểm tra cả hai trục độc lập.

## 15. Thiết kế HTTP tests ổn định trong CI

Kiểm thử lỗi mạng và decoder dễ chập chờn nếu dựa vào sleep, port cố định hoặc behavior tự retry không kiểm soát. Một test tốt phải reproducible, nhanh và báo chính xác vì sao thất bại.

### 15.1. Dùng port động và fixture độc lập

~~~java
MockWebServer server = new MockWebServer();
server.start(); // Chọn port loopback do OS cấp.
try {
    java.net.URI url = server.url("/v1/orders/ord-17").uri();
    // Gửi request bằng HTTP client thật.
} finally {
    server.shutdown();
}
~~~

Không hard-code **localhost:8080**: CI agents có thể chạy suites song song hoặc port đang được dùng. Test chỉ nên dùng URLs được MockWebServer trả về.

### 15.2. Không chia sẻ response queue giữa tests

~~~text
Test A enqueues 404.
Test B enqueues 200.
Test B chạy trước do parallel scheduler.
=> Nhận nhầm 404, lỗi flaky.
~~~

Nên tạo server mới theo mỗi test (@BeforeEach/@AfterEach), hoặc isolate dispatcher theo request path và đồng bộ rõ. Với JUnit parallel execution, tránh static MockWebServer và mutable shared state nếu chưa có policy isolation.

### 15.3. Không phụ thuộc exact millisecond threshold

Kém ổn định:

~~~java
long start = System.currentTimeMillis();
clientCall();
assertEquals(1000, System.currentTimeMillis() - start);
~~~

JVM scheduling, GC, network buffers và CI load có thể làm lệch nhiều milliseconds. Với timeout tests:

- Dùng **monotonic time** khi thật sự đo elapsed.
- Chọn **deadline đủ chênh lệch với delay** để tránh false positives.
- Dùng **latches/events** xác nhận server nhận request trước khi cancel.
- Dùng **StepVerifier.verify(Duration)** hoặc JUnit timeout guard.
- Dùng **Clock.fixed/TestScheduler/virtual time** cho retry/backoff logic không phụ thuộc real socket.

Virtual time của Reactor/JUnit clock **không tự ảo hóa OS socket, TCP, DNS và MockWebServer**. Không ép socket timeout vào virtual clock chỉ vì có StepVerifier.withVirtualTime.

### 15.4. Retry policy test khác HTTP integration test

Retry logic có thể unit-test với fake scheduler/counter:

~~~text
Attempt 1: HTTP 503
Retry-After: 2 seconds
Attempt 2: HTTP 200 JSON
Expected: 2 attempts, one bounded delay, success
~~~

Trong HTTP integration test, MockWebServer enqueue 503 rồi 200 và assert số requests. Nhưng không buộc test sleep 2 giây cho mọi case: inject clock/scheduler khi test policy riêng. End-to-end real-time test chỉ cần vài tình huống đại diện.

### 15.5. Không đo cleanup bằng số TCP sockets đoán mò

JDK HttpClient, OkHttp và Reactor Netty có connection pooling khác nhau; HTTP/2 có multiplexing. Để kiểm thử cleanup:

- Nhiều lỗi liên tiếp **không làm pool cạn**.
- Request sau lỗi vẫn hoàn thành trong thời gian giới hạn.
- Cancellation không để publisher/stream treo.
- Có bounded in-flight requests và bounded buffers.
- Không leak DataBuffers khi application trực tiếp quản lý.

Không assert “new TCP connection mỗi request” nếu client được phép reuse connection hoặc multiplex HTTP/2.

### 15.6. Framing errors phụ thuộc protocol

MockWebServer ví dụ thường dùng HTTP/1.1. Nếu production dùng HTTP/2, thêm test stream reset, headers, flow control và multiplexing ở HTTP/2 fixture thích hợp; không suy chunked HTTP/1.1 hoạt động giống HTTP/2 DATA frames.

### 15.7. Cẩn thận với automatic redirect và retry ẩn

Một HTTP client có thể follow redirects hoặc retry connection theo default/version. Nếu test muốn assert **một attempt chính xác**:

1. Cấu hình redirect policy rõ (**NEVER** khi cần).
2. Biết built-in connection retry behavior của transport.
3. Phân biệt logical operation và socket-level attempts.
4. Pin max attempts cho 401 token refresh, 429/503 retry.

### 15.8. Cleanup trong finally, kể cả khi assertion fail

~~~java
server.start();
try {
    // enqueue, call, assert
} finally {
    server.shutdown();
}
~~~

Nếu mở ConnectionProvider/client resources riêng, đóng chúng trong teardown. Response body streams và DataBuffers phải được release theo API; shutdown server không tự đóng hết resources phía ứng dụng.

### 15.9. Fixture phải thất bại ở đúng tầng

Để test **200 malformed JSON**: gửi HTTP entity **framing hợp lệ**, Content-Type JSON, body cố ý thiếu cú pháp rồi assert decoder error.

Để test **truncated body**: đóng connection khi declared/expected entity chưa đủ, assert body-read/transport error. Không ép mọi truncation thành Jackson exception. Chỉ khác vài bytes trong fixture có thể thay đổi **loại lỗi đúng**; cần biết lỗi mình đang mô phỏng ở tầng nào.

## 16. Test retry, idempotency và không nuốt lỗi

### 16.1. Retry có làm thay đổi classification không?

Giả sử API GET trả 503, lần thứ hai 200:

~~~text
Attempt 1:
  HTTP 503, body zero bytes, Retry-After: 1
Attempt 2:
  HTTP 200, JSON Order hợp lệ
Final:
  SUCCESS_WITH_BODY, attempts=2
~~~

Test nên assert attempt 1 là **HTTP_ERROR(503)**, không phải EmptyBodyException; retry scheduler nhận hint và không phát retry khi max budget hết. Nếu endpoint không bật retry policy, số attempts phải bằng 1; không tự giả định retry mặc định.

### 16.2. Không tự retry malformed JSON như lỗi transient

Một 200 malformed JSON có thể là bug deterministic ở provider hoặc content corruption. Retry tự động cùng request vô hạn không sửa dữ liệu. Retry disposition mặc định thường **NEVER** hoặc policy riêng có giới hạn sau khi hiểu nguyên nhân; không coi mọi Jackson exception là network failure.

### 16.3. POST timeout và trạng thái UNKNOWN

~~~text
Client POST /payments
Server ghi nhận thanh toán
Response bị mất trước khi client thấy 201
Client nhận timeout
~~~

Không thể kết luận payment thất bại chỉ từ timeout. Test phải kiểm tra retry policy **không tạo POST lần hai với idempotency key mới**. Nếu provider hỗ trợ idempotency key, replay cùng key theo contract; nếu không, dùng reconciliation/status query.

### 16.4. 429 với body rỗng vẫn cần Retry-After

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(429)
        .setHeader("Retry-After", "2")
        .setBody(""));
~~~

Test policy không chỉ assert RATE_LIMITED; còn cần assert **Retry-After=2 seconds được parse** và giới hạn theo overall deadline, max attempts và quota. Nếu Retry-After là HTTP-date, dùng **Clock.fixed** cho parser test; không sleep wall-clock thật nếu chỉ kiểm tra công thức delay.

### 16.5. 401/403 không được trở thành empty

Một số APIs cố ý trả 404 thay vì 403 để tránh enumeration. Client phải theo contract. **401/403 rỗng** vẫn là authentication/authorization failure; Optional.empty blanket fallback có thể khiến application ghi sai resource không tồn tại.

### 16.6. Timeout, cancellation và retry budget

Nếu caller cancel:

~~~text
Caller canceled -> Stop new attempts -> Cancel in-flight HTTP/decoder
              -> Release body/pool lease -> Return cancelled outcome
~~~

Không biến cancellation thành generic 503 rồi retry. Trong reactive chain, cancellation thường là lifecycle signal, không phải một onError thông thường; test cần verify **subscription cancellation/cleanup**, không có side effects mới sau cancel.

### 16.7. Circuit breaker chỉ tính technical failures phù hợp

Một business 422/409 không nhất thiết báo provider down; một 503 hoặc response schema hỏng nghiêm trọng có thể được tính vào breaker theo policy. **Đừng ghi nhận mọi UpstreamHttpException hoặc UpstreamResponseException giống nhau** khi quyết định mở circuit. Test accepted/ignored categories theo operation và provider.

## 17. Observability và quy trình chẩn đoán lỗi phản hồi

### 17.1. Metrics nên có

| Metric/attribute | Câu hỏi trả lời | Không dùng làm label |
| --- | --- | --- |
| **client.http.status** | Status thật của response là gì? | Full URL/query chứa secret. |
| **client.failure.category** | HTTP, decode, empty, transport hay cancel? | Exception message raw. |
| **client.decode.failure_kind** | Invalid syntax/type/schema/charset/body limit? | Raw JSON payload. |
| **client.body.bytes_read** | Response thực có bao nhiêu bytes? | Response body. |
| **client.body.empty_count** | 200 no body tăng ở endpoint nào? | Order ID/user ID. |
| **client.http.error_body_missing** | Bao nhiêu HTTP errors có no body? | Vendor request ID cardinality cao. |
| **client.http.retry_attempts** | Có retry storm không? | Idempotency key. |
| **client.http.retry_after** | Server đề nghị chờ bao lâu? | Header raw không sanitize. |
| **client.http.response_time** | Latency headers và body consumption. | PII. |
| **client.http.pool_in_use/wait** | Error body có làm pool leak không? | Raw socket identifiers. |
| **client.http.cancelled** | Cancellation có được tôn trọng không? | Access token. |

Tên metrics chỉ là **mô hình thiết kế**, không phải bộ metric tự xuất từ mọi HTTP library. Labels nên low-cardinality: upstream group, operation/route template, method, status family, failure category. Cần phân biệt **HTTP 503** với **JSON decode failure trong 200** để SLO và alerts hữu ích.

### 17.2. Structured log an toàn

~~~text
event=outbound_response_invalid
upstream=orders-api
operation=getOrder
actual_http_status=200
content_type=application/json
decode_stage=JSON_PARSE
failure_code=UPSTREAM_RESPONSE_INVALID
trace_id=synthetic-trace-17
request_attempt=1
body_bytes=36
~~~

Không log raw body hoặc token; nếu phải chẩn đoán vendor issue, dùng correlation/request ID đã sanitize, trace ID và controlled debug procedure. Một exception của decoder có thể chứa đoạn JSON; không tự in toàn bộ cause message vào log công khai.

### 17.3. Khi gặp 503 với body rỗng

Thứ tự điều tra:

1. Ghi actual status **503** và response headers.
2. Kiểm tra có Retry-After hay không.
3. Xác định request có side effect/idempotency gì trước khi retry.
4. Xem upstream/gateway health, circuit breaker và error rate.
5. Xác nhận body rỗng có được contract cho phép ở error status.
6. Không đòi error JSON bắt buộc mới giữ được status.

### 17.4. Khi gặp 200 nhưng decode error

Thứ tự điều tra:

1. Xác nhận **actual status=200**, method/path/operation và final URI sau redirects.
2. Kiểm tra Content-Type và Content-Encoding.
3. Kiểm tra số bytes, body read completion/truncation.
4. Phân biệt JSON syntax, top-level type, missing required fields, business constraints.
5. So sánh provider schema/version và fixture gần nhất.
6. Kiểm tra proxy có trả HTML login hoặc error page 200 không.
7. Xác nhận client chưa cache response sai authorization/tenant.
8. Ghi failure category, cause class và support correlation ID; không log raw body.

### 17.5. Khi client trả null quá thường xuyên

Kiểm tra code có:

~~~java
try {
    return parseResponse();
} catch (Exception ignored) {
    return null;
}
~~~

hoặc trong Reactor:

~~~java
return webClient.get()
        .retrieve()
        .bodyToMono(OrderDto.class)
        .onErrorResume(any -> Mono.empty());
~~~

Hai pattern này che mất status/auth/decode failures. Hãy chuyển sang typed failure/outcome và chỉ cho phép absence ở **contract-defined 404 hoặc 204** tương ứng.

### 17.6. Status lỗi không tương đương outage của provider

Nếu một endpoint trả 422 cho input sai 5.000 lần, SLO **network availability** không nhất thiết suy giảm; nhưng nó có thể là application bug. Nếu 500 requests đều nhận 200 với JSON malformed, HTTP status success rate 100% nhưng **functional success rate gần 0**. Đo cả **HTTP status error ratio** và **contract-valid response ratio**, theo operation.

## 18. Các tình huống thực tế cần test khi tích hợp

### 18.1. Đồng bộ đơn hàng nhận 200 với body rỗng

Một batch đồng bộ gọi GET /v1/orders?page=20. Contract quy định 200 luôn trả object chứa **items** và **nextCursor**, kể cả items rỗng. Provider lỗi đột ngột trả 200 zero bytes:

~~~text
Naive client:
  responseBody == null -> new Page(items=[])
  -> mark page 20 completed
  -> stop scan
  -> mất dữ liệu từ page 20 trở đi.

Robust client:
  200 zero bytes -> UPSTREAM_RESPONSE_INVALID
  -> checkpoint vẫn ở page 19 đã commit
  -> job status PARTIAL/FAILED
  -> alert + bounded retry theo policy.
~~~

Test phải assert **không commit checkpoint page 20** khi không có response đúng schema. Việc body rỗng không nên tự chuyển thành một trang empty hợp lệ.

### 18.2. Xóa đơn hàng hợp lệ trả 204

Một API trả 204 sau DELETE. Client gọi bodyToMono(OrderDto.class) rồi dùng switchIfEmpty ném lỗi “upstream empty body”. Đây là bug **do áp sai no-body policy của GET cho DELETE**.

Test đúng:

~~~text
DELETE /v1/orders/ord-17
HTTP 204
No body
Expected: deletion accepted; no JSON decoder required.
~~~

Nhưng nếu server trả 404, application phải xử lý theo contract (có thể idempotent delete coi absence là acceptable, hoặc báo not found). Không coi mọi no-body response là success.

### 18.3. API thanh toán lỗi 422 nhưng error JSON bị hỏng

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json

{"code":"CARD_DECLINED",
~~~

Client có status 422, nhưng không đọc được vendor code đầy đủ. Theo contract, có thể map **PAYMENT_REJECTED_UNKNOWN_REASON** hoặc **UPSTREAM_ERROR_PAYLOAD_INVALID** với status=422, tùy policy. Không tự “đoán” CARD_DECLINED từ phần chuỗi chưa parse xong rồi ghi payment declined chắc chắn.

Test phải assert **HTTP status được giữ**, không phát PaymentSuccess và error body parser failure có trace.

### 18.4. Gateway 502 HTML với HTTP 200 sau redirect

Một proxy/SSO flow không được kiểm soát có thể:

~~~text
GET /v1/orders/ord-17
302 Location: /signin
GET /signin
200 Content-Type: text/html
~~~

Nếu HTTP client follow redirect tự động, status cuối 200 nhưng body là trang login. Test phải xác nhận **redirect policy**, final URI, Content-Type và yêu cầu token/session. Với backend integration, không nên chỉ assert status cuối 200 để nói đơn hàng tồn tại.

### 18.5. 429 không có JSON body

API giới hạn quota:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Length: 0
~~~

Client không được ném Jackson EOF rồi bỏ qua Retry-After. Test phải thấy **RATE_LIMITED(429)**, remaining deadline và quota budget. Nếu overall deadline còn 5 giây, không sleep 30 giây chỉ để cố retry ngay.

### 18.6. Download file có HTTP 200 nhưng checksum sai

Với endpoint tải file nhị phân, success decoder không phải Jackson. 200 và bytes nonempty vẫn có thể sai nếu checksum/content-type/truncated length không khớp. Test **body completeness/checksum** theo contract, không chuyển mọi payload thành String hoặc JSON. Logic này cũng áp dụng cho PDF/ZIP/signed object download.

### 18.7. WebClient 204 được coi là lỗi vì switchIfEmpty đặt sai tầng

~~~text
Mono<Void> deleteResponse = ...
deleteResponse.switchIfEmpty(error("body missing"))
~~~

**Mono<Void> success không phát onNext**, nên switchIfEmpty ở tầng này có thể tạo false failure. Hãy test reactive contract cụ thể và dùng **thenReturn(success marker)** hoặc **verifyComplete()** khi cần biểu diễn completion thành công.

### 18.8. Response 200 có JSON đúng nhưng tenant sai

~~~json
{"id":"ord-17","tenantId":"tenant-B","totalCents":1500}
~~~

Nếu request thuộc tenant-A, JSON có thể decode thành công nhưng dữ liệu **không được phép sử dụng**. Test schema/semantic/authorization context validation tại boundary, không coi decoder success là đủ. Điều này đặc biệt quan trọng khi HTTP response cache hoặc connection/user contexts dùng chung sai.

## 19. Các anti-pattern và cách sửa

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| **Assert chỉ HTTP 200 là success.** | 200 HTML/login/malformed JSON lọt qua. | Status + Content-Type + body + schema validation. |
| **Assert chỉ throws Exception.** | Bất kỳ lỗi cấu hình nào cũng làm test “pass”. | Assert typed category/status/cause/attempts. |
| **Parse success DTO trước status.** | 404 problem JSON thành Jackson error. | Kiểm tra status trước, error decoder riêng. |
| **Đọc error body bắt buộc mới hiểu 503.** | 503 zero bytes mất status. | Giữ actual HTTP status, body optional. |
| **Body rỗng nghĩa resource không tồn tại.** | 200-empty bị ngầm chuyển thành 404. | Contract-defined absence, không suy từ bytes. |
| **204 luôn bị coi là decode failure.** | DELETE hợp lệ báo lỗi. | Per-operation allowed statuses. |
| **Mọi 2xx đều hợp lệ.** | 204 bất thường ở GET Order bị chấp nhận. | Validate exact statuses theo endpoint. |
| **JSON null = zero bytes.** | Phân loại sai schema và missing content. | Test riêng JSON null, whitespace, no bytes. |
| **{} là Order hợp lệ vì parser không throw.** | Required fields null đi vào domain. | DTO validation. |
| **[] và body rỗng là một.** | Danh sách rỗng hợp lệ bị coi là failure. | JSON type + endpoint semantics. |
| **BodyToMono empty = not found toàn cục.** | 200-empty, 204, 404 bị trộn. | Branch status trước, switchIfEmpty có mục đích. |
| **onErrorResume(any -> Mono.empty()).** | 401/503/decoder lỗi bị nuốt. | Catch đúng category/status. |
| **RestClient.exchange tự xử lý 4xx như retrieve.** | 404 rơi vào success decoder. | Check status thủ công trong exchange. |
| **JDK send ném exception khi 404.** | Không kiểm tra response status. | Check HttpResponse.statusCode(). |
| **Đọc response bằng ofString() không giới hạn.** | OOM khi body lớn. | Bounded stream/codec policy. |
| **Chỉ tin Content-Length để giới hạn body.** | Chunked/compressed response vượt limit. | Limit bytes đọc và decompressed bytes. |
| **Retry mọi IOException/Jackson exception.** | Tải tăng, retry storm, duplicate side effects. | Classification + idempotency + budgets. |
| **Timeout một request bằng timeout toàn job.** | Nhiều requests cộng dồn vượt SLA. | End-to-end watchdog/deadline. |
| **HttpRequest.timeout bao mọi InputStream read.** | Body stream có thể treo sau send. | Body-read timeout/cancellation riêng. |
| **Mock server chỉ test parser mà không gửi socket.** | Không bắt status/header/cleanup bug. | HTTP integration tests với recorded requests. |
| **MockWebServer dùng port 8080 cố định.** | CI race/conflict. | server.start() port động. |
| **Dùng sleep để đợi test kết thúc.** | Flaky khi CI chậm. | Latches, time-bounded waits, StepVerifier. |
| **Truncated framing = malformed JSON.** | Cause/retry policy sai. | Test transport vs parser riêng. |
| **Không đóng InputStream khi decode fail.** | Pool leak/starvation. | try-with-resources/releaseBody. |
| **Log nguyên error JSON và stack trace.** | Lộ credentials/PII. | Redaction, safe error taxonomy. |
| **Kết luận mọi 4xx là lỗi người dùng.** | Client credentials/config failure bị che. | Context-aware mapping. |
| **304 coi là JSON object rỗng.** | Cache semantics sai. | Cache revalidation hoặc explicit unexpected status. |
| **HEAD Content-Length>0 đòi body.** | Báo lỗi giả. | HEAD không có content theo semantics. |
| **Không test cancellation.** | Retry/stream có thể tiếp tục sau caller hủy. | Verify cancellation và cleanup. |
| **Thành công vì test xanh nhưng failure labels sai.** | Production alerts và retry sai. | Assert category/status/retry disposition. |

### 19.1. Khi một test thất bại, hỏi gì?

1. Actual status/header trên socket có đúng fixture không?
2. Request method/URI/Accept/Authorization có đúng contract không?
3. HTTP client có auto-follow redirect hoặc connection retry không?
4. Body bị thiếu bytes thật hay decoder bị lỗi sau khi đọc đủ?
5. Content-Type/charset/encoding có đúng provider schema không?
6. DTO validation đã chạy chưa?
7. Outcome có giữ status và cause hay đã bị catch-all nuốt?
8. Response stream, connection và publisher có được cleanup không?
9. Test có phụ thuộc wall-clock/sleep hoặc shared MockWebServer queue không?
10. Logs/test reports có lộ thông tin nhạy cảm khi assertion fail không?

## 20. Checklist triển khai, bài tập và tài liệu tham khảo

### 20.1. Checklist cho HTTP client production

1. **Ghi rõ contract theo từng operation:** allowed statuses, success content type, required body và schema.
2. **Kiểm tra actual HTTP status trước khi parse success DTO**.
3. **Map HTTP 4xx/5xx độc lập với error-body parse success**, không để body lỗi rỗng mất status.
4. **Phân biệt transport failure (không có response) với HTTP error (có status)**.
5. **Tách 200 zero bytes, whitespace-only, JSON null, {}, [] và JSON string rỗng** trong test oracle.
6. **Chỉ chấp nhận 204/205/304/HEAD no-content theo HTTP semantics và endpoint contract**.
7. **Đừng coi GET Order 200 empty là NotFound** nếu contract cam kết Order JSON.
8. **Cho phép GET List 200 [] khi contract định nghĩa danh sách rỗng**.
9. **Kiểm tra Content-Type/charset/Content-Encoding theo provider contract**, từ chối HTML login masquerading as 200 JSON.
10. **Đọc success và error bodies có giới hạn**, không dựa đơn độc vào Content-Length.
11. **Áp decompressed-byte and parser nesting/string limits** phù hợp dữ liệu thực.
12. **Giữ cause của JSON syntax/type/schema validation**, nhưng không expose raw body hoặc secrets.
13. **Đóng InputStream/response resources ngay cả khi status/decoder ném exception**.
14. **Đặt connect, pool-acquire, response/read và overall deadlines** theo SLA; chú ý ofInputStream read sau send.
15. **Không retry malformed schema hoặc unknown HTTP status vô hạn**.
16. **Retry 429/503 theo Retry-After/idempotency/budget**, không retry POST mù quáng.
17. **Không đổi HTTP status 503 thành decoder failure mất status** khi body lỗi malformed.
18. **RestClient.retrieve có error handlers, exchange cần explicit status checks**; test đúng code path.
19. **WebClient phân biệt Mono.empty với Mono.error**, tránh blanket onErrorResume.
20. **Test WebClient 204 hợp lệ bằng Mono<Void> complete**, GET 200 empty bằng typed error.
21. **Test JDK HttpClient.send nhận 404/503 là HttpResponse**, không giả định status tự throw.
22. **Test malformed JSON với HTTP framing complete**, network truncation bằng fixture khác.
23. **Test Content-Length mismatch, socket reset, slow headers/body và cancellation** bằng network fault fixtures thích hợp.
24. **Test HTML problem/error responses**, không deserialize nhầm vào success DTO.
25. **Dùng JUnit 5 + MockWebServer/WireMock qua socket** và assert recorded method/path/headers/attempt count.
26. **Dùng port động, per-test queue, timeouts hữu hạn, finally cleanup** để CI ổn định.
27. **Kiểm thử codec/body limit dưới load**, không chỉ trên response 10 bytes.
28. **Có kiểm thử redirect policy**, không leak Authorization/Cookie sang origin khác.
29. **Redact access token, session cookie, PII, raw error payload và query secret** trong logs/traces/test output.
30. **Theo dõi functional response success**, không chỉ HTTP status success percentage.

### 20.2. Bài tập thực hành A: status và body độc lập

Dùng MockWebServer để trả lần lượt:

~~~text
1. HTTP 404, Content-Type application/problem+json, JSON hợp lệ.
2. HTTP 404, body zero bytes.
3. HTTP 503, Content-Type text/html, HTML page.
4. HTTP 503, Content-Type application/json, JSON malformed.
5. HTTP 200, Content-Type application/json, JSON hợp lệ.
~~~

Viết tests assert **status code** trong cả bốn error responses, không parse OrderDto, không retry ngầm. Với trường hợp 5, assert OrderDto được decode và validate. Không dùng một exception type chung không có status metadata.

### 20.3. Bài tập thực hành B: phân biệt no-content

Chạy ba requests:

~~~text
GET /v1/orders/ord-17 -> 200 body zero bytes: lỗi.
DELETE /v1/orders/ord-17 -> 204 no body: thành công.
GET /v1/orders/search -> 200 []: danh sách rỗng hợp lệ.
~~~

Thiết kế ba **test oracles khác nhau**. Không tạo một global rule “empty means success” hay “empty means failure”.

### 20.4. Bài tập thực hành C: decoder và schema

Tạo fixtures:

~~~text
200 application/json: {"id":"ord-17","totalCents":1500}
200 application/json: {"id":"ord-17","totalCents":
200 application/json: {"id":null,"totalCents":1500}
200 application/json: {"id":"ord-17","totalCents":"abc"}
200 text/html: <html>login</html>
200 application/json: null
~~~

Test phân biệt **success**, **JSON syntax failure**, **required-field validation**, **type mismatch**, **wrong media type** và **JSON null**. Không chỉ assert “exception được ném”; phải biết failure kind và actual status.

### 20.5. Bài tập thực hành D: socket truncation

Dùng MockWebServer **DISCONNECT_DURING_RESPONSE_BODY** hoặc fault proxy để ngắt khi chưa gửi đủ body. So sánh với fixture trả JSON sai cú pháp nhưng HTTP framing hoàn chỉnh. Test cả hai đều **không trả Order hợp lệ**, nhưng giữ nguyên phân loại body read/transport vs parser failure theo abstraction của ứng dụng.

### 20.6. Bài tập thực hành E: reactive behavior

Với WebClient, dùng StepVerifier:

~~~text
GET 200 JSON hợp lệ    -> expectNext(OrderDto), verifyComplete
GET 200 no body        -> expectError(UNEXPECTED_EMPTY_BODY)
GET 404 error JSON     -> expectError(HTTP_ERROR with status 404)
DELETE 204 no content  -> verifyComplete on Mono<Void>
GET 200 malformed JSON -> expectError(DECODE_ERROR with status 200)
~~~

Chứng minh **onErrorResume(any -> Mono.empty())** sẽ làm test sai nếu biến 503 thành completion rỗng. Sau đó sửa bằng error mapping theo exact status.

### 20.7. Câu hỏi tự kiểm tra

1. Vì sao HTTP 404 và 200 zero bytes không nên cùng trả Optional.empty mặc định?
2. Một HTTP 503 body rỗng có còn là HTTP error không?
3. Vì sao cần kiểm tra status trước khi decode success DTO?
4. 200 với body null (JSON literal) khác 200 zero bytes thế nào?
5. Khi nào **[]** là một success representation?
6. Vì sao một **{}** có thể parse được nhưng vẫn vi phạm schema?
7. HEAD 200 có Content-Length 123 có cần gửi 123 body bytes không?
8. 204 và 205 khác 200 JSON như thế nào?
9. 304 không có body được xử lý đúng trong client có cache ra sao?
10. Khi GET Order trả 204 trái contract, test nên kỳ vọng gì?
11. HTTP 200 trả text/html login page có nên được coi success không?
12. JSON malformed với HTTP framing hoàn chỉnh khác socket reset giữa body thế nào?
13. Nếu HTTP 422 có error JSON malformed, cần giữ metadata gì?
14. Trường hợp nào Jackson decode không ném exception nhưng DTO vẫn không hợp lệ?
15. FAIL_ON_TRAILING_TOKENS kiểm tra loại payload nào?
16. Vì sao Content-Length không đủ để giới hạn memory?
17. Compressed entity hỏng và JSON syntax hỏng có cùng nguyên nhân không?
18. JDK HttpClient.send có tự throw khi status 404 không?
19. RestClient.retrieve và RestClient.exchange khác nhau ra sao khi gặp 404?
20. Vì sao WebClient bodyToMono có thể hoàn tất empty khi 200 no body?
21. Mono<Void> hoàn tất empty có thể là thành công trong trường hợp nào?
22. Khi nào cần gọi response.releaseBody() ở WebClient?
23. Một 429 không có body có thể cung cấp Retry-After ở đâu?
24. Vì sao không được retry POST payment sau timeout mà không có idempotency/reconciliation?
25. Cần assert những thông tin gì ngoài exception class?
26. Test nào kiểm tra resource cleanup sau decode error?
27. Vì sao MockWebServer nên dùng port động và queue riêng từng test?
28. Virtual time có làm HTTP socket body delay trôi nhanh không?
29. Khi provider trả 200 JSON sai tenant, lỗi nằm ở tầng nào?
30. Vì sao HTTP success ratio 100% vẫn có thể đồng nghĩa ứng dụng thất bại gần toàn bộ?

**Kết luận:** Một HTTP client tin cậy **không đánh đồng status, body và decoder**. HTTP status là dữ kiện protocol; body có thể hợp lệ không có nội dung, rỗng trái contract, JSON malformed, schema sai hoặc chưa được chuyển đủ qua mạng. Kiểm thử phải viết đúng **allowed status/body contract theo method/endpoint**, kiểm tra Content-Type và bytes thực, phân biệt **200 empty** với **204 valid**, giữ **404/503** kể cả khi error body không giải mã được, và chứng minh **JDK HttpClient, RestClient, WebClient** phát outcome tương ứng. Dùng test server qua socket, bounded body readers/codecs, giới hạn deadline/retry, cleanup và redaction để kết quả đúng cả khi mạng và nhà cung cấp hành xử bất thường.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — status classes, 204/205/304, HEAD, methods, Retry-After và representation.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) — message framing, Content-Length và transfer coding.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) — stream/data frames, resets và multiplexing.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — 304 revalidation, caching và validators.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — application/problem+json và error representation.
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259) — JSON syntax và encoding.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585) — 429 Too Many Requests.
- [OWASP — Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html) — safe error handling và tránh tiết lộ secrets.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — log sanitization, redaction và telemetry.
- [Java SE 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — send/sendAsync, timeouts và redirect policy.
- [Java SE 21 — HttpResponse](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html) — statusCode, headers, body và URI.
- [Java SE 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — ofString, ofByteArray và ofInputStream.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient retrieve/exchange, status handling và request factories.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — retrieve, exchangeToMono, response processing và codecs.
- [Spring WebFlux — Data Buffers and Codecs](https://docs.spring.io/spring-framework/reference/web/webflux/reactive-spring.html) — response buffering và reactive handling.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — connection pools, TLS, response timeout và HTTP/2.
- [Project Reactor — Reference](https://projectreactor.io/docs/core/release/reference/) — Mono/Flux, error handling, cancellation và StepVerifier concepts.
- [Jackson Databind](https://github.com/FasterXML/jackson-databind) — JSON mapping, deserialization features và validation boundaries.
- [Jackson Core](https://github.com/FasterXML/jackson-core) — streaming parser và StreamReadConstraints.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/) — HTTP socket testing với recorded requests và scripted responses.
