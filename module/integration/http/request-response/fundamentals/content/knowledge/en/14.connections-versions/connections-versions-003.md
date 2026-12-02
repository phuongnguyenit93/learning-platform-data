# Connection: close và vòng đời đóng kết nối HTTP/1.1

HTTP/1.1 thường cho phép **tái sử dụng một kết nối TCP** để trao đổi nhiều cặp request–response, thay vì mở socket mới sau mỗi request. Tuy nhiên, không kết nối nào được duy trì vô hạn. Client có thể muốn kết thúc sau một request; server có thể chủ động ngừng cấp request mới lên kết nối cũ; reverse proxy hoặc load balancer cũng có thời hạn kết nối riêng. Trường HTTP `Connection: close` là một tín hiệu HTTP/1.1 quan trọng để diễn đạt ý định **không tiếp tục tái sử dụng kết nối hiện tại**.

Để hiểu đúng trường này, phải tách **kết thúc một HTTP response**, **đóng kết nối TCP/TLS** và **kết thúc phiên người dùng**. Chúng không phải cùng một sự kiện. Server có thể trả `200 OK` hoàn chỉnh rồi đóng TCP một cách bình thường. Ngược lại, một kết nối bị reset giữa body có thể làm client nhận dữ liệu không đầy đủ dù trước đó đã thấy status `200`.

Bài học trong chương **Kết nối và phiên bản** đặt `Connection: close` vào toàn bộ hành trình HTTP request–response: URL, method, header, body, status code, proxy/gateway, cache, redirect, content negotiation, transport error và phiên bản giao thức. Sau bài này, bạn sẽ biết **khi nào connection được đóng đúng quy tắc**, khi nào đóng là dấu hiệu lỗi, và vì sao không nên tự động retry một `POST` chỉ vì socket bị ngắt.

## 1. Ba sự kiện cần phân biệt

| Sự kiện | Xảy ra ở tầng nào? | Ý nghĩa | Ví dụ |
| --- | --- | --- | --- |
| **HTTP response hoàn chỉnh** | Ngữ nghĩa và framing HTTP | Client đã nhận đủ status, headers và body (nếu có), theo quy tắc của response | `200 OK` + 11 byte JSON tương ứng |
| **Connection không còn tái sử dụng** | HTTP connection management | Các phía không gửi thêm HTTP request mới trên connection này | Response có `Connection: close` |
| **Transport thực sự đóng** | TCP, TLS, hệ điều hành/mạng | Socket/luồng byte chấm dứt hoặc bị reset | TCP FIN, TCP RST, TLS `close_notify` trong điều kiện tương ứng |

Đây có thể là **ba mốc thời gian khác nhau**. Ví dụ, server có thể biết rằng sau response hiện tại sẽ không nhận request tiếp, gửi header `Connection: close`, truyền đủ body, rồi tiến hành đóng TCP. Client có thể đã hoàn tất request ở mức HTTP trước khi nhận thông báo đóng transport.

Không được nhầm với **user session**: cookie, server-side session hoặc bearer token có thể tiếp tục có hiệu lực qua một TCP connection khác. `Connection: close` **không phải lệnh đăng xuất**.

```mermaid
sequenceDiagram
    autonumber
    participant C as HTTP/1.1 Client
    participant S as HTTP/1.1 Server

    Note over C,S: TCP/TLS connection đã mở
    C->>S: GET /v1/products/42
    S-->>C: HTTP/1.1 200 OK + Content-Length + Connection: close
    S-->>C: Body hoàn chỉnh
    Note over C,S: Response được xử lý đủ
    Note over S,C: Kết thúc connection theo cơ chế transport
    Note over C: Request sau cần connection khác
```

Sơ đồ chỉ mô tả **trình tự logic**, không phải packet capture thể hiện chính xác thứ tự mọi byte và TCP segment.

## 2. Mặc định của HTTP/1.1 là persistent connection

Trong HTTP/1.0 truyền thống, sau khi gửi response, server thường đóng kết nối. Một số triển khai HTTP/1.0 có mở rộng keep-alive, nhưng **persistent-by-default** là điểm cốt lõi của HTTP/1.1.

Một HTTP/1.1 request có thể rất đơn giản:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Server có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11

{"ok":true}
```

Với body ASCII `{"ok":true}` dài **11 byte**, client đọc đủ response mà không cần đợi TCP đóng. Nếu cả hai phía vẫn cho phép, client có thể tiếp tục gửi `GET /v1/products/43` **trên cùng connection**.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Origin server

    Note over C,S: Một connection HTTP/1.1
    C->>S: GET /v1/products/42
    S-->>C: 200 OK + body hoàn chỉnh
    Note over C,S: Không có chỉ thị đóng; connection còn sống
    C->>S: GET /v1/products/43
    S-->>C: 200 OK + body hoàn chỉnh
    Note over C,S: Có thể tiếp tục hoặc đóng sau
```

**Điểm quan trọng:** trong HTTP/1.1, không cần gửi `Connection: keep-alive` trong mọi request. Sự vắng mặt của field này **không có nghĩa** connection bị đóng sau response.

Tuy nhiên, “persistent mặc định” **không phải cam kết tồn tại mãi**. Server có thể đóng khi idle timeout, đạt giới hạn số request, cần bảo trì, shutdown hoặc khi thông điệp/protocol không thể tiếp tục an toàn.

## 3. Connection: close thực sự nói điều gì?

`Connection` là **HTTP header field có hiệu lực theo từng chặng kết nối (hop-by-hop)**. Token `close` thông báo ý định kết thúc kết nối sau khi trao đổi hiện tại được hoàn thành theo các quy tắc áp dụng.

### 3.1. Khi client gửi Connection: close

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json
Connection: close

```

Client tuyên bố **không muốn tiếp tục duy trì connection này sau response tương ứng**. Sau khi gửi request có `Connection: close`, client **không được gửi thêm request mới trên connection đó** và phải đóng connection sau khi đọc final response tương ứng.

Server có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11
Connection: close

{"ok":true}
```

Client nhận đủ JSON, xử lý status `200` bình thường rồi đóng hoặc nhận sự kiện đóng connection. Kết quả nghiệp vụ **vẫn thành công** dù transport chấm dứt ngay sau đó.

### 3.2. Khi server gửi Connection: close

Server có thể tự chọn kết thúc kết nối, dù request không đòi đóng:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11
Connection: close

{"ok":true}
```

`Connection: close` trong **response** là tín hiệu cho client rằng **không được gửi request tiếp theo trên kết nối này**. Server phải thực hiện quy tắc kết thúc connection sau final response tương ứng, thay vì âm thầm giữ nó để phục vụ thêm HTTP requests.

Đóng sau một response thành công có thể là hành vi **hoàn toàn bình thường** vì cấu hình hoặc điều kiện vận hành.

### 3.3. Hai phía có nhất thiết cùng gửi header close?

Không bắt buộc mọi lượt đóng kết nối đều có cả request và response chứa `Connection: close`. Header có thể do một bên dùng để báo ý định; một bên cũng có thể đóng idle connection khi không có HTTP response nào đang được gửi, và lỗi mạng có thể ngắt transport trước khi có cơ hội báo header.

**Không lấy “không thấy Connection: close” làm bằng chứng chắc chắn rằng connection còn dùng được**. Client phải xử lý sự kiện kết nối đóng, EOF/reset, hết hạn và trạng thái pool.

### 3.4. Close không thay đổi status, method hay body

Hai message sau đều hợp lệ về ý nghĩa HTTP, dù vòng đời connection khác:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Content-Length: 0
Connection: close

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11
Connection: close

{"ok":true}
```

`404` vẫn nói tài nguyên không được tìm thấy trong ngữ cảnh response; `200` vẫn nói request thành công. `Connection: close` **không** biến `200` thành lỗi, cũng không buộc một endpoint `GET` phải trả body rỗng.

## 4. Vòng đời một kết nối HTTP/1.1 từ mở đến đóng

Kết nối điển hình có các trạng thái:

