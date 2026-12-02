# Xung đột thông tin độ dài và nguy cơ phân tích thông điệp không thống nhất

## 1. Vấn đề gốc: hai hệ thống không đồng ý request kết thúc tại byte nào

Một API thường không nhận request trực tiếp từ trình duyệt đến ứng dụng Java. Đường đi có thể gồm **client → CDN → reverse proxy → API gateway → load balancer → origin server**. Tất cả các thành phần xử lý HTTP đều phải thống nhất một điều tưởng như rất nhỏ: **byte nào là cuối cùng của message hiện tại?**

Giả sử client gửi yêu cầu đặt hàng tới `/v1/orders`. Gateway tin body có 27 byte do trường `Content-Length`, nhưng một parser ở upstream lại dùng quy tắc khác khi thấy `Transfer-Encoding`. Sau khi mỗi bên đọc xong “request”, vị trí byte còn lại trên cùng kết nối có thể khác nhau.

Đây là **phân tích thông điệp không thống nhất** (*message parsing discrepancy*) do **xung đột thông tin độ dài** (*message-length ambiguity*). Hậu quả không dừng ở việc JSON bị lỗi: nếu kết nối được dùng lại, một tầng có thể coi byte dư là request tiếp theo, trong khi tầng khác vẫn coi đó là body của request trước.

> **Điểm cốt lõi:** trên HTTP/1.1, message framing phải được xác định theo **ngữ nghĩa giao thức**, không thể tự chọn giữa hai giá trị độ dài mâu thuẫn hoặc suy từ dấu đóng `}` của JSON. Một tuyến nhiều proxy chỉ an toàn khi mọi hop xử lý những message được chấp nhận theo cách **nhất quán**.

Bài thuộc chương **Truyền nội dung** trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Phạm vi module bao gồm hành trình HTTP request–response qua URL, method, status, headers, body, phiên bản và kết nối; phân tích cache, redirect, content negotiation và lỗi truyền tải để client–server giao tiếp đúng ngữ nghĩa. Chủ đề này đặc biệt quan trọng với kỹ sư tích hợp, backend Java, vận hành gateway và người kiểm tra HTTP trace.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nêu sự khác nhau giữa **body content length**, **HTTP message framing** và **độ dài dữ liệu sau giải nén/parse**.
2. Đọc đúng `Content-Length`, `Transfer-Encoding` và các quy tắc ưu tiên HTTP/1.1.
3. Nhận diện `Content-Length` trùng lặp, không hợp lệ, mâu thuẫn với chunked hoặc không phù hợp với byte thực nhận.
4. Giải thích nguy cơ **HTTP request smuggling**, **request/response desynchronization** ở mức khái niệm mà không cần tạo payload tấn công.
5. Xác định trách nhiệm của client, proxy, API gateway và origin khi chuyển HTTP/1.1 ↔ HTTP/2/3.
6. Phân biệt body bị cắt cụt, timeout, lỗi transport và HTTP status.
7. Áp dụng quy trình phòng vệ: **từ chối ambiguity**, nhất quán parser, giới hạn tài nguyên, kiểm thử an toàn và quan sát bằng log.

## 2. Nhắc lại cấu trúc HTTP/1.1: biết headers hết chưa vẫn chưa đủ

Một HTTP/1.1 request được mô tả như sau:

```text
request-line CRLF
header-field CRLF
header-field CRLF
...
CRLF
[message body nếu có]
```

Đối với response, `request-line` được thay bằng `status-line`. Hai byte `CRLF` là `\r\n`; dòng trống `CRLF` sau field cuối kết thúc **header section**. Nhưng khi message có content, bên nhận cần biết **đọc thêm bao nhiêu byte**.

TCP **không bảo toàn ranh giới** giữa các lần `write()` của bên gửi. Một request có thể đến qua nhiều TCP segments hoặc nhiều lần `read()`; một lần đọc cũng có thể chứa byte của message tiếp theo trên kết nối được tái sử dụng.

```mermaid
flowchart TD
    C["Client tạo HTTP/1.1 request"] --> P["Front proxy: parser và forwarding"]
    P --> O["Origin server: HTTP parser"]
    O --> H["Handler /v1/orders nhận content"]
    P -. "Nếu không thống nhất điểm kết thúc" .-> X["Ranh giới các request trên connection lệch nhau"]
    O -. "Nếu không thống nhất điểm kết thúc" .-> X
```

**Ranh giới body không đến từ JSON syntax.** Body có thể là JPEG, file ZIP, multipart, JSON Lines, CSV, nội dung nén hoặc dữ liệu nhị phân. Đọc tới ký tự `}` hoặc newline là sai lớp trừ khi **định dạng ứng dụng** tự định nghĩa record boundary sau khi HTTP framing đã hoàn thành.

## 3. Ba cách xác định body length trong HTTP/1.1

| Cơ chế | Cách xác định kết thúc | Điểm mạnh | Điểm cần cảnh giác |
|---|---|---|---|
| `Content-Length: N` | Đọc đúng **N octet** | Biết chính xác độ dài; có thể tái sử dụng kết nối | Giá trị phải hợp lệ và khớp byte được gửi |
| `Transfer-Encoding: chunked` | Đọc chunk-size hex, chunk-data, last chunk `0` và trailer end | Không cần biết tổng độ dài trước; có thể stream | Cú pháp chunk, last chunk và ưu tiên TE/CL phải đúng |
| **Close-delimited response** | Đọc đến khi connection đóng | Có thể truyền response chưa biết trước độ dài | Khó phân biệt hoàn tất thành công với ngắt kết nối giữa nội dung |

Ví dụ `Content-Length` hợp lệ:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Content-Length: 27

{"sku":"P-42","quantity":2}
```

Body ở đây đúng **27 byte UTF-8**, vì tất cả ký tự của ví dụ đều ASCII. Nếu server đã xác định CL=27 theo quy tắc framing, **byte thứ 28 không thuộc body của message này**.

Ví dụ dùng chunked khi chưa biết trước tổng content:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
hello
0

```

Content mà ứng dụng nhận là `hello`, còn các dòng `5`/`0`, CRLF và trailer là **transfer framing**. Trong một HTTP/1.1 response hợp lệ như ví dụ này, việc kết nối vẫn còn mở sau last chunk **không kéo dài body**.

## 4. `Content-Length`: số byte, không phải số ký tự

`Content-Length` diễn đạt độ dài content bằng **octet (byte)**, ghi thành số thập phân không âm. Việc tự tính CL bằng `String.length()` trong Java hoặc `string.length` trong JavaScript có thể sai vì hai API đó đếm UTF-16 code units, không đếm UTF-8 bytes.

| Content chính xác, UTF-8 không nén | Số UTF-16 code units | Số byte content |
|---|---:|---:|
| `hello` | 5 | 5 |
| `á` | 1 | 2 |
| `😊` | 2 | 4 |
| `Sổ tay A5` | 9 | 11 |
| `{"sku":"P-42","quantity":2}` | 27 | 27 |

**Nếu có `Content-Encoding: gzip`:** độ dài content được khai báo phải tương thích với **bytes đã áp dụng content coding** mà HTTP truyền; không phải kích thước JSON gốc sau giải nén.

**Nếu có multipart:** tổng content bytes còn bao gồm boundary, part headers và CRLF nội bộ, không chỉ byte của file upload.

**Nếu dùng chunked trên HTTP/1.1:** chunk-size và CRLF là **framing metadata**, không được cộng vào Content-Length rồi gửi cả hai trường. Sender không được gửi `Content-Length` cùng `Transfer-Encoding` trong một message.

## 5. Khi `Content-Length` bị lặp: những trường hợp rất dễ nhầm

HTTP field `Content-Length` không phải một danh sách nhiều giá trị kích thước để receiver “chọn cái đúng nhất”. Các ví dụ dưới chỉ minh họa **field section**, không phải request có khả năng khai thác:

```text
Content-Length: 27
Content-Length: 27
```

```text
Content-Length: 27
Content-Length: 31
```

```text
Content-Length: 27, 27
```

Quy tắc cần hiểu:

1. **Giá trị mâu thuẫn**, như 27 và 31, là thông tin độ dài không hợp lệ. Receiver **không được chọn tùy tiện** dòng đầu/dòng cuối.
2. Chuẩn HTTP/1.1 có ngoại lệ hẹp: nếu các giá trị lặp thực sự **cùng một giá trị thập phân hợp lệ**, receiver có thể từ chối hoặc chuẩn hóa thành một giá trị đúng trước khi xử lý/chuyển tiếp.
3. Một triển khai có thể có **chính sách nghiêm ngặt hơn**, từ chối toàn bộ trường hợp CL lặp để giảm rủi ro phân tích khác biệt giữa các hop.
4. Không được để proxy thấy “27” còn origin thấy “31” rồi vẫn chuyển tiếp cùng một request như thể framing đã rõ.

### Số hợp lệ cũng có thể bị diễn giải sai nếu parser thiếu chặt chẽ

| Dạng field value | Vấn đề |
|---|---|
| `27` | Số thập phân hợp lệ khi đúng vị trí và không mâu thuẫn |
| `00027` | Cú pháp số thập phân có thể hợp lệ; phải xử lý nhất quán và kiểm tra giới hạn |
| `-27` | Không phải số nguyên thập phân không âm theo cú pháp CL |
| `+27` | Không phù hợp dạng `1*DIGIT` của CL |
| `27abc` | Có ký tự không phải chữ số |
| `27,31` | Danh sách nhiều giá trị khác nhau: không hợp lệ |
| Giá trị hàng nghìn chữ số | Nguy cơ tràn số/cấp phát quá lớn nếu parser không giới hạn |

**Không cho phép ngôn ngữ lập trình quyết định ngữ nghĩa HTTP thay bạn.** Ví dụ một hàm parse số có thể chấp nhận dấu cộng, khoảng trắng kỳ lạ hoặc chỉ parse tiền tố; nhưng parser HTTP phải theo grammar của field và quy tắc xử lý message framing.

## 6. `Transfer-Encoding` với `Content-Length`: xung đột quan trọng nhất

Một message HTTP/1.1 do sender tạo ra **không được chứa đồng thời** `Transfer-Encoding` và `Content-Length`. Vì sao?

- `Content-Length` nói: **đọc N content octets** khi cơ chế này áp dụng.
- `Transfer-Encoding: chunked` nói: **đọc các chunk được khai báo riêng đến last chunk**.
- Nếu cả hai xuất hiện, đây là tín hiệu message **mơ hồ và có thể nguy hiểm**, nhất là khi các hop chấp nhận/loại bỏ các field khác nhau.

Không nên xử lý theo cách “hai header đều có thì lấy header xuất hiện cuối”. Đó **không phải** một quy tắc giao thức hợp lệ.

### Quy tắc nhận theo HTTP/1.1

Khi `Transfer-Encoding` và `Content-Length` cùng tồn tại trong một message nhận được, **Transfer-Encoding có ưu tiên về framing** theo quy tắc HTTP/1.1. Tuy vậy, đây có thể là dấu hiệu của một message cố tình được tạo sai; server có thể từ chối request.

Nếu intermediary vẫn chuyển tiếp message, nó phải **loại bỏ Content-Length nhận được**, đồng thời tạo framing đầu ra hợp lệ theo quy tắc của hop tiếp theo. Đặc biệt, không được để origin thấy CL cũ còn gateway đã xử lý theo TE.

### Hướng dẫn triển khai an toàn

| Vai trò | Hành vi cần có |
|---|---|
| **Client hợp lệ** | Để HTTP library chọn CL hoặc TE, **không** tự đặt cả hai |
| **Reverse proxy** | Kiểm tra framing ở ingress, từ chối ambiguity theo chính sách; nếu chuyển tiếp, không giữ CL mâu thuẫn |
| **API gateway** | Khi dechunk/biến đổi body, xây dựng lại framing đúng cho upstream, không copy header length cũ |
| **Origin server** | Dùng parser chuẩn, nhận diện TE/CL mâu thuẫn và tránh tái sử dụng kết nối với ranh giới chưa đáng tin |
| **Giám sát** | Ghi nhận loại lỗi framing và điểm hop phát hiện, tránh log raw body/token |

**Không cần dựng payload khai thác để học vấn đề.** Từ quy tắc trên đã đủ suy ra vì sao hai thành phần hiểu độ dài khác nhau khiến request boundary không còn đáng tin.

## 7. Chunked phải được parse theo byte và cú pháp, không đoán từ nội dung

Một chunk body có cấu trúc logic:

```text
chunk-size (hexadecimal) CRLF
chunk-data (đúng N byte) CRLF
...
0 CRLF
[trailer fields] CRLF
```

Ví dụ byte escape:

```text
5\r\nhello\r\n0\r\n\r\n
```

Đó là **15 byte transfer-coded body**, nhưng chỉ có **5 byte content** `hello`.

Receiver phải kiểm tra:

1. Chunk-size đúng dạng hexadecimal, chuyển được thành số byte trong giới hạn.
2. Nhận **đúng N byte data**, không dừng khi gặp newline hay `}`.
3. Có CRLF đúng sau chunk-data.
4. Có **last chunk** với size 0.
5. Trailer section (nếu có) kết thúc hợp lệ, field trailer không vi phạm quy tắc.

**Chunked message bị ngắt trước last chunk không hoàn chỉnh**, dù client đã thấy status `200 OK` và một phần content.

### Những lỗi có thể tạo khác biệt giữa các parser

- Một parser chấp nhận chunk-size sai cú pháp, parser khác từ chối.
- Một proxy gỡ chunked rồi vẫn chuyển header `Transfer-Encoding` cũ cho origin.
- Một hop tính chunk-size bằng số ký tự Unicode trong khi hop khác tính **byte**.
- Một hop xem thiếu last chunk là kết thúc hợp lệ bằng connection close.
- Header/trailer được normalize sai, gây thay đổi cách chọn body length.

Không dùng chunk boundaries làm ranh giới business record. Một chunk có thể chứa nhiều dòng NDJSON, hoặc một dòng JSON bị chia qua nhiều chunks.

## 8. Phân biệt transfer coding và content coding để không tính nhầm độ dài

| Cơ chế | Header tiêu biểu | Tác dụng |
|---|---|---|
| **HTTP/1.1 transfer coding** | `Transfer-Encoding: chunked` | Phân định message body trong khi truyền |
| **HTTP content coding** | `Content-Encoding: gzip` | Mã hóa/nén selected representation |
| **Media type** | `Content-Type: application/json` | Mô tả ý nghĩa/định dạng content |
| **Content length** | `Content-Length: N` | Khai báo N octet content khi field có ngữ nghĩa áp dụng |
| **Client capability** | `Accept-Encoding: gzip` | Client cho biết có thể nhận content coding nào |

Giả sử origin tạo JSON dài 500 byte, nén `gzip` thành 180 byte và stream trên HTTP/1.1. Nếu nó chọn chunked, frame được truyền theo các chunk chứa **180 byte gzip**, và body application sau dechunk rồi giải nén mới thành JSON dài 500 byte.

**Không được gán `Content-Length: 500` cho body gzip 180 byte**, hoặc gán Content-Length bằng tổng chunk-size + CRLF rồi đồng thời giữ TE.

Khi gateway thay đổi content coding hoặc serialization, nó phải kiểm tra và cập nhật các metadata liên quan (độ dài, content coding, representation validators và cache semantics nếu cần), thay vì sao chép vô điều kiện headers từ upstream.

## 9. Request và response không có CL/TE: quy tắc khác nhau

Một sai lầm thường gặp là áp dụng quy tắc response **đọc tới khi connection đóng** cho cả request.

| Message HTTP/1.1 | Không có `Transfer-Encoding` và `Content-Length`, không thuộc ngoại lệ | Body length theo framing |
|---|---|---|
| **Request** | Có | **0 byte** |
| **Response thông thường** | Có | **Đến khi connection đóng** |
| Response cho `HEAD` | Thuộc ngoại lệ | **Không có body** |
| Response `1xx`, `204`, `304` | Thuộc ngoại lệ | **Không có body** |
| Response `2xx` của `CONNECT` truyền thống | Thuộc ngoại lệ | **Tunnel sau headers** |

Nếu origin tự viết parser và chờ EOF để nhận body của một request POST không CL/TE:

- Client có thể đang giữ connection để chờ response.
- Origin chờ client đóng connection.
- Hai bên mắc vào tình huống chờ nhau cho tới timeout.
- Nếu có request kế trên cùng connection, parser dễ đọc nhầm byte của request sau.

