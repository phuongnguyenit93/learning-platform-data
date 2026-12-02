# Đầu vào ngắn hơn dự kiến, kết nối bị ngắt và dữ liệu chưa hoàn chỉnh

## 1. Tại sao nhận được HTTP status vẫn chưa chắc có dữ liệu đầy đủ?

Ứng dụng bán hàng gọi `GET /v1/orders/O-501` và nhìn thấy `200 OK`, nhưng trong khi nhận JSON, kết nối TCP bị đóng. Một ứng dụng khác tải báo cáo theo NDJSON, đã xử lý 600 trong số 1.000 dòng rồi mất kết nối. Trường hợp thứ ba, client upload một tệp lớn bằng `POST` nhưng chỉ gửi được một nửa request body.

Các tình huống này cùng liên quan **dữ liệu chưa hoàn chỉnh**, nhưng cách phát hiện và hậu quả khác nhau:

- Nếu HTTP response khai `Content-Length: 1000` nhưng mới nhận 600 byte rồi bị ngắt, đây là **incomplete HTTP message**.
- Nếu HTTP/1.1 response không có `Content-Length`/`Transfer-Encoding` và được phân định bằng **đóng kết nối**, EOF có thể hợp lệ về mặt HTTP framing nhưng **không chứng minh** nội dung nghiệp vụ đã đủ.
- Nếu HTTP message hoàn chỉnh nhưng gzip stream hỏng, JSON thiếu dấu `}` hoặc báo cáo thiếu record kết thúc, đây là **lỗi content decoding / cấu trúc / hợp đồng nghiệp vụ**.
- Nếu DNS, TLS hoặc TCP thất bại trước khi có response, thậm chí **chưa tồn tại HTTP status code** để diễn giải.

> **Nguyên tắc:** phải tách **hoàn tất ở tầng HTTP framing**, **hoàn tất giải mã/parse representation** và **hoàn tất giao dịch nghiệp vụ**. Nhận `200 OK` không xác nhận đủ body; nhận EOF cũng không phải lúc nào xác nhận đủ dữ liệu.

Bài thuộc chương **Truyền nội dung** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Phạm vi module là hiểu hành trình HTTP request–response qua URL, method, status, header, body, phiên bản giao thức và kết nối; thực hành đọc thông điệp, phân tích cache, redirect, content negotiation và lỗi truyền tải để client–server giao tiếp đúng ngữ nghĩa.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt body ngắn hơn `Content-Length`, HTTP/1.1 chunked thiếu last chunk, response close-delimited và stream reset.
2. Hiểu khi nào HTTP parser có thể **kết luận message incomplete** và khi nào cần thông tin nghiệp vụ bổ sung.
3. Đọc đúng ngoại lệ `HEAD`, `1xx`, `204`, `205`, `304`, `CONNECT` để không phát hiện lỗi giả.
4. Chẩn đoán việc client mất kết nối, server dừng nhận upload, gateway timeout và body bị cắt sau khi headers đã tới.
5. Tách lỗi HTTP framing khỏi lỗi content coding, UTF-8, JSON, NDJSON và checksum.
6. Dùng Java `HttpClient`, một server Java loopback tạo tình huống có kiểm soát, JavaScript `fetch` và `curl` để thực hành.
7. Thiết kế retry, idempotency, connection cleanup, giới hạn và telemetry phù hợp.

## 2. Ba tầng kiểm tra tính hoàn chỉnh

Hãy hình dung một response xuất báo cáo:

```mermaid
flowchart TD
    A["HTTP parser nhận status và headers"] --> B{"HTTP message đầy đủ theo framing?"}
    B -- "Không" --> C["Framing/transport incomplete"]
    B -- "Có" --> D{"Content decoding và media type parse thành công?"}
    D -- "Không" --> E["Gzip/br, UTF-8, JSON/CSV parse error"]
    D -- "Có" --> F{"Hợp đồng nghiệp vụ đầy đủ?"}
    F -- "Không" --> G["Thiếu record, footer, count, checksum hoặc trạng thái commit"]
    F -- "Có" --> H["Có thể công bố kết quả hoàn chỉnh"]
```

| Tầng | Câu hỏi | Tín hiệu thường dùng | Không chứng minh điều gì? |
|---|---|---|---|
| **HTTP framing** | Đã nhận đủ message chưa? | N byte theo CL, last chunk, stream end | JSON có đúng/schema đủ |
| **Representation** | Bytes decode/parse hợp lệ chưa? | Gzip footer/checksum, UTF-8, JSON parser | Đủ mọi record nghiệp vụ được mong đợi |
| **Nghiệp vụ** | Operation thực sự hoàn tất chưa? | Count, end marker, transaction/commit, checksum nghiệp vụ | HTTP connection sẽ sống mãi |

Một kết quả chỉ nên được đánh dấu **hoàn chỉnh theo mục tiêu ứng dụng** khi các tầng liên quan đều thành công. Đừng đánh đồng “đã đọc vài JSON objects” với “đã nhập cả báo cáo”.

### Ví dụ xuyên suốt

Tài nguyên `/v1/reports/R-42/download` trả các dòng NDJSON:

```text
{"type":"record","id":"O-501","status":"paid"}
{"type":"record","id":"O-502","status":"shipped"}
{"type":"end","count":2}
```

Ba dòng trên là **hợp đồng minh họa**: dòng `type=end` là dấu kết thúc **nghiệp vụ**, không phải ký hiệu last chunk của HTTP/1.1. Một proxy hoặc server có thể cắt nội dung trước dòng kết thúc, và client chỉ biết thiếu báo cáo nếu đã được quy định phải có end marker hoặc count.

## 3. Cách HTTP/1.1 xác định điểm kết thúc message

Trong HTTP/1.1, bên nhận đọc request/status line, headers, sau đó xác định body length theo quy tắc ưu tiên.

| Trường hợp | Điểm kết thúc HTTP message | Điều cần lưu ý |
|---|---|---|
| Response của `HEAD`, `1xx`, `204`, `304` | Ngay sau header section | Không đọc body dù một số metadata đề cập độ dài hypothetical |
| Response `2xx` cho `CONNECT` truyền thống | Sau headers chuyển sang tunnel | Bytes tiếp theo không phải HTTP response body |
| `Transfer-Encoding` cuối cùng là `chunked` | Last chunk `0` và trailer section kết thúc | Thiếu last chunk nghĩa là message chưa hoàn chỉnh |
| `Content-Length: N` hợp lệ, không TE | Đúng **N byte content** | EOF khi mới đọc ít hơn N là incomplete |
| HTTP/1.1 **request** không CL/TE | Body length **0 byte** | Không chờ socket close để đọc request body |
| HTTP/1.1 **response thông thường** không CL/TE | Connection close | Không phân biệt được server cố ý kết thúc ở đây hay đường truyền bị cắt giữa content |

Nếu message có `Transfer-Encoding` và `Content-Length` đồng thời, **sender đã tạo message không hợp lệ**. HTTP/1.1 có quy tắc ưu tiên TE về framing khi nhận, nhưng input này là tín hiệu mơ hồ nguy hiểm; server có thể từ chối, intermediary không được giữ CL cũ khi chuyển tiếp TE message.

**Không tự chọn** giá trị CL xuất hiện đầu tiên/cuối cùng nếu headers có nhiều giá trị khác nhau. Một message có length metadata mâu thuẫn là **malformed**, không phải “body ngắn hơn giá trị nào đó” rồi được quyền đoán.

### Khi nào parser có thể biết chắc bị thiếu?

Nếu framing cung cấp **một dấu kết thúc rõ ràng** mà bên nhận chưa thấy dấu đó: CL thiếu N byte, chunked thiếu last chunk, HTTP/2–3 stream bị reset, message chưa hoàn tất. Nếu response phụ thuộc **connection close** mà không có length/end marker, bên nhận có ít bằng chứng hơn để kết luận mức độ đầy đủ.

## 4. Request ngắn hơn `Content-Length`: server đợi thêm bytes

Ví dụ một request HTTP/1.1 có framing khai báo 12 byte:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: text/plain
Content-Length: 12

hello
```

Đây là **minh họa tình huống**, không phải request hợp lệ hoàn chỉnh: thực tế body mới có **5 byte ASCII** `hello`, thiếu **7 byte** so với `Content-Length: 12`.

Ở phía server:

1. HTTP parser đã đọc headers và biết theo quy tắc body phải có **12 octet**.
2. Sau khi nhận `hello`, parser mới có **5/12 byte**.
3. Nếu socket còn mở, server có thể **chờ thêm 7 byte**, không tự kết thúc ở chữ `o`.
4. Nếu có EOF hoặc connection bị reset, request chưa hoàn chỉnh.
5. Server không nên đưa dữ liệu thiếu vào handler như một body hợp lệ hay commit nghiệp vụ trên giả định request đã đủ.

### Tại sao đây không chỉ là lỗi `Content-Type`?

Ngay cả khi body trông giống JSON đã đóng dấu ngoặc `}`, **HTTP parser vẫn phải tuân theo CL**. HTTP không xác định body end bằng dấu đóng JSON, newline hay một chuỗi sentinel của ứng dụng.

### Điều có thể quan sát ở client

- Client gửi headers nhưng bị ngắt giữa upload: có thể nhận exception I/O, timeout hoặc connection reset.
- Server có thể chọn trả lỗi HTTP như `400 Bad Request` hoặc `408 Request Timeout` tùy thời điểm và implementation, **không có bảo đảm** một status cụ thể luôn tới được client.
- Nếu server đã xử lý side effect trước khi phát hiện lỗi, kết quả nghiệp vụ có thể **chưa xác định** từ phía client; phải dựa hợp đồng/idempotency chứ không suy từ exception.

## 5. Response ngắn hơn `Content-Length`: client đã thấy `200` vẫn lỗi

Ví dụ response:

```text
HTTP/1.1 200 OK\r\n
Content-Type: text/plain\r\n
Content-Length: 12\r\n
Connection: close\r\n
\r\n
hello
[TCP FIN / socket close]
```

Đây là **ký hiệu escape minh họa**, không phải packet capture raw; dòng trong ngoặc vuông là lời chú thích.

HTTP parser phải đọc **12 byte**, nhưng server mới gửi **5 byte**, thiếu **7 byte**. Việc server gửi `Connection: close` **không hợp thức hóa** body 5 byte, vì CL đã xác định length của response.

```mermaid
sequenceDiagram
    participant S as Server HTTP/1.1
    participant C as Client HTTP/1.1
    S-->>C: HTTP/1.1 200 OK, Content-Length: 12
    S-->>C: Body bytes "hello" (5 byte)
    S--xC: Đóng/reset kết nối trước 7 byte còn lại
    Note over C: Response body incomplete dù status 200
    Note over C: Không dùng "hello" làm nội dung đầy đủ
