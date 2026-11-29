# Trường cuối thông điệp (trailer) và vị trí sử dụng trong HTTP

Thông thường, khi đọc HTTP request–response, ta thấy các trường như `Host`, `Content-Type` hoặc `ETag` nằm **trước nội dung** trong phần header. Tuy nhiên, HTTP còn hỗ trợ **trường cuối thông điệp** (*trailer fields*): các HTTP fields được chuyển **sau phần nội dung** của thông điệp, trong một vùng gọi là *trailer section*.

Trailer hữu ích khi **giá trị của một trường chỉ có thể biết sau khi gửi hoặc xử lý hết content**, chẳng hạn số liệu thời gian xử lý một tác vụ streaming. Trailer **không** phải là một request/response mới, không phải dữ liệu JSON nằm trong body và cũng không phải “header cuối cùng” trước dòng trống thông thường.

Trong bài này, ta sẽ xác định trailer nằm chính xác ở đâu trong HTTP/1.1, vì sao nó gắn với *chunked framing*, cách biểu diễn trailer bằng HTTP/2/HTTP/3, cách client thể hiện khả năng nhận trailer và những thông tin **không được phụ thuộc vào trailer**. Kiến thức này giúp chẩn đoán lỗi khi đọc request, response, cache, redirect, content negotiation và dữ liệu bị ngắt giữa chừng.

## 1. Trailer nằm ở đâu? So sánh header, content và trailer

Một HTTP message ở mức ngữ nghĩa có thể chứa:

1. **Control data:** request mang method và tài nguyên đích; response mang status code.
2. **Header section:** những HTTP fields sẵn có từ đầu thông điệp.
3. **Content:** các byte dữ liệu của thông điệp, nếu có.
4. **Trailer section:** những HTTP fields được gửi ở cuối, sau content, nếu có và được phép.

```mermaid
flowchart TD
    A["Bắt đầu HTTP message"] --> B["Control data: method/target hoặc status"]
    B --> C["Header section: thông tin biết trước"]
    C --> D["Content: dữ liệu được truyền"]
    D --> E["Trailer section: thông tin bổ sung biết muộn"]
    E --> F["Kết thúc message"]
```

| Thành phần | Xuất hiện khi nào? | Ví dụ | Vai trò |
| --- | --- | --- | --- |
| **Request/status line** (HTTP/1.1) | Đầu message | `GET /report HTTP/1.1`, `HTTP/1.1 200 OK` | Thông tin điều khiển, không phải trailer |
| **Header field** | Trước content | `Content-Type: text/plain` | Metadata hoặc chỉ dẫn cần có từ đầu |
| **Content** | Sau header, nếu có | `HelloWorld` | Byte dữ liệu của thông điệp |
| **Trailer field** | Sau content, nếu có | `Server-Timing: db;dur=12.5` | Thông tin bổ sung được cung cấp cuối message |

Điểm cần nhớ: **header field và trailer field đều có tên/giá trị theo ngữ nghĩa HTTP field**, nhưng **khác vị trí và thời điểm có thể sử dụng**. Bên nhận không được giả định mọi thông tin ở trailer đã có sẵn khi bắt đầu xử lý content.

## 2. HTTP/1.1: trailer xuất hiện trong thông điệp mã hóa chunked

Để biết chính xác chỗ đặt trailer ở HTTP/1.1, ta phải hiểu `Transfer-Encoding: chunked`. Chunked là cách đóng khung **message body trên đường truyền** thành từng đoạn có kích thước riêng. Sau đoạn cuối cùng, có thể gửi trailer section.

### 2.1. Ví dụ response có trailer

Client yêu cầu:

```http
GET /report HTTP/1.1
Host: api.example.test
Accept: text/plain
TE: trailers
Connection: TE

```

Server trả response:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked
Trailer: Server-Timing

5
Hello
5
World
0
Server-Timing: db;dur=12.5

