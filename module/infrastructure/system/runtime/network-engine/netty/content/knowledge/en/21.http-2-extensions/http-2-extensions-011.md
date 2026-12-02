# Kiểm tra mô-đun, transport và mức hỗ trợ trước khi thêm giao thức mở rộng

Trong chương **HTTP/2 và mở rộng** của mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**, việc thêm một protocol như HTTP/2, h2c, WebSocket over HTTP/2, gRPC hay HTTP/3 không chỉ là đặt tên một handler mới trong `ChannelPipeline`. Mỗi tính năng cần có **module và phiên bản phù hợp**, loại **transport** đúng, cơ chế **thương lượng giao thức**, codec có khả năng xử lý wire format thực tế và mức trưởng thành đủ để vận hành dưới tải.

Đề bài của bài học là **“Kiểm tra mô-đun, transport và mức hỗ trợ trước khi thêm giao thức mở rộng”**. Trọng tâm không phải tự triển khai toàn bộ HTTP/2/HTTP/3, mà là một **quy trình xác minh năng lực** trước khi bật tính năng, tránh các tình huống: class biên dịch được nhưng runtime thiếu native library; TLS kết nối được nhưng không thương lượng `h2`; có HTTP/2 frame codec nhưng chưa có stream/multiplex flow control; hoặc dùng incubator HTTP/3 mà tưởng đã được bảo đảm giống HTTP/2.

Phạm vi dịch vụ **RUNTIME_NETWORK_ENGINE_NETTY** bao gồm client/server mạng bất đồng bộ, `EventLoop`, `Channel`, pipeline, codec, TCP/UDP transports, `ByteBuf`, reference counting, backpressure, TLS và kiểm thử `EmbeddedChannel`. Vì vậy bài kết hợp cả góc nhìn **dependency**, **runtime**, **security**, **quản lý tài nguyên** và **interoperability**. Ví dụ dùng **Java 11+ và Netty 4.1.x**; mọi phiên bản triển khai cụ thể phải được chọn và kiểm thử theo môi trường dự án.

> **Quy tắc cốt lõi:** Có class trong classpath **không đồng nghĩa** transport/ALPN đã hoạt động; một kết nối thương lượng được `h2` **không đồng nghĩa** ứng dụng đã triển khai đầy đủ stream flow control, limits, graceful shutdown và extensions; chạy được trong `EmbeddedChannel` **không chứng minh** tính tương thích qua TLS, proxy và mạng thật.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Liệt kê những yếu tố phải kiểm tra trước khi thêm giao thức bên cạnh HTTP/1.1 vào Netty.
2. Phân biệt HTTP/2 qua TLS (`h2`), HTTP/2 cleartext (`h2c`) và HTTP/3 qua QUIC.
3. Xác định vai trò của `netty-codec-http2`, `netty-codec-http`, `netty-handler`, `netty-transport` và các module native.
4. Hiểu vì sao **phiên bản API**, **dependency resolution** và **native runtime artifact** phải được kiểm tra riêng.
5. Phân biệt NIO, Epoll, KQueue với TLS provider và protocol codec: chúng thuộc những trục năng lực khác nhau.
6. Dùng `ApplicationProtocolNegotiationHandler`, ALPN và `Http2FrameCodec`/`Http2MultiplexHandler` trong pipeline có nhánh HTTP/1.1.
7. Chỉ ra khi nào h2c prior knowledge, h2c HTTP/1.1 Upgrade, RFC 8441 extended CONNECT và QUIC cần bước kiểm chứng riêng.
8. Phân loại một tính năng là thiếu module, chỉ thử nghiệm, hỗ trợ có điều kiện hoặc đủ điều kiện production theo bằng chứng.
9. Thiết kế preflight fail-fast, fallback rõ ràng và các bài kiểm thử phù hợp với từng giao thức.
10. Nhận diện các giới hạn flow control, concurrent streams, HPACK memory, TLS, `ByteBuf` ownership và rủi ro downgrade khi rollout.

## 2. Trước hết, xác định chính xác giao thức muốn thêm

Cụm từ “thêm HTTP/2” chưa đủ để chọn pipeline. Phải nêu rõ **phía client/server**, **network scheme**, **cách negotiation**, **wire format**, **tính năng mở rộng** và **hành vi fallback**.

| Trường hợp | Transport nền | Cách bắt đầu giao thức | Cần gì ngoài HTTP/1.1? |
| --- | --- | --- | --- |
| HTTP/1.1 plaintext | TCP | HTTP/1.1 start-line | `HttpServerCodec` hoặc `HttpClientCodec` |
| HTTPS HTTP/1.1 | TCP + TLS | TLS và HTTP/1.1 | `SslHandler` + HTTP/1.1 codec |
| HTTPS HTTP/2 (`h2`) | TCP + TLS | ALPN chọn `h2` | HTTP/2 codec, TLS ALPN, stream handler |
| Cleartext HTTP/2 prior knowledge | TCP plaintext | Client gửi connection preface HTTP/2 ngay | HTTP/2 decoder/encoder từ byte đầu |
| HTTP/1.1 Upgrade sang h2c | TCP plaintext | HTTP/1.1 Upgrade rồi chuyển sang HTTP/2 | Upgrade negotiation + HTTP/2 handler |
| gRPC HTTP/2 | Thường TCP + HTTP/2 (TLS hoặc môi trường hỗ trợ plaintext) | HTTP/2 + gRPC framing/metadata | gRPC library, deadline, status/trailers, flow control |
| WebSocket qua HTTP/1.1 | TCP (TLS nếu wss) | HTTP/1.1 Upgrade | WebSocket handshake/frame codec |
| WebSocket qua HTTP/2 | HTTP/2 connection | Extended CONNECT theo RFC 8441 | Hỗ trợ SETTINGS/extended CONNECT cụ thể |
| HTTP/3 | QUIC trên UDP, có TLS 1.3 tích hợp | QUIC handshake và ALPN `h3` | QUIC + HTTP/3 stack, native/optional dependencies tùy bản |

Những trường hợp này **không thay thế cho nhau**. `h2c` không phải “h2 nhưng tắt SSL” trong mọi pipeline; prior knowledge và HTTP/1.1 Upgrade là hai đường khởi tạo khác nhau. HTTP/3 không phải đưa `Http2FrameCodec` lên `NioDatagramChannel`.

### 2.1. Câu hỏi đầu vào tối thiểu

Trước khi sửa code, nhóm phải trả lời được:

- Endpoint là server hay client? Dùng public Internet, mạng nội bộ, mesh hay proxy?
- Protocol bắt buộc hay tùy chọn: `h2-only`, `h2-or-http/1.1`, `h2c`, `h3`?
- Có cần TLS, ALPN, client authentication và chứng chỉ hợp lệ không?
- Nếu client chỉ nói HTTP/1.1 hoặc ALPN không chọn được `h2`, fail hay fallback?
- Có request streaming, bidirectional streaming, gRPC hoặc WebSocket extension không?
- OS/container/CPU architecture là gì? Module native nào có sẵn tại runtime?
- Những limit nào phải hỗ trợ: streams, headers, frame bytes, decoded data, worker queue?
- Proxy, CDN, ingress và load balancer có chuyển tiếp giao thức này end-to-end hay chỉ proxy về HTTP/1.1?

**Không** bỏ qua các câu hỏi trên để chạy theo thông điệp “HTTP/2 nhanh hơn”. Trong nhiều deployment, HTTPS client nói h2 với proxy nhưng backend chỉ dùng HTTP/1.1; khi đó backend Netty **không tự nhận HTTP/2 frame**.

## 3. Mô hình kiểm tra năng lực theo nhiều tầng

Một feature thực sự sẵn sàng khi đi qua tất cả các tầng bên dưới:

```mermaid
flowchart TD
    A["Feature yêu cầu: h2 / h2c / extended CONNECT / h3"] --> B{"Module/version có phù hợp?"}
    B -->|"Không"| X["Không bật: thiếu dependency"]
    B -->|"Có"| C{"OS, EventLoop, Channel phù hợp?"}
    C -->|"Không"| Y["Không bật: transport không tương thích"]
    C -->|"Có"| D{"TLS/ALPN/Upgrade/QUIC handshake được?"}
    D -->|"Không"| Z["Fail-fast hoặc fallback theo policy"]
    D -->|"Có"| E{"Codec/stream extension có hiện thực?"}
    E -->|"Không"| V["Chỉ handshake được, chưa hỗ trợ feature"]
    E -->|"Có"| F{"Limits, security, tests, observability đạt?"}
    F -->|"Không"| Q["Thử nghiệm/canary, chưa production"]
    F -->|"Có"| G["Enable feature + giám sát + rollback"]
```

Có thể gọi đây là **capability gate**: mỗi gate phải có bằng chứng, người chịu trách nhiệm và hành vi khi không đạt. Một lần `Class.forName(...)` thành công chỉ kiểm tra một phần của gate thứ nhất.

### 3.1. Năm mức hỗ trợ nên phân biệt

| Mức | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Không có** | Module/class cần thiết không hiện diện | Runtime thiếu `netty-codec-http2` |
| **Có API** | Class và method tồn tại, chưa xác minh kết nối thật | `Http2FrameCodecBuilder` load được |
| **Runtime khả dụng** | Codec/TLS provider/native transport khởi tạo và negotiation được | ALPN chọn `h2` |
| **Tương thích giao thức** | Truyền được request/response/streams/extension với peer mục tiêu | Client HTTP/2 gửi nhiều stream thành công |
| **Sẵn sàng vận hành** | Đã có limits, security, fault tests, metrics, SLO, rollback | Canary đúng tải, không leak, không downgrade sai |

“Có API” là điều kiện cần, **không phải kết luận production-ready**. Netty incubator module có thể đem lại API dùng được nhưng chưa có cùng cam kết ổn định/khả năng tương thích như các module ổn định được dự án lựa chọn.

### 3.2. Bằng chứng tương ứng

```text
Dependency:
  resolved graph + runtime classpath + version alignment

Transport:
  OS/architecture + event loop/channel registration test

TLS:
  provider supported + TLS handshake + ALPN outcome

HTTP/2:
  preface/SETTINGS + HEADERS/DATA + multiple streams + flow control

Extension:
  SETTINGS/feature negotiation + interop with real peer

Operations:
  limits, timeouts, chaos tests, metrics, rollout and rollback
```

## 4. Mô-đun Netty cần xem trước khi bật HTTP/2

Tên module được chọn phải khớp **release family và phiên bản** đang dùng. Dưới đây là chức năng chính, không phải tuyên bố mọi module đều bắt buộc cho mọi chương trình.

| Module hoặc thành phần | Vai trò | Khi nào cần |
| --- | --- | --- |
| `netty-common` | Futures, utility, reference counting | Phần nền của Netty |
| `netty-buffer` | `ByteBuf` và allocator | Body, frame, data buffers |
| `netty-transport` | `Channel`, `EventLoop`, transport cơ sở | TCP/NIO và pipeline |
| `netty-handler` | TLS `SslHandler`, pipeline handlers | HTTPS/h2 qua TLS |
| `netty-codec` | Codec infrastructure | Dependency của nhiều codec |
| `netty-codec-http` | HTTP/1.x codec và HTTP object APIs | Fallback HTTP/1.1, upgrade/conversion |
| `netty-codec-http2` | HTTP/2 codec, frames, multiplex, HPACK | HTTP/2/h2c |
| `netty-transport-native-epoll` | Linux native epoll Channel/EventLoop | Tùy chọn transport native trên Linux |
| `netty-transport-native-kqueue` | Native kqueue Channel/EventLoop | Tùy chọn trên OS được hỗ trợ |
| `netty-tcnative-*` | TLS/OpenSSL/BoringSSL integration | Tùy provider/TLS yêu cầu, không phải luôn bắt buộc |
| QUIC/HTTP3 incubator modules | QUIC transport và HTTP/3 codec | Chỉ khi thực sự triển khai HTTP/3 stack tương thích |
| gRPC client/server library | gRPC framing, services, metadata/deadlines | Khi cần gRPC, không chỉ raw HTTP/2 |
| WebSocket extension-specific codec | Handshake/extended CONNECT/WebSocket frames | Khi cần WebSocket trên H2/H3 và phiên bản hỗ trợ |