```mermaid
stateDiagram-v2
    [*] --> ChuaMo
    ChuaMo --> DangHoatDong: TCP/TLS thành công
    DangHoatDong --> TraoDoi: Gửi HTTP request
    TraoDoi --> ChoTaiSuDung: Nhận response đủ và còn được reuse
    ChoTaiSuDung --> TraoDoi: Gửi HTTP request tiếp
    TraoDoi --> SapDong: Client/server chọn close
    TraoDoi --> LoiTransport: Reset, lỗi framing hoặc mất kết nối
    ChoTaiSuDung --> SapDong: Idle timeout, drain, shutdown
    SapDong --> DaDong: Hoàn tất response và đóng transport
    LoiTransport --> DaDong: Hủy hoặc đóng connection lỗi
    DaDong --> [*]
```

Một số điểm cần lưu ý:

1. **Mở kết nối:** client thiết lập TCP, rồi TLS nếu chặng là HTTPS. DNS có thể đã được tra trước đó hoặc dùng kết quả có sẵn.
2. **Gửi request:** URL/method/headers/body có ý nghĩa riêng cho request hiện tại.
3. **Đọc response:** HTTP client phải đọc đủ response theo framing chứ không đơn thuần “đợi socket đóng”.
4. **Chọn tái sử dụng:** chỉ khi connection còn hợp lệ và không bị đánh dấu close, client mới đưa nó về pool hoặc gửi request tiếp.
5. **Đóng có chủ đích:** gửi/nhận `Connection: close` khi thích hợp, hoàn thành thông điệp hiện tại và chấm dứt connection ở tầng transport.
6. **Đóng do sự cố:** socket có thể bị reset hoặc timeout khi request/body chưa hoàn chỉnh; đây là vấn đề khác với đóng có chủ đích sau response.

### 4.1. Mốc “response hoàn chỉnh” rất quan trọng

Một HTTP/1.1 connection là **dòng byte liên tục**. Nếu client đọc thiếu body response 1 rồi gửi request 2 mà parser không xác định đúng ranh giới, các byte có thể bị hiểu sai và gây desynchronization. Thư viện HTTP chuẩn sẽ quản lý framing và reuse.

Vì thế, khi giải thích close, luôn hỏi: **client đã nhận hết final response chưa, hay kết nối bị đóng giữa thông điệp?** Hai tình huống này quyết định request hoàn tất hay thất bại.

## 5. Framing: biết response kết thúc trước khi TCP đóng

Không phải cứ thấy connection đóng là ta mới biết response HTTP kết thúc. HTTP/1.1 hỗ trợ nhiều cách xác định ranh giới body.

### 5.1. Content-Length: đủ byte rồi kết thúc message

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11
Connection: close

{"ok":true}
```

Ở đây:

- Response có **11 byte body ASCII**.
- Sau khi đọc đúng 11 byte, client biết **HTTP response đã hoàn chỉnh**.
- `Connection: close` cho biết **không được reuse connection**.
- Server đóng transport sau final response; sự kiện đóng là bước **sau** việc truyền thông điệp đầy đủ trong kịch bản bình thường.

Đừng tính `Content-Length` theo số ký tự Unicode của Java `String` nếu body dùng UTF-8 tiếng Việt. Giá trị phải phù hợp **độ dài byte thực tế** theo framing.

### 5.2. Transfer-Encoding: chunked: có dấu kết thúc body riêng

Khi server streaming nội dung mà chưa biết tổng byte count, HTTP/1.1 có thể dùng **chunked transfer coding**:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked
Connection: close

5
Hello
6
 World
0

```

Đây là cách hiển thị **dễ đọc**; trên wire, các dòng và delimiter dùng CRLF, với trailer section nếu có. Chunk `5` là `Hello`, chunk `6` là ` World` và chunk `0` báo kết thúc các chunk; sau phần trailer/kết thúc message hợp lệ, client có thể coi response hoàn chỉnh.

**Không cần chờ TCP EOF để kết thúc body chunked.** `Connection: close` chỉ nói về việc kết nối sẽ không phục vụ thêm request. `Transfer-Encoding: chunked` không phải `Content-Encoding: gzip`/`br`; một bên là framing HTTP/1.1, bên kia là mã hóa representation.

### 5.3. Khi không có body

Các response có quy tắc không truyền message body, chẳng hạn:

- Response cho request **`HEAD`**.
- Các response **`1xx`**.
- **`204 No Content`**.
- **`304 Not Modified`**.

Một response `HEAD` có thể có `Content-Length` mô tả độ dài representation của `GET` tương ứng, nhưng **không có body HEAD cần phải đợi**. Nếu server gửi `Connection: close` cùng `HEAD`, client hoàn tất response ở phần header rồi đóng/nhận đóng theo quy tắc.

Khi `CONNECT` trả phản hồi `2xx` trong tình huống tạo tunnel, hoặc `101 Switching Protocols` chuyển giao thức thành công, những byte tiếp theo theo cơ chế tunnel/giao thức đã chuyển đổi, **không thể phân tích như chuỗi HTTP/1.1 response thông thường**.

### 5.4. Close-delimited body: đóng TCP chính là ranh giới

Ở một số response HTTP/1.x có thể hợp lệ nhưng **không cung cấp độ dài/framing tường minh**, phía nhận có thể phải đọc body **đến khi connection đóng**:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Connection: close

Hello from server
```

Trong ví dụ, server có thể phát body rồi đóng connection để đánh dấu kết thúc. Đây là trường hợp **close-delimited response**. Vì ranh giới body gắn liền với đóng transport, connection ấy **không thể tái sử dụng**.

Hạn chế quan trọng: việc thấy TCP đóng không luôn phân biệt được **đóng bình thường sau đủ body** với **đóng sớm khiến body thiếu dữ liệu** khi không có độ dài/validator ở tầng ứng dụng. Bởi vậy, với response có thể xác định length/chunked framing, nên để HTTP stack phát thông điệp rõ ràng.

### 5.5. Sai Content-Length hoặc chunked là lỗi framing, không phải keep-alive “lỗi”

Nếu server khai báo `Content-Length: 100` nhưng chỉ gửi 40 byte rồi reset, client **không có một response body hoàn chỉnh** dù có thể đã đọc status `200`. Nếu server khai báo `Content-Length: 10` nhưng cố gửi 30 byte trước khi reuse connection, parser có nguy cơ diễn giải phần dư theo cách không mong muốn.

Một intermediary diễn giải `Content-Length` và `Transfer-Encoding` không nhất quán với origin có thể gây **request smuggling/desynchronization**. Không tùy tiện thêm cả hai header để “tăng tương thích”; HTTP parser/proxy phải tuân thủ quy tắc framing, reject hoặc xử lý đúng các trường hợp bất hợp lệ.

## 6. HTTP close, TCP FIN, TCP RST và TLS close_notify

`Connection: close` là **tín hiệu ở tầng HTTP/1.1**. TCP và TLS có **cơ chế kết thúc riêng**, không phải cùng một header.

### 6.1. TCP FIN: đóng theo hướng truyền

Ở TCP, **FIN** báo một bên **không gửi thêm dữ liệu theo hướng đó**. TCP hỗ trợ *half-close*: một phía có thể ngừng gửi nhưng về mặt transport vẫn nhận dữ liệu ở chiều ngược lại trong một số tình huống. Đóng hai chiều thường liên quan FIN/ACK theo trạng thái TCP tương ứng.

```mermaid
sequenceDiagram
    participant C as TCP client
    participant S as TCP server
    Note over C,S: Response HTTP đã được gửi đầy đủ
    S-->>C: TCP FIN (ngừng gửi theo chiều server)
    C-->>S: TCP ACK
    Note over C,S: Các bước FIN/ACK phía còn lại theo trạng thái socket
    C->>S: TCP FIN (khi phía client đóng chiều gửi)
    S-->>C: TCP ACK
