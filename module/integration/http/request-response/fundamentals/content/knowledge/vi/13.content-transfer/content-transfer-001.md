# Phân định độ dài thông điệp (message framing) và vì sao bên nhận cần biết điểm kết thúc

## 1. Bài toán gốc: làm sao biết một HTTP message đã kết thúc?

Giả sử ứng dụng Java gửi yêu cầu tạo đơn:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Content-Length: 27

{"sku":"P-42","quantity":2}
```

Server cần xác định **đâu là phần header**, **đâu là phần dữ liệu của request** và **byte cuối cùng của request nằm ở đâu**. Nếu đọc thiếu byte, server có thể parse JSON lỗi; nếu đọc quá số byte cho phép, dữ liệu thuộc request kế tiếp có thể bị hiểu nhầm là body của request hiện tại.

Đó chính là bài toán **message framing** — xác định ranh giới của một thông điệp trên kết nối truyền tải. Trong HTTP/1.1, message framing đặc biệt quan trọng vì **một kết nối TCP có thể mang nhiều HTTP message nối tiếp nhau**. Trong HTTP/2 và HTTP/3, giao thức tổ chức thông điệp thành các frame trên stream và dùng tín hiệu kết thúc stream để xác định ranh giới.

> **Phân định thông điệp không phải phân tích nội dung JSON.** Dấu `}` của JSON không thể là quy tắc chung để kết thúc HTTP body: body có thể là ảnh, tệp ZIP, văn bản nhiều dòng, dữ liệu nén hoặc một luồng sự kiện. Bên nhận phải biết ranh giới theo **giao thức HTTP**, không được đoán từ cú pháp payload.

Bài thuộc chương **Truyền nội dung** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Nó nối kiến thức URL, method, status code, header, body, phiên bản HTTP và kết nối với những vấn đề thực tế như streaming, cache, redirect và lỗi truyền tải.

### Sau bài này bạn cần làm được gì?

- Đọc một thông điệp HTTP/1.1 và tìm ranh giới **header → body → thông điệp kế tiếp**.
- Tính được độ dài body bằng **byte**, dùng `Content-Length` đúng nghĩa.
- Giải thích cách `Transfer-Encoding: chunked` báo điểm kết thúc, khác việc kết nối bị đóng.
- Nhận diện response **không có body theo ngữ nghĩa** như `HEAD`, `1xx`, `204`, `304` và tunnel sau `CONNECT 2xx`.
- Phân biệt ranh giới trong **HTTP/1.1** với **HTTP/2** và **HTTP/3**.
- Xác định hậu quả khi body thiếu byte, framing mơ hồ, timeout hoặc proxy hiểu sai độ dài.

## 2. Vì sao TCP không tự chỉ ra ranh giới HTTP request?

TCP cung cấp **luồng byte theo thứ tự**, không cung cấp thông điệp ứng dụng riêng biệt theo từng lần gọi `send()` hoặc `read()`. Bên gửi có thể viết 100 byte một lần, nhưng bên nhận có thể đọc được 40 byte rồi 60 byte; hoặc hai lần ghi của ứng dụng được nhận trong một lần đọc. Đây là tính chất bình thường của một byte stream.

Điều quan trọng: **TCP segment, lần gọi `read()` và HTTP message không phải cùng một đơn vị**.

```mermaid
flowchart TD
    A["Client tạo request A và request B"] --> B["Dữ liệu được đưa vào luồng TCP"]
    B --> C["Server đọc các byte theo từng đợt tùy mạng"]
    C --> D["HTTP parser tìm ranh giới A và B theo framing"]
    D --> E["Đưa đúng body của A đến handler A"]
    D --> F["Đưa đúng body của B đến handler B"]
```

| Khái niệm | Ranh giới đến từ đâu? | Không được suy ra |
|---|---|---|
| **TCP segment** | Cơ chế phân đoạn và truyền tải TCP | Một segment = một request |
| **Lần đọc socket** | Buffer có bao nhiêu byte sẵn ở thời điểm đọc | Đọc được một lần là đủ body |
| **HTTP/1.1 message** | Cú pháp thông điệp và quy tắc xác định body length | Dùng dấu kết thúc JSON để ngắt message |
| **HTTP/2/3 message** | Các frame và tín hiệu kết thúc stream theo phiên bản | Dùng TCP/QUIC packet làm điểm kết thúc request |

### Tại sao đóng kết nối sau mỗi message không phải lựa chọn mặc định?

HTTP/1.1 thường sử dụng **persistent connection**: một kết nối có thể phục vụ nhiều request và response. Đóng kết nối ngay sau mỗi response làm tăng chi phí thiết lập kết nối/TLS. Vì thế, HTTP cần quy tắc nhận ra **body đã hết** ngay cả khi kết nối vẫn còn mở.

Mô hình đơn giản:

```text
Kết nối TCP còn mở
   [HTTP response A: header | body A] [HTTP response B: header | body B]
                           ^ bên nhận phải biết điểm kết thúc A
```

Trong thực tế HTTP/1.1, các request/response trên kết nối có quy tắc tương ứng và không thể tùy tiện xem byte kế tiếp là một message mới khi message hiện tại chưa kết thúc.

## 3. HTTP/1.1: ranh giới phần header được xác định thế nào?

Một HTTP/1.1 request có dạng logic:

```text
request-line CRLF
header-field CRLF
header-field CRLF
...
CRLF
[message body nếu có]
```

Một HTTP/1.1 response có dạng tương tự, thay `request-line` bằng `status-line`:

```text
status-line CRLF
header-field CRLF
...
CRLF
[message body nếu có]
```

Ký hiệu **CRLF** là cặp byte `\r\n`, và **dòng trống CRLF** sau dòng header cuối cùng kết thúc **header section**. Tuy nhiên, **dòng trống chỉ xác định điểm bắt đầu body**, không tự xác định **body dài bao nhiêu**.

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 5

hello
```

Trong ví dụ này, hai quy tắc làm việc cùng nhau:

1. Dòng trống sau `Content-Length: 5` nói rằng header section đã hết.
2. Giá trị `5` nói rằng body chứa **chính xác 5 octet (byte)**: `hello`.

Việc body có xuống dòng, dấu ngoặc nhọn, dữ liệu nhị phân hoặc các ký tự trông giống header **không ảnh hưởng** tới ranh giới đã được framing xác lập.

### Một request không bắt buộc có body

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

Với HTTP/1.1, nếu request không thuộc trường hợp đặc biệt và **không có `Transfer-Encoding` hay `Content-Length`**, độ dài body của request là **0 byte**. Không phải “đọc cho đến khi kết nối đóng”. Điều này giúp server có thể nhận request tiếp theo trên cùng kết nối.

## 4. `Content-Length`: nói chính xác số octet của content

