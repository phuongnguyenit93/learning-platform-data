# Serialization không an toàn và dữ liệu không đáng tin cậy

## 1. Vì sao dữ liệu trên kết nối Netty phải được xem là không đáng tin cậy?

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, chúng ta xây dựng client/server bất đồng bộ bằng Netty, xử lý EventLoop, ChannelPipeline, codec, ByteBuf, TCP/UDP và TLS. Mỗi khi server nhận một gói tin hoặc một frame từ peer, dữ liệu đó có thể là dữ liệu hợp lệ do client chuẩn gửi tới, nhưng cũng có thể bị sửa, bị cắt, sai phiên bản, quá lớn, trùng lặp hoặc được tạo cố ý để làm hệ thống hoạt động sai.

Ví dụ: ứng dụng nhận yêu cầu tra cứu sản phẩm. Một client hợp lệ gửi ID `A123` dài 4 ký tự. Một client khác gửi length field tuyên bố payload dài 2 GiB; một client gửi chuỗi UTF-8 sai; client thứ ba gửi JSON có trường kiểu đối tượng để ép server dựng một class bất ngờ. Nếu server tin hoàn toàn vào payload, lỗi có thể xuất hiện **trước cả khi mã nghiệp vụ chạy**.

**Serialization** là chuyển dữ liệu/đối tượng thành biểu diễn có thể truyền hoặc lưu trữ, như bytes, JSON hay Protocol Buffers. **Deserialization** là đọc biểu diễn đó thành giá trị hoặc đối tượng trong chương trình. Bước deserialization đặc biệt nhạy cảm vì parser phải giải thích bytes do bên ngoài kiểm soát.

Mục tiêu của bài học trong chương **Bảo vệ giao thức** là thiết kế ranh giới tin cậy rõ ràng: nhận bytes có giới hạn, xác định đúng frame, giải mã thành cấu trúc dữ liệu được cho phép, kiểm tra ngữ nghĩa, xác thực/phân quyền rồi mới gọi nghiệp vụ. Đồng thời, toàn bộ quá trình cần bảo vệ EventLoop khỏi tác vụ blocking hoặc chi phí CPU/bộ nhớ vô hạn.

## 2. Những điều mà một peer có thể kiểm soát

Một peer không đáng tin cậy có thể chủ động chọn:

- Số lượng kết nối, tần suất và nhịp gửi dữ liệu; với TCP, peer có thể gửi từng mẩu rất nhỏ để kéo dài thời gian ghép frame.
- Giá trị của **length field**, phiên bản giao thức, mã loại thông điệp, ID, offset, số phần tử và dữ liệu lồng nhau.
- Nội dung chuỗi, ký tự Unicode, JSON keys, metadata, trường tùy chọn và trường không được định nghĩa.
- Thông tin nhận dạng tự khai trong payload; thông tin này **không tự động trở thành danh tính đã xác thực**.
- Thời điểm đóng kết nối hoặc bỏ dở thông điệp giữa chừng.

Ngay cả khi đường truyền sử dụng TLS, payload vẫn có thể được tạo bởi client đã xác thực nhưng bị lỗi hoặc có chủ đích tấn công. TLS hỗ trợ bảo mật đường truyền và xác thực endpoint khi cấu hình phù hợp; nó không tự thực hiện kiểm tra schema, giới hạn nội dung, phân quyền hay bảo đảm một lệnh nghiệp vụ hợp lệ.

Tư duy đúng là: **không tin bytes, không tin tên class/kiểu dữ liệu được khai báo trong bytes, không tin length, không tin kết quả parse trước khi kiểm tra quy tắc nghiệp vụ**.

## 3. Các dạng rủi ro của deserialization không an toàn

| Nhóm rủi ro | Cơ chế | Hậu quả có thể có |
|---|---|---|
| Dựng đối tượng tùy ý | Peer cung cấp metadata kiểu và thư viện tự chọn class/constructor | Chạy đường xử lý nguy hiểm trong object graph; trường hợp xấu có thể thực thi mã không mong muốn |
| Gadget chain | Các class sẵn có có hành vi đặc biệt khi giải tuần tự hóa | Dùng hành vi có sẵn để tạo side effect ngoài ý định |
| Cạn bộ nhớ | Length, array, collection hoặc chuỗi rất lớn; bộ đệm tăng vô hạn | OOM, direct memory pressure, GC kéo dài |
| Cạn CPU | Cấu trúc lồng quá sâu, regex/tạo đối tượng tốn kém, parse lặp | EventLoop bị nghẽn, tăng độ trễ cho nhiều Channel |
| Parser ambiguity | Trường trùng tên, nhiều cách mã hóa cùng một giá trị, số tràn, chuỗi Unicode khó chuẩn hóa | Hai thành phần hiểu cùng payload khác nhau, bỏ qua kiểm tra hoặc xử lý sai |
| Logic injection | Giá trị hợp lệ về mặt cú pháp nhưng bị dùng làm tên file, SQL, command, path hoặc class name | Sai phân quyền, truy cập trái phép hoặc injection ở tầng nghiệp vụ |
| Lỗi phiên bản | Client/server hiểu khác định dạng, mặc định các trường khác nhau | Chấp nhận yêu cầu sai hoặc mất tính tương thích |
| Rò rỉ thông tin | Ghi log nguyên payload hoặc trả stack trace/parser error chi tiết | Lộ token, dữ liệu cá nhân, cấu trúc nội bộ |