```

Sơ đồ chỉ là **một trình tự minh họa**, không mô tả mọi biến thể TCP state machine. FIN có thể xuất hiện trong các thời điểm/chiều khác nhau và được xử lý độc lập với việc đã nhận HTTP header nào.

**Đọc được FIN sau một response `Content-Length` đầy đủ và `Connection: close`** thường phù hợp với đóng bình thường. Ngược lại, FIN giữa response đang thiếu byte có thể khiến response không hoàn chỉnh.

### 6.2. TCP RST: hủy/reset kết nối

**RST (reset)** biểu thị connection bị hủy/không thể tiếp tục như dòng TCP bình thường theo hoàn cảnh. Nó có thể xuất hiện khi ứng dụng đóng socket theo cách abortive, peer không còn state, middlebox can thiệp hoặc lỗi khác.

Nếu client gặp `connection reset by peer`, phải xem thời điểm:

- Reset **trước khi gửi request**: có thể là stale pooled socket/idle close race.
- Reset **trong khi gửi body request**: chưa chắc server đã nhận đầy đủ request.
- Reset **sau khi gửi request nhưng trước response**: không biết chắc origin có xử lý và commit nghiệp vụ chưa.
- Reset **giữa response body**: client có thể đã nhận status/header nhưng body thiếu.

Không tự chuyển mọi RST thành HTTP `500`. Nếu không có HTTP response, client chỉ có **transport error/exception**, không có status code HTTP để đọc.

### 6.3. TLS close_notify

Khi chặng dùng HTTPS, TLS còn có thông báo kết thúc bảo mật như **`close_notify`** trong quy trình đóng sạch phù hợp. Nó khác `Connection: close`: một cái là alert/cơ chế TLS, một cái là **HTTP header field**.

Sự hiện diện hoặc vắng mặt của `close_notify` cần được diễn giải theo phiên bản TLS, stack và cách ứng dụng đọc response. Đừng suy rằng `Connection: close` tự động tạo đúng chuỗi packet TLS/TCP giống hệt trên mọi sản phẩm.

### 6.4. Các lớp không thay thế nhau

| Dấu hiệu | Tầng | Nó nói điều gì? |
| --- | --- | --- |
| `Connection: close` | HTTP/1.1 | Không tiếp tục sử dụng connection cho các HTTP requests tiếp theo |
| `Content-Length: 11` | HTTP message framing | Biết body response này dài 11 byte |
| Chunk cuối `0` | HTTP/1.1 transfer coding | Kết thúc chunked message body (sau trailer/kết thúc hợp lệ) |
| TCP FIN | Transport/TCP | Phía gửi ngừng truyền dữ liệu theo chiều đó |
| TCP RST | Transport/TCP | Connection bị reset/abort |
| TLS `close_notify` | Bảo mật/TLS | Kết thúc giao tiếp TLS theo cơ chế của TLS |
| Logout, token/session revoked | Ứng dụng | Kết thúc/thu hồi phiên người dùng, **không đồng nghĩa đóng TCP** |

## 7. Phía nào được chủ động đóng? Client và server

### 7.1. Client yêu cầu đóng sau request

Khi client gửi `Connection: close` trong request, nó thông báo **không gửi thêm request mới trên connection**. Server xử lý request và trả final response theo khả năng. Sau response, connection kết thúc; client có thể mở connection khác để thực hiện request sau.

Ví dụ, client dùng `curl` và muốn đo thời gian mở kết nối mới cho từng lượt. Việc chủ động tắt reuse bằng `Connection: close` **có thể làm tăng chi phí TCP/TLS**, nhưng hữu ích khi thực hành hoặc giải quyết một tình huống tương thích.

### 7.2. Server chủ động “retire” connection

Server có thể chọn ngừng tái sử dụng sau khi trả response vì:

- Đạt **số lượng request tối đa trên connection**.
- Chuẩn bị **shutdown/redeploy/drain**.
- Áp chính sách bảo mật, giảm tài nguyên hoặc giới hạn lifetime.
- Thấy một điều kiện làm việc reuse không còn phù hợp.
- Chọn đóng theo chính sách chung, dù xử lý request thành công.

Server có thể gửi `Connection: close` cùng final response để báo trước; với kết nối **đang idle** không có response mới để gắn header, server cũng có thể đóng trực tiếp theo idle timeout.

### 7.3. Một kết nối bị đóng không nhất thiết làm request thất bại

Ví dụ:

```mermaid
sequenceDiagram
    participant C as Browser
    participant O as Origin

    C->>O: GET /v1/products/42
    O-->>C: 200 OK, Content-Length: 11, Connection: close
    O-->>C: {"ok":true}
    Note over C: Đã có response hoàn chỉnh
    Note over C,O: TCP/TLS đóng theo quy tắc
    Note over C: GET tiếp theo có thể mở connection mới
```

Ở góc nhìn ứng dụng, request đã hoàn tất thành công. Nếu log chỉ ghi “closed connection” không kèm giai đoạn, dễ tưởng nhầm là sự cố.

## 8. Connection: close là hop-by-hop, không truyền nguyên qua proxy

Một URL public có thể được phục vụ qua nhiều chặng:

```mermaid
flowchart LR
    C["Client"] -->|"HTTP/1.1 connection A"| E["CDN / Reverse proxy"]
    E -->|"HTTP/1.1 connection B"| G["API gateway"]
    G -->|"HTTP/1.1 connection C"| O["Origin"]
```

**A, B và C là ba kết nối riêng**, có pool, lifetime, timeout và tín hiệu đóng riêng. Vì vậy `Connection: close` của client ở **chặng A** **không tự động buộc** gateway và origin đóng **B/C**.

### 8.1. Ví dụ client đóng, origin vẫn giữ upstream connection

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Reverse proxy
    participant O as Origin

    Note over C,P: Downstream connection A
    Note over P,O: Upstream connection B
    C->>P: GET /v1/products/42 + Connection: close
    P->>O: GET /v1/products/42 (theo cấu hình proxy)
    O-->>P: 200 OK + body
    P-->>C: 200 OK + body + Connection: close
    Note over C,P: Connection A kết thúc
    Note over P,O: B có thể tiếp tục ở upstream pool
```

Proxy phải xử lý **connection-specific fields** theo quy tắc của chặng hiện tại, không đơn giản forward `Connection: close` từ client tới origin. Nó có thể thêm/remove `Connection` cho từng kết nối phù hợp.

### 8.2. Trường được liệt kê trong Connection

Ngoài token `close`, `Connection` có thể liệt kê tên các header field chỉ có hiệu lực cho kết nối hiện tại. Một intermediary HTTP/1.1 phải xử lý các field được liệt kê theo quy tắc hop-by-hop và tránh chuyển sang chặng sau như end-to-end metadata.

Ví dụ minh họa một header hop-specific:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Connection: X-Hop-Debug, close
X-Hop-Debug: trace-for-this-hop

```

Ở đây `X-Hop-Debug` là tên giả dùng minh họa cơ chế, **không phải một header chuẩn** cần gửi trong production. Proxy hiểu HTTP/1.1 không được mặc nhiên giữ metadata hop-by-hop này cho origin như một header end-to-end.

### 8.3. Origin không nên suy đoán connection của client từ IP peer

Origin nhìn thấy IP của proxy/gateway như peer trực tiếp; pool upstream có thể chuyển các request của nhiều người dùng trên cùng connection. Danh tính user phải được xác minh **ở từng request** qua cookie/token/identity context tin cậy, không suy từ connection được reuse hay việc nó bị đóng.

## 9. Idle timeout, max requests và TCP keepalive khác nhau

Một server có thể đóng kết nối sau một thời gian **không có request mới** mà không phát `Connection: close` trước đó.

| Khái niệm | Áp dụng lúc nào? | Hậu quả |
| --- | --- | --- |
| **HTTP keep-alive idle timeout** | Khi connection rảnh giữa các message | Server/client/proxy có thể đóng connection |
| **Maximum requests per connection** | Khi đạt ngưỡng theo policy | Ngừng cho request mới trên connection; có thể đóng sau response |
| **Maximum connection lifetime** | Theo tuổi kết nối | Rotate/retire connection kể cả còn khỏe |
| **Request deadline** | Khi xử lý một request | Request có thể timeout, response lỗi hoặc hủy |
| **Read timeout** | Khi chờ tiến triển đọc dữ liệu | Có thể gây lỗi I/O/đóng, tùy stack |
| **TCP keepalive probes** | Tính năng tầng TCP/OS để kiểm tra kết nối lâu | Không giống HTTP/1.1 persistence |
| **TLS session resumption** | Khi thiết lập lại kết nối TLS | Có thể giảm chi phí handshake; không giữ nguyên TCP socket |

**Đừng nhầm `Keep-Alive: timeout=...` với HTTP status hoặc deadline xử lý nghiệp vụ**. Field `Keep-Alive` và các tham số có tính tương thích/khả năng hỗ trợ theo sản phẩm; chúng không bảo đảm server giữ connection đúng thời lượng được gợi ý.

### 9.1. Mất kết nối trong khoảng idle

Sơ đồ:

```mermaid
sequenceDiagram
    participant C as HTTP client pool
    participant S as HTTP server

    C->>S: GET /a
    S-->>C: 200 OK + body hoàn chỉnh
    Note over C,S: Connection được giữ idle
    S-->>C: TCP FIN do idle timeout
    Note over C: Có thể chưa cập nhật pool kịp
    C->>S: Thử GET /b bằng connection cũ
    Note over C,S: Có thể nhận EOF / reset, phải xử lý lại
