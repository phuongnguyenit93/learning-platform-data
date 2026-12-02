# Chứng chỉ, khóa riêng và chuỗi tin cậy trong TLS với Netty

## 1. Bối cảnh: tại sao kết nối được mã hóa vẫn cần danh tính?

Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, chúng ta xây dựng client/server bất đồng bộ bằng Netty, sử dụng `EventLoop`, `Channel`, pipeline handler và codec cho TCP, UDP, HTTP hoặc WebSocket. Khi truyền thông tin qua mạng, ứng dụng thường dùng TLS để bảo vệ kết nối TCP. Với HTTP, đó là HTTPS; với WebSocket, đó là WSS; với giao thức TCP tự thiết kế, có thể đặt `SslHandler` trước codec nghiệp vụ.

Hãy xét client Netty kết nối đến `api.example.com:443`. Mã hóa chỉ thật sự hữu ích nếu client biết mình đang thiết lập khóa với **đúng server**. Nếu kẻ tấn công đứng giữa và khiến client bắt tay TLS với máy của hắn, kết nối giữa client và kẻ tấn công vẫn có thể được mã hóa. Chứng chỉ số, khóa riêng và chuỗi tin cậy giải quyết phần danh tính còn thiếu này.

Sau bài học, bạn có thể:

- Giải thích vai trò của chứng chỉ X.509, khóa công khai, khóa riêng và CA trong quá trình bắt tay TLS.
- Phân biệt **chuỗi chứng chỉ do peer cung cấp** với **trust anchor nằm trong kho tin cậy cục bộ**.
- Hiểu quy trình kiểm tra chữ ký, thời hạn, mục đích sử dụng, tên máy chủ và chính sách thu hồi.
- Cấu hình `SslContextBuilder`, `SslHandler` trong Netty cho server, client và mutual TLS (mTLS).
- Chẩn đoán lỗi thường gặp khi chứng chỉ thiếu intermediate, không đúng SAN, hết hạn, không khớp khóa hoặc trust store cấu hình sai.

## 2. Các thành phần nền tảng

TLS thiết lập các khóa phiên đối xứng để bảo vệ dữ liệu truyền qua kết nối. Chứng chỉ và khóa bất đối xứng chủ yếu phục vụ **xác thực danh tính** và chứng minh quyền sở hữu khóa riêng trong quá trình bắt tay. Với TLS 1.3 và cấu hình TLS 1.2 hiện đại dùng (EC)DHE, khóa phiên được dẫn xuất từ quá trình trao đổi khóa; nội dung ứng dụng không được mã hóa trực tiếp bằng khóa công khai ghi trong chứng chỉ.

| Thành phần | Nó là gì? | Ai giữ, ai được xem? |
| --- | --- | --- |
| **Khóa riêng (private key)** | Bí mật mật mã của một cặp khóa bất đối xứng, dùng để tạo chữ ký xác thực trong handshake | Chỉ phía sở hữu danh tính; không gửi sang peer |
| **Khóa công khai (public key)** | Nửa còn lại của cặp khóa, dùng để kiểm tra chữ ký tương ứng | Có thể công bố |
| **Chứng chỉ lá (leaf/end-entity certificate)** | Chứng chỉ X.509 gắn khóa công khai với tên dịch vụ hay chủ thể và các ràng buộc sử dụng | Server/client gửi cho peer trong handshake khi giao thức yêu cầu |
| **CA (Certificate Authority)** | Tổ chức hoặc hệ thống có khóa dùng để ký chứng chỉ | Khóa công khai CA có trong chứng chỉ CA; khóa riêng CA phải được bảo vệ nghiêm ngặt |
| **Intermediate CA** | CA trung gian được CA cấp trên ký, thường dùng để phát hành chứng chỉ lá | Peer thường phải cung cấp chứng chỉ trung gian để dựng chuỗi |
| **Root CA / trust anchor** | Điểm neo mà bên kiểm tra đã chọn tin cậy bằng cấu hình hoặc hệ điều hành/JVM | Lưu trong trust store của bên xác minh; không tin chỉ vì peer gửi một root CA |
| **Trust store** | Tập CA hoặc chứng chỉ được chấp nhận làm điểm neo tin cậy | Do phía xác minh quản lý |
| **Key store** | Vùng lưu khóa riêng và thường kèm chứng chỉ, chuỗi chứng chỉ | Do phía sở hữu danh tính quản lý |

Hai cách đọc quan trọng:

1. **Chứng chỉ không phải khóa riêng.** File `server.crt` có thể công khai; file `server.key` phải giữ bí mật. Việc gửi chứng chỉ trong TLS là bình thường; gửi khóa riêng là sự cố bảo mật.
2. **Có chứng chỉ chưa đủ để được tin cậy.** Client phải kiểm tra chuỗi chứng chỉ kết thúc ở trust anchor mà chính client tin cậy, đồng thời kiểm tra danh tính host và các ràng buộc khác.

## 3. Ví dụ một chuỗi chứng chỉ thực tế

Giả sử dịch vụ `api.example.com` dùng chứng chỉ lá do `Example Intermediate CA` ký; intermediate lại do `Example Root CA` ký.

```mermaid
flowchart TB
    T["Trust store của client<br/>Example Root CA được tin cậy"] --> R["Root CA<br/>public key của CA gốc"]
    R -->|"Xác minh chữ ký của intermediate"| I["Intermediate CA<br/>CA:TRUE, keyCertSign"]
    I -->|"Xác minh chữ ký của leaf"| L["Leaf: api.example.com<br/>SAN=DNS:api.example.com<br/>public key server"]
    L -->|"Server chứng minh sở hữu private key"| S["Server Netty + SslHandler<br/>server-private.key"]
```

