# Content-Type, Content-Length và thông tin mô tả biểu diễn

Khi client nhận `HTTP/1.1 200 OK`, mã trạng thái cho biết **request đã thành công theo ngữ nghĩa HTTP**, nhưng chưa nói nội dung trả về là JSON, HTML hay ảnh, cũng chưa cho biết client phải đọc bao nhiêu byte. Các **response headers** giúp trả lời hai câu hỏi khác nhau:

- **`Content-Type`** mô tả *loại dữ liệu* của biểu diễn (representation) mà server gửi.
- **`Content-Length`** mô tả *số byte của content HTTP* trong những trường hợp trường này được phép và có ý nghĩa.

Bên cạnh đó, `Content-Encoding`, `Content-Language`, `Content-Location` và các trường liên quan giúp client hiểu **biểu diễn nào** được chọn, dữ liệu đã được mã hóa ra sao, ứng với ngôn ngữ nào và có thể được lưu/cache hoặc xác thực thế nào.

Đây là kiến thức thuộc chương **Phản hồi HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`: từ URL, method và status code của hành trình request–response, ta đi sâu vào phần header và body, rồi áp dụng khi thương lượng nội dung, cache, redirect, tải theo từng phần và chẩn đoán lỗi truyền tải.

## 1. Content, representation và metadata có gì khác nhau?

Giả sử tài nguyên `/v1/products/42` là thông tin một sản phẩm. Cùng tài nguyên có thể có biểu diễn JSON hoặc HTML; cũng có thể có biến thể JSON nén gzip và không nén.

| Khái niệm | Cách hiểu | Ví dụ |
|---|---|---|
| **Resource** | Tài nguyên đích được xác định bởi URI | `/v1/products/42` |
| **Selected representation** | Biểu diễn mà server chọn cho request trong ngữ cảnh hiện tại | JSON tiếng Việt, HTML tiếng Anh, JSON gzip... |
| **Representation metadata** | Thông tin mô tả biểu diễn đã chọn | `Content-Type`, `Content-Encoding`, `Content-Language`, `Content-Location` |
| **Response content/body** | Các byte nội dung được truyền trong response, nếu có | `{"id":42}` hoặc byte của ảnh |
| **Message framing** | Cách biết các byte thuộc thông điệp nào và khi nào content kết thúc | `Content-Length`, chunked ở HTTP/1.1; stream/frame ở HTTP/2 và HTTP/3 |

Một request `GET` thường lấy **representation**. Nhưng HTTP còn có các response không mang content, như response cho `HEAD`, `204 No Content` và `304 Not Modified`. Các trường mô tả biểu diễn vẫn có thể mang thông tin hữu ích ngay cả khi **body không được truyền**.

> Phân biệt quan trọng: `Content-Type` mô tả **biểu diễn**; `Content-Length` liên quan **độ dài content của thông điệp**. Chúng bổ sung cho nhau và không thay thế nhau.

## 2. Đọc ví dụ HTTP/1.1 hoàn chỉnh

Client yêu cầu JSON:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Server trả một biểu diễn JSON ngắn:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11
ETag: "product-42-v1"
Cache-Control: private, max-age=60

{"ok":true}
```

Trong ví dụ, chuỗi ASCII `{"ok":true}` có đúng **11 byte**. Phân tích:

1. `200 OK` là **status line** của HTTP/1.1: request thành công; không mô tả schema của JSON.
2. `Content-Type: application/json` cho biết server gửi một biểu diễn kiểu JSON.
3. `Content-Length: 11` là độ dài tính bằng **byte**, không phải số phần tử JSON, số ký tự hay tổng kích thước cả response.
4. `ETag` và `Cache-Control` giúp client/cache nhận biết và tái sử dụng phiên bản biểu diễn theo quy tắc cache.
5. Dòng trống sau headers phân tách phần header và body trong HTTP/1.1; body bắt đầu bằng ký tự `{`.

`Accept: application/json` là **request header**: điều client muốn nhận. `Content-Type: application/json` là **response header**: điều server thực sự gửi. Không nên cho rằng chỉ cần có `Accept` thì mọi response, kể cả lỗi từ proxy, chắc chắn là JSON.