```

Trong hai code block trên, các dòng trống và xuống dòng được trình bày cho dễ đọc. Trên luồng byte HTTP/1.1 thật, dấu kết thúc các dòng cú pháp là **CRLF**.

**Phân tích theo thứ tự nhận:**

1. `HTTP/1.1 200 OK` là **status line** của response.
2. `Content-Type: text/plain` là **header field** mô tả media type.
3. `Transfer-Encoding: chunked` cho biết cách đóng khung message body HTTP/1.1.
4. `Trailer: Server-Timing` là **header field thông báo tên trường dự kiến xuất hiện ở trailer**. Nó **không chứa giá trị** `db;dur=12.5`.
5. Dòng trống kết thúc **header section**.
6. Chunk kích thước `5` mang năm byte `Hello`; chunk kế tiếp mang năm byte `World`.
7. Chunk kích thước `0` đánh dấu **kết thúc chuỗi chunk dữ liệu**, sau đó bắt đầu **trailer section**.
8. `Server-Timing: db;dur=12.5` xuất hiện trong trailer section.
9. Dòng trống cuối cùng kết thúc trailer section và thông điệp.

Sau khi bỏ lớp chunked framing, **content ứng dụng chỉ là `HelloWorld`, dài 10 byte ASCII**. Các dòng `5`, `0` và trailer field **không phải ký tự thuộc content**.

### 2.2. Cách nhìn chính xác ở cấp byte

Biểu diễn phần response body được mã hóa chunked bằng ký hiệu escape:

```text
5\r\n
Hello\r\n
5\r\n
World\r\n
0\r\n
Server-Timing: db;dur=12.5\r\n
\r\n
```

Trong ví dụ này, mỗi `\r\n` biểu diễn **hai byte CR (0D) và LF (0A)**, không phải bốn ký tự in ra màn hình.

| Dãy byte hoặc dòng | Thuộc phần nào? | Có phải content ứng dụng? |
| --- | --- | --- |
| `5\r\n` | Dòng khai báo kích thước chunk | Không |
| `Hello` | Dữ liệu chunk 1 | **Có**, 5 byte |
| `\r\n` sau `Hello` | Phân cách của chunked framing | Không |
| `5\r\n` và `World\r\n` | Chunk 2 và framing của nó | Chỉ `World`, 5 byte |
| `0\r\n` | Last-chunk | Không |
| `Server-Timing: db;dur=12.5\r\n` | Trailer field line | Không |
| `\r\n` cuối | Kết thúc trailer section | Không |

Ngữ pháp rút gọn theo RFC 9112:

```abnf
chunked-body    = *chunk last-chunk trailer-section CRLF
chunk           = chunk-size [ chunk-ext ] CRLF chunk-data CRLF
last-chunk      = 1*("0") [ chunk-ext ] CRLF
trailer-section = *( field-line CRLF )
```

Các quy tắc này giúp trả lời câu hỏi “trailer nằm ở đâu?” một cách chính xác: **sau last-chunk `0` và trước dòng CRLF kết thúc trailer section**. Trailer có thể rỗng; một response chunked thông thường không bắt buộc phải chứa trailer.

### 2.3. Trailer không phải một phần của JSON, ảnh hay tệp được tải

Giả sử message body có JSON `{"ok":true}`. Nếu truyền bằng chunked thì chuỗi JSON có **11 byte ASCII**. Các trailer field xuất hiện sau last-chunk **không được nối vào chuỗi JSON** trước khi parse:

```text
HTTP/1.1 200 OK\r\n
Content-Type: application/json\r\n
Transfer-Encoding: chunked\r\n
Trailer: Server-Timing\r\n
\r\n
B\r\n
{"ok":true}\r\n
0\r\n
Server-Timing: app;dur=9\r\n
\r\n
```

`B` ở đây là số `11` trong hệ thập lục phân, chỉ đúng độ dài của JSON. JSON parser nhận **chỉ** `{"ok":true}`; các byte `B`, `0` và `Server-Timing` thuộc framing/trailer. Nếu parser nối trailer vào JSON, nó sẽ tự tạo ra dữ liệu không hợp lệ.

## 3. Ba tên rất dễ nhầm: `Trailer`, trailer field và `TE`

Trong ví dụ HTTP/1.1, ta thấy cả `Trailer: Server-Timing`, `Server-Timing: db;dur=12.5` và `TE: trailers`. Chúng có **vai trò khác nhau**.

| Thành phần | Ở đâu? | Ai thường gửi? | Công dụng |
| --- | --- | --- | --- |
| **`Trailer` header field** | **Header section** trước body | Bên gửi message có trailer | Báo **tên** những trường dự kiến xuất hiện sau content |
| **Trailer field thật** | **Trailer section** sau content | Bên gửi message có trailer | Mang **giá trị** thông tin cuối cùng, ví dụ `Server-Timing: db;dur=12.5` |
| **`TE: trailers`** | **Request header** | Client | Báo khả năng/sự sẵn sàng xử lý trailer trong response; không bắt server phải gửi |
| **`Connection: TE`** (HTTP/1.1) | Request header | Client gửi `TE` | Đánh dấu `TE` là field chỉ có hiệu lực trên chặng kết nối hiện tại |
| **`Transfer-Encoding: chunked`** | Header của message HTTP/1.1 | Bên gửi | Định nghĩa cách truyền từng chunk và vị trí của trailer section |

### 3.1. `Trailer: Name` là lời báo trước, không phải trailer

```http
Trailer: Server-Timing
```

Dòng này thuộc **header section**. Nó chỉ cho biết *tên trường được dự kiến gửi ở cuối*; nó không thay thế cho dòng `Server-Timing: ...` sẽ xuất hiện ở cuối. Danh sách tên trong `Trailer` không phải bằng chứng chắc chắn rằng bên nhận thực sự sẽ thấy trailer đó trong mọi trường hợp: message có thể bị cắt giữa chừng, hoặc trung gian có thể loại bỏ trailer.

Bên gửi **nên** báo trước các tên trailer dự kiến bằng `Trailer` khi phù hợp, nhưng ứng dụng không được coi đây là cách đặt một điều kiện bắt buộc phải có trailer để request thành công.

### 3.2. `TE: trailers` là tín hiệu về khả năng tiếp nhận

Trong request HTTP/1.1:

```http
GET /report HTTP/1.1
Host: api.example.test
TE: trailers
Connection: TE

