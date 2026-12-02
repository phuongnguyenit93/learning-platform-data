# Tên trường, giá trị trường và các quy tắc đọc cơ bản trong HTTP

Khi một client gọi API, thông điệp HTTP không chỉ có method, URL hay status code. Nó còn chứa các **trường HTTP (HTTP fields)**: những cặp **tên trường (field name)** và **giá trị trường (field value)** để client, server và proxy truyền metadata và chỉ dẫn xử lý. Trường HTTP hỗ trợ xác thực, lựa chọn biểu diễn, cache, chuyển hướng, phân định nội dung và nhiều hành vi khác.

Chẳng hạn, `Accept: application/json` là một HTTP field. `Accept` là **tên**, còn `application/json` là **giá trị**. Trong HTTP/1.1, cặp này được biểu diễn bằng một *field line* nằm trong header section:

```http
GET /catalog HTTP/1.1
Host: api.example.test
Accept: application/json
If-None-Match: "catalog-v3"

```

Đọc đúng tên và giá trị giúp phân tích cả vòng HTTP request–response: client muốn nhận loại dữ liệu gì, server thực sự trả gì, vì sao cache nhận `304 Not Modified`, tại sao xuất hiện redirect `Location` và vì sao request bị từ chối vì định dạng không hỗ trợ.

**Mục tiêu bài học:** Nhận diện chính xác cú pháp `Name: value` trong HTTP/1.1; hiểu tên trường và giá trị trường có các quy tắc khác nhau; đọc khoảng trắng, field lặp, field danh sách, field rỗng và các giá trị có dấu đặc biệt; áp dụng vào chẩn đoán lỗi trên HTTP/1.1, HTTP/2 và HTTP/3.

## 1. Field nằm ở đâu trong một HTTP message?

Trong HTTP/1.1, một thông điệp thường được đọc theo thứ tự:

```text
START-LINE\r\n
Field-Name: field value\r\n
Another-Field: another value\r\n
\r\n
[MESSAGE BODY nếu có]
```

`\r\n` ở đây là ký hiệu cho **hai byte CR và LF**, không phải bốn ký tự được gửi nguyên văn. Phần trong dấu ngoặc vuông chỉ mang tính giải thích.

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| **Start-line** | `POST /v1/items HTTP/1.1` | Thông tin điều khiển: method và đích của request, hoặc status của response |
| **Field name** | `Content-Type` | Chỉ ra trường nào đang được cung cấp |
| **Dấu phân cách** | `:` | Ngăn tên trường với giá trị trong HTTP/1.1 |
| **Field value** | `application/json` | Metadata/chỉ dẫn với cú pháp theo từng trường |
| **Dòng trống** | Một `CRLF` sau field line cuối | Kết thúc header section |
| **Body** | JSON, HTML, ảnh, file | Các byte nội dung nếu thông điệp có body |

Ví dụ một request hoàn chỉnh:

```http
POST /v1/items HTTP/1.1
Host: api.example.test
Accept: application/json
Content-Type: application/json
Content-Length: 20

{"sku":"A1","qty":2}
```

Trong thông điệp này, `POST /v1/items HTTP/1.1` là **request line**, bốn dòng tiếp theo là **field lines**, dòng trống kết thúc header section và JSON cuối là **body** dài 20 byte ASCII. Việc gửi `Content-Type: application/json` không thay cho chính body JSON, cũng không thay cho method hoặc request target.

HTTP còn hỗ trợ **trailer fields** (trong những trường hợp phù hợp), xuất hiện *sau* content thay vì trong header section. Về ngữ nghĩa chúng vẫn là HTTP fields, nhưng vị trí và khả năng được truyền qua các trung gian phải được xét riêng.

## 2. Quy tắc đặt tên trường (field name)

### 2.1. Tên field phải là một token hợp lệ

Tên field theo HTTP sử dụng cú pháp **token**: ít nhất một ký tự từ nhóm chữ cái ASCII, chữ số hoặc một số dấu đặc biệt được cho phép. Các ký tự dấu hợp lệ bao gồm `!`, `#`, `$`, `%`, `&`, dấu nháy đơn, `*`, `+`, `-`, `.`, `^`, `_`, dấu backtick (ASCII 0x60), `|` và `~`.

