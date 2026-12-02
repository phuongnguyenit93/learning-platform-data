# Nhiều yêu cầu nối tiếp, pipelining và giới hạn trong HTTP/1.1

Một trang web có thể cần tải HTML, CSS, JavaScript, ảnh và gọi nhiều API. Khi browser gửi `GET /v1/products/42` rồi `GET /v1/products/43`, có ít nhất ba câu hỏi khác nhau:

- **Có phải mở kết nối TCP mới cho từng request không?** Không nhất thiết. HTTP/1.1 hỗ trợ **persistent connection**, cho phép tái sử dụng kết nối.
- **Có thể gửi request thứ hai trước khi nhận response thứ nhất không?** Có một cơ chế tên **HTTP/1.1 pipelining**, nhưng nó có giới hạn quan trọng.
- **Có thể nhận response thứ hai hoàn tất trước response thứ nhất trên cùng kết nối HTTP/1.1 không?** **Không** đối với pipelining chuẩn: các response tương ứng phải được gửi **đúng thứ tự request**. Đây là điểm khác biệt với multiplexing của HTTP/2 và HTTP/3.

Bài học này thuộc chương **Kết nối và phiên bản** của module **HTTP request–response fundamentals**. Chúng ta sẽ phân biệt **sequential reuse**, **pipelining**, **nhiều kết nối HTTP/1.1 song song** và **multiplexing**, rồi liên hệ với URL, method, status code, header, body, cache, redirect, timeout, proxy và retry. Trọng tâm không phải “pipelining càng nhiều càng tốt” mà là **hiểu đúng những gì HTTP/1.1 cho phép, những gì một thư viện thực sự làm và các giới hạn về thứ tự phản hồi**.

## 1. Bốn mô hình gửi nhiều request: đừng nhầm tên

| Mô hình | Kết nối | Cách gửi request | Cách nhận response | Điểm cần nhớ |
| --- | --- | --- | --- | --- |
| **Mỗi request một connection** | TCP connection mới cho từng request | Thường tuần tự hoặc nhiều connection đồng thời | Theo từng kết nối | Tốn chi phí thiết lập TCP/TLS nhiều lần |
| **HTTP/1.1 sequential reuse** | Tái sử dụng một connection | Đợi response 1 **hoàn chỉnh**, rồi gửi request 2 | Response 1 rồi response 2 | **Persistent connection** không có nghĩa đồng thời |
| **HTTP/1.1 pipelining** | Một connection | Gửi request 2 khi chưa nhận final response 1 | **Bắt buộc theo thứ tự request** | Có thể giảm lượt chờ gửi request nhưng vẫn có HOL |
| **HTTP/2/3 multiplexing** | Một connection với nhiều streams | Các request trên streams độc lập ở tầng HTTP | Có thể xen kẽ/hoàn tất khác thứ tự | Không phải tính năng của HTTP/1.1 |

Một cách thứ năm thường gặp trong browser là **nhiều HTTP/1.1 connections song song** tới cùng origin/điểm vào. Đó không phải pipelining: mỗi connection có luồng response riêng và các response từ **những kết nối khác nhau** có thể hoàn thành bất kỳ thứ tự nào.

### 1.1. Một request logic khác một socket

Giả sử client gọi ba endpoint:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test

```

```http
GET /v1/products/43 HTTP/1.1
Host: api.example.test

```

```http
GET /v1/products/44 HTTP/1.1
Host: api.example.test

```

Đây là **ba HTTP requests**, bất kể chúng đi qua một, hai hay ba TCP connections. Mỗi request có method, target, request headers và có thể có body riêng; mỗi request tương ứng với một final response hoặc lỗi truyền tải riêng.

**Không suy số kết nối từ số URL được gọi.** Điều đó phụ thuộc HTTP version, client stack, connection pool, proxy, TLS, timeout và tình trạng kết nối.

## 2. HTTP/1.1 mặc định duy trì kết nối

Trước khi nghiên cứu pipelining, cần hiểu nền tảng **persistent connection**.

Trong kiểu trao đổi HTTP/1.0 truyền thống, server thường đóng connection sau response; một số triển khai có mở rộng keep-alive. Với HTTP/1.1, một connection có thể tiếp tục phục vụ nhiều lượt request–response khi thông điệp đủ khả năng phân định và hai phía không yêu cầu đóng.

```mermaid
sequenceDiagram
    autonumber
    participant C as HTTP/1.1 Client
    participant S as HTTP/1.1 Server

    Note over C,S: TCP/TLS connection A đã được thiết lập
    C->>S: GET /v1/products/42
    S-->>C: 200 OK + body của 42 hoàn chỉnh
    Note over C,S: Connection A còn mở, ở trạng thái idle
    C->>S: GET /v1/products/43
    S-->>C: 200 OK + body của 43 hoàn chỉnh
    Note over C,S: Connection A có thể dùng tiếp hoặc đóng
```

Ở đây client **không gửi** request thứ hai trước khi nhận đủ response thứ nhất. Đây là **sequential reuse**.

### 2.1. Không cần Connection: keep-alive cho mọi request

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Dù request không có `Connection: keep-alive`, connection vẫn có thể được giữ mở theo mặc định của HTTP/1.1.

`Connection: close` là tín hiệu kết thúc tái sử dụng trên **chặng hiện tại**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11
Connection: close

{"ok":true}
```

Response với body ASCII 11 byte ở ví dụ trên có thể **hoàn chỉnh và thành công**, nhưng connection sẽ không được dùng cho request sau. Việc socket bị đóng sau response không biến `200 OK` thành lỗi.

### 2.2. Tái sử dụng socket không đồng nghĩa cache

Nếu trình duyệt có bản `GET /v1/products/42` còn fresh trong HTTP cache, lần đọc tiếp theo **có thể không gửi request mới ra mạng**. Trái lại, nếu gửi `GET /v1/products/43` trên TCP connection cũ, đó vẫn là **một request mới**; server có thể cần xử lý nghiệp vụ, đọc Redis hoặc database.

| Hiện tượng | Có request HTTP mới đi mạng? | Có thể dùng connection cũ? |
| --- | --- | --- |
| Browser cache HIT | Có thể không | Không cần connection cho lượt HIT đó |
| GET mới trên keep-alive | Có | Có |
| CDN cache MISS | Có request tới origin | Có thể dùng upstream pool |
| Conditional GET với `If-None-Match` | Có | Có thể dùng connection cũ hoặc mới |
| Mở URL sau redirect | Có request mới | Tùy đích redirect và connection policy |

## 3. Pipelining là gì: gửi tiếp trước khi nhận phản hồi trước

**HTTP/1.1 pipelining** cho phép client gửi nhiều HTTP requests liên tiếp trên cùng một persistent connection **mà không phải đợi final response của request trước**.

Ví dụ client gửi hai request `GET` trên cùng TCP connection:

```text
Bytes client -> server trên một HTTP/1.1 connection:

GET /slow HTTP/1.1\r\n
Host: api.example.test\r\n
\r\n
GET /fast HTTP/1.1\r\n
Host: api.example.test\r\n
\r\n

Client đã gửi cả hai request trước khi nhận response của /slow.
```

`\r\n` ở đây ký hiệu **CRLF** dùng để ngăn cách start line và header fields ở HTTP/1.1. Mỗi request có header section riêng, ngăn cách với request kế tiếp bằng một dòng trống. Đây là minh họa luồng byte, không phải hai đối tượng TCP khác nhau.

```mermaid
sequenceDiagram
    autonumber
    participant C as HTTP/1.1 Client
    participant S as HTTP/1.1 Server

    Note over C,S: Một TCP connection
    C->>S: GET /slow HTTP/1.1
    C->>S: GET /fast HTTP/1.1
    Note over S: Hai request đã tới trước final response đầu
    S-->>C: Final response cho /slow
    S-->>C: Final response cho /fast
```

