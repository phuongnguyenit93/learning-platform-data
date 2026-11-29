# PUT: tạo hoặc thay thế trạng thái biểu diễn tại tài nguyên đích

**PUT** là phương thức HTTP yêu cầu server **tạo trạng thái của tài nguyên đích nếu được phép, hoặc thay thế trạng thái hiện có bằng trạng thái được xác định bởi biểu diễn trong nội dung request**. Khác với POST, nơi tài nguyên đích tự quyết định cách xử lý dữ liệu được gửi đến, PUT diễn đạt một ý định cụ thể: *hãy làm cho tài nguyên ở URI này có trạng thái tương ứng với representation mà tôi gửi*.

Ví dụ, ứng dụng cấu hình hồ sơ có thể gửi `PUT /profiles/u42` kèm JSON chứa toàn bộ trạng thái hồ sơ có thể chỉnh sửa. Nếu tài nguyên đã tồn tại và server chấp nhận yêu cầu, nội dung mới được áp dụng tại **chính URI đích**. Nếu chưa tồn tại và server cho phép client tạo tài nguyên tại URI đó, server có thể tạo mới. HTTP không mặc định cấp quyền tạo mới hay áp dụng bất kỳ JSON schema nào; hợp đồng API và chính sách của tài nguyên quyết định chi tiết.

Bài thuộc chương **Phương thức HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Để hiểu PUT đầy đủ, ta theo dõi toàn bộ hành trình HTTP request-response: URI, method, request header và body, status và response header, phiên bản giao thức, kết nối, cache, redirect, content negotiation và lỗi truyền tải.

Sau bài học, bạn có thể:

- Giải thích PUT là **tạo hoặc thay thế trạng thái tại URI đích** và so sánh đúng với POST, PATCH, GET.
- Đọc và tạo PUT request/response, diễn giải `201 Created`, `200 OK`, `204 No Content` và các status lỗi.
- Hiểu **idempotent** không đồng nghĩa mọi lần PUT có cùng status, không đổi ETag hay an toàn gửi lại mọi lúc.
- Dùng `If-Match`, `ETag` và `If-None-Match: *` để tránh ghi đè ngoài ý muốn hoặc chỉ tạo khi chưa tồn tại.
- Phân tích cache invalidation, validator sau biến đổi dữ liệu, redirect, negotiation và tác động của HTTP/1.1–HTTP/3.
- Thực hành PUT bằng `curl` và Java `HttpClient`, đồng thời chẩn đoán các lỗi kết nối hoặc cập nhật cạnh tranh.

## 1. Hiểu tài nguyên đích, biểu diễn và trạng thái sau PUT

Xét URI:

```text
https://api.example.com/profiles/u42
```

Trong request `PUT /profiles/u42`:

| Thành phần | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| Scheme và host | Gửi đến hệ thống nào, qua giao thức nào? | `https://api.example.com` |
| Path | Tài nguyên đích nào được tạo/thay thế? | `/profiles/u42` |
| Method | Client muốn server làm gì với tài nguyên đích? | `PUT` |
| Request `Content-Type` | Biểu diễn được gửi có định dạng gì? | `application/json` |
| Request body | Trạng thái mong muốn được mô tả bằng dữ liệu nào? | `{"displayName":"Lan",...}` |
| `If-Match` (nếu dùng) | Chỉ thực hiện khi tài nguyên vẫn ở phiên bản dự kiến? | `"profile-v7"` |
| Response status | Server đã làm gì và kết quả ra sao? | `204 No Content` |

**Tài nguyên** là đối tượng được URI định danh; **representation** là nội dung truyền qua HTTP để mô tả một trạng thái của đối tượng đó. PUT yêu cầu trạng thái tài nguyên đích tương ứng với representation gửi lên. Điều này **không có nghĩa server bắt buộc lưu từng byte body nguyên xi vào đĩa**: hệ thống có thể xác thực, chuyển thành mô hình dữ liệu, cập nhật database hoặc kiểm tra ràng buộc.

Cũng không nên hiểu PUT là “cập nhật một vài trường bất kỳ” chỉ vì body có JSON. **Mặc định về ngữ nghĩa, PUT là thay thế trạng thái biểu diễn tại URI đích**, theo hợp đồng của tài nguyên. Nếu gửi thiếu các trường bắt buộc, server có thể từ chối hoặc áp dụng quy tắc thay thế được API định nghĩa; client không được mặc nhiên cho rằng các trường vắng mặt sẽ được giữ nguyên.

Trong API có phân quyền theo trường, server có thể quản lý những dữ liệu như ID, ngày tạo hoặc audit metadata ngoài representation client được phép thay thế. Hợp đồng phải nói rõ phần trạng thái nào thuộc trách nhiệm client; không tự suy diễn rằng PUT sẽ ghi đè mọi cột dữ liệu trong database.

### Luồng PUT thay thế tài nguyên hiện có

```mermaid
sequenceDiagram
    participant C as Client
    participant S as API /profiles/u42
    participant D as Storage
    C->>S: PUT /profiles/u42 + JSON + If-Match
    Note over S: Xác thực, phân quyền, kiểm tra kiểu nội dung và phiên bản
    S->>D: Ghi trạng thái biểu diễn mới tại URI đích
    D-->>S: Commit thành công
    S-->>C: 204 No Content (+ ETag nếu hợp lệ)
    C->>S: GET /profiles/u42
    S-->>C: 200 OK + trạng thái hiện tại
```

PUT và GET kết nối với nhau theo cách này: PUT yêu cầu **thiết lập trạng thái**, còn GET yêu cầu **đọc biểu diễn hiện tại**. Response của PUT có thể không mang body; client có thể GET tiếp nếu cần kiểm tra representation sau xử lý.

## 2. Đọc request và response PUT trong HTTP/1.1

Giả sử client đã đọc tài nguyên và nhận validator mạnh `ETag: "profile-v7"` từ GET. Client muốn thay thế hồ sơ bằng JSON UTF-8:

```http
PUT /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
If-Match: "profile-v7"
Content-Length: 51

{"displayName":"Lan","timezone":"Asia/Ho_Chi_Minh"}
```

Server xác nhận điều kiện khớp, chấp nhận và lưu **nguyên dạng request representation**; một response hợp lệ có thể là:

```http
HTTP/1.1 204 No Content
ETag: "profile-v8"
Cache-Control: no-store

```

Giải thích từng phần:

