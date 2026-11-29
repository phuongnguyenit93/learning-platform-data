# Kết nối duy trì (persistent connection) và tái sử dụng với HTTP/1.1

Khi ứng dụng gọi `GET /v1/products/42` rồi tiếp tục gọi `GET /v1/products/43`, có phải client mở **hai kết nối TCP**? Với **HTTP/1.1**, câu trả lời là **không nhất thiết**: client có thể gửi hai request trên **cùng một kết nối được duy trì** (*persistent connection*), miễn là cả hai phía còn cho phép tái sử dụng và thông điệp trước đã được xử lý đủ để xác định điểm kết thúc.

Khả năng tái sử dụng kết nối là một cải tiến quan trọng của HTTP/1.1. Nó giảm số lần kết nối TCP (và TLS nếu là HTTPS) phải thiết lập, giúp giảm độ trễ và sử dụng tài nguyên hiệu quả hơn. Nhưng **persistent connection không phải phiên đăng nhập**, không mặc nhiên đồng nghĩa với **HTTP cache**, và cũng không phải **multiplexing** như HTTP/2. Nếu không hiểu đúng ranh giới thông điệp, timeout, proxy và retry, tái sử dụng kết nối thậm chí có thể khiến lỗi khó quan sát hơn.

Bài học trong chương **Kết nối và phiên bản** đi từ request–response cụ thể đến cơ chế kết nối của HTTP/1.1, rồi thực hành với `curl`, Java `HttpClient` và ví dụ reverse proxy. Mục tiêu là đọc đúng **URL, method, status code, headers, body và kết nối** khi nhiều request đi trên cùng một socket.

## 1. Phân biệt ba đối tượng: request, connection và session

Trước khi nói đến keep-alive, cần tách ba cấp:

| Đối tượng | Bản chất | Vòng đời | Ví dụ |
| --- | --- | --- | --- |
| **HTTP request–response** | Một giao dịch logic về tài nguyên và thao tác | Từ lúc gửi request đến khi kết thúc response hoặc gặp lỗi | `GET /v1/products/42` → `200 OK` |
| **TCP/TLS connection** | Đường vận chuyển byte giữa hai peer của một chặng | Từ lúc thiết lập tới khi đóng/reset/timeout | Client ↔ gateway qua HTTPS |
| **User session** | Ngữ cảnh ứng dụng để liên kết các request | Theo cookie/token/session store, có thể lâu hơn nhiều kết nối | Người dùng đã đăng nhập qua `sid` |

Đây là các quan hệ **nhiều–một hoặc nhiều–nhiều**, không có ánh xạ mặc định một–một:

- **Một kết nối HTTP/1.1** có thể vận chuyển **nhiều request–response** liên tiếp.
- **Một request–response logic** có thể đi qua **nhiều kết nối** ở các chặng client → proxy → origin.
- **Một phiên đăng nhập** có thể được dùng ở nhiều request trên nhiều kết nối khác nhau.
- **Một kết nối từ reverse proxy tới origin** có thể lần lượt chuyển request của **nhiều người dùng**, do đó không thể coi socket là định danh người dùng.

```mermaid
flowchart TB
    S["User session\nCookie hoặc access token"] --> R1["Request 1: GET /v1/me"]
    S --> R2["Request 2: GET /v1/orders"]
    S --> R3["Request 3: POST /v1/orders"]
    R1 --> C1["HTTP/1.1 connection A"]
    R2 --> C1
    R3 --> C2["HTTP/1.1 connection B"]
    C1 --> E["HTTPS endpoint"]
    C2 --> E
```

Sơ đồ chỉ minh họa khả năng: request nào sử dụng connection nào là quyết định của client HTTP stack, connection pool và điều kiện thực tế, **không phải luật của session**.

## 2. Vì sao HTTP cần persistent connection?

### 2.1. Chi phí mở kết nối mới

Trong một lần gọi HTTPS đến origin thông thường, client có thể phải:

1. Phân giải hostname nếu chưa có kết quả/kết nối phù hợp.
2. Thiết lập TCP connection (có handshake, chịu ảnh hưởng RTT).
3. Thiết lập TLS để mã hóa và xác thực server, trừ trường hợp cơ chế bảo mật/connection đã được tái sử dụng theo thiết kế.
4. Gửi HTTP request và đợi HTTP response.
5. Giải phóng hoặc duy trì connection tùy HTTP version, chính sách, timeout và khả năng tái sử dụng.

Nếu **mỗi request đều mở TCP/TLS mới**, ứng dụng trả thêm chi phí network round trips, CPU và tài nguyên socket. Với nhiều request đến cùng điểm cuối, overhead có thể đáng kể, đặc biệt khi latency giữa client–server cao.

### 2.2. Trước và sau khi tái sử dụng

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant S as HTTP server

    Note over C,S: Không tái sử dụng: hai connection
    C->>S: TCP/TLS #1 được thiết lập
    C->>S: GET /products/42
    S-->>C: 200 OK + body
    Note over C,S: Đóng connection #1
    C->>S: TCP/TLS #2 được thiết lập
    C->>S: GET /products/43
    S-->>C: 200 OK + body
    Note over C,S: Đóng connection #2
```

```mermaid
sequenceDiagram
    participant C as HTTP/1.1 client
    participant S as HTTP/1.1 server

    Note over C,S: Một TCP/TLS connection
    C->>S: GET /products/42
    S-->>C: 200 OK + body hoàn chỉnh
    Note over C,S: Connection vẫn còn mở
    C->>S: GET /products/43
    S-->>C: 200 OK + body hoàn chỉnh
    Note over C,S: Server hoặc client có thể đóng sau
```

Hai sơ đồ chỉ so sánh **chi phí chặng kết nối**. Chúng không nói rằng hai response giống nhau, rằng origin bỏ qua kiểm tra quyền, hay rằng mỗi lần GET phải truy vấn lại database. HTTP cache là một cơ chế khác, có thể ngăn request thứ hai được gửi ra mạng ngay từ đầu.

## 3. Từ HTTP/1.0 sang HTTP/1.1: mặc định thay đổi

### 3.1. HTTP/1.0 theo cách dùng truyền thống

Một request đơn giản:

```http
GET /v1/products/42 HTTP/1.0
Accept: application/json

```

Trong mô hình HTTP/1.0 cơ bản, server thường **đóng TCP connection sau khi hoàn thành response**. Có những phần mở rộng keep-alive trong triển khai HTTP/1.0, vì thế không nên tuyên bố tất cả HTTP/1.0 đều cấm tái sử dụng. Tuy nhiên, **persistent-by-default** không phải mô hình nền tảng của HTTP/1.0.

### 3.2. HTTP/1.1 mặc định cho phép duy trì kết nối

Request HTTP/1.1:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Response giả định có body `{"id":42}` (9 byte ASCII):

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 9

{"id":42}
```

Trong HTTP/1.1, **persistent connection là mặc định** khi không có chỉ thị đóng và framing của thông điệp cho phép xác định ranh giới chính xác. Sau khi nhận hết 9 byte body của response trên, client có thể tiếp tục gửi request khác trên chính connection đó.

Không cần thêm `Connection: keep-alive` vào **mọi** request HTTP/1.1. Header này đôi khi xuất hiện do công cụ hoặc tương thích lịch sử, nhưng tự nó **không buộc server phải giữ kết nối vĩnh viễn**.

### 3.3. Bảng đối chiếu

