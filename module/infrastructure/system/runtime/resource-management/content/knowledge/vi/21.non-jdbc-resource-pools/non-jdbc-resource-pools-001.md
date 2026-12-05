# Phân biệt pool connection, pool client và client có multiplexing

Trong các hệ thống dùng HTTP, Redis, gRPC, message broker hoặc SDK bên ngoài, từ "pool" có thể chỉ nhiều loại tài nguyên khác nhau. Connection pool giữ các kết nối transport để tái sử dụng. Client pool giữ các object client hoặc session để nhiều caller mượn luân phiên. Client có multiplexing cho phép nhiều request logic dùng chung một kết nối vật lý thông qua nhiều stream hoặc channel độc lập.

Ba mô hình này không thay thế hoàn toàn cho nhau. Một client có thể sở hữu connection pool; một connection HTTP/2 có thể multiplex nhiều request; một ứng dụng vẫn có thể đặt giới hạn số request đang chạy dù transport đã multiplex. Trong module **RUNTIME_RESOURCE_MANAGEMENT**, cần nhận diện đúng loại tài nguyên đang được quản lý để đặt giới hạn, timeout, ownership và cách thu hồi phù hợp.

## 1. Vì sao cần phân biệt ba mô hình?

Giả sử một service gửi 500 request đồng thời tới một API bên ngoài. Có nhiều cách tổ chức:

- Mở một TCP connection mới cho từng request rồi đóng sau khi nhận response.
- Dùng connection pool để tái sử dụng một nhóm TCP connection.
- Dùng một HTTP/2 connection và mở nhiều stream logic trên connection đó.
- Tạo nhiều object client và cho request mượn từng client từ một object pool.

Những cách này có số lượng socket, object, queue, thread và hành vi chờ khác nhau. Nếu nhầm số client với số connection hoặc số stream, cấu hình có thể không giới hạn được tài nguyên thực tế.

Cần trả lời ba câu hỏi riêng:

1. **Transport:** có bao nhiêu connection/socket vật lý đang mở?
2. **Client object:** có bao nhiêu instance client/session đang được giữ hoặc mượn?
3. **Workload:** có bao nhiêu request/stream đang hoạt động và bao nhiêu caller đang chờ?

| Mô hình | Pool hoặc chia sẻ thứ gì? | Đơn vị caller sử dụng | Giới hạn cần theo dõi |
|---|---|---|---|
| Connection pool | Connection vật lý | Connection/lease | Socket, active/idle, acquire wait |
| Client object pool | Client hoặc session object | Client lease | Số instance, borrower, reset và lifecycle |
| Multiplexed client | Một transport có nhiều stream logic | Stream/RPC/request | Concurrent streams, in-flight work, flow control |

## 2. Connection pool là gì?

Connection pool là một tập hợp các kết nối vật lý được tạo trước hoặc tạo theo nhu cầu, sau đó tái sử dụng giữa nhiều lần gọi.

Một connection thường chứa:

- Socket và file descriptor/handle.
- Trạng thái TCP/TLS hoặc transport protocol.
- Send/receive buffer và trạng thái flow control.
- Thông tin xác thực hoặc session ở tầng protocol.
- Tài nguyên do client library và hệ điều hành quản lý.

Caller mượn một connection hoặc một lease từ pool, thực hiện công việc, rồi trả lease. Với API pooled, close() trên object connection thường trả connection về pool; nó không nhất thiết đóng socket vật lý.

Connection pool phù hợp khi connection vật lý tốn chi phí tạo, có giới hạn ở server hoặc cần được tái sử dụng để giảm handshake và connection churn.

## 3. Vòng đời của một connection được pool quản lý

Một connection pool thường có các trạng thái logic:

1. **Create:** tạo connection vật lý và thiết lập transport/session.
2. **Idle:** connection đang ở pool, chưa được caller sử dụng.
3. **Borrow/Acquire:** caller nhận connection hoặc lease.
4. **In use:** caller thực hiện request hoặc thao tác protocol.
5. **Release:** caller trả lease; pool kiểm tra và reset trạng thái cần thiết.
6. **Idle hoặc Evict:** connection được tái sử dụng hoặc loại bỏ nếu stale, hết lifetime hay gặp lỗi.

