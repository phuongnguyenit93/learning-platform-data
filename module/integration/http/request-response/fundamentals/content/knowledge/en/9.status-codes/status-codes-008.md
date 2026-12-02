# 400, 413, 414, 415 và 422: phân biệt lỗi đầu vào và nội dung

Khi một HTTP request không được chấp nhận, server có thể phản hồi bằng nhiều mã thuộc nhóm **`4xx (Client Error)`**. Năm mã rất dễ bị dùng lẫn là **`400 Bad Request`**, **`413 Content Too Large`**, **`414 URI Too Long`**, **`415 Unsupported Media Type`** và **`422 Unprocessable Content`**. Cả năm đều cho biết request hiện tại không được xử lý theo cách client mong muốn, nhưng **nguyên nhân và hướng sửa khác nhau**.

Ví dụ, cùng là gửi một request tạo đơn hàng: JSON **hỏng cú pháp** thường dẫn đến `400`; body **vượt giới hạn kích thước** phù hợp với `413`; URL có query string **quá dài** phù hợp với `414`; body dùng **media type không được hỗ trợ** phù hợp với `415`; JSON hợp lệ nhưng yêu cầu số lượng âm hoặc ngày bắt đầu sau ngày kết thúc có thể phù hợp với `422`.

Bài thuộc chương **Mã trạng thái** của mô-đun kiến thức nền tảng HTTP request–response. Khi chọn và phân tích status code, hãy quan sát đầy đủ **URL, method, request headers, request body, response headers, response body, phiên bản HTTP và kết nối**; đừng chỉ đọc nội dung JSON trong response lỗi.

> **Nguyên tắc:** Status code nên nói **phần nào của request cần được sửa**. `400` dành cho request không hợp lệ ở mức tổng quát/cú pháp; `413` xét **kích thước nội dung request**; `414` xét **độ dài URI**; `415` xét **định dạng nội dung gửi đến**; `422` xét **chỉ dẫn trong nội dung đã hiểu được nhưng không thể thực hiện**.

## 1. Nhìn tổng thể: năm lỗi nằm ở đâu trong request?

Xem một HTTP/1.1 request mẫu:

```http
POST /api/orders?source=website HTTP/1.1
Host: api.example.test
Content-Type: application/json; charset=utf-8
Accept: application/json
Content-Length: 44

{"productId":42,"quantity":2,"coupon":"NEW"}
```

Các lớp cần đọc:

| Phần của request | Ví dụ | Dạng lỗi liên quan |
|---|---|---|
| **Request line / URI** | `POST /api/orders?source=website HTTP/1.1` | URI quá dài có thể dẫn đến **`414`**; cú pháp request line không hợp lệ có thể dẫn đến **`400`** |
| **Headers mô tả body** | `Content-Type: application/json` | Media type không được hỗ trợ có thể dẫn đến **`415`** |
| **Content coding** | `Content-Encoding: gzip` nếu có | Content coding mà server không hỗ trợ có thể dẫn đến **`415`** |
| **Độ lớn body** | `Content-Length` và số byte thực nhận | Vượt giới hạn server chấp nhận có thể dẫn đến **`413`** |
| **Cú pháp body** | JSON có dấu ngoặc, dấu phẩy, kiểu chuỗi đúng | Body hỏng cú pháp có thể dẫn đến **`400`** |
| **Ý nghĩa/chỉ dẫn trong body** | `quantity: 2`, các quy tắc ngày tháng | Cú pháp đúng nhưng chỉ dẫn không xử lý được có thể dẫn đến **`422`** |

Tóm tắt ngắn:

| Mã | Tên chuẩn hiện hành | Câu hỏi để nhận diện | Hành động client thường cần |
|---|---|---|---|
| **`400`** | Bad Request | Request có sai cú pháp, framing hoặc cấu trúc khiến server không thể/không muốn xử lý không? | Sửa request theo thông tin lỗi |
| **`413`** | Content Too Large | Nội dung gửi lên có lớn hơn giới hạn server cho phép không? | Giảm kích thước, chia nhỏ khi API hỗ trợ |
| **`414`** | URI Too Long | URI đích/request-target có dài quá giới hạn server không? | Rút ngắn URL/query hoặc thiết kế endpoint khác |
| **`415`** | Unsupported Media Type | Media type hoặc content coding của nội dung gửi lên có được hỗ trợ không? | Chỉnh `Content-Type`/encoding và cách serialize |
| **`422`** | Unprocessable Content | Nội dung có media type đã hiểu, cú pháp hợp lệ, nhưng chỉ dẫn bên trong không thể xử lý không? | Sửa dữ liệu hoặc điều kiện nghiệp vụ được báo |

Tên `413 Content Too Large` và `422 Unprocessable Content` là cách gọi trong **RFC 9110**. Một số tài liệu, framework hoặc reason phrase cũ vẫn dùng `413 Payload Too Large` và `422 Unprocessable Entity`; mã số và ý nghĩa chuẩn là phần cần dựa vào khi viết client.

## 2. `400 Bad Request`: request không hợp lệ ở mức cú pháp hoặc cấu trúc

`400 Bad Request` cho biết server **không thể hoặc không muốn xử lý** request vì nhận thấy vấn đề được coi là lỗi client. Theo HTTP Semantics, ví dụ gồm **cú pháp request không hợp lệ, framing thông điệp không hợp lệ hoặc định tuyến request dễ gây hiểu nhầm**.

Trong ứng dụng API, `400` cũng thường được dùng khi server không phân tích được body JSON hoặc request parameters theo hợp đồng. Tuy nhiên, `400` là mã **khá tổng quát**; nếu vấn đề cụ thể là kích thước, độ dài URI hay media type, thường có mã chuyên biệt rõ hơn.