| Điểm so sánh | HTTP/1.0 cơ bản | HTTP/1.1 |
| --- | --- | --- |
| Chính sách connection thông dụng | Đóng sau mỗi response | **Duy trì mặc định**, khi các điều kiện đáp ứng |
| Header `Host` | Có thể xuất hiện nhưng không phải yêu cầu nền tảng như HTTP/1.1 | Yêu cầu đối với request HTTP/1.1 theo quy tắc protocol |
| Message framing | Có thể dựa vào đóng kết nối để xác định hết body trong trường hợp phù hợp | `Content-Length`, `Transfer-Encoding: chunked` và các quy tắc body/no-body giúp phân định thông điệp |
| Hỗ trợ keep-alive | Có qua cơ chế mở rộng/tương thích ở một số hệ thống | Mô hình cơ bản của protocol |
| Multiplexing chuẩn như HTTP/2 | Không | Không |
| Cơ chế pipelining | Không phải đặc tính triển khai phổ biến | Có cơ chế pipelining nhưng bị ràng buộc thứ tự response |

**Điểm học chính:** ở HTTP/1.1, câu hỏi không phải “đã gửi `Connection: keep-alive` hay chưa?” mà là “**connection còn hoạt động, cả hai phía có cho phép giữ nó và ranh giới response đã xác định đúng chưa?**”.

## 4. Vòng đời của một persistent HTTP/1.1 connection

Một vòng đời điển hình:

```mermaid
stateDiagram-v2
    [*] --> ChuaKetNoi
    ChuaKetNoi --> DangMo: Thiết lập TCP/TLS thành công
    DangMo --> DangTraoDoi: Gửi request HTTP/1.1
    DangTraoDoi --> RanhRoi: Nhận response đầy đủ, không yêu cầu close
    RanhRoi --> DangTraoDoi: Có request mới, connection còn hợp lệ
    RanhRoi --> DaDong: Idle timeout / chủ động đóng
    DangTraoDoi --> DaDong: Connection: close / EOF / lỗi transport
    DangTraoDoi --> DaDong: Không thể tái sử dụng vì framing/upgrade/tunnel
    DaDong --> [*]
```

**Diễn giải:**

1. **Thiết lập:** client có một TCP connection, và TLS session bảo mật nếu sử dụng HTTPS ở chặng đó.
2. **Trao đổi:** một request–response được gửi và hoàn thành; ứng dụng nhận kết quả `200`, `404` hay status khác.
3. **Rảnh/idle:** connection vẫn mở nhưng hiện chưa có request cần dùng. Nó có thể nằm trong connection pool.
4. **Tái sử dụng:** client gửi request tiếp theo qua connection đó, **nếu phía nhận chưa đóng và protocol state cho phép**.
5. **Đóng:** một bên gửi chỉ thị đóng, hết idle timeout, gặp lỗi mạng, vượt giới hạn số request, server shutdown hoặc có nguyên nhân khác.
6. **Mở lại khi cần:** request sau có thể được gửi trên connection khác. Từ góc nhìn API nghiệp vụ, đây vẫn là một request mới có ngữ nghĩa bình thường.

Không phải mọi đóng kết nối đều là lỗi. Server có quyền chủ động đóng connection sau khi hoàn tất response, kể cả khi client mong muốn tái sử dụng; một HTTP client tốt phải xử lý điều này bình thường.

## 5. Điều kiện quyết định: nhận biết response đã kết thúc ở đâu

HTTP/1.1 truyền nhiều thông điệp trên **một dòng byte TCP liên tục**. Không có ranh giới “message” tự nhiên ở TCP: một lần `read()` có thể trả một phần header, nhiều chunk hoặc dữ liệu từ nhiều lần gửi. Để request sau không bị lẫn vào body trước, mỗi bên phải **xác định chính xác ranh giới HTTP message**.

### 5.1. Content-Length: đếm số byte body

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11

{"ok":true}
```

Body `{"ok":true}` gồm **11 byte ASCII**. Khi đã đọc đủ 11 byte, client biết response kết thúc mà không cần đợi server đóng TCP. Nó có thể bắt đầu request kế tiếp trên persistent connection.

Điều cần nhớ:

- `Content-Length` đếm **byte** của message body theo cách framing phù hợp, không phải số ký tự hiển thị.
- Với UTF-8 tiếng Việt, số byte thường lớn hơn số code point; ứng dụng không được đo body bằng độ dài chuỗi Java rồi mặc định đó là byte count.
- Nếu proxy/ứng dụng thay đổi body, metadata về độ dài phải được cập nhật hợp lệ; giá trị sai có thể gây treo, cắt dữ liệu, nhầm sang message tiếp theo hoặc tạo rủi ro bảo mật.
- Với response dùng content coding như gzip, phải hiểu **body bytes trên đường truyền** tương ứng với representation đã mã hóa, không tính dựa trên JSON chưa nén.

Thư viện HTTP/framework thường tự quản lý `Content-Length`. Không tự viết thủ công field này nếu không chắc cơ chế serializer và framing.

### 5.2. Transfer-Encoding: chunked

Khi chưa biết tổng độ dài response ngay từ đầu, HTTP/1.1 có thể sử dụng **chunked transfer coding**:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Transfer-Encoding: chunked

5
Hello
6
 World
0

```

Trên wire, chunk size và delimiter được mã hóa theo quy tắc (các mốc dòng dùng CRLF). Ở ví dụ: chunk `5` chứa `Hello`, chunk `6` chứa ` World`, và chunk `0` đánh dấu kết thúc các chunk; sau đó có thể có trailer fields phù hợp rồi kết thúc thông điệp.

Khi đọc chunk cuối đúng cách, client biết response kết thúc **dù TCP connection còn mở**. Tầng HTTP library thường **giải mã framing** này trước khi giao representation body cho application code.

`Transfer-Encoding: chunked` không phải nén dữ liệu. Nó **khác** `Content-Encoding: gzip` hoặc `br` vốn liên quan cách representation body được mã hóa.

### 5.3. Các response không có body

Không thể áp một thuật toán “cứ đọc tới Content-Length rồi chờ body” cho mọi status/method. Một số trường hợp có quy tắc **không mang response body**, bao gồm:

- Mọi response **`1xx`** (informational).
- **`204 No Content`** và **`304 Not Modified`**.
- Response cho request **`HEAD`**: header có thể mô tả representation tương ứng nhưng không được truyền body.
- Response **`2xx` cho `CONNECT`** tạo tunnel: kết nối được dùng theo cơ chế tunnel sau khi thiết lập, **không phải** một response body HTTP thông thường.

Ngoài ra `101 Switching Protocols` thay đổi giao thức cho kết nối khi upgrade thành công; không thể tiếp tục giả định connection đó vẫn là persistent HTTP/1.1 request–response thông thường.

### 5.4. Khi ranh giới phụ thuộc đóng kết nối

Trong một số trường hợp HTTP/1.x hợp lệ, response body được phân định bằng việc **server đóng connection**. Đây là cách xác định kết thúc body, nhưng connection **không thể tiếp tục phục vụ request tiếp theo**, vì tín hiệu kết thúc chính là đóng transport.

Sơ đồ:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as HTTP/1.1 server
    C->>S: GET /streamed-content
    S-->>C: Response headers + body kiểu close-delimited
    Note over S,C: Đóng connection để báo kết thúc response
    Note over C: Không thể reuse connection vừa đóng
