# Readiness khác với dữ liệu nghiệp vụ đã sẵn sàng như thế nào?

Trong lập trình mạng bất đồng bộ, **readiness** có nghĩa là hệ điều hành báo một thao tác I/O *có khả năng tiến triển mà không phải chờ lâu trên socket*. Readiness **không có nghĩa** ứng dụng đã nhận đủ một yêu cầu, đã giải mã được thông điệp, hoặc đã có kết quả nghiệp vụ để trả về. Đây là sự phân biệt nền tảng khi dùng Java NIO và Netty.

Bài học thuộc chương **Nền tảng mạng** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Hiểu đúng readiness sẽ giúp bạn thiết kế client/server bất đồng bộ với `EventLoop`, `Channel` và pipeline; chọn codec cho TCP/UDP; quản lý `ByteBuf`, backpressure và TLS; viết kiểm thử `EmbeddedChannel`; đồng thời tránh chặn event loop khi dữ liệu ứng dụng còn thiếu.

## 1. Mục tiêu học tập

Sau bài này, bạn cần có khả năng:

1. Phân biệt **I/O readiness**, **byte đã đọc được**, **frame hoàn chỉnh** và **yêu cầu nghiệp vụ hợp lệ**.
2. Diễn giải ý nghĩa của `OP_ACCEPT`, `OP_CONNECT`, `OP_READ`, `OP_WRITE` trong Java NIO, cùng giới hạn của từng loại tín hiệu.
3. Giải thích tại sao TCP có thể chuyển một thông điệp thành nhiều lần đọc hoặc gộp nhiều thông điệp trong một lần đọc.
4. Dùng decoder trong pipeline Netty để chỉ chuyển **message hoàn chỉnh** đến handler nghiệp vụ.
5. Phân biệt socket có thể ghi, `Channel.isWritable()`, future ghi thành công và việc đối tác **đã xử lý** phản hồi.
6. Kiểm thử tình huống dữ liệu đến từng phần bằng `EmbeddedChannel`.

**Tiền đề:** Java cơ bản, TCP là dòng byte, UDP là datagram; nên biết sơ lược `Selector` và `ByteBuffer`. Tên “readiness” ở đây nói về **khả năng thực hiện I/O**, không phải readiness probe của hệ thống triển khai hay trạng thái “đã sẵn sàng phục vụ” của một dịch vụ.

## 2. Bốn lớp trạng thái khác nhau

Một kết nối có thể báo “có thể đọc” trong khi ứng dụng **chưa có đủ dữ liệu** để thực hiện một thao tác nghiệp vụ.

| Lớp | Ai xác định? | Ví dụ trạng thái | Chưa thể kết luận điều gì? |
| --- | --- | --- | --- |
| **I/O readiness** | Kernel, selector, transport | Socket có tín hiệu có thể đọc | Chưa chắc đọc được bao nhiêu byte, chưa chắc có nguyên một message |
| **Byte đã có trong bộ đệm** | Socket read, Netty `ByteBuf` | Đã nhận 3 byte của một frame 9 byte | Chưa đủ một frame |
| **Thông điệp ứng dụng hoàn chỉnh** | Frame decoder, message decoder | Đã ghép đủ prefix, payload; giải mã UTF-8 được | Chưa chắc JSON/protocol hợp lệ hoặc được phép thực hiện |
| **Nghiệp vụ có thể xử lý/hoàn tất** | Validation, authentication, logic và dịch vụ phụ thuộc | Request hợp lệ, được cấp quyền, dữ liệu phụ thuộc đáp ứng | Chưa chắc phản hồi đã được client nhận và áp dụng |

Các điều kiện này không đồng nhất và không thể suy ra lẫn nhau. Trong một thiết kế tốt, mỗi lớp chịu trách nhiệm về **điều kiện hoàn thành** của chính mình.