Serialization object graph tổng quát thường khó kiểm soát hơn một **message schema đơn giản**. Tuy vậy, chuyển từ Java serialization sang JSON/Protobuf không tự động giải quyết mọi rủi ro: dữ liệu vẫn cần bị giới hạn và kiểm tra ngữ nghĩa.

## 4. Vì sao không giải mã Java object tùy ý từ mạng?

Ví dụ cần tránh ở ranh giới mạng:

~~~java
// MÔ HÌNH KHÔNG AN TOÀN: tuyệt đối không dùng cho input không tin cậy.
ObjectInputStream in = new ObjectInputStream(socket.getInputStream());
Object obj = in.readObject();
// obj có thể kích hoạt hành vi phức tạp trong quá trình deserialize,
// ngay cả trước lúc chương trình thực hiện kiểm tra kiểu mong đợi.
~~~

`ObjectInputStream.readObject()` có thể khởi tạo object graph theo metadata trong stream; một số class hỗ trợ hook/callback deserialization hoặc tác dụng phụ ở quá trình dựng object. Chỉ kiểm tra `obj instanceof ExpectedType` **sau** khi gọi `readObject()` là quá muộn để ngăn mọi hành vi xảy ra trong lúc deserialization.

Trong Netty, các codec dựa trên Java serialization như `ObjectDecoder`/`ObjectEncoder` không phải lựa chọn thích hợp để nhận dữ liệu tùy ý từ client Internet. Việc giới hạn kích thước object stream là một lớp kiểm soát cần thiết nhưng chưa loại bỏ nguy cơ dựng object graph/class không mong muốn.

Đối với ứng dụng Java bắt buộc xử lý dữ liệu serialized đã tồn tại, cơ chế `ObjectInputFilter` (bộ lọc của Java) có thể giới hạn class, độ sâu graph, số references, bytes/array length theo chính sách. Đây là **biện pháp giảm thiểu trong hệ thống legacy**; không nên coi nó là giấy phép để công khai một endpoint nhận serialized Java object tùy ý. Ưu tiên chuyển sang message schema rõ ràng với các kiểu dữ liệu cụ thể.

Một số bẫy tương tự cần rà soát:

- JSON polymorphism cấu hình cho phép dữ liệu chỉ định tên class Java, chẳng hạn các cơ chế default typing quá rộng hoặc khai báo kiểu dùng tên class từ input.
- YAML parser hỗ trợ custom tags/constructors có thể khởi tạo class theo nội dung không tin cậy.
- Các thư viện object serialization khác như Hessian/Kryo khi được dùng với cơ chế class resolution không giới hạn.
- XML parser nếu bật xử lý external entities hoặc các tính năng nguy hiểm không cần thiết; đây là rủi ro cấu hình parser cần kiểm soát riêng.

Nguyên tắc thiết kế: **client chỉ gửi loại message đã được giao thức định nghĩa, không gửi yêu cầu “hãy dựng class X”**. Chọn kiểu bằng một mã enum nằm trong allowlist do server quyết định.

## 5. Ranh giới xử lý an toàn trong Netty

Một pipeline nhận TCP có thể đi qua các bước:

~~~mermaid
flowchart TD
    A[Socket / TLS bytes] --> B[Giới hạn kết nối và tốc độ nhận]
    B --> C[Frame decoder: giới hạn độ dài]
    C --> D[Schema decoder: version, type, field]
    D --> E[Validate cú pháp và ngữ nghĩa]
    E --> F[Xác thực phiên và phân quyền hành động]
    F --> G[Business handler]
    G --> H[Encoder phản hồi]
    C --> X[Từ chối / đóng / metric]
    D --> X
    E --> X
    F --> Y[Từ chối theo giao thức]
~~~

Thứ tự cụ thể phụ thuộc giao thức: một handshake xác thực riêng có thể diễn ra trước các business messages; TLS termination xảy ra trước xử lý payload ứng dụng. Nhưng các **giới hạn chi phí thấp** phải được áp dụng đủ sớm để payload bất thường không buộc hệ thống allocate/parse dữ liệu lớn.

Có ba tầng kiểm tra độc lập:

1. **Transport/framing:** bao nhiêu byte là một frame, frame có đầy đủ chưa, vượt giới hạn không, connection/read timeout thế nào?
2. **Schema/protocol:** version nào, loại thông điệp nào, mỗi trường dài bao nhiêu, cách mã hóa nào, có trường bắt buộc và trạng thái protocol hợp lệ không?
3. **Business/security:** người gửi đã xác thực chưa, có quyền thực hiện hành động không, ID thuộc tenant nào, dữ liệu có phù hợp ngữ cảnh không?

Một frame parse thành công mới chỉ vượt qua một phần hàng rào. Ví dụ, `{"accountId":"B"}` có thể là JSON hợp lệ nhưng người dùng A chưa chắc được truy cập tài khoản B.