Đối chiếu với sequential reuse:

- **Sequential reuse:** gửi request 2 **sau** final response 1 đã hoàn chỉnh.
- **Pipelining:** gửi request 2 **trước** khi nhận final response 1.
- **Cả hai:** có thể dùng **một HTTP/1.1 connection**.
- **Chỉ pipelining:** tồn tại nhiều request đang chờ response trên cùng connection.

### 3.1. Pipelining không phải đồng thời truyền hai response

Trong HTTP/1.1, trên một connection, các response tương ứng với pipelined requests **phải được gửi đúng thứ tự request đã nhận**. Server không thể tự ý gửi final response của request thứ hai trước response thứ nhất vì nó đã hoàn thành nghiệp vụ nhanh hơn.

Đây là ràng buộc **message ordering**, không phải quy tắc rằng server nhất thiết chỉ được xử lý một request tại một thời điểm.

### 3.2. Server có thể xử lý sớm nhưng vẫn phải trả đúng thứ tự

Một server có thể, trong những điều kiện protocol và triển khai phù hợp, xử lý các request an toàn đồng thời. Ví dụ `GET /fast` có thể được tính toán xong trước `GET /slow`. Tuy vậy:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server HTTP runtime
    participant A as Handler /slow
    participant B as Handler /fast

    C->>S: GET /slow
    C->>S: GET /fast (pipelined)
    S->>A: Xử lý /slow
    S->>B: Xử lý /fast
    B-->>S: /fast đã sẵn sàng trước
    A-->>S: /slow sẵn sàng sau
    S-->>C: Response /slow
    S-->>C: Response /fast
```

Sơ đồ giả định runtime có khả năng lập lịch hai handler theo kiểu song song. Một số server chọn xử lý tuần tự thay vì song song. **Không suy rằng pipelining tự buộc server chạy song song**: nó cho phép client gửi sớm, còn runtime có thể xử lý và buffer theo cách riêng.

## 4. Thứ tự request–response và cách ghép cặp

Ở HTTP/1.1 pipelining, client dựa trên **thứ tự** để ghép final responses với requests đang chờ trên connection.

| Thứ tự nhận request | Request | Final response bắt buộc ở vị trí |
| --- | --- | --- |
| 1 | `GET /slow` | 1 |
| 2 | `GET /fast` | 2 |
| 3 | `HEAD /metadata` | 3 |
| 4 | `GET /other` | 4 |

Giả sử request 1 trả `404`, request 2 trả `200`: **status code khác nhau không cho phép đảo thứ tự**. Tương tự, response 1 có body lớn trong khi response 2 không body cũng **không cho phép** gửi final response 2 lên trước.

### 4.1. Một response có thể gồm informational 1xx và final response

`100 Continue` hoặc `103 Early Hints` là những **informational responses** ở mức HTTP, không phải final response cho một request. Khi đọc một pipeline, cần phân biệt chúng với response cuối cùng.

Ví dụ khái niệm:

```text
Request A (ví dụ có Expect: 100-continue) -- nhận 100 Continue nếu áp dụng
Request A -- nhận final response 201 Created
Request B -- nhận final response 200 OK
```

Không đếm `100 Continue` như “response cuối của request A” rồi gán `201 Created` nhầm sang request B. Quy tắc pipeline và parser phải tính đến các phản hồi trung gian đúng ngữ nghĩa.

### 4.2. Không dùng connection để xác định user hoặc tài nguyên

Một upstream HTTP/1.1 connection của gateway tới origin có thể chuyển request thuộc nhiều tài khoản khác nhau. Vì vậy:

- Identity phải được xác thực **trên từng request** qua credential/context tin cậy.
- URL/path và method nằm trong **từng thông điệp** chứ không gắn cố định với connection.
- Không lấy số thứ tự response hay remote IP/port làm định danh nghiệp vụ.

## 5. Head-of-line blocking của HTTP/1.1 pipelining

**Head-of-line blocking (HOL)** là vấn đề trung tâm khi dùng pipelining: request hoặc response ở đầu hàng làm **cản phản hồi phía sau** dù phần xử lý phía sau có thể sẵn sàng trước.

### 5.1. Một ví dụ thời gian đơn giản

Giả sử **chỉ minh họa**:

- `GET /slow` mất 800 ms để server chuẩn bị final response.
- `GET /fast` chỉ mất 20 ms để chuẩn bị.
- Client pipeline `/slow` trước `/fast` trên **cùng một HTTP/1.1 connection**.

```mermaid
sequenceDiagram
    participant C as HTTP/1.1 Client
    participant S as HTTP Server
    participant A as Handler /slow
    participant B as Handler /fast
    C->>S: GET /slow
    C->>S: GET /fast (pipeline)
    S->>A: Xử lý /slow (~800 ms)
    S->>B: Xử lý /fast (~20 ms)
    B-->>S: /fast sẵn sàng sớm
    Note over S: Phải chờ final response của /slow được gửi trước
    A-->>S: /slow sẵn sàng
    S-->>C: Final response /slow
    S-->>C: Final response /fast
```

Đây là timeline giả định **không phải benchmark**, bỏ qua nhiều độ trễ truyền tải và cách server thực thi. Điểm cần thấy là final response của `/fast` **không thể vượt** final response của `/slow` trên cùng connection, dù `/fast` xử lý xong sớm.

Nếu mục tiêu là giảm thời gian hoàn tất request nhanh, pipelining **không giải quyết tận gốc** HOL.

### 5.2. Vì sao HTTP/1.1 không thể “trộn” response tùy ý?

HTTP/1.1 có thông điệp với start line, headers, body và quy tắc framing. Không có **stream identifier** độc lập như HTTP/2/HTTP/3 để client biết rằng một chunk body ở giữa dòng TCP thuộc response số 2 trong khi response số 1 chưa kết thúc.

Do đó, server **không được xen lẫn** body của hai final responses trên cùng HTTP/1.1 connection. Nếu một response lớn đang được truyền, phản hồi phía sau còn phải chờ đến khi response trước hoàn thành trên wire theo quy tắc.

### 5.3. Ba loại chờ khác nhau

| Vị trí chờ | Nguyên nhân | Pipelining có giúp? |
| --- | --- | --- |
| **Client đợi trước khi được gửi request 2** | Sequential reuse đòi response 1 xong mới gửi tiếp | **Có thể** bỏ bớt thời gian chờ trước khi gửi request 2 |
| **Response 2 chờ response 1** | HTTP/1.1 yêu cầu response đúng thứ tự | **Không**; chính là HOL của pipeline |
| **Server chờ database/downstream** | Business logic, I/O hoặc queue chậm | Pipelining **không tự sửa** query, lock, connection pool hay dependency |

**Kết luận:** pipelining có thể giảm thời gian chờ request trên đường mạng nhưng không cung cấp phép màu về xử lý hay thứ tự response.

## 6. So sánh với nhiều HTTP/1.1 connections song song

Một cách tăng concurrency trong HTTP/1.1 là mở **nhiều kết nối** đến endpoint. Hai request trên **hai TCP connections khác nhau** không bị buộc trả response theo cùng một thứ tự toàn cục.

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant S as Server

    Note over C,S: Connection A
    C->>S: A: GET /slow
    Note over C,S: Connection B mở riêng
    C->>S: B: GET /fast
    S-->>C: B: 200 /fast hoàn tất trước
    S-->>C: A: 200 /slow hoàn tất sau
```

