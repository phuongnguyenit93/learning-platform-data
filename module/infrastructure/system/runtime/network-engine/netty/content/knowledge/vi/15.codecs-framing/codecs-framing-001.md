# Codec chuyển luồng byte thành thông điệp ứng dụng

## 1. Tại sao nhận được byte chưa có nghĩa đã nhận được một request?

Một client gọi hàm gửi chuỗi **PING** tới server Netty. Ở tầng ứng dụng, chúng ta muốn handler nhận đúng một đối tượng **Command("PING")**. Nhưng **TCP là luồng byte có thứ tự**, không có ranh giới message tương ứng với mỗi lần chương trình client gọi write/send.

Giả sử giao thức có **4 byte độ dài + payload UTF-8**:

~~~text
Request ứng dụng: PING

Frame trên TCP:
00 00 00 04 | 50 49 4E 47
 length = 4     P  I  N  G

Tám byte này có thể được Netty nhận thành:
  Lần đọc A: 00 00
  Lần đọc B: 00 04 50
  Lần đọc C: 49 4E 47

Hoặc thành một lần đọc chứa nhiều frame nối tiếp:
  [00 00 00 04 50 49 4E 47][00 00 00 04 50 4F 4E 47]
                 PING                         PONG
~~~

Nếu handler nghiệp vụ coi **mỗi ByteBuf từ channelRead là một request hoàn chỉnh**, nó sẽ đọc thiếu header, nhận nửa ký tự, trộn hai yêu cầu hoặc gây lỗi chỉ mục. **Codec và framing** là những thành phần đưa dữ liệu từ dạng byte stream không có ranh giới application rõ ràng thành các **thông điệp ứng dụng có cấu trúc**, trước khi business logic sử dụng chúng.

Đây là bài **“Codec chuyển luồng byte thành thông điệp ứng dụng”**, thuộc chương **Codec và định khung** của module **RUNTIME_NETWORK_ENGINE_NETTY**. Mục tiêu chung của module là xây dựng client/server mạng bất đồng bộ với **EventLoop, Channel, ChannelPipeline, handler, codec, TCP/UDP**, đồng thời quản lý **ByteBuf, reference counting, backpressure, TLS**, kiểm thử bằng **EmbeddedChannel** và tránh chặn EventLoop.

### Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt **TCP byte stream**, **frame của giao thức** và **message/command của ứng dụng**.
2. Giải thích hai lớp chuyển đổi **bytes → frame → domain object** và chiều ngược lại.
3. Chọn đúng codec cho **fixed-length, delimiter-based, line-based, length-field-based** framing.
4. Cấu hình **LengthFieldBasedFrameDecoder**, **LengthFieldPrepender**, **ByteToMessageDecoder** và **MessageToMessageDecoder/Encoder**.
5. Hiểu tác động của **channelRead, ctx.fireChannelRead, ctx.writeAndFlush** và thứ tự các handler trong pipeline.
6. Xử lý byte đến thiếu/ghép, frame vượt giới hạn, dữ liệu UTF-8 sai, ownership của ByteBuf và slow client.
7. Viết server/client Java có codec nghiệp vụ, rồi xác minh bằng **JUnit 5 + EmbeddedChannel**.

## 2. Ba tầng biểu diễn dữ liệu: byte, frame và đối tượng nghiệp vụ

Một hệ thống có thể phân chia trách nhiệm như sau:

| Tầng | Kiểu dữ liệu thường gặp | Ý nghĩa | Ai thường xử lý? |
| --- | --- | --- | --- |
| **Transport bytes** | ByteBuf thô từ TCP socket | Một đoạn của byte stream, chưa chắc đủ message | Channel, EventLoop, transport |
| **Framed payload** | ByteBuf chứa đúng một payload | Đã xác định ranh giới request/response | Frame decoder |
| **Application message** | Command, Request, Event, POJO | Đã giải mã kiểu dữ liệu và field | Message decoder + business handler |
| **Application response** | Reply, Response, DTO | Quyết định nghiệp vụ cần gửi | Business handler |
| **Encoded frame** | ByteBuf header + payload | Dữ liệu có thể gửi lại qua transport | Message encoder + frame encoder |

Ví dụ một message "PING":

~~~text
Inbound (từ mạng vào ứng dụng):

TCP byte stream
     |
     v
  LengthFieldBasedFrameDecoder
     |
     v
ByteBuf payload [50 49 4E 47]
     |
     v
  CommandDecoder
     |
     v
Command{name="PING", argument=""}
     |
     v
 BusinessHandler
     |
     v
Reply{body="PONG"}

Outbound (từ ứng dụng ra mạng):

Reply{body="PONG"}
     |
     v
  ReplyEncoder
     |
     v
ByteBuf payload [50 4F 4E 47]
     |
     v
  LengthFieldPrepender
     |
     v
Frame [00 00 00 04 | 50 4F 4E 47]
     |
     v
TCP transport
~~~

**Framing** quyết định *byte nào thuộc cùng một message*. **Message decoding** quyết định *những byte trong frame mang ý nghĩa gì*. **Message encoding** đưa object ứng dụng về biểu diễn byte, còn **frame encoding** bổ sung thông tin để phía nhận biết ranh giới.

Một codec có thể thực hiện nhiều trách nhiệm nếu giao thức đơn giản, nhưng chia rõ **framing** và **semantic decoding** giúp kiểm thử, tái sử dụng, quản lý bộ nhớ và chẩn đoán lỗi dễ hơn.

## 3. Tại sao TCP không bảo toàn ranh giới message?

TCP cung cấp một luồng byte đáng tin cậy, có thứ tự ở mức kết nối trong điều kiện kết nối hoạt động. Tuy vậy, **ranh giới các lời gọi send/write ở phía gửi không được bảo toàn thành ranh giới các read ở phía nhận**.

Ba tình huống:

~~~text
Tình huống 1 — nhận thiếu:
  Gửi:      [REQUEST A hoàn chỉnh]
  Nhận #1:  [header + nửa payload]
  Nhận #2:  [nửa payload còn lại]

Tình huống 2 — nhận gộp:
  Gửi:      [REQUEST A] [REQUEST B]
  Nhận #1:  [REQUEST A + REQUEST B]

Tình huống 3 — nhận cắt qua ranh giới:
  Gửi:      [REQUEST A] [REQUEST B]
  Nhận #1:  [REQUEST A + phần đầu B]
  Nhận #2:  [phần còn lại B]
~~~

Nguyên nhân liên quan đến I/O buffering, segmentation, scheduling và cách Netty thực hiện read, chứ không phải lỗi ngẫu nhiên của hệ thống.

**Không được dùng** một giả định kiểu "một channelRead bằng một request" để viết parser TCP. Khi nhận dữ liệu chưa đủ, decoder phải chờ thêm mà **không làm mất những byte đã nhận**. Khi nhận nhiều frame trong một buffer, decoder cần phát nhiều message tương ứng.

### TCP không tự sinh message boundary khi thấy channelReadComplete

**channelReadComplete()** là sự kiện liên quan đến một chu kỳ đọc của Netty. Nó không có nghĩa một request đã hoàn chỉnh, không có nghĩa peer gửi xong mọi byte, và cũng không thay thế newline hoặc length prefix.

### UDP có gì khác?

UDP cung cấp **datagram boundaries** ở tầng transport: một DatagramPacket đã được nhận có nội dung của một datagram. UDP server thường dùng **Bootstrap + DatagramChannel** và nhận **DatagramPacket** mang ByteBuf, sender/recipient. Không dùng TCP stream-framing chỉ để phân tách hai datagram độc lập; vẫn phải giải mã **nội dung ứng dụng bên trong từng datagram** và xử lý mất, trùng, đảo thứ tự gói.

## 4. Những chiến lược xác định ranh giới frame

Netty hỗ trợ nhiều kiểu framing, mỗi kiểu có điều kiện sử dụng riêng.