## 6. Chặn frame quá lớn ngay khi ghép TCP

**TCP là byte stream, không bảo toàn ranh giới message.** Một lần `channelRead()` có thể chứa nửa frame hoặc nhiều frame. Không được mặc định một lần đọc TCP tương ứng một JSON/object hoàn chỉnh.

Ví dụ giao thức nhị phân đơn giản:

~~~text
0               3  4       5  6 ...
+----------------+----------+---------------------+
| bodyLength: u32| ver: u8  | type: u8 | payload |
+----------------+----------+---------------------+
  4 bytes            1 byte    1 byte    N bytes

bodyLength = 2 + N
totalFrameBytes = 4 + bodyLength
Byte order: network byte order (big-endian).
~~~

Một length field 4 byte do client kiểm soát **không** cho phép server cấp phát đúng số byte được khai báo nếu số đó vượt ngưỡng. Đặt ngân sách frame trước, ví dụ:

- `MAX_PAYLOAD_BYTES = 1024`: giới hạn payload theo framing của ví dụ.
- `MAX_FRAME_BYTES = 4 + 2 + 1024 = 1030`: bao gồm length field và hai byte header của body.
- Từng loại message có giới hạn ngữ nghĩa còn **chặt hơn**, ví dụ khóa lookup không quá 64 bytes.

Netty cung cấp `LengthFieldBasedFrameDecoder` để ghép frame theo length field và từ chối frame vượt ngưỡng:

~~~java
private static final int MAX_FRAME_BYTES = 4 + 2 + 1024;

pipeline.addLast("frame", new LengthFieldBasedFrameDecoder(
    MAX_FRAME_BYTES, // maxFrameLength: 1030 bytes
    0,               // lengthFieldOffset
    4,               // lengthFieldLength
    0,               // lengthAdjustment
    4                // initialBytesToStrip: bỏ trường độ dài
));
pipeline.addLast("protocol", new StrictBinaryHandler());
~~~

Ở cấu hình này, length field là **số byte body** tính từ sau chính length field. Decoder bỏ 4 byte đầu nên handler tiếp theo thấy `[version][type][payload]`. Cấu hình offset/adjustment phải khớp chính xác định dạng thực tế. Nếu length trong giao thức bao gồm cả header hoặc có trailer, cần thay đổi công thức và kiểm thử bằng các frame biên.

`LengthFieldBasedFrameDecoder` có thể phát sinh `TooLongFrameException` khi nhận frame quá lớn. Ứng dụng phải có đường xử lý lỗi và đóng Channel hoặc áp dụng chính sách rõ ràng. Đừng tiếp tục chờ đủ hàng gigabyte chỉ để biết payload sai. Đồng thời, với mạng có khách gửi byte rất chậm, cần thêm **deadline nhận đủ frame**, giới hạn kết nối và rate limit; max length đơn lẻ không ngăn hoàn toàn slowloris.

## 7. Ví dụ Netty: decode kiểu cố định, UTF-8 nghiêm ngặt và whitelist

Đây là ví dụ tự chứa ở **tầng protocol**; nó cố ý không dùng Java object deserialization, class names do client gửi hay reflection. Các loại message được định nghĩa trước:

- `PING (type=1)`: payload rỗng, server trả `PONG (type=3)`.
- `LOOKUP (type=2)`: payload là khóa sản phẩm UTF-8, tối đa 64 bytes, chỉ chấp nhận ký tự ASCII trong bộ `A-Z a-z 0-9 _ -`. Server trả `ACCEPTED (type=4)` để minh họa response. Trong hệ thống thật, handler nghiệp vụ sẽ thực hiện truy vấn có kiểm tra quyền.
- Mọi type khác, version khác, UTF-8 sai hoặc dữ liệu thừa bất hợp lệ đều bị từ chối.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

