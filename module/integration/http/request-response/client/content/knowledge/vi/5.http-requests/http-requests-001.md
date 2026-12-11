# Lựa chọn GET, HEAD, POST, PUT, PATCH và DELETE theo hợp đồng

Khi viết một HTTP client, chọn phương thức HTTP không chỉ là chọn nút gọi `.get()` hay `.post()`. Phương thức quyết định **ý nghĩa dự kiến của request**, khả năng cache, mức độ an toàn khi thử lại sau timeout và cách những thành phần trung gian như proxy hoặc API gateway xử lý lưu lượng. Chọn sai phương thức có thể làm phát sinh đơn hàng trùng, ghi đè thay đổi của người khác hoặc kích hoạt thao tác làm thay đổi dữ liệu qua một liên kết được hệ thống tự động truy cập.

Bài thuộc chương **Yêu cầu HTTP** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Phạm vi là thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức và response đến xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử các tình huống mạng bất thường. Nội dung minh họa với **JDK `HttpClient`, Spring `RestClient` và `WebClient`**. Trọng tâm là một nguyên tắc: **hợp đồng API quyết định client phải gửi gì; ngữ nghĩa của HTTP giúp kiểm tra hợp đồng đó có đúng và an toàn hay không.**

## 1. Bản đồ nhanh của sáu phương thức

| Phương thức | Mục đích theo ngữ nghĩa HTTP | Safe? | Idempotent? | Phản hồi thường gặp |
| --- | --- | --- | --- | --- |
| **GET** | Yêu cầu biểu diễn hiện tại của tài nguyên được định danh bởi URI | **Có** | **Có** | `200 OK`, `206 Partial Content`, `304 Not Modified` |
| **HEAD** | Giống GET về ý nghĩa lấy thông tin, nhưng **không có response body** | **Có** | **Có** | `200 OK`, `304 Not Modified` |
| **POST** | Yêu cầu tài nguyên đích **xử lý dữ liệu gửi lên** theo quy tắc riêng của tài nguyên | Không | **Không được bảo đảm** | `200 OK`, `201 Created`, `202 Accepted`, `204 No Content` |
| **PUT** | Tạo hoặc thay thế **trạng thái biểu diễn của tài nguyên đích** bằng nội dung request | Không | **Có** | `201 Created`, `200 OK`, `204 No Content` |
| **PATCH** | Áp dụng tập thay đổi được mô tả trong **patch document** lên tài nguyên đích | Không | **Không được bảo đảm** | `200 OK`, `204 No Content` |
| **DELETE** | Yêu cầu xóa liên kết giữa URI đích và chức năng/tài nguyên hiện tại của nó | Không | **Có** | `200 OK`, `202 Accepted`, `204 No Content` |

**Safe** (an toàn theo ngữ nghĩa HTTP) nghĩa là client **không yêu cầu** thay đổi trạng thái của server như tác dụng chính của request. Server vẫn có thể ghi log, metric, đếm lượt truy cập hoặc thực hiện tác dụng phụ kỹ thuật. Không được biến `GET /orders/42/cancel` thành lệnh hủy đơn rồi cho rằng request đó là an toàn chỉ vì dùng GET.

**Idempotent** nghĩa là *tác dụng dự kiến lên server của nhiều request giống hệt nhau* tương đương tác dụng của một request. Điều này **không đồng nghĩa** status code, body, ETag hoặc log phải giống nhau ở mọi lần gọi. `PUT` và `DELETE` idempotent theo ngữ nghĩa HTTP, nhưng không safe vì chúng yêu cầu thay đổi trạng thái.

**Cacheable** là thuộc tính riêng: `GET` và `HEAD` có thể được cache theo quy tắc HTTP caching, còn `POST` chỉ có thể được cache trong các điều kiện cụ thể được giao thức và phản hồi cho phép. Không suy ra “idempotent thì chắc chắn được cache” hoặc “POST không bao giờ có thể được cache”. Hành vi cache thực tế còn phụ thuộc `Cache-Control`, `Vary`, xác thực, trạng thái phản hồi và cấu hình cache.

> **Nguyên tắc quyết định:** Trước tiên đọc API contract/OpenAPI và tài liệu nhà cung cấp để biết chính xác method, URI, request body, header và status. Sau đó đối chiếu với ngữ nghĩa HTTP để phát hiện rủi ro về retry, cache, bảo mật và tương thích.

## 2. Chọn phương thức theo thao tác nghiệp vụ

```mermaid
flowchart TD
    A["Tác vụ cần thực hiện"] --> B{"Chỉ yêu cầu đọc?"}
    B -->|Có| C{"Chỉ cần metadata/header?"}
    C -->|Có| HEAD["HEAD"]
    C -->|Không| GET["GET"]
    B -->|Không| D{"Yêu cầu xóa tài nguyên?"}
    D -->|Có| DEL["DELETE"]
    D -->|Không| E{"Thay thế toàn bộ biểu diễn<br/>tại URI xác định?"}
    E -->|Có| PUT["PUT"]
    E -->|Không| F{"Áp dụng patch document<br/>theo định dạng được hỗ trợ?"}
    F -->|Có| PATCH["PATCH"]
    F -->|Không| POST["POST: tạo mới hoặc<br/>thao tác riêng của API"]
```

