# Phản hồi HTTP/1.1 kết thúc theo việc đóng kết nối

## 1. Bài toán: response không có độ dài thì client biết body kết thúc ở đâu?

Một HTTP client gửi yêu cầu lấy báo cáo:

```http
GET /v1/reports/R-42 HTTP/1.1
Host: api.shop.example
Accept: text/plain

```

Server trả response HTTP/1.1 minh họa:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Connection: close

Bao cao thang 11
Tong don: 25
```

Response này **không có `Content-Length` hoặc `Transfer-Encoding`**. Sau dòng trống kết thúc headers, client không có con số N để đếm và không có last chunk `0` để chờ. Với một **response thông thường thuộc trường hợp close-delimited** của HTTP/1.1, client tiếp tục nhận body **cho đến khi kết nối được đóng**.

Nếu server đóng kết nối sau hai dòng dữ liệu, client kết thúc việc đọc body ở đó. Nhưng một tình huống khác cũng có thể tạo cùng biểu hiện: server định gửi thêm 20 dòng, song tiến trình chết hoặc đường truyền bị ngắt trước khi gửi xong. **Đóng kết nối cho biết điểm kết thúc byte stream mà client quan sát được; tự nó không chứng minh nội dung nghiệp vụ đầy đủ.**

> **Trọng tâm:** close-delimited response là phản hồi HTTP/1.1 có độ dài body được xác định bởi **việc đóng kết nối**, khi không có framing khác áp dụng và không thuộc nhóm response đặc biệt không có content. Đây là cách framing có thật, nhưng kém khả năng phát hiện dữ liệu bị cắt cụt hơn `Content-Length` hoặc `Transfer-Encoding: chunked`.

Bài thuộc chương **Truyền nội dung**, trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Mục tiêu chung của module là hiểu hành trình request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; thực hành đọc thông điệp, cache, redirect, content negotiation và lỗi truyền tải theo đúng ngữ nghĩa.

### Kết quả cần đạt

Sau bài này, bạn có thể:

1. Nhận diện **HTTP/1.1 response close-delimited** khi đọc headers và trace.
2. Phân biệt **EOF của kết nối**, `Connection: close`, `Content-Length` và **last chunk**.
3. Nêu đúng thứ tự ưu tiên framing với response của `HEAD`, `1xx`, `204`, `304`, `CONNECT 2xx`, transfer coding và Content-Length.
4. Giải thích vì sao request không khai báo độ dài **không** được mặc định đọc đến EOF.
5. Biết khi nào không thể xác minh body bị cắt cụt chỉ bằng framing.
6. So sánh HTTP/1.1 với HTTP/2/3 và phân biệt lỗi socket với HTTP status.
7. Thực hành quan sát một close-delimited response trên localhost bằng Java và `curl`.

## 2. Vì sao HTTP/1.1 cần một quy tắc xác định ranh giới?

Trong HTTP/1.1, request line hoặc status line và các header fields được ngăn bởi **CRLF**, còn dòng trống CRLF kết thúc phần headers:

```text
status-line CRLF
header-field CRLF
header-field CRLF
...
CRLF
[response body nếu có]
```

**Dòng trống chỉ nói “headers đã hết”, không tự nói “body dài bao nhiêu”.** Sau đó client cần một quy tắc xác định body length.

TCP là **luồng byte theo thứ tự**. Một lần gọi `read()` có thể nhận nửa header, toàn body hoặc chỉ vài byte. Ranh giới TCP segment/lần đọc không khớp ranh giới HTTP response. Kết nối HTTP/1.1 còn có thể **tái sử dụng** cho nhiều lời gọi, do đó không thể tự suy rằng “không thấy byte trong một khoảng ngắn” nghĩa là đã xong message.

```mermaid
flowchart TD
    A["Client nhận byte qua TCP"] --> B["Đọc status line và headers tới CRLF CRLF"]
    B --> C["Áp dụng thứ tự ưu tiên HTTP/1.1 message framing"]
    C --> D{"Response phải không có content?"}
    D -- "Có" --> E["Kết thúc tại dòng trống sau headers"]
    D -- "Không" --> F{"Có quy tắc CL/chunked áp dụng?"}
    F -- "Có" --> G["Đọc đủ số byte hoặc last chunk"]
    F -- "Không: response close-delimited" --> H["Đọc tới khi connection đóng"]
    G --> I["Response hoàn tất theo framing"]
    H --> J["Response kết thúc theo EOF; kiểm tra độ đầy đủ ở tầng khác"]
```

**Trong HTTP/1.1, framing được quyết định ở tầng HTTP**, trước khi ứng dụng parse JSON, CSV, HTML hoặc tệp nhị phân. Dấu `}` cuối một JSON object, dấu xuống dòng của CSV hay boundary multipart **không được dùng thay thế** quy tắc framing của HTTP.

## 3. Ba cách phổ biến xác định độ dài response HTTP/1.1

| Cách framing | Tín hiệu kết thúc | Có thể tái sử dụng cùng connection sau body? | Có thể phát hiện thiếu byte từ framing? |
|---|---|---|---|
| **`Content-Length: N`** hợp lệ và áp dụng | Đọc đúng N byte content | **Có**, nếu connection và message đáp ứng các điều kiện khác | **Có**, nếu EOF đến khi chưa nhận đủ N byte |
| **`Transfer-Encoding: chunked`** hợp lệ | Đọc last chunk kích thước 0 và trailer section kết thúc | **Có**, nếu điều kiện cho phép | **Có**, nếu không nhận đủ chunk/last chunk |
| **Close-delimited response** | Connection đóng sau body | **Không** thể tái sử dụng chính connection đã đóng | **Không có cách xác minh đầy đủ chỉ từ framing**, vì EOF cũng có thể do sự cố |

Một response có thể được gửi theo **một trong các cách** tùy ngữ cảnh; không phải server “lựa chọn đại” giữa các cơ chế. Thứ tự ưu tiên của HTTP/1.1 và các trường hợp đặc biệt quyết định bên nhận diễn giải thế nào.

### Ví dụ 1: kích thước rõ ràng

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 5

hello
```

Body đúng 5 byte ASCII `hello`. Client **không chờ server đóng kết nối** mới biết body kết thúc.

### Ví dụ 2: chunked

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
hello
0

```

Client giải mã chunk `5`, nhận 5 byte `hello` và nhận last chunk `0`. **Chunk `0` chứ không phải EOF là dấu kết thúc thông điệp**.

### Ví dụ 3: đóng kết nối

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Connection: close

hello
```

Nếu không có `Content-Length` hoặc `Transfer-Encoding` áp dụng, client đọc tới EOF. **`Connection: close` thể hiện ý định đóng kết nối; tín hiệu thực tế hoàn tất body là kết nối đã đóng**, không phải giá trị header đơn lẻ.

## 4. Theo dõi một response close-delimited từ đầu tới cuối

Hãy quan sát chuỗi sự kiện sau trên một kết nối HTTP/1.1:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as HTTP/1.1 server
    C->>S: GET /v1/reports/R-42
    S-->>C: HTTP/1.1 200 OK + headers, không CL/TE
    Note over C: Headers kết thúc; body length chưa biết
    S-->>C: "Bao cao thang 11" + LF
    S-->>C: "Tong don: 25" + LF
    Note over C: Chưa có dấu kết thúc message
    S-->>C: Đóng kết nối sau khi gửi xong
    Note over C: EOF: response kết thúc theo close-delimited framing