Các ví dụ trong bài dùng tên miền `example.test` làm địa chỉ giả định; chúng minh họa cấu trúc và không mặc định có dịch vụ mạng đang chạy.

## 3. Content-Type: biết nội dung thuộc loại gì

### 3.1. Media type và tham số

Giá trị `Content-Type` thường có dạng:

```text
Content-Type: type/subtype[; parameter=value ...]
```

Trong đó `type/subtype` xác định **media type**, các tham số bổ sung thông tin theo định nghĩa của media type đó. Những ví dụ phổ biến:

| Content-Type | Nội dung thường gặp | Cách client xử lý |
|---|---|---|
| `application/json` | JSON API | Giải mã và parse JSON; kiểm tra schema |
| `application/problem+json` | Problem Details dạng JSON | Parse JSON lỗi theo contract; đọc mã HTTP trước |
| `text/plain; charset=utf-8` | Văn bản thuần | Giải mã byte thành text bằng UTF-8 |
| `text/html; charset=utf-8` | Tài liệu HTML | Trình duyệt/render hoặc parser HTML phù hợp |
| `image/png` | Ảnh PNG | Dùng bộ giải mã ảnh; không parse JSON |
| `application/pdf` | Tài liệu PDF | Hiển thị/tải bằng phần mềm đọc PDF |
| `application/octet-stream` | Byte nhị phân không được định nghĩa chuyên biệt hơn | Lưu/stream byte theo contract |
| `multipart/byteranges; boundary=...` | Nhiều đoạn của một representation | Parse theo boundary và headers của từng phần |

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 2

é
```

Ký tự `é` chiếm **2 byte UTF-8**, dù người đọc nhìn thấy một ký tự. Đó là lý do `Content-Length` không phải số ký tự. Trong ví dụ này, để hiểu body, client vừa cần **media type** `text/plain` vừa cần **charset** `utf-8`.

### 3.2. Charset không phải Content-Encoding

Phân biệt:

- `charset=utf-8` là **tham số của media type** cho biết cách diễn giải byte thành ký tự khi media type dùng charset tương ứng.
- `Content-Encoding: gzip` là **content coding** áp dụng lên byte của biểu diễn để truyền/lưu hiệu quả; thường phải giải nén trước khi parse dữ liệu ứng dụng.
- `Content-Language: vi` mô tả **ngôn ngữ tự nhiên** của đối tượng biểu diễn, không phải mã hóa ký tự và không quyết định UTF-8.

Không phải media type nào cũng định nghĩa tham số `charset`. Ví dụ `application/json` được xử lý theo quy tắc riêng của JSON; không nên phụ thuộc vào sự xuất hiện của `charset` ở mọi phản hồi JSON.

### 3.3. Không có hoặc sai Content-Type

Server có thể không gửi `Content-Type`. Điều đó **không cho phép client mặc định mọi byte là JSON**. Một số user agent có cơ chế suy đoán định dạng (sniffing), nhưng suy đoán có thể nguy hiểm, đặc biệt với nội dung tải lên, HTML và dữ liệu không đáng tin.

Đối với API, nên quy định media type trong contract. Nếu client mong JSON mà nhận `text/html` từ một gateway lỗi hoặc nhận JSON sai schema dù HTTP là `200`, ứng dụng cần xử lý **lỗi định dạng/contract**, không gán bừa kết quả nghiệp vụ thành công.

Trong môi trường web, header `X-Content-Type-Options: nosniff` có thể hạn chế một số hành vi đoán kiểu nội dung của trình duyệt. Đó là một kiểm soát bảo mật riêng; nó không thay thế việc server khai báo `Content-Type` chính xác.

## 4. Content-Length: độ dài của content tính bằng byte

### 4.1. Content-Length đo cái gì?

`Content-Length` là trường mang một **số nguyên không âm ở hệ thập phân**. Khi có content và trường hợp sử dụng hợp lệ, nó mô tả **độ dài tính bằng octet (byte)** của phần content HTTP trong thông điệp.

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 11

Hello world
```

`Hello world` có 11 byte ASCII, nên header phù hợp. Số `11` **không** bao gồm:

