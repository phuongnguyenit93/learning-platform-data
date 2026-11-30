# Giới hạn độ dài, số phần tử và mức lồng dữ liệu

## 1. Vì sao giao thức cần giới hạn cấu trúc?

Một server Netty thường nhận dữ liệu từ những client không thể tin cậy hoàn toàn: mobile app, service khác, thiết bị IoT, gateway hoặc client tự viết. Mặc dù TCP truyền dữ liệu đáng tin cậy theo thứ tự, **TCP không xác định ranh giới thông điệp**; và dù giao thức có ranh giới, một thông điệp vẫn có thể được thiết kế để gây quá tải bộ nhớ, CPU hoặc stack của parser.

Ba thông điệp sau đều có thể nguy hiểm theo những cách khác nhau:

- **Độ dài quá lớn:** một frame khai báo payload 2 GiB hoặc một JSON string dài hàng trăm MB khiến server tích lũy nhiều `ByteBuf`, cấp phát bộ nhớ và copy dữ liệu.
- **Quá nhiều phần tử:** một message chỉ vài chục KB chứa hàng chục nghìn trường nhỏ, phần tử mảng hoặc entry map; parser tạo rất nhiều đối tượng, kiểm tra schema và gọi logic nghiệp vụ tương ứng.
- **Lồng quá sâu:** hàng nghìn object/array/container đặt trong nhau; parser đệ quy hoặc mapper có nguy cơ tràn stack, còn việc thẩm định trường bên trong trở nên tốn kém.

Bài học thuộc chương **Bảo vệ giao thức** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Trong hệ thống client/server bất đồng bộ với `EventLoop`, `Channel`, pipeline handler, codec và TCP/UDP, **bảo vệ phải đặt tại từng lớp dữ liệu** để tránh chuyển payload độc hại xuống worker hoặc downstream. Cách thiết kế này còn cần tương thích với quản lý `ByteBuf`, reference counting, backpressure, TLS và kiểm thử bằng `EmbeddedChannel`.

**Mục tiêu học tập:** sau bài này, bạn có thể định nghĩa ngân sách kích thước và cấu trúc dữ liệu, đặt giới hạn đúng vị trí trong Netty pipeline, viết validator cho số trường và độ sâu, tránh lỗi số học và cấp phát, kiểm soát tài nguyên khi giải nén/giải mã JSON, và kiểm thử dữ liệu ở các ngưỡng bảo mật.

## 2. Phân biệt byte, frame, message, trường và độ sâu

```mermaid
flowchart TD
    A[Socket TCP / TLS / UDP] --> B[Giới hạn độ dài frame / datagram]
    B --> C[Giới hạn tổng byte sau giải mã, giải nén]
    C --> D[Parser có giới hạn phần tử, độ sâu, độ dài từng giá trị]
    D --> E[Schema và kiểm tra logic nghiệp vụ]
    E --> F[Admission control + worker hữu hạn]
    B --> X[Từ chối frame sai hoặc quá lớn]
    C --> X
    D --> X
    E --> Y[Từ chối nội dung không hợp lệ]
```

| Khái niệm | Đơn vị | Ví dụ | Lỗ hổng nếu thiếu giới hạn |
| --- | --- | --- | --- |
| Byte trên đường truyền | Byte mã hóa, tính cả prefix/header theo định nghĩa | Kết nối nhận 50 MB dữ liệu | Cạn receive buffer, tăng bộ nhớ tích lũy |
| Độ dài frame | Byte của một frame hoàn chỉnh theo protocol | 4 byte độ dài + payload tối đa 4.092 byte | Đợi payload khổng lồ hoặc cấp phát theo length giả |
| Độ dài message logic | Tổng byte đã ráp từ nhiều frame/chunk | Một WebSocket message gồm 20 continuation frame | Mỗi frame nhỏ nhưng tổng message vẫn rất lớn |
| Độ dài giá trị | Byte, ký tự Unicode hoặc phần tử tùy schema | Một trường `username` dài 8.000 byte | Chuỗi/số cực dài gây cấp phát và xử lý nặng |
| Số phần tử | Số entry của object, item mảng, field TLV; có thể đếm cả tổng toàn cây | 10.000 key dù mỗi value chỉ 1 byte | Nhiều đối tượng, map lookup, xác thực/DB calls |
| Mức lồng | Số object/array/container đang mở | `{"a":{"b":{"c":1}}}` | Đệ quy sâu, stack overflow, parser tốn CPU |
| Thời gian và số tác vụ | Millisecond, số request đang xử lý | Client gửi payload chậm từng byte | Đầu vào dưới giới hạn byte nhưng giữ kết nối/tác vụ quá lâu |

Các giới hạn **không thay thế nhau**. Chặn frame ở 4 KiB không chứng minh parser có thể xử lý an toàn 4 KiB dữ liệu bất kỳ: 4 KiB có thể chứa hàng nghìn phần tử rất ngắn hoặc một cấu trúc JSON cực sâu. Ngược lại, giới hạn số field không ngăn một field có value dài 100 MB. Độ sâu 8 chưa ngăn đối tượng có 100.000 field ngay tại độ sâu 1.

