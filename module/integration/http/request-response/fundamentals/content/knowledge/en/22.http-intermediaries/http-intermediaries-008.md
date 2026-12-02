# Bộ đệm yêu cầu, bộ đệm phản hồi và ảnh hưởng đến truyền theo dòng

Một client bắt đầu tải tệp 500 MB lên API. Thanh tiến trình trên trình duyệt cho thấy đã gửi hết dữ liệu tới reverse proxy, nhưng backend vẫn chưa nhận byte nào. Ở một API khác, server phát một sự kiện mỗi giây, song trình duyệt chỉ thấy tất cả sự kiện cùng xuất hiện sau một phút. Đó có thể không phải lỗi của TCP, JavaScript hay API response status: **một intermediary đang đệm request hoặc response**.

HTTP là giao thức request–response có thể chuyển nội dung **theo từng phần**. Client, CDN, reverse proxy, API gateway, WAF và origin có thể xử lý một thông điệp trước khi toàn bộ body đến; nhưng mỗi tầng cũng có thể **tích lũy nội dung trong RAM hoặc bộ nhớ tạm**, chờ điều kiện rồi mới chuyển tiếp. Việc chọn mô hình nào quyết định độ trễ, áp lực bộ nhớ, thông lượng, khả năng quét nội dung, retry và tính đúng đắn của streaming/SSE/gRPC.

Bài thuộc chương **Trung gian HTTP**, mô-đun **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Phạm vi mô-đun là hiểu hành trình HTTP request–response qua URL, method, status, header, body, phiên bản giao thức và kết nối; thực hành đọc thông điệp, phân tích cache, redirect, content negotiation và lỗi truyền tải. Bài này dùng kiến thức đó để trả lời: **body đi qua các hop ra sao, khi nào bị giữ lại, khi nào có thể chuyển tiếp ngay và làm sao chứng minh điểm gây nghẽn?**

Sau khi học, bạn có thể:

- Phân biệt **request buffering**, **response buffering**, **streaming**, **flow control/backpressure** và **HTTP caching**.
- Theo dõi byte body, headers, trailers, `Content-Length` và `Transfer-Encoding` trên HTTP/1.1, HTTP/2, HTTP/3.
- Giải thích tại sao một proxy có thể trả response sớm, hoặc làm response streaming trở thành kết quả chờ toàn bộ.
- Nhận diện tác động của buffering tới upload lớn, SSE, gRPC streaming, WebSocket, long polling và file download.
- Phân tích `Expect: 100-continue`, `413 Content Too Large`, timeout, client disconnect, retries và idempotency.
- Thiết kế giới hạn memory/disk/concurrency và quan sát **TTFB**, time-to-first-event, flush, upstream timing, flow control.
- Xác định lúc nào cần buffer có chủ đích (WAF, kiểm tra chữ ký, biến đổi body) và lúc nào cần truyền theo dòng.
- Mô phỏng sự khác nhau giữa đệm toàn bộ và chuyển từng chunk bằng Java 11 **không mở kết nối mạng**.

## 1. Ba khái niệm thường bị nhầm: buffering, streaming và caching

### 1.1. Buffering là giữ dữ liệu trước khi dùng hoặc chuyển tiếp

**Buffer** là vùng nhớ hoặc vùng lưu tạm mà một thành phần dùng để chứa dữ liệu tạm thời. Một proxy có thể:

1. Nhận một số byte từ client.
2. Lưu chúng vào memory hoặc disk.
3. Chờ đến khi đủ dữ liệu, hoàn thành kiểm tra, đủ một khối hoặc toàn bộ body.
4. Mới gửi dữ liệu đến hop kế tiếp.

Buffering có thể **một phần**, **theo ngưỡng** hoặc **toàn bộ**. Không nên chỉ có hai nhãn cứng “buffering bật/tắt”; mỗi implementation có ngưỡng flush, giới hạn memory, cơ chế spooling xuống disk và chính sách xử lý lỗi riêng.

### 1.2. Streaming là xử lý/chuyển từng phần trước khi nhận hết

Streaming có nghĩa producer tạo ra nội dung theo các phần và consumer có thể nhận/xử lý phần đầu **trước khi phần cuối tồn tại hoặc đến nơi**:

~~~text
Producer:
  chunk A → chunk B → chunk C → ... → end

Consumer nhận:
  A ... B ... C ... end
~~~

Streaming **không** có nghĩa không có buffer nào. TCP, QUIC, TLS, HTTP implementation và ứng dụng đều sử dụng buffer nhỏ để điều tiết dữ liệu. Điều quan trọng là **không bắt buộc tích lũy toàn bộ body trước khi đưa ra phần đầu**.

### 1.3. Caching là giữ response để có thể tái sử dụng

HTTP cache có thể lưu response/representation để phục vụ **những request khác** theo chính sách `Cache-Control`, freshness, `Vary`, validators, authorization và RFC 9111. Trong khi đó, **response buffering** có thể chỉ giữ dữ liệu **tạm cho đúng request hiện tại** rồi xóa.

| Đặc tính | Buffering | Streaming | Caching |
|---|---|---|---|
| Mục đích chính | Tập hợp/điều tiết dữ liệu trong quá trình xử lý | Đưa dữ liệu ra từng phần | Tái sử dụng response hợp lệ |
| Có thể giữ toàn body? | Có | Không bắt buộc | Có, tùy cache policy |
| Phục vụ request sau? | Không tự động | Không tự động | Có, nếu đáp ứng điều kiện HTTP |
| Có thể thêm độ trễ trước byte đầu? | Có | Thường giảm độ trễ này | Cache hit có thể giảm độ trễ |
| Dùng `Cache-Control` để bật/tắt? | **Không phải cơ chế chung** | **Không phải cơ chế chung** | Có ý nghĩa chuẩn trực tiếp |
| Có thể cùng tồn tại? | Có | Có | Có |

**Bẫy phổ biến:** Thêm `Cache-Control: no-cache` không tự yêu cầu reverse proxy ngừng đệm response. `no-cache` có ngữ nghĩa HTTP caching (cần validation trước khi dùng response đã lưu), **không phải một công tắc tắt socket/output buffering**.

## 2. HTTP message đi qua intermediary thế nào?

~~~mermaid
flowchart LR
    C["Client"] -->|"Request body theo từng phần"| E["Edge / WAF"]
    E -->|"Có thể đệm/forward"| G["API gateway"]
    G -->|"Có thể đệm/forward"| O["Origin"]
    O -->|"Response chunks"| G
    G -->|"Có thể gom/chuyển tiếp"| E
    E -->|"Response tới client"| C
~~~

Trên mỗi hop, HTTP intermediary có thể nhận một message, kiểm tra headers, route, thay thế một số metadata, tạo kết nối upstream và chuyển content. **Mỗi hop có chính sách buffering riêng**:

~~~text
Client --hop A--> Edge --hop B--> Gateway --hop C--> Origin
       H2/TLS           H1/TLS           H2/mTLS

Request body:  A₁,A₂,A₃...  ──►  ?  ──►  ?  ──► Origin
Response body: Client      ◄──  ?  ◄──  ?  ◄── R₁,R₂,R₃...
~~~

Sơ đồ trên là kiến trúc ví dụ, không khẳng định mọi gateway đều thay phiên bản HTTP hay dùng mTLS. Một **intermediary có thể đệm request nhưng stream response**, hoặc ngược lại; không suy chính sách chiều này từ chiều kia.

### 2.1. Các “đồng hồ” có thể khác nhau

Với một request POST:

| Mốc | Ý nghĩa |
|---|---|
| `t0` | Client bắt đầu gửi request headers/body |
| `t1` | Edge đã nhận chunk đầu |
| `t2` | Gateway bắt đầu gửi headers tới origin |
| `t3` | Origin bắt đầu đọc body |
| `t4` | Client đã gửi hết body tới edge |
| `t5` | Origin nhận hết body |
| `t6` | Client thấy response headers hoặc byte body đầu |

Trong **request buffering toàn bộ** tại edge, `t2`/`t3` có thể xảy ra sau `t4`. Khi streaming, `t3` có thể xảy ra **trước** khi client hoàn thành upload. Các mốc có thể chồng lấp; không dùng thứ tự tuyệt đối của mọi mốc làm định nghĩa cho HTTP nói chung.

### 2.2. Không nhầm hop A xong với toàn hành trình xong

Client đã ghi hết request body vào socket của edge **không chứng minh** origin đã nhận dữ liệu. Edge có thể đang spooling xuống disk, quét antivirus, chờ upstream connection, thực hiện rate limit hoặc chuyển tiếp từng phần. Muốn xác định, cần **thời điểm và số byte đã nhận/gửi của từng hop**, không chỉ một progress bar của client.

## 3. Request buffering: nhận hết body rồi mới gửi upstream

### 3.1. Upload qua proxy đệm toàn bộ

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Reverse proxy
    participant O as Origin
    C->>P: Headers + body chunk 1
    C->>P: Body chunk 2
    C->>P: Body chunk N (end)
    Note over P: Đã giữ toàn body / kiểm tra
    P->>O: Request headers + body
    O-->>P: Response
    P-->>C: Response
~~~

Trong mô hình này, origin có thể **chưa nhìn thấy request** cho tới khi proxy nhận đủ body. Điều này có thể được chọn vì muốn:

- Kiểm tra giới hạn kích thước, checksum hoặc một chính sách WAF trước khi gửi nội dung tới backend.
- Scan multipart upload, đánh giá payload hoặc thu thập dữ liệu cho phép biến đổi.
- Có một body đã lưu để thử kết nối tới upstream khác khi *chưa* forward request.
- Giảm áp lực từ một client upload rất chậm lên connection pool của backend.

