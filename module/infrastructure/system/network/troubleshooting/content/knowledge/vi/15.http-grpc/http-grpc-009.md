# Đối chiếu gRPC status, deadline và lỗi HTTP/2

Một API gRPC trả HTTP `200` ở reverse proxy, nhưng client nhận `UNAVAILABLE`. Một lần gọi khác thất bại với `DEADLINE_EXCEEDED` trong khi server log rằng nghiệp vụ đã hoàn tất. Khi kiểm tra capture, người vận hành thấy HTTP/2 `RST_STREAM` và cho rằng đó là gRPC status do ứng dụng trả về. Ba hiện tượng này có thể liên quan nhưng **không đồng nghĩa**: HTTP status, gRPC status, deadline và HTTP/2 stream/connection errors nằm ở các tầng khác nhau.

Đây là bài thuộc chương **HTTP và gRPC** của mô-đun **NETWORK_TROUBLESHOOTING**. Bài hướng dẫn lần theo một RPC từ DNS, IP, TCP/TLS, HTTP/2 đến thông điệp gRPC; kiểm tra status trong headers/trailers, ngân sách thời gian deadline, lỗi reset stream và kết quả phía server. Người học sẽ kết hợp công cụ đo đạc, log và packet capture để khoanh vùng nguyên nhân **thay vì điều chỉnh timeout, route hay proxy theo phỏng đoán**.

> **Ví dụ đều giả định.** `api.example.test` là hostname dành cho tài liệu, `10.20.30.40` là IP nội bộ minh họa. Các tên service, đường dẫn RPC, thời gian và trạng thái trong bài không phải dữ liệu từ hệ thống thật. Chỉ chạy lệnh vào dịch vụ được phép truy cập và không đưa token, metadata bảo mật hay payload nhạy cảm vào log công khai.

## 1. Đọc một RPC theo từng tầng

Trong triển khai phổ biến, native gRPC chạy trên **HTTP/2**, thường được bảo vệ bằng **TLS**. Một request như `example.orders.v1.OrderService/GetOrder` đi qua những thành phần có trách nhiệm khác nhau:

~~~mermaid
flowchart LR
    C["gRPC client"] --> D["DNS / địa chỉ đích"]
    D --> T["TCP và TLS + ALPN h2"]
    T --> H["HTTP/2 stream"]
    H --> P["Gateway / proxy / LB"]
    P --> S["gRPC server handler"]
    S -. "gRPC trailers / response" .-> P
    P -. "HTTP/2 frames" .-> C
~~~

| Tầng | Dữ kiện cần quan sát | Có thể chứng minh điều gì? | Không tự chứng minh |
| --- | --- | --- | --- |
| **DNS** | QNAME, A/AAAA, resolver, IP chọn | Tên đã được phân giải theo view hiện tại | TCP/HTTP/2/gRPC hoạt động |
| **IP / TCP** | Next hop, SYN/SYN-ACK/ACK, RST, retransmission | Đường TCP đến IP:port và trạng thái kết nối | TLS hợp lệ hoặc service method tồn tại |
| **TLS / ALPN** | SNI, chứng chỉ, TLS alert, giao thức ALPN `h2` | TLS tới endpoint và HTTP/2 được thương lượng khi thành công | RPC trả `OK` |
| **HTTP/2** | HEADERS, DATA, trailers, `RST_STREAM`, `GOAWAY` | Stream/connection được tạo, truyền và kết thúc ra sao | Nội dung nghiệp vụ đã thành công |
| **gRPC** | `grpc-status`, `grpc-message`, application message | Kết quả RPC theo mô hình gRPC | Kết quả commit trong DB, trừ khi nghiệp vụ bảo đảm |
| **Ứng dụng/DB** | Request ID, method, logs, transaction ID, side effect | Handler đã làm gì, có commit hay không | Response chắc chắn về tới client |

Một HTTP/2 stream có thể bị ngắt **trước khi server kịp gửi gRPC trailers**. Client vẫn phải biểu diễn thất bại thành một gRPC error cho API của nó, nhưng mã đó có thể được **thư viện suy ra từ lỗi vận chuyển**, chứ không phải `grpc-status` do server ứng dụng viết ra. Đây là một trong những phân biệt quan trọng nhất khi đọc sự cố gRPC.

### Một request native gRPC trông như thế nào?

Ví dụ minh họa ở mức HTTP/2:

~~~text
Client -> Server: HTTP/2 HEADERS
  :method: POST
  :scheme: https
  :authority: api.example.test
  :path: /example.orders.v1.OrderService/GetOrder
  content-type: application/grpc
  te: trailers
  grpc-timeout: 2S                       (nếu client gửi)

Client -> Server: HTTP/2 DATA
  gRPC message framing + payload protobuf (ví dụ)
Client -> Server: END_STREAM sau khi hoàn tất request

Server -> Client: HTTP/2 HEADERS
  :status: 200
  content-type: application/grpc
Server -> Client: HTTP/2 DATA
  gRPC message framing + response
Server -> Client: HTTP/2 trailing HEADERS, END_STREAM
  grpc-status: 0
~~~

Phần DATA của gRPC điển hình có khung thông điệp gồm cờ nén 1 byte, chiều dài thông điệp 4 byte (network byte order) và phần payload. Nó **không phải** JSON body HTTP thông thường dù một công cụ HTTP có thể thấy cùng cổng 443. Với streaming RPC, một HTTP/2 stream có thể mang **nhiều thông điệp gRPC** và tồn tại lâu hơn một request/response unary.

## 2. Vì sao HTTP 200 vẫn có thể là RPC lỗi?

Trong gRPC chuẩn, HTTP status **`:status: 200`** thường cho biết HTTP/2 layer đã phục vụ một gRPC response. **Kết quả ứng dụng của RPC** phải được đọc từ `grpc-status`, thường nằm trong HTTP/2 **trailers**.

~~~text
HTTP/2 HEADERS
  :status: 200
  content-type: application/grpc
HTTP/2 trailing HEADERS + END_STREAM
  grpc-status: 14
  grpc-message: dependency%20unavailable
~~~

Kết quả bên trên là **gRPC `UNAVAILABLE`**, **không phải RPC thành công**, dù HTTP code là 200.

### Hai dạng phản hồi gRPC thường gặp

1. **Headers + DATA + trailers:** server gửi headers ban đầu, tùy trường hợp gửi một hay nhiều gRPC message, rồi kết thúc bằng trailing headers chứa `grpc-status`. Với RPC lỗi, vẫn có thể có DATA trước khi kết thúc, nhất là streaming.
2. **Trailers-only response:** server có thể trả một header block chứa thông tin lỗi gRPC và kết thúc stream ngay, **không có DATA messages**. Công cụ có thể hiển thị mã lỗi ở block headers duy nhất đó thay vì một bộ trailers tách riêng. Không được mặc định mọi RPC bắt buộc có hai bộ HEADERS.

Một response gRPC được diễn giải đúng cần xem **`:status`, `content-type`, `grpc-status`, thông điệp lỗi và việc stream đã kết thúc hợp lệ hay chưa**.