### 2.1. Cần định nghĩa chính xác đơn vị và phạm vi

Đừng ghi chung chung “max length = 4096” trong hợp đồng giao thức. Hãy định nghĩa:

1. Giá trị giới hạn tính theo **byte đã mã hóa**, byte plaintext sau TLS, byte sau giải nén, hay số ký tự?
2. Prefix độ dài, header và delimiter **có nằm trong giới hạn** hay không?
3. Đếm phần tử **trực tiếp trong mỗi container**, tổng phần tử trên toàn cây, hay cả hai?
4. Độ sâu bắt đầu từ root bằng 0 hay 1? Một container rỗng có tính một mức không?
5. Có gộp nhiều frame vào một message, hoặc nhiều message vào một batch không?
6. Khi quá giới hạn, server trả lỗi và giữ connection, bỏ qua phần dữ liệu dư hay đóng channel?

Trong UTF-8, một ký tự có thể chiếm nhiều byte; số code point và số `char` UTF-16 trong Java cũng không luôn trùng nhau. Do đó cần **giới hạn byte trước cấp phát** và giới hạn ký tự/code point ở tầng schema nếu nghiệp vụ cần. Với văn bản, phải xác định cách xử lý byte UTF-8 không hợp lệ; thay ký tự sai bằng ký tự dự phòng một cách im lặng có thể dẫn đến việc hai hệ thống hiểu dữ liệu khác nhau.

## 3. Thiết kế ngân sách tài nguyên trước khi chọn codec

Ví dụ giao thức TCP nhị phân: 4 byte đầu tiên là số byte payload (unsigned 32-bit, big-endian); bên trong payload là dãy TLV: 1 byte `type`, 2 byte `length` (unsigned 16-bit, big-endian), tiếp theo là đúng `length` byte `value`. `type = 0x10` là một container chứa các TLV con; `0x01` và `0x02` là giá trị lá.

Bảng sau là **ngưỡng minh họa**, không phải mặc định an toàn cho mọi ứng dụng:

| Giới hạn | Ví dụ | Mục đích |
| --- | ---: | --- |
| `MAX_FRAME_BYTES` | 4.096 byte, **gồm** prefix 4 byte | Chặn frame lớn trước khi parse |
| `MAX_FIELD_VALUE_BYTES` | 2.048 byte | Ngăn field đơn lẻ tiêu thụ phần lớn bộ nhớ |
| `MAX_FIELDS_PER_CONTAINER` | 16 | Chặn object/container quá rộng |
| `MAX_TOTAL_ELEMENTS` | 64 | Chặn quá nhiều node khi nhiều container kết hợp |
| `MAX_NESTING_DEPTH` | 8 container bên trong root | Ngăn đệ quy sâu |
| `MAX_INFLIGHT_PER_CHANNEL` | Tùy năng lực hệ thống, ví dụ 8 | Tránh nhiều message hợp lệ cộng dồn thành quá tải |
| `FRAME_COMPLETION_DEADLINE` | Được đo theo loại kết nối/SLO | Ngăn client gửi đủ chậm để giữ buffer mãi |

Các con số phải được hiệu chỉnh từ nghiệp vụ thật và kiểm thử tải. Ví dụ với 10.000 channel và ngân sách tiềm năng 4 KiB chưa kể overhead cho mỗi channel, riêng dữ liệu frame đã có thể chiếm khoảng 39 MiB; nhiều frame chờ, object trong heap, socket buffers và metadata sẽ làm chi phí lớn hơn.

Một quy tắc thiết kế tốt là **giới hạn trước khi thực hiện công việc làm khuếch đại tài nguyên**: kiểm tra prefix trước khi ráp toàn frame; kiểm tra tổng message trước khi gộp fragment; kiểm tra giới hạn đã giải nén ngay trong quá trình giải nén; và kiểm tra cấu trúc trước khi tạo object nghiệp vụ lớn.

### 3.1. Ví dụ thông điệp TLV

```text
Frame (network byte order, big-endian):
+---------------------+------------------------------------+
| payload_length: u32 | payload: [TLV][TLV]...             |
+---------------------+------------------------------------+

TLV:
+----------+-------------+------------------------------+
| type: u8 | length: u16 | value: length bytes          |
+----------+-------------+------------------------------+

0x01: chuỗi/byte payload được schema xử lý tiếp
0x02: dữ liệu nhị phân, cần được schema giới hạn tiếp
0x10: container có value là các TLV con, có thể lồng nhau
```

Một frame khai báo độ dài payload 4.093 byte sẽ **vượt** giới hạn `MAX_FRAME_BYTES = 4096` vì còn 4 byte prefix, nên phải từ chối. Một container có 17 TLV con sẽ vi phạm giới hạn mỗi container dù tổng số node chưa đến 64. Chuỗi container lồng tới độ sâu 9 cũng phải bị từ chối dù toàn message chỉ vài chục byte.

## 4. Lớp thứ nhất: giới hạn frame ngay trong Netty pipeline

`LengthFieldBasedFrameDecoder` giúp ráp dữ liệu bị TCP chia nhỏ và tách nhiều frame dính trong cùng lần đọc. Với wire format ở trên, cấu hình phù hợp là:

```java
new LengthFieldBasedFrameDecoder(
    4096, // maxFrameLength: toàn bộ frame, gồm prefix
    0,    // lengthFieldOffset: length nằm đầu frame
    4,    // lengthFieldLength: 4 byte
    0,    // lengthAdjustment: length mô tả riêng payload
    4,    // initialBytesToStrip: bỏ 4 byte prefix
    true  // failFast: thông báo vượt ngưỡng ngay khi nhận ra
);
```

**Điểm quan trọng:** `maxFrameLength` ở đây áp dụng cho **tổng độ dài frame**; `lengthFieldLength = 4` không có nghĩa có thể cho phép payload 4 GiB. Với cấu hình này payload tối đa là 4.092 byte. Khi parser nhận ra frame vượt ngưỡng, `TooLongFrameException` được phát. `failFast = true` giúp báo quá ngưỡng khi phát hiện length khai báo lớn, không cần đợi nhận đủ frame; ứng dụng vẫn phải quyết định xử lý kết nối và dữ liệu còn lại. <https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html>

**Không tự cấp phát `new byte[length]` ngay từ một trường length do client khai báo.** Với parser tự viết, hãy kiểm tra tính hợp lệ bằng phép toán đủ rộng (`long` nếu đọc unsigned 32-bit), rồi mới quyết định cấp phát hoặc đọc payload. Tránh cách `offset + length > limit` nếu phép cộng có thể tràn số; thường nên xác minh `length <= remaining` sau khi chắc chắn cả hai giá trị không âm.

Các trường hợp khác:

- Giao thức phân dòng: `LineBasedFrameDecoder(maxLength)` hoặc `DelimiterBasedFrameDecoder` với giới hạn phù hợp, thay vì tự gom byte đến khi gặp newline không có trần.
- HTTP/1.1: `HttpServerCodec` phải có giới hạn initial line/header phù hợp; `HttpObjectAggregator(maxContentLength)` giới hạn **body được gộp**, không thay thế giới hạn header hay số object JSON.
- WebSocket: giới hạn payload **từng frame** ở decoder/protocol handler; nếu cho phép fragmented message thì dùng giới hạn tổng qua `WebSocketFrameAggregator(maxContentLength)` hoặc parser streaming có quota.
- UDP: mỗi datagram có ranh giới sẵn, nhưng vẫn phải kiểm tra byte count, schema và số phần tử; không được tin nguồn gửi chỉ vì datagram nhỏ.

Nếu thêm TLS, đặt `SslHandler` trước codec của plaintext như thường lệ. Bộ giới hạn khung ở tầng ứng dụng phải đo **plaintext đã giải mã TLS**; kích thước ciphertext TLS có đặc điểm khác với message nghiệp vụ. Các giới hạn header/codec cần phối hợp với `SslHandler` và chính sách handshake riêng.

## 5. Lớp thứ hai và thứ ba: giới hạn số trường và mức lồng

Một parser chỉ có `MAX_FRAME_BYTES` vẫn dễ bị kích hoạt lượng lớn nhánh xử lý bằng dữ liệu rất ngắn. Ta cần các biến đếm:

- `fieldsInCurrentContainer`: số field trực tiếp trong từng container.
- `totalElements`: số field/container đã gặp trong toàn message.
- `depth`: độ sâu container đang đi vào; root = 0, đi vào một container tăng 1.
- `fieldValueLength`: độ dài value của mỗi TLV, bất kể field đó có chứa dữ liệu con hay không.

Nếu vượt một hạn mức, **dừng parse ngay**, không hoàn tất xây dựng object rồi mới so sánh kích thước collection. Việc chặn sớm hạn chế số đối tượng được tạo, chi phí lookup và việc đưa dữ liệu bất hợp lệ vào downstream.

### 5.1. Ví dụ Java/Netty 4.x: frame decoder + TLV validator

Đây là ví dụ đồng bộ, nhỏ và tự chứa để minh họa *một* pipeline TCP. Nó kiểm tra dữ liệu trước khi xử lý nghiệp vụ, rồi trả một TLV phản hồi tối giản. Trong ứng dụng thật, phần nghiệp vụ nặng sẽ được chuyển sang executor hữu hạn sau khi đã qua bước kiểm tra kích thước/cấu trúc.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.TooLongFrameException;

public final class BoundedTlvProtocol {
    private static final int MAX_FRAME_BYTES = 4096; // gồm 4-byte prefix
    private static final int MAX_FIELD_VALUE_BYTES = 2048;
    private static final int MAX_FIELDS_PER_CONTAINER = 16;
    private static final int MAX_TOTAL_ELEMENTS = 64;
    private static final int MAX_NESTING_DEPTH = 8;

    private BoundedTlvProtocol() {}

