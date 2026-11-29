# ALPN và thương lượng HTTP/2

Một ứng dụng Java web chạy trên Apache Tomcat có thể phục vụ cùng một API qua **HTTP/1.1** hoặc **HTTP/2**. Cả hai phiên bản đều truyền request tới Servlet, Filter và thành phần nghiệp vụ, nhưng cách chúng sử dụng kết nối, đóng gói dữ liệu và quản lý nhiều request đồng thời rất khác nhau. Đặc biệt với HTTPS, client và server cần thống nhất **sẽ sử dụng giao thức ứng dụng nào** trước khi bắt đầu trao đổi HTTP.

Cơ chế đảm nhiệm việc đó là **ALPN (Application-Layer Protocol Negotiation)**, một TLS extension cho phép các bên thương lượng tên giao thức như `h2` hoặc `http/1.1` trong quá trình TLS handshake. Ở Tomcat, ALPN kết hợp với TLS Connector và `Http2Protocol` để cho phép một cổng HTTPS phục vụ cả HTTP/2 lẫn HTTP/1.1 mà không phải xây hai ứng dụng hay mở hai cổng riêng.

Chủ đề thuộc chương **HTTPS và TLS** của module `RUNTIME_SERVLET_CONTAINER_TOMCAT`, tập trung vào kiến trúc và vận hành servlet container Java: connector, quản lý kết nối, TLS, logging, giám sát, hiệu năng và khắc phục lỗi production. Bài này giải thích ALPN ở mức giao thức, cấu hình Tomcat, phân biệt HTTP/2 trên TLS với h2c, kiểm tra bằng công cụ thực tế, tác động reverse proxy và các giới hạn vận hành.

## 1. Mục tiêu sau bài học

Sau khi học xong, người đọc có thể:

1. Phân biệt **TLS handshake**, **ALPN** và **HTTP protocol processing** trong cùng một kết nối.
2. Giải thích vì sao tên `h2` khác `http/1.1` và `h2c`; biết lúc nào có HTTP Upgrade và lúc nào không.
3. Mô tả ClientHello, ServerHello/EncryptedExtensions và thời điểm client biết giao thức đã được chọn.
4. Cấu hình HTTP/2 cho Connector HTTPS của Tomcat bằng `UpgradeProtocol` và TLS backend tương thích.
5. Phân biệt **SNI** chọn TLS virtual host/certificate với **ALPN** chọn giao thức ứng dụng.
6. Kiểm tra giao thức thực được thương lượng bằng OpenSSL, curl, client HTTP/2 và log.
7. Chẩn đoán các lỗi như chỉ nhận HTTP/1.1, ALPN không được quảng bá, thiếu codec/provider, cipher/TLS không tương thích và sai lớp TLS termination.
8. Thiết lập chính sách an toàn, hiểu stream multiplexing, giới hạn concurrency và sự khác biệt với thread pool Servlet.

## 2. ALPN giải quyết vấn đề gì?

Một cổng TLS, chẳng hạn `443` hay `8443`, có thể chứa nhiều giao thức ứng dụng. Trước ALPN, client và server không có một cơ chế TLS chuẩn, rõ ràng để cùng chọn HTTP/2 ngay trong quá trình bắt tay. Một số kỹ thuật thử đoán hoặc thương lượng cũ đã được thay thế bởi ALPN trong các triển khai HTTPS hiện đại.

ALPN được định nghĩa ban đầu trong RFC 7301 và sử dụng các protocol identifier đã đăng ký. Các định danh phổ biến:

| ALPN identifier | Ý nghĩa |
|---|---|
| `h2` | HTTP/2 qua TLS |
| `http/1.1` | HTTP/1.1 qua TLS |
| `h3` | HTTP/3 qua QUIC; không phải lựa chọn HTTP/2 TCP/TLS truyền thống |

Không nhầm tên `h2` với `h2c`. `h2c` biểu diễn HTTP/2 dùng cleartext TCP; nó không phải lựa chọn ALPN bình thường trong HTTPS. HTTP/3 dùng QUIC với mô hình transport riêng, nên **bật HTTP/2 ALPN không đồng nghĩa đã bật HTTP/3**.

### 2.1. Tại sao không dùng HTTP Upgrade bên trong HTTPS?

HTTP/1.1 có cơ chế `Upgrade` để chuyển giao thức ở tầng HTTP. Tuy nhiên, **HTTP/2 trên TLS** được thương lượng bằng ALPN **trước khi** truyền HTTP request đầu tiên. Client không cần gửi:

~~~http
Upgrade: h2c
Connection: Upgrade, HTTP2-Settings
HTTP2-Settings: ...
~~~

Các header đó thuộc kịch bản HTTP/1.1 cleartext nâng cấp lên h2c, không phải cách chuẩn để chuyển HTTPS sang h2. Khi ALPN đã chọn `h2`, client và Tomcat trao đổi trực tiếp các frame HTTP/2 trên kênh TLS; không có bước gửi HTTP/1.1 request rồi đổi giữa chừng.

### 2.2. Một Connector, nhiều HTTP protocol

Tomcat thường bắt đầu với HTTP/1.1 Connector, chẳng hạn `org.apache.coyote.http11.Http11NioProtocol`. Khi cấu hình thêm:

~~~xml
<UpgradeProtocol className="org.apache.coyote.http2.Http2Protocol" />
~~~

Connector có khả năng xử lý HTTP/2. Với kết nối HTTPS, cơ chế ALPN trong TLS backend quyết định kết nối tiếp tục qua HTTP/2 hay HTTP/1.1. Với kết nối không TLS, cùng cơ chế protocol hỗ trợ các kiểu h2c tương ứng khi được cấu hình và client hỗ trợ.

**Điểm quan trọng:** tên `UpgradeProtocol` là tên extension point của Tomcat; **không có nghĩa** HTTPS HTTP/2 phải thực hiện HTTP/1.1 Upgrade trên wire. Cùng implementation hỗ trợ cả h2 qua ALPN và h2c trong bối cảnh phù hợp.

## 3. Vị trí của ALPN trong kiến trúc Tomcat

~~~mermaid
flowchart TD
    C[Client: browser or HTTP library]
    C --> TCP[TCP connection]
    TCP --> TLS[TLS engine - JSSE or OpenSSL]
    TLS --> ALPN{Negotiated ALPN}
    ALPN -->|h2| H2[Coyote HTTP/2 connection and streams]
    ALPN -->|http/1.1 or compatible fallback| H1[Coyote HTTP/1.1 processor]
    H1 --> AD[Coyote Adapter]
    H2 --> AD
    AD --> CAT[Catalina Engine / Host / Context]
    CAT --> APP[Filter chain and Servlet]
~~~

Các tầng và trách nhiệm:

- **TCP/Endpoint:** nhận socket, thực hiện I/O, giữ trạng thái kết nối và phối hợp với TLS engine.
- **TLS implementation:** đàm phán TLS version, cipher suite, chứng chỉ, SNI và ALPN.
- **ALPN selection:** cung cấp tên giao thức đã chọn cho HTTP Connector.
- **Coyote HTTP/1.1 hoặc HTTP/2:** parse/serialize message, quản lý framing, multiplexing và HTTP semantics.
- **Catalina/Servlet:** ánh xạ request đến ứng dụng, Filter, Servlet và response.

Do đó, Servlet thường không phải thay code chỉ vì client chuyển từ HTTP/1.1 sang h2. Tuy vậy, các giả định ở tầng vận hành như “mỗi TCP connection chỉ có một request đang hoạt động” sẽ sai đối với HTTP/2.

### 3.1. ALPN thuộc TLS, không phải HTTP header

ALPN là extension của TLS handshake. Nó **không** phải một HTTP request header thông thường để Java Servlet đọc từ `request.getHeader("ALPN")`. Header `Upgrade` cũng không phản ánh h2 được chọn qua TLS.

Để biết giao thức HTTP của request, ứng dụng có thể đọc:

~~~java
String protocol = request.getProtocol();
~~~

Với kết nối HTTP/2 được container xử lý, giá trị thường là `HTTP/2.0`; với HTTP/1.1 là `HTTP/1.1`. Giá trị này cho biết HTTP protocol mà **Tomcat nhận ở chặng trực tiếp**, không bảo đảm giao thức mà trình duyệt đã dùng trước một reverse proxy.

### 3.2. Trường hợp TLS terminate ở load balancer

Nếu trình duyệt nói h2 với load balancer nhưng proxy nói HTTP/1.1 với Tomcat:

~~~text
Browser --TLS/ALPN h2--> Reverse proxy --HTTP/1.1--> Tomcat
~~~

thì Servlet ở Tomcat có thể thấy `request.getProtocol() == "HTTP/1.1"`. Điều này **không chứng minh** browser không dùng HTTP/2. Mỗi hop có giao thức và quyết định ALPN riêng.

## 4. ALPN được thương lượng trong TLS handshake như thế nào?

### 4.1. Chuỗi sự kiện khái quát