| Chiến lược | Ý tưởng | Codec/handler Netty | Phù hợp | Rủi ro cần xử lý |
| --- | --- | --- | --- | --- |
| **Fixed-length** | Mỗi frame dài đúng N byte | FixedLengthFrameDecoder | Record cố định, protocol đơn giản | Lãng phí padding, sai đồng bộ nếu mất vị trí |
| **Delimiter-based** | Frame kết thúc bằng một delimiter | DelimiterBasedFrameDecoder | Protocol text có ký hiệu kết thúc | Escape delimiter, frame không có dấu kết thúc |
| **Line-based** | Frame kết thúc bằng LF hoặc CRLF | LineBasedFrameDecoder | Chat/log/text protocol theo dòng | Dòng quá dài, newline trong payload |
| **Length-field-based** | Header chứa kích thước frame/payload | LengthFieldBasedFrameDecoder | Protocol nhị phân và text có framing | Length giả mạo, overflow, DoS giữ buffer |
| **Protocol-specific** | Header/magic/type/checksum riêng | ByteToMessageDecoder tùy chỉnh | Giao thức nhiều loại frame | Trạng thái parser và error recovery phức tạp |
| **HTTP/WebSocket/Protobuf** | Dùng framing và codec theo giao thức chuẩn | HTTP codecs, WebSocket codecs, Protobuf codecs | Protocol đã có đặc tả | Cần đúng thứ tự handler, size limit, upgrade |

Không có một codec chung cho mọi giao thức. Một protocol JSON chạy trên TCP **vẫn cần cơ chế xác định ranh giới**; dấu ngoặc nhọn đơn thuần không đủ an toàn khi string chứa ký tự escape, nested objects, payload chưa hoàn chỉnh.

### Ví dụ line-based

~~~java
pipeline.addLast("line", new LineBasedFrameDecoder(4096));
pipeline.addLast("decode", new StringDecoder(StandardCharsets.UTF_8));
pipeline.addLast("business", new TextCommandHandler());
~~~

Tại đây **TextCommandHandler** là lớp nghiệp vụ do ứng dụng định nghĩa. Decoder sẽ chỉ phát một String sau khi nhận đủ dòng; nếu dòng vượt giới hạn thì xử lý lỗi theo cấu hình decoder và error policy.

### Ví dụ fixed-length

~~~java
pipeline.addLast("fixed", new FixedLengthFrameDecoder(32));
pipeline.addLast("decode", new FixedRecordDecoder());
~~~

Ví dụ này giả định **FixedRecordDecoder** đã được ứng dụng triển khai để chuyển ByteBuf 32 byte thành object. Sử dụng fixed-length chỉ khi giao thức thực sự định nghĩa record đúng 32 byte, không phải vì thuận tiện khi kiểm thử.

## 5. Length prefix: xây format rõ trước khi chọn decoder

Xét giao thức ví dụ trong bài:

~~~text
+----------------------------+---------------------------+
| 4 byte length (big-endian) | N byte payload UTF-8      |
+----------------------------+---------------------------+
        length = N                 1 ≤ N ≤ 1024

Ví dụ PING:
00 00 00 04 | 50 49 4E 47
     4      |  P  I  N  G
~~~

Những quyết định bắt buộc phải có trong protocol spec:

1. **Length field nằm ở offset nào?** Ở ví dụ: **offset = 0**.
2. **Length field dài mấy byte?** Ở ví dụ: **4 byte**.
3. **Byte order?** Ở ví dụ: **big-endian/network byte order**.
4. **Length đếm phần nào?** Ở ví dụ: **payload sau header**, không tính header.
5. **Có header phụ hoặc trailer?** Ví dụ đơn giản: không.
6. **Có cho payload rỗng?** Ở ví dụ: ứng dụng yêu cầu **1 đến 1024 byte**.
7. **Xử lý dữ liệu sai thế nào?** Báo lỗi và đóng connection khi framing không hợp lệ.

### Cấu hình decoder tương ứng

~~~java
int maxPayload = 1024;
int maxFrameLength = Integer.BYTES + maxPayload;

pipeline.addLast("frameDecoder",
    new LengthFieldBasedFrameDecoder(
        maxFrameLength, // Giới hạn toàn frame: header + payload.
        0,              // lengthFieldOffset
        Integer.BYTES,  // lengthFieldLength = 4.
        0,              // lengthAdjustment = 0.
        Integer.BYTES   // initialBytesToStrip = 4.
    ));
~~~

**LengthFieldBasedFrameDecoder** trả về phần payload khi **initialBytesToStrip = 4**. Handler phía sau thấy ByteBuf chứa PING, **không có header độ dài**.

Nếu **initialBytesToStrip = 0**, ByteBuf output còn cả header. Nếu length field đếm **toàn bộ frame bao gồm header**, **lengthAdjustment** phải được đặt theo công thức của Netty, không được mặc nhiên giữ 0.

### Giải thích từng tham số

| Tham số | Trong ví dụ | Ý nghĩa |
| --- | ---: | --- |
| **maxFrameLength** | 1028 | Số byte tối đa của frame bao gồm overhead |
| **lengthFieldOffset** | 0 | Vị trí bắt đầu trường length |
| **lengthFieldLength** | 4 | Số byte của length |
| **lengthAdjustment** | 0 | Phần bù khi length không bao hàm các byte đứng sau field hoặc có header bổ sung |
| **initialBytesToStrip** | 4 | Số byte ở đầu frame loại bỏ khỏi output |
| **failFast** | Tùy constructor, thường true ở overload phổ biến | Chọn thời điểm báo lỗi frame quá dài |

Không nhầm **maxFrameLength** với **maxPayload**: nếu payload tối đa 1024 byte và header 4 byte thì **maxFrameLength phải là 1028**, không phải 1024.

### Encoder length prefix tương ứng

~~~java
pipeline.addLast("framePrepender", new LengthFieldPrepender(4));
~~~

**LengthFieldPrepender(4)** đứng trên **outbound path** để gắn length field 4 byte vào ByteBuf payload. Trong Netty 4.1, codec này có thể **phát header và payload như hai ByteBuf outbound riêng**, dù về mặt protocol chúng hợp thành **một frame logic**. **Không mặc nhiên cho rằng EmbeddedChannel.readOutbound() luôn trả một ByteBuf đã nối đủ header+payload**.

### Byte order của client và server phải giống nhau

Một client Java dùng **DataOutputStream.writeInt(...)** phát big-endian. Nếu server giải mã 4 byte đầu theo little-endian, cùng chuỗi **00 00 00 04** có thể bị diễn giải thành một length cực lớn, gây lỗi hoặc tiêu hao tài nguyên. Phải thống nhất byte order, field width và **định nghĩa length** trong protocol.

## 6. ByteToMessageDecoder: từ nhiều lần read tới các frame có ranh giới

**ByteToMessageDecoder** là base class Netty dành cho các decoder biến input **ByteBuf** thành **0, 1 hoặc nhiều message** sau mỗi đợt nhận dữ liệu.

Nó xử lý **cumulation**: giữ byte chưa đủ frame giữa những lần đọc, gọi **decode(ctx, in, out)** khi có cơ hội, rồi chuyển các message đã decode xuống pipeline.

~~~mermaid
flowchart TD
    A["read #1: 00 00"] --> C["Cumulation buffer"]
    B["read #2: 00 04 50"] --> C
    D["read #3: 49 4E 47"] --> C
    C --> E{"Đủ header + payload?"}
    E -->|Chưa| F["return; giữ readerIndex đúng"]
    E -->|Đủ| G["Consume header và payload"]
    G --> H["out.add(frame ByteBuf)"]
    H --> I["Handler tiếp nhận frame hoàn chỉnh"]
~~~

### Mẫu custom decoder an toàn

Đôi khi giao thức có header phức tạp hơn decoder chuẩn. Ví dụ đơn giản dưới đây có thể giải mã frame 4-byte length prefix; để học, không phải lựa chọn bắt buộc nếu **LengthFieldBasedFrameDecoder** đã đủ.

**SafeLengthFrameDecoder.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import java.util.List;

public final class SafeLengthFrameDecoder extends ByteToMessageDecoder {
    public static final int MAX_PAYLOAD = 1024;

    @Override
    protected void decode(ChannelHandlerContext ctx,
                          ByteBuf in, List<Object> out) {
        // 1. Chưa có cả length field: chưa tiêu thụ gì.
        if (in.readableBytes() < Integer.BYTES) {
            return;
        }

        // 2. Đọc trước length mà KHÔNG tăng readerIndex.
        int length = in.getInt(in.readerIndex());

        // 3. Chặn giá trị không hợp lệ trước khi cộng/cấp phát.
        if (length < 1 || length > MAX_PAYLOAD) {
            throw new CorruptedFrameException(
                "Invalid payload length: " + length);
        }

        // 4. Chưa đủ toàn frame: giữ nguyên readerIndex.
        if (in.readableBytes() < Integer.BYTES + length) {
            return;
        }

        // 5. Chỉ tiêu thụ header khi toàn bộ frame đã có.
        in.skipBytes(Integer.BYTES);

        // 6. Output có reference ownership hợp lệ để tồn tại
        //    sau khi ByteToMessageDecoder dọn cumulation.
        out.add(in.readRetainedSlice(length));
    }
}
~~~