| Tên đề xuất | Hợp lệ về cú pháp tên? | Giải thích |
| --- | --- | --- |
| `Content-Type` | Có | Chữ ASCII và dấu gạch nối |
| `X-Request-Id` | Có | Tên custom có cú pháp hợp lệ |
| `Trace_Id` | Có | Dấu gạch dưới được phép ở cấp token; hạ tầng có thể có quy định riêng |
| `Cache.Control` | Có | Dấu chấm hợp lệ nhưng không đồng nghĩa tên này đã được chuẩn hóa |
| `Content Type` | Không | Tên field không được chứa dấu cách |
| `Tên-Trường` | Không | Các chữ có dấu không thuộc token ASCII của tên trường |
| `:method` | Không trong HTTP/1.1 | Tên bắt đầu bằng dấu `:` không hợp lệ; đây là pseudo-header HTTP/2/3 |
| Tên rỗng | Không | Token phải có ít nhất một ký tự |

**Hợp lệ về cú pháp không đồng nghĩa có cùng ngữ nghĩa.** `Cache.Control` và `Cache-Control` là **hai tên khác nhau**. Server không được tự xem một field không được định nghĩa là đồng nghĩa với một field chuẩn chỉ vì chúng trông tương tự.

### 2.2. Tên field không phân biệt chữ hoa/thường

Theo HTTP semantics, các cách viết sau chỉ **cùng một tên trường**:

```text
Content-Type
content-type
CONTENT-TYPE
```

Khi tra cứu field, HTTP library phải so khớp tên **không phân biệt hoa/thường**. Đây là quy tắc của **tên**; không được áp dụng tùy tiện cho **giá trị**.

Chẳng hạn, `ETag: "Catalog-V3"` và `ETag: "catalog-v3"` là các entity tag có phần opaque khác nhau. Nếu client tự đổi case của ETag, việc kiểm tra cache có thể không còn đúng.

Trong HTTP/2 và HTTP/3, tên field thông thường khi mã hóa trên wire **phải viết chữ thường**. Điều này tương thích với việc so sánh tên không phân biệt hoa/thường của HTTP semantics.

### 2.3. Tên phải đứng sát dấu hai chấm trong HTTP/1.1

```text
Content-Type: application/json   ← đúng
Content-Type : application/json  ← sai vì có khoảng trắng trước dấu ":"
```

Không đặt dấu cách hay tab ngang giữa tên field và dấu `:`. Với HTTP/1.1, server phải từ chối request có whitespace tại vị trí đó bằng `400 Bad Request`. Dung sai tùy tiện của một thành phần trung gian có thể khiến các bên diễn giải khác nhau và làm phát sinh vấn đề phân tích thông điệp.

## 3. Quy tắc với giá trị trường (field value)

**Mỗi tên trường có ngữ pháp giá trị riêng.** Cùng đứng sau dấu `:`, giá trị có thể là số, token, media type, URI reference, entity tag, ngày HTTP hoặc danh sách các lựa chọn. Không có một kiểu dữ liệu chung để parse tất cả HTTP field values.

| Field line | Loại thông tin trong giá trị | Điều cần chú ý |
| --- | --- | --- |
| `Content-Length: 20` | Số độ dài theo byte | Có quy tắc nghiêm ngặt khi áp dụng vào framing |
| `Content-Type: application/json` | Media type | Mô tả kiểu representation data của thông điệp |
| `Accept: application/json, text/plain;q=0.5` | Danh sách media type với trọng số | Nêu thứ client có thể chấp nhận ở response |
| `Content-Type: text/plain; charset=utf-8` | Media type và tham số | Dấu `;` tách tham số của media type |
| `Cache-Control: max-age=60` | Cache directive | Ý nghĩa phụ thuộc field và ngữ cảnh cache |
| `ETag: "catalog-v3"` | Entity tag | Dấu nháy thuộc cú pháp; phần tag không nên tự đổi |
| `If-None-Match: "catalog-v3"` | Điều kiện theo entity tag | Dùng với request có điều kiện |
| `Location: /login` | URI reference | Tùy status: redirect hoặc URI tài nguyên được tạo |
| `Date: Sun, 06 Nov 1994 08:49:37 GMT` | HTTP-date | Dấu phẩy thuộc định dạng ngày, không phải dấu tách field |

### 3.1. Khoảng trắng tùy chọn (OWS)

Trong cú pháp field line của HTTP/1.1:

```abnf
field-line = field-name ":" OWS field-value OWS
OWS        = *( SP / HTAB )
```

