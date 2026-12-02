# Yêu cầu có nội dung lớn và ý tưởng gửi Expect: 100-continue

Giả sử client chuẩn bị upload video 100 MiB. Nếu server biết ngay từ **request headers** rằng tệp vượt giới hạn 20 MiB, việc client gửi đủ 100 MiB trước khi nhận lỗi là lãng phí băng thông, thời gian và tài nguyên. HTTP có một cơ chế hỗ trợ tình huống này: **`Expect: 100-continue`**. Client có thể gửi phần đầu request, chờ một phản hồi tạm thời từ server rồi mới tiếp tục truyền nội dung lớn.

Điểm cần nắm ngay từ đầu: **`100 Continue` không có nghĩa request đã thành công, upload sẽ được chấp nhận, hay dữ liệu đã được lưu**. Nó chỉ là một **phản hồi thông tin (1xx)** cho biết server sẵn sàng để client tiếp tục gửi content. Sau khi nhận và xử lý content, server còn phải gửi **phản hồi cuối cùng** như `201 Created`, `204 No Content`, `400 Bad Request`, `413 Content Too Large` hoặc `422 Unprocessable Content`.

Bài này thuộc chương **Yêu cầu HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Mục tiêu của module là hiểu hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; bài học này sử dụng upload lớn để nối các khái niệm đó với **framing**, **proxy**, **cache**, **redirect**, **content negotiation** và **lỗi truyền tải**.

Sau khi học, bạn có thể:

- Giải thích vì sao client có thể muốn trì hoãn gửi content của một request lớn.
- Đọc đúng chuỗi **request headers → `100 Continue` → request body → final response**.
- Phân biệt **server từ chối sớm**, **server chấp nhận đọc body**, và **server xử lý thành công**.
- Hiểu giới hạn của `Expect: 100-continue` với timeout, HTTP/1.1, HTTP/2, HTTP/3 và intermediaries.
- Áp dụng an toàn với `curl`, Java `HttpClient` và Spring Boot trong hệ thống có upload lớn.

## 1. Không có `Expect`: vì sao dễ truyền dữ liệu vô ích?

Một request tải tệp nhị phân có thể có dạng:

```http
POST /v1/uploads HTTP/1.1
Host: api.example.test
Authorization: Bearer TOKEN_REDACTED
Content-Type: application/octet-stream
Content-Length: 104857600

[100 MiB dữ liệu nhị phân thực tế]
```

`104857600` byte = 100 × 1024 × 1024 byte = **100 MiB**. Dòng trong ngoặc vuông chỉ mô tả nội dung, không phải body thật có kích thước 100 MiB. Trong HTTP/1.1, phần đầu và body được phân tách bằng dòng trống CRLF; khi gửi thực tế, `Content-Length` phải đúng với số byte body trên wire.

Giả sử endpoint chỉ cho phép tối đa **20 MiB**. Nếu client đã bắt đầu gửi toàn bộ dữ liệu ngay, server có thể phát hiện và từ chối rất sớm, nhưng:

- Client có thể đã đẩy nhiều byte vào mạng hoặc bộ đệm của proxy.
- Proxy có thể đã nhận hoặc lưu tạm toàn bộ body trước khi chuyển tới origin.
- Server hoặc client có thể phải xử lý việc dừng/đóng kết nối đang truyền dở.
- Nếu đường truyền chậm, phần dữ liệu vô ích làm tăng thời gian phản hồi lỗi.

Giải pháp không phải “thêm `Content-Length` là đủ”: trường này giúp bên nhận biết kích thước **nếu có và đáng tin về mặt framing**, nhưng nó **không điều khiển thời điểm client bắt đầu gửi content**. `Expect: 100-continue` tạo cơ hội để server đưa ra quyết định sớm dựa trên **headers**.

## 2. `Expect: 100-continue` diễn đạt điều gì?

`Expect` là một **request field** theo HTTP Semantics (RFC 9110). Giá trị kỳ vọng đã được chuẩn hóa trong HTTP hiện đại là **`100-continue`**.

```http
POST /v1/uploads HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
Content-Length: 104857600
Expect: 100-continue

```

Đoạn trên là **phần đầu request**, kết thúc ở dòng trống. Ý định của client là:

1. Gửi **method, target URI và request header fields**.
2. **Chưa gửi body ngay**; đợi để xem server trả `100 Continue`, trả final response hoặc hết thời gian chờ.
3. Nếu nhận `100 Continue`, bắt đầu/tiếp tục truyền body.
4. Nếu nhận final response từ chối trước khi gửi body, thường không cần gửi body nữa.
5. Sau khi body được xử lý, đọc final response để biết kết quả thực.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Origin server
    C->>S: POST /uploads + headers + Expect: 100-continue
    Note over C: Tạm chờ trước khi gửi body lớn
    S-->>C: HTTP/1.1 100 Continue
    C->>S: Truyền request body
    Note over S: Parse, kiểm tra và xử lý nội dung
    S-->>C: HTTP/1.1 201 Created
```

### 2.1. `100 Continue` là interim response

Ví dụ một lượt trao đổi HTTP/1.1 được hiển thị dưới dạng các thông điệp riêng:

**Client gửi request headers trước:**

```http
POST /v1/uploads HTTP/1.1
Host: api.example.test
Expect: 100-continue
Content-Type: application/octet-stream
Content-Length: 104857600

```

**Server phát phản hồi tạm thời:**

```http
HTTP/1.1 100 Continue

```

**Client tiếp tục gửi content:**

```text
[104857600 byte nhị phân được truyền sau phần header]
```

**Server phát phản hồi cuối cùng sau khi xử lý:**

```http
HTTP/1.1 201 Created
Location: /v1/uploads/u-42
Content-Length: 0

```

`100` **không kết thúc** HTTP exchange này và **không có response content**. Một request có thể nhận **một hoặc nhiều phản hồi 1xx trước phản hồi cuối**, tùy tình huống được giao thức hỗ trợ. Client không được coi `100` là mã kết quả cuối cùng của upload.

### 2.2. Khi server từ chối ngay từ headers

Giả sử server có chính sách body không quá 20 MiB và nhìn thấy `Content-Length: 104857600`. Server có thể trả final response **thay vì** `100`:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server / Gateway
    C->>S: POST headers, Content-Length: 104857600, Expect
    Note over S: Giới hạn request content = 20 MiB
    S-->>C: HTTP/1.1 413 Content Too Large
    Note over C: Không cần chủ động gửi body 100 MiB
```

Ví dụ final response:

```http
HTTP/1.1 413 Content Too Large
Content-Length: 0
Connection: close

```

`Connection: close` ở đây là lựa chọn minh họa cho một server HTTP/1.1 chủ định đóng kết nối; **không phải mọi phản hồi `413` đều bắt buộc có trường này**, và cách quản lý stream khác ở HTTP/2/3. Nếu request chưa gửi body, nhiều byte có thể được tiết kiệm. Nếu client đã gửi body do timeout, hay proxy đã nhận body từ trước, lợi ích có thể giảm đáng kể.

