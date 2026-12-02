# 406, 412, 416 và 428: điều kiện hoặc khả năng đáp ứng không phù hợp

Không phải request HTTP bị từ chối đều có lỗi cú pháp hoặc sai dữ liệu nghiệp vụ. Đôi khi request **hoàn toàn hợp lệ**, nhưng server **không thể cung cấp biểu diễn mà client muốn**, **tiền điều kiện client đặt ra không thỏa mãn**, **phạm vi byte không đáp ứng được**, hoặc **server yêu cầu client bổ sung tiền điều kiện** trước khi thực hiện thao tác.

Bốn mã trạng thái phản ánh các tình huống này là:

- **`406 Not Acceptable`:** Không có biểu diễn hiện tại phù hợp với các tiêu chí *proactive content negotiation* trong request, và server không muốn cung cấp một biểu diễn mặc định.
- **`412 Precondition Failed`:** Ít nhất một **tiền điều kiện HTTP** được client gửi trong request đã được đánh giá là **sai**.
- **`416 Range Not Satisfiable`:** Server không thể đáp ứng tập byte ranges được yêu cầu, hoặc từ chối tập ranges bất hợp lý.
- **`428 Precondition Required`:** Origin server yêu cầu request phải **có điều kiện**, thường nhằm tránh ghi đè dữ liệu trong một cập nhật đồng thời.

Chủ đề thuộc chương **Mã trạng thái** của mô-đun HTTP request–response. Để đọc đúng bốn mã, hãy xét toàn bộ hành trình gồm **URL, method, request headers, response headers, body, phiên bản HTTP, cache và kết nối**; cùng một status code chỉ có ý nghĩa đầy đủ khi biết request đã gửi những header nào.

> **Ghi nhớ:** `406` là vấn đề **biểu diễn muốn nhận**; `412` là **đã gửi điều kiện nhưng điều kiện sai**; `416` là **phạm vi dữ liệu không thể cấp**; `428` là **thiếu điều kiện mà server bắt buộc yêu cầu**.

## 1. Bảng đối chiếu nhanh

| HTTP status | Vấn đề chính | Header request đáng kiểm tra | Việc client nên cân nhắc |
|---|---|---|---|
| **`406 Not Acceptable`** | Server không có biểu diễn đáp ứng tiêu chí lựa chọn và không muốn trả mặc định | `Accept`, `Accept-Language`, `Accept-Encoding` | Nới hoặc sửa tiêu chí biểu diễn muốn nhận |
| **`412 Precondition Failed`** | Một điều kiện HTTP đã gửi **không thỏa** | `If-Match`, `If-None-Match`, `If-Unmodified-Since`, `If-Modified-Since` | Lấy lại metadata/tài nguyên mới nhất và quyết định cách xử lý xung đột |
| **`416 Range Not Satisfiable`** | Range không thỏa mãn hoặc tập range bị từ chối | `Range`, đôi khi `If-Range` | Đọc `Content-Range`, kiểm tra kích thước và điều chỉnh yêu cầu byte |
| **`428 Precondition Required`** | Request **chưa có tiền điều kiện** mà server yêu cầu | Thiếu `If-Match` hoặc điều kiện tương ứng theo API | Lấy validator, sau đó gửi lại request có điều kiện |

Những mã này đều thuộc nhóm **`4xx Client Error`**. Tuy nhiên, không được hiểu là lỗi chắc chắn nằm ở code của client: ví dụ `406` có thể xuất hiện vì server chưa hỗ trợ một định dạng cần thiết; `428` có thể do chính sách an toàn khi nhiều người cùng sửa tài nguyên.

### Một endpoint, nhiều loại vấn đề

Giả sử API hỗ trợ tài nguyên `/api/documents/42`. Các request khác nhau có thể tạo ra:

```text
GET /api/documents/42
Accept: application/xml
  -> 406, nếu server chỉ có JSON và không muốn trả mặc định

PUT /api/documents/42
If-Match: "doc-v3"
  -> 412, nếu tài nguyên hiện tại có ETag "doc-v4"

GET /api/documents/42/file
Range: bytes=1000000-
  -> 416, nếu tệp có đúng 800000 byte và không có range nào thỏa mãn

PUT /api/documents/42
(không có If-Match hoặc điều kiện được API yêu cầu)
  -> 428, nếu server bắt buộc cập nhật có điều kiện
```

Các mũi tên là **tình huống minh họa**, không có nghĩa server phải kiểm tra điều kiện theo thứ tự như trên. Một request còn có thể thất bại do xác thực, phân quyền, URI không tồn tại hoặc media type không được hỗ trợ trước khi những kiểm tra này được áp dụng.

## 2. `406 Not Acceptable`: không có biểu diễn phù hợp để trả

**Content negotiation** là quá trình chọn biểu diễn phù hợp cho response. Một tài nguyên có thể có phiên bản JSON, HTML, XML, nhiều ngôn ngữ hoặc nhiều content codings. Client mô tả điều nó **muốn nhận** qua các request headers như `Accept`, `Accept-Language` và `Accept-Encoding`.

`406 Not Acceptable` chỉ ra rằng origin server không có **biểu diễn hiện tại** phù hợp với tiêu chí lựa chọn chủ động (*proactive negotiation*) đã nhận, **và không sẵn sàng gửi một biểu diễn mặc định** thay thế. Server có thể chọn trả một biểu diễn mặc định thay vì `406` nếu chính sách cho phép; chỉ gửi một giá trị `Accept` hẹp không tự động buộc mọi server phải trả `406`.

### Ví dụ: Client chỉ muốn XML, server chỉ hỗ trợ JSON

Client:

```http
GET /api/products/42 HTTP/1.1
Host: api.example.test
Accept: application/xml

```

Server chỉ có cách biểu diễn tài nguyên này dưới dạng `application/json` và không muốn trả JSON như một phương án mặc định:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/representation-unavailable",
  "title": "Requested representation is not available",
  "status": 406,
  "detail": "Tài nguyên này hiện chỉ cung cấp application/json.",
  "availableMediaTypes": ["application/json"]
}
```

Body JSON ở ví dụ này mô tả **lỗi**, không phải biểu diễn `application/xml` của sản phẩm. `availableMediaTypes` là **field mở rộng do API minh họa định nghĩa**, không phải trường bắt buộc trong HTTP. Một response `406` có thể có body giải thích hoặc liệt kê các biểu diễn có sẵn. Việc chọn định dạng của chính response lỗi cũng thuộc hợp đồng API và chính sách content negotiation.

Nếu client có thể nhận JSON, nó gửi request mới:

```http
GET /api/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Và server có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept
Cache-Control: public, max-age=60