1. **`PUT`** là method; **`/profiles/u42`** là resource target, không phải thao tác tùy ý có tên "update".
2. **`Content-Type: application/json`** mô tả media type của body được gửi lên. Server có thể từ chối kiểu không hỗ trợ bằng `415 Unsupported Media Type`.
3. **`Accept: application/json`** nói client muốn loại biểu diễn phản hồi nào *nếu response có nội dung*. `204` thành công vẫn không có content.
4. **`If-Match: "profile-v7"`** yêu cầu điều kiện phiên bản hiện tại khớp validator được client biết. Khi không khớp, server thông thường trả `412 Precondition Failed`.
5. **`Content-Length: 51`** là số byte body thực tế của JSON ASCII minh họa. HTTP/1.1 cần framing hợp lệ; thư viện HTTP nên chịu trách nhiệm tính độ dài thay vì code ứng dụng tự đoán.
6. **`204 No Content`** nghĩa là cập nhật thành công và response không có body. Không cố parse JSON từ response rỗng.
7. **`ETag: "profile-v8"`** trong ví dụ hợp lệ với giả thiết server lưu request representation **không biến đổi** và validator phản ánh representation mới. Điều kiện này rất quan trọng với PUT (phần 8).
8. **`Cache-Control: no-store`** là chính sách tránh lưu response; riêng response PUT vốn không phải response cacheable theo HTTP Semantics.

Dòng trống tách phần header với phần nội dung thông điệp. Request có body JSON; response `204` không có body. Nếu phần thân chứa ký tự có dấu, `Content-Length` phải tính bằng octet UTF-8, không phải số ký tự Unicode.

### PUT không bắt buộc lúc nào cũng gửi body?

Về mặt HTTP, request PUT có thể có nội dung rỗng nếu tài nguyên đích định nghĩa một biểu diễn rỗng có ý nghĩa. Nhưng **API cụ thể thường yêu cầu representation hợp lệ**. Không có body hoặc body rỗng có thể bị từ chối vì sai media type, thiếu schema hay vi phạm ràng buộc. Không dùng PUT rỗng như một cách thay thế cho DELETE nếu hợp đồng API không định nghĩa rõ.

## 3. Tạo mới bằng PUT: client chọn URI đích

PUT còn có thể tạo tài nguyên tại URI được yêu cầu, **nếu server cho phép**. Ví dụ client chọn một slug ổn định:

```http
PUT /documents/team-guide HTTP/1.1
Host: api.example.com
Content-Type: application/json
If-None-Match: *
Content-Length: 45

{"title":"Team guide","summary":"HTTP notes"}
```

Nếu chưa có representation hiện tại ở URI đó và server cho phép tạo mới:

```http
HTTP/1.1 201 Created
Location: /documents/team-guide
Content-Type: application/json

{"id":"team-guide","title":"Team guide","createdAt":"2026-11-29T09:00:00Z"}
```

Ở đây **`201 Created` là status chuẩn khi PUT đã tạo tài nguyên đích chưa tồn tại**. `Location` có thể giúp client xác nhận URI tài nguyên, dù với PUT thông thường URI đó đã nằm ngay trong request target. Response body có thể bổ sung thông tin do server sinh ra như thời gian tạo; không bắt buộc giống request body.

**`If-None-Match: *`** là điều kiện “chỉ tạo khi chưa có representation hiện tại”. Nếu tài nguyên đã tồn tại, server thường trả `412 Precondition Failed`, tránh vô tình thay thế trạng thái của người khác. Khi client đã biết URI cần tạo, mẫu này hữu ích hơn việc gửi PUT vô điều kiện để làm “upsert”.

Không phải mọi endpoint đều hỗ trợ tạo mới bằng PUT. API có thể chỉ cho cập nhật resource hiện có, từ chối URI không hợp lệ, kiểm tra quyền ghi hoặc yêu cầu tạo mới qua POST để server chọn ID. Nếu tài nguyên đích có ràng buộc không cho phép representation mới, server có thể trả `409 Conflict` hoặc lỗi phù hợp khác.

### Chọn POST hay PUT khi tạo tài nguyên?

| Nhu cầu | Method thường phù hợp | Ví dụ |
|---|---|---|
| Server tự cấp ID, client yêu cầu bộ sưu tập xử lý dữ liệu tạo mục mới | **POST** vào bộ sưu tập | `POST /orders` → `Location: /orders/123` |
| Client đã chọn một URI xác định và yêu cầu thiết lập trạng thái tại đó | **PUT** vào URI ấy | `PUT /documents/team-guide` |
| Chỉ đọc nội dung tài nguyên hiện tại | **GET** | `GET /documents/team-guide` |
| Chỉ sửa một phần trạng thái với patch document phù hợp | **PATCH** | `PATCH /documents/team-guide` |

**PUT không tạo ngẫu nhiên một URI khác theo ý server.** Nếu server muốn nội dung đặt tại URI khác, HTTP cung cấp cơ chế phản hồi redirect phù hợp để client quyết định gửi yêu cầu đến đích mới. Điều này khác POST, khi server thường xử lý trên URI bộ sưu tập và cấp URI tài nguyên mới như một kết quả.

## 4. PUT, POST, PATCH, GET và DELETE khác nhau thế nào?

| Method | Ý định cốt lõi | Safe? | Idempotent theo ngữ nghĩa method? |
|---|---|---|---|
| **GET** | Yêu cầu lấy biểu diễn tài nguyên | Có | Có |
| **HEAD** | Lấy thông tin phản hồi của GET mà không có content | Có | Có |
| **POST** | Yêu cầu tài nguyên đích xử lý nội dung theo ngữ nghĩa riêng | Không | Không mặc định |
| **PUT** | Tạo hoặc thay thế trạng thái tài nguyên đích theo representation gửi lên | Không | **Có** |
| **PATCH** | Áp dụng một tập thay đổi theo ngữ nghĩa patch document | Không | Không mặc định |
| **DELETE** | Yêu cầu xóa liên kết giữa tài nguyên và chức năng hiện tại | Không | Có |

**PUT không safe:** client chủ động yêu cầu thay đổi trạng thái tài nguyên đích, nên trình duyệt, bộ preview link hoặc crawler không nên tự động phát PUT như phát GET.

**PUT idempotent:** lặp lại *cùng một yêu cầu PUT* trong cùng điều kiện có tác động được yêu cầu lên trạng thái đích tương đương với một lần PUT. Ví dụ gửi cùng representation đầy đủ đến `/settings/u42` không có nghĩa “tăng thêm một đơn vị” mỗi lần, mà là “thiết lập cài đặt thành giá trị này”.

Tuy vậy:

- Idempotent **không yêu cầu response giống hệt nhau**. Lần đầu tạo mới có thể trả `201`; lần tiếp theo cùng URI và body (nếu server cho phép thay thế) có thể trả `200` hoặc `204`.
- Idempotent **không có nghĩa tuyệt đối không có tác dụng phụ**. Server có thể ghi log, thống kê, kiểm tra quyền và audit, hoặc tạo phiên bản lịch sử theo quy tắc ứng dụng.
- Idempotent **không bảo đảm cùng giá trị mãi mãi** trước thay đổi cạnh tranh từ request khác. Client cần điều kiện phiên bản nếu muốn tránh ghi đè.
- Một PUT không được thiết kế theo ngữ nghĩa “tăng số dư mỗi lần gọi”; thao tác như vậy giống lệnh xử lý, thường thích hợp với POST hơn.

## 5. Vì sao PUT đại diện cho thay thế, không phải vá một phần?

Giả sử representation hiện tại của `/profiles/u42`:

```json
{
  "displayName": "Lan",
  "timezone": "Asia/Ho_Chi_Minh",
  "emailNotifications": true
}
```

Client gửi:

```http
PUT /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"displayName":"Lan"}
```

**Không được tự kết luận rằng hai trường còn lại sẽ giữ nguyên.** Với ngữ nghĩa thay thế, server cần hiểu representation được gửi là trạng thái mới ở phạm vi tài nguyên mà PUT quản lý. Nếu hợp đồng đòi đủ các trường, request thiếu có thể bị từ chối. Nếu API quy định giá trị mặc định cho trường vắng mặt, chúng có thể thay đổi. Một số API dùng PUT để cập nhật một vài trường, nhưng hành vi đó phải được **tài liệu hóa cụ thể**, tránh client suy từ chữ PUT.

Nếu nhu cầu chỉ là thay đổi một trường mà vẫn giữ nguyên các trường khác, PATCH với định dạng và quy tắc patch đã thỏa thuận thường phù hợp hơn:

```http
PATCH /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json

{"displayName":"Lan"}
```

`application/merge-patch+json` có ngữ nghĩa riêng theo JSON Merge Patch (RFC 7396). Không được tùy tiện coi mọi body JSON của PATCH là merge patch; API cần khai báo media type và quy tắc cập nhật.

### Content-Range và PUT

Một số client nghĩ rằng gửi `Content-Range: bytes=0-1023/4096` trong PUT sẽ thay một đoạn của tài nguyên lớn. **Đó không phải cách làm PUT từng phần theo chuẩn.** RFC 9110 yêu cầu origin server **từ chối PUT chứa header `Content-Range` với `400 Bad Request`**, vì dữ liệu nhiều khả năng là một phần bị gửi nhầm như biểu diễn đầy đủ.

Nếu cần thay một phần tệp, hãy dùng hợp đồng upload theo phần riêng hoặc PATCH khi server hỗ trợ định dạng phù hợp. GET có `Range` là một cơ chế **đọc từng phần**, không phải cách ghi từng phần bằng PUT.

## 6. Kết quả PUT: 201, 200, 204 và các status lỗi

| Status | Ý nghĩa khi dùng PUT | Phản ứng phù hợp |
|---|---|---|
| `201 Created` | PUT thành công và tạo tài nguyên đích mới | Đọc `Location`/metadata, cân nhắc GET để lấy trạng thái |
| `200 OK` | Thay thế thành công tài nguyên đã có, response có representation/trạng thái kết quả | Đọc response body theo `Content-Type` |
| `204 No Content` | Thay thế thành công, không gửi nội dung response | Xử lý thành công mà không parse body |
| `301` / `308` | URI đích cần chuyển sang URI mới theo chỉ dẫn chuyển hướng lâu dài | Kiểm tra `Location` và việc gửi lại PUT |
| `307` | Tạm thời chuyển hướng nhưng giữ method khi theo redirect | Kiểm tra URI đích và khả năng replay body |
| `400 Bad Request` | Request không hợp lệ, kể cả PUT có `Content-Range` | Sửa request/framing |
| `401 Unauthorized` | Cần thông tin xác thực hợp lệ | Kiểm tra credentials và `WWW-Authenticate` |
| `403 Forbidden` | Server hiểu yêu cầu nhưng từ chối | Kiểm tra quyền ghi trên tài nguyên |
| `404 Not Found` | Không tìm thấy hoặc không tiết lộ resource, việc tạo không được hỗ trợ tại URI | Kiểm tra URI và hợp đồng tạo mới |
| `405 Method Not Allowed` | Resource đích không hỗ trợ PUT | Xem `Allow` |
| `409 Conflict` | Representation xung đột với trạng thái hoặc ràng buộc của resource đích | Kiểm tra dữ liệu hiện tại/quy tắc nghiệp vụ |
| `412 Precondition Failed` | `If-Match`, `If-None-Match` hoặc điều kiện tương ứng không đạt | Đọc lại tài nguyên, giải quyết xung đột |
| `413 Content Too Large` | Body vượt giới hạn server chấp nhận | Giảm kích thước hoặc đổi cơ chế upload |
| `415 Unsupported Media Type` | Media type/content coding request không hỗ trợ | Kiểm tra `Content-Type`, `Content-Encoding` |
| `422 Unprocessable Content` | Nội dung có thể đọc cú pháp nhưng không xử lý được chỉ dẫn bên trong | Sửa dữ liệu theo hợp đồng API |
| `428 Precondition Required` | Server yêu cầu request cập nhật phải kèm điều kiện | Lấy validator rồi gửi `If-Match` |
| `429 Too Many Requests` | Quá giới hạn tần suất | Giảm nhịp gửi, tôn trọng `Retry-After` nếu có |
| `500` / `502` / `503` / `504` | Lỗi server, gateway hoặc dịch vụ phụ thuộc | Kiểm tra kết quả thực tế và retry phù hợp |

Theo RFC 9110, khi PUT **tạo tài nguyên mới**, origin server phải thông báo `201 Created` nếu hoàn thành thành công. Khi PUT **sửa representation hiện có** thành công, server phải gửi `200 OK` hoặc `204 No Content`. Quy tắc này giúp client phân biệt thao tác tạo mới với thay thế, nhưng status **không đủ để nói nội dung trong database khác trước bao nhiêu**.

`409` và `412` dễ nhầm:

- `409 Conflict` cho thấy nội dung hoặc hành động xung đột với trạng thái/ràng buộc tài nguyên, ví dụ URI chỉ dành cho file ảnh nhưng client gửi dữ liệu không phù hợp.
- `412 Precondition Failed` nghĩa là **điều kiện client yêu cầu trong header không thỏa**, thường gặp khi `If-Match` chứa ETag cũ.

Các mã lỗi cần đi cùng cấu trúc lỗi ứng dụng rõ ràng nếu có body; không dựa duy nhất vào chữ mô tả của status để xác định mọi nguyên nhân nghiệp vụ.

### Ví dụ response 200 và 204

