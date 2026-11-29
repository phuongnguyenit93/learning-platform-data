# Truyền dữ liệu bằng path, query, trường HTTP và nội dung

Một HTTP request có thể truyền dữ liệu cho server qua **đường dẫn (path)**, **chuỗi truy vấn (query)**, **các trường HTTP (HTTP fields, thường gọi là headers)** và **nội dung thông điệp (content/body)**. Bốn vị trí này có vai trò khác nhau. Chọn sai vị trí có thể làm API khó dùng, cache trả sai kết quả, dữ liệu nhạy cảm bị ghi vào log hoặc server hiểu nhầm yêu cầu.

Trong chương **Yêu cầu HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`, bài này giúp đọc và thiết kế request đúng ngữ nghĩa, từ URL và method tới header, body, status code, phiên bản giao thức và kết nối. Kiến thức này còn là nền tảng để phân tích content negotiation, cache, redirect và lỗi truyền tải trong hành trình HTTP request–response.

Sau bài học, bạn có thể giải thích mỗi loại dữ liệu nên đặt ở đâu, phân biệt **dữ liệu xác định tài nguyên** với **dữ liệu điều khiển xử lý** và **dữ liệu tạo/cập nhật**, biết mã hóa đúng URI, gửi body đúng định dạng và kiểm tra request bằng `curl`.

## 1. Cấu trúc request: dữ liệu xuất hiện ở đâu?

Xét một yêu cầu sửa số lượng của mặt hàng trong giỏ hàng:

```http
PATCH /v1/carts/cart-42/items/sku-7?notify=false HTTP/1.1
Host: api.example.test
Authorization: Bearer TOKEN_REDACTED
Accept: application/json
Content-Type: application/merge-patch+json
If-Match: "item-v3"
Content-Length: 14

{"quantity":2}
```

| Vị trí | Dữ liệu trong ví dụ | Vai trò |
|---|---|---|
| **Method** | `PATCH` | Cho biết **thao tác** mà client yêu cầu; đây không phải một trong bốn nơi lưu dữ liệu nhưng quyết định cách diễn giải request. |
| **Path** | `/v1/carts/cart-42/items/sku-7` | Xác định **tài nguyên đích**: một mặt hàng của một giỏ hàng. |
| **Query** | `notify=false` | Tham số điều chỉnh cách xử lý request theo hợp đồng API. |
| **HTTP fields** | `Authorization`, `Accept`, `Content-Type`, `If-Match`, `Host` | Thông tin xác thực, định dạng, điều kiện xử lý và authority đích. |
| **Content/body** | `{"quantity":2}` | Dữ liệu biểu diễn **thay đổi** được yêu cầu. |

`Content-Length: 14` là đúng với chuỗi JSON ASCII `{"quantity":2}` (14 byte). Khi nội dung có ký tự Unicode hoặc được nén, cần tính độ dài theo **byte trên đường truyền**; thư viện HTTP thường thực hiện việc này.

Trong HTTP/1.1, dòng đầu là **request-line** gồm `method SP request-target SP HTTP-version`. Request-line và các header được phân cách bằng CRLF (`\r\n`); một dòng trống kết thúc phần header rồi mới tới body nếu có. Khối trên là cách hiển thị để đọc, không phải biểu diễn chính xác các byte ngắt dòng trong file Markdown.

```mermaid
flowchart TD
    A[Client định yêu cầu thao tác gì?] --> B[Method: PATCH]
    B --> C[Đối tượng nào? Path: cart-42/items/sku-7]
    C --> D[Tham số bổ sung? Query: notify=false]
    D --> E[Điều kiện và metadata? Header: If-Match, Content-Type...]
    E --> F[Dữ liệu thay đổi? Body: JSON]
    F --> G[Server đọc, kiểm tra và trả HTTP response]
```

Một nguyên tắc thực tế: **path/query là thành phần của target URI**, HTTP fields là **metadata hoặc chỉ thị của thông điệp**, còn body là **nội dung cần truyền**. Đây là cách tổ chức thường dùng, không phải quy tắc cứng rằng một tham số nghiệp vụ nhất định bắt buộc phải nằm trong một vị trí của mọi API.

## 2. Path: xác định tài nguyên, ngữ cảnh và cấu trúc phân cấp

Path xuất hiện trong URI và trong request-target dạng **origin-form** của HTTP/1.1:

```http
GET /v1/tenants/t-28/orders/o-149 HTTP/1.1
Host: api.example.test