{"id":42,"name":"HTTP Guide"}
```

Header `Vary: Accept` cho biết lựa chọn biểu diễn phụ thuộc `Accept`; cache cần xét giá trị request header này khi tìm bản response có thể dùng lại.

### Cú pháp `Accept` và hệ số ưu tiên `q`

Client có thể khai báo nhiều loại biểu diễn chấp nhận được:

```http
Accept: application/json, text/html;q=0.8, */*;q=0.1
```

Trong ví dụ:

- `application/json` có độ ưu tiên mặc định `q=1`.
- `text/html;q=0.8` có mức ưu tiên thấp hơn.
- `*/*;q=0.1` cho phép các media types khác với mức ưu tiên thấp.
- `q=0` biểu thị lựa chọn tương ứng **không được chấp nhận** theo quy tắc phù hợp của header.

Server xét các tiêu chí, tính cụ thể và mức ưu tiên theo quy tắc của `Accept` khi quyết định chọn representation. Không được tự suy ra rằng “header xuất hiện trước thì luôn thắng”; cách so sánh còn phụ thuộc độ cụ thể, thông số của media range và `q`.

### `Accept-Language` và `Accept-Encoding`

Ví dụ:

```http
GET /help HTTP/1.1
Host: docs.example.test
Accept-Language: vi, en;q=0.6
Accept-Encoding: gzip, identity;q=0.5

```

Client ưu tiên tiếng Việt hơn tiếng Anh và chấp nhận các content codings được nêu. Nếu server chỉ cung cấp ngôn ngữ khác, **không phải mọi hệ thống bắt buộc trả `406`**: một số server chọn ngôn ngữ mặc định để bảo đảm nội dung vẫn truy cập được. Chính sách này cần được mô tả rõ trong API và thể hiện đúng `Content-Language`/`Vary` khi áp dụng.

`Accept-Encoding` nói client chấp nhận **encoding của response**; khác với `Content-Encoding` trên **request**, là encoding client đã dùng để gửi body. Việc không thể chấp nhận request content coding thường liên quan tới `415 Unsupported Media Type` chứ không phải `406`.

### `406` khác `415 Unsupported Media Type`

| Thành phần | Client đang mô tả điều gì? | Lỗi chuyên biệt |
|---|---|---|
| `Accept: application/xml` | Muốn **nhận response** XML | **`406`** có thể phù hợp nếu server không đáp ứng và không trả mặc định |
| `Content-Type: application/xml` | Body client **đang gửi** là XML | **`415`** nếu endpoint không hỗ trợ XML request |
| `Accept-Encoding: gzip` | Client chấp nhận response được mã hóa gzip | Thuộc đàm phán nội dung cho response; không tự tạo `415` |
| `Content-Encoding: br` | Body request được mã hóa Brotli | **`415`** có thể phù hợp nếu server không giải mã được request coding |

Đừng sửa `406` bằng cách tùy tiện đổi `Content-Type` của request nếu lỗi nằm ở tiêu chí **response**. Với `GET` không có body, `Content-Type` của request thậm chí thường không cần thiết.

## 3. `412 Precondition Failed`: điều kiện đã gửi nhưng đánh giá sai

HTTP cho phép client gửi **conditional request** để server chỉ thực hiện hành động khi một điều kiện về tài nguyên đúng. Mục đích là tránh xử lý dựa trên dữ liệu đã cũ, bảo vệ cập nhật đồng thời và tái sử dụng cache.

`412 Precondition Failed` cho biết **một hoặc nhiều điều kiện trong các request header fields được đánh giá là sai**. Điểm khác biệt cốt lõi so với `428` là **request đã có điều kiện, nhưng điều kiện không thỏa**.

### Một ví dụ đầy đủ: cập nhật dựa trên ETag

Bước 1, client đọc tài nguyên:

```http
GET /api/documents/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "doc-42-v5"
Cache-Control: private, no-store

{"id":42,"title":"Tài liệu HTTP","content":"Bản 5"}
```

Client giữ **ETag `"doc-42-v5"`** của biểu diễn vừa đọc. Trong lúc client chỉnh sửa, một người khác cập nhật tài liệu lên **v6**. Client đầu tiên gửi bản sửa dựa trên v5:

```http
PUT /api/documents/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-Match: "doc-42-v5"

{"id":42,"title":"Tài liệu HTTP","content":"Bản sửa của người A"}
```

Server nhận thấy biểu diễn hiện tại có ETag `"doc-42-v6"`, không khớp với `If-Match` được gửi. Nó có thể trả:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/stale-document",
  "title": "Document version no longer matches",
  "status": 412,
  "detail": "Tài liệu đã thay đổi kể từ lần bạn đọc trước.",
  "action": "Tải lại phiên bản mới nhất và kiểm tra trước khi lưu."
}
```

`action` là trường tùy chọn theo hợp đồng API minh họa, không phải field chuẩn bắt buộc. **Không nên cứ thấy `412` là tự gửi lại request với ETag mới**: nội dung bản sửa có thể ghi đè thay đổi của người khác. Client cần lấy phiên bản hiện tại, so sánh/merge hoặc yêu cầu người dùng giải quyết xung đột.

### `If-Match` dùng so sánh ETag mạnh

`If-Match` dùng **strong comparison**. Vì cần bảo đảm tính tương đương phù hợp cho cập nhật, một **weak ETag** như `W/"doc-42-v5"` không đáp ứng phép so sánh mạnh với một strong ETag, kể cả khi phần chuỗi nhìn giống nhau.

```http
If-Match: "doc-42-v5"
```

Giá trị `If-Match: *` nghĩa là điều kiện chỉ thỏa khi **đã có một biểu diễn hiện tại** của tài nguyên. Nó có thể giúp tránh thay thế một tài nguyên không tồn tại, nhưng **không bảo vệ đầy đủ khỏi lost update** khi nhiều người sửa một tài nguyên đã tồn tại. Để ngăn ghi đè phiên bản đã đọc, nên dùng **strong ETag cụ thể**.

### `If-Unmodified-Since`

Khi không có ETag phù hợp, client có thể dùng thời điểm sửa cuối:

```http
PUT /api/documents/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-Unmodified-Since: Sun, 29 Nov 2026 08:40:00 GMT

{"id":42,"title":"Bản mới"}
```

Nếu tài nguyên đã sửa **sau thời điểm** client nêu, tiền điều kiện có thể thất bại và server trả `412`. Validator dựa trên thời gian có giới hạn về độ phân giải/đồng hồ, vì vậy **strong ETag thường phù hợp hơn** để kiểm soát cạnh tranh chính xác. Khi request có `If-Match`, server phải **bỏ qua `If-Unmodified-Since`** theo quy tắc ưu tiên tiền điều kiện.

### `If-None-Match`: `304` cho `GET`, `412` cho ghi

`If-None-Match` dùng phép so sánh **yếu** (*weak comparison*) để hỏi biểu diễn hiện tại có **không khớp** các ETag đã biết hay không.

Ví dụ client muốn đọc lại khi nội dung đã thay đổi:

```http
GET /api/documents/42 HTTP/1.1
Host: api.example.test
If-None-Match: "doc-42-v5"

```

Nếu biểu diễn hiện tại vẫn khớp và các điều kiện khác phù hợp, server trả **`304 Not Modified`**, cho phép dùng lại bản cache.

Ngược lại, nếu client dùng:

```http
PUT /api/documents/42 HTTP/1.1
Host: api.example.test
If-None-Match: *
Content-Type: application/json

{"id":42,"title":"Chỉ tạo nếu chưa tồn tại"}
```

... thì khi tài nguyên **đã tồn tại**, điều kiện `If-None-Match: *` thất bại và thường dẫn đến **`412 Precondition Failed`**, không phải `304`. Đây là mẫu kiểm soát **create-if-absent** khi API cho phép `PUT` tạo tài nguyên tại URI chỉ định.

