# Mô hình đe dọa tại biên nhận dữ liệu mạng trong Netty

## 1. Vì sao biên mạng phải được xem là vùng dữ liệu không đáng tin?

Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, người học xây dựng client/server bất đồng bộ bằng Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec TCP/UDP, quản lý `ByteBuf`, reference counting, backpressure, TLS và kiểm thử bằng `EmbeddedChannel`. Một máy chủ có thể hoạt động đúng với client hợp lệ nhưng vẫn bị tấn công ngay tại thời điểm nhận bytes từ socket: trước khi bất cứ logic nghiệp vụ nào có cơ hội kiểm tra dữ liệu.

Ví dụ, một client TCP bình thường gửi frame dài 200 bytes theo giao thức độ dài cố định; kẻ tấn công có thể gửi một header khai báo frame dài 2 GiB, gửi từng byte thật chậm, gửi hàng triệu frame rỗng, cố tình tạo dữ liệu JSON lồng nhau quá sâu, hoặc gửi HTTP plaintext vào cổng TLS. Nếu chương trình đọc dữ liệu và cấp phát/parse theo giả định “client chắc chắn đúng giao thức”, kẻ tấn công có thể gây hết bộ nhớ, nghẽn `EventLoop` hoặc đi vào nhánh xử lý không được bảo vệ.

**Mô hình đe dọa (threat model)** là cách mô tả có hệ thống: ta muốn bảo vệ tài sản nào, ai có thể tác động vào hệ thống, dữ liệu đi qua những ranh giới tin cậy nào, điều gì có thể sai, rủi ro ở đâu và cần kiểm soát/kiểm thử ra sao.

Trong bài này, **biên nhận dữ liệu mạng** là toàn bộ đoạn từ lúc endpoint công khai nhận TCP/UDP bytes hoặc HTTP/WebSocket requests đến lúc ứng dụng công nhận một message có cấu trúc, đã xác thực/ủy quyền phù hợp và được phép đi vào xử lý nghiệp vụ.

Sau bài học, bạn có thể:

- Vẽ data-flow và đánh dấu ranh giới tin cậy của một Netty server.
- Liệt kê tài sản, tác nhân, khả năng của attacker và các tình huống misuse cụ thể.
- Dùng STRIDE kết hợp phân tích cạn tài nguyên để ưu tiên mối đe dọa.
- Đặt kiểm soát **trước** khi decode/parse hoặc cấp phát lượng bộ nhớ lớn.
- Thiết kế pipeline có giới hạn frame, timeout, quota, TLS, xác thực, kiểm soát tải và cleanup `ByteBuf`.
- Kiểm thử input phân mảnh, frame lỗi, tốc độ bất thường, lỗi TLS và rò bộ nhớ bằng `EmbeddedChannel` kết hợp integration test.

## 2. Xác định phạm vi và giả định của mô hình

Một threat model hữu ích luôn ghi rõ **phạm vi bảo vệ** thay vì chỉ đưa ra danh sách tấn công chung chung.

### 2.1. Hệ thống ví dụ

Xét một server Netty phục vụ hai loại client:

1. **TCP có TLS**: client gửi message nhị phân dạng length-prefixed, server giải mã, xác thực phiên và xử lý lệnh tra cứu/ghi trạng thái.
2. **HTTPS/WSS**: trình duyệt kết nối qua TLS, thực hiện WebSocket Upgrade, gửi JSON event và nhận phản hồi theo thời gian thực.

Một vài client có thể gửi dữ liệu từ mạng công khai; phía trước Netty có thể có load balancer hoặc reverse proxy. Server gọi authentication service, database và broker; kết quả được trả qua các channel tương ứng.

```mermaid
flowchart LR
    A["Client / kẻ tấn công<br/>mạng không tin cậy"] --> B["LB / reverse proxy<br/>(nếu có)"]
    B --> C["Socket TCP/UDP<br/>Netty Channel"]
    C --> D["TLS / transport guard"]
    D --> E["Framing, codec,<br/>giới hạn message"]
    E --> F["Validation + authn"]
    F --> G["Authorization +<br/>business handler"]
    G --> H["DB / broker / API"]
    G --> I["Outbound response<br/>backpressure"]
    I --> A
```

Sơ đồ biểu diễn luồng logic. Khi proxy terminate TLS, **ranh giới TLS nằm tại proxy**, không phải tại backend; giữa proxy và backend phải có chính sách mạng/TLS/xác thực riêng. Nếu proxy chuyển nguyên TLS end-to-end, backend Netty vẫn phải đặt `SslHandler` trước codec ứng dụng.

### 2.2. Tài sản cần bảo vệ

| Tài sản | Hệ quả nếu bị xâm phạm |
| --- | --- |
| Tính sẵn sàng của `EventLoop`, worker pool và socket | Client hợp lệ mất kết nối, latency tăng hoặc outage |
| Heap, direct memory, bộ đệm TLS, `ByteBuf` | Out-of-memory, rò bộ nhớ, GC pressure |
| CPU cho TLS, framing, JSON parsing, giải nén | Starvation, nghẽn CPU, timeout hàng loạt |
| Khóa riêng TLS, token, session và thông tin người dùng | Mất bí mật, giả mạo danh tính |
| Tính toàn vẹn của command và trạng thái nghiệp vụ | Ghi sai dữ liệu, thực thi thao tác trái phép |
| Giới hạn tải của database/broker/API phụ thuộc | Sự cố dây chuyền khi request chưa hợp lệ vẫn gọi downstream |
| Nhật ký và telemetry | Mất khả năng điều tra, log injection, rò dữ liệu nhạy cảm |

### 2.3. Tác nhân và khả năng giả định

Một attacker từ Internet có thể:

- Mở/đóng nhiều kết nối, kiểm soát thời điểm gửi, phân mảnh bytes, gửi zero bytes trong khoảng dài hoặc gửi burst lớn.
- Tạo header, length field, body, frame, JSON/CBOR/Protobuf field, WebSocket control data tùy ý.
- Cố gửi bản tin không đúng protocol, bản tin lặp, không đúng thứ tự, hết hạn hoặc vượt giới hạn.
- Cố đo thời gian phản hồi và gửi yêu cầu thất bại liên tục.
- Giả mạo một số trường ở tầng ứng dụng như `Origin`, `X-Forwarded-For` hoặc session ID nếu chúng không được bảo vệ.

Không tự giả định attacker có private key server, quyền admin hoặc truy cập database. Nếu kịch bản có client đã đăng nhập nhưng bị xâm nhập, hãy thêm tác nhân **authenticated but malicious client**: TLS và đăng nhập không làm payload của client trở thành an toàn.

### 2.4. Các ranh giới tin cậy

```text
UNTRUSTED NETWORK BYTES
  → TLS authenticated transport?  (chưa chắc client đã được xác thực)
  → valid protocol frame?         (chỉ cấu trúc hợp lệ)
  → valid application message?    (chỉ cú pháp/ngữ nghĩa cơ bản)
  → authenticated identity?       (ai đang gửi?)
  → authorized operation?         (được làm gì?)
  → accepted for business work?   (có quota/capacity?)
  → business side effects
```

