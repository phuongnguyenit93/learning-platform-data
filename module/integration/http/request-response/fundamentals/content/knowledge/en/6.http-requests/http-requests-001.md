# Phương thức, đích yêu cầu và thông tin điều khiển

Trong hành trình **HTTP request–response**, một request phải trả lời được ba câu hỏi: **client muốn làm gì**, **muốn tác động đến tài nguyên nào** và **muốn server xử lý yêu cầu trong những điều kiện nào**. Ba nhóm thông tin tương ứng là **phương thức (method)**, **đích yêu cầu (request target)** và **thông tin điều khiển (request control information)**. Hiểu đúng chúng giúp client và server giao tiếp theo ngữ nghĩa HTTP, kể cả khi request đi qua proxy, cache hoặc dùng HTTP/2, HTTP/3.

Đây là nền tảng của chủ đề **Yêu cầu HTTP** trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`: đọc thông điệp, phân tích URL, method, status code, header, body, cache, redirect và lỗi truyền tải. Bài này tập trung vào cách **mô tả và diễn giải một request**; các kỹ thuật chuyên sâu về từng phương thức, cache hay content negotiation có thể được học tiếp sau đó.

## 1. Nhìn một request như một hợp đồng giao tiếp

Ví dụ client muốn chỉnh số lượng của một mặt hàng trong giỏ hàng. Dạng thông điệp minh họa qua HTTP/1.1:

```http
PATCH /api/v1/carts/123/items/sku-17 HTTP/1.1
Host: api.example.test
Accept: application/json
Content-Type: application/merge-patch+json
If-Match: "item-v7"
Content-Length: 14