**Cách đúng:** một request HTTP/1.1 muốn có body cần framing phù hợp. Nếu không có TE/CL, body length mặc định 0; server có thể trả `400 Bad Request` hoặc lỗi nghiệp vụ nếu endpoint yêu cầu dữ liệu nhưng request không cung cấp.

## 10. Response không có body: các ngoại lệ phải xử lý trước độ dài

HTTP/1.1 định nghĩa những response **không mang message body** dù metadata có thể khiến bạn tưởng cần đọc thêm byte.

### Response cho HEAD

```http
HEAD /v1/products/P-42 HTTP/1.1
Host: api.shop.example

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 28
ETag: "p42-v8"

```

`Content-Length: 28`, nếu hợp lệ, chỉ mô tả độ dài mà **GET tương ứng có thể đã gửi**, **không** có 28 byte body sau header HEAD.

### Response 1xx/204/304

- `1xx`: response thông tin tạm, **không có body**, có thể có response cuối sau đó.
- `204 No Content`: thành công, **không có response content**, server không được gửi Content-Length/Transfer-Encoding.
- `304 Not Modified`: không có response content; cache dùng lại representation đã lưu khi hợp lệ. CL nếu có phải phản ánh content length của response `200 OK` tương ứng theo quy tắc, **không được đọc như body `304`**.

### Response 205 và CONNECT

- `205 Reset Content` không được tạo content; phải thể hiện body length bằng 0 theo cách hợp lệ, như `Content-Length: 0`.
- `2xx` cho `CONNECT` truyền thống: sau headers là dữ liệu của **tunnel**, không phải body HTTP theo CL/TE.

**Parser áp dụng CL trước ngoại lệ `HEAD`/`304` có thể ăn nhầm các byte của response tiếp theo**, gây response desynchronization và lỗi ứng dụng nghiêm trọng.

## 11. Thứ tự ưu tiên framing của HTTP/1.1: tổng hợp

```mermaid
flowchart TD
    A["Đã parse request/status line và headers"] --> B{"Response HEAD/1xx/204/304?"}
    B -- "Có" --> Z["Không có body, kết thúc ở header section"]
    B -- "Không" --> C{"Response 2xx cho CONNECT?"}
    C -- "Có" --> T["Tunnel sau headers"]
    C -- "Không" --> D{"Có Transfer-Encoding?"}
    D -- "Có" --> E{"TE và CL cùng xuất hiện?"}
    E -- "Có" --> S["Message từ sender sai: từ chối hoặc xử lý theo precedence an toàn"]
    E -- "Không" --> F{"Transfer coding cuối là chunked?"}
    F -- "Có" --> G["Đọc last chunk và trailer end"]
    F -- "Không: response" --> H["Close-delimited"]
    F -- "Không: request" --> X["Request framing không hợp lệ"]
    D -- "Không" --> I{"Content-Length hợp lệ?"}
    I -- "Có" --> J["Đọc đúng N byte"]
    I -- "Không có CL, là request" --> K["Request body = 0 byte"]
    I -- "Không có CL, là response" --> L["Response close-delimited"]
    I -- "CL sai/mâu thuẫn" --> M["Framing error"]
```

Sơ đồ nhằm giải thích **ưu tiên quyết định**, không phải parser sẵn dùng. Một implementation chuẩn còn phải xử lý duplicate fields, field grammar, lỗi cú pháp, trailers, HTTP/1.1 connection lifecycle và các điều kiện đặc biệt. Không tự “sửa” input mâu thuẫn thành một request có vẻ hợp lệ rồi tiếp tục dùng cùng connection.

### Vì sao `205` không được đưa vào nhánh “bỏ mọi framing” như `204`?

`205` yêu cầu không tạo content nhưng có quy tắc biểu thị **zero-length body**. Trong HTTP/1.1, sender có thể dùng `Content-Length: 0`, chunked zero-length hoặc đóng kết nối ngay sau headers. Vì vậy không nên gộp tất cả no-content statuses thành một parser rule thiếu điều kiện.

## 12. Hậu quả khi front proxy và origin dùng hai cách xác định ranh giới

Hãy hình dung một tuyến HTTP/1.1 có nhiều request dùng chung connection:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Front proxy
    participant O as Origin server
    C->>P: Message có framing mơ hồ
    Note over P: Parser P xác định ranh giới ở vị trí A
    P->>O: Chuyển tiếp dữ liệu/request
    Note over O: Parser O xác định ranh giới ở vị trí B
    Note over P,O: A khác B: hai bên không thống nhất message nào chứa byte nào
    O-->>P: Kết quả xử lý theo cách hiểu B
    Note over P: Mapping request-response có thể sai
```

Hậu quả **có thể** gồm:

1. **Request desynchronization:** origin nghĩ đã bắt đầu request tiếp theo khi proxy vẫn nghĩ còn body request trước, hoặc ngược lại.
2. **Response misassociation:** proxy ghép response với request/client không tương ứng.
3. **Cache confusion/poisoning:** một response không đúng ngữ cảnh có thể bị đưa vào lớp cache nếu các kiểm soát khác cũng thất bại.
4. **Routing hoặc authorization mismatch:** các thành phần có thể áp chính sách trên những request khác với request thực tế được origin xử lý.
5. **Availability impact:** parser chờ thêm bytes vô hạn, giữ connection bận, timeout hoặc hủy nhiều requests.

Đây là lớp rủi ro thường được gọi chung là **HTTP request smuggling** trong tình huống khai thác lệch ranh giới request. **Không phải cứ có hai header lặp là hệ thống chắc chắn bị khai thác**; điều kiện thực tế phụ thuộc hành vi parser, forwarding, reuse và kiểm soát trung gian. Dù vậy, một message framing mâu thuẫn **không được xem là bình thường**.

## 13. Request smuggling không đồng nghĩa lỗi parse JSON

Hai loại lỗi dễ cùng xuất hiện nhưng khác tầng:

| Tầng | Ví dụ vấn đề | Công cụ/phương pháp chẩn đoán |
|---|---|---|
| **HTTP framing** | CL không khớp, TE/CL xung đột, last chunk thiếu | HTTP parser, gateway logs, byte counts, connection state |
| **Content decoding** | gzip body bị hỏng, UTF-8 không hợp lệ | Content decoder, CRC/codec errors |
| **Media type/schema** | JSON sai cú pháp, CSV quoted field chưa đóng | JSON/CSV parser, schema validator |
| **Business logic** | `quantity` âm, đơn trùng, thiếu quyền | Validation, authorization, idempotency, database logs |

Một request có body được phân định hoàn toàn hợp lệ nhưng JSON sai vẫn chỉ là **lỗi content**; không có nghĩa gateway bị request smuggling.

Ngược lại, một JSON trông “có đủ dấu ngoặc” **không cứu được framing sai**: byte dư vẫn có thể bị parser HTTP xử lý như một message khác. Do đó, **framing hợp lệ là tiền đề để diễn giải content**, không phải phép kiểm tra thay thế cho schema.

## 14. Trạng thái kết nối làm lỗi trở nên nghiêm trọng

HTTP/1.1 thường cho phép tái sử dụng một connection sau một request–response hoàn chỉnh. Điều đó tiết kiệm chi phí thiết lập TCP/TLS nhưng làm ranh giới message rất quan trọng.

```text
Connection được tái sử dụng:
  [Request A][Request B][Request C] ...
       ^        ^
  Mỗi parser phải thống nhất vị trí bắt đầu và kết thúc
```

Nếu parser đã có dấu hiệu **lệch ranh giới** mà vẫn cho connection vào pool tái sử dụng, byte chưa được xử lý hoặc response đến sai thứ tự có thể ảnh hưởng lượt sau. Thiết kế an toàn cần:

- Từ chối framing mơ hồ tại rìa hệ thống.
- Không forward nguyên input sai sang upstream chỉ vì một parser “có thể đọc”.
- Không tái sử dụng connection đã bị lỗi parsing hoặc chưa xác định rõ message boundary.
- Đảm bảo mọi hop thực hiện cùng quy tắc khi normalize/reframe nội dung.
- Với connection pooling, chỉ trả connection về pool khi HTTP library đã hoàn tất/huỷ body một cách an toàn.

**Đóng một connection lỗi** là biện pháp hạn chế lan truyền ranh giới sai, **không thay thế** việc xác định và sửa parser hoặc cấu hình gateway gốc.

## 15. Reverse proxy và API gateway có thể làm thay đổi framing

Một gateway không chỉ “chuyển byte” nếu nó giải nén, buffer, xác thực, đổi HTTP version hoặc chuyển request tới origin. Nó có thể **tạo message mới trên hop tiếp theo**:

```mermaid
flowchart LR
    C["Client HTTP/2"] --> G["Gateway nhận stream"]
    G --> V["Validate headers và length"]
    V --> F["Chọn framing hợp lệ cho upstream HTTP/1.1"]
    F --> O["Origin HTTP/1.1"]