| Quan sát | Diễn giải được phép | Điều chưa nên khẳng định |
| --- | --- | --- |
| HTTP/2 `200`, `grpc-status: 0`, stream hoàn tất | RPC thành công theo giao thức ở endpoint đo | DB chắc chắn đã commit nếu nghiệp vụ không bảo đảm |
| HTTP/2 `200`, `grpc-status: 14` | Endpoint gửi status `UNAVAILABLE`, hoặc một tầng gRPC trước đó tạo status này | TCP chắc chắn đã lỗi |
| HTTP/2 `200`, `grpc-status: 4` | RPC được báo `DEADLINE_EXCEEDED` | Server chắc chắn không làm việc hay không ghi dữ liệu |
| HTTP/2 `200`, **thiếu** `grpc-status`, stream kết thúc bất thường | Response có thể không hoàn chỉnh với chuẩn gRPC | Server thực sự trả `OK` |
| HTTP `502/503/504` từ proxy, không có trailers | Có lỗi tầng HTTP/proxy/transport cần điều tra; thư viện có thể ánh xạ sang gRPC code | Server ứng dụng đã chủ động trả cùng gRPC status |
| HTTP/2 `RST_STREAM` trước trailers | Stream bị reset, có thể do client/server/proxy | Reset code bằng gRPC status code |
| TCP connection bị đóng hoặc HTTP/2 `GOAWAY` | Kết nối bị ảnh hưởng; phạm vi tác động tùy stream và thời điểm | Mọi RPC trên connection đều thất bại như nhau |

Nếu HTTP status **không phải 200**, gRPC client có thể có **quy tắc ánh xạ fallback** từ HTTP status sang gRPC status khi `grpc-status` không hiện diện. Quy tắc này phục vụ khả năng xử lý lỗi trung gian, **không phải** quy luật rằng `HTTP 503 = mọi trường hợp gRPC UNAVAILABLE` hoặc `HTTP 504 = mọi trường hợp DEADLINE_EXCEEDED`. Mã gRPC mà client nhìn thấy còn phụ thuộc thư viện, thời điểm và loại lỗi.

### Vì sao `curl -I` hoặc GET / không phải phép thử gRPC chuẩn?

Native gRPC thông thường dùng `POST` tới path `/package.Service/Method` với `content-type: application/grpc`, dữ liệu đóng khung và HTTP/2 trailers. `curl -I` gửi HEAD hoặc `curl https://host/` gửi GET không có gRPC framing; `HTTP 404` hoặc `405` của những phép thử đó **không chứng minh** method gRPC bị lỗi. Cần dùng **gRPC client thực**, `grpcurl` có schema/reflection, hoặc telemetry từ RPC thật.

## 3. Đọc đúng bảng mã gRPC status

gRPC status có mã số và tên. Bảng dưới đây là nhóm **gRPC status codes**, không phải HTTP status codes và không phải HTTP/2 error codes.

| Mã | Tên gRPC | Ý nghĩa và hướng điều tra |
| ---: | --- | --- |
| **0** | `OK` | RPC được báo thành công |
| **1** | `CANCELLED` | RPC bị hủy; có thể client hủy, context bị cancel, upstream ngắt |
| **2** | `UNKNOWN` | Lỗi không phân loại; có thể exception hoặc chuyển đổi lỗi qua transport |
| **3** | `INVALID_ARGUMENT` | Input không hợp lệ, không phụ thuộc trạng thái hiện tại của hệ thống |
| **4** | `DEADLINE_EXCEEDED` | Deadline của lời gọi đã hết trước khi client nhận kết quả thành công |
| **5** | `NOT_FOUND` | Đối tượng được yêu cầu không tồn tại theo semantics API |
| **6** | `ALREADY_EXISTS` | Đối tượng tạo mới đã tồn tại |
| **7** | `PERMISSION_DENIED` | Được nhận diện nhưng không được phép thực hiện thao tác theo policy |
| **8** | `RESOURCE_EXHAUSTED` | Hết quota, bộ nhớ, giới hạn tài nguyên hoặc rate limit tùy triển khai |
| **9** | `FAILED_PRECONDITION` | Trạng thái hệ thống không đáp ứng tiền điều kiện cho thao tác |
| **10** | `ABORTED` | Giao dịch bị hủy do xung đột/đồng thời; cần xử lý ở mức giao dịch |
| **11** | `OUT_OF_RANGE` | Thao tác vượt phạm vi hợp lệ |
| **12** | `UNIMPLEMENTED` | Method, service hoặc hành vi chưa được hỗ trợ |
| **13** | `INTERNAL` | Lỗi bất biến/nội bộ của hệ thống hoặc quá trình xử lý giao thức |
| **14** | `UNAVAILABLE` | Service tạm thời không thể dùng; có thể do upstream/network/endpoint |
| **15** | `DATA_LOSS` | Dữ liệu mất hoặc hỏng theo semantics của hệ thống |
| **16** | `UNAUTHENTICATED` | Thiếu hoặc không hợp lệ thông tin xác thực |

Không đồng nhất những cặp dễ nhầm:

- **`UNAUTHENTICATED` (16) và `PERMISSION_DENIED` (7):** một bên nói về **xác thực danh tính**, bên kia về **quyền**; HTTP 401/403 chỉ có thể là tín hiệu liên quan khi có gateway.
- **`INVALID_ARGUMENT` (3) và `FAILED_PRECONDITION` (9):** input tự thân không hợp lệ khác điều kiện trạng thái hệ thống chưa đáp ứng.
- **`CANCELLED` (1) và `DEADLINE_EXCEEDED` (4):** client hủy chủ động/context bị hủy khác hết ngân sách deadline; log server có thể ghi CANCELLED khi client đã kết thúc vì deadline.
- **`UNAVAILABLE` (14) và `RESOURCE_EXHAUSTED` (8):** dịch vụ không thể phục vụ tạm thời khác tài nguyên/quota bị giới hạn; cả hai có thể đi qua proxy nhưng cần đúng log và metadata.
- **`DEADLINE_EXCEEDED` (4) và `HTTP 504 Gateway Timeout`:** một là trạng thái gRPC, một là phản hồi HTTP do tầng HTTP/gateway phát ra. Chúng có thể liên quan nhưng không phải cùng một sự kiện bắt buộc.

Mã gRPC do **server ứng dụng trả** khác mã **client thư viện tổng hợp** sau timeout hoặc reset kết nối. Để quy trách nhiệm, cần log từ **cả client và server**, thêm trạng thái proxy hoặc load balancer nếu có.

## 4. Deadline, timeout và cancellation

**Deadline** là hạn chót thời gian mà một client cho phép RPC hoàn tất. Một số SDK cho phép cấu hình timeout tương đối, sau đó lưu một deadline cục bộ; trong một chuỗi lời gọi, deadline/remaining-time budget có thể được truyền tới downstream.

Ví dụ một client được cấu hình deadline **500 ms**:

~~~text
T=0 ms    Client bắt đầu RPC
T=25 ms   Client phân giải DNS, chọn kết nối sẵn có hoặc mở kết nối
T=50 ms   Request bắt đầu tới gateway
T=100 ms  Upstream nhận request, chờ queue
T=450 ms  Handler vẫn xử lý
T=500 ms  Client hết deadline, trả DEADLINE_EXCEEDED
T=540 ms  Server có thể vừa hoàn tất thao tác và ghi log OK
~~~

