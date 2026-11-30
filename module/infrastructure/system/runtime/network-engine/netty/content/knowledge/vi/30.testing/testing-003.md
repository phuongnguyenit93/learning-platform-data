# Ghi outbound và kiểm tra byte được mã hóa

## 1. Vì sao phải kiểm tra byte trên dây?

Trong Netty, ứng dụng thường ghi một đối tượng có ý nghĩa nghiệp vụ như `String`, command hoặc DTO:

```java
ctx.writeAndFlush("PING");
```

Đối tượng `String` chưa phải dữ liệu mà TCP socket gửi đi. Các outbound handler trong `ChannelPipeline` có thể chuyển nó thành `ByteBuf`, thêm header độ dài, mã hóa cấu trúc giao thức, rồi chuyển dữ liệu xuống transport. Một sai lệch nhỏ trong thứ tự encoder, charset, length field hoặc vị trí gọi write có thể khiến client và server không hiểu cùng một thông điệp dù log nghiệp vụ trông hoàn toàn đúng.

Vì vậy, kiểm thử outbound cần xác nhận **byte thực sự được tạo ra bởi pipeline**. Với một giao thức có frame 4 byte độ dài big-endian, yêu cầu `PING` phải được mã hóa thành:

```text
00 00 00 04 50 49 4E 47
| length  |  P  I  N  G
```

Phần `00 00 00 04` là độ dài payload 4 byte; `50 49 4E 47` là ASCII/UTF-8 của `PING`. Kiểm tra đối tượng trước encoder chỉ xác nhận nội dung ứng dụng. Kiểm tra `ByteBuf` sau encoder mới xác nhận wire format ở tầng codec.

Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, bài học này giúp bạn hiểu outbound traversal, tổ chức encoder trong pipeline, kiểm tra byte bằng `EmbeddedChannel`, quản lý reference count khi đọc kết quả và phân biệt encoding của giao thức với mã hóa mật mã TLS.

## 2. Outbound event đi qua pipeline theo chiều ngược

Inbound event đi từ đầu pipeline về cuối; outbound operation như `write`, `flush`, `bind`, `connect` và `close` đi theo chiều ngược lại, từ cuối về đầu. Vì thế, thứ tự thêm handler có ảnh hưởng trực tiếp đến cách chuyển đổi kiểu dữ liệu.

Ví dụ pipeline:

```java
ChannelPipeline p = ch.pipeline();
p.addLast("lengthPrepender", new LengthFieldPrepender(4));
p.addLast("stringEncoder", new StringEncoder(StandardCharsets.UTF_8));
p.addLast("business", new BusinessHandler());
```

Khi `BusinessHandler` gọi `ctx.writeAndFlush("PING")`, outbound operation đi từ context của business handler về phía đầu pipeline:

1. `StringEncoder` nhận `String` và chuyển thành `ByteBuf` UTF-8.
2. `LengthFieldPrepender` nhận `ByteBuf` và thêm 4 byte độ dài.
3. Transport nhận `ByteBuf` đã đóng khung để ghi xuống socket.

```mermaid
flowchart RL
    A["BusinessHandler<br/>String: PING"] --> B["StringEncoder<br/>String → ByteBuf"]
    B --> C["LengthFieldPrepender<br/>thêm 4-byte length"]
    C --> D["Transport / socket<br/>ByteBuf"]
```

Sơ đồ vẽ theo hướng xử lý outbound từ phải sang trái trong pipeline logic; thứ tự gọi thực tế là `BusinessHandler` → `StringEncoder` → `LengthFieldPrepender` → transport.

Nếu đảo hai encoder:

```java
p.addLast("stringEncoder", new StringEncoder(StandardCharsets.UTF_8));
p.addLast("lengthPrepender", new LengthFieldPrepender(4));
```

thì outbound traversal gặp `LengthFieldPrepender` trước khi `StringEncoder` chuyển `String` thành `ByteBuf`. Handler đóng khung yêu cầu dữ liệu dạng `ByteBuf`, nên pipeline không thể xử lý đúng kiểu đầu vào. Khi kiểm thử, hãy xác nhận **kiểu message ở từng ranh giới**, không chỉ nhìn thứ tự tên handler.

