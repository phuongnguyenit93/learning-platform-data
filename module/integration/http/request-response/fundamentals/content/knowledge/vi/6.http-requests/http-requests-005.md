# Chọn vị trí dữ liệu theo ngữ nghĩa thay vì chỉ theo sự thuận tiện

Một API có thể đưa `userId` vào path, query, header hoặc body; về mặt kỹ thuật, nhiều framework đều đọc được các cách đó. Tuy nhiên, **đọc được dữ liệu không có nghĩa là vị trí đặt dữ liệu đã đúng**. Vị trí của dữ liệu nói với client, server, proxy và cache rằng dữ liệu đó đang dùng để **xác định tài nguyên**, **điều chỉnh truy vấn**, **mô tả/điều khiển giao tiếp** hay **làm nội dung của thao tác**.

Ví dụ hai yêu cầu dưới đây đều có thể giúp một ứng dụng tìm đơn hàng, nhưng cách biểu diễn dẫn đến những hợp đồng khác nhau:

```http
GET /v1/orders/o-149 HTTP/1.1
Host: api.example.test
Accept: application/json

```

```http
POST /v1/orders/search HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"statuses":["paid","shipped"],"totalMin":500000}
```

Yêu cầu thứ nhất xác định **một đơn hàng** trong path. Yêu cầu thứ hai gửi **tiêu chí tìm kiếm phức tạp** bằng body tới endpoint chuyên xử lý truy vấn; dùng `POST` ở đây là quyết định của API, không có nghĩa tất cả thao tác tìm kiếm phải dùng `POST`. Khi tiêu chí ngắn, phù hợp để chia sẻ dưới dạng URL và có lợi từ cache, `GET /v1/orders?status=paid` thường là lựa chọn tự nhiên hơn.

Bài này thuộc chương **Yêu cầu HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`, hướng tới hiểu đầy đủ hành trình request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối. Việc chọn đúng vị trí dữ liệu giúp thiết kế và gỡ lỗi content negotiation, cache, redirect, request có điều kiện và lỗi truyền tải đúng ngữ nghĩa HTTP.

## 1. Bốn nơi đặt dữ liệu, bốn vai trò thường gặp

| Vị trí | Câu hỏi ngữ nghĩa | Ví dụ | Hệ quả cần nhớ |
|---|---|---|---|
| **Path** | **Đích là tài nguyên hoặc tập tài nguyên nào?** | `/customers/c-12/orders/o-149` | Tham gia nhận diện tài nguyên và định tuyến; xuất hiện trong URL/log. |
| **Query** | **Muốn truy vấn/điều chỉnh việc chọn kết quả ra sao?** | `?status=paid&page=2` | Là một phần của target URI; có thể ảnh hưởng cache key, URL chia sẻ và log. |
| **HTTP fields (headers)** | **Thông điệp cần metadata, điều kiện hay tùy chọn giao tiếp nào?** | `Accept`, `Authorization`, `If-Match` | Có ngữ nghĩa riêng theo định nghĩa từng field; có giới hạn kích thước và yêu cầu an toàn riêng. |
| **Content/body** | **Dữ liệu hoặc biểu diễn nào cần được xử lý?** | JSON đơn hàng, tệp ảnh, tài liệu merge patch | Không thuộc URI; server cần media type, schema và quy tắc xử lý nội dung. |

Hai thành phần quan trọng khác:

- **Method** (`GET`, `POST`, `PUT`, `PATCH`, `DELETE`...) nói **client muốn thao tác gì**, và ảnh hưởng đến các thuộc tính *safe*, *idempotent*, khả năng cache và retry.
- **Authority** (ví dụ `api.example.test`) nói **yêu cầu nhắm tới máy chủ logic nào**. HTTP/1.1 thường biểu diễn nó qua `Host`; HTTP/2 và HTTP/3 dùng pseudo-header `:authority` trong request thông thường.

Một yêu cầu minh họa cách các vai trò kết hợp:

```http
PATCH /v1/customers/c-12/orders/o-149?notify=true HTTP/1.1
Host: api.example.test
Authorization: Bearer TOKEN_REDACTED
If-Match: "order-v7"
Content-Type: application/merge-patch+json
Accept: application/json

