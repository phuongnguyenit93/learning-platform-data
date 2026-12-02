# SNI và phục vụ nhiều tên miền

Khi một dịch vụ Netty phục vụ nhiều hostname trên **cùng một địa chỉ IP và cổng TLS**, server phải chọn chứng chỉ phù hợp **trước khi** nhận HTTP request. HTTP `Host` được gửi bên trong luồng TLS đã thiết lập, vì thế chờ đến khi đọc `Host` để chọn chứng chỉ là **quá muộn**. **Server Name Indication (SNI)** giải quyết bài toán này: TLS client có thể gửi tên máy chủ đích trong extension của `ClientHello`, cho phép server chọn cấu hình TLS/chứng chỉ tương ứng.

Bài học thuộc chương **TLS và bảo mật đường truyền** của dịch vụ **RUNTIME_NETWORK_ENGINE_NETTY**. Dịch vụ hướng đến xây dựng client/server mạng bất đồng bộ bằng Netty, hiểu `EventLoop`, `Channel`, pipeline/codec và transport TCP/UDP, đồng thời quản lý `ByteBuf`, reference counting, backpressure, TLS và kiểm thử `EmbeddedChannel` mà không chặn EventLoop. Trong phạm vi đó, ta học cách sử dụng `SniHandler`, `SslContext`, `SslHandler` và kiểm tra **SNI ↔ chứng chỉ ↔ HTTP authority** khi triển khai nhiều tên miền trên Netty 4.1.x.

> **Thông điệp chính:** SNI dùng để *chọn TLS context/chứng chỉ*, không phải bằng chứng người dùng sở hữu hostname hoặc được phép gọi ứng dụng. Sau TLS handshake, server còn phải định tuyến và kiểm tra HTTP `Host` hoặc HTTP/2 `:authority` theo chính sách. Client phải **kiểm tra chuỗi tin cậy và hostname trong chứng chỉ**, không chỉ gửi SNI. Việc chạy được một kết nối loopback chưa chứng minh cấu hình nhiều tên miền đã an toàn khi đi qua proxy, ALPN, certificate rotation và tải thực.

Các ví dụ sử dụng Java 11+ với Netty 4.1.x, mặc định Java NIO và JDK TLS provider để tránh bắt buộc native TLS. Tên miền `api.example.test` và `chat.example.test` là ví dụ dành cho lab, không phải những endpoint có sẵn. Chứng chỉ/khóa riêng trong code chỉ là đường dẫn cấu hình cần được cấp phát đúng ở môi trường thử nghiệm. `SPECIAL_NOTE` của bài được giao rỗng, vì vậy không có ràng buộc nội dung bổ sung.

## 1. Mục tiêu học tập

Sau khi học xong, bạn có thể:

1. Giải thích vấn đề chọn chứng chỉ khi nhiều hostname chia sẻ một IP/cổng HTTPS.
2. Mô tả SNI `server_name` trong TLS `ClientHello`, thời điểm chọn chứng chỉ và những gì SNI **không** đảm bảo.
3. Phân biệt SNI, TCP destination, TLS SNI hostname, HTTP/1.1 `Host`, HTTP/2 `:authority` và TLS ALPN.
4. So sánh một chứng chỉ nhiều SAN, chứng chỉ wildcard và các `SslContext` riêng cho từng tên miền.
5. Chọn context bằng Netty `SniHandler` với `Mapping<String, SslContext>` hoặc `DomainNameMappingBuilder`.
6. Tổ chức `ChannelPipeline` sao cho SNI selection xảy ra **trước** HTTP decoder và không làm block EventLoop.
7. Đặt chính sách khi không có SNI, SNI không nhận diện được, hoặc HTTP authority khác SNI.
8. Cấu hình client gửi SNI đúng và bật hostname verification thay vì trust-all.
9. Kết hợp SNI với ALPN để chọn HTTP/1.1 hay HTTP/2 mà không trộn khái niệm.
10. Thiết kế certificate rotation/hot reload, security guardrails, metrics và test negative cases.
11. Dùng `EmbeddedChannel` để kiểm tra bước HTTP authority routing và dùng TLS integration test để xác minh chứng chỉ được chọn thật.
12. Nhận diện rủi ro domain fronting, unknown SNI fallback, wildcard/IDN, mTLS, resource abuse và certificate mismatch.

## 2. Vì sao một HTTPS server cần SNI?

Giả sử hai DNS records cùng trỏ vào một TCP listener:

```text
api.example.test  ─┐
                   ├─ 203.0.113.10:443 ── Netty HTTPS server
chat.example.test ─┘
```

Mỗi tên miền có thể dùng chứng chỉ khác nhau, nhóm cấu hình TLS khác nhau, ALPN khác nhau hoặc liên kết với một tenant/virtual host riêng. Trước khi TLS được thiết lập, server chưa thể đọc HTTP request `GET /v1/users` hay `Host: api.example.test`. Nếu listener luôn trả chứng chỉ của `api.example.test`, client đến `chat.example.test` sẽ báo certificate hostname mismatch.

### 2.1. Trình tự TLS có SNI

```mermaid
sequenceDiagram
    participant C as HTTPS client
    participant N as Netty TCP Channel
    participant S as SniHandler
    participant T as SslHandler/Context
    participant H as HTTP handler
    C->>N: TCP connect 203.0.113.10:443
    C->>S: TLS ClientHello + SNI api.example.test
    S->>S: Chọn SslContext của api.example.test
    S->>T: Tạo SslHandler ứng với context
    T-->>C: TLS handshake + certificate tương ứng
    C->>C: Verify chain + hostname/SAN
    C->>H: HTTP GET /health + Host: api.example.test
    H->>H: Kiểm tra HTTP authority với selected SNI
    H-->>C: HTTP response trong TLS
```

Phần `SniHandler` chỉ chọn TLS context. **TLS handshake, certificate verification phía client và HTTP authorization/routing là các bước khác nhau**.

### 2.2. Không có SNI thì sao?

Với một HTTPS listener đơn tên miền, server có thể dùng default `SslContext`. Với nhiều tên miền, có hai chính sách:

- **Default certificate:** Nếu ClientHello thiếu SNI hoặc tên không nhận diện được, server chọn context mặc định. Điều này tăng tương thích với client cũ nhưng có nguy cơ đưa nhầm certificate/virtual host nếu không kiểm soát HTTP routing.
- **Strict SNI:** Không tìm được tên miền hợp lệ → không hoàn tất handshake. Đây là lựa chọn phù hợp khi mỗi tenant phải được phân lập và không có default host an toàn.

Không mặc định “thiếu SNI thì dùng tenant đầu tiên” nếu điều đó khiến request của tenant khác lọt vào service. Kết quả TLS alert/error cụ thể có thể khác theo provider và cách Netty xử lý lỗi mapping; test failure semantics thay vì cố bắt một alert code cố định.

### 2.3. Một certificate có thể bao phủ nhiều tên miền

SNI **không bắt buộc** mỗi hostname có chứng chỉ riêng. Có thể dùng một certificate chứa nhiều Subject Alternative Name (SAN), ví dụ:

```text
DNS:api.example.test
DNS:chat.example.test
DNS:admin.example.test
```

Một `SslContext` có chứng chỉ này có thể phục vụ nhiều tên miền nếu client xác minh đúng SAN. Vẫn cần kiểm tra HTTP authority và authorization để không gửi nhầm dữ liệu giữa virtual hosts.

## 3. Phân biệt các lớp tên miền và chọn protocol

| Thành phần | Khi nào có? | Ý nghĩa | Có tin như identity không? |
| --- | --- | --- | --- |
| DNS lookup | Trước TCP | Chuyển tên miền thành IP | Không phải chứng cứ xác thực |
| TCP remote address | Khi mở socket | IP và port kết nối tới | Không chứng minh hostname |
| TLS SNI `server_name` | ClientHello | Client *yêu cầu* một server name | Không; client có thể tự chọn tên |
| TLS certificate SAN | Handshake TLS | Những DNS/IP identity mà certificate tuyên bố | Phải kiểm chứng trust + hostname ở client |
| TLS ALPN | TLS handshake | Chọn application protocol, ví dụ `h2`/`http/1.1` | Không phải tên miền |
| HTTP/1.1 `Host` | Sau TLS | Authority mục tiêu của HTTP request | Client kiểm soát; phải validate |
| HTTP/2 `:authority` | HTTP/2 HEADERS | Authority của request trên một stream | Client kiểm soát; phải validate |
| Reverse-proxy `Forwarded` | HTTP hop | Metadata do upstream proxy truyền | Chỉ tin proxy được cho phép |

SNI **không phải** HTTP `Host`. Một HTTP client thủ công có thể gửi SNI `api.example.test` nhưng HTTP `Host: chat.example.test`. Nếu server không có ranh giới routing rõ, nó có thể gây **domain fronting**, cache poisoning, routing mismatch hoặc bypass một số kiểm soát theo hostname.

### 3.1. Không dùng SNI như authorization

Đừng viết:

```java
if ("admin.example.test".equals(sni)) {
    allowAdminActions();  // SAI: SNI do client điều khiển.
}
```

SNI thích hợp cho **chọn certificate/context**, sau đó HTTP authority giúp chọn virtual host ứng dụng. **Authentication và authorization** vẫn phải dựa trên credential và ACL/tenant policy độc lập.

### 3.2. SNI không làm HTTP decoder hiểu HTTPS

Nếu raw TCP chứa TLS ClientHello, đặt `HttpServerCodec` trước `SslHandler` sẽ khiến HTTP parser nhận TLS bytes và thất bại. Netty phải phát hiện SNI và đặt TLS handler trước khi giải mã HTTP:

```text
Inbound:
TCP bytes
  ↓
SniHandler (xem TLS ClientHello)
  ↓ (được thay bằng SslHandler của context đã chọn)
SslHandler (TLS handshake/decryption)
  ↓
HTTP protocol selection (nếu ALPN)
  ↓
HttpServerCodec / HTTP2 codec
  ↓
HTTP authority validation + application
```

### 3.3. SNI không giống ALPN

- SNI trả lời “**Tên máy chủ nào để chọn TLS configuration/certificate?**”.
- ALPN trả lời “**Sau TLS chúng ta nói HTTP/1.1, HTTP/2 hay protocol gì?**”.

Một hostname có thể hỗ trợ cả HTTP/1.1 và HTTP/2. Hai hostname có thể dùng cùng ALPN set nhưng chứng chỉ khác nhau. Với HTTP/2 qua TLS, client thường quảng bá `h2` và `http/1.1`; pipeline phải switch theo ALPN đã chọn thay vì nhầm SNI hostname là tên protocol.

## 4. Cơ chế SNI trong TLS ClientHello

SNI là TLS extension `server_name`, thông dụng với loại `host_name`. Nó được gửi trong `ClientHello` để server có thể chọn certificate trước khi gửi phần handshake cần thiết.

### 4.1. SNI và TLS 1.2/1.3

- TLS 1.2 và TLS 1.3 đều có thể dùng SNI.
- Trong TLS thông thường không dùng Encrypted ClientHello (ECH), SNI thường nhìn thấy trong ClientHello dù ứng dụng dùng TLS 1.3.
- **TLS 1.3 không mặc định che giấu SNI**. ECH là cơ chế riêng, có yêu cầu triển khai/client/server/DNS/proxy tương ứng.
- SNI mang DNS hostname, không được dùng như một chỗ chuyển password, user ID hoặc tenant secret.
- Một số client khi kết nối bằng IP literal có thể không gửi SNI; thiết kế fallback phải tính trường hợp này.

Không coi SNI là dữ liệu đã được bảo vệ bí mật trên đường mạng; privacy requirements có thể yêu cầu ECH/proxy/architecture riêng.

### 4.2. Client có thể giả tên SNI

Một TCP client có thể mở kết nối tới IP A nhưng gửi `SNI: api.example.test` dù không sở hữu tên miền đó. Điều SNI thể hiện là **ý định lựa chọn server identity**, không phải identity của client. TLS certificate server là thứ client phải kiểm tra; nếu dùng mTLS, server xác thực client certificate theo chính sách riêng.