`Content-Length` là một trường HTTP có giá trị **số nguyên thập phân không âm**, thể hiện số byte của content theo ngữ nghĩa hiện hành. Trong HTTP/1.1 khi không bị một quy tắc ưu tiên khác chi phối, nó cho phép bên nhận biết **đọc đủ bao nhiêu byte** rồi dừng ở ranh giới message.

Ví dụ tạo đơn:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Content-Length: 27

{"sku":"P-42","quantity":2}
```

Body ASCII `{"sku":"P-42","quantity":2}` dài đúng **27 byte UTF-8**; vì tất cả ký tự đều ASCII, số byte bằng số ký tự trong ví dụ này.

| Trường hợp | Ý nghĩa |
|---|---|
| `Content-Length: 0` | Body có độ dài 0 byte khi áp dụng framing theo `Content-Length` |
| `Content-Length: 27` | Cần nhận đủ 27 byte content rồi mới kết thúc body |
| Header có `Content-Length` nhưng body thiếu byte | Message bị cắt cụt hoặc chưa hoàn tất; không được âm thầm xem là một message thành công |
| Body dài hơn trị số đã khai báo | Byte dư **không thuộc body đã khai báo**; có thể khiến parser hiểu sai message tiếp theo |
| Giá trị âm, không hợp lệ hoặc mâu thuẫn | Framing không hợp lệ, phải xử lý như lỗi giao thức thay vì đoán |

**Đừng tự gán `Content-Length` bằng số ký tự trong chuỗi**. Với UTF-8, một ký tự tiếng Việt có dấu có thể chiếm nhiều byte; chuỗi sau nén `gzip` lại có số byte khác chuỗi ban đầu.

Ví dụ khái niệm:

```text
Chuỗi ký tự: "á"           → 1 ký tự Unicode
Mã hóa UTF-8 của á         → 2 byte
Content-Length nếu body chỉ là á, không nén → 2
```

Trong ứng dụng Java hoặc JavaScript, **để HTTP client library tính framing** thường an toàn hơn tự viết trường độ dài bằng tay. Khi kiểm thử byte thật, phải xác định charset và content coding.

### `Content-Length` không phải độ dài header hay dung lượng trên mạng

Trường này **không** đếm request/status line hoặc header fields. Nó cũng không bao gồm chi phí của TCP/TLS, frame, chunk metadata và các overhead khác. Với body đã áp dụng `Content-Encoding: gzip`, `Content-Length` của message có giá trị phù hợp với **số byte content đã mã hóa** được truyền, không phải kích thước văn bản JSON sau giải nén.

## 5. Bên nhận xử lý `Content-Length` ra sao?

Giả sử server đã parse header và xác định body length là 27:

```mermaid
flowchart TD
    A["Nhận và parse HTTP/1.1 headers"] --> B["Xác định framing: Content-Length = 27"]
    B --> C["Đếm số byte content đã nhận"]
    C --> D{"Đã nhận đủ 27 byte?"}
    D -- "Chưa" --> E["Tiếp tục đọc hoặc chờ theo timeout"]
    E --> C
    D -- "Đủ" --> F["Chuyển đúng 27 byte cho bộ xử lý body"]
    F --> G["Byte tiếp theo thuộc message kế tiếp nếu có"]
```

Khi thư viện HTTP trả dữ liệu cho ứng dụng, phần đếm byte này thường được xử lý bởi HTTP parser; code controller chỉ nhận body hoặc luồng body đã được phân định.

**Các trường hợp lỗi quan trọng:**

- **EOF khi còn thiếu byte:** kết nối đóng trước khi đọc đủ độ dài khai báo → nội dung chưa hoàn chỉnh.
- **Timeout khi đang đợi:** server chưa nhận đủ dữ liệu trong thời hạn cho phép → không được coi phần body thiếu là request hợp lệ.
- **Độ dài không phù hợp payload:** parser HTTP có thể nhận đủ số byte nhưng parser JSON báo lỗi, hoặc byte dư làm hỏng request kế tiếp.
- **Độ dài quá lớn:** cần giới hạn request body và kích thước buffer để tránh tiêu thụ tài nguyên quá mức.

Phải phân biệt **HTTP parsing** với **JSON parsing**: request có thể hợp lệ về framing nhưng JSON sai; hoặc JSON nhìn qua có vẻ đúng nhưng framing không hoàn chỉnh. Hai loại lỗi cần xử lý ở tầng tương ứng.

## 6. Chunked transfer coding: khi chưa biết trước tổng độ dài

Không phải lúc nào bên gửi cũng biết toàn bộ kích thước body trước khi bắt đầu truyền. Ví dụ server xuất dữ liệu theo từng phần hoặc client stream dữ liệu đang được tạo.

Trong **HTTP/1.1**, `Transfer-Encoding: chunked` cho phép chia content thành các chunk, mỗi chunk khai báo **kích thước của chính nó**. Chunk cuối có kích thước **0**, báo điểm kết thúc của dãy chunk; sau đó là phần trailer nếu có và dòng trống kết thúc.

Ví dụ body logic là `hello world`:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Transfer-Encoding: chunked

5
hello
6
 world
0

```

Để đọc đúng ví dụ trên:

1. `5` là số **hexadecimal** (cơ số 16), tương ứng 5 byte.
2. Đọc 5 byte `hello`, rồi CRLF kết thúc chunk data.
3. `6` nghĩa là chunk tiếp theo dài 6 byte: dấu cách và `world`.
4. `0` là **last-chunk marker**; sau nó là trailer section có thể rỗng và CRLF cuối cùng.
5. Content được khôi phục thành `hello world`, **không chứa các dòng `5`, `6`, `0` hoặc dấu CRLF của framing**.

### Cấu trúc chunked ở mức byte

```text
chunk-size [chunk-extensions] CRLF
chunk-data CRLF
chunk-size [chunk-extensions] CRLF
chunk-data CRLF
0 [chunk-extensions] CRLF
[trailer fields] CRLF
```

Chunk size được ghi ở **hệ thập lục phân**: ví dụ `A` tương ứng 10 byte, `10` tương ứng 16 byte. Không được hiểu chunk size là ký tự Unicode hoặc số phần tử JSON.

### Chunk không phải TCP packet

Một HTTP chunk có thể bị chia trên nhiều TCP segment; nhiều HTTP chunk cũng có thể xuất hiện trong một lần đọc socket. Bên nhận dựa trên **chunk syntax** để phân định, không dựa trên cách kernel trả từng buffer.

### Khi nào dùng chunked?

- Response được tạo dần và server chưa biết tổng kích thước content.
- Server muốn stream dữ liệu mà vẫn giữ connection alive.
- HTTP/1.1 cần một ranh giới body rõ ràng mà không phải đóng kết nối.