{"quantity":2}
```

| Thành phần | Giá trị trong ví dụ | Ý nghĩa |
|---|---|---|
| Method | `PATCH` | Yêu cầu sửa một phần trạng thái tài nguyên |
| Request target | `/api/v1/carts/123/items/sku-17` | Chỉ ra tài nguyên được nhắm đến trên server |
| Phiên bản thông điệp | `HTTP/1.1` | Cho biết cách biểu diễn request trên kết nối HTTP/1.1 |
| `Host` | `api.example.test` | Xác định máy chủ/virtual host đích |
| `Accept` | `application/json` | Client muốn nhận phản hồi với kiểu biểu diễn JSON |
| `Content-Type` | `application/merge-patch+json` | Body gửi lên là một tài liệu JSON Merge Patch |
| `If-Match` | `"item-v7"` | Chỉ áp dụng thay đổi nếu phiên bản hiện tại của tài nguyên phù hợp ETag này |
| `Content-Length` | `14` | Body chứa đúng 14 byte trong ví dụ |
| Body | `{"quantity":2}` | Dữ liệu để thực hiện thao tác được yêu cầu |

Một cách đọc nhanh: **“Hãy PATCH tài nguyên này, theo định dạng body này, với điều kiện ETag vẫn là `item-v7`; tôi muốn phản hồi JSON.”** Server kiểm tra cú pháp, định tuyến, quyền truy cập, điều kiện cập nhật, xử lý body rồi mới quyết định trả `200`, `204`, `412`, `415` hay mã phù hợp khác. Status code thuộc về **response**, không nằm trong request.

> Các dòng hiển thị ở đây là biểu diễn dễ đọc. Trên HTTP/1.1, start-line và header được phân cách bằng CRLF (`\r\n`), một dòng trống kết thúc phần header; độ dài body được tính theo **byte**, không theo số ký tự hiển thị. Domain `example.test` là ví dụ, không phải API đang hoạt động.

## 2. Method: client đang yêu cầu thao tác gì?

Method là token ở đầu request-line HTTP/1.1, chẳng hạn `GET` hoặc `POST`. Nó mô tả **ngữ nghĩa mong muốn** của thao tác, không chỉ là tên hàm do lập trình viên đặt. Client và server cần thống nhất cách dùng method để cache, proxy, trình duyệt, bộ kiểm thử và cơ chế retry có thể ứng xử đúng.

| Method | Mục đích thông thường | Safe? | Idempotent? | Ví dụ |
|---|---|---|---|---|
| `GET` | Lấy biểu diễn hiện tại của tài nguyên | Có | Có | `GET /products/42` |
| `HEAD` | Lấy metadata như `GET`, nhưng response không có body | Có | Có | `HEAD /manual.pdf` |
| `POST` | Gửi dữ liệu để tài nguyên đích xử lý theo quy tắc riêng | Không mặc định | Không mặc định | `POST /orders` |
| `PUT` | Tạo/thay thế trạng thái tài nguyên đích bằng biểu diễn gửi lên | Không | Có | `PUT /profiles/42` |
| `PATCH` | Áp dụng tập thay đổi một phần lên tài nguyên đích | Không | Không mặc định | `PATCH /profiles/42` |
| `DELETE` | Yêu cầu xóa liên kết/trạng thái tài nguyên đích | Không | Có | `DELETE /cart/items/42` |
| `OPTIONS` | Hỏi server về các tùy chọn giao tiếp với đích | Có | Có | `OPTIONS /orders` |
| `TRACE` | Chẩn đoán theo cơ chế loop-back HTTP | Có | Có | `TRACE /` |
| `CONNECT` | Yêu cầu trung gian thiết lập tunnel tới địa chỉ đích | Không | Không | `CONNECT example.test:443` |

**Safe** nghĩa là client không *yêu cầu* thay đổi trạng thái như mục đích chính. Server vẫn có thể ghi log, thống kê hoặc đo lưu lượng khi xử lý `GET`; điều đó không tự biến `GET` thành phương thức sửa dữ liệu. **Idempotent** nghĩa là thực hiện cùng một yêu cầu giống hệt nhiều lần có **hiệu ứng dự định trên trạng thái server** tương đương thực hiện một lần. Nó không yêu cầu các response phải có status hoặc body giống hệt nhau: `DELETE` lần đầu có thể trả `204`, lần sau trả `404`, trong khi trạng thái cuối cùng vẫn là “không còn tài nguyên”.

Ba phân biệt dễ nhầm:

- `POST /orders` gửi cùng body hai lần **có thể tạo hai đơn hàng**. Nếu API hỗ trợ `Idempotency-Key`, đó là hợp đồng bổ sung ở tầng ứng dụng; bản thân `POST` không tự nhiên trở thành idempotent.
- `PUT /profiles/42` có nghĩa thay thế trạng thái tài nguyên theo hợp đồng của server; `PATCH /profiles/42` mô tả thay đổi một phần. Một lệnh `PATCH` cụ thể *có thể* được thiết kế idempotent, nhưng không nên mặc định mọi `PATCH` đều như vậy.
- `GET /orders/42` nên dùng để đọc. Dùng `GET /orders/42/cancel` để hủy đơn vi phạm kỳ vọng về safe method, khiến crawler, prefetcher hoặc cache có thể kích hoạt thao tác ngoài ý muốn.

Tên method **phân biệt chữ hoa/chữ thường** theo HTTP: `GET` là method chuẩn; `get` hoặc `Get` là token khác và không thể mặc nhiên xem là tương đương. Nếu server hiểu method nhưng tài nguyên đích không cho phép method đó, phản hồi thường là **`405 Method Not Allowed`** kèm `Allow` cho biết các method được hỗ trợ. Nếu server không nhận ra hoặc không hỗ trợ chức năng của method, **`501 Not Implemented`** có thể phù hợp hơn. Quyền được thực hiện thao tác là kiểm tra riêng: method hợp lệ không đồng nghĩa client được cấp quyền.

## 3. Request target: request đang hướng đến đâu?

Người dùng thường bắt đầu bằng URL đầy đủ, ví dụ:

```text
https://api.example.test:443/products/42?currency=VND#reviews
|https| |api.example.test:443| |/products/42| |currency=VND| |reviews|
 scheme       authority          path        query       fragment
```

Phần `scheme` cho biết giao thức truy cập (`http`/`https`); `authority` chứa host và có thể có port; `path` định vị đường dẫn; `query` mang các tham số; `fragment` là mốc điều hướng ở phía client. **Fragment (`#reviews`) không được gửi trong HTTP request target**. Với một request trực tiếp dùng HTTP/1.1, client thường gửi:

```http
GET /products/42?currency=VND HTTP/1.1
Host: api.example.test

```