Điều này **không vi phạm** quy tắc pipelining vì mỗi connection có chuỗi request–response riêng. Tuy nhiên, mở nhiều connections gây chi phí:

- TCP handshake và TLS handshake mới nếu không tái sử dụng được trạng thái phù hợp.
- Nhiều socket, file descriptors, RAM và bộ đệm ở client/proxy/server.
- Thêm cạnh tranh tài nguyên, congestion và giới hạn connection của môi trường.
- Khả năng các connection bị phân phối tới backend khác nhau khi qua load balancer.

Vì vậy “càng nhiều TCP connections càng nhanh” là nhận định sai khi không đo throughput, latency và tải server. HTTP/2/3 giải quyết concurrency bằng **multiplexed streams** nhưng vẫn có những giới hạn khác ở transport và application.

## 7. Pipelining không phải HTTP/2 multiplexing

| Đặc điểm | HTTP/1.1 sequential reuse | HTTP/1.1 pipelining | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- | --- |
| Nhiều requests chia sẻ connection | Có | Có | Có | Có |
| Gửi request mới khi response trước chưa xong | Thường không | Có | Có | Có |
| Final responses bắt buộc giữ thứ tự request trên cùng connection | Đã tuần tự theo cách gửi | **Có** | **Không** | **Không** |
| Frame/stream ID độc lập | Không | Không | Có, binary HTTP streams | Có, QUIC request streams |
| Xen kẽ response DATA của các streams | Không | Không | Có | Có |
| HTTP-level HOL do bắt buộc response FIFO | Có nếu tuần tự chờ | **Có** | Tránh ràng buộc FIFO ở HTTP streams | Tránh ràng buộc FIFO ở HTTP streams |
| Transport | TCP | TCP | TCP | QUIC trên UDP |
| Header compression | Không tích hợp | Không tích hợp | HPACK | QPACK |

### 7.1. HTTP/2 vẫn có TCP-level HOL

HTTP/2 cho phép response của stream B hoàn tất trước stream A, nhưng vì các stream chia sẻ **một TCP byte stream có thứ tự**, TCP packet loss có thể khiến dữ liệu của **nhiều HTTP/2 streams** chờ phần bị mất.

HTTP/3 dùng QUIC streams trên UDP, tránh một loại HOL giữa streams do yêu cầu cung cấp byte tuần tự của TCP. Tuy vậy, congestion control, flow control, backend chậm hoặc request có nghiệp vụ nặng vẫn có thể ảnh hưởng tất cả.

**Phân biệt:** HTTP/1.1 pipeline HOL là vấn đề **thứ tự response theo giao thức HTTP**; HTTP/2 TCP HOL là vấn đề **khôi phục byte theo thứ tự ở transport**.

### 7.2. Phiên bản được chọn theo từng chặng

```mermaid
flowchart LR
    B["Browser"] -->|"HTTP/3 + QUIC"| E["CDN Edge"]
    E -->|"HTTP/2 + TLS/TCP"| G["API Gateway"]
    G -->|"HTTP/1.1 + TCP"| O["Origin"]
```

Một proxy có thể nhận multiplexed HTTP/2 từ client rồi chuyển sang một hoặc nhiều HTTP/1.1 upstream connections. Nó phải map requests và responses giữa streams của chặng trước với các giao dịch HTTP/1.1 của chặng sau; **không** thể dùng thứ tự hoàn tất upstream tùy ý rồi làm hỏng mapping HTTP/2 streams.

Sơ đồ phiên bản ở browser **không chứng minh** origin xử lý HTTP/3. Mỗi chặng có connection pool, framing, TLS và timeout riêng.

## 8. Vì sao pipelining HTTP/1.1 ít phổ biến trong client thực tế?

Về giao thức, pipelining là khả năng có thật. Trong thực tế web phổ biến, nó ít được dùng hơn **sequential reuse**, **nhiều HTTP/1.1 connections** và sau này là **HTTP/2/3**.

Những lý do quan trọng:

1. **Head-of-line blocking:** response chậm/lớn ở đầu hàng chặn response nhanh phía sau.
2. **Khó xử lý connection đóng bất ngờ:** nếu pipeline có nhiều requests đang chờ, khi socket đóng cần xác định response nào đã hoàn chỉnh, request nào có thể đã được server xử lý và request nào có thể retry.
3. **Triển khai intermediary không đồng đều:** server, gateway hoặc proxy có thể buffer, giới hạn pipeline depth, đóng sớm hoặc có hành vi tương thích không mong muốn.
4. **Method có side effects:** pipeline thao tác ghi làm tăng mức độ khó xác định kết quả khi connection bị lỗi; client phải tôn trọng idempotency.
5. **Auth, redirect và một số giao thức mở rộng:** request sau có thể cần thông tin chỉ biết sau response trước; gửi sớm có thể làm yêu cầu phụ thuộc sai trình tự.
6. **Chi phí bộ nhớ/buffering:** server muốn xử lý song song nhưng vẫn phải giữ response order có thể phải buffer response sau.
7. **HTTP/2/3 thay thế bằng multiplexing:** giải quyết trực tiếp ràng buộc FIFO ở tầng HTTP.

**Không giả định** Java `HttpClient`, browser hiện đại hoặc `curl` đang pipeline chỉ vì bạn nhìn thấy “connection reused”. Phải xác minh hành vi **gửi request trước khi nhận response trước**, không phải chỉ xác minh cùng một socket.

## 9. Thông điệp phải được phân định chính xác

HTTP/1.1 gửi byte trên một TCP connection liên tục. Khi pipeline nhiều requests, ranh giới giữa request 1 và request 2 **phải rõ ràng**; tương tự, client phải xác định response 1 hoàn chỉnh trước khi diễn giải response 2.

### 9.1. Request chỉ có headers

```text
GET /a HTTP/1.1\r\n
Host: api.example.test\r\n
\r\n
GET /b HTTP/1.1\r\n
Host: api.example.test\r\n
\r\n
```

Mỗi cặp `\r\n\r\n` sau phần header đánh dấu kết thúc header section của request tương ứng trong ký pháp HTTP/1.1 minh họa.

Với `GET` không có request body trong ví dụ, các byte của request tiếp theo có thể xuất hiện ngay sau phần header kết thúc request đầu; **không cần chờ response** khi client chủ động pipelining phù hợp.

### 9.2. Request có body cần phân định trước request tiếp theo

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 29

{"productId":42,"quantity":1}
```

Body JSON ASCII minh họa có **29 byte**. HTTP parser cần đọc đủ số byte body trước khi nhận byte bắt đầu request tiếp theo trên cùng connection. Tuy nhiên, **đây không phải lời khuyên pipeline POST**: các request có tác dụng phụ cần chính sách retry/idempotency riêng và thường không nên pipeline một cách tùy tiện.

Nếu client hoặc proxy gửi sai `Content-Length`, bytes của request tiếp theo có thể bị xem là một phần body trước hoặc ngược lại. Sai framing nguy hiểm hơn khi một connection được dùng cho nhiều messages.

### 9.3. Response với Content-Length

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11

{"ok":true}
```

`Content-Length: 11` cho client biết response body gồm **11 byte ASCII**. Trong pipeline, sau 11 byte tương ứng, phần bytes tiếp theo (nếu có) mới có thể là **final response tiếp theo**; client không cần TCP EOF để biết response 1 đã kết thúc.

`Content-Length` là **số byte**, không phải số ký tự Java `String`. Với tiếng Việt UTF-8, số byte có thể khác số ký tự.

### 9.4. Response chunked

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
Hello
6
 World
0