~~~mermaid
flowchart TD
    A["Kernel / transport<br/>socket báo I/O readiness"] --> B["EventLoop đọc được một số byte"]
    B --> C{"Đã có đủ frame?"}
    C -->|"Chưa"| D["Decoder giữ phần byte còn thiếu<br/>chờ sự kiện đọc tiếp"]
    D --> B
    C -->|"Rồi"| E["Decoder tạo message hoàn chỉnh"]
    E --> F{"Message hợp lệ và có quyền?"}
    F -->|"Không"| G["Trả lỗi theo giao thức / đóng nếu cần"]
    F -->|"Có"| H["Handler nghiệp vụ xử lý"]
    H --> I["Encoder + hàng đợi ghi outbound"]
~~~

**Một ví dụ dễ nhớ:** người đưa thư đã tới cửa là *readiness*; trong tay bạn có một phần phong bì là *byte đã nhận*; mở ra và đọc đủ lá thư là *frame hoàn chỉnh*; kiểm tra chữ ký và thực hiện yêu cầu trong thư mới là *nghiệp vụ*.

## 3. Readiness trong Java NIO thực sự thông báo điều gì?

`Selector` theo dõi nhiều `SelectableChannel` ở chế độ không chặn. Khi gọi `select()`, chương trình nhận tập `SelectionKey` có thao tác quan tâm đã ở trạng thái sẵn sàng. Đó là **gợi ý để thử thao tác I/O**, không phải cam kết rằng một giao thức ứng dụng đã hoàn tất.

| Readiness | Thao tác thường thực hiện tiếp | Điều phải xử lý |
| --- | --- | --- |
| `OP_ACCEPT` | `ServerSocketChannel.accept()` | Một kết nối mới có thể được chấp nhận; `accept()` vẫn có thể trả về `null` trong tình huống trạng thái thay đổi |
| `OP_CONNECT` | `SocketChannel.finishConnect()` | Kết nối không chặn có thể hoàn tất hoặc thất bại; cần kiểm tra kết quả/ngoại lệ |
| `OP_READ` | `SocketChannel.read(ByteBuffer)` | Có thể đọc một phần byte, gặp EOF (`-1`), hoặc có lần đọc trả `0`; không đảm bảo frame đầy đủ |
| `OP_WRITE` | `SocketChannel.write(ByteBuffer)` | Có khả năng ghi vào bộ đệm gửi, nhưng số byte ghi có thể nhỏ hơn dữ liệu còn lại, thậm chí bằng `0` |

Giả sử selector báo `OP_READ`. Kết quả đọc ở phía Java có thể là:

~~~java
// Minh họa trong vòng xử lý key.isReadable() của Java NIO.
ByteBuffer scratch = ByteBuffer.allocate(4096);
int n = socketChannel.read(scratch); // SocketChannel đang ở non-blocking mode.

if (n > 0) {
    scratch.flip();
    // Đưa đúng n byte mới nhận vào bộ đệm tích lũy của giao thức.
    // Chỉ parse request khi bộ đệm tích lũy đã chứa đủ frame.
} else if (n == 0) {
    // Hiện chưa lấy được byte nào; không suy ra request rỗng.
} else {
    // n == -1: phía đối tác đã kết thúc luồng đọc (EOF).
    // Xử lý dữ liệu chưa hoàn chỉnh và đóng kết nối phù hợp.
}
~~~

Đây là đoạn **minh họa logic**, chưa phải server đầy đủ: nó cần quản lý `SelectionKey`, bộ đệm tích lũy giữa nhiều lần đọc, lỗi I/O và dọn dẹp tài nguyên. Sai lầm thường gặp là đặt parser vào nhánh `n > 0` rồi giả định “đã đọc được byte” đồng nghĩa “đủ request”.

Readiness cũng không đồng nghĩa “mọi thao tác sẽ luôn thành công”. Socket có thể bị đóng, điều kiện thay đổi hoặc tiến trình khác tiêu thụ dữ liệu trước lúc thao tác. Chương trình vẫn cần xử lý giá trị trả về và exception.