final class StrictBinaryHandler extends SimpleChannelInboundHandler<ByteBuf> {
    private static final int VERSION = 1;
    private static final int TYPE_PING = 1;
    private static final int TYPE_LOOKUP = 2;
    private static final int TYPE_PONG = 3;
    private static final int TYPE_ACCEPTED = 4;
    private static final int MAX_KEY_BYTES = 64;

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf body) {
        if (body.readableBytes() < 2) {
            ctx.close();
            return;
        }

        int version = body.readUnsignedByte();
        int type = body.readUnsignedByte();
        if (version != VERSION) {
            ctx.close();
            return;
        }

        int remaining = body.readableBytes();

        if (type == TYPE_PING) {
            // PING không có payload; bytes thừa là lỗi schema.
            if (remaining != 0) {
                ctx.close();
                return;
            }
            writeReply(ctx, TYPE_PONG, new byte[0]);
            return;
        }

        if (type == TYPE_LOOKUP) {
            if (remaining < 1 || remaining > MAX_KEY_BYTES) {
                ctx.close();
                return;
            }

            byte[] rawKey = new byte[remaining];
            body.readBytes(rawKey);

            final String key;
            try {
                // Mặc định nhiều API thay thế byte lỗi bằng U+FFFD;
                // với identifier giao thức, phải từ chối dữ liệu sai.
                CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT);
                key = decoder.decode(ByteBuffer.wrap(rawKey)).toString();
            } catch (CharacterCodingException malformed) {
                ctx.close();
                return;
            }

            if (!validProductKey(key)) {
                ctx.close();
                return;
            }

            // Đây chỉ là xác nhận message có schema hợp lệ.
            // Một handler nghiệp vụ thật còn phải authn/authz và
            // dùng service bất đồng bộ hoặc pool riêng nếu truy vấn blocking.
            writeReply(ctx, TYPE_ACCEPTED,
                "ACCEPTED".getBytes(StandardCharsets.UTF_8));
            return;
        }

        // Không tin type bất kỳ, kể cả loại chỉ dành cho phía server.
        ctx.close();
    }

    private static boolean validProductKey(String key) {
        if (key.isEmpty() || key.length() > MAX_KEY_BYTES) {
            return false;
        }
        for (int i = 0; i < key.length(); i++) {
            char c = key.charAt(i);
            boolean allowed = (c >= 'A' && c <= 'Z')
                || (c >= 'a' && c <= 'z')
                || (c >= '0' && c <= '9')
                || c == '_' || c == '-';
            if (!allowed) {
                return false;
            }
        }
        return true;
    }

    private static void writeReply(
            ChannelHandlerContext ctx, int type, byte[] payload) {
        // Phản hồi cũng tuân theo cùng framing:
        // 4 bytes bodyLength + 1 version + 1 type + payload.
        ByteBuf out = ctx.alloc().buffer(4 + 2 + payload.length);
        out.writeInt(2 + payload.length);
        out.writeByte(VERSION);
        out.writeByte(type);
        out.writeBytes(payload);
        ctx.writeAndFlush(out);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // Tại biên protocol, hạn chế trả parser internals cho client.
        // Ghi metric/log đã lọc theo chính sách hệ thống.
        ctx.close();
    }
}
~~~

Chú ý cách ghép pipeline:

~~~java
// Ví dụ cho TCP đã qua TLS nếu SslHandler được dùng phía trước.
// Mỗi Channel có một bộ decoder/handler riêng.
pipeline.addLast("frame", new LengthFieldBasedFrameDecoder(
    4 + 2 + 1024, 0, 4, 0, 4
));
pipeline.addLast("strict", new StrictBinaryHandler());
// Không gắn LengthFieldPrepender ở outbound trong ví dụ này,
// vì writeReply() đã tự ghi trường bodyLength.
~~~

Trong hệ thống thật, các import Netty cho `LengthFieldBasedFrameDecoder`, bootstrap và `SslHandler` được bổ sung tại nơi cấu hình pipeline. Nếu đặt `LengthFieldPrepender` outbound đồng thời với `writeReply()` như trên, sẽ **ghi độ dài hai lần** và làm sai wire format. Chỉ chọn **một** thành phần có trách nhiệm thêm length field.

Những điểm quan trọng của ví dụ:

1. Frame được giới hạn **trước khi** đi vào handler nghiệp vụ; handler kiểm tra schema theo version và type cố định.
2. Các phép đọc dùng `readableBytes()` và `readUnsignedByte()`, tránh đọc vượt phần còn lại. Không cấp phát theo length field chưa bị giới hạn.
3. Identifier được decode bằng UTF-8 chế độ từ chối byte lỗi, sau đó kiểm tra tập ký tự và độ dài; không dùng identifier nhận được để chọn class hay thực thi lệnh.
4. `SimpleChannelInboundHandler<ByteBuf>` mặc định tự release inbound ByteBuf sau `channelRead0()`. Ví dụ xử lý hoàn toàn trong callback nên không lưu giữ buffer sau khi method kết thúc.
5. Không có DB/HTTP/blocking call trong EventLoop. Đoạn phản hồi `ACCEPTED` chỉ minh họa tính hợp lệ của message, **chưa chứng minh truy vấn hay nghiệp vụ thành công**.

Đây là một ví dụ giảng dạy, không phải toàn bộ server production: ứng dụng còn cần TLS/authentication nếu phù hợp, deadline đọc frame, quota theo Channel/IP/principal, kiểm soát outbound queue, audit log an toàn, shutdown và chính sách trả lỗi chính xác. Việc đóng Channel với input sai là một lựa chọn cho giao thức ví dụ; các protocol khác có thể trả lỗi có giới hạn rồi đóng hoặc cho phép phục hồi theo contract.

## 8. Kiểm tra cấu trúc chưa đủ: validate ngữ nghĩa và trạng thái

Dữ liệu “deserialize được” chưa chắc hợp lệ. Hãy xác định hợp đồng cho **từng** field:

| Kiểm tra | Ví dụ |
|---|---|
| Kiểu và phiên bản | Chỉ nhận version 1, type thuộc allowlist |
| Kích thước bytes | Frame tối đa 1030 bytes; khóa tối đa 64 bytes |
| Phạm vi số | `quantity` từ 1 đến 100; kiểm tra trước cộng/nhân để tránh overflow |
| Chuỗi | Định nghĩa UTF-8 strict, tối đa N bytes/ký tự và tập ký tự hợp lệ |
| Collection | Giới hạn số phần tử, độ sâu, kích thước từng phần tử và tổng |
| Trường bắt buộc | Thiếu `requestId` thì từ chối, không tự suy đoán |
| Trường trùng/không biết | Có chính sách rõ ràng: reject, bỏ qua có kiểm soát hoặc negotiation |
| Trạng thái protocol | Không nhận lệnh nghiệp vụ trước authentication/handshake |
| Xác thực | Danh tính lấy từ cơ chế đã xác thực, không từ tên client tự khai |
| Phân quyền | Kiểm tra quyền theo tài nguyên/tenant ngay trước thao tác |
| Chống lặp nếu cần | Request ID, sequence/nonce, deadline, idempotency key |

Ví dụ JSON có hai trường `"role"` cùng tên có thể được parser A hiểu là giá trị đầu tiên nhưng parser B lấy giá trị cuối cùng. Nếu gateway và backend dùng cách hiểu khác, có thể xảy ra **parser differential**. Trong giao thức yêu cầu nhất quán cao, hãy cấu hình reject duplicate keys khi parser hỗ trợ, hoặc chuẩn hóa và xác thực trên cùng biểu diễn có quy tắc nhất quán.

Với số nguyên, không nên làm kiểu `int total = count * unitSize` rồi mới kiểm tra vì phép nhân có thể đã overflow. Kiểm tra phạm vi trước hoặc dùng `Math.multiplyExact`/kiểu số đủ rộng theo thiết kế. Với length field nhị phân, parser cần hiểu dấu, endian và đơn vị đo (bytes hay số phần tử) một cách tường minh.

Nếu giao thức hỗ trợ nén, phải giới hạn **cả kích thước trước và sau giải nén**. Một payload nén rất nhỏ có thể bung thành dữ liệu cực lớn; giới hạn frame nén không đủ để tránh decompression bomb.

## 9. JSON, Protobuf và định dạng khác có an toàn tuyệt đối không?

Không có định dạng serialization nào tự động làm input trở nên đáng tin.

### JSON

JSON dễ quan sát, hữu dụng cho API, nhưng cần:

- Deserialize vào DTO/schema **được định nghĩa sẵn**, kiểm soát unknown fields và required fields.
- Tránh bật cơ chế chọn class tùy ý dựa trên trường type trong JSON; nếu cần polymorphism, ánh xạ một enum discriminator sang allowlist kiểu đã định nghĩa.
- Giới hạn số bytes, độ sâu, độ dài chuỗi, số trường, số phần tử và kích thước collection trước/trong parse theo khả năng thư viện.
- Quy định duplicate field, xử lý số lớn, null/default và Unicode sao cho gateway/backend nhất quán.
- Không dùng toàn bộ JSON làm template, SQL, shell command, file path hoặc dynamic class name mà thiếu kiểm tra theo ngữ cảnh.

### Protocol Buffers / schema-first binary

Schema giúp cố định field number, type và cách giải mã, hạn chế nhu cầu dựng class tùy ý. Tuy nhiên vẫn cần giới hạn **serialized size**, recursion depth, repeated field count, unknown fields, nested messages và quy tắc nghiệp vụ. Unknown fields có thể được giữ lại trong một số cách xử lý; phải cân nhắc chi phí và chính sách compatibility. Không dùng protobuf như một cơ chế phân quyền.

### YAML, XML, CBOR/MessagePack và custom binary

Các định dạng này vẫn có thể gặp cấu hình parser nguy hiểm, object construction quá rộng, cấu trúc lồng sâu, alias/reference expansion, độ dài bất thường hoặc lỗi parser. Chỉ bật tính năng cần thiết và dùng schema/allowlist cùng resource limits. Custom binary có thể nhỏ, nhanh nhưng cần kiểm thử kỹ vì tự viết parser dễ sai về length, endian, signedness và phân mảnh TCP.

**Tiêu chí chọn định dạng:** hợp đồng schema rõ ràng, giới hạn tài nguyên khả thi, parser được duy trì tốt, tương thích phiên bản có kiểm soát, dễ đo lường/kiểm thử và không yêu cầu peer chỉ định tên class tùy ý.

## 10. Kiểm soát tài nguyên: không để parser chiếm EventLoop

Trong Netty, một EventLoop thường quản lý nhiều Channel. Một client gửi dữ liệu đặc biệt khiến parser chạy CPU 200 ms có thể làm các Channel khác trên cùng EventLoop cùng chậm. Một frame bị cắt thành nhiều mẩu nhỏ cũng có thể chiếm bộ nhớ giữ trạng thái chờ ghép frame.

Vì vậy cần các lớp giới hạn phối hợp:

1. **Per-frame:** tối đa bytes trên wire, depth và số trường; đóng/từ chối frame malformed.
2. **Per-Channel:** số request in-flight, tổng byte đang giữ, thời gian hoàn tất frame và tốc độ message.
3. **Per-principal / tenant / IP:** quota/limiter tránh một phía chiếm tài nguyên toàn hệ thống.
4. **Process-wide:** tổng kết nối, heap/direct memory, worker queue, TLS handshakes, số task đang chờ.
5. **Outbound:** theo dõi `channel.isWritable()` và `WriteBufferWaterMark`; tránh ghi vô hạn khi client đọc chậm.
6. **Downstream:** timeout, giới hạn request đồng thời, circuit breaker khi backend không khỏe.

