# Kiểm thử phương thức, status code, header và thương lượng nội dung

Một API có thể trả đúng dữ liệu JSON ở trường hợp thành công nhưng vẫn vi phạm hợp đồng tích hợp: `POST` tạo tài nguyên lại trả `200` thay vì `201` như tài liệu; endpoint không hỗ trợ `DELETE` trả `404` thay vì lỗi method thích hợp; `401` không có `WWW-Authenticate`; client gửi `Content-Type: text/plain` nhưng server âm thầm parse như JSON; hoặc server trả XML trong khi client chỉ chấp nhận JSON. Những sai khác này khiến SDK xử lý nhầm nhánh, cache dùng sai dữ liệu, client retry không an toàn và đối tác gặp lỗi chỉ sau khi triển khai.

**Kiểm thử hợp đồng HTTP** phải xác minh **phương thức, trạng thái, header và nội dung được thương lượng như một chỉnh thể**. Một assertion “response trả 2xx” hay “body khớp schema” chưa đủ. Ta cần xem request có được phép hay không, status phản ánh đúng điều xảy ra, header có đủ thông tin để client tiếp tục, media type có đúng lựa chọn, và behavior có nhất quán ở các trường hợp lỗi.

Bài thuộc chương **Kiểm thử hợp đồng và đánh giá chất lượng thiết kế** của module **INTEGRATION_API_FUNDAMENTALS**. Theo mục tiêu học xây nền tảng thiết kế API như hợp đồng giao tiếp giữa các hệ thống, nội dung kết hợp mô hình request-response, HTTP, lỗi, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích để xây bộ kiểm thử có thể chạy lặp lại khi server, gateway, SDK hoặc phiên bản API thay đổi.

Sau bài học, người học có thể lập ma trận method/status/header, phân biệt `Accept` với `Content-Type`, kiểm thử server-driven content negotiation, xác nhận các trường hợp `204` và `304` không có body, phân loại lỗi `405/406/415`, kiểm tra authorization/cache/retry headers và tổ chức test tự động phát hiện *contract drift*.

## 1. Kiểm thử hợp đồng không chỉ là kiểm thử dữ liệu

Giả sử tài liệu cho endpoint `POST /v1/orders` nêu rằng khi tạo đơn thành công, server trả `201 Created`, header `Location` trỏ tới đơn vừa tạo và body theo schema `Order`. Một test chỉ kiểm tra `response.body.id` tồn tại có thể **không phát hiện** server chuyển sang `200 OK` hoặc bỏ header `Location`.

| Khía cạnh | Câu hỏi của client | Tín hiệu cần kiểm tra |
|---|---|---|
| **Method** | Tôi được gọi GET/POST/PATCH/DELETE ở đây không? | Method thực tế; `405` và `Allow` khi thích hợp |
| **Status** | Server đọc, tạo, tiếp nhận, xóa hay từ chối thao tác? | `200/201/202/204/304/4xx/5xx` theo từng nhánh |
| **Headers** | Tôi tìm tài nguyên, xác thực, cache hoặc retry bằng cách nào? | `Location`, `WWW-Authenticate`, `ETag`, `Retry-After`, `Vary`... |
| **Media type** | Đây có phải dạng biểu diễn tôi hiểu? | Request `Content-Type`; response `Content-Type` |
| **Negotiation** | Server đã xét sở thích/khả năng tôi khai báo chưa? | `Accept`, `Accept-Language`, `Accept-Encoding` và response metadata |
| **Semantics** | Có tác dụng phụ trùng, cập nhật sai hoặc truy cập trái quyền không? | DB/business postcondition, authorization, idempotency |
| **Compatibility** | SDK/client cũ còn giao tiếp được chứ? | Test thực với version cũ, không chỉ spec mới |

Một thay đổi có thể vượt qua schema validator nhưng vẫn phá client: response `202` với body hợp lệ không đồng nghĩa công việc đã hoàn tất như `201` trước đó; hoặc bỏ `Retry-After` làm thư viện đối tác thử lại quá sớm.

### 1.1. Những mức kiểm thử bổ sung cho nhau

| Mức test | Phát hiện tốt | Không tự đảm bảo |
|---|---|---|
| **Static OpenAPI lint** | Operation thiếu mô tả response/header, schema trùng lặp, định nghĩa khó hiểu | Server có thực sự trả như vậy không |
| **Schema validation** | Kiểu, required, bounds, media type/schema sai | Side effect, status/header, retry đúng |
| **Provider integration test** | Endpoint thật với DB/test dependencies | Mọi behavior ở gateway/CDN và SDK khác |
| **Consumer contract test** | Những tương tác mà client phụ thuộc | Tất cả nhánh hoặc an toàn nghiệp vụ nếu fixture thiếu |
| **End-to-end qua gateway** | TLS, auth, proxy, CORS, nén, routing, caching | Chứng minh tất cả race/chaos |
| **Semantic/failure test** | Idempotency, trạng thái cuối, lỗi mạng/timeout | Tương thích mã nguồn SDK nếu không build client |

Nên kết hợp nhiều mức, mỗi mức có mục đích rõ. Không biến một API smoke test thành bằng chứng rằng toàn bộ hợp đồng đã đúng.

## 2. Dựng contract mẫu cho một API đơn hàng

Bài sử dụng endpoint giả định trong miền ví dụ `api.example.test`:

| Endpoint | Method dự kiến | Ý nghĩa |
|---|---|---|
| `/v1/orders` | `GET` | Liệt kê đơn được phép xem |
| `/v1/orders` | `POST` | Tạo đơn mới |
| `/v1/orders/{orderId}` | `GET` | Đọc một đơn |
| `/v1/orders/{orderId}` | `HEAD` | Lấy metadata khi có hỗ trợ tương ứng |
| `/v1/orders/{orderId}` | `PATCH` | Cập nhật một phần theo quy tắc |
| `/v1/orders/{orderId}` | `DELETE` | Hủy/xóa theo contract cụ thể |
| `/v1/orders/{orderId}` | `OPTIONS` | Hỏi khả năng/metadata protocol khi được hỗ trợ |

Giả định của bài:

- Các response thành công biểu diễn order dùng `application/json`.
- Lỗi nghiệp vụ có cấu trúc dùng `application/problem+json`.
- Request tạo/cập nhật JSON dùng `application/json`, còn PATCH có thể công bố một media type riêng nếu triển khai.
- Token Bearer và quyền tenant được kiểm tra tại server.
- Khi tạo đồng bộ thành công, contract chọn `201` kèm `Location`.
- Khi job dài, một endpoint khác có thể chọn `202` và status URL.

Đây là **hợp đồng minh họa để tạo test**. HTTP không bắt buộc mọi API POST luôn trả 201, DELETE luôn trả 204, hay mọi API luôn có PATCH. Test phải theo **hành vi đã công bố và HTTP Semantics**, không ép mã trạng thái theo một quy tắc REST cứng nhắc.

### 2.1. Một request và response thành công

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: "order-demo-810"

{
  "clientOrderRef": "client-810",
  "currency": "VND",
  "items": [{"sku": "SKU-01", "quantity": 2}]
}
```

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_810
Content-Type: application/json
Cache-Control: no-store

{
  "id": "ord_810",
  "status": "reserved",
  "currency": "VND",
  "items": [{"sku": "SKU-01", "quantity": 2}]
}
```

Một test đủ tốt không chỉ so `201` và body:

1. Header `Location` là URI phù hợp với đơn vừa tạo.
2. Client được phép `GET` tài nguyên đó và nhận đúng ID.
3. Tác dụng tạo chỉ xảy ra một lần đối với một ý định/idempotency key.
4. `Content-Type` phản ánh đúng representation trả về.
5. Header cache và quyền không vô tình chia sẻ dữ liệu đơn hàng riêng tư.
6. Request sai loại dữ liệu, sai quyền, trùng key hay hết tồn kho có lỗi riêng đúng contract.

## 3. Lập ma trận method theo resource

HTTP method có **ngữ nghĩa**, không chỉ là tên route.

| Method | Safe theo HTTP | Idempotent theo HTTP | Kiểm thử trọng tâm |
|---|---|---|---|
| `GET` | Có | Có | Không yêu cầu thay đổi nghiệp vụ, trả representation/metadata đúng |
| `HEAD` | Có | Có | Như GET về metadata theo quy định, **không có response body** |
| `OPTIONS` | Có | Có | Khả năng giao tiếp, CORS/preflight nếu áp dụng |
| `POST` | Không | Không mặc định | Contract tạo/thực thi, 201/202/200, idempotency nếu hỗ trợ |
| `PUT` | Không | Có | Lặp request cùng biểu diễn không tạo thêm tác dụng dự kiến |
| `PATCH` | Không | Không mặc định | Media type của patch, điều kiện concurrency, semantics của patch |
| `DELETE` | Không | Có | Tác dụng cuối, trạng thái sau nhiều lần xóa |
| `TRACE` | Có theo semantics HTTP | Có | Thường bị vô hiệu hóa ở API công khai vì bảo mật; không mặc định bật |