### Ví dụ 1: JSON sai cú pháp

Client gửi body JSON thiếu dấu phẩy:

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"productId":42 "quantity":2}
```

Phần `{"productId":42 "quantity":2}` **không phải JSON hợp lệ**. Server có thể trả:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/malformed-json",
  "title": "Malformed JSON",
  "status": 400,
  "detail": "Thiếu dấu phân cách giữa các thuộc tính JSON."
}
```

Client phải **sửa cách serialize** body, chẳng hạn dùng một JSON serializer thay vì nối chuỗi JSON thủ công. Việc gửi lại **nguyên request lỗi** không giải quyết được nguyên nhân.

### Ví dụ 2: Request có framing không hợp lệ

Với HTTP/1.1, framing xác định ranh giới thông điệp và body. Các tổ hợp header không nhất quán hoặc request line hỏng có thể bị server **từ chối bằng `400`**, đồng thời đóng kết nối nếu cần bảo đảm an toàn. Không phải mọi lỗi framing đều tạo được response `400`: khi server không thể phân tích đủ thông điệp hoặc kết nối đã hỏng, client có thể **không nhận được HTTP status nào**.

Trong HTTP/2 và HTTP/3, framing nằm trong các frame và stream của giao thức; một lỗi ở tầng giao thức có thể dẫn đến stream reset hoặc connection error **mà không có `400`**. Do đó, không nên quy mọi lỗi truyền tải thành `400`.

### `400` có bắt buộc cho mọi dữ liệu nghiệp vụ sai không?

Không. Nhiều API dùng `400` cho cả lỗi dữ liệu hợp lệ về cú pháp nhưng thiếu hoặc sai trường; những API khác chọn `422` để phân biệt mức độ “đã hiểu cú pháp nhưng không thực hiện được chỉ dẫn”. **HTTP không quy định một phép ánh xạ duy nhất cho mọi quy tắc validation của từng ứng dụng**. Điều quan trọng là API phải mô tả nhất quán cách phân loại và không để client đoán sai nguồn lỗi.

## 3. `413 Content Too Large`: nội dung request vượt giới hạn

`413` nghĩa là server từ chối xử lý vì **request content lớn hơn mức server sẵn sàng hoặc có khả năng xử lý**. Vấn đề chính là **kích thước nội dung gửi lên**, không phải số ký tự của URL và cũng không nhất thiết là tính hợp lệ của JSON.

Ví dụ server cho phép upload tối đa **10 MiB** nhưng client gửi tệp **25 MiB**:

```http
POST /api/uploads HTTP/1.1
Host: files.example.test
Content-Type: application/octet-stream
Content-Length: 26214400

[25 MiB dữ liệu nhị phân — lược bỏ trong ví dụ]
```

Server có thể phản hồi:

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://files.example.test/problems/upload-too-large",
  "title": "Upload exceeds the allowed size",
  "status": 413,
  "detail": "Giới hạn mỗi tệp là 10 MiB.",
  "maxBytes": 10485760
}
```

`maxBytes` là một **trường mở rộng do API minh họa quy định**, không phải field bắt buộc của HTTP hoặc RFC 9457. Thực tế các giới hạn có thể áp dụng cho **toàn bộ request content**, từng tệp trong multipart, dữ liệu sau giải nén hoặc một tổ hợp các tiêu chí theo cấu hình hệ thống; client cần đọc **hợp đồng endpoint** thay vì giả định chỉ có một giới hạn.

### Server phát hiện quá lớn ở thời điểm nào?

- Nếu nhận được `Content-Length` và giới hạn được kiểm tra sớm, server có thể phát hiện ngay từ headers.
- Với request truyền theo luồng hoặc khi không biết độ dài trước, server có thể phải **đọc một phần nội dung** rồi mới biết đã vượt ngưỡng.
- Server có thể **đóng kết nối** hoặc dừng đọc dữ liệu tiếp nhằm tránh tiêu tốn tài nguyên; việc đóng kết nối là khả năng được HTTP cho phép trong tình huống này, không phải lúc nào cũng bắt buộc.

Một request HTTP/1.1 có `Expect: 100-continue` có thể giúp giảm việc upload body không cần thiết:

```http
POST /api/uploads HTTP/1.1
Host: files.example.test
Content-Length: 26214400
Content-Type: application/octet-stream
Expect: 100-continue

```

Nếu đã biết quá giới hạn, server có thể trả **response cuối `413` ngay**, thay vì gửi `100 Continue`. Tuy nhiên, client có thể bắt đầu gửi body sau thời gian chờ, nên không được coi `Expect` là cam kết chắc chắn rằng **chưa truyền byte nào**.

### Có nên retry sau `413`?

**Không retry mù quáng cùng một body quá lớn.** Nếu giới hạn mang tính tạm thời, server **nên** gửi `Retry-After` theo HTTP Semantics:

```http
HTTP/1.1 413 Content Too Large
Retry-After: 120
Content-Length: 0

```

`Retry-After: 120` là hướng dẫn chờ **120 giây** trước khi thử lại, **không bảo đảm** request không thay đổi sẽ thành công. Nếu giới hạn cố định, cần giảm kích thước, nén theo cơ chế được server hỗ trợ, hoặc dùng **upload nhiều phần/chunked upload theo hợp đồng ứng dụng**. Chỉ chia body thành nhiều request nếu API thiết kế rõ việc ghép các phần; **HTTP transfer coding `chunked` tự nó không giúp vượt giới hạn nội dung**.

## 4. `414 URI Too Long`: địa chỉ đích dài quá mức

`414` xảy ra khi server từ chối phục vụ vì **request-target/URI dài hơn mức server sẵn sàng diễn giải**. Vấn đề nằm ở **đường dẫn, query string hoặc thành phần địa chỉ đích**, không phải kích thước body.

Ví dụ một ứng dụng nhét danh sách hàng nghìn ID vào query:

```http
GET /api/products?ids=1,2,3,4,5,...,99999 HTTP/1.1
Host: api.example.test