## 4. TCP: có thể đọc được nhưng chưa có nguyên thông điệp

TCP vận chuyển **dòng byte có thứ tự**, không lưu ranh giới giữa các lần gọi `write()` của ứng dụng. Một lần ghi phía gửi có thể được nhận ở nhiều lần đọc phía nhận; nhiều lần ghi cũng có thể được trả về trong cùng một lần đọc. Không có quan hệ 1–1 giữa lần `channelRead()` và request.

Xét giao thức ví dụ:

~~~text
Frame TCP = [4 byte unsigned length, big-endian] [payload UTF-8]

Payload: "HELLO" = 5 byte
Toàn bộ frame (9 byte):
00 00 00 05  48 45 4C 4C 4F
| prefix |  | H  E  L  L  O  |
~~~

Kernel có thể giao byte cho ứng dụng theo các đợt:

| Đợt đọc | Byte mới | Tổng byte tích lũy | Có đủ frame chưa? |
| --- | --- | --- | --- |
| 1 | `00 00` | 2 byte, prefix chưa đủ | **Chưa** |
| 2 | `00 05 48` | 5 byte, biết cần 5 byte payload nhưng chỉ có `H` | **Chưa** |
| 3 | `45 4C 4C 4F` | 9 byte, đủ 4 byte prefix + 5 byte payload | **Rồi**: phát một message `HELLO` |

Có thể thay ba đợt trên bằng **một đợt 9 byte** hoặc bằng nhiều đợt nhỏ hơn. Giao thức vẫn phải cho ra **đúng một** message `HELLO`. Nếu phía gửi chuyển liên tục hai frame, một đợt đọc có thể chứa cả hai; decoder phải phát ra **hai** message.

~~~mermaid
sequenceDiagram
    participant C as TCP client
    participant K as Kernel / socket
    participant N as Netty EventLoop
    participant D as Frame decoder
    participant H as Handler nghiệp vụ
    C->>K: Gửi frame [length=5][HELLO]
    K-->>N: Có thể đọc; nhận 2 byte
    N->>D: 00 00
    Note over D: Chờ thêm prefix
    K-->>N: Có thể đọc; nhận 3 byte
    N->>D: 00 05 H
    Note over D: Đã biết độ dài; còn thiếu 4 byte
    K-->>N: Có thể đọc; nhận 4 byte
    N->>D: E L L O
    D->>H: String "HELLO" (một message)
~~~

**Lưu ý:** “Đã có prefix” chỉ giúp biết số byte còn thiếu. Phải kiểm tra giới hạn tối đa trước khi cấp phát/đợi payload; không nên tin độ dài do client khai báo một cách vô điều kiện.

### 4.1. Vì sao đọc thêm một lần chưa chắc đủ?

Nếu đang thiếu 4 byte, gọi `read()` lần nữa trong event loop không đảm bảo nhận được 4 byte ngay. Một lời gọi không chặn có thể trả `0`; vòng lặp đọc liên tục chỉ để “đợi đủ request” có thể biến thành **busy loop**, chiếm CPU mà không tạo tiến triển. Nếu chuyển sang đọc chặn hoặc `Thread.sleep()` thì những Channel khác dùng chung event loop bị ảnh hưởng.

Cách đúng là giữ trạng thái giải mã qua các lần đọc và **trả quyền điều khiển cho EventLoop** để nhận đợt byte tiếp theo khi có. Netty cung cấp những decoder hỗ trợ cơ chế này.

### 4.2. Byte có sẵn cũng chưa đồng nghĩa dữ liệu hợp lệ

Ngay cả khi frame hoàn chỉnh, handler vẫn phải kiểm tra:

- **Định dạng:** UTF-8, JSON, protobuf, số phiên bản và trường bắt buộc có hợp lệ không?
- **Ngữ nghĩa:** số tiền có âm không, request ID có hợp lệ không, thời điểm có hết hạn không?
- **Bảo mật:** client đã xác thực chưa, có quyền gọi thao tác này không?
- **Trạng thái nghiệp vụ:** bản ghi có tồn tại không, đơn hàng đã xử lý trước đó chưa, phụ thuộc bên ngoài có đang sẵn sàng không?