`SP` là dấu cách, `HTAB` là tab ngang, còn `OWS` là *optional whitespace* ở các vị trí được phép. Khi đọc field value, bên nhận bỏ khoảng trắng đầu/cuối theo quy tắc cú pháp, nhưng phải tôn trọng khoảng trắng **bên trong giá trị** theo định nghĩa của field.

```text
Accept:   application/json   \r\n
        ^^^                ^^^
       OWS đầu            OWS cuối
```

Sau xử lý OWS, giá trị là `application/json`. Không vì vậy mà xóa tất cả dấu cách trong giá trị như `User-Agent: ExampleClient/1.0 (demo client)`: khoảng trắng bên trong có thể là một phần cấu trúc giá trị.

Một field có thể có giá trị rỗng về cú pháp dòng:

```text
X-Demo: \r\n
```

`X-Demo` vẫn là tên field; giá trị sau OWS là rỗng. Việc một giá trị rỗng có được chấp nhận về **ngữ nghĩa** hay không phụ thuộc định nghĩa trường cụ thể. Dòng `X-Demo: ` khác với **dòng trống chỉ gồm CRLF** dùng để kết thúc header section.

### 3.2. Dấu phẩy, chấm phẩy và nháy kép không có nghĩa chung

```http
Accept: application/json;q=1.0, text/plain;q=0.5
Content-Type: text/plain; charset=utf-8
ETag: "Item-V7"
Location: https://app.example.test/login?next=%2Fdashboard
```

- Trong `Accept`, dấu phẩy phân tách lựa chọn theo ngữ pháp danh sách; tham số `q` đặt trọng số.
- Trong `Content-Type`, dấu `;` phân tách tham số media type, chẳng hạn charset.
- Trong `ETag`, nháy kép là thành phần của cú pháp entity tag.
- Trong `Location`, `https:` là scheme của URI và `?` bắt đầu query, không phải cú pháp field mới.

Vì vậy không nên tự viết một hàm “tách mọi field value bằng dấu phẩy” hoặc “bỏ mọi dấu nháy trong value”. Muốn hiểu đúng phải theo **ngữ pháp của trường đang đọc**.

### 3.3. Nội dung không phải ASCII trong giá trị

Tên trường phải dùng token ASCII. Với giá trị, HTTP quy định byte và cú pháp theo từng trường; **không có quy tắc rằng mọi header value là chuỗi Unicode UTF-8 tùy ý**. Khi cần truyền văn bản có dấu trong một field cụ thể, hãy dùng cơ chế mã hóa/biểu diễn mà trường đó cho phép, như URI encoding ở vị trí phù hợp. Dữ liệu ứng dụng tự do thường thích hợp đặt trong **body** với `Content-Type` và cách mã hóa rõ ràng.

## 4. Đọc một field line HTTP/1.1 theo trình tự

Xét response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=60
ETag: "catalog-v3"

{"id":7,"name":"Book"}
```

Dòng `HTTP/1.1 200 OK` là **status line** chứ không phải field. Các dòng `Content-Type`, `Cache-Control` và `ETag` là **header field lines**. Dòng trống tiếp theo kết thúc header, sau đó là JSON content.

Đọc theo các bước:

1. **Đọc start-line trước** để biết đó là request hay response và lấy method/đích hoặc status code.
2. **Đọc từng field line đến CRLF**; nhận diện dấu `:` phân cách tên/giá trị.
3. **Kiểm tra tên token hợp lệ**, không có khoảng trắng trước dấu hai chấm; so sánh tên không phân biệt hoa/thường.
4. **Xử lý OWS ở đầu/cuối value** rồi diễn giải giá trị theo cú pháp của **tên trường đó**.
5. **Kiểm tra trường lặp tên** theo quy tắc kết hợp riêng; không tự động nối mọi dòng.
6. **Gặp dòng trống thì dừng đọc header**, sau đó mới xác định có body không và body kết thúc ở đâu theo method/status/framing.

```mermaid
flowchart TD
    A["Bắt đầu đọc field line"] --> B{"Dòng rỗng?"}
    B -->|Có| F["Header section kết thúc"]
    B -->|Không| C["Tách tên và giá trị tại dấu ':'"]
    C --> D{"Tên token hợp lệ? Không có whitespace trước ':'?"}
    D -->|Không| X["Xử lý message không hợp lệ"]
    D -->|Có| E["Loại OWS đầu/cuối và parse theo field"]
    E --> G["Áp dụng quy tắc field lặp nếu có"]
    G --> A
