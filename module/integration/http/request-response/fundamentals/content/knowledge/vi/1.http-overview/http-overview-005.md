# Tài nguyên (resource), biểu diễn dữ liệu (representation) và địa chỉ truy cập

## 1. Bức tranh tổng thể: cùng một sản phẩm, vì sao có nhiều cách nhìn?

Một ứng dụng bán hàng hiển thị sản phẩm mã `P-42`. Ứng dụng di động cần JSON để vẽ giao diện; một trình duyệt có thể nhận HTML; một hệ thống báo cáo cần dữ liệu đã lọc theo tiền tệ; hệ thống quản trị muốn cập nhật thông tin sản phẩm. Các bên cùng nói về **một sản phẩm**, nhưng chúng không nhất thiết nhận cùng một chuỗi byte hoặc cùng một định dạng.

HTTP giúp phân tách ba khái niệm:

1. **Resource (tài nguyên):** đối tượng hoặc khái niệm mà ứng dụng muốn định danh và tương tác, như sản phẩm `P-42`, đơn hàng `O-900`, tập hợp sản phẩm hoặc trạng thái một công việc.
2. **Representation (biểu diễn dữ liệu):** thông tin được truyền qua HTTP nhằm mô tả trạng thái của tài nguyên, ví dụ JSON của sản phẩm tại một thời điểm, HTML của trang sản phẩm, hoặc ảnh minh họa.
3. **URI/URL (địa chỉ định danh hoặc truy cập):** cách xác định tài nguyên đích và cách truy cập tài nguyên; HTTP sử dụng URI và các thành phần tương ứng để tạo request.

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**, nắm chắc ba khái niệm này giúp đọc đúng URL, method, header và body; đồng thời giải thích vì sao cache, redirect, content negotiation và status code lại ảnh hưởng đến việc client nhìn thấy dữ liệu gì.

> Một resource không phải một file JSON. JSON chỉ là **một representation** của resource tại thời điểm và trong ngữ cảnh nhất định. Tương tự, URL là cách định danh hoặc truy cập; bản thân chuỗi URL không phải nội dung tài nguyên.

### Một tài nguyên, nhiều biểu diễn

```mermaid
flowchart LR
    U["URI: /v1/products/P-42"] --> R["Resource: sản phẩm P-42"]
    R --> J["JSON: dữ liệu cho ứng dụng"]
    R --> H["HTML: trang hiển thị"]
    R --> L["Biến thể ngôn ngữ / tiền tệ"]
    R --> M["Metadata: ETag, thời gian sửa đổi"]
```

Sơ đồ là mô hình tư duy: server không nhất thiết lưu một bản JSON, một bản HTML và một bản cho mỗi ngôn ngữ. Server có thể **tạo representation khi nhận request** từ cơ sở dữ liệu hoặc hệ thống khác. Cùng URI có thể mang các representation khác nhau theo thỏa thuận giao thức và hợp đồng API.

## 2. Resource là gì và không phải là gì?

Resource là bất cứ thứ gì có thể được định danh trong mô hình tài nguyên của hệ thống. Nó không bắt buộc là một hàng trong cơ sở dữ liệu, một file trên đĩa hay một đối tượng Java.

| Resource | URI minh họa | Điều URI định danh |
|---|---|---|
| Một sản phẩm | `/v1/products/P-42` | Sản phẩm có mã `P-42` |
| Tập hợp sản phẩm | `/v1/products` | Danh sách/tập hợp có thể truy vấn |
| Một đơn hàng | `/v1/orders/O-900` | Đơn hàng cụ thể |
| Tập hợp đơn của khách | `/v1/customers/C-7/orders` | Quan hệ đơn hàng thuộc khách `C-7` |
| Tệp báo cáo đã tạo | `/v1/reports/R-8/download` | Tài nguyên nội dung tải về theo hợp đồng |
| Trạng thái tác vụ dài | `/v1/jobs/J-11` | Tài nguyên thể hiện tiến độ công việc |

Trong ví dụ sản phẩm, trạng thái nghiệp vụ có thể gồm mã hàng, tên, giá, tồn kho, phân loại, thuộc tính, ngày cập nhật. Server có thể tính giá cuối cùng bằng cách gọi dịch vụ khuyến mãi hoặc tiền tệ. **Resource là khái niệm trong hợp đồng**, không ép buộc một cách cài đặt lưu trữ cụ thể.

Mặt khác, một URL API như `/v1/search` cũng có thể định danh một tài nguyên phục vụ truy vấn; không phải endpoint nào cũng đại diện cho “một bản ghi”. Cách đặt đường dẫn và method nên phản ánh ngữ nghĩa mà API công bố.

### Phân biệt resource với đối tượng lưu trữ

Giả sử server lưu sản phẩm trong bảng `product` và tồn kho trong bảng `inventory`. HTTP client không nên phụ thuộc vào việc server có bao nhiêu bảng, tên bảng là gì, hoặc service dùng Java hay ngôn ngữ khác. Server có thể đổi cấu trúc dữ liệu nội bộ nhưng vẫn trả một representation tương thích:

```json
{
  "id": "P-42",
  "name": "Notebook A5",
  "price": 120000,
  "currency": "VND",
  "available": 5
}
```

JSON trên chỉ là **một ảnh chụp trạng thái có chọn lọc**. Nó không nhất thiết bộc lộ toàn bộ dữ liệu server biết về sản phẩm; những trường nhạy cảm hoặc chỉ dùng nội bộ không nên xuất hiện trong representation trả cho khách hàng.

## 3. Representation: trạng thái, định dạng và metadata

Một representation thường được hiểu gồm **nội dung (representation data)** và **metadata** diễn giải nội dung đó. Trong HTTP, body mang dữ liệu biểu diễn; các header như `Content-Type`, `Content-Language`, `Content-Encoding` mô tả cách giải mã và hiểu những byte ấy.

Ví dụ cùng tài nguyên `/v1/products/P-42` có thể được trả dưới hai dạng, nếu server hỗ trợ:

**Dạng JSON cho ứng dụng:**

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi

{"id":"P-42","name":"So tay A5","price":120000,"currency":"VND"}
```

**Dạng HTML cho trình duyệt:**

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi

<!doctype html>
<html lang="vi">
  <body><h1>Sổ tay A5</h1><p>120.000 VND</p></body>
</html>
```

Đây là **hai representation minh họa**, không phải hai resource chỉ vì body khác nhau. Việc server có trả cả hai dạng tại cùng URI hay sử dụng URI riêng là lựa chọn thiết kế API; client phải dựa trên hợp đồng và phản hồi thực tế.

**Chú ý về byte và ký tự:** HTML có chữ tiếng Việt thường được mã hóa UTF-8; một ký tự có dấu có thể chiếm nhiều byte. Khi `Content-Length` xuất hiện, giá trị tính bằng **byte**, không phải số ký tự hiển thị. Trong những ví dụ HTTP rút gọn ở bài này, các header đóng khung body có thể được lược bỏ để tập trung vào ngữ nghĩa.

### Representation không nhất thiết là JSON

| Media type | Nội dung thường gặp | Client cần xử lý |
|---|---|---|
| `application/json` | Dữ liệu đối tượng/danh sách API | Parse JSON và kiểm tra schema |
| `text/html; charset=utf-8` | Trang HTML | Render hoặc phân tích HTML phù hợp |
| `image/png` | Ảnh sản phẩm | Đọc như dữ liệu nhị phân |
| `application/pdf` | Hóa đơn/tài liệu | Xem hoặc tải tệp PDF |
| `text/csv` | Bảng xuất dữ liệu | Parse CSV theo hợp đồng định dạng |
| `application/problem+json` | Biểu diễn lỗi có cấu trúc theo Problem Details | Đọc mã HTTP cùng các trường mô tả lỗi |

Không thể kết luận body là JSON chỉ vì URL bắt đầu bằng `/api/` hoặc HTTP status là `200`. Hãy đọc `Content-Type`, hợp đồng API và schema.

## 4. URI, URL và các bộ phận của địa chỉ

**URI (Uniform Resource Identifier)** là khái niệm chung để định danh tài nguyên. **URL (Uniform Resource Locator)** là cách dùng URI để mô tả vị trí/cơ chế truy cập tài nguyên. Trong thực tế web và API, người ta thường gọi địa chỉ HTTPS là URL. Với HTTP, cả hai khái niệm đều hữu ích: URI là định danh, URL là địa chỉ client thường dùng để truy cập.

Xét URL giả định:

```text
https://api.shop.example:443/v1/products/P-42?currency=VND&include=stock#specs
```

| Phần | Giá trị | Ý nghĩa |
|---|---|---|
| **Scheme** | `https` | Giao thức/cơ chế truy cập qua HTTPS |
| **Authority** | `api.shop.example:443` | Thông tin host và port |
| **Host** | `api.shop.example` | Tên miền của server/gateway |
| **Port** | `443` | Cổng kết nối, mặc định của HTTPS |
| **Path** | `/v1/products/P-42` | Phần định danh đích trong API |
| **Query** | `currency=VND&include=stock` | Tham số truy vấn theo quy ước endpoint |
| **Fragment** | `specs` | Tham chiếu phía client đến một phần của tài nguyên |

**Fragment `#specs` không được gửi trong HTTP request.** Browser dùng fragment, chẳng hạn để cuộn đến mục thông số; server nhận phần URI đích **không có fragment**. Cũng lưu ý `?` và `#` là dấu phân cách cấu trúc; thứ tự và cách mã hóa các ký tự trong path/query có thể làm thay đổi ý nghĩa URI.

Client có thể gửi request HTTP/1.1 đến origin với:

```http
GET /v1/products/P-42?currency=VND&include=stock HTTP/1.1
Host: api.shop.example
Accept: application/json

```

