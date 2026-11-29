# Nội dung yêu cầu GET và giới hạn ngữ nghĩa dùng chung

Khi gọi API, ta thường nghe câu “**GET không có body**”. Câu này giúp tránh một kiểu thiết kế thiếu tương thích, nhưng nếu hiểu theo nghĩa **giao thức tuyệt đối cấm truyền nội dung trong GET** thì lại không chính xác. HTTP tách biệt **cách đóng khung một thông điệp** với **ngữ nghĩa của method**: một thông điệp GET về mặt cú pháp có thể mang content, nhưng **HTTP không định nghĩa ngữ nghĩa chung cho content của GET**. Các client, origin server, proxy, gateway và cache vì vậy không được mặc định sẽ hiểu hoặc xử lý content ấy giống nhau.

Bài này nằm trong chương **Yêu cầu HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Trong hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối, nắm rõ giới hạn của GET giúp đọc đúng thông điệp, thiết kế API, phân tích cache, redirect, content negotiation và lỗi truyền tải.

Mục tiêu sau bài học:

- Phân biệt **request content/body** của GET với **response content/body** mà GET thường trả về.
- Giải thích GET có thuộc tính **safe**, **idempotent** và khả năng được cache như thế nào.
- Hiểu vì sao HTTP không gán ngữ nghĩa chung cho GET request body, dù framing vẫn có thể biểu diễn content.
- Đánh giá rủi ro khi truyền bộ lọc qua body GET ở môi trường có cache, proxy, gateway hoặc client không cùng hợp đồng.
- Biết lúc nào dùng **path/query**, **HTTP fields**, hoặc thiết kế một endpoint **POST** với body cho truy vấn phức tạp.

## 1. Hai khái niệm “body” dễ bị nhầm

Xét request đọc sản phẩm:

```http
GET /v1/products/p-42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Ở đây **request không chứa content**. Nhưng response có thể chứa JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 36
Cache-Control: max-age=60

{"id":"p-42","name":"HTTP Handbook"}
```

Trong ví dụ minh họa này:

| Thành phần | Nằm ở đâu? | Ý nghĩa |
|---|---|---|
| `GET` | Request-line | Client muốn lấy biểu diễn của tài nguyên đích. |
| `/v1/products/p-42` | Request target | Tài nguyên được nhắm tới. |
| `Accept: application/json` | Request header | Client thích nhận một biểu diễn JSON trong response. |
| **Request content** | Không có | GET thông thường không cần gửi body để đọc tài nguyên. |
| `Content-Type: application/json` | Response header | Body của response là JSON. |
| `{"id":"p-42",...}` | **Response body** | Biểu diễn tài nguyên mà server trả về. |

**GET thường có response body** là điều hoàn toàn bình thường. Vấn đề của bài này là **body do client gửi lên trong request GET**, không phải body của response.

> Các khối HTTP trong bài là biểu diễn dễ đọc. Khi truyền HTTP/1.1 thực tế, các dòng phải kết thúc bằng CRLF (`\r\n`) và một dòng trống ngăn header với body. Độ dài content được tính theo byte, không tính số ký tự hiển thị.

## 2. GET được định nghĩa để yêu cầu lấy biểu diễn của tài nguyên

Theo RFC 9110, GET yêu cầu chuyển một **biểu diễn được chọn hiện tại** (*current selected representation*) của tài nguyên đích. Target URI được xác định từ scheme, authority, path và query, không phải bằng cách đọc một body GET không có hợp đồng chung.

```http
GET /v1/products?category=books&page=2 HTTP/1.1
Host: shop.example.test
Accept: application/json

```

Server hiểu được yêu cầu qua:

1. **Method `GET`**: client yêu cầu đọc, không yêu cầu thay đổi trạng thái nghiệp vụ.
2. **Authority `shop.example.test`**: máy chủ logic cung cấp tài nguyên.
3. **Path `/v1/products`**: tập sản phẩm.
4. **Query `category=books&page=2`**: tiêu chí lọc và phân trang do API định nghĩa.
5. **`Accept`**: định dạng biểu diễn client mong muốn, nếu server hỗ trợ.

Query ở đây **là một phần của target URI**. API có thể dùng query để xác định bộ lọc, nhưng HTTP không quy định `category` và `page` phải là key-value theo nghĩa nào: đó là hợp đồng ứng dụng.

### 2.1. GET là safe

**Safe** nghĩa là client **không yêu cầu** một hành động làm thay đổi trạng thái như mục đích chính của request. Server vẫn có thể thực hiện các hiệu ứng phụ không được client yêu cầu như ghi access log, tạo metric, tăng bộ đếm lượt xem hoặc làm mới cache.

Ví dụ thiết kế **không phù hợp với kỳ vọng safe**:

```http
GET /v1/orders/o-149/cancel HTTP/1.1
Host: api.example.test

```

