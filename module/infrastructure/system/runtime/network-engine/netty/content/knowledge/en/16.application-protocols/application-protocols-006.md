# Mã hóa payload và lựa chọn serialization

## 1. Từ object trong ứng dụng tới byte trên mạng

Một dịch vụ Netty nhận lệnh thanh toán từ client. Trong Java, lệnh có thể được biểu diễn bằng object:

```java
public record PaymentCommand(
    long requestId,
    String accountId,
    long amountMinor,
    String currency
) {}
```

Nhưng TCP và UDP không truyền object Java. Chúng truyền byte. Trước khi gửi, ứng dụng phải chuyển object thành chuỗi byte theo quy tắc thống nhất; phía nhận phải hiểu cùng quy tắc để tái tạo dữ liệu và kiểm tra ý nghĩa.

- **Encoding (mã hóa dữ liệu):** biểu diễn dữ liệu thành byte, ví dụ UTF-8 hoặc Base64.
- **Serialization (tuần tự hóa):** biến cấu trúc dữ liệu/object thành biểu diễn có thể lưu hoặc truyền, ví dụ JSON, Protocol Buffers, CBOR, MessagePack hoặc Avro.

Hai khái niệm có phần giao nhau nhưng không đồng nghĩa. JSON là định dạng serialization văn bản; UTF-8 là cách mã hóa ký tự thành byte. JSON UTF-8 vẫn cần framing để receiver biết message kết thúc ở đâu.

Bài **“Mã hóa payload và lựa chọn serialization”** thuộc chương **Giao thức ứng dụng** của mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**. Mô-đun này xây dựng client/server mạng bất đồng bộ với Netty, giúp người học hiểu EventLoop, Channel, pipeline handler, codec, TCP/UDP, quản lý ByteBuf, reference counting, backpressure, TLS và kiểm thử EmbeddedChannel.

**Nguyên tắc:** wire format là hợp đồng giữa hai đầu kết nối. Hãy chọn định dạng dựa trên khả năng tương thích, schema, kích thước, hiệu năng, khả năng debug, bảo mật và vòng đời triển khai.

## 2. Tách transport, framing, serialization và nghiệp vụ

```mermaid
flowchart TB
    A["Transport<br/>TCP byte stream hoặc UDP datagram"]
    B["Framing<br/>Xác định ranh giới message"]
    C["Serialization / Encoding<br/>JSON, Protobuf, CBOR, binary..."]
    D["Validation<br/>Version, length, schema, quyền truy cập"]
    E["Business logic<br/>Command, response, domain"]
    A --> B --> C --> D --> E
```

Ví dụ một message JSON qua TCP:

```text
TCP stream:
  [4 byte payload length][{"type":"PING","requestId":7}]

Framing:
  tách payload theo length prefix

Serialization:
  parse payload bytes thành Command

Validation:
  kiểm tra type, requestId, field bắt buộc và giới hạn

Business:
  xử lý PING và tạo response
```

Không nên để business handler tự dò length prefix, decode UTF-8, parse JSON và xử lý nghiệp vụ trong cùng method. Tách lớp giúp thay serializer mà không viết lại business logic, test codec độc lập với socket, kiểm soát giới hạn frame và quản lý ownership của ByteBuf tại ranh giới codec.

### 2.1. Serialization không tạo ranh giới TCP

Nếu sender gọi hai lần writeAndFlush, receiver không được giả định sẽ nhận đúng hai lần channelRead. TCP có thể gộp byte hoặc chia byte. Ngay cả khi mỗi payload là JSON hợp lệ, receiver vẫn cần framing như length prefix, delimiter hoặc quy tắc stream riêng.

### 2.2. UDP giữ ranh giới datagram, không giữ schema

Một UDP read nhận một datagram. Điều đó không làm payload tự có schema hay tự xác thực. Ứng dụng vẫn cần xác định byte nào là version, request ID, payload và checksum nếu protocol yêu cầu; đồng thời xử lý mất, trùng và đảo thứ tự datagram.

## 3. Chọn định dạng theo yêu cầu

| Định dạng | Biểu diễn | Điểm mạnh | Chi phí / giới hạn |
| --- | --- | --- | --- |
| Text UTF-8 | Văn bản có grammar | Dễ đọc, debug thuận tiện | Cần quy ước escaping, field và version |
| JSON | Text object/array/number/string | Hệ sinh thái rộng, đa ngôn ngữ | Payload lớn hơn binary; type/number semantics cần quy định |
| Protocol Buffers | Binary có schema | Gọn, code generation, schema evolution | Quản lý .proto, field numbering và generated code |
| CBOR | Binary data model gần JSON | Có thể gọn, hỗ trợ byte string và kiểu phong phú | Cần profile/schema và công cụ debug |
| MessagePack | Binary object serialization | Compact, data model gần JSON | Không tự cung cấp contract nghiệp vụ đầy đủ |
| Avro | Binary hoặc JSON với schema | Writer/reader schema, hữu ích cho event pipeline | Cần quản lý schema và compatibility |
| Custom binary/TLV | Layout do ứng dụng định nghĩa | Kiểm soát kích thước và field | Tốn công đặc tả, test và duy trì tương thích |

Không có định dạng thắng mọi tiêu chí. JSON dễ debug nhưng không tự bảo đảm type safety. Protobuf có schema nhưng không tự giải quyết authentication, framing hay authorization. Custom binary có thể nhỏ gọn nhưng lỗi offset hoặc versioning gây khó tương thích lâu dài.

### 3.1. Ma trận quyết định