~~~mermaid
sequenceDiagram
    participant B as Browser / Client
    participant T as Tomcat TLS Connector
    participant H as Tomcat HTTP Processor
    B->>T: TCP connect
    B->>T: TLS ClientHello - SNI + ALPN [h2, http/1.1]
    T->>T: Choose TLS version, cipher, certificate
    T->>T: Select supported application protocol
    T-->>B: TLS handshake with selected ALPN = h2
    B->>T: Encrypted HTTP/2 connection preface and SETTINGS
    T->>H: Route connection to Http2Protocol
    H-->>B: Encrypted HTTP/2 SETTINGS and frames
    B->>H: HEADERS + DATA on one or more streams
    H-->>B: HEADERS + DATA responses
~~~

Mô hình trên không miêu tả tất cả TLS handshake messages hoặc thứ tự frame chi tiết; nó minh họa sự chuyển giao trách nhiệm. TLS 1.2 và TLS 1.3 có vị trí truyền lựa chọn ALPN khác nhau:

- **TLS 1.2:** server trả lựa chọn ALPN trong `ServerHello`.
- **TLS 1.3:** lựa chọn ALPN được trả trong `EncryptedExtensions`.

Trong cả hai trường hợp, client biết giao thức đã chọn trước khi truyền HTTP application data. TLS 1.3 bảo vệ thêm metadata handshake sau ServerHello; việc hiển thị bằng packet capture phụ thuộc phiên bản TLS và khóa giải mã.

### 4.2. ClientHello đề xuất danh sách

Client gửi một danh sách có thứ tự, ví dụ:

~~~text
ALPN: ["h2", "http/1.1"]
SNI:  api.example.test
Supported TLS versions: TLS 1.3, TLS 1.2
~~~

Danh sách này thể hiện các protocol **client sẵn sàng sử dụng**. Nó chưa chứng minh server hỗ trợ h2. Dù client đặt `h2` đầu tiên, server chỉ chọn `h2` khi phía server có khả năng và chính sách cho phép.

### 4.3. Server chọn đúng một giao thức

Server kiểm tra các protocol được offer và danh sách mình hỗ trợ. Kết quả điển hình:

| Client offer | Server hỗ trợ | Kết quả khả dĩ |
|---|---|---|
| `h2, http/1.1` | `h2, http/1.1` | `h2` nếu được ưu tiên/chấp nhận |
| `h2, http/1.1` | Chỉ `http/1.1` | `http/1.1` |
| Chỉ `http/1.1` | `h2, http/1.1` | `http/1.1` |
| Chỉ `h2` | Chỉ `http/1.1` | Không có giao thức chung; TLS ALPN negotiation có thể thất bại |
| Không gửi ALPN | Server có h2 và HTTP/1.1 | Không có lựa chọn ALPN h2; thường xử lý bằng HTTP/1.1 nếu cấu hình cho phép |

**Không có gì bảo đảm** client và server sẽ “tự chuyển sang HTTP/1.1” khi hai bên đều gửi ALPN mà không có tên giao thức chung. Theo quy tắc ALPN, server có thể kết thúc handshake bằng alert `no_application_protocol`. Trường hợp client không gửi ALPN hoàn toàn khác trường hợp gửi ALPN nhưng không có giao thức tương thích.

### 4.4. Giao thức được chọn áp dụng cho một TLS connection

ALPN không được thương lượng lại cho từng request. Trên một TLS connection đã chọn h2, client dùng HTTP/2 framing cho các stream thuộc connection ấy. Khi cần giao thức khác, thường phải mở connection khác và thương lượng lại.

TLS resumption hoặc connection pooling không làm thay đổi nguyên tắc đó: session/ticket không phải sự cho phép để client tự ý chuyển HTTP protocol trên connection đã hoạt động. Ứng dụng phải tuân thủ ALPN protocol được chọn trong handshake của connection hiện tại.

## 5. ALPN khác với SNI, TLS version và certificate validation

Các khái niệm này cùng xuất hiện quanh thời điểm TLS bắt tay nhưng có mục đích khác nhau:

| Cơ chế | Câu hỏi được giải quyết | Ví dụ |
|---|---|---|
| **SNI** (Server Name Indication) | Client muốn kết nối tới TLS hostname nào? | `api.example.test` |
| **ALPN** | Bên trên TLS sẽ chạy ứng dụng protocol nào? | `h2` |
| **TLS version negotiation** | Hai bên dùng phiên bản bảo mật nào? | `TLSv1.3` |
| **Cipher suite selection** | Dùng thuật toán mật mã nào? | `TLS_AES_128_GCM_SHA256` |
| **Certificate validation** | Server có chứng minh đúng danh tính/trust chain không? | SAN trùng hostname |
| **HTTP Host / :authority** | HTTP request hướng tới virtual host nào? | `api.example.test` |

Một ClientHello có thể đồng thời chứa SNI và ALPN. Tomcat có thể dùng SNI để chọn `SSLHostConfig`/certificate, rồi cùng TLS engine chọn ALPN phù hợp. Chứng chỉ hợp lệ không có nghĩa server đã chọn h2; ngược lại, server chọn `h2` không có nghĩa chứng chỉ đã được client tin cậy.

### 5.1. SNI và HTTP/2 :authority

HTTP/2 dùng pseudo-header `:authority` thể hiện authority của request. SNI là tên host ở **TLS handshake**, trong khi `:authority` thuộc từng HTTP request/stream. Trong connection reuse/coalescing do client hỗ trợ, chúng có thể không luôn trùng từng ký tự trong mọi request, nhưng phải tuân thủ quy tắc authority, certificate và security boundary.

Tomcat có các kiểm tra nhất quán Host/authority và scheme theo protocol/configuration. Không vô hiệu hóa kiểm tra chỉ để làm một proxy chưa cấu hình đúng chạy được; có thể mở rủi ro request routing hoặc HTTP request smuggling/confusion.

### 5.2. SNI không bật HTTP/2

Thêm nhiều `SSLHostConfig` cho nhiều tên miền không tự đăng ký `Http2Protocol`. Tương tự, đưa `h2` vào cấu hình bên client không làm Tomcat bật HTTP/2 nếu Connector thiếu UpgradeProtocol hoặc TLS backend không hỗ trợ ALPN.

## 6. Ba cách đi tới HTTP/2: h2, h2c Upgrade và h2c prior knowledge

| Cơ chế | Transport | Thương lượng | Trường hợp điển hình |
|---|---|---|---|
| **h2** | TCP + TLS | ALPN trong TLS handshake | Browser/HTTPS tới Tomcat hoặc reverse proxy |
| **h2c Upgrade** | TCP không TLS | HTTP/1.1 `Upgrade: h2c` + `HTTP2-Settings` | Client HTTP chuyên dụng trong mạng kiểm soát |
| **h2c prior knowledge** | TCP không TLS | Client gửi preface HTTP/2 trực tiếp; không đi qua HTTP/1.1 Upgrade | Kết nối đã biết sẵn server nói h2c |

### 6.1. h2 qua TLS

Với `https://`, browser và server thường offer/choose `h2` thông qua ALPN. Sau TLS handshake, HTTP/2 client gửi connection preface và SETTINGS theo giao thức HTTP/2. Dữ liệu đã nằm trong TLS record được mã hóa.

### 6.2. h2c bằng HTTP Upgrade

Client bắt đầu bằng HTTP/1.1 request trên socket cleartext, xin nâng cấp lên h2c. Khi server chấp nhận, response `101 Switching Protocols` báo chuyển protocol, rồi hai bên tiếp tục truyền HTTP/2 frames. Header `HTTP2-Settings` và kết nối được xử lý theo quy định của HTTP/2.

Không tự chế h2c Upgrade header trong frontend browser rồi kỳ vọng browser sẽ dùng HTTP/2 qua HTTPS. Hầu hết browser hiện đại sử dụng h2 qua TLS; h2c thường là tình huống của backend/gateway hoặc công cụ chuyên dụng.

### 6.3. h2c prior knowledge

Client có thể được cấu hình biết chắc server hỗ trợ h2c và gửi HTTP/2 connection preface ngay từ đầu. Tomcat tài liệu hiện hành nêu hỗ trợ cả h2c Upgrade lẫn direct h2c khi `Http2Protocol` được bật.

**Cảnh báo bảo mật:** h2c không mã hóa dữ liệu. Không mở h2c public Internet để “có HTTP/2 miễn phí”. Nếu dùng giữa proxy và backend, phải dựa vào network segmentation và trust boundary thực tế; với thông tin nhạy cảm nên dùng TLS hoặc đường truyền được bảo vệ phù hợp.

### 6.4. Không nhầm HTTP/2 với WebSocket

WebSocket có cơ chế bootstrap khác. WebSocket truyền thống trên HTTP/1.1 dùng `Upgrade: websocket`; WebSocket qua HTTP/2 có cơ chế extended CONNECT riêng và cần hỗ trợ của cả client/server/proxy. Bật ALPN `h2` không mặc định bật mọi hình thức WebSocket/HTTP/2, và WebSocket `Upgrade` không phải thương lượng HTTP/2.

## 7. Điều kiện để Tomcat thương lượng HTTP/2 qua ALPN

Muốn client nhận `ALPN protocol: h2`, các điều kiện tối thiểu:

1. Tomcat hỗ trợ HTTP/2 trên Connector đang sử dụng.
2. `Http2Protocol` được đăng ký **bên trong chính Connector đó** bằng `UpgradeProtocol`.
3. HTTPS Connector hoạt động, certificate và private key được nạp đúng.
4. TLS implementation (JSSE/OpenSSL) có khả năng thương lượng ALPN.
5. Client offer `h2`; các phiên bản TLS và cipher suite đủ an toàn và tương thích.
6. Kết nối kiểm tra thực sự đi tới Connector cần xem, không bị một reverse proxy thay đổi giao thức ở hop trước đó.

Thiếu một điều kiện có thể khiến server chọn `http/1.1`, không thương lượng được ALPN hoặc thất bại TLS handshake. **Chỉ thấy HTTPS thành công chưa đủ chứng minh HTTP/2 đã bật.**

### 7.1. JSSE, OpenSSL và Java runtime

Tomcat hỗ trợ các HTTP Connector NIO/NIO2 và có thể dùng TLS từ JSSE của Java hoặc implementation tương thích OpenSSL. Tổ hợp phụ thuộc nhánh Tomcat và JDK:

| Môi trường | Điểm cần kiểm tra |
|---|---|
| Tomcat 11 trên JDK tương thích | JSSE hỗ trợ ALPN; vẫn cần `UpgradeProtocol` |
| Tomcat 10.1 trên JDK tương thích | JSSE có ALPN; kiểm tra Connector/TLS provider |
| Tomcat 9 trên Java 9+ | Có thể dùng JSSE ALPN theo phiên bản Tomcat/JDK phù hợp |
| Tomcat 9 trên Java 8 | JSSE Java 8 truyền thống không cung cấp ALPN cần thiết; thường dùng OpenSSL TLS implementation |
| Tomcat dùng OpenSSL | Kiểm tra phiên bản/thư viện OpenSSL, khả năng nạp và startup logs |

Đây là định hướng, **không phải bảng hỗ trợ đầy đủ**. Phải đối chiếu yêu cầu Java, TLS và native library cho đúng release. Một thay đổi provider sau nâng cấp Tomcat hoặc Java có thể thay hành vi ALPN.

### 7.2. Phân biệt những lỗi khác tầng

- **TLS hoàn tất, server chọn `http/1.1`:** h2 chưa sẵn sàng hoặc không được offer/ưu tiên.
- **TLS handshake thất bại:** chưa thể kết luận do HTTP/2; xem certificate, TLS version, cipher, SNI và ALPN.
- **Đã chọn `h2`, rồi request lỗi:** ALPN đã hoàn tất; phải xét HTTP/2 frames, route, stream, Servlet hoặc backend.
- **Browser hiển thị HTTP/2 nhưng Servlet ghi HTTP/1.1:** có thể proxy đã kết thúc h2 và kết nối Tomcat bằng HTTP/1.1.

## 8. Cấu hình HTTPS + HTTP/2 cho Tomcat

Ví dụ phần Connector trong `server.xml` dùng NIO, JSSE, TLS 1.2/1.3 và PKCS12. Đây là **cấu hình lab**; không sử dụng mật khẩu mẫu hoặc chứng chỉ tự ký trên production.

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    sslImplementationName="org.apache.tomcat.util.net.jsse.JSSEImplementation"
    SSLEnabled="true"
    scheme="https"
    secure="true"
    maxThreads="200">

    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="conf/tomcat-dev.p12"
            certificateKeystorePassword="LAB_ONLY_REPLACE_ME"
            certificateKeystoreType="PKCS12"
            type="RSA" />
    </SSLHostConfig>

    <UpgradeProtocol
        className="org.apache.coyote.http2.Http2Protocol" />
</Connector>
~~~

Đặt Connector này trong `<Service>` **đã tồn tại**, không tạo một Service trùng lặp. `conf/tomcat-dev.p12` chỉ là đường dẫn ví dụ; file phải có thật và phải được Tomcat đọc đúng theo filesystem/base path của hệ thống.

| Thành phần | Vai trò |
|---|---|
| `Http11NioProtocol` | HTTP/1.1 Connector làm nền cho cả HTTP/1.1 và HTTP/2 |
| `SSLEnabled="true"` | Cho phép TLS |
| `sslImplementationName` | Cố định TLS implementation dùng JSSE từ JDK |
| `SSLHostConfig` | TLS versions, cipher policy và virtual-host TLS |
| `Certificate` | Nguồn certificate/private key từ keystore |
| `UpgradeProtocol` | Khai báo HTTP/2 handler; giúp ALPN có khả năng chọn h2 |
| `maxThreads` | Worker thread limit khi Connector không dùng shared Executor |

### 8.1. Không cần một port riêng cho h2

Một Connector HTTPS được cấu hình đúng có thể phục vụ **cả HTTP/1.1 và HTTP/2 trên cổng 8443**. ALPN chọn giao thức cho từng connection. Nếu có nhiều Connector, cần cấu hình h2 riêng cho từng Connector mà bạn muốn bật.

Không đặt `UpgradeProtocol` vào `web.xml`, `context.xml` hay một Servlet mapping; nó là cấu hình **Connector**, không phải khai báo nghiệp vụ ứng dụng.

### 8.2. Tạo keystore cho phòng lab

Nếu JDK có `keytool`, chạy ở môi trường test với thư mục `conf` đã tồn tại:

~~~bash
keytool -genkeypair \
  -alias tomcat \
  -keyalg RSA -keysize 3072 \
  -storetype PKCS12 \
  -keystore conf/tomcat-dev.p12 \
  -validity 30 \
  -dname "CN=localhost, OU=Dev, O=Example, C=VN" \
  -ext "SAN=dns:localhost,ip:127.0.0.1"
~~~

Không truyền `-storepass` để công cụ hỏi mật khẩu tương tác; thay placeholder trong cấu hình bằng mật khẩu khớp với keystore (chỉ trong lab). Tuy nhiên, **không lưu password plaintext vào repository** và không đưa password lên command line của production. Với môi trường thực, sử dụng certificate có chain hợp lệ, file/secret manager được bảo vệ, quy trình renewal và tài khoản chạy Tomcat chỉ có quyền cần thiết.

### 8.3. Khi dùng OpenSSL

Tomcat có thể dùng OpenSSL thông qua implementation và các native/backend component được hỗ trợ. Ví dụ (cần certificate PEM hợp lệ và backend OpenSSL sẵn có):

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    sslImplementationName="org.apache.tomcat.util.net.openssl.OpenSSLImplementation"
    SSLEnabled="true">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateFile="conf/server-cert.pem"
            certificateKeyFile="conf/server-key.pem"
            type="RSA" />
    </SSLHostConfig>
    <UpgradeProtocol
        className="org.apache.coyote.http2.Http2Protocol" />
</Connector>
~~~

Việc chỉ khai báo `sslImplementationName` không tự cài OpenSSL. Kiểm tra backend tương thích với Java/Tomcat và startup log. Tomcat có thể hỗ trợ cấu hình theo kiểu JSSE hoặc OpenSSL nhưng có quy tắc kết hợp thuộc tính; đừng trộn hai bộ thuộc tính TLS trong một `SSLHostConfig` tùy tiện.

### 8.4. Chứng chỉ và key không liên quan trực tiếp đến tên ALPN

Certificate cần được client xác minh theo hostname/SAN, trust chain và thời hạn. Nếu chứng chỉ không hợp lệ, trình duyệt có thể từ chối kết nối dù server đã chọn h2. Ngược lại, chứng chỉ hợp lệ không làm h2 tự bật.

Trong cấu hình production, không sử dụng `curl --insecure` để “giải quyết” certificate verification failure. Hãy sửa trust chain, hostname, thời gian, certificate rotation hoặc đường TLS termination.

## 9. Kiểm tra ALPN bằng OpenSSL và curl

### 9.1. OpenSSL s_client: xem ALPN kết quả

~~~bash
openssl s_client \
  -connect localhost:8443 \
  -servername localhost \
  -alpn h2,http/1.1
~~~

Khi server chọn h2, output thường có:

~~~text
ALPN protocol: h2
~~~

Nếu chỉ chọn HTTP/1.1:

~~~text
ALPN protocol: http/1.1
~~~

Nếu không có lựa chọn, output có thể là `No ALPN negotiated` hoặc TLS alert/error tùy OpenSSL và tình huống. Xem **toàn bộ handshake** gồm certificate, TLS version và cipher thay vì chỉ một dòng.

`-servername` gửi SNI. Với nhiều TLS virtual hosts, bỏ SNI có thể làm bạn kiểm tra nhầm default certificate/protocol policy.

### 9.2. Kiểm tra HTTP/1.1 fallback

~~~bash
openssl s_client \
  -connect localhost:8443 \
  -servername localhost \
  -alpn http/1.1
~~~

Client chỉ offer `http/1.1`, nên server có HTTP/1.1 sẽ chọn h1. Điều này xác nhận h2 và h1 có thể sống chung trên cùng HTTPS port.

### 9.3. Offer chỉ h2

~~~bash
openssl s_client \
  -connect localhost:8443 \
  -servername localhost \
  -alpn h2
~~~

Nếu server chỉ hỗ trợ HTTP/1.1, không có protocol chung và handshake **có thể** thất bại với `no_application_protocol`. Đây là một test khác với client offer đồng thời `h2,http/1.1` rồi được chọn h1.