{"deliveryNote":"Giao buổi sáng"}
```

Đây là **biểu diễn các phần chính** để học cách đọc request: nếu truyền đúng theo HTTP/1.1, client phải đóng khung body hợp lệ, chẳng hạn cung cấp `Content-Length` chính xác hoặc cơ chế framing phù hợp. Thực tế nên để thư viện HTTP làm việc đó.

Đọc theo ngữ nghĩa:

1. `PATCH` yêu cầu sửa đổi một phần.
2. Path chọn một đơn hàng trong ngữ cảnh khách hàng.
3. Query `notify=true` yêu cầu hành vi phụ theo hợp đồng ứng dụng.
4. `Authorization` mang thông tin chứng thực; server vẫn phải xác định quyền đối với đơn hàng.
5. `If-Match` là điều kiện cập nhật tránh ghi đè phiên bản đã thay đổi.
6. `Content-Type` xác định cách diễn giải body; `Accept` nói dạng phản hồi mong muốn.
7. Body mô tả thay đổi của đơn hàng.

Không có quy tắc HTTP nào bảo đảm tên `notify` hoặc `deliveryNote` là hợp lệ cho mọi API: **chọn vị trí hợp lý vẫn phải đi cùng hợp đồng endpoint được tài liệu hóa**.

## 2. Quy trình quyết định: hỏi về ý nghĩa trước khi chọn cú pháp

Thay vì hỏi “framework đọc tham số này ở đâu dễ nhất?”, hãy lần lượt hỏi:

1. **Đây có phải thông tin nhận diện tài nguyên không?** Nếu có, thường cân nhắc path. Ví dụ `orderId` trong `/orders/{orderId}`.
2. **Đây có phải tiêu chí chọn/tìm/lọc/sắp xếp/phân trang kết quả không?** Nếu có, query thường phù hợp, đặc biệt khi request đọc, cần URL có thể chia sẻ hoặc cache.
3. **Đây là thuộc tính của thông điệp/giao tiếp hay một điều kiện HTTP có sẵn không?** Nếu có, dùng HTTP field chuẩn như `Accept`, `Content-Type`, `If-Match`, `Authorization`.
4. **Đây là một biểu diễn hoặc tập dữ liệu cần tạo/thay đổi/xử lý không?** Nếu có, body với media type và schema rõ ràng thường là lựa chọn.
5. **Dữ liệu nhạy cảm, dài, nhiều cấu trúc hoặc cần giữ khỏi URL không?** Hãy xem lại lựa chọn; body hoặc header có thể phù hợp hơn về vận hành, nhưng vẫn phải dùng TLS, kiểm soát quyền và redaction.
6. **Vị trí đó có làm thay đổi semantics của method, cache, retry, redirect hoặc proxy không?** Đảm bảo các bên trung gian và client đọc đúng ý định.

```mermaid
flowchart TD
    A[Phân tích ý nghĩa dữ liệu] --> B{Nhận diện tài nguyên?}
    B -- Có --> P[Path]
    B -- Không --> C{Tiêu chí lọc, tìm, phân trang?}
    C -- Có --> Q[Query, nếu có thể biểu diễn gọn và an toàn trong URI]
    C -- Không --> D{Metadata hay điều kiện giao thức?}
    D -- Có --> H[HTTP field có ngữ nghĩa phù hợp]
    D -- Không --> E{Dữ liệu nghiệp vụ hoặc biểu diễn cần xử lý?}
    E -- Có --> O[Body với media type và schema]
    E -- Chưa rõ --> F[Định nghĩa lại hợp đồng endpoint]
    P --> Z[Kiểm tra bảo mật, cache, method và tính tương thích]
    Q --> Z
    H --> Z
    O --> Z
```

Đây là **cây quyết định mang tính định hướng**: một API đôi khi cần phân biệt nhiều tài nguyên được xác định bằng query hoặc dùng một request body cho truy vấn phức tạp. Các trường hợp đó vẫn hợp lý nếu hợp đồng rõ ràng, có chủ đích và xử lý được tác động lên cache/client.

## 3. Path dùng để nhận diện tài nguyên, không để chứa mọi tham số

Xét API quản lý đơn hàng:

```text
GET /v1/orders/o-149
GET /v1/customers/c-12/orders
GET /v1/customers/c-12/orders/o-149
```

Các path này phản ánh **đối tượng** hoặc **tập đối tượng** mà yêu cầu nhắm tới. Path segment có thể là ID ổn định hoặc giá trị do ứng dụng định nghĩa; HTTP không biết sẵn rằng `o-149` là mã đơn hàng.

### 3.1. Có phải ID nào cũng đặt trong path?

Không nhất thiết. Hãy chọn dựa trên vai trò:

| Dữ liệu | Đưa vào path khi... | Đưa vào query khi... |
|---|---|---|
| `orderId` | Đọc/sửa một đơn cụ thể: `/orders/o-149`. | Tìm một đơn theo nhiều tiêu chí tùy chọn, hoặc API định nghĩa một endpoint tìm kiếm: `/orders?orderId=o-149`. |
| `customerId` | Phạm vi tài nguyên là đơn hàng của khách: `/customers/c-12/orders`. | Là một bộ lọc trong tập đơn toàn hệ thống: `/orders?customerId=c-12`. |
| `locale` | Các bản dịch thực sự là tài nguyên khác theo thiết kế: `/vi/docs/start`. | Ngôn ngữ là tùy chọn hiển thị: `/docs/start?lang=vi`; cũng có thể dùng `Accept-Language`. |
| `version` | API định tuyến công khai theo phiên bản: `/v1/orders`. | Ứng dụng định nghĩa version của một bản dữ liệu cụ thể theo query; phải ghi rõ ngữ nghĩa. |

Khi đặt ID trong path, **kiểm tra phân quyền trên ID đó**. Ví dụ người dùng có thể thay `/orders/o-149` thành `/orders/o-150`, nên path **không phải** cơ chế bảo mật. Tương tự, đưa ID vào body cũng không làm ID đáng tin hơn.

### 3.2. Path là một phần của target URI

Một path như `/files/annual%20report.pdf` có thể được log, đưa vào URL đã bookmark và dùng trong khóa cache. Các dấu `/`, `?`, `#`, dấu cách hoặc ký tự Unicode cần được encode **theo thành phần URI** trước khi gửi; không được chỉ nối chuỗi chưa kiểm soát.

