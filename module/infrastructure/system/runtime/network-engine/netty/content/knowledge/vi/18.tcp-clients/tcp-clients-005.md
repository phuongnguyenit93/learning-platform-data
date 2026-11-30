# Lưu trạng thái yêu cầu đang chờ phản hồi

Trong chương **TCP client** của mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**, client bất đồng bộ không thể giả định rằng sau khi gọi `writeAndFlush(request)`, câu trả lời tương ứng sẽ xuất hiện ngay trong cùng lời gọi. Một `Channel` TCP có thể đang chờ nhiều request đồng thời; các response đến sau, có thể được xử lý bất đồng bộ, đến đảo thứ tự theo giao thức ứng dụng, hoặc không đến vì timeout, đóng kết nối hay lỗi server.

Vấn đề cần giải quyết là **lưu trạng thái yêu cầu đang chờ phản hồi** (*pending requests*): khi gửi một request, client tạo một bản ghi tạm có **request ID**, đối tượng biểu diễn kết quả, deadline và những metadata cần để hoàn tất hoặc thất bại request. Khi response tới, client dùng request ID để tìm bản ghi đúng; khi timeout hoặc Channel đóng, client giải phóng bản ghi, hoàn tất kết quả bằng lỗi và không giữ trạng thái vô hạn.

Hãy tưởng tượng client gửi liên tiếp:

```text
send request #101: lấy hồ sơ
send request #102: tra cứu tồn kho
send request #103: kiểm tra quyền
```

Response có thể hoàn thành theo thứ tự `#103`, `#101`, `#102` nếu server xử lý song song và protocol hỗ trợ nhiều request in-flight. Chỉ dùng một biến `lastRequest` hoặc FIFO queue theo giả định response luôn đúng thứ tự có thể ghép sai kết quả. Một bảng `pendingById` giúp xác định request nào sở hữu mỗi response.

> **Nguyên tắc:** `ChannelFuture` của `writeAndFlush` cho biết kết quả của thao tác ghi, **không phải** kết quả nghiệp vụ của request. Một request/response protocol cần **một future hoặc promise riêng**, được hoàn tất bởi response có correlation ID phù hợp, timeout, write failure hoặc đóng kết nối.

Bài gắn với mục tiêu dịch vụ **RUNTIME_NETWORK_ENGINE_NETTY**: xây client/server mạng bất đồng bộ, hiểu EventLoop, Channel, codec, reference counting, backpressure và TLS; biết kiểm thử bằng `EmbeddedChannel` và tuyệt đối tránh chờ blocking trên EventLoop.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích tại sao cần theo dõi pending request trong TCP client có nhiều thao tác bất đồng bộ.
2. Thiết kế một wire protocol có request ID và response type để ghép kết quả chính xác.
3. Phân biệt write completion, response completion, timeout và cancellation.
4. Xây bảng `Map<requestId, PendingRequest>` có lifetime rõ ràng theo từng Channel.
5. Đăng ký pending trước khi write, tạo deadline, xóa pending khi response/error/timeout và xử lý close.
6. Giải quyết response đến muộn, không có ID, trùng ID, response không hợp lệ và ID wraparound.
7. Giới hạn số pending request, lượng memory và số task đưa vào EventLoop để chống quá tải.
8. Dùng EventLoop làm nơi tuần tự hóa việc cập nhật map mà không block I/O.
9. Không giữ `ByteBuf` inbound sau khi handler auto-release; chỉ giữ dữ liệu ứng dụng thật sự cần.
10. Viết TCP client/server Netty 4.1.x và kiểm thử với `EmbeddedChannel`, kể cả response đảo thứ tự.

## 2. Vì sao write Future không đủ để biết request đã xong?

Netty trả về một `ChannelFuture` khi code gọi `channel.writeAndFlush(msg)`.

```java
ChannelFuture writeFuture = channel.writeAndFlush(outbound);

writeFuture.addListener(done -> {
    if (done.isSuccess()) {
        System.out.println("Write completed");
    } else {
        System.err.println("Write failed: " + done.cause());
    }
});
```

Write thành công không có nghĩa server đã:

- Nhận đủ frame và decode message.
- Xác thực request.
- Thực hiện nghiệp vụ hoặc commit transaction.
- Tạo response.
- Gửi response trở về.
- Đảm bảo response đã được client xử lý.

Tương tự, write thất bại cho biết đường ghi bị lỗi, nhưng không luôn chứng minh server chưa từng xử lý request ở trường hợp kết nối đứt sau khi một phần dữ liệu đã đi ra. Với request có tác dụng phụ, cần **idempotency key** hoặc cơ chế truy vấn trạng thái khi retry.

### 2.1. Hai vòng đời khác nhau

```mermaid
sequenceDiagram
    participant Caller as Caller
    participant Client as Netty Client
    participant Server as TCP Server

    Caller->>Client: request(payload)
    Client->>Client: reserve slot, put pending[id]
    Client->>Server: writeAndFlush(frame[id])
    Note over Client: ChannelFuture của write hoàn tất
    Server->>Server: xử lý nghiệp vụ
    Server-->>Client: response[id]
    Client->>Client: remove pending[id], cancel deadline
    Client-->>Caller: requestFuture completed
```

Một request future có thể ở trạng thái `PENDING` khi write future đã `SUCCESS`. Đây là điều bình thường.

### 2.2. Những nguyên nhân khiến pending không tự biến mất

- Server không phản hồi hoặc xử lý quá chậm.
- Server trả response sai ID.
- Frame lỗi/decoder không parse được response.
- Kết nối đóng mà client không dọn các request đang chờ.
- Caller hủy request nhưng map vẫn giữ future và timer.
- Client reconnect nhưng còn giữ pending của Channel cũ.
- Response đến sau deadline, không còn request hợp lệ để nhận.
- Business callback bị block, làm EventLoop chậm xử lý response và timeout.

Không có cleanup và quota, map pending có thể tăng đến OOM ngay cả khi Netty buffer được release đúng.

## 3. Thiết kế wire protocol có correlation ID

Ví dụ xuyên suốt bài dùng định dạng nhị phân:

```text
+---------------------+------------------+----------+----------------+
| length: 4 B         | requestId: 4 B   | kind: 1 B| UTF-8 body      |
+---------------------+------------------+----------+----------------+
  big-endian              big-endian

length = 4 + 1 + body.length
Tổng frame trên wire = 4 + length
```

Quy ước:

- `requestId` là số nguyên dương 32-bit, do client cấp **duy nhất trong một phiên Channel**.
- `kind = 1`: request từ client tới server.
- `kind = 2`: response thành công.
- `kind = 3`: response lỗi.
- `body` là UTF-8 payload, tối đa 4096 byte trong demo.
- `length` là số byte **sau length field**: 4 byte ID + 1 byte kind + payload.

### 3.1. Ví dụ bytes

Request ID = 7, kind = 1, body = `PING` gồm 4 byte:

```text
00 00 00 09   00 00 00 07   01   50 49 4E 47
| length=9 |  | id = 7   | |K|  | P  I  N  G|
```

Độ dài toàn frame: `4 + 9 = 13` byte. Server trả:

```text
00 00 00 09   00 00 00 07   02   50 4F 4E 47
| length=9 |  | id = 7   | |K|  | P  O  N  G|
```

Client nhận response ID 7 và tìm `pendingById.get(7)`. Không dùng “request mới gửi gần nhất” để suy ra response thuộc ai.

### 3.2. Chọn phạm vi duy nhất cho request ID

| Phạm vi | Cách bảo đảm | Lưu ý |
| --- | --- | --- |
| Một Channel/connection | Bộ đếm tăng dần, không trùng các request đang sống | Phổ biến cho TCP request/response |
| Qua các lần reconnect | Kết hợp connection/session ID hoặc UUID nếu protocol cần | ID 7 trên Channel mới không đồng nghĩa ID 7 của phiên cũ |
| Nhiều client instance | ID + client identity/session identity | Phục vụ tracing và routing |
| Hệ thống nghiệp vụ có retry | Idempotency key ổn định qua retry | Khác correlation ID chỉ để tìm response |

**Correlation ID không tự biến request thành idempotent.** ID nhận biết response thuộc request nào trong kênh; idempotency key kiểm soát tác dụng phụ khi thực hiện lại nghiệp vụ.

### 3.3. Những protocol không hỗ trợ nhiều request in-flight

Nếu server bảo đảm một request tại một thời điểm và không trả response ID, client có thể dùng một pending slot rồi đợi response trước khi gửi tiếp. Tuy nhiên phải **cố định contract đó** và có timeout/close policy. Không tự dùng FIFO khi server thực tế có thể trả response đảo thứ tự hoặc phát event không được yêu cầu.

