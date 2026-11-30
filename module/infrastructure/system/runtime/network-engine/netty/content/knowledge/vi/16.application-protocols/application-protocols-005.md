# Handshake và thương lượng khả năng giao thức

## 1. Kết nối TCP thành công chưa có nghĩa hai bên hiểu cùng một giao thức

Một client mở TCP connection tới server Netty. TCP handshake hoàn tất, `connectFuture` báo thành công. Nhưng client gửi byte `01 00 00 04 ...` trong khi server diễn giải byte đầu là phiên bản, byte tiếp theo là loại message. Hai bên đã kết nối ở tầng transport nhưng **chưa thống nhất cách hiểu dữ liệu ở tầng ứng dụng**.

Trước khi trao đổi request nghiệp vụ, hai bên cần thực hiện **handshake ứng dụng** để xác định:

- Phiên bản protocol nào cả hai cùng hỗ trợ?
- Những tính năng tùy chọn nào có thể bật, ví dụ compression, heartbeat hoặc multiplexing?
- Giới hạn payload/frame chung là bao nhiêu?
- Bên nào đóng vai trò client/server trong thương lượng?
- Khi không có phiên bản hoặc tính năng bắt buộc tương thích, kết nối sẽ bị từ chối ra sao?

Quá trình này gọi là **handshake và capability negotiation**. Nó tạo ra một bộ thông số dùng chung cho toàn bộ phiên làm việc trên Channel. Các handler nghiệp vụ chỉ nên nhận application message sau khi trạng thái kết nối đã chuyển sang **ESTABLISHED**.

Bài học thuộc chương **Giao thức ứng dụng** của module **RUNTIME_NETWORK_ENGINE_NETTY**. Module hướng tới xây dựng client/server mạng bất đồng bộ với **EventLoop, Channel, ChannelPipeline, handler, codec, TCP/UDP**, đồng thời quản lý **ByteBuf, reference counting, backpressure, TLS**, kiểm thử **EmbeddedChannel** và tránh chặn EventLoop.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt TCP connect, TLS handshake và application handshake.
2. Thiết kế state machine riêng cho từng Channel: `NEW → WAITING → ESTABLISHED/FAILED`.
3. Thương lượng phiên bản theo khoảng hỗ trợ, chọn minor version tương thích và từ chối major version không tương thích.
4. Tính giao của capability flags, giới hạn payload chung và các điều kiện bắt buộc.
5. Xây dựng control frame, handshake codec, timeout và quy tắc không cho application data đi qua trước khi thương lượng xong.
6. Kiểm soát downgrade, unknown capability, lỗi framing, replay/session binding và xác thực.
7. Kiểm thử codec, negotiation logic và state transition bằng JUnit 5, EmbeddedChannel.

## 2. Ba bước sẵn sàng khác nhau

Một kết nối bảo mật có thể trải qua ba bước:

~~~mermaid
flowchart TD
    A["TCP connect / accept"] --> B["Transport channel established"]
    B --> C["TLS handshake nếu dùng TLS"]
    C --> D["Encrypted channel ready"]
    D --> E["Application HELLO / WELCOME / READY"]
    E --> F["Version + capabilities negotiated"]
    F --> G["Application protocol ESTABLISHED"]
    G --> H["Request / Response"]
~~~

| Giai đoạn | Thành phần xác nhận | Ý nghĩa | Chưa bảo đảm |
| --- | --- | --- | --- |
| **TCP connect** | Netty transport / socket | Kết nối TCP được thiết lập | TLS, protocol, authentication, nghiệp vụ |
| **TLS handshake** | `SslHandler.handshakeFuture()` | TLS session đã thương lượng cipher/protocol và hoàn tất xác thực theo cấu hình | Application protocol hoặc capability nghiệp vụ |
| **Application handshake** | HELLO/WELCOME/READY của protocol | Hai bên xác nhận version, feature và giới hạn tương thích | Request nghiệp vụ đã được xử lý |

**Không gộp ba kết quả này thành một biến `connected`.** Một client có thể TCP connect thành công nhưng TLS thất bại; TLS thành công nhưng không có version ứng dụng chung; application handshake thành công nhưng request đầu tiên vẫn có thể lỗi.

### Khi nào dùng TLS ALPN?

**ALPN (Application-Layer Protocol Negotiation)** là cơ chế thương lượng protocol identifier ngay trong TLS handshake, ví dụ chọn `h2` hoặc `http/1.1`. Nếu mục tiêu chỉ là chọn một protocol đã được ALPN định danh, hãy cân nhắc dùng ALPN thay cho một vòng thương lượng trùng lặp.

Application handshake vẫn hữu ích khi một protocol có nhiều **minor version, capability, frame limit, compression mode, heartbeat interval hoặc extension**. Khi đó ALPN chọn họ protocol, còn HELLO/WELCOME/READY xác nhận cấu hình phiên làm việc cụ thể.

## 3. Handshake là một state machine theo từng Channel

Handshake không phải một lần `if` đơn lẻ. Nó có trạng thái, timeout, dữ liệu đến sai thứ tự, peer đóng kết nối và các nhánh lỗi.

### Client state machine

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> WAIT_WELCOME: channelActive / send HELLO
    WAIT_WELCOME --> WAIT_READY_WRITE: valid WELCOME / send READY
    WAIT_READY_WRITE --> ESTABLISHED: READY write completed locally
    WAIT_WELCOME --> FAILED: REJECT / malformed / timeout / close
    WAIT_READY_WRITE --> FAILED: READY write failure / timeout / close
    ESTABLISHED --> [*]
    FAILED --> [*]
~~~

### Server state machine

~~~mermaid
stateDiagram-v2
    [*] --> WAIT_HELLO: accepted Channel
    WAIT_HELLO --> NEGOTIATING: valid HELLO
    NEGOTIATING --> WAIT_READY: WELCOME write completed locally
    WAIT_READY --> ESTABLISHED: valid READY received
    WAIT_HELLO --> FAILED: malformed / timeout / close
    NEGOTIATING --> FAILED: no common version / write failure
    WAIT_READY --> FAILED: invalid READY / timeout / close
    ESTABLISHED --> [*]
    FAILED --> [*]
~~~

Trạng thái phải thuộc **mỗi Channel**. Hai client có thể cùng kết nối nhưng hỗ trợ version và feature khác nhau; không lưu negotiated version trong một static field dùng chung toàn server.

### Những nguyên tắc vận hành

- Server chỉ chấp nhận **HELLO** đầu tiên trong state `WAIT_HELLO`.
- Client chỉ chấp nhận **WELCOME hoặc REJECT** trong state `WAIT_WELCOME`, rồi gửi READY để xác nhận cấu hình đã chọn.
- Server chỉ chuyển sang `ESTABLISHED` sau khi nhận READY khớp với WELCOME đã gửi.
- Chưa `ESTABLISHED` thì không xử lý application request.
- Timeout phải có giới hạn; peer không được giữ một Channel ở trạng thái handshake mãi mãi.
- Một Channel có thể đóng ở bất kỳ trạng thái nào; mọi timer, pending promise và tài nguyên riêng phải được dọn.
- Handler có state không được đánh dấu `@ChannelHandler.Sharable`.
- Không dùng `sync()`, `await()`, sleep hoặc vòng lặp chờ trên EventLoop.

## 4. Thiết kế HELLO/WELCOME/READY trước khi viết handler

Ta dùng một protocol minh họa tên **NTY1**. Mục tiêu là đủ nhỏ để kiểm thử, nhưng có các thành phần thường gặp trong hệ thống thật.

### 4.1. Control frame trên TCP

Mỗi control message có:

~~~text
+----------------------+-------------------------------+
| 4 byte frame length  | 16 byte handshake payload    |
+----------------------+-------------------------------+
                       | magic 4 byte                 |
                       | message type 1 byte          |
                       | version fields 3 byte        |
                       | capabilities 4 byte          |
                       | maxPayload 4 byte            |
                       +-------------------------------+
~~~

Handshake payload có đúng **16 byte**:

| Offset trong payload | Kích thước | Trường |
| ---: | ---: | --- |
| 0 | 4 | Magic `0x4E545931` (`NTY1`) |
| 4 | 1 | Message type: HELLO=1, WELCOME=2, REJECT=3, READY=4 |
| 5 | 1 | HELLO: major; WELCOME/READY: major; REJECT: reject code |
| 6 | 1 | HELLO: minMinor; WELCOME/READY: selectedMinor |
| 7 | 1 | HELLO: maxMinor; WELCOME/READY/REJECT: reserved=0 |
| 8 | 4 | HELLO: supported capability mask; WELCOME/READY: selected mask; REJECT: 0 |
| 12 | 4 | HELLO: maxPayload đề xuất; WELCOME/READY: maxPayload được chọn; REJECT: 0 |

Frame trên wire gồm **4 byte length prefix** bằng 16 và 16 byte payload. Prefix này do `LengthFieldPrepender(4)` tạo; `LengthFieldBasedFrameDecoder` bỏ prefix trước khi handshake decoder nhận payload.

### 4.2. HELLO: client đưa ra đề nghị

Client gửi:

~~~text
HELLO {
  major: 1,
  minMinor: 0,
  maxMinor: 3,
  capabilities: COMPRESSION | HEARTBEAT | MULTIPLEX,
  maxPayload: 65536
}
~~~

Ý nghĩa:

- Client chỉ chấp nhận major version 1.
- Client hỗ trợ minor version từ 0 đến 3.
- Client có thể sử dụng ba capability nếu server cũng hỗ trợ.
- Client không muốn nhận payload lớn hơn 65.536 byte.

### 4.3. WELCOME và READY: hai phía xác nhận cùng một cấu hình

Giả sử server hỗ trợ:

~~~text
server {
  major: 1,
  minMinor: 1,
  maxMinor: 2,
  capabilities: HEARTBEAT | MULTIPLEX,
  maxPayload: 32768
}
~~~

Kết quả:

~~~text
WELCOME {
  major: 1,
  selectedMinor: 2,
  capabilities: HEARTBEAT | MULTIPLEX,
  maxPayload: 32768
}
~~~

Server chọn minor cao nhất nằm trong khoảng giao nhau, lấy giao capability flags và chọn giới hạn payload nhỏ hơn. Server gửi WELCOME; client kiểm tra rồi gửi **READY** xác nhận đã chấp nhận đúng cấu hình. Server chỉ chuyển sang ESTABLISHED sau khi nhận READY hợp lệ. Từ thời điểm đó, **cả hai phía phải sử dụng chính các giá trị đã chọn**, không tiếp tục dùng toàn bộ khả năng ban đầu.

READY dùng cùng cấu trúc 16 byte như WELCOME, nhưng `message type=4`. Major, selectedMinor, capability mask và maxPayload phải khớp chính xác với WELCOME.

Trình tự control message:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: HELLO(version range, capabilities, maxPayload)
    S->>S: Chọn cấu hình giao nhau
    S-->>C: WELCOME(selected version, capabilities, maxPayload)
    C->>C: Validate WELCOME
    C->>S: READY(same selected values)
    S->>S: Validate READY against WELCOME
    Note over C,S: Application path opens after READY
    C->>S: Application request
    S-->>C: Application response
~~~

### 4.4. REJECT: không thể thống nhất

Server gửi REJECT nếu:

- Major version không được hỗ trợ.
- Không có minor version chung.
- HELLO sai định dạng hoặc có trường bắt buộc không hợp lệ.
- Một capability bắt buộc của client không được server hỗ trợ.
- Chính sách server không cho phép kết nối.

REJECT trong ví dụ là control frame cố định 16 byte. `rejectCode` giúp client phân loại lỗi; không đưa chi tiết nhạy cảm hoặc nội dung nội bộ vào response cho peer không đáng tin cậy.

## 5. Thương lượng phiên bản

### Major và minor version có ý nghĩa khác nhau

Một quy ước thường dùng:

- **Major version** thay đổi khi có breaking change về framing, semantics hoặc behavior.
- **Minor version** bổ sung tính năng tương thích ngược trong cùng major, theo quy tắc mà protocol công bố.

Đây là convention thiết kế, không phải quy luật bắt buộc của mọi protocol. Quan trọng nhất là server và client phải định nghĩa rõ những thay đổi nào tương thích.

### Chọn minor version cao nhất trong phần giao

Gọi:

- Client hỗ trợ `[clientMin, clientMax]`.
- Server hỗ trợ `[serverMin, serverMax]`.

Khoảng giao:

\[
\text{commonMin} = \max(clientMin, serverMin)
\]

\[
\text{commonMax} = \min(clientMax, serverMax)
\]

Nếu `commonMin > commonMax`, không có version chung. Ngược lại, có thể chọn:

\[
\text{selectedMinor} = \text{commonMax}.
\]

Ví dụ:

| Client | Server | Kết quả |
| --- | --- | --- |
| 0–3 | 1–2 | Chọn 2 |
| 1–1 | 1–3 | Chọn 1 |
| 3–4 | 0–2 | Không có version chung |
| Major 1 | Major 2 | Reject nếu major không tương thích |

Không tự động fallback sang major cũ hơn khi handshake thất bại nếu protocol không định nghĩa rõ. Fallback ngầm có thể che lỗi triển khai và tạo cơ hội **downgrade attack**.

## 6. Thương lượng capability và giới hạn

### 6.1. Capability mask

Capabilities có thể được biểu diễn bằng bit flags:

~~~java
static final int CAP_COMPRESSION = 1 << 0;
static final int CAP_HEARTBEAT   = 1 << 1;
static final int CAP_MULTIPLEX   = 1 << 2;
static final int KNOWN_CAPS =
    CAP_COMPRESSION | CAP_HEARTBEAT | CAP_MULTIPLEX;
~~~

Nếu tất cả capability đều tùy chọn, tập được chọn là:

\[
\text{selectedCaps} =
\text{clientCaps} \mathbin{\&} \text{serverCaps}.
\]

Ví dụ client gửi `111` (nhị phân), server hỗ trợ `110`, kết quả là `110`. Hai bên chỉ bật HEARTBEAT và MULTIPLEX; COMPRESSION không được bật.

### 6.2. Capability bắt buộc và tùy chọn

Không phải feature nào cũng tùy chọn. Nếu client yêu cầu mã hóa payload hoặc một semantics bắt buộc, việc server không hỗ trợ feature đó có thể khiến kết nối không an toàn hoặc không đúng nghiệp vụ.

Protocol production nên phân biệt:

- `supportedCapabilities`: tất cả feature bên gửi có thể sử dụng.
- `requiredCapabilities`: feature bắt buộc phải được chọn.
- `selectedCapabilities`: tập con được server chọn và client chấp nhận.

Server phải bảo đảm:

\[
\text{clientRequired} \subseteq \text{serverSupported}
\]

và:

\[
\text{selected} \subseteq
\text{clientSupported} \cap \text{serverSupported}.
\]

Ví dụ NTY1 trong bài chỉ mang một capability mask và coi tất cả feature là tùy chọn để giữ control payload nhỏ. Nếu triển khai feature bắt buộc, cần mở rộng schema HELLO bằng `requiredCapabilities` và kiểm thử riêng nhánh reject.

### 6.3. Unknown capability bits

Khi một client mới gửi bit mà server cũ chưa biết:

- Bit tùy chọn không hiểu có thể được bỏ qua bằng phép giao với mask server hỗ trợ.
- Bit bắt buộc không hiểu phải dẫn đến reject.
- Không được diễn giải một bit chưa biết thành feature khác.
- Không thay đổi ý nghĩa của bit cũ giữa các version tương thích.

### 6.4. Thương lượng maxPayload

Client đề xuất `clientMaxPayload`, server cho phép `serverMaxPayload`. Giá trị chung:

\[
\text{negotiatedMaxPayload}
= \min(clientMaxPayload, serverMaxPayload).
\]

Giá trị phải lớn hơn 0 và không vượt hard limit của server. Đây là giới hạn **payload application**, không nhất thiết bằng tổng frame bytes. Nếu frame có header 4 byte:

\[
\text{maxFrameLength} =
4 + \text{negotiatedMaxPayload}.
\]

