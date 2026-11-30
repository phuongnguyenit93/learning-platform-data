# Thành công của write và giới hạn suy luận về bên nhận

## 1. Đặt vấn đề: write thành công là thành công ở tầng nào?

Một server Netty trả lời client bằng lệnh:

```java
ctx.writeAndFlush(response)
   .addListener(future -> {
       if (future.isSuccess()) {
           // Thành công ở tầng nào?
       }
   });
```

Nhiều lỗi thiết kế bắt đầu khi ứng dụng diễn giải `future.isSuccess()` thành **“client đã nhận và xử lý response”**. Hai mệnh đề đó không tương đương.

Trong chương **Future và Promise** của module **RUNTIME_NETWORK_ENGINE_NETTY**, chúng ta tìm hiểu cách Netty xây dựng client/server mạng bất đồng bộ qua `Channel`, `EventLoop` và `ChannelPipeline`. Kiến thức này gắn chặt với TCP/UDP, codec, `ByteBuf`, reference counting, backpressure, TLS và kiểm thử `EmbeddedChannel`.

Một thao tác write có thể hoàn tất thành công về mặt **I/O cục bộ**, nhưng vẫn chưa có bằng chứng peer đã đọc byte, parse message, chạy logic nghiệp vụ hoặc lưu dữ liệu bền vững. Khi thiết kế giao thức, phải tách **kết quả write của Netty** khỏi **xác nhận nghiệp vụ (application acknowledgment / ACK)**.

Sau bài học, bạn sẽ:

- Đọc đúng `ChannelFuture` của `write()`, `writeAndFlush()` và `close()`.
- Phân biệt ghi vào outbound pipeline, hoàn tất ghi cục bộ, TCP acknowledgment của hệ điều hành và ACK tầng ứng dụng.
- Hiểu vì sao TCP, UDP và TLS có giới hạn suy luận khác nhau.
- Thiết kế request ID, timeout, retry/idempotency và trạng thái *unknown outcome*.
- Giữ đúng ownership của `ByteBuf` và xử lý backpressure khi peer nhận chậm.
- Kiểm thử độc lập **write future** và **business ACK** bằng `EmbeddedChannel`.

## 2. Các mốc khác nhau trên hành trình của một response

Giả sử server cần gửi thông điệp `PAYMENT_OK` cho client. Hành trình khái niệm có nhiều tầng:

```mermaid
flowchart LR
    A["Business handler<br/>tạo response"] --> B["ChannelPipeline<br/>encoder / TLS"]
    B --> C["Outbound buffer<br/>Netty"]
    C --> D["Socket API / kernel<br/>phía gửi"]
    D --> E["Mạng và TCP/IP<br/>phía nhận"]
    E --> F["Ứng dụng client<br/>read / decode"]
    F --> G["Xử lý nghiệp vụ<br/>và commit"]
    G --> H["Application ACK<br/>nếu protocol có"]
```

Hãy phân biệt các mốc:

| Mốc | Điều đã xảy ra | Có thể kết luận gì? |
| --- | --- | --- |
| **M0 – Tạo response** | Handler tạo `String`, POJO hoặc `ByteBuf`. | Ứng dụng có dữ liệu muốn gửi; chưa có kết quả ghi. |
| **M1 – Gọi write** | `ctx.write(msg)` / `channel.write(msg)` trả về `ChannelFuture`. | Đã yêu cầu Netty ghi; future có thể **chưa hoàn tất**. |
| **M2 – Outbound processing** | Message đi qua encoder, interceptor, `SslHandler` và hàng đợi ghi. | Phải đợi future để biết thao tác có thành công không; codec có thể lỗi. |
| **M3 – Write future success** | Netty hoàn tất thao tác write theo contract của Channel/transport. | Ghi **cục bộ** thành công theo Netty; không chứng minh ứng dụng remote đã nhận. |
| **M4 – Remote TCP stack** | Với TCP, byte có thể được TCP stack phía nhận xác nhận ở mức giao vận. | Không đồng nghĩa process client đã đọc/parse/commit byte. |
| **M5 – Application receive** | Client đọc đủ frame, giải mã và nhận response trong logic ứng dụng. | Có thể khẳng định đã đọc nếu client gửi xác nhận phù hợp. |
| **M6 – Application processed** | Client đã thực hiện tác vụ/commit theo contract nghiệp vụ. | Chỉ biết từ **ACK được định nghĩa rõ**, không suy ra từ Netty write. |

**M3 không suy ra M4, M5 hay M6.** Mặc dù trong điều kiện bình thường TCP sẽ cố gắng vận chuyển dữ liệu tin cậy và theo đúng thứ tự, một `ChannelFuture` thành công không phải chứng thư của các tầng phía nhận.

Cũng cần hiểu M4 là một sự kiện **ở transport TCP**, thường không được API `ChannelFuture` expose thành một tín hiệu độc lập cho từng application message. Đặc biệt, TCP ACK của kernel là cơ chế khác hoàn toàn với ACK nghiệp vụ do chương trình phía nhận gửi.

### 2.1. Ví dụ về kết quả tưởng mâu thuẫn nhưng hoàn toàn có thể xảy ra

- Server ghi response xong ở tầng socket, future success; client bị kill trước khi đọc response.
- Client kernel đã nhận byte nhưng thread giải mã đang bị chặn bởi tác vụ khác.
- Client đã decode message nhưng kiểm tra quyền thất bại, nên không áp dụng thay đổi.
- Client đã commit dữ liệu nhưng **ACK trở về bị mất**, khiến server không biết kết quả.
- Server gửi một UDP datagram và write future success, nhưng datagram bị drop trên mạng.
- Server ghi bytes qua `SslHandler` thành công, song không có bằng chứng ứng dụng client đã parse hay chấp nhận nội dung.

Vì vậy, log `WRITE_SUCCESS`, `RECEIVED` và `COMMITTED` phải là **các sự kiện khác nhau**, không nên gom vào một bộ đếm.

## 3. ChannelFuture đại diện cho kết quả của một thao tác Netty

### 3.1. Không nhầm Future với dữ liệu trả về từ peer

Nhiều phương thức trên `Channel` và `Bootstrap` trả về `ChannelFuture`:

- `bootstrap.connect(remote)`: kết quả **thiết lập TCP connection cục bộ**, không phải request ACK.
- `serverBootstrap.bind(local)`: kết quả bind/listen, không phải kết quả client đã kết nối.
- `channel.write(msg)`: kết quả thao tác ghi message theo pipeline, thường phải flush.
- `channel.writeAndFlush(msg)`: kết quả thao tác write kèm flush.
- `channel.close()`: kết quả đóng Channel phía local.
- `channel.closeFuture()`: hoàn tất khi Channel được đóng; **không đại diện cho việc hoàn thành request**.

`ChannelFuture` có các trạng thái như chưa xong, hoàn tất thành công, hoàn tất thất bại hoặc hủy. Những phép kiểm tra thường dùng:

| API | Ý nghĩa |
| --- | --- |
| `future.isDone()` | Future đã ở trạng thái terminal (success/failure/cancel). |
| `future.isSuccess()` | Thao tác của future thành công. |
| `future.cause()` | Lý do thất bại, khi có. |
| `future.isCancelled()` | Future bị hủy. |
| `future.addListener(listener)` | Đăng ký callback khi future hoàn tất; không block caller. |
| `future.channel()` | Channel liên quan tới future. |
| `future.sync()/await()` | **Chờ blocking**; không dùng trong handler đang chạy trên EventLoop. |

Một `ChannelFuture` thành công **không chứa response nghiệp vụ của client**. Nếu client gửi một thông điệp `ACK|requestId`, nó đến dưới dạng **một message inbound mới**, cần decoder và handler tương ứng xử lý.

### 3.2. Mẫu xử lý write future đúng

```java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;

ChannelFuture written = ctx.writeAndFlush(response);

written.addListener(future -> {
    if (future.isSuccess()) {
        // Cập nhật write_success_total: hoàn tất ghi cục bộ.
        // KHÔNG tăng business_ack_total tại đây.
    } else {
        Throwable cause = future.cause();
        // Cập nhật write_failure_total, log có kiểm soát,
        // xử lý close/retry theo protocol và ownership.
        ctx.close();
    }
});
```

Trong đoạn này, `response` là object đã được outbound encoder hỗ trợ, chẳng hạn `String` sau `StringEncoder` hoặc `ByteBuf` trực tiếp. Lưu ý rằng listener có thể được gọi khi future đã xong ngay lúc đăng ký; callback phải ngắn, có thể chạy trên EventLoop và không gọi JDBC blocking hay `Thread.sleep()`.

**Không suy luận:** `future.isSuccess() == true` **không phải** `peerAck == true`.

### 3.3. Thất bại cục bộ không nói được toàn bộ trạng thái remote

Khi write future thất bại, ứng dụng biết thao tác ghi của Netty **không hoàn tất thành công**. Với một hệ thống có nhiều write, peer có thể đã nhận các frame trước đó hoặc một phần stream; mức độ remote đã thực hiện nghiệp vụ phải được xác định bằng protocol. Không được tự giả định “write lỗi nên peer chắc chắn chưa xử lý gì”, đặc biệt trong luồng có nhiều message, reconnect và retry.

## 4. write, flush và writeAndFlush: tương quan với thời điểm future hoàn tất

### 4.1. write không đồng nghĩa flush

```java
ChannelFuture a = ctx.write(firstMessage);
ChannelFuture b = ctx.write(secondMessage);

// Sau hai write, dữ liệu có thể còn đang chờ flush.
ctx.flush();
```

`write(msg)` đưa message vào outbound path theo contract của Netty, nhưng **không tự kích hoạt flush**. `flush()` thúc đẩy các pending outbound writes ra tầng ghi thích hợp. `writeAndFlush(msg)` kết hợp hai thao tác.

Trong một số ngữ cảnh, future từ `write(msg)` sẽ chưa hoàn tất thành công cho tới khi đường flush/write thực tế xử lý message. Đừng xem việc hàm `write(...)` đã **trả về một future object** là bằng chứng dữ liệu đã được gửi.

Bảng:

| Lời gọi | Tạo sự kiện write | Chủ động flush | Có phải ACK từ peer? |
| --- | --- | --- | --- |
| `ctx.write(msg)` | Có, bắt đầu trước context hiện tại về HEAD. | Không. | Không. |
| `ctx.flush()` | Không ghi message mới. | Có, từ context hiện tại về HEAD. | Không. |
| `ctx.writeAndFlush(msg)` | Có. | Có. | Không. |
| `channel.write(msg)` | Có, bắt đầu từ TAIL. | Không. | Không. |
| `channel.writeAndFlush(msg)` | Có. | Có. | Không. |

### 4.2. Thứ tự handler và codec vẫn ảnh hưởng kết quả write

Một pipeline điển hình của TCP length-prefixed protocol:

```text
HEAD
  SslHandler                    (nếu bật TLS)
  LengthFieldBasedFrameDecoder (inbound)
  StringDecoder                (inbound)
  LengthFieldPrepender         (outbound)
  StringEncoder                (outbound)
  BusinessHandler              (inbound: tạo response String)
TAIL
```

Khi `BusinessHandler` gọi `ctx.writeAndFlush("ACK|42")`, message đi **ngược về HEAD** qua `StringEncoder`, `LengthFieldPrepender` và `SslHandler` trước khi tới transport.

Nếu encoder nằm **phía TAIL** so với context gọi `ctx.writeAndFlush`, encoder có thể bị bypass, khiến write thất bại vì sai kiểu hoặc gửi dữ liệu không như protocol mong muốn. Khác với `ctx.write`, `channel.write` khởi phát từ TAIL. **Write success là kết quả của đường ghi đã thực sự chạy**, không phải phép kiểm tra rằng ứng dụng đã đi qua mọi handler cần thiết về nghiệp vụ và bảo mật.

### 4.3. Batching giúp tối ưu nhưng phải xác định độ trễ

Nhiều write rồi flush một lần có thể giảm overhead ở một số workload, nhưng tăng thời gian dữ liệu chờ trong outbound buffer. Một response bị trì hoãn flush có thể tạo timeout phía client dù server đã gọi `write(msg)`. Để quyết định batching, cần đo throughput, p95/p99, pending bytes, khả năng nhận chậm và số lần flush; không suy đơn giản “ít flush hơn thì luôn tốt hơn”.

## 5. TCP write thành công khác TCP ACK và application ACK

### 5.1. TCP gửi byte tin cậy, nhưng Future không phải biên nhận của ứng dụng

Khi TCP socket ghi thành công theo Netty, dữ liệu thường đã được chuyển cho cơ chế ghi socket của hệ điều hành ở phía gửi theo contract của Channel. Hệ điều hành tiếp tục chịu trách nhiệm gửi, retransmit và xử lý congestion cho luồng byte.

TCP giúp cung cấp luồng byte **theo thứ tự**, với phát hiện mất gói và retransmission khi còn điều kiện phục hồi. Tuy nhiên:

- TCP không bảo toàn ranh giới giữa các lần `writeAndFlush()`. Hai lần gửi có thể được client đọc gộp; một message có thể chia qua nhiều lần read.
- Một TCP ACK ở kernel phía nhận, kể cả khi được quan sát ở tầng mạng, chỉ liên quan tới **dữ liệu đã được TCP stack nhận**; không có nghĩa application đã gọi `read()`.
- Một client có thể đọc và decode một frame nhưng quyết định **từ chối** vì chữ ký, version, quyền truy cập hoặc quy tắc nghiệp vụ.
- Một server có thể bị crash sau khi ghi response cục bộ nhưng trước khi client xử lý.

Ví dụ:

```mermaid
sequenceDiagram
    participant S as Netty server
    participant K as Kernel/network TCP
    participant C as Client application
    S->>K: writeAndFlush(RESP)
    K-->>S: Netty write future success
    Note over S: Mới biết local write success
    K->>C: TCP bytes có thể tới sau
    C->>C: Decode / validate / xử lý
    C-->>S: ACK ứng dụng nếu có protocol
    Note over S: Chỉ ACK mới mang semantics ứng dụng đã định nghĩa
```

Sơ đồ minh họa thứ tự **logic**; callback write và thời điểm kernel/network vận chuyển cụ thể có thể khác nhau. Không suy ra một sự kiện TCP ACK riêng từ Netty future.