Đích yêu cầu không nhất thiết là toàn bộ URL. HTTP/1.1 có bốn dạng **request-target** quan trọng:

| Dạng | Ví dụ request-line | Dùng khi nào |
|---|---|---|
| **Origin-form** | `GET /products/42?currency=VND HTTP/1.1` | Request thông thường gửi tới origin server hoặc qua reverse proxy |
| **Absolute-form** | `GET http://shop.example.test/products HTTP/1.1` | Request gửi đến HTTP forward proxy theo cách truyền thống |
| **Authority-form** | `CONNECT api.example.test:443 HTTP/1.1` | Yêu cầu proxy tạo tunnel đến `host:port` |
| **Asterisk-form** | `OPTIONS * HTTP/1.1` | Hỏi tùy chọn của server nói chung, thay vì một tài nguyên có path cụ thể |

Trong **origin-form**, request target bắt đầu bằng `/`; khi URL không có path, client dùng `/` làm path khi gửi request. Query bắt đầu sau dấu `?`, là một phần của request target; server có thể dùng nó để lọc, tìm kiếm, phân trang nhưng ngữ nghĩa từng tham số do ứng dụng định nghĩa. `%2F`, `%20` và các chuỗi percent-encoded cần được xử lý cẩn thận: không tự ý giải mã, ghép nối hoặc chuẩn hóa đường dẫn theo cách làm thay đổi tài nguyên đích. Dấu `+` chỉ mang nghĩa dấu cách trong một số quy ước mã hóa form/query, **không phải quy tắc chung cho mọi thành phần URI**.

Trong **absolute-form**, proxy nhận URI đầy đủ để biết origin cần chuyển tiếp. Với **authority-form**, `CONNECT` dùng host và port, không dùng path như một request đọc tài nguyên thông thường. Với **asterisk-form**, `OPTIONS *` nhắm đến server nói chung, còn `OPTIONS /orders` hỏi về tài nguyên `/orders`.

### Vai trò của `Host` và `:authority`

Ở HTTP/1.1, header `Host` là bắt buộc đối với request thông thường; nó giúp server chọn đúng website khi nhiều virtual host cùng chia sẻ IP và cổng. `Host` trong ví dụ không cần ghi `:443` khi đó là cổng mặc định của HTTPS, nhưng phải thể hiện cổng nếu cổng khác mặc định là một phần của authority. Server cần xử lý thận trọng `Host` không hợp lệ hoặc xung đột với request target, nhất là sau proxy.

HTTP/2 và HTTP/3 **giữ nguyên ý nghĩa method, target và header**, nhưng không gửi request-line `GET /... HTTP/1.1` như một chuỗi văn bản. Thông tin điều khiển được biểu diễn qua **pseudo-header fields** trong header block, chẳng hạn:

```http
:method: GET
:scheme: https
:authority: api.example.test
:path: /products/42?currency=VND
accept: application/json
```

Đây là cách **minh họa logic** của header block, không phải dữ liệu văn bản nguyên trạng trên wire: HTTP/2 dùng nén header HPACK, HTTP/3 dùng QPACK. Pseudo-header phải đứng trước header thông thường. `:path` chứa path và query, không chứa fragment. `CONNECT` chuẩn là trường hợp đặc biệt về pseudo-header; không nên suy ra mọi request HTTP/2 đều có đủ bốn trường trên. Tên header thông thường phải ở dạng chữ thường trong HTTP/2/3.

### Request target không đồng nhất với định tuyến ứng dụng

Client gửi `GET /products/42?currency=VND`, nhưng máy chủ vẫn cần lần lượt xác định virtual host, route, resource, quyền truy cập và cách tạo biểu diễn. Có thể cùng một path nhưng `GET /products/42` đọc sản phẩm, `DELETE /products/42` yêu cầu xóa. Một reverse proxy có thể ánh xạ URL ngoài vào path nội bộ khác; đó là **hành vi triển khai của hệ thống**, không làm thay đổi khái niệm method và request target trong thông điệp phía client.

## 4. Thông tin điều khiển: các điều kiện server phải cân nhắc