Một server **không bắt buộc** dùng chunked cho mọi response động; nếu biết trước độ dài, `Content-Length` có thể thích hợp. HTTP/2 và HTTP/3 **không sử dụng chunked transfer coding để framing**.

## 7. `Transfer-Encoding` khác `Content-Encoding` như thế nào?

Hai tên này rất dễ nhầm:

| Header | Tầng ý nghĩa | Ví dụ |
|---|---|---|
| **`Transfer-Encoding`** | Transfer coding dùng trong HTTP/1.1 để truyền và phân định message body | `Transfer-Encoding: chunked` |
| **`Content-Encoding`** | Content coding áp dụng cho representation trước khi được truyền | `Content-Encoding: gzip` |
| **`Content-Type`** | Media type của representation | `Content-Type: application/json` |
| **`Accept-Encoding`** | Những content coding client sẵn sàng nhận | `Accept-Encoding: gzip, br` |

Ví dụ một response có JSON được nén rồi truyền theo chunk:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked

[các chunk chứa byte gzip đã mã hóa, không phải JSON dễ đọc]
```

**Dòng body trong ngoặc vuông là ký hiệu giải thích**, không phải byte chunked hợp lệ để phát trực tiếp lên dây truyền. Trong một trace thật, sẽ có chunk-size, chunk-data, last chunk và trailer theo cú pháp ở mục trước.

Trình tự khái niệm ở phía nhận:

1. **Gỡ chunked transfer coding** để khôi phục content bytes.
2. **Giải mã `gzip`** theo `Content-Encoding` nếu client hỗ trợ.
3. **Parse JSON** theo `Content-Type` và schema API.

Nếu thiếu bước 1, parser JSON có thể thấy cả các dòng kích thước chunk. Nếu thiếu bước 2, parser JSON nhận byte nén không đọc được. Framing phải đúng **trước** khi ứng dụng diễn giải body.

## 8. Không gửi `Content-Length` và `Transfer-Encoding` mâu thuẫn

Một HTTP/1.1 sender **không được gửi đồng thời** `Content-Length` và `Transfer-Encoding` trong cùng message theo quy tắc tạo thông điệp hợp lệ.

Ví dụ cấu hình **không hợp lệ**:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Length: 27
Transfer-Encoding: chunked

[content]
```

Không phải vì `Content-Length` và `chunked` hoàn toàn không thể xuất hiện trên mạng mà được phép kết hợp: đây là một kiểu thông điệp **mơ hồ/nguy hiểm**. Trong quy tắc xử lý HTTP/1.1, khi cả hai xuất hiện, `Transfer-Encoding` có độ ưu tiên framing; server có thể từ chối request, và proxy chuyển tiếp phải tránh giữ giá trị `Content-Length` gây mâu thuẫn.

**Khuyến nghị ở mức triển khai:** từ chối input framing mơ hồ, dùng HTTP parser chuẩn đã cập nhật, bảo đảm proxy và origin hiểu thống nhất, và không “sửa đại” header theo cách khiến hai tầng diễn giải khác nhau.

### Duplicate hoặc malformed Content-Length

Nếu có nhiều trường `Content-Length` **khác nhau**, hoặc giá trị không phải số nguyên không âm hợp lệ, bên nhận không được đoán một giá trị tùy ý. Chuẩn HTTP/1.1 có quy tắc hẹp cho các giá trị lặp **giống hệt nhau** khi có thể chuẩn hóa, nhưng triển khai có thể từ chối để an toàn. Những giá trị khác nhau là framing không hợp lệ.

Lý do bảo mật sẽ được giải thích trong mục về request smuggling; điều cốt lõi là **không để hai thành phần trên một tuyến request đưa ra hai cách hiểu khác nhau về điểm kết thúc message**.

## 9. Đóng kết nối: ranh giới cuối cùng của một số response HTTP/1.1

HTTP/1.1 còn một cơ chế xác định message body length cho **response**: trong một số trường hợp không có `Transfer-Encoding` hoặc `Content-Length` áp dụng, response body kéo dài **đến khi server đóng kết nối**.

Ví dụ khái niệm:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Connection: close

Nội dung trả về...
```

Với kiểu **close-delimited response**, EOF của kết nối là dấu kết thúc body. Điều này có mặt trái: nếu mạng bị đứt sớm, bên nhận có thể khó phân biệt “server cố ý kết thúc đúng lúc” với “truyền tải bị ngắt khi chưa đủ dữ liệu”.

So sánh:

| Cách framing | Bên nhận biết body kết thúc nhờ đâu? | Khi connection bị mất sớm? |
|---|---|---|
| `Content-Length` | Đã nhận đúng số byte khai báo | Thiếu byte → phát hiện thông điệp chưa đủ |
| `Transfer-Encoding: chunked` | Đã đọc chunk `0` và phần kết thúc chunked/trailers | Không thấy chunk cuối → phát hiện chunked chưa đủ |
| **Close-delimited response** | Kết nối đã đóng | Khó xác định liệu nội dung bị cắt cụt hay đã hết hợp lệ |

**Request HTTP/1.1 không có Content-Length/Transfer-Encoding không được hiểu là body kéo dài đến EOF**. Quy tắc mặc định cho request không có các trường framing này là body length **0 byte**. Đây là khác biệt quan trọng giữa request và response.

Trong hệ thống mới, nếu biết độ dài, ưu tiên framing minh bạch thay vì phụ thuộc đóng kết nối khi không cần thiết. Điều này giúp phát hiện nội dung bị thiếu và tái sử dụng kết nối hiệu quả.

## 10. Thứ tự quyết định framing trong HTTP/1.1

Khi nhận một message, parser không đơn giản nhìn xem có `Content-Length` hay không; nó phải tuân thủ **thứ tự ưu tiên** theo loại request/response và các trường hiện diện.

### Sơ đồ quyết định khái quát

```mermaid
flowchart TD
    A["Đã đọc status/request line và header section"] --> B{"Response đặc biệt không có body?"}
    B -- "HEAD, 1xx, 204, 304" --> Z["Kết thúc ở dòng trống sau header"]
    B -- "Không" --> C{"Response 2xx cho CONNECT?"}
    C -- "Có" --> T["Kết thúc phần HTTP response; chuyển thành tunnel"]
    C -- "Không" --> D{"Có Transfer-Encoding?"}
    D -- "Có" --> E{"Chunked là coding cuối?"}
    E -- "Có" --> F["Đọc tới last chunk và trailer kết thúc"]
    E -- "Không: response" --> G["Response body đến lúc đóng kết nối"]
    E -- "Không: request" --> H["Framing request không hợp lệ"]
    D -- "Không" --> I{"Content-Length hợp lệ?"}
    I -- "Có" --> J["Đọc đúng N byte"]
    I -- "Không: request không có field" --> K["Request body = 0 byte"]
    I -- "Không: response không có field" --> L["Response body đến lúc đóng kết nối"]
    I -- "Malformed / mâu thuẫn" --> M["Lỗi framing; từ chối / không tái sử dụng mơ hồ"]
