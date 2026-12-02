# Phản hồi lỗi giao thức và quyết định đóng kết nối

Trong chương **Giao thức ứng dụng** của mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**, một server Netty phải xử lý request hợp lệ, dữ liệu sai định dạng, lệnh không được hỗ trợ, lỗi xác thực, quá tải và sự cố transport. Khi phát hiện lỗi, hai quyết định cần được đưa ra riêng biệt:

1. **Phản hồi gì cho peer?** Có thể gửi mã lỗi ứng dụng, thông báo ngắn, yêu cầu thử lại hoặc không gửi phản hồi nếu chưa thiết lập được giao thức.
2. **Kết nối có thể tiếp tục không?** Giữ kết nối để xử lý request tiếp theo, tạm dừng nhận dữ liệu, đóng sau khi gửi lỗi, hay đóng ngay lập tức?

Không phải lỗi nào cũng cần đóng TCP connection. Một request đúng framing nhưng sai tham số thường có thể bị từ chối và cho phép request tiếp theo. Ngược lại, nếu length field bị hỏng và server không còn biết byte tiếp theo thuộc frame nào, tiếp tục parse có thể làm lệch toàn bộ stream. Khi đó, đóng kết nối thường là lựa chọn an toàn.

> **Nguyên tắc quyết định:** Chỉ giữ kết nối khi server còn xác định được ranh giới message, trạng thái phiên và cách tiếp tục xử lý một cách an toàn. Nếu framing hoặc trạng thái bảo mật đã mất tính tin cậy, hãy kết thúc kết nối. Nếu chỉ một request không hợp lệ, trả lỗi ở cấp request và giữ phiên theo chính sách.

Bài viết dùng Netty 4.1.x, TCP line framing cho ví dụ minh họa và các API Channel/Future chuẩn. Nội dung gắn với mục tiêu xây dựng client/server mạng bất đồng bộ: tổ chức `ChannelPipeline`, codec, EventLoop, quản lý lỗi, TLS, backpressure và vòng đời tài nguyên.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt lỗi framing, lỗi cú pháp, lỗi nghiệp vụ, lỗi xác thực, lỗi quá tải và lỗi nội bộ.
2. Quyết định khi nào gửi error response rồi giữ kết nối, gửi lỗi rồi đóng, hoặc đóng ngay.
3. Thiết kế error envelope có mã ổn định, request ID và thông tin retry an toàn.
4. Hiểu vì sao cần `writeAndFlush(...).addListener(ChannelFutureListener.CLOSE)` để gửi lỗi trước khi đóng.
5. Tránh gọi `ctx.close()` ngay trước khi response lỗi được flush.
6. Xử lý lỗi decoder, oversized frame, TLS handshake failure và EOF giữa frame.
7. Quản lý request đang chạy, response đến muộn, cancellation và cleanup khi Channel đóng.
8. Áp dụng rate limit, backpressure và chính sách đóng sau nhiều lần vi phạm.
9. Kiểm thử response lỗi, giữ kết nối và close-after-write bằng `EmbeddedChannel`.

## 2. Phân biệt lỗi ở từng tầng

Một hệ thống Netty thường có nhiều tầng cùng tham gia xử lý một request:

```text
TCP transport
   ↓
TLS (nếu có)
   ↓
Framing decoder
   ↓
Message decoder / schema parser
   ↓
Authentication / authorization
   ↓
Business validation
   ↓
Application handler
```

Lỗi ở mỗi tầng có mức độ ảnh hưởng khác nhau. Không nên gom mọi ngoại lệ vào một nhánh “có lỗi thì đóng” mà không hiểu trạng thái hiện tại.

| Nhóm lỗi | Ví dụ | Có thể tiếp tục? | Chính sách thường phù hợp |
| --- | --- | --- | --- |
| Transport | Socket reset, I/O failure, peer đóng | Thường không | Dọn state và kết thúc Channel |
| TLS handshake/record | Chứng thư sai, handshake thất bại, record không hợp lệ | Không thể xử lý application protocol bình thường | Đóng TLS connection |
| Framing | Length âm, frame vượt giới hạn, delimiter không xuất hiện trong giới hạn | Thường không nếu không thể đồng bộ lại | Báo lỗi nếu còn an toàn rồi đóng |
| Syntax/schema | Thiếu field, command sai cấu trúc nhưng frame đã hoàn chỉnh | Có | Trả MALFORMED_REQUEST, giữ phiên nếu chưa vượt ngưỡng |
| Semantic/business | Số tiền âm, trạng thái đơn hàng không cho phép | Có | Trả lỗi nghiệp vụ, giữ phiên |
| Authentication | Token hết hạn, credential không hợp lệ | Tùy chính sách | Từ chối request; rate limit hoặc đóng sau nhiều lần |
| Authorization | User không có quyền gọi operation | Thường có thể | Trả FORBIDDEN, không tiết lộ tài nguyên nhạy cảm |
| Unsupported feature/version | Lệnh hoặc version không được hỗ trợ | Tùy khả năng thương lượng | Trả UNSUPPORTED, có thể đóng nếu không tương thích |
| Overload | Queue đầy, quota hết, service đang bận | Có thể sau khi giảm tải | Trả BUSY/RESOURCE_EXHAUSTED, pause hoặc từ chối có giới hạn |
| Internal failure | Bug, dependency lỗi, trạng thái bất ngờ | Tùy mức độ ảnh hưởng | Trả lỗi chung nếu request còn an toàn; log chi tiết nội bộ |

### 2.1. Câu hỏi quyết định quan trọng nhất

Trước khi chọn close policy, hãy trả lời:

- Server đã đọc đủ một frame và biết chính xác điểm kết thúc của request chưa?
- Có thể bỏ request lỗi mà vẫn xác định byte tiếp theo bắt đầu frame kế tiếp không?
- Trạng thái session/authentication có còn đáng tin không?
- Lỗi chỉ ảnh hưởng request hiện tại hay đã làm hỏng Channel/decoder/cryptographic state?
- Có request khác đang chạy trên cùng Channel không?
- Có thể gửi response lỗi trong giới hạn memory/backpressure hiện tại không?
- Việc giữ kết nối có tạo điều kiện cho peer tiếp tục tiêu tốn CPU, memory hoặc thử đoán credential không?

Nếu framing không còn đồng bộ, **không cố parse request tiếp theo bằng cách đoán**. Một response lỗi không sửa được byte stream đã mất ranh giới.

## 3. Hai trục độc lập: phản hồi lỗi và vòng đời kết nối

Phản hồi lỗi là hành vi ở application protocol; đóng kết nối là hành vi transport/session. Hai quyết định có thể kết hợp theo nhiều cách:

| Phản hồi | Kết nối | Trường hợp |
| --- | --- | --- |
| Có error response | Giữ mở | Request sai cú pháp nhưng frame hoàn chỉnh; command không hỗ trợ |
| Có error response | Đóng sau khi write hoàn tất | Frame quá dài nhưng decoder còn ở trạng thái có thể gửi thông báo ngắn |
| Không có error response | Đóng ngay | TCP reset, TLS handshake thất bại trước application protocol, stream hỏng nặng |
| Có response thành công | Đóng sau write | Client gửi lệnh QUIT hoặc phiên cần kết thúc có trật tự |
| Không có response ngay | Giữ mở nhưng pause | Server đang quá tải và có cơ chế backpressure/timeout rõ ràng |

Không nên xem “đã gọi write” là “peer đã nhận được response”. `ChannelFuture` thành công cho biết thao tác ghi của Netty hoàn tất theo transport, không phải bằng chứng ứng dụng phía client đã đọc và xử lý dữ liệu. Nếu cần xác nhận nghiệp vụ, protocol phải có ACK ở application layer.

### 3.1. Error response rồi giữ kết nối

Ví dụ client gửi:

```text
REQ req-17 PING
REQ req-18 UNKNOWN
REQ req-19 PING
```

Server có thể trả:

```text
RES req-17 OK PONG
RES req-18 ERR UNKNOWN_COMMAND
RES req-19 OK PONG
```

Request thứ hai sai ở mức command, nhưng framing và request ID vẫn hợp lệ. Server có thể từ chối riêng request đó, sau đó tiếp tục xử lý request tiếp theo.

### 3.2. Error response rồi đóng

Ví dụ peer gửi một frame vượt giới hạn. Server có thể gửi một response chung nếu đã có một đường outbound an toàn:

```text
RES - ERR FRAME_TOO_LARGE
```

Sau khi write hoàn tất, server đóng Channel. Dấu `-` biểu thị không xác định được request ID đáng tin cậy từ frame lỗi. Không echo lại length hoặc payload do peer kiểm soát vào error response.

### 3.3. Đóng ngay

Nếu TLS handshake chưa hoàn tất, application protocol chưa được thiết lập. Gửi một dòng lỗi plaintext theo giao thức ứng dụng có thể không có ý nghĩa hoặc làm lộ thông tin. Hãy để TLS layer xử lý thất bại và đóng kết nối theo chính sách TLS.

Tương tự, nếu socket đã reset hoặc peer đã đóng, việc gửi response không còn khả thi. Chỉ cần cleanup state và ghi nhận sự kiện.

## 4. Thiết kế error response ổn định

Error response là một phần của protocol public. Client cần dựa vào **mã lỗi ổn định**, không nên phụ thuộc vào chuỗi mô tả thay đổi theo phiên bản hoặc ngôn ngữ.

Một error envelope tổng quát có thể có:

| Trường | Mục đích | Quy tắc |
| --- | --- | --- |
| requestId | Ghép response với request | Chỉ echo ID đã parse và validate |
| status | OK hoặc ERR | Giá trị enum ổn định |
| code | Mã lỗi máy đọc được | Không thay đổi tùy nội dung log |
| message | Mô tả ngắn cho client | Không chứa stack trace, SQL, path hoặc secret |
| retryable | Gợi ý request có thể thử lại | Phải phù hợp với idempotency và trạng thái thực |
| retryAfterMs | Thời gian chờ gợi ý khi quá tải | Có giới hạn và không bắt buộc với mọi lỗi |

Ví dụ JSON minh họa:

```json
{
  "requestId": "req-42",
  "status": "ERR",
  "code": "RESOURCE_EXHAUSTED",
  "message": "Server is temporarily busy",
  "retryable": true,
  "retryAfterMs": 500
}
```

Không phải protocol nào cũng cần tất cả trường. Với binary protocol, các trường có thể là enum và integer. Với text protocol, có thể dùng một dòng response ngắn. Điều quan trọng là client có thể phân biệt lỗi theo code.

### 4.1. Mã lỗi nên mô tả điều gì?

| Code | Ý nghĩa | Gợi ý xử lý client |
| --- | --- | --- |
| MALFORMED_REQUEST | Request không đúng cú pháp/schema | Sửa request; không retry y nguyên |
| FRAME_TOO_LARGE | Frame vượt giới hạn | Giảm payload; kết nối thường bị đóng |
| UNSUPPORTED_VERSION | Version không được hỗ trợ | Chọn version tương thích |
| UNKNOWN_COMMAND | Command không tồn tại | Kiểm tra API/protocol |
| UNAUTHENTICATED | Chưa xác thực hoặc credential không hợp lệ | Xác thực lại theo flow an toàn |
| FORBIDDEN | Không đủ quyền | Không retry cùng quyền hiện tại |
| INVALID_ARGUMENT | Tham số không hợp lệ | Sửa dữ liệu |
| CONFLICT | Trạng thái nghiệp vụ xung đột | Đọc trạng thái mới rồi quyết định |
| BUSY | Service tạm thời không nhận thêm việc | Retry có backoff nếu operation an toàn |
| DEADLINE_EXCEEDED | Quá deadline | Tra cứu kết quả nếu request có tác dụng phụ |
| CANCELLED | Request đã được hủy theo contract | Không giả định mọi tác dụng phụ đã rollback |
| INTERNAL_ERROR | Lỗi nội bộ không phân loại cho client | Dùng request ID để tra log hỗ trợ |

### 4.2. Không để error message trở thành kênh rò rỉ thông tin

Không trả về client:

- Stack trace hoặc tên class nội bộ.
- SQL query, connection string, hostname hoặc đường dẫn file.
- Token, credential, certificate detail nhạy cảm.
- Nội dung request nguyên bản nếu có thể chứa secret.
- Trạng thái cho phép attacker phân biệt tài khoản tồn tại/không tồn tại nếu chính sách yêu cầu che giấu.
- Thông tin về các dịch vụ nội bộ hoặc topology.

Client cần code và requestId; nhân viên vận hành cần log chi tiết trong hệ thống quan sát có kiểm soát. Hai mục đích này không nên dùng chung một message.

### 4.3. Retryable không có nghĩa cứ thử lại là an toàn

Nếu server trả BUSY, retry sau backoff có thể hợp lý. Nhưng nếu request đã thực hiện một phần tác dụng phụ, timeout hoặc disconnect không cho client biết chắc operation đã rollback.