```

**Phân biệt:** `200 OK` báo kết quả xử lý ở mức status khi response được tạo; nó **không phải một biên nhận rằng toàn bộ content đã tới client**. HTTP client có thể nhận status/headers trước, rồi phát hiện EOF bất thường trong lúc đọc body.

### Nếu server gửi 12 byte nhưng ứng dụng chỉ đọc 5 byte?

Đó có thể là do client **chủ động ngừng đọc**, hủy hoặc đóng stream. Khi ấy không nên tự kết luận server đã gửi thiếu; phải xem cả logs/status đọc của client và diễn biến transport. **Đã đủ byte trên mạng** khác **ứng dụng đã tiêu thụ hết byte**.

## 6. Content-Length có thể đúng nhưng payload nghiệp vụ vẫn thiếu

Giả sử origin lẽ ra xuất 1.000 bản ghi, nhưng do bug chỉ tạo 600 và **tính CL bằng đúng số bytes của 600 bản ghi đó**. HTTP message hoàn tất theo CL; JSON/NDJSON cũng parse thành công.

Vấn đề còn lại là **business completeness**: ứng dụng kỳ vọng 1.000 bản ghi, nhưng thông điệp chỉ chứa 600. Parser HTTP không có kiến thức về số dòng dự kiến.

| Kiểm tra | Kết quả ví dụ |
|---|---|
| CL bằng bytes thực nhận | Đúng |
| H1 message kết thúc đúng framing | Đúng |
| JSON/NDJSON parser | Có thể đúng |
| Đủ 1.000 records theo yêu cầu nghiệp vụ | **Sai** |

**Cách phòng vệ:** API định nghĩa count, cursor/snapshot, end marker, checksum nghiệp vụ hoặc trạng thái job khi phù hợp. Đừng dùng `Content-Length` làm số record.

## 7. Chunked thiếu last chunk: khác với response close-delimited

Một HTTP/1.1 chunked response hợp lệ có body dạng:

```text
5\r\nhello\r\n0\r\n\r\n
```

Nghĩa là một chunk size `5` (hex), năm byte `hello`, sau đó **last chunk size 0** và trailer section kết thúc. Tổng raw transfer-coded body trong ví dụ là **15 byte**, còn content ứng dụng chỉ có **5 byte**.

### Trường hợp bị cắt

```text
5\r\nhello\r\n
[connection closes here; no final "0\r\n\r\n"]
```

Khi nhận được 5 byte `hello` nhưng **không nhận last chunk**, receiver phải coi **chunked message chưa hoàn chỉnh**. Không được suy rằng việc connection đóng là dấu tương đương của last chunk.

### Điều này có áp dụng nếu đã parse được JSON không?

**Có.** Nội dung `hello` có thể hoàn toàn hợp lệ dưới dạng `text/plain`, một JSON record cũng có thể đã parse thành công, nhưng **framing vẫn chưa hoàn tất**. Không được đánh dấu tải/nhập dữ liệu là thành công chỉ vì các record đầu trông đúng.

## 8. Một chunk bị cắt giữa chừng còn dễ phát hiện hơn

Ví dụ chunk header tuyên bố 10 byte (hex `A`), nhưng chỉ có 6 byte data:

```text
A\r\n
123456
[EOF]
```

Receiver vẫn chờ **4 byte data còn lại**, CRLF sau chunk data, các chunks tiếp theo và last chunk. Đây là **incomplete chunk framing**. Một HTTP stack tuân thủ giao thức không thể tự kết thúc chunk ở EOF rồi chuyển nửa body cho ứng dụng như thành công.

### Các lỗi chunked liên quan

- Chunk size có ký tự không hợp lệ hoặc không parse được theo **hệ 16**.
- Thiếu CRLF sau chunk-size hoặc chunk-data.
- Chunk size vượt giới hạn hoặc tràn kiểu số.
- Last chunk size `0` có nhưng **trailer section không kết thúc hợp lệ**.
- Gửi đồng thời `Transfer-Encoding` và `Content-Length` như thể cả hai là nguồn framing ngang hàng.

**Malformed** và **incomplete** không giống nhau: malformed là cú pháp/quy tắc sai, incomplete là phần kết thúc/bytes theo framing chưa tới. Trong thực tế có thể gặp cả hai. Nên log thành các loại lỗi riêng để điều tra.

## 9. Response close-delimited: EOF có thể là framing hợp lệ nhưng chưa đủ ý nghĩa

HTTP/1.1 response thông thường không có CL, không có TE và không thuộc no-body exceptions có thể được **phân định bằng connection close**:

```text
HTTP/1.1 200 OK\r\n
Content-Type: text/plain\r\n
Connection: close\r\n
\r\n
hello
[connection closes]
```

Theo framing, response có thể kết thúc khi kết nối đóng. Nhưng từ góc nhìn client, nó **không thể chỉ dựa vào EOF** để biết server vốn định gửi `hello` hay `hello-world-report-of-1000-records`.

### Ba trường hợp thường bị lẫn

| Tình huống | HTTP có biết dữ liệu thiếu? | Vì sao |
|---|---|---|
| CL=12 nhưng nhận 5 byte rồi close | **Có** | Biết còn thiếu 7 byte |
| Chunked chưa có last chunk rồi close | **Có** | Thiếu dấu kết thúc bắt buộc |
| Close-delimited response gửi 5 byte rồi close | **Không chắc** từ framing | Close chính là dấu kết thúc nhưng không khai số byte expected |

Vì rủi ro này, nên ưu tiên framing có độ dài/kết thúc rõ khi triển khai ứng dụng cần xác minh tính toàn vẹn. Nếu thực sự dùng close-delimited, hãy bổ sung **checksum, số record, footer hoặc kỳ vọng nghiệp vụ** phù hợp.

### “Có EOF” không đồng nghĩa “đã được lưu thành công”

Với response streaming, ứng dụng có thể đã nhận nửa file rồi server đóng. Dù HTTP parser xử lý close-delimited kết thúc bình thường, bên tiêu thụ vẫn cần kiểm tra tính hợp lệ của file, checksum/record count hoặc end marker theo contract.

## 10. Không có `Content-Length` ở request khác response không có CL

Một HTTP/1.1 **request** không có `Transfer-Encoding` và `Content-Length` được xác định body length **0 byte** theo framing. Nó **không** sử dụng close-delimited để “đọc cho tới lúc client đóng socket” như một số response.

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json

```

Request này **có zero-length body** theo framing. Nếu endpoint yêu cầu JSON, handler có thể báo body rỗng/invalid, nhưng parser không phải chờ EOF để tìm body.

### Hai loại lỗi phải phân biệt

- **Thiếu framing hoặc khai body 0**: message có thể hợp lệ về cú pháp HTTP, nhưng ứng dụng yêu cầu content và trả lỗi theo API contract.
- **Khai CL=N rồi gửi dưới N byte**: HTTP message chưa hoàn chỉnh, không nên chuyển thành request body rỗng hợp lệ.

Đây là khác biệt quan trọng giữa **lỗi validation của API** và **lỗi truyền tải / message framing**.

## 11. Những response không có body phải được ưu tiên trước CL/TE

Một HTTP parser không thể lấy CL làm quy tắc đầu tiên cho mọi response.

| Trường hợp | Có HTTP response body? | Quy tắc kết thúc |
|---|---|---|
| Response cho `HEAD` | **Không** | Ngay sau header section |
| `1xx` | **Không** | Response thông tin kết thúc ở headers, có thể còn final response |
| `204 No Content` | **Không** | Kết thúc ở headers; sender không được gửi CL/TE |
| `304 Not Modified` | **Không** | Kết thúc ở headers |
| `205 Reset Content` | **Không được tạo content** | Zero length phải biểu thị hợp lệ, như CL=0 |
| `2xx` cho CONNECT H1 truyền thống | **Tunnel**, không phải response content | Sau headers là tunnel bytes |

Ví dụ HEAD:

```http
HEAD /v1/products/P-42 HTTP/1.1
Host: api.shop.example

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 28
ETag: "p42-v7"

```

**Đừng kết luận response HEAD thiếu 28 byte.** CL nếu gửi đúng cho HEAD có thể mô tả độ dài hypothetical GET representation. Response HEAD **không có body**, dù GET cùng URI có 28 byte JSON.

Tương tự, `304` có thể mang metadata CL mô tả độ dài response `200 OK` tương ứng theo quy tắc, nhưng **không có body 304 để chờ**.

### Vì sao `205` khác `204` ở chi tiết framing?

`205` không được tạo content và cần biểu thị zero-length bằng cách hợp lệ (chẳng hạn `Content-Length: 0`). Trong khi đó `204` **không được** gửi CL/TE. Đừng đưa tất cả các status “không dữ liệu” vào cùng một code path tự động chèn `Content-Length: 0`.

## 12. HTTP/2: stream kết thúc bình thường khác RST_STREAM

HTTP/2 không dùng `Transfer-Encoding: chunked`; nó có **HEADERS/DATA frames** và stream end.

```mermaid
sequenceDiagram
    participant S as HTTP/2 server
    participant C as HTTP/2 client
    S-->>C: HEADERS :status=200, content-type=application/json
    S-->>C: DATA frame 1
    S-->>C: DATA frame 2
    S-->>C: DATA frame cuối + END_STREAM
    Note over C: HTTP/2 response đã hoàn tất theo stream framing
```

Nếu server/client gửi `RST_STREAM` do lỗi hoặc hủy trước khi hoàn thành, đó là **stream termination bất thường**, không được tự coi như một `END_STREAM` hoàn tất dữ liệu. Nếu connection lỗi làm nhiều streams chưa hoàn tất, client phải phân loại mỗi exchange phù hợp; không coi “mất connection” là completion signal.

### `Content-Length` vẫn có ý nghĩa trên HTTP/2

