# Chọn giao thức TLS và cipher suite theo chính sách tương thích trong Netty

> **Chương:** TLS và bảo mật đường truyền  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Ngữ cảnh:** Client/server TCP bất đồng bộ với Netty; TLS được triển khai qua `SslContext` và `SslHandler`, hoạt động trong pipeline cùng các codec, handler ứng dụng, EventLoop và cơ chế quản lý `ByteBuf`.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **phiên bản TLS**, **cipher suite**, **nhóm trao đổi khóa**, **chứng chỉ số** và **thuật toán chữ ký**.
2. Chọn tập phiên bản/cipher suite cho ba nhóm nhu cầu: mặc định hiện đại, tương thích có kiểm soát, và ngoại lệ dành cho client cũ.
3. Giải thích vì sao chính sách thường ưu tiên **TLS 1.3**, còn **TLS 1.2** chỉ được bật khi cần tương thích, với cipher suite có **AEAD** và **ECDHE**.
4. Cấu hình `SslContextBuilder`, `SslProvider`, `SslHandler`, handshake và xác minh danh tính máy chủ đúng cách trong Netty.
5. Kiểm tra khả năng hỗ trợ thực tế của provider/JDK, đọc phiên bản và cipher suite **đã thương lượng**, phát hiện lỗi handshake và triển khai thay đổi theo từng giai đoạn.
6. Tránh những cấu hình làm suy giảm bảo mật: bật lại TLS 1.0/1.1, dùng RSA key exchange tĩnh, tắt kiểm tra chứng chỉ hoặc tự tạo danh sách cipher không phù hợp provider.

## 2. TLS bảo vệ điều gì trong ứng dụng Netty?

Khi xây dựng server TCP, HTTPS hoặc WebSocket Secure (`wss://`) bằng Netty, dữ liệu ứng dụng đi qua một lớp TLS trước khi thành byte trên đường truyền.

```mermaid
flowchart LR
    A[Ứng dụng Netty] --> B[Encoder / business handlers]
    B --> C[SslHandler]
    C --> D[TCP transport]
    D --> E[Mạng]
    style C fill:#dbeafe,stroke:#2563eb
```

Ở phía nhận, dữ liệu đi theo chiều ngược lại: TCP → `SslHandler` giải mã/xác minh bản ghi TLS → decoder/handler ứng dụng. `SslHandler` phải được thêm vào pipeline trước các codec giao thức ứng dụng trên đường dữ liệu nhận; đối với HTTPS, `SslHandler` nằm trước `HttpServerCodec`; với `wss://`, TLS handshake xảy ra **trước** HTTP Upgrade sang WebSocket.

TLS cung cấp:

- **Bảo mật nội dung:** người quan sát mạng không đọc được plaintext của phiên truyền hợp lệ.
- **Toàn vẹn:** thay đổi bản ghi TLS bị phát hiện bằng cơ chế xác thực.
- **Xác thực danh tính:** client xác minh server qua chuỗi chứng chỉ và tên máy chủ; nếu dùng mTLS, server còn kiểm tra chứng chỉ client.
- **Trao đổi khóa phiên:** phía client và server tạo khóa mã hóa phiên mà không gửi plaintext khóa đó qua mạng.

TLS không tự thay thế xác thực người dùng, phân quyền, giới hạn tốc độ, bảo vệ khóa riêng hay kiểm tra dữ liệu đầu vào. Cipher mạnh cũng không cứu được một client đã **tắt xác minh chứng chỉ**.

## 3. Hiểu đúng năm thành phần của chính sách TLS

| Thành phần | Ví dụ | Quyết định điều gì? |
| --- | --- | --- |
| Phiên bản giao thức | `TLSv1.3`, `TLSv1.2` | Quy trình handshake và tập khả năng mật mã |
| Cipher suite | `TLS_AES_128_GCM_SHA256` | Trong TLS 1.3: AEAD và hàm băm liên quan đến key schedule |
| Trao đổi khóa/nhóm | X25519, secp256r1 | Cách tạo bí mật chung, hỗ trợ forward secrecy |
| Chứng chỉ/thuật toán chữ ký | RSA hoặc ECDSA, SAN, chain | Chứng minh danh tính peer và độ tin cậy của chứng chỉ |
| Chính sách ứng dụng | ALPN, SNI, mTLS, verify hostname | Dịch vụ được chọn và đối tượng được phép kết nối |

**Đặc biệt:** ý nghĩa của *cipher suite* thay đổi giữa TLS 1.2 và TLS 1.3.

### 3.1. Cipher suite của TLS 1.2

Ví dụ:

```text
TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256
    │     │          │            │
    │     │          │            └── Hash/PRF: SHA-256
    │     │          └─────────────── Mã hóa AEAD: AES-128-GCM
    │     └────────────────────────── Xác thực handshake bằng chứng chỉ RSA
    └──────────────────────────────── Trao đổi khóa ECDHE: khóa phiên tạm thời
```