Với thao tác tạo đơn hàng, thanh toán hoặc ghi dữ liệu, cần **idempotency key** hoặc request ID có semantics rõ. Error response phải phân biệt “chưa nhận xử lý”, “đã nhận nhưng chưa hoàn tất” và “đã hoàn tất” nếu client cần ra quyết định retry.

## 5. Quy tắc chọn giữ hay đóng kết nối

Có thể dùng ma trận sau như điểm bắt đầu. Protocol cụ thể vẫn phải định nghĩa rõ các trường hợp ngoại lệ.

| Điều kiện | Response | Connection policy | Lý do |
| --- | --- | --- | --- |
| Request frame hoàn chỉnh, sai cú pháp | MALFORMED_REQUEST | Giữ, tăng violation counter | Boundary còn rõ |
| Request hợp lệ, tham số nghiệp vụ sai | INVALID_ARGUMENT | Giữ | Chỉ request hiện tại thất bại |
| Command không hỗ trợ | UNKNOWN_COMMAND | Giữ hoặc thương lượng version | Có thể parse request tiếp theo |
| Length field âm/overflow hoặc frame vượt max | Có thể gửi lỗi chung | Thường đóng sau write | Không tiếp tục tin stream |
| Header chưa đủ byte | Chưa phản hồi | Chờ trong deadline | Có thể là phân mảnh TCP bình thường |
| EOF giữa frame | Thường không response | Đóng/cleanup | Request chưa hoàn chỉnh |
| TLS handshake thất bại | Không gửi application error | Đóng | Chưa có application protocol an toàn |
| Authentication sai một lần | UNAUTHENTICATED | Tùy chính sách | Có thể cho phép flow xác thực lại |
| Nhiều lần vi phạm/auth failure | Có thể trả lỗi cuối | Đóng hoặc rate-limit | Hạn chế brute force và abuse |
| Queue đầy, chưa nhận task | BUSY | Giữ nếu có quota; có thể pause | Cho peer retry có kiểm soát |
| Internal exception làm state session không xác định | INTERNAL_ERROR nếu an toàn | Đóng | Tránh tiếp tục với state hỏng |
| Client gửi QUIT hợp lệ | BYE | Đóng sau write | Kết thúc có trật tự |

### 5.1. Lỗi request có thể phục hồi

Giữ kết nối khi các điều kiện sau cùng đúng:

- Frame đã được decode hoàn chỉnh.
- Request ID hoặc boundary tiếp theo vẫn rõ.
- Decoder không còn ở trạng thái discard/malformed.
- Session state không bị hỏng.
- Error response có kích thước nhỏ và có thể ghi.
- Việc tiếp tục không vi phạm chính sách bảo mật hoặc rate limit.

### 5.2. Lỗi làm mất đồng bộ framing

Đóng khi server không thể xác định chắc chắn điểm bắt đầu của frame tiếp theo. Ví dụ:

- Length field cho biết một frame vượt giới hạn.
- Decoder custom phát hiện length không hợp lệ.
- Delimiter framing vượt giới hạn và protocol không có resynchronization đáng tin cậy.
- Parser binary phát hiện cấu trúc header không thể khôi phục.
- Client đóng giữa frame và không có cơ chế resume.

Không được tự bỏ một số byte tùy ý để “thử parse tiếp”. Việc đó có thể khiến server diễn giải payload thành command hoặc authorization field.

### 5.3. Lỗi bảo mật và vi phạm lặp lại

Một request không có quyền có thể chỉ cần trả FORBIDDEN. Nhưng các dấu hiệu sau cần chính sách mạnh hơn:

- Nhiều malformed request trong một phiên.
- Credential guessing hoặc token probing.
- Message vượt giới hạn liên tục.
- Gửi dữ liệu không hợp lệ với tốc độ cao.
- Cố tình giữ frame chưa hoàn tất để tiêu tốn memory.
- Lặp lại operation bị từ chối dù server đã báo lỗi.

Có thể dùng violation counter, token bucket, per-IP/per-account rate limit và connection admission control. Counter cần giới hạn và cập nhật trên đúng executor sở hữu Channel. Đừng để một lỗi đơn lẻ vô hại làm đóng hàng loạt kết nối hợp lệ.

## 6. Đóng ngay hay đóng sau khi gửi response?

Đây là chi tiết quan trọng khi triển khai Netty.

### 6.1. Vì sao writeAndFlush rồi close ngay là sai?

Mẫu nguy hiểm:

```java
ctx.writeAndFlush("ERR FRAME_TOO_LARGE\n");
ctx.close();
```

`writeAndFlush()` là thao tác bất đồng bộ. Gọi `ctx.close()` ngay sau đó có thể đóng transport trước khi write hoàn tất; client có thể không nhận được error response.

### 6.2. Dùng ChannelFutureListener.CLOSE

Mẫu đúng khi muốn gửi response rồi đóng:

```java
ctx.writeAndFlush("ERR FRAME_TOO_LARGE\n")
    .addListener(ChannelFutureListener.CLOSE);
```

`ChannelFutureListener.CLOSE` đóng Channel khi thao tác write hoàn tất, kể cả trường hợp write thất bại. Nếu muốn giữ kết nối khi write thành công và chỉ đóng khi lỗi, có thể dùng `CLOSE_ON_FAILURE`.

```java
ctx.writeAndFlush("ERR UNKNOWN_COMMAND\n")
    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
```

Không gọi `sync()` hoặc `await()` để đợi write trong handler. Listener được gọi theo cơ chế Future của Netty; việc chờ đồng bộ trên EventLoop có thể chặn chính thread cần xử lý I/O và completion.

### 6.3. Write Future thành công không phải application ACK

Khi write Future thành công, dữ liệu đã được xử lý theo đường ghi của Netty/transport. Điều đó không chứng minh peer application đã parse hoặc commit response. Nếu protocol cần xác nhận, client phải gửi ACK riêng hoặc thực hiện bước tiếp theo có correlation ID.

Đối với close-after-write, TCP bảo toàn thứ tự byte đã gửi trước FIN, nhưng ứng dụng vẫn nên xử lý trường hợp client disconnect/reset trước khi response tới nơi.

## 7. Ví dụ protocol TCP có error response và close policy

Ví dụ dùng một giao thức dòng ASCII đơn giản:

```text
Request:
REQ <requestId> <command>\n

Response thành công:
RES <requestId> OK <value>\n

Response lỗi:
RES <requestId> ERR <errorCode>\n

Command:
PING  → PONG
CLOSE → BYE rồi đóng kết nối
Command khác → UNKNOWN_COMMAND, giữ kết nối
Request sai cú pháp → MALFORMED_REQUEST
Ba request sai cú pháp → gửi lỗi cuối rồi đóng
Frame dài quá giới hạn → FRAME_TOO_LARGE rồi đóng
```