```

Sơ đồ giản lược phần validation: `Transfer-Encoding` và `Content-Length` đồng thời xuất hiện là thông điệp không hợp lệ do sender tạo ra; receiver có quy tắc ưu tiên và có thể từ chối. Parser production phải tuân thủ chi tiết của chuẩn và triển khai HTTP stack đáng tin cậy, không dùng sơ đồ làm mã parser hoàn chỉnh.

### Bảng kiểm nhớ nhanh

| Điều kiện | Kết quả phân định |
|---|---|
| Response cho `HEAD` hoặc status `1xx`/`204`/`304` | Không có message body, kết thúc ngay sau header |
| Response thành công `2xx` cho `CONNECT` (HTTP/1.1 thông thường) | Chuyển sang tunnel sau header, không coi byte tiếp là HTTP response body |
| `Transfer-Encoding` với `chunked` là transfer coding cuối | Chunked định ranh giới |
| `Transfer-Encoding` không kết thúc bằng chunked, ở response | Đọc đến khi connection close |
| `Transfer-Encoding` không kết thúc bằng chunked, ở request | Message không hợp lệ về framing |
| Không có TE, có CL hợp lệ | Đọc đúng CL byte |
| Request không có cả TE và CL | Body length = 0 |
| Response thông thường không có cả TE và CL | Body close-delimited |
| CL sai/mâu thuẫn | Framing error, không đoán độ dài |

## 11. Các response đặc biệt: không có body dù header khiến bạn tưởng có

Một số response **không có body theo ngữ nghĩa HTTP**, dù người đọc nhìn thấy header mô tả representation.

### `HEAD`: hỏi về tài nguyên nhưng không lấy content

```http
HEAD /v1/products/P-42 HTTP/1.1
Host: api.shop.example

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 120
ETag: "p42-v8"

```

`HEAD` không mang response content. Nếu có `Content-Length`, con số đó có thể mô tả độ dài representation mà một request `GET` tương ứng **đã có thể trả**, chứ không có nghĩa server phải phát 120 byte sau dòng trống ở response HEAD. Header trong ví dụ chỉ minh họa khi server có thể xác định đúng độ dài tương ứng.

### `1xx`, `204` và `304`

- **`1xx Informational`:** response tạm thời, không có message body; sau đó có thể còn một response cuối. `101 Switching Protocols` có ngữ nghĩa chuyển giao thức, không phải một response JSON có content.
- **`204 No Content`:** thành công nhưng không có response content.
- **`304 Not Modified`:** chỉ ra có thể dùng lại selected representation đã cache khi điều kiện phù hợp; **không có response content**.

Ví dụ:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v8"
Cache-Control: private, max-age=30

```

Đừng đọc byte của response kế tiếp như body của `304`. Nếu `Content-Length` xuất hiện trong response `304`, nó chỉ được phép thể hiện độ dài của representation tương ứng theo điều kiện chuẩn quy định, **không phải số byte body sẽ theo sau**.

### `CONNECT 2xx`: ranh giới chuyển sang tunnel

Với cách dùng `CONNECT` truyền thống trên HTTP/1.1:

```http
CONNECT example.org:443 HTTP/1.1
Host: example.org:443

```

Khi proxy trả response `2xx`, các byte **sau header response** là dữ liệu của **tunnel** kết nối tới đích, không được diễn giải như HTTP response content thông thường. Quy tắc này khác các response như `200 OK` của request `GET`. HTTP/2 và HTTP/3 có cơ chế `CONNECT` theo stream riêng; không nên dùng luật chuyển socket HTTP/1.1 một cách máy móc cho mọi phiên bản.

### `205 Reset Content`

Ngoài các trường hợp tiêu biểu trên, `205 Reset Content` cũng có ngữ nghĩa **không được tạo content** theo chuẩn HTTP. Khi thiết kế client, đừng mặc định cứ thuộc nhóm `2xx` là parse JSON body.

## 12. Response, streaming và thời điểm ứng dụng biết đã nhận đủ

Một HTTP client có thể báo “đã nhận status và headers” **trước khi toàn bộ body được đọc xong**, đặc biệt với handler streaming. Phân biệt ba thời điểm:

1. **Đã nhận headers:** client biết status code, một số metadata và cách framing.
2. **Đang nhận body:** content có thể đến dần qua nhiều buffer/frame.
3. **Body/message hoàn tất:** client thấy đủ số byte, last chunk hoặc tín hiệu kết thúc stream hợp lệ tùy phiên bản.

Trong trình duyệt:

```javascript
const response = await fetch("/v1/products/P-42", {
  headers: { Accept: "application/json" }
});

if (!response.ok) {
  throw new Error("HTTP " + response.status);
}

// Việc có Response không đồng nghĩa body đã được đọc và parse xong.
const product = await response.json();
console.log(product.id);
```

Ở đây:

- `await fetch(...)` thường hoàn tất khi có response headers theo hành vi Fetch API.
- `await response.json()` đọc body và parse JSON; có thể thất bại nếu truyền tải bị ngắt, body rỗng hoặc không đúng định dạng.
- HTTP cache hoặc redirect có thể được browser xử lý ở tầng dưới, nên kết quả mà mã JavaScript thấy không nhất thiết ánh xạ 1–1 với từng message trên kết nối origin.

Với nội dung lớn hoặc sự kiện stream, ứng dụng có thể xử lý **từng phần dữ liệu**; tuy vậy nó vẫn phải biết khi nào stream kết thúc thành công hoặc bị hỏng, thay vì hiểu “nhận được ít nhất một chunk” là toàn bộ message đã đủ.

## 13. HTTP/2: frame và END_STREAM thay cho chunked

HTTP/2 **giữ ngữ nghĩa** của method, status, headers và content, nhưng thay cách truyền: mỗi stream mang các **frame** như `HEADERS`, `DATA` và có cờ `END_STREAM` để thể hiện phía gửi đã kết thúc stream.

Sơ đồ khái quát response HTTP/2:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: HEADERS :method=GET :path=/v1/products/P-42, END_STREAM
    S-->>C: HEADERS :status=200, content-type=application/json
    S-->>C: DATA frame: phần body thứ nhất
    S-->>C: DATA frame: phần body cuối + END_STREAM
    Note over C: Response trên stream đã kết thúc