Decoder xác định “đủ bytes để giải mã”. **Handler nghiệp vụ** quyết định có thể xử lý yêu cầu và trả kết quả gì. Vì vậy không nên đưa validation nghiệp vụ vào phép kiểm `isReadable()` của `ByteBuf`.

## 5. Netty chuyển readiness thành sự kiện và thông điệp như thế nào?

Với transport NIO, `EventLoop` quản lý Channel và thực hiện các thao tác I/O khi thích hợp. Netty chuyển dữ liệu đọc được thành các sự kiện `channelRead(...)` qua `ChannelPipeline`. Nếu handler đầu tiên nhận `ByteBuf` thô, **mỗi message ở đây chỉ là một phần byte được Netty đọc trong đợt đó**, chưa chắc ứng với một request. Muốn handler nghiệp vụ nhận request hoàn chỉnh, hãy lắp **framing decoder** trước.

### 5.1. Pipeline cho giao thức có length-prefix

Trong `ChannelInitializer<SocketChannel>.initChannel(SocketChannel ch)`, có thể cấu hình:

~~~java
ch.pipeline()
    // Đầu vào: đợi đủ 4-byte length prefix và payload.
    // maxFrameLength=1024 tính cả 4 byte prefix.
    .addLast("frameDecoder",
        new LengthFieldBasedFrameDecoder(1024, 0, 4, 0, 4))
    .addLast("stringDecoder",
        new StringDecoder(StandardCharsets.UTF_8))

    // Đầu ra (traversal chạy ngược từ handler nghiệp vụ):
    // String -> ByteBuf -> [length-prefix + bytes].
    .addLast("lengthPrepender", new LengthFieldPrepender(4))
    .addLast("stringEncoder",
        new StringEncoder(StandardCharsets.UTF_8))
    .addLast("business", new SimpleChannelInboundHandler<String>() {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String request) {
            // Chỉ được gọi khi frame đầy đủ đã được giải mã.
            // Đây là điểm bắt đầu validation và xử lý nghiệp vụ.
            if (!request.equals("HELLO")) {
                ctx.writeAndFlush("ERROR:unknown-command");
                return;
            }
            ctx.writeAndFlush("ACK:HELLO");
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            // Trong sản phẩm thật: ghi log có kiểm soát, phân loại lỗi.
            ctx.close();
        }
    });
~~~

Các import tương ứng nằm trong `io.netty.handler.codec`, `io.netty.handler.codec.string`, `io.netty.channel` và `java.nio.charset.StandardCharsets`. Đây là **đoạn cấu hình pipeline**, chưa bao gồm `ServerBootstrap` và phần khởi động server.

Cách đọc cấu hình:

1. `LengthFieldBasedFrameDecoder(1024, 0, 4, 0, 4)` đọc trường độ dài bắt đầu tại offset `0`, dài `4` byte; không điều chỉnh length, loại `4` byte prefix khỏi đầu ra, và áp giới hạn **1.024 byte cho toàn frame**.
2. `StringDecoder` chỉ nhận payload byte đã đủ frame rồi chuyển thành `String`. Nếu cần kiểm tra UTF-8 nghiêm ngặt, áp dụng chính sách giải mã/validation rõ ràng thay vì dựa vào việc đã có `String`.
3. `SimpleChannelInboundHandler<String>` xử lý một chuỗi hoàn chỉnh. Điều này **không tự bảo đảm** chuỗi là request hợp lệ hoặc handler không chặn.
4. `ctx.writeAndFlush("ACK:HELLO")` đi **ngược** trong pipeline: qua `StringEncoder` để tạo byte, rồi `LengthFieldPrepender` để thêm 4 byte độ dài trước khi gửi. Vị trí outbound handler rất quan trọng.
5. Tầng gửi phải thống nhất **byte order** (ví dụ big-endian) và cách tính độ dài theo **số byte payload**, không theo `String.length()` (số ký tự/mã đơn vị UTF-16).