Ví dụ tên tệp `a/b.txt` nếu được coi là **một ID duy nhất** thì ký tự slash bên trong ID cần xử lý theo quy tắc URL của API. Một số proxy hoặc router có thể giải mã `%2F` theo cách khác nhau; vì thế không nên dựa vào giả định `%2F` luôn được giữ nguyên qua mọi lớp. Dùng ID an toàn cho URL hoặc quy tắc định tuyến được kiểm chứng để giảm mơ hồ.

## 4. Query cho việc lựa chọn kết quả và tùy chọn đọc

Ví dụ danh sách đơn hàng:

```http
GET /v1/orders?status=paid&sort=-createdAt&page=2&pageSize=20 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Ở đây:

- Path `/v1/orders` xác định tập đơn hàng.
- `status=paid` lọc tập kết quả.
- `sort=-createdAt` yêu cầu cách sắp xếp theo quy ước ứng dụng.
- `page=2&pageSize=20` yêu cầu một phần tập kết quả.

Đây là lựa chọn thích hợp khi muốn **liên kết kết quả tìm kiếm**, chia sẻ URL, dùng bookmark và cho phép cache phân biệt các target URI khác nhau.

### 4.1. Không có “cú pháp key-value chuẩn chung” cho mọi query

`?tag=java&tag=http` có thể được API hiểu là “có cả hai tag”, “có một trong hai tag”, “lấy giá trị cuối” hoặc bị từ chối. HTTP chỉ coi query là một thành phần của target URI; dấu `&`, `=` và cách xử lý khóa lặp thường đến từ quy ước framework/hợp đồng ứng dụng.

```http
GET /search?q=C%2B%2B%20%26%20Java HTTP/1.1
Host: search.example.test

```

Trong ví dụ, `%2B` là dấu cộng như dữ liệu, `%20` là dấu cách, `%26` là dấu `&` trong dữ liệu tìm kiếm. Đừng đưa `GET /search?q=C++ & Java HTTP/1.1` lên wire: dấu cách thô làm sai request-line và `&` có thể bị parser xem là ký tự phân tách query.

Với dữ liệu gửi qua `application/x-www-form-urlencoded`, dấu `+` thường biểu diễn dấu cách; quy tắc đó **không có nghĩa `+` trong mọi thành phần URI đều là dấu cách**.

### 4.2. Khi tiêu chí tìm kiếm quá phức tạp

Đôi khi một bộ lọc có nhiều nhóm điều kiện, khoảng thời gian, danh sách ID dài và logic AND/OR:

```json
{
  "filters": {
    "status": ["paid", "shipped"],
    "createdAt": {"from": "2026-01-01", "to": "2026-06-30"},
    "customerIds": ["c-12", "c-18", "c-25"]
  },
  "sort": [{"field": "total", "direction": "desc"}],
  "pageSize": 50
}
```

Có ít nhất hai phương án:

| Phương án | Ưu điểm | Đánh đổi |
|---|---|---|
| `GET /orders?status=paid&...` | URL có thể bookmark, dễ theo dõi request đích, tương thích với cache GET. | URI dài, encoding phức tạp và lộ tham số trên URL/log; server có thể giới hạn request-target. |
| `POST /orders/search` kèm JSON body | Dễ biểu diễn cấu trúc phức tạp, tránh nhồi dữ liệu vào URL; có schema rõ ràng. | `POST` không mặc định safe/idempotent theo định nghĩa method, không được nhiều cache xử lý như `GET`; phải định nghĩa rõ thao tác chỉ đọc, retry và cache ứng dụng. |

**Không tự chọn body của `GET` để né giới hạn URI**: HTTP không định nghĩa ngữ nghĩa chung cho content trong `GET`, và nhiều client, proxy hoặc server không hỗ trợ nó một cách tương thích. Nếu API cần truy vấn phức tạp, một endpoint `POST` chuyên tìm kiếm có thể phù hợp hơn, với tài liệu hóa về tính không gây thay đổi nghiệp vụ và chính sách retry/cache.

Điểm phân biệt: `POST /orders/search` có thể được thiết kế để **không thay đổi dữ liệu nghiệp vụ**, nhưng **method `POST` không trở thành safe hay idempotent theo mặc định của HTTP**. Client không được tự suy luận các bảo đảm retry chỉ từ tên path `search`.

## 5. HTTP fields cho ý nghĩa của giao thức, không phải “ngăn kéo tiện tay”

HTTP field được dùng khi dữ liệu thuộc **metadata, điều kiện hoặc cơ chế giao tiếp**. Ưu tiên field đã được HTTP hoặc quy ước tương thích định nghĩa thay vì tự tạo header trùng chức năng.

| Nhu cầu | HTTP field phù hợp | Vì sao không nhét tùy tiện vào query/body? |
|---|---|---|
| Gửi thông tin chứng thực | `Authorization` hoặc cơ chế xác thực đã thỏa thuận | URL có thể lộ qua log/lịch sử; cơ chế xác thực chuẩn giúp các tầng xử lý nhất quán. |
| Muốn nhận JSON | `Accept: application/json` | Đây là thương lượng **response**, không phải thuộc tính của tài nguyên trong URL. |
| Mô tả JSON gửi lên | `Content-Type: application/json` | Parser phải biết media type của **request content**. |
| Muốn response tiếng Việt | `Accept-Language: vi` | Đây là **sở thích thương lượng ngôn ngữ**; nếu locale là phần danh tính tài nguyên, path/query cũng có thể hợp lý. |
| Chỉ cập nhật nếu ETag khớp | `If-Match: "order-v7"` | Là precondition HTTP chuẩn, có ngữ nghĩa rõ với response `412`. |
| Tái xác thực biểu diễn đã cache | `If-None-Match: "order-v7"` | Là conditional request, có thể nhận `304` cho GET/HEAD. |
| Hướng dẫn cache tái xác thực | `Cache-Control: no-cache` | Cache hiểu chỉ thị chuẩn; `no-cache` không đồng nghĩa “cấm lưu”. |
| Theo dõi truy vết phân tán | `traceparent` nếu hệ thống hỗ trợ | Metadata vận hành; không phải điều kiện tìm một đơn hàng. |

### 5.1. Phân biệt `Content-Type` với `Accept`

```http
POST /v1/reports HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/pdf