```

Ví dụ gateway nhận một request HTTP/2 và chuyển thành HTTP/1.1:

- HTTP/2 sử dụng **frame và stream boundaries**, không dùng `Transfer-Encoding: chunked`.
- Nếu gateway đã buffer toàn bộ content và biết chính xác độ dài, nó có thể dùng `Content-Length: N` hợp lệ ở hop H1.
- Nếu gateway stream mà chưa biết tổng độ dài, nó có thể chọn `Transfer-Encoding: chunked` ở hop H1.
- Nó **không được** đưa cả CL và TE vào cùng request H1 được tạo.
- Nếu request đầu vào có CL nhưng không khớp lượng content thực, gateway phải xử lý message **malformed**, không sửa mù giá trị rồi chuyển tiếp như request bình thường.

### Checklist ở ranh giới chuyển hop

| Bước | Câu hỏi kiểm soát |
|---|---|
| **Ingress** | Header framing đầu vào có hợp lệ theo version đã thương lượng? |
| **Validation** | Các trường độ dài lặp/mâu thuẫn đã được xử lý an toàn? |
| **Body** | Gateway đã nhận đủ content theo stream/framing trước khi xác nhận thành công? |
| **Transformation** | Nén/giải nén, serialize lại hoặc thay media type có làm đổi bytes không? |
| **Egress** | Đã chọn **một** cách framing hợp lệ cho hop đích? |
| **Connection** | Nếu lỗi giữa message, downstream/upstream connection có được đóng hoặc hủy đúng cách? |
| **Logging** | Có correlation ID và loại lỗi framing, không in token/body nhạy cảm? |

## 16. HTTP/2 và HTTP/3: không có chunked, vẫn có thể có Content-Length

Các phiên bản HTTP mới không giải quyết rủi ro bằng cách “không bao giờ dùng độ dài” mà bằng **cơ chế framing khác**.

| Câu hỏi | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Ranh giới content/message | CL, TE/chunked, close và ngoại lệ | HEADERS/DATA frames, `END_STREAM` | HEADERS/DATA frames trên QUIC stream, stream end |
| Có `Transfer-Encoding: chunked`? | Có trong trường hợp hợp lệ | **Không** | **Không** |
| Có thể mang `Content-Length`? | Có | Có, phải nhất quán với content theo quy tắc | Có, phải nhất quán theo quy tắc |
| CL mâu thuẫn với content thực? | Framing/length error | Message malformed | Message malformed |
| Một connection có nhiều streams đồng thời? | Không multiplex theo cơ chế H2/H3 | Có | Có |
| Nguy cơ chuyển version? | Parser H1 phải nhận framing chính xác | H2 → H1 phải reframe | H3 → H1/H2 phải reframe |

### `TE` khác `Transfer-Encoding`

Ở HTTP/2, thông điệp không được mang `Transfer-Encoding`; field `TE` có trường hợp hạn chế dùng giá trị `trailers`. Hai header **không giống nhau**:

- `Transfer-Encoding: chunked`: cách HTTP/1.1 đóng khung message body.
- `TE: trailers`: thông tin về chấp nhận trailer fields theo quy tắc phiên bản, **không phải chỉ thị dechunk**.

Một lỗi thường xuất hiện ở gateway là **chuyển đổi HTTP/2/H3 sang H1 sai**, ví dụ sao chép header bị cấm, không kiểm chứng CL hoặc chuyển content bytes nhưng giữ length metadata không phù hợp. Khi đó rủi ro xuất phát ở **ranh giới chuyển phiên bản**, không chỉ ở origin.

## 17. Header validation: không chỉ kiểm tra mỗi Content-Length

HTTP framing có thể bị ảnh hưởng bởi cách parser tách tên/value của headers và cú pháp đầu dòng.

Những khác biệt cần tránh:

- Parser A chấp nhận một tên field chứa ký tự lạ; parser B coi nó là field hoàn toàn khác.
- Parser A chuẩn hóa khoảng trắng đầu/cuối value; parser B chấp nhận cả cú pháp không hợp lệ.
- Một hop nối các field lặp thành giá trị dấu phẩy; hop khác lấy dòng cuối.
- Một hop chấp nhận cú pháp line ending không hợp lệ, hop khác từ chối.
- Proxy bỏ/đổi một số hop-by-hop fields không đúng và vô tình giữ length metadata không còn áp dụng.

**Nguyên tắc xử lý:** triển khai grammar HTTP field hợp lệ trên ingress, từ chối thông điệp không thể xác định ranh giới đáng tin và chỉ forward **một representation hợp lệ** của message. Tuyệt đối không tự xây một bộ tách header chỉ dựa vào tìm chuỗi `\r\n\r\n` rồi dùng hàm `parseInt` dễ dãi.

### Tránh hiểu lầm về khoảng trắng

Khoảng trắng ở rìa field value có quy tắc xử lý riêng (OWS) trong HTTP. Điều đó **không cho phép** chấp nhận mọi whitespace bất kỳ bên trong số thập phân `Content-Length` hay bỏ qua ký tự thừa sau số. Hãy dùng HTTP stack tuân thủ grammar thay vì một “normalizer” tùy ý làm các hop diễn giải khác nhau.

## 18. Phân biệt message bị cắt cụt với message có ranh giới mơ hồ

Không phải mọi lỗi liên quan độ dài đều giống nhau:

| Hiện tượng | Đã biết body length theo HTTP? | Điều client/server nên kết luận |
|---|---|---|
| CL = 100, đọc được 70 byte rồi EOF | **Có**, 100 | Body **thiếu 30 byte**, message chưa hoàn chỉnh |
| Chunked nhận vài chunk rồi mất kết nối trước last chunk | **Có cách xác định điểm kết thúc**, nhưng chưa thấy | Chunked message chưa hoàn chỉnh |
| Response thông thường không CL/TE, kết thúc bằng connection close | **Không có số byte mong đợi** | Response có thể hoàn tất theo close-delimited framing nhưng **khó biết có thiếu dữ liệu nghiệp vụ không** |
| Request có hai CL khác nhau | **Không có một giá trị đáng tin để chọn** | Framing mâu thuẫn, từ chối/xử lý như lỗi giao thức |
| Sender phát cả TE và CL | Quy tắc ưu tiên H1 có, nhưng sender tạo message sai | Xử lý theo ưu tiên và chính sách an toàn; nên loại bỏ ambiguity |
| HTTP/2 stream end nhưng có CL không khớp content | Có metadata length để đối chiếu | Malformed message theo quy tắc H2 |
| HTTP/3 stream reset giữa DATA | Stream kết thúc **bất thường** | Không coi content đã hoàn tất |

**Truncation** nghĩa là thông điệp **không đủ byte theo một quy tắc framing đang áp dụng**. **Ambiguity** nghĩa là thông tin framing **không cho phép tin một cách diễn giải duy nhất hoặc tạo khác biệt giữa các hop**. Hai vấn đề có thể cùng xảy ra nhưng cần log và xử lý khác nhau.

### Status đã đến không bảo đảm body hoàn chỉnh

Một client có thể nhận:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 100

[mới 70 byte content, sau đó kết nối bị ngắt]
```

Dòng trong ngoặc là **mô tả tình huống**, không phải 70 byte thực. Client đã nhìn thấy `200 OK` nhưng response body **chưa đầy đủ**. Lỗi đọc/parse body có thể đến sau thời điểm application nhận status/headers.

## 19. Timeout không phải delimiter của HTTP message

Server có thể gửi dữ liệu chậm, client có thể gặp backpressure, proxy có thể buffering. **Không thấy byte mới trong vài giây** không cho biết message đã kết thúc.

Tách bốn thời điểm:

1. **Đã nhận headers:** parser biết method/status và các trường framing.
2. **Đang nhận content:** body có thể đến qua nhiều buffer hoặc chunks.
3. **Đã nhận đủ message theo framing:** CL byte đủ, last chunk/trailers, hoặc stream end hợp lệ.
4. **Xử lý nghiệp vụ hoàn tất:** JSON/schema hợp lệ và operation đã commit theo hợp đồng.

Nếu timeout ở bước 2, đó là **lỗi chờ/truyền tải**, không phải một cơ chế tự động sửa `Content-Length`. Khi yêu cầu có side effect, timeout cũng **không chứng minh** server chưa xử lý yêu cầu.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Origin
    C->>G: POST /v1/orders
    G->>O: Forward request
    O-->>G: Origin xử lý nghiệp vụ
    Note over C,G: Client timeout trước khi nhận response hoàn chỉnh
    G-->>C: Có thể không còn kết nối để trả response
    Note over C: Không thể kết luận đơn hàng chưa được tạo
```

Với lỗi request framing, server có thể trả `400 Bad Request` rồi đóng connection theo quy tắc. Nhưng nếu lỗi đã xảy ra trước khi có HTTP response hợp lệ, client có thể chỉ nhận exception. Không tự gán mọi timeout thành status `408` hoặc `504`.

## 20. `Expect: 100-continue` cũng đòi parser biết ranh giới

Một HTTP/1.1 client chuẩn có thể gửi headers trước, chờ `100 Continue` rồi mới bắt đầu gửi request content:

```http
POST /v1/uploads HTTP/1.1
Host: api.shop.example
Content-Length: 1048576
Expect: 100-continue
Content-Type: application/octet-stream

```

Server có thể trả:

```http
HTTP/1.1 100 Continue

```

Sau response tạm này, client gửi body theo quy tắc framing; cuối cùng server trả response cuối.

**Ba điểm quan trọng:**

- Response `100 Continue` **không có body** và kết thúc ngay sau headers.
- `Expect` **không tự thay thế** `Content-Length` hoặc `Transfer-Encoding`.
- Nếu request headers đã mâu thuẫn về length, server nên xử lý theo quy tắc/safety trước khi đưa body cho ứng dụng, thay vì dựa vào `100 Continue` để “đoán” size.

Một parser tự viết có thể nhầm các bytes sau response `100` là body của response tạm hoặc nhầm thời điểm request body bắt đầu. Hãy dựa vào HTTP stack nhận thức đầy đủ ngữ nghĩa.

## 21. Cache và redirect có thể khuếch đại lỗi ranh giới

Nhóm tính năng này không tự tạo framing mâu thuẫn, nhưng khi message boundaries đã sai, chúng có thể làm tác động khó chẩn đoán hơn.

### Cache

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
If-None-Match: "p42-v8"

```

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v8"
Cache-Control: private, max-age=30

```

`304` **không có response body**. Nếu parser của một hop áp dụng CL trước status/method exceptions, nó có thể cố nhận bytes không thuộc response `304`; cache sau đó có thể bị nhầm dữ liệu hoặc handler lỗi. Trình cache đúng chỉ cập nhật/đánh giá metadata và sử dụng selected representation đã lưu theo caching rules.

### Redirect

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api.shop.example/v2/orders
Content-Length: 0

```

Response `307` trong ví dụ có body dài 0 byte và **kết thúc rõ ràng bằng CL=0**. Nếu client theo redirect, nó tạo **request mới** tới URI trong `Location` theo semantics `307`. Đây không phải cùng một message body kéo dài qua hai URI.

### Content negotiation

`Accept`, `Accept-Language` và `Accept-Encoding` có thể khiến cùng URI được biểu diễn bằng các biến thể khác nhau. Một JSON gzip và một JSON không nén **không nhất thiết có cùng byte length**, và cache cần xem `Vary` đúng ngữ nghĩa. Khi proxy nén/giải nén, nó phải xử lý metadata/byte count nhất quán.

**Không dùng Content-Type hoặc dấu đóng JSON làm “cơ chế dự phòng” khi framing mâu thuẫn**: content negotiation quyết định representation, không quyết định ranh giới HTTP message.

## 22. Java HttpClient: cung cấp bytes, để thư viện quản lý framing

Java 11+ có `java.net.http.HttpClient`. Với một request JSON có bytes đã biết trước:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class SafeOrderPostExample {
    public static void main(String[] args) throws Exception {
        String json = "{\"sku\":\"P-42\",\"quantity\":2}";
        byte[] content = json.getBytes(StandardCharsets.UTF_8);
        System.out.println("Content bytes: " + content.length); // 27

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.shop.example/v1/orders"))
            .timeout(Duration.ofSeconds(8))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofByteArray(content))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Version: " + response.version());
        System.out.println("Status: " + response.statusCode());
        System.out.println("Response body: " + response.body());
    }
}
```

**Không đặt thủ công `Content-Length` hoặc `Transfer-Encoding`** bằng `.header(...)` trong HttpClient thông thường. Chúng là các field framing/restricted được HTTP client quản lý; việc cố thêm có thể bị từ chối hoặc tạo sự không nhất quán.

Các bước đúng:

1. Serialize payload theo contract (JSON, multipart hoặc bytes).
2. Chọn charset/content coding nhất quán.
3. Để BodyPublisher cung cấp bytes.
4. Để HTTP stack quyết định framing theo version/stream.
5. Xử lý `HttpResponse` và lỗi transport/body đọc chưa hoàn tất riêng biệt.

Miền `api.shop.example` là **miền tài liệu giả định**, không phải dịch vụ thực tế; code minh họa cách tạo request chứ không để chạy production.

### BodyPublisher streaming

`BodyPublishers.ofInputStream(...)` có thể cung cấp nội dung mà tổng độ dài chưa biết trước. HTTP client chọn framing tương ứng với phiên bản và khả năng truyền tải, thay vì ứng dụng tự gửi cả CL và TE.

**Một BodyPublisher bị hỏng giữa chừng** vẫn có thể khiến request chưa hoàn chỉnh dù headers đã gửi. Hãy xử lý lỗi I/O, timeout và kết quả nghiệp vụ chưa chắc chắn một cách riêng biệt.

## 23. Java: ví dụ validation nghiêm ngặt cho một field length ở tầng ứng dụng

Ví dụ sau **không phải HTTP parser**. Nó cho thấy nguyên tắc phòng vệ khi một ứng dụng cần kiểm tra **một giá trị length độc lập đã được HTTP framework trích xuất an toàn**, chẳng hạn trong một adapter nội bộ. Với HTTP message thực, parser chuẩn phải quyết định validation/framing **trước khi** code controller chạy.

```java
import java.util.List;
import java.util.OptionalLong;

public class StrictLengthValue {
    private static final long MAX_BYTES = 10L * 1024 * 1024;