```

Đối với request/response cần tái sử dụng kết nối, nên dùng framing phù hợp và để HTTP stack xử lý. Không dùng việc **đợi TCP EOF** làm cách đọc response trong mọi trường hợp, vì với persistent connection **EOF có thể không đến cho đến tận idle timeout**.

### 5.5. Framing không nhất quán là nguy cơ thực tế

Thông điệp có thông tin `Content-Length` và `Transfer-Encoding` mâu thuẫn, header framing không hợp lệ hoặc các parser ở proxy/origin diễn giải khác nhau có thể dẫn đến:

- Client chờ mãi vì tưởng body chưa đủ.
- Proxy coi một phần body là request mới.
- Request smuggling/desynchronization khi các intermediary không cùng quy tắc xác định ranh giới message.

Người triển khai không nên chủ động gửi request HTTP/1.1 vừa có `Content-Length` vừa có `Transfer-Encoding` để “tăng tương thích”; sender phải tuân thủ quy tắc framing và **không gửi cả hai một cách tùy tiện**. Ưu tiên thư viện HTTP cập nhật, chuẩn hóa các trường hop-by-hop tại proxy và kiểm tra giới hạn header/body.

## 6. Vai trò thực sự của Connection: keep-alive và Connection: close

### 6.1. HTTP/1.1 không bắt buộc phải gửi keep-alive

Request thông thường:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Nếu framing cho phép và không có chỉ thị đóng, connection có thể vẫn mở sau response. HTTP/1.1 là **persistent mặc định**.

Một số client/server vẫn có thể gửi:

```http
Connection: keep-alive
```

Đây là tín hiệu kết nối có tính lịch sử/tương thích, **không phải nút “bật reuse chắc chắn”**. Server vẫn có thể đóng do idle timeout, giới hạn số request, quá tải hoặc sự cố.

### 6.2. Connection: close

Client có thể yêu cầu server đóng sau response bằng:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Connection: close

```

Server cũng có thể thông báo ý định đóng:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11
Connection: close

{"ok":true}
```

Khi thấy `Connection: close` trong response, client không được tiếp tục gửi request mới qua connection đó. Nó có thể nhận body hoàn chỉnh rồi đóng/quan sát đóng connection. Đóng sau khi trả response thành công **không tự động là một lỗi HTTP**.

### 6.3. Keep-Alive header có phải cam kết?

Ở một số triển khai có thể thấy:

```http
Connection: keep-alive
Keep-Alive: timeout=30, max=100
```

`Keep-Alive` là một cơ chế cung cấp **thông tin gợi ý/giới hạn** trong những môi trường phù hợp, không nên coi các tham số này là hợp đồng đảm bảo mọi server tuân theo chính xác. Cách diễn giải và mức hỗ trợ phụ thuộc sản phẩm và các bên của chặng.

Đặc biệt:

- `timeout=30` không có nghĩa toàn bộ một HTTP request được phép chạy 30 giây; **idle keep-alive timeout** và **request processing timeout** khác nhau.
- `max=100` không có nghĩa mọi kết nối chắc chắn dùng đủ 100 request; có thể đóng sớm hơn.
- Chính sách server hoặc proxy có thể **không công bố** các giới hạn thực tế trong response header.

### 6.4. Connection là header hop-by-hop

`Connection` chỉ áp dụng cho **kết nối hiện tại** giữa hai peer. Nếu request đi qua reverse proxy, nó không phải một lệnh end-to-end buộc origin giữ connection với browser.

Ví dụ client có thể gửi `Connection: close` tới CDN; CDN vẫn có thể tái sử dụng **upstream connection riêng** tới gateway/origin theo chính sách của nó. Proxy phải xử lý các trường connection-specific theo quy tắc giao thức, bao gồm các field được liệt kê trong `Connection`, thay vì chuyển tiếp nguyên xi.

Không dùng `Connection` làm nơi nhét metadata nghiệp vụ hoặc định danh người dùng.

## 7. Tái sử dụng không có nghĩa pipelining và càng không có nghĩa multiplexing

Ba khái niệm dễ bị gom chung:

| Cơ chế | Cách gửi request | Quy tắc response | Có phổ biến trong HTTP/1.1? |
| --- | --- | --- | --- |
| **Sequential reuse** | Gửi request 2 **sau khi** response 1 đã hoàn chỉnh | Response 1 rồi response 2 | **Có** |
| **Pipelining** | Gửi request 2 khi response 1 chưa về hết | Response phải trả **đúng thứ tự request** trên connection | Cơ chế tồn tại nhưng triển khai client/browser dùng hạn chế |
| **Multiplexing** | Nhiều stream độc lập có thể tiến triển đan xen | Có thể hoàn tất khác thứ tự request | **Không** trong HTTP/1.1; có ở HTTP/2/3 |

### 7.1. Sequential reuse

```mermaid
sequenceDiagram
    participant C as HTTP/1.1 client
    participant S as Server
    C->>S: GET /fast
    S-->>C: 200 + body hoàn chỉnh
    C->>S: GET /next
    S-->>C: 200 + body hoàn chỉnh
```

Kết nối mở xuyên hai request, nhưng **không** có hai response lẫn nhau.

### 7.2. HTTP/1.1 pipelining

```mermaid
sequenceDiagram
    participant C as HTTP/1.1 client
    participant S as Server
    C->>S: GET /slow
    C->>S: GET /fast (pipelined)
    Note over S: Response phải theo thứ tự request
    S-->>C: 200 cho /slow
    S-->>C: 200 cho /fast
```

Ngay cả khi server xử lý `/fast` xong trước, response `/fast` trên cùng kết nối không được nhảy lên trước `/slow`. Đây là **head-of-line blocking** do thứ tự response ở HTTP/1.1 pipelining.

Trong thực tế, nhiều HTTP client **không dùng pipelining**, mà chọn sequential reuse hoặc mở nhiều connection để có concurrency. Không nên tự suy “đã có keep-alive thì hai request tự động chạy song song trên cùng connection”.

### 7.3. So với HTTP/2 và HTTP/3

- **HTTP/2:** sử dụng binary frames, nhiều HTTP streams trên một TCP connection và có thể xen kẽ frames của các response.
- **HTTP/3:** dùng QUIC streams trên UDP, hỗ trợ multiplexing và tránh một loại head-of-line blocking giữa các stream do việc khôi phục byte TCP tuần tự.
- **HTTP/1.1:** gửi thông điệp dạng văn bản/framing HTTP/1.1, không có stream multiplexing chuẩn.

Tuy vậy, cả HTTP/2 lẫn HTTP/3 vẫn duy trì **HTTP semantics** như `GET`, `POST`, `200`, `404`, `Cache-Control`, `ETag`. Phiên bản thay đổi cách truyền, không thay thế phân quyền, transaction hay chính sách retry nghiệp vụ.

## 8. Connection pooling: thư viện tái sử dụng kết nối như thế nào?

**Connection pool** là tập các connection mà HTTP client/gateway/runtime quản lý để tránh tạo mới liên tục.

Một HTTP client có thể:

1. Nhận yêu cầu gọi `https://api.example.test/v1/products/42`.
2. Kiểm tra pool có connection đến endpoint phù hợp và còn có thể dùng không.
3. Nếu có, sử dụng lại; nếu không, mở TCP/TLS mới.
4. Gửi request, đọc response theo đúng protocol/framing.
5. Trả connection về pool khi có thể, hoặc loại bỏ nếu response chưa hoàn chỉnh/đã đóng/lỗi.

```mermaid
flowchart TD
    R["Ứng dụng yêu cầu GET"] --> P{"Pool có connection phù hợp?"}
    P -->|"Có"| V{"Connection vẫn hợp lệ?"}
    V -->|"Có"| USE["Gửi request HTTP/1.1"]
    V -->|"Không"| OPEN["Tạo connection mới"]
    P -->|"Không"| OPEN
    OPEN --> USE
    USE --> RESP{"Response đã hoàn chỉnh?"}
    RESP -->|"Có, connection reusable"| IDLE["Trả connection về pool"]
    RESP -->|"Không hoặc đã close/error"| DISC["Loại khỏi pool"]
```

Đây là mô hình khái niệm. HTTP client thực tế có thể có connection limit, queueing, chính sách coalescing, proxy tunneling, eviction, kiểm tra idle socket và nhiều tối ưu khác.