**Safe/idempotent mô tả ngữ nghĩa yêu cầu**, không cam kết một triển khai đã tuân thủ. Nếu `GET /v1/payments/charge` thực sự thu tiền, API đã vi phạm kỳ vọng safe; kiểm thử phải phát hiện side effect đó, không chỉ thấy status 200.

### 3.1. Phân biệt method tồn tại và method được phép trên một target

Nếu server nhận một **method đã biết** nhưng không được phép trên target resource, thông thường trả:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PATCH, DELETE
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/method-not-allowed",
  "title": "Phương thức không được hỗ trợ tại tài nguyên này",
  "status": 405
}
```

Với response `405`, **server bắt buộc phải gửi header `Allow`** liệt kê những method hiện được phép cho target resource theo HTTP Semantics.

Cần phân biệt:

- `405 Method Not Allowed`: method được server nhận diện nhưng không được phép trên target.
- `501 Not Implemented`: server không hỗ trợ chức năng cần để thực hiện method đó; không phải cách thông thường để báo “route này không cho POST”.
- `404 Not Found`: target không tìm thấy hoặc server không muốn tiết lộ sự tồn tại; một số API cố ý che resource trái quyền.
- `401/403`: xác thực hoặc phân quyền; có thể được xét trước khi công bố khả năng method để tránh lộ tài nguyên.

Vì quyền và trạng thái tài nguyên ảnh hưởng tới khả năng công bố, test 405/Allow phải dùng **fixture có quyền thích hợp** và scope rõ. Không suy rằng mọi request sai method bất kể caller đều phải nhận 405 thay vì 401/403/404.

### 3.2. Allow và CORS Access-Control-Allow-Methods không giống nhau

`Allow` là thông tin về method được phép trên target, đặc biệt bắt buộc trong `405`.

`Access-Control-Allow-Methods` là header thuộc **CORS**, dùng trong trao đổi với browser khi xét cross-origin request, thường xuất hiện trên preflight response. Nó không thay cho `Allow` trong 405 và không tự chứng minh authorization của API.

Hai bài test riêng:

```http
OPTIONS /v1/orders/ord_810 HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type
```

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, HEAD, PATCH, DELETE, OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Vary: Origin
```

Đây là **một contract CORS minh họa**, không phải mọi preflight đều trả 204. CORS trong browser còn phụ thuộc credentials mode, các header yêu cầu, origin và cache policy. Test phải kiểm tra **origin không được phép bị từ chối theo chính sách**; không lấy sự hiện diện của CORS header để thay việc server kiểm tra token/quyền.

## 4. Kiểm thử GET và HEAD

Với `GET /v1/orders/ord_810` thành công:

```http
GET /v1/orders/ord_810 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-810-v7"
Cache-Control: private, no-cache

{"id":"ord_810","status":"reserved"}
```

Những assertion cần có:

- `GET` trả resource mà caller có quyền đọc.
- Status 200 và response media type đúng mô tả.
- Body khớp schema và trạng thái nghiệp vụ.
- `ETag`, nếu có, phản ánh selected representation được phép.
- Không phát side effect nghiệp vụ như tạo đơn/thu tiền do GET.
- Khi không tìm thấy hoặc không được phép, trả lỗi/visibility theo contract.

Với `HEAD` trên cùng target, server nên cung cấp metadata tương ứng với GET theo ngữ nghĩa HTTP, **không gửi nội dung response**.

```http
HEAD /v1/orders/ord_810 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-810-v7"
Cache-Control: private, no-cache
```

**Không assert rằng mọi header của HEAD phải byte-for-byte giống GET**: HTTP cho phép một số header được bỏ qua khi giá trị chỉ có thể xác định trong lúc tạo content. Cần kiểm tra những metadata có hợp đồng và những nghĩa vụ của HEAD.

### 4.1. Test GET/HEAD có điều kiện

```http
GET /v1/orders/ord_810 HTTP/1.1
Authorization: Bearer <access-token>
If-None-Match: "order-810-v7"
Accept: application/json
```

Nếu validator hiện tại còn khớp và request nếu không có precondition sẽ thành công, server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "order-810-v7"
Cache-Control: private, no-cache
```

`304` **không có body**; client/cache tái sử dụng representation đã lưu tương ứng. Nếu token bị thu hồi, server vẫn phải kiểm tra quyền và không dùng 304 để xác nhận dữ liệu trái quyền.

Test thêm:

| Tình huống | Kết quả cần kiểm tra |
|---|---|
| Không gửi validator | `200`, GET có body |
| Gửi `If-None-Match` khớp | `304`, không body |
| Gửi ETag cũ | `200`, body/ETag mới |
| Gửi weak ETag tương đương | Weak comparison áp dụng cho `If-None-Match` |
| Gửi `If-Modified-Since` | `304/200` theo mốc đã sửa và hợp đồng |
| Gửi cả hai | `If-None-Match` được ưu tiên; bỏ qua `If-Modified-Since` |
| Gửi HEAD có điều kiện | Không body dù `200` hoặc `304` |
| Caller không có quyền | Không phản hồi 304 chỉ vì biết ETag |

## 5. Kiểm thử POST: tạo thành công, tiếp nhận bất đồng bộ và xử lý lặp

Không phải mọi POST đều có một mã thành công giống nhau.

| Ý nghĩa operation | Status có thể hợp lý | Điều phải kiểm thử |
|---|---|---|
| Tạo tài nguyên mới | `201 Created` | Resource ID/URI, body và side effect đã chốt theo contract |
| Đã chấp nhận công việc dài | `202 Accepted` | Chưa coi như hoàn tất; có cách tra cứu job/status |
| Thực thi thao tác và trả kết quả tức thời | `200 OK` | Kết quả đúng nghiệp vụ |
| Thực thi thao tác thành công nhưng không trả content | `204 No Content` | Không có response body |
| Request không đạt điều kiện | `400/409/422` theo hợp đồng | Không tạo tác dụng không mong muốn |
| Rate limit/quá tải | `429/503` khi phù hợp | Backoff/retry semantics và bảo đảm side effect |

### 5.1. Kiểm thử 201 và Location

`201 Created` cho biết request đã được thực hiện và tạo một hoặc nhiều tài nguyên. Header `Location` **thường được dùng** để chỉ tài nguyên chính vừa được tạo; tùy ngữ nghĩa chuẩn, không phải mọi 201 bắt buộc có Location. Nếu **contract của API đã cam kết Location**, test phải assert nó.

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_810
Content-Type: application/json

{"id":"ord_810","status":"reserved"}
```

Test:

1. Location hợp lệ theo contract, không trỏ tới miền lạ.
2. ID trong response nhất quán với resource tại Location.
3. Không có hai order cho một request tạo đơn hợp lệ và cùng ý định khi retry an toàn.
4. Response đúng schema/status được OpenAPI công bố.
5. Nếu client không có quyền GET resource sau khi tạo, đó phải là lựa chọn được mô tả rõ, không phải lỗi phân quyền tình cờ.

### 5.2. Kiểm thử 202 khác 201

Ví dụ công việc xuất báo cáo:

```http
POST /v1/report-jobs HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{"reportType":"sales","month":"2026-11"}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/report-jobs/job_810
Content-Type: application/json

{"jobId":"job_810","status":"queued"}
```

Test phải khẳng định **202 chỉ là đã tiếp nhận để xử lý**, không có nghĩa file báo cáo hoặc kết quả nghiệp vụ đã sẵn sàng. Client theo dõi trạng thái, không POST lại để “làm xong nhanh hơn”.

### 5.3. Kiểm thử idempotency khi API có hỗ trợ

Với endpoint tạo đơn có `Idempotency-Key`, tạo ít nhất các ca:

- Hai POST cùng key và **cùng payload**: không tạo hai tài nguyên hay hai side effect.
- Request đầu hoàn tất nhưng mất response: retry cùng key lấy lại kết quả/tham chiếu theo contract.
- Cùng key nhưng payload khác: từ chối mismatch, không âm thầm tạo đơn khác.
- Hai request cùng key tới **đồng thời**: atomic claim, không có race tạo trùng.
- Khóa khác nhau đại diện ý định thực sự khác: áp ràng buộc nghiệp vụ riêng, không mặc định gộp.
- Key hết TTL và trạng thái chưa rõ: tra cứu/đối soát thay vì tự tạo ý định mới.

Không đánh giá idempotency chỉ bằng HTTP status; phải kiểm tra **số đơn, charge hoặc thông báo thực tế**.

## 6. PUT, PATCH và DELETE cần được kiểm tra theo ngữ nghĩa

### PUT

Theo HTTP, PUT có ngữ nghĩa lũy đẳng về tác dụng được yêu cầu. Test gửi **cùng request nhiều lần** và so trạng thái đích sau mỗi lần; không yêu cầu response status mọi lần giống nhau.

