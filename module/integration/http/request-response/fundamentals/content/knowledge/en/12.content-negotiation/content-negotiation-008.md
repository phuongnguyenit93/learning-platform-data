# Phản hồi 415 khi máy chủ không hỗ trợ kiểu nội dung gửi đến

## Mục tiêu bài học

Sau bài học, bạn có thể:

1. Giải thích **415 Unsupported Media Type** theo đúng hướng truyền dữ liệu trong HTTP: server từ chối xử lý **nội dung của request** vì định dạng hoặc cách mã hóa nội dung không được hỗ trợ cho method và tài nguyên đích.
2. Phân biệt **`Content-Type`** (media type request body), **`Content-Encoding`** (content coding của request body) và **`Accept`** (loại response mà client muốn nhận).
3. Đọc một response `415`, xác định thông tin server đã từ chối và cách chọn định dạng request phù hợp để thử lại.
4. Phân biệt `415` với `406 Not Acceptable`, `400 Bad Request`, `422 Unprocessable Content`, `413 Content Too Large` và các lỗi khác.
5. Kiểm tra payload JSON, XML, form, multipart, dữ liệu đã nén và khả năng hỗ trợ của endpoint.
6. Thực hành phát hiện và khắc phục `415` bằng các cặp thông điệp HTTP, `curl` và mã Java `HttpClient`.

Bài nằm trong chương **Thương lượng nội dung** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Module giúp hiểu hành trình HTTP request–response từ URI, method đến status, header, body, kết nối và các lỗi giao tiếp. Tại đây, trọng tâm là một câu hỏi rất cụ thể: **client đã gửi dữ liệu gì và server có hỗ trợ xử lý dữ liệu ấy hay không?**

> **Quy tắc nhận diện:** `415` nói về **request content mà server nhận được**. Nó không có nghĩa là server không thể trả về định dạng response do client yêu cầu.

---

## 1. Tình huống mở đầu: gửi XML tới API chỉ nhận JSON

Giả sử endpoint tạo bài học nhận request `POST /lessons` với payload **JSON**, nhưng client gửi XML:

```http
POST /lessons HTTP/1.1
Host: learn.example.test
Content-Type: application/xml
Accept: application/json

<lesson>
  <title>HTTP cơ bản</title>
</lesson>
```

Server có thể phản hồi:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Unsupported Media Type",
  "status": 415,
  "detail": "Endpoint /lessons chỉ nhận request body application/json.",
  "supportedMediaTypes": ["application/json"]
}
```

Các thông điệp HTTP/1.1 trong tài liệu được **lược bớt thông tin framing**, như `Content-Length`, để tập trung vào ngữ nghĩa. Khi gửi thực tế, thư viện HTTP phải đóng gói đầy đủ thông điệp.

Đọc theo đúng thứ tự:

- `POST /lessons` xác định **method** và **tài nguyên đích**. Việc một server hỗ trợ XML ở endpoint khác không có nghĩa endpoint này phải nhận XML.
- `Content-Type: application/xml` cho biết client đang gửi một biểu diễn XML trong request body.
- `Accept: application/json` nói rằng client muốn **response** JSON; nó không thay đổi request body XML.
- `415 Unsupported Media Type` cho biết server **từ chối phục vụ request** vì định dạng nội dung request không được hỗ trợ ở endpoint này.
- `Content-Type: application/problem+json` mô tả **body lỗi của response**, hoàn toàn khác với `Content-Type: application/xml` của request.
- Trường `supportedMediaTypes` trong JSON ở trên là **mở rộng do API giả định tự thiết kế** để hỗ trợ chẩn đoán; HTTP không bắt buộc response `415` phải chứa trường đó.

Nếu client sửa **cả dữ liệu và media type** thành JSON đúng hợp đồng:

```http
POST /lessons HTTP/1.1
Host: learn.example.test
Content-Type: application/json
Accept: application/json

{"title":"HTTP cơ bản"}
```

thì lỗi `415` do XML không còn. Nếu các điều kiện khác đều hợp lệ, server có thể trả `201 Created`:

```http
HTTP/1.1 201 Created
Location: /lessons/43
Content-Type: application/json