```

Client đang cho biết nó có khả năng nhận trailer trong response. `TE` là field **hop-by-hop** ở HTTP/1.1, nên request cũng có `Connection: TE`. Một proxy có thể phải xử lý lại thông tin này trên **từng chặng**; không thể mặc định khả năng nhận trailer ở client đầu tiên đồng nghĩa mọi server/proxy trên đường đi đều cung cấp hoặc giữ nguyên trailer.

**Không nhầm `TE` với `Transfer-Encoding`:**

- `TE` mô tả khả năng/chấp nhận transfer coding và/hoặc trailer trong response ở HTTP/1.1.
- `Transfer-Encoding` mô tả transfer coding **đang áp dụng cho message cụ thể**.
- Giá trị `trailers` trong `TE` **không phải** một transfer coding và không có nghĩa message đang gửi chunked.

Trong HTTP/2 và HTTP/3, `TE: trailers` có **ngoại lệ được phép**, nhưng **không gửi `Connection: TE`**, vì field `Connection` và các field chỉ dành cho kết nối HTTP/1.1 bị cấm trong HTTP/2/3.

## 4. Khi nào nên đặt thông tin ở trailer?

Trailer phù hợp nhất khi **không thể biết giá trị cho tới gần cuối hoặc sau khi xử lý toàn bộ content**, và giá trị ấy chỉ mang tính **bổ sung**, không thiết yếu để hiểu và xử lý message an toàn.

| Tình huống | Vì sao gửi muộn? | Ví dụ trường | Điều phải lưu ý |
| --- | --- | --- | --- |
| **Đo thời gian xử lý streaming** | Tổng thời gian hoặc thời gian một công đoạn chỉ biết sau khi hoàn tất | `Server-Timing` | Client cần được hỗ trợ nhận trailer để sử dụng |
| **Thông số tổng kết upload/download** | Số lượng bản ghi hay dữ liệu đã xử lý chỉ biết khi kết thúc | Một field ứng dụng tự định nghĩa | Không biến số tổng kết thành điều kiện bắt buộc của HTTP framing |
| **Thông tin kiểm tra toàn vẹn được tính khi stream kết thúc** | Dữ liệu cần tính toán từ toàn bộ content | Một digest field được định nghĩa cho mục đích này, khi dùng đúng chuẩn | Không thay thế TLS hay xác thực/ủy quyền; cần kiểm tra theo đặc tả field |
| **Thông tin phụ trợ cuối quy trình** | Chưa sẵn có lúc gửi header | Metadata bổ sung được định nghĩa rõ | Có thể bị loại bỏ, bỏ qua hoặc không xuất hiện ở API của client |

Ví dụ server biết thời gian xử lý cơ sở dữ liệu sau khi đã stream dữ liệu:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked
Trailer: Server-Timing

4
done
0
Server-Timing: db;dur=12.5

```