Trong HTTP, header không phải tất cả đều “điều khiển” theo cùng một cách: có header dùng để định tuyến, mô tả body, đàm phán biểu diễn, kiểm soát điều kiện truy cập, xác thực hoặc điều khiển kết nối. Điều quan trọng là hiểu **header yêu cầu server làm gì** thay vì chỉ thuộc lòng tên header.

| Nhóm | Header request tiêu biểu | Câu hỏi mà header giải quyết |
|---|---|---|
| Chọn máy chủ/nguồn gửi | `Host`, `Origin` | Request đến host nào? Request bắt nguồn từ origin nào? |
| Đàm phán response | `Accept`, `Accept-Language`, `Accept-Encoding` | Client chấp nhận kiểu nội dung, ngôn ngữ, cách mã hóa biểu diễn nào? |
| Mô tả request body | `Content-Type`, `Content-Encoding`, `Content-Length` | Body là loại dữ liệu gì, được mã hóa ra sao và có bao nhiêu byte? |
| Yêu cầu có điều kiện | `If-Match`, `If-None-Match`, `If-Modified-Since`, `If-Unmodified-Since` | Chỉ xử lý nếu phiên bản/trạng thái tài nguyên thỏa điều kiện nào? |
| Lấy một phần tài nguyên | `Range`, `If-Range` | Client muốn nhận phần byte nào của biểu diễn? |
| Cache | `Cache-Control` | Cache phải tái xác thực hay có giới hạn lưu trữ/sử dụng gì? |
| Danh tính/quyền | `Authorization`, `Cookie` | Client đưa thông tin xác thực hoặc trạng thái phiên nào? |
| Tương tác với server | `Expect`, `Prefer` | Client muốn chờ tín hiệu trước khi gửi body hoặc đề xuất cách xử lý nào? |

### 4.1. `Accept` khác `Content-Type`

Đây là nhầm lẫn thường gây `406` và `415`:

```http
POST /reports HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/pdf
Content-Length: 16

{"reportId":123}
```

- **`Content-Type: application/json`** mô tả body client **đang gửi lên**.
- **`Accept: application/pdf`** yêu cầu server cân nhắc trả về biểu diễn **PDF**.
- Nếu server không hỗ trợ kiểu body JSON cho thao tác đó, `415 Unsupported Media Type` có thể phù hợp. Nếu server không tạo được biểu diễn chấp nhận được theo `Accept`, `406 Not Acceptable` có thể phù hợp (server cũng có thể lựa chọn phản hồi theo chính sách của mình).

`Accept-Encoding: gzip, br` nói về **content coding** của biểu diễn được nhận, khác với `Transfer-Encoding` dùng cho cách đóng khung/chuyển thông điệp của HTTP/1.1. `Accept-Language: vi` là một sở thích ngôn ngữ; không mặc nhiên bắt server trả tiếng Việt nếu không có bản dịch.

### 4.2. Header điều kiện giúp đọc cache và cập nhật an toàn

Ví dụ client đã lưu tài nguyên có ETag `"product-42-v3"` và muốn hỏi liệu dữ liệu đã thay đổi chưa:

```http
GET /products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "product-42-v3"

```

Nếu biểu diễn hiện tại vẫn trùng với ETag đã biết, server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "product-42-v3"
Cache-Control: max-age=60

