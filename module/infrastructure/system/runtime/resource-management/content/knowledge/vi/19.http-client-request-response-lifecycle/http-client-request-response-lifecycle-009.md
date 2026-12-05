# HTTP/2 stream concurrency và ngân sách trên một connection

HTTP/2 cho phép nhiều request/response cùng tiến triển trên một TCP connection bằng cách chia dữ liệu thành các stream độc lập ở tầng protocol. Cơ chế multiplexing giúp giảm số lần thiết lập TCP/TLS và tránh phải tạo một socket cho mỗi request. Tuy nhiên, một connection HTTP/2 không có năng lực vô hạn: số stream đồng thời bị giới hạn bởi peer, dữ liệu bị ràng buộc bởi flow control ở cấp stream và connection, còn CPU, bộ nhớ, TLS buffer, socket buffer và năng lực downstream vẫn hữu hạn.

Khi số request vượt khả năng xử lý của một connection hoặc service phía sau, ứng dụng có thể tích lũy request chờ, giữ response body chưa tiêu thụ, tăng memory và latency. Tăng số stream hoặc số connection một cách tùy tiện có thể chuyển nghẽn từ client sang server, database hoặc network.

Bài học này giải thích vòng đời stream HTTP/2, giới hạn concurrency do peer công bố, flow control hai cấp, ngân sách tài nguyên trên connection, cách phối hợp connection pool với admission control và cách xử lý stream reset, GOAWAY, timeout cùng graceful draining.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích multiplexing và vòng đời một HTTP/2 stream.
- Phân biệt số connection, số stream đang hoạt động và số request đang chờ.
- Hiểu SETTINGS_MAX_CONCURRENT_STREAMS và giới hạn do peer quảng bá.
- Phân biệt flow control ở cấp stream với flow control ở cấp connection.
- Nhận diện nghẽn do cửa sổ DATA, slow consumer, TCP loss và downstream saturation.
- Ước lượng ngân sách CPU, heap, native memory, TLS buffer và socket trên mỗi connection.
- Thiết kế admission control toàn cục, theo origin và theo dependency.
- Chọn số connection và stream concurrency phù hợp với workload.
- Dùng Java HttpClient HTTP/2 và xác minh protocol thực tế.
- Xử lý RST_STREAM, GOAWAY, connection failure và retry an toàn.
- Drain connection khi deploy hoặc shutdown mà không cắt ngang request đang chạy.
- Theo dõi metrics theo connection, stream, queue, flow control và request lifecycle.

## 1. HTTP/2 multiplexing hoạt động như thế nào?

HTTP/1.1 persistent connection cho phép tái sử dụng một TCP connection cho nhiều request theo quy tắc của HTTP/1.1. Nhưng trên một connection, request/response thường bị ràng buộc bởi thứ tự trao đổi và cách client/server quản lý pipelining. Nhiều client mở thêm connection để tăng concurrency.

HTTP/2 chuyển message thành frame và gắn frame vào các stream có ID riêng. Nhiều stream có thể cùng mở trên một connection. Header và DATA frame của các stream có thể được xen kẽ trên cùng TCP byte stream.

Ví dụ một connection có ba stream:

~~~mermaid
flowchart TD
    A[One TCP + TLS connection] --> B[HTTP/2 frame sequence]
    B --> C[Stream 1: request A]
    B --> D[Stream 3: request B]
    B --> E[Stream 5: request C]
    C --> F[Response A]
    D --> G[Response B]
    E --> H[Response C]
~~~

Stream ID do endpoint khởi tạo cấp và tăng theo quy tắc HTTP/2. Trong kết nối thông thường, client khởi tạo stream có ID lẻ, server khởi tạo stream có ID chẵn. Ứng dụng không cần tự quản lý stream ID khi dùng HTTP client library; thư viện protocol chịu trách nhiệm.

### Multiplexing không tạo thêm TCP connection

Ba stream trong sơ đồ vẫn dùng một TCP connection và một socket. Điều này giúp giảm:

- TCP handshake.
- TLS handshake.
- Socket và file descriptor.
- Chi phí quản lý connection ở client/server.
- Một số chi phí congestion control và keepalive lặp lại theo connection.

Nhưng các stream vẫn chia sẻ tài nguyên connection. Nếu connection bị mất hoặc TCP bị nghẽn, nhiều request có thể bị ảnh hưởng cùng lúc.

### HTTP/2 không loại bỏ TCP head-of-line blocking

HTTP/2 tách stream ở tầng protocol, nhưng frame vẫn đi qua một TCP byte stream có thứ tự. Khi một TCP segment bị mất, dữ liệu phía sau có thể phải chờ retransmission trước khi ứng dụng nhận được byte tiếp theo. Vì vậy, packet loss trên một HTTP/2 connection có thể làm chậm nhiều stream cùng connection.

Multiplexing giải quyết một phần hạn chế của HTTP/1.1 ở tầng ứng dụng; nó không loại bỏ head-of-line blocking do TCP. HTTP/3 dùng QUIC với stream transport độc lập hơn, nhưng không nằm trong phạm vi bài học này.

## 2. Vòng đời một HTTP/2 stream

Một request HTTP/2 thường đi qua các bước:

1. Client nhận request từ application và kiểm tra deadline/admission.
2. Client chọn hoặc tạo connection tới origin phù hợp.
3. Client kiểm tra giới hạn stream của peer và khả năng gửi DATA.
4. Client cấp stream ID và gửi HEADERS.
5. Nếu có request body, client gửi DATA frame theo flow-control window.
6. Server xử lý request và gửi response HEADERS.
7. Server gửi response DATA theo flow control.
8. Client tiêu thụ response body.
9. Hai hướng stream kết thúc bằng END_STREAM hoặc bị hủy bằng RST_STREAM.
10. Stream được giải phóng khỏi trạng thái active; connection có thể tiếp tục phục vụ stream khác.

Không phải mọi request đều có DATA body. Request GET thường chỉ cần HEADERS; response có thể chỉ có HEADERS hoặc có thêm DATA.