Tên suite thường gói nhiều lựa chọn: trao đổi khóa, cơ chế xác thực, thuật toán mã hóa và hàm băm. `ECDHE` tạo bí mật phiên tạm thời, hỗ trợ **forward secrecy**: việc lộ khóa riêng của chứng chỉ server về sau không mặc nhiên làm giải mã được lưu lượng đã ghi lại trước đó, nếu các giả định an toàn khác được duy trì.

Không nhầm:

- `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256`: dùng **ECDHE** cho key exchange, RSA để xác thực.
- `TLS_RSA_WITH_AES_128_GCM_SHA256`: dùng **RSA key exchange tĩnh**; không có forward secrecy tương tự. Không chọn suite này cho cấu hình mới.

### 3.2. Cipher suite của TLS 1.3

Ví dụ:

```text
TLS_AES_128_GCM_SHA256
    │       │       └── Hash của HKDF/key schedule
    │       └────────── AEAD: AES-GCM
    └────────────────── Độ dài khóa AES: 128 bit
```

Tên TLS 1.3 cipher suite **không chứa** `ECDHE_RSA` hoặc `ECDHE_ECDSA`: phiên bản này chọn nhóm trao đổi khóa và thuật toán chữ ký ở những phần khác của handshake. Vì vậy không thể suy từ tên `TLS_AES_128_GCM_SHA256` rằng server đang dùng chứng chỉ RSA hay ECDSA.

TLS 1.3 sử dụng các chế độ AEAD hiện đại, loại bỏ nhiều thuật toán/cơ chế cũ khỏi quy trình chuẩn và có handshake khác TLS 1.2. Nó cũng có thể hỗ trợ resumption; **0-RTT early data** nếu được triển khai có rủi ro replay, cần chính sách riêng cho ứng dụng và không được tự động xem là an toàn với thao tác thay đổi trạng thái.

## 4. Đặt chính sách tương thích theo đối tượng kết nối

Một dịch vụ không nên bật mọi phiên bản và cipher vì “client nào cũng kết nối được”. Hãy bắt đầu từ yêu cầu bảo mật, lập danh sách các client thực tế rồi định nghĩa tập được phép.

| Hồ sơ triển khai | Phiên bản được phép | Cipher suite | Khi nào dùng |
| --- | --- | --- | --- |
| **Hiện đại** | Chỉ TLS 1.3 | TLS 1.3 AEAD được provider hỗ trợ | Client/server do tổ chức kiểm soát, đã xác nhận tương thích |
| **Tương thích kiểm soát** | TLS 1.3 + TLS 1.2 | TLS 1.3 AEAD; TLS 1.2 chỉ ECDHE + AEAD | Hệ thống public hoặc còn client hợp lệ chưa hỗ trợ TLS 1.3 |
| **Ngoại lệ cần xử lý** | Tách endpoint/khách hàng, đánh giá riêng | Tập tối thiểu đáp ứng yêu cầu và lộ trình nâng cấp | Khách hàng có phiên bản runtime cũ chưa thể di chuyển ngay |

**Chính sách mặc định nên là TLS 1.3; nếu cần TLS 1.2, bật thêm có chủ đích.** Không bật SSLv2/SSLv3, TLS 1.0 hay TLS 1.1 để “cứu” kết nối cũ. Trường hợp tổ chức có nghĩa vụ tương thích thiết bị lỗi thời, cần quyết định ngoại lệ ở cấp quản trị rủi ro, giới hạn phạm vi và lên lịch thay thế, không nới bảo mật cho mọi client.

### 4.1. Vì sao TLS 1.2 vẫn có thể cần thiết?

Mặc dù TLS 1.3 đã phổ biến, các client tích hợp lâu năm có thể dùng JDK, thư viện TLS, hệ điều hành hoặc proxy chưa hỗ trợ/không bật TLS 1.3. TLS 1.2 với ECDHE và AEAD vẫn có thể phù hợp khi được cấu hình và kiểm tra cẩn thận.

Không suy luận chỉ từ số phiên bản Java: khả năng TLS 1.3 phụ thuộc **bản cập nhật JDK, JSSE provider và cấu hình runtime**. Một client đi qua proxy TLS cũng có đặc điểm khác kết nối trực tiếp.

### 4.2. Những thuật toán nên loại bỏ

Ở phía server, loại các lựa chọn sau khỏi allowlist thông thường:

- **NULL, anonymous, EXPORT**: không có tính bảo mật hoặc xác thực phù hợp.
- **RC4, DES, 3DES**: thuật toán cũ, không phù hợp cấu hình TLS hiện đại.
- **RSA key exchange tĩnh**: không cung cấp forward secrecy như ECDHE.
- **CBC suite cũ**: ưu tiên AEAD như AES-GCM hoặc ChaCha20-Poly1305; chỉ xem xét ngoại lệ khi đã có đánh giá riêng.
- **Các bản TLS cũ hoặc “all supported ciphers”**: khả năng được runtime hỗ trợ không đồng nghĩa đủ an toàn để cho phép.

Không tự đổi chính sách thành “bất cứ cipher nào provider hỗ trợ” để khắc phục lỗi handshake.

## 5. Tập cipher suite tham khảo

### 5.1. TLS 1.3

Các tên IANA thường thấy:

| Cipher suite | Đặc điểm | Gợi ý |
| --- | --- | --- |
| `TLS_AES_128_GCM_SHA256` | AES-128-GCM, SHA-256 | Lựa chọn mặc định tốt cho nhiều môi trường |
| `TLS_AES_256_GCM_SHA384` | AES-256-GCM, SHA-384 | Có thể dùng khi chính sách yêu cầu AES-256 |
| `TLS_CHACHA20_POLY1305_SHA256` | ChaCha20-Poly1305 | Có lợi trên một số CPU không tăng tốc AES |

Không phải mọi SSL provider đều hỗ trợ đủ ba suite. Một số provider có thêm suite TLS 1.3 khác như AES-CCM, nhưng không nên coi đó là yêu cầu tương thích phổ quát.

### 5.2. TLS 1.2

Chọn các suite **ECDHE + AEAD** tương thích với loại chứng chỉ và provider. Ví dụ:

| Cipher suite | Loại chứng chỉ thường dùng | Ghi chú |
| --- | --- | --- |
| `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256` | RSA | ECDHE + AES-128-GCM |
| `TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384` | RSA | ECDHE + AES-256-GCM |
| `TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256` | ECDSA | ECDHE + AES-128-GCM |
| `TLS_ECDHE_ECDSA_WITH_AES_256_GCM_SHA384` | ECDSA | ECDHE + AES-256-GCM |
| `TLS_ECDHE_RSA_WITH_CHACHA20_POLY1305_SHA256` | RSA | Tùy khả năng hỗ trợ của provider |
| `TLS_ECDHE_ECDSA_WITH_CHACHA20_POLY1305_SHA256` | ECDSA | Tùy khả năng hỗ trợ của provider |

Không bắt buộc bật **cả** RSA và ECDSA nếu server chỉ có một loại chứng chỉ; nhưng phải bảo đảm có giao giữa thuật toán chứng chỉ, thuật toán chữ ký mà client hỗ trợ và cipher suite. Việc dùng chứng chỉ ECDSA không làm một cipher `ECDHE_RSA` đột nhiên trở thành phù hợp.

**Cẩn trọng về tên suite:** JDK/JSSE và OpenSSL-based provider có thể thể hiện tên hoặc danh mục hỗ trợ khác nhau. Đối chiếu tên được provider của Netty hỗ trợ, đừng đưa chuỗi từ một cấu hình reverse proxy khác vào Netty rồi giả định nó hoạt động.

## 6. TLS handshake thương lượng như thế nào?

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Netty Server (SslHandler)
    C->>S: ClientHello: versions, suites, groups, SNI, ALPN
    S->>C: ServerHello: version, suite, key share
    S-->>C: Chứng chỉ và dữ liệu xác thực handshake
    C-->>C: Kiểm tra chain, tên máy chủ và chính sách
    C->>S: Kết thúc handshake / xác minh
    Note over C,S: Chỉ khi handshake thành công mới truyền application data
```

Sơ đồ là mô hình tổng quát. TLS 1.2 và TLS 1.3 có trình tự thông điệp và cơ chế mã hóa phần handshake khác nhau.

Để handshake thành công, hai phía cần có **giao nhau** của các khả năng phù hợp:

- Phiên bản TLS do hai phía cho phép.
- Cipher suite tương thích phiên bản được chọn.
- Nhóm trao đổi khóa, thuật toán chữ ký, chứng chỉ và thông tin định danh phù hợp.
- Chính sách tin cậy chứng chỉ, tên máy chủ, hạn sử dụng và mTLS (nếu áp dụng).
- ALPN khi giao thức ứng dụng yêu cầu, ví dụ HTTP/2.

Nếu handshake thất bại, nguyên nhân không nhất thiết là “thiếu cipher”. Chứng chỉ hết hạn, SAN không khớp host, chain thiếu intermediate hoặc client không tin CA cũng có thể gây lỗi.

### 6.1. ALPN và SNI

- **SNI (Server Name Indication):** client cung cấp tên server để endpoint có thể chọn chứng chỉ/ngữ cảnh TLS phù hợp, thường dùng khi nhiều hostname chung IP. Netty có `SniHandler` để lựa chọn cấu hình theo host.
- **ALPN (Application-Layer Protocol Negotiation):** xác định giao thức ứng dụng như `h2` hoặc `http/1.1`. HTTP/2 qua TLS có yêu cầu và danh sách cipher không được phép riêng, nên một cipher “hợp lệ với TLS” chưa chắc phù hợp cấu hình HTTP/2.

SNI **không thay thế** kiểm tra hostname ở phía client. Trong TLS hiện hành, việc không bật hoặc bật cơ chế bảo vệ tên SNI cũng có tác động riêng về thông tin metadata trên mạng; không coi SNI là chứng cứ xác thực.

## 7. Cấu hình server TLS trong Netty

### 7.1. Tạo SslContext dùng lại

Trong Netty 4.1, server có thể tạo `SslContext` một lần rồi dùng cho nhiều connection. Ví dụ chọn provider JDK để minh họa API ổn định và dễ triển khai:

```java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;
import io.netty.handler.ssl.SupportedCipherSuiteFilter;