    // Gọi install() khi khởi tạo pipeline của mỗi SocketChannel.
    public static void install(ChannelPipeline pipeline) {
        pipeline.addLast("frameDecoder",
            new LengthFieldBasedFrameDecoder(
                MAX_FRAME_BYTES, 0, 4, 0, 4, true));

        // Outbound: prepend 4-byte length cho reply payload.
        pipeline.addLast("frameEncoder", new LengthFieldPrepender(4));

        // Tạo handler riêng cho mỗi channel, không chia sẻ mutable state.
        pipeline.addLast("validateTlv", new TlvHandler());
    }

    private static final class Counts {
        int totalElements;
    }

    private static final class TlvHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, ByteBuf payload) {
            Counts counts = new Counts();

            // Payload đã bỏ length prefix; còn trong phạm vi ByteBuf hiện tại.
            validateScope(payload, payload.writerIndex(), 0, counts);

            if (counts.totalElements == 0) {
                throw new CorruptedFrameException("Empty TLV message");
            }

            // ACK cũng là một TLV: type=0x01, length=1, value=0x00.
            // LengthFieldPrepender sẽ thêm prefix 4 byte bên ngoài.
            ByteBuf ack = ctx.alloc().buffer(4)
                .writeByte(0x01).writeShort(1).writeByte(0);
            ctx.writeAndFlush(ack)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            // Production: ghi metric theo loại lỗi; tránh log nguyên payload.
            // Không cố đồng bộ lại framing của protocol tùy ý ở đây.
            ctx.close();
        }
    }

    // readerIndex tiến dần đến scopeEnd; chỉ gọi đồng bộ trong channelRead0.
    private static void validateScope(ByteBuf in, int scopeEnd,
                                      int depth, Counts counts) {
        int fieldsInThisContainer = 0;

        while (in.readerIndex() < scopeEnd) {
            // Mỗi TLV tối thiểu có 3 byte header: type (1) + length (2).
            if (scopeEnd - in.readerIndex() < 3) {
                throw new CorruptedFrameException("Truncated TLV header");
            }

            int type = in.readUnsignedByte();
            int valueLength = in.readUnsignedShort(); // big-endian

            fieldsInThisContainer++;
            counts.totalElements++;

            if (fieldsInThisContainer > MAX_FIELDS_PER_CONTAINER ||
                counts.totalElements > MAX_TOTAL_ELEMENTS) {
                throw new TooLongFrameException("Too many TLV fields");
            }

            if (valueLength > MAX_FIELD_VALUE_BYTES) {
                throw new TooLongFrameException("TLV value too long");
            }

            // Kiểm tra bằng phần còn lại để tránh out-of-bound/overflow.
            int remainingInScope = scopeEnd - in.readerIndex();
            if (valueLength > remainingInScope) {
                throw new CorruptedFrameException("TLV exceeds parent");
            }

            int valueEnd = in.readerIndex() + valueLength;

            if (type == 0x10) {
                if (depth >= MAX_NESTING_DEPTH) {
                    throw new TooLongFrameException("TLV nesting too deep");
                }
                validateScope(in, valueEnd, depth + 1, counts);
            } else if (type == 0x01 || type == 0x02) {
                // Lá: tạm bỏ qua bytes; schema layer kiểm tra encoding/nội dung.
                in.readerIndex(valueEnd);
            } else {
                throw new CorruptedFrameException("Unknown TLV type");
            }

            if (in.readerIndex() != valueEnd) {
                throw new CorruptedFrameException("Inconsistent TLV length");
            }
        }

        if (in.readerIndex() != scopeEnd) {
            throw new CorruptedFrameException("Invalid TLV boundary");
        }
    }
}
```

Đầu vào thỏa các giới hạn có tổng thời gian duyệt tỷ lệ thuận với số byte/field phải đi qua, trong khi độ sâu đệ quy bị chặn ở 8. `validateScope` dùng `readerIndex` của chính buffer và **không được gọi tiếp bất đồng bộ** sau khi `channelRead0` trả về. `SimpleChannelInboundHandler<ByteBuf>` mặc định tự release inbound `ByteBuf` sau khi handler xử lý xong, kể cả đường ném exception trong quá trình xử lý.

Một số ranh giới của ví dụ cần phân biệt:

- `type=0x01` chưa được kiểm tra UTF-8, nội dung hay ngữ nghĩa. Nếu là trường text, schema tiếp theo phải kiểm tra UTF-8 nghiêm ngặt, giới hạn ký tự, tên trường, quy tắc Unicode và độ dài sau chuẩn hóa nếu có.
- `type=0x02` chỉ là bytes; cần xác nhận kích thước và định dạng nghiệp vụ (ví dụ checksum, version, signature) trước khi sử dụng.
- `type=0x10` có thể rỗng theo ví dụ; nếu schema yêu cầu ít nhất một child, thêm quy tắc này.
- Parser hiện **từ chối loại TLV không biết**. Một giao thức mở rộng có thể cho phép bỏ qua unknown field, nhưng vẫn phải tính vào quota kích thước và số phần tử; không cho unknown field vượt giới hạn bằng con đường riêng.
- Giới hạn một message chưa bảo vệ toàn bộ hệ thống nếu một client gửi nhiều message hợp lệ liên tiếp. Cần thêm limit theo channel/tenant và tổng `inFlight`.
- Không viết lại `ByteBuf` qua executor nếu chưa chuyển ownership bằng `retain()`/copy và `release()` ở mọi nhánh hoàn tất/hủy; Netty xử lý reference counting, không phải GC tự giải quyết ngay.

### 5.2. Kiểm tra tính nhất quán trước khi sử dụng độ dài

Kẻ tấn công có thể gửi:

- Prefix âm khi bị diễn giải sai kiểu signed thay vì unsigned; `0xFFFF_FFFF` không thể dùng làm kích thước mảng.
- Giá trị `length` vượt byte còn lại của container cha, dù vẫn nằm trong frame tổng.
- Field TLV bị cắt còn 1–2 byte header; không được đọc tiếp vượt boundary.
- Độ dài chứa byte của chính header nhưng parser lại coi là chỉ độ dài value; các implementation khác nhau có thể đọc lệch.
- Hai field trùng tên, sai thứ tự, nested object sai kiểu hoặc dữ liệu chưa được xác thực nhưng đã dùng cho phân quyền.

Luôn có một **nguồn sự thật duy nhất** cho cách tính `length` của protocol. Đặt các điều kiện độ dài không âm, bám boundary cha, không tràn số và không có byte dư trước khi decode giá trị. Nếu framing không thể đồng bộ lại đáng tin, đóng kết nối thay vì cố “đọc tiếp” vào giữa payload lỗi.

## 6. Với JSON, XML, Protobuf và các định dạng thực tế

Dữ liệu nghiệp vụ thường không dùng TLV đơn giản. Cần áp dụng ý tưởng giới hạn vào thư viện parser của từng định dạng.

| Dạng dữ liệu | Cần giới hạn gì? | Điểm dễ bỏ sót |
| --- | --- | --- |
| JSON | Byte tổng, độ dài string/number, số property, số item mảng, tổng token, độ sâu object/array | JSON nhỏ vẫn có rất nhiều key ngắn; trường trùng tên có thể bị xử lý khác nhau giữa parser |
| XML | Byte tổng, số element/attribute, độ sâu, độ dài text; chặn DTD/entity expansion và external entity | Entity expansion/XXE có thể tiêu tốn tài nguyên hoặc truy cập tài nguyên ngoài ý muốn |
| Protobuf | Kích thước message, số phần tử `repeated`/map, số message lồng, recursion limit theo parser | Schema hợp lệ nhưng mảng rất lớn; trường không biết vẫn cần ngân sách |
| CBOR/MessagePack | Bytes, số item mảng/map, depth, số byte text/binary | Độ dài container từ wire format có thể lớn hoặc không xác định |
| Multipart/form-data | Tổng body, từng part, số part, header của part, dung lượng file tạm | Nhiều part bé làm tràn file descriptor/metadata |
| WebSocket | Kích thước từng frame, tổng message sau fragment, quota message/second, parser payload | Ping/pong hoặc continuation frame không thay thế giới hạn tổng dữ liệu |

### 6.1. Ví dụ cấu hình Jackson streaming JSON

Nếu ứng dụng dùng `jackson-core 2.x` có `StreamReadConstraints`, có thể đặt giới hạn cấu trúc ngay tại `JsonFactory` trước khi map JSON thành POJO. Ví dụ dành cho phiên bản hỗ trợ các builder API này:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;

StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxNestingDepth(16)  // số object/array đang mở
    .maxStringLength(8192)
    .maxNumberLength(64)
    .build();

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(constraints)
    .build();
```