HTTP/2 có thể mang `content-length: N`. Khi có, trường này phải nhất quán với lượng content theo semantics của message; mismatch có thể làm message **malformed**, dù H2 vốn đã có stream framing riêng.

| Trường hợp | Kết luận |
|---|---|
| Stream end hợp lệ, không CL, JSON parse đúng | HTTP stream có thể hoàn tất |
| Stream end hợp lệ nhưng CL không khớp lượng content | Malformed message theo quy tắc H2 |
| RST_STREAM trước khi body hoàn tất | Không công nhận body hoàn chỉnh |
| Response HEAD không DATA, stream end hợp lệ, CL mô tả GET | **Không** thiếu body |

**Một DATA frame không phải một JSON record.** H2 có thể chia content thành bất kỳ frame boundaries phù hợp với flow control; parser ứng dụng vẫn phải ghép đủ bytes, UTF-8 chars và record delimiters.

## 13. HTTP/3: QUIC FIN, RESET_STREAM và response chưa hoàn tất

HTTP/3 sử dụng **QUIC streams** để truyền HTTP messages. Một request stream có các frame HTTP/3 như HEADERS và DATA; kết thúc QUIC stream hợp lệ là tín hiệu cuối cùng ở tầng stream khi cấu trúc HTTP cũng hợp lệ.

| Quan sát HTTP/3 | Diễn giải |
|---|---|
| DATA frames và kết thúc request stream hợp lệ | Framing stream có thể hoàn tất |
| `Content-Length` có mặt nhưng không khớp content thực | Malformed theo ngữ nghĩa H3 |
| QUIC stream bị reset trước khi hoàn thành | Abnormal termination; **không** mặc định body đầy đủ |
| Connection đóng do lỗi khi stream còn đang mở | Exchange có thể chưa hoàn chỉnh |
| HEAD/204/304 không DATA, stream kết thúc hợp lệ | **Không** phải body bị thiếu |

**HTTP/3 không có `Transfer-Encoding: chunked`**; không chờ một chunk-size `0` như HTTP/1.1. Các frame/stream boundaries cũng **không** tương ứng với dòng NDJSON hoặc SSE event của ứng dụng.

### Đóng stream hợp lệ vẫn không bảo đảm đủ business records

Giả sử server phát 600 dòng NDJSON rồi kết thúc HTTP/3 stream một cách hợp lệ, trong khi hợp đồng nghiệp vụ yêu cầu 1.000 records. Lỗi đã chuyển lên tầng **business completeness**. Client cần count, snapshot version, end marker hoặc quy tắc tương tự.

## 14. TCP FIN, TCP RST, TLS và HTTP message end không giống nhau

Một lỗi hay gặp là đồng nhất “socket đã đóng” với “HTTP đã kết thúc đúng”.

| Sự kiện | Tầng | Điều có thể kết luận |
|---|---|---|
| TCP FIN | TCP | Peer không gửi thêm bytes theo chiều đó; **chưa đủ** để quyết định HTTP message complete nếu CL/chunked chưa hoàn tất |
| TCP RST | TCP | Kết nối bị reset; các exchanges chưa hoàn tất có thể thất bại |
| TLS close notification hoặc TLS error | TLS | Trạng thái đóng/độ tin cậy của kênh mã hóa; không thay HTTP framing |
| H1 CL đọc đủ N byte | HTTP/1.1 | Message body hoàn tất theo length nếu không có lỗi khác |
| H1 last chunk và trailer end | HTTP/1.1 | Chunked message hoàn tất theo framing |
| H2 `END_STREAM` hợp lệ | HTTP/2 | Stream end theo phiên bản |
| H3 QUIC stream end hợp lệ | HTTP/3 | Stream end theo phiên bản |
| NDJSON `{"type":"end"}` | Giao thức ứng dụng | Tín hiệu nghiệp vụ, cần đối chiếu count/checksum |

Không phải mọi lần TCP FIN đều gây lỗi, và cũng không phải cứ không có RST là dữ liệu đầy đủ. HTTP/1.1 keep-alive có thể giữ connection mở sau khi một message **đã hoàn tất bằng CL/chunked**; lúc này không cần chờ FIN.

### Vì sao parser H1 không được “đọc đến lúc idle”?

Nếu parser thấy `Content-Length: 1000` rồi mới nhận 800 byte và connection vẫn mở, việc im lặng trong vài giây **không thay thế** 200 byte còn thiếu. Timeout có thể khiến ứng dụng từ bỏ chờ, nhưng kết quả phải là **timeout/incomplete**, không được rút CL về 800.

## 15. Timeout, EOF, reset và hủy chủ động: bốn nguyên nhân khác nhau

| Hiện tượng | Nguồn thường gặp | Nên phân loại |
|---|---|---|
| **Idle/read timeout** | Chờ body lâu hơn giới hạn | Timeout khi body chưa hoàn tất |
| **Overall request deadline** | Tổng request/response vượt SLA | Deadline exceeded; kết quả nghiệp vụ có thể chưa chắc chắn |
| **EOF sớm** | Peer đóng connection trước số byte expected | Premature EOF / incomplete message |
| **Connection reset** | TCP RST, proxy/origin hủy | Transport error; kiểm tra byte đã nhận |
| **Client cancellation** | User rời trang, `AbortController.abort()`, đóng stream | Intentional cancellation; không tự coi server error |
| **Stream reset H2/H3** | Hủy/lỗi trong stream | Stream incomplete nếu chưa có completion hợp lệ |

### Điểm quan trọng về HTTP statuses

Các mã `400`, `408`, `413`, `502`, `504` có thể xuất hiện trong một số tình huống nhưng **không phải ánh xạ 1–1** với một nguyên nhân:

- `400 Bad Request`: có thể do request malformed/framing không hợp lệ được phát hiện và server tạo response.
- `408 Request Timeout`: server có thể tạo khi không nhận request hoàn chỉnh trong thời hạn.
- `413 Content Too Large`: server từ chối content vượt giới hạn.
- `502 Bad Gateway`: gateway nhận response không hợp lệ từ upstream hoặc không thể hoàn tất vai trò trung gian theo tình huống.
- `504 Gateway Timeout`: gateway không nhận phản hồi cần thiết từ upstream trong thời hạn.

**Nếu kết nối đứt trước HTTP response hợp lệ, có thể không có status code nào.** Tránh tự viết code gán mọi lỗi socket = 500 hoặc mọi timeout = 504.

### Timeout không nói server đã commit hay chưa

Đối với `POST /v1/orders`, server có thể đã commit đơn hàng nhưng response đến client bị ngắt. Từ exception phía client **không suy được** “đơn chắc chắn chưa tồn tại”.

## 16. Response status và body có thể tới ở hai thời điểm khác nhau

Một HTTP client có thể nhận headers sớm rồi đọc body theo luồng.

```mermaid
sequenceDiagram
    participant C as Java/Browser client
    participant G as Gateway
    participant S as Origin server
    C->>G: GET /v1/reports/R-42/download
    G->>S: GET upstream
    S-->>G: 200 OK + Content-Length: 100000
    G-->>C: Headers 200 OK
    Note over C: Client biết status, chưa nhận đủ content
    S-->>G: 60000 byte content
    G-->>C: Một phần content
    S--xG: Ngắt kết nối / lỗi giữa body
    Note over C,G: Response chưa đầy đủ dù đã có 200
```

Sau khi headers đã được gửi xuống client, gateway thường **không thể đổi status line `200` thành `502` trong cùng response đã bắt đầu**. Nó có thể hủy stream, đóng connection hoặc thực hiện xử lý lỗi theo khả năng của protocol.

### Vì sao cần phân biệt status success và stream success?

Một downloader có thể tạo file `report.csv` ngay sau `200` nhưng chưa nhận đủ bytes. Nếu file này được công bố cho người dùng khi stream fail, họ sẽ nhận **tệp bị cắt**. Hãy ghi vào **file tạm**, xác minh hoàn chỉnh rồi mới công bố/đổi tên nguyên tử khi điều kiện hệ thống cho phép.

## 17. Upload chưa đủ: từ client tới origin có thể hỏng ở nhiều hop

Đường đi thực tế có thể gồm:

```mermaid
flowchart LR
    C["Client upload"] --> P["Edge proxy"]
    P --> G["API gateway"]
    G --> O["Origin HTTP server"]
    O --> A["Handler/storage"]
```

Một request khai `Content-Length: 5000000` có thể:

- Bị client hủy sau 2 MiB, edge phát hiện request body incomplete.
- Được edge buffer đầy đủ rồi forward lại origin với framing mới.
- Được gateway chuyển từ HTTP/2 stream sang HTTP/1.1 chunked.
- Bị origin timeout giữa body dù edge trước đó đã nhận đủ; cần xác định **hop nào** xảy ra lỗi.

**Đừng chỉ nhìn một header từ browser rồi suy upstream origin cũng thấy đúng header đó.** Gateway có thể reframe, giải nén hoặc buffer; khi điều tra phải log version, framing, bytes, connection state **theo hop**.

### Nếu request chưa hoàn chỉnh, business handler có nên được gọi?

Thiết kế tốt nên để HTTP parser/ingress xác minh framing và giới hạn trước khi xem request body là hoàn chỉnh. Một số framework cho phép handler **stream nội dung sớm**; khi đó handler có thể đã tiêu thụ một phần bytes trước khi biết stream fail. Các side effects này cần **staging, rollback hoặc idempotent operations**, không dựa vào giả định “handler chỉ chạy sau toàn body”.

## 18. `Expect: 100-continue` và server từ chối upload sớm

HTTP/1.1 client có thể gửi headers trước:

```http
POST /v1/files HTTP/1.1
Host: api.shop.example
Content-Length: 5000000
Content-Type: application/octet-stream
Expect: 100-continue

```

Server có thể trả `100 Continue` để client tiếp tục gửi body hoặc trả **response cuối** từ sớm nếu không chấp nhận request, ví dụ do authentication/size policy.

**Phân biệt hai trường hợp:**

1. **Request thật sự hỏng**: client dự kiến gửi N byte nhưng đã bắt đầu gửi và bị ngắt trước N. HTTP parser có thể kết luận request incomplete.
2. **Early rejection có chủ đích**: server quyết định từ chối dựa trên headers trước khi toàn bộ body được gửi và đóng/hủy phù hợp. Đây không tự động là bằng chứng client “lỗi CL” hay phải gửi nốt body mới được nhận response lỗi.