Ví dụ lần đầu tạo resource qua PUT có thể trả `201`, lần sau thay/ghi lại có thể trả `200` hoặc `204` tùy hợp đồng. **Tác dụng mong muốn** phải tương đương một lần, dù log/metrics kỹ thuật có thể tăng.

### PATCH

PATCH không mặc định lũy đẳng. Phân biệt:

```json
{"status":"disabled"}
```

với:

```json
{"incrementBy":1}
```

Nếu business contract định nghĩa “đặt status thành disabled”, thao tác có thể lũy đẳng. Nếu là “tăng bộ đếm”, retry có thể tăng hai lần. Test phải xác định patch format và semantics; ví dụ `application/merge-patch+json` khác `application/json-patch+json`.

Nếu endpoint hỗ trợ PATCH, có thể công bố media type được chấp nhận qua header `Accept-Patch`, thường trên OPTIONS hoặc response thích hợp. RFC 5789 mô tả header này; không nhầm nó với request `Accept` để chọn response media type.

```http
OPTIONS /v1/orders/ord_810 HTTP/1.1
Host: api.example.test
```

```http
HTTP/1.1 204 No Content
Allow: GET, HEAD, PATCH, DELETE, OPTIONS
Accept-Patch: application/merge-patch+json
```

Response này là **ví dụ**; `Accept-Patch` không phải header bắt buộc trên mọi API. Nếu tài liệu nói server hỗ trợ `application/merge-patch+json` mà backend lại chỉ nhận `application/json`, đó là contract drift.

### DELETE

Một contract có thể trả `204 No Content` cho DELETE thành công:

```http
DELETE /v1/orders/ord_810 HTTP/1.1
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 204 No Content
```

Test lần gọi sau theo contract: có thể trả `404` hoặc một status khác, nhưng **tác dụng đích vẫn là tài nguyên không còn được phục vụ theo ngữ nghĩa đã công bố**. Nếu DELETE thực chất khởi tạo job hủy hoặc hoàn tiền bất đồng bộ, cần phân biệt trạng thái tiếp nhận với trạng thái nghiệp vụ cuối.

**Không mặc định DELETE là thao tác “xóa vật lý trong DB”**. Nó có thể vô hiệu hóa, hủy theo state machine, hoặc bắt đầu lifecycle khác — mọi tác dụng phải được mô tả và kiểm thử.

## 7. Đọc status code theo nhóm rồi theo hợp đồng cụ thể

| Nhóm | Ý nghĩa tổng quát | Kiểm thử cần chú ý |
|---|---|---|
| `1xx` | Thông tin trung gian | Client/gateway xử lý theo protocol, không xem là kết quả cuối |
| `2xx` | Request đã được xử lý thành công theo status cụ thể | `200/201/202/204/206` có nghĩa khác nhau |
| `3xx` | Điều hướng hoặc xử lý cache/conditional | `301/302/307/308`, `304` với điều kiện |
| `4xx` | Client-side error theo ngữ nghĩa HTTP | Validation, quyền, method, negotiation, precondition, quota |
| `5xx` | Server không thể hoàn tất request như mong muốn | Không mặc định side effect chưa xảy ra |

Đừng assert chung “mọi `2xx` là thành công nghiệp vụ cuối” hoặc “mọi `5xx` đều an toàn retry”. Trước mỗi phép thử, xác định **tín hiệu nào cho biết tác dụng thực sự đã hoàn tất**.

### 7.1. Các trạng thái nên có test riêng

| HTTP | Diễn giải chính | Ví dụ/assertion |
|---|---|---|
| `200 OK` | Request thành công và trả representation theo method | GET có body hợp schema |
| `201 Created` | Có tài nguyên được tạo | POST tạo, Location nếu contract cam kết |
| `202 Accepted` | Đã được nhận xử lý, có thể chưa hoàn tất | Job ID/status URL, không coi done |
| `204 No Content` | Thành công, không có response content | Body thực sự rỗng |
| `206 Partial Content` | Trả một phần theo range request hợp lệ khi endpoint hỗ trợ | `Content-Range`, byte ranges đúng |
| `304 Not Modified` | Conditional GET/HEAD có thể dùng representation cũ | Không body, validators/metadata phù hợp |
| `400 Bad Request` | Request có vấn đề cú pháp/validation theo contract | Body lỗi, không side effect |
| `401 Unauthorized` | Thiếu/không có credentials hợp lệ | Có `WWW-Authenticate` challenge |
| `403 Forbidden` | Caller không có quyền | Không lộ nội dung/operation ngoài scope |
| `404 Not Found` | Target không tìm thấy hoặc không muốn tiết lộ | Visibility đúng policy |
| `405 Method Not Allowed` | Method không được phép trên target | **Có `Allow`** |
| `406 Not Acceptable` | Không có representation đáp ứng preference, server chọn từ chối | Kiểm tra Accept/contract |
| `409 Conflict` | Xung đột trạng thái hiện tại | Mã lỗi nghiệp vụ và hướng xử lý |
| `412 Precondition Failed` | If-Match/điều kiện HTTP không thỏa | Không cập nhật dữ liệu |
| `415 Unsupported Media Type` | Request representation format/content coding không được hỗ trợ | Không cố parse như format khác |
| `422 Unprocessable Content` | Nội dung cú pháp đúng nhưng không thể xử lý theo semantics | Business rule mã lỗi rõ |
| `429 Too Many Requests` | Vượt giới hạn tần suất | Quota, backoff, Retry-After khi có |
| `500/502/503/504` | Lỗi nội bộ/gateway/quá tải/timeout | Không suy ra transaction rollback |

`206` và điều kiện range chỉ cần kiểm thử ở endpoint có hợp đồng hỗ trợ tải từng phần. Không cần ép mọi JSON endpoint phải trả 206.

### 7.2. Status là một phần version/compatibility

Nếu server trước trả `201` sau khi tạo và nay đổi thành `202` khi xếp job, dù body mới vẫn có `orderId`, đó có thể là **semantic breaking change**. SDK cũ có thể đánh dấu đơn hoàn tất quá sớm. Vì thế test status cần được lưu trong contract regression suite, không chỉ ghi nhận ở snapshot tùy ý.

## 8. Test tính không có body của 204 và 304

Hai status này rất dễ bị framework hoặc middleware xử lý sai.

```http
HTTP/1.1 204 No Content
```

```http
HTTP/1.1 304 Not Modified
ETag: "order-810-v7"
```

**Không gửi JSON rỗng như `{}` hay `[]`.** Status 204/304 không có response content. Tuy vậy, các header metadata vẫn có thể xuất hiện theo quy tắc HTTP.

Mã test không nên giả định `Content-Length: 0` là luôn bắt buộc: HTTP có quy tắc riêng cho Content-Length trên 204/304 và một số framework quản lý header này tự động. Test cần kiểm tra **không có byte body**, không buộc một header sai.

```javascript
const response = await fetch(resourceUrl, {
  method: "DELETE",
  headers: { Authorization: "Bearer <test-token>" }
});

if (response.status !== 204) {
  throw new Error("Contract yêu cầu 204 cho DELETE thành công");
}

const body = await response.arrayBuffer();
if (body.byteLength !== 0) {
  throw new Error("204 không được có response body");
}

// Không gọi response.json() trên 204.
```

Với `304`, test thêm điều kiện trước đó thực sự khớp validator, representation đã được lưu và cache không dùng sai biến thể/tenant.

## 9. Header là điều kiện của contract, không phải đồ trang trí

Một header bị bỏ sót có thể làm client không thể hoàn thành workflow dù body vẫn hợp lệ.

| Header | Vai trò | Test khi nào |
|---|---|---|
| `Content-Type` | Media type của representation trong message | Response có body, request có body |
| `Accept` | Preference về response media type trong request | Multiple representations/406 |
| `Location` | URI đích, thường tài nguyên vừa tạo/job | POST tạo hoặc chuyển hướng khi contract dùng |
| `WWW-Authenticate` | Challenge xác thực | **Bắt buộc trên 401** |
| `Authorization` | Credential trong request | Tất cả protected operations |
| `Allow` | Methods được phép | **Bắt buộc trên 405** |
| `Accept-Patch` | Patch document media types hỗ trợ | PATCH capability nếu contract công bố |
| `ETag` | Validator cho representation | GET/HEAD/304, conditional read |
| `Last-Modified` | Validator dựa trên thời gian | Conditional GET khi contract dùng |
| `Cache-Control` | Cache policy | Public/private/no-store/no-cache |
| `Vary` | Các request headers ảnh hưởng response selection | Ngôn ngữ, encoding, origin, media type |
| `Retry-After` | Gợi ý thời điểm thử lại hoặc delay | 429/503/3xx khi phù hợp |
| `Content-Encoding` | Content coding thực tế của representation | Nén gzip/br |
| `Content-Language` | Ngôn ngữ được chỉ định cho representation | Khi API thương lượng ngôn ngữ |
| `Content-Range` | Phạm vi dữ liệu trả về | 206/416 khi hỗ trợ Range |
| `Access-Control-Allow-Origin` | Chính sách CORS ở browser | Cross-origin và preflight |
| `Idempotency-Key` | Nhận diện ý định lặp (request, theo hợp đồng) | POST có side effect và retry |
| `ETag/If-Match` | Bảo vệ cập nhật đồng thời | PUT/PATCH/DELETE có precondition |