```

Đây là ví dụ viết tắt; khi URI thực tế vượt giới hạn của server/proxy, có thể nhận:

```http
HTTP/1.1 414 URI Too Long
Content-Type: application/problem+json

{"title":"URI too long","status":414,"detail":"Query vượt giới hạn cho phép."}
```

Không có **một số byte tối đa của URL áp dụng cho tất cả server/client** được `414` ấn định. Giới hạn thực tế có thể đến từ browser, reverse proxy, CDN, gateway, ứng dụng hoặc máy chủ HTTP.

### Những nguyên nhân dễ gặp

1. Ghép quá nhiều tham số tìm kiếm hoặc bộ lọc vào `GET` query.
2. Đưa dữ liệu JSON dài vào URL thay vì body khi API thiết kế cho dữ liệu đó.
3. Một lỗi redirect khiến URI đích tự nối thêm chuỗi qua nhiều lượt, ví dụ liên tục thêm tham số `next`.
4. URI bị tạo sai vì lặp prefix/path hoặc encode sai.

Giải pháp tùy hợp đồng API: rút gọn bộ lọc, dùng ID tham chiếu đến tập điều kiện đã lưu, chia yêu cầu hoặc thiết kế một endpoint **`POST` tìm kiếm với JSON body** nếu cần payload phức tạp. Chuyển từ `GET` sang `POST` **thay đổi ngữ nghĩa method, cache và tính an toàn của request**; không nên chỉ đổi method trên client khi server không có endpoint tương ứng.

### Phân biệt `414` với `413` và `431`

| Vấn đề | Mã nên cân nhắc | Ví dụ |
|---|---|---|
| **URI đích quá dài** | **`414 URI Too Long`** | `/search?q=...` có query quá dài |
| **Request content quá lớn** | **`413 Content Too Large`** | Body upload tệp 25 MiB khi giới hạn 10 MiB |
| **Request header fields quá lớn** | **`431 Request Header Fields Too Large`** | Cookie/header token lớn vượt giới hạn |

Một request có thể đồng thời có query dài và body lớn; server/proxy có thể từ chối sớm tại lớp nó kiểm tra trước. Không có quy tắc chung rằng mọi server luôn kiểm tra `414` trước `413`.

**Lưu ý cache:** `414` là một trong các status có thể được cache theo **heuristic freshness** khi quy tắc HTTP caching cho phép, dù nhiều phản hồi lỗi thực tế có cấu hình không lưu. Khi thay đổi giới hạn URL hoặc thiết kế lại endpoint, hãy xét đến cache/proxy nếu response `414` được lưu.

## 5. `415 Unsupported Media Type`: định dạng nội dung không được hỗ trợ

`415` chỉ ra server từ chối vì **nội dung request** có định dạng hoặc mã hóa không được hỗ trợ cho tài nguyên/phương thức đó. Nguyên nhân thường được xác định qua `Content-Type` hoặc `Content-Encoding`, đôi khi qua kiểm tra trực tiếp dữ liệu.

### Ví dụ 1: API chỉ nhận JSON nhưng client gửi văn bản thuần

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: text/plain

productId=42&quantity=2
```

Nếu endpoint yêu cầu `application/json` và không hỗ trợ `text/plain`, server có thể trả:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json
Cache-Control: no-store

{
  "title": "Unsupported Media Type",
  "status": 415,
  "detail": "Endpoint này yêu cầu Content-Type: application/json."
}
```

Client cần sửa **cả header lẫn dữ liệu thực gửi**, không chỉ gắn nhãn `application/json` cho nội dung vẫn ở dạng `productId=42&quantity=2`.

Request đúng ví dụ:

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"productId":42,"quantity":2}
```

### Ví dụ 2: JSON hợp lệ nhưng content coding không được hỗ trợ

`Content-Type` mô tả **media type**, còn `Content-Encoding` mô tả **các phép mã hóa nội dung** đã được áp dụng:

```http
POST /api/imports HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Encoding: br

[body JSON đã được nén bằng Brotli — lược bỏ]
```

Nếu server chỉ hỗ trợ request content chưa nén hoặc `gzip`, nó có thể dùng `415` vì **content coding `br` không được hỗ trợ**, dù media type `application/json` là đúng. Theo HTTP Semantics, nếu nguyên nhân `415` là **unsupported content coding**, server **nên** kèm response header `Accept-Encoding` để chỉ ra các content coding nó chấp nhận cho request, nếu thích hợp.

### `415` khác `406 Not Acceptable`

Hai header trong request rất dễ nhầm:

| Header request | Nói về | Ví dụ và lỗi có thể gặp |
|---|---|---|
| **`Content-Type`** | **Body client gửi lên** có media type gì? | `text/plain` gửi tới endpoint chỉ nhận JSON → có thể **`415`** |
| **`Content-Encoding`** | Body đã được content-code như thế nào? | Server không giải mã được content coding → có thể **`415`** |
| **`Accept`** | Client **muốn nhận response** thuộc media type nào? | Chỉ chấp nhận `application/xml` trong khi server không có biểu diễn phù hợp → có thể **`406`** |
| **`Accept-Encoding`** | Client **chấp nhận response content coding** nào? | Liên quan đàm phán content coding response, không tự xác định `415` của request |

Nói cách khác: **`415` nhìn vào phía client gửi đến**, còn **`406` nhìn vào biểu diễn mà client muốn server trả lại**. Cả hai đều liên quan *content negotiation* nhưng không thay thế nhau.