`100 Continue` **không có response body** và không phải status cuối của exchange. Nó cũng **không thay thế** quy tắc CL/chunked khi truyền request body.

### Tránh treo hai phía

Nếu client chờ response trước khi gửi body, server lại chờ đủ CL bytes trước khi gửi bất kỳ tín hiệu nào, hai bên có thể chờ tới timeout. Các HTTP clients chuẩn quản lý cơ chế Expect và thời hạn; không nên tự viết trình điều khiển đợi “100 mãi mãi”.

## 19. `Content-Encoding: gzip/br`: HTTP đủ byte vẫn có thể decode lỗi

Một response có thể khai:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 120

[120 byte gzip hợp lệ hoặc không hợp lệ]
```

Dòng trong ngoặc vuông chỉ là chú thích, **không phải raw 120 byte**.

Giả sử HTTP parser đã đọc đúng **120 byte** theo CL. Khi đó nó có thể kết luận **HTTP message framing hoàn tất**. Nhưng nếu các byte gzip bị hỏng, thiếu gzip trailer hoặc checksum không khớp, **gzip decoder vẫn có thể báo lỗi**.

| Kiểm tra | Kết quả có thể xảy ra |
|---|---|
| Đọc đủ 120 byte theo CL | PASS |
| Gzip decoder hợp lệ | FAIL |
| JSON parser nhận dữ liệu | Không thể hoặc FAIL |
| Business result hoàn chỉnh | Chưa được xác nhận |

### Nếu vừa thiếu HTTP bytes vừa thiếu gzip trailer?

Đó có thể là **hai lỗi quan sát ở các lớp liên quan**. Log cần ghi rõ cái gì phát hiện trước: incomplete HTTP framing hay decoder error. Không chỉ log `JSON parse failed` rồi bỏ mất nguyên nhân kết nối bị cắt.

### Chú ý auto-decompression

Browser `fetch` thường tự giải content coding cho JavaScript. Một số HTTP clients cũng hỗ trợ automatic decompression theo cấu hình. **Content-Length của response gzip**, nếu có, mô tả encoded content bytes; `response.text().length` hoặc số bytes sau giải nén **không nhất thiết bằng CL**. Đừng phát hiện “thiếu bytes” bằng cách so hai đại lượng khác tầng.

## 20. UTF-8, JSON, NDJSON và CSV: message complete vẫn chưa đủ

### UTF-8 và ký tự bị cắt

Ký tự `ổ` thường dùng **3 byte UTF-8**. Nếu stream ngắt sau byte đầu tiên của ký tự, decoder UTF-8 strict phải báo lỗi khi kết thúc thay vì coi một ký tự thay thế là dữ liệu hợp lệ. Với streaming decoder, phải giữ state giữa các buffers.

### JSON document bị thiếu dấu đóng

Ví dụ:

```text
{"id":"O-501","status":"paid"
```

Nếu HTTP framing đã hoàn tất với đúng số byte này, parser JSON vẫn báo **invalid/incomplete JSON document**. Đây là lỗi representation; không nhất thiết là lỗi HTTP CL.

### NDJSON mới có vài records

```text
{"id":"O-501","status":"paid"}\n
{"id":"O-502","status":"ship
```

Record đầu hợp lệ, record hai chưa hoàn chỉnh. Một NDJSON parser cần giữ partial line, phát hiện EOF và áp chính sách contract. Nếu HTTP framing complete mà dòng cuối không LF, có hệ thống vẫn cho phép final line; nhưng **JSON parse phải hợp lệ** và contract phải nói rõ chính sách đó.

### CSV nhiều dòng

Một CSV record có trường được quote chứa newline, nên **một dòng vật lý không luôn là một record**. Truncated response có thể làm field chưa đóng quote dù nhiều lần `readLine()` đã thành công.

**Kết luận:** chỉ có HTTP status và number of bytes **không đủ** để xác thực một JSON array, NDJSON stream, CSV file hoặc report có đúng dữ liệu mong đợi.

## 21. Dấu kết thúc nghiệp vụ, record count và checksum

Với API streaming, định nghĩa rõ tín hiệu kết thúc nghiệp vụ:

```text
{"type":"record","id":"O-501"}
{"type":"record","id":"O-502"}
{"type":"end","count":2,"version":"r42-v3"}
```

Client có thể xác minh:

1. HTTP message/stream **kết thúc hợp lệ**.
2. Các dòng đều parse được JSON theo schema.
3. Có đúng **một end marker hợp lệ** ở vị trí cuối theo contract.
4. Số records nhận được khớp `count` và snapshot/version nếu yêu cầu.
5. Checksum/chữ ký nghiệp vụ nếu contract cần kiểm tra nội dung, và được xác minh bằng thuật toán/key phù hợp.

### Không đồng nhất footer với last chunk

Trong HTTP/1.1 chunked, last chunk `0` là một dấu kết thúc **framing**. Còn `{"type":"end"}` là **dữ liệu ứng dụng**. Một response có last chunk đầy đủ nhưng thiếu end marker là HTTP-complete **nhưng business-incomplete** theo contract.

### Checksum của content coding không phải chữ ký nghiệp vụ

Gzip có checksum/trailer để phát hiện một số lỗi byte, nhưng không phải bằng chứng rằng 1.000 rows dự kiến đã được sinh ra hay nguồn dữ liệu là bên đáng tin. Nếu có yêu cầu audit hoặc chống sửa đổi nội dung, dùng cơ chế toàn vẹn/xác thực phù hợp ở tầng nghiệp vụ.

## 22. Cache không được biến một response thiếu body thành bản hoàn chỉnh

Một cache có thể nhận:

```http
HTTP/1.1 200 OK
ETag: "report-r42-v3"
Cache-Control: public, max-age=60
Content-Length: 100000
Content-Type: application/octet-stream

[mới 60000 byte rồi connection bị ngắt]
```

**Không được phục vụ 60.000 byte này như thể stored complete representation 100.000 byte** chỉ vì headers có `200` hoặc `max-age=60`. HTTP caches có quy tắc đối với partial/incomplete responses; một cache phù hợp có thể lưu phần chưa hoàn chỉnh trong điều kiện nhất định để hoàn thiện bằng range request, nhưng **không được mạo nhận rằng bản lưu đã hoàn chỉnh**.

### ETag và Range khi muốn tải tiếp

Nếu hệ thống hỗ trợ range:

```http
GET /v1/files/F-42 HTTP/1.1
Host: api.shop.example
Range: bytes=60000-
If-Range: "report-r42-v3"

```

Client cần kiểm tra status `206 Partial Content`, `Content-Range`, validator, total size và bytes thực nhận. Nếu server trả `200 OK` toàn bộ, **không** nối bừa response mới vào 60.000 byte cũ.

### Khi có `Content-Encoding`

Range byte offsets áp dụng lên **selected encoded representation**. Nếu response trước là gzip, **offset bytes gzip không đồng nghĩa vị trí byte trong JSON đã giải nén**. Chỉ resume đúng variant với validator phù hợp; không ghép gzip và identity chunks tùy tiện.

## 23. Redirect và content negotiation: nhiều HTTP responses không phải một body

Client GET một URL, nhận `307 Temporary Redirect`, sau đó GET URI mới. Đây là **hai HTTP exchanges/responses**, mỗi response có framing và thời hạn riêng.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Target server
    C->>G: GET /v1/reports/R-42
    G-->>C: 307 Location: /v2/reports/R-42
    C->>S: GET /v2/reports/R-42
    S-->>C: 200 + Content-Length: N
    S-->>C: Body chưa đủ N byte rồi lỗi
    Note over C: Redirect thành công không cứu final body incomplete
```

**Không cộng Content-Length từ response redirect vào length của final response.** Browser/client có thể tự theo redirect, nên số network requests thực khác số lệnh gọi API mà code nhìn thấy.

### Negotiation ảnh hưởng bytes mong đợi

`Accept: application/json`, `Accept-Language` và `Accept-Encoding: gzip, br` có thể dẫn tới **những selected representations khác nhau**. Content-Length của gzip không bằng số byte JSON identity sau giải nén; khi chẩn đoán mismatch cần đối chiếu đúng coding, `Vary`, ETag và HTTP version.

## 24. Proxy/API gateway phải phân biệt lỗi upstream trước và sau khi forward headers

Một gateway có thể tạo `502`/`504` nếu upstream lỗi **trước khi response headers được forward**. Nhưng nếu gateway đã phát `200 OK` và một phần body xuống client, nó thường không thể thay status trong cùng response.

| Thời điểm lỗi | Gateway có thể làm gì? | Client cần làm gì? |
|---|---|---|
| Chưa nhận headers từ upstream | Có thể phát status gateway error theo hợp đồng | Phân biệt HTTP error với transport |
| Đã nhận upstream headers nhưng chưa gửi downstream headers | Có thể chọn status phù hợp trong một số kiến trúc | Không suy kết quả nghiệp vụ từ status đơn lẻ |
| Đã forward `200` và một phần body | Hủy/đóng downstream stream, log nguyên nhân | Không xem response là hoàn chỉnh |
| H2/H3 stream bị reset giữa content | Propagate lỗi/hủy theo protocol | Đánh dấu incomplete, không giữ cache hoàn chỉnh |
| Client chủ động cancel | Ngừng/giải phóng upstream nếu có thể | Không retry tự động như lỗi server nếu user không yêu cầu |

### Reframing

Gateway chuyển H2/H3 sang HTTP/1.1 phải tạo **framing H1 hợp lệ** (CL đúng hoặc chunked), không gửi `Transfer-Encoding: chunked` trong HTTP/2/H3. Nếu giải nén/chuyển mã hóa content, nó phải cập nhật Content-Length/Content-Encoding/validator phù hợp.

### Cẩn thận với connection pooling

Sau một response H1 có framing mâu thuẫn hoặc incomplete, **không đưa connection về pool tái sử dụng như một connection sạch**. Byte dư/thiếu có thể làm request–response mapping lệch nhau ở các lượt sau.

## 25. Java 11+ HttpClient: đọc toàn bộ và nhận diện response bị cắt

Java `java.net.http.HttpClient` hỗ trợ gửi request và nhận body bằng nhiều handlers. Với response nhỏ, `BodyHandlers.ofByteArray()` thuận tiện vì `client.send(...)` chỉ trả kết quả khi body handler đã hoàn thành.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class CompleteBodyClient {
    public static void main(String[] args) throws InterruptedException {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8111/bad-cl"))
            .timeout(Duration.ofSeconds(8))
            .GET()
            .build();

        try {
            HttpResponse<byte[]> response = client.send(
                request, HttpResponse.BodyHandlers.ofByteArray());
            System.out.println("HTTP status: " + response.statusCode());
            System.out.println("Body bytes: " + response.body().length);
        } catch (IOException error) {
            // Có thể là premature EOF, reset, timeout hoặc lỗi I/O khác.
            // Exception class/message cụ thể phụ thuộc JDK/transport.
            System.err.println("Response not completed: " +
                error.getClass().getSimpleName());
        }
    }
}
```

### Tại sao dùng `byte[]` mà không `String` ở ví dụ này?

- Khi quan sát CL, cần phân biệt số **bytes** với số ký tự Unicode.
- `BodyHandlers.ofString()` còn thêm bước giải mã charset; một lỗi UTF-8 có thể tạo triệu chứng riêng.
- Trong ví dụ server ở mục 27, body toàn ASCII nên dễ đếm.
- `ofByteArray()` vẫn **buffer toàn body trong RAM**, chỉ dùng cho nội dung nhỏ có giới hạn.

**Cảnh báo:** không nên dựa vào một tên exception chính xác như `EOFException` cho tất cả implementations. Thư viện có thể ném những IOException subtype khác nhau hoặc lỗi ngay ở request/connection stage; ứng dụng cần xử lý theo loại và trạng thái operation.

## 26. Java: đọc `InputStream` mà không đánh dấu hoàn tất quá sớm

Với payload lớn, `BodyHandlers.ofInputStream()` cho phép Java code đọc tăng dần và kiểm soát giới hạn:

```java
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class StreamingBodyClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .build();
        HttpRequest req = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8111/bad-chunk"))
            .timeout(Duration.ofSeconds(8))
            .GET()
            .build();

        HttpResponse<InputStream> response = client.send(
            req, HttpResponse.BodyHandlers.ofInputStream());

        // Status/headers có thể đã tới, nhưng body chưa được đọc xong.
        System.out.println("Status: " + response.statusCode());
        long total = 0;
        boolean completed = false;

        try (InputStream body = response.body()) {
            if (response.statusCode() != 200) {
                throw new IOException(
                    "Unexpected status " + response.statusCode());
            }
            byte[] buf = new byte[4096];
            int n;
            while ((n = body.read(buf)) != -1) {
                total += n;
                if (total > 1024 * 1024) {
                    throw new IOException("Demo response too large");
                }
                // Chỉ xử lý/ghi bytes vào tệp .part tạm.
            }
            completed = true; // HTTP stream qua client đã đọc đến end.
        } catch (IOException error) {
            System.err.println("Read failed after " + total + " bytes");
            System.err.println(error.getClass().getSimpleName());
        }

        if (completed) {
            System.out.println("HTTP body read completed");
            // Nếu cần công bố dữ liệu, kiểm tra thêm checksum/schema/count.
        } else {
            System.out.println("Do not publish partial body");
        }
    }
}
```

### Hai chú ý quan trọng

1. `client.send(...ofInputStream())` có thể trả `HttpResponse<InputStream>` khi **headers đã nhận nhưng stream chưa tiêu thụ xong**. Lỗi body có thể phát sinh **sau đó**, trong vòng `read()`. Vì vậy `statusCode() == 200` không đủ để set `completed=true`.
2. Dòng `completed=true` chỉ đánh dấu tầng **HTTP client stream đã được đọc tới end mà không báo lỗi**. Với H1 close-delimited, điều này vẫn **không chứng minh số records nghiệp vụ**. Với gzip/br, còn phải decode/validate đúng tầng.

Với body lớn, tránh giữ tất cả bytes trong RAM; dùng output file tạm, max bytes, cancellation và các quy tắc cleanup. Tránh so CL **encoded** với `total` đã **decoded** nếu HTTP client tự giải content coding.

## 27. Java localhost server: bốn kết quả truyền tải để so sánh

Server thử nghiệm sau chỉ lắng nghe `127.0.0.1:8111`. Nó cố ý tạo bốn response HTTP/1.1:

| Path | Framing | Byte body thực | Kỳ vọng |
|---|---|---:|---|
| `/ok` | `Content-Length: 5` | 5 byte `hello` | Hoàn chỉnh |
| `/bad-cl` | `Content-Length: 12` | 5 byte `hello` | **Incomplete** |
| `/bad-chunk` | `Transfer-Encoding: chunked` | Chunk chứa `hello` nhưng thiếu last chunk | **Incomplete** |
| `/close-delimited` | Không CL/TE, `Connection: close` | 5 byte `hello` | HTTP framing có thể hoàn tất; nghiệp vụ không tự được bảo đảm |

### Source code tối giản

```java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public class TruncatedHttpDemoServer {
    public static void main(String[] args) throws Exception {
        try (ServerSocket server = new ServerSocket(
                8111, 20, InetAddress.getByName("127.0.0.1"))) {
            System.out.println("Demo http://127.0.0.1:8111/");
            while (true) { // Dừng thủ công bằng Ctrl+C.
                try (Socket socket = server.accept()) {
                    socket.setSoTimeout(4000);
                    BufferedReader reader = new BufferedReader(
                        new InputStreamReader(
                            socket.getInputStream(),
                            StandardCharsets.US_ASCII));

                    String requestLine = reader.readLine();
                    if (requestLine == null) continue;

                    // Chỉ là demo một-request-một-connection:
                    // không dùng parser này cho production hoặc Internet.
                    String header;
                    int headerCount = 0;
                    while ((header = reader.readLine()) != null
                            && !header.isEmpty()) {
                        if (++headerCount > 100) {
                            throw new IllegalStateException(
                                "Too many request headers");
                        }
                    }
                    if (header == null) continue;

                    OutputStream out = socket.getOutputStream();
                    String path = requestLine.split(" ")[1];

                    if ("/ok".equals(path)) {
                        send(out,
                            "HTTP/1.1 200 OK\r\n" +
                            "Content-Type: text/plain\r\n" +
                            "Content-Length: 5\r\n" +
                            "Connection: close\r\n\r\n",
                            "hello");
                    } else if ("/bad-cl".equals(path)) {
                        send(out,
                            "HTTP/1.1 200 OK\r\n" +
                            "Content-Type: text/plain\r\n" +
                            "Content-Length: 12\r\n" +
                            "Connection: close\r\n\r\n",
                            "hello"); // Cố tình thiếu 7 body bytes.
                    } else if ("/bad-chunk".equals(path)) {
                        send(out,
                            "HTTP/1.1 200 OK\r\n" +
                            "Content-Type: text/plain\r\n" +
                            "Transfer-Encoding: chunked\r\n" +
                            "Connection: close\r\n\r\n",
                            "5\r\nhello\r\n");
                        // Cố tình KHÔNG gửi last chunk "0\r\n\r\n".
                    } else if ("/close-delimited".equals(path)) {
                        send(out,
                            "HTTP/1.1 200 OK\r\n" +
                            "Content-Type: text/plain\r\n" +
                            "Connection: close\r\n\r\n",
                            "hello");
                    } else {
                        send(out,
                            "HTTP/1.1 404 Not Found\r\n" +
                            "Content-Length: 0\r\n" +
                            "Connection: close\r\n\r\n",
                            "");
                    }
                } // Socket đóng sau response trong mọi nhánh.
            }
        }
    }

    private static void send(
            OutputStream out, String headers, String body)
            throws Exception {
        out.write(headers.getBytes(StandardCharsets.US_ASCII));
        out.write(body.getBytes(StandardCharsets.US_ASCII));
        out.flush();
    }
}
```

**Mục đích duy nhất của các response sai** là giúp quan sát **premature EOF/truncation trong môi trường cô lập trên loopback**. Không dùng server mẫu để phục vụ người dùng thật, không gửi dữ liệu mơ hồ tới hạ tầng mà bạn không sở hữu/có quyền thử nghiệm. Parser request ở đây được giản lược, không có authentication, TLS, giới hạn request-line size, concurrency, logging/redaction hoặc hardening của production.

### Chạy trong môi trường test

```bash
javac TruncatedHttpDemoServer.java
java TruncatedHttpDemoServer
```

Server không mở cổng ra Internet vì bind `127.0.0.1`, nhưng chỉ nên chạy ở môi trường thực hành được phép và dừng bằng `Ctrl+C`. Nó xử lý tuần tự một request/connection, không hỗ trợ keep-alive.

### Điều cần dự đoán trước khi gọi client

- `/ok` trả đủ 5 byte; client có thể đọc thành `hello`.
- `/bad-cl` trả 5/12 byte; client chuẩn **không nên báo full success**.
- `/bad-chunk` thiếu last chunk; client chuẩn **không nên báo full success** dù đã thấy `hello`.
- `/close-delimited` có thể được client coi là **response hoàn tất theo HTTP framing** sau EOF, dù không biết bên gửi định có thêm dữ liệu hay không.

## 28. `curl`: nhìn thấy premature EOF mà không đoán từ `200`

Khi server test ở mục 27 đang chạy, mở terminal khác:

```bash
# Response hợp lệ: status 200, đủ 5 byte.
curl --http1.1 -v http://127.0.0.1:8111/ok