```

Với loại response này, điều kiện để ứng dụng kết thúc đọc là **thấy EOF ở connection**. Tình huống server gửi chậm và tạm không có byte **không giống EOF**; client chỉ biết phải tiếp tục đợi hoặc áp dụng timeout/hủy.

### Thứ tự diễn giải đúng

1. Đã nhận **status line và header section** hợp lệ.
2. Kiểm tra response có thuộc trường hợp **không có body** không.
3. Kiểm tra có **`Transfer-Encoding`** hợp lệ và áp dụng không.
4. Nếu không, kiểm tra có **`Content-Length`** hợp lệ và áp dụng không.
5. Nếu là **response thông thường** và vẫn chưa có quy tắc độ dài rõ ràng, áp dụng **close-delimited**.
6. Đọc content bytes tới khi kết nối kết thúc; **không** tự đoán message end từ format dữ liệu.

Lưu ý: nếu response thiếu byte do sender/ngắt mạng, việc nhìn thấy EOF **không giúp client xác định số byte “đáng lẽ” còn thiếu** nếu không có thông tin kiểm chứng độc lập.

## 5. “Connection: close” và “body kết thúc nhờ close” không phải cùng một điều

Header:

```http
Connection: close
```

là tín hiệu về **quản lý kết nối**: sender thông báo kết nối sẽ không được giữ để dùng cho các message tiếp theo sau khi hoàn tất exchange. Nó **không phải một trường chỉ độ dài content**.

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 5
Connection: close

hello
```

Ở đây response **được phân định bằng `Content-Length: 5`**, dù connection cũng đóng sau đó. Nếu server gửi bốn byte `hell` rồi đóng, response **thiếu một byte** theo CL; không được lấy EOF để hợp thức hóa dữ liệu chưa đủ.

Ngược lại:

```http
HTTP/1.1 200 OK
Content-Type: text/plain

hello
```

Nếu đây là một response thông thường không có CL/TE, **connection close vẫn là dấu kết thúc theo framing**, ngay cả khi header `Connection: close` bị thiếu. Nhưng sender HTTP/1.1 cần quản lý/present kết nối hợp lệ; việc giữ kết nối mở mãi không cho phép client xác định response đã xong.

**Kết luận:**

- `Connection: close`: hướng dẫn lifecycle của connection.
- `Content-Length`: biết số octet của body khi quy tắc đó áp dụng.
- `Transfer-Encoding: chunked`: biết điểm kết thúc qua last chunk.
- **Close-delimited**: quy tắc độ dài dùng EOF **khi không có framing khác áp dụng**.

## 6. Đóng kết nối chính xác nghĩa là gì: EOF, TCP FIN, RST và TLS?

Đối với một kết nối TCP thông thường, việc phía gửi **đóng chiều gửi** một cách có trật tự có thể khiến phía nhận đọc được **EOF** sau khi toàn bộ byte đã được vận chuyển và tiêu thụ. Trong thực tế:

- **TCP FIN / đóng chiều gửi có trật tự:** phía nhận có thể đọc các byte trước FIN rồi nhận EOF. Đây là dấu hiệu close-delimited body kết thúc ở mức luồng byte.
- **TCP RST / lỗi kết nối:** có thể khiến thao tác đọc báo lỗi thay vì EOF bình thường; client phải xử lý đây là lỗi mạng, không tự coi như kết thúc dữ liệu hợp lệ.
- **Timeout:** client chưa thấy EOF trong deadline. Timeout không phải một dấu kết thúc body hợp lệ; phải xử lý failure/hủy.
- **HTTPS/TLS:** HTTP/1.1 chạy trên kênh TLS; lớp TLS có cơ chế kết thúc phiên như `close_notify`. Cách TLS kết thúc và lỗi truncation cần được HTTP/TLS stack xử lý, không được coi byte TLS ciphertext hoặc ngắt kết nối tùy ý là bằng chứng content đã hoàn chỉnh.

### EOF không mang theo “số byte đáng lẽ phải có”

Giả sử server định trả:

```text
Don O-501: paid
Don O-502: paid
Don O-503: pending
```

nhưng chỉ gửi hai dòng đầu rồi connection đóng. Nếu không có độ dài, checksum, cấu trúc nội dung hoàn chỉnh hoặc cam kết số bản ghi từ hợp đồng, HTTP framing **không thể tự suy ra còn thiếu dòng thứ ba**.

Một TCP FIN có thể xác nhận phía gửi đóng chiều gửi một cách có trật tự ở tầng transport, nhưng **không xác nhận chương trình server đã gửi đầy đủ báo cáo mà nghiệp vụ mong đợi**. Đừng đánh đồng “EOF hợp lệ ở transport” với “báo cáo đã đầy đủ”.

## 7. Vì sao close-delimited khiến connection không thể được tái sử dụng?

HTTP/1.1 có **persistent connections**: sau response A, client và server có thể trao đổi request B qua chính kết nối nếu không có điều kiện bắt buộc đóng.

Với `Content-Length`:

```text
TCP connection đang mở
[response A headers] [body A đúng N byte] [các byte của response kế tiếp nếu có]
                   ^ parser biết chính xác ranh giới A
```

Với close-delimited:

```text
TCP connection
[response A headers] [body A kéo dài tới EOF]
                                     ^ connection đóng: không thể dùng tiếp
```

Nếu sender gửi response A không CL/TE, giữ connection mở và bắt đầu response B, client không có cách xác định byte nào thuộc A và byte nào mở đầu B theo quy tắc close-delimited; byte của B sẽ bị diễn giải như tiếp nối body A. Vì thế **close-delimited body không tương thích với việc tiếp tục tái sử dụng cùng connection sau response đó**.

### So sánh chi phí

| Tiêu chí | Framing rõ ràng (CL/chunked) | Close-delimited |
|---|---|---|
| Bên nhận biết end khi kết nối vẫn mở? | Có | Không |
| Có thể dùng lại connection sau body? | Thường có, nếu các điều kiện khác phù hợp | Không |
| Chi phí kết nối tiếp theo | Có thể tránh thiết lập mới | Phải thiết lập/chọn connection khác |
| Phát hiện body thiếu do EOF? | CL/chunked có dấu kết thúc độc lập | Không thể biết chắc chỉ từ framing |
| Phù hợp streaming? | Chunked thường tốt hơn trong HTTP/1.1 | Có thể truyền từng phần nhưng phải đóng connection để kết thúc |

Không phải close-delimited lúc nào cũng “không hợp lệ”. Vấn đề là nó có **giới hạn thực tế**, đặc biệt khi client cần kiểm tra toàn vẹn dữ liệu hoặc hệ thống mong muốn giữ kết nối.

## 8. HTTP/1.0 và lịch sử kết thúc response bằng close

Trong nhiều mô hình HTTP/1.0 cổ điển, kết nối thường kết thúc sau một lượt request–response; vì vậy **đóng kết nối** trở thành tín hiệu tự nhiên cho response body end nếu không có độ dài khác.

HTTP/1.1 đặt trọng tâm lớn hơn vào **tái sử dụng kết nối** và có thêm cơ chế `Transfer-Encoding: chunked`, nên response close-delimited tuy vẫn được hỗ trợ nhưng thường **kém phù hợp hơn** với thiết kế API hiện đại.

