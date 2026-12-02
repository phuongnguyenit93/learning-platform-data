# LoggingHandler và giới hạn khi ghi payload trong Netty

## 1. Bài toán: quan sát luồng mạng mà không làm lộ dữ liệu

Trong dịch vụ mạng bất đồng bộ xây dựng bằng **Netty**, một lỗi thường khó chẩn đoán chỉ bằng log nghiệp vụ: kết nối TCP đã mở nhưng server không nhận được frame hoàn chỉnh; client báo đã gửi nhưng server không phản hồi; hoặc phản hồi đã được ghi vào `Channel` nhưng socket đóng ngay sau đó. `LoggingHandler` giúp nhìn thấy các **sự kiện I/O đi qua một vị trí trong `ChannelPipeline`** để xác định dữ liệu đã đi tới đâu.

Tuy nhiên, dữ liệu mạng có thể chứa mã truy cập, cookie, số điện thoại, thông tin tài khoản, dữ liệu cá nhân và khóa bí mật. Ghi toàn bộ payload có thể biến hệ thống log thành một bản sao dữ liệu nhạy cảm, làm tăng chi phí, giảm hiệu năng `EventLoop` và khiến việc điều tra sự cố khó hơn vì quá nhiều dòng log.

Mục tiêu của bài học:

- Hiểu `LoggingHandler` quan sát những gì, phân biệt log sự kiện với log payload.
- Gắn handler đúng vị trí trong pipeline để trả lời câu hỏi chẩn đoán cụ thể.
- Dùng `LogLevel` và `ByteBufFormat` có chủ đích; nhận diện giới hạn của `SIMPLE`.
- Thiết kế logging tối thiểu dữ liệu, bảo toàn luồng sự kiện và ownership của `ByteBuf`.
- Đưa log vào bức tranh quan sát hệ thống cùng metrics, tracing và kiểm soát backpressure.

**Phạm vi:** Netty 4.1.x, các khái niệm áp dụng tương tự cho nhiều bản Netty hiện đại. Ví dụ sử dụng Java và pipeline `ChannelInboundHandler`/`ChannelOutboundHandler`.

## 2. `LoggingHandler` thực sự làm gì?

`io.netty.handler.logging.LoggingHandler` kế thừa `ChannelDuplexHandler`. Nó có thể quan sát các sự kiện **inbound** và **outbound** đi qua `ChannelHandlerContext` nơi được đặt, rồi chuyển tiếp chúng theo cơ chế pipeline thông thường.

Một số sự kiện thường gặp:

| Sự kiện log | Hướng/ý nghĩa | Câu hỏi hỗ trợ trả lời |
| --- | --- | --- |
| `REGISTERED`, `ACTIVE`, `INACTIVE`, `UNREGISTERED` | Vòng đời channel | Kết nối đã hoạt động/chấm dứt lúc nào? |
| `READ` | Inbound `channelRead` với một `msg` | Có object nào đi đến vị trí handler này? |
| `READ COMPLETE` | Kết thúc một đợt đọc inbound | Một lượt đọc đã hoàn tất chưa? |
| `WRITE` và `FLUSH` | Outbound `write`/`flush` | Có yêu cầu ghi và đẩy dữ liệu qua vị trí handler này? |
| `CONNECT`, `BIND`, `CLOSE`, `DISCONNECT` | Thao tác outbound | Kết nối hoặc thao tác điều khiển diễn ra ra sao? |
| `EXCEPTION` | Ngoại lệ chạy qua handler | Tầng nào báo lỗi, lỗi xuất hiện vào thời điểm nào? |
| `USER_EVENT`, `WRITABILITY CHANGED` | Event người dùng / trạng thái có thể ghi | Có tín hiệu timeout, handshake hoặc backpressure nào xuất hiện? |

Tên và cách trình bày chính xác tùy phiên bản Netty và đối tượng log. Một dòng `WRITE` chỉ chứng minh ứng dụng đã **gửi yêu cầu ghi qua handler**; nó **không chứng minh** bytes đã đến máy đối tác hay được ứng dụng đối tác xử lý. Muốn biết kết quả ghi, cần theo dõi `ChannelFuture`/`ChannelPromise`; muốn biết kết quả nghiệp vụ, cần phản hồi hoặc ACK ở tầng giao thức phù hợp.