import java.io.File;
import java.util.Arrays;
import java.util.List;

final class ServerTlsPolicy {
    private static final String[] PROTOCOLS = {
        "TLSv1.3", "TLSv1.2"
    };

    private static final List<String> CIPHERS = Arrays.asList(
        // TLS 1.3
        "TLS_AES_128_GCM_SHA256",
        "TLS_AES_256_GCM_SHA384",
        "TLS_CHACHA20_POLY1305_SHA256",

        // TLS 1.2, RSA certificate
        "TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256",
        "TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384",

        // TLS 1.2, ECDSA certificate
        "TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256",
        "TLS_ECDHE_ECDSA_WITH_AES_256_GCM_SHA384"
    );

    static SslContext create(File certChainPem, File privateKeyPem)
            throws Exception {
        return SslContextBuilder.forServer(certChainPem, privateKeyPem)
            .sslProvider(SslProvider.JDK)
            .protocols(PROTOCOLS)
            .ciphers(CIPHERS, SupportedCipherSuiteFilter.INSTANCE)
            .build();
    }
}
```

Ở cấu hình production, nguồn chứng chỉ/khóa riêng có thể là file PEM, secret được mount vào container hoặc cơ chế quản lý khóa được chấp thuận. Tuyệt đối không commit khóa riêng vào repository.

**Ý nghĩa các lựa chọn:**

- `.protocols("TLSv1.3", "TLSv1.2")` là **allowlist phiên bản**, không chỉ là gợi ý. Với môi trường TLS 1.3-only, chỉ cấu hình `TLSv1.3`.
- `.ciphers(..., SupportedCipherSuiteFilter.INSTANCE)` loại những suite mà provider báo không hỗ trợ. Đó là bước lọc tương thích **chứ không phải chứng minh chính sách mạnh đã được giữ nguyên**.
- `.sslProvider(SslProvider.JDK)` lựa chọn JSSE; khi chuyển sang provider native như `OPENSSL`, phải kiểm tra lại các tập cipher/protocol đã bật và hành vi của provider.
- `SslContext` được tạo và dùng lại; mỗi kết nối cần `SslHandler`/`SSLEngine` riêng.

**Quan trọng:** bộ lọc `SupportedCipherSuiteFilter` có thể bỏ một phần allowlist. Nếu mục tiêu của dịch vụ là “bắt buộc TLS 1.3 với AES-256” mà provider không hỗ trợ, hệ thống phải **báo lỗi cấu hình hoặc từ chối khởi động**, không lặng lẽ chạy với tập cipher khác. Kiểm tra tập đã bật trong `SSLEngine` ở môi trường triển khai thực tế và viết kiểm thử xác nhận policy.

### 7.2. Đặt SslHandler đúng vị trí pipeline

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;
import io.netty.handler.ssl.SslContext;

final class SecureWebSocketInitializer
        extends ChannelInitializer<SocketChannel> {

    private final SslContext serverTls;

    SecureWebSocketInitializer(SslContext serverTls) {
        this.serverTls = serverTls;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline pipeline = ch.pipeline();

        // TLS nằm trước HTTP và WebSocket trên đường inbound.
        pipeline.addLast("tls", serverTls.newHandler(ch.alloc()));
        pipeline.addLast("http", new HttpServerCodec());
        pipeline.addLast("httpAggregator",
            new HttpObjectAggregator(64 * 1024));
        pipeline.addLast("ws",
            new WebSocketServerProtocolHandler("/ws"));

        // Các business handler được thêm sau đây.
    }
}
```

TLS handshake và ghi dữ liệu đều bất đồng bộ trên EventLoop. Không gọi `sync()` hoặc `await()` trên handshake future từ handler đang chạy trong EventLoop vì có thể chặn các kết nối khác.

### 7.3. Ghi nhận kết quả đã thương lượng