Không phải mọi pool đều dùng đúng tên trạng thái này, nhưng vòng đời ownership tương tự.

Nếu caller không release, pool xem connection vẫn đang được mượn. Active count tăng, idle giảm và caller mới phải chờ. Nếu release hai lần hoặc dùng connection sau release, hai borrower có thể cùng thao tác một transport và làm hỏng protocol state.

## 4. Pool client là gì?

"Client pool" thường chỉ một tập object client hoặc session mà ứng dụng cho caller mượn. Client object có thể chứa:

- Session state hoặc authentication context riêng.
- Mutable protocol state không an toàn khi chia sẻ.
- Một native handle hoặc event loop riêng.
- Buffer, cache hoặc tài nguyên riêng.
- Một hoặc nhiều connection do client sở hữu.

Khi caller mượn client, nó sử dụng client đó trong một khoảng thời gian độc quyền hoặc theo contract của thư viện. Sau khi xong, caller trả client về pool để reset hoặc chuẩn bị cho lần dùng tiếp theo.

Điểm cần nhớ: **pool client không đồng nghĩa connection pool**. Một client object có thể quản lý nhiều connection; nhiều client object cũng có thể cùng dùng một transport pool nếu thư viện được cấu hình chia sẻ.

Tên gọi "client pool" không được chuẩn hóa chung giữa các thư viện. Cần đọc API để biết pool đang giữ object client, session, channel hay connection.

## 5. Khi nào cần pool object client?

Pool object client có ích khi client:

- Không thread-safe và chỉ một caller được sử dụng tại một thời điểm.
- Mang session state không thể chia sẻ giữa request.
- Có chi phí khởi tạo lớn và không có cơ chế reuse nội bộ.
- Quản lý một tài nguyên native hoặc protocol handle cần giới hạn.
- Phải reset trạng thái trước khi giao cho caller tiếp theo.

Ví dụ, một số thư viện cũ tạo session FTP/SFTP hoặc protocol client có trạng thái đăng nhập, working directory và command sequence trên từng instance. Pool các session đã xác thực có thể giảm thời gian tạo session mới, miễn là mỗi borrower dùng độc quyền và trả lại sau khi reset.

Không nên tạo client pool chỉ vì muốn giới hạn concurrency. Một semaphore hoặc bulkhead có thể giới hạn số request đồng thời mà không nhân bản client object.

## 6. Khi nào không nên pool client object?

Nhiều client hiện đại được thiết kế để dùng chung giữa nhiều thread. Chúng thường giữ connection pool, thread pool, TLS configuration hoặc DNS/cache nội bộ.

Ví dụ, HTTP client, cloud SDK client hoặc gRPC channel thường được tạo một lần theo lifecycle service rồi dùng lại. Tạo một instance mới cho mỗi request có thể làm mất connection reuse, tăng số socket, thread, TLS handshake và memory.

Nếu client thread-safe, chia sẻ một instance thường đơn giản và tiết kiệm hơn việc tạo pool client. Pool object client chỉ nên dùng khi contract hoặc state isolation thực sự yêu cầu.

## 7. Client thread-safe và connection pool bên trong

Một client thread-safe có thể nhận nhiều lời gọi đồng thời. Nó thường điều phối chúng qua các thành phần nội bộ:

- Connection pool hoặc transport manager.
- Executor/event loop.
- DNS và TLS session cache.
- Bộ đếm request đang chạy.
- Retry, timeout và cancellation logic.

Do đó, một client object duy nhất không có nghĩa chỉ có một connection. Ngược lại, 10 client object không nhất thiết có 10 connection nếu chúng chia sẻ một transport manager.

Khi đánh giá thư viện, hãy xác định client có thread-safe không, connection pool thuộc sở hữu ai, có thể chia sẻ pool không và phương thức close/shutdown ảnh hưởng tới tài nguyên nào.

## 8. Multiplexing là gì?

Multiplexing cho phép nhiều đơn vị công việc logic dùng chung một connection vật lý bằng cách phân biệt chúng thành stream, channel hoặc message độc lập.

Trong HTTP/2, một TCP connection có thể mang nhiều HTTP stream đồng thời. Mỗi stream có ID và vòng đời riêng. Request và response của các stream được chia thành frame rồi xen kẽ trên cùng connection.

