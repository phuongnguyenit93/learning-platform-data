# Phản hồi tạm thời (informational) và phản hồi cuối cùng

Một lần gửi HTTP request không nhất thiết chỉ tạo ra **một khối header phản hồi**. Server có thể gửi một hoặc nhiều **phản hồi tạm thời** (informational responses, nhóm `1xx`) trong lúc vẫn đang xử lý request, rồi mới gửi **phản hồi cuối cùng** (final response) để thông báo kết quả. Trường hợp đặc biệt là `101 Switching Protocols`: sau khi đồng ý nâng cấp giao thức, kết nối chuyển sang giao thức khác và không tiếp tục bằng một phản hồi HTTP thông thường.

Đối với hành trình HTTP request–response từ URL, method, header, body đến kết nối và phiên bản HTTP, phân biệt hai loại phản hồi này giúp client:

- Không nhầm `100 Continue` hoặc `103 Early Hints` với kết quả thành công của tác vụ.
- Biết **khi nào gửi tiếp request body** nếu dùng `Expect: 100-continue`.
- Hiểu vì sao có thể thấy nhiều mã phản hồi cho cùng một request trong log.
- Xử lý cache, redirect, content negotiation và lỗi truyền tải theo **mã cuối cùng**, trừ trường hợp chuyển giao thức `101`.
- Phát hiện trường hợp luồng truyền bị ngắt sau phản hồi tạm thời nhưng **chưa hề có kết quả cuối cùng**.

## 1. Một request, nhiều phản hồi: thứ tự thông điệp

Trong một trao đổi HTTP thông thường:

1. Client gửi request đến URL với method và các request headers. Tùy method, request có thể kèm body.
2. Server **có thể** gửi các phản hồi nhóm `1xx`, mỗi phản hồi có mã và có thể có headers, nhưng **không có response content/body**.
3. Server gửi một phản hồi cuối cùng với mã **không thuộc nhóm `1xx`** (thường là `2xx`, `3xx`, `4xx` hoặc `5xx`).
4. Client xử lý status, headers và body của phản hồi cuối cùng theo method và ngữ nghĩa HTTP. Nếu kết nối còn dùng được, nó có thể phục vụ request khác.

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant S as HTTP server
    C->>S: Request (method, URL, headers)
    opt Server có thông tin tạm thời
        S-->>C: 1xx + headers, không có body
        S-->>C: 1xx khác (nếu có)
    end
    S-->>C: Final status (2xx/3xx/4xx/5xx) + headers
    opt Final response cho phép và có content
        S-->>C: Response content
    end
    Note over C,S: 101 Switching Protocols là ngoại lệ: chuyển giao thức