Điểm cần nhớ: **client hết deadline không chứng minh server không thực hiện side effect**. Server có thể hoàn tất sau khi client ngừng chờ, hoặc đã commit trước khi response bị mất/chậm. Vì vậy retry một lời gọi ghi dữ liệu không có **idempotency key** hoặc cơ chế chống trùng có thể tạo duplicate.

### `grpc-timeout` trên HTTP/2 mang ý nghĩa gì?

Native gRPC có thể gửi header:

~~~text
grpc-timeout: 2S
grpc-timeout: 500m
grpc-timeout: 150u
~~~

Định dạng gồm **1–8 chữ số thập phân** và một đơn vị:

| Đơn vị | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `H` | Giờ | `1H` = 1 giờ |
| `M` | Phút | `2M` = 2 phút |
| `S` | Giây | `2S` = 2 giây |
| `m` | Mili giây | `500m` = 500 ms |
| `u` | Micro giây | `150u` = 150 µs |
| `n` | Nano giây | `1000n` = 1 µs |

Phân biệt chữ **`M` (phút)** với **`m` (mili giây)**. Đây là **timeout tương đối trên wire**, không phải timestamp tuyệt đối của deadline. Khi truyền deadline qua nhiều hop, gRPC framework có thể chuyển sang timeout còn lại, giảm trừ thời gian đã tiêu tốn. Điều này thường giúp giảm ảnh hưởng clock skew nếu thực hiện đúng, nhưng cần kiểm **thư viện, proxy và cấu hình propagation**; không giả định mọi tầng trung gian đều giữ header và ngân sách.

### Deadline khác những timeout nào?

| Giới hạn | Vị trí áp dụng | Điều cần quan sát |
| --- | --- | --- |
| **gRPC deadline** | Client RPC và context liên quan | Deadline/thời gian còn lại, client status, context cancellation |
| **Connection timeout** | DNS/TCP/TLS khi thiết lập kết nối | Có TCP/TLS thành công không? client có connection reuse không? |
| **Proxy request timeout** | Gateway gọi upstream hoặc chờ toàn bộ response | HTTP 504/503, `upstream_reset_reason`, request duration, proxy logs |
| **Idle timeout** | Connection hoặc stream không có activity đủ lâu | HTTP/2 `GOAWAY`, `RST_STREAM`, TCP FIN/RST, proxy timer |
| **Server handler timeout** | Logic ứng dụng, DB, API downstream | Handler log, DB timeout, resource queue |
| **Keepalive / HTTP/2 PING policy** | Kết nối nhàn rỗi hoặc phát ping quá dày | GOAWAY/debug data, keepalive policy, transport logs |

Một lỗi xuất hiện sau **30 giây khá đều** không tự chứng minh gRPC deadline 30 giây: cũng có thể là proxy route timeout, idle timeout, DB statement timeout hoặc client load balancer. Cần ghi **thời lượng và thành phần phát ra lỗi**.

### Cancellation khi client bỏ cuộc

Khi client hủy hoặc deadline hết, gRPC runtime có thể thông báo cancellation cho server qua HTTP/2 stream reset và context ở server. Handler phải kiểm cancellation và kết thúc công việc không cần thiết khi hợp lý, nhưng một thao tác đang chạy trong database hoặc một hệ thống ngoài **không tự động rollback** chỉ vì client không còn chờ. Với streaming, một cancel có thể chấm dứt toàn bộ RPC stream, dù vài message đã truyền thành công trước đó.

## 5. Ví dụ đối chiếu ba loại trạng thái

### Ca 1: HTTP 200 và gRPC UNAVAILABLE

~~~text
Gateway access log:
  :status = 200, content-type = application/grpc
  grpc-status = 14, stream completed normally
Client log:
  code = UNAVAILABLE, method = GetOrder, elapsed_ms = 85
Server gRPC log:
  service dependency unavailable
~~~

**Diễn giải:** HTTP/2 đã chuyển được một phản hồi gRPC, nhưng RPC trả trạng thái lỗi `UNAVAILABLE`. Chỉ nhìn HTTP 200 là bỏ sót dữ kiện. Cần xác định `grpc-status: 14` được tạo ở server ứng dụng hay một tầng gRPC proxy, đối chiếu request ID và log dependency. Không quy lỗi DNS/TCP nếu các lớp đó đã hoàn tất cho chính phiên này.

### Ca 2: HTTP 504 của gateway, không có gRPC trailers

~~~text
Gateway:
  response_code=504, response_flags=upstream_timeout
  grpc-status trailer: absent
Client:
  status=UNAVAILABLE or another library-derived status
Server:
  no completed response observed at gateway
~~~

**Diễn giải:** gateway gặp timeout ở tầng của nó và có thể trả HTTP 504 trước khi nhận gRPC trailers. Không ghi «server trả gRPC DEADLINE_EXCEEDED» nếu chưa thấy `grpc-status: 4` từ server. Các cờ log cụ thể khác nhau theo proxy; phải xem **actual reason** ở proxy, ngưỡng timeout và thời điểm gửi HEADERS/RST.

### Ca 3: Client DEADLINE_EXCEEDED, server ghi OK

~~~text
Client: deadline=300 ms, status=DEADLINE_EXCEEDED, duration=301 ms
Gateway: queue=140 ms, upstream=170 ms
Server: handler duration=170 ms, status=OK
~~~

**Diễn giải:** tổng thời gian từ góc nhìn client có thể vượt deadline dù handler chạy nhanh hơn 300 ms. Cần so timestamp, queue, kết nối, retry, backpressure và overhead. Việc server ghi OK **không bảo đảm client đã nhận response**. Nếu RPC có side effect, phải kiểm transaction/idempotency trước khi retry.

### Ca 4: HTTP/2 RST_STREAM, không có gRPC status từ server

~~~text
Client -> Proxy: gRPC request sent on stream 17
Proxy -> Client: HTTP/2 RST_STREAM, error = CANCEL
Client runtime: RPC aborted / CANCELLED / UNAVAILABLE (tùy tình huống)
Server gRPC trailers: absent in this observed stream
~~~

**Diễn giải:** `CANCEL` là **HTTP/2 error code**, không phải bằng chứng server đã gửi `grpc-status: 1`. Cần xác định **ai gửi reset, vì sao và ở thời điểm nào**; cũng phải xem liệu reset xuất phát từ chính client vì deadline/cancel hay từ proxy khi upstream bị đóng.

## 6. HTTP/2 RST_STREAM, GOAWAY và HTTP status: không trộn mã lỗi

HTTP/2 truyền nhiều **stream** trên cùng một **connection**. Một stream tương ứng với một RPC gRPC trong cách ánh xạ native gRPC thông thường. Các HTTP/2 frame có ý nghĩa khác nhau:

| Frame / sự kiện | Phạm vi | Điều cần hiểu |
| --- | --- | --- |
| `HEADERS` | Stream | Chứa request/response headers hoặc trailing headers, có thể kết thúc stream với `END_STREAM` |
| `DATA` | Stream | Chuyển các byte gRPC message/framing; nhiều DATA frame có thể chứa một hoặc nhiều message |
| `RST_STREAM` | **Một stream** | Kết thúc stream bất thường hoặc chủ động hủy, có HTTP/2 error code |
| `GOAWAY` | **Connection** | Thông báo ngừng tiếp nhận stream mới trên connection; chứa last-stream-ID và error code |
| `WINDOW_UPDATE` | Stream hoặc connection | Cấp thêm quyền gửi theo flow-control window của HTTP/2 |
| `PING` | Connection | Giám sát/duy trì khả năng phản hồi ở tầng HTTP/2 |
| TCP FIN/RST | TCP connection | Đóng hoặc reset kết nối vận chuyển bên dưới, ảnh hưởng các HTTP/2 stream còn dùng connection đó |

**`RST_STREAM` không nhất thiết ngắt mọi RPC khác trên cùng HTTP/2 connection.** Nó tác động stream cụ thể. Ngược lại, một connection bị TCP RST hoặc GOAWAY với lỗi nghiêm trọng có thể ảnh hưởng nhiều RPC hoặc việc mở stream mới.

### 6.1. HTTP/2 error code không phải gRPC status code

| HTTP/2 error code | Giá trị hex | Ngữ cảnh thường cần xét |
| --- | --- | --- |
| `NO_ERROR` | `0x0` | Kết thúc bình thường ở mức giao thức/điều khiển; không tự là gRPC OK |
| `PROTOCOL_ERROR` | `0x1` | Vi phạm quy tắc HTTP/2, frame hoặc protocol handling |
| `INTERNAL_ERROR` | `0x2` | Lỗi triển khai HTTP/2 không xác định thêm |
| `FLOW_CONTROL_ERROR` | `0x3` | Lỗi quy tắc flow control của HTTP/2 |
| `REFUSED_STREAM` | `0x7` | Stream bị từ chối trước khi xử lý theo semantics HTTP/2, cần đối chiếu node/proxy |
| `CANCEL` | `0x8` | Stream được hủy, có thể do client/proxy/server tùy hướng gói |
| `ENHANCE_YOUR_CALM` | `0xb` | Tín hiệu peer cho rằng hành vi/tải quá mức, có thể liên quan ping/quota/policy |

Đây là **mã của HTTP/2**, không được chuyển thẳng `0x8` thành gRPC `RESOURCE_EXHAUSTED (8)` hay `0x1` thành gRPC `CANCELLED (1)`. Tên `CANCEL` của HTTP/2 và `CANCELLED` của gRPC giống ý nghĩa tổng quát nhưng **không đồng nhất về nguồn phát hoặc cách ánh xạ lỗi**.

Khi phân tích một reset:

1. Ghi **stream ID**, connection/5-tuple, timestamp và hướng của `RST_STREAM`.
2. Xác định **điểm phát reset**: client, proxy hay server; cùng một reset có thể được trung gian chuyển thành reset mới trên connection khác.
3. Đọc HTTP/2 error code đúng hệ mã và kiểm liệu có `grpc-status` hoàn chỉnh **trước đó** không.
4. Đối chiếu client deadline/cancellation, proxy timeout, server logs, keepalive, flow-control và network events.

### 6.2. GOAWAY và Last-Stream-ID

Khi peer gửi `GOAWAY`, nó cho biết connection không nên tạo thêm các stream mới, kèm **Last-Stream-ID** là stream ID cao nhất mà peer có thể đã xử lý theo quy tắc HTTP/2. Ví dụ:

~~~text
Server -> Client: GOAWAY
  last_stream_id = 31
  error_code = NO_ERROR
~~~

Điều này có thể là một phần **graceful shutdown/draining connection**, không tự là outage. Stream do client tạo có ID **lớn hơn 31** theo ngữ cảnh đó không được server xử lý theo ngữ nghĩa của GOAWAY và có thể được thử lại trên connection mới theo chính sách. Với stream ID **nhỏ hơn hoặc bằng 31**, GOAWAY **không** xác nhận chúng đều đã hoàn tất thành công; cần xem kết quả/trailers của từng stream. Trước khi retry RPC tạo side effect, phải xem khả năng đã xử lý, idempotency và policy retry của ứng dụng.

Nếu một gateway gửi `GOAWAY` với error code `ENHANCE_YOUR_CALM` và debug data như `too_many_pings` (tùy triển khai), kiểm cấu hình **keepalive/PING interval** của client và server, quota hoặc chống lạm dụng. Không tăng ping frequency nhằm «sửa kết nối nhàn rỗi» nếu thiết bị thực tế đang chủ động từ chối ping quá dày.

### 6.3. HTTP/2 flow control cũng có thể làm RPC chậm

HTTP/2 có **flow control theo stream và connection** với `WINDOW_UPDATE`, khác với:

- **TCP receive window:** năng lực nhận của socket TCP;
- **TCP congestion window:** giới hạn do điều khiển tắc nghẽn;
- **gRPC/ứng dụng:** tốc độ handler, đọc message, queue và deadline.

Nếu HTTP/2 window không được mở do receiver/app không đọc dữ liệu, DATA có thể tạm dừng dù TCP vẫn hoạt động. Với một RPC streaming lớn, backpressure có thể khiến elapsed time tăng và **deadline kết thúc**. Không kết luận nguyên nhân chỉ từ `WINDOW_UPDATE` xuất hiện hay không; cần xem window/state của cả connection và stream, `Recv-Q`, app read rate và metrics bên gửi/nhận.

## 7. gRPC status trong streaming: message thành công chưa phải RPC thành công

Unary RPC thường có một request message và một response message. Với **server streaming**, **client streaming** hoặc **bidirectional streaming**, cùng một stream có thể chuyển nhiều message trước khi có kết quả cuối cùng:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: HEADERS + request
    S-->>C: Response message 1
    S-->>C: Response message 2
    S-->>C: Response message 3
    Note over C,S: Lỗi đọc nguồn dữ liệu hoặc deadline hết
    S-->>C: Trailers grpc-status=13 (INTERNAL)
~~~

Client đã nhận ba message **không có nghĩa RPC kết thúc `OK`**. Kết quả cuối của stream là `INTERNAL` trong ví dụ này. Tùy API, ứng dụng có thể đã xử lý hoặc hiển thị một số dữ liệu trước khi nhận lỗi; nếu yêu cầu tính nguyên tử, logic nghiệp vụ cần tự định nghĩa cách xử lý partial results.

Khi stream được hủy:

- Client có thể gửi `RST_STREAM CANCEL` thay vì chờ server trailers.
- Server có thể biết context bị hủy và dừng tạo message tiếp theo, nhưng các message đã gửi có thể đã tới client.
- Streaming RPC lâu dài cần cân nhắc **deadline toàn RPC**, heartbeat/keepalive, luồng dữ liệu có thực sự đọc tiếp và proxy idle timeout. Không chỉ tăng deadline mà bỏ qua vấn đề reader/producer bị kẹt.