```

Sơ đồ chỉ phục vụ **đọc hiểu**; một parser HTTP thực tế còn cần các quy tắc lỗi, giới hạn kích thước, thứ tự framing và các trường hợp giao thức đặc biệt trong RFC 9110/9112.

### 4.1. Tên hợp lệ không đồng nghĩa giá trị hợp lệ

```text
Content-Length: many
```

`Content-Length` là tên field hợp lệ, nhưng `many` **không phải độ dài hợp lệ**. Khi kiểm tra thông điệp, có ba mức khác nhau:

| Mức kiểm tra | Ví dụ sai | Tại sao sai? |
| --- | --- | --- |
| **Cú pháp dòng** | `Content Type: text/plain` | Tên field chứa khoảng trắng |
| **Cú pháp giá trị** | `Content-Length: many` | Không phải số độ dài theo cú pháp `Content-Length` |
| **Ngữ nghĩa toàn thông điệp** | Request HTTP/1.1 có hai field `Host` | Không hợp lệ dù từng dòng `Host: ...` trông đúng cú pháp |

Ngoài ra, body không tự động hợp lệ chỉ vì có `Content-Type: application/json`; ứng dụng vẫn phải parse và kiểm tra JSON thực tế sau khi đọc đủ byte.

## 5. Trường lặp tên và quy tắc kết hợp giá trị

Trong một message có thể thấy **cùng tên field trên nhiều dòng**. Có field được định nghĩa theo danh sách, có field không được kết hợp, và có field đặc biệt quan trọng đối với framing. Đây là lý do không nên xem headers như một dictionary chỉ chứa một chuỗi value cho mỗi tên mà không biết quy tắc của nó.

### 5.1. Field có cú pháp danh sách

Ví dụ:

```http
Accept: application/json
Accept: text/plain;q=0.5
```

Vì `Accept` được định nghĩa có cú pháp danh sách, các giá trị có thể được kết hợp theo quy tắc tương ứng, **giữ nguyên thứ tự**, thành:

```http
Accept: application/json, text/plain;q=0.5
```

Các field như `Cache-Control` và `Vary` cũng có cú pháp nhiều thành phần với quy tắc riêng. Không tách mọi giá trị ở từng dấu phẩy một cách mù quáng: dấu phẩy có thể thuộc chuỗi quoted hoặc định dạng trường đặc biệt.

### 5.2. Ngoại lệ `Set-Cookie`

Response có thể chứa hai field lines:

```http
Set-Cookie: theme=dark; Path=/
Set-Cookie: session=abc123; HttpOnly; Secure
```

`Set-Cookie` không phải một field danh sách thông thường để gộp hai dòng bằng dấu phẩy. Giá trị cookie còn có thể chứa ngày như `Expires=Wed, 21 Oct 2015 07:28:00 GMT`, trong đó dấu phẩy **là thành phần giá trị ngày**, không phải dấu tách hai cookie.

`Cookie` do client gửi và `Set-Cookie` do server gửi có vai trò khác nhau. Khi lưu và xử lý chúng, phải theo chuẩn cookie, không dùng chung một hàm gộp header cho mọi tên field.

### 5.3. Field đơn trị và các field liên quan ranh giới message

Trong request HTTP/1.1, `Host` phải đáp ứng quy tắc chặt chẽ; nhiều field `Host` làm request không hợp lệ. `Content-Length` có thể khiến các proxy/server hiểu khác nhau về **độ dài body** nếu lặp không nhất quán hoặc có cú pháp sai. RFC 9112 quy định cách xử lý từng trường hợp lặp độ dài; khi **tạo** message, cách đúng là xuất một `Content-Length` hợp lệ, không dựa vào việc các trung gian sẽ tự sửa.

**Nguyên tắc:** Chỉ gộp những field mà định nghĩa cho phép kết hợp theo cú pháp danh sách, giữ thứ tự giá trị, và tôn trọng ngoại lệ. Không biến các field an toàn/đơn trị thành danh sách chỉ để thuận tiện cho mã nguồn.

## 6. Các field quan trọng trong request và response

| Field | Thường xuất hiện | Ý nghĩa cần nhớ |
| --- | --- | --- |
| `Host` | Request HTTP/1.1 | Host/authority đích, không phải toàn bộ URL |
| `Accept` | Request | Loại media client có thể nhận trong response |
| `Accept-Language` | Request | Ưu tiên ngôn ngữ của biểu diễn |
| `Accept-Encoding` | Request | Content coding client hỗ trợ, chẳng hạn `gzip` |
| `Content-Type` | Request hoặc response | Media type của representation data liên quan |
| `Content-Encoding` | Request hoặc response | Content coding đã áp dụng trên representation data |
| `Content-Length` | Request hoặc response, tùy điều kiện | Độ dài theo **byte** khi được phép/áp dụng đúng |
| `Authorization` | Request | Credentials theo scheme xác thực tương ứng |
| `WWW-Authenticate` | Response | Challenge xác thực, thường trong `401` |
| `Cache-Control` | Cả hai | Cache directives tùy chiều và bối cảnh |
| `ETag` | Response | Entity tag dùng kiểm tra representation |
| `If-None-Match` | Request | Điều kiện theo entity tag, thường dùng cache validation |
| `Vary` | Response | Tên field request làm thay đổi việc chọn representation |
| `Location` | Response | URI reference tùy status: redirect hoặc tài nguyên mới |
| `Range` | Request | Yêu cầu một phần dữ liệu nếu tài nguyên hỗ trợ |

### 6.1. `Accept` khác `Content-Type`

```http
POST /v1/items HTTP/1.1
Host: api.example.test
Accept: application/json
Content-Type: application/json
Content-Length: 20