## 4. Cấu trúc một PendingRequest

Một bản ghi pending nên giữ **tối thiểu những gì cần thiết**:

| Trường | Ý nghĩa | Vòng đời |
| --- | --- | --- |
| `requestId` | Khóa để đối chiếu response | Từ lúc cấp ID tới khi kết thúc request |
| `future/promise` | Trả kết quả bất đồng bộ cho caller | Hoàn tất một lần |
| `timeoutTask` | Hủy chờ khi quá deadline | Hủy khi response/error/cancel |
| `createdAt/deadline` | Đo latency và xác định timeout | Tùy nhu cầu metrics |
| `operation/expectedKind` | Kiểm tra response theo protocol | Tránh nhầm loại reply |
| `requestBody` hoặc metadata | Chỉ khi cần cho retry/tracing an toàn | Không giữ payload lớn khi không cần |
| `reservationToken` | Quota đã cấp cho pending | Trả đúng một lần |

Không lưu reference trực tiếp tới inbound `ByteBuf` nếu business chỉ cần một String hoặc DTO nhỏ đã parse. `SimpleChannelInboundHandler<ByteBuf>` có thể auto-release buffer khi `channelRead0` kết thúc; giữ nguyên reference mà không retain/copy sẽ gây use-after-release. Retain vô hạn lại khiến direct memory không được trả về allocator.

### 4.1. Các trạng thái kết thúc

```mermaid
stateDiagram-v2
    [*] --> QUEUED: Caller được nhận
    QUEUED --> PENDING: đăng ký và write request
    QUEUED --> CANCELLED: hủy trước khi write
    PENDING --> COMPLETED: response đúng ID
    PENDING --> REMOTE_ERROR: response type ERR
    PENDING --> TIMED_OUT: deadline
    PENDING --> CANCELLED: caller cancel
    PENDING --> WRITE_FAILED: ChannelFuture failure
    PENDING --> CONNECTION_CLOSED: channelInactive
    COMPLETED --> [*]
    REMOTE_ERROR --> [*]
    TIMED_OUT --> [*]
    CANCELLED --> [*]
    WRITE_FAILED --> [*]
    CONNECTION_CLOSED --> [*]
```

Mỗi request phải kết thúc **đúng một lần**. Một response và timeout có thể xảy ra rất sát nhau; hệ thống phải chọn một đường thắng và đường còn lại không được trả quota lần thứ hai.

## 5. Map theo Channel và quyền sở hữu EventLoop

Một cấu trúc điển hình:

```java
private final Map<Integer, PendingRequest> pendingById =
    new HashMap<>();
```

Nếu toàn bộ thao tác thêm/xóa/tìm map xảy ra trên **EventLoop của Channel**, `HashMap` là đủ cho state riêng connection. Những thread bên ngoài không được tự gọi `pendingById.put` hoặc `remove`.

```java
channel.eventLoop().execute(() -> {
    // Chỉ tại đây mới truy cập map và state của Channel.
    registerAndSendRequest(...);
});
```

Handler inbound, timeout task và write Future listener thuộc Channel thường cũng chạy trên executor của Channel. Nếu callback từ `CompletableFuture` có thể được kích hoạt ở thread bất kỳ, hãy **dispatch việc thay đổi map về EventLoop**.

### 5.1. Vì sao không cần ConcurrentHashMap cho mọi trường hợp?

Dùng `ConcurrentHashMap` có thể che vấn đề ownership, nhưng không làm chuỗi thao tác “check slot → allocate ID → put map → schedule timer → write” trở thành một transaction. Khi các bước được tuần tự hóa trong EventLoop, reasoning đơn giản hơn.

Ngược lại, nếu kiến trúc buộc nhiều thread trực tiếp cập nhật pending map, cần synchronization cho cả các invariant kết hợp, không chỉ thay loại Map.

### 5.2. Trạng thái pending phải gắn với đúng phiên

Mỗi kết nối có thể dùng một handler mới và map mới:

```text
Connection A:
  pendingById: {1, 2, 3}

Connection A disconnect:
  failAll + clear map

Connection B (reconnect):
  pendingById: {}  // Session mới.
```

Không mang pending của A sang B rồi “chờ tiếp” nếu protocol không hỗ trợ resume. Response của phiên cũ không nên hoàn tất future thuộc phiên mới.

## 6. Đăng ký trước write, xóa khi hoàn tất

Một flow an toàn:

1. Kiểm tra Channel active và request hợp lệ.
2. Kiểm tra **pending slot limit** và memory budget.
3. Cấp request ID chưa từng tái sử dụng trong cùng phiên.
4. Tạo `PendingRequest` và deadline task.
5. Đưa bản ghi vào `pendingById` **trước khi gọi write**.
6. Encode frame và `writeAndFlush`.
7. Theo dõi write failure để fail pending.
8. Khi response đến: tìm theo ID, remove, cancel timer, trả permit, complete future.
9. Khi timeout/cancel/close: remove, cancel timer, trả permit, complete future bằng lỗi nếu chưa bị caller hủy.

Tại sao bước 5 đứng trước bước 6? Nếu server hoặc `EmbeddedChannel` phản hồi rất nhanh, response handler có thể chạy trước khi client kịp đăng ký request nếu bạn write rồi mới add map. Khi đó response bị coi là không có owner.

### 6.1. Thứ tự “remove trước complete” rất quan trọng

Ví dụ logic:

```java
PendingRequest p = pendingById.remove(responseId);
if (p == null) {
    // Late, duplicate, unsolicited hoặc ID không hợp lệ.
    return;
}

p.timeoutTask.cancel(false);
releasePendingSlot();
p.result.complete(decodedResponse);
```

Việc remove, hủy deadline và trả slot **trước khi complete** làm invariant dễ duy trì. `CompletableFuture.complete` có thể gọi callback người dùng đồng bộ trên thread đang complete; callback đó có thể gửi request mới hoặc đọc metrics. Không nên để map còn giữ bản ghi đã hoàn tất trong khi callback đang chạy.

**Lưu ý quan trọng:** Callback gắn bằng `thenApply(...)` hoặc `whenComplete(...)` có thể chạy trên EventLoop, do đó không làm I/O blocking trong các callback này. Dùng `thenApplyAsync(..., boundedBusinessExecutor)` cho công việc nặng.

## 7. Timeout: không chờ response vô thời hạn

Mỗi request cần timeout hợp lý cho operation. Trong Netty có thể lên lịch bằng EventLoop:

```java
ScheduledFuture<?> timeoutTask =
    ctx.executor().schedule(
        () -> failPending(
            requestId,
            new TimeoutException("Response deadline exceeded")),
        2,
        TimeUnit.SECONDS);
```

Lịch timeout không phải deadline thời gian thực cứng: nếu EventLoop bị block, callback timeout cũng bị trì hoãn. Vì vậy tránh `Thread.sleep()`, `Future.get()`, JDBC blocking hoặc xử lý CPU nặng trong Channel handler.

### 7.1. Timeout nghĩa là gì?

Timeout của client nghĩa là **client dừng chờ kết quả trong deadline đó**, không chứng minh server chưa thực hiện request. Server có thể đã commit thao tác nhưng response bị mất hoặc chậm.

| Tình huống | Trạng thái client | Trạng thái server có thể |
| --- | --- | --- |
| Request chưa được ghi ra transport | Fail write | Chưa thấy request hoặc thấy một phần, tùy lỗi |
| Write thành công, response không tới | Timeout | Chưa xử lý, đang xử lý hoặc đã xử lý |
| Response đến sau timeout | Late reply, không còn pending | Có thể server vừa hoàn thành |
| Caller tự cancel future | Không còn muốn chờ | Server có thể vẫn đang xử lý |

Nếu operation có tác dụng phụ như chuyển tiền hoặc đặt hàng, retry phải dùng idempotency key và trạng thái kết quả được lưu ở server. Không tự động retry mù quáng mọi timeout.

### 7.2. Response đến muộn

Một thiết kế hợp lý:

```text
t=0     send requestId=100
t=2s    deadline -> remove pending[100], complete TimeoutException
t=3s    response(requestId=100) đến
        -> không có pending[100], bỏ và ghi metric late-response
```

Nếu dùng ID tăng dần, không tái sử dụng ID trong cùng connection, late response không thể bị gán nhầm cho một request mới. Để tái sử dụng request ID, cần đủ thời gian an toàn hoặc session epoch rõ, đặc biệt khi transport/giao thức có retry và reconnect.

### 7.3. Hủy timeout task