**Không phải mọi header trong bảng đều bắt buộc ở mọi response.** Hãy phân biệt nghĩa vụ HTTP chuẩn với lựa chọn bổ sung mà API công bố. Một header chỉ được yêu cầu khi thuộc điều kiện kiểm thử hoặc khi chuẩn yêu cầu trong trường hợp tương ứng.

### 9.1. 401 và WWW-Authenticate

Ví dụ một resource yêu cầu Bearer token:

```http
GET /v1/orders/ord_810 HTTP/1.1
Accept: application/json
```

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/auth-required",
  "title": "Cần xác thực",
  "status": 401
}
```

Theo HTTP, server tạo 401 phải gửi **ít nhất một challenge** phù hợp trong `WWW-Authenticate`. Test kiểm tra:

- Header có và cú pháp cơ bản đúng.
- Không trả nội dung riêng tư.
- Lỗi do thiếu/sai credential khác với thiếu quyền của credential hợp lệ.
- Header không đưa raw token, mật khẩu hoặc bí mật vào response.
- Phương thức/realm/scope đi kèm tuân giao thức xác thực API thực tế.

`403 Forbidden` thường báo đã hiểu request nhưng không cho phép; không nhất thiết có challenge. Một số API dùng 404 để tránh tiết lộ resource trái quyền. Test phải tuân chính sách này và không dùng response khác nhau làm kênh enumeration.

### 9.2. 429, 503 và Retry-After

`Retry-After` có hai dạng: số giây delay hoặc HTTP-date.

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Đã vượt giới hạn yêu cầu",
  "status": 429
}
```

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Fri, 27 Nov 2026 10:30:00 GMT
```

Header này **không bắt buộc trên mọi 429/503**. Nếu API có cam kết trả nó trong các trường hợp nhất định, test phải kiểm tra parser và giá trị: delay-seconds không âm hoặc HTTP-date hợp lệ, giới hạn retry/timeout phù hợp.

**Retry-After không chứng minh POST trước đó chưa gây side effect**. Test độ tin cậy phải kết hợp method, idempotency và trạng thái nghiệp vụ, không chỉ thời gian chờ.

## 10. Content-Type và Accept giải quyết hai câu hỏi khác nhau

Đây là chỗ nhầm phổ biến nhất khi viết test API.

| Header | Chiều | Ý nghĩa |
|---|---|---|
| `Content-Type` | Gắn với content **đang gửi** trong request hoặc response | “Body của message này được biểu diễn theo media type gì?” |
| `Accept` | Client gửi trong request | “Tôi ưu tiên/chấp nhận response media type nào?” |
| `Accept-Language` | Client gửi trong request | “Tôi ưu tiên ngôn ngữ nào?” |
| `Content-Language` | Server trả khi áp dụng | “Representation được chỉ định cho ngôn ngữ nào?” |
| `Accept-Encoding` | Client gửi trong request | “Tôi chấp nhận content coding nào?” |
| `Content-Encoding` | Server mô tả content coding thực tế | “Body này đã được mã hóa/nén kiểu nào?” |

Ví dụ:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"clientOrderRef":"client-810","items":[{"sku":"SKU-01","quantity":2}]}
```

- `Content-Type: application/json` nói **body request là JSON**.
- `Accept: application/json` nói **client muốn response là JSON**.
- Hai header không thay thế nhau. Gửi `Accept` không khiến body request tự trở thành JSON.

### 10.1. Trường hợp thường dẫn tới 415 Unsupported Media Type

Server chỉ hỗ trợ request JSON nhưng client gửi:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: text/plain
Accept: application/json

{"clientOrderRef":"client-810"}
```

Theo contract chỉ nhận `application/json`, response thích hợp có thể là:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/unsupported-media-type",
  "title": "Định dạng request không được hỗ trợ",
  "status": 415
}
```

Test cần chắc rằng server không âm thầm parse body `text/plain` như JSON chỉ vì body “trông giống JSON”. Thêm ca thiếu `Content-Type` khi body tồn tại và ca dùng `application/xml` nếu không hỗ trợ.

### 10.2. 400 khác 415 và 422

Ba lỗi này có thể xuất hiện trên cùng endpoint nhưng khác nguyên nhân:

| Request | Vấn đề | Status thường dùng theo contract |
|---|---|---|
| `Content-Type: text/plain`, JSON-looking body | Media type không được hỗ trợ | `415` |
| `Content-Type: application/json`, body `{bad json` | JSON cú pháp sai | `400` |
| `Content-Type: application/json`, body có `quantity: 0` nhưng schema minimum 1 | Hợp cú pháp JSON, không đạt validation/semantics | `400` hoặc `422` theo hợp đồng |
| `Content-Type: application/json`, body hợp schema nhưng kho hết | Business state conflict | `409` hoặc lỗi được contract định nghĩa |

Không bắt buộc một API phân loại mọi schema validation thành 422. Điều cần kiểm tra là **phân loại đã công bố nhất quán** và client có thể phân biệt lỗi sửa request với lỗi chờ/thử lại.

`415` còn có thể liên quan **content coding của request không được server hỗ trợ**, không chỉ MIME/media type. Khi test upload nén, cần xem cả `Content-Encoding`.

## 11. Content negotiation: Accept và lựa chọn representation

Một client có thể chấp nhận nhiều media type với trọng số ưu tiên:

```http
GET /v1/orders/ord_810 HTTP/1.1
Accept: application/json;q=0.9, application/xml;q=0.4, */*;q=0.1
```

`q` là chất lượng ưu tiên trong phạm vi 0 đến 1 theo cú pháp HTTP; `q=0` nghĩa là **không chấp nhận** dạng tương ứng, và khi không ghi q thông thường mặc định 1.

Nếu server hỗ trợ cả JSON/XML, nó có thể chọn JSON phù hợp với khả năng và preference. Đừng viết test giản lược “chọn mục xuất hiện đầu tiên” mà bỏ qua `q`, độ cụ thể media range và quy tắc thương lượng.

### 11.1. Test matrix Accept

| Request Accept | Server hỗ trợ | Hành vi cần kiểm tra |
|---|---|---|
| `application/json` | JSON | Trả JSON, Content-Type phù hợp |
| `application/xml` | Chỉ JSON | Theo contract: có thể `406` hoặc fallback nếu server quyết định bỏ qua Accept theo HTTP |
| `application/json, application/xml;q=0.5` | JSON và XML | Chọn đúng theo thuật toán/contract |
| `application/json;q=0, application/xml;q=1` | Có XML | Không chọn JSON như dạng được client chấp nhận |
| `*/*` | JSON | JSON có thể được chọn |
| Không có Accept | JSON | Theo HTTP, client chấp nhận mọi media type; server dùng default được công bố |
| `application/*` | JSON | JSON có thể được chọn |
| Header Accept sai cú pháp | — | Xử lý theo HTTP parser và policy; không tùy tiện chọn format có rủi ro |

**406 Not Acceptable không phải lựa chọn duy nhất trong mọi tình huống**. HTTP cho phép origin, khi không có representation phù hợp preference, **trả 406** hoặc bỏ qua preference và trả một dạng khác theo quyết định của server. Do đó bài test “Accept XML nhưng chỉ có JSON → luôn phải 406” chỉ đúng nếu **API đã công bố chính sách strict negotiation**.

Để client tích hợp dự đoán được, nên **chọn và tài liệu hóa rõ**: API nghiêm ngặt 406 hay có fallback, fallback là gì, và response `Content-Type` luôn phải mô tả định dạng thật.

### 11.2. Ví dụ contract strict negotiation

Giả sử API chỉ trả JSON và cam kết từ chối yêu cầu chỉ chấp nhận XML:

```http
GET /v1/orders/ord_810 HTTP/1.1
Host: api.example.test
Accept: application/xml
```

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/not-acceptable",
  "title": "Không có biểu diễn phù hợp",
  "status": 406
}
```

Lỗi có định dạng `application/problem+json` ở đây là **quy ước riêng của API cho phản hồi lỗi**, không chứng minh server đã đáp ứng Accept XML. Cần tài liệu hóa chính sách lỗi/negotiation của API, nhất là với client chỉ có decoder XML.

Một hệ thống khác có thể bỏ qua preference và trả JSON; test theo chính sách đó nếu đây là hành vi đã cam kết. Cách nào cũng cần tránh **trả sai Content-Type** hoặc gửi body khác media type đã công bố.

## 12. Accept-Language, Content-Language và Vary

Nếu API trả thông điệp/mô tả đã địa phương hóa:

```http
GET /v1/catalog/products/sku_1 HTTP/1.1
Accept-Language: vi, en;q=0.5
Accept: application/json
```

Server có thể chọn tiếng Việt:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept-Language

{"id":"sku_1","name":"Áo khoác"}
```