Trong **gRPC-Web**, browser không trực tiếp dùng HTTP/2 native trailers theo cùng cách mọi gRPC client gốc dùng; một số response mã hóa thông tin trailers ở lớp giao thức gRPC-Web. **Không áp dụng máy móc** sơ đồ native gRPC trên HTTP/2 cho gRPC-Web, REST transcoding hoặc một gateway HTTP/1.1.

## 8. Bộ công cụ chẩn đoán: đúng phép thử, đúng tầng

### 8.1. Xác minh DNS, TCP, TLS và ALPN trước khi quy lỗi gRPC

Trên Linux hoặc hệ thống có các công cụ tương ứng:

~~~bash
# Tra địa chỉ thật của endpoint; thay hostname được phép.
dig api.example.test A
dig api.example.test AAAA

# Xem route dự kiến khi biết IP nội bộ được cấp phép kiểm:
ip route get 10.20.30.40

# Chỉ kiểm TCP; không kết luận HTTP/2/gRPC từ nc:
nc -vz -w 3 10.20.30.40 443

# Kiểm TLS, SNI và ALPN h2; output tùy phiên bản OpenSSL:
openssl s_client -connect 10.20.30.40:443 \
  -servername api.example.test -alpn h2 -brief < /dev/null
~~~

**ALPN `h2`** cho biết HTTP/2 được thương lượng qua TLS trên connection thử; nó **không** chứng minh phương thức gRPC tồn tại hay `grpc-status=0`. Nếu kết nối dùng `h2c` (HTTP/2 cleartext) trong môi trường riêng, đó là một thiết kế khác TLS/h2; không tự đổi kết nối production sang plaintext để chẩn đoán. Nếu curl/SDK đang dùng proxy hoặc chọn IPv6/CDN IP khác, phép thử OpenSSL tới IP minh họa không đại diện đầy đủ; phải ghi IP/hostname/SNI/connection thực.

### 8.2. Dùng `grpcurl` để đọc status, headers, trailers

`grpcurl` là công cụ gọi gRPC, có thể dùng **server reflection** hoặc file `.proto`/protoset để biết schema và phương thức. Ví dụ dùng reflection khi server **đã cho phép**:

~~~bash
# Liệt kê các service mà server reflection công bố (nếu được bật).
grpcurl -v -max-time 5 api.example.test:443 list

# Ví dụ gọi một method với schema có sẵn; orders.proto phải là proto
# do người thử sở hữu/có quyền, đúng package/service của endpoint.
grpcurl -v -max-time 5 \
  -import-path ./protos -proto orders.proto \
  -d '{"order_id":"demo-123"}' \
  api.example.test:443 example.orders.v1.OrderService/GetOrder
~~~

`-v` giúp hiển thị thông tin headers, trailers, timing và lỗi theo phiên bản công cụ. `-max-time 5` là một giới hạn thời gian cho phép thử, **không thay thế** việc xác nhận deadline thực của ứng dụng. File `orders.proto` và tên method là **ví dụ**; không tạo/đọc thêm file repo trong nhiệm vụ viết bài này. Nếu server reflection tắt và lệnh `list` thất bại với `UNIMPLEMENTED`, **không có nghĩa API nghiệp vụ không tồn tại**; hãy dùng schema được cung cấp bởi chủ sở hữu dịch vụ.

Nếu server dùng CA doanh nghiệp, dùng CA công khai **được phê duyệt** trong tham số phù hợp, chẳng hạn:

~~~bash
# CA file là chứng chỉ CA tin cậy, KHÔNG phải private key.
grpcurl -v -cacert /path/to/approved-ca.pem \
  -max-time 5 api.example.test:443 list
~~~

Chỉ dùng `-plaintext` với endpoint **cố ý triển khai h2c trong môi trường tin cậy**, khi chủ sở hữu cho phép; không dùng `-insecure` hoặc bỏ qua hostname verification để tuyên bố hệ thống hoạt động an toàn. Nếu RPC cần auth token, lấy theo quy trình bảo mật và không chép token vào tài liệu, ảnh chụp hoặc shell history được chia sẻ.

### 8.3. Thử bằng client thật và trace theo request ID

`grpcurl` thành công không bảo đảm ứng dụng gốc thành công nếu cấu hình khác về:

- Deadline, retry, backoff, connection pool, keepalive và max concurrent streams.
- SNI/`:authority`, service mesh, mTLS và CA trust store.
- DNS resolver, load balancing, proxy, source IP hoặc route.
- Metadata/call credentials, compression, message-size limits và schema.
- Streaming read/write, flow-control, server interceptors.

Khi có một RPC cụ thể bị lỗi, ưu tiên **log RPC thực** có method, peer, elapsed, deadline, mã gRPC, thông tin HTTP/2/transport và trace/request ID được phát từ client. Công cụ đối chứng nên thay đổi **một biến mỗi lần**.

### 8.4. Windows: xác minh tầng transport, không lẫn với gRPC

~~~powershell
# DNS/port là hai phép đo riêng:
Resolve-DnsName -Name api.example.test -Type A
Test-NetConnection -ComputerName api.example.test -Port 443 -InformationLevel Detailed

# Nếu curl.exe có hỗ trợ HTTP/2, chỉ xem TLS/HTTP2, chưa phải gRPC:
curl.exe --http2 -v --connect-timeout 5 --max-time 15 https://api.example.test/
~~~

Trên Windows PowerShell 5.1, `curl` có thể là alias của `Invoke-WebRequest`; `curl.exe` gọi binary curl. HTTP/2 được thương lượng không có nghĩa URL `/` là gRPC method. Muốn đọc gRPC status, dùng `grpcurl` có schema hoặc instrument client SDK. Nếu gateway chỉ hỗ trợ native gRPC mà phép GET trả `404`/`405`, đó không đủ chứng minh RPC gRPC thực sự bị lỗi.

## 9. Đọc packet capture HTTP/2 và giới hạn của TLS

Ở host được phép capture:

~~~bash
# Bắt có giới hạn để đối chiếu SYN, FIN/RST và thời điểm TCP/TLS.
sudo tcpdump -ni eth0 -c 120 \
  'host 10.20.30.40 and tcp port 443'
~~~

Trong Wireshark, khi đã có dữ liệu HTTP/2 **được giải mã theo cách hợp lệ** hoặc kết nối h2c:

~~~text
http2
http2.streamid == 17
http2.type == 3
http2.type == 7
tcp.analysis.retransmission
tcp.flags.reset == 1
~~~

Các bộ lọc tham khảo lần lượt chọn HTTP/2, stream ID cụ thể, frame type `RST_STREAM` (3), frame type `GOAWAY` (7), TCP retransmission và TCP RST. Trường/khả năng dissector có thể khác theo bản Wireshark và dạng capture. **Không** nhầm TCP RST với HTTP/2 RST_STREAM; chúng nằm ở hai tầng khác nhau.

**TLS làm HTTP/2 headers, DATA và trailers không đọc được trong pcap thụ động thông thường.** Một trace chỉ thấy TCP/TLS record không thể chứng minh server có `grpc-status: 14` hoặc đã gửi `RST_STREAM`. Cần lấy các sự kiện từ client/server HTTP/2 stack, logs ở điểm terminate TLS hoặc cơ chế giải mã được **cấp phép**. Trên kết nối QUIC/HTTP/3, không áp dụng filter HTTP/2 cho UDP/443.