```

Ví dụ trên có các đoạn đường dẫn (path segments):

| Đoạn | Ý nghĩa theo hợp đồng API ví dụ |
|---|---|
| `v1` | Phiên bản định tuyến API. |
| `tenants` và `t-28` | Tập tenant và tenant được nhắm đến. |
| `orders` và `o-149` | Tập đơn hàng và đơn hàng cụ thể. |

HTTP **không quy định** rằng `tenants`, `orders`, `v1` phải có ý nghĩa đặc biệt; đó là **quy ước của ứng dụng**. Path có thể là đường dẫn tĩnh, có biến nhận diện tài nguyên, hoặc được reverse proxy ánh xạ sang một đường dẫn nội bộ khác.

### 2.1. Khi nào nên đặt dữ liệu vào path?

Path phù hợp với thông tin tham gia vào **danh tính hoặc vị trí logic của tài nguyên**:

- `/products/p-42`: sản phẩm cụ thể.
- `/users/u-9/orders/o-149`: đơn hàng cụ thể trong ngữ cảnh người dùng.
- `/files/reports/2026/summary.pdf`: tài liệu theo cấu trúc đường dẫn.

Phân biệt **tài nguyên** với **hành động**: `GET /orders/o-149` thường đọc đơn, `DELETE /orders/o-149` yêu cầu xóa liên kết/trạng thái đơn theo hợp đồng API. Cùng path nhưng method khác nhau thể hiện ý định khác nhau. Một số API có action endpoint riêng như `POST /orders/o-149/cancel`; đó là quyết định thiết kế nghiệp vụ, không phải quy tắc bắt buộc của HTTP.

Trong hệ thống đa tenant, `/tenants/t-28/...` giúp nhận diện tenant **được yêu cầu**, nhưng **không chứng minh người gửi có quyền** truy cập tenant đó. Server phải xác thực và phân quyền độc lập.

### 2.2. Encoding và tính nhất quán của path

Path không phải nơi có thể ghép chuỗi tùy ý. Ví dụ tên file `báo cáo 2026.pdf` phải được **percent-encode** theo cú pháp URI thích hợp, thay vì đưa dấu cách thô vào request-line. Với UTF-8, dấu tiếng Việt có thể được mã hóa thành các chuỗi phần trăm tương ứng theo byte.

Một số tình huống cần cẩn trọng:

| Chuỗi trong request target | Rủi ro diễn giải |
|---|---|
| `/files/a%2Fb` | `%2F` biểu diễn ký tự slash được mã hóa; có hệ thống giữ nguyên, có hệ thống giải mã trước định tuyến, làm thay đổi ranh giới segment. |
| `/files/a%20b` | `%20` là dấu cách trong dữ liệu path; không dùng dấu cách thô trong request-line. |
| `/docs/Intro` và `/docs/intro` | Không mặc định cùng tài nguyên; phân biệt chữ hoa/thường phụ thuộc server. |
| `/api/items` và `/api/items/` | Có thể được route khác nhau, redirect hoặc coi là một theo cấu hình. |
| `/a/../admin` | Thành phần đường dẫn đặc biệt có thể bị chuẩn hóa; proxy và backend phải diễn giải nhất quán. |

Để tránh lỗi, hãy **encode từng path segment bằng thư viện URI**, không nối giá trị chưa kiểm soát vào path rồi cố “sửa” URI bằng một lần thay thế chuỗi. Việc decode hai lần, hoặc để proxy và backend chuẩn hóa khác nhau, có thể dẫn tới path traversal và bypass chính sách.

## 3. Query: truyền tham số truy vấn và tùy chọn

Query bắt đầu sau dấu `?` trong URI, thường truyền các tham số như tìm kiếm, lọc, phân trang và sắp xếp:

```http
GET /v1/products?category=books&page=2&pageSize=20&sort=price HTTP/1.1
Host: api.example.test
Accept: application/json

```

Ở đây **path** là `/v1/products`, **query** là `category=books&page=2&pageSize=20&sort=price`. Theo quy ước phổ biến của nhiều framework, query được phân tách thành các cặp tên/giá trị bởi dấu `&` và `=`. Tuy nhiên, **HTTP/URI không bắt buộc mọi query phải là tập key-value**; cú pháp và ý nghĩa do ứng dụng quy định.

| Loại tham số | Ví dụ | Ý nghĩa thường gặp |
|---|---|---|
| Lọc | `?status=paid` | Chỉ trả đơn có trạng thái tương ứng. |
| Tìm kiếm | `?q=java%20http` | Tìm theo chuỗi văn bản. |
| Phân trang | `?page=2&pageSize=20` | Chọn trang và kích thước trang. |
| Sắp xếp | `?sort=-createdAt` | Sắp xếp giảm dần theo ngày tạo theo quy ước API. |
| Chọn cách hiển thị | `?view=compact` | Yêu cầu kiểu xem theo hợp đồng API. |
| Hành vi bổ sung | `?dryRun=true` | Mô phỏng xử lý nếu endpoint hỗ trợ tham số này. |

### 3.1. Không nhầm query với path hoặc fragment

```text
https://shop.example.test/products/p-42?lang=vi&view=short#reviews
                              └─ path ─┘ └─ query ───────┘ └ fragment
```

Với HTTP/1.1 origin-form, client gửi:

```http
GET /products/p-42?lang=vi&view=short HTTP/1.1
Host: shop.example.test

```

**Fragment** `#reviews` chỉ dùng ở phía client để điều hướng đến một phần tài liệu; fragment **không được gửi trong HTTP request-target**. Nếu ký tự `#` là dữ liệu của query, nó phải được mã hóa, ví dụ `%23`.