| Nhu cầu | Hướng đánh giá |
| --- | --- |
| Cần debug bằng công cụ văn bản | JSON hoặc text có grammar rõ |
| Nhiều ngôn ngữ, cần schema ổn định | Protobuf hoặc Avro |
| Binary compact, data model linh hoạt | CBOR hoặc MessagePack |
| Thiết bị hạn chế tài nguyên, protocol ổn định | Cân nhắc custom binary có đặc tả chặt |
| Cần schema evolution và unknown fields | Đánh giá Protobuf/Avro |
| Cần chữ ký payload | Định nghĩa canonical representation |
| Nhiều message trên TCP | Chọn framing độc lập serializer |

Đánh giá trên workload thật: message/giây, phân phối kích thước, latency p95/p99, CPU parse, allocation rate, băng thông và mức độ dễ triển khai phiên bản mới.

## 4. Encoding ký tự: UTF-8 và lỗi thường gặp

String Java có biểu diễn nội bộ riêng; wire protocol cần quy định encoding byte. UTF-8 thường là lựa chọn phù hợp cho giao thức đa ngôn ngữ.

```java
import java.nio.charset.StandardCharsets;

String value = "Netty - tiếng Việt";
byte[] encoded = value.getBytes(StandardCharsets.UTF_8);
String decoded = new String(encoded, StandardCharsets.UTF_8);

if (!value.equals(decoded)) {
    throw new IllegalStateException("Round trip failed");
}
```

Luôn chỉ định charset rõ ràng. Tránh API dựa vào charset mặc định của máy.

### 4.1. Byte length khác String.length()

```java
String text = "Aé中";
int javaLength = text.length();
int utf8Length = text.getBytes(StandardCharsets.UTF_8).length;

System.out.println(javaLength); // 3 UTF-16 code units trong ví dụ
System.out.println(utf8Length); // 6 bytes
```

Giới hạn payload, length prefix và quota mạng phải dựa trên số byte đã encode, không phải số ký tự Java.

### 4.2. UTF-8 không hợp lệ

Nếu protocol yêu cầu từ chối UTF-8 sai định dạng, dùng decoder charset có hành vi báo lỗi:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

String decodeStrictUtf8(byte[] bytes)
        throws CharacterCodingException {
    return StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .decode(ByteBuffer.wrap(bytes))
        .toString();
}
```

Quyết định reject hay replace phải thống nhất giữa client và server. Với identifier, token, chữ ký hoặc command, âm thầm thay byte sai có thể khiến hai phía hiểu nội dung khác nhau.

### 4.3. Unicode normalization

Hai chuỗi hiển thị giống nhau có thể có code point khác nhau, ví dụ ký tự dựng sẵn hoặc chữ cái cộng combining mark. Nếu protocol dùng chuỗi làm khóa định danh, quy định normalization như NFC ở tầng nghiệp vụ và áp dụng nhất quán. Không normalize mọi payload tùy tiện nếu cần giữ nguyên nội dung gốc.

## 5. JSON: dễ quan sát nhưng cần contract rõ

JSON phù hợp cho API và hệ thống cần dễ debug:

```json
{
  "version": 1,
  "type": "payment.create",
  "requestId": 7812,
  "amountMinor": 125000,
  "currency": "VND"
}
```

Contract cần định nghĩa field bắt buộc/tùy chọn, null khác field thiếu thế nào, number là integer hay decimal, enum lạ xử lý ra sao, unknown field có được bỏ qua không, charset, max payload và nesting depth.

### 5.1. Tránh sai số số học tiền tệ

Không dùng floating point cho tiền nếu cần độ chính xác tuyệt đối. Thay vì truyền:

```json
{"amount": 1250.75}
```

có thể truyền integer theo đơn vị nhỏ nhất:

```json
{"amountMinor": 125075, "currency": "VND"}
```

Hoặc dùng chuỗi decimal với grammar và scale được quy định rõ. Xác định quy tắc làm tròn và số chữ số thập phân theo nghiệp vụ.

### 5.2. JSON không tự bảo đảm schema compatibility

Sau parse vẫn cần validation: request ID hợp lệ, message type được hỗ trợ, amount nằm trong miền, currency được chấp nhận, field bắt buộc có mặt và người gọi có quyền thực hiện command.

### 5.3. Cẩn trọng với polymorphic deserialization

Không bật cơ chế tự động tạo class theo tên type do client gửi. Với Jackson, tránh bật default typing rộng cho payload không tin cậy; ưu tiên DTO cụ thể, allowlist subtype và validation rõ ràng. Payload mạng vẫn là input không tin cậy kể cả khi đã đi qua TLS.

## 6. Protocol Buffers: schema và field number

Protocol Buffers dùng schema .proto:

```protobuf
syntax = "proto3";

package payments.v1;

message PaymentCommand {
  uint64 request_id = 1;
  string account_id = 2;
  int64 amount_minor = 3;
  string currency = 4;
}
```

Field number là một phần wire format. Tên field có thể đổi trong một số điều kiện, nhưng **không tái sử dụng field number đã xóa**. Khi bỏ field, reserve number và name:

```protobuf
syntax = "proto3";