Test các tình huống:

- Có ngôn ngữ hỗ trợ: nhận dữ liệu/metadata đúng ngôn ngữ.
- Ngôn ngữ không hỗ trợ: fallback hoặc `406` theo chính sách được công bố.
- Không có Accept-Language: default locale đúng hợp đồng.
- Nhiều ngôn ngữ với q-value: lựa chọn hợp lý theo thuật toán ứng dụng.
- Cache/CDN: `Vary: Accept-Language` nếu selection phụ thuộc header đó.

**Vary không cấp quyền truy cập và không tách tenant tự động**. Nếu response khác nhau theo danh tính, cần private/no-store hoặc cache partition theo danh tính đáng tin, không trông chờ `Vary` giải quyết authorization.

### 12.1. Chú ý nội dung lỗi được dịch

Một response Problem Details có `title/detail` theo ngôn ngữ người gọi vẫn nên có `type/code` ổn định. Client không được phân nhánh dựa vào câu chữ đã dịch.

Ví dụ:

```json
{
  "type": "https://api.example.test/problems/insufficient-stock",
  "title": "Không đủ tồn kho",
  "status": 409,
  "code": "INSUFFICIENT_STOCK"
}
```

Nếu title đổi sang tiếng Anh nhưng code giữ nguyên, SDK vẫn xử lý được. Test contract nên assert **machine-readable fields** và kiểm tra localization riêng, không cố khớp nguyên văn tất cả thông báo human-readable trừ khi đó là hợp đồng.

## 13. Accept-Encoding, Content-Encoding và nén

Client hỗ trợ gzip có thể gửi:

```http
GET /v1/catalog/products HTTP/1.1
Accept: application/json
Accept-Encoding: gzip
```

Server chọn representation được nén:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
ETag: "catalog-v12-gzip"
```

Body thực sự phải được nén theo gzip. Header `Content-Type: application/json` vẫn mô tả media type của nội dung **sau khi giải mã content coding**.

Test:

1. Giải nén body thành JSON có schema đúng.
2. `Content-Encoding` khớp bytes truyền thực tế.
3. Vary/cache key phân biệt các lựa chọn encoding khi cần.
4. Phản hồi không nén dùng strong ETag khác nếu bytes representation khác.
5. Nếu client ghi `Accept-Encoding: gzip;q=0, identity;q=1`, server không tự chọn gzip như một coding được chấp nhận.
6. Không nén dữ liệu bí mật với thông tin attacker kiểm soát trong bối cảnh gây side-channel; thiết kế bảo mật cần đánh giá riêng.

Một số client HTTP library **tự giải nén** và có thể thay đổi việc hiển thị header/content với code application. Kiểm thử “raw wire bytes” nên chạy ở tầng phù hợp; không assert gzip magic bytes trên body đã được thư viện tự giải nén.

## 14. Chọn representation variant và cache: kiểm thử tương thích

Nếu cùng URI có nhiều biểu diễn, validator/cache metadata phải gắn với **selected representation**.

| Variant | Nội dung khác nhau | Điều cần test |
|---|---|---|
| JSON vs XML | Media type | `Accept`, `Content-Type`, `Vary` khi thích hợp |
| VI vs EN | Ngôn ngữ | `Accept-Language`, `Content-Language`, `Vary` |
| Gzip vs identity | Content coding | `Content-Encoding`, `Accept-Encoding`, strong ETag |
| User A vs User B | Dữ liệu/quyền | Auth, private cache, không rò rỉ |
| Version/schema qua media type | Tập field/ngữ nghĩa | Đúng version, khả năng tương thích SDK |
| Query filter/sort/page | Selected result | Cache key bao gồm URI/query, ETag đúng kết quả |

### 14.1. 304 phải liên quan đến đúng variant

Ví dụ client giữ bản tiếng Việt ETag `"product-vi-v5"` rồi đổi sang tiếng Anh. Server không được trả `304` khiến client dùng JSON tiếng Việt cho request tiếng Anh nếu contract cần bản tiếng Anh khác.

Tương tự, nếu authorization/field projection đã thay đổi, một ETag cũ không chứng minh client vẫn được xem field đó.

Test qua **CDN/gateway**, không chỉ origin: cache có thể hợp nhất nhầm key hoặc biến đổi Content-Encoding sau khi origin sinh strong ETag.

## 15. OpenAPI mô tả những gì để kiểm thử tự động?

Một đặc tả OpenAPI 3.1 nên khai báo rõ method, request content types, responses và headers có hợp đồng.

Ví dụ rút gọn:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      operationId: createOrder
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 8
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Tạo đơn đồng bộ thành công
          headers:
            Location:
              description: URI của đơn vừa tạo
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '400':
          $ref: '#/components/responses/Problem'
        '401':
          description: Yêu cầu xác thực
          headers:
            WWW-Authenticate:
              schema:
                type: string
        '409':
          $ref: '#/components/responses/Problem'
        '415':
          $ref: '#/components/responses/Problem'
        '422':
          $ref: '#/components/responses/Problem'
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    CreateOrderRequest:
      type: object
      required: [clientOrderRef, items]
      properties:
        clientOrderRef:
          type: string
        items:
          type: array
          minItems: 1
          items:
            type: object
            required: [sku, quantity]
            properties:
              sku:
                type: string
              quantity:
                type: integer
                minimum: 1
    Order:
      type: object
      required: [id, status]
      properties:
        id:
          type: string
        status:
          type: string
  responses:
    Problem:
      description: Lỗi theo Problem Details
      content:
        application/problem+json:
          schema:
            type: object
            required: [type, title, status]
            properties:
              type:
                type: string
              title:
                type: string
              status:
                type: integer
              code:
                type: string
```

Trong ví dụ, `Location` được mô tả như header vì **API này cam kết** có Location trên 201. Ví dụ vẫn chưa liệt kê hết `GET/HEAD/OPTIONS/DELETE` hoặc mọi status; tài liệu production phải mở rộng theo behavior thật.

### 15.1. Điều không được tự động suy từ spec

OpenAPI có thể định nghĩa response 405 hoặc 406, nhưng việc không khai báo **không có nghĩa server được vi phạm HTTP semantics**; ngược lại không phải mọi endpoint đều phải công bố mọi error response trong OpenAPI nếu chính sách tài liệu khác. Test cần kết hợp:

- Nghĩa vụ giao thức từ HTTP RFC.
- Những case công bố riêng của API.
- Dữ liệu/luồng nghiệp vụ thực tế.
- Bảo mật và quyền truy cập.
- Cách client hiện tại sử dụng headers/status.

Bộ schema validator chỉ có thể xác nhận response phù hợp **sau khi đã biết nó thuộc case nào**. Nó không chứng minh GET safe, DELETE idempotent hoặc 202 có job thật.

## 16. Tạo ma trận test bằng cách tổ hợp có chủ đích

Không nên lấy tích Descartes của mọi method, status, Accept, Content-Type, auth, locale và encoding một cách vô hạn. Cần chọn ca **có rủi ro và đảm bảo bao phủ hợp đồng**.

Một ma trận thường có các trục:

```text
METHOD × RESOURCE × AUTH × REQUEST_MEDIA × ACCEPT × SERVER_STATE
       × CONDITIONAL_HEADERS × CACHE_VARIANT × CLIENT_VERSION
```

Ví dụ endpoint tạo đơn:

| Ca | Method | Request media | Accept | Auth | State | Kỳ vọng |
|---|---|---|---|---|---|---|
| A1 | POST | JSON | JSON | Có quyền | Hợp lệ | 201, Location, JSON order |
| A2 | POST | text/plain | JSON | Có quyền | — | 415 theo contract |
| A3 | POST | JSON malformed | JSON | Có quyền | — | 400 theo contract |
| A4 | POST | JSON | XML only | Có quyền | Hợp lệ | 406 nếu strict negotiation |
| A5 | POST | JSON | JSON | Thiếu | — | 401, WWW-Authenticate |
| A6 | POST | JSON | JSON | Sai quyền | — | 403/404 theo policy |
| A7 | POST | JSON | JSON | Có quyền | Hết tồn kho | 409, business code |
| A8 | POST cùng key | JSON | JSON | Có quyền | Đã tạo | Không tạo đơn thứ hai |
| A9 | PUT vào collection | JSON | JSON | Có quyền | Method không cho | 405, Allow |
| A10 | GET một order | Không body | JSON | Có quyền | Tồn tại | 200, content-type/schema |
| A11 | GET + If-None-Match | Không body | JSON | Có quyền | Không đổi | 304, không body |
| A12 | HEAD một order | Không body | JSON | Có quyền | Tồn tại | 200 metadata, không body |