### Thiếu `Content-Type` có tự động là `415`?

Không phải mọi request thiếu `Content-Type` đều sai. Một `GET` thường không mang body và không cần `Content-Type`. Với `POST` có body, API có thể yêu cầu media type rõ ràng; khi không thể xác định hoặc không chấp nhận media type, `415` có thể phù hợp. Cần xem **quy ước endpoint, nội dung thực tế và khả năng hỗ trợ của server**.

## 6. `422 Unprocessable Content`: cú pháp đúng nhưng chỉ dẫn không thực hiện được

`422` chỉ ra rằng server **hiểu media type của request content**, và **cú pháp của content là đúng**, nhưng vẫn **không thể xử lý các chỉ dẫn được chứa trong content**. Ví dụ điển hình là dữ liệu có cấu trúc hợp lệ nhưng vi phạm ràng buộc nghiệp vụ khiến thao tác được yêu cầu không thể thực hiện.

### Ví dụ: JSON hợp lệ, nhưng số lượng không hợp lệ

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/problem+json

{"productId":42,"quantity":-3}
```

Body trên **là JSON hợp lệ**: server parse được và hiểu thuộc tính `quantity`. Tuy nhiên, API quy định số lượng sản phẩm phải dương; tạo một đơn hàng có số lượng `-3` không thể thực hiện theo quy tắc nghiệp vụ. Server có thể phản hồi:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-order",
  "title": "Unprocessable Content",
  "status": 422,
  "detail": "Không thể tạo đơn hàng với dữ liệu được cung cấp.",
  "errors": [
    {"field":"quantity","message":"Số lượng phải lớn hơn 0."}
  ]
}
```

`errors` và cấu trúc `field`/`message` là **các trường mở rộng do API minh họa lựa chọn**, không phải mẫu bắt buộc của mã `422`. Một API nên công bố hợp đồng để client biết cách hiển thị lỗi từng trường.

### Thêm ví dụ về lỗi nội dung

| Request content có cú pháp hợp lệ | Lý do không xử lý được | Mã có thể phù hợp |
|---|---|---|
| `{"startDate":"2026-12-31","endDate":"2026-01-01"}` | Khoảng ngày bị đảo ngược | `422` |
| `{"quantity":0}` | Nghiệp vụ yêu cầu số lượng lớn hơn 0 | `422` |
| `{"email":"khong-phai-email"}` | Định dạng giá trị trường không đạt quy tắc ứng dụng | `422` hoặc `400` theo hợp đồng validation |
| `{"currency":"XYZ"}` | Mã tiền tệ không được nghiệp vụ chấp nhận | `422` nếu content hợp lệ về cú pháp và media type |

**`422` không phải lựa chọn bắt buộc cho mọi lỗi validation.** Nhiều framework/API trả `400` cho trường thiếu hoặc sai giá trị; những API khác dùng `422` để nêu rõ **request content đã parse được nhưng không thể xử lý**. Sự phân biệt mang tính thiết kế API, cần nhất quán và được tài liệu hóa.

### `422` khác `409 Conflict` và `412 Precondition Failed`

Không nên gom mọi lỗi nghiệp vụ vào `422`:

- **`409 Conflict`:** Request xung đột với **trạng thái hiện tại của tài nguyên**, ví dụ tên tài nguyên đã có hoặc hai thao tác tranh chấp cùng trạng thái, theo cách API lựa chọn mô tả.
- **`412 Precondition Failed`:** Tiền điều kiện HTTP do client gửi không được thỏa mãn, chẳng hạn `If-Match: "revision-2"` khi tài nguyên đã sang revision 3.
- **`422 Unprocessable Content`:** Server hiểu media type và cú pháp của **request content**, nhưng **chỉ dẫn trong content không thể thực hiện**.

Ví dụ `PUT /profiles/7` gửi `If-Match` cũ thì `412` mô tả chính xác hơn một lỗi validation chung. Nếu body chứa `{"age":-10}` và không có xung đột trạng thái, `422` có thể là lựa chọn rõ ràng.

## 7. Quy trình xác định mã phù hợp

Khi server nhận request, nó có thể kiểm tra nhiều lớp. Dưới đây là **sơ đồ quyết định để học**, không phải yêu cầu bắt buộc rằng mọi server phải kiểm tra các điều kiện theo đúng thứ tự này:

```mermaid
flowchart TD
    A[Nhận HTTP request] --> B{Request hoặc cú pháp thông điệp không hợp lệ?}
    B -->|Có| C[400 Bad Request]
    B -->|Không| D{URI dài vượt giới hạn?}
    D -->|Có| E[414 URI Too Long]
    D -->|Không| F{Request content quá lớn?}
    F -->|Có| G[413 Content Too Large]
    F -->|Không| H{Media type hoặc content coding không hỗ trợ?}
    H -->|Có| I[415 Unsupported Media Type]
    H -->|Không| J{Cú pháp content hợp lệ?}
    J -->|Không| C
    J -->|Có| K{Chỉ dẫn trong content không thể xử lý?}
    K -->|Có| L[422 Unprocessable Content]
    K -->|Không| M[Xét tiếp method, quyền, trạng thái tài nguyên và kết quả]
```

Trong thực tế, request có thể có **nhiều vấn đề cùng lúc**. Chẳng hạn một body vừa rất lớn vừa không phải JSON, gateway có thể phát hiện kích thước và trả `413` trước khi ứng dụng xem media type; ứng dụng khác kiểm tra `Content-Type` trước và trả `415`. Mã HTTP thực tế phản ánh **vấn đề khiến request bị từ chối theo quyết định của server**, không chứng minh request không còn lỗi khác.