Khi response tới hoặc request bị cancel, gọi `timeoutTask.cancel(false)` và xóa tham chiếu pending. Nếu quên hủy deadline, hàng nghìn timer không còn cần thiết có thể tồn tại đến thời điểm hết hạn và giữ object/request state lâu hơn mong muốn.

## 8. Cancellation là hủy chờ cục bộ, không phải hủy server

Caller có thể:

```java
CompletableFuture<String> result = client.request(
    "LOOKUP item-42", Duration.ofSeconds(2));

result.cancel(false);
```

Ý nghĩa trực tiếp là caller không muốn nhận kết quả ở future này nữa. **Không** có nghĩa byte đã ghi được thu hồi khỏi TCP hoặc server chắc chắn đã dừng xử lý.

Muốn cancel ở server, protocol cần message như `CANCEL(requestId)`, chính sách authorization và idempotent cancellation. Ngay cả khi server nhận CANCEL, operation đã commit có thể không rollback.

### 8.1. Cancellation có thể chạy ở thread khác

`CompletableFuture.cancel` có thể được gọi từ UI thread, HTTP thread hoặc scheduler khác. Vì vậy handler nên:

- Gắn listener nhận biết future đã cancel.
- Dispatch remove pending về `channel.eventLoop()`.
- Hủy deadline, trả quota đúng một lần.
- Không ghi vào map trực tiếp từ caller thread.
- Không tái sử dụng request ID sau cancellation trong cùng phiên.

### 8.2. Cancel trước khi EventLoop kịp đăng ký

Một caller có thể gọi request rồi cancel ngay, khi send task vẫn nằm trong EventLoop queue. Send task nên kiểm tra `future.isDone()` trước khi cấp ID/encode/write. Nó phải trả slot admission đã reserve, nếu không sẽ bị leak quota dù chưa có request nào ra mạng.

### 8.3. Cancel sau khi request đã gửi

Nếu callback cancel đã chạy sau `writeAndFlush`, client có thể xóa pending nhưng **không chắc ngăn được request**. Khi server trả late response, client bỏ response đó; tránh hoàn tất một future khác.

## 9. Write failure, framing failure và Channel close

Một hệ thống request/response cần phân biệt:

| Sự kiện | Hành động với pending map |
| --- | --- |
| Write Future thành công | **Không xóa pending**; vẫn chờ response |
| Write Future thất bại | Fail request liên quan; thường đóng và fail toàn bộ Channel |
| Response type OK, ID hợp lệ | Remove, cancel timer, complete success |
| Response type ERR, ID hợp lệ | Remove, cancel timer, complete remote error |
| Response không có ID đang chờ | Late/duplicate/unsolicited; ignore hoặc tăng violation counter |
| Response framing hỏng | Không thể tin stream; fail all và close |
| TLS record/handshake lỗi | Fail all và close |
| `channelInactive` | Fail mọi pending còn lại và clear map |
| Caller cancel | Remove và trả quota, bỏ late response |
| Timeout | Remove và complete TimeoutException |

### 9.1. Fail all khi connection không dùng được

Khi một Channel đã hỏng, các pending trên Channel đó không thể chờ “vĩnh viễn”:

```java
List<PendingRequest> snapshot =
    new ArrayList<>(pendingById.values());
pendingById.clear();

for (PendingRequest p : snapshot) {
    p.deadline.cancel(false);
    releasePendingSlot();
    p.result.completeExceptionally(
        new ClosedChannelException());
}
```

Tạo snapshot và clear map **trước khi complete future** để không bị thay đổi collection bởi callback người dùng ngay trong EventLoop. Đây là minh họa; method `releasePendingSlot` thuộc admission control ứng dụng.

### 9.2. Không ghi lỗi tương tự vào tất cả request khi chỉ một request thất bại

Một response `ERR NOT_FOUND` với request ID 22 thường chỉ thất bại request 22, không làm hỏng Channel. Ngược lại, `SSLException` hoặc malformed frame có thể ảnh hưởng toàn bộ phiên nên nên fail all.

### 9.3. Đóng kết nối có thể tới trước write listener

Netty có thể phát nhiều sự kiện rất gần nhau. `channelInactive` và write failure listener có thể cùng cố fail pending. Hàm remove/idempotent cleanup cần đảm bảo chỉ một nhánh thực sự trả quota; nhánh còn lại nhìn thấy map không còn ID và kết thúc.

## 10. Giới hạn pending request và memory của TCP client

Một pending map không giới hạn có thể phá hủy client ngay cả khi server hoạt động đúng nhưng chậm.

Ví dụ 10.000 kết nối, mỗi kết nối giữ 200 pending record:

```text
10.000 × 200 = 2.000.000 pending records
```

Mỗi record còn có future, timeout task, correlation ID, callbacks và có thể giữ request body. Chỉ cần vài trăm byte metadata mỗi record đã tạo footprint lớn; nếu mỗi record giữ thêm `ByteBuf` hàng KiB, memory còn tăng nhanh hơn.

### 10.1. Các quota cần kết hợp

| Quota | Bảo vệ |
| --- | --- |
| `maxPendingRequestsPerChannel` | Future/timer/map growth |
| `maxRequestBodyBytes` | Một request quá lớn |
| `maxResponseFrameLength` | Decoder cumulation và inbound memory |
| `maxQueuedSubmissions` | Task nằm trong EventLoop queue trước khi đăng ký pending |
| `maxPendingOutboundBytes` | Peer/server đọc chậm, outbound write queue |
| `requestDeadline` | Request giữ slot vô thời hạn |
| `maxConnections` | Nhiều connection nhỏ chiếm memory/FD |
| `maxGlobalPendingRequests/Bytes` | Nhiều client instance cùng tăng tải |
| `reconnectRateLimit` | Tránh reconnect storm |

`Channel.isWritable()` là tín hiệu backpressure outbound, không phải bộ đếm tổng pending response state. `WriteBufferWaterMark` **không chặn** ứng dụng gọi `writeAndFlush` thêm. Luôn đặt quota ứng dụng.

### 10.2. Giới hạn ngay trước EventLoop queue

Nếu ứng dụng nhận 1 triệu lệnh `client.request()` từ nhiều thread rồi *mới* kiểm tra `pending.size()` trong EventLoop, hàng triệu Runnable đã được enqueue; client vẫn có thể hết memory.

Giải pháp: **atomic admission permit** ngay tại API boundary:

```java
private final AtomicInteger accepted = new AtomicInteger();

boolean tryAcquire(int max) {
    for (;;) {
        int current = accepted.get();
        if (current >= max) return false;
        if (accepted.compareAndSet(current, current + 1)) {
            return true;
        }
    }
}
```

Permit phải được trả khi send bị từ chối **hoặc** pending kết thúc. Đặc biệt, caller cancel trước khi task được chạy cũng cần đường trả permit. Demo ở phần 12 sử dụng một counter kiểu này cho mỗi connection.

### 10.3. Timeout không thay thế giới hạn capacity

Nếu client có `maxPending=10.000` và timeout 30 giây, vẫn có thể giữ 10.000 pending rất lâu. Nếu đặt timeout 50 ms nhưng server thường cần 200 ms, phần lớn request sẽ hết hạn giả và sinh retry storm. Nên chọn quota và timeout theo SLA, latency distribution, tổng throughput và tài nguyên thật, không theo cảm tính.

## 11. Thiết kế pipeline request/response

Ví dụ client dùng:

```text
Outbound:
RequestTracker
  → ByteBuf đã có length + requestId + kind + body
  → TCP socket

Inbound:
TCP bytes
  → LengthFieldBasedFrameDecoder
  → RequestTracker (SimpleChannelInboundHandler<ByteBuf>)
  → PendingRequest hoàn tất theo requestId
```

Client tự encode outbound `ByteBuf` để ví dụ tập trung vào state tracking. Một hệ thống lớn có thể tách `MessageToByteEncoder` và `ByteToMessageDecoder` để schema hóa request/response.

### 11.1. Vì sao decoder phải đứng trước RequestTracker?

TCP không bảo đảm một lần read chứa đúng một response. Length-field decoder chờ đủ frame, bỏ 4 byte length và chuyển một `ByteBuf` chứa:

```text
[requestId: 4 B][kind: 1 B][payload]
```

Tracker kiểm tra tối thiểu 5 byte trước khi đọc ID/kind, validate kind và tìm ID trong map. Không đọc ID trực tiếp từ raw TCP chunk khi chưa có framing.

### 11.2. Trách nhiệm release inbound ByteBuf

`SimpleChannelInboundHandler<ByteBuf>` mặc định auto-release inbound message sau `channelRead0`. Tracker nên decode body thành `String` hoặc DTO và hoàn tất future, không giữ `ByteBuf` trong map.