**Không được gộp các mốc này lại.** Chứng chỉ server hợp lệ cho client biết đang nói chuyện với server nào, nhưng **không tự xác thực người dùng client**. Một frame JSON hợp lệ không có nghĩa command được phép thực thi. Một session đã xác thực cũng không cho phép gửi vô hạn dữ liệu.

## 3. Phân tích theo STRIDE và mối đe dọa cạn tài nguyên

STRIDE là một cách gợi ý hỏi “điều gì có thể sai” tại mỗi thành phần/luồng dữ liệu:

| Nhóm | Tình huống ở biên Netty | Kiểm soát và bằng chứng cần có |
| --- | --- | --- |
| **Spoofing** — giả mạo | Giả session/token, tin IP trong header không đáng tin, giả địa chỉ nguồn UDP | TLS endpoint validation, mTLS khi cần, authn, chỉ tin header proxy từ nguồn được phép |
| **Tampering** — sửa đổi | Payload bị sửa trên đường mạng, frame sai định dạng, dữ liệu bị diễn giải khác qua proxy | TLS, parser có quy tắc duy nhất, validation đầy đủ, kiểm thử end-to-end |
| **Repudiation** — phủ nhận | Không xác định ai gửi lệnh, log bị chèn dòng hoặc thiếu request ID | Audit event tối thiểu, trace ID đáng tin, log có escaping/redaction |
| **Information disclosure** — lộ thông tin | Trả stack trace, gửi thông báo chi tiết về certificate/token, vô tình echo secret | Phản hồi lỗi ổn định, giảm thông tin public, bảo vệ telemetry/log |
| **Denial of service** — từ chối dịch vụ | Frame quá lớn, slowloris, JSON quá sâu, quá nhiều kết nối, CPU-heavy decoding, retry storm | Giới hạn byte/time/concurrency/rate, bounded queue, overload policy |
| **Elevation of privilege** — nâng quyền | Dùng route/message type không kiểm tra quyền, coi kết nối TLS là client admin | Authentication + authorization ở từng command, phân tách session state |

Trong dịch vụ mạng, **DoS còn cần tách theo tài nguyên**: bộ nhớ, CPU, file descriptor, thread, TLS handshake, inbound parser, outbound buffer, connection pool và các phụ thuộc. Cùng một payload có thể tạo chi phí nhỏ ở phía attacker nhưng chi phí rất lớn ở server.

### 3.1. Mẫu ghi nhận một mối đe dọa

Ví dụ:

| Trường | Nội dung |
| --- | --- |
| ID | `NET-IN-01` |
| Entry point | TCP port nhận frame length-prefix |
| Tài sản | Direct memory và tính sẵn sàng của EventLoop |
| Attacker kiểm soát | 4 byte length header, tốc độ gửi body, số Channel |
| Hành vi | Khai báo length rất lớn rồi không gửi body |
| Hậu quả | Giữ trạng thái parse/kết nối, có thể gây cấp phát hoặc tốn CPU/bộ nhớ tùy implementation |
| Kiểm soát | `LengthFieldBasedFrameDecoder` có maxFrameLength, deadline lắp frame, quota connection |
| Kiểm thử | Header vượt max; fragment dở dang; 1.000 connection đồng thời |
| Rủi ro còn lại | Burst của nhiều connection dưới từng quota, lệch thời gian do EventLoop lag |

Đây là tài liệu có thể review. Threat model không kết thúc khi đã vẽ sơ đồ; nó nên tạo thành **yêu cầu có thể kiểm tra được** và được cập nhật mỗi khi thêm protocol, encoder, proxy hoặc đường xử lý nghiệp vụ.

## 4. Nhận diện các điểm vào trong Netty

Không chỉ `channelRead()` mới là đầu vào:

- `Bootstrap` / `ServerBootstrap` tiếp nhận Channel và cấu hình socket.
- TLS handler đọc TLS record, thực hiện handshake, certificate validation và alert.
- `ByteToMessageDecoder`/`MessageToMessageDecoder` dựng frame từ bytes.
- HTTP decoder, WebSocket protocol handler và aggregator xử lý cú pháp riêng.
- `IdleStateEvent`, close/reset, user event và scheduled task ảnh hưởng vòng đời.
- Metadata từ proxy, thông tin peer, credential và header ứng dụng có thể thay đổi quyết định auth/routing.
- UDP datagram cung cấp địa chỉ nguồn từ packet nhưng không bảo đảm nguồn thực sự đáng tin khi chưa có cơ chế xác thực thích hợp.
- Kết quả async từ worker/downstream quay về `EventLoop` có thể mang dữ liệu do một nguồn ngoài kiểm soát.

Một sơ đồ pipeline giúp nhìn đúng thứ tự:

```text
TCP bytes
  -> [SslHandler nếu là TLS]
  -> [Frame length / HTTP decoder / WS frame decoder]
  -> [Size + syntax guard]
  -> [Authentication/session gate]
  -> [Authorization + per-identity quota]
  -> [Business handler và downstream limits]

Outbound:
  Business response -> encoder -> TLS -> ChannelOutboundBuffer -> socket
```

Với TLS, `SslHandler` phải giải mã trước khi decoder ứng dụng thấy plaintext. Nếu đặt một handler nghiệp vụ trước `SslHandler` trong luồng inbound, nó có thể nhận TLS record thô hoặc bỏ qua kiểm soát dự kiến. **Thứ tự handler là một phần của mô hình đe dọa**, không chỉ lựa chọn tổ chức code.

## 5. Framing: chỉ tin một message sau khi đã xác định ranh giới hợp lệ

TCP là **luồng byte**, không phải luồng message. Một lần `channelRead` có thể chứa nửa frame, nhiều frame, hoặc phần cuối frame trước cộng đầu frame sau. Không được giả định “mỗi `ByteBuf` nhận được là một JSON request”.

Ví dụ giao thức có 4 byte đầu là length không dấu ở thứ tự network byte order, tiếp theo là payload:

```text
+----------------------+---------------------------+
| Length: 4 bytes      | Payload: length bytes     |
+----------------------+---------------------------+
  00 00 00 04            50 49 4e 47  ("PING")
```

Rủi ro:

1. **Length quá lớn:** parser tạo buffer theo giá trị do attacker chọn.
2. **Length âm/tràn số:** cast hoặc cộng length không an toàn, tạo kích thước sai.
3. **Truncated frame:** attacker tuyên bố có body nhưng không gửi đủ.
4. **Frame chồng lấn/đồng bộ sai:** parser tự viết có thể đọc sai phần body hoặc tái sử dụng bytes.
5. **Nhiều frame cực nhỏ:** overhead xử lý mỗi message lớn hơn lượng byte gửi.

