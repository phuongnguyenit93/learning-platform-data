# Text frame, binary frame và mã hóa payload

> **Chương:** WebSocket  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Trọng tâm:** Phân biệt **TextWebSocketFrame** và **BinaryWebSocketFrame**, lựa chọn encoding payload đúng hợp đồng, xử lý UTF-8, fragmentation, ByteBuf và kiểm thử Netty theo RFC 6455.

WebSocket duy trì một kết nối hai chiều sau bước HTTP Upgrade. Khác với HTTP request/response truyền thống, cả client và server có thể chủ động gửi **message**. Mỗi message được truyền dưới dạng **một hoặc nhiều WebSocket frame**. Việc chọn **Text** hay **Binary** quyết định ý nghĩa của byte payload ở tầng WebSocket, **không** quyết định sẵn cấu trúc dữ liệu nghiệp vụ.

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, kiến thức này kết nối HTTP/1.1 Upgrade, EventLoop, ChannelPipeline, ByteBuf/reference counting, backpressure, TLS và kiểm thử EmbeddedChannel. Mục tiêu là xây dựng client/server bất đồng bộ an toàn, không decode sai UTF-8, không giữ buffer quá lâu và không chặn EventLoop.

**Kết quả học tập:** Sau bài này, bạn có thể:

1. Phân biệt opcode **0x1 Text** và **0x2 Binary** với nội dung message ở tầng ứng dụng.
2. Hiểu byte representation của WebSocket frame, FIN/RSV/opcode, length và masking.
3. Gửi/nhận text UTF-8, JSON text và binary payload được định dạng rõ ràng.
4. Dùng **ByteBuf** để đọc/ghi binary envelope big-endian an toàn, có validation trước allocation.
5. Phân biệt **frame** với **message** khi có continuation, kiểm tra UTF-8 trên toàn message.
6. Cấu hình Netty **WebSocketServerProtocolHandler**, **WebSocketFrameAggregator** và handler ứng dụng.
7. Viết test JUnit 5/EmbeddedChannel cho text, binary, fragmentation, invalid payload và ownership.
8. Đặt giới hạn kích thước, timeout, backpressure, TLS và policy khi dữ liệu không hợp lệ.

## 1. Message và frame trong WebSocket không đồng nghĩa

WebSocket có hai cấp độ:

- **Message:** Đơn vị dữ liệu logic mà ứng dụng muốn gửi, ví dụ một JSON event hoặc một bản ghi sensor.
- **Frame:** Đơn vị trên WebSocket wire format. Một message có thể được gửi trong **một frame** hoặc chia thành **nhiều frame**.

~~~text
Message A (text JSON)                    Message B (binary data)
        |                                        |
        v                                        v
   Text frame (FIN=1)              Binary frame (FIN=0)
                                  Continuation frame (FIN=0)
                                  Continuation frame (FIN=1)
        |                                        |
        +------------------+---------------------+
                           |
                    TCP byte stream
~~~

TCP không giữ ranh giới các lần ghi socket. WebSocket decoder phải khôi phục ranh giới frame từ header của protocol. Khi message bị phân mảnh, ứng dụng cần **tái hợp nhất các fragment** hoặc xử lý theo một state machine streaming đã được thiết kế rõ.

**Phân biệt quan trọng:** BinaryWebSocketFrame không có nghĩa “dữ liệu đã được mã hóa/encrypted”; nó chỉ báo rằng payload là byte tùy ý. Tương tự, TextWebSocketFrame không tự làm nội dung trở thành JSON hợp lệ.

## 2. Text và Binary: opcode và ý nghĩa payload

Theo **RFC 6455**, opcode của data frame gồm **0x1 cho Text** và **0x2 cho Binary**. Text message phải chứa **UTF-8 hợp lệ khi tái hợp nhất toàn message**; Binary message có thể chứa bất kỳ chuỗi byte nào, và cách diễn giải thuộc về ứng dụng.

| Đặc điểm | Text message | Binary message |
| --- | --- | --- |
| Opcode của frame đầu | 0x1 | 0x2 |
| Encoding ở tầng WebSocket | UTF-8 | Không áp đặt |
| Payload thường gặp | Văn bản, JSON, XML, command text | Protobuf, CBOR, hình ảnh, âm thanh, định dạng tự định nghĩa |
| Java Netty class | TextWebSocketFrame | BinaryWebSocketFrame |
| Browser WebSocket API | send(String) | send(Uint8Array / ArrayBuffer / Blob) |
| Validation protocol bắt buộc | UTF-8 cho toàn text message | Cấu trúc binary do ứng dụng quyết định |
| Kích thước | Tính **byte UTF-8**, không phải String.length() | Tính **byte dữ liệu** |
| Bảo mật | Không tự được mã hóa | Không tự được mã hóa |

**Một thông điệp JSON có thể đóng gói thành binary nếu hai bên thỏa thuận**, nhưng khi dùng text frame thì payload phải là UTF-8 hợp lệ. Không thể “đổi loại” bằng cách đặt Content-Type HTTP thông thường sau khi đã Upgrade; phải có **subprotocol, schema hoặc thỏa thuận ứng dụng**.

### Khi nên dùng Text?

- Cần quan sát thủ công bằng công cụ debug.
- Payload tự nhiên là Unicode text hoặc JSON.
- Hệ thống ưu tiên khả năng tương thích và phát triển schema nhanh.
- Chi phí encoding và kích thước JSON chấp nhận được.

### Khi nên dùng Binary?

- Payload vốn là byte: ảnh, âm thanh, file chunk, dữ liệu sensor.
- Có schema nhị phân rõ ràng (Protobuf, MessagePack, CBOR hoặc custom envelope).
- Cần giảm overhead serialization trong các workload đã được benchmark.
- Cần giữ chính xác byte, kể cả 0x00, byte lớn hơn 0x7F hoặc chuỗi không phải UTF-8.

**Không chọn binary chỉ vì “chắc chắn nhanh hơn”.** Byte savings có thể đi kèm phức tạp versioning, triển khai và debug. Đo workload thật: serialization CPU, kích thước wire, heap allocation, latency và giới hạn message.

## 3. HTTP Upgrade chỉ xảy ra ở giai đoạn mở kết nối

Khi client dùng URL ws://host/ws hoặc wss://host/ws, kết nối thường bắt đầu bằng **HTTP/1.1 Upgrade** theo RFC 6455.

~~~http
GET /ws HTTP/1.1
Host: example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: [base64-key]

~~~

Server chấp nhận handshake trả **101 Switching Protocols** cùng các header cần thiết, gồm Sec-WebSocket-Accept được tính từ key theo RFC.

~~~text
TCP / TLS connection
    |
    v
HTTP/1.1 request + Upgrade headers
    |
    +-- không đạt handshake/auth/origin/path --> HTTP error / close
    |
    v
101 Switching Protocols
    |
    v
WebSocket data/control frames
    |
    +-- Text (0x1)
    +-- Binary (0x2)
    +-- Continuation (0x0)
    +-- Ping/Pong/Close
~~~

**Sau khi Upgrade thành công, data messages không còn là HTTP requests.** Vì vậy, không áp dụng máy móc Content-Type, Content-Length hay HttpObjectAggregator để parse payload bên trong WebSocket frame. Lúc này Netty sử dụng frame decoder/encoder do handler WebSocket cung cấp.

Trong môi trường Internet, **wss://** cần TLS và certificate/hostname verification ở phía client. Handshake hợp lệ không đồng nghĩa user có quyền truy cập; cần auth/authz, giới hạn Origin phù hợp đặc biệt với browser, và quota đối với kết nối lâu dài.

## 4. Wire format frame: FIN, RSV, opcode, length, masking

Header frame WebSocket có các thành phần:

~~~text
Byte 0                         Byte 1
+-----+-----------+------------+---+---------------------+
| FIN | RSV1..RSV3|  opcode    | M | 7-bit payload length|
+-----+-----------+------------+---+---------------------+
                                |
                                +-- length=126: thêm 2 byte unsigned
                                +-- length=127: thêm 8 byte unsigned
                                +-- M=1: 4 byte masking key
                                +-- tiếp theo là payload data
~~~

Chi tiết:

| Field | Mục đích |
| --- | --- |
| **FIN (1 bit)** | 1 nếu đây là frame cuối của message |
| **RSV1..RSV3** | Reserved; phải là 0 trừ khi có extension được đàm phán |
| **Opcode (4 bit)** | 0x0 continuation, 0x1 text, 0x2 binary, 0x8 close, 0x9 ping, 0xA pong |
| **MASK (1 bit)** | Có masking key hay không |
| **Payload length (7/16/64 bit)** | Độ dài payload frame, không phải số ký tự Unicode |
| **Masking key** | 4 byte khi MASK=1 |
| **Payload data** | Các byte được truyền, có thể mask hoặc unmask theo vai trò endpoint |

Nếu length là 126, hai byte tiếp theo chứa length unsigned 16-bit. Nếu length là 127, tám byte tiếp theo chứa length unsigned 64-bit, nhưng bit cao nhất phải bằng 0. **Cần giới hạn frame payload length trước khi cấp phát** để tránh client khai báo length rất lớn.

### Ví dụ một text frame không mask: "Hi"

~~~text
81 02 48 69
│  │  └─── UTF-8 bytes của "Hi"
│  └────── 2 byte payload
└──────── FIN=1, opcode=0x1 (Text)
~~~

Nếu payload chứa "Xin chào", bytes UTF-8 gồm:

~~~text
58 69 6E 20 63 68 C3 A0 6F
X  i  n     c  h   à      o
~~~

Trong Java, **String.length()** không phải số byte UTF-8. Hãy mã hóa với StandardCharsets.UTF_8 rồi đo chiều dài byte array/ByteBuf.

### Masking client → server và server → client

RFC 6455 yêu cầu **mọi frame client gửi lên server phải mask**; server gửi về client **không mask**. Masking là phép XOR với key 4 byte, giúp chống một số vấn đề khi dữ liệu đi qua intermediary; **không phải encryption**.