### 2.3. Không phải mọi final response đều là `413`

Server có thể quyết định **không tiếp tục** vì một điều kiện đã biết trước khi nhận body:

| Điều kiện kiểm tra được từ headers/ngữ cảnh | Final status có thể phù hợp | Ghi chú |
|---|---|---|
| Kích thước khai báo vượt giới hạn | `413 Content Too Large` | Vẫn phải giới hạn số byte thực nhận nếu client tiếp tục gửi. |
| Thiếu hoặc sai credentials | `401 Unauthorized` | Với authentication challenge phù hợp qua `WWW-Authenticate`. |
| Đã xác thực nhưng không đủ quyền | `403 Forbidden` | Không cần nhận toàn bộ body mới xác định được một số quyền. |
| Endpoint không chấp nhận media type | `415 Unsupported Media Type` | Dựa vào `Content-Type` và chính sách endpoint. |
| Method không được cho phép trên target | `405 Method Not Allowed` | Response phải có `Allow`. |
| Không xử lý được expectation của request | `417 Expectation Failed` | Không đồng nghĩa với “body quá lớn”. |
| Request-target không tồn tại | `404 Not Found` | Phụ thuộc chính sách định tuyến và bảo mật. |

Đây là **khả năng có thể**, không phải cam kết mọi server sẽ kiểm tra tất cả điều kiện trước body. Authentication gateway có thể đánh giá token trước, trong khi một logic nghiệp vụ cần đọc body mới quyết định được.

## 3. Ranh giới lớn nhất: `100` không phải “cho phép upload chắc chắn”

Trong hệ thống thật, có các kiểm tra **chỉ thực hiện được sau khi đã nhận content**:

- Byte stream có đúng file PDF, ảnh hoặc JSON như đã công bố không?
- Tệp có vượt giới hạn **sau giải nén** không?
- Multipart có boundary hợp lệ, số part và loại file được cho phép không?
- SHA-256/checksum có khớp dữ liệu thực nhận không?
- Video có codec hợp lệ hoặc cần kiểm tra virus/quyền nội dung không?
- Quota lưu trữ còn đủ sau khi các upload khác vừa hoàn tất không?
- Dữ liệu nghiệp vụ có đáp ứng schema và quy tắc miền không?

```mermaid
flowchart TD
    A[Nhận headers của request có Expect] --> B{Có thể từ chối sớm?}
    B -- Có --> C[Trả final response: 401, 413, 415...]
    B -- Không --> D[Trả 100 Continue hoặc xử lý theo giao thức]
    D --> E[Nhận/stream content dưới các giới hạn]
    E --> F{Nội dung có hợp lệ và xử lý được?}
    F -- Không --> G[Trả final 400, 413, 422, 409...]
    F -- Có --> H[Hoàn tất thao tác]
    H --> I[Trả final 200, 201, 204...]
```

Ngay cả khi server phát `100` sau bước kiểm tra `Authorization`, điều đó **không bảo đảm** token còn quyền ở thời điểm giao dịch, tài nguyên tồn tại hay nội dung hợp lệ. Tầng bảo mật và nghiệp vụ vẫn phải kiểm tra đúng ngữ nghĩa tại thời điểm xử lý.

**Kết luận:** `Expect: 100-continue` giúp giảm **truyền nội dung vô ích trong một số trường hợp**, chứ không thay thế giới hạn body, parser, transaction, bảo mật hoặc xử lý lỗi.

## 4. Timeout: client không được chờ `100` vô hạn

Điều gì xảy ra nếu một server cũ, gateway hoặc thành phần trung gian **không phát `100 Continue`**? Nếu client cứ chờ mà server cũng đang chờ body, cả hai có thể bị kẹt.

RFC 9110 mô tả rằng client **không nên chờ vô hạn** chỉ để nhận `100`. Client có thể gửi body sau một khoảng chờ được triển khai quy định nếu chưa nhận phản hồi. Khoảng chờ **không có một giá trị chung bắt buộc** cho mọi thư viện.

### 4.1. Ba khả năng client cần xử lý

| Kết quả trong lúc client chờ | Hành vi phù hợp |
|---|---|
| Nhận `100 Continue` | Tiếp tục gửi request content. |
| Nhận final response như `401`/`413`/`417` | Xử lý final response; nếu body chưa gửi, không cần gửi content của request bị từ chối. |
| Không nhận phản hồi trong một khoảng chờ | Client có thể bắt đầu gửi content theo policy, tránh chờ vô hạn; sau đó vẫn phải đọc final response. |

Ví dụ trình tự khi không nhận `100` kịp thời:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Headers + Expect: 100-continue
    Note over C: Đợi trong thời gian do thư viện quy định
    Note over C: Không thấy 100 hoặc final response
    C->>S: Bắt đầu gửi body sau timeout
    S-->>C: Final response sau khi nhận/đánh giá request
```

**Không có một timeout duy nhất áp dụng cho mọi client**. Thư viện có thể có cơ chế kiểm soát riêng cho việc chờ 100, timeout kết nối, timeout đọc response và tổng thời gian request. Đừng nhầm “timeout chờ 100” với “server đã nhận hết content” hoặc “timeout nghiệp vụ”.

### 4.2. Race khi phản hồi tới muộn

Một tình huống cần xử lý cẩn thận:

1. Client gửi headers và chờ `100`.
2. Hết thời gian chờ, client bắt đầu gửi body.
3. Server đồng thời quyết định từ chối và gửi final `413`.
4. Một phần body vẫn có thể đang bay trên mạng hoặc nằm trong buffer.

Vì vậy, **thêm `Expect` không bảo đảm tiết kiệm 100% nội dung**. Khi nhận final response trong lúc gửi, HTTP client và server phải xử lý việc dừng gửi, đóng hoặc tái sử dụng kết nối theo giao thức đúng cách. Không viết client thô tự tái sử dụng kết nối HTTP/1.1 khi còn những byte content không được xử lý: có nguy cơ gây nhầm ranh giới request tiếp theo.

## 5. Chi tiết HTTP/1.1: headers, body và framing

### 5.1. Trình tự byte trên kết nối

Trong HTTP/1.1, request có phần đầu gồm **request-line**, các **header field lines**, một dòng trống; sau đó là **message content** nếu có. `Expect: 100-continue` nằm trong header section.

```text
POST /v1/uploads HTTP/1.1\r\n
Host: api.example.test\r\n
Content-Length: 104857600\r\n
Expect: 100-continue\r\n
\r\n
        [client tạm dừng tại đây]

HTTP/1.1 100 Continue\r\n
\r\n
        [sau đó client gửi 104857600 byte content]