```

**Phản hồi cuối cùng** ở đây nghĩa là *kết quả cuối cùng của một request cụ thể*. Nó không nhất thiết là thành công: `404 Not Found` và `503 Service Unavailable` vẫn là final responses. `302 Found` cũng là phản hồi cuối cùng của request ban đầu; nếu client theo redirect, nó tạo **request mới** đến URI khác và sẽ nhận phản hồi của request mới đó.

> Quy tắc đọc log: đừng lấy mã xuất hiện **đầu tiên** làm kết quả của request. Hãy xác định phản hồi kết thúc trao đổi HTTP, hoặc phát hiện trường hợp chuyển giao thức `101`.

## 2. Phản hồi tạm thời là gì?

**Informational response** là phản hồi có mã từ `100` đến `199`. Nó cung cấp thông tin sớm như “có thể gửi body”, “đang xử lý” hoặc “có gợi ý tài nguyên phụ”. Client thường phải tiếp tục chờ phản hồi cuối cùng sau thông điệp tạm thời.

| Mã | Tên | Thông báo điều gì? | Client nên làm gì? |
|---|---|---|---|
| `100 Continue` | Tiếp tục | Server đã nhận phần đầu request và cho phép tiến hành gửi content dự kiến | Gửi tiếp request body, rồi đợi final response |
| `101 Switching Protocols` | Chuyển giao thức | Server đồng ý chuyển giao thức theo cơ chế upgrade | Chuyển cách xử lý kết nối sang giao thức mới; **không đợi một final HTTP response thông thường** |
| `102 Processing` | Đang xử lý | Trạng thái mở rộng từng dùng trong WebDAV để báo thao tác còn được xử lý | Nếu gặp, tiếp tục chờ kết quả; mã này hiếm gặp trong HTTP phổ thông |
| `103 Early Hints` | Gợi ý sớm | Server gửi metadata sớm, thường là `Link` để client có thể chuẩn bị tải tài nguyên | Có thể xử lý hints, nhưng vẫn chờ final response để quyết định kết quả |

Không phải server nào cũng phát ra `1xx` và không phải HTTP client nào cũng hiển thị chúng ở API mức cao. Một giao dịch đơn giản thường chỉ nhìn thấy `200 OK` hoặc mã final khác. **Thiếu `1xx` không có nghĩa là lỗi**.

Các đặc tính quan trọng:

- **Không có response body:** với HTTP/1.1, phần header của mỗi `1xx` kết thúc bằng dòng trống (`CRLF CRLF`); byte tiếp theo thuộc giai đoạn trao đổi kế tiếp, không phải body của `1xx`.
- **Có thể có nhiều phản hồi tạm thời:** ví dụ gợi ý sớm và tiếp tục xử lý, rồi mới có final response. Không giả định chỉ tồn tại tối đa một `1xx`.
- **Không khẳng định kết quả thành công:** `100 Continue` có thể đi trước `422 Unprocessable Content`, `103 Early Hints` có thể đi trước `404 Not Found`.
- **Không tự đóng kết nối:** các `1xx` thông thường là các tín hiệu trong tiến trình trao đổi. Chúng không có nghĩa request đã hoàn tất.
- **Ngoại lệ `101`:** phản hồi này thuộc nhóm `1xx` nhưng đánh dấu điểm chuyển sang giao thức khác thay vì đợi final HTTP response kiểu thông thường.

## 3. `100 Continue` và cơ chế `Expect: 100-continue`

### 3.1. Bài toán: body lớn và khả năng bị từ chối sớm

Giả sử client định upload một tệp lớn qua `POST /files`. Nếu server có thể từ chối chỉ dựa trên request headers, việc gửi toàn bộ file trước khi biết kết quả sẽ tốn băng thông và thời gian. Client có thể thêm:

```http
POST /files HTTP/1.1
Host: upload.example.test
Content-Type: application/octet-stream
Content-Length: 1048576
Expect: 100-continue

```

Trong ví dụ này, client gửi **request line và headers trước**, tạm hoãn gửi 1.048.576 byte content. Nếu server chấp nhận cho tiếp tục giai đoạn gửi content, nó có thể trả:

```http
HTTP/1.1 100 Continue

```

Client gửi tiếp 1.048.576 byte request body, rồi server xử lý và trả kết quả, ví dụ:

```http
HTTP/1.1 201 Created
Location: /files/7ac9
Content-Length: 0

```

Sơ đồ thứ tự:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: POST /files + headers + Expect: 100-continue
    S-->>C: 100 Continue
    C->>S: Gửi request body
    S-->>C: 201 Created + Location (final)
```

`100` xác nhận server cho phép **tiếp tục truyền request content**; nó **không** bảo đảm file hợp lệ, server sẽ lưu file hay kết quả cuối là `2xx`. Sau khi nhận đủ nội dung, server vẫn có thể trả `400`, `409`, `413`, `415`, `422` hoặc `5xx`.

### 3.2. Server có thể gửi final response trước khi nhận body

Nếu request bị từ chối ngay từ headers, server có thể trả một phản hồi **cuối cùng** thay vì `100`:

```http
HTTP/1.1 413 Content Too Large
Content-Type: text/plain; charset=utf-8
Connection: close

Upload vượt giới hạn.
```

Ví dụ dùng `Connection: close` để thể hiện server đóng kết nối sau khi trả phản hồi trong HTTP/1.1. Khi nhận final response sớm, client không nên mặc nhiên tiếp tục gửi toàn bộ body. Tùy giao thức, trạng thái truyền và chính sách kết nối, client/server còn cần xử lý phần content chưa gửi hoặc chưa đọc để kết nối tiếp tục an toàn.

Nếu server không hỗ trợ kỳ vọng đã gửi, nó có thể đáp `417 Expectation Failed`. Client không thể suy ra rằng **mọi** server đều trả `100`: server có thể gửi final response trực tiếp, và client có thể chủ động gửi content sau một thời gian chờ để tránh kẹt khi server im lặng. Thời gian chờ và hành vi cụ thể tùy thư viện HTTP.

### 3.3. Những điều dễ hiểu sai về `100`

| Suy luận sai | Cách hiểu đúng |
|---|---|
| “Thấy `100` nghĩa là upload thành công.” | Chưa; phải đợi final response, chẳng hạn `201` hoặc `422`. |
| “Client chỉ gửi body khi chắc chắn đã nhận `100`.” | Nhiều client có giới hạn chờ; server có thể không gửi `100` và client vẫn phải tránh chờ vô hạn. |
| “Server nhận đủ toàn bộ file rồi mới trả `100`.” | `100` thường được gửi **trước** khi nhận request body. |
| “Có `100` thì chắc chắn request đến origin server.” | Proxy/gateway có thể tham gia xử lý; muốn kết luận nguồn phản hồi phải xem toàn bộ đường đi. |

Trong HTTP/1.1, khi request có `Expect: 100-continue` và content, client có thể giữ body lại trong thời gian ngắn. Với kết nối lâu dài, việc quyết định ai đọc/sẽ gửi phần body còn lại là một phần của quản lý framing và tái sử dụng kết nối.

## 4. `103 Early Hints`: hướng dẫn client chuẩn bị sớm

Một trang HTML có thể cần CSS, JavaScript hoặc font. Khi server đang chuẩn bị response cuối, nó có thể thông báo sớm tài nguyên mà client **có thể** cần:

```http
GET /dashboard HTTP/1.1
Host: www.example.test
Accept: text/html

HTTP/1.1 103 Early Hints
Link: </assets/app.css>; rel=preload; as=style
Link: </assets/app.js>; rel=preload; as=script

HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Connection: close

<!doctype html>
<html><head><title>Dashboard</title></head><body>...</body></html>
```

Đây là cách trình bày **thứ tự thông điệp** để dễ quan sát: client gửi `GET`, server gửi `103` trước, sau đó gửi `200` kèm HTML. Trong thực tế mỗi HTTP/1.1 response header block kết thúc bằng dòng trống. `Connection: close` trong ví dụ làm rõ việc kết thúc body bằng đóng kết nối ở HTTP/1.1.

Nếu client hỗ trợ Early Hints, nó có thể chủ động tải CSS/JS trong thời gian server còn tạo HTML. Việc này **có thể** cải thiện thời gian hiển thị, nhưng không bảo đảm trình duyệt sẽ xử lý mọi gợi ý.

### Điều `103` không bảo đảm

- Không bảo đảm final response sẽ là `200`; server có thể trả `302`, `404` hoặc `500` sau đó.
- Không phải body của trang và không được render như HTML cuối.
- Không thay thế `Cache-Control`, `Content-Type`, `Set-Cookie`, CORS hay các quy tắc an toàn phải áp dụng cho **final response**. Hints chỉ là thông tin dự kiến; client không nên coi chúng là chính sách cuối cùng.
- Không bắt buộc xuất hiện đúng một lần. Server có thể gửi nhiều `103`; cũng có thể không gửi `103` nào.