Đừng chuyển mọi parser sang worker pool và coi vấn đề đã hết. Nếu worker queue vô hạn thì nghẽn chỉ chuyển từ EventLoop sang RAM. Parser đơn giản, có giới hạn và đủ nhanh có thể ở trên EventLoop; payload lớn/CPU-intensive cần worker pool có giới hạn hoặc thiết kế streaming thích hợp. **Không** gọi `Future.get()`, `join()`, `Thread.sleep()` hoặc I/O đồng bộ trong `channelRead()`.

### Tách bước parse khỏi bước nghiệp vụ

Phần decode/validate protocol nên làm việc có giới hạn và trả DTO bất biến. Sau đó:

~~~text
EventLoop: frame -> decode bounded -> validate -> DTO immutable
                                        |
                                        v
                        [submit worker nếu business blocking]
                                        |
                                        v
                         callback về Channel.eventLoop()
                                        |
                                        v
                         authz/state check -> encode/write
~~~

Nếu nghiệp vụ cần JDBC đồng bộ, offload sang pool có bounded queue; callback về EventLoop để cập nhật state Channel và trả kết quả. Việc chuyển thread không thay thế giới hạn in-flight và không bảo đảm thứ tự response. Với giao thức có yêu cầu thứ tự, cần request ID, resequencing có giới hạn hoặc xử lý nối tiếp theo Channel.

## 11. ByteBuf và reference counting ở ranh giới tin cậy

`ByteBuf` có thể dùng reference counting để giảm copy và kiểm soát direct memory. Đây là lợi ích hiệu năng nhưng cũng tạo nghĩa vụ quản lý vòng đời:

- `SimpleChannelInboundHandler<ByteBuf>` mặc định auto-release message sau khi `channelRead0()` hoàn tất. Không lưu reference vào background task rồi dùng tiếp mà chưa copy/retain đúng cách.
- Nếu muốn chuyển bytes sang worker, cách đơn giản cho frame nhỏ là **copy sang byte[]/DTO bất biến** với kích thước đã giới hạn. Đó là cách trong ví dụ.
- Nếu cần chuyển quyền sở hữu `ByteBuf`, định nghĩa nơi `retain()` và nơi `release()` duy nhất, kể cả khi timeout, bị reject khỏi executor, Channel đóng hoặc task bị hủy.
- `retain()` chỉ tăng reference count; không làm ByteBuf thread-safe. Tránh hai thread cùng cập nhật readerIndex/writerIndex hoặc sửa cùng vùng memory.
- Sau `ctx.writeAndFlush(out)`, outbound ByteBuf được bàn giao cho pipeline Netty; không tự tiếp tục sửa hoặc release nó một cách tùy tiện.
- Trong test, sử dụng `ReferenceCountUtil.release(...)`/`finishAndReleaseAll()` khi còn message cần giải phóng; theo dõi dấu hiệu `IllegalReferenceCountException` và direct memory tăng.

Một length field hợp lệ cũng không bảo đảm mọi phép copy/allocate an toàn. Cộng kích thước header, payload hoặc nhân count với elementSize phải được kiểm soát overflow và giới hạn tổng trước khi allocate.

## 12. Xác thực, phân quyền và chống replay: các lớp khác với parser

Một protocol decoder an toàn về cú pháp **không đủ** để cho phép thực thi mọi lệnh. Ví dụ, `LOOKUP customer/123` hoàn toàn có thể là message hợp lệ nhưng peer chỉ được xem tài nguyên của tenant khác.

Tách trách nhiệm:

- **TLS/mTLS:** bảo vệ đường truyền và, với cấu hình phù hợp, xác thực máy/peer.
- **Authentication/session:** ánh xạ request với principal đã xác thực, quản lý expiry và trạng thái handshake.
- **Authorization:** kiểm tra hành động trên tài nguyên cụ thể, dựa trên thông tin đáng tin cậy và chính sách hiện hành.
- **Replay protection/idempotency:** nếu nghiệp vụ có side effect, dùng request ID, nonce, sequence hoặc idempotency key theo protocol; TLS một mình không thay thế quy tắc nghiệp vụ khi request được gửi lại sau reconnect.
- **Validation:** áp dụng limits và quy tắc schema trước khi truyền dữ liệu vào logic nghiệp vụ, kể cả trên kết nối nội bộ.

Nếu một endpoint sử dụng chữ ký trên payload, cần xác định rõ **biểu diễn canonical** được ký. Tránh việc gateway verify theo một cách parse còn backend thực thi theo cách parse khác, đặc biệt khi có duplicate field hoặc thứ tự/encoding không nhất quán.

## 13. Quản lý lỗi giao thức và quan sát an toàn

Một lỗi protocol nên được xử lý theo **chính sách có giới hạn**, tránh biến đường lỗi thành điểm nghẽn mới. Có thể đóng kết nối với frame quá lớn hoặc cấu trúc sai nặng; với lệnh không có quyền, có thể trả response lỗi được định nghĩa trong giao thức và ghi audit.