Thành công với kết quả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"displayName":"Lan","timezone":"Asia/Ho_Chi_Minh"}
```

Thành công không gửi nội dung:

```http
HTTP/1.1 204 No Content
ETag: "profile-v8"

```

Cả hai đều có thể đúng cho PUT cập nhật hiện có. Với `204`, không có body JSON ngay cả khi request khai báo `Accept: application/json`.

## 7. Conditional PUT với ETag: tránh ghi đè cập nhật của người khác

Hai client cùng đọc hồ sơ rồi sửa là một bài toán **lost update**:

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Server
    A->>S: GET /profiles/u42
    S-->>A: 200 + ETag "v7" + trạng thái S7
    B->>S: GET /profiles/u42
    S-->>B: 200 + ETag "v7" + trạng thái S7
    A->>S: PUT /profiles/u42 + If-Match "v7" + SA
    S-->>A: 204 + ETag "v8"
    B->>S: PUT /profiles/u42 + If-Match "v7" + SB
    S-->>B: 412 Precondition Failed
    Note over B: GET lại và giải quyết xung đột
```

Nếu B gửi PUT **không có `If-Match`**, trạng thái từ A có thể bị ghi đè bởi bản cũ của B. PUT vẫn idempotent nhưng **không ngăn lost update**. Đây là lý do quan trọng để dùng conditional request khi nhiều người hoặc nhiều service có thể sửa cùng tài nguyên.

Quy trình cập nhật an toàn:

1. Gửi `GET /profiles/u42` để nhận biểu diễn hiện tại và `ETag: "profile-v7"`.
2. Cho người dùng sửa trạng thái từ phiên bản đó.
3. Gửi `PUT /profiles/u42` với representation mới và `If-Match: "profile-v7"`.
4. Nếu trả `200`/`204`, cập nhật thành công; nếu trả `412`, **GET lại** và cho phép client xác định nên giữ thay đổi nào.
5. Nếu `428 Precondition Required`, server yêu cầu dùng điều kiện để ngăn cập nhật vô điều kiện.

**`If-Match` dùng phép so khớp ETag mạnh (strong comparison)**; validator yếu như `W/"profile-v7"` không phù hợp cho trường hợp cần phát hiện thay đổi byte chính xác. Có thể dùng `If-Unmodified-Since` với `Last-Modified` trong một số hệ thống, nhưng độ chính xác theo thời gian thường kém hơn ETag.

Để **chỉ tạo khi chưa tồn tại**, dùng `If-None-Match: *`. Để **chỉ thay thế khi đã tồn tại**, `If-Match: *` kiểm tra sự hiện diện của representation hiện tại, nhưng **không bảo vệ khỏi lost update do phiên bản thay đổi**; muốn biết đúng phiên bản, phải dùng ETag cụ thể.

## 8. Server biến đổi representation và quy tắc ETag đặc biệt của PUT

Một hệ thống có thể chấp nhận JSON rồi bổ sung thông tin server quản lý:

```json
// Client gửi
{"displayName":"Lan"}

// Server chuẩn hóa hoặc lưu dạng khác
{"id":"u42","displayName":"Lan","updatedAt":"2026-11-29T09:00:00Z"}
```

Hoặc server tự chuẩn hóa whitespace, chuyển đổi định dạng, sinh trường dẫn xuất. **Biểu diễn server lưu có thể khác body client gửi.**

Điều này liên quan trực tiếp đến `ETag`/`Last-Modified` trong **response thành công của PUT**:

> RFC 9110 quy định origin server **không được gửi trường validator** như `ETag` hoặc `Last-Modified` trong successful PUT response, **trừ khi** representation được lưu không bị biến đổi từ request content và validator đó phản ánh representation mới.

Quy tắc này ngăn client nghĩ body vừa gửi có thể dùng như bản đã xác thực của tài nguyên, trong khi server thực sự đã thay đổi dữ liệu khi lưu. Nếu server biến đổi representation, client có thể GET lại để lấy representation thực và validator mới.

Sơ đồ quyết định:

```mermaid
flowchart TD
    A[Server chấp nhận PUT] --> B{Representation có được lưu nguyên dạng?}
    B -->|Có| C[Validator hợp lệ có thể được gửi nếu phản ánh representation mới]
    B -->|Không| D[Không gửi validator trong successful PUT response]
    C --> E[Client dùng kết quả theo hợp đồng]
    D --> F[Client GET để đọc trạng thái và validator mới]
```

**Không nhầm validator với transaction ID.** `ETag` nhận diện representation để sử dụng trong HTTP conditional requests và cache; ID nghiệp vụ hoặc phiên bản database có thể được biểu diễn thành ETag nhưng phải tuân theo ngữ nghĩa HTTP.

### Ràng buộc representation của tài nguyên đích

Server có thể giới hạn tài nguyên `/images/logo` chỉ lưu `image/png`. Nếu client gửi `image/jpeg`, server có thể chuyển sang định dạng hợp lệ theo chính sách, đổi cấu hình tài nguyên nếu được phép, hoặc từ chối với `415 Unsupported Media Type`/`409 Conflict` tùy tình huống và hợp đồng. Tránh trả thành công nếu việc “thay thế” thực tế không thể được thực hiện theo ràng buộc đã công bố.

## 9. PUT idempotent, nhưng retry vẫn cần hiểu kết quả không chắc chắn

Giả sử client gửi PUT, server đã commit, nhưng response bị mất vì sự cố mạng:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant D as Storage
    C->>S: PUT /settings/u42 + trạng thái mới
    S->>D: Ghi trạng thái mới
    D-->>S: Commit thành công
    Note over S,C: Đường truyền lỗi trước khi client nhận status
    C--xS: Không có HTTP response ở phía client
    Note over C: Không biết PUT đã thành công hay chưa