| Precondition | Mục đích thường gặp | Khi không thỏa |
|---|---|---|
| `If-Match: "v5"` | Chỉ cập nhật khi đúng phiên bản đã đọc | **`412`** |
| `If-Match: *` | Chỉ thao tác khi tồn tại biểu diễn hiện tại | **`412`** nếu không tồn tại |
| `If-Unmodified-Since: <HTTP-date>` | Chỉ thao tác nếu chưa sửa sau thời điểm đã biết | **`412`** |
| `If-None-Match: "v5"` trên `GET`/`HEAD` | Chỉ tải representation nếu khác bản đã lưu | **`304`** nếu khớp |
| `If-None-Match: *` trên `PUT` | Chỉ tạo khi chưa tồn tại | **`412`** nếu đã tồn tại |
| `If-Modified-Since: <HTTP-date>` trên `GET`/`HEAD` | Tải nếu được sửa sau thời điểm đã biết | **`304`** nếu không đổi |

**Không phải mọi conditional request sai đều trả `412`.** Ngữ nghĩa method và thứ tự kiểm tra quyết định liệu dùng `304` hay `412`. Server chỉ đánh giá các preconditions khi request đủ điều kiện được xét theo HTTP Semantics; một request vốn đã bị từ chối bởi lý do khác có thể trả mã khác mà không đánh giá điều kiện.

### Thứ tự điều kiện: không tự gộp thành phép `AND` bất kỳ

RFC 9110 quy định **thứ tự đánh giá preconditions**. Một số điểm quan trọng:

1. `If-Match` được ưu tiên khi hiện diện; khi đó `If-Unmodified-Since` bị bỏ qua.
2. `If-None-Match` được đánh giá trước `If-Modified-Since`; khi có `If-None-Match` thì bỏ qua `If-Modified-Since`.
3. `If-Range` không phải precondition gây `412`; nó quyết định có áp dụng `Range` hay gửi biểu diễn đầy đủ.

Đừng dùng `412` để diễn đạt lỗi JSON sai cú pháp, thiếu quyền hay nội dung quá lớn. Các vấn đề đó có mã HTTP khác phù hợp hơn.

## 4. `428 Precondition Required`: server yêu cầu cập nhật có điều kiện

`428 Precondition Required` (được định nghĩa trong **RFC 6585**) nghĩa là origin server **yêu cầu request phải có điều kiện**. Nó thường được dùng để ngăn **lost update** — trường hợp một người lưu dữ liệu dựa trên phiên bản cũ và vô tình ghi đè thay đổi của người khác.

Điểm mấu chốt:

- **`428`:** Chưa có điều kiện mà server yêu cầu, hoặc request chưa đáp ứng yêu cầu về tính có điều kiện theo hợp đồng.
- **`412`:** Đã có điều kiện HTTP, nhưng **điều kiện đã được đánh giá là sai**.

### Lost update xảy ra thế nào?

Giả sử tài liệu đang ở phiên bản `v5`:

```mermaid
sequenceDiagram
    participant A as Client A
    participant S as Server
    participant B as Client B
    A->>S: GET /documents/42
    S-->>A: 200 + ETag "v5"
    B->>S: GET /documents/42
    S-->>B: 200 + ETag "v5"
    B->>S: PUT + If-Match "v5"
    S-->>B: 204 (đã lưu phiên bản mới v6)
    A->>S: PUT + If-Match "v5"
    S-->>A: 412 Precondition Failed
    Note over A,S: Không ghi đè thay đổi của B
```

Nếu server không yêu cầu precondition và không kiểm tra ETag, client A có thể ghi bản sửa dựa trên v5 lên v6, làm **mất cập nhật của client B**. Chính sách yêu cầu `If-Match` từ đầu giúp giảm rủi ro này.

### Ví dụ: PUT thiếu `If-Match` nhận `428`

Client gửi:

```http
PUT /api/documents/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"id":42,"title":"Phiên bản do client sửa"}
```

API yêu cầu các bản cập nhật `PUT` phải mang strong ETag trong `If-Match`. Vì request không có điều kiện, server trả:

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/precondition-required",
  "title": "Precondition required",
  "status": 428,
  "detail": "Cập nhật tài liệu phải gửi header If-Match với ETag hiện tại."
}
```

`428` **không tự chứa phiên bản hiện tại** và không yêu cầu server phải cung cấp ETag trong body lỗi. Client có thể `GET` tài nguyên để nhận bản mới và strong ETag, rồi quyết định gửi cập nhật có điều kiện.

### Chuỗi đúng: `428` → GET ETag → PUT có điều kiện

```text
PUT /api/documents/42 không có If-Match
    -> 428 Precondition Required

GET /api/documents/42
    -> 200 OK, ETag: "doc-42-v5"

PUT /api/documents/42, If-Match: "doc-42-v5"
    -> 204 No Content (nếu điều kiện vẫn đúng và cập nhật thành công)
    -> 412 Precondition Failed (nếu tài nguyên đã đổi trước lúc lưu)
```

Việc có một ETag từ `GET` **không bảo đảm** `PUT` sau đó sẽ thành công: tài nguyên có thể đổi giữa hai request. Đó chính là lý do server cần so sánh validator **ngay trước khi áp dụng cập nhật**, theo cơ chế đồng bộ nguyên tử phù hợp với lưu trữ backend.

### `428` không phải một tính năng mặc định của mọi server

HTTP không bắt mọi endpoint ghi dữ liệu phải trả `428` khi thiếu `If-Match`. Đây là **chính sách của origin server/API**; một endpoint có thể cho phép cập nhật không điều kiện, dùng version field trong body hoặc áp dụng cơ chế đồng bộ khác. Nếu chọn `428`, response **nên giải thích cách gửi lại request hợp lệ**, và tài liệu API cần nói rõ điều kiện/validator được chấp nhận.

**Quy tắc cache đặc biệt:** Theo RFC 6585, response với status **`428 MUST NOT be stored by a cache`**. Đây là quy tắc riêng của `428`; header `Cache-Control: no-store` trong ví dụ chỉ làm rõ chủ ý, không phải điều kiện để lệnh cấm lưu có hiệu lực.

## 5. `416 Range Not Satisfiable`: không đáp ứng được phần byte yêu cầu

HTTP hỗ trợ **byte range requests** để client chỉ tải một phần của biểu diễn: tải lại đoạn cuối tệp, tua video hoặc đọc các block trong tệp lớn. Client gửi `Range`, và server có thể trả:

- **`206 Partial Content`** nếu đáp ứng được một hoặc nhiều phạm vi.
- **`200 OK`** nếu bỏ qua `Range` hoặc cần gửi biểu diễn đầy đủ (ví dụ `If-Range` không khớp).
- **`416 Range Not Satisfiable`** khi tập range không thể đáp ứng theo ngữ nghĩa giao thức.

### Ví dụ: Tệp 1.000 byte, client xin từ byte 1.000

Giả sử `/files/report.bin` dài **1.000 byte**, nên chỉ số byte hợp lệ là **0 đến 999**. Request:

```http
GET /files/report.bin HTTP/1.1
Host: static.example.test
Range: bytes=1000-