### 3.2. Percent-encoding và dấu cộng

Giả sử người dùng tìm chuỗi `C++ & Java`. Một cách biểu diễn query phù hợp là:

```http
GET /search?q=C%2B%2B%20%26%20Java HTTP/1.1
Host: search.example.test

```

Giải thích:

- `%2B` là ký tự `+` dưới dạng percent-encoding.
- `%20` là dấu cách.
- `%26` là ký tự `&` của **dữ liệu**, không phải dấu tách hai tham số.

Một số thư viện theo quy ước `application/x-www-form-urlencoded` diễn giải `+` thành dấu cách trong tham số query. Tuy nhiên, đây **không phải quy tắc chung của mọi URI component**. Đừng tự coi `+` là dấu cách trong path hoặc mọi định dạng query.

Các tình huống khác cần xử lý theo **hợp đồng API**, không suy đoán:

| Query | Có thể có ý nghĩa gì? |
|---|---|
| `?tag=java&tag=http` | Hai giá trị của cùng khóa, hoặc server chọn một giá trị, hoặc từ chối. |
| `?flag` và `?flag=` | Có thể được server phân biệt giữa không có `=` và giá trị rỗng. |
| `?ids[]=1&ids[]=2` | Quy ước của một số framework; không phải cú pháp mảng chuẩn của HTTP. |
| `?a=1&b=2` và `?b=2&a=1` | Có thể cùng ý nghĩa trong ứng dụng, nhưng không được tự coi là tương đương khi ký URL hoặc tạo cache key. |

### 3.3. Query nằm trong URL nên dễ bị ghi lại

Không đặt **mật khẩu, access token, mã xác nhận bí mật** vào query nếu có thể tránh. URL có thể xuất hiện trong lịch sử trình duyệt, hệ thống giám sát, access log, proxy, ảnh chụp màn hình hoặc liên kết được chia sẻ. Dùng cơ chế xác thực phù hợp, thường là header `Authorization`, qua HTTPS. Header nhạy cảm cũng cần được che trong log, nhưng tránh đưa bí mật vào URL giảm đáng kể bề mặt rò rỉ.

Query có thể ảnh hưởng **cache key**. Hai URL `/products?page=1` và `/products?page=2` thường phải được phân biệt bởi cache; ngược lại, cache cấu hình sai bỏ query có thể trả trang nhầm. Client cũng không nên gửi query cực dài để thay thế body, vì server/proxy có thể từ chối URI quá dài bằng `414 URI Too Long`.

## 4. Các trường HTTP: metadata, điều kiện và thông tin điều khiển

Một **HTTP field** là cặp tên/giá trị xuất hiện trong phần header của thông điệp (hoặc phần trailer khi được hỗ trợ). Ví dụ:

```http
GET /v1/reports/r-42 HTTP/1.1
Host: api.example.test
Authorization: Bearer TOKEN_REDACTED
Accept: application/json
Accept-Language: vi
If-None-Match: "report-v5"
Cache-Control: no-cache

```

**Tên field không phân biệt chữ hoa/chữ thường** theo ngữ nghĩa HTTP: `content-type` và `Content-Type` là cùng tên trường. Giá trị của từng trường lại có cú pháp/ngữ nghĩa riêng, không thể tùy tiện đổi hoa/thường hoặc ghép/trộn giá trị. Tên trường hợp lệ phải tuân theo cú pháp token; dấu xuống dòng không được chèn vào giá trị để tạo trường mới.

| Nhóm | Trường tiêu biểu | Dùng để truyền điều gì? |
|---|---|---|
| Xác định đích | `Host`, hoặc `:authority` trên HTTP/2/3 | Authority/host đích; không phải dữ liệu nghiệp vụ tùy ý. |
| Chứng thực và trạng thái | `Authorization`, `Cookie` | Thông tin chứng thực hoặc phiên, được xử lý theo cơ chế xác thực. |
| Nội dung request | `Content-Type`, `Content-Encoding`, `Content-Length` | Kiểu media, content coding và độ dài nội dung gửi lên. |
| Thương lượng response | `Accept`, `Accept-Language`, `Accept-Encoding` | Loại biểu diễn, ngôn ngữ và encoding client chấp nhận trong response. |
| Điều kiện | `If-Match`, `If-None-Match`, `If-Modified-Since` | Chỉ xử lý hoặc trả nội dung nếu trạng thái tài nguyên thỏa điều kiện. |
| Cache | `Cache-Control` | Chỉ thị về tái xác thực và cách cache xử lý request. |
| Yêu cầu một phần | `Range`, `If-Range` | Chỉ yêu cầu một vùng byte của biểu diễn, nếu server hỗ trợ. |
| Liên quan request/trace | `traceparent` hoặc một correlation ID theo hợp đồng riêng | Truy vết request qua các thành phần, không tự cấp quyền. |
| Chống gửi lặp ở tầng ứng dụng | `Idempotency-Key` nếu API hỗ trợ | Giúp server nhận diện lần gửi lại của một yêu cầu theo hợp đồng API. |