    // Policy chủ động nghiêm ngặt: từ chối mọi Content-Length lặp.
    // Chuẩn H1 có ngoại lệ rất hẹp cho các giá trị lặp giống nhau;
    // không sử dụng hàm này thay HTTP parser của gateway/server.
    public static OptionalLong check(List<String> values) {
        if (values == null || values.isEmpty()) {
            return OptionalLong.empty();
        }
        if (values.size() != 1) {
            throw new IllegalArgumentException("Duplicate Content-Length");
        }

        String value = values.get(0).trim(); // Chỉ bỏ OWS biên.
        if (!value.matches("[0-9]+")) {
            throw new IllegalArgumentException("Invalid decimal length");
        }

        final long size;
        try {
            size = Long.parseLong(value);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException("Length overflow", ex);
        }

        if (size > MAX_BYTES) {
            throw new IllegalArgumentException("Body too large");
        }
        return OptionalLong.of(size);
    }
}
```

**Giới hạn cố ý của ví dụ:**

- Chính sách “một field duy nhất” có thể nghiêm ngặt hơn ngoại lệ chuẩn cho CL lặp **cùng giá trị**. Nếu framework đã kết hợp nhiều values thành một string, hàm này không biết được lịch sử field section, nên **không thể là điểm kiểm soát framing duy nhất**.
- Hàm không xét `Transfer-Encoding`, method/status, HTTP version, stream completeness, chunked hay connection close.
- Giới hạn 10 MiB là **giá trị minh họa**, phải cấu hình theo API và theo các lớp gateway/server.
- Một độ dài hợp lệ **không đảm bảo JSON đúng schema** hoặc bytes đã nhận đầy đủ.
- Không lấy một lỗi validation ở controller để “hàn gắn” request mà front proxy đã parse khác upstream.

Trong một Java web framework, ưu tiên cấu hình **max request size**, validation của HTTP connector, reverse proxy và application gateway thay vì tự triển khai giao thức HTTP/1.1.

## 24. Java test server: quan sát framing do thư viện phát ra

Ví dụ chỉ chạy trên loopback `127.0.0.1:8097` và dùng HTTP server của JDK. Hai endpoint trả **cùng content** nhưng chọn cách gửi khác nhau:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class FramingDemoServer {
    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8097), 0);

        byte[] payload = "{\"sku\":\"P-42\",\"quantity\":2}"
            .getBytes(StandardCharsets.UTF_8);

        server.createContext("/fixed", exchange -> {
            write(exchange, payload, false);
        });
        server.createContext("/stream", exchange -> {
            write(exchange, payload, true);
        });
        server.start();
        System.out.println("http://127.0.0.1:8097/fixed");
        System.out.println("http://127.0.0.1:8097/stream");
    }

    private static void write(HttpExchange exchange,
                              byte[] payload, boolean stream)
                              throws java.io.IOException {
        try {
            if (!"GET".equals(exchange.getRequestMethod())) {
                exchange.sendResponseHeaders(405, -1);
                return;
            }
            exchange.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
            exchange.getResponseHeaders().set(
                "Cache-Control", "no-store");

            // API JDK HttpServer: responseLength=0 -> chunked stream
            // responseLength>0 -> fixed number of response bytes
            exchange.sendResponseHeaders(200, stream ? 0 : payload.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(payload);
            }
        } finally {
            exchange.close();
        }
    }
}
```

**Ghi chú kỹ thuật:** helper `write(...)` khai báo `throws java.io.IOException` phù hợp với `HttpHandler.handle` của JDK. Khi thực hành riêng, thư viện HTTP quyết định `Content-Length` hoặc chunked theo tham số API; ứng dụng không tự thêm cả TE/CL. Bài tập không yêu cầu biên dịch hoặc chạy ứng dụng trong bước soạn tài liệu.

### Vì sao không dùng sample này để tạo request framing mâu thuẫn?

Mục tiêu là quan sát **framing hợp lệ** do thư viện phát ra, so sánh headers và nội dung. Không nên dùng socket tự viết để gửi message mơ hồ đến sản phẩm hay hạ tầng không được phép; kiểm thử độ bền parser cần có môi trường riêng và quy trình được cấp quyền.

## 25. Quan sát bằng `curl` và HTTP client

Sau khi biên dịch/chạy server thử nghiệm (với chữ ký helper hợp lệ), gọi:

```bash
curl --http1.1 -i http://127.0.0.1:8097/fixed
curl --http1.1 -i http://127.0.0.1:8097/stream
curl --http1.1 --raw -i http://127.0.0.1:8097/stream
curl --http1.1 -v http://127.0.0.1:8097/fixed
```

Nếu dùng Windows PowerShell 5.1, `curl` có thể là alias của `Invoke-WebRequest`. Sử dụng `curl.exe` để chạy đúng tiện ích curl đã cài:

```powershell
curl.exe --http1.1 -i http://127.0.0.1:8097/fixed
curl.exe --http1.1 --raw -i http://127.0.0.1:8097/stream
```

| Thao tác | Điều cần quan sát |
|---|---|
| `GET /fixed` | Response có length cố định, client biết body kết thúc sau N byte |
| `GET /stream` | Response có chunked framing của HTTP/1.1 |
| `curl --raw` | Có thể thấy chunk-size/CRLF khi dùng chunked, thay vì body đã dechunk |
| `curl -v` | Headers, connection info và status phục vụ chẩn đoán |
| Dùng HttpClient/Fetch bình thường | Ứng dụng thường thấy **content** chứ không thấy chunk-size metadata |

**Không kỳ vọng mỗi lần `OutputStream.write()` sinh đúng một HTTP chunk.** Thư viện có thể buffer và chọn chunk boundaries; chúng cũng không phải business record boundaries.

### Lưu ý về log

Khi kiểm tra production, tuyệt đối không đăng raw logs có `Authorization`, `Cookie` hoặc dữ liệu cá nhân. HTTP trace trong browser/curl có thể đã được thư viện **dechunk/giải mã content**, do đó phải phân biệt **byte trên dây** với content mà ứng dụng nhận.

## 26. Test matrix: xác nhận hệ thống không chấp nhận framing mơ hồ

Các tình huống dưới là **kịch bản kiểm thử ở mức yêu cầu**, không phải payload khai thác. Chúng phù hợp để viết test cho parser/gateway trong **môi trường riêng được phép**, dựa trên API test harness của sản phẩm.

| ID | Điều kiện kiểm thử | Kỳ vọng an toàn |
|---|---|---|
| T1 | Request CL hợp lệ, body đúng số byte | Xử lý bình thường, framing chính xác |
| T2 | Request chunked hợp lệ, last chunk đầy đủ | Dechunk chuẩn rồi đưa content tới handler |
| T3 | Có CL lặp **khác giá trị** | Từ chối như malformed hoặc xử lý theo chính sách không chuyển tiếp mơ hồ |
| T4 | Có cả TE và CL | Không tạo/forward request còn ambiguity; kiểm tra đường đi qua proxy |
| T5 | CL chứa ký tự ngoài chữ số thập phân | Từ chối field value không hợp lệ |
| T6 | CL rất lớn/vượt giới hạn | Từ chối sớm nếu có thể, không tràn số/cấp phát vô hạn |
| T7 | Body ngắn hơn CL rồi socket đóng | Báo incomplete body; không commit message như hoàn chỉnh |
| T8 | Chunked thiếu last chunk | Báo incomplete body |
| T9 | Chunk-size sai cú pháp hoặc thiếu CRLF | Từ chối malformed message |
| T10 | HTTP/2 CL không khớp lượng DATA hợp lệ | Nhận diện malformed, không downgrade mù |
| T11 | H2/H3 → H1 gateway reframe content hợp lệ | Egress có framing H1 đúng, không giữ header bị cấm |
| T12 | HEAD có CL mô tả hypothetical GET | Client không đọc body HEAD |
| T13 | Response `304` có CL mô tả `200` | Client không đọc body `304` |
| T14 | Connection reset/timeout giữa body | Báo lỗi truyền tải, không coi là end hợp lệ |
| T15 | Proxy buffer/giải nén nội dung | Độ dài egress khớp content coding cuối |

**Không gửi request malformed vào hệ thống thật chỉ để xem lỗi.** Hãy sử dụng các unit/integration tests đã được cấp quyền, mock HTTP parsers và test proxy biệt lập; với hệ thống production ưu tiên kiểm tra cấu hình, log an toàn và canary test hợp lệ.

### Các điều cần xác nhận sau test

- Front proxy và origin **không xử lý lệch một request** trong trường hợp malformed.
- Connection bị lỗi không được trả về pool để tiếp tục phục vụ request khác.
- Trạng thái lỗi được log **ở hop phát hiện**, có request/correlation ID.
- Không có backend handler tạo đơn hoặc cập nhật state đối với message framing bị từ chối trước handler.
- Không có response của request A bị ghép nhầm với request B.

## 27. Quy trình chẩn đoán khi thấy lỗi nghi là sai độ dài

```mermaid
flowchart TD
    A["Client báo timeout, body lỗi hoặc response lạ"] --> B["Xác định HTTP version và hop quan sát"]
    B --> C{"Đã nhận response headers chưa?"}
    C -- "Chưa" --> D["Điều tra DNS, TCP, TLS, proxy, timeout trước response"]
    C -- "Rồi" --> E{"Method/status có no-body exception?"}
    E -- "Có" --> F["Không cố đọc body; xác minh HEAD/1xx/204/304/CONNECT semantics"]
    E -- "Không" --> G["Kiểm tra TE/CL, duplicate field, framing validity"]
    G --> H{"Framing hợp lệ và hoàn tất?"}
    H -- "Không" --> I["Phân loại malformed/truncated/timeout; đóng hoặc hủy an toàn"]
    H -- "Có" --> J["Kiểm tra Content-Encoding, charset, JSON/schema và nghiệp vụ"]
    J --> K["Đối chiếu gateway/upstream logs bằng correlation ID"]
```