Request ID chỉ chấp nhận các ký tự A-Z, a-z, 0-9, gạch dưới và gạch ngang, tối đa 32 ký tự. Nếu không có ID hợp lệ, server dùng dấu gạch ngang để biểu thị không thể correlate. Error code là chuỗi cố định, không echo input tùy ý.

### 7.1. Pipeline

```text
Inbound:
TCP bytes
  → LineBasedFrameDecoder(max 256)
  → StringDecoder(US_ASCII)
  → ProtocolHandler

Outbound:
ProtocolHandler
  → StringEncoder(US_ASCII)
  → TCP socket
```

`LineBasedFrameDecoder` xác định ranh giới từng request. Nếu line quá dài, framing decoder báo `TooLongFrameException`; server không coi phần còn lại là request hợp lệ. `StringDecoder` biến frame thành String; handler chỉ xử lý request đã có boundary.

### 7.2. Mã server Netty 4.1

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.TooLongFrameException;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.regex.Pattern;

public final class ProtocolErrorServer {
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
                            .addLast("lineFrame",
                                new LineBasedFrameDecoder(
                                    256, true, true))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.US_ASCII))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.US_ASCII))
                            .addLast("protocol",
                                new ProtocolHandler());
                    }
                })
                .bind("127.0.0.1", 9102)
                .sync() // Chỉ chờ ở main thread.
                .channel();

            System.out.println("Listening on 127.0.0.1:9102");
            server.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    static final class ProtocolHandler
            extends SimpleChannelInboundHandler<String> {
        private static final Pattern REQUEST_ID =
            Pattern.compile("[A-Za-z0-9_-]{1,32}");
        private static final int MAX_VIOLATIONS = 3;

        // Handler này chạy trên executor của child Channel.
        private int violations;
        private boolean closing;

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String line) {
            if (closing) {
                return; // Base handler vẫn auto-release message.
            }

            String[] fields = line.split(" ", -1);
            String requestId = fields.length >= 2
                    && REQUEST_ID.matcher(fields[1]).matches()
                ? fields[1]
                : "-";

            if (fields.length != 3
                    || !"REQ".equals(fields[0])
                    || "-".equals(requestId)
                    || fields[2].isEmpty()) {
                rejectMalformed(ctx, requestId);
                return;
            }

            String command = fields[2];

            if ("PING".equals(command)) {
                writeResponse(ctx,
                    "RES " + requestId + " OK PONG\n", false);
            } else if ("CLOSE".equals(command)) {
                writeResponse(ctx,
                    "RES " + requestId + " OK BYE\n", true);
            } else {
                // Cú pháp hợp lệ nhưng command không được hỗ trợ.
                writeResponse(ctx,
                    "RES " + requestId + " ERR UNKNOWN_COMMAND\n",
                    false);
            }
        }

        private void rejectMalformed(
                ChannelHandlerContext ctx, String requestId) {
            violations++;
            boolean close = violations >= MAX_VIOLATIONS;

            writeResponse(ctx,
                "RES " + requestId + " ERR MALFORMED_REQUEST\n",
                close);
        }

        private void writeResponse(
                ChannelHandlerContext ctx,
                String response,
                boolean closeAfterWrite) {
            if (closeAfterWrite) {
                // Đánh dấu ngay để bỏ qua các request đã nằm trong batch.
                closing = true;
            }

            ChannelFuture write = ctx.writeAndFlush(response);
            if (closeAfterWrite) {
                write.addListener(ChannelFutureListener.CLOSE);
            } else {
                write.addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            }
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            if (closing) {
                ctx.close();
                return;
            }

            closing = true;

            if (isFramingFailure(cause)) {
                // Không có request ID đáng tin cậy ở tầng framing.
                ctx.writeAndFlush("RES - ERR FRAME_TOO_LARGE\n")
                    .addListener(ChannelFutureListener.CLOSE);
                return;
            }

            // Không gửi chi tiết exception nội bộ về client.
            System.err.println("Protocol channel failure: "
                + cause.getClass().getSimpleName());
            ctx.close();
        }

        private static boolean isFramingFailure(Throwable cause) {
            for (Throwable current = cause;
                    current != null;
                    current = current.getCause()) {
                if (current instanceof TooLongFrameException
                        || current instanceof CorruptedFrameException) {
                    return true;
                }
            }
            return false;
        }
    }
}
```

### 7.3. Diễn giải quyết định trong server

- `REQ id PING`: cú pháp hợp lệ, trả `OK PONG`, giữ kết nối.
- `REQ id UNKNOWN`: cú pháp hợp lệ nhưng command không hỗ trợ; trả `UNKNOWN_COMMAND`, giữ kết nối.
- `BROKEN`: không có request structure hợp lệ; trả `MALFORMED_REQUEST`. Sau ba lần vi phạm, server đánh dấu `closing` ngay, gửi response cuối rồi đóng.
- Line vượt 256 byte: `LineBasedFrameDecoder` phát `TooLongFrameException`; server gửi lỗi chung không có request ID rồi đóng sau write.
- Exception khác: log loại lỗi nội bộ, đóng Channel và không tiết lộ stack trace cho peer.
- `CLOSE`: gửi `BYE` và đóng sau write.
- Handler kế thừa `SimpleChannelInboundHandler<String>`; String không reference-counted, và handler không giữ payload qua callback.
- `closing` được cập nhật trên executor của Channel nên không cần `synchronized` trong ví dụ. Nếu state được truy cập từ business executor khác, phải serialize về EventLoop hoặc dùng cơ chế đồng bộ phù hợp.

**Giới hạn của ví dụ:** Đây là protocol text nhỏ để thấy rõ policy. Nó chưa có authentication, TLS, multiplexing nhiều request đang chạy, rate limiter toàn hệ thống, metrics hay schema version negotiation. `LineBasedFrameDecoder` giới hạn chiều dài từng line; ứng dụng vẫn cần timeout để chống peer gửi dữ liệu nhỏ giọt.

### 7.4. Java client thử nghiệm

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class ProtocolErrorClient {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9102);
             BufferedReader in = new BufferedReader(
                 new InputStreamReader(
                     socket.getInputStream(), StandardCharsets.US_ASCII));
             BufferedWriter out = new BufferedWriter(
                 new OutputStreamWriter(
                     socket.getOutputStream(), StandardCharsets.US_ASCII))) {

            socket.setSoTimeout(3000);

            send(out, "REQ req-1 PING");
            System.out.println(in.readLine());

            send(out, "REQ req-2 UNKNOWN");
            System.out.println(in.readLine());

            send(out, "REQ req-3 PING");
            System.out.println(in.readLine());

            send(out, "REQ req-4 CLOSE");
            System.out.println(in.readLine());
            // Sau BYE, server đóng kết nối có trật tự.
        }
    }

    private static void send(BufferedWriter out, String line)
            throws Exception {
        out.write(line);
        out.write("\n");
        out.flush();
    }
}
```