Các dependency có thể được kéo transitively. Không nên khai báo mọi module một cách máy móc chỉ vì chúng xuất hiện trong bảng; mục tiêu là **biết cái nào được resolve thật sự**, vì sao có mặt và có chạy được trên target runtime không.

### 4.1. HTTP/2 không chỉ cần HttpServerCodec

`HttpServerCodec` hiểu wire format HTTP/1.1. HTTP/2 có **binary framing, stream IDs, HPACK headers, SETTINGS, flow control**; phải dùng HTTP/2 codec như `Http2FrameCodec` hoặc các building blocks tương đương của phiên bản Netty lựa chọn.

Sai:

```java
pipeline.addLast(new HttpServerCodec());
// Sau đó hy vọng socket tự hiểu HTTP/2 binary frames.
```

Đúng hướng: thương lượng/nhận diện protocol **trước**, rồi gắn pipeline HTTP/1.1 hoặc HTTP/2 tương ứng. Một HTTP/2 stream có thể được chuyển về HTTP object abstraction bằng `Http2StreamFrameToHttpObjectCodec` khi phù hợp.

### 4.2. Native transport không phải module HTTP/2

`EpollDatagramChannel`/`EpollSocketChannel` và `NioSocketChannel` nói về I/O transport, không tự thêm HEADERS/DATA frame encoding. Ngược lại, `netty-codec-http2` không có nghĩa dự án đã có `EpollEventLoopGroup` hoặc QUIC.

### 4.3. Cẩn trọng với gRPC

Ứng dụng Java gRPC thường sử dụng thư viện gRPC đã cung cấp HTTP/2 semantics, status, metadata, trailers và serialization. Nếu dùng `grpc-netty-shaded`, phần Netty trong đó có thể được relocated; **không** trộn class không relocated vào pipeline nội bộ của bản shaded rồi kỳ vọng chúng cùng một type. Nếu dùng `grpc-netty` unshaded, kiểm tra compatibility matrix với Netty của ứng dụng.

## 5. Phiên bản: kiểm soát BOM và dependency graph

Phần lớn lỗi khó chẩn đoán xảy ra khi code build thành công nhưng runtime có **nhiều phiên bản Netty không đồng nhất**. Một số dependency có thể vô tình được kéo từ HTTP client, RPC framework, Spring stack, security module hoặc native transport.

### 5.1. Maven BOM — mẫu cấu trúc

```xml
<!-- POM MẪU: thay phiên bản placeholder bằng bản đã được xác minh. -->
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.netty</groupId>
      <artifactId>netty-bom</artifactId>
      <version>REPLACE_WITH_VALIDATED_NETTY_VERSION</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-codec-http2</artifactId>
  </dependency>
  <dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-handler</artifactId>
  </dependency>
</dependencies>
```

BOM giúp quản lý **các module Netty thuộc phạm vi BOM** về cùng family/version. Nó không tự bảo đảm version của `netty-tcnative`, gRPC, incubator QUIC/HTTP3 hay mọi native classifier tương thích. Những thứ đó phải kiểm theo **compatibility matrix của chính release** đang chọn.

### 5.2. Gradle platform — mẫu cấu trúc

```groovy
def nettyVersion = "REPLACE_WITH_VALIDATED_NETTY_VERSION"

dependencies {
    implementation platform("io.netty:netty-bom:" + nettyVersion)
    implementation "io.netty:netty-codec-http2"
    implementation "io.netty:netty-handler"
}
```

Không cần thêm một `netty-all` từ version khác vào một dự án đã resolve nhiều module Netty chi tiết. Tránh đưa hai BOM xung đột mà không xem dependency resolution.

### 5.3. Các kiểm tra version cần thực hiện

- Build graph có bao nhiêu phiên bản `io.netty:*`?
- Có xung đột giữa compile classpath và runtime classpath không?
- Có `NoSuchMethodError`, `NoClassDefFoundError` hay `LinkageError` do module không tương thích không?
- Native libraries có đúng OS/architecture/classifier không?
- HTTP/3/QUIC incubator có compatibility matrix riêng so với Netty release đang dùng không?
- Có security updates/CVE đã được vendor/maintainer sửa trong phiên bản target không?
- JDK đang chạy có TLS ALPN và cipher suites phù hợp không?
- CI và production có cùng dependency set hay chỉ cùng mã nguồn?

Trong build review, có thể dùng `mvn dependency:tree` hoặc Gradle `dependencies`/`dependencyInsight` để **quan sát** resolved graph. Đây là bài thực hành cho người học; Worker không chạy build hay đọc file ngoài hai đích trong STEP 4.

### 5.4. Tránh đoán phiên bản “mới nhất”

Netty 4.1.x, các release family khác, tcnative và incubator artifacts có version cadence khác nhau. Không tự lấy số version của `netty-codec-http2` để thay vào `netty-incubator-codec-http3` hoặc `netty-tcnative-boringssl-static`. Chọn phiên bản cụ thể sau khi đối chiếu tài liệu phát hành, compatibility matrix và chạy integration test.

## 6. Transport: chọn EventLoopGroup và Channel đúng family

HTTP/2 chạy trên TCP bất kể dùng Java NIO hay native TCP transport; transport ảnh hưởng cách I/O được dispatch, không thay đổi HTTP/2 wire semantics.

| I/O transport TCP | EventLoopGroup | Socket Channel | Môi trường |
| --- | --- | --- | --- |
| Java NIO | `NioEventLoopGroup` | `NioSocketChannel` / `NioServerSocketChannel` | Nhiều nền tảng |
| Linux native Epoll | `EpollEventLoopGroup` | `EpollSocketChannel` / `EpollServerSocketChannel` | Linux và native module phù hợp |
| Native KQueue | `KQueueEventLoopGroup` | `KQueueSocketChannel` / `KQueueServerSocketChannel` | Các OS được bản Netty native kqueue hỗ trợ |

**Không trộn family**:

```text
NioEventLoopGroup    ↔ NioSocketChannel
EpollEventLoopGroup  ↔ EpollSocketChannel
KQueueEventLoopGroup ↔ KQueueSocketChannel
```

Sai:

```java
new Bootstrap()
    .group(new NioEventLoopGroup())
    .channel(EpollSocketChannel.class);
```

Ngay cả khi code compile, registration có thể thất bại vì transport event loop không tương thích với Channel class. Mỗi family cần module/native binary và availability riêng.

### 6.1. Epoll.isAvailable và KQueue.isAvailable

Với build có module native tương ứng, Netty cung cấp `Epoll.isAvailable()` hoặc `KQueue.isAvailable()` để kiểm tra runtime. Khi false, có thể xem nguyên nhân không khả dụng bằng API tương ứng; đừng mặc định OS là Linux thì Epoll chắc chắn sẵn sàng hoặc macOS thì luôn có KQueue binary đúng kiến trúc.

Nếu ứng dụng đa nền tảng **không** đóng gói module native cho mọi OS, tránh tham chiếu class native trực tiếp trong code được load trên môi trường thiếu class. Có thể tách profile/factory hoặc dùng reflection/probe có xử lý class-not-found.

### 6.2. HTTP/2 và TLS provider là hai trục độc lập

NIO + JDK TLS provider có thể hỗ trợ ALPN/HTTP/2 nếu JDK/runtime tương thích. Epoll không tự “cung cấp ALPN”; ALPN thuộc TLS provider. Native Epoll có thể mang lợi thế performance hoặc socket options nhưng không thay thế:

- `SslHandler`/`SslContext`.
- JDK hoặc OpenSSL-compatible TLS engine hỗ trợ ALPN.
- HTTP/2 frame codec.
- HTTP/2 stream multiplexing và flow control.

### 6.3. HTTP/3 không chỉ là “chọn DatagramChannel”

HTTP/3 yêu cầu QUIC: reliable streams, TLS 1.3 integration, stream multiplexing, congestion control, connection IDs và HTTP/3 frames. Không thay `NioSocketChannel` bằng `NioDatagramChannel` rồi giữ `Http2FrameCodec` để nhận HTTP/3. Cần một QUIC/HTTP3 stack có version, native runtime, platform và interoperability được kiểm chứng riêng.

## 7. TLS và ALPN: điều kiện quan trọng của h2 qua HTTPS

Với HTTP/2 qua TLS, client và server thương lượng HTTP application protocol bằng **ALPN** trong TLS handshake. Những tên phổ biến:

```text
h2       = HTTP/2 over TLS
http/1.1 = HTTP/1.1 over TLS
```

Quá trình:

```mermaid
sequenceDiagram
    participant C as TLS client
    participant S as Netty TLS server
    C->>S: ClientHello + ALPN [h2, http/1.1]
    S-->>C: TLS handshake + ALPN selected h2
    Note over C,S: TLS handshake hợp lệ, có chứng chỉ/trust
    C->>S: HTTP/2 connection preface + SETTINGS
    S-->>C: SETTINGS + HTTP/2 frames
    C->>S: HEADERS / DATA on stream 1
    S-->>C: HEADERS / DATA / END_STREAM
```

**ALPN chọn được h2 chưa có nghĩa HTTP/2 initialization thành công.** Sau TLS phải trao đổi preface/SETTINGS, tuân thủ frame formats, HPACK, stream rules và flow control.

### 7.1. Các điều kiện TLS cần rà soát

1. `netty-handler` có mặt, tạo được `SslContext` và `SslHandler`.
2. TLS provider (`JDK` hoặc `OPENSSL`) thực sự có ALPN.
3. Phiên bản JDK và cipher/TLS policies phù hợp HTTP/2 qua TLS; tránh các TLS 1.2 cấu hình bị HTTP/2 hạn chế.
4. Certificate chain, trust store, hostname verification và SNI đúng khi client kết nối.
5. ApplicationProtocolConfig quảng bá đúng các protocol hỗ trợ.
6. `ApplicationProtocolNegotiationHandler` gắn HTTP/1.1/H2 pipeline **dựa vào kết quả ALPN**, không cố decode nhầm.
7. TLS handshake failure, ALPN mismatch và downgrade được log/metric theo policy.

### 7.2. JDK provider và OpenSSL provider

Không nên giả định ALPN chỉ chạy với native OpenSSL: JDK hiện đại có hỗ trợ ALPN. Cũng không nên giả định mọi tổ hợp JDK/Netty/OpenSSL runtime đều hoạt động giống nhau.

Ở Netty 4.1, có thể kiểm tra khả năng ALPN của JDK provider qua API `SslProvider.isAlpnSupported(SslProvider.JDK)` trong phiên bản đang dùng, hoặc kiểm tra `OpenSsl.isAvailable()` và `OpenSsl.isAlpnSupported()` khi dùng OpenSSL. Đây là **khả năng provider**, không thay cho một TLS handshake tới peer thật.

