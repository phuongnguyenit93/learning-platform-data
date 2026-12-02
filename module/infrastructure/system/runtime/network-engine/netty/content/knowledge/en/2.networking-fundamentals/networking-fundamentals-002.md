# TCP cung cấp luồng byte thay vì ranh giới thông điệp

Khi xây dựng client/server bất đồng bộ bằng Netty, một hiểu lầm dễ gây lỗi là cho rằng mỗi lần gọi `writeAndFlush()` ở phía gửi sẽ tương ứng với đúng một lần `channelRead()` ở phía nhận. **TCP không có cam kết đó.** TCP cung cấp một **luồng byte có thứ tự, tin cậy** giữa hai đầu kết nối; khái niệm “thông điệp” phải do giao thức ứng dụng tự định nghĩa.

Đây là nền tảng để hiểu vì sao pipeline của Netty thường cần **frame decoder** trước handler xử lý nghiệp vụ, vì sao phải giới hạn kích thước bản tin và vì sao không thể dựa vào số byte của một `ByteBuf` nhận được để suy ra một yêu cầu hoàn chỉnh.

## 1. TCP đảm bảo điều gì, và không đảm bảo điều gì?

Trong một kết nối TCP đang hoạt động bình thường, các byte được giao cho ứng dụng nhận theo đúng **thứ tự byte** mà ứng dụng gửi đã đưa vào luồng. TCP xử lý việc truyền lại dữ liệu bị mất, loại bỏ dữ liệu trùng và sắp xếp lại các segment khi cần. Điều này **không** có nghĩa là TCP bảo đảm độ trễ cố định, một lần gửi thành công thì phía nhận đã xử lý, hay kết nối sẽ không bao giờ đứt.

Điểm cốt lõi: TCP không lưu lại ranh giới giữa các lời gọi ghi của ứng dụng. Ví dụ, phía gửi lần lượt ghi hai chuỗi `HELLO` và `WORLD`:

```text
Phía gửi:       write("HELLO")       write("WORLD")
Luồng TCP:      H E L L O W O R L D

Phía nhận có thể thấy các lần channelRead như sau:
  Trường hợp A: [HELLOWORLD]
  Trường hợp B: [HELLO] [WORLD]
  Trường hợp C: [HE] [LLOW] [ORLD]
  Trường hợp D: [H] [E] [L] [L] [O] [WORLD]

Trong mọi trường hợp, chuỗi byte cuối cùng vẫn là HELLOWORLD.
```

Các dạng trên có thể xuất hiện dù phía gửi dùng hai lời gọi `writeAndFlush()` riêng biệt. Số lần `channelRead()` cũng không nhất thiết bằng số TCP segment trên mạng; hệ điều hành, bộ đệm socket, lịch chạy EventLoop và cơ chế gom/đọc dữ liệu đều ảnh hưởng cách các byte được đưa lên ứng dụng.

Hai hiện tượng thường gọi là **phân mảnh bản tin khi đọc** (một bản tin đến qua nhiều lượt đọc) và **gộp bản tin khi đọc** (nhiều bản tin cùng xuất hiện trong một lượt đọc) là hệ quả bình thường của luồng TCP. Cách gọi phổ biến “TCP dính gói” có thể gây hiểu nhầm rằng TCP đã làm sai; thực tế giao thức ứng dụng mới là nơi cần xác định ranh giới bản tin.

> `ByteBuf.readableBytes()` chỉ cho biết số byte hiện đọc được trong buffer ở thời điểm đó. Nó không mặc nhiên là độ dài của một thông điệp ứng dụng.

## 2. Tại sao `channelRead()` không thể tự hiểu thông điệp?

Giả sử giao thức tự đặt ra ba lệnh `PING`, `DATA`, `QUIT`. Phía gửi lần lượt ghi ba lệnh, nhưng phía nhận có thể nhận chuỗi `PINGDATAQUIT` trong một `ByteBuf`. Handler không thể tự biết cần tách ở đâu nếu giao thức không xác định quy tắc. Ngược lại, khi nhận `PI` rồi `NG`, việc xử lý `PI` như một lệnh hoàn chỉnh sẽ tạo ra lỗi.