| Điều muốn hiểu | Điểm cần nhớ |
|---|---|
| HTTP/1.0 thường đóng sau response | Là hành vi lịch sử/phổ biến, không phải câu khẳng định mọi HTTP/1.0 response đều không có CL |
| HTTP/1.1 thường giữ kết nối lâu | Là mặc định theo những điều kiện cho phép, không phải bảo đảm mọi connection sẽ được giữ |
| HTTP/1.1 có chunked | Có thể kết thúc một body chưa biết tổng kích thước mà không cần đóng connection |
| Server vẫn có thể gửi close-delimited ở HTTP/1.1 | Có, theo quy tắc framing của response |

**Không suy ra từ version duy nhất.** Cần xem **status/method, `Transfer-Encoding`, `Content-Length` và hành vi kết nối** của message cụ thể.

## 9. Thứ tự ưu tiên framing: không phải cứ thiếu Content-Length là đọc đến EOF

HTTP/1.1 có thứ tự quyết định message body length. Khi nhận một response, phải xét **các ngoại lệ trước khi xét EOF**.

```mermaid
flowchart TD
    A["Đọc xong status/method tương ứng và header section"] --> B{"Response cho HEAD hoặc status 1xx/204/304?"}
    B -- "Có" --> Z["Không có body: kết thúc ở header section"]
    B -- "Không" --> C{"Response 2xx của CONNECT?"}
    C -- "Có" --> T["Chuyển sang tunnel, không phải HTTP response body"]
    C -- "Không" --> D{"Có Transfer-Encoding?"}
    D -- "Có" --> E{"Transfer coding cuối là chunked?"}
    E -- "Có" --> F["Đọc chunked tới last chunk/trailers"]
    E -- "Không, là response" --> G["Close-delimited theo quy tắc"]
    D -- "Không" --> H{"Content-Length hợp lệ?"}
    H -- "Có" --> I["Đọc đúng N byte"]
    H -- "Không có field" --> J["Close-delimited response"]
    H -- "Sai hoặc mâu thuẫn" --> K["Framing error, không đoán EOF"]
```

Đây là sơ đồ **định hướng học tập**, không phải mã HTTP parser hoàn chỉnh. Với input mâu thuẫn (đặc biệt `Transfer-Encoding` và `Content-Length` cùng xuất hiện), triển khai phải tuân thủ quy tắc bảo mật/ưu tiên và có thể từ chối message thay vì đoán.

### Bảng các trường hợp quyết định

| Điều kiện | Cách hiểu message body |
|---|---|
| Response cho `HEAD` | **Không có body**, ngay cả khi có CL mô tả GET tương ứng |
| Response có status `1xx`, `204` hoặc `304` | **Không có body** |
| Response thành công `2xx` cho `CONNECT` thông thường ở H1 | Sau headers chuyển sang tunnel |
| `Transfer-Encoding` hợp lệ, coding cuối là `chunked` | Chunked framing |
| `Transfer-Encoding` hợp lệ, coding cuối **không** là `chunked`, và là response | Đến khi connection close |
| Không TE, có `Content-Length: N` hợp lệ | Đúng N byte |
| Response thông thường không TE và không CL | Đến khi connection close |
| CL sai hoặc nhiều CL mâu thuẫn | Framing error, không tự “sửa” bằng cách đọc đến EOF |

**Thứ tự này quan trọng:** việc không thấy CL trong response `204` hoặc `304` **không** có nghĩa nó là một close-delimited response. Hai status đó **không có body**, nên message kết thúc ngay sau headers.

## 10. Trường hợp đặc biệt 1: response của HEAD

`HEAD` yêu cầu metadata tương tự `GET` nhưng **không nhận response content**.

```http
HEAD /v1/products/P-42 HTTP/1.1
Host: api.shop.example

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 120
ETag: "p42-v9"

```

Ở đây client **không đọc tiếp 120 byte body**. `Content-Length: 120`, khi được dùng đúng chuẩn trên HEAD, chỉ mô tả độ dài content của một response `GET` tương ứng mà server có thể đã gửi.

Ngay cả nếu HEAD response không có `Content-Length` và không có `Transfer-Encoding`, nó vẫn **không chuyển sang close-delimited**: response kết thúc ngay sau header section.

**Bài học:** ranh giới phụ thuộc **method của request gốc** và response status, không chỉ dựa vào hai header length.

## 11. Trường hợp đặc biệt 2: 1xx, 204, 304 và 205

### `1xx Informational`

Response `1xx` cung cấp thông tin tạm; nó **không có message body**. Ví dụ `100 Continue` có thể xuất hiện trước response cuối. Không được đọc byte của response tiếp theo như body của `100`.

### `204 No Content`

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

`204` biểu thị thành công nhưng không có response content. Message kết thúc ở header section, **không** chờ EOF hoặc chunk `0`.

### `304 Not Modified`

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v9"
Cache-Control: private, max-age=30

```

`304` là phản hồi xác thực cache; nó không mang body mới. Cache có thể dùng lại representation đã lưu, không đợi server đóng connection để kết thúc “body `304`”.

### `205 Reset Content`

`205` cũng có ngữ nghĩa **không được tạo content**, nhưng cách biểu thị body length có các yêu cầu/biện pháp riêng và **không nên đánh đồng máy móc** với toàn bộ nhóm ngoại lệ framing `HEAD/1xx/204/304`. Khi tự triển khai server, hãy dùng framework gửi response không content theo đúng quy tắc; client không được mặc định mọi `2xx` đều có JSON body.

### Câu hỏi kiểm tra

Server trả `HTTP/1.1 304 Not Modified`, không có CL/TE và **giữ TCP connection mở**. Client có phải đợi connection đóng mới kết thúc response? **Không.** `304` kết thúc ở header section; đóng kết nối không tham gia quyết định độ dài body ở trường hợp này.

## 12. Trường hợp đặc biệt 3: CONNECT thành công chuyển sang tunnel

Với `CONNECT` truyền thống qua HTTP/1.1:

```http
CONNECT example.org:443 HTTP/1.1
Host: example.org:443

```

Nếu proxy chấp nhận và trả:

```http
HTTP/1.1 200 Connection Established

```

thì sau header section, kết nối chuyển sang **tunnel byte stream** giữa client và đích. Các byte kế tiếp **không phải HTTP response body close-delimited** theo logic response GET thông thường.

Trong trường hợp này server không được gửi các field framing `Content-Length`/`Transfer-Encoding` theo quy tắc của response CONNECT 2xx; client cũng không được tin chúng nếu xuất hiện.

**Đừng áp dụng máy móc luật HTTP/1.1 tunnel cho HTTP/2/3.** Những phiên bản đó có cơ chế CONNECT và stream framing tương ứng.

## 13. Transfer-Encoding tồn tại nhưng coding cuối không phải chunked

Một trường hợp ít gặp nhưng quan trọng về lý thuyết HTTP/1.1: response dùng `Transfer-Encoding` mà **coding cuối không phải `chunked`**.

Ví dụ khái niệm:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Transfer-Encoding: gzip
Connection: close

[byte content đã áp dụng transfer coding gzip]
```

**Dòng trong ngoặc vuông chỉ là mô tả**, không phải gzip bytes thật. Với một response HTTP/1.1 hợp lệ thuộc trường hợp transfer coding cuối không phải chunked, **body length được xác định bằng việc connection close**, vì không có last chunk để chỉ ra end.

Lưu ý:

- Ví dụ này là **minh họa quy tắc framing**, không phải lựa chọn thực tế phổ biến; tương thích với các HTTP client/proxy phải được xác minh.
- `Transfer-Encoding: gzip` là **transfer coding**, **khác** `Content-Encoding: gzip` (content coding cho representation).
- Request HTTP/1.1 có `Transfer-Encoding` nhưng coding cuối **không** phải chunked là trường hợp **không hợp lệ về framing**.
- HTTP/2 và HTTP/3 **không cho phép chunked transfer coding**, có stream framing riêng.