# Body thực chỉ 5 byte dù khai 12.
curl --http1.1 -v http://127.0.0.1:8111/bad-cl

# Thiếu last chunk.
curl --http1.1 -v http://127.0.0.1:8111/bad-chunk

# Không CL/TE: EOF định ranh giới response.
curl --http1.1 -v http://127.0.0.1:8111/close-delimited
```

Trên Windows PowerShell 5.1, `curl` có thể là alias của `Invoke-WebRequest`; để dùng đúng curl binary:

```powershell
curl.exe --http1.1 -v http://127.0.0.1:8111/ok
curl.exe --http1.1 -v http://127.0.0.1:8111/bad-cl
curl.exe --http1.1 -v http://127.0.0.1:8111/bad-chunk
curl.exe --http1.1 -v http://127.0.0.1:8111/close-delimited
```

### Phải quan sát điều gì?

1. **HTTP status:** có thể thấy `200 OK` ở cả bốn đường dẫn.
2. **Framing field:** `Content-Length`, `Transfer-Encoding: chunked` hay không có cả hai.
3. **Bytes thực:** so với length expected trong từng trường hợp.
4. **curl exit status:** một số response không hoàn chỉnh thường gây **non-zero exit**, nhưng thông báo/exit code chính xác có thể khác theo loại lỗi và phiên bản.
5. **Nội dung một phần:** curl có thể đã in ra `hello` trước khi báo lỗi; điều đó **không làm request thành công**.

Với `Content-Length` chưa đủ, curl thường có thể báo lỗi kiểu *transfer closed with bytes remaining* (một số phiên bản dùng mã `18`), nhưng **đừng hardcode phụ thuộc vào một câu chữ chính xác của log**. Dùng `curl --write-out` và kiểm tra exit code, status, headers và bytes thật.

### Không dùng `-I` để mô phỏng GET thiếu body

`curl -I` gửi HEAD; HEAD **không có response body** ngay cả khi metadata có CL. Muốn kiểm nghiệm incomplete GET response thì phải dùng GET như các lệnh trên.

## 29. Browser Fetch: response đã có headers nhưng `text()` vẫn có thể lỗi

Trong browser, `fetch()` có thể resolve thành đối tượng `Response` khi đã nhận headers. **Không có nghĩa body đã hoàn tất**.

```javascript
async function readCompleteText(url, signal) {
  let response;
  try {
    response = await fetch(url, { signal });
  } catch (error) {
    // Có thể DNS/TLS/network error hoặc user abort trước headers.
    throw new Error("Không nhận được HTTP response", { cause: error });
  }

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  try {
    // Body có thể reject nếu stream bị cắt/reset khi đang tải.
    return await response.text();
  } catch (error) {
    throw new Error("Không đọc trọn response body", { cause: error });
  }
}