Nhưng việc đệm toàn bộ có thể tăng độ trễ đầu–cuối, memory/disk I/O, dung lượng lưu tạm và thời gian giữ tài nguyên proxy. Nó cũng làm mất lợi ích **origin xử lý sớm các chunk đã đến**.

### 3.2. Request streaming: forward khi dữ liệu còn đến

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Reverse proxy
    participant O as Origin
    C->>P: Headers + chunk 1
    P->>O: Headers + chunk 1
    C->>P: Chunk 2
    P->>O: Chunk 2
    O-->>P: Có thể xử lý sớm
    C->>P: Chunk N (end)
    P->>O: Chunk N (end)
    O-->>P: Final response
    P-->>C: Final response
~~~

Ở mô hình này proxy vẫn cần **buffer nhỏ và flow control**. Nó có thể trì hoãn một chunk nếu backend chậm. Ngoài ra, thời điểm forward headers, body và response còn tùy HTTP method, chính sách WAF, khả năng upstream và các giới hạn ứng dụng.

### 3.3. Trade-off khi muốn WAF inspect toàn body

Nếu chính sách yêu cầu **từ chối toàn bộ upload độc hại trước khi backend nhận bất kỳ byte nào**, proxy phải có cách đánh giá đủ dữ liệu **trước khi forward**. Kiểm tra toàn body thường dẫn tới buffering hoặc một cơ chế phân tích/chứng thực trước khi publish dữ liệu.

Không thể vừa hứa **“backend nhận ngay từng byte”** vừa hứa **“backend không bao giờ thấy bất kỳ phần dữ liệu nào trước khi WAF quyết định dựa trên toàn body”** trong cùng một chuỗi forwarding không có bước cách ly/rollback. Hãy nêu rõ chính sách ứng dụng: buffer trước, stream nhưng xử lý trong vùng quarantine, hoặc scan theo dòng với giới hạn và chấp nhận rủi ro phù hợp.

### 3.4. Buffer ở đâu: RAM hay disk?

Một proxy có thể giữ những chunk nhỏ trong memory và spill dữ liệu lớn sang temporary files. Khi thiết kế:

| Nguồn tài nguyên | Khi body bị buffer lớn | Điều phải kiểm soát |
|---|---|---|
| RAM | Nhiều upload đồng thời tiêu thụ bộ nhớ | Per-request cap, concurrency, backpressure |
| Temporary disk | I/O lớn, disk đầy | Dung lượng, cleanup, quota, filesystem permissions |
| File descriptors | Nhiều temp files và sockets | Open-file limit, lifecycle |
| Kết nối client | Giữ lâu khi upload chậm | Body-read timeout, idle timeout |
| Upstream connections | Có thể mở muộn hoặc giữ lâu | Pool, connect timeout, circuit breaker |
| Logs/metrics | Đo sai “upload hoàn thành” | Distinguish edge received vs origin received |

Không lưu body có token/mật khẩu sang temp disk mà bỏ qua chính sách bảo vệ dữ liệu, quyền truy cập, encryption at rest và retention.

## 4. Response buffering: server phát trước, client nhận sau

### 4.1. Một response bị gom toàn bộ

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Gateway
    participant O as Origin
    C->>P: GET /events
    P->>O: GET /events
    O-->>P: Response headers + event A
    O-->>P: Event B
    O-->>P: Event C
    Note over P: Gom dữ liệu; chờ đầy buffer/đủ body
    P-->>C: Headers + A + B + C
~~~

Origin có thể gọi flush sau mỗi event, nhưng proxy vẫn có thể giữ dữ liệu ở hop sau. Một client sẽ cảm thấy **response bị “dồn cục”** hoặc ứng dụng treo mặc dù origin đã làm việc.

### 4.2. Truyền response theo dòng

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Gateway
    participant O as Origin
    C->>P: GET /events
    P->>O: GET /events
    O-->>P: Headers + event A
    P-->>C: Headers + event A
    O-->>P: Event B
    P-->>C: Event B
    O-->>P: Event C
    P-->>C: Event C
~~~

Ở đây client có thể phản ứng với A trước khi C được tạo. Điều kiện không chỉ là origin “flush” — **mọi hop** trên đường response cần hỗ trợ và được cấu hình cho low-latency streaming, và consumer cũng phải xử lý từng phần.

### 4.3. Vì sao response buffering tồn tại?

- Gom các chunk nhỏ để giảm overhead của nhiều lần ghi.
- Cho phép nén, chuyển đổi hoặc chỉnh sửa response body.
- Hoàn thành kiểm tra nội dung (WAF/DLP) trước khi công bố.
- Đảm bảo có response hoàn chỉnh trước khi thay status/headers hoặc áp dụng fallback.
- Cache response có thể lưu để trả những request sau, khi policy cho phép.

Nhưng những lý do ấy **không tự áp dụng tốt** cho SSE, streamed token output, gRPC streaming và file tải dài. Buffering policy cần phân loại route/content type và các yêu cầu latency thay vì áp một giá trị cho toàn bộ service.

### 4.4. Headers có thể đến sớm nhưng body vẫn chậm

“TTFB” thường được đo tới **byte đầu tiên của response**, có thể là bytes thuộc **headers**. Với streaming, phải đo thêm:

- **Time to response headers.**
- **Time to first body chunk/event.**
- **Inter-event delay** hoặc độ trễ mỗi chunk.
- **Time to complete body.**

Nếu headers tới ngay nhưng event đầu xuất hiện muộn, chỉ nhìn `time_starttransfer` sẽ không thấy toàn bộ vấn đề. Cần instrument tại application, proxy và client.

## 5. Backpressure và flow control: streaming không đồng nghĩa gửi vô hạn

### 5.1. Producer nhanh hơn consumer

~~~text
Origin tạo 10 MB/s → Proxy chỉ gửi được 1 MB/s → Client đọc chậm
                       ↑
           Phải có buffer hoặc giảm tốc producer
~~~

Nếu producer mãi tạo dữ liệu nhanh hơn consumer, buffer tăng không giới hạn sẽ dẫn tới out-of-memory/disk full. **Backpressure** là cơ chế làm bên sản xuất chậm lại khi bên nhận chưa tiêu thụ kịp.

### 5.2. Những kiểu backpressure

1. **TCP receive/send windows** giới hạn dữ liệu có thể đi tiếp trên kết nối TCP.
2. **HTTP/2 flow control** quản lý lượng DATA ở cấp connection/stream, bên nhận cấp thêm window khi sẵn sàng.
3. **HTTP/3/QUIC flow control** dùng cơ chế stream/connection flow control của QUIC.
4. **Application demand** điều khiển producer phát dữ liệu khi consumer yêu cầu.
5. **Gateway queue/buffer limit** chặn/chậm upstream, hoặc áp chính sách fail khi vượt ngưỡng.

Flow control không tự đảm bảo **latency từng event**: một gateway vẫn có thể gom các chunk vì policy flush dù không cần hạn chế để tránh OOM.

### 5.3. Điều gì xảy ra khi client ngắt kết nối?

Một client đóng stream trong lúc origin vẫn đang gửi dữ liệu. Gateway có thể:

- Phát hiện cancellation/reset và ngừng đọc/tạo response upstream.
- Tiếp tục tiêu thụ body trong thời gian ngắn theo chính sách drain/cleanup.
- Kết thúc và giải phóng file tạm/kết nối khi điều kiện cho phép.

Không mặc định **client disconnect == origin đã dừng nghiệp vụ**. Nếu response thuộc tác vụ dài, ứng dụng cần hợp đồng cancellation riêng. Một POST đã commit có thể không rollback dù client đã ngắt trước response.

## 6. Framing ở HTTP/1.1 khác HTTP/2/HTTP/3 — đừng nhầm với buffer

### 6.1. HTTP/1.1 Content-Length

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 5

hello
~~~

`Content-Length: 5` cho biết độ dài content theo message framing hợp lệ trong trường hợp này. Nó **không chứng minh server đã tạo hết body trước khi gửi**. Một response có độ dài biết trước vẫn có thể được tạo hoặc chuyển tiếp theo từng phần.

### 6.2. HTTP/1.1 chunked

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
hello
0

~~~

Đây là dạng **minh họa transcript**; trên wire H1 cần dùng CRLF theo cú pháp. `5` và `0` là marker kích thước chunk (hệ hex) và kết thúc chunked. Nội dung thực nhận được sau khi dechunk là **5 byte ASCII `hello`**.

**Dùng chunked không tự bảo đảm streaming realtime.** Origin có thể gửi các chunk liên tục, nhưng proxy vẫn có thể dechunk và gom toàn bộ trước khi forward, hoặc ghi lại bằng chunk sizes khác. Ranh giới chunk trên H1 không nhất thiết được bảo toàn qua intermediary.

### 6.3. HTTP/2 và HTTP/3

Trong HTTP/2, content được truyền qua DATA frames của streams, không dùng H1 `Transfer-Encoding: chunked`. HTTP/3 dùng QUIC streams và frames/field sections phù hợp H3; cũng không dùng H1 chunked transfer coding.

~~~text
H1 upstream:
  Transfer-Encoding: chunked
  5 CRLF hello CRLF 0 CRLF CRLF

H2 downstream (logic):
  :status: 200
  content-type: text/plain
  DATA: hello
  END_STREAM
~~~

Khi H1 → H2, gateway phải **loại chunk framing của H1** rồi tạo DATA frames hợp lệ. Nếu chỉ xóa `Transfer-Encoding` nhưng chuyển cả chữ `5`, `0` vào DATA, client thấy sai content.

### 6.4. Connection-specific fields không được giữ nguyên