**Test data phải có tính quyết định**: order fixture, stock, user/tenant, error injection, cache state và clock do test kiểm soát. Tránh dùng môi trường có hàng tồn/người dùng thật biến động vì sẽ làm test flaky.

## 17. Test automation: từ yêu cầu đến assertion

Ví dụ TypeScript/JavaScript dùng API `fetch` và Node test runner để minh họa cách kiểm tra response. Đây là mẫu **test được điều chỉnh theo hệ thống của bạn**, không phải lời khẳng định rằng endpoint demo đang chạy.

```javascript
import test from "node:test";
import assert from "node:assert/strict";

const baseUrl = process.env.TEST_API_BASE_URL;
const token = process.env.TEST_API_TOKEN;

test("POST tạo order tuân 201, Location và Content-Type", async () => {
  const key = "order-contract-test-" + crypto.randomUUID();
  const response = await fetch(baseUrl + "/v1/orders", {
    method: "POST",
    headers: {
      Authorization: "Bearer " + token,
      "Content-Type": "application/json",
      Accept: "application/json",
      "Idempotency-Key": key
    },
    body: JSON.stringify({
      clientOrderRef: key,
      items: [{ sku: "SKU-TEST", quantity: 1 }]
    })
  });

  assert.equal(response.status, 201);

  const location = response.headers.get("location");
  assert.ok(location, "201 theo hợp đồng phải có Location");
  assert.match(response.headers.get("content-type") ?? "",
               /^application\/json(?:;|$)/i);

  const order = await response.json();
  assert.equal(typeof order.id, "string");
  assert.ok(location.endsWith("/" + order.id));

  // Cần bổ sung GET theo Location, schema validation và DB side-effect check.
});

test("POST với media type sai trả 415", async () => {
  const response = await fetch(baseUrl + "/v1/orders", {
    method: "POST",
    headers: {
      Authorization: "Bearer " + token,
      "Content-Type": "text/plain",
      Accept: "application/json"
    },
    body: '{"clientOrderRef":"bad-media"}'
  });

  assert.equal(response.status, 415);
});

test("GET với ETag khớp trả 304 không body", async () => {
  const url = baseUrl + "/v1/orders/ord_fixture_1";
  const first = await fetch(url, {
    headers: { Authorization: "Bearer " + token, Accept: "application/json" }
  });
  assert.equal(first.status, 200);

  const etag = first.headers.get("etag");
  assert.ok(etag, "fixture/contract yêu cầu ETag");
  const second = await fetch(url, {
    headers: {
      Authorization: "Bearer " + token,
      Accept: "application/json",
      "If-None-Match": etag
    }
  });

  assert.equal(second.status, 304);
  assert.equal((await second.arrayBuffer()).byteLength, 0);
});
```

Lưu ý khi đưa ví dụ vào dự án thật:

- Đối với Node ESM, nếu không có `crypto` global theo runtime, import `randomUUID` từ `node:crypto`. Test mẫu giả định môi trường đã có `crypto.randomUUID`.
- Endpoint tạo đơn phụ thuộc fixture SKU tồn kho và key hợp lệ; cần test environment/cleanup riêng.
- Một `fetch` implementation có thể tự theo redirect hoặc tự giải nén; cấu hình để test đúng tầng.
- Nếu body response có media type tham số charset, so sánh `Content-Type` phải xét parser media type thay vì bằng chuỗi chính xác tùy tiện.
- Đối với 204/304, dùng `arrayBuffer` để kiểm tra body vắng; không gọi `response.json()`.
- Test contract nên tích hợp schema validation (OpenAPI) và kiểm tra postcondition nghiệp vụ, không chỉ assertion thủ công.
- Không đưa token thật hoặc order ID thật vào log CI.

### 17.1. Test method không được phép

```javascript
test("PUT tới collection trả 405 và Allow", async () => {
  const response = await fetch(baseUrl + "/v1/orders", {
    method: "PUT",
    headers: { Authorization: "Bearer " + token }
  });

  assert.equal(response.status, 405);
  const allow = response.headers.get("allow");
  assert.ok(allow, "405 bắt buộc có Allow");

  const methods = allow.split(",").map(x => x.trim().toUpperCase());
  assert.ok(methods.includes("GET"));
  assert.ok(methods.includes("POST"));
  assert.ok(!methods.includes("PUT"));
});
```

Chỉ chạy ca này khi contract thực sự **không cho PUT vào collection** và fixture có quyền phù hợp. Đừng test 405 ở một target không tồn tại hoặc trên request bị chặn ở auth gateway rồi quy lỗi server khi thấy 401/404.

### 17.2. Test content negotiation với contract strict

```javascript
test("API JSON-only từ chối Accept XML-only", async () => {
  const response = await fetch(baseUrl + "/v1/orders/ord_fixture_1", {
    headers: {
      Authorization: "Bearer " + token,
      Accept: "application/xml"
    }
  });

  // Chỉ đúng vì API mẫu công bố strict negotiation.
  assert.equal(response.status, 406);
});
```

Không áp assertion này cho mọi API bất chấp chính sách; HTTP cho phép server bỏ qua một số preference khi không có representation phù hợp, còn chuẩn tích hợp cụ thể phải nói rõ hành vi.

## 18. Kiểm thử âm và thứ tự đánh giá lỗi

Một request có thể vừa sai method, thiếu quyền và chứa body không hỗ trợ. Server trả lỗi nào trước?

```text
POST /v1/orders/ord_810
Authorization: không hợp lệ
Content-Type: text/plain
Accept: application/xml
```

Không có một thứ tự toàn cục mà mọi API phải dùng giống nhau trong mọi trường hợp. Cần có policy bảo mật và contract rõ:

1. **Không rò rỉ resource**: với caller chưa xác thực, có thể phải trả 401 thay vì xác nhận method/resource.
2. **Không xử lý dữ liệu không đáng tin** trước khi có kiểm soát cơ bản cần thiết.
3. **Không tạo side effect** khi request bị từ chối.
4. **Phản hồi nhất quán** để SDK không phải dự đoán theo thứ tự middleware tình cờ.
5. **Đối tác biết cách khắc phục**: lỗi media type khác với thiếu quyền, nhưng không được lộ dữ liệu ngoài scope.

### 18.1. Pairwise test và các ca bắt buộc

Khi ma trận lớn, có thể dùng pairwise/covering arrays để giảm số tổ hợp nhưng phải bổ sung **critical-path tests** cho:

- Authentication/authorization kết hợp conditional cache.
- POST timeout/retry và idempotency.
- Wrong Content-Type + Accept không được hỗ trợ.
- HEAD/204/304 không body qua gateway.
- 405 Allow trên target thật.
- 429/503 và Retry-After/backoff.
- JSON malformed, body quá lớn và media type thiếu.
- Tác dụng nghiệp vụ khi DELETE/PUT/PATCH bị gọi lặp.
- Nội dung chứa bí mật/PII trong response và log.

Pairwise giúp giảm số test, **không chứng minh đầy đủ semantics hoặc loại bỏ mọi lỗi bậc cao**.

## 19. Bảo mật: hợp đồng HTTP phải được kiểm tra ở mọi nhánh

Một API đúng chức năng nhưng sai header có thể gây rò rỉ thông tin.

| Rủi ro | Test cần làm |
|---|---|
| CORS quá rộng | Origin không tin cậy không nhận quyền CORS trái chính sách |
| Response riêng tư bị shared cache | `Cache-Control`, partition cache và auth đúng |
| 304 trả dù token hết hạn | Auth được kiểm tra trước conditional response |
| Location redirect sang miền lạ | Không phát `Location` chứa hostname untrusted hoặc dữ liệu bí mật |
| 401 không challenge | `WWW-Authenticate` đúng |
| Body lỗi chứa token/internal stack | Problem Details không lộ credentials/PII |
| HEAD cho biết tài nguyên ngoài quyền | HEAD kiểm tra scope giống GET |
| OPTIONS/CORS bị xem là authorization | Request thật vẫn kiểm tra token/role |
| Content sniffing | Response Content-Type đúng; browser-facing API cân nhắc `X-Content-Type-Options: nosniff` |
| Nén và nội dung bí mật | Đánh giá compression side channels theo bối cảnh |

**Test phải chạy qua cùng gateway/middleware như production** vì auth, CORS, cache và compression thường được xử lý ngoài application code.

Không phải mọi endpoint cần header `X-Content-Type-Options`; đây là một biện pháp phòng ngừa đáng cân nhắc ở bối cảnh browser, không phải điều kiện cố định của HTTP Semantics cho mọi API.

## 20. Kiểm thử khi có proxy, CDN và SDK

