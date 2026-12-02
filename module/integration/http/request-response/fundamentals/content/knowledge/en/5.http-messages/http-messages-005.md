# Dòng kết thúc CRLF và vai trò của việc phân định thông điệp HTTP

Khi xem một request HTTP/1.1, ta thường thấy các dòng `GET / HTTP/1.1`, `Host: example.test`, một dòng trống và đôi khi có JSON ở dưới. Dòng trống trông có vẻ đơn giản, nhưng máy nhận phải xử lý nó theo **byte** để phân biệt phần thông tin điều khiển, các trường HTTP và dữ liệu ứng dụng. Ký hiệu cốt lõi là **CRLF**: cặp byte dùng để kết thúc các dòng cú pháp trong HTTP/1.1.

**CRLF giải quyết việc phân định các dòng và kết thúc phần header; nó không tự giải quyết việc phân định toàn bộ message khi message có body.** Để biết body kết thúc ở đâu, client, server và proxy còn phải dựa vào method, status code và quy tắc framing như `Content-Length`, `Transfer-Encoding: chunked` hoặc đóng kết nối.

Việc hiểu chính xác ranh giới này rất thiết thực khi debug giao tiếp client–server: request nhầm URL/method, status code bất ngờ, cache/redirect, content negotiation, API bị treo hoặc body bị cắt. Bài tập trung vào dạng thông điệp **HTTP/1.1**; HTTP/2 và HTTP/3 dùng framing khác.

## 1. CRLF là gì?

**CRLF = Carriage Return + Line Feed**, gồm hai byte liên tiếp:

| Ký hiệu | Tên đầy đủ | Giá trị thập lục phân | Giá trị thập phân | Escape thường gặp |
| --- | --- | --- | --- | --- |
| CR | Carriage Return | `0D` | `13` | `\r` |
| LF | Line Feed | `0A` | `10` | `\n` |
| CRLF | CR theo sau bởi LF | `0D 0A` | Hai byte | `\r\n` |

Khi ta viết `\r\n` trong tài liệu hoặc source code, đây là **cách ký hiệu** hai byte. Luồng HTTP/1.1 trên mạng có byte `0x0D` rồi `0x0A`, không chứa bốn ký tự nhìn thấy là dấu `\`, `r`, dấu `\`, `n`.

Ví dụ, dòng hiển thị:

```http
GET /health HTTP/1.1
```

Khi kết thúc đúng chuẩn HTTP/1.1, phần byte ở cuối dòng là:

```text
GET /health HTTP/1.1\r\n
                    ^^^^
                    CR LF (0D 0A)
```

Markdown hoặc terminal có thể hiển thị xuống dòng cho cả LF và CRLF nên **nhìn text bằng mắt không đủ để xác nhận byte thực tế**. Muốn xác nhận phải xem dữ liệu ở tầng byte hoặc trace phù hợp.

## 2. CRLF xuất hiện ở đâu trong cấu trúc HTTP/1.1?

Một HTTP/1.1 message được tuần tự hóa theo dạng khái quát:

```text
START-LINE\r\n
Header-Name: value\r\n
Another-Header: value\r\n
\r\n
[MESSAGE BODY nếu có]
```

Những đoạn trong dấu ngoặc vuông chỉ là chú giải, không phải nội dung giao thức. Các thành phần liên hệ với nhau như sau:

| Thành phần | Ranh giới kết thúc | Vai trò |
| --- | --- | --- |
| **Start-line** | `CRLF` thứ nhất sau dòng đầu | Nêu method và request target của request, hoặc status code của response |
| **Mỗi field line** | `CRLF` kết thúc dòng field | Phân chia các HTTP fields trong phần header |
| **Header section** | **Một dòng trống**, tức `CRLF` sau field cuối hoặc ngay sau start-line nếu không có field | Báo cho parser chuyển từ chế độ đọc header sang xác định body |
| **Message body** | Theo **message framing** | Chứa các byte dữ liệu tùy chọn, có thể bao gồm cả `CRLF` |
| **Toàn bộ message** | Sau byte cuối body được xác định đúng, hoặc ngay cuối header khi body không có | Giúp bên nhận biết có thể bắt đầu phân tích message kế tiếp |

Ngữ pháp rút gọn từ mô hình HTTP/1.1 (tham chiếu RFC 9112):

```abnf
HTTP-message = start-line CRLF
               *( field-line CRLF )
               CRLF
               [ message-body ]