Để xử lý trường hợp cơ bản, sử dụng decoder có giới hạn frame:

```java
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

// Header length: 4 bytes, big-endian; giữ payload, bỏ 4 byte header.
// maxFrameLength bao gồm cả phần header length (4 bytes).
LengthFieldBasedFrameDecoder frameDecoder =
        new LengthFieldBasedFrameDecoder(
                16 * 1024, // maxFrameLength: 16 KiB gồm 4 byte header
                0,         // lengthFieldOffset
                4,         // lengthFieldLength
                0,         // lengthAdjustment
                4,         // initialBytesToStrip
                true);     // failFast với frame vượt ngưỡng
```

Với cấu hình này, payload hữu hiệu tối đa là khoảng **16 KiB trừ 4 byte header**. Tham số `failFast=true` khiến decoder báo lỗi oversized sớm khi nhận diện được kích thước vượt giới hạn thay vì chờ đủ toàn bộ payload.

**Không lấy giới hạn trên từ trường client cung cấp.** Giới hạn phải được cấu hình phía server theo từng loại protocol và nhu cầu thực tế. Dù decoder sớm phát hiện frame dài quá mức, server vẫn cần chính sách đóng Channel sau lỗi thay vì cố giữ vô hạn luồng dữ liệu độc hại.

### 5.1. Max frame length không đủ để chống slowloris

Attacker vẫn có thể gửi header khai báo 100 bytes rồi gửi mỗi vài giây một byte, giữ Channel lâu trong trạng thái frame chưa hoàn chỉnh. Một `ReadTimeoutHandler` chỉ theo dõi khoảng **không có dữ liệu đọc**, nên kẻ tấn công “nhỏ giọt” byte có thể né idle timeout.

Kết hợp thêm:

- **Deadline tuyệt đối cho frame**: từ byte đầu tiên của frame tới khi frame hoàn tất, tối đa khoảng thời gian chính sách.
- **Tốc độ tối thiểu hợp lý** sau thời gian khởi động, có ngoại lệ cho mạng chậm hợp lệ.
- **Giới hạn số connection chưa hoàn tất handshake/frame**, quota theo nguồn và toàn node.
- **Rate limit message**, đặc biệt với frame rỗng hoặc rất nhỏ.

Việc đo deadline tuyệt đối có thể cần một decoder tùy biến hoặc handler theo dõi trạng thái lắp frame; không nên tuyên bố `IdleStateHandler` tự giải quyết mọi loại slowloris.

## 6. Sau framing vẫn còn nguy cơ từ nội dung payload

Một message vừa đúng kích thước chưa có nghĩa parse an toàn:

| Dạng dữ liệu | Cách tấn công | Kiểm soát |
| --- | --- | --- |
| UTF-8 | Byte sequence lỗi, overlong encoding, Unicode lạ làm hai phía so sánh khác nhau | Charset decoder báo lỗi, canonicalization được định nghĩa trong protocol |
| JSON | Nesting rất sâu, nhiều field, string lớn, số quá lớn, duplicate keys | Max depth/field count/string length, strict parser, chính sách duplicate key |
| Protobuf/CBOR | Field lặp, nested message sâu, varint sai, unknown fields quá nhiều | Size/depth/recursion limits, versioned schema, strict error handling |
| Compressed data | Dữ liệu nén nhỏ phình hàng trăm MB khi giải nén | Giới hạn cả compressed bytes lẫn decompressed bytes và CPU |
| HTTP | Header lớn, transfer encoding mơ hồ, request pipelining bất thường | Header/body limits, proxy/backend đồng nhất parser; không chấp nhận framing mâu thuẫn |
| WebSocket | Frame/message quá lớn, fragmentation vô hạn, control frame sai quy tắc | Frame/message aggregate cap, UTF-8 validation, giới hạn fragment/time |
| Binary file upload | File giả định dạng, metadata sai, nội dung không tương ứng | Streaming giới hạn, kiểm tra định dạng thật, tránh lưu toàn bộ vào RAM |

### 6.1. Validate sớm nhưng theo nhiều tầng

Thứ tự kiểm soát thường hợp lý:

```text
max wire size
  -> frame syntax & length
  -> decompression output cap (nếu có)
  -> character encoding / schema validation
  -> authentication & session state
  -> authorization theo command/object
  -> nghiệp vụ / backend admission
```

Nếu ứng dụng bắt buộc xác thực trước khi dùng CPU parse payload lớn, hãy thiết kế một **protocol authentication gate** chỉ chấp nhận những message xác thực nhỏ và có giới hạn riêng; không cho request dữ liệu lớn đi vào parser nghiệp vụ trước khi authn hoàn thành.

### 6.2. Giới hạn nén phải áp dụng sau giải nén

Giả sử 5 KiB dữ liệu nén giải ra 50 MiB. Giới hạn frame nén 16 KiB vẫn không bảo vệ được bộ nhớ sau giải nén. Cần đặt **max decompressed bytes** ngay trong quá trình streaming giải nén, không giải toàn bộ rồi mới kiểm tra size.

Với WebSocket per-message compression, kiểm soát negotiation và hành vi của `WebSocketFrameAggregator`/compression handler. Nếu hệ thống không cần nén, tắt extension có thể làm bề mặt tấn công và chi phí CPU nhỏ hơn.

## 7. TLS, xác thực và định danh ở biên

TLS bảo vệ tính bí mật/toàn vẹn khi cấu hình phù hợp, nhưng không thay mọi kiểm soát tầng ứng dụng.

### 7.1. Server authentication không phải client authentication

Khi client xác minh certificate server và hostname, client có cơ sở tin đang trao đổi với endpoint đúng. Tuy nhiên, **server chưa biết người gửi là ai**, trừ khi dùng mTLS hoặc cơ chế xác thực ứng dụng như token/session.

Với mTLS, server còn phải kiểm tra chứng chỉ client theo trust policy. Dù vậy, client đã xác thực vẫn có thể gửi frame quá lớn, command trái quyền hoặc request vượt quota.

### 7.2. Kịch bản giả mạo qua proxy

Một lỗi phổ biến là tin mọi giá trị `X-Forwarded-For` hoặc `Forwarded` do request cung cấp để cấp quota/IP allowlist. Nếu endpoint trực tiếp nhận Internet, attacker có thể tự đặt header giả địa chỉ của một người dùng hợp lệ.

Chỉ tin metadata proxy khi:

1. Kết nối đến từ proxy đã được kiểm soát bằng mạng, TLS/mTLS hoặc chính sách hạ tầng phù hợp.
2. Proxy **loại bỏ hoặc ghi đè** header do client ngoài cung cấp trước khi thêm giá trị đáng tin.
3. Ứng dụng chỉ sử dụng các hop trong danh sách proxy được tin cậy; không tự lấy phần tử đầu tiên rồi coi là danh tính.