**Tại sao dùng getInt(in.readerIndex())?** Một ByteBuf tích lũy có thể có readerIndex khác 0. **getInt(0)** sai nếu frame tiếp theo bắt đầu ở offset khác; **readInt()** làm tăng readerIndex quá sớm khi payload chưa tới.

**Tại sao readRetainedSlice?** Output chia sẻ dữ liệu với cumulation nhưng có reference hợp lệ. Nếu chỉ dùng **readSlice** rồi decoder release vùng nhớ nguồn, downstream có thể nhận view không còn hợp lệ.

**Tại sao không làm while đợi socket?** Decoder phải return khi thiếu dữ liệu; EventLoop sẽ tiếp tục xử lý I/O. Busy-wait, **Thread.sleep** hoặc chờ readFuture trên EventLoop có thể làm tắc các kết nối khác.

### Những điều phải nhớ về ByteToMessageDecoder

- Decoder có **trạng thái cumulation riêng cho từng Channel**, nên không chia một instance giữa nhiều Channel.
- **Không gắn @ChannelHandler.Sharable** cho lớp kế thừa ByteToMessageDecoder.
- **decode(...)** được framework gọi nhiều lần khi còn đủ điều kiện; mỗi vòng phải tiêu thụ byte hoặc phát hiện chưa đủ để return, tránh vòng lặp vô hạn.
- Không tự giải phóng **in** do decoder đang quản lý; chỉ giải phóng object mới tự tạo nếu chưa chuyển ownership.
- Một lần input có thể phát nhiều output; nhiều lần input có thể chưa phát output nào.
- Khi Channel đóng mà còn byte chưa đủ frame, cần **chính sách xử lý EOF/incomplete frame** rõ ràng; decodeLast có thể được gọi ở giai đoạn cuối.

### Khi nào không cần tự viết decoder?

Nếu protocol chỉ dùng length prefix, delimiter hoặc fixed-length, ưu tiên **codec tiêu chuẩn**. Custom decoder yêu cầu kiểm soát các góc khó: **frame quá dài, length overflow, resynchronization, close khi chưa đủ frame, ownership, max cumulation và fuzz testing**.

## 7. MessageToMessageDecoder: từ ByteBuf frame thành đối tượng nghiệp vụ

Sau khi đã có một frame hoàn chỉnh, ứng dụng có thể giải mã payload thành:

- Một **String UTF-8**.
- Một **Command** gồm **verb** và **argument**.
- Một **OrderRequest** với version, id, size, checksum.
- Một message **Protobuf** được sinh từ schema.
- Một record nhị phân với field được kiểm tra nghiêm ngặt.

**MessageToMessageDecoder<I>** cho phép nhận một object kiểu I và đưa một hoặc nhiều object mới vào **out**. Nó phù hợp để xử lý semantic decoding sau framing.

Ví dụ tách input String thành command:

~~~java
String payload = frame.toString(StandardCharsets.UTF_8);
String[] tokens = payload.split(" ", 2);
String verb = tokens[0];
String argument = tokens.length == 2 ? tokens[1] : "";
~~~

Trong ví dụ này, chỉ dùng String **sau** khi frame decoder đã đảm bảo đủ byte. Nếu protocol yêu cầu UTF-8 chuẩn, cần dùng **CharsetDecoder** với chính sách **CodingErrorAction.REPORT** thay vì mặc nhiên chấp nhận ký tự thay thế do decoder dùng mặc định trong một số API chuyển String.

### Auto-release input của decoder

**MessageToMessageDecoder<ByteBuf>** theo hợp đồng thông dụng **tự release input ByteBuf** sau khi decode. Nếu decoder chỉ tạo một object Java không tham chiếu vùng nhớ ByteBuf, ứng dụng không cần retain input.

~~~java
final class ExampleCommandDecoder
        extends MessageToMessageDecoder<ByteBuf> {
    @Override
    protected void decode(ChannelHandlerContext ctx,
                          ByteBuf msg, List<Object> out) {
        String text = msg.toString(StandardCharsets.UTF_8);
        out.add(new Command(text)); // POJO mới không giữ ByteBuf gốc.
        // Framework sẽ release msg.
    }
}
~~~

Trong đoạn minh họa, **Command** là lớp ứng dụng có constructor nhận String. Nếu decoder muốn trả lại **chính ByteBuf** hoặc **một view dùng chung bộ nhớ**, phải dùng retain/retainedSlice phù hợp. **out.add(msg)** rồi để framework auto-release input có thể khiến downstream nhìn thấy ByteBuf đã bị giải phóng.

### StringDecoder là một lựa chọn có sẵn

Nếu nghiệp vụ chỉ cần String, có thể lắp:

~~~java
pipeline.addLast("frame",
    new LengthFieldBasedFrameDecoder(1028, 0, 4, 0, 4));
pipeline.addLast("decode",
    new StringDecoder(StandardCharsets.UTF_8));
pipeline.addLast("business", new SimpleTextHandler());
~~~

Tại đây **SimpleTextHandler** phải do ứng dụng định nghĩa. Cách này đơn giản hơn custom CommandDecoder, nhưng business handler vẫn phải parse **verb, fields, dữ liệu lỗi** nếu protocol yêu cầu đối tượng rõ ràng.

## 8. Chiều ngược: object ứng dụng → ByteBuf → frame

Inbound decoding chưa đủ để tạo một protocol hoàn chỉnh. Server còn phải **trả response** đúng framing:

~~~text
Request TCP bytes
  -> FrameDecoder
  -> CommandDecoder
  -> BusinessHandler
  -> Reply
  -> ReplyEncoder
  -> FramePrepender
  -> TCP bytes
~~~

Các lựa chọn encoding:

| Handler | Input | Output | Vai trò |
| --- | --- | --- | --- |
| **StringEncoder** | String | ByteBuf UTF-8 | Text đơn giản |
| **MessageToByteEncoder<Reply>** | Reply | ByteBuf điền bằng encode(...) | Encode object vào một ByteBuf |
| **MessageToMessageEncoder<Reply>** | Reply | Một hoặc nhiều message, thường ByteBuf | Chuyển message giữa các kiểu |
| **LengthFieldPrepender** | ByteBuf payload | ByteBuf header và payload theo contract | Thêm length prefix |
| **HttpResponseEncoder** | HTTP response objects | Dữ liệu theo HTTP format | Protocol HTTP |

**MessageToByteEncoder** khác **MessageToMessageEncoder** ở dạng API output. Chọn theo việc cần ghi trực tiếp vào một ByteBuf hay phát một/nhiều object outbound. Cả hai đều cần quy tắc ownership rõ ràng khi tạo output và khi xảy ra exception.

### MessageToMessageEncoder tạo ByteBuf như thế nào?

~~~java
ByteBuf encoded = ctx.alloc().ioBuffer(payload.length);
boolean transferred = false;
try {
    encoded.writeBytes(payload);
    out.add(encoded);
    transferred = true; // Ownership chuyển sang danh sách output.
} finally {
    if (!transferred) {
        encoded.release();
    }
}
~~~

Biến **payload** là byte[] đã được validate. Khi encoder đưa output vào danh sách, framework chuyển output tiếp theo qua outbound pipeline; encoder không release nó thêm một lần. Khi lỗi xảy ra **trước lúc chuyển ownership**, encoder cần dọn buffer tự cấp phát.

**Không ghi một String thẳng xuống socket bằng ctx.writeAndFlush(String)** nếu outbound pipeline không có encoder cho String hoặc handler phù hợp. Trong TCP transport thông thường, Netty cần một dạng outbound được hỗ trợ, chẳng hạn ByteBuf.

## 9. Thứ tự handler trong ChannelPipeline: hướng vào và hướng ra

Một child pipeline của TCP server thường có sơ đồ:

~~~text
   HEAD
     |
     v
 frameDecoder          inbound  ByteBuf raw -> ByteBuf frame
     |
 framePrepender        outbound ByteBuf payload -> length-prefixed data
     |
 commandDecoder        inbound  ByteBuf frame -> Command
     |
 replyEncoder          outbound Reply -> ByteBuf payload
     |
 business              inbound  Command -> Reply (write)
     |
   TAIL

Inbound thực tế:
  HEAD -> frameDecoder -> commandDecoder -> business

Outbound nếu business gọi ctx.writeAndFlush(reply):
  business -> replyEncoder -> framePrepender -> HEAD
~~~

**Inbound** tìm handler nhận inbound từ **Head đến Tail**. **Outbound** tìm outbound handler theo chiều **về Head** từ vị trí bắt đầu write.

Phân biệt:

- **ctx.writeAndFlush(msg):** bắt đầu từ vị trí context hiện tại; chỉ các outbound handler **ở phía trước** context đó tham gia.
- **channel.writeAndFlush(msg):** bắt đầu từ **TailContext**, nên có thể đi qua các outbound handler khác nằm phía sau business.
- **ctx.fireChannelRead(msg):** chuyển inbound event từ context hiện tại sang handler inbound tiếp theo, không quay lại đầu pipeline.

Vì business ở cuối danh sách, đặt **replyEncoder** và **framePrepender** trước nó bảo đảm response đi qua cả hai. Đặt StringEncoder ở sau business rồi viết bằng **ctx.writeAndFlush(String)** dễ làm encoder bị bỏ qua.

### Parent và child pipeline khác nhau

Với TCP ServerBootstrap, **parent ServerChannel** lắng nghe và accept kết nối. **Accepted child SocketChannel** mới là nơi nhận ByteBuf payload từ một TCP connection cụ thể. Codec xử lý framing/application protocol thường đặt trong **childHandler(...)**, để **mỗi kết nối có decoder/cumulation riêng**.

Không gắn một instance **ByteToMessageDecoder** vào tất cả child rồi đánh dấu @Sharable: decoder giữ trạng thái theo stream và không an toàn để dùng chung theo kiểu đó.

## 10. Ví dụ thực hành: domain Command/Reply với protocol length-prefix

Ví dụ tự chứa sau dùng API **Netty 4.1.x** và Java tương thích. Dự án cần dependency Netty phù hợp (bài thực hành nhỏ có thể dùng artifact **io.netty:netty-all** với một phiên bản Netty 4.1.x thống nhất).

Giao thức minh họa:

~~~text
Request:
  4-byte signed length (big-endian) + UTF-8 command

Command body:
  PING
  ECHO hello
  ECHO Xin chào

Response:
  4-byte signed length (big-endian) + UTF-8 response text

Responses:
  PONG
  hello
  Xin chào
  ERR unsupported command

Payload hợp lệ theo bài:
  1 .. 1024 byte UTF-8, không tính header.
~~~

Ở ví dụ, **server và client xử lý đúng frame chứ không dựa vào số lần TCP read**. Response body có thể dài hơn request body nhưng vẫn bị giới hạn bằng cùng MAX_PAYLOAD.

### 10.1. Server đầy đủ

**CodecMessageServer.java**

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.MessageToMessageDecoder;
import io.netty.handler.codec.MessageToMessageEncoder;

import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.List;

public final class CodecMessageServer {
    static final int MAX_PAYLOAD = 1024;
    static final int MAX_FRAME = Integer.BYTES + MAX_PAYLOAD;

    // POJO immutable: không giữ ByteBuf hay vùng nhớ pooled.
    static final class Command {
        final String name;
        final String argument;

        Command(String name, String argument) {
            this.name = name;
            this.argument = argument;
        }
    }

    static final class Reply {
        final String body;

        Reply(String body) {
            this.body = body;
        }
    }

    // Nhận một frame ByteBuf đã bỏ header -> Command.
    // MessageToMessageDecoder tự release input ByteBuf.
    static final class CommandDecoder
            extends MessageToMessageDecoder<ByteBuf> {

        @Override
        protected void decode(ChannelHandlerContext ctx,
                              ByteBuf frame, List<Object> out)
                throws CharacterCodingException {
            // Kiểm tra UTF-8 nghiêm ngặt: không tự thay byte hỏng bằng U+FFFD.
            ByteBuffer source = frame.nioBuffer(
                frame.readerIndex(), frame.readableBytes());
            CharBuffer textBuffer = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(source);

            String text = textBuffer.toString();
            if (text.isEmpty()) {
                throw new CorruptedFrameException("Empty command");
            }

            String[] parts = text.split(" ", 2);
            String name = parts[0];
            String argument = parts.length == 2 ? parts[1] : "";
            out.add(new Command(name, argument));
            // Không release(frame) tại đây: base class làm việc đó.
        }
    }

    // Reply -> UTF-8 ByteBuf payload; framePrepender xử lý header.
    static final class ReplyEncoder
            extends MessageToMessageEncoder<Reply> {

        @Override
        protected void encode(ChannelHandlerContext ctx,
                              Reply reply, List<Object> out) {
            byte[] payload = reply.body.getBytes(StandardCharsets.UTF_8);
            if (payload.length < 1 || payload.length > MAX_PAYLOAD) {
                throw new IllegalArgumentException(
                    "Invalid reply size: " + payload.length);
            }

            ByteBuf encoded = ctx.alloc().ioBuffer(payload.length);
            boolean transferred = false;
            try {
                encoded.writeBytes(payload);
                out.add(encoded);
                transferred = true;
            } finally {
                if (!transferred) {
                    encoded.release();
                }
            }
        }
    }

    // Command -> Reply; không gọi các API blocking trên EventLoop.
    static final class CommandHandler
            extends SimpleChannelInboundHandler<Command> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    Command command) {
            Reply reply;
            switch (command.name) {
                case "PING":
                    reply = command.argument.isEmpty()
                        ? new Reply("PONG")
                        : new Reply("ERR PING takes no argument");
                    break;
                case "ECHO":
                    reply = command.argument.isEmpty()
                        ? new Reply("ERR missing argument")
                        : new Reply(command.argument);
                    break;
                default:
                    reply = new Reply("ERR unsupported command");
                    break;
            }

            ctx.writeAndFlush(reply)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            // Production: log mã lỗi, Channel ID; không dump payload bí mật.
            System.err.println("Protocol error: " + cause);
            ctx.close();
        }
    }

    static void installPipeline(ChannelPipeline pipeline) {
        pipeline.addLast("frameDecoder",
            new LengthFieldBasedFrameDecoder(
                MAX_FRAME, 0, Integer.BYTES, 0, Integer.BYTES));
        pipeline.addLast("framePrepender",
            new LengthFieldPrepender(Integer.BYTES));
        pipeline.addLast("commandDecoder", new CommandDecoder());
        pipeline.addLast("replyEncoder", new ReplyEncoder());
        pipeline.addLast("business", new CommandHandler());
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        installPipeline(child.pipeline());
                    }
                });

            Channel listening = server.bind(
                new InetSocketAddress("127.0.0.1", 9000))
                .sync() // Chỉ main thread chờ.
                .channel();
            System.out.println("Listening 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

### 10.2. Giải thích thiết kế

**FrameDecoder** bảo đảm CommandDecoder chỉ thấy payload của **một frame**, dù client gửi frame bằng nhiều lần write hoặc một lần read chứa nhiều frame.

**CommandDecoder** chuyển payload sang POJO bất biến, dùng **CharsetDecoder REPORT** để phát hiện byte UTF-8 sai. Nó không giữ ByteBuf nên không cần retain; base class **MessageToMessageDecoder** release input sau khi decode. Một giao thức phức tạp hơn có thể cần xác thực version, request ID, loại message và checksum trước khi tạo POJO.

**CommandHandler** không biết gì về readerIndex hoặc TCP segments; nó chỉ xử lý Command.name/argument. Đây chính là **lợi ích của codec tách rời transport khỏi nghiệp vụ**.

**ReplyEncoder** chuyển Reply sang ByteBuf từ **ctx.alloc()**. Nó kiểm tra kích thước **theo số byte UTF-8**, không chỉ số lượng ký tự Java, rồi chuyển quyền sở hữu output cho outbound pipeline.

**LengthFieldPrepender** đưa length prefix vào response để client có thể tái tạo frame. Một message logic có thể được biểu diễn bằng **nhiều ByteBuf outbound**; transport TCP vẫn là byte stream, không bảo toàn ranh giới write.

**Parent ServerChannel** chỉ lắng nghe/accept; codec nằm trong **child pipeline** của từng connection. Bởi vậy mỗi frame decoder có trạng thái riêng cho kết nối đó.

### 10.3. Client Java Socket đơn giản

Client ngoài Netty cũng trao đổi được nếu tuân thủ đúng protocol.

**CodecMessageClient.java**

~~~java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class CodecMessageClient {
    private static final int MAX_PAYLOAD = 1024;

    static void sendCommand(DataOutputStream out, String command)
            throws Exception {
        byte[] bytes = command.getBytes(StandardCharsets.UTF_8);
        if (bytes.length < 1 || bytes.length > MAX_PAYLOAD) {
            throw new IllegalArgumentException("Invalid command length");
        }
        out.writeInt(bytes.length);  // Big-endian 4-byte header.
        out.write(bytes);
        out.flush();
    }

    static String receiveReply(DataInputStream in) throws Exception {
        int length = in.readInt();   // readFully header 4 byte.
        if (length < 1 || length > MAX_PAYLOAD) {
            throw new IllegalStateException("Invalid reply length");
        }
        byte[] payload = new byte[length];
        in.readFully(payload);       // Không giả định một read đủ frame.
        return new String(payload, StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9000)) {
            socket.setSoTimeout(3000);
            DataInputStream in =
                new DataInputStream(socket.getInputStream());
            DataOutputStream out =
                new DataOutputStream(socket.getOutputStream());

            sendCommand(out, "PING");
            System.out.println(receiveReply(in)); // PONG

            sendCommand(out, "ECHO Xin chào");
            System.out.println(receiveReply(in)); // Xin chào
        }
    }
}
~~~

