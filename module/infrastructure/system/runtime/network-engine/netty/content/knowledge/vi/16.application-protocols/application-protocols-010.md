# Tương thích phiên bản và trường tùy chọn

Một giao thức mạng thường sống lâu hơn một lần phát hành ứng dụng. Trong cùng một hệ thống có thể đồng thời tồn tại client cũ chưa được nâng cấp, client mới hỗ trợ thêm tính năng, server đang rollout theo từng node và thiết bị chỉ có thể cập nhật theo chu kỳ dài. Nếu mỗi lần thêm một trường vào message đều buộc client và server nâng cấp cùng lúc, việc phát hành sẽ khó kiểm soát và dễ làm gián đoạn kết nối.

Thiết kế tương thích cần trả lời ba câu hỏi: **hai bên có thể dùng chung phiên bản wire protocol nào**, **một bên xử lý ra sao khi gặp field mà nó chưa biết**, và **tính năng mới chỉ được dùng khi nào**. Version negotiation chọn bộ quy tắc chung cho phiên; optional fields cho phép mở rộng message; capability negotiation xác định tính năng nào thực sự được phép sử dụng.

Bài thuộc chương **Giao thức ứng dụng** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Module tập trung xây dựng client/server bất đồng bộ với Netty, hiểu EventLoop, Channel, pipeline handler, codec và TCP/UDP; đồng thời quản lý ByteBuf, reference counting, backpressure, TLS và kiểm thử EmbeddedChannel. Nội dung tập trung vào cách tiến hóa wire protocol an toàn, tổ chức codec/handler trong Netty 4.x và kiểm thử nhiều thế hệ client/server.

## 1. Vì sao giao thức cần tương thích qua nhiều phiên bản?

Giả sử server ban đầu nhận message DATA có hai trường `deviceId` và `payload`. Phiên bản sau muốn bổ sung `traceId` để liên kết log giữa các dịch vụ:

~~~text
Protocol v1:
+----------+---------+
| deviceId | payload |
+----------+---------+

Protocol v1.1:
+----------+---------+----------+
| deviceId | payload | traceId? |
+----------+---------+----------+
                       optional
~~~

Nếu client cũ không gửi `traceId`, server mới vẫn phải xử lý request theo quy tắc cũ. Nếu server cũ nhận thêm `traceId` từ client mới, nó cần biết cách bỏ qua trường đó an toàn hoặc client phải tránh gửi trường khi server chưa quảng bá khả năng hỗ trợ.

Các tình huống thường gặp:

- Mobile client cập nhật chậm hơn server.
- Thiết bị IoT có firmware không thể nâng cấp ngay.
- Một cụm server đang rollout từng node, nên trong thời gian ngắn có nhiều phiên bản cùng phục vụ.
- Client và server do hai nhóm phát triển độc lập.
- Một tính năng mới chỉ khả dụng khi cả hai phía đã hỗ trợ.
- Một message có trường tùy chọn mới, nhưng semantics cũ vẫn phải giữ nguyên.

**Tương thích không có nghĩa mọi phiên bản đều hiểu mọi tính năng.** Mục tiêu là xác định được cặp phiên bản nào có thể giao tiếp, những phần nào có thể bỏ qua, và trường hợp nào phải từ chối kết nối thay vì diễn giải sai dữ liệu.

## 2. Phân biệt backward compatibility và forward compatibility

Hai thuật ngữ này đôi khi được dùng không thống nhất. Trong bài này, ta dùng định nghĩa theo góc nhìn reader:

- **Backward compatibility (tương thích ngược):** implementation mới có thể đọc và xử lý dữ liệu được tạo theo phiên bản cũ.
- **Forward compatibility (tương thích xuôi):** implementation cũ có thể đọc và xử lý dữ liệu phiên bản mới ở mức an toàn, thường nhờ bỏ qua phần mở rộng không bắt buộc.

| Client | Server | Kỳ vọng |
|---|---|---|
| Client v1 | Server v1 | Cùng phiên bản, hoạt động |
| Client v1 | Server v1.1 | Server mới hiểu message cũ; field mới có default |
| Client v1.1 | Server v1 | Client không gửi field/tính năng server chưa hỗ trợ |
| Client v2 | Server v1 | Nếu major không tương thích, negotiation từ chối hoặc chọn version chung |
| Client v1.1 | Server v1.1 | Hai bên có thể dùng field/tính năng mới đã thương lượng |

Tương thích xuôi **không tự xuất hiện** chỉ vì format có version. Parser cũ có thể thất bại nếu message mới thay đổi vị trí hoặc ý nghĩa field cũ, giả định không còn byte nào sau field cuối, nhận enum mới mà không có nhánh xử lý, hoặc gặp semantics mới làm thay đổi ý nghĩa message.

Muốn mở rộng an toàn, protocol phải định nghĩa trước quy tắc cho **unknown field**, **unknown enum**, **unknown message type** và **default khi field vắng mặt**.

## 3. Version wire protocol khác version ứng dụng

Không nên lấy nguyên version ứng dụng (ví dụ 5.8.2) làm version wire protocol. Ứng dụng có thể thay đổi UI, database hoặc logging mà không thay đổi byte format trên mạng. Ngược lại, một thay đổi nhỏ trong ứng dụng có thể yêu cầu protocol version mới.

Một chính sách thường dùng:

| Thành phần | Ý nghĩa gợi ý | Quy tắc |
|---|---|---|
| Major | Thay đổi không tương thích về framing, semantics hoặc hợp đồng bắt buộc | Hai bên cần hỗ trợ chung major hoặc không giao tiếp |
| Minor | Bổ sung có tính tương thích trong cùng major | Có thể thêm optional fields/capabilities với default an toàn |
| Patch/revision | Sửa lỗi triển khai mà không đổi wire contract | Thường không cần thương lượng riêng trên wire |