{"sku":"A1","qty":2}
```

`Accept` nói client **mong nhận response JSON**; `Content-Type` nói request **đang gửi JSON**. Đây là hai hướng thông tin khác nhau. Trong ví dụ, request body chứa 20 byte ASCII.

Response:

```http
HTTP/1.1 201 Created
Location: /v1/items/42
Content-Type: application/json
Content-Length: 19

{"id":42,"ok":true}
```

Ở đây `201` là **status**, `Location` là **response field**, `Content-Type` mô tả content được trả, JSON có 19 byte ASCII. Nếu server không hỗ trợ media type gửi lên, nó có thể trả `415 Unsupported Media Type`; nếu không thể cung cấp một representation chấp nhận được theo lựa chọn của server, có thể trả `406 Not Acceptable`.

### 6.2. Field trong cache validation

```http
GET /catalog HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v3"

```

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v3"
Cache-Control: max-age=120

```

Hai khối lần lượt là request và response. `If-None-Match` nêu điều kiện; `304` cho biết có thể tái sử dụng representation đã lưu phù hợp theo quy tắc cache; `ETag` và `Cache-Control` cung cấp metadata. **`304` không mang response content**, vì thế không thể chờ JSON body sau dòng trống.

`Cache-Control: no-cache` trong response không đồng nghĩa `no-store`: `no-cache` cho phép lưu nhưng yêu cầu xác thực lại trước khi dùng theo quy tắc cache; `no-store` hướng tới việc không lưu theo phạm vi chỉ dẫn.

### 6.3. Field trong redirect

```http
HTTP/1.1 302 Found
Location: /login
Content-Length: 0

```

`302` thuộc **status line**, không phải field. `Location` cung cấp đích để client có thể gửi **request tiếp theo**; bản thân nó không phải request target của response. `Content-Length: 0` mô tả body dài 0 byte trong ví dụ này. Việc giữ hay thay method ở request sau tùy status redirect (ví dụ `303` so với `307`/`308`) và chính sách client.

## 7. Header fields, trailer fields và HTTP/2–HTTP/3

Trong HTTP/1.1, header fields nằm trước dòng trống mở đầu body. Với `Transfer-Encoding: chunked`, trailer fields (nếu có) nằm sau chunk kích thước 0, trước dòng trống cuối:

```text
HTTP/1.1 200 OK\r\n
Content-Type: text/plain\r\n
Transfer-Encoding: chunked\r\n
Trailer: X-Checksum\r\n
\r\n
4\r\n
Wiki\r\n
0\r\n
X-Checksum: demo\r\n
\r\n
```

`X-Checksum` chỉ là field minh họa, không phải cơ chế checksum được HTTP chuẩn hóa. Trailer không nên mang những thông tin phải biết trước khi xử lý/định tuyến/xác thực thông điệp, vì không phải mọi thành phần trung gian đều giữ hoặc đưa trailer cho ứng dụng.