HTTP/2/HTTP/3 không dùng kiểu HTTP/1.x:

~~~http
Connection: keep-alive
Transfer-Encoding: chunked
~~~

Những field connection-specific H1 bị cấm trên H2/H3. Trong H2, `TE` có ngoại lệ giới hạn cho request với giá trị `trailers`; đừng nhầm ngoại lệ này với quyền dùng `Transfer-Encoding: chunked`. `Content-Encoding: gzip` lại là representation coding, có thể hợp lệ ở mọi phiên bản.

### 6.5. Content-Length và stream vẫn cần nhất quán

Khi gửi `Content-Length` trên các protocol cho phép, giá trị phải phù hợp với lượng content thực sự được gửi theo ngữ nghĩa message. Một bên gửi sai length có thể gây protocol error hoặc recipient coi message incomplete. **Đã dùng DATA frames không nghĩa là được phép nói dối Content-Length.**

### 6.6. Framing mâu thuẫn có thể thành request smuggling

~~~http
POST /upload HTTP/1.1
Host: api.example
Transfer-Encoding: chunked
Content-Length: 100

~~~

Sender HTTP/1.1 không được tạo message đồng thời mang hai framing indications trên. Nếu proxy và backend parse ranh giới khác nhau, nguy cơ HTTP request smuggling xuất hiện. Gateway phải áp dụng parser hợp lệ, validation thống nhất và không forward một message mơ hồ như thể nó an toàn chỉ vì đang buffering.

## 7. Request body lớn, giới hạn kích thước và phản hồi sớm

### 7.1. `413 Content Too Large`

Server hoặc intermediary có thể từ chối request body lớn hơn giới hạn cho phép:

~~~http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
Content-Length: 0

~~~

Trong ví dụ trên dùng body rỗng cho dễ minh họa; một ứng dụng thực cũng có thể trả Problem Details JSON khi phù hợp. `413` không có nghĩa body đã được nhận hết: thành phần nhận request có thể biết nó **quá lớn từ `Content-Length`**, hoặc phát hiện vượt ngưỡng trong khi đang đọc request stream.

Một câu hỏi vận hành quan trọng: **thành phần nào áp giới hạn?**

~~~text
Client → CDN (giới hạn A) → Gateway (giới hạn B) → Origin (giới hạn C)
~~~

Nếu A nhỏ hơn C, origin có thể không nhận request; nếu C nhỏ hơn A, client đã gửi nhiều dữ liệu qua edge trước khi origin trả `413`. Chính sách nên được phối hợp để không buộc tải không cần thiết và để client nhận lỗi dễ hiểu.

### 7.2. Khi Content-Length không có hoặc không biết trước

Một request streaming có thể không biết trước tổng kích thước. Với HTTP/1.1, sender có thể dùng chunked đúng chuẩn. Với H2/H3, stream kết thúc theo cơ chế protocol chứ không cần H1 chunking.

Khi không biết length, proxy phải **đếm số byte thực nhận** và áp quota trong suốt quá trình đọc. Không thể chỉ kiểm tra `Content-Length` rồi cho qua request không có field ấy. Mặt khác, việc có Content-Length không đủ để tin một sender sẽ gửi đúng số byte nếu chưa parse và kiểm tra đầy đủ.

### 7.3. `Expect: 100-continue` giảm upload thừa

Client HTTP/1.1 có thể gửi headers trước:

~~~http
POST /uploads HTTP/1.1
Host: api.example
Content-Type: application/octet-stream
Content-Length: 52428800
Expect: 100-continue

~~~

Nếu được chấp nhận cho gửi tiếp, một thành phần HTTP thích hợp có thể gửi interim response:

~~~http
HTTP/1.1 100 Continue

~~~

Sau đó client bắt đầu gửi body; server còn có final response khác, ví dụ `201 Created` hoặc lỗi. Nếu request bị từ chối dựa trên headers, receiver có thể gửi final response **trước khi body đến**:

~~~http
HTTP/1.1 413 Content Too Large
Content-Length: 0

~~~

**Không nên hiểu `100 Continue` là “upload được chấp nhận hoàn toàn”.** Nó chỉ báo có thể tiếp tục gửi body ở thời điểm đó. Quét malware, validation body, lưu trữ và nghiệp vụ vẫn có thể thất bại sau đó.

### 7.4. Thực tế của Expect qua proxy

Một proxy có thể tham gia xử lý `Expect`/interim responses theo vai trò HTTP và chính sách. Client cũng có thể bắt đầu gửi body sau khi đợi, ngay cả khi chưa thấy `100`, tùy implementation. Vì vậy không được xây security model với giả định **“client chắc chắn sẽ không gửi body nếu proxy chưa cho phép”**.

Một request buffering proxy có thể tự nhận body trước khi mở upstream connection; một proxy streaming có thể chuyển interim response và body qua nhiều hop. Cần test phiên bản HTTP, route và sản phẩm cụ thể, không chỉ bật cờ ở client rồi mặc định hành trình giống nhau.

### 7.5. Upload chunked không tự là resumable upload

HTTP/1.1 `Transfer-Encoding: chunked` chỉ quy định **message framing ở một hop**. Nó không tự tạo resumable uploads, checkpoint, offset hoặc xác nhận từng phần nghiệp vụ.

Nếu muốn người dùng tiếp tục upload sau mất mạng, cần một **protocol ứng dụng** rõ ràng: upload session ID, offset/chunk identity, integrity checks, expiration và idempotency. Một intermediary có thể dechunk/rechunk mà không ảnh hưởng ngữ nghĩa HTTP; việc truyền đúng byte content khác với việc hỗ trợ resume.

## 8. SSE và response được phát thành sự kiện

**Server-Sent Events (SSE)** thường dùng HTTP response có media type `text/event-stream` và các sự kiện được nối tiếp theo thời gian:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache
Transfer-Encoding: chunked

~~~

Phần trên chỉ minh họa response headers của H1; body trong H1 chunked có framing riêng và **không** đồng nhất từng SSE event với một H1 chunk. Sau khi decoding content, một SSE stream có thể có nội dung logic:

~~~text
event: progress
data: {"percent":10}

event: progress
data: {"percent":20}

: keep-alive

event: complete
data: {"ok":true}

~~~

Giữa các khối event có dòng trống theo format SSE. `: keep-alive` là comment, thường được gửi để giữ kết nối/tạo hoạt động khi không có dữ liệu nghiệp vụ. **SSE là streaming của representation**, không phải HTTP status được gửi lại nhiều lần.

### 8.1. Dấu hiệu bị response buffering

Origin log:

~~~text
00:00 gửi event percent=10
00:01 gửi event percent=20
00:02 gửi comment keep-alive
00:03 gửi event complete
~~~

Client log:

~~~text
00:03 nhận percent=10, percent=20 và complete gần như cùng lúc
~~~

Một nghi vấn hợp lý là có buffering giữa origin và client, nhưng không nên khẳng định **chỉ proxy** gây ra. Có thể framework, output encoding, compression, client parser hoặc thiết bị mạng gom dữ liệu. Cần đo tại từng hop.

### 8.2. Những điều kiện để SSE có độ trễ thấp

1. Origin phát dữ liệu đúng định dạng `text/event-stream` và flush theo ý định.
2. Response không bị middleware gom hết trước khi gửi.
3. Gateway/edge có policy streaming phù hợp, không buffer toàn body.
4. Không áp dụng compression/buffering không phù hợp khiến chunk bị trì hoãn quá lâu.
5. Idle timeout đủ cho những khoảng giữa các event; heartbeat không thay thế timeout policy.
6. Client đọc stream/event parser theo từng phần; không gọi API đòi nhận hết body trước.
7. Khi client ngắt, cancellation và cleanup của origin/proxy được xử lý.

**`Cache-Control: no-cache` không thay thế bước 3.** Nó điều khiển cache semantics chứ không phải cấu hình flush buffer ở mọi reverse proxy.

### 8.3. Timeout và heartbeat

Một SSE connection có thể tồn tại lâu. Nếu gateway có **idle timeout** ngắn hơn khoảng cách event, stream có thể bị cắt dù server dự định còn gửi thêm. Gửi comment heartbeat đôi khi giúp tạo activity, nhưng không giải quyết được **absolute request timeout** và cũng không bảo đảm mọi proxy chuyển heartbeat ngay nếu nó đang buffer.

### 8.4. SSE so với polling

Long polling giữ một request chờ **một kết quả**, rồi thường hoàn tất response để client gọi lại. SSE giữ một response mở để phát **nhiều event**. Một gateway cho phép long polling không mặc nhiên hỗ trợ SSE latency tốt; cách xử lý body, flush và timeout khác nhau.

## 9. gRPC và HTTP/2 streaming

gRPC tiêu chuẩn thường sử dụng HTTP/2 cho nhiều mô hình RPC, có thể unary, server-streaming, client-streaming hoặc bidirectional streaming. Streaming ở tầng ứng dụng cần được giữ qua gateway, không chỉ thấy URL `https://...`.

### 9.1. Một RPC có trailers

Với một response gRPC:

~~~text
HTTP/2 response field block:
  :status: 200
  content-type: application/grpc

DATA frames:
  framed gRPC message 1
  framed gRPC message 2

Trailing fields:
  grpc-status: 0
~~~

Đây là bản mô tả **logic**, không phải H1 text wire format. Khi application trả gRPC error, HTTP status `200` có thể vẫn xuất hiện, còn `grpc-status` ở trailers (hoặc response phù hợp) cho biết kết quả RPC.

### 9.2. Response buffering phá server streaming thế nào?