Content ứng dụng là `done` (4 byte ASCII); `Server-Timing: db;dur=12.5` chỉ bổ sung số liệu hiệu năng. Kết quả chính của request không được **phụ thuộc duy nhất** vào việc client có thấy trailer này hay không.

### 4.1. Trailer có thể xuất hiện ở request

Không chỉ response, một HTTP/1.1 **request dùng chunked** cũng có thể mang trailer:

```http
POST /ingest HTTP/1.1
Host: api.example.test
Content-Type: text/plain
Transfer-Encoding: chunked
Trailer: X-Upload-Stats

4
data
0
X-Upload-Stats: records=1

```

`X-Upload-Stats` là **tên ví dụ do ứng dụng tự đặt**, không phải HTTP field chuẩn. Content request là bốn byte `data`; trailer chỉ cho biết thông tin phụ sau khi gửi hết content. Server/proxy có thể không hỗ trợ trailer tùy môi trường, vì vậy các dữ liệu quan trọng để xác thực hoặc quyết định có nhận request hay không **không nên nằm ở đây**.

## 5. Điều gì không nên hoặc không được gửi trong trailer?

Trailer đến **quá muộn** để ảnh hưởng tới những bước đã phải hoàn thành khi bắt đầu xử lý message, ví dụ định tuyến, kiểm tra quyền truy cập hay quyết định cách parse byte content. RFC 9110 đặt giới hạn về các field có thể đặt trong trailer section; bên nhận còn có thể loại bỏ những field không được phép.

| Nhóm thông tin | Vì sao không nên dựa vào trailer? | Ví dụ |
| --- | --- | --- |
| **Framing** | Parser phải biết ranh giới message trước khi có thể xác định trailer | `Content-Length`, `Transfer-Encoding` |
| **Định tuyến/authority** | Server/proxy đã chọn đích xử lý từ đầu request | `Host`, thông tin định tuyến |
| **Xác thực/ủy quyền** | Quyền nhận/xử lý dữ liệu phải được quyết định trước khi nhận hết content | `Authorization` và dữ liệu xác thực quan trọng |
| **Response control** | Client cần biết status và hướng xử lý từ đầu | Status code, thông tin điều khiển redirect |
| **Diễn giải content** | Bên nhận cần biết cách giải mã và phân tích dữ liệu | `Content-Type`, `Content-Encoding` |
| **Metadata cốt lõi cho cache** | Cache hoặc proxy có thể không giữ trailer | Validator, chỉ dẫn cache cần để quyết định lưu/tái sử dụng |