**DataInputStream.readFully(...)** đọc đủ byte theo length đã kiểm tra hoặc báo lỗi/EOF; nó không coi một lần network read là một frame. Kết quả khi chạy server rồi client:

~~~text
PONG
Xin chào
~~~

Ví dụ chỉ bind localhost và không có TLS/xác thực/rate limit/production shutdown; mục đích là minh họa codec, không phải một dịch vụ public-ready.

## 11. Theo dõi end-to-end một frame qua Pipeline

Khi client gửi PING, những gì thực sự xảy ra có thể được trình bày:

~~~mermaid
sequenceDiagram
    participant C as TCP Client
    participant T as Netty transport
    participant F as FrameDecoder
    participant D as CommandDecoder
    participant B as BusinessHandler
    participant E as ReplyEncoder
    participant P as FramePrepender
    C->>T: 00 00 / 00 04 50 / 49 4E 47
    T->>F: channelRead(ByteBuf segment)
    F->>F: Cumulate until full frame
    F->>D: ByteBuf payload PING
    D->>B: Command(PING)
    B->>E: ctx.writeAndFlush(Reply(PONG))
    E->>P: ByteBuf PONG
    P->>T: length header + payload
    T-->>C: 00 00 00 04 | PONG
~~~

### Một callback không đồng nghĩa một message

| Giai đoạn | ByteBuf/request quan sát |
| --- | --- |
| Transport inbound | Có thể là 3 lần raw read |
| FrameDecoder output | Chỉ **1** payload PING khi đủ bytes |
| CommandDecoder output | Chỉ **1** Command |
| Business invocation | Chỉ **1** lần xử lý Command |
| ReplyEncoder output | **1** payload ByteBuf PONG |
| FramePrepender outbound | Header + payload (có thể nhiều ByteBuf outbound) |
| Client logical response | **1** frame với payload PONG |

Không thể suy ra số lượng request từ số lần gọi **channelReadComplete** hay số lượng raw ByteBuf. Đếm request **sau frame decoder và validation**.

### Gắn trace ở đâu?

- **Trước frame decoder:** số byte thô, số read events, thời điểm byte tới.
- **Sau frame decoder:** số frame, kích thước payload, số lần thiếu/đủ nếu decoder có metric.
- **Sau command decoder:** message type, protocol version, request ID, lỗi field/UTF-8.
- **Trước outbound encoder:** loại Reply và request correlation ID.
- **Sau frame encoder:** số byte encode và kết quả ChannelFuture cục bộ.

Trace ByteBuf chỉ nên đọc metadata như **readableBytes()** hoặc các thao tác **get*** không thay đổi readerIndex. Tránh các thao tác **readBytes(...)** trong logging nếu chúng vô tình tiêu thụ byte của parser. Không log token, credential hay payload bí mật.

## 12. Kiểm thử codec bằng EmbeddedChannel

**EmbeddedChannel** thực thi ChannelPipeline trong bộ nhớ; giúp kiểm tra logic framing, decoder, encoder, ByteBuf ownership và exception mà không mở TCP port thật. Nó **không giả lập chính xác kernel socket, NIO Selector, TLS handshake thực hoặc backpressure dưới tải**.

Đặt test trong cùng package với **CodecMessageServer** để truy cập những class/method package-private.

### 12.1. Frame đến làm ba đoạn → một Command → một response