Một chi tiết nữa: `ctx.write(msg)` bắt đầu tìm outbound handler từ **phía trước context hiện tại**; `ctx.channel().write(msg)` bắt đầu từ cuối pipeline. Khi một handler muốn gửi phản hồi qua chính pipeline, `ctx.writeAndFlush(...)` thường giúp tránh quay lại handler hiện tại. Cần nắm vị trí context để không vô tình tạo vòng lặp outbound.

## 3. Encoding khác encryption

Hai khái niệm dễ bị gọi chung là “mã hóa”, nhưng mục đích và cách kiểm thử khác nhau:

| Thao tác | Ví dụ Netty | Kết quả |
| --- | --- | --- |
| Character encoding | `StringEncoder(UTF_8)` | Chuyển ký tự thành byte theo charset |
| Serialization/protocol encoding | `LengthFieldPrepender`, `MessageToByteEncoder` | Chuyển message thành frame byte theo wire format |
| Compression | `JdkZlibEncoder`, `ZlibEncoder` | Biến đổi payload theo thuật toán nén |
| Cryptographic encryption | `SslHandler` | Mã hóa record TLS và bảo vệ tính toàn vẹn/xác thực theo cấu hình TLS |

`StringEncoder` không mã hóa bí mật nội dung. `LengthFieldPrepender` không bảo vệ chống nghe lén hoặc sửa dữ liệu. Nếu pipeline có TLS, outbound message được encode và đóng khung trước, sau đó `SslHandler` mã hóa dữ liệu thành TLS record.

Ví dụ pipeline TLS:

```java
ChannelPipeline p = ch.pipeline();
p.addLast("ssl", sslHandler);
p.addLast("frameDecoder",
    new LengthFieldBasedFrameDecoder(64 * 1024, 0, 4, 0, 4));
p.addLast("stringDecoder", new StringDecoder(StandardCharsets.UTF_8));
p.addLast("lengthPrepender", new LengthFieldPrepender(4));
p.addLast("stringEncoder", new StringEncoder(StandardCharsets.UTF_8));
p.addLast("business", new BusinessHandler());
```

Inbound: TLS giải mã trước, sau đó decoder tách frame và chuyển byte thành `String`. Outbound: business handler ghi `String`, encoder chuyển thành byte, prepender thêm length, cuối cùng `SslHandler` mã hóa thành TLS record trước khi gửi.

Khi kiểm tra codec, nên xác nhận byte **trước TLS** vì đây là wire format của giao thức ứng dụng. Ciphertext TLS phụ thuộc phiên, nonce/IV, key và cách chia record; không nên so sánh ciphertext với một chuỗi hex cố định. Kiểm thử TLS nên xác nhận handshake, xác thực chứng chỉ và round-trip giải mã ở peer.

## 4. Kiểm thử chính xác byte bằng EmbeddedChannel

`EmbeddedChannel` chạy pipeline trong bộ nhớ, không cần mở TCP socket. Đây là công cụ phù hợp để kiểm tra encoder, outbound handler, thứ tự pipeline và nội dung `ByteBuf`.