Những ví dụ sau **không phải mẫu hợp lệ để sử dụng**:

```text
SAI: gửi Transfer-Encoding: chunked ở cuối rồi mới mong client biết framing.
SAI: đặt Content-Length: 500 trong trailer để xác định body đã đọc dài bao nhiêu.
SAI: chỉ gửi Authorization trong trailer sau khi server đã nhận toàn bộ upload.
SAI: chỉ đặt Content-Type trong trailer rồi yêu cầu client chọn parser từ đầu.
```

Trong một HTTP/1.1 message, **không gửi đồng thời `Transfer-Encoding` và `Content-Length`** để mô tả độ dài body. Các trung gian hiểu khác nhau về hai tín hiệu framing có thể gây sai ranh giới message, thậm chí dẫn đến HTTP request smuggling.

### 5.1. Không phụ thuộc vào trailer để quyết định thành công/thất bại

Response status như `200 OK` hay `500 Internal Server Error` nằm trong **control data ở đầu response**, không thể được sửa sau khi đã gửi. Nếu server đang stream `200 OK` rồi tác vụ phát sinh lỗi, nó không thể biến status line đã gửi thành `500` bằng cách viết một trailer mới.

Ứng dụng có thể thiết kế một **trailer phụ trợ** mô tả kết quả xử lý streaming, nhưng phải định nghĩa rõ giao ước riêng và **không giả định mọi client/proxy sẽ nhận được**. Nếu sự thành công của tác vụ phụ thuộc vào việc xác nhận bắt buộc, nên dùng một cơ chế giao thức/ứng dụng được thiết kế rõ cho việc đó.

## 6. Vì sao trailer có thể biến mất giữa các hop?

Một đường đi thực tế có thể là:

```mermaid
flowchart LR
    C["Client"] --> P["Proxy / CDN / Gateway"]
    P --> S["Origin server"]
    S -->|"content + trailer"| P
    P -->|"content; trailer có thể bị bỏ"| C
```

Trailer là thành phần tùy chọn và phụ thuộc khả năng xử lý của các bên:

1. Một **trung gian** có thể nhận trailer nhưng không chuyển tiếp chúng, hoặc thay đổi framing khi chuyển phiên bản HTTP.
2. Một thư viện HTTP có thể tự đọc body nhưng **không cung cấp API** để ứng dụng truy cập trailer fields.
3. Một message có thể bị **ngắt truyền** trước last-chunk hoặc trước trailer section; khi đó không thể khẳng định trailer đã đến đủ.
4. Một HTTP cache có thể quyết định **không dùng trailer metadata**, vì không được phép phụ thuộc vào thông tin chưa chắc được giữ qua các hop.

Vì vậy, khi thiết kế giao tiếp client–server, hãy xem trailer là **metadata bổ sung và có khả năng không sẵn có**. Đối với thông tin cần để xác định URL đích, chọn parser, xác thực, cache hoặc redirect, dùng vị trí và cơ chế chuẩn được định nghĩa **trước** content.

## 7. HTTP/2 và HTTP/3 đặt trailer ở đâu?

Trailer vẫn là khái niệm của **HTTP semantics**, nhưng cú pháp truyền qua mạng không giống HTTP/1.1:

| Khía cạnh | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Header đầu | Start-line và các field line kết thúc CRLF | Header block trong **HEADERS frame** | Header block trong **HEADERS frame** |
| Content | Message body, có thể dùng chunked | **DATA frames** trên HTTP/2 stream | **DATA frames** trên QUIC request stream |
| Trailer section | Sau last-chunk khi dùng chunked | **Trailing HEADERS** ở cuối stream | **Trailing HEADERS** ở cuối request stream |
| Kết thúc message | Theo framing và dòng trống cuối trailer | Kết thúc stream, thường cùng `END_STREAM` | Kết thúc request stream (QUIC FIN) |
| `Transfer-Encoding: chunked` | Có thể dùng theo HTTP/1.1 | **Không được dùng** | **Không được dùng** |
| Pseudo-header như `:status` | Không có cú pháp pseudo-header | Chỉ dùng ở vị trí được định nghĩa trong header block ban đầu, **không trong trailer** | Tương tự |