URI tuyệt đối dùng để chọn origin và kết nối, nhưng **request target** trong ví dụ origin-form ở HTTP/1.1 chỉ chứa path và query; host nằm ở `Host`. Khi dùng forward proxy, `CONNECT` hay HTTP/2/3, cách biểu diễn thông tin đích có khác. Ở HTTP/2/3, các pseudo-header như `:method`, `:scheme`, `:authority`, `:path` thay vai trò của request line văn bản.

### URI tương đối và URI tuyệt đối

Các đường dẫn như `/v1/products/P-42` là **URI reference tương đối** so với base URL/origin thích hợp. Header `Location` cũng có thể chứa URI tương đối:

```http
HTTP/1.1 201 Created
Location: /v1/orders/O-900
```

Client giải quyết tham chiếu này dựa trên URI của request tạo ra response. Không nên tự ghép chuỗi bằng cách cắt tiền tố tùy tiện; hãy dùng thư viện URI hỗ trợ resolve tương đối và chuẩn hóa theo quy tắc phù hợp.

## 5. Path, query và định danh tài nguyên: thiết kế cho dễ hiểu

Hai URI đều có thể hợp lệ nhưng thường mang các vai trò khác nhau:

- `/v1/products/P-42`: đường dẫn đến **một sản phẩm** có định danh cụ thể.
- `/v1/products?category=notebook&page=2`: truy vấn **tập hợp sản phẩm** với bộ lọc và phân trang.

Đây là quy ước thiết kế API hữu ích, **không phải luật cứng của HTTP**. HTTP không tự hiểu `P-42` là ID hay `page=2` là phân trang; server và hợp đồng API quyết định điều đó.

| Cách đặt URI | Ví dụ | Lưu ý |
|---|---|---|
| Một resource cụ thể | `/v1/products/P-42` | Sử dụng định danh ổn định nếu có thể |
| Tập hợp resource | `/v1/products` | Có thể `GET` để liệt kê, `POST` để gửi yêu cầu tạo theo API |
| Lọc/tìm kiếm | `/v1/products?category=books` | Rõ tên và nghĩa tham số |
| Phân trang | `/v1/products?page=3&size=20` | Quy tắc số trang/kích thước do API quy định |
| Sắp xếp | `/v1/products?sort=price&order=asc` | Có thể ảnh hưởng thứ tự dữ liệu |
| Resource liên quan | `/v1/products/P-42/reviews` | Quan hệ có ý nghĩa trong mô hình tài nguyên |

Giữ URI có thể được lưu và chia sẻ ổn định giúp liên kết, cache, log, giám sát và client đơn giản hơn. Không nên để client phải suy ra URI từ tên hiển thị: tên sản phẩm có thể thay đổi, chứa ký tự đặc biệt hoặc trùng nhau.

### Mã hóa ký tự đặc biệt (percent-encoding)

Khi dữ liệu động đi vào URI, ký tự cần được mã hóa theo **vị trí sử dụng**. Ví dụ khoảng trắng trong path có thể xuất hiện dưới dạng `%20`. Dấu `&`, `?`, `#`, `/` có vai trò phân cách trong các vùng URI; nếu là một phần của giá trị dữ liệu, phải được encode đúng cách.

Không dùng:

```text
/v1/products/Brand A/Notebook #2
```

như một đường dẫn tự ghép trực tiếp. Dấu cách, `/` và `#` có thể làm thay đổi cách phân tích URI. Sử dụng thư viện tạo URI và encode **từng path segment hoặc từng query parameter** thay vì encode cả URI như một chuỗi duy nhất. Đồng thời không tự giải mã lặp nhiều lần vì có thể tạo mơ hồ khi routing.

Các tham số query có thể có giá trị lặp (ví dụ `tag=blue&tag=large`) hoặc thứ tự mang ý nghĩa theo API. Không nên giả định mọi server đều diễn giải query giống nhau hoặc coi mọi URI sau khi sắp xếp tham số là tương đương.

### Không đặt thông tin bí mật trong URL

URI có thể được lưu trong lịch sử trình duyệt, log proxy, công cụ giám sát, analytics hoặc các liên kết chia sẻ. Vì vậy tránh để mật khẩu, access token, số thẻ hay dữ liệu nhạy cảm trong path/query. Dùng header xác thực và thiết kế body/bảo mật phù hợp, đồng thời kiểm soát log và quyền truy cập.

## 6. Method nói client muốn làm gì với resource

URL/URI xác định **đích**; method mô tả **ý định** của request. Cùng một URI có thể hỗ trợ nhiều method:

| Method | Ví dụ | Ngữ nghĩa thường dùng |
|---|---|---|
| `GET` | `GET /v1/products/P-42` | Lấy một representation hiện tại của sản phẩm |
| `HEAD` | `HEAD /v1/products/P-42` | Lấy thông tin về response giống `GET` nhưng không nhận body |
| `POST` | `POST /v1/products` | Gửi dữ liệu để collection xử lý, thường tạo resource mới |
| `PUT` | `PUT /v1/products/P-42` | Tạo/thay thế trạng thái tài nguyên đích theo hợp đồng |
| `PATCH` | `PATCH /v1/products/P-42` | Yêu cầu sửa một phần trạng thái; kiểu patch do media type/hợp đồng quy định |
| `DELETE` | `DELETE /v1/products/P-42` | Yêu cầu loại bỏ association/trạng thái resource |