Với giao thức theo dòng, có thể thay decoder độ dài bằng `LineBasedFrameDecoder` hoặc `DelimiterBasedFrameDecoder`. Với định dạng không có ranh giới rõ, phải thiết kế quy tắc framing trước khi viết parser.

### 5.2. Những callback dễ bị hiểu sai

| API / sự kiện | Nó thực sự nói gì? | Nó **không** chứng minh |
| --- | --- | --- |
| `channelActive()` | Channel đã hoạt động theo vòng đời transport | Đã có request; TLS đã bắt tay xong; đã xác thực client |
| `channelRead(ctx, msg)` | Một message được handler trước chuyển đến, có thể là `ByteBuf` thô hoặc object đã decode | Mọi loại `msg` đều là request đầy đủ |
| `channelReadComplete()` | Kết thúc một chu kỳ đọc của Channel | Đã kết thúc frame, request hoặc stream ứng dụng |
| `ByteBuf.isReadable()` | `readableBytes() > 0` tại thời điểm gọi | Payload đầy đủ hoặc hợp lệ |
| `channelInactive()` | Kết nối không còn hoạt động | Những byte/frame còn thiếu sẽ tiếp tục đến |
| `SslHandler.handshakeFuture()` thành công | Bắt tay TLS đã hoàn thành theo Netty | Request ứng dụng đã đến hoặc được chấp thuận nghiệp vụ |

**Quy tắc:** tầng trước có thể giao **ByteBuf thô**, **frame**, hoặc **đối tượng ứng dụng**; luôn biết kiểu dữ liệu mà handler phía trước đã cam kết tạo ra. Không suy luận tính hoàn chỉnh chỉ từ tên callback.

## 6. Chiều ghi: writable không có nghĩa đối tác đã nhận xong

Readiness còn tồn tại ở **chiều ghi**. Khi `OP_WRITE` sẵn sàng, socket có thể nhận **một phần** dữ liệu mới vào bộ đệm gửi của hệ điều hành. Nó không báo “client đã đọc hết phản hồi”.

Ví dụ Java NIO khi một `ByteBuffer` chứa dữ liệu chưa gửi:

~~~java
// Minh họa ở callback writable của non-blocking SocketChannel.
int wrote = socketChannel.write(pendingBytes);
// write() tăng position theo số byte đã nhận vào socket send buffer.

if (pendingBytes.hasRemaining()) {
    // Vẫn còn byte cần ghi: tiếp tục quan tâm OP_WRITE.
    key.interestOps(key.interestOps() | SelectionKey.OP_WRITE);
} else {
    // Hết dữ liệu chờ: bỏ OP_WRITE để tránh vòng lặp đánh thức liên tục.
    key.interestOps(key.interestOps() & ~SelectionKey.OP_WRITE);
}
~~~

Một `OP_WRITE` có thể liên tục được báo khi socket còn chỗ; vì thế đăng ký quan tâm ghi mãi mà không có gì để ghi gây **busy loop**. Trong Netty, cơ chế vận chuyển và hàng đợi outbound đã xử lý phần lớn chi tiết này; code ứng dụng nên dựa trên API của Netty thay vì thao tác `SelectionKey` trực tiếp.

Ba khái niệm khác nhau cần phân biệt:

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Socket write readiness** | Hệ điều hành báo có khả năng ghi thêm vào bộ đệm socket; lời gọi ghi vẫn có thể ghi một phần |
| **`Channel.isWritable()`** | Netty đánh giá khả năng ghi dựa vào trạng thái Channel và hàng đợi outbound, chịu tác động của ngưỡng `WriteBufferWaterMark` |
| **`ChannelFuture` của `writeAndFlush()` hoàn tất thành công** | Thao tác ghi của Netty hoàn tất theo hợp đồng của nó; **không phải** xác nhận nghiệp vụ phía nhận đã xử lý message |