Ví dụ logic của response HTTP/2 (chỉ nhằm hiểu vị trí, **không phải dump byte thực**):

```text
HEADERS
  :status: 200
  content-type: text/plain
DATA
  Hello
DATA
  World
HEADERS (trailing, END_STREAM)
  server-timing: db;dur=12.5
```

Nội dung ứng dụng vẫn là `HelloWorld`, **10 byte**; trailer `server-timing` xuất hiện trong **header block cuối**. Trong HTTP/3, cũng có một header block cuối mang trailer, nhưng stream thuộc QUIC và kết thúc bằng FIN.

**Lưu ý:** HTTP/2/3 yêu cầu tên field được mã hóa chữ thường. Các pseudo-header như `:method`, `:path` hoặc `:status` **không hợp lệ trong trailer section**. Một trailing HEADERS block không tạo ra một response HTTP mới.

### 7.1. Vì sao không dùng `Transfer-Encoding: chunked` trong HTTP/2/3?

HTTP/2 và HTTP/3 có **framing riêng** và biết khi nào stream kết thúc, nên không cần các dòng chunk-size và last-chunk `0\r\n` của HTTP/1.1. Trailer được chuyển trong **trailing HEADERS** thay vì theo sau chunk 0. Điều này làm thay đổi **biểu diễn trên đường truyền**, nhưng không thay đổi mục đích ngữ nghĩa của trailer fields.

Khi proxy chuyển HTTP/1.1 sang HTTP/2 hoặc ngược lại, nó có thể chuyển **trailer section sang trailing HEADERS** nếu hỗ trợ và được phép; không có bảo đảm mọi trường đều được giữ nguyên qua mọi proxy.

## 8. Phân biệt trailer với cache, redirect và content negotiation

### 8.1. Cache: `304` không có content để mang trailer kiểu streaming

```http
GET /catalog HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v4"

```

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v4"
Cache-Control: max-age=120

```

Response `304` **không có content**. `ETag` và `Cache-Control` ở đây là **header fields phục vụ cache**, không phải trailer sau content. Client/cache có thể sử dụng representation đã lưu phù hợp theo quy tắc cache. Không gắn cơ chế “phải đợi trailer” vào response vốn không chuyển content.

### 8.2. Redirect: `Location` phải có ý nghĩa trước khi đi tiếp

```http
HTTP/1.1 302 Found
Location: /login
Content-Length: 0

```

Client sử dụng status `302` và field `Location` ở **header section** để cân nhắc một request tiếp theo. Không đặt `Location` thiết yếu cho chuyển hướng vào trailer rồi yêu cầu client chỉ xác định redirect sau khi đọc xong body.

### 8.3. Content negotiation: `Accept` và `Content-Type` không thuộc trailer

```http
GET /report HTTP/1.1
Host: api.example.test
Accept: application/json