### Đặt năm request cạnh nhau

Giả sử endpoint `POST /api/orders` yêu cầu JSON, giới hạn body 1 MiB và URI dưới giới hạn của hệ thống:

| Request minh họa | Lỗi chính | Mã mong đợi theo hợp đồng ví dụ |
|---|---|---|
| `Content-Type: application/json`, body `{"sku":"A" "quantity":2}` | Thiếu dấu phẩy JSON | **`400`** |
| `Content-Type: application/json`, body hợp lệ nhưng dài 3 MiB | Content quá giới hạn 1 MiB | **`413`** |
| `POST /api/orders?tracking=<chuỗi cực dài>` | URI vượt giới hạn | **`414`** |
| `Content-Type: text/plain`, body `sku=A;quantity=2` | Media type không hỗ trợ | **`415`** |
| `Content-Type: application/json`, body `{"sku":"A","quantity":-2}` | Chỉ dẫn không thỏa nghiệp vụ | **`422`** |

Mỗi hàng giả định **chỉ có một nguyên nhân nổi bật** và endpoint áp dụng cách phân loại đã mô tả. Không có bảo đảm chung rằng mọi API sẽ dùng đúng những mã này cho mọi dữ liệu mẫu.

## 8. Request line, headers, body và phiên bản HTTP

Để debug mã lỗi, cần phân biệt phần nào của giao thức mang dữ liệu:

```http
POST /api/orders?campaign=spring HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Encoding: identity
Accept: application/json

{"productId":42,"quantity":2}
```

Trong **HTTP/1.1**, request line chứa method và request-target; headers nằm trước dòng trống; phần sau là body. `Content-Length` khi có phải nhất quán với framing thực tế. HTTP/1.1 còn có transfer coding `chunked` để truyền nội dung khi không xác định trước độ dài. **`chunked` là framing của truyền tải**, không biến một body quá giới hạn thành nội dung được server chấp nhận.

Trong **HTTP/2 và HTTP/3**:

- Method và URI được biểu diễn qua các pseudo-headers như `:method`, `:scheme`, `:authority`, `:path`; không có request line dạng văn bản như HTTP/1.1.
- Nội dung truyền trong các frame/stream của giao thức; không dùng transfer coding `chunked` của HTTP/1.1.
- Mã trạng thái response được biểu diễn bằng `:status`, ví dụ giá trị `415`, thay vì nguyên văn `HTTP/1.1 415 Unsupported Media Type`.
- **Ngữ nghĩa `400`, `413`, `414`, `415`, `422` vẫn được giữ**. Một số lỗi framing/header của HTTP/2/3 có thể là **lỗi stream hoặc connection** mà không có HTTP response.

Đường truyền còn có thể đi qua **CDN, reverse proxy, API gateway và ứng dụng**. Gateway có thể từ chối URL quá dài hoặc body quá lớn trước khi request chạm đến ứng dụng. Vì vậy khi debug, cần biết **thành phần nào thực sự phát response**.

### Content negotiation: nhìn cả chiều gửi và chiều nhận

Client có thể gửi:

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/xml

{"productId":42,"quantity":2}
```

Nếu server nhận JSON nhưng không có biểu diễn XML cho response, vấn đề có thể là **`406 Not Acceptable`**, tùy chính sách content negotiation của server. **Không suy ra `415` chỉ vì `Accept` yêu cầu một media type server không cung cấp**. `415` liên quan đến **format/content coding request gửi lên**; `406` liên quan đến **format response client muốn nhận**.

## 9. Thiết kế response lỗi dễ xử lý với Problem Details

Chỉ trả mã trạng thái là đúng về mặt tối thiểu trong nhiều tình huống, nhưng API thường hữu ích hơn khi kèm **thông tin lỗi có cấu trúc**. RFC 9457 định nghĩa media type **`application/problem+json`**, giúp client phân biệt các loại vấn đề và giải thích cho người dùng.

Ví dụ trả lỗi `422`:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-order",
  "title": "Order data cannot be processed",
  "status": 422,
  "detail": "Dữ liệu đơn hàng không thỏa quy tắc nghiệp vụ.",
  "instance": "/api/orders/requests/req-8f2",
  "errors": [
    {"field": "quantity", "code": "MUST_BE_POSITIVE"}
  ]
}
```

Các thành phần:

| Field | Ý nghĩa |
|---|---|
| `type` | URI nhận diện **loại vấn đề**; nếu ứng dụng dùng trang tài liệu, URI đó có thể dẫn đến mô tả cách xử lý |
| `title` | Tiêu đề ngắn, tương đối ổn định cho loại vấn đề |
| `status` | Mã HTTP mô tả vấn đề; nên nhất quán với status code trên response |
| `detail` | Diễn giải trường hợp cụ thể cho người đọc |
| `instance` | URI tham chiếu đến **lần xảy ra vấn đề**, nếu API cung cấp |
| `errors` | Trường **mở rộng tùy API**, ví dụ danh sách lỗi validation |

**Không bắt buộc mọi response `400`–`422` phải dùng Problem Details.** API có thể dùng một format lỗi khác theo hợp đồng. Nếu dùng Problem Details, tránh rò rỉ thông tin nhạy cảm như token, stack trace, đường dẫn hệ thống, thông tin tài khoản không được phép tiết lộ hoặc nội dung file upload.

### Ví dụ thông điệp hữu ích theo từng mã