```

Yêu cầu không có byte nào giao với biểu diễn hiện tại. Server có thể trả:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

Trong `Content-Range: bytes */1000`:

- **`*`** trước dấu `/` nghĩa là **không có byte range nào được gửi**.
- **`1000`** là **độ dài đầy đủ của biểu diễn hiện tại** theo đơn vị bytes.
- Không được đọc `*/1000` như “byte 0 đến 1000” hoặc “đã nhận 1000 byte”.

RFC 9110 khuyến nghị server phát `416` cho byte-range request nên gửi `Content-Range` với độ dài biểu diễn hiện tại, nếu biết. Header này giúp client điều chỉnh offset. `416` có thể có body giải thích, nhưng **không bắt buộc**; ví dụ dùng `Content-Length: 0` để thể hiện body rỗng.

### Byte ranges tính từ 0 và bao gồm cả điểm cuối

Với tệp có 1.000 byte:

| `Range` trong request | Diễn giải | Kết quả nếu server đáp ứng một range |
|---|---|---|
| `bytes=0-99` | 100 byte đầu | `206`, `Content-Range: bytes 0-99/1000` |
| `bytes=900-999` | 100 byte cuối | `206`, `Content-Range: bytes 900-999/1000` |
| `bytes=500-` | Từ byte 500 đến hết | `206`, `Content-Range: bytes 500-999/1000` |
| `bytes=-100` | 100 byte cuối | `206`, `Content-Range: bytes 900-999/1000` |
| `bytes=999-999` | Byte cuối duy nhất | `206`, `Content-Range: bytes 999-999/1000` |
| `bytes=1000-` | Bắt đầu sau byte cuối | Có thể **`416`**, `Content-Range: bytes */1000` |

Ký hiệu `bytes=-100` là **suffix range** gồm 100 byte cuối, **không phải byte mang chỉ số âm**. Nếu độ dài suffix lớn hơn tệp, phần đáp ứng có thể là toàn bộ tệp. Với `first-last`, cả hai biên đều được tính; số byte thực tế là `last - first + 1` khi phạm vi nằm trọn trong biểu diễn.

### Nhiều ranges, range chồng lấp và bảo vệ tài nguyên

Request có thể chứa:

```http
Range: bytes=0-99,400-499
```

Nếu một hoặc nhiều range thỏa mãn và server chọn đáp ứng, response có thể là `206` với **`multipart/byteranges`** cho nhiều đoạn. Không được tự trả `416` chỉ vì **một** phần của danh sách nằm ngoài tệp trong khi vẫn có range thỏa mãn; server còn có thể gộp hoặc xử lý ranges theo quy tắc HTTP.

Server có thể từ chối tập range có quá nhiều đoạn nhỏ, chồng lấp hoặc bất hợp lý để giảm rủi ro tiêu tốn tài nguyên. Vì thế `416` **không nhất thiết chứng minh tệp không có byte nào phù hợp**; đôi khi server từ chối **một bộ range không hợp lý**.

### `Range` chỉ áp dụng cho `GET`

Theo HTTP Semantics, **server phải bỏ qua `Range` trên method khác `GET`**. Đừng kỳ vọng `PUT` với `Range` sẽ tự thực hiện một “partial update” hay trả `416`; cập nhật từng phần của tài nguyên cần một hợp đồng riêng, chẳng hạn `PATCH` với media type phù hợp.

### `If-Range` không khớp không dẫn đến `412`

Khi tiếp tục tải một tệp, client nên dùng validator để tránh ghép các phần từ những phiên bản khác nhau:

```http
GET /files/report.bin HTTP/1.1
Host: static.example.test
Range: bytes=500-
If-Range: "report-v3"

```

Nếu ETag hiện tại vẫn là `"report-v3"` và range được đáp ứng, có thể nhận **`206`**. Nếu biểu diễn đã đổi thành `"report-v4"`, `If-Range` không khớp và server **bỏ qua `Range`**, trả **`200 OK` với biểu diễn đầy đủ** nếu request thành công. **Không dùng `412` chỉ vì `If-Range` không khớp**.

`If-Range` khác với `If-Match`: một header kiểm soát có nhận **phần byte** hay bản đầy đủ, header kia là **tiền điều kiện** để thực hiện request. Với `If-Range` dựa vào ETag, dùng **strong validator**, không dùng weak ETag như `W/"report-v3"` để ghép byte.

### Content coding làm thay đổi byte offset

Nếu biểu diễn được mã hóa bằng `gzip` qua `Content-Encoding`, byte ranges tính trên **dãy byte của biểu diễn được chọn**, tức có thể là dữ liệu đã nén, chứ không phải thứ tự ký tự của văn bản sau giải nén. Thư viện HTTP đôi khi tự giải nén response trước khi chuyển body cho ứng dụng, khiến số byte code nhận khác số byte được khai báo trên đường truyền.

Khi xây dựng tính năng resume/download, cần đối chiếu `Content-Range`, `ETag`, `Content-Encoding`, `Vary` và byte offset của **cùng một biểu diễn**. Không nối mù quáng các response của những biến thể khác nhau.

## 6. Phân biệt bốn mã bằng một sơ đồ quyết định

```mermaid
flowchart TD
    A[Request hợp lệ đã tới server] --> B{Vấn đề liên quan tiêu chí response Accept?}
    B -->|Có, không có biểu diễn phù hợp và không trả mặc định| C[406 Not Acceptable]
    B -->|Không| D{GET có yêu cầu Range không đáp ứng được?}
    D -->|Có hoặc bộ ranges bị từ chối| E[416 Range Not Satisfiable]
    D -->|Không| F{Server yêu cầu request phải có precondition?}
    F -->|Có, nhưng thiếu precondition cần thiết| G[428 Precondition Required]
    F -->|Không hoặc đã có| H{Precondition HTTP được đánh giá sai?}
    H -->|Có| I[412 Precondition Failed]
    H -->|Không| J[Xét tiếp method, auth, dữ liệu và kết quả]