- Dòng trạng thái `HTTP/1.1 200 OK`.
- Tên và giá trị response headers.
- Dòng trống phân cách header/content.
- Byte đóng khung truyền tải như thông tin kích thước chunk trong HTTP/1.1 chunked.

Chú ý: trong HTTP/1.1, độ dài content và cách **xác định ranh giới thông điệp** liên quan nhau, nhưng không đồng nhất với tổng số byte thực tế đi trên TCP/TLS. TLS và các tầng kết nối có overhead riêng.

### 4.2. Khi nén, độ dài nào được tính?

Giả sử biểu diễn JSON được nén gzip:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
Transfer-Encoding: chunked

[Các chunk chứa byte gzip, không phải chuỗi JSON hiển thị trực tiếp]
```

Đoạn trong dấu ngoặc vuông là **chú thích minh họa**, không phải nội dung truyền nguyên văn. Khi có `Content-Encoding: gzip`, content được truyền là **byte đã nén**. Nếu server thay cách truyền bằng `Content-Length` hợp lệ, độ dài đó sẽ tính trên **số byte của biểu diễn sau content coding gzip**, không phải số ký tự JSON sau giải nén.

Thứ tự diễn giải về mặt logic:

```mermaid
flowchart LR
    A["Byte nhận từ HTTP framing"] --> B["Khôi phục content hoàn chỉnh"]
    B --> C{"Content-Encoding?"}
    C -- "gzip, br, ..." --> D["Giải mã content coding"]
    C -- "Không / identity" --> E["Byte của media type"]
    D --> E
    E --> F["Diễn giải Content-Type: JSON, text, ảnh..."]
```

Nhiều HTTP library hoặc trình duyệt đã tự xử lý một số bước. Khi so sánh `Content-Length` với `response.body().length`, phải biết thư viện đang cung cấp **byte trước hay sau giải nén**. Byte sau giải nén có thể dài hơn nhiều so với giá trị Content-Length trên wire.

### 4.3. Không phải response nào cũng có Content-Length

Thiếu `Content-Length` không tự động là lỗi. Một số trường hợp thường gặp:

- Server stream dữ liệu và chưa biết trước độ dài.
- HTTP/1.1 dùng `Transfer-Encoding: chunked` để xác định ranh giới content.
- HTTP/2 hoặc HTTP/3 dùng framing/stream để đánh dấu kết thúc nội dung; `Content-Length` có thể có, nhưng **không phải điều kiện bắt buộc** để biết stream kết thúc.
- Response theo status/method không mang content, hoặc server quyết định không gửi trường độ dài.

Không nên dựa vào câu “không thấy Content-Length thì body rỗng” hoặc “không thấy Content-Length thì kết nối phải đóng ngay”. Hãy để thư viện HTTP xác định ranh giới theo đúng phiên bản giao thức.

### 4.4. Trường hợp Content-Length không hợp lệ

Header `Content-Length: abc`, giá trị âm, số byte không khớp hoặc nhiều giá trị mâu thuẫn là bất thường của giao thức và có thể dẫn tới lỗi parser, response không hoàn chỉnh hoặc rủi ro phân định ranh giới giữa các message.

Đặc biệt ở HTTP/1.1, sender **không được phát đồng thời `Transfer-Encoding` và `Content-Length`** trong cùng thông điệp. Nếu nhận cả hai, đó là tình huống cần xử lý theo quy tắc an toàn của HTTP, không tự cộng hai độ dài hoặc xem hai trường là hai cách xác nhận tương đương. Việc diễn giải khác nhau giữa proxy và server có thể dẫn đến lỗi *message framing* hoặc request smuggling.

## 5. Content-Length trong HEAD, 204, 304 và các status đặc biệt

Phải xét **method** và **status** trước khi dùng `Content-Length` để suy ra có body.

| Request/response | Có response content? | Content-Length |
|---|---|---|
| `GET` với `200 OK`, có representation | Thường **có** | Có thể gửi đúng số byte content |
| `HEAD` với `200 OK` | **Không** | Có thể gửi nếu bằng độ dài content của `GET` tương ứng |
| `204 No Content` | **Không** | **Không được gửi**, kể cả `Content-Length: 0` |
| `304 Not Modified` | **Không** | Chỉ được gửi nếu giá trị bằng độ dài content của `200` tương ứng |
| Mọi `1xx` informational | **Không** | **Không được gửi** |
| `2xx` cho `CONNECT` thiết lập tunnel | Không có content HTTP thông thường | **Không được gửi** |

### 5.1. HEAD có thể công bố độ dài GET mà không gửi body

```http
HEAD /hello HTTP/1.1
Host: api.example.test

HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 11
ETag: "hello-v1"

```

Không có `Hello world` sau dòng trống. `Content-Length: 11` mô tả số byte **GET tương ứng** sẽ trả, không phải yêu cầu client tiếp tục đọc 11 byte sau HEAD. Nếu đọc nhầm, parser HTTP/1.1 có thể nuốt byte đầu response tiếp theo trên kết nối được tái sử dụng.

### 5.2. 204 không có content và cấm Content-Length

```http
HTTP/1.1 204 No Content
ETag: "profile-v4"
Cache-Control: no-store

```

Phản hồi kết thúc ở phần header. `204` có nghĩa request thành công và không có content để parse. Dòng `Content-Length: 0` **không được thêm** vào response 204 dù giá trị bằng không.

### 5.3. 304 chỉ xác nhận cache, không gửi lại representation

```http
HTTP/1.1 304 Not Modified
ETag: "hello-v1"
Cache-Control: max-age=120
Content-Length: 11

```

Trường `Content-Length: 11` trong ví dụ chỉ hợp lệ **nếu** response `200 OK` tương ứng sẽ có content dài đúng 11 byte. `304` không mang body; client/cache dùng lại bản representation phù hợp đã lưu trước đó. Nếu không có bản cache để dùng lại, chỉ đọc `304` không đủ tái dựng nội dung.

Các response không có body **không tương đương** với `200` có content dài 0 byte, cũng không tương đương một kết nối bị ngắt giữa lúc truyền content.

## 6. Các trường mô tả biểu diễn khác

`Content-Type` là một representation metadata field quan trọng, nhưng không phải duy nhất.

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| `Content-Encoding` | Content coding được áp dụng lên representation | `gzip`, `br` |
| `Content-Language` | Ngôn ngữ tự nhiên của đối tượng mà representation hướng tới | `vi`, `en` |
| `Content-Location` | URI xác định vị trí của representation được truyền trong ngữ cảnh response | `/v1/reports/42?lang=vi` |
| `Content-Type` | Media type của representation | `application/json`, `text/html; charset=utf-8` |

### 6.1. Content-Encoding khác Transfer-Encoding

`Content-Encoding: gzip` mô tả việc **mã hóa content của representation**. Client phải giải content coding, nếu cần, để đọc byte theo `Content-Type`.

`Transfer-Encoding: chunked` (ở HTTP/1.1) mô tả **cách đóng khung và truyền nội dung của thông điệp**. Tầng HTTP gỡ chunk framing để lấy content; nó không cho biết media type của dữ liệu. `Transfer-Encoding: chunked` không phải cơ chế framing hợp lệ tương ứng trong HTTP/2 và HTTP/3.

Ví dụ hai response đều mang JSON tương đương về mặt ứng dụng:

```text
Trường hợp A:
Content-Type: application/json
Content-Length: 11
Content: {"ok":true}