Nếu cần trả `ByteBuf` cho caller, phải chuyển ownership một cách tường minh: `retain`/`copy` trước khi handler trả về, caller release và xử lý cancellation paths. Dùng `CompletableFuture<ByteBuf>` mà không định nghĩa owner dễ gây leak/use-after-release.

## 12. Ví dụ hoàn chỉnh: TCP client có pending map, deadline và cancel

Ví dụ Java + Netty 4.1 dưới đây hỗ trợ nhiều request trên một Channel; response được ghép theo ID, không theo thứ tự đến. Client có:

- ID 1..`Integer.MAX_VALUE`, **không tái sử dụng trong cùng một Channel**; khi hết ID, yêu cầu mở phiên mới.
- Tối đa 32 request đã được API nhận nhưng chưa kết thúc, bao gồm cả task chờ EventLoop.
- Payload request/response tối đa 4096 byte UTF-8.
- Timeout riêng cho mỗi request bằng `EventLoop.schedule`.
- Xử lý cancel ở thread caller bằng dispatch về EventLoop.
- Không giữ buffer inbound trong pending map.
- Fail all khi framing/transport lỗi hoặc Channel inactive.
- Reject sớm khi Channel không active/unwritable, hoặc ID/session không hợp lệ.

Đây là ví dụ học tập để thấy rõ ownership và vòng đời pending. Production cần thêm quota toàn service, telemetry, TLS, retry/idempotency và chính sách admission theo SLA.

### 12.1. Mã `CorrelatedTcpClient.java`

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

import java.io.IOException;
import java.nio.channels.ClosedChannelException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;

public final class CorrelatedTcpClient implements AutoCloseable {
    static final int MAX_BODY = 4096;
    static final int META_BYTES = 5; // requestId(4) + kind(1)
    static final int MAX_FRAME = 4 + META_BYTES + MAX_BODY;

    static final int REQUEST = 1;
    static final int RESPONSE_OK = 2;
    static final int RESPONSE_ERROR = 3;

    private final NioEventLoopGroup io = new NioEventLoopGroup(1);
    private final ResponseTracker tracker = new ResponseTracker();
    private volatile Channel channel;