### Trạng thái stream

HTTP/2 định nghĩa các trạng thái như IDLE, OPEN, HALF_CLOSED_LOCAL, HALF_CLOSED_REMOTE, CLOSED và một số trạng thái liên quan đến reserved stream. Ứng dụng thường không thao tác trực tiếp với state machine này, nhưng cần hiểu ý nghĩa:

- OPEN: cả hai hướng stream còn có thể gửi frame.
- HALF_CLOSED_LOCAL: endpoint hiện tại đã kết thúc hướng gửi của mình.
- HALF_CLOSED_REMOTE: peer đã kết thúc hướng gửi.
- CLOSED: stream đã kết thúc hoặc bị reset.
- RST_STREAM: kết thúc một stream bằng lỗi/cancellation ở tầng protocol.

END_STREAM kết thúc một hướng gửi trên stream. Với request-response, stream thường đóng khi cả request và response đều hoàn tất. Nếu client chưa tiêu thụ response body hoặc body handler bị kẹt, lifecycle của stream có thể kéo dài.

### Response body là một phần của lifecycle

Nhận được response headers chưa có nghĩa stream đã hoàn tất. Body có thể còn dữ liệu đang được gửi hoặc còn nằm trong buffer của client.

Với streaming response, ứng dụng phải tiêu thụ hoặc đóng body theo hợp đồng API. Nếu body bị bỏ quên, client có thể giữ buffer, stream slot hoặc connection resource lâu hơn dự kiến.

## 3. SETTINGS_MAX_CONCURRENT_STREAMS

HTTP/2 dùng setting SETTINGS_MAX_CONCURRENT_STREAMS để một endpoint thông báo số stream đồng thời tối đa mà nó sẵn sàng nhận từ peer trên connection đó.

Điểm cần nhớ:

- Setting là giới hạn do endpoint công bố cho peer.
- Setting của server giới hạn số stream client khởi tạo mà server sẵn sàng xử lý đồng thời trên connection đó.
- Setting của client giới hạn số stream server khởi tạo mà client sẵn sàng xử lý.
- Giới hạn áp dụng cho stream đang hoạt động theo trạng thái protocol, không phải tổng số stream đã từng mở trong suốt connection.
- Giá trị có thể thay đổi trong SETTINGS frame mới.
- Nếu không có setting, giá trị mặc định của HTTP/2 là không giới hạn theo quy tắc protocol; implementation vẫn có thể áp dụng giới hạn riêng ở tầng sản phẩm hoặc ứng dụng.
- Thay đổi giới hạn ảnh hưởng việc mở stream mới; giảm giá trị không tự động kết thúc các stream đã mở.

Client không nên tự giả định server hỗ trợ hàng nghìn stream. Nó phải tuân thủ giá trị peer đã quảng bá và cách client library quản lý concurrency.

### Ví dụ giới hạn peer

Giả sử server gửi SETTINGS_MAX_CONCURRENT_STREAMS = 100. Client có thể có tối đa 100 stream client-initiated đang active trên connection đó theo giới hạn này. Nếu ứng dụng gửi thêm 300 request cùng lúc, client library có thể:

- Chờ stream slot được giải phóng.
- Đưa request vào queue nội bộ.
- Mở connection khác nếu pool và policy cho phép.
- Từ chối hoặc trì hoãn request theo implementation.

Không có một hành vi queue chung cho mọi HTTP client. Cần đọc tài liệu client library và đo hành vi thực tế.

### Peer limit không phải admission control của ứng dụng

Server có thể quảng bá 100 stream, nhưng downstream database chỉ xử lý tốt 20 query đồng thời. Nếu client luôn lấp đầy 100 stream, server có thể queue 80 request hoặc tạo áp lực lên DB.

Giới hạn protocol là trần ở tầng HTTP/2. Ứng dụng vẫn cần giới hạn theo năng lực nghiệp vụ và dependency.

## 4. Stream concurrency khác connection concurrency

Ba con số cần theo dõi riêng:

- **Active streams:** số request/response đang sử dụng stream trên một connection.
- **Open connections:** số TCP/TLS connection tới một origin hoặc route.
- **Pending requests:** số request đang chờ connection hoặc stream slot.

Ví dụ:

| Chỉ số | Giá trị | Ý nghĩa |
|---|---:|---|
| HTTP/2 connections | 2 | Hai TCP/TLS connection tới origin |
| Peer max streams mỗi connection | 100 | Giới hạn được peer quảng bá |
| Active streams | 160 | Tổng stream đang active trên hai connection |
| Pending requests | 240 | Request đang chờ slot hoặc xử lý nội bộ |

Số active stream có thể khác tổng request in-flight của application nếu request còn ở queue trước khi được gán stream, hoặc response body còn được tiêu thụ sau khi headers đã về.

### Một connection có thể đủ hoặc không đủ

Một HTTP/2 connection có thể phục vụ nhiều request đồng thời, nhưng không phải lúc nào một connection cũng tối ưu:

- Packet loss ảnh hưởng nhiều stream trên cùng connection.
- Một connection có một TCP congestion window và một đường truyền.
- Server có thể giới hạn stream concurrency thấp.
- Một connection có thể trở thành điểm nóng về CPU, TLS hoặc flow control.
- Client có thể cần nhiều connection để tăng throughput hoặc cô lập failure.

Ngược lại, mở quá nhiều connection làm tăng socket, descriptor, TLS state, handshake, server accept load và memory. Chọn số connection dựa trên latency, throughput, failure domain và budget, không chỉ dựa trên số request.

## 5. Flow control ở hai cấp

HTTP/2 có flow control để sender không gửi DATA nhanh hơn khả năng receiver tiếp nhận.

Có hai cấp độc lập:

1. **Stream-level flow control:** giới hạn lượng DATA đang được gửi trên một stream.
2. **Connection-level flow control:** giới hạn tổng DATA đang được gửi trên toàn connection.

Cả hai dùng flow-control window và WINDOW_UPDATE frame.