### 9.4. OpenSSL không phải HTTP/2 client

`openssl s_client` kiểm tra TLS/ALPN, nhưng sau khi chọn h2, nhập dòng `GET / HTTP/1.1` bằng tay **không** tạo request HTTP/2 hợp lệ. HTTP/2 cần connection preface, SETTINGS và binary frames; dùng curl/nghttp để thực sự gửi HTTP/2 requests.

### 9.5. curl xác minh response h2

Kiểm tra curl có hỗ trợ HTTP/2:

~~~bash
curl --version
~~~

Tìm feature `HTTP2`. Sau đó trong lab có certificate tự ký:

~~~bash
curl -vk --http2 https://localhost:8443/
~~~

Log verbose có thể cho thấy `ALPN: server accepted h2` và response `HTTP/2 200` hoặc một HTTP/2 status khác tùy route. **HTTP status 404 vẫn có thể nghĩa là ALPN h2 đã thành công**; việc ứng dụng không có `/` là lỗi routing độc lập.

Thử buộc HTTP/1.1:

~~~bash
curl -vk --http1.1 https://localhost:8443/
~~~

`-k` chỉ dành cho lab; với production hãy để curl kiểm tra chứng chỉ đầy đủ. Nếu curl được build không có HTTP/2 support, cờ `--http2` có thể không hoạt động; cần dùng bản curl thích hợp.

### 9.6. In version mà curl thực dùng

~~~bash
curl --http2 -sS -o /dev/null \
  -w 'HTTP version: %{http_version}\n' \
  https://api.example.test/health
~~~

Thường in `2` khi dùng h2, hoặc `1.1` nếu fallback thành công. Đây là version của **chặng curl tới endpoint**, không chứng minh mọi backend hop cũng dùng HTTP/2.

### 9.7. Công cụ HTTP/2 chuyên dụng

Nếu có `nghttp`:

~~~bash
nghttp -nv https://api.example.test/
~~~

Tool có thể hiển thị HTTP/2 SETTINGS, HEADERS, DATA và stream IDs; hữu ích khi ALPN đã chọn h2 nhưng request vẫn lỗi ở tầng HTTP/2 framing.

## 10. ALPN với reverse proxy

~~~mermaid
flowchart LR
    B[Browser] -->|TLS ALPN h2| P[Load balancer / reverse proxy]
    P -->|HTTP/1.1, h2c or TLS h2| T[Tomcat]
    T --> A[Servlet]
~~~

Có nhiều topology:

**TLS terminate tại Tomcat**

~~~text
Client --TLS/ALPN h2--> Tomcat
~~~

Tomcat trực tiếp đàm phán h2. Cần quan sát ALPN ở Connector.

**TLS terminate ở proxy, backend HTTP/1.1**

~~~text
Client --TLS/ALPN h2--> Proxy --HTTP/1.1--> Tomcat
~~~

Browser đang dùng h2, nhưng `request.getProtocol()` ở Tomcat có thể là `HTTP/1.1`. Điều đó hoàn toàn bình thường.

**Hai chặng HTTPS**

~~~text
Client --TLS/ALPN h2--> Proxy --TLS/ALPN h2 or http/1.1--> Tomcat
~~~

Có **hai TLS handshakes và hai quyết định ALPN độc lập**. Proxy có thể nói h2 ở frontend nhưng h1 ở backend.

### 10.1. AJP khác HTTP/2

Nếu proxy gửi request tới Tomcat qua AJP, backend sử dụng giao thức AJP, không phải HTTP/2 over ALPN. Dữ liệu `h2` ghi ở proxy frontend không đồng nghĩa Tomcat Coyote đang xử lý h2.

### 10.2. Có phải luôn bật h2 trên backend?

Không. Nếu proxy xử lý h2 với browser và kết nối backend HTTP/1.1 keep-alive hiệu quả, một số ứng dụng vẫn có latency tốt. Bật h2 hoặc h2c backend chỉ nên quyết định sau khi xác nhận cả proxy, Tomcat hỗ trợ và có benchmark theo workload.

### 10.3. Forwarded headers không chứng minh ALPN

`X-Forwarded-Proto: https` mô tả scheme do proxy báo, **không** chứng minh client đã thương lượng h2. Nếu muốn biết client protocol, đo ở TLS terminator. Muốn biết backend Tomcat protocol, đo tại Connector/Servlet. Không tin forwarded headers do client tự tạo; giới hạn proxy được tin cậy và chặn truy cập trực tiếp backend.

## 11. HTTP/2 làm gì sau khi ALPN chọn h2?

ALPN chỉ chọn **tên giao thức**. Các cơ chế hiệu năng HTTP/2 bắt đầu hoạt động khi hai bên thực sự gửi HTTP/2 frames:

- **Binary framing:** HTTP message được biểu diễn thành các frame như SETTINGS, HEADERS, DATA, WINDOW_UPDATE, RST_STREAM, PING và GOAWAY.
- **Multiplexing:** một TCP connection có thể chở nhiều stream HTTP/2 độc lập đang hoạt động.
- **HPACK:** nén HTTP header fields, khác với gzip/Brotli dùng nén response body.
- **Flow control:** giới hạn lượng DATA được gửi cho từng stream và toàn connection.
- **Stream lifecycle:** mỗi stream có trạng thái riêng; kết thúc một stream không nhất thiết đóng cả connection.

~~~mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant T as Tomcat HTTP/2
    Note over C,T: TLS handshake selected ALPN h2
    C->>T: Connection preface + SETTINGS
    T-->>C: SETTINGS
    C->>T: SETTINGS ACK
    T-->>C: SETTINGS ACK
    par Stream 1
        C->>T: HEADERS GET /api/orders stream=1
        T-->>C: HEADERS + DATA stream=1
    and Stream 3
        C->>T: HEADERS GET /assets/site.css stream=3
        T-->>C: HEADERS + DATA stream=3
    end
    Note over C,T: One TCP/TLS connection, multiple streams
~~~

Đây là sơ đồ mô hình, không biểu diễn mọi thứ tự hợp lệ của frames hoặc ACK. Client phải thực hiện HTTP/2 connection preface theo specification, còn server gửi SETTINGS ban đầu. Việc nhiều streams cùng tồn tại không có nghĩa Servlet tự chạy bất đồng bộ.

### 11.1. HTTP/1.1 so với HTTP/2 trong một connection

| Tính chất | HTTP/1.1 | HTTP/2 |
|---|---|---|
| Framing | Text start line/header, Content-Length hoặc chunked | Binary frames |
| Đơn vị đồng thời | Thường là request tuần tự trên connection, trừ pipelining | Nhiều streams có thể hoạt động đồng thời |
| Header compression | Không có HPACK | HPACK |
| Kết thúc response | Body length/chunked/connection close | Stream state và END_STREAM |
| Backpressure | TCP và ứng dụng | TCP **và** HTTP/2 stream/connection flow control |
| Đóng một request | Có thể ảnh hưởng tái sử dụng connection | Có thể reset/hoàn tất một stream mà giữ connection |
| Lỗi HTTP-level | Có thể ảnh hưởng parser/connection | Nhiều lỗi được cô lập theo stream, một số buộc đóng connection |

HTTP/2 multiplexing giúp tránh một số hạn chế do **HTTP/1.1 request serialization**, nhưng tất cả các stream trên cùng HTTP/2 connection vẫn dùng một TCP connection. Khi TCP packet loss xảy ra, **TCP-level head-of-line blocking vẫn có thể ảnh hưởng toàn connection**. HTTP/2 không tự chữa được mọi nguyên nhân latency.

### 11.2. Không dùng chunked trong h2

Sau khi chọn h2, các HTTP/2 DATA frames mang body. HTTP/2 không sử dụng `Transfer-Encoding: chunked`; các connection-specific headers như `Connection`, `Keep-Alive`, `Proxy-Connection`, `Upgrade` không thuộc request/response HTTP/2 theo cách HTTP/1.1.

Các HTTP/2 header fields có pseudo headers như:

~~~text
:method: GET
:scheme: https
:authority: api.example.test
:path: /orders/42
accept: application/json
~~~

Không tự xây HTTP/2 frame trong Servlet. Container/HTTP client chịu trách nhiệm chuyển đổi đúng wire format. Khi proxy nói h2 ở frontend và h1 ở backend, proxy phải chuyển semantics/framing đúng; một proxy forwarding header thiếu kiểm soát có thể tạo lỗi protocol hoặc vấn đề request smuggling.

### 11.3. HTTP/2 không đổi hợp đồng Servlet

Servlet vẫn đọc `HttpServletRequest`, viết `HttpServletResponse` và thực thi trong Thread/AsyncContext theo cấu hình. Endpoint có thể thấy `request.getProtocol() == "HTTP/2.0"`, nhưng không nên viết logic business cho phép quyền truy cập khác nhau tùy request ở HTTP/1.1 hay h2, trừ khi có yêu cầu kiến trúc được phê duyệt.

ALPN không thay thế authentication, authorization, CSRF, token validation hoặc TLS certificate validation. Một request h2 vẫn cần kiểm tra đầy đủ chính sách ứng dụng.