Ngoài payload, production thường cần thương lượng hoặc cấu hình giới hạn khác như số request đồng thời, compression ratio, datagram size, heartbeat interval và flow-control window.

## 7. Một hàm negotiation thuần để kiểm thử

Tách logic chọn version/capability khỏi Channel handler giúp kiểm thử dễ và tránh trộn protocol decision với I/O.

**HandshakeConfig.java**

~~~java
final class HandshakeConfig {
    final int major;
    final int minMinor;
    final int maxMinor;
    final int capabilities;
    final int maxPayload;

    HandshakeConfig(int major, int minMinor, int maxMinor,
                    int capabilities, int maxPayload) {
        if (major < 0 || major > 255
                || minMinor < 0 || minMinor > 255
                || maxMinor < minMinor || maxMinor > 255
                || maxPayload < 1 || maxPayload > 64 * 1024) {
            throw new IllegalArgumentException("Invalid handshake config");
        }
        this.major = major;
        this.minMinor = minMinor;
        this.maxMinor = maxMinor;
        this.capabilities = capabilities;
        this.maxPayload = maxPayload;
    }
}
~~~

**Hello và Welcome** là POJO bất biến trong code thực tế; chúng không giữ ByteBuf:

~~~java
final class Hello implements HandshakeMessage {
    final int major, minMinor, maxMinor, capabilities, maxPayload;

    Hello(int major, int minMinor, int maxMinor,
          int capabilities, int maxPayload) {
        this.major = major;
        this.minMinor = minMinor;
        this.maxMinor = maxMinor;
        this.capabilities = capabilities;
        this.maxPayload = maxPayload;
    }
}

final class Welcome implements HandshakeMessage {
    final int major, selectedMinor, capabilities, maxPayload;

    Welcome(int major, int selectedMinor,
            int capabilities, int maxPayload) {
        this.major = major;
        this.selectedMinor = selectedMinor;
        this.capabilities = capabilities;
        this.maxPayload = maxPayload;
    }
}

final class Ready implements HandshakeMessage {
    final int major, selectedMinor, capabilities, maxPayload;

    Ready(int major, int selectedMinor,
          int capabilities, int maxPayload) {
        this.major = major;
        this.selectedMinor = selectedMinor;
        this.capabilities = capabilities;
        this.maxPayload = maxPayload;
    }
}

final class Reject implements HandshakeMessage {
    final int code;

    Reject(int code) {
        if (code < 0 || code > 255) {
            throw new IllegalArgumentException("Invalid reject code");
        }
        this.code = code;
    }
}
~~~

Interface marker:

~~~java
interface HandshakeMessage { }
~~~

Hàm server chọn cấu hình:

~~~java
static Welcome negotiate(Hello hello, HandshakeConfig server) {
    if (hello.major != server.major) {
        throw new IllegalArgumentException("Unsupported major version");
    }
    if (hello.minMinor > hello.maxMinor
            || hello.maxPayload < 1
            || hello.maxPayload > 64 * 1024) {
        throw new IllegalArgumentException("Invalid HELLO fields");
    }

    int commonMin = Math.max(hello.minMinor, server.minMinor);
    int commonMax = Math.min(hello.maxMinor, server.maxMinor);
    if (commonMin > commonMax) {
        throw new IllegalArgumentException("No common minor version");
    }

    int selectedMinor = commonMax;
    int selectedCapabilities = hello.capabilities & server.capabilities;
    int selectedMaxPayload = Math.min(
        hello.maxPayload, server.maxPayload);

    return new Welcome(
        server.major, selectedMinor,
        selectedCapabilities, selectedMaxPayload);
}
~~~

Client phải kiểm tra WELCOME, không tin mọi giá trị server gửi:

~~~java
static void validateWelcome(Welcome welcome, HandshakeConfig client) {
    if (welcome.major != client.major
            || welcome.selectedMinor < client.minMinor
            || welcome.selectedMinor > client.maxMinor
            || (welcome.capabilities & ~client.capabilities) != 0
            || welcome.maxPayload < 1
            || welcome.maxPayload > client.maxPayload) {
        throw new IllegalArgumentException("Invalid WELCOME selection");
    }
}
~~~

Hàm này đảm bảo server không chọn capability mà client không đề xuất và không nâng giới hạn payload vượt quá mức client chấp nhận. Nếu có `requiredCapabilities`, client còn phải kiểm tra tất cả bit bắt buộc đều có trong WELCOME.

## 8. Handshake codec: framing và message decoding

Handshake message là control payload cố định 16 byte. Ta dùng một frame length prefix 4 byte bên ngoài:

~~~java
static final int MAGIC = 0x4E545931; // NTY1
static final int TYPE_HELLO = 1;
static final int TYPE_WELCOME = 2;
static final int TYPE_REJECT = 3;
static final int TYPE_READY = 4;
static final int HANDSHAKE_BYTES = 16;
static final int LENGTH_BYTES = 4;
static final int MAX_APPLICATION_PAYLOAD = 64 * 1024;
static final int MAX_FRAME =
    LENGTH_BYTES + MAX_APPLICATION_PAYLOAD;
~~~

### 8.1. MessageToMessageEncoder

Encoder chuyển POJO thành đúng 16 byte. `LengthFieldPrepender` ở phía trước handler handshake sẽ thêm outer length prefix.

~~~java
final class HandshakeMessageEncoder
        extends MessageToMessageEncoder<HandshakeMessage> {
    @Override
    protected void encode(ChannelHandlerContext ctx,
                          HandshakeMessage message,
                          List<Object> out) {
        ByteBuf payload = ctx.alloc().buffer(16, 16);
        boolean transferred = false;
        try {
            payload.writeInt(MAGIC);
            if (message instanceof Hello) {
                Hello h = (Hello) message;
                payload.writeByte(TYPE_HELLO);
                payload.writeByte(h.major);
                payload.writeByte(h.minMinor);
                payload.writeByte(h.maxMinor);
                payload.writeInt(h.capabilities);
                payload.writeInt(h.maxPayload);
            } else if (message instanceof Welcome) {
                Welcome w = (Welcome) message;
                payload.writeByte(TYPE_WELCOME);
                payload.writeByte(w.major);
                payload.writeByte(w.selectedMinor);
                payload.writeByte(0); // Reserved.
                payload.writeInt(w.capabilities);
                payload.writeInt(w.maxPayload);
            } else if (message instanceof Ready) {
                Ready r = (Ready) message;
                payload.writeByte(TYPE_READY);
                payload.writeByte(r.major);
                payload.writeByte(r.selectedMinor);
                payload.writeByte(0); // Reserved.
                payload.writeInt(r.capabilities);
                payload.writeInt(r.maxPayload);
            } else if (message instanceof Reject) {
                Reject r = (Reject) message;
                payload.writeByte(TYPE_REJECT);
                payload.writeByte(r.code);
                payload.writeByte(0);
                payload.writeByte(0);
                payload.writeInt(0);
                payload.writeInt(0);
            } else {
                throw new IllegalArgumentException(
                    "Unknown handshake message: " + message.getClass());
            }

            if (payload.readableBytes() != HANDSHAKE_BYTES) {
                throw new IllegalStateException("Wrong handshake size");
            }
            out.add(payload);
            transferred = true;
        } finally {
            if (!transferred) {
                payload.release();
            }
        }
    }
}
~~~

`HandshakeMessageEncoder` chỉ xử lý các POJO thuộc marker interface. Application `String` không khớp type sẽ đi tiếp đến handler outbound thích hợp. Output ByteBuf được chuyển ownership cho outbound pipeline sau khi thêm vào `out`.

### 8.2. MessageToMessageDecoder

Decoder chỉ được giữ trong pipeline trước khi handshake hoàn tất. Nó yêu cầu đúng 16 byte, kiểm tra magic/type/reserved fields và tạo POJO:

~~~java
final class HandshakeMessageDecoder
        extends MessageToMessageDecoder<ByteBuf> {
    @Override
    protected void decode(ChannelHandlerContext ctx, ByteBuf in,
                          List<Object> out) {
        if (in.readableBytes() != HANDSHAKE_BYTES) {
            throw new CorruptedFrameException(
                "Invalid handshake payload size");
        }
        if (in.readInt() != MAGIC) {
            throw new CorruptedFrameException("Invalid handshake magic");
        }

        int type = in.readUnsignedByte();
        int a = in.readUnsignedByte();
        int b = in.readUnsignedByte();
        int c = in.readUnsignedByte();
        int capabilities = in.readInt();
        int maxPayload = in.readInt();

        switch (type) {
            case TYPE_HELLO:
                if (b > c || maxPayload < 1
                        || maxPayload > MAX_APPLICATION_PAYLOAD) {
                    throw new CorruptedFrameException("Invalid HELLO");
                }
                out.add(new Hello(a, b, c, capabilities, maxPayload));
                break;
            case TYPE_WELCOME:
                if (c != 0 || maxPayload < 1
                        || maxPayload > MAX_APPLICATION_PAYLOAD) {
                    throw new CorruptedFrameException("Invalid WELCOME");
                }
                out.add(new Welcome(a, b, capabilities, maxPayload));
                break;
            case TYPE_READY:
                if (c != 0 || maxPayload < 1
                        || maxPayload > MAX_APPLICATION_PAYLOAD) {
                    throw new CorruptedFrameException("Invalid READY");
                }
                out.add(new Ready(a, b, capabilities, maxPayload));
                break;
            case TYPE_REJECT:
                if (b != 0 || c != 0
                        || capabilities != 0 || maxPayload != 0) {
                    throw new CorruptedFrameException("Invalid REJECT");
                }
                out.add(new Reject(a));
                break;
            default:
                throw new CorruptedFrameException(
                    "Unknown handshake message type: " + type);
        }
        // MessageToMessageDecoder tự release ByteBuf input.
    }
}
~~~

`Reject` là POJO nhỏ có trường `code`. Decoder không trả lại ByteBuf nguồn nên không retain. Nếu payload không hợp lệ, `CorruptedFrameException` được đưa vào error path của pipeline; ứng dụng phải đóng Channel theo policy.

### 8.3. Outer frame codec

~~~java
pipeline.addLast("frameDecoder",
    new LengthFieldBasedFrameDecoder(
        MAX_FRAME, 0, LENGTH_BYTES, 0, LENGTH_BYTES));
pipeline.addLast("framePrepender",
    new LengthFieldPrepender(LENGTH_BYTES));
pipeline.addLast("handshakeDecoder", new HandshakeMessageDecoder());
pipeline.addLast("handshakeEncoder", new HandshakeMessageEncoder());
~~~

`MAX_FRAME` là hard limit của ví dụ cho toàn bộ kết nối. Trong handshake, control payload hợp lệ phải đúng 16 byte. Sau khi thương lượng, `NegotiatedPayloadGuard` còn áp dụng giới hạn riêng của phiên. Một hệ thống có yêu cầu handshake rất chặt có thể dùng frame decoder nhỏ cho control phase rồi thay bằng decoder application sau khi hoàn tất.

## 9. State handler và timeout không chặn EventLoop

Mỗi accepted Channel có một `ServerHandshakeHandler` riêng; mỗi client Channel có một `ClientHandshakeHandler` riêng. Các handler giữ state nên **không dùng chung instance giữa các Channel**.

### 9.1. Timeout theo EventLoop

~~~java
private ScheduledFuture<?> timeoutTask;

private void startTimeout(ChannelHandlerContext ctx, long timeoutMillis) {
    timeoutTask = ctx.executor().schedule(() -> {
        if (state != State.ESTABLISHED && state != State.FAILED) {
            state = State.FAILED;
            ctx.fireExceptionCaught(
                new TimeoutException("Application handshake timed out"));
            ctx.close();
        }
    }, timeoutMillis, TimeUnit.MILLISECONDS);
}

private void cancelTimeout() {
    if (timeoutTask != null) {
        timeoutTask.cancel(false);
        timeoutTask = null;
    }
}
~~~

Task được schedule trên executor của Channel, thông thường là EventLoop. Nó không tạo thread chờ riêng và không chặn EventLoop. Timeout là deadline của **application handshake**, không phải TCP connect timeout hay TLS handshake timeout.

### 9.2. Client: gửi HELLO, xác nhận WELCOME bằng READY

~~~java
final class ClientHandshakeHandler extends ChannelInboundHandlerAdapter {
    enum State { NEW, WAIT_WELCOME, WAIT_READY_WRITE, ESTABLISHED, FAILED }

    private final HandshakeConfig config;
    private State state = State.NEW;
    private ScheduledFuture<?> timeoutTask;

    ClientHandshakeHandler(HandshakeConfig config) {
        this.config = config;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        state = State.WAIT_WELCOME;
        timeoutTask = ctx.executor().schedule(() -> {
            if (state == State.WAIT_WELCOME
                    || state == State.WAIT_READY_WRITE) {
                state = State.FAILED;
                ctx.close();
            }
        }, 5, TimeUnit.SECONDS);

        Hello hello = new Hello(
            config.major, config.minMinor, config.maxMinor,
            config.capabilities, config.maxPayload);
        ctx.writeAndFlush(hello).addListener(f -> {
            if (!f.isSuccess()) {
                state = State.FAILED;
                ctx.close();
            }
        });
        ctx.fireChannelActive();
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (state != State.WAIT_WELCOME) {
            ReferenceCountUtil.release(msg);
            state = State.FAILED;
            ctx.close();
            return;
        }

        if (msg instanceof Reject) {
            state = State.FAILED;
            cancelTimeout();
            ctx.close();
            return;
        }
        if (!(msg instanceof Welcome)) {
            ReferenceCountUtil.release(msg);
            state = State.FAILED;
            ctx.close();
            return;
        }

        Welcome welcome = (Welcome) msg;
        try {
            validateWelcome(welcome, config);
        } catch (IllegalArgumentException invalid) {
            state = State.FAILED;
            cancelTimeout();
            ctx.close();
            return;
        }

        state = State.WAIT_READY_WRITE;
        Ready ready = new Ready(
            welcome.major, welcome.selectedMinor,
            welcome.capabilities, welcome.maxPayload);
        ctx.writeAndFlush(ready).addListener(f -> {
            if (!f.isSuccess()) {
                state = State.FAILED;
                cancelTimeout();
                ctx.close();
                return;
            }
            state = State.ESTABLISHED;
            cancelTimeout();
            finishHandshakePipeline(ctx, welcome);
        });
    }

    private void cancelTimeout() {
        if (timeoutTask != null) {
            timeoutTask.cancel(false);
            timeoutTask = null;
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        cancelTimeout();
        if (state != State.ESTABLISHED) state = State.FAILED;
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        state = State.FAILED;
        cancelTimeout();
        ctx.close();
    }
}
~~~

Đoạn trên minh họa các nhánh chính; khi hoàn thiện ứng dụng cần thống nhất logging, reject reason, close handling và `exceptionCaught`. `finishHandshakePipeline(...)` sẽ phát `ProtocolReady` rồi gỡ handshake-only codecs/handler như phần tiếp theo.

### 9.3. Server: nhận HELLO, gửi WELCOME và chờ READY

~~~java
final class ServerHandshakeHandler extends ChannelInboundHandlerAdapter {
    enum State { WAIT_HELLO, NEGOTIATING, WAIT_READY, ESTABLISHED, FAILED }

    private final HandshakeConfig config;
    private State state = State.WAIT_HELLO;
    private Welcome selected;
    private ScheduledFuture<?> timeoutTask;