### 8.1. “Cùng hostname” chưa đủ để bảo đảm cùng connection

Khả năng reuse còn phụ thuộc:

- **Scheme, host, port** và địa chỉ endpoint theo chính sách của thư viện.
- **Proxy configuration:** request trực tiếp và request qua forward proxy có thể thuộc những pool/chặng khác.
- **TLS:** chứng chỉ, SNI, chính sách trust và các thuộc tính của secure connection.
- **Khả năng server/peer:** connection còn sống, không `Connection: close`, không hết idle timeout, framing đúng.
- **Giới hạn song song:** một connection HTTP/1.1 thường chỉ phục vụ một request đang có response theo sequential reuse; concurrent requests có thể cần nhiều connections.
- **Connection policy:** client có thể đóng hoặc mở mới vì an toàn, tuổi thọ, cấu hình hay cân bằng endpoint.

Nếu DNS cho cùng host thay đổi IP, các connection cũ có thể vẫn nối tới endpoint cũ cho đến khi được đóng theo policy; TTL DNS **không phải lệnh ép đóng ngay mọi connection đang tồn tại**.

### 8.2. Pool không phải cache nội dung

Connection pool giữ **đường truyền có thể dùng lại**, còn HTTP cache giữ **representation đã nhận**.

| Tình huống | Có network HTTP request mới? | Có thể reuse TCP/TLS connection? |
| --- | --- | --- |
| Browser/CDN cache HIT còn fresh | Ở tầng đó có thể **không** gửi request mới tới origin | Không cần connection upstream mới cho lượt này |
| Cache MISS | Có request tới chặng sau | Có thể dùng connection đã tồn tại |
| Revalidate bằng `If-None-Match` | Có conditional HTTP request | Có thể dùng connection cũ; response có thể `304` |
| Hai GET liên tiếp không cache | Có hai request logic | Có thể chạy sequentially trên một HTTP/1.1 connection |
| Hai POST độc lập | Có hai request và có thể hai side effect | Có thể dùng cùng connection nhưng nghiệp vụ vẫn độc lập |

Việc **trả response từ cache** và việc **tái sử dụng connection** là hai tối ưu hóa độc lập. Đừng suy luận “`200` từ cache” chỉ từ log báo “Re-using existing connection”.

## 9. Idle timeout, giới hạn connection và cuộc đua đóng–gửi

Một persistent connection không mở mãi.

### 9.1. Các timeout khác nhau

| Loại giới hạn | Bắt đầu/kết thúc ở đâu | Tác động điển hình |
| --- | --- | --- |
| **TCP connect timeout** | Khi client/proxy cố thiết lập kết nối mới | Không nối được endpoint trong giới hạn |
| **TLS handshake timeout** | Khi thiết lập TLS | Không xác lập được kênh bảo mật |
| **HTTP request timeout / deadline** | Trong vòng đời request theo client/runtime | Hủy, báo lỗi hoặc trả status phù hợp |
| **Read/write timeout** | Khi chờ tiến triển I/O, theo semantics thư viện | Đứt hoặc timeout trong lúc trao đổi |
| **Keep-alive idle timeout** | Khi connection đang **rảnh** giữa các request | Server/client/proxy đóng connection chưa sử dụng |
| **Maximum requests per connection** | Số request được cho trên một connection | Đóng sau một ngưỡng theo chính sách |
| **Connection lifetime** | Tuổi tối đa của connection | Thay connection định kỳ, dù vẫn có thể hoạt động |

**Idle timeout khác request timeout.** Một connection được phép idle 30 giây không có nghĩa xử lý một request chạy 30 giây là hợp lệ; và ngược lại một request nhanh không đảm bảo connection sẽ còn mở 30 giây sau response.

### 9.2. Idle close race

Một kịch bản phổ biến:

1. Client giữ connection trong pool sau response.
2. Server đóng connection do hết idle timeout.
3. Gần cùng thời điểm, client chọn connection đó để gửi request mới.
4. Client có thể gặp EOF, connection reset hoặc lỗi I/O.

```mermaid
sequenceDiagram
    participant C as HTTP/1.1 client pool
    participant S as Server
    Note over C,S: Response trước đã hoàn chỉnh
    Note over C,S: Connection đang idle
    S-->>C: Đóng TCP vì idle timeout
    Note over C: Pool có thể chưa nhận biết kịp
    C->>S: Thử gửi GET mới trên connection cũ
    Note over C,S: Có thể gặp EOF / connection reset
    Note over C: Thư viện có thể mở connection khác theo policy
```

**Không mặc định đây là bug nghiệp vụ.** Nhưng việc thư viện có được thử lại request hay không tùy chính sách và thời điểm lỗi. Nếu request mới là `POST` thanh toán, không được tái gửi vô điều kiện khi **không biết server đã nhận và xử lý chưa**.

### 9.3. Trạng thái connection từ hai phía có thể không đồng bộ

TCP không cung cấp bảo đảm “client luôn biết ngay khi peer vừa đóng” trước lúc thực hiện I/O tiếp theo. Load balancer, NAT, firewall hoặc mạng trung gian cũng có thể làm connection hết hiệu lực trong khi ứng dụng chưa nhận thông báo.

Các giải pháp vận hành có thể gồm:

- Cấu hình idle timeout và pool eviction phù hợp giữa client và upstream.
- Quản lý giới hạn tuổi connection, số request/connection, readiness và graceful shutdown.
- Kiểm soát retry có giới hạn khi gặp lỗi có thể phục hồi.
- Quan sát socket errors, upstream connection resets và tỷ lệ reuse.
- Không nhầm **TCP keepalive probes** của hệ điều hành với **HTTP/1.1 persistent connection**: chúng là cơ chế khác nhau, không thay thế quy tắc framing HTTP.

## 10. HTTP/1.1 và proxy: mỗi chặng có connection riêng

Giả sử request đi theo đường:

```mermaid
flowchart LR
    C["Mobile client"] -->|"HTTPS, HTTP/1.1"| E["CDN / Edge"]
    E -->|"HTTP/1.1 upstream"| G["API gateway"]
    G -->|"HTTP/1.1 pool"| O["Origin service"]
```

Đây là **ba chặng kết nối có thể tái sử dụng độc lập**. Client có thể đóng connection tới edge, nhưng edge vẫn duy trì upstream connections tới gateway; gateway có thể pool connections tới origin cho request của nhiều client khác nhau.

### 10.1. Một request đi qua nhiều TCP connections

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Edge reverse proxy
    participant O as Origin
    Note over C,E: Connection A
    Note over E,O: Connection B (được pool riêng)
    C->>E: GET /v1/products/42
    E->>O: Forward GET qua connection B
    O-->>E: 200 OK + body
    E-->>C: 200 OK + body
    Note over C,E: Connection A có thể đóng
    Note over E,O: Connection B vẫn có thể được reuse