```

Sơ đồ là **công cụ học cách phân loại**, **không** mô tả thứ tự bắt buộc mà server thực hiện kiểm tra. Theo HTTP, đánh giá preconditions có thứ tự chuẩn và còn phụ thuộc kết quả của những kiểm tra thông thường, trước khi xử lý `Range`; một request đồng thời gặp nhiều vấn đề có thể nhận status tương ứng với bước server từ chối sớm.

### Đặt bốn request cạnh nhau

| Request | Tình trạng server | Mã phản ánh đúng vấn đề |
|---|---|---|
| `GET /products/42`, `Accept: application/xml` | Chỉ có JSON và server không trả mặc định | **`406`** |
| `PUT /documents/42`, `If-Match: "v3"` | Tài nguyên đang ở `"v4"` | **`412`** |
| `GET /files/a.bin`, `Range: bytes=2000-` | Tệp có 1.000 byte | **`416`** |
| `PUT /documents/42` không có `If-Match` | Server bắt buộc cập nhật có điều kiện | **`428`** |

Đổi một chi tiết có thể thay đổi mã: nếu `PUT` có `If-Match` **đúng**, request có thể thành công; nếu `GET` có `If-None-Match` khớp, server có thể trả `304`; nếu `Range` hợp lệ, server có thể trả `206`.

## 7. Những mã thường bị nhầm với `406`/`412`/`416`/`428`

| Mã | Vì sao dễ nhầm? | Phân biệt nhanh |
|---|---|---|
| **`400 Bad Request`** | Request đầu vào sai | Cú pháp/framing/request không hợp lệ; không chuyên biệt cho content negotiation hay precondition |
| **`401 Unauthorized`** | Server từ chối thực hiện | Thiếu credential xác thực hợp lệ; có `WWW-Authenticate` theo HTTP |
| **`403 Forbidden`** | Request hợp lệ nhưng bị từ chối | Quyền/chính sách, không nhất thiết do một header điều kiện không khớp |
| **`404 Not Found`** | Không lấy được tài nguyên | Không tìm thấy hoặc che giấu biểu diễn hiện tại |
| **`406 Not Acceptable`** | Không có biểu diễn theo sở thích client | Đàm phán **response** qua `Accept`... |
| **`409 Conflict`** | Xung đột khi cập nhật | Xung đột trạng thái hiện tại; không nhất thiết có tiền điều kiện HTTP sai |
| **`412 Precondition Failed`** | Cập nhật từ dữ liệu cũ | Một **precondition đã gửi** không thỏa |
| **`415 Unsupported Media Type`** | Media type không phù hợp | Định dạng hoặc coding của **request content** không được hỗ trợ |
| **`416 Range Not Satisfiable`** | Không lấy được dữ liệu | Đoạn byte muốn lấy không thể đáp ứng |
| **`428 Precondition Required`** | Server đòi làm gì đó trước khi ghi | **Thiếu precondition** mà server yêu cầu |
| **`304 Not Modified`** | Liên quan điều kiện và ETag | Conditional `GET`/`HEAD` khớp bản cache: dùng lại body đã lưu |
| **`206 Partial Content`** | Liên quan Range | Server đã **cung cấp phần byte** được yêu cầu |

### `409`, `412` và `428` trong cập nhật đồng thời

Giả sử hai người chỉnh cùng tài liệu:

- Request không có điều kiện, server **bắt buộc** dùng `If-Match`: **`428`**.
- Request có `If-Match` nhưng phiên bản đã đổi: **`412`**.
- Request hợp lệ về điều kiện nhưng xung đột với **trạng thái nghiệp vụ**, ví dụ không thể chuyển đơn hàng `shipped` thành `draft`: **`409`** có thể phù hợp.

Không nên ép mọi xung đột vào `412` nếu request **không hề có precondition HTTP sai**. Ngược lại, khi `If-Match` không khớp, `412` mô tả chính xác nguyên nhân hơn một thông báo `409` chung trong nhiều API.

## 8. Đọc request/response headers đúng vai trò

| Header | Chiều truyền | Liên quan đến | Cách đọc |
|---|---|---|---|
| `Accept` | Request | **`406`** | Media types client muốn nhận |
| `Accept-Language` | Request | **`406`** | Ngôn ngữ biểu diễn client ưu tiên |
| `Accept-Encoding` | Request | Content negotiation | Content codings client chấp nhận cho response |
| `Content-Type` | Request/response | **`415`** hoặc mô tả body | Media type của **body được gửi ở chính chiều đó** |
| `If-Match` | Request | **`412`**, **`428`** | Yêu cầu điều kiện khớp strong ETag |
| `If-Unmodified-Since` | Request | **`412`** | Chỉ thực hiện nếu chưa sửa sau thời điểm đã biết |
| `If-None-Match` | Request | **`304`/`412`** | Xác thực cache hoặc tạo nếu tài nguyên chưa tồn tại |
| `ETag` | Response | **`412`/`428`**, cache | Validator của biểu diễn do server xác định |
| `Range` | Request | **`206`/`416`** | Các byte ranges client muốn lấy |
| `If-Range` | Request | **`206`/`200`** | Chỉ áp dụng Range nếu validator phù hợp |
| `Content-Range` | Response | **`206`/`416`** | Mô tả đoạn byte hoặc độ dài đầy đủ khi không đáp ứng |
| `Accept-Ranges` | Response | Byte ranges | Server công bố hỗ trợ byte ranges, thường `bytes` |
| `Vary` | Response | **`406`** và cache | Headers tham gia chọn biểu diễn |
| `Cache-Control` | Response/request | Cache | Quy tắc lưu và dùng lại response |

### Status không thay thế thông tin trong headers

Không thể suy ra một `416` đang nói về tệp dài bao nhiêu nếu **không có `Content-Range` thích hợp**. Không thể biết `406` thiếu XML hay tiếng Việt chỉ từ số `406`. Không thể biết `412` do `If-Match` hay `If-Unmodified-Since` sai nếu không xem request. Và `428` không có nghĩa server bắt buộc phải chấp nhận một loại precondition cụ thể nếu API chưa công bố hợp đồng.

### Response body là lựa chọn thiết kế

Các mã `406`, `412`, `416`, `428` **có thể có response body**. Một API có thể dùng **`application/problem+json`** theo RFC 9457, ví dụ:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/precondition-failed",
  "title": "Precondition Failed",
  "status": 412,
  "detail": "ETag của tài nguyên hiện tại không khớp.",
  "requestId": "req-c42"
}
```

`requestId` là **field mở rộng theo API**, không phải field bắt buộc của Problem Details. Thông điệp lỗi không được làm lộ dữ liệu riêng tư, phiên bản tài nguyên mà người dùng không có quyền biết hoặc thông tin hệ thống nhạy cảm.

## 9. Cache và content negotiation: tránh dùng sai bản đã lưu

### `406` và các biến thể

Một tài nguyên có thể có biểu diễn JSON và HTML:

```http
GET /help HTTP/1.1
Host: docs.example.test
Accept: text/html

```

```http
HTTP/1.1 200 OK
Content-Type: text/html
Vary: Accept
Cache-Control: public, max-age=120

<h1>Help</h1>
```

Một client khác gửi `Accept: application/json` cần được cache/server chọn **biểu diễn tương ứng**, không lấy bừa bản HTML đã lưu. `Vary: Accept` giúp cache phân biệt response theo request header đã ảnh hưởng cách chọn biểu diễn. Tương tự, nếu chọn theo ngôn ngữ hay content coding, có thể cần `Vary: Accept-Language` hoặc `Vary: Accept-Encoding`.

Một `406` không tự chứng minh toàn bộ URL không có tài nguyên; nó chỉ mô tả **khả năng đáp ứng tiêu chí biểu diễn của request hiện tại**. Việc có thể cache một error response phải xét method, `Cache-Control`, các quy tắc của RFC 9111 và chính sách ứng dụng; đừng mặc định mọi `4xx` luôn không được cache hoặc luôn cache được.

### `412` và validator

`ETag` thường được cache giữ cùng representation để tạo conditional requests. Nhưng một response `412` sau `PUT` **không cho phép client tự coi nội dung sửa là đã lưu thành công**. Nếu cần nội dung hiện tại, hãy `GET` lại và kiểm tra quyền truy cập, ETag và body trả về; không dựa vào một bản stale để xác nhận cập nhật đã hoàn tất.

### `428` là ngoại lệ rõ ràng

Theo RFC 6585, response **`428 Precondition Required` không được lưu trong cache**. Nếu có một cache trung gian, nó phải tuân thủ lệnh cấm này. Cần phân biệt với `Cache-Control: no-cache`: chỉ thị `no-cache` **không đồng nghĩa cấm lưu**, mà yêu cầu xác thực trước khi dùng lại; `428` có quy tắc cấm lưu riêng của status code.