Trường hợp B:
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked
Content: các byte gzip được chuyển qua chunk framing
```

Trong B, sau khi bỏ chunk framing và giải gzip, JSON có thể trùng A. Nhưng kích thước dữ liệu trên đường truyền và giá trị Content-Length nếu được gửi theo phương thức framing khác sẽ không nhất thiết giống A.

### 6.2. Content-Language không phải charset

`Content-Language: vi` mô tả ngôn ngữ tự nhiên của đối tượng tài liệu, trong khi `charset=utf-8` mô tả cách diễn giải byte thành ký tự. Một tài liệu tiếng Việt có thể mã hóa UTF-8; một tài liệu tiếng Anh cũng có thể mã hóa UTF-8. Không tự dùng Content-Language để chọn bộ giải mã ký tự.

Một representation có thể hướng tới nhiều ngôn ngữ hoặc không có Content-Language. Việc thiếu trường này **không** chứng minh tài liệu là tiếng Anh.

### 6.3. Content-Location khác Location

Hai tên dễ nhầm:

- `Location` thường dùng với response chuyển hướng `3xx` hoặc `201 Created` để chỉ URI đích/URI tài nguyên mới.
- `Content-Location` mô tả URI tham chiếu đến **representation trong response**. Nó không tự yêu cầu client điều hướng sang URI đó và không thay thế mã `3xx`.

Ví dụ `GET /v1/report` trả representation phiên bản tiếng Việt có thể cung cấp `Content-Location: /v1/report?lang=vi` mà vẫn là `200 OK`, không phải redirect.

### 6.4. Validator và cache metadata

Những trường sau không phải tất cả đều thuộc tập representation metadata, nhưng thường phải **đọc cùng** các trường mô tả biểu diễn:

| Trường | Vai trò khi xử lý representation |
|---|---|
| `ETag` | Validator nhận diện phiên bản của representation đã chọn; dùng với `If-None-Match` hoặc `If-Match` theo quy tắc tương ứng |
| `Last-Modified` | Metadata thời điểm sửa đổi, có thể dùng với `If-Modified-Since` |
| `Cache-Control` | Điều khiển khả năng lưu/dùng lại/xác thực cache |
| `Vary` | Cho cache biết những request headers ảnh hưởng đến việc chọn representation |
| `Content-Range` | Với `206 Partial Content`, mô tả phạm vi được trả của representation đầy đủ |
| `Content-Disposition` | Hướng dẫn cách trình bày/tải content, có thể gợi ý filename |

Đừng coi tất cả là “định dạng body”: `ETag` không thay thế `Content-Type`; `Cache-Control` không xác định bộ giải mã JSON; `Content-Disposition` không xác định media type.

## 7. Thương lượng nội dung và Vary

Cùng một URL có thể trả các biến thể khác nhau theo headers của request:

```http
GET /guide HTTP/1.1
Host: docs.example.test
Accept: text/html
Accept-Language: vi
Accept-Encoding: gzip, br

```

Server có thể chọn HTML tiếng Việt được nén:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept, Accept-Language, Accept-Encoding
ETag: "guide-vi-gzip-v3"
Transfer-Encoding: chunked

[Các chunk mang nội dung HTML đã nén gzip]
```

Trong ví dụ:

1. `Accept`, `Accept-Language`, `Accept-Encoding` thuộc **request**: các ưu tiên/khả năng client khai báo.
2. `Content-Type`, `Content-Language` và `Content-Encoding` thuộc **response**: mô tả biểu diễn server đã chọn.
3. `Vary` thông báo cho cache về các request header liên quan đến việc chọn representation. Một response cho `Accept-Language: en` không được dùng bừa thay cho bản tiếng Việt khi variant selection không phù hợp.
4. `ETag` gắn với representation được chọn; với biến thể nén và không nén cần tuân thủ quy tắc validator/representation tương ứng.

Nếu server không có representation nào phù hợp yêu cầu thương lượng, nó **có thể** trả `406 Not Acceptable`. Ngược lại, `415 Unsupported Media Type` nói về **định dạng content của request client gửi**, không phải biểu diễn response mà client muốn nhận.

**Không đọc Content-Type một cách tách rời:** bản HTML gzip vẫn có `Content-Type: text/html`; client cần hiểu `Content-Encoding` trước khi parse HTML. Nếu nhận `Content-Type: application/problem+json` trên một phản hồi lỗi, hãy đọc status và body lỗi theo contract thay vì cố parse theo schema thành công.

## 8. Tải từng phần: Content-Length khác kích thước toàn bộ resource

Khi client dùng header `Range` để yêu cầu một phần dữ liệu, server có thể trả `206 Partial Content`:

```http
GET /files/archive.bin HTTP/1.1
Host: files.example.test
Range: bytes=0-3

HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 0-3/100
Content-Length: 4

DATA
```

Giải thích:

- `Content-Range: bytes 0-3/100`: trả các byte tại vị trí 0 đến 3 của representation đầy đủ dài 100 byte.
- `Content-Length: 4`: response **hiện tại** có đúng 4 byte content.
- `Content-Type: application/octet-stream`: media type của phần nội dung được gửi.
- Đã nhận `206` không có nghĩa file 100 byte đã tải xong.