    public void connect(String host, int port)
            throws InterruptedException {
        if (channel != null) {
            throw new IllegalStateException(
                "One client instance owns one connection");
        }

        Channel ch = new Bootstrap()
            .group(io)
            .channel(NioSocketChannel.class)
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5000)
            .option(ChannelOption.WRITE_BUFFER_WATER_MARK,
                new WriteBufferWaterMark(
                    16 * 1024, 64 * 1024))
            .handler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    ch.pipeline()
                        .addLast("framing",
                            new LengthFieldBasedFrameDecoder(
                                MAX_FRAME, 0, 4, 0, 4, true))
                        .addLast("tracker", tracker);
                }
            })
            .connect(host, port)
            .sync() // Chỉ gọi từ main/ngoài EventLoop.
            .channel();

        channel = ch;
    }

    public CompletableFuture<String> request(
            String body, Duration timeout) {
        Channel ch = channel;
        if (ch == null) {
            CompletableFuture<String> failed =
                new CompletableFuture<>();
            failed.completeExceptionally(
                new IllegalStateException("Not connected"));
            return failed;
        }
        return tracker.request(ch, body, timeout);
    }

    @Override
    public void close() {
        Channel ch = channel;
        if (ch != null) {
            ch.close().syncUninterruptibly();
        }
        io.shutdownGracefully().syncUninterruptibly();
    }

    // Mỗi instance tracker chỉ thuộc đúng một Channel.
    static final class ResponseTracker
            extends SimpleChannelInboundHandler<ByteBuf> {
        private static final int MAX_PENDING = 32;
        private static final int MAX_UNMATCHED = 8;

        private final Map<Integer, Pending> pending =
            new HashMap<>();
        // Atomic permit bao gồm task đã enqueue nhưng chưa put map.
        private final AtomicInteger accepted =
            new AtomicInteger();

        // Chỉ thay đổi trên EventLoop của Channel.
        private long nextRequestId = 1;
        private int unmatchedResponses;
        private boolean closing;

        CompletableFuture<String> request(
                Channel ch, String body, Duration timeout) {
            CompletableFuture<String> answer =
                new CompletableFuture<>();

            if (body == null || timeout == null
                    || timeout.isZero() || timeout.isNegative()) {
                answer.completeExceptionally(
                    new IllegalArgumentException(
                        "Body/timeout must be valid"));
                return answer;
            }

            // Chặn input cực lớn trước khi tạo task trên EventLoop.
            // Số UTF-8 byte thực tế vẫn được kiểm tra khi encode.
            if (body.length() > MAX_BODY) {
                answer.completeExceptionally(
                    new IllegalArgumentException(
                        "Request text too long"));
                return answer;
            }

            final long timeoutNanos;
            try {
                timeoutNanos = timeout.toNanos();
            } catch (ArithmeticException tooLarge) {
                answer.completeExceptionally(tooLarge);
                return answer;
            }

            // Hạn mức này được kiểm tra trên thread caller,
            // TRƯỚC KHI enqueue vào EventLoop.
            if (!tryAcquireSlot()) {
                answer.completeExceptionally(
                    new RejectedExecutionException(
                        "Too many pending requests"));
                return answer;
            }

            Runnable submit =
                () -> submitOnEventLoop(
                    ch, body, timeoutNanos, answer);

            try {
                if (ch.eventLoop().inEventLoop()) {
                    submit.run();
                } else {
                    ch.eventLoop().execute(submit);
                }
            } catch (RejectedExecutionException stopped) {
                // Chưa đăng ký request; trả permit.
                accepted.decrementAndGet();
                answer.completeExceptionally(stopped);
            }
            return answer;
        }

        private boolean tryAcquireSlot() {
            for (;;) {
                int current = accepted.get();
                if (current >= MAX_PENDING) {
                    return false;
                }
                if (accepted.compareAndSet(
                        current, current + 1)) {
                    return true;
                }
            }
        }

        private void failBeforeRegistration(
                CompletableFuture<String> answer,
                Throwable cause) {
            accepted.decrementAndGet();
            answer.completeExceptionally(cause);
        }

        private void submitOnEventLoop(
                Channel ch, String body, long timeoutNanos,
                CompletableFuture<String> answer) {
            // Caller có thể cancel trước khi task được chạy.
            if (answer.isDone()) {
                accepted.decrementAndGet();
                return;
            }
            if (closing || !ch.isActive()) {
                failBeforeRegistration(
                    answer, new ClosedChannelException());
                return;
            }
            if (!ch.isWritable()) {
                failBeforeRegistration(answer,
                    new RejectedExecutionException(
                        "Outbound channel is not writable"));
                return;
            }

            byte[] bytes =
                body.getBytes(StandardCharsets.UTF_8);
            if (bytes.length > MAX_BODY) {
                failBeforeRegistration(answer,
                    new IllegalArgumentException(
                        "Request payload too large"));
                return;
            }
            if (nextRequestId > Integer.MAX_VALUE) {
                // Không quay vòng ID trong cùng phiên: tránh
                // late response trùng request mới.
                failBeforeRegistration(answer,
                    new IllegalStateException(
                        "Request IDs exhausted; reconnect"));
                return;
            }

            final int requestId = (int) nextRequestId++;

            // schedule chạy trên EventLoop; khi Channel close,
            // channelInactive dọn mọi pending và hủy timers.
            final ScheduledFuture<?> deadline;
            try {
                deadline = ch.eventLoop().schedule(
                    () -> failOne(requestId,
                        new TimeoutException(
                            "Request " + requestId + " timed out")),
                    timeoutNanos,
                    TimeUnit.NANOSECONDS);
            } catch (RejectedExecutionException stopped) {
                failBeforeRegistration(answer, stopped);
                return;
            }

            pending.put(requestId, new Pending(answer, deadline));

            // Cancellation có thể khởi phát ở caller thread.
            answer.whenComplete((value, error) -> {
                if (!answer.isCancelled()) {
                    return;
                }
                Runnable remove = () -> cancelOne(requestId);
                try {
                    if (ch.eventLoop().inEventLoop()) {
                        remove.run();
                    } else {
                        ch.eventLoop().execute(remove);
                    }
                } catch (RejectedExecutionException stopped) {
                    // Khi Channel đã đóng, channelInactive/failAll
                    // là đường cleanup còn lại.
                }
            });

            // Caller cancel ngay sau khi put: remove được
            // dispatch, không tái sử dụng ID này.
            if (answer.isCancelled()) {
                cancelOne(requestId);
                return;
            }

            ByteBuf outbound = null;
            try {
                int total = 4 + META_BYTES + bytes.length;
                outbound = ch.alloc().buffer(total, total);
                outbound.writeInt(META_BYTES + bytes.length);
                outbound.writeInt(requestId);
                outbound.writeByte(REQUEST);
                outbound.writeBytes(bytes);
            } catch (RuntimeException encodeFailure) {
                if (outbound != null) {
                    outbound.release();
                }
                failOne(requestId, encodeFailure);
                return;
            }

            // Ownership ByteBuf chuyển cho outbound pipeline.
            // ChannelFuture báo write completion, KHÔNG báo
            // server đã xử lý request.
            ChannelFuture write = ch.writeAndFlush(outbound);
            write.addListener(done -> {
                if (!done.isSuccess()) {
                    failAll(new IOException(
                        "TCP request write failed",
                        done.cause()));
                    done.channel().close();
                }
            });
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf frame) {
            if (frame.readableBytes() < META_BYTES) {
                fatalProtocolError(ctx,
                    "Response shorter than header");
                return;
            }

            int responseId = frame.readInt();
            int kind = frame.readUnsignedByte();

            if (responseId <= 0
                    || (kind != RESPONSE_OK
                        && kind != RESPONSE_ERROR)) {
                fatalProtocolError(ctx,
                    "Bad response ID or type");
                return;
            }
            if (frame.readableBytes() > MAX_BODY) {
                fatalProtocolError(ctx,
                    "Response payload too large");
                return;
            }

            Pending p = pending.remove(responseId);
            if (p == null) {
                // Late, duplicated hoặc unsolicited response.
                unmatchedResponses++;
                if (unmatchedResponses >= MAX_UNMATCHED) {
                    fatalProtocolError(ctx,
                        "Too many unmatched responses");
                }
                return;
            }

            p.deadline.cancel(false);
            accepted.decrementAndGet();

            String body = frame.toString(
                frame.readerIndex(),
                frame.readableBytes(),
                StandardCharsets.UTF_8);

            // Hoàn tất result sau cleanup. Callback caller
            // không được blocking trên EventLoop này.
            if (kind == RESPONSE_OK) {
                p.answer.complete(body);
            } else {
                p.answer.completeExceptionally(
                    new RemoteRequestException(body));
            }
        }

        private void cancelOne(int id) {
            Pending p = pending.remove(id);
            if (p == null) {
                return; // Already completed/timed out/closed.
            }
            p.deadline.cancel(false);
            accepted.decrementAndGet();
            // Future đã ở trạng thái cancelled.
        }

        private void failOne(int id, Throwable cause) {
            Pending p = pending.remove(id);
            if (p == null) {
                return;
            }
            p.deadline.cancel(false);
            accepted.decrementAndGet();
            p.answer.completeExceptionally(cause);
        }

        private void failAll(Throwable cause) {
            // Ngăn callback reentrant gửi request mới trên
            // Channel đang fail/close.
            closing = true;
            // Clear trước khi complete: user callbacks
            // có thể gửi request mới ngay trong EventLoop.
            ArrayList<Pending> snapshot =
                new ArrayList<>(pending.values());
            pending.clear();

            for (Pending p : snapshot) {
                p.deadline.cancel(false);
                accepted.decrementAndGet();
                p.answer.completeExceptionally(cause);
            }
        }

        private void fatalProtocolError(
                ChannelHandlerContext ctx, String message) {
            failAll(new IOException(message));
            ctx.close();
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            failAll(new ClosedChannelException());
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            failAll(cause);
            ctx.close();
        }

        private static final class Pending {
            final CompletableFuture<String> answer;
            final ScheduledFuture<?> deadline;

            Pending(CompletableFuture<String> answer,
                    ScheduledFuture<?> deadline) {
                this.answer = answer;
                this.deadline = deadline;
            }
        }
    }

    public static final class RemoteRequestException
            extends RuntimeException {
        RemoteRequestException(String message) {
            super(message);
        }
    }

    public static void main(String[] args) throws Exception {
        try (CorrelatedTcpClient client =
                new CorrelatedTcpClient()) {
            client.connect("127.0.0.1", 9104);

            CompletableFuture<String> first =
                client.request(
                    "hello", Duration.ofSeconds(3));
            CompletableFuture<String> second =
                client.request(
                    "world", Duration.ofSeconds(3));
            CompletableFuture<String> third =
                client.request(
                    "FAIL", Duration.ofSeconds(3));

            // Chờ ở main thread; KHÔNG gọi join/get trên EventLoop.
            CompletableFuture.allOf(
                first.handle((v, e) -> null),
                second.handle((v, e) -> null),
                third.handle((v, e) -> null)
            ).join();

            System.out.println("first=" + first.join());
            System.out.println("second=" + second.join());
            try {
                third.join();
            } catch (java.util.concurrent.CompletionException error) {
                System.out.println("third failed: "
                    + error.getCause().getClass().getSimpleName());
            }
        }
    }
}
```

### 12.2. Giải thích những ràng buộc trong code

1. `accepted` là permit **per client/Channel**, bao gồm request đang chờ ở queue EventLoop và request đã vào map. Caller bị từ chối trước khi enqueue thêm Runnable nếu đã đạt 32.
2. `pending` là `HashMap` chỉ được truy cập bởi EventLoop, nên không cần lock cho từng operation.
3. `nextRequestId` là `long` nhưng ID trên wire là `int` dương. Khi chạm giới hạn, demo yêu cầu reconnect để không tái sử dụng ID và ghép nhầm late reply.
4. `pending.put` xảy ra **trước** `writeAndFlush`.
5. Deadline và cancellation đều gọi remove qua EventLoop; nhánh thua cuộc thấy map không còn ID và không trừ permit lần hai.
6. `channelInactive` fail all pending, cancel mọi deadline và hoàn tất kết quả bằng lỗi transport.
7. `responseId` không tồn tại được bỏ qua và đếm vi phạm; không được hoàn tất “future đầu tiên” chỉ vì ID sai.
8. `writeFuture.isSuccess()` chỉ phản ánh write path. Request future chỉ được hoàn tất sau response có ID tương ứng.
9. Inbound `ByteBuf` được `SimpleChannelInboundHandler` auto-release; tracker parse String trước khi callback kết thúc.
10. `CompletableFuture` cho phép caller hủy; cancellation chỉ xóa local pending, không gửi CANCEL đến server.
11. `channel.isWritable()` dùng như tín hiệu tránh ghi khi outbound pressure cao; nó **không tự giới hạn** toàn bộ data trong queue hoặc application memory.
12. Nếu callback của user gắn vào future và block, EventLoop sẽ bị ảnh hưởng; caller phải dùng async continuation trên executor phù hợp.

**Phạm vi ví dụ:** Demo tập trung vào pending state, không thay thế error-recovery production cho mọi failure hiếm gặp (ví dụ fatal allocation failure, shutdown cưỡng bức trước khi `channelInactive` hoàn tất). Không dùng `@Sharable` trên `ResponseTracker` có mutable state.

### 12.3. Các thay đổi cần có trong hệ thống production

- Thêm **deadline từ lúc caller gọi API**, không chỉ từ khi send task bắt đầu, nếu thời gian nằm trong EventLoop queue phải được tính vào SLA.
- Giới hạn **request byte budget** toàn client/service, không chỉ số pending.
- Thêm admission limit theo tenant/backend endpoint.
- Dùng `ConnectionManager` cho reconnect, handshake và drain; mỗi connection có tracker mới.
- Có chính sách retry riêng theo operation và idempotency.
- Bảo đảm các callback user nặng không chạy trên EventLoop; có thể trả kết quả qua bounded completion executor.
- Với lifecycle shutdown phức tạp, cần định nghĩa owner cho queued submission chưa chạy nếu EventLoop bị dừng bất ngờ; chỉ dựa vào callback `channelInactive` có thể không đủ trong shutdown cưỡng bức.
- Nếu muốn hard guarantee giải phóng resource khi synchronous outbound handler bất thường, audit rõ ownership khi write throw và add fault-injection tests.
- Ghi metrics của pending count, timeout rate, unmatched response, write failure và deadline age.

## 13. Server Netty tối giản trả về đúng request ID

Để thử client, server cần echo correlation ID của request. Server sau dùng cùng wire format và `LengthFieldBasedFrameDecoder`. Nó nhận `kind=1`; nếu body là `PING` trả `PONG`, nếu `FAIL` trả response loại ERROR, còn lại echo chính body. Response body không lớn hơn request body trong các trường hợp này.

### 13.1. Mã `CorrelatedTcpServer.java`

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

import java.nio.charset.StandardCharsets;

public final class CorrelatedTcpServer {
    private static final int MAX_BODY = 4096;
    private static final int META_BYTES = 5;
    private static final int MAX_FRAME = 4 + META_BYTES + MAX_BODY;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            Channel server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("framing",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_FRAME, 0, 4, 0, 4, true))
                            .addLast("commands",
                                new ServerHandler());
                    }
                })
                .bind("127.0.0.1", 9104)
                .sync() // Main thread; không chờ trong EventLoop.
                .channel();

            System.out.println("Listening on 127.0.0.1:9104");
            server.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    private static final class ServerHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf frame) {
            if (frame.readableBytes() < META_BYTES) {
                ctx.close();
                return;
            }

            int requestId = frame.readInt();
            int kind = frame.readUnsignedByte();

            if (requestId <= 0 || kind != 1
                    || frame.readableBytes() > MAX_BODY) {
                ctx.close();
                return;
            }

            String command = frame.toString(
                frame.readerIndex(), frame.readableBytes(),
                StandardCharsets.UTF_8);

            final int responseKind;
            final String responseBody;

            if ("PING".equals(command)) {
                responseKind = 2;
                responseBody = "PONG";
            } else if ("FAIL".equals(command)) {
                responseKind = 3;
                responseBody = "BAD_INPUT";
            } else {
                responseKind = 2;
                responseBody = command;
            }

            byte[] response =
                responseBody.getBytes(StandardCharsets.UTF_8);
            ByteBuf out = ctx.alloc().buffer(
                4 + META_BYTES + response.length);
            out.writeInt(META_BYTES + response.length);
            out.writeInt(requestId);
            out.writeByte(responseKind);
            out.writeBytes(response);

            // Netty outbound pipeline sở hữu out từ đây.
            ctx.writeAndFlush(out)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println(
                "Server protocol error: "
                    + cause.getClass().getSimpleName());
            ctx.close();
        }
    }
}
```