### `416` và dữ liệu từ nhiều phiên bản

Nếu client đã tải 1.000 byte đầu của tệp phiên bản A, rồi server thay bằng phiên bản B ngắn hơn, request `Range: bytes=1000-` có thể dẫn đến `416`. Client **không được kết luận** rằng tệp đã tải hoàn chỉnh chỉ vì tổng độ dài trong `Content-Range` bằng số byte đã tải trước đó: cần bảo đảm **validator và biểu diễn** vẫn tương thích.

## 10. Thực hành với `curl`

Các URL `example.test` bên dưới chỉ để minh họa; cần thay bằng API/tài nguyên thực tế. Mã trả về phụ thuộc cấu hình server và chính sách endpoint.

```bash
# 406: đề nghị XML, dù API thử nghiệm có thể chỉ trả JSON.
curl -i \
  -H 'Accept: application/xml' \
  https://api.example.test/api/products/42

# Đổi Accept để cho phép JSON.
curl -i \
  -H 'Accept: application/json' \
  https://api.example.test/api/products/42

# Lấy tài nguyên và xem ETag hiện tại.
curl -i \
  https://api.example.test/api/documents/42

# 428: gửi PUT không có If-Match khi API yêu cầu cập nhật có điều kiện.
curl -i -X PUT \
  -H 'Content-Type: application/json' \
  --data '{"title":"Bản sửa mới"}' \
  https://api.example.test/api/documents/42

# 412: dùng ETag cũ để minh họa precondition không thỏa.
curl -i -X PUT \
  -H 'Content-Type: application/json' \
  -H 'If-Match: "doc-42-old"' \
  --data '{"title":"Bản sửa mới"}' \
  https://api.example.test/api/documents/42

# 416: yêu cầu byte vượt quá kích thước tệp minh họa.
curl -i \
  -H 'Range: bytes=1000000-' \
  https://static.example.test/files/small.bin
```

**Cảnh báo thực hành:** `PUT` có thể làm thay đổi dữ liệu thật nếu ETag được chấp nhận hoặc server cho phép cập nhật không điều kiện. Chỉ chạy các lệnh ghi trên **môi trường thử nghiệm/tài nguyên được phép sửa**, và thay thông số theo API thực tế. Đừng giả định header `If-Match: "doc-42-old"` chắc chắn sai nếu server thật có ETag đó.

`curl -i` in response headers và body; `curl -v` giúp thấy method, request headers, giao thức và kết nối. Khi dùng `curl -I`, bạn đang gửi **`HEAD`**, không phải `GET`. `Range` chỉ áp dụng cho `GET` nên `HEAD` không phải cách kiểm tra `206`/`416` của việc tải từng phần.

### Ba phản hồi cần nhận biết trong log

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json

{"title":"Representation unavailable","status":406}
```

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{"title":"Version mismatch","status":412}
```

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

Với `428`, response nên hướng dẫn client bổ sung precondition:

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Precondition required","status":428,"detail":"Gửi If-Match."}
```

## 11. JavaScript Fetch: xử lý status trước khi đọc body

Trong browser, `fetch()` **không tự reject Promise chỉ vì HTTP status là `4xx` hoặc `5xx`**. Cần kiểm tra `response.status`, `response.ok` và `Content-Type` trước khi parse JSON. Lỗi DNS, TLS, CORS hoặc ngắt kết nối có thể khiến Promise bị reject và **không có HTTP response mà JavaScript đọc được**.

### Ví dụ: request cập nhật có điều kiện

```js
async function updateDocument(id, newDocument) {
  const url = '/api/documents/' + encodeURIComponent(id);

  // Đọc phiên bản hiện tại và validator.
  const current = await fetch(url, {
    headers: { Accept: 'application/json' },
    cache: 'no-store'
  });
  if (!current.ok) {
    throw new Error('Không đọc được tài liệu: HTTP ' + current.status);
  }

  const etag = current.headers.get('ETag');
  if (!etag || etag.startsWith('W/')) {
    throw new Error('API không cung cấp strong ETag để cập nhật an toàn');
  }

  // Ứng dụng thật cần cho người dùng so sánh/biên tập nội dung hiện tại
  // trước khi tạo newDocument và gửi PUT.
  const response = await fetch(url, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'application/problem+json, application/json',
      'If-Match': etag
    },
    body: JSON.stringify(newDocument)
  });

  if (response.status === 428) {
    return { kind: 'missing_required_precondition' };
  }
  if (response.status === 412) {
    // Không tự thay ETag và phát lại body cũ.
    return { kind: 'version_conflict', action: 'reload_and_review' };
  }
  if (!response.ok) {
    throw new Error('Lỗi cập nhật: HTTP ' + response.status);
  }

  // 204 không có response body.
  return { kind: 'saved', status: response.status };
}
```

Đoạn mã minh họa việc **lấy ETag rồi gửi `If-Match`**, không phải một trình soạn thảo hoàn chỉnh: `newDocument` cần được tạo từ quá trình người dùng biên tập một phiên bản đã đọc và kiểm tra lại khi có xung đột. Nếu `PUT` thành công và server trả `200` với JSON body, ứng dụng có thể đọc body theo hợp đồng; ví dụ này chỉ trả metadata kết quả. Một request `PUT` có thể được xử lý trước khi client bị mất kết nối, vì vậy retry khi **không nhận response** cần cân nhắc idempotency và chính sách API.

Nếu API khác origin, browser có thể cần `Access-Control-Expose-Headers: ETag` để JavaScript đọc ETag. Header `If-Match` trong request cross-origin có thể làm phát sinh **CORS preflight**, server phải cấu hình CORS đúng. CORS **không** thay thế authentication/authorization.

### Ví dụ: phân biệt `406` và `416` khi đọc dữ liệu

```js
async function requestPart(url) {
  const response = await fetch(url, {
    headers: {
      Range: 'bytes=500-999',
      Accept: 'application/octet-stream'
    }
  });

  if (response.status === 406) {
    return { kind: 'representation_not_acceptable' };
  }
  if (response.status === 416) {
    return {
      kind: 'range_not_satisfiable',
      contentRange: response.headers.get('Content-Range')
    };
  }
  if (response.status === 206) {
    return {
      kind: 'partial_content',
      contentRange: response.headers.get('Content-Range'),
      bytes: await response.arrayBuffer()
    };
  }
  if (response.status === 200) {
    // Server có thể bỏ qua Range và trả toàn bộ biểu diễn.
    return { kind: 'full_content', bytes: await response.arrayBuffer() };
  }
  throw new Error('HTTP ' + response.status);
}
```

Ví dụ này chỉ phân nhánh phản hồi, **chưa phải thư viện ghép tệp**: không tự nối bytes từ nhiều response nếu chưa kiểm tra strong validator, encoding, tổng độ dài, vị trí byte và rủi ro browser tự giải nén. Với response khác origin, đọc `Content-Range` trong JavaScript có thể cần `Access-Control-Expose-Headers: Content-Range`.

## 12. Java `HttpClient`: precondition và response headers

Trong Java 11+, `java.net.http.HttpClient` cho phép gửi `If-Match` và đọc status/headers trực tiếp. Ví dụ dưới đây sử dụng một ETag được cung cấp trong code để minh họa; ứng dụng thật cần lấy validator từ một `GET` hợp lệ trước đó:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class ConditionalUpdateExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        URI uri = URI.create("https://api.example.test/api/documents/42");

        String etag = "\"doc-42-v5\""; // Lấy từ response GET trước đó.
        String json = "{\"title\":\"Cập nhật tài liệu\"}";

        HttpRequest request = HttpRequest.newBuilder(uri)
            .header("Content-Type", "application/json")
            .header("If-Match", etag)
            .PUT(HttpRequest.BodyPublishers.ofString(json))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        switch (response.statusCode()) {
            case 412:
                System.out.println("ETag đã cũ: tải lại và xử lý xung đột");
                break;
            case 428:
                System.out.println("Server đòi thêm precondition theo hợp đồng");
                break;
            case 200:
            case 204:
                System.out.println("Cập nhật thành công");
                break;
            default:
                System.out.println("HTTP " + response.statusCode());
        }
    }
}
```