Cấu hình cho phép nhiều suite khác với suite thực tế được chọn. Sau handshake thành công, đọc phiên TLS **đã thương lượng** từ `SSLSession`:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.ssl.SslHandler;

void observeHandshake(ChannelHandlerContext ctx, SslHandler tls) {
    tls.handshakeFuture().addListener(future -> {
        if (future.isSuccess()) {
            String protocol = tls.engine().getSession().getProtocol();
            String cipher = tls.engine().getSession().getCipherSuite();

            // Chỉ ghi metric/log đã được cho phép.
            // Ví dụ: tls_handshake_success{protocol,cipher}++
            recordNegotiatedTls(protocol, cipher);
        } else {
            // Chỉ log lỗi đã phân loại, không log khóa hoặc secret.
            recordHandshakeFailure(future.cause());
            ctx.close();
        }
    });
}

// Hàm recordNegotiatedTls/recordHandshakeFailure do ứng dụng cung cấp.
```

Trong thực tế, đăng ký listener khi `SslHandler` đã có trong pipeline, xử lý lỗi theo chính sách ứng dụng và không để lỗi ghi metric làm hỏng EventLoop. Đừng xem `getEnabledProtocols()` là kết quả thương lượng: nó chỉ phản ánh tập protocol engine cho phép ở thời điểm kiểm tra.

## 8. Cấu hình client Netty: cipher mạnh phải đi kèm xác minh danh tính

Server TLS an toàn chưa đủ nếu client chấp nhận mọi chứng chỉ hoặc không kiểm tra tên máy chủ. Một client HTTP/WebSocket/TCP dùng TLS thường cần:

1. Trust store phù hợp (CA công khai hoặc CA riêng đáng tin cậy).
2. Kiểm tra chain, hiệu lực chứng chỉ và hostname/SAN.
3. Phiên bản/cipher suite nằm trong allowlist và provider hỗ trợ.
4. Tên máy chủ đích đúng với tên danh tính ứng dụng định kết nối.

Ví dụ dùng JSSE provider:

```java
import io.netty.channel.Channel;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslProvider;
import io.netty.handler.ssl.SupportedCipherSuiteFilter;

import javax.net.ssl.SSLParameters;
import java.util.Arrays;

final class ClientTlsPolicy {
    static SslContext create() throws Exception {
        return SslContextBuilder.forClient()
            .sslProvider(SslProvider.JDK)
            .protocols("TLSv1.3", "TLSv1.2")
            .ciphers(Arrays.asList(
                "TLS_AES_128_GCM_SHA256",
                "TLS_AES_256_GCM_SHA384",
                "TLS_CHACHA20_POLY1305_SHA256",
                "TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256",
                "TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256"
            ), SupportedCipherSuiteFilter.INSTANCE)
            // Giữ cơ chế xác minh chứng chỉ mặc định của JDK.
            .build();
    }

    static void addTls(Channel ch, SslContext tls,
                       String dnsName, int port) {
        SslHandler handler = tls.newHandler(ch.alloc(), dnsName, port);

        // Ví dụ cho JSSE: xác minh peer theo DNS name của endpoint.
        SSLParameters params = handler.engine().getSSLParameters();
        params.setEndpointIdentificationAlgorithm("HTTPS");
        handler.engine().setSSLParameters(params);

        ch.pipeline().addFirst("tls", handler);
    }
}
```

- `dnsName` phải là hostname dự kiến theo cấu hình ứng dụng, ví dụ `api.example.com`, không phải một tên suy từ nguồn không đáng tin cậy.
- `newHandler(alloc, dnsName, port)` cung cấp thông tin peer host/port; với provider phù hợp, nó hỗ trợ thiết lập SNI. **SNI không tự động thay cho** `setEndpointIdentificationAlgorithm("HTTPS")` trong ví dụ JSSE.
- Đừng dùng `InsecureTrustManagerFactory.INSTANCE` hay trust-all tùy biến trong môi trường thật; các cách đó bỏ kiểm tra chứng chỉ và mở đường cho tấn công người đứng giữa.
- Nếu server dùng CA nội bộ, cấu hình trust store của tổ chức thay vì tắt xác minh. Với mTLS, bổ sung client key/certificate và cấu hình server yêu cầu client certificate một cách độc lập với cipher suite.
- Thuật toán hostname verification `HTTPS` có thể được sử dụng cho nhiều giao thức TLS client dựa trên DNS name; nếu ứng dụng có chính sách định danh đặc biệt, phải làm rõ tiêu chí xác minh tương ứng.

Đối với client Netty dùng provider khác JDK, cần kiểm tra khả năng endpoint identification của engine tương ứng và dùng phương án xác minh được thư viện/provider hỗ trợ; không giả định mọi provider hành xử giống JSSE.

## 9. Kiểm tra khả năng của JDK và SSL provider

Danh sách trong code là **mong muốn chính sách**. Khả năng thực tế phụ thuộc:

- Bản JDK và phiên bản/cấu hình JSSE security provider.
- Netty version, việc có dùng native provider `OPENSSL` hay không, và phiên bản thư viện mật mã native.
- CPU và tính năng tăng tốc AES, chính sách mật mã của tổ chức, cấu hình hệ thống.
- Loại chứng chỉ server, khóa riêng, nhóm trao đổi khóa và ALPN.
- Các thuộc tính bảo mật JDK có thể vô hiệu hóa phiên bản/cipher dù API liệt kê tên của chúng.

Có thể xem runtime đang hỗ trợ và đang bật những gì trên engine của một `SslHandler` **đã được thêm vào pipeline**:

```java
import io.netty.handler.ssl.SslHandler;
import io.netty.channel.Channel;
import javax.net.ssl.SSLEngine;