Nếu cần chắc chắn đối tác đã **xử lý** yêu cầu, hãy thiết kế **ACK ở tầng ứng dụng**, gắn request ID, timeout và cơ chế xử lý gửi lại khi phù hợp. TCP có đảm bảo truyền dòng byte theo thứ tự trong kết nối đang hoạt động, nhưng future ghi phía gửi không thay thế ACK nghiệp vụ.

### 6.1. Backpressure nối ba tầng với nhau

Giả sử ứng dụng sinh phản hồi nhanh hơn đường mạng hoặc client có thể đọc. Hàng đợi outbound tăng lên; chỉ nhìn “socket đã sẵn sàng ghi” không giải quyết được việc **đầu ra đang chậm hơn đầu vào**.

Với Netty:

- Theo dõi `Channel.isWritable()` và `channelWritabilityChanged()`; khi Channel không writable, **tạm dừng/giảm tốc** nguồn sinh thông điệp và dùng hàng đợi **có giới hạn**.
- Cấu hình `WriteBufferWaterMark` theo sức chứa ứng dụng; ngưỡng high/low điều khiển trạng thái writable, không tự giới hạn toàn bộ dữ liệu ứng dụng có thể tích lũy ở nơi khác.
- Có thể điều tiết đọc qua `AUTO_READ`/`ChannelConfig.setAutoRead(false)` hoặc gọi `read()` chủ động, nhưng phải có đường **bật đọc trở lại**; nếu tắt mãi sẽ gây nghẽn.
- Tránh `Thread.sleep()`, I/O chặn, gọi `sync()` hoặc `await()` trong event loop để “đợi writable” hay “đợi đủ frame”: điều đó cản các Channel khác dùng cùng EventLoop.

Backpressure là **chính sách kiểm soát lượng công việc trong ứng dụng**, còn I/O readiness là tín hiệu của tầng vận chuyển. Cả hai cần phối hợp.

## 7. Hai trường hợp đặc biệt: TLS và UDP

### TLS: socket active nhưng plaintext chưa sẵn sàng

Trong kết nối TLS, TCP đã thiết lập chỉ là điều kiện cần. `SslHandler` còn phải thực hiện handshake và giải mã ciphertext trước khi các handler ứng dụng thấy plaintext. Khi cần xác nhận handshake hoàn tất, dùng cơ chế theo dõi `SslHandler.handshakeFuture()` hoặc sự kiện TLS phù hợp. **`channelActive()` của TCP không chứng minh handshake đã thành công**; handshake thành công lại cũng không bảo đảm request ứng dụng đầy đủ hay được phép.

Phân tách hợp lý: **TCP transport → TLS handshake/decryption → protocol framing → authentication/authorization → business logic**.

### UDP: có ranh giới datagram nhưng chưa chắc đủ nghiệp vụ

UDP không giống dòng byte TCP. Mỗi `DatagramPacket` là một datagram có ranh giới riêng, nên không cần “ghép lại TCP stream” bằng length-prefix. Tuy vậy:

- Datagram có thể mất, trùng hoặc tới sai thứ tự; một datagram cũng có thể không chứa toàn bộ giao dịch nghiệp vụ khi ứng dụng chủ động chia thông điệp thành nhiều mảnh.
- Socket có thể readable vì **một** datagram đã tới, nhưng một nghiệp vụ cần **nhiều** datagram hoặc cần xác minh sequence, checksum, timeout.
- Đừng hiểu “một datagram đã nhận” thành “toàn bộ giao dịch đã hoàn tất”. Nếu thiết kế phân mảnh/tái lắp ghép ở tầng ứng dụng, phải đặt giới hạn kích thước và thời gian lưu các mảnh.

## 8. Kiểm chứng bằng EmbeddedChannel