```

`Accept` là request field thể hiện media type client mong nhận; `Content-Type` ở response mô tả media type của representation được chọn. Client cần các thông tin này **trước khi parse content**, nên việc chỉ công bố chúng ở trailer sẽ sai vị trí sử dụng. Trailer như `Server-Timing` có thể bổ sung thông tin **sau** khi ứng dụng nhận dữ liệu, nhưng không thay thế các field điều khiển việc giải mã.

## 9. Quy trình đọc và chẩn đoán một HTTP message có trailer

Nếu dùng log, công cụ bắt gói sau giải mã TLS hoặc thư viện HTTP, hãy kiểm tra theo thứ tự:

1. **Xác định phiên bản:** HTTP/1.1 có các dòng CRLF và chunked; HTTP/2/3 dùng frame/stream.
2. **Đọc start-line hoặc pseudo-header:** request có method và đích; response có status. Trailer không thay đổi các giá trị này.
3. **Đọc header section:** nếu là HTTP/1.1, xem `Transfer-Encoding: chunked`, field `Trailer` dự kiến tên gì và request có `TE: trailers` hay không.
4. **Đọc body đúng framing:** với chunked, lần lượt đọc chunk-size, chunk-data và last-chunk; **không** chấm dứt ở dòng trống trong content.
5. **Đọc trailer section:** sau last-chunk; với HTTP/2/3, xem trailing HEADERS ở cuối stream. Có thể có 0 hoặc nhiều field.
6. **Phân biệt content và metadata:** không nối field trailer vào JSON/text/binary data; áp dụng định nghĩa của từng field.
7. **Xác minh message hoàn chỉnh:** thiếu last-chunk, thiếu dòng trống kết thúc hoặc stream bị reset có thể là lỗi truyền tải.
8. **Xem trung gian và thư viện:** một trailer có xuất hiện trên wire nhưng không xuất hiện trong object API có thể do proxy hoặc client library bỏ qua.

| Triệu chứng | Cần kiểm tra | Không nên kết luận vội |
| --- | --- | --- |
| `Trailer: Server-Timing` có ở header nhưng không tìm thấy số đo | Đã đến last-chunk chưa? Server có gửi trailer thực tế không? | “Header `Trailer` đã chứa giá trị” |
| JSON parser báo dữ liệu thừa `0` hoặc `Server-Timing` | Có đang nối raw chunk framing/trailer vào JSON không? | “Server gửi JSON sai” khi lỗi nằm ở parser chunked |
| Download treo sau content cuối cùng | Last-chunk/trailer CRLF có bị thiếu hoặc bị cắt không? | “Body đã hoàn tất vì nhìn đủ chữ” |
| Qua proxy thì trailer mất | Khả năng hỗ trợ trailers và chuyển phiên bản trên từng hop | “Server chắc chắn chưa từng gửi trailer” |
| HTTP/2 không có `Transfer-Encoding: chunked` | Trailing HEADERS và DATA/stream termination | “HTTP/2 không hỗ trợ trailer” |
| Client thấy `302` mà chưa redirect | Status, `Location` ở header, chính sách client | “Cần tìm redirect trong trailer” |

### 9.1. Thực hành với curl và server kiểm thử

Để quan sát sự khác nhau giữa header và trailer, cần một **server kiểm thử thật sự trả chunked/trailing HEADERS**; không thể bắt một server bất kỳ tạo trailer chỉ bằng cách gửi một header.

```bash
# Yêu cầu HTTP/1.1 và thông báo khả năng nhận trailer
curl --http1.1 -v -i \
  -H "TE: trailers" \
  -H "Connection: TE" \
  http://localhost:8080/report