Flow control áp dụng cho DATA frame. HEADERS và một số control frame không tiêu thụ flow-control window theo cách DATA frame tiêu thụ.

### Stream window

Mỗi stream có một cửa sổ DATA riêng. Nếu receiver không tiêu thụ dữ liệu hoặc không cập nhật window, sender có thể phải chờ trước khi gửi thêm DATA trên stream đó.

Điều này giúp một response lớn không chiếm hết toàn bộ khả năng nhận DATA của connection.

### Connection window

Connection có một cửa sổ DATA chung cho tất cả stream. Ngay cả khi từng stream còn window, sender vẫn phải chờ nếu connection window cạn.

Connection-level flow control giúp giới hạn tổng dữ liệu đang được gửi trên connection. Một stream tiêu thụ nhiều DATA có thể làm các stream khác phải chờ nếu connection window bị chiếm hết.

### Hai cửa sổ cùng phải cho phép gửi

Sender chỉ có thể gửi DATA khi cả stream window và connection window đều còn đủ dung lượng cho frame. Nếu một trong hai window cạn, sender phải chờ WINDOW_UPDATE phù hợp.

~~~mermaid
flowchart TD
    A[Application wants to send DATA] --> B{Stream window available?}
    B -- No --> C[Wait for stream WINDOW_UPDATE]
    B -- Yes --> D{Connection window available?}
    D -- No --> E[Wait for connection WINDOW_UPDATE]
    D -- Yes --> F[Send DATA frame]
    C --> A
    E --> A
~~~

### Giá trị mặc định và cấu hình

Trong HTTP/2, flow-control window ban đầu của mỗi stream là 65.535 octets. Connection-level flow-control window cũng bắt đầu ở 65.535 octets. SETTINGS_INITIAL_WINDOW_SIZE cho phép endpoint thay đổi initial window của stream; nó không thay đổi connection-level window.

Connection-level window được điều chỉnh bằng WINDOW_UPDATE frame. Không có một setting tương đương SETTINGS_INITIAL_WINDOW_SIZE để trực tiếp đặt connection window ban đầu lớn hơn.

Các giá trị trên là quy tắc protocol; client/server library có thể quản lý việc gửi WINDOW_UPDATE và buffering nội bộ. Ứng dụng thường không cần tự tạo frame khi dùng HTTP client cấp cao.

### Flow control không phải TCP congestion control

Hai cơ chế giải quyết hai vấn đề khác nhau:

- HTTP/2 flow control bảo vệ khả năng tiếp nhận DATA của receiver ở tầng protocol.
- TCP congestion control điều chỉnh lượng dữ liệu gửi vào network dựa trên tình trạng đường truyền.

Một connection có thể bị giới hạn bởi HTTP/2 flow-control window dù network còn dư capacity. Ngược lại, flow-control window còn mở nhưng TCP congestion window nhỏ hoặc packet loss có thể làm throughput thấp.

Không tăng flow-control window chỉ để chữa latency nếu receiver đang chậm tiêu thụ dữ liệu; điều đó có thể làm buffer và memory tăng.

## 6. Slow consumer và stream bị giữ lâu

Một stream có thể chiếm resource lâu vì application đọc response chậm hoặc không đọc.

Ví dụ:

- Client nhận response body lớn nhưng xử lý từng chunk quá chậm.
- Application lấy InputStream từ body handler rồi quên đóng.
- Subscriber trong reactive flow không request thêm item.
- Client ghi dữ liệu ra disk chậm.
- Caller bỏ reference đến response nhưng body stream vẫn mở.
- Server gửi DATA nhanh hơn consumer xử lý và flow control làm stream bị backpressure.

Một stream chậm không nhất thiết làm hỏng toàn connection, nhưng có thể giữ stream slot và connection-level window. Nếu nhiều stream cùng chậm, throughput của connection có thể giảm.

### Backpressure

Backpressure là cách consumer báo cho producer mức dữ liệu nó có thể tiếp nhận. Trong HTTP/2, flow control là cơ chế protocol để điều tiết DATA; ở application layer, reactive streams hoặc streaming body API có thể cung cấp demand control.

Nếu consumer không thể xử lý dữ liệu đủ nhanh:

- Giảm số request body lớn chạy đồng thời.
- Stream body xuống disk hoặc bounded buffer.
- Dùng bounded queue giữa network và worker.
- Cancel stream khi caller không còn cần response.
- Đóng body stream theo ownership.
- Giới hạn tổng byte đang in-flight, không chỉ số stream.

Số stream giống nhau có thể có memory footprint rất khác nhau tùy kích thước body và tốc độ consumer.

## 7. Ngân sách tài nguyên trên một HTTP/2 connection

Một connection có thể giữ nhiều loại tài nguyên:

| Thành phần | Ngân sách bị tiêu thụ | Tác động khi tăng |
|---|---|---|
| TCP socket | File descriptor, kernel socket state | Tăng FD và kernel memory |
| TLS session/record buffers | Native/heap memory và CPU mã hóa | Tăng memory và CPU |
| HTTP/2 connection state | Metadata, stream table, settings | Tăng theo connection |
| Active stream state | Header/body metadata, timers, callbacks | Tăng theo số stream |
| HPACK dynamic table | Bộ nhớ nén header theo connection | Tăng theo cấu hình và header pattern |
| Flow-control buffers | DATA đang chờ hoặc chưa tiêu thụ | Tăng theo throughput và consumer delay |
| Application request context | Heap, tracing, auth, routing state | Tăng theo request in-flight |
| Response body buffers | Heap hoặc direct/native memory | Tăng theo kích thước và số body |
| TCP send/receive buffers | Kernel memory | Tăng theo connection và network tuning |
| Downstream work | DB connection, worker slot, CPU | Có thể trở thành bottleneck chính |

### HPACK và header state

HTTP/2 dùng HPACK để nén header. Dynamic table có state theo connection và được đồng bộ giữa hai đầu. Header table size được quản lý qua SETTINGS_HEADER_TABLE_SIZE.