```

Đây là **biểu diễn ký hiệu**: các chuỗi `\r\n` trong khối trên tượng trưng cho byte CRLF; chú thích trong ngoặc không phải dữ liệu wire. Nếu server trả final response trước khi gửi body, client có thể tránh gửi phần body chưa truyền.

### 5.2. `Content-Length` phải theo byte và đúng framing

`Content-Length` là số **byte content** của thông điệp khi trường này được dùng. Không tính theo số ký tự Unicode hoặc kích thước sau giải nén. Ví dụ 100 MiB = 104.857.600 byte, không phải 100.000.000 byte.

Một `Content-Length` được client khai **không được dùng như căn cứ duy nhất** cho bảo mật: server phải kiểm soát **số byte thực nhận**. Nếu request content truyền bằng `Transfer-Encoding: chunked` theo HTTP/1.1, tổng byte content có thể chỉ biết sau khi nhận các chunk.

**Không được gửi đồng thời `Content-Length` và `Transfer-Encoding` trong cùng một request HTTP/1.1.** Sự khác biệt cách proxy/backend phân tích framing có thể gây lỗi và request smuggling. `Expect` không sửa hoặc bỏ qua các quy tắc framing này.

### 5.3. `Expect` vẫn dùng được khi body có độ dài chưa biết?

Về ngữ nghĩa, `Expect: 100-continue` nói về **việc chờ trước khi gửi content**, không yêu cầu body bắt buộc phải có `Content-Length`. Client có thể dùng cơ chế streaming/framing hợp lệ cho HTTP/1.1 như chunked khi phù hợp. Tuy vậy, server **không thể từ chối sớm dựa trên tổng độ dài chưa được khai**, nên lợi ích của `Expect` có thể chủ yếu đến từ kiểm tra authorization, route hoặc media type.

Nếu API bắt buộc biết kích thước trước, nó có thể trả `411 Length Required` theo điều kiện thích hợp, nhưng **không phải mọi request streaming thiếu Content-Length đều sai HTTP**. Trong trường hợp streaming, kiểm tra byte thực nhận và hạn mức tài nguyên càng quan trọng.

### 5.4. Đừng gửi `Expect` khi không có content để gửi

`Expect: 100-continue` được thiết kế cho **request có nội dung cần gửi**. Không có lý do để client gửi expectation đó cho một GET thông thường không có request body; RFC 9110 yêu cầu client **không tạo expectation này nếu request không có content để gửi**. Ngoài ra, content trong request GET không có ngữ nghĩa chung được HTTP định nghĩa, nên `Expect` không phải thủ thuật để làm GET body trở thành hợp đồng API tương thích.

## 6. HTTP/2 và HTTP/3: ý tưởng giữ nguyên, đóng gói thay đổi

`Expect` là trường gắn với **ngữ nghĩa HTTP**. Khi triển khai có hỗ trợ, ý tưởng chờ phản hồi tạm `100` trước khi truyền content không bị giới hạn về mặt khái niệm ở HTTP/1.1. Nhưng **framing trên wire** khác:

| Khía cạnh | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Method/target | Request-line + `Host` | Pseudo-headers `:method`, `:scheme`, `:authority`, `:path` | Pseudo-headers tương tự HTTP/2 |
| Trường `Expect` | Header line `Expect: 100-continue` | Header field trong HEADERS block | Header field trong HEADERS frame |
| Phản hồi tạm `100` | Status line `HTTP/1.1 100 Continue` | Một header block chứa `:status: 100` | Một HEADERS frame chứa `:status: 100` |
| Body của request | `Content-Length` hoặc framing HTTP/1.1 như chunked | DATA frames của stream | DATA frames trên QUIC request stream |
| Quản lý luồng | Kết nối HTTP/1.1 và cách xử lý content chưa đọc | Stream/connection flow control | Stream/connection flow control của QUIC |

Một đoạn trao đổi HTTP/2 có thể được diễn giải logic:

```text
CLIENT HEADERS:
  :method: POST
  :scheme: https
  :authority: api.example.test
  :path: /v1/uploads
  expect: 100-continue
  content-type: application/octet-stream

SERVER HEADERS (informational):
  :status: 100

CLIENT DATA:
  [binary content]

SERVER HEADERS (final):
  :status: 201
  location: /v1/uploads/u-42
```

Đây **không phải dump byte thô**. HTTP/2 sử dụng HPACK và framing; HTTP/3 dùng QPACK cùng streams QUIC. Không gửi `Transfer-Encoding: chunked` của HTTP/1.1 vào HTTP/2/3. Một `Content-Length` có thể xuất hiện khi phù hợp nhưng phải nhất quán với content thực.

**Lưu ý khả năng tương thích:** thư viện client, CDN hoặc gateway có thể không cho ứng dụng điều khiển việc chờ 100 theo cùng cách ở mọi phiên bản HTTP. Hãy kiểm tra **hành vi thật của thư viện và hạ tầng đang dùng**, đừng kết luận vì HTTP/2 cho phép 1xx nên mọi API client đều hỗ trợ chế độ chờ này.

## 7. Vai trò của CDN, forward proxy, reverse proxy và gateway

Một request upload lớn thường không đến thẳng origin:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as CDN / reverse proxy
    participant S as Origin API
    C->>P: Headers + Expect: 100-continue
    Note over P: Kiểm tra quota, URI, auth nếu có
    P->>S: Chuyển tiếp headers hoặc xử lý theo policy
    S-->>P: 100 Continue hoặc final response
    P-->>C: Chuyển 100 / final hoặc tự phản hồi theo policy
    C->>P: Body (nếu tiếp tục gửi)
    P->>S: Stream/buffer body theo cấu hình
    S-->>P: Final response nếu đã xử lý
    P-->>C: Final response
```

Sơ đồ là **một khả năng triển khai**, không phải luồng bắt buộc của mọi proxy. Tùy loại proxy và cấu hình:

- Proxy có thể **từ chối sớm** bằng `413` vì chính nó có giới hạn body thấp hơn origin.
- Proxy có thể **tự phát `100 Continue`** cho client theo quy tắc/giao thức nó áp dụng, trước khi origin hoàn tất kiểm tra.
- Proxy có thể **buffer toàn bộ body** rồi mới gửi đến upstream, làm giảm lợi ích tiết kiệm lưu lượng từ proxy tới origin.
- Proxy có thể chuyển các thông điệp 1xx qua các hop, hoặc có hành vi cụ thể cần kiểm chứng theo sản phẩm/phiên bản.
- Gateway có thể chuyển đổi giữa HTTP/3, HTTP/2 và HTTP/1.1; mỗi chặng có giới hạn header/body riêng.

**Không suy luận rằng đã thấy `100` nghĩa origin đã chấp nhận nội dung.** Phản hồi tạm có thể xuất phát từ một intermediary; nguồn tạo response cuối mới quan trọng cho việc xác nhận upload thành công.

### 7.1. Giới hạn nhỏ nhất trên đường đi là ranh giới thực tế

Ví dụ chính sách giả định:

| Thành phần | Limit minh họa |
|---|---|
| Client ứng dụng | Không upload hơn 50 MiB |
| CDN/WAF | Body tối đa 25 MiB |
| Ingress | Body tối đa 20 MiB |
| Spring Boot backend | Body tối đa 40 MiB theo kiểm soát ứng dụng |
| Kho lưu trữ | Mỗi đối tượng tối đa 100 MiB |

Nếu client muốn gửi 30 MiB, nó có thể bị từ chối ngay ở CDN hoặc ingress, dù backend cho phép 40 MiB và storage cho phép 100 MiB. `Expect` chỉ tiết kiệm lưu lượng khi thành phần có giới hạn phát final response **trước khi client gửi đáng kể body**. Các con số trên **không phải mặc định** của sản phẩm nào.

### 7.2. Xác định đúng nguồn của response

Khi thấy `100 Continue` và cuối cùng `413 Content Too Large`, cần kiểm tra:

1. `100` được phát từ client-facing proxy hay từ origin?
2. `413` đến từ CDN, ingress, servlet container, ứng dụng hay storage backend?
3. Proxy có buffer toàn bộ body trước khi chuyển tiếp không?
4. Client đã gửi bao nhiêu byte trước khi nhận final response?
5. Response có correlation ID giúp truy dấu giữa các hop không?

Không thể trả lời chính xác chỉ bằng việc đọc một status code đơn lẻ.

## 8. Mã status thường gặp và cách hiểu đúng

| Status | Khi nào có thể nhận? | Điều client cần hiểu |
|---|---|---|
| **`100 Continue`** | Server/intermediary cho phép tiếp tục gửi content | **Tạm thời**, chưa hoàn tất request. |
| **`101 Switching Protocols`** | Một trường hợp chuyển giao thức trong HTTP/1.1 | Không phải tín hiệu để gửi body của `Expect`. |
| **`103 Early Hints`** | Server gửi gợi ý sớm, ví dụ tải tài nguyên liên quan | Không có nghĩa upload đã thành công hay phải gửi body như `100`. |
| **`200 OK`** | Endpoint xử lý thành công và trả kết quả | Final response; diễn giải theo method/hợp đồng. |
| **`201 Created`** | Tạo tài nguyên thành công | Có thể có `Location` chỉ tài nguyên mới. |
| **`204 No Content`** | Xử lý thành công mà không trả response content | Final response. |
| **`400 Bad Request`** | Request/JSON/framing sai cú pháp | Cần kiểm tra cấu trúc request và dữ liệu. |
| **`401 Unauthorized`** | Thiếu credentials hợp lệ | Xem `WWW-Authenticate` và xử lý đăng nhập/token. |
| **`403 Forbidden`** | Bị từ chối theo chính sách quyền | Không sửa bằng cách đổi `Expect`. |
| **`408 Request Timeout`** | Server không nhận đủ request trong thời gian cho phép | Phân biệt với timeout riêng của client khi chờ 100. |
| **`409 Conflict`** | Xung đột với trạng thái hiện tại | Kiểm tra trạng thái, tránh retry vô điều kiện. |
| **`413 Content Too Large`** | Request content vượt hạn mức | Giảm content hoặc thay phương thức upload. |
| **`415 Unsupported Media Type`** | Content-Type/Content-Encoding không được hỗ trợ | Sửa media type/coding được gửi lên. |
| **`417 Expectation Failed`** | Server/intermediary không thể đáp ứng kỳ vọng của request | Không đồng nghĩa body quá lớn; xem chính sách `Expect`. |
| **`422 Unprocessable Content`** | Content có kiểu/cú pháp hiểu được nhưng chỉ dẫn không xử lý được | Sửa dữ liệu/qui tắc nghiệp vụ. |
| **`429 Too Many Requests`** | Vượt rate limit | Giảm tần suất, xét `Retry-After` nếu có. |
| **`503 Service Unavailable`** | Dịch vụ tạm thời không khả dụng | Retry có backoff và xét idempotency. |

### 8.1. `417 Expectation Failed` không có nghĩa “không chấp nhận body”

Server có thể trả:

```http
HTTP/1.1 417 Expectation Failed
Content-Length: 0

```

`417` phản ánh **expectation không thể được đáp ứng**, không phải một mã “upload quá lớn” thay cho `413`. Nếu nhận `417` đối với `100-continue`, client có thể cân nhắc **gửi lại request mà không có `Expect`** theo hướng dẫn HTTP, nhưng phải:

- Xác định request trước đã tạo ra hiệu ứng gì (nếu có) trước khi retry.
- Bảo đảm body có thể phát lại và cách retry phù hợp với method.
- Không tự retry vô hạn hoặc gửi lại nội dung nhạy cảm tới một đích khác.
- Tuân theo chính sách và documentation của API.

**Không mặc định tất cả `417` đều có thể sửa chỉ bằng cách xóa `Expect`**; đôi khi gateway/server có chính sách riêng và vẫn cần điều tra.

### 8.2. `413` có thể đến trước hoặc sau `100`

Hai dòng sự kiện đều hợp lệ về mặt ý tưởng:

```text
Headers → 413                       (từ chối sớm)
Headers → 100 → Body → 413          (nhận/đọc rồi phát hiện vượt giới hạn)
```

Nếu nội dung khai `Content-Length` đã vượt ngưỡng, server **có thể từ chối sớm**. Nhưng nếu client khai ít byte hơn thực tế, sử dụng streaming, nội dung nén hoặc multipart có nhiều part, lỗi chỉ có thể được phát hiện **sau khi xử lý thêm content**.

`Expect` không cho phép client bỏ qua kiểm tra `Content-Length` thực hoặc các hạn mức **sau giải nén**, số part, độ sâu JSON và quota lưu trữ.

## 9. Khi nào nên bật `Expect: 100-continue`?

Không phải request nào cũng đáng trả thêm một lượt trao đổi trước khi gửi body. Quyết định phụ thuộc **kích thước, độ trễ mạng, khả năng từ chối sớm và hành vi của trung gian**.

| Tình huống | Có đáng cân nhắc? | Lý do |
|---|---|---|
| Upload video/tệp lớn và server thường kiểm tra quota trước body | **Có** | Giảm dữ liệu lãng phí khi biết trước sẽ bị từ chối. |
| Upload có Bearer token, có thể bị `401` trước khi đọc body | **Có thể** | Không gửi tệp lớn khi token đã bị từ chối; không thay thế auth. |
| Gửi JSON vài trăm byte | **Thường không cần** | Chi phí chờ một phản hồi có thể lớn hơn phần lưu lượng tiết kiệm. |
| Request truyền đến proxy buffer toàn bộ body và luôn cho gửi ngay | **Lợi ích có thể nhỏ** | Cần đo hành vi end-to-end. |
| PUT hoặc POST streaming với body chưa xác định độ dài | **Có thể** | Tiết kiệm khi từ chối theo headers; vẫn phải kiểm tra số byte thực tế. |
| GET không có request body | **Không** | Không có content để tiếp tục gửi. |
| JavaScript trong trình duyệt muốn tự đặt `Expect` | **Không phải API điều khiển phổ thông** | Header `Expect` thuộc nhóm forbidden request-header names của Fetch; browser quản lý transport. |