Đây là **chính sách do protocol định nghĩa**, không phải mọi giao thức đều phải dùng SemVer. Một số protocol chỉ có major version; một số dùng capability bitmap hoặc schema revision. Điều quan trọng là tài liệu phải nói rõ thay đổi nào được phép ở mỗi cấp.

Ví dụ:

- Major thay đổi khi framing hoặc semantics cũ không thể duy trì.
- Minor tăng khi thêm field optional mà reader cũ có thể bỏ qua.
- Patch sửa lỗi codec nhưng không đổi encoding đã công bố.
- Không tái sử dụng field ID hoặc message type đã từng phát hành.
- Field deprecated vẫn giữ ID và semantics cũ trong thời gian tương thích.

**Không đổi ý nghĩa field cũ mà giữ nguyên version.** Nếu `timeoutMs` trước đây là thời gian tối đa chờ xử lý, không được âm thầm đổi thành thời gian giữ socket. Hãy thêm field mới hoặc tạo major version mới.

## 4. Version negotiation chọn giao thức chung

Server không nên đoán version từ tên client, user-agent hay thứ tự byte tình cờ. Client công bố các phiên bản wire protocol nó hỗ trợ; server chọn một phiên bản theo chính sách hỗ trợ của server.

~~~text
Client                                      Server
  |                                           |
  |---- HELLO(supported versions, caps) ---->|
  |                                           |
  |       kiểm tra giao nhau version         |
  |       và capabilities                     |
  |                                           |
  |<--- HELLO_ACK(selected version, caps) ----|
  |                                           |
  |---- message theo version đã chọn ------->|
  |<--- response theo version đã chọn -------|
~~~

Ví dụ:

- Client hỗ trợ 1.0, 1.1 và 2.0.
- Server hỗ trợ 1.0 và 1.1.
- Hai bên chọn 1.1 theo chính sách ưu tiên.
- Client không được tự gửi field chỉ có ở 2.0 sau khi đã chọn 1.1.

Nếu không có version chung, server trả lỗi handshake theo format bootstrap ổn định hoặc đóng kết nối. Không tự hạ xuống version cũ hơn nữa khi negotiation thất bại vì lỗi parse hoặc xác thực; fallback mù quáng có thể mở đường cho downgrade.

### Bootstrap handshake phải có format ổn định

Để thương lượng version, hai bên cần hiểu được message HELLO trước khi đã chọn version. Vì vậy protocol phải có một **bootstrap envelope** nhỏ và ổn định qua các phiên bản, hoặc dùng cơ chế transport-level negotiation đã định nghĩa.

Một cách đơn giản:

- Frame bootstrap có magic, type HELLO/HELLO_ACK và length.
- Trường version của bootstrap dùng giá trị cố định được dành riêng, ví dụ 0.0.
- Payload HELLO chứa danh sách version client hỗ trợ.
- HELLO_ACK chứa version server chọn.
- Sau handshake, application message dùng version đã chọn.
- Không chấp nhận DATA hoặc command ứng dụng trước khi negotiation hoàn tất.

Bootstrap format không nên phụ thuộc vào một field chỉ xuất hiện trong phiên bản mới, nếu không client cũ sẽ không thể bắt đầu thương lượng.

### Chọn version theo chính sách tường minh

Nếu server ưu tiên version cao nhất mà nó hỗ trợ, có thể mô tả bằng tập version hỗ trợ:

~~~java
import java.util.Collection;
import java.util.Comparator;
import java.util.Optional;
import java.util.Set;

record ProtocolVersion(int major, int minor) {}

final class VersionNegotiator {
    private static final Comparator<ProtocolVersion> ORDER =
            Comparator.comparingInt(ProtocolVersion::major)
                    .thenComparingInt(ProtocolVersion::minor);

    private VersionNegotiator() {}

    static Optional<ProtocolVersion> selectHighestCommon(
            Collection<ProtocolVersion> clientSupported,
            Set<ProtocolVersion> serverSupported) {

        return clientSupported.stream()
                .filter(serverSupported::contains)
                .max(ORDER);
    }
}
~~~

Đây là chính sách “chọn version cao nhất trong giao nhau”. Một hệ thống có thể chọn theo danh sách ưu tiên do server cấu hình, ví dụ ưu tiên 1.2 hơn 2.0 trong giai đoạn migration. Không để thứ tự của một HashSet quyết định version.

Nếu các minor version không liên tục hoặc có nhánh compatibility riêng, dùng danh sách version hỗ trợ chính xác thay vì chỉ gửi minMinor/maxMinor rồi giả định mọi minor ở giữa đều được hỗ trợ.

## 5. Capability negotiation khác version negotiation

Version cho biết bộ quy tắc wire chung; **capability** cho biết một tính năng cụ thể đã được cả hai bên hỗ trợ hay chưa.

Ví dụ:

| Capability | Ý nghĩa |
|---|---|
| 0x0001 | Hỗ trợ trace context |
| 0x0002 | Hỗ trợ payload compression |
| 0x0003 | Hỗ trợ server push |
| 0x0004 | Hỗ trợ streaming response |
| 0x0005 | Hỗ trợ request cancellation |

Client quảng bá capability nó hiểu; server trả capability được chọn trong tập giao nhau:

\[
NegotiatedCapabilities = ClientCapabilities \cap ServerCapabilities
\]

~~~java
import java.util.HashSet;
import java.util.Set;

final class CapabilityNegotiator {
    private CapabilityNegotiator() {}

    static Set<Integer> intersection(
            Set<Integer> client, Set<Integer> server) {
        Set<Integer> selected = new HashSet<>(client);
        selected.retainAll(server);
        return Set.copyOf(selected);
    }
}
~~~

Chỉ dùng tính năng sau khi nó xuất hiện trong tập đã thương lượng. Không suy luận rằng client hỗ trợ compression chỉ vì nó gửi một field có tên `compression`.

Một capability có thể có semantics quan trọng hơn một field. Ví dụ `serverPush` thay đổi hướng message và ảnh hưởng state machine; nếu server gửi push trước khi capability được chọn, client cũ có thể coi đó là message không hợp lệ.