```

Vì vậy:

- `Connection: close` ở **chặng client → edge** không tự động yêu cầu **edge → origin** cũng đóng.
- `Connection: keep-alive` ở một response public không chứng minh upstream đang dùng một connection duy nhất.
- Origin thấy IP/port của gateway, không nhất thiết của browser.
- Một connection upstream tới origin có thể phục vụ nhiều người dùng theo thứ tự; xác thực/phân quyền phải dựa trên **credential/ngữ cảnh từng request**, không phải connection ID.

### 10.2. TLS termination theo chặng

Client có thể dùng HTTPS đến CDN, sau đó CDN mở HTTPS hoặc HTTP khác đến origin. Persistent connection được quản lý trên **chặng cụ thể**; TLS session tới edge không tự lan sang origin.

Nếu forward proxy dùng `CONNECT` để tạo tunnel HTTPS, tunnel có vòng đời riêng: proxy chuyển byte TLS thông thường mà không nhìn thấy HTTP bên trong nếu không thực hiện TLS inspection. Một tunnel CONNECT đã chuyển sang truyền dữ liệu opaque **không phải** một HTTP/1.1 connection thông thường để proxy tự tách các `GET` bên trong khi không giải mã TLS.

### 10.3. Hop-by-hop fields qua proxy

HTTP/1.1 có các trường thông tin liên quan connection hiện tại, nhất là `Connection` và những field được liệt kê trong đó. Intermediary phải xử lý chúng theo quy tắc hop-by-hop, **không chuyển tiếp nguyên xi như metadata nghiệp vụ end-to-end**.

Khi proxy chuyển đổi HTTP/1.1 sang HTTP/2 hoặc HTTP/3, nó cũng phải tuân thủ các quy tắc header/framing của version mới. Ví dụ **không gửi `Connection: keep-alive` hoặc `Transfer-Encoding: chunked` như header HTTP/2/3 thông thường**.

## 11. Cân bằng tải và keep-alive: phân phối request không luôn đồng đều

Với **L4 load balancer**, việc chọn backend thường diễn ra theo kết nối/flow. Nếu client giữ một TCP connection lâu, **nhiều request HTTP/1.1** trên connection ấy có thể tiếp tục tới cùng backend, dù thuật toán round robin phân phối các **kết nối mới**.

```mermaid
flowchart LR
    C["Client có TCP connection lâu"] --> LB["L4 load balancer"]
    LB --> A["Backend A"]
    LB -.-> B["Backend B"]
    LB -.-> D["Backend C"]
```

Các mũi tên nét đứt trong sơ đồ tượng trưng các backend còn lại, **không phải** ba request đã được gửi tới tất cả backend. Khi cần cân bằng trên từng HTTP request, một L7 proxy/load balancer có thể đưa ra quyết định ở mức request, nhưng nó vẫn có thể áp dụng affinity, reuse upstream connections và các chính sách riêng.

### 11.1. Ảnh hưởng của long-lived connection

- Cân bằng theo **connection count** có thể không phản ánh chính xác mức tải khi từng request có thời gian/chi phí khác nhau.
- Khi bổ sung backend mới, **connection cũ không mặc nhiên chuyển sang backend mới**.
- Khi drain một instance, hệ thống cần ngừng cấp request mới theo chính sách và cho request đang chạy hoàn thành khi có thể; sau đó đóng idle connections hoặc kết thúc theo giới hạn.
- Chỉ vì client nói “keep-alive” không có nghĩa LB phải tiếp tục dùng một backend đã unhealthy.

### 11.2. Không gắn session đăng nhập với một socket

Nếu server lưu user session chỉ trong bộ nhớ một instance, việc request sau được gửi sang replica khác có thể làm mất trạng thái ứng dụng. Giải pháp đúng thuộc về **session store chia sẻ**, cơ chế token hoặc sticky session được thiết kế, **không phải chỉ cố giữ TCP connection mở**.

Sticky session cũng không đồng nghĩa persistent connection: LB có thể duy trì affinity qua **nhiều kết nối** bằng cookie hoặc khóa khác theo cấu hình.

## 12. Retry sau lỗi trên connection đã reuse

Retry là vấn đề khó nhất khi một kết nối bị mất sau khi request bắt đầu gửi.

### 12.1. Phân biệt hai thời điểm

**Trường hợp A — chắc chắn request chưa được truyền tới server:** client có thể mở connection khác và thực hiện request nếu policy cho phép. Tuy nhiên, muốn kết luận “chắc chắn chưa gửi”, phải dựa vào thông tin đáng tin từ HTTP stack; chỉ nhìn một exception chung có thể chưa đủ.

**Trường hợp B — không biết server đã nhận request hay chưa:** client đã gửi một phần hoặc toàn bộ bytes, rồi gặp reset/timeout trước khi nhận response. Khi ấy server có thể **đã thực hiện tác dụng phụ**.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order origin
    participant D as Database
    C->>G: POST /v1/orders
    G->>O: Forward POST
    O->>D: Ghi đơn và COMMIT
    D-->>O: Thành công
    Note over C,G: Kết nối bị đóng/reset trước response
    O-->>G: 201 Created + Location
    Note over C: Không biết chắc response/side effect
```

Sự cố **không phải** tự động “chưa tạo đơn”. Nếu gửi lại `POST` mà không có hợp đồng idempotency, có thể tạo đơn thứ hai.

### 12.2. Semantics của method quyết định khả năng retry

| Method | Ý nghĩa liên quan retry |
| --- | --- |
| `GET` | Safe, idempotent theo HTTP semantics; thường phù hợp retry khi lỗi tạm thời, với giới hạn/backoff |
| `HEAD` | Safe/idempotent, thường tương tự GET về policy retry |
| `PUT` | Idempotent theo ngữ nghĩa phương thức, nhưng hệ thống vẫn phải triển khai và quan sát side effects đúng |
| `DELETE` | Idempotent về intended effect, song response lần đầu/lần sau có thể khác nhau |
| `POST` | Không mặc định idempotent; cần hợp đồng riêng để replay an toàn |
| `PATCH` | Không mặc định idempotent; phụ thuộc cách patch được định nghĩa và điều kiện cập nhật |

Đối với thao tác ghi quan trọng, nên dùng **idempotency key**, version/precondition, tra cứu trạng thái hoặc quy trình đối soát được API quy định. Một header `Idempotency-Key` chỉ có hiệu lực nếu server **thực sự hỗ trợ cơ chế kiểm tra và lưu kết quả**.

### 12.3. Retry ở nhiều tầng có thể nhân tải

Nếu client, gateway và origin đều retry ba lần cho cùng một lỗi downstream, lượng request có thể tăng mạnh theo số tầng. Cần xác định:

- Tầng nào chịu trách nhiệm retry.
- Loại lỗi nào được phép retry, method nào an toàn.
- Giới hạn số lần, tổng deadline, backoff/jitter.
- Xử lý `Retry-After` ở các status phù hợp khi được cung cấp.
- Cách kiểm tra kết quả nghiệp vụ nếu response bị mất.

**Persistent connection cải thiện chi phí truyền**, không hứa “exactly once processing” và không giải quyết idempotency.

## 13. Cache, redirect và content negotiation vẫn hoạt động theo ngữ nghĩa HTTP

### 13.1. Cache HIT không đồng nghĩa reuse TCP

Giả sử origin trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product42-v7"

{"id":42}
```

Nếu browser HTTP cache HIT, request tiếp theo có thể **không đi ra mạng**. Nếu cache stale và gửi conditional GET:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "product42-v7"

```

Server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "product42-v7"
Cache-Control: public, max-age=60

```

`304` **không có body**. Cache sử dụng representation đã lưu. Conditional request ấy có thể dùng TCP connection cũ **hoặc mở connection mới**; caching và connection reuse không ràng buộc nhau.

### 13.2. Redirect tạo HTTP request mới

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example.test/v2/products/42
Content-Length: 0

```

Sau response này, client **có thể tạo request mới** tới `Location`. Nếu cùng scheme/host/port và connection còn phù hợp, client **có thể reuse** connection; nếu redirect sang host khác, có thể cần kết nối khác. Không suy từ redirect rằng server phải đóng TCP, và cũng không suy từ “đã reuse TCP” rằng đó vẫn là **cùng request logic**.

Với `307`/`308`, client tự theo redirect phải giữ method/body. `303` thường dẫn đến `GET` (ngoại trừ `HEAD`). `301`/`302` có hành vi lịch sử với một số request POST; khi bật auto-follow trong HTTP client cần kiểm tra policy.

### 13.3. Content negotiation

Client có thể gửi:

```http
GET /v1/reports/7 HTTP/1.1
Host: api.example.test
Accept: application/pdf
Accept-Language: vi
Accept-Encoding: gzip, br

```

Origin có thể tạo PDF tiếng Việt hoặc trả `406 Not Acceptable` nếu không có representation phù hợp với các điều kiện. Header `Vary` giúp HTTP cache phân biệt representation theo request headers liên quan. `Content-Encoding` mô tả nén body, khác `Transfer-Encoding: chunked` dùng để chia thông điệp HTTP/1.1, và **khác TLS** mã hóa kết nối.

Các ngữ nghĩa này **không đổi** chỉ vì request thứ hai dùng TCP connection đã tồn tại.

## 14. Java 17 HttpClient: tái sử dụng cùng một client object

Trong Java, cách thực dụng để tạo điều kiện reuse là **tạo một `HttpClient` và sử dụng lại**, thay vì liên tục tạo client mới cho mỗi request. Mẫu sau dùng Java 17+, `java.net.http.HttpClient` và tập trung HTTP/1.1.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class Http11PersistentDemo {
    private static final HttpClient CLIENT = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_1_1)
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    private static void get(String path)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://localhost:8080" + path))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        // send() đọc hoàn chỉnh body bằng BodyHandlers.ofString().
        HttpResponse<String> response = CLIENT.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Path: " + path);
        System.out.println("Version: " + response.version());
        System.out.println("Status: " + response.statusCode());
        System.out.println("Body: " + response.body());
    }

    public static void main(String[] args) throws Exception {
        get("/v1/products/42");
        get("/v1/products/43");
    }
}
```

**Điểm cần hiểu:**

1. **Cùng một `HttpClient`** có thể quản lý connection pool và tạo điều kiện tái sử dụng các kết nối phù hợp.
2. Dùng `Version.HTTP_1_1` để tập trung vào cơ chế HTTP/1.1; đây không phải cách thay đổi HTTP version mà proxy upstream sử dụng.
3. `CLIENT.send()` với `BodyHandlers.ofString()` nhận body thành chuỗi; code ví dụ đã hoàn tất việc nhận response trước khi gửi request tiếp theo.
4. **Không thể khẳng định chắc chắn hai request đã dùng cùng TCP connection chỉ từ đoạn code.** Server, client, HTTP headers và điều kiện mạng có thể khiến connection cũ đóng và client mở mới.
5. Mỗi request có timeout riêng; kết nối trong pool có thể tồn tại giữa hai lời gọi nhưng có thể đóng vì idle timeout.
6. `response.version()` cho biết version mà Java client giao tiếp, **không hiển thị connection ID hoặc chứng minh connection reuse**.
7. API local phải thực sự chạy; đường dẫn `/v1/products/42`, `/v1/products/43` chỉ là ví dụ endpoint.

### 14.1. Ứng dụng nghiệp vụ không cần thao tác trực tiếp TCP socket

Business code có thể gọi một phương thức client như `getProduct(42)`. Chính HTTP library đảm nhiệm socket, framing, kết nối và lỗi I/O. Ứng dụng cần quản lý lifecycle của client theo môi trường, deadline, status và retry policy; không nên tự xây chuỗi HTTP/1.1 thô để tối ưu keep-alive.

Nếu dùng nhiều thread gọi client cùng lúc, HTTP library có thể **tạo nhiều connection** hoặc áp chính sách concurrency thích hợp; không được giả định tất cả đồng thời cùng đi trên một connection HTTP/1.1.

## 15. Dùng curl quan sát reuse, thay vì đoán từ header

Để quan sát HTTP/1.1 connection reuse bằng `curl`, nên gửi **nhiều URL trong cùng một tiến trình curl** tới cùng endpoint và đọc verbose output.

### 15.1. Ví dụ local

Giả sử có server HTTP/1.1 hoạt động ở `http://127.0.0.1:8080`:

```bash
curl --verbose --http1.1 \
  http://127.0.0.1:8080/v1/products/42 \
  http://127.0.0.1:8080/v1/products/43
```

Các dấu hiệu `curl` có thể in (phụ thuộc phiên bản/build và response thực tế):

- Kết nối được mở tới `127.0.0.1:8080`.
- Sau response thứ nhất, công cụ giữ connection cho request kế tiếp.
- Dòng tương tự **“Re-using existing connection”** hoặc thông tin connection ID không đổi.
- Nếu server trả `Connection: close` hoặc đóng sớm, `curl` mở kết nối mới và verbose thể hiện điều đó.

Hai **tiến trình curl riêng biệt** thường không chia sẻ cùng một TCP connection pool. Vì vậy chạy lệnh `curl` hai lần ở hai cửa sổ terminal **không phải thử nghiệm hợp lệ** để xác minh reuse của một client instance.

### 15.2. Quan sát Connection: close

```bash
curl --verbose --http1.1 \
  --header 'Connection: close' \
  http://127.0.0.1:8080/v1/products/42 \
  http://127.0.0.1:8080/v1/products/43
```

Khi client yêu cầu đóng connection theo HTTP/1.1, không nên kỳ vọng cùng connection vẫn được dùng cho request kế tiếp. Dù vậy, hãy dựa vào verbose output thay vì chỉ nhìn header; một số server có thể đóng vì lý do khác trong cả hai lần thử.

**Lưu ý quan trọng:** tham số `--no-keepalive` của `curl` liên quan **TCP keepalive probes**, **không phải công tắc chuẩn để tắt HTTP/1.1 persistent connection**. Khi muốn quan sát khác biệt HTTP-level, dùng header `Connection: close` hoặc lựa chọn quản lý kết nối phù hợp của công cụ.

### 15.3. Đọc timing cẩn thận

Một công cụ như curl có thể cung cấp:

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'connect=%{time_connect} starttransfer=%{time_starttransfer} total=%{time_total}\n' \
  --http1.1 http://127.0.0.1:8080/v1/products/42
```

- `time_connect` liên quan thời điểm hoàn tất kết nối TCP theo cách công cụ đo.
- `time_starttransfer` liên quan thời gian tới byte đầu của response.
- `time_total` là tổng thời gian request theo phép đo của curl.

Giá trị rất nhỏ hoặc bằng 0 ở một lần đo **không tự chứng minh connection reuse**, nhất là với host local và cơ chế làm tròn. Kết hợp **verbose connection events**, server access log và nhiều mẫu đo thay vì suy từ một con số.

### 15.4. Quan sát framing response

```bash
curl --include --http1.1 \
  http://127.0.0.1:8080/v1/products/42

curl --head --http1.1 \
  http://127.0.0.1:8080/v1/products/42
```

Đọc `Content-Length` hoặc `Transfer-Encoding` nếu server có gửi. `HEAD` không mang response body, dù header `Content-Length` có thể mô tả độ dài biểu diễn tương ứng của `GET`. Không được tự coi `HEAD` là response có body rồi chờ số byte trong header đó.

Lệnh `curl --head` gửi request HEAD; endpoint thực tế cần hỗ trợ hoặc có hành vi phù hợp. Không dùng raw wire output chứa token/cookie để chia sẻ công khai; `--verbose` có thể lộ thông tin nhạy cảm.

## 16. Ví dụ reverse proxy Nginx: hai phía connection độc lập

Giả sử Nginx đứng trước backend HTTP server `127.0.0.1:8080`, nhận HTTP/1.1 ở port `8081` và chuyển tiếp upstream. Ví dụ minh họa:

```nginx
upstream product_backend {
    server 127.0.0.1:8080;
    keepalive 16;
}