### Bước 1 — Xác định **hop và phiên bản giao thức**

Client có thể nói HTTP/2 với gateway, nhưng gateway nói HTTP/1.1 với Java backend. `Content-Length` hoặc `Transfer-Encoding` mà client nhìn thấy **không nhất thiết giống header ở upstream**. Ghi lại version ở từng chặng và việc có buffering/chuyển mã hóa.

### Bước 2 — Phân biệt **request framing** và **response framing**

Một `400 Bad Request` có thể là do gateway từ chối request malformed, nhưng cũng có thể là validation của controller. Hãy xem log ở hop tạo response, không đoán từ status riêng lẻ.

### Bước 3 — Kiểm tra **length theo byte thực**

Nếu body là UTF-8 JSON, dùng số byte đã serialize, không dùng số ký tự. Nếu gzip, xác định đang đo dữ liệu trước hay sau nén. Nếu multipart, tính toàn bộ body gồm boundaries.

### Bước 4 — Kiểm tra **EOF, timeout và stream end**

CL chưa đủ, chunked thiếu last chunk hoặc H2 stream reset đều có thể phát sinh lỗi sau khi status đã đến. Nếu response dùng close-delimited, EOF không tự xác nhận đầy đủ business data.

### Bước 5 — Kiểm tra **parser/forwarding policy**

Nếu gateway nhận mâu thuẫn rồi vẫn forward, xác minh nơi nào normalize và nơi nào từ chối. Một hệ thống vững phải xử lý input nhất quán, không để request rơi vào controller với framing chưa đáng tin.

## 28. Retry và idempotency: không tạo đơn trùng vì response body hỏng

Giả sử client gửi `POST /v1/orders`, gateway forward thành công, origin tạo đơn, nhưng response bị timeout hoặc connection ngắt. Từ phía client:

- Có thể **không có HTTP response** để đọc.
- Có thể đã có `201 Created` nhưng body thiếu byte.
- Có thể response bị proxy thay thế bằng lỗi `502`/`504` tùy tình huống.

Không được suy ra “server chưa tạo đơn” chỉ vì **client không nhận response hoàn chỉnh**.

| Loại thao tác | Hướng xử lý khi truyền tải thất bại |
|---|---|
| `GET` đọc sản phẩm | Có thể retry theo tính idempotent và chính sách, dùng cache/validator khi phù hợp |
| `HEAD` đọc metadata | Có thể retry theo chính sách; không đợi response body |
| `PUT` cập nhật toàn phần | Có tính idempotent theo semantics, nhưng phải xét precondition và kết quả thực |
| `POST` tạo đơn | Cần **idempotency key do server hỗ trợ**, status lookup hoặc cơ chế xác minh để tránh tạo trùng |
| Upload/stream dài | Cần hợp đồng resume/offset/checkpoint và giới hạn, không tự tiếp tục từ byte tùy ý |

**Idempotency key chỉ có ý nghĩa khi server triển khai cơ chế đó thực sự**: lưu trạng thái theo key, xác định phạm vi hiệu lực và xử lý request trùng. Một header tự thêm không biến POST thành an toàn retry.

Vấn đề **request framing mơ hồ** càng cần thận trọng: kết quả của handler có thể không phản ánh byte stream mà một thành phần khác nghĩ nó đã gửi. Trước khi retry hay tái sử dụng connection, phải giải quyết lỗi parsing.

## 29. Telemetry và log: quan sát sai lệch mà không lộ nội dung nhạy cảm

Khi nghi có lỗi message length qua nhiều hop, nên có:

- **Correlation ID** nhất quán qua gateway và origin; nếu không có sẵn, dùng ID log nội bộ không tiết lộ dữ liệu nhạy cảm.
- **HTTP version ingress/egress**, protocol negotiation và các lần chuyển version.
- **Loại framing được chọn:** CL, chunked, stream framing hoặc close-delimited.
- **Kết quả kiểm tra length:** hợp lệ, duplicate, mismatch, overflow, body chưa đủ, trailer sai.
- **Số byte content thực nhận/chuyển tiếp** theo đơn vị và tại tầng đo cụ thể, không trộn compressed bytes với decoded bytes.
- **Trạng thái kết nối:** bình thường, đóng theo quy tắc, RST, timeout hoặc stream reset.
- **Status do hop nào tạo ra:** gateway reject, origin response, client-side transport error.
- **Thời điểm xảy ra lỗi:** trước khi forward headers, giữa request body, sau origin commit hay khi gửi response về client.

**Không đưa raw `Authorization`, cookies, body đơn hàng hoặc payload nhạy cảm vào log.** Nếu cần trace chi tiết, thực hiện trên môi trường test/phiên đã được cho phép, giới hạn retention và phân quyền truy cập.

### Phân biệt ba số byte trong dashboard

| Metric | Ý nghĩa |
|---|---|
| `ingress_wire_bytes` | Có thể gồm overhead của giao thức/transport, tùy tool |
| `http_content_bytes` | Content bytes sau gỡ transfer framing |
| `decoded_payload_bytes` | Dữ liệu sau giải nén/content decoding |

Các metric này **không đương nhiên bằng nhau**. Một sự kiện “body length mismatch” chỉ có ý nghĩa nếu log nói rõ **độ dài đang so là lớp nào**.

## 30. Những sai lầm thường gặp

| Sai lầm | Tại sao nguy hiểm | Cách hiểu đúng |
|---|---|---|
| “Cả CL và TE có mặt thì lấy trường cuối cùng.” | Mỗi parser có thể chọn khác nhau | Sender không được tạo; receiver xử lý ưu tiên và từ chối ambiguity an toàn |
| “Có hai Content-Length thì lấy cái lớn hơn.” | Có thể đọc quá body và ăn request tiếp theo | CL mâu thuẫn là malformed |
| “Hai Content-Length bằng nhau luôn phải chấp nhận.” | Chính sách chuẩn hóa có điều kiện, có thể từ chối | Hãy để parser chuẩn quyết định; chấp nhận hẹp, không tùy tiện |
| “CL là số ký tự JSON.” | UTF-8, Unicode, gzip khác byte length | Đếm bytes của content cuối cùng |
| “Đọc thấy dấu `}` là HTTP message hết.” | Body có thể là bất kỳ media type | Dùng HTTP framing trước khi parse JSON |
| “Chunk-size là thập phân.” | Chunk-size dùng hex | `A` = 10 byte |
| “Chunked hết khi socket đóng.” | Thiếu last chunk là incomplete | Đọc last chunk và trailer end hợp lệ |
| “Không có CL thì request đọc đến EOF.” | Request mặc định body=0, dễ deadlock/desync | Áp quy tắc request riêng |
| “HEAD có CL thì phải đọc N byte.” | HEAD không có response body | CL có thể mô tả GET tương ứng |
| “304 có CL thì chứa N byte JSON.” | 304 không có body | Dùng cache representation |
| “HTTP/2 không có vấn đề length mismatch.” | H2 có thể có CL kiểm chứng và downgrade | Validate trước khi reframe |
| “Proxy giải nén rồi giữ CL cũ.” | Egress bytes khác declared bytes | Recompute/reframe hợp lệ |
| “Timeout là body end.” | Chưa đủ theo framing, có thể đã commit nghiệp vụ | Báo lỗi và xử lý trạng thái chưa xác định |
| “Nhận 200 nghĩa body đầy đủ.” | Đọc body còn có thể lỗi | Kiểm tra stream/completeness |
| “Chỉ kiểm tra JSON schema là đủ an toàn.” | Schema parser chạy sau HTTP framing | HTTP parser phải reject malformed trước |
| “Ứng dụng có thể sửa length ở controller.” | Gateway có thể đã hiểu khác | Kiểm soát tại ingress và tất cả hop |
| “Đóng connection là sửa tận gốc.” | Chỉ hạn chế hậu quả | Cần sửa parser/config/forwarding policy |

## 31. Bài tập tự kiểm tra và đáp án gợi ý

### Bài 1 — Content-Length theo UTF-8

Body là `{"sku":"P-42","quantity":2}`, UTF-8, không nén/newline. Bao nhiêu byte?

**Đáp án:** **27 byte**. Vì tất cả ký tự ASCII, số code units tình cờ khớp byte length.