Sơ đồ là **gợi ý thiết kế khi xây API**, không phải quy tắc tự chọn method bất chấp hợp đồng. Ví dụ một API của đối tác có thể chỉ cung cấp `POST /orders/{id}/cancel` để hủy đơn; client phải dùng POST như hợp đồng và xử lý idempotency, thay vì tự sửa thành DELETE.

| Nhu cầu | Ví dụ request | Câu hỏi phải xác nhận trong hợp đồng |
| --- | --- | --- |
| Lấy đơn hàng | `GET /orders/42` | `404` nghĩa gì? Có ETag/cache không? |
| Xem metadata của tệp | `HEAD /files/report.pdf` | Server hỗ trợ HEAD và trả những header nào? |
| Tạo đơn với ID do server cấp | `POST /orders` | Có `Idempotency-Key`? `Location` của tài nguyên mới ở đâu? |
| Ghi một bản biểu diễn đầy đủ tại ID xác định | `PUT /profiles/42` | Có cho phép tạo mới? Field vắng mặt sẽ bị xóa/đặt mặc định? |
| Sửa một thuộc tính | `PATCH /orders/42` | Dùng JSON Patch hay JSON Merge Patch? Có yêu cầu `If-Match`? |
| Xóa bản ghi | `DELETE /drafts/42` | Xóa mềm hay cứng? `404` sau khi xóa có được chấp nhận? |
| Kích hoạt hành động không khớp với CRUD | `POST /payments/42/refund` | Làm thế nào chống hoàn tiền hai lần khi timeout? |

**Đừng chọn method bằng tên hành động trong mã nguồn.** Một hàm Java tên `updateOrder` không đủ cho biết nên dùng PUT, PATCH hay POST. Phải hiểu mô hình tài nguyên của API và tác dụng của request.

## 3. GET và HEAD: truy xuất dữ liệu và metadata

### GET: lấy biểu diễn của tài nguyên

```http
GET /v1/orders/42?include=items HTTP/1.1
Host: api.partner.example
Accept: application/json
Authorization: Bearer <access-token>
```

Một phản hồi hợp lệ có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-42-v7"
Cache-Control: private, max-age=30

{"id":"42","status":"PAID","items":[{"sku":"A1","quantity":1}]}
```

GET có ngữ nghĩa đọc, phù hợp cho lấy một tài nguyên, danh sách, lọc hay phân trang nếu hợp đồng định nghĩa chúng qua query. GET thường là lựa chọn đầu tiên khi có thể biểu diễn truy vấn bằng URI và hoạt động chỉ đọc.

Nếu có ETag đã lưu, client có thể yêu cầu kiểm tra điều kiện:

```http
GET /v1/orders/42 HTTP/1.1
Host: api.partner.example
If-None-Match: "order-42-v7"
```

Nếu biểu diễn phù hợp điều kiện `If-None-Match`, server có thể trả `304 Not Modified`. Đây **không phải phản hồi lỗi**; client có thể tái sử dụng biểu diễn đã cache nếu có một bản cache phù hợp. Phản hồi `304` không có response body.

GET **không nên** được dùng để thay đổi trạng thái nghiệp vụ như duyệt thanh toán, xóa bản ghi hoặc gửi email. Link preview, crawler, prefetcher và cache có thể tự thực hiện GET; nếu GET gây tác dụng phụ nghiệp vụ, hệ thống trở nên khó kiểm soát.

### HEAD: hỏi metadata mà không tải response body

```http
HEAD /v1/files/report.pdf HTTP/1.1
Host: api.partner.example
```

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 843210
ETag: "report-v3"
Last-Modified: Tue, 10 Nov 2026 08:30:00 GMT
```

HEAD có cùng ngữ nghĩa với GET nhưng server **không được gửi nội dung response body**. Khi triển khai đúng, phần lớn header tương ứng với GET; một số header phụ thuộc việc tạo body có thể bị lược bỏ theo quy tắc HTTP. Ví dụ có `Content-Length` trong HEAD **không nghĩa là server gửi body**; giá trị này có thể mô tả kích thước body của phản hồi GET tương ứng.

HEAD hữu ích để kiểm tra sự tồn tại, `Content-Type`, ETag, `Last-Modified` hoặc thông tin kích thước tệp mà không tải nội dung. Tuy nhiên, **không có bảo đảm** mọi API đối tác đều hỗ trợ HEAD. Nếu server trả `405 Method Not Allowed`, hãy xem `Allow` và tài liệu API; không tự giả định HEAD luôn hoạt động chỉ vì GET hoạt động.

### Vì sao không nên gửi body trong GET hoặc HEAD?

Nội dung request của GET và HEAD **không có ngữ nghĩa được định nghĩa chung** trong HTTP và không thể dùng để thay đổi ý nghĩa tài nguyên đích một cách phổ quát. Một số server, client, gateway hoặc proxy có thể từ chối hay xử lý không nhất quán request GET mang body. Nếu API cần bộ lọc lớn, cân nhắc endpoint tìm kiếm bằng POST theo hợp đồng thay vì tự thêm body vào GET.

## 4. POST: gửi dữ liệu để tài nguyên đích xử lý

POST có phạm vi rộng hơn “tạo bản ghi”. Tài nguyên đích có thể dùng dữ liệu gửi lên để:

- Tạo tài nguyên mới với ID do server cấp, ví dụ `POST /orders`.
- Kích hoạt hành động nghiệp vụ, ví dụ `POST /orders/42/cancel`.
- Xử lý tìm kiếm phức tạp qua body khi API quy định, ví dụ `POST /orders/search`.
- Tiếp nhận công việc bất đồng bộ, ví dụ `POST /exports` rồi trả mã tác vụ.