~~~text
payloadWire[i] = payloadOriginal[i] XOR maskingKey[i mod 4]
payloadOriginal[i] = payloadWire[i] XOR maskingKey[i mod 4]
~~~

Netty WebSocket frame decoder/encoder thực hiện masking/unmasking theo vai trò client/server. **Handler ứng dụng nhận ByteBuf payload sau khi decoder đã unmask**, không XOR lại và không tự thêm masking key.

Không bật tùy chọn **allowMaskMismatch** để bỏ qua yêu cầu mask trong server production; điều này nới lỏng tuân thủ chuẩn. Nếu có trường hợp test legacy cần nới, phải ghi nhận đó là ngoại lệ có đánh giá rủi ro.

## 5. Text payload được mã hóa bằng UTF-8

Text message là dãy byte UTF-8. Netty cung cấp **TextWebSocketFrame(String)** để tạo frame text từ Java String.

~~~java
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

ctx.writeAndFlush(new TextWebSocketFrame("Xin chào WebSocket!"));
~~~

Khi nhận, một handler có thể truy cập nội dung text:

~~~java
if (frame instanceof TextWebSocketFrame) {
    TextWebSocketFrame text = (TextWebSocketFrame) frame;
    String content = text.text();
    // Xử lý; không giữ tham chiếu tới frame sau autoRelease.
}
~~~

**text() là API tiện lợi**, nhưng với dữ liệu không tin cậy, WebSocket protocol cần bảo đảm **UTF-8 hợp lệ ở cấp toàn message**. Một decoder chuỗi mặc định có thể thay byte sai bằng ký tự replacement; ứng dụng cần tránh âm thầm coi malformed UTF-8 là message hợp lệ.

### Kiểm tra UTF-8 nghiêm ngặt

~~~java
import io.netty.buffer.ByteBuf;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(ByteBuf bytes)
        throws CharacterCodingException {

    return StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .decode(bytes.nioBuffer(
            bytes.readerIndex(), bytes.readableBytes()))
        .toString();
}
~~~

**Chỉ dùng helper này khi đã có đủ toàn bộ text message.** Một fragment giữa message có thể kết thúc ở giữa multi-byte UTF-8 sequence. Nếu kiểm tra mỗi fragment như một string hoàn chỉnh, ứng dụng có thể từ chối nhầm một message hợp lệ.

Có hai chiến lược:

- Dùng **UTF-8 validator có state qua các fragment** (không tự reset ở mỗi frame).
- Hoặc **aggregate** toàn bộ message trong giới hạn kích thước rồi validate một lần.

Netty 4.1 có cấu hình **withUTF8Validator(true)** trên **WebSocketServerProtocolConfig.Builder**. Với pipeline cấp thấp, có thể dùng **Utf8FrameValidator**. Cần xác minh tính năng trên chính phiên bản Netty triển khai, không thêm validator chồng chéo khi không nắm rõ lifecycle.

### UTF-8 sai và mã đóng 1007

Theo RFC 6455, khi nhận một text message không phải UTF-8 hợp lệ, endpoint phải **fail WebSocket connection**. Close status **1007 (Invalid Payload Data)** là lựa chọn phù hợp khi phản hồi đóng protocol.

~~~text
Text message có bytes: C3 28
C3 báo bắt đầu ký tự UTF-8 hai byte,
28 không phải continuation byte
→ invalid UTF-8
→ fail WebSocket connection (thường close 1007)
~~~

**Không nhầm lẫn UTF-8 validation với text business validation.** Text hợp lệ chứa JSON sai cú pháp vẫn là WebSocket text message hợp chuẩn; đó là lỗi ứng dụng.

### Những trường hợp Unicode dễ bị quên

- Một ký tự có thể chiếm từ 1 đến 4 byte UTF-8.
- Java String sử dụng UTF-16 code units; length/substring không phản ánh số byte trên wire.
- Emoji ngoài BMP thường chiếm hai Java char, nhưng bốn byte UTF-8.
- Hai chuỗi nhìn giống nhau có thể dùng các dạng Unicode normalization khác nhau (ví dụ NFC/NFD); chỉ normalize khi schema yêu cầu.
- UTF-8 bytes của một ký tự có thể nằm ở **hai continuation frames** khác nhau; đó là hợp lệ nếu message sau reassembly có UTF-8 đúng.
- Giới hạn text nên đo bytes UTF-8, và nếu cần có thêm giới hạn ký tự/code point ở tầng ứng dụng.

## 6. Text payload chứa JSON: cần thêm hợp đồng ứng dụng

Ví dụ một JSON text message:

~~~json
{
  "version": 1,
  "type": "chat",
  "requestId": "req-42",
  "payload": {
    "message": "Xin chào"
  }
}
~~~

WebSocket bảo đảm framing và UTF-8 text, **không tự parse JSON**. Ứng dụng phải xác minh:

| Trường hợp | Lớp xử lý |
| --- | --- |
| Payload không phải UTF-8 | WebSocket text validation, fail connection |
| JSON không parse được | Application parser, trả error hoặc close theo hợp đồng |
| version không hỗ trợ | Application schema/versioning |
| type không thuộc tập định nghĩa | Application validation |
| requestId quá dài/trùng request đang chờ | Correlation/state management |
| Array/object lồng sâu, string khổng lồ | Parser limits, memory admission |
| Người dùng không có quyền gửi type đó | Authentication/authorization |
| Message đã gửi thành công nhưng server chưa xử lý | Application ACK/result contract |

~~~mermaid
flowchart TD
    A["WebSocket Text message hoàn chỉnh"] --> B["UTF-8 valid?"]
    B -- "Không" --> X["Fail WS connection, 1007"]
    B -- "Có" --> C["Byte-length limit"]
    C --> D["JSON parse với depth/size limits"]
    D --> E["Schema, version, requestId"]
    E --> F["Authorization & business rule"]
    F --> G["Async xử lý và gửi Text/Binary response"]
    D --> Y["Application error nếu JSON sai"]
~~~

Nếu JSON sai cú pháp nhưng UTF-8 hợp lệ, đó là **application-level error**, không nhất thiết là WebSocket protocol violation. Tùy hợp đồng, client có thể nhận message lỗi dạng JSON hoặc Close frame theo chính sách.

**Không tự viết JSON parser bằng tách chuỗi/dấu phẩy.** Dùng thư viện parser tin cậy, cấu hình giới hạn nesting, total tokens, numeric size, string length và whitelist fields. Hạn chế log payload text chứa thông tin nhạy cảm.

## 7. Binary message: thiết kế một payload envelope rõ ràng

BinaryWebSocketFrame chứa ByteBuf, không gắn charset. Để hai implementation hiểu giống nhau, bài này định nghĩa một protocol nhị phân nhỏ tên **Binary Echo v1** làm ví dụ.

### Wire format payload bên trong BinaryWebSocketFrame

~~~text
Offset    Bytes     Field
0         1         version = 0x01
1         1         messageType = 0x01 request, 0x02 response
2         4         requestId (unsigned 32-bit, big-endian, khác 0)
6         2         dataLength (unsigned 16-bit, big-endian)
8         N         data bytes (0..4096 byte)
~~~

**Payload binary WebSocket = 8-byte envelope + N data bytes**. Tất cả số nhiều byte dùng **network byte order (big-endian)**. Trường dataLength chỉ tính **data bytes**, không tính 8-byte envelope.

Ví dụ requestId = 42, data = ASCII "ABC":

~~~text
01 01 00 00 00 2A 00 03 41 42 43
│  │  └── 42 ──────┘ └3─┘ └ABC───┘
│  └── messageType = 1 (request)
└───── version = 1
~~~

Server echo response bằng cách đổi messageType = 2, giữ nguyên requestId và data:

~~~text
01 02 00 00 00 2A 00 03 41 42 43
~~~

Đây là **payload** của BinaryWebSocketFrame, **chưa gồm WebSocket framing bytes** như FIN/opcode, payload length và masking key. Browser hoặc Netty WebSocket encoder thêm các byte đó.

### Vì sao cần version, length và requestId?

- **version** cho phép decoder từ chối schema không hỗ trợ thay vì đọc sai.
- **messageType** giúp phân biệt request/response khi cả hai hướng dùng Binary.
- **requestId** cho phép ghép response với request khi có nhiều tác vụ in-flight.
- **dataLength** giúp phát hiện payload thiếu/thừa, không tự ăn nhầm byte ở cuối.
- **MAX_DATA_BYTES** bảo vệ heap/direct và tránh tin length do peer khai báo.

Nếu application đã dùng Protobuf/CBOR với schema và framing đủ chặt, không cần sao chép nguyên mẫu envelope này; phải chọn một schema duy nhất được công bố cho cả client và server.

### Không dùng Content-Type/charset để diễn giải binary

Sau Upgrade, WebSocket frame không mang Content-Type HTTP riêng cho từng message. Nếu một kết nối có cả JSON text và Protobuf binary, quy tắc parse phải được xác định từ **opcode và application subprotocol**, không suy đoán bằng byte đầu hoặc bằng HTTP Content-Type đã từng có lúc handshake.

## 8. ByteBuf readerIndex, writerIndex và ownership

Một ByteBuf có:
- **capacity**: vùng lưu trữ có thể sử dụng.
- **readerIndex**: byte bắt đầu vùng dữ liệu đọc được.
- **writerIndex**: byte ngay sau vùng đã ghi.
- **readableBytes()** = writerIndex - readerIndex.

~~~text
0             readerIndex          writerIndex             capacity
|-- discarded --|--- readable bytes ---|--- writable space ---|
~~~

Khi parse binary envelope, **kiểm tra readableBytes trước** và dùng **getUnsignedByte/getUnsignedShort/getUnsignedInt** ở offset tuyệt đối để tránh dịch readerIndex ngoài ý muốn. Không đọc hoặc allocate theo dataLength cho tới khi xác nhận tất cả bounds.

### Ba cách tạo ByteBuf và vòng đời của chúng