### 5.2. Các mức xác nhận nghiệp vụ cần đặt tên rõ

| Kiểu xác nhận | Ý nghĩa nên định nghĩa | Điều chưa được bảo đảm |
| --- | --- | --- |
| `RECEIVED` | Ứng dụng nhận và decode được request. | Có thể chưa validate hoặc thực hiện nghiệp vụ. |
| `VALIDATED` | Request đạt kiểm tra đầu vào/ủy quyền liên quan. | Có thể chưa commit thay đổi. |
| `ACCEPTED` | Đã nhận vào một hàng đợi/tác vụ theo chính sách. | Hàng đợi có thể chỉ nằm trong RAM. |
| `PROCESSED` | Đã thực thi xử lý được định nghĩa. | Không mặc nhiên có durability nếu kết quả chưa commit. |
| `COMMITTED` | Trạng thái đã được commit theo transaction/durability contract. | Peer gửi có thể **không nhận được ACK** do lỗi đường về. |

Nếu server chỉ validate rồi gửi `ACK|id|accepted`, không được ghi tài liệu rằng “ACK đồng nghĩa đã lưu bền vững”. Muốn ACK sau durable commit, hãy thật sự chờ transaction/outbox commit hoàn tất và dùng một quy tắc nhất quán về idempotency.

### 5.3. Tại sao TCP keepalive không phải request ACK?

TCP keepalive giúp phát hiện một số connection chết theo cấu hình hệ điều hành; nó không chứng minh một request cụ thể đã được xử lý. Tương tự, `Channel.isActive()`, `isOpen()` hay `isWritable()` chỉ phản ánh trạng thái channel theo góc nhìn Netty/transport, không thay thế ACK/request ID.

## 6. Với UDP, write success có giới hạn còn rộng hơn

UDP gửi từng datagram độc lập; nó không cung cấp cùng cơ chế retransmission/ordering tin cậy như TCP. Với một `DatagramChannel`:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.socket.DatagramPacket;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

// Trong handler có ctx và recipient hợp lệ:
InetSocketAddress recipient =
    new InetSocketAddress("127.0.0.1", 9000);

ByteBuf payload = ctx.alloc().buffer();
payload.writeCharSequence("PING|abc", StandardCharsets.UTF_8);

ctx.writeAndFlush(new DatagramPacket(payload, recipient))
   .addListener(future -> {
       if (future.isSuccess()) {
           // OS/Netty chấp nhận gửi datagram cục bộ.
           // KHÔNG phải peer đã nhận PING.
       } else {
           ctx.close();
       }
   });
```

Với UDP, write success thường chỉ cho biết việc gửi datagram qua local socket API thành công. Datagram vẫn có thể bị drop do mạng, firewall, receiver buffer đầy, TTL, peer offline hoặc các lý do khác. Không có một “UDP ACK mặc định”.

| Kết quả | TCP | UDP |
| --- | --- | --- |
| Future write success | Hoàn tất ghi cục bộ theo Channel/transport. | Hoàn tất thao tác gửi datagram cục bộ. |
| Đảm bảo ứng dụng phía nhận đã xử lý? | **Không.** | **Không.** |
| Ranh giới message | Cần framing tầng ứng dụng. | Giữ ranh giới datagram, nhưng có thể mất/drop. |
| Delivery/ordering tích hợp ở transport | TCP xử lý luồng có thứ tự và retransmission khi có thể. | Không bảo đảm delivery hoặc ordering. |
| Muốn biết peer xử lý request | Cần ACK/response ứng dụng. | Cần ACK/response ứng dụng, thêm retry/loss policy nếu cần. |

Một UDP endpoint có thể `connect()` để gắn peer mặc định, nhưng đó **không phải bắt tay TCP hoặc kiểm tra peer tồn tại**. Future success của `connect()` với UDP cũng không đồng nghĩa server UDP đã nhận message nào.

## 7. TLS và các tầng codec không biến write future thành business ACK

### 7.1. TLS xác thực/kênh bảo vệ, không xác nhận business commit

Với TCP+TLS, `SslHandler` đặt gần HEAD để mã hóa outbound và giải mã inbound. Khi handler nghiệp vụ gọi `writeAndFlush()`, dữ liệu có thể được encode và đưa qua TLS trước khi tới socket.

**Hai future khác nhau:**

- `SslHandler.handshakeFuture()`: báo kết quả **TLS handshake**.
- `ChannelFuture` của `writeAndFlush(applicationMessage)`: báo kết quả **write operation**.

Handshake thành công có thể cung cấp kênh TLS được cấu hình phù hợp; không có nghĩa đã gửi request hay nhận ACK. Write success qua TLS cũng không đồng nghĩa ứng dụng peer đã giải mã/xử lý message hoặc commit.

Trong ứng dụng cần kiểm tra TLS, client phải xác minh certificate và hostname theo chính sách; server cần certificate/private key hợp lệ và xác thực client nếu giao thức yêu cầu. Không bỏ kiểm tra chứng chỉ để giảm latency rồi coi đó là một phép tối ưu write thành công.

### 7.2. HTTP status code là ACK ứng dụng, nhưng semantics tùy endpoint

Ví dụ HTTP/1.1 chạy trên Netty:

- `writeAndFlush(httpResponse)` thành công ở server **không chứng minh HTTP client đã đọc response**.
- HTTP client nhận status `200 OK` có thể diễn giải là endpoint xử lý request theo API contract.
- Nhưng `200 OK` hoặc `202 Accepted` **không tự xác nhận durability hay tác vụ nền hoàn tất**; cần định nghĩa riêng trong API.
- Nếu response thất lạc sau khi server commit transaction, client timeout rồi retry có thể gây thao tác lặp lại.

WebSocket cũng tương tự: sending a text/binary frame và Netty write future success không phải ACK của WebSocket application. Muốn “message consumed” cần định nghĩa một message ACK với correlation ID riêng.

## 8. Thiết kế application ACK: ID, trạng thái, deadline và outcome không chắc chắn

### 8.1. Một protocol tối thiểu có correlation ID

Ta thiết kế một protocol ví dụ, dùng TCP framing `[4-byte length][UTF-8 payload]`. Nội dung logic:

```text
Client -> Server:
    REQ|requestId|payload

Server -> Client:
    ACK|requestId|accepted
    ERR|requestId|reason