Version và capability phối hợp như sau:

- Version định nghĩa encoding và semantics cơ bản.
- Capability bật tính năng mở rộng đã được hai bên đồng ý.
- Field optional có thể được phép trong một version nhưng chỉ có ý nghĩa khi capability liên quan đã được thương lượng.
- Capability không thay thế authentication/authorization: biết tính năng không đồng nghĩa được phép dùng tính năng.

Không quảng bá capability mà server không thực sự triển khai trên node đang phục vụ. Khi rollout theo cụm, các node phải có chính sách capability nhất quán hoặc load balancer phải route client tới node phù hợp.

## 6. Trường tùy chọn và default an toàn

Một field optional cần định nghĩa rõ **điều gì xảy ra khi field không xuất hiện**.

| Field | Khi vắng mặt | Có thể bỏ qua ở client cũ? |
|---|---|---|
| traceId | Không có trace context do caller cung cấp | Thường có, nếu chỉ phục vụ quan sát |
| deadlineMs | Dùng timeout mặc định của server | Có, nếu semantics cũ vẫn an toàn |
| locale | Dùng locale mặc định | Có, nếu không ảnh hưởng bảo mật |
| compression | Không nén | Chỉ dùng khi capability được thương lượng |
| tenantScope | Không được tự suy ra quyền truy cập | Không được thay bằng quyền mặc định rộng |
| authorizationProof | Request chưa được xác thực | Không được coi như field có thể bỏ qua |

**Default phải an toàn và ổn định.** Nếu field `adminOverride` vắng mặt, không được mặc định thành true. Nếu field `tenantScope` vắng mặt, không được tự chọn tenant đầu tiên hoặc mở rộng quyền. Field optional không có nghĩa semantics của nó không quan trọng.

Phân biệt ba trạng thái:

1. Field **không xuất hiện**: sender không cung cấp hoặc chưa hỗ trợ field.
2. Field xuất hiện với giá trị **rỗng/zero**: sender chủ động gửi giá trị đó.
3. Field biểu diễn **null**: chỉ có ý nghĩa nếu wire format định nghĩa null riêng.

Ví dụ `deadlineMs` không xuất hiện có thể nghĩa “dùng server default”; `deadlineMs = 0` có thể nghĩa “không chờ” hoặc không hợp lệ. Không gộp hai trường hợp nếu contract khác nhau.

### Khi nào field optional không đủ?

Nếu tính năng mới làm thay đổi cách hiểu của message cũ, chỉ thêm một field optional là chưa đủ. Ví dụ `payloadFormat=2` làm payload được diễn giải theo schema hoàn toàn khác; client cũ bỏ qua field nhưng vẫn đọc payload theo schema cũ, dẫn tới parse sai. Khi đó cần capability/version riêng, message type mới hoặc major version mới.

## 7. TLV: cách biểu diễn trường mở rộng

Một format TLV (Type-Length-Value) giúp thêm field mà không phải đổi vị trí của các field hiện có:

~~~text
+----------------+----------+----------------+------------------+
| Tag / Type     | Flags    | Length         | Value            |
| 2 bytes        | 1 byte   | 4 bytes        | N bytes          |
+----------------+----------+----------------+------------------+

Ví dụ payload:
Tag 0x0001: traceId
Tag 0x0002: deadlineMs
Tag 0x0003: clientLabel

Reader cũ hiểu tag 0x0001 và 0x0002,
gặp tag 0x0003 thì bỏ qua nếu trường đó không critical.
~~~

Để forward compatibility có thể hoạt động, protocol phải quy định:

- Tag/field ID không được tái sử dụng với ý nghĩa khác.
- Reader phải kiểm tra length trước khi cấp phát hoặc đọc value.
- Unknown non-critical field có thể bỏ qua đúng theo length.
- Unknown critical field phải làm message bị từ chối vì reader không thể đảm bảo semantics.
- Flags chưa biết hoặc reserved bits phải được xử lý theo quy tắc rõ ràng.
- Field đơn trị không được xuất hiện lặp; field lặp phải được đánh dấu trong schema.
- Thứ tự field có được tự do hay không phải được định nghĩa.
- Giới hạn tổng payload và giới hạn từng field phải được áp dụng.

### Critical và non-critical

| Trường hợp | Cách xử lý |
|---|---|
| Tag đã biết, flags hợp lệ | Parse và validate value |
| Tag chưa biết, non-critical | Bỏ qua đúng số byte length |
| Tag chưa biết, critical | Từ chối message hoặc đóng theo policy |
| Tag đã biết nhưng value sai độ dài | Protocol error |
| Flags có reserved bit không được định nghĩa | Từ chối theo contract |
| Field đơn trị bị lặp | Từ chối hoặc xử lý theo quy tắc lặp đã công bố |

Không bỏ qua unknown critical field rồi tiếp tục như thể message vẫn có cùng ý nghĩa. Field critical có thể thay đổi điều kiện thực thi, semantics thanh toán, quyền truy cập hoặc cách diễn giải payload.

### Unknown enum và unknown message type

Enum cần quy tắc cho giá trị chưa biết. Một enum mang ý nghĩa hiển thị hoặc telemetry có thể cho phép fallback UNKNOWN; enum điều khiển quyền truy cập hoặc trạng thái giao dịch không nên tự động map sang giá trị mặc định có quyền rộng hơn.

Message type chưa biết cũng cần được định nghĩa: chỉ loại message được đánh dấu ignorable mới có thể bỏ qua an toàn; còn message bắt buộc phải hiểu thì trả protocol error. Không giả định mọi message type mới đều có thể bỏ qua.

## 8. Ví dụ parser TLV an toàn bằng ByteBuf

Giả sử mỗi TLV có header 7 byte:

- Tag: 2 byte unsigned.
- Flags: 1 byte; bit 0 là CRITICAL, các bit còn lại đang reserved.
- Length: 4 byte unsigned, biểu diễn số byte value.
- Value: đúng số byte được khai báo.