Nếu request này thật sự hủy đơn, việc dùng GET là rủi ro: trình duyệt, crawler, trình tạo preview hoặc cơ chế prefetch có thể chủ động gửi GET. Nên chọn method và endpoint theo hợp đồng thao tác phù hợp, chẳng hạn `POST /v1/orders/o-149/cancel` khi đây là hành động nghiệp vụ không thể biểu diễn đơn giản bằng thay thế/xóa một tài nguyên.

**Không phải cứ đưa lệnh thay đổi vào GET body thì GET trở thành method ghi dữ liệu hợp lệ.** Ngữ nghĩa an toàn của GET vẫn giữ nguyên theo chuẩn HTTP.

### 2.2. GET là idempotent

**Idempotent** có nghĩa các hiệu ứng dự định đối với server khi thực hiện cùng một request một hoặc nhiều lần là tương đương. GET là idempotent về mặt ngữ nghĩa của method. Tuy nhiên:

- Hai lần GET liên tiếp vẫn **có thể trả hai nội dung khác nhau** nếu dữ liệu tài nguyên thay đổi giữa hai lần.
- Hai lần GET vẫn có thể ghi hai dòng log hoặc metric; các hiệu ứng phụ đó không làm GET mất tính idempotent theo định nghĩa HTTP.
- **Retry an toàn về ngữ nghĩa không bảo đảm mạng sẽ luôn thành công**; client vẫn cần giới hạn số lần retry, timeout, backoff và xét tải hệ thống.

Điểm mấu chốt: **safe** và **idempotent** mô tả ý định/hiệu ứng chuẩn của method, không phải cam kết response luôn giống nhau.

### 2.3. GET có thể được cache

GET là method phổ biến nhất mà cache HTTP hỗ trợ. Có được lưu và tái sử dụng response hay không còn phụ thuộc status, header như `Cache-Control`, điều kiện xác thực và quy tắc cache. Query **không tự khiến GET không cache được**; cache phải xử lý đúng target URI và các điều kiện biến thể như `Vary`.

Một CDN thường tạo khóa cache dựa trên method và target URI, không mặc định đưa **GET request body** vào khóa. Đây là lý do lớn khiến việc để bộ lọc trong body GET có thể gây lỗi nghiêm trọng.

## 3. HTTP có cho phép body trong request GET không?

Cần tách **ba tầng** của vấn đề:

| Tầng | Điều HTTP quy định | Kết luận thực hành |
|---|---|---|
| **Cú pháp và framing** | Khuôn dạng thông điệp không bị khóa cứng theo từng method; có thể đóng khung content trong request GET. | Không phát biểu rằng “parser HTTP luôn phải từ chối GET có body”. |
| **Ngữ nghĩa GET** | Content nhận trong GET **không có ngữ nghĩa được định nghĩa chung**, không thể thay đổi ý nghĩa hoặc đích của request. | Không thiết kế API công khai dựa vào giả định mọi bên sẽ đọc và hiểu body GET. |
| **Khả năng tương thích vận hành** | Trung gian hoặc triển khai cụ thể có thể từ chối/đóng kết nối khi thấy GET content, một phần vì rủi ro request smuggling. | Ưu tiên GET với target URI và HTTP fields chuẩn; cân nhắc POST cho bộ lọc phức tạp. |

RFC 9110, mục **9.3.1 – GET**, nêu một ranh giới quan trọng: một client **SHOULD NOT** tạo content trong GET trừ trường hợp gửi trực tiếp tới origin server đã chỉ rõ trước đó (bằng hoặc ngoài giao thức) rằng content GET có mục đích và sẽ được hỗ trợ đầy đủ. Chính origin server cũng **SHOULD NOT** dựa vào thỏa thuận riêng này vì các trung gian trên đường đi thường không biết đến thỏa thuận.

**SHOULD NOT** là ngôn ngữ quy phạm: có thể tồn tại ngoại lệ được hiểu rõ, nhưng mặc định không nên làm. Nó **không tương đương** với **MUST NOT**, và cũng **không phải** một lời bảo đảm rằng mọi server đều sẽ chấp nhận content GET.

### 3.1. Một GET có body nhìn như thế nào?

Ví dụ cố ý để minh họa **framing**, không phải thiết kế API nên áp dụng:

```http
GET /v1/products/search HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 12
Accept: application/json

{"q":"java"}
```

Body ASCII `{"q":"java"}` gồm **12 byte**. HTTP/1.1 có thể biểu diễn dữ liệu này bằng `Content-Length: 12`. Tuy nhiên, **HTTP không quy định body JSON này có nghĩa là tham số tìm kiếm `q`**, và `Content-Type: application/json` chỉ cho biết media type của content, không tự cấp ý nghĩa cho GET body.

Ví dụ trên có thể gặp những hành vi khác nhau ở một hệ thống cụ thể:

- Origin server được lập trình riêng có thể đọc và dùng `{"q":"java"}` làm bộ lọc.
- Một server hoặc framework khác có thể bỏ qua body và chỉ trả kết quả theo target URI.
- Proxy/WAF/gateway có thể từ chối request hoặc đóng kết nối.
- Cache có thể xem nhiều request cùng method và URI là một yêu cầu như nhau nếu không có thông tin phân biệt khác theo quy tắc cache.