Output dự kiến:

```text
RES req-1 OK PONG
RES req-2 ERR UNKNOWN_COMMAND
RES req-3 OK PONG
RES req-4 OK BYE
```

Để thử lỗi cú pháp, mở một kết nối mới và gửi `BROKEN` ba lần. Server trả ba response `MALFORMED_REQUEST`, sau đó đóng. Để thử frame quá dài, gửi một line vượt giới hạn 256 byte và quan sát `FRAME_TOO_LARGE` trước khi EOF nếu write response thành công.

Client ở ví dụ dùng blocking I/O chỉ cho mục đích thử protocol; không sao chép kiểu đọc này vào Netty EventLoop.

## 8. Xử lý lỗi decoder và lỗi nghiệp vụ ở đúng tầng

### 8.1. Framing decoder phát exception

Khi decoder phát lỗi, business handler có thể nhận exception qua `exceptionCaught` nếu handler nằm phía sau decoder trong pipeline. Nếu decoder không còn xác định được ranh giới frame, policy thường là đóng.

Không nên bắt lỗi rồi bỏ qua để decoder tiếp tục với dữ liệu không đáng tin. Với length-prefix, một giá trị length sai có thể làm mọi byte sau đó bị parse lệch.

### 8.2. Semantic validation trả response, không nhất thiết throw exception

Ví dụ request có frame hoàn chỉnh nhưng tham số không hợp lệ:

```java
if (amount <= 0) {
    ctx.writeAndFlush("ERR INVALID_AMOUNT\n");
    return; // Request thất bại, Channel vẫn có thể dùng.
}
```

Không dùng exception cho mọi lỗi người dùng có thể dự đoán. Validation bình thường nên trả kết quả rõ ràng, tránh stack trace và chi phí exception trên đường nóng.

### 8.3. Internal exception cần xử lý khác protocol error

Nếu code nghiệp vụ ném `NullPointerException` hoặc trạng thái nội bộ bất ngờ, không nên trả message chứa `cause.getMessage()` cho client. Có thể tạo `INTERNAL_ERROR` chung nếu request còn ở trạng thái an toàn và protocol hỗ trợ; log chi tiết ở server với request ID. Nếu state của Channel/request không còn xác định, đóng.

Không để exception thoát khỏi handler mà không có chính sách. Cũng không bắt `Throwable` rồi tiếp tục như không có gì; lỗi nghiêm trọng của JVM cần được xử lý theo mức độ và môi trường.

## 9. TLS: lỗi trước và sau khi có application protocol

TLS thêm một tầng trước application framing:

```text
Socket bytes
   ↓
SslHandler: handshake + decrypt/encrypt
   ↓
Length/line frame decoder
   ↓
Application protocol handler
```

### 9.1. Handshake failure

Khi handshake chưa hoàn tất, server chưa có kênh application protocol được xác thực. Một error line plaintext như `ERR AUTH_FAILED` không phù hợp. Hãy xử lý `SslHandshakeCompletionEvent` hoặc handshake Future, ghi nhận lỗi cần thiết và đóng theo TLS policy.

Không tiết lộ chi tiết certificate validation cho peer nếu điều đó tạo thêm thông tin nhạy cảm. Client cần lỗi TLS chuẩn từ TLS stack, không phải application error tự chế.

### 9.2. Application protocol error sau TLS handshake

Sau khi TLS thành công, application handler có thể trả error response qua pipeline. `SslHandler` mã hóa outbound data khi write đi ngược qua pipeline.

Pipeline thường được thêm theo thứ tự inbound:

```java
ch.pipeline()
    .addLast("tls", sslHandler)
    .addLast("frame", new LineBasedFrameDecoder(256, true, true))
    .addLast("decode", new StringDecoder(StandardCharsets.US_ASCII))
    .addLast("encode", new StringEncoder(StandardCharsets.US_ASCII))
    .addLast("protocol", new ProtocolHandler());
```

Inbound đi qua TLS trước rồi tới framing; outbound từ protocol handler đi ngược qua encoder rồi TLS. Nếu TLS/record state hỏng, không cố gửi application response qua một secure channel không còn hợp lệ.

### 9.3. Không nhầm authentication với TLS authentication

TLS certificate authentication và application login/authorization là hai lớp khác nhau. TLS thành công không tự có nghĩa user được phép gọi mọi command. Ngược lại, lỗi application credential sau TLS không nhất thiết cần đóng ngay nếu policy cho phép xác thực lại có giới hạn.

## 10. Overload, timeout và backpressure

Khi server hết capacity, đóng tất cả kết nối ngay có thể gây retry storm. Nhưng giữ kết nối và tiếp tục nhận request vô hạn cũng làm tình trạng nặng hơn.

Một policy overload có thể gồm:

- Giới hạn số request đang xử lý trên mỗi Channel.
- Giới hạn tổng inflight bytes và số task trong bounded executor.
- Khi queue đầy, từ chối request mới bằng `BUSY` nếu frame đã parse an toàn.
- Nếu có thể chờ ngắn, pause inbound bằng `setAutoRead(false)` và bật lại khi có capacity.
- Dùng deadline cho thời gian chờ; không để request giữ memory vô thời hạn.
- Với peer liên tục vượt quota, đóng Channel hoặc áp rate limit.
- Giữ response lỗi nhỏ để không tạo thêm outbound pressure.

### 10.1. isWritable và inbound pause

`channel.isWritable()` phản ánh trạng thái outbound buffer theo watermarks. Nếu server không thể ghi response vì peer đọc chậm, tiếp tục tạo thêm response sẽ làm queue tăng.

`setAutoRead(false)` có thể giảm lượng inbound mới, nhưng cần phối hợp lý do pause. Nếu nhiều handler cùng quản lý auto-read, một handler bật lại quá sớm có thể phá backpressure của handler khác. Nên có một flow-control owner hoặc bộ đếm pause reason rõ ràng.

### 10.2. Error response cũng tiêu tốn tài nguyên

Attacker có thể gửi hàng nghìn request sai cú pháp để khiến server tạo hàng nghìn response lỗi. Vì vậy:

- Giới hạn kích thước response.
- Rate limit error response.
- Tăng violation counter và đóng sau ngưỡng.
- Không echo payload hoặc message dài từ peer.
- Không tạo stack trace cho lỗi đầu vào dự kiến.
- Nếu outbound đã unwritable, ưu tiên đóng hoặc loại bỏ request theo policy thay vì xếp hàng error vô hạn.

### 10.3. Deadline và timeout không giống nhau

Read-idle timeout đo thời gian không có inbound activity; deadline request đo thời gian xử lý một request cụ thể. Client gửi một byte mỗi vài giây có thể tránh idle timeout nhưng vẫn không hoàn tất frame trong deadline. Cần timeout theo giai đoạn hoặc deadline tổng.

Khi timeout, nếu request ID và framing còn rõ, có thể trả `DEADLINE_EXCEEDED` rồi giữ kết nối. Nếu công việc downstream vẫn chạy, phải cancel/cleanup theo contract và bỏ kết quả đến muộn. Không giả định timeout đã rollback tác dụng phụ.

## 11. Nhiều request đang chạy và close policy

Một Channel có thể multiplex nhiều request đồng thời. Khi một request lỗi, không nhất thiết đóng mọi request khác. Nhưng nếu lỗi framing làm stream mất đồng bộ, toàn bộ Channel bị ảnh hưởng.

| Phạm vi lỗi | Request hiện tại | Request khác cùng Channel | Channel |
| --- | --- | --- | --- |
| Validation error | Từ chối | Tiếp tục | Giữ |
| Unknown command | Từ chối | Tiếp tục | Giữ |
| Request timeout | Đánh dấu timeout/cancel | Tiếp tục nếu độc lập | Thường giữ |
| Decoder framing failure | Không thể tin frame | Không thể parse an toàn | Đóng |
| TLS record failure | Không an toàn | Không an toàn | Đóng |
| Connection reset | Không thể gửi | Không thể gửi | Đóng |
| Server overload | Từ chối/pause | Tạm hoãn theo quota | Giữ hoặc đóng theo policy |

### 11.1. Đóng Channel không tự dừng mọi business task

Một tác vụ đang chạy trên business executor có thể tiếp tục sau khi client disconnect. Khi `channelInactive`:

- Đánh dấu session closed.
- Hủy timer và task còn chờ nếu có thể.
- Báo cancellation token cho task đang chạy.
- Giải phóng ByteBuf/reference do session sở hữu khi consumer không còn dùng.
- Bỏ response đến muộn nếu Channel đã đóng.
- Ghi nhận tác dụng phụ nghiệp vụ đã commit nếu cần reconciliation.

Không release buffer đang được worker đọc chỉ vì Channel đóng. Hãy đợi consumer kết thúc theo ownership contract hoặc dùng snapshot độc lập.

### 11.2. Không ghi response sau close

Mọi callback async nên quay về executor của Channel để kiểm tra state trước khi write:

```java
businessFuture.addListener(result ->
    ctx.executor().execute(() -> {
        if (!ctx.channel().isActive() || session.isClosing()) {
            releaseLateResultIfOwned(result);
            return;
        }

        ctx.writeAndFlush(toResponse(result));
    })
);
```

Đây là pseudocode: `businessFuture`, `session`, `releaseLateResultIfOwned` và `toResponse` thuộc ứng dụng. Mục đích là minh họa rằng **late result phải được bỏ và cleanup**, không được tự gửi qua Channel cũ.

## 12. Thứ tự đóng và vòng đời Channel

Một kết nối có thể đi qua các trạng thái:

```mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> CLOSING: QUIT / fatal protocol error
    OPEN --> OPEN: recoverable request error
    OPEN --> CLOSING: write failure / transport error
    CLOSING --> CLOSED: close future completes
    OPEN --> CLOSED: peer disconnect / reset
    CLOSED --> [*]
```

- `OPEN`: nhận và xử lý request theo quota.
- `CLOSING`: không nhận request mới; có thể đang flush response cuối.
- `CLOSED`: giải phóng state gắn với Channel và bỏ kết quả muộn.

Đánh dấu `CLOSING` **trước khi** gửi response cuối để tránh xử lý thêm request đã nằm trong batch inbound. Chỉ một owner của session nên quyết định close. Các handler khác có thể báo yêu cầu đóng nhưng không nên tự tranh chấp thứ tự.

### 12.1. channelInactive là điểm cleanup

Trong handler quản lý session:

```java
@Override
public void channelInactive(ChannelHandlerContext ctx) {
    session.markClosed();
    session.cancelPendingTimers();
    session.requestCancellationOfRunningWork();
    ctx.fireChannelInactive();
}
```

Đoạn này là pseudocode vì `session` là state do ứng dụng định nghĩa. Nếu cleanup phải chạy trên executor khác, hãy chuyển giao có kiểm soát và đảm bảo không giữ reference vô hạn. Không block EventLoop để chờ mọi business task kết thúc.

### 12.2. Half-close và protocol shutdown

TCP có thể có trạng thái half-closed ở tầng socket, nhưng application protocol phải quyết định có hỗ trợ đọc tiếp sau khi ngừng ghi hay không. Nếu không có semantics half-close được định nghĩa, hãy coi disconnect/EOF là kết thúc phiên và cleanup.

Với TLS, graceful shutdown có thêm close-notify. Không tự thay thế TLS close flow bằng cách ghi một dòng application error sau khi TLS state đã hỏng.

## 13. Kiểm thử bằng EmbeddedChannel

`EmbeddedChannel` cho phép kiểm thử logic framing, error response và close policy mà không cần mở socket thật. Cần kiểm tra cả **nội dung response** lẫn **trạng thái Channel**.

### 13.1. Helper đọc outbound ByteBuf

Pipeline ví dụ dùng `StringEncoder`, nên outbound response là ByteBuf:

```java
private static String readResponse(EmbeddedChannel channel) {
    ByteBuf response = channel.readOutbound();
    if (response == null) {
        throw new AssertionError("Missing response");
    }

    try {
        return response.toString(StandardCharsets.US_ASCII);
    } finally {
        response.release();
    }
}
```

Test sở hữu message lấy ra từ `readOutbound()` và phải release nó. Không release thêm lần nữa sau `finishAndReleaseAll()` nếu đã lấy message khỏi queue và giải phóng.

### 13.2. Test lỗi request nhưng giữ kết nối