Trong HTTP/2 và HTTP/3, các field đi trong **header block**, không tạo thành những dòng `Name: value\r\n` trên mạng. HTTP/2 dùng HPACK; HTTP/3 dùng QPACK. Tên field thông thường phải được mã hóa chữ thường. Ví dụ **biểu diễn logic**, không phải byte on-wire:

```text
Request HTTP/2 hoặc HTTP/3:
:method: GET
:scheme: https
:authority: api.example.test
:path: /catalog
accept: application/json

Response:
:status: 200
content-type: application/json
```

`:method`, `:path`, `:status` là **pseudo-header** dùng cho thông tin điều khiển HTTP/2/3. Chúng không phải tên field HTTP/1.1 hợp lệ. Các phiên bản này cũng cấm các trường chỉ có ý nghĩa theo chặng kết nối HTTP/1.1 như `Connection`, `Keep-Alive` và `Transfer-Encoding`; trường `TE` có ngoại lệ hẹp với giá trị `trailers`.

## 8. Những lỗi đọc field cần tránh

| Lỗi | Ví dụ | Cách xử lý |
| --- | --- | --- |
| So sánh tên phân biệt hoa/thường | Không nhận `content-type` vì chỉ tìm `Content-Type` | Chuẩn hóa **tên** theo so khớp không phân biệt hoa/thường |
| Tự thay đổi case của giá trị | Đổi `"Catalog-V3"` thành `"catalog-v3"` | Giữ giá trị, áp dụng phép so sánh riêng của field |
| Dấu cách trước dấu hai chấm | `Host : api.example.test` | Không tạo field line sai cú pháp |
| Gộp mọi field bằng dấu phẩy | Gộp hai dòng `Set-Cookie` | Chỉ gộp nếu ngữ pháp field cho phép |
| Cắt value theo mọi dấu phẩy | `Expires=Wed, 21 Oct ...` | Phân tích theo ngữ pháp chuyên biệt |
| Giá trị sai định dạng | `Content-Length: many` | Kiểm tra cú pháp value, không chỉ tên |
| Field framing mâu thuẫn | `Transfer-Encoding` và `Content-Length` cùng tồn tại | Tuân thủ RFC 9112, xử lý an toàn message không hợp lệ |
| Chèn dòng từ input người dùng | Giá trị chứa `\r\n` không kiểm soát | Dùng API HTTP chuẩn, tránh ghép raw header |
| Log credentials | In `Authorization`, `Cookie` | Che giá trị nhạy cảm khi log/chia sẻ |
| Header quá lớn | Field value cực dài | Giới hạn kích thước, số trường và bộ nhớ phù hợp |

**Không chèn CRLF thô trong field value.** HTTP/1.1 xác định kết thúc field line bằng CRLF. Kiểu xuống dòng tiếp tục một field bằng tab/khoảng trắng đầu dòng (*obs-fold*) đã lỗi thời và bên gửi không được tạo theo cách thông thường. Bên nhận phải xử lý theo quy tắc chuẩn của RFC 9112 thay vì tự đoán các dòng có bị nối hay không.

Điều này liên quan trực tiếp đến **CRLF injection** và **HTTP request smuggling**: nếu proxy và server phân định field/message khác nhau, các byte tưởng là giá trị field ở một bên có thể bị hiểu là trường mới hoặc request mới ở bên còn lại.

`Content-Length` là ví dụ về field có tác động tới **ranh giới thông điệp HTTP/1.1**. Khi phù hợp, parser đọc đúng số byte được khai báo, không đọc đến dòng trống tiếp theo. Ngược lại, response cho `HEAD` hoặc status `304` **không mang content**, dù có thể có metadata độ dài theo quy tắc. Luôn đọc field trong ngữ cảnh method, status, phiên bản HTTP và các field liên quan.

## 9. Quy trình kiểm tra nhanh khi đọc log HTTP