Vì vậy:

- Một connection vật lý có thể phục vụ nhiều request logic cùng lúc.
- Mỗi request không cần một socket riêng.
- Một stream có thể kết thúc mà connection vẫn tiếp tục phục vụ stream khác.
- Client vẫn cần giới hạn số stream đồng thời và quản lý body của từng stream.

Multiplexing tăng hiệu quả sử dụng transport, nhưng không làm tài nguyên trở nên vô hạn.

Multiplexing cũng không bảo đảm server thực thi mọi request song song trên CPU. Nó cho phép các stream cùng tiến triển và chia sẻ transport; mức xử lý đồng thời còn phụ thuộc scheduler, worker pool, giới hạn backend và loại workload.

## 9. HTTP/1.1 connection pooling và HTTP/2 multiplexing

Hai mô hình có hành vi khác nhau:

| Đặc điểm | HTTP/1.1 connection pool | HTTP/2 multiplexing |
|---|---|---|
| Đơn vị transport | TCP connection | TCP connection |
| Công việc đồng thời trên một connection | Thông thường một exchange tại một thời điểm | Nhiều stream đồng thời |
| Reuse | Request sau dùng lại connection sau khi exchange trước hoàn tất | Nhiều stream chia sẻ connection |
| Giới hạn chính | Số connection trong pool | Số connection và concurrent stream limit |
| Chi phí | Nhiều socket và handshake hơn khi tăng concurrency | Ít socket hơn, nhưng chia sẻ transport |
| Cleanup | Consume/close response để connection có thể reuse | Kết thúc/cancel stream và release body |

HTTP/1.1 có cơ chế pipelining trong đặc tả, nhưng nhiều client phổ biến không dùng nó hoặc hạn chế hỗ trợ. Trong thiết kế thông thường, hãy giả định một connection HTTP/1.1 chỉ xử lý một exchange đang hoạt động tại một thời điểm.

HTTP/2 không loại bỏ connection pool. Client vẫn có thể quản lý nhiều HTTP/2 connection tới cùng origin để tăng capacity hoặc cô lập tải. Pooling và multiplexing là hai lớp có thể cùng tồn tại.

## 10. Multiplexing không phải là mở nhiều socket

Một HTTP/2 connection có thể mang nhiều stream nhưng vẫn chỉ có một TCP socket. Mỗi stream không tương ứng với một file descriptor riêng.

Điều này giảm số socket và chi phí handshake, nhưng nhiều stream cùng chia sẻ:

- Băng thông và congestion window của TCP connection.
- TCP receive/send buffers.
- TLS session và transport lifecycle.
- Connection-level flow control.
- Một số giới hạn phía server/proxy.

Nếu connection vật lý bị reset hoặc đứt mạng, nhiều stream đang hoạt động trên connection đó có thể cùng thất bại. Đây là một failure domain lớn hơn so với nhiều connection độc lập.

## 11. Concurrent stream limit và flow control

HTTP/2 cho phép peer công bố giới hạn số stream đồng thời qua SETTINGS_MAX_CONCURRENT_STREAMS. Giới hạn có thể thay đổi trong suốt connection lifetime và có thể khác giữa hai hướng.

Ngoài stream limit, HTTP/2 còn có flow control ở cấp stream và cấp connection. Flow control ngăn sender đẩy dữ liệu nhanh hơn khả năng receiver tiếp nhận.

Vì vậy, số stream có thể mở không đồng nghĩa mọi stream đều truyền dữ liệu tối đa cùng lúc. Một response lớn hoặc consumer đọc chậm có thể giữ stream và flow-control window lâu hơn dự kiến.

Khi stream limit đã đạt, client có thể xếp request chờ, mở thêm connection nếu implementation cho phép, hoặc áp dụng queue/timeout. Hành vi cụ thể phụ thuộc thư viện và cấu hình.

## 12. HTTP/2 vẫn có head-of-line blocking ở tầng TCP

Các stream HTTP/2 độc lập ở tầng giao thức, nhưng cùng đi qua một TCP byte stream. Khi một TCP segment bị mất, TCP phải phục hồi thứ tự byte trước khi dữ liệu phía sau được giao cho HTTP/2. Vì thế, packet loss có thể làm chậm nhiều stream cùng connection.