`103` đặc biệt hữu ích khi server hoặc CDN mất thời gian dựng trang nhưng sớm biết tài nguyên phụ. Cần cẩn thận với gợi ý dẫn đến tài nguyên nhạy cảm hoặc tài nguyên thay đổi theo người dùng; HTTP client có thể bắt đầu yêu cầu tài nguyên được gợi ý trước khi thấy kết quả cuối.

## 5. `101 Switching Protocols`: một ngoại lệ quan trọng

`101 Switching Protocols` được dùng khi server chấp nhận yêu cầu **đổi giao thức** cho kết nối HTTP/1.1, ví dụ cơ chế WebSocket handshake:

```http
GET /chat HTTP/1.1
Host: ws.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==

HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=

[Các frame WebSocket bắt đầu sau đây]
```

Các header `Upgrade`, `Connection` và `Sec-WebSocket-*` thuộc handshake tương ứng. Sau dòng trống kết thúc header `101`, hai bên giao tiếp theo **giao thức WebSocket**, không đợi thêm `200 OK` hay `204 No Content` cho cùng request HTTP ban đầu.

Điểm cần nhớ:

- `101` **thuộc nhóm `1xx`**, nhưng xử lý đặc biệt: chuyển giao thức là điểm kết thúc pha HTTP/1.1 của cuộc trao đổi.
- Việc nâng cấp chỉ thành công khi handshake hợp lệ theo giao thức đích; riêng mã `101` không thay thế mọi bước kiểm tra của giao thức đó.
- **HTTP/2 và HTTP/3 không dùng `101`** theo cách nâng cấp HTTP/1.1. Ví dụ WebSocket trên HTTP/2 dùng cơ chế *extended CONNECT* với quy tắc riêng; không sao chép nguyên handshake `101` của HTTP/1.1.
- Nếu server từ chối nâng cấp và trả `400`, `403` hoặc mã final khác, client xử lý phản hồi HTTP bình thường.

Nếu công cụ giám sát gộp tất cả mã `1xx` thành “đang chờ final”, nó sẽ báo timeout sai cho kết nối đã chuyển thành WebSocket hợp lệ. Hãy xử lý `101` theo nhánh riêng.

## 6. Phản hồi cuối cùng: kết quả của request cụ thể

Phản hồi cuối cùng là response mà client dùng để đánh giá request đã được xử lý với kết quả gì. Nó thường có mã ngoài nhóm `1xx`:

| Nhóm final | Ví dụ | Cách client diễn giải |
|---|---|---|
| `2xx` thành công | `200 OK`, `201 Created`, `204 No Content` | Thành công theo **ngữ nghĩa mã cụ thể**; `204` không có body |
| `3xx` chuyển hướng/điều kiện cache | `302 Found`, `307 Temporary Redirect`, `304 Not Modified` | Đây là kết quả final của request hiện tại; có thể cần request mới hoặc dùng cache |
| `4xx` vấn đề ở phía request | `400 Bad Request`, `401 Unauthorized`, `429 Too Many Requests` | Kiểm tra request, xác thực, giới hạn tần suất |
| `5xx` lỗi phía server/tầng trung gian | `500 Internal Server Error`, `503 Service Unavailable`, `504 Gateway Timeout` | Cân nhắc ghi log, retry có giới hạn và tính idempotent |

Hai thao tác cần phân biệt:

**Kết thúc HTTP request hiện tại:** nhận `307 Temporary Redirect` với `Location: /new-path` là đã có final response cho request này. Nếu client theo hướng dẫn, client gửi **một request khác** đến `/new-path`; request mới có thể lại nhận `103` rồi `200`.

**Kết thúc nhận content:** với `200`, body có thể tiếp tục được truyền sau khi đã nhận status và headers. Phải đọc đủ theo quy tắc framing hoặc stream. Nếu kết nối đứt giữa body, client đã thấy **mã final** nhưng chưa chắc đã nhận **response hoàn chỉnh**.