message PaymentCommand {
  reserved 5, 6;
  reserved "legacy_note";

  uint64 request_id = 1;
  string account_id = 2;
  int64 amount_minor = 3;
  string currency = 4;
  string idempotency_key = 7;
}
```

### 6.1. Quy tắc tương thích quan trọng

- Thêm field mới với number mới thường tương thích nếu reader cũ bỏ qua unknown field theo contract.
- Không đổi field number đã phát hành hoặc wire type của field đang dùng.
- Không đổi đơn vị/ý nghĩa field âm thầm.
- Khi xóa field, reserve number và name.
- Cẩn trọng với required trong proto2 vì schema evolution khó hơn.
- Giữ nguyên numeric value enum cũ; xử lý giá trị mới mà client cũ chưa biết.
- Thay đổi oneof, map và repeated semantics cần xem xét reader cũ.

Không phải mọi thay đổi .proto đều tương thích chỉ vì code compile thành công. Dùng công cụ kiểm tra schema compatibility và test writer/reader giữa các phiên bản.

### 6.2. Unknown fields và intermediary

Một message Protobuf được parse rồi serialize lại có thể giữ unknown fields trong nhiều runtime/API implementation. Nhưng nếu chuyển qua JSON hoặc DTO tự định nghĩa, unknown fields có thể bị mất. Nếu service làm proxy hoặc lưu rồi phát lại message, hãy test hành vi trên đường chuyển đổi thực tế.

## 7. CBOR, MessagePack và Avro

### 7.1. CBOR

CBOR là định dạng binary biểu diễn integer, byte string, text, array, map và các kiểu khác. Nó hữu ích khi cần compact hơn JSON hoặc biểu diễn dữ liệu nhị phân trực tiếp. Tuy nhiên, vẫn phải thống nhất map key, field bắt buộc, integer range, timestamp, unknown field, deterministic encoding nếu cần chữ ký và giới hạn parser.

### 7.2. MessagePack

MessagePack có data model gần JSON nhưng biểu diễn binary. Nó có thể giảm kích thước và parse nhanh trong một số workload. Tuy vậy, một map có key amount vẫn chưa định nghĩa amount tính theo đơn vị nào hoặc field đó có bắt buộc không. Hãy xây contract/schema và giới hạn depth, item count, string/binary length.

### 7.3. Avro

Avro sử dụng writer schema và reader schema để hỗ trợ đọc dữ liệu theo schema khác nhau. Nó phù hợp với data pipeline hoặc event stream cần quản lý schema tập trung. Khi dùng Avro qua Netty, ứng dụng vẫn cần framing bên ngoài hoặc container format phù hợp; schema evolution không thay thế ranh giới message TCP.

### 7.4. Chọn theo nhu cầu

| Nhu cầu | Có thể đánh giá |
| --- | --- |
| Debug trực tiếp bằng text | JSON |
| Schema sinh code, wire format compact | Protobuf |
| Binary data model linh hoạt | CBOR |
| Object format compact gần JSON | MessagePack |
| Writer/reader schema cho event pipeline | Avro |
| Protocol nhỏ, layout cố định | Custom binary/TLV |

Đánh giá thư viện theo phiên bản, đa ngôn ngữ, giới hạn parser, license, công cụ debug và mức hỗ trợ vận hành.

## 8. Custom binary và TLV

Khi protocol cần kiểm soát byte layout chặt chẽ, có thể định nghĩa frame:

```text
+---------+---------+-----------+-------------------+
| Version | Type    | Length    | Payload           |
| 1 byte  | 1 byte  | 4 bytes   | Length bytes      |
+---------+---------+-----------+-------------------+
Length: quy ước unsigned/signed phải rõ.
Byte order: big-endian trong ví dụ.
```

Một biến thể TLV (Type-Length-Value) chứa nhiều field:

```text
+------+--------+-------------------+
| Type | Length | Value             |
+------+--------+-------------------+
| 1 B  | 2 B    | N bytes           |
+------+--------+-------------------+
| 1 B  | 2 B    | M bytes           |
+------+--------+-------------------+
```

Ví dụ ghi header và payload:

```java
ByteBuf out = ctx.alloc().buffer(6 + payload.length);
try {
    out.writeByte(protocolVersion);
    out.writeByte(messageType);
    out.writeInt(payload.length);
    out.writeBytes(payload);

    ctx.writeAndFlush(out);
    out = null; // Ownership đã chuyển cho outbound pipeline.
} finally {
    if (out != null) {
        out.release();
    }
}
```

Đây là pattern minh họa ownership. Production cần validate payload, kiểm tra length không overflow, giới hạn max payload trước allocation và xử lý lỗi theo contract API.

### 8.1. Byte order và integer range

Netty ByteBuf mặc định dùng big-endian cho các method writeInt/readInt. Nếu protocol chọn little-endian, dùng API tương ứng và ghi rõ trong đặc tả. Nếu length là unsigned 32-bit nhưng code Java dùng signed int, giá trị lớn hơn Integer.MAX_VALUE sẽ trở thành số âm. Ứng dụng nên giới hạn frame nhỏ hơn nhiều và kiểm tra range trước khi cast/cấp phát.

### 8.2. Unknown TLV fields

Reader cần quy tắc: bỏ qua type chưa biết nếu field optional và length hợp lệ; từ chối nếu type critical mà không hỗ trợ; kiểm tra length không vượt phần còn lại; giới hạn số TLV, tổng bytes và nesting. Không tái sử dụng type đã xóa nếu dữ liệu cũ còn tồn tại.

## 9. Framing độc lập với serialization

Payload Protobuf hoặc JSON có độ dài thay đổi. TCP cần biết điểm kết thúc message. Cách phổ biến là length prefix:

```text
+----------------------+-----------------------------+
| 4-byte payload length| serialized payload bytes    |
+----------------------+-----------------------------+
```

Với Netty:

- Inbound: LengthFieldBasedFrameDecoder tách frame.
- Payload decoder: parse JSON/Protobuf/CBOR thành object.
- Outbound: payload encoder tạo ByteBuf.
- LengthFieldPrepender thêm length prefix.

Pipeline ví dụ:

```java
ch.pipeline().addLast(
    sslHandler,
    new LengthFieldBasedFrameDecoder(
        MAX_FRAME_LENGTH, 0, 4, 0, 4),
    new LengthFieldPrepender(4),
    new JsonCommandDecoder(objectMapper, MAX_PAYLOAD_BYTES),
    new JsonCommandEncoder(objectMapper, MAX_PAYLOAD_BYTES),
    new CommandHandler()
);
```

Thứ tự xét cả hai chiều:

- Inbound từ HEAD tới TAIL: TLS giải mã → frame decoder → payload decoder → business.
- Outbound từ business đi ngược về HEAD: payload encoder → length prepender → TLS mã hóa → socket.

Vì vậy outbound encoder/prepender được đặt theo chiều ngược với inbound decoder. Nếu có compression, phải đặt compressor/decompressor đúng cặp hướng và xác định length prefix đo compressed hay uncompressed bytes.

### 9.1. Delimiter framing cần quy tắc escape

JSON có thể chứa whitespace/newline hợp lệ giữa token. Không thể tùy tiện dùng LF làm delimiter nếu sender có thể pretty-print JSON qua nhiều dòng. Có thể quy định một JSON document compact trên mỗi dòng hoặc dùng length-prefix để không phụ thuộc ký tự bên trong payload.

### 9.2. Length prefix không tự chống payload quá lớn

Trước khi cấp phát hoặc parse, kiểm tra length không âm, không vượt MAX_FRAME_LENGTH, không overflow khi cộng header/offset và phù hợp memory budget của channel/server.

## 10. Ví dụ JSON codec cho Netty

Ví dụ dùng Jackson ObjectMapper và DTO cụ thể. Dependency Jackson cần có trong build; không bật polymorphic default typing cho payload không tin cậy.

```java
public record Command(
    int version,
    String type,
    long requestId,
    String payload
) {}
```

Decoder nhận một frame ByteBuf đã được framing layer tách:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.DecoderException;
import io.netty.handler.codec.MessageToMessageDecoder;
import java.util.List;

public final class JsonCommandDecoder
        extends MessageToMessageDecoder<ByteBuf> {
    private final ObjectMapper mapper;
    private final int maxPayloadBytes;

    public JsonCommandDecoder(ObjectMapper mapper, int maxPayloadBytes) {
        this.mapper = mapper;
        this.maxPayloadBytes = maxPayloadBytes;
    }

    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf frame, List<Object> out) {
        int length = frame.readableBytes();
        if (length == 0 || length > maxPayloadBytes) {
            throw new DecoderException("Invalid JSON payload size");
        }

        byte[] bytes = new byte[length];
        frame.getBytes(frame.readerIndex(), bytes);

        try {
            out.add(mapper.readValue(bytes, Command.class));
        } catch (Exception error) {
            throw new DecoderException("Malformed command JSON", error);
        }
        // Input ByteBuf được MessageToMessageDecoder auto-release.
    }
}
```