Đây là head-of-line blocking ở tầng transport. Multiplexing loại bỏ việc một response chậm bắt buộc phải hoàn tất trước khi gửi frame của response khác, nhưng không loại bỏ mọi dạng blocking.

HTTP/3 dùng QUIC trên UDP và có stream transport riêng, nên mất packet của một stream không nhất thiết chặn việc giao dữ liệu của các stream khác. Tuy nhiên, các stream vẫn chia sẻ congestion control, connection-level flow control và tài nguyên của connection.

## 13. HTTP/3 và multiplexing qua QUIC

HTTP/3 ánh xạ HTTP semantics lên QUIC streams. QUIC cung cấp nhiều stream hai chiều trên một connection và quản lý retransmission, encryption cùng transport state trong user space.

Một số khác biệt đáng chú ý:

- Stream có thứ tự byte riêng, giảm head-of-line blocking giữa các stream khi packet của stream khác bị mất.
- Connection vẫn có giới hạn stream và flow control.
- Connection migration có thể hỗ trợ thay đổi network path trong một số tình huống.
- UDP/NAT/firewall policy có thể ảnh hưởng khả năng sử dụng HTTP/3.
- Client có thể fallback sang HTTP/2 hoặc HTTP/1.1 tùy negotiation và môi trường.

Không nên giả định cấu hình "HTTP/3 enabled" có nghĩa mọi request đang dùng HTTP/3. Quan sát protocol thực tế được thương lượng và đo trên đường mạng production.

## 14. gRPC channel và RPC multiplexing

gRPC thường chạy trên HTTP/2. Một Channel đại diện cho kết nối logic tới một target và có thể quản lý nhiều transport connection/subchannel tùy implementation, resolver và load balancing policy.

Nhiều RPC có thể dùng chung channel; mỗi RPC thường được ánh xạ thành một HTTP/2 stream. Vì vậy, ứng dụng thường tái sử dụng channel lâu dài thay vì tạo channel cho từng RPC.

Ví dụ minh họa:

~~~java
ManagedChannel channel = ManagedChannelBuilder
        .forAddress("orders.internal", 443)
        .useTransportSecurity()
        .build();

OrdersGrpc.OrdersBlockingStub stub =
        OrdersGrpc.newBlockingStub(channel);

OrderReply reply = stub.getOrder(
        OrderRequest.newBuilder()
                .setOrderId("order-123")
                .build()
);
~~~

Ví dụ lược bỏ import và phần shutdown. Channel được tạo theo lifecycle service và cần được shutdown khi service dừng. Stub thường là object nhẹ được tạo từ channel; không cần tạo một channel mới cho mỗi RPC. Kiểm tra contract thread-safety của stub và các interceptor/state tùy chỉnh trong phiên bản thư viện.

## 15. Phân biệt channel, connection và stream trong gRPC

Các khái niệm này thuộc những lớp khác nhau:

- **Channel:** abstraction client dùng để gọi một target; có thể quản lý resolution, load balancing và transport.
- **Connection:** transport vật lý tới backend, thường là TCP/TLS.
- **HTTP/2 stream:** luồng logic chuyên chở một RPC.
- **RPC call:** thao tác nghiệp vụ có deadline, metadata, status và cancellation.

Một channel có thể quản lý nhiều connection theo topology và policy. Một connection có thể mang nhiều stream. Một RPC thường gắn với một stream trong suốt thời gian call.

Không đặt giới hạn concurrency chỉ bằng số channel. Nếu mỗi channel multiplex nhiều RPC, số RPC đồng thời có thể lớn hơn nhiều số channel.

## 16. Pooling và multiplexing có thể kết hợp

Các mô hình không loại trừ nhau:

1. Một client object dùng một connection pool.
2. Connection pool chứa nhiều HTTP/2 connection.
3. Mỗi HTTP/2 connection mang nhiều stream.
4. Ứng dụng đặt một semaphore để giới hạn tổng số request in-flight.
5. Mỗi response body được consume hoặc close để giải phóng stream.