{"reportId":"r-42"}
```

**`Content-Type`** mô tả media type của body gửi lên (JSON), còn **`Accept`** mô tả kiểu biểu diễn client muốn nhận trong response (PDF). Nếu endpoint không hỗ trợ media type của request, có thể trả `415 Unsupported Media Type`. Nếu response không thể đáp ứng ràng buộc `Accept`, có thể trả `406 Not Acceptable` theo chính sách thương lượng của server.

Không nên tạo một header như `X-Response-Format: pdf` để thay `Accept` khi không có lý do rõ ràng. Header tùy biến có thể cần thiết cho hợp đồng riêng, nhưng cần tài liệu hóa, đặt giới hạn và xử lý nhất quán giữa các thành phần.

### 5.2. Điều kiện sửa dữ liệu nên là precondition, không phải query “phiên bản”

```http
PATCH /v1/orders/o-149 HTTP/1.1
Host: api.example.test
If-Match: "order-v7"
Content-Type: application/merge-patch+json

{"note":"Đã xác nhận"}
```

Server kiểm tra validator của tài nguyên. Nếu đã đổi sang ETag khác, `If-Match` không còn thỏa và server thường trả `412 Precondition Failed` mà không áp dụng thay đổi. Đây là ví dụ điển hình về **điều kiện HTTP** cần giữ trong header, trong khi **dữ liệu cập nhật** vẫn nằm trong body.

Đặt `?expectedVersion=7` cũng có thể tạo cơ chế ứng dụng tương tự, nhưng client, proxy và các thư viện HTTP **không tự biết** đó là một precondition chuẩn. Nếu dùng cách riêng, phải có hợp đồng và xử lý riêng; không thể mặc nhiên mong hành vi `If-Match`.

### 5.3. Header có giới hạn và không phải nơi cất bí mật an toàn tuyệt đối

- Header quá lớn có thể bị proxy/server chặn, chẳng hạn `431 Request Header Fields Too Large`.
- Giá trị field phải theo cú pháp riêng và không được chèn CR/LF chưa kiểm soát để tạo field khác (*header injection*).
- `Authorization` và `Cookie` có thể bị ghi vào log/traces nếu hệ thống cấu hình sai; phải redaction và bảo vệ kết nối bằng HTTPS.
- Field do client cung cấp, kể cả `X-Tenant-Id`, **không chứng minh danh tính hoặc quyền truy cập**. Nếu tenant được xác định qua header, server vẫn cần ràng buộc giá trị đó với người dùng/token đã xác thực.
- Không tự lặp hoặc gộp các header theo cách ngẫu nhiên. Quy tắc nhiều giá trị phụ thuộc định nghĩa từng field.

## 6. Body để mang biểu diễn, tập thao tác và dữ liệu nhiều cấu trúc

Khi dữ liệu không chỉ nhằm định vị hay mô tả request mà là **nội dung cần tạo, thay thế, cập nhật hoặc xử lý**, body thường phù hợp nhất.

### 6.1. Tạo đơn hàng

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"customerId":"c-12","items":[{"sku":"sku-7","quantity":2}]}
```

Đường dẫn `/v1/orders` là **tập đơn hàng**; body là một **đề nghị tạo đơn** với dữ liệu có cấu trúc. Server quyết định có chấp nhận tạo hay không sau khi kiểm tra schema, tồn kho, giá và phân quyền. Nếu tạo thành công, có thể trả `201 Created` và `Location` chỉ URI tài nguyên mới, theo hợp đồng API.

Không nên đưa toàn bộ nội dung đơn vào query như `?sku=sku-7&quantity=2&...` chỉ vì việc đọc tham số thuận tiện hơn. Cách này tăng độ dài URL, khó mô tả cấu trúc lồng nhau, dễ lộ dữ liệu và trộn lẫn danh tính tài nguyên với payload.

### 6.2. PUT thay thế, PATCH thay đổi một phần

`PUT /v1/orders/o-149` thường yêu cầu thay thế trạng thái tài nguyên đích bằng biểu diễn được gửi, theo hợp đồng endpoint. `PATCH /v1/orders/o-149` yêu cầu áp dụng tài liệu thay đổi một phần. Hai method có ngữ nghĩa khác nhau; **cùng truyền JSON body không khiến chúng tương đương**.

```http
PATCH /v1/orders/o-149 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json
If-Match: "order-v7"

{"deliveryNote":"Để trước cửa"}
```

Trong JSON Merge Patch, body mô tả thay đổi theo quy tắc của media type `application/merge-patch+json`; không được mặc định mọi body JSON với `PATCH` đều là JSON Merge Patch. Một số API sử dụng `application/json-patch+json` với danh sách thao tác JSON Patch, có cấu trúc và semantics khác.