start-line   = request-line / status-line
request-line = method SP request-target SP HTTP-version
status-line  = HTTP-version SP status-code SP [ reason-phrase ]
```

`SP` là dấu cách đơn (byte `20` hệ 16), `*` nghĩa là lặp 0 hoặc nhiều lần theo cú pháp ABNF. Không coi `CRLF` là một field hay một ký tự “kết thúc file”; nó là **dấu phân cách dòng** ở các vị trí được giao thức quy định.

```mermaid
flowchart TD
    A["Nhận byte HTTP/1.1"] --> B["Đọc start-line đến CRLF"]
    B --> C["Đọc field line đến CRLF"]
    C --> D{"Dòng vừa đọc rỗng?"}
    D -->|Không| C
    D -->|Có| E["Header section kết thúc"]
    E --> F["Xác định body bằng method, status, framing"]
    F --> G{"Có body?"}
    G -->|Không| H["Message hoàn tất"]
    G -->|Có| I["Đọc đúng byte/chunk hoặc đến khi đóng kết nối"]
    I --> H
```

## 3. Dòng trống: điểm kết thúc header section

Giả sử client gửi request `GET` không có body:

```http
GET /products?category=book HTTP/1.1
Host: shop.example.test
Accept: application/json

```

Đây là dạng ký hiệu cùng nội dung ở mức byte:

```text
GET /products?category=book HTTP/1.1\r\n
Host: shop.example.test\r\n
Accept: application/json\r\n
\r\n
```

Từng mốc có ý nghĩa riêng:

1. `CRLF` sau `HTTP/1.1` kết thúc **request line**, không phải toàn bộ request.
2. `CRLF` sau `Host: ...` kết thúc **field line** thứ nhất.
3. `CRLF` sau `Accept: ...` kết thúc **field line** thứ hai.
4. `CRLF` **đứng riêng một dòng** báo **không còn field line nào**. Từ đây parser áp dụng quy tắc body.
5. Do đây là request không có `Transfer-Encoding` và không có `Content-Length`, độ dài message body được xác định là **0 byte**; request kết thúc ngay sau dòng trống.

Sau field cuối, ta thường nhìn thấy chuỗi:

```text
Accept: application/json\r\n\r\n
                        └───┘└───┘
                        hết   dòng trống
                        field kết thúc header
```

Trong thực hành, người ta gọi `\r\n\r\n` là **header terminator**: một CRLF kết thúc field line cuối, một CRLF tạo dòng trống. Tuy nhiên, không nên xây parser chỉ bằng cách tìm chuỗi này ở mọi vị trí. Parser cần biết mình đang đọc **start-line, field line hay body**, và phải giới hạn kích thước/dạng dữ liệu nhận.

### 3.1. Dòng trống khác field có giá trị rỗng

Xét hai dòng ký hiệu:

```text
X-Trace: \r\n
\r\n
```

`X-Trace: ` là **một field line** vì có tên field và dấu `:`. Giá trị có thể rỗng. `\r\n` ở dòng sau không có tên field nên là **dòng trống kết thúc header section**. Việc cho phép giá trị rỗng hay không còn tùy định nghĩa từng field, nhưng về **vị trí cú pháp**, hai dòng khác nhau hoàn toàn.

### 3.2. Nếu header section không chứa field nào?

Một HTTP response có thể chỉ có status line và dòng trống:

```text
HTTP/1.1 204 No Content\r\n
\r\n
```

Sau `CRLF` của status line, `CRLF` kế tiếp trực tiếp kết thúc header section. Response `204` không mang message body, nên message cũng kết thúc tại đó.

Request HTTP/1.1 thông thường **không được bỏ trường `Host`**: client phải gửi `Host`, và server phải xử lý request thiếu, trùng hoặc sai `Host` theo quy tắc giao thức. Vì vậy không dùng một request trống field làm mẫu request HTTP/1.1 hợp lệ.

## 4. CRLF trong request và response: tương tự hình thức, khác phần điều khiển

CRLF kết thúc dòng ở cả hai loại message; riêng dòng bắt đầu có cú pháp khác nhau.

**Request:**

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Accept: application/json
Content-Type: application/json
Content-Length: 18

{"sku":"A1","q":1}
```

**Response:**