Nếu dùng PROXY protocol ở tầng TCP, chỉ kích hoạt trên listener có trust boundary thích hợp. Không để Internet client tự gửi PROXY header và được công nhận địa chỉ tùy ý.

### 7.3. WebSocket và Origin

Trình duyệt gửi `Origin` trong WebSocket handshake. Với ứng dụng sử dụng cookie/session, server nên kiểm tra Origin cho phép để giảm nguy cơ **Cross-Site WebSocket Hijacking**. Nhưng Origin có thể được giả bởi client không phải trình duyệt, nên **Origin không phải authentication**. Cần kiểm tra token/session và quyền truy cập mỗi command, và áp dụng giới hạn handshake, frame, message.

Với WebSocket trên HTTP, còn phải kiểm soát đường URL upgrade, header size, subprotocol được chọn và những extension được phép; không nhận tùy tiện một subprotocol mà ứng dụng không hiểu.

## 8. Mô hình tấn công từ chối dịch vụ theo tài nguyên

### 8.1. TCP, file descriptor và TLS handshake

Nhiều kết nối mới có thể tiêu thụ:

- File descriptor, kernel socket buffer và trạng thái per-Channel.
- TLS handshake CPU và trạng thái `SSLEngine`/native SSL engine.
- Timer handshake/read/idle; việc lên lịch và hủy nhiều task cũng có chi phí.

Nên giới hạn số Channel và handshake đang xử lý; ở tầng phù hợp có thể thêm rate limit theo IP/subnet hoặc token bucket toàn node. NAT có thể gom nhiều người dùng hợp lệ vào một IP, vì vậy giới hạn per-IP cứng cần cân nhắc nguy cơ false positive.

### 8.2. Parsing CPU và message flood

Một attacker có thể gửi rất nhiều frame đúng cấu trúc nhưng mỗi frame làm ứng dụng chạy JSON parser, regex phức tạp hoặc truy cập database. Ngay cả khi frame nhỏ, số lượt xử lý vẫn có thể làm CPU bão hòa.

Biện pháp:

- Giới hạn **message rate** và **CPU budget** theo connection/identity.
- Tránh regex không có giới hạn có thể gây catastrophic backtracking.
- Phân loại command và đặt concurrency cap cho nghiệp vụ nặng.
- Không gọi blocking I/O trên `EventLoop`; chuyển sang executor hữu hạn với admission trước khi submit.
- Với request cần nhiều bước, có deadline tổng thể và quota bộ nhớ cho state đang chờ.

### 8.3. Outbound amplification và slow receivers

Một request 20 bytes có thể kích hoạt response hàng MB hoặc fan-out đến nhiều client. Nếu server giữ outbound data vô hạn cho client đọc chậm, attacker có thể gây memory pressure bằng cách **không nhận** response.

Áp dụng giới hạn response bytes, page size, per-session in-flight, `WriteBufferWaterMark` và `Channel.isWritable()`. Khi Channel unwritable, dừng producer, coalesce dữ liệu có thể thay thế, từ chối hoặc đóng phiên theo chính sách. **Watermark không phải hard cap**: ứng dụng vẫn có thể gọi `write()` và làm pending bytes tăng, nên phải có bounded queue/admission.

### 8.4. Connection storm không chỉ do attacker

Một đợt reconnect đồng thời sau outage cũng có thể gây tải giống DoS. Threat model cần xem **lỗi vận hành và tải bất thường không ác ý** là đầu vào gây hại: exponential backoff có jitter ở client, admission ở server và rate limit TLS/auth/replay vẫn quan trọng.

## 9. Xây dựng pipeline TCP/TLS có guard sớm

Ví dụ sau dùng Netty 4.1, giả định ứng dụng sử dụng giao thức TCP length-prefixed đã nêu:

```text
00 00 00 04 50 49 4e 47
|--len---| |---PING---|
```

Server cho phép đúng một command demo là `PING`, trả `PONG`; các command khác bị đóng kết nối. Đây là ví dụ **kiểm soát parsing** chứ không phải giao thức authentication/business production.

### 9.1. Handler nhận payload đã được đóng khung

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.nio.charset.StandardCharsets;

public final class StrictPingHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf frame) {
        // LengthFieldBasedFrameDecoder đã bảo đảm frame <= configured max.
        // Vẫn phải kiểm tra message grammar ở tầng ứng dụng.
        int i = frame.readerIndex();
        if (frame.readableBytes() != 4
                || frame.getByte(i) != 'P'
                || frame.getByte(i + 1) != 'I'
                || frame.getByte(i + 2) != 'N'
                || frame.getByte(i + 3) != 'G') {
            ctx.close();
            return;
        }

        // Response dùng cùng format: length 4 bytes + ASCII payload.
        ByteBuf response = ctx.alloc().buffer(8);
        response.writeInt(4);
        response.writeCharSequence("PONG", StandardCharsets.US_ASCII);

        // Outbound pipeline sở hữu response sau writeAndFlush.
        ctx.writeAndFlush(response)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        // Ghi nhóm lỗi vào metric/log đã lọc ở lớp giám sát.
        // Không gửi stack trace, chi tiết certificate hoặc parser nội bộ.
        ctx.close();
    }
}
```

`SimpleChannelInboundHandler<ByteBuf>` mặc định **auto-release** inbound `ByteBuf` sau khi `channelRead0` hoàn tất. Mã trên chỉ đọc bytes trong callback; không lưu hoặc chuyển buffer inbound sang worker nên không cần `retain()`.

Nếu chuyển chính buffer sang task bất đồng bộ, phải chuyển giao ownership đúng: `retain()` trước khi callback return, `release()` trong mọi đường complete/error/cancel mà task còn sở hữu. Nếu đã giao buffer/frame vào `ctx.write(...)`, phía caller không được release cùng reference một lần nữa.

### 9.2. ChannelInitializer đặt các lớp theo đúng thứ tự

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslHandler;

public final class SecureTcpInitializer
        extends ChannelInitializer<SocketChannel> {

    private final SslContext tlsContext;

    public SecureTcpInitializer(SslContext tlsContext) {
        this.tlsContext = tlsContext;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        // SslContext tạo một lần khi khởi động; SslHandler mới cho mỗi Channel.
        SslHandler ssl = tlsContext.newHandler(ch.alloc());
        ssl.setHandshakeTimeoutMillis(8_000);

        ch.pipeline()
                .addLast("tls", ssl)
                .addLast("frame", new LengthFieldBasedFrameDecoder(
                        16 * 1024, 0, 4, 0, 4, true))
                .addLast("ping", new StrictPingHandler());
    }
}
```

Giả định `tlsContext` phía server đã được cấu hình certificate/private key phù hợp và client được yêu cầu xác minh certificate server. Các giá trị timeout/16 KiB chỉ là mẫu. Ở hệ thống thật, **thêm** authentication gate, per-channel rate limiter, authorization, business admission và error classification trước khi chấp nhận command nhạy cảm.