Encoder tạo output buffer:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.EncoderException;
import io.netty.handler.codec.MessageToMessageEncoder;
import java.util.List;

public final class JsonCommandEncoder
        extends MessageToMessageEncoder<Command> {
    private final ObjectMapper mapper;
    private final int maxPayloadBytes;

    public JsonCommandEncoder(ObjectMapper mapper, int maxPayloadBytes) {
        this.mapper = mapper;
        this.maxPayloadBytes = maxPayloadBytes;
    }

    @Override
    protected void encode(
            ChannelHandlerContext ctx, Command command, List<Object> out) {
        final byte[] bytes;
        try {
            bytes = mapper.writeValueAsBytes(command);
        } catch (Exception error) {
            throw new EncoderException("Cannot encode command JSON", error);
        }

        if (bytes.length == 0 || bytes.length > maxPayloadBytes) {
            throw new EncoderException("JSON payload exceeds limit");
        }

        ByteBuf encoded = ctx.alloc().buffer(bytes.length, maxPayloadBytes);
        try {
            encoded.writeBytes(bytes);
            out.add(encoded); // Ownership output chuyển cho outbound pipeline.
        } catch (RuntimeException | Error error) {
            encoded.release();
            throw error;
        }
    }
}
```

Điểm cần nhớ:

- Cấu hình ObjectMapper xong trước khi chia sẻ giữa các channel.
- Decoder copy bytes sang byte[] rồi parse; đây là một lần copy có chủ đích và ownership rõ.
- MessageToMessageDecoder tự release input được chấp nhận; không gọi frame.release() trong decode.
- Encoder cấp phát output, ghi bytes rồi out.add(encoded).
- Nếu lỗi trước out.add, encoder release buffer chưa bàn giao.
- Framing layer bên ngoài mới thêm length prefix.
- Sau parse vẫn cần validation version, type, requestId và payload.

## 11. Ví dụ Protobuf codec

Giả sử .proto sinh ra PaymentCommand. Decoder có thể parse byte array:

```java
import com.google.protobuf.InvalidProtocolBufferException;
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.DecoderException;
import io.netty.handler.codec.MessageToMessageDecoder;
import java.util.List;

public final class ProtobufPaymentDecoder
        extends MessageToMessageDecoder<ByteBuf> {
    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf frame, List<Object> out) {
        byte[] bytes = new byte[frame.readableBytes()];
        frame.getBytes(frame.readerIndex(), bytes);

        try {
            out.add(PaymentCommand.parseFrom(bytes));
        } catch (InvalidProtocolBufferException error) {
            throw new DecoderException("Invalid protobuf payload", error);
        }
    }
}
```

Encoder:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufOutputStream;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.EncoderException;
import io.netty.handler.codec.MessageToMessageEncoder;
import java.util.List;

public final class ProtobufPaymentEncoder
        extends MessageToMessageEncoder<PaymentResponse> {
    @Override
    protected void encode(
            ChannelHandlerContext ctx,
            PaymentResponse message,
            List<Object> out) {
        int size = message.getSerializedSize();
        ByteBuf encoded = ctx.alloc().buffer(size, size);
        try {
            message.writeTo(new ByteBufOutputStream(encoded));
            out.add(encoded);
        } catch (Exception error) {
            encoded.release();
            throw new EncoderException("Cannot encode protobuf", error);
        }
    }
}
```