```http
HTTP/1.1 201 Created
Location: /v1/orders/42
Content-Type: application/json
Content-Length: 19

{"id":42,"ok":true}
```

| Vùng thông điệp | Request | Response |
| --- | --- | --- |
| Dòng đầu | `POST /v1/orders HTTP/1.1` — method, target, version | `HTTP/1.1 201 Created` — version, status, reason phrase |
| Dòng field | `Host`, `Accept`, `Content-Type`, `Content-Length` | `Location`, `Content-Type`, `Content-Length` |
| Dòng trống | Ngăn request fields với request body | Ngăn response fields với response body |
| Body | JSON đầu vào cho server | JSON kết quả server trả về |
| Cách biết body kết thúc | Đọc **18 byte** theo `Content-Length` | Đọc **19 byte** theo `Content-Length` |

JSON request `{"sku":"A1","q":1}` có đúng **18 byte ASCII**; JSON response `{"id":42,"ok":true}` có **19 byte ASCII**. Phần xuống dòng mà code block hiển thị sau JSON cuối cùng **không thuộc body** của ví dụ này.

**Hai cách phân định cùng xuất hiện:** Dấu `CRLF` tách **dòng cú pháp**; `Content-Length` xác định **số byte body**. Cả hai cùng cần thiết để một HTTP/1.1 parser đọc chính xác message trên luồng byte.

## 5. Vì sao CRLF không thể dùng để tìm điểm kết thúc body?

Body không nhất thiết là văn bản. Nó có thể là JSON, ảnh JPEG, tệp PDF, dữ liệu gzip hoặc chuỗi byte bất kỳ. Dù body là text, bản thân text cũng có thể chứa CRLF và dòng trống.

Xem một request có body text được ký hiệu theo byte:

```text
POST /notes HTTP/1.1\r\n
Host: api.example.test\r\n
Content-Type: text/plain\r\n
Content-Length: 14\r\n
\r\n
hello\r\n
\r\n
world
```

**Phần body** là `hello\r\n\r\nworld`, với độ dài:

| Đoạn body | Số byte |
| --- | ---: |
| `hello` | 5 |
| `\r\n` thứ nhất | 2 |
| `\r\n` thứ hai | 2 |
| `world` | 5 |
| **Tổng** | **14** |

Nếu parser tìm dòng trống sau header và **mặc định đó là dấu hết body**, nó sẽ đọc thiếu nội dung. Nếu parser tìm chuỗi `\r\n\r\n` tiếp theo để kết thúc body, nó cũng sẽ kết thúc nhầm ở giữa dữ liệu. Cả hai cách đều sai: ngay từ khi parser bước vào body, `CRLF` có thể đơn giản là **dữ liệu của body**.

### 5.1. Độ dài phải tính theo byte, không phải số ký tự

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 9