**Quan trọng:** giới hạn của thư viện không có nghĩa đã đủ quota nghiệp vụ. Đặt giới hạn byte đầu vào ở Netty trước khi đưa buffer vào Jackson; khi streaming token, đếm tổng token và số property/array-item theo từng container để áp `MAX_TOTAL_ELEMENTS` và `MAX_FIELDS_PER_CONTAINER`. Với Jackson phiên bản khác, kiểm tra đúng API/giá trị mặc định đang dùng; các tính năng về total token count và document length có thể phụ thuộc phiên bản. Tránh override cấu hình global ngoài ý muốn làm ảnh hưởng parser của hệ thống khác.

Ví dụ một JSON hợp lệ về cú pháp:

```json
{
  "operation": "sync",
  "records": [
    {"id": 1, "values": [1, 2]},
    {"id": 2, "values": [3, 4]}
  ]
}
```

Nếu schema chỉ cho phép tối đa 2 record mỗi batch, mảng 3 record phải bị từ chối **trước** khi ghi dữ liệu. Nếu chỉ cho phép `values` dài 2, mảng chứa 10 item cũng phải bị từ chối dù tổng JSON dưới ngưỡng byte. Nếu giới hạn total node là 64, nhiều object lồng nhau cũng phải được đếm vào cùng một budget, không reset bộ đếm toàn cục khi đi vào child.

### 6.2. Giải nén làm thay đổi kích thước đáng tin cậy

Một payload GZIP 20 KiB có thể mở rộng thành hàng chục MB hoặc hơn, tùy nội dung. Giới hạn **chỉ kích thước nén trên đường truyền** không bảo vệ bộ nhớ sau giải nén.

Cách xử lý an toàn:

1. Chặn số byte nén nhận từ network.
2. Đếm số byte **đầu ra giải nén ngay khi phát sinh**; ngừng ngay khi vượt `MAX_DECOMPRESSED_BYTES`.
3. Có thể giám sát tỷ lệ nén/giải nén và ngân sách CPU, nhưng phải giữ **giới hạn tuyệt đối** cho dữ liệu sau giải nén.
4. Sau giải nén, tiếp tục áp giới hạn số phần tử, độ sâu và độ dài value; không tin kết quả giải nén chỉ vì quá trình inflate thành công.
5. Giới hạn số luồng giải nén đồng thời để bảo vệ cả heap/direct memory và CPU.

Nếu HTTP dùng `Content-Encoding` hoặc WebSocket dùng extension nén, xác định thứ tự decoder và vị trí kiểm tra byte sau giải nén. Không giải nén toàn bộ vào một mảng không giới hạn rồi mới kiểm tra `array.length`.

## 7. Thứ tự pipeline và chi phí của từng tầng

Một Netty pipeline có các handler phù hợp với giao thức, ví dụ:

```text
Inbound (TCP/TLS):
Socket
  -> SslHandler (nếu TLS, có handshake timeout riêng)
  -> LengthFieldBasedFrameDecoder(maxFrameLength)
  -> BoundedStructureValidator(maxFields, maxDepth, maxValueLen)
  -> Authentication / schema / authorization
  -> Admission control / bounded worker / business logic

Outbound:
Business response
  -> LengthFieldPrepender
  -> SslHandler (nếu TLS)
  -> Socket
```

Trong thực tế, `SslHandler` là handler vừa inbound vừa outbound; sơ đồ trên trình bày hướng di chuyển logic chứ không phải danh sách `pipeline.addLast` đầy đủ cho mọi giao thức. Với outbound Netty chạy từ vị trí handler đang gọi `ctx.writeAndFlush` ngược về phía đầu pipeline. Cần kiểm tra thứ tự thực tế của `LengthFieldPrepender`, encoder nghiệp vụ và `SslHandler` để không mã hóa sai hoặc làm lộ plaintext.

Nên dùng **phép kiểm tra rẻ trước, đắt sau**: byte length → count/depth → schema → xác thực chữ ký/phân quyền hoặc nghiệp vụ có chi phí cao. Riêng **xác thực danh tính** là điều kiện tiên quyết cho các quota theo tenant và quy tắc truy cập; có thể tách việc xác thực session khỏi parse dữ liệu nghiệp vụ để từ chối sớm client không hợp lệ. Mọi trường hợp đều phải giới hạn tài nguyên parser trước khi tin payload.

Khi nội dung đạt giới hạn cấu trúc nhưng xử lý lâu, hãy dùng worker executor có queue hữu hạn, request deadline, timeout downstream, backpressure cho writer chậm. Parser duyệt rất nhiều token cũng có thể chặn `EventLoop`: chỉ giữ kiểm tra framing/trường nhỏ trên `EventLoop`, và chuyển parse nặng sang executor có giới hạn, quản lý lifetime của `ByteBuf` một cách tường minh.

## 8. Xử lý khi vi phạm giới hạn

Ngưỡng và phản hồi phải là một phần của hợp đồng giao thức. Phân biệt lỗi do frame/cú pháp bị hỏng, lỗi vượt quota và lỗi schema nghiệp vụ.

| Trường hợp | Cách phản hồi gợi ý | Hành vi đối với kết nối |
| --- | --- | --- |
| Prefix khai báo frame quá lớn hoặc length không nhất quán | Lỗi giới hạn frame; đóng kênh nếu không thể đồng bộ lại | Thường đóng để không phải tiếp tục parse phần dư không đáng tin |
| Quá nhiều trường, quá sâu, field quá dài | Mã `INVALID_MESSAGE` hoặc `LIMIT_EXCEEDED` theo protocol | Có thể đóng kênh nếu client liên tục vi phạm hoặc parsing không còn an toàn |
| HTTP body vượt ngưỡng | Thường `413 Content Too Large` | Theo xử lý HTTP codec/aggregator và chính sách connection |
| HTTP header quá lớn | Thường `431 Request Header Fields Too Large` hoặc phản hồi phù hợp theo ngữ cảnh | Tùy khả năng parse, điều kiện keep-alive và ngưỡng |
| JSON/XML sai cú pháp | `400 Bad Request` hoặc mã tương đương | Không đưa đến nghiệp vụ; đóng nếu framing không khôi phục được |
| Quota request/client bị vượt dù payload hợp lệ | `429` hoặc `503` theo nguồn quá tải | Trả từ chối có kiểm soát; hạn chế retry storm |
| UDP datagram không hợp lệ | Bỏ datagram hoặc mã lỗi ngắn có giới hạn | Không có connection để đóng; tránh response amplification |

**Không phản chiếu toàn bộ payload của client trong log hoặc response lỗi.** Giữ metric theo `reason`/`protocol`/`class`, có giới hạn cardinality; log sample và giới hạn số lỗi trên mỗi client. Phản hồi lỗi lớn hoặc stack trace chứa dữ liệu bí mật vừa gây lộ thông tin vừa tiêu thụ thêm tài nguyên.