Server demo xử lý nhanh và thường trả response đúng thứ tự inbound. Đó **không phải lý do để client bỏ correlation ID**: server production có thể offload nhiều request và hoàn thành đảo thứ tự. `EmbeddedChannel` ở phần 14 sẽ cố ý gửi response đảo thứ tự để kiểm tra invariant.

### 13.2. Chạy minh họa

Với class đã biên dịch và dependency Netty tương ứng trên classpath:

1. Chạy `CorrelatedTcpServer` trên loopback `127.0.0.1:9104`.
2. Chạy `CorrelatedTcpClient`.
3. Client gửi `hello`, `world`, `FAIL` gần như liên tiếp.
4. Server echo `hello` và `world` theo request ID; `FAIL` trở thành response loại ERROR.
5. Client in kết quả hai request đầu và một lỗi `RemoteRequestException` cho request thứ ba.

Output dự kiến:

```text
first=hello
second=world
third failed: RemoteRequestException
```

`CompletableFuture.allOf(...)` trong main được dùng cùng `handle` để chờ cả trường hợp success lẫn remote error. Không gọi `join()` từ `channelRead0` hoặc callback trên EventLoop; chờ blocking chỉ được dùng ở main thread minh họa.

## 14. Kiểm thử bằng EmbeddedChannel

`EmbeddedChannel` giúp đưa response vào decoder/tracker mà không mở socket thật, dễ kiểm tra logic ID, cleanup và cancellation. Nó không mô phỏng hoàn toàn TCP retransmission, kernel buffering, TLS handshake hay reconnect thực.

### 14.1. Test phản hồi đảo thứ tự