**Safe** là tính chất của `GET` và `HEAD`: chúng không yêu cầu tác động nghiệp vụ thay đổi trạng thái. **Idempotent** là tính chất của `GET`, `HEAD`, `PUT`, `DELETE`: gửi lặp cùng yêu cầu có tác động mong muốn tương đương gửi một lần. `POST` và `PATCH` không được mặc định idempotent.

Ví dụ một `DELETE` đầu tiên có thể trả `204`, lần sau trả `404` khi tài nguyên không còn tồn tại: **status khác nhau vẫn có thể idempotent**. Không được suy ra mọi lời gọi `POST` đều an toàn để retry khi chưa có cơ chế chống lặp.

Server phải quyết định method nào hỗ trợ cho URI cụ thể; gọi method không cho phép có thể nhận `405 Method Not Allowed` với header `Allow` liệt kê phương thức khả dụng.

## 7. Content negotiation: cùng resource, chọn representation phù hợp

HTTP có cơ chế **content negotiation** để client cho biết loại representation mong muốn. Ví dụ:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip, br

```

Ý nghĩa:

- `Accept`: client ưu tiên representation theo media type `application/json`.
- `Accept-Language`: client thích nội dung tiếng Việt; đây thường là **ưu tiên**, không phải cam kết server bắt buộc đáp ứng.
- `Accept-Encoding`: client chấp nhận các cách mã hóa nội dung như `gzip`, `br`.

Response có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Content-Encoding: gzip
Vary: Accept, Accept-Language, Accept-Encoding

[body JSON đã được nén gzip]
```

Body thực tế khi `Content-Encoding: gzip` là **dữ liệu nén nhị phân**, không phải nguyên dòng chữ placeholder trên dây truyền. HTTP client thường tự giải nén trước khi chuyển dữ liệu cho ứng dụng, tùy cấu hình. `Content-Type` vẫn mô tả media type nội dung sau khi giải mã content coding tương ứng.

`Vary` cho cache biết những request header nào có thể ảnh hưởng đến representation được chọn. Nếu response có `Vary: Accept-Language`, cache phải xét giá trị `Accept-Language` của request trước khi dùng lại response cho request khác. Không thêm `Vary` một cách tùy tiện nếu server không thực sự chọn representation theo header đó, vì điều này làm giảm hiệu quả cache.

### Hỗ trợ định dạng và lỗi thương lượng

| Tình huống | Kết quả có thể xảy ra |
|---|---|
| Client muốn JSON và server hỗ trợ | `200 OK` với `Content-Type: application/json` |
| Client muốn XML nhưng server không có representation được chấp nhận | `406 Not Acceptable` có thể phù hợp |
| Client gửi body dạng `text/plain`, server chỉ nhận `application/json` | `415 Unsupported Media Type` |
| Client không gửi `Accept` | Server tự lựa chọn representation theo hợp đồng/default |
| Resource không tồn tại | `404 Not Found`, không liên quan trực tiếp đến việc chọn media type |

Phân biệt quan trọng: **`Accept` mô tả kiểu phản hồi mong muốn**, còn **`Content-Type` mô tả body của chính thông điệp đang được gửi**. Một request `POST` có thể gửi ảnh `image/png` và nhận response JSON `application/json`.

## 8. Representation thay đổi theo thời điểm: ETag và xác thực cache

Resource sản phẩm `P-42` có thể giữ nguyên URI trong nhiều năm, nhưng representation thay đổi khi giá, tên hoặc số lượng tồn kho thay đổi. Nếu client cứ tải lại toàn bộ JSON, hệ thống tốn thêm băng thông và xử lý.

HTTP cho phép server gửi **validator** đại diện cho một representation đã chọn, thường là `ETag` hoặc `Last-Modified`. Ví dụ:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=60
ETag: "p42-json-v7"

{"id":"P-42","price":120000,"available":5}
```

Client/cache giữ body cùng metadata. Khi cần xác thực lại, nó gửi:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
If-None-Match: "p42-json-v7"

```

Nếu representation được chọn vẫn tương ứng với ETag đã lưu, server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-json-v7"
Cache-Control: private, max-age=60