Ví dụ, một service có một HttpClient dùng chung, client quản lý transport nội bộ, HTTP/2 multiplex nhiều request và admission gate giới hạn tổng số request đang xử lý. Đây là mô hình kết hợp client reuse, connection management và workload concurrency control.

Cần đo từng lớp riêng. Số client object, số connection và số stream không thể dùng thay thế nhau trong dashboard.

## 17. Chọn mô hình theo đặc tính thư viện

| Tình huống | Mô hình thường phù hợp | Lý do |
|---|---|---|
| JDBC connection | Connection pool | Mỗi borrower cần session/transaction độc lập |
| HTTP/1.1 client | Shared client + connection pool | Tái sử dụng socket giữa các exchange |
| HTTP/2 client | Shared client + multiplexing; có thể nhiều connection | Nhiều stream chia sẻ transport |
| gRPC | Shared Channel + RPC streams | Channel quản lý transport và RPC concurrency |
| Thread-safe cloud SDK | Shared client | Client thường quản lý connection pool nội bộ |
| Stateful non-thread-safe session | Client/session object pool | Mỗi borrower cần state riêng |
| Message consumer có partition ownership | Client/consumer theo ownership model | Không thể tùy ý chia sẻ một consumer stateful |
| Redis async client | Shared client/connection theo protocol và thư viện | Có thể multiplex command; một số command cần connection riêng |

Đây là hướng chọn phổ biến, không thay thế tài liệu cụ thể. Một số thư viện dùng thuật ngữ "client pool" để chỉ connection pool hoặc channel pool; hãy kiểm tra object thực sự được mượn.

## 18. Chọn shared client cho HTTP trong Java

Java HttpClient có thể được tạo một lần và dùng cho nhiều request. Có thể đặt HTTP/2 làm phiên bản mong muốn:

~~~java
private final HttpClient client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_2)
        .connectTimeout(Duration.ofSeconds(2))
        .build();

CompletableFuture<HttpResponse<Void>> ping(HttpRequest request) {
    return client.sendAsync(
            request,
            HttpResponse.BodyHandlers.discarding()
    );
}
~~~

version(HTTP_2) là phiên bản ưu tiên; giao thức thực tế phụ thuộc negotiation và khả năng server. Có thể xem response.version() để biết phiên bản đã dùng.

discarding() phù hợp khi ứng dụng chỉ cần status/headers và không cần body. Future hoàn tất sau khi body được xử lý theo handler. Nếu dùng streaming handler, ứng dụng phải giữ và đóng body stream theo contract.

Không tạo HttpClient mới cho mỗi request chỉ để có concurrency. Tái sử dụng client và đặt giới hạn số request in-flight ở tầng ứng dụng nếu cần bảo vệ downstream.

## 19. Giới hạn số request in-flight độc lập với transport pool

Một connection pool giới hạn số connection vật lý. Multiplexing giới hạn hoặc mở rộng số stream trên connection. Nhưng ứng dụng còn cần kiểm soát tổng số request logic đang xử lý.

Ví dụ, một semaphore có thể giới hạn số request đang in-flight:

~~~java
private final Semaphore inFlight = new Semaphore(100);

CompletableFuture<HttpResponse<Void>> sendBounded(
        HttpClient client,
        HttpRequest request) {

    if (!inFlight.tryAcquire()) {
        throw new RejectedExecutionException(
                "Outbound request capacity is full");
    }

    CompletableFuture<HttpResponse<Void>> call;
    try {
        call = client.sendAsync(
                request,
                HttpResponse.BodyHandlers.discarding()
        );
    } catch (RuntimeException failure) {
        inFlight.release();
        throw failure;
    }

    call.whenComplete((response, failure) -> inFlight.release());
    return call;
}
~~~

Ví dụ lược bỏ import. Semaphore dùng chung theo client/dependency, không tạo mới theo request. Nếu sendAsync ném lỗi đồng bộ, permit được trả ngay. Khi future hoàn tất, permit được trả dù request thành công hay thất bại.

Ví dụ dùng discarding() để future bao trùm việc tiêu thụ body. Nếu thay bằng ofInputStream(), future có thể hoàn tất khi stream sẵn sàng, trước khi ứng dụng đọc xong body; khi đó permit phải được giữ tới lúc stream thực sự được đóng, ví dụ gắn cleanup vào stage xử lý body cuối cùng.