```

Ví dụ:

```text
REQ|r-2026-00042|create-report
ACK|r-2026-00042|accepted
```

Trong bài này, `accepted` chỉ có nghĩa **server đã kiểm tra và tiếp nhận yêu cầu trong logic demo**. Nó **không** khẳng định request được lưu bền vững, tạo báo cáo hoàn tất hoặc trạng thái được đồng bộ qua nhiều node. Muốn những nghĩa đó, cần thêm các bước thực thi/commit thật và phản hồi tương ứng.

Những thành phần thiết kế bắt buộc:

1. **Request ID duy nhất trong phạm vi xác định:** đủ để ghép response với pending request; tránh ID trùng và khống chế độ dài/ký tự.
2. **Trạng thái nghiệp vụ rõ ràng:** `ACCEPTED`, `PROCESSED` hay `COMMITTED` phải có contract.
3. **Deadline/timeout:** client không giữ một pending future vô hạn.
4. **Giới hạn in-flight:** tổng số request đang chờ ACK phải hữu hạn.
5. **Connection lifecycle:** khi channel đóng hoặc TLS handshake thất bại, kết thúc/chuyển trạng thái pending request một cách có kiểm soát.
6. **Retry policy:** chỉ retry theo tính idempotency, có backoff và jitter.
7. **Deduplication:** với nghiệp vụ thay đổi trạng thái, server cần cơ chế lưu nhận diện request đã xử lý; nếu muốn bảo đảm qua restart, dữ liệu dedupe phải đủ bền vững.
8. **Observability:** tách metrics local write success khỏi ACK received/processed và timeout.

### 8.2. Ba outcome không nên gộp vào một boolean

| Tình huống | Write future | Application ACK | Kết luận |
| --- | --- | --- | --- |
| Ghi cục bộ lỗi | Failed | Chưa có | Chưa có xác nhận thực thi; cần xử lý lỗi, không mặc định retry an toàn cho mọi nghiệp vụ. |
| Ghi cục bộ thành công, ACK tới đúng hạn | Success | Received | Có bằng chứng peer đã thực hiện **mức việc mà ACK đại diện**. |
| Ghi cục bộ thành công, ACK timeout | Success | Unknown | **Unknown outcome:** peer có thể chưa nhận, đã nhận, đã xử lý hoặc đã commit nhưng ACK thất lạc. |
| Ghi cục bộ thành công rồi channel close | Success | Không có/đến muộn | Không thể suy từ close là nghiệp vụ thất bại hay thành công. |
| ACK nhận được nhưng code ACK không cam kết durability | Success/không liên quan | `ACCEPTED` | Không được tự diễn giải thành `COMMITTED`. |

**Timeout không phải bằng chứng “server chưa làm gì”.** Ví dụ một lệnh chuyển tiền được commit, nhưng response thất lạc. Nếu client gửi lại lệnh với ID mới, tiền có thể bị chuyển hai lần. Retry cần idempotency key và thiết kế deduplication/transaction phù hợp.

### 8.3. ACK cũng có thể thất lạc

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant DB as Durable storage
    C->>S: REQ|r42|update
    Note over C: write future có thể success
    S->>DB: Commit thay đổi cho r42
    DB-->>S: Commit success
    S-->>C: ACK|r42|committed (bị mất)
    Note over C: Hết deadline: outcome unknown
    C->>S: Retry cùng requestId r42
    S->>DB: Tra cứu dedupe / kết quả đã lưu
    DB-->>S: r42 đã commit
    S-->>C: ACK|r42|committed
```

Đây là **mô hình thiết kế**, không phải bảo đảm tự động do Netty/TCP cung cấp. Để tái gửi an toàn, server phải lưu kết quả idempotency đủ bền vững và gắn thao tác nghiệp vụ với record dedupe một cách nguyên tử hoặc qua quy trình nhất quán tương ứng. Nếu không, retry cùng ID vẫn chưa đủ để ngăn tác dụng lặp.

## 9. Ví dụ server Netty: ACK sau khi xử lý phần việc đã định nghĩa

Để tập trung vào write vs ACK, ví dụ server TCP sau chỉ **kiểm tra và chấp nhận thông điệp trong bộ nhớ**, sau đó gửi `ACK|requestId|accepted`. Nó không có DB hay durable commit; do đó ACK không tuyên bố điều gì vượt mức đó.

Pipeline dùng:

- `LengthFieldBasedFrameDecoder`: đọc một frame đầy đủ, bỏ 4 byte length header.
- `StringDecoder(UTF-8)`: biến payload `ByteBuf` thành `String`.
- `LengthFieldPrepender(4)` và `StringEncoder`: mã hóa response outbound.
- `SimpleChannelInboundHandler<String>`: xử lý request không blocking.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class AckDemoServer {

    private static final int MAX_PAYLOAD = 65_536;

    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup workers = new NioEventLoopGroup(2);
        Channel listening = null;

        try {
            listening = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new LengthFieldBasedFrameDecoder(
                                MAX_PAYLOAD + 4, 0, 4, 0, 4));
                        ch.pipeline().addLast(
                            new StringDecoder(StandardCharsets.UTF_8));
                        ch.pipeline().addLast(new LengthFieldPrepender(4));
                        ch.pipeline().addLast(
                            new StringEncoder(StandardCharsets.UTF_8));

                        ch.pipeline().addLast(
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        String text) {
                                    String[] parts = text.split("\\|", 3);

                                    if (parts.length != 3
                                            || !"REQ".equals(parts[0])
                                            || !parts[1].matches(
                                                  "[A-Za-z0-9_-]{1,64}")) {
                                        // Đầu vào không hợp lệ, tránh
                                        // phát ACK gây hiểu nhầm.
                                        ctx.close();
                                        return;
                                    }

                                    String requestId = parts[1];
                                    String payload = parts[2];

                                    // Demo: chỉ validate/accept cục bộ,
                                    // KHÔNG có durable processing.
                                    boolean accepted =
                                        !payload.isEmpty()
                                        && payload.length() <= 32_768;

                                    String response = accepted
                                        ? "ACK|" + requestId + "|accepted"
                                        : "ERR|" + requestId + "|invalid";

                                    ctx.writeAndFlush(response)
                                       .addListener(future -> {
                                           if (future.isSuccess()) {
                                               // Chỉ ghi WRITE_SUCCESS.
                                               // Không biết client đã nhận.
                                           } else {
                                               ctx.close();
                                           }
                                       });
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    // Log có giới hạn trong ứng dụng thật.
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            }
                        );
                    }
                })
                .bind("127.0.0.1", 9090)
                .sync().channel(); // Chỉ main thread được chờ.

            listening.closeFuture().sync();
        } finally {
            if (listening != null) listening.close().sync();
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }
}
```

**Giới hạn demo:**

- Chưa có TLS, authentication, authorization, idempotency store, rate limit, heartbeat hoặc xử lý quá tải đầy đủ.
- `accepted` chỉ là validation trong handler, **không** đảm bảo kết quả lưu bền vững hay xử lý nghiệp vụ có hiệu lực.
- Server có thể ghi ACK cục bộ thành công rồi client ngắt trước khi đọc; listener của write **không** cho biết phản hồi đã đến client.
- `payload.length()` đếm UTF-16 code units của Java String, khác byte UTF-8; frame decoder đã giới hạn byte inbound, nhưng production còn cần quy tắc giới hạn rõ cho cả payload byte và outbound.
- `split("\\|", 3)` giữ phần payload có dấu `|`; nếu protocol thực phải cho phép dữ liệu nhị phân hoặc escape ký tự, nên dùng schema/codec nghiêm ngặt hơn thay vì tự tách chuỗi.
- `sync()` chỉ ở main thread để chờ khởi động/shutdown; không gọi trong callback EventLoop.

## 10. Ví dụ client: tách write future và application ACK bằng pending map

### 10.1. Một Future khác phải đại diện cho ACK nghiệp vụ

Để ứng dụng client biết server đã gửi ACK tương ứng request ID, cần có **pending state**, không chỉ Netty write future. Mô hình:

```text
request(id)
    │
    ├── writeAndFlush(REQ|id|payload)
    │       └── ChannelFuture: local WRITE_SUCCESS / WRITE_FAILURE
    │
    └── CompletableFuture<String> pendingAck
            ├── ACK|id|accepted  → complete("accepted")
            ├── ERR|id|reason    → completeExceptionally(...)
            ├── timeout          → completeExceptionally(TimeoutException)
            └── channelInactive  → completeExceptionally(...)