Parser sau minh họa cách bỏ qua unknown non-critical field và từ chối unknown critical field:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.handler.codec.CorruptedFrameException;

import java.util.HashMap;
import java.util.Map;
import java.util.Set;

final class TlvParser {
    static final int TLV_HEADER_BYTES = 7;
    static final int FLAG_CRITICAL = 0x01;
    static final int MAX_FIELD_BYTES = 16 * 1024;

    private TlvParser() {}

    static Map<Integer, byte[]> parse(
            ByteBuf input, Set<Integer> knownTags) {

        Map<Integer, byte[]> fields = new HashMap<>();

        while (input.isReadable()) {
            if (input.readableBytes() < TLV_HEADER_BYTES) {
                throw new CorruptedFrameException("truncated TLV header");
            }

            int tag = input.readUnsignedShort();
            int flags = input.readUnsignedByte();
            long length = input.readUnsignedInt();

            // Ví dụ này chỉ định nghĩa bit CRITICAL.
            if ((flags & ~FLAG_CRITICAL) != 0) {
                throw new CorruptedFrameException("unknown TLV flags");
            }

            // Kiểm tra trước khi cast long sang int hoặc cấp phát.
            if (length > MAX_FIELD_BYTES
                    || length > input.readableBytes()) {
                throw new CorruptedFrameException("invalid TLV length");
            }

            if (!knownTags.contains(tag)) {
                if ((flags & FLAG_CRITICAL) != 0) {
                    throw new CorruptedFrameException(
                            "unknown critical TLV");
                }

                // Unknown non-critical field: bỏ qua đúng length.
                input.skipBytes((int) length);
                continue;
            }

            // Các tag trong ví dụ là field đơn trị.
            if (fields.containsKey(tag)) {
                throw new CorruptedFrameException("duplicate TLV tag");
            }

            byte[] value = new byte[(int) length];
            input.readBytes(value);
            fields.put(tag, value);
        }

        return Map.copyOf(fields);
    }
}
~~~

Parser này nhận một `ByteBuf` đã được framing giới hạn. Nó tiêu thụ reader index của input. Caller phải tuân thủ ownership của buffer; không giữ input sau khi decoder đã release. Parser giới hạn kích thước từng field và kiểm tra length còn lại trước khi cấp phát.

Các field đã biết vẫn cần **validate theo schema cụ thể**. Ví dụ `traceId` phải có đúng 16 byte; `deadlineMs` có thể phải có đúng 4 hoặc 8 byte; `clientLabel` cần UTF-8 hợp lệ và giới hạn độ dài. Parser TLV tổng quát không thay thế validation semantics.

Đoạn code coi mọi tag đã biết là đơn trị. Nếu protocol có repeated field như danh sách route hoặc nhiều metadata entries, phải khai báo tag đó là repeatable và trả về list theo schema; không âm thầm ghi đè giá trị trước bằng giá trị sau.

## 9. Định nghĩa schema và default cho optional fields

Ví dụ schema của DATA message:

| Tag | Tên | Kiểu | Optional | Default khi vắng mặt | Quy tắc |
|---:|---|---|---|---|---|
| 0x0001 | traceId | 16 bytes | Có | Không có trace context | Không dùng làm danh tính |
| 0x0002 | deadlineMs | unsigned integer | Có | Server áp dụng deadline mặc định | Clamp theo server max |
| 0x0003 | clientLabel | UTF-8 | Có | Empty/unspecified | Giới hạn byte và ký tự |
| 0x0004 | compression | enum | Có | NONE | Chỉ bật nếu capability đã thương lượng |
| 0x0005 | priority | enum | Có | NORMAL | Server có thể áp chính sách riêng |

Một schema tốt nên ghi:

- Tag ID và tên field.
- Kiểu wire, byte order, độ dài cố định hay biến đổi.
- Field có thể vắng mặt hay không.
- Default chính xác và semantics của default.
- Có được lặp hay không.
- Flags nào được phép.
- Giới hạn kích thước và miền giá trị.
- Version/capability đầu tiên hỗ trợ.
- Cách reader cũ xử lý field không biết.
- Chính sách deprecation và thời điểm ngừng gửi.

**Default phải được áp dụng ở một tầng thống nhất.** Nếu client coi field vắng mặt là NORMAL nhưng server coi là HIGH, hai bên có thể cùng parse thành công nhưng không còn tương thích về hành vi.

## 10. Netty pipeline cho versioned protocol

Một pipeline TCP có thể tách framing, message decoding, version negotiation và session handling:

~~~text
Inbound TCP bytes
       |
       v
[ SslHandler ]                  (nếu dùng TLS)
       |
       v
[ LengthFieldBasedFrameDecoder ]
       |
       v
[ VersionedMessageDecoder ]
       |
       v
[ VersionNegotiationHandler ]
       |
       v
[ SessionHandler ]
       |
       v
[ BusinessHandler ]

Outbound đi ngược:
Business/Session
       |
       v
VersionedMessageEncoder
       |
       v
SslHandler
       |
       v
TCP transport
~~~

Thứ tự `addLast` cần tính theo cả hai hướng:

- Inbound đi từ head tới tail.
- Outbound bắt đầu từ context gọi write và đi ngược về head.
- Encoder cần nằm **trước** handler gọi `writeAndFlush(WireMessage)` trong thứ tự pipeline, để outbound event đi qua encoder.
- `SslHandler` nằm trước framing/codec ở pipeline để application decoder làm việc với plaintext đã giải mã và outbound data được mã hóa trước khi ra socket.

Ví dụ cấu hình:

~~~java
pipeline.addLast("ssl", sslHandler); // Nếu TLS được bật.
pipeline.addLast("frame",
        new LengthFieldBasedFrameDecoder(
                MAX_FRAME_BYTES, 10, 4, 0, 0, true));