**Idempotency** là thuộc tính ngữ nghĩa method: `PUT` được xác định là idempotent đối với hiệu ứng dự định; `PATCH` không mặc định idempotent (dù một tài liệu patch cụ thể có thể tạo hiệu ứng idempotent); `POST` không mặc định idempotent. Việc retry còn cần xét lỗi mạng, trạng thái request trước đó và quy tắc ứng dụng.

### 6.3. Biểu mẫu và tệp

Body cũng là vị trí phù hợp để gửi:

| Dữ liệu | Media type thường dùng | Ví dụ sử dụng |
|---|---|---|
| Biểu mẫu đơn giản | `application/x-www-form-urlencoded` | `name=Minh&city=Da+Nang` trong body theo quy tắc form. |
| Biểu mẫu có tệp | `multipart/form-data` | Part `file` chứa dữ liệu, part `description` chứa mô tả. |
| JSON có cấu trúc | `application/json` | Danh sách mặt hàng, cấu hình, đối tượng nghiệp vụ. |
| Tệp nhị phân đơn lẻ | `application/octet-stream` hoặc media type chuyên biệt | Upload ảnh, báo cáo hoặc dữ liệu binary. |

Ví dụ lệnh upload trong môi trường kiểm thử:

```bash
curl -i \
  -F 'description=Bao cao thang' \
  -F 'file=@./report.pdf;type=application/pdf' \
  'http://localhost:8080/v1/documents'
```

Khi dùng `curl -F`, công cụ tự tạo boundary và `Content-Type: multipart/form-data; boundary=...` thích hợp; không tự ghi header multipart thiếu boundary. Server vẫn phải giới hạn kích thước file, kiểm tra nội dung và lưu trữ an toàn. `./report.pdf` là **đường dẫn giả định** trên máy thực hành.

### 6.4. Không xem body là nơi né toàn bộ quy tắc HTTP

Body có giới hạn kích thước, kiểu dữ liệu, framing và schema. HTTP/1.1 có quy tắc xác định độ dài bằng `Content-Length` hoặc `Transfer-Encoding: chunked` trong các trường hợp tương ứng. Không gửi đồng thời `Content-Length` và `Transfer-Encoding` trong cùng request HTTP/1.1; các thành phần phân tích khác nhau có thể gây lỗi truyền tải nghiêm trọng. HTTP/2/3 dùng DATA frames; không dùng chunked transfer coding của HTTP/1.1.

Body **không tự an toàn hơn URL**: proxy, server hoặc hệ thống quan sát vẫn có thể ghi nội dung nếu cấu hình không phù hợp. Đảm bảo dùng TLS, kiểm tra kích thước, parser, schema và phân quyền. `Content-Length` tính theo **byte content được truyền**, không theo số ký tự hiển thị.

## 7. Tác động của vị trí dữ liệu lên cache, redirect và retry

Một quyết định nhìn như “đổi query sang header cho gọn” có thể làm đổi cách cache nhận diện request. Một quyết định “đổi GET sang POST để nhận JSON body” có thể làm thay đổi hành vi retry và caching mặc định.

### 7.1. Cache nhìn target URI và header lựa chọn biểu diễn

Hai request này thường là hai cache key khác nhau vì query khác nhau:

```http
GET /v1/products?page=1 HTTP/1.1
Host: api.example.test

```

```http
GET /v1/products?page=2 HTTP/1.1
Host: api.example.test

```

Trong cache HTTP, khóa chính thường dựa trên **method và target URI**, cùng những quy tắc cache áp dụng. Target URI bao gồm scheme, authority, path và query. Nếu cache tự bỏ query, có thể trộn kết quả trang 1 và trang 2.

Khi chuyển lựa chọn ngôn ngữ từ `?lang=vi` sang `Accept-Language: vi`, target URI có thể **không đổi**. Nếu server chọn biểu diễn theo header, response có thể cần `Vary: Accept-Language` để cache phân biệt biến thể tương ứng:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: public, max-age=300
Vary: Accept-Language

```

Ví dụ chỉ minh họa response headers, không hiển thị body. **`Vary` là response field**, không phải query. Trường hợp có dữ liệu cá nhân hay response phụ thuộc `Authorization`/cookie cần thiết kế chính sách cache riêng cẩn thận, thường dùng `private` hoặc `no-store` tùy yêu cầu; không mặc định cho phép shared cache phục vụ dữ liệu của người này cho người khác.

**Query không tự khiến request “không cache được”**: caching phụ thuộc method, status, các trường điều khiển cache và quy tắc triển khai. Ngược lại, chuyển sang `POST` body không làm mọi cache HTTP tự nhận biết body là một phần của khóa cache; không nên mặc định cache thông thường sẽ phân biệt hai POST có cùng target URI nhưng body khác nhau.

### 7.2. Redirect bảo toàn ý định xử lý

Khi server trả `Location` trong response redirect, client có thể tạo request **mới** đến target URI khác. Với `303 See Other`, client thường thực hiện `GET` đến tài nguyên được chỉ ra để lấy kết quả; với `307` và `308`, semantics redirect yêu cầu giữ method, và khi gửi lại body phải xét khả năng phát lại content. Vì vậy, **việc để payload trong body và chọn method** có ảnh hưởng tới khả năng theo redirect đúng cách.

Nếu request có token trong query, đường dẫn redirect, log hoặc URL được chia sẻ có thể làm lộ dữ liệu nhạy cảm. Đưa dữ liệu xác thực vào header thích hợp qua HTTPS và thiết kế việc chuyển tiếp thông tin xác thực giữa các origin một cách cẩn trọng.

### 7.3. Retry không chỉ nhìn dữ liệu ở đâu

Giả sử client gửi:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"customerId":"c-12","items":[{"sku":"sku-7","quantity":2}]}
```