Khi từ chối message trong pipeline:

- Đóng/hủy đúng phạm vi: một message, một stream hay toàn channel, tùy khả năng protocol đồng bộ lại.
- Giải phóng `ByteBuf` đúng ownership; `SimpleChannelInboundHandler` auto-release khi xử lý input, nhưng nếu chuyển buffer sang worker thì phải `retain()`/`release()` đúng một lần.
- Giảm `inFlight` và trả permit khi reject, cancel, timeout hoặc channel close; tránh rò tài nguyên khi exception xảy ra giữa các bước.
- Không gửi lỗi ồ ạt khi `Channel.isWritable() == false`; cắt tải hoặc đóng kênh theo policy.
- Không thực hiện parsing/cleanup dài hoặc `Thread.sleep` ngay trên `EventLoop`; timer/read/write của các connection khác phải tiếp tục được phục vụ.

## 9. Phối hợp với backpressure, thời hạn và bảo vệ nhiều client

Chặn một frame quá lớn chưa chặn người gửi 100.000 frame nhỏ hoàn toàn hợp lệ. Ngược lại, chặn số phần tử mỗi message chưa ngăn 1.000 connection cùng gửi tối đa số phần tử cho phép.

Có thể dùng các tầng ngân sách:

- **Per-message:** tổng byte, số phần tử và độ sâu.
- **Per-connection:** số message đang xử lý, tổng byte tích lũy chưa parse, outbound buffer và tốc độ nhận.
- **Per-client/tenant:** rate limit, tổng request đang chạy và ngân sách CPU/DB khi đã xác thực.
- **Global:** memory/direct memory, executor queue, số connection và concurrency tới downstream.

Sử dụng `ReadTimeoutHandler`, `IdleStateHandler` hoặc deadline dựng frame theo giao thức để chặn slow sender; sử dụng `WriteTimeoutHandler` và write buffer watermark để xử lý slow receiver. **Read timeout đo thời gian không có hoạt động đọc mà handler nhận được**, nên client gửi vài byte đều đặn có thể né ngưỡng idle; muốn chống slowloris cần thời gian tối đa hoàn tất frame/request hoặc tốc độ tối thiểu một cách rõ ràng.

Đặt `AUTO_READ=false` chỉ là một cách điều tiết đầu vào và phải có đường bật lại. Nó không tự thu hồi các buffer đã tích lũy, không làm giảm kích thước JSON đã parse và không thay thế cổng admission control. Với HTTP/2, nhiều stream chung connection cần quota ở stream/request để một stream không chiếm ngân sách của mọi stream khác.

## 10. Kiểm thử: dữ liệu tại biên và dữ liệu cố ý gây lỗi

Dùng `EmbeddedChannel` để kiểm tra decoder/validator mà không cần socket thật. Thử dữ liệu bị chia mảnh và nhiều frame trong một lần đọc, vì `ByteToMessageDecoder` phải ráp ranh giới đúng. Đừng chỉ gửi một input hợp lệ rồi coi việc giới hạn đã được kiểm chứng.

| Tình huống | Dữ liệu thử | Kết quả mong đợi |
| --- | --- | --- |
| Frame tại giới hạn | Tổng length **đúng** 4.096 byte | Qua lớp frame nếu cấu trúc hợp lệ |
| Vượt 1 byte | Tổng length 4.097 byte | `TooLongFrameException`, theo policy đóng kênh |
| Length khai báo rất lớn | Prefix `0xFF FF FF FF` | Từ chối sớm; không cấp phát mảng theo prefix |
| Split TCP | 4 byte prefix và body chia thành nhiều `writeInbound` | Chỉ xử lý khi đã đủ frame; không đọc ngoài boundary |
| Sticky packets | Hai frame hợp lệ nối trong một buffer | Hai message tách độc lập, mỗi message có quota riêng |
| Header TLV thiếu | Còn 1–2 byte ở cuối scope | Từ chối cấu trúc sai, không `IndexOutOfBoundsException` |
| Value vượt container cha | `length` lớn hơn số byte còn lại trong cha | Từ chối; không đọc sang sibling/next frame |
| Quá số con | Một container chứa 17 TLV | Từ chối tại phần tử thứ 17 |
| Quá tổng số node | Nhiều container mỗi cái ít con, tổng > 64 | Từ chối dù từng container đều <= 16 |
| Depth tối đa | 8 container lồng | Chấp nhận nếu các quota khác hợp lệ |
| Depth vượt ngưỡng | 9 container lồng | Từ chối ngay khi mở thêm container |
| Byte nhỏ nhưng cấu trúc lớn | Nhiều field 0 byte, nhiều object rỗng | Bị quota số phần tử chặn |
| Giải nén quá mức | Payload nén nhỏ, output vượt giới hạn | Dừng trong lúc decompress; không giữ toàn output |
| UTF-8 sai | Value text chứa chuỗi byte UTF-8 không hợp lệ | Từ chối theo schema/decoder nghiêm ngặt |
| Channel đóng giữa parse/worker | Hủy request khi buffer được retain | Không double-release/không rò direct memory |
| Nhiều client cùng tải | Mỗi frame hợp lệ nhưng `inFlight` toàn cục đạt trần | Từ chối sớm; latency của request hợp lệ được bảo vệ |