Mỗi tầng có thể sửa request/response:

```mermaid
flowchart LR
  C["Client / SDK"] --> P["CDN / Reverse proxy"]
  P --> G["API gateway"]
  G --> A["Origin API"]
  A --> D["Database / dependencies"]
```

| Tầng | Lỗi hợp đồng thường gặp |
|---|---|
| SDK | Tự thêm Accept sai, parse 204 như JSON, tự follow redirect không an toàn |
| Browser | CORS preflight, credential mode, cache, tự giải nén |
| CDN | Cache key không xét Vary, trả sai ngôn ngữ/tenant |
| Gateway | Đổi 4xx thành 200, bỏ Allow/WWW-Authenticate/Retry-After |
| Proxy compression | Thay Content-Encoding, ETag nhưng body/header không nhất quán |
| Origin | Wrong status, media type, schema, side effect/transaction |
| Dependency | Timeout nhưng đã commit, 5xx không chứng minh rollback |

Nên có **hai đường test**:

- **Origin/provider contract tests:** test logic chính, nhanh và có fixture ổn định.
- **End-to-end transport contract tests:** qua gateway/CDN gần production để bắt header rewrite, redirect, compression, CORS, auth và cache behavior.

Đừng chỉ tin unit test của controller nếu production gateway đã thay đổi status hoặc mất header cần thiết.

## 21. Tương thích phiên bản và contract drift

Một hợp đồng được coi là **drift** khi behavior server khác tài liệu hoặc SDK/consumer đang dựa vào.

Các thay đổi cần đánh giá:

| Thay đổi | Có thể phá client như thế nào? |
|---|---|
| GET trước trả JSON, nay trả XML mặc định | Decoder cũ lỗi |
| POST tạo đơn đổi 201 thành 202 | Client tưởng công việc đã hoàn tất |
| Đổi 409 thành 422 | Error mapping/retry logic khác |
| Bỏ Location | Client không biết resource URL |
| Bỏ WWW-Authenticate trên 401 | Client không biết challenge/flow |
| Bỏ ETag hoặc đổi cache policy | Tăng tải hoặc dùng dữ liệu sai |
| Thêm response enum/status mới | SDK strict decoder không hiểu |
| Đổi Content-Type Problem Details | Client parser lỗi |
| Đổi CORS allowed headers | Browser preflight thất bại |
| Đổi media type của PATCH | SDK gửi dạng patch không còn hỗ trợ |
| Đổi q-value/locale handling | Client nhận ngôn ngữ/format không mong muốn |

Nên chạy test với **SDK cũ còn trong cửa sổ hỗ trợ** và thông báo deprecation/migration trước những thay đổi ảnh hưởng contract. Không tự đánh giá “HTTP vẫn 2xx” là tương thích.

## 22. Xây pipeline CI kiểm thử hợp đồng

Một luồng triển khai thực tế:

```mermaid
flowchart TD
  A["OpenAPI/contract change"] --> B["Lint & diff theo policy"]
  B --> C["Build server / test fixtures"]
  C --> D["Provider test: method/status/header/media type"]
  D --> E["Schema + semantic/state tests"]
  E --> F["Consumer contract & SDK compatibility"]
  F --> G["Gateway/CORS/cache/compression checks"]
  G --> H{"Đạt quality gate?"}
  H -->|Không| X["Chặn phát hành + ghi sai khác"]
  H -->|Có| I["Canary/rollout"]
  I --> J["Production monitoring & contract probes"]
```

Các bước quan trọng:

1. **Nguồn contract có version:** OpenAPI, các quy tắc nghiệp vụ, mô tả error codes/headers.
2. **Test fixtures độc lập:** identity, order, stock, clock, locale, cache state.
3. **Static checks:** method/response declarations, codegen và breaking diffs.
4. **Runtime tests:** status/header/body/content negotiation và side effect.
5. **Consumer tests:** SDK đang dùng với parser/serialization thực tế.
6. **Gateway tests:** CORS, cache, 304, redirects, compression.
7. **Failure injections:** 429/503, timeout, upstream failure, stale precondition.
8. **Review thay đổi:** khi contract đã được công bố, breaking change có migration/deprecation.
9. **Quan sát sau deploy:** lỗi theo operation/client/tenant, status distribution, Accept/Content-Type mismatch.

**Không chỉ snapshot toàn response**: timestamp, requestId, ngày giờ và ETag có thể thay đổi hợp lệ. Nên assert bất biến chính xác và normalize những trường không mang ý nghĩa hợp đồng, không bỏ qua field quan trọng chỉ để test xanh.

## 23. Ma trận kiểm thử tổng hợp

Bảng sau là checklist test theo chủ đề. Điều kiện “đúng” luôn hiểu là **đúng với HTTP và contract của API được kiểm thử**.

| ID | Tình huống | Assertion trọng tâm |
|---|---|---|
| `CT-001` | GET resource hợp lệ | 200, Content-Type, schema |
| `CT-002` | HEAD resource hợp lệ | Metadata phù hợp, không body |
| `CT-003` | GET không có quyền | 401/403/404 theo policy, không lộ data |
| `CT-004` | GET không tìm thấy | 404 theo visibility |
| `CT-005` | GET If-None-Match khớp | 304, không body |
| `CT-006` | GET ETag cũ | 200 với representation mới |
| `CT-007` | GET If-None-Match và If-Modified-Since cùng có | Ưu tiên If-None-Match |
| `CT-008` | POST tạo đồng bộ | 201; Location khi contract cam kết |
| `CT-009` | POST tạo job async | 202, status URL/job ID |
| `CT-010` | POST cùng idempotency key | Không tạo side effect trùng |
| `CT-011` | POST cùng key, payload khác | Mismatch theo error contract |
| `CT-012` | PUT lặp đúng request | Tác dụng dự kiến lũy đẳng |
| `CT-013` | PATCH theo media type đã công bố | Operation và mutation đúng |
| `CT-014` | PATCH media type không hỗ trợ | 415 theo contract |
| `CT-015` | PATCH với If-Match stale | 412, không ghi đè |
| `CT-016` | DELETE thành công | 204 không body nếu contract chọn |
| `CT-017` | DELETE lần hai | Postcondition vẫn đúng |
| `CT-018` | Method không được phép | 405 và **Allow** |
| `CT-019` | Method không hỗ trợ ở server | Phân biệt 501 với 405 phù hợp |
| `CT-020` | OPTIONS metadata | Allow/Accept-Patch nếu công bố |
| `CT-021` | OPTIONS preflight origin hợp lệ | CORS headers/credentials policy |
| `CT-022` | OPTIONS preflight origin không hợp lệ | Không cấp quyền CORS ngoài policy |
| `CT-023` | Content-Type text/plain trên JSON-only POST | 415 |
| `CT-024` | JSON malformed với application/json | 400 theo contract |
| `CT-025` | JSON hợp cú pháp nhưng sai business rule | 409/422 có mã lỗi |
| `CT-026` | Accept application/json | Response media type JSON |
| `CT-027` | Accept XML-only trên JSON-only API | 406 nếu contract strict |
| `CT-028` | Accept q-weighted | Chọn media type đúng contract |
| `CT-029` | Accept không có header | Default format công bố |
| `CT-030` | Accept-Language VI/EN | Content-Language và dữ liệu đúng |
| `CT-031` | Vary theo ngôn ngữ | CDN không tráo variant |
| `CT-032` | Accept-Encoding gzip | gzip bytes/Content-Encoding/decoding |
| `CT-033` | Accept-Encoding identity | Không trả gzip trái preference |
| `CT-034` | Gzip vs identity ETag | Strong validator đúng từng representation |
| `CT-035` | 204 response | Không body |
| `CT-036` | 304 response | Không body, metadata cache đúng |
| `CT-037` | 401 response | **WWW-Authenticate** present |
| `CT-038` | 403/404 tenant khác | Không lộ resource |
| `CT-039` | 429 với Retry-After nếu cam kết | Giá trị parse được, retry đúng |
| `CT-040` | 503 với Retry-After nếu cam kết | Backoff và deadline |
| `CT-041` | 502/504 sau upstream commit | Không nhân side effect |
| `CT-042` | 206 download theo Range | Content-Range và bytes đúng |
| `CT-043` | Thay đổi schema/version | SDK cũ không bị phá ngoài policy |
| `CT-044` | Gateway rewrite headers | Không mất/chỉnh sai header bắt buộc |
| `CT-045` | Cache có auth | Không phục vụ người dùng/tenant khác |
| `CT-046` | Problem Details | Type/code/status đúng, không lộ secrets |
| `CT-047` | Body quá lớn | Theo size limit/HTTP contract, không quá tải |
| `CT-048` | Retry storm/429 | Hạn mức tải và Retry-After đúng policy |