### 9.1. Đánh đổi độ trễ

Nếu server **không phát `100` sớm**, client có thể chờ hết timeout rồi mới gửi body. Với payload nhỏ, thời gian chờ này có thể làm request chậm hơn đáng kể. Với upload lớn có nguy cơ bị từ chối sớm, khoản tiết kiệm băng thông có thể đáng giá.

Không dùng một con số RTT hoặc timeout duy nhất cho mọi sản phẩm; các trình duyệt, `curl`, Java HTTP client, proxy và mạng khác nhau. Nên đo **time to first byte**, **thời gian gửi body**, **số byte được truyền khi bị từ chối** và **tỉ lệ nhận 100** trên môi trường test được cấp phép.

### 9.2. Không phải cơ chế upload tiếp tục từ giữa tệp

`Expect: 100-continue` **không** cung cấp:

- Resume upload sau khi kết nối đứt.
- Truyền tệp từng phần để ứng dụng tự lắp ráp.
- Cam kết server giữ chỗ dung lượng lưu trữ.
- Khóa nghiệp vụ chống upload trùng.
- Kiểm tra checksum, hash hoặc virus.

Nếu cần upload tệp cực lớn và khả năng phục hồi, cân nhắc **chunked/resumable upload theo giao thức ứng dụng** hoặc dịch vụ object storage có multipart upload; cần session/upload ID, offset hoặc part number, checksum và chính sách dọn dữ liệu tạm. **Resumable upload** và **`Transfer-Encoding: chunked` của HTTP/1.1** là hai khái niệm khác nhau.

## 10. `curl`: tạo và quan sát request có `Expect`

Thực hành trên API do bạn kiểm soát tại `http://localhost:8080`. Các lệnh dùng tệp giả định `./payload.bin` do người học chuẩn bị, không sử dụng tệp từ dự án hay token thật. Nếu endpoint không tồn tại, status có thể là `404`; nếu server chưa hỗ trợ upload, đừng suy luận lỗi đó do `Expect`.

### 10.1. Gửi tệp và yêu cầu chờ `100`

```bash
curl --http1.1 -i -v \
  -H 'Content-Type: application/octet-stream' \
  -H 'Expect: 100-continue' \
  --expect100-timeout 2 \
  --data-binary @./payload.bin \
  'http://localhost:8080/v1/uploads'
```

Ý nghĩa:

- `--http1.1`: dùng HTTP/1.1 để dễ quan sát status line và headers.
- `-H 'Expect: 100-continue'`: yêu cầu cơ chế chờ trước khi gửi content.
- `--expect100-timeout 2`: đặt thời gian chờ tối đa khoảng **2 giây** theo cách `curl` triển khai trước khi gửi dữ liệu nếu chưa thấy phản hồi 100/final.
- `--data-binary @./payload.bin`: gửi **byte của tệp**, không biến đổi thành form URL-encoded. Khi chưa chỉ định method, `curl` thường chọn POST cho `--data-binary`.
- `-v`: hiển thị trace giúp quan sát phản hồi tạm và final response; `-i` hiển thị response headers trong đầu ra.

Một trace có thể chứa các dòng như sau (tùy phiên bản `curl`, backend và việc truyền qua proxy):

```text
> POST /v1/uploads HTTP/1.1
> Host: localhost:8080
> Content-Type: application/octet-stream
> Expect: 100-continue
> Content-Length: ...
>
< HTTP/1.1 100 Continue
<
... request body được truyền ...
< HTTP/1.1 201 Created
< Location: /v1/uploads/u-42
```

Đây là **trace minh họa**, không phải kết quả bảo đảm. Một số server có thể gửi final `413` trực tiếp; một số stack chủ động gửi `100`. Không ghi secrets vào verbose trace được chia sẻ.

### 10.2. So sánh với request không có `Expect`

```bash
curl --http1.1 -i -v \
  -H 'Content-Type: application/octet-stream' \
  -H 'Expect:' \
  --data-binary @./payload.bin \
  'http://localhost:8080/v1/uploads'
```

Trong `curl`, `-H 'Expect:'` thường dùng để **loại bỏ header Expect** nếu client tự thêm. So sánh hai lượt chạy cùng tệp và server test, đo số byte thực truyền tới khi có final response. **Không giả định phiên bản curl nào cũng tự thêm Expect cho cùng kích thước upload**; cách tối ưu/tự thêm header có thể đổi theo version và phương thức gửi.

### 10.3. Từ chối sớm khi body quá lớn

Nếu bạn quản lý server test có giới hạn 1 MiB, có thể chuẩn bị tệp **lớn hơn giới hạn một chút**, gửi với `Expect` và xem server có trả `413` trước khi client gửi nhiều content không. Không cần tạo tệp hàng GB để thử cơ chế này.

Đọc cả:

- HTTP status tạm `100` (nếu có).
- HTTP status cuối `413` hoặc status khác.
- Số byte client gửi và được proxy/server nhận.
- Log của CDN/gateway nếu hệ thống có nhiều hop.

**Chỉ nhận `413` không chứng minh lợi ích của `Expect`**: cần biết body đã được truyền bao nhiêu trước lúc từ chối.

### 10.4. Gửi PUT với nội dung từ tệp

```bash
curl --http1.1 -i -v \
  -X PUT \
  -H 'Expect: 100-continue' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @./payload.bin \
  'http://localhost:8080/v1/uploads/u-42'
```

Đây là ví dụ **nếu API thiết kế PUT để thay thế nội dung tài nguyên** tại URI. `PUT` được định nghĩa là idempotent về hiệu ứng dự định, nhưng **không bảo đảm** mọi lần retry đều an toàn trong mọi tình huống bất thường; vẫn phải xét precondition như `If-Match`, quyền truy cập và khả năng phát lại body.

## 11. Java `HttpClient`: bật chờ tiếp tục một cách tường minh

Java 11+ có `java.net.http.HttpClient`. `HttpRequest.Builder.expectContinue(true)` diễn đạt mong muốn sử dụng cơ chế `100-continue`; cách kết nối và xử lý thông điệp trung gian do HTTP client quản lý.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Path;