### Bài 2 — hai Content-Length

Một HTTP/1.1 request có hai giá trị CL là 27 và 31. Có nên chọn 27 vì xuất hiện đầu tiên?

**Đáp án:** Không. Đó là framing mâu thuẫn; không được chọn tùy tiện.

### Bài 3 — giá trị giống nhau

CL xuất hiện hai lần với giá trị `27`. Mọi receiver có bắt buộc chấp nhận?

**Đáp án:** Không. Chuẩn cho phép **từ chối** hoặc chuẩn hóa khi các giá trị thập phân đều hợp lệ, giống nhau trong trường hợp được quy định; triển khai nghiêm ngặt có thể từ chối.

### Bài 4 — CL và TE

Client tự tạo message có cả `Content-Length` và `Transfer-Encoding: chunked`. Nó có hợp lệ theo yêu cầu sender không?

**Đáp án:** Không. Sender không được gửi cả hai field. Receiver H1 có quy tắc ưu tiên TE, nhưng nên xử lý ambiguity an toàn và không chuyển tiếp CL mâu thuẫn.

### Bài 5 — hexadecimal

Chunk-size là `A`. Receiver đọc bao nhiêu byte chunk-data?

**Đáp án:** **10 byte**, không phải 1 hoặc 16.

### Bài 6 — chunked bị ngắt

Response chunked đã gửi content `hello`, nhưng socket đóng trước last chunk 0. Đã hoàn chỉnh?

**Đáp án:** Không. Chưa thấy dấu kết thúc chunked hợp lệ.

### Bài 7 — GET close-delimited

Response `200 OK` thông thường không có CL/TE, server gửi vài byte rồi đóng. HTTP có chứng minh đủ mọi bản ghi ứng dụng không?

**Đáp án:** Không. EOF có thể kết thúc response theo close-delimited framing nhưng không chứng minh nghiệp vụ hoàn chỉnh.

### Bài 8 — request không độ dài

Request HTTP/1.1 kết thúc headers mà không có CL/TE. Body dài đến EOF?

**Đáp án:** Không. Body length mặc định của request là **0 byte**.

### Bài 9 — HEAD

Response HEAD có CL=28. Client phải đọc 28 byte JSON để biết HEAD xong?

**Đáp án:** Không. HEAD không có body; CL có thể mô tả GET tương ứng.

### Bài 10 — 304

`304 Not Modified` có CL=28 nhưng không gửi JSON. Có bị thiếu 28 byte?

**Đáp án:** Không. Response 304 không mang content; CL nếu được dùng đúng mô tả hypothetical `200`, không phải body hiện tại.

### Bài 11 — gateway H2→H1

Gateway có request HTTP/2 với stream data dài 180 byte và muốn chuyển thành HTTP/1.1. Có thể đồng thời gửi `Content-Length: 180` và `Transfer-Encoding: chunked` không?

**Đáp án:** Không. Gateway phải chọn **một cách framing H1 hợp lệ**, bảo đảm content bytes và metadata nhất quán.

### Bài 12 — nén

JSON gốc 500 byte, gzip còn 180 byte. Khi body đang truyền content gzip, CL (nếu áp dụng) bằng bao nhiêu?

**Đáp án:** **180 byte**, không phải 500.

### Bài 13 — parser khác nhau

Front proxy nghĩ request kết thúc ở A, origin nghĩ kết thúc ở B. Lỗi có thể ảnh hưởng gì ngoài JSON parsing?

**Đáp án:** Ranh giới request lệch, response có thể ghép nhầm, authorization/routing/cache có thể bị tác động và connection reuse trở nên không an toàn.

### Bài 14 — status và transport

Client thấy `HTTP 200 OK` rồi body thiếu byte theo CL. Có thể lưu cache như representation hoàn chỉnh?

**Đáp án:** Không. Status đến trước body; framing xác định content chưa đủ.

### Bài 15 — POST timeout

Client tạo đơn bằng POST, timeout trước khi nhận response. Có thể retry ngay với idempotency key mới?

**Đáp án:** Không nên. Server có thể đã tạo đơn; cần tra cứu trạng thái hoặc dùng idempotency key đã được server hỗ trợ với cùng phạm vi request.

### Bài 16 — input quá lớn

CL chứa hàng nghìn chữ số và parser chuyển thẳng sang kiểu nguyên nhỏ. Nguy cơ là gì?

**Đáp án:** Overflow, xử lý length sai và cấp phát tài nguyên bất hợp lý; cần parse/validate theo grammar, giới hạn kích thước và từ chối input không phù hợp.

### Bài 17 — TLS reset

Client bị reset kết nối trong lúc nhận body, chưa thấy last chunk. Có được tự coi là một response chunked hoàn chỉnh vì connection không còn hoạt động?

**Đáp án:** Không. Reset/EOF không thay last chunk; báo lỗi transmission/framing.

### Bài 18 — kiểm thử an toàn

Đội phát triển muốn biết proxy có xử lý TE/CL đồng nhất với origin không. Có nên phát malformed requests vào production ngay?

**Đáp án:** Không. Dùng môi trường riêng được cấp quyền, test harness có kịch bản, log theo hop và thực hiện remediation/monitoring trước khi triển khai rộng.

## 32. Checklist phát triển và vận hành

1. **Framing ingress:** có dùng HTTP parser chuẩn, cập nhật và tuân thủ HTTP version không?
2. **TE/CL:** sender không phát cả hai; receiver xử lý input xung đột an toàn?
3. **CL duplicate:** các giá trị lặp mâu thuẫn bị từ chối; nếu chuẩn hóa giá trị giống nhau thì đồng nhất ở mọi hop?
4. **Grammar:** có kiểm tra chữ số thập phân, giới hạn integer và field syntax, không parse số kiểu dễ dãi?
5. **Chunked:** đọc size hex, đúng N bytes, CRLF, last chunk và trailers hợp lệ?
6. **No-body exceptions:** HEAD, 1xx, 204, 304 và CONNECT 2xx có được ưu tiên trước CL/TE?
7. **205:** zero-length response được phân định đúng, không gửi content?
8. **H2/H3:** không sao chép Transfer-Encoding; Content-Length khi có được kiểm tra nhất quán?
9. **Version downgrade:** gateway tạo framing hợp lệ cho hop H1, không giữ header cũ sau reframe?
10. **Body transformation:** content coding, multipart và serialization đã tính đúng bytes cuối?
11. **Incomplete body:** thiếu CL bytes, thiếu last chunk, stream reset được báo lỗi?
12. **Timeout:** không coi timeout là ranh giới body; phân biệt HTTP status và transport errors?
13. **Connection pool:** connection lỗi parsing không được tái sử dụng hoặc ghép sai response?
14. **Resource limits:** giới hạn body/chunk/trailer/header size, tốc độ và memory ở ingress?
15. **Application layer:** JSON/schema/authorization được xử lý sau HTTP framing, không thay thế framing validation?
16. **Cache/redirect:** response `304` không body; mỗi redirect response có framing riêng?
17. **Retry:** POST/PUT side effects và trạng thái commit chưa xác định được xử lý theo idempotency contract?
18. **Observability:** có request IDs, version/hop, actual byte counts, error classes và connection status?
19. **Privacy:** không log token, cookie hoặc nội dung khách hàng ngoài phạm vi được phép?
20. **Test strategy:** kiểm thử malformed/framing discrepancy trên môi trường riêng, không dùng production làm phòng thí nghiệm?

**Điểm cần ghi nhớ:** **xung đột thông tin độ dài không chỉ làm body JSON bị lỗi**; nó có thể khiến proxy và origin xác định **hai ranh giới request khác nhau**, gây desynchronization và rủi ro bảo mật. Với HTTP/1.1, `Content-Length` phải là số byte hợp lệ, chunked phải có kết thúc đúng, sender không được gửi đồng thời CL và TE, và những ngoại lệ như HEAD/204/304 phải được xử lý trước quy tắc body length thông thường. HTTP/2 và HTTP/3 có stream framing riêng nhưng **chuyển phiên bản vẫn phải kiểm tra tính nhất quán**. Hãy dùng HTTP stack chuẩn, từ chối input mơ hồ, reframe đúng khi qua gateway, xử lý incomplete body an toàn và kiểm chứng kết quả nghiệp vụ trước khi retry.