### 7.3. Không fallback âm thầm khi h2 là yêu cầu bắt buộc

Ví dụ API có yêu cầu “h2-only” vì streaming hoặc gRPC contract, nhưng ALPN chỉ chọn `http/1.1`. Không tự chuyển request gRPC sang HTTP/1.1 thông thường rồi coi thành công. Cấu hình phải phân biệt:

- **Required**: không chọn được `h2` thì fail connection/startup.
- **Preferred**: chọn `h2` khi khả dụng, fallback `http/1.1` theo chính sách tương thích.
- **Disabled**: chỉ HTTP/1.1.

Không cho phép fallback làm mất yêu cầu bảo mật, authentication hoặc semantics của giao thức mở rộng.

### 7.4. TLS negotiation khác h2c

`h2c` là HTTP/2 trên cleartext TCP. Nó không dùng ALPN qua TLS; thay vào đó có prior knowledge hoặc HTTP/1.1 Upgrade. Đừng trộn `h2` và `h2c` vào cùng đường nhận diện chỉ bằng string protocol name mà bỏ qua việc socket có TLS hay không.

## 8. h2c: prior knowledge và Upgrade không tương đương

Hai cách thiết lập HTTP/2 trên cleartext TCP:

### 8.1. h2c prior knowledge

Client biết trước server nói HTTP/2 plaintext, gửi HTTP/2 client connection preface ngay từ đầu:

```text
PRI * HTTP/2.0\r\n
\r\n
SM\r\n
\r\n
... followed by HTTP/2 SETTINGS
```

Endpoint `h2c prior knowledge` phải có HTTP/2 decoder/handler ngay từ đầu. Nếu server chỉ có `HttpServerCodec` sẽ parse không đúng bytes prefaced HTTP/2. Không dựa vào việc thấy chữ `PRI` để kết luận đây là request HTTP/1.1 thông thường.

### 8.2. HTTP/1.1 Upgrade lên h2c

Client bắt đầu bằng HTTP/1.1 request mang `Upgrade: h2c` và các headers theo protocol. Server xử lý thủ tục HTTP/1.1 Upgrade trước rồi chuyển pipeline sang HTTP/2.

Các Netty building blocks thường gặp:

- `CleartextHttp2ServerUpgradeHandler`.
- `HttpServerUpgradeHandler`.
- `Http2ServerUpgradeCodec`.
- `Http2FrameCodec` hoặc HTTP/2 connection handler tương ứng.

Chọn API và thứ tự pipeline theo **bản Netty đã kiểm chứng**. Không tự xóa `HttpServerCodec` giữa lúc còn bytes chưa giải mã, tránh parser desync và mất message.

### 8.3. Khi nào không bật h2c?

Với public Internet và dữ liệu nhạy cảm, dùng TLS là mặc định an toàn hơn; h2c có thể phù hợp trong trusted network hoặc giữa proxy/backend nếu security boundary được xác định rõ. Không xem h2c như tương đương HTTPS h2 về bảo mật. Proxy có thể nói h2 với client và h2c với upstream, nhưng đó là hai kết nối độc lập cần policy.

## 9. Ví dụ Netty: TLS/ALPN chọn HTTP/2 hoặc HTTP/1.1

Ví dụ Java sau là một **server loopback phục vụ mục đích học**. Nó kiểm tra JDK ALPN, mở TLS server trên `127.0.0.1:9443` và chọn pipeline theo ALPN:

- Khi negotiation là `h2`: `Http2FrameCodecBuilder.forServer()` + `Http2MultiplexHandler`, mỗi stream có `Http2StreamFrameToHttpObjectCodec` và `HttpObjectAggregator`.
- Khi negotiation là `http/1.1`: `HttpServerCodec` + `HttpObjectAggregator`.
- `GET /health` trả body `OK`; paths khác trả 404. Handler không block EventLoop.
- Dùng `SelfSignedCertificate` **chỉ cho local demo**; production dùng chứng chỉ/trust chain hợp lệ, TLS policy và key rotation.

Ví dụ cần các Netty modules HTTP/2, HTTP/1.x, handler, transport, buffer và JDK TLS có ALPN. Mã tách một `HealthHandler` theo stream/Channel, không chia sẻ mutable request state.

### 9.1. Mã AlpnHttp2Server.java

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http.DefaultFullHttpResponse;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpResponseStatus;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.HttpUtil;
import io.netty.handler.codec.http.HttpVersion;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.codec.http2.Http2MultiplexHandler;
import io.netty.handler.codec.http2.Http2StreamFrameToHttpObjectCodec;
import io.netty.handler.ssl.ApplicationProtocolConfig;
import io.netty.handler.ssl.ApplicationProtocolNames;
import io.netty.handler.ssl.ApplicationProtocolNegotiationHandler;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;
import io.netty.handler.ssl.util.SelfSignedCertificate;

import java.nio.charset.StandardCharsets;

public final class AlpnHttp2Server {
    public static void main(String[] args) throws Exception {
        if (!SslProvider.isAlpnSupported(SslProvider.JDK)) {
            throw new IllegalStateException(
                "JDK TLS provider lacks ALPN; choose a supported provider");
        }

        SelfSignedCertificate cert =
            new SelfSignedCertificate("localhost");

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            SslContext ssl = SslContextBuilder
                .forServer(cert.certificate(), cert.privateKey())
                .sslProvider(SslProvider.JDK)
                .applicationProtocolConfig(
                    new ApplicationProtocolConfig(
                        ApplicationProtocolConfig.Protocol.ALPN,
                        ApplicationProtocolConfig.SelectorFailureBehavior.NO_ADVERTISE,
                        ApplicationProtocolConfig.SelectedListenerFailureBehavior.ACCEPT,
                        ApplicationProtocolNames.HTTP_2,
                        ApplicationProtocolNames.HTTP_1_1))
                .build();

            Channel server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("tls", ssl.newHandler(ch.alloc()))
                            .addLast("alpn", new AlpnRoute());
                    }
                })
                .bind("127.0.0.1", 9443)
                .sync() // Chỉ main thread được chờ.
                .channel();

            System.out.println(
                "TLS h2/http1 demo: https://127.0.0.1:9443/health");
            server.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
            cert.delete();
        }
    }

    private static final class AlpnRoute
            extends ApplicationProtocolNegotiationHandler {
        AlpnRoute() {
            super(ApplicationProtocolNames.HTTP_1_1);
        }

        @Override
        protected void configurePipeline(
                ChannelHandlerContext ctx, String protocol) {
            if (ApplicationProtocolNames.HTTP_2.equals(protocol)) {
                ctx.pipeline()
                    .addLast("h2-frames",
                        Http2FrameCodecBuilder.forServer().build())
                    .addLast("h2-multiplex",
                        new Http2MultiplexHandler(
                            new ChannelInitializer<Channel>() {
                                @Override
                                protected void initChannel(Channel stream) {
                                    stream.pipeline()
                                        .addLast("h2-to-http",
                                            new Http2StreamFrameToHttpObjectCodec(
                                                true))
                                        .addLast("aggregate",
                                            new HttpObjectAggregator(8192))
                                        .addLast("app",
                                            new HealthHandler(true));
                                }
                            }));
                return;
            }

            if (ApplicationProtocolNames.HTTP_1_1.equals(protocol)) {
                ctx.pipeline()
                    .addLast("http1", new HttpServerCodec())
                    .addLast("aggregate",
                        new HttpObjectAggregator(8192))
                    .addLast("app", new HealthHandler(false));
                return;
            }

            throw new IllegalStateException(
                "Unexpected ALPN protocol: " + protocol);
        }
    }

    private static final class HealthHandler
            extends SimpleChannelInboundHandler<FullHttpRequest> {
        private final boolean http2Stream;

        HealthHandler(boolean http2Stream) {
            this.http2Stream = http2Stream;
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, FullHttpRequest req) {
            boolean ok = req.decoderResult().isSuccess()
                && req.method() == HttpMethod.GET
                && "/health".equals(req.uri());

            byte[] body = (ok ? "OK" : "Not found")
                .getBytes(StandardCharsets.UTF_8);

            FullHttpResponse response = new DefaultFullHttpResponse(
                HttpVersion.HTTP_1_1,
                ok ? HttpResponseStatus.OK
                   : HttpResponseStatus.NOT_FOUND,
                Unpooled.wrappedBuffer(body));
            HttpUtil.setContentLength(response, body.length);

            boolean keepAlive = HttpUtil.isKeepAlive(req);
            // HTTP/2 KHÔNG dùng Connection/keep-alive header.
            if (!http2Stream) {
                HttpUtil.setKeepAlive(response, keepAlive);
            }

            ChannelFuture written = ctx.writeAndFlush(response);
            if (http2Stream) {
                written.addListener(
                    ChannelFutureListener.CLOSE_ON_FAILURE);
            } else {
                written.addListener(keepAlive
                    ? ChannelFutureListener.CLOSE_ON_FAILURE
                    : ChannelFutureListener.CLOSE);
            }
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println(
                "HTTP request failed: "
                    + cause.getClass().getSimpleName());
            ctx.close();
        }
    }
}
```

### 9.2. Tại sao cần cả FrameCodec và MultiplexHandler?

`Http2FrameCodec` xử lý connection-level HTTP/2 frame/flow-control state. `Http2MultiplexHandler` cung cấp child stream channels cho từng HTTP/2 stream phía remote; `Http2StreamFrameToHttpObjectCodec` chuyển stream frames thành HTTP object abstraction khi ứng dụng muốn xử lý kiểu `FullHttpRequest`.

```text
TCP Channel (một connection)
  └─ SslHandler
       └─ HTTP/2 connection:
            Http2FrameCodec
            Http2MultiplexHandler
               ├─ Stream 1 Channel:
               │    StreamFrameToHttpObjectCodec
               │    HttpObjectAggregator → HealthHandler
               └─ Stream 3 Channel:
                    StreamFrameToHttpObjectCodec
                    HttpObjectAggregator → HealthHandler
```

Các stream channel là abstraction của Netty, **không** phải mỗi stream có một TCP socket riêng. Tài nguyên connection-level như HPACK dynamic table, SETTINGS và HTTP/2 flow control vẫn phải được giới hạn.

### 9.3. Phạm vi thực tế của ví dụ

- Chứng chỉ tự ký chỉ cho demo; client phải xác nhận nó trong lab thay vì vô hiệu certificate verification ở production.
- Endpoint `GET /health` có body rất nhỏ; chưa triển khai request/response streaming lớn, server push, priority scheduling, WebSocket extension, graceful drain hoặc overload policies.
- Pipeline HTTP/1.1 và HTTP/2 dùng cùng route logic nhưng **không dùng cùng wire decoder**.
- Với client h2-only, không cho phép âm thầm fallback sang HTTP/1.1. Ví dụ này chủ động cho phép cả hai vì mục đích minh họa.
- Việc Netty chuyển HTTP/2 stream frames thành HTTP objects là tiện ích, không xóa nghĩa vụ hỗ trợ HTTP/2 headers, trailers, flow control và lifecycle.


## 10. Runtime capability probe: phát hiện khả năng, không đoán từ cấu hình

Một bước preflight tốt phải chạy được **trên chính runtime** dự định triển khai. Câu hỏi “dependency có trong `pom.xml`” không đủ: lúc đóng gói fat jar, container image hoặc chạy với một `ClassLoader` khác, class và native binary có thể khác build machine.

### 10.1. Những dấu hiệu nên đo

```text
Classpath:
  netty-codec-http2 class loadable?
  netty-handler / TLS classes present?
  resolved Netty module versions?