```

Ở HTTP/2:

- Không có request line `GET ... HTTP/1.1` hoặc status line văn bản trên dây truyền; dùng pseudo-header như `:method`, `:path` và `:status`.
- **Mỗi DATA frame có độ dài do framing của HTTP/2 xác định**, nhưng một frame không bắt buộc là toàn bộ body.
- **`END_STREAM`** đánh dấu bên gửi không còn nội dung trên stream đó; nó có thể xuất hiện trên HEADERS hoặc DATA thích hợp.
- Có thể có **trailing HEADERS** cho trailers; cách kết thúc stream phải tuân thủ quy tắc HTTP/2.
- **Không sử dụng `Transfer-Encoding: chunked`** để phân định body. Một HTTP/2 message có thể có `Content-Length`, nhưng khi có nó phải nhất quán với tổng content data đã truyền theo quy định.

**Không nhầm END_STREAM với đóng TCP connection.** Một kết nối HTTP/2 có thể chứa nhiều stream cùng hoạt động; kết thúc stream A không làm đóng stream B.

### Framing khác flow control

HTTP/2 còn có cơ chế **flow control**. Flow control quyết định **được gửi thêm bao nhiêu dữ liệu khi bên nhận chưa sẵn sàng**, chứ không quyết định nội dung đã đủ hay chưa. Một stream có thể tạm dừng vì flow control dù chưa có END_STREAM.

## 14. HTTP/3: QUIC stream và tín hiệu kết thúc

HTTP/3 truyền ngữ nghĩa HTTP qua QUIC. QUIC dùng các stream độc lập hơn trong việc phục hồi mất gói, và HTTP/3 định nghĩa các frame như `HEADERS` và `DATA` trong **QUIC stream** của request/response.

Ở mức khái niệm:

```mermaid
flowchart LR
    A["HTTP/3 HEADERS frame"] --> B["HTTP/3 DATA frame(s)"]
    B --> C["Kết thúc QUIC stream theo quy tắc"]
    C --> D["Bên nhận xác định message hoàn tất"]
```

Những điểm cần nhớ:

1. **Không có `Transfer-Encoding: chunked`** như HTTP/1.1.
2. HTTP/3 frame cho biết giới hạn dữ liệu từng frame; kết thúc stream (QUIC stream FIN hoặc trạng thái hoàn tất phù hợp) cho biết không còn dữ liệu của message.
3. `Content-Length` có thể xuất hiện như metadata mô tả content length. Nếu có, phải nhất quán với lượng dữ liệu content được truyền theo quy tắc HTTP/3, không dùng nó để thay cho mọi giới hạn frame/stream.
4. Stream kết thúc bất thường do reset/lỗi không được tùy tiện xem là response content hoàn chỉnh.

**HTTP/3 dùng QUIC trên UDP và TLS 1.3 tích hợp; HTTPS không có nghĩa body là JSON hay tự đúng nghiệp vụ.** Framing chỉ giải quyết vấn đề byte thuộc message nào, còn `Content-Type`/schema mới giải quyết ý nghĩa của byte đó.

## 15. So sánh chính xác HTTP/1.1, HTTP/2 và HTTP/3

| Câu hỏi | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Tìm hết header bằng gì? | Dòng trống CRLF sau header section | Frame HEADERS và cờ/kích thước theo giao thức | Frame HEADERS theo HTTP/3 |
| Xác định body end bằng gì? | Quy tắc đặc biệt, Content-Length, chunked hoặc connection close | Kết thúc stream qua cờ END_STREAM; frame DATA có độ dài | Kết thúc QUIC request stream; HTTP/3 DATA frame có độ dài |
| Có `Transfer-Encoding: chunked`? | Có, trong những trường hợp hợp lệ | Không | Không |
| Có thể dùng `Content-Length`? | Có; dùng cho framing trong trường hợp thích hợp | Có, kiểm tra tính nhất quán | Có, kiểm tra tính nhất quán |
| Connection chứa nhiều lượt tương tác? | Có thể tái sử dụng tuần tự | Có thể multiplex nhiều stream | Có thể multiplex nhiều QUIC stream |
| Đóng connection có phải luôn là body end? | Chỉ với các close-delimited response hợp lệ | Không; stream có ranh giới riêng | Không; stream có ranh giới riêng |
| Dữ liệu bị ngắt giữa body | Phát hiện khi CL/chunk không đủ; close-delimited khó phân biệt | Stream reset/lỗi hoặc thiếu content theo framing | Stream reset/lỗi hoặc thiếu content theo framing |

Khác nhau về **framing** không làm thay đổi ngữ nghĩa `200 OK`, `201 Created`, `204 No Content`, `304 Not Modified`, `Content-Type` hay các hợp đồng API.

## 16. Framing, content negotiation và cache liên quan ra sao?

Message framing trả lời **“bao nhiêu byte thuộc message?”**. Một số cơ chế HTTP khác trả lời câu hỏi riêng:

| Cơ chế | Câu hỏi nó trả lời | Liên hệ với framing |
|---|---|---|
| **Content negotiation** | Client muốn nhận JSON, HTML, ngôn ngữ hay encoding nào? | Representation được chọn có thể có độ dài khác nhau |
| **`Content-Encoding: gzip`** | Content đang được nén bằng thuật toán nào? | Độ dài byte truyền khác sau giải nén |
| **Cache/ETag** | Có thể tái dùng representation đã lưu không? | Response `304` không mang body mới |
| **Redirect/Location** | Client nên gọi URI nào tiếp theo? | Một lượt redirect là response riêng, có thể dẫn đến request kế |
| **Range request** | Chỉ lấy một phần representation? | Phần content được truyền có kích thước khác toàn bộ tài nguyên |

### `304 Not Modified` không có body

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

Client/cache dùng lại representation đã lưu; không được ngồi đợi một JSON body mới sau dòng trống response `304`.

### Redirect thường là một response hoàn chỉnh rồi đến request khác

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api.shop.example/v2/products/P-42
Content-Length: 0

```

Response `307` ở ví dụ này có body dài 0 byte. Nếu client chọn theo redirect, nó phát **một request mới** tới URL trong `Location`, giữ method/body theo quy tắc của `307`. `304` dù cũng thuộc nhóm `3xx` **không phải redirect**.

### Range và multipart boundary là tầng khác

Với `Range`, response `206 Partial Content` có thể mang một dải byte hoặc nhiều phần theo `multipart/byteranges`. Boundary bên trong media type **phân tách các phần representation**, không thay thế framing của HTTP message. HTTP vẫn cần biết **message content kết thúc ở đâu** qua cơ chế của phiên bản giao thức.

## 17. Trailer fields: metadata cuối message, không phải dữ liệu JSON

Một HTTP/1.1 chunked message có thể có **trailer fields** sau last chunk:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked
Trailer: Example-Checksum

5
hello
0
Example-Checksum: abc123

