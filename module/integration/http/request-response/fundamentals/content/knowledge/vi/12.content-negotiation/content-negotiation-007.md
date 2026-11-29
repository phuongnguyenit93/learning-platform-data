# Phản hồi 406 khi không có biểu diễn phù hợp theo chính sách máy chủ

## Mục tiêu bài học

Sau bài học, bạn có thể:

1. Giải thích chính xác **`406 Not Acceptable`** có nghĩa gì trong quá trình HTTP **content negotiation**.
2. Phân biệt trường hợp **server không có biểu diễn đáp ứng sở thích client** với trường hợp **server có thể chọn biểu diễn mặc định theo chính sách**.
3. Phân tích `Accept`, `Accept-Language`, `Accept-Encoding`, các giá trị `q`, wildcard và quy tắc khớp để tìm nguyên nhân của `406`.
4. Đọc đầy đủ request–response `406`, bao gồm `Content-Type` của **body lỗi**, `Vary` và thông tin về các biểu diễn thay thế.
5. Phân biệt `406` với `415 Unsupported Media Type`, `400 Bad Request`, `404 Not Found` và các lỗi HTTP khác.
6. Xây dựng bảng kiểm thử và cách xử lý lỗi để client–server giao tiếp đúng ngữ nghĩa.

Bài viết thuộc chương **Thương lượng nội dung** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Module bao quát hành trình HTTP request–response qua URI, method, status, header, body, phiên bản giao thức và kết nối; ở bài này ta tập trung vào thời điểm **server phải quyết định có thể gửi một biểu diễn phù hợp hay cần báo không chấp nhận được**.

> **Ý chính:** `406` xảy ra khi tài nguyên đích không có **biểu diễn hiện có** được coi là phù hợp với thông tin thương lượng chủ động trong request **và server không muốn cấp một biểu diễn mặc định**. Vì vậy, `406` còn phụ thuộc **chính sách server**, không chỉ phụ thuộc một header lạ trong request.

---

## 1. Bối cảnh: tài nguyên tồn tại nhưng không có dạng nội dung phù hợp

Giả sử server cung cấp tài nguyên:

```text
https://learn.example.test/lessons/42
```

Nội dung bài học số 42 có sẵn dưới hai **biểu diễn**:

| Biểu diễn | Media type | Ngôn ngữ | Ví dụ sử dụng |
| --- | --- | --- | --- |
| A | `application/json` | `vi` | Client API đọc cấu trúc dữ liệu bài học |
| B | `text/html` | `vi` | Trình duyệt hiển thị trang bài học |

Client gửi:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/xml
```

Client chỉ khai báo chấp nhận XML trong `Accept`. Server có JSON và HTML nhưng **không có XML**. Nếu chính sách server là **tôn trọng yêu cầu `Accept` một cách nghiêm ngặt**, server có thể trả:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json
Cache-Control: no-store
Vary: Accept

{
  "type": "about:blank",
  "title": "Not Acceptable",
  "status": 406,
  "detail": "Không có biểu diễn application/xml cho tài nguyên này.",
  "availableMediaTypes": ["application/json", "text/html"]
}
```

Giải nghĩa:

- `GET` và URI xác định tài nguyên; **không phải** lỗi tài nguyên không tồn tại.
- `Accept: application/xml` mô tả **định dạng client muốn nhận**.
- Server chỉ có JSON/HTML; không có biểu diễn phù hợp với yêu cầu đó.
- Chính sách server quyết định **không trả bản mặc định** khác định dạng được yêu cầu, nên dùng `406`.
- `Content-Type: application/problem+json` mô tả **body thông báo lỗi**, không đồng nghĩa server đã tạo được bản XML của bài học.
- `availableMediaTypes` là **trường mở rộng do API ví dụ tự định nghĩa**; không phải trường HTTP hoặc trường bắt buộc của mọi response `406`.

HTTP không quy định máy chủ phải tự tạo XML hoặc chuyển đổi nội dung chỉ vì client yêu cầu XML. Server cũng **không bắt buộc luôn trả `406`** khi `Accept` không khớp: nếu ứng dụng cho phép bỏ qua sở thích và trả biểu diễn mặc định, hành vi có thể khác.

## 2. Khi nào `406 Not Acceptable` có ý nghĩa?

Trong thương lượng **chủ động** (*proactive negotiation*), client gửi thông tin sở thích từ trước. Server có thể chọn biểu diễn dựa trên các trường như:

- `Accept`: media type, ví dụ JSON, HTML, XML.
- `Accept-Language`: ngôn ngữ hướng tới người đọc, ví dụ `vi`, `en`.
- `Accept-Encoding`: content coding, ví dụ `gzip`, `br`, hoặc biểu diễn không nén (`identity`).

Một response `406` thể hiện rằng **các biểu diễn của tài nguyên đích hiện không đáp ứng được điều kiện server coi là chấp nhận được**, và server **không cấp một bản mặc định** để tiếp tục xử lý request đó.

Cần phân biệt ba câu hỏi:

| Câu hỏi | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Tài nguyên có tồn tại không?** | Xét URI và trạng thái tài nguyên | Bài học số 42 có tồn tại |
| **Server có những biểu diễn nào?** | Xét nội dung/định dạng/ngôn ngữ/coding thực sự có thể cung cấp | JSON và HTML, không có XML |
| **Có cấp biểu diễn nào cho client không?** | Xét sở thích client **và chính sách server** | Trả `406` thay vì tự chuyển sang HTML |

Không nên biến `406` thành thông báo chung cho mọi lỗi “không hỗ trợ”. Nó có **ngữ nghĩa cụ thể về lựa chọn biểu diễn response**.

### Hai yếu tố đồng thời dẫn đến `406`

Đối với request ở phần 1:

1. Server **không có biểu diễn nào phù hợp** với sở thích đã khai báo.
2. Server **không muốn cung cấp biểu diễn mặc định** thay thế.

Nếu chỉ nhìn yếu tố (1) mà bỏ qua yếu tố (2), ta có thể dự đoán sai mã trạng thái. Ví dụ, một trang web hướng tới người đọc phổ thông có thể dùng bản ngôn ngữ mặc định ngay cả khi `Accept-Language` không khớp, trong khi một API machine-to-machine có thể yêu cầu đúng media type và chọn `406`.

## 3. Chính sách server: nghiêm ngặt hay fallback?

HTTP mô tả ý nghĩa `406`, nhưng **không buộc mọi origin server có cùng chính sách lựa chọn biểu diễn**. Hai kiểu chính sách thường gặp:

| Tiêu chí | Chính sách **nghiêm ngặt** | Chính sách **fallback/mặc định** |
| --- | --- | --- |
| Điều kiện thông thường | Chỉ trả một biểu diễn phù hợp với các tiêu chí đã công bố | Ưu tiên biểu diễn phù hợp; nếu không có, có thể trả mặc định |
| Khi client chỉ nhận XML nhưng server chỉ có JSON | Thường `406` | Có thể `200` và `Content-Type: application/json` |
| Ưu điểm | Hợp đồng API rõ, tránh client nhận body không parse được | Giao diện người dùng có cơ hội hiển thị nội dung |
| Đánh đổi | Có thể từ chối request dù tài nguyên vẫn có bản khác | Client phải xử lý khả năng response khác sở thích |
| Nên áp dụng khi | Client máy/SDK phụ thuộc chặt vào định dạng | Nội dung hướng người dùng, có ngôn ngữ hoặc định dạng dự phòng |

Đây là **các lựa chọn thiết kế minh họa**, không phải hai chế độ chính thức bắt buộc của HTTP.

Ví dụ cùng request:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/xml
```

Server có **chính sách nghiêm ngặt**:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: text/plain; charset=utf-8

Không có biểu diễn XML khả dụng.
```

Server có **chính sách fallback**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept

{"id":42,"title":"Hành trình HTTP"}
```

Trong trường hợp fallback, client **không được suy ra** JSON chỉ vì request đã thành công hoặc XML vì mình đã yêu cầu XML; luôn kiểm tra `Content-Type` và parse theo định dạng thực tế.

### Những yếu tố chính sách cần công bố

Khi phát triển API, cần thống nhất:

- **Danh sách media type/ngôn ngữ/coding hỗ trợ** cho từng endpoint.
- Có **fallback** không, fallback theo chiều nào và khi nào được phép?
- Có tôn trọng `q=0` như tín hiệu từ chối một biểu diễn không?
- Khi không đáp ứng được, trả **`406` hay một lỗi khác** theo hợp đồng?
- Response lỗi dùng media type nào; có danh sách lựa chọn hoặc đường dẫn tới biểu diễn có sẵn không?
- Chọn biểu diễn theo request header thì khai báo **`Vary` và cấu hình cache** thế nào?

Một quyết định đúng về `406` cần được mô tả trong hợp đồng API và kiểm thử qua cả request lẫn response.

## 4. Phân tích `Accept`: lý do phổ biến nhất của `406`

`Accept` chứa các **media range** mà client có thể nhận. Ví dụ:

```http
Accept: application/json;q=1, text/html;q=0.5, */*;q=0.1
```

Nội dung:

- `application/json;q=1`: ưu tiên JSON.
- `text/html;q=0.5`: chấp nhận HTML với ưu tiên thấp hơn.
- `*/*;q=0.1`: chấp nhận media type khác với ưu tiên thấp.

Nếu server có JSON và HTML, cả hai đều chấp nhận được; JSON là lựa chọn tự nhiên nếu không có yếu tố khác. **Không có lý do trả `406` chỉ vì server có thêm những biểu diễn mà client không ưu tiên.**

### Trọng số `q=0` là tín hiệu loại trừ

Giả sử server **chỉ** có JSON, client gửi:

```http
Accept: application/json;q=0, */*;q=1
```

Dù có `*/*;q=1`, JSON vẫn bị loại. Trong `Accept`, **media range cụ thể hơn** quyết định trọng số hiệu lực cho biểu diễn: `application/json;q=0` cụ thể hơn `*/*;q=1`.

| Biểu diễn server có | Mục khớp cụ thể nhất | `q` áp dụng | Có chấp nhận theo `Accept` không? |
| --- | --- | --- | --- |
| `application/json` | `application/json;q=0` | `0` | Không |
| `application/xml` | `*/*;q=1` | `1` | Có, nếu server thực sự có XML |
| `text/html` | `*/*;q=1` | `1` | Có, nếu server thực sự có HTML |

Nếu server chỉ có JSON, **không có biểu diễn phù hợp**. Với chính sách nghiêm ngặt, `406` là kết quả hợp lý. Không được suy rằng wildcard `*/*` luôn xóa bỏ ngoại lệ `q=0`.

### Ba request tưởng giống nhưng có thể khác kết quả

Giả sử server chỉ có `application/json`:

| Request | Phân tích theo `Accept` | Kết quả hợp lý nếu server nghiêm ngặt |
| --- | --- | --- |
| Không có `Accept` | Không khai báo giới hạn media type qua trường này | Trả JSON |
| `Accept: */*` | Chấp nhận các media type | Trả JSON |
| `Accept: application/json` | JSON được chấp nhận | Trả JSON |
| `Accept: application/xml` | Chỉ XML được khai báo chấp nhận | Có thể `406` |
| `Accept: application/json;q=0` | JSON bị loại | Có thể `406` |
| `Accept: application/xml, application/json;q=0.1` | JSON vẫn được chấp nhận với `q=0.1` | Có thể trả JSON |

**`q` không phải xác suất.** `q=0.1` vẫn là giá trị dương, nghĩa là lựa chọn còn chấp nhận được. Khi `q` bị bỏ qua trong một mục, trọng số mặc định của mục là `1`.

### Không suy `406` từ một `Accept` lạ

Ví dụ:

```http
Accept: application/vnd.example.lesson+json
```

Đây là một media type riêng; server phải có hỗ trợ nếu muốn trả đúng kiểu đó. Nó **không tự động** tương đương `application/json` chỉ vì có hậu tố `+json`. Có thể trả `406` nếu không có biểu diễn thích hợp và server không fallback.

Cũng đừng sửa `Content-Type` của body JSON thông thường thành một media type khác chỉ để “khớp `Accept`”. Metadata phải phản ánh định dạng/semantic của biểu diễn thực tế.

## 5. `Accept-Language`: vì sao `406` thường không phải lựa chọn đầu tiên?

Client có thể gửi:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept-Language: ja, en;q=0.8
```

Server chỉ có bài viết tiếng Việt. Theo danh sách client đã công bố, không có bản tiếng Nhật hoặc tiếng Anh. Các cách xử lý hợp lý tùy sản phẩm:

- **Fallback**: trả bản tiếng Việt với `200 OK` và `Content-Language: vi`.
- **Thương lượng nghiêm ngặt**: trả `406` vì server quyết định không cung cấp bản ngoài danh sách mong muốn.
- **Đề xuất lựa chọn tường minh**: trả trang hoặc thông tin các phiên bản đã có để người dùng tự chọn, tùy hợp đồng.

Với nội dung hướng đến người đọc, HTTP **khuyến nghị không dễ dàng từ chối truy cập chỉ vì `Accept-Language` không khớp**, bởi người dùng có thể hiểu một ngôn ngữ mà cấu hình trình duyệt chưa khai báo. Do đó, cần cân nhắc fallback thay vì mặc định `406` cho mọi trường hợp thiếu bản dịch.

Ví dụ response fallback:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language

<!doctype html>
<html lang="vi">
  <body><h1>Bài học về HTTP</h1></body>
</html>
```

**`Content-Language: vi` mô tả ngôn ngữ nội dung thực tế hướng tới người đọc**; nó không tự tạo bản dịch. `Accept-Language` chỉ nêu sở thích, không phải một yêu cầu dịch tự động.

Lưu ý đối sánh tag ngôn ngữ có quy tắc và chính sách fallback riêng. `Accept-Language: vi-VN` không nhất thiết buộc server có một bản `vi-VN` tách biệt; ứng dụng có thể đối sánh hoặc fallback `vi` theo quy tắc đã chọn.

## 6. `Accept-Encoding`: `identity` giúp tránh `406` không cần thiết

Đối với nén response, cần phân biệt những trường hợp sau:

| Request | Ý nghĩa chính |
| --- | --- |
| Không có `Accept-Encoding` | Client không khai báo giới hạn content coding qua trường này |
| `Accept-Encoding: gzip` | Chấp nhận gzip; **không nén** (`identity`) thường vẫn chấp nhận |
| `Accept-Encoding: gzip;q=0` | Gzip bị từ chối; không mặc nhiên từ chối `identity` |
| `Accept-Encoding: identity` | Chấp nhận biểu diễn không nén |
| `Accept-Encoding: gzip;q=1, identity;q=0, *;q=0` | Chỉ gzip được chấp nhận trong các coding được nêu |
| `Accept-Encoding: br;q=1, identity;q=0, *;q=0` | Chỉ Brotli (`br`) được chấp nhận; không nén bị loại |
| `Accept-Encoding:` rỗng | Client không muốn response có content coding |

**Quy tắc quan trọng:** Khi `identity` còn chấp nhận được, server **không được trả `406` chỉ vì không thể chọn một content coding nén phù hợp**. Nó có thể gửi biểu diễn không nén. Điều này không cản server trả `406` vì **một chiều thương lượng khác** như media type không đáp ứng và chính sách không cho fallback.

Ví dụ:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept-Encoding: br
```

Nếu server không hỗ trợ Brotli, nó vẫn có thể gửi JSON hoặc HTML **không nén** nếu không có ràng buộc khác. `Accept-Encoding: br` **không có nghĩa “bắt buộc Brotli”**.

Ngược lại:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept-Encoding: br;q=1, identity;q=0, *;q=0
```

Nếu server không hỗ trợ `br` thì không có cách mã hóa response chấp nhận được theo request. Một response `406` lúc này có thể phù hợp:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: text/plain; charset=utf-8

Không có content coding đáp ứng yêu cầu.
```

Khi thực hiện chính sách nghiêm ngặt cho nén, đừng nhầm `406` với `415`: `406` liên quan đến **coding của response** mà client chấp nhận; `415` có thể dùng khi server **không xử lý được coding của request body** mà client gửi lên.

## 7. Máy chủ có thể quyết định `406` theo trình tự nào?

Một quy trình tổng quát cho endpoint trả tài nguyên có nhiều biểu diễn:

```mermaid
flowchart TD
    A[Nhận request] --> B{Resource tồn tại và method hợp lệ?}
    B -- Không --> C[Xử lý lỗi URI hoặc method]
    B -- Có --> D[Liệt kê các biểu diễn khả dụng]
    D --> E[Đọc Accept và các header thương lượng]
    E --> F{Có biến thể được chấp nhận?}
    F -- Có --> G[Chọn biến thể phù hợp]
    G --> H[Trả thành công với metadata đúng]
    F -- Không --> I{Chính sách cho phép biểu diễn mặc định?}
    I -- Có --> J[Trả mặc định, nêu Content-Type thực tế]
    I -- Không --> K[Trả 406 và mô tả lựa chọn khả dụng]
```

Sơ đồ là **mô hình ra quyết định**, không phải thuật toán chuẩn bắt buộc và không mô tả toàn bộ thứ tự kiểm tra xác thực, phân quyền, input validation, conditional request hoặc caching của mọi server.

### Giả mã chính sách server

```text
resource = lookup(request.method, request.uri)
if resource is missing:
    return 404

available = listRepresentations(resource)
acceptable = applyNegotiationRules(
    available,
    request.Accept,
    request.Accept-Language,
    request.Accept-Encoding,
    policy
)

if acceptable is not empty:
    chosen = selectPreferred(acceptable, policy)
    return response(
        status=200,
        contentType=chosen.mediaType,
        contentLanguage=chosen.language,
        contentEncoding=chosen.coding,
        vary=chosen.selectionInputs,
        body=chosen.data
    )

if policy.allowDefaultRepresentation:
    chosen = chooseDefault(available, policy)
    if chosen is compatible with mandatory constraints:
        return response(status=200, metadata=chosen.metadata, body=chosen.data)

return response(
    status=406,
    body=describeAvailableRepresentations(available)
)
```

Các hàm `applyNegotiationRules`, `selectPreferred`, `chooseDefault` là **hàm khái niệm**, không phải API có sẵn của HTTP hoặc Java. Nếu ứng dụng thực sự có thể fallback, cần xét riêng **ràng buộc bắt buộc** và khả năng client giải mã content coding; ví dụ không được cố gửi gzip cho client đã từ chối gzip và không có bộ giải mã thay thế.

### Khi có nhiều chiều thương lượng

Giả sử server có:

| Biến thể | Media type | Ngôn ngữ | Cách mã hóa có thể dùng |
| --- | --- | --- | --- |
| A | JSON | `vi` | `identity`, `gzip` |
| B | HTML | `en` | `identity` |
| C | HTML | `vi` | `identity`, `br` |

Client gửi:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/xml
Accept-Language: ja
Accept-Encoding: gzip
```

Server phải xét:

- **Media type:** không có XML.
- **Ngôn ngữ:** không có tiếng Nhật.
- **Nén:** gzip được chấp nhận; `identity` cũng được chấp nhận vì không bị loại.

Nếu server có chính sách nghiêm ngặt cho media type, `406` có thể xảy ra **dù phần nén vẫn có lựa chọn hợp lệ**. Nếu server cho fallback HTML/JSON, server có thể trả bản mặc định tương ứng và khai báo `Content-Type`, `Content-Language`, `Content-Encoding` chính xác.

**Không có công thức chuẩn “nhân các trọng số `q` của mọi header rồi lấy điểm cao nhất” áp dụng bắt buộc cho toàn HTTP.** Server cần chính sách lựa chọn nhất quán, công bố rõ và có kiểm thử.

## 8. Response `406` nên giúp client chọn được hướng xử lý

Một response `406` có ích cần trả lời được:

1. Vì sao không thể cung cấp biểu diễn được chấp nhận?
2. Server đang có những biểu diễn/định dạng/ngôn ngữ nào?
3. Client có thể **đổi request** hay **chọn URI khác** để tiếp tục không?

Ngữ nghĩa HTTP khuyến nghị server trả phần nội dung mô tả các **đặc điểm của biểu diễn hiện có** và **định danh tài nguyên tương ứng** (nếu có) để người dùng hoặc user agent có thể chọn một cách thay thế. Không có một cấu trúc JSON bắt buộc dùng chung cho mọi API.

Ví dụ minh họa cho API chỉ có JSON và HTML:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json
Cache-Control: no-store
Vary: Accept

{
  "type": "about:blank",
  "title": "Not Acceptable",
  "status": 406,
  "detail": "Endpoint không có biểu diễn XML.",
  "availableRepresentations": [
    {
      "mediaType": "application/json",
      "href": "/lessons/42?format=json"
    },
    {
      "mediaType": "text/html",
      "href": "/lessons/42?format=html"
    }
  ]
}
```

Trong **hệ thống giả định** này, các URI có query parameter `format` được định nghĩa để chọn định dạng tường minh. Trong ứng dụng thực, **chỉ trả URI nào thực sự tồn tại và được hỗ trợ**; nếu hệ thống chỉ hỗ trợ thương lượng qua `Accept`, API có thể mô tả media type để client thử lại mà không invent URL chuyển đổi.

### Vì sao response lỗi có thể dùng media type ngoài `Accept`?

Client yêu cầu:

```http
Accept: application/xml
```

Nhưng response `406` ở trên dùng:

```http
Content-Type: application/problem+json
```

Đây là **biểu diễn thông tin lỗi** để giải thích rằng server không thể đáp ứng yêu cầu với tài nguyên đích, không phải biểu diễn XML của bài học. Trong thiết kế API, có thể dùng định dạng lỗi thống nhất, dù `Accept` của request chỉ mong muốn XML.

Điều này có hệ quả thực tế: client **không được cố parse mọi response theo `Accept` mình đã gửi**, đặc biệt với response lỗi. Cần xem status trước, rồi đọc `Content-Type` thực tế; có thể cần xử lý body lỗi dưới dạng text, JSON hoặc body rỗng.

### Header khi lỗi

Một vài header hữu ích:

| Header | Vai trò trong response `406` |
| --- | --- |
| `Content-Type` | Mô tả **định dạng của body lỗi**, nếu có |
| `Vary` | Cho cache biết các request header ảnh hưởng đến việc chọn response/biến thể, nếu có dùng lại cache |
| `Cache-Control` | Quy định chính sách lưu trữ; ví dụ `no-store` khi nội dung lỗi không nên được lưu |
| `Content-Language` | Mô tả ngôn ngữ của body lỗi, nếu có |
| `Link` | Có thể chỉ tới tài liệu hoặc biểu diễn thay thế khi có URI thật và quan hệ liên kết phù hợp |

`406` **không thuộc nhóm status mặc nhiên được cache theo heuristic** giống một số status khác; nếu cần cache, phải tuân theo các quy tắc và metadata caching áp dụng. `Vary` không tự cho phép cache lưu response. Trong ví dụ, `Cache-Control: no-store` là lựa chọn minh họa để tránh lưu phản hồi lỗi, **không phải header bắt buộc cho mọi `406`**.

## 9. Cẩn thận với `Vary` và cache khi lựa chọn biểu diễn thất bại

Tình huống:

1. Client A gọi `GET /lessons/42` với `Accept: application/xml`.
2. Server có chính sách nghiêm ngặt, trả `406`.
3. Client B gọi **cùng URI** với `Accept: application/json`.
4. Server có JSON nên phải có khả năng trả `200 OK` với JSON.

Nếu cache dùng lại response `406` của A cho B mà không xét `Accept`, B sẽ nhận sai lỗi. Với response có thể được cache và sự lựa chọn phụ thuộc `Accept`, server cần cân nhắc:

```http
Vary: Accept
```

Nếu còn dùng ngôn ngữ và nén để chọn biểu diễn, `Vary` có thể bao gồm:

```http
Vary: Accept, Accept-Language, Accept-Encoding
```

Chỉ liệt kê các request header **thực sự ảnh hưởng đến lựa chọn**. Nếu response lỗi không được lưu nhờ `Cache-Control: no-store`, cache sẽ không tái sử dụng nó; dù vậy việc chọn `Vary` nhất quán cho các response phục vụ nhiều biến thể vẫn giúp rõ hành vi thiết kế.

**Không dùng `Content-Type` thay `Vary`:** `Content-Type` mô tả body server đã gửi, còn `Vary` mô tả những **request header** mà cache phải xét trước khi dùng lại một response.

## 10. Phân biệt `406` với các status dễ nhầm

| Status | Xảy ra khi nào? | Ví dụ |
| --- | --- | --- |
| **`406 Not Acceptable`** | Không có biểu diễn response phù hợp với thương lượng chủ động và server không cấp mặc định | Client đòi XML, server chỉ có JSON, strict policy |
| **`415 Unsupported Media Type`** | Request content có media type hoặc content coding mà server không hỗ trợ | `POST` gửi XML nhưng endpoint chỉ xử lý JSON |
| **`400 Bad Request`** | Request không hợp lệ ở cấp cú pháp/nội dung theo cách server xử lý | Khai báo JSON nhưng body JSON sai cú pháp |
| **`404 Not Found`** | Không tìm thấy tài nguyên đích theo URI | `GET /lessons/999999` không có bài học |
| **`405 Method Not Allowed`** | Method không được phép trên tài nguyên đích | `DELETE` tới endpoint chỉ hỗ trợ `GET` |
| **`300 Multiple Choices`** | Có nhiều khả năng biểu diễn/đích để bên nhận chọn theo thiết kế response | Server giới thiệu các đường dẫn lựa chọn thay thế |
| **`401 Unauthorized` / `403 Forbidden`** | Vấn đề xác thực/quyền truy cập | Client thiếu thông tin xác thực hoặc không được phép xem tài nguyên |
| **`503 Service Unavailable`** | Server tạm thời không thể phục vụ | Backend ngừng cung cấp dịch vụ do quá tải/bảo trì |

### Phân biệt quan trọng nhất: `406` và `415`

**`406` = phía nhận không được đáp ứng về **response**; `415` = phía server không chấp nhận media type hoặc content coding của **request body**.**

Ví dụ `406`:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/xml
```

Ví dụ `415`:

```http
POST /lessons HTTP/1.1
Host: learn.example.test
Content-Type: application/xml
Accept: application/json

<lesson><title>HTTP</title></lesson>
```

Nếu endpoint `POST` chỉ hỗ trợ JSON request body, `Content-Type: application/xml` là nguyên nhân `415`, **dù client yêu cầu JSON cho response**.

Ngoài ra, nếu request vừa có lỗi định dạng input, vừa có `Accept` không khớp, **thứ tự trả lỗi phụ thuộc pipeline và hợp đồng server**. Không nên suy status chỉ bằng cách kiểm tra duy nhất một header khi nhiều điều kiện đồng thời sai.

## 11. Client nên xử lý `406` như thế nào?

Một client triển khai vững nên:

1. **Kiểm tra status trước khi parse thành công.** Chỉ xử lý body thành công theo schema mong đợi khi status và media type phù hợp.
2. **Đọc `Content-Type` của response lỗi**, vì body `406` có thể là text, HTML, Problem Details JSON hoặc không có body.
3. **Đọc thông tin về các biến thể sẵn có**, nếu server công bố.
4. **Chỉ thử lại với `Accept` khác khi ứng dụng thực sự xử lý được định dạng đó.** Không chọn một kiểu dữ liệu không có parser chỉ để tránh lỗi.
5. **Không tự động lặp vô hạn** cùng một request `Accept` đã dẫn đến `406`; thay đổi nội dung yêu cầu hoặc báo người dùng cách lựa chọn khác.
6. **Ghi log đủ ngữ cảnh** (URI, method, `Accept`, status, `Content-Type`) để hỗ trợ chẩn đoán; tránh ghi dữ liệu nhạy cảm không cần thiết.

Ví dụ Java `HttpClient` đọc status và loại body phản hồi:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class ReadLesson {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://localhost:8080/lessons/42"))
            .header("Accept", "application/xml")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString()
        );

        int status = response.statusCode();
        String contentType = response.headers()
            .firstValue("Content-Type")
            .orElse("(không khai báo)");

        System.out.println("Status: " + status);
        System.out.println("Content-Type: " + contentType);

        if (status == 406) {
            System.out.println("Server không có biểu diễn đáp ứng yêu cầu.");
            System.out.println("Chi tiết: " + response.body());
        } else if (status >= 200 && status < 300) {
            System.out.println("Body thành công: " + response.body());
        } else {
            System.out.println("HTTP error: " + status);
        }
    }
}
```

Mã minh họa dùng endpoint **tự triển khai** tại `localhost`, không khẳng định endpoint đó đang hoạt động. `BodyHandlers.ofString()` chỉ lấy body dưới dạng chuỗi; mã thực tế cần parser tương ứng với `Content-Type`, xử lý charset, body nhị phân, nén và schema lỗi nếu có.

## 12. Thực hành với `curl`: tạo tình huống `406`

Các lệnh dưới đây áp dụng cho server thử nghiệm mà bạn tự triển khai ở `http://localhost:8080/lessons/42`. Để kiểm thử `406` có ý nghĩa, giả sử endpoint **có JSON/HTML nhưng không có XML**, đồng thời server được cấu hình **nghiêm ngặt về `Accept`**.

### Trường hợp 1: client yêu cầu XML không có sẵn

```bash
curl -i \
  -H 'Accept: application/xml' \
  http://localhost:8080/lessons/42
```

**Kỳ vọng theo chính sách giả định:** `406 Not Acceptable`. Kiểm tra body lỗi có giải thích media type hỗ trợ hay không.

### Trường hợp 2: client yêu cầu JSON có sẵn

```bash
curl -i \
  -H 'Accept: application/json' \
  http://localhost:8080/lessons/42
```

**Kỳ vọng:** nếu endpoint hoạt động bình thường, thường là `200 OK` với `Content-Type: application/json`. Cùng URI nhưng `Accept` khác dẫn tới kết quả khác.

### Trường hợp 3: loại JSON bằng `q=0`

```bash
curl -i \
  -H 'Accept: application/json;q=0, */*;q=1' \
  http://localhost:8080/lessons/42