### 4.1. `Content-Type` khác `Accept`

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Content-Length: 14

{"quantity":2}
```

`Content-Type` cho server biết **body gửi đến** được biểu diễn theo media type nào; `Accept` cho biết **response client muốn nhận** thuộc loại media type nào. Dù cùng ghi `application/json` trong ví dụ, hai field có hai nhiệm vụ độc lập.

Nếu endpoint không chấp nhận media type của request content, server có thể trả `415 Unsupported Media Type`. Nếu không thể tạo response phù hợp `Accept`, server có thể trả `406 Not Acceptable` theo ngữ nghĩa thương lượng nội dung. Không tự suy luận rằng chỉ cần `Accept: application/json` thì body gửi lên được xem là JSON.

### 4.2. Điều kiện cập nhật và đọc cache

Ví dụ cập nhật có điều kiện:

```http
PATCH /v1/products/p-42 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json
If-Match: "product-v7"
Content-Length: 14

{"quantity":2}
```

`If-Match` yêu cầu server chỉ áp dụng thay đổi khi validator (thường là ETag mạnh) khớp trạng thái hiện tại; nếu precondition sai, server thường trả `412 Precondition Failed` và không thực hiện thao tác được yêu cầu. **Body** mô tả thay đổi, còn **header** mô tả điều kiện để thay đổi được phép diễn ra. ETag không thay thế xác thực/phân quyền.

Đối với đọc cache:

```http
GET /v1/products/p-42 HTTP/1.1
Host: api.example.test
If-None-Match: "product-v7"

```

Nếu ETag phù hợp, server có thể trả `304 Not Modified` thay vì gửi lại biểu diễn; nếu đã thay đổi, thường trả `200 OK` kèm content mới. Đây là cách **header điều khiển hành vi response** dù request-target vẫn là cùng một tài nguyên.

### 4.3. Không lạm dụng header để truyền dữ liệu lớn

HTTP headers phù hợp với metadata và thông tin điều khiển, không phải nơi lý tưởng cho tài liệu JSON lớn, ảnh hoặc danh sách hàng nghìn mục. Nhiều server, proxy, gateway áp giới hạn kích thước field/header block; trường quá lớn có thể bị từ chối bằng `431 Request Header Fields Too Large` hoặc lỗi theo chính sách cụ thể.

Không tự tạo nhiều header trùng tên rồi kỳ vọng mọi server sẽ gộp chúng như nhau: khả năng kết hợp giá trị phụ thuộc định nghĩa **từng field**. Không cho dữ liệu người dùng chứa CR/LF không kiểm soát chèn vào header, vì có thể gây **header injection**. Khi cần cấu trúc phức tạp, dùng body có media type rõ ràng, hoặc chuẩn field phù hợp nếu thật sự là metadata.

## 5. Content/body: truyền biểu diễn và dữ liệu nghiệp vụ

**Request content** là nội dung mà client gửi kèm request, thường gọi là **request body**. Đây là nơi phù hợp cho các tài liệu hoặc payload cần xử lý như JSON, biểu mẫu, nhị phân, ảnh và tệp. Body **không tự nói lên kiểu dữ liệu**; server cần dựa trên `Content-Type` và hợp đồng của endpoint để phân tích.

| Media type | Ví dụ sử dụng | Ghi chú |
|---|---|---|
| `application/json` | Tạo/cập nhật đơn hàng, tài liệu JSON | JSON có cấu trúc object, array, string, number; server phải xác thực schema. |
| `application/merge-patch+json` | Mô tả thay đổi một phần bằng JSON Merge Patch | Semantics khác một JSON object dùng để thay thế toàn bộ tài nguyên. |
| `application/x-www-form-urlencoded` | Gửi trường biểu mẫu đơn giản | Dữ liệu có quy tắc mã hóa form riêng, thường dùng `name=...&value=...`. |
| `multipart/form-data` | Biểu mẫu có tệp hoặc nhiều phần | Body gồm các part; `boundary` trong `Content-Type` phân tách chúng. |
| `text/plain; charset=utf-8` | Văn bản thuần | Charset là một phần của cách diễn giải byte thành ký tự. |
| `application/octet-stream` | Dữ liệu nhị phân tùy ý | Nội dung cụ thể cần được thỏa thuận ở hợp đồng API. |

### 5.1. JSON cho tạo/cập nhật tài nguyên

Giả sử API nhận body:

```json
{
  "sku": "p-42",
  "quantity": 2,
  "deliveryNote": "Giao giờ hành chính"
}
```

Client có thể gửi bằng `curl`:

```bash
curl --http1.1 -i \
  -X POST \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"sku":"p-42","quantity":2,"deliveryNote":"Giao giờ hành chính"}' \
  'http://localhost:8080/v1/orders'