```

Vì PUT là idempotent, nếu request **không có điều kiện phiên bản hay tác động phi chuẩn phức tạp**, gửi lại cùng representation thường là cách hợp lý để đạt trạng thái mong muốn khi kết quả chưa rõ. Tuy nhiên **không đồng nhất "idempotent" với "an toàn retry vô hạn"**:

- Nếu GET/PUT giữa hai lần đã có cập nhật của client khác, PUT lại không có điều kiện có thể **ghi đè thay đổi mới**. Dùng `If-Match` để kiểm soát cạnh tranh.
- Nếu lần đầu PUT có `If-Match: "v7"` đã thành công, lần retry giữ điều kiện đó có thể nhận `412` vì trạng thái hiện tại đã là `"v8"`. **`412` lúc này không chứng minh lần đầu thất bại**; client cần GET và đối chiếu trạng thái.
- Server có thể tạo log/audit hoặc kích hoạt workflow đi kèm khi mỗi PUT tới, dù trạng thái đích cuối cùng giống nhau. Những tác dụng phụ này không tự động được HTTP loại bỏ.
- Nếu lỗi do quyền, media type, validation hoặc xung đột rõ ràng, retry y nguyên không giải quyết nguyên nhân.
- Nếu timeout, lỗi TLS hoặc gateway `502`/`504`, client có thể chưa biết liệu server đã áp dụng thay đổi; cần đối soát trước khi tiếp tục thao tác nhạy cảm.

Một retry policy tốt đặt timeout, backoff, giới hạn số lần gửi, tôn trọng `429`/`503` và `Retry-After` khi có, đồng thời theo dõi request ID hoặc trạng thái tài nguyên. Với thao tác có tác động phi chuẩn ngoài thay thế tài nguyên, API nên công bố cơ chế chống trùng hoặc xác nhận riêng phù hợp.

## 10. PUT và caching: làm mất hiệu lực representation cũ

**Response của PUT không cacheable theo HTTP Semantics.** Nhưng một PUT thành công có thể khiến **response GET/HEAD của cùng tài nguyên đang được cache không còn hợp lệ**.

Ví dụ:

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Cache
    participant S as Origin
    C->>K: GET /profiles/u42
    K->>S: GET /profiles/u42
    S-->>K: 200 + ETag "v7" + body cũ
    K-->>C: 200 + body cũ
    C->>K: PUT /profiles/u42 + body mới
    K->>S: PUT /profiles/u42 + body mới
    S-->>K: 204 No Content
    Note over K: Invalidate GET/HEAD cache của URI đích
    K-->>C: 204 No Content
    C->>K: GET /profiles/u42
    K->>S: GET /profiles/u42 vì bản cũ đã bị invalidated
    S-->>K: 200 + ETag "v8" + body mới
    K-->>C: 200 + body mới
```

Theo RFC 9111, cache **phải vô hiệu hóa những response lưu cho URI đích** khi nhận non-error response đối với một request phương thức unsafe như PUT, theo quy tắc invalidation. Cache có thể phải vô hiệu hóa một số URI được chỉ ra bởi `Location` hoặc `Content-Location` khi đủ điều kiện và cùng origin. Việc cache có thể nhìn thấy PUT hay không, các tầng CDN khác nhau hoặc cấu hình cache bên ngoài cũng ảnh hưởng đến hiệu quả của cơ chế này.

Đừng kỳ vọng `Cache-Control: max-age=60` trên **response PUT** sẽ làm response đó trở thành một representation GET cacheable. POST có một số ngoại lệ cache riêng, còn response PUT **không phải cơ sở để tái sử dụng như GET**. Sau PUT, nếu client muốn đọc bản mới, dùng GET hoặc lấy representation từ response theo hợp đồng; nếu cần cache, dựa vào response GET/HEAD với `ETag`, `Cache-Control` và `Vary` thích hợp.

Mặt khác, ứng dụng vẫn có thể gặp **stale data** nếu request PUT không đi qua cache đang giữ dữ liệu, nếu có nhiều tầng cache không phối hợp hoặc cache khóa URI sai. Khi chẩn đoán, kiểm tra đường đi request, header cache và cơ chế purge/invalidation của hệ thống triển khai.

## 11. Content negotiation: body gửi lên khác representation nhận về

PUT thường mang request body, nên cần phân biệt hai chiều truyền dữ liệu:

| Trường | Chiều áp dụng | Ví dụ | Ý nghĩa |
|---|---|---|---|
| `Content-Type` trong request | Client → server | `application/json` | Kiểu media của representation muốn đặt tại URI đích |
| `Content-Encoding` trong request | Client → server | `gzip` | Cách content của request được mã hóa/nén |
| `Accept` trong request | Client → server, yêu cầu cho response | `application/json` | Kiểu representation client muốn server trả về |
| `Accept-Language` | Client → server, yêu cầu cho response | `vi, en;q=0.8` | Ngôn ngữ ưu tiên của response |
| `Content-Type` trong response | Server → client | `application/json` | Kiểu nội dung thực sự được trả nếu có body |
| `ETag` trong response | Server → client | `"profile-v8"` | Validator khi đủ điều kiện sử dụng |
| `Vary` trong response | Server → client | `Accept-Language` | Request header ảnh hưởng đến chọn representation |

**`415 Unsupported Media Type`** thường liên quan đến request representation mà server không hỗ trợ. **`406 Not Acceptable`** thường liên quan đến khả năng tạo response representation đáp ứng `Accept`. **`409 Conflict`** liên quan đến trạng thái/ràng buộc tài nguyên hơn là chỉ riêng cú pháp media type.

Ví dụ client có thể gửi JSON để thay thế trạng thái cấu hình, nhưng server trả HTML mô tả kết quả nếu API hỗ trợ và client yêu cầu bằng `Accept: text/html`. Điều đó không biến PUT thành POST; method nói về ý định thay thế trạng thái tài nguyên đích, còn negotiation nói về hình thức biểu diễn.

Đối với upload file, client phải chọn `Content-Type` thực tế, ví dụ `image/png` hoặc `application/pdf`, và không tin MIME type từ tên đuôi file. Nếu nén request, server phải thật sự hỗ trợ `Content-Encoding` tương ứng. Trong JSON, độ dài byte sau UTF-8 có thể khác số ký tự; khi nén, độ dài byte của dữ liệu truyền còn thay đổi.

## 12. Redirect của PUT: chú ý việc gửi lại method và body

Server có thể trả redirect nếu tài nguyên phải được truy cập tại URI khác:

```http
PUT /users/42/preferences HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"theme":"dark"}
```

```http
HTTP/1.1 308 Permanent Redirect
Location: /profiles/u42/preferences

```

Nếu client theo `308`, request tiếp theo vẫn phải là **PUT** và cần chuyển nội dung request đến URI mới. `307 Temporary Redirect` cũng giữ method khi chuyển hướng. Với upload lớn hoặc body streaming không thể phát lại, client có thể không tự follow được; nên thiết kế URI ổn định và xử lý redirect có chủ đích.

`301`/`302` có một số hành vi tương thích lịch sử khiến client đổi POST thành GET; với PUT không nên suy diễn “redirect sẽ chuyển thành GET”. `303 See Other` định hướng client thực hiện thao tác truy xuất URI khác, thường dùng GET để đọc kết quả sau thao tác.

Đặc biệt:

- Không tự động theo redirect sang host lạ rồi phát lại body có dữ liệu nhạy cảm.
- Kiểm tra URI đích, method sau redirect, chính sách `Authorization` và cookie trước khi gửi tiếp.
- Redirect không có nghĩa thao tác trước đó đã commit thành công, trừ khi hợp đồng và status cụ thể xác nhận điều đó.
- Nếu server không cho phép PUT ở URI đích, có thể trả `405` với `Allow` thay vì âm thầm tạo một tài nguyên khác.

## 13. HTTP/1.1, HTTP/2, HTTP/3 và lỗi truyền tải của PUT

Ngữ nghĩa PUT không đổi giữa các phiên bản giao thức, nhưng hình thức truyền request khác nhau:

| Phiên bản | Cách truyền | Điểm cần chú ý khi gửi PUT |
|---|---|---|
| HTTP/1.1 | Request line, headers và body; framing qua `Content-Length` hoặc `Transfer-Encoding: chunked` theo quy tắc | Body có thể gửi qua nhiều lần ghi socket; phải xác định đúng ranh giới thông điệp |
| HTTP/2 | Pseudo-headers và frame trên nhiều stream cùng kết nối TCP | `:method = PUT` và `:path` mang cùng ý nghĩa với HTTP/1.1 |
| HTTP/3 | Stream HTTP chạy trên QUIC | Khác tầng truyền tải, không làm PUT trở thành method mới |

Ví dụ metadata của PUT trong HTTP/2 hoặc HTTP/3:

```text
:method = PUT
:scheme = https
:authority = api.example.com
:path = /profiles/u42
content-type = application/json
```

Body của PUT có thể rất lớn, ví dụ upload nguyên tệp. Server và client cần giới hạn kích thước, thời gian, tốc độ và bộ nhớ phù hợp. HTTP/1.1 có thể dùng `Expect: 100-continue` để client chờ server phản hồi sơ bộ trước khi gửi body lớn; `100 Continue` là **interim response**, không phải status cuối cùng của PUT. Server vẫn có thể từ chối khi xác thực, kiểm tra quyền hoặc validation thất bại.

Phân biệt ba tình huống:

1. **Đã nhận response HTTP**, ví dụ `412`, `413`, `500`: có status code thật; xử lý theo ý nghĩa của status.
2. **DNS/TCP/QUIC/TLS/timeout trước khi có response**: client không nhận status HTTP; không được gán tùy tiện là `500`.
3. **Mất kết nối sau khi server nhận request và có thể commit**: trạng thái cập nhật **chưa rõ đối với client**; cần GET, validator hoặc cơ chế đối soát để xác minh trước khi quyết định retry.

HTTP không đồng nhất một lần ghi TCP với một request hoàn chỉnh. Để tự triển khai framing, đặc biệt khi có `Content-Length`, `Transfer-Encoding`, frame HTTP/2/3, compression và chunked upload, rất dễ mắc lỗi; nên để thư viện HTTP xử lý.

## 14. Xác thực, phân quyền và bảo vệ dữ liệu khi dùng PUT

PUT có thể thay đổi thông tin nhạy cảm hoặc cấu hình tài nguyên, do đó server cần:

- **HTTPS** để bảo vệ body và headers trên đường truyền; PUT không tự mã hóa dữ liệu.
- **Authentication** để xác định caller, **authorization** để kiểm tra quyền thay thế trạng thái tại đúng URI, đúng tenant và đúng trường.
- **Validation** về schema, loại dữ liệu, trường bắt buộc, kích thước body, media type và ràng buộc nghiệp vụ.
- **Kiểm tra điều kiện phiên bản** bằng `If-Match` hoặc cách tương đương để tránh lost update khi cần.
- **Chính sách CORS và CSRF** phù hợp với web app dùng cookie. PUT cross-origin qua trình duyệt thường yêu cầu preflight; CORS không thay thế xác thực và CSRF.
- **Giới hạn và ghi log an toàn**, tránh ghi mật khẩu, token hoặc toàn bộ JSON chứa dữ liệu cá nhân; dùng request ID để theo dõi lỗi.
- **Kiểm soát mass assignment**: chỉ cho phép cập nhật trường được phép, không gán toàn bộ input vào model chứa các trường như `role`, `ownerId` hoặc `isAdmin` nếu không có kiểm tra.

Ngay cả khi method idempotent, server phải xác thực **mỗi** request. Không dùng PUT để bỏ qua xác thực với lý do “gọi lại không làm thay đổi gì”.

## 15. Thực hành PUT bằng curl

Các domain `example.com` dưới đây chỉ để minh họa cú pháp, không được giả định là API có thật.

### 15.1. Thay thế JSON bằng PUT

```bash
curl -i -X PUT 'https://api.example.com/profiles/u42' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'If-Match: "profile-v7"' \
  --data-binary '{"displayName":"Lan","timezone":"Asia/Ho_Chi_Minh"}'
```

Ở đây:

- `-X PUT` yêu cầu cURL dùng method PUT.
- `--data-binary` gửi nguyên nội dung body, hữu ích khi cần giữ byte; `Content-Type` khai báo kiểu JSON.
- `If-Match` chỉ hoạt động như mong đợi nếu validator `"profile-v7"` thực sự được server cấp cho representation hiện tại. Header trong ví dụ không được mặc định dùng trong ứng dụng khi chưa đọc ETag.
- `-i` in status và response headers, giúp phân biệt `200`, `204` và `412`.

Trước khi sửa hồ sơ thật, có thể dùng GET để lấy body và ETag hiện tại. Sau PUT, nếu response `204`, muốn có biểu diễn mới thì gửi GET. Không khẳng định thành công chỉ vì cURL có exit code 0: cURL có thể nhận một HTTP `4xx`/`5xx` nhưng kết nối vẫn hoạt động; phải kiểm tra status.

### 15.2. Chỉ tạo nếu chưa tồn tại

```bash
curl -i -X PUT 'https://api.example.com/documents/team-guide' \
  -H 'Content-Type: application/json' \
  -H 'If-None-Match: *' \
  --data-binary '{"title":"Team guide","summary":"HTTP notes"}'
```

Nếu tài nguyên chưa tồn tại và API hỗ trợ tạo bằng PUT, kết quả có thể là `201`. Nếu đã tồn tại, `412` là dấu hiệu điều kiện create-only không đạt. Không bỏ `If-None-Match: *` rồi gửi lại vô điều kiện nếu việc ghi đè không được phép.

### 15.3. Upload một biểu diễn tệp đầy đủ

```bash
# -T (hay --upload-file) gửi file với HTTP PUT theo cách dùng thông thường
curl -i -T './guide.pdf' \
  -H 'Content-Type: application/pdf' \
  'https://storage.example.com/documents/guide.pdf'
```