```

**Quan trọng:** hai future khác nhau vì theo dõi **hai sự kiện khác nhau**.

### 10.2. Handler theo dõi ACK có giới hạn số request chờ

Ví dụ dưới đây giả định pipeline client đã có framing và `StringDecoder/StringEncoder` tương ứng với server. Mọi thay đổi `pending` được đưa về executor của context để giữ state nhất quán cho một Channel.

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class AckClientHandler
        extends SimpleChannelInboundHandler<String> {

    private static final int MAX_PENDING = 1024;
    private static final long ACK_TIMEOUT_MILLIS = 3000;

    private static final class Pending {
        final CompletableFuture<String> reply;
        final ScheduledFuture<?> timer;

        Pending(CompletableFuture<String> reply,
                ScheduledFuture<?> timer) {
            this.reply = reply;
            this.timer = timer;
        }
    }

    private final Map<String, Pending> pending = new HashMap<>();
    private volatile ChannelHandlerContext context;

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        this.context = ctx;
    }

    // Chỉ gọi khi handler đã được add vào một Channel.
    // id phải duy nhất đối với các request đang chờ trên Channel này.
    public CompletableFuture<String> request(
            String id, String payload) {
        CompletableFuture<String> result = new CompletableFuture<>();
        ChannelHandlerContext ctx = context;

        if (ctx == null) {
            result.completeExceptionally(
                new IllegalStateException("handler not added"));
            return result;
        }

        try {
            ctx.executor().execute(() -> {
                if (!ctx.channel().isActive()) {
                    result.completeExceptionally(
                        new IllegalStateException("channel inactive"));
                    return;
                }

                if (id == null
                        || !id.matches("[A-Za-z0-9_-]{1,64}")
                        || payload == null
                        || pending.size() >= MAX_PENDING
                        || pending.containsKey(id)) {
                    result.completeExceptionally(
                        new IllegalArgumentException(
                            "invalid request or limit exceeded"));
                    return;
                }

                ScheduledFuture<?> timer = ctx.executor().schedule(() -> {
                    Pending expired = pending.remove(id);
                    if (expired != null) {
                        expired.reply.completeExceptionally(
                            new TimeoutException("ACK deadline exceeded"));
                    }
                }, ACK_TIMEOUT_MILLIS, TimeUnit.MILLISECONDS);

                Pending item = new Pending(result, timer);
                pending.put(id, item);

                // Write future KHÁC future của application ACK.
                ctx.writeAndFlush("REQ|" + id + "|" + payload)
                   .addListener(write -> {
                       if (!write.isSuccess()) {
                           Pending removed = pending.remove(id);
                           if (removed != null) {
                               removed.timer.cancel(false);
                               Throwable cause = write.cause();
                               removed.reply.completeExceptionally(
                                   cause != null ? cause
                                       : new IllegalStateException(
                                           "write cancelled"));
                           }
                       }
                   });
            });
        } catch (RejectedExecutionException shuttingDown) {
            result.completeExceptionally(shuttingDown);
        }

        return result;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String message) {
        String[] parts = message.split("\\|", 3);
        if (parts.length != 3) {
            return; // Production nên log/protocol-error có giới hạn.
        }

        String kind = parts[0];
        String id = parts[1];
        if (!"ACK".equals(kind) && !"ERR".equals(kind)) {
            return;
        }

        Pending item = pending.remove(id);
        if (item == null) {
            // ACK đến muộn, ID lạ hoặc đã timeout.
            return;
        }

        item.timer.cancel(false);
        if ("ACK".equals(kind)) {
            item.reply.complete(parts[2]);
        } else {
            item.reply.completeExceptionally(
                new IllegalStateException("remote error: " + parts[2]));
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        for (Pending item : pending.values()) {
            item.timer.cancel(false);
            item.reply.completeExceptionally(
                new IllegalStateException("channel closed before ACK"));
        }
        pending.clear();
        ctx.fireChannelInactive();
    }
}
```

Những giới hạn cần xử lý khi đưa vào production:

1. **Đây là ví dụ dạy mô hình, không phải client production hoàn chỉnh.** Cần kết nối/đóng với lifecycle riêng, TLS readiness, xác thực, input limits, retry có điều kiện và logging/metrics.
2. `pending` giới hạn **theo Channel**, không phải hạn mức toàn bộ process hoặc mỗi tenant; cần quota khác ở hệ thống nhiều connection.
3. `result.complete(...)` có thể kích hoạt các callback `CompletableFuture` đồng bộ trên EventLoop. Người dùng API nên dùng `whenCompleteAsync(..., boundedBusinessExecutor)` khi callback làm việc nặng; không chạy JDBC/blocking trong callback này.
4. Khi ACK timeout, kết quả phải được xem là **unknown**, không phải “server chưa xử lý”. Nếu client retry, cần idempotency và xử lý trùng request ID.
5. Việc giữ ID ngắn, validate payload và bảo vệ protocol parsing khỏi input độc hại vẫn rất quan trọng.
6. Khi nhiều request được xử lý song song, ACK có thể đến không theo thứ tự gửi: map theo request ID giải quyết correlation, không bảo đảm ordering nghiệp vụ.
7. `write.isSuccess()` không khiến `result` hoàn tất; **chỉ ACK/ERR inbound mới hoàn tất theo semantics ứng dụng**, hoặc failure/timeout/close làm kết quả thất bại/unknown.

### 10.3. Khởi tạo pipeline tương thích cho client

Trong `ChannelInitializer<SocketChannel>` của `Bootstrap`:

```java
AckClientHandler tracker = new AckClientHandler();

ch.pipeline().addLast(
    new LengthFieldBasedFrameDecoder(65_540, 0, 4, 0, 4));
ch.pipeline().addLast(
    new StringDecoder(StandardCharsets.UTF_8));
ch.pipeline().addLast(new LengthFieldPrepender(4));
ch.pipeline().addLast(
    new StringEncoder(StandardCharsets.UTF_8));
ch.pipeline().addLast(tracker);

// Sau khi Channel đã active và nếu TLS thì handshake thành công:
CompletableFuture<String> appAck =
    tracker.request("r42", "create-report");

appAck.whenCompleteAsync((status, error) -> {
    if (error == null) {
        // Chỉ biết status server ACK theo contract.
    } else {
        // Điều tra failed/unknown và retry theo idempotency.
    }
}, boundedBusinessExecutor);
```

Đây là **snippet lắp ghép**: biến `ch`, `boundedBusinessExecutor` và thời điểm gọi request được ứng dụng cung cấp. Không gọi `request()` trong `initChannel()` trước khi kết nối active; callback send sẽ trả failure khi channel inactive.

## 11. ChannelPromise: ai có trách nhiệm hoàn tất future trong outbound handler?

### 11.1. Future để quan sát, Promise để hoàn tất