**CodecMessageServerTest.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.DecoderException;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class CodecMessageServerTest {
    private static EmbeddedChannel newChannel() {
        EmbeddedChannel channel = new EmbeddedChannel();
        CodecMessageServer.installPipeline(channel.pipeline());
        return channel;
    }

    // Một logical response gồm hai outbound ByteBuf vì
    // LengthFieldPrepender tạo header và payload riêng.
    private static String readOneResponse(EmbeddedChannel channel) {
        ByteBuf header = channel.readOutbound();
        ByteBuf payload = channel.readOutbound();
        assertNotNull(header);
        assertNotNull(payload);
        try {
            int length = header.readInt();
            assertTrue(length >= 1 && length <= 1024);
            assertEquals(length, payload.readableBytes());
            return payload.toString(StandardCharsets.UTF_8);
        } finally {
            header.release();
            payload.release();
        }
    }

    @Test
    void fragmentedHeaderAndPayloadProduceOneReply() {
        EmbeddedChannel channel = newChannel();
        ByteBuf input1 = Unpooled.wrappedBuffer(new byte[] {0, 0});
        ByteBuf input2 = Unpooled.wrappedBuffer(
            new byte[] {0, 4, 'P'});
        ByteBuf input3 = Unpooled.wrappedBuffer(
            new byte[] {'I', 'N', 'G'});

        try {
            channel.writeInbound(input1);
            assertNull(channel.readOutbound()); // Chưa đủ header.

            channel.writeInbound(input2);
            assertNull(channel.readOutbound()); // Đã có header, thiếu body.

            channel.writeInbound(input3);
            assertEquals("PONG", readOneResponse(channel));
            assertNull(channel.readOutbound()); // Chỉ một logical response.
            assertNull(channel.readInbound());  // Business consume Command.
        } finally {
            channel.finishAndReleaseAll();
        }

        assertEquals(0, input1.refCnt());
        assertEquals(0, input2.refCnt());
        assertEquals(0, input3.refCnt());
    }

    @Test
    void twoFramesInOneInputProduceTwoReplies() {
        EmbeddedChannel channel = newChannel();
        ByteBuf input = Unpooled.buffer();
        byte[] a = "PING".getBytes(StandardCharsets.UTF_8);
        byte[] b = "ECHO hello".getBytes(StandardCharsets.UTF_8);
        input.writeInt(a.length).writeBytes(a);
        input.writeInt(b.length).writeBytes(b);

        try {
            channel.writeInbound(input); // Một raw read, hai frames.
            assertEquals("PONG", readOneResponse(channel));
            assertEquals("hello", readOneResponse(channel));
            assertNull(channel.readOutbound());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
        assertEquals(0, input.refCnt());
    }

    @Test
    void oversizedFrameIsRejectedByFramingLayer() {
        // Cô lập frame decoder để lỗi không bị business handler consume.
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                CodecMessageServer.MAX_FRAME,
                0, Integer.BYTES, 0, Integer.BYTES));
        ByteBuf malformedHeader = Unpooled.buffer(4, 4);
        malformedHeader.writeInt(CodecMessageServer.MAX_PAYLOAD + 1);

        try {
            assertThrows(DecoderException.class,
                () -> channel.writeInbound(malformedHeader));
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

### Tại sao test kiểm tra **hai outbound ByteBuf**?

Trong Netty 4.1, **LengthFieldPrepender** tạo hai output có thể đọc riêng trong EmbeddedChannel: một ByteBuf chứa **length prefix** và một ByteBuf chứa **payload** (thường là retained view của input). Chúng là **hai phần của cùng một frame giao thức**. Test đọc header và payload rồi **release cả hai**, không kết luận “server trả hai phản hồi”.

### Điều gì test thật sự chứng minh?

1. Fragmented TCP bytes không làm business xử lý sớm.
2. Có đủ frame mới phát một **Command**.
3. Một raw ByteBuf chứa hai frame tạo hai lần xử lý.
4. Response được encode ngược thành length prefix + payload.
5. Test nhận quyền sở hữu outbound ByteBuf và trả lại bằng release.
6. Frame vượt giới hạn bị decoder chặn theo policy.

Test không chứng minh **một writeFuture success có nghĩa peer nhận data**, không xác minh certificate TLS hay throughput khi có 10.000 Channel. Những yêu cầu đó cần kiểm thử tích hợp và tải.

### Test nghiêm ngặt Unicode và malformed UTF-8

Nên có thêm test:

- **ECHO Xin chào**: length prefix phải bằng **số byte UTF-8**, không phải số ký tự.
- Frame chứa byte UTF-8 sai: **CommandDecoder** phải báo lỗi theo **CodingErrorAction.REPORT**, không âm thầm thay bằng U+FFFD.
- Frame có length=0: **frame decoder có thể tạo frame rỗng**, nhưng CommandDecoder của ứng dụng từ chối.
- Frame dài hơn MAX_PAYLOAD: từ chối mà không cấp phát theo giá trị length do client tùy ý gửi.
- EOF giữa chừng: không có Command hợp lệ; chính sách connection error cần rõ ràng.

## 13. Ownership: codec không được làm rò rỉ hoặc giải phóng trùng ByteBuf

Một luồng codec có các điểm chuyển ownership quan trọng:

| Bước | Input | Ai sở hữu sau khi xử lý? | Bẫy |
| --- | --- | --- | --- |
| Transport → FrameDecoder | ByteBuf raw | ByteToMessageDecoder quản lý cumulation | Không release input tùy tiện trong decode |
| FrameDecoder → CommandDecoder | ByteBuf frame | CommandDecoder nhận frame | Dùng readSlice không retain rồi chuyển ra có thể lỗi lifetime |
| MessageToMessageDecoder | ByteBuf frame | Base class auto-release input; output Command là POJO | out.add(frame) mà không retain |
| Business Handler | Command POJO | Handler xử lý và tạo Reply | Blocking trên EventLoop, queue không giới hạn |
| ReplyEncoder | Reply POJO | Encoder tạo ByteBuf output và chuyển ownership | Allocated ByteBuf chưa chuyển phải release nếu encode lỗi |
| LengthFieldPrepender | ByteBuf payload | Codec quản lý input, phát header và payload output | Đếm nhầm 2 output thành 2 application responses |
| Outbound transport | ByteBuf frame parts | Netty ghi/flush và xử lý completion | Caller release ngay sau writeAndFlush |
| EmbeddedChannel.readOutbound() | ByteBuf output | Test nhận ownership | Test quên release |

### Reference count không phải số lần parser đọc

**readerIndex/writerIndex** đo vị trí đọc/ghi dữ liệu. **refCnt()** đo số ownership reference hợp lệ theo Netty. Chúng độc lập: đọc 100 byte không có nghĩa phải gọi release 100 lần, và một retain không làm thêm byte nào.

### Chuyển tiếp và tiêu thụ

Một observer không sửa dữ liệu có thể:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    recordByteCount(msg);
    ctx.fireChannelRead(msg);
    // Không release: đã chuyển ownership cho downstream.
}
~~~

Ngược lại, handler **chủ động drop** một ByteBuf phải release ownership đang nắm giữ:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (shouldDrop(msg)) {
        ReferenceCountUtil.release(msg);
        return;
    }
    ctx.fireChannelRead(msg);
}
~~~

**recordByteCount** và **shouldDrop** là hàm ứng dụng trong ví dụ, không phải API có sẵn của Netty.

### SimpleChannelInboundHandler có auto-release

Nếu nghiệp vụ dùng **SimpleChannelInboundHandler<ByteBuf>**, base class mặc định auto-release inbound ByteBuf sau callback. Nếu muốn echo lại chính ByteBuf đó:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.writeAndFlush(msg.retainedDuplicate())
       .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
}
~~~

Nếu không retain, auto-release có thể khiến outbound nhìn thấy buffer không hợp lệ. Nếu handler dùng **ChannelInboundHandlerAdapter** và chuyển thẳng ownership qua writeAndFlush, nó thường không cần retain thêm; tránh retain vô cớ dẫn đến leak.

### ByteBufHolder và DatagramPacket

**DatagramPacket**, **HttpContent** và một số message type của Netty triển khai **ByteBufHolder**. Khi release holder, nội dung ByteBuf được quản lý theo contract; **không release thêm holder.content()** cho cùng một ownership. Nếu cần giữ content sau callback auto-release, dùng **retainedDuplicate/retainedSlice/copy** theo yêu cầu.

## 14. Security: framing sai có thể biến thành lỗi tài nguyên

Codec là một **trust boundary**: dữ liệu từ network không đáng tin trước khi validate.

### 14.1. Length field giả mạo

Client gửi 4 byte header báo payload dài **2 GiB**, nhưng thực tế chỉ gửi vài byte. Decoder không giới hạn có thể:

- Giữ nhiều dữ liệu chờ vô hạn.
- Gây tăng memory hoặc xử lý kéo dài.
- Làm overflow khi tính **headerBytes + payloadLength**.
- Ngăn các request khác sử dụng tài nguyên.

**Giới hạn phải áp dụng trước khi cấp phát hoặc chờ hết payload**. Với **LengthFieldBasedFrameDecoder**, đặt **maxFrameLength** nhất quán với protocol. Custom decoder cần kiểm tra giá trị length, dấu âm, overflow và trường hợp thiếu dữ liệu trước khi thay đổi readerIndex.

### 14.2. Không dùng charset để chữa lỗi framing

Một message UTF-8 có thể bị chia ngay **giữa các byte của một ký tự Unicode**. Nếu mỗi raw read được chuyển sang String riêng, decoder có thể báo lỗi hoặc tạo ký tự thay thế dù frame thực tế hoàn toàn hợp lệ.

**Thứ tự đúng:** tích lũy byte → xác định frame hoàn chỉnh → giải mã UTF-8 cho toàn payload. Nếu giao thức streaming text phức tạp cần decode tăng dần, phải giữ **trạng thái CharsetDecoder** đúng thay vì gọi new String độc lập trên mỗi chunk.

### 14.3. Nested/compressed payload

Giới hạn **frame bytes** chưa đủ khi payload nén có thể bung ra thành dữ liệu rất lớn hoặc chứa cấu trúc JSON/XML lồng sâu. Cần giới hạn sau decompress, độ sâu, số trường, số object hoặc CPU parse theo loại giao thức.

### 14.4. Không để codec blocking trên EventLoop

Regex phức tạp, parse JSON cực sâu, xác thực crypto nặng, gọi database đồng bộ hoặc sleep có thể chặn EventLoop. Cần giới hạn input và đưa nghiệp vụ nặng sang executor bounded nếu cần. Trước khi offload ByteBuf phải **retain/copy** hợp lệ; nếu đã chuyển thành POJO/String độc lập, ownership đơn giản hơn.

### 14.5. Lỗi codec và policy đóng kết nối

Khi **TooLongFrameException**, **CorruptedFrameException** hoặc lỗi charset xảy ra, thường cần đóng Channel hoặc thực hiện cơ chế resynchronization **được protocol định nghĩa rõ**. Không nuốt exception rồi tiếp tục diễn giải byte còn lại một cách tùy tiện; decoder có thể mất ranh giới frame.

## 15. TLS, backpressure và các yếu tố vận hành

### TLS ảnh hưởng thứ tự codec

Với TCP được bảo vệ bằng TLS, pipeline điển hình:

~~~text
Inbound:
  Ciphertext từ socket
    -> SslHandler (decrypt)
    -> FrameDecoder
    -> CommandDecoder
    -> Business

Outbound:
  Business
    -> ReplyEncoder
    -> FramePrepender
    -> SslHandler (encrypt)
    -> Socket ciphertext
~~~

**SslHandler** cần xử lý ciphertext **trước** frame decoder, nếu không decoder length prefix sẽ đọc dữ liệu mã hóa như header plaintext và báo lỗi. **TCP accept/connect success không đồng nghĩa TLS handshake success**; theo dõi trạng thái handshake riêng và cấu hình chứng chỉ/timeout.

### Backpressure không được giải quyết chỉ bằng codec nhanh

Một decoder rất nhanh có thể đưa 100.000 Command/s vào business executor, nhưng worker chỉ xử lý được 10.000/s. Queue có thể tăng vô hạn. Tương tự, ReplyEncoder có thể tạo nhiều outbound ByteBuf dù client đọc chậm.

Các biện pháp gồm:

- **Giới hạn frame và payload** tại codec.
- **Queue bounded**, giới hạn concurrent requests và byte outstanding.
- **Channel.isWritable()**, **WriteBufferWaterMark** và **channelWritabilityChanged(...)** cho outbound pressure.
- Điều tiết inbound qua **AUTO_READ** hoặc manual read với điều kiện **bật đọc lại rõ ràng**.
- **Timeout/idle policy** và đóng client có hành vi bất thường.
- Theo dõi **event-loop lag**, p95/p99 latency, direct memory, allocation rate và write failures.

Một **ChannelFuture** của write thành công chỉ phản ánh thao tác ghi cục bộ theo Netty/transport; nó **không chứng minh peer đã decode Command/Reply hoặc xử lý giao dịch**. Nếu cần xác nhận, protocol phải có **request ID** và ACK nghiệp vụ.

## 16. Thiết kế codec nhiều loại message trong sản phẩm thật

Protocol production thường chứa header:

~~~text
+-------+---------+------------+--------------+---------+
| magic | version | messageType| requestId    | length  |
+-------+---------+------------+--------------+---------+
                                                    |
                                                    v
                                               payload bytes
~~~

Một thiết kế có thể:

1. **Framing:** xác định được toàn header và payload, chặn size vượt giới hạn.
2. **Version check:** loại bỏ version không hỗ trợ sớm.
3. **Type dispatch:** tạo các POJO khác nhau theo messageType.
4. **Validate:** kiểm tra field, checksum, auth và các điều kiện giao thức.
5. **Business:** xử lý với request ID để correlate response.
6. **Encode:** tạo Reply object rồi ghi các trường header nhất quán.

### Versioning

Khi nâng cấp protocol, không nên âm thầm thay ý nghĩa của cùng messageType mà không thêm version hoặc negotiation. Parser cho version 1 phải từ chối những định dạng không tương thích; nếu cho phép nhiều version, decode theo schema/serializer phù hợp và giới hạn size cho từng loại.

### Checksum và integrity

Checksum ứng dụng có thể phát hiện một số lỗi nội dung nhưng **không thay thế TLS/MAC** để xác thực đối tác hay chống giả mạo. Nếu cần an toàn mạng, dùng TLS và xác thực phù hợp; checksum cần định nghĩa rõ byte order, phạm vi byte được tính và phản ứng khi sai.

### Message correlation

Trên một Channel có nhiều request đang chạy, outbound response có thể hoàn tất **khác thứ tự** inbound nếu nghiệp vụ offload song song. **requestId** giúp client ghép đúng cặp request–response. Nếu giao thức yêu cầu ordering nghiêm ngặt, phải có cơ chế điều phối theo Channel và giới hạn queue.

### Không đưa mọi trách nhiệm vào một Handler

Một "God Handler" vừa accumulate bytes, decode UTF-8, validate auth, query database, encode frame và write sẽ rất khó unit-test và kiểm soát ownership. Tách **framing → semantic decoding → validation → business → encoding** vừa dễ đọc vừa giúp mỗi lớp có contract rõ ràng.

## 17. Chiến lược kiểm thử: từ unit đến integration và load

| Lớp test | Công cụ | Điều cần chứng minh |
| --- | --- | --- |
| **Framing unit** | EmbeddedChannel + FrameDecoder | Partial header/body, gộp frame, length vượt ngưỡng |
| **Semantic decoder unit** | EmbeddedChannel + CommandDecoder | UTF-8, field validation, type dispatch |
| **Encoder unit** | EmbeddedChannel + ReplyEncoder + Prepender | Byte order, header length, ownership |
| **Pipeline integration nội bộ** | EmbeddedChannel đủ pipeline | Request tạo response, context outbound đúng thứ tự |
| **TCP integration** | Netty ServerBootstrap + Socket/Bootstrap client | Bind/accept, socket stream, shutdown |
| **TLS integration** | SslHandler, certificate test | Handshake, plaintext/ciphertext separation, errors |
| **Fault/fuzz** | Dữ liệu ngẫu nhiên có kiểm soát | Length âm, overflow, malformed UTF-8, truncated frame |
| **Load/soak** | Workload thực tế | Throughput, p99, direct memory, event loop lag, leak |

### Testcases nên ưu tiên

1. **Header bị chia ở từng byte:** decoder không consume sớm.
2. **Payload bị chia:** chỉ phát Command khi đủ frame.
3. **Hai frame trong một ByteBuf:** phải tạo hai Command.
4. **Frame rỗng:** ứng dụng từ chối theo protocol.
5. **Length âm hoặc quá MAX_PAYLOAD:** chặn trước khi cấp phát.
6. **UTF-8 lỗi:** báo decoder failure, không trả business message sai.
7. **Unicode hợp lệ:** độ dài dựa trên số byte UTF-8.
8. **Decoder sinh retained slice:** reference count về 0 sau khi tiêu thụ.
9. **Outbound response:** header và payload được release bởi test sau readOutbound.
10. **Slow client:** pending bytes bị giới hạn; không làm EventLoop bận chờ.
11. **Close khi chưa đủ frame:** không tồn tại request nửa chừng bị xử lý như hoàn chỉnh.
12. **RequestId:** response correlate chính xác khi xử lý song song.

### Phân biệt unit PASS và readiness

EmbeddedChannel PASS chứng minh **logic handler** theo dữ liệu đã cấp trong test. Nó không xác nhận kernel socket I/O, NAT, TLS certificate, tài nguyên FD, kích thước thread pool hoặc hành vi khi container bị CPU throttling. Production cần integration/load tests độc lập.

## 18. Các lỗi hay gặp khi chuyển stream thành message

| Hiện tượng | Nguyên nhân thường gặp | Sửa thế nào |
| --- | --- | --- |
| Business nhận nửa request | Không có frame decoder hoặc parse raw ByteBuf theo từng read | Thêm framing đúng protocol |
| Hai request dính thành một | Coi một channelRead là một message | Decoder phải phát 0..N messages |
| Parser lỗi khi Unicode chia chunk | Decode String trước khi có đủ byte | Framing ở tầng byte trước, charset decode sau |
| Mất 4 byte đầu payload | initialBytesToStrip/lengthAdjustment sai | Kiểm tra cấu trúc header và tham số decoder |
| Decoder chờ mãi | Header length không khớp encoder hoặc thiếu byte | Kiểm tra byte order, length definition và timeout |
| Buffer phình vì client báo length cực lớn | Không giới hạn maxFrameLength | Chặn length bất hợp lệ ngay tại framing |
| `IndexOutOfBoundsException` | readInt/readBytes trước khi đủ readableBytes | Dùng getInt(readerIndex) để peek, chỉ consume khi đủ |
| `IllegalReferenceCountException` | Decode output dùng chung input mà không retain | retainedSlice/retainedDuplicate hoặc copy |
| Direct memory leak | Handler drop ByteBuf không release | Theo dõi owner và cleanup mọi nhánh |
| Reply là String/POJO nhưng ghi thất bại | Outbound encoder không nằm trên path từ ctx.write | Kiểm tra thứ tự handler và điểm bắt đầu write |
| EmbeddedChannel đọc hai ByteBuf outbound | LengthFieldPrepender phát header và payload riêng | Ghép chúng theo frame logic trong test |
| Test pass nhưng socket thực không hoạt động | Chỉ unit test codec, chưa chạy accept/network | Thêm TCP integration |
| EventLoop lag tăng khi parser chạy | Parsing/blocking quá nặng | Giới hạn size/CPU, offload bounded |
| TLS báo invalid frame | FrameDecoder đọc ciphertext thay vì plaintext | SslHandler đặt trước decoder ở inbound |
| UDP server không có child pipeline | UDP không dùng accept per datagram | Dùng DatagramChannel/DatagramPacket codec |
| WriteFuture success nhưng client không ACK | Nhầm local write với kết quả nghiệp vụ | Thiết kế response/ACK và timeout riêng |