Trong quá trình handshake, server thường cung cấp:

```text
Certificate message do server gửi:
  1. Leaf certificate: api.example.com
  2. Intermediate certificate: Example Intermediate CA
  [có thể thêm các intermediate CA khác theo thứ tự]

Trust store do client quản lý:
  - Example Root CA (trust anchor)

File bí mật chỉ lưu ở server:
  - private key tương ứng với public key của leaf
```

Đường dẫn chứng chỉ được xác minh từ **leaf → intermediate → trust anchor**. Server thông thường không cần gửi root CA: client phải có điểm neo tin cậy của riêng mình. Nếu server gửi root, việc gửi thêm **không làm root tự động đáng tin**.

Một chuỗi dài hơn có thể chứa nhiều intermediate; hệ thống xác minh có thể tìm đường xây dựng chứng chỉ từ các nguồn bổ sung theo cấu hình. Trong triển khai thực tế, nên gửi **đủ intermediate cần thiết** để các client không phụ thuộc vào việc tự tải chứng chỉ bị thiếu.

### 3.1. Để xác minh chuỗi, client làm những gì?

Quá trình kiểm tra dựa trên chính sách xác thực chứng chỉ (thường theo PKIX) gồm nhiều điều kiện:

1. Xây dựng đường chứng chỉ từ leaf đến một **trust anchor đã được cấu hình tin cậy**.
2. Xác minh chữ ký trên từng chứng chỉ bằng khóa công khai của CA cấp trên và kiểm tra các thuật toán có được phép sử dụng.
3. Kiểm tra thời gian hiệu lực: `Not Before` và `Not After` theo đồng hồ đáng tin cậy.
4. Kiểm tra các ràng buộc: `basicConstraints` cho CA, `keyUsage`, `extendedKeyUsage`, giới hạn độ dài đường dẫn và các chính sách liên quan.
5. Kiểm tra trạng thái thu hồi nếu ứng dụng/tổ chức có cấu hình kiểm tra CRL, OCSP hoặc chính sách tương đương. **Không mặc định cho rằng mọi client JVM đều kiểm tra thu hồi ở mọi kết nối**.
6. **Kiểm tra định danh máy chủ**: tên hoặc địa chỉ mà client định kết nối phải khớp thông tin trong `Subject Alternative Name (SAN)` của chứng chỉ.

Bước 6 rất dễ bị bỏ quên khi tự tạo `SSLEngine`. Một chứng chỉ hợp lệ do CA tin cậy cấp cho `other.example.com` vẫn không được phép dùng để giả danh `api.example.com`.

## 4. Đọc chứng chỉ X.509: trường nào thực sự quan trọng?

Một chứng chỉ lá thường chứa:

| Trường | Ví dụ | Vai trò |
| --- | --- | --- |
| `Subject` | `CN=api.example.com` | Thông tin nhận diện chủ thể; đối với xác minh tên máy chủ hiện đại, dùng SAN làm cơ sở |
| `Issuer` | `CN=Example Intermediate CA` | Tên CA phát hành chứng chỉ |
| `Subject Alternative Name (SAN)` | `DNS:api.example.com`, `DNS:*.example.net`, `IP:192.0.2.10` | Danh tính DNS/IP được chứng chỉ xác nhận |
| `Validity` | `Not Before`, `Not After` | Khoảng thời gian chứng chỉ được dùng |
| `Subject Public Key Info` | RSA hoặc EC public key | Khóa công khai gắn với danh tính |
| `Basic Constraints` | `CA:FALSE` với leaf | Phân biệt chứng chỉ đầu cuối với CA |
| `Key Usage` | `digitalSignature` | Các mục đích mật mã mà khóa được phép thực hiện |
| `Extended Key Usage (EKU)` | `serverAuth`; với client mTLS thường là `clientAuth` | Phạm vi xác thực TLS được cho phép |
| `Signature Algorithm` | Ví dụ SHA-256 với RSA/ECDSA | Thuật toán CA dùng ký chứng chỉ |
| `Serial Number` | Giá trị do CA cấp | Tham gia định danh chứng chỉ và cơ chế thu hồi |

Phân biệt một số lỗi danh tính:

- Client gọi `https://api.example.com`: chứng chỉ cần SAN DNS phù hợp với `api.example.com`; chỉ có `CN=api.example.com` không đáp ứng yêu cầu tương thích hiện đại.
- Client kết nối tới `192.0.2.10` theo IP: chứng chỉ cần SAN kiểu **IP address** phù hợp. SAN `DNS:192.0.2.10` không thay thế SAN kiểu IP.
- Chứng chỉ `DNS:*.example.com` thường khớp `a.example.com` trong quy tắc xác thực tương ứng, nhưng không khớp `example.com` hoặc tùy ý mọi cấp con như `a.b.example.com`.
- Hai host có thể đi qua cùng load balancer; client vẫn phải xác thực danh tính **host mà nó yêu cầu**, không chỉ địa chỉ IP của load balancer.

Có thể đọc một chứng chỉ PEM bằng OpenSSL:

```bash
openssl x509 -in server-cert.pem -noout -text
openssl x509 -in server-cert.pem -noout -subject -issuer -dates
openssl x509 -in server-cert.pem -noout -ext subjectAltName
```

Đọc kết quả để xác nhận SAN, EKU, thời hạn và issuer trước khi tích hợp vào Netty.

## 5. Chuỗi tin cậy khác với chứng chỉ tự ký thế nào?