Ví dụ tạo đơn:

```http
POST /v1/orders HTTP/1.1
Host: api.partner.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: 94b58e7a-2f0c-45ea-a5e0-39e47424fd69

{"customerId":"c-7","items":[{"sku":"A1","quantity":1}]}
```

Server có thể trả:

```http
HTTP/1.1 201 Created
Location: /v1/orders/42
Content-Type: application/json

{"id":"42","status":"NEW"}
```

`201 Created` thường thông báo đã tạo một hoặc nhiều tài nguyên; `Location` có thể xác định tài nguyên chính mới tạo. `200 OK` phù hợp khi POST trả kết quả xử lý, `202 Accepted` khi đã tiếp nhận nhưng chưa hoàn tất, và `204 No Content` khi xử lý thành công mà không có response body.

### POST và vấn đề gửi lại request

POST **không idempotent theo mặc định**. Nếu client gửi `POST /payments`, server thực hiện thanh toán, rồi response bị mất do mạng, **client không thể biết** giao dịch chưa diễn ra chỉ từ timeout. Retry không kiểm soát có thể thu tiền hai lần.

Một số API hỗ trợ `Idempotency-Key`. Khi đó, cùng một ý định nghiệp vụ phải dùng **cùng key** và cùng nội dung theo điều kiện của đối tác; key chỉ có tác dụng nếu phía server **có triển khai cơ chế chống xử lý trùng**. Phải kiểm tra phạm vi, thời hạn lưu key, cách xử lý payload khác nhau cùng key, lỗi tạm thời và kết quả phát lại. Header này không tự biến mọi POST thành idempotent.

Với API không có cơ chế idempotency, client có thể cần mã yêu cầu riêng và API tra cứu/đối soát, hoặc đưa trạng thái thành **chưa xác định** để nghiệp vụ quyết định. Không tự động retry POST chỉ vì gặp `503` hoặc timeout.

## 5. PUT: thay thế trạng thái tại URI xác định

PUT yêu cầu server tạo hoặc thay thế trạng thái của **tài nguyên được xác định bởi request URI** theo biểu diễn gửi lên, chứ không đơn thuần “sửa vài field”.

```http
PUT /v1/profiles/42 HTTP/1.1
Host: api.partner.example
Content-Type: application/json
If-Match: "profile-42-v3"

{"id":"42","name":"Lan","email":"lan@example.net","phone":"0900000000"}
```

Ở ví dụ này, body thể hiện **toàn bộ các thuộc tính mà hợp đồng PUT yêu cầu**. Nếu bỏ `phone` vì client chỉ muốn đổi `name`, API có thể hiểu là xóa hoặc đưa `phone` về mặc định. Đây là lý do không nên dùng PUT thay PATCH khi chỉ có dữ liệu cập nhật một phần, trừ khi hợp đồng PUT của nhà cung cấp định nghĩa cách xử lý khác.

PUT là idempotent xét về hiệu ứng dự kiến: gửi cùng một bản biểu diễn đến cùng một tài nguyên nhiều lần thì **trạng thái mong muốn sau cùng như nhau**, nếu không có thay đổi cạnh tranh hoặc các điều kiện bổ sung. Phản hồi lần đầu có thể là `201 Created` khi URI chưa tồn tại; lần sau có thể là `200 OK` hoặc `204 No Content`. HTTP status không cần giống nhau để phương thức vẫn idempotent.

### PUT và tạo mới

PUT có thể tạo tài nguyên tại URI đích khi server cho phép. Chẳng hạn client biết trước `/profiles/42`; PUT có thể là cách khởi tạo profile này. Nhưng **quyền tạo mới, cấu trúc URI, yêu cầu body và status** phải xem hợp đồng. Trường hợp server chỉ cho cập nhật đối tượng đã tồn tại, một PUT đến ID chưa tồn tại có thể bị từ chối.

Nếu hợp đồng hỗ trợ tạo **chỉ khi chưa tồn tại**, có thể dùng `If-None-Match: *`:

```http
PUT /v1/profiles/42 HTTP/1.1
Host: api.partner.example
If-None-Match: *
Content-Type: application/json

{"id":"42","name":"Lan","email":"lan@example.net"}
```

Điều kiện này yêu cầu không có biểu diễn hiện tại phù hợp; nếu tài nguyên đã tồn tại, server áp dụng precondition có thể trả `412 Precondition Failed`. Không phải mọi API đều hỗ trợ conditional request hoặc cho phép PUT tạo mới.

### Chống ghi đè thay đổi bằng `If-Match`

Hai client cùng đọc profile phiên bản 3. Client A cập nhật thành phiên bản 4. Nếu client B tiếp tục PUT toàn bộ dữ liệu đã đọc ở phiên bản 3, thay đổi của A có thể bị ghi đè.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Profile API
    A->>S: GET /profiles/42
    S-->>A: 200, ETag "v3"
    B->>S: GET /profiles/42
    S-->>B: 200, ETag "v3"
    A->>S: PUT + If-Match "v3"
    S-->>A: 204, trạng thái "v4"
    B->>S: PUT + If-Match "v3"
    S-->>B: 412 Precondition Failed