### Phương pháp debug một thông điệp

Ghi theo **Channel ID**, **request ID**, **raw readableBytes**, **frame size**, **message type**, **decode error code**, **outbound encoded bytes** và thời điểm Future hoàn tất. Không dump payload nhạy cảm. Dùng trace ngắn, có sampling và tránh logging đồng bộ quá nhiều trên EventLoop.

## 19. Bài tập thực hành

### Bài tập A — Nhận diện ranh giới

Client gửi hai frame PING và PONG. Netty nhận đoạn đầu có toàn frame PING cộng hai byte đầu của header PONG; đoạn sau chứa phần còn lại.

1. Business Handler nên nhận bao nhiêu Command?
2. Decoder cần giữ những byte nào sau đoạn đầu?
3. Vì sao không thể dựa trên số channelRead?

### Bài tập B — Chọn codec

Chọn một trong FixedLengthFrameDecoder, LineBasedFrameDecoder, DelimiterBasedFrameDecoder hoặc LengthFieldBasedFrameDecoder cho từng giao thức:

- Bản ghi nhị phân luôn dài 64 byte.
- Chat text dùng newline kết thúc dòng.
- Payload protobuf có length-prefix.
- Protocol text dùng dấu `|END|`, nhưng nội dung có thể chứa ký hiệu này.

Giải thích những điều kiện đặc biệt, nhất là escape delimiter và length limits.

### Bài tập C — Đổi byte order

Giao thức chuyển sang little-endian length 4 byte. Viết client phù hợp và cấu hình decoder với overload **ByteOrder.LITTLE_ENDIAN** nếu được phiên bản Netty sử dụng hỗ trợ. Kiểm tra decoder/encoder có thống nhất byte order hay không.

### Bài tập D — Viết custom decoder an toàn

Từ SafeLengthFrameDecoder, thêm:

- Magic 2 byte và version 1 byte trước length field.
- Kiểm tra maxPayload và payload length không âm.
- Phát lỗi khi magic/version sai.
- Test header bị chia thành 3 lần input.

Không dùng vòng lặp blocking chờ thêm byte. Xác định rõ readerIndex có được tăng khi frame chưa đủ hay không.

### Bài tập E — Ownership

Viết một MessageToMessageDecoder<ByteBuf> tạo object Request mới và một biến thể cố tình `out.add(input)` không retain. Giải thích tại sao biến thể thứ hai sai, rồi sửa bằng retainedDuplicate hoặc copy theo tình huống.

### Bài tập F — Test hai frame inbound

Tạo một ByteBuf chứa frame PING và frame ECHO hello nối nhau, gọi EmbeddedChannel.writeInbound đúng một lần. Xác minh:

- Hai lệnh được xử lý.
- Hai logical responses được trả.
- Trong cấu hình LengthFieldPrepender của ví dụ, test nhận **bốn outbound ByteBuf**, hai header và hai payload.
- Test release toàn bộ ByteBuf lấy qua readOutbound.

### Bài tập G — Malformed UTF-8

Đưa vào frame với một chuỗi UTF-8 lỗi, ví dụ byte đầu của ký tự nhiều byte mà thiếu continuation byte. CommandDecoder dùng CodingErrorAction.REPORT phải báo lỗi. Thiết kế error policy: gửi error response (nếu protocol cho phép) hoặc đóng connection.

### Bài tập H — TLS + backpressure

Đặt SslHandler trước frame decoder trong inbound và xác định đường outbound. Dự đoán thứ tự encrypt/encode. Thêm giới hạn pending requests, outbound buffer và timeout; nêu điều kiện dừng/bật lại đọc để tránh memory tăng khi downstream chậm.

### Bài tập I — Protocol version + request ID

Mở rộng frame chứa version, type và request ID. Tạo Command object chứa requestId, business logic trả Reply mang cùng ID. Mô tả cách test hai request xử lý song song có response đảo thứ tự mà client vẫn correlate đúng.

## 20. Câu hỏi tự đánh giá

1. Vì sao TCP không bảo toàn message boundary?
2. Framing khác semantic decoding ở điểm nào?
3. Một lần ByteToMessageDecoder.decode có thể phát bao nhiêu output?
4. ByteToMessageDecoder quản lý byte chưa đủ frame ra sao?
5. Vì sao dùng getInt(in.readerIndex()) thay vì getInt(0) hoặc readInt khi peek header?
6. LengthFieldBasedFrameDecoder có những tham số nào cần thống nhất với protocol?
7. Với 4 byte header và payload tối đa 1024 byte, maxFrameLength là bao nhiêu?
8. LengthFieldPrepender có thể tạo mấy outbound ByteBuf cho một logical response?
9. Tại sao ByteToMessageDecoder không nên chia instance giữa nhiều Channel?
10. MessageToMessageDecoder release input thế nào?
11. Khi decoder trả một derived ByteBuf, khi nào cần retain?
12. Vì sao phải decode UTF-8 **sau** framing?
13. ctx.writeAndFlush khác channel.writeAndFlush ở điểm bắt đầu outbound nào?
14. Vì sao cần test nhiều frame trong một raw ByteBuf?
15. EmbeddedChannel kiểm tra được điều gì và không mô phỏng được điều gì?
16. Vì sao maxFrameLength không thay thế toàn bộ bảo vệ chống compressed-bomb?
17. Khi TLS được bật, SslHandler đứng đâu so với FrameDecoder?
18. UDP có cần TCP stream framing cho mỗi datagram không?
19. Tại sao writeFuture success không phải application ACK?
20. Codec nhanh mà không giới hạn queue có thể dẫn đến vấn đề gì?

**Tiêu chí hoàn thành:** Người học có thể vẽ và triển khai đúng luồng **TCP bytes → frame ByteBuf → Command object → business → Reply object → encoded bytes → framed TCP response**, xử lý đầu vào bị chia/ghép, giữ đúng ByteBuf ownership, thiết lập giới hạn hợp lý và dùng EmbeddedChannel để chứng minh codec hoạt động.

## 21. Tài liệu tham khảo và JavaDoc

- **Netty 4.1 — ChannelPipeline:** https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html — hướng sự kiện inbound/outbound, vị trí handler.
- **Netty 4.1 — ByteToMessageDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html — cumulation, decode, decodeLast, lưu ý @Sharable.
- **Netty 4.1 — LengthFieldBasedFrameDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html — tham số lengthFieldOffset/lengthAdjustment/initialBytesToStrip.
- **Netty 4.1 — LengthFieldPrepender:** https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldPrepender.html — encoder length prefix.
- **Netty 4.1 — MessageToMessageDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/MessageToMessageDecoder.html — message transformation và ownership input.
- **Netty 4.1 — MessageToMessageEncoder:** https://netty.io/4.1/api/io/netty/handler/codec/MessageToMessageEncoder.html — outbound transformation.
- **Netty 4.1 — MessageToByteEncoder:** https://netty.io/4.1/api/io/netty/handler/codec/MessageToByteEncoder.html — encode object vào ByteBuf.
- **Netty 4.1 — FixedLengthFrameDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/FixedLengthFrameDecoder.html — fixed record.
- **Netty 4.1 — LineBasedFrameDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/LineBasedFrameDecoder.html — tách frame theo newline.
- **Netty 4.1 — DelimiterBasedFrameDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/DelimiterBasedFrameDecoder.html — tách frame theo delimiter.
- **Netty 4.1 — EmbeddedChannel:** https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html — kiểm thử handler không cần socket.
- **Netty 4.1 — ByteBuf:** https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html — indices, byte order, retainedSlice/release.
- **Netty 4.1 — SslHandler:** https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html — TLS handler và handshakeFuture.
- **Netty Reference-counted objects:** https://netty.io/wiki/reference-counted-objects.html — ownership, retain và release.