```java
EmbeddedChannel channel = new EmbeddedChannel(
    new LineBasedFrameDecoder(256, true, true),
    new StringDecoder(StandardCharsets.US_ASCII),
    new StringEncoder(StandardCharsets.US_ASCII),
    new ProtocolErrorServer.ProtocolHandler()
);

try {
    channel.writeInbound(Unpooled.copiedBuffer(
        "REQ req-1 PING\n", StandardCharsets.US_ASCII));
    if (!"RES req-1 OK PONG\n".equals(readResponse(channel))) {
        throw new AssertionError("Wrong PING response");
    }

    channel.writeInbound(Unpooled.copiedBuffer(
        "REQ req-2 UNKNOWN\n", StandardCharsets.US_ASCII));
    if (!"RES req-2 ERR UNKNOWN_COMMAND\n".equals(
            readResponse(channel))) {
        throw new AssertionError("Wrong command error");
    }

    if (!channel.isActive()) {
        throw new AssertionError("Recoverable error closed channel");
    }
} finally {
    channel.finishAndReleaseAll();
}
```

Test chứng minh command không hỗ trợ chỉ làm thất bại request đó; Channel vẫn hoạt động và có thể xử lý request kế tiếp.

### 13.3. Test nhiều vi phạm rồi đóng

```java
channel.writeInbound(Unpooled.copiedBuffer(
    "BROKEN\n", StandardCharsets.US_ASCII));
assertEquals("RES - ERR MALFORMED_REQUEST\n", readResponse(channel));

channel.writeInbound(Unpooled.copiedBuffer(
    "BROKEN\n", StandardCharsets.US_ASCII));
assertEquals("RES - ERR MALFORMED_REQUEST\n", readResponse(channel));

channel.writeInbound(Unpooled.copiedBuffer(
    "BROKEN\n", StandardCharsets.US_ASCII));
assertEquals("RES - ERR MALFORMED_REQUEST\n", readResponse(channel));

channel.runPendingTasks();
if (channel.isOpen()) {
    throw new AssertionError("Channel should close after threshold");
}
```

Đây là đoạn trích cho test framework có `assertEquals`; trong class test thực tế cần khởi tạo Channel như mục trước và giải phóng trong `finally`. `ProtocolHandler` cần được đổi phạm vi truy cập phù hợp nếu test ở package khác.

### 13.4. Test frame quá dài và close-after-write

Tạo pipeline có `LineBasedFrameDecoder(16, true, true)` và handler lỗi tương ứng. Gửi một line dài hơn 16 byte, theo dõi:

1. Decoder phát `TooLongFrameException`.
2. Handler tạo response lỗi chung.
3. Write Future hoàn tất.
4. Close listener đóng Channel.
5. Test đọc outbound buffer, kiểm tra nội dung và release.

Với `EmbeddedChannel`, các callback thường được thực thi khi chạy pending tasks; hãy gọi `runPendingTasks()` khi cần. Không chỉ assert `channel.isOpen()` ngay tại một thời điểm nếu close listener chưa được thực thi trong harness.

### 13.5. Ma trận kiểm thử

| Test | Kết quả mong đợi |
| --- | --- |
| Request hợp lệ | Response OK, Channel mở |
| Unknown command | Error code đúng, Channel mở |
| Malformed request lần đầu | Error response, Channel mở |
| Malformed vượt ngưỡng | Response cuối, Channel đóng |
| Oversized frame | Framing error, close policy được áp dụng |
| Write failure | Channel đóng, không retry vô hạn |
| Client disconnect | Cleanup session và pending resources |
| TLS handshake failure | Không gửi app plaintext error |
| Late business result | Không ghi lên Channel đã đóng |
| Queue full | BUSY/reject/pause theo quota |
| Peer đọc chậm | Outbound queue bị giới hạn, producer được điều tiết |
| Error response chứa input độc hại | Không có newline/control injection hoặc secret echo |

`EmbeddedChannel` kiểm tra handler và decoder logic. Nó không mô phỏng đầy đủ TCP reset, TLS handshake thật, socket buffer, packet loss hay hành vi client process. Các trường hợp đó cần integration test trên socket loopback hoặc môi trường TLS thử nghiệm.

## 14. Quan sát và vận hành

Log và metrics nên giúp xác định **loại lỗi, chính sách đã chọn và kết quả đóng**, không lưu tràn dữ liệu đầu vào.

Metric gợi ý:

- `protocol_errors_total{code=...}`.
- `connections_closed_total{reason=...}`.
- `protocol_violations_per_connection`.
- `frame_too_large_total`.
- `malformed_request_total`.
- `error_response_write_failures_total`.
- `active_connections`.
- `inflight_requests` và `inflight_bytes`.
- `outbound_unwritable_duration`.
- `late_results_dropped_total`.
- `tls_handshake_failures_total`.

Dùng label có cardinality thấp. Không đưa request ID, user ID, IP đầy đủ hoặc payload vào label. Log có thể ghi request ID đã validate trong môi trường phù hợp, nhưng không ghi credential/token hay raw request nhạy cảm.

### 14.1. Phân biệt lỗi do peer và lỗi nội bộ

- Peer gửi frame sai: tăng metric protocol violation, có thể rate-limit.
- Peer đóng socket: thường là disconnect bình thường, không nhất thiết log ERROR.
- Write thất bại vì peer đã đóng: ghi nhận transport failure, không lặp write.
- Internal exception: log stack trace trong hệ thống nội bộ có kiểm soát, trả error code chung nếu còn an toàn.
- Overload: ghi queue depth/reject reason, tránh log một dòng cho mỗi request bị từ chối nếu traffic rất lớn.

### 14.2. Không biến exceptionCaught thành một bộ xử lý mọi thứ

`exceptionCaught` là điểm xử lý exception lan truyền qua pipeline, không phải nơi thích hợp để thực hiện mọi validation nghiệp vụ. Các lỗi tham số có thể dự đoán nên trả response trong handler nghiệp vụ. `exceptionCaught` tập trung vào lỗi bất thường/decoder/transport và áp dụng close policy tương ứng.

Nếu một handler đã xử lý exception, không tiếp tục `fireExceptionCaught` trừ khi muốn chuyển trách nhiệm cho handler sau. Nếu không có handler nào xử lý, exception có thể tới pipeline tail và được log bởi framework.