### 4.3. SNI có giới hạn độ dài và cú pháp

Một tên DNS hợp lệ phải được chuẩn hóa nhất quán, giới hạn tổng độ dài và từng label, không có userinfo/path/query. Netty `SniHandler` giải mã từ TLS handshake; ứng dụng vẫn nên dùng allowlist chính xác thay vì so khớp prefix tùy tiện hoặc dynamic tenant path lấy từ request.

```text
Kỳ vọng:
  api.example.test

Không phải cùng tên:
  api.example.test.attacker.invalid
  not-api.example.test
  api.example.test:8443
  https://api.example.test/
  api.example.test@attacker.invalid
```

SNI gửi hostname, **không gửi URL** hoặc `host:port`.

## 5. Chứng chỉ TLS: SAN, wildcard, chain và private key

SNI chỉ chọn context; client vẫn phải kiểm tra certificate trong context ấy có hợp lệ cho hostname đích hay không.

### 5.1. Subject Alternative Name (SAN)

Ví dụ certificate có:

```text
Subject Alternative Name:
  DNS:api.example.test
  DNS:chat.example.test
```

Client truy cập `api.example.test` sẽ chấp nhận *về mặt hostname* khi SAN phù hợp. Tuy nhiên vẫn còn các điều kiện khác: certificate chain tin cậy, validity window, chữ ký/thuật toán, key usage, revocation policy và những yêu cầu trust-store khác.

**Không lấy Common Name (CN) làm thay thế SAN** nếu certificate/stack hiện đại dùng DNS SAN. Không tự viết hostname verifier đơn giản bằng `endsWith`.

### 5.2. Wildcard không bao phủ tùy ý mọi cấp

Certificate có `DNS:*.example.test` thường bao phủ hostname một cấp như `api.example.test`, nhưng **không mặc nhiên** bao phủ `example.test` hoặc `v2.api.example.test`. Quy tắc wildcard còn phụ thuộc client hostname verification và chuẩn áp dụng; test với client thật.

Với các tên miền không cùng nhánh DNS, certificate đa SAN hoặc nhiều certificate/context có thể phù hợp hơn wildcard.

### 5.3. SNI mapping không sửa certificate mismatch

Nếu map:

```text
api.example.test → cert chỉ có DNS:chat.example.test
```

Netty vẫn có thể chọn context và thực hiện TLS handshake; một client có hostname verification đúng sẽ từ chối vì SAN mismatch. Không sửa bằng cách `-k`, trust-all hoặc bỏ hostname verification. Hãy sửa **certificate selection/certificate data**.

### 5.4. Key và certificate chain

Mỗi `SslContext` server cần certificate chain và private key tương ứng:

- Certificate có SAN đúng và chưa hết hạn.
- Intermediate certificate chain được cung cấp đúng (nếu dùng CA chain).
- Private key khớp public key trong certificate; lưu an toàn, chỉ cấp quyền tối thiểu.
- TLS versions/ciphers/ALPN/mTLS policy phù hợp mục tiêu.
- Certificate reload/rotation có cách rollback và quan sát lỗi.
- Không log PEM private key, key password, session secrets.

## 6. Các chiến lược multi-domain TLS

| Chiến lược | Ưu điểm | Hạn chế |
| --- | --- | --- |
| Một certificate nhiều SAN + một `SslContext` | Triển khai đơn giản, ít TLS contexts | Thêm/bớt hostname có thể đòi cấp lại cert, chia sẻ key/trust boundary |
| Một wildcard certificate | Hợp với nhiều subdomain một cấp | Wildcard giới hạn, chia sẻ private key nhiều host |
| Nhiều `SslContext` chọn theo SNI | Có thể tách certificate, TLS settings theo domain | Cần map, rotation, admission policy, quan sát |
| TLS termination ở reverse proxy | Netty backend đơn giản hơn | Phải hiểu SNI/Host/ALPN ở từng hop và tin proxy đúng |
| Mỗi domain riêng IP/port | Không cần SNI để chọn cert trong trường hợp đơn giản | Tốn listener/IP/ports và phức tạp vận hành |

### 6.1. Khi nào nên có context riêng cho tenant?

Khi các tenant có chứng chỉ/key riêng, vòng đời cert khác nhau, quy định mTLS/CA khác nhau hoặc yêu cầu tách biệt cấu hình TLS, một map SNI → `SslContext` giúp quản lý rõ hơn. Tuy vậy, **tách context không tự tách** Channel/EventLoop/allocator, CPU/heap hoặc business authorization giữa tenant; cần quotas và ACL độc lập.

### 6.2. Khi nào nên dùng reverse proxy?

Nếu triển khai sau CDN/ingress terminating TLS, SNI từ browser được proxy xử lý; Netty backend có thể chỉ nhận HTTP plaintext hoặc một kết nối TLS mới với SNI khác. Không suy ra “Netty nhận được SNI browser” khi TLS đã kết thúc ở hop trước.

### 6.3. Không dùng SNI để làm load balancing business tùy ý

Chọn SNI context là thao tác nhạy cảm trong TLS handshake. Không dùng nó để query database blocking hoặc gọi service discovery đồng bộ trên EventLoop. Hãy **xây snapshot map bất biến trước**, sau đó tra cứu O(1)/bounded trong handshake. Nếu multi-tenant domain được tạo/xóa động, cập nhật snapshot bất đồng bộ với lifecycle rõ.

## 7. Các API Netty cho SNI

Những class cần nắm:

| Class | Vai trò |
| --- | --- |
| `SslContext` | Cấu hình TLS provider, certificate/key, cipher, ALPN, mTLS policy |
| `SslContextBuilder` | Xây dựng client/server context |
| `SniHandler` | Đọc `ClientHello` để chọn `SslContext` từ hostname, sau đó lắp `SslHandler` |
| `Mapping<String, SslContext>` | Giao diện chọn context theo tên SNI |
| `DomainNameMappingBuilder<SslContext>` | Xây map hostname → context với default context, có hỗ trợ pattern theo API Netty |
| `SslHandler` | TLS handshake, encrypt/decrypt, SSL engine |
| `SniCompletionEvent` | Event báo kết quả chọn SNI, hostname và error (nếu có) |
| `SslHandshakeCompletionEvent` | Event hoàn tất/thất bại TLS handshake |
| `ApplicationProtocolNegotiationHandler` | Chọn HTTP codec từ ALPN sau TLS |
| `HttpServerCodec` | HTTP/1.1 decoder/encoder sau TLS |
| `Http2FrameCodec`/`Http2MultiplexHandler` | Xử lý HTTP/2 binary frames và streams nếu ALPN chọn h2 |

### 7.1. Hai lựa chọn map phổ biến

Với default context:

```java
SslContext defaultContext = /* certificate mặc định */;
SslContext apiContext = /* certificate api.example.test */;
SslContext chatContext = /* certificate chat.example.test */;

DomainNameMapping<SslContext> mapping =
    new DomainNameMappingBuilder<SslContext>(defaultContext)
        .add("api.example.test", apiContext)
        .add("chat.example.test", chatContext)
        .build();

pipeline.addFirst("sni", new SniHandler(mapping));
```

**Cảnh báo:** `defaultContext` cũng có thể được chọn khi hostname thiếu/không trùng. Đây là **một quyết định security policy**, không chỉ lựa chọn API thuận tay.

Với chính sách chỉ nhận hostname đã cấu hình, có thể truyền `Mapping<String, SslContext>` và **không trả context** cho unknown names:

```java
Mapping<String, SslContext> strict = hostname -> {
    SslContext ctx = knownContexts.get(
        canonicalDnsName(hostname));
    if (ctx == null) {
        throw new IllegalArgumentException(
            "Unknown TLS server name");
    }
    return ctx;
};

pipeline.addFirst("sni", new SniHandler(strict));
```

`knownContexts` và `canonicalDnsName` là phương thức/cấu hình ứng dụng sẽ xây ở ví dụ hoàn chỉnh. Khi mapping thất bại, cần đảm bảo TLS handshake bị từ chối/Channel được cleanup; **không** coi lỗi là tín hiệu để âm thầm chuyển sang tenant mặc định.

### 7.2. SniHandler nằm ở đầu pipeline nhận TLS

```text
Child TCP Channel:
  SniHandler (initial TLS ClientHello processing)
  SniCompletionEvent observer
  HTTP codec (chỉ thấy plaintext đã TLS-decode)
  HTTP handler

Sau khi chọn:
  SslHandler (thay thế SniHandler)
  SniCompletionEvent observer
  HTTP codec
  HTTP handler
```

Netty không cần tự xây TLS parser: `SniHandler` đọc đúng cấu trúc ClientHello, sau đó chuyển cho `SslHandler` của context được chọn. Nếu thêm `HttpServerCodec` trước SNI/TLS, HTTP parser có thể đọc nhầm TLS binary.

### 7.3. Chọn certificate khác chọn HTTP route

Lưu hostname đã được SNI handler chọn vào Channel attr là hữu ích để **đối chiếu routing**. Nhưng một attr `selectedSni=api.example.test` không phải bằng chứng client sở hữu domain hoặc user có quyền truy cập API. Sau TLS, check `Host`/`:authority`; trong route có dữ liệu nhạy cảm, phải xác thực/ủy quyền độc lập.

## 8. Canonicalization hostname: tránh ánh xạ nhầm tenant

Tên máy chủ cần được chuẩn hóa trước khi lookup. Một chính sách mẫu:

1. Chỉ chấp nhận DNS hostname, không URL/path/userinfo hay IP literal nếu server chỉ phục vụ DNS virtual hosts.
2. Chuyển IDN sang ASCII/Punycode bằng `java.net.IDN.toASCII` với flags thích hợp.
3. Lowercase theo `Locale.ROOT`.
4. Có chính sách nhất quán với trailing dot trong FQDN.
5. Giới hạn tổng độ dài (thường tối đa 253 ký tự dạng hostname presentation không có trailing dot).
6. Kiểm tra từng label không rỗng, dài quá 63 octets hoặc chứa ký tự không hợp lệ.
7. Match hostname bằng **exact allowlist**; nếu hỗ trợ wildcard tenant, dùng quy tắc đã được review, không `endsWith` tùy tiện.
8. Nếu fail canonicalization, reject; không tự biến input lỗi thành tên miền mặc định.

### 8.1. Helper Java cho demo DNS-only

```java
import java.net.IDN;
import java.util.Locale;

static String canonicalDnsName(String input) {
    if (input == null || input.isEmpty()
            || input.length() > 253) {
        return null;
    }

    // Policy demo: không tự bỏ trailing dot, reject để
    // mọi dạng tên được chuẩn hóa duy nhất, dễ kiểm chứng.
    if (input.endsWith(".") || input.startsWith(".")) {
        return null;
    }

    try {
        String ascii = IDN.toASCII(
            input, IDN.USE_STD3_ASCII_RULES)
            .toLowerCase(Locale.ROOT);

        if (ascii.length() > 253 || ascii.isEmpty()) {
            return null;
        }
        for (String label : ascii.split("\\.", -1)) {
            if (label.isEmpty() || label.length() > 63) {
                return null;
            }
        }
        return ascii;
    } catch (IllegalArgumentException invalid) {
        return null;
    }
}
```

Đây là **strict DNS-only policy của demo**, không phải RFC-complete IDNA implementation. Với production có IDNA2008/UTS #46, trailing dots, Unicode confusables, public suffix constraints hay hostname chứa dấu gạch dưới do hệ thống legacy, cần tiêu chuẩn chuẩn hóa được thiết kế/test riêng và **thống nhất** giữa CA, client, proxy và backend. Không mở rộng allowlist “cho chạy được” mà không đánh giá rủi ro.

### 8.2. Vì sao không dùng endsWith?

```java
if (host.endsWith("example.test")) {
    // Có thể chấp nhận "notexample.test".
}
```

Ngay cả điều kiện `endsWith(".example.test")` cũng chưa đủ cho chứng chỉ wildcard một cấp, IDNA/homograph, tenant ownership hoặc public-suffix restrictions. Với yêu cầu hai tên miền xác định, exact mapping đơn giản và ít lỗi hơn.