```

Các dòng `Example-Checksum` là **minh họa một field extension**, không phải tiêu chuẩn checksum được mọi client công nhận. Tên field và ý nghĩa của trailer phải theo hợp đồng, và một số trường nhạy cảm cho framing/routing **không được đưa vào trailers**.

Đọc đúng:

1. Chunk data là `hello`.
2. Chunk `0` mở đầu phần kết thúc content.
3. Trailer field xuất hiện sau đó.
4. Dòng trống cuối hoàn tất chunked body.

Những trailer này không phải chuỗi `hello`, không nằm trong JSON payload và không được phép làm thay đổi độ dài body đã được quyết định bằng framing. Với HTTP/2/3, trailers có thể được truyền bằng phần HEADERS cuối stream theo quy tắc phiên bản.

### Không phải mọi proxy/client đều dùng trailers

Ứng dụng không nên giả định tất cả tầng trung gian đều giữ và xử lý mọi trailer extension. Với dữ liệu bắt buộc cho nghiệp vụ như ID đơn hoặc trạng thái giao dịch, nên đặt nó trong hợp đồng request/response rõ ràng thay vì dựa vào một trailer mà hạ tầng không hỗ trợ.

## 18. Request smuggling: khi proxy và server hiểu khác nhau về ranh giới

**HTTP request smuggling** là lớp rủi ro bảo mật liên quan đến **sự bất đồng về framing** giữa các thành phần: ví dụ proxy nghĩ request kết thúc ở một vị trí, còn origin server nghĩ ở vị trí khác. Byte dư có thể bị diễn giải sai là phần của request kế tiếp, dẫn đến nhầm lẫn ranh giới giữa người dùng hoặc request.

```mermaid
flowchart LR
    C["Client gửi thông điệp mơ hồ"] --> P["Front proxy"]
    P -->|"Cách hiểu ranh giới A"| O["Origin server"]
    O -->|"Cách hiểu ranh giới B khác A"| X["Nguy cơ lệch request/response"]
```

Các nguồn rủi ro gồm:

- Có đồng thời `Content-Length` và `Transfer-Encoding`.
- Nhiều giá trị `Content-Length` mâu thuẫn hoặc cú pháp không hợp lệ.
- Proxy và server khác nhau về cách xử lý header, whitespace và các giá trị bị chuẩn hóa.
- Chuyển đổi HTTP/2 ↔ HTTP/1.1 không thống nhất về content length hoặc thông điệp bị hỏng.
- Dùng parser tự viết chỉ tìm chuỗi `\r\n\r\n` rồi đoán body bằng dấu `}`.

**Nguyên tắc phòng ngừa:** dùng HTTP parser đã được kiểm thử và cập nhật; từ chối framing không rõ ràng; áp dụng giới hạn độ dài và timeout; cấu hình proxy/upstream nhất quán; không chuyển tiếp các header framing mâu thuẫn; kiểm thử đường chuyển giao phiên bản theo hướng an toàn.

Bài này không yêu cầu tạo payload khai thác; điều người học cần hiểu là **ranh giới message là một phần của tính đúng đắn và an toàn hệ thống**, không chỉ là chi tiết tối ưu truyền tải.

## 19. Khi content bị cắt cụt hoặc chưa hoàn tất: xử lý thế nào?

Ba tình huống dễ gặp:

### Tình huống A — khai báo 100 byte nhưng kết nối đóng sau 70 byte

Nếu response bình thường dùng `Content-Length: 100` mà chỉ nhận 70 byte, client **biết content chưa đủ**. Nó không nên parse như một representation hoàn chỉnh rồi lưu cache như response thành công.

### Tình huống B — chunked chưa thấy last chunk

Nếu server gửi vài chunk rồi kết nối ngắt trước chunk `0` và kết thúc trailer, client không nhận đủ **chunked message**. Dù đã thấy một phần body, framing chưa xác nhận hoàn tất.

### Tình huống C — close-delimited response bị ngắt bất ngờ

Nếu response chỉ được giới hạn bằng connection close, client có thể không thể phân biệt close hợp lệ với mất mạng giữa nội dung. Đây là lý do close-delimited framing khó xác minh đầy đủ và thường không phải lựa chọn tốt cho response quan trọng.

### HTTP status có thể đã đến, nhưng body vẫn lỗi

Client nhận `HTTP/1.1 200 OK` trước khi đọc hết body. Điều đó **không tự bảo đảm content hoàn chỉnh**. Nếu body bị cắt cụt:

- Thư viện có thể báo lỗi trong lúc đọc body; mã status ban đầu vẫn đã đến.
- Parser JSON có thể báo lỗi vì thiếu phần kết thúc.
- Việc lưu cache và hiển thị nội dung phải xét body có hoàn chỉnh hay không.
- Khi retry một request thay đổi trạng thái, phải phân biệt **response bị mất/cắt cụt** với **thao tác server chưa thực hiện**.

Với `GET`, gửi lại để đọc representation thường hợp lý theo tính idempotent và chính sách lỗi. Với `POST` tạo đơn hàng, một response bị cắt cụt **không chứng minh** server chưa tạo đơn: cần tra cứu trạng thái hoặc cơ chế idempotency thực sự do API hỗ trợ.

## 20. Những lớp dữ liệu không được nhầm làm message framing

| Lớp hay dấu phân cách | Thường xuất hiện ở đâu? | Vì sao không thay thế HTTP framing? |
|---|---|---|
| Dấu `}` của JSON | Nội dung body `application/json` | Body có thể là array, string, nhiều kiểu media hoặc dữ liệu nhị phân; JSON parser chạy sau framing |
| Chuỗi `\n` trong CSV | Dữ liệu văn bản | CSV có nhiều dòng; newline không phải HTTP message end |
| Boundary của `multipart/form-data` | Bên trong representation/form upload | Phân tách các phần form, không định ranh giới HTTP message tổng |
| Boundary của `multipart/byteranges` | Bên trong response 206 | Phân tách những range, không định message end |
| TCP segment hoặc lần `read()` | Tầng socket | Không bảo đảm tương ứng một chunk/message |
| HTTP/1.1 chunk size | Transfer coding | Là **một cách** framing HTTP/1.1, không phải format dữ liệu ứng dụng |
| HTTP/2 DATA frame | Tầng HTTP/2 | Frame có length riêng nhưng message vẫn cần END_STREAM |
| QUIC packet | Tầng transport HTTP/3 | Packet có thể chứa nhiều frame; message theo QUIC stream/HTTP/3 frame |
| SSE dòng trống | Bên trong `text/event-stream` | Tách một sự kiện SSE, **không phải kết thúc HTTP response** |

Ví dụ SSE có thể gửi nhiều event trên **một HTTP response kéo dài**:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache
Transfer-Encoding: chunked

[nội dung event-stream được chunked encode trên HTTP/1.1]
```