## 12. HTTP/2 multiplexing và mô hình thread của Tomcat

Tăng số stream không đồng nghĩa loại bỏ worker threads. Tài liệu Tomcat hiện hành mô tả HTTP/2 Connector dùng nonblocking I/O cho kết nối, nhưng **Servlet API đồng bộ có thể cần một worker thread cho khoảng thời gian xử lý từng stream**.

Ví dụ:

~~~text
1 TCP/TLS connection
  ├── stream 1  -> GET /api/reports  -> worker-1 (blocking DB)
  ├── stream 3  -> GET /api/orders   -> worker-2
  └── stream 5  -> GET /assets/app.js -> worker-3
~~~

Số TCP connections ít không đồng nghĩa số active Servlet requests hoặc worker threads ít. Khi client mở nhiều stream song song, Tomcat vẫn cần giới hạn concurrency, bộ nhớ frame/header, connection window và các downstream pools.

### 12.1. Một số thông số Http2Protocol

Ví dụ:

~~~xml
<UpgradeProtocol
    className="org.apache.coyote.http2.Http2Protocol"
    maxConcurrentStreams="100"
    maxConcurrentStreamExecution="20"
    initialWindowSize="65535"
    keepAliveTimeout="20000" />
~~~

Các thuộc tính trên dành cho `Http2Protocol` và có semantics khác giới hạn HTTP/1.1 Connector. Với tài liệu Tomcat 11 hiện hành, một số giá trị mặc định thường được ghi nhận như sau:

| Thuộc tính | Ý nghĩa | Giá trị ví dụ / default trong tài liệu Tomcat 11 |
|---|---|---|
| `maxConcurrentStreams` | Giới hạn stream hoạt động đồng thời **trên một HTTP/2 connection** | `100` |
| `maxConcurrentStreamExecution` | Giới hạn số stream của một connection được phân bổ worker thread đồng thời | `20` |
| `initialWindowSize` | Giá trị flow-control window ban đầu cho stream | `65535` byte |
| `keepAliveTimeout` | Thời gian idle giữa HTTP/2 frames khi **không có active stream** | `20000` ms |
| `streamReadTimeout` | Chờ DATA khi ứng dụng đang blocking read | `20000` ms |
| `streamWriteTimeout` | Chờ WINDOW_UPDATE khi blocking write bị flow control cản trở | `20000` ms |

Các giá trị tham khảo này chỉ áp dụng đúng nếu đang dùng phiên bản/documentation tương ứng. **Không copy default của Tomcat 11 sang Tomcat 9 hoặc phiên bản khác mà chưa kiểm tra.**

### 12.2. Phân biệt maxConcurrentStreams và maxThreads

- `maxConcurrentStreams`: số stream đang active trên **một HTTP/2 connection**.
- `maxConcurrentStreamExecution`: số stream trên connection ấy có thể được phân bổ thread để thực thi đồng thời.
- `maxThreads` trên Connector hoặc shared `Executor`: giới hạn worker thread tổng theo cấu hình xử lý request.
- `maxConnections`: giới hạn số **connection** theo Endpoint, không phải số HTTP/2 streams.

Ví dụ một proxy giữ 200 HTTP/2 connections, mỗi connection có nhiều stream. Số request có thể lớn hơn số connection rất nhiều; tăng `maxConnections` có thể không giải quyết nghẽn worker pool hay database pool.

### 12.3. Flow control và request chậm

HTTP/2 có flow control cho DATA frames. Nếu receiver không cấp thêm window, sender phải dừng/đợi. Với response lớn, Tomcat có thể chờ `WINDOW_UPDATE`; nếu client đọc rất chậm, worker/blocking write có thể bị ảnh hưởng.

Theo dõi throughput, slow clients, `streamReadTimeout`, `streamWriteTimeout`, connection/stream window và I/O errors. Không tăng window vô hạn chỉ để tối ưu một benchmark; lớn hơn có thể làm tăng memory pressure và số byte đang bay trên kết nối.

### 12.4. Graceful shutdown với GOAWAY

HTTP/2 có frame `GOAWAY` giúp báo rằng connection đang ngừng nhận thêm stream mới trong quá trình đóng/drain. Tomcat có các cơ chế và thuộc tính liên quan graceful shutdown, chẳng hạn `drainTimeout` ở các bản hỗ trợ. Khi rolling deploy:

1. Ngừng nhận kết nối mới tại load balancer.
2. Cho request/stream đang xử lý thời gian hoàn tất theo chính sách.
3. Gửi/tuân thủ tín hiệu đóng HTTP/2 phù hợp.
4. Đóng connection và dừng Tomcat sau khi drain hoặc hết deadline.

Không giả định đóng TCP connection ngay là “graceful”; client có thể gặp reset giữa một request chưa hoàn thành.

## 13. Yêu cầu an toàn của TLS và HTTP/2

ALPN bản thân không mã hóa dữ liệu hoặc xác thực máy chủ; nó chỉ giúp chọn protocol. An toàn của HTTPS phụ thuộc vào TLS certificate, trust chain, TLS version, cipher suite, key management và các endpoint liên quan.

### 13.1. TLS versions và cipher suite

Với hệ thống hiện đại, ưu tiên **TLS 1.3**, duy trì TLS 1.2 an toàn khi cần tương thích client. HTTP/2 qua TLS có các yêu cầu hạn chế đối với protocol/cipher, đặc biệt TLS 1.2; những cipher yếu/không thích hợp có thể khiến client từ chối hoặc báo lỗi ở tầng HTTP/2, dù TLS đã thiết lập được.

Nguyên tắc:

- Tắt TLS versions đã lỗi thời theo chính sách và tương thích client.
- Chỉ cho phép cipher suite được hệ thống/JDK/Tomcat hỗ trợ an toàn, theo chính sách tổ chức.
- Không giảm bảo mật cipher chỉ để ép client cũ vào HTTP/2.
- Test cả TLS 1.2 và TLS 1.3 nếu tổ chức còn cho phép cả hai.
- Theo dõi certificate expiry, hostname/SAN, trust chain và key rotation.

Nếu client không dùng được h2 với cipher đã chọn, có thể để client dùng HTTP/1.1 qua HTTPS với policy bảo mật phù hợp, hoặc yêu cầu nâng cấp client. Đừng xem h2 là lý do để chấp nhận TLS yếu.

### 13.2. HTTP/2 attack surface

HTTP/2 có thêm cơ chế stream multiplexing, SETTINGS, CONTINUATION, WINDOW_UPDATE, PING, RST_STREAM, HPACK và flow control. Một client độc hại có thể thử tạo quá nhiều stream, gửi frame nhỏ quá dày, reset stream liên tục hoặc buộc container tiêu tốn CPU/bộ nhớ.

Tomcat có các giới hạn và cơ chế phát hiện overhead frame trong `Http2Protocol` ở các bản hiện hành, ví dụ:

- `maxConcurrentStreams` và `maxConcurrentStreamExecution`.
- `maxHeaderCount`, `maxTrailerCount` và giới hạn HTTP request headers.
- `overheadCountFactor`, `overheadResetFactor`, các threshold liên quan frame.
- `readTimeout`, `writeTimeout` và stream timeouts.

**Không tắt các cơ chế chống frame abuse chỉ để một client lỗi vượt qua kiểm tra.** Nếu gặp reset/GOAWAY do vượt threshold, xác định nguồn traffic, kiểm tra client/proxy implementation rồi benchmark ngưỡng mới ở môi trường kiểm thử.

### 13.3. H2 không thay thế authorization

Các stream song song vẫn có request headers, cookie, Authorization tokens và URL riêng. Tomcat/ứng dụng cần kiểm tra từng request/stream:

- Authentication và authorization cho route và resource.
- Session/token validity và tenant isolation.
- Rate limits theo user, client, tenant và endpoint, không chỉ theo số TCP connections.
- Giới hạn upload, request body, header count và response size.

Một connection có thể phục vụ nhiều request của cùng client, và client pool có thể tái sử dụng kết nối. Không dùng “một connection đã xác thực” làm giả định rằng tất cả các stream được quyền truy cập mọi resource.

### 13.4. Reverse proxy và request smuggling/confusion

Khi proxy chuyển h2 ↔ HTTP/1.1, đặc biệt chú ý chuẩn hóa `:authority`, `Host`, `:path`, `Content-Length` và những headers không hợp lệ với h2. Một số biến thể HTTP request smuggling xuất hiện do frontend/backend diễn giải không nhất quán message boundaries.

Giữ proxy và Tomcat ở bản vá bảo mật cập nhật. Chỉ cho phép những giao thức/hop thực sự cần, tắt h2c public khi không được thiết kế, và kiểm thử đường truyền qua proxy theo các chính sách hardening của hệ thống.

## 14. SNI và nhiều TLS host trên cùng Connector

Tomcat có thể phục vụ nhiều tên miền qua một HTTPS Connector với các `SSLHostConfig` khác nhau. SNI giúp TLS engine chọn certificate/host config. ALPN chọn HTTP application protocol cho **connection sau khi áp dụng cấu hình TLS phù hợp**.