## 9. Thiết kế pipeline cho HTTPS nhiều hostname

Giả sử một Netty server trên `127.0.0.1:8443` phục vụ hai virtual hosts:

```text
api.example.test
  → SslContext API (SAN: api.example.test)
  → GET /health → "api"
chat.example.test
  → SslContext Chat (SAN: chat.example.test)
  → GET /health → "chat"
```

Cả hai dùng chung listener, NIO EventLoopGroup và HTTP/1.1 codec. Khi SNI được chọn, ta ghi nhận hostname vào Channel attr qua `SniCompletionEvent`, rồi HTTP handler so sánh Host authority với SNI. Các bước:

```mermaid
flowchart TD
    A["TLS ClientHello"] --> B{"SNI DNS name có trong allowlist?"}
    B -->|"Không"| X["Reject TLS handshake + close"]
    B -->|"Có"| C["SniHandler chọn SslContext"]
    C --> D["SslHandler TLS handshake"]
    D --> E{"Client xác minh certificate SAN/trust?"}
    E -->|"Không"| Y["Client bỏ kết nối"]
    E -->|"Có"| F["HttpServerCodec parse request"]
    F --> G{"Host authority hợp lệ và khớp SNI?"}
    G -->|"Không"| Z["HTTP 400 hoặc 421 + close"]
    G -->|"Có"| H["Route đúng virtual host"]
    H --> I["Authentication + authorization theo tenant"]
    I --> J["HTTP response qua TLS"]
```

### 9.1. 421 Misdirected Request

Nếu TLS đã chọn SNI `api.example.test` nhưng HTTP `Host: chat.example.test`, application không nên tự gửi nhầm dữ liệu Chat. Một cách rõ ràng là trả **HTTP `421 Misdirected Request`** rồi đóng Channel. 421 đặc biệt liên quan tình huống request tới server/connection không được cấu hình để phục vụ target authority; tuy nhiên server cũng có thể chọn cách từ chối khác phù hợp. Với HTTP `Host` lỗi cú pháp, `400 Bad Request` hợp lý hơn.

Đây là **chính sách strict one-SNI-per-connection** cho bài học. HTTP/2 cho phép connection coalescing trong những điều kiện nhất định; ứng dụng có chủ đích hỗ trợ coalescing phải thiết kế certificate/authority/routing policy tương ứng thay vì áp một luật SNI=authority thiếu ngoại lệ cho mọi triển khai.

### 9.2. SNI lookup phải non-blocking

Không tìm certificate bằng query DB hoặc đọc PEM file từ disk cho từng handshake. Khi khởi động hoặc lúc rotate, nạp và kiểm thử `SslContext` ngoài request path; khi handshake chỉ lookup một snapshot bất biến. Nếu có multi-tenant dynamic provisioning, dùng background control plane để cập nhật map một cách nguyên tử, không chặn `EventLoop`.

### 9.3. Mỗi Channel có một TLS session nhưng nhiều HTTP requests

Với HTTP/1.1 keep-alive, nhiều requests đi trên một TLS connection; certificate đã chọn trong handshake **không đổi theo từng HTTP Host**. Nếu client gửi request với Host khác trên cùng connection, handler phải áp policy cho từng request. Với HTTP/2 multiplexing, nhiều streams cùng chia sẻ TLS connection, và `:authority` phải được kiểm tra **cho từng stream**.


## 10. Ví dụ Netty server: nhiều TLS certificate trên một port

Server dưới đây chọn một trong hai `SslContext` từ TLS SNI:

- `api.example.test` dùng certificate/key dành cho API.
- `chat.example.test` dùng certificate/key dành cho Chat.
- Tên khác hoặc ClientHello không có SNI sẽ bị từ chối tại bước lookup.
- Sau handshake, `SelectedSniRecorder` ghi selected name vào `Channel.attr`.
- `VirtualHostHandler` chỉ phục vụ HTTP request khi HTTP `Host` hợp lệ và **khớp SNI**; trường hợp khác trả `400` hoặc `421`.
- `GET /health` trả body `api` hoặc `chat`. Chỉ để kiểm chứng virtual host, không mang logic nghiệp vụ.
- Không gọi blocking API bên trong TLS/HTTP handler.
- Bài demo lắng nghe `127.0.0.1:8443` (không mở Internet khi chưa harden).

Phần code dùng JDK TLS provider và **không cần Epoll hay native OpenSSL**. Certificate files do người triển khai cấp phát bên ngoài bài học; có thể là chứng chỉ test CA dùng cho lab hoặc certificate production hợp lệ. **Không** nhúng PEM private key vào source code.

### 10.1. Mã MultiDomainTlsServer.java

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http.DefaultFullHttpResponse;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpResponseStatus;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.HttpUtil;
import io.netty.handler.codec.http.HttpVersion;
import io.netty.handler.ssl.SniCompletionEvent;
import io.netty.handler.ssl.SniHandler;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;
import io.netty.util.AttributeKey;
import io.netty.util.Mapping;

import java.io.File;
import java.net.IDN;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.Map;

public final class MultiDomainTlsServer {
    static final int PORT = 8443;
    static final AttributeKey<String> SELECTED_SNI =
        AttributeKey.valueOf("demo.tls.selected-sni");

    // DNS-only strict policy for the demo.
    static String canonicalDnsName(String raw) {
        if (raw == null || raw.isEmpty()
                || raw.length() > 253
                || raw.startsWith(".")
                || raw.endsWith(".")) {
            return null;
        }
        try {
            String ascii = IDN.toASCII(
                    raw, IDN.USE_STD3_ASCII_RULES)
                .toLowerCase(Locale.ROOT);
            if (ascii.isEmpty() || ascii.length() > 253) {
                return null;
            }
            for (String label : ascii.split("\\.", -1)) {
                if (label.isEmpty() || label.length() > 63) {
                    return null;
                }
            }
            return ascii;
        } catch (IllegalArgumentException invalid) {
            return null;
        }
    }

    // Chỉ chấp nhận Host dạng DNS hoặc DNS:8443.
    // Không coi raw HTTP Host là trusted tenant identity.
    static String hostFromAuthority(String raw) {
        if (raw == null || raw.length() > 512
                || raw.isBlank()) {
            return null;
        }
        try {
            URI uri = URI.create("https://" + raw);
            if (uri.getHost() == null
                    || uri.getRawUserInfo() != null
                    || uri.getRawQuery() != null
                    || uri.getRawFragment() != null
                    || (uri.getRawPath() != null
                        && !uri.getRawPath().isEmpty())) {
                return null;
            }

            int port = uri.getPort();
            if (port != -1 && port != PORT) {
                return null;
            }

            String host = canonicalDnsName(uri.getHost());
            if (host == null) {
                return null;
            }

            // URI parser không được bỏ qua syntax lạ:
            // chỉ cho phép đúng DNS hoặc DNS:8443.
            String authority = uri.getRawAuthority();
            String expected = uri.getHost()
                + (port == -1 ? "" : ":" + port);
            if (!expected.equalsIgnoreCase(authority)) {
                return null;
            }
            return host;
        } catch (IllegalArgumentException invalid) {
            return null;
        }
    }

    private static SslContext serverContext(
            File chain, File privateKey) throws Exception {
        return SslContextBuilder
            .forServer(chain, privateKey)
            .sslProvider(SslProvider.JDK)
            .protocols("TLSv1.3", "TLSv1.2")
            .build();
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 4) {
            System.err.println(
                "Usage: java MultiDomainTlsServer "
                + "api-chain.pem api-key.pem "
                + "chat-chain.pem chat-key.pem");
            return;
        }

        SslContext api = serverContext(
            new File(args[0]), new File(args[1]));
        SslContext chat = serverContext(
            new File(args[2]), new File(args[3]));

        Map<String, SslContext> contexts = Map.of(
            "api.example.test", api,
            "chat.example.test", chat
        );

        // Chạy lookup nhanh trên EventLoop. Không đọc file,
        // không truy cập DB, không load cert mỗi ClientHello.
        Mapping<String, SslContext> strict = hostname -> {
            String dns = canonicalDnsName(hostname);
            if (dns == null) {
                throw new IllegalArgumentException(
                    "Invalid TLS SNI hostname");
            }
            SslContext selected = contexts.get(dns);
            if (selected == null) {
                throw new IllegalArgumentException(
                    "Unknown TLS SNI hostname");
            }
            return selected;
        };

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);
        try {
            Channel listening = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(
                    new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            // Mỗi Channel có một SniHandler stateful.
                            ch.pipeline()
                                .addLast("sni", new SniHandler(strict))
                                .addLast("capture",
                                    new SelectedSniRecorder())
                                .addLast("http",
                                    new HttpServerCodec(
                                        4096, 8192, 8192))
                                .addLast("aggregate",
                                    new HttpObjectAggregator(
                                        8 * 1024))
                                .addLast("virtual-host",
                                    new VirtualHostHandler());
                        }
                    })
                .bind("127.0.0.1", PORT)
                .sync() // Chờ chỉ ở main thread.
                .channel();

            System.out.println(
                "TLS multi-domain demo on 127.0.0.1:" + PORT);
            listening.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    // Nhận event kết quả SNI từ SniHandler.
    static final class SelectedSniRecorder
            extends ChannelInboundHandlerAdapter {
        @Override
        public void userEventTriggered(
                ChannelHandlerContext ctx, Object evt) {
            if (evt instanceof SniCompletionEvent) {
                SniCompletionEvent sni =
                    (SniCompletionEvent) evt;
                if (sni.isSuccess()) {
                    String canonical =
                        canonicalDnsName(sni.hostname());
                    ctx.channel()
                        .attr(SELECTED_SNI).set(canonical);
                }
            }
            ctx.fireUserEventTriggered(evt);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Không log raw credential hay toàn TLS input.
            System.err.println(
                "TLS/HTTP pipeline failure: "
                + cause.getClass().getSimpleName());
            ctx.close();
        }
    }

    static final class VirtualHostHandler
            extends SimpleChannelInboundHandler<FullHttpRequest> {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, FullHttpRequest req) {
            if (!req.decoderResult().isSuccess()) {
                respond(ctx,
                    HttpResponseStatus.BAD_REQUEST,
                    "Malformed request", false);
                return;
            }

            // Không có trusted SNI trên Channel → không route.
            String sni =
                ctx.channel().attr(SELECTED_SNI).get();
            if (sni == null) {
                respond(ctx,
                    HttpResponseStatus.valueOf(421),
                    "Unknown TLS authority", false);
                return;
            }

            // HTTP/1.1 yêu cầu Host; không chấp nhận duplicate.
            java.util.List<String> hostValues =
                req.headers().getAll(HttpHeaderNames.HOST);
            if (hostValues.size() != 1) {
                respond(ctx, HttpResponseStatus.BAD_REQUEST,
                    "Invalid Host", false);
                return;
            }

            String host = hostFromAuthority(hostValues.get(0));
            if (host == null) {
                respond(ctx, HttpResponseStatus.BAD_REQUEST,
                    "Invalid Host", false);
                return;
            }

            if (!sni.equals(host)) {
                respond(ctx, HttpResponseStatus.valueOf(421),
                    "Misdirected Request", false);
                return;
            }

            if (req.method() != HttpMethod.GET
                    || !"/health".equals(req.uri())) {
                respond(ctx, HttpResponseStatus.NOT_FOUND,
                    "Not found", false);
                return;
            }

            // Demo: chỉ route tới host được chọn;
            // production vẫn cần authN/authZ, tenant quota.
            boolean keepAlive = HttpUtil.isKeepAlive(req);
            respond(ctx, HttpResponseStatus.OK,
                "api.example.test".equals(sni) ? "api" : "chat",
                keepAlive);
        }

        private static void respond(
                ChannelHandlerContext ctx,
                HttpResponseStatus status,
                String message,
                boolean keepAlive) {
            byte[] payload =
                message.getBytes(StandardCharsets.UTF_8);
            FullHttpResponse response =
                new DefaultFullHttpResponse(
                    HttpVersion.HTTP_1_1, status,
                    Unpooled.wrappedBuffer(payload));

            response.headers().set(
                HttpHeaderNames.CONTENT_TYPE,
                "text/plain; charset=utf-8");
            HttpUtil.setContentLength(response, payload.length);
            HttpUtil.setKeepAlive(response, keepAlive);

            ChannelFuture write = ctx.writeAndFlush(response);
            write.addListener(keepAlive
                ? ChannelFutureListener.CLOSE_ON_FAILURE
                : ChannelFutureListener.CLOSE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            ctx.close();
        }
    }
}
```

### 10.2. Vì sao có hai lần kiểm tra tên miền?

Lần 1, `SniHandler` chọn certificate theo TLS ClientHello. Lần 2, `VirtualHostHandler` kiểm tra mỗi HTTP request để bảo đảm target authority được phép trên kết nối đó. Không thể bỏ lần 2 với suy luận “TLS đã chọn cert đúng thì request chắc chắn nhắm đến đúng tenant”.

Một client tự viết có thể chọn `SNI=api.example.test` rồi gửi `Host: chat.example.test`. Client certificate validation không cấm client tự gửi request với Host khác; đó là responsibility của server routing.

### 10.3. Vì sao dùng SniCompletionEvent?

`SniHandler` có thể được thay bằng `SslHandler` trong pipeline sau khi xử lý ClientHello. Vì vậy không nên giả định handler ứng dụng luôn có thể gọi `pipeline.get(SniHandler.class).hostname()`. `SniCompletionEvent` và một Channel attribute cho phép ghi lại quyết định chọn SNI trong giai đoạn thích hợp.

Event báo kết quả *lựa chọn context*; nó **không** có nghĩa TLS handshake đã thành công, peer đã xác thực hoặc client đã tin certificate. Muốn quan sát TLS handshake, dùng `SslHandshakeCompletionEvent`/`SslHandler.handshakeFuture()` và ghi nhận cause/trạng thái riêng.

### 10.4. Tại sao không dùng Channel.attr cho raw token?

Trong ví dụ, `SELECTED_SNI` chứa hostname được chuẩn hóa (không phải secret). Trong ứng dụng thật, không lưu raw bearer token/private key trong Channel attributes. Nếu có client authentication, chỉ lưu identity/principal đã xác thực và metadata tối thiểu, đồng thời cleanup tài nguyên khi Channel inactive.

### 10.5. Vì sao không dùng NIO group với Epoll channel?

Ví dụ dùng `NioEventLoopGroup` và `NioServerSocketChannel`, cùng transport family. Nếu cần native Epoll/KQueue, phải chọn cả EventLoopGroup và Channel đúng family, kiểm tra availability và dependency native; SNI/TLS logic vẫn là một lớp độc lập với transport I/O.

### 10.6. Điểm cần bổ sung trước production

- TLS 1.2 cipher policy, TLS 1.3 suites, handshake timeout và rate limit.
- Trust chain, certificate SAN, expiration, OCSP/revocation policy theo PKI.
- TLS certificate context lifecycle/rotation.
- HTTP header limits, request body caps và read/write timeouts.
- mTLS/client identity nếu ứng dụng yêu cầu.
- HTTP authentication, authorization và tenant isolation.
- Access logs đã redact và metrics theo tên virtual host đã whitelist.
- Integration tests cho hostname verification, cross-SNI Host, unknown SNI, keep-alive.
- Nếu thêm ALPN, chọn codec HTTP/1.1/HTTP/2 đúng cách.
- Bound connection/session count, CPU/memory và outbound queue.
- Monitoring và rollback khi một domain certificate bị lỗi.

## 11. Cấu hình TLS client: gửi SNI và bắt buộc hostname verification

Client HTTPS đúng phải:

1. Kết nối tới một IP/cổng (DNS hoặc `--resolve` có thể làm bước này).
2. Gửi **SNI đúng DNS hostname** server dự kiến.
3. Nhận certificate và **xác thực trust chain cùng SAN/hostname**.
4. Chỉ sau handshake hợp lệ mới gửi HTTP request với target `Host`/`:authority` tương ứng.

### 11.1. SSL context phía client không phải trust-all

```java
SslContext clientTls = SslContextBuilder.forClient()
    .sslProvider(SslProvider.JDK)
    .trustManager(new File("lab-ca.pem"))
    .build();