JDK TLS:
  JDK ALPN supported?

OpenSSL provider:
  OpenSsl available?
  OpenSsl ALPN supported?

Optional transports:
  Epoll class present and isAvailable?
  KQueue class present and isAvailable?

Protocol acceptance:
  TLS handshake thật chọn h2 hay http/1.1?
  SETTINGS/frames và HTTP request thành công?
```

Các nhóm đầu kiểm tra **khả năng kỹ thuật cục bộ**; nhóm cuối kiểm tra **đường dữ liệu thật**. Đừng biến một Boolean `h2ClassPresent=true` thành kết luận “HTTP/2 production-ready”.

### 10.2. Mã CapabilityProbe.java

Ví dụ này có thể biên dịch khi dự án đã có `netty-handler` và các module cơ sở. Các module tùy chọn như Epoll, KQueue và HTTP/2 được kiểm tra **theo tên class** để tránh ép buộc mọi class native phải có mặt ngay lúc load ứng dụng.

```java
import io.netty.handler.ssl.OpenSsl;
import io.netty.handler.ssl.SslProvider;
import io.netty.util.Version;

import java.lang.reflect.Method;
import java.util.Map;

public final class CapabilityProbe {
    private static boolean classPresent(String fqcn) {
        try {
            Class.forName(
                fqcn,
                false,
                CapabilityProbe.class.getClassLoader());
            return true;
        } catch (ClassNotFoundException | LinkageError missing) {
            return false;
        }
    }

    private static boolean optionalTransportAvailable(
            String availabilityClass) {
        try {
            Class<?> type = Class.forName(availabilityClass);
            Method isAvailable = type.getMethod("isAvailable");
            return Boolean.TRUE.equals(isAvailable.invoke(null));
        } catch (ReflectiveOperationException | LinkageError failure) {
            return false;
        }
    }

    public static void main(String[] args) {
        System.out.println("java.version = "
            + System.getProperty("java.version"));
        System.out.println("os.name = "
            + System.getProperty("os.name"));
        System.out.println("os.arch = "
            + System.getProperty("os.arch"));

        // Bằng chứng class tồn tại, chưa phải frame-level test.
        System.out.println("HTTP/2 codec class = "
            + classPresent(
                "io.netty.handler.codec.http2.Http2FrameCodecBuilder"));

        System.out.println("JDK TLS ALPN = "
            + SslProvider.isAlpnSupported(SslProvider.JDK));

        boolean openSsl = OpenSsl.isAvailable();
        System.out.println("OpenSSL available = " + openSsl);
        System.out.println("OpenSSL ALPN = "
            + (openSsl && OpenSsl.isAlpnSupported()));

        System.out.println("Epoll available = "
            + optionalTransportAvailable(
                "io.netty.channel.epoll.Epoll"));

        System.out.println("KQueue available = "
            + optionalTransportAvailable(
                "io.netty.channel.kqueue.KQueue"));

        Map<String, Version> versions = Version.identify();
        System.out.println("Netty artifacts = " + versions);
    }
}
```

Đây là **probe**, không phải chương trình tự động sửa dependencies hoặc tự động kích hoạt giao thức. Nó không thay thế tests về TLS certificates, ALPN, cipher support, peer interoperability và stream flow control.

### 10.3. Cách hiểu kết quả probe

| Kết quả | Kết luận hợp lệ | Không được kết luận |
| --- | --- | --- |
| HTTP/2 codec class có mặt | Bytecode của codec có thể load | Peer đã giao tiếp HTTP/2 thành công |
| JDK ALPN true | Provider có khả năng ALPN | TLS handshake với client chắc chắn chọn h2 |
| OpenSSL available true | Native TLS provider đã load thành công | Native TLS policy phù hợp mọi certificate/cipher |
| Epoll available false | Không chọn Epoll cho runtime này | HTTP/2 không thể chạy trên NIO |
| Version identify liệt kê modules | Có thông tin release Netty được nhận diện | Toàn bộ native/incubator dependencies đã tương thích |
| `ClassNotFoundException`/`LinkageError` | Thiếu class hoặc thiếu liên kết tương thích | Nên tự động fallback và bỏ qua requirement của feature |

Nếu ứng dụng được phép dùng NIO và JDK TLS, `Epoll.isAvailable()==false` không nhất thiết là blocker. Ngược lại, nếu “native Linux Epoll” là yêu cầu cứng cho mục tiêu vận hành đã cam kết, phải fail startup hoặc chặn rollout thay vì im lặng đổi transport.

### 10.4. Kết quả cần hiển thị khi startup

Một log/startup summary hữu ích:

```text
feature.http2.required=true
http2.codec.present=true
transport.selected=nio
transport.runtime.available=true
tls.provider=jdk
tls.alpn.supported=true
alpn.allowed=h2,http/1.1
http2.maxConcurrentStreams=100
http2.maxHeaderListBytes=16384
http2.connectionWindowPolicy=configured
feature.http3.enabled=false
feature.h2ExtendedConnect.enabled=false
```

Những trường này là **ví dụ cấu hình**, không phải output mặc định của Netty hay số limit được khuyên dùng cho mọi workload. Log phải khớp giá trị thực tế đã nạp. Đừng in private keys, bearer tokens hoặc certificate secrets.

## 11. Kiểm chứng TLS/ALPN bằng client và server thật

Một self-check chỉ khởi tạo `SslContext` chưa đủ. Cần tạo TLS connection và xem peer đã chọn protocol nào. Với server demo `AlpnHttp2Server` ở trên:

### 11.1. Thử bằng curl có HTTP/2 support

```bash
# Lab tự ký: -k chỉ dùng khi biết rõ certificate demo.
curl -vk --http2 https://127.0.0.1:9443/health

# Ép HTTP/1.1 để kiểm tra nhánh fallback.
curl -vk --http1.1 https://127.0.0.1:9443/health

# Xem build curl có hỗ trợ HTTP/2 không.
curl -V
```

Trong verbose output, tìm kết quả ALPN (chẳng hạn `server accepted h2` hoặc tương đương tùy curl) và xác nhận status/body. `--http2` yêu cầu curl build hỗ trợ HTTP/2; nếu client thiếu tính năng, lỗi ở client chưa chứng minh Netty server không hỗ trợ h2.

### 11.2. Thử ALPN trực tiếp bằng OpenSSL CLI

```bash
openssl s_client \
  -connect 127.0.0.1:9443 \
  -servername localhost \
  -alpn h2,http/1.1
```

Kết quả TLS handshake có thể cho biết selected ALPN protocol; tuy nhiên `s_client` không tự tạo HTTP/2 HEADERS/DATA request hợp lệ chỉ vì ALPN chọn h2. Cần HTTP/2 client thật hoặc test frame-level để kiểm tra đường dữ liệu.

### 11.3. Kết quả cần ghi nhận

| Đường test | Điều cần thấy |
| --- | --- |
| HTTPS + h2 | TLS thành công, ALPN `h2`, HTTP/2 request/response hợp lệ |
| HTTPS + HTTP/1.1 | TLS thành công, ALPN/fallback `http/1.1`, response đúng |
| TLS không tin cậy | Client production từ chối chứng chỉ không hợp lệ |
| TLS provider thiếu ALPN | Fail startup hoặc chỉ mở protocol được phép theo policy |
| Client h2-only nhưng server chỉ h1 | Fail rõ ràng, không gửi request nhầm protocol |
| Keep-alive nhiều requests | Không ghép nhầm response hoặc giữ state sai |
| Proxy TLS termination | Xác định ALPN ở hop client-proxy và protocol ở hop proxy-backend riêng |

Không sử dụng `curl -k` như chính sách mặc định cho production. Demo certificate tự ký chỉ giúp kiểm tra luồng xử lý trong local lab.

### 11.4. Thử h2c ở endpoint h2c riêng

```bash
# Chỉ dùng với server đã cấu hình h2c prior knowledge:
curl -v --http2-prior-knowledge http://127.0.0.1:PORT/health
```

Đây **không** phải cách kiểm tra HTTPS h2/ALPN trên port 9443 của ví dụ. Nếu server cấu hình **chỉ HTTP/1.1 Upgrade h2c** mà client dùng prior knowledge, kết nối có thể thất bại dù server có h2c Upgrade support. Cần ghi rõ endpoint chấp nhận cách nào.

## 12. Mức hỗ trợ của các extension: không đánh đồng

Không phải tính năng gắn nhãn “HTTP/2” nào cũng tự động hoạt động nhờ `netty-codec-http2`.

| Tính năng | Netty HTTP/2 codec cơ bản đã đủ? | Cần xác minh thêm |
| --- | --- | --- |
| HTTP/2 HEADERS/DATA | Có nền tảng frame/stream APIs | TLS/h2c negotiation, stream handler, limits |
| Multiplex nhiều streams | Có building blocks | Application routing, flow control, stream close/reset |
| HTTP/2 server push | Chỉ có phần protocol primitives | Ứng dụng support, peer policy, thị trường/browser support |
| gRPC qua HTTP/2 | **Chưa** | gRPC library, metadata, trailers, serialization, deadlines |
| WebSocket qua HTTP/1.1 | Không liên quan H2 codec | HTTP/1 Upgrade và WebSocket frame handlers |
| WebSocket qua HTTP/2 (RFC 8441) | **Chưa chắc** | Extended CONNECT, SETTINGS negotiation, WebSocket frame codec |
| HTTP/2 cleartext h2c Upgrade | Chưa | HTTP/1.1 Upgrade handlers và đúng wiring |
| HTTP/3 | **Không** | QUIC + HTTP/3 codec/runtime, TLS1.3/ALPN h3 |
| QUIC DATAGRAM extension | **Không** | QUIC capability và extension negotiation |
| Custom HTTP/2 frame extension | Không mặc nhiên | Parser/encoder/negotiated semantics và interop |

### 12.1. “Support” có thể là nhiều cấp

Một thư viện có thể:
- Chỉ cung cấp codec cho một số frame types.
- Có handler nhưng còn ở giai đoạn incubator hoặc feature flag.
- Hỗ trợ client nhưng chưa hỗ trợ server hoặc ngược lại.
- Chạy được trên một OS nhưng thiếu native binary trên OS khác.
- Bật giao thức nhưng chưa có load tests, cancellation, graceful drain.
- Hỗ trợ giao thức cơ sở nhưng không hỗ trợ extension cụ thể.

Do đó không viết trong tài liệu kiến trúc “Netty hỗ trợ WebSocket over H2” mà không nêu **module, version, scope, API và bài test xác minh**.

### 12.2. Server push không phải mục tiêu mặc định

HTTP/2 có cơ chế server push trong một số phiên bản/deployment, nhưng nhiều browser và hệ sinh thái hiện đại đã hạn chế hoặc bỏ hỗ trợ tính năng này. Không lấy việc có API push làm điều kiện bắt buộc phải bật. Kiểm tra client population, cache/proxy behavior và tính hữu ích thực tế trước khi đầu tư.

## 13. HTTP/2 stream lifecycle và resource limits

Hỗ trợ HTTP/2 binary frames mới chỉ là bước đầu. Một TCP connection có thể mang nhiều HTTP/2 streams, mỗi stream có state, buffers, headers, deadlines và response writer.

### 13.1. Những trạng thái cần phân biệt

```text
TCP/TLS connection
  → HTTP/2 preface / SETTINGS
  → Stream A: HEADERS → DATA → END_STREAM
  → Stream B: HEADERS → DATA → END_STREAM
  → Stream C: HEADERS → RST_STREAM
  → GOAWAY / close connection