public class LargeUploadExample {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        Path file = Path.of("payload.bin"); // Tệp test đã tồn tại

        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("http://localhost:8080/v1/uploads"))
                .header("Content-Type", "application/octet-stream")
                .expectContinue(true)
                .POST(HttpRequest.BodyPublishers.ofFile(file))
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Final status: " + response.statusCode());
        System.out.println("Response body: " + response.body());
    }
}
```

**Điều cần chú ý:**

1. `expectContinue(true)` yêu cầu cơ chế 100-continue; **không có nghĩa chương trình sẽ nhận `100` như `HttpResponse.statusCode()`**. `send` thông thường trả **final response**.
2. `BodyPublishers.ofFile(file)` cho phép client đọc nội dung tệp khi gửi. `payload.bin` phải có sẵn; ví dụ không tạo tệp.
3. Không tự thiết lập `Content-Length` bằng số ký tự hoặc ép một giá trị không khớp body. Thư viện xử lý framing/độ dài theo body publisher và giao thức.
4. `HttpClient.Version.HTTP_1_1` trong ví dụ nhằm giữ cách quan sát gần với `curl --http1.1`; nếu đổi sang HTTP/2, ngữ nghĩa 100 vẫn liên quan nhưng các chi tiết framing và hỗ trợ của client/hạ tầng khác.
5. Với request thực tế, cần authentication phù hợp, timeout ở nhiều tầng, giới hạn byte và cách phát lại content; tránh tự retry `POST` tạo tài nguyên nếu chưa có chính sách chống trùng.

### 11.1. Dùng `Expect` có thay thế kiểm tra phía server?

Không. Client không đáng tin có thể **không gửi Expect**, tự gửi body ngay, gửi `Content-Length` không chính xác hoặc gửi bằng streaming. Server phải bảo vệ mình **ngay cả khi không thấy header Expect**.

Với upload lớn qua Internet, ưu tiên HTTPS, kiểm soát quyền và quota người dùng; không đưa bearer token vào URL. Có thể kết hợp với idempotency key nếu API hỗ trợ, nhưng trường ấy phục vụ **chống xử lý lặp** theo hợp đồng ứng dụng, không thay thế `Expect`.

## 12. Spring Boot: phân biệt quyết định sớm và giới hạn khi đọc body

Với server Java, hành vi `100 Continue` thường được xử lý ở **HTTP server/servlet container hoặc reverse proxy**, không phải do controller tự viết một response `100` rồi tiếp tục nhận request bằng một phương thức Java thông thường.

Một API Spring Boot có thể áp dụng các lớp bảo vệ:

| Lớp | Trách nhiệm |
|---|---|
| CDN/WAF/Ingress | Chặn headers/body vượt ngưỡng trước khi backend tiêu tốn tài nguyên; có thể trả `413` sớm. |
| Web server/Servlet container | Xử lý HTTP framing và `Expect`/100 theo cơ chế container; hạn mức connector/header. |
| Spring Security | Authentication/authorization, nhưng phải xét thời điểm đọc body và cách filter chain hoạt động. |
| Multipart resolver | Giới hạn mỗi file, tổng multipart và số phần theo cấu hình thực tế. |
| Controller/service | Giới hạn content của endpoint, schema, streaming, quota, lưu trữ và transaction. |

### 12.1. Multipart limits là một phần cấu hình, không phải toàn bộ

Ví dụ cấu hình minh họa cho Spring Boot 3:

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 5MB
      max-request-size: 6MB
```

Các giá trị trên thuộc **multipart**; chúng **không tự giới hạn mọi JSON body hay `application/octet-stream`**. Chính sách `Expect: 100-continue` và việc phát `100` có thể thuộc container/proxy, không thể bảo đảm một annotation controller sẽ điều khiển chính xác thời điểm gửi 100 qua từng hop.

Ngoài ra, cấu hình upstream có thể thấp hơn: một reverse proxy giới hạn 2 MiB vẫn chặn upload 4 MiB dù Spring cho phép 6 MB. Hãy đối chiếu cấu hình và hành vi của **đúng phiên bản** server và proxy đang triển khai.

### 12.2. Giới hạn byte thực nhận bằng streaming

Một endpoint minh họa đếm byte tối đa **1 MiB** mà không giữ toàn bộ body trong RAM:

```java
import java.io.IOException;
import java.io.InputStream;
import java.util.Map;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
class UploadController {
    private static final long MAX_BYTES = 1024L * 1024L;

    @PostMapping(
        path = "/v1/uploads/check",
        consumes = "application/octet-stream"
    )
    Map<String, Long> check(HttpServletRequest request)
            throws IOException {
        long total = 0;
        byte[] buffer = new byte[8192];

        try (InputStream in = request.getInputStream()) {
            int n;
            while ((n = in.read(buffer)) != -1) {
                if (n > MAX_BYTES - total) {
                    throw new ResponseStatusException(
                            HttpStatus.PAYLOAD_TOO_LARGE,
                            "Request content exceeds the limit");
                }
                total += n;
            }
        }
        return Map.of("receivedBytes", total);
    }
}
```

Đây là **endpoint test đo kích thước**, **không lưu tệp**. Nó minh họa:

- Đếm byte thực nhận thay vì chỉ tin `Content-Length`.
- Kiểm tra trước khi cộng để tránh vượt giới hạn.
- Không tích lũy nội dung vào một `byte[]` lớn hay `ByteArrayOutputStream` không giới hạn.
- Phản hồi `413` khi content vượt mức.

**Giới hạn của ví dụ:** code không tự kiểm soát việc servlet container đã buffer bao nhiêu byte **trước khi** controller chạy; không xử lý lưu trữ, cleanup file tạm hoặc chống giải nén quá mức. Đối với API thực, đặt ngưỡng ở gateway/container **và** kiểm tra ứng dụng; nếu dùng content coding, giới hạn cả byte nén lẫn byte sau giải nén.

Tên enum `HttpStatus.PAYLOAD_TOO_LARGE` trong Spring có thể phản ánh reason phrase lịch sử của status 413; tên trong RFC 9110 hiện là **Content Too Large**. Nếu môi trường dùng Spring/WebFlux hoặc servlet container khác, đường đi của streaming và xử lý `Expect` có thể khác đáng kể.

### 12.3. Nếu muốn từ chối sớm dựa trên `Content-Length`?

Một proxy/ingress có thể làm việc đó ngay khi nhận headers, **trước khi** buffer request. Ứng dụng cũng có thể đọc `Content-Length` nếu có để từ chối sớm, nhưng:

- Trường có thể **không có** trong streaming request.
- Giá trị có thể không phản ánh kích thước sau giải nén.
- Header-only check không thay thế việc đếm byte thực nhận.
- Thời điểm 100 được phát do **HTTP server/proxy và cách middleware đọc body** quyết định; trong một số stack, 100 có thể đã được gửi trước khi controller đánh giá rule.

Không tự xây dựng cơ chế ghi byte `HTTP/1.1 100 Continue` vào `HttpServletResponse` rồi tiếp tục xử lý như thể servlet API là socket thô. Hãy để web server và thư viện HTTP quản lý các phản hồi tạm, và kiểm thử cụ thể ở tầng network.

## 13. Khi request thất bại: xử lý retry, redirect và kết nối

### 13.1. Mất kết nối không có nghĩa request chưa chạy

Giả sử client gửi:

```text
POST /v1/uploads
Expect: 100-continue
Body: [file 50 MiB]
```

Client nhận `100`, bắt đầu gửi body rồi mất kết nối trước khi thấy final response. **Không thể kết luận server chưa lưu tệp**. Server có thể đã lưu, hoặc mới lưu một phần rồi bị lỗi.