Test dưới dùng cùng class `CorrelatedTcpClient.ResponseTracker` (đặt class test cùng package để truy cập nested class không `public`). Với mỗi request, test lấy outbound `ByteBuf` đã encode, đọc request ID ở vị trí ngay sau 4-byte length rồi release buffer. Sau đó test chèn **response thứ hai trước**.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public final class PendingRequestEmbeddedTest {
    private static final int MAX_FRAME = 4 + 5 + 4096;

    private static int takeRequestId(EmbeddedChannel ch) {
        ByteBuf sent = ch.readOutbound();
        if (sent == null) {
            throw new AssertionError("Missing outbound request");
        }
        try {
            return sent.getInt(sent.readerIndex() + 4);
        } finally {
            sent.release(); // Test nhận ownership từ readOutbound.
        }
    }

    private static ByteBuf response(
            int id, int kind, String body) {
        byte[] data = body.getBytes(StandardCharsets.UTF_8);
        ByteBuf out = Unpooled.buffer(4 + 5 + data.length);
        out.writeInt(5 + data.length);
        out.writeInt(id);
        out.writeByte(kind);
        out.writeBytes(data);
        return out;
    }

    private static void check(
            boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        CorrelatedTcpClient.ResponseTracker tracker =
            new CorrelatedTcpClient.ResponseTracker();

        EmbeddedChannel ch = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                MAX_FRAME, 0, 4, 0, 4, true),
            tracker);

        try {
            CompletableFuture<String> first =
                tracker.request(
                    ch, "alpha", Duration.ofSeconds(3));
            CompletableFuture<String> second =
                tracker.request(
                    ch, "beta", Duration.ofSeconds(3));

            ch.runPendingTasks();
            int firstId = takeRequestId(ch);
            int secondId = takeRequestId(ch);

            check(firstId != secondId,
                "Request IDs must differ");
            check(!first.isDone() && !second.isDone(),
                "Write completion is not response completion");

            // Response thứ hai về trước.
            ch.writeInbound(
                response(secondId, 2, "BETA"));
            check("BETA".equals(second.join()),
                "Wrong second result");
            check(!first.isDone(),
                "First request must still be pending");

            ch.writeInbound(
                response(firstId, 2, "ALPHA"));
            check("ALPHA".equals(first.join()),
                "Wrong first result");

            // Cancellation: local future kết thúc,
            // response đến sau không được hoàn tất request khác.
            CompletableFuture<String> cancelled =
                tracker.request(
                    ch, "cancel", Duration.ofSeconds(3));
            int cancelledId = takeRequestId(ch);
            cancelled.cancel(false);
            ch.runPendingTasks();

            ch.writeInbound(
                response(cancelledId, 2, "TOO_LATE"));
            check(cancelled.isCancelled(),
                "Cancelled future was unexpectedly completed");

            // Nếu Channel đóng, mọi pending còn lại phải fail.
            CompletableFuture<String> waiting =
                tracker.request(
                    ch, "waiting", Duration.ofSeconds(3));
            takeRequestId(ch);
            ch.close();
            ch.runPendingTasks();

            check(waiting.isCompletedExceptionally(),
                "Closing Channel must fail pending requests");
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

**Điểm được chứng minh:**

- Hai request trên cùng Channel có ID khác nhau.
- Write đã hoàn tất nhưng request futures vẫn pending.
- Response đảo thứ tự hoàn tất đúng future theo ID.
- Cancellation không làm response đến muộn bị gán cho request khác.
- Channel close làm thất bại các request còn chờ.
- Test release mọi outbound `ByteBuf` lấy từ `readOutbound`.

### 14.2. Kiểm thử remote error response

Thêm response `kind=3` cho ID còn chờ. Kiểm tra future hoàn tất exceptionally với `RemoteRequestException`, pending slot được trả và Channel không tự đóng nếu chỉ một request bị lỗi nghiệp vụ.

### 14.3. Kiểm thử timeout bằng đồng hồ điều khiển

Đặt deadline ngắn và dùng cơ chế scheduled-task clock của phiên bản `EmbeddedChannel` bạn đang dùng; chạy `runScheduledPendingTasks()` sau khi thời gian ảo hoặc thời gian đã điều khiển trôi qua. Xác minh:

- Future thất bại bằng `TimeoutException`.
- Deadline được dọn và pending entry bị xóa.
- Response tới sau timeout bị ignore, không làm complete future lần hai.
- Nhiều timeout không làm counter permit âm.
- EventLoop vẫn không bị block để đợi timeout.

Không dùng `Thread.sleep` tùy tiện để tạo test timing dễ flaky. Cần tích hợp test harness/scheduler phù hợp phiên bản Netty thực tế.

### 14.4. Test permit ngay tại API boundary

Một test quan trọng: gọi `request` liên tục từ caller thread trước khi EventLoop xử lý pending tasks. Request thứ 33 phải bị từ chối ngay trong demo có `MAX_PENDING=32`, thay vì enqueue thêm request vào EventLoop. Nếu hủy một request chưa đăng ký, sau khi EventLoop xử lý cleanup, một permit phải được trả để có thể gửi request mới.

### 14.5. Ma trận fault-path tests

| Tình huống | Hành vi cần assert |
| --- | --- |
| 1 request thành công | Đúng ID, future complete một lần |
| 2 response đảo thứ tự | Không ghép nhầm futures |
| Response lỗi ứng dụng | Chỉ request tương ứng thất bại |
| Response trùng ID đã hoàn tất | Ignore/metric, không double-release |
| ID không có trong map | Không hoàn tất pending khác |
| Response header thiếu byte | Fatal protocol error, fail all |
| Response type không hợp lệ | Fail all, close |
| Response vượt max frame | Decoder exception, fail all |
| Write Future fail | Pending không tồn tại mãi, Channel có thể đóng |
| Timeout | Remove, cancel timer, trả slot |
| Cancel trước khi send task chạy | Không write, trả admission permit |
| Cancel sau khi write | Remove pending, late reply không ghép sai |
| Channel inactive | Tất cả pending fail, timers hủy |
| Response tới sau close | Không tạo lại state hoặc write |
| Caller gọi 33 request đồng thời | Admission reject, không enqueue vô hạn |
| Payload > 4096 B | Reject, không allocate frame vượt giới hạn |
| Request ID sắp tràn | Không quay vòng ID trong phiên |
| Reconnect | Tracker mới, map cũ không được tái sử dụng |
| TLS handshake fail | Fail pending, không gửi plaintext app response |
| Callback người dùng block | Tách callback sang executor riêng, EventLoop không bị treo |

## 15. Hàng đợi, backpressure và giới hạn toàn client

Pending map là một nguồn memory nhưng không phải nguồn duy nhất. Một TCP client có thể còn:

- Outbound `ByteBuf` chưa được ghi hết.
- Data trong `LengthFieldBasedFrameDecoder` cumulation.
- TLS handshake/record buffers.
- Future callback, timer hoặc listener.
- Hàng đợi task trên EventLoop do thread bên ngoài gọi `execute`.
- Queue của business executor và object kết quả.

### 15.1. Per-Channel limit chưa phải global limit

Nếu ứng dụng có 200 client connections và cho phép 32 pending mỗi connection, tối đa có thể có 6400 pending records. Nếu mỗi request payload tối đa 4 KiB, tổng payload được giữ trong một số đường processing có thể đáng kể; không được lấy `32` rồi coi đó là hạn mức toàn ứng dụng.

Nên có hai tầng:

```text
Per connection:
  maxPending
  maxFrame
  maxOutboundPendingBytes
  requestTimeout
  reconnectBackoff

Client service:
  maxConnections
  maxTotalPending
  maxInFlightRequestBytes
  maxCompletionQueue
  rateLimitPerEndpoint/Tenant
  memoryHeadroom
```

Khi global quota hết, API nên fail nhanh bằng exception rõ ràng hoặc áp bounded queue với deadline, thay vì phát vô hạn các request cần ghi.

### 15.2. Chậm phản hồi có thể tạo hiệu ứng dây chuyền

Khi server chậm:

1. Số pending tăng.
2. Timer và callback objects tăng.
3. Outbound buffer có thể tăng khi client tiếp tục gửi.
4. Nhiều request timeout cùng lúc.
5. Retry không có backoff làm tải tăng thêm.
6. Reconnect liên tục khiến hệ thống càng quá tải.

Quản lý pending đúng phải đi cùng **circuit breaker, retry budget, backoff có jitter và idempotency**. Không coi timeout là tín hiệu luôn phải retry ngay.

### 15.3. Việc dừng đọc không phải chiến lược thay thế map cleanup

`channel.config().setAutoRead(false)` có thể làm giảm inbound activity, nhưng không xóa pending future, không cancel timer và không tự trả quota. Với TCP client, tắt đọc lâu có thể khiến response không được xử lý, làm chính các pending hết hạn. Chỉ dùng backpressure khi hiểu chiều dữ liệu và có điều kiện resume rõ ràng.

## 16. Reconnect, retry và trạng thái chưa chắc chắn

### 16.1. Tại sao không “chuyển” pending sang Channel mới?

Connection A mất. Client mở connection B. Request #5 trên A đã được ghi nhưng chưa có response. Nếu gắn future của A vào B rồi chờ, server trên B không biết request đó nếu protocol không có session resume. Một response #5 khác trên B có thể thuộc request mới.

Quy tắc thường an toàn:

1. Khi A inactive, fail mọi pending của A.
2. Tạo `ResponseTracker` mới cho B, với map và ID space mới.
3. Caller/application quyết định request nào được retry.
4. Retry request có tác dụng phụ phải dựa trên idempotency key hoặc trạng thái giao dịch đáng tin.
5. Không reuse ByteBuf outbound đã transfer ownership cho Channel cũ.

### 16.2. Lỗi “không biết đã thực hiện hay chưa”

Nếu request tạo đơn hàng được gửi nhưng connection đóng trước response, client không biết server đã commit hay chưa. Không phân biệt được chỉ qua `ChannelFuture`:

```text
Client write success
  → server may commit
  → response lost / connection reset
  → client sees timeout
```

Ứng dụng cần operation key và API truy vấn kết quả. Chỉ chọn retry tự động khi operation được định nghĩa idempotent hoặc server có deduplication.

### 16.3. Hạn chế reconnect storm

Sau disconnect, không reconnect ngay lập tức từ hàng nghìn client cùng lúc. Áp exponential backoff có jitter, giới hạn tổng attempts và circuit breaker. Quá trình reconnect có deadline riêng; pending request trong phiên cũ không tự sống lại.

## 17. TLS, protocol errors và bảo mật request ID

`SslHandler` nên đặt trước framing decoder ở chiều inbound:

```text
Inbound: TCP → SslHandler → LengthFieldBasedFrameDecoder → ResponseTracker
Outbound: ResponseTracker → SslHandler → TCP
```

Nếu TLS handshake thất bại, không có application response hợp lệ; tất cả pending liên quan phải fail. Nếu TLS record bị hỏng, kết nối không thể tiếp tục chỉ vì pending map còn có entries. Đóng và cleanup là lựa chọn an toàn.

### 17.1. Request ID không phải bằng chứng xác thực

Attacker hoặc server giả có thể đoán ID; vì vậy request ID **không phải token bảo mật**. Phải xác thực peer và bảo vệ kênh bằng TLS khi cần, kiểm tra response format và authorization theo protocol.

Nếu server gửi ID lạ hoặc kind sai, client không được dùng response đó để hoàn tất một request “gần nhất”. Nếu response ID hợp lệ nhưng nội dung không phù hợp operation, cần thêm validation type/version/schema trước khi complete future.

### 17.2. Không log dữ liệu nhạy cảm

Log hữu ích: request ID đã validate, operation name, connection/session ID, status success/timeout/write failure, elapsed time và response code. Tránh log raw payload, token, credential, dữ liệu cá nhân hoặc TLS secret. Metrics label cần cardinality thấp; không đưa từng request ID vào label.

## 18. Observability và SLO cho pending requests

Những metric thực tế:

| Metric | Mục tiêu |
| --- | --- |
| `pending_requests` gauge | Số pending hiện tại |
| `pending_submissions` gauge | Số request đã nhận API nhưng chưa vào map |
| `request_duration_seconds` histogram | Latency từ caller tới response |
| `request_timeout_total` | Tần suất deadline vượt |
| `request_cancel_total` | Số caller hủy chờ |
| `unmatched_responses_total` | Late, duplicate hoặc unsolicited |
| `request_write_failures_total` | Lỗi outbound |
| `connection_close_with_pending_total` | Close khi vẫn còn work |
| `request_admission_rejected_total` | Quota/capacity pressure |
| `outbound_unwritable_duration` | Peer/server đọc chậm |
| `eventloop_queue_delay` | Tắc task queue hoặc EventLoop block |
| `reconnect_attempt_total` | Tốc độ reconnect |

Phân biệt rõ ba loại latency:

- **Caller-to-submit**: chờ admission/dispatch vào EventLoop.
- **Submit-to-write completion**: đường outbound.
- **Write-to-response**: server processing + network + decode.

Nếu chỉ đo thời gian từ `channelRead0` tới callback client, bạn có thể bỏ qua thời gian request đã nằm trong hàng đợi trước khi được gửi. SLO nên bắt đầu từ lúc caller thực sự yêu cầu operation.

### 18.1. Invariant kiểm thử

```text
0 <= accepted <= MAX_PENDING

pendingById.size() <= accepted

Không có ID trùng trong pendingById.

Sau khi Channel inactive và mọi queued submission đã xử lý:
  pendingById.isEmpty()
  accepted == 0

Mỗi request:
  đúng một terminal outcome
  deadline bị cancel hoặc đã chạy
  permit được trả đúng một lần
```

Nếu accepted giảm âm, có thể đã trả permit ở cả cancel và response/timeout. Nếu accepted vẫn cao sau khi Channel đóng, có thể queued submissions chưa chạy hoặc cleanup còn thiếu. Cần test cả shutdown cưỡng bức, không chỉ đường close bình thường.

## 19. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng ChannelFuture làm response future | Write success bị nhầm với business success | Future riêng cho request |
| Chỉ có một biến lastRequest | Ghép sai khi nhiều request đang chạy | Correlation ID + pending map |
| Write trước, put map sau | Response đến nhanh bị mất | Register pending trước write |
| Truy cập HashMap từ nhiều thread | Race/Corruption | EventLoop ownership hoặc synchronization đúng |
| Reuse request ID ngay sau timeout | Late response hoàn tất request mới | ID monotonic per session, không reuse |
| Không timeout | Pending map giữ vô hạn | Scheduled deadline + cleanup |
| Không cancel timer khi response | Timer/object giữ sống không cần | Cancel timer khi complete |
| Cancel future nhưng không xóa map | Permit/timer leak | Dispatch cancel về EventLoop |
| Release quota ở hai nhánh | Counter âm và admission sai | Idempotent remove/owner |
| Không fail pending khi Channel inactive | Caller treo mãi | FailAll + cancel deadlines |
| Retry mọi timeout ngay | Duplicate side effects/retry storm | Idempotency + backoff |
| Giữ ByteBuf inbound trong future | Use-after-release hoặc retention | Copy/convert hoặc explicit ownership |
| Callback user blocking trên EventLoop | Delay I/O và timeout | Completion executor cho nặng |
| Chỉ giới hạn pending map trong EventLoop | Queue submit trước đó vẫn vô hạn | Permit từ API boundary |
| Coi isWritable là memory quota | Pending state/inbound vẫn tăng | Per-Channel/global caps |
| Mang pending sang Channel reconnect | Session/correlation bị nhầm | Fail session cũ, tạo tracker mới |
| Ignore mọi unsolicited response | Peer có thể flood vô hạn | Metric + violation threshold |
| Log raw request/response | Lộ thông tin nhạy cảm | Metadata đã kiểm soát |
| Chỉ test response đúng thứ tự | Không phát hiện correlation bug | Deliberately reorder responses |
| Không test cancel/close | Timer/permit leak | Fault path tests |

## 20. Bài tập thực hành

**Bài 1 — Hai loại Future.** Viết client gửi một request rồi in thời điểm write Future và request Future hoàn tất. Giải thích vì sao hai thời điểm không nhất thiết trùng nhau.

**Bài 2 — Correlation.** Dùng map theo `requestId` cho ba request và cố ý nhận response theo thứ tự 3, 1, 2. Xác minh từng future nhận đúng payload.

**Bài 3 — Register-before-write.** Cố ý chuyển `pending.put` ra sau `writeAndFlush` trong test `EmbeddedChannel` có handler phản hồi ngay. Mô tả race và sửa lại.

**Bài 4 — Timeout.** Đặt deadline ngắn, không gửi response. Assert `TimeoutException`, map xóa ID, timer không giữ reference và permit được trả.

**Bài 5 — Late response.** Sau timeout, gửi response cùng ID. Xác nhận future đã timeout không chuyển thành success và không ảnh hưởng pending khác.

**Bài 6 — Cancellation.** Cancel một future trước khi EventLoop chạy submit; test không có outbound frame và permit được trả. Lặp lại với cancel sau khi frame đã gửi.

**Bài 7 — Write failure.** Tạo outbound handler chủ động fail write promise. Xác minh pending không treo và Channel/futures được cleanup theo policy.

**Bài 8 — Kết nối mất giữa chừng.** Tạo 10 pending rồi đóng Channel. Assert tất cả hoàn tất exceptionally và không còn timeout task active.

**Bài 9 — Bounded pending.** Gửi 33 request khi limit là 32. Assert request thứ 33 bị reject **trước khi enqueue**. Sau một response, assert có thể gửi thêm request mới.

**Bài 10 — ByteBuf ownership.** Thay response String bằng `ByteBuf`. Định nghĩa ai phải release khi caller success, cancel, timeout và consumer throw; kiểm tra với leak detector.

**Bài 11 — Response lỗi.** Dùng `kind=3` để hoàn tất một future bằng `RemoteRequestException` mà không fail các request khác.

**Bài 12 — Duplicate ID.** Tạo hai response cùng ID; response đầu complete future, response sau bị đếm unmatched. Không complete lại hoặc trừ permit hai lần.

**Bài 13 — ID exhaustion.** Đặt bộ đếm gần `Integer.MAX_VALUE` trong test, gửi request cuối và kiểm tra phiên không wrap về ID đã có thể xuất hiện từ trước.

**Bài 14 — Reconnect.** Ngắt Channel A rồi tạo B với tracker mới. Kiểm tra pending của A fail, không gắn response của B nhầm vào future A.

**Bài 15 — Idempotency.** Thiết kế request tạo đơn hàng với correlation ID theo phiên và idempotency key ổn định qua retry; nêu trường hợp server đã commit nhưng response bị mất.

**Bài 16 — Backpressure.** Khi Channel trở nên unwritable, thử gửi thêm; ứng dụng phải reject/pause theo policy mà không xếp hàng vô hạn.

**Bài 17 — TLS.** Cấu hình `SslHandler` trước framing decoder; mô phỏng handshake failure và xác nhận pending không chờ mãi.

**Bài 18 — Metrics.** Đo `pending_requests`, timeout rate, unmatched response count và caller-to-response latency. Giải thích tín hiệu nào phát hiện server chậm, event loop bị block hoặc protocol đang sai.

### Câu hỏi tự kiểm tra

1. Vì sao `ChannelFuture` của write không thể thay thế request future?
2. Tại sao phải có request ID khi nhiều request cùng chờ trên một Channel?
3. Pending map nên được cập nhật ở executor/thread nào?
4. Vì sao phải register pending **trước** khi write?
5. Vì sao cần remove pending trước khi complete future?
6. Timeout có chứng minh server chưa xử lý request không?
7. Cancel một `CompletableFuture` có gửi cancellation đến server không?
8. Vì sao response đến muộn không được ghép vào request mới?
9. Làm thế nào tránh request ID bị tái sử dụng trong cùng phiên?
10. Khi Channel inactive, cần làm gì với toàn bộ pending?
11. Write failure ảnh hưởng một request hay toàn bộ Channel?
12. Vì sao `CompletableFuture.thenApply` có thể làm block EventLoop?
13. Tại sao limit map size thôi chưa ngăn được task queue trước EventLoop?
14. `isWritable()` bảo vệ tài nguyên nào và không bảo vệ tài nguyên nào?
15. Vì sao không mang pending từ connection cũ sang connection mới?
16. Correlation ID và idempotency key có vai trò khác nhau ra sao?
17. Khi một response có kind sai, vì sao phải xem là lỗi protocol?
18. Khi inbound ByteBuf auto-release, caller có được dùng buffer đó sau callback không?
19. `EmbeddedChannel` có thể kiểm tra response đảo thứ tự bằng cách nào?
20. Những metric nào giúp thấy pending request leak hoặc timeout storm?

**Kết luận:** Theo dõi request đang chờ phản hồi là chức năng cốt lõi của TCP client bất đồng bộ có pipelining hoặc nhiều request in-flight. Client cần map theo **request ID**, future riêng cho kết quả ứng dụng, deadline và cancellation rõ ràng, cleanup khi write failure/Channel close, cùng quota chống pending không giới hạn. Với Netty, hãy giữ trạng thái per-Channel trên EventLoop, register trước write, remove trước complete và test cả response đảo thứ tự, late reply, cancel và reconnect. Khi operation có tác dụng phụ, timeout chỉ nói client không nhận kết quả đúng hạn; retry phải dựa trên idempotency, không dựa vào niềm tin rằng write future đã hoàn tất.

## Tài liệu tham khảo

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — ChannelFuture](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html)
- [Netty 4.1 API — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html)
- [Netty 4.1 API — EventLoop](https://netty.io/4.1/api/io/netty/channel/EventLoop.html)
- [Netty 4.1 API — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html)
- [Netty 4.1 API — LengthFieldBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
- [Java SE 21 — CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [Java SE 21 — ScheduledFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ScheduledFuture.html)
- [Java SE 21 — AtomicInteger](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html)