```

Trong request thực tế, client HTTP tính cách đóng khung và độ dài nội dung. **Không tính `Content-Length` bằng số ký tự Unicode**; chuỗi tiếng Việt có thể sử dụng nhiều byte UTF-8 cho một ký tự. JSON hợp lệ về cú pháp vẫn cần kiểm tra schema, kiểu số, giới hạn trường và quyền truy cập trước khi server xử lý.

### 5.2. Biểu mẫu URL-encoded

Biểu mẫu kiểu `application/x-www-form-urlencoded` đưa các cặp tên/giá trị vào **body**, ví dụ:

```text
name=Nguyen+Van+A&city=Ho+Chi+Minh
```

Trong quy ước form, dấu cách thường được mã hóa thành `+`, còn dấu `+` thực sự trong dữ liệu phải được percent-encode (chẳng hạn `%2B`). Các ký tự ngoài ASCII được mã hóa theo charset sử dụng; với ứng dụng hiện đại nên dùng UTF-8 và thư viện chuẩn.

Ví dụ:

```bash
curl --http1.1 -i \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'name=Nguyen Van A' \
  --data-urlencode 'city=Ho Chi Minh' \
  'http://localhost:8080/v1/registrations'
```

Ở ví dụ trên, **dấu `=` và `&` xuất hiện trong body form**; chúng không biến body thành URL query. Cùng kiểu cặp key-value có thể được dùng ở hai vị trí nhưng **ý nghĩa của vị trí khác nhau**.

### 5.3. Multipart khi gửi tệp

Nếu cần gửi tệp và metadata trong cùng request, thường dùng `multipart/form-data`:

```bash
curl --http1.1 -i \
  -F 'description=Bao cao hang thang' \
  -F 'file=@./report.pdf;type=application/pdf' \
  'http://localhost:8080/v1/documents'
```

Một công cụ như `curl` sẽ tạo `Content-Type: multipart/form-data; boundary=...` và body gồm các phần được ngăn bởi boundary đó. Server dùng boundary để phân tích từng part; mỗi part có thể có header riêng, chẳng hạn `Content-Disposition` và `Content-Type`. Không tự khai báo `Content-Type: multipart/form-data` **thiếu boundary** khi công cụ đã có thể tự sinh đúng.

Không tin tuyệt đối vào tên tệp hay media type do client gửi; server vẫn phải giới hạn kích thước, kiểm tra loại nội dung và lưu tệp an toàn. Đường dẫn `./report.pdf` trong lệnh chỉ là tệp mẫu **ở máy chạy lệnh**, không phải một tài liệu có sẵn trong dự án.

### 5.4. Độ dài, mã hóa và framing của body

Ba khái niệm dễ bị nhầm lẫn:

- `Content-Type`: **nội dung là loại gì** (ví dụ JSON, PDF).
- `Content-Encoding`: **biểu diễn được mã hóa/nén ra sao** (ví dụ `gzip`); client/server phải biết cách giải mã trước khi diễn giải media type.
- `Content-Length`: **số byte của content trong thông điệp khi dùng trường này**, không phải số ký tự, số object JSON hoặc kích thước sau giải nén.

Trong **HTTP/1.1**, body có thể được đóng khung bằng `Content-Length` hoặc bằng transfer coding như `Transfer-Encoding: chunked` theo các quy tắc cụ thể. Không được gửi cả hai trường `Content-Length` và `Transfer-Encoding` trong cùng một thông điệp HTTP/1.1; cấu hình không nhất quán có thể gây lỗi phân tích, thậm chí request smuggling giữa proxy và backend.

Trong **HTTP/2 và HTTP/3**, nội dung đi trong các DATA frames của giao thức; không dùng `Transfer-Encoding: chunked` của HTTP/1.1. Những giao thức này vẫn có thể mang `Content-Length` khi cần thể hiện độ dài, và giá trị đó phải nhất quán với số byte content thực tế.

**Không phải request nào cũng có body.** `GET` và `HEAD` không có ngữ nghĩa request content được định nghĩa chung. HTTP không cấm về mặt cú pháp mọi trường hợp gửi content với `GET`, nhưng nhiều trung gian không hỗ trợ hoặc xử lý khác nhau; chỉ dùng nếu có hợp đồng rõ ràng với origin server. `DELETE` cũng không có ngữ nghĩa request content được định nghĩa chung. Với dữ liệu lớn hoặc phức tạp, API thường thiết kế một thao tác `POST` hay method phù hợp thay vì ép body vào `GET`.

## 6. Chọn vị trí dữ liệu: một ví dụ thiết kế API

Giả sử hệ thống bán hàng cần xem, tìm kiếm và tạo đơn hàng. Hãy tách **định danh**, **tùy chọn truy vấn**, **metadata** và **dữ liệu cần tạo**:

| Yêu cầu | Vị trí thích hợp | Ví dụ |
|---|---|---|
| Chọn đơn cụ thể | Path | `GET /v1/orders/o-149` |
| Lọc theo trạng thái | Query | `GET /v1/orders?status=paid` |
| Phân trang | Query | `GET /v1/orders?page=2&pageSize=20` |
| Chỉ định kiểu response | Header | `Accept: application/json` |
| Gửi thông tin chứng thực | Header | `Authorization: Bearer ...` |
| Bắt buộc đúng phiên bản hiện tại khi sửa | Header | `If-Match: "order-v7"` |
| Dữ liệu tạo đơn mới | Body | `{"customerId":"u-9","items":[...]}` |
| Gửi tệp đính kèm | Body dạng multipart | `multipart/form-data` |
| Yêu cầu không trả biểu diễn nếu chưa đổi | Header | `If-None-Match: "order-v7"` |

### 6.1. Đọc đơn hàng có lọc và thương lượng biểu diễn

```http
GET /v1/orders?status=paid&page=2 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
Authorization: Bearer TOKEN_REDACTED