### 6.1. Final response không đồng nghĩa luôn có body

Một số trường hợp không có response content:

- `204 No Content` và `304 Not Modified`.
- Response cho method `HEAD`.
- Response có status `205 Reset Content`.
- Phản hồi thành công cho `CONNECT` trong trường hợp thiết lập tunnel theo quy tắc của method đó.

Đối với `304`, final response thông báo validator phù hợp và client có thể sử dụng representation đã cache theo quy tắc cache. Không cần có body mới. Đối với `HEAD`, server có thể gửi metadata hữu ích mà không kèm response content.

### 6.2. Final response có thể đến ngay lập tức

Không bắt buộc server phải gửi `100`, `103` hoặc bất kỳ `1xx` nào. Request thông thường:

```http
GET /health HTTP/1.1
Host: api.example.test

HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 2

OK
```

Đây là trao đổi hợp lệ gồm **một final response duy nhất**. Ngược lại, một yêu cầu không được phép:

```http
GET /admin HTTP/1.1
Host: api.example.test

HTTP/1.1 403 Forbidden
Content-Length: 0

```

Mã `403` vẫn là final dù server không gửi body và không có bất kỳ phản hồi tạm thời nào trước đó.

## 7. Cách biểu diễn trong HTTP/1.1, HTTP/2 và HTTP/3

HTTP giữ nguyên ngữ nghĩa *informational* và *final* qua các phiên bản, nhưng cách biểu diễn thông điệp trên đường truyền thay đổi.

| Khía cạnh | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Mã trạng thái | Status line, ví dụ `HTTP/1.1 103 Early Hints` | Pseudo-header `:status` trong HEADERS | `:status` trong HEADERS trên QUIC stream |
| Truyền `1xx` | Một hoặc nhiều khối header, mỗi khối có status line và dòng trống | Các HEADERS dành cho informational response trước HEADERS final | Các HEADERS dành cho informational response trước HEADERS final |
| Truyền body | Byte stream theo framing HTTP/1.1 như `Content-Length` hoặc chunked | DATA frames trên stream; hoàn tất stream theo framing | DATA frames trên request stream; kết thúc theo framing/stream |
| `101 Switching Protocols` | Dùng trong cơ chế upgrade phù hợp | Không dùng `101` | Không dùng `101` |

Ví dụ **mô tả logic** HTTP/2, không phải byte trên wire:

```text
HEADERS  stream=5  :status=103
                   link=</app.css>; rel=preload; as=style
HEADERS  stream=5  :status=200
                   content-type=text/html
DATA     stream=5  "<html>..."
END_STREAM stream=5
```

Với HTTP/2 và HTTP/3, không đọc từng dòng status text trên socket để nhận diện response; thư viện giao thức sẽ decode frame và trả về thông tin tương ứng. Phản hồi informational không mang DATA content riêng; các HEADERS của final response mới bắt đầu phần response cuối cùng. `Connection: Upgrade` là cú pháp quản lý kết nối của HTTP/1.1, không được đưa nguyên sang HTTP/2/3.

## 8. Proxy, CDN và các chuỗi trao đổi

Trên đường truyền client → CDN → reverse proxy → application server, một tầng trung gian có thể tham gia gửi hoặc chuyển tiếp phản hồi tạm thời. Bởi vậy:

- Thấy `100 Continue` ở client chỉ xác nhận **một bên trên đường truyền** đã phản hồi cho phép tiếp tục; chưa chắc application server đã nhận và kiểm tra toàn bộ body.
- `103 Early Hints` có thể được phát ở một tầng trung gian để client chuẩn bị tải tài nguyên trước khi backend hoàn tất phản hồi cuối.
- Một số proxy, thư viện hoặc hạ tầng không chuyển tiếp/không phơi bày đầy đủ các `1xx` ở lớp API. Khi phân tích log, phải biết điểm thu thập dữ liệu nằm ở đâu.
- Redirect qua nhiều hop có thể tạo **nhiều request khác nhau**, mỗi request có các `1xx` và một final response riêng. Không ghép `103` của hop đầu với `200` của hop sau thành một giao dịch đơn.