Header compression giảm lượng byte truyền, nhưng mỗi connection có state và memory riêng. Nhiều connection có thể nhân chi phí table/buffer. Không đưa dữ liệu nhạy cảm vào header chỉ vì header được nén; compression không phải encryption.

### TLS và socket buffer

Mỗi TCP/TLS connection giữ socket state, congestion state và TLS context/buffer. Tăng số connection có thể tăng native memory và file descriptor ngay cả khi active stream count không đổi.

Một connection với nhiều stream có thể tiết kiệm connection overhead, nhưng tạo blast radius lớn hơn khi connection thất bại.

### Request context và response body

Mỗi request in-flight có thể giữ:

- Request object và header.
- Trace/span context.
- Authentication/authorization context.
- Timer/deadline.
- Callback hoặc CompletableFuture.
- Body publisher/subscriber.
- Buffer hoặc reference đến payload.
- Connection/stream lease.

Vì vậy, giới hạn concurrency chỉ theo stream count chưa đủ. Cần theo dõi byte in-flight và memory footprint của body.

## 8. Xây dựng ngân sách concurrency

Một giới hạn ứng dụng hợp lý có thể dựa trên nhiều trần:

- Peer stream limit.
- Application concurrency limit.
- Connection pool capacity.
- CPU budget.
- Memory budget.
- Downstream database/HTTP dependency capacity.
- Request deadline và latency SLO.
- Network throughput và flow-control window.

Một mô hình khái quát:

**Effective concurrency ≤ min(peer stream capacity, application admission limit, downstream capacity, memory budget, CPU budget)**

Đây là mô hình lập kế hoạch, không phải công thức protocol. Một số giới hạn có thể không biểu diễn trực tiếp thành số stream; cần đo và benchmark để quy đổi thành concurrency phù hợp.

### Ví dụ tính ngân sách

Giả sử một service có:

- Peer cho phép 100 stream mỗi connection.
- Client có 2 connection tới origin.
- DB pool chỉ có 30 connection.
- Mỗi request trung bình dùng 1 DB connection trong 150 ms.
- Ứng dụng đặt giới hạn tối đa 24 request đồng thời cho nhóm endpoint này.

Dù HTTP/2 có thể mở tối đa 200 stream theo setting của peer, application admission limit 24 và DB capacity 30 là các giới hạn nhỏ hơn. Giới hạn 24 tạo headroom cho background task và biến động latency.

Không nên tự suy ra 24 là tối ưu chỉ từ con số DB pool. Cần benchmark p95/p99, thời gian giữ connection, CPU và số request không dùng DB.

### Byte budget

Giả sử mỗi request có thể giữ response buffer trung bình 512 KiB và 100 response cùng lúc, payload buffer đã có thể chiếm khoảng 50 MiB, chưa tính object, TLS, compression, tracing và overhead.

Với response lớn, dùng streaming body và giới hạn tổng bytes in-flight. Một semaphore đếm request không kiểm soát được trường hợp một request 10 MiB và một request 10 KiB tiêu thụ rất khác nhau.

## 9. Admission control trước khi mở stream

Admission control quyết định request nào được phép đi vào hệ thống tại thời điểm hiện tại.

Các lớp có thể áp dụng:

1. **Global limit:** giới hạn tổng request in-flight trong process.
2. **Per-origin limit:** giới hạn request tới một host/authority.
3. **Per-route limit:** giới hạn theo endpoint hoặc dependency.
4. **Per-tenant limit:** tránh một tenant chiếm toàn bộ capacity.
5. **Per-cost limit:** phân loại request nhẹ/nặng hoặc theo body size.
6. **Queue limit:** giới hạn số request đang chờ slot.
7. **Deadline:** bỏ request đã hết thời gian hữu ích.

Ví dụ dùng Semaphore cho giới hạn request tới một dependency:

~~~java
private final Semaphore permits = new Semaphore(24);

Response callDependency(Request request)
        throws InterruptedException {
    if (!permits.tryAcquire(100, TimeUnit.MILLISECONDS)) {
        throw new DependencyBusyException();
    }

    try {
        return sendHttpRequest(request);
    } finally {
        permits.release();
    }
}
~~~

Semaphore chỉ minh họa giới hạn concurrency ở tầng ứng dụng. Nếu sendHttpRequest trả về ngay khi nhận headers nhưng response body còn streaming, permit cần được giữ đến khi body được tiêu thụ/đóng, không release ngay sau headers.

Nếu dùng asynchronous request, release permit trong completion/cleanup path bảo đảm đúng một lần. Khi caller cancel, vẫn phải theo dõi stream thực tế đã kết thúc hay chưa trước khi trả slot theo semantics của client.

### Queue phải hữu hạn

Nếu tất cả permit đang bận, request có thể chờ. Queue không giới hạn làm heap tăng và request cũ có thể hết deadline trước khi được xử lý.

Đặt:

- Maximum pending requests.
- Maximum queue wait.
- Request deadline.
- Rejection hoặc overload response.
- Metrics queue depth và queue wait.
- Fairness nếu có yêu cầu.

Khi queue đầy, từ chối sớm hoặc áp dụng backpressure thường tốt hơn giữ vô hạn request không còn hữu ích.

## 10. Connection pool và stream pool

HTTP/2 client thường quản lý connection pool nội bộ. Pool có thể chọn connection có stream capacity còn trống, tạo connection mới hoặc queue request. Hành vi phụ thuộc implementation.

Cần phân biệt:

- Max connections: số TCP/TLS connection tối đa tới origin/route.
- Max concurrent streams: giới hạn peer quảng bá trên mỗi connection.
- Max pending requests: số request chờ cấp stream/connection.
- Max in-flight bytes: lượng body đang truyền/được giữ.
- Idle timeout/max lifetime: vòng đời connection.
- Connection validation: cách phát hiện connection stale.

Một pool có 2 connection, mỗi connection có peer stream limit 100, không có nghĩa ứng dụng nên chạy 200 request đồng thời. Admission control vẫn phải theo downstream capacity.