```

- `/v1/orders` chọn tập tài nguyên đơn hàng; `status=paid&page=2` là tham số truy vấn của API.
- `Accept: application/json` mong nhận biểu diễn JSON; `Accept-Language: vi` nêu sở thích ngôn ngữ cho response nếu server có hỗ trợ.
- `Authorization` gửi thông tin chứng thực; **không thay thế** bước kiểm tra quyền đọc các đơn hàng.
- Không cần body cho thao tác đọc thông thường này.

Nếu server sử dụng header như `Accept-Language` để chọn biến thể được cache, response có thể dùng `Vary: Accept-Language` để cache hiểu những header request nào ảnh hưởng tới biểu diễn. `Vary` là **response field**, không phải tham số query.

### 6.2. Sửa đơn hàng có điều kiện

```http
PATCH /v1/orders/o-149?notifyCustomer=true HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json
Accept: application/json
If-Match: "order-v7"
Content-Length: 14

{"quantity":2}
```

Đây là **ví dụ về cấu trúc request**: giả sử endpoint cho phép cập nhật thuộc tính `quantity` bằng JSON Merge Patch. Path chọn đơn, query chọn hành vi thông báo, `If-Match` bảo vệ khỏi ghi đè phiên bản đã đổi, còn body mô tả sửa đổi. Nếu ETag hiện tại khác `"order-v7"`, server có thể trả `412 Precondition Failed`. Nếu body sai schema hoặc làm vi phạm quy tắc nghiệp vụ, server trả lỗi phù hợp thay vì tự suy diễn dữ liệu. Cách API định nghĩa `notifyCustomer` và `quantity` là hợp đồng ứng dụng, không phải từ khóa chuẩn của HTTP.

### 6.3. Cùng tên tham số ở nhiều vị trí có tự giống nhau?

Giả sử API nhận cả:

```text
PATCH /v1/orders/o-149?status=paid
Content-Type: application/json

{"status":"cancelled"}
```

**Không có quy tắc HTTP chung** quyết định `status=paid` trong query hay `"status":"cancelled"` trong body sẽ thắng. Một ứng dụng phải tài liệu hóa rõ nguồn dữ liệu được chấp nhận, quy tắc ưu tiên hoặc từ chối khi giá trị mâu thuẫn. Tránh định nghĩa một tham số nghiệp vụ ở nhiều nơi nếu việc kết hợp gây mơ hồ. Server cũng phải xác thực **từng nguồn đầu vào** và không giả định dữ liệu từ header an toàn hơn dữ liệu từ query/body.

## 7. HTTP/2 và HTTP/3 có thay đổi vị trí mang dữ liệu không?

**Ngữ nghĩa không thay đổi**, nhưng cách đóng gói trên đường truyền khác HTTP/1.1. Một request HTTP/2/3 thông thường có thể được biểu diễn logic như sau:

```text
:method: POST
:scheme: https
:authority: api.example.test
:path: /v1/orders?validateOnly=true
authorization: Bearer TOKEN_REDACTED
content-type: application/json
accept: application/json