```

`304` không có response body; client dùng biểu diễn cũ đã lưu theo quy tắc cache. Nếu tài nguyên đã thay đổi, server thường trả `200 OK` cùng biểu diễn mới. Đây là cơ chế **conditional GET**, khác với thao tác sửa dữ liệu.

Ngược lại, khi client **cập nhật** một tài nguyên, `If-Match: "item-v7"` yêu cầu điều kiện về phiên bản hiện tại phải đúng. Nếu người khác đã sửa tài nguyên khiến ETag đổi thành `"item-v8"`, server có thể trả **`412 Precondition Failed`** để tránh ghi đè thay đổi. `If-Match` dùng cơ chế so khớp ETag mạnh; `If-None-Match` dùng so khớp yếu theo ngữ nghĩa HTTP. Với các method khác `GET`/`HEAD`, một `If-None-Match` không thỏa thường dẫn đến `412` thay vì `304`. Header thời gian như `If-Modified-Since` phụ thuộc độ chính xác mốc thời gian, nên ETag thường là lựa chọn tốt hơn khi cần kiểm soát phiên bản.

**`Range: bytes=0-1023`** yêu cầu lấy 1.024 byte đầu của một biểu diễn. Nếu server hỗ trợ và có thể đáp ứng, response có thể là `206 Partial Content` kèm `Content-Range`; nếu không xử lý range, server có thể trả `200 OK` với toàn bộ biểu diễn. Nếu range không thể thỏa, `416 Range Not Satisfiable` có thể xuất hiện. `If-Range` cho phép chỉ lấy một phần nếu phiên bản tài nguyên vẫn phù hợp, nếu không thì lấy toàn bộ.

### 4.3. Cache, quyền truy cập và điều khiển truyền tải

- **`Cache-Control: no-cache`** trong request yêu cầu cache tái xác thực thành công trước khi dùng phản hồi đã lưu; tên gọi không có nghĩa tuyệt đối “cấm lưu cache”. **`no-store`** hướng tới việc không lưu request hoặc response theo quy tắc cache. Chính sách cache còn phụ thuộc response, loại request và trung gian.
- **`Authorization: Bearer ...`** gửi thông tin chứng thực theo cơ chế ứng dụng hỗ trợ; cookie có thể giữ phiên người dùng. Server vẫn phải tự kiểm tra quyền trên *từng tài nguyên và thao tác*. **`Origin`** liên quan đến ngữ cảnh bảo mật trình duyệt/CORS, không phải bằng chứng danh tính hoặc quyền truy cập.
- **`Expect: 100-continue`** trong HTTP/1.1 cho phép client chờ phản hồi tạm thời `100 Continue` trước khi gửi body lớn (hoặc nhận phản hồi lỗi sớm). Client/server phải tuân theo thời gian chờ và quy tắc xử lý cụ thể; đây không phải đảm bảo server sẽ chấp nhận body.
- **`Content-Length`** là số **octet/byte** của body. HTTP/1.1 còn có `Transfer-Encoding: chunked` để đóng khung body chưa biết trước độ dài; không được gửi `Content-Length` song song với `Transfer-Encoding` trong cùng một thông điệp. HTTP/2/3 dùng framing của giao thức và không dùng `Transfer-Encoding: chunked`.
- **`Connection`** trong HTTP/1.1 biểu đạt một số tùy chọn cho kết nối hiện tại, là header **hop-by-hop**. Header đặc thù kết nối như `Connection` không được dùng theo cách tương tự trong HTTP/2/3. `Content-Encoding: gzip` lại mô tả mã hóa **nội dung biểu diễn**, không phải mã hóa kết nối hay TLS.

Chỉ thêm header khi hiểu tác dụng của nó. Ví dụ gửi `Content-Type: application/json` mà body thực tế là chuỗi văn bản tùy ý, hay gửi `Content-Length` không khớp số byte, có thể khiến server từ chối hoặc các lớp trung gian diễn giải không nhất quán.

## 5. Ghép ba nhóm thông tin thành một luồng xử lý

```mermaid
flowchart TD
    A[Client chọn URL, method, header và body] --> B[Biểu diễn request qua HTTP/1.1 hoặc HTTP/2/3]
    B --> C[Server/proxy xác định authority và request target]
    C --> D[Định tuyến theo path và method]
    D --> E[Kiểm tra xác thực, quyền và precondition]
    E --> F[Đọc body và thực thi ngữ nghĩa method]
    F --> G[Chọn biểu diễn response phù hợp]
    G --> H[Trả status, response headers và body nếu có]