```

`If-Match` với **strong ETag** hỗ trợ optimistic concurrency khi server thực thi đúng điều kiện. `412` nghĩa là precondition không đạt; client cần tải lại trạng thái, giải quyết xung đột và quyết định có thực hiện update mới hay không. Đừng tự bỏ `If-Match` rồi retry để “cho thành công”. Server có thể dùng `428 Precondition Required` khi yêu cầu client gửi điều kiện, hoặc `409 Conflict` cho một xung đột trạng thái nghiệp vụ.

**Lưu ý:** dùng `If-Match` cũng quan trọng với PATCH và DELETE nếu API cung cấp cơ chế này. Tính idempotent của PUT **không tự ngăn lost update** giữa những client gửi dữ liệu khác nhau.

## 6. PATCH: gửi tập thay đổi thay vì toàn bộ biểu diễn

PATCH yêu cầu áp dụng **patch document** lên tài nguyên đích. Ý nghĩa body không được quyết định chỉ bằng method PATCH, mà còn bởi **media type** trong `Content-Type` và hợp đồng endpoint.

### JSON Merge Patch

Ví dụ `application/merge-patch+json`:

```http
PATCH /v1/profiles/42 HTTP/1.1
Host: api.partner.example
Content-Type: application/merge-patch+json
If-Match: "profile-42-v4"

{"phone":"0911111111"}
```

Theo ngữ nghĩa JSON Merge Patch, những field không xuất hiện thường được giữ nguyên; giá trị `null` cho một member trong object thường biểu thị **xóa member đó**, không phải gán JSON null như một giá trị thông thường. Ví dụ:

```json
{"phone":null}
```

Nếu API cần phân biệt “xóa field” với “field mang giá trị null”, cần chọn định dạng hoặc hợp đồng phù hợp hơn; không tự suy diễn `null` từ ngữ nghĩa của JSON thường.

### JSON Patch

Ví dụ `application/json-patch+json`:

```http
PATCH /v1/profiles/42 HTTP/1.1
Host: api.partner.example
Content-Type: application/json-patch+json
If-Match: "profile-42-v4"

[
  {"op":"test","path":"/name","value":"Lan"},
  {"op":"replace","path":"/phone","value":"0911111111"}
]
```

JSON Patch mô tả các thao tác như `add`, `remove`, `replace`, `move`, `copy` và `test` trên JSON Pointer path. `test` có thể phát hiện điều kiện không còn đúng; `If-Match` bảo vệ trạng thái tài nguyên ở cấp HTTP. Hai cơ chế có thể bổ trợ nhau khi hợp đồng cho phép.

**PATCH không mặc định idempotent.** Chẳng hạn JSON Patch với `{"op":"add","path":"/tags/-","value":"urgent"}` có thể thêm một phần tử vào cuối mảng mỗi lần thực hiện. Một patch ghi đè giá trị cụ thể có thể được thiết kế để có hiệu ứng idempotent, nhưng vẫn cần xét các precondition, hành vi server và response thực tế.

Với request PATCH gồm nhiều thao tác, server phải áp dụng các thay đổi của patch **một cách nguyên tử** theo ngữ nghĩa PATCH: không để lộ trạng thái trung gian của một patch áp dụng dở. Client phải kiểm thử lỗi cú pháp, đường dẫn không tồn tại, xung đột, precondition và khả năng retry.

**Đừng nhầm:** `PATCH` không có nghĩa body JSON bất kỳ sẽ tự động được merge. Nếu server chỉ hỗ trợ `application/json-patch+json` mà client gửi object như `{"phone":"..."}`, server có thể trả `415 Unsupported Media Type` hoặc lỗi validation. Có thể dùng `Accept-Patch` khi server công bố các định dạng PATCH được chấp nhận.

## 7. DELETE: yêu cầu loại bỏ tài nguyên

```http
DELETE /v1/drafts/42 HTTP/1.1
Host: api.partner.example
Authorization: Bearer <access-token>
If-Match: "draft-42-v2"
```

DELETE yêu cầu server bỏ liên kết hiện tại của tài nguyên được định danh bởi URI. Server có thể triển khai xóa vật lý, xóa mềm hoặc quy trình khác; chi tiết này thuộc hợp đồng nghiệp vụ. Phản hồi có thể là:

- `204 No Content`: thao tác hoàn tất, không có response body.
- `200 OK`: thao tác hoàn tất và trả mô tả trạng thái/kết quả.
- `202 Accepted`: đã tiếp nhận yêu cầu nhưng xử lý có thể tiếp tục bất đồng bộ.

DELETE là **idempotent theo hiệu ứng**. Sau một DELETE thành công, DELETE lần nữa có thể trả `404 Not Found` thay vì `204` mà vẫn thỏa ngữ nghĩa idempotent: tài nguyên vẫn không còn ở trạng thái được định danh ban đầu. Vì thế test không nên yêu cầu “hai lần DELETE phải có status code giống hệt nhau”.

Trong tích hợp, cần hỏi thêm: xóa có gây cascade sang tài nguyên khác không? Có thời gian khôi phục không? Có hỗ trợ `If-Match` để tránh xóa phiên bản bị người khác sửa không? Một số API xem thao tác xóa là xóa mềm và có thể cho khôi phục; client phải đọc hợp đồng để xác định hậu quả thực.

Body của DELETE **không có ngữ nghĩa chung được chuẩn hóa** cho mọi HTTP endpoint. Nếu API đối tác đưa điều kiện xóa vào body, phải xác nhận client, gateway và origin đều hỗ trợ; thông thường định danh mục tiêu và điều kiện qua URI/header giúp tương thích hơn.

## 8. Những yếu tố quyết định retry sau sự cố mạng

Phương thức là đầu vào quan trọng cho retry nhưng **không phải tiêu chí duy nhất**. Client phải đồng thời xét kết quả mạng, idempotency theo hợp đồng, trạng thái request, giới hạn thời gian và các tầng retry đang hoạt động.

| Điều kiện | Xử lý đề xuất |
| --- | --- |
| `GET`/`HEAD` gặp lỗi kết nối, `502`/`503`/`504` tạm thời | Có thể retry giới hạn nếu phù hợp SLA và hợp đồng; dùng backoff, jitter |
| `PUT`/`DELETE` gặp timeout sau khi gửi | Có thể cân nhắc retry nếu idempotency thực sự được bảo đảm, đồng thời xử lý `If-Match`/trạng thái cạnh tranh |
| `PATCH` hoặc `POST` timeout trước khi có response | **Không tự động retry** nếu không có bảo đảm idempotency, deduplication hoặc quy trình đối soát |
| Server trả `429 Too Many Requests` | Áp dụng giới hạn tốc độ và `Retry-After` khi thích hợp; retry phải tuân thủ tính an toàn nghiệp vụ |
| `400`, `401`, `403`, `404` hoặc lỗi validation vĩnh viễn | Không retry y nguyên request một cách mù quáng; cần sửa dữ liệu, credential hoặc logic |
| `409 Conflict`, `412 Precondition Failed`, `428 Precondition Required` | Giải quyết xung đột/precondition theo hợp đồng; không tắt điều kiện để ép thành công |

**Phân biệt có response và không có response:** `503` là phản hồi HTTP có status; timeout, TLS failure, DNS error hoặc kết nối reset có thể xảy ra khi **chưa nhận được HTTP response hợp lệ**. Trong trường hợp timeout, request có thể đã được server xử lý. Với POST/PATCH không idempotent, trạng thái cuối cùng có thể **chưa xác định**, cần xử lý nghiệp vụ có trách nhiệm.

### Ví dụ nguy cơ retry chồng tầng

```mermaid
flowchart LR
    A["Ứng dụng retry<br/>tối đa 3 lần gọi"] --> B["SDK retry<br/>tối đa 3 HTTP request / lần gọi"]
    B --> C["API thanh toán"]
    C --> D["Có thể nhận đến 9 request<br/>cho một ý định"]