## 20. Sizing connection pool, stream limit và in-flight limit

Ba giới hạn cần được tính riêng:

- **Connection maximum:** số transport connection vật lý tối đa.
- **Concurrent stream limit:** số stream đồng thời trên mỗi connection theo peer/client policy.
- **In-flight request limit:** số request logic ứng dụng cho phép chạy đồng thời.

Với HTTP/2, một ước lượng capacity transport có thể là:

~~~text
approximate stream capacity
    = usable HTTP/2 connections
      x concurrent streams per connection
~~~

Đây chỉ là giới hạn danh nghĩa. Server có thể thay đổi stream limit; một số stream đang mở không sử dụng dữ liệu; flow control, bandwidth, CPU và downstream capacity mới quyết định throughput thực tế.

Nếu một connection có stream limit cao, không có nghĩa ứng dụng nên gửi tối đa từng đó request. Đặt in-flight limit theo latency budget, memory budget và năng lực service đích.

## 21. Timeout theo từng lớp

Không dùng một timeout chung để thay thế mọi timeout:

| Timeout | Phạm vi |
|---|---|
| Pool acquire timeout | Chờ connection hoặc client object từ pool |
| Connect timeout | Thiết lập transport connection |
| TLS handshake timeout | Thiết lập TLS nếu client hỗ trợ riêng |
| Stream/request timeout | Deadline của một request logic |
| Read/body idle timeout | Khoảng chờ dữ liệu tiếp theo theo API |
| Client operation deadline | Tổng thời gian operation |
| Client shutdown timeout | Thời gian chờ các operation kết thúc khi đóng client |

Với multiplexing, một stream bị chậm không nhất thiết chiếm toàn bộ connection, nhưng nó vẫn giữ stream state, buffers, application context và một phần flow-control budget. Cần deadline cho từng request để stream không sống vô hạn.

## 22. Response body và release connection/stream

Transport reuse phụ thuộc cách response body được kết thúc:

- HTTP/1.1: đọc hết body hoặc để client đóng/loại bỏ connection theo contract.
- HTTP/2: consume body đến EOF hoặc cancel/reset stream; connection có thể tiếp tục phục vụ stream khác.
- HTTP/3: kết thúc hoặc cancel QUIC stream; connection có thể tiếp tục phục vụ stream khác.
- Client/session pool: trả object về pool sau khi mọi operation đã kết thúc và state đã được reset theo contract.

Không bỏ response body chưa đọc rồi giữ client object trong cache. Client còn sống không có nghĩa stream của response đã được release.

Nếu callback bất đồng bộ tiếp tục đọc body, ownership của stream phải được chuyển rõ và stage đại diện cho toàn bộ thời gian sử dụng body.

## 23. Multiplexing không loại bỏ backpressure

Một HTTP/2 connection có thể chứa nhiều stream, nhưng nếu producer tạo stream nhanh hơn consumer xử lý, ứng dụng vẫn tích lũy request và response buffers.

Cần có:

- Bounded queue hoặc admission gate.
- In-flight limit theo dependency.
- Deadline và cancellation cho từng request.
- Backpressure khi dùng reactive/publisher API.
- Giới hạn response body và decoded payload.
- Giới hạn số stream tải lớn đồng thời.
- Tách workload latency-sensitive khỏi bulk transfer nếu cần.

Multiplexing giúp chia sẻ transport hiệu quả hơn; nó không phải cơ chế load shedding.

## 24. Khi nào nên dùng nhiều connection dù đã có multiplexing?

Nhiều connection có thể hữu ích khi:

- Một connection đã chạm concurrent stream limit.
- Một connection đơn không đủ throughput hoặc bị giới hạn flow control.
- Cần cô lập workload có response lớn và nhỏ.
- Muốn giảm failure domain khi một transport connection reset.
- Có nhiều backend/route và load balancing yêu cầu nhiều transport.
- Connection đơn gặp packet loss hoặc congestion kéo dài.

Tuy nhiên, mở thêm connection làm tăng socket, TLS state, kernel buffers và chi phí server. Không tăng connection count chỉ để làm pending queue giảm nếu nguyên nhân thật là downstream đã bão hòa.