Nếu cổng là plaintext TCP do yêu cầu kiến trúc, không tự đặt `SslHandler` vào pipeline đó; nhưng phải ghi rõ mối đe dọa nghe lén/chỉnh sửa lưu lượng và cơ chế bảo vệ thay thế phù hợp. Không triển khai một listener “tự đoán” TLS/plaintext theo vài byte đầu nếu giao thức và trust boundary không cho phép, vì dễ tạo đường downgrade hoặc parser ambiguity.

## 10. Đặt admission và quota trước business handler

Một pipeline chỉ có TLS + frame decoder vẫn dễ bị flood bằng vô số `PING` đúng cú pháp. Trước business handler phải có cơ chế **giới hạn chi phí theo nguồn**.

### 10.1. Ví dụ token bucket per-Channel trên EventLoop

Mẫu dưới đây cho phép burst tối đa 20 message, sau đó bổ sung 10 token/giây. Token bucket dùng đồng hồ đơn điệu; trạng thái thuộc một Channel và không được chia sẻ handler instance giữa nhiều Channel.

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

public final class PerChannelRateGuard
        extends ChannelInboundHandlerAdapter {

    private static final double CAPACITY = 20.0;
    private static final double TOKENS_PER_SECOND = 10.0;
    private double tokens = CAPACITY;
    private long lastNanos = System.nanoTime();

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg)
            throws Exception {
        long now = System.nanoTime();
        long elapsed = Math.max(0L, now - lastNanos);
        lastNanos = now;

        tokens = Math.min(
                CAPACITY,
                tokens + elapsed / 1_000_000_000.0 * TOKENS_PER_SECOND);

        if (tokens < 1.0) {
            // Đây là chính sách drop + close, không chuyển msg xuống handler.
            io.netty.util.ReferenceCountUtil.release(msg);
            ctx.close();
            return;
        }
        tokens -= 1.0;
        ctx.fireChannelRead(msg); // Chuyển ownership cho handler tiếp theo.
    }
}
```

Khi `PerChannelRateGuard` tự chặn một message và không gọi `ctx.fireChannelRead(msg)`, nó **phải release** nếu message là reference-counted. Khi chuyển xuống pipeline, nó không được release lại. Đây là lỗi hay gặp khi viết security handler.

Một token bucket theo Channel **không ngăn** attacker tạo hàng nghìn Channel; cần quota/connection budget theo IP, identity, tenant và toàn node ở những tầng phù hợp. Trước khi xác thực, chỉ có thông tin nguồn mạng tương đối ít đáng tin; sau authn mới áp dụng quota mạnh hơn theo danh tính.

### 10.2. Điểm chèn vào pipeline

```java
ch.pipeline()
        .addLast("tls", tlsContext.newHandler(ch.alloc()))
        .addLast("frame", new LengthFieldBasedFrameDecoder(
                16 * 1024, 0, 4, 0, 4, true))
        .addLast("rate", new PerChannelRateGuard())
        .addLast("protocol", new StrictPingHandler());
```

Ví dụ chưa có authentication vì giao thức PING public. Với giao thức nghiệp vụ, `rate` chỉ bảo vệ mức tối thiểu trước auth; một authentication/authorization handler phải đứng trước handler thao tác dữ liệu. Nếu nghiệp vụ cần CPU parser lớn, có thể kiểm soát byte và quota ngay từ nơi chuyển bytes sang message để tránh làm quá nhiều việc trước khi đếm token.

## 11. Đảm bảo giới hạn thời gian và trạng thái kết nối

Đối tượng của mô hình đe dọa không chỉ là bytes mà còn là **thời gian attacker buộc server giữ trạng thái**.

| Giai đoạn | Deadline/giới hạn đề xuất về nguyên tắc |
| --- | --- |
| TCP accepted nhưng chưa TLS hoàn tất | Handshake timeout và quota handshake đang diễn ra |
| Frame đang được lắp | Deadline tuyệt đối/throughput tối thiểu cho frame, max frame size |
| Chưa authentication | Chỉ cho phép command xác thực, max attempts, timeout pre-auth |
| Authentication in-flight | Concurrency cap, backend timeout, không block EventLoop |
| Đã authenticated | Message rate, per-command authorization, per-session in-flight |
| Business request đang xử lý | Worker queue bounded, deadline, cancellation rõ ràng |
| Gửi response | Max bytes, `isWritable()`, outbound queue bounded, close khi quá hạn |
| Ngắt kết nối | Hủy timers, giải phóng session state và reference-counted buffers |

Ví dụ `IdleStateHandler`:

```java
import io.netty.handler.timeout.IdleStateHandler;
import java.util.concurrent.TimeUnit;

// Ví dụ minh họa: đọc idle 15 giây khi đã bước vào giai đoạn phù hợp.
ch.pipeline().addLast("idle",
        new IdleStateHandler(15, 0, 0, TimeUnit.SECONDS));