```

`lab-ca.pem` là CA certificate test để client tin các chứng chỉ demo đúng policy. Trong production dùng trust store được quản lý hoặc chain phù hợp; không chuyển sang `InsecureTrustManagerFactory` hay tắt hostname verification chỉ để làm test qua.

### 11.2. Chỉ định SNI và xác minh hostname với JDK SSLEngine

Khi dùng JDK TLS provider với Java 11+:

```java
SslHandler tls = clientTls.newHandler(
    channel.alloc(), "api.example.test", 8443);

javax.net.ssl.SSLEngine engine = tls.engine();
javax.net.ssl.SSLParameters params =
    engine.getSSLParameters();

// Tên DNS được gửi trong TLS ClientHello.
params.setServerNames(java.util.Collections.singletonList(
    new javax.net.ssl.SNIHostName("api.example.test")));

// Yêu cầu xác thực hostname theo HTTPS-style rules.
params.setEndpointIdentificationAlgorithm("HTTPS");
engine.setSSLParameters(params);

channel.pipeline().addFirst("tls", tls);
```

Hai ý độc lập: `setServerNames` quyết định **tên gửi trong SNI**, còn `setEndpointIdentificationAlgorithm("HTTPS")` bật **hostname verification** trong TLS engine theo chính sách HTTPS. Chỉ truyền peer host cho `newHandler(allocator, host, port)` là bước hữu ích nhưng khi security policy quan trọng vẫn cần xác minh endpoint identification và SNI behavior của provider thực tế.

**Không** đặt SNI là IP literal khi kết nối bằng địa chỉ IP; SNI `host_name` dành cho DNS name. Bạn có thể kết nối TCP tới IP loopback nhưng cấu hình TLS peer name/SNI bằng hostname DNS đích và verify certificate cho hostname đó.

## 12. Ví dụ Netty client chọn hostname trên loopback

Client sau đây kết nối tới `127.0.0.1:8443` nhưng cố ý dùng TLS SNI và HTTP Host là `api.example.test` hoặc `chat.example.test`. Nó tin certificate do `lab-ca.pem` ký và bật HTTPS hostname verification. Việc gắn TLS name bằng DNS dù TCP đích là IP hữu ích trong bài kiểm thử nhiều virtual hosts không cần sửa DNS thật.

### 12.1. Mã MultiDomainTlsClient.java

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.http.DefaultFullHttpRequest;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpClientCodec;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpUtil;
import io.netty.handler.codec.http.HttpVersion;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslProvider;

import javax.net.ssl.SNIHostName;
import javax.net.ssl.SSLEngine;
import javax.net.ssl.SSLParameters;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.util.Collections;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class MultiDomainTlsClient {
    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            System.err.println(
                "Usage: java MultiDomainTlsClient "
                + "lab-ca.pem api.example.test|chat.example.test");
            return;
        }

        String hostname = args[1];
        if (!"api.example.test".equals(hostname)
                && !"chat.example.test".equals(hostname)) {
            throw new IllegalArgumentException(
                "Unknown lab hostname");
        }

        SslContext ssl = SslContextBuilder.forClient()
            .sslProvider(SslProvider.JDK)
            .trustManager(new File(args[0]))
            .build();

        EventLoopGroup group = new NioEventLoopGroup(1);
        CompletableFuture<String> result =
            new CompletableFuture<>();
        Channel channel = null;

        try {
            channel = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        SslHandler tls = ssl.newHandler(
                            ch.alloc(), hostname, 8443);

                        SSLEngine engine = tls.engine();
                        SSLParameters parameters =
                            engine.getSSLParameters();
                        parameters.setServerNames(
                            Collections.singletonList(
                                new SNIHostName(hostname)));
                        parameters.setEndpointIdentificationAlgorithm(
                            "HTTPS");
                        engine.setSSLParameters(parameters);

                        ch.pipeline()
                            .addLast("tls", tls)
                            .addLast("http", new HttpClientCodec())
                            .addLast("aggregate",
                                new HttpObjectAggregator(
                                    8 * 1024))
                            .addLast("app",
                                new ResponseHandler(result));
                    }
                })
                .connect("127.0.0.1", 8443)
                .sync() // Chỉ main thread chờ connect.
                .channel();

            FullHttpRequest req = new DefaultFullHttpRequest(
                HttpVersion.HTTP_1_1,
                HttpMethod.GET, "/health");
            req.headers().set(
                HttpHeaderNames.HOST, hostname + ":8443");
            HttpUtil.setKeepAlive(req, false);
            HttpUtil.setContentLength(req, 0);

            channel.writeAndFlush(req).addListener(write -> {
                if (!write.isSuccess()) {
                    result.completeExceptionally(write.cause());
                    write.channel().close();
                }
            });

            String body = result.get(10, TimeUnit.SECONDS);
            System.out.println("Response body: " + body);
        } finally {
            if (channel != null) {
                channel.close().syncUninterruptibly();
            }
            group.shutdownGracefully().syncUninterruptibly();
        }
    }

    private static final class ResponseHandler
            extends SimpleChannelInboundHandler<FullHttpResponse> {
        private final CompletableFuture<String> result;

        ResponseHandler(CompletableFuture<String> result) {
            this.result = result;
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx,
                FullHttpResponse response) {
            if (!response.decoderResult().isSuccess()) {
                result.completeExceptionally(
                    new IllegalArgumentException(
                        "Malformed HTTP response"));
                ctx.close();
                return;
            }

            if (response.status().code() != 200) {
                result.completeExceptionally(
                    new IllegalStateException(
                        "HTTP status " + response.status()));
                return;
            }

            // SimpleChannelInboundHandler tự release
            // response sau callback; copy ra String ngay.
            result.complete(response.content().toString(
                StandardCharsets.UTF_8));
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            if (!result.isDone()) {
                result.completeExceptionally(
                    new java.nio.channels.ClosedChannelException());
            }
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            result.completeExceptionally(cause);
            ctx.close();
        }
    }
}
```

### 12.2. Kỳ vọng

```text
Client tới 127.0.0.1:8443, TLS SNI api.example.test:
  certificate SAN api.example.test được xác minh
  HTTP Host api.example.test:8443
  response 200, body "api"

Client tới 127.0.0.1:8443, TLS SNI chat.example.test:
  certificate SAN chat.example.test được xác minh
  HTTP Host chat.example.test:8443
  response 200, body "chat"
```

Nếu certificate API không hợp lệ cho `api.example.test` hoặc không được CA file tin cậy, **client phải thất bại ở TLS handshake**, không sửa bằng cách disable trust hoặc hostname verification.

### 12.3. Client vẫn phải kiểm soát TLS handshake failure

Trong sản phẩm thật, nên quan sát `SslHandler.handshakeFuture()` và `SslHandshakeCompletionEvent`, đặt handshake timeout và phân loại lỗi `certificate_unknown`, `unknown_ca`, hostname mismatch, ALPN mismatch. Demo dùng `CompletableFuture`/deadline và `exceptionCaught` cho ngắn gọn; đừng hiểu đó là bộ client production với retry policy, resolver/cache, pooling, tracing và circuit breaker đầy đủ.

### 12.4. SNI đúng nhưng Host sai

Nếu giữ TLS SNI `api.example.test` nhưng sửa HTTP Host thành `chat.example.test:8443`, client vẫn có thể hoàn tất TLS với cert API; server phải trả `421 Misdirected Request`. Đây là bài test quan trọng chứng minh lớp TLS certificate selection và lớp HTTP virtual-host routing không bị trộn lẫn.

## 13. Thử TLS thực tế bằng curl và OpenSSL

`EmbeddedChannel` giúp kiểm thử handler logic, nhưng **không thay thế handshake với peer thật**. Dùng loopback listener và certificate do lab CA ký, sau đó quan sát certificate, SNI, HTTP Host.

### 13.1. curl --resolve giữ nguyên SNI/hostname

Giả sử `lab-ca.pem` tin certificate của cả hai virtual hosts:

```bash
# Kết nối thực tới 127.0.0.1 nhưng URL hostname là api.example.test.
# SNI và hostname verification vẫn dùng api.example.test.
curl -v \
  --resolve api.example.test:8443:127.0.0.1 \
  --cacert lab-ca.pem \
  https://api.example.test:8443/health

# Virtual host thứ hai trên đúng một TCP port.
curl -v \
  --resolve chat.example.test:8443:127.0.0.1 \
  --cacert lab-ca.pem \
  https://chat.example.test:8443/health
```

Kỳ vọng body lần lượt là `api` và `chat`, SSL certificate chain hợp lệ và certificate SAN trùng hostname URL.

**Không dùng `curl -k` làm bằng chứng thành công.** `-k` vô hiệu verification; nó có thể che lỗi certificate SAN, trust chain hoặc expiry mà bài học đang cần phát hiện. Khi lab CA chưa cấu hình, hãy sửa trust setup thay vì tắt validation.

### 13.2. openssl s_client chỉ kiểm tra handshake

```bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -CAfile lab-ca.pem \
  -showcerts

openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername chat.example.test \
  -verify_hostname chat.example.test \
  -CAfile lab-ca.pem \
  -showcerts
```

Kiểm tra `Verify return code`, chuỗi SAN, certificate chain và TLS version/cipher. `openssl s_client` là công cụ quan sát TLS, không tự gửi HTTP request khi chỉ khởi chạy như trên.

### 13.3. Kiểm tra thiếu SNI hoặc unknown SNI

```bash
# Tùy bản OpenSSL có hỗ trợ -noservername:
openssl s_client \
  -connect 127.0.0.1:8443 \
  -noservername \
  -CAfile lab-ca.pem

# Chọn một SNI không có trong strict mapping:
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername unknown.example.test \
  -CAfile lab-ca.pem
```

Với strict mapping, cả hai tình huống **không được** rơi vào route API/Chat hợp lệ. Quan sát handshake failure/close; đừng assert chính xác TLS alert text theo một provider duy nhất.

### 13.4. Không dùng -resolve sai chiều

`curl --resolve` chỉ thay DNS resolution cho một hostname+port; nó **không** đổi URL authority. Muốn test mismatch SNI/Host, có thể dùng client Netty đã tách SNI và Host hoặc một HTTP/TLS test client cho phép cấu hình cả hai. Phân biệt rõ “host để kết nối” với “hostname để verify certificate”.

## 14. Kiểm thử HTTP authority gate bằng EmbeddedChannel

Lớp `VirtualHostHandler` cần test riêng: khi đã có selected SNI, một HTTP request chỉ được route tới cùng hostname. Test này **giả lập sự kiện SNI đã chọn**, không giả lập TLS ClientHello hay certificate negotiation.

### 14.1. Mã VirtualHostEmbeddedTest.java

Đặt test trong cùng package với `MultiDomainTlsServer` để truy cập các nested classes package-private.

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.DefaultFullHttpRequest;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpVersion;
import io.netty.handler.ssl.SniCompletionEvent;

public final class VirtualHostEmbeddedTest {
    static FullHttpRequest request(String host) {
        FullHttpRequest r = new DefaultFullHttpRequest(
            HttpVersion.HTTP_1_1, HttpMethod.GET, "/health");
        if (host != null) {
            r.headers().set(HttpHeaderNames.HOST, host);
        }
        return r;
    }