## 15. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Đóng Channel cho mọi request sai | Client mất phiên vì lỗi có thể phục hồi | Phân biệt request error và framing/session error |
| Giữ Channel sau lỗi length không đồng bộ | Parse sai các frame sau | Đóng khi không xác định được boundary |
| Gọi close ngay sau write | Error response có thể chưa được gửi | Gắn `ChannelFutureListener.CLOSE` |
| Dùng `sync()` trong handler để chờ write | Block EventLoop | Dùng Future listener |
| Echo raw input trong error | Injection, log/response lớn, rò rỉ dữ liệu | Chỉ trả code cố định và ID đã validate |
| Trả stack trace cho client | Lộ nội bộ | Log server-side, response chung |
| Không giới hạn số lần vi phạm | Brute force/abuse trên kết nối lâu sống | Strike counter/rate limit |
| Coi BUSY là retry vô hạn | Retry storm | Backoff, jitter, idempotency |
| Đóng Channel nhưng không cleanup task | Task/buffer vẫn giữ memory | channelInactive, cancellation và late-result cleanup |
| Release ByteBuf đang được worker dùng | Use-after-release | Chờ consumer hoàn tất hoặc dùng snapshot |
| Coi write Future success là peer đã xử lý | Sai trạng thái nghiệp vụ | ACK/application confirmation khi cần |
| Gửi app error khi TLS handshake chưa xong | Sai tầng/giao thức, có thể lộ thông tin | Để TLS layer xử lý và đóng |
| Pause autoRead nhưng không resume | Kết nối treo | Một flow-control owner quản lý pause reasons |
| Log nguyên cause message từ dữ liệu không tin cậy | Log injection hoặc lộ payload | Log loại lỗi và metadata đã làm sạch |

## 16. Bài tập thực hành

**Bài 1 — Phân loại lỗi.** Với từng tình huống: unknown command, frame quá dài, sai tham số, token hết hạn, queue đầy, TLS handshake failure và socket reset, hãy chọn response, giữ/đóng và giải thích.

**Bài 2 — Error envelope.** Thiết kế schema lỗi có request ID, code, retryable và retry-after. Nêu trường nào bắt buộc, trường nào chỉ có ở BUSY, và thông tin nào tuyệt đối không trả về client.

**Bài 3 — Close-after-write.** Viết handler gửi FRAME_TOO_LARGE rồi đóng bằng `ChannelFutureListener.CLOSE`. So sánh với gọi `ctx.close()` ngay sau `writeAndFlush()`.

**Bài 4 — Violation threshold.** Thêm strike counter cho malformed requests. Test lỗi thứ nhất và thứ hai giữ Channel, lỗi thứ ba trả response cuối rồi đóng. Xác minh request đã nằm trong inbound batch không được xử lý sau khi handler vào trạng thái closing.

**Bài 5 — Oversized frame.** Dùng `LineBasedFrameDecoder` hoặc `LengthFieldBasedFrameDecoder` với max nhỏ. Kiểm tra `TooLongFrameException`, response tổng quát và close policy. Thử cả `failFast=true` và `false`.

**Bài 6 — TLS.** Đưa `SslHandler` vào pipeline trước framing decoder. Mô phỏng handshake failure và application protocol error sau handshake. Giải thích vì sao hai trường hợp có response policy khác nhau.

**Bài 7 — Overload.** Dùng bounded executor với queue nhỏ. Khi reject task, trả BUSY hoặc pause inbound theo quota. Đảm bảo không xếp thêm error response vô hạn khi peer không đọc.

**Bài 8 — Late result.** Bắt đầu business task, đóng Channel trước khi task hoàn tất. Xác minh callback không gửi response lên Channel cũ và mọi buffer/reference được cleanup sau consumer thật sự kết thúc.

**Bài 9 — Idempotency.** Mô phỏng request ghi dữ liệu đã commit nhưng response bị mất. Thiết kế request ID/idempotency key để client retry mà không tạo tác dụng phụ trùng.

**Bài 10 — EmbeddedChannel.** Viết test cho OK, UNKNOWN_COMMAND, MALFORMED_REQUEST, threshold close, oversized frame và write failure. Giải phóng mọi outbound ByteBuf đã lấy ra.

**Bài 11 — Error leakage.** Cố ý tạo exception có message chứa path/SQL/token giả lập. Xác minh client chỉ nhận INTERNAL_ERROR, còn log nội bộ có correlation ID và không làm lộ secret.

**Bài 12 — Protocol state machine.** Vẽ state machine OPEN → CLOSING → CLOSED. Xác định ai được phép chuyển state, xử lý request mới trong CLOSING và dọn request đang chạy ở channelInactive.

### Câu hỏi tự kiểm tra

1. Vì sao một request sai tham số thường không cần đóng TCP connection?
2. Khi nào lỗi framing khiến server không thể tiếp tục parse stream?
3. Khác biệt giữa error response rồi giữ và error response rồi đóng là gì?
4. Tại sao phải dùng ChannelFutureListener.CLOSE sau write?
5. Write Future thành công có chứng minh peer application đã xử lý response không?
6. Vì sao không nên gửi stack trace hoặc raw request trong error response?
7. UNKNOWN_COMMAND và MALFORMED_REQUEST khác nhau như thế nào?
8. Khi nào nên tăng violation counter và đóng sau nhiều lỗi?
9. Vì sao TLS handshake failure không nên trả application error plaintext?
10. maxFrameLength có thay thế rate limit và deadline không?
11. Khi queue đầy, vì sao BUSY cần đi cùng backoff và idempotency?
12. Channel đóng có tự dừng business task đang chạy không?
13. Khi nào cần bỏ late result thay vì write response?
14. exceptionCaught nên xử lý loại lỗi nào, và validation nghiệp vụ nên nằm ở đâu?
15. EmbeddedChannel không mô phỏng đầy đủ những điều kiện transport nào?

**Kết luận:** Phản hồi lỗi và đóng kết nối là hai quyết định riêng. Khi frame và session vẫn đồng bộ, hãy ưu tiên từ chối request cụ thể bằng error code ổn định và tiếp tục phiên nếu policy cho phép. Khi framing, TLS hoặc trạng thái Channel không còn đáng tin, hãy dừng xử lý và đóng có trật tự; nếu cần gửi lỗi cuối, đợi write Future hoàn tất rồi mới close. Một giao thức vận hành tốt còn phải giới hạn lỗi lặp lại, bảo vệ thông tin nội bộ, kiểm soát overload, quản lý request đang chạy và dọn tài nguyên khi Channel kết thúc.

## Tài liệu tham khảo

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — ChannelHandler](https://netty.io/4.1/api/io/netty/channel/ChannelHandler.html)
- [Netty 4.1 API — ChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandler.html)
- [Netty 4.1 API — ChannelFuture](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html)
- [Netty 4.1 API — ChannelFutureListener](https://netty.io/4.1/api/io/netty/channel/ChannelFutureListener.html)
- [Netty 4.1 API — LineBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LineBasedFrameDecoder.html)
- [Netty 4.1 API — TooLongFrameException](https://netty.io/4.1/api/io/netty/handler/codec/TooLongFrameException.html)
- [Netty 4.1 API — SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