Đoạn xử lý sau **sai về mặt giao thức** nếu ứng dụng giả định mỗi `channelRead0()` chứa trọn một lệnh:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf chunk) {
    String command = chunk.toString(StandardCharsets.UTF_8);
    processCommand(command); // Sai nếu chunk chỉ là một phần hoặc nhiều lệnh
}
```

Ngoài lỗi ranh giới, việc tự giải mã UTF-8 trên từng mảnh còn có thể làm hỏng ký tự đa byte khi một ký tự bị chia giữa hai lượt đọc. Chỉ nên chuyển byte thành chuỗi **sau khi đã xác định đủ byte của một thông điệp** (hoặc dùng decoder ký tự có trạng thái nếu giao thức yêu cầu xử lý trực tuyến).

Việc bật `TCP_NODELAY`, thay đổi kích thước buffer hoặc gọi `flush()` nhiều lần **không tạo ra ranh giới thông điệp**. Những cấu hình đó có thể ảnh hưởng độ trễ và cách truyền byte, nhưng không thay đổi hợp đồng của TCP.

## 3. Framing: quy tắc tách thông điệp ở tầng ứng dụng

**Framing** là cách bổ sung ranh giới có thể nhận biết từ luồng byte liên tục. Cả client và server phải thống nhất định dạng trên đường truyền.

| Cách đóng khung | Quy tắc tách | Ví dụ sử dụng và lưu ý |
| --- | --- | --- |
| Độ dài cố định | Mỗi bản tin đúng `N` byte | Đơn giản, nhưng lãng phí nếu dữ liệu thay đổi độ dài; Netty có `FixedLengthFrameDecoder`. |
| Ký tự phân cách | Kết thúc ở `\n`, `\r\n` hoặc delimiter khác | Hợp giao thức dạng dòng; phải quy định escape/encoding và giới hạn độ dài; Netty có `LineBasedFrameDecoder`, `DelimiterBasedFrameDecoder`. |
| Tiền tố độ dài | Header ghi số byte của payload theo sau | Hợp dữ liệu nhị phân hoặc UTF-8; Netty có `LengthFieldBasedFrameDecoder` và `LengthFieldPrepender`. |
| Cú pháp giao thức | Header, field độ dài, loại bản tin, v.v. theo đặc tả riêng | Phù hợp các giao thức phức tạp; có thể kết hợp decoder và kiểm tra cấu trúc. |
| Đóng kết nối để kết thúc dữ liệu | Đọc tới EOF | Chỉ thích hợp một số giao thức truyền một lần; không phù hợp nhiều yêu cầu trên một kết nối dài hạn. |

Ví dụ chọn **4 byte đầu biểu diễn độ dài payload**, theo byte order big-endian; kế tiếp là đúng số byte payload tương ứng:

```text
Frame = [length: 4 byte][payload: length byte]

Thông điệp "Hi" (UTF-8):
  00 00 00 02 | 48 69
  └── length ─┘ └text┘

Hai thông điệp "Hi" và "OK" được nối vào cùng luồng:
  00 00 00 02 48 69 00 00 00 02 4F 4B
  └──── frame 1 ────┘ └──── frame 2 ────┘
```

Decoder sẽ giữ phần dữ liệu chưa đủ: nếu mới nhận 2 byte của header 4 byte thì đợi tiếp; khi đã đọc được header nhưng payload còn thiếu thì tiếp tục đợi; khi đủ một frame thì phát ra **một** payload. Nếu trong cùng một lượt đọc đã có hai frame hoàn chỉnh, decoder có thể phát ra hai payload độc lập.

**Cần thống nhất rõ đơn vị và giới hạn:** length trong ví dụ là **số byte của payload, không bao gồm 4 byte header**. Với UTF-8, không được lấy `String.length()` làm số byte vì một ký tự Unicode có thể chiếm nhiều byte. Cũng cần thống nhất byte order và xử lý các length không hợp lệ, âm hoặc vượt giới hạn cho phép.

## 4. Xử lý framing bằng pipeline của Netty

Với giao thức length-prefix 4 byte ở trên, có thể sử dụng các handler sẵn có thay vì tự nối các mảnh `ByteBuf`:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.ChannelInitializer;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

import java.nio.charset.StandardCharsets;

public final class FramedChannelInitializer
        extends ChannelInitializer<SocketChannel> {

    private static final int MAX_PAYLOAD_BYTES = 1024 * 1024;
    private static final int LENGTH_FIELD_BYTES = Integer.BYTES;

    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline pipeline = ch.pipeline();

        // Inbound: TCP bytes -> từng ByteBuf chứa đúng một payload.
        pipeline.addLast("frameDecoder", new LengthFieldBasedFrameDecoder(
                MAX_PAYLOAD_BYTES + LENGTH_FIELD_BYTES, // tổng frame tối đa
                0,                  // vị trí bắt đầu length field
                LENGTH_FIELD_BYTES, // 4 byte biểu diễn độ dài
                0,                  // length chỉ tính payload, không tính header
                LENGTH_FIELD_BYTES  // bỏ 4 byte header ở output
        ));

        // Outbound: ByteBuf payload -> [4-byte length][payload].
        pipeline.addLast("frameEncoder",
                new LengthFieldPrepender(LENGTH_FIELD_BYTES));

        pipeline.addLast("business", new SimpleChannelInboundHandler<ByteBuf>() {
            @Override
            protected void channelRead0(ChannelHandlerContext ctx, ByteBuf payload) {
                String command = payload.toString(StandardCharsets.UTF_8);
                String reply = "PING".equals(command) ? "PONG" : "UNKNOWN";

                // ctx.writeAndFlush() sẽ đi qua frameEncoder ở chiều outbound.
                ctx.writeAndFlush(Unpooled.copiedBuffer(
                        reply, StandardCharsets.UTF_8));
            }

            @Override
            public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
                // Ví dụ tối giản: đóng kết nối khi giải mã/xử lý thất bại.
                ctx.close();
            }
        });
    }
}
```