Kiểm thử nên tái hiện hai tình huống quan trọng: **một frame đến nhiều đợt** và **nhiều frame đến cùng một đợt**. Không cần mở cổng mạng hay đoán cách kernel thực tế chia byte; `EmbeddedChannel` đưa các mảnh `ByteBuf` qua decoder một cách xác định.

Ví dụ Java với Netty 4.x và JUnit 5:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class FrameReadinessTest {
    private static EmbeddedChannel channel() {
        return new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(1024, 0, 4, 0, 4),
            new StringDecoder(StandardCharsets.UTF_8)
        );
    }

    @Test
    void onlyPublishesMessageWhenAllBytesHaveArrived() {
        EmbeddedChannel ch = channel();
        try {
            // 4-byte length = 5, payload = "HELLO"
            assertFalse(ch.writeInbound(
                Unpooled.wrappedBuffer(new byte[]{0, 0})));
            assertNull(ch.readInbound());

            assertFalse(ch.writeInbound(
                Unpooled.wrappedBuffer(new byte[]{0, 5, 0x48})));
            assertNull(ch.readInbound());

            assertTrue(ch.writeInbound(
                Unpooled.wrappedBuffer(new byte[]{0x45, 0x4C, 0x4C, 0x4F})));
            assertEquals("HELLO", ch.readInbound());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void decodesTwoFramesEvenWhenTheyArriveTogether() {
        EmbeddedChannel ch = channel();
        try {
            ByteBuf wire = Unpooled.buffer()
                .writeInt(1).writeByte('A')
                .writeInt(1).writeByte('B');

            assertTrue(ch.writeInbound(wire));
            assertEquals("A", ch.readInbound());
            assertEquals("B", ch.readInbound());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Test đầu chứng minh **đã có dữ liệu từ hai đợt đọc vẫn chưa đủ để phát message**; test sau chứng minh **một đợt nhận có thể chứa hai message**. Decoder sẽ quản lý phần byte còn thiếu giữa các lần `writeInbound(...)`. Dùng `finishAndReleaseAll()` để dọn tài nguyên và message còn lại trong Channel giả lập.

**Mở rộng bộ kiểm thử:** prefix không đầy đủ rồi đóng kết nối; length âm/không hợp lệ hoặc vượt giới hạn; payload rỗng; nhiều frame liên tiếp; chuỗi UTF-8 nhiều byte bị chia ở ranh giới; client đọc chậm; inbound message được giữ ngoài callback có được `retain()/release()` đúng không. Không nên kỳ vọng tất cả lỗi đều được xử lý bằng cùng một exception hay cùng một đường đóng kết nối.

## 9. Các lỗi thường thấy và cách nhận diện

| Hiện tượng | Nhầm lẫn gốc | Hướng xử lý |
| --- | --- | --- |
| JSON parser thỉnh thoảng báo thiếu dấu `}` khi tải cao | Mỗi `channelRead()` bị coi là một request | Đặt frame decoder trước JSON parser; test split/coalesce |
| Đọc TCP thấy `n == 0` rồi tưởng client gửi request rỗng | Readiness bị hiểu thành dữ liệu chắc chắn có sẵn | Chỉ parse khi nhận đủ số byte yêu cầu; xử lý riêng `0` và EOF |
| Kết quả bị dính `HELLOWORLD` | Hai message bị gộp thành một lần đọc | Có delimiter, length field hoặc quy tắc framing cụ thể |
| Client không nhận được phản hồi dù future ghi thành công | Future gửi bị coi là ACK nghiệp vụ | Theo dõi phản hồi/ACK phía client, timeout và request ID |
| CPU cao dù lưu lượng thấp | Liên tục quan tâm `OP_WRITE` mà không có dữ liệu chờ, hoặc spin chờ frame | Chỉ yêu cầu writable khi thực sự cần; để decoder chờ đợt đọc sau |
| Socket TCP đã kết nối nhưng giải mã dữ liệu lỗi | Chưa phân biệt TLS ciphertext với plaintext, hoặc chưa hoàn tất handshake | Đặt `SslHandler` đúng vị trí; kiểm tra handshake và thứ tự pipeline |
| Event loop bị chậm khi phụ thuộc database trả lời chậm | Chặn callback đọc để “đợi dữ liệu nghiệp vụ sẵn sàng” | Chuyển thao tác chặn sang executor phù hợp; quay lại callback bất đồng bộ |
| RAM tăng khi client đọc chậm | Chỉ quan tâm readiness, thiếu backpressure | Theo dõi outbound queue, writability và giới hạn hàng đợi |

Khi debug, hãy ghi log hoặc metric **tại từng ranh giới**: số byte nhận; số frame decoder phát; số message parse hợp lệ; số yêu cầu được phép xử lý; số phản hồi được xếp hàng/ghi lỗi. Các con số này giúp xác định sự cố ở lớp nào thay vì chỉ nhìn số lần `channelRead()`.

## 10. Thực hành và câu hỏi tự kiểm tra

**Bài thực hành A — nhận diện trạng thái:** Với frame `[00 00 00 05][HELLO]`, hãy lập bảng sự kiện khi nhận lần lượt `00`, `00 00`, `05 H E`, `L L O`. Ở mỗi lần, ghi rõ “socket readable?”, “bao nhiêu byte đã tích lũy?”, “đủ frame?”, “handler nghiệp vụ đã chạy?”.

**Bài thực hành B — tránh ngộ nhận:** Đổi test `EmbeddedChannel` để truyền một phần header, một phần payload rồi chèn frame thứ hai vào cùng buffer cuối; chứng minh cuối cùng nhận đúng hai `String` theo thứ tự.

**Bài thực hành C — mô phỏng chậm:** Xây handler sinh nhiều phản hồi và client đọc chậm. Quan sát `Channel.isWritable()`, số byte chờ ghi và `channelWritabilityChanged()`; thiết kế điểm tạm ngừng sinh dữ liệu và khởi động lại khi Channel cho phép.

Tự trả lời các câu sau trước khi học sâu hơn:

1. `SelectionKey.isReadable()` báo true có thể chứng minh một request đã đủ byte hay chưa? Vì sao?
2. Sự khác nhau giữa `ByteBuf.readableBytes() > 0` và decoder phát một message là gì?
3. Vì sao `channelReadComplete()` không thể dùng làm ký hiệu “cuối request TCP”?
4. `OP_WRITE`, `Channel.isWritable()` và future `writeAndFlush()` bảo đảm những điều khác nhau nào?
5. Vì sao `channelActive()` không đủ để khẳng định kết nối TLS đã sẵn sàng xử lý request?
6. Nếu một phản hồi đã ghi xong mà client báo chưa nhận được kết quả nghiệp vụ, cần xác minh tại tầng nào?

**Tiêu chí hoàn thành:** bạn có thể phân biệt bốn lớp trạng thái bằng ví dụ cụ thể, dựng pipeline có framing decoder và viết test cho dữ liệu bị chia/gộp. Từ đó, các chủ đề `ByteBuf`, backpressure, TLS và lập trình không chặn với `EventLoop` sẽ dễ hiểu và ít lỗi hơn.

## 11. Tài liệu tham khảo

- [Java NIO `SelectionKey` (Java SE API)](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/SelectionKey.html): các operation readiness.
- [Java NIO `SocketChannel` (Java SE API)](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/SocketChannel.html): non-blocking read/write và connect.
- [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html): Channel, EventLoop, pipeline và handler.
- [`LengthFieldBasedFrameDecoder` API](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html): thông số và giới hạn frame.
- [`EmbeddedChannel` API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html): kiểm thử inbound/outbound.
- [Netty reference-counted objects](https://netty.io/wiki/reference-counted-objects.html): trách nhiệm quản lý bộ nhớ khi chuyển giao ByteBuf.

*Phạm vi phiên bản:* ví dụ Netty sử dụng các API của dòng 4.x; hãy chọn dependency và hành vi tương ứng với phiên bản dự án đang triển khai.