    ServerHandshakeHandler(HandshakeConfig config) {
        this.config = config;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        timeoutTask = ctx.executor().schedule(() -> {
            if (state == State.WAIT_HELLO
                    || state == State.NEGOTIATING
                    || state == State.WAIT_READY) {
                state = State.FAILED;
                ctx.close();
            }
        }, 5, TimeUnit.SECONDS);
        ctx.fireChannelActive();
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (state == State.WAIT_HELLO && msg instanceof Hello) {
            try {
                selected = negotiate((Hello) msg, config);
            } catch (IllegalArgumentException incompatible) {
                state = State.FAILED;
                cancelTimeout();
                ctx.writeAndFlush(new Reject(1))
                   .addListener(ChannelFutureListener.CLOSE);
                return;
            }

            state = State.NEGOTIATING;
            ctx.writeAndFlush(selected).addListener(f -> {
                if (!f.isSuccess()) {
                    state = State.FAILED;
                    cancelTimeout();
                    ctx.close();
                    return;
                }
                // Server vẫn chờ client xác nhận WELCOME bằng READY.
                state = State.WAIT_READY;
            });
            return;
        }

        if (state == State.WAIT_READY && msg instanceof Ready) {
            Ready ready = (Ready) msg;
            if (ready.major != selected.major
                    || ready.selectedMinor != selected.selectedMinor
                    || ready.capabilities != selected.capabilities
                    || ready.maxPayload != selected.maxPayload) {
                state = State.FAILED;
                cancelTimeout();
                ctx.close();
                return;
            }
            state = State.ESTABLISHED;
            cancelTimeout();
            finishHandshakePipeline(ctx, selected);
            return;
        }

        ReferenceCountUtil.release(msg);
        state = State.FAILED;
        cancelTimeout();
        ctx.close();
    }

    private void cancelTimeout() {
        if (timeoutTask != null) {
            timeoutTask.cancel(false);
            timeoutTask = null;
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        cancelTimeout();
        if (state != State.ESTABLISHED) state = State.FAILED;
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        state = State.FAILED;
        cancelTimeout();
        ctx.close();
    }
}
~~~

Server không chuyển sang `ESTABLISHED` ngay khi WELCOME write thành công. Nó chuyển sang `WAIT_READY`, sau đó chỉ mở application path khi nhận READY có version, capability và maxPayload khớp chính xác với WELCOME đã gửi. Client chỉ gửi READY sau khi validate WELCOME; chỉ sau khi READY write hoàn tất cục bộ, client mới phát ProtocolReady và gửi application data. TCP bảo toàn thứ tự byte nên server nhận READY trước các application frame theo sau trên cùng Channel.

READY là xác nhận client đã nhận và chấp nhận lựa chọn của server. Nó không phải ACK cho từng request nghiệp vụ; nếu cần xác nhận business operation, protocol vẫn cần response/request ID riêng.

### 9.4. Gỡ handshake-only handlers sau khi hoàn tất

Handshake codec chỉ hiểu control message 16 byte. Nếu giữ `HandshakeMessageDecoder` trong pipeline, application payload có thể bị hiểu nhầm là handshake và bị reject. Vì vậy sau khi thương lượng xong, gỡ ba handler chỉ dùng trong handshake:

~~~java
final class ProtocolReady {
    final int major;
    final int minor;
    final int capabilities;
    final int maxPayload;

    ProtocolReady(Welcome w) {
        this.major = w.major;
        this.minor = w.selectedMinor;
        this.capabilities = w.capabilities;
        this.maxPayload = w.maxPayload;
    }
}

static void finishHandshakePipeline(
        ChannelHandlerContext ctx, Welcome welcome) {
    // Phát event tới handler ứng dụng/guard phía sau handshake handler.
    ctx.fireUserEventTriggered(new ProtocolReady(welcome));

    ChannelPipeline p = ctx.pipeline();
    p.remove("handshakeDecoder");
    p.remove("handshakeEncoder");
    p.remove("handshakeHandler");
}
~~~

`ProtocolReady` mang thông số đã thương lượng. Application handler không nên tự đọc lại HELLO hoặc tự tính intersection lần nữa.

### 9.5. Guard chặn application payload trước và sau handshake

Outer frame decoder áp dụng hard cap. Guard phía sau handshake handler áp dụng **negotiatedMaxPayload** cho từng Channel và chặn application data nếu handshake chưa xong:

~~~java
final class NegotiatedPayloadGuard extends ChannelDuplexHandler {
    private int maxPayload = -1; // -1: chưa ESTABLISHED.

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object evt) {
        if (evt instanceof ProtocolReady) {
            maxPayload = ((ProtocolReady) evt).maxPayload;
        }
        ctx.fireUserEventTriggered(evt);
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf) {
            ByteBuf b = (ByteBuf) msg;
            int size = b.readableBytes();
            if (maxPayload < 1 || size > maxPayload) {
                ReferenceCountUtil.release(msg);
                ctx.close();
                return;
            }
        }
        ctx.fireChannelRead(msg);
    }

    @Override
    public void write(ChannelHandlerContext ctx, Object msg,
                      ChannelPromise promise) {
        if (msg instanceof ByteBuf) {
            ByteBuf b = (ByteBuf) msg;
            int size = b.readableBytes();
            if (maxPayload < 1 || size > maxPayload) {
                ReferenceCountUtil.release(msg);
                promise.tryFailure(
                    new TooLongFrameException("Negotiated payload limit"));
                return;
            }
        }
        ctx.write(msg, promise);
    }
}
~~~

Guard được đặt **sau handshake handler và trước application decoder/encoder** trong thứ tự pipeline. Inbound ByteBuf đi qua guard trước khi StringDecoder đọc. Outbound ByteBuf đã qua StringEncoder sẽ đi ngược qua guard trước khi tới LengthFieldPrepender. Handshake message được gửi từ chính handshake handler bắt đầu outbound ở context đó nên không đi qua guard; do đó control frame không bị nhầm là application payload.

## 10. Pipeline hoàn chỉnh và thứ tự handler

Một child pipeline có thể được lắp theo thứ tự:

~~~java
static void installPipeline(ChannelPipeline p,
                            HandshakeConfig localConfig,
                            boolean client) {
    p.addLast("frameDecoder",
        new LengthFieldBasedFrameDecoder(
            MAX_FRAME, 0, 4, 0, 4));
    p.addLast("framePrepender",
        new LengthFieldPrepender(4));
    p.addLast("handshakeDecoder",
        new HandshakeMessageDecoder());
    p.addLast("handshakeEncoder",
        new HandshakeMessageEncoder());

    if (client) {
        p.addLast("handshakeHandler",
            new ClientHandshakeHandler(localConfig));
    } else {
        p.addLast("handshakeHandler",
            new ServerHandshakeHandler(localConfig));
    }

    p.addLast("payloadGuard", new NegotiatedPayloadGuard());
    p.addLast("stringDecoder", new StringDecoder(StandardCharsets.UTF_8));
    p.addLast("stringEncoder", new StringEncoder(StandardCharsets.UTF_8));
    p.addLast("application", client
        ? new ClientApplicationHandler()
        : new ServerApplicationHandler());
}
~~~

### Inbound trước khi handshake hoàn tất

~~~text
HEAD
  -> frameDecoder
  -> handshakeDecoder
  -> handshakeHandler
  -> payloadGuard
  -> stringDecoder
  -> application
  -> TAIL
~~~

HELLO, WELCOME và READY được chuyển thành POJO và dừng tại handshake handler. Guard chưa nhận `ProtocolReady`, nên application ByteBuf đến trước khi READY được chấp nhận sẽ bị từ chối.

### Outbound khi gửi HELLO/WELCOME/READY

~~~text
handshakeHandler
  -> handshakeEncoder
  -> framePrepender
  -> HEAD
~~~

### Outbound sau khi handshake thành công

~~~text
application
  -> stringEncoder
  -> payloadGuard
  -> framePrepender
  -> HEAD
~~~

Outbound đi ngược từ Tail về Head. Vì vậy `framePrepender` được thêm trước `stringEncoder` trong danh sách, để `StringEncoder` chạy trước khi prepender nhận ByteBuf.

### Vì sao phải remove handshake decoder?

Sau khi READY được chấp nhận, các frame tiếp theo là application payload. Nếu handshake decoder vẫn đứng trước payload guard, nó sẽ cố đọc magic/type của control message từ application data và có thể đóng Channel. Gỡ handshake-only codecs là một cách chuyển phase rõ ràng.

Một thiết kế khác giữ một **stateful protocol decoder** xử lý cả control và application message theo state; cách đó có thể hợp lý với protocol phức tạp, nhưng phải đảm bảo không trộn control state với business state và kiểm thử mọi chuyển tiếp.

## 11. Client và server application handler chỉ chạy sau ProtocolReady