Nếu kết nối bị mất trước khi client thấy response, **không thể suy ra server chưa tạo đơn**. Gửi lại cùng request có thể tạo đơn trùng. Một số API hỗ trợ idempotency key ở HTTP field để xử lý lặp:

```text
Idempotency-Key: order-request-8e73f
```

Giá trị này có tác dụng **chỉ khi server có hợp đồng và triển khai chống lặp phù hợp**, bao gồm phạm vi, thời gian lưu, xử lý request khác body và kết quả trả lại. Header không tự biến `POST` thành idempotent theo ngữ nghĩa chuẩn. Với `PUT`, ngữ nghĩa idempotent hỗ trợ đánh giá retry, nhưng client vẫn phải xét precondition, hiệu ứng ngoại vi và quy định API.

## 8. Quy tắc an toàn và khả năng tương thích

### 8.1. Không đặt bí mật vào URL chỉ vì dễ truyền

Tránh URL như:

```text
https://api.example.test/v1/profile?access_token=secret-123
https://api.example.test/reset-password?password=newSecret
```

Ngay cả với HTTPS, URL vẫn có thể xuất hiện trong lịch sử, access log, hệ thống theo dõi, bản sao thao tác và liên kết chia sẻ. Trong bối cảnh browser, chính sách referrer quyết định khi nào URL có thể được gửi đi qua `Referer`. Dùng cơ chế xác thực phù hợp, ví dụ `Authorization: Bearer ...` trên HTTPS, và luôn cấu hình **redaction** cho các header/body nhạy cảm. Một số quy trình bắt buộc dùng token dùng một lần trong URL (ví dụ xác nhận email hoặc signed URL): phải giới hạn phạm vi, thời hạn, số lần sử dụng và rủi ro lộ token thay vì mặc định chúng an toàn.

### 8.2. Dữ liệu ở header cũng là đầu vào không đáng tin

Không dùng `X-Role: admin` hoặc `X-Tenant-Id: t-1` từ client để tự cấp quyền. Nếu một reverse proxy cấp metadata xác thực qua header, backend phải biết **proxy nào đáng tin**, bảo đảm proxy loại bỏ header giả do client gửi và truyền thông nội bộ được bảo vệ.

Trên cùng nguyên tắc, `Host` và `:authority` được dùng chọn đích, không chứng minh danh tính người dùng. `Origin` mô tả ngữ cảnh nguồn của request (thường liên quan CORS), **không thay thế** `Authorization`.

### 8.3. Hiểu giới hạn trước khi quyết định

| Trường hợp | Triệu chứng khả dĩ | Bài học về vị trí dữ liệu |
|---|---|---|
| Dồn JSON lớn vào URL | `414 URI Too Long` | Body phù hợp với payload lớn/cấu trúc phức tạp. |
| Dồn hàng nghìn tham số vào header | `431 Request Header Fields Too Large` | Header để mang metadata, không phải danh sách dữ liệu dài. |
| Gửi content quá lớn | `413 Content Too Large` | Body có giới hạn; cân nhắc upload theo từng phần theo hợp đồng ứng dụng. |
| Khai JSON nhưng gửi form | `415 Unsupported Media Type` hoặc `400` | `Content-Type` phải phản ánh content và parser được hỗ trợ. |
| Gửi `Accept` quá hạn chế | `406 Not Acceptable` | `Accept` điều khiển lựa chọn biểu diễn response. |
| ETag đã thay đổi khi cập nhật | `412 Precondition Failed` | Dùng `If-Match` đúng ngữ nghĩa. |
| Input đúng JSON nhưng sai nghiệp vụ | `422 Unprocessable Content` hoặc mã lỗi phù hợp | Body vẫn phải được validate. |
| Gọi resource sai host/path | `404`, `421` hoặc lỗi định tuyến khác | Kiểm tra authority, target URI và tuyến proxy. |

Mã status chỉ là gợi ý khoanh vùng nguyên nhân. Nếu DNS, TLS handshake hoặc kết nối hỏng trước khi nhận response, có thể **không có HTTP status code** nào. Quan sát cả URL, request fields, content, response và bối cảnh kết nối.

## 9. Ví dụ thực hành trong Java Spring Boot

Spring MVC giúp thể hiện rõ bốn vị trí bằng annotation khác nhau. Ví dụ sau **minh họa hợp đồng HTTP và cách bind input**; `OrderService`, `OrderView` và `OrderPatch` là các kiểu ứng dụng phải tự định nghĩa, và phần xác thực/phân quyền vẫn cần cấu hình riêng:

```java
@RestController
@RequestMapping("/v1/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    // Path chọn tập tài nguyên; query chọn cách lọc và phân trang.
    @GetMapping
    List<OrderView> list(
            @RequestParam(required = false) String status,
            @RequestParam(defaultValue = "20") int pageSize) {
        return service.list(status, pageSize);
    }

    // Path nhận diện đơn; If-Match kiểm soát cập nhật;
    // body là tài liệu thay đổi có kiểu được công bố.
    @PatchMapping(
        path = "/{orderId}",
        consumes = "application/merge-patch+json"
    )
    ResponseEntity<OrderView> patch(
            @PathVariable String orderId,
            @RequestHeader("If-Match") String etag,
            @RequestBody OrderPatch change) {
        return service.patch(orderId, etag, change);
    }
}
```