1. **Đọc start-line:** xác định method/đích của request hoặc status của response.
2. **Đọc field lines:** tới dòng trống; xác định tên token hợp lệ, dấu `:` và OWS quanh value.
3. **So sánh tên field không phân biệt hoa/thường**, nhưng không sửa giá trị theo quy tắc đó.
4. **Parse giá trị theo từng định nghĩa:** media type, entity tag, cache directive, HTTP-date, URI, credentials hoặc độ dài byte.
5. **Xem field lặp và field liên quan:** đặc biệt `Host`, `Content-Length`, `Transfer-Encoding` và `Set-Cookie`.
6. **Liên hệ với request–response:** `Accept` khác `Content-Type`; `If-None-Match` liên quan `ETag`/`304`; `Location` có ngữ nghĩa theo status.
7. **Sau dòng trống mới xác định body:** xử lý framing, content coding và media type; không suy ra body hợp lệ chỉ từ header.
8. **Phân biệt phiên bản và công cụ:** DevTools có thể hiển thị HTTP/2/3 dạng text để người đọc dễ hiểu, nhưng đó không phải dòng HTTP/1.1 trên wire.

Thực hành với `curl`:

```bash
curl --http1.1 -v -i -H "Accept: application/json" https://example.org/
```

`--http1.1` yêu cầu dùng HTTP/1.1, `-H` thêm request field, `-v` hiển thị trao đổi và `-i` hiển thị response header cùng kết quả. Với HTTPS, thông tin hiện ra đã được công cụ giải mã/diễn giải từ TLS. Trước khi chia sẻ trace, phải lược bỏ token/cookie và dữ liệu nhạy cảm.

## 10. Tự kiểm tra hiểu bài

**Câu 1.** Trong `Content-Type: application/json`, đâu là tên và đâu là giá trị?

**Đáp án:** `Content-Type` là **field name**; `application/json` là **field value**. Dấu hai chấm là dấu phân cách trong HTTP/1.1.

**Câu 2.** `content-type` và `Content-Type` có phải hai field khác nhau?

**Đáp án:** Không. Tên HTTP field **không phân biệt chữ hoa/thường**. Quy tắc này không áp dụng mặc định cho mọi field value.

**Câu 3.** `Content Type: application/json` có đúng tên field không?

**Đáp án:** Không. Field name không được chứa dấu cách. Tên field chuẩn là `Content-Type`.

**Câu 4.** Có thể gộp hai dòng `Set-Cookie` bằng dấu phẩy không?

**Đáp án:** Không được gộp bừa. `Set-Cookie` có quy tắc đặc biệt; phải xử lý theo cú pháp cookie thay vì áp dụng phép gộp danh sách chung.

**Câu 5.** Request có `Accept: application/json` thì request body chắc chắn là JSON?

**Đáp án:** Không. `Accept` nêu **response mong muốn**; `Content-Type` của request mới mô tả kiểu request content tương ứng (nếu có).

**Câu 6.** Có thể chuyển ETag `"Catalog-V3"` thành `"catalog-v3"` khi gửi `If-None-Match` không?

**Đáp án:** Không. Phần opaque của entity tag phải được giữ nguyên theo quy tắc so sánh; tự đổi case làm thay đổi giá trị.

**Câu 7.** Response `304 Not Modified` có `ETag` và `Cache-Control` nhưng không có JSON body. Có thiếu dữ liệu không?

**Đáp án:** Không. `304` **không có response content**. Cache sử dụng metadata và representation đã lưu phù hợp theo quy tắc cache.

**Câu 8.** `:method` có phải custom field hợp lệ trong HTTP/1.1 không?

**Đáp án:** Không. Đó là **pseudo-header** của HTTP/2/3. Dấu hai chấm không nằm trong cú pháp token của field name HTTP/1.1.

## Ghi nhớ

HTTP field gồm **tên** và **giá trị**. **Tên field** phải có cú pháp token hợp lệ và được so sánh **không phân biệt hoa/thường**; **giá trị field** phải được diễn giải theo **định nghĩa riêng** của tên đó. Trong HTTP/1.1, dấu `:` phân cách tên/giá trị, `CRLF` kết thúc field line, và dòng trống kết thúc header section. Khi đọc cần chú ý OWS, danh sách, trường lặp, ngoại lệ `Set-Cookie` và field ảnh hưởng framing như `Content-Length`. Nắm đúng các quy tắc này giúp đọc cache, redirect, content negotiation và lỗi truyền tải theo đúng ngữ nghĩa.

### Tài liệu chuẩn

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP fields, field names/values, cách kết hợp field, header/trailer và các field cụ thể.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): field-line, CRLF, OWS, cú pháp whitespace và message framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): header block, pseudo-header và quy tắc tên field chữ thường.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): biểu diễn HTTP fields trong HTTP/3 trên QUIC.