| API | Memory behavior | Ownership |
| --- | --- | --- |
| copy() | Tạo buffer độc lập, copy bytes | Caller phải release buffer mới |
| slice() / duplicate() | View chia sẻ underlying storage, **không tự tăng refCnt** | Phải giữ parent sống đúng contract |
| retainedSlice() / retainedDuplicate() | View chia sẻ underlying storage, tăng refCnt | Owner của view phải release |
| Unpooled.wrappedBuffer(byte[]) | Wrap byte array, thường không copy | Quản lý holder/frame ownership theo Netty |
| ctx.alloc().buffer(size) | Cấp phát từ allocator của Channel | Caller release nếu chưa bàn giao outbound |

**SimpleChannelInboundHandler<BinaryWebSocketFrame>** mặc định **autoRelease** inbound frame khi callback trả về. Nếu chỉ đọc đồng bộ và tạo ByteBuf response riêng, không cần retain input. Nếu offload task, phải copy hoặc retain có kế hoạch và release ở mọi đường đi, kể cả timeout/reject/shutdown.

### Lỗi phổ biến

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, BinaryWebSocketFrame frame) {

    ByteBuf bytes = frame.content();

    // SAI: giữ bytes vào queue để worker đọc sau khi callback return.
    queue.add(() -> process(bytes));
    // SimpleChannelInboundHandler autoRelease frame -> bytes có thể hết hạn.
}
~~~

Cách sửa: giới hạn in-flight bytes và task queue, copy các byte nhỏ cần giữ lâu; hoặc retain frame trước khi chuyển ownership cho worker, release ở finally. Với payload lớn, cân nhắc streaming thay vì luôn copy toàn message.

## 9. Frame limit và message limit là hai giới hạn khác nhau

Một peer có thể gửi message lớn dưới dạng nhiều frame nhỏ. Vì vậy, **maxFramePayloadLength** không thay thế **max message length**.

Ví dụ:

~~~text
maxFramePayloadLength = 16 KiB
maxMessageContentLength = 64 KiB

Peer gửi 8 continuation frames, mỗi frame 16 KiB
→ từng frame không vượt 16 KiB
→ tổng message 128 KiB phải bị từ chối theo giới hạn message.
~~~

Netty có **WebSocketFrameAggregator(maxContentLength)** để gom fragmented message; maxContentLength áp dụng cho phần content đã aggregate, còn maxFramePayloadLength áp dụng ở decoder frame. Nếu chọn streaming thay aggregator, tự quản lý byte count/message deadline.

**MaxWebSocketMessage và max application payload cần phân biệt**: Binary Echo v1 chỉ cho phép data tối đa 4.096 byte, dù WebSocket aggregator cho phép message 64 KiB. Từng lớp từ chối đúng mức:
1. WebSocket frame quá lớn → protocol-level close, thường 1009.
2. Fragmented message tổng quá lớn → aggregator hoặc streaming owner reject, thường 1009.
3. Binary envelope declared length lớn hơn 4096 → application-level error hoặc close theo contract.
4. JSON text quá nhiều fields/depth → application validation, dù wire frame hợp lệ.

Ngay cả khi tất cả giới hạn per-Channel đều đúng, nhiều Channel đồng thời giữ message gần ngưỡng vẫn có thể làm cạn memory toàn service. Cần global in-flight budget, giới hạn số kết nối, bounded worker queue và backpressure.

## 10. Java: mã hóa và giải mã Binary Echo v1 bằng ByteBuf

Đây là thành phần ứng dụng **không phụ thuộc WebSocket wire framing**. Nó nhận ByteBuf chứa payload đã được WebSocket decoder giải mask/reassemble, kiểm tra các field và trả về ByteBuf response payload.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;

final class BinaryEchoCodec {
    static final int VERSION = 1;
    static final int REQUEST_TYPE = 1;
    static final int RESPONSE_TYPE = 2;
    static final int HEADER_BYTES = 8;
    static final int MAX_DATA_BYTES = 4096;
    static final int MAX_BINARY_MESSAGE_BYTES =
        HEADER_BYTES + MAX_DATA_BYTES;

    private BinaryEchoCodec() {
    }

    static ByteBuf createResponse(
            ChannelHandlerContext ctx, ByteBuf input) {

        int available = input.readableBytes();
        if (available < HEADER_BYTES) {
            throw new IllegalArgumentException("Binary header truncated");
        }
        if (available > MAX_BINARY_MESSAGE_BYTES) {
            throw new IllegalArgumentException("Binary message too large");
        }

        int base = input.readerIndex();
        int version = input.getUnsignedByte(base);
        int type = input.getUnsignedByte(base + 1);
        long requestId = input.getUnsignedInt(base + 2);
        int length = input.getUnsignedShort(base + 6);

        if (version != VERSION) {
            throw new IllegalArgumentException("Unsupported binary version");
        }
        if (type != REQUEST_TYPE) {
            throw new IllegalArgumentException("Unsupported binary type");
        }
        if (requestId == 0) {
            throw new IllegalArgumentException("requestId cannot be zero");
        }
        if (length > MAX_DATA_BYTES) {
            throw new IllegalArgumentException("Data length exceeds limit");
        }
        if (available != HEADER_BYTES + length) {
            throw new IllegalArgumentException(
                "Binary envelope length mismatch");
        }

        ByteBuf response = ctx.alloc().buffer(HEADER_BYTES + length);
        boolean success = false;
        try {
            response.writeByte(VERSION);
            response.writeByte(RESPONSE_TYPE);
            response.writeInt((int) requestId);
            response.writeShort(length);
            response.writeBytes(input, base + HEADER_BYTES, length);
            success = true;
            return response;
        } finally {
            if (!success) {
                response.release();
            }
        }
    }
}
~~~

### Tại sao kiểm tra theo thứ tự này?

- **readableBytes() >= 8** trước khi đọc offset 0..7.
- **getUnsignedInt()** trả requestId dạng unsigned 32-bit trong long, tránh sai với những ID có bit cao bật.
- **getUnsignedShort()** trả length 0..65535; kiểm tra **<=4096** trước allocation.
- **available == 8 + length** từ chối payload thiếu hoặc có trailing bytes.
- **get...** không dịch readerIndex của inbound ByteBuf; downstream/owner khác không nhận một buffer đã bị đọc nhầm vị trí.
- **writeInt((int) requestId)** ghi lại đúng 32 bit, kể cả ID lớn hơn Integer.MAX_VALUE.
- **response.release()** trong nhánh lỗi khi buffer đã cấp phát nhưng chưa được trả về.

Ví dụ này không tự lưu requestId vào map, không chống duplicate/replay và không hứa xử lý exactly-once; đó là logic ở tầng session/application. Với hệ thống nhiều request in-flight, cần thêm correlation ID management và deadline.

### Round-trip của ví dụ

~~~text
Input data:
01 01 00 00 00 2A 00 03 41 42 43

Output data:
01 02 00 00 00 2A 00 03 41 42 43
~~~

Sự khác biệt duy nhất là **type** đổi từ 1 (request) thành 2 (response). ByteBuffer của application không chứa 0x82 (FIN+Binary opcode) hoặc masking key; đó là trách nhiệm của Netty WebSocket encoder.

## 11. Java: handler xử lý Text và Binary tách biệt

Handler dưới đây nhận **WebSocket message đã được aggregate**. Với text, nó decode UTF-8 strict và phản hồi text. Với binary, nó gọi BinaryEchoCodec rồi tạo BinaryWebSocketFrame mới.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.*;

import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public final class WsEchoHandler
        extends SimpleChannelInboundHandler<WebSocketFrame> {

    static final int MAX_TEXT_BYTES = 8192;

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, WebSocketFrame frame) {

        if (frame instanceof TextWebSocketFrame) {
            handleText(ctx, (TextWebSocketFrame) frame);
            return;
        }
        if (frame instanceof BinaryWebSocketFrame) {
            handleBinary(ctx, (BinaryWebSocketFrame) frame);
            return;
        }

        // WebSocketServerProtocolHandler thường quản lý Ping/Pong/Close;
        // không gửi Pong hoặc Close thêm lần nữa ở đây.
        if (frame instanceof PingWebSocketFrame
                || frame instanceof PongWebSocketFrame
                || frame instanceof CloseWebSocketFrame) {
            return;
        }

        // Không mong đợi ContinuationFrame sau WebSocketFrameAggregator.
        closeWith(ctx, 1002, "Unexpected frame type");
    }

    private void handleText(
            ChannelHandlerContext ctx, TextWebSocketFrame frame) {

        ByteBuf payload = frame.content();
        if (payload.readableBytes() > MAX_TEXT_BYTES) {
            closeWith(ctx, 1009, "Text message too large");
            return;
        }

        final String text;
        try {
            text = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(payload.nioBuffer(
                    payload.readerIndex(), payload.readableBytes()))
                .toString();
        } catch (CharacterCodingException invalid) {
            closeWith(ctx, 1007, "Invalid UTF-8");
            return;
        }

        // Text echo demo: không giữ inbound frame sau callback return.
        ctx.writeAndFlush(new TextWebSocketFrame("echo: " + text))
            .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }

    private void handleBinary(
            ChannelHandlerContext ctx, BinaryWebSocketFrame frame) {

        if (frame.content().readableBytes()
                > BinaryEchoCodec.MAX_BINARY_MESSAGE_BYTES) {
            closeWith(ctx, 1009, "Binary message too large");
            return;
        }

        final ByteBuf responsePayload;
        try {
            responsePayload =
                BinaryEchoCodec.createResponse(ctx, frame.content());
        } catch (IllegalArgumentException badApplicationEnvelope) {
            // 1008 là policy violation của ứng dụng demo.
            // WebSocket framing sai ở decoder có thể dùng close 1002.
            closeWith(ctx, 1008, "Invalid binary envelope");
            return;
        }

        // Ownership của responsePayload được chuyển cho outbound frame.
        ctx.writeAndFlush(new BinaryWebSocketFrame(responsePayload))
            .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }

    private static void closeWith(
            ChannelHandlerContext ctx, int code, String reason) {

        if (!ctx.channel().isActive()) {
            return;
        }
        ctx.writeAndFlush(new CloseWebSocketFrame(code, reason))
            .addListener(ChannelFutureListener.CLOSE);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // Không blocking log hoặc cố gửi thêm data frames khi close.
        ctx.close();
    }
}
~~~