```

`RST_STREAM` thường kết thúc một stream cụ thể; nó không nhất thiết yêu cầu đóng toàn bộ connection. `GOAWAY` liên quan connection-level draining. Nếu application cứ đóng TCP socket cho mọi lỗi request hoặc mọi RST_STREAM thì sẽ làm hại các streams khác.

### 13.2. Các SETTINGS và giới hạn quan trọng

| Tài nguyên/cấu hình | Tác dụng |
| --- | --- |
| `SETTINGS_MAX_CONCURRENT_STREAMS` | Giới hạn số stream đồng thời do peer khởi tạo |
| `SETTINGS_MAX_HEADER_LIST_SIZE` | Giới hạn tổng kích thước header list theo protocol semantics |
| `SETTINGS_HEADER_TABLE_SIZE` | Giới hạn state của HPACK dynamic table |
| `SETTINGS_INITIAL_WINDOW_SIZE` | Điều tiết per-stream flow-control window |
| `SETTINGS_MAX_FRAME_SIZE` | Giới hạn kích thước payload của một HTTP/2 frame |
| Connection flow-control window | Giới hạn tổng DATA bytes chưa được consumed |
| Application max request bytes | Chặn body nhiều DATA frames nhưng tổng quá lớn |
| Per-stream deadlines | Ngăn long-lived stream giữ state vô hạn |
| Per-connection/tenant quotas | Ngăn nhiều stream/channel đồng thời chiếm resource |

Các SETTINGS có directionality, default values và wire semantics theo HTTP/2 specification; không lấy một con số đặt cho stream rồi suy rằng đã cap toàn connection. Hãy kiểm tra API setter của `Http2Settings`, codec builder và HTTP/2 frame listener trong đúng Netty release.

### 13.3. HPACK và header memory

HTTP/2 dùng **HPACK** để nén header fields. HPACK không phải nén HTTP response body như gzip, và cũng không tương đương `Content-Encoding`. Một peer có thể tạo headers kích thước/độ sâu đáng kể, do vậy cần header-list size limit, dynamic table limit và parsing CPU budget.

Không cho phép một HTTP/2 request có hàng nghìn headers hoặc giá trị cực lớn chỉ vì body `Content-Length` bằng 0. Header parse limits phải được kiểm tra trước khi chuyển sang handler nghiệp vụ.

### 13.4. Stream flow control khác Channel.isWritable

HTTP/2 có **flow control cho DATA frames theo stream và connection**. `Channel.isWritable()` phản ánh pressure của Netty Channel/outbound buffer, nhưng không thay thế hoàn toàn HTTP/2 stream windows hoặc application demand.

Nếu consumer chưa xử lý DATA, đừng lập tức mở rộng/acknowledge window một cách vô hạn rồi tiếp tục cấp phát buffer. Kết hợp:
- Quota DATA bytes per stream và toàn connection.
- Bounded business executor / reactive demand.
- Backpressure từ người nhận xuống HTTP/2 stream producer.
- Outbound writability và flow-control window.
- Deadline, cancellation và RST_STREAM khi bỏ stream.

### 13.5. HTTP/2 streams không phải TCP sockets riêng

`Http2MultiplexHandler` có thể biểu diễn từng stream qua child stream Channel. Nhưng N streams cùng chia sẻ một TCP connection và nhiều tài nguyên connection-level, nên **per-stream limit không thể thay thế per-connection/global limit**.

Ví dụ:

```text
100 streams trên một connection
  × 64 KiB app buffers / stream
  = 6.25 MiB logical buffers / connection

1000 connections tương tự
  = khoảng 6.1 GiB logical buffers
```

Đây là ước lượng minh họa; còn allocator, TLS, HPACK và queued tasks. Chỉ dùng `MAX_CONCURRENT_STREAMS` mà không cap decoded body/global bytes vẫn có nguy cơ OOM.

## 14. WebSocket over HTTP/2: kiểm tra RFC 8441 thực sự được bật

HTTP/1.1 WebSocket thường dùng `Upgrade: websocket`, nhưng WebSocket trên HTTP/2 sử dụng **extended CONNECT** theo RFC 8441. Không thể chỉ gắn `WebSocketServerProtocolHandler` cho HTTP/1.1 vào HTTP/2 stream rồi khẳng định RFC 8441 tự hoạt động.

### 14.1. Điều kiện bắt buộc cần xác minh

1. HTTP/2 connection được thiết lập đúng.
2. Peer quảng bá `SETTINGS_ENABLE_CONNECT_PROTOCOL` theo RFC 8441 trước khi sử dụng extended CONNECT.
3. Library/handler thực sự parse và tạo extended CONNECT với `:protocol` phù hợp, không chỉ HEADERS thường.
4. Dòng WebSocket frames được truyền đúng trên HTTP/2 stream sau handshake.
5. Origin/authentication, masking theo ứng dụng giao thức, fragmentation, close handshake và flow control được xử lý đúng.
6. Proxy/ingress không strip hoặc từ chối extended CONNECT.
7. Client và server đều hỗ trợ cùng extension; không phải mọi browser/proxy/library đồng đều.

### 14.2. Test handshake extension chứ không chỉ HTTP/2

Một test chỉ kiểm tra ALPN `h2` rồi GET `/health` thành công **không chứng minh WebSocket over H2**. Phải tạo extended CONNECT thật và xác minh giao tiếp hai chiều, stream close, invalid handshake, flow-control pressure, proxy compatibility.

### 14.3. Fallback khi peer không có extension

Nếu ứng dụng cần WebSocket và client chỉ hỗ trợ HTTP/1.1 Upgrade, hệ thống có thể có endpoint h1 WebSocket riêng khi policy cho phép. Không tự biến HTTP/2 request thường thành WebSocket hoặc âm thầm hạ cấp bảo mật. Với extension bắt buộc, fail rõ ràng thay vì giả lập kết nối không tương thích.

## 15. gRPC trên HTTP/2: có frame codec chưa phải có gRPC

gRPC thường sử dụng HTTP/2 như transport, nhưng nó thêm application contract: service/method paths, message framing, serialization (thường protobuf), metadata, deadline, status và trailers.

Một request gRPC hợp lệ không chỉ là `POST` với một HTTP/2 DATA frame. Cần:
- gRPC method routing và content-type (ví dụ `application/grpc`).
- Message framing (compressed flag + length + serialized message).
- gRPC compression negotiation nếu sử dụng, **khác** HTTP `Content-Encoding` tùy giao thức.
- `grpc-status` trong trailing metadata.
- Deadline, cancellation và stream resets.
- Flow-control và backpressure tương thích message consumer.
- TLS/ALPN hoặc h2c theo contract deployment.

### 15.1. grpc-netty và grpc-netty-shaded

Nếu dùng gRPC Java, phân biệt:

| Loại | Hệ quả |
| --- | --- |
| `grpc-netty` | Dùng Netty unshaded; cần quản lý version compatibility với các module Netty còn lại |
| `grpc-netty-shaded` | Netty được relocate; không coi classes trong package shaded là cùng type với classes unshaded |

Đừng truyền một `io.netty.channel.ChannelHandler` từ application vào pipeline nội bộ dùng relocated Netty classes mà không có adapter/hợp đồng hỗ trợ. Kiểm tra dependency graph và gRPC release notes trước khi chọn cách tích hợp.

### 15.2. “Cùng nói HTTP/2” chưa đủ liên thông

Một client HTTP/2 generic có thể gửi HEADERS/DATA đến Netty, nhưng không tự hiểu protobuf messages, gRPC status/trailers. Interoperability phải test bằng gRPC client/service stub hoặc conformance tool phù hợp, không chỉ curl `--http2`.

## 16. HTTP/3 và QUIC: mô-đun, transport và mức trưởng thành riêng

HTTP/3 là giao thức sử dụng **QUIC trên UDP** với TLS 1.3 tích hợp và ALPN (thường là `h3`). Nó không phải một cấu hình khác của `Http2FrameCodec`.

### 16.1. Tại sao HTTP/3 cần đường kiểm tra riêng?

```text
HTTP/2 over TLS:
  TCP socket
    → TLS (ALPN h2)
    → HTTP/2 frame codec
    → HTTP/2 streams

HTTP/3:
  UDP socket
    → QUIC stack (TLS 1.3, streams, congestion)
    → HTTP/3 codec (QPACK, control streams, etc.)
    → HTTP/3 request streams
```

HTTP/2 dùng HPACK cho headers, HTTP/3 dùng QPACK. HTTP/2 SETTINGS và HTTP/3 SETTINGS không thể coi là cùng một byte format. QUIC stream handling khác TCP HTTP/2 stream framing.

### 16.2. Các artifact được kiểm theo release riêng

Trong hệ sinh thái Netty có các dự án/artefact QUIC và HTTP/3 ở dạng incubator trong một số dòng phát hành, chẳng hạn `netty-incubator-codec-quic` và `netty-incubator-codec-http3`. **Không mặc định** chúng có cùng số version, mức ổn định hoặc classifier của các module Netty 4.1.x thông thường.

Trước khi bật HTTP/3:

- Xem compatibility matrix chính thức của codec QUIC/HTTP3 với Netty release đã chọn.
- Xác nhận native libraries/architecture/OS và TLS 1.3 capability.
- Kiểm tra server/client support, ALPN `h3`, certificate/trust/SNI.
- Xác minh HTTP/3 control streams, SETTINGS, QPACK limits và request streams.
- Kiểm tra UDP policy, NAT/firewall, MTU, retransmission, congestion/backpressure.
- Có phương án dự phòng HTTP/2/HTTP/1.1 **theo contract**, không giả định mạng nào cũng cho UDP.
- Benchmark và fault-test trên hệ thống triển khai.

### 16.3. Quản lý Alt-Svc và fallback

Một HTTP service có thể quảng bá HTTP/3 availability bằng `Alt-Svc` hoặc cơ chế discovery tương ứng. Tuy nhiên, một header quảng bá `h3` không chứng minh HTTP/3 UDP endpoint thực sự reachable. Đừng quảng bá production capability chưa được triển khai/giám sát; nếu UDP bị chặn cần fallback phù hợp với client và policy.

### 16.4. Không tự đồng nhất sự hiện diện của class với support

Nếu một incubator jar có mặt nhưng binary native không load, kết quả thực tế vẫn là **không chạy được**. Nếu handshake QUIC thành công nhưng HTTP/3 codec chưa tương thích version, chưa thể coi là hỗ trợ HTTP/3. Hệ thống nên phân loại rõ “experimental” hoặc “disabled” cho đến khi qua conformance và load tests.

## 17. Quyết định bật tính năng: fail-fast, fallback và rollback

Một thiết kế an toàn tách hai loại quyết định:

1. **Startup capability gate:** runtime có những thành phần tối thiểu không? Ví dụ module HTTP/2 và ALPN.
2. **Per-connection negotiation:** client/server thực sự thống nhất protocol gì? Ví dụ chọn `h2` hay `http/1.1`.

### 17.1. Các mode rõ nghĩa

| Mode | Hành vi |
| --- | --- |
| `DISABLED` | Không quảng bá hoặc khởi tạo feature |
| `PREFERRED` | Thử feature, fallback qua protocol khác **được phép** |
| `REQUIRED` | Không có module/transport/negotiation ⇒ fail rõ, không hạ cấp ngầm |
| `EXPERIMENTAL` | Chỉ bật cho cohort/lab, dùng metrics và guardrails |
| `CANARY` | Bật có giới hạn cho subset traffic, có nút rollback |

Không nên ghép một biến `http2Enabled=true` với cơ chế “tự fallback bất kể feature đang cần” vì sẽ tạo bất ngờ khi client gRPC hoặc streaming protocol không tương thích HTTP/1.1.

### 17.2. Pseudocode cho capability contract

```java
enum Mode {
    DISABLED, PREFERRED, REQUIRED
}