`LoggingHandler` không tự tạo trace phân tán, không đếm request nghiệp vụ, không tái dựng thông điệp TCP hoàn chỉnh và không thay thế metrics.

### 2.1. Hai chế độ ghi `ByteBuf`

Netty cung cấp `io.netty.handler.logging.ByteBufFormat`:

| Chế độ | Nội dung đối với `ByteBuf` / `ByteBufHolder` | Khuyến nghị |
| --- | --- | --- |
| `HEX_DUMP` | Thông tin buffer và bảng biểu diễn bytes dạng hexadecimal/ASCII | Chỉ dùng tạm trong môi trường cách ly, với dữ liệu thử nghiệm đã kiểm soát |
| `SIMPLE` | Thông tin ngắn gọn về buffer, **không** dump nội dung bytes | Lựa chọn phù hợp hơn để chẩn đoán lưu lượng |

**Điểm dễ bỏ sót:** `LoggingHandler` mặc định bật **hex dump** đối với `ByteBuf`. Ví dụ `new LoggingHandler()` hoặc `new LoggingHandler(LogLevel.DEBUG)` không tự động giới hạn payload. Khi muốn giảm rủi ro, chỉ rõ `ByteBufFormat.SIMPLE`.

`SIMPLE` **không đồng nghĩa với bảo đảm không lộ dữ liệu**: đối tượng không phải `ByteBuf`/`ByteBufHolder` có thể được định dạng thông qua `toString()`; ví dụ một object HTTP có thể chứa đường dẫn, query string hay headers. Ngoại lệ cũng có thể mang thông tin nhạy cảm trong thông điệp lỗi. Vì vậy cần biết handler đang gặp **loại message nào** tại vị trí được gắn.

## 3. Gắn `LoggingHandler` và cấu hình mức log

Ví dụ thêm log sự kiện và kích thước buffer vào pipeline của một `SocketChannel`:

~~~java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.logging.ByteBufFormat;
import io.netty.handler.logging.LogLevel;
import io.netty.handler.logging.LoggingHandler;

public final class DebugPipeline extends ChannelInitializer<SocketChannel> {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(
            "wire-observe",
            new LoggingHandler(
                "netty.wire",          // Tên logger để cấu hình riêng
                LogLevel.DEBUG,
                ByteBufFormat.SIMPLE // Không hex dump ByteBuf
            )
        );

        // Bổ sung frame decoder, codec và business handler của ứng dụng ở đây.
    }
}
~~~

Cần cho phép mức `DEBUG` đối với logger tên `netty.wire` ở logging backend thực tế. `LogLevel.DEBUG` là mức được handler phát ra; nếu cấu hình ghi log của ứng dụng chỉ nhận `INFO` trở lên, các dòng debug sẽ bị lọc. Netty dùng cơ chế `InternalLogger` để tích hợp với logging backend có trên classpath, nên cách đặt cấu hình phụ thuộc hệ thống logging đang sử dụng.

Có thể triển khai cấu hình an toàn hơn bằng **feature flag vận hành**: chỉ thêm `LoggingHandler` ở môi trường điều tra đã kiểm soát, giới hạn thời gian bật, tắt ngay khi thu thập đủ bằng chứng. Hạ log level tại backend giúp bớt dòng log nhưng handler vẫn nằm trong pipeline; tháo handler khi không cần sẽ tránh cả overhead chuyển qua thêm một handler.

`LoggingHandler` được đánh dấu `@Sharable`, nên có thể tái sử dụng một instance ở nhiều pipeline. Điều này không đồng nghĩa mọi handler tự viết cũng chia sẻ an toàn.

### 3.1. Đọc log đúng ngữ nghĩa

Ví dụ **minh họa**, không phải cam kết format ký tự chính xác:

~~~text
DEBUG netty.wire - [id: 0xabc123] ACTIVE
DEBUG netty.wire - [id: 0xabc123] READ: 48B
DEBUG netty.wire - [id: 0xabc123] READ COMPLETE
DEBUG netty.wire - [id: 0xabc123] WRITE: 20B
DEBUG netty.wire - [id: 0xabc123] FLUSH
~~~

Có thể suy ra:

1. Channel đã active.
2. Một message có buffer 48 bytes đi qua điểm quan sát theo chiều inbound.
3. Có một message outbound 20 bytes đi qua điểm quan sát và một lệnh flush.