### Giới hạn và giả định của handler

- Handler này **không parse JSON**. Mọi text UTF-8 hợp lệ được echo như chuỗi; production phải dùng schema/JSON parser theo use case.
- Handler **không tự phản hồi Ping/Pong** vì WebSocketServerProtocolHandler đã quản lý control frames theo cấu hình. Nếu thay protocol handler, phải thiết kế rõ owner cho Ping/Pong/Close.
- Handler **không xử lý fragment rời**; WebSocketFrameAggregator đứng trước nó để tái hợp nhất. Nếu bỏ aggregator, cần state machine riêng cho ContinuationWebSocketFrame.
- Close reason phải nằm trong giới hạn control frame và UTF-8 hợp lệ; ví dụ dùng chuỗi ngắn cố định.
- Nếu binary envelope invalid, demo close **1008** theo policy. Một ứng dụng khác có thể trả application-level error binary và giữ kết nối nếu framing vẫn tin cậy.
- Nếu thiết kế có queue/worker, không giữ payload ByteBuf sau channelRead0 mà không copy/retain đúng ownership.
- Các lỗi protocol thấp hơn như **client frame không masked** được WebSocket decoder/protocol handler xử lý, không phải logic echo.

**Phân biệt Close code:** 1002 là lỗi protocol WebSocket, 1007 dữ liệu text không hợp lệ, 1008 policy violation và 1009 message quá lớn. 1006 là trạng thái abnormal closure được quan sát chứ **không được gửi như một Close status code trên wire**.

## 12. Java: server Netty HTTP Upgrade + WebSocket frames

Server dùng Netty 4.1.x với pipeline:

~~~text
HTTP request bytes
  |
  v
HttpServerCodec
  |
  v
HttpObjectAggregator (dành cho HTTP handshake)
  |
  v
WebSocketServerProtocolHandler (Upgrade, frame codec, control frames)
  |
  v
WebSocketFrameAggregator (fragmentation → message)
  |
  v
WsEchoHandler (Text / Binary application)
~~~

Ví dụ server hoàn chỉnh:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.WebSocketFrameAggregator;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolConfig;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;