Không nên tạo response kiểu này chỉ vì muốn “nén dữ liệu”. Với API thông thường, dùng `Content-Encoding: gzip` khi thích hợp và để HTTP stack chọn CL hoặc chunked framing hợp lệ.

## 14. Request HTTP/1.1 không được mặc định kết thúc bằng đóng kết nối

Đây là điểm cần học thuộc vì dễ lẫn với quy tắc response.

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json

```

Trong HTTP/1.1, nếu request không có `Transfer-Encoding` và không có `Content-Length`, **request message body length được xác định bằng 0**. Server **không được** hiểu rằng client đang gửi body dài tùy ý cho đến khi client đóng connection.

Điều gì sẽ xảy ra nếu server tự đọc đến EOF?

1. Client có thể đang giữ connection để chờ response.
2. Server thì chờ client đóng connection.
3. Hai bên có thể **đứng chờ nhau** cho đến timeout.
4. Nếu có request kế tiếp trên cùng connection, parser có thể ăn nhầm byte của nó làm body request trước.

### Bảng đối chiếu

| Message HTTP/1.1 | Không có CL và TE, không thuộc ngoại lệ | Độ dài mặc định |
|---|---|---|
| **Request** | Có | **0 byte body** |
| **Response thông thường** | Có | **Tới khi connection close** |
| **Response HEAD/1xx/204/304** | Thuộc ngoại lệ | **0 byte body; kết thúc tại headers** |

Nếu cần gửi request body chưa biết trước độ dài trên HTTP/1.1, ứng dụng có thể dùng **chunked transfer coding** thông qua HTTP client library/hợp đồng được hỗ trợ, thay vì tự phát một request close-delimited.

## 15. Streaming: có thể gửi dần nhưng EOF vẫn là dấu kết thúc

Close-delimited response không bắt buộc server buffer toàn bộ content trước khi gửi. Nó có thể gửi từng phần rồi đóng kết nối:

```mermaid
sequenceDiagram
    participant S as Server
    participant P as HTTP/TCP/TLS/proxy
    participant C as Client
    S->>P: Headers 200, không CL/TE
    P->>C: Headers
    S->>P: Phần dữ liệu A
    P->>C: Content A
    S->>P: Phần dữ liệu B
    P->>C: Content B
    S->>P: Đóng chiều gửi/kết nối
    P->>C: EOF
    Note over C: Kết thúc close-delimited body
```

Tuy nhiên:

- Một lần `write()` hoặc `flush()` **không** bảo đảm client nhận đúng một buffer tương ứng ngay lúc đó.
- Proxy, compression, TLS và hệ điều hành có thể buffer hoặc gộp dữ liệu.
- Nếu client đợi toàn bộ body trước khi parse JSON, lợi ích streaming có thể giảm.
- Nếu server chỉ gửi một phần báo cáo rồi đóng, HTTP framing close-delimited **không tự nhận ra thiếu bản ghi**.

### SSE và response sống lâu

Server-Sent Events dùng `Content-Type: text/event-stream` và có thể giữ HTTP response mở rất lâu. SSE event được phân cách theo **cú pháp SSE**, chẳng hạn dòng trống giữa các events, **không phải dấu kết thúc HTTP response**.

Trong HTTP/1.1, một luồng như vậy thường dùng chunked khi hạ tầng hỗ trợ. Một response close-delimited cũng có thể phát bytes theo thời gian rồi đóng, nhưng **không có ranh giới kết thúc body độc lập với EOF**; cần thiết kế reconnect, heartbeat và giới hạn tài nguyên.

**Đừng nhầm event end với message end:** nhận một SSE event hoàn chỉnh không nghĩa đã nhận xong HTTP response.

## 16. Nhận status 200 khác nhận body hoàn chỉnh

Một ứng dụng Java hoặc JavaScript có thể nhận status/header trước khi body được đọc xong.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: GET /v1/reports/R-42
    S-->>C: HTTP/1.1 200 OK + headers (no CL/TE)
    Note over C: Biết status = 200
    S-->>C: "Dong 1" + LF
    S-->>C: "Dong 2" + LF
    S--xC: Server lỗi/đóng kết nối trước các dòng còn lại
    Note over C: EOF hoặc lỗi; không biết đã nhận đủ báo cáo hay chưa chỉ từ framing
```

Có **ba mức hoàn thành**:

| Mức | Điều thực sự đã biết |
|---|---|
| **Headers hoàn tất** | Biết response status, media type và quy tắc framing |
| **HTTP body kết thúc theo framing** | Thấy N byte, last chunk hoặc EOF hợp lệ tùy framing |
| **Nghiệp vụ hoàn tất** | Đã xác minh nội dung đủ theo schema, số dòng, checksum, trailer/chữ ký hoặc hợp đồng |

Với close-delimited, mức 2 có thể xuất hiện ngay cả khi mức 3 chưa đúng. **Không dùng `response.status === 200` làm bằng chứng đã có toàn bộ file** khi body vẫn đang được đọc.

### JavaScript `fetch()`

```javascript
async function readReport() {
  const response = await fetch("/v1/reports/R-42", {
    headers: { Accept: "text/plain" }
  });

  if (!response.ok) throw new Error("HTTP " + response.status);

  // Response headers đã có; bước tiếp theo đọc body tới end/error.
  const content = await response.text();
  console.log("Đã nhận text:", content.length, "UTF-16 code units");
  return content;
}
```

Browser tự xử lý HTTP framing. JavaScript không cần và không nên đoán xem origin có dùng close-delimited không từ `content.length`. Dù `response.text()` hoàn tất thành công ở cấp HTTP, nếu server chủ động đóng sớm trong close-delimited response, text **vẫn có thể thiếu phần nghiệp vụ** mà tầng HTTP không phát hiện.

## 17. Phát hiện truncation: CL/chunked và close-delimited khác nhau thế nào?

Hãy giả sử server dự kiến gửi **1.000 byte**.

| Framing | Server mới gửi 600 byte rồi đóng | Bên nhận biết được gì? |
|---|---|---|
| `Content-Length: 1000` | EOF khi còn thiếu 400 byte | **Phát hiện thiếu 400 byte** theo framing |
| `Transfer-Encoding: chunked` | Chưa có last chunk `0` | **Phát hiện body chưa hoàn chỉnh** |
| **Close-delimited** | EOF sau 600 byte | **Không biết từ framing** rằng đáng lẽ còn 400 byte |

Điểm này không nói rằng mọi close-delimited response **chắc chắn sai**, mà nói **bên nhận không có một tín hiệu hoàn tất độc lập với việc đóng connection để kiểm chứng đủ byte**.

### Vậy ứng dụng có thể kiểm tra bằng cách nào?

- **Định dạng có end marker hợp lệ:** JSON document có thể cần dấu đóng và parser kiểm tra cấu trúc; nhưng JSON hợp lệ **không bảo đảm** số business records mong đợi đã đủ.
- **Khai báo số record trong metadata độc lập:** sau khi parse, kiểm tra count khớp kỳ vọng.
- **Checksum/digest/chữ ký:** xác minh toàn vẹn khi có giá trị kỳ vọng được nhận qua một kênh/hợp đồng đủ tin cậy.
- **Resource identifier + validator:** tải lại với ETag/phiên bản để đối chiếu nội dung.
- **API dùng framing rõ ràng:** `Content-Length` hoặc `chunked` khi có thể, giúp kiểm tra kết thúc truyền tải tốt hơn.