Không nên:

- Trả stack trace, tên class nội bộ, câu SQL hoặc toàn bộ payload cho client.
- Log nguyên văn token, thông tin cá nhân hoặc payload cực lớn từ peer.
- Gửi một phản hồi quá lớn tương ứng với dữ liệu lỗi (response amplification).
- Retry parse mãi cùng một frame malformed hoặc tiếp tục đồng bộ hóa trên stream bị lệch khung.
- Nuốt mọi exception rồi cho rằng request đã thành công.

Các metric hữu ích:

| Chỉ số | Mục đích |
|---|---|
| `invalid_frame_total` theo lý do | Phát hiện length sai, version lạ, type không hỗ trợ |
| `oversized_frame_total` | Xác định tấn công hoặc client không tuân thủ giới hạn |
| `deserialize_error_total` | Theo dõi malformed UTF-8, schema parse error |
| `validation_reject_total` | Phân biệt lỗi ngữ nghĩa với lỗi framing |
| `authn_fail_total` / `authz_deny_total` | Phát hiện truy cập trái phép mà không lộ dữ liệu nhạy cảm |
| `parse_duration` p50/p95/p99 | Phát hiện parser gây tải CPU trên EventLoop |
| `inbound_buffer_bytes` / direct memory | Quan sát áp lực bộ nhớ trước/trong parse |
| `channel_close_reason`, EventLoop lag | Liên hệ dữ liệu xấu với độ trễ và khả năng phục hồi |
| `worker_queue_depth` và reject count | Phát hiện quá tải khi offload công việc nặng |

Metric label phải được giới hạn cardinality; không gắn nguyên user input, request ID hay full payload vào label Prometheus/metric backend.

## 14. Kiểm thử bằng EmbeddedChannel và fuzzing có giới hạn

`EmbeddedChannel` giúp test codec và handler mà không cần mở socket thật. Với ví dụ ở trên, kiểm thử tối thiểu:

1. **Frame hợp lệ:** `PING` có bodyLength=2, version=1, type=1; xác nhận outbound PONG có length field và type đúng.
2. **TCP fragmentation:** đưa 1–2 byte header, rồi phần còn lại; decoder chỉ phát một message hoàn chỉnh, không parse trước hạn.
3. **Multiple frames:** gửi hai frame liền nhau trong một chunk inbound; decoder tách đúng hai message.
4. **Giới hạn độ dài:** kiểm tra frame ở sát và vượt 1030 bytes; oversized frame bị từ chối/đóng theo chính sách.
5. **Thiếu trường hoặc sai version:** body dài 0/1 byte, version không hỗ trợ, type lạ đều bị từ chối.
6. **Malformed UTF-8:** các chuỗi byte không hợp lệ, kí tự Unicode không nằm trong allowlist, key rỗng/quá 64 bytes.
7. **Không thực thi ngoài ý định:** payload chứa tên class Java, chuỗi shell hoặc JSON lạ chỉ được xem như dữ liệu và bị từ chối theo schema.
8. **Timeout khi frame chưa hoàn chỉnh:** client gửi length rồi ngừng; application read deadline đóng Channel.
9. **Áp lực tải:** nhiều client gửi frame xấu, payload sát giới hạn, chunk nhỏ; theo dõi EventLoop lag, direct memory và số channel đóng.
10. **Leak check:** xác nhận inbound ByteBuf được release và outbound buffer được tiêu thụ/giải phóng khi test kết thúc.

Ví dụ test đơn giản cho khung PING bằng `EmbeddedChannel` (imports Netty/JUnit được giả định ở file test):

~~~java
EmbeddedChannel channel = new EmbeddedChannel(
    new LengthFieldBasedFrameDecoder(1030, 0, 4, 0, 4),
    new StrictBinaryHandler()
);

ByteBuf ping = Unpooled.buffer();
ping.writeInt(2);  // bodyLength: version + type
ping.writeByte(1); // version
ping.writeByte(1); // PING

channel.writeInbound(ping);

ByteBuf pong = channel.readOutbound();
assertNotNull(pong);
try {
    assertEquals(2, pong.readInt());      // bodyLength
    assertEquals(1, pong.readUnsignedByte()); // version
    assertEquals(3, pong.readUnsignedByte()); // PONG
    assertFalse(pong.isReadable());
} finally {
    pong.release();
    channel.finishAndReleaseAll();
}
~~~

Đoạn test chỉ minh họa luồng decode/response thành công; cần bổ sung case lỗi, byte fragment, oversize và các điều kiện hoạt động khác. Trong STEP 4 hiện tại, nội dung test là hướng dẫn và ví dụ, **chưa được biên dịch hay chạy trên repository**.

Fuzzing nên sinh input gồm length sai, field không đầy đủ, dữ liệu lồng, số tràn, invalid encoding và các frame xen kẽ đúng/sai; giới hạn thời gian/thử nghiệm và kiểm tra server không crash, không chiếm CPU quá lâu, không làm leak ByteBuf. Có thể kết hợp property-based tests cho bất biến: “decoder không xuất message khi thiếu bytes”, “message hợp lệ có đúng một kết quả”, “không allocate vượt policy”.