pipeline.addLast("messageDecoder", new VersionedMessageDecoder());
pipeline.addLast("messageEncoder", new VersionedMessageEncoder());
pipeline.addLast("versionNegotiation",
        new VersionNegotiationHandler(serverPolicy));
pipeline.addLast("session", new SessionHandler());
~~~

`VersionNegotiationHandler` phải chặn application message trước khi chọn version xong. `SessionHandler` chỉ nhận message theo version/capability đã chọn. Không cho từng handler tự đọc version từ một field global hoặc tự thay đổi negotiated state không đồng bộ.

## 11. Ví dụ wire envelope có version

Để minh họa, ta dùng envelope 14 byte:

| Trường | Offset | Kích thước | Ý nghĩa |
|---|---:|---:|---|
| Magic | 0 | 2 | Nhận diện protocol |
| Major | 2 | 1 | Major version |
| Minor | 3 | 1 | Minor version |
| Type | 4 | 1 | Message type |
| Flags | 5 | 1 | Cờ message |
| Request ID | 6 | 4 | Correlation ID |
| Payload length | 10 | 4 | Số byte payload |
| Payload | 14 | N | Payload theo version/type |

Trong bootstrap handshake, major/minor có thể dùng giá trị bootstrap cố định đã dành riêng. Sau khi server trả HELLO_ACK, các application message phải mang version đã chọn.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.MessageToMessageDecoder;

import java.util.List;

record WireMessage(
        int major,
        int minor,
        int type,
        int flags,
        int requestId,
        byte[] payload) {

    WireMessage {
        payload = payload == null ? new byte[0] : payload.clone();
    }

    @Override
    public byte[] payload() {
        return payload.clone();
    }
}

final class VersionedMessageDecoder
        extends MessageToMessageDecoder<ByteBuf> {

    static final int MAGIC = 0x4E54;
    static final int HEADER_BYTES = 14;
    static final int MAX_PAYLOAD_BYTES = 64 * 1024;

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf frame,
            List<Object> out) {

        if (frame.readableBytes() < HEADER_BYTES) {
            throw new CorruptedFrameException("short envelope");
        }

        int start = frame.readerIndex();
        int magic = frame.getUnsignedShort(start);
        int major = frame.getUnsignedByte(start + 2);
        int minor = frame.getUnsignedByte(start + 3);
        int type = frame.getUnsignedByte(start + 4);
        int flags = frame.getUnsignedByte(start + 5);
        int requestId = frame.getInt(start + 6);
        long payloadLength = frame.getUnsignedInt(start + 10);

        if (magic != MAGIC) {
            throw new CorruptedFrameException("bad magic");
        }
        if ((flags & 0xF0) != 0) {
            throw new CorruptedFrameException("reserved flags set");
        }
        if (payloadLength > MAX_PAYLOAD_BYTES
                || payloadLength != frame.readableBytes() - HEADER_BYTES) {
            throw new CorruptedFrameException("invalid payload length");
        }

        byte[] payload = new byte[(int) payloadLength];
        frame.getBytes(start + HEADER_BYTES, payload);

        // DTO sở hữu byte[] độc lập; decoder release frame đầu vào
        // theo contract của MessageToMessageDecoder.
        out.add(new WireMessage(
                major, minor, type, flags, requestId, payload));
    }
}
~~~

Frame decoder phải được đặt trước message decoder:

~~~java
pipeline.addLast("frame",
        new LengthFieldBasedFrameDecoder(
                VersionedMessageDecoder.HEADER_BYTES
                        + VersionedMessageDecoder.MAX_PAYLOAD_BYTES,
                10, 4, 0, 0, true));
pipeline.addLast("messageDecoder", new VersionedMessageDecoder());
~~~

Trường length tại offset 10 biểu diễn payload, nên tổng frame length bằng 14 byte header cộng payload. Decoder envelope xác thực lại length và magic để không dựa hoàn toàn vào một tầng trước đó.

## 12. Kiểm tra version sau khi handshake

Sau khi chọn version, mỗi message cần tuân thủ version của phiên. Nếu negotiated version là 1.2 mà một message bất ngờ mang 2.0, server không nên tự diễn giải nó theo schema hiện tại.

~~~java
record NegotiatedProtocol(
        ProtocolVersion version,
        java.util.Set<Integer> capabilities) {

    NegotiatedProtocol {
        capabilities = java.util.Set.copyOf(capabilities);
    }
}

static void requireNegotiatedVersion(
        WireMessage message, NegotiatedProtocol negotiated) {

    if (message.major() != negotiated.version().major()
            || message.minor() != negotiated.version().minor()) {
        throw new IllegalArgumentException(
                "message version differs from negotiated session");
    }
}
~~~

Trong handler thật, lỗi version phải được ánh xạ thành protocol error/close theo policy; không ném exception tùy tiện ra ngoài event loop. Negotiated state thuộc connection và được cập nhật trên EventLoop. Khi Channel reconnect, negotiation phải chạy lại hoặc dùng cơ chế resume được protocol định nghĩa.

Không đổi version giữa phiên chỉ vì server vừa deploy phiên bản mới. Một phiên TCP đã thương lượng version thì thường giữ version đó đến khi đóng; muốn nâng cấp cần thủ tục renegotiation rõ ràng hoặc tạo connection mới.

## 13. Rollout thêm field mới mà không làm client cũ hỏng

Giả sử server muốn thêm `traceId` vào DATA. Một rollout an toàn có thể đi theo thứ tự:

1. **Định nghĩa schema:** chọn tag mới chưa dùng, kiểu, length, default, criticality và capability nếu cần.
2. **Nâng cấp server trước:** server hiểu field mới nhưng vẫn xử lý khi field vắng mặt.
3. **Kiểm tra compatibility:** chạy test client cũ với server mới và client mới ở chế độ chưa gửi field với server cũ.
4. **Nâng cấp client:** chỉ gửi field khi server quảng bá capability hoặc version hỗ trợ.
5. **Quan sát telemetry:** đo tỷ lệ session đã negotiate capability, tỷ lệ field xuất hiện, parse error và fallback.
6. **Bật tính năng:** chỉ bật semantics mới khi cả hai bên đã thương lượng.
7. **Deprecate cũ:** thông báo thời gian ngừng hỗ trợ và theo dõi client còn dùng version cũ.
8. **Loại bỏ có kế hoạch:** chỉ bỏ version cũ sau support window và migration plan.