    static void check(String sni, String host,
                      int expectedStatus, String expectedBody) {
        EmbeddedChannel ch = new EmbeddedChannel(
            new MultiDomainTlsServer.SelectedSniRecorder(),
            new MultiDomainTlsServer.VirtualHostHandler());

        try {
            if (sni != null) {
                // Event nhân tạo: chỉ test routing sau SNI,
                // KHÔNG chứng minh certificate selection.
                ch.pipeline().fireUserEventTriggered(
                    new SniCompletionEvent(sni));
            }

            FullHttpRequest input = request(host);
            ch.writeInbound(input);

            FullHttpResponse out = ch.readOutbound();
            if (out == null) {
                throw new AssertionError("Missing HTTP response");
            }
            try {
                if (out.status().code() != expectedStatus) {
                    throw new AssertionError(
                        "Wrong status: " + out.status());
                }
                String body = out.content().toString(
                    java.nio.charset.StandardCharsets.UTF_8);
                if (!expectedBody.equals(body)) {
                    throw new AssertionError(
                        "Wrong response body: " + body);
                }
            } finally {
                // readOutbound chuyển ownership cho test.
                out.release();
            }

            if (input.refCnt() != 0) {
                throw new AssertionError(
                    "Inbound FullHttpRequest was not released");
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    public static void main(String[] args) {
        check("api.example.test", "api.example.test:8443",
              200, "api");
        check("chat.example.test", "chat.example.test:8443",
              200, "chat");

        // SNI khác Host: không route nhầm tenant.
        check("api.example.test", "chat.example.test:8443",
              421, "Misdirected Request");

        // Không có Host hoặc Host sai cú pháp.
        check("api.example.test", null,
              400, "Invalid Host");

        // Trường hợp không có selected SNI.
        check(null, "api.example.test:8443",
              421, "Unknown TLS authority");

        System.out.println("Virtual-host routing checks passed");
    }
}
```

### 14.2. Invariant mà test chứng minh

- Cùng HTTP `/health` nhưng selected SNI khác tạo response đúng virtual host.
- SNI=API nhưng Host=Chat bị từ chối `421`.
- Không có Host → `400`.
- Không có selected SNI → không route, trả `421`.
- Handler `SimpleChannelInboundHandler<FullHttpRequest>` tự release inbound request; test kiểm tra `refCnt()==0`.
- Test sở hữu outbound `FullHttpResponse` sau `readOutbound()` và release đúng một lần.

### 14.3. Giới hạn: không test certificate thật

`SniCompletionEvent` trong ví dụ test được **tự tạo ra**. Nó không chứng minh Netty `SniHandler` đã parse ClientHello hoặc chọn certificate SAN đúng. Cần một TLS integration test dùng client/CA và kết nối socket thật như phần 13 để kiểm tra toàn đường dữ liệu. Tránh báo “SNI integration PASS” chỉ nhờ attr test.

### 14.4. Test khi một Channel nhận nhiều HTTP requests

Trong pipeline production có keep-alive, selected SNI thuộc **connection** nhưng Host thuộc **từng request**. Bài test nâng cao nên gửi hai requests: thứ nhất Host API hợp lệ, thứ hai Host Chat trên cùng Channel đã chọn SNI API. Server phải từ chối request thứ hai; không dùng cache route của request đầu làm sự cho phép vô điều kiện.


## 15. SNI kết hợp ALPN: HTTP/1.1 và HTTP/2 cùng TLS listener

Khi server hỗ trợ HTTP/2 qua TLS, `SniHandler` và ALPN phối hợp nhưng giải quyết **hai câu hỏi khác nhau**: SNI chọn context/chứng chỉ theo tên DNS; ALPN chọn application protocol như `h2` hoặc `http/1.1`; sau đó application gắn HTTP codec phù hợp và kiểm tra authority/authorization cho từng request/stream.

```mermaid
flowchart TD
    A["TLS ClientHello"] --> B["SniHandler chọn SslContext"]
    B --> C["SslHandler TLS/ALPN"]
    C --> D{"Selected protocol"}
    D -->|"http/1.1"| E["HttpServerCodec + Host validation"]
    D -->|"h2"| F["Http2FrameCodec + MultiplexHandler"]
    F --> G["Per-stream :authority validation"]
    E --> H["Business + tenant ACL"]
    G --> H
```

### 15.1. ALPN phải nằm trong server TLS context

Ví dụ cấu hình rời cho một hostname:

```java
import io.netty.handler.ssl.ApplicationProtocolConfig;
import io.netty.handler.ssl.ApplicationProtocolNames;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;
import java.io.File;

SslContext apiContext = SslContextBuilder
    .forServer(new File("api-chain.pem"),
               new File("api-key.pem"))
    .sslProvider(SslProvider.JDK)
    .applicationProtocolConfig(
        new ApplicationProtocolConfig(
            ApplicationProtocolConfig.Protocol.ALPN,
            ApplicationProtocolConfig.SelectorFailureBehavior.NO_ADVERTISE,
            ApplicationProtocolConfig.SelectedListenerFailureBehavior.ACCEPT,
            ApplicationProtocolNames.HTTP_2,
            ApplicationProtocolNames.HTTP_1_1))
    .build();
```

Đây là **minh họa cấu hình**, không phải file Java đầy đủ; ví dụ server phần 10 chỉ nói HTTP/1.1 và chưa bật HTTP/2. Muốn dùng h2 phải kiểm tra JDK/provider hỗ trợ ALPN, gắn `ApplicationProtocolNegotiationHandler` sau TLS và chọn `Http2FrameCodec`/`Http2MultiplexHandler` khi protocol được chọn là `h2`. Không gửi HTTP/2 frames qua `HttpServerCodec`.

### 15.2. Kiểm tra HTTP/2 :authority

HTTP/2 dùng pseudo-header `:authority` trên từng stream. Tùy pipeline, ứng dụng có thể đọc trực tiếp `Http2Headers.authority()` hoặc dùng `Http2StreamFrameToHttpObjectCodec` và kiểm tra quy tắc chuyển đổi sang HTTP objects. Không giả định mọi adapter đều biến nó thành HTTP/1.1 `Host` giống nhau.

```text
TLS SNI api.example.test:
  Stream 1 :authority api.example.test  → route nếu được phép
  Stream 3 :authority chat.example.test → 421 theo strict demo
```

**Ngoại lệ cần hiểu:** HTTP/2 có thể tái sử dụng/coalesce TLS connections giữa nhiều origins trong điều kiện được phép, thường liên quan certificate SAN và thẩm quyền của server. Quy tắc SNI=authority của demo là chính sách bảo thủ, không phải lệnh cấm tuyệt đối cho mọi HTTP/2 deployment. Một server hỗ trợ coalescing phải **chứng minh có thẩm quyền** phục vụ authority khác SNI và không làm sai tenant ACL, cache, routing, header/connection state; `421 Misdirected Request` là phản hồi hữu ích khi không thể phục vụ.

### 15.3. ALPN không chứng minh tenant identity

ALPN `h2` nói rằng hai phía đồng ý HTTP/2, không chứng minh client thuộc tenant nào hoặc stream nào được phép. Authentication/authorization vẫn phải thực hiện độc lập, đặc biệt trên multiplexed connections.

### 15.4. HTTP/3 không dùng SniHandler TCP theo cách này

HTTP/3 sử dụng QUIC/TLS 1.3 trên UDP. QUIC vẫn có thông tin tên server/ALPN thích hợp nhưng không đơn giản đưa `SniHandler` TCP và `SslHandler` này vào `NioDatagramChannel`. Cần stack QUIC/HTTP3, đúng phiên bản/native dependencies và test riêng.

## 16. SNI và mTLS cho nhiều tên miền

SNI cho phép server chọn TLS context có chính sách client authentication riêng:

```text
api.example.test:
  Server certificate A, HTTP bearer/session auth

internal.example.test:
  Server certificate B, yêu cầu mTLS client certificate
  Trust CA nội bộ riêng, mapping certificate→principal
```

Ví dụ cấu hình (đặt imports cần thiết trong source):

```java
SslContext internal = SslContextBuilder
    .forServer(new File("internal-chain.pem"),
               new File("internal-key.pem"))
    .sslProvider(SslProvider.JDK)
    .trustManager(new File("trusted-client-ca.pem"))
    .clientAuth(ClientAuth.REQUIRE)
    .build();
```

`ClientAuth` là `io.netty.handler.ssl.ClientAuth`. Trong hệ thống thật, client certificate cần được verify, mapping identity, revocation/policy và authorization ứng dụng; một certificate thuộc CA tin cậy **không tự cấp quyền** gọi mọi API.

### 16.1. mTLS policy được chọn trong handshake

Server cần xác định có yêu cầu client certificate hay không **trước khi handshake hoàn tất**. SNI có thể giúp chọn context mTLS phù hợp. Không đợi HTTP Host mới cố chuyển một kết nối đã handshake sang mTLS REQUIRE.

### 16.2. Proxy thay đổi ranh giới client identity

Nếu proxy terminate mTLS và gửi thông tin client cert qua headers nội bộ, backend chỉ được tin headers khi kết nối proxy→backend được xác thực và proxy đã xóa/ghi đè giá trị do Internet client tự gửi. SNI/Host/`X-Client-Cert` đều là các tín hiệu khác nhau; cần trust boundary cụ thể.

## 17. Xoay vòng chứng chỉ và cập nhật SNI mapping

Multi-domain listener có nhiều certificate hết hạn/rotate độc lập. Không nên load PEM lại **cho mỗi ClientHello**, vì file I/O và `SslContext` initialization có thể block EventLoop, tiêu CPU và giữ nhiều TLS engines.

### 17.1. Những thay đổi cần quản lý

- Gia hạn certificate, thay intermediate chain/CA.
- Rotate private key hoặc thu hồi key bị nghi lộ.
- Thêm/bớt hostname/tenant; thay mapping và certificate SAN.
- Đổi cipher/TLS versions, ALPN policy hoặc mTLS trust.
- Thay wildcard certificate bằng SAN/tenant-specific cert.
- Kiểm tra certificate ở từng edge/proxy hop.

### 17.2. Mô hình cập nhật an toàn

```mermaid
flowchart LR
    A["Cert rotation event"] --> B["Off-EventLoop: load/validate PEM"]
    B --> C["Build new SslContext"]
    C --> D["Canary TLS cert/SAN test"]
    D --> E["Atomic mapping snapshot swap"]
    E --> F["New TLS handshakes use new context"]
    E --> G["Existing SSL engines remain active"]
    G --> H["Retire old context when safe"]
```

Ví dụ ý tưởng cho map đã kiểm tra:

```java
AtomicReference<Map<String, SslContext>> live =
    new AtomicReference<>(initialValidatedContexts);

Mapping<String, SslContext> resolver = hostname -> {
    String dns = canonicalDnsName(hostname);
    if (dns == null) {
        throw new IllegalArgumentException("Invalid SNI");
    }
    SslContext chosen = live.get().get(dns);
    if (chosen == null) {
        throw new IllegalArgumentException("Unknown SNI");
    }
    return chosen;
};

// Chỉ sau khi đã kiểm tra data/certificate mới:
live.set(Map.copyOf(newValidatedContexts));
```

Các tên như `initialValidatedContexts` và `newValidatedContexts` là biến của control plane ứng dụng, không tự được Netty cung cấp.

### 17.3. Không release native context trước khi an toàn

`AtomicReference.set` **không** hoàn thành resource lifecycle. Với native `ReferenceCountedOpenSslContext`, cần bảo vệ đường lookup đang chạy, SSL engines sử dụng context cũ, cancellation/handshake race, và chính sách retain/release đúng của phiên bản Netty đang dùng. Không đơn giản gọi `old.release()` ngay sau swap. Có thể phải dùng state manager có reference ownership và retire an toàn.

JDK contexts cũng cần quản lý cache/old instances khi số tenant lớn, dù không nhất thiết dùng cùng cơ chế reference counting của native OpenSSL.

### 17.4. Existing connections không đổi certificate

Certificate của TLS session được chọn trong handshake. Rotation map ảnh hưởng chủ yếu đến **handshakes mới**, không tự đổi certificate của mọi connection đã thiết lập. Nếu key bị revoke cần cắt các kết nối cũ, phải có graceful drain/disconnect policy cùng deadline.

### 17.5. Checklist rotation

1. Validate PEM chain, private key, SAN, validity period và policy.
2. Khởi tạo context mới ngoài EventLoop.
3. Chạy TLS client có hostname verification qua loopback/canary.
4. Thử cả hai host và trường hợp unknown SNI/Host mismatch.
5. Swap snapshot có bảo vệ lifecycle.
6. Quan sát cert serial/expiry và handshake metrics trên **kết nối mới**.
7. Retire old contexts đúng lúc; không gây use-after-release/leak.
8. Rollback khi chứng chỉ/mapping mới lỗi, không tự quay lại key đã bị thu hồi.

## 18. Bảo mật virtual host: domain fronting và authority confusion

| Tình huống | Rủi ro | Chính sách |
| --- | --- | --- |
| SNI API, HTTP Host Chat | Domain fronting/misdirected route | Strict reject 421 hoặc coalescing policy được chứng minh |
| Thiếu SNI hoặc unknown | Default tenant/cert không mong muốn | Fail handshake hoặc benign default có guard |
| Host đúng nhưng user không được auth | Truy cập dữ liệu tenant | Authentication và authorization độc lập |
| Tin `X-Forwarded-Host` từ Internet client | Virtual-host routing spoof | Chỉ trust reverse proxy đã xác thực |
| Wildcard map quá rộng | Tenant/subdomain takeover | Tenant ownership, cert SAN và allowlist |
| IDN/homograph hostname | Dẫn nhầm virtual host | Canonicalization và policy IDNA |
| Chứng chỉ quá hạn | TLS clients từ chối | Alert/canary rotation |
| TLS client bỏ hostname verification | Certificate sai vẫn được chấp nhận | Bật HTTPS endpoint identification |
| HTTP/2 coalescing không xét authority | Bypass tenant isolation | Per-stream authority/ACL checks |

### 18.1. Không dùng SNI làm user authorization

Client có thể tự gửi một SNI name bất kỳ. Đó chỉ là input cho TLS server certificate selection. Không dựa trên SNI để xác định user đã đăng nhập, owner của hostname, mTLS client identity hoặc quyền truy cập resource.

### 18.2. Host header injection

HTTP `Host`/`:authority` có thể bị attacker sửa. Không dùng trực tiếp để tạo password reset links, OAuth redirect URLs, tenant file paths, dynamic certificate lookup hoặc unbounded metrics labels. Validate authority với public virtual-host configuration, rồi kiểm tra authorization theo tenant.

### 18.3. SNI và privacy

Trong TLS thường không có ECH, SNI hostname có thể quan sát được trên ClientHello dù payload HTTP đã mã hóa. TLS 1.3 không tự che SNI. Nếu bảo mật tên miền truy cập là yêu cầu, nghiên cứu ECH/edge support riêng; không nói SNI đã được mã hóa chỉ vì TLS 1.3.

### 18.4. IP literal/no-SNI monitoring

Health checks gọi `https://127.0.0.1:8443` thường không gửi DNS SNI nên strict mapping từ chối. Giải pháp đúng là cấu hình DNS hostname và override DNS resolution bằng `curl --resolve` hoặc client TLS được cấu hình đúng, không bật accept-all default cert để qua bài kiểm tra.

## 19. Resource limits: TLS handshake và SNI flood

Một public TLS listener phải chống ClientHello không hợp lệ, các kết nối bỏ dở handshake và quá nhiều SSL engines. Multi-SNI có thêm rủi ro tạo metric/log labels theo hostname attacker tự nhập.

### 19.1. Các giới hạn tối thiểu

- Số TCP connections, concurrent handshakes và handshakes/giây.
- TLS handshake timeout và deadline cho ClientHello chưa hoàn tất.
- Giới hạn độ dài ClientHello/SNI, header/hostname parsing.
- Admission theo network source/tenant nhưng không coi IP là user identity.
- Bounded `SslContext` count và thời gian sống native resources.
- TLS cipher/versions/certificate chain limits và mTLS policy.
- Max HTTP headers/body, HTTP/2 streams nếu có.
- `Channel.isWritable()` và hard outbound pending bytes quota.
- Async/bounded work cho certificate loading và control-plane updates.
- Metrics cho unknown/malformed SNI nhưng không log raw hostname vô hạn.

### 19.2. Không tạo SslContext trong SniHandler mapping

Sai:

```java
Mapping<String, SslContext> slow = sni -> {
    // SAI: chặn EventLoop và cấp phát TLS context mỗi handshake.
    return SslContextBuilder.forServer(
        new File("cert.pem"), new File("key.pem")).build();
};
```

Thay bằng lookup bất biến O(1) hoặc mapping được quản lý an toàn. Không gọi JDBC/HTTP client đồng bộ hay đọc file trên EventLoop khi chọn SNI. Nếu phải provision certificate mới, làm ở control-plane trước khi mở public hostname.

### 19.3. SSL/TLS bytes vẫn có ownership

`SslHandler` nhận encrypted `ByteBuf` và chuyển thành plaintext buffers cho HTTP codec. Các handler phía dưới vẫn phải release đúng owner theo Netty reference counting. `SimpleChannelInboundHandler<FullHttpRequest>` thường auto-release inbound; `writeAndFlush(response)` chuyển ownership outbound cho pipeline.

TLS không tự ngăn ByteBuf leak. Khi chuyển dữ liệu sang executor async, dùng bounded copy hoặc retain có release ở mọi nhánh success/failure/cancellation, và quản lý output khi client đọc chậm.

### 19.4. Slow handshake và EventLoop starvation

Attacker có thể mở nhiều socket, gửi vài bytes ClientHello rồi ngừng. Cần timeout, connection admission và metrics để tránh giữ buffers/FD vô hạn. Với proxy/load balancer, phải hiểu IP source theo trusted boundary trước khi rate limit; không tin raw `X-Forwarded-For` do bất kỳ client gửi.

## 20. Quan sát và quản trị multi-SNI

Metrics nên tách kết quả chọn tên miền, handshake và HTTP routing:

| Metric | Mục đích |
| --- | --- |
| `tls_handshake_total{result=...}` | TLS handshake success/failure |
| `tls_sni_selection_total{host=...}` | Những host đã match allowlist |
| `tls_sni_rejected_total{reason=...}` | Missing/unknown/malformed SNI |
| `tls_handshake_duration_seconds` | Handshake p95/p99 latency |
| `tls_alpn_selected_total{protocol=...}` | h2/http1 negotiation outcome |
| `tls_certificate_expiry_timestamp_seconds{context=...}` | Certificate sắp hết hạn |
| `tls_context_reload_total{result=...}` | Rotation success/failure |
| `tls_context_active_count` | Contexts còn sống |
| `http_authority_mismatch_total` | SNI khác Host/:authority |
| `http_421_total` | Request bị từ chối vì misdirection |
| `tls_connections_active{host=...}` | Connections theo host allowlisted |
| `netty_direct_memory_bytes` | Memory pressure ở allocator |
| `tls_client_auth_failures_total` | mTLS failures |
| `eventloop_task_delay_seconds` | Phát hiện EventLoop bị kẹt |

### 20.1. Không đưa raw SNI thành metric label

Attacker có thể gửi hàng triệu tên ngẫu nhiên. Nếu metric label là raw SNI, cardinality có thể tăng vô hạn. Chỉ dùng hostname **đã thuộc allowlist** hoặc nhãn `host="other"` cho unknown, kèm reason class. Log sampling và redaction giúp giảm log flood.

### 20.2. Lỗi certificate khác lỗi HTTP 421

Certificate mismatch thường xảy ra trước HTTP, lúc TLS handshake hoặc hostname verification. HTTP `421` chỉ xuất hiện sau khi TLS được thiết lập và HTTP handler phát hiện authority không được phục vụ theo policy. ALPN/HTTP2 codec mismatch là lớp khác nữa. Phân loại chính xác để không chữa nhầm bằng cách bỏ TLS validation.

### 20.3. Theo dõi certificate rotation per hostname

Một domain có thể lỗi sau deploy trong khi domain khác vẫn hoạt động. Giám sát certificate expiry, selected context và handshake failure theo domain đã whitelist, cùng rollback/canary policy; không chỉ dựa vào một chỉ số tổng của listener.

## 21. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Client thấy cert của tên khác | Thiếu/sai SNI, default mapping | ClientHello SNI, map, cert SAN |
| Certificate hostname mismatch | Certificate không có DNS SAN đúng | SAN + HTTPS hostname verifier |
| `unknown_ca` | Client không tin chain/thiếu intermediate | Trust store, CA file, chain |
| TLS fail khi dùng URL IP | Client không gửi DNS SNI | DNS URL + `--resolve` |
| Unknown SNI trả 200 API | Default context + route thiếu guard | Fail handshake hoặc benign fallback |
| SNI API, Host Chat được route | HTTP authority check thiếu | Strict compare / 421 |
| TLS OK nhưng HTTP parser fail | Codec đặt sai thứ tự hoặc ALPN sai | Pipeline ordering |
| h2 ALPN thành công nhưng request fail | Thiếu HTTP/2 frame/stream codec | ALPN route/Http2MultiplexHandler |
| CPU tăng khi nhiều handshakes | Tạo context trong EventLoop | Preload + map lookup |
| Native memory tăng sau rotation | Contexts/engines chưa retire an toàn | Lifecycle, references |
| Cert đã rotate nhưng client còn thấy cũ | Connection cũ, proxy cache/TLS edge khác | New connections, check từng hop |
| Một hostname không hoạt động | Sai cert/key/SAN/tenant map | Per-host integration tests |
| mTLS client sai trust CA | SNI chọn sai clientAuth/trust policy | Context config theo host |
| IDN/trailing-dot mismatch | Canonicalization khác nhau | Normalize/test |
| No-SNI monitoring fail | Health probe bỏ DNS name | SNI-aware health checks |
| 421 tăng sau bật HTTP/2 | Coalescing khác strict routing policy | Authority/coalescing review |
| TLS link error sau nâng Netty | Module/class/native version lệch | Dependency graph/BOM |

### 21.1. Ba tầng chẩn đoán

```text
TLS SNI / certificate:
  Chọn context nào? Certificate có SAN/chain đúng không?

TLS ALPN:
  Hai phía nói h2 hay http/1.1? Codec có match không?

HTTP authority / application:
  Host/:authority nào? Có được phép trên connection này?
  Credential và tenant authorization có hợp lệ không?
```

Không gộp mọi lỗi thành “SSL error” rồi retry vô hạn. Ghi nguyên nhân ở mức phù hợp, không lộ private keys, credential hoặc payload ClientHello thô.


## 22. Ma trận kiểm thử SNI và virtual-host routing

Một bài test chỉ kết nối thành công đến `api.example.test` là chưa đủ. Cần test **positive**, **negative**, **boundary** và **lifecycle**, trong đó mỗi test phân biệt chứng cứ TLS và chứng cứ HTTP.

| Test | Hành vi kỳ vọng | Tầng |
| --- | --- | --- |
| SNI API, cert API, Host API | TLS verify PASS, HTTP 200 `api` | TLS + HTTP |
| SNI Chat, cert Chat, Host Chat | TLS verify PASS, HTTP 200 `chat` | TLS + HTTP |
| SNI API, Host Chat | TLS PASS, HTTP 421 theo strict policy | HTTP authority |
| SNI Chat, Host API | TLS PASS, HTTP 421 theo strict policy | HTTP authority |
| SNI không có trong map | Handshake bị từ chối | SNI mapping |
| ClientHello không có SNI | Handshake bị từ chối theo demo | SNI mapping |
| SNI là IP literal | Reject hoặc no-SNI policy, không route tenant | SNI policy |
| SNI viết hoa/thường | Normalize nhất quán | Canonicalization |
| SNI tên miền có trailing dot | Strict demo reject; không rơi sang host khác | Canonicalization |
| SNI suffix attacker | Không nhận certificate/tenant thật | Allowlist |
| HTTP Host sai cú pháp | HTTP 400 | HTTP parser/route |
| HTTP Host trống hoặc duplicate | HTTP 400 | HTTP route |
| HTTP Host chứa port sai | HTTP 400 | Authority policy |
| Certificate SAN không khớp | Client hostname verify FAIL | TLS client |
| Certificate chain không được tin | Client trust verification FAIL | TLS client |
| Certificate hết hạn | Client verify FAIL, alert trước expiry | PKI |
| Private key/certificate không khớp | Context build/handshake fail | TLS config |
| SNI API nhưng cert bị đổi nhầm | Client verify FAIL | SNI/cert mapping |
| TLS 1.2 vs TLS 1.3 | Negotiation phù hợp policy | TLS provider |
| ALPN h2 vs http/1.1 | Đúng codec và handshake | ALPN/HTTP |
| HTTP/2 cross-authority stream | Reject hoặc coalescing policy kiểm chứng | H2 stream |
| HTTP/2 nhiều streams cùng connection | Quota/ACL per-stream đúng | H2 multiplex |
| Keep-alive nhiều Host requests | Mỗi request được validate riêng | HTTP/1.1 |
| mTLS internal host | Client cert đúng CA/policy | TLS mTLS |
| mTLS cert sai hoặc thiếu | Reject đúng tenant/policy | TLS mTLS |
| Rotation cert mới | Handshake mới thấy cert mới | Lifecycle |
| Connection cũ sau rotation | Không crash/leak, drain theo policy | Lifecycle |
| Parallel handshakes khi rotation | Không race/use-after-release | Concurrency |
| Handshake flood | CPU/buffer/FD trong quota | Security/perf |
| Slow ClientHello | Timeout, giải phóng connection | Security |
| Proxy TLS termination | SNI/Host của từng hop đúng | Integration |
| Native TLS provider khác | ALPN, SNI và cert verification đúng | Portability |
| IDNA/Punycode host | Canonicalization consistent | Internationalization |
| Logs/metrics unknown SNI | Không nổ cardinality, không lộ secrets | Observability |

### 22.1. Tách test routing khỏi test TLS

`VirtualHostEmbeddedTest` ở phần 14 tạo `SniCompletionEvent` nhân tạo. Nó **chỉ** chứng minh HTTP routing theo attr. Các test client/server qua socket dùng `curl --resolve`, OpenSSL hoặc Netty TLS client mới xác minh được certificate lựa chọn từ ClientHello.

### 22.2. So sánh cert bằng SAN, không chỉ body HTTP

Một server có thể trả body `api` cho cả hai hostname nhưng chọn sai cert; khi dùng `curl -k` test vẫn “pass” giả. Bài kiểm tra phải xác minh trust chain + hostname SAN bằng client đúng chuẩn và có thể kiểm tra fingerprint/serial trong certificate inventory.

### 22.3. Thử proxy theo từng TLS hop

Trong production có ingress/CDN, hãy ghi:

```text
Browser → Edge:
  TLS SNI của browser là gì?
  Certificate nào được edge trả?
  ALPN chọn h2 hay http/1.1?

Edge → Netty:
  Có TLS không?
  SNI upstream là gì?
  Certificate backend được verify như thế nào?
  HTTP Host / :authority có được forward đúng?
```

Nếu TLS chỉ kết thúc ở proxy, Netty không trực tiếp chọn certificate cho ClientHello của browser. Không kết luận “Netty SNI lỗi” chỉ vì một hostname được edge route sai.

## 23. Checklist trước khi phục vụ nhiều domain trong production

Checklist được thiết kế cho code review, deployment review và vận hành. Điền PASS/FAIL theo **bằng chứng**, không chỉ nói “đã cấu hình”.

| Hạng mục | Câu hỏi cần PASS | Bằng chứng |
| --- | --- | --- |
| Domain inventory | Những host nào được phục vụ? Ai sở hữu? | Hostname allowlist |
| Certificate SAN | Cert mỗi host có SAN đúng? | Verification test |
| Trust/chain | Client tin chain, key/chain đúng? | TLS client strict check |
| SNI selection | Có chọn đúng context theo ClientHello? | TLS handshake test |
| Unknown/missing SNI | Default/fail policy được xác định? | Negative tests |
| Normalization | Case, IDN, port/trailing-dot đúng policy? | Parser unit tests |
| HTTP authority | Host/:authority được validate? | Routing tests, 400/421 |
| Tenant permissions | Không dùng SNI như authN/authZ? | Security review |
| HTTP/2 | ALPN, codec, coalescing policy đúng? | H2 interoperability tests |
| mTLS nếu có | Client cert trust/identity theo host? | mTLS tests |
| TLS policy | Versions, cipher, timeout phù hợp? | TLS scanner/config review |
| Transport | EventLoopGroup/Channel cùng family? | NIO/native target test |
| Backpressure | Inflight/outbound bytes có cap? | Load/slow-client tests |
| Native lifecycle | Old contexts/engines retire an toàn? | Rotation concurrency tests |
| Certificate rotation | Canaries và rollback có sẵn? | Runbook/drill |
| Proxy hops | TLS SNI/Host từng hop được xác định? | End-to-end trace |
| Observability | Per-host metrics bounded cardinality? | Dashboard/alerts |
| Secrets | PEM keys/password không vào logs/artifacts? | Secret management review |
| Rollout | Có canary, SLO, rollback? | Deployment plan |

### 23.1. Mẫu quyết định cấu hình

```text
Listener: 127.0.0.1:8443 (lab)
Protocol: HTTPS HTTP/1.1, JDK TLS, Java NIO
Domains:
  api.example.test  → api SslContext
  chat.example.test → chat SslContext
SNI policy: strict; no SNI/unknown SNI rejected
HTTP Host policy: must equal selected SNI
Authority mismatch: HTTP 421 + close
Invalid/duplicate Host: HTTP 400 + close
Certificates: test CA + per-host DNS SAN, verified by client
TLS version policy: TLSv1.3/TLSv1.2 per configured provider
ALPN: not enabled in demo
mTLS: not enabled in demo
Rotation: offline/canary before atomic replacement
Byte quotas/handshake caps: required before public rollout
Status: learning demo; not a hardened Internet service
```

Đây là template minh họa, không mô tả trạng thái thực tế của workspace hay môi trường deployment cụ thể. Đừng sao chép production secret hoặc private key vào tài liệu.

### 23.2. Quy trình canary/rollback

1. Triển khai đúng certificate/mapping trong môi trường staging.
2. Chạy TLS/hostname tests cho **từng** domain.
3. Chạy mismatched SNI/Host và no-SNI tests.
4. Kiểm tra reverse proxy/CDN, HTTP1/h2 nếu có.
5. Canary một phần traffic, ghi handshake failures, `421` và latency.
6. Tăng traffic theo SLO nếu không có regression.
7. Khi rollback, không bỏ qua trạng thái SSL engines còn sử dụng context cũ.
8. Giữ lịch rotation/expiry alert để tránh sự cố tái diễn.

## 24. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chờ đọc HTTP Host mới chọn TLS certificate | Quá muộn sau handshake | SNI chọn SslContext ở ClientHello |
| Một certificate mặc định cho mọi hostname | Hostname verification fail | SAN hoặc per-domain cert |
| Tin SNI là user authentication | Client tự giả hostname | AuthN/authZ độc lập |
| Tin SNI và Host luôn bằng nhau | Domain fronting/misdirected route | Validate authority từng request |
| Default context route vào tenant thật | Unknown-SNI confusion | Strict SNI hoặc benign default |
| So sánh hostname bằng `startsWith` | Suffix/domain spoofing | Canonicalize + exact allowlist |
| Bỏ qua IP/no-SNI client behavior | Health checks fail | DNS name + `--resolve` |
| Client dùng trust-all | Che lỗi CA/SAN/expiry | Trust chain và hostname verification |
| Bỏ hostname verification nhưng vẫn set SNI | MITM/cert mismatch không bị chặn | Endpoint identification `HTTPS` |
| Cho rằng wildcard phủ mọi cấp | Certificate mismatch | Kiểm tra đúng SAN/wildcard rules |
| Gán SNI bằng URL/path/port | ClientHello extension sai ý nghĩa | Chỉ gửi DNS hostname |
| Đưa HTTP codec trước SniHandler/SslHandler | HTTP parser đọc TLS bytes | Đúng pipeline TLS trước HTTP |
| Nhầm ALPN với SNI | Chọn sai codec/cert | SNI chọn domain, ALPN chọn protocol |
| Bật HTTP/2 nhưng vẫn chỉ có HttpServerCodec | Binary framing lỗi | Http2 frame/stream codecs |
| Bỏ qua :authority trên HTTP/2 streams | Route nhầm tenant | Per-stream authority validation |
| Áp strict SNI=authority không cân nhắc H2 coalescing | 421 quá nhiều | Documented coalescing policy |
| Tạo SslContext ở mỗi handshake | Block EventLoop, tốn CPU/memory | Preload, cached mapping |
| Tự đổi map nhưng release old native context ngay | Race/use-after-release | Lifecycle-aware rotation |
| Chỉ kiểm tra cert mới trên connection cũ | Không thấy cert mới | Test new TLS handshakes |
| Dùng `curl -k` xác minh SAN | Test pass giả | Dùng `--cacert`, verify hostname |
| Chỉ test EmbeddedChannel attr | Không chứng minh TLS/cert | Socket TLS integration test |
| Log raw unknown SNI làm metric label | Cardinality explosion | Bounded host labels |
| Bỏ qua handshake timeouts | Slow-ClientHello DoS | Deadline + connection quotas |
| Trust `X-Forwarded-Host` trực tiếp | Spoofing qua proxy | Trusted boundary/overwrite |
| Coi cert SAN là tenant permission | Cross-tenant data leak | Authentication + authorization |
| Lấy Host tạo password-reset link | Host header injection | Canonical public base URL |
| Không có rotation/expiry monitoring | Sự cố hết hạn cert | Cert inventory + alert |

## 25. Bài tập thực hành

**Bài 1 — Diễn giải TLS handshake.** Vẽ đường dữ liệu từ TCP accept đến TLS ClientHello chứa SNI, context selection, certificate, client hostname verification và HTTP Host. Chỉ ra vì sao không thể dùng HTTP Host để chọn cert ngay từ đầu.

**Bài 2 — Multi-SAN certificate.** Xây hai hostname API/Chat trên một cert có SAN phù hợp. So sánh với hai cert/context riêng về quyền sở hữu key, rotation, risk domain và operational overhead.

**Bài 3 — Certificate wildcard.** Thử một cert `DNS:*.example.test` với `api.example.test`, `example.test` và `v2.api.example.test`. Dự đoán kết quả, xác minh trên HTTPS client đúng chuẩn và giải thích.

**Bài 4 — Strict SNI.** Tạo `Mapping<String,SslContext>` chỉ có `api.example.test` và `chat.example.test`. Đảm bảo unknown/missing SNI không route vào bất cứ tenant nào.

**Bài 5 — DomainNameMappingBuilder.** Dùng default context rồi test thiếu/unknown SNI. Giải thích khi nào default hữu ích và tại sao business routing sau đó vẫn phải có guard.

**Bài 6 — Pipeline ordering.** Đặt `HttpServerCodec` trước TLS trong lab, quan sát lỗi; sửa bằng `SniHandler` rồi `SslHandler`, HTTP codec đứng sau.

**Bài 7 — HTTP Host mismatch.** Dùng client gửi SNI API nhưng Host Chat. Test HTTP 421 và đảm bảo không có dữ liệu Chat bị gửi.

**Bài 8 — Duplicate Host.** Gửi hai Host headers, userinfo, path, port sai và Host trống. Đảm bảo handler từ chối 400 mà không tự chọn giá trị đầu tiên.

**Bài 9 — Client SNI vs verify.** Tách thí nghiệm: chỉ gửi SNI, chỉ bật hostname verification, bật cả hai. Giải thích vì sao production cần verify chain + host, không chỉ SNI.

**Bài 10 — DNS override.** Chạy `curl --resolve` với lab CA cho API và Chat cùng IP. Kiểm tra body khác nhau, cert SAN/trust phù hợp và không dùng `curl -k`.

**Bài 11 — No-SNI.** Dùng OpenSSL `-noservername` hoặc tương đương để kiểm tra strict rejection. Sửa health probe để nó gửi tên DNS chính xác.

**Bài 12 — IDNA/canonicalization.** Thử tên miền viết hoa, Unicode IDN, punycode, dấu chấm cuối, hostname dài và suffix attacker. Xây unit tests cho policy đã công bố.

**Bài 13 — Keep-alive.** Trên một TLS connection có SNI API, gửi hai HTTP/1.1 requests Host API và Host Chat. Xác minh Host được kiểm tra trên từng request.

**Bài 14 — HTTP/2 ALPN.** Cấu hình một host hỗ trợ `h2` và `http/1.1`; test ALPN negotiation. Khi h2 được chọn, dùng HTTP/2 frame/stream pipeline và kiểm tra `:authority` trên mỗi stream.

**Bài 15 — Connection coalescing.** Thiết kế chính sách cho phép hai origins chia sẻ HTTP/2 connection khi có certificate authority phù hợp. So sánh lợi ích/risks với strict 421.

**Bài 16 — mTLS theo hostname.** Tạo một internal virtual host bắt buộc client certificate và API host không cần mTLS. Verify chính sách được chọn từ SNI trước khi handshake xong.

**Bài 17 — Rotation.** Xây một cơ chế thay snapshot map contexts, thử rotate cert API mà không làm Chat ngừng hoạt động. Thêm lifecycle management cho native refcounted contexts nếu sử dụng.

**Bài 18 — Parallel handshake race.** Trong lab, tạo nhiều TLS connections đồng thời khi rotate. Đảm bảo không crash, leak, use-after-release và chứng chỉ được chọn theo snapshot nhất quán.

**Bài 19 — Handshake flood.** Tạo nhiều unknown SNI/slow ClientHello trên môi trường test có giới hạn. Đặt timeout, quota, metric sampling; đo EventLoop latency và resource usage.

**Bài 20 — Reverse proxy.** Trình bày SNI và certificate ở hop browser→proxy, sau đó proxy→Netty. Chỉ ra nơi TLS terminate và vì sao backend có thể không thấy browser SNI.

**Bài 21 — Observability.** Xây dashboard theo hostname đã whitelist: cert expiry, handshake outcomes, ALPN, 421 rates, context reload, active connections và EventLoop lag. Không đưa raw unknown SNI làm label.

**Bài 22 — Security review.** Liệt kê rủi ro domain fronting, wildcard ownership, Host header injection, proxy trust, IDNA spoofing và SNI privacy; ghép mỗi rủi ro với test/mitigation.

### Đáp án định hướng cho một số bài

- **Bài 1:** Chứng chỉ được chọn trong TLS handshake trước khi HTTP Host có thể đọc. `SniHandler` xử lý ClientHello, thay bằng `SslHandler`; HTTP decoder chỉ thấy plaintext sau TLS.
- **Bài 7:** TLS vẫn có thể thành công với cert API, vì Host mismatch là chuyện ở HTTP layer; strict virtual-host handler phải trả 421.
- **Bài 9:** SNI chỉ là tên gửi tới server; hostname verification và trust chain xác minh danh tính **server**. Hai bước độc lập và cùng quan trọng.
- **Bài 11:** Health probe dùng IP không gửi DNS SNI có thể bị từ chối **đúng policy**. Dùng URL hostname với DNS override, không bật fallback tenant nguy hiểm.
- **Bài 17:** Build/verify context ngoài EventLoop; swap map nguyên tử; preserve old contexts/engines đến khi retire an toàn. Rotation không đổi certificate của existing TLS connections.

## 26. Câu hỏi tự kiểm tra

1. SNI được gửi trong TLS message nào và tại sao phải có trước HTTP request?
2. Client kết nối tới một IP nhưng gửi SNI của hostname khác có hợp lệ về cấu trúc không?
3. SNI có chứng minh client sở hữu tên miền đó không?
4. Vì sao HTTP `Host` không thể quyết định certificate trong handshake thông thường?
5. SNI khác ALPN ở nhiệm vụ gì?
6. Certificate SAN được client kiểm tra độc lập với SNI như thế nào?
7. Một certificate nhiều SAN có cần tạo một `SslContext` cho mỗi hostname không?
8. Wildcard `*.example.test` có bao phủ domain gốc hay hai cấp subdomain không?
9. Khi nào nên chọn một cert nhiều SAN, khi nào nên chọn per-domain contexts?
10. `SniHandler` phải nằm ở đâu so với `HttpServerCodec`?
11. `SniHandler` làm gì sau khi chọn context?
12. Vì sao không nên tra DB hoặc đọc PEM mỗi lần vào SNI mapping?
13. `DomainNameMappingBuilder` có default context mang rủi ro gì?
14. Khi nào strict fail unknown SNI phù hợp hơn fallback?
15. Vì sao client phải bật `setEndpointIdentificationAlgorithm("HTTPS")`?
16. `SNIHostName` nên mang URL hay DNS hostname?
17. `curl --resolve` giúp test một IP với nhiều DNS host ra sao?
18. Vì sao `curl -k` không chứng minh certificate đúng hostname?
19. `SniCompletionEvent` khác `SslHandshakeCompletionEvent` thế nào?
20. Có nên gọi `pipeline.get(SniHandler.class)` sau handshake rồi mặc định handler còn đó không?
21. Vì sao HTTP Host/:authority phải kiểm tra trên từng request/stream?
22. `421 Misdirected Request` được dùng khi nào trong strict demo?
23. HTTP/2 connection coalescing là ngoại lệ gì với strict SNI=authority?
24. Khi nào mTLS policy nên được chọn theo SNI?
25. SNI là server authentication hay client authentication?
26. SNI có được mã hóa mặc định trong TLS 1.3 không?
27. Khi rotate certificate, các TLS connections đang mở có tự nhận cert mới không?
28. Vì sao không release native `SslContext` cũ ngay khi swap map?
29. Nếu unknown SNI làm metrics tăng vô hạn, lỗi thiết kế nằm ở đâu?
30. Những bằng chứng nào cần có trước khi khẳng định multi-SNI production-ready?

**Kết luận:** Phục vụ nhiều tên miền trên cùng TCP/TLS listener cần phối hợp **SNI chọn đúng TLS context/chứng chỉ**, **client kiểm tra certificate chain và SAN**, và **HTTP Host/HTTP2 :authority được kiểm tra riêng** trước khi route tới tenant. Netty cung cấp `SniHandler`, `SslContext`, `SslHandler`, `SniCompletionEvent` và các HTTP codecs để làm điều này bất đồng bộ. Một server vững chắc còn cần strict unknown-SNI policy hoặc fallback được thiết kế có chủ đích, ALPN/mTLS đúng tầng, certificate rotation không block EventLoop, giới hạn handshake/ByteBuf và giám sát theo tên miền đã whitelist. Chỉ test attr bằng `EmbeddedChannel` chưa đủ: phải kiểm thử TLS handshake, certificate SAN/trust và proxy hops trong môi trường thật.

## Tài liệu tham khảo

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — SniHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SniHandler.html)
- [Netty 4.1 API — SniCompletionEvent](https://netty.io/4.1/api/io/netty/handler/ssl/SniCompletionEvent.html)
- [Netty 4.1 API — SslContext](https://netty.io/4.1/api/io/netty/handler/ssl/SslContext.html)
- [Netty 4.1 API — SslContextBuilder](https://netty.io/4.1/api/io/netty/handler/ssl/SslContextBuilder.html)
- [Netty 4.1 API — SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html)
- [Netty 4.1 API — DomainNameMappingBuilder](https://netty.io/4.1/api/io/netty/util/DomainNameMappingBuilder.html)
- [Netty 4.1 API — SslHandshakeCompletionEvent](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandshakeCompletionEvent.html)
- [Netty 4.1 API — ApplicationProtocolNegotiationHandler](https://netty.io/4.1/api/io/netty/handler/ssl/ApplicationProtocolNegotiationHandler.html)
- [Netty 4.1 API — HttpServerCodec](https://netty.io/4.1/api/io/netty/handler/codec/http/HttpServerCodec.html)
- [Netty 4.1 API — HttpObjectAggregator](https://netty.io/4.1/api/io/netty/handler/codec/http/HttpObjectAggregator.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
- [RFC 6066 — TLS Extensions: Server Name Indication](https://www.rfc-editor.org/rfc/rfc6066.html)
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html)
- [RFC 7301 — TLS Application-Layer Protocol Negotiation](https://www.rfc-editor.org/rfc/rfc7301.html)
- [RFC 6125 — Service Identity (historical reference)](https://www.rfc-editor.org/rfc/rfc6125.html)
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525.html)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html)
- [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html)