```

Đây là cách viết dễ đọc; trên wire HTTP/1.1 sử dụng CRLF theo quy tắc. Chunk kích thước `5` chứa `Hello`, chunk `6` chứa ` World`, chunk `0` cùng trailer/kết thúc message hợp lệ báo response body đã hoàn tất. Chỉ sau đó parser mới bắt đầu diễn giải response tiếp theo.

`Transfer-Encoding: chunked` là **message framing** của HTTP/1.1, khác với `Content-Encoding: gzip`/`br` là content coding của representation. Không gửi `Transfer-Encoding: chunked` sang HTTP/2/3 như một header thông thường: các phiên bản ấy có frame/stream termination riêng.

### 9.5. Các response không có body hoặc thay đổi giao thức

- Response **`1xx`** là informational, không phải final response; `100 Continue` không được ghép nhầm thành final response của request tiếp.
- Response cho **`HEAD`** không có body, dù metadata có thể mô tả representation tương ứng của GET.
- **`204 No Content`** và **`304 Not Modified`** không có response body.
- **`2xx` cho `CONNECT`** trong trường hợp tunnel không tiếp tục như một HTTP response body thông thường.
- **`101 Switching Protocols`** khi upgrade thành công chuyển sang giao thức mới trên kết nối.

Vì vậy một pipeline parser không thể chỉ “cắt body theo `Content-Length` cho mọi status” mà phải hiểu cả **method và status semantics**.

### 9.6. Close-delimited response làm mất khả năng tiếp tục pipeline

Một số response HTTP/1.x có thể dùng **đóng kết nối để phân định kết thúc body**. Nếu không biết body dài bao nhiêu và chỉ biết kết thúc khi server đóng socket, connection ấy **không thể tiếp tục truyền final responses của các request sau**.

Trong một pipeline có nhiều outstanding requests, kết thúc close-delimited response bằng EOF có thể khiến các requests chưa được trả lời bị bỏ dở; client phải xử lý tình trạng chưa xác định thay vì ghép bytes tùy ý.

### 9.7. Request smuggling và desynchronization

Nếu proxy và origin phân tích `Content-Length`, `Transfer-Encoding` hoặc các ranh giới message theo cách khác nhau, kẻ tấn công có thể lợi dụng để tạo **request desynchronization/smuggling**. Bài học không thực hành khai thác, nhưng rút ra yêu cầu thiết kế:

- Dùng HTTP parser/runtime tuân chuẩn và được cập nhật.
- Không tự gửi framing headers mâu thuẫn hoặc copy hop-by-hop metadata bừa bãi.
- Cấu hình proxy/gateway reject hoặc chuẩn hóa thông điệp không hợp lệ.
- Kiểm thử các trường hợp request body lớn, truncated, client disconnect và connection reuse theo môi trường.

**Pipelining làm ranh giới message càng quan trọng**, vì nhiều request tồn tại liên tục trên cùng byte stream.

## 10. Những giới hạn khi pipeline nhiều request

### 10.1. Chỉ nên cân nhắc request có thể thực hiện độc lập

Ví dụ phù hợp về mặt ý nghĩa hơn:

```text
GET /v1/products/42
GET /v1/products/43
GET /v1/categories
```

Đây thường là các thao tác đọc độc lập. Tuy nhiên, HTTP `GET` được định nghĩa là safe/idempotent **theo semantics**, còn ứng dụng thực tế vẫn phải triển khai đúng, không giấu tác dụng phụ không phù hợp sau GET.

Ví dụ **không nên pipeline mù quáng**:

```text
POST /v1/orders  -> tạo đơn #123
POST /v1/payments -> thanh toán đơn #123
GET  /v1/orders/123 -> kiểm tra kết quả
```

Các thao tác này **có quan hệ phụ thuộc nghiệp vụ**. `POST /v1/payments` có thể cần order ID hoặc trạng thái được xác nhận từ response đầu tiên; nếu gửi trước khi nhận kết quả, client có thể gửi sai trạng thái hoặc không biết cần retry nào.

### 10.2. Authorization và authentication challenge

Một server hoặc proxy có thể trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Length: 0

```

Hoặc forward proxy có thể trả `407 Proxy Authentication Required`. Nếu các request pipeline tiếp theo được gửi **trước khi client biết cần xác thực**, chúng có thể bị từ chối, tiêu tốn tài nguyên hoặc yêu cầu xử lý lại.

Một số cơ chế xác thực lịch sử còn có trạng thái liên quan connection, khiến việc pipeline qua proxy và chuyển request sang connection khác phức tạp. Không giả định các request pipeline tự động chia sẻ credential/session một cách an toàn; xác thực và phân quyền phải được đánh giá theo từng request.

### 10.3. Expect: 100-continue

Với request có body lớn, client có thể dùng `Expect: 100-continue` để đợi tín hiệu trước khi gửi body (hoặc xử lý theo thời hạn/chính sách tương ứng). Đây là trao đổi có các bước phụ ở HTTP/1.1, không nên được kết hợp với pipelining một cách ngây thơ.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server

    C->>S: POST /upload, headers + Expect: 100-continue
    S-->>C: 100 Continue (nếu chấp nhận tiếp)
    C->>S: Upload body
    S-->>C: Final response
```

`100 Continue` là **informational response**, không phải final response. Nếu server trả final error sớm thay vì `100`, client không nên cứ gửi thêm body và các dependent requests theo giả định cũ.

### 10.4. Giới hạn outstanding requests và buffering

Không có nghĩa “bật pipelining” thì có thể gửi **vô hạn** requests trên một socket. Client phải giới hạn số outstanding requests, lượng body đang chờ, deadline và memory. Server/proxy có thể:

- Chỉ xử lý tuần tự dù requests đến sớm.
- Buffer response sau để giữ FIFO.
- Giới hạn queue/pipeline depth.
- Đóng connection hoặc trả lỗi theo policy.
- Áp rate limiting và bảo vệ khỏi lạm dụng.

**Đừng đánh đồng giới hạn của implementation với ngữ nghĩa chung của HTTP/1.1**. Một server không tối ưu pipeline có thể giảm hiệu năng thay vì cải thiện.

## 11. HTTP proxy, gateway và load balancer làm luồng khó nhìn hơn

Ở hệ thống nhiều trung gian:

```mermaid
flowchart LR
    C["Client"] -->|"HTTP/1.1 connection A"| E["CDN / Edge"]
    E -->|"HTTP/1.1 hoặc HTTP/2"| G["Gateway"]
    G -->|"HTTP/1.1 connection pool C"| O["Origin"]
```

**Pipelining chỉ có ý nghĩa trên chặng HTTP/1.1 cụ thể**. Client có thể pipeline tới edge nhưng edge xử lý từng request trên các upstream connections riêng. Ngược lại, client dùng HTTP/2 tới gateway, còn gateway có thể dispatch qua nhiều HTTP/1.1 connections tới origin.

### 11.1. Mỗi chặng có thứ tự riêng

```mermaid
sequenceDiagram
    participant C as Client HTTP/1.1
    participant G as Gateway
    participant O as Origin

    Note over C,G: Connection A, pipelined requests
    C->>G: GET /slow (A: request 1)
    C->>G: GET /fast (A: request 2)
    Note over G,O: Gateway có thể dùng upstream connections khác nhau
    G->>O: GET /slow
    G->>O: GET /fast
    O-->>G: Kết quả /fast sẵn sàng
    O-->>G: Kết quả /slow sẵn sàng
    Note over G: Trên connection A phải giữ thứ tự final responses
    G-->>C: Final response /slow
    G-->>C: Final response /fast