```

Đây là sơ đồ **khái niệm**, không phải thứ tự kiểm tra bắt buộc của mọi server: hệ thống có thể xác thực sớm, trả lỗi trước khi đọc body hoặc kiểm tra `Accept` trước khi thực thi nghiệp vụ. Điều luôn cần giữ là phân biệt **ý định** (`method`), **đối tượng** (`target`) và **ràng buộc** (`headers/conditions`). Body mang dữ liệu thao tác, còn status và body trả về thuộc về response.

Xét tình huống cập nhật giỏ hàng từ đầu bài:

1. Client `PATCH /api/v1/carts/123/items/sku-17`: yêu cầu thay đổi mặt hàng `sku-17`, không phải tạo đơn hàng mới.
2. `Host: api.example.test` chọn dịch vụ đích; path chọn tài nguyên, còn method giúp router chọn hành động được hỗ trợ.
3. `If-Match: "item-v7"` chỉ cho cập nhật nếu phiên bản đang lưu còn phù hợp; nếu khác, trả `412` mà không thực hiện thay đổi được yêu cầu.
4. `Content-Type: application/merge-patch+json` cho phép parser biết cách diễn giải `{"quantity":2}` theo hợp đồng endpoint. Nếu kiểu body không được hỗ trợ, có thể trả `415`.
5. Nếu thay đổi thành công, server có thể trả `200 OK` kèm biểu diễn mới hoặc `204 No Content` nếu không gửi body. Response nên thể hiện ETag mới khi ứng dụng dùng cơ chế phiên bản tương ứng.

## 6. Phân tích request bằng `curl` và log

Bạn có thể thay `api.example.test` bằng API thử nghiệm của chính mình. Ví dụ sau minh họa cách chủ động chỉ định target, method và header:

```bash
# -i hiển thị response header; -v cho thấy thêm chi tiết request/response
curl -i -v \
  -H 'Accept: application/json' \
  -H 'If-None-Match: "product-42-v3"' \
  'https://api.example.test/products/42?currency=VND'
```

Khi đọc trace hoặc log, lần lượt tìm **method**, **scheme/authority**, **path + query**, **header điều kiện/đàm phán**, rồi đối chiếu với **status và response headers**. `curl -v` trên HTTP/2 có thể hiển thị thông tin ở dạng dễ đọc; đó không có nghĩa HTTP/2 thực sự truyền request-line kiểu HTTP/1.1. Nếu muốn kiểm tra gửi body, có thể dùng:

```bash
curl -i \
  -X PATCH \
  -H 'Content-Type: application/merge-patch+json' \
  -H 'Accept: application/json' \
  -H 'If-Match: "item-v7"' \
  --data-binary '{"quantity":2}' \
  'https://api.example.test/api/v1/carts/123/items/sku-17'
```

`curl` sẽ tự tạo các header truyền tải cần thiết, chẳng hạn `Content-Length`; không cần tự điền khi công cụ đã tính đúng. Chỉ dùng các lệnh với API được phép thử nghiệm vì request `PATCH` có thể sửa dữ liệu thật.

### Tình huống thường gặp khi debug

| Triệu chứng | Kiểm tra method/target/header trước tiên |
|---|---|
| `400 Bad Request` | Cú pháp target, `Host`, header sai định dạng, độ dài body hoặc framing không nhất quán |
| `404 Not Found` | Host, path, chữ hoa/chữ thường của route, cách proxy rewrite path; cũng có thể do chính sách che tài nguyên |
| `405 Method Not Allowed` | Resource tồn tại nhưng method không được cho phép; kiểm tra response `Allow` |
| `406 Not Acceptable` | `Accept` quá hạn chế so với các biểu diễn mà endpoint có thể trả |
| `415 Unsupported Media Type` | `Content-Type` hoặc content coding của body không được endpoint chấp nhận |
| `304 Not Modified` | `GET`/`HEAD` có điều kiện, ETag hoặc mốc sửa đổi chưa thay đổi; sử dụng cache hợp lệ |
| `412 Precondition Failed` | `If-Match`, `If-None-Match` hoặc điều kiện khác không còn đúng với tài nguyên hiện tại |
| `206 Partial Content` / `416 Range Not Satisfiable` | Header `Range`, phạm vi byte hợp lệ và điều kiện `If-Range` |
| `421 Misdirected Request` | Authority/host được gửi đến kết nối hoặc server không phù hợp |

Không suy ra nguyên nhân chỉ từ một status code: `404` có thể đến từ sai đường dẫn hoặc chính sách bảo mật, còn timeout, mất kết nối và lỗi TLS **có thể không có HTTP response**. Khi xử lý retry, method idempotent giúp đánh giá rủi ro lặp lại thao tác, nhưng vẫn phải xét chính sách API, body và việc request trước đó đã được server xử lý đến đâu.

## 7. Lỗi thiết kế và cách tránh

1. **Giấu hành động sửa dữ liệu trong `GET`.** Dùng method thể hiện đúng ý định, chẳng hạn `POST` cho tạo đơn hoặc `DELETE` cho yêu cầu xóa.
2. **Coi path và query là một chuỗi tùy tiện.** Xây dựng URL bằng thư viện URI, encode từng thành phần đúng chỗ; không tự giải mã `%2F` hoặc bỏ query khi cache/định tuyến nếu ứng dụng phân biệt chúng.
3. **Nhầm `Accept` với `Content-Type`.** Một header nói về response client muốn nhận, header kia nói về request body được gửi.
4. **Tin rằng mọi lần retry đều vô hại.** Kiểm tra safe/idempotent, token chống lặp ở tầng ứng dụng và kết quả đã xử lý trước khi tự động gửi lại `POST`/`PATCH`.
5. **Chỉ kiểm tra URL mà bỏ qua `Host`/`:authority`.** Cấu hình reverse proxy, virtual host và xác thực authority nhất quán; không tin vô điều kiện vào `Host` hay các `X-Forwarded-*` do client tùy ý tự đặt.
6. **Dùng `If-Match` như cơ chế phân quyền.** ETag ngăn xung đột cập nhật; authorization vẫn cần được kiểm tra độc lập.
7. **Mang nguyên quy tắc HTTP/1.1 sang HTTP/2/3.** Các giao thức mới giữ ngữ nghĩa request nhưng thay đổi framing, pseudo-header và xử lý header đặc thù kết nối.

## 8. Tự kiểm tra khả năng đọc request

**Tình huống A**

```http
GET /search?q=http%20cache&page=2 HTTP/1.1
Host: docs.example.test
Accept-Language: vi
If-None-Match: "results-v5"