Client có thể gửi request đầu tiên khi nhận `ProtocolReady`:

~~~java
final class ClientApplicationHandler extends SimpleChannelInboundHandler<String> {
    private boolean ready;

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object evt) {
        if (evt instanceof ProtocolReady) {
            ProtocolReady readyInfo = (ProtocolReady) evt;
            ready = true;
            System.out.println("Negotiated minor=" + readyInfo.minor);
            ctx.writeAndFlush("PING");
        }
        ctx.fireUserEventTriggered(evt);
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String response) {
        if (!ready) {
            ctx.close();
            return;
        }
        System.out.println("Response: " + response);
    }
}
~~~

Server application handler xử lý message sau khi guard đã kiểm tra negotiated payload limit:

~~~java
final class ServerApplicationHandler
        extends SimpleChannelInboundHandler<String> {
    private boolean ready;

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object evt) {
        if (evt instanceof ProtocolReady) {
            ready = true;
        }
        ctx.fireUserEventTriggered(evt);
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        if (!ready) {
            ctx.close();
            return;
        }
        String response = "PING".equals(request) ? "PONG" : "ERR";
        ctx.writeAndFlush(response)
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }
}
~~~

Đây là ví dụ text application protocol để tập trung vào handshake. Hệ thống thực tế nên dùng message object có **request ID, type, version và validation** thay vì dựa vào String command.

## 12. Capability negotiation có thể thay đổi behavior ra sao?

Chỉ bật một feature sau khi server và client cùng chọn nó. Một số ví dụ:

| Capability | Khi được chọn | Khi không được chọn |
| --- | --- | --- |
| **COMPRESSION** | Hai bên thống nhất thuật toán, dictionary và giới hạn decompressed size | Gửi payload không nén |
| **HEARTBEAT** | Hai bên dùng ping/pong và timeout đã định nghĩa | Không gửi heartbeat của protocol |
| **MULTIPLEX** | Nhiều request có thể đồng thời trên một Channel, cần stream/request ID | Tuần tự hóa request theo quy tắc mặc định |
| **CHECKSUM** | Bật checksum theo thuật toán và phạm vi byte đã định nghĩa | Dùng integrity mechanism mặc định, ví dụ TLS |
| **BATCHING** | Gộp nhiều message theo batch format | Gửi từng message riêng |

### Feature có dependency

Một số capability chỉ hợp lệ khi feature khác được chọn. Ví dụ MULTIPLEX cần REQUEST_ID. Server không nên chỉ lấy giao bit flags nếu tập bit đó tạo ra một cấu hình không hợp lệ.

Có thể xác định dependency:

~~~java
static boolean validSelection(int caps) {
    boolean multiplex = (caps & CAP_MULTIPLEX) != 0;
    boolean requestId = (caps & CAP_REQUEST_ID) != 0;
    return !multiplex || requestId;
}
~~~

Sau khi tính intersection, server phải kiểm tra `validSelection(selectedCapabilities)`. Nếu không hợp lệ, bỏ feature tùy chọn theo một policy xác định hoặc reject nếu đó là yêu cầu bắt buộc.

### Không thương lượng capability bằng suy đoán

Đừng tự bật compression chỉ vì client gửi payload có vẻ nén được. Không suy ra heartbeat từ việc Channel lâu không có traffic. **Capability là hợp đồng được hai bên thống nhất**, còn quyết định sử dụng trong từng request có thể cần thêm message-level metadata.

## 13. Security: downgrade, spoofing và giới hạn handshake

Handshake chạy trên mạng nên mọi field đều phải được xem là input không đáng tin.

### 13.1. Downgrade attack

Kẻ trung gian có thể cố sửa HELLO/WELCOME để hai bên chọn version cũ hoặc tắt một capability bảo mật.

Biện pháp:

- Thực hiện thương lượng trong **TLS session đã xác thực** khi có thể.
- Client kiểm tra WELCOME nằm trong version range đã gửi và capability là subset đã đề xuất.
- Server chỉ chọn từ intersection, không tự bật feature không được client hỗ trợ.
- Không tự fallback im lặng sang major version yếu hơn.
- Nếu protocol dùng chữ ký/MAC cho handshake, ràng buộc toàn bộ transcript và nonce/session identity.

**Capability negotiation không phải authentication.** HELLO nói client hỗ trợ feature gì, không chứng minh client là ai.

### 13.2. TLS và ALPN

Nếu dùng TLS:

1. TCP connect/accept.
2. TLS handshake và xác thực certificate.
3. Application HELLO/WELCOME/READY bên trong kênh đã mã hóa, nếu cần negotiation riêng.
4. Chỉ sau đó mới cho application request đi qua.

Nếu ALPN đã chọn protocol identifier, application handshake không nên thương lượng lại một tên protocol mâu thuẫn. Có thể dùng handshake cho **version/capability bên trong protocol đã chọn**.

### 13.3. Không cho application data đi trước

Trước ESTABLISHED, chỉ chấp nhận control message hợp lệ đúng state. Nếu nhận application frame trước khi hoàn tất READY:

- Không đưa vào business handler.
- Không giữ trong queue không giới hạn để chờ handshake.
- Release buffer nếu handler drop nó.
- Đóng Channel hoặc gửi REJECT theo policy.

Guard trong bài dùng `maxPayload=-1` trước ProtocolReady để từ chối data sớm.

### 13.4. Giới hạn tài nguyên

- Đặt hard cap cho control frame và application frame.
- Handshake timeout ngắn, có thể khác timeout TLS.
- Giới hạn số kết nối chưa hoàn tất handshake.
- Giới hạn số byte và số message giữ trong cumulation/queue.
- Không cho client gửi HELLO lặp lại để reset timeout hoặc đổi state.
- Log reject code và Channel ID, không log bí mật/payload nhạy cảm.
- Rate limit kết nối mới và lỗi protocol theo IP/identity khi phù hợp.

### 13.5. Replay và session binding

Nếu handshake chỉ chọn version/capabilities và không tạo trạng thái xác thực, replay có thể không gây tác động nghiệp vụ lớn nhưng vẫn có thể làm lặp connection setup. Nếu handshake gắn với authentication, key exchange, session token hoặc nonce, cần chống replay và ràng buộc transcript với TLS session/peer identity.

Không dùng một nonce do client tự gửi như bằng chứng chống replay nếu server không kiểm tra uniqueness, freshness hoặc chữ ký/MAC phù hợp.

## 14. Error handling và lifecycle

Một state machine tốt phải định nghĩa kết quả cho mọi tình huống:

| Sự kiện | State hiện tại | Xử lý đề xuất |
| --- | --- | --- |
| HELLO hợp lệ | Server WAIT_HELLO | Tính WELCOME, gửi và chuyển sang WAIT_READY sau local write completion |
| HELLO major không hỗ trợ | Server WAIT_HELLO | REJECT rồi đóng |
| Không có minor chung | Server WAIT_HELLO | REJECT rồi đóng |
| Message không phải HELLO | Server WAIT_HELLO | Release nếu cần, đóng |
| Message không phải READY | Server WAIT_READY | Release nếu cần, đóng |
| WELCOME hợp lệ | Client WAIT_WELCOME | Validate selection, gửi READY và chờ local write completion |
| READY hợp lệ | Server WAIT_READY | So sánh chính xác selection, chuyển ESTABLISHED |
| READY write thành công | Client WAIT_READY_WRITE | Chuyển ESTABLISHED và phát ProtocolReady |
| WELCOME chọn version ngoài range | Client WAIT_WELCOME | Reject peer, đóng |
| REJECT | Client WAIT_WELCOME | Ghi mã lỗi, đóng |
| Application data trước handshake | Chưa ESTABLISHED | Không chuyển vào business; đóng |
| Handshake timeout | WAIT_HELLO/NEGOTIATING/WAIT_READY/WAIT_WELCOME/WAIT_READY_WRITE | FAILED và đóng |
| WELCOME write failure | Server NEGOTIATING | FAILED, đóng |
| READY write failure | Client WAIT_READY_WRITE | FAILED, đóng |
| Channel inactive | Bất kỳ state | Cancel timer, dọn pending resource |
| Lỗi decoder/magic/size | Bất kỳ pre-handshake state | Exception path, đóng |