```

Mũi tên giữa gateway và origin ở sơ đồ là **các giao tiếp logic**, không chứng minh chúng nằm trên cùng TCP upstream connection. Gateway có thể cần buffer `/fast` để đáp ứng thứ tự trên connection A. Khi chuyển sang HTTP/2 ở chặng client, mapping bằng stream ID cho phép những response hoàn tất khác thứ tự.

### 11.2. Hop-by-hop fields và connection close

`Connection` và các field connection-specific có phạm vi **từng chặng**. Nếu client gửi:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Connection: close

```

Điều đó liên quan connection **client → proxy**, không bắt buộc **proxy → origin** cũng đóng. Proxy có thể giữ upstream pool để phục vụ request khác, tùy cấu hình.

Nếu proxy chuyển HTTP/1.1 sang HTTP/2/3, nó không được copy `Connection: keep-alive`, `Connection: close` hoặc `Transfer-Encoding: chunked` như các header thông thường sang version mới.

### 11.3. L4 vs L7 load balancing

L4 load balancer có thể gắn một TCP connection với một backend theo flow, không biết URL/method bên trong. Nếu client gửi nhiều pipelined requests trên connection đó, chúng có thể đi tới **cùng backend**. L7 proxy có thể phân tích request và chọn upstream theo từng request, nhưng phải **giữ đúng response mapping** cho chặng phía client.

**Không dùng connection ID hoặc IP peer như user session**: một pooled upstream connection có thể phục vụ nhiều người dùng. Cookie hoặc bearer token được xác thực theo ngữ cảnh request và ranh giới tin cậy.

## 12. Connection đóng khi đang có nhiều requests chưa trả lời

Đây là tình huống khó hơn sequential reuse.

Giả sử client đã gửi ba GET:

```mermaid
sequenceDiagram
    participant C as HTTP/1.1 Client
    participant S as HTTP/1.1 Server

    C->>S: GET /a
    C->>S: GET /b
    C->>S: GET /c
    S-->>C: Final response /a hoàn chỉnh
    Note over C,S: Connection reset trước final response /b, /c
    Note over C: /a thành công; /b và /c chưa có final response
```

Đánh giá:

- `/a` có **response hoàn chỉnh**; không cần retry vì connection sau đó đóng.
- `/b` và `/c` có thể chưa được xử lý, đang xử lý hoặc đã có tác dụng phụ trước khi response bị mất.
- Nếu đều là `GET` có semantics đúng, client có thể cân nhắc retry theo giới hạn, backoff và chính sách.
- Nếu có `POST` tạo đơn hoặc thanh toán, **không tự động phát lại** khi chưa xác minh trạng thái/idempotency.

### 12.1. HTTP connection close không phải HTTP status

`Connection: close` trong response báo **không tiếp tục tái sử dụng** connection. Nó không phải status `4xx`/`5xx`, cũng không làm response `200 OK` đã hoàn chỉnh trở nên lỗi.

```http
HTTP/1.1 200 OK
Content-Length: 11
Connection: close
Content-Type: application/json

{"ok":true}
```

Sau khi đọc đủ 11 byte, client đã có final response. Việc server đóng TCP sau đó là hành vi bình thường.

Nhưng nếu server khai báo 1.000 byte mà chỉ gửi 500 byte rồi reset, client **chưa nhận response body hoàn chỉnh**, dù đã thấy `200`.

### 12.2. Race với idle keep-alive

Một connection trong pool có thể bị server đóng do idle timeout gần cùng thời điểm client muốn tái sử dụng. Client có thể nhận EOF/RST. Đây là tình huống transport, **không tự động có status HTTP**.

Cần xác định lỗi xảy ra **trước hay sau khi bytes request đã được gửi**. Thư viện có thể retry một số request theo policy; application vẫn phải xem tác dụng phụ và tính idempotent.

### 12.3. Partial response và stream

Với một response lớn đang streaming, HTTP server có thể đã gửi header `200` rồi mới phát hiện lỗi ở downstream. Khi status đã truyền, không thể đơn giản “đổi” response đó thành `500` như chưa gửi gì. Client cần phát hiện body bị cắt theo framing, checksum hoặc protocol ứng dụng nếu cần.

Trong pipeline, lỗi giữa body của response đầu có thể khiến **mọi final responses phía sau** trên connection trở nên không thể phân định hoặc không tới được client. Đó là một lý do pipeline sâu làm failure handling khó hơn.

## 13. Retry và idempotency: không chỉ dựa vào thứ tự HTTP

### 13.1. Đọc an toàn hơn ghi

| Method | Ngữ nghĩa HTTP | Khi bị mất response trong pipeline |
| --- | --- | --- |
| `GET` | Safe, idempotent | Có thể retry có kiểm soát khi lỗi tạm thời, nếu implementation đúng semantics |
| `HEAD` | Safe, idempotent | Thường tương tự GET về retry policy |
| `PUT` | Idempotent theo intended effect | Cần kiểm tra điều kiện tài nguyên/version và side effects thực tế |
| `DELETE` | Idempotent theo intended effect | Retry có thể cho status khác (ví dụ lần sau `404`) |
| `POST` | Không idempotent mặc định | Cần idempotency key hoặc cơ chế đối soát |
| `PATCH` | Không idempotent mặc định | Tùy kiểu patch và hợp đồng API |

Ngay cả với GET, retry hàng loạt không giới hạn có thể **tăng tải khi backend đã quá tải**, gây thêm timeout. Nên có retry budget, exponential backoff với jitter và tổng deadline phù hợp.

### 13.2. Lost response sau khi commit

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order Service
    participant D as Database

    C->>G: POST /v1/orders (request đang chờ)
    G->>O: Forward POST
    O->>D: Tạo đơn, COMMIT #123
    D-->>O: Đã ghi thành công
    Note over C,G: Connection bị reset trước khi client nhận response
    O-->>G: 201 Created + Location
    Note over C: Không biết chắc kết quả nghiệp vụ
```

Client không nhận `201` **không chứng minh đơn chưa được tạo**. Nếu gửi lại cùng một POST và server không hỗ trợ idempotency, có thể tạo hai đơn.

Một hợp đồng API phù hợp có thể dùng:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: create-order-abc123

{"productId":42,"quantity":1}
```

`Idempotency-Key` không tự có hiệu lực chỉ vì client gửi header. **Server phải triển khai** kiểm tra key, ràng buộc payload, lưu trạng thái và trả kết quả lặp theo hợp đồng.

### 13.3. Retry ở nhiều tầng

Nếu client, gateway và service downstream đều retry nhiều lần, một lỗi có thể tạo **retry amplification**. Cần xác định lớp nào thực hiện retry, loại lỗi nào được phép, cách phân biệt có response HTTP với transport error, cách ghi trace/correlation và cách kiểm tra side effect.

**Pipelining không cung cấp exactly-once processing.** Thậm chí do nhiều requests outstanding, nó làm việc xác định request nào cần retry trở nên phức tạp hơn.

## 14. Cache, redirect và content negotiation trong một pipeline

Những tính năng HTTP này giữ ngữ nghĩa thông thường dù request được gửi sớm trên cùng connection.

### 14.1. Cache có thể loại bỏ request trước khi pipeline

Nếu browser HTTP cache có representation fresh, `GET` tiếp theo có thể được phục vụ tại browser **mà không phát network request**. Một CDN shared cache cũng có thể trả dữ liệu mà không gọi origin. Vì vậy:

- **Pipelining** là chiến lược gửi **các HTTP requests thực sự** qua một HTTP/1.1 connection.
- **HTTP caching** có thể khiến một request không cần được forward đến chặng sau.
- **Application cache** (RAM/Redis) phía origin chỉ có tác dụng sau khi origin nhận request, trừ khi có cache tầng ngoài.

Chúng không phải một tính năng.

### 14.2. Conditional GET và 304 Not Modified