DATA: {"quantity":2}
```

Đây **không phải bản dump wire**: HTTP/2 dùng framing và HPACK, HTTP/3 dùng QUIC và QPACK. Các pseudo-header `:method`, `:scheme`, `:authority`, `:path` cung cấp những thành phần tương ứng với method, scheme, authority và path/query; content nằm trong DATA frames. Header thông thường trong HTTP/2/3 được viết bằng chữ thường, còn những header đặc thù kết nối như `Connection` không được chuyển nguyên trạng theo cách của HTTP/1.1.

Để phân tích vấn đề ở gateway chuyển đổi HTTP/2 sang HTTP/1.1, hãy xác nhận gateway vẫn giữ **cùng method, target URI, HTTP fields có ý nghĩa và body**. Lỗi thường đến từ việc chọn sai `:authority`/`Host`, bỏ query, thay đổi encoding hoặc đóng khung body sai.

## 8. Lỗi phổ biến khi truyền dữ liệu

| Dấu hiệu | Điều cần kiểm tra | Phản hồi có thể gặp |
|---|---|---|
| URI quá dài do dồn dữ liệu lớn vào query | Kích thước request target, giới hạn proxy/server | `414 URI Too Long` |
| Header chứa token hay metadata quá lớn | Kích thước header fields, chính sách gateway | `431 Request Header Fields Too Large` |
| Body không có framing mà server yêu cầu độ dài | `Content-Length`/`Transfer-Encoding`, phiên bản HTTP | `411 Length Required` hoặc lỗi giao thức phù hợp |
| Body vượt giới hạn ứng dụng | Kích thước content, chính sách upload | `413 Content Too Large` |
| Sai media type request | `Content-Type` và content coding | `415 Unsupported Media Type` |
| Response không phù hợp loại client chấp nhận | `Accept`, biến thể server hỗ trợ | `406 Not Acceptable` |
| JSON sai cú pháp hoặc request không hợp lệ | Parser, encoding, request framing | `400 Bad Request` |
| Body đúng cú pháp nhưng sai quy tắc dữ liệu | Schema, ràng buộc nghiệp vụ | `422 Unprocessable Content` hoặc lỗi ứng dụng phù hợp |
| Sửa dữ liệu với ETag cũ | `If-Match`, trạng thái hiện tại | `412 Precondition Failed` |
| Không có tài nguyên trên route được hỏi | Path, authority, method, proxy rewrite | `404 Not Found` (hoặc lỗi định tuyến khác) |

Mã status giúp khoanh vùng nhưng **không chứng minh nguyên nhân duy nhất**. Ví dụ `400` có thể do Host, URI hoặc body framing; `404` có thể do route sai hoặc chính sách không tiết lộ tài nguyên. Với lỗi DNS, TLS hoặc timeout, client có thể **không nhận được HTTP response** nào.

### 8.1. Sai định dạng payload

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 14

name=An&age=20
```

Header khai báo JSON nhưng body thực tế giống dạng form URL-encoded. Server không nên âm thầm đoán định dạng; client cần thống nhất `Content-Type` với byte thực tế được gửi. Mẫu trên minh họa lỗi **cả ở media type lẫn độ dài**: chuỗi ASCII `name=An&age=20` có **14 byte**, nên `Content-Length` tình cờ đúng; vấn đề chính là body không phải JSON.

### 8.2. Dữ liệu đi đúng vị trí nhưng vẫn không đáng tin

Đưa `orderId` vào path, `sort` vào query, `Authorization` vào header và JSON vào body **không tự bảo đảm an toàn**. Server vẫn cần:

1. Kiểm tra schema, type, giới hạn độ dài và whitelist đối với đầu vào.
2. Kiểm tra quyền truy cập cho **định danh tài nguyên** trong path hoặc body.
3. Tránh biến input thành đường dẫn hệ thống, truy vấn SQL hoặc URL gọi dịch vụ khác mà không xác thực.
4. Che hoặc không ghi access token, cookie, thông tin cá nhân và body nhạy cảm vào log.
5. Cấu hình cache theo đúng target URI, các header lựa chọn biến thể và chính sách riêng tư.
6. Xử lý thống nhất phân tích URI/header/body giữa proxy, WAF và backend; sai khác có thể tạo lỗ hổng request smuggling hoặc cache poisoning.

## 9. Thực hành với `curl`

Những lệnh dưới đây dành cho một API thử nghiệm do bạn kiểm soát tại `http://localhost:8080`. Không yêu cầu phải có server đang chạy để hiểu cú pháp; nếu chạy thực tế, endpoint và status response phụ thuộc ứng dụng thử nghiệm.

### 9.1. Query được mã hóa bằng thư viện công cụ

```bash
curl --http1.1 -i -v --get \
  --data-urlencode 'q=C++ & Java' \
  --data-urlencode 'page=2' \
  'http://localhost:8080/v1/products'
```

Tùy cách mã hóa của client, request-target chứa chuỗi query phù hợp cho dữ liệu cần truyền. Quan sát request-line và xác minh server nhận nguyên nghĩa `C++ & Java` thay vì biến `+` thành khoảng trắng hoặc tách nhầm `&`.

### 9.2. JSON trong body và metadata trong header

```bash
curl --http1.1 -i -v \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"sku":"p-42","quantity":2}' \
  'http://localhost:8080/v1/orders'
```

`curl` thường dùng `POST` khi có `--data-binary` và tự tính framing cần thiết. Body là JSON; `Content-Type` mô tả payload, `Accept` định dạng response mong muốn. Không cần tự ghi `Content-Length`.

### 9.3. PATCH có điều kiện

```bash
curl --http1.1 -i -v \
  -X PATCH \
  -H 'Content-Type: application/merge-patch+json' \
  -H 'If-Match: "item-v3"' \
  --data-binary '{"quantity":2}' \
  'http://localhost:8080/v1/carts/cart-42/items/sku-7?notify=false'
```

Kiểm tra log server để xem path chọn mặt hàng, query chọn hành vi thông báo, `If-Match` là precondition và body chứa nội dung sửa đổi. Không áp dụng lệnh lên API sản xuất nếu chưa có quyền sửa dữ liệu.

### 9.4. Quan sát bốn thành phần khi debug

`curl -v` hữu ích để đọc method, request-target, header và body được mô tả trong trace, nhưng không phải giao thức nào cũng có request-line văn bản; với HTTP/2/3, trace có thể hiển thị pseudo-header ở dạng dễ đọc. Khi trao đổi thông tin lỗi, nên chia sẻ bản trace đã **xóa token, cookie, dữ liệu cá nhân và body nhạy cảm**.