Ví dụ `{"orders":[...]}` có thể là JSON hợp lệ dù thiếu những đơn mà server chưa kịp đưa vào array; JSON parser chỉ kiểm tra **cú pháp**, không biết đầy đủ dữ liệu nghiệp vụ.

## 18. Các lỗi thường thấy: EOF, timeout, reset, gateway error

| Quan sát ở client | Có HTTP response/status? | Cách hiểu |
|---|---|---|
| `200 OK` rồi EOF trên close-delimited response | **Có** | Framing kết thúc do close; cần kiểm tra tính đầy đủ nghiệp vụ |
| `200 OK` + CL=1000, EOF sau 600 byte | **Có**, nhưng body lỗi | Message bị cắt cụt theo CL |
| `200 OK` + chunked thiếu last chunk | **Có**, nhưng body lỗi | Chunked message chưa hoàn chỉnh |
| DNS/TLS handshake thất bại trước headers | **Chưa chắc có** | Lỗi truyền tải, không tự gọi là HTTP `500` |
| TCP reset giữa body | Có thể đã nhận headers | Có thể báo I/O error; không coi là EOF thành công |
| Client timeout trong lúc chờ EOF | Có thể đã nhận headers | Timeout/hủy, không phải thông điệp hoàn tất |
| Gateway trả `502 Bad Gateway` | **Có** | Gateway báo lỗi khi trao đổi với upstream |
| Gateway trả `504 Gateway Timeout` | **Có** | Gateway chờ upstream quá lâu |

**`504 Gateway Timeout` khác client timeout.** `504` là status thực sự do gateway gửi; client timeout có thể không có HTTP status nào. Tương tự, TCP RST hoặc TLS failure không tự sinh ra `500 Internal Server Error`.

### Khi server lỗi sau khi đã gửi headers?

Nếu server đã gửi `200 OK` và một phần close-delimited body, nó thường **không thể đổi status line thành `500`** ở giữa cùng response. Nó có thể đóng connection, báo lỗi trong log hoặc dùng một quy ước nội dung/stream khác nếu được thiết kế trước.

Điều này làm close-delimited trở nên khó quan sát: client thấy `200` rồi EOF, trong khi server đã lỗi. Nên log tình trạng generation, số byte đã phát, trace ID và trạng thái tác vụ nghiệp vụ.

## 19. Gateway và reverse proxy: có thể thay đổi framing giữa các chặng

Trong hệ thống nhiều tầng:

```mermaid
flowchart LR
    C["HTTP client"] --> G["Reverse proxy / gateway"]
    G --> O["Origin server"]
    O -->|"Response close-delimited trên upstream"| G
    G -->|"Có thể buffer, đổi sang CL/chunked hoặc đóng downstream"| C
```

Origin có thể gửi response close-delimited; gateway đọc nó đến khi upstream đóng, rồi **chọn cách đóng khung response downstream**. Gateway có thể:

1. **Buffer đầy đủ** rồi gửi `Content-Length` tính theo byte content (và biến thể/encoding cuối cùng).
2. **Stream** ra client bằng `Transfer-Encoding: chunked` nếu đang dùng HTTP/1.1.
3. **Tiếp tục close-delimited** downstream và đóng connection để kết thúc.
4. Giao tiếp HTTP/2 hoặc HTTP/3 với client, dùng stream framing theo phiên bản thay vì chunked.

**Các lựa chọn đó phụ thuộc cấu hình/hạ tầng**, không phải cứ upstream close-delimited thì downstream chắc chắn close-delimited. Khi debug, phải biết HTTP version và headers **trên chặng đang quan sát**.

### Proxy phải xử lý upstream lỗi an toàn

Nếu upstream đóng sớm, gateway cần phân biệt lỗi I/O rõ ràng với EOF bình thường và không tự cam kết body đầy đủ khi chưa có cơ sở. Với close-delimited, **proxy cũng có thể thiếu thông tin để biết server đã gửi đủ dữ liệu nghiệp vụ hay chưa**. Không nên tự thêm `Content-Length` dựa trên kích thước mong đợi chưa được kiểm chứng.

Một HTTP intermediary không được để `Content-Length` hoặc `Transfer-Encoding` mâu thuẫn khi chuyển framing giữa các hop; sai lệch này có thể dẫn đến lỗi request/response desynchronization hoặc nguy cơ request smuggling.

## 20. Cache: có thể lưu response close-delimited không?

Cache HTTP cần xem **status, headers, khả năng lưu, độ mới, validator và tính hoàn chỉnh của representation**. Không được chỉ thấy `200 OK` là lưu ngay tất cả bytes đã đọc.

Với close-delimited response, cache chỉ có thể xét phần content đã nhận là kết thúc ở tầng framing khi có **đóng connection tương ứng**. Nhưng ngay cả như vậy, cache **không được suy diễn** rằng dữ liệu nghiệp vụ “không thiếu bản ghi” nếu server đã đóng sớm trước khi tạo xong report.

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30
ETag: "p42-v9"
Connection: close

{"id":"P-42","price":120000}
```

Nếu response thật sự close-delimited, EOF hoàn tất việc đọc message ở tầng framing. Quy tắc cache còn phải xem `private`, freshness và validator; **không mặc định cache luôn lưu** hay browser nhất thiết truy cập origin mỗi lần.

### Khi xác thực lại cache

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
If-None-Match: "p42-v9"

```

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v9"
Cache-Control: private, max-age=30

```

`304` **không có body**. Nó kết thúc sau headers dù connection vẫn có thể mở. **Không được** áp dụng “thiếu CL và TE thì chờ EOF” cho `304`.

**`no-cache` không giống `no-store`**: `no-cache` cho phép lưu nhưng yêu cầu xác thực lại trước khi dùng, còn `no-store` yêu cầu không lưu. Hai chỉ thị này không phải cơ chế xác định body end.

## 21. Redirect và content negotiation: mỗi response có ranh giới riêng

### Redirect tạo một lượt response rồi có thể thêm request

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api.shop.example/v2/reports/R-42
Content-Length: 0

```

Response `307` trong ví dụ **có CL=0** nên không cần connection close để đánh dấu một body rỗng. Nếu client quyết định theo `Location`, nó gửi **một request mới**. `307` giữ method và body khi client theo chuyển hướng; `303` thường hướng dùng `GET`. `304` không phải redirect.

Một response redirect cũng có thể có body giải thích; khi đó **framing của chính response redirect** vẫn phải được xử lý đúng trước khi tái sử dụng connection.

### Content negotiation có thể đổi kích thước body

```http
GET /v1/reports/R-42 HTTP/1.1
Host: api.shop.example
Accept: text/csv
Accept-Encoding: gzip

```

Server có thể chọn CSV và `Content-Encoding: gzip`. Nếu response close-delimited, nó gửi **byte content đã áp dụng gzip** cho tới EOF. Ứng dụng giải nén để đọc CSV sau khi HTTP stack xử lý framing.

| Header/cơ chế | Nó trả lời câu hỏi gì? | Không phải... |
|---|---|---|
| `Content-Type` | Body là JSON, CSV, HTML...? | Tín hiệu kết thúc body |
| `Content-Encoding` | Content đã được gzip/br...? | Cơ chế chunk/EOF |
| `Accept` / `Accept-Encoding` | Client muốn nhận kiểu/encoding nào? | Số byte response |
| `Vary` | Header request nào ảnh hưởng lựa chọn representation để cache phân biệt? | Header độ dài |
| `Content-Length` / chunked / close | Ranh giới body theo HTTP/1.1 | Format nghiệp vụ |