Khi thiết kế API upload:

- Có thể dùng **ID tài nguyên do client chỉ định** với `PUT` hoặc một cơ chế tạo session upload.
- Có thể sử dụng **idempotency key** cho `POST` nếu server hỗ trợ, kèm phạm vi/TTL và kiểm tra body phù hợp.
- Nên có API **kiểm tra trạng thái upload** hoặc khả năng resume khi tệp lớn.
- Dùng checksum để phát hiện sai nội dung, và quy tắc dọn upload tạm.

`Expect` **không phải** cơ chế idempotency. `POST` và `PATCH` không mặc định idempotent; `PUT` được HTTP định nghĩa idempotent đối với hiệu ứng dự định, nhưng client vẫn phải xét phiên bản tài nguyên, precondition và các hiệu ứng phụ.

### 13.2. Redirect có thể yêu cầu phát lại body

Một upload tới URL tạm có thể nhận redirect. Với `307 Temporary Redirect` hoặc `308 Permanent Redirect`, client phải giữ **method** khi thực hiện redirect theo ngữ nghĩa, và việc phát lại body lớn đòi hỏi body publisher có thể phát lại nội dung.

Với `303 See Other`, client thường GET tài nguyên được chỉ đến để xem kết quả, không đơn thuần gửi lại toàn bộ upload. Với `301`/`302`, hành vi đổi POST thành GET tồn tại trong nhiều client nên không nên giả định chúng giữ nguyên ý định như `307`/`308`.

**Không tự chuyển credentials hoặc body lớn sang origin khác** khi redirect nếu chưa xác minh destination và chính sách client. `Expect` không bảo vệ khỏi redirect xấu hoặc nơi nhận không đáng tin.

### 13.3. Khi nào không nhận được status?

Các sự cố có thể diễn ra **trước phản hồi HTTP cuối**:

- DNS/TLS handshake lỗi trước khi gửi request.
- Timeout hoặc reset trong lúc client đang chờ 100.
- HTTP/2 stream reset, HTTP/3 stream bị dừng, proxy đóng kết nối.
- Client mất mạng sau khi gửi một phần body.
- Gateway nhận body vượt giới hạn nhưng không thể truyền final response tới client.

Vì vậy, đừng tự suy luận một lỗi mạng là `413` hoặc `500` nếu **không có status thực**. Cần kiểm tra log và request/correlation ID ở nhiều hop.

## 14. Chẩn đoán bằng một ma trận lỗi

| Triệu chứng | Cần kiểm tra | Cách diễn giải đúng |
|---|---|---|
| Thấy `100 Continue` rồi `201 Created` | Client gửi đủ body, response cuối và `Location` | `100` chỉ tạm; **`201`** mới là kết quả tạo tài nguyên. |
| Thấy `100 Continue` rồi `413` | Server/parser có giới hạn sau khi đọc body, proxy buffer, multipart quota | `100` không bảo đảm content sẽ được chấp nhận. |
| Nhận `413` trước khi thấy upload tiến triển | `Content-Length` và body limit ở CDN/proxy/origin | Có thể đã tiết kiệm truyền body. |
| Không bao giờ thấy `100` nhưng upload vẫn chạy | Client timeout chờ 100, server/proxy không gửi, transport behavior | Không nhất thiết `Expect` bị bỏ qua hoàn toàn; kiểm tra trace. |
| Nhận `417 Expectation Failed` | Header `Expect` và hỗ trợ của gateway/server | Là lỗi expectation, không tự bằng `413`. |
| Có final `401`/`403` trước body | Authentication, authorization và nơi phát status | Có thể server từ chối sớm, giảm upload vô ích. |
| Upload nhanh tới CDN nhưng chậm tới origin | Request buffering và giới hạn upstream | Thời điểm client hoàn tất gửi chưa có nghĩa origin đã lưu file. |
| Không có final status, kết nối reset | Timeouts, request framing, stream reset, log nhiều hop | Không bịa ra HTTP status khi client không nhận. |
| Retry POST tạo hai tệp | Idempotency/session upload, trạng thái server khi mất mạng | `Expect` không ngăn thao tác lặp. |
| Upload qua browser không gửi `Expect` | Fetch API và forbidden header names | Không bắt browser JS đặt tùy ý header `Expect`. |

### 14.1. Log nên ghi gì?

Một log quan sát **do ứng dụng tự định nghĩa** có thể gồm:

```text
requestId=req-100
method=POST
target=/v1/uploads
expectContinueRequested=true
declaredContentLength=104857600
actualReceivedBytes=0
responseStatus=413
rejectionLayer=ingress
limitName=body_max_bytes
limitValue=20971520
```

Các trường này không phải field chuẩn của HTTP. **Đừng ghi `actualReceivedBytes=0` nếu tầng tạo log không thực sự biết số byte nhận được.** Khi có thể, đo riêng byte client gửi, byte proxy nhận và byte origin xử lý để chứng minh lợi ích của `Expect`.

Không đưa token, cookie, nội dung tệp riêng tư hoặc URL chứa secrets vào log và trace. Cần redaction, phân quyền truy cập log, thời hạn giữ log phù hợp.

## 15. Bài tập tình huống và đáp án

### Bài 1 — `100` có nghĩa upload thành công?

Client nhận `HTTP/1.1 100 Continue` sau khi gửi headers của một POST upload. Có thể báo thành công cho người dùng ngay không?

**Đáp án:** **Không.** `100` chỉ cho client tiếp tục gửi content. Server vẫn phải nhận/kiểm tra nội dung và trả **final response**; chỉ khi final cho biết thành công mới thông báo upload đã hoàn tất.

### Bài 2 — Từ chối sớm vì size

Client định upload 100 MiB, header có `Content-Length: 104857600`, server giới hạn 20 MiB và trả `413` trước `100`. Client nên làm gì?

**Đáp án:** Xử lý final `413 Content Too Large` và **không tiếp tục chủ động gửi body chưa truyền**. Đối chiếu giới hạn và giảm kích thước/chọn cơ chế upload được phép; không chỉ retry y nguyên.

### Bài 3 — Sau `100` vẫn nhận `415` được không?

Server đã trả `100`, nhưng nội dung thực tế có media type/coding không được hỗ trợ. `415` sau đó có hợp lý không?

**Đáp án:** Có thể. `100` không bảo đảm tất cả validation đã hoàn tất. Nếu server chỉ nhận diện loại content không hỗ trợ khi phân tích nội dung, final `415` có thể phù hợp.

### Bài 4 — Không thấy phản hồi `100`

Client và server chờ nhau: client đợi `100`, server đợi body. Hướng xử lý là gì?

**Đáp án:** Client không được chờ vô hạn; thư viện HTTP nên có **timeout chờ 100** rồi có thể gửi body, hoặc xử lý final response nếu nhận được. Server/stack phải triển khai `Expect` đúng theo giao thức và tránh deadlock.

### Bài 5 — Phân biệt `417` và `413`