Lượt đầu origin trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-42-v7"
Vary: Accept-Language
Content-Length: 9

{"id":42}
```

Lượt sau một cache có thể gửi:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "product-42-v7"

```

Nếu biểu diễn chưa đổi, origin có thể trả `304 Not Modified` **không có body**. Trong pipeline, client/parser phải biết `304` là một final response **không mang body** để ghép response tiếp theo đúng request, không đợi JSON.

### 14.3. Redirect tạo request mới

```http
HTTP/1.1 308 Permanent Redirect
Location: /v2/products/42
Content-Length: 0

```

Client có thể theo `Location` bằng **request mới**. Nhưng nếu client đã pipeline request khác trước khi thấy `308`, chúng có thể vẫn còn outstanding trên connection cũ. Bởi vậy automatic redirect và pipelining cần một client stack đủ khả năng quản lý **thứ tự, trạng thái và credential**.

Với `307`/`308`, client tự theo phải giữ method/body; `303` thường dẫn đến GET trừ HEAD; `301`/`302` có hành vi tương thích lịch sử với một số POST. Không gửi bearer token sang host redirect không tin cậy.

### 14.4. Content negotiation và Vary

```http
GET /v1/reports/7 HTTP/1.1
Host: api.example.test
Accept: application/pdf
Accept-Language: vi

```

Một request khác tới cùng URL có thể có `Accept: application/json`. Mỗi request có header riêng, dù pipeline trên cùng socket. Origin có thể trả PDF hoặc JSON theo hợp đồng; response cần `Content-Type` và khi phù hợp `Vary: Accept, Accept-Language` để shared cache chọn đúng variant.

**Không được gộp các requests trong pipeline thành một bộ headers chung.** Cookie, Authorization, Accept và Content-Type có thể khác nhau giữa các requests trên cùng connection.

## 15. Ví dụ Java 17: sequential reuse và requests đồng thời

Java `java.net.http.HttpClient` hỗ trợ HTTP/1.1 và HTTP/2 theo khả năng/cấu hình. Để học HTTP/1.1, ta có thể cấu hình `Version.HTTP_1_1` và **tái sử dụng một client object**.

**Quan trọng:** Java `HttpClient.sendAsync()` **không phải API bật HTTP/1.1 pipelining**. Khi gửi nhiều requests đồng thời bằng HTTP/1.1, thư viện có thể dùng **nhiều TCP connections**, chứ không nhất thiết gửi pipeline trên một connection.

### 15.1. Sequential reuse bằng send()

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class SequentialHttp11Demo {
    private static final HttpClient CLIENT = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_1_1)
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    static void get(String path) throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8080" + path))
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();

        HttpResponse<String> response =
            CLIENT.send(request, HttpResponse.BodyHandlers.ofString());

        System.out.println(path + " -> " + response.statusCode()
            + " (" + response.version() + ")");
    }

    public static void main(String[] args) throws Exception {
        get("/slow");  // Đợi final response (và đọc hết body).
        get("/fast");  // Sau đó mới bắt đầu request thứ hai.
    }
}
```

Đây là **sequential** ở application code. Kết nối có thể reuse vì cùng `HttpClient` quản lý pool, nhưng **không có bảo đảm chắc chắn** server chưa đóng connection. `response.version()` cho biết version ở chặng Java client, **không phải connection ID**.

### 15.2. Concurrent requests bằng sendAsync()

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public class ConcurrentHttp11Demo {
    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest slow = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8080/slow"))
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        HttpRequest fast = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8080/fast"))
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        CompletableFuture<HttpResponse<String>> a =
            client.sendAsync(slow, HttpResponse.BodyHandlers.ofString());
        CompletableFuture<HttpResponse<String>> b =
            client.sendAsync(fast, HttpResponse.BodyHandlers.ofString());

        CompletableFuture.allOf(a, b).join();

        System.out.println("slow -> " + a.join().statusCode());
        System.out.println("fast -> " + b.join().statusCode());
    }
}
```

Đoạn code khởi tạo hai lời gọi bất đồng bộ gần nhau nhưng **không chứng minh chúng pipelined trên một socket**. Để quan sát socket thực, cần HTTP client debug logs, server logs hoặc packet capture trong môi trường cho phép. Không suy từ hai `CompletableFuture` tồn tại đồng thời rằng HTTP/1.1 đã có multiplexing.

### 15.3. Vì sao không dùng HttpClient tự đặt Connection: keep-alive?

JDK HTTP client quản lý connection-specific fields, và một số header như `Connection` bị hạn chế trong request builder. Ứng dụng thường nên để HTTP stack tự quyết định reuse, thay vì cố can thiệp vào socket theo từng endpoint nghiệp vụ.

**Đừng dùng Java `sendAsync()` như một ví dụ khẳng định pipelining.** Nó minh họa concurrency của application và thư viện; cơ chế wire có thể là nhiều connections.

## 16. Ví dụ pipeline thực sự bằng raw Java Socket (chỉ trong lab)

Để **thấy rõ ranh giới giữa pipeline và sendAsync**, ví dụ dưới gửi **hai GET HTTP/1.1 trên cùng TCP connection trước khi đọc bất kỳ response nào**. Đây chỉ là bài thực hành với **server local mà bạn kiểm soát**, không phải HTTP client production: nó không xử lý đầy đủ framing, TLS, redirect, cookie, chunked/body parsing hay proxy.

### 16.1. Đoạn mã minh họa

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public class RawHttp11PipelineLab {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 8080)) {
            socket.setSoTimeout(5000);

            // Hai requests độc lập, cùng một TCP connection.
            String requests =
                "GET /slow HTTP/1.1\r\n" +
                "Host: 127.0.0.1:8080\r\n" +
                "\r\n" +
                "GET /fast HTTP/1.1\r\n" +
                "Host: 127.0.0.1:8080\r\n" +
                "Connection: close\r\n" +
                "\r\n";

            OutputStream out = socket.getOutputStream();
            out.write(requests.getBytes(StandardCharsets.US_ASCII));
            out.flush(); // Đã gửi cả hai requests trước khi bắt đầu đọc.

            // Chỉ để nhìn raw response: request cuối yêu cầu đóng connection.
            InputStream in = socket.getInputStream();
            in.transferTo(System.out); // Đọc đến EOF.
        }
    }
}
```

Điểm mấu chốt:

1. `requests` chứa **hai HTTP/1.1 requests có cấu trúc hợp lệ**.
2. Code **ghi cả hai trước khi đọc**, nên đây là minh họa **pipelining** ở cấp byte stream.
3. Request thứ hai gửi `Connection: close` để server đóng kết nối sau response cuối trong kịch bản bình thường; nhờ thế bài lab có thể đọc raw stream tới EOF.
4. Nếu server hỗ trợ xử lý các requests này, final responses phải được phát **theo đúng thứ tự** `/slow` rồi `/fast`.
5. Nếu server/proxy không hỗ trợ pipelining tốt, có thể đóng sớm, chỉ trả một response hoặc timeout. Đó là lý do dùng **endpoint local**, không dùng mã thô để gọi hệ thống bên ngoài.
6. `in.transferTo(System.out)` chỉ in raw bytes; nó **không phải parser HTTP**. Không dùng làm cơ sở xử lý body JSON, status nhiều response hoặc content length trong production.
7. Ví dụ sử dụng **HTTP không TLS ở loopback** để học framing. Không chuyển sang HTTPS bằng `Socket` thường mà không có TLS stack phù hợp.
8. Server local cần endpoint `/slow` và `/fast`. Nếu không có server, lỗi connect là **lỗi lab setup**, không chứng minh giao thức sai.

### 16.2. Không chạy thực nghiệm trên dịch vụ không được phép

Bài lab raw pipeline phải được thực hiện trên server thử nghiệm mà bạn sở hữu/được phép thử. Không dùng raw pipelining làm công cụ “thử parser” hàng loạt lên gateway production. Tập trung học **trật tự response và vòng đời connection**, không thăm dò cấu hình bảo mật của hệ thống khác.

## 17. Thực hành với curl: xác nhận reuse, không đánh đồng pipelining

`curl` thuận tiện để kiểm tra HTTP/1.1 status, headers và khả năng **reusing connection**. Tuy nhiên, **hai URLs trong cùng một lệnh curl không tự chứng minh pipelining**. Với cách dùng thông thường, curl có thể xử lý lần lượt, hoặc dùng concurrency/multi-interface theo cấu hình, chứ không nhất thiết pipeline trên một TCP connection.

Giả sử bạn có endpoint local `http://127.0.0.1:8080`:

```bash
# Hai URLs trong cùng một tiến trình; quan sát khả năng reuse.
curl --verbose --http1.1 \
  http://127.0.0.1:8080/slow \
  http://127.0.0.1:8080/fast

# Yêu cầu đóng connection sau response tương ứng.
curl --verbose --http1.1 \
  --header 'Connection: close' \
  http://127.0.0.1:8080/slow \
  http://127.0.0.1:8080/fast
```

Đọc output:

- Có thể thấy thông tin tương tự `Re-using existing connection` hoặc số hiệu connection tùy build/version.
- Nếu server đóng theo `Connection: close`, request sau có thể mở connection mới.
- **Reuse không phải pipeline:** cần quan sát **thời điểm gửi request 2 so với nhận final response 1**.
- `curl --no-keepalive` liên quan TCP keepalive probes, **không phải** cơ chế chuẩn để bắt HTTP/1.1 đóng sau mỗi response.

### 17.1. Quan sát status và framing

```bash
# Hiển thị status, headers, body.
curl --include --http1.1 http://127.0.0.1:8080/slow

# HEAD không có response body.
curl --head --http1.1 http://127.0.0.1:8080/fast

# Tách HTTP status với thông tin transport.
curl --verbose --http1.1 \
  --connect-timeout 3 --max-time 5 \
  http://127.0.0.1:8080/slow
```

`--max-time` là giới hạn thời gian phía curl, không phải một HTTP status code. Nếu timeout, client có thể **chưa nhận được response** dù server đã xử lý.

### 17.2. Header và công cụ chỉ thấy chặng client

Với CDN/reverse proxy, curl thường quan sát **client → edge**. Nó không biết chắc gateway → origin có pipeline, connection pool hay dùng HTTP/2. Phải kết hợp log/trace nội bộ để xác định.

`--verbose` có thể in credential hoặc cookie nếu gửi kèm. Không đưa token, session ID, mật khẩu hoặc nội dung cá nhân vào log chia sẻ.

## 18. Chẩn đoán pipeline qua log và tracing

Nếu một request chậm hoặc status khác dự kiến, hãy xác định **chặng**, **thứ tự** và **điểm phát response**.

| Quan sát | Giải thích khả dĩ | Cần kiểm chứng |
| --- | --- | --- |
| Một connection, hai GET nối tiếp | Sequential reuse hoặc pipelining | Thời điểm gửi GET thứ hai so với final response đầu |
| Hai requests gửi trước response 1 | Có dấu hiệu pipelining HTTP/1.1 | Cùng connection? Message framing đúng? |
| `/fast` xử lý xong trước nhưng trả sau `/slow` | HOL do FIFO response | Server processing vs write-completion timestamps |
| `/fast` trả trước `/slow` ở client | Có thể là **hai connections** hoặc HTTP/2/3 streams | Version, connection ID, stream ID |
| Origin log thiếu GET thứ hai | Cache HIT, gateway chặn hoặc request chưa forward | Edge cache HIT/MISS, gateway route/access logs |
| `502 Bad Gateway` | Gateway gặp lỗi upstream | Upstream connect/read/parser logs |
| `504 Gateway Timeout` | Gateway không nhận upstream response kịp | Upstream timing, deadline, origin/DB spans |
| TCP reset khi có nhiều outstanding requests | Kết nối bị ngắt trước khi mọi response hoàn chỉnh | Request nào đã đủ response, method nào cần retry |
| `401` hoặc `407` trong pipeline | Authentication challenge | Auth flow, credential trên từng request, proxy |
| JSON sai hoặc client chờ mãi | Sai Content-Length/chunked/no-body handling | Framing và HTTP parser state |

### 18.1. Gắn request ID, nhưng không coi request ID là session

Trong hệ thống production, có thể dùng `traceparent` hoặc request ID đã chuẩn hóa để nối log gateway, origin và downstream. Một connection ID thường chỉ có ý nghĩa **trên một chặng**, còn request ID theo từng request. Không dùng chung connection ID để gộp mọi truy cập thành một user session.

Nếu cần vẽ một pipeline cụ thể, ghi:

```text
TCP connection C17 (client -> gateway, HTTP/1.1):
  t=0 ms    GET /slow       sent
  t=1 ms    GET /fast       sent
  t=800 ms  /slow 200      final response complete
  t=810 ms  /fast 200      final response complete

=> Có bằng chứng pipeline nếu request 2 được gửi trước final response 1.
=> Không thể kết luận /fast được xử lý từ t=1 ms nếu thiếu server trace.
```

Các mốc thời gian trên là **số liệu giả định dùng để học**, không phải benchmark hay một lần đo thật.

### 18.2. Khi status không đồng nghĩa tầng gây lỗi

`200` có thể do CDN cache HIT; origin không nhận request hiện tại. `404` có thể do router không có route hoặc business service không tìm thấy tài nguyên. `504` thường do gateway tạo khi upstream timeout, nhưng nguyên nhân gốc có thể là database chậm.

**Đừng giải thích mọi lỗi là “do pipeline”** chỉ vì các requests cùng nằm trên connection. Cần kiểm tra cache, auth, routing, body framing, application latency và transport trước khi kết luận.

## 19. Những nhầm lẫn thường gặp

- **“HTTP/1.1 keep-alive chính là pipelining.”** Không. Sequential reuse chờ response trước, pipeline gửi request mới trước khi nhận response cũ.
- **“Pipeline nghĩa là response được trả theo thứ tự hoàn tất xử lý.”** Sai. HTTP/1.1 phải gửi final responses **đúng thứ tự request** trên connection.
- **“Một connection HTTP/1.1 chứa nhiều streams như HTTP/2.”** Sai. HTTP/1.1 không có stream IDs độc lập để multiplex responses.
- **“Server pipeline buộc phải thực thi handlers song song.”** Không. Server có thể xử lý tuần tự, hoặc xử lý an toàn song song rồi vẫn gửi response FIFO.
- **“Pipelining luôn tăng tốc mọi API.”** Không. HOL, buffering, compat và backend latency có thể làm lợi ích giảm hoặc gây chậm.
- **“Hai CompletableFuture sendAsync trong Java chứng minh HTTP/1.1 pipeline.”** Không. Thư viện có thể dùng nhiều TCP connections.
- **“Hai requests trên cùng TCP connection có thể nhận response đảo thứ tự vì body có Content-Length.”** Không. Framing cho biết ranh giới nhưng không bỏ ràng buộc FIFO.
- **“HTTP/2 không có HOL ở bất kỳ tầng nào.”** Sai. TCP packet loss vẫn có thể làm các streams HTTP/2 bị chờ.
- **“HTTP/3 giải quyết database chậm.”** Không. QUIC không làm thay đổi thời gian business logic.
- **“Content-Length là số ký tự của Java String.”** Sai. Nó liên quan byte count theo framing.
- **“Chunked là gzip.”** Không. Chunked là transfer coding HTTP/1.1; gzip là content coding.
- **“304 sẽ có JSON body nếu ETag khớp.”** Sai. `304 Not Modified` không có body; cache dùng bản lưu.
- **“Client timeout trong pipeline chứng minh request chưa chạy.”** Không. Server có thể xử lý và commit trước khi response bị mất.
- **“POST có Idempotency-Key header là tự động an toàn.”** Không. Server phải triển khai idempotency contract thực sự.
- **“Connection: close ở browser buộc origin cũng đóng connection.”** Không. Đây là field hop-by-hop.
- **“Không thấy request ở origin chứng minh gateway làm mất pipeline.”** Không. Có thể do cache HIT, auth/rate limit hoặc route.
- **“Pipelining cho phép ghép requests của nhiều user mà không cần kiểm tra auth từng request.”** Sai. Identity/permission phải dựa vào từng request.
- **“Response 2 có status 200 nên client biết response 1 đã xong.”** Không. Phải biết framing/ordering và parse đủ thông điệp trước.
- **“Mở 10 TCP connections luôn tốt hơn 1.”** Không. Tăng chi phí kết nối/tài nguyên và có thể gây contention.
- **“Browser nói h3 nghĩa là origin chạy HTTP/3.”** Không. HTTP version thay đổi được theo chặng.