Dòng trong ngoặc vuông là sơ đồ minh họa, không phải cú pháp chunked đầy đủ. Nếu server dùng HTTP/2/3 để stream SSE, không có `Transfer-Encoding: chunked`; việc tách **event SSE** vẫn diễn ra bên trong DATA của HTTP stream.

## 21. Thực hành quan sát message framing bằng curl

Các ví dụ dưới đây dùng host `api.shop.example` (miền tài liệu giả định). Muốn chạy thật, cần đổi thành API test được phép dùng; đừng cố gửi các payload framing không hợp lệ lên hệ thống sản xuất.

### Xem response headers và lựa chọn phiên bản HTTP

```bash
curl --http1.1 -i 'https://api.shop.example/v1/products/P-42' \
  -H 'Accept: application/json'
```

`--http1.1` yêu cầu curl dùng HTTP/1.1 khi có thể; `-i` in status, headers và body. Hãy tìm `Content-Length`, `Transfer-Encoding`, hoặc xem hạ tầng có dùng close-delimited response không.

### Xem chi tiết request/response và kết nối

```bash
curl --http1.1 -v 'https://api.shop.example/v1/products/P-42'
```

`-v` hỗ trợ quan sát cách curl giao tiếp, nhưng output verbose **không đảm bảo hiển thị từng byte framing raw giống packet capture**; thư viện có thể tự giải mã transfer coding. Không chia sẻ log chứa token hoặc cookie thật.

### Gửi JSON và để thư viện tính độ dài

```bash
curl --http1.1 -i 'https://api.shop.example/v1/orders' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data '{"sku":"P-42","quantity":2}'
```

Với `--data`, curl dùng POST theo hành vi thông thường và tính framing khi gửi. Không tự thêm `Content-Length` bằng tay nếu không cần. Lời gọi tạo đơn có tác động nghiệp vụ; không thử trên production khi chưa hiểu quyền và tính idempotent.

### Nếu đã có quyền truy cập môi trường kiểm thử

Hãy so sánh:

1. Response nhỏ có `Content-Length` được phát ra như thế nào.
2. Response stream hoặc tạo dần có dùng chunked trên HTTP/1.1 không.
3. Dùng HTTP/2 nếu curl và server hỗ trợ: response còn `Transfer-Encoding: chunked` không?
4. Một `HEAD` có thể trả `Content-Length` nhưng **không có body**.
5. Khi một kết nối ngắt giữa body, thư viện báo lỗi như thế nào.

Một bài thực hành tốt có **test server do bạn kiểm soát** và log parser, thay vì gửi các bản tin framing mâu thuẫn vào mạng không được phép.

## 22. Java HttpClient: đừng quản lý ranh giới HTTP bằng tay

Java 11+ cung cấp `java.net.http.HttpClient`. Ví dụ:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class FramingClientDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.shop.example/v1/orders"))
            .timeout(Duration.ofSeconds(5))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                "{\"sku\":\"P-42\",\"quantity\":2}"))
            .build();

        // HTTP client tự quản lý request framing theo phiên bản thương lượng.
        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP version: " + response.version());
        System.out.println("Status: " + response.statusCode());
        System.out.println("Content-Type: " +
            response.headers().firstValue("Content-Type").orElse("(none)"));
        System.out.println("Body: " + response.body());
    }
}
```

**Không cố tự đặt `Content-Length` hoặc `Transfer-Encoding` khi dùng HttpClient thông thường.** Java HttpClient quản lý những restricted headers và cách truyền body theo cơ chế riêng của thư viện và phiên bản giao thức. Ứng dụng chỉ nên cung cấp payload, media type và xử lý kết quả theo hợp đồng.

`BodyHandlers.ofString()` nhận body rồi chuyển thành chuỗi; nếu body bị cắt cụt, lời gọi có thể lỗi trước khi chương trình nhận một chuỗi hoàn chỉnh. Với dữ liệu lớn, có thể cân nhắc handler streaming như `ofInputStream()`, nhưng code phải **đọc và đóng luồng đúng cách**, giới hạn tài nguyên và xử lý lỗi giữa chừng.

**Phân biệt lỗi HTTP với lỗi truyền tải:**

- Server trả `400` hoặc `500`: Java client thông thường nhận một `HttpResponse` có status đó.
- DNS/TLS/ngắt kết nối/truncation: client có thể nhận exception hoặc lỗi khi đọc body, chứ không có một status HTTP mới tự sinh ra.

Miền ví dụ không hoạt động; code minh họa kiến thức framing chứ không có dữ liệu thực để lấy về.

## 23. Những sai lầm thường gặp

| Nhận định hoặc cách làm sai | Vấn đề | Cách hiểu đúng |
|---|---|---|
| “Mỗi TCP packet là một request.” | TCP là byte stream. | HTTP parser phải dựa trên framing của phiên bản. |
| “Đọc được dấu `}` là kết thúc HTTP message.” | Body có thể không phải JSON. | Dùng `Content-Length`, chunked hoặc stream end hợp lệ. |
| “Dòng trống sau header cho biết luôn body dài bao nhiêu.” | Chỉ tách header khỏi body. | Cần quy tắc message body length. |
| “`Content-Length` là số ký tự Unicode.” | UTF-8 có ký tự nhiều byte. | Đếm octet của content được gửi. |
| “Chunk size là số thập phân.” | Chunk size HTTP/1.1 dùng hex. | `A` = 10 byte. |
| “Chunk tương đương TCP segment.” | TCP có thể chia/gộp bất kỳ. | Chunk là đơn vị transfer coding HTTP/1.1. |
| “HTTP/2 cũng dùng chunked.” | HTTP/2 có frame và END_STREAM. | Không gửi `Transfer-Encoding: chunked` ở H2/H3. |
| “Không có CL thì mọi request đọc đến EOF.” | Dễ nuốt byte của request kế. | HTTP/1.1 request không có TE/CL có body length 0. |
| “`HEAD 200` có CL thì phải đợi body.” | HEAD không có response content. | CL có thể mô tả GET tương ứng, không phải byte tiếp theo. |
| “`304` có body JSON mới.” | 304 là cache validation. | Dùng representation đã lưu. |
| “Nhận `200` nghĩa body chắc chắn đầy đủ.” | Body có thể bị cắt giữa chừng. | Phải đọc hết theo framing và kiểm tra lỗi. |
| “`Content-Type: application/json` xác định message end.” | Chỉ mô tả media type. | Framing độc lập với JSON parser. |
| “Đồng thời có CL và TE là bình thường.” | Mơ hồ; nguy cơ request smuggling. | Sender không được tạo, receiver cần xử lý an toàn. |
| “Connection close luôn chứng minh body không bị thiếu.” | Close-delimited có thể bị cắt mà khó phát hiện. | Dùng framing rõ ràng khi có thể. |

## 24. Bài tập tự kiểm tra và đáp án gợi ý

### Bài 1 — ranh giới header/body

Cho response:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 4

test
```