Request bị từ chối vì server không xử lý được expectation. Đó là `413 Content Too Large` hay `417 Expectation Failed`?

**Đáp án:** `417` phù hợp với **expectation không thể được đáp ứng**. `413` áp dụng khi request content quá lớn. Nếu gặp `417`, có thể cân nhắc gửi lại không có Expect theo hợp đồng và điều kiện retry; không mặc định đây là lỗi kích thước.

### Bài 6 — HTTP/2 có cần chunked không?

Client dùng HTTP/2 gửi body 100 MiB và `expect: 100-continue`. Có cần thêm `Transfer-Encoding: chunked` như HTTP/1.1 không?

**Đáp án:** Không. HTTP/2 truyền content qua **DATA frames**, không dùng HTTP/1.1 chunked transfer coding. Interim response `100` được biểu diễn bằng HEADERS với `:status: 100` nếu được hỗ trợ.

### Bài 7 — Proxy phát `100`, origin trả `413`

Client thấy `100 Continue` và gửi body; origin sau đó từ chối vì hạn mức thấp hơn. Có phải origin đã cam kết chấp nhận upload vì client đã thấy `100`?

**Đáp án:** Không. `100` có thể được phát bởi một intermediary và dù origin tự phát `100`, đó vẫn chỉ là **cho phép tiếp tục truyền**, không phải cam kết chấp nhận nội dung. Phải đọc final response và điều tra nơi tạo status.

### Bài 8 — Chỉ kiểm tra `Content-Length`

Backend áp hạn mức 10 MiB bằng cách đọc `Content-Length` rồi cho phép request đi tiếp. Client streaming không có trường này. Có đủ an toàn không?

**Đáp án:** Không. Server phải **đếm byte thực nhận**, kiểm soát dữ liệu sau giải nén và các cấu trúc parser. `Expect` không làm header `Content-Length` bắt buộc, cũng không bảo đảm khai báo của client an toàn.

### Bài 9 — Upload mất mạng sau khi gửi hết body

Client nhận `100`, đã gửi xong body rồi mất kết nối trước final response. Có được retry nguyên `POST` tạo tệp không?

**Đáp án:** Không nên tự động retry nếu chưa biết server có xử lý hay chưa. Dùng query trạng thái upload, idempotency key có hợp đồng, tài nguyên PUT với ID xác định hoặc quy trình resumable phù hợp. `Expect` không ngăn tạo trùng.

### Bài 10 — JSON nhỏ và độ trễ cao

Mỗi request chỉ gửi JSON 200 byte nhưng client đều chờ `100`. Lợi hay hại?

**Đáp án:** Thường không cần thiết; thêm một vòng chờ hoặc timeout có thể tăng latency hơn lợi ích tiết kiệm 200 byte. Chỉ bật khi có lý do, và đo đạc trên môi trường thực.

### Bài 11 — Upload nén nhỏ nhưng giải nén rất lớn

Client gửi gzip 1 MiB, server trả `100` rồi phát hiện content giải nén thành 200 MiB, vượt limit. Có mâu thuẫn với `100` không?

**Đáp án:** Không. Server có thể không biết kích thước **sau giải nén** trước khi đọc content. Final `413` hoặc lỗi phù hợp theo chính sách có thể xuất hiện sau `100`; phải đặt cả limit raw/decoded.

### Bài 12 — `curl` và `--expect100-timeout`

`curl` được cấu hình chờ tối đa 2 giây. Không nhận `100` trong khoảng đó, nhưng request vẫn được gửi và cuối cùng nhận `201`. Điều gì đã xảy ra?

**Đáp án:** Client có thể đã **hết thời gian chờ phản hồi tạm** và bắt đầu gửi body theo policy. `201` vẫn là final success. Sự thiếu vắng `100` không đồng nghĩa upload chắc chắn lỗi hoặc server chưa nhận dữ liệu.

## 16. Checklist trước khi bật `Expect` trong sản phẩm

| Câu hỏi | Tiêu chí đáp ứng |
|---|---|
| Body có đủ lớn để việc từ chối sớm mang lại lợi ích? | Có số đo kích thước thực tế, latency và tỉ lệ bị từ chối. |
| Server có thể kiểm tra gì từ headers? | Ít nhất một số điều kiện như kích thước, route, media type hoặc auth. |
| Client có timeout chờ `100` không? | Không có nguy cơ chờ vô hạn; nhận final sớm được xử lý. |
| `100` có bị coi nhầm là thành công không? | UI và SDK chỉ hoàn tất khi nhận final response phù hợp. |
| Proxy/CDN có hỗ trợ và truyền `100` đúng không? | Đã test qua **đường đi thật**, không chỉ localhost. |
| Giới hạn có đồng bộ giữa các tầng không? | Contract upload, CDN, ingress, container và parser nhất quán. |
| Streaming có đếm byte và dọn tài nguyên tạm? | Có; không chỉ tin `Content-Length`. |
| HTTP/1.1–HTTP/2–HTTP/3 có được xử lý đúng framing? | Không gửi chunked trong H2/H3, giữ ngữ nghĩa qua gateway. |
| Nếu final `413`/`417` đến sớm thì sao? | Client ngừng gửi body khi có thể và xử lý retry theo hợp đồng. |
| Kết nối đứt sau upload có xử lý trùng lặp không? | Có cơ chế trạng thái/idempotency/resume theo yêu cầu nghiệp vụ. |
| Redirect có thể phát lại body an toàn không? | Có chính sách destination, credentials và replay. |
| Log có đo đủ hiệu quả thật mà không lộ dữ liệu? | Có response source, byte counts, request ID và redaction. |

## Ghi nhớ

**`Expect: 100-continue` là cơ chế để client gửi headers trước và có cơ hội nhận phản hồi từ chối sớm trước khi truyền content lớn.** Nếu server phản hồi **`100 Continue`**, client có thể tiếp tục gửi body; **final response** mới cho biết thành công hay thất bại. Nếu server trả final `413`, `401` hoặc lỗi khác trước body, client có thể tiết kiệm đáng kể lượng dữ liệu vô ích.

Cơ chế này không bảo đảm server trả 100, không thay thế kiểm tra kích thước thực nhận, không chứng minh quyền truy cập, không cung cấp resumable upload và không tự giải quyết retry. Để thiết kế ổn định, phải đo hành vi **client → CDN/proxy → server**, xét HTTP version, timeout, buffering, framing, stream lifecycle và idempotency.

**Nguồn chuẩn tham khảo:** RFC 9110 (*HTTP Semantics*: `Expect` tại mục 10.1.1, `100 Continue`, `413 Content Too Large` và `417 Expectation Failed`); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 9111 (*HTTP Caching*); RFC 9457 (*Problem Details for HTTP APIs*). Với hành vi `curl`, Java `HttpClient`, Spring Boot/servlet container hoặc CDN, cần đối chiếu tài liệu và thử nghiệm trên đúng phiên bản đang dùng.