Khi đọc frame đã giải mã, theo dõi:

1. **Connection/stream ID:** HTTP/2 multiplex nhiều RPC trong một TCP connection; xác định đúng stream.
2. **HEADERS đầu:** `:status`, `content-type`, `:path`, `:authority`, `grpc-timeout` ở phía request.
3. **DATA:** thời điểm gửi/nhận, có bị dừng vì flow control hoặc reset không; nội dung protobuf có thể không cần giải mã để khoanh vùng vận chuyển.
4. **Trailing HEADERS:** `grpc-status`, `grpc-message`, `END_STREAM`; thiếu trailers là dữ kiện khi stream bị ngắt.
5. **RST_STREAM/GOAWAY:** error code, hướng, timestamp, last-stream-ID, connection shutdown và log tương ứng.
6. **Lỗi TCP/TLS:** retransmission, FIN/RST, TLS alert, ALPN h2 và thay đổi địa chỉ endpoint.

Không tự ý thu private key hoặc bật `SSLKEYLOGFILE` trong môi trường nhạy cảm để «cho Wireshark nhìn được gRPC». Trace và log có thể lộ hostname, metadata, định danh phiên, token hoặc protobuf payload; phải giới hạn quyền, thời gian và bảo vệ dữ liệu.

## 10. Nối log ba phía để xác định ai phát lỗi

Tối thiểu cần **client, proxy/gateway và server** (nếu có nhiều proxy, ghi cả từng hop). Mỗi lớp có thể dùng mã lỗi riêng, nên hãy ghép bằng **request/trace ID**, service/method, peer address, stream/connection identifier nếu có và timestamp cùng múi giờ.

| Điểm | Trường quan trọng | Câu hỏi được trả lời |
| --- | --- | --- |
| **Client SDK** | Method, start/end time, deadline, status code, elapsed, peer, retry attempt, trace ID | Client quyết định hoàn tất hay hết deadline khi nào? |
| **Edge proxy/ingress** | HTTP status, gRPC status nếu quan sát được, upstream host, response flags, reset reason, total/upstream duration | Proxy trả HTTP 504, reset stream, hay chỉ chuyển gRPC error? |
| **Service gRPC** | Method, handler start/end, gRPC server status, context cancelled, queue latency, messages sent | Handler đã chạy/hoàn tất tới đâu? |
| **Downstream/DB** | Query timeout, queue, resource limit, transaction commit/rollback, correlation ID | Có side effect hoặc nút thắt downstream không? |
| **Network/TLS** | IP/source, TCP reset/retransmission, ALPN h2, connection lifetime | Lỗi từ đường vận chuyển hay application-level? |

Các trường log như `response_flags`, `upstream_reset_reason` hoặc `grpc_status` **tùy sản phẩm và cấu hình**; không giả định tất cả proxy đều phát chúng. Mỗi hop có thể tạo một HTTP/2 stream riêng, ID stream khác nhau và thậm chí kết nối upstream khác. **Không ghép hai stream bằng stream ID đơn lẻ** khi đi qua proxy.

### So sánh thời gian và deadline đúng cách

~~~text
Client:   request start T0, deadline T0+800 ms, end T0+801 ms
Proxy:    queue 350 ms, upstream latency 420 ms, response partial
Server:   handler 400 ms, returns OK at server's timestamp
~~~

So sánh số đo **relative duration** trước khi trừ timestamp giữa các máy chưa đồng bộ đồng hồ. Log client có thể bao gồm thời gian chờ queue, DNS, mở connection, TLS, retry hoặc interceptor; handler duration ở server **không** đo toàn bộ vòng đời từ góc nhìn client. Với deadline propagation, kiểm remaining budget ở mỗi hop nếu telemetry có. Nếu server báo `CANCELLED` ở context trong khi client báo `DEADLINE_EXCEEDED`, hai trạng thái **có thể cùng đúng**: deadline hết ở client làm hủy RPC đang chạy tại server.

### Các cặp quan sát dễ đánh lừa

| Client | Proxy | Server | Hướng phân tích trước |
| --- | --- | --- | --- |
| `UNAVAILABLE` | HTTP `200`, `grpc-status 14` | Handler `UNAVAILABLE` | Lỗi nghiệp vụ/dependency gRPC; chưa kết luận mạng đứt |
| `DEADLINE_EXCEEDED` | Proxy chưa hết timeout | Handler `OK` nhưng kết thúc muộn | Deadline client, queue, propagation, response late/side effect |
| `UNAVAILABLE` | HTTP `503`, thiếu gRPC trailers | Không thấy request | Routing endpoint, connection pool, gateway/upstream transport |
| `CANCELLED` | `RST_STREAM CANCEL` từ client | Context cancelled | Client hủy chủ động, deadline hoặc interceptor |
| `INTERNAL` | Reset stream/connection bất thường | Handler không phát trailers | Transport/proxy/HTTP2 framing trước khi quy lỗi app |
| `RESOURCE_EXHAUSTED` | HTTP 200, gRPC trailers code 8 | Log quota/memory limit | Quota, giới hạn message, queue hoặc tài nguyên server |

**Nếu server không có log request**, điều đó chưa chứng minh server không nhận gói: có thể log sampling, log xảy ra ở interceptor khác, timeout trước handler, hoặc định danh trace không được truyền. Khi quan trọng, đối chiếu ingress/egress counters và capture theo đúng node.

## 11. Cây quyết định phân biệt gRPC status, deadline và HTTP/2

~~~mermaid
flowchart TD
    A["Ghi method, hostname/IP, client status, deadline và thời điểm"] --> B{"DNS, TCP/TLS và ALPN h2 hợp lệ?"}
    B -- "Không" --> C["Điều tra DNS, route, firewall, cert, SNI, ALPN"]
    B -- "Có" --> D{"Có HTTP/2 response hoàn chỉnh với grpc-status?"}
    D -- "Có" --> E{"grpc-status bằng 0?"}
    E -- "Có" --> F["Xác nhận RPC OK; kiểm yêu cầu nghiệp vụ nếu còn lỗi"]
    E -- "Không" --> G["Phân loại gRPC code, xem server/interceptor/dependency logs"]
    D -- "Không" --> H{"Thấy HTTP 502/503/504, RST_STREAM, GOAWAY hoặc TCP reset?"}
    H -- "Có" --> I["Ghi frame/error code, hướng, proxy reason, connection/stream"]
    H -- "Không" --> J["Kiểm stream chưa END_STREAM, missing trailers, timeout/flow control"]
    G --> K{"Client có hết deadline hoặc cancel?"}
    I --> K
    J --> K
    K -- "Có" --> L["Đối chiếu deadline, queue, upstream time, side effect và retry"]
    K -- "Không" --> M["Tiếp tục khoanh vùng transport, upstream và ứng dụng"]
    C --> N["Tái hiện có kiểm soát và đối chiếu log/capture"]
    L --> N
    M --> N
~~~

Thực hiện theo thứ tự:

1. **Xác định đúng RPC:** service/method, loại unary/streaming, payload kích thước tương đối, metadata không nhạy cảm, URL/authority và deadline thực do client đặt.
2. **Xác nhận địa chỉ và kết nối:** DNS A/AAAA, source IP, proxy, TCP/TLS, SNI/ALPN `h2`; nếu fail ở đây thì chưa được gọi là lỗi `grpc-status` do server.
3. **Xem kết thúc HTTP/2:** có `:status`, `content-type: application/grpc`, trailing `grpc-status`, `END_STREAM` không? Có reset stream/connection không?
4. **Phân tách hệ mã:** HTTP `:status`, số `grpc-status`, HTTP/2 error code/GOAWAY, status client SDK và code trong log ứng dụng — **ghi riêng từng trường**.
5. **So mốc deadline:** lúc bắt đầu, remaining time, queue/proxy/backend duration, client end; nếu có cancellation, xác định nơi hủy đầu tiên.
6. **Theo chuỗi dependency:** nếu handler chạy, kiểm downstream DB/API/cache, resource queue và side effect; nếu handler không chạy, kiểm ingress/proxy/routing/stream.
7. **Tạo đối chứng:** cùng method và request với deadline phù hợp được phê duyệt, cùng route; nếu đổi deadline, chỉ kết luận timeout liên quan sau khi đã đo cụ thể chặng chậm, không xem tăng timeout là sửa gốc.
8. **Kiểm sau thay đổi:** đủ HTTP/2 trailers, gRPC status mong đợi, latency phân vị, tỷ lệ errors, số connection resets/GOAWAY, tình trạng retries và side effect.

## 12. Bảy tình huống thực tế và cách suy luận

### Ca A — Edge HTTP 200, client báo gRPC UNAVAILABLE

**Triệu chứng:** dashboard HTTP của ingress ghi đa số request là `200`, nhưng gRPC client tăng `UNAVAILABLE`.

**Bằng chứng giả định:** log có `:status: 200`, `grpc-status: 14`, `END_STREAM` và server interceptor ghi một downstream trả lỗi. Client cũng nhận code 14 đúng request ID.

**Nhận định:** HTTP/2 transport có thể hoàn thành bình thường trong khi server hoặc gRPC proxy chủ động trả **gRPC UNAVAILABLE**. Cần chuyển điều tra sang phụ thuộc hoặc xử lý RPC, không dùng HTTP 200 làm bằng chứng nghiệp vụ thành công. Hệ thống monitoring phải ghi **gRPC status** bên cạnh HTTP status.

### Ca B — HTTP 504 khi gateway timeout, client chỉ thấy lỗi gRPC

**Triệu chứng:** client gọi GetOrder báo lỗi sau khoảng 15 giây; gateway log HTTP `504`, không có `grpc-status` trong response nó phát.

**Bằng chứng giả định:** proxy ghi upstream request timeout đúng 15 giây, server handler đôi khi vẫn đang chạy; thư viện client hiển thị một gRPC status tổng hợp khác với server log.

**Nhận định:** nơi đầu tiên cần kiểm là **gateway timeout và upstream duration**, không suy server đã trả `DEADLINE_EXCEEDED`. Kiểm cấu hình timeout ở gateway, tình trạng queue/connection pool và khả năng server bị chậm. Ghi rõ mã gRPC của client là **diễn giải lỗi nhận được**, không nhất thiết là `grpc-status` của backend.

### Ca C — Client hết deadline nhưng yêu cầu ghi đã được commit

**Triệu chứng:** client gọi CreatePayment với deadline 300 ms, nhận `DEADLINE_EXCEEDED` và tự retry; phía backend ghi hai khoản thanh toán.

**Bằng chứng giả định:** request đầu tiên có transaction ID X commit trước hoặc ngay sau thời điểm client hết hạn, response không tới đúng lúc; retry dùng request ID mới và tạo transaction Y.

**Nhận định:** timeout là **không biết kết quả từ góc nhìn client**, không bảo đảm side effect đã được rollback. Hướng xử lý gồm **idempotency key**, kiểm tra trạng thái giao dịch trước retry, và propagation/cancellation phù hợp với khả năng rollback của downstream. Không chỉ tăng timeout để né duplicate; cần bảo đảm semantic của thao tác.

### Ca D — RST_STREAM CANCEL từ client do màn hình người dùng đóng

**Triệu chứng:** server ghi `CANCELLED` và gateway ghi HTTP/2 `RST_STREAM CANCEL`. Một nhóm lập tức nghi firewall cắt kết nối.

**Bằng chứng giả định:** frontend rời trang, client SDK hủy context trước lúc server log, trên transport có reset **từ phía client** cho đúng stream; các RPC khác cùng connection vẫn thành công.

**Nhận định:** phù hợp **client-initiated cancellation**. Kiểm lifecycle của UI/SDK và sự kiện hủy thay vì thay firewall. Nếu hủy là hành vi người dùng dự kiến, không gộp mọi status `CANCELLED` thành lỗi dịch vụ.

### Ca E — GOAWAY khi triển khai lại gateway

**Triệu chứng:** gRPC client thỉnh thoảng log `GOAWAY` trong lúc cập nhật gateway; một số RPC retry và thành công.

**Bằng chứng giả định:** gateway đang drain connection gửi GOAWAY `NO_ERROR`, client mở connection mới. Stream cao hơn Last-Stream-ID chưa được xử lý ở connection cũ, các stream đang chạy có trạng thái riêng.

**Nhận định:** có thể là **graceful draining bình thường**, không phải outage. Kiểm số RPC thực sự fail, trạng thái trailers, thời điểm thiết lập connection mới và retry an toàn. Không quy mọi GOAWAY là lỗi; cũng không xem GOAWAY NO_ERROR là bằng chứng tất cả RPC đã thành công.

### Ca F — Streaming RPC bị treo vì HTTP/2 flow control

**Triệu chứng:** một stream trả message ban đầu rồi dừng; sau deadline dài client báo `DEADLINE_EXCEEDED`. TCP vẫn ESTABLISHED, không có retransmission đáng kể.

**Bằng chứng giả định:** receiver không đọc message đúng tốc độ; HTTP/2 stream window cạn, ứng dụng downstream bị khóa queue. Khi reader hoạt động lại, có `WINDOW_UPDATE` và DATA tiếp tục nếu deadline chưa hết.

**Nhận định:** cần kiểm **flow-control window của HTTP/2 và application backpressure**, không suy là packet loss TCP. Phân biệt HTTP/2 `WINDOW_UPDATE` với TCP receive window và log queue/read rate. Tăng deadline chỉ che nút thắt khi consumer vẫn không xử lý kịp.

### Ca G — gRPC-Web hoạt động trong browser, native gRPC thất bại qua proxy

**Triệu chứng:** một ứng dụng web dùng gRPC-Web gọi thành công qua gateway, trong khi native gRPC client tới cùng hostname báo `UNAVAILABLE` hoặc protocol error.

**Bằng chứng giả định:** gateway có rule xử lý gRPC-Web trên HTTP/1.1/HTTP/2, nhưng route native gRPC không giữ đúng HTTP/2 và trailers tới upstream; ALPN hoặc mapping `:authority` khác.