Chưa thể kết luận 48 bytes là **một request hoàn chỉnh**, vì TCP là luồng bytes; việc ghép thành frame do decoder hoặc protocol xử lý. Cũng không thể kết luận 20 bytes đã được client nhận.

## 4. Vị trí handler quyết định ta nhìn thấy gì

Trong Netty, inbound thông thường truyền từ **đầu pipeline sang cuối pipeline**; outbound `write` truyền theo **chiều ngược lại**, bắt đầu từ vị trí phát lệnh outbound. Điều này khiến vị trí `LoggingHandler` ảnh hưởng trực tiếp đến dạng dữ liệu.

### 4.1. Trước và sau bộ giải mã frame

Xét pipeline:

~~~text
Socket -> LoggingHandler A -> LengthFieldBasedFrameDecoder
       -> LoggingHandler B -> BusinessHandler
~~~

- **A** nhìn thấy các `ByteBuf` nhận từ transport: một lần đọc có thể chứa nửa frame, một frame hoặc nhiều frame.
- **B** nhìn thấy các frame đã được decoder tách, nếu decoder tạo ra một message cho mỗi frame.
- Handler nằm sau object decoder (JSON/Protobuf/HTTP...) có thể gặp object nghiệp vụ với `toString()` để lộ trường dữ liệu.

Dùng A khi phân tích framing, độ dài message đến socket hoặc lỗi nửa gói. Dùng B khi xác định frame decoder đã phát ra message hay chưa. Không cần bật cả hai ở mọi channel vì cùng một lưu lượng sẽ được ghi nhiều lần.

### 4.2. Trước và sau TLS (`SslHandler`)

Thứ tự inbound:

~~~text
TCP socket -> [A] LoggingHandler -> SslHandler
           -> [B] LoggingHandler -> decoder -> business
~~~

| Vị trí | Inbound | Outbound |
| --- | --- | --- |
| A: phía socket của `SslHandler` | Thường thấy bytes TLS đã mã hóa | Thường thấy bytes sau khi mã hóa |
| B: phía ứng dụng của `SslHandler` | Có thể thấy dữ liệu ứng dụng đã giải mã | Có thể thấy dữ liệu ứng dụng trước khi mã hóa |

B nguy hiểm nếu bật `HEX_DUMP` vì nội dung truyền qua TLS được nhìn thấy ở dạng plaintext. Mặc dù A chủ yếu thấy ciphertext, metadata sự kiện, thông điệp exception và những handler khác vẫn cần được rà soát. Đừng coi việc có TLS là lý do hợp lệ để dump payload ở phía ứng dụng.

Vị trí của A/B chỉ có ý nghĩa khi luồng outbound thực sự đi qua các handler đó; lời gọi `ctx.write(...)` bắt đầu từ context hiện tại, còn `channel.write(...)` bắt đầu từ cuối pipeline.

## 5. Giới hạn và rủi ro khi ghi payload

### 5.1. Lộ dữ liệu nhạy cảm

Payload/headers có thể chứa `Authorization`, bearer token, session cookie, mật khẩu, mã OTP, thông tin người dùng, nội dung chat và dữ liệu nhị phân chứa secret. Khi ghi vào stdout hoặc hệ thống tập trung, dữ liệu có thể tiếp tục xuất hiện ở:

- hệ thống thu thập log, kho lưu trữ và bản sao dự phòng;
- dashboard, công cụ tìm kiếm, cảnh báo hoặc ticket được chép lại;
- máy tính của người có quyền xem log.

Che bớt chuỗi sau khi đã dump đầy đủ có thể bỏ sót encoding, split-frame hoặc payload nén/mã hóa. Biện pháp đáng tin hơn là **không tạo bản dump** khi không thật sự cần. Khi cần logging ở tầng ứng dụng, chọn các trường nghiệp vụ được cho phép theo nguyên tắc allowlist và che giấu giá trị có rủi ro ngay trước khi phát log.

### 5.2. Chi phí CPU, heap, I/O và `EventLoop`

Một `ByteBuf` vài KiB có thể biến thành nhiều dòng hex/ASCII. Ở lưu lượng lớn, hệ quả là:

- Tốn CPU để duyệt từng byte và dựng chuỗi log; phát sinh cấp phát object và áp lực GC.
- Tăng dung lượng đĩa, băng thông chuyển log và chi phí ingest/retention.
- Nếu logger hoặc appender ghi đồng bộ/chờ tài nguyên, callback trên `EventLoop` có thể bị kéo dài; các channel khác dùng chung loop cũng bị ảnh hưởng.
- Log liên tục có thể che mất log lỗi quan trọng, làm quá tải hệ thống quan sát.

Appender bất đồng bộ giúp giảm rủi ro chặn luồng, nhưng vẫn phải giới hạn lưu lượng, hàng đợi và chính sách khi hàng đợi đầy; nó không xóa chi phí tạo chuỗi hay rủi ro lộ dữ liệu.

### 5.3. Log có thể gây hiểu nhầm

- Một `READ` không tương ứng 1 TCP packet hay 1 request.
- `WRITE` không đồng nghĩa ghi xuống socket thành công hoặc phía xa đã xác nhận.
- `READ COMPLETE` là kết thúc một chu kỳ đọc tại điểm quan sát, không phải kết thúc body nghiệp vụ.
- Buffer được đóng gói/nén/mã hóa có thể không đọc được bằng hex dump.
- `toString()` của object có thể quá dài, thay đổi theo phiên bản hoặc mang dữ liệu nhạy cảm.
- Chuỗi do đầu vào bên ngoài kiểm soát có thể chứa dấu xuống dòng/ký tự điều khiển, gây nhiễu phân tích log nếu nối thẳng vào thông điệp.

**Quy tắc vận hành:** chỉ bật thông tin tối thiểu đủ để trả lời một giả thuyết điều tra đã xác định, ở phạm vi và thời gian hữu hạn.

## 6. Khi cần log có kiểm soát: chỉ ghi kích thước và chiều

Nếu yêu cầu là quan sát số bytes đi qua pipeline, có thể dùng handler tự viết và **không chuyển message thành chuỗi**. Ví dụ sau ghi độ dài của `ByteBuf` hoặc `ByteBufHolder`; các kiểu khác được bỏ qua. Nó không đọc bytes của payload, không thay đổi `readerIndex`, không retain/release và không lấy ownership message.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufHolder;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPromise;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class SizeOnlyTrafficHandler extends ChannelDuplexHandler {
    private static final Logger LOG =
            LoggerFactory.getLogger(SizeOnlyTrafficHandler.class);

    private static int sizeOf(Object msg) {
        if (msg instanceof ByteBuf) {
            return ((ByteBuf) msg).readableBytes();
        }
        if (msg instanceof ByteBufHolder) {
            return ((ByteBufHolder) msg).content().readableBytes();
        }
        return -1; // Không cố gọi toString() cho object khác
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg)
            throws Exception {
        int bytes = sizeOf(msg);
        if (bytes >= 0 && LOG.isDebugEnabled()) {
            LOG.debug("netty_event=read channel={} bytes={}",
                    ctx.channel().id().asShortText(), bytes);
        }
        ctx.fireChannelRead(msg); // Chuyển tiếp, không release
    }

    @Override
    public void write(ChannelHandlerContext ctx, Object msg,
                      ChannelPromise promise) throws Exception {
        int bytes = sizeOf(msg);
        if (bytes >= 0 && LOG.isDebugEnabled()) {
            LOG.debug("netty_event=write channel={} bytes={}",
                    ctx.channel().id().asShortText(), bytes);
        }
        ctx.write(msg, promise); // Giữ nguyên promise và ownership
    }
}
~~~

**Điểm cần hiểu trong ví dụ:**

1. `ByteBufHolder` bao gồm các kiểu message bọc buffer, chẳng hạn `HttpContent`. Ví dụ chỉ log số bytes nội dung, không log HTTP headers, body hay `toString()`.
2. Đếm `readableBytes()` ở **vị trí handler** là đếm message đi qua đó; trước/sau giải mã hoặc mã hóa sẽ cho số bytes khác nhau.
3. Callback `channelRead` và `write` phải tiếp tục `ctx.fireChannelRead(msg)` và `ctx.write(msg, promise)`; bỏ một trong hai có thể làm đứt luồng xử lý. Ví dụ không tự release vì ownership được chuyển tiếp theo pipeline.
4. Handler tự viết này không có `@Sharable`; tạo một instance cho mỗi pipeline khi sử dụng.
5. Ví dụ vẫn ghi **một dòng cho mỗi message** được chọn. Ở production nên thay bằng metrics tổng hợp, sampling có giới hạn hoặc kích hoạt tạm thời theo channel/đợt điều tra để tránh tạo quá nhiều log.
6. Logger ứng dụng trong ví dụ là SLF4J; cần có dependency và backend tương ứng trong dự án nếu triển khai thực tế.