Ví dụ redirect hai bước:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Server A
    participant B as Server B
    C->>A: GET /old
    A-->>C: 302 Found + Location: /new (final của /old)
    C->>B: GET /new
    B-->>C: 103 Early Hints (interim của /new)
    B-->>C: 200 OK + HTML (final của /new)
```

Trong sơ đồ trên, Server B đại diện nơi xử lý request mới; client có thể thực tế gửi cả hai request đến cùng host. Điều quan trọng là **hai request khác nhau**, không phải hai final responses của cùng một request.

## 9. Khi đã nhận `1xx` nhưng chưa có phản hồi cuối cùng

Đây là tình huống phân tích lỗi phổ biến: client thấy server đã phản hồi sớm nhưng không nhận được kết quả cuối.

| Dấu hiệu | Điều biết chắc | Điều chưa thể kết luận |
|---|---|---|
| Nhận `100 Continue` rồi timeout | Một tầng HTTP đã cho phép gửi tiếp body | Chưa biết request đã xử lý thành công hay chưa |
| Nhận `103 Early Hints` rồi kết nối bị ngắt | Đã có metadata gợi ý sớm | Không biết final status đáng lẽ là `200`, `404` hay `5xx` |
| Nhận `102 Processing` rồi timeout | Đã có thông báo đang xử lý | Chưa biết tác vụ hoàn thành hay thất bại |
| Nhận `200 OK` nhưng content bị cắt giữa chừng | Đã có final status `200` | Không thể coi body tải được là đầy đủ |
| Nhận `101 Switching Protocols` rồi có WebSocket frames | Handshake HTTP đã chuyển giao thức (nếu hợp lệ) | Không nên đợi thêm final HTTP response cho handshake |

Phân biệt hai kết luận sau:

1. **Không nhận final status:** lỗi kết nối/timeout có thể khiến client không biết kết quả. Không tự gán một mã `500` hoặc `504` trừ khi thực sự nhận được response HTTP mang mã đó.
2. **Đã nhận final status nhưng body chưa hoàn chỉnh:** status đã được gửi, tuy nhiên trao đổi có thể thất bại trong quá trình chuyển nội dung. Với tải file/streaming, cần cơ chế xác minh số byte, checksum hoặc kiểm tra framing tùy giao thức.

Đặc biệt với thao tác có tác dụng phụ (tạo đơn hàng, thanh toán, ghi dữ liệu), timeout sau `100` hoặc sau khi gửi request body có thể xảy ra **sau khi server đã thực hiện thao tác**. Retry cần xét tính idempotent và, nếu API hỗ trợ, idempotency key để hạn chế lặp tác dụng phụ.

## 10. Thực hành quan sát bằng curl và Java

### 10.1. Dùng curl để xem nhiều response headers

Cú pháp minh họa trên hệ thống thử nghiệm; thay hostname, endpoint và file bằng môi trường có thể kiểm soát:

```bash
# Quan sát header và trao đổi HTTP/1.1; endpoint có thể trả 100, rồi final.
curl --http1.1 -v \
  -H 'Expect: 100-continue' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @large.bin \
  https://upload.example.test/files

# Chỉ ra rõ đường redirect: bỏ -L để thấy final status 3xx.
curl --http1.1 -i https://www.example.test/old