```

Nếu SDK và ứng dụng đều cho phép tối đa ba lần thử, có thể phát sinh **chín HTTP request** cho một thao tác. Cần xác định rõ “ba lần retry” là ba lần **thử thêm** hay ba lần **tổng cộng**, và kiểm thử bằng stub đếm request thực đến server. Chỉ dựa vào số lần method Java được gọi không đủ.

### Tính idempotent không thay thế deadline

Ngay cả GET an toàn cũng gây tải lên mạng và server. Retry phải có số lần hữu hạn, giới hạn tổng thời gian, khoảng chờ với jitter và có thể ngừng sớm khi deadline nghiệp vụ đã hết. Connection timeout, response timeout và tổng deadline không phải cùng một khái niệm; các giá trị này phụ thuộc API của thư viện HTTP đang dùng.

## 9. Sử dụng JDK `HttpClient` với sáu phương thức

JDK `HttpClient` (Java 11+) cung cấp `GET()`, `POST(...)`, `PUT(...)`, `DELETE()` và `method(...)` cho các trường hợp khác như HEAD, PATCH. Ví dụ sau tập trung vào **cách tạo request**; URI, token và JSON là dữ liệu minh họa, không phải endpoint thật.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class MethodExamples {
    // Tái sử dụng client để quản lý kết nối; không tạo client mới
    // sau mỗi request trong ứng dụng thực.
    private static final HttpClient HTTP = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

    static void demo(String accessToken) throws Exception {
        URI orderUri = URI.create(
            "https://api.partner.example/v1/orders/42");
        URI ordersUri = URI.create(
            "https://api.partner.example/v1/orders");

        HttpRequest get = HttpRequest.newBuilder(orderUri)
            .timeout(Duration.ofSeconds(4))
            .header("Accept", "application/json")
            .header("Authorization", "Bearer " + accessToken)
            .GET()
            .build();

        HttpRequest head = HttpRequest.newBuilder(orderUri)
            .timeout(Duration.ofSeconds(4))
            .header("Authorization", "Bearer " + accessToken)
            .method("HEAD", HttpRequest.BodyPublishers.noBody())
            .build();

        HttpRequest post = HttpRequest.newBuilder(ordersUri)
            .timeout(Duration.ofSeconds(4))
            .header("Authorization", "Bearer " + accessToken)
            .header("Content-Type", "application/json")
            .header("Idempotency-Key", "request-unique-per-intent")
            .POST(HttpRequest.BodyPublishers.ofString(
                "{\"customerId\":\"c-7\",\"items\":[]}"))
            .build();

        // Đây là biểu diễn đầy đủ theo hợp đồng giả định của API.
        HttpRequest put = HttpRequest.newBuilder(orderUri)
            .timeout(Duration.ofSeconds(4))
            .header("Authorization", "Bearer " + accessToken)
            .header("Content-Type", "application/json")
            .header("If-Match", "\"order-42-v7\"")
            .PUT(HttpRequest.BodyPublishers.ofString(
                "{\"id\":\"42\",\"status\":\"PAID\",\"note\":\"priority\"}"))
            .build();

        HttpRequest patch = HttpRequest.newBuilder(orderUri)
            .timeout(Duration.ofSeconds(4))
            .header("Authorization", "Bearer " + accessToken)
            .header("Content-Type", "application/merge-patch+json")
            .header("If-Match", "\"order-42-v7\"")
            .method("PATCH", HttpRequest.BodyPublishers.ofString(
                "{\"note\":\"urgent\"}"))
            .build();

        HttpRequest delete = HttpRequest.newBuilder(orderUri)
            .timeout(Duration.ofSeconds(4))
            .header("Authorization", "Bearer " + accessToken)
            .header("If-Match", "\"order-42-v7\"")
            .DELETE()
            .build();

        // Chỉ thực hiện GET để minh họa; không gửi POST/PUT/PATCH/
        // DELETE đến một dịch vụ thật khi chưa có dữ liệu/hợp đồng.
        HttpResponse<String> response = HTTP.send(
            get, HttpResponse.BodyHandlers.ofString());

        int status = response.statusCode();
        if (status == 200) {
            String json = response.body(); // Parse JSON theo DTO thực.
        } else {
            // Phân loại status theo hợp đồng, gồm 4xx/5xx;
            // GET này không gửi If-None-Match nên 304 là bất thường.
            throw new IllegalStateException("HTTP " + status);
        }
    }
}
```