Những hành vi đó **không tạo thành ngữ nghĩa dùng chung của HTTP**. Không nên giả định request đi thẳng đến ứng dụng chỉ vì mình đã thử thành công trên máy local.

### 3.2. Body không thể đổi target URI của GET

Xét hai request:

```http
GET /v1/products/search HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 12

{"q":"java"}
```

```http
GET /v1/products/search HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 14

{"q":"python"}
```

Hai thông điệp có **cùng method và target URI**; body khác nhau. Một ứng dụng tự viết có thể chọn trả hai danh sách khác nhau, nhưng cách phân biệt đó là **thỏa thuận riêng**, không được GET định nghĩa chung. Nếu proxy/cache lưu response theo URI mà không tính đến body, hai request có nguy cơ dùng chung một bản cache.

Thay vì phụ thuộc body:

```http
GET /v1/products/search?q=java HTTP/1.1
Host: api.example.test

```

```http
GET /v1/products/search?q=python HTTP/1.1
Host: api.example.test

```

Hai request mới có **target URI khác nhau**. Điều đó phù hợp với cách định danh tài nguyên được yêu cầu và các quy tắc cache HTTP thông thường.

### 3.3. `Content-Length: 0` và không có body

Với GET thông thường, **không cần** gửi `Content-Type` hoặc `Content-Length` nếu không có content. Một client có thể phát `Content-Length: 0` khi HTTP/1.1 đóng khung request; giá trị này chỉ chỉ ra **không có byte content**. Nó không tạo bộ lọc, không thay đổi method và không làm GET khác đi về ngữ nghĩa.

`Accept` cũng không phải “cách gửi GET body”: `Accept: application/json` chỉ diễn đạt kiểu biểu diễn **response** được chấp nhận. `Content-Type` mô tả **content thực sự gửi đi**, nếu có.

## 4. Điều gì xảy ra khi body GET đi qua proxy, CDN và cache?

Trong thực tế, request không chỉ có client và ứng dụng. Nó có thể đi qua edge CDN, load balancer, gateway, service mesh, WAF và nhiều lớp kiểm tra khác:

```mermaid
flowchart LR
    A[Client gửi GET có body] --> B[CDN hoặc HTTP cache]
    B --> C[Gateway/WAF]
    C --> D[Reverse proxy]
    D --> E[Origin server]
    B -. Cache key thường dựa trên method + URI .-> F[Response được lưu]
    C -. Có thể từ chối content GET .-> G[HTTP error/đóng kết nối]
    E -. Có thể đọc body theo quy ước riêng .-> H[Kết quả ứng dụng]
```

Sơ đồ là những **khả năng** khác nhau, không phải tất cả chúng sẽ xảy ra với mọi hạ tầng. Từng sản phẩm có cách cấu hình riêng; giới hạn của GET body nằm ở việc **không có hợp đồng chung giữa các tầng**.

### 4.1. Nguy cơ sai cache key

Giả sử ứng dụng tính kết quả tìm kiếm chỉ từ JSON body, nhưng cả hai request đều là `GET /search`. CDN chỉ dùng method + target URI làm khóa, như nhiều cache HTTP thông thường:

1. Client A gửi `GET /search` với body `{"q":"java"}`, origin trả danh sách sách Java và response cho phép cache.
2. Cache lưu response với khóa tương ứng `GET https://api.example.test/search`.
3. Client B gửi `GET /search` với body `{"q":"python"}`.
4. Cache có thể trả response của A vì URI vẫn là `/search` và body không được đưa vào khóa theo cơ chế thông thường.

Kết quả có thể là **dữ liệu sai**; nếu body còn mang điều kiện phạm vi người dùng và cache cũng cấu hình sai về quyền, hậu quả có thể nghiêm trọng hơn. Không giải quyết vấn đề bằng cách giả định `Vary` sẽ tự phân biệt **body**: `Vary` chỉ dẫn cache xét các **request header fields** được liệt kê khi lựa chọn biểu diễn, không tự biến body thành một thành phần khóa thông dụng.

### 4.2. Gateway và vấn đề request desynchronization

Các thành phần HTTP/1.1 phải thống nhất cách xác định ranh giới giữa các thông điệp trên kết nối. Ví dụ một lớp coi GET không thể có body và xử lý khác lớp tiếp theo vốn tuân theo `Content-Length`, nguy cơ các byte bị diễn giải sai ranh giới request có thể xuất hiện. Đây là nhóm nguyên nhân liên quan **HTTP request smuggling**.

Không phải cứ GET có body là tấn công; vấn đề là **parser và policy không nhất quán**. Các quy tắc an toàn chung:

- Không gửi `Content-Length` mâu thuẫn với `Transfer-Encoding` trong HTTP/1.1.
- Proxy và backend cần áp dụng quy tắc framing nhất quán theo chuẩn.
- Không giả định mọi thiết bị mạng cho phép GET content hay giữ nguyên cách đóng khung nó.
- Tránh thiết kế hợp đồng API cần đọc body của GET, nhất là API công khai hoặc API đi qua nhiều trung gian.