```

Nếu endpoint có **HTML** như giả định, HTML vẫn được chấp nhận bởi wildcard nên server có thể trả HTML; **không nên tự động đoán `406` chỉ vì JSON bị loại**. Nếu endpoint chỉ có JSON và không fallback, kết quả `406` là hợp lý.

### Trường hợp 4: không gửi `Accept` hoặc chấp nhận mọi media type

```bash
curl -i \
  -H 'Accept: */*' \
  http://localhost:8080/lessons/42
```

Đây là request chấp nhận mọi media type. Dùng thêm `curl -v` nếu cần xác nhận các header client thực sự đã gửi. Nhiều phiên bản curl có thể tự gửi `Accept: */*` khi không được cấu hình khác.

### Trường hợp 5: thiếu bản dịch

```bash
curl -i \
  -H 'Accept-Language: ja' \
  http://localhost:8080/lessons/42
```

**Quan sát:** nếu server dùng fallback tiếng Việt, có thể nhận `200` và `Content-Language: vi`; nếu server nghiêm ngặt về ngôn ngữ, có thể nhận `406`. Kết quả đúng phụ thuộc **chính sách được công bố**, không có status bắt buộc cho mọi ứng dụng.

### Trường hợp 6: `identity` được chấp nhận

```bash
curl -i \
  -H 'Accept-Encoding: gzip' \
  http://localhost:8080/lessons/42
```

Nếu server không hỗ trợ gzip nhưng có thể gửi không nén, request không cần thất bại vì `identity` vẫn được chấp nhận mặc định. Không nên dự đoán `406` chỉ từ header này.

### Bảng kiểm thử đề xuất

| Test | Điều kiện server | Request đáng chú ý | Kỳ vọng |
| --- | --- | --- | --- |
| T1 | Chỉ JSON, chính sách strict | `Accept: application/xml` | `406` |
| T2 | Chỉ JSON, chính sách strict | `Accept: application/json` | Thành công với JSON |
| T3 | Chỉ JSON, chính sách strict | `Accept: application/json;q=0, */*;q=1` | `406` vì JSON bị loại |
| T4 | JSON và HTML | `Accept: text/html` | Có thể thành công với HTML |
| T5 | Chỉ JSON, có fallback | `Accept: application/xml` | Có thể thành công với JSON mặc định |
| T6 | Chỉ nội dung `vi`, fallback ngôn ngữ | `Accept-Language: ja` | Có thể `200`, `Content-Language: vi` |
| T7 | Không hỗ trợ Brotli, cho phép `identity` | `Accept-Encoding: br` | Có thể trả không nén; không `406` chỉ vì coding |
| T8 | Chỉ có identity, client loại identity | `Accept-Encoding: br;q=1, identity;q=0, *;q=0` | Có thể `406` nếu không có coding chấp nhận được |
| T9 | Endpoint chỉ nhận JSON input | `POST` có `Content-Type: application/xml` | `415`, không phải `406` vì request body |

Khi thử nghiệm, cần ghi lại **status, request `Accept*`, response `Content-Type`, `Content-Language`, `Content-Encoding`, `Vary` và body**. Nếu API nằm sau gateway/CDN, hãy kiểm tra chúng có thay đổi header hoặc biến thể trước khi đến client hay không.

## 13. Những hiểu nhầm phổ biến về `406`

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “`406` nghĩa là URI không tồn tại.” | URI có thể tồn tại; vấn đề là biểu diễn response không phù hợp và server không cấp mặc định |
| “Cứ gửi `Accept` lạ là bắt buộc `406`.” | Server có thể dùng biểu diễn mặc định theo chính sách |
| “`Accept: application/json` thì response lỗi cũng phải JSON.” | Phải đọc `Content-Type` thực tế; body lỗi có thể thuộc media type riêng |
| “`q=0` chỉ là ưu tiên thấp.” | `q=0` loại trừ mục khớp theo quy tắc thương lượng |
| “`*/*;q=1` ghi đè mọi `q=0` cụ thể.” | Media range cụ thể hơn quyết định trọng số áp dụng khi khớp `Accept` |
| “Không có `Accept-Language` nghĩa là chỉ nhận tiếng Anh.” | Header vắng mặt không khai báo hạn chế ngôn ngữ |
| “Không hỗ trợ gzip là phải trả `406`.” | Nếu `identity` còn chấp nhận, server có thể gửi không nén và không được `406` chỉ vì thiếu coding nén |
| “`415` và `406` đều là lỗi dữ liệu gửi lên.” | `415` thường nói về định dạng/coding của **request body**, `406` nói về **response representation** |
| “`406` không cần body.” | HTTP khuyến nghị thông tin các biểu diễn có sẵn/định danh liên quan khi phù hợp, giúp client chọn lại |
| “`Vary` chỉ dành cho response `200`.” | Response được chọn theo request header có thể cần `Vary` khi được cache, tùy khả năng lưu và dùng lại |
| “Một lần nhận `406` thì cứ retry y nguyên sẽ hết.” | Nếu điều kiện và chính sách không đổi, nên thay đổi sở thích hoặc xử lý lỗi thay vì retry vô hạn |

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Tài nguyên tồn tại và server chỉ có JSON. Client gửi `Accept: application/xml`. Hai điều kiện nào khiến `406` là phản hồi phù hợp?

**Câu 2.** Vì sao một web server có thể trả `200` với HTML trong cùng tình huống, còn API nghiêm ngặt trả `406`?

**Câu 3.** Với `Accept: application/json;q=0, */*;q=1`, server chỉ có JSON. JSON có được coi là chấp nhận không? Vì sao?

**Câu 4.** Server chỉ có bản tiếng Việt, client gửi `Accept-Language: ja`. Có bắt buộc trả `406` không?

**Câu 5.** Client gửi `Accept-Encoding: gzip` nhưng server không nén được. Khi nào server **không được** trả `406` chỉ vì lý do nén?

**Câu 6.** Nếu server gửi `406` với `Content-Type: application/problem+json` nhưng request là `Accept: application/xml`, client nên phân tích body thế nào?

**Câu 7.** Endpoint chỉ nhận JSON request body, client gửi XML nhưng `Accept: application/json`. Status nào mô tả vấn đề đầu vào? Vì sao đó không phải `406`?

**Câu 8.** `Vary: Accept` giúp tránh lỗi nào khi cùng URI có thể trả JSON hoặc HTML, hoặc trả `406` theo media type mong muốn?

**Câu 9.** Server có JSON và HTML. Client gửi `Accept: application/json;q=0, */*;q=1`. Có thể trả HTML không? Có cần `406` không?

**Câu 10.** Khi server trả `406`, body lỗi hữu ích có thể cung cấp thông tin gì để client chọn một request khác?

### Gợi ý trả lời

1. Không có biểu diễn nào được chấp nhận **và** chính sách server không cho bản mặc định.
2. Hợp đồng khác nhau: server fallback chấp nhận gửi mặc định; server strict yêu cầu khớp sở thích.
3. JSON bị loại do media range cụ thể `application/json;q=0`, không được wildcard ghi đè.
4. Không. Server có thể fallback tiếng Việt hoặc dùng `406` theo chính sách; với nội dung người dùng, fallback thường thân thiện hơn.
5. Khi `identity` còn chấp nhận, server có thể gửi không nén; không `406` chỉ vì không có gzip.
6. Đọc status rồi đọc `Content-Type` thực tế; nếu hiểu Problem Details JSON thì parse theo định dạng đó, không giả định body XML.
7. `415` vì media type của **request body** không được endpoint hỗ trợ.
8. Tránh cache trả nhầm biến thể hoặc lỗi `406` được tạo cho request có `Accept` khác.
9. Có thể trả HTML vì wildcard chấp nhận HTML; không có lý do `406` nếu chính sách và các chiều khác đều cho phép.
10. Lý do không đáp ứng được, các media type/ngôn ngữ/coding sẵn có và URI thay thế **thực sự tồn tại** nếu server hỗ trợ.

## Ghi nhớ

- **`406 Not Acceptable` = không có biểu diễn response phù hợp theo thương lượng chủ động và server không cung cấp bản mặc định.**
- **Chính sách server là một phần của quyết định**: cùng request có thể nhận `406` ở API nghiêm ngặt hoặc bản mặc định ở một ứng dụng có fallback.
- Phải đọc `Accept` với `q`, wildcard và **độ cụ thể**; một `q=0` cụ thể có thể loại trừ media type dù wildcard chấp nhận.
- `Accept-Language` là **sở thích**, không đảm bảo có bản dịch; `Accept-Encoding` có ngoại lệ `identity` cần xử lý đúng.
- **`406` liên quan response**, trong khi `415` thường là media type hoặc content coding của request không được hỗ trợ.
- Response `406` nên giúp client **hiểu lý do và biết cách chọn lại**; client đọc **status và `Content-Type` thực tế**, không parse theo giả định chỉ từ `Accept`.
- Khi có nhiều biến thể hoặc lỗi theo sở thích request, kiểm tra `Vary` và cache để không trả nhầm response.

Trong hành trình HTTP, hãy luôn nối **URI/method → request header thương lượng → biểu diễn server có → chính sách chọn/fallback → status + response metadata → body → cache**. Chỉ khi nhìn cả chuỗi đó, bạn mới xác định được vì sao server trả `406` và cách sửa yêu cầu cho đúng.