**Điểm cần chú ý khi áp dụng:**

1. Việc tạo đối tượng `HttpRequest` chưa gửi request. `HTTP.send(...)` hoặc `sendAsync(...)` mới thực hiện I/O.
2. Ví dụ chỉ gửi GET; các biến `post`, `put`, `patch`, `delete` dùng để minh họa cách cấu hình. Trong code thực, chỉ xây request khi nghiệp vụ có ý định sử dụng, và dùng token hợp lệ qua hệ thống quản lý credential.
3. JDK `HttpClient` không tự chuyển `404`/`503` thành exception nghiệp vụ; `send` có thể trả `HttpResponse` với status đó. Lỗi kết nối, TLS hoặc timeout được báo qua exception.
4. `BodyPublishers.ofString(...)` dùng UTF-8 theo mặc định của JDK; API có thể yêu cầu charset hoặc media type cụ thể. Đừng giả định body phù hợp chỉ vì JSON hợp lệ.
5. `HttpRequest.timeout` giới hạn thời gian request theo cơ chế của JDK, còn `connectTimeout` liên quan thiết lập kết nối. Timeout cũng **không tự động bảo đảm retry an toàn**.
6. Nếu gửi HEAD, dùng handler bỏ body và đọc header, ví dụ `HTTP.send(head, HttpResponse.BodyHandlers.discarding())`; không mong đợi response body.

## 10. Sử dụng Spring `RestClient` và `WebClient`

Trong Spring, các fluent API thể hiện phương thức rõ ràng, giúp gắn body, header và xử lý response. Ví dụ dưới đây giả định đã có DTO `OrderDto` và payload hợp đồng phù hợp, đã cấu hình HTTP transport, timeout, codec JSON và credential.

### `RestClient` cho luồng đồng bộ

```java
import java.util.Map;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

RestClient restClient = RestClient.builder()
    .baseUrl("https://api.partner.example")
    .build();

OrderDto order = restClient.get()
    .uri("/v1/orders/{id}", "42")
    .retrieve()
    .body(OrderDto.class);

ResponseEntity<OrderDto> created = restClient.post()
    .uri("/v1/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .header("Idempotency-Key", idempotencyKey)
    .body(createOrderRequest)
    .retrieve()
    .toEntity(OrderDto.class);

ResponseEntity<Void> patched = restClient.patch()
    .uri("/v1/orders/{id}", "42")
    .contentType(MediaType.parseMediaType("application/merge-patch+json"))
    .header("If-Match", etagFromPreviousGet)
    .body(Map.of("note", "urgent"))
    .retrieve()
    .toBodilessEntity();
```

`RestClient` còn cung cấp `head()`, `put()` và `delete()`. `retrieve()` theo mặc định báo lỗi cho status `4xx`/`5xx`; ứng dụng nên xử lý `404`, `409`, `412`, `429` và `503` theo hợp đồng, thay vì áp dụng cùng một nhánh retry cho mọi exception. Đoạn mã giả định biến `idempotencyKey` được tạo cho **một ý định nghiệp vụ** và `etagFromPreviousGet` là ETag có dấu nháy do server trả.

### `WebClient` cho luồng reactive

```java
import java.util.Map;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
    .baseUrl("https://api.partner.example")
    .build();

Mono<OrderDto> orderResult = webClient.get()
    .uri("/v1/orders/{id}", "42")
    .retrieve()
    .bodyToMono(OrderDto.class);

Mono<ResponseEntity<Void>> patchResult = webClient.patch()
    .uri("/v1/orders/{id}", "42")
    .contentType(MediaType.parseMediaType("application/merge-patch+json"))
    .header("If-Match", etagFromPreviousGet)
    .bodyValue(Map.of("note", "urgent"))
    .retrieve()
    .toBodilessEntity();
```