{"id":43,"title":"HTTP cơ bản"}
```

**Không được chỉ sửa header `Content-Type` thành `application/json` rồi giữ nguyên body XML.** Khi đó client khai báo sai bản chất dữ liệu; server thường thất bại ở bước parse body.

## 2. Ngữ nghĩa chính xác của `415 Unsupported Media Type`

Trong HTTP, `415` có nghĩa **origin server** từ chối phục vụ request vì **nội dung của request có định dạng không được method trên tài nguyên đích hỗ trợ**. Vấn đề có thể được xác định từ:

- `Content-Type`: media type đã khai báo không được endpoint hỗ trợ.
- `Content-Encoding`: content coding đã áp dụng cho request body không được endpoint hỗ trợ.
- **Kiểm tra trực tiếp nội dung**: server nhận thấy định dạng thực tế không phù hợp, kể cả khi header thiếu hoặc không phản ánh đúng byte của body.

Nói cách khác, `415` không chỉ dành riêng cho trường `Content-Type`. Khi đọc log, hãy kiểm tra **media type, content coding và byte dữ liệu thực tế** trước khi kết luận.

### `415` phụ thuộc method và tài nguyên đích

Cùng một kiểu nội dung có thể được hỗ trợ ở endpoint này nhưng không được hỗ trợ ở endpoint khác:

| Request | Khả năng phục vụ minh họa |
| --- | --- |
| `POST /lessons`, `Content-Type: application/json` | Hợp đồng endpoint nhận JSON |
| `POST /lessons`, `Content-Type: application/xml` | Có thể `415` nếu endpoint không nhận XML |
| `POST /uploads`, `Content-Type: image/png` | Có thể thành công nếu endpoint chuyên nhận ảnh |
| `POST /uploads`, `Content-Type: application/json` | Có thể `415` nếu endpoint chỉ nhận định dạng ảnh |
| `PUT /documents/42`, `Content-Type: text/markdown` | Có thể hợp lệ nếu endpoint hỗ trợ cập nhật tài liệu Markdown |

Không thể lập một danh sách media type “được mọi HTTP server hỗ trợ”. **Hợp đồng của từng method và URI** mới xác định kiểu nội dung hợp lệ.

## 3. `Content-Type`, `Content-Encoding` và `Accept`: ba vai trò khác nhau

| Header | Bên gửi thường gặp | Câu hỏi nó trả lời | Liên hệ với `415` |
| --- | --- | --- | --- |
| `Content-Type` | Client trong request có body | “Dữ liệu tôi gửi là loại gì?” | Server có thể từ chối media type không hỗ trợ |
| `Content-Encoding` | Client nếu gửi body đã được mã hóa/nén | “Dữ liệu tôi gửi đã áp dụng content coding nào?” | Server có thể từ chối coding không giải mã được |
| `Accept` | Client trong request | “Tôi muốn **nhận response** với media type nào?” | Thường liên quan `406`, không phải nguyên nhân `415` |
| `Content-Type` | Server trong response | “Body phản hồi thực tế có media type gì?” | Mô tả body `415` nếu server gửi nội dung lỗi |
| `Accept-Encoding` | Server trong response `415` do content coding | “Tôi hỗ trợ những coding nào cho **request content**?” | Là gợi ý để client chọn lại cách mã hóa request |

Ví dụ client gửi JSON nhưng thích response HTML:

```http
POST /reports/preview HTTP/1.1
Host: learn.example.test
Content-Type: application/json
Accept: text/html