~~~text
Giai đoạn A: Server mới hiểu field, vẫn chấp nhận field vắng mặt
     Old clients --------------------> New server

Giai đoạn B: Client mới thương lượng capability
     New clients <--- capability ---> New server
     Old clients --------------------> New server

Giai đoạn C: Client mới chỉ gửi field khi đã negotiate
     New clients -- traceId? --------> New server
     Old clients --------------------> New server (default cũ)

Giai đoạn D: Ngừng version cũ sau thời hạn hỗ trợ
     Chỉ sau telemetry và migration plan.
~~~

Không rollout client gửi field mới trước khi toàn bộ server node có thể đọc field đó, trừ khi client chỉ gửi khi node đích quảng bá capability tương ứng. Trong cụm rolling deployment, một client có thể kết nối lần lượt tới các node khác phiên bản; capability phải phản ánh **node đang phục vụ connection**, không phải giá trị cache lâu dài từ lần kết nối trước.

## 14. Deprecation và loại bỏ field cũ

Một field deprecated vẫn có thể cần đọc trong nhiều phiên bản để hỗ trợ client chưa nâng cấp. Quy trình tốt:

- Đánh dấu field deprecated trong schema và tài liệu.
- Không tái sử dụng tag ID.
- Server tiếp tục đọc field cũ trong thời gian hỗ trợ.
- Client mới ngừng gửi field cũ sau khi server đã hỗ trợ field thay thế.
- Telemetry đếm tỷ lệ sử dụng field cũ theo version/capability.
- Nếu field cũ có thể mâu thuẫn với field mới, quy định precedence hoặc từ chối khi cả hai cùng xuất hiện.
- Chỉ loại bỏ parser cũ khi hết support window và có chính sách tương thích rõ.

Ví dụ `userName` được thay bằng `principalId`. Không nên âm thầm dùng `userName` làm `principalId` nếu hai khái niệm không đồng nhất. Trong giai đoạn chuyển đổi, có thể nhận cả hai nhưng phải định nghĩa nguồn có thẩm quyền, xử lý mismatch và tránh dùng giá trị client gửi để quyết định identity đã xác thực.

## 15. Bảo mật khi thương lượng version và parse field mở rộng

Version negotiation và optional fields là bề mặt đầu vào không đáng tin cậy. Một số rủi ro:

- **Downgrade:** kẻ trung gian ép hai bên chọn version cũ có lỗ hổng.
- **Oversized length:** field hoặc frame khai báo kích thước quá lớn để ép tích lũy/cấp phát.
- **Unknown critical field bị bỏ qua:** hai bên thực hiện semantics khác nhau.
- **Duplicate field ambiguity:** parser này lấy giá trị đầu, parser khác lấy giá trị cuối.
- **Conflicting defaults:** client/server diễn giải field vắng mặt khác nhau.
- **Capability spoofing:** client khai báo tính năng nhưng không triển khai đúng.
- **Compression bomb:** payload nhỏ giải nén thành lượng dữ liệu rất lớn.
- **Parser differential:** hai implementation diễn giải cùng byte stream khác nhau.

Biện pháp:

1. Thực hiện negotiation qua TLS hoặc bảo vệ transcript handshake bằng cơ chế xác thực phù hợp.
2. Ràng buộc selected version và negotiated capabilities vào phiên đã xác thực; không fallback tùy tiện khi handshake lỗi.
3. Đặt max frame length, max field length, max số field và giới hạn nesting.
4. Kiểm tra unsigned length trước khi cast, cấp phát hoặc cộng offset; tránh integer overflow.
5. Quy định duplicate handling, flags, reserved bits và unknown critical semantics.
6. Validate UTF-8, enum, numeric range và payload theo schema.
7. Không coi capability là quyền truy cập; authorization vẫn phải thực hiện độc lập.
8. Với compression, giới hạn decompressed bytes, expansion ratio và thời gian xử lý.
9. Không đưa secret, token hoặc payload nhạy cảm vào lỗi parser/log.
10. Test bằng corpus/fuzz input để tìm trường hợp parser hai phía diễn giải khác nhau.

### Giới hạn memory và backpressure

Thêm field hoặc capability mới có thể làm payload lớn hơn, đặc biệt khi bật compression, streaming hoặc metadata mở rộng. Version/capability negotiation không phải quota: vẫn phải giới hạn max frame, max field, số request in-flight và kích thước hàng đợi. Trong Netty, theo dõi `Channel.isWritable()` và cấu hình `WriteBufferWaterMark`; khi Channel không writable, producer cần giảm tốc, tạm dừng hoặc từ chối công việc theo policy. Không tiếp tục giữ vô hạn `ByteBuf` chỉ vì hai bên đã thương lượng một tính năng truyền dữ liệu lớn.

### Version negotiation và TLS

Khi TLS được dùng, `SslHandler` thường nằm trước frame decoder để application codec xử lý plaintext sau giải mã. TLS handshake và application protocol negotiation là hai bước riêng:

~~~text
TCP connect
   |
   v
TLS handshake (SslHandler)
   |
   v
Application HELLO / version negotiation
   |
   v
Authentication / session activation
   |
   v
Application messages
~~~

Nếu dùng ALPN, hai bên có thể chọn application protocol tại tầng TLS, nhưng version/schema của message vẫn cần hợp đồng rõ. Không nhầm ALPN protocol name với mọi minor version/optional field trong message.

## 16. Kiểm thử compatibility bằng EmbeddedChannel