```

**`304 Not Modified` không có response body.** Client/cache dùng lại body đã lưu, đồng thời cập nhật các metadata cache phù hợp từ response `304`. Nếu resource hoặc representation đã thay đổi, server có thể trả `200 OK` và bản JSON mới.

### Cache policy khác nhau ở điểm nào?

| Header/chỉ thị | Hiểu đúng |
|---|---|
| `Cache-Control: max-age=60` | Cho biết thời gian có thể xem representation là fresh theo quy tắc cache |
| `private` | Chỉ cache riêng tư được phép lưu; shared cache không được lưu response |
| `public` | Cho phép shared cache lưu response khi các điều kiện cache khác được đáp ứng |
| `no-cache` | Có thể lưu nhưng phải xác thực với origin trước khi dùng lại |
| `no-store` | Yêu cầu cache không lưu request/response theo chính sách |
| `ETag` | Validator cho representation |
| `If-None-Match` | Điều kiện kiểm tra client gửi để có thể nhận `304` hoặc phản hồi thích hợp |

Đừng nhầm “đã đọc được `available: 5`” với “được giữ chắc 5 sản phẩm”. Số lượng tồn kho có thể đổi ngay sau response. Cache giúp truy vấn hiệu quả, **không thay thế kiểm tra trạng thái tại thời điểm tạo đơn**.

### Strong và weak ETag

Một ETag dạng `"p42-json-v7"` là **strong validator** theo cú pháp. Dạng `W/"p42-json-v7"` là **weak validator**, cho phép khẳng định tương đương ngữ nghĩa trong những bối cảnh phù hợp dù byte biểu diễn có thể khác. Không lấy phiên bản giá/tồn kho tự đặt làm ETag một cách máy móc nếu nó không phản ánh đúng representation và các biến thể của response.

## 9. Cập nhật resource an toàn: tránh ghi đè thay đổi của người khác

ETag không chỉ dùng cho cache. Trong một hệ thống nhiều người cùng sửa, client có thể áp dụng **conditional request** để tránh ghi đè một phiên bản đã bị người khác thay đổi.

Ví dụ người quản trị đọc representation sản phẩm và nhận:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "p42-json-v7"

{"id":"P-42","name":"Notebook A5","price":120000}
```

Sau đó client muốn cập nhật toàn bộ representation theo hợp đồng `PUT`:

```http
PUT /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json
If-Match: "p42-json-v7"

{"id":"P-42","name":"Notebook A5","price":125000}
```

`If-Match` yêu cầu server chỉ thực hiện thao tác nếu representation mục tiêu còn thỏa điều kiện validator. Nếu có người khác đã sửa sản phẩm khiến ETag không còn khớp, server có thể trả:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{"title":"Precondition Failed","status":412,"detail":"Resource has changed"}
```

Ứng dụng nên tải bản mới, cho người dùng xem khác biệt rồi quyết định cách tiếp tục. Một API yêu cầu tất cả lời gọi cập nhật phải có điều kiện cũng có thể trả `428 Precondition Required` khi client không cung cấp `If-Match`.

**Điểm cần phân biệt:** `If-None-Match` trong `GET` thường giúp xác thực lại cache; `If-Match` ở thao tác ghi giúp bảo vệ khỏi *lost update*. Hai cơ chế đều dựa trên validator của representation nhưng phục vụ mục tiêu khác nhau. Với `If-Match`, server áp dụng **so khớp strong** theo quy tắc HTTP; một weak ETag không thay thế strong validator cho kiểu kiểm tra này.

## 10. Status code cho biết kết quả tương tác với resource

HTTP status thuộc về **response của một request**, không phải một thuộc tính cố định của resource.

| Status | Khi nào thường xuất hiện | Client cần suy luận |
|---|---|---|
| `200 OK` | `GET` thành công, response có representation | Đọc metadata và body |
| `201 Created` | Tạo resource thành công | Xem `Location` nếu server trả |
| `202 Accepted` | Đã tiếp nhận công việc, chưa chắc xong | Theo dõi trạng thái tác vụ |
| `204 No Content` | Thành công nhưng không có body | Không cố parse JSON |
| `301` / `308` | Chuyển URI lâu dài | Cân nhắc địa chỉ mới và chính sách redirect |
| `302` / `307` | Chuyển URI tạm thời | Xử lý chuyển đích đúng phương thức |
| `304 Not Modified` | Validator của cache còn phù hợp | Dùng lại representation đã lưu |
| `400 Bad Request` | Request không hợp lệ | Sửa request |
| `401 Unauthorized` / `403 Forbidden` | Thiếu xác thực hợp lệ / không có quyền | Xử lý đăng nhập và quyền truy cập |
| `404 Not Found` | Không tìm thấy tài nguyên theo chính sách server | Không mặc định resource luôn tồn tại |
| `405 Method Not Allowed` | Tài nguyên không cho phép method | Kiểm tra `Allow` và hợp đồng |
| `406 Not Acceptable` | Không chọn được representation mà client chấp nhận | Điều chỉnh `Accept` |
| `409 Conflict` | Xung đột trạng thái nghiệp vụ | Làm mới dữ liệu, giải quyết xung đột |
| `412 Precondition Failed` | Điều kiện request không đạt | Tải representation mới trước khi sửa |
| `415 Unsupported Media Type` | Không chấp nhận kiểu body gửi lên | Sửa `Content-Type`/payload |
| `429 Too Many Requests` | Vượt giới hạn tần suất | Giảm tốc độ, tuân thủ `Retry-After` nếu có |
| `500` / `502` / `503` / `504` | Lỗi server hoặc hệ thống trung gian | Ghi nhận, cân nhắc retry an toàn |

Một request có thể thất bại **trước khi nhận HTTP response**, ví dụ DNS lỗi, TLS handshake thất bại hoặc mất mạng. Khi đó client **không có status HTTP** để diễn giải; thông báo “timeout” của thư viện không tự tương đương với `504 Gateway Timeout`. Nếu request ghi dữ liệu đã đến server nhưng response bị mất, kết quả nghiệp vụ có thể chưa rõ; cần khả năng tra cứu hoặc cơ chế idempotency, không retry mù quáng.

## 11. Redirect: resource đổi địa chỉ hay chỉ đổi nơi truy cập?

Giả sử địa chỉ sản phẩm cũ là `/v1/items/P-42` và server công bố URI mới `/v1/products/P-42`:

```http
GET /v1/items/P-42 HTTP/1.1
Host: api.shop.example