Nếu server trả **nhiều range** trong một response, `Content-Type` tổng thể thường là `multipart/byteranges`; từng phần có headers riêng. Khi đó `Content-Length` của toàn bộ response (nếu có) bao gồm cấu trúc multipart và các phần dữ liệu, không đơn giản là tổng các khoảng byte mong đợi.

## 9. Phiên bản HTTP và ranh giới thông điệp

Cùng ngữ nghĩa Content-Type và Content-Length nhưng **cách truyền** khác nhau theo phiên bản:

| Khía cạnh | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Mã trạng thái | Dòng `HTTP/1.1 200 OK` | Pseudo-header `:status` | Pseudo-header `:status` |
| Headers | Các dòng văn bản, kết thúc bằng dòng trống | HEADERS frames | HEADERS frames trên QUIC |
| Content | Byte sau header, xác định bằng quy tắc message framing | DATA frames trên stream | DATA frames trên stream |
| Có bắt buộc Content-Length? | Không, tùy framing/status/method | Không | Không |
| Có dùng `Transfer-Encoding: chunked`? | Có, trong các tình huống phù hợp | Không | Không |

Trong HTTP/2/HTTP/3, nếu `Content-Length` xuất hiện ở tình huống có content, giá trị phải nhất quán với lượng content theo quy tắc giao thức; việc kết thúc stream không dựa riêng vào con số này. Thư viện HTTP là nơi phù hợp để decode framing và cung cấp status, headers, body cho chương trình.

**Đã nhận status `200` và `Content-Type: application/json` chưa chắc đã nhận đủ JSON.** Nếu kết nối bị ngắt trước khi đủ byte theo framing, hoặc stream lỗi, client phải ghi nhận lỗi truyền tải. Ngược lại, `204`/`304` và response của `HEAD` **cố ý không có body**, nên không được coi là tải thiếu.

## 10. Thực hành quan sát với curl

Các URL sau là ví dụ cú pháp để thay bằng endpoint thử nghiệm phù hợp:

```bash
# In response headers cùng body; xem Content-Type/Content-Length.
curl --http1.1 -i https://api.example.test/v1/products/42

# Gửi HEAD: metadata có thể mô tả GET, nhưng không có body.
curl --http1.1 -I https://api.example.test/hello

# Cho phép truyền content nén rồi giải mã tự động với curl.
curl --http1.1 --compressed -i https://docs.example.test/guide

# Yêu cầu biến thể JSON tiếng Việt, xem Vary và Content-Language.
curl --http1.1 -i \
  -H 'Accept: application/json' \
  -H 'Accept-Language: vi' \
  https://api.example.test/v1/guide

# Yêu cầu bốn byte đầu của một file.
curl --http1.1 -i \
  -H 'Range: bytes=0-3' \
  https://files.example.test/files/archive.bin

# Ghi lại trao đổi request/response để xem framing.
curl --http1.1 -v https://api.example.test/v1/products/42
```

Quan sát:

- `-i` in response headers cùng dữ liệu trả về; `-I` **gửi HEAD**. Chúng không tương đương.
- `--compressed` yêu cầu một content coding mà curl hỗ trợ và thường **giải nén trước khi đưa body cho người dùng**. Vì vậy số byte nhận trong ứng dụng có thể khác `Content-Length` mang giá trị cho content đã nén trên wire.
- `-v` có thể hiển thị các dấu vết ở tầng HTTP và headers của những trao đổi trung gian; không công khai log chứa token/cookie.
- `Range` không bắt buộc server phải đáp `206` trong mọi tình huống; hãy **đọc status thực tế**.

## 11. Java 11+: đọc media type, độ dài và content coding

Ví dụ sau dùng `java.net.http.HttpClient` để đọc **response status + headers + byte nội dung**. Để giữ ví dụ tự chứa, mã chỉ kiểm tra JSON và hiển thị text, chưa parse JSON theo schema nghiệp vụ.

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.zip.GZIPInputStream;

public class InspectRepresentation {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/v1/products/42"))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<byte[]> response =
                client.send(request, HttpResponse.BodyHandlers.ofByteArray());