`EmbeddedChannel` phù hợp để kiểm tra frame codec, TLV parser, version checks và state transition mà không cần socket thật. Tuy nhiên, compatibility giữa hai thế hệ client/server cần thêm **golden wire fixtures** được tạo bởi implementation cũ/mới; chỉ test hai class mới trong cùng codebase có thể bỏ sót việc vô tình đổi format.

### 16.1. Kiểm tra unknown optional và unknown critical field

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.handler.codec.CorruptedFrameException;
import org.junit.jupiter.api.Test;

import java.util.Map;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.*;

class TlvParserTest {
    private static final int KNOWN_TRACE_ID = 0x0001;

    private static ByteBuf field(
            int tag, int flags, byte[] value) {
        ByteBuf out = Unpooled.buffer();
        out.writeShort(tag);
        out.writeByte(flags);
        out.writeInt(value.length);
        out.writeBytes(value);
        return out;
    }

    @Test
    void boQuaUnknownNonCriticalField() {
        ByteBuf input = Unpooled.buffer();
        input.writeShort(KNOWN_TRACE_ID);
        input.writeByte(0);
        input.writeInt(2);
        input.writeBytes(new byte[] {10, 11});

        input.writeShort(0x7000);
        input.writeByte(0); // Non-critical.
        input.writeInt(3);
        input.writeBytes(new byte[] {1, 2, 3});

        try {
            Map<Integer, byte[]> fields =
                    TlvParser.parse(input, Set.of(KNOWN_TRACE_ID));

            assertArrayEquals(
                    new byte[] {10, 11}, fields.get(KNOWN_TRACE_ID));
            assertEquals(1, fields.size());
        } finally {
            input.release();
        }
    }

    @Test
    void tuChoiUnknownCriticalField() {
        ByteBuf input = field(
                0x7001, TlvParser.FLAG_CRITICAL, new byte[] {1});

        try {
            assertThrows(CorruptedFrameException.class,
                    () -> TlvParser.parse(input, Set.of(KNOWN_TRACE_ID)));
        } finally {
            input.release();
        }
    }

    @Test
    void tuChoiFieldBiLap() {
        ByteBuf input = Unpooled.buffer();
        for (int i = 0; i < 2; i++) {
            input.writeShort(KNOWN_TRACE_ID);
            input.writeByte(0);
            input.writeInt(1);
            input.writeByte(i);
        }

        try {
            assertThrows(CorruptedFrameException.class,
                    () -> TlvParser.parse(input, Set.of(KNOWN_TRACE_ID)));
        } finally {
            input.release();
        }
    }
}
~~~

Test cần release buffer do test tự cấp phát. Parser tiêu thụ reader index nhưng không tự release input; ownership vẫn thuộc test/caller.

### 16.2. Kiểm tra lựa chọn version

~~~java
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.*;

class VersionNegotiatorTest {

    @Test
    void chonVersionCaoNhatTrongTapGiaoNhau() {
        var client = List.of(
                new ProtocolVersion(1, 0),
                new ProtocolVersion(1, 1),
                new ProtocolVersion(2, 0));

        var server = Set.of(
                new ProtocolVersion(1, 0),
                new ProtocolVersion(1, 1));

        assertEquals(
                new ProtocolVersion(1, 1),
                VersionNegotiator.selectHighestCommon(client, server)
                        .orElseThrow());
    }

    @Test
    void khongCoVersionChungThiTuChoi() {
        var client = Set.of(new ProtocolVersion(2, 0));
        var server = Set.of(new ProtocolVersion(1, 1));

        assertTrue(VersionNegotiator
                .selectHighestCommon(client, server)
                .isEmpty());
    }
}
~~~