~~~mermaid
flowchart TD
    CH[ClientHello]
    CH --> SNI{SNI hostname}
    SNI -->|api.example.test| HOSTA[SSLHostConfig A and certificate A]
    SNI -->|admin.example.test| HOSTB[SSLHostConfig B and certificate B]
    HOSTA --> ALPN{Common ALPN offered and accepted?}
    HOSTB --> ALPN
    ALPN -->|h2| P2[HTTP/2 processor]
    ALPN -->|http/1.1| P1[HTTP/1.1 processor]
~~~

Đây là mô hình khái quát; chi tiết lựa chọn certificate và protocol phụ thuộc implementation. Các điều cần kiểm tra:

1. Client gửi đúng SNI và server có `SSLHostConfig`/certificate cho hostname.
2. Certificate SAN trùng hostname mà client truy cập.
3. `UpgradeProtocol` nằm trong Connector áp dụng.
4. Client offer `h2`.
5. TLS versions/ciphers trên host config tương thích.

Nếu cùng IP:port nhưng hostname A thương lượng h2 còn B không, hãy so sánh `openssl s_client -servername A` và `-servername B`, certificate thực nhận, cấu hình virtual host và proxy route.

Không nhầm SNI hostname với HTTP/2 `:authority`: handshake và request routing là hai bước. Hạn chế thay đổi các kiểm tra scheme/authority consistency trừ khi proxy được tin cậy và bạn hiểu vì sao chúng cần thiết.

## 15. Bảng chẩn đoán sự cố ALPN/HTTP/2

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `curl --http2` chỉ trả `HTTP/1.1` | Tomcat chưa đăng ký Http2Protocol, client/provider không hỗ trợ h2, hoặc proxy downgrade | `curl --version`, `openssl s_client -alpn`, Connector config |
| `No ALPN negotiated` | Client không gửi ALPN, TLS backend không hỗ trợ/không công bố, cấu hình không áp dụng | ClientHello, startup log, đúng Connector và provider |
| TLS alert `no_application_protocol` | Client và server không có ALPN identifier chung | So sánh offer của client với danh sách server |
| `curl` báo không hỗ trợ `--http2` | libcurl được build thiếu HTTP/2 support | `curl --version`, dùng bản curl hỗ trợ |
| TLS handshake lỗi trước HTTP | Certificate/key sai, SNI, TLS versions/ciphers, trust chain hoặc ALPN overlap | `openssl s_client`, log TLS, đúng hostname |
| Chạy Java 8 + Tomcat 9, chỉ h1 | JSSE của Java 8 thiếu ALPN phù hợp | Dùng OpenSSL TLS backend được Tomcat hỗ trợ hoặc JDK phù hợp |
| Kết nối trực tiếp Tomcat có h2 nhưng qua proxy chỉ h1 | Proxy chưa bật HTTP/2 frontend/upstream hoặc TLS listener khác | Kiểm tra từng hop, ALPN ở TLS terminator |
| Browser nói h2 nhưng Servlet nói h1 | Proxy terminate h2 và nói HTTP/1.1 tới Tomcat | Proxy upstream config, `request.getProtocol()` |
| h2 đã chọn, endpoint trả 404 | Sai context path, Host mapping hoặc route | Servlet mapping/access log; **không** phải lỗi ALPN |
| h2 đã chọn, client nhận `PROTOCOL_ERROR` | Frame/header/pseudo-header không hợp lệ, proxy translation lỗi | HTTP/2 frame log, proxy version và request header |
| Thông báo `INADEQUATE_SECURITY` hoặc từ chối h2 | TLS/cipher policy không phù hợp HTTP/2 | TLS 1.2 cipher, TLS version, server/client security policy |
| Có h2 nhưng request vẫn chậm | DB, worker thread, stream flow control, proxy/client chậm | Thread pool, stream metrics, latency downstream |
| Connection reset khi deploy | Shutdown/draining không đủ, proxy/client mở stream mới | GOAWAY, timeout/drain config và deploy sequencing |
| SNI A được h2, SNI B không | HostConfig/certificate/policy khác hoặc request tới virtual host khác | `-servername`, certificate, Connector/SSLHostConfig |
| h2c không hoạt động qua HTTPS | Dùng cơ chế Upgrade h2c ở nơi cần ALPN h2 | Tách rõ h2 TLS với h2c cleartext |
| h2 hoạt động nhưng một số stream bị reset | Vượt maxConcurrentStreams hoặc frame overhead threshold | Http2Protocol config, client concurrency, logs |

### 15.1. Quy trình từ ngoài vào trong

Chẩn đoán theo thứ tự giúp tránh đổi cả TLS, Connector và ứng dụng cùng lúc:

1. **Xác định chính xác hostname, IP, port và hop.** Đang thử trực tiếp Tomcat hay qua proxy?
2. **Xác minh client.** `curl --version` có HTTP2? OpenSSL client có hỗ trợ ALPN?
3. **Xác minh TCP và TLS.** Handshake được không; certificate, SNI, TLS version và cipher nào?
4. **Xác minh ALPN.** Client offer gì, server chọn `h2`, `http/1.1` hay không chọn?
5. **Xác minh HTTP/2 handler.** `UpgradeProtocol` nằm đúng Connector đang phục vụ không? Tomcat startup logs có lỗi cấu hình không?
6. **Xác minh request được xử lý.** Nếu ALPN đã chọn h2, thử endpoint đơn giản để phân biệt lỗi framing với lỗi ứng dụng.
7. **Đối chiếu proxy/backend.** Kiểm tra từng TLS hop; đừng suy từ browser sang Tomcat.
8. **Kiểm tra limits/metrics.** Nếu chỉ lỗi dưới tải, quan sát streams, worker pool, downstream pool và timeout.
9. **Sửa có kiểm soát.** Thay một yếu tố, thử lại, lưu cấu hình/certificate/Log ID làm bằng chứng.

~~~mermaid
flowchart TD
    A[Client cannot use HTTP/2?] --> B{TLS handshake succeeds?}
    B -->|No| T[TLS / SNI / certificate / cipher / ALPN overlap]
    B -->|Yes| C{Selected ALPN is h2?}
    C -->|No| D[Client ALPN list, TLS backend, Connector UpgradeProtocol, proxy]
    C -->|Yes| E{HTTP/2 request succeeds?}
    E -->|No| F[Frames, stream limits, route, server/proxy errors]
    E -->|Yes| G{Correct application response?}
    G -->|No| H[Servlet mapping, auth, context path and business logic]
    G -->|Yes| I[Measure load, stream concurrency and latency]
~~~

### 15.2. Không vội thay TLS provider

Khi chỉ thấy HTTP/1.1:

- Có thể `UpgradeProtocol` chưa được khai báo trong Connector.
- Có thể client `curl` thiếu HTTP2 feature.
- Có thể request đến một reverse proxy không hỗ trợ h2 trên listener đang kiểm tra.
- Có thể ALPN offer chỉ chứa `http/1.1`.

Đổi JSSE sang OpenSSL mà chưa phân biệt các trường hợp trên có thể tạo thêm khác biệt certificate, cipher hoặc native library, làm việc chẩn đoán phức tạp hơn.

### 15.3. TLS handshake thành công nhưng ALPN chọn h1

Giả sử:

~~~text
TLSv1.3 established
Certificate verified
ALPN protocol: http/1.1
HTTP/1.1 200 OK
~~~

Kết quả này cho thấy **HTTPS hoạt động** và ứng dụng phục vụ request, nhưng **h2 không được chọn**. Hãy kiểm tra `UpgradeProtocol`, danh sách ALPN offer và SSL implementation. Không sửa Filter/Servlet trước khi xác định HTTP/2 handler có được quảng bá.

### 15.4. ALPN thành công nhưng HTTP/2 request lỗi

Giả sử:

~~~text
ALPN protocol: h2
HTTP/2 stream reset: PROTOCOL_ERROR
~~~

ALPN không phải điểm lỗi chính. Tập trung vào HTTP/2 frame/header, proxy chuyển đổi giao thức, request size, các giới hạn của `Http2Protocol` và log xử lý stream. Nếu response là `HTTP/2 500`, có khả năng Servlet/backend lỗi như với HTTP/1.1; cần đọc stack trace và correlation ID tương ứng.

## 16. Logging và observability

### 16.1. Thông tin nên ghi theo từng tầng

| Tầng | Trường cần quan sát | Không nên nhầm với |
|---|---|---|
| TLS termination | SNI, TLS version, cipher, ALPN selected, handshake failure | HTTP response status |
| Tomcat Connector | HTTP protocol, active connections, errors, busy threads | Số streams nếu chỉ đếm socket |
| Http2Protocol | Active streams, resets, flow-control waits, GOAWAY, frame overhead khi được instrument | Mọi lỗi ứng dụng |
| Reverse proxy | Frontend HTTP version và upstream HTTP version | Một giá trị protocol cho toàn bộ tuyến |
| Servlet | `request.getProtocol()`, route, status, latency, request ID | Client-side ALPN sau proxy |
| Downstream service/DB | Pool usage, latency, timeout, errors | Lỗi TLS negotiation ở frontend |