```

Đây là **idle close race**: client tin socket còn reuse được gần thời điểm server đóng. Việc gặp EOF/reset trong tình huống này **không tự động chứng minh server ứng dụng bị crash**.

Tuy nhiên, nếu request `/b` đã bắt đầu được gửi, client cần đánh giá **server đã nhận nó chưa** trước khi retry. HTTP library có thể tự xử lý một số lỗi an toàn theo policy, nhưng không được mặc định mọi retry đều hợp lệ.

### 9.2. Mismatch timeout giữa các chặng

Ví dụ giả định:

- Client connection pool giữ socket idle tối đa 60 giây.
- Reverse proxy đóng downstream idle connection sau 20 giây.
- Origin giữ upstream idle connection sau 30 giây.

Nếu client chọn connection ở giây thứ 25 và chưa biết proxy đã đóng, nó có thể gặp EOF/reset. Cách sửa phụ thuộc client/OS/proxy: quản lý idle eviction, lắng nghe sự kiện đóng, giới hạn lifetime, retry an toàn và đo log; **không có một con số timeout chung** phù hợp mọi kiến trúc.

**Quan trọng:** đổi timeout keep-alive **không sửa** một nghiệp vụ cần 30 giây xử lý nhưng gateway có upstream response timeout 5 giây. Đây là hai loại giới hạn ở hai giai đoạn khác nhau.

## 10. Connection pooling và tái sử dụng có điều kiện

HTTP client library hoặc gateway thường quản lý **connection pool**.

```mermaid
flowchart TD
    R["Ứng dụng muốn gửi HTTP request"] --> P{"Pool có connection phù hợp?"}
    P -->|"Không"| N["Mở TCP/TLS connection mới"]
    P -->|"Có"| V{"Connection còn hợp lệ và reusable?"}
    V -->|"Có"| SEND["Gửi request HTTP/1.1"]
    V -->|"Không"| N
    N --> SEND
    SEND --> B{"Đã nhận response hoàn chỉnh?"}
    B -->|"Có, không close"| I["Trả connection về pool"]
    B -->|"Có, close"| C["Đóng/loại connection"]
    B -->|"Không / lỗi I/O"| C
```

Một request có `Connection: close` hoặc response có token close cần khiến connection **không được trả về pool như socket reusable**.

Những yếu tố khác khiến pool không reuse connection:

- Host/scheme/port, route proxy hoặc cấu hình TLS không phù hợp để dùng connection cũ.
- Peer đã đóng TCP/TLS hoặc client phát hiện socket không còn hợp lệ.
- Framing response chưa đọc đủ; body streaming chưa được tiêu thụ/đóng theo API thư viện.
- Connection đã được chuyển sang tunnel/upgrade protocol.
- Hết idle timeout, connection lifetime hoặc ngưỡng request.
- Client muốn concurrency nhiều request trong HTTP/1.1 và dùng thêm connections.

**Tái sử dụng connection không có nghĩa response được cache**. Với hai `GET` khác nhau trên cùng socket, server vẫn nhận và xử lý hai HTTP request độc lập.

### 10.1. Một HTTP/1.1 connection có xử lý hai response đồng thời không?

HTTP/1.1 thường được client sử dụng theo kiểu **sequential reuse**: request thứ hai gửi sau khi response thứ nhất hoàn chỉnh. Giao thức còn có **pipelining** (gửi request tiếp khi response trước chưa nhận xong), nhưng các response **phải được gửi theo đúng thứ tự request** trên cùng kết nối. Đây không phải multiplexing.

```mermaid
sequenceDiagram
    participant C as HTTP/1.1 client
    participant S as Server

    C->>S: GET /slow
    C->>S: GET /fast (pipelining)
    Note over S: Server phải trả response theo thứ tự
    S-->>C: Response của /slow
    S-->>C: Response của /fast
```

Nếu server định **đóng connection** trong một luồng có request pipelined đang chờ, cả hai phía phải tôn trọng quy tắc về thứ tự, final response và không xử lý/gửi thêm request sau điểm đóng; client có thể cần xác định request nào chưa được đáp ứng trước khi cân nhắc retry theo method. Pipelining ít được dùng trong trình duyệt hiện đại vì các hạn chế như head-of-line blocking và khó xử lý lỗi/retry.

**HTTP/2 và HTTP/3** mới có multiplexed streams thực sự, chứ không phải `Connection: keep-alive` khiến HTTP/1.1 tự tạo các stream.

## 11. Vòng đời đóng kết nối khi load balancer và server deploy

Trong kiến trúc nhiều replica, **graceful shutdown** và **connection draining** thường quan trọng hơn việc đóng TCP ngay.

### 11.1. Kịch bản rolling deployment

Giả sử `order-1` chuẩn bị được thay bằng instance mới:

1. Hệ thống đánh dấu `order-1` không còn nhận **request mới** theo cơ chế readiness/drain.
2. Các request đang chạy được cho thời gian hoàn thành trong giới hạn chính sách.
3. HTTP server/proxy có thể trả `Connection: close` ở final responses thích hợp để client không gửi request tiếp trên connection cũ.
4. Các idle connections có thể được đóng; những connection còn bận được xử lý theo grace period.
5. Sau khi kết thúc hoặc hết hạn grace period, process mới dừng hoàn toàn.

```mermaid
sequenceDiagram
    participant C as Client / Proxy
    participant L as Load balancer
    participant O as Old origin
    participant N as New origin

    C->>L: GET /v1/orders/123
    L->>O: Forward request (trước drain)
    Note over O: Bắt đầu draining; không nhận request mới
    O-->>L: 200 OK + body + Connection: close
    L-->>C: 200 OK + body (theo chặng client)
    Note over L,O: Upstream connection tới old origin được đóng
    C->>L: GET /v1/orders/124 (request mới)
    L->>N: Chọn origin mới khỏe mạnh
    N-->>L: 200 OK + body
    L-->>C: 200 OK + body