Ở chiều **inbound**, `LengthFieldBasedFrameDecoder` tích lũy các byte và chỉ chuyển tiếp khi đủ frame; `business` nhận payload đã bỏ header, dù TCP đã chia/gom dữ liệu ra sao. Ở chiều **outbound**, `LengthFieldPrepender` tự ghi độ dài bằng số byte thực tế trong `ByteBuf` được gửi.

Các tham số của `LengthFieldBasedFrameDecoder` có ý nghĩa quyết định:

| Tham số | Giá trị | Ý nghĩa trong định dạng này |
| --- | --- | --- |
| `maxFrameLength` | `1_048_576 + 4` | Tổng kích thước tối đa **bao gồm** header; decoder từ chối frame quá lớn. |
| `lengthFieldOffset` | `0` | Length bắt đầu tại byte đầu tiên. |
| `lengthFieldLength` | `4` | Header độ dài rộng 4 byte. |
| `lengthAdjustment` | `0` | Length chỉ tính phần payload sau header. |
| `initialBytesToStrip` | `4` | Handler nghiệp vụ không phải đọc lại length. |

Lưu ý quản lý bộ nhớ: `SimpleChannelInboundHandler<ByteBuf>` mặc định **tự release** payload sau khi `channelRead0()` kết thúc. Nếu cần sử dụng buffer bất đồng bộ ngoài phạm vi handler, phải chủ động quản lý ownership, chẳng hạn `retain()` và `release()` cân bằng. Buffer tạo mới và chuyển vào `writeAndFlush()` được Netty tiếp nhận để xử lý outbound; không được release thủ công ngay sau khi gửi.

Trong ứng dụng thực, decoder chỉ xác định **ranh giới**. Handler tiếp theo vẫn cần kiểm tra nội dung thông điệp: command có hợp lệ không, phiên bản giao thức, authentication, payload trống, encoding, schema và giới hạn riêng của từng loại lệnh.

## 5. Kiểm thử mảnh rời và nhiều frame bằng `EmbeddedChannel`