### Không mở một connection cho mỗi request

Tạo connection mới cho từng request làm tăng handshake, TLS CPU, socket/FD và connection churn. HTTP/2 được thiết kế để reuse connection và multiplex nhiều stream.

Mở thêm connection có thể có ích khi:

- Một connection đã đạt stream limit.
- Có packet loss hoặc head-of-line ảnh hưởng lớn.
- Cần cô lập tenant hoặc route.
- Client implementation có bottleneck theo connection.
- Server/peer yêu cầu nhiều connection cho throughput.

Nhưng phải đo lợi ích so với socket, TLS và server resource tăng thêm.

### Không giả định client library có cùng knobs

Một số client cho phép cấu hình max connections per route, max concurrent streams hoặc pending acquire queue. Một số client quản lý HTTP/2 stream concurrency nội bộ và không công bố setter tương ứng.

Java HttpClient chuẩn không cung cấp API công khai để ứng dụng đặt trực tiếp SETTINGS_MAX_CONCURRENT_STREAMS hoặc flow-control window của từng connection. Không dựa vào property nội bộ/undocumented để điều khiển production. Nếu cần kiểm soát chi tiết, chọn client library có cấu hình được tài liệu hóa và kiểm thử đúng version.

## 11. Java HttpClient và HTTP/2

Java HttpClient có từ JDK 11 và hỗ trợ HTTP/2. Có thể yêu cầu version HTTP/2 khi tạo client:

~~~java
HttpClient client = HttpClient.newBuilder()
    .version(HttpClient.Version.HTTP_2)
    .connectTimeout(Duration.ofSeconds(2))
    .build();
~~~

Đây là client có thể được tái sử dụng cho nhiều request. Không tạo và đóng client cho từng request nếu muốn tận dụng connection pooling.

Gửi request bất đồng bộ:

~~~java
HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.test/orders"))
    .timeout(Duration.ofSeconds(3))
    .GET()
    .build();

CompletableFuture<HttpResponse<String>> future =
    client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

future.thenApply(response -> {
    System.out.println(response.version());
    return response.body();
});
~~~

Các điểm cần lưu ý:

- Builder.version(HTTP_2) yêu cầu ưu tiên HTTP/2; protocol thực tế cần kiểm tra qua response.version().
- Server, proxy hoặc môi trường có thể khiến request dùng HTTP/1.1.
- Request.timeout giới hạn thời gian request theo hợp đồng HttpClient; không thay thế deadline của toàn bộ nghiệp vụ nếu application còn xử lý thêm bước khác.
- Với BodyHandlers.ofInputStream(), response có thể được giao cho ứng dụng khi headers và InputStream đã sẵn sàng; thời gian caller tiêu thụ hết body cần được quản lý riêng bằng deadline/timeout và cleanup của ứng dụng.
- BodyHandlers.ofString() tích lũy toàn bộ body vào memory; không phù hợp cho response lớn nếu không có budget.
- CompletableFuture cancellation không phải bằng chứng chắc chắn server chưa xử lý request.

### Streaming response body

Với response lớn, có thể dùng BodyHandlers.ofInputStream():

~~~java
HttpResponse<InputStream> response =
    client.send(request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    body.transferTo(destination);
}
~~~

InputStream body cần được đóng để hoàn tất lifecycle của response. Nếu body được trả cho caller, caller nhận ownership và phải close. Nếu method tự tiêu thụ body, method tự đóng trước khi trả.

BodyHandlers.ofInputStream() có thể trả về khi headers đã nhận và body còn đang được đọc; vì vậy, request method đã return không đồng nghĩa stream/connection resource đã hoàn tất.

### Xác minh HTTP version

~~~java
if (response.version() != HttpClient.Version.HTTP_2) {
    recordProtocolFallback(response.version());
}
~~~

Theo dõi tỷ lệ request thực sự dùng HTTP/2. Nếu nhiều request fallback về HTTP/1.1, số connection và concurrency behavior sẽ khác.

## 12. Java HttpClient: giới hạn và những điều không nên giả định

Java HttpClient chuẩn quản lý connection reuse và HTTP/2 stream nội bộ. Public API không cho đặt trực tiếp:

- SETTINGS_MAX_CONCURRENT_STREAMS của client.
- Flow-control window của từng HTTP/2 connection.
- HPACK dynamic table size.
- Số stream đang active trên một connection cụ thể.
- Toàn bộ chính sách connection pool theo từng origin.

Các chi tiết này thuộc implementation và có thể thay đổi giữa các JDK. Không phụ thuộc vào property nội bộ hoặc class trong package không được export.

Ứng dụng vẫn có thể kiểm soát:

- Số request được submit đồng thời.
- Semaphore/admission limit.
- Deadline và timeout.
- Body size và streaming.
- Executor cho tác vụ xử lý kết quả.
- Retry policy và cancellation.
- Lifetime của HttpClient theo owner.

Nếu cần cấu hình max connections, stream concurrency hoặc flow control trực tiếp, chọn thư viện HTTP client có API public được tài liệu hóa cho các nhu cầu đó.

### Executor của HttpClient

HttpClient có thể nhận executor tùy chọn qua builder.executor(). Executor này phục vụ một số tác vụ bất đồng bộ liên quan đến client; không đồng nhất với số HTTP/2 stream hoặc số socket.

Không đặt executor quá nhỏ nếu callback/body processing có thể block. Không dùng executor không giới hạn cho tác vụ xử lý body nặng. Quản lý executor theo ownership của client/service.

## 13. Flow control và ứng dụng xử lý body

Nếu client nhận response body nhưng application không đọc, HTTP/2 flow-control window có thể không được cập nhật nhanh. Server bị backpressure trên stream hoặc connection.

Với streaming body:

- Tiêu thụ dữ liệu theo chunk.
- Tránh copy nhiều lần cùng payload.
- Giới hạn buffer queue.
- Không block event loop hoặc callback thread lâu.
- Đóng body khi caller không còn cần.
- Hủy request/stream nếu deadline hết.
- Đo bytes received, bytes consumed và thời gian body còn mở.