```

Event `IdleStateEvent` chỉ phản ánh khoảng không có read/write; không chứng minh peer đã chết, và **không tự đóng Channel**. Ứng dụng phải quyết định xử lý event, đồng thời có absolute deadline với trường hợp slowloris nhỏ giọt byte.

Một timeout hợp lệ còn có thể bị trễ khi `EventLoop` bị blocking. Vì vậy kiểm tra event-loop lag và tránh thao tác I/O đồng bộ trong handler là một phần của kiểm soát rủi ro.

## 12. Phản hồi lỗi an toàn ở các tầng

Không phải lúc nào server cũng có thể trả một response phong phú:

| Giai đoạn lỗi | Phản ứng an toàn thường dùng |
| --- | --- |
| TCP listener quota hết | Đóng/từ chối kết nối, để client retry theo backoff |
| TLS handshake thất bại | Để TLS engine xử lý alert khi có thể, đóng Channel; **không cố gửi HTTP JSON** |
| Header/frame không hợp lệ | Từ chối/đóng theo protocol; tránh tiếp tục parse trên state hỏng |
| Chưa xác thực gửi business command | Trả lỗi nhỏ có giới hạn hoặc đóng; tránh tiết lộ cấu trúc nội bộ |
| Authenticated nhưng không đủ quyền | Trả lỗi quyền ổn định, audit sự kiện cần thiết |
| Request vượt quota | Từ chối sớm, trả mã overload có backoff nếu protocol hỗ trợ |
| Outbound bị nghẽn | Không xếp thêm response lỗi vô hạn; có thể đóng theo deadline |

**Log:** đừng ghi raw payload tùy ý, credentials, private key hay stack trace trong response công khai. Dữ liệu do attacker kiểm soát có thể chứa xuống dòng, ký tự điều khiển hoặc trường lớn gây **log injection** và làm đầy ổ đĩa. Log ở dạng có cấu trúc, escape dữ liệu và giới hạn chiều dài.

**Metric:** ưu tiên nhóm lý do ổn định như `oversized_frame`, `invalid_encoding`, `auth_failed`, `rate_limited`, `handshake_failed`. Không đưa nguyên message, IP tùy ý hoặc user ID vào nhãn metric có cardinality quá cao.

## 13. Threat modeling khác biệt cho TCP, WebSocket và UDP

### 13.1. TCP thuần

- Có thứ tự byte, nhưng không có ranh giới message; framing tự viết phải xử lý fragment/coalescing.
- Không bảo mật nội dung khi không có TLS hoặc lớp bảo vệ tương đương phù hợp.
- Attackers có thể mở nhiều connection, giữ frame dở dang và tạo backlog outbound.
- Quota connection, frame deadline và buffering policy là thiết yếu.

### 13.2. HTTP/HTTPS và WebSocket

- Kiểm tra kích thước request line, header/body, path, content length và transfer encoding.
- Khi có reverse proxy, kiểm tra cấu hình parser nhất quán để hạn chế **request smuggling** từ các diễn giải HTTP framing khác nhau.
- Đối với WSS, quy trình TCP → TLS → HTTP Upgrade → WebSocket phải có deadline riêng; không bắt đầu message nghiệp vụ trước khi upgrade thành công.
- Bắt buộc tôn trọng WebSocket frame/message limits, fragmentation, UTF-8 text validity, Ping/Pong/Close control frames và chính sách Origin với browser cookie authentication.
- Compression và extension làm tăng bề mặt tấn công; chỉ cho phép những lựa chọn ứng dụng thật sự hỗ trợ.

Một request WebSocket hợp lệ vẫn cần app authentication và authorization cho từng loại message. Origin header không chứng minh danh tính.

### 13.3. UDP và datagram

UDP không bảo đảm thứ tự, không bảo đảm nhận, và địa chỉ nguồn có thể bị giả mạo trong nhiều môi trường. Attacker có thể lợi dụng service trả response lớn cho datagram nhỏ để gây **reflection/amplification** sang địa chỉ nạn nhân.

Biện pháp:

- Giới hạn datagram/message size, message rate và chi phí xử lý; không cấp phát tùy tiện theo field của datagram.
- Không gửi response lớn tới nguồn chưa được xác minh theo cơ chế protocol phù hợp; cân nhắc challenge/cookie có xác thực và chống replay.
- Giới hạn tỷ lệ bytes trả về so với bytes nhận trong giai đoạn trước xác minh.
- Với dữ liệu nhạy cảm, cần giao thức bảo mật/xác thực thích hợp cho UDP; không lấy “đến từ IP X” làm xác nhận danh tính.
- Nếu ứng dụng cần thứ tự hoặc delivery guarantee, tự thiết kế sequence, ACK/retry/budget; không tự suy ra từ UDP.

## 14. Đưa threat model thành yêu cầu kiểm thử

Một threat model chỉ có giá trị nếu mỗi mối đe dọa quan trọng có ít nhất một **test case** hoặc bằng chứng kiểm soát.

### 14.1. Kiểm thử framing bằng EmbeddedChannel

Đoạn code sau kiểm tra message `PING` được gửi thành hai đoạn TCP khác nhau. `EmbeddedChannel` mô phỏng việc data được chia nhỏ mà không cần mở socket thật:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ProtocolBoundaryTest {

    private static EmbeddedChannel newChannel() {
        return new EmbeddedChannel(
                new LengthFieldBasedFrameDecoder(
                        64, 0, 4, 0, 4, true),
                new StrictPingHandler());
    }

    @Test
    void splitFrameBecomesExactlyOneMessage() {
        EmbeddedChannel ch = newChannel();

        ByteBuf first = Unpooled.buffer();
        first.writeInt(4);
        first.writeByte('P');
        ch.writeInbound(first);
        assertNull(ch.readOutbound());

        ByteBuf second = Unpooled.wrappedBuffer(
                new byte[] {'I', 'N', 'G'});
        ch.writeInbound(second);

        ByteBuf response = ch.readOutbound();
        assertNotNull(response);
        assertEquals(4, response.readInt());
        assertEquals("PONG",
                response.toString(java.nio.charset.StandardCharsets.US_ASCII));

        response.release(); // Test sở hữu outbound buffer đã lấy ra.
        ch.finishAndReleaseAll();
    }

    @Test
    void malformedCommandIsRejectedAndChannelClosed() {
        EmbeddedChannel ch = newChannel();
        ByteBuf invalid = Unpooled.buffer();
        invalid.writeInt(4);
        invalid.writeBytes(new byte[] {'E', 'V', 'I', 'L'});

        ch.writeInbound(invalid);
        assertFalse(ch.isActive());
        ch.finishAndReleaseAll();
    }
}
```

Unit test chứng minh decoder không phụ thuộc một lần đọc = một message, validator không chấp nhận command khác và các buffer đã đọc được giải phóng. Nó **không** kiểm tra TLS, TCP congestion, broker, slowloris thực hoặc giới hạn toàn node.

### 14.2. Oversized frame