### 16.3. Kiểm tra framing bằng EmbeddedChannel

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class VersionedFramingTest {

    @Test
    void frameCoTheDenThanhNhieuManh() {
        EmbeddedChannel channel = new EmbeddedChannel(
                new LengthFieldBasedFrameDecoder(
                        VersionedMessageDecoder.HEADER_BYTES
                                + VersionedMessageDecoder.MAX_PAYLOAD_BYTES,
                        10, 4, 0, 0, true));

        try {
            // Header 14 byte và payload "ABC".
            byte[] wire = new byte[] {
                    0x4E, 0x54, 1, 1, 7, 0,
                    0, 0, 0, 9,
                    0, 0, 0, 3,
                    'A', 'B', 'C'
            };

            channel.writeInbound(Unpooled.wrappedBuffer(
                    java.util.Arrays.copyOfRange(wire, 0, 8)));
            assertNull(channel.readInbound());

            channel.writeInbound(Unpooled.wrappedBuffer(
                    java.util.Arrays.copyOfRange(wire, 8, wire.length)));

            ByteBuf frame = channel.readInbound();
            assertNotNull(frame);
            try {
                assertEquals(17, frame.readableBytes());
            } finally {
                frame.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

`EmbeddedChannel` xác minh decoder xử lý fragmentation và test parser/state logic. Nó không chứng minh hai binary độc lập tương thích. Hãy bổ sung test matrix với frame fixtures từ release cũ/mới, client cũ/server mới và client mới/server cũ.

### 16.4. Compatibility test matrix

| Client fixture | Server parser | Kết quả mong đợi |
|---|---|---|
| v1, không có field mới | v1.1 | Parse thành công, áp dụng default |
| v1.1, có unknown non-critical field | v1 | Bỏ qua đúng length, giữ semantics cũ |
| v1.1, có unknown critical field | v1 | Từ chối có kiểm soát |
| v1, không quảng bá capability | v1.1 | Server không dùng tính năng mới |
| v2, không có major chung | v1 | Handshake từ chối, không parse như v1 |
| v1.1, field mới sai length | v1.1 | Protocol error |
| v1.1, duplicate single-value field | v1.1 | Từ chối theo schema |
| v1.1, optional field vắng mặt | v1.1 | Default đúng như tài liệu |

## 17. Anti-pattern khi tiến hóa protocol

| Anti-pattern | Hậu quả | Cách làm đúng |
|---|---|---|
| Thêm field bắt buộc vào minor version | Client cũ không gửi và server mới không xử lý được | Thêm optional field có default; nếu semantics bắt buộc thì capability/major mới |
| Tái sử dụng tag ID đã deprecated | Reader cũ hiểu nhầm ý nghĩa dữ liệu | Không tái sử dụng ID |
| Unknown field luôn bị parser từ chối | Forward compatibility kém | Bỏ qua unknown non-critical đúng length |
| Bỏ qua cả unknown critical field | Hai bên có thể thực thi semantics khác nhau | Từ chối nếu không hiểu field critical |
| Field vắng mặt mặc định quyền rộng | Lỗ hổng authorization | Default an toàn, xác thực/ủy quyền độc lập |
| Chọn version cao nhất client gửi mà server chưa hỗ trợ | Parse sai hoặc downgrade không rõ | Chọn từ giao nhau theo server policy |
| Tự fallback về version cũ khi handshake lỗi | Downgrade hoặc che lỗi protocol | Phân biệt không có version chung với handshake lỗi; không fallback mù |
| Dùng application version làm wire version | Release không liên quan làm phức tạp negotiation | Quản lý version wire riêng |
| Cùng field nhưng đổi semantics | Hai phiên bản parse được nhưng hành vi khác | Field mới hoặc major version |
| Không giới hạn length TLV | Memory exhaustion | Giới hạn frame, field và tổng số field |
| Không quy định duplicate fields | Parser hai bên chọn giá trị khác nhau | Reject hoặc định nghĩa repeated field |
| Dùng capability thay authorization | Client tự bật tính năng vượt quyền | Capability chỉ biểu thị khả năng; authorization riêng |
| Rollout client trước server | Request mới tới node chưa hỗ trợ | Server hiểu trước, client gửi sau khi negotiate |
| Chỉ test parser mới với fixture mới | Bỏ sót wire regression | Golden fixtures và cross-version matrix |

## 18. Checklist phát hành một thay đổi protocol

Trước khi thêm version, capability hoặc optional field, hãy trả lời:

- Thay đổi có giữ nguyên framing và semantics field cũ không?
- Nó thuộc patch, minor hay major theo chính sách protocol?
- Client/server cũ xử lý field mới thế nào?
- Unknown non-critical và unknown critical được phân biệt ra sao?
- Field vắng mặt có default chính xác nào?
- Giá trị zero, empty và null có khác nhau không?
- Tag ID/message type/enum value đã từng được dùng chưa?
- Length, flags, duplicate và reserved bits đã được kiểm tra chưa?
- Capability có được thương lượng trước khi dùng không?
- Version được chọn có được ràng buộc với session/TLS handshake không?
- Có fallback/downgrade policy được định nghĩa không?
- Có golden fixtures từ phiên bản cũ và mới không?
- Có test client cũ với server mới và ngược lại không?
- Rollout có server-first/capability gating/telemetry không?
- Deprecation window và ngày ngừng hỗ trợ đã được công bố chưa?
- Có giới hạn frame, queue, in-flight requests và backpressure không?

### Câu hỏi tự kiểm tra

1. **Backward compatibility là gì trong bài này?** Server/reader mới vẫn xử lý được dữ liệu từ client/writer cũ.
2. **Forward compatibility cần điều kiện nào?** Reader cũ phải có quy tắc an toàn để bỏ qua phần mở rộng không bắt buộc và giữ nguyên semantics cũ.
3. **Version negotiation chọn điều gì?** Một wire protocol version chung mà cả client và server đều hỗ trợ.
4. **Capability khác version thế nào?** Capability bật một tính năng cụ thể; version định nghĩa bộ quy tắc wire cơ bản.
5. **Khi nào thêm optional field là an toàn?** Khi field có default tương thích, không thay đổi semantics cũ và parser biết xử lý unknown field.
6. **Unknown non-critical TLV nên làm gì?** Kiểm tra length rồi bỏ qua đúng số byte.
7. **Unknown critical TLV nên làm gì?** Từ chối message/phiên theo policy vì không hiểu semantics bắt buộc.
8. **Vì sao không tái sử dụng tag ID?** Reader cũ có thể diễn giải field mới theo nghĩa cũ và xử lý sai.
9. **Field vắng mặt có giống giá trị zero không?** Không, trừ khi schema định nghĩa chúng tương đương.
10. **Có thể dùng capability như quyền truy cập không?** Không; authentication/authorization là cơ chế riêng.
11. **Vì sao version negotiation cần chống downgrade?** Kẻ trung gian hoặc fallback mù có thể ép hai bên dùng version yếu/cũ.
12. **EmbeddedChannel có chứng minh hai release tương thích không?** Không tự nó; cần golden wire fixtures và cross-version tests.
13. **Khi nào phải tăng major version?** Khi thay đổi framing/semantics bắt buộc khiến reader cũ không thể xử lý an toàn.
14. **Tại sao server nên hiểu field mới trước khi client gửi?** Để rolling deployment không gửi dữ liệu tới node chưa hỗ trợ.
15. **Một frame có length hợp lệ có chắc message tương thích không?** Không; parser còn phải kiểm tra version, type, field semantics và session state.

**Ghi nhớ:** Tiến hóa protocol an toàn cần ba lớp phối hợp: **version negotiation** chọn bộ quy tắc chung, **capability negotiation** bật tính năng mà hai bên cùng hiểu, và **optional fields có default rõ ràng** cho phép mở rộng dữ liệu. Giữ nguyên semantics field cũ, không tái sử dụng tag ID, bỏ qua unknown non-critical đúng length và từ chối unknown critical. Trong Netty, đặt framing/codec trước session handler, lưu negotiated state theo Channel, bảo vệ handshake bằng TLS phù hợp, giới hạn kích thước và kiểm thử bằng golden fixtures cùng EmbeddedChannel để các thế hệ client/server có thể cùng tồn tại trong quá trình rollout.