Xin chào
```

`Xin chào` có 8 ký tự nhìn thấy nhưng được mã hóa thành **9 byte UTF-8**: sáu ký tự ASCII `Xin ch` (6 byte), `à` (2 byte), `o` (1 byte). `Content-Length`, khi dùng làm độ dài body HTTP/1.1, đo theo byte của dữ liệu đã truyền, không phải theo số ký tự Unicode, dòng, phần tử JSON hoặc ký tự mà terminal hiển thị.

Khi content có `Content-Encoding: gzip`, body truyền đi chứa representation data đã mã hóa; độ dài tính theo **byte sau content coding**, không theo số ký tự hoặc kích thước sau khi giải nén.

## 6. Sau dòng trống, HTTP/1.1 xác định kết thúc message thế nào?

HTTP/1.1 là giao thức dùng luồng byte có thể truyền nhiều message tuần tự trên một kết nối. Vì vậy bên nhận phải áp dụng đúng quy tắc **message framing**, thay vì suy đoán từ dấu xuống dòng.

| Trường hợp | Body sau dòng trống được phân định ra sao? |
| --- | --- |
| Response cho request `HEAD` | **Không có body**, dù có thể có field độ dài mô tả response `GET` tương ứng |
| Response status `1xx`, `204`, `304` | **Không có body** |
| Response `2xx` thành công cho `CONNECT` | Chuyển sang **tunnel** sau header, không đọc tiếp như HTTP response body |
| Có `Transfer-Encoding` và transfer coding cuối là `chunked` | Đọc từng chunk; kết thúc khi đọc last-chunk, trailer và dòng trống cuối |
| Có `Content-Length` hợp lệ, được phép và không bị transfer coding chi phối | Đọc **chính xác N byte** |
| Request không có `Transfer-Encoding` và không có `Content-Length` | Độ dài body là **0 byte** |
| Response được phép có body nhưng không có cả hai field xác định độ dài | Đọc tới khi **kết nối đóng** (*close-delimited*) |

Bảng là lối đọc nhanh cho các trường hợp phổ biến; **thứ tự ưu tiên và tình huống không hợp lệ** phải được xử lý đầy đủ theo RFC 9112. Ví dụ, không được cho rằng cứ thấy `Content-Length` là chắc chắn có body: response cho `HEAD` hoặc `304` vẫn không mang body.

### 6.1. Với `Content-Length`: CRLF chỉ xác định điểm bắt đầu

Ví dụ:

```text
POST /echo HTTP/1.1\r\n
Host: api.example.test\r\n
Content-Type: text/plain\r\n
Content-Length: 5\r\n
\r\n
Hello
```

Sau khi tiêu thụ CRLF kết thúc header, parser biết có **5 byte** tiếp theo thuộc body. Nó đọc `Hello` và hoàn tất message. Nếu kết nối vẫn mở và sau đó có byte mới, những byte đó không thể tự động trở thành phần đuôi của body này.

Ngược lại, nếu kết nối đóng khi mới đọc 3 trong 5 byte, message **chưa hoàn chỉnh**. Bên nhận phải ghi nhận lỗi truyền tải/body không đầy đủ, không tự cắt ngắn `Content-Length` và coi `Hel` là body hợp lệ đầy đủ.

### 6.2. Với `Transfer-Encoding: chunked`: CRLF còn tham gia framing của chunk

HTTP/1.1 cho phép truyền message body dưới dạng các chunk; mỗi chunk thông thường có **dòng kích thước**, phần dữ liệu đúng độ dài đó và **CRLF kết thúc chunk data**. Last-chunk có kích thước `0`; sau đó có thể là trailer section, cuối cùng là dòng trống.

Ví dụ response (xuống dòng hiển thị đại diện cho CRLF trong wire format):

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

4
Wiki
5
pedia
0

```

Phần body đã mã hóa theo chunked có byte tương ứng:

```text
4\r\n
Wiki\r\n
5\r\n
pedia\r\n
0\r\n
\r\n
```

Ở đây:

1. `4` và `5` là số byte từng chunk được viết **theo hệ thập lục phân**.
2. CRLF sau số kích thước kết thúc **dòng khai báo chunk**, không phải kết thúc message.
3. CRLF sau `Wiki` hoặc `pedia` nằm trong **lớp framing chunked**, không trở thành ký tự của content ứng dụng.
4. `0\r\n` là last-chunk; `\r\n` cuối kết thúc trailer section rỗng.
5. Sau khi loại bỏ lớp chunked framing, content ứng dụng đúng là `Wikipedia`, dài **9 byte ASCII**.

Nếu có trailer fields, chúng nằm **sau last-chunk**:

```text
0\r\n
X-Checksum: demo\r\n
\r\n
```

`X-Checksum` chỉ là tên trường minh họa, **không phải tên một cơ chế checksum chuẩn**. Dòng trống cuối kết thúc trailer section. Không gửi thông tin cần để định tuyến, xác thực hay xử lý an toàn trước khi nhận body trong trailer, vì những thông tin đó có thể không sẵn có kịp thời hoặc không được các thành phần trung gian giữ lại.

**Cảnh báo cú pháp:** Bên gửi không được tạo cùng một HTTP/1.1 message vừa có `Transfer-Encoding` vừa có `Content-Length`. Trường hợp mâu thuẫn có thể khiến các proxy và origin server xác định ranh giới khác nhau, tạo rủi ro request smuggling. Bộ nhận phải áp dụng đúng quy tắc của RFC 9112, bao gồm các xử lý lỗi và điều kiện đóng kết nối cần thiết.

### 6.3. Với response close-delimited

Nếu response có thể mang body nhưng không có `Content-Length` hoặc `Transfer-Encoding`, cuối kết nối có thể phân định body:

```http
HTTP/1.1 200 OK
Connection: close
Content-Type: text/plain

done
```