server {
    listen 8081;
    server_name api.internal.example.test;

    # Giới hạn idle keep-alive cho kết nối phía client của Nginx.
    keepalive_timeout 30s;
    keepalive_requests 1000;

    location /v1/products/ {
        proxy_pass http://product_backend;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header Connection "";

        proxy_connect_timeout 3s;
        proxy_read_timeout 10s;
    }
}
```

Đọc đúng từng ý:

1. `upstream product_backend` xác định một backend nội bộ. `keepalive 16` cấu hình cache **tối đa số idle upstream connections trên mỗi worker theo cơ chế Nginx**, không phải “chỉ có tối đa 16 request đang chạy” cho toàn hệ thống.
2. `proxy_http_version 1.1` giúp Nginx dùng HTTP/1.1 trên **chặng Nginx → backend**.
3. `proxy_set_header Connection "";` tránh tự đưa một field `Connection` không cần thiết xuống upstream, tạo điều kiện để giữ connection upstream theo chính sách và khả năng backend.
4. `keepalive_timeout 30s` trong block server là chính sách idle keep-alive ở phía **client → Nginx**. Không phải thời hạn tối đa để backend xử lý request.
5. `keepalive_requests 1000` là giới hạn tối đa số request trên một connection phía client theo cấu hình ví dụ, **không đảm bảo connection đạt tới 1000**.
6. `proxy_connect_timeout` liên quan thiết lập kết nối upstream; `proxy_read_timeout` là khoảng thời gian chờ tiến triển đọc upstream theo ngữ nghĩa Nginx, **không phải một deadline tuyệt đối đơn giản cho mọi request**.
7. `Host $host` ở ví dụ là lựa chọn cấu hình; production cần bảo đảm upstream mong đợi authority đúng và kiểm soát Host/forwarded headers tại ranh giới tin cậy.

Ở sản phẩm/phiên bản cụ thể, cần đọc tài liệu chính thức để hiểu chi tiết default và các giới hạn, đặc biệt khi có TLS, connection draining, upstream health checks hoặc nhiều worker.

### 16.1. Hai pool độc lập

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx reverse proxy
    participant O as Origin

    Note over C,N: Downstream connection A
    Note over N,O: Upstream connection B
    C->>N: GET /v1/products/42
    N->>O: GET /v1/products/42 qua B
    O-->>N: 200 + body
    N-->>C: 200 + body
    Note over C,N: A có thể bị đóng vì idle
    Note over N,O: B có thể vẫn nằm trong upstream keepalive pool
    Note over N,O: B cũng có thể đóng độc lập vì policy của origin
```

**Điểm mấu chốt:** `Connection: close` của client không tự yêu cầu origin đóng connection B; Nginx phải xử lý trường connection-specific theo quy tắc proxy và pool của nó.

## 17. Chẩn đoán các lỗi thường liên quan keep-alive

| Hiện tượng | Nguyên nhân có thể | Bằng chứng cần tìm |
| --- | --- | --- |
| Request đầu thành công, request sau thỉnh thoảng `connection reset` | Server/proxy đóng idle connection đúng lúc client reuse | Client pool logs, FIN/RST, idle timeout ở cả hai phía |
| Mỗi request đều mở TCP/TLS mới | Client không reuse object/pool, server trả `Connection: close`, response/framing không reusable | Verbose connect events, response headers, server config |
| Client chờ mãi sau body ngắn | Message framing sai hoặc client đang chờ EOF trên connection persistent | `Content-Length`, chunked delimiters, packet/log parser |
| Client gặp `unexpected EOF` trước khi nhận đủ body | Peer đóng giữa body hoặc body length sai | Framing, timeout, proxy logs |
| Proxy có nhiều upstream connections nhưng ít request | Pool size, idle timeout, từng worker, nhiều target hoặc affinity | Metrics connections active/idle, per-upstream logs |
| Sau deploy, connection tới instance cũ vẫn tồn tại | Graceful drain/connection lifetime chưa phù hợp | LB config, active connection metrics, rollout timing |
| Server trả `502 Bad Gateway` | Không kết nối/nhận upstream response hợp lệ | Gateway connect/error logs và origin logs |
| Server trả `504 Gateway Timeout` | Gateway chờ upstream quá lâu | Upstream read timeout, origin latency, DB span |
| Client chỉ thấy timeout, không có HTTP status | Lỗi transport hoặc client deadline trước response | Client logs, request ID, server transaction |
| POST bị xử lý hai lần | Retry không an toàn sau lỗi connection | Idempotency records, trace theo request, nghiệp vụ tạo bản ghi |

### 17.1. Phân biệt status với lỗi vận chuyển

- `502 Bad Gateway` và `504 Gateway Timeout` là **HTTP response** khi một gateway tạo/chuyển những mã này theo điều kiện.
- TCP reset, TLS error và client-side socket timeout có thể **không có HTTP status**.
- `408 Request Timeout` là một HTTP status do server tạo khi không nhận đủ request theo điều kiện tương ứng, **không giống** client tự timeout.
- `200 OK` được nhận đầy đủ không cho biết server có giữ connection sau đó hay không.
- `401 Unauthorized` hoặc `404 Not Found` **không tự bắt buộc đóng TCP connection**, trừ khi framing/chính sách khác yêu cầu.

Khi lỗi xảy ra **sau khi response headers đã được gửi**, server không thể luôn đổi status đã truyền thành `500`. Một response streaming có thể bị cắt giữa body trong khi client đã thấy status `200`.

### 17.2. Hướng điều tra theo chặng

1. **Client:** request ID, URL/method, có reused connection không, thời gian mở socket và lỗi I/O.
2. **DNS/TLS:** có lỗi trước HTTP hay không; nếu có, chưa thể suy ra HTTP status.
3. **CDN/gateway:** connection đã được đóng/giữ ở chặng nào, cache HIT/MISS, upstream status và connect/read timeout.
4. **Origin HTTP runtime:** request đã được parse/route chưa, response body có framing đúng không, active/idle connections bao nhiêu.
5. **Business service:** endpoint xử lý gì, có commit dữ liệu hoặc gọi downstream không, latency và retry behavior.
6. **Response path:** response có được chuyển đủ body về client không, có bị đóng bởi proxy/transport không.
7. **Sau cùng:** chỉnh timeout, pool size, request limit, connection draining hoặc policy retry ở **tầng có bằng chứng**, không chỉ tăng mọi timeout lên cùng một số.

### 17.3. Quan sát nhưng không lộ thông tin nhạy cảm

Để nối log các thành phần, có thể dùng request/trace ID đã kiểm tra qua ranh giới tin cậy. `X-Request-ID` hoặc `traceparent` phục vụ correlation; chúng **không phải** credential. Không log `Authorization`, session cookie, mật khẩu hay thông tin cá nhân chỉ để xác minh reuse.

Connection ID thường chỉ có ý nghĩa **trong từng chặng**, nhất là khi qua proxy. Một request ID có thể theo request qua nhiều chặng; **không dùng một remote IP/port làm ID duy nhất cho user hoặc request**.

## 18. Các hiểu nhầm thường gặp