### Đóng Channel khi handshake chưa hoàn tất

Override `channelInactive` để hủy timer và thông báo các thành phần đang chờ:

~~~java
@Override
public void channelInactive(ChannelHandlerContext ctx) {
    cancelTimeout();
    if (state != State.ESTABLISHED) {
        state = State.FAILED;
    }
    ctx.fireChannelInactive();
}
~~~

Không giữ một `ChannelPromise` hoặc `CompletableFuture` chờ handshake vô thời hạn. Nếu API ứng dụng trả một future đại diện cho `connect + handshake`, phải hoàn tất future đó ở cả nhánh success, reject, timeout và channel close.

### WriteFuture không phải ACK của peer

Server gửi WELCOME, `writeFuture` thành công chỉ đưa server sang `WAIT_READY`; nó chưa chứng minh client đã nhận hoặc chấp nhận lựa chọn. Client phải **nhận, decode, validate WELCOME và gửi READY**. Server chỉ phát ProtocolReady sau khi READY hợp lệ đến; client phát ProtocolReady sau khi READY write hoàn tất cục bộ. Tương tự, client gửi HELLO thành công không có nghĩa server chấp nhận.

Nếu ứng dụng cần biết server đã xử lý một request sau handshake, cần response/ACK nghiệp vụ với request ID; không dùng writeFuture thay thế.

## 15. UDP và handshake

UDP không có TCP connection state, nên handshake phải được thiết kế theo **datagram và session identity**:

- Mỗi HELLO/CHALLENGE/ACCEPT là một DatagramPacket.
- Có thể cần nonce, cookie hoặc token để tránh giữ state cho địa chỉ giả mạo.
- Datagram có thể mất, trùng, đảo thứ tự; handshake phải có sequence/idempotency và retry.
- Giới hạn kích thước control datagram để tránh IP fragmentation.
- Không phản hồi một gói lớn cho một HELLO nhỏ nếu có nguy cơ amplification.
- Địa chỉ sender không tự chứng minh danh tính peer.

Một UDP handshake state machine cần TTL và cleanup session map; không tạo state vô hạn cho mỗi địa chỉ gửi HELLO. Với protocol có yêu cầu reliability và congestion control, cân nhắc dùng QUIC hoặc transport phù hợp thay vì tự xây toàn bộ cơ chế trên UDP.

## 16. Kiểm thử negotiation logic bằng JUnit 5

Hàm `negotiate(...)` thuần không cần socket:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class HandshakeNegotiationTest {
    private static final int HEARTBEAT = 1 << 1;
    private static final int MULTIPLEX = 1 << 2;

    @Test
    void choosesHighestCommonMinorAndCapabilityIntersection() {
        HandshakeConfig server =
            new HandshakeConfig(1, 1, 2,
                HEARTBEAT | MULTIPLEX, 32768);
        Hello hello = new Hello(
            1, 0, 3,
            HEARTBEAT | MULTIPLEX | (1 << 5),
            65536);

        Welcome welcome = negotiate(hello, server);
        assertEquals(1, welcome.major);
        assertEquals(2, welcome.selectedMinor);
        assertEquals(HEARTBEAT | MULTIPLEX, welcome.capabilities);
        assertEquals(32768, welcome.maxPayload);
    }

    @Test
    void rejectsWhenNoMinorVersionIntersects() {
        HandshakeConfig server =
            new HandshakeConfig(1, 0, 1, 0, 1024);
        Hello hello = new Hello(1, 2, 3, 0, 1024);
        assertThrows(IllegalArgumentException.class,
            () -> negotiate(hello, server));
    }

    @Test
    void rejectsDifferentMajorVersion() {
        HandshakeConfig server =
            new HandshakeConfig(2, 0, 3, 0, 1024);
        Hello hello = new Hello(1, 0, 3, 0, 1024);
        assertThrows(IllegalArgumentException.class,
            () -> negotiate(hello, server));
    }

    @Test
    void clientRejectsCapabilitiesItDidNotOffer() {
        HandshakeConfig client =
            new HandshakeConfig(1, 0, 2, HEARTBEAT, 4096);
        Welcome invalid = new Welcome(
            1, 1, HEARTBEAT | MULTIPLEX, 2048);
        assertThrows(IllegalArgumentException.class,
            () -> validateWelcome(invalid, client));
    }
}
~~~

Các test xác minh version intersection, capability intersection, max payload và kiểm tra selection ở client. Nếu protocol bổ sung `requiredCapabilities`, thêm test reject khi thiếu một bit bắt buộc.

## 17. Kiểm thử codec và state transition bằng EmbeddedChannel

### 17.1. Kiểm tra encode các control message

Outbound pipeline phải thêm handshake payload rồi outer length prefix:

~~~java
EmbeddedChannel encoder = new EmbeddedChannel(
    new LengthFieldPrepender(4),
    new HandshakeMessageEncoder());
~~~

Gọi `writeOutbound(hello)`, `writeOutbound(welcome)`, `writeOutbound(ready)` và `writeOutbound(reject)` sẽ đi ngược từ Tail: **HandshakeMessageEncoder** chạy trước, sau đó **LengthFieldPrepender**. Mỗi control message phải có payload đúng 16 byte; EmbeddedChannel có thể đưa ra hai ByteBuf riêng: header và payload.

Test cần:

1. Đọc header, xác minh length = 16.
2. Đọc payload, xác minh magic/type/version/capabilities và đúng message type tương ứng.
3. Ghép hai buffer vào một wire buffer bằng overload copy có index rõ ràng nếu muốn feed decoder.
4. Release header, payload và wire buffer theo đúng ownership.

### 17.2. Decode và round trip

~~~java
EmbeddedChannel decoder = new EmbeddedChannel(
    new LengthFieldBasedFrameDecoder(20, 0, 4, 0, 4),
    new HandshakeMessageDecoder());
~~~

Gửi wire buffer chứa length=16 và payload của HELLO, WELCOME, READY hoặc REJECT. Kết quả `readInbound()` phải là đúng POJO và giữ nguyên các field. `MessageToMessageDecoder` tự release ByteBuf frame input; các control message là POJO nên không cần release.

### 17.3. Test state machine

Với EmbeddedChannel đã cài đầy đủ pipeline, nên kiểm tra:

- Server nhận HELLO hợp lệ → gửi WELCOME → WAIT_READY; nhận READY khớp cấu hình → phát ProtocolReady.
- Client nhận WELCOME hợp lệ → gửi READY; READY write thành công → phát ProtocolReady.
- Server nhận major/version không tương thích → REJECT và đóng.
- Client nhận WELCOME có capability không được đề xuất → đóng.
- Application frame đến trước READY → không được chuyển tới business handler.
- Timeout → Channel đóng và future kết nối ứng dụng hoàn tất lỗi.
- Channel đóng giữa lúc NEGOTIATING/WAIT_READY/WAIT_READY_WRITE → timer bị hủy và không phát ProtocolReady.

**Không dùng sleep trong test để chờ timeout.** Có thể inject timeout rất ngắn hoặc tách scheduler/clock để kiểm soát; kiểm tra state bằng `runScheduledPendingTasks()` trong phạm vi hỗ trợ của EmbeddedChannel và test framework đang dùng.

### 17.4. Giới hạn EmbeddedChannel

EmbeddedChannel kiểm tra pipeline và state logic trong bộ nhớ. Nó không chứng minh:

- TCP connect/accept thực tế.
- TLS certificate, cipher suite hoặc ALPN handshake thực.
- Packet loss, UDP replay, NAT hoặc amplification.
- EventLoop latency dưới tải.
- Timeout chính xác theo scheduler/OS ở production.

Những phần đó cần integration test với socket thật, TLS test certificate và load/soak test.

## 18. Checklist thiết kế một application handshake

Trước khi đưa protocol vào production, kiểm tra:

| Nhóm | Câu hỏi |
| --- | --- |
| **Framing** | HELLO/WELCOME/READY có format rõ, length bounded, magic và type không? |
| **Version** | Major/minor range có quy tắc tương thích và fallback rõ không? |
| **Capabilities** | Optional/required/unknown bits có semantics xác định không? |
| **Limits** | maxPayload, maxFrame, concurrent requests và timeout có giới hạn không? |
| **State** | State per Channel, message đúng thứ tự, duplicate HELLO có bị từ chối không? |
| **Pipeline** | Handshake decoder có được remove/switch sau khi hoàn tất không? |
| **Ownership** | Buffer bị reject/drop có release; buffer forward có tránh double release không? |
| **Security** | TLS/authentication, downgrade protection, nonce/session binding có phù hợp không? |
| **Lifecycle** | Timeout, close, write failure, executor rejection có cleanup không? |
| **Observability** | Có log version, capability selection, reject code, duration và Channel ID không? |
| **Testing** | Có test mismatch, malformed, partial/coalesced frame, early application data và timeout không? |

## 19. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi TCP connect success là application ready | Gửi request trước khi server hiểu protocol | Chỉ phát readiness sau READY hợp lệ |
| Không có handshake timeout | Peer giữ Channel và state vô hạn | Timer per Channel, close khi quá hạn |
| Chọn version cao nhất của server mà không xét client | Hai bên dùng semantics khác nhau | Chọn trong khoảng giao |
| Không validate WELCOME ở client | Server có thể chọn feature/version ngoài offer | Kiểm tra selection là subset và trong range |
| Bật mọi capability client gửi | Dùng feature server không thực sự hỗ trợ | Intersection với supported mask |
| Không phân biệt required/optional | Kết nối thành công nhưng thiếu tính năng bắt buộc | Thêm required mask hoặc reject rõ |
| Giữ handshake decoder sau ESTABLISHED | Application payload bị parse thành control message | Remove hoặc chuyển state decoder |
| Chia sẻ một mutable handshake handler | State của các Channel ghi đè lẫn nhau | Tạo handler instance riêng cho mỗi Channel |
| Cho application data đi trước READY | Bypass negotiation, parser sai state | Guard trước business |
| Fallback im lặng về version cũ | Downgrade hoặc lỗi khó truy vết | Chính sách fallback tường minh, có bảo vệ |
| Chỉ log exception không có Channel ID/version | Khó điều tra mismatch | Log state, selected version, reject code |
| Block EventLoop chờ handshake | Những Channel khác cùng EventLoop bị trễ | Listener và scheduled timeout |
| Coi WELCOME writeFuture là client ACK | Server đánh dấu peer đã nhận khi chưa có bằng chứng | Chờ READY xác nhận selection |
| Thương lượng compression nhưng không giới hạn output | Decompression bomb / memory exhaustion | Giới hạn compressed và decompressed size |
| UDP giữ session map vô hạn | State exhaustion | TTL, cookie/challenge và rate limit |

## 20. Bài tập thực hành

### Bài tập A — Thiết kế version range

Client hỗ trợ major 1, minor 1–4. Server hỗ trợ major 1, minor 2–3. Tính version được chọn. Sau đó đổi server sang major 2 và giải thích vì sao không được tự chọn minor version thấp của major 1.

### Bài tập B — Capability intersection

Client hỗ trợ `COMPRESSION | HEARTBEAT | MULTIPLEX`; server hỗ trợ `HEARTBEAT | MULTIPLEX`. Hãy tính mask được chọn. Sau đó đánh dấu COMPRESSION là required và thiết kế reject path.

### Bài tập C — Giới hạn payload

Client đề xuất 64 KiB, server cho phép 16 KiB. Tính negotiatedMaxPayload và maxFrameLength khi header length là 4 byte. Viết guard inbound/outbound để enforce giá trị đã chọn.

### Bài tập D — Sửa state machine

Một ServerHandshakeHandler nhận HELLO, gửi WELCOME rồi lập tức chuyển ESTABLISHED mà không chờ READY. Tìm lỗi và sửa để server chỉ mở application path sau khi nhận READY khớp selection; client chỉ gửi READY sau khi validate WELCOME.

### Bài tập E — Chặn application data trước handshake

Dùng EmbeddedChannel gửi một application frame trước HELLO và trước READY. Xác minh business handler không nhận message. Sau đó gửi HELLO/WELCOME/READY hợp lệ và kiểm tra request chỉ được nhận sau ProtocolReady.

### Bài tập F — Timeout và close

Thiết kế test cho client không nhận WELCOME trong 5 giây, client gửi READY nhưng write thất bại, server chờ READY quá hạn, và Channel đóng khi timer còn pending. Xác minh timer bị cancel, future được hoàn tất và không còn message bị giữ.

### Bài tập G — TLS và ALPN

Một service hỗ trợ `h2` và `my-protocol/1`. Chỉ ra phần nào nên thương lượng bằng ALPN và phần nào nên để application HELLO/WELCOME xử lý. Phân tích nguy cơ nếu application handshake chạy trước khi TLS authentication hoàn tất.

### Bài tập H — UDP handshake

Thiết kế HELLO/CHALLENGE/RESPONSE/ACCEPT có nonce hoặc cookie, TTL và retry. Giải thích cách hạn chế state exhaustion, replay và amplification.

### Câu hỏi tự đánh giá

1. TCP connect success khác TLS handshake success thế nào?
2. Application handshake tạo ra thông tin nào?
3. READY xác nhận điều gì mà WELCOME writeFuture không xác nhận?
4. Vì sao state phải được lưu theo từng Channel?
5. Major và minor version nên có semantics gì?
6. Cách tính khoảng version giao?
7. Vì sao client phải validate WELCOME?
8. Capability intersection là phép toán nào?
9. Required capability khác optional capability ra sao?
10. Unknown capability bit nên được xử lý thế nào?
11. maxPayload khác maxFrameLength thế nào?
12. Khi nào nên dùng TLS ALPN thay cho application handshake?
13. Vì sao handshake timeout phải không blocking EventLoop?
14. Tại sao phải gỡ handshake decoder sau khi ESTABLISHED?
15. Application data đến trước READY cần được xử lý thế nào?
16. WriteFuture success của WELCOME có chứng minh client đã nhận không?
17. Downgrade attack có thể tác động version/capability ra sao?
18. Vì sao compression cần giới hạn kích thước sau giải nén?
19. UDP handshake cần xử lý khác TCP handshake ở điểm nào?
20. EmbeddedChannel chứng minh được gì và không chứng minh được gì?
21. Những nhánh lifecycle nào phải hoàn tất pending handshake future?

**Tiêu chí hoàn thành:** Người học thiết kế được state machine handshake theo Channel, thương lượng version/capability/limits theo quy tắc xác định, chỉ mở application path sau khi cả hai phía chấp nhận cấu hình, bảo vệ timeout và downgrade, đồng thời kiểm thử codec/state transitions bằng EmbeddedChannel.

## 21. Tài liệu tham khảo

- **Netty 4.1 — ChannelPipeline:** https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html — thứ tự inbound/outbound handler.
- **Netty 4.1 — ChannelFuture:** https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html — completion của connect/write/close.
- **Netty 4.1 — ChannelHandlerContext:** https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html — schedule task trên executor và chuyển event.
- **Netty 4.1 — LengthFieldBasedFrameDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html — bounded length-prefixed framing.
- **Netty 4.1 — LengthFieldPrepender:** https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldPrepender.html — outbound frame prefix.
- **Netty 4.1 — MessageToMessageDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/MessageToMessageDecoder.html — control payload decoding và input ownership.
- **Netty 4.1 — MessageToMessageEncoder:** https://netty.io/4.1/api/io/netty/handler/codec/MessageToMessageEncoder.html — handshake message encoding.
- **Netty 4.1 — SslHandler:** https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html — TLS handshakeFuture và TLS pipeline.
- **Netty 4.1 — EmbeddedChannel:** https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html — kiểm thử pipeline và state trong bộ nhớ.
- **RFC 7301 — TLS Application-Layer Protocol Negotiation (ALPN):** https://www.rfc-editor.org/rfc/rfc7301 — thương lượng protocol identifier trong TLS.
- **Netty Reference-counted objects:** https://netty.io/wiki/reference-counted-objects.html — ownership, retain và release.