## 20. Bài tập tự kiểm tra

**Tình huống A.** Client gửi `GET /a`, chờ nhận `200` đủ body rồi mới gửi `GET /b` trên cùng TCP connection. Đây là sequential reuse hay pipelining?

**Tình huống B.** Client gửi `GET /slow` và `GET /fast` trên cùng HTTP/1.1 connection trước khi nhận response đầu. Server xử lý `/fast` xong trước. Server có được gửi final response `/fast` trước `/slow` không?

**Tình huống C.** Hai HTTP/1.1 requests được gửi đồng thời trên **hai TCP connections**. Response request thứ hai hoàn tất trước. Điều này có vi phạm FIFO của HTTP/1.1 pipelining không?

**Tình huống D.** Java app tạo hai `CompletableFuture` bằng `HttpClient.sendAsync()` với Version.HTTP_1_1. Có thể kết luận client dùng pipelining không?

**Tình huống E.** Một HTTP/1.1 response có `Content-Length: 11` và body `{"ok":true}`. Làm sao parser biết bytes tiếp theo có thể thuộc response thứ hai?

**Tình huống F.** Response cho `HEAD /metadata` có `Content-Length: 400`. Parser pipeline có cần đọc 400 body bytes trước khi nhận final response kế tiếp không?

**Tình huống G.** Trong một pipeline, origin trả `304 Not Modified` cho request `GET` có `If-None-Match`. Có body JSON ngay sau header `304` không?

**Tình huống H.** Gateway nhận hai GET pipeline trên một connection client nhưng gửi chúng tới hai origin connections riêng. Origin trả kết quả GET thứ hai nhanh hơn. Gateway phải làm gì khi trả hai final responses trên connection client HTTP/1.1?

**Tình huống I.** Client pipeline ba GET; nhận đủ response đầu, sau đó TCP reset trước khi hai response còn lại tới. Có thể retry hai request đó không? Điều kiện nào cần xét?

**Tình huống J.** Thao tác `POST /v1/orders` đã commit nhưng response bị mất do connection reset. Vì sao pipelining hay auto retry không thể bảo đảm không tạo đơn trùng?

**Tình huống K.** CDN cache HIT cho `GET /v1/products/42` và không gọi origin. Có thể dùng sự kiện này để khẳng định origin đang dùng HTTP/1.1 pipelining không?

**Tình huống L.** Browser dùng HTTP/2 đến gateway, gateway dùng HTTP/1.1 đến origin. Browser nhận response B trước A. Có mâu thuẫn với HTTP/1.1 không?

**Tình huống M.** Client gặp `401 Unauthorized` ở request đầu trong pipeline. Vì sao requests sau có thể gặp vấn đề xác thực, dù client tưởng đã gửi nhiều GET độc lập?

**Tình huống N.** Client dùng curl với hai URLs trong một tiến trình và thấy “Re-using existing connection”. Điều gì đã được chứng minh, và điều gì **chưa** được chứng minh?

**Tình huống O.** Một server gửi response đầu bằng close-delimited body rồi đóng TCP. Có thể tiếp tục gửi final response thứ hai của pipeline trên cùng connection không?

### Gợi ý đáp án

1. **A:** Sequential reuse: gửi request 2 sau khi response 1 hoàn chỉnh.
2. **B:** Không. HTTP/1.1 pipelining yêu cầu final responses theo đúng thứ tự requests nhận trên connection.
3. **C:** Không. FIFO ràng buộc các responses trên **cùng pipelined connection**, không phải thứ tự toàn cục giữa hai connections.
4. **D:** Không. `sendAsync()` tạo concurrency ở phía ứng dụng; HTTP/1.1 stack có thể dùng nhiều sockets. Cần trace/số connection và thời điểm gửi.
5. **E:** `Content-Length` chỉ định số byte body; sau khi đọc đủ 11 byte, final response đã hoàn chỉnh theo framing.
6. **F:** Không. `HEAD` không mang response body; metadata có thể mô tả kích thước biểu diễn GET tương ứng.
7. **G:** Không. `304` không có response body. Cache dùng representation đã lưu, nếu có bản phù hợp.
8. **H:** Gateway phải giữ đúng thứ tự final responses trên connection HTTP/1.1 client, có thể cần buffer response của request sau.
9. **I:** Có thể cân nhắc retry GET do safe/idempotent semantics với retry budget, deadline và kiểm tra đã nhận response nào; không retry vô hạn.
10. **J:** Server có thể đã thực hiện side effect; retry cần idempotency key được server hỗ trợ hoặc đối soát trạng thái.
11. **K:** Không. CDN cache HIT có thể ngăn request tới origin; không cung cấp bằng chứng upstream pipelining.
12. **L:** Không. HTTP/2 streams phía browser có thể hoàn tất khác thứ tự; gateway có thể dùng nhiều HTTP/1.1 upstream connections hoặc quản lý mapping đúng.
13. **M:** Requests sau có thể đã gửi trước khi client nhận auth challenge, thiếu credential/ngữ cảnh phù hợp và phải xử lý lại theo chính sách; không nên pipeline phụ thuộc vào auth chưa được xác lập.
14. **N:** Chứng minh tool có thể đã reuse connection cho nhiều requests theo log của chặng đó; **chưa chứng minh pipelining**, vì có thể request thứ hai chỉ được gửi sau response thứ nhất.
15. **O:** Không. Đóng TCP để phân định response đầu đồng nghĩa connection đó không thể tiếp tục mang response sau.

---

**Ghi nhớ:** **HTTP/1.1 sequential reuse** cho phép gửi nhiều request lần lượt trên một persistent connection; **HTTP/1.1 pipelining** cho phép gửi request tiếp **trước khi** nhận final response trước, nhưng final responses trên connection ấy **phải được gửi theo thứ tự request**. Vì thế pipelining không phải multiplexing và vẫn chịu **head-of-line blocking**; nó còn làm timeout, connection close, framing, auth và retry khó xử lý hơn. Khi phân tích nhiều request, hãy xác minh **connection nào, thứ tự gửi nào, ranh giới body ở đâu, response nào đã hoàn chỉnh và có side effect nào đã xảy ra**. HTTP/2/3 hỗ trợ streams độc lập hơn, nhưng **không thay thế ngữ nghĩa method, bảo mật, cache, redirect hay idempotency của API**.