```

Sơ đồ minh họa, không phải khẳng định mọi load balancer tự phát hiện `Connection: close` rồi ngay lập tức thay instance. **Health check, readiness, routing và drain policy** phải được cấu hình nhất quán.

### 11.2. L4 vs L7 load balancer

- **L4 LB** thường phân phối connection/flow theo thông tin network/transport. Nó có thể không đọc HTTP `Connection: close`, nhất là khi TLS được passthrough.
- **L7 LB/reverse proxy** hiểu HTTP và có thể chủ động gửi header close trên một chặng, giữ upstream pool khác hoặc chuyển request sau sang replica mới.

Nếu client giữ connection lâu, nhiều request có thể tiếp tục tới một backend được L4 chọn cho flow ban đầu; thêm backend mới **không tự chuyển** các connection hiện có. Do đó connection draining và thời hạn tối đa giúp rollout đạt trạng thái ổn định hơn.

### 11.3. Đừng dùng close làm cơ chế phân quyền

Đóng TCP connection không thu hồi bearer token, session cookie hoặc quyền người dùng. Nếu cần logout/revocation, phải xử lý **ở tầng xác thực/ứng dụng** và kiểm tra credential trên các request phù hợp. Một client có thể mở TCP/TLS mới và gửi lại token còn hợp lệ.

## 12. HTTP/2 và HTTP/3 không dùng Connection: close theo cách HTTP/1.1

Đây là một khác biệt lớn giữa **ngữ nghĩa method/status chung** và **quản lý kết nối theo phiên bản**.

| Tiêu chí | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Kết nối | TCP, HTTPS thêm TLS | TCP, thường TLS trên web | QUIC qua UDP, TLS 1.3 tích hợp |
| Nhiều request/connection | Sequential reuse; pipelining theo thứ tự nếu dùng | Multiplexing HTTP streams | Multiplexing QUIC request streams |
| `Connection: close` | **Có ý nghĩa** và là hop-by-hop field | **Không hợp lệ** trong thông điệp HTTP/2 | **Không hợp lệ** trong thông điệp HTTP/3 |
| Tín hiệu không nhận thêm stream/request | Header close/đóng connection theo HTTP/1.1 | Có cơ chế `GOAWAY` và quản lý stream/connection riêng | Có cơ chế `GOAWAY` và cơ chế đóng của HTTP/3/QUIC |
| Framing response | `Content-Length`, chunked hoặc quy tắc theo response | Frames/streams; không dùng HTTP/1.1 chunked | HTTP/3 frames trên QUIC; không dùng HTTP/1.1 chunked |

**Không tự thêm `Connection: close` vào HTTP/2/3 request**. HTTP/2 và HTTP/3 cấm các connection-specific header fields kiểu HTTP/1.x trong những thông điệp thông thường (có ngoại lệ rất hẹp cho `TE: trailers` theo quy tắc tương ứng). HTTP/2/3 có cơ chế riêng để kết thúc stream, từ chối stream mới và đóng kết nối.

### 12.1. Proxy chuyển version phải dịch metadata đúng

Một kiến trúc có thể là:

```mermaid
sequenceDiagram
    participant C as Browser
    participant E as CDN edge
    participant O as Origin

    Note over C,E: HTTP/2 hoặc HTTP/3
    C->>E: GET /v1/products/42
    Note over E,O: HTTP/1.1
    E->>O: GET /v1/products/42
    O-->>E: 200 OK + Connection: close (chỉ chặng HTTP/1.1)
    Note over E,O: Upstream connection đóng
    E-->>C: 200 OK + body, không forward Connection: close
    Note over C,E: Downstream H2/H3 connection có thể còn hoạt động
```

Trong ví dụ, origin đóng upstream connection HTTP/1.1, nhưng browser vẫn có thể giữ HTTP/2/3 connection tới CDN. CDN **không được gửi nguyên `Connection: close`** sang HTTP/2/3 như header thông thường.

Đây là lý do phải xác định **HTTP version của từng chặng** khi debug; DevTools hiển thị `h3` ở browser không chứng minh origin đang dùng HTTP/3.

### 12.2. GOAWAY không phải status code

`GOAWAY` là tín hiệu ở tầng giao thức HTTP/2/HTTP/3 giúp báo giới hạn hoặc hướng ngừng cấp request/stream mới theo quy tắc từng phiên bản. Nó **không tương đương một response `503`** và không làm thay đổi status đã hoàn tất của một request. Quy tắc xử lý in-flight streams, retry và đóng connection khác giữa các version; không chuyển máy móc thuật toán close của HTTP/1.1 sang HTTP/3.

## 13. Cache, redirect và content negotiation khi connection đóng

Đóng connection **không đổi ngữ nghĩa HTTP** của response. Các cơ chế khác vẫn hoạt động trên từng request.

### 13.1. Cache

Origin có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11
Cache-Control: public, max-age=60
ETag: "product-v7"
Connection: close

{"ok":true}
```

Nếu response đủ điều kiện cache, browser/CDN có thể giữ representation và phục vụ request khác mà không gọi origin. `Connection: close` **không có nghĩa “cấm lưu cache”**; đó là field quản lý connection, không thay thế `Cache-Control`.

Khi cache cần xác thực lại, nó có thể gửi:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "product-v7"

```

Origin có thể trả `304 Not Modified` không body, và cache dùng representation đã lưu. Conditional request có thể đi trên **connection mới** dù bản body cũ còn lưu; không đánh đồng cache freshness với lifetime của TCP.

### 13.2. Redirect

```http
HTTP/1.1 308 Permanent Redirect
Location: /v2/products/42
Content-Length: 0
Connection: close

```

Client nhận response `308` rồi **có thể phát request mới** tới `Location` nếu theo redirect. Vì kết nối cũ không reusable, request tiếp theo cần một connection khác phù hợp. Tuy nhiên, **việc redirect tạo request mới không phải do `Connection: close`**; redirect vẫn có thể xảy ra khi connection được giữ mở.

Với `307`/`308`, client tự theo redirect phải giữ method/body; `303` thường chuyển sang `GET` (trừ `HEAD`). `301`/`302` có hành vi tương thích lịch sử đối với một số request POST, nên không bật redirect tự động mà bỏ qua quy tắc credential và method.

### 13.3. Content negotiation

Request:

```http
GET /v1/reports/7 HTTP/1.1
Host: api.example.test
Accept: application/pdf
Accept-Language: vi
Connection: close

```

Server có thể trả PDF tiếng Việt với `Content-Type: application/pdf`, `Content-Language: vi`, `Vary: Accept, Accept-Language` nếu việc lựa chọn representation phụ thuộc các request fields này, rồi đóng connection sau response. Dữ liệu/định dạng được chọn dựa trên **request và hợp đồng API**, không dựa vào việc socket được reuse hay đóng.

Nếu không hỗ trợ media type mà client chấp nhận, `406 Not Acceptable` có thể phù hợp; với request body có media type không được hỗ trợ, `415 Unsupported Media Type` thường thích hợp. `Connection: close` không thay đổi cách phân biệt hai tình huống.

## 14. Khi request thất bại: close an toàn hay lỗi transport?

Phân tích thực tế cần xem **kết quả HTTP đã được truyền đến đâu**.

| Quan sát ở client | Điều có thể đã xảy ra | Cách hiểu đúng |
| --- | --- | --- |
| Nhận `200` và đủ `Content-Length`, sau đó socket đóng | Server đóng bình thường sau response | **Request thành công**, không reuse |
| Nhận `404` và `Connection: close` | Tài nguyên/route không thấy; server chọn đóng | `404` là status nghiệp vụ/route, close là connection policy |
| Nhận `204` rồi đóng | Response không có body, kết thúc bình thường | Không chờ JSON/body |
| Nhận `304` rồi đóng | Conditional request thành công theo semantics cache | `304` không body; cần bản lưu để tái sử dụng dữ liệu |
| Nhận headers `200`, body thiếu so với length, rồi EOF | Peer đóng quá sớm hoặc framing lỗi | **Response chưa hoàn chỉnh** |
| TCP reset trước khi nhận HTTP headers | Không có response HTTP hoàn chỉnh | Không có status code HTTP để đọc |
| Client-side timeout chờ origin | Client không đợi thêm, server có thể vẫn chạy | **Không biết chắc side effect** |
| `502 Bad Gateway` | Gateway không nhận upstream response hợp lệ | Đây là HTTP response từ gateway/proxy, không phải TCP RST |
| `504 Gateway Timeout` | Gateway hết thời gian chờ upstream | Có status `504`, nguyên nhân gốc cần trace |
| `Connection: close` ở upstream nhưng H2 client vẫn mở | Proxy tách connection theo chặng | Không phải sai protocol |

**Không dùng “status = 0” như một HTTP status code chuẩn** khi không nhận được response; nếu SDK trả 0, đó thường là quy ước riêng để biểu diễn lỗi transport hoặc response không có status.

### 14.1. Lỗi sau khi gửi một phần body

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Origin

    C->>O: GET /download
    O-->>C: HTTP/1.1 200 OK + Content-Length: 1000000
    O-->>C: 400000 byte body
    Note over C,O: Connection reset / không chuyển tiếp được nữa
    Note over C: Đã thấy 200 nhưng body chưa đủ
```