**Không dùng việc parse CSV xong một dòng để kết thúc close-delimited response.** Dấu xuống dòng CSV là content; kết thúc HTTP response do framing quyết định.

## 22. Range request, kiểm tra toàn vẹn và tải tiếp

Với tệp lớn, client có thể muốn tải một phần bằng `Range`:

```http
GET /v1/files/F-42 HTTP/1.1
Host: api.shop.example
Range: bytes=100-199

```

Response `206 Partial Content` có thể chứa `Content-Range: bytes 100-199/1000`. Hợp đồng cho biết **vị trí byte trong representation**, độc lập với việc HTTP message hiện tại dùng `Content-Length`, chunked hay close-delimited.

**Điểm quan trọng:** nếu một response close-delimited bị đóng sớm, client **không tự biết đã nhận hết dải mong muốn**, trừ khi kiểm tra được số byte mong đợi từ thông tin Range/Content-Range/hợp đồng hoặc giá trị kiểm chứng tương ứng.

Với tải tiếp (resume):

- Lưu **offset byte chính xác** đã xác minh, không dựa vào số ký tự đã decode.
- Kiểm tra validator đủ mạnh như ETag khi sử dụng `If-Range` theo hợp đồng.
- Không ghép những dải thuộc **hai phiên bản khác nhau** của tài nguyên.
- Kiểm tra tài nguyên thực sự hỗ trợ range và response có status/Content-Range phù hợp; nếu server trả `200` thay `206`, không ghép mù vào file cũ.

Close-delimited framing không cấm tải range, nhưng đòi ứng dụng cẩn thận hơn trong việc xác định **đủ byte** và **cùng phiên bản dữ liệu**.

## 23. Thực hành Java: tạo một close-delimited response trên loopback

Để kiểm chứng mà không phụ thuộc mạng bên ngoài, ta tạo một HTTP/1.1 server **một lượt gọi** trên `127.0.0.1`. Ví dụ chủ động gửi status và headers **không có `Content-Length`, không có `Transfer-Encoding`**, rồi ghi content và **đóng socket**.

Đây là **mã thực hành dùng Java standard library**, không phải HTTP server production. Không đặt nó ra Internet; không tự viết HTTP parser tương tự để xử lý dữ liệu không tin cậy.

```java
import java.io.EOFException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public class CloseDelimitedDemoServer {
    public static void main(String[] args) throws Exception {
        try (ServerSocket server = new ServerSocket(
                8090, 1, InetAddress.getByName("127.0.0.1"))) {
            System.out.println("Listening on http://127.0.0.1:8090/report");

            // Chỉ phục vụ một request GET đơn giản để quan sát framing.
            try (Socket socket = server.accept()) {
                socket.setSoTimeout(5000);
                InputStream in = socket.getInputStream();

                // Bỏ qua request headers của ví dụ test tới CRLF CRLF.
                // Không dùng logic này làm HTTP parser production.
                int[] marker = {13, 10, 13, 10};
                int matched = 0;
                int count = 0;
                while (matched < 4 && count < 16384) {
                    int b = in.read();
                    if (b == -1) throw new EOFException("Request bị ngắt");
                    matched = (b == marker[matched]) ? matched + 1
                        : (b == marker[0] ? 1 : 0);
                    count++;
                }
                if (matched != 4) {
                    throw new IllegalArgumentException("Request headers quá dài");
                }

                String headers =
                    "HTTP/1.1 200 OK\r\n" +
                    "Content-Type: text/plain; charset=utf-8\r\n" +
                    "Cache-Control: no-store\r\n" +
                    "Connection: close\r\n" +
                    "\r\n";
                OutputStream out = socket.getOutputStream();
                out.write(headers.getBytes(StandardCharsets.US_ASCII));
                out.write("Dong 1\n".getBytes(StandardCharsets.UTF_8));
                out.write("Dong 2\n".getBytes(StandardCharsets.UTF_8));
                out.flush();
            } // Close Socket: server kết thúc close-delimited response.
        }
    }
}
```

### Vì sao ví dụ này là close-delimited?

- Response bắt đầu bằng `HTTP/1.1 200 OK`.
- Header section kết thúc bằng `\r\n\r\n`.
- Không có `Content-Length` và `Transfer-Encoding`.
- Đây là response `200` thông thường cho `GET`, không thuộc nhóm no-body đặc biệt.
- Sau khi ghi `Dong 1\nDong 2\n`, server đóng socket, client thấy EOF.

**Hai lần `out.write()` không tạo hai HTTP messages, hai chunks hay hai business records theo giao thức.** Ở đây chỉ có **một response**, content là một chuỗi text. Không có chunk-size `0` nào được tạo.

### Cách chạy trong môi trường học thử

Lưu thành `CloseDelimitedDemoServer.java` trong môi trường test riêng rồi chạy:

```bash
javac CloseDelimitedDemoServer.java
java CloseDelimitedDemoServer
```

Server xử lý một kết nối rồi kết thúc. Muốn chạy lệnh curl thứ hai, **khởi động lại server**. Những lệnh này chỉ được trình bày như bài thực hành; không cần chạy chúng khi soạn tài liệu.

## 24. Quan sát response bằng curl

Khi server loopback ở mục trước đang chạy, gọi:

```bash
curl --http1.1 -i http://127.0.0.1:8090/report
```

Kỳ vọng thấy:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Cache-Control: no-store
Connection: close

Dong 1
Dong 2
```

Chạy lại server rồi dùng:

```bash
curl --http1.1 -v http://127.0.0.1:8090/report
```

`-v` giúp xem request/response metadata và thông tin kết nối. Phần body trên stdout không tự nói đây là CL, chunked hay close-delimited; **phải xem headers và hành vi EOF**.

Với Windows PowerShell 5.1, `curl` có thể là alias của `Invoke-WebRequest`. Nếu bạn muốn dùng tiện ích curl đã cài, chọn:

```powershell
curl.exe --http1.1 -i http://127.0.0.1:8090/report
```

**Lưu ý:** ví dụ là HTTP loopback không có dữ liệu nhạy cảm. Đừng gửi credential thật qua HTTP không mã hóa; với HTTPS, `curl -v` có thể in headers chứa token/cookie và cần che trước khi chia sẻ log.

## 25. Java HttpClient: đọc body tới khi kết thúc nhưng không biết nội dung nghiệp vụ đủ hay chưa

Java 11+ có thể gọi server học thử bằng `java.net.http.HttpClient`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class CloseDelimitedDemoClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(Duration.ofSeconds(3))
            .build();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8090/report"))
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP version: " + response.version());
        System.out.println("Status: " + response.statusCode());
        System.out.println("Body:\n" + response.body());
    }
}
```

Chạy server rồi gọi client một lần:

```bash
javac CloseDelimitedDemoClient.java
java CloseDelimitedDemoClient
```

`BodyHandlers.ofString()` thu nhận body rồi trả cho ứng dụng dạng text. Với response close-delimited, HTTP library đọc tới khi nhận được tín hiệu kết thúc kết nối/stream phù hợp.

### Nếu dùng `ofInputStream()`?

`HttpResponse<InputStream>` cho phép mã ứng dụng đọc body dần. Việc nhận được `HttpResponse` **có thể xảy ra trước khi đã đọc xong body**; cần đọc và đóng stream, xử lý IOException/timeout và giới hạn dữ liệu:

```java
HttpResponse<java.io.InputStream> response = client.send(
    request, HttpResponse.BodyHandlers.ofInputStream());

try (java.io.InputStream body = response.body()) {
    byte[] buffer = new byte[4096];
    int n;
    while ((n = body.read(buffer)) != -1) {
        // Xử lý đúng n byte vừa nhận; không coi một lần read là một record.
        System.out.println("Received bytes: " + n);
    }
}
```

Đây là mảnh code minh họa, giả sử `client` và `request` đã được khai báo. **Vòng đọc gặp EOF trong close-delimited response chỉ xác nhận ranh giới mà HTTP parser quan sát được.** Nó không thể tự xác minh phía server định gửi bao nhiêu dòng báo cáo.

## 26. Bảo mật, request smuggling và giới hạn tài nguyên

Close-delimited framing có liên quan đến độ an toàn của parser, proxy và connection:

| Rủi ro | Điều cần làm |
|---|---|
| Client chờ EOF mãi do server giữ connection mở | Timeout, deadline và hủy request đúng cách |
| Response không CL/TE nhưng server muốn dùng lại connection | Không dùng lại connection khi body chỉ biết kết thúc bằng close |
| Response CL khai 1.000 nhưng server đóng sau 600 byte | Báo incomplete body, không coi EOF thay CL |
| Response chunked thiếu last chunk | Báo truncation, không coi EOF thay `0` |
| Header `Content-Length` mâu thuẫn hoặc cùng `Transfer-Encoding` | HTTP stack tuân thủ precedence/an toàn, không đoán một độ dài |
| Proxy và origin hiểu khác ranh giới HTTP message | Cập nhật parser, từ chối input mơ hồ; tránh request/response desynchronization |
| Response body quá lớn hoặc stream không dứt | Giới hạn byte/buffer, tốc độ, timeout, memory |
| Nội dung nén sau khi giải mã quá lớn | Giới hạn cả byte nhận và dữ liệu sau decompression |
| Lưu nhầm response chưa đầy đủ | Cache/download phải kiểm tra completeness và chính sách |

### Request smuggling khác close-delimited đúng chuẩn

**HTTP request smuggling** thường liên quan đến các thành phần diễn giải **request framing** không giống nhau, chẳng hạn header `Content-Length`/`Transfer-Encoding` mâu thuẫn. Điều đó **không có nghĩa** mọi close-delimited response đều là tấn công.

Ngược lại, nếu ai đó tự viết parser xem **request** không có CL/TE là “đọc tới EOF”, họ đã áp dụng sai quy tắc response sang request, dẫn tới nguy cơ chờ vô hạn hoặc nhầm ranh giới. Đây là lý do cần dùng HTTP parser chuẩn, nhất quán qua các hop.

Không tạo/kiểm thử thông điệp framing mơ hồ trên hệ thống sản xuất hoặc mạng không được phép.

## 27. HTTP/2 và HTTP/3: đóng connection không phải cách bình thường để kết thúc response

HTTP/2 và HTTP/3 vẫn giữ ngữ nghĩa request, response, method, status, header và body nhưng có **stream framing** khác HTTP/1.1.

| Câu hỏi | HTTP/1.1 close-delimited | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Đơn vị mang content | Byte stream của connection HTTP/1.1 | DATA frames trên một HTTP/2 stream | DATA frames trên QUIC request stream |
| Response end thông thường | **EOF của connection** khi không có framing khác | `END_STREAM` trên stream | Kết thúc QUIC stream hợp lệ |
| Có cần đóng toàn bộ connection để kết thúc một response? | **Có** với close-delimited H1 | **Không** | **Không** |
| Có dùng `Transfer-Encoding: chunked`? | Không ở close-delimited; H1 có thể dùng chunked thay thế | **Không** | **Không** |
| Nhiều stream đồng thời trên một connection? | Không có multiplexing theo H2/H3 | Có | Có |
| Connection bị ngắt bất thường | Có thể trông như EOF trong close-delimited hoặc báo I/O error | Có thể làm nhiều stream lỗi, không phải end bình thường | Có thể làm nhiều QUIC streams lỗi, không phải end bình thường |

```mermaid
sequenceDiagram
    participant C as Client HTTP/2
    participant S as Server HTTP/2
    C->>S: HEADERS: GET /v1/reports/R-42, END_STREAM
    S-->>C: HEADERS: :status=200
    S-->>C: DATA frame: part A
    S-->>C: DATA frame: part B + END_STREAM
    Note over C: Response stream kết thúc; connection vẫn có thể mở
```

Trong HTTP/2, `END_STREAM` hoàn thành một chiều stream mà không cần đóng TCP. Trong HTTP/3, QUIC cung cấp kết thúc stream theo giao thức, không phải đóng toàn bộ QUIC connection để đánh dấu body end. Vì vậy **không chuyển quy tắc close-delimited H1 thành quy tắc phân định trên H2/H3**.

`Content-Length` vẫn có thể xuất hiện trên H2/H3 với quy tắc nhất quán của content length, nhưng **không thay thế stream framing**. Khi gateway chuyển HTTP/2–3 sang HTTP/1.1, nó phải chọn framing H1 hợp lệ và xử lý byte content chính xác.

## 28. Các sai lầm thường gặp

| Nhận định | Đúng hay sai? | Giải thích |
|---|---|---|
| “Response HTTP/1.1 không có CL thì luôn đọc đến EOF.” | **Sai** | Phải kiểm tra HEAD/1xx/204/304/CONNECT và TE trước |
| “`Connection: close` chính là Content-Length.” | **Sai** | Nó mô tả lifecycle connection, không đếm byte |
| “Nếu có CL và Connection: close, EOF ưu tiên hơn CL.” | **Sai** | CL hợp lệ và áp dụng quyết định body length |
| “Chunked response kết thúc khi connection đóng.” | **Sai** | Kết thúc hợp lệ bằng last chunk và trailers |
| “Close-delimited response luôn không hợp lệ.” | **Sai** | HTTP/1.1 có quy tắc framing này |
| “Close-delimited phát hiện được nội dung thiếu vì có EOF.” | **Sai** | EOF không cho biết server định gửi thêm bao nhiêu byte |
| “HTTP 200 có nghĩa báo cáo đã truyền đủ.” | **Sai** | Body có thể bị cắt/thiếu dữ liệu |
| “Request không có CL/TE đọc tới EOF giống response.” | **Sai** | Request body mặc định 0 byte |
| “Server có thể gửi response kế trên connection close-delimited.” | **Sai** | Client không thể tách ranh giới mà không có close |
| “Response HEAD không có CL/TE thì chờ đóng kết nối.” | **Sai** | HEAD không có response content |
| “304 là redirect tới tài nguyên mới.” | **Sai** | `304` là cache validation, không có body |
| “JavaScript có thể xác định framing từ text.length.” | **Sai** | Độ dài chuỗi không cho biết framing/bytes trên mạng |
| “EOF luôn là lỗi kết nối.” | **Sai** | EOF có thể là ranh giới được dùng hợp lệ trong close-delimited response |
| “Một lần socket read luôn trả một message.” | **Sai** | TCP và HTTP parser có các ranh giới riêng |
| “HTTP/2 cũng dùng EOF TCP để kết thúc mỗi response.” | **Sai** | HTTP/2 dùng END_STREAM |

## 29. Bài tập tình huống và đáp án gợi ý

### Bài 1 — response close-delimited cơ bản