Khi dùng `WebClient`, việc có `Mono` chưa đồng nghĩa request đã chạy; thực thi xảy ra khi có subscription. Không dùng `.block()` tùy tiện trên luồng event-loop reactive. Với cả hai client của Spring, **lựa chọn HTTP method không quyết định retry tự động**: nếu có retry do SDK, filter, Reactor operator hoặc gateway, cần kiểm tra số request cuối cùng đến backend.

### Đừng thay method để “qua lỗi”

Nếu endpoint công bố PUT nhưng client gửi POST vì dễ tạo body hơn, gateway/server có thể trả `405 Method Not Allowed`. Phản hồi `405` thường đi kèm header `Allow` chỉ ra các phương thức origin hỗ trợ tại tài nguyên đó. Cần đọc API contract và sửa request chính xác; không tự động đổi sang phương thức khác. Một số môi trường hạn chế method hoặc dùng method override theo giao thức riêng; chỉ áp dụng khi đã được nhà cung cấp công bố và kiểm thử qua các tầng mạng.

## 11. Thực hành xử lý status theo từng method

Status không chỉ báo thành công/thất bại mà còn mô tả kết quả của **tác vụ cụ thể**:

| Status | Khi nào đáng chú ý | Cách client nên hiểu |
| --- | --- | --- |
| `200 OK` | GET có body, POST xử lý và trả kết quả, PUT/PATCH/DELETE có thể trả body | Đọc body đúng media type nếu hợp đồng cho phép |
| `201 Created` | POST hoặc PUT tạo mới tài nguyên | Kiểm tra `Location`/body theo hợp đồng để biết URI đối tượng |
| `202 Accepted` | POST/DELETE hoặc thao tác xử lý bất đồng bộ | Chưa chắc đã hoàn tất; dùng job/status endpoint nếu có |
| `204 No Content` | PUT/PATCH/DELETE hoàn tất mà không trả body | Không cố parse JSON từ body rỗng |
| `206 Partial Content` | GET với Range hợp lệ | Xử lý byte-range và các header liên quan nếu tải từng phần |
| `304 Not Modified` | Conditional GET/HEAD | Dùng bản cache phù hợp, không xem là JSON body mới |
| `400 Bad Request` | Phương thức/body/query/validation không hợp lệ | Sửa request trước khi gọi lại |
| `401 Unauthorized` / `403 Forbidden` | Thiếu/sai xác thực hoặc không đủ quyền | Kiểm tra credential/quyền; tránh vòng retry vô hạn |
| `404 Not Found` | URI không có tài nguyên hiện tại | Không tự kết luận rằng DELETE có tác dụng thất bại |
| `405 Method Not Allowed` | Tài nguyên không chấp nhận method | Xem `Allow` và hợp đồng API |
| `409 Conflict` | Xung đột trạng thái nghiệp vụ | Giải quyết xung đột; không retry nguyên trạng |
| `412 Precondition Failed` | `If-Match`/`If-None-Match` không còn đúng | Tải lại, so sánh và quyết định update mới |
| `415 Unsupported Media Type` | Content-Type body không được API hỗ trợ | Đổi đúng patch/document format theo hợp đồng |
| `428 Precondition Required` | Server yêu cầu conditional request | Bổ sung điều kiện hợp lệ sau khi lấy ETag/trạng thái |
| `429 Too Many Requests` | Quá quota/rate limit | Tôn trọng `Retry-After` và budget nếu có thể retry |
| `502`/`503`/`504` | Gateway/upstream tạm lỗi | Phân loại lỗi mạng, retry có điều kiện và quan sát downstream |

Không được giả định “mọi response thành công đều có body” hoặc “mọi lỗi đều là `5xx`”. Với `HEAD` và `204`, body bị cấm/không có theo ngữ nghĩa phản hồi. Với `202`, thành công tiếp nhận không đồng nghĩa kết quả nghiệp vụ đã hoàn tất.

## 12. An toàn, xác thực và quan sát

### Xác thực và quyền

Server phải kiểm tra quyền với **mọi method**, kể cả GET và HEAD nếu tài nguyên riêng tư. POST/PUT/PATCH/DELETE thay đổi trạng thái nên đặc biệt cần authorization, validation và chống thao tác lặp ngoài ý muốn. Không gửi Bearer token/API key trong URI nếu có thể dùng header được hỗ trợ; log hoặc trace rất dễ ghi lại URI.

Safe method giúp giảm tác dụng phụ không mong muốn nhưng **không thay thế kiểm tra quyền** hay cơ chế bảo vệ chống CSRF phù hợp với loại credential và kiến trúc web. Gateway có thể chặn method, giới hạn quota hoặc chấm dứt TLS, nhưng client vẫn phải gửi request đúng hợp đồng.

### Telemetry và kiểm soát lỗi

Đo ít nhất method, route template (thay ID bằng `{id}`), đối tác đích, status nếu nhận được, latency, loại lỗi I/O, số lần retry và trace/correlation ID. Tránh log token, body nhạy cảm và query chứa PII. Cần phân biệt:

- **Lỗi HTTP có response:** ví dụ `409`, `412`, `429`, `503`.
- **Không có response HTTP hoàn chỉnh:** lỗi DNS, TLS handshake, timeout, connection refused/reset.

Khi client dùng một pool kết nối hoặc HTTP/2 multiplexing, request ở nhiều method có thể chia sẻ transport, nhưng ý nghĩa retry và thứ tự nghiệp vụ của từng thao tác vẫn độc lập. Không giả định response đến theo đúng thứ tự gửi request.