```

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api.shop.example/v1/products/P-42

```

Response `308` thông báo chuyển hướng lâu dài, khi client theo redirect **giữ nguyên method và body**. Một số mã khác có ngữ nghĩa khác:

- `301 Moved Permanently`: chuyển lâu dài; một số client theo hành vi lịch sử có thể đổi `POST` thành `GET`.
- `302 Found`: chuyển tạm; một số client cũng có thể đổi `POST` thành `GET`.
- `303 See Other`: lấy tài nguyên khác bằng `GET` (hoặc `HEAD` khi thích hợp); thường gặp sau một request xử lý xong.
- `307 Temporary Redirect`: chuyển tạm nhưng **giữ method và body**.
- `308 Permanent Redirect`: chuyển lâu dài và **giữ method và body**.

`304 Not Modified` cũng thuộc nhóm `3xx` nhưng **không phải redirect sang URI khác**.

### Location khác Content-Location

- **`Location`** thường chỉ đến URI mới trong redirect hoặc URI của resource mới được tạo (ví dụ response `201`).
- **`Content-Location`** xác định URI tương ứng với **representation chứa trong response**, khi server cung cấp thông tin đó. Nó **không phải lệnh bảo client điều hướng** và không có nghĩa giống `Location`.

Không tự chuyển tiếp `Authorization` hoặc cookie nhạy cảm sang một host mới chỉ vì server trả `Location`. Với request ghi như `POST`, client phải hiểu thư viện có tự theo redirect không, có bảo toàn method/body không và request có nguy cơ bị thực thi nhiều lần không.

## 12. Liên kết giữa resource: URI không nhất thiết do client tự đoán

Trong nhiều API, response có thể trả URI của các resource liên quan. Ví dụ khi tạo đơn hàng:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Accept: application/json

{"sku":"P-42","quantity":2}
```

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/O-900
Cache-Control: no-store

{"id":"O-900","status":"pending_payment","links":{"self":"/v1/orders/O-900","payment":"/v1/orders/O-900/payment"}}
```

Ở đây `links` là **quy ước schema minh họa** của API, không phải trường tự động được HTTP thêm vào. Client có thể dùng liên kết được server trả thay vì tự ghép mọi URL từ ID. Cách tiếp cận này giúp giảm phụ thuộc vào cấu trúc path khi API tiến hóa, với điều kiện hợp đồng API xác định ý nghĩa và cách sử dụng các liên kết.

Một resource còn có thể thay đổi trạng thái mà không thay đổi URI, ví dụ `status` của đơn hàng từ `pending_payment` sang `paid`. Thông thường client đọc lại `GET /v1/orders/O-900` để lấy representation mới; chỉ dựa vào ID hay URL không thể suy ra trạng thái.

### Phân trang và tập hợp

Kết quả `GET /v1/products?page=2&size=20` thường đại diện cho **một representation của trang tập hợp**, chứ không phải bản thân tất cả sản phẩm. API có thể cung cấp liên kết tới trang kế tiếp theo schema:

```json
{
  "items": [{"id": "P-42"}, {"id": "P-43"}],
  "next": "/v1/products?page=3&size=20"
}
```

Client nên theo quy tắc phân trang được công bố (hoặc URI `next`) và chú ý dữ liệu có thể đổi giữa các lượt đọc. Một số API dùng cursor thay vì số trang; HTTP không bắt buộc một kiểu phân trang cụ thể.

## 13. URL và representation liên quan đến bảo mật như thế nào?

Những rủi ro khi thiết kế API thường xuất hiện ngay tại ranh giới định danh và biểu diễn:

| Vấn đề | Ví dụ sai | Cách xử lý phù hợp |
|---|---|---|
| Dùng URL như bằng chứng được phép truy cập | Ai biết `/orders/O-900` đều xem được đơn | Server phải xác thực và kiểm tra quyền **trên từng resource** |
| Đưa bí mật vào path/query | `/profile?token=secret` | Gửi credential qua cơ chế được thiết kế và kiểm soát log |
| Lộ dữ liệu nội bộ qua JSON | Response chứa giá nhập, thông tin người dùng không liên quan | Chỉ trả các field đúng phạm vi, theo quyền |
| Lưu nhầm response cá nhân vào shared cache | `public` trên thông tin đơn hàng | Xác định `private`/`no-store` và phân tách cache đúng |
| Tin giá trị do client gửi lên | Client tự sửa `price=1` khi đặt hàng | Server tái tính toán giá và xác nhận trạng thái |
| Đường dẫn ghép từ đầu vào không được xử lý | Ký tự `/`, `?`, `#` làm đổi URI | Encode thành phần theo ngữ cảnh và validate dữ liệu |
| Redirect tới đích không đáng tin | Gửi Bearer token sang host lạ | Giới hạn redirect và không rò credential |