### 4.3. Log, truy vết và công cụ kiểm thử

Log ở proxy thường cho biết method, path, query, status và header chọn lọc nhưng **không lưu đầy đủ request body**. Nếu một hệ thống ngầm phụ thuộc GET body, các nhóm vận hành có thể thấy hai request “giống nhau” trong log nhưng response khác nhau mà không hiểu nguyên nhân.

Ngược lại, đừng đưa **access token hoặc dữ liệu nhạy cảm** vào query để né body: URL có thể bị ghi vào log, lịch sử trình duyệt hoặc liên kết được chia sẻ. Giữ dữ liệu xác thực trong cơ chế phù hợp (thường là `Authorization` qua HTTPS), áp dụng redaction và phân quyền dù dữ liệu nằm ở bất kỳ vị trí nào.

## 5. Nên đặt tham số tìm kiếm GET vào đâu?

### 5.1. Path để nhận diện tài nguyên cụ thể

```http
GET /v1/products/p-42 HTTP/1.1
Host: shop.example.test
Accept: application/json

```

`p-42` là mã sản phẩm, thuộc path vì request đang nhắm tới **một sản phẩm**. Cùng path có thể trả response khác nhau theo thời điểm và metadata thương lượng nội dung, nhưng danh tính tài nguyên không được suy ra từ một body GET tùy ý.

### 5.2. Query để lọc và phân trang

```http
GET /v1/products?category=books&maxPrice=500000&page=2 HTTP/1.1
Host: shop.example.test
Accept: application/json

```

Query thích hợp cho bộ lọc **ngắn, có thể diễn đạt trong URI, dễ chia sẻ, bookmark, log và phân biệt trong cache**. Những tham số này là một phần của target URI, nhưng ý nghĩa cụ thể như `maxPrice` phải do hợp đồng API xác định.

Khi encode query, chú ý các ký tự dành riêng. Ví dụ tìm `C++ & Java`:

```http
GET /v1/products?q=C%2B%2B%20%26%20Java HTTP/1.1
Host: shop.example.test

```

`%2B` biểu diễn dấu cộng như dữ liệu, `%20` là dấu cách, `%26` là dấu `&` nằm trong dữ liệu thay vì dấu phân cách query. Một số quy ước form URL-encoded dùng `+` cho dấu cách, nhưng không phải mọi thành phần URI đều diễn giải như vậy. Hãy để thư viện URI mã hóa **từng thành phần** đúng cách.

**Giới hạn cần xét:** URI quá dài có thể bị client, reverse proxy hoặc server từ chối bằng `414 URI Too Long`. Không có một giới hạn độ dài URL thống nhất áp dụng cho tất cả sản phẩm HTTP; cần kiểm tra hệ thống thực tế.

### 5.3. HTTP fields cho điều kiện và đàm phán response

```http
GET /v1/products/p-42 HTTP/1.1
Host: shop.example.test
Accept: application/json
Accept-Language: vi
If-None-Match: "p-42-v7"
Cache-Control: no-cache

```

Ở đây:

- `Accept: application/json` — client muốn nhận JSON.
- `Accept-Language: vi` — client thích tiếng Việt nếu có biến thể thích hợp.
- `If-None-Match: "p-42-v7"` — conditional GET; nếu validator khớp và điều kiện phù hợp, response có thể là `304 Not Modified`, không mang response body.
- `Cache-Control: no-cache` — yêu cầu cache tái xác thực thành công trước khi dùng response đã lưu; **không có nghĩa tuyệt đối cấm lưu**.

Các field này **không phải GET body**. Chúng là metadata/điều kiện được HTTP và ứng dụng hiểu. Khi lựa chọn biểu diễn theo request header như `Accept-Language`, response có thể cần `Vary: Accept-Language` để cache phân biệt biến thể.

### 5.4. Range để tải một phần biểu diễn

```http
GET /files/manual.pdf HTTP/1.1
Host: docs.example.test
Range: bytes=0-1023

```

Một server hỗ trợ range có thể trả `206 Partial Content` cùng `Content-Range` và 1.024 byte đầu của biểu diễn, hoặc bỏ qua `Range` và trả biểu diễn đầy đủ bằng `200 OK` theo ngữ nghĩa phù hợp. `Range` là request header có định nghĩa chuẩn, **không cần đưa danh sách byte mong muốn vào GET body**.

## 6. Khi bộ lọc quá phức tạp: thiết kế một yêu cầu khác

Một bộ lọc có thể bao gồm hàng trăm ID, điều kiện lồng nhau, khoảng giá và truy vấn tổ hợp:

```json
{
  "filters": {
    "categories": ["books", "software"],
    "price": {"min": 100000, "max": 1500000},
    "sellerIds": ["s-17", "s-24", "s-31"],
    "operator": "AND"
  },
  "sort": [{"field": "price", "direction": "asc"}],
  "pageSize": 100
}
```