Server truyền byte `done` rồi đóng kết nối. CRLF trước `done` vẫn chỉ là điểm kết thúc header. **Việc đóng kết nối** mới chấm dứt body. Cách này ít đáng tin hơn độ dài xác định vì bên nhận khó phân biệt server đóng kết nối có chủ ý với kết nối bị ngắt giữa chừng.

### 6.4. Không có body: dòng trống cũng là cuối message

Ví dụ:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

Với status `204`, response **không có body**. Một ví dụ khác là `304 Not Modified` trong cache validation: response có thể mang `ETag`, `Cache-Control` và các metadata phù hợp nhưng **không mang representation body**. Dòng trống kết thúc header cũng kết thúc message trong các trường hợp này.

Tương tự, response cho `HEAD` không có body; nếu có `Content-Length` hợp lệ, giá trị ấy có thể mô tả độ dài response `GET` tương ứng. Không được cố đọc thêm N byte của response `HEAD` sau dòng trống.

## 7. CRLF, kết nối duy trì và việc ghép hai thông điệp liên tiếp

Kết nối HTTP/1.1 thường có thể **duy trì** sau một giao dịch để truyền các request/response tiếp theo. TCP là **luồng byte**, không bảo đảm một lần đọc socket tương ứng với một dòng HTTP hay một message hoàn chỉnh. Một lần `recv` có thể nhận nửa dòng header; một lần khác có thể chứa phần còn lại của header, toàn bộ body và byte đầu của message kế tiếp.

Ví dụ dưới đây mô phỏng hai **request riêng** gửi trên cùng kết nối theo trình tự, không xen lẫn hướng phản hồi:

```text
POST /echo HTTP/1.1\r\n
Host: api.example.test\r\n
Content-Length: 5\r\n
\r\n
HelloGET /health HTTP/1.1\r\n
Host: api.example.test\r\n
\r\n
```

Trong chuỗi hiển thị, `Hello` là **5 byte body** của request thứ nhất. Ngay sau byte `o` là chữ `G` bắt đầu request line của request thứ hai, **không nhất thiết có CRLF chen giữa hai message**. Parser biết tách ở đâu vì request đầu có `Content-Length: 5` và đã đọc chính xác 5 byte.

Đó là lý do không thể viết parser kiểu “đọc một dòng trống là xong request, chờ CRLF tiếp theo mới đọc request mới”. Ranh giới message phải được tính theo ngữ nghĩa/framing, không theo cảm nhận về chuỗi ký tự.

### Một state machine đơn giản để hình dung

```text
START_LINE
  └─ gặp CRLF → HEADER_LINES
                    ├─ field line + CRLF → HEADER_LINES
                    └─ dòng trống CRLF → BODY_FRAMING
                                           ├─ no body → MESSAGE_DONE
                                           ├─ content-length → READ_N_BYTES → MESSAGE_DONE
                                           ├─ chunked → READ_CHUNKS_AND_TRAILERS → MESSAGE_DONE
                                           └─ close-delimited response → READ_UNTIL_CLOSE
MESSAGE_DONE
  └─ nếu còn byte hợp lệ trên kết nối → START_LINE của message kế tiếp
```

Đây là **mô hình tư duy**, không phải parser sản xuất đầy đủ: hiện thực thực tế cần giới hạn kích thước start-line/header, xử lý thông điệp sai cú pháp, giới hạn tài nguyên và các ngoại lệ RFC 9112.

## 8. Sai lệch CRLF có thể gây ra lỗi gì?

Các hệ thống HTTP thường đi qua nhiều thành phần: client → proxy/load balancer → gateway → server. Nếu những thành phần đó **không thống nhất về nơi kết thúc dòng, header hoặc body**, cùng một luồng byte có thể bị hiểu thành các message khác nhau.