```

Hãy xác định method, request target, authority, query, ý nghĩa hai header và hai khả năng phản hồi khi ETag khớp/không khớp.

**Đáp án:** Method là `GET` (safe, idempotent); origin-form target là `/search?q=http%20cache&page=2`; authority được xác định từ `Host: docs.example.test`. Query gồm `q=http%20cache` và `page=2`; `Accept-Language: vi` thể hiện sở thích về ngôn ngữ; `If-None-Match` dùng kiểm tra biểu diễn đã lưu. Khi ETag khớp, server có thể trả `304 Not Modified`; khi dữ liệu khác, server thường trả `200 OK` cùng kết quả mới, tùy điều kiện còn lại.

**Tình huống B**

```http
PUT /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-Match: "profile-v3"
Content-Length: 15

{"name":"Minh"}
```

Giả sử ETag hiện tại là `"profile-v4"`. Server có nên thay thế profile ngay không? Nếu retry request này, `PUT` có luôn trả cùng status không?

**Đáp án:** Không. Vì `If-Match` không thỏa, server phải ưu tiên ngữ nghĩa điều kiện và thường trả `412 Precondition Failed`, không áp dụng phép thay thế được yêu cầu. `PUT` là idempotent về **hiệu ứng dự định** nhưng không bảo đảm mọi lần gọi trả cùng status hoặc response body. Trong ví dụ, `Content-Length: 15` đúng với chuỗi JSON ASCII đã hiển thị; với nội dung Unicode, phải tính lại theo byte thực tế sau encoding.

## Ghi nhớ

**Method** trả lời *“làm gì?”*; **request target + authority** trả lời *“với tài nguyên nào, trên server nào?”*; **header điều khiển** trả lời *“với định dạng, điều kiện, quyền và cách trao đổi nào?”*. Đọc ba nhóm đó cùng body mới hiểu được ý nghĩa thực sự của HTTP request. Dù chuyển từ HTTP/1.1 sang HTTP/2 hoặc HTTP/3, ngữ nghĩa request vẫn được bảo toàn, chỉ cách đóng gói trên đường truyền thay đổi.

**Tài liệu chuẩn để tra cứu:** RFC 9110 (*HTTP Semantics*: methods, request target, header fields, conditional requests); RFC 9112 (*HTTP/1.1*: request-line và framing); RFC 9113 (*HTTP/2*) và RFC 9114 (*HTTP/3*); RFC 5789 (`PATCH`) và RFC 7396 (JSON Merge Patch).