Ngay cả khi URI định danh đúng resource, server vẫn có thể trả `401`, `403` hoặc `404` tùy chính sách xác thực và bảo vệ thông tin. **HTTPS bảo vệ truyền tải**, nhưng không thay thế kiểm tra quyền nghiệp vụ hoặc kiểm soát representation trả ra.

## 14. Thực hành: lần theo URI, representation, cache và redirect

Các lệnh sau dùng tên miền ví dụ `api.shop.example`. Đây là **địa chỉ minh họa, không có API thật**; để chạy, thay bằng test API được cấp quyền.

### 14.1. Đọc URI và response thực nhận

```bash
curl -i 'https://api.shop.example/v1/products/P-42?currency=VND' \
  -H 'Accept: application/json' \
  -H 'Accept-Language: vi'
```

`-i` hiển thị status line, response header và body. Hãy ghi lại: URI đã gọi, status, `Content-Type`, `Content-Language`, `ETag`, `Cache-Control`, các trường dữ liệu và biến thể representation được nhận.

### 14.2. Yêu cầu representation theo media type khác

```bash
curl -i 'https://api.shop.example/v1/products/P-42' \
  -H 'Accept: text/html'
```

Nếu API hỗ trợ HTML, response có thể là `200` với `Content-Type: text/html`. Nếu API chỉ hỗ trợ JSON, server có thể chọn phản hồi `406` theo hợp đồng. Cần phân biệt **server chọn representation nào** với **client mong muốn gì**.

### 14.3. Xác thực lại ETag đã lưu

```bash
curl -i 'https://api.shop.example/v1/products/P-42' \
  -H 'Accept: application/json' \
  -H 'If-None-Match: "p42-json-v7"'
```

`304` nghĩa là bản đã cache tương ứng vẫn phù hợp. Nó không mang một body mới. Nếu server trả `200` với ETag mới, cập nhật representation đã lưu theo chính sách cache.

### 14.4. Quan sát redirect

```bash
curl -i 'https://api.shop.example/v1/items/P-42'
```

Lệnh trên thường giúp thấy response `3xx` và `Location` mà chưa cần đi theo chuyển hướng. Có thể dùng `-L` khi muốn theo redirect, nhưng phải kiểm tra giới hạn, origin mới và quy tắc giữ method/body đối với yêu cầu có tác động.

### 14.5. Đọc thông tin kết nối

```bash
curl -v 'https://api.shop.example/v1/products/P-42'
```

`-v` giúp quan sát việc trao đổi header, bắt tay kết nối và phiên bản HTTP tùy môi trường. Khi chia sẻ log, ẩn `Authorization`, cookie và dữ liệu cá nhân. Nếu DNS/TLS thất bại hoặc kết nối ngắt, có thể không nhận được response HTTP; công cụ có thể báo lỗi kết nối thay vì status code.

## 15. Thực hành Java: tạo URI an toàn và đọc metadata của representation

Từ Java 11, `java.net.http.HttpClient` cho phép gọi HTTP, đọc status, header và body. Đoạn mã sau minh họa **cách dựng URI có query động**, tránh nối trực tiếp một giá trị chứa ký tự đặc biệt. Ví dụ chỉ mang tính hướng dẫn; host `api.shop.example` không có dịch vụ thật.

```java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class ResourceRepresentationDemo {
    public static void main(String[] args) throws Exception {
        String currency = "VND";
        String encodedCurrency =
            URLEncoder.encode(currency, StandardCharsets.UTF_8);

        // Path cố định, chỉ mã hóa giá trị query theo hợp đồng.
        URI uri = URI.create(
            "https://api.shop.example/v1/products/P-42?currency="
                + encodedCurrency);

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder(uri)
            .GET()
            .header("Accept", "application/json")
            .timeout(Duration.ofSeconds(5))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("URI: " + uri);
        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Content-Type: "
            + response.headers().firstValue("Content-Type").orElse("(none)"));
        System.out.println("ETag: "
            + response.headers().firstValue("ETag").orElse("(none)"));

        if (response.statusCode() == 200) {
            System.out.println("Representation: " + response.body());
        } else if (response.statusCode() == 304) {
            System.out.println("Dùng lại representation đã cache nếu có");
        } else {
            System.out.println("Đọc status và schema lỗi theo hợp đồng API");
        }
    }
}
```

Lưu ý `URLEncoder` dùng quy tắc **form encoding**, phù hợp khi encode một giá trị query dạng form; nó **không phải encoder tổng quát cho cả URI hoặc path segment**. Với URI phức tạp, nên dùng URI builder của thư viện HTTP/framework tương ứng và tránh double encoding.