Nếu chỉ cần độ dài và trạng thái sự kiện thông dụng, `LoggingHandler` với `SIMPLE` có thể đủ cho debug. Handler custom phù hợp hơn khi cần **giới hạn loại thông tin được phép ghi** và bảo đảm không gọi `toString()` trên message nghiệp vụ.

## 7. Chọn công cụ quan sát theo câu hỏi cần trả lời

| Nhu cầu | Công cụ phù hợp | Điểm cần tránh |
| --- | --- | --- |
| Xác định channel active/inactive, có event read/write | `LoggingHandler` `SIMPLE` bật có điều kiện | Bật debug toàn hệ thống lâu dài |
| Đo lưu lượng inbound/outbound, kích thước frame, tần suất lỗi | Counter, histogram, metrics theo vị trí pipeline | Ghi từng buffer vào log tập trung |
| Theo dõi thời gian hoàn thành request nghiệp vụ | Request ID, tracing, timer ở codec/business layer | Dùng `WRITE` làm bằng chứng request thành công |
| Xác định vì sao một frame bị lỗi | Log frame length, codec exception, test dữ liệu giả lập | Dump payload khách hàng thật |
| Điều tra lỗi giao thức nhị phân đặc biệt | `HEX_DUMP` với fixture giả, môi trường cô lập, thời hạn rõ | Sao chép secret và payload production vào ticket |
| Điều tra slow consumer và backpressure | `channelWritabilityChanged`, `isWritable()`, pending outbound bytes, hàng đợi | Chỉ dựa vào số dòng `WRITE` |

Đối với **metrics**, tránh dùng channel ID hay user ID làm label có cardinality cao. Dùng các nhãn ổn định như tên dịch vụ, loại message, chiều truyền và nhóm lỗi. Đối với **tracing**, liên kết trace ID với request ở tầng giao thức đã decode; TCP message có thể bị chia/ghép trước khi tạo request.

## 8. Quy trình điều tra thực tế: server nhận dữ liệu nhưng không phản hồi

Giả sử server dùng length-field framing (4 bytes độ dài đầu khung) và codec nghiệp vụ. Client gửi một request nhưng timeout.

**Bước 1 — Nêu giả thuyết.** Có thể bytes chưa đến socket; frame chưa hoàn chỉnh; decoder lỗi; business handler không xử lý; hoặc response không được flush.

**Bước 2 — Đặt điểm quan sát có mục tiêu.** Gắn logger `SIMPLE` trước frame decoder và một điểm sau decoder trong môi trường thử nghiệm. Đặt tên logger khác nhau để biết vị trí. Với lưu lượng thật, giới hạn channel/thời gian điều tra và dùng metrics khi có thể.

**Bước 3 — Diễn giải kết quả.**

| Quan sát | Hướng kiểm tra tiếp |
| --- | --- |
| Không có `READ` trước decoder | Kết nối, client, firewall, TLS handshake, thời điểm gửi |
| Có `READ` trước decoder, chưa thấy frame sau decoder | Length field, endian, max frame length, dữ liệu chưa đủ, lỗi decoder |
| Có frame sau decoder, không có xử lý nghiệp vụ | Pipeline ordering, handler exception, routing, `autoRead` hoặc trạng thái channel |
| Business đã tạo response, không có `WRITE` ở điểm mong đợi | Đường gọi outbound `ctx.write`, vị trí context, promise |
| Có `WRITE`/`FLUSH` nhưng client vẫn timeout | Kiểm tra `ChannelPromise`, trạng thái socket, TLS, network và parser phía client |

**Bước 4 — Kiểm tra bằng chứng độc lập.** Đối chiếu request ID/trace ID, thời gian xử lý, số frame lỗi, kết quả future của lệnh ghi và metrics lưu lượng. Không suy đoán “đã gửi thành công” chỉ từ `WRITE`.