`-T` đọc file từ máy client. Đây là upload **toàn bộ representation** vào URI đích, không phải tự động upload theo phần. Nếu cần chunk/resumable upload, dùng protocol do dịch vụ storage quy định; không tự gắn `Content-Range` vào PUT thông thường.

Trong Windows PowerShell 5.1, dùng `curl.exe` để gọi đúng cURL thay vì alias `curl`. Ký tự `\` dùng nối dòng ở ví dụ phù hợp shell Unix; với PowerShell, có thể viết cả lệnh trên một dòng hoặc dùng cú pháp nối dòng tương ứng.

### 15.4. Quan sát redirect và lỗi

```bash
curl -v -i --max-time 10 -X PUT \
  'https://api.example.com/profiles/u42' \
  -H 'Content-Type: application/json' \
  --data-binary '{"displayName":"Lan","timezone":"Asia/Ho_Chi_Minh"}'
```

Khi phân tích redirect, xem `Location` và method được gửi ở **mỗi lượt**. Không tự thêm `-L` trước khi biết host đích có đáng tin cậy và body có thể phát lại hay không.

## 16. PUT với Java HttpClient (Java 11+)

Java cung cấp API gửi PUT và response handling:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class PutExample {
    public static void main(String[] args) throws Exception {
        String json = "{\"displayName\":\"Lan\","
                + "\"timezone\":\"Asia/Ho_Chi_Minh\"}";

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/profiles/u42"))
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json")
                .header("Accept", "application/json")
                .header("If-Match", "\"profile-v7\"")
                .PUT(HttpRequest.BodyPublishers.ofString(
                        json, StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        int status = response.statusCode();
        System.out.println("Status: " + status);

        if (status == 201) {
            System.out.println("Đã tạo mới: " +
                    response.headers().firstValue("Location").orElse("(same URI)"));
        } else if (status == 200) {
            System.out.println("Đã thay thế: " + response.body());
        } else if (status == 204) {
            System.out.println("Đã thay thế, không có response body.");
        } else if (status == 412) {
            System.out.println("Phiên bản không còn khớp; GET để xử lý xung đột.");
        } else if (status == 428) {
            System.out.println("Server yêu cầu điều kiện cập nhật.");
        } else {
            System.out.println("Cần xử lý status: " + status);
        }

        response.headers().firstValue("ETag")
                .ifPresent(value -> System.out.println("ETag: " + value));
    }
}
```

**Giải thích:**

- `PUT(BodyPublishers.ofString(...))` đặt method PUT và truyền request body UTF-8. `HttpClient` tự lo framing cần thiết.
- `header("If-Match", "\"profile-v7\"")` là ví dụ kiểm soát phiên bản; trong ứng dụng thật phải lấy giá trị ETag từ response GET của chính tài nguyên.
- `Redirect.NEVER` cho phép quan sát response `3xx` và `Location`. Nếu bật theo redirect, cần kiểm tra quy tắc gửi lại method/body.
- `statusCode()` chỉ hợp lệ khi `client.send(...)` trả về response; khi có `IOException` hoặc `InterruptedException` vì lỗi kết nối/ngắt luồng, chưa chắc client đã nhận status HTTP.
- Với response `204`, body rỗng; với `200`, kiểm tra `Content-Type` trước khi deserialize.
- Nếu PUT thành công mà server biến đổi representation, đừng kỳ vọng `ETag` trong PUT response: theo RFC 9110 server không được gửi validator trừ khi representation được lưu nguyên dạng.

Ví dụ dùng endpoint minh họa nên không thể chạy thành công nếu không có server thực sự hỗ trợ URI đó. Khi triển khai, tách việc build request, parse JSON, xử lý lỗi nghiệp vụ và retry thành các thành phần rõ ràng.

## 17. Chẩn đoán một PUT trả kết quả bất ngờ

Một quy trình kiểm tra từ request đến trạng thái cuối:

1. **URI và method:** đúng `PUT`, scheme, host, path, query chưa? Có vô tình gọi POST vào bộ sưu tập hoặc gửi PUT đến resource không hỗ trợ?
2. **Body và media type:** JSON đầy đủ theo hợp đồng chưa? Có gửi body rỗng, thiếu trường, sai `Content-Type`, `Content-Encoding` hoặc cỡ nội dung quá lớn?
3. **Framing/transport:** request đã truyền xong qua TLS/TCP/QUIC chưa? Có timeout hay lỗi trước khi nhận response không? Không tự gán lỗi socket là `500`.
4. **Status:** `201` là tạo mới, `200`/`204` là thay thế thành công, `409` là conflict, `412` do precondition, `428` yêu cầu precondition; `415` và `422` liên quan kiểu nội dung/xử lý dữ liệu.
5. **Điều kiện phiên bản:** `If-Match` có khớp ETag mạnh hiện tại? Có client khác đã ghi trong khi mình sửa? `If-None-Match: *` có khiến thao tác create-only bị từ chối?
6. **Representation và validator:** server có transform input không? Nếu có, không dùng validator từ successful PUT response trái quy tắc; GET lại để đọc trạng thái mới.
7. **Cache và redirect:** GET sau PUT có còn nhận cache cũ? PUT đã đi qua cache nào? Client có tự theo `307`/`308` và replay body đến URI khác?
8. **Quyền và tác động nghiệp vụ:** authentication/authorization đã đúng? Có ghi đè trường cấm, dùng sai resource ID hoặc gặp cạnh tranh trong database?
9. **Retry:** response bị mất sau khi commit? Nếu retry `If-Match` cũ trả `412`, cần đối chiếu trạng thái thay vì kết luận PUT ban đầu lỗi.

Các lỗi thiết kế phổ biến:

| Triệu chứng | Sai lầm có thể xảy ra | Hướng xử lý |
|---|---|---|
| `PUT 204` nhưng client báo lỗi parse JSON | Giả định mọi thành công đều có response body | Không parse body với `204` |
| Gửi JSON chỉ có `displayName` làm mất các trường khác | Nhầm PUT với patch từng trường | Gửi representation đầy đủ hoặc dùng PATCH theo hợp đồng |
| User A ghi đè thay đổi của User B | Cập nhật vô điều kiện bằng PUT | Dùng `If-Match` và quản lý `412` |
| Cố upload một phần bằng `Content-Range` trong PUT | Nhầm GET Range với cơ chế ghi từng phần | Dùng giao thức upload riêng/PATCH khi hỗ trợ |
| PUT đã commit nhưng retry nhận `412` | Validator từ trước lần ghi đầu tiên giờ đã cũ | GET đối chiếu trạng thái và xác minh kết quả lần đầu |
| GET sau PUT vẫn trả dữ liệu cũ | Cache không invalidated hoặc client đọc từ tầng lưu trữ trễ | Kiểm tra cache, đồng bộ và đường đi request |
| `ETag` sau PUT không có | Server biến đổi dữ liệu hoặc không phát validator | GET lại lấy biểu diễn/validator hiện tại |
| `415` khi PUT ảnh | Media type hoặc encoding không được hỗ trợ | Gửi đúng `Content-Type` và representation |
| `308` làm client gửi PUT sang host khác | Redirect tự động phát lại body | Kiểm tra URL đích, quyền và chính sách follow |
| PUT thành công nhưng dữ liệu role bị sửa ngoài ý muốn | Bind tất cả trường JSON không kiểm soát | Whitelist trường và kiểm tra quyền ở server |