        int status = response.statusCode();
        String rawType = response.headers()
                .firstValue("Content-Type").orElse("");
        String mediaType = rawType.split(";", 2)[0]
                .trim().toLowerCase(Locale.ROOT);
        String coding = response.headers()
                .firstValue("Content-Encoding").orElse("identity");
        String length = response.headers()
                .firstValue("Content-Length").orElse("(không có)");

        System.out.println("Status: " + status);
        System.out.println("Content-Type: " + rawType);
        System.out.println("Content-Encoding: " + coding);
        System.out.println("Content-Length header: " + length);

        if (status == 204 || status == 304) {
            System.out.println("Không có response content.");
            return;
        }
        if (status < 200 || status >= 300) {
            System.out.println("Xử lý response HTTP theo status và API contract.");
            return;
        }

        byte[] body = response.body();
        if ("gzip".equalsIgnoreCase(coding)) {
            try (GZIPInputStream gzip =
                    new GZIPInputStream(new ByteArrayInputStream(body))) {
                body = gzip.readAllBytes();
            }
        } else if (!"identity".equalsIgnoreCase(coding)) {
            throw new IOException("Content coding chưa hỗ trợ: " + coding);
        }

        if (!"application/json".equals(mediaType)
                && !mediaType.endsWith("+json")) {
            throw new IllegalStateException("Response không có media type JSON");
        }
        String jsonText = new String(body, StandardCharsets.UTF_8);
        System.out.println("Byte sau giải content coding: " + body.length);
        System.out.println("JSON text: " + jsonText);
        // Tiếp theo: parse JSON và kiểm tra schema bằng thư viện JSON phù hợp.
    }
}
```

Ví dụ giả định ứng dụng nhận các byte content chưa giải gzip qua body handler; nếu HTTP client hoặc một tầng khác **đã tự giải mã** thì không giải gzip lần thứ hai. Trong hệ thống thật cần nắm rõ hành vi thư viện, giới hạn kích thước body/độ phình sau giải nén, đặt timeout, xử lý ngoại lệ và tránh in dữ liệu nhạy cảm. `BodyHandlers.ofByteArray()` gom toàn bộ body vào RAM, chỉ phù hợp với tài nguyên nhỏ; với file lớn hãy dùng streaming.

Điều quan trọng là **không dùng `Content-Length` để cấp phát vô hạn bộ nhớ hoặc chứng minh payload hợp lệ**. Content-Length có thể vắng mặt, có thể mô tả content đã nén, và client còn cần xác thực số byte/trạng thái hoàn tất theo HTTP library.

## 12. Các lỗi thường gặp khi đọc metadata

| Hiểu nhầm | Điều gì sai? | Cách xử lý |
|---|---|---|
| “Có `Accept: application/json` thì response chắc chắn là JSON.” | Server/proxy có thể trả `406`, lỗi HTML hoặc media type khác | Đọc `Content-Type` thực tế và status |
| “`Content-Length` là số ký tự.” | UTF-8 và dữ liệu nhị phân có nhiều byte cho một ký tự/đơn vị | Xem nó là số **byte** |
| “Content-Length là kích thước sau giải nén.” | Content coding làm thay đổi độ dài byte được truyền | Phân biệt byte content mã hóa và dữ liệu đã giải mã |
| “Không có Content-Length là không có body.” | Có streaming/chunked và framing HTTP/2/3 | Để parser HTTP đọc theo protocol |
| “`HEAD 200` có `Content-Length: 11` thì đợi 11 byte.” | HEAD không mang body | Xử lý theo method |
| “`204` có thể thêm `Content-Length: 0`.” | Bị cấm theo ngữ nghĩa `204` | Bỏ trường này |
| “`304` có `Content-Length` thì phải đọc body.” | `304` không có body; trường này có thể mô tả `200` tương ứng | Dùng representation đã cache |
| “`Content-Language: vi` nghĩa là UTF-8.” | Ngôn ngữ khác charset | Đọc charset/quy tắc media type |
| “`Content-Location` bắt client redirect.” | Đây là metadata của representation | Chỉ xử lý redirect bằng status/hướng dẫn thích hợp |
| “Tải 4 byte với `206` là có đủ file.” | `Content-Length` là độ dài content response hiện tại | Đọc `Content-Range` |
| “Nhận `200` nghĩa là body đã hoàn chỉnh.” | Kết nối có thể ngắt khi đang truyền | Kiểm tra hoàn tất stream/framing, lỗi I/O |

## 13. Bài tập phân tích phản hồi

Hãy xác định media type, độ dài content và cách client nên xử lý ở các tình huống sau.

**A — HEAD có Content-Length:**

```http
HTTP/1.1 200 OK
Content-Type: image/png
Content-Length: 8192