Một test JUnit 5:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufUtil;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class OutboundEncodingTest {
    @Test
    void writesLengthPrefixedPingBytes() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldPrepender(4),
            new StringEncoder(StandardCharsets.UTF_8)
        );

        try {
            assertTrue(channel.writeOutbound("PING"));

            ByteBuf encoded = channel.readOutbound();
            assertNotNull(encoded);
            try {
                assertEquals(8, encoded.readableBytes());
                assertEquals("0000000450494e47", ByteBufUtil.hexDump(encoded));
            } finally {
                encoded.release();
            }

            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Tại sao test khai báo `LengthFieldPrepender` trước `StringEncoder`? Vì outbound traversal chạy ngược: `StringEncoder` được gọi trước để tạo `ByteBuf`, sau đó `LengthFieldPrepender` mới có thể thêm độ dài. `channel.writeOutbound("PING")` đưa message qua outbound pipeline và flush; `readOutbound()` lấy `ByteBuf` kết quả.

`ByteBufUtil.hexDump(encoded)` đọc nội dung có thể đọc mà không thay đổi `readerIndex`. Khi đã đọc xong, test phải `release()` buffer. `finishAndReleaseAll()` giải phóng những message còn nằm trong queue của `EmbeddedChannel`; nó không thay thế trách nhiệm release một buffer đã lấy ra khỏi queue.

## 5. Kiểm tra UTF-8 và trường hợp có nhiều byte

Không nên chỉ test ASCII. ASCII thường có cùng biểu diễn trong nhiều charset, nên một cấu hình sai có thể không bị phát hiện. Ví dụ `Xin chào` có 9 byte UTF-8:

```text
58 69 6E 20 63 68 C3 A0 6F
```

Có thể mở rộng test để xác nhận encoder dùng đúng UTF-8:

```java
@Test
void writesUtf8BytesAndCorrectLength() {
    EmbeddedChannel channel = new EmbeddedChannel(
        new LengthFieldPrepender(4),
        new StringEncoder(StandardCharsets.UTF_8)
    );

    try {
        assertTrue(channel.writeOutbound("Xin chào"));
        ByteBuf encoded = channel.readOutbound();
        assertNotNull(encoded);
        try {
            assertEquals(13, encoded.readableBytes());
            assertEquals(
                "0000000958696e206368c3a06f",
                ByteBufUtil.hexDump(encoded)
            );
        } finally {
            encoded.release();
        }
    } finally {
        channel.finishAndReleaseAll();
    }
}
```

Kết quả gồm 4 byte length `00000009` và 9 byte payload. Test này phát hiện lỗi dùng charset mặc định của máy, length tính theo số ký tự Java thay vì số byte, hoặc encoder vô tình chuẩn hóa nội dung.

Với giao thức có giới hạn length field 2 byte, 3 byte hoặc 4 byte, cần kiểm thử ranh giới: payload rỗng nếu được phép, payload tối đa, payload vượt mức, ký tự đa byte, và trường hợp length tính theo byte. Đừng tính độ dài bằng `String.length()` khi wire format yêu cầu số byte UTF-8; hãy dùng `getBytes(UTF_8).length` hoặc để encoder tính từ `ByteBuf`.

## 6. Kiểm tra encoder tùy chỉnh với MessageToByteEncoder

Khi giao thức có magic number, version, flags hoặc checksum, có thể viết `MessageToByteEncoder<T>` để kiểm soát byte đầu ra. Ví dụ command có cấu trúc:

```text
magic: 2 byte (CA FE)
version: 1 byte (01)
payloadLength: 2 byte unsigned, big-endian
payload: UTF-8
```

Encoder:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToByteEncoder;

import java.nio.charset.StandardCharsets;

final class Command {
    private final String value;

    Command(String value) {
        this.value = value;
    }

    String value() {
        return value;
    }
}

final class CommandEncoder extends MessageToByteEncoder<Command> {
    @Override
    protected void encode(
            ChannelHandlerContext ctx, Command command, ByteBuf out) {
        byte[] payload = command.value().getBytes(StandardCharsets.UTF_8);
        if (payload.length > 0xFFFF) {
            throw new IllegalArgumentException("Payload exceeds uint16");
        }

        out.writeShort(0xCAFE);
        out.writeByte(1);
        out.writeShort(payload.length);
        out.writeBytes(payload);
    }
}
```

Test tương ứng:

```java
@Test
void customEncoderWritesProtocolHeaderAndPayload() {
    EmbeddedChannel channel = new EmbeddedChannel(new CommandEncoder());
    try {
        assertTrue(channel.writeOutbound(new Command("PING")));
        ByteBuf encoded = channel.readOutbound();
        assertNotNull(encoded);
        try {
            assertEquals("cafe01000450494e47", ByteBufUtil.hexDump(encoded));
        } finally {
            encoded.release();
        }
    } finally {
        channel.finishAndReleaseAll();
    }
}
```

Kết quả `cafe01000450494e47` được tách thành `CA FE` (magic), `01` (version), `00 04` (payload length) và `50 49 4E 47` (payload). `writeShort()` ghi theo thứ tự byte big-endian mặc định của `ByteBuf`; nếu giao thức quy định little-endian, phải dùng API little-endian tương ứng và test đúng byte.

Encoder nên từ chối dữ liệu sai trước khi ghi một frame dở dang. Với cấu trúc phức tạp, hãy kiểm tra cả trường bắt buộc, giá trị enum, giới hạn độ dài, checksum và version. Không phụ thuộc vào việc peer sẽ tự phát hiện mọi dữ liệu sai.

## 7. Quan sát byte sau từng bước của pipeline

Khi test tổng thể thất bại, một outbound audit handler có thể giúp xác định message đã sai trước encoder, sau encoder hay sau khi thêm frame header. Ví dụ handler quan sát `ByteBuf` **sau** hai encoder nhưng **trước** TLS:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufUtil;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;

final class OutboundHexAuditHandler extends ChannelOutboundHandlerAdapter {
    @Override
    public void write(
            ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
        if (msg instanceof ByteBuf) {
            ByteBuf bytes = (ByteBuf) msg;
            String hex = ByteBufUtil.hexDump(
                bytes, bytes.readerIndex(), bytes.readableBytes());
            // Thay bằng logger có cấu hình phù hợp trong ứng dụng.
            System.out.println("outbound_hex=" + hex);
        }

        // Chuyển tiếp đúng message và promise, không release ở đây.
        ctx.write(msg, promise);
    }
}
```

Để audit thấy byte đã đóng khung nhưng chưa mã hóa TLS, đặt handler theo thứ tự:

```java
p.addLast("ssl", sslHandler);
p.addLast("wireAudit", new OutboundHexAuditHandler());
p.addLast("lengthPrepender", new LengthFieldPrepender(4));
p.addLast("stringEncoder", new StringEncoder(StandardCharsets.UTF_8));
p.addLast("business", new BusinessHandler());
```

Outbound traversal: `business` → `stringEncoder` → `lengthPrepender` → `wireAudit` → `ssl` → socket. Audit nhận `ByteBuf` đã có length prefix, đọc hex mà không di chuyển `readerIndex`, rồi chuyển tiếp message và `ChannelPromise`.

Audit handler **không sở hữu message**. Khi gọi `ctx.write(msg, promise)`, quyền xử lý message được chuyển tiếp; không gọi `release()` thêm. Nếu muốn lưu `ByteBuf` để phân tích sau callback, phải `retain()` và có đường `release()` rõ ràng. Log toàn bộ payload có thể làm lộ token, dữ liệu cá nhân hoặc bí mật nghiệp vụ; ở production nên chỉ log metadata, độ dài, loại message hoặc fingerprint được phê duyệt. Logging đồng bộ nặng trên EventLoop cũng có thể làm chậm I/O.

## 8. write, flush và ChannelFuture

Ba khái niệm cần tách biệt:

- `ctx.write(msg)` đưa message vào đường outbound nhưng không yêu cầu flush ngay.
- `ctx.flush()` yêu cầu đẩy những write đang chờ xuống transport.
- `ctx.writeAndFlush(msg)` kết hợp hai thao tác.

Nếu encoder hoạt động đúng nhưng không flush, dữ liệu có thể còn trong buffer chờ. Test bằng `EmbeddedChannel.writeOutbound(...)` thường đã flush để đọc kết quả; nếu cần kiểm tra riêng hành vi write/flush, hãy dùng API ghi và flush riêng của channel/test harness tương ứng.

`ChannelFuture` cho biết thao tác bất đồng bộ đã hoàn tất thành công hay thất bại theo tầng Netty/transport. Nó **không chứng minh** peer đã nhận đủ byte, giải mã đúng frame hoặc xử lý nghiệp vụ. Muốn xác nhận giao nhận ứng dụng, giao thức cần response/ACK có correlation ID và deadline.

Không gọi `future.sync()`, `await()` hoặc `get()` từ EventLoop để chờ ghi. Đăng ký listener không chặn:

```java
ctx.writeAndFlush("PING").addListener(future -> {
    if (future.isSuccess()) {
        // Ghi nhận thao tác write hoàn tất ở tầng transport.
    } else {
        // Phân loại lỗi và xử lý channel theo chính sách.
    }
});
```

Nếu listener thay đổi state của handler, cần bảo đảm callback chạy trên executor sở hữu state đó hoặc marshal về `ctx.executor()`. Không cập nhật cùng một `HashMap` mutable từ nhiều thread.

## 9. ByteBuf ownership khi kiểm tra outbound

`readOutbound()` trả về đối tượng đã được ghi vào outbound queue. Nếu đối tượng là `ByteBuf`, test nhận trách nhiệm release sau khi xác minh:

```java
ByteBuf encoded = channel.readOutbound();
try {
    assertEquals("0000000450494e47", ByteBufUtil.hexDump(encoded));
} finally {
    if (encoded != null) {
        encoded.release();
    }
}
```

Các quy tắc:

1. Không release cùng một buffer hai lần.
2. Không giữ `ByteBuf` sau khi release.
3. Nếu test chỉ cần so sánh byte, không cần `retain()`; đọc hex trực tiếp rồi release.
4. Nếu audit handler chuyển tiếp message bằng `ctx.write(msg, promise)`, không release vì ownership được chuyển xuống handler tiếp theo.
5. Nếu tạo một bản sao để lưu lại, xác định ai sở hữu bản sao và giải phóng nó.
6. `finishAndReleaseAll()` giải phóng message còn trong queue của `EmbeddedChannel`; các buffer đã lấy ra vẫn phải được test release.

`ByteBufUtil.hexDump()` thích hợp để xem byte nhị phân. Tránh `new String(buf.array())`: buffer có thể là direct buffer, slice, composite hoặc có `readerIndex` khác 0; `array()` không phải lúc nào cũng khả dụng và có thể chứa byte ngoài vùng readable.

## 10. Kiểm thử TLS: xác nhận plaintext ở peer thay vì so sánh ciphertext

Khi pipeline có `SslHandler`, byte TLS trên transport thay đổi theo phiên. Các record có header, nonce/IV, authentication tag và có thể được chia/gộp theo điều kiện ghi. Vì thế:

- Test encoder ứng dụng độc lập bằng `EmbeddedChannel` **không có `SslHandler`** để so sánh wire format trước TLS.
- Test tích hợp TLS bằng một client và server dùng test certificate; chờ handshake hoàn tất ở cả hai phía.
- Gửi message đã encode từ client, đọc message sau khi server giải mã TLS và kiểm tra payload/frame.
- Kiểm tra certificate trust, hostname verification, protocol/cipher policy và lỗi handshake.
- Không cố định ciphertext hex trong test; kiểm tra tính tương đương sau giải mã và các điều kiện bảo mật.

Sơ đồ:

```mermaid
flowchart LR
    A["Business String"] --> B["StringEncoder"]
    B --> C["LengthFieldPrepender"]
    C --> D["Application ByteBuf"]
    D --> E["SslHandler encrypt"]
    E --> F["TLS records / socket"]
    F --> G["Peer SslHandler decrypt"]
    G --> H["Peer frame decoder"]
    H --> I["Peer application message"]
```

Đây là hai lớp kiểm tra khác nhau: **codec test** xác minh định dạng byte ứng dụng; **TLS integration test** xác minh byte đó được bảo vệ và khôi phục đúng ở peer. Nếu chỉ test TLS handshake thành công, vẫn chưa xác nhận encoder tạo frame đúng.

## 11. Các lỗi kiểm thử outbound thường gặp

| Lỗi | Vì sao gây sai | Cách khắc phục |
| --- | --- | --- |
| Chỉ assert message đầu vào trước encoder | Chưa kiểm tra byte đầu ra | Dùng `EmbeddedChannel`, đọc outbound `ByteBuf` |
| Thêm encoder sai thứ tự | Handler nhận sai kiểu message | Nhớ outbound đi từ tail về head; test exact bytes |
| Dùng charset mặc định | Kết quả phụ thuộc môi trường chạy | Khai báo `StandardCharsets.UTF_8` hoặc charset của protocol |
| Tính length bằng số ký tự | UTF-8 có ký tự nhiều byte | Tính theo byte payload thực tế |
| Gọi `toString()` để xem binary | Có thể decode sai hoặc che mất byte | Dùng `ByteBufUtil.hexDump()` |
| Không release buffer đọc từ outbound queue | Leak direct memory trong test | Release trong `finally` |
| Release buffer sau khi đã chuyển tiếp | Downstream đọc buffer đã giải phóng | Tuân thủ ownership; không release sau `ctx.write()` |
| So sánh ciphertext cố định | TLS output biến đổi theo phiên | Kiểm tra round-trip plaintext ở peer |
| Nghĩ một write tương ứng một TCP packet | TCP là byte stream, transport có thể chia/gộp | Test frame logic và integration qua socket |
| Coi write future thành công là ACK nghiệp vụ | Future không xác nhận peer xử lý | Thiết kế response/ACK và request ID |
| Log payload thật ở production | Có thể lộ bí mật và làm tăng tải | Redact, giới hạn mẫu và log metadata |

## 12. Bộ trường hợp nên có cho một encoder

Một encoder nên được kiểm thử theo hợp đồng giao thức, không chỉ một ví dụ thành công:

| Nhóm | Trường hợp | Điều cần xác nhận |
| --- | --- | --- |
| Happy path | Payload ASCII thông thường | Byte header, length và payload đúng |
| Charset | Tiếng Việt/ký tự Unicode | UTF-8 byte và length theo byte |
| Ranh giới | Payload nhỏ nhất và lớn nhất | Length field không overflow |
| Invalid | Payload vượt giới hạn, field sai | Từ chối có kiểm soát, không phát frame sai |
| Pipeline | Thứ tự encoder đúng/sai | Message đi qua đúng handler và đúng kiểu |
| Nhiều message | Ghi hai hoặc nhiều message liên tiếp | Mỗi frame có length riêng, không dính byte |
| Flush | `write` trước, `flush` sau | Không nhầm queue với dữ liệu đã flush |
| Ownership | Đọc outbound `ByteBuf` | `refCnt` được giải phóng đúng |
| TLS | Gửi qua TLS client/server test | Peer giải mã đúng payload |
| Failure | Channel đóng hoặc write fail | Listener được gọi, state được cleanup |

Khi test nhiều frame:

```java
assertTrue(channel.writeOutbound("PING", "PONG"));

ByteBuf first = channel.readOutbound();
ByteBuf second = channel.readOutbound();
try {
    assertEquals("0000000450494e47", ByteBufUtil.hexDump(first));
    assertEquals("00000004504f4e47", ByteBufUtil.hexDump(second));
} finally {
    if (first != null) first.release();
    if (second != null) second.release();
}
```

Test này xác nhận mỗi message tạo một frame độc lập. Nó không khẳng định hai frame sẽ đi thành hai packet TCP; TCP có thể gộp hoặc phân mảnh dữ liệu tùy transport và mạng.

## 13. Câu hỏi tự đánh giá

1. Vì sao outbound traversal đi ngược thứ tự thêm handler trong pipeline?
2. Với `LengthFieldPrepender` và `StringEncoder`, handler nào phải được gọi trước khi ghi `String`? Thứ tự thêm vào pipeline là gì?
3. `ByteBufUtil.hexDump()` có ưu điểm gì khi kiểm tra frame so với chuyển `ByteBuf` thành `String`?
4. Vì sao phải release `ByteBuf` lấy từ `EmbeddedChannel.readOutbound()`?
5. `writeAndFlush()` thành công chứng minh điều gì và không chứng minh điều gì?
6. Vì sao không nên so sánh ciphertext TLS với chuỗi hex cố định?
7. Khi đặt audit handler giữa encoder và `SslHandler`, nó quan sát loại byte nào?
8. Vì sao một lần `writeAndFlush()` không tương đương một TCP packet?

**Ghi nhớ:** Kiểm thử outbound đúng nghĩa là xác nhận byte được tạo ra sau khi message đi qua toàn bộ codec liên quan. Dùng `EmbeddedChannel` để kiểm tra wire format xác định, assert hex/length/charset, quản lý `ByteBuf` ownership và kiểm tra riêng TLS bằng round-trip ở peer. Luôn nhớ outbound traversal đi từ cuối pipeline về đầu, `write` khác `flush`, và write future không thay thế ACK nghiệp vụ.