Thay vì dùng body trong GET, có thể thiết kế:

```http
POST /v1/products/search HTTP/1.1
Host: shop.example.test
Content-Type: application/json
Accept: application/json

{"filters":{"categories":["books","software"]},"pageSize":100}
```

Endpoint này có thể **chỉ tìm kiếm**, không làm thay đổi dữ liệu nghiệp vụ. Tuy nhiên, method **POST không được định nghĩa là safe hoặc idempotent theo mặc định**, ngay cả khi path chứa chữ `search`. Tài liệu API phải nêu rõ quy tắc retry, giới hạn input, khả năng cache ứng dụng và phương án lưu/chia sẻ kết quả.

| Tiêu chí | `GET /products?...` | `POST /products/search` với JSON body |
|---|---|---|
| Biểu diễn tiêu chí | Query trong target URI | Body do API định nghĩa |
| Khả năng bookmark/chia sẻ | Thuận tiện, URL mang tiêu chí | Cần lưu bộ lọc hoặc cơ chế tạo liên kết riêng |
| Cache HTTP thông thường | GET được hỗ trợ rộng, xét target URI và header liên quan | POST có thể được cache theo điều kiện hẹp của chuẩn nhưng **không nên mặc định** hạ tầng sẽ hỗ trợ |
| Mức độ phức tạp dữ liệu | Phù hợp tiêu chí gọn | Phù hợp cấu trúc lớn/lồng nhau |
| Safe/idempotent mặc định của method | Safe, idempotent | Không được mặc định như vậy |
| Dữ liệu nhạy cảm | URL dễ xuất hiện trong log, lịch sử | Body cũng có thể bị log; vẫn cần TLS/redaction |

Một biến thể thiết kế hữu ích cho kết quả có thể chia sẻ là **tạo tài nguyên truy vấn**: POST bộ lọc đến `/searches`, server lưu cấu hình và trả URI như `/searches/s-42`; client sau đó GET URI đó để đọc kết quả. Mô hình này cần hợp đồng rõ về thời gian sống, quyền truy cập và việc quản lý tài nguyên truy vấn.

### 6.1. Có nên dùng GET body nếu cả client và server đều do mình kiểm soát?

Đó vẫn là ngoại lệ cần đánh giá nghiêm túc:

1. Có chắc **client gửi trực tiếp tới origin** và origin đã thông báo rõ rằng GET content được hỗ trợ?
2. Có proxy, service mesh, gateway, CDN, WAF, tracing agent hoặc thư viện HTTP nào có thể chặn, bỏ qua hoặc thay đổi request không?
3. Cache xử lý thế nào nếu response khác nhau theo body nhưng URI giống nhau?
4. Test và cơ chế retry, observability, logging có diễn giải đúng trường hợp này không?
5. Nếu hệ thống thay đổi hạ tầng sau này, hợp đồng riêng có còn đứng vững không?

Ngay cả khi thử nghiệm thành công, **RFC vẫn khuyến cáo origin server không dựa vào thỏa thuận riêng** để nhận GET content, bởi các thành phần trung gian có thể không biết thỏa thuận. Vì vậy, với API mới, **thiết kế dùng query/header chuẩn hoặc POST chuyên biệt thường dễ duy trì và tương thích hơn**.

## 7. So sánh với body ở HEAD, DELETE và các method khác

Không nên diễn giải vấn đề như một ngoại lệ chỉ thuộc riêng GET. HTTP dùng cùng cơ chế framing cho các method, nhưng **ngữ nghĩa của content** phụ thuộc method:

| Method | Nội dung request thường dùng | Ngữ nghĩa quan trọng |
|---|---|---|
| `GET` | Thường không gửi content | Content GET **không có ngữ nghĩa chung**, không thể đổi meaning/target; client được khuyến cáo không gửi. |
| `HEAD` | Thường không gửi content | Tương tự, content của request HEAD không có ngữ nghĩa chung; response HEAD không có content. |
| `DELETE` | Thường không gửi content | Content DELETE không có ngữ nghĩa chung và có thể gây vấn đề tương thích. |
| `POST` | Thường có body khi gửi dữ liệu | Content được xử lý theo ngữ nghĩa tài nguyên đích; hành vi cụ thể do API quyết định. |
| `PUT` | Thường mang biểu diễn tài nguyên | Client yêu cầu tạo/thay thế trạng thái tài nguyên đích theo hợp đồng. |
| `PATCH` | Mang tài liệu sửa đổi một phần | Media type của patch quyết định cách diễn giải thay đổi; không mặc định idempotent. |

**Đừng suy luận từ method rằng request luôn phải hoặc luôn không được có body**. Cần tách **message framing** khỏi **semantics**, đồng thời lựa chọn thiết kế phù hợp với phương thức và các tầng HTTP trung gian.

## 8. HTTP/1.1, HTTP/2 và HTTP/3: thay framing, giữ ngữ nghĩa

### 8.1. HTTP/1.1