Ở trạng thái này, server không thể đơn giản “đổi” status đã gửi thành `500` như chưa có byte nào lên mạng. Client phải phát hiện transfer không hoàn chỉnh dựa trên framing, lỗi I/O và khi cần thêm checksum/định dạng ở tầng ứng dụng.

### 14.2. Không có Connection: close vẫn có thể bị ngắt

Một peer có thể crash, mạng mất gói, NAT/firewall loại state, TLS handshake/connection fail hoặc server đóng idle connection. Vì vậy `Connection: close` là **tín hiệu chủ động**, không phải cách duy nhất kết thúc connection và cũng không phải cơ chế chống lỗi vận chuyển.

## 15. Retry sau close: ngữ nghĩa method quan trọng hơn socket

Một lỗi nghiêm trọng là tự động retry thao tác tạo đơn chỉ vì connection bị đóng:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order origin
    participant D as Database

    C->>G: POST /v1/orders
    G->>O: Forward POST
    O->>D: COMMIT order #123
    D-->>O: Thành công
    Note over C,G: Response chưa đến client; connection bị mất
    O-->>G: 201 Created + Location
    Note over C: Không biết chắc kết quả, không nên retry bừa
```

**Điều kiện đóng kết nối** không tự trả lời “request đã được origin xử lý chưa”. Khi response bị mất, có thể request:

- **Chưa gửi thành công** đến peer.
- **Đã gửi một phần** và bị từ chối.
- **Đã nhận đủ**, origin đang xử lý.
- **Đã commit**, nhưng response trên đường về bị mất.

### 15.1. Phân biệt retry theo method

| Method | Ngữ nghĩa cơ bản | Lưu ý retry sau lỗi connection |
| --- | --- | --- |
| `GET` | Safe và idempotent | Có thể cân nhắc retry khi lỗi tạm thời, giới hạn số lần và deadline |
| `HEAD` | Safe và idempotent | Tương tự GET trong nhiều tình huống |
| `PUT` | Idempotent theo intended effect | Cần chắc endpoint/side effects được triển khai đúng |
| `DELETE` | Idempotent theo intended effect | Response lần đầu và lần sau có thể khác |
| `POST` | Không idempotent mặc định | Cần idempotency key hoặc cách đối soát riêng |
| `PATCH` | Không idempotent mặc định | Phụ thuộc patch semantics, điều kiện và hợp đồng |

Thư viện HTTP có thể tự retry **một số lỗi kết nối** theo chính sách mặc định/được cấu hình. Ứng dụng vẫn chịu trách nhiệm **an toàn nghiệp vụ**, tổng timeout, backoff/jitter và tránh retry đồng thời ở nhiều tầng.

### 15.2. Idempotency key chỉ có ích nếu server hỗ trợ

Request tạo đơn có thể dùng:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: create-order-req-001

{"productId":42,"quantity":1}
```

Nếu API cam kết cơ chế idempotency, server cần lưu/truy xuất trạng thái của key, đối chiếu tham số, đảm bảo không tạo hai đơn cho cùng thao tác hợp lệ và trả kết quả theo hợp đồng. **Chỉ gửi header `Idempotency-Key` từ client không tự động tạo bảo đảm exactly-once**.

Khi client không nhận `201`, nên dùng key/endpoint tra cứu kết quả theo cơ chế API thay vì kết luận “socket đóng tức là chưa tạo đơn”.

## 16. Java HttpClient: quan sát status/headers, không đoán reuse

Java 17+ có `java.net.http.HttpClient`. Ví dụ sau dùng **một client object tái sử dụng** để thực hiện hai GET HTTP/1.1. Endpoint local chỉ tồn tại nếu bạn tự chạy API thích hợp ở `http://127.0.0.1:8080`.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class Http11CloseDemo {
    private static final HttpClient CLIENT = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_1_1)
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    private static void fetch(String path)
            throws IOException, InterruptedException {

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8080" + path))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        // ofString() nhận trọn body trước khi lệnh send() hoàn tất.
        HttpResponse<String> response =
            CLIENT.send(request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Path: " + path);
        System.out.println("HTTP version: " + response.version());
        System.out.println("Status: " + response.statusCode());
        System.out.println("Connection header: " +
            response.headers().firstValue("Connection").orElse("(none)"));
        System.out.println("Body: " + response.body());
    }

    public static void main(String[] args) throws Exception {
        fetch("/v1/products/42");
        fetch("/v1/products/43");
    }
}
```

Điểm phân tích:

1. **Tái sử dụng `HttpClient`** cho phép thư viện quản lý connection pool thay vì tạo client object mới mỗi lần.
2. `Version.HTTP_1_1` chọn dùng HTTP/1.1 ở chặng Java client tương ứng; nó không cho biết HTTP version của proxy → origin.
3. `BodyHandlers.ofString()` tiêu thụ toàn bộ body trước khi `send()` hoàn tất theo API thông thường, giúp thư viện biết request đã kết thúc để quản lý connection.
4. Nếu server gửi `Connection: close`, HTTP client không nên reuse connection đó cho request sau.
5. Nếu header `Connection` vắng mặt, **không có bảo đảm** connection thực tế sẽ được reuse; peer có thể đóng vì timeout hoặc policy.
6. `response.version()` và `statusCode()` **không phải connection ID**; dùng log của HTTP stack/packet capture đã được phép để kiểm tra socket reuse thật.
7. `HttpClient` của JDK hạn chế việc ứng dụng tự đặt một số hop-by-hop fields như `Connection` bằng request builder. **Không nên cố bật thuộc tính nội bộ để vượt hạn chế chỉ nhằm thử close**; dùng `curl` hoặc server/proxy kiểm soát được trong môi trường test.

Đối với lỗi transport, `send()` có thể ném `IOException` hoặc loại exception cụ thể như timeout; khi đó không nhất thiết có `HttpResponse`. Không thể suy từ exception rằng origin chưa thực hiện request.

## 17. Thực hành curl: buộc đóng và quan sát connection

Các lệnh sau giả sử bạn có endpoint HTTP/1.1 local trên `127.0.0.1:8080`. Nếu endpoint không tồn tại, bạn sẽ nhận lỗi kết nối, **không phải kết quả kiểm tra HTTP keep-alive**.

### 17.1. Quan sát reuse với hai URL trong cùng một tiến trình

```bash
curl --verbose --http1.1 \
  http://127.0.0.1:8080/v1/products/42 \
  http://127.0.0.1:8080/v1/products/43
```

Tùy phiên bản `curl` và cách server trả response, output có thể cho thấy:

- Một connection TCP được tạo.
- Response đầu có framing hoàn chỉnh, không bị yêu cầu close.
- Thông báo dạng **“Re-using existing connection”** hoặc connection ID tương ứng.
- Nếu server chủ động đóng, request thứ hai có thể tạo connection mới.

**Hai lần chạy `curl` riêng trong hai tiến trình** thường không chia sẻ một connection pool; vì vậy để xác minh reuse nên dùng hai URL trong **cùng lệnh**.

### 17.2. Chủ động yêu cầu Connection: close

```bash
curl --verbose --http1.1 \
  --header 'Connection: close' \
  http://127.0.0.1:8080/v1/products/42 \
  http://127.0.0.1:8080/v1/products/43
```

Ở bài thử này, client yêu cầu đóng connection sau response và không nên reuse nó cho request tiếp trên cùng connection. Đọc **verbose connection events** thay vì đoán từ status code; một `200` có thể vẫn kết thúc bằng close bình thường.

### 17.3. Xem riêng status và response header

```bash
# GET: status + response headers + body
curl --include --http1.1 \
  http://127.0.0.1:8080/v1/products/42