## 10. Bài tập tự kiểm tra

### Bài 1 — Tách từng vị trí dữ liệu

```http
POST /v1/users/u-9/avatars?replace=true HTTP/1.1
Host: api.example.test
Authorization: Bearer TOKEN_REDACTED
Content-Type: image/png
Accept: application/json

[binary image bytes]
```

Phân loại `u-9`, `replace=true`, `Authorization`, `Content-Type`, `Accept` và các byte ảnh. Thông điệp trên minh họa **các thành phần logic**; để truyền HTTP/1.1 thực tế, client còn phải đóng khung body hợp lệ, thường bằng `Content-Length`.

**Đáp án:** `u-9` thuộc path để chọn người dùng; `replace=true` thuộc query để chọn hành vi theo hợp đồng API; `Authorization` là header chứng thực; `Content-Type: image/png` mô tả body ảnh PNG; `Accept: application/json` nêu kiểu response client mong đợi; các byte ảnh nằm trong body.

### Bài 2 — Sửa request có dữ liệu nhạy cảm

```http
GET /v1/accounts/a-42?access_token=secret123 HTTP/1.1
Host: api.example.test

```

Điểm cần cải thiện là gì?

**Đáp án:** Không truyền access token trong query. Theo cơ chế hỗ trợ của API, dùng `Authorization: Bearer TOKEN_REDACTED` trên HTTPS. Path vẫn dùng chọn tài khoản, nhưng backend phải xác minh người dùng/token có quyền đọc tài khoản `a-42`. Cần che URL và header nhạy cảm trong log.

### Bài 3 — Phân biệt loại dữ liệu gửi và nhận

Client muốn **gửi JSON** và **nhận PDF**. Nên đặt media type ở đâu?

**Đáp án:** Gửi `Content-Type: application/json` để mô tả body và `Accept: application/pdf` để yêu cầu biểu diễn PDF trong response. Endpoint phải hỗ trợ yêu cầu đó; nếu không, có thể nhận `415` hoặc `406` tùy vấn đề nằm ở kiểu request content hay response được thương lượng.

### Bài 4 — Query có hai giá trị cùng tên

```http
GET /v1/products?tag=java&tag=http HTTP/1.1
Host: api.example.test

```

Server bắt buộc hiểu là lọc theo **cả hai tag** không?

**Đáp án:** Không. HTTP chỉ định nghĩa query như thành phần của target URI, không chuẩn hóa cách xử lý khóa lặp. API phải quy định nhận danh sách, chọn một giá trị hay trả lỗi; client không nên suy luận dựa trên framework khác.

### Bài 5 — ETag đặt ở đâu?

Một client đã đọc `/v1/products/p-42` với ETag `"p42-v4"`. Client muốn thay đổi giá nhưng chỉ khi tài nguyên chưa được sửa từ lúc đọc. ETag, giá mới và ID sản phẩm nên đặt ở đâu?

**Đáp án:** ID sản phẩm trong path (`/v1/products/p-42`), validator trong header `If-Match: "p42-v4"`, giá mới trong body với media type phù hợp (ví dụ JSON Merge Patch). Nếu precondition không thỏa, server thường trả `412 Precondition Failed`.

### Bài 6 — Content-Length và Unicode

Một client gửi JSON chứa tên `Đà Nẵng` và tự tính `Content-Length` theo số ký tự hiển thị. Cách đó đúng không?

**Đáp án:** Không. `Content-Length` là số **byte** của content được truyền. Với UTF-8, một số ký tự tiếng Việt chiếm nhiều byte. Hãy để thư viện HTTP tính độ dài theo dữ liệu đã mã hóa hoặc dùng framing hợp lệ do giao thức cung cấp.

## Ghi nhớ

**Path** trả lời “tài nguyên nào?”, **query** bổ sung tham số truy vấn/tùy chọn, **HTTP fields** mang metadata và điều kiện xử lý, còn **body** mang nội dung cần truyền. Method cho biết “làm gì?” và authority xác định “trên server nào?”. Không vị trí nào tự làm đầu vào trở nên đáng tin; server luôn phải kiểm tra cú pháp, quyền và hợp đồng API.

Khi gặp một request lỗi, hãy đọc theo thứ tự: **method → target URI (scheme, authority, path, query) → HTTP fields → content/body → response status**. Cách đọc này giữ nguyên ở HTTP/1.1, HTTP/2 và HTTP/3 dù cách đóng gói trên đường truyền thay đổi.

**Nguồn chuẩn tham khảo:** RFC 9110 (*HTTP Semantics*: URI, fields, content, conditional requests, status codes); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 9111 (*HTTP Caching*); RFC 3986 (*URI Generic Syntax*); RFC 7578 (*multipart/form-data*); RFC 7396 (*JSON Merge Patch*); RFC 9113 (*HTTP/2*) và RFC 9114 (*HTTP/3*).