## 15. Lỗi triển khai thường gặp và hướng xử lý

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Dùng `ObjectInputStream` hoặc `ObjectDecoder` cho peer không tin cậy | Dựng class/object graph ngoài ý định | Thay bằng DTO/schema-first; legacy thì harden bằng filter chặt |
| Deserialize JSON vào `Object` với typing cho phép class bất kỳ | Chấp nhận metadata kiểu nguy hiểm | Ánh xạ type enum allowlist vào DTO rõ ràng |
| Dùng `ByteBuf.readInt()` làm kích thước cấp phát ngay | Allocation lớn, overflow, OOM | Limit ở frame decoder trước; kiểm tra phạm vi |
| Coi một `channelRead` là một message | Parse hỏng khi TCP split/coalesce | Dùng frame decoder theo wire format |
| Chỉ giới hạn kích thước compressed payload | Decompression bomb | Giới hạn cả bytes sau giải nén và CPU |
| UTF-8 decoder thay thế lỗi rồi vẫn chấp nhận identifier | Tạo dữ liệu nhập nhằng | UTF-8 strict và quy tắc ký tự rõ ràng |
| Parse xong là cho phép nghiệp vụ | Bỏ qua authentication/authorization | Kiểm tra quyền theo session và tài nguyên |
| Parser CPU nặng nằm trên EventLoop | Một peer gây trễ cho nhiều Channel | Giới hạn work, offload có bounded queue khi cần |
| Chuyển ByteBuf cho worker nhưng không retain/copy | Use-after-release hoặc data race | Ràng buộc ownership và vòng đời rõ ràng |
| Thêm hai length encoder cùng lúc | Frame outbound sai, peer không parse được | Một nơi duy nhất quyết định wire framing |
| Log nguyên payload malformed | Lộ secret, bùng dung lượng log | Log metadata đã lọc, giới hạn độ dài và rate |
| Nuốt lỗi parse và tiếp tục dùng frame không đồng bộ | Lệch trạng thái protocol | Định nghĩa lỗi, reject và/hoặc đóng Channel |

## 16. Bài tập tình huống

Một gateway IoT sử dụng Netty nhận frame TCP/TLS từ 50.000 thiết bị. Mỗi frame chứa `deviceId`, `timestamp`, `messageType` và một danh sách readings. Một nhóm firmware cũ gửi JSON, firmware mới gửi protobuf. Gateway phải gửi dữ liệu vào hệ thống lưu trữ, đồng thời từ chối thiết bị không có quyền.

Hãy thiết kế ranh giới bảo vệ bằng cách trả lời:

1. Bạn xác định wire format và phiên bản giao thức ở bước nào để tránh nhầm JSON với protobuf? Có dùng cùng port không, và nếu có thì dùng handshake/discriminator ra sao?
2. Giới hạn frame bytes, số readings, độ sâu message, thời gian đọc đủ frame và số request in-flight theo Channel thế nào?
3. Xử lý `deviceId` tự khai khác với danh tính thực đã xác thực từ TLS/session ra sao? Kiểm tra quyền gửi dữ liệu thuộc tenant nào ở đâu?
4. Khi payload hợp lệ nhưng storage backend chậm, làm sao tránh chặn EventLoop và không tăng worker queue vô hạn?
5. Nếu firmware gửi length lớn, JSON trùng keys, protobuf repeated field quá nhiều hoặc UTF-8 lỗi, gateway phản ứng theo chính sách nào?
6. Bạn kiểm thử codec bằng `EmbeddedChannel`, kiểm thử load, fuzzing và theo dõi direct memory như thế nào?

**Gợi ý:** chọn protocol discriminator/handshake được định nghĩa rõ; đặt framing limit trước deserialization; dùng parser schema-first và strict validation; ánh xạ thiết bị tới principal đã xác thực và kiểm tra quyền ghi; đưa I/O blocking sang pool có giới hạn; dùng flow control/backpressure và quan sát metric reject/parse time/ByteBuf lifecycle.

## 17. Những nguyên tắc cần giữ

Dữ liệu truyền trên mạng luôn đi qua một **ranh giới tin cậy**, kể cả khi nó đến từ TLS, một service nội bộ hoặc một thiết bị từng được cấp credential. Trong Netty, hãy giới hạn dữ liệu ở tầng framing, deserialize thành **kiểu được định nghĩa trước**, kiểm tra encoding và schema, rồi kiểm tra trạng thái phiên và quyền nghiệp vụ trước khi thực thi.

Tránh deserialization tùy ý của Java object graph và mọi cơ chế cho phép peer quyết định class cần dựng. Bảo vệ cả CPU, heap và direct memory: giới hạn kích thước, độ sâu, thời gian, số message và hàng đợi; quản lý `ByteBuf` đúng reference counting; không chặn EventLoop. Một parser tốt phải vừa **đọc đúng message hợp lệ**, vừa **từ chối có kiểm soát message xấu** mà không gây mất ổn định cho các kết nối khác.