Đây là ví dụ **chỉ chạy trên môi trường thử nghiệm** vì `PUT` có thể sửa dữ liệu. `HttpClient` có thể ném ngoại lệ khi lỗi kết nối hoặc timeout, khi đó **không có `HttpResponse` để đọc status**; không được tự quy lỗi truyền tải thành `412` hoặc `428`.

## 13. Chẩn đoán lỗi trong browser, proxy và hệ thống thực tế

Một request HTTP có thể đi qua **trình duyệt → CDN → gateway → origin server → database**. Vì vậy cùng một vấn đề có thể xuất hiện ở tầng khác nhau:

| Quan sát | Khả năng liên quan | Cách kiểm tra |
|---|---|---|
| Client nhận `406` khi `Accept: application/xml` | Origin không có hoặc không cho biểu diễn XML | So sánh `Accept` với các media types endpoint công bố |
| Client nhận `412` khi cập nhật | Validator không khớp | Kiểm tra `If-Match`, ETag từ `GET` trước và trạng thái tài nguyên hiện tại |
| Client nhận `428` dù đã gửi `If-Match` | API cần điều kiện khác, hoặc gateway không chuyển header theo dự kiến | Xem request thật ở gateway/origin, tài liệu endpoint |
| Client nhận `416` khi resume | Offset nằm ngoài tệp hoặc tài nguyên đã đổi kích thước | Đọc `Content-Range: bytes */N`, validator và Content-Encoding |
| Mã lỗi không trùng với log ứng dụng | Gateway/CDN có thể tự từ chối | Đối chiếu correlation ID và response headers qua các hop |
| Browser chỉ báo lỗi CORS | JavaScript có thể không đọc được response hoặc preflight bị chặn | Kiểm tra `OPTIONS`, CORS headers, request chính có được gửi không |
| Browser vẫn nhận nội dung cũ | Cache/revalidation hoặc service worker | Xem `Cache-Control`, `Vary`, ETag, tab Network và cache source |
| `fetch()` reject do mất mạng | Có thể không có HTTP response | Xem DNS/TLS/TCP/HTTP stream và thời điểm lỗi |

Trong HTTP/1.1, status nằm trên status line, ví dụ `HTTP/1.1 412 Precondition Failed`. Trong **HTTP/2/HTTP/3**, status được truyền qua pseudo-header `:status` (ví dụ `412`), không dùng status line dạng văn bản. Ý nghĩa `406`/`412`/`416`/`428` vẫn như nhau; những lỗi framing hoặc stream/connection không nhất thiết tạo thành một HTTP response.

### Cách nhìn logs hiệu quả

Với `406`, log **Accept và biểu diễn được server chọn** mà không lộ dữ liệu nhạy cảm. Với `412`/`428`, log **có/không có precondition, outcome và correlation ID**, tránh ghi toàn bộ body nhạy cảm. Với `416`, log range hợp lệ ở mức cần thiết, độ dài biểu diễn và validator; giới hạn kích thước log để tránh bị lợi dụng bằng những header rất dài.

**Không dựa vào nội dung response body để định danh lỗi** nếu server đã cung cấp status code chuẩn. Body Problem Details cung cấp ngữ cảnh; status code và headers mới là cơ sở xử lý ở tầng HTTP.

## 14. Những hiểu nhầm phổ biến

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “`406` nghĩa là JSON request sai.” | `406` liên quan đến **response client muốn nhận**; JSON request sai có thể là `400`/`415`. |
| “Gửi `Accept: application/xml` buộc mọi server phải trả `406` nếu không có XML.” | Server có thể chọn representation mặc định theo chính sách; `406` khi không có representation phù hợp và không muốn trả mặc định. |
| “`412` và `428` là cùng một lỗi.” | **`412`: điều kiện đã gửi sai**; **`428`: thiếu điều kiện cần có**. |
| “`If-Match: *` giúp ngăn mọi lost update.” | Nó kiểm tra sự tồn tại; strong ETag cụ thể mới phân biệt các phiên bản đã đọc. |
| “ETag yếu `W/"v1"` vẫn phù hợp để `If-Match`.” | `If-Match` dùng **strong comparison**; weak ETag không đáp ứng yêu cầu khớp mạnh. |
| “`If-None-Match` khớp luôn trả `412`.” | Với `GET`/`HEAD`, có thể trả **`304`**; với method khác có thể là **`412`**. |
| “`428` có thể cache như mọi `4xx`.” | RFC 6585 quy định response `428` **không được lưu trong cache**. |
| “`416` nghĩa là tệp không tồn tại.” | `416` liên quan **Range không đáp ứng được**; tệp không tồn tại thường là `404`. |
| “`bytes=500-999` có 499 byte.” | Khoảng gồm **500 byte**, vì tính cả hai đầu. |
| “`Content-Range: bytes */1000` nghĩa là đã tải 1.000 byte.” | Nó mô tả **tổng độ dài biểu diễn**, không có range body. |
| “`If-Range` không khớp sẽ trả `412`.” | Khi không khớp, server bỏ qua range và có thể trả **`200` toàn bộ**. |
| “Cứ có `416` là phần đã tải trước chắc đã đầy đủ.” | Phải kiểm tra **cùng phiên bản biểu diễn** và validator, không dựa vào offset một mình. |
| “`fetch()` reject khi API trả `412`.” | HTTP `412` là response bình thường; reject thường do lỗi mạng/CORS/hủy request. |
| “CORS cho phép thì cập nhật sẽ không bị `428`.” | CORS không thay thế kiểm tra precondition hoặc phân quyền. |

## 15. Tình huống tự luyện và đáp án

**Tình huống 1 — Client chỉ chấp nhận XML.** API có JSON, request `GET` gửi `Accept: application/xml`; server không cung cấp bản mặc định. Nên cân nhắc mã nào?

**Đáp án:** **`406 Not Acceptable`**. Client cần yêu cầu một biểu diễn API hỗ trợ, ví dụ `Accept: application/json`.

**Tình huống 2 — Request JSON đúng, Accept không tương thích.** `POST` mang `Content-Type: application/json` hợp lệ và `Accept: application/xml`, server xử lý JSON được nhưng không cung cấp XML response. Đây là `415` hay `406`?