Với reactive body subscriber, demand phải phản ánh khả năng xử lý thực tế. Yêu cầu một lượng item quá lớn có thể tạo buffering; yêu cầu quá ít có thể làm throughput thấp nếu overhead callback lớn.

### Không block event loop

Một số HTTP client dùng event loop hoặc callback thread để xử lý I/O. Nếu callback thực hiện database call, file I/O hoặc CPU work dài, event loop có thể không xử lý kịp các stream khác trên cùng connection.

Tách công việc nặng sang executor phù hợp, có bounded queue và admission control. Nhưng khi chuyển dữ liệu sang worker, cần quản lý buffer ownership và backpressure để tránh queue phình to.

## 14. Stream error và connection error

HTTP/2 phân biệt lỗi ở cấp stream với lỗi ở cấp connection.

### RST_STREAM

RST_STREAM kết thúc một stream cụ thể. Các stream khác trên connection có thể tiếp tục bình thường nếu connection không gặp lỗi khác.

Ứng dụng có thể gặp reset do:

- Server từ chối hoặc hủy request.
- Client cancel request.
- Stream protocol error.
- Deadline hoặc policy của peer.
- Server shutdown/drain.
- Resource limit của implementation.

RST_STREAM không tự chứng minh request chưa được xử lý ở application server. Nếu request đã tới server, side effect có thể đã xảy ra trước khi reset được gửi.

### Connection-level error

Một lỗi protocol ở cấp connection có thể làm toàn bộ connection đóng. Khi đó nhiều stream đang active có thể cùng thất bại.

Client cần:

- Đánh dấu connection không còn nhận stream mới.
- Hoàn tất hoặc fail các stream còn lại theo protocol/client behavior.
- Giải phóng connection resources.
- Reconnect theo backoff.
- Retry từng request theo idempotency và trạng thái gửi.
- Tránh retry storm nếu nhiều connection cùng lỗi.

Không xử lý một RST_STREAM như thể toàn bộ connection đã chết; ngược lại, không tiếp tục dùng connection sau connection-level protocol failure.

## 15. GOAWAY và graceful draining

GOAWAY cho phép endpoint báo rằng nó sẽ không nhận thêm stream mới trên connection và cung cấp last-stream-id. Connection có thể tiếp tục xử lý những stream đã được chấp nhận trước đó.

Khi client nhận GOAWAY từ server:

- Không mở stream mới trên connection đang drain.
- Các stream có ID lớn hơn last-stream-id được peer xác nhận là chưa được xử lý bởi endpoint gửi GOAWAY và có thể được xem xét retry.
- Các stream có ID bằng hoặc nhỏ hơn last-stream-id có thể đã được xử lý; không được giả định an toàn để retry.
- Connection có thể được đóng sau khi các stream còn lại hoàn tất hoặc timeout.

GOAWAY có thể được gửi trong quá trình graceful shutdown hoặc khi server muốn retire connection. Một endpoint có thể gửi GOAWAY với last-stream-id cao nhất trước rồi gửi GOAWAY tiếp theo với giá trị thấp hơn để cho peer thời gian dừng tạo stream mới.

### Retry sau GOAWAY

Chỉ retry request nếu:

- Request được xác định chưa được xử lý theo semantics GOAWAY, hoặc
- Nghiệp vụ/request có tính idempotent, hoặc
- Có idempotency key/deduplication để tránh side effect trùng.

Không retry mù quáng các request đã được server nhận. Response có thể bị mất sau khi side effect đã commit.

### Drain trong deploy

Một quy trình deploy có thể:

1. Đánh dấu instance không nhận request mới từ load balancer.
2. Gửi GOAWAY hoặc dùng API drain của HTTP server/client stack.
3. Ngừng mở stream mới trên connection cũ.
4. Chờ active stream hoàn tất trong grace period.
5. Hủy stream còn lại khi hết deadline theo policy.
6. Đóng connection và giải phóng TLS/socket resource.
7. Hoàn tất shutdown process.

GOAWAY là protocol mechanism; API cụ thể để kích hoạt drain phụ thuộc HTTP/2 server/client library. Không giả định Java HttpClient cung cấp API public để phát GOAWAY cho từng connection.

## 16. Retry, idempotency và request body

Một request có thể thất bại trước khi gửi, trong khi gửi, sau khi server nhận hoặc sau khi server commit nhưng trước khi response về. Client thường không biết chắc trạng thái nghiệp vụ chỉ từ IOException/timeout.

Phân loại:

- **Chưa gửi:** thường có thể retry nếu client biết request chưa rời khỏi queue.
- **Đã gửi một phần:** server có thể đã nhận headers/body một phần; cần semantics endpoint.
- **Đã gửi hết nhưng response mất:** server có thể đã xử lý hoàn tất.
- **GOAWAY với stream ID cao hơn last-stream-id:** peer gửi GOAWAY cho biết stream chưa được xử lý bởi nó.
- **RST_STREAM hoặc connection reset:** không tự xác định side effect đã xảy ra hay chưa.

### Request body repeatability

Nếu retry request có body, body publisher cần có khả năng tạo lại nội dung hoặc application phải giữ payload an toàn. Một InputStream one-shot không thể tự động replay nếu đã tiêu thụ.

Với upload lớn:

- Dùng file hoặc nguồn có thể mở lại.
- Tính checksum nếu cần xác minh.
- Không giữ toàn bộ body trong heap nếu quá lớn.
- Có upload session/chunk ID nếu protocol hỗ trợ.
- Dùng idempotency key cho thao tác tạo tài nguyên.
- Xác định cleanup cho upload dở dang.

Không retry tự động request non-idempotent chỉ vì client library có retry feature. Xem contract của endpoint và client.

## 17. Chọn số connection và stream concurrency

Không có con số cố định phù hợp mọi workload. Một cách đánh giá:

1. Đo peer max concurrent streams.
2. Đo active streams và pending requests.
3. Đo p50/p95/p99 latency.
4. Đo throughput và bytes in-flight.
5. Đo CPU, heap, native memory và socket buffer.
6. Đo downstream connection pool và queue.
7. Kiểm tra packet loss, retransmission và RTT.
8. Tăng concurrency từng bước.
9. Xác định điểm throughput không tăng nhưng latency/memory bắt đầu tăng.
10. Chọn giới hạn thấp hơn điểm bão hòa với headroom.

### Một hay nhiều connection?

Một connection thường hiệu quả khi:

- Peer stream limit đủ cao.
- Network ổn định.
- Workload có request size/latency tương đối đồng đều.
- Client/server library quản lý multiplexing tốt.
- Không cần cô lập failure domain.

Nhiều connection có thể hữu ích khi:

- Peer stream limit thấp.
- Một connection trở thành bottleneck.
- Packet loss ảnh hưởng nhiều stream.
- Workload có nhóm request latency khác nhau cần isolation.
- Cần phân tách tenant/route theo policy.

Nhiều connection cũng làm tăng TLS handshake, FD, kernel memory và server connection state. Benchmark cần tính cả cold start và steady state.

## 18. Metrics cần theo dõi

### Connection-level

- Số connection theo origin/route.
- Connection age và idle age.
- TLS handshake duration/failure.
- TCP connect duration.
- Bytes sent/received.
- RTT, retransmission và connection reset.
- GOAWAY và connection-level error count.
- Connection creation/close rate.

### Stream-level

- Active stream count.
- Peer max concurrent streams.
- Stream creation/close rate.
- Stream lifetime.
- RST_STREAM theo error code.
- Stream queue wait.
- Request/response bytes.
- Response body consumption duration.
- Stream timeout/cancel count.

### Flow-control

- Stream window stall duration.
- Connection window stall duration.
- WINDOW_UPDATE frequency.
- Bytes in-flight.
- DATA send/receive throughput.
- Slow consumer count.
- Pending body buffer bytes.

Một số client library không expose trực tiếp flow-control window hoặc stall metrics. Khi đó cần dùng telemetry library, JFR, protocol instrumentation hoặc metrics gián tiếp như throughput, body consumption và queue delay. Không giả định mọi client có cùng metric names.

### Application/downstream

- Request in-flight và pending.
- Admission permit usage.
- Queue depth và wait time.
- DB pool active/idle/pending.
- Downstream latency/error.
- CPU, heap, native memory.
- GC pause và allocation rate.
- Request deadline exceeded.
- Retry count và duplicate operation detection.

Không gắn label metric theo stream ID, request ID hoặc ephemeral port vì cardinality tăng theo từng request. Dùng label ổn định như origin, route group, client, protocol và status class.

## 19. Chẩn đoán khi một connection có quá nhiều stream

Dấu hiệu:

- Active streams chạm peer max liên tục.
- Pending request queue tăng.
- Request latency tăng dù connection count thấp.
- Stream lifetime dài và response body chưa tiêu thụ.
- Connection flow-control stall tăng.
- Một số stream lớn làm request nhỏ chờ lâu.
- Server giảm SETTINGS_MAX_CONCURRENT_STREAMS.
- Nhiều RST_STREAM hoặc GOAWAY xuất hiện.

Quy trình điều tra:

1. Xác minh response.version() thực tế là HTTP/2.
2. Lấy metrics active streams, pending requests và connection count.
3. Xem peer SETTINGS_MAX_CONCURRENT_STREAMS nếu client telemetry expose.
4. Kiểm tra response body có được tiêu thụ/đóng không.
5. Đối chiếu flow-control, network RTT và TCP retransmission.
6. Đo downstream pool/queue.
7. Kiểm tra request size và stream lifetime distribution.
8. Giảm admission limit có kiểm soát để xem latency/throughput.
9. Chỉ tăng connection count nếu benchmark cho thấy có lợi.
10. Xác minh sau thay đổi rằng memory, FD và downstream vẫn trong budget.

### Phân biệt stream limit với downstream saturation

Nếu active streams thấp hơn peer max nhưng DB pool pending cao, bottleneck nằm ở downstream. Tăng stream limit không giải quyết được.

Nếu active streams chạm peer max, pending queue tăng nhưng CPU/DB còn dư, có thể cần thêm connection hoặc giảm request duration. Trước khi mở thêm connection, kiểm tra server có quảng bá limit mới hay đang cố ý hạn chế.

## 20. Ví dụ: semaphore phải bao trùm cả response body

Một lỗi phổ biến là release permit ngay sau khi nhận headers dù body vẫn đang được đọc:

~~~java
permits.acquire();
try {
    HttpResponse<InputStream> response =
        client.send(request, HttpResponse.BodyHandlers.ofInputStream());
    return response;
} finally {
    permits.release();
}
~~~

Method đã trả về response nhưng body còn mở. Permit không còn đại diện cho số stream/body đang sử dụng, nên application có thể vượt concurrency budget.

Một cách giữ permit đến khi body được tiêu thụ:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

InputStream executeWithPermit(HttpRequest request)
        throws InterruptedException, IOException {
    if (!permits.tryAcquire(100, TimeUnit.MILLISECONDS)) {
        throw new IOException("HTTP dependency is busy");
    }

    boolean transferred = false;
    try {
        HttpResponse<InputStream> response =
            client.send(request, HttpResponse.BodyHandlers.ofInputStream());

        InputStream body = response.body();
        transferred = true;

        return new FilterInputStream(body) {
            private final AtomicBoolean closed = new AtomicBoolean();

            @Override
            public void close() throws IOException {
                if (closed.compareAndSet(false, true)) {
                    try {
                        super.close();
                    } finally {
                        permits.release();
                    }
                }
            }
        };
    } finally {
        if (!transferred) {
            permits.release();
        }
    }
}
~~~