final class CapabilityDecision {
    final boolean codecAvailable;
    final boolean tlsAlpnAvailable;
    final boolean transportAvailable;

    CapabilityDecision(
            boolean codecAvailable,
            boolean tlsAlpnAvailable,
            boolean transportAvailable) {
        this.codecAvailable = codecAvailable;
        this.tlsAlpnAvailable = tlsAlpnAvailable;
        this.transportAvailable = transportAvailable;
    }

    boolean canServeH2() {
        return codecAvailable
            && tlsAlpnAvailable
            && transportAvailable;
    }

    void verify(Mode mode) {
        if (mode == Mode.REQUIRED && !canServeH2()) {
            throw new IllegalStateException(
                "HTTP/2 required but capability missing");
        }
    }
}
```

Pseudocode chỉ kiểm tra local capability của HTTPS h2; production còn phải test TLS provider actual handshake, cert/trust, ALPN outcome, security limits và các extensions bắt buộc. Không dùng `transportAvailable` chung chung nếu bạn không biết đó là TCP NIO, native TCP hay QUIC UDP.

### 17.3. Rollback không được biến thành protocol confusion

Nếu đang chạy HTTP/2 mà codec gặp lỗi connection, đừng lấy các byte HTTP/2 còn trong socket để parse lại như HTTP/1.1 nhằm “cứu” request; chúng là wire protocols khác nhau. Fallback phải xảy ra **trong negotiation** hoặc kết nối mới, không bằng tự đoán lại parser giữa một stream đã bị hỏng.

### 17.4. Feature flag và deployment

Một rollout có thể:
1. Giữ HTTP/1.1 làm baseline.
2. Bật capability probe và metrics nhưng chưa cho traffic h2.
3. Bật h2 trong canary (TLS/ALPN) với giới hạn số connections.
4. Tăng tải nếu handshake, status, latency, stream resets và memory ổn định.
5. Bật extension như gRPC/WebSocket CONNECT chỉ sau khi qua test riêng.
6. Có công tắc dừng quảng bá h2, drain sessions và rollback routing khi cần.

Không tắt protocol đột ngột mà bỏ qua requests/streams đang mở. Sử dụng graceful shutdown và semantics như GOAWAY cho HTTP/2 khi phù hợp.


## 18. EmbeddedChannel: smoke test module và pipeline HTTP/2

`EmbeddedChannel` cho phép khởi tạo Netty handlers không mở cổng TCP thật. Đây là bước xác minh tốt cho **API/codec wiring** trước integration test. Tuy nhiên nó **không** thay thế TLS handshake, ALPN, TCP transport, h2c upgrade hoặc HTTP/2 frame interoperability end-to-end.

### 18.1. Mã Http2PipelineSmokeTest.java

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http2.Http2FrameCodec;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.codec.http2.Http2MultiplexHandler;
import io.netty.handler.codec.http2.Http2StreamFrameToHttpObjectCodec;

public final class Http2PipelineSmokeTest {
    public static void main(String[] args) {
        EmbeddedChannel connection = new EmbeddedChannel(
            Http2FrameCodecBuilder.forServer().build(),
            new Http2MultiplexHandler(
                new ChannelInitializer<Channel>() {
                    @Override
                    protected void initChannel(Channel stream) {
                        stream.pipeline()
                            .addLast("convert",
                                new Http2StreamFrameToHttpObjectCodec(
                                    true))
                            .addLast("aggregate",
                                new HttpObjectAggregator(8192));
                    }
                }));

        try {
            if (connection.pipeline()
                    .get(Http2FrameCodec.class) == null) {
                throw new AssertionError(
                    "Missing HTTP/2 frame codec");
            }

            connection.runPendingTasks();

            // Kiểm tra API/cấu trúc pipeline, KHÔNG phải
            // bằng chứng HTTP/2 request đã xử lý thành công.
            System.out.println("HTTP/2 pipeline constructed");
        } finally {
            // Release các frames/buffers thử nghiệm còn lại.
            connection.finishAndReleaseAll();
        }
    }
}
```

### 18.2. Smoke test này chứng minh gì?

- Có thể load và khởi tạo `Http2FrameCodecBuilder`/`Http2MultiplexHandler` trên classpath thực tế.
- Handler HTTP/2 được gắn lên `EmbeddedChannel`.
- Pipeline per-stream có converter và aggregator được cấu hình trong initializer.
- Test giải phóng messages còn trong queue khi kết thúc.

Nó **không chứng minh**:
- TLS hoặc ALPN hỗ trợ `h2`.
- Client gửi HTTP/2 preface/SETTINGS hợp lệ và server decode được.
- WebSocket extended CONNECT hoặc gRPC hoạt động.
- Nhiều streams flow control đúng.
- Native transport có thể register socket trên OS đích.

### 18.3. Những test nâng cao nên thêm

Một bộ HTTP/2 frame-level test thực sự nên dùng **hai endpoint codec** (client/server), trao đổi các `ByteBuf` outbound giữa hai `EmbeddedChannel` và mô phỏng:

1. Client gửi HTTP/2 connection preface/SETTINGS.
2. Server đáp SETTINGS, hai phía ACK theo protocol.
3. Client tạo HEADERS trên stream hợp lệ, gửi DATA có END_STREAM.
4. Server nhận stream, trả HEADERS và DATA.
5. Client nhận response trên đúng stream.
6. Tạo đồng thời 2–3 streams, response hoàn thành đảo thứ tự nhưng không nhầm stream ID.
7. Gửi `RST_STREAM` cho một stream, xác nhận stream khác tiếp tục.
8. Tạo header vượt limit và kiểm tra protocol error/cleanup.
9. Khi flow-control window hết, không tiếp tục sinh output vô hạn.
10. GOAWAY giúp connection drain đúng, không mở stream mới trái protocol.

Việc trao đổi bytes phải dựa trên Netty handler semantics của phiên bản lựa chọn; không tự tạo bytes HTTP/2 tùy tiện rồi coi frame hợp lệ. `finishAndReleaseAll` chỉ giải phóng queued messages của test, không thay thế owner cleanup cho buffers đã được lấy ra từ queue.

## 19. Kế hoạch integration test và interoperability

Codec-level test chỉ là bước đầu. Đối với một feature được bật qua TLS, CI cần kiểm tra **kết nối thật** với JDK/OS và các client hiện diện trong hệ thống.

### 19.1. Ma trận test theo giao thức

| Kịch bản | Môi trường | Kết quả cần assert |
| --- | --- | --- |
| HTTPS h2 thành công | TLS/ALPN client có HTTP/2 | Selected `h2`, request/response hợp lệ |
| HTTPS HTTP/1.1 fallback | Client chỉ hỗ trợ HTTP/1.1 | Response đúng khi policy cho phép |
| H2 required nhưng peer chỉ H1 | Client/server config bắt buộc | Fail rõ, không gửi request nhầm |
| Certificate sai hostname/trust | Client production verifier | TLS fail, không bỏ verification |
| Native unavailable | Linux/macOS artifact thiếu | Fail-fast hoặc NIO fallback theo mode |
| Version mismatch | Runtime classpath có conflict | Báo rõ dependency issue, không silently ignore |
| HTTP/2 SETTINGS mismatch | Test peer giới hạn thấp | Application tôn trọng giới hạn/không OOM |
| Nhiều concurrent streams | HTTP/2 client thực | Data đúng stream, không starvation |
| Stream cancellation | Một stream RST | Các streams còn lại không bị đóng nhầm |
| GOAWAY/drain | Rolling deploy/shutdown | Đang chạy có deadline và cleanup |
| h2c prior knowledge | Cleartext endpoint chuyên biệt | Preface/SETTINGS hợp lệ |
| h2c Upgrade | HTTP/1.1 Upgrade endpoint | Upgrade đúng, không parser desync |
| WebSocket RFC 8441 | Peer extension-aware | SETTINGS + extended CONNECT + bidirectional data |
| gRPC | gRPC client/stub | Metadata, trailers, deadlines, streaming và status |
| HTTP/3 | QUIC/HTTP3 client | Handshake `h3` và request streams thật |
| Proxy/CDN | Đường mạng production-like | Mỗi hop dùng protocol đã kỳ vọng |
| Backpressure/load | Slow client/large bodies | CPU/memory/queues trong giới hạn |
| Unsupported extension | Peer không quảng bá capability | Không phát extension trái hợp đồng |

### 19.2. Tách compatibility test theo môi trường

Cấu hình CI có thể chia:

```text
Job A: Pure Java NIO + JDK TLS, HTTP/1.1/h2
Job B: Linux native Epoll (nếu mục tiêu production)
Job C: macOS/KQueue (nếu là platform target)
Job D: h2c prior knowledge + Upgrade
Job E: Proxy/ingress interoperability
Job F: gRPC / WebSocket extended CONNECT
Job G: QUIC/HTTP3 native (khi feature được bật)
```

Đừng kết luận Epoll/KQueue hoạt động chỉ vì `NioEventLoopGroup` đã pass trong CI. Nếu HTTP/3 là experimental, tách job và feature flag để không vô tình tăng phạm vi phụ thuộc của toàn service.

### 19.3. Test bất đồng bộ không được block EventLoop

Trong test lẫn production, không gọi `ChannelFuture.sync()`, `Future.get()`, `Thread.sleep()`, JDBC blocking hay HTTP client đồng bộ từ một handler chạy trên EventLoop. Dùng listeners/`CompletableFuture` được quản lý đúng hoặc bounded executor.

Khi dùng `EmbeddedChannel`, chạy pending/scheduled tasks bằng test harness; không tạo test timing phụ thuộc sleep ngẫu nhiên. Đo latency và queue wait trong integration test riêng.

## 20. Bảo mật và bảo vệ tài nguyên trước khi bật HTTP/2 extension

Một ứng dụng mới chỉ hỗ trợ HTTP/1.1 có thể gặp profile tải khác sau khi bật multiplexing: ít TCP connections hơn, nhưng **nhiều streams hơn trên một connection**. Điều đó thay đổi điểm tập trung tài nguyên và failure domains.

### 20.1. Các giới hạn tối thiểu

- Connection cap theo server, account và tenant.
- HTTP/2 concurrent stream cap.
- Header-list size và HPACK table budget.
- Frame size và tổng DATA bytes per stream.
- Per-connection/global in-flight decoded bytes.
- Business executor threads + bounded queue; không để `CallerRunsPolicy` block EventLoop.
- Per-stream deadline, request body deadline và idle/keep-alive policy.
- TLS handshake timeout, cipher/protocol policy và certificate verification.
- RST_STREAM/GOAWAY/PING/SETTINGS rate budget theo threat model.
- Outbound pending bytes và HTTP/2 flow-control windows.
- Metrics để phát hiện stream reset floods, queue saturation và slow consumers.

### 20.2. Rapid reset và frame-level abuse

Một peer có thể mở/đóng nhiều streams nhanh chóng hoặc gửi frames/headers bất thường để tạo CPU/churn. Chỉ giới hạn số streams **đang mở** không tự giới hạn số lần mở streams mỗi giây.