HTTP/1.1 biểu diễn request-line và header thành các dòng văn bản. Một GET bình thường:

```http
GET /v1/products?q=java HTTP/1.1
Host: api.example.test
Accept: application/json

```

Khi có content, framing xác định độ dài nội dung, chẳng hạn thông qua `Content-Length` hoặc `Transfer-Encoding: chunked` theo các quy tắc HTTP/1.1. Điều này chỉ cho biết **đọc các byte content ở đâu**, không làm GET content có ngữ nghĩa dùng chung. Không được gửi đồng thời `Content-Length` và `Transfer-Encoding` trong cùng một request HTTP/1.1.

### 8.2. HTTP/2 và HTTP/3

Một GET thông thường trên HTTP/2 hoặc HTTP/3 có thể hiển thị logic như:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /v1/products?q=java
accept: application/json
```

Đây là **biểu diễn logic**, không phải byte thô trên đường truyền. HTTP/2 dùng header block với HPACK và DATA frames; HTTP/3 dùng QPACK cùng dữ liệu trên QUIC streams. Nếu một implementation truyền DATA trong request GET thì về mặt framing vẫn có thể có content, nhưng **không tự sinh ra ngữ nghĩa body GET được hỗ trợ chung**. HTTP/2/3 không dùng `Transfer-Encoding: chunked` của HTTP/1.1.

| Khía cạnh | HTTP/1.1 | HTTP/2/3 |
|---|---|---|
| Method | Nằm trong request-line | `:method` |
| Đích | Request-target và `Host` | `:scheme`, `:authority`, `:path` |
| Header | Các dòng `Name: Value` | Header block được mã hóa |
| Body/content | Framing của HTTP/1.1 | DATA và kết thúc stream |
| Ngữ nghĩa GET content | Không có ngữ nghĩa chung | **Vẫn không có ngữ nghĩa chung** |

Khi gateway chuyển đổi giữa các phiên bản, phải bảo toàn method, target URI, header liên quan và framing hợp lệ. Không nên xem việc nâng cấp từ HTTP/1.1 lên HTTP/2 như “cách sửa” một hợp đồng API phụ thuộc GET body.

## 9. Thực hành với curl: quan sát thay vì phỏng đoán

Những lệnh sau dành cho server thử nghiệm do bạn kiểm soát tại `http://localhost:8080`. Nếu server không chạy hoặc không có endpoint tương ứng, lệnh sẽ lỗi; mục đích là hiểu request được tạo.

### 9.1. GET với query đúng vai trò

```bash
curl --http1.1 -i -v --get \
  --data-urlencode 'q=C++ & Java' \
  --data-urlencode 'page=2' \
  'http://localhost:8080/v1/products'
```

`--get` yêu cầu curl đưa dữ liệu từ `--data-urlencode` vào **URL query** thay vì gửi thành request content. Trong verbose trace, kiểm tra request target tương ứng và việc server hiểu đúng dấu `+` và `&` trong chuỗi tìm kiếm.

### 9.2. Minh họa GET có content trong môi trường cô lập

Lệnh sau **cố ý tạo tình huống không nên dùng cho API thông thường**:

```bash
curl --http1.1 -i -v \
  --request GET \
  -H 'Content-Type: application/json' \
  --data-binary '{"q":"java"}' \
  'http://localhost:8080/v1/products/search'
```

`curl --request GET` chỉ định method, còn `--data-binary` vẫn yêu cầu gửi content. Nếu server hỗ trợ và công cụ thiết lập framing hợp lệ, request có thể đến được origin. **Thành công ở local không chứng minh** CDN, API gateway, browser hoặc các thư viện client khác sẽ hỗ trợ GET content theo cùng cách. Không dùng lệnh này để gửi dữ liệu tới hệ thống sản xuất trừ khi có hợp đồng thử nghiệm rõ ràng.

### 9.3. POST cho bộ lọc có cấu trúc

```bash
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"filters":{"categories":["books","software"]},"pageSize":100}' \
  'http://localhost:8080/v1/products/search'
```

Không cần thêm `-X POST`: với `--data-binary`, curl thường chọn POST khi chưa có method được chỉ định. Server phải triển khai endpoint POST tìm kiếm và định nghĩa rõ response; curl không tự tạo chức năng search.

### 9.4. Quan sát conditional GET

```bash
curl --http1.1 -i -v \
  -H 'If-None-Match: "p-42-v7"' \
  'http://localhost:8080/v1/products/p-42'
```

Response có thể là `304 Not Modified` khi ETag phù hợp, hoặc `200 OK` với biểu diễn mới. Trong cả hai trường hợp, điều kiện nằm ở **HTTP header**, không nằm trong body GET.

## 10. Tình huống chẩn đoán