Bảng này là **danh sách gợi ý chọn test**, không phải mọi endpoint phải có đủ 48 behavior. Một endpoint không hỗ trợ PATCH, Range hoặc XML thì chỉ test nhánh “không hỗ trợ” khi phù hợp; không tự tạo kỳ vọng mới ngoài hợp đồng.

## 24. Tình huống thực hành: API trả dữ liệu đúng nhưng hợp đồng vẫn sai

Một đội triển khai sửa proxy để nén body và xử lý lỗi tập trung. Sau khi deploy, ba vấn đề xuất hiện:

1. Khi gọi `PUT /v1/orders` (không được hỗ trợ), gateway trả `405` nhưng **không có `Allow`**.
2. Khi gọi GET với `Accept: application/xml` trên API JSON-only đã cam kết strict negotiation, gateway trả `200` và body JSON, nhưng header `Content-Type` bị đổi thành `text/plain`.
3. Khi gửi `If-None-Match` khớp, origin trả `304` đúng, nhưng middleware thêm body `{}`.

**Câu hỏi:**

- Case 1 vi phạm điều gì dù status có vẻ đúng?
- Case 2 vi phạm một hay nhiều phần của hợp đồng?
- Case 3 vì sao test chỉ kiểm tra status không phát hiện lỗi?
- Nên đặt test ở origin hay gateway?
- Nếu client cũ đang dùng SDK JSON-only, rủi ro sau deploy là gì?

**Hướng giải:**

- **Case 1:** HTTP `405` yêu cầu `Allow`. Test phải assert header này, không chỉ status.
- **Case 2:** Với contract strict, server cần hành vi 406 khi XML-only không được hỗ trợ; nếu trả JSON thì không được gắn Content-Type sai. Cả negotiation lẫn response metadata đều sai hợp đồng.
- **Case 3:** 304 không có response content. Middleware thêm `{}` tạo response không đúng semantics, có thể làm hỏng cache/client.
- **Vị trí test:** Cần test cả origin lẫn tuyến qua gateway để xác định tầng gây lỗi; deployment quality gate phải bao gồm tuyến thực tế.
- **Rủi ro SDK:** Parser có thể từ chối `text/plain`, cache có thể xử lý sai 304; các nhánh lỗi điều khiển theo mã/header có thể không chạy đúng.

Bài tập minh họa vì sao **method + status + headers + representation** phải được kiểm tra như một hợp đồng tổng thể.

## 25. Những anti-pattern cần tránh

**“Chỉ cần assert status nằm trong 2xx.”** `201`, `202` và `204` biểu diễn những kết quả khác nhau.

**“405 đúng mã là đủ.”** Thiếu `Allow` vẫn vi phạm nghĩa vụ HTTP.

**“OPTIONS trả Access-Control-Allow-Methods là đã kiểm thử mọi method.”** CORS không thay thế router authorization hoặc `Allow`.

**“Content-Type và Accept giống nhau.”** Một header mô tả body, header kia là preference của client cho response.

**“Accept application/xml nhưng trả JSON luôn phải lỗi chuẩn.”** 406 không luôn là lựa chọn bắt buộc bởi HTTP; test phải theo chính sách negotiation API đã công bố.

**“application/json;q=0 vẫn chấp nhận JSON.”** `q=0` là không chấp nhận media range tương ứng trong preference.

**“204/304 có thể gửi {} cho dễ parse.”** Hai status này không có response content.

**“GET không có quyền vẫn trả 304 nếu ETag trùng.”** Conditional request không thay thế authorization.

**“Mọi POST thành công phải trả 201.”** Chỉ khi tạo tài nguyên; 200/202/204 có trường hợp sử dụng khác.

**“Header Retry-After làm retry POST an toàn.”** Side effect có thể đã xảy ra; cần idempotency và đối soát.

**“Có schema test là đủ.”** Header, status, caching, method semantics và side effect nằm ngoài schema validation thuần túy.

**“Bỏ qua mọi header proxy làm mất là chuyện nhỏ.”** Gateway có thể phá challenge, CORS, cache, Location và client retry.

**“Test OPTIONS/CORS trên local origin là bằng chứng production hoạt động.”** CORS/gateway thường khác môi trường; cần end-to-end test.

**“Bắt toàn bộ response giống hệt snapshot.”** Dynamic Date/ETag/requestId có thể thay đổi hợp lệ; test nên kiểm invariant có nghĩa.

**“Một client SDK mới chạy được là tất cả client cũ chạy được.”** Phải kiểm thử các version còn hỗ trợ và cách chúng xử lý status/media type/headers.

## 26. Checklist chất lượng trước khi phát hành

- [ ] Mỗi operation có danh sách method được phép và behavior khi method khác được gửi.
- [ ] Có test `405` + `Allow` trên target có quyền phù hợp.
- [ ] GET/HEAD/PUT/DELETE được kiểm thử theo safe/idempotent semantics khi áp dụng.
- [ ] POST được kiểm thử tạo/tiếp nhận/không nội dung theo 201/202/204 đúng contract.
- [ ] HEAD/204/304 không chứa response body.
- [ ] Những status 200/201/202/204/304/4xx/5xx có nhánh assertion riêng, không gộp tất cả thành “thành công/thất bại”.
- [ ] 401 có `WWW-Authenticate`, 403/404 không lộ dữ liệu trái quyền.
- [ ] 201 có `Location` và ID nhất quán nếu API cam kết.
- [ ] Request `Content-Type` sai được xử lý theo 415, JSON cú pháp sai theo 400 hoặc contract tương ứng.
- [ ] `Accept`, q-values, wildcard, absent Accept và 406/fallback được test theo policy đã công bố.
- [ ] Response `Content-Type` luôn mô tả body thực tế; không gắn JSON thành text/plain.
- [ ] `Accept-Language`, `Content-Language` và `Vary` đúng với variant được phục vụ.
- [ ] `Accept-Encoding`/`Content-Encoding`, nén và strong ETag được kiểm tra end-to-end.
- [ ] CORS preflight chỉ cấp quyền đúng origin/method/headers theo chính sách.
- [ ] ETag/Last-Modified/If-None-Match/If-Match và status 304/412 hoạt động với auth.
- [ ] 429/503 có policy Retry-After/backoff nếu contract cam kết; không gây retry storm.
- [ ] Error body có mã machine-readable và không log/trả secrets.
- [ ] Test idempotency, timeout sau commit và số side effect thực tế ở thao tác ghi.
- [ ] Có fixture cho malformed JSON, unsupported media, missing auth, wrong tenant và business conflict.
- [ ] OpenAPI responses/headers/media types nhất quán với runtime và SDK.
- [ ] Có provider tests, consumer tests và end-to-end gateway/CDN tests.
- [ ] Có test SDK version cũ trong cửa sổ hỗ trợ và policy deprecation/migration.
- [ ] CI quality gate chặn thay đổi hợp đồng ngoài ý muốn; canary theo dõi status distribution và 4xx/5xx.
- [ ] Những assertion mang tính lựa chọn (ví dụ 406 strict, Location, Accept-Patch) được gắn với **contract cụ thể**, không bị trình bày như nghĩa vụ HTTP phổ quát.

**Kết luận:** Một API có chất lượng hợp đồng tốt không chỉ trả JSON đúng schema. Nó dùng đúng **method**, chọn **status code** thể hiện kết quả thực, cung cấp **header cần thiết**, và thương lượng **representation** nhất quán với khả năng của client. Kiểm thử các yếu tố này cùng với quyền, idempotency, trạng thái nghiệp vụ và gateway giúp phát hiện sai khác trước khi SDK và hệ thống đối tác phải trả giá ở môi trường thật.

### Tài liệu chuẩn để đối chiếu

- **RFC 9110 — HTTP Semantics**: methods, safe/idempotent, status codes, Allow, WWW-Authenticate, Accept, Content-Type, Content-Encoding, conditional requests và Vary. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9111 — HTTP Caching**: fresh/stale, revalidation và metadata của cache. https://www.rfc-editor.org/rfc/rfc9111
- **RFC 5789 — PATCH Method for HTTP**: ngữ nghĩa PATCH và Accept-Patch. https://www.rfc-editor.org/rfc/rfc5789
- **RFC 6585 — Additional HTTP Status Codes**: 429 Too Many Requests. https://www.rfc-editor.org/rfc/rfc6585
- **RFC 9457 — Problem Details for HTTP APIs**: cấu trúc lỗi máy đọc được. https://www.rfc-editor.org/rfc/rfc9457
- **OpenAPI Specification 3.1**: operation, requestBody, responses, headers và content media types. https://spec.openapis.org/oas/v3.1.1.html
- **MDN — HTTP content negotiation**: tham khảo Accept, ngôn ngữ, encoding và phản hồi tương ứng. https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Content_negotiation
- **MDN — HTTP status codes**: tham khảo ngữ nghĩa mã trạng thái. https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status
- **Pact — Consumer-driven contract testing**: kiểm chứng kỳ vọng client/provider. https://docs.pact.io/