### Tình huống đặc biệt: response lỗi nhưng tài nguyên đã thay đổi

Server có thể commit cập nhật rồi lỗi khi tạo response hoặc khi proxy trả kết quả về client, khiến client thấy `500` hoặc chỉ timeout. Với một PUT vô điều kiện, cùng representation có thể được gửi lại theo chính sách retry có giới hạn, nhưng cần quan tâm thay đổi cạnh tranh. Với PUT có `If-Match`, đừng bỏ precondition chỉ để retry: hãy GET lại để xác nhận trạng thái và quyết định tiếp.

## 18. Câu hỏi thực hành tự kiểm tra

**Tình huống 1.** Client biết trước URI `/documents/guide-v2` và muốn tạo tài nguyên đúng tại URI này nếu chưa có. Method và điều kiện nào phù hợp?

*Đáp án:* Có thể dùng `PUT /documents/guide-v2` cùng `If-None-Match: *` nếu server hỗ trợ tạo mới bằng PUT. Nếu thành công tạo mới, server trả `201 Created`. Nếu đã tồn tại, thường nhận `412`.

**Tình huống 2.** Gửi cùng PUT đến cùng URI hai lần; lần đầu `201`, lần sau `204`. Điều này có làm PUT mất tính idempotent?

*Đáp án:* Không. Idempotent nói đến tác động được yêu cầu lên trạng thái tài nguyên, không đòi hỏi status giống nhau. Lần đầu tạo mới, lần sau có thể thay thế bằng cùng representation.

**Tình huống 3.** Dùng PUT với body chỉ gồm `{"displayName":"Lan"}` để đổi tên hồ sơ có 5 trường. Có chắc 4 trường còn lại vẫn giữ nguyên?

*Đáp án:* Không. PUT diễn đạt thay thế trạng thái biểu diễn. Cần kiểm tra hợp đồng về representation đầy đủ và trường vắng mặt, hoặc dùng PATCH thích hợp cho cập nhật từng phần.

**Tình huống 4.** Hai client cùng GET nhận `ETag: "v7"`. Client A PUT thành công rồi client B gửi `If-Match: "v7"` và nhận `412`. Nên xử lý ra sao?

*Đáp án:* Client B cần GET lại trạng thái mới, giải quyết xung đột và thử cập nhật với validator mới nếu cần; không bỏ `If-Match` để ghi đè mù.

**Tình huống 5.** PUT thành công nhưng server tự chuẩn hóa JSON, thêm `updatedAt`. Có thể phát `ETag` trong successful PUT response chỉ để thuận tiện cho client không?

*Đáp án:* Không. Theo RFC 9110, validator trong successful PUT response chỉ được phát nếu representation được lưu không biến đổi so với request content và validator phản ánh bản mới. Client có thể GET lại.

**Tình huống 6.** Người dùng gửi `PUT /files/video.mp4` với `Content-Range: bytes=0-1023/4096` để ghi byte đầu. Server nên làm gì theo chuẩn?

*Đáp án:* Origin server phải từ chối PUT chứa `Content-Range` bằng `400 Bad Request`. Cần dùng cơ chế cập nhật từng phần mà server thực sự hỗ trợ.

**Tình huống 7.** Client gửi PUT rồi nhận timeout. Có chắc update không xảy ra? Và có được bỏ điều kiện phiên bản khi retry không?

*Đáp án:* Không chắc update chưa xảy ra; response có thể đã mất sau commit. Nếu trước đó dùng `If-Match`, cần giữ quy tắc kiểm soát cạnh tranh, GET lại để đối chiếu và quyết định, không bỏ điều kiện vô tội vạ.

**Tình huống 8.** Cache đã lưu GET của `/profiles/u42`, rồi quan sát PUT thành công tới cùng URI. Cache nên làm gì?

*Đáp án:* Theo quy tắc RFC 9111 cho request unsafe có non-error response, cache phải vô hiệu hóa response đã lưu cho URI đích theo phạm vi áp dụng. Không dùng response PUT như bản GET cacheable.

## 19. Ghi nhớ để áp dụng

**PUT = tạo hoặc thay thế trạng thái tài nguyên được chỉ ra bởi URI đích theo representation của request.** Khác với POST, PUT hướng vào **đúng tài nguyên đích**. Khác với PATCH, PUT mang ngữ nghĩa **thay thế**, không mặc định “chỉ sửa các trường có mặt”. PUT là idempotent nhưng không safe; idempotency không thay thế kiểm soát phiên bản, xác thực hay xử lý kết quả mơ hồ khi mạng lỗi.

Hãy đọc đầy đủ request-response: URI xác định resource, method diễn đạt tác động, `Content-Type` mô tả body gửi lên, `If-Match`/`If-None-Match` bảo vệ thao tác, status cho biết tạo mới hay cập nhật, response header và body mô tả kết quả. Kiểm tra `ETag`, cache invalidation, redirect, content negotiation và lỗi truyền tải trước khi khẳng định client-server đã đồng bộ trạng thái đúng.

### Tài liệu chuẩn và tham khảo

- [RFC 9110 — HTTP Semantics, mục 9.3.4 PUT](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.4): định nghĩa PUT, tạo/thay thế, validator trong successful PUT response và `Content-Range`.
- [RFC 9110 — mục 9.2 Method Properties](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2): safe và idempotent.
- [RFC 9110 — mục 13 Conditional Requests](https://www.rfc-editor.org/rfc/rfc9110.html#section-13): `If-Match`, `If-None-Match` và validator.
- [RFC 9110 — mục 15 Status Codes](https://www.rfc-editor.org/rfc/rfc9110.html#section-15): `200`, `201`, `204`, `409`, `412`, `428` và các mã khác.
- [RFC 9111 — HTTP Caching, mục 4.4 Invalidation](https://www.rfc-editor.org/rfc/rfc9111.html#section-4.4): vô hiệu hóa cache sau method unsafe.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789.html) và [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396.html): khi cần cập nhật từng phần.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): cách truyền cùng ngữ nghĩa HTTP trên các phiên bản giao thức.