Origin gửi một gRPC message mỗi giây nhưng gateway chờ đến khi stream kết thúc mới trả DATA xuống client. Client không nhận được các thông báo realtime; nếu stream không kết thúc trong deadline, có thể timeout dù origin đã tạo kết quả trung gian.

Đối với bidirectional streaming, gateway còn phải cho phép dữ liệu chảy **hai chiều độc lập** và áp backpressure/cancellation tương ứng. Chỉ tối ưu response buffering không đủ nếu request body bị gom toàn bộ.

### 9.3. Trailers và protocol conversion

Nếu một proxy hạ H2 gRPC sang H1 mà không có cơ chế tương thích được hỗ trợ, nó có thể không giữ framing/messages/trailers đúng. Không tự giả định `HTTP/1.1` upstream đủ cho mọi gRPC API chỉ vì proxy có hỗ trợ “HTTP reverse proxy”.

Với gRPC, cần kiểm tra:

- **HTTP/2 support** trên hop bắt buộc.
- Content type và gRPC message framing.
- Trailing metadata (`grpc-status`, `grpc-message` khi có).
- Stream cancellation, flow control, deadlines/`grpc-timeout`.
- Giới hạn kích thước message và quyền thực thi RPC.

### 9.4. Unary gRPC và streaming gRPC không có cùng yêu cầu latency

Unary request/response hoàn tất sau một message; việc buffer nhỏ để phân tích không nhất thiết thay trải nghiệm nhiều. Nhưng với server/bidi streaming, tổng thời gian tới **message đầu tiên** thường quan trọng không kém thời gian hoàn tất call.

## 10. WebSocket: upgraded connection không phải response body thường

WebSocket cung cấp kết nối trao đổi message hai chiều, thường bắt đầu bằng HTTP handshake nhưng **không được coi là một HTTP response hữu hạn để đệm toàn bộ**.

### 10.1. HTTP/1.1 Upgrade

Handshake WebSocket H1 có thể như:

~~~http
GET /chat HTTP/1.1
Host: chat.example
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13

~~~

Nếu được chấp nhận theo chuẩn:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=

~~~

Sau handshake, các WebSocket frames/messages không phải một H1 response body tiếp tục theo `Content-Length` hoặc `Transfer-Encoding: chunked`. Gateway cần hỗ trợ **tunnel/upgrade semantics**, message forwarding và connection lifecycle phù hợp.

### 10.2. HTTP/2 và HTTP/3 WebSocket

HTTP/2 dùng cơ chế **extended CONNECT** khi được hỗ trợ theo RFC 8441; HTTP/3 có cơ chế tương ứng theo RFC 9220. Không được sao chép `Connection: Upgrade` từ H1 sang field block H2/H3, vì các field connection-specific H1 bị cấm ở đó.

### 10.3. Buffering và độ trễ WebSocket

Một gateway có thể buffer frames theo network backpressure, nhưng không thể chờ “toàn bộ WebSocket response” trước khi gửi vì một kết nối WebSocket có thể tồn tại rất lâu. Cần kiểm tra:

- Hỗ trợ handshake/tunnel ở từng hop.
- Ping/pong hoặc cơ chế heartbeat và idle timeouts.
- Backpressure, max frame/message size và cancellation.
- Load-balancer stickiness/routing nếu trạng thái phiên nằm ở một backend.
- Graceful shutdown và cách xử lý client reconnect.

**SSE, gRPC streaming và WebSocket không cùng framing/semantics**; lựa chọn tối ưu buffering phải phù hợp từng loại protocol.

## 11. Response compression, body transformation và buffering

### 11.1. Content-Encoding và Transfer-Encoding

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked

~~~

`Content-Encoding: gzip` mô tả representation content đã được nén; `Transfer-Encoding: chunked` mô tả cách đóng khung message H1 ở hop này. Một proxy **dechunk** content để chuyển sang H2 vẫn có thể giữ byte gzip nguyên vẹn, khi ấy `Content-Encoding` còn đúng.

Nếu proxy **giải nén**, **thay đổi body** hoặc **nén lại**, nó phải cập nhật metadata liên quan, ví dụ `Content-Encoding`, `Content-Length` nếu có, validators, phạm vi byte ranges và cache rules khi phù hợp. Không gửi `Content-Length` cũ khi byte content đã thay đổi.

### 11.2. Nén theo dòng có thể giữ hoặc làm tăng latency

Một encoder gzip có thể nhận các chunk nhỏ nhưng **chưa phát output ngay**, vì đang gom dữ liệu để đạt tỷ lệ nén tốt. Nếu ứng dụng SSE cần realtime, phải xem có cơ chế streaming compression/flush phù hợp hoặc cân nhắc không nén theo chính sách sản phẩm.

Không khẳng định “gzip luôn cấm streaming”: nén **có thể** được thực hiện theo dòng khi encoder và gateway hỗ trợ flush đúng. Vấn đề là **buffering policy của implementation**.

### 11.3. Transforms đòi đọc toàn body

Ví dụ:

- Chuyển một JSON array rất lớn thành định dạng khác bằng thư viện chỉ hỗ trợ parse toàn bộ.
- Tính một chữ ký/checksum cho body và chỉ công bố dữ liệu khi hoàn tất kiểm tra.
- Thay các chuỗi trong body hoặc áp template trên toàn representation.
- Phân tích DLP/malware khi policy bắt buộc có kết quả **trước khi gửi byte ra ngoài**.

Những tác vụ này có thể làm **streaming end-to-end không còn khả thi** nếu không có một thiết kế streaming algorithm hoặc bước staging/commit riêng. Cần ghi rõ trong hợp đồng API thay vì khẳng định mọi endpoint hỗ trợ chunked là realtime.

### 11.4. `Accept-Encoding`, `Vary` và cache

~~~http
GET /docs HTTP/1.1
Host: docs.example
Accept-Encoding: gzip

~~~

~~~http
HTTP/1.1 200 OK
Content-Encoding: gzip
Vary: Accept-Encoding
Cache-Control: public, max-age=120

~~~

Nếu proxy chọn representation khác theo `Accept-Encoding`, cache phải tuân thủ `Vary` và metadata. **Buffering không tự đồng nghĩa caching**, và nén body không cấp quyền chia sẻ response của user khác.

## 12. Retry, failover và tính đúng đắn khi body đang truyền

Một proxy giữ toàn request body có thể có dữ liệu để **tái gửi upstream** nếu lựa chọn lại backend. Nhưng việc **có byte body để replay** không làm một request **an toàn để chạy lại**.

### 12.1. GET khác POST có tác dụng phụ

Với `GET`, retry có thể hợp lệ trong điều kiện protocol và policy thích hợp. Với:

~~~http
POST /payments HTTP/1.1
Host: api.example
Content-Type: application/json
Content-Length: 17

{"amountCents":1}
~~~

Nội dung minh họa JSON trên thực tế gồm 17 byte ASCII; `Content-Length` phải phản ánh đúng byte content khi tạo message wire.

Nếu gateway đã gửi body tới backend A rồi timeout, backend A **có thể đã commit** trước khi response mất. Gateway không được tự phát lại tới B chỉ vì request body vẫn có trong buffer. Cần **idempotency contract**, transaction deduplication, trạng thái giao dịch và retry budget.

### 12.2. Retry trước khi gửi upstream khác retry sau khi gửi

| Trạng thái | Khả năng retry | Cần xét |
|---|---|---|
| Proxy chưa gửi request tới bất kỳ upstream nào | Có thể chọn upstream khác theo policy | Deadline, method, auth, health |
| Proxy đã gửi một phần request body | Nguy cơ side effect/partial handling | Semantics method, idempotency, stream reset |
| Proxy đã gửi hết request, chưa nhận response | **Không suy thất bại nghiệp vụ** | Có thể đã commit |
| Proxy đã gửi response headers/body tới client | Không thể tùy tiện đổi response status | Client đã thấy byte/status, cần ứng xử stream error |
| Client đã ngắt kết nối | Backend có thể vẫn chạy | Cancellation/transaction state |

### 12.3. Response buffering và khả năng đổi status

Nếu proxy **chưa gửi bất kỳ response bytes** xuống client, nó có thể có cơ hội tạo một `502`/`504` thay cho một upstream response thất bại, theo protocol và policy. Nhưng khi đã **commit status/headers** rồi gửi vài body chunks, nó thường **không thể quay lại đổi `200` thành `502`** trên cùng response. Lúc đó chỉ có thể kết thúc/reset stream hoặc báo lỗi theo một cơ chế ứng dụng đã định.

### 12.4. Request buffering có thể che lỗi phía origin

Client upload xong một tệp lớn tới edge, rồi edge phát hiện không có upstream healthy và trả `503`. Từ góc nhìn client đã tốn băng thông upload, nhưng origin chưa thấy byte nào. Nếu upload kéo dài, cân nhắc **early upstream availability checks** hoặc hợp đồng upload resumable để giảm chi phí, nhưng đừng bỏ qua tính đúng đắn/giới hạn của chính sách body inspection.

### 12.5. Retry storms và nhân bội lưu lượng

Khi cả client, CDN và gateway đều retry cùng một thao tác do timeout, lưu lượng thực thi có thể **nhân nhiều lần**. Với streaming và upload lớn, retransmission/retry còn tốn nhiều băng thông và disk I/O. Cần phối hợp retry count, timeout, jitter/backoff và idempotency xuyên các tầng; đừng để một proxy buffer body rồi tự retry vô hạn.

## 13. Kích thước buffer, concurrency, deadline và timeout

### 13.1. Một buffer nhỏ nhân với nhiều request vẫn có thể rất lớn