Trong Netty, `ChannelFuture` biểu diễn kết quả thao tác; `ChannelPromise` mở rộng future bằng khả năng **đánh dấu thành công/thất bại**. Một outbound handler tùy biến nhận `ChannelPromise promise` trong callback:

```java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg, ChannelPromise promise) {
    // ...
}
```

Một quy tắc quan trọng:

- Nếu **forward message**, gọi `ctx.write(msg, promise)` để giữ cùng promise, cho handler phía trước và transport hoàn tất khi thích hợp.
- Nếu **chủ động loại bỏ message**, handler phải release object reference-counted còn thuộc mình và hoàn tất/fail promise theo contract, không giữ future treo.
- Nếu **xử lý bất đồng bộ nội bộ**, phải quản lý ownership và completion chính xác, tránh complete promise sớm khi công việc thật chưa xong.
- **Không** gọi `ctx.channel().write(msg)` bên trong chính outbound `write` để forward: thao tác đó khởi phát từ TAIL, có thể đi vào chính handler lần nữa và phá promise gốc.

### 11.2. Ví dụ chặn outbound payload quá lớn

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.util.ReferenceCountUtil;

public final class OutboundLimitHandler
        extends ChannelOutboundHandlerAdapter {

    private static final int MAX_BYTES = 64 * 1024;

    @Override
    public void write(ChannelHandlerContext ctx,
                      Object msg, ChannelPromise promise) {
        if (msg instanceof ByteBuf
                && ((ByteBuf) msg).readableBytes() > MAX_BYTES) {
            // Handler đã giữ message, không chuyển tiếp.
            ReferenceCountUtil.release(msg);
            promise.tryFailure(
                new IllegalArgumentException("payload too large"));
            return;
        }

        // Để upstream encoder/transport xử lý và hoàn tất promise.
        ctx.write(msg, promise);
    }
}
```

Nếu handler này được đặt **sau StringEncoder** trên đường outbound, nó có thể nhận `String` thay vì `ByteBuf`; điều kiện `instanceof ByteBuf` không bảo vệ payload cuối. Hãy sắp xếp đúng pipeline và kiểm thử **kiểu message tại điểm kiểm tra**.

### 11.3. Kết quả write từ nhiều outbound message

Một encoder có thể biến một message thành nhiều `ByteBuf` outbound (ví dụ length header và payload). Netty có cơ chế phối hợp promise cho các đường encoder được thiết kế phù hợp; nếu tự viết outbound handler tách một write thành nhiều write, phải bảo đảm promise gốc **chỉ hoàn tất đúng theo contract sau khi các phần cần thiết được xử lý**. Không gọi `promise.setSuccess()` ngay khi chỉ vừa enqueue một phần rồi bỏ qua failure của phần còn lại.

Nhưng kể cả khi toàn bộ message thành phần ghi thành công, **vẫn chưa thể suy ra application ACK**.

## 12. ByteBuf ownership: future success không thay thế release đúng

### 12.1. Ai sở hữu outbound buffer?

Một `ByteBuf` cấp phát mới thường có `refCnt() == 1`. Khi ứng dụng **chuyển quyền sở hữu** buffer vào một lời gọi outbound được Netty tiếp nhận, pipeline/transport chịu trách nhiệm release theo contract sau khi xử lý. Không tự release cùng reference ngay sau `writeAndFlush(buf)`.

```java
ByteBuf buf = ctx.alloc().buffer();
buf.writeBytes(new byte[] { 1, 2, 3 });

ctx.writeAndFlush(buf).addListener(future -> {
    if (!future.isSuccess()) {
        // Ghi log/metrics xử lý lỗi.
    }
});

// KHÔNG gọi buf.release() ở đây: đã chuyển ownership outbound.
// KHÔNG retain vô hạn chỉ vì cần đợi peer nhận.
```

Nếu ứng dụng cấp phát rồi xảy ra exception **trước khi chuyển ownership hợp lệ**, phải cleanup buffer còn thuộc mình theo contract của code path. Nếu một outbound handler chủ động drop message, nó phải xử lý release/fail promise như ở mục 11.2.

### 12.2. Echo inbound buffer: auto-release và retain

`SimpleChannelInboundHandler<ByteBuf>` mặc định tự release inbound message sau `channelRead0()`. Nếu echo lại cùng vùng nhớ:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class EchoBytes
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf input) {
        // Giữ thêm một reference cho outbound.
        ctx.writeAndFlush(input.retain());
        // Input reference ban đầu do handler cha auto-release.
    }
}
```

Không dùng `ctx.writeAndFlush(input)` mà không retain nếu callback sẽ auto-release input trước khi outbound thực sự sử dụng reference. Đồng thời, không gọi release lần hai sau retain trong handler mặc định. Khi chuyển `ByteBuf` sang executor bất đồng bộ, dùng copy hoặc retain/retainedDuplicate kèm release rõ ràng cả nhánh failure và rejection.

### 12.3. Không giữ ByteBuf để chờ ACK nếu không cần

Để theo dõi application ACK, thường chỉ cần giữ **request ID, deadline, thông tin retry/idempotency và trạng thái logic**. Không cần giữ nguyên direct `ByteBuf` đã gửi cho tới khi peer phản hồi. Giữ buffer quá lâu vì nhầm write future với ACK có thể gây:

- Direct memory tăng và pool không thể tái sử dụng vùng nhớ.
- Tăng áp lực GC hoặc leak nếu retain mà không release.
- Backlog lớn khi peer chậm, dù socket outbound đã hoàn tất từng write.
- Khó xử lý timeout và shutdown.

Khi cần retry, có thể lưu **payload ở dạng domain object hoặc byte[] immutable có giới hạn**, tuân chính sách bộ nhớ, rồi encode lại với `ByteBuf` mới. Không giữ reference-counted buffer bất định chỉ vì “đang đợi ACK”.

## 13. Backpressure và outbound queue: có write success nhưng hệ thống vẫn quá tải

### 13.1. Pending write không có nghĩa remote đang đọc kịp

Nếu peer đọc rất chậm, outbound buffer trong Netty/kernel có thể tích tụ. Channel có thể chuyển sang `isWritable() == false` khi pending outbound bytes vượt `WriteBufferWaterMark`:

```java
serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024));
```

Chỉ đặt watermark **không tự ngăn** ứng dụng gọi `writeAndFlush()` thêm hàng nghìn lần. Phải dùng tín hiệu `channelWritabilityChanged()` và chính sách giảm tốc/bounded queue, request in-flight limit, timeout và xử lý slow consumer.

Một hệ thống không được phép đánh dấu toàn bộ request là “đã giao thành công” chỉ vì từng write future cuối cùng có success. Nó còn cần metrics tách riêng ACK, retry, timeout và response chưa được ứng dụng peer xác nhận.

### 13.2. Hai loại backlog khác nhau

| Backlog | Nằm ở đâu? | Giải pháp |
| --- | --- | --- |
| **Outbound pending writes** | Netty Channel outbound buffer/kernel socket. | `isWritable()`, watermarks, giới hạn producer và timeout. |
| **Application pending ACK** | Map/queue request ID đang chờ peer phản hồi. | `MAX_PENDING`, deadline, retry/idempotency, cleanup khi close. |
| **Business executor queue** | Pool xử lý JDBC/SDK/CPU nặng. | Bounded worker queue, admission control và circuit breaker. |