| Hiện tượng | Phân tích cần làm |
|---|---|
| GET có body chạy local nhưng lỗi qua proxy | Kiểm tra chính sách proxy/WAF, parser và framing, liệu trung gian có chặn hoặc bỏ qua content GET hay không. |
| GET tìm `java` nhưng nhận cache kết quả `python` | Kiểm tra hai request có cùng URI nhưng khác body, cấu hình cache key và `Vary`; không tự giả định cache xét body. |
| `400 Bad Request` hoặc đóng kết nối | Kiểm tra request-line, `Host`, `Content-Length`, `Transfer-Encoding` và cách gateway xác định ranh giới request. |
| `414 URI Too Long` | Bộ lọc query vượt giới hạn triển khai; cân nhắc rút gọn URI hoặc POST search có body. |
| `431 Request Header Fields Too Large` | Không cố chuyển JSON lớn từ GET body sang header để né giới hạn. |
| `406 Not Acceptable` | `Accept` không phù hợp với biểu diễn server hỗ trợ; không liên quan trực tiếp đến việc GET có body. |
| `304 Not Modified` | Conditional GET với validator phù hợp; response không có body và client có thể dùng biểu diễn đã cache hợp lệ. |
| API trả kết quả khác khi body không đổi | Kiểm tra dữ liệu nguồn, query, header thương lượng, quyền người dùng, cache và trạng thái thời gian; GET không bảo đảm response bất biến. |

Khi đọc trace, phân biệt **request content** với **response content**, sau đó đối chiếu method, target URI, request headers, framing, response status và route qua intermediaries. Các lỗi TLS/DNS/timeout có thể xảy ra **trước khi có HTTP response** nên không nên suy ra GET body là nguyên nhân chỉ từ việc không nhận status.

## 11. Ví dụ thiết kế Spring Boot

Một controller minh họa hai hợp đồng tìm kiếm, có ưu tiên GET với query cho nhu cầu đơn giản và POST với body khi bộ lọc phức tạp:

```java
@RestController
@RequestMapping("/v1/products")
class ProductController {
    private final ProductService service;

    ProductController(ProductService service) {
        this.service = service;
    }

    // GET: tiêu chí gọn gàng nằm trong URI query.
    @GetMapping(produces = "application/json")
    List<ProductView> list(
            @RequestParam(required = false) String q,
            @RequestParam(defaultValue = "1") int page) {
        return service.list(q, page);
    }

    // POST: tiêu chí phức tạp nằm trong JSON body theo hợp đồng riêng.
    @PostMapping(
        path = "/search",
        consumes = "application/json",
        produces = "application/json"
    )
    List<ProductView> search(@RequestBody SearchRequest request) {
        return service.search(request);
    }
}
```

`ProductService`, `ProductView` và `SearchRequest` là kiểu ứng dụng phải tự định nghĩa; snippet tập trung vào cách bind HTTP. Chỉ vì framework có khả năng bind một body cho method nào đó **không khiến method ấy có ngữ nghĩa body theo HTTP**. Khi viết controller công khai, ưu tiên hợp đồng mà browser, proxy, cache và client thông dụng đều hiểu.

Với endpoint POST tìm kiếm, API nên ghi rõ đây là thao tác **chỉ đọc ở mức nghiệp vụ**, giới hạn payload, schema, chính sách retry và khả năng cache nếu cần. Không gọi nó “safe theo chuẩn HTTP” chỉ vì implementation hiện tại không sửa database.

## 12. Tự kiểm tra và đáp án

### Bài 1 — Body của GET hay response của GET?

Client gửi `GET /v1/products/p-42` không có body, server trả `200 OK` với JSON. Khẳng định “GET có body nên sai chuẩn” đúng không?

**Đáp án:** Không. JSON trong trường hợp này là **response content**, rất bình thường khi GET lấy biểu diễn. Cần xác định body đang nằm ở phía **request** hay **response**.

### Bài 2 — Có phải HTTP cấm mọi GET request body?

Một client gửi `GET /search` với `Content-Length: 12` và body `{"q":"java"}`. Dựa trên HTTP, có được nói thông điệp này luôn sai cú pháp vì method GET không?

**Đáp án:** Không. Framing và method là hai lớp khác nhau. GET request content **không có ngữ nghĩa chung**, client được RFC 9110 khuyến cáo **SHOULD NOT** tạo content trừ trường hợp ngoại lệ rất hạn chế. Server/trung gian có thể bỏ qua, từ chối hoặc xử lý khác nhau; cú pháp có thể đóng khung body không có nghĩa dùng body là thiết kế tương thích.

### Bài 3 — Vì sao cùng URL có thể sai cache?

Hai GET đều nhắm `https://api.example.test/search`, body lần lượt `{"q":"java"}` và `{"q":"python"}`. CDN chỉ phân biệt method + target URI. Rủi ro là gì?

**Đáp án:** Cache có thể dùng response của lần tìm Java cho lần tìm Python vì **URI giống nhau** và cache không mặc định đưa body GET vào khóa. Nên dùng `/search?q=java`, `/search?q=python` hoặc một hợp đồng POST search khác phù hợp.

### Bài 4 — Body GET và thuộc tính safe

API có `GET /orders/o-149`, body `{"cancel":true}` khiến server hủy đơn. Thiết kế này có tương thích với ngữ nghĩa GET không?