### 10.1. Gợi ý tạo dữ liệu kiểm thử

Khung TLV nhỏ hợp lệ (payload dài 4 byte) có thể biểu diễn bằng hex:

```text
00 00 00 04  01 00 01 41
| prefix  |  | TLV: type=1, len=1, value='A'

# Trường thứ hai giả khai báo 5 byte nhưng thiếu:
00 00 00 04  01 00 05 41
             ^  ^^^^^  ^
             type len   chỉ có 1 byte -> INVALID
```

Việc fuzzing nên biến đổi có hệ thống các trường length, type, độ sâu, số con, thứ tự field và việc fragment TCP. Theo dõi `ByteBuf.refCnt()`, số frame đã xử lý, exception, lượng byte pending và khả năng tiếp tục nhận request hợp lệ ở channel khác. Dùng benchmark để kiểm tra chi phí parser cả ở biên cho phép, bởi input hợp lệ nhưng quá sát ngưỡng vẫn phải đáp ứng ngân sách CPU.

### 10.2. Metric vận hành

Ít nhất nên thu thập `frame_rejected_total{reason=too_large|malformed}`, `structure_rejected_total{reason=depth|elements|field_length|unknown_type}`, kích thước message p95/p99, `parse_duration`, direct/heap memory, `inflight_requests`, `decoder_exception_total` và tỷ lệ client bị giới hạn. Không đặt toàn bộ payload, địa chỉ IP có cardinality rất cao hay request ID làm nhãn metrics.

Một lần tăng `too_large` có thể là client dùng version protocol sai; tỷ lệ tăng đột biến từ một nguồn có thể là abuse; số `parse_duration` tăng trong khi kích thước byte ít có thể cho thấy nhiều phần tử nhỏ hoặc parser bất hợp lý. Metric cần giúp phân biệt ba tình huống đó.

## 11. Bài tập vận dụng

Một gateway Netty nhận TCP với prefix chiều dài 4 byte, payload JSON có thể chứa một danh sách lệnh. Gateway phải xử lý đồng thời tối đa 2.000 request. Dữ liệu đến có thể phân mảnh TCP; vài client nén payload và nhiều thiết bị gửi lệnh trong batch.

Yêu cầu kỹ thuật dự kiến: message đã giải nén tối đa 256 KiB; danh sách `commands` tối đa 100 phần tử; mỗi `command` tối đa 20 property; độ sâu object/array tối đa 12; string tối đa 4.096 ký tự theo quy tắc được tài liệu hóa. Hãy thiết kế pipeline và trình bày thứ tự kiểm tra, điểm trả lỗi, cách giải phóng buffer, và cách xử lý slow sender.

Các câu hỏi cần trả lời:

1. Nếu prefix báo 3 GiB nhưng toàn network chỉ mới gửi 8 byte, gateway cần quyết định gì và ở đâu?
2. Nếu payload nén 10 KiB nhưng giải nén thành 10 MiB, nên chặn ở bước nào?
3. Nếu JSON 200 KiB chứa 50.000 item rỗng, byte cap có đủ bảo vệ không?
4. Nếu JSON có độ sâu 13 nhưng chỉ 200 byte, có nên cho mapper tạo toàn bộ POJO trước khi reject?
5. Nếu 2.000 request đều hợp lệ nhưng mỗi client gửi liên tục, cần thêm ngân sách nào ngoài per-message?
6. Một `ByteBuf` được `retain()` để parse ở executor rồi request timeout trước khi worker chạy, ai chịu trách nhiệm `release()` và trả permit?

Phương án phù hợp kiểm tra byte ở frame, giới hạn byte đầu ra giải nén **trong lúc decompress**, áp quota phần tử/độ sâu trong streaming parser, rồi mới ánh xạ thành object. Request đã vượt giới hạn phải bị từ chối trước khi đưa vào worker, còn request hợp lệ vẫn chịu admission control, deadline và quota nhiều cấp. Mọi nhánh lỗi phải có chính sách đóng/tiếp tục giao thức rõ ràng và giải phóng bộ đệm đúng ownership.

## Tài liệu tra cứu API

- [Netty 4.1 — LengthFieldBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html): mô hình length field, `maxFrameLength` và `failFast`.
- [Netty 4.1 — HttpObjectAggregator](https://netty.io/4.1/api/io/netty/handler/codec/http/HttpObjectAggregator.html): giới hạn byte nội dung HTTP được gộp.
- [Netty 4.1 — WebSocketFrameAggregator](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketFrameAggregator.html): giới hạn tổng nội dung WebSocket khi ghép fragment.
- [Jackson-core 2.17 — StreamReadConstraints](https://javadoc.io/static/com.fasterxml.jackson.core/jackson-core/2.17.3/com/fasterxml/jackson/core/StreamReadConstraints.html): giới hạn độ sâu, string và number khi đọc JSON bằng streaming parser.