| Sai lệch | Hệ quả có thể gặp | Hướng xử lý đúng |
| --- | --- | --- |
| Chỉ gửi LF (`0A`) thay vì CRLF | Parser nghiêm ngặt từ chối hoặc các thành phần diễn giải khác nhau | Bên gửi HTTP/1.1 **phải tạo CRLF**; không dựa vào dung sai của bên nhận |
| Header có dấu cách trước `:`, ví dụ `Host : example.test` | Request không hợp lệ, có thể bị từ chối `400` | Đặt tên field sát dấu `:`; kiểm tra cú pháp trước khi gửi |
| Thêm dòng bắt đầu bằng dấu cách để nối field (*obs-fold*) | Khác biệt cách parse header, nguy cơ sai metadata | Không tạo obs-fold; dùng header theo cú pháp hiện đại |
| Header terminator bị thiếu | Receiver tiếp tục đợi field line, treo hoặc báo message không đầy đủ | Gửi dòng trống `CRLF` chính xác sau field cuối |
| Coi CRLF bên trong body là dấu hết message | Body bị cắt; byte còn lại bị nhầm sang message sau | Chuyển sang chế độ đọc body và áp dụng framing |
| `Content-Length` không khớp số byte thật | Đọc thiếu/đọc quá, treo hoặc xử lý sai request kế tiếp | Tính byte sau mã hóa; báo lỗi khi stream thiếu |
| `Transfer-Encoding` và `Content-Length` đồng thời | Các hop có thể bất đồng về ranh giới message | Tuân thủ RFC 9112 và xử lý an toàn message mâu thuẫn |

### 8.1. LF đơn lẻ có được chấp nhận không?

RFC 9112 cho phép **một số bên nhận** xử lý riêng một byte `LF` như dấu kết thúc dòng trong khuôn khổ tính tương thích, đồng thời bỏ qua `CR` ngay trước nó. Nhưng đó là **sự khoan dung có giới hạn của bên nhận**; bên gửi phải tạo HTTP/1.1 với `CRLF` chuẩn. Không nên thiết kế hệ thống dựa vào giả định mọi proxy đều chấp nhận LF đơn lẻ.

### 8.2. CRLF injection và phân định sai thông điệp

Nếu ứng dụng lấy dữ liệu chưa kiểm soát từ người dùng rồi ghép thẳng thành **tên/giá trị header hoặc start-line**, các byte CRLF có thể bị lợi dụng để chèn thêm dòng field hoặc làm thay đổi cách hiểu ranh giới. Tương tự, parser khác nhau về độ dài body có thể tạo **request smuggling**.

Ở cấp ứng dụng, hãy dùng thư viện HTTP đáng tin cậy để tạo header/message, kiểm tra dữ liệu đưa vào các trường và tránh tự ghép chuỗi raw HTTP từ đầu vào không tin cậy. Ở cấp proxy/server, cần xác định ranh giới message thống nhất theo RFC 9112, giới hạn kích thước dòng/trường và xử lý request mâu thuẫn rõ ràng.

## 9. Phân biệt ranh giới HTTP/1.1 với HTTP/2, HTTP/3 và TLS

CRLF thuộc **cú pháp biểu diễn dòng của HTTP/1.1**, không phải ký hiệu phân định chung cho mọi phiên bản HTTP.

| Môi trường | Phần điều khiển/field được mang như thế nào? | CRLF có phải dấu phân định header HTTP? |
| --- | --- | --- |
| HTTP/1.1 | Start-line và field line dạng text, kết thúc bằng CRLF | **Có** |
| HTTP/2 | HEADERS frame với pseudo-header `:method`, `:path`, `:status`; DATA frame cho body | **Không**; framing của HTTP/2 xác định ranh giới |
| HTTP/3 | HEADERS/DATA frame trên QUIC stream, nén field bằng QPACK | **Không**; framing của HTTP/3 xác định ranh giới |
| HTTP/1.1 chạy qua HTTPS | Cùng cú pháp HTTP/1.1 nhưng byte được mã hóa dưới TLS | **Có trong dữ liệu HTTP sau giải mã**, không nhìn trực tiếp trong gói TLS |

HTTP/2 và HTTP/3 vẫn giữ ngữ nghĩa request–response: client gửi method, URI đích, fields và content tùy chọn; server trả status, fields và content tùy chọn. Các byte `CR` hoặc `LF` nếu có trong content HTTP/2/3 chỉ là dữ liệu của content, **không trở thành dấu kết thúc header ở cấp giao thức**.

Một số DevTools cho phép xem “headers” của HTTP/2 theo dạng các dòng dễ đọc. Đó thường là **cách trình bày của công cụ**; không có nghĩa trên dây thực sự truyền `GET /path HTTP/1.1\r\n`.

## 10. Thực hành quan sát và tự kiểm tra

Để quan sát một giao dịch HTTP/1.1 bằng `curl`:

```bash
curl --http1.1 -v -i https://example.org/
```

- `--http1.1`: yêu cầu sử dụng HTTP/1.1.
- `-v`: cho thấy thông tin request/response và tiến trình kết nối ở dạng log.
- `-i`: thêm response headers vào phần đầu kết quả.

Trên Windows PowerShell, có thể dùng `curl.exe` để gọi đúng chương trình curl. Với HTTPS, log mà `curl` hiển thị là dữ liệu được công cụ **giải mã và diễn giải**, không phải các dòng HTTP nằm nguyên dạng trên gói mạng đã mã hóa. Trace có thể chứa cookie, token và thông tin nhạy cảm nên phải lược bỏ trước khi chia sẻ.

Khi nhìn một message, hãy tự lần lượt trả lời: (1) start-line kết thúc ở CRLF nào, (2) những dòng nào là field, (3) CRLF nào tạo dòng trống kết thúc header, (4) method/status có cho phép body không, (5) quy tắc nào xác định byte cuối của body, và (6) khi nào an toàn để đọc message tiếp theo.

### Bài tập 1 — Xác định dòng trống

```text
GET /x HTTP/1.1\r\n
Host: example.test\r\n
Accept: text/plain\r\n
\r\n
```

**Hỏi:** `CRLF` nào đánh dấu kết thúc header section?

**Đáp án:** `CRLF` đứng một mình **sau dòng `Accept`**. CRLF ở cuối request line và các field chỉ kết thúc những dòng tương ứng.

### Bài tập 2 — Giá trị rỗng

```text
X-Flag: \r\n
\r\n
```

**Hỏi:** Có bao nhiêu dòng field và bao nhiêu dòng trống?

**Đáp án:** Một **field line** `X-Flag: ` có giá trị rỗng và một **dòng trống** kết thúc header. Hai dòng có vai trò khác nhau.

### Bài tập 3 — CRLF trong body

Một request body là `hello\r\n\r\nworld`, với `Content-Length: 14`.

**Hỏi:** Parser có thể dừng sau `hello\r\n\r\n` không?

**Đáp án:** Không. Body dài 14 byte, gồm `hello` (5) + hai CRLF (4) + `world` (5). Phải đọc hết 14 byte.

### Bài tập 4 — Chuỗi nối tiếp

```text
POST /x HTTP/1.1\r\n
Host: example.test\r\n
Content-Length: 3\r\n
\r\n
abcGET /y HTTP/1.1\r\n
Host: example.test\r\n
\r\n
```

**Hỏi:** Byte `G` sau `abc` thuộc message nào?

**Đáp án:** Byte `G` mở đầu request thứ hai vì request đầu có body đúng **3 byte**. Không cần thêm CRLF ở giữa body `abc` và request line kế tiếp.

### Bài tập 5 — Response không có content

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v7"

```

**Hỏi:** Client có cần chờ JSON sau dòng trống không?

**Đáp án:** Không. `304` không có response body; việc xác thực lại cache sử dụng metadata như `ETag` và biểu diễn đã lưu phù hợp.

### Bài tập 6 — Chunked và dữ liệu ứng dụng

Sau header `Transfer-Encoding: chunked`, byte body là:

```text
3\r\n
abc\r\n
0\r\n
\r\n
```

**Hỏi:** Content đưa cho ứng dụng gồm bao nhiêu byte?

**Đáp án:** **3 byte** `abc`. Các dòng kích thước, CRLF framing và last-chunk không phải content ứng dụng.

## Ghi nhớ

Trong HTTP/1.1, **CRLF (`0D 0A`) kết thúc start-line và từng field line**; một **dòng trống CRLF** kết thúc header section. Từ đó, **framing** quyết định có body hay không và body dài bao nhiêu: theo method/status, `Content-Length`, chunked hoặc đóng kết nối. Một body hoàn toàn có thể chứa CRLF, nên không được dựa vào dòng trống để tìm kết thúc toàn bộ message. Phân định chính xác giúp tránh lỗi đọc thiếu, đọc quá, nhầm response và sai lệch xử lý khi đi qua nhiều thành phần client–proxy–server.

### Tài liệu chuẩn

- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): cú pháp dòng, CRLF, whitespace, message framing, `Content-Length`, chunked và trailer.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): method, status, field và content.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): frame, header block và pseudo-header.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP messages trên QUIC.