public final class WsTextBinaryServer {
    static final int MAX_FRAME_BYTES = 16 * 1024;
    static final int MAX_MESSAGE_BYTES = 64 * 1024;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup io = new NioEventLoopGroup();
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, io)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        WebSocketServerProtocolConfig ws =
                            WebSocketServerProtocolConfig.newBuilder()
                                .websocketPath("/ws")
                                .allowExtensions(false)
                                .maxFramePayloadLength(MAX_FRAME_BYTES)
                                .withUTF8Validator(true)
                                .build();

                        channel.pipeline()
                            .addLast("httpCodec",
                                new HttpServerCodec())
                            .addLast("httpAggregator",
                                new HttpObjectAggregator(8192))
                            .addLast("wsProtocol",
                                new WebSocketServerProtocolHandler(ws))
                            .addLast("messageAggregator",
                                new WebSocketFrameAggregator(
                                    MAX_MESSAGE_BYTES))
                            .addLast("application",
                                new WsEchoHandler());
                    }
                });

            Channel server =
                bootstrap.bind("127.0.0.1", 9002)
                         .sync().channel();

            System.out.println(
                "WebSocket listening at ws://127.0.0.1:9002/ws");
            server.closeFuture().sync();
        } finally {
            io.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

**sync() ở ví dụ chỉ chạy trên thread main** để chờ bind và close; không được gọi từ EventLoop callback. Tất cả handler có state (HTTP decoder, WS protocol, aggregator, WsEchoHandler) được tạo **mới theo từng Channel** trong initChannel, không đánh dấu @Sharable tùy tiện.

### Vì sao HTTP aggregator chỉ 8 KiB còn WS aggregator 64 KiB?

**HttpObjectAggregator(8192)** xử lý **HTTP handshake request**, không giới hạn WebSocket data message sau khi Upgrade. **WebSocketFrameAggregator(64 KiB)** giới hạn message đã tái hợp nhất. **maxFramePayloadLength(16 KiB)** giới hạn một frame riêng lẻ. Chúng là **ba scope khác nhau**, không được cộng/đổi tên rồi coi là một global memory cap.

**Khi sử dụng tại production:** Cần bổ sung TLS (SslHandler), authentication và Origin policy trước/ở handshake, handshake deadline, connection limits, global byte budget, rate limit, backpressure, metrics và graceful shutdown.

### Subprotocol và extension

Nếu hai bên muốn cố định format application, sử dụng **Sec-WebSocket-Protocol** trong handshake (ví dụ định danh subprotocol riêng) để client/server cùng đồng ý về schema. Không tự nhận một subprotocol client yêu cầu nếu server không hỗ trợ.

Ví dụ này **không đàm phán extension** bằng allowExtensions(false), nên giả định RSV bits không được sử dụng cho compression. Nếu bật **permessage-deflate**, cần xử lý decompression theo negotiated extension, giới hạn output sau giải nén và kiểm thử memory/CPU. Đừng coi 16 KiB compressed frame là tối đa 16 KiB decompressed message.

## 13. EmbeddedChannel: test Text và Binary application handler

**EmbeddedChannel** cho phép đưa sẵn một WebSocketFrame vào handler và đọc outbound frame mà không mở TCP socket. Những test này tập trung vào application encoding và ByteBuf ownership; **không** tự chứng minh HTTP Upgrade, masking hoặc RSV header của WebSocket encoder.

Các ví dụ dùng **JUnit Jupiter 5** và những class Java ở mục 10–12. Đặt các class cùng package để truy cập BinaryEchoCodec package-private.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufUtil;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.*;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class WsEchoHandlerTest {

    @Test
    void echoesUnicodeTextAsTextFrame() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new WsEchoHandler());

        TextWebSocketFrame request =
            new TextWebSocketFrame("Xin chào");

        try {
            // Handler tiêu thụ inbound, chỉ có response outbound.
            assertFalse(channel.writeInbound(request));
            assertEquals(0, request.refCnt());

            TextWebSocketFrame response = channel.readOutbound();
            assertNotNull(response);
            try {
                assertEquals("echo: Xin chào", response.text());
                assertTrue(response.isFinalFragment());
            } finally {
                response.release();
            }
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void echoesBinaryEnvelopeByteForByte() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new WsEchoHandler());

        byte[] wirePayload = new byte[] {
            0x01, 0x01, 0, 0, 0, 0x2A, 0, 0x03,
            0x41, 0x42, 0x43
        };
        BinaryWebSocketFrame request =
            new BinaryWebSocketFrame(
                Unpooled.wrappedBuffer(wirePayload));

        try {
            assertFalse(channel.writeInbound(request));
            assertEquals(0, request.refCnt());

            BinaryWebSocketFrame response = channel.readOutbound();
            assertNotNull(response);
            try {
                assertArrayEquals(new byte[] {
                    0x01, 0x02, 0, 0, 0, 0x2A, 0, 0x03,
                    0x41, 0x42, 0x43
                }, ByteBufUtil.getBytes(response.content()));
            } finally {
                response.release();
            }
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void unsignedRequestIdRoundTripsWithoutSignLoss() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new WsEchoHandler());

        BinaryWebSocketFrame request =
            new BinaryWebSocketFrame(Unpooled.wrappedBuffer(
                new byte[] {
                    1, 1, (byte) 0x80, 0, 0, 1,
                    0, 1, (byte) 0xFF
                }));

        try {
            channel.writeInbound(request);
            BinaryWebSocketFrame response = channel.readOutbound();
            assertNotNull(response);
            try {
                ByteBuf bytes = response.content();
                assertEquals(0x80000001L,
                    bytes.getUnsignedInt(bytes.readerIndex() + 2));
                assertEquals(0xFF,
                    bytes.getUnsignedByte(bytes.readerIndex() + 8));
                assertEquals(2,
                    bytes.getUnsignedByte(bytes.readerIndex() + 1));
            } finally {
                response.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

### Vì sao test refCnt của request?

**SimpleChannelInboundHandler** nhận ownership của frame inbound và release sau channelRead0. Các test kiểm tra request.refCnt() đã về 0 và **outbound response có buffer độc lập**. Nếu response chứa retained view của inbound nhưng không giữ đúng refCnt, lỗi có thể xuất hiện sau khi callback return.

### Vì sao cần test requestId unsigned?

Một requestId hợp lệ có thể là **0x80000001**, lớn hơn Integer.MAX_VALUE. Dùng **getUnsignedInt()** trên inbound và ghi lại bằng **writeInt((int) value)** vẫn giữ nguyên bốn byte; nếu parse thành signed int rồi từ chối mọi giá trị âm, implementation có thể phá hợp đồng unsigned 32-bit.

## 14. Test dữ liệu không hợp lệ: close 1007, 1008, 1009

Các test tập trung vào **phân loại lỗi đúng tầng**. UTF-8 malformed ở text là lỗi protocol; binary envelope không hợp schema là lỗi policy ứng dụng; message quá dài cần limit trước khi xử lý.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.*;
import org.junit.jupiter.api.Test;

import java.util.Arrays;

import static org.junit.jupiter.api.Assertions.*;

class WsEchoInvalidPayloadTest {

    private static void assertCloseFor(
            WebSocketFrame request, int expectedStatus) {

        EmbeddedChannel channel =
            new EmbeddedChannel(new WsEchoHandler());

        try {
            channel.writeInbound(request);
            CloseWebSocketFrame close = channel.readOutbound();
            assertNotNull(close);
            try {
                assertEquals(expectedStatus, close.statusCode());
            } finally {
                close.release();
            }
            assertEquals(0, request.refCnt());
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void invalidUtf8TextClosesWith1007() {
        TextWebSocketFrame request = new TextWebSocketFrame(
            Unpooled.wrappedBuffer(
                new byte[] {(byte) 0xC3, 0x28}));
        assertCloseFor(request, 1007);
    }

    @Test
    void truncatedBinaryHeaderClosesWith1008() {
        BinaryWebSocketFrame request =
            new BinaryWebSocketFrame(Unpooled.wrappedBuffer(
                new byte[] {1, 1, 0, 0}));
        assertCloseFor(request, 1008);
    }

    @Test
    void inconsistentBinaryLengthClosesWith1008() {
        // length=4 nhưng chỉ còn 3 byte data.
        BinaryWebSocketFrame request =
            new BinaryWebSocketFrame(Unpooled.wrappedBuffer(
                new byte[] {
                    1, 1, 0, 0, 0, 42, 0, 4,
                    0x41, 0x42, 0x43
                }));
        assertCloseFor(request, 1008);
    }

    @Test
    void wrongBinaryVersionClosesWith1008() {
        BinaryWebSocketFrame request =
            new BinaryWebSocketFrame(Unpooled.wrappedBuffer(
                new byte[] {
                    2, 1, 0, 0, 0, 42, 0, 1, 0x41
                }));
        assertCloseFor(request, 1008);
    }

    @Test
    void oversizedTextMessageClosesWith1009() {
        char[] manyChars = new char[WsEchoHandler.MAX_TEXT_BYTES + 1];
        Arrays.fill(manyChars, 'x');
        assertCloseFor(new TextWebSocketFrame(new String(manyChars)), 1009);
    }

    @Test
    void oversizedBinaryMessageClosesWith1009() {
        byte[] tooLarge =
            new byte[BinaryEchoCodec.MAX_BINARY_MESSAGE_BYTES + 1];
        tooLarge[0] = 1;
        tooLarge[1] = 1;
        assertCloseFor(new BinaryWebSocketFrame(
            Unpooled.wrappedBuffer(tooLarge)), 1009);
    }
}
~~~

**Giới hạn của test:** Đây là test **handler-level**, tự tạo WebSocketFrame object và đưa trực tiếp vào WsEchoHandler. Nó không thử decoder phát hiện WebSocket header sai, client không mask hay fragmented control frame. Những lỗi đó cần test protocol codec riêng hoặc socket integration.

## 15. Fragmentation: Text/Binary mở đầu và Continuation theo sau

Trong RFC 6455, một fragmented message gồm:
1. Frame đầu có opcode Text **hoặc** Binary và FIN=0.
2. Zero hoặc nhiều frame với opcode **0x0 Continuation**, FIN=0.
3. Frame cuối có opcode **0x0 Continuation**, FIN=1.

~~~text
Fragmented text "Hello"
[FIN=0 opcode=0x1 payload="Hel"]
[FIN=1 opcode=0x0 payload="lo"]

Fragmented binary payload:
[FIN=0 opcode=0x2 payload=first 5 bytes]
[FIN=1 opcode=0x0 payload=remaining bytes]
~~~

**Một continuation frame không phải một message độc lập.** Không gán ứng dụng type mới cho từng continuation. Khi một message đang được fragment, sender không được xen một **message dữ liệu khác** trước khi kết thúc (trừ khi có extension cho phép multiplexing). Các **control frames** (Ping/Pong/Close) được phép xen vào giữa nhưng bản thân chúng không được fragment.

### WebSocketFrameAggregator làm gì?

Netty có **WebSocketFrameAggregator(maxContentLength)** để tái hợp nhất fragment thành một TextWebSocketFrame hoặc BinaryWebSocketFrame hoàn chỉnh. Những Ping/Pong/Close nằm giữa fragments được **forward**, không được nhập vào payload message. Vì vậy, handler nghiệp vụ phía sau aggregator vẫn phải biết policy về control frames, hoặc đặt protocol handler xử lý chúng trước.

**Không decode UTF-8 mỗi fragment độc lập.** Một byte C3 ở cuối fragment đầu và A9 ở fragment sau tạo thành ký tự é hợp lệ khi ghép. Validator có state hoặc decode sau aggregator mới chính xác.

## 16. EmbeddedChannel: test fragmentation và UTF-8 qua ranh giới frame

~~~java
import io.netty.buffer.ByteBufUtil;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.*;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;

import static org.junit.jupiter.api.Assertions.*;

class WsFragmentationTest {

    @Test
    void textMessageWithUtf8SplitAcrossFramesIsValid() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new Utf8FrameValidator(),
            new WebSocketFrameAggregator(1024),
            new WsEchoHandler());

        // Chữ "é" là C3 A9. Fragment đầu có byte C3 chưa hoàn chỉnh.
        TextWebSocketFrame first = new TextWebSocketFrame(
            false, 0, Unpooled.wrappedBuffer(
                new byte[] {0x68, (byte) 0xC3})); // h + half é
        ContinuationWebSocketFrame last =
            new ContinuationWebSocketFrame(
                true, 0, Unpooled.wrappedBuffer(
                    new byte[] {(byte) 0xA9}));

        try {
            assertFalse(channel.writeInbound(first));
            assertNull(channel.readOutbound());

            assertFalse(channel.writeInbound(last));
            TextWebSocketFrame response = channel.readOutbound();
            assertNotNull(response);
            try {
                assertEquals("echo: hé", response.text());
                assertTrue(response.isFinalFragment());
            } finally {
                response.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void fragmentedBinaryIsParsedAsOneEnvelope() {
        byte[] request = new byte[] {
            1, 1, 0, 0, 0, 42, 0, 3, 65, 66, 67
        };
        EmbeddedChannel channel = new EmbeddedChannel(
            new WebSocketFrameAggregator(1024),
            new WsEchoHandler());

        BinaryWebSocketFrame first = new BinaryWebSocketFrame(
            false, 0, Unpooled.wrappedBuffer(
                Arrays.copyOfRange(request, 0, 5)));
        ContinuationWebSocketFrame last =
            new ContinuationWebSocketFrame(
                true, 0, Unpooled.wrappedBuffer(
                    Arrays.copyOfRange(request, 5, request.length)));

        try {
            assertFalse(channel.writeInbound(first));
            assertNull(channel.readOutbound());
            assertFalse(channel.writeInbound(last));

            BinaryWebSocketFrame response = channel.readOutbound();
            assertNotNull(response);
            try {
                assertArrayEquals(new byte[] {
                    1, 2, 0, 0, 0, 42, 0, 3, 65, 66, 67
                }, ByteBufUtil.getBytes(response.content()));
            } finally {
                response.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

**Tại sao test kiểm tra cả giữa hai fragments?** Nếu handler nghiệp vụ nhận dữ liệu ngay sau fragment đầu và parse header 8 byte, binary envelope sẽ bị báo truncated sai. Với aggregator, chỉ sau continuation cuối mới có đủ một binary message để xử lý.

### Test limit trên tổng message

Một test bổ sung nên đặt WebSocketFrameAggregator(8), gửi text đầu 6 byte với FIN=0 và continuation thêm 4 byte. Mỗi frame đều nhỏ hơn 8 byte nhưng tổng message 10 byte phải bị từ chối. Assert có **TooLongFrameException** hoặc close theo đường policy của phiên bản Netty, không phát application success.

Tương tự, test **frame** payload 16 KiB + 1 phải đi qua WebSocket decoder thực tế, vì handler-level test chỉ kiểm tra message sau decode. Hai test đo hai giới hạn khác nhau.

## 17. Test wire bytes: frame opcode và masking không phải payload schema

Các test ở mục 13–16 tạo WebSocketFrame object. Để xác minh **FIN/opcode/payload length/masking**, cần kiểm tra output của **WebSocket frame encoder**. Ví dụ Netty 4.1 có WebSocket08FrameEncoder; WebSocket13FrameEncoder sử dụng định dạng RFC 6455 tương ứng.

### Test server tạo một Text frame không mask

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufUtil;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.*;
import org.junit.jupiter.api.Test;

import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class WsWireFormatTest {

    private static byte[] drainWire(EmbeddedChannel channel) {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        ByteBuf part;
        while ((part = channel.readOutbound()) != null) {
            try {
                byte[] bytes = ByteBufUtil.getBytes(part);
                out.write(bytes, 0, bytes.length);
            } finally {
                part.release();
            }
        }
        return out.toByteArray();
    }

    @Test
    void textHiHasFinTextOpcodeAndTwoByteLength() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new WebSocket08FrameEncoder(false));

        try {
            assertTrue(channel.writeOutbound(
                new TextWebSocketFrame("Hi")));
            assertArrayEquals(new byte[] {
                (byte) 0x81, 0x02, 'H', 'i'
            }, drainWire(channel));
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void binaryEnvelopeGetsBinaryOpcodeNotTextOpcode() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new WebSocket08FrameEncoder(false));

        byte[] binaryPayload = new byte[] {
            1, 1, 0, 0, 0, 42, 0, 3, 65, 66, 67
        };
        try {
            assertTrue(channel.writeOutbound(
                new BinaryWebSocketFrame(
                    io.netty.buffer.Unpooled.wrappedBuffer(binaryPayload))));

            byte[] encoded = drainWire(channel);
            assertEquals(binaryPayload.length + 2, encoded.length);
            assertEquals(0x82, encoded[0] & 0xff);
            assertEquals(11, encoded[1] & 0x7f);
            assertArrayEquals(binaryPayload,
                java.util.Arrays.copyOfRange(
                    encoded, 2, encoded.length));
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void clientFrameIsMaskedAndDecodesViaXor() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new WebSocket08FrameEncoder(true));

        try {
            assertTrue(channel.writeOutbound(
                new TextWebSocketFrame("Hi")));
            byte[] encoded = drainWire(channel);

            assertEquals(8, encoded.length);
            assertEquals(0x81, encoded[0] & 0xff);
            assertEquals(0x82, encoded[1] & 0xff); // MASK=1, length=2
            assertEquals('H',
                (encoded[6] ^ encoded[2]) & 0xff);
            assertEquals('i',
                (encoded[7] ^ encoded[3]) & 0xff);
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

**Tại sao helper drainWire có vòng lặp?** Netty có thể phát nhiều ByteBuf cho một frame outbound tùy kích thước và tối ưu buffer; test không nên mặc định mọi response được encode thành đúng một ByteBuf.

Vì masking key của client được chọn cho từng frame, test client-masked **không assert cố định toàn bộ wire bytes**. Thay vào đó, kiểm tra MASK bit, chiều dài, bốn byte masking key và kết quả unmask theo phép XOR. Server outbound **không có MASK bit**.

### Decoder phải chặn client gửi frame không mask

Một test protocol độc lập có thể tạo **WebSocket08FrameDecoder(true, false, 1024)** rồi đưa vào wire bytes của một text frame không masked. Decoder ở server-side phải từ chối vì client bắt buộc mask. Test này thuộc **wire decoder**, không phải WsEchoHandler ở tầng ứng dụng.

## 18. Browser client: String là Text, ArrayBuffer là Binary

Browser WebSocket API chọn frame type dựa trên kiểu dữ liệu truyền vào send. Khi gửi JavaScript String, browser tạo text message. Khi gửi ArrayBuffer, Uint8Array hoặc Blob, browser tạo binary message.

~~~javascript
const socket = new WebSocket("ws://127.0.0.1:9002/ws");

// Nhận binary dưới dạng ArrayBuffer thay vì Blob.
socket.binaryType = "arraybuffer";

socket.addEventListener("open", () => {
  socket.send("Xin chào");

  // Payload binary: version=1, type=1, requestId=42, length=3, "ABC".
  const payload = new ArrayBuffer(11);
  const view = new DataView(payload);
  view.setUint8(0, 1);
  view.setUint8(1, 1);
  view.setUint32(2, 42, false); // false = big-endian.
  view.setUint16(6, 3, false);
  new Uint8Array(payload, 8).set([65, 66, 67]);

  socket.send(payload);
});

socket.addEventListener("message", (event) => {
  if (typeof event.data === "string") {
    console.log("Text response:", event.data);
    return;
  }

  if (!(event.data instanceof ArrayBuffer)) {
    console.log("Unexpected binary representation");
    return;
  }

  const view = new DataView(event.data);
  if (view.byteLength < 8) {
    console.error("Short binary response");
    return;
  }

  const version = view.getUint8(0);
  const type = view.getUint8(1);
  const requestId = view.getUint32(2, false);
  const count = view.getUint16(6, false);

  if (version !== 1 || type !== 2 || requestId !== 42 ||
      count > 4096 || view.byteLength !== 8 + count) {
    console.error("Malformed binary response");
    return;
  }

  const bytes = new Uint8Array(event.data, 8, count);
  console.log("Binary response:", requestId, bytes);
});

socket.addEventListener("error", () => {
  console.error("WebSocket transport error");
});

socket.addEventListener("close", (event) => {
  console.log("Closed:", event.code, event.reason);
});
~~~

### Những lưu ý quan trọng

- **socket.binaryType = "arraybuffer"** chỉ quyết định cách browser biểu diễn **binary data nhận về**; không tự thay đổi message type gửi đi.
- **DataView.setUint32 / setUint16 với littleEndian=false** ghi big-endian đúng hợp đồng Binary Echo v1.
- Browser tự mask frame client → server; không tự XOR payload trong JavaScript.
- Sự kiện **message** chỉ có sau khi browser đã reassemble text/binary message; browser không expose từng continuation frame bằng API WebSocket tiêu chuẩn.
- Không gửi request khi **readyState** không OPEN; khi đóng phải hủy pending application promises/timers.
- Thuộc tính **bufferedAmount** đo bytes đã queue để gửi từ browser; không nên send vô hạn nếu peer chậm.
- Trang HTTPS nên dùng **wss://**, không dùng ws:// gây mixed-content/security restrictions.

### Text JSON bằng browser

~~~javascript
socket.send(JSON.stringify({
  version: 1,
  type: "chat",
  requestId: "req-42",
  payload: { message: "Xin chào" }
}));
~~~

Đây là **Text message** vì send nhận String. WebSocket không tự thêm Content-Type application/json vào từng frame. Hai đầu cần thỏa thuận rằng những text messages trên kết nối này chứa JSON schema v1.

## 19. Control frames: Ping, Pong và Close không phải application data

Các opcode **0x8 Close**, **0x9 Ping**, **0xA Pong** là **control frames**. Chúng có đặc tính khác data frames:

- Control frame không được phân mảnh; FIN phải bằng 1.
- Payload control frame tối đa **125 bytes**.
- Ping có thể chứa application data nhỏ; Pong trả về đúng payload Ping tương ứng theo RFC.
- Close có status code hai byte (nếu có) và reason UTF-8 tùy chọn; reason không phải arbitrary binary.
- Sau khi gửi Close frame, endpoint không được gửi thêm data frames.
- Control frames có thể xuất hiện giữa những fragment của một text/binary message.

**WebSocketServerProtocolHandler** trong pipeline mẫu quản lý Ping/Pong/Close theo cấu hình. Không viết một Ping responder khác phía sau nó rồi tạo hai Pong. Khi kiểm thử handler application độc lập, một PingWebSocketFrame có thể đi tới WsEchoHandler vì không có protocol handler đứng trước; đó không phải mô hình socket thực tế hoàn chỉnh.

### Không nhầm Ping/Pong với ACK nghiệp vụ

Một Pong chỉ báo hành vi ở tầng WebSocket; nó không chứng minh server đã parse JSON, ghi database hay hoàn thành request. Nếu ứng dụng cần xác nhận xử lý, định nghĩa **application ACK** trong text/binary schema, chứa requestId hoặc correlation ID.

### Close status thường dùng

| Code | Ý nghĩa | Khi nào phù hợp |
| --- | --- | --- |
| 1000 | Normal Closure | Kết thúc có chủ đích |
| 1001 | Going Away | Peer rời khỏi / shutdown |
| 1002 | Protocol Error | Vi phạm WebSocket framing/opcode |
| 1003 | Unsupported Data | Loại dữ liệu không hỗ trợ |
| 1007 | Invalid Payload Data | Text message không phải UTF-8 hợp lệ |
| 1008 | Policy Violation | Vi phạm policy ứng dụng |
| 1009 | Message Too Big | Message vượt giới hạn |
| 1011 | Internal Error | Server không hoàn thành do lỗi bất ngờ |
| 1006 | Abnormal Closure | **Không được gửi trên wire**; mã quan sát phía client |

Trong hệ thống production, ưu tiên **close handshake** đúng protocol và có deadline force-close khi peer không hợp tác. Ví dụ WsEchoHandler đơn giản hóa bằng listener CLOSE sau khi gửi Close frame; nó minh họa status code và cleanup, không thay thế một lifecycle manager hoàn chỉnh cho mọi tình huống.

## 20. Fragment streaming: khi nào không nên dùng aggregator?

**WebSocketFrameAggregator** phù hợp khi toàn message đủ nhỏ và có giới hạn rõ ràng. Nhưng upload file/chunk video lớn có thể khiến mỗi kết nối giữ một message lớn trong memory tới khi fragment cuối đến.

Với dữ liệu streaming, thay vì gom toàn bộ:
1. Theo dõi **loại message hiện tại** (Text/Binary) và trạng thái **đang fragment** theo từng Channel.
2. Đếm tổng byte đã nhận; từ chối trước khi vượt quota.
3. Với binary, có thể xử lý stream theo chunk mà không copy mọi fragment vào một ByteBuf lớn.
4. Với text, UTF-8 decoder phải giữ **state giữa fragment**; không decode một fragment dở dang thành String hoàn chỉnh.
5. Cho phép control frames xen giữa theo RFC; không gộp Ping/Pong/Close vào data.
6. Reset state và release mọi retained buffers ở **Last Continuation**, **Close**, **channelInactive** và **exceptionCaught**.
7. Đặt deadline kết thúc message và tạm dừng nguồn đọc nếu downstream không theo kịp.

~~~text
Channel A:
  Binary FIN=0 -> beginMessage(type=Binary)
  Cont   FIN=0 -> countBytes + processChunk
  Ping   FIN=1 -> handled by WS protocol, state Binary vẫn còn
  Cont   FIN=1 -> processChunk + completeMessage

Channel B:
  Text   FIN=0 -> beginTextUtf8Decoder
  Cont   FIN=1 -> finishUtf8Validation + completeMessage
~~~

**Không để state của Channel A chảy sang Channel B.** Decoder/handler có state nên được tạo riêng mỗi Channel, hoặc lưu state trong Channel Attribute có ownership rõ ràng. Không đánh dấu @Sharable cho một handler lưu currentMessage và currentBytes bằng instance fields.

Trong hệ thống streaming production, cần thiết kế idempotent cleanup, quota và backpressure riêng cho từng message. Một fragment nhỏ có thể giữ backing ByteBuf lớn nếu dùng retainedSlice; cân nhắc copy phần dữ liệu cần tồn tại lâu.

## 21. Nén payload: khác biệt giữa encoding và compression

**Text/Binary là loại payload ở tầng WebSocket**. Compression là một vấn đề khác: có thể xảy ra trước khi ứng dụng gửi dữ liệu (application compression) hoặc qua **permessage-deflate extension** được đàm phán ở bước handshake.

| Lớp | Ví dụ | Rủi ro |
| --- | --- | --- |
| Text encoding | String → UTF-8 bytes | Sai Unicode/UTF-8, số byte lớn hơn số ký tự |
| Application schema | JSON, Protobuf, CBOR | Version không khớp, object graph lớn |
| Application compression | gzip/custom binary block | Decompression bomb, limit sau giải nén |
| WebSocket extension | permessage-deflate | RSV bits, context takeover, memory/CPU tăng |
| Transport security | TLS trong wss:// | Handshake/native buffers, không thay schema validation |

Ví dụ **BinaryWebSocketFrame chứa gzip bytes** vẫn chỉ là một binary message; server chỉ giải nén nếu **application contract** quy định. Không tự đoán gzip qua magic rồi giải nén nội dung không tin cậy mà thiếu limit.

Nếu bật permessage-deflate:
- Chỉ sử dụng extension khi hai bên đã đàm phán trong handshake.
- Tôn trọng RSV bits và extension handler, không tự diễn giải frame raw.
- Giới hạn **decompressed bytes**, không chỉ frame compressed bytes.
- Giới hạn số message đồng thời, CPU, thời gian xử lý và bộ nhớ compressor/decompressor.
- Kiểm thử payload nén rất nhỏ nhưng nở rất lớn.
- Đánh giá rủi ro side-channel khi nén nội dung bí mật cùng nội dung do attacker kiểm soát.

Ví dụ server của bài cố ý chọn **allowExtensions(false)** để dễ quan sát payload và không đưa nén vào thuật toán echo.

## 22. WebSocket lâu dài: backpressure và global memory

WebSocket thường duy trì kết nối lâu, trong khi client có thể đọc response chậm hoặc không đọc. Nếu server liên tục gọi **writeAndFlush** mà không kiểm soát số message, outbound ByteBuf có thể tích lũy.

### Phối hợp các giới hạn

| Chỉ báo / giới hạn | Bảo vệ điều gì? | Không bảo vệ điều gì? |
| --- | --- | --- |
| maxFramePayloadLength | Một frame quá lớn | Nhiều fragment cộng lại |
| WebSocketFrameAggregator maxContentLength | Tổng payload message đã aggregate | Tổng mọi Channel |
| MAX_DATA_BYTES | Binary Echo application data | Header/memory của handshake, socket/TLS |
| Connection limit | Số Channel nền | Bytes/requests in-flight mỗi Channel |
| Global byte budget | Tổng dữ liệu ứng dụng đã admission | Bytes chưa accounting, allocator pool |
| WriteBufferWaterMark | Channel outbound pending writes theo Netty | Worker queues và app caches |
| Bounded executor queue | Số task chờ xử lý | Payload size mỗi task |
| Request/message deadline | Giữ tài nguyên quá lâu | Burst ngay trước deadline |

### Theo dõi writability

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (!ctx.channel().isWritable()) {
        // Giảm/tạm dừng producer phát response outbound.
    } else {
        // Cân nhắc resume nếu quotas khác cũng còn.
    }
    ctx.fireChannelWritabilityChanged();
}
~~~

Đây là callback handler minh họa. Channel.isWritable phụ thuộc cấu hình outbound watermarks; nó **không đo toàn bộ** bộ nhớ giữ bởi ByteBuf trong task queue, aggregator hoặc application map.

### AUTO_READ không phải lệnh giải phóng bộ nhớ

Có thể tạm ngừng auto-read khi downstream quá tải:

~~~java
// Thực hiện trên executor phù hợp của Channel.
ctx.channel().config().setAutoRead(false);

// Khi quota đã được trả và Channel vẫn hoạt động:
if (ctx.channel().isActive() && canResume()) {
    ctx.channel().config().setAutoRead(true);
}
~~~

**canResume()** là policy ứng dụng (quy tắc quota/worker/timer), không phải API Netty có sẵn. Không tắt AUTO_READ mà quên signal resume. Tạm dừng inbound không release những WebSocket frames đang được application giữ, và không lập tức loại bỏ dữ liệu trong TCP receive buffer của kernel.

### Số lượng kết nối và quota đồng thời

Ngay cả nếu mỗi message tối đa 64 KiB, hàng nghìn Channel đang aggregate gần mức đó có thể gây memory pressure lớn. Cần quota tổng tiến trình, giới hạn kết nối, deadline fragment completion, thống kê active message count và rejected requests. Với workload có burst, chỉ giới hạn per-connection là chưa đủ.

### Client JavaScript cũng phải quan sát backlog

Browser cung cấp **WebSocket.bufferedAmount** để ước lượng bytes đang chờ gửi. Application không nên gọi send trong vòng lặp vô hạn khi bufferedAmount đang tăng. Đặt ngưỡng/drop policy phù hợp loại dữ liệu, ví dụ telemetry cho phép bỏ mẫu có thể xử lý khác command cần delivery.

## 23. Bảo mật của text/binary WebSocket

**Handshake thành công chưa phải authorization cho mọi message**. Cần phân biệt ba ranh giới:

1. **Transport:** TLS, certificate validation, chống downgrade; wss://.
2. **Session/handshake:** Origin policy (đặc biệt browser), authentication, session expiry, subprotocol selection.
3. **Application message:** schema version, type, requestId, authorization mỗi operation, quota, rate limit, input validation.

### Origin không phải authentication

Trình duyệt gửi **Origin** trong WebSocket handshake để server cân nhắc cross-origin policy. Server nên kiểm tra allowlist Origin theo kiến trúc ứng dụng. Tuy nhiên, non-browser client có thể tự đặt Origin tùy ý, nên **không coi Origin là bằng chứng danh tính**. Browser WebSocket API cũng không tự áp dụng Same-Origin Policy như fetch CORS cho một endpoint WebSocket; vì vậy server-side Origin/CSRF-like policy rất quan trọng nếu sử dụng cookie auth.

### Những input phải từ chối

- WebSocket frame client không mask hoặc có reserved opcode/RSV chưa được hỗ trợ.
- Text message malformed UTF-8; close 1007.
- Text/JSON payload vượt quota, nesting sâu, trường bất thường.
- Binary envelope thiếu header, length sai, version/type không hỗ trợ.
- ByteBuf có dataLength không khớp số byte thực có.
- Message fragmented chưa kết thúc nhưng giữ tài nguyên quá lâu.
- Control frame bị fragment hoặc payload dài hơn 125 bytes.
- Compression output vượt giới hạn; payload nở quá lớn.
- Client không có quyền gửi operation dù đã hoàn tất handshake.

**Đừng log toàn bộ text hoặc binary payload không tin cậy**, nhất là dữ liệu user, token, file, ảnh. Log loại frame, kích thước, message type, connection/session ID, status close, nguyên nhân từ chối đã chuẩn hóa và thời gian xử lý.

## 24. Integration test: xác minh browser, TCP, TLS và protocol handler

EmbeddedChannel rất tốt để test handler/fragment ownership nhưng không kiểm tra được toàn bộ HTTP Upgrade hoặc môi trường socket thật.

| Kịch bản | Cách thử | Kỳ vọng |
| --- | --- | --- |
| Browser gửi String | new WebSocket + send String | Server nhận TextWebSocketFrame |
| Browser gửi ArrayBuffer | DataView big-endian + send ArrayBuffer | Server nhận BinaryWebSocketFrame |
| Browser nhận binary | binaryType=arraybuffer | Bytes khớp Binary Echo v1 |
| Text có emoji | UTF-8 multi-byte | Echo đúng Unicode |
| Text UTF-8 sai | WebSocket client cấp thấp cố gửi malformed bytes | Close 1007/connection fail |
| Client unmasked frame | Raw TCP sau Upgrade | Server decoder reject |
| Fragment text UTF-8 | Text FIN=0 + Continuation FIN=1 | Message hợp lệ sau reassembly |
| Interleaved Ping | Ping giữa data fragments | Pong đúng, không làm sai data message |
| Binary length sai | Version/type/length mismatch | Application reject, không mất đồng bộ |
| Message quá lớn | Nhiều continuation fragments | Giới hạn total message |
| Client đọc chậm | Ngừng nhận response | Watermark/backpressure, không queue vô hạn |
| TLS | wss:// với certificate hợp lệ | Handshake/frames đúng qua SslHandler |
| Ngắt giữa message | Close TCP trước continuation cuối | Không xử lý thành công, cleanup quota |
| Reverse proxy | Browser → proxy → Netty | Upgrade headers/timeout đúng, không buffer vô hạn |
| Nhiều kết nối đồng thời | Load test nhiều WebSocket sessions | Global limits, latency và memory ổn định |

**Không thể ép TCP mỗi write bằng một channelRead.** Để kiểm tra chính xác mọi điểm cắt, dùng EmbeddedChannel với frame objects hoặc protocol decoder ở wire level. Integration test kiểm chứng semantics end-to-end và lifecycle connection.

### HandshakeComplete là mốc chính xác để bắt đầu giao tiếp

Netty WebSocketServerProtocolHandler phát event báo handshake thành công. Một handler có thể lắng nghe:

~~~java
@Override
public void userEventTriggered(
        ChannelHandlerContext ctx, Object evt) throws Exception {
    if (evt instanceof WebSocketServerProtocolHandler.HandshakeComplete) {
        // Connection đã được Upgrade; có thể gửi data frames
        // nếu application policy cho phép.
        handshakeMetric.increment();
    }
    ctx.fireUserEventTriggered(evt);
}
~~~

Đoạn trên là trích đoạn handler: **handshakeMetric** đại diện cho metric counter của ứng dụng. Không gửi WebSocketFrame trước khi handshake thành công; trước 101, Channel còn hoạt động trong giao thức HTTP.

### TLS, proxy và message size

Proxy có thể timeout WebSocket connection nhàn rỗi, giới hạn frame hoặc message khác backend, và thay đổi cách buffer dữ liệu. Cấu hình keepalive/idle close và max payload phải thống nhất qua các hop. Ping/Pong có thể giúp quan sát liveness nhưng không thay thế deadline ứng dụng.

## 25. Chẩn đoán các lỗi thường gặp khi mã hóa payload

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Browser nhận Blob thay vì ArrayBuffer | binaryType mặc định là blob | Đặt binaryType=arraybuffer trước khi nhận |
| Binary payload được server parse như UTF-8 | Handler nhầm Binary thành Text | Kiểm tra instanceof/opcode, schema rõ |
| Text chứa dấu tiếng Việt bị lỗi | Charset không thống nhất, decode từng fragment | Dùng UTF-8 toàn message, test split multi-byte |
| JSON hợp lệ nhưng server báo unsupported | Thiếu/khác version hoặc type | Công bố schema application và test field |
| Binary requestId biến thành số âm | Dùng readInt cho unsigned field | Dùng getUnsignedInt và long |
| Binary message nhận sai length | Nhầm big-endian/little-endian hoặc length gồm header | Dùng DataView littleEndian=false và getUnsignedShort |
| Payload thiếu 1 byte làm decoder đọc vượt | Không so sánh readableBytes với header+length | Validate trước khi get/read/copy |
| Echo ByteBuf gây IllegalReferenceCountException | Giữ input sau SimpleChannelInboundHandler autoRelease | Tạo output riêng hoặc retain/copy có ownership |
| Memory tăng dù mỗi frame nhỏ | Nhiều continuation trong cùng message / nhiều Channel | Message limit, deadline, global budget |
| Hai Pong cho một Ping | Hai handler cùng quản lý control frame | Chọn duy nhất owner ở protocol layer |
| Invalid text không bị close | Chỉ dùng text() với decoder thay thế byte sai | UTF-8 validator strict và test 1007 |
| Text frame bị coi là message hoàn chỉnh sớm | Chưa kiểm tra FIN/Continuation | WebSocketFrameAggregator hoặc state machine |
| Client raw TCP gửi unmasked bị chặn | RFC yêu cầu client mask | Dùng WebSocket client chuẩn, không nới mask mismatch |
| 1009 khi gửi upload lớn | Max frame hoặc max message vượt | Tách/stream chunk theo contract, tăng quota chỉ sau profiling |
| Server trả text khi browser mong binary | Application dùng sai frame constructor | Dùng BinaryWebSocketFrame cho binary payload |
| Data sau Close bị mất | Gửi thêm frame khi đang closing | Dừng producer, quản lý close handshake |
| WebSocket không kết nối khi chạy HTTPS | Gọi ws:// từ secure context | Dùng wss:// với TLS hợp lệ |
| Proxy timeout khi idle | Idle timeout khác nhau giữa các hop | Cấu hình heartbeat/policy và deadline |
| CPU tăng sau bật compression | permessage-deflate, high compression ratio | Giới hạn decompressed bytes, kiểm tra negotiation |
| Một lỗi message làm toàn Channel lỗi | Không phân loại protocol vs app error | Text-invalid fail WS; app error theo subprotocol |

### Khác biệt giữa wire error, schema error và business error

~~~text
1. RFC 6455 frame không hợp lệ
   → WebSocket decoder/protocol handler xử lý, thường close 1002.

2. Text không phải UTF-8 hợp lệ
   → close 1007, không chuyển sang String có replacement.

3. Binary envelope có version/type/length sai
   → application error hoặc close 1008/1003 theo contract.

4. JSON đúng format nhưng thiếu quyền hoặc dữ liệu sai nghiệp vụ
   → application error message/response, không tự động close socket.

5. Outbound write thất bại hoặc peer mất kết nối
   → cleanup/fail pending requests, không gửi thêm error frame bừa bãi.
~~~

## 26. Checklist thiết kế và code review

Trước khi triển khai WebSocket text/binary trên Netty, trả lời các câu hỏi:

1. Client và server đã thỏa thuận **Text UTF-8** hay **Binary** cho từng message type chưa?
2. Nếu dùng JSON, có version, type, requestId, giới hạn schema và parser không?
3. Nếu dùng binary, có bảng offset, field size, unsigned/signed, byte order và test vectors không?
4. Tất cả số byte đều dùng **readableBytes** và xác thực bounds trước allocation/parse chưa?
5. UTF-8 được validate trên **message sau reassembly**, không phải từng fragment độc lập chứ?
6. Có phân biệt opcode WebSocket (Text/Binary) và application messageType không?
7. Client có mask mọi frame đi lên server và server không mask frame trả xuống không?
8. RSV bits chỉ được dùng sau extension negotiation hay không?
9. Control frames có đúng **FIN=1**, payload tối đa 125 bytes và owner xử lý duy nhất không?
10. Có giới hạn **frame**, **message**, **application payload** và **global in-flight bytes** riêng không?
11. Có deadline cho fragmented message và kết nối idle/handshake không?
12. Handler có state được tạo riêng mỗi Channel hoặc lưu state an toàn không?
13. Mỗi ByteBuf được retain/release/bàn giao đúng một lần, kể cả error và shutdown không?
14. Có kiểm thử EmbeddedChannel cho Text, Binary, Unicode, unsigned ID, malformed và fragmentation không?
15. Có kiểm thử wire encoder để xác nhận opcode/mask, không chỉ test frame object không?
16. Có test socket thật qua browser, TLS và reverse proxy không?
17. Có quan sát **Channel.isWritable**, write failures, queue depth và bufferedAmount phía browser không?
18. Có phân loại close status 1000/1002/1007/1008/1009 đúng protocol không?
19. Có kiểm tra Origin, authentication, authorization và chống abuse cho connections lâu dài không?
20. Có giới hạn decompression, heap/direct memory, CPU và message rate không?

## 27. Bài tập thực hành và câu hỏi tự đánh giá

1. Vì sao TextWebSocketFrame chứa JSON không có nghĩa Netty tự parse JSON?
2. Chuỗi "Xin chào" có bao nhiêu byte UTF-8? Giải thích vì sao Java String.length() có thể khác.
3. Một binary frame chứa bytes FF 00 80. Điều đó có hợp lệ ở tầng WebSocket không? Nếu gửi như Text thì sao?
4. Phân biệt **frame payload length**, **message length** và **binary envelope dataLength**.
5. Tại sao dùng getUnsignedInt thay vì getInt cho requestId unsigned 32-bit?
6. Vẽ byte layout của Binary Echo v1 với requestId = 255 và data = 00 FF.
7. Nếu dataLength khai báo 5 nhưng chỉ có ba byte data, decoder nên từ chối ở bước nào?
8. Nếu Text có byte C3 ở fragment đầu và A9 ở continuation cuối, có được coi là UTF-8 hợp lệ không? Vì sao?
9. Vì sao ping có thể xuất hiện giữa hai data fragments mà không làm message kết thúc?
10. Một connection gửi 100 continuation frames, mỗi frame 1 KiB. maxFramePayloadLength 2 KiB có đủ ngăn message 100 KiB không?
11. Browser gửi ArrayBuffer nhưng server đọc bằng text() rồi gặp replacement characters. Lỗi thiết kế nằm ở đâu?
12. Nếu một client gửi frame không mask, server có cần chấp nhận nếu payload là JSON hợp lệ không?
13. Vì sao masking không cung cấp confidentiality như TLS?
14. Trong EmbeddedChannel, khi nhận BinaryWebSocketFrame, làm sao xác minh inbound reference count đã được release đúng?
15. Khi message bị từ chối, có nên luôn đóng connection không? Phân biệt protocol violation và application validation.
16. Thiết kế test ByteBuf có **readerIndex khác 0** để phát hiện codec giả định payload bắt đầu tại index 0.
17. Tạo test coalescing nhiều wire frames khác nhau bằng encoder/decoder Netty cấp thấp.
18. Nếu bật permessage-deflate, có thể dùng compressed length làm quota memory duy nhất không?
19. Gửi video stream theo nhiều fragments có nên dùng WebSocketFrameAggregator 500 MiB? Thiết kế cách streaming thay thế.
20. Khi Channel.isWritable chuyển false, cần dừng nguồn tạo outbound response như thế nào để không tích lũy queue?
21. Nếu server đổi binary envelope version 1 sang version 2, bạn sẽ làm subprotocol negotiation và golden-vector compatibility tests ra sao?
22. Nếu client đã gửi Close frame, tại sao không được gửi thêm business data frames?
23. Một Pong có phải là xác nhận DB commit không? Hãy thiết kế application ACK cho Binary Echo v1.
24. Giải thích vì sao các test tạo WebSocketFrame object không kiểm tra masking; cần test tầng nào?
25. Xây dựng load test nhiều Channel đang fragment và client đọc chậm; liệt kê metric quan sát.

## 28. Tài liệu tham khảo và tổng kết

- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455): frame format, opcodes, fragmentation, masking, UTF-8 validity, control frames và close handshake.
- [Netty 4.1 — WebSocketServerProtocolHandler](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketServerProtocolHandler.html): handshake, Ping/Pong/Close và chuyển Text/Binary tới handler sau.
- [Netty 4.1 — WebSocketServerProtocolConfig.Builder](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketServerProtocolConfig.Builder.html): maxFramePayloadLength, UTF-8 validator, extension, handshake timeout và các tùy chọn.
- [Netty 4.1 — TextWebSocketFrame](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/TextWebSocketFrame.html): constructors và UTF-8 text payload.
- [Netty 4.1 — BinaryWebSocketFrame](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/BinaryWebSocketFrame.html): ByteBuf payload và reference counting.
- [Netty 4.1 — ContinuationWebSocketFrame](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/ContinuationWebSocketFrame.html): fragmented message.
- [Netty 4.1 — WebSocketFrameAggregator](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketFrameAggregator.html): tái hợp nhất message trong giới hạn maxContentLength.
- [Netty 4.1 — WebSocket08FrameEncoder](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocket08FrameEncoder.html): encode wire bytes có/không masking.
- [Netty 4.1 — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html): test inbound/outbound pipeline trong memory.
- [Netty — Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html): ownership, retain/release và leak detection.

Các đoạn code và test dùng API Netty **4.1.x** và JUnit 5. Khi chạy thực tế, cần xác minh chính xác phiên bản Netty dependency, cấu hình protocol handler và schema ứng dụng; worker chưa chạy Gradle/test hay Content QA chuyên môn trong STEP 4.

**Ghi nhớ:** TextWebSocketFrame mang **UTF-8 text message**; BinaryWebSocketFrame mang **bytes tùy ý** do ứng dụng định nghĩa format. Frame và message có thể khác nhau khi fragmentation, nên UTF-8 phải được kiểm tra trên **toàn message**, binary length phải được validate trước khi đọc/cấp phát, và mask/unmask thuộc WebSocket codec chứ không thuộc application payload. Hãy dùng **Netty protocol handler + message aggregator hoặc streaming state machine**, giới hạn frame/message/global concurrency, quản lý ByteBuf ownership đúng và kiểm thử cả WebSocketFrame object lẫn wire bytes. Đó là nền tảng để gửi nhận text/binary ổn định và an toàn trên kết nối Netty bất đồng bộ.