| Mã | Nội dung lỗi nên nêu | Hành động người dùng/client có thể thực hiện |
|---|---|---|
| `400` | Vị trí hoặc nguyên nhân request không hợp lệ, nếu có thể công bố an toàn | Sửa cú pháp JSON/parameter/header |
| `413` | Giới hạn kích thước và cách upload được hỗ trợ | Giảm dung lượng hoặc chọn cơ chế upload phù hợp |
| `414` | Phần URI vượt giới hạn, nếu có thể nêu | Rút ngắn query hoặc dùng endpoint có body |
| `415` | Danh sách request media types/content codings được hỗ trợ | Gửi lại đúng định dạng và encoding |
| `422` | Các trường/chỉ dẫn không thỏa điều kiện nghiệp vụ | Sửa giá trị, quy tắc ngày tháng hoặc dữ liệu |

## 10. Viết client xử lý từng lỗi theo nguyên nhân

Với browser `fetch()`, **nhận HTTP `4xx` không tự khiến Promise bị reject**. Code nên kiểm tra `response.ok` hoặc `response.status`, rồi xử lý lỗi cụ thể. Promise thường reject khi không thể nhận response có thể sử dụng được, chẳng hạn sự cố mạng hoặc chính sách CORS.

```js
async function createOrder(order) {
  let response;

  try {
    response = await fetch('/api/orders', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'application/problem+json, application/json'
      },
      body: JSON.stringify(order)
    });
  } catch (networkError) {
    throw new Error('Không nhận được HTTP response: ' + networkError.message);
  }

  const contentType = response.headers.get('Content-Type') || '';
  let details = null;

  // API ví dụ có thể trả JSON lỗi, nhưng vẫn cho phép body rỗng.
  if (contentType.includes('json')) {
    const raw = await response.text();
    if (raw) {
      try {
        details = JSON.parse(raw);
      } catch {
        details = { detail: 'Response lỗi không có JSON hợp lệ.' };
      }
    }
  }

  if (response.ok) {
    // 201 thường có body, nhưng không bắt buộc;
    // ví dụ này trả metadata để ứng dụng xử lý tiếp.
    return { status: response.status, details };
  }

  const reason = details?.detail || details?.title || 'Yêu cầu thất bại';

  switch (response.status) {
    case 400:
      throw new Error('Kiểm tra cú pháp request: ' + reason);
    case 413:
      throw new Error('Nội dung vượt giới hạn: ' + reason);
    case 414:
      throw new Error('URI quá dài: ' + reason);
    case 415:
      throw new Error('Định dạng nội dung không được hỗ trợ: ' + reason);
    case 422:
      // Có thể lấy details.errors để hiển thị lỗi cho từng trường.
      return { status: 422, validationErrors: details?.errors || [], reason };
    default:
      throw new Error('HTTP ' + response.status + ': ' + reason);
  }
}
```

Đây là **ví dụ minh họa phân nhánh status**, chưa phải client library hoàn chỉnh: nó không xử lý mọi kiểu body thành công, charset/media type đặc biệt, retry, xác thực và chính sách báo lỗi. Trong production, hãy căn theo **schema response của API**, tránh suy đoán toàn bộ JSON response đều có `detail` hoặc `errors`.

### Vì sao không retry cùng request khi nhận `4xx`?

Thông thường các mã đang xét báo **vấn đề cần sửa trên request**:

- Với `400`, sửa cú pháp hoặc thành phần request.
- Với `413`, giảm kích thước hoặc chờ theo `Retry-After` **nếu lỗi tạm thời và server có hướng dẫn**.
- Với `414`, rút ngắn URI hoặc thay đổi cách biểu diễn yêu cầu theo API.
- Với `415`, thay đổi serialization/media type/content coding.
- Với `422`, sửa chỉ dẫn/dữ liệu nghiệp vụ.

Retry lặp lại nguyên request thường chỉ gây thêm tải. Với method có tác dụng phụ như `POST`, càng phải cân nhắc khả năng server đã thực hiện một phần công việc trước khi lỗi hoặc mất kết nối; không tự động retry mù quáng khi **không nhận được response**.

## 11. Trách nhiệm phía server: validate đúng lớp và công bố giới hạn

Một server/API có thể chia việc kiểm tra thành nhiều lớp:

1. **Gateway và HTTP parser:** Kiểm tra cú pháp HTTP, URI, framing/header. Một request không hợp lệ có thể bị từ chối trước khi vào ứng dụng.
2. **Giới hạn tài nguyên:** Giới hạn URI, headers và request content; cần phân biệt `414`, `431` và `413`.
3. **Định dạng nội dung:** Kiểm tra `Content-Type`, `Content-Encoding` và khả năng decode; khi không hỗ trợ có thể trả `415`.
4. **Parsing:** Chuyển bytes thành JSON/XML/form theo format được hỗ trợ; cú pháp hỏng có thể trả `400`.
5. **Validation nghiệp vụ:** Kiểm tra các chỉ dẫn trong nội dung đã hiểu; nếu không thể thực hiện có thể dùng `422` hoặc mã khác phù hợp.
6. **Trạng thái tài nguyên, quyền và tiền điều kiện:** Còn phải kiểm tra `401`/`403`, `404`, `409`, `412` và các mã khác khi phù hợp.

Những bước trên là **mô hình để chọn mã chính xác**, không phải thứ tự xử lý bắt buộc. Server có thể ngừng sớm ngay khi phát hiện vấn đề và cần tránh đọc vô hạn body chỉ để tìm thêm lỗi.

### Đừng nhầm lỗi client với lỗi server

Nếu backend lỗi vì bug hoặc dịch vụ phụ thuộc gặp sự cố, **`500`, `502`, `503` hoặc `504`** có thể mô tả đúng hơn. Không nên trả `400` hoặc `422` chỉ để “mọi request lỗi đều thuộc `4xx`”. Ngược lại, một JSON không parse được thường không phải lỗi `500` nếu server đã xác định request malformed.

### Giới hạn và thông báo cần nhất quán