Nếu DNS hoặc TLS thất bại, `client.send` có thể ném exception, không trả đối tượng `HttpResponse`. Mã thực tế cần bắt lỗi phù hợp, kiểm tra schema JSON khi status thành công, xử lý retry/redirect/cache theo yêu cầu và không ghi thông tin nhạy cảm vào log.

## 16. Bài tập: phân biệt resource, URI và representation

**Bài 1.** Client gọi `GET /v1/products/P-42` với `Accept: application/json`, lần sau gọi cùng URI với `Accept: text/html`. Nếu server hỗ trợ cả hai, đây là mấy resource?

**Đáp án gợi ý:** Có thể là **một resource** với **hai representation**. Khác `Accept` có thể dẫn tới body và `Content-Type` khác nhau. Cache cần xem `Vary` nếu server chọn representation theo header đó.

**Bài 2.** URI `https://api.shop.example/v1/products/P-42?currency=VND#details` có những thành phần nào không được gửi tới server?

**Đáp án:** Fragment `#details` không gửi trong request HTTP. Scheme/authority được dùng để xác định kết nối và đích; trong HTTP/1.1 origin-form, request target là path + query.

**Bài 3.** `GET` trả `200 OK` với `ETag: "v3"`. Client gửi `If-None-Match: "v3"` và nhận `304`. Body JSON mới nằm ở đâu?

**Đáp án:** `304` không có body mới. Client/cache dùng representation đã lưu trước đó và cập nhật metadata theo quy tắc HTTP.

**Bài 4.** Hai người quản trị cùng mở sản phẩm phiên bản `"v3"`. Người thứ nhất đã sửa thành `"v4"`; người thứ hai gửi `PUT` với `If-Match: "v3"`. Status phù hợp nếu server kiểm tra điều kiện?

**Đáp án:** `412 Precondition Failed` do ETag không còn khớp. Client nên tải phiên bản mới trước khi quyết định sửa tiếp.

**Bài 5.** `Location: /v1/orders/O-900` trong `201 Created` và `Content-Location` khác nhau thế nào?

**Đáp án:** `Location` định danh resource mới được tạo trong tình huống này; `Content-Location` liên quan URI của representation trong response, không mặc định chỉ thị redirect.

**Bài 6.** Server nhận `POST` đặt hàng, tạo xong đơn nhưng response bị mất; client timeout. Có thể kết luận resource đơn hàng chưa tồn tại không?

**Đáp án:** Không. Cần tra cứu kết quả theo ID/mã tương quan hoặc dùng cơ chế chống lặp do API cung cấp; timeout không cho biết chắc thao tác ghi đã hoàn tất hay chưa.

**Bài 7.** Trong `GET /v1/products?category=books&page=2`, HTTP có bắt buộc `page=2` là trang thứ hai không?

**Đáp án:** Không. HTTP chỉ chuyển request target; ý nghĩa query và cách phân trang do hợp đồng API xác định.

## 17. Checklist khi tích hợp API dựa trên resource

Trước khi hoàn thiện client hoặc endpoint, hãy kiểm tra:

1. **Resource:** Có mô tả rõ tài nguyên và trạng thái nghiệp vụ mà URI định danh không?
2. **URI/URL:** Scheme, host, path, query có đúng không; ký tự động đã encode đúng chưa; có vô tình gửi bí mật qua URL không?
3. **Method:** Client đang đọc, tạo, thay thế, sửa một phần hay xóa? Method có đúng với hợp đồng và đặc tính retry không?
4. **Representation:** `Content-Type`, charset, content coding, schema, phiên bản dữ liệu và định dạng lỗi đã rõ chưa?
5. **Content negotiation:** Client gửi `Accept`/`Accept-Language` phù hợp; server khai báo `Vary` khi cần chưa?
6. **Cache/conditional request:** Dữ liệu có thể lưu không, có ETag/Last-Modified không, có xử lý `304` và cập nhật có điều kiện `If-Match` không?
7. **Redirect:** Client có xử lý `Location` an toàn, giữ method/body đúng và không rò credential không?
8. **Status và lỗi:** Các response `2xx/3xx/4xx/5xx` và lỗi không có HTTP response đã được xử lý riêng chưa?
9. **Bảo mật:** Server kiểm tra quyền theo từng resource, tránh trả thừa dữ liệu, cấu hình cache và log phù hợp chưa?

**Điểm cần ghi nhớ:** **resource** là thứ được định danh và tương tác, **representation** là nội dung/metadata được trao đổi để diễn tả trạng thái của resource, còn **URI/URL** là cách định danh và truy cập. HTTP kết nối ba khái niệm bằng request target, method, headers, status và body. Nắm rõ ranh giới này giúp thiết kế API dễ dùng, hiểu đúng cache và redirect, chọn representation phù hợp, cập nhật có điều kiện và xử lý lỗi truyền tải mà không nhầm giữa “đã gọi đúng URL”, “đã nhận JSON” và “nghiệp vụ đã hoàn thành”.