**Chứng chỉ tự ký (self-signed certificate)** có thể do chính khóa riêng tương ứng với khóa công khai trong chứng chỉ ký. Nó thường được dùng cho root CA hoặc môi trường kiểm thử.

Khái niệm **tự ký** không đồng nghĩa **đáng tin**:

- Root CA được tin vì đã được thêm có chủ đích vào trust store, không phải chỉ vì tự ký thành công.
- Một server sinh chứng chỉ tự ký cho `localhost` không được các client công khai tự động tin. Client test chỉ chấp nhận khi được cấu hình tin cậy chứng chỉ đó.
- Nếu một kẻ tấn công tự sinh cặp khóa và chứng chỉ tự ký cho `api.example.com`, hắn vẫn không vượt qua kiểm tra trust anchor và hostname của client được cấu hình đúng.

Các thành phần của hệ thống có thể sử dụng:

- **CA công khai:** phù hợp cho HTTPS/WSS trên Internet; client phổ biến đã có tập trust anchor được quản lý bởi runtime hoặc hệ điều hành.
- **CA nội bộ:** phù hợp với mạng dịch vụ trong tổ chức; cần phân phối root CA một cách có kiểm soát tới trust store của các client được phép.
- **Chứng chỉ tự ký trực tiếp:** thuận tiện cho local test; thường khó quản lý, phân phối và thay mới khi có nhiều service.

Một lưu ý: trust store chứa nhiều root CA giúp kết nối thuận tiện nhưng cũng mở rộng tập bên có thể phát hành chứng chỉ mà ứng dụng chấp nhận. Chỉ bổ sung CA phù hợp mục đích và quản trị chặt khóa riêng của chúng.

## 6. Định dạng file: PEM, DER, PKCS#12, JKS

Các đuôi file chỉ là quy ước, cần biết cấu trúc thật của tệp:

| Định dạng | Thường chứa | Dùng với Netty/JVM |
| --- | --- | --- |
| PEM (Base64 với header) | Chứng chỉ, chuỗi chứng chỉ, hoặc khóa riêng | Netty `SslContextBuilder.forServer(certChainFile, keyFile)` hỗ trợ file PEM phù hợp |
| DER (nhị phân ASN.1) | Một chứng chỉ hoặc khóa được mã hóa theo cấu trúc xác định | Thường chuyển sang PEM hoặc đưa vào API tương ứng |
| PKCS#12 (`.p12`/`.pfx`) | Kho khóa riêng, chứng chỉ, chuỗi chứng chỉ và metadata | Dùng với `KeyStore`/`KeyManagerFactory`/`TrustManagerFactory` của Java |
| JKS | Kho khóa và trust store lịch sử của Java | Dùng qua API `KeyStore`; PKCS#12 hiện thường được ưu tiên cho khả năng tương tác |

Ví dụ cấu trúc PEM:

```text
# server-fullchain.pem
-----BEGIN CERTIFICATE-----
... dữ liệu của leaf ...
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
... dữ liệu của intermediate ...
-----END CERTIFICATE-----

# server-private-key.pem (file khác, phải bảo vệ)
-----BEGIN PRIVATE KEY-----
... dữ liệu khóa riêng PKCS#8 ...
-----END PRIVATE KEY-----
```

Khi xây dựng file certificate chain cho Netty, đặt **leaf trước rồi đến các intermediate**. Với một số API và hệ thống deployment, tên file này là `fullchain.pem`. Root CA thường ở phía trust store client, không cần đính vào file server gửi.