```

Địa chỉ `localhost:8080` chỉ chạy nếu có server thử nghiệm phù hợp. Khi đọc output, kiểm tra **status**, `Transfer-Encoding`, `Trailer`, phần content và các trailer nếu công cụ hiển thị. Một số client có thể tiêu thụ trailer trong giao thức nhưng **không hiển thị hoặc không cung cấp** chúng qua API thông thường.

Không đăng công khai log có `Authorization`, cookie hoặc token. Với HTTPS, công cụ cần xử lý TLS trước khi hiển thị thông tin HTTP; dữ liệu HTTP thô không xuất hiện dưới dạng text rõ ràng trên đường truyền mã hóa.

## 10. Tự kiểm tra kiến thức

**Câu 1.** Trong response chunked, `Trailer: Server-Timing` có phải một trailer field không?

**Đáp án:** Không. Nó là **header field** thông báo *tên trường dự kiến* xuất hiện ở trailer. Trailer thật là dòng `Server-Timing: ...` nằm **sau last-chunk**.

**Câu 2.** Sau last-chunk `0\r\n` của HTTP/1.1, có thể xuất hiện gì trước dòng trống kết thúc?

**Đáp án:** Có thể có **trailer section** gồm 0 hoặc nhiều field lines, rồi một dòng trống `CRLF` cuối.

**Câu 3.** Trong ví dụ hai chunk `Hello` và `World` cùng trailer `Server-Timing`, content ứng dụng dài bao nhiêu?

**Đáp án:** **10 byte ASCII** `HelloWorld`. Kích thước chunk, CRLF framing và trailer không phải content.

**Câu 4.** Client gửi `TE: trailers` có bắt server phải trả trailer không?

**Đáp án:** Không. Client thông báo khả năng nhận; server có thể không sử dụng trailer. HTTP/1.1 còn cần `Connection: TE` để xác định tính hop-by-hop của field `TE`.

**Câu 5.** Có thể đặt `Content-Length` trong trailer để quyết định độ dài message body không?

**Đáp án:** Không. Framing cần được xác định trước khi có thể tìm thấy trailer; `Content-Length` không được sử dụng theo cách đó.

**Câu 6.** HTTP/2 không có chunk `0\r\n`, vậy HTTP/2 không có trailer?

**Đáp án:** Sai. HTTP/2 chuyển trailer trong **trailing HEADERS** ở cuối stream, không qua chunked framing của HTTP/1.1.

**Câu 7.** Vì sao trailer không phù hợp để đặt `Authorization` hoặc media type cốt lõi?

**Đáp án:** Các thông tin đó phải được biết **trước khi** xử lý, định tuyến, xác thực hoặc parse content. Trailer đến sau content và còn có thể bị bỏ qua giữa các hop.

**Câu 8.** Response `304 Not Modified` không mang content nhưng có `ETag`; đây có phải trailer không?

**Đáp án:** Không. `ETag` trong ví dụ là **header field** phục vụ cache validation; `304` không có response content để stream.

**Câu 9.** Khi HTTP/1.1 server trả chunked content xong nhưng kết nối bị cắt trước last-chunk và trailer section, có được coi message hoàn chỉnh không?

**Đáp án:** Không. Thiếu last-chunk làm message chunked **không hoàn chỉnh**. Client phải phát hiện lỗi framing/truyền tải, không được xem trailer thiếu là dấu hiệu bình thường rằng body đã kết thúc.

## Ghi nhớ

- **Trailer field là HTTP field xuất hiện sau content**, trong một trailer section; nó khác header field nằm trước content.
- Với **HTTP/1.1**, trailer xuất hiện **sau last-chunk `0` và trước dòng CRLF cuối** của một message dùng `Transfer-Encoding: chunked`. Nó không thuộc content đã giải chunk.
- `Trailer` ở header chỉ **báo tên** trường dự kiến; `TE: trailers` ở request chỉ **báo khả năng nhận** và không bắt buộc server gửi trailer.
- Với **HTTP/2 và HTTP/3**, trailer được biểu diễn bằng **trailing HEADERS**, không dùng chunked; pseudo-header không nằm trong trailer.
- **Không phụ thuộc vào trailer cho framing, định tuyến, xác thực, lựa chọn parser, redirect hoặc thông tin cốt lõi của cache**. Trailer có thể bị bỏ qua hoặc mất khi qua proxy.
- Khi debug, phải xem **method/status, header, content, framing và trailer là các phần khác nhau** để hiểu đúng ngữ nghĩa của giao tiếp client–server.

### Tài liệu chuẩn

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP fields, trailer section, `Trailer`/`TE` và giới hạn đối với trailer fields.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): §7.1 về chunked transfer coding, last-chunk, trailer section và CRLF framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): HEADERS/DATA frames, trailing header block và kết thúc stream.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): trailing HEADERS trên QUIC request stream.