## 13. Kiểm thử hợp đồng và mạng bất thường

Với WireMock, MockWebServer hoặc HTTP stub tương đương, kiểm tra **method thực gửi, path, header, body và số request**. Test chỉ mock phương thức Java trong adapter thì không phát hiện ứng dụng gửi sai HTTP method hoặc chuyển JSON sang media type khác.

| Ca kiểm thử | Điều cần kiểm chứng |
| --- | --- |
| `GET /orders/42`, `HEAD /orders/42` | GET có body; HEAD không có body; header metadata đúng theo hợp đồng |
| `GET` với `If-None-Match` | `304` được xử lý qua cache hợp lệ, không parse body |
| `POST /orders` lần đầu thành công, response bị mất | Không tạo hai đơn; dùng idempotency key hoặc đối soát |
| `PUT` cùng nội dung hai lần | Trạng thái cuối tương đương một lần PUT; response/status có thể khác |
| `PUT` với ETag cũ | Server trả `412`; adapter xử lý xung đột, không bỏ điều kiện |
| `PATCH` với JSON Merge Patch | Field không gửi được giữ nguyên; `null` có ý nghĩa đúng hợp đồng |
| `PATCH` với JSON Patch `add /items/-` | Nhận diện thao tác có thể không idempotent, hạn chế retry |
| `DELETE` hai lần | Trạng thái cuối đã xóa; không buộc hai status phải giống nhau |
| `405`/`415` | Client không tự đổi method/Content-Type trái hợp đồng |
| `429` với `Retry-After` | Budget và backoff đúng; chỉ retry method/tác vụ an toàn theo hợp đồng |
| DNS/TLS/connection reset/response chậm | Phân biệt exception với status; không giả định server chưa xử lý |
| Nhiều request đồng thời | Pool, timeout, deadline và việc đóng/hủy request không làm cạn tài nguyên |
| Log/metric/trace | Ghi method, endpoint mẫu, retry, lỗi; không lộ credential hay payload nhạy cảm |

### Bài tập thiết kế

Hãy xét API quản lý kho hàng với các yêu cầu:

1. Lấy thông tin sản phẩm và ETag hiện tại.
2. Xem dung lượng tài liệu hướng dẫn mà không tải toàn bộ.
3. Tạo phiếu nhập kho với ID do server cấp; mạng có thể timeout.
4. Đổi toàn bộ cấu hình của một kho theo phiên bản đã đọc.
5. Thêm một phần tử vào danh sách vị trí lưu kho.
6. Xóa một phiếu nháp khi chưa bị người khác cập nhật.

**Gợi ý:**

1. Dùng **GET**; lưu ETag nếu API hỗ trợ cache hoặc cập nhật có điều kiện.
2. Dùng **HEAD** nếu endpoint hỗ trợ và cung cấp `Content-Length` phù hợp; không bắt buộc phải tải GET body.
3. Dùng **POST** theo hợp đồng; yêu cầu idempotency key hoặc quy trình đối soát, đặc biệt khi không nhận được response.
4. Dùng **PUT** với biểu diễn đầy đủ và `If-Match` nếu server hỗ trợ, để tránh ghi đè cập nhật đồng thời.
5. Dùng **PATCH** theo đúng patch media type; nếu dùng JSON Patch `add` vào cuối mảng, không tự retry vô điều kiện.
6. Dùng **DELETE** với `If-Match` khi API hỗ trợ, xác nhận cách xử lý `204`, `202` hoặc `404`.

## 14. Checklist trước khi gửi HTTP request

- [ ] Đã đọc tài liệu API về **method, URI, query, body, headers và status** cho đúng endpoint.
- [ ] Đã phân biệt **safe**, **idempotent** và **cacheable**; không suy luận tính chất từ tên hàm nghiệp vụ.
- [ ] Không gửi body GET/HEAD hoặc DELETE theo giả định riêng khi API không công bố hỗ trợ.
- [ ] Với POST có side effect, đã định nghĩa idempotency hoặc đối soát khi timeout.
- [ ] Với PUT, đã xác nhận semantics thay thế và tác động của field vắng mặt.
- [ ] Với PATCH, đã chọn đúng `Content-Type`, patch document và chính sách retry.
- [ ] Với PUT/PATCH/DELETE cần tránh lost update, đã kiểm tra `ETag`/`If-Match` hoặc phiên bản tương đương.
- [ ] Đã xử lý các status `200`, `201`, `202`, `204`, `304`, `405`, `409`, `412`, `415`, `429` và lỗi mạng theo hợp đồng.
- [ ] Đã cấu hình timeout/deadline và kiểm tra retry ở **tất cả** tầng client, SDK, gateway.
- [ ] Đã kiểm thử method thực gửi, body, header, số request, lỗi mạng và quan sát mà không lộ dữ liệu nhạy cảm.

**Ghi nhớ:** **GET/HEAD** yêu cầu đọc, **POST** gửi dữ liệu để tài nguyên xử lý, **PUT** thay thế trạng thái tài nguyên đích, **PATCH** áp dụng một tập thay đổi và **DELETE** yêu cầu loại bỏ tài nguyên. Chọn đúng phương thức dựa trên **hợp đồng API**, đồng thời hiểu tính an toàn, idempotency, điều kiện phiên bản và rủi ro retry khi thiết kế HTTP client tin cậy.