**Bước 5 — Thu hẹp và tắt debug.** Sau khi xác định nguyên nhân, bỏ handler hoặc tắt feature flag và xác minh lượng log trở lại bình thường.

## 9. Nguyên tắc triển khai an toàn

Trước khi bật log trên một dịch vụ Netty phục vụ dữ liệu thật, cần trả lời:

- **Mục tiêu:** đang kiểm chứng sự kiện nào và cần log trong bao lâu?
- **Vị trí:** handler nằm trước hay sau `SslHandler`, frame decoder, HTTP codec và decoder nghiệp vụ?
- **Kiểu message:** sẽ thấy `ByteBuf`, `ByteBufHolder` hay object có `toString()` chứa dữ liệu?
- **Nội dung:** đã chọn `SIMPLE` hoặc allowlist metadata đủ dùng chưa? Có thực sự cần payload không?
- **Phạm vi:** có giới hạn môi trường, instance, channel, mức log và số lượng sự kiện không?
- **Hiệu năng:** có theo dõi độ trễ EventLoop, GC, hàng đợi logger, số dòng log/giây không?
- **Vòng đời:** ai được bật/tắt, ai được xem log, log lưu bao lâu và xử lý thế nào nếu lỡ ghi dữ liệu nhạy cảm?

Đừng dựa vào mask bằng regex trên bản dump hex: secret có thể xuất hiện ở nhiều encoding, bị chia thành nhiều `ByteBuf` hoặc được nén. Cách giảm rủi ro hiệu quả nhất là chọn **metadata được phép**, bỏ payload ngay từ nguồn log.

## 10. Thực hành tự kiểm tra

### Bài tập 1 — Thấy bytes, chưa thấy frame

Viết một client gửi frame gồm length prefix 4 bytes và payload 12 bytes, nhưng chia thành hai lần ghi. Gắn `LoggingHandler(SIMPLE)` trước `LengthFieldBasedFrameDecoder` và thêm điểm quan sát sau decoder. Ghi lại số lần `READ` ở từng vị trí; thay đổi cách chia bytes và giải thích vì sao số lần có thể khác nhau. Không dùng dữ liệu thật.

### Bài tập 2 — Kiểm tra hai chế độ

Với payload giả lập như `TEST_FRAME_123` trong môi trường local, so sánh kết quả `SIMPLE` và `HEX_DUMP`. Kiểm tra rằng hex dump có thể tái hiện bytes, trong khi SIMPLE không đưa nội dung `ByteBuf` vào log. Sau đó chuyển qua object tùy biến có `toString()` trả về chuỗi thử nghiệm; giải thích tại sao `SIMPLE` chưa đủ cho mọi loại message.

### Bài tập 3 — Kiểm tra truyền tiếp và ownership

Thêm `SizeOnlyTrafficHandler` vào pipeline kiểm thử. Xác nhận handler phía sau vẫn nhận đúng message inbound và lệnh outbound vẫn có `ChannelPromise` hoàn tất theo kết quả thực tế; `readerIndex` của `ByteBuf` và reference count không bị thay đổi chỉ vì log kích thước. Tắt `DEBUG` và xác nhận không còn dòng traffic debug.

## 11. Ghi nhớ

- `LoggingHandler` giúp chẩn đoán event I/O **tại một điểm trong pipeline**, không xác nhận giao dịch mạng hay giao dịch nghiệp vụ thành công.
- Mặc định Netty bật hex dump cho `ByteBuf`. Hãy chỉ rõ `ByteBufFormat.SIMPLE` khi cần hạn chế ghi bytes.
- `SIMPLE` vẫn có thể lộ thông tin qua `toString()` của object khác và nội dung lỗi; không xem nó là bộ lọc bí mật.
- Thứ tự với `SslHandler` và decoder quyết định ghi ciphertext, plaintext, frame hay object.
- Mặc định ưu tiên metrics, tracing và log metadata có chọn lọc; chỉ dùng payload giả lập để debug sâu, trong phạm vi kiểm soát.

## Tài liệu tham khảo

- Netty 4.1 Javadoc — `LoggingHandler`: https://netty.io/4.1/api/io/netty/handler/logging/LoggingHandler.html
- Netty 4.1 Javadoc — `ByteBufFormat`: https://netty.io/4.1/api/io/netty/handler/logging/ByteBufFormat.html
- Netty 4.1 Javadoc — `ChannelPipeline`: https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html