import java.util.Arrays;

void inspectTls(Channel channel) {
    SslHandler handler = channel.pipeline().get(SslHandler.class);
    if (handler == null) {
        throw new IllegalStateException("Channel has no SslHandler");
    }

    SSLEngine engine = handler.engine();
    System.out.println("Supported protocols: " +
        Arrays.toString(engine.getSupportedProtocols()));
    System.out.println("Enabled protocols: " +
        Arrays.toString(engine.getEnabledProtocols()));
    System.out.println("Enabled ciphers: " +
        Arrays.toString(engine.getEnabledCipherSuites()));
}
```

Đoạn trên chỉ **đọc** engine có sẵn và không tự tạo hay giải phóng engine mới. Giữ việc đóng `SslHandler`/engine theo vòng đời pipeline của Netty; đặc biệt tránh tự giải phóng hai lần khi dùng native provider có reference counting. Kiểm tra tập đã bật khi khởi tạo và kiểm tra kết quả thương lượng sau handshake là hai phép xác minh bổ sung cho nhau.

Đừng đưa danh sách cipher dài vào log production mỗi lần có kết nối; chỉ lưu nhận dạng provider, tập đã bật sau khi khởi tạo và kết quả handshake dưới dạng metric có cardinality được kiểm soát.

### 9.1. Kiểm thử khả năng tương thích bằng kết nối thật

Kiểm thử ít nhất ba nhóm:

| Client mô phỏng | Kết quả mong đợi |
| --- | --- |
| Chỉ TLS 1.3, bộ cipher hiện đại hợp lệ | Handshake thành công và chọn TLS 1.3 |
| Chỉ TLS 1.2, có ECDHE + AEAD hợp lệ | Thành công nếu endpoint cho phép TLS 1.2 |
| Chỉ TLS 1.0/1.1 hoặc chỉ suite yếu | Bị từ chối theo chính sách |
| TLS 1.2 hợp lệ nhưng chứng chỉ không tin cậy | Client từ chối |
| TLS 1.3 hợp lệ nhưng SAN không khớp host | Client từ chối |
| mTLS được yêu cầu nhưng client không có chứng chỉ phù hợp | Server từ chối |
| ALPN yêu cầu HTTP/2 nhưng không có giao thức chung | Kết nối HTTP/2 không được thiết lập theo kỳ vọng |

`EmbeddedChannel` hữu ích để kiểm tra vị trí handler và xử lý sự kiện pipeline; nhưng **không thay thế** test TLS handshake thực giữa client/server sử dụng các runtime và certificate gần production.

Ví dụ công cụ dòng lệnh để kiểm tra endpoint minh họa:

```bash
# Kiểm tra khả năng thương lượng TLS 1.3
openssl s_client -connect api.example.com:443 \
  -servername api.example.com -tls1_3 -brief

# Kiểm tra khả năng thương lượng TLS 1.2
openssl s_client -connect api.example.com:443 \
  -servername api.example.com -tls1_2 -brief

# Buộc một TLS 1.2 cipher để xác minh chính sách cho phép
openssl s_client -connect api.example.com:443 \
  -servername api.example.com -tls1_2 \
  -cipher 'ECDHE-RSA-AES128-GCM-SHA256' -brief