const controller = new AbortController();
readCompleteText("/v1/reports/R-42", controller.signal)
  .then(text => console.log("Complete text:", text.length))
  .catch(error => console.error(error));

// Khi người dùng hủy thao tác:
// controller.abort();
```

### Điểm cần hiểu

- `response.ok` chỉ nói status thuộc dải thành công, không kiểm chứng đầy đủ body.
- `response.text()`/`response.arrayBuffer()`/`response.json()` có thể thất bại **sau khi** `fetch()` đã resolve nếu đọc body gặp lỗi.
- `response.json()` còn có thể thất bại vì **JSON sai cú pháp** ngay cả khi HTTP framing đã hoàn tất.
- Nếu server đóng response H1 close-delimited hợp lệ sau dữ liệu ngắn, browser có thể coi response đã hoàn tất và trả text ngắn; app cần business end marker/count.
- `AbortController.abort()` là cancellation từ phía client, không chứng minh server đã trả `500` hay chưa commit nghiệp vụ.

### Content-Length và automatic decompression

Browser có thể tự giải `Content-Encoding: gzip/br` trước khi đưa body tới JavaScript. Vì vậy **không so** `response.text().length` với `Content-Length` của response đã nén để suy “thiếu byte”. Parser HTTP/browser mới là tầng kiểm tra content length theo protocol; app kiểm tra decoded content và contract.

## 30. Retry sau khi mất kết nối: hành vi an toàn phụ thuộc method

Khi request–response bị ngắt, không phải lúc nào “thử lại ngay” cũng đúng. **HTTP idempotency**, operation side effects và thời điểm server commit đều quan trọng.

| Tình huống | Có thể thử lại? | Điều cần kiểm tra |
|---|---|---|
| `GET` sản phẩm bị reset trước khi có body | Thường có thể, theo policy | Cùng resource version, deadline, rate limit |
| `HEAD` kiểm tra metadata thất bại | Thường có thể | Không chờ response body |
| `GET` download nửa file | Có thể GET lại hoặc resume hợp đồng | `Range`/`If-Range`/ETag và checksum |
| `POST` tạo đơn, timeout trước response | **Không tự retry tùy tiện** | Server có thể đã tạo đơn; idempotency key/status lookup |
| `PUT` idempotent semantics, response bị cắt | Có thể retry theo contract | Precondition/ETag, version, business effect |
| `POST` upload nhiều phần | Tùy giao thức upload | Session ID, offset, checksum từng phần |
| SSE stream đứt | Có thể reconnect | Last-Event-ID/sequence, dedup và state |
| NDJSON báo cáo stream đứt | Tùy API | Cursor/snapshot và records đã xử lý |

### POST có thể đã thành công dù response fail

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Order service
    participant DB as Database
    C->>S: POST /v1/orders, Idempotency-Key K-42
    S->>DB: Commit order O-501
    DB-->>S: Commit OK
    S-->>C: 201 Created + response headers
    S--xC: Body/connection bị ngắt
    Note over C: Không biết chắc order đã được tạo từ body lỗi
    C->>S: Tra cứu kết quả theo contract / retry với cùng key
    Note over C,S: Không dùng một idempotency key mới để tạo đơn thứ hai
```

**Idempotency key chỉ có tác dụng nếu server triển khai và lưu kết quả theo key.** Header tự phát minh không bảo đảm không tạo đơn trùng. Cần định nghĩa scope, request equivalence, TTL, xử lý concurrent duplicates và response replay theo hợp đồng.

### Retry GET cũng không phải vô hạn

GET an toàn/idempotent không có nghĩa retry không tốn chi phí. Cần overall deadline, exponential backoff nếu phù hợp, giới hạn số lần, tôn trọng `429`/`Retry-After` khi có, và tránh làm upstream đang lỗi thêm quá tải.

## 31. Import/streaming: xử lý dữ liệu một phần mà không công bố kết quả sai

Giả sử client đang nhận 1.000 NDJSON records từ API. Sau 600 records, stream lỗi. Nếu client đã ghi cả 600 vào bảng chính và hiển thị “đã nhập thành công”, hệ thống có thể sai cả khi HTTP parser phát hiện lỗi đúng.

### Mẫu staging

```mermaid
flowchart TD
    A["Nhận stream HTTP"] --> B["Parse record và validate"]
    B --> C["Ghi vào staging theo job/import ID"]
    C --> D{"HTTP stream và business footer đầy đủ?"}
    D -- "Không" --> E["Mark FAILED / cleanup / cho phép resume"]
    D -- "Có" --> F["Kiểm tra count, checksum, version"]
    F --> G{"Hợp lệ?"}
    G -- "Không" --> E
    G -- "Có" --> H["Commit hoặc publish dữ liệu theo thiết kế"]
```

**Staging không nhất thiết là một database transaction khổng lồ**. Với file lớn, có thể dùng các partitions/batches được gắn import ID, rồi cập nhật trạng thái dataset từ `IN_PROGRESS` sang `READY` khi validation đạt.

### Các phương án xử lý

| Cách làm | Điểm mạnh | Cảnh giác |
|---|---|---|
| Ghi file `.part`, verify rồi rename | Tránh phục vụ file chưa đủ | Rename atomically tùy filesystem; cleanup khi lỗi |
| Staging DB/import job | Cho phép validate count/checksum trước publish | Tài nguyên staging, TTL/cleanup |
| Idempotent upsert theo record ID | Retry không dễ tạo trùng | Version/conflict và thứ tự events |
| Cursor/checkpoint | Resume từ phần đã commit | Cursor cần ràng buộc snapshot/expiry |
| Toàn bộ một transaction | All-or-nothing rõ ràng | Transaction dài/lock và bộ nhớ |
| Compensating action | Hữu ích khi không thể transaction toàn cục | Phức tạp, không luôn đảo ngược mọi side effect |

### “Đã xử lý 600 record” là metric gì?

Phân biệt rõ:

- `records_parsed`: đã parse hợp lệ.
- `records_validated`: đã qua schema và business rules.
- `records_staged`: đã ghi vào vùng tạm.
- `records_committed`: đã được công bố/ghi chính thức.

Một incomplete stream có thể có `records_parsed = 600` nhưng `records_committed = 0` theo thiết kế staging. Đó là hành vi hợp lý hơn việc đồng nhất hai bộ đếm.

## 32. Observability: log điều gì để tìm lỗi chính xác?

Khi thấy “client báo tải thiếu” hoặc “gateway timeout”, cần xác định **lỗi xảy ra ở chặng nào** và **tầng nào**.

| Trường telemetry | Mục đích |
|---|---|
| `request_id` / `correlation_id` | Ghép các log cùng exchange qua client/gateway/origin |
| `http_version_ingress/egress` | Biết có H2/H3 → H1 downgrade hay không |
| `method`, `route`, `response_status` | Xác định no-body exceptions và handler |
| `framing_mode` | CL/chunked/stream/close-delimited |
| `declared_content_length` | Số bytes expected khi field có nghĩa |
| `actual_encoded_content_bytes` | Số bytes content thực nhận tại tầng đo |
| `decoded_content_bytes` | Bytes sau content decoding |
| `chunk_end_seen` / `stream_end_seen` | Dấu kết thúc framing hợp lệ |
| `connection_end_reason` | FIN/RST/timeout/cancel/protocol reset |
| `body_read_error_class` | Phân biệt premature EOF, malformed chunk, decoder error |
| `records_parsed/committed` | Phân biệt partial business progress |
| `business_footer_valid` | Bảo đảm kết thúc hợp đồng |
| `upstream_request_id` / `backend_target` | Truy vị trí gateway phát hiện lỗi |
| `cache_outcome` | Hit/miss/incomplete/validator xử lý |

### Đếm byte phải cùng đơn vị và đúng tầng

Một response có `Content-Encoding: gzip`, `Content-Length: 30000`, sau khi giải nén thành 100.000 byte JSON. Nếu dashboard thấy `decoded_content_bytes = 100000` **không phải** mismatch so với CL=30000. Phải so **encoded content bytes** với CL khi field có ngữ nghĩa.

### Không biến debug thành rò rỉ dữ liệu

Không in raw `Authorization`, `Cookie`, toàn bộ body đơn hàng hoặc các identifiers nhạy cảm vào log. Ghi số lượng bytes, loại lỗi, route đã khái quát và correlation ID; dùng trace chi tiết trên môi trường test với dữ liệu giả, quyền truy cập và retention hợp lý.

## 33. Quy trình chẩn đoán từ client đến origin