# HEAD: chỉ headers, không có response body
curl --head --http1.1 \
  http://127.0.0.1:8080/v1/products/42

# Giới hạn thời gian ở chặng client
curl --verbose --http1.1 \
  --connect-timeout 3 --max-time 5 \
  http://127.0.0.1:8080/v1/products/42
```

`--connect-timeout` và `--max-time` không phải chỉ thị HTTP `Connection: close`. Timeout có thể cắt request/body giữa chừng; nếu đang gọi API ghi dữ liệu, cần kiểm tra side effect trước retry.

### 17.4. TCP keepalive của curl không phải HTTP/1.1 persistence

**`curl --no-keepalive`** điều khiển **TCP keepalive probes** trong ngữ cảnh công cụ, **không phải** cách chuẩn để buộc HTTP/1.1 đóng sau mỗi response. Để kiểm tra HTTP close, dùng `Connection: close` và quan sát socket/reuse.

Dữ liệu từ `--verbose` có thể chứa header Authorization, cookie hoặc secret nếu có. Không chia sẻ output thô chứa credential; hãy che dữ liệu nhạy cảm trước khi đưa log vào ticket.

## 18. Nginx: keep-alive của client và upstream là hai chính sách khác nhau

Một reverse proxy có thể dùng HTTP/1.1 ở hai phía nhưng quản lý connections độc lập. Cấu hình Nginx sau chỉ minh họa, **không phải cấu hình production hoàn chỉnh**:

```nginx
upstream api_backend {
    server 127.0.0.1:8080;
    # Tối đa số idle upstream connections được giữ cho pool theo worker.
    keepalive 16;
}