```

Tên `-cipher` của OpenSSL cho TLS 1.2 có thể khác tên IANA trong Java. Với TLS 1.3, OpenSSL dùng tùy chọn `-ciphersuites` thay vì `-cipher`. Kiểm tra hostname và chain khi thử nghiệm bằng công cụ phải bật các tùy chọn xác minh thích hợp; kết quả bắt tay thành công đơn lẻ **không** đủ kết luận server có danh tính đúng.

Một bài test quan trọng là xác minh các giao thức không được phép **thực sự bị từ chối**, thay vì chỉ kiểm tra cấu hình đầu vào trong source code.

## 10. Khi handshake lỗi: chẩn đoán theo tầng

### 10.1. Phân biệt nguyên nhân phổ biến

| Dấu hiệu | Nhóm nguyên nhân cần kiểm tra |
| --- | --- |
| `protocol_version` hoặc “no appropriate protocol” | Không có phiên bản TLS được phép chung |
| `handshake_failure`, “no cipher suites in common” | Cipher/group/chứng chỉ/signature không có giao chung hoặc bị policy chặn |
| `unknown_ca`, “PKIX path building failed” | CA/trust store hoặc chuỗi chứng chỉ không hợp lệ |
| `certificate_unknown`, hostname mismatch | SAN/hostname, hạn chứng chỉ, chain hoặc chính sách peer |
| Bắt tay TLS thành công nhưng HTTP/2 không lên | ALPN hoặc chính sách cipher/protocol của HTTP/2 |
| Chỉ lỗi với một nhóm thiết bị | Runtime TLS, SNI/ALPN, CA store, clock hoặc proxy TLS khác biệt |

Thông điệp lỗi trên các provider có thể không giống nhau, và một số alert là chung chung. Dùng cả log server/client, packet trace có kiểm soát và ma trận tương thích; tránh quy kết từ duy nhất một exception.

### 10.2. Giới hạn thời gian handshake

Một client có thể mở TCP connection rồi kéo dài TLS handshake. `SslHandler` có cấu hình timeout handshake để tránh giữ tài nguyên không giới hạn:

```java
SslHandler handler = serverTls.newHandler(channel.alloc());
handler.setHandshakeTimeoutMillis(10_000L);
pipeline.addFirst("tls", handler);
```

Thời hạn 10 giây là ví dụ, không phải giá trị tối ưu cho mọi mạng. Timeout cần được cân đối với mạng thực tế, giới hạn số connection, khả năng chịu tải, rate limiting và chính sách đóng channel khi handshake thất bại.

## 11. Triển khai thay đổi policy không làm gián đoạn client hợp lệ

Khi nâng tối thiểu từ TLS 1.2 lên TLS 1.3-only, hoặc khi bỏ một số cipher TLS 1.2, nên thực hiện theo quy trình:

1. **Kiểm kê:** ghi nhận phiên bản/cipher đã thương lượng, loại client, JDK/SDK, proxy TLS và tỷ lệ handshake thất bại. Phân biệt traffic của client trực tiếp với traffic qua load balancer.
2. **Lập allowlist:** chọn phiên bản/cipher đủ mạnh, xác định ngoại lệ thật sự và thời hạn nâng cấp. Lưu policy bằng cấu hình có version control.
3. **Thử nghiệm:** chạy client đại diện với phiên bản runtime cụ thể, certificate chain thật, SNI/ALPN và các ca handshake thất bại dự kiến.
4. **Canary:** triển khai policy lên một nhóm endpoint/node nhỏ; đo tỷ lệ thành công, lỗi handshake, thời gian handshake và tác động CPU.
5. **Mở rộng:** tăng dần phạm vi khi metric đạt mục tiêu; thay đổi load balancer/proxy đồng bộ với backend khi chúng cùng terminate hoặc tạo TLS.
6. **Đóng ngoại lệ:** nâng client cũ, xóa khả năng đã hết hạn, lưu tài liệu về quyết định và các tiêu chí kiểm chứng.

Nếu buộc phải tách endpoint cho một client cũ, hãy giới hạn truy cập, phạm vi dữ liệu và thời hạn tồn tại. Không làm yếu endpoint chính để giải quyết một trường hợp tương thích ít gặp.

**Nhắc về kết nối đang mở:** thay đổi `SslContext` thông thường áp dụng cho **handshake mới**. Kết nối TLS đang hoạt động không tự đàm phán lại theo allowlist mới chỉ vì ứng dụng thay context. Khi đánh giá rollout, phân biệt các phiên hiện hữu với các lần kết nối mới.

## 12. Những sai lầm dễ gặp

| Sai lầm | Vì sao không ổn | Cách sửa |
| --- | --- | --- |
| Chỉ cấu hình cipher, để TLS 1.0/1.1 tùy runtime | Có thể cho phép giao thức ngoài chính sách | Allowlist cả phiên bản và cipher |
| Coi TLS 1.3 cipher là chuỗi `ECDHE_RSA...` | Hiểu sai cách TLS 1.3 mô tả mật mã | Tách cipher, nhóm khóa và chữ ký |
| Dùng `TLS_RSA_WITH_AES_128_GCM_SHA256` vì có GCM | RSA key exchange tĩnh không có forward secrecy | Chọn ECDHE + AEAD cho TLS 1.2 |
| Thấy trong `getSupportedCipherSuites()` thì mặc nhiên bật | Supported ≠ enabled ≠ negotiated | Kiểm tra cả ba và test handshake |
| `SupportedCipherSuiteFilter` loại cipher cần thiết nhưng vẫn khởi động | Policy có thể bị suy yếu hoặc không còn khả năng kết nối | Validation fail-closed với yêu cầu bắt buộc |
| Client tắt xác minh hostname/CA | Dễ bị MITM dù cipher mạnh | Trust store đúng và xác minh SAN/host |
| Chọn cipher mà không xét loại chứng chỉ | Không có bộ xác thực phù hợp khi handshake | Kiểm tra RSA/ECDSA và signature algorithms |
| Bật `sync()` trong EventLoop | Có thể chặn nhiều channel | Dùng `handshakeFuture().addListener(...)` |
| Chỉ kiểm tra TCP connect | TLS handshake có thể vẫn thất bại | Test handshake, verify cert và protocol app |
| Dùng chung một `SslHandler` cho các channel | Handler/engine có trạng thái riêng từng phiên | Dùng chung `SslContext`, tạo handler mới cho mỗi channel |
| Dùng cipher suite mạnh nhưng private key bị rò | Xác thực endpoint vẫn có thể bị giả mạo | Bảo vệ/luân chuyển private key, theo dõi chứng chỉ |

## 13. Ví dụ quyết định chính sách cho dịch vụ thật

Giả sử một dịch vụ Netty cung cấp `wss://stream.example.com` cho dashboard nội bộ và vài hệ thống tích hợp.