```mermaid
flowchart TD
    A["Client báo body ngắn/lỗi đọc/timeout"] --> B{"Có HTTP headers/status hợp lệ chưa?"}
    B -- "Chưa" --> C["Kiểm tra DNS, TCP, TLS, proxy, deadline trước response"]
    B -- "Có" --> D{"Response method/status vốn có body?"}
    D -- "Không" --> E["HEAD/1xx/204/304/CONNECT: không đọc body giả"]
    D -- "Có" --> F["Xác định HTTP version và framing ở hop đó"]
    F --> G{"H1 có CL/chunked, hay H2/H3 stream?"}
    G -- "CL" --> H["So actual encoded bytes với CL"]
    G -- "Chunked" --> I["Kiểm tra đủ chunks và last chunk/trailers"]
    G -- "H2/H3" --> J["Kiểm tra stream end, reset, CL consistency"]
    G -- "Close-delimited" --> K["EOF có thể hợp lệ, nhưng cần business checksum/count"]
    H --> L{"Framing complete?"}
    I --> L
    J --> L
    K --> M["Validate content coding, parse và business completeness"]
    L -- "Không" --> N["Báo incomplete/malformed; không công bố kết quả"]
    L -- "Có" --> M
    M --> O{"Representation và contract hợp lệ?"}
    O -- "Không" --> P["Decode/parse/business incomplete, xử lý riêng"]
    O -- "Có" --> Q["Xác nhận dữ liệu hoàn chỉnh theo hợp đồng"]
```

### Bước 1 — Biết lỗi tới từ request hay response

Request upload thiếu bytes và response download thiếu bytes có cùng khái niệm framing nhưng trách nhiệm khác nhau. Client không thể suy hoàn toàn server-side upload progress từ lỗi đọc response.

### Bước 2 — Tách “đã có status” và “đã đọc body xong”

Một đoạn code có thể đã log `status=200` trước khi gặp `IOException` ở body. Cả hai dòng log đều đúng. **Không sửa log để “status=500” sau khi response đã phát**.

### Bước 3 — Kiểm tra exception và termination

Timeout, premature EOF, malformed chunk, H2/H3 stream reset, gzip error và JSON error là những lớp khác nhau. Nếu có cả lỗi liên tiếp, log **nguyên nhân đầu tiên được quan sát** cùng các triệu chứng kế tiếp, không thay hết bằng “JSON parse failed”.

### Bước 4 — Đối chiếu across hops

Client có thể giao tiếp H2 với CDN; CDN dùng H1 chunked với gateway; gateway dùng H2 với origin. Mỗi hop có framing riêng. Muốn xác định server phát thiếu dữ liệu hay gateway cắt, cần đối chiếu actual byte counts và stream end ở từng chặng.

### Bước 5 — Xác minh dữ liệu nghiệp vụ

Nếu HTTP báo hoàn tất nhưng báo cáo chỉ 600/1.000 records, xem log generator, database cursor, end marker và version. Một HTTP message hợp lệ **không chữa được bug trong business generator**.

### Bước 6 — Quyết định retry/recover

Với GET có thể retry có giới hạn. Với POST phải xét idempotency key/lookup. Với file download dùng validator/range đúng; với NDJSON/SSE dùng cursor/sequence IDs và dedup.

## 34. Ma trận kiểm thử tích hợp trong môi trường được phép

Những tình huống sau mô tả **expected behavior**, không phải hướng dẫn gửi payload tấn công vào dịch vụ bên ngoài. Hãy dùng server loopback ở mục 27, mock HTTP clients và môi trường thử nghiệm riêng có quyền truy cập.

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| T1 | H1 response CL=5, body đủ 5 byte | Full body đọc thành công |
| T2 | H1 response CL=12, body chỉ 5 byte rồi EOF | Client báo incomplete, không công bố dữ liệu |
| T3 | H1 response chunked hợp lệ có last chunk | Full body đọc thành công |
| T4 | H1 chunked thiếu last chunk | Incomplete message, không coi EOF là end hợp lệ |
| T5 | Chunk-size A nhưng thực có dưới 10 byte | Incomplete chunk-data |
| T6 | Chunk-size sai grammar/thiếu CRLF | Malformed, từ chối/hủy an toàn |
| T7 | H1 response không CL/TE, EOF sau `hello` | Có thể complete theo framing; business completeness riêng |
| T8 | H1 request CL=N, body gửi dưới N rồi đóng | Server phát hiện incomplete request |
| T9 | H1 request không CL/TE, handler đòi JSON | Framing body=0; ứng dụng có thể báo empty body |
| T10 | Response HEAD có CL mô tả GET | Client không đợi N byte HEAD body |
| T11 | Response `304` có metadata CL hợp lệ | Không parse body 304; cache dùng representation đã lưu |
| T12 | Response `204` không body | Không chờ Content-Length hoặc JSON |
| T13 | H2 DATA kết thúc với stream reset | Body incomplete, không success chỉ vì đã thấy `200` |
| T14 | H2/H3 CL không khớp bytes thực | Nhận diện malformed theo version |
| T15 | Gateway H2→H1 reframe một response hợp lệ | Egress CL/chunked đúng, không TE+CL conflict |
| T16 | Gateway upstream cắt sau khi đã forward `200` | Downstream báo stream lỗi, không thể “đổi status” tùy ý |
| T17 | Gzip HTTP đủ bytes nhưng gzip trailer sai | Decoder báo lỗi, không coi representation valid |
| T18 | NDJSON thiếu end marker hoặc record count | Business-incomplete dù HTTP framing complete |
| T19 | User hủy `fetch` giữa body | Phân loại intentional cancellation, cleanup |
| T20 | POST commit rồi response bị ngắt | Retry/status lookup theo idempotency contract, tránh tạo trùng |
| T21 | GET download bằng Range khi ETag đã đổi | Không ghép dải từ các versions khác nhau |
| T22 | Ứng dụng tự dừng đọc sớm | Không đổ lỗi “server thiếu CL bytes” nếu server vẫn gửi đủ |

### Assertions quan trọng ngoài status code

- **Không chỉ assert `status == 200`**, phải assert đọc/parse toàn body thành công.
- Nếu client dùng response streaming, lỗi ở **giữa vòng đọc** phải dẫn tới trạng thái FAILED/PARTIAL, không phải READY.
- Đảm bảo connection hỏng không được tái sử dụng như một keep-alive connection sạch.
- Chỉ công bố file sau khi length/checksum/version đạt điều kiện thích hợp.
- Nếu có side effects nghiệp vụ, records staged không bị coi là committed khi stream chưa complete.
- Kiểm tra request IDs và counters giúp phân biệt lỗi client, gateway và origin.

## 35. Những nhầm lẫn phổ biến cần tránh

| Nhận định sai | Vì sao sai | Cách hiểu đúng |
|---|---|---|
| “HTTP 200 nghĩa response body đã đủ.” | Status có thể tới trước body | Chờ body handler/stream hoàn tất |
| “Server đóng socket là body CL kết thúc.” | CL yêu cầu đúng N byte | EOF sớm là incomplete |
| “Chunked hết khi FIN.” | Chunked cần last chunk/trailers | Đóng sớm không tương đương last chunk |
| “Nếu JSON hợp lệ thì HTTP message chắc đầy đủ.” | JSON có thể là một phần của report dài | Kiểm tra cả HTTP end và business end |
| “Close-delimited luôn phát hiện cắt cụt.” | EOF là delimiter nên không có expected length | Dùng footer/count/checksum |
| “Request POST không CL thì server chờ EOF.” | H1 request mặc định body 0 khi không CL/TE | Đừng tự áp quy tắc response |
| “HEAD có CL=28 thì thiếu 28 byte body.” | HEAD không có content | CL có thể mô tả hypothetical GET |
| “304 với CL có JSON mới.” | 304 không có body | Dùng stored representation |
| “204 cần gửi Content-Length: 0 để đúng.” | 204 không được gửi CL/TE | Kết thúc tại headers |
| “H2/H3 cũng kết thúc bằng chunk-size 0.” | Dùng stream framing | Phân biệt END_STREAM/QUIC end và reset |
| “RST_STREAM là end thành công.” | Reset là bất thường/hủy | Đánh dấu incomplete nếu chưa completion |
| “TLS close chứng minh toàn bộ JSON hợp lệ.” | TLS và HTTP/content khác tầng | Xác minh từng lớp |
| “Timeout giảm Content-Length về bytes đã nhận.” | Timeout không thay giao thức | Báo timeout/incomplete |
| “Gzip stream hợp lệ chứng minh đủ 1.000 đơn hàng.” | Codec không biết business count | Check end marker/count |
| “So response.text().length với CL gzip được.” | Khác tầng và đơn vị đo | So encoded bytes với CL |
| “GET range=600 resume từ record 600.” | Range dùng bytes, không records | Cursor/sequence hoặc byte offset xác minh |
| “POST lỗi mạng nghĩa server chưa commit.” | Có thể commit rồi response mất | Idempotency/status lookup |
| “Gateway đã forward 200 thì vẫn có thể gửi 500 thay vào giữa body.” | Headers đã gửi thường không thay status | Hủy/đóng stream, log lỗi |
| “Mọi lỗi body phải báo HTTP 500.” | Có thể không có response code | Phân biệt transport/protocol/decoder |
| “Client đọc ít bytes chắc server gửi ít.” | Client có thể cancel/dừng sớm | Đối chiếu log cả hai phía |
| “Cache có thể lưu nửa body như file hoàn chỉnh.” | Làm hỏng stored representation | Tôn trọng quy tắc incomplete cache |
| “Đếm số TCP packets là biết body length.” | TCP phân đoạn tùy ý | Đo content bytes theo HTTP framing |

## 36. Bài tập tự kiểm tra kèm đáp án

### Bài 1 — thiếu byte đơn giản

Response HTTP/1.1 có `Content-Length: 12` nhưng thực nhận `hello` (5 byte) rồi connection close. Thiếu bao nhiêu byte?

**Đáp án:** **7 byte**. Response incomplete dù status là `200 OK`.

### Bài 2 — đóng connection có hợp thức hóa CL không?

Server gửi `Connection: close` kèm `Content-Length: 100`, nhưng chỉ gửi 70 byte. Đây là complete response?

**Đáp án:** Không. `Connection: close` không thay Content-Length; thiếu 30 byte.

### Bài 3 — chunked