Ứng dụng thật có thể serialize thành byte[] rồi ghi vào buffer hoặc dùng output adapter phù hợp. Giới hạn size trước allocation và release output chưa chuyển ownership nếu encode thất bại.

### 11.1. Length-delimited Protobuf khác TCP framing

Một số API Protobuf có helper length-delimited message, nhưng TCP vẫn là stream. Hãy thống nhất ai thêm và ai đọc length prefix; không thêm prefix ở cả LengthFieldPrepender lẫn serializer nếu protocol chỉ quy định một prefix.

## 12. Schema evolution và versioning

Một protocol sống lâu sẽ có client cũ và server mới cùng hoạt động. Không thể yêu cầu mọi thiết bị cập nhật đồng thời.

### 12.1. Version ở envelope

```json
{
  "protocolVersion": 2,
  "messageType": "device.telemetry",
  "requestId": 9001,
  "payload": {
    "temperatureMilliC": 24150
  }
}
```

protocolVersion là version wire contract; nó khác version ứng dụng và version schema từng message. Không tăng version chỉ vì thêm field optional nếu định dạng có cơ chế tương thích và contract cho phép.

### 12.2. Tương thích ngược và xuôi

- **Backward compatibility:** reader mới đọc được message do writer cũ tạo.
- **Forward compatibility:** reader cũ xử lý an toàn message có field mới từ writer mới.
- **Breaking change:** thay đổi khiến một phía không còn hiểu đúng wire semantics.

Định nghĩa compatibility matrix theo từng cặp client/server version. Test dữ liệu thật đã phát hành, không chỉ test hai class build từ cùng schema mới.

### 12.3. Field optional, default và unknown

Nếu field mới không có trong message cũ, reader cần biết default có ý nghĩa gì. Đừng để default Java vô tình trở thành giá trị nghiệp vụ: 0 có thể là giá trị hợp lệ chứ không phải “chưa gửi”.

Với JSON, phân biệt field thiếu, null và giá trị mặc định. Với Protobuf, hiểu presence semantics theo syntax/API version. Với TLV, quy định unknown optional và critical fields.

### 12.4. Không đổi ý nghĩa field tại chỗ

Nếu field amount trước đây tính theo đồng nhưng phiên bản mới hiểu là xu, parse vẫn thành công nhưng nghiệp vụ sai nghiêm trọng. Tạo field mới hoặc protocol version mới; không thay unit/meaning âm thầm.

## 13. Deterministic encoding, canonicalization và chữ ký

Hai payload biểu diễn cùng dữ liệu có thể có byte khác nhau:

```json
{"a":1,"b":2}
```

và

```json
{"b":2,"a":1}
```

Nếu ký trực tiếp raw JSON bytes, chữ ký sẽ khác dù object có thể tương đương về logic. Whitespace, Unicode normalization, number formatting và map ordering cũng ảnh hưởng byte representation.

Nếu cần hash/chữ ký:

1. Định nghĩa canonicalization cụ thể, dùng tiêu chuẩn/thư viện đã được kiểm chứng.
2. Xác định thứ tự field/map, cách biểu diễn số, string và Unicode.
3. Quy định byte encoding.
4. Ký chính xác byte canonical đã thống nhất.
5. Đưa version/algorithm/key identifier vào envelope có xác thực.
6. Kiểm tra chữ ký trước khi thực thi nghiệp vụ.

Không tự viết hàm “sort key rồi stringify” rồi coi đó là canonical JSON nếu chưa tuân thủ chuẩn. Với Protobuf cũng không giả định serialization luôn deterministic trong mọi implementation/version; dùng chế độ deterministic nếu thư viện hỗ trợ và contract yêu cầu.

TLS bảo vệ kết nối và xác thực peer theo cấu hình, nhưng không thay thế chữ ký payload nếu dữ liệu cần xác minh độc lập sau khi lưu/chuyển tiếp qua nhiều hệ thống.

## 14. Compression: giảm băng thông nhưng tăng rủi ro tài nguyên

Compression có thể giảm payload truyền qua mạng, nhất là JSON lặp nhiều key. Tuy nhiên, nó tốn CPU và tạo rủi ro decompression bomb: payload nén nhỏ có thể bung thành dữ liệu rất lớn.

Quy tắc:

- Đặt giới hạn kích thước sau giải nén.
- Giới hạn tỷ lệ nén và thời gian giải nén nếu parser hỗ trợ.
- Không cấp phát theo uncompressed length không tin cậy trước khi kiểm tra.
- Xác định length prefix đo compressed hay uncompressed bytes.
- Chỉ nén payload đủ lớn; message nhỏ có thể tăng overhead.
- Tránh tác vụ nặng trên EventLoop; offload có quota nếu cần.
- Kiểm tra thứ tự compressor/decompressor trong pipeline.

Với framing và compression, inbound thường là TLS giải mã → frame decoder → decompressor → payload decoder. Outbound đi ngược: payload encoder → compressor → frame prepender → TLS. Xác minh thứ tự theo API cụ thể đang dùng.