Vì vậy cần kiểm tra bản vá security của Netty/proxy, giới hạn rates phù hợp, xử lý reset/invalid frames và giám sát hoạt động bất thường. Không tự tìm cách “cải thiện hiệu năng” bằng cách vô hiệu các validations trong codec.

### 20.3. H2C và ranh giới tin cậy

Không mở một h2c endpoint public chỉ vì dữ liệu có thể “được TLS terminate ở proxy” nếu đường đi thực tế còn những đoạn không được bảo vệ hoặc không xác thực. Xác định rõ:
- Client → ingress: TLS gì, ALPN gì?
- Ingress → backend: HTTP/1.1, h2, h2c hay gRPC?
- Ai thực hiện authorization, client identity và rate limits?
- Header nào được tin từ proxy? Có được client giả mạo không?
- Đường fallback có thay đổi các security controls không?

### 20.4. Reference counting qua stream/channel

HTTP/2 DATA frames mang `ByteBuf` và có ownership. Khi đưa buffer sang worker async:

```java
// SKELETON: giả sử data là ByteBuf từ frame inbound.
int n = data.readableBytes();
if (!reserveBytesForStream(n)) {
    rejectStream();
    return;
}

byte[] snapshot = new byte[n];
data.getBytes(data.readerIndex(), snapshot);

// Sau callback, inbound frame có thể được release.
// Worker chỉ dùng snapshot; trả reservation đúng một lần.
submitBounded(snapshot);
```

Các phương thức `reserveBytesForStream`, `rejectStream`, `submitBounded` là điểm mở rộng của ứng dụng, không có sẵn trong Netty. Nếu chọn `retain()` thay cho snapshot, phải định nghĩa owner release đúng cho success, failure, cancellation, RST_STREAM và connection close.

### 20.5. SETTINGS và HTTP/2 không thay thế authorization

MAX_CONCURRENT_STREAMS chỉ hạn chế khả năng tạo stream, không kiểm soát người dùng có quyền gọi API nào. Header validation, authentication, authorization, content validation, tenant quotas và audit vẫn là trách nhiệm ứng dụng/gateway.

## 21. Telemetry: làm sao biết feature đang hoạt động thật?

Ngoài log `feature.enabled=true`, cần metrics của **negotiation và data path**:

| Metric | Ý nghĩa |
| --- | --- |
| `tls_handshake_total{result=...}` | TLS success/failure |
| `alpn_selected_total{protocol=...}` | Số kết nối thật chọn h2/h1 |
| `http2_connection_active` | Số HTTP/2 connections |
| `http2_stream_active` | Streams đang mở |
| `http2_stream_open_total` | Tốc độ mở streams |
| `http2_rst_stream_total` | Stream resets theo reason/class |
| `http2_goaway_total` | Connection drain/error |
| `http2_header_list_rejected_total` | Oversized/invalid headers |
| `http2_inflight_data_bytes` | DATA bytes đang được ứng dụng giữ |
| `http2_flow_control_stall_seconds` | Thời gian thiếu credit/writable |
| `http2_frame_decode_errors_total` | Malformed/unsupported frames |
| `http2_request_latency_seconds` | Latency theo route/operation |
| `transport_selected_total{family=...}` | NIO/Epoll/KQueue usage |
| `http3_quic_handshake_total` | QUIC/HTTP3 capability thật |
| `feature_fallback_total{from=...,to=...}` | Fallback theo policy |
| `feature_startup_rejected_total` | Fail-fast vì thiếu capability |

Tách `h2`, `h2c` và `h3` trong telemetry. Không gộp mọi giao thức thành `http2=true` vì lỗi ALPN và lỗi QUIC có cách khắc phục khác nhau.

### 21.1. Cardinality và dữ liệu nhạy cảm

Dùng label có cardinality thấp: protocol, transport, error class, route template, status class. Không dùng từng stream ID, request ID, IP, token hoặc raw path làm label time-series. Log có correlation ID được kiểm soát và không ghi raw body/headers chứa bí mật.

### 21.2. Các tín hiệu rollback

Nên có rollback khi:
- Tỷ lệ ALPN mismatch tăng mạnh so với baseline.
- TLS handshake failures tăng sau khi bật h2.
- RST_STREAM/GOAWAY bất thường.
- Stream latency p99 và queue wait tăng.
- HPACK/decoded bytes và direct memory tăng không hội tụ.
- Proxy chỉ hỗ trợ h1 ở backend, gây reset/502.
- HTTP/3 UDP bị chặn trên phần lớn đường mạng hoặc native crashes.

Quyết định rollback nên dựa trên SLO/baseline có số đo, không chỉ phát hiện một lỗi đơn lẻ trong môi trường lab.

## 22. Chẩn đoán sự cố thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `NoClassDefFoundError: ...http2...` | Thiếu codec hoặc sai packaging | Runtime classpath/dependency graph |
| `NoSuchMethodError` trên Netty class | Trộn versions | BOM, dependency resolution, shaded jars |
| Native Epoll/KQueue unavailable | OS/classifier/native library không khớp | `isAvailable()`, nguyên nhân runtime |
| TLS thành công nhưng chọn http/1.1 | Peer không offer h2 / ALPN config | ClientHello, provider, ALPN logs |
| TLS handshake thất bại | Cert/trust/cipher/provider | TLS stack diagnostics |
| h2 preface bị coi là HTTP/1.1 | Sai protocol selection | ALPN/h2c routing, decoder ordering |
| `PROTOCOL_ERROR` sau negotiation | Framing/SETTINGS/headers sai | HTTP/2 frame logs và conformance tests |
| HEADERS hợp lệ nhưng không thấy application request | Thiếu stream routing/converter | Multiplex handler, stream initializer |
| Một stream bị reset kéo theo cả connection | Cleanup scope sai | RST_STREAM vs GOAWAY policy |
| P99 cao dù h2 multiplex | EventLoop block, windows/queues | Profiling, flow-control metrics |
| Memory tăng theo số streams | Không giới hạn decoded ByteBuf/business state | Stream/global byte quotas |
| h2c Upgrade không hoạt động | Endpoint chỉ support prior knowledge | Upgrade handler order, request headers |
| WebSocket h2 không hoạt động | Thiếu RFC 8441/SETTINGS support | Extended CONNECT handshake tests |
| gRPC nhận HTTP/2 200 nhưng client lỗi | Không đúng gRPC framing/trailers | gRPC library/status metadata |
| HTTP/3 class hiện diện nhưng không chạy | QUIC/native/UDP/ALPN h3 thiếu | QUIC runtime/OS/firewall tests |
| Client thấy 502 sau proxy | Giao thức từng hop khác kỳ vọng | Ingress/upstream protocol settings |
| Security scanner báo CVE codec | Release chưa được vá | Vendor security advisory và upgrade plan |

### 22.1. Tách ba kiểu lỗi quan trọng

```text
Dependency failure:
  class không có / linkage sai
  → giải quyết build/runtime artifacts

Negotiation failure:
  TLS/ALPN/h2c/QUIC chưa đồng ý protocol
  → giải quyết endpoint/peer/provider configuration

Protocol/data failure:
  HEADERS/DATA/flow-control/extension không đúng
  → giải quyết codec logic, limits, application semantics
```

Không dùng một handler `exceptionCaught` chung để ghi mọi lỗi là “Network disconnected”; thông tin này không đủ để biết có nên rollback feature, đổi provider hay sửa stream handler.

## 23. Checklist trước khi bật một giao thức mới

Bảng sau dùng làm mẫu đánh giá/review. Cột “bằng chứng” nên được điền bằng kết quả test, deployment manifest hoặc runbook; không chỉ là “đã xem”.

| Hạng mục | Câu hỏi PASS/FAIL | Bằng chứng mong đợi |
| --- | --- | --- |
| Protocol contract | H2 TLS, h2c hay H3? Fallback ra sao? | Tài liệu endpoint + mode |
| Dependency | Các module cần thiết có ở runtime không? | Resolved dependency tree/image |
| Version | Netty modules tương thích với nhau không? | BOM + compatibility review |
| Native | OS/arch/classifier phù hợp không? | Availability probe trên target |
| TLS | ALPN, cert, trust, cipher policy đúng? | TLS integration test |
| Handshake | Peer thực sự chọn protocol mong muốn? | ALPN/Upgrade/QUIC traces |
| Codec | Decode/encode HEADERS/DATA chính xác? | Frame-level tests |
| Streams | Multiplex/reset/GOAWAY hoạt động? | Concurrent stream tests |
| Extension | Peer quảng bá và thực hiện extension? | Feature-specific interop test |
| Memory | Có stream/connection/global quota? | Load/invariant tests |
| CPU | Không block EventLoop? | Profiling + executor metrics |
| Security | Có parser limits, DoS mitigations, auth? | Threat review + negative tests |
| Observability | Có counters cho selected protocol/errors? | Dashboard/alerts |
| Deployment | Proxy/network chấp nhận protocol? | End-to-end test |
| Rollback | Có cách disable/drain khi lỗi? | Runbook + thử canary rollback |

### 23.1. Mẫu quyết định kiến trúc

```text
Feature: HTTPS HTTP/2 server endpoint /api
Required: false (preferred with HTTP/1.1 fallback)
Netty family: validated 4.1.x release
HTTP/2 module: netty-codec-http2, present
TCP transport: NIO on all targets
TLS provider: JDK, ALPN probe PASS
ALPN offered: h2, http/1.1
ALPN live test: h2 PASS, HTTP/1.1 PASS
Extended CONNECT: DISABLED
HTTP/3/QUIC: DISABLED
Stream limits: configured + verified
Memory/CPU quotas: configured + measured
Proxy interoperability: PASS
Canary size: controlled
Rollback path: disable h2 advertisement; drain connections
Decision: ENABLE CANARY ONLY
```

Các giá trị chỉ là ví dụ để người học hiểu **hình thức bằng chứng**, không phải khẳng định về workspace hoặc deployment thật. Khi cần `h2-only`, mode phải là REQUIRED và không có fallback HTTP/1.1.

### 23.2. Khi nào trả BLOCKER thay vì tự chọn protocol khác?

Trong vận hành thực tế, cần chặn enable nếu:
- Module/protocol runtime bắt buộc thiếu.
- ALPN/handshake không thể xác minh.
- Có xung đột dependency hoặc native crash.
- Feature extension không có implementation đã kiểm tra.
- Chưa xác định được limits cho traffic public.
- Không có đường rollback cho thay đổi có rủi ro cao.

Đó là blocker của **rollout protocol**, khác với trạng thái hoàn tất **bài Markdown** trong quy trình tạo nội dung.