Byte stream `5\r\nhello\r\n` rồi EOF, có đủ content `hello`. Đã hoàn chỉnh chunked message chưa?

**Đáp án:** Chưa. Thiếu last chunk `0\r\n\r\n` và kết thúc trailer section.

### Bài 4 — full chunked wire

`5\r\nhello\r\n0\r\n\r\n` có bao nhiêu byte transfer-coded body, và bao nhiêu byte content?

**Đáp án:** **15 byte wire transfer-coded body**, **5 byte content**.

### Bài 5 — hexadecimal

Một chunk khai size `A` (hex) nhưng mới nhận 6 data bytes. Cần tối thiểu bao nhiêu data bytes nữa trước CRLF của chunk?

**Đáp án:** **4 byte**, vì `A` = 10 decimal.

### Bài 6 — request không CL

HTTP/1.1 request POST không có CL/TE. Server có nên chờ client đóng socket để xác định request body?

**Đáp án:** Không. Body length theo framing là 0; nếu API yêu cầu JSON thì báo lỗi theo hợp đồng.

### Bài 7 — response close-delimited

Response không CL/TE gửi 600 dòng và đóng connection. Client có biết server vốn định gửi 1.000 dòng chỉ từ HTTP framing không?

**Đáp án:** Không chắc; EOF có thể là ranh giới hợp lệ. Cần count, footer, checksum hoặc signal nghiệp vụ riêng.

### Bài 8 — HEAD

HEAD `200 OK` trả `Content-Length: 28` mà không có body. Có phải thiếu 28 byte?

**Đáp án:** Không. HEAD không có response content; CL có thể mô tả GET tương ứng.

### Bài 9 — 204

Response `204 No Content` đi kèm JSON `{}` có đúng không?

**Đáp án:** Không. 204 không được tạo response content, và không được gửi CL/TE.

### Bài 10 — 304

Một `304 Not Modified` có `Content-Length: 28` hợp lệ. Client có chờ 28 byte mới sử dụng cached content?

**Đáp án:** Không. 304 không có response body; dùng stored representation theo caching rules.

### Bài 11 — H2 reset

HTTP/2 nhận status 200, hai DATA frames, sau đó `RST_STREAM` trước completion. Có được đánh dấu file đã tải đủ không?

**Đáp án:** Không. Reset khác `END_STREAM` thành công; phải coi stream incomplete theo hoàn cảnh.

### Bài 12 — HTTP/3

Client HTTP/3 thấy QUIC stream reset; có nên đợi last chunk size 0?

**Đáp án:** Không. HTTP/3 không dùng H1 chunked; xử lý QUIC/HTTP/3 stream termination và lỗi.

### Bài 13 — gzip

Client nhận đúng CL gzip bytes, nhưng `GZIPInputStream` ném lỗi CRC. Đây có phải HTTP framing thiếu bytes?

**Đáp án:** Không nhất thiết. HTTP message có thể hoàn tất; lỗi nằm ở **content coding/bytes**.

### Bài 14 — JSON

Server gửi `Content-Length` đúng với chuỗi `{"id":1` rồi kết thúc. HTTP parser có thể PASS nhưng JSON parser báo lỗi không?

**Đáp án:** Có. HTTP framing và JSON grammar là hai tầng độc lập.

### Bài 15 — business footer

NDJSON stream đọc đúng H1 last chunk nhưng thiếu `{"type":"end","count":1000}` theo contract. Có công bố báo cáo hoàn chỉnh?

**Đáp án:** Không. HTTP-complete nhưng business-incomplete.

### Bài 16 — fetch

`fetch()` đã trả `Response` có status 200, rồi `response.text()` reject. Có mâu thuẫn?

**Đáp án:** Không. Headers đã đến, body có thể lỗi trong lúc tải.

### Bài 17 — Java streaming

`HttpClient.send(...BodyHandlers.ofInputStream())` đã trả `HttpResponse<InputStream>`. Có nên đặt `downloadCompleted=true` ngay?

**Đáp án:** Không. Cần đọc body tới end hợp lệ, kiểm tra các lỗi và nếu cần xác minh checksum/business contract.

### Bài 18 — timeout sau POST

Client POST tạo đơn, timeout trước response. Có được gửi POST mới với key idempotency khác để “chắc chắn thành công”?

**Đáp án:** Không nên. Server có thể đã commit; cần status lookup hoặc retry bằng **cùng idempotency key được server hỗ trợ**.

### Bài 19 — cache incomplete

Cache chỉ nhận 60 KB từ response có CL=100 KB. Có được trả nó như một bản lưu hoàn chỉnh?

**Đáp án:** Không. Có thể xử lý partial response theo quy tắc cache nếu phù hợp, nhưng không được giả làm complete representation.

### Bài 20 — byte range

Client đã nhận 600 dòng NDJSON. Gửi `Range: bytes=600-` sẽ lấy dòng tiếp theo?

**Đáp án:** Không. Range tính theo bytes representation; phải dùng cursor/record ID hoặc offset bytes đúng và validator.

### Bài 21 — decoded vs encoded

Response gzip có CL=30.000 nhưng browser giải nén thành 100.000 bytes JSON. Đây có phải mismatch?

**Đáp án:** Không. CL áp dụng lên encoded content; decoded bytes là lớp khác.

### Bài 22 — gateway

Gateway đã gửi headers `200 OK` tới client rồi mới biết upstream bị reset. Có thể đổi status trong cùng response thành `502`?

**Đáp án:** Thông thường không thể thay status đã gửi; gateway hủy/đóng stream và log theo giao thức, client phát hiện incomplete.

### Bài 23 — intentional cancel

Người dùng bấm hủy download sau 10 MB/100 MB. Đó có phải bằng chứng origin bị lỗi truyền tải?

**Đáp án:** Không. Đó có thể là cancellation có chủ đích; phân loại riêng và cleanup phần tải tạm.

### Bài 24 — quan sát

Gateway ghi `actual_encoded_content_bytes=30000`; application ghi `decoded_content_bytes=100000`. Hai số khác nhau có đủ để báo lỗi không?

**Đáp án:** Không. Cần biết coding, tầng đo và expected length tương ứng; gzip có thể gây chênh lệch hợp lệ.

## 37. Checklist xử lý dữ liệu chưa hoàn chỉnh trong HTTP

1. **Đã có HTTP response chưa?** Nếu không, chẩn đoán DNS/TCP/TLS/connection/timeout trước khi suy status.
2. **Method và status là gì?** HEAD/1xx/204/304 không có body; 205/CONNECT theo quy tắc riêng.
3. **HTTP version ở mỗi hop?** H1 CL/chunked/close hay H2/H3 stream framing?
4. **Declared Content-Length có hợp lệ không?** Kiểm tra số thập phân, duplicate/mâu thuẫn, giới hạn.
5. **Có đồng thời CL và TE không?** Sender H1 không được phát cả hai; proxy phải xử lý an toàn.
6. **Actual bytes đang đo là gì?** Encoded content, decoded content, HTTP wire hay ký tự?
7. **H1 CL có nhận đủ đúng N byte không?** Nếu thiếu, báo incomplete và không công bố kết quả.
8. **H1 chunked có last chunk/trailer end không?** Không dùng EOF thay last chunk.
9. **Response close-delimited có business end signal không?** EOF một mình không xác minh mọi record.
10. **H2/H3 stream có kết thúc hợp lệ không?** Reset/connection error không tự là success.
11. **Content-Length trên H2/H3 có khớp content bytes không?** Coi mismatch là malformed theo quy tắc.
12. **Upload body còn thiếu không?** Nếu chưa đủ, không commit như request hoàn chỉnh.
13. **Server có early reject hợp lệ không?** Phân biệt `100 Continue`/response cuối và client thật sự gửi thiếu.
14. **Headers đã phát đi chưa?** Gateway không thể tự thay status đã được gửi cho body đang dở.
15. **Timeout hay premature EOF?** Ghi loại lỗi và phase riêng; không coi timeout là delimiter.
16. **Content coding có decode hoàn chỉnh không?** Gzip/br error là lớp khác HTTP framing.
17. **JSON/UTF-8/CSV/NDJSON có parse hợp lệ không?** Không để một bản ghi lỗi bị che bởi status 200.
18. **End marker/count/checksum nghiệp vụ có đạt không?** HTTP-complete chưa đủ cho mọi dataset.
19. **Có dữ liệu đã ghi một phần không?** Dùng staging, partial file, idempotent upsert hoặc rollback.
20. **Có dùng file tạm trước publish không?** Chỉ đổi tên/công bố sau xác minh.
21. **Retry có phù hợp method và side effects không?** GET khác POST; idempotency key cần server hỗ trợ.
22. **Resume có validator chính xác không?** `206`, `Content-Range`, `If-Range` và selected representation bytes.
23. **Connection hỏng có được loại khỏi pool không?** Tránh request-response desynchronization.
24. **Gateway/CDN có reframe/transcode không?** Đối chiếu length và stream end trên từng hop.
25. **Cache có phân biệt incomplete stored response không?** Không mạo nhận partial là full.
26. **Giới hạn tài nguyên đã có chưa?** Max encoded/decoded bytes, timeout, memory, CPU, line/record size.
27. **Observability đủ chưa?** Correlation ID, bytes, error class, end reason, records committed.
28. **Thông tin nhạy cảm có an toàn không?** Không log token/cookie/body chỉ để debug.
29. **Đã kiểm thử local các dạng lỗi chưa?** CL thiếu, chunked thiếu last chunk, H2/H3 reset, gzip lỗi, footer thiếu.
30. **Ai xác nhận thành công cuối cùng?** HTTP parser, decoder và business validator cần mỗi tầng hoàn tất đúng vai trò.

**Điểm cần ghi nhớ:** response có `200 OK`, thậm chí đã parse được một phần JSON, vẫn có thể **chưa hoàn chỉnh**. Với HTTP/1.1, `Content-Length` đòi đúng số byte, chunked đòi last chunk và trailer end; một response close-delimited có thể kết thúc ở EOF nhưng **không tự chứng minh đủ dữ liệu nghiệp vụ**. Với HTTP/2–3, phân biệt stream end hợp lệ với reset hoặc connection failure. Hãy xác minh lần lượt **framing → content decoding/parse → business completeness**, không công bố partial results như full results, và xử lý retry/idempotency theo ngữ nghĩa operation thay vì đoán từ việc kết nối bị ngắt.