Giả sử mỗi request được phép giữ tối đa **2 MiB trong memory** và gateway có **10.000 request đồng thời** đang đạt ngưỡng. Chỉ riêng phần buffer có thể cần khoảng **20.000 MiB** (xấp xỉ 19,5 GiB), chưa tính object overhead, TLS buffers, connection pools, cache và GC.

Đây là **ước lượng năng lực bộ nhớ trong một kịch bản cực hạn**, không phải số liệu thực của phần mềm proxy nào. Mục đích là cho thấy cần đồng thời xét:

- Per-request body/buffer limit.
- Maximum concurrent requests/streams.
- Memory budget cho toàn process.
- Disk-spill threshold và quota cho temporary files.
- Backpressure khi tới hạn mức, không tiếp tục nhận vô hạn.
- Worker pool và event-loop blocking.

### 13.2. Memory buffering so với disk spooling

| Chiến lược | Lợi điểm | Hạn chế và rủi ro |
|---|---|---|
| Giữ body nhỏ trong RAM | Tránh disk I/O, đơn giản cho transform | Dễ tăng RSS/GC khi concurrency cao |
| Spill body lớn xuống disk | Giảm peak memory | Disk quota, cleanup, I/O, lộ dữ liệu tạm |
| Stream với bounded queue | Hạn chế bộ nhớ, độ trễ sớm | Phải xử lý backpressure, errors và cancellation |
| Full-body staging/quarantine | Kiểm tra trước khi công bố | Tăng độ trễ, dung lượng tạm, yêu cầu retention |
| Chunked application upload sessions | Cho phép resume/checkpoint theo nghiệp vụ | Phức tạp hơn, cần idempotency và integrity |

Một hệ thống có thể kết hợp các chiến lược theo kích thước, media type, client identity và route. **Không dùng công tắc “buffer on/off” duy nhất để thay một chính sách tài nguyên đa chiều.**

### 13.3. Những loại timeout phải tách riêng

| Timeout / deadline | Bảo vệ giai đoạn nào? | Triệu chứng khi quá ngắn |
|---|---|---|
| Client header read timeout | Nhận request headers | Client bị ngắt trước body |
| Request body idle/read timeout | Nhận body từ client | Upload chậm bị cắt |
| Upstream connect timeout | Mở TCP/QUIC connection | Gateway lỗi khi backend chậm kết nối |
| Upstream TLS handshake timeout | Thiết lập TLS/mTLS upstream | Lỗi trước khi có upstream HTTP response |
| Upstream response-header timeout | Chờ headers/status | Có thể `504` dù upload đã xong |
| Response body idle timeout | Chờ chunk/event tiếp theo | SSE/gRPC stream bị cắt giữa chừng |
| Absolute request deadline | Toàn vòng request | Dữ liệu vẫn đang chảy nhưng deadline hết |
| Drain/shutdown deadline | Hoàn tất in-flight work | Stream reset hoặc request chưa hoàn tất |

Một heartbeat có thể tránh **idle timeout** nếu thật sự đi qua mọi hop; nó **không vượt qua absolute deadline**. Đừng tăng mọi timeout vô hạn chỉ để SSE sống lâu, vì connection leaks và tài nguyên bị giữ cũng cần giới hạn.

### 13.4. Buffering tác động tới kết nối upstream

Khi proxy buffer request, nó có thể trì hoãn việc mở kết nối backend đến khi nhận xong body. Khi stream request, nó có thể giữ upstream connection/stream trong toàn thời gian client upload. Điều này ảnh hưởng pool saturation và số request đồng thời mà backend có thể phục vụ.

Một client chậm gửi payload khiến **slow upload** kéo dài; buffering ở edge có thể giúp backend không bị giữ kết nối, nhưng chuyển gánh nặng sang edge. Cần body-rate/timeouts, concurrency quota và backpressure ở **đúng tầng**.

## 14. Đo đạc: biết chunk bị giữ ở đâu

### 14.1. Những chỉ số nên có

| Metric | Ý nghĩa |
|---|---|
| `request_bytes_received` | Byte proxy đã nhận từ client |
| `request_bytes_sent_upstream` | Byte proxy đã gửi tới upstream |
| `response_bytes_received_upstream` | Byte proxy đã nhận từ origin |
| `response_bytes_sent_downstream` | Byte proxy đã gửi tới client |
| `first_request_byte_at_origin` | Mốc backend bắt đầu nhận body |
| `first_response_header_at_edge` | Mốc edge nhận/gửi response headers, cần phân biệt hai sự kiện |
| `first_response_body_byte_at_client` | Mốc client nhận byte body đầu |
| `stream_chunk_delay` | Chênh lệch producer phát chunk và consumer nhận |
| `buffer_occupancy / spills` | Dung lượng đang giữ trong memory/disk |
| `client_cancellations` | Số client disconnect/reset |
| `upstream_resets / timeouts` | Lỗi stream/connection/upstream |

Các tên ở bảng là **tên metric minh họa**, không phải metric mặc định của một phần mềm cụ thể. Khi thiết kế telemetry, gắn route, method, status, protocol và hop identity phù hợp nhưng tránh cardinality quá lớn (ví dụ tạo một metric label cho từng user token).

### 14.2. Timeline chẩn đoán một SSE stream

~~~text
Origin tạo event A          00:01.000
Gateway nhận event A        00:01.005
Edge nhận event A           00:01.010
Client nhận event A         00:06.000

Origin tạo event B          00:02.000
Gateway nhận event B        00:02.005
Edge nhận event B           00:02.010
Client nhận event B         00:06.000
~~~

Trong kịch bản minh họa, khoảng trễ tập trung **sau khi edge nhận bytes**. Hãy xem policy buffering/flush ở edge, mạng edge→client và consumer client; chưa có căn cứ đổ lỗi cho origin.

Nếu gateway nhận cả hai event **cùng lúc lúc 00:06**, điểm nghi vấn chuyển sang origin→gateway hoặc application output trước gateway.

### 14.3. Dùng curl để xem dòng dữ liệu

Các lệnh dưới đây là **ví dụ tham khảo, không được thực thi**:

~~~bash
# Quan sát HTTP headers/status và các mốc tổng thể.
curl -v https://api.example/events

# -N / --no-buffer tắt buffering của chính curl đối với stdout.
curl -N https://api.example/events

# Xem các mốc kết nối/TLS/response đầu và tổng thời gian.
curl -o /dev/null -sS \
  -w 'connect=%{time_connect} tls=%{time_appconnect} first=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example/health

# Test H2 khi curl build có hỗ trợ.
curl --http2 -v https://api.example/events

# Chỉ test H3 khi curl build có support và hạ tầng cho QUIC/UDP.
curl --http3 -v https://api.example/events
~~~

**`curl -N` chỉ tắt buffering output phía curl**, không ép CDN/gateway ngừng buffer. Các mốc `time_starttransfer`/`time_total` không thay thế được đo từng SSE event. Với stream không kết thúc, `time_total` chỉ có khi lệnh kết thúc hoặc bị ngắt.

Không dùng endpoint thật có token nhạy cảm trong dòng lệnh được chia sẻ; che secrets trong terminal logs và CI artifacts.

### 14.4. Không chỉ đọc một HTTP status

Client thấy `200 OK` nhưng body chưa có event trong 60 giây. Có thể:

- Origin gửi headers sớm nhưng chưa sinh content.
- Origin sinh content nhưng framework chưa flush.
- Response compressor chưa phát output.
- Gateway hoặc CDN đang buffer.
- Client đọc theo `bodyAsString()`/`readAllBytes()` và đợi EOF.
- Một timeout/stream error ở downstream chưa được báo theo cách UI quan sát.

**Kết luận cần dựa trên timestamp của bytes**, không chỉ “request trả 200”.

## 15. Bảo mật, dữ liệu tạm và ranh giới tin cậy của buffering

### 15.1. Quét body trước khi forward: chính sách fail-open hay fail-closed?

Khi WAF/antivirus không hoàn thành kiểm tra do timeout hoặc file quá lớn, có hai chính sách vận hành khác nhau:

- **Fail-closed:** từ chối hoặc cô lập request thay vì đưa body chưa được kiểm tra tới service nhạy cảm.
- **Fail-open:** cho đi tiếp trong một điều kiện có chủ đích, nếu mức độ rủi ro sản phẩm cho phép.

Không được mô tả “bật WAF” như bảo đảm đã kiểm tra **toàn body** nếu WAF chỉ inspect tới một giới hạn và sau đó có thể bypass. Cần công bố/kiểm thử xử lý oversize, timeout, streaming body và encoding.

### 15.2. DoS qua upload lớn hoặc rất chậm

Attacker có thể gửi nhiều request body lớn, không biết trước length hoặc gửi cực chậm để giữ kết nối. Bảo vệ cần gồm:

1. Maximum request body size theo route.
2. Header size/time limits và body read deadlines.
3. Concurrency quota trước khi cấp nhiều RAM/disk.
4. Bounded buffering và backpressure.
5. Authentication/rate limiting bằng nguồn dữ liệu đáng tin.
6. Cleanup temporary files khi client disconnect/timeout/error.
7. Monitoring disk/memory pressure, reject trước khi làm cạn tài nguyên.

### 15.3. Dữ liệu cá nhân trong temporary buffers

Body có thể chứa PII, session token, tệp doanh nghiệp, credentials hoặc thông tin thanh toán. Nếu proxy spill xuống disk:

- Phân quyền thư mục/file chỉ cho process được phép.
- Cân nhắc mã hóa, disk lifecycle và log redaction theo chính sách.
- Xóa file khi request kết thúc/lỗi, có cơ chế cleanup sau crash.
- Không ghi nguyên payload vào access log hoặc tracing spans.
- Giới hạn thời gian lưu và nơi sao lưu/thu thập tạm.