## 24. Những sai lầm thường gặp khi thêm mở rộng

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ thêm `netty-codec-http2` rồi gọi đó là HTTP/2 server | Thiếu negotiation/stream handler | Kiểm tra ALPN, frame codec, multiplex |
| Gắn `HttpServerCodec` cho binary HTTP/2 | Parse sai frame/preface | Chọn pipeline theo protocol |
| Coi Epoll là điều kiện bắt buộc để hỗ trợ h2 | Bỏ lỡ NIO/JDK capability | Tách transport và TLS/protocol |
| Ghép NioEventLoopGroup với EpollSocketChannel | Registration error | Group/Channel cùng family |
| Coi OpenSSL là cách duy nhất có ALPN | Đưa native dependency thừa | Kiểm tra JDK TLS ALPN thật |
| Tin rằng ALPN chọn h2 là request đã chạy | Bỏ qua SETTINGS/stream tests | Integration H2 data path |
| Dùng h2c Upgrade handler cho prior knowledge mà không test | Sai handshake | Test hai h2c modes riêng |
| Coi HTTP/3 là HTTP/2 qua UDP | Wire format sai hoàn toàn | QUIC + HTTP/3 stack |
| Dùng incubator codec nhưng không khóa compatibility | Runtime/crash không dự đoán | Pin version + native classifier |
| Trộn grpc-netty-shaded với unshaded types | Class incompatibility | Phân biệt dependency packaging |
| Coi WebSocket h1 Upgrade là RFC 8441 | Extended CONNECT thất bại | Kiểm tra SETTINGS và handler |
| Bỏ qua SETTINGS/HPACK limits | Header CPU/memory attack | Layered protocol limits |
| Chỉ cap per-stream, không cap connection/global | Nhiều streams gây OOM | Per-stream + connection + global budgets |
| Chặn EventLoop khi xử lý nhiều H2 streams | Head-of-line ở EventLoop | Bounded offload, async callbacks |
| Close toàn connection cho mọi RST_STREAM | Ảnh hưởng stream khác | Phân biệt stream-level/connection-level |
| Silent fallback dù h2 required | Phá contract gRPC/streaming | REQUIRED fail-fast |
| Dùng `curl -k` trong production | Mất certificate verification | Chỉ lab, production dùng trust |
| Không test qua proxy | Backend h1 dù client h2 | Test protocol từng hop |
| Chỉ test EmbeddedChannel | Không thấy TLS/network/native issues | Test socket TLS/ALPN thực |
| Không đo ALPN outcome | Không biết feature có được dùng | Metrics selected protocols |
| Bật server push mặc định | Không tương thích/không lợi ích | Đánh giá peer support và UX |
| Không có rollback/drain | Mất requests khi disable | Canary + GOAWAY/shutdown policy |

## 25. Bài tập thực hành

**Bài 1 — Lập danh sách module.** Với một server Netty chỉ có `netty-codec-http` và `netty-handler`, xác định những thiếu sót để hỗ trợ h2. Phân biệt dependency cần thêm với cấu hình pipeline cần đổi.

**Bài 2 — Ba protocol contracts.** Viết mô tả endpoint cho HTTPS h2, h2c prior knowledge và h2c HTTP/1.1 Upgrade. Nêu rõ bytes đầu tiên/negotiation tương ứng.

**Bài 3 — Dependency alignment.** Dùng Maven BOM hoặc Gradle platform trong dự án thử nghiệm. Quan sát resolved graph và giải thích vì sao compile version khác runtime version có thể tạo `NoSuchMethodError`.

**Bài 4 — Native compatibility.** Chạy `CapabilityProbe` trên Linux và OS khác. Giải thích vì sao Epoll không available không tự phủ định HTTP/2 trên Java NIO.

**Bài 5 — JDK ALPN.** Dùng `SslProvider.isAlpnSupported(SslProvider.JDK)` và một TLS handshake loopback, so sánh provider capability với selected ALPN thực tế.

**Bài 6 — ALPN fallback.** Cấu hình server chấp nhận h2 và HTTP/1.1. Thử hai client tương ứng; ghi response protocol và xác minh route `/health` hoạt động.

**Bài 7 — h2-only.** Chuyển chính sách sang REQUIRED, gửi client chỉ hỗ trợ HTTP/1.1. Chứng minh hệ thống fail rõ ràng và không tạo successful fake response.

**Bài 8 — HTTP/2 pipeline.** Khởi tạo `Http2FrameCodecBuilder.forServer()` + `Http2MultiplexHandler`. Tạo test request có HEADERS/DATA và phản hồi bằng stream channel tương ứng.

**Bài 9 — h2c modes.** Thử endpoint prior knowledge và endpoint Upgrade riêng, kiểm tra khả năng hoặc giới hạn hỗ trợ của Netty version đang dùng.

**Bài 10 — Flow control.** Tạo hai HTTP/2 streams, một downstream đọc rất chậm và một downstream nhanh. Đo per-stream/connection window, pending bytes và fairness.

**Bài 11 — HPACK/header limits.** Gửi một header list vượt configured bound. Đảm bảo bị từ chối theo policy mà không tạo body/application state vô hạn.

**Bài 12 — Stream reset.** Hủy stream A bằng RST_STREAM, để stream B tiếp tục. Assert chỉ tài nguyên của A được cleanup.

**Bài 13 — Graceful GOAWAY.** Khi server đang drain, thông báo GOAWAY và chờ active streams trong deadline trước khi đóng connection. Test không mở thêm stream trái policy.

**Bài 14 — WebSocket extended CONNECT.** Lập checklist RFC 8441, bao gồm SETTINGS enable và proxy support. Chỉ claim hỗ trợ khi extended CONNECT thật đã test thành công.

**Bài 15 — gRPC.** Tạo một gRPC service dùng gRPC Java. Xác định vai trò HTTP/2 transport so với status/trailers, protobuf và deadlines của gRPC.

**Bài 16 — HTTP/3 readiness.** Xác minh QUIC/HTTP3 codec version, native artifact, TLS 1.3, ALPN h3 và đường UDP trên môi trường mục tiêu. Soạn rollout plan có fallback và đo handshake failures.

**Bài 17 — Security review.** Liệt kê DoS threats của HTTP/2 như high stream churn, header compression abuse, PING floods và slow consumers; ghép mỗi threat với quota/metric cụ thể.

**Bài 18 — Version conflict.** Mô phỏng dependency graph có hai version Netty khác nhau trong lab; giải thích cách xác định nguyên nhân và sửa tại nguồn, thay vì bắt `LinkageError` rồi bỏ qua.

**Bài 19 — Proxy hops.** Client thương lượng h2 với reverse proxy, proxy gửi HTTP/1.1 tới backend. Ghi rõ protocol ở từng hop và giải thích backend vì sao không nhận binary HTTP/2 frames.

**Bài 20 — Canary và rollback.** Viết ADR theo mẫu phần 23.2, định nghĩa các điều kiện rollback dựa trên ALPN, p99 latency, GOAWAY, RST_STREAM và memory. Thử disable protocol và graceful drain.

### Câu hỏi tự kiểm tra

1. Vì sao có `Http2FrameCodecBuilder` trên classpath chưa đủ để claim HTTP/2 sẵn sàng?
2. Những trục năng lực nào cần kiểm tra ngoài codec module?
3. `h2` khác `h2c` ở cơ chế khởi tạo kết nối như thế nào?
4. h2c prior knowledge khác HTTP/1.1 Upgrade ở byte sequence đầu và pipeline ra sao?
5. `ApplicationProtocolNegotiationHandler` có vai trò gì?
6. Tại sao Epoll không phải điều kiện bắt buộc cho HTTP/2?
7. Tại sao JDK TLS provider có thể hỗ trợ ALPN mà không cần OpenSSL native?
8. Vì sao một ALPN handshake thành công chưa chứng minh HEADERS/DATA hợp lệ?
9. `Http2FrameCodec` và `Http2MultiplexHandler` khác nhau ở trách nhiệm nào?
10. Một HTTP/2 stream Channel có tương đương một TCP socket không?
11. Vì sao stream-level quota không thay thế connection/global budget?
12. `SETTINGS_MAX_CONCURRENT_STREAMS` kiểm soát tài nguyên gì và chưa kiểm soát tài nguyên gì?
13. HPACK khác gzip `Content-Encoding` như thế nào?
14. `RST_STREAM` và `GOAWAY` ảnh hưởng phạm vi nào?
15. Tại sao phải kiểm tra flow-control windows ngoài `Channel.isWritable()`?
16. HTTP/2 binary codec có tự cung cấp gRPC status/trailers không?
17. WebSocket RFC 8441 yêu cầu extension negotiation gì?
18. HTTP/1.1 Upgrade WebSocket có thể thay thế extended CONNECT của HTTP/2 không?
19. Vì sao HTTP/3 cần QUIC và HTTP/3 codec riêng?
20. Incubator module có thể bị ảnh hưởng bởi những dạng version/native mismatch nào?
21. `grpc-netty-shaded` khác `grpc-netty` về classpath/types ra sao?
22. Khi nào nên fail-fast, khi nào được fallback HTTP/1.1?
23. Vì sao fallback giữa chừng trên socket đã gửi HTTP/2 frames là nguy hiểm?
24. `EmbeddedChannel` xác minh được gì và không xác minh được gì?
25. Những metrics nào chứng minh rằng production traffic thực sự sử dụng h2?
26. Nếu client h2 với proxy nhưng backend h1, chuyện đó có nghĩa backend hỗ trợ h2 không?
27. Vì sao phải kiểm tra native classifier theo OS/architecture?
28. HTTP/2 support có bắt buộc server push không?
29. Điều gì nên chặn rollout khi chưa có byte/CPU quota?
30. Làm thế nào xây một quyết định có bằng chứng trước khi bật extension ở production?

**Kết luận:** Để thêm HTTP/2 hoặc một giao thức mở rộng vào Netty, hãy bắt đầu bằng **protocol contract**, sau đó kiểm tra **dependency và version**, **transport và TLS/ALPN/QUIC**, **codec và stream semantics**, cuối cùng là **security, memory, flow control, interoperability, observability và rollback**. Không đồng nhất “có API” với “có hỗ trợ hoàn chỉnh”. NIO/Epoll/KQueue là lựa chọn I/O transport; HTTP/2 và HTTP/3 là các giao thức riêng; WebSocket extended CONNECT hay gRPC có hợp đồng bổ sung. Một capability gate rõ ràng cùng kiểm thử trên runtime đích giúp tránh bật một tính năng chỉ hoạt động trong demo nhưng gây lỗi, tắc EventLoop hoặc giữ bộ nhớ vô hạn khi vận hành.

## Tài liệu tham khảo

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — Http2FrameCodecBuilder](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2FrameCodecBuilder.html)
- [Netty 4.1 API — Http2FrameCodec](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2FrameCodec.html)
- [Netty 4.1 API — Http2MultiplexHandler](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2MultiplexHandler.html)
- [Netty 4.1 API — Http2StreamFrameToHttpObjectCodec](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2StreamFrameToHttpObjectCodec.html)
- [Netty 4.1 API — Http2Settings](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2Settings.html)
- [Netty 4.1 API — CleartextHttp2ServerUpgradeHandler](https://netty.io/4.1/api/io/netty/handler/codec/http2/CleartextHttp2ServerUpgradeHandler.html)
- [Netty 4.1 API — Http2ServerUpgradeCodec](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2ServerUpgradeCodec.html)
- [Netty 4.1 API — ApplicationProtocolNegotiationHandler](https://netty.io/4.1/api/io/netty/handler/ssl/ApplicationProtocolNegotiationHandler.html)
- [Netty 4.1 API — SslProvider](https://netty.io/4.1/api/io/netty/handler/ssl/SslProvider.html)
- [Netty 4.1 API — OpenSsl](https://netty.io/4.1/api/io/netty/handler/ssl/OpenSsl.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty — Native transports](https://netty.io/wiki/native-transports.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 7301 — TLS Application-Layer Protocol Negotiation Extension](https://www.rfc-editor.org/rfc/rfc7301.html)
- [RFC 8441 — Bootstrapping WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441.html)
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000.html)
- [gRPC — Core Concepts](https://grpc.io/docs/what-is-grpc/core-concepts/)