Các metric cụ thể phụ thuộc Tomcat version, JMX exposure, access log, proxy và monitoring stack. Đừng khẳng định có một JMX attribute tên cố định cho mọi bản HTTP/2; kiểm tra MBeans của hệ thống thực tế.

### 16.2. Access log và request protocol

Tomcat AccessLogValve có thể log request line hoặc protocol theo pattern được hỗ trợ. Ví dụ trong log:

~~~text
GET /orders/42 HTTP/2.0 200 18ms
GET /orders/42 HTTP/1.1 200 21ms
~~~

Đây là format minh họa, không phải pattern mặc định. HTTP protocol mà Tomcat ghi là protocol của **hop vào Tomcat**. Nếu proxy dùng h1 backend, access log Tomcat sẽ không phản ánh h2 ở browser.

### 16.3. Truy vấn version tại Servlet

Để kiểm thử nhanh trong môi trường test, có thể thêm Servlet trả protocol mà container thấy:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/_diag/protocol")
public class ProtocolDiagnosticServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        response.setContentType("text/plain; charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");
        response.getWriter().println(request.getProtocol());
    }
}
~~~

Trong production, không để endpoint chẩn đoán nội bộ public nếu không được phép. Đừng ghi Authorization header, cookie, session token hoặc thông tin chứng chỉ/private key vào phản hồi/trace.

Với Tomcat 9, import thường nằm dưới `javax.servlet.*`; Tomcat 10.1/11 dùng `jakarta.servlet.*` theo specification tương ứng.

### 16.4. Đếm request khác đếm connection

Một HTTP/2 TLS connection có thể chứa nhiều streams và rất nhiều requests qua thời gian. Nếu proxy gom request vào ít connection, biểu đồ “TCP connections giảm” không nhất thiết là “traffic giảm”. Đo throughput bằng **request count**, concurrency bằng **active streams/requests**, tài nguyên bằng **worker usage và socket count**.

### 16.5. So sánh latency phải theo workload

Đo với cùng:

- Ứng dụng và dataset.
- Số client/users đồng thời.
- Cấu hình keep-alive, TLS session reuse và proxy backend pooling.
- Kích thước response và số requests cho một page/view.
- Năng lực Tomcat worker thread, CPU, memory, network, database.

HTTP/2 có thể giảm overhead do nhiều connection, nhưng h2 cũng tiêu thụ CPU cho frame processing/HPACK và chịu TCP-level HOL. Không kết luận "h2 luôn nhanh hơn h1" từ một request `curl` đơn lẻ.

## 17. Bài thực hành: bật và xác minh ALPN

### 17.1. Chuẩn bị

Môi trường:

- Tomcat phiên bản có HTTP/2 hỗ trợ, JDK tương thích, không cần ứng dụng lớn.
- Port 8443 chưa được sử dụng; quyền đọc keystore.
- `openssl` và `curl` có HTTP2 feature; `nghttp` nếu cần debug frame.
- Một WAR hoặc ROOT app có endpoint kiểm tra, có thể là `/orders/health`.
- Chứng chỉ lab có SAN cho hostname test.

Không thực hiện trên production trừ khi có change plan. Nếu dùng `server.xml` của Tomcat thật, hãy giữ backup trong quy trình của người vận hành và không chỉnh ngoài phạm vi nhiệm vụ hiện tại.

### 17.2. Bước 1: bật HTTPS nhưng chưa bật h2

Tạo HTTPS Connector với `SSLEnabled=true` và certificate, **chưa thêm** `UpgradeProtocol`. Khi chạy:

~~~bash
openssl s_client -connect localhost:8443 -servername localhost \
  -alpn h2,http/1.1
~~~

Kỳ vọng nếu server quảng bá HTTP/1.1 qua ALPN: nhận `http/1.1`. Một số TLS provider/cấu hình có thể không thương lượng ALPN khi không bật protocol extension; khi đó hãy ghi nhận `No ALPN negotiated` và kiểm tra HTTP/1.1 với curl. Đừng coi kết quả là lỗi SSL nếu request vẫn chạy qua h1.

### 17.3. Bước 2: thêm Http2Protocol

Trong **chính Connector HTTPS**:

~~~xml
<UpgradeProtocol className="org.apache.coyote.http2.Http2Protocol" />
~~~

Khởi động lại hoặc áp dụng cấu hình theo quy trình Tomcat thực tế. Kiểm tra startup log không có lỗi TLS/Connector và ứng dụng vẫn deploy. Cấu hình `server.xml` thường cần restart Connector/Tomcat, không chỉ reload một WAR để thay đổi Connector.

### 17.4. Bước 3: kiểm tra h2 và fallback h1

~~~bash
openssl s_client -connect localhost:8443 -servername localhost \
  -alpn h2,http/1.1
~~~

Nếu h2 hoạt động, kết quả `ALPN protocol: h2`. Sau đó:

~~~bash
curl -vk --http2 https://localhost:8443/orders/health
curl -vk --http1.1 https://localhost:8443/orders/health
~~~

Kỳ vọng endpoint nghiệp vụ có thể phục vụ cả hai protocol. So sánh status/response body; nếu một đường lỗi, xem log Connector, proxy, Servlet. Không dùng nội dung response để suy ra ALPN khi đã có công cụ kiểm tra protocol trực tiếp.

### 17.5. Bước 4: kiểm tra SNI và TLS versions

Nếu Tomcat có nhiều TLS virtual hosts, thay `-servername` để kiểm tra từng certificate và ALPN policy. Với môi trường cho phép TLS 1.2/1.3, có thể thử:

~~~bash
openssl s_client -connect localhost:8443 \
  -servername localhost -tls1_2 -alpn h2,http/1.1

openssl s_client -connect localhost:8443 \
  -servername localhost -tls1_3 -alpn h2,http/1.1
~~~

Kết quả phụ thuộc OpenSSL, JDK, certificate và cipher support; failure ở một phiên bản TLS cần phân tích TLS handshake trước khi kết luận lỗi ALPN. Không hạ security policy production chỉ để làm một thí nghiệm hoạt động.

### 17.6. Bước 5: quan sát qua proxy

Đưa Tomcat vào môi trường test sau reverse proxy được phép và so sánh:

1. curl tới public HTTPS listener: protocol và ALPN front.
2. curl trực tiếp Tomcat HTTPS listener (nếu đang bật) trong mạng test: protocol backend.
3. Access log của proxy: frontend protocol và upstream protocol.
4. Servlet `request.getProtocol()`: backend HTTP protocol nhận được.

Giải thích vì sao hai giá trị có thể khác nhau. Đây là bài thực hành quan trọng nhất để tránh sự cố “đã bật h2 nhưng dashboard Tomcat vẫn toàn HTTP/1.1”.

### 17.7. Bước 6: thử giới hạn streams

Trong staging, dùng client chuyên dụng tạo nhiều streams đồng thời trên một connection, theo dõi worker pool và HTTP/2 stream resets. Thử thay đổi `maxConcurrentStreams` ở mức nhỏ có kiểm soát để quan sát việc server từ chối stream vượt giới hạn.

Không mô phỏng frame-flood, reset-flood hoặc load quá mức trên hạ tầng dùng chung. Nếu cần security testing, dùng môi trường isolated và công cụ được phê duyệt.

## 18. HTTP/2 trên embedded Tomcat

Với ứng dụng Spring Boot dùng embedded Tomcat, Connector không nhất thiết lấy cấu hình từ một `$CATALINA_BASE/conf/server.xml` bên ngoài. Ứng dụng và framework thường tạo Connector programmatically và quản lý cấu hình bằng `application.properties`, môi trường hoặc customizer.

Ví dụ các thuộc tính thường gặp của Spring Boot:

~~~properties
server.port=8443
server.ssl.enabled=true
server.ssl.key-store=file:/etc/orders/tls/server.p12
server.ssl.key-store-type=PKCS12
server.http2.enabled=true
~~~

Đây là đoạn ví dụ **chưa đầy đủ secret configuration**. Keystore password và các secret liên quan phải được cấp bởi environment/secret manager theo cơ chế của framework, chẳng hạn environment variable `SERVER_SSL_KEY_STORE_PASSWORD` nếu framework hỗ trợ mapping cấu hình. Không commit password hoặc private key vào repository.

`server.http2.enabled=true` yêu cầu framework hỗ trợ HTTP/2 nhưng **không bỏ qua** điều kiện JDK, SSL backend, certificate, TLS policy và cấu hình embedded Tomcat tương thích. Một Spring Boot app chạy phía sau external Tomcat WAR sẽ nhận Connector của Tomcat ngoài; `server.port` hoặc `server.http2.enabled` bên ứng dụng **không tự thay đổi** Connector ngoài nếu framework không quản lý nó.

### 18.1. Debug embedded khác external ra sao?

| External Tomcat WAR | Embedded Tomcat JAR |
|---|---|
| Connector trong `server.xml` hoặc cấu hình server cấp container | Connector do Spring Boot/Java code khởi tạo |
| UpgradeProtocol khai báo dưới Connector theo Tomcat XML | Framework flag hoặc Tomcat customizer đăng ký HTTP/2 |
| TLS keystore thường do đội vận hành Tomcat quản lý | TLS config thuộc service/ứng dụng và deployment platform |
| Nâng Tomcat runtime có thể ảnh hưởng nhiều WAR | Nâng dependency embedded Tomcat và build lại service |