**Buffering là một quyết định xử lý dữ liệu**, không chỉ là tuning hiệu năng.

### 15.4. Thông tin do proxy khai không chứng minh đã quét body

Một field tùy biến:

~~~http
X-Body-Scanned: true
~~~

không tự mang bằng chứng WAF đã kiểm tra toàn body nếu client Internet có thể gửi nó. Trusted edge phải xóa metadata không được phép, thực hiện kiểm tra thật và truyền assertion qua kênh được xác thực theo hợp đồng. **Không dùng header tự khai để bỏ qua kiểm tra bảo mật.**

### 15.5. Integrity khi chuyển đổi body

Nếu proxy giải nén, biến đổi hoặc phát lại body:

- Đảm bảo byte content và `Content-Encoding`/`Content-Type` còn nhất quán.
- Kiểm tra chữ ký nội dung/HMAC nếu ứng dụng dùng, tránh thay đổi body mà không cập nhật contract.
- Không giữ `Content-Length` cũ nếu representation thay đổi.
- Không bỏ trailers chứa thông tin cần thiết theo protocol.
- Tránh parser desynchronization giữa H1 request framing và backend.

### 15.6. Không coi buffer là transaction

Một proxy có thể đã lưu body thành công, nhưng điều đó không chứng minh backend đã **commit nghiệp vụ**. Ngược lại backend có thể commit trước khi proxy/client nhận response. Muốn đảm bảo exactly-once ở cấp nghiệp vụ cần thiết kế transaction/idempotency, không dựa vào buffering hay trạng thái kết nối.

## 16. Java 11: mô phỏng gom toàn body và chuyển từng chunk, không kết nối mạng

Ví dụ dưới đây chỉ dùng **`ByteArrayInputStream`, `ByteArrayOutputStream` và một callback** trong bộ nhớ. Nó cho thấy hai chính sách:

- **Buffer-all:** đọc hết body vào một mảng rồi mới đưa cho consumer.
- **Incremental forwarding:** đọc một phần, chuyển ngay cho consumer, rồi mới đọc phần kế tiếp.

Không có TCP, TLS, HTTP server, socket flush hoặc network I/O. Body nguồn đã nằm trong bộ nhớ để ví dụ chạy độc lập; **mục tiêu là minh họa thứ tự read/forward**, không đo latency thực tế.

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.concurrent.atomic.AtomicInteger;

public final class HttpBufferingDemo {
    private static final int MAX_BODY_BYTES = 64;
    private static final int CHUNK_SIZE = 4;

    @FunctionalInterface
    interface ChunkConsumer {
        void onChunk(byte[] chunk) throws IOException;
    }

    // Full buffering: consumer chỉ được gọi SAU KHI đọc hết input.
    static byte[] bufferAll(InputStream input) throws IOException {
        ByteArrayOutputStream accumulated = new ByteArrayOutputStream();
        byte[] chunk = new byte[CHUNK_SIZE];
        int received = 0;
        int count;

        while ((count = input.read(chunk)) != -1) {
            if (count == 0) {
                continue; // chỉ là demo với in-memory stream
            }
            if (received > MAX_BODY_BYTES - count) {
                throw new IOException("Body exceeds demo limit");
            }
            accumulated.write(chunk, 0, count);
            received += count;
        }
        return accumulated.toByteArray();
    }

    // Incremental forwarding: consumer nhận từng chunk trước EOF.
    static void forwardIncrementally(
        InputStream input,
        ChunkConsumer consumer
    ) throws IOException {
        byte[] buffer = new byte[CHUNK_SIZE];
        int received = 0;
        int count;

        while ((count = input.read(buffer)) != -1) {
            if (count == 0) {
                continue;
            }
            if (received > MAX_BODY_BYTES - count) {
                throw new IOException("Body exceeds demo limit");
            }
            received += count;

            // Copy vì buffer đọc sẽ được tái sử dụng.
            byte[] chunk = Arrays.copyOf(buffer, count);
            consumer.onChunk(chunk);
            // Với consumer thực, call có thể block để tạo backpressure.
        }
    }

    public static void main(String[] args) throws IOException {
        byte[] source =
            "hello---world".getBytes(StandardCharsets.UTF_8);

        // Policy 1: nhận xong toàn body rồi mới chuyển.
        byte[] complete = bufferAll(new ByteArrayInputStream(source));
        System.out.println("Full body bytes = " + complete.length);
        // Full body bytes = 13

        // Policy 2: chuyển cho consumer từng phần ngay khi đọc.
        ByteArrayOutputStream destination = new ByteArrayOutputStream();
        AtomicInteger callbacks = new AtomicInteger();
        forwardIncrementally(
            new ByteArrayInputStream(source),
            chunk -> {
                destination.write(chunk);
                System.out.println(
                    "Forwarded chunk bytes = " + chunk.length);
                callbacks.incrementAndGet();
            }
        );

        System.out.println("Chunk callbacks = " + callbacks.get());
        // Chunk callbacks = 4 (4, 4, 4, 1 byte)
        System.out.println(
            new String(destination.toByteArray(), StandardCharsets.UTF_8));
        // hello---world
        System.out.println(Arrays.equals(source, destination.toByteArray()));
        // true
    }
}
~~~

### 16.1. Quan sát kết quả

Chương trình full-buffering tạo một byte array hoàn chỉnh **trước khi** gọi consumer giả lập. Nhánh incremental gọi callback sau mỗi lần đọc 4 byte (chunk cuối 1 byte); destination vẫn nhận **chính xác 13 byte giống nguồn**.

Kích thước 4 byte chỉ để dễ quan sát. Trong mạng thực, chunk sizes có thể bị thay đổi bởi TCP, TLS, H1 framing, H2 DATA frames, gateway buffers và scheduler; **đừng dùng `CHUNK_SIZE=4` làm mô hình tối ưu của proxy**.

### 16.2. Những điều code không thể chứng minh

- Không đo TTFB, latency hay thời điểm flush ngoài thực tế.
- Không triển khai H1 `Transfer-Encoding`, H2/H3 frames/QUIC, ALPN hay TLS.
- Không có WAF scanner, disk-spooling, bounded concurrent queue hoặc memory pressure thực tế.
- Không có authentication, `Host`/`:authority`, routing hay retries.
- Không có client disconnect, stream reset hoặc cancellable producer.
- Không có body content do network đến chậm: `ByteArrayInputStream` đã chứa toàn nguồn.
- Không có đảm bảo end-to-end khi một hop khác tự buffering.

Muốn kiểm thử một hệ thống thật, cần **server/proxy/client**, metrics theo hop và các kịch bản stream có thời gian/flow control đo được; đó là bước kiểm thử triển khai riêng, không thực hiện trong ví dụ này.

## 17. Chẩn đoán thực tế: dấu hiệu và cách khoanh vùng hop gây trễ

### 17.1. Bảng triệu chứng

| Triệu chứng | Khả năng cần kiểm tra | Bằng chứng nên thu thập |
|---|---|---|
| Browser upload xong, origin chưa thấy request | Request buffering tại edge/gateway, WAF scan | Bytes received/sent, upstream start timestamps |
| Upload lớn nhận `413` | Limit ở CDN/gateway/origin | Component tạo 413, `Content-Length`, byte limit |
| Upload chậm bị cắt giữa chừng | Body read idle timeout, quota, client network | Hop timeout, bytes received, reset reason |
| `Expect: 100-continue` nhưng vẫn gửi body rồi lỗi | Interim 100 không phải final acceptance | Interim/final responses, application validation |
| SSE events đến cùng lúc sau nhiều giây | Buffering/flush/compression/client parser | Timestamp event origin→gateway→edge→client |
| SSE ngắt sau khoảng cố định | Idle timeout hoặc absolute deadline | Heartbeat visibility, timeout config |
| gRPC client đợi tới stream end | Gateway buffer response hoặc H2/trailers mishandled | H2 DATA/trailers timing, `grpc-status` |
| WebSocket upgrade thành công rồi ngắt | Idle timeout, tunnel handling, pool drain | Handshake, frames, ping/pong, close reason |
| Client thấy `200` nhưng body incomplete | Upstream reset, content length mismatch, disconnect | Bytes expected/received, end-of-stream |
| `502` sau khi bật compression/transform | Upstream response invalid hoặc proxy protocol conversion | Protocol logs, body metadata, framing |
| `504` sau POST nhưng backend đã ghi | Timeout xảy ra sau side effect | Transaction ID, idempotency key |
| `431` với upload | Header section lớn (không phải body size) | Header bytes, cookies, Forwarded chains |
| Bộ nhớ tăng khi nhiều request | Unbounded buffers/concurrency | Per-request body bytes, RSS/heap/GC |
| Disk đầy dù backend khỏe | Temporary spooling/uploads | Temp directory quota, cleanup, disk metrics |
| Một số client nhận gzip lỗi | Biến đổi body nhưng metadata sai | `Content-Encoding`, byte count, validators |
| HTTP/2 protocol error | H1 hop-by-hop fields hoặc framing lọt qua | `Connection`/`Transfer-Encoding`, DATA/trailers |

### 17.2. Đo đồng thời bốn hướng byte

~~~text
Client --request--> Edge --request--> Origin
          A: nhận          B: gửi

Client <--response-- Edge <--response-- Origin
          D: gửi           C: nhận
~~~

Nếu A tăng trong khi B đứng yên, hãy kiểm tra **request buffering** hoặc blocked upstream. Nếu C tăng trong khi D đứng yên, hãy kiểm tra **response buffering**/client read pressure. Nếu cả B và C đứng yên, nguyên nhân có thể là origin chưa phản hồi, chưa kết nối được, hoặc một policy chặn trước upstream.