Ba backlog trên có thể cùng tồn tại và tăng theo các nguyên nhân khác nhau. `WRITE_BUFFER_WATER_MARK` không giới hạn map pending ACK, cũng như giới hạn map pending ACK không đảm bảo outbound không phình ra nếu response rất lớn.

### 13.3. Đừng giải quyết writable=false bằng sleep

`Thread.sleep()`, `Future.get()` hay `ChannelFuture.sync()` trong callback của `EventLoop` sẽ chặn I/O của nhiều Channel cùng loop, có thể làm backlog tệ hơn. Đợi writability bằng cơ chế callback/scheduling nhẹ, không block thread I/O.

## 14. Observability: đặt tên metric theo điều thật sự đã đo

Một số metric nên tách biệt:

| Metric | Đo gì? | Không được diễn giải thành |
| --- | --- | --- |
| `outbound_write_attempt_total` | Số lần ứng dụng cố ghi. | Số message đã đến peer. |
| `outbound_write_success_total` | Future write hoàn tất thành công. | Số request đã được peer xử lý. |
| `outbound_write_failure_total` | Future write thất bại. | Số request chắc chắn chưa bao giờ tác động tới peer. |
| `application_ack_received_total` | Số ACK hợp lệ nhận được theo request ID. | Số durable commits nếu ACK chỉ nghĩa accepted. |
| `application_ack_timeout_total` | Số deadline hết mà chưa có ACK. | Số request chắc chắn thất bại tại remote. |
| `pending_ack_count` | Số request còn chờ kết quả logic. | Kích thước Netty outbound queue. |
| `outbound_pending_bytes` | Byte đang chờ ghi ở tầng Netty theo metric khả dụng. | Số byte remote chưa đọc. |
| `channel_non_writable_events_total` | Số lần nhận tín hiệu backpressure. | Số packet bị mất. |

Nên đo thêm **success throughput** và latency p50/p95/p99 tại client **từ lúc gửi request tới lúc nhận ACK có semantics mong muốn**, số lần retry, duplicated request, connection resets, direct memory, heap, queue depth và event loop lag. Đối với giao thức không có ACK, phải ghi rõ metric “send completed” là **send ở tầng cục bộ**, không gắn nhãn “delivered”.

Một ví dụ: 10.000 write success/s, nhưng chỉ 8.500 application ACK/s. Chưa đủ dữ kiện để kết luận mất 15% gói: có thể còn pending, ACK trễ, timeout, server từ chối hoặc client không đọc/parse. Cần đo cửa sổ thời gian, request ID, deadline và các trạng thái terminal của từng request để phân loại chính xác.

## 15. Kiểm thử với EmbeddedChannel: local write success ≠ business ACK

`EmbeddedChannel` chạy pipeline trong bộ nhớ; nó đặc biệt phù hợp để kiểm tra **đường write và future** độc lập với **ACK inbound**. Không có TCP socket thực, nên không dùng nó để suy ra retransmission, TCP ACK ở kernel, latency của NIC hay UDP loss.

### 15.1. Test: write hoàn tất trước khi có ACK