## 15. Bảo mật khi deserialize dữ liệu không tin cậy

Serialization là ranh giới đầu vào từ mạng. Payload parse thành công vẫn có thể nguy hiểm nếu parser cho phép tạo class tùy ý, cấp phát lớn hoặc cấu trúc quá sâu.

### 15.1. Tránh Java native serialization cho protocol Internet

Không dùng ObjectInputStream để deserialize object tùy ý từ client không tin cậy. Java native serialization có rủi ro gadget chain và hành vi khởi tạo object phức tạp. Nếu hệ thống cũ bắt buộc dùng, cần allowlist nghiêm ngặt, filter, giới hạn depth/reference/array và kế hoạch thay thế. Không xem nó là lựa chọn mặc định cho protocol mới.

### 15.2. Giới hạn trước và sau parse

- Max frame bytes trước khi serializer đọc.
- Max string/byte field length.
- Max array/map/list item count.
- Max nesting depth và số field.
- Max decompressed bytes.
- Timeout và CPU budget cho parse.
- Giới hạn request đồng thời theo channel và toàn server.

### 15.3. Validation sau deserialize

Parser chỉ kiểm tra cú pháp. Ứng dụng cần kiểm tra message type, version, request ID, field bắt buộc, miền giá trị, quyền thực hiện command và dữ liệu nhạy cảm. Không thực thi command chỉ vì parse thành công.

### 15.4. TLS và payload encryption

TLS bảo vệ dữ liệu trên đường truyền và có thể xác thực peer. Nếu dữ liệu cần được bảo vệ sau khi TLS kết thúc, ví dụ lưu trữ hoặc chuyển qua broker không tin cậy, cân nhắc mã hóa payload ở tầng ứng dụng và quản lý key, nonce, authentication tag, rotation. Không tự chế thuật toán hoặc tái sử dụng nonce trong AEAD.

## 16. ByteBuf ownership trong codec serialization

Inbound decoder:

```java
@Override
protected void decode(
        ChannelHandlerContext ctx, ByteBuf frame, List<Object> out) {
    byte[] bytes = new byte[frame.readableBytes()];
    frame.getBytes(frame.readerIndex(), bytes);
    out.add(parse(bytes));

    // MessageToMessageDecoder tự release input được chấp nhận.
}
```

Outbound encoder:

```java
@Override
protected void encode(
        ChannelHandlerContext ctx, Command command, List<Object> out) {
    byte[] bytes = serialize(command);
    ByteBuf encoded = ctx.alloc().buffer(bytes.length, MAX_PAYLOAD_BYTES);
    try {
        encoded.writeBytes(bytes);
        out.add(encoded); // Ownership chuyển cho outbound pipeline.
    } catch (RuntimeException | Error failure) {
        encoded.release();
        throw failure;
    }
}
```

Quy tắc:

- Không release input thủ công trong MessageToMessageDecoder/Encoder nếu lớp cơ sở auto-release input được chấp nhận.
- Không thêm chính input vào out mà không retain/copy.
- Output mới chưa được thêm vào out phải được release nếu encode thất bại.
- Sau khi output chuyển ownership cho outbound pipeline, không release trùng.
- Với SimpleChannelInboundHandler<ByteBuf>, hiểu auto-release trước khi giữ buffer qua callback.
- Không đưa ByteBuf vào worker queue vô hạn; cần quota, cancellation và cleanup.

### 16.1. Tránh copy không cần thiết nhưng đừng đánh đổi ownership

Parse JSON qua byte[] tạo một copy dễ kiểm soát. Một số serializer hỗ trợ InputStream, ByteBuffer hoặc adapter ByteBuf để giảm copy. Chỉ tối ưu sau khi đo; đường zero-copy phức tạp ownership có thể tốn thời gian debug hơn phần CPU tiết kiệm.

## 17. Error handling: phân loại lỗi theo tầng

| Lỗi | Ví dụ | Phản ứng thường phù hợp |
| --- | --- | --- |
| Transport | Connection reset, timeout | Đóng channel hoặc retry theo policy |
| Framing | Length âm, frame quá lớn | Từ chối frame; thường đóng kết nối |
| Encoding | UTF-8 không hợp lệ | Reject theo contract |
| Serialization | JSON sai cú pháp, Protobuf parse lỗi | Trả protocol error nếu an toàn, hoặc đóng |
| Schema/version | Version không hỗ trợ, field bắt buộc thiếu | Báo lỗi tương thích |
| Validation | Amount ngoài miền, type không hợp lệ | Reject request |
| Authorization | Principal không được phép | Từ chối và audit phù hợp |
| Business | Tài khoản không tồn tại, xung đột | Trả response nghiệp vụ có mã lỗi |

Không gộp mọi lỗi thành catch Exception rồi return null. Điều đó làm mất nguyên nhân và có thể biến parse lỗi thành command rỗng. Tránh gửi stack trace hoặc chi tiết nội bộ ra client. Log cần correlation ID và thông tin đủ chẩn đoán nhưng không lộ token, mật khẩu hoặc payload nhạy cảm.

## 18. Kiểm thử bằng EmbeddedChannel

EmbeddedChannel phù hợp để kiểm tra framing, codec và ownership mà không cần socket thật. Các ví dụ dùng Jackson, Netty và JUnit 5.