Hỏi dòng trống và con số `4` có nhiệm vụ gì?

**Đáp án:** dòng trống kết thúc header section; `4` chỉ số byte content; body đúng là 4 byte ASCII `test`.

### Bài 2 — UTF-8

Body chỉ chứa ký tự `á` được mã hóa UTF-8, không nén. `Content-Length` nên là 1 hay 2?

**Đáp án:** 2 byte, không phải 1 ký tự. Nếu có mã hóa/nén khác, phải tính độ dài byte cuối cùng được gửi làm content.

### Bài 3 — chunked

Một body chunked có chunk `A`, tiếp theo chunk `0` và trailer kết thúc hợp lệ. Tổng data bytes của các chunk trước last chunk là bao nhiêu?

**Đáp án:** 10 byte, vì `A` là số hex. Chunk `0` báo không còn chunk data; trailer nếu có không phải data content.

### Bài 4 — response HEAD

Server trả `HTTP/1.1 200 OK` cho request `HEAD` với `Content-Length: 150`. Client có nên đọc thêm 150 byte response body?

**Đáp án:** Không. HEAD response không có body; khi hợp lệ, CL mô tả kích thước representation của GET tương ứng.

### Bài 5 — request không có CL/TE

Một request HTTP/1.1 kết thúc header mà không có `Content-Length` hay `Transfer-Encoding`. Server phải chờ đóng kết nối để kết thúc request body?

**Đáp án:** Không. Độ dài body mặc định của request là 0 byte theo framing.

### Bài 6 — HTTP/2

Response HTTP/2 có ba DATA frame và frame cuối mang `END_STREAM`. Có cần một chunk `0` như HTTP/1.1 không?

**Đáp án:** Không. HTTP/2 dùng frame và tín hiệu kết thúc stream, không dùng chunked transfer coding.

### Bài 7 — body bị thiếu

Response `Content-Length: 100` nhưng client chỉ nhận 80 byte rồi kết nối bị ngắt. Có thể coi 80 byte là body hoàn chỉnh vì đã thấy `200 OK`?

**Đáp án:** Không. Body chưa đủ theo framing; `200` chỉ là status trong headers đã nhận, không bảo đảm truyền đủ content.

### Bài 8 — close-delimited

Response HTTP/1.1 không có CL/TE và kết thúc khi server đóng kết nối. Vì sao nó khó xác minh toàn vẹn?

**Đáp án:** Kết thúc thành công và ngắt mạng đột ngột đều có thể tạo EOF, khó phân biệt bằng framing đơn thuần.

### Bài 9 — mơ hồ qua proxy

Front proxy và origin server hiểu độ dài request khác nhau. Điều nguy hiểm là gì?

**Đáp án:** Ranh giới request có thể bị lệch, dẫn đến xử lý byte nhầm sang request khác và nguy cơ request smuggling. Cần parser chuẩn và từ chối framing mơ hồ.

### Bài 10 — 304 và cache

`304 Not Modified` có ETag hợp lệ nhưng không có body. Dữ liệu sản phẩm hiển thị đến từ đâu?

**Đáp án:** từ representation đã lưu trong cache tương ứng, được xác thực lại bởi response `304`.

### Bài 11 — SSE

Mỗi dòng trống phân cách một SSE event có đồng nghĩa toàn bộ HTTP response đã kết thúc?

**Đáp án:** Không. Một response `text/event-stream` có thể chứa nhiều SSE event và tồn tại lâu; HTTP framing quyết định stream kết thúc khi nào.

### Bài 12 — retry POST

Client gửi `POST` đặt hàng và nhận headers `201`, nhưng body JSON bị ngắt giữa chừng. Có nên gửi lại ngay `POST` với khóa mới?

**Đáp án:** Không. Tài nguyên đơn có thể đã tạo; cần dùng `Location`/ID nếu có, tra cứu trạng thái hoặc idempotency key được server hỗ trợ, tránh tạo đơn trùng.

## 25. Checklist khi phát triển hoặc điều tra lỗi content transfer

1. **Phiên bản HTTP:** đây là HTTP/1.1, HTTP/2 hay HTTP/3? Cơ chế framing tương ứng là gì?
2. **Loại thông điệp:** request hay response? Có rơi vào HEAD, 1xx, 204, 304 hoặc CONNECT 2xx không?
3. **Ranh giới headers:** parser đã đọc đúng hết header section chưa?
4. **Độ dài body:** HTTP/1.1 dùng Content-Length, chunked, connection close hay request body length 0?
5. **Tính hợp lệ:** có trường độ dài sai, trùng mâu thuẫn, TE/CL cùng xuất hiện, kích thước quá lớn không?
6. **Số byte thực nhận:** đã đọc đủ theo framing chưa, hay mất kết nối/timeout giữa body?
7. **Mã hóa:** phân biệt `Content-Type`, `Content-Encoding` với `Transfer-Encoding`; có đang tính byte trước/sau nén sai không?
8. **Streaming:** ứng dụng cần đọc body hoàn chỉnh hay xử lý từng phần với backpressure và giới hạn bộ nhớ?
9. **Proxy/gateway:** các chặng HTTP/1.1–2–3 có thống nhất ranh giới; có nguy cơ request smuggling khi chuyển phiên bản không?
10. **Header/status:** `204`/`304` có bị ép đọc body; `HEAD` có bị hiểu sai Content-Length không?
11. **Cache/redirect:** response đang xác thực cache, chuyển URL hay thực sự có representation mới?
12. **An toàn retry:** message chưa đủ hoặc client timeout có thể xảy ra **sau khi server đã thực thi nghiệp vụ**; có cơ chế chống trùng và tra cứu trạng thái không?

**Điểm cần ghi nhớ:** muốn client–server trao đổi HTTP đúng, bên nhận phải biết **message bắt đầu ở đâu, headers hết ở đâu và content kết thúc tại byte nào**. Trong HTTP/1.1, điều đó phụ thuộc các trường hợp đặc biệt, `Content-Length`, `Transfer-Encoding: chunked` hoặc đôi khi việc đóng kết nối; còn HTTP/2 và HTTP/3 dùng frame cùng tín hiệu kết thúc stream. Message framing đúng giúp đọc body không thiếu/không dư, tái sử dụng kết nối, phát hiện dữ liệu bị cắt cụt và ngăn các lớp trung gian hiểu lệch ranh giới. **Status `200` hay JSON có dấu `}` không thể thay thế quy tắc framing của HTTP.**