Server trả `HTTP/1.1 200 OK`, `Content-Type: text/plain`, không CL/TE, rồi gửi `hello` và đóng connection. Client biết body đã kết thúc nhờ đâu?

**Đáp án:** EOF/connection close theo quy tắc close-delimited response.

### Bài 2 — Connection: close kèm CL

Response có `Content-Length: 5` và `Connection: close`. Server chỉ gửi `hell` rồi đóng. Có hoàn chỉnh không?

**Đáp án:** Không. CL yêu cầu 5 byte, mới nhận 4 byte; EOF không thay thế CL.

### Bài 3 — Connection còn mở

Server trả `200 OK` không CL/TE, gửi `hello` rồi giữ connection mở mãi. Client có biết body đã hết không?

**Đáp án:** Không. Với close-delimited response, client cần EOF, hoặc phải timeout/hủy nếu server không đóng.

### Bài 4 — HEAD

Response cho `HEAD` không CL/TE. Client có đợi EOF không?

**Đáp án:** Không. HEAD response không có body và kết thúc ở header section.

### Bài 5 — 204

Response `204 No Content` không CL/TE nhưng server vẫn giữ connection để tái sử dụng. Nó có bị thiếu body không?

**Đáp án:** Không. `204` theo ngữ nghĩa không có content; nó hoàn tất ngay sau headers.

### Bài 6 — 304

Server trả `304 Not Modified` và `ETag`, connection không đóng. Cache có cần đợi một JSON body đến EOF không?

**Đáp án:** Không. `304` không có body; cache dùng representation đã lưu theo quy tắc.

### Bài 7 — CONNECT 200

Proxy trả `200 Connection Established` cho request `CONNECT`. Byte sau headers là gì?

**Đáp án:** Byte của tunnel, không phải body close-delimited của response HTTP.

### Bài 8 — request không CL/TE

Một HTTP/1.1 `POST` không có CL hoặc TE, phần headers đã kết thúc. Server có nên chờ client đóng socket để lấy JSON body?

**Đáp án:** Không. Request body length mặc định là 0; nếu nghiệp vụ cần JSON thì request chưa cung cấp content theo framing hợp lệ.

### Bài 9 — chunked thiếu last chunk

Response chunked nhận đủ chunk data `hello` nhưng connection đóng trước `0\r\n\r\n`. Có thể coi hoàn tất giống close-delimited không?

**Đáp án:** Không. Khi chunked framing áp dụng, thiếu last chunk có nghĩa message không hoàn chỉnh.

### Bài 10 — close-delimited bị cắt giữa báo cáo

Server định gửi 100 dòng, mới gửi 60 dòng rồi đóng bình thường. Client chỉ có HTTP headers không CL/TE và các dòng text; có chứng minh thiếu 40 dòng được không?

**Đáp án:** Không chỉ bằng HTTP framing. Nếu hợp đồng có tổng số dòng hoặc checksum/marker cuối đủ tin cậy, ứng dụng mới có thể phát hiện.

### Bài 11 — HTTP/2

HTTP/2 server gửi DATA rồi `END_STREAM` nhưng vẫn giữ TCP connection mở. Response đã kết thúc chưa?

**Đáp án:** Có, nếu stream kết thúc hợp lệ. HTTP/2 dùng stream framing, không đợi đóng connection.

### Bài 12 — gateway

Origin gửi close-delimited tới gateway; gateway buffer đủ content rồi gửi CL tới client. Client cuối có đang đọc một close-delimited response không?

**Đáp án:** Không nhất thiết. Trên chặng client–gateway, response đã được đóng khung bằng CL; framing là đặc tính của từng chặng.

### Bài 13 — TLS

Client đang đọc HTTPS response close-delimited nhưng gặp lỗi TLS/ngắt kết nối bất thường trước khi xác định end hợp lệ. Có thể nói nội dung đã đủ chỉ vì socket không còn byte?

**Đáp án:** Không. Cần tuân thủ kết quả của TLS/HTTP library, đánh giá lỗi/truncation và kiểm chứng nội dung nếu nghiệp vụ yêu cầu.

### Bài 14 — POST timeout

Client gửi `POST /orders`, server đã tạo đơn nhưng response close-delimited bị ngắt trước khi gửi hết. Client có nên gửi lại ngay bằng một idempotency key mới?

**Đáp án:** Không. Phải tra cứu trạng thái hoặc gửi lại theo cơ chế idempotency được API hỗ trợ; đổi key có thể dẫn tới tạo đơn trùng.

### Bài 15 — cache và redirect

Một browser thấy response `304` và sau đó response `200` từ request khác. Có thể coi hai response thành một close-delimited body không?

**Đáp án:** Không. Mỗi HTTP response có framing và status riêng; `304` không có body, `200` của request tiếp theo là exchange khác.

## 30. Checklist thực hành khi điều tra response kết thúc bằng close

1. **Phiên bản:** đang quan sát HTTP/1.1 hay HTTP/2/3? Có gateway chuyển giao thức không?
2. **Method/status:** response cho HEAD, 1xx, 204, 304 hay CONNECT 2xx không?
3. **Headers:** có `Transfer-Encoding` hoặc `Content-Length` hợp lệ đang áp dụng không?
4. **Framing precedence:** đã xét đúng ngoại lệ trước khi suy là close-delimited?
5. **Connection:** có thực sự đóng sau body, hay client chỉ chưa nhận byte mới?
6. **`Connection: close`:** đã phân biệt chỉ thị lifecycle với quy tắc message length chưa?
7. **Lỗi TCP/TLS:** EOF hợp lệ, timeout, RST hoặc TLS error khác nhau thế nào?
8. **Body completeness:** có cách kiểm chứng dung lượng, checksum, schema hoặc tổng số bản ghi không?
9. **Streaming:** ứng dụng đọc đến EOF hay bỏ đợi vì timeout/cancellation; có backpressure không?
10. **Reuse:** có vô tình dùng lại connection sau một close-delimited response không?
11. **Proxy/gateway:** đang xem headers và framing trên hop nào; upstream/downstream có thể khác nhau không?
12. **Cache:** response đã nhận đủ và được phép cache chưa; `304` có bị đọc nhầm như body không?
13. **Redirect:** từng response 3xx có được kết thúc đúng trước khi request kế tiếp không?
14. **Nén/charset:** có nhầm `Content-Encoding`/`Content-Type` với cơ chế xác định message end không?
15. **Retry:** nếu response của POST bị mất, có nguy cơ server đã commit và cần tra cứu/idempotency không?
16. **Quan sát:** log server, request ID, byte count, timing và mã lỗi có hỗ trợ phân biệt EOF hợp lệ với lỗi không?

**Điểm cần ghi nhớ:** ở **HTTP/1.1**, một **response thông thường** không có `Transfer-Encoding` hoặc `Content-Length` áp dụng có thể dùng **đóng kết nối** để báo kết thúc body. Nhưng **không được áp dụng quy tắc đó cho mọi response thiếu CL/TE**: HEAD, 1xx, 204, 304 và CONNECT 2xx có xử lý riêng. `Connection: close` mô tả vòng đời kết nối, không thay `Content-Length` hoặc last chunk. Close-delimited framing không cho phép tiếp tục tái sử dụng chính connection và **khó phát hiện nội dung bị cắt cụt chỉ bằng HTTP**. Khi thiết kế API, ưu tiên framing rõ ràng khi có thể, kiểm tra dữ liệu nghiệp vụ độc lập và xử lý lỗi mạng/retry đúng ngữ nghĩa.