### 18.1. Round trip JSON payload

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class JsonCodecTest {
    @Test
    void encodesAndDecodesCommand() {
        ObjectMapper mapper = new ObjectMapper();
        Command original = new Command(1, "PING", 77L, "hello");

        EmbeddedChannel encoder = new EmbeddedChannel(
            new JsonCommandEncoder(mapper, 4096));
        EmbeddedChannel decoder = new EmbeddedChannel(
            new JsonCommandDecoder(mapper, 4096));

        try {
            assertTrue(encoder.writeOutbound(original));
            ByteBuf encoded = encoder.readOutbound();
            assertNotNull(encoded);

            // writeInbound chuyển ownership sang decoder.
            assertTrue(decoder.writeInbound(encoded));

            Command decoded = decoder.readInbound();
            assertEquals(original, decoded);
            assertNull(decoder.readInbound());
        } finally {
            encoder.finishAndReleaseAll();
            decoder.finishAndReleaseAll();
        }
    }
}
```

Test dùng payload frame trực tiếp, chưa bao gồm length prefix. Khi writeInbound đã tiếp nhận buffer, pipeline/decoder quản lý ownership; không release lại ở caller.

### 18.2. Reject payload vượt giới hạn

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.DecoderException;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class JsonPayloadLimitTest {
    @Test
    void rejectsPayloadLargerThanConfiguredMaximum() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new JsonCommandDecoder(new ObjectMapper(), 8));

        try {
            assertThrows(DecoderException.class, () ->
                channel.writeInbound(Unpooled.copiedBuffer(
                    "{\"type\":\"PING\"}", StandardCharsets.UTF_8)));
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Test gọi decoder trực tiếp với payload frame, không có length prefix. Trong pipeline thật, framing decoder phải từ chối frame vượt MAX_FRAME_LENGTH trước khi JSON decoder chạy.

### 18.3. Test Protobuf schema contract

```java
@Test
void protobufRoundTripPreservesFields() throws Exception {
    PaymentCommand original = PaymentCommand.newBuilder()
        .setRequestId(42)
        .setAccountId("acct-1")
        .setAmountMinor(2500)
        .setCurrency("VND")
        .build();

    byte[] bytes = original.toByteArray();
    PaymentCommand decoded = PaymentCommand.parseFrom(bytes);

    assertEquals(original, decoded);
}
```

Bổ sung test compatibility giữa fixture do schema phiên bản trước tạo và reader mới; không chỉ round trip trong cùng phiên bản generated code.

### 18.4. Ma trận kiểm thử serialization

| Trường hợp | Kết quả cần xác nhận |
| --- | --- |
| Valid payload | Parse thành object đúng |
| Invalid UTF-8 | Reject hoặc xử lý theo policy |
| Malformed JSON | Decoder exception có nguyên nhân |
| Protobuf unknown field | Hành vi giữ/bỏ được xác định |
| Missing business field | Validation reject |
| Unknown enum/type | Policy fallback hoặc reject |
| Payload đúng max size | Được chấp nhận |
| Payload vượt max size | Reject trước parse sâu |
| Deeply nested payload | Bị giới hạn depth |
| Compression bomb | Bị chặn theo expanded-size/ratio budget |
| Version cũ/mới | Compatibility matrix được test |
| Duplicate request ID | Xử lý theo idempotency/replay policy |
| ByteBuf input | Release đúng ownership |
| Encoder output | Consumer nhận buffer hợp lệ và release cuối |
| TLS enabled | Parse plaintext sau TLS handler |
| Partial TCP frame | Đợi đủ frame trước serialization |

EmbeddedChannel không thay thế integration test qua socket thật, test TLS handshake/chứng chỉ hoặc load test memory/CPU.

## 19. Benchmark và lựa chọn dựa trên dữ liệu

Đừng chọn Protobuf chỉ vì nghe “nhanh hơn JSON”, hoặc chọn JSON chỉ vì dễ đọc. Hãy benchmark workload đại diện.

Đo ít nhất: payload size trung bình/p95/max, encode/decode throughput, CPU parse, allocation bytes/message, GC pressure, direct/heap memory, p50/p95/p99 latency, network bytes, behavior với field unknown và chi phí compression/TLS.

Benchmark cần warm-up, nhiều lần chạy, dữ liệu đại diện và tránh đo riêng một method mà bỏ qua framing, copy, validation và transport.

### 19.1. Kế hoạch benchmark

| Kịch bản | Mục tiêu |
| --- | --- |
| JSON compact | Baseline dễ debug |
| JSON payload lớn | Đo parse và allocation |
| Protobuf cùng dữ liệu | So sánh size/CPU |
| CBOR hoặc MessagePack | So sánh binary object formats |
| Custom TLV | Đánh giá layout chuyên biệt |
| Có/không compression | Trade-off CPU/bandwidth |
| Có/không TLS | Chi phí mã hóa và copy |
| Allocator khác nhau | Memory và latency |
| Concurrent channels cao | Contention và event loop lag |

Không benchmark bằng một payload duy nhất rồi suy ra production; tính cả concurrency, distribution, connection lifecycle và backpressure.

## 20. Các lỗi thiết kế thường gặp

**Lỗi 1 — Nhầm UTF-8 với JSON.** UTF-8 là character encoding; JSON là serialization format.

**Lỗi 2 — Nghĩ serializer tự framing TCP.** TCP cần delimiter/length-prefix hoặc framing contract độc lập.

**Lỗi 3 — Dùng String.length() làm byte length.** Tính độ dài sau encoding.

**Lỗi 4 — Dùng Java native serialization cho input Internet.** Tránh deserialize object tùy ý; chọn format có parser và giới hạn phù hợp.

**Lỗi 5 — Không giới hạn payload trước parse.** Frame lớn có thể gây allocation/CPU exhaustion.

**Lỗi 6 — Không giới hạn nesting/collection size.** Payload nhỏ vẫn có thể tạo cấu trúc tốn tài nguyên.

**Lỗi 7 — Dùng floating point cho tiền.** Dùng integer minor units hoặc decimal contract rõ ràng.

**Lỗi 8 — Tái sử dụng Protobuf field number.** Dữ liệu cũ có thể bị hiểu sai; reserve field đã xóa.

**Lỗi 9 — Nghĩ JSON field order cố định.** Nếu ký payload, cần canonicalization chuẩn.

**Lỗi 10 — Nghĩ TLS thay validation.** TLS bảo vệ kênh; payload vẫn cần schema validation và authorization.

**Lỗi 11 — Nén mà không giới hạn expanded size.** Có nguy cơ decompression bomb.

**Lỗi 12 — Không xử lý unknown fields/enum.** Client mới và server cũ có thể không tương thích.

**Lỗi 13 — Encode thành ByteBuf rồi release sau out.add.** Outbound pipeline đã nhận ownership; release trùng gây lỗi.

**Lỗi 14 — Chuyển ByteBuf sang worker mà không retain/copy.** Inbound handler có thể auto-release trước khi worker đọc.

**Lỗi 15 — Gọi parser nặng trên EventLoop.** Payload lớn/nested có thể làm chậm mọi channel; đo và offload có giới hạn khi cần.

**Lỗi 16 — Dùng serializer mutable không thread-safe tùy tiện.** Kiểm tra contract thư viện; cấu hình xong trước khi chia sẻ hoặc dùng instance theo thread.

## 21. Checklist thiết kế wire protocol

Trước khi công bố protocol, ghi rõ:

1. Transport TCP hay UDP; có TLS không?
2. Framing là length-prefix, delimiter, fixed length hay datagram?
3. Length field gồm header hay chỉ payload? Byte order nào?
4. Serialization format và charset nào?
5. Schema/message type/version được định nghĩa ở đâu?
6. Field bắt buộc, optional, default và unknown được xử lý ra sao?
7. Integer range, decimal, timestamp, enum và Unicode semantics là gì?
8. Max frame bytes, max field bytes, max depth và max collection size?
9. Compression có không; giới hạn decompressed bytes/ratio?
10. Có signature/HMAC không; canonical representation là gì?
11. Authentication/authorization và replay/idempotency ra sao?
12. Error code và close policy thế nào?
13. Schema evolution và compatibility matrix được test ra sao?
14. ByteBuf ownership và async handoff được quản lý ở đâu?
15. Backpressure, pending request quota và timeout nằm ở tầng nào?
16. Có test vector đa ngôn ngữ và fixture phiên bản cũ không?

## 22. Câu hỏi tự kiểm tra và bài tập

1. Encoding và serialization khác nhau thế nào? UTF-8 và JSON nằm ở tầng nào?
2. Vì sao JSON hợp lệ vẫn cần framing khi truyền qua TCP?
3. Vì sao không dùng String.length() làm length prefix cho UTF-8?
4. Khi nào JSON phù hợp hơn Protobuf, và ngược lại?
5. Protobuf field number có vai trò gì? Vì sao phải reserve field đã xóa?
6. CBOR và MessagePack có tự định nghĩa schema nghiệp vụ không?
7. Writer schema và reader schema của Avro giải quyết vấn đề nào?
8. TLV hỗ trợ mở rộng protocol ra sao; unknown critical field nên xử lý thế nào?
9. Vì sao raw JSON bytes không phù hợp để ký nếu chưa canonicalize?
10. TLS bảo vệ điều gì và không thay validation nào?
11. Decompression bomb có thể xảy ra thế nào dù compressed frame nhỏ?
12. Vì sao không dùng Java native serialization cho object tùy ý từ client?
13. Trong pipeline TLS + length prefix + JSON, thứ tự inbound/outbound ra sao?
14. MessageToMessageDecoder quản lý input ByteBuf thế nào?
15. Nếu encoder tạo ByteBuf rồi lỗi trước out.add, ai phải release?
16. Khi nào copy ByteBuf sang byte array để parse, khi nào tối ưu bằng adapter?
17. Làm sao test backward/forward compatibility giữa schema versions?
18. Những chỉ số nào cần đo để so sánh JSON, Protobuf, CBOR và custom binary?

**Bài tập thực hành:** định nghĩa envelope có version, messageType, requestId và payload. Triển khai hai codec cho cùng command: JSON UTF-8 và Protobuf. Đặt LengthFieldBasedFrameDecoder/LengthFieldPrepender bên ngoài payload codec, viết test EmbeddedChannel cho round trip, frame quá lớn, malformed payload, field unknown và ByteBuf ownership. Tạo fixture do schema cũ phát ra để kiểm tra reader mới, benchmark payload nhỏ/lớn với TLS và compression, đo CPU, allocation, wire bytes và p99 latency trước khi chọn định dạng production.

## 23. Ghi nhớ

**Serialization là hợp đồng wire format giữa hai đầu kết nối; encoding biến biểu diễn đó thành byte, còn framing xác định ranh giới message trên transport.** UTF-8, JSON, Protobuf, CBOR, MessagePack, Avro và custom binary có trade-off khác nhau về kích thước, schema, tương thích, khả năng debug và chi phí xử lý. Hãy định nghĩa rõ version, field semantics, byte order, số học, Unicode, unknown fields, giới hạn payload và canonicalization nếu có chữ ký. Trong Netty, đặt framing và serializer đúng thứ tự pipeline, quản lý ByteBuf ownership ở codec, tránh deserialize input không tin cậy thiếu giới hạn, cân nhắc compression/TLS và kiểm soát backpressure. Chọn format bằng test compatibility và benchmark end-to-end, không bằng cảm giác hoặc một con số microbenchmark đơn lẻ.