- **“Mỗi HTTP request cần mở một TCP connection.”** Sai. HTTP/1.1 có persistent connection mặc định và có thể reuse.
- **“Có `Connection: keep-alive` thì server bắt buộc giữ socket mãi.”** Sai. Peer có thể đóng do timeout, policy, shutdown hoặc lỗi.
- **“Không có `Connection: keep-alive` nghĩa là HTTP/1.1 đóng sau response.”** Sai. Persistent là mặc định khi đủ điều kiện.
- **“`Connection: close` là HTTP status lỗi.”** Sai. Đây là chỉ thị về vòng đời connection.
- **“Đọc hết response JSON thì luôn chắc chắn connection reusable.”** Còn cần framing hợp lệ và peer chưa đóng; response close-delimited/upgrade/tunnel có quy tắc riêng.
- **“`Content-Length` là số ký tự UTF-8.”** Sai. Nó liên quan số byte của HTTP message body theo cách framing áp dụng.
- **“`Transfer-Encoding: chunked` là gzip.”** Sai. Chunked dùng framing HTTP/1.1; gzip là content coding.
- **“HTTP/1.1 keep-alive cho nhiều request chạy đồng thời trên một stream.”** Sai. Sequential reuse không phải multiplexing; pipelining có ràng buộc thứ tự.
- **“Pipelining chính là HTTP/2.”** Sai. HTTP/2 cho streams interleaved, còn pipelined HTTP/1.1 trả response theo thứ tự request.
- **“Connection pool là HTTP cache.”** Sai. Pool giữ socket, cache giữ representation.
- **“Idle timeout bằng request timeout.”** Sai. Một cái đo khoảng nhàn rỗi, một cái áp dụng khi request đang xử lý/chờ.
- **“TCP keepalive probes và HTTP keep-alive là cùng một cấu hình.”** Sai. Chúng thuộc hai lớp khác nhau.
- **“`Connection: close` từ browser bắt origin đóng socket qua proxy.”** Sai. Connection-specific fields chỉ có phạm vi chặng hiện tại.
- **“Một upstream socket là một user session.”** Sai. Gateway có thể tái sử dụng cùng socket cho nhiều user.
- **“Client retry được mọi POST khi idle keep-alive bị reset.”** Sai. Server có thể đã thực hiện thao tác; cần idempotency/đối soát.
- **“HTTP/3 chỉ là HTTP/1.1 có keep-alive lâu hơn.”** Sai. HTTP/3 có QUIC transport và stream/framing khác.
- **“Cache HIT nghĩa là server reuse một connection.”** Sai. Cache có thể ngăn tạo request mới đến origin.
- **“Status `504` chứng minh origin chưa nhận request.”** Sai. Nó cho biết gateway timeout, không xác định chắc tình trạng xử lý upstream.

## 19. Tình huống tự kiểm tra

**Tình huống A.** Client gửi hai `GET` liên tiếp tới cùng host bằng HTTP/1.1, server trả response đầu có `Content-Length` hợp lệ và không có `Connection: close`. Client có *thể* dùng lại TCP connection không? Có *chắc chắn* không?

**Tình huống B.** Response `200` có `Content-Length: 11` và body `{"ok":true}`. Tại sao client không cần chờ TCP close để biết response đã kết thúc?

**Tình huống C.** Server trả response bằng `Transfer-Encoding: chunked`, gửi chunk cuối `0` rồi giữ connection mở. Client phải đọc đến đâu để kết thúc body?

**Tình huống D.** Client gửi request `HEAD /v1/products/42`, response có `Content-Length` mô tả representation tương ứng. Có nên đợi số byte body đó trước khi gửi request khác không?

**Tình huống E.** `curl --verbose` cho thấy connection được reuse cho hai GET, nhưng cả hai đều trả JSON khác nhau. Đây có phải lỗi connection reuse không?

**Tình huống F.** Một HTTP/1.1 client gửi pipeline `GET /slow` rồi `GET /fast`. `/fast` xử lý xong trước. Server có thể trả response của `/fast` trước trên cùng connection không?

**Tình huống G.** Nginx có connection A tới browser và connection B tới origin. Browser gửi `Connection: close`. Có bắt buộc origin đóng connection B cùng lúc không?

**Tình huống H.** Một pool tái sử dụng idle connection, nhưng server vừa đóng do idle timeout. Request mới gặp `connection reset`. Có chắc đây là lỗi nghiệp vụ? Có được retry mọi POST không?

**Tình huống I.** Client `POST /v1/orders` qua connection đã reuse; origin commit đơn hàng, response bị mất. Client chỉ thấy timeout. Cần kiểm tra gì trước khi gửi lại?

**Tình huống J.** Browser có cache HIT cho `GET /v1/products/42`. Có thể nói browser “đã reuse HTTP/1.1 connection tới origin” cho request này không?

**Tình huống K.** Một load balancer L4 phân phối backend theo connection. Một client giữ HTTP/1.1 connection lâu và gửi 20 GET tuần tự. Có bắt buộc các GET đi tới nhiều backend không?

**Tình huống L.** Gateway dùng HTTP/2 tới client nhưng HTTP/1.1 tới origin. Header `Connection: keep-alive` từ chặng HTTP/1.1 có nên xuất hiện nguyên xi ở HTTP/2 không?

**Tình huống M.** Java code dùng cùng một `HttpClient` cho hai request và nhận `response.version() == HTTP_1_1`. Điều đó đã chứng minh connection reuse chưa? Cần quan sát bằng cách nào?

**Tình huống N.** `curl --no-keepalive` có phải cách chuẩn để buộc HTTP/1.1 đóng sau mỗi response không? Nên dùng cơ chế gì để thử riêng việc đóng ở tầng HTTP?

### Gợi ý đối chiếu

1. **A:** Có thể reuse khi connection còn sống, hai phía cho phép và framing hoàn chỉnh. **Không chắc chắn**, vì peer có thể đóng sớm hoặc pool chọn connection khác.
2. **B:** `Content-Length: 11` xác định số byte body cần đọc; sau 11 byte, response đã kết thúc theo framing.
3. **C:** Đọc và giải mã các chunk theo quy tắc, đến chunk size `0` và phần trailer/kết thúc thông điệp hợp lệ; **không** cần đợi TCP EOF.
4. **D:** Không. Response cho `HEAD` không mang body; header có thể mô tả kích thước representation GET tương ứng.
5. **E:** Không. Hai request HTTP độc lập có thể nhận hai dữ liệu khác nhau trên cùng connection; socket reuse không phải response cache.
6. **F:** Không. HTTP/1.1 pipelining giữ thứ tự response, gây HOL khi request đầu chậm.
7. **G:** Không. A và B là hai connections độc lập; proxy xử lý `Connection` theo phạm vi chặng.
8. **H:** Đây có thể là idle-close race ở transport. Retry phải theo method, khả năng server đã nhận request và hợp đồng idempotency; không retry POST vô điều kiện.
9. **I:** Kiểm tra idempotency key/trạng thái đơn hàng/transaction và trace; client timeout không chứng minh chưa commit.
10. **J:** Không. Browser cache HIT có thể phục vụ ngay mà không gửi HTTP request ra mạng.
11. **K:** Không. L4 có thể giữ toàn bộ TCP connection tới một backend; 20 request trên connection có thể tới cùng đích.
12. **L:** Không. HTTP/2 có quy tắc connection/header riêng; hop-by-hop `Connection` của HTTP/1.1 phải được xử lý/loại bỏ.
13. **M:** Chưa. `response.version()` chỉ cho biết HTTP version của chặng Java client. Cần client connection logs, verbose trace hoặc log/mạng ở endpoint để chứng minh reuse.
14. **N:** Không. `--no-keepalive` liên quan TCP keepalive probes. Muốn thử HTTP-level close, dùng `Connection: close` trong request và quan sát connection events.

---

**Ghi nhớ:** **HTTP/1.1 cho phép duy trì và tái sử dụng TCP/TLS connection theo mặc định**, giúp gửi nhiều request–response nối tiếp mà không phải mở lại socket mỗi lần. Để tái sử dụng an toàn, hai phía phải biết **response kết thúc ở đâu** (nhờ `Content-Length`, chunked framing hoặc quy tắc no-body), connection còn hoạt động và không bị yêu cầu đóng. `Connection: close`, idle timeout, connection pooling, proxy và retry đều ảnh hưởng vòng đời này. **Tái sử dụng connection không phải multiplexing, không phải cache và không phải session đăng nhập**; khi response thất lạc, hãy kiểm tra side effect và idempotency trước khi gửi lại request.