Đây là ví dụ minh họa ownership transfer: khi body stream được trả cho caller, caller phải close để release permit. Production implementation cần xử lý trường hợp response headers đến nhưng body stream khởi tạo thất bại, body bị cancel, close nhiều lần và exception trong wrapper. Một abstraction response có AutoCloseable thường dễ quản lý hơn việc trả raw InputStream.

Không để caller quên close. Có thể tiêu thụ body trong method rồi trả object đã parse, hoặc cung cấp callback có scope rõ ràng.

## 21. Ví dụ: đo request lifecycle với Java HttpClient

Có thể ghi nhận thời gian submit đến khi response headers về và thời gian tiêu thụ body riêng:

~~~java
long submittedAt = System.nanoTime();

CompletableFuture<HttpResponse<InputStream>> future =
    client.sendAsync(
        request,
        HttpResponse.BodyHandlers.ofInputStream()
    );

future.thenApply(response -> {
    long headersAt = System.nanoTime();
    recordHeaderLatency(headersAt - submittedAt);

    try (InputStream body = response.body()) {
        long bytes = body.transferTo(destination);
        recordBodyBytes(bytes);
        recordBodyDuration(System.nanoTime() - headersAt);
    } catch (IOException failure) {
        recordBodyFailure(failure);
    }

    recordProtocolVersion(response.version());
    return response.statusCode();
});
~~~

Ví dụ cần chạy body transfer trên executor phù hợp nếu callback không được phép block thread mà client dùng cho completion. Trong production, xử lý exception của stage, cancellation và destination lifecycle. Không ghi metric hoặc log có cardinality theo request ID.

Việc tách header latency và body duration giúp phân biệt server xử lý chậm với consumer đọc body chậm.

## 22. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Coi một connection có stream vô hạn | Queue, memory và downstream quá tải | Tuân thủ peer limit và admission control |
| Dùng peer max streams làm app limit | Vượt capacity DB/CPU | Đặt app limit theo dependency |
| Chỉ đếm connection | Không thấy stream/queue saturation | Theo dõi connection, stream và pending riêng |
| Coi HTTP/2 loại bỏ TCP HOL | Bỏ sót ảnh hưởng packet loss | Theo dõi retransmission và connection blast radius |
| Tăng flow-control window khi consumer chậm | Buffer/memory tăng | Sửa consumer/backpressure |
| Không đóng response body | Stream và connection resource bị giữ | try-with-resources/ownership |
| Release permit sau headers | Body vẫn đang dùng stream | Giữ permit đến body close/complete |
| Tạo client mới mỗi request | Connection/TLS churn | Reuse client theo owner |
| Mở nhiều connection tùy tiện | FD, TLS và server state tăng | Benchmark theo throughput và latency |
| Retry mọi RST_STREAM/timeout | Side effect trùng | Idempotency và request semantics |
| Coi GOAWAY là connection reset tức thì | Cắt ngang stream có thể hoàn tất | Drain stream đến grace deadline |
| Dùng property nội bộ của JDK | Phụ thuộc implementation/version | Chỉ dùng public API hoặc client có tài liệu |
| Chặn event loop bằng body processing | Các stream khác bị chậm | Tách worker và backpressure |
| Queue không giới hạn | Heap tăng, request hết deadline | Bounded queue và rejection |

## 23. Checklist thiết kế và vận hành

- [ ] Đã xác minh protocol thực tế là HTTP/2.
- [ ] Đã theo dõi số connection, active stream và pending request riêng.
- [ ] Đã hiểu SETTINGS_MAX_CONCURRENT_STREAMS từ peer.
- [ ] Không dùng peer max streams làm giới hạn ứng dụng duy nhất.
- [ ] Đã phân biệt stream-level và connection-level flow control.
- [ ] Đã theo dõi response body consumption và bytes in-flight.
- [ ] Có global/per-origin/per-route admission limit.
- [ ] Queue có giới hạn và queue wait timeout.
- [ ] Concurrency phù hợp DB pool và downstream capacity.
- [ ] Connection pool được tái sử dụng theo owner.
- [ ] Số connection được benchmark thay vì tăng tùy tiện.
- [ ] Java HttpClient response.version() được quan sát.
- [ ] Không phụ thuộc property nội bộ để đặt stream/flow-control limit.
- [ ] Body stream được đóng hoặc tiêu thụ trong scope rõ ràng.
- [ ] Permit chỉ được release khi operation/body thực sự kết thúc.
- [ ] RST_STREAM và connection error được xử lý khác nhau.
- [ ] GOAWAY được xử lý bằng drain và retry an toàn.
- [ ] Request retry có idempotency khi side effect có thể đã xảy ra.
- [ ] Có metrics connection, stream, flow control, queue và downstream.
- [ ] Đã kiểm thử packet loss, slow consumer, peer stream limit và graceful shutdown.

## Kết luận

HTTP/2 multiplex nhiều stream trên một TCP connection, giúp tái sử dụng connection và giảm chi phí handshake. Nhưng stream concurrency vẫn bị giới hạn bởi SETTINGS_MAX_CONCURRENT_STREAMS của peer, flow control ở cấp stream và connection, cùng ngân sách CPU, memory, TLS, socket và downstream.

Không lấy peer stream limit làm admission limit của ứng dụng. Hãy giới hạn request theo năng lực dependency, queue hữu hạn, deadline và bytes in-flight. Theo dõi active streams, pending requests, response body lifetime, flow-control stall và connection health để biết nghẽn nằm ở protocol, network, consumer hay downstream.

Java HttpClient hỗ trợ HTTP/2 và connection reuse nhưng không công khai mọi knob của HTTP/2 connection. Xác minh protocol thực tế, dùng body handler phù hợp, đóng response body và quản lý client theo owner. Xử lý RST_STREAM ở cấp stream, connection error ở cấp connection và GOAWAY bằng graceful drain. Khi concurrency, connection và resource budget được thiết kế cùng nhau, ứng dụng tận dụng multiplexing mà không để một connection hoặc một nhóm request làm cạn tài nguyên runtime.