Với decoder `maxFrameLength = 64`, một header khai báo 1.000 bytes phải bị từ chối thay vì được cấp phát vô hạn:

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class OversizedFrameTest {
    @Test
    void oversizedLengthClosesChannel() {
        EmbeddedChannel ch = new EmbeddedChannel(
                new LengthFieldBasedFrameDecoder(
                        64, 0, 4, 0, 4, true),
                new ChannelInboundHandlerAdapter() {
                    @Override
                    public void exceptionCaught(
                            ChannelHandlerContext ctx, Throwable cause) {
                        ctx.close();
                    }
                });

        ch.writeInbound(Unpooled.buffer(4).writeInt(1_000));
        assertFalse(ch.isActive());
        ch.finishAndReleaseAll();
    }
}
```

Test này cần được điều chỉnh nếu pipeline có handler xử lý exception khác. Mục tiêu bất biến là oversized input bị phát hiện sớm, Channel không tiếp tục xử lý nghiệp vụ và không còn buffer do ứng dụng giữ.

### 14.3. Ma trận kiểm thử đe dọa

| Mối đe dọa | Cách tạo trong test | Kết quả mong đợi |
| --- | --- | --- |
| Length vượt max | Header length rất lớn | Từ chối sớm, không cấp phát theo declared length |
| Length âm/tràn | Dùng bit pattern biên như `0xFFFFFFFF` | Bị từ chối, không overflow/cấp phát sai |
| Frame chưa hoàn chỉnh | Gửi header và vài byte, sau đó im lặng | Deadline/cleanup khi hết thời gian |
| Slowloris nhỏ giọt | Gửi từng byte trước idle timeout | Absolute frame deadline hoặc throughput policy kích hoạt |
| Nhiều frame nhỏ | Burst hàng nghìn PING | Rate limit/CPU budget hoạt động |
| Fragmented TCP | Chia payload ở mọi vị trí | Chỉ phát message khi đủ frame |
| Nhiều frame cùng một read | Nối hai frame hợp lệ | Decoder phát đúng hai message |
| Payload encoding lỗi | UTF-8 không hợp lệ | Schema/encoding guard từ chối |
| JSON nesting sâu | Tạo object lồng nhiều mức | Parser dừng ở max depth |
| Compression bomb | Payload nén nhỏ nhưng giải nén lớn | Dừng giải nén ở output cap |
| Request trước auth | Gửi command nghiệp vụ trước login | Không gọi business handler/downstream |
| Token đúng nhưng thiếu quyền | Gửi command có quyền cao | Từ chối theo authorization |
| Proxy header giả | Client tự gửi X-Forwarded-For | Không thay đổi danh tính tin cậy |
| WebSocket Origin trái policy | Upgrade từ origin không cho phép | Handshake bị từ chối theo chính sách |
| Client chậm đọc response | Tạm ngừng đọc TCP | Outbound bounded, bảo vệ EventLoop/memory |
| Nhiều connection cùng mở | Load test từ nhiều IP/tenant | Connection/admission cap hoạt động |
| Disconnect giữa async task | Đóng Channel khi worker đang chạy | Cleanup permit/timer/ByteBuf đúng một lần |
| UDP spoof/reflection | Datagrams với nguồn giả lập trong môi trường test | Không khuếch đại response chưa xác minh |

### 14.4. Fuzzing và property-based testing

Với binary protocol tự thiết kế, hãy fuzz các trường độ dài, flags, thứ tự frame, byte sai, số lượng fragment và thời gian giữa các fragment. Các **thuộc tính** nên kiểm tra:

1. Không một input tùy ý nào làm ứng dụng vượt giới hạn định nghĩa cho frame.
2. Parser không vào vòng lặp vô hạn hoặc giữ CPU quá lâu cho một frame.
3. Khi input bị từ chối, không xảy ra side effect nghiệp vụ.
4. Không có double release, use-after-release hoặc memory leak của `ByteBuf`.
5. Sau khi xử lý message hợp lệ và đủ authentication/authorization, output đúng schema.
6. Những lỗi parse không làm hỏng trạng thái của các Channel khác dùng chung `EventLoop`.

Kết hợp unit test với integration test qua TCP/TLS thật và quan sát latency/resource usage. `EmbeddedChannel` rất hữu ích nhưng không thay thế kiểm thử socket, handshake, proxy parser differences hoặc kernel backpressure.

## 15. Từ sơ đồ đe dọa đến chính sách production

Giới hạn mẫu cho một dịch vụ TCP riêng (chỉ là **giả định để thực hành**, không phải cấu hình chuẩn):

| Kiểm soát | Ví dụ ban đầu | Điểm cần đo/điều chỉnh |
| --- | --- | --- |
| Max wire frame | 16 KiB | Phân bố message size và overhead framing |
| Max decompressed message | 64 KiB | Compression ratio, CPU và bộ nhớ |
| TLS handshake timeout | 8 giây | RTT, event-loop lag, loại client |
| Max in-flight pre-auth | 1 request/channel | Load auth, số client hợp lệ |
| Message rate sau auth | 10 msg/s, burst 20 | Tần suất hợp lệ, cost/command |
| Business in-flight/channel | 4 | Latency, memory và fairness |
| Global backend concurrency | Theo capacity phụ thuộc | p95/p99 backend, reject rate |
| Outbound watermark | Low 32 KiB, High 64 KiB | Slow receivers, queue budgets |
| Frame assembly deadline | Theo payload và mạng mục tiêu | Slowloris vs mạng chậm hợp lệ |
| Total active connections | Theo FD/CPU/direct memory | Load test, node headroom |

Đừng chỉ đặt một giới hạn lớn rồi coi như an toàn. Các giới hạn phải phối hợp để một attacker không chuyển áp lực từ decoder sang worker queue hoặc `ChannelOutboundBuffer`. Nên có quota **per connection, per identity/tenant và toàn node**.

### 15.1. Monitoring cần hỗ trợ điều tra

| Metric | Mục đích |
| --- | --- |
| `active_channels` / `connection_rejected_total` | Quan sát áp lực tạo kết nối |
| `tls_handshake_inflight` và `tls_handshake_failed_total` | Bảo vệ CPU/TLS state |
| `frames_rejected_total{reason}` | Quá dài, encoding lỗi, message sai schema |
| `preauth_attempts_total` | Nhận diện flood trước authentication |
| `rate_limit_rejected_total{scope}` | Theo dõi per-channel, per-identity, global |
| `business_inflight` / `backend_rejected_total` | Downstream admission |
| `channel_unwritable_seconds` / `outbound_pending_bytes` | Phát hiện phản hồi bị giữ lâu |
| `event_loop_lag_seconds` | Phát hiện CPU/blocking ở handler |
| `direct_memory_used_bytes` / leak warnings | Theo dõi bộ nhớ và reference counting |
| `parser_failure_total{stage}` | Biết bước nào từ chối input |

Không biến metric thành một bề mặt DoS mới: giảm cardinality, lấy mẫu các lỗi cực nhiều, giới hạn tốc độ log và tránh đồng bộ ghi đĩa trên EventLoop.

### 15.2. Phân loại ưu tiên rủi ro

Ví dụ chấm thô **khả năng xảy ra (1–5) × tác động (1–5)** để sắp xếp công việc. Điểm số minh họa, không thay đánh giá theo dữ liệu tổ chức:

| Threat ID | Kịch bản | Khả năng | Tác động | Ưu tiên minh họa |
| --- | --- | ---: | ---: | --- |
| NET-IN-01 | Frame length quá lớn gây cạn memory | 4 | 5 | 20 |
| NET-IN-02 | Flood frame nhỏ gây nghẽn EventLoop | 4 | 4 | 16 |
| NET-IN-03 | Client gửi command nghiệp vụ trước auth | 3 | 5 | 15 |
| NET-IN-04 | Header proxy giả làm bypass quota | 3 | 4 | 12 |
| NET-IN-05 | Slowloris giữ frame chưa hoàn chỉnh | 4 | 4 | 16 |
| NET-IN-06 | Slow receiver giữ outbound memory | 4 | 4 | 16 |
| NET-IN-07 | UDP amplification từ datagram giả nguồn | 3 | 5 | 15 |

Sau khi triển khai kiểm soát, đánh giá lại **rủi ro còn lại** và gắn test/metric chứng minh hiệu quả. Mức ưu tiên phải được điều chỉnh khi architecture thay đổi (chẳng hạn thêm proxy, bật compression, tăng kích thước upload, thêm UDP endpoint).

## 16. Bài tập thực hành

**Bài 1 — Vẽ threat model.** Thiết kế sơ đồ luồng dữ liệu cho server WSS nhận JSON chat, sử dụng TLS, authentication service và message broker. Đánh dấu mỗi ranh giới tin cậy; giải thích vì sao TLS handshake thành công chưa cho phép gửi lệnh “ban user”.

**Bài 2 — Framing và memory.** Tạo `LengthFieldBasedFrameDecoder` với max 4 KiB, gửi một header khai báo 100 MiB, một frame hoàn chỉnh 16 bytes và một frame chỉ gửi 2/16 bytes rồi im lặng. Đề xuất test cho từng trường hợp, kể cả deadline tuyệt đối.

**Bài 3 — Backpressure.** Một client gửi 200 request/giây, mỗi request tạo response 50 KiB nhưng client chỉ đọc 10 KiB/giây. Thiết kế quota admission, max response, bounded outbound queue và policy disconnect. Giải thích vì sao `isWritable()` không phải hard cap.

**Bài 4 — ByteBuf lifecycle.** Viết một `ChannelInboundHandlerAdapter` loại bỏ message bị rate limit. Chứng minh phải release message khi drop, và không release khi đã chuyển ownership cho handler sau. Dùng `EmbeddedChannel.finishAndReleaseAll()` và leak detector trong test.

**Bài 5 — Proxy trust.** Cấu hình server đằng sau reverse proxy và client ngoài gửi header `X-Forwarded-For: 127.0.0.1`. Mô tả cách không để attacker bypass allowlist/quota và cách xử lý khi direct backend port bị lộ.

**Bài 6 — Auth + schema.** Thiết kế trạng thái `CONNECTED → TLS_READY → AUTHENTICATED → READY`, chỉ chấp nhận message xác thực tối đa 1 KiB trước AUTHENTICATED, và tất cả business commands phải có quota riêng. Viết các negative test cho command đi sai thứ tự.

**Bài 7 — UDP.** Giả định server UDP nhận 20-byte request rồi trả 20 KiB dữ liệu cho địa chỉ nguồn được khai báo. Phân tích amplification, trình bày cơ chế xác minh nguồn trước response lớn và giới hạn rate/byte.

### Câu hỏi tự đánh giá

1. Tại sao khái niệm “input không đáng tin” vẫn áp dụng với client đã xác thực?
2. Vì sao `LengthFieldBasedFrameDecoder` cần maxFrameLength?
3. Vì sao `ReadTimeoutHandler` đơn thuần không chống được slowloris gửi nhỏ giọt?
4. Vì sao TLS server certificate không tự xác thực người dùng client?
5. Khi một handler drop `ByteBuf` và không forward, ai phải release?
6. Vì sao giới hạn compressed frame size chưa chống được decompression bomb?
7. Vì sao không nên coi `X-Forwarded-For` là IP đáng tin khi không có trust boundary với proxy?
8. Một request nhỏ tạo response lớn và client không đọc thì tài nguyên nào có nguy cơ bị giữ?
9. Tại sao giới hạn per-Channel không đủ chống connection flood từ nhiều Channel?
10. Threat model cần được cập nhật khi thay đổi thành phần nào trong pipeline?

**Gợi ý:** (1) danh tính hợp lệ không biến payload thành hợp lệ và không bảo đảm hành vi tốt; (2) tránh cấp phát/chờ vô hạn theo length do attacker chọn; (3) mỗi byte có thể làm mới idle timer; (4) đó là xác thực phía server, không phải client; (5) handler đang quyết định drop; (6) dữ liệu giải nén có thể lớn hơn nhiều; (7) header có thể bị giả; (8) outbound buffer, kernel send buffer và hàng đợi ứng dụng; (9) nhiều quota riêng cộng lại có thể vượt toàn node; (10) proxy, TLS, decoder, compression, auth, queue hoặc endpoint mới.

## 17. Checklist review trước khi mở cổng dịch vụ

- [ ] Đã xác định đối tượng attacker, entry points, tài sản và ranh giới tin cậy.
- [ ] Có giới hạn kích thước ở **tầng đầu tiên** có thể biết message length; không cấp phát theo length chưa kiểm tra.
- [ ] Có deadline cho handshake, lắp frame, xác thực và tác vụ nghiệp vụ.
- [ ] Parser xử lý fragmentation/coalescing đúng; không tin một read là một message.
- [ ] Có giới hạn nesting/field count/compression output phù hợp format.
- [ ] TLS, SNI và certificate validation đúng; không dùng trust-all cho production.
- [ ] Authentication và authorization được áp dụng trước command có side effect.
- [ ] Header proxy hoặc địa chỉ UDP chỉ được tin theo cơ chế xác minh thích hợp.
- [ ] Có quota connection, message rate, in-flight work, queue bytes và outbound backpressure.
- [ ] Không có blocking I/O, `Semaphore.acquire()` hay `Future.sync()` trong EventLoop.
- [ ] Mỗi đường drop/error/timeout/close đều có quy tắc ownership/release `ByteBuf`.
- [ ] Lỗi public không lộ stack trace, token hay private key; log được giới hạn và lọc.
- [ ] Có unit test decoder với input độc hại, fuzz/property tests và integration test thực.
- [ ] Rủi ro còn lại, chủ sở hữu kiểm soát và metric giám sát đã được ghi nhận.

## 18. Kết luận

Mô hình đe dọa tại biên nhận dữ liệu mạng không phải một bảng “payload xấu” đơn lẻ, mà là quá trình nhận diện **dữ liệu chưa tin cậy đi qua những chuyển đổi và quyết định tin cậy nào** trước khi tới nghiệp vụ. Với Netty, những điểm chuyển đổi đó đặc biệt rõ ở `ChannelPipeline`: TCP/UDP socket, TLS, framing, decoding, validation, authentication, authorization và outbound.

Một thiết kế vững chắc áp dụng **giới hạn sớm và nhiều lớp**: kích thước frame, thời gian lắp message, chi phí parse, rate/concurrency, quyền truy cập và bộ nhớ pending. Đồng thời giữ `EventLoop` không bị chặn, quản lý `ByteBuf` đúng ownership, không tin header proxy/Origin thay cho danh tính, và không để response của client chậm tích tụ vô hạn.

Threat model chỉ hoàn thành khi các rủi ro được chuyển thành **kiểm soát có thể kiểm thử, metric có thể quan sát và quy trình cập nhật khi kiến trúc thay đổi**. Đây là nền tảng để triển khai TCP, HTTP/WebSocket và UDP bằng Netty an toàn trong điều kiện mạng công khai.

### Tài liệu tham khảo

- [Netty 4.1 API — ChannelPipeline](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html).
- [Netty 4.1 API — ByteToMessageDecoder](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html).
- [Netty 4.1 API — LengthFieldBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html).
- [Netty 4.1 API — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html).
- [Netty 4.1 API — ReferenceCountUtil](https://netty.io/4.1/api/io/netty/util/ReferenceCountUtil.html).
- [Netty 4.1 API — SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html).
- [Netty 4.1 API — IdleStateHandler](https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateHandler.html).
- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html).
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html).
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446).
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455).
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112).
- [OWASP Cheat Sheet — Input Validation](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html).
- [OWASP Cheat Sheet — Denial of Service](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html).
- [OWASP Cheat Sheet — WebSocket Security](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html).