Phân biệt `BEGIN PRIVATE KEY` (khóa riêng PKCS#8 không mã hóa), `BEGIN ENCRYPTED PRIVATE KEY` (PKCS#8 có mật khẩu), và các định dạng PEM khóa riêng truyền thống; nhà cung cấp TLS/JDK có thể giới hạn loại file hỗ trợ. Nếu cấu hình TLS không đọc được khóa, hãy kiểm tra chính xác dạng PEM và công cụ chuyển đổi cần thiết. **Không đưa mật khẩu khóa riêng trực tiếp vào mã nguồn, repository hoặc log.**

## 7. Chứng minh server sở hữu khóa riêng khi bắt tay TLS

Trong TLS 1.3, server gửi chuỗi chứng chỉ ở giai đoạn handshake và tạo chữ ký `CertificateVerify` bằng khóa riêng tương ứng với public key trong leaf certificate. Client kiểm tra chữ ký đó và xác minh certificate chain cùng danh tính host. Khóa phiên bảo vệ dữ liệu được dẫn xuất từ quá trình bắt tay, thường sử dụng ephemeral Diffie–Hellman.

```mermaid
sequenceDiagram
    participant C as Netty client
    participant S as Netty server
    C->>S: ClientHello (SNI, phiên bản TLS, key share)
    S-->>C: ServerHello và thông tin bắt tay được bảo vệ
    S-->>C: Certificate (leaf + intermediates)
    S-->>C: CertificateVerify (chữ ký bằng private key)
    S-->>C: Finished
    Note over C: Kiểm tra chuỗi, thời hạn, usage, host SAN, chữ ký
    C->>S: Finished
    Note over C,S: Khóa phiên đối xứng bảo vệ application data
```

Sơ đồ lược bớt các chi tiết khóa tạm thời, trạng thái mã hóa handshake và đường đi lỗi. Nó mô tả ý chính: **khóa riêng không xuất hiện trên đường truyền**; server chứng minh đang giữ khóa riêng bằng thao tác mật mã. Nếu khóa riêng bị lộ, đối tượng khác có thể giả danh server khi có điều kiện về chứng chỉ và quyền điều khiển kết nối.

### 7.1. Khóa riêng phải khớp chứng chỉ lá

Khi triển khai, một lỗi phổ biến là gắn chứng chỉ mới với khóa riêng của đợt cấp chứng chỉ cũ. Ta có thể so sánh fingerprint của public key trích từ chứng chỉ với public key dẫn xuất từ private key:

```bash
openssl x509 -in server-cert.pem -pubkey -noout | openssl pkey -pubin -outform DER | openssl dgst -sha256
openssl pkey -in server-private-key.pem -pubout -outform DER | openssl dgst -sha256
```

Hai giá trị SHA-256 phải giống nhau nếu cặp khóa khớp (sau khi chuẩn hóa public key sang DER theo cách này). Lệnh thứ hai có thể yêu cầu nhập mật khẩu nếu khóa được mã hóa. Kiểm tra fingerprint công khai **không cần** in nội dung khóa riêng ra màn hình.

## 8. Tạo chứng chỉ thử nghiệm cho localhost

Để thực hành trên máy cá nhân, có thể tạo chứng chỉ tự ký cho `localhost` bằng OpenSSL hỗ trợ `-addext`:

```bash
openssl req -x509 -newkey rsa:3072 -sha256 -nodes -days 2 \
  -keyout localhost-key.pem \
  -out localhost-cert.pem \
  -subj "/CN=localhost" \
  -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"
```

Trên môi trường shell không hỗ trợ dấu `\` để nối dòng (ví dụ PowerShell 5.1), chạy cùng các tham số trên **một dòng**. Kết quả gồm khóa riêng `localhost-key.pem` và chứng chỉ `localhost-cert.pem`.

Đây là cặp file dùng để học và kiểm thử nội bộ:

- Chứng chỉ có SAN cho cả `localhost` và `127.0.0.1`.
- Nó tự ký, vì vậy client **phải được cấu hình tin cậy chính chứng chỉ này** hoặc dùng trust store test phù hợp.
- `-nodes` tạo khóa riêng không được mã hóa bằng passphrase để dễ chạy local; bảo vệ file và không dùng mẫu này để cất giữ khóa production.
- Thời hạn hai ngày được chọn để tiện kiểm tra trường hợp hết hạn; không phải chính sách cấp chứng chỉ production.

Nếu dùng CA nội bộ thật, quy trình sẽ khác: tạo CSR từ public key của server, CA ký chứng chỉ lá, xuất intermediate tương ứng và thiết lập trust anchor cho client. **Không đưa khóa riêng CA vào ứng dụng Netty**; CA phải vận hành tách biệt.

## 9. Cấu hình Netty server: certificate chain và private key

Với Netty 4.1, `SslContext` đại diện cấu hình TLS có thể dùng lại; khi một channel mới được chấp nhận, tạo `SslHandler` riêng cho channel đó. File certificate chain được nạp khi xây dựng context.

```java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;

import java.io.File;

public final class ServerTlsConfig {
    private ServerTlsConfig() {}

    public static SslContext build() throws Exception {
        // File chain: leaf trước, sau đó intermediate (nếu có).
        File chain = new File("secrets/server-fullchain.pem");
        File privateKey = new File("secrets/server-private-key.pem");

        return SslContextBuilder
                .forServer(chain, privateKey)
                .protocols("TLSv1.3", "TLSv1.2")
                .build();
    }
}
```

Ví dụ giả định runtime/TLS provider hỗ trợ các phiên bản đã chọn. TLS 1.3 cần JDK/TLS provider tương thích; nếu cấu hình protocol không được hỗ trợ, tạo context hoặc handshake có thể thất bại. Kiểm tra phiên bản Netty, JDK và provider thực tế. Khi khóa riêng được mã hóa bằng mật khẩu, có thể dùng overload `forServer(chainFile, keyFile, keyPassword)` và lấy mật khẩu từ secret manager phù hợp.

Đặt `SslHandler` **trước codec ứng dụng** để mã hóa/giải mã từ đầu pipeline:

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;
import io.netty.handler.ssl.SslContext;

public final class SecureWebSocketInitializer
        extends ChannelInitializer<SocketChannel> {

    private final SslContext tlsContext;

    public SecureWebSocketInitializer(SslContext tlsContext) {
        this.tlsContext = tlsContext;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline()
                .addLast("tls", tlsContext.newHandler(ch.alloc()))
                .addLast("http", new HttpServerCodec())
                .addLast("httpAggregator", new HttpObjectAggregator(65536))
                .addLast("websocket", new WebSocketServerProtocolHandler("/ws"));
                // Thêm handler nghiệp vụ WebSocket của ứng dụng ở cuối pipeline.
    }
}
```

Đoạn pipeline minh họa điểm tích hợp TLS; ứng dụng thực tế cần handler nghiệp vụ và quản lý lỗi. Trình tự với WSS là **TCP connect → TLS handshake → HTTP Upgrade → WebSocket frames**. Với một giao thức TCP thuần sử dụng length-field codec, cũng phải đưa `SslHandler` trước codec phân khung để codec chỉ nhìn thấy plaintext đã được xác thực và giải mã.

Lưu ý: `SslContext` có thể tái sử dụng giữa nhiều channel; `SslHandler` và `SSLEngine` phải được tạo **mới cho từng channel**. Đừng dùng chung một `SslHandler` giữa các kết nối.

## 10. Cấu hình Netty client: trust chain và xác minh tên máy chủ

Một client thông thường cần hai lớp xác minh:

1. **Trust chain:** server có chứng chỉ đi về CA/điểm neo mà client tin cậy.
2. **Endpoint identification:** chứng chỉ đó đúng với tên máy chủ client đang kết nối.

Trong ứng dụng Netty tự cấu hình `SslHandler`, không nên chỉ gọi `trustManager(...)` rồi cho rằng xác minh hostname đã được bật tự động trong mọi tình huống. Đặt thuật toán xác minh hostname rõ ràng trên `SSLEngine` của client.

Ví dụ client kết nối server có CA nội bộ:

```java
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;

import javax.net.ssl.SSLParameters;
import java.io.File;

public final class ClientTlsConfig {
    private final SslContext tlsContext;

    public ClientTlsConfig() throws Exception {
        // Phải là CA/trust anchor đã được phân phối qua kênh tin cậy.
        tlsContext = SslContextBuilder.forClient()
                .trustManager(new File("trust/internal-root-ca.pem"))
                .build();
    }

    public void addTls(SocketChannel ch, String host, int port) {
        // host là danh tính mong muốn, ví dụ "api.example.com".
        SslHandler tls = tlsContext.newHandler(ch.alloc(), host, port);

        SSLParameters parameters = tls.engine().getSSLParameters();
        parameters.setEndpointIdentificationAlgorithm("HTTPS");
        tls.engine().setSSLParameters(parameters);

        ch.pipeline().addFirst("tls", tls);
        // Sau TLS mới bổ sung HTTP/WebSocket/client codec tương ứng.
    }
}
```

Trong đoạn mã, `host` phải là tên miền mong muốn kiểm tra từ cấu hình ứng dụng, **không lấy từ một giá trị không đáng tin cậy vừa được peer trả về**. Khi client kết nối bằng DNS name, thông tin peer host cũng hỗ trợ chọn SNI để server nhiều domain chọn chứng chỉ đúng; hãy kiểm tra hành vi SNI của TLS provider/JDK đang dùng. Đối với địa chỉ IP, yêu cầu SAN kiểu IP tương ứng.

Nếu dùng CA công khai thay cho CA nội bộ, thường để client sử dụng trust manager mặc định của môi trường Java/TLS provider phù hợp với chính sách hệ thống. **Đừng dùng `InsecureTrustManagerFactory.INSTANCE` hoặc trust manager chấp nhận mọi chứng chỉ trong production**: cách đó bỏ qua kiểm tra chuỗi chứng chỉ, khiến kẻ tấn công có thể dựng TLS endpoint giả.

Việc đặt `"HTTPS"` trong `setEndpointIdentificationAlgorithm` là cách kích hoạt thuật toán xác minh tên endpoint phổ biến của JSSE cho kết nối TLS; nó có ích cả khi ứng dụng tầng trên là WebSocket hoặc giao thức TCP tùy biến. Kiểm chứng hiệu lực với TLS provider thực tế, nhất là khi dùng nhà cung cấp OpenSSL native thay cho JDK SSL.

### 10.1. Vì sao SNI khác xác minh hostname?

**Server Name Indication (SNI)** là tín hiệu client gửi để server biết nên lựa chọn chứng chỉ nào khi một endpoint phục vụ nhiều domain. Nó không tự xác thực server.

**Hostname verification** là thao tác client kiểm tra SAN của chứng chỉ server nhận được so với host mình dự định truy cập. Dù SNI đúng, nếu client bỏ qua hostname verification thì vẫn có thể nhận nhầm chứng chỉ cho domain khác.

Trường hợp server Netty cần nhiều chứng chỉ theo domain, có thể cấu hình `SniHandler` với bảng ánh xạ domain → `SslContext` và đặt ở đầu pipeline tương ứng. Mỗi domain vẫn cần chuỗi chứng chỉ và khóa riêng phù hợp; client vẫn phải xác minh hostname.

## 11. Mutual TLS (mTLS): xác thực cả hai phía

TLS phổ biến xác thực **server cho client**. Với mTLS, server còn yêu cầu client xuất trình chứng chỉ và chứng minh sở hữu khóa riêng của client. Điều này hữu ích trong kết nối service-to-service hoặc hệ thống nội bộ cần nhận diện peer ở tầng transport.

Trên server:

```java
import io.netty.handler.ssl.ClientAuth;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;

import java.io.File;

SslContext mtlsServer = SslContextBuilder
        .forServer(
                new File("secrets/server-fullchain.pem"),
                new File("secrets/server-private-key.pem"))
        .trustManager(new File("trust/allowed-client-ca.pem"))
        .clientAuth(ClientAuth.REQUIRE)
        .build();
```

Trên client:

```java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;

import java.io.File;

SslContext mtlsClient = SslContextBuilder.forClient()
        .trustManager(new File("trust/server-root-ca.pem"))
        .keyManager(
                new File("secrets/client-fullchain.pem"),
                new File("secrets/client-private-key.pem"))
        .build();

// Khi tạo client SslHandler, vẫn bật hostname verification như mục 10.
```

Ở đây:

- Server dùng `trustManager(allowed-client-ca)` để xác thực chuỗi chứng chỉ của **client**.
- `ClientAuth.REQUIRE` yêu cầu client cung cấp chứng chỉ; nếu thiếu hoặc không hợp lệ, handshake không thành công.
- Client dùng `keyManager(...)` để gửi chứng chỉ và chứng minh quyền sở hữu khóa riêng client.
- Client **vẫn phải xác minh chứng chỉ server và hostname** như kết nối TLS thường.

Chứng chỉ client giúp nhận diện peer, nhưng không tự xác định toàn bộ quyền nghiệp vụ. Sau handshake, ứng dụng còn cần ánh xạ identity trong chứng chỉ (ví dụ SAN URI/DNS theo chuẩn nội bộ) đến service principal, kiểm tra quyền truy cập, chính sách thu hồi và vòng đời danh tính. Đừng dùng một tên `CN` tùy ý trong chứng chỉ làm bằng chứng đủ cho mọi quyền.

## 12. Kiểm tra handshake và xử lý lỗi trong pipeline

TLS handshake có thể hoàn tất bất đồng bộ. Handler nghiệp vụ không nên coi một kết nối TCP vừa `channelActive` là đã được xác thực TLS. `SslHandler` cung cấp sự kiện và future để theo dõi trạng thái.

Ví dụ quan sát sự kiện:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

public final class TlsHandshakeObserver
        extends ChannelInboundHandlerAdapter {

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object event)
            throws Exception {

        if (event instanceof SslHandshakeCompletionEvent) {
            SslHandshakeCompletionEvent result =
                    (SslHandshakeCompletionEvent) event;

            if (result.isSuccess()) {
                // TLS đã hoàn tất: có thể tiếp tục bước protocol/application.
                // Với WSS, còn phải hoàn tất HTTP Upgrade WebSocket.
            } else {
                // Ghi metric và nguyên nhân ở mức cho phép, sau đó đóng kênh.
                ctx.close();
            }
        }

        super.userEventTriggered(ctx, event);
    }
}
```

Đặt observer sau `SslHandler` trong inbound pipeline để nhận sự kiện handshake. Trong triển khai thực tế, hạn chế log dữ liệu nhạy cảm từ handshake và đặt handshake timeout phù hợp. Nếu certificate/key bị thay trong lúc service chạy, context cũ có thể tiếp tục dùng dữ liệu chứng chỉ cũ cho kết nối mới; cần thiết kế **tải lại `SslContext`** và thay phiên bản đang dùng một cách an toàn, đồng thời quản lý tài nguyên native nếu provider yêu cầu.

**Lưu ý về `EventLoop`:** không tải file chứng chỉ, gọi secret manager qua mạng hoặc parse trust store nặng bên trong handler cho mỗi kết nối. Xây dựng/kiểm tra `SslContext` khi khởi động hoặc trong một luồng quản trị riêng, rồi dùng lại context đã sẵn sàng. Những tác vụ chặn có thể làm tăng độ trễ handshake của hàng nghìn kết nối cùng chia sẻ EventLoop.

## 13. Kiểm tra chuỗi với OpenSSL trước khi debug Netty

Khi chứng chỉ đến từ CA nội bộ, có thể xác minh cấu trúc bằng lệnh:

```bash
openssl verify -CAfile root-ca.pem -untrusted intermediate-ca.pem server-cert.pem
```

Lệnh kiểm tra đường tin cậy dựa trên root CA được cung cấp và intermediate. Nó **không mặc nhiên thay thế kiểm tra hostname trong kết nối Netty**. Tùy phiên bản OpenSSL, có thể thêm tùy chọn kiểm tra hostname cho thao tác verify:

```bash
openssl verify -CAfile root-ca.pem -untrusted intermediate-ca.pem \
  -verify_hostname api.example.com server-cert.pem