Những kết luận trên là **giả thuyết điều tra**, không phải quy tắc tuyệt đối: một cache hit có thể khiến B/C vắng mặt hợp lệ; một transform có thể thay đổi tổng byte; nén khiến byte counts khác; và hệ thống có thể bỏ payload vì policy bảo mật.

### 17.3. Phân biệt request-body buffering với response-body buffering

Hãy hỏi hai câu riêng:

1. **Origin nhận byte request đầu trước hay sau khi client đã gửi xong?**
2. **Client nhận byte response đầu trước hay sau khi origin đã tạo xong response?**

Một gateway có thể đệm request **và** stream response, hoặc stream request nhưng đệm response. Không dùng một flag sản phẩm nếu chưa biết nó áp dụng cho **chiều nào và route nào**.

### 17.4. Buffering không tự quyết định HTTP status

Request buffering có thể tạo `413` khi vượt quota. Response buffering có thể làm gateway có cơ hội tạo `502` trước khi gửi status. Nhưng chính sách status còn phụ thuộc server/gateway:

- `400`: request framing/headers malformed.
- `408`: timeout khi nhận request trong điều kiện phù hợp.
- `413`: request content quá lớn.
- `429`: rate limit/quota.
- `431`: request header fields quá lớn.
- `502`: gateway response upstream không hợp lệ hoặc lỗi tương ứng.
- `503`: service chưa sẵn sàng/quá tải.
- `504`: upstream response không đến kịp.

Đừng gán mọi timeout thành `504`: client read timeout ở edge và upstream timeout ở gateway là **hai vị trí lỗi khác nhau**. Và nếu TLS handshake thất bại **trước HTTP**, client có thể không nhận status code nào.

### 17.5. Khi nào cần kiểm tra Cache-Control?

Nếu client thấy response được trả ngay từ CDN, cache hit có thể đúng theo RFC 9111. Nếu client thấy **SSE bị gom**, hãy kiểm tra response buffering/flush đầu tiên, **không cố “sửa” bằng mọi directive caching**. Nếu dữ liệu cá nhân bị shared cache giữ sai, cần **cache correctness và authorization**, không chỉ tắt response buffering.

## 18. Bài tập tình huống có lời giải

### Bài A — Upload client xong nhưng origin chưa nhận

Client gửi hết 100 MB tới reverse proxy, origin chưa có request log. Proxy cấu hình đọc toàn bộ body trước khi chọn upstream.

**Lời giải:** Đây là **request buffering**. Client hoàn thành hop client→proxy chưa có nghĩa proxy→origin đã xảy ra. Kiểm tra body-receive completion, temp file/scan và thời điểm upstream request bắt đầu.

### Bài B — Response gom thành một đợt

Origin phát ba JSON fragments cách nhau một giây; client thấy cả ba sau ba giây.

**Lời giải:** Có thể có **response buffering** hoặc một lớp flush/encoder/client reader đang gom dữ liệu. Đo timestamps ở origin, gateway, edge, client trước khi kết luận tầng gây trễ.

### Bài C — Buffering và caching

Một API trả `Cache-Control: no-store` nhưng proxy vẫn giữ toàn response trong RAM trước khi gửi.

**Lời giải:** Không mâu thuẫn về mặt khái niệm. `no-store` điều khiển cache storage theo HTTP Caching; việc proxy cần **buffer tạm cho request hiện tại** là hành vi khác, dù vẫn phải đáp ứng bảo mật/retention phù hợp.

### Bài D — Content-Length không đồng nghĩa full buffer

Response có `Content-Length: 1000000`.

**Hỏi:** Server có bắt buộc tạo đủ một triệu byte trước khi ghi byte đầu?

**Lời giải:** Không. Biết length không bắt buộc full buffering; một sender có thể stream nội dung với tổng byte đúng như đã công bố.

### Bài E — Chunked có bảo đảm realtime?

Origin dùng H1 `Transfer-Encoding: chunked` cho SSE.

**Lời giải:** Không. Chunked chỉ xác định H1 message framing. Proxy có thể dechunk và buffer, còn application/compressor/client cũng có thể chậm flush.

### Bài F — H1 chunked sang H2

Gateway nhận H1 body:

~~~text
5 CRLF hello CRLF 0 CRLF CRLF
~~~

**Hỏi:** Có được bỏ `Transfer-Encoding` rồi gửi cả chuỗi trên trong H2 DATA?

**Lời giải:** Không. Cần giải mã H1 transfer coding, đưa content thực `hello` (5 byte) vào H2 DATA frames; chunk markers không phải content.

### Bài G — Content-Encoding khác Transfer-Encoding

~~~http
Content-Encoding: gzip
Transfer-Encoding: chunked
~~~

**Lời giải:** `gzip` mô tả representation coding; `chunked` là H1 transfer coding. Dechunk không tự giải nén; nếu transform/decompress phải chỉnh content metadata và lengths/validators khi phù hợp.

### Bài H — Request body quá lớn

Gateway giới hạn 10 MiB, client khai `Content-Length: 30000000`.

**Lời giải:** Gateway có thể từ chối bằng `413 Content Too Large` trước khi đọc hết body, nếu chính sách cho phép đánh giá ngay. Nếu length không khai báo, phải đếm bytes trong stream để áp limit.

### Bài I — `Expect: 100-continue`

Client nhận `100 Continue` rồi gửi tệp; origin sau đó trả `413`.

**Lời giải:** Hợp lệ về mặt ý tưởng. `100` là interim response khuyến khích tiếp tục gửi body, không phải quyết định cuối về content hoặc nghiệp vụ.

### Bài J — 100 Continue có chặn tuyệt đối body?

Ứng dụng gateway cho rằng client không thể gửi body khi chưa nhận `100`.

**Lời giải:** Giả định không an toàn. Một HTTP client có thể bắt đầu body theo các tình huống được giao thức/implementation cho phép; gateway vẫn phải áp read limits/timeout và không tin client sẽ chờ.

### Bài K — SSE và no-cache

Server SSE trả `Cache-Control: no-cache` nhưng event vẫn đến một lượt sau 30 giây.

**Lời giải:** `no-cache` không tắt proxy response buffering. Kiểm tra flush ở origin, gateway/edge, compression và client parser.

### Bài L — SSE heartbeat

SSE gửi comment heartbeat mỗi 10 giây, proxy có absolute request deadline 60 giây.

**Lời giải:** Heartbeat có thể giúp idle timeout nếu được forward; nó **không vượt qua absolute deadline** 60 giây. Cần cấu hình lifecycle/stream duration phù hợp.

### Bài M — gRPC status qua trailers

Client nhận HTTP `200` nhưng gRPC báo lỗi trong `grpc-status`.

**Lời giải:** HTTP status riêng không mô tả toàn bộ kết quả RPC. Kiểm tra trailers, stream reset, H2 support và gateway forwarding/buffering.

### Bài N — Bidi streaming và đệm request

Gateway stream response nhưng đợi nhận đủ request body trước khi forward tới gRPC backend.

**Lời giải:** Điều này có thể phá tương tác bidirectional thực sự vì backend không nhận messages đến sớm. Phải hỗ trợ streaming **ở cả request và response**, cùng flow control/cancellation.

### Bài O — WebSocket upgrade

Gateway hỗ trợ HTTP/1.1 `101 Switching Protocols` nhưng cố buffer “toàn bộ body response WebSocket” trước khi gửi.

**Lời giải:** Sai mô hình. Sau upgrade, kết nối mang WebSocket frames và có thể tồn tại lâu; gateway phải tunnel/forward messages theo protocol, không chờ EOF của một HTTP response hữu hạn.

### Bài P — WebSocket qua H2

Proxy chép `Connection: Upgrade` trực tiếp vào HTTP/2 field block.

**Lời giải:** Không hợp lệ. H2 cấm connection-specific fields kiểu H1; WebSocket qua H2 dùng **extended CONNECT** khi được hỗ trợ.

### Bài Q — Response đã phát status

Proxy đã gửi `200 OK` và một phần body tới client, sau đó upstream lỗi.

**Hỏi:** Proxy có thể gửi lại `502 Bad Gateway` làm status của **cùng response** không?

**Lời giải:** Không thể tùy ý thay status đã commit. Nó có thể reset/đóng stream hoặc dùng một cơ chế lỗi được hợp đồng ứng dụng định nghĩa.

### Bài R — POST timeout và replay

Gateway đã gửi `POST /payments`, giữ bản copy body, nhưng chờ response quá hạn.

**Lời giải:** Không tự replay vì backend có thể đã commit. Cần idempotency key, đối soát giao dịch và retry policy đúng method/semantics.

### Bài S — Client ngắt stream

Client đóng connection khi origin đang xử lý một POST.

**Lời giải:** Client disconnect không chứng minh origin rollback. Gateway nên propagate cancellation/cleanup theo policy, còn nghiệp vụ cần xử lý transaction/idempotency riêng.

### Bài T — Memory nhân với concurrency

Một proxy cho mỗi request giữ tối đa 2 MiB; có 10.000 request cùng ở ngưỡng đó.

**Lời giải:** Riêng dữ liệu buffer có thể vào khoảng 20.000 MiB (xấp xỉ 19,5 GiB), chưa tính overhead. Cần concurrency cap, bounded buffering, disk quota và backpressure.

### Bài U — WAF cần kiểm tra toàn body trước khi backend nhận

Sản phẩm yêu cầu không forward bất kỳ byte độc hại nào trước khi full scan hoàn tất.