**Nhận định:** **gRPC-Web không tương đương native gRPC**. Kiểm protocol ở từng hop, TLS ALPN, HTTP/2 end-to-end/h2c nếu được thiết kế, content-type, native gRPC framing và trailers. Không dùng một browser call thành công để kết luận tuyến native gRPC đã đúng.

## 13. Bài tập tự đánh giá kèm đáp án

| Quan sát | Câu hỏi | Đáp án có căn cứ |
| --- | --- | --- |
| HTTP `:status=200`, `grpc-status=14` | RPC thành công? | **Không**. `14 = UNAVAILABLE`; HTTP 200 chỉ là tín hiệu HTTP |
| HTTP `:status=200`, `grpc-status=0`, trailers hoàn chỉnh | Có thể ghi gRPC OK? | **Có** ở mức gRPC của endpoint đo; vẫn có thể cần xác minh nghiệp vụ |
| HTTP `503` của proxy, không có gRPC trailers | Server chắc chắn đã trả gRPC `UNAVAILABLE`? | **Không**; cần proxy/upstream logs và fallback mapping nếu có |
| `RST_STREAM error=0x8` | Có phải gRPC code 8 `RESOURCE_EXHAUSTED`? | **Không**; HTTP/2 `0x8 = CANCEL` |
| `GOAWAY NO_ERROR` với last-stream-ID 31 | Mọi stream ≤31 đã thành công? | **Không**; phải kiểm từng stream và status cuối |
| Client `DEADLINE_EXCEEDED`, server log `OK` | Hai log mâu thuẫn? | Không nhất thiết. Response có thể quá muộn; server đã hoàn tất sau client timeout |
| Client gửi `grpc-timeout: 500m` | 500 phút? | **Không**; `m = milliseconds`, tức 500 ms |
| Client gửi `grpc-timeout: 2M` | 2 mili giây? | **Không**; `M = minutes`, tức 2 phút |
| Server streaming gửi ba message rồi `grpc-status=13` | RPC thành công vì đã có dữ liệu? | **Không**; status cuối là `INTERNAL`, đã có partial messages |
| Browser gọi gRPC-Web tốt nhưng grpcurl native thất bại | Có chứng minh server gRPC hỏng? | **Chưa**; có thể do gRPC-Web translation, HTTP/2 path, auth hoặc ALPN |
| TCP handshake và ALPN h2 thành công | Có thể kết luận method GetOrder trả OK? | **Không**; mới tới tầng transport/protocol |
| gRPC `RESOURCE_EXHAUSTED` kèm log quota | Nên tăng TCP receive buffer? | **Chưa có căn cứ**; điều tra quota/limits và rate policy |
| Proxy có `RST_STREAM CANCEL` gửi về client | Client chắc chắn chủ động hủy? | **Không**; xem hướng reset và lý do ở proxy, upstream và client |
| RPC write timeout rồi client retry gây trùng | Nên sửa gì? | Xem idempotency, transaction state, safe retry và deadline |
| Stream không có `grpc-status` nhưng HTTP 200 | Được coi là OK? | **Không**; thiếu status kết thúc gRPC hợp lệ cần điều tra |

### Bài tập phân tích log

**Bài A — Cặp status khác nhau.** Client báo `UNAVAILABLE`; proxy trả HTTP 503, server không thấy handler invocation. Đâu là ba giả thuyết cần xác minh?

**Gợi ý:** proxy không kết nối được upstream vì service discovery/route; connection pool hết hoặc upstream reset; proxy policy/quota từ chối. Kiểm upstream peer, response flags, route, TCP/TLS/HTTP2 và counters. Không giả định server đã sinh `grpc-status: 14`.

**Bài B — Hai đồng hồ.** Client bắt đầu lúc 10:00:00.000, deadline 800 ms, hết hạn đúng 800 ms. Server log handler chạy 550 ms và `OK`, nhưng không có timestamp đồng bộ giữa hai máy. Có chứng minh được gói bị mất không?

**Gợi ý:** chưa. So relative duration, proxy queue, connection setup, thời gian gửi response, clock skew và client end; đọc transport logs để xác nhận đường phản hồi. Deadline bao trùm nhiều chặng hơn handler time.

**Bài C — Hai loại reset.** Một capture có TCP `RST`, log HTTP/2 ghi `RST_STREAM CANCEL` ở RPC khác. Có được gộp hai sự kiện thành cùng lỗi?

**Gợi ý:** không. TCP RST kết thúc connection, HTTP/2 RST_STREAM tác động một stream. Phải ghép TCP 5-tuple/connection, stream ID, timestamp và hướng của từng sự kiện trước khi xác định quan hệ.

## 14. Mẫu biên bản điều tra gRPC theo chuỗi bằng chứng

~~~text
Thời điểm và timezone; các host có đồng bộ đồng hồ không:
Client, SDK/TLS backend/phiên bản, service/method, unary hay streaming:
Hostname/SNI/:authority, A/AAAA, IP nguồn và IP đích thực:
Transport: TCP/TLS/ALPN h2 hay h2c đã được thiết kế, proxy/LB:
Deadline client, grpc-timeout trên wire, thời gian còn lại từng hop:
Request/trace ID; retry attempt, idempotency key (không lộ bí mật):
Client gRPC status, message, elapsed và loại lỗi thư viện:
HTTP/2 :status, content-type, grpc-status trailers (nếu có):
HTTP/2 stream ID, RST_STREAM error/direction, GOAWAY last-stream-ID:
Proxy HTTP status, response flags, upstream reset reason, duration:
Server handler start/end, server gRPC status, context cancellation:
Downstream timeout, DB/queue/commit hoặc side effect:
Packet capture/log có quyền: TLS/TCP, direction, timestamp:
Sự thật đã chứng minh:
Giả thuyết chưa chứng minh và phép đo tiếp theo:
Thay đổi được phê duyệt, cách quay lui, phép thử hậu thay đổi:
~~~

## 15. Ghi nhớ

**HTTP status, gRPC status và HTTP/2 error code là ba hệ mã khác nhau.** HTTP `200` không chứng minh RPC `OK`; hãy đọc `grpc-status` từ trailers hoặc trailers-only response. `RST_STREAM` và `GOAWAY` mô tả stream/connection ở tầng HTTP/2, không phải thông báo nghiệp vụ gRPC. Khi stream kết thúc trước trailers, status hiển thị ở client có thể là **lỗi do thư viện chuyển đổi từ transport**, cần xác định nguồn gốc bằng log.

**Deadline là ngân sách thời gian từ góc nhìn caller, không phải cam kết server đã ngừng làm việc.** `DEADLINE_EXCEEDED` không đồng nghĩa không có side effect; retry cần chú ý idempotency và trạng thái transaction. Muốn khắc phục, hãy nối **client status → HTTP/2 headers/trailers/frames → gateway timeout/reset → server handler/dependency → DNS/TCP/TLS** bằng request ID, đúng timestamp và đúng điểm quan sát. Chỉ thay timeout, retry, proxy, buffer hoặc cấu hình mạng sau khi đã xác định cơ chế gây lỗi, rồi kiểm chứng lại **gRPC status cuối và kết quả nghiệp vụ**.