Trong cả hai, kiểm tra bằng `curl`/`openssl s_client` trên **socket đang nhận traffic** và xem ALPN thực tế; đừng suy giao thức từ tên build artifact.

## 19. Các câu hỏi dễ nhầm

**“HTTPS tự động có HTTP/2 không?”** Không. HTTPS chỉ có TLS; server và client phải hỗ trợ h2, ALPN và cấu hình HTTP/2 tương ứng.

**“Server bật Http2Protocol rồi là curl luôn nhận HTTP/2?”** Không. curl phải hỗ trợ HTTP2, offer h2 và kết nối đúng HTTPS Connector/TLS backend; proxy có thể đổi giao thức.

**“Cứ thấy ALPN là h2?”** Không. ALPN có thể thương lượng `http/1.1` hoặc protocol khác. Cần đọc **selected** protocol, không chỉ danh sách client offered.

**“h2c dùng ALPN giống h2?”** Không. h2c truyền cleartext, dùng HTTP Upgrade hoặc prior knowledge; h2 qua TLS mới dùng ALPN theo mô hình HTTPS.

**“HTTP/2 phải có port khác HTTP/1.1?”** Không. Một HTTPS Connector có thể phục vụ cả h2 và HTTP/1.1 trên cùng cổng.

**“SNI giống ALPN vì cùng trong ClientHello?”** Không. SNI xác định hostname TLS; ALPN chọn application protocol.

**“ALPN h2 đồng nghĩa certificate hợp lệ?”** Không. Certificate validation là nhiệm vụ riêng của TLS client. Không nên bỏ kiểm tra cert để kích hoạt HTTP/2.

**“Mọi request HTTP/2 đều xử lý trên một Java thread vì chỉ có một TCP connection?”** Sai. Nhiều streams có thể xử lý đồng thời; synchronous Servlet code vẫn có thể giữ nhiều worker threads.

**“HTTP/2 luôn nhanh hơn HTTP/1.1?”** Không. Hiệu quả phụ thuộc số request, concurrency, TLS reuse, proxy pooling, CPU, packet loss, application/database latency và cấu hình flow control.

**“Browser ghi HTTP/2 nhưng Tomcat ghi HTTP/1.1 là lỗi?”** Không nhất thiết. Nếu proxy terminate h2 và gửi h1 tới Tomcat, đó là topology hợp lệ.

**“Bật HTTP/2 đồng nghĩa có HTTP/3?”** Không. HTTP/3 dùng QUIC và cơ chế triển khai riêng.

**“Có thể gửi HTTP/1.1 text vào openssl s_client sau khi ALPN chọn h2?”** Không. Sau h2 selection, client phải gửi HTTP/2 binary protocol preface/frames.

## 20. Checklist vận hành production

- [ ] Biết rõ TLS kết thúc ở đâu: Tomcat, reverse proxy hay cả hai.
- [ ] Biết đúng URL/hostname/SNI/port của từng chặng cần kiểm tra.
- [ ] Tomcat/JDK/TLS provider nằm trong tổ hợp được hỗ trợ và có bản vá bảo mật.
- [ ] HTTPS Connector có `SSLEnabled=true`, certificate/chain/key hợp lệ.
- [ ] `Http2Protocol` được thêm vào đúng Connector và restart/apply configuration thành công.
- [ ] TLS 1.2/1.3 và cipher policy phù hợp, không bật TLS yếu chỉ để tương thích.
- [ ] OpenSSL/JSSE ALPN availability đã được xác minh bằng handshake thực tế.
- [ ] Client có HTTP/2 support; `curl --version` hiển thị HTTP2.
- [ ] `openssl s_client -alpn h2,http/1.1` chọn `h2` trên endpoint cần kiểm tra.
- [ ] `curl --http2` xác nhận request thực sự dùng HTTP/2 và ứng dụng trả phản hồi đúng.
- [ ] `curl --http1.1` xác nhận fallback h1 còn hoạt động nếu policy cho phép.
- [ ] Không nhầm `X-Forwarded-Proto`, Host/SNI và `request.getProtocol()`.
- [ ] Đếm **requests/streams** và **connections** riêng; quan sát busy threads.
- [ ] `maxConcurrentStreams`, stream execution limit và timeout có giám sát dưới tải.
- [ ] Giới hạn HTTP/2 frame/header overhead và chống abuse không bị vô hiệu hóa tùy tiện.
- [ ] Request/response headers và body framing hợp lệ khi proxy chuyển h2 ↔ h1.
- [ ] Không mở h2c cleartext public nếu chưa có thiết kế network/security phù hợp.
- [ ] Rolling deploy có connection draining/GOAWAY strategy khi cần.
- [ ] Kiểm thử certificate renewal, SNI host, JDK upgrade và TLS provider changes.
- [ ] Có smoke tests protocol h2/h1 và checklist rollback khi thay server.xml.

## 21. Tóm tắt quyết định

| Bạn muốn làm gì? | Điều cần cấu hình/xác minh | Công cụ |
|---|---|---|
| Cho phép HTTPS HTTP/2 trực tiếp ở Tomcat | TLS Connector + `Http2Protocol` + ALPN-capable TLS backend | `server.xml`, startup log |
| Xác nhận ALPN chọn h2 | Offer `h2,http/1.1` và đọc selected protocol | `openssl s_client` |
| Xác nhận HTTP response thực dùng h2 | Client lib HTTP2 + request thật | `curl --http2`, `nghttp` |
| Giữ HTTP/1.1 fallback | Connector vẫn hỗ trợ HTTP/1.1 và policy không tắt | `curl --http1.1` |
| Chuyển HTTP/2 giữa proxy và Tomcat | Kiểm tra protocol support trên upstream hop; TLS h2 hay h2c theo topology | Proxy config, logs mỗi hop |
| Điều tra chậm dưới tải h2 | Streams, worker threads, flow control, DB/HTTP pools | JMX/metrics, thread dump, load test |
| Khắc phục handshake failure | SNI, cert/key/trust, TLS versions, cipher, ALPN intersection | OpenSSL output và TLS logs |
| Khắc phục h2 frame error | Request headers/framing, stream limits, proxy translation | HTTP/2 frame logs, nghttp |

## 22. Ghi nhớ

**ALPN là cơ chế thương lượng tên giao thức ứng dụng ngay trong TLS handshake.** Để dùng HTTP/2 qua HTTPS, client offer `h2`, Tomcat phải có Connector TLS tương thích và được đăng ký `org.apache.coyote.http2.Http2Protocol`, rồi server chọn `h2` qua ALPN. Nếu h2 không có nhưng `http/1.1` là lựa chọn chung, connection có thể tiếp tục bằng HTTP/1.1.

Phân biệt ba khái niệm: **SNI chọn TLS hostname**, **ALPN chọn HTTP application protocol**, và **HTTP/2 frames/streams thực thi trao đổi HTTP sau handshake**. `h2c` không dùng TLS ALPN; reverse proxy có thể thương lượng h2 phía client nhưng nói h1 phía Tomcat.

Trên production, hãy xác minh bằng **kết quả thực tế** từ OpenSSL/curl, không chỉ nhìn XML. HTTP/2 multiplexing giảm một số overhead nhưng cần giới hạn stream, theo dõi worker pool, flow control và cập nhật bản vá bảo mật. Cấu hình h2 đúng phải đi kèm TLS an toàn, kiểm tra certificate, chính sách quyền truy cập và giám sát ở đúng hop.

## Tài liệu tham khảo

- **Apache Tomcat – The HTTP Connector**, phần HTTP/2 Support và TLS Connector:
  https://tomcat.apache.org/tomcat-11.0-doc/config/http.html
- **Apache Tomcat – The HTTP/2 Upgrade Protocol**, các thông số stream, flow control và timeout:
  https://tomcat.apache.org/tomcat-11.0-doc/config/http2.html
- **Apache Tomcat – SSL/TLS Configuration HOW-TO**, JSSE/OpenSSL và SSLHostConfig:
  https://tomcat.apache.org/tomcat-11.0-doc/ssl-howto.html
- **Apache Tomcat – Which Version Do I Want?**, đối chiếu yêu cầu JDK và Servlet/Jakarta generation:
  https://tomcat.apache.org/whichversion
- **RFC 7301 – TLS Application-Layer Protocol Negotiation (ALPN) Extension**:
  https://www.rfc-editor.org/rfc/rfc7301
- **RFC 9113 – HTTP/2**, framing, streams và protocol identifiers:
  https://www.rfc-editor.org/rfc/rfc9113
- **RFC 8446 – TLS 1.3**, handshake và EncryptedExtensions:
  https://www.rfc-editor.org/rfc/rfc8446

Các ví dụ cấu hình dùng Tomcat/Java hiện đại làm mốc tham khảo. Khi làm việc với Tomcat 9/10.1/11, JDK 8/11/17+ hoặc OpenSSL, phải đối chiếu API, TLS backend, defaults và compatibility của **đúng phiên bản được triển khai**. Nội dung ở đây minh họa kiến trúc và quy trình; không thay thế kiểm tra hệ thống thật trước khi áp dụng trên production.