Nếu reverse proxy giới hạn body 5 MiB nhưng API mô tả 20 MiB, người dùng có thể nhận `413` ngay tại proxy và không thấy lỗi JSON do ứng dụng thiết kế. Hãy thống nhất giới hạn giữa các tầng, tài liệu hóa cho client, và cố gắng dùng response lỗi có cấu trúc nếu thành phần phía trước hỗ trợ.

Đối với `415`, hãy ghi rõ **media type request được hỗ trợ** và yêu cầu nén/encoding. Đối với `422`, mô tả quy tắc các trường quan trọng, mã lỗi ổn định và cách hiển thị lỗi; tránh dùng văn bản lỗi tự do làm giao thức duy nhất để client phân nhánh.

## 12. Thực hành với `curl` và Developer Tools

Các URL `example.test` là địa chỉ **minh họa**, cần thay bằng API thực tế và giới hạn tương ứng. Không phải server nào cũng trả đúng mã theo ví dụ nếu hợp đồng endpoint khác.

```bash
# 400: JSON sai cú pháp (thiếu dấu phẩy giữa hai trường).
curl -i https://api.example.test/api/orders \
  -H 'Content-Type: application/json' \
  --data '{"productId":42 "quantity":2}'

# 413: gửi file đủ lớn để vượt giới hạn endpoint (chuẩn bị large.bin).
curl -i https://files.example.test/api/uploads \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @large.bin

# 414: ví dụ URI có query dài; độ dài cụ thể để gây 414 tùy server.
curl -i 'https://api.example.test/api/search?q=chuoi-tim-kiem-rat-dai'

# 415: gửi text/plain vào endpoint chỉ hỗ trợ JSON.
curl -i https://api.example.test/api/orders \
  -H 'Content-Type: text/plain' \
  --data 'productId=42&quantity=2'

# 422: JSON hợp lệ, nhưng quantity không đạt quy tắc.
curl -i https://api.example.test/api/orders \
  -H 'Content-Type: application/json' \
  --data '{"productId":42,"quantity":-3}'
```

Chạy `curl -v` nếu cần quan sát request line, headers, kết nối, thông tin upload và response thực tế. Nếu API yêu cầu token, cần thêm xác thực phù hợp. Không ghi token thật vào tài liệu hoặc log chia sẻ.

### Khi dùng Network tab, hãy so sánh

| Quan sát | Câu hỏi cần đặt |
|---|---|
| **Request URL / Method** | URI có bị nối quá dài không? API có hỗ trợ method đó không? |
| **Request Headers** | `Content-Type`, `Content-Encoding`, `Accept` có được dùng đúng vai trò không? |
| **Request Payload** | Body thực tế dài bao nhiêu byte? JSON có cú pháp hợp lệ không? |
| **Status / Response** | Mã lỗi là `400`, `413`, `414`, `415` hay `422`? Có thông tin lỗi từng trường không? |
| **Server / proxy / timing** | Lỗi được trả từ gateway hay ứng dụng? Body upload đã được gửi hết chưa? |
| **Console / transport** | Có nhận HTTP response thật không, hay request thất bại do DNS, TLS, CORS hoặc ngắt kết nối? |

Đặc biệt, nếu browser báo **CORS error**, JavaScript có thể không đọc được body/status dù server đã phát một response ở tầng mạng. Không thể kết luận chắc server trả `400` hoặc `500` chỉ dựa trên lỗi `fetch()` trong console.

## 13. Các nhầm lẫn thường gặp

| Cách hiểu sai | Cách hiểu đúng |
|---|---|
| “`400` là mã dành cho mọi lỗi đầu vào.” | `400` tổng quát; `413`, `414`, `415` và `422` làm rõ các nguyên nhân riêng. |
| “JSON có `quantity: -1` luôn là `400`.” | Nếu **cú pháp JSON hợp lệ** nhưng nghiệp vụ không xử lý được, `422` có thể phù hợp; API có thể tài liệu hóa quy tắc dùng `400` khác. |
| “`413` là URL quá dài.” | `413` nói về **request content**; URI quá dài là `414`. |
| “`414` có giới hạn độ dài URL chung cho mọi browser.” | Giới hạn phụ thuộc server/client/proxy; HTTP không ấn định một độ dài duy nhất cho mọi môi trường. |
| “`415` nghĩa là server không xuất được JSON theo `Accept`.” | `415` nói về **nội dung client gửi lên**; phía response content negotiation thường liên quan `406`. |
| “Chỉ thay `Content-Type` thành JSON là sửa được `415`.” | Body cũng phải được **serialize đúng định dạng** mà header công bố. |
| “Body dùng `gzip` chắc chắn được server hỗ trợ.” | Content coding request có thể bị từ chối bằng `415` nếu không được hỗ trợ. |
| “`422` nghĩa là JSON có lỗi cú pháp.” | Cú pháp hỏng thường dẫn đến `400`; `422` đòi hỏi nội dung được hiểu về media type/cú pháp nhưng chỉ dẫn không xử lý được. |
| “`422` phải dùng cho mọi lỗi nghiệp vụ.” | Lỗi trạng thái tài nguyên có thể phù hợp `409`; tiền điều kiện HTTP không đạt có thể phù hợp `412`. |
| “Cứ gặp `413` là thử lại vô hạn.” | Thường phải **giảm kích thước**; chỉ retry có kiểm soát khi lỗi tạm thời và có cơ sở. |
| “Client upload lỗi nghĩa là chắc chắn server đã trả `413`.” | Lỗi mạng/TLS/CORS hoặc kết nối đóng trước response có thể khiến **không có status đọc được**. |

## 14. Tình huống tự kiểm tra