{"title":"Tổng kết tuần"}
```

Đây là request hoàn toàn có thể hợp lệ: **JSON là input**, còn **HTML là output mong muốn**. `Accept: text/html` không làm request body biến thành HTML.

Ngược lại, nếu endpoint chỉ nhận JSON mà client gửi:

```http
Content-Type: text/html
Accept: application/json
```

thì `Accept: application/json` **không thể sửa lỗi** `Content-Type: text/html`. Hướng giải quyết là dùng đúng serializer/input media type mà server hỗ trợ.

## 4. Đọc `Content-Type` trước khi phân tích payload

Cú pháp phổ biến:

```text
Content-Type: type/subtype; parameter=value
```

`type/subtype` xác định **media type**. Một số media type có thêm **parameter**, ví dụ `charset` hoặc `boundary`:

| `Content-Type` request | Định dạng được khai báo | Điều server phải kiểm tra |
| --- | --- | --- |
| `application/json` | JSON | Có hỗ trợ JSON và parse được payload không? |
| `application/xml` | XML | Endpoint có chấp nhận XML không? |
| `text/plain; charset=utf-8` | Văn bản thuần UTF-8 | Có xử lý văn bản thuần không? |
| `application/x-www-form-urlencoded` | Form dạng cặp tên–giá trị | Endpoint có hỗ trợ form encoding không? |
| `multipart/form-data; boundary=abc123` | Form nhiều phần | Có parser multipart và boundary hợp lệ không? |
| `image/png` | Ảnh PNG | Endpoint có nhận ảnh PNG không? |
| `application/octet-stream` | Byte nhị phân không khai báo cụ thể hơn | Hợp đồng có cho phép raw binary không? |
| `application/vnd.example.lesson+json` | Media type riêng có hậu tố cấu trúc `+json` | Server có hỗ trợ **media type này** không? |

### `+json` không đồng nghĩa mọi API đều nhận

`application/vnd.example.lesson+json` có cấu trúc JSON nhưng là một media type khác với `application/json`. Một JSON parser có thể đọc cấu trúc byte của nó; tuy vậy **endpoint có nhận media type đó hay không** là quyết định của hợp đồng API. Không tự suy rằng thấy `+json` là server bắt buộc chấp nhận.

### Media parameter cũng có thể quan trọng

`Content-Type: text/plain; charset=utf-8` dùng tham số `charset` để mô tả mã hóa ký tự. `multipart/form-data` cần **`boundary`** để phân định các phần trong body. Nếu thiếu `boundary` hoặc giá trị boundary không khớp body, server có thể trả lỗi parse request, thường là `400`; một số triển khai có thể báo `415` theo cách chúng kiểm tra nội dung.

Với `application/json`, không nên áp một quy tắc chung rằng lúc nào cũng **bắt buộc** có `charset=utf-8`; media type JSON không định nghĩa tham số `charset` theo kiểu một số dạng `text/*`. Client nên tạo JSON UTF-8 đúng chuẩn, còn server dùng parser thích hợp.

### Vắng `Content-Type` có tự động dẫn đến `415`?

Không. Nếu request có content nhưng không có `Content-Type`, bên nhận có thể xử lý theo quy tắc của endpoint, xem dữ liệu như byte nhị phân chung hoặc kiểm tra định dạng thực tế. Server **có thể** từ chối nếu không thể xác định một định dạng được hỗ trợ, nhưng HTTP **không bắt buộc** mọi request thiếu `Content-Type` đều trả `415`.

Ví dụ một endpoint chỉ nhận JSON có thể yêu cầu khai báo rõ `Content-Type: application/json`; endpoint khác xử lý raw bytes có thể nhận body không có header ấy. Cần kiểm tra **hợp đồng API** thay vì suy từ tên status.

## 5. `Content-Encoding` có thể là nguyên nhân của `415`

Nén content khác với media type. Giả sử server nhận JSON thường nhưng **không hỗ trợ giải nén Brotli trong request**:

```http
POST /lessons HTTP/1.1
Host: learn.example.test
Content-Type: application/json
Content-Encoding: br
Accept: application/json

[body là các byte JSON đã được nén Brotli thật sự]
```

Ở đây:

- `Content-Type: application/json`: dữ liệu **sau giải mã content coding** phải là JSON.
- `Content-Encoding: br`: request content đã được Brotli mã hóa/nén.
- Nếu server không hỗ trợ `br` cho endpoint này, server có thể trả `415` **dù media type JSON được hỗ trợ**.

Response minh họa:

```http
HTTP/1.1 415 Unsupported Media Type
Accept-Encoding: gzip, identity
Content-Type: application/problem+json

{
  "title": "Unsupported Media Type",
  "status": 415,
  "detail": "Request content coding br không được hỗ trợ."
}
```

Trong trường hợp `415` phát sinh vì **content coding không hỗ trợ**, HTTP khuyến nghị server (**SHOULD**) gửi `Accept-Encoding` trong **response `415`** để cho biết các coding server chấp nhận cho request content của method/tài nguyên này. Trong ví dụ, server chấp nhận request gzip hoặc không nén (`identity`).

Điểm dễ nhầm: **`Accept-Encoding` ở response `415` là gợi ý về request content mà server muốn nhận**. Nó không đồng nghĩa server đã nén body lỗi. Muốn biết body lỗi có nén không, đọc `Content-Encoding` của **response**, nếu có.

### `Content-Encoding` không phải `Transfer-Encoding`

| Khái niệm | Mục đích | Ví dụ |
| --- | --- | --- |
| `Content-Encoding` | Mã hóa/nén **representation data** | `gzip`, `br` |
| `Transfer-Encoding` trong HTTP/1.1 | Cách đóng gói/truyền thông điệp theo cơ chế truyền tải | `chunked` |
| `Content-Type` | Media type của nội dung sau khi bỏ content coding | `application/json` |

Một HTTP/1.1 request có thể dùng `Transfer-Encoding: chunked` mà payload vẫn là JSON không nén. Không được sửa `Content-Encoding` để khắc phục lỗi framing của HTTP/1.1. HTTP/2 và HTTP/3 dùng framing khác, nhưng ý nghĩa `Content-Type`, `Content-Encoding` và `415` về định dạng request vẫn tương tự.

### Không thể “giả nén” bằng cách sửa header

Nếu client gửi body JSON gốc nhưng khai báo:

```http
Content-Type: application/json
Content-Encoding: gzip
```

server có thể cố giải gzip và gặp lỗi vì body không chứa gzip hợp lệ. Cần **nén byte thật** trước khi gửi `Content-Encoding: gzip`; ngược lại, nếu gửi JSON không nén, thường bỏ `Content-Encoding`.

## 6. `415` và `406` khác nhau ở hướng dữ liệu

Hai status nằm trong nhóm `4xx` nhưng phục vụ hai vấn đề khác nhau:

| Câu hỏi | `415 Unsupported Media Type` | `406 Not Acceptable` |
| --- | --- | --- |
| Vấn đề ở đâu? | **Request content** client gửi lên | **Response representation** server được yêu cầu cung cấp |
| Header thường liên quan | `Content-Type`, `Content-Encoding` của request | `Accept`, `Accept-Language`, `Accept-Encoding` của request |
| Ví dụ | Client gửi XML, endpoint chỉ nhận JSON | Client muốn nhận XML, server chỉ có JSON và không cấp mặc định |
| Cần sửa gì? | Chọn **định dạng/mã hóa đầu vào** server hỗ trợ rồi chuyển đổi body cho đúng | Chọn **biểu diễn đầu ra** server hỗ trợ hoặc xử lý fallback |
| Status có bắt buộc trong mọi tình huống? | Server trả `415` khi quyết định từ chối định dạng content không được hỗ trợ | Server có thể trả `406` nếu không có biểu diễn phù hợp và không muốn trả bản mặc định |

### So sánh hai request gần giống nhau

**Request A — nguyên nhân `415`:**

```http
POST /lessons HTTP/1.1
Host: learn.example.test
Content-Type: application/xml
Accept: application/json

<lesson><title>HTTP</title></lesson>
```

Endpoint chỉ nhận JSON request body nên từ chối XML.

**Request B — có thể `406`:**

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/xml
```

Endpoint chỉ cung cấp response JSON; với chính sách thương lượng nghiêm ngặt, server có thể trả `406` vì không có XML.

**Mẹo nhớ:** `Content-Type` trong request mô tả thứ client **đưa vào**, còn `Accept` trong request mô tả thứ client **muốn lấy ra**. Hai loại lỗi cần được chẩn đoán theo đúng chiều tương ứng.

## 7. Phân biệt `415` với các lỗi dữ liệu và method khác

Không phải lỗi liên quan request body nào cũng là `415`:

| Status | Khi nào phù hợp | Ví dụ |
| --- | --- | --- |
| **`415 Unsupported Media Type`** | Server không hỗ trợ media type/coding **của request content** | Gửi XML cho endpoint chỉ nhận JSON |
| **`400 Bad Request`** | Request có cú pháp/nội dung không hợp lệ theo cách server kiểm tra | `Content-Type: application/json` nhưng JSON bị thiếu dấu ngoặc |
| **`422 Unprocessable Content`** | Server hiểu media type và cú pháp content nhưng không xử lý được chỉ dẫn chứa trong đó | JSON hợp lệ nhưng chứa quy tắc nghiệp vụ không thể thực hiện |
| **`413 Content Too Large`** | Request content vượt giới hạn server sẵn sàng hoặc có khả năng xử lý | Upload quá giới hạn kích thước |
| **`405 Method Not Allowed`** | Method không được phép đối với tài nguyên đích | `PUT` tới endpoint chỉ hỗ trợ `GET` |
| **`404 Not Found`** | Không tìm thấy tài nguyên | Gọi URI không tồn tại |
| **`401 Unauthorized` / `403 Forbidden`** | Vấn đề xác thực/quyền truy cập | Thiếu thông tin xác thực hoặc không đủ quyền |
| **`406 Not Acceptable`** | Không có biểu diễn response phù hợp và server không cấp mặc định | Client đòi XML response nhưng chỉ có JSON |

### Ví dụ: đúng media type nhưng JSON sai cú pháp

```http
POST /lessons HTTP/1.1
Host: learn.example.test
Content-Type: application/json

{"title":
```

Server **có hỗ trợ** `application/json`, nhưng cú pháp dữ liệu JSON bị lỗi. Trường hợp này thường phù hợp với `400 Bad Request` hơn là `415`. Không nên dùng `415` như lỗi tổng hợp cho mọi vấn đề parse.

### Ví dụ: JSON hợp lệ nhưng không thực hiện được

```http
POST /lessons HTTP/1.1
Host: learn.example.test
Content-Type: application/json

{"publishAt":"not-a-date"}
```

JSON về mặt cú pháp hợp lệ; nếu hợp đồng yêu cầu `publishAt` là thời điểm hợp lệ và server đã hiểu cú pháp nhưng không thể xử lý chỉ dẫn, API có thể chọn `422` hoặc `400` tùy chính sách validation. Đây **không tự động** là `415` vì media type JSON đã được hỗ trợ.

### Nếu request có nhiều lỗi đồng thời

Request có thể vừa gửi media type không hỗ trợ, vừa thiếu xác thực hoặc dùng method không được phép. **Không có quy tắc chung buộc mọi server trả cùng một status trong mọi tổ hợp lỗi**: kết quả phụ thuộc pipeline và hợp đồng ứng dụng. Debug phải dựa trên **response thực tế** và các log phù hợp.

## 8. Server nên kiểm tra request content theo những bước nào?

Một quy trình minh họa cho endpoint nhận dữ liệu:

```mermaid
flowchart TD
    A[Nhận request] --> B{Method và URI hợp lệ?}
    B -- Không --> C[Trả lỗi tương ứng]
    B -- Có --> D{Content coding được hỗ trợ?}
    D -- Không --> E[415 do Content-Encoding]
    D -- Có --> F{Media type được hỗ trợ?}
    F -- Không --> G[415 do Content-Type]
    F -- Có --> H[Giải mã coding và parse body]
    H --> I{Body có cú pháp hợp lệ?}
    I -- Không --> J[400 hoặc lỗi parse theo hợp đồng]
    I -- Có --> K{Dữ liệu đáp ứng ràng buộc nghiệp vụ?}
    K -- Không --> L[400 hoặc 422 theo hợp đồng]
    K -- Có --> M[Xử lý request và trả response]
```

Sơ đồ là **quy trình học tập**, không phải thứ tự bắt buộc của tất cả HTTP server. Trong thực tế, middleware xác thực, giới hạn kích thước, streaming, content sniffing và các quy tắc bảo mật có thể kiểm tra ở những điểm khác.

### Giả mã lựa chọn status

```text
handler(request):
    route = resolve(request.method, request.uri)
    if route does not exist:
        return routeError()

    if request has content:
        if request.contentCoding not in route.supportedRequestCodings:
            return 415 with supported codings if appropriate

        if not route.acceptsMediaType(request.ContentType, request.body):
            return 415 with useful error details

        decoded = decodeRequestContent(request)
        if decoding or syntax parsing fails:
            return syntaxErrorAccordingToContract()

        data = parseUsingSelectedMediaType(decoded)
        if not businessValidationPasses(data):
            return validationErrorAccordingToContract()

        result = execute(route, data)
    else:
        result = execute(route, noContent)

    return buildResponse(result, request.Accept)
```

Các hàm ở trên là **khái niệm**, không phải API chuẩn. Trong triển khai thực tế, lỗi decoding do dữ liệu không hợp lệ có thể được phân loại khác nhau tùy parser và hợp đồng; đừng áp `415` vào mọi lỗi xảy ra khi giải nén.

### Định nghĩa hợp đồng rõ ràng

Ví dụ về hợp đồng cho `POST /lessons`:

| Điều kiện | Quy định minh họa |
| --- | --- |
| Method | `POST` |
| URI | `/lessons` |
| Request media type | `application/json` |
| Request content coding | Không nén hoặc `gzip` |
| Thuộc tính bắt buộc | `title` là chuỗi không rỗng |
| Response thành công | `201 Created` với JSON |
| Request media type không hỗ trợ | `415` |
| Request JSON sai cú pháp | `400` |
| Thuộc tính nghiệp vụ không hợp lệ | `422` theo hợp đồng |
| Response format client muốn nhận | Thương lượng qua `Accept`, có chính sách riêng nếu không đáp ứng |

Hợp đồng này là **ví dụ để học**, không phải quy định chung cho mọi REST API.

## 9. Response `415` hữu ích nên cung cấp gì?

Một response lỗi rõ ràng nên giúp client trả lời:

1. Server từ chối vì **media type**, **content coding**, hay kiểm tra nội dung thực tế?
2. Server chấp nhận định dạng request nào cho **method và URI này**?
3. Client cần **chuyển đổi body**, **chọn serializer**, **giải nén/nén lại**, hoặc **đổi endpoint**?

Ví dụ `415` do media type:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Unsupported Media Type",
  "status": 415,
  "detail": "Chỉ hỗ trợ application/json cho POST /lessons.",
  "supportedMediaTypes": ["application/json"]
}
```

`application/problem+json` cung cấp dạng **Problem Details** cho lỗi HTTP. Trường `supportedMediaTypes` là **mở rộng do ứng dụng tự quy định**; hiện không có trường response header chung bắt buộc dùng để liệt kê tất cả media type input được hỗ trợ trong mọi phản hồi `415`.

Nếu lỗi do **content coding**, server **nên gửi** `Accept-Encoding` response với các coding nhận được cho request như đã giải thích. Nhưng header đó **không thay** `Content-Type` mô tả body lỗi.

`Cache-Control: no-store` trong các ví dụ chỉ là lựa chọn chính sách để tránh lưu một phản hồi lỗi; nó **không phải yêu cầu bắt buộc** cho mọi `415`.

### Không cung cấp mẹo sửa sai nguy hiểm

Client không nên tự động đổi `Content-Type: application/xml` thành `application/json` rồi gửi lại XML. Điều đó làm **metadata sai sự thật**. Phải thực sự chuyển đổi đối tượng dữ liệu thành JSON hợp lệ, bảo đảm schema phù hợp, rồi mới gửi request với media type tương ứng.

Tương tự, không cần lặp lại request `415` y hệt nhiều lần: nếu server và hợp đồng không đổi, retry đơn thuần thường không xử lý được lỗi format.

## 10. Cách client Java xử lý `415`

Ví dụ gửi JSON hợp lệ bằng Java `HttpClient`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class CreateLesson {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();

        String body = "{\"title\":\"Hành trình HTTP\"}";
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://localhost:8080/lessons"))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                body, StandardCharsets.UTF_8
            ))
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        int status = response.statusCode();
        String responseType = response.headers()
            .firstValue("Content-Type")
            .orElse("(không có)");

        System.out.println("HTTP status: " + status);
        System.out.println("Response Content-Type: " + responseType);

        if (status == 415) {
            System.out.println("Định dạng request content không được hỗ trợ.");
            System.out.println("Thông tin lỗi: " + response.body());
            System.out.println("Accepted request codings (nếu server công bố): "
                + response.headers().firstValue("Accept-Encoding"));
        } else if (status >= 200 && status < 300) {
            System.out.println("Thành công: " + response.body());
        } else {
            System.out.println("Lỗi HTTP khác: " + response.body());
        }
    }
}
```

Mã minh họa giả sử có API thử nghiệm ở `localhost:8080`. Nó tập trung vào **header và status**, chưa parse JSON thành đối tượng; ứng dụng thật cần kiểm tra response media type và dùng thư viện JSON để diễn giải body khi phù hợp. `Accept-Encoding` trong response `415` là metadata tùy điều kiện, nên có thể vắng mặt.

### Khi chuyển từ JSON sang form hoặc multipart

Java client chỉ cần dùng publisher/body phù hợp **và** khai báo `Content-Type` đúng. Với form URL-encoded, nội dung cần được encode đúng theo quy tắc form; với multipart, phải dựng boundary và các phần đồng bộ. Không chỉ đổi chuỗi header mà giữ nguyên byte JSON.

Khi dùng một HTTP framework hoặc thư viện gửi request, kiểm tra xem nó có **tự gán `Content-Type`** dựa vào body builder hay không. Việc code gọi `header("Content-Type",...)` có thể trùng với cấu hình auto; mục tiêu là **request cuối cùng** gửi đi phải nhất quán.

## 11. Thực hành với `curl`

Những ví dụ sau dùng một API **do bạn tự triển khai** tại `http://localhost:8080`, với hợp đồng giả định `POST /lessons` chỉ nhận JSON. Các lệnh giúp minh họa request/response; chúng không xác nhận server đang chạy.

### 11.1. Gửi XML không được hỗ trợ

```bash
curl -i \
  -X POST \
  -H 'Content-Type: application/xml' \
  -H 'Accept: application/json' \
  --data '<lesson><title>HTTP</title></lesson>' \
  http://localhost:8080/lessons
```

**Quan sát mong đợi:** nếu server từ chối XML, response là `415` hoặc lỗi theo hợp đồng; `Accept: application/json` không biến request XML thành JSON.

### 11.2. Gửi JSON đúng media type

```bash
curl -i \
  -X POST \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data '{"title":"HTTP"}' \
  http://localhost:8080/lessons
```

Nếu JSON hợp lệ và các điều kiện khác đúng, server có thể trả `201 Created`.

### 11.3. Khai báo JSON nhưng gửi nội dung không phải JSON

```bash
curl -i \
  -X POST \
  -H 'Content-Type: application/json' \
  --data 'title=HTTP' \
  http://localhost:8080/lessons
```

Endpoint có thể báo lỗi cú pháp, thường `400`. **Đừng kết luận `415`** chỉ vì server không parse nổi body: media type JSON được hỗ trợ nhưng byte dữ liệu không đúng định dạng JSON.

### 11.4. Thử media type form mà endpoint không nhận

```bash
curl -i \
  -X POST \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data 'title=HTTP' \
  http://localhost:8080/lessons
```

Nếu endpoint chỉ nhận JSON và không nhận form URL-encoded, `415` là kết quả hợp lý.

**Chú ý:** `curl --data` thường mặc định dùng `application/x-www-form-urlencoded` trong kiểu gửi form, trừ khi đã đặt header khác. Vì vậy, khi dùng `--data` để gửi JSON, hãy **khai báo rõ `Content-Type: application/json`**.

### 11.5. Thử request body đã nén

Khi muốn kiểm tra `Content-Encoding: gzip`, cần **tạo body gzip thật**, không chỉ thêm header. Ví dụ luồng thao tác:

```text
1. Tạo JSON UTF-8 hợp lệ.
2. Nén các byte JSON bằng gzip.
3. Gửi chính các byte gzip ấy.
4. Khai báo:
   Content-Type: application/json
   Content-Encoding: gzip
5. Kiểm tra server hỗ trợ coding gzip cho request body hay không.
```

Nếu server không hỗ trợ gzip trong request, `415` có thể xuất hiện; server **nên** công bố các content coding được chấp nhận qua `Accept-Encoding` trong response `415`. Nếu server hỗ trợ gzip nhưng byte nén bị hỏng, xử lý lỗi decoding phụ thuộc cách triển khai.

### Bảng kiểm thử cho client và server

| Trường hợp | Điều kiện endpoint | Kết quả cần kiểm tra |
| --- | --- | --- |
| T1 | Chỉ nhận JSON; gửi XML với `application/xml` | `415` do request media type không hỗ trợ |
| T2 | Nhận JSON; gửi JSON hợp lệ và đúng `Content-Type` | Thành công nếu dữ liệu nghiệp vụ đúng |
| T3 | Nhận JSON; gửi text `title=HTTP` nhưng khai báo JSON | Lỗi cú pháp/body, thường `400` |
| T4 | Chỉ nhận JSON; gửi form URL-encoded | Có thể `415` |
| T5 | Chỉ nhận JSON; không khai báo `Content-Type` | Kết quả theo hợp đồng, không mặc định `415` cho mọi server |
| T6 | Nhận JSON không nén; gửi request JSON với `Content-Encoding: br` | Có thể `415` do content coding không hỗ trợ |
| T7 | Nhận JSON và gzip; gửi gzip hợp lệ | Server giải mã rồi xử lý JSON |
| T8 | Nhận JSON; gửi JSON có trường sai ràng buộc nghiệp vụ | `400` hoặc `422` theo hợp đồng |
| T9 | Chỉ trả JSON response; client gửi `Accept: application/xml` | Thương lượng response, có thể `406`, không suy `415` |
| T10 | URI/method không hỗ trợ | `404` hoặc `405` tương ứng, không mặc định `415` |

## 12. Quy trình chẩn đoán `415` trong hệ thống thực tế

Khi thấy `415`, đừng vội thay mỗi dòng header. Hãy kiểm tra có hệ thống:

1. **Method + URI**: endpoint có đúng không? Hợp đồng của method đó nhận dữ liệu nào?
2. **`Content-Type` trên request thực tế**: media type và các tham số có đúng không? Có bị thư viện tự đặt kiểu form, multipart hoặc text hay không?
3. **`Content-Encoding`**: body có thực sự được nén/mã hóa theo header? Server hỗ trợ coding đó chứ?
4. **Byte body thực tế**: có đúng JSON, XML, form, hình ảnh... và đúng cấu trúc được khai báo không?
5. **`Accept`**: chỉ dùng để thương lượng **response**. Đừng dùng nó để sửa định dạng request.
6. **Response `415`**: đọc `Content-Type` của thông báo lỗi; đọc trường mô tả media type hỗ trợ nếu API cung cấp, và `Accept-Encoding` response nếu lỗi do request content coding.
7. **Gateway, proxy và framework**: có tầng nào chuyển đổi header/body, tự giải nén hoặc áp quy tắc media type trước khi request tới handler không?
8. **Thử lại có chủ đích**: dùng serializer hoặc encoding thật sự phù hợp; không retry cùng request sai định dạng vô hạn.

### Một tình huống thường gặp với multipart

Client upload tệp bằng thư viện form-data, nhưng tự gán:

```http
Content-Type: multipart/form-data
```

mà thiếu `boundary`, trong khi body được tạo với các ranh giới multipart. Server có thể không phân tách được các phần. Cách xử lý thường đúng là **để thư viện multipart xây dựng cả body lẫn `Content-Type` chứa boundary đồng bộ**. Tùy parser và hợp đồng, lỗi có thể là `400` hoặc `415`; không nên gán một mã cố định cho mọi triển khai.

### Một tình huống thường gặp với JSON

Client lập trình JavaScript hoặc Java truyền một đối tượng vào HTTP library nhưng thư viện gửi dạng form, văn bản hoặc chuỗi không phải JSON. Request có thể kết thúc với `Content-Type` không như dự đoán. Đối chiếu **request đã gửi trên mạng** và cấu hình serializer trước khi kết luận server từ chối JSON hợp lệ.

### Đo đạc tối thiểu

Để debug, log có kiểm soát: request method, đường dẫn đã chuẩn hóa, `Content-Type`, `Content-Encoding`, độ dài payload, response status, thông tin lỗi của parser. Tránh đưa dữ liệu bí mật hoặc toàn bộ body nhạy cảm vào log chỉ để chẩn đoán `415`.

## 13. Những hiểu lầm cần tránh

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “`415` nghĩa là server không thể tạo response JSON.” | `415` nói về **request content**, thường liên quan `Content-Type` hoặc `Content-Encoding` |
| “Có `Accept: application/json` thì XML gửi lên thành JSON.” | `Accept` chỉ nêu sở thích **response** |
| “Sửa `Content-Type` thành JSON sẽ biến body XML thành JSON.” | Phải chuyển đổi **dữ liệu thực tế** cho phù hợp |
| “Bất cứ JSON sai cú pháp nào cũng là `415`.” | JSON được hỗ trợ nhưng sai cú pháp thường là `400` |
| “`415` chỉ do `Content-Type`.” | Content coding không hỗ trợ hoặc kiểm tra dữ liệu trực tiếp cũng có thể dẫn đến `415` |
| “Thiếu `Content-Type` thì HTTP bắt buộc trả `415`.” | Tùy hợp đồng endpoint và cách server xác định content |
| “Server hỗ trợ `application/json` thì chắc chắn hỗ trợ mọi `+json`.” | Chấp nhận media type riêng do hợp đồng quyết định |
| “`Content-Encoding: gzip` chỉ cần viết header, không cần nén body.” | Header và byte thực tế phải nhất quán |
| “`Accept-Encoding` trong response `415` nghĩa body lỗi đã nén.” | Nó có thể mô tả **coding server chấp nhận cho request content** |
| “`415` và `406` là một loại lỗi.” | `415` thuộc hướng **input request**, `406` thuộc hướng **output response** |
| “Đổi method hoặc URI sẽ tự sửa `415`.” | Chỉ đổi khi hợp đồng cho thấy endpoint đúng khác; cần hiểu loại input được hỗ trợ |
| “Lặp lại `415` nhiều lần sẽ thành công.” | Lỗi định dạng thường cần sửa payload, serializer hoặc cách mã hóa |

## 14. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** `POST /lessons` chỉ nhận JSON. Client gửi XML kèm `Content-Type: application/xml` và `Accept: application/json`. Header nào trực tiếp gây xung đột định dạng request? Vì sao `Accept` không khắc phục được?

**Câu 2.** Server hỗ trợ JSON request nhưng không giải mã Brotli request. Client gửi `Content-Type: application/json` và `Content-Encoding: br` với body Brotli hợp lệ. Có thể trả status gì? Server nên khai báo thêm header nào nếu lỗi do coding?

**Câu 3.** Client gửi body `{"title":` với `Content-Type: application/json`. Vì sao tình huống này khác với gửi XML cho endpoint chỉ nhận JSON?

**Câu 4.** `Accept: application/xml` nhưng server chỉ trả JSON response. Tình huống này liên quan `406` hay `415`? Phụ thuộc gì vào chính sách server?

**Câu 5.** Vì sao client phải chuyển đổi payload XML thành JSON thật sự trước khi thay `Content-Type`?

**Câu 6.** Với `multipart/form-data`, thành phần `boundary` được sử dụng để làm gì? Vì sao nhiều thư viện cần tự sinh header này?

**Câu 7.** Một response `415` có `Content-Type: application/problem+json`. Điều đó chứng minh server nhận JSON request không? Nên đọc trường này theo hướng nào?

**Câu 8.** Có phải mọi request không gửi `Content-Type` đều bị `415`? Tại sao?

**Câu 9.** JSON hợp lệ nhưng nội dung vi phạm ràng buộc nghiệp vụ có chắc chắn là `415` không? Những status khác nào có thể thích hợp?

**Câu 10.** Khi thấy `415` trong một ứng dụng có API gateway, cần kiểm tra những phần nào trước khi sửa handler ở backend?

### Gợi ý trả lời

1. `Content-Type: application/xml` mô tả XML gửi lên không được endpoint hỗ trợ. `Accept` chỉ mô tả response mong muốn.
2. Có thể `415` do `Content-Encoding: br` không được hỗ trợ; server **nên** trả `Accept-Encoding` response liệt kê coding nhận được nếu phù hợp.
3. Request có media type JSON được hỗ trợ nhưng **cú pháp body sai**, thường là `400`.
4. Thường liên quan `406` vì thương lượng **response**; server có thể chọn fallback theo hợp đồng.
5. Đổi header không chuyển đổi byte; server sẽ parse body theo kiểu khai báo và có thể gặp lỗi.
6. Boundary phân tách các phần multipart; header và body phải cùng giá trị.
7. Không. Header đó mô tả **body lỗi của response**, không phải media type request đã được server chấp nhận.
8. Không; endpoint có thể hiểu content bằng cách khác hoặc từ chối theo chính sách riêng.
9. Không; `400` hay `422` có thể phù hợp tùy ngữ nghĩa và hợp đồng API.
10. Kiểm tra request thực tế, media type, content coding, body serialization, middleware/gateway, tài liệu endpoint và response lỗi.

## Ghi nhớ

- **`415 Unsupported Media Type`** cho biết server từ chối **request content** vì định dạng không được method của tài nguyên đích hỗ trợ; nguyên nhân có thể là **`Content-Type`**, **`Content-Encoding`** hoặc kiểm tra dữ liệu trực tiếp.
- **`Content-Type` của request = dữ liệu đã gửi là loại gì**; **`Accept` của request = dữ liệu muốn nhận về**. Không đánh đồng hai hướng này.
- **`415` khác `406`**: một bên là input request, bên kia là output response. `415` cũng khác lỗi JSON sai cú pháp (`400`), dữ liệu không xử lý được (`422`) và body quá lớn (`413`).
- **Header phải khớp với byte body thật**; đổi tên media type không chuyển XML thành JSON, khai báo gzip không tự nén.
- Nếu `415` do coding không hỗ trợ, server **nên** cung cấp `Accept-Encoding` trong response để chỉ những coding nhận được cho request content.
- Khi debug, đọc trọn đường đi **URI + method → request headers → body → server parser/chính sách → status + response headers + error body**. Đó là cách khắc phục lỗi theo đúng ngữ nghĩa HTTP request–response.