```

Muốn quan sát handshake với server đang chạy, cần gửi SNI và kiểm tra danh tính hostname:

```bash
openssl s_client -connect api.example.com:443 \
  -servername api.example.com \
  -showcerts \
  -verify_return_error \
  -verify_hostname api.example.com
```

Nếu là CA nội bộ, thêm `-CAfile root-ca.pem` để chỉ định trust anchor test. Lưu ý: nhiều phiên bản `s_client` có thể tiếp tục handshake trong một số tình huống cấu hình khác nhau; luôn xem kết quả verify và exit status khi sử dụng trong kiểm thử tự động.

Đừng chỉ nhìn thấy dòng `CONNECTED` rồi kết luận xác thực thành công: đó có thể chỉ cho biết đã thiết lập TCP. Tương tự, nhìn thấy chứng chỉ của server chưa chứng minh chứng chỉ có đáng tin và đúng host.

## 14. Các lỗi thường gặp và cách phân biệt

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và hướng xử lý |
| --- | --- | --- |
| `PKIX path building failed` / `unable to find valid certification path` | Client không có trust anchor phù hợp; server không gửi intermediate | Kiểm tra trust store ở phía client, chuỗi PEM server gửi, issuer của leaf |
| `CertificateExpiredException` / chứng chỉ chưa hiệu lực | Chứng chỉ quá hạn, chưa đến `Not Before` hoặc đồng hồ lệch | Kiểm tra `-dates` và đồng bộ thời gian |
| `No subject alternative names matching ...` | SAN không có đúng DNS/IP yêu cầu | Cấp lại leaf với SAN phù hợp; không tắt hostname verification |
| `bad_certificate`, `unknown_ca`, `certificate_unknown` | Một peer từ chối chứng chỉ của peer còn lại | Xác định bên nào gửi alert; kiểm tra issuer, EKU, CA, policy và mTLS |
| Handshake fail do key mismatch | Private key không tương ứng leaf certificate | So fingerprint public key của chứng chỉ và khóa riêng |
| `NotSslRecordException` | Gửi HTTP/TCP plaintext vào cổng đang chờ TLS | Kiểm tra `https/wss`, cổng và việc TLS termination ở proxy |
| Server trả chứng chỉ của domain khác | SNI không đúng hoặc cấu hình virtual host sai | Kiểm tra SNI client, bảng chọn chứng chỉ trên proxy/server |
| `no cipher suites in common` / lỗi protocol version | TLS provider, cipher suite hoặc version không tương thích | Kiểm tra cấu hình JDK/OpenSSL/Netty và chính sách TLS của hai phía |
| Mẫu test chạy khi bỏ xác thực CA nhưng production thất bại | Test dùng trust manager chấp nhận mọi chứng chỉ | Thêm CA test đúng cách và xác minh hostname trong cả test |
| Server yêu cầu mTLS nhưng client bị từ chối | Client không gửi chứng chỉ hoặc EKU/client CA không phù hợp | Kiểm tra `ClientAuth.REQUIRE`, `keyManager` client và trust manager server |

Lỗi TLS đôi khi được log thành một `SSLHandshakeException` chung; cần tìm **root cause**, biết phía nào từ chối chứng chỉ, và so cấu hình trust store ở đúng phía. Khi cần chẩn đoán Java TLS, có thể bật debug handshake trên môi trường test:

```text
-Djavax.net.debug=ssl:handshake
```

Nhật ký handshake có thể chứa metadata nhạy cảm về danh tính và hệ thống; không bật ghi quá chi tiết trong production mà không kiểm soát.

## 15. Thực hành: kiểm chứng đúng và sai một cách có kiểm soát

Một phòng lab nhỏ giúp bạn hiểu sự khác nhau giữa **xây dựng kết nối**, **xác minh chứng chỉ** và **xác thực hostname**.

### 15.1. Kịch bản tích hợp

1. Tạo `localhost-cert.pem` và `localhost-key.pem` theo mục 8; khởi động server Netty với `SslContextBuilder.forServer(...)`.
2. Tạo client Netty với `trustManager(localhost-cert.pem)`, peer host là `localhost` và bật `setEndpointIdentificationAlgorithm("HTTPS")`. Kiểm tra handshake thành công.
3. Giữ trust manager trên nhưng thay peer host thành tên DNS không nằm trong SAN. Client phải từ chối vì **hostname mismatch**, dù vẫn tin chứng chỉ.
4. Bỏ chứng chỉ localhost khỏi trust store test; client phải từ chối vì **không tìm được trust anchor phù hợp**.
5. Đổi server sang chứng chỉ hết hạn hoặc dùng sai private key trong cấu hình; xác nhận lỗi xảy ra lúc tạo context hay bắt tay, tùy loại lỗi.
6. Với mTLS, bật `ClientAuth.REQUIRE` trên server; xác minh client thiếu certificate thất bại, client có chain được server tin cậy thì thành công.

### 15.2. Phân biệt kiểm thử handler và kiểm thử TLS thật

`EmbeddedChannel` rất hữu ích để kiểm thử thứ tự pipeline, handler nhận sự kiện và luồng xử lý frame sau khi giải mã. Tuy nhiên **không thay thế kiểm thử handshake TLS thực sự với socket và TLS engine của hai đầu**. Với bài học về certificate chain và hostname, nên có integration test dùng client/server Netty nối qua loopback với các chứng chỉ test và một trust store riêng.

Một ma trận kiểm thử tối thiểu:

| Tình huống | Trust chain | SAN host | Kết quả mong đợi |
| --- | --- | --- | --- |
| CA tin cậy, host đúng, chứng chỉ còn hạn | Hợp lệ | Khớp | Bắt tay thành công |
| CA không tin cậy, host đúng | Không hợp lệ | Khớp | Từ chối |
| CA tin cậy, host sai | Hợp lệ | Không khớp | Từ chối |
| CA tin cậy, chứng chỉ hết hạn | Không còn hiệu lực | Khớp | Từ chối |
| Server mTLS yêu cầu client cert, client không có | Client thiếu chứng chỉ | Không áp dụng | Từ chối |
| Server mTLS yêu cầu client cert, client có chain hợp lệ và được ủy quyền | Hợp lệ hai chiều | Host server khớp | Bắt tay thành công; phân quyền nghiệp vụ kiểm tra riêng |

Kiểm tra kết quả thực tế của `SslHandshakeCompletionEvent` hoặc `SslHandler.handshakeFuture()`, không chỉ kiểm tra TCP connect. Với WSS, còn xác minh HTTP Upgrade thành công rồi mới trao đổi WebSocket frame.

## 16. Vận hành khóa riêng và vòng đời chứng chỉ

Đối với một hệ thống Netty chạy lâu dài, chứng chỉ và khóa riêng cần được quản trị như một phần của vận hành bảo mật:

- **Cấp phát:** tạo khóa bằng công cụ được chấp thuận; dùng kích thước/thuật toán theo chính sách, ví dụ RSA đủ mạnh hoặc ECDSA tương thích với client.
- **Bảo vệ:** lưu private key trong secret manager, HSM hoặc kho file có quyền truy cập tối thiểu; không commit vào Git, image container, file log hoặc artifact build.
- **Phân phối:** đặt chuỗi chứng chỉ trên server; phát root CA nội bộ đến trust store client bằng kênh được xác thực. Tránh phân phối private key server cho client.
- **Gia hạn:** theo dõi hạn chứng chỉ, thiết lập thông báo trước khi hết hạn và tự động hóa cấp phát nếu phù hợp. Gia hạn phải cập nhật đúng certificate chain và private key tương ứng.
- **Luân chuyển:** hỗ trợ thay `SslContext` cho các kết nối mới một cách có kiểm soát. Kết nối TLS đã bắt tay trước đó thường không tự động đổi sang chứng chỉ mới chỉ vì file trên đĩa đã thay.
- **Thu hồi:** khi nghi lộ khóa, cần thay khóa, thay chứng chỉ, xử lý thu hồi theo PKI đang dùng và đánh giá những client còn tin chứng chỉ cũ. Cơ chế CRL/OCSP hoặc giới hạn tuổi thọ ngắn cần phù hợp chính sách thực tế.
- **Giám sát:** theo dõi handshake failure, thời gian hết hạn, danh tính CA, phiên bản TLS, lỗi hostname/SNI và mức tăng đột ngột của tỷ lệ mTLS rejection. Không log plaintext key, mật khẩu hay secret.

Nếu dùng native OpenSSL provider, cần chú ý cách quản lý tài nguyên của các đối tượng context theo phiên bản Netty và provider đang triển khai; giải phóng chúng theo hướng dẫn API khi thay context hoặc shutdown. Đừng tạo context mới cho mỗi channel trong `EventLoop`.

## 17. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “TLS mã hóa rồi nên không cần kiểm tra chứng chỉ” | Mã hóa chỉ có ý nghĩa đúng khi kiểm tra danh tính peer và chính sách tin cậy |
| “Server gửi root CA thì client phải tin root đó” | Trust anchor là quyết định cục bộ của client; chứng chỉ do peer gửi không tự cấp quyền tin cậy |
| “Chứng chỉ tự ký luôn vô dụng” | Chứng chỉ tự ký có thể dùng với trust anchor được phân phối đúng; khó quản trị hơn trong mạng lớn |
| “TrustManager xác minh CA là đã xác minh đúng hostname” | Phải bảo đảm endpoint identification/hostname verification được bật trên client |
| “CN chứa tên domain là đủ” | SAN là trường dùng cho xác minh danh tính DNS/IP theo thông lệ hiện đại |
| “SNI giống hostname verification” | SNI giúp server chọn chứng chỉ, còn hostname verification quyết định client có chấp nhận chứng chỉ đó không |
| “mTLS tự động phân quyền tất cả thao tác” | mTLS xác thực peer; ứng dụng vẫn cần ánh xạ identity đến quyền nghiệp vụ |
| “Private key nằm trong certificate chain” | Chain gửi public certificate; private key được giữ bí mật bởi peer sở hữu |
| “Có thể tải cert và key trên mỗi EventLoop callback” | Xây dựng SSL context ngoài đường xử lý chặn và tái sử dụng theo kết nối |

## 18. Bài tập tự đánh giá

1. Server chỉ gửi leaf certificate, không gửi intermediate; client chỉ tin root CA. Giải thích lý do một số client báo lỗi xây dựng đường tin cậy và cách sửa.
2. Client Netty tin CA nội bộ đã ký cả `service-a.internal` và `service-b.internal`. Vì sao chỉ kiểm tra CA không đủ để bảo vệ kết nối tới `service-a.internal`?
3. Bạn cần triển khai cùng một dịch vụ trên `localhost`, `127.0.0.1` và `api.test.internal`. Chứng chỉ nên chứa những loại SAN nào?
4. Server mTLS từ chối chứng chỉ client được một CA tin cậy khác ký. Trust store nào cần điều chỉnh và ở phía nào?
5. Sau khi thay `server-fullchain.pem` trên đĩa, các kết nối TLS mới vẫn thấy chứng chỉ cũ. Hãy mô tả cách quản lý vòng đời `SslContext` để cập nhật chứng chỉ an toàn.
6. Tại sao một bộ kiểm thử `EmbeddedChannel` pass không đủ chứng minh client đang xác minh đúng SAN và đường tin cậy với server thật?

### Gợi ý đáp án

- (1) Bổ sung intermediate chính xác vào chain server gửi theo thứ tự leaf → intermediate; client vẫn giữ trust anchor của riêng mình.
- (2) Client phải bật hostname verification để bảo đảm certificate SAN khớp `service-a.internal`; CA hợp lệ chỉ xác minh nơi cấp và chính sách chain.
- (3) SAN `DNS:localhost`, `IP:127.0.0.1`, `DNS:api.test.internal`; CN không thay thế SAN.
- (4) Server kiểm tra chain chứng chỉ client qua trust manager của **server**; chỉ cho phép CA phù hợp chính sách, không tự động tin toàn bộ CA.
- (5) Tạo context mới từ cặp cert/key/chain hợp lệ, kiểm tra trước khi chuyển giao cho kết nối mới, quản lý reference và tài nguyên của context cũ theo provider.
- (6) Cần integration test TLS thật vì cert path validation và endpoint identification xảy ra trong TLS engine/handshake, không chỉ trong business handler.

## 19. Kết luận

Ba thành phần cần được phân biệt rõ: **certificate** công bố khóa công khai và thông tin danh tính; **private key** chứng minh quyền sở hữu danh tính và phải luôn được bảo vệ; **trust chain** cho phép phía còn lại xác minh chứng chỉ dựa trên trust anchor mà mình đã chọn tin cậy. Việc kiểm tra SAN/hostname là điều kiện riêng quan trọng, còn mTLS bổ sung xác thực client.

Trong Netty, cấu hình đúng `SslContextBuilder` và `SslHandler`, xác minh peer host trên client, bố trí TLS trước codec ứng dụng, tái sử dụng context và kiểm thử handshake thật sẽ giúp các kết nối TCP, HTTPS và WSS có cơ sở xác thực phù hợp. Đây là nền tảng cho những chủ đề TLS tiếp theo như quản lý handshake, cấu hình giao thức, tải chứng chỉ động và hardening triển khai.

### Tài liệu tham khảo

- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280).
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446).
- [RFC 6125 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc6125).
- [RFC 9525 — Service Identity in TLS (cập nhật RFC 6125)](https://www.rfc-editor.org/rfc/rfc9525).
- [Netty 4.1 API — SslContextBuilder](https://netty.io/4.1/api/io/netty/handler/ssl/SslContextBuilder.html).
- [Netty 4.1 API — SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html).
- [Java SE API — SSLParameters](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/SSLParameters.html).