Không cần khởi tạo TCP server thật để kiểm thử framing. `EmbeddedChannel` cho phép đưa từng nhóm byte vào decoder và kiểm tra các payload được tạo ra. Ví dụ sau dùng JUnit 5 và Netty 4.x:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class TcpFramingTest {
    @Test
    void tachDuocFrameBiChiaNhoVaHaiFrameBiGop() {
        EmbeddedChannel channel = new EmbeddedChannel(
                new LengthFieldBasedFrameDecoder(1024, 0, 4, 0, 4));

        try {
            // Frame "HELLO": 00 00 00 05 48 45 4C 4C 4F.
            // Lần 1 thiếu header, lần 2 mới có một phần payload.
            assertFalse(channel.writeInbound(
                    Unpooled.wrappedBuffer(new byte[] {0, 0})));
            assertFalse(channel.writeInbound(
                    Unpooled.wrappedBuffer(new byte[] {0, 5, 'H', 'E'})));
            assertTrue(channel.writeInbound(
                    Unpooled.wrappedBuffer(new byte[] {'L', 'L', 'O'})));

            ByteBuf hello = channel.readInbound();
            assertNotNull(hello);
            try {
                assertEquals("HELLO", hello.toString(StandardCharsets.UTF_8));
            } finally {
                hello.release();
            }

            // Một lần writeInbound chứa hai frame độc lập.
            ByteBuf combined = Unpooled.buffer()
                    .writeInt(2).writeBytes(new byte[] {'O', 'K'})
                    .writeInt(2).writeBytes(new byte[] {'N', 'O'});
            assertTrue(channel.writeInbound(combined));

            ByteBuf first = channel.readInbound();
            ByteBuf second = channel.readInbound();
            assertNotNull(first);
            assertNotNull(second);
            try {
                assertEquals("OK", first.toString(StandardCharsets.UTF_8));
                assertEquals("NO", second.toString(StandardCharsets.UTF_8));
            } finally {
                first.release();
                second.release();
            }
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Test này xác nhận hai quy tắc của giao thức ứng dụng: **chưa đủ byte thì chưa phát thông điệp**, và **khi đủ nhiều thông điệp thì phát đúng từng thông điệp**. Nó không phụ thuộc vào việc TCP thực tế chia segment như thế nào.

Có thể bổ sung các trường hợp: header bị chia thành bốn lượt; length vượt `maxFrameLength` (kỳ vọng decoder báo lỗi); chuỗi có ký tự UTF-8 đa byte; connection đóng khi payload còn thiếu; nhiều frame kết hợp với partial frame ở cuối buffer. Những tình huống này có giá trị kiểm thử cao hơn việc chỉ gửi một frame nguyên vẹn.

## 6. Các lỗi thiết kế cần tránh

1. **Coi một lượt `channelRead` là một request.** Hãy đặt frame decoder trước handler nghiệp vụ và viết test cho dữ liệu bị chia/gom.
2. **Dùng `String.length()` làm độ dài payload UTF-8.** Độ dài header phải đếm số **byte đã mã hóa**; `LengthFieldPrepender` làm việc trực tiếp với `ByteBuf.readableBytes()`.
3. **Không giới hạn frame.** Peer có thể khai báo độ dài rất lớn, khiến decoder phải giữ dữ liệu quá nhiều hoặc ném `TooLongFrameException`. Thiết lập giới hạn có cơ sở, xử lý lỗi và đóng kết nối theo chính sách giao thức.
4. **Giải mã/tạo bản sao toàn bộ dữ liệu quá sớm.** Tránh liên tục ghép `String` hoặc cấp phát buffer lớn trong từng `channelRead`; decoder của Netty đã giải quyết việc tích lũy byte cho nhiều kiểu framing phổ biến.
5. **Nhầm ranh giới thông điệp với backpressure.** Framing trả lời “đủ một bản tin chưa?”, còn backpressure trả lời “có nên tiếp tục nhận/gửi với tốc độ này không?”. Khi output tích lũy, cần quan sát `Channel.isWritable()`, cấu hình write-buffer watermarks và tránh công việc chặn EventLoop.
6. **Cho rằng TLS hay `flush()` thay thế framing.** Với Netty dùng TLS, `SslHandler` thường đứng trước frame decoder ở chiều inbound: giải mã TLS trước, sau đó vẫn phải dựng lại bản tin ứng dụng. Ranh giới TLS record không phải ranh giới thông điệp của protocol tự xây dựng.
7. **Quên cơ chế giải phóng `ByteBuf`.** Handler tự xử lý reference count có thể rò rỉ hoặc double release khi chuyển buffer qua nhiều bước bất đồng bộ; xác định rõ handler nào sở hữu mỗi buffer.

Một điểm phân biệt hữu ích: **UDP** chuyển dữ liệu theo datagram và giữ ranh giới datagram ở API nhận; **TCP** chuyển luồng byte liên tục. Tuy nhiên, UDP không tự bảo đảm tin cậy hay thứ tự như TCP, nên chọn transport phải dựa trên yêu cầu giao thức tổng thể.

## 7. Tình huống áp dụng: giao thức gửi sự kiện trên kết nối dài hạn

Giả sử một server Netty nhận sự kiện JSON từ nhiều client qua một kết nối TCP mở liên tục. Mỗi sự kiện có thể chứa tiếng Việt, kích thước từ vài chục byte đến hàng trăm kilobyte. Nếu đọc trực tiếp mỗi `ByteBuf` rồi parse JSON, server có thể gặp JSON chưa đủ hoặc hai JSON nối liền nhau.

Một giải pháp hợp lý là quy định `4-byte length + UTF-8 JSON`, đặt `LengthFieldBasedFrameDecoder` trước JSON decoder và handler nghiệp vụ, đặt `LengthFieldPrepender` cho chiều phản hồi. Quy định giới hạn payload, kiểm tra schema và giám sát độ dài frame cũng như số kết nối để ngăn tiêu thụ tài nguyên quá mức. Khi nghiệp vụ cần truy vấn database hoặc gọi API chậm, chuyển việc đó ra khỏi EventLoop để không làm nghẽn việc nhận byte của các kết nối khác.

**Câu hỏi tự kiểm tra:** client gọi `writeAndFlush()` ba lần để gửi ba JSON; phía server chỉ nhận một `ByteBuf`. Điều đó có chứng minh TCP làm mất ranh giới gói không? Không. TCP vẫn hoạt động theo đúng giao ước luồng byte; chính header độ dài giúp decoder Netty phát ra ba JSON độc lập để xử lý.

**Điểm cần nhớ:** TCP đảm bảo thứ tự byte trong một kết nối, không đảm bảo mỗi lần gửi hay mỗi lần đọc tương ứng một thông điệp. Muốn có thông điệp, hãy định nghĩa framing ở giao thức ứng dụng, triển khai bằng pipeline Netty và kiểm thử cả trường hợp chia nhỏ lẫn gộp nhiều frame.