## 25. Ownership và cleanup khi dùng client pool

Với client object pool, hợp đồng cần xác định:

- Ai tạo và đóng client vật lý?
- Borrower có quyền đóng client hay chỉ trả lease?
- Trạng thái nào phải reset trước khi trả pool?
- Client có được dùng đồng thời không?
- Nếu borrower timeout hoặc bị cancel, ai cleanup?
- Nếu client hỏng, pool loại bỏ hay tái tạo như thế nào?

Với connection pool, hợp đồng cần xác định connection được borrow độc quyền hay chia sẻ qua multiplexing, khi nào release và lỗi nào khiến connection bị evict.

Với multiplexed client, response stream có ownership riêng. Đóng một stream không nhất thiết đóng connection; đóng client/channel có thể ảnh hưởng mọi stream. Không gọi shutdown client trong cleanup của từng request.

## 26. Quản lý shutdown theo thứ tự

Khi service dừng, cần ngừng nhận công việc mới trước khi đóng transport:

1. Đóng admission gate hoặc chuyển service sang trạng thái draining.
2. Từ chối request mới hoặc chuyển chúng sang instance khác.
3. Chờ các request/stream đang hoạt động trong một khoảng grace period.
4. Cancel operation còn lại theo policy.
5. Đóng response body, stream và lease còn được quản lý.
6. Shutdown client/channel/connection pool và executor do service sở hữu.
7. Ghi nhận operation chưa kết thúc và lỗi cleanup.

Nếu đóng client quá sớm, mọi request đang chạy có thể cùng thất bại. Nếu chờ vô hạn, shutdown có thể không hoàn tất. Grace period cần phù hợp với request deadline và orchestrator termination grace period.

## 27. Metrics cần quan sát theo từng lớp

| Metric | Tầng | Mục đích |
|---|---|---|
| client_instances | Client object | Số client/session đang tồn tại |
| client_pool_active/idle/pending | Client pool | Mức sử dụng và queue |
| transport_connections_active/idle | Connection pool | Socket/connection đang mở |
| connection_creation_total | Transport | Tốc độ tạo connection |
| connection_reuse_total | Transport | Hiệu quả reuse |
| http2_streams_active | Multiplexing | Số stream đang mở |
| http2_stream_limit | Multiplexing | Giới hạn stream được quan sát |
| requests_in_flight | Application | Request logic đang hoạt động |
| request_admission_rejected_total | Application | Request bị từ chối vì capacity |
| pool_acquire_wait_seconds | Pool | Thời gian chờ acquire |
| request_duration_seconds | Application | Latency end-to-end |
| response_body_bytes | Stream/body | Lượng dữ liệu tiêu thụ |
| stream_cancel_total | Multiplexing | Số stream bị cancel |
| client_shutdown_pending | Lifecycle | Operation còn tồn tại lúc shutdown |

Tên metric chỉ là gợi ý; thư viện có thể cung cấp tên khác hoặc không công bố mọi số liệu. Dùng label có cardinality thấp như client name, destination group, protocol và outcome. Không đưa request ID, URL động hoặc stream ID vào metric label.

## 28. Cách đọc dấu hiệu quá tải

| Quan sát | Hướng điều tra |
|---|---|
| Connection pool active = max, pending tăng | Thiếu connection hoặc connection hold quá lâu |
| Connection count thấp nhưng HTTP/2 streams active cao | Một số connection đang multiplex nhiều request |
| Stream limit đạt, request queue tăng | Client/server concurrent stream limit |
| Requests in-flight tăng, pool còn capacity | Admission limit chưa đủ chặt hoặc client multiplexing nhận quá nhiều request |
| Client instance tăng theo request rate | Có thể đang tạo client theo request |
| Connection creation rate cao, reuse thấp | Client/pool lifecycle hoặc response body cleanup |
| HTTP/2 connection reset làm nhiều request lỗi cùng lúc | Failure domain của multiplexed connection |
| Pool acquire wait thấp nhưng request latency cao | Chậm ở stream, server, body processing hoặc dependency khác |
| Pending thấp nhưng heap tăng | Response buffers, request context hoặc client/session leak |