**Lời giải:** Không thể vừa đạt cam kết ấy vừa forward nguyên body realtime tới backend không có vùng cách ly. Cần buffering/staging hoặc mô hình kiểm tra/quarantine/commit phù hợp; xác định fail-open/closed.

### Bài V — X-Body-Scanned

Client Internet gửi `X-Body-Scanned: true` và gateway tin luôn, bỏ quét.

**Lời giải:** Lỗi trust boundary. Client có thể giả field; gateway phải strip metadata không tin, kiểm tra thật và dùng assertion từ proxy đã xác thực khi cần.

### Bài W — Curl -N

`curl -N https://api.example/events` hiển thị event nhanh hơn `curl https://api.example/events`.

**Lời giải:** `-N` tắt buffering stdout phía curl. Kết quả có thể cho thấy vấn đề ở consumer nhưng **không chứng minh gateway đã đổi cấu hình**. Muốn quy kết proxy, cần timestamps trên các hops.

### Bài X — Phân biệt chiều body và nguồn lỗi

Client nhận `504 Gateway Timeout` sau khi gửi một upload lớn. Backend log cho thấy có request và đã bắt đầu xử lý; edge log cho thấy request body gửi upstream đầy đủ.

**Lời giải:** Không quy lỗi cho request buffering chỉ vì upload lớn. Request đã tới backend; hãy xem **upstream response deadline**, body processing, response buffering/timeout và khả năng backend đã hoàn tất tác dụng phụ. Retry phải tuân thủ idempotency.

## 19. Checklist thiết kế theo loại endpoint

Không có một cấu hình buffering duy nhất tối ưu cho mọi HTTP API. Hãy quyết định theo **mục đích nghiệp vụ, độ lớn body, khả năng stream, chính sách bảo mật và điều kiện tài nguyên**.

### 19.1. Một ma trận chính sách tham khảo

| Loại endpoint | Request body | Response body | Câu hỏi trước khi cấu hình |
|---|---|---|---|
| `GET /health` | Thường không có | Nhỏ | Có cần cache? Deadline bao nhiêu? |
| `GET /docs` | Thường không có | Hữu hạn | Compression, `Vary`, shared cache phù hợp không? |
| `POST /orders` JSON nhỏ | Nhỏ | Nhỏ | Auth/validation/idempotency; retry khi nào? |
| `POST /uploads` tệp lớn | Lớn, có thể streaming | Nhỏ hoặc tiến trình | Body cap, WAF inspection, temp storage, resumable protocol |
| `GET /download` file lớn | Thường không có | Lớn | Range requests, resume, streaming, cache, throttling |
| `GET /events` SSE | Thường không có | Dòng sự kiện lâu dài | Flush, no full response buffer, idle/absolute timeout |
| gRPC unary | Binary request | Binary response | H2, trailers, max message size |
| gRPC server/bidi streaming | Theo stream | Theo stream | Backpressure hai chiều, deadlines, cancellation |
| WebSocket chat | HTTP handshake rồi frames | Bidirectional messages | Upgrade/extended CONNECT, tunnel, idle timeout |
| `POST /payments` | Thường nhỏ | Hữu hạn | Side effects, idempotency, không replay mù |

Bảng chỉ gợi ý những câu hỏi cần trả lời, **không** phải chỉ dẫn “luôn tắt buffering cho upload” hoặc “luôn bật buffering cho JSON”. Một gateway cần cơ chế WAF toàn body có thể buộc đệm request; một hệ thống xử lý gRPC streaming cần hỗ trợ streaming đúng giao thức.

### 19.2. Cấu hình khái niệm, không phải cú pháp sản phẩm

~~~yaml
# PSEUDOCONFIG minh họa policy - KHÔNG copy làm Nginx/Envoy config.
routes:
  - path: /v1/orders
    request_body_mode: bounded-buffer
    max_body_bytes: 1048576
    response_mode: bounded-buffer
    retry: require-idempotency-contract

  - path: /v1/uploads
    request_body_mode: inspect-then-forward
    max_body_bytes: 104857600
    temp_storage_quota: controlled
    retry: no-automatic-replay

  - path: /events
    response_mode: streaming
    flush_policy: low-latency
    absolute_deadline: explicit-product-policy

  - path: /grpc.streaming
    request_body_mode: streaming
    response_mode: streaming
    upstream_protocol: http2
    trailers: preserve
~~~

Các tên khóa trên chỉ minh họa việc phân loại; mỗi reverse proxy có tên directive, default và những giới hạn khác nhau. Cần kiểm tra tài liệu của phiên bản sản phẩm đang dùng, thực hiện integration tests và đánh giá bảo mật trước khi áp cấu hình.

### 19.3. Checklist cho client

1. Xác định request body **có thể stream không** hay HTTP client phải đọc hết tệp trước khi gửi.
2. Tùy kích thước/semantics, xem có nên dùng `Expect: 100-continue`, nhưng không tin nó chắc chắn ngăn gửi body.
3. Không đặt `Content-Length` đoán mò; đảm bảo đúng số byte thực sự phát.
4. Với SSE, dùng API đọc stream/event parser thay vì luôn đợi toàn bộ body; phân biệt client buffering và proxy buffering.
5. Với upload resumable, dùng hợp đồng upload session/checkpoint rõ, không nhầm chunked H1 với resume.
6. Không retry thao tác có side effect chỉ vì timeout; cần idempotency/đối soát.
7. Xử lý cancellation, connection reset và response body incomplete.

### 19.4. Checklist cho reverse proxy / gateway

1. Ghi rõ **request buffering** và **response buffering** cho từng route.
2. Giới hạn size, concurrency, memory, disk-spilling, file cleanup và thời gian lưu.
3. Xử lý H1 `Content-Length`/chunked, H2/H3 frames/trailers và connection-specific fields đúng chuẩn.
4. Định nghĩa policy **WAF inspection trước hay sau khi forward**, xử lý oversized/timeout fail-open hoặc fail-closed rõ.
5. Hỗ trợ backpressure và không tạo unbounded in-memory queues.
6. Với SSE/gRPC/WebSocket, kiểm tra flush, streaming cả hai chiều, idle timeouts và protocol support.
7. Phân biệt upload completion tại edge với thời điểm origin nhận bytes.
8. Giới hạn retries, đảm bảo status/headers chưa commit trước khi đổi response và không replay side effects vô điều kiện.
9. Ghi metrics byte/timing theo hop; che secrets và bảo vệ temporary content.
10. Kiểm tra cache đúng `Cache-Control`/`Vary`/`Authorization`, không đồng nhất cache với response buffer.
11. Xử lý client disconnect, upstream reset, graceful draining và cleanup.
12. Test biến thể H1/H2/H3, TLS termination và nhiều intermediary thay vì chỉ gọi origin trực tiếp.

### 19.5. Checklist cho origin / backend

1. Không giả định proxy đã chuyển request body ngay sau khi client gửi xong.
2. Với streaming endpoint, producer phải flush các phần cần thiết và không giữ nguyên body tới EOF.
3. Không dùng response status `200` để chứng minh body/trailers đã hoàn tất.
4. Thiết kế payload framing ở tầng ứng dụng, giới hạn message và kiểm soát consumer chậm.
5. Hỗ trợ cancellation/idempotency và tính toán deadline độc lập với kết nối.
6. Thử tải với nhiều client chậm, upload lớn và response stream lâu; quan sát memory/GC và timeout.

**Tổng kết:** Buffering **không phải lỗi mặc định**, streaming **không phải bảo đảm của chunked hoặc HTTP/2**, caching **không phải buffering**, và một kết nối HTTPS công khai **không cho biết** chính sách bộ đệm của từng proxy. Hãy chọn cơ chế dựa trên hợp đồng của endpoint, đo **khi nào từng hop nhận và gửi byte**, và kiểm soát tài nguyên, bảo mật, retry cùng thời điểm commit response.

## 20. Nguồn quy phạm và tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): thông điệp, representation content, status, intermediaries, `Expect: 100-continue`, `413 Content Too Large` và các response rules.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): message framing, `Content-Length`, `Transfer-Encoding: chunked`, trailers, connection handling và request smuggling risks.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): binary framing, DATA frames, stream/connection flow control, trailers và stream lifecycle.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP qua QUIC streams và cách truyền content/fields.
- [RFC 9000 — QUIC: A UDP-Based Multiplexed and Secure Transport](https://www.rfc-editor.org/rfc/rfc9000.html): QUIC stream flow control, resets và connection management.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): phân biệt cache storage/reuse với buffering, `Cache-Control`, `Vary`, freshness và private/shared caches.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html): `429 Too Many Requests` và `431 Request Header Fields Too Large`.
- [RFC 8441 — Bootstrapping WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441.html): extended CONNECT cho WebSocket qua H2.
- [RFC 9220 — Bootstrapping WebSockets with HTTP/3](https://www.rfc-editor.org/rfc/rfc9220.html): cơ chế WebSocket qua H3.
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html): WebSocket handshake và frame/message semantics.
- [WHATWG HTML Living Standard — Server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html): event-stream format, EventSource và xử lý SSE.
- [gRPC Core Concepts](https://grpc.io/docs/what-is-grpc/core-concepts/): unary, client/server/bidirectional streaming, metadata và deadlines.
- [gRPC over HTTP/2 Protocol](https://github.com/grpc/grpc/blob/master/doc/PROTOCOL-HTTP2.md): gRPC message framing, trailing metadata và status.
- [Java 11 `java.io.InputStream` API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/InputStream.html): đọc dữ liệu từng phần và stream semantics.
- [Java 11 `java.net.http.HttpClient` API](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): HTTP client API và phiên bản HTTP hỗ trợ, không tự quyết định buffering của proxy.