**Đáp án:** **`406`** có thể phù hợp nếu server không trả mặc định; `415` nói về **request content media type**, không phải định dạng response mong muốn.

**Tình huống 3 — ETag cũ.** Client có tài liệu `"v3"`, gửi `PUT` kèm `If-Match: "v3"`, server đang lưu `"v4"`. Mã nào?

**Đáp án:** **`412 Precondition Failed`**. Đã gửi điều kiện, nhưng strong ETag không khớp. Cần lấy lại và xem xét bản mới.

**Tình huống 4 — Thiếu điều kiện.** Server bắt buộc `If-Match` cho mọi cập nhật `PUT`; client gửi `PUT` mà không có header đó. Mã nào?

**Đáp án:** **`428 Precondition Required`** theo chính sách của server. Response nên giải thích cần gửi điều kiện gì.

**Tình huống 5 — Cập nhật có `If-Match: *`.** Client gửi `PUT` với `If-Match: *` khi tài nguyên đã tồn tại nhưng vừa thay đổi. Có đảm bảo không ghi đè thay đổi của người khác không?

**Đáp án:** **Không.** `*` kiểm tra có biểu diễn hiện tại, không kiểm tra **đúng phiên bản đã đọc**. Cần strong ETag cụ thể nếu muốn chống lost update.

**Tình huống 6 — Tệp dài 2.000 byte.** Client gửi `Range: bytes=2000-`. Nếu server trả `416` thì nên thấy `Content-Range` gì?

**Đáp án:** **`Content-Range: bytes */2000`** nếu server biết độ dài. Byte cuối hợp lệ có chỉ số `1999`.

**Tình huống 7 — Tệp dài 2.000 byte, lấy 200 byte cuối.** Client dùng `Range: bytes=-200`. Đây có phải lỗi `416` không?

**Đáp án:** **Không** chỉ vì dấu `-`. Đây là suffix range hợp lệ; nếu được đáp ứng, `206` có thể chứa `Content-Range: bytes 1800-1999/2000`.

**Tình huống 8 — Resume với validator đã đổi.** Client dùng `Range: bytes=1000-` và `If-Range: "file-v1"`, tệp hiện tại là `"file-v2"`. Có nên chờ `412` không?

**Đáp án:** **Không.** Server bỏ qua `Range` do `If-Range` không khớp; response thông thường là **`200 OK` với biểu diễn đầy đủ**, nếu request được thực hiện thành công.

**Tình huống 9 — Conditional GET không đổi.** Client gửi `If-None-Match: "v5"` và server vẫn có ETag `"v5"`. Có phải `412` không?

**Đáp án:** Với `GET`/`HEAD`, trường hợp phù hợp thường là **`304 Not Modified`** để sử dụng lại bản lưu; không phải `412` của thao tác ghi.

**Tình huống 10 — Client nhận `428` nhưng không thấy `Cache-Control`.** Cache dùng chung có được lưu response `428` không?

**Đáp án:** **Không.** RFC 6585 cấm lưu `428`, độc lập với việc response có `Cache-Control: no-store` hay không.

**Tình huống 11 — Multiple ranges.** Một tệp 1.000 byte, client xin `bytes=0-99,5000-6000`. Có bắt buộc server phải trả `416` vì một range quá giới hạn?

**Đáp án:** **Không.** Vẫn có range `0-99` thỏa mãn. Server có thể xử lý ranges theo quy tắc HTTP; `416` cũng có thể dùng khi **tập ranges bị từ chối vì bất hợp lý**, không đơn giản do một đoạn ngoài giới hạn.

**Tình huống 12 — Browser không đọc được status.** `fetch()` bị reject vì lỗi TLS trước khi nhận response. Có thể kết luận server trả `406` không?

**Đáp án:** **Không.** Có thể không hề có HTTP response; cần điều tra lỗi truyền tải trước.

## 16. Checklist triển khai và gỡ lỗi

Khi gặp một trong bốn mã, lần lượt:

1. **Xác định request-target và method.** Request đang hỏi biểu diễn `GET`, cập nhật `PUT`/`PATCH` hay tải một đoạn file?
2. **Đọc đúng headers của request.** `Accept` và `Accept-Language` liên quan lựa chọn response; `If-Match` liên quan cập nhật có điều kiện; `Range` liên quan byte ranges.
3. **Xác định mã cụ thể.** `406`: không đáp ứng tiêu chí; `412`: điều kiện sai; `416`: range không đáp ứng; `428`: thiếu điều kiện.
4. **Đọc headers của response.** `Content-Type` giải thích body; `Content-Range` giúp điều chỉnh offset; `ETag` có thể giúp quản lý phiên bản theo hợp đồng; `Vary` và `Cache-Control` ảnh hưởng cache.
5. **Không retry nguyên request một cách mù quáng.** Nới `Accept` khi phù hợp; lấy lại tài nguyên để xử lý `412`; bổ sung strong ETag cho `428`; điều chỉnh `Range` và kiểm tra phiên bản với `416`.
6. **Phân biệt lỗi HTTP với lỗi kết nối.** DNS/TLS/reset/CORS có thể không cung cấp status để client đọc.
7. **Giữ đúng quyền truy cập và độ tin cậy.** Conditional request không thay thế authentication/authorization; ETag không phải token bảo mật. Với request ghi dữ liệu, backend phải áp dụng kiểm tra điều kiện nhất quán, tránh tình huống *check-then-write* không nguyên tử.
8. **Kiểm tra browser cache, CDN và gateway.** Mã được tạo ở tầng nào, `Vary` có đúng không, có chính sách cấm lưu `428` và kiểm soát các response nhạy cảm không?

**Kết luận:** `406` nói client và server **chưa thống nhất biểu diễn trả về**; `412` nói **điều kiện client đã cung cấp không thỏa**; `416` nói **phạm vi byte không thể đáp ứng**; `428` nói **server yêu cầu có tiền điều kiện trước khi xử lý**. Phân biệt đúng các tình huống giúp API chọn status rõ nghĩa, client xử lý có kiểm soát và tránh lỗi ghi đè, cache sai hoặc ghép dữ liệu sai phiên bản.

### Tài liệu tham khảo

- [RFC 9110 — `406 Not Acceptable](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.7): proactive content negotiation và trường hợp server không có representation phù hợp.
- [RFC 9110 — `412 Precondition Failed](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.13): request precondition không thỏa.
- [RFC 9110 — `416 Range Not Satisfiable](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.17): phạm vi byte, lý do từ chối và `Content-Range`.
- [RFC 6585 — `428 Precondition Required](https://www.rfc-editor.org/rfc/rfc6585.html#section-3): bắt buộc request có điều kiện, hạn chế lost update và cấm cache response `428`.
- [RFC 9110 — Conditional Requests](https://www.rfc-editor.org/rfc/rfc9110.html#section-13), [Range Requests](https://www.rfc-editor.org/rfc/rfc9110.html#section-14) và [Content Negotiation](https://www.rfc-editor.org/rfc/rfc9110.html#section-12): cú pháp và thứ tự xử lý các headers.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): lựa chọn biểu diễn đã lưu, freshness, validators và yêu cầu khi tái sử dụng.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): định dạng lỗi có cấu trúc `application/problem+json`.