Các annotation có vai trò:

| Annotation | Nguồn dữ liệu | Ngữ nghĩa |
|---|---|---|
| `@PathVariable` | Biến trong path | Định danh tài nguyên, như `orderId`. |
| `@RequestParam` | Query parameter (trong trường hợp GET minh họa) | Lọc/phân trang, có thể tùy chọn và có default. |
| `@RequestHeader` | HTTP field | Metadata, điều kiện hoặc thông tin giao tiếp như `If-Match`. |
| `@RequestBody` | Content của request | Payload cần parse và validate theo media type. |

Một số trường hợp Spring MVC còn bind form parameters qua `@RequestParam`; đừng đồng nhất annotation với toàn bộ ngữ nghĩa wire. **Ý nghĩa API phải xuất phát từ hợp đồng HTTP trước khi chọn annotation**. Với ví dụ này, implementation của `service.patch` phải xác minh ETag đúng cách và thực thi atomically để tránh race condition; annotation `@RequestHeader` chỉ đọc giá trị, **không tự áp dụng HTTP precondition**.

Lưu ý `@RequestBody OrderPatch` không tự khiến body là JSON Merge Patch chuẩn: kiểu dữ liệu và cách áp dụng patch phải tuân thủ quy tắc của media type `application/merge-patch+json`. Nếu API không triển khai semantics Merge Patch, nên dùng media type và hợp đồng body khác cho đúng thực tế.

### 9.1. Thử các vị trí bằng `curl`

Các lệnh dưới đây chỉ có ý nghĩa thực thi khi bạn có API thử nghiệm tại `http://localhost:8080` và định nghĩa các endpoint tương ứng.

**Đọc danh sách với query:**

```bash
curl --http1.1 -i \
  -H 'Accept: application/json' \
  'http://localhost:8080/v1/orders?status=paid&pageSize=20'
```

**Sửa đơn bằng path + header + body:**

```bash
curl --http1.1 -i \
  -X PATCH \
  -H 'If-Match: "order-v7"' \
  -H 'Content-Type: application/merge-patch+json' \
  --data-binary '{"deliveryNote":"Giao buổi sáng"}' \
  'http://localhost:8080/v1/orders/o-149'
```

**Gửi truy vấn phức tạp bằng body nếu API định nghĩa endpoint tìm kiếm:**

```bash
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  --data-binary '{"statuses":["paid","shipped"],"pageSize":50}' \
  'http://localhost:8080/v1/orders/search'
```

Lệnh cuối thường dùng `POST` vì `curl --data-binary` tự chọn `POST` khi chưa chỉ định method; nó yêu cầu backend triển khai endpoint `/search` riêng, không được hỗ trợ tự động bởi controller minh họa.

Kiểm tra log/traces nên cho biết method, target URI, status, độ dài payload và các header cần thiết, **không ghi token, cookie hay dữ liệu cá nhân**. Nếu dùng HTTP/2/3, method/authority/path được thể hiện bằng pseudo-header và content DATA frames thay vì request-line văn bản HTTP/1.1; **quyết định ngữ nghĩa vẫn giữ nguyên**.

## 10. Bài tập tình huống và đáp án

### Bài 1 — Lọc danh sách theo trạng thái

Ứng dụng muốn hiển thị trang hai của các đơn đã thanh toán. Chọn giữa:

- A: `GET /v1/orders/paid/page/2`
- B: `GET /v1/orders?status=paid&page=2`
- C: `POST /v1/orders` với body `{"status":"paid","page":2}`

**Đáp án:** **B** là lựa chọn tự nhiên nhất nếu `paid` và `page` chỉ là tiêu chí lọc/phân trang của **tập đơn hàng**. A vẫn có thể hợp lệ nếu API xác định mỗi trang/lọc là tài nguyên path riêng, nhưng làm path kém linh hoạt khi bộ lọc thay đổi. C dễ gây nhầm endpoint tạo đơn với thao tác tìm kiếm; nếu cần body tìm kiếm phức tạp, hãy định nghĩa endpoint riêng như `POST /v1/orders/search`.

### Bài 2 — Chọn vị trí access token

Client đang gửi `GET /profile?token=abc123`. Có nên di chuyển token vào path `/profile/abc123` để tránh query không?

**Đáp án:** **Không.** Path và query đều là thành phần URL, đều có thể bị log hoặc chia sẻ. Với cơ chế bearer token thông dụng, dùng `Authorization: Bearer ...` qua HTTPS; che header nhạy cảm trong log và xác minh quyền trên server. Vị trí header làm đúng ngữ nghĩa xác thực, **không phải** tấm khiên bảo mật tự động.

### Bài 3 — Chọn ngôn ngữ qua query hay header

Một trang tài liệu hỗ trợ tiếng Việt và tiếng Anh. Nên dùng `?lang=vi` hay `Accept-Language: vi`?

**Đáp án:** Cả hai có thể hợp lý **theo hợp đồng**. Dùng `?lang=vi` khi muốn URL trực tiếp dẫn đến biến thể ngôn ngữ rõ ràng, dễ bookmark/chia sẻ. Dùng `Accept-Language` khi ngôn ngữ chỉ là sở thích thương lượng được server lựa chọn; response cache nên dùng `Vary: Accept-Language` nếu header này ảnh hưởng biểu diễn. Có thể cho query override header theo quy tắc được tài liệu hóa.