**Dữ liệu thu thập:** dashboard mới kết nối được bằng TLS 1.3; đối tác A vẫn cần TLS 1.2 nhưng dùng ECDHE_RSA + AES-GCM; đối tác B chỉ hỗ trợ TLS 1.0.

**Quyết định:**

- Endpoint chính bật **TLS 1.3 + TLS 1.2**, với allowlist AEAD đã nêu; đối tác A tiếp tục kết nối.
- Không hỗ trợ TLS 1.0 trên endpoint chính; yêu cầu B nâng cấp. Nếu cần xử lý tạm, đưa vào quy trình ngoại lệ tách biệt với thời hạn và giảm phạm vi rủi ro.
- Sau khi A nâng runtime, triển khai canary endpoint TLS 1.3-only rồi chuyển traffic.
- Trong mỗi giai đoạn, đo `SSLSession.getProtocol()` và `getCipherSuite()` thực tế, cùng lỗi handshake và tỷ lệ reconnect.

Như vậy “tương thích” là quyết định có dữ liệu, có giới hạn và có khả năng kiểm chứng, thay vì mở tất cả thuật toán mà runtime biết.

## 14. Câu hỏi tự kiểm tra

1. TLS 1.3 cipher `TLS_AES_128_GCM_SHA256` có cho biết server đang dùng chứng chỉ RSA hay ECDSA không? Vì sao?
2. Điểm khác biệt bảo mật giữa `TLS_RSA_WITH_AES_128_GCM_SHA256` và `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256` là gì?
3. Vì sao `getSupportedCipherSuites()` không chứng minh một cipher đang được sử dụng?
4. Trong Netty, khi tạo `SslHandler` cho HTTPS/WSS, nó cần nằm ở đâu trong pipeline?
5. Client bật TLS 1.3 và AES-GCM nhưng tắt hostname verification thì còn rủi ro gì?
6. Khi TLS 1.2 client thất bại handshake dù có chung cipher, bạn sẽ kiểm tra thêm những yếu tố nào?
7. Làm sao kiểm tra rằng policy mới vẫn cho phép client hợp lệ và thực sự từ chối TLS 1.0/1.1?
8. Vì sao nên dùng chung `SslContext` nhưng tạo `SslHandler` riêng cho mỗi `Channel`?

## 15. Tài liệu tham khảo

- **RFC 8446:** *The Transport Layer Security (TLS) Protocol Version 1.3* — phiên bản TLS 1.3, handshake, AEAD, key schedule.
- **RFC 5246:** *The Transport Layer Security (TLS) Protocol Version 1.2* — cấu trúc phiên bản TLS 1.2.
- **RFC 9325:** *Recommendations for Secure Use of TLS and DTLS* — thực hành chọn phiên bản/cipher an toàn.
- **Netty 4.1 API:** `SslContextBuilder`, `SslProvider`, `SslHandler`, `SupportedCipherSuiteFilter`, `SniHandler`.
- **Java JSSE:** `SSLEngine`, `SSLParameters` và `SSLSession` — kiểm tra cấu hình và xác minh danh tính peer.

> Chính sách minh họa cần được đối chiếu với JDK, Netty, crypto provider và yêu cầu bảo mật của môi trường chạy. Một cấu hình tốt phải được xác nhận bằng **handshake thật**, không chỉ qua danh sách đã nhập.