**Tình huống 1 — JSON hỏng.** Client gửi `Content-Type: application/json` với body `{"name":"An",}`. Server đã nhận body và phát hiện dấu phẩy thừa. Nên cân nhắc mã nào?

**Giải thích:** **`400 Bad Request`** vì body không có cú pháp JSON hợp lệ.

**Tình huống 2 — Giới hạn upload.** API chỉ cho phép 8 MiB; client gửi tệp 20 MiB qua endpoint upload. URI và media type đều hợp lệ. Mã nào phản ánh rõ nguyên nhân?

**Giải thích:** **`413 Content Too Large`**. Client cần giảm kích thước hoặc dùng cơ chế upload được API hỗ trợ.

**Tình huống 3 — Query chứa hàng chục nghìn ID.** Client gửi `GET /products?ids=...` với URI quá dài, body rỗng. Nên dùng `413` hay `414`?

**Giải thích:** **`414 URI Too Long`** vì chính URI là vấn đề, không phải request content.

**Tình huống 4 — Gửi XML vào API chỉ nhận JSON.** Client gửi body XML đúng cú pháp với `Content-Type: application/xml`, nhưng endpoint chỉ xử lý `application/json`. Chọn `400` hay `415`?

**Giải thích:** **`415 Unsupported Media Type`** phản ánh rõ media type của nội dung gửi lên không được hỗ trợ.

**Tình huống 5 — Nội dung JSON đã parse nhưng vi phạm quy tắc.** Client gửi `{"startDate":"2026-12-31","endDate":"2026-01-01"}`. Endpoint hiểu cả hai trường nhưng không cho phép khoảng ngày đảo ngược. Mã nên cân nhắc?

**Giải thích:** **`422 Unprocessable Content`** nếu API phân biệt validation nội dung đã hiểu với lỗi cú pháp.

**Tình huống 6 — Response mong nhận.** Client gửi JSON hợp lệ, thêm `Accept: application/xml`; server hỗ trợ request JSON nhưng chỉ trả JSON, không có bản XML thỏa thuận. Có phải `415`?

**Giải thích:** **Không nhất thiết.** Nếu không thể cung cấp response đúng `Accept` và server chọn báo lỗi, **`406 Not Acceptable`** phù hợp hơn. `415` liên quan format/content coding **request content**.

**Tình huống 7 — Cookie quá lớn.** URL chỉ vài ký tự, body rất nhỏ nhưng `Cookie` vượt giới hạn header. Nên chọn `413`, `414` hay `431`?

**Giải thích:** **`431 Request Header Fields Too Large`** là mã chuyên biệt cho request headers quá lớn.

**Tình huống 8 — Upload bị từ chối rất sớm.** Client gửi headers có `Expect: 100-continue` và `Content-Length` quá giới hạn. Server trả `413` trước khi client gửi hết body. Có bất thường không?

**Giải thích:** Không. Server có thể từ chối sớm vì kích thước; `100 Continue` không bắt buộc phải xuất hiện trước `413`.

**Tình huống 9 — Cùng lúc hai lỗi.** Request chứa JSON sai cú pháp và body vượt giới hạn. Server trả `413`. Có chứng minh JSON hợp lệ không?

**Giải thích:** Không. Server có thể kiểm tra kích thước trước và **không hề parse JSON**. Một status code không đồng nghĩa đã kiểm tra toàn bộ các lớp khác.

**Tình huống 10 — Không nhận HTTP status.** Một client `fetch` bị reject khi kết nối TLS thất bại trước khi gửi request. Có thể khẳng định response là `400`?

**Giải thích:** Không. Đây là lỗi thiết lập kết nối, có thể **không tồn tại HTTP response** nào.

## 15. Tóm tắt quyết định và cách gỡ lỗi

| Khi nhìn thấy… | Hãy kiểm tra trước tiên… | Thường cần sửa… |
|---|---|---|
| **`400`** | Cú pháp request, JSON, framing và tham số đầu vào | Cách tạo request đúng cấu trúc |
| **`413`** | Số byte nội dung, limit của proxy/server, chính sách upload | Kích thước body hoặc cách upload |
| **`414`** | URI, query string, lỗi nối URL/redirect | Độ dài request-target hoặc thiết kế endpoint |
| **`415`** | `Content-Type`, `Content-Encoding`, cách serialize | Định dạng nội dung gửi lên |
| **`422`** | Các chỉ dẫn trong nội dung đã parse, quy tắc dữ liệu | Giá trị trường và ràng buộc nghiệp vụ |

Khi phân tích một request bị từ chối, hãy đi theo thứ tự **method + URL → request headers → độ lớn/body → status code → response error details → tầng server phát lỗi**. Hãy dùng mã chuyên biệt khi nó mô tả rõ tình huống và ghi tài liệu nhất quán cho client. Cách này giúp tránh retry vô ích, cải thiện phản hồi lỗi và giữ đúng ngữ nghĩa giao tiếp client–server.

### Tài liệu tham khảo

- [RFC 9110 — `400 Bad Request](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.1): cú pháp request, framing và các vấn đề khiến server từ chối.
- [RFC 9110 — `413 Content Too Large](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.14), [`414 URI Too Long](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.15), [`415 Unsupported Media Type](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.16): định nghĩa và hành vi với request content, URI, content format/coding.
- [RFC 9110 — `422 Unprocessable Content](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.21): nội dung có media type/cú pháp đã hiểu nhưng chỉ dẫn không xử lý được.
- [RFC 9110 — `406 Not Acceptable](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.7) và [`431 Request Header Fields Too Large](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.31): các mã dễ nhầm cần phân biệt.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): định dạng lỗi có cấu trúc `application/problem+json`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): cache responses, trong đó có các quy tắc liên quan đến cache status lỗi.