```

Biết request tương ứng là `HEAD /avatar.png`. Client đã nhận bao nhiêu byte body?

**B — JSON nén:**

```text
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 100
```

Server truyền 100 byte của content đã nén. Sau khi giải nén, JSON có thể dài 350 byte không?

**C — Thương lượng nội dung:**

```http
GET /manual HTTP/1.1
Host: docs.example.test
Accept-Language: vi

HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language
Connection: close

<html><body>Hướng dẫn</body></html>
```

Client biết được điều gì về language, charset và cache variant?

**D — Xác nhận cache:**

```http
HTTP/1.1 304 Not Modified
ETag: "hello-v1"
Content-Length: 11

```

Client có phải đọc thêm 11 byte sau header không? Điều kiện nào để giá trị 11 hợp lệ?

**E — Tải theo range:**

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 0-3/100
Content-Length: 4

DATA
```

File có bao nhiêu byte và response hiện tại có bao nhiêu byte content?

**Đáp án và giải thích:**

1. **A:** Không có byte body nào; `HEAD` chỉ trả metadata. Số `8192` có thể mô tả độ dài content của `GET` tương ứng.
2. **B:** Có. `Content-Length: 100` tính byte của content **sau gzip content coding** trong response; số byte JSON sau giải nén có thể khác, ví dụ 350.
3. **C:** Media type là HTML, charset là UTF-8, nội dung hướng tới tiếng Việt. `Vary: Accept-Language` yêu cầu cache chú ý ngôn ngữ client yêu cầu khi chọn biến thể phù hợp.
4. **D:** Không; `304` không có body. Giá trị 11 chỉ được phép nếu bằng độ dài content của `200` tương ứng.
5. **E:** Representation đầy đủ dài 100 byte, nhưng phần được trả trong response này dài 4 byte. Client chưa tải toàn bộ file.

## 14. Quy trình đọc metadata một cách nhất quán

Khi debug một response, lần lượt:

1. **Xác định request method, URL và mã HTTP.** `HEAD`, `204` và `304` có quy tắc body riêng.
2. **Xem `Content-Type`.** Chọn parser/decoder phù hợp, xác thực contract, không mặc định tất cả là JSON.
3. **Xem `Content-Encoding` và charset khi có ý nghĩa.** Phân biệt byte nén với byte sau giải nén và văn bản UTF-8.
4. **Đọc `Content-Length` đúng ngữ cảnh.** Giá trị là byte; có thể không xuất hiện, hoặc có ý nghĩa đặc biệt với HEAD/304.
5. **Xác định ranh giới và tính toàn vẹn content.** Dựa vào thư viện HTTP và framing của HTTP/1.1, HTTP/2 hoặc HTTP/3; báo lỗi nếu stream bị cắt bất thường.
6. **Đọc metadata bổ trợ.** `Content-Language`, `Content-Location`, `ETag`, `Vary`, `Cache-Control`, `Content-Range` khi tình huống đòi hỏi.
7. **Diễn giải dữ liệu và kết quả nghiệp vụ.** Chỉ parse sau khi có content hoàn chỉnh, loại/định dạng phù hợp và schema được kiểm tra.

**Nguyên tắc cốt lõi:** `Content-Type` nói **content là dạng gì**, `Content-Length` nói **có bao nhiêu byte content trong trường hợp hợp lệ**, còn các trường metadata khác nói **biểu diễn đã được chọn và xử lý như thế nào**. Luôn kết hợp chúng với request method, status, content coding, cache và phiên bản HTTP để đọc đúng thông điệp client–server.