**Đáp án:** Không. GET là safe theo chuẩn; body không được dùng để thay đổi ý nghĩa hoặc đích của method. Hủy đơn là yêu cầu thay đổi trạng thái, nên cần endpoint và method có ngữ nghĩa phù hợp (ví dụ POST action theo hợp đồng).

### Bài 5 — Tìm kiếm có hàng trăm điều kiện

Một bộ lọc phức tạp không còn phù hợp với query ngắn và server giới hạn độ dài URI. Có nên chuyển ngay bộ lọc vào body GET?

**Đáp án:** Không nên. Cân nhắc endpoint `POST /search` nhận JSON body với quy tắc retry, cache và schema được tài liệu hóa, hoặc thiết kế tài nguyên truy vấn có URI riêng. Body GET không có ngữ nghĩa chung, gây rủi ro trên intermediaries.

### Bài 6 — `Accept` và `Content-Type`

Client muốn GET nhận JSON nhưng không gửi request content. Nên đặt header nào?

**Đáp án:** Dùng `Accept: application/json`. Không cần `Content-Type: application/json` nếu request không có content; `Content-Type` mô tả body thực sự gửi lên, không mô tả định dạng response mong muốn.

### Bài 7 — GET có thể thay đổi giữa hai lần gọi?

`GET /stock/p-42` lần đầu trả số lượng 10, lần sau trả 9 vì có người khác mua hàng. GET có mất tính idempotent không?

**Đáp án:** Không. Idempotency của GET nói về **hiệu ứng dự định của cùng một request lên server**, không bảo đảm biểu diễn được đọc từ server luôn bất biến. Dữ liệu thay đổi bởi thao tác khác có thể làm response khác nhau.

### Bài 8 — GET có điều kiện

Client đã cache bản với ETag `"p-v3"`. Muốn hỏi server liệu bản đó đã thay đổi chưa mà không tải lại toàn bộ, cần đặt ETag vào đâu và có thể nhận gì?

**Đáp án:** Gửi `If-None-Match: "p-v3"` trong **request header**. Nếu validator phù hợp trong điều kiện áp dụng, server có thể trả `304 Not Modified` không có response content; nếu nội dung đổi, thường trả `200 OK` cùng biểu diễn mới.

## 13. Checklist trước khi dùng GET cho một API

| Câu hỏi | Dấu hiệu thiết kế đúng hướng |
|---|---|
| Client thực sự cần lấy biểu diễn của tài nguyên? | GET mô tả thao tác đọc, không yêu cầu sửa dữ liệu. |
| Target URI diễn đạt đủ tài nguyên và tiêu chí lựa chọn? | ID nằm ở path, bộ lọc ngắn ở query theo hợp đồng. |
| Định dạng response rõ ràng? | `Accept` và quy tắc content negotiation được hiểu đúng. |
| Cần precondition/cache? | Dùng `If-None-Match`, `If-Modified-Since` hoặc `Cache-Control` với ngữ nghĩa chuẩn. |
| Có phụ thuộc GET request body không? | Mặc định **không**; xem lại thiết kế để tương thích qua các tầng HTTP. |
| Query quá dài hoặc quá phức tạp? | Cân nhắc POST search hoặc tài nguyên truy vấn có URI riêng. |
| Có dữ liệu bí mật trên URL không? | Sử dụng cơ chế chứng thực phù hợp, HTTPS và redaction. |
| Cache có phân biệt đúng biểu diễn không? | Khóa theo URI/method phù hợp, response `Vary` và chính sách riêng tư đúng. |
| Hệ thống đi qua nhiều giao thức hoặc proxy? | Framing và header được giữ nhất quán; không giả định GET body được hỗ trợ mọi nơi. |

## Ghi nhớ

**GET là phương thức yêu cầu đọc biểu diễn của tài nguyên, có ngữ nghĩa safe và idempotent.** GET thường **nhận body trong response**; request GET thông thường **không cần body**. HTTP có thể đóng khung content trong một request GET, nhưng **không có ngữ nghĩa chung cho content đó**; client được RFC 9110 khuyến cáo không tạo GET content trong các tình huống thông thường.

Đối với truy vấn đơn giản, dùng **path và query** để xác định đích, dùng **HTTP fields chuẩn** cho thương lượng và điều kiện. Với tìm kiếm phức tạp cần JSON payload, hãy thiết kế endpoint riêng như **POST /search** với các cam kết rõ ràng về schema, retry và cache. **Khả năng thực thi được một request không đồng nghĩa các thành phần của HTTP đều hiểu cùng một ngữ nghĩa.**

**Tài liệu chuẩn tham khảo:** RFC 9110 (*HTTP Semantics*, mục 9.3.1 về GET, mục 9.2 về thuộc tính method và mục 13 về conditional requests); RFC 9111 (*HTTP Caching*); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 3986 (*URI Generic Syntax*); RFC 9113 (*HTTP/2*) và RFC 9114 (*HTTP/3*).