server {
    listen 8081;
    server_name api.internal.example.test;

    # Chính sách cho connection phía client -> Nginx:
    keepalive_timeout 20s;
    keepalive_requests 1000;

    location /v1/ {
        # Chính sách cho connection Nginx -> origin:
        proxy_pass http://api_backend;
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        proxy_connect_timeout 3s;
        proxy_read_timeout 10s;
    }
}
```

Đọc cấu hình theo **đúng chặng**:

- `keepalive_timeout 20s` trong `server` là chính sách liên quan idle keep-alive ở **client → Nginx**, không phải timeout tổng của business handler.
- `keepalive_requests 1000` giới hạn số request trên một connection phía client theo cấu hình tương ứng, **không cam kết sẽ nhận đủ 1000 request**.
- `keepalive 16` trong `upstream` là số **idle upstream connections** có thể lưu trong pool theo đơn vị xử lý Nginx tương ứng, **không đồng nghĩa giới hạn tối đa active requests toàn hệ thống**.
- `proxy_http_version 1.1` dùng HTTP/1.1 trên chặng Nginx → backend.
- `proxy_set_header Connection "";` tránh chuyển một connection header không phù hợp xuống upstream và tạo điều kiện tái sử dụng theo chính sách.
- `proxy_connect_timeout` khác `proxy_read_timeout`; read timeout không nhất thiết là một deadline tuyệt đối đơn giản cho toàn bộ response.
- Khi upstream trả `Connection: close` hoặc đóng TCP, Nginx xử lý connection upstream ấy theo cơ chế của nó; downstream connection có thể vẫn sống độc lập.

Nếu Nginx đang terminate TLS cho public HTTPS, cần cấu hình chứng chỉ, proxy headers/trust boundary, access logs, buffer/size limits, graceful draining và bảo mật upstream theo kiến trúc. Những việc này không thể suy ra chỉ từ ví dụ.

## 19. Cách điều tra một lỗi “connection closed”

Khi gặp lỗi đóng kết nối, hãy ghi rõ **thời điểm**, **chặng** và **request đã đến đâu**.

### 19.1. Checklist chẩn đoán

1. **URL và endpoint:** client đang nối tới CDN, LB hay origin? Host/port có đúng không?
2. **Có response HTTP chưa?** Đã nhận status, response headers và đủ body theo framing chưa?
3. **Connection close được báo trước không?** Có `Connection: close` ở request/response của chặng đó không?
4. **Transport đóng thế nào?** TCP FIN bình thường, reset, TLS closure hay timeout? Xem log/trace phù hợp.
5. **Response có framing hợp lệ?** `Content-Length` đủ byte, chunked kết thúc đúng, status/method có body hay không?
6. **Connection ở trạng thái nào?** Idle quá lâu, đã đạt max requests, đang drain hay được pool chọn sai thời điểm?
7. **Có proxy ở giữa không?** Đóng ở client ↔ edge có thể độc lập với edge ↔ origin.
8. **Origin đã chạy nghiệp vụ chưa?** Với `POST`/`PUT`/`DELETE`, xác định commit, trace và idempotency.
9. **Có retry ở nhiều tầng không?** Client, proxy và service đều retry có thể tạo nhiều request ngoài dự kiến.
10. **HTTP version của từng chặng?** Không tìm `Connection: close` trong HTTP/2/3; dùng cơ chế đóng phù hợp với version.
11. **Có cache hoặc redirect không?** Có thể request chưa tới origin hoặc client đã phát request mới.
12. **Có dữ liệu nhạy cảm trong logs không?** Dùng request ID/trace đã chuẩn hóa, không đưa token/cookie vào ticket.

### 19.2. Một bảng log giả định

| Thời điểm | Chặng | Sự kiện | Diễn giải |
| --- | --- | --- | --- |
| `t0` | Client → Edge | `GET /v1/products/42` | Request bắt đầu |
| `t1` | Edge → Origin | HTTP/1.1 GET | Origin được gọi |
| `t2` | Origin → Edge | `200`, đủ body, `Connection: close` | Origin báo sẽ đóng upstream connection |
| `t3` | Edge/Origin | TCP FIN, upstream socket đóng | Đóng bình thường sau response |
| `t4` | Edge → Client | `200` và JSON | Client có thể vẫn dùng downstream connection |
| `t5` | Client → Edge | GET khác | Client request mới, không nhất thiết mở TCP mới |

Các mốc là **minh họa**, không phải số đo thật. Nếu chỉ có client log tại `t4` thì chưa đủ biết upstream đã đóng vì header close hay idle timeout; cần log chặng origin/proxy.

### 19.3. Có nên tăng keep-alive timeout để khắc phục?

Chỉ khi bằng chứng chỉ ra **idle connection đang bị đóng sớm quá mức kỳ vọng** và việc kéo dài lifetime thật sự đem lại lợi ích. Tăng timeout vô hạn có thể làm tăng số socket mở, tài nguyên file descriptors, memory và khó drain khi deploy. Trong khi đó, lỗi `504` do database query chậm thường cần xem **upstream request timeout và nghiệp vụ**, không phải tăng idle keep-alive.

Mục tiêu vận hành là **tái sử dụng được khi có lợi, đóng có kiểm soát khi cần, và phục hồi an toàn nếu peer đã đóng**.

## 20. Những nhầm lẫn cần tránh

- **“HTTP/1.1 buộc gửi `Connection: keep-alive` mới được reuse.”** Sai. Persistent connection là mặc định khi đủ điều kiện.
- **“`Connection: close` nghĩa là request thất bại.”** Sai. Server có thể trả `200 OK` đủ body rồi đóng bình thường.
- **“Thấy `200` là chắc response body đã đủ.”** Sai. Có thể body bị cắt sau khi header/status đã được gửi.
- **“Chỉ cần TCP FIN là biết body đã đủ.”** Sai nếu framing yêu cầu số byte/chunk chưa nhận đủ.
- **“`Connection: close` làm client logout.”** Sai. User session và network connection có vòng đời khác nhau.
- **“`Connection: close` cấm HTTP cache lưu dữ liệu.”** Sai. Caching do `Cache-Control` và các quy tắc liên quan quyết định.
- **“Khi không có close header, server không bao giờ đóng connection.”** Sai. Idle timeout, shutdown và lỗi mạng có thể đóng.
- **“Đóng kết nối ở proxy buộc origin đóng kết nối upstream.”** Sai. Mỗi chặng là connection riêng, với chính sách riêng.
- **“`Content-Length` là số ký tự Java.”** Sai. Giá trị liên quan **byte count** theo framing HTTP.
- **“`Transfer-Encoding: chunked` giống gzip.”** Sai. Một cái là framing, cái kia là content coding.
- **“HTTP/1.1 pipelining cho phép response hoàn tất đảo thứ tự.”** Sai. HTTP/1.1 pipeline phải giữ thứ tự response.
- **“HTTP/2 nhận được `Connection: close` là bình thường.”** Sai. Đây là field kiểu HTTP/1.x không hợp lệ trong HTTP/2/3.
- **“`GOAWAY` ở HTTP/2 chính là `503 Service Unavailable`.”** Sai. GOAWAY là tín hiệu giao thức quản lý stream/connection, không phải HTTP response status.
- **“`curl --no-keepalive` tắt HTTP/1.1 keep-alive.”** Sai. Nó liên quan TCP keepalive probes.
- **“Đóng connection sau `POST` chứng minh server chưa ghi dữ liệu.”** Sai. Origin có thể commit rồi response bị mất.
- **“`502`/`504` là TCP close packet.”** Sai. Đây là HTTP status của gateway khi có response tương ứng.
- **“Kéo dài mọi keep-alive timeout sẽ sửa mọi lỗi mạng.”** Sai. Cần xác định connect, idle, read, request deadline và nguyên nhân gốc.
- **“Một connection ID tương ứng một user hoặc một request.”** Sai. Proxy pooling và session độc lập khiến quan hệ phức tạp hơn.

## 21. Tình huống tự kiểm tra

**Tình huống A.** Client gửi `GET /v1/products/42 HTTP/1.1` không có `Connection: keep-alive`, server trả `200` đủ `Content-Length` và không có `Connection: close`. Kết nối *có thể* được tái sử dụng không? Có chắc chắn không?

**Tình huống B.** Server trả `HTTP/1.1 200 OK`, `Content-Length: 11`, `Connection: close` và body `{"ok":true}`. Đến khi nào HTTP response hoàn chỉnh? Đến khi nào không được gửi request tiếp trên socket?

**Tình huống C.** Client gửi `Connection: close` trong request GET. Client có thể gửi một GET thứ hai trên cùng connection trong khi đang đợi final response đầu không?

**Tình huống D.** Server không gửi `Content-Length` hoặc `Transfer-Encoding` cho một response có body được phân định bằng đóng connection. Vì sao khó phân biệt response đầy đủ và response bị cắt giữa chừng?

**Tình huống E.** Một response `HEAD` có `Content-Length: 400` và `Connection: close`. Client có cần đọc thêm 400 byte body trước khi coi response hoàn chỉnh không?

**Tình huống F.** Client đã nhận `200` và 400.000 byte của một body được khai báo `Content-Length: 1.000.000` thì gặp RST. Có thể xem đây là HTTP response hoàn chỉnh không?

**Tình huống G.** Browser gửi `Connection: close` tới reverse proxy, nhưng proxy giữ upstream connection đến origin trong pool. Đây có phải vi phạm không?

**Tình huống H.** Client dùng HTTP/2 tới CDN; CDN dùng HTTP/1.1 tới origin và nhận `Connection: close`. CDN có thể giữ HTTP/2 connection với browser không? Có được forward nguyên header close lên HTTP/2 không?

**Tình huống I.** Server đóng idle connection đúng lúc HTTP client chọn nó từ pool để gửi request mới. Vì sao có thể xuất hiện connection reset? Có được retry mọi `POST` không?

**Tình huống J.** Một thao tác `POST /v1/orders` đã commit nhưng client chưa nhận response do mất connection. Những thông tin nào cần đối chiếu trước khi gửi lại?

**Tình huống K.** API trả `308 Location: /v2/products/42` và `Connection: close`. Có bao nhiêu HTTP requests nếu client theo redirect? Connection có thể được dùng lại không?

**Tình huống L.** Sau khi triển khai phiên bản ứng dụng mới, LB bắt đầu drain instance cũ. Vì sao gửi `Connection: close` trong một số final responses có thể hữu ích, và vì sao nó chưa đủ để drain mọi connection?

**Tình huống M.** Một request GET được browser cache HIT, không gửi network request. Có thể dùng `Connection: close` ở response cũ để chứng minh browser đã mở/đóng connection mới cho request này không?

**Tình huống N.** Trong Nginx, `keepalive_timeout 20s` và `proxy_read_timeout 10s` có phải hai cách diễn đạt cùng một giới hạn không?

**Tình huống O.** Người dùng đăng xuất khỏi ứng dụng trong khi TCP connection còn mở. Request sau gửi cookie đã bị thu hồi cần được xử lý ra sao? Có cần đóng socket để đảm bảo đăng xuất không?

### Gợi ý đáp án

1. **A:** Có thể reuse do HTTP/1.1 persistent mặc định và framing hoàn chỉnh. Không chắc chắn, vì server/client có thể đóng vì timeout, shutdown hoặc policy khác.
2. **B:** Sau đúng 11 byte body response đã hoàn chỉnh. Do `Connection: close`, connection không được dùng cho request kế tiếp; transport được đóng sau thông điệp theo quy tắc tương ứng.
3. **C:** Không. Sau khi gửi `Connection: close` trong request, client không được gửi thêm HTTP request trên connection ấy.
4. **D:** Khi EOF vừa là dấu kết thúc body, thiếu byte do lỗi và body thật sự kết thúc có thể khó phân biệt nếu không có dữ liệu kiểm chứng bổ sung.
5. **E:** Không. Response `HEAD` không mang body; `Content-Length` có thể mô tả representation tương ứng của GET.
6. **F:** Không. Body thiếu so với framing, nên response không hoàn chỉnh dù client đã thấy `200`.
7. **G:** Không nhất thiết. `Connection` là hop-by-hop; downstream và upstream là hai connection khác nhau do proxy quản lý.
8. **H:** Có thể giữ HTTP/2 connection với browser. Không forward `Connection: close` như header bình thường vì không hợp lệ trong HTTP/2.
9. **I:** Đây có thể là cuộc đua client reuse đúng lúc peer đã đóng. Retry phụ thuộc lỗi, việc bytes đã gửi chưa và idempotency; không retry mọi POST vô điều kiện.
10. **J:** Dùng request/trace ID, transaction/order state, idempotency key, log origin/gateway và endpoint đối soát theo hợp đồng API.
11. **K:** Nếu client theo redirect, đó là **hai HTTP requests**. Connection đã có close không reuse được; request mới cần connection phù hợp.
12. **L:** Header báo ngừng reuse sau response, hỗ trợ thay connection cũ. Nhưng LB còn phải ngừng cấp traffic mới, quản lý idle/in-flight requests, timeout và graceful shutdown.
13. **M:** Không. Browser cache có thể đáp ứng hoàn toàn nội bộ, không có network request hoặc connection mới.
14. **N:** Không. Một cái quản lý idle keep-alive phía client, một cái quản lý khoảng chờ đọc upstream theo ngữ nghĩa Nginx.
15. **O:** Server phải từ chối credential/session đã bị thu hồi theo chính sách (thường `401` đối với endpoint cần auth). Đóng TCP không thay thế server-side revocation.

---

**Ghi nhớ:** `Connection: close` là **tín hiệu hop-by-hop của HTTP/1.1** để ngừng tái sử dụng **kết nối hiện tại**, không phải HTTP status lỗi, lệnh cấm cache hay lệnh đăng xuất. Một request có thể trả `200` hoàn chỉnh rồi đóng TCP bình thường; ngược lại một socket bị reset giữa body có thể làm response không hoàn chỉnh. Muốn đọc đúng vòng đời đóng kết nối, hãy xem **framing (Content-Length/chunked/no-body), bên phát close, FIN/RST/TLS, idle timeout, connection pool và từng chặng proxy**. Với lỗi xảy ra sau khi gửi request ghi dữ liệu, **không retry vô điều kiện trước khi xác minh side effect và idempotency**.