Luôn đối chiếu metrics theo cùng timeline và theo destination. Một connection có nhiều stream không có nghĩa server xử lý chúng hiệu quả; cần xem response latency và downstream saturation.

## 29. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Đồng nhất client object với connection | Tính sai socket và concurrency budget | Đo client, connection và request riêng |
| Tạo client mới cho mỗi request | Mất reuse, tăng socket/thread/handshake | Dùng shared thread-safe client |
| Pool client thread-safe không cần thiết | Tăng object và có thể nhân bản connection pool | Chia sẻ client theo contract |
| Chỉ giới hạn connection khi dùng HTTP/2 | Nhiều stream/request vẫn có thể vượt capacity | Thêm in-flight limit |
| Nghĩ multiplexing là vô hạn | Stream, flow control và server vẫn có giới hạn | Theo dõi concurrent stream và backpressure |
| Không đóng response body | Stream/connection có thể không được release | Consume, close hoặc cancel đúng API |
| Đóng client sau mỗi request | Cắt connection reuse và gây churn | Đóng client theo lifecycle service |
| Pool nhiều client cùng tạo pool riêng | Nhân số socket và idle connection | Chia sẻ transport hoặc tính tổng budget |
| Dùng chung client stateful không an toàn | Request lẫn session/configuration | Dùng session riêng hoặc pool object có reset |
| Tăng connection khi downstream bão hòa | Tăng tải và giảm ổn định | Admission control, load shedding và sizing theo năng lực đích |

## 30. Quy trình chọn mô hình pooling

1. **Đọc contract thư viện:** client thread-safe không, object nào closeable và ai sở hữu transport?
2. **Xác định tài nguyên vật lý:** socket, channel, session, native handle hay event loop.
3. **Xác định đơn vị logic:** request, stream, RPC, command hay session.
4. **Chọn reuse model:** connection pool, shared client, client object pool hoặc multiplexing.
5. **Tính capacity:** connection maximum, stream limit, client count và in-flight request limit.
6. **Đặt admission và timeout:** giới hạn caller chờ, request deadline và body processing.
7. **Định nghĩa release:** trả lease, close response, cancel stream hoặc shutdown client.
8. **Định nghĩa failure policy:** stale connection, stream reset, client invalidation và retry.
9. **Instrument:** đo object, connection, stream, pending, reuse và latency riêng.
10. **Load test:** burst, packet loss, slow consumer, server stream limit, cancellation và shutdown.

## 31. Checklist review

- [ ] Đã phân biệt client instance, physical connection và logical stream/request.
- [ ] Đã đọc contract thread-safety của client và stub.
- [ ] Client thread-safe được tái sử dụng theo lifecycle service.
- [ ] Client object pool chỉ dùng khi state hoặc contract yêu cầu.
- [ ] Connection pool có maximum, idle/lifetime policy và acquire timeout.
- [ ] HTTP/2/HTTP/3 stream limit được tính riêng với connection count.
- [ ] Có in-flight request limit và bounded admission.
- [ ] Response body được consume, close hoặc cancel đúng contract.
- [ ] Không shutdown client/channel trong cleanup của một request.
- [ ] Client/session được reset hoặc evict đúng cách khi trả pool.
- [ ] Có timeout cho request và body stream.
- [ ] Có backpressure và giới hạn response buffer/queue.
- [ ] Connection budget tính cả mọi client/pool và replica.
- [ ] Metrics phân biệt client, connection, stream và pending request.
- [ ] Đã kiểm thử connection reset, stream cancel, pool saturation và shutdown.

Connection pool quản lý transport vật lý; client pool quản lý object client/session; multiplexing cho nhiều request logic chia sẻ một connection. Một hệ thống có thể dùng đồng thời cả ba, vì vậy hãy đo và giới hạn từng lớp riêng. Ưu tiên chia sẻ client thread-safe, chỉ pool object có state độc quyền khi cần, và đặt in-flight/backpressure limit ngay cả khi HTTP/2 hoặc HTTP/3 hỗ trợ nhiều stream. Khi ownership, timeout và cleanup được xác định ở đúng lớp, ứng dụng giảm connection churn, tránh queue không giới hạn và giữ được ngân sách socket, thread, buffer cùng memory.