# Theo redirect nếu cần xem kết quả của request ở từng hop.
curl --http1.1 -v -L https://www.example.test/old
```

Trong log verbose, các dòng bắt đầu bằng `>` thường mô tả request gửi đi; dòng bắt đầu bằng `<` mô tả response nhận về. Nếu server gửi `100` trước `201`, hãy đọc **cả hai khối header**. Với `-L`, log có thể chứa nhiều request/response tương ứng với nhiều redirect hop; đừng nhầm `302` và `200` là hai final responses của cùng một request.

Vì không phải endpoint nào cũng sinh `100` hay `103`, các lệnh này **không bảo đảm** sẽ nhìn thấy mã `1xx`. Để thử `103` cần server/CDN được cấu hình phát Early Hints. `-v` có thể in header nhạy cảm, nên tránh chia sẻ nguyên log mang token/cookie.

### 10.2. Java HttpClient: API mức cao thường trả final response

Ví dụ Java 11+ dùng cơ chế `expectContinue(true)`, để thư viện có thể thực hiện handshake thích hợp trước khi gửi file:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Path;

public class ContinueUpload {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://upload.example.test/files"))
                .expectContinue(true)
                .header("Content-Type", "application/octet-stream")
                .POST(HttpRequest.BodyPublishers.ofFile(Path.of("large.bin")))
                .build();

        HttpResponse<String> response =
                client.send(request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Final status: " + response.statusCode());
        System.out.println("Location: " + response.headers()
                .firstValue("Location").orElse("(không có)"));
        System.out.println("Final body: " + response.body());
    }
}
```

Hầu hết ứng dụng dùng `response.statusCode()` để đọc **kết quả cuối cùng**; các phản hồi tạm thời như `100 Continue` thường được HTTP client xử lý nội bộ. Không mặc định callback `send()` cho phép truy cập từng `1xx`. Nếu cần nghiên cứu chính xác thời điểm phát và nhận early responses, nên quan sát trace của HTTP client, proxy hoặc công cụ phân tích giao thức phù hợp.

Ví dụ này tập trung vào thứ tự response nên chưa cấu hình timeout, giới hạn file, kiểm tra response content type hoặc xử lý retry cho production. Endpoint là ví dụ giả định.

## 11. Checklist để phân tích thông điệp thực tế

Khi nhìn thấy nhiều dòng status trong trace, hãy tự kiểm tra:

1. **Có bao nhiêu request?** Phân biệt redirect hop, request mới trên cùng kết nối và response của từng request.
2. **Mã nào là informational?** Các mã `100`, `102`, `103` là tín hiệu tạm; `101` là nhánh đổi giao thức đặc biệt.
3. **Có final response chưa?** Nếu chưa, không tự kết luận xử lý thành công. Nếu đã có, đọc status đó để quyết định bước tiếp theo.
4. **Request body được gửi lúc nào?** Với `Expect: 100-continue`, xem quá trình chờ, gửi body và khả năng server trả final response sớm.
5. **Headers thuộc response nào?** `Link` của `103` là hints; headers của final response mới cung cấp kết quả/metadata cuối của representation.
6. **Có response content không?** `1xx` không mang body; final response có thể có hoặc không, tùy status và method.
7. **Có lỗi mạng hay lỗi giao thức không?** Timeout sau `1xx` khác `504 Gateway Timeout` thực nhận; kết nối rớt giữa body khác tải hoàn tất.
8. **Phiên bản nào đang chạy?** HTTP/1.1 đọc status line, HTTP/2 và HTTP/3 đọc `:status` trong HEADERS; upgrade `101` là trường hợp đặc thù HTTP/1.1.

**Ghi nhớ:** một request có thể nhận nhiều thông báo `1xx`, nhưng trong trao đổi HTTP thông thường chỉ có **một final response** quyết định kết quả của request. `100` hỗ trợ gửi request body; `103` cung cấp hints; `101` chuyển giao thức và thoát khỏi luồng HTTP thông thường. Đọc đúng ranh giới giữa chúng là điều kiện để hiểu log, xử lý body, redirect, cache và lỗi kết nối chính xác.