### Bài 4 — Cập nhật khi bản ghi có thể thay đổi đồng thời

Client đọc đơn hàng có ETag `"order-v7"`, muốn đổi ghi chú nhưng không ghi đè thay đổi của người khác. Đặt ID, validator, ghi chú và media type ở đâu?

**Đáp án:** ID trong path `/orders/o-149`; validator trong `If-Match: "order-v7"`; ghi chú mới trong body; media type phù hợp trong `Content-Type`. Nếu ETag khác, server nên không áp dụng thay đổi và thường trả `412 Precondition Failed`.

### Bài 5 — Bộ lọc tìm kiếm có hơn một trăm điều kiện

Một API có bộ lọc rất lớn và client đề xuất gửi JSON trong body của `GET` để tận dụng việc đọc bằng GET. Hướng xử lý?

**Đáp án:** Content trong `GET` không có ngữ nghĩa chung và có nguy cơ không tương thích với proxy/client. Cân nhắc thu gọn cú pháp query nếu còn hợp lý hoặc thiết kế `POST /search` với JSON body và hợp đồng rõ rằng thao tác chỉ đọc, cache/retry được quản lý như thế nào. Không tự kết luận POST sẽ được cache hoặc tự động retry an toàn.

### Bài 6 — Header “quyền quản trị”

Client thêm `X-Role: admin` để yêu cầu API trả tất cả đơn hàng. Có được tin giá trị đó không?

**Đáp án:** Không. Header do client gửi là đầu vào không đáng tin. Server phải xác thực danh tính và kiểm tra quyền theo token/phiên và chính sách; chỉ tin metadata phân quyền do một proxy đáng tin cấp nếu toàn bộ đường đi, quy tắc loại bỏ header giả và kiểm tra backend được thiết kế phù hợp.

### Bài 7 — Tìm lỗi cache

Hai request `GET /products?category=books` và `GET /products?category=games` trả nhầm cùng một danh sách ở CDN. Nên kiểm tra gì?

**Đáp án:** Kiểm tra CDN/proxy có phân biệt **query trong target URI** khi tạo cache key hay không, cùng các chính sách chuẩn hóa query và response cache directives. Nếu có tham số chọn biến thể qua header như `Accept-Language` thì cần xem response `Vary`. Không vội chuyển `category` sang body: điều đó có thể làm mất khả năng dùng GET/cache thông thường mà chưa sửa nguyên nhân cấu hình.

## 11. Checklist thiết kế request trước khi công bố API

| Câu hỏi kiểm tra | Dấu hiệu một thiết kế dễ hiểu |
|---|---|
| Tài nguyên đích đã rõ chưa? | Path và authority xác định đúng đích, method diễn đạt thao tác. |
| Bộ lọc và tùy chọn được định nghĩa chưa? | Query có kiểu/giá trị mặc định/ràng buộc rõ, xử lý tham số lặp được tài liệu hóa. |
| Metadata có dùng đúng HTTP field không? | `Accept`, `Content-Type`, `Authorization`, `If-Match` được dùng đúng nhiệm vụ. |
| Body có đúng kiểu và schema không? | Media type, cấu trúc và validation được thỏa thuận; không ép dữ liệu lớn vào URL/header. |
| Có rủi ro dữ liệu nhạy cảm không? | Không đưa bí mật vào URL tùy tiện; TLS, phân quyền và redaction được áp dụng. |
| Cache có phân biệt đúng biến thể không? | Target URI, `Vary` và cache directives phản ánh dữ liệu ảnh hưởng response. |
| Retry/redirect có bảo toàn ý định không? | Method, idempotency/precondition và khả năng phát lại body được cân nhắc. |
| Proxy và HTTP/2/3 có hiểu nhất quán không? | Authority, path/query, fields và body được giữ đúng ngữ nghĩa qua các chặng. |

## Ghi nhớ

**Chọn vị trí dữ liệu là một quyết định thiết kế giao thức**, không đơn thuần là tiện viết code: **path** nhận diện đích, **query** diễn đạt tiêu chí/tùy chọn, **HTTP fields** mang metadata và điều kiện giao tiếp, **body** mang dữ liệu cần xử lý. Method, authority và chính sách xác thực tạo nên ngữ cảnh để server diễn giải tất cả các phần ấy.

Trong các trường hợp có nhiều phương án hợp lý, hãy đánh giá rõ **URL chia sẻ, cache, mức lộ dữ liệu, giới hạn kích thước, tính nhất quán của client/proxy, khả năng retry và schema**. Một hợp đồng HTTP dễ hiểu giúp hệ thống request–response hoạt động đúng ngữ nghĩa trên HTTP/1.1, HTTP/2 và HTTP/3.

**Tài liệu chuẩn tham khảo:** RFC 9110 (*HTTP Semantics*: methods, fields, content, conditional requests, status codes); RFC 9111 (*HTTP Caching*); RFC 9112 (*HTTP/1.1*); RFC 3986 (*URI Generic Syntax*); RFC 7396 (*JSON Merge Patch*); RFC 6902 (*JSON Patch*); RFC 7578 (*multipart/form-data*); RFC 9113 (*HTTP/2*) và RFC 9114 (*HTTP/3*).