```java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

public class AckIsNotWriteFutureTest {

    @Test
    void localWriteSuccessDoesNotCompleteApplicationAck() {
        CompletableFuture<String> appAck = new CompletableFuture<>();

        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String text) {
                    if ("ACK|r42|accepted".equals(text)) {
                        appAck.complete("accepted");
                    }
                }
            }
        );

        try {
            ChannelFuture localWrite =
                channel.writeAndFlush("REQ|r42|hello");
            channel.runPendingTasks();

            assertTrue(localWrite.isSuccess()); // Local embedded write.
            assertFalse(appAck.isDone());       // Chưa có ACK inbound.
            assertEquals("REQ|r42|hello", channel.readOutbound());

            // Chỉ khi inbound nhận ACK đúng request mới xong.
            channel.writeInbound("ACK|r42|accepted");
            assertTrue(appAck.isDone());
            assertEquals("accepted", appAck.join());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

**Giải thích:** `EmbeddedChannel.writeAndFlush` ở đây hoàn tất thao tác outbound **trong bộ nhớ**; client không nhận socket byte nào ngoài phạm vi test. Kết quả `appAck` là một future khác, chỉ được hoàn thành khi inbound handler nhận thông điệp ACK phù hợp. Đây là bằng chứng về **contract của code**, không phải benchmark hoặc xác nhận TCP delivery.

### 15.2. Test: outbound handler có thể fail promise

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.ReferenceCountUtil;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class FailedWritePromiseTest {

    @Test
    void failedWriteCompletesPromiseAndReleasesMessage() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new ChannelOutboundHandlerAdapter() {
                @Override
                public void write(ChannelHandlerContext ctx,
                                  Object msg,
                                  ChannelPromise promise) {
                    ReferenceCountUtil.release(msg);
                    promise.tryFailure(
                        new IOException("simulated outbound failure"));
                }
            }
        );

        ByteBuf payload = Unpooled.copiedBuffer(
            "hello", StandardCharsets.UTF_8);

        try {
            ChannelFuture written = channel.writeAndFlush(payload);
            channel.runPendingTasks();

            assertTrue(written.isDone());
            assertFalse(written.isSuccess());
            assertNotNull(written.cause());
            assertEquals(0, payload.refCnt()); // Handler đã release.
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Test cố ý chặn một message outbound. Handler không forward nên nó phải **release reference-counted input** và **fail promise**; không để future treo. Trong production, lỗi write cũng phải được xử lý qua metrics, cleanup và retry policy.

### 15.3. Những phép thử cần làm thêm

1. `write(msg)` chưa flush, sau đó flush và quan sát future/queue theo implementation.
2. Server đã gửi ACK nhưng client không xử lý inbound trước deadline.
3. Client nhận ACK sai request ID, ACK trùng hoặc ACK tới sau timeout.
4. TCP connection đóng trước khi ACK; tất cả pending request được cleanup.
5. Server commit thành công nhưng response ACK thất lạc; retry cùng idempotency key không tạo tác dụng lặp.
6. Peer đọc chậm, `isWritable()` chuyển trạng thái và producer có điều tiết đúng.
7. `SimpleChannelInboundHandler<ByteBuf>` echo bằng retain, receiver/test release đúng.
8. TLS handshake lỗi/thành công và việc ghi application data ở thời điểm hợp lệ.
9. UDP datagram mất, trễ hoặc đảo thứ tự trong test mô phỏng protocol.
10. Outbound encoder tạo nhiều `ByteBuf`, future của message gốc vẫn được hoàn tất theo contract và không leak.

Cần **integration test bằng TCP/UDP socket thật** để quan sát đóng kết nối, timeout, TLS và hành vi network/OS; `EmbeddedChannel` không chứng minh được hệ thống sẽ phân phối dữ liệu thành công trong một mạng không ổn định.

## 16. Các lỗi triển khai thường gặp

| Sai lầm | Tại sao sai? | Cách khắc phục |
| --- | --- | --- |
| Tăng `business_success_total` khi `writeFuture.isSuccess()` | Chỉ biết ghi cục bộ hoàn tất. | Tăng metric business sau ACK đúng semantics. |
| Gọi `writeAndFlush()` rồi đóng channel ngay và coi dữ liệu đã tới | Close có thể xảy ra khi còn pending bytes; write success vẫn không có business ACK. | Ít nhất đóng sau write future nếu contract cần; ACK/deadline nếu cần xác nhận nghiệp vụ. |
| Dùng TCP ACK của kernel thay cho application ACK | TCP ACK không biết logic/commit của application. | Thiết kế ACK có request ID và trạng thái. |
| UDP write success được ghi là delivered | UDP có thể drop mà sender không biết. | ACK/timeout/loss metric ở tầng protocol. |
| ACK=accepted nhưng tài liệu tuyên bố durable | Server chưa commit dữ liệu bền vững. | Đặt tên trạng thái chính xác; ACK sau commit nếu thực sự cần. |
| Timeout rồi retry thao tác non-idempotent với ID mới | Remote có thể đã commit trước khi ACK mất. | Idempotency key, dedupe bền vững, điều tra unknown outcome. |
| `ChannelFuture.sync()` trong handler | EventLoop bị block hoặc phát hiện deadlock. | `addListener()`/callback, worker bounded cho việc blocking. |
| Outbound handler drop message nhưng không fail promise | Caller có thể chờ future mãi. | Release input thuộc handler, hoàn tất/fail promise. |
| `ctx.channel().write()` bên trong outbound `write()` | Có thể khởi chạy lại từ TAIL và đi vào chính handler. | `ctx.write(msg, promise)`. |
| Release `ByteBuf` ngay sau `writeAndFlush(buf)` | Pipeline đã nhận ownership, có nguy cơ use-after-release. | Không release cùng reference; release ở đúng chủ sở hữu. |
| Retain buffer đến khi ACK nhưng không giới hạn pending | Tăng direct memory/leak khi peer chậm. | Giữ metadata/payload giới hạn, encode lại khi retry. |
| Chỉ đặt `WriteBufferWaterMark` rồi tiếp tục write vô hạn | Watermark là tín hiệu, không chặn tất cả writes. | Admission control, bounded queues, timeout và điều tiết. |
| Xem `channel.isActive()` là peer healthy | Trạng thái transport không xác minh ứng dụng. | Heartbeat/application ACK và state machine đúng contract. |
| Không xử lý ACK trùng hoặc ACK tới muộn | Pending state có thể hoàn tất lặp hoặc memory leak. | Correlation, loại bỏ pending nguyên tử và cleanup đúng một lần. |

## 17. Bài thực hành và câu hỏi tự kiểm tra

### 17.1. Bài tập A – phân tích mốc thành công

Hãy vẽ timeline cho một request TCP:

1. Client tạo `REQ|id|payload`.
2. Client gọi `writeAndFlush`, nhận `ChannelFuture`.
3. Client nhận write success.
4. Server nhận và decode frame.
5. Server ghi DB.
6. Server gửi `ACK|id|committed`.
7. Client nhận ACK.

Tại từng mốc, ghi **điều chắc chắn biết được** và **điều chưa thể kết luận**. Thử xóa bước 7 (ACK bị mất) và giải thích vì sao không thể tự suy request chưa commit.

### 17.2. Bài tập B – tách hai Future

Dùng `EmbeddedChannel` để tạo một `ChannelFuture` ghi cục bộ và một `CompletableFuture` cho ACK. Cho write hoàn tất success, nhưng không phát inbound ACK: kiểm tra ACK future vẫn pending; sau đó phát ACK với đúng ID để hoàn tất. Thử thêm ACK sai ID và timeout để bảo đảm logic correlation không cho false success.

### 17.3. Bài tập C – retry/idempotency

Thiết kế API `createOrder(idempotencyKey, payload)` với các yêu cầu:

- Server lưu key và kết quả theo một contract phù hợp giao dịch.
- Client retry cùng key khi timeout nhưng không nhận tạo đơn hàng trùng.
- Trường hợp ACK thất lạc và client reconnect được xử lý.
- Trạng thái `ACCEPTED`/`COMMITTED` được định nghĩa và giám sát tách biệt.

Viết state table cho request: `NEW → SENT → ACKED/FAILED/UNKNOWN`; giải thích khi nào có thể retry và khi nào phải truy vấn trạng thái nghiệp vụ.

### 17.4. Bài tập D – backpressure và TLS

Cho một client TCP+TLS đọc chậm. Quan sát `pending outbound bytes`, `isWritable()`, write future success/failure và thời gian nhận ACK. Giữ cùng cấu hình TLS, codec và payload giữa các lần đo. Bổ sung bounded pending request map; so sánh p99, error/timeout và direct memory. Giải thích vì sao **write future success/s không phải business success/s**.

### 17.5. Câu hỏi tự kiểm tra

1. `ChannelFuture.isSuccess()` của `writeAndFlush` xác nhận chính xác tầng nào?
2. Vì sao TCP ACK của kernel không chứng minh ứng dụng phía nhận đã gọi logic xử lý?
3. Nếu client timeout sau khi server commit, kết quả nghiệp vụ là failed hay unknown?
4. Vì sao một ACK `accepted` không được tự diễn giải thành `committed`?
5. `write(msg)` khác `writeAndFlush(msg)` như thế nào? Gọi `write` trả về Future đã có nghĩa dữ liệu được gửi chưa?
6. `ChannelFuture` và `ChannelPromise` khác nhau ở khả năng nào?
7. Outbound handler nên làm gì với promise nếu chủ động drop một `ByteBuf`?
8. Vì sao `ctx.channel().write(msg)` bên trong outbound callback có thể gây lặp?
9. Khi UDP write success, có thể biết peer đã nhận datagram không?
10. `SslHandler.handshakeFuture()` có giống ACK cho một message nghiệp vụ không?
11. Việc `Channel.closeFuture()` hoàn tất có xác nhận bên kia xử lý xong request không?
12. Làm thế nào thiết kế request ID, deadline và cleanup pending state khi channel đóng?
13. Vì sao nên giữ metadata thay vì retain `ByteBuf` vô hạn khi đợi ACK?
14. `WriteBufferWaterMark` có giới hạn map pending ACK của ứng dụng không?
15. Vì sao `EmbeddedChannel` giúp chứng minh hai future độc lập nhưng không mô phỏng TCP ACK thật?
16. Khi chọn retry một tác vụ có side effect, những cơ chế nào giúp giảm nguy cơ thực thi trùng?

**Kết luận:** Thành công của `writeAndFlush()` có nghĩa Netty đã **hoàn tất thao tác ghi cục bộ theo contract của Channel và transport**, không phải peer đã nhận, hiểu, xử lý hay commit dữ liệu. TCP, UDP và TLS đều không tự biến write future thành application ACK. Nếu nghiệp vụ cần xác nhận, hãy thiết kế **ACK có request ID, trạng thái rõ ràng, deadline và idempotency**, đồng thời quản lý `ChannelPromise`, `ByteBuf`, EventLoop và backpressure đúng cách. Chỉ khi phân biệt các tầng thành công này, metric, retry và xử lý lỗi mới phản ánh đúng thực tế hệ thống mạng.
