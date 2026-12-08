# Dùng javax.net.debug có giới hạn để kiểm tra quá trình TLS

Một ứng dụng Java kết nối tới **https://api.corp.example.test:443** và ném **javax.net.ssl.SSLHandshakeException**. Nhóm vận hành mở firewall TCP/443, thử ping, rồi nghĩ phải vô hiệu xác minh chứng thư để ứng dụng chạy. Tuy nhiên, gói **TCP SYN, SYN-ACK, ACK** đã hoàn tất; lỗi thật nằm ở **chuỗi chứng thư không được truststore của JVM tin cậy**. Trong ca khác, stack trace ghi **java.net.SocketTimeoutException: Connect timed out** và không xuất hiện bản ghi TLS ClientHello: đây là dấu hiệu chưa tới handshake, nên bật debug TLS diện rộng vừa không giải thích nguyên nhân vừa tăng rủi ro lộ thông tin.

**javax.net.debug** là cơ chế chẩn đoán nội bộ của **Java Secure Socket Extension (JSSE)**. Khi dùng đúng phạm vi, nó cho phép quan sát các bước **ClientHello, ServerHello, certificate selection/validation, TLS alerts, Finished** và các quyết định về trust/key managers. Nhưng đây **không phải packet capture**, không thay thế route, DNS, TCP, proxy hay log server. Tùy JDK/provider, một số kết nối TLS của ứng dụng Java có thể không dùng JSSE và vì vậy **không xuất hiện trong log này**.

Bài thuộc chương **Ứng dụng Java** của module **NETWORK_TROUBLESHOOTING**: rèn chẩn đoán từ triệu chứng, phạm vi ảnh hưởng đến DNS, IP, routing, TCP, TLS, HTTP/gRPC bằng công cụ đo, trace và log; mục tiêu là **khoanh vùng có bằng chứng thay vì thay cấu hình theo phỏng đoán**. Tất cả hostname **api.corp.example.test**, **auth.corp.example.test**, IP **192.0.2.10**, **198.51.100.20**, **203.0.113.80** và đường dẫn cert minh họa đều giả định. Không gửi request thật hoặc bật debug cho workload ngoài phạm vi được cấp quyền.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích **JSSE, SSLContext, SSLEngine/SSLSocket, TrustManager, KeyManager** và điểm phát sinh TLS debug.
2. Bật **-Djavax.net.debug=ssl:handshake** theo **một JVM, một pod/replica và một cửa sổ thử nghiệm** thay vì bật all toàn hệ thống.
3. Biết các tùy chọn bổ sung theo mức cần thiết; nhận diện rủi ro của **all, data, plaintext, packet, record**.
4. Đọc tương quan **ClientHello → ServerHello → certificate → Finished/alert** ở TLS 1.2/1.3, với giới hạn về session resumption.
5. Phân biệt **PKIX path building failed**, hostname/SNI mismatch, mTLS client-certificate, protocol/cipher incompatibility và TCP/connect timeout.
6. Biết giới hạn **JDK/version/provider**, Envoy sidecar, Netty native OpenSSL, HTTP proxy và cloud TLS termination.
7. Thu thập **timestamp, peer IP/port, JDK/runtime, log của client/server, TCP evidence** mà không làm lộ thông tin nhạy cảm.
8. Viết kết luận và phương án khắc phục an toàn; có kế hoạch tắt debug và xác minh sau thay đổi.

## 2. Xác định lỗi ở tầng nào trước khi mở JSSE debug

~~~mermaid
flowchart LR
    A["Java application"] --> B["DNS: hostname → A/AAAA"]
    B --> C["Route / proxy / NAT / firewall"]
    C --> D["TCP connect tới peer thực"]
    D --> E["TLS handshake qua JSSE hoặc provider khác"]
    E --> F["HTTP/2, HTTP, gRPC hoặc giao thức ứng dụng"]
    F --> G["Response / app logic"]
~~~

Các mốc này là **quy trình logic**, không phải đảm bảo mỗi ứng dụng luôn đi đúng một socket: HTTP proxy có thể dùng **CONNECT**, service mesh có thể terminate/reoriginate TLS, DNS có thể xảy ra ở proxy, HTTP/2 dùng connection pooling và một request có thể đi qua nhiều backend.

| Dấu hiệu đầu tiên | Bắt đầu ở lớp | Vì sao chưa bật TLS debug diện rộng |
| --- | --- | --- |
| **UnknownHostException** | DNS/resolver hoặc proxy-name resolution | Chưa có địa chỉ peer để handshake |
| **ConnectException: Connection refused** | TCP/listener/active reject | Có thể chưa gửi ClientHello |
| **SocketTimeoutException: Connect timed out** | TCP forward/return path/firewall/proxy | Timeout connect không tương đương TLS negotiation |
| **SSLHandshakeException** | TLS negotiation/trust/identity | Có cơ sở bật JSSE handshake nếu dùng JSSE |
| **SSLPeerUnverifiedException** | Peer verification/hostname/session state | Phải đọc nguyên stack và endpoint validation |
| **SocketTimeoutException: Read timed out** | Có thể TCP/TLS handshake hoặc app read | Xác định giai đoạn bằng timestamps/trace |
| **HTTP 401/403/404/503** sau TLS | HTTP/proxy/app/auth | TLS có thể đã thành công |
| **grpc-status khác 0** | gRPC/proxy/app | HTTP/2 TCP/TLS thành công không bảo đảm RPC thành công |

**Một exception type không đủ kết luận nguyên nhân gốc.** Ví dụ read timeout có thể xảy ra khi chờ **ServerHello** hoặc khi chờ HTTP response sau TLS. Mục tiêu là xác định **sự kiện cuối đã quan sát được** và **sự kiện kế tiếp bị thiếu**.

## 3. JSSE quan sát được gì và không quan sát được gì?

| Thành phần | JSSE debug có thể cung cấp | Cần nguồn khác |
| --- | --- | --- |
| JVM TLS implementation | Protocol/cipher, handshake messages, alerts | JDK runtime/provider inventory |
| Trust validation | CA chain, trust manager quyết định/lỗi | Truststore provenance, CA/security policy |
| Client identity | Key manager và certificate selection ở mTLS | Server authz/PKI logs |
| SNI | Tên được gửi trong ClientHello nếu được dùng | Application URL, proxy route/backend |
| ALPN | Protocol offers/selection nếu provider log | HTTP/2/nghttp2/gRPC client/server logs |
| DNS và IP | Có thể xuất hiện hostname trong ngữ cảnh TLS | getent/Resolve-DnsName, Java resolver, netstat |
| TCP SYN/ACK/retransmission | **Không phải chức năng của javax.net.debug** | tcpdump/Wireshark, OS TCP counters, cloud flow logs |
| Firewall/NAT/route | Không cung cấp quyết định routing end-to-end | ip route/route print/NetworkPolicy/firewall |
| HTTP request/response | Không mặc định cho biết HTTP payload/route | HTTP client wire log (có giới hạn), access logs/tracing |
| TLS do Envoy/sidecar/native provider | **Có thể không ghi trong JSSE** | Proxy/native TLS logs, mesh metrics |

**Không thấy ClientHello trong JSSE log không đồng nghĩa client không hề thử TLS.** Nó có thể dùng OpenSSL native/Conscrypt, một JVM khác, proxy termination, connection reuse, log chưa bật, sai process hoặc app chưa tới bước handshake.

## 4. TLS 1.2/1.3: các bước nhìn từ JVM

~~~mermaid
sequenceDiagram
    participant C as Java TLS client
    participant S as TLS server / proxy
    C->>S: ClientHello (SNI, versions, suites, ALPN)
    S-->>C: ServerHello (selected version/suite)
    Note over C,S: TLS 1.3: handshake messages tiếp theo được mã hóa trên wire
    S-->>C: EncryptedExtensions, Certificate, CertificateVerify, Finished
    C->>C: Trust/hostname checks theo API và chính sách
    C->>S: Finished (và client cert nếu mTLS yêu cầu)
    Note over C,S: Hoàn tất trước khi trao đổi app data thông thường
    C->>S: HTTP / gRPC request
    S-->>C: HTTP / gRPC response
~~~

Sơ đồ là **đường TLS 1.3 full handshake đơn giản**; TLS 1.2 có thứ tự/loại message khác, TLS 1.3 có optional **CertificateRequest**, post-handshake messages, resumption/PSK và HelloRetryRequest. JSSE có thể log thông điệp được xử lý **bên trong JVM** dù packet capture ngoài wire chỉ thấy dữ liệu mã hóa. Không áp dụng sơ đồ như một checklist cố định cho tất cả protocol versions.

### Ba ranh giới quan trọng

- **TCP established** chỉ chứng minh transport path cho một connection; chưa chứng minh TLS server được xác thực.
- **TLS Finished thành công** chỉ chứng minh TLS negotiation theo context, chưa chứng minh HTTP Host/path, authorization hoặc backend xử lý request.
- **HTTP status thành công** tại client có thể đến từ proxy/cache; nếu cần khẳng định backend nào phục vụ, phải ghép request ID với server logs.

## 5. JSSE gồm những bộ phận nào?

**SSLContext** quản lý cấu hình TLS cho socket/engine. **SSLSocket** và **SSLEngine** xử lý handshake và TLS records trong các API JSSE; **HttpsURLConnection**, **java.net.http.HttpClient**, nhiều JDBC/TLS connectors và frameworks có thể đi qua các API này hoặc dùng lớp/provider khác.

| Đối tượng | Vai trò | Dấu hiệu khi có vấn đề |
| --- | --- | --- |
| **TrustManager** | Quyết định peer certificate chain có đáng tin cậy không | PKIX failure, untrusted CA, constraints |
| **KeyManager** | Chọn private key/certificate local để trình diện | No suitable client cert, alias không phù hợp |
| **Truststore** | Kho CA/anchors cho trust validation | Thiếu CA/chain, sai keystore/provider |
| **Keystore** | Kho identity/private key/cert tùy ứng dụng | Mất alias, sai key password, cert hết hạn |
| **SSLParameters** | Protocols, cipher suites, SNI, endpoint identification, ALPN | Chọn config khác ý định |
| **Security providers** | Implementation và algorithm policy | Behavior/log format khác theo provider/JDK |

**Truststore ≠ keystore**. Trong kết nối HTTPS client thông thường, client **xác minh certificate của server bằng truststore**. Trong **mTLS**, client còn phải có identity phù hợp trong keystore/key manager để **trình certificate cho server**; server tương ứng phải tin client CA/identity. Không giải quyết yêu cầu client certificate bằng cách nhập certificate server vào client keystore ngẫu nhiên.

## 6. Bật debug theo mức thấp nhất trước

Với ứng dụng Java dùng JSSE, cách khởi động thông dụng:

~~~bash
java -Djavax.net.debug=ssl:handshake -jar app.jar
~~~

**-D phải đứng trước -jar** để là system property của JVM. Đặt sau tên JAR có thể khiến nó bị coi là argument của ứng dụng, không bật JSSE. Dạng option và thông tin được log phụ thuộc JDK/provider; cách dùng **ssl:handshake** là điểm khởi đầu phổ biến để tập trung vào handshake.

### Mức thu thập theo câu hỏi

| Câu hỏi | Phạm vi đề xuất | Ghi chú |
| --- | --- | --- |
| Handshake bắt đầu, kết thúc, alert nào? | **ssl:handshake** | Dùng trước trong lab/replica giới hạn |
| JVM trust CA chain nào, peer bị loại vì sao? | **ssl:handshake:trustmanager** trên JDK hỗ trợ | Có thể tăng volume và lộ metadata trust |
| JVM chọn identity client nào cho mTLS? | **ssl:handshake:keymanager** nếu provider hỗ trợ | Alias/certificate metadata có thể nhạy cảm |
| TLS session/resumption làm thay đổi hành vi? | Các option **session** tương thích JDK | Mục tiêu là chẩn đoán session, không bật mặc định |
| Cần record-level troubleshooting? | Chỉ khi đã có lý do cụ thể | **record/data/packet/plaintext** có nguy cơ lớn |
| Toàn bộ TLS engine? | **all** | **Tránh trong production** trừ phê duyệt đặc biệt |

Tên keyword có thể khác theo JDK, provider hoặc cách JVM parse options. **Không khẳng định mọi flag đều được hỗ trợ trên mọi phiên bản**; nếu JVM không sinh thông tin mong đợi, đối chiếu tài liệu JSSE của **đúng runtime**. Một số triển khai chấp nhận danh sách tùy chọn bằng dấu phẩy hoặc dấu hai chấm; trước khi áp dụng, xác minh effective JVM flags và log đầu ra.

## 7. Vì sao không mặc định bật javax.net.debug=all?

**all** có thể sinh nhiều loại debug: TLS handshake, record, trust/key manager, session, certificate chain, các cấu trúc handshake và metadata kết nối. Một số mức như **data/plaintext/packet** có thể làm log chứa **nội dung nhạy cảm** hoặc thông tin giải mã tùy provider/version.

Ngay cả chỉ **ssl:handshake** cũng có thể chứa **hostname nội bộ, SNI, subject/SAN, chain cert, key alias, truststore path, algorithm policy, session information, public certificate details** và các message/cipher-related details. **Không tuyên bố handshake-level log chắc chắn an toàn hoặc không có secrets.** Phải phân loại đầu ra là **log bảo mật nhạy cảm** cho đến khi đã kiểm tra và redaction.

Tác hại khi bật toàn cluster:

1. **Log volume** đột biến và chi phí ingest/retention tăng.
2. **CPU/I/O** tăng, có thể làm thay đổi p99 latency và chính triệu chứng đang đo.
3. Dữ liệu khách hàng, tổ chức, certificate chain hoặc credential-adjacent metadata bị đưa vào hệ thống log nhiều quyền truy cập.
4. Log từ hàng nghìn kết nối trộn lẫn, khó ghép đúng request.
5. Vô tình log trong đợt **TLS certificate rotation**, làm lộ nhiều identity hơn cần thiết.
6. Phần lớn lỗi **DNS/TCP/HTTP** không được giải thích tốt hơn dù thu TLS logs lớn.

Nguyên tắc: **một JVM → một phiên ngắn → một đích và một request kiểm soát → log bảo vệ → tắt debug**. Không sử dụng mục tiêu “hết lỗi bằng mọi giá” để vô hiệu hostname verification, trust validation hoặc cipher policy.

## 8. Preflight: điều gì phải biết trước khi bật?

Ghi các thông số:

| Hạng mục | Câu hỏi |
| --- | --- |
| Process và runtime | PID/Pod/JVM thực nào tạo TLS connection? Java 8/11/17/21+, vendor/build? |
| TLS provider | JSSE/SunJSSE, Conscrypt, Netty OpenSSL, native client, sidecar? |
| Role | JVM là **client** hay **server** của TLS connection đang lỗi? |
| Peer | Tên FQDN, actual A/AAAA IP, port, SNI/ALPN, proxy/gateway? |
| Thời điểm | Request ID, UTC time window, lỗi xảy ra bao lâu và bao nhiêu lần? |
| Ảnh hưởng | Một host/replica/version hay mọi instances; chỉ một TLS endpoint hay toàn bộ? |
| TLS policy | mTLS? Truststore/keystore? JDK disabled algorithms? Allowed protocols? |
| Quyền | Có approval restart/canary? Ai có quyền xem/giữ/xóa log? |
| Data minimization | Có thể tái hiện bằng request synthetic không chứa token/customer data? |

Trước khi đụng debug, đọc exception chain chính xác và kiểm tra **có ClientHello được gửi chưa** bằng evidence có sẵn. Nếu chứng cứ chỉ ra **connect refused**, ưu tiên socket/firewall; nếu **PKIX path building failed**, JSSE trustmanager/handshake logs có giá trị cao hơn.

## 9. Phạm vi triển khai trên desktop, service và container

**Local/test**:

~~~bash
java -Djavax.net.debug=ssl:handshake -jar diagnostic-app.jar
~~~

**Service JVM**: đưa JVM property vào cấu hình startup **của đúng service** theo deployment owner. Một property môi trường **JAVA_TOOL_OPTIONS** có thể được JVM launcher đọc ở nhiều môi trường và áp cho nhiều Java processes trong phạm vi biến môi trường; **không đặt toàn node/base image** nếu chỉ điều tra một JVM. **JDK_JAVA_OPTIONS** có semantics riêng theo launcher/JDK version; không giả định mọi JDK đều hỗ trợ giống nhau.

**Kubernetes**: chọn **một replica canary** có traffic thử riêng; điều chỉnh JVM startup flag qua quy trình deploy/rollout được duyệt. Đổi Deployment environment **là thao tác thay đổi cluster state**, có thể restart Pods và ảnh hưởng availability. Không bật flag đồng loạt chỉ để thu một handshake.

**Process đang chạy**: không mặc định một lệnh **System.setProperty** hay runtime attach sẽ làm JSSE bắt đầu ghi đúng theo ý định; initialization/cache/provider có thể đọc property tại thời điểm khác nhau. Phương án đáng tin cậy thường là **khởi động JVM mục tiêu với flag đã xác minh**, trong maintenance/canary có approval. Có thể tham khảo JFR/TLSHandshake events nếu JDK hỗ trợ và tổ chức cho phép, nhưng JFR **không tương đương toàn bộ JSSE handshake debug**.

## 10. JDK 8 so với các JDK mới: đừng phụ thuộc vào chuỗi log cứng

JSSE output không phải API ổn định cho mọi phiên bản. Log của Java 8 có thể trông như **ClientHello, TLSv1.2, Cipher Suites...**, còn các JDK mới hơn thường có prefix kiểu:

~~~text
javax.net.ssl|DEBUG|...|...|...|Produced ClientHello handshake message
javax.net.ssl|DEBUG|...|...|...|Consuming ServerHello handshake message
javax.net.ssl|ERROR|...|...|...|Fatal (CERTIFICATE_UNKNOWN): ...
~~~

Đây là **mẫu cấu trúc**, không phải log thật hoặc thông điệp chắc xuất hiện nguyên văn. Các field có thể chứa thread, thời điểm, class nguồn, mức log, handshake type. **Không viết bộ lọc chỉ tìm đúng một câu tiếng Anh/line** rồi kết luận không có lỗi khi kết quả trống.

Với TLS 1.3, không mong đợi **ServerKeyExchange** giống TLS 1.2; nhiều cấu trúc như **EncryptedExtensions** hoặc **CertificateVerify** có tính chất khác. Trong resumption/PSK, server certificate có thể không được gửi trong mọi handshake; sự vắng mặt của message Certificate **không tự chứng minh server giả mạo**. Phải xem negotiated protocol/resumption state.

## 11. Giới hạn log theo thời gian và đúng một kết nối thử

Mẫu quy trình production-safe:

1. Chọn **một JVM/replica** có thể nhận **test request được ủy quyền** mà không chứa dữ liệu thật.
2. Ghi **UTC timestamp**, JDK build, workload identity, destination hostname/port và expected TLS policy.
3. Bật **ssl:handshake**, không bật **all/data/plaintext**.
4. Chỉ gửi **một hoặc vài requests nhỏ** tới endpoint mục tiêu; mỗi lần ghi request ID ở tầng ứng dụng.
5. Thu log trong **cửa sổ ngắn được phê duyệt**; giới hạn log volume/retention và người xem.
6. Đối chiếu **exception + event cuối + peer identity + server/proxy logs**.
7. Tắt cờ debug bằng cách **khôi phục startup configuration**; nếu phải restart, thực hiện rollout có kiểm soát.
8. Kiểm tra **sau khi tắt**: chức năng, error rate, CPU/I/O và log collection về mức bình thường.

**Không nên đưa một token, mật khẩu, private key, truststore password hoặc truy cập thật vào command line chỉ để tái hiện.** JVM flags có thể lộ trong process list, container spec, deployment manifest và diagnostic dumps. Sử dụng hệ quản lý secrets đúng chuẩn, không paste giá trị vào log/issue.

## 12. Bảo vệ log và redaction theo thứ tự an toàn

Một số dữ liệu cần xem như nhạy cảm:

| Có thể lộ | Vì sao cần bảo vệ |
| --- | --- |
| Hostname/SNI và private DNS names | Tiết lộ topology, dịch vụ, tenant hoặc môi trường |
| X.509 subject, SAN, serial, issuer | Liên kết workload identity và hệ thống PKI |
| Certificate chains và alias | Metadata về CA trust, khóa/cert rotation |
| Truststore/keystore paths | Gợi vị trí cấu hình nhạy cảm |
| Session identifiers, fingerprints, negotiated algorithms | Telemetry có thể giúp tương quan phiên hoặc security posture |
| Log chi tiết ở mức record/data | Có thể chứa **nội dung hoặc vật liệu nhạy cảm** tùy implementation |
| Exception text/custom interceptors | Có thể chứa URL, headers hoặc business identifiers |

Tách **log nguyên bản bị hạn chế quyền** và **bản redacted để chia sẻ**. Redaction nên giữ được thứ tự sự kiện, timestamps, protocol/cipher, **hostname đã pseudonymize nhất quán**, error class và certificate chain position. Không gửi raw SSL debug lên các kênh chat công khai hoặc ticket mở rộng mà không qua security policy.

Nếu phải chuyển log để xem chéo teams, mô tả **mức độ xử lý, vùng dữ liệu, thời hạn xóa và cách kiểm chứng không còn secret**. Xóa log qua quy trình retention của hệ thống; đừng ghi private key vào log với ý định xóa sau.

## 13. Đo DNS và kết nối TCP trước TLS: chặng nào đang được thử?

Các công cụ mạng hệ điều hành kiểm tra những tầng **khác** JSSE:

~~~bash
# Trên Linux, nếu có sẵn công cụ và được cấp quyền:
getent ahosts api.corp.example.test
ip route get 198.51.100.20
ss -tn
~~~

~~~powershell
# Trên Windows PowerShell:
Resolve-DnsName api.corp.example.test
Test-NetConnection api.corp.example.test -Port 443 -InformationLevel Detailed
~~~

**getent/Resolve-DnsName** có thể dùng resolver khác ứng dụng Java tùy DNS cache, proxy, JVM name service hoặc container namespace. **Route lookup tới IP** phải dùng **actual A/AAAA** mà process đã chọn. **TCP pass** chưa bảo đảm JSSE handshake pass. **ICMP ping fail** chưa chứng minh HTTPS fail vì ICMP có thể bị lọc.

Nếu dùng HTTP proxy, Java có thể tạo TCP socket tới **proxy host:port** và gửi **CONNECT api.corp.example.test:443**; packet capture tới IP origin ở client có thể **không tồn tại**. Phải đọc proxy configuration và actual socket tuple trước khi kết luận.

## 14. Mẫu request Java tối thiểu, không tắt xác thực TLS

Ví dụ Java 11+ dùng thư viện chuẩn để tạo request GET nhỏ, với connect timeout và per-request timeout. Đây là **mã giảng dạy**, chỉ chạy tới endpoint lab được phép; không dùng để thay đổi hệ thống:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class TlsProbe {
    public static void main(String[] args) throws Exception {
        URI endpoint = URI.create(
            "https://api.corp.example.test/health");

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .build();

        HttpRequest request = HttpRequest.newBuilder(endpoint)
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        HttpResponse<String> response =
            client.send(request, HttpResponse.BodyHandlers.ofString());
        System.out.println("HTTP status: " + response.statusCode());
    }
}
~~~

Không tùy chỉnh **TrustManager** để **accept all**, không tắt hostname verification và không thêm **-Dcom.sun.net.ssl.checkRevocation=false** như một cách vá. Một **200** cho endpoint /health không bảo đảm endpoint nghiệp vụ hoặc backend khác tốt. Trong Java 11+, HttpClient có connection pooling và HTTP/2; một lần thử có thể dùng connection đã tái sử dụng nếu dùng chung client; trong ví dụ tạo client mới nên dễ quan sát hơn nhưng resumption/session cache vẫn có thể ảnh hưởng.

### Lệnh chạy minh họa

~~~bash
javac TlsProbe.java
java -Djavax.net.debug=ssl:handshake TlsProbe
~~~

**Đừng biên dịch/chạy probe bên ngoài môi trường được phê duyệt** hoặc thay luồng production bằng synthetic client không có cùng truststore/proxy/TLS policy rồi so một cách máy móc. Probe chỉ hữu ích khi bạn biết những biến đang khác.

## 15. Đọc ClientHello: kiểm tra client thực sự đưa ra đề nghị gì

Trong log JSSE handshake, tìm **Produced ClientHello handshake message** (hoặc thông điệp tương đương của JDK) và ghi:

| Trường | Cần quan sát | Lỗi có thể giải thích |
| --- | --- | --- |
| **supported_versions** | TLS 1.2/TLS 1.3 hay giới hạn khác | Server không hỗ trợ version client đề nghị |
| **cipher_suites** | Danh sách algorithm client cung cấp | Không có cipher chung / policy vô hiệu hóa |
| **server_name (SNI)** | FQDN dự định tới virtual host | Sai backend cert/default virtual host |
| **application_layer_protocol_negotiation** | h2/http/1.1 nếu được dùng | HTTP/2/gRPC negotiation mismatch |
| **signature_algorithms** | Các thuật toán ký được hỗ trợ | Server/certificate algorithm không phù hợp |
| **supported_groups/key_share** | Elliptic curves/key exchange groups | Handshake negotiation thất bại/HelloRetryRequest |

**ClientHello xuất hiện ở log không chứng minh packet đã tới server**. Muốn xác minh đường mạng, ghép timestamps cùng TCP connection và capture/flow logs hai phía. Log có thể in **Produced** trước khi network write hoàn tất, hoặc socket bị lỗi sau đó.

Nếu SNI không xuất hiện, không mặc định lỗi: có thể do client dùng IP literal, vô hiệu SNI theo cấu hình, provider behavior hoặc endpoint không cần SNI; nhưng với hệ thống **multi-tenant HTTPS**, thiếu/sai SNI là giả thuyết quan trọng cần kiểm tra.

## 16. Đọc ServerHello: server đã chọn gì?

Nếu JSSE log ghi **Consuming ServerHello**, so protocol/cipher/key_share được server chọn với dự kiến:

~~~text
ClientHello: offer TLS 1.2, TLS 1.3; ALPN h2, http/1.1
ServerHello: TLS 1.3; cipher TLS_AES_128_GCM_SHA256
Next: certificate and Finished messages (tùy handshake)
~~~

Đây là **kịch bản minh họa**, không phải một server live. Nếu không thấy ServerHello:

- TCP kết nối có thể bị đóng trước khi server phản hồi.
- Server hoặc middlebox có thể gửi TLS alert ngay khi đọc ClientHello.
- Traffic có thể đi tới **HTTP plaintext port**, **proxy CONNECT chưa hoàn tất** hoặc sai backend.
- Packet thất lạc, MTU vấn đề hoặc read timeout có thể xảy ra.
- Bạn có thể đang xem **nhầm JVM/process/time window**, hoặc log bị cắt.

**Không có ServerHello** không đủ để khẳng định “server từ chối TLS version”. Cần alert/response/capture/server logs để phân biệt các giả thuyết.

## 17. Đọc Certificate và certificate chain đúng nghĩa

Khi server gửi chứng thư trong full handshake, kiểm tra:

1. **Leaf certificate**: Subject/SAN (DNS/IP), thời hạn notBefore/notAfter, KeyUsage/ExtendedKeyUsage nếu liên quan.
2. **Intermediate CA certificates**: issuer/subject chain và signature path.
3. **Trusted root/anchor**: được JVM truststore/provider chấp nhận hay không.
4. **Algorithm constraints**: key size, signature algorithm, protocol và security property restrictions.
5. **Hostname endpoint identification**: API client có bật verification và đối chiếu đúng hostname không?
6. **Certificate revocation**: có cơ chế CRL/OCSP/check policy được bật không; lỗi fetch có thể tạo triệu chứng riêng.

**Chứng thư server xuất hiện trong log không nghĩa Java đã chấp nhận chứng thư ấy.** Phải đọc kết quả trust validation/exception. Ngược lại, TLS 1.3 resumption có thể không trao lại Certificate; lúc đó cần biết session state trước khi kết luận chain thiếu.

**Một certificate chain đúng trên OpenSSL của laptop** chưa chắc giống JVM truststore/proxy/SNI path hoặc endpoint thật của Java app. So đúng peer và đúng Java runtime.

## 18. PKIX path building failed: nhận diện và khoanh vùng

Mẫu stack trace thường gặp:

~~~text
javax.net.ssl.SSLHandshakeException:
  PKIX path building failed:
  sun.security.provider.certpath.SunCertPathBuilderException:
  unable to find valid certification path to requested target
~~~

**Cơ chế trực tiếp:** JVM không xây được chuỗi chứng thư đáng tin theo trust anchors/constraints của ngữ cảnh ấy. Các khả năng cần kiểm tra:

- Server gửi **thiếu intermediate certificate**.
- Server dùng **private/internal CA** chưa có trong truststore JVM.
- Ứng dụng nạp **custom truststore khác** với JVM mặc định.
- Server hoặc proxy **trả chứng thư khác theo SNI/hostname/backend**.
- Certificate chain bị lỗi thời hạn hoặc algorithm constraints (có thể có exception chuyên biệt khác).
- Truststore path/type/provider và permission khiến config không như dự kiến.

**Không import leaf certificate ngẫu nhiên vào cacerts của JVM** để bỏ qua hiểu biết PKI: có thể che vấn đề chain hoặc làm phát sinh trust exception không kiểm soát. Cần xác định đúng CA ownership, trust anchor policy và distribution channel; hướng sửa có thể là **server gửi đủ intermediate** hoặc **CA nội bộ hợp lệ được phân phối có kiểm soát**.

## 19. JVM truststore không luôn giống OS certificate store

Các đường đi cần phân biệt:

| Trường hợp | Hệ quả |
| --- | --- |
| Default JSSE trust settings | JDK/provider chọn trust anchors theo cấu hình runtime |
| **javax.net.ssl.trustStore** đã set | Có thể dùng truststore custom thay vì nguồn mặc định |
| **javax.net.ssl.trustStoreType** đã set | JKS/PKCS12/PKCS11 hoặc provider-specific type |
| Java custom SSLContext | Có thể dùng TrustManager/truststore khác system properties |
| HTTP client custom SSL parameters | Hostname/protocol/cert policies có thể riêng |
| Container image bundling | JDK cacerts khác host OS/desktop |
| Native OpenSSL provider | Thường có trust configuration/logging khác JSSE |

Tùy runtime, JSSE có cơ chế tìm **jssecacerts/cacerts** hoặc truststore được chỉ định; đường đi và thứ tự cụ thể cần đối chiếu JDK/vendor. **Không suy Java tin OS root CA store chỉ vì trình duyệt trên host mở HTTPS thành công**.

Nếu dùng **keytool** để đọc truststore được phép:

~~~bash
keytool -list -keystore /path/to/approved-truststore.p12 -storetype PKCS12
~~~

Thay đường dẫn giả bằng file được chủ sở hữu cho phép; **đừng đưa mật khẩu vào command line bằng -storepass** vì có thể lộ qua process history/logs. Nếu keytool yêu cầu password, dùng kênh an toàn theo quy định và chỉ thu metadata cần thiết. **Không xuất private key**, không chụp toàn bộ keystore/secret để gửi ticket.

## 20. Hostname mismatch: chain trusted vẫn có thể fail

Một server có certificate hợp lệ do CA đáng tin nhưng SAN chỉ chứa **api.prod.example.test**, trong khi ứng dụng gọi **auth.corp.example.test**.

~~~text
Requested HTTPS hostname: auth.corp.example.test
TLS SNI (nếu có):        auth.corp.example.test
Peer certificate SAN:    DNS:api.prod.example.test
Trust chain:             valid theo CA
Hostname verification:   FAILED
~~~

Lỗi có thể xuất hiện dưới dạng **No subject alternative DNS name matching**, **No name matching ... found**, **SSLHandshakeException** hoặc exception khác tùy API/provider. **Trust chain hợp lệ ≠ tên máy chủ hợp lệ**.

Các điểm phải phân biệt:

- **SNI** được gửi trong ClientHello để giúp server chọn virtual host/cert.
- **Hostname verification** là quyết định của client về cert có phù hợp **hostname nó muốn liên lạc** không.
- **DNS** ánh xạ hostname → IP; DNS record hợp lệ không chứng minh cert SAN khớp.
- **HTTP Host/:authority** ảnh hưởng virtual-host routing **sau TLS**; không tự thay SNI.

Nếu một thử nghiệm dùng **https://10.40.12.20** thay cho URL hostname, certificate có thể **không chứa IP SAN**, khiến thất bại đúng quy tắc; không tắt hostname verification để “kiểm tra IP”. Dùng probe giữ URL hostname/SNI và override IP theo khả năng công cụ nếu cần so backend, vẫn phải xác minh proxy path.

## 21. SNI: đúng IP nhưng server chọn sai certificate

Nhiều website/backend chia sẻ **một IP:443** và chọn virtual host theo **Server Name Indication (SNI)**:

~~~text
Client request: https://billing.corp.example.test
DNS answer: 198.51.100.20
TLS ClientHello SNI: billing.corp.example.test
Ingress/LB: chọn TLS certificate + route cho billing
~~~

Nếu client **không gửi SNI** hoặc gửi **auth.corp.example.test**, ingress có thể trả **default certificate** hoặc chuyển request sang backend khác. JSSE handshake debug giúp quan sát **server_name extension** nếu được log, nhưng cần ghép với **load balancer/TLS termination logs** để kết luận server đã nhận/chọn gì.

SNI có thể khác **HTTP Host** do application/framework/proxy tùy chỉnh. Với HTTP/2, **:authority** cũng cần xem. **SNI đúng mà certificate sai** có thể do ingress config, certificate binding, SNI default, stale upstream, LB target khác hoặc cert rotation chứ không phải DNS sai.

**Không gửi hostname nội bộ thật trong một báo cáo không có phân quyền**; một ClientHello/PCAP có thể lộ SNI tùy TLS version/features/connection design.

## 22. Certificate chain hợp lệ nhưng certificate đã hết hạn

Khác với không tìm thấy CA, certificate có thể có issuer đáng tin nhưng **notAfter đã qua**, hoặc **notBefore** còn ở tương lai so với đồng hồ client.

| Kiểm tra | Bằng chứng |
| --- | --- |
| NotBefore/NotAfter của leaf và intermediates | JSSE certificate metadata hoặc keytool/openssl trên endpoint được phép |
| Đồng hồ hệ thống/JVM host | OS time/NTP trạng thái, UTC và time zone |
| Chứng thư mỗi backend/LB | SNI/target selection, IP thật, certificate serial |
| Rotation gần đây | Deployment/secret manager/ingress reload timeline |
| Truststore và CA | Anchor/path validity, không nhầm với hostname |

**CertificateExpiredException** hoặc **CertificateNotYetValidException** có thể xuất hiện trong chain stack; cách wrap phụ thuộc provider. **Không chỉnh clock host cho “khớp certificate”**, không bật ignoreValidity. Sửa đồng bộ NTP hoặc certificate lifecycle đúng root cause và chính sách PKI.

## 23. TLS protocol version: client và server phải có điểm chung

Ví dụ client chỉ cho **TLS 1.3**, server hoặc middlebox chỉ hỗ trợ **TLS 1.2**:

~~~text
Client offered: TLSv1.3
Server supports: TLSv1.2 only
Handshake: cannot negotiate common protocol
~~~

Nhưng log **protocol_version** hoặc **handshake_failure** không tự chứng minh đây là mismatch: còn có cipher/signature/group constraints, SNI routing, mTLS policy. Hãy so ClientHello **supported_versions** với server TLS config và log server cùng thời gian.

Một số JDK phiên bản mới **mặc định vô hiệu hóa protocol/algorithm cũ** bởi security policy. **Không bật TLSv1.0/TLSv1.1 hoặc cipher yếu** để chữa lỗi production theo phản xạ. Ưu tiên cập nhật server/proxy/JDK và cấu hình bảo mật tương thích; mọi ngoại lệ tạm thời phải được Security owner xét duyệt.

## 24. Cipher suite mismatch: không đọc mỗi tên TLS version

Với TLS 1.2, cipher suites có thể biểu đạt **key exchange, authentication, encryption và hash**; khả năng chọn còn phụ thuộc signature algorithms, certificate type, enabled algorithms, JDK restrictions. Với TLS 1.3, tên cipher suites như **TLS_AES_128_GCM_SHA256** **không mã hóa đầy đủ** thuật toán xác thực/key exchange như cách naming TLS 1.2; extensions như **supported_groups, key_share và signature_algorithms** quan trọng.

Ví dụ giả định:

~~~text
Client TLS 1.2 suites: chỉ ECDHE_RSA_AES_128_GCM_SHA256
Server certificate: ECDSA và không có RSA-compatible authentication path
Result: có thể không tìm được lựa chọn phù hợp theo policy/stack
~~~

**Đừng tự thêm một suite yếu hoặc sửa java.security disabledAlgorithms** chỉ để handshake pass. Xem effective protocols/cipher suites trên cả client và server, signature/group compatibility, certificate key type và JDK/provider restrictions.

**Không có cipher chung** là một giả thuyết cần cả hai phía xác nhận; alert chung **handshake_failure** không tự kết luận chính xác cặp thuật toán nào thiếu.

## 25. mTLS: server có yêu cầu client certificate không?

Trong **mutual TLS**, server có thể phát **CertificateRequest** (vị trí/phương thức tùy TLS version). Client JSSE dùng **KeyManager** để chọn client certificate phù hợp và chứng minh sở hữu private key.

~~~mermaid
sequenceDiagram
    participant C as Java client
    participant S as mTLS server
    C->>S: ClientHello
    S-->>C: ServerHello, Certificate, CertificateRequest
    C->>C: Trust server, select client cert/key
    C->>S: Client Certificate + proof, Finished
    S->>S: Verify client cert/identity/authorization
    S-->>C: Finished hoặc fatal alert theo kết quả
~~~

Mẫu tổng quát, không phải thứ tự chuẩn cho mọi TLS 1.2/1.3 flows; CertificateRequest có thể vắng nếu server không yêu cầu client auth, và session resumption có thể làm log khác full handshake.

Nếu **server báo unknown_ca** cho certificate client, không có nghĩa **Java client không tin CA của server**. Đó có thể là **server không tin client CA**, client cert không đúng chain hoặc lỗi policy. Đọc **log phía nào phát alert** và kiểm tra trust/key stores của đúng phía.

## 26. KeyManager chọn sai alias hoặc không có client certificate

Ứng dụng có keystore chứa hai aliases:

~~~text
Alias backend-a: client cert cấp cho payments-service
Alias backend-b: client cert cấp cho reporting-service
Server: CertificateRequest với CA authorities / signature constraints
Java KeyManager: chọn alias? không tìm alias phù hợp?
~~~

Nếu JVM không chọn được certificate đúng, client có thể gửi **empty Certificate** hoặc không trình credential phù hợp theo protocol/provider; server có thể trả alert hoặc đóng kết nối.

Kiểm tra:

1. **javax.net.ssl.keyStore / keyStoreType** hoặc custom SSLContext/key manager thực dùng.
2. Alias có **private key tương ứng** hay chỉ chứa certificate public?
3. Certificate có **Client Authentication EKU**, key usage và validity phù hợp không?
4. Issuer CA và signature algorithms có hợp yêu cầu CertificateRequest không?
5. Server có policy **mTLS identity/subject/SAN/SPIFFE** riêng không?
6. Có thay đổi keystore rotation, alias default hoặc container-mounted Secret gần incident không?

Đừng xuất keystore/private key để “debug nhanh”. Với quyền được cấp, **keytool -list** có thể đọc metadata; với vấn đề alias, chọn bản log JSSE **keymanager** có giới hạn và phối hợp PKI owner.

## 27. TrustManager failure và KeyManager failure xuất hiện ở hai phía khác nhau

| Tình huống | JVM nào cần xem | Dấu hiệu chính |
| --- | --- | --- |
| Java client không tin server certificate | **Client JVM** | PKIX/trustmanager rejects server chain |
| Java client không kiểm tra được server hostname | **Client JVM/API layer** | SAN/endpoint identification mismatch |
| Server yêu cầu client cert nhưng Java client thiếu | Client JVM + **server logs** | CertificateRequest, alias selection, no cert |
| Java server không tin client certificate | **Server JVM** nếu dùng JSSE | PKIX/unknown CA khi verify client |
| Server mTLS authz deny dù cert hợp lệ | Server/gateway authorization logs | TLS có thể hoàn tất nhưng request bị 403 |

Lưu ý: **TLS client và HTTP client không luôn cùng process**. Trong service mesh, Java gọi local sidecar plaintext hoặc TLS app-side, rồi sidecar mới mTLS tới upstream. Nếu server mTLS ở Envoy, bật JSSE trên Java backend có thể **không hiển thị handshake của hop Envoy→Envoy**.

## 28. TLS alert: ai gửi và khi nào?

Các chuỗi có thể xuất hiện:

~~~text
Produced fatal alert: certificate_unknown
Received fatal alert: handshake_failure
Fatal (CERTIFICATE_UNKNOWN): PKIX path building failed
~~~

Đây là **mẫu khái niệm**, định dạng thực khác theo JDK. Phải tách:

- **Produced**: JVM tạo/gửi alert theo ngữ cảnh của nó.
- **Received**: JVM nhận alert từ peer/proxy; **lý do cụ thể ở phía peer** có thể không có trong log client.
- **Fatal exception local**: JVM ném lỗi/đóng handshake; một alert được phát hay không phụ thuộc connection state.
- **Alert name** chỉ là mã giao thức, **không nhất thiết mô tả root cause đầy đủ**.

Ví dụ **Received fatal alert: bad_certificate** có thể do server từ chối cert client, trust/expiry/identity hoặc policy khác; client không thể biết chính xác lựa chọn trust manager của server nếu thiếu log server.

**Không kết luận “CA của client hỏng” chỉ từ unknown_ca** nếu chưa xác định ai phát alert và chain nào bị đánh giá.

## 29. TLS 1.3 session resumption: thiếu Certificate không phải lúc nào cũng bất thường

Một HTTP client dùng keep-alive/TLS session cache có thể:

- **Tái sử dụng TCP/TLS connection đang mở**: request mới không phát thêm ClientHello.
- Mở TCP mới nhưng dùng **TLS session resumption/PSK**: handshake ngắn hơn, có thể không gửi đầy đủ server certificate.
- Nhận **NewSessionTicket** sau khi handshake; đây không phải request HTTPS mới.
- Dùng HTTP/2 multiplex nhiều streams trên một TLS connection.

Vì vậy **một request HTTP mới nhưng JSSE không log handshake mới** không chứng minh debug hỏng. Kiểm tra connection pooling, session cache, request timestamp và actual socket ID. Nếu cần kiểm tra certificate rotation, thực hiện thử **new connection/session trong lab được phép** thay vì xóa session cache hoặc ngắt kết nối của toàn bộ production.

Đừng giả định mọi JDK cung cấp cùng session debug events. Phân biệt **TLS connection**, **TLS session** và **application request**.

## 30. ALPN: TLS thành công nhưng HTTP/2/gRPC chưa chắc thành công

**Application-Layer Protocol Negotiation (ALPN)** cho client/server chọn protocol application như **h2** hoặc **http/1.1** trong TLS handshake, nếu cấu hình/stack sử dụng.

~~~text
Client offers ALPN: h2, http/1.1
Server selects: http/1.1
Application expects: gRPC over HTTP/2
~~~

TCP/TLS có thể thành công nhưng **gRPC không chạy đúng**. Cần so:

- ALPN offer và negotiated value trong handshake logs nếu có.
- Java HTTP/gRPC client runtime/provider và HTTP/2 settings.
- TLS termination tại ingress/LB/service mesh và protocol upstream.
- gRPC method/path, deadlines và **grpc-status trailers**.

**HTTP status 200 không có nghĩa gRPC success** nếu trailers cho **grpc-status** khác 0. Nếu server trả HTTP 421/404 hoặc reset vì Host/:authority, vấn đề có thể ở L7 routing, không còn là TLS trust chain.

## 31. HTTP proxy CONNECT: hai TLS endpoints khác nhau

Một Java HTTPS request có thể đi qua forward proxy:

~~~text
Java HttpClient → proxy.corp.example.test:3128  (TCP)
                → CONNECT api.corp.example.test:443
Proxy          → api.corp.example.test:443       (TCP)
Java          ↔ API: TLS inside CONNECT tunnel (nếu tunnel thuần)
~~~

Nếu corporate proxy thực hiện **TLS inspection**, nó có thể terminate TLS của client rồi tạo một TLS connection khác tới origin; certificate Java thấy có thể do **enterprise interception CA** cấp, không phải public certificate trực tiếp từ origin.

Các kiểu lỗi:

- Proxy TCP connect timeout **trước CONNECT**: không mong đợi ServerHello origin từ JSSE.
- Proxy trả **HTTP 407 Proxy Authentication Required**: chưa phải lỗi truststore server.
- Proxy trả **HTTP 502/503** khi upstream không reachable: TLS inner handshake có thể chưa bắt đầu.
- Java nhận certificate do proxy cấp nhưng enterprise CA **không nằm trong JVM truststore**: PKIX failure trong Java trong khi browser host hoạt động.
- Proxy route tới backend khác theo policy: JSSE SNI/certificate khác với trực tiếp.

**Không bỏ qua proxy/inspection để “chữa PKIX”** khi đây là chính sách tổ chức. Xác nhận proxy path, CA ownership và cách phân phối CA đáng tin với Security/PKI team.

## 32. TLS termination ở load balancer và sidecar

~~~mermaid
flowchart LR
    J["Java client"] -->|TLS A| LB["Ingress / Load Balancer"]
    LB -->|TLS B hoặc HTTP| SC["Sidecar / gateway"]
    SC -->|HTTP/TLS C| APP["Backend Java app"]
~~~

**TLS A, B, C là các handshake khác nhau**, có thể với các certificate, CA và SNI khác nhau:

| TLS leg | Nơi bật debug nếu dùng JSSE | Phép đo bổ sung |
| --- | --- | --- |
| Java client → LB | **Java client** | LB TLS logs, SNI/cert binding |
| LB → sidecar | Chỉ Java nếu **LB dùng JSSE** | LB/Envoy/NGINX logs, native TLS metrics |
| Sidecar → backend Java | **Java backend** nếu backend terminate TLS bằng JSSE | Sidecar upstream logs, mTLS identities |

Nếu ứng dụng backend nhận **HTTP plaintext từ sidecar**, bật javax.net.debug ở backend **không giúp xem TLS A hoặc B**. Ngược lại, log TLS của client có thể hoàn tất thành công nhưng request cuối cùng 503 do **LB upstream**: phải điều tra leg B/C và HTTP/backend.

**Không nhầm certificate server do Java client thấy với certificate mTLS nội bộ của service mesh**. Đó có thể là hai identity/certificate authorities độc lập.

## 33. Netty, gRPC và native OpenSSL: khi JSSE debug trống

Một số frameworks hỗ trợ **JDK SSL provider** hoặc **OpenSSL/native provider**. Ví dụ Netty gRPC có thể dùng **JdkSslContext** hay **OpenSslContext** tùy dependencies/config/platform.

| Trường hợp | Bật javax.net.debug có thể thấy? | Hướng thay thế |
| --- | --- | --- |
| Java standard HttpsURLConnection | Thường **có** khi dùng JSSE mặc định | JSSE + app exception |
| Java 11+ HttpClient qua JDK SSL stack | Thường **có** với cấu hình phù hợp | JSSE + HTTP client logs |
| Netty TLS với **JDK provider** | Có thể thấy JSSE handshake | Netty channel logs/exception |
| Netty tcnative/OpenSSL | **Không nhất thiết** | Netty/native SSL telemetry |
| Envoy sidecar mTLS | **Không** nếu TLS chỉ ở Envoy | Envoy TLS/admin/metrics logs được phép |
| Browser ngoài JVM | **Không** | Browser/network/OS/proxy logs |
| JVM tùy chỉnh SSLContext/provider | Phụ thuộc provider | Provider-specific logging |

Nếu thấy **SSLHandshakeException** trong log ứng dụng, vẫn cần xem **full stack trace/package/class**, vì frameworks có thể wrap native/transport errors. Không suy rằng string “SSL” tự chứng minh **SunJSSE** thực xử lý connection.

**Không ép chuyển provider sang JDK SSL chỉ để có logs** trong production nếu chưa đánh giá HTTP/2 performance, cipher support, ALPN và latency. Quan sát provider thật là bước đầu.

## 34. JDK security properties và cấu hình bị override

Một server cũ chỉ cho TLS 1.0 có thể hoạt động với JDK cũ nhưng fail sau update. Trước khi sửa flag, đối chiếu:

- **java.version, java.vendor, java.home** của JVM đang chạy.
- **jdk.tls.disabledAlgorithms** và **jdk.certpath.disabledAlgorithms** trong security configuration của runtime.
- **jdk.tls.client.protocols**, **https.protocols** hoặc framework-specific settings nếu được dùng.
- SSLParameters explicit enabled protocols/cipher suites.
- Container image base JDK và injected config files.
- SNI/ALPN/hostname verification behavior theo API.

Không có một flag nào áp dụng đồng nhất cho tất cả thư viện; ví dụ **https.protocols** thường liên quan các API HTTPS nhất định, **jdk.tls.client.protocols** liên quan default client protocols trong nhiều JSSE contexts, nhưng **custom SSLContext/SSLParameters** có thể override. Phải xác minh effective ClientHello và application config thay vì tin một biến môi trường.

**Không sửa global java.security để bật lại thuật toán yếu** như bước thử đầu; thay đổi có thể tác động mọi kết nối TLS trong JVM.

## 35. Cipher/protocol debug không thay thế việc xác nhận đúng runtime

Một cluster có thể chạy:

~~~text
replica-a: Java 11.0.x, JDK bundled truststore A
replica-b: Java 17.0.x, custom truststore B
replica-c: Java 21.0.x, native SSL provider C
~~~

Khi một replica lỗi TLS, tập trung vào **runtime/version/provider/truststore/certificate chain của replica đó**, không dùng lệnh java -version trên laptop của người vận hành để suy backend container.

Trong Java process đã chạy, công cụ như **jcmd PID VM.command_line** hoặc **VM.system_properties** có thể giúp xác định cấu hình, nhưng **có khả năng làm lộ secret/system properties** và cần đúng quyền. Chỉ dùng theo chính sách, lọc/redact trước khi lưu. Trong container, đọc **image/JVM startup flags** và logging pipeline theo owner; không dump toàn bộ env hay process command line ra ticket công khai.

**Một certificate khác trên một replica** có thể do mounted Secret, rolling update hoặc SNI backend selection; không kết luận DNS toàn cluster sai từ một kết quả.

## 36. Cách thu log an toàn khi ứng dụng có nhiều kết nối đồng thời

Trong JVM đa luồng, **JSSE log của nhiều sockets trộn nhau**. Cần:

1. Chọn traffic **synthetic nhỏ**, request ID duy nhất ở tầng app.
2. Ghi **thread/connection metadata** nếu library cung cấp, nhưng tránh thêm payload nhạy cảm.
3. Ghi thời gian theo UTC hoặc offset rõ và đồng bộ giữa client/server/proxy.
4. Nếu có thể, dùng **một replica cô lập test traffic** thay vì production toàn cluster.
5. Ghép **Java exception timestamp** với các dòng Produced/Consuming, peer address/port và selected handshake.
6. Không kết luận từ **dòng ClientHello của connection khác** chỉ vì cùng process.
7. Với HTTP/2, lưu **stream/request ID**: nhiều requests trên một TLS session.
8. Với connection pooling, ghi có reuse connection không, tránh chờ ClientHello mới cho mỗi request.

**Không phải mọi JSSE log đều chứa connection ID dễ ghép**; nếu thiếu, dùng trace/app client metrics/OS socket logs và giảm concurrency trong lab. Không tăng logging của cả service vô hạn chỉ để tránh phân tích.

## 37. Correlation giữa client JVM và server JVM

Giả sử client và server đều dùng JSSE:

~~~text
Client Java:
  09:02:11.100  Produced ClientHello
  09:02:11.142  Consuming ServerHello
  09:02:11.147  PKIX path building failed

Server Java:
  09:02:11.102  Consuming ClientHello
  09:02:11.140  Produced ServerHello and Certificate
  09:02:11.153  Received certificate_unknown
~~~

Đây là **timeline giả định**, không phải log output thật. Nếu đồng hồ đồng bộ, nó hỗ trợ giả thuyết **client trust validation failed**. Server nhận alert từ client là evidence bổ sung; nhưng **alert tương tự có thể do lý do khác** nên client stack PKIX là yếu tố quyết định.

Nếu chỉ server ghi **handshake_failure**, có thể nó không có thông tin chain/trust của client; đọc thêm TLS negotiation/keymanager/client log. Nếu clock skew, ghép theo **source IP:port, backend IP:port và connection lifetime**; NAT/LB có thể thay tuple.

**Không đưa toàn bộ PCAP + JSSE logs ra nơi không có kiểm soát**; thu đúng leg và redact theo sensitivity.

## 38. Khi cần deeper certpath trace, không bật cùng lúc mọi thứ

Một số JDK cung cấp security property debug như:

~~~bash
java -Djavax.net.debug=ssl:handshake:trustmanager -jar app.jar
~~~

Trong trường hợp **PKIX path building** chưa rõ và có phê duyệt, một công cụ khác là **java.security.debug** với category **certpath** (nếu JDK hỗ trợ):

~~~bash
java -Djava.security.debug=certpath -jar app.jar
~~~

**Đây không phải cùng property với javax.net.debug**, và mức output/detail có thể lớn, chứa certificate/path-building metadata nhạy cảm. Không bật hai cơ chế hoặc **all** tràn lan; phải chọn một câu hỏi, một phạm vi nhỏ và thời hạn ngắn. Một số provider không theo logging của SunCertPathBuilder; cần kiểm tra documentation đúng runtime.

Không dùng certpath trace để thay thế **certificate expiry/hostname/SNI evidence** từ logs hiện có. **Một lỗi PKIX có thể kết thúc ở algorithm constraints hoặc trust anchor**, cần đọc cause chính xác, không tự import thêm CA khi nguyên nhân thuộc constraints.

## 39. TLS handshake và TCP retransmission: cùng thời gian nhưng hai dữ liệu

Mẫu:

~~~text
09:12:00.100 Java: Produced ClientHello
09:12:00.105 TCP: client sent TLS bytes
09:12:00.405 TCP: retransmission
09:12:01.000 Java: Read timed out
~~~

**Một ClientHello được “Produced”** không chứng minh server nhận. Nếu TCP capture phía client thấy retransmission và server capture không có bytes, nghi **forward network path**, firewall, MTU hoặc capture gap. Nếu server capture có ClientHello và gửi TLS alert, nghi **server/protocol/policy**; nếu client nhận ServerHello rồi ném PKIX, nghi **trust validation**.

Chú ý với **TLS 1.3**, dữ liệu handshake sau một phần đầu **được mã hóa trên wire**, nên Wireshark không thể luôn đọc certificate từ PCAP khi thiếu quyền/kỹ thuật giải mã được phê duyệt. **JSSE log và PCAP bổ sung cho nhau**, không nên kỳ vọng nội dung giống từng byte giữa hai nguồn.

## 40. HTTP 403/503 sau TLS: dừng đào sâu handshake khi không còn phù hợp

Một request có thể:

~~~text
TCP connection established
TLS 1.3 handshake Finished / peer verified
HTTP request sent
Ingress returns HTTP 403 (WAF/auth) hoặc 503 (no healthy backend)
~~~

Lúc này, vấn đề là **authorization, HTTP Host/path, upstream backend, load balancer, service mesh hoặc ứng dụng**. JSSE debug có thể cho biết handshake hoàn tất, nhưng **không chỉ ra WAF rule, gRPC status hay reason 503 ở proxy**.

Nhiệm vụ tiếp: ứng dụng/client request ID, HTTP response headers (được redact), gateway access logs, backend logs, service discovery/EndpointSlice, TLS termination topology và latency. Không thêm CA, mở mọi cipher suite hoặc tắt hostname validation để chữa HTTP 403/503.

## 41. Tình huống A — PKIX path building failed sau khi đổi JDK image

**Bối cảnh:** Chỉ Pod Java 17 vừa rollout báo SSLHandshakeException **PKIX path building failed** khi gọi internal API; Pod Java 11 cũ hoạt động. TCP/443 thông, JSSE log thấy **ServerHello** và certificate chain.

**Giả thuyết:** JDK image mới mang **truststore khác**, thiếu enterprise CA, hoặc app dùng truststore path/permissions thay đổi. Cũng có thể server trả intermediate khác theo backend/SNI, nên không kết luận chỉ từ phiên bản JDK.

**Đối chứng:** cùng hostname, actual backend IP, SNI, server certificate chain, java.home, trustStore config, CA trust anchors và rollout timestamps. So chain được server trình với CA chính thức được tổ chức cấp; **không import leaf cert hay tắt TrustManager** như workaround lâu dài.

**Cơ chế trực tiếp khi xác nhận:** trust chain không được JVM mới chấp nhận. **Root cause** có thể là packaging truststore hoặc chain của server; cần chọn remediation đúng phía và nghiệm thu trên canary.

## 42. Tình huống B — Certificate trusted nhưng hostname không khớp

**Bối cảnh:** Java HttpClient gọi **https://auth.corp.example.test**, TLS server trả cert SAN **api.corp.example.test**. Chain được CA tin cậy nhưng Java ném **No subject alternative DNS name matching**.

**Cơ chế:** hostname verification thất bại, không phải DNS chưa resolve hoặc TCP bị firewall chặn.

**Kiểm tra:** URL hostname, effective SNI, cert SAN trên đúng endpoint, LB certificate binding và config virtual host. Có thể client đang dùng alias DNS không nằm trong cert SAN.

**Không sửa:** bỏ hostname verification, trust-all manager hoặc dùng IP URL thiếu IP SAN. **Sửa đúng:** certificate/hostname/LB config nhất quán theo service contract và PKI owner.

## 43. Tình huống C — Sai SNI dẫn đến default certificate

**Bối cảnh:** Hai Java services kết nối cùng IP:443. Service X SNI **billing.corp.example.test** và thành công; service Y dùng IP literal hoặc gửi SNI khác, nhận default certificate không khớp.

**Dấu hiệu:** JSSE ClientHello của Y thiếu/sai **server_name**; ingress TLS logs cho thấy virtual host mặc định; SAN của cert Y nhận không chứa hostname dự kiến.

**Không kết luận** DNS sai chỉ vì IP giống nhau; nhiều FQDN chia sẻ cùng IP là thiết kế bình thường. Kiểm tra API client URL, SSLParameters/SNI, proxy path và ingress certificate selector.

**Khắc phục:** cấu hình đúng hostname/SNI/cert binding; không tắt SNI trên toàn JVM để “tránh sai cert”.

## 44. Tình huống D — Certificate hết hạn trong lúc một số phiên vẫn thành công

**Bối cảnh:** Sau certificate rotation thất bại, request mới qua Java client ném certificate validation error, nhưng một số requests trên HTTP/2 connection đang mở vẫn HTTP 200.

**Giải thích:** **connection reuse/resumption** có thể khiến các requests không thực hiện full certificate handshake mới ngay lúc đó; nhưng còn cần xác minh client đang chọn backend/certificate nào.

**Bằng chứng:** JSSE lỗi ở **new TLS connections**, cert leaf notAfter trên endpoint cụ thể, LB/Secret rotation, client connection pool và UTC time. Không dùng success trên connection cũ để chứng minh certificate mới hợp lệ.

**Khắc phục:** rotation certificate đúng chain, SAN, thời hạn/CA; nghiệm thu bằng kết nối mới được phê duyệt trên các backend. Không đặt lại đồng hồ hệ thống hoặc tắt validation.

## 45. Tình huống E — Server yêu cầu mTLS nhưng client không có identity

**Bối cảnh:** Java client có truststore tin server, nhưng không có keystore/key manager cung cấp client certificate. Server yêu cầu mTLS, JSSE log thể hiện **CertificateRequest** và client không chọn được alias thích hợp.

**Cơ chế ứng viên:** client không trình client certificate phù hợp; server có thể đóng handshake hoặc gửi alert tùy TLS version/policy.

**Cần đo:** keyStore/SSLContext thực dùng, KeyManager selection, certificate ClientAuth EKU, alias/private key availability, CA authorities trong request và server auth logs.

**Không sửa:** nhập certificate public vào truststore rồi nghĩ client đã có private key; hoặc hạ server mTLS sang optional/none không phê duyệt.

## 46. Tình huống F — Java client nhận unknown_ca do server từ chối client cert

**Bối cảnh:** Java client trình certificate issued bởi enterprise CA-A; mTLS server chỉ trust CA-B. Java nhận **Received fatal alert: unknown_ca**, server logs cho thấy không xây được cert path cho client.

**Cơ chế:** server **không tin client certificate chain**, khác tình huống client không tin server certificate. Client truststore có thể hoàn toàn đúng.

**Đối chứng:** issuer/chain của client cert, server trust anchors, SPIFFE/identity policy nếu có, certificate EKU và server log. Nếu server trả 403 **sau TLS**, phân biệt identity authentication thành công nhưng authorization deny.

**Khắc phục:** CA/trust distribution hoặc client identity phù hợp theo PKI owner, không nhập CA bừa bãi hay vô hiệu server verification.

## 47. Tình huống G — TLS version không có giao

**Bối cảnh:** Client JDK mới chỉ cung cấp TLS 1.3 do cấu hình; appliance cũ chỉ hỗ trợ TLS 1.2. JSSE log thấy ClientHello supported_versions, server gửi alert hoặc đóng kết nối.

**Giả thuyết:** protocol mismatch, nhưng **handshake_failure** cũng có thể do ciphers, groups hoặc policy. Phải đối chiếu server supported versions/actual listener và policy.

**Đối chứng:** client enabledProtocols, server TLS config, actual ServerHello/alert, app/library SSLParameters. Nếu cả hai hỗ trợ TLS 1.2 nhưng client không offer, tìm override ở client.

**Không sửa:** bật lại TLS 1.0/1.1 và suites yếu cho toàn JVM. Ưu tiên nâng cấp appliance và áp TLS policy phù hợp được Security phê duyệt.

## 48. Tình huống H — Cipher hoặc signature algorithm không tương thích

**Bối cảnh:** TCP tới server TCP/443 ổn. Client TLS1.2 cung cấp nhóm cipher/sigalgs cụ thể, server có certificate/handshake policy không tương thích; server trả handshake_failure.

**Cơ chế ứng viên:** no shared cipher, signature constraints, unsupported_groups hoặc key exchange mismatch. **Không thể chọn nguyên nhân chỉ dựa vào alert**.

**Bằng chứng:** full ClientHello offers, server cipher/key/certificate config, JSSE algorithm constraints, provider/JDK build và log TLS server.

**Khắc phục:** thống nhất bộ thuật toán hiện đại được hỗ trợ; không dùng **SSL_RSA/3DES/RC4**, không hạ security level do đoán. Sau sửa kiểm tra negotiated version/cipher từ đúng client và server.

## 49. Tình huống I — Connect timeout, TLS debug im lặng là hợp lý

**Bối cảnh:** Java ném **java.net.SocketTimeoutException: Connect timed out** khi gọi api.corp.example.test:443. Bật ssl:handshake nhưng không thấy ClientHello cho request đó.

**Cơ chế ứng viên:** chưa thiết lập TCP tới peer hoặc HTTP proxy; route/firewall/NAT/SG/DNS selected IP/return path có thể là blocker. **Không có ClientHello** trong tình huống này **không tự là lỗi JSSE**.

**Đối chứng:** actual A/AAAA và IP chosen, proxy target, TCP SYN/retrans/response, OS route lookup, LB listener, cloud flow logs. Nếu TLS server nằm sau sidecar/ingress, xác định hop nào chưa connect.

**Hành động:** chuyển sang network TCP diagnostics và tắt debug; không import certificate hoặc thay TLS versions khi chưa tới handshake.

## 50. Tình huống J — Server đóng socket ngay sau ClientHello

**Bối cảnh:** Java debug **Produced ClientHello** rồi nhận EOF/connection reset, không có ServerHello rõ ràng. Tcpdump client thấy packet đã được gửi; server hoặc load balancer có RST/FIN.

**Các nguyên nhân cần phân biệt:** server TLS policy từ chối, wrong port/protocol, SNI host không được hỗ trợ, firewall middlebox đóng, timeout, rate limit hoặc thực tế server chưa nhận dữ liệu.

**Đối chứng:** server/gateway logs đúng source tuple và thời gian, packet capture hai đầu, TLS termination listener config, actual SNI và proxy CONNECT state. Nếu server nhận và cố tình gửi reset, **không mô tả đó là packet loss** chỉ vì Java không thấy Certificate.

**Không khẳng định** cipher mismatch khi log chỉ có EOF; có thể cần server handshake diagnostics nhưng vẫn chỉ bật trong phạm vi nhỏ.

## 51. Tình huống K — Client gửi TLS vào cổng HTTP plaintext

**Bối cảnh:** Service Java được đổi từ **https://backend:8443** sang **https://backend:8080**, nhưng port 8080 chỉ phục vụ HTTP plaintext. TCP connect thành công, JSSE ClientHello gửi đi rồi gặp **Unsupported or unrecognized SSL message**, **Not an SSL/TLS record** hoặc peer đóng kết nối.

**Cơ chế:** **scheme/port/termination mismatch**, không phải CA thiếu. Lỗi cụ thể phụ thuộc client/provider và HTTP server phản hồi.

**Đối chứng:** Service/Ingress/EndpointSlice port mapping, app listeners, server logs, packet đầu tiên ở destination và TLS termination topology. Xác định đâu là **TLS port** và đâu là **HTTP backend port**.

**Không sửa:** bật SSLv3 hoặc all ciphers; cần sửa URL scheme, listener/targetPort hoặc proxy TLS origination phù hợp kiến trúc.

## 52. Tình huống L — Corporate TLS inspection CA không nằm trong JVM

**Bối cảnh:** Chrome trên laptop vào partner.example.test thành công; Java container qua corporate HTTPS proxy gặp PKIX path building failed. Java JSSE nhận certificate issuer là **Corp Inspection CA**, trong khi direct public endpoint có certificate issuer khác.

**Cơ chế ứng viên:** doanh nghiệp dùng proxy TLS inspection; OS/browser trust được enterprise CA, còn **Java runtime/container truststore chưa được phân phối CA** theo chính sách.

**Bằng chứng:** explicit/transparent proxy, CONNECT/tunnel logs, SNI, leaf issuer, actual JVM truststore và enterprise PKI policy.

**Khắc phục:** nếu inspection là thiết kế được duyệt, phân phối **đúng enterprise trust anchor** tới Java runtime qua quy trình PKI; không tắt hostname verification, không bypass proxy và không import một leaf certificate không rõ nguồn.

## 53. Tình huống M — JSSE log im lặng vì gRPC dùng Netty native SSL

**Bối cảnh:** Java gRPC client báo SSL handshake error, nhưng **-Djavax.net.debug=ssl:handshake** không ghi event tương ứng; Netty pipeline sử dụng **OpenSslContext/tcnative**.

**Cơ chế:** TLS negotiation nằm ở **native OpenSSL provider**, không phải JSSE logging path. Đây không phải bằng chứng handshake không xảy ra.

**Cần đo:** effective Netty SslProvider, SSL context builder/transport config, native SSL error logs, gateway/client connection metrics và peer cert/ALPN nếu provider cho phép. Có thể dùng synthetic JDK JSSE probe **để so** nhưng nó có provider/cipher/truststore khác, không thay thế app.

**Không chuyển production sang JdkSslContext** chỉ để bật debug nếu chưa kiểm định hiệu năng và tương thích; ưu tiên provider-specific observability.

## 54. Tình huống N — JVM upgrade thay policy thuật toán

**Bối cảnh:** Sau chuyển Java 8 sang Java 17, chỉ các kết nối tới appliance cũ lỗi. JSSE log thấy client không cung cấp protocol/cipher suite server cần, hoặc cert bị algorithm constraints từ chối.

**Giải thích:** JDK security properties/default enabled protocols và cipher suites thay đổi; một số thuật toán lỗi thời bị vô hiệu hóa. Tuy nhiên **truststore/certificate chain/SNI** cũng có thể thay cùng lúc khi đổi image.

**Đối chứng:** JDK build, java.security overrides, ClientHello before/after, certificate algorithm/key size, app SSLParameters và logs appliance. Không dùng **“Java 17 không hỗ trợ TLS”** như kết luận tổng quát.

**Biện pháp:** nâng cấp server TLS stack/certificate để đáp ứng policy hiện đại; ngoại lệ tạm thời chỉ sau đánh giá rủi ro.

## 55. Tình huống O — Certificate rotation và connection pooling gây lỗi chập chờn

**Bối cảnh:** Một ingress có ba replicas; một replica chưa nhận certificate mới. Java HttpClient pool reuse khiến một số requests thành công lâu, nhưng new TLS connections chọn replica lỗi nhận expired cert.

**Giả thuyết:** backend-specific cert drift và pool/resumption; DNS/IP/route vẫn có thể bình thường.

**Bằng chứng:** certificate serial/issuer/SAN/notAfter theo **backend IP/SNI**, LB target selection, requests mới/cũ, connection reuse, deployment/config history và TLS logs thời điểm lỗi.

**Không coi** một lần openssl s_client tới VIP là đại diện mọi backend. Kiểm tra nhiều endpoints **có giới hạn và được phép**, giữ SNI/hostname, tránh traffic scan.

## 56. Tình huống P — TLS và ALPN hoàn tất nhưng gRPC lỗi

**Bối cảnh:** Java gRPC client kết nối TCP/TLS thành công, server chọn **http/1.1** thay vì **h2**, hoặc HTTP/2 được chọn nhưng backend trả trailers **grpc-status=14**.

**Phân loại:** trường hợp ALPN mismatch là **protocol negotiation/configuration ở TLS–L7 boundary**; trường hợp grpc-status=14 khi HTTP/2 đã hoạt động là **RPC/upstream application failure**, chưa đủ cơ sở quy cert/trust.

**Bằng chứng:** handshake ALPN, gRPC client/server logs, :authority, :path, backend route, deadlines, proxy retries và trailers. Trong Java gRPC với native provider, có thể cần native logs thay JSSE.

**Không chỉnh truststore hoặc tắt TLS** để chữa grpc-status khi peer verification đã hoàn tất.

## 57. Tình huống Q — TLS thành công nhưng 503 đến từ ingress

**Bối cảnh:** Client JVM log TLS Finished và hostname verification thành công; ứng dụng nhận HTTP 503. Ingress access logs có response code details **no healthy upstream** sau rolling update, backend service endpoints ready=false.

**Cơ chế:** lỗi **ingress/backend readiness/Service routing**, không phải JSSE TLS handshake. Điều này vẫn đúng dù client nhìn thấy **SSL connection** trong stack trace lúc gọi HTTPS.

**Đối chứng:** request ID, ingress TLS/frontend connection, backend EndpointSlice/Pod Ready, proxy upstream host, deployment timeline. Không nên mở record-level TLS logs khi điều tra đã chuyển sang HTTP upstream.

**Hành động:** giải quyết readiness/route/availability đúng owner, không thay CA/cert và không tăng TLS debug scope.

## 58. Tình huống R — Một đích IPv6 lỗi nhưng IPv4 TLS tốt

**Bối cảnh:** FQDN trả A và AAAA. JVM/client chọn AAAA và gặp connect timeout; một probe ép IPv4 từ lab thành công. JSSE không thấy handshake cho lần IPv6 timeout.

**Cơ chế ứng viên:** IPv6 route/firewall/Service listener/PMTU hoặc DNS address selection, **chưa phải TLS validation**. Một tình huống khác có IPv6 TCP thành công nhưng certificate khác do backend/SNI, khi ấy quay lại TLS.

**Đối chứng:** A/AAAA ở thời điểm request, actual remote IP/family, route IPv6, TCP SYN/SYN-ACK, LB dual-stack config và IPv6 security rules.

**Không tắt IPv6 hoặc xóa AAAA** như biện pháp tạm thời nếu tổ chức có yêu cầu dual-stack; sửa đúng route/policy/backend và nghiệm thu cả hai families.

## 59. Cây quyết định: bật JSSE debug lúc nào và dừng lúc nào?

~~~mermaid
flowchart TD
    A["Java báo lỗi HTTPS/TLS"] --> B["Ghi hostname, source JVM, exception, time"]
    B --> C{"DNS và TCP tới peer thực đã được chứng minh?"}
    C -->|Chưa| D["Resolver, proxy, IPv4/IPv6, route, SYN/ACK, firewall"]
    C -->|Có| E{"Provider của TLS leg đang lỗi là JSSE?"}
    E -->|Không| F["Native OpenSSL/Envoy/provider logs"]
    E -->|Có| G["Bật ssl:handshake trên một JVM, cửa sổ ngắn"]
    G --> H{"Có ClientHello của connection thử?"}
    H -->|Không| I["Đúng process? Pool reuse? Proxy CONNECT? Scope/logging?"]
    H -->|Có| J{"Có ServerHello / TLS peer phản hồi?"}
    J -->|Không| K["TCP read/remote alert, proxy/server listener, packet path"]
    J -->|Có| L{"Bị lỗi cert/identity?"}
    L -->|Có| M["TrustManager, PKIX, SAN/SNI, KeyManager/mTLS"]
    L -->|Không| N{"Version/cipher/ALPN hoặc alert?"}
    N -->|Có| O["ClientHello/ServerHello và server TLS policy"]
    N -->|Không| P["TLS Finished? HTTP/gRPC/backend status"]
    D --> Q["Ghép client/server/proxy evidence"]
    F --> Q
    I --> Q
    K --> Q
    M --> Q
    O --> Q
    P --> Q
    Q --> R["Kết luận, mitigation được duyệt, tắt debug, nghiệm thu"]
~~~

**Không cần đi hết cây nếu đã tìm được cơ chế trực tiếp.** Ví dụ chứng cứ **Connect timed out trước TCP established** khiến TLS flags không còn ưu tiên. Nếu Java nhận **PKIX path building failed**, đừng mở firewall rộng để thử; nếu TLS Finished và HTTP 503, chuyển sang ingress/backend.

## 60. Runbook 20 bước khi cần bật javax.net.debug có giới hạn

1. **Định nghĩa triệu chứng:** exception class, nguyên nhân sâu nhất trong stack, HTTP/gRPC status, timestamp và request ID.
2. **Chọn đúng connection:** FQDN, actual remote A/AAAA IP, port, SNI, TLS role client/server, method/path.
3. **Xác nhận JVM:** application/pod/replica/PID, JDK vendor/version/build, Java process thực tạo socket.
4. **Xác nhận provider:** JSSE, custom SSLEngine, Netty native, sidecar/proxy hay load balancer TLS leg.
5. **Phân tầng:** DNS resolution, proxy/PAC, route, TCP handshake, TLS, HTTP/gRPC; loại những tầng đã có bằng chứng ổn.
6. **Kiểm tra quyền:** người phê duyệt bật debug, thời gian, dữ liệu thử, logging scope và rollback.
7. **Chọn canary/test replica:** hạn chế một JVM và một đích; tránh global JAVA_TOOL_OPTIONS hoặc all-node injection.
8. **Ghi baseline:** runtime flags/truststore/SSLContext ownership, error rate, p95/p99 và log volume trước khi thử.
9. **Bật cờ tối thiểu:** -Djavax.net.debug=ssl:handshake trên startup đã được phê duyệt.
10. **Đảm bảo log thu đúng nơi:** JVM thường phát diagnostic ra stderr hoặc logging stream tương ứng; xác minh container runtime/systemd/collector.
11. **Gửi request synthetic nhỏ:** một request id, method/path, timeout có kiểm soát và endpoint được phép.
12. **Đọc Produced ClientHello:** supported_versions, cipher_suites, SNI, ALPN và actual connection context.
13. **Đọc ServerHello/alerts:** selected protocol/cipher, peer response, lỗi/đóng connection trước hay sau ServerHello.
14. **Đọc certificate/validation:** SAN, issuer/chain, trust anchors, expiry, algorithm constraints; chỉ bật trustmanager khi cần.
15. **Nếu mTLS:** CertificateRequest, client alias/key selection, server trust decision và policy identity.
16. **Nếu lỗi network:** dùng client/server tcpdump hoặc OS counters trên đúng 5-tuple, không gọi TLS error khi chưa tới handshake.
17. **Nếu TLS success:** chuyển kiểm tra HTTP Host/route, ALPN/HTTP2/gRPC trailers, ingress/sidecar/backend logs.
18. **Ghép chéo dữ liệu:** timestamps UTC, proxy path, NAT/LB, JDK logs hai phía, certificate rotation/config changes.
19. **Kết luận và sửa đúng lớp:** chọn least-privilege PKI/TLS/network remediation, approval, rollback; không disable validation.
20. **Tắt debug và nghiệm thu:** khôi phục startup, đo lại từ source từng lỗi, kiểm tra log retention và bảo mật output.

**Sau bước 9 không tự động tăng logging scope** nếu chưa cần. Mức **trustmanager/keymanager** chỉ có giá trị khi câu hỏi nằm ở cert chain/mTLS; mức **packet/data/plaintext/all** có rủi ro tăng cao và không phải bước bắt buộc.

## 61. Những ngộ nhận thường làm sai lệch kết luận

| Ngộ nhận | Cách đọc đúng |
| --- | --- |
| “Ứng dụng là Java nên mọi TLS đều xuất hiện trong javax.net.debug.” | Native OpenSSL, Conscrypt, Envoy, proxy có thể dùng provider khác |
| “Bật debug SSL là packet capture.” | JSSE debug phản ánh TLS engine, không hiển thị route/SYN/ACK đầy đủ |
| “Không thấy ClientHello nghĩa không có request.” | Có thể pool reuse, wrong JVM, native TLS, proxy, log chưa thu |
| “Có Produced ClientHello nghĩa server đã nhận nó.” | Cần TCP/network evidence tại peer |
| “Không thấy ServerHello là chắc protocol_version sai.” | Có thể firewall, reset, wrong port, HTTP proxy chưa CONNECT |
| “Bật all trên toàn cluster chắc chẩn đoán nhanh hơn.” | Log quá lớn, lộ dữ liệu, ảnh hưởng performance |
| “ssl:handshake không chứa metadata nhạy cảm.” | SNI/cert/alias/CA/topology có thể nhạy cảm |
| “PKIX path building failed nghĩa cứ import leaf cert.” | Cần kiểm tra chain, CA/truststore/algorithm policy |
| “Browser tin server nghĩa JVM cũng tin.” | OS/browser truststore khác JDK/container/custom SSLContext |
| “Truststore và keystore là một.” | Truststore tin peer; keystore giữ local key/cert identity tùy vai trò |
| “CertificateRequest nghĩa server chắc đã trust client.” | Nó chỉ yêu cầu credential; server còn phải verify |
| “Client nhận unknown_ca nghĩa client không tin server.” | Alert có thể do server không tin client cert |
| “Chain valid đồng nghĩa hostname match.” | SAN/endpoint identification là kiểm tra riêng |
| “SNI và HTTP Host luôn giống nhau.” | Proxy/API có thể đặt khác, chọn route/cert khác |
| “Một SAN DNS match nếu tôi gọi bằng IP.” | IP literal cần IP SAN/semantics phù hợp |
| “TLS 1.3 phải có mọi message giống TLS 1.2.” | Protocol handshake khác; resumption còn có thể lược cert |
| “TLS handshake_failure tự chứng minh no shared cipher.” | Còn có version/group/identity/policy |
| “JDK upgrade thất bại thì bật TLS1.0/weak cipher.” | Phải so policy/cert/runtime và nâng peer trước |
| “TLS Finished nghĩa HTTP/gRPC chắc tốt.” | L7 routing, authz, service backend và grpc-status còn cần |
| “HTTP 200 nghĩa gRPC success.” | Kiểm tra grpc-status trong trailers |
| “HTTP 503 nghĩa TLS certificate sai.” | Có thể do ingress không có healthy backend |
| “Chỉ log client đủ xác định server vì sao gửi alert.” | Server logs thường cần để phân biệt alert nguyên nhân |
| “Trust-all là thử vô hại.” | Vô hiệu hóa bảo vệ MITM, có thể vi phạm chính sách |
| “Cứ đổi HTTPS URL sang IP sẽ làm phép thử tương đương.” | SNI/Host/hostname verification/proxy path đổi |
| “Một replica TLS thành công chứng minh tất cả replicas tốt.” | Cert/CA/Secret/JDK khác theo backend và rollout |
| “jcmd VM.system_properties luôn an toàn để paste.” | Có thể lộ secrets/system property values |
| “Cần giữ debug sau khi sửa để theo dõi.” | Tắt ngay; dùng metrics/tracing ít nhạy cảm hơn |
| “Log trống xác nhận server không gửi packet.” | Collector, stderr, wrong process, connection reuse, sampling |

## 62. Mẫu biên bản chẩn đoán Java TLS

~~~text
Incident ID / UTC timestamp / người chịu trách nhiệm:
Business symptom, affected user cohort, error rate/SLO:
Java app, pod/VM/PID, namespace, JVM version/vendor/build:
TLS role (client/server), Java API/library and TLS provider:
JVM startup flags, SSLContext ownership, proxy/sidecar path:
Destination FQDN, actual A/AAAA, remote IP:port, HTTP Host:
DNS resolver, route, source IP/interface, TCP connect result:
If proxy: proxy host:port, CONNECT state, TLS termination hops:
Exact exception class and root cause chain (redacted):
Reproducer: synthetic request ID, method/path, timeouts:
javax.net.debug enabled mode, scope, approval and window:
ClientHello versions, cipher_suites, SNI, ALPN, extensions:
ServerHello negotiated version/cipher / remote alert:
Peer certificate SAN/issuer/chain/validity/serial (redacted):
Effective TrustManager/truststore path/type, CA owner:
Client mTLS certificate request, alias, cert/key policy:
Server-side trust/authentication and authorization findings:
TLS Finished vs failed stage, session resumption/cache reuse:
TCP captures: client/server/proxy location, 5-tuple, SYN/ACK:
TLS/HTTP proxy, LB, Envoy logs and response origin:
JDK, cert/Secret, route, config and ingress change history:
Alternative hypotheses rejected by which observations:
Direct mechanism established and root cause if proven:
Remediation scope, PKI/security owner, approval, rollback:
Debug disabled? log redaction/retention/security checks:
Post-change new connection and actual app request results:
IPv4/IPv6, HTTP/2/gRPC behavior, error rate/latency/SLO:
~~~

### Ví dụ kết luận khi chưa đủ chứng cứ

> “Ứng dụng Java ném SSLHandshakeException khi kết nối api.corp.example.test:443. JVM log có Produced ClientHello nhưng chưa có server-side logs, actual peer IP hay PCAP. Không đủ căn cứ kết luận cipher mismatch hoặc firewall drop. Cần xác nhận proxy path, ServerHello/alert và TCP evidence tại đúng endpoint trước khi sửa TLS policy.”

### Ví dụ kết luận về trust chain

> “Trong một canary Java 17, TCP/443 và TLS ServerHello đều xảy ra, certificate server được nhận và TrustManager báo PKIX path building failed. Ứng dụng dùng custom truststore không chứa CA nội bộ đã được PKI xác nhận, trong khi replica thành công có trust anchor này. Cơ chế là thiếu trust anchor ở canary; sửa packaging CA theo quy trình PKI, không vô hiệu validation.”

### Ví dụ kết luận khi lỗi ở L7

> “Java HttpClient hoàn tất TLS 1.3 và peer hostname verification. Client nhận HTTP 503; ingress access log với cùng request ID cho thấy upstream unavailable trong rollout. Cơ chế trực tiếp là không có ready backend ở ingress, không phải lỗi TLS negotiation. Tắt JSSE debug và chuyển điều tra sang backend readiness/EndpointSlice/proxy.”

## 63. Khắc phục đúng lớp và chứng minh không làm yếu bảo mật

| Cơ chế đã có bằng chứng | Hướng xử lý phù hợp | Điều không được làm |
| --- | --- | --- |
| Thiếu intermediate trên server | Sửa chain server theo CA/PKI owner | Import leaf tùy tiện vào mọi JVM |
| Java truststore thiếu CA nội bộ được duyệt | Phân phối trust anchor đúng runtime/canary | Trust-all manager, sửa cacerts không kiểm soát |
| Hostname/SAN mismatch | Sửa FQDN/cert SAN/SNI binding đúng contract | Bỏ hostname verification |
| Certificate expired | Rotation đúng leaf/chain và thời gian | Chỉnh đồng hồ, tắt expiry check |
| mTLS client cert thiếu/sai alias | Sửa keystore/key manager/ClientAuth cert | Hạ mTLS requirement hoặc chia sẻ private key |
| Server không tin client CA | Sửa server trust policy theo PKI owner | Mở trust mọi CA không rõ nguồn |
| Protocol/cipher mismatch | Nâng JDK/server; thống nhất TLS hiện đại | Bật SSLv3/TLSv1.0 hay suites yếu diện rộng |
| Wrong port/scheme | Sửa URL/Service/LB listener và TLS termination | Điều chỉnh CA không liên quan |
| Proxy TLS inspection PKIX | Phân phối CA kiểm định theo corporate policy | Bypass proxy, disable cert validation |
| Native TLS provider | Dùng logs/metrics đúng provider | Đổi provider production chỉ để log |
| TCP route/firewall fail trước TLS | Sửa network policy/route/return có bằng chứng | Bật all TLS debug để đo SYN |
| HTTP/gRPC fail sau TLS | Sửa L7 routing/backend/auth/retry | Nới TLS policy theo cảm giác |

### Kế hoạch nghiệm thu sau sửa

1. Kiểm thử **đúng JVM/provider** và startup config của nguồn từng lỗi.
2. Thử **new TLS connection** tới hostname thật, giữ SNI và hostname verification; không chỉ reuse session cũ.
3. Ghi negotiated **protocol/cipher/ALPN** và certificate chain phù hợp chính sách.
4. Với mTLS, xác nhận **client identity được server chấp nhận**, không chỉ client tin server.
5. Kiểm tra **HTTP/gRPC business response** và trace đúng backend; không chỉ TCP/TLS Finished.
6. Kiểm tra nhiều replicas/IPv4/IPv6 khi incident có ảnh hưởng theo backend/family.
7. Đo **error rate và p95/p99** so với baseline cùng cohort, không lấy một request đơn lẻ làm nghiệm thu.
8. Xác minh **TLS debugging đã tắt**, log volume bình thường, dữ liệu thu được bảo quản/đã redacted và retention đúng quy định.
9. Chứng minh các client/hostname **không được phép** vẫn bị TLS validation/authz từ chối.
10. Có owner, rollback và theo dõi sau rollout để phát hiện certificate/CA/config drift.

## 64. Bài tự luyện và gợi ý đáp án

### Bài 1 — Vì sao không bật all trước?

Một Java service có 300 TLS handshakes/giây và 0,2% SSLHandshakeException. Người vận hành muốn bật **-Djavax.net.debug=all** trên toàn Deployment trong 24 giờ. Bạn đề xuất gì?

**Gợi ý:** giới hạn **một canary, cửa sổ ngắn, request tổng hợp**, bắt đầu với **ssl:handshake** và thu exception gốc/proxy/server logs. **all** tăng log volume/performance risk và khả năng lộ metadata hoặc dữ liệu nhạy cảm. Có approval, retention, rollback, đo overhead.

### Bài 2 — Đặt -D ở đâu?

Hai câu lệnh:

~~~bash
java -Djavax.net.debug=ssl:handshake -jar app.jar
java -jar app.jar -Djavax.net.debug=ssl:handshake
~~~

Lệnh nào đặt system property cho JVM?

**Gợi ý:** lệnh **thứ nhất**; trong lệnh thứ hai option nằm sau **-jar app.jar**, có thể được chuyển thành application argument.

### Bài 3 — Không thấy ClientHello

App Java báo **Connect timed out**, JSSE handshake debug không có ClientHello; OS capture cho thấy SYN retries mà không SYN-ACK. Nên điều tra tầng nào?

**Gợi ý:** **DNS/actual IP, route, proxy, TCP firewall/return path**. Đừng mở truststore hoặc cipher suites khi TCP chưa established.

### Bài 4 — Produced không phải Received

JSSE client ghi **Produced ClientHello**, server logs không thấy cùng request. Có thể tuyên bố server đã đọc ClientHello không?

**Gợi ý:** chưa. Produced chỉ phản ánh JVM tạo handshake message; cần network write/capture và server-side proof, đồng thời xác định đúng connection/5-tuple.

### Bài 5 — ServerHello xuất hiện, sau đó PKIX failure

Client TCP đã established, JSSE nhận ServerHello/Certificate rồi ném **PKIX path building failed**. Vì sao mở thêm inbound TCP/443 ở cloud SG không giải quyết trực tiếp?

**Gợi ý:** L3/L4 đã đi được tới server và lỗi ở **certificate trust path**. Kiểm tra chain/intermediate, JVM TrustManager, truststore/CA/algorithm constraints.

### Bài 6 — Browser được, Java fail PKIX

Browser laptop tin endpoint nội bộ nhưng Java container không. Ba khác biệt cần kiểm tra?

**Gợi ý:** **truststore JVM khác OS/browser**, container khác runtime/CA bundle, proxy TLS inspection hoặc hostname/SNI/backend khác. Đừng import cert trước khi so actual peer.

### Bài 7 — Truststore và keystore

Client Java cần xác thực server và trình client certificate cho mTLS. Chức năng của truststore và keystore khác nhau thế nào?

**Gợi ý:** **truststore/TrustManager** xác thực server cert chain; **keystore/KeyManager** cung cấp private key và client cert nếu mTLS yêu cầu.

### Bài 8 — Hostname mismatch

Server có certificate chain trusted với SAN api.corp.example.test nhưng Java gọi auth.corp.example.test. Có cần thay truststore không?

**Gợi ý:** không nếu CA đã trusted; **SAN/hostname mismatch** cần sửa hostname/certificate/SNI/virtual host. Không tắt endpoint identification.

### Bài 9 — SNI và Host

Java gửi SNI **billing.corp.example.test** nhưng HTTP Host **payments.corp.example.test**. Có bảo đảm TLS cert và HTTP route cùng trỏ backend không?

**Gợi ý:** không. SNI quyết định TLS virtual host/cert; Host/:authority quyết định HTTP route; hai giá trị có thể gây chọn các đích khác.

### Bài 10 — Gọi HTTPS bằng IP

Probe đổi **https://api.corp.example.test** thành **https://198.51.100.20** và nhận hostname verification error. Có bằng chứng API chết không?

**Gợi ý:** chưa. Certificate có thể chỉ chứa DNS SAN; IP literal cần IP SAN thích hợp. Giữ hostname/SNI và điều khiển IP đích theo công cụ nếu cần, không dùng trust-all.

### Bài 11 — Expired certificate

Một TLS certificate hết hạn, nhưng HTTP/2 connection đã mở từ trước vẫn phục vụ một số requests. Điều đó chứng minh certificate hiện tại hợp lệ không?

**Gợi ý:** không. **Connection reuse/resumption** có thể chưa handshake lại. Nghiệm thu bằng new connections đến đúng backend/SNI và kiểm tra notAfter, chain, rotation.

### Bài 12 — TLS 1.3 resumption

Một request HTTP mới không phát sinh **Certificate** hoặc **ClientHello** mới trong JSSE debug. Điều này có luôn là dấu hiệu log bị hỏng không?

**Gợi ý:** không. HTTP keep-alive/HTTP2 reuse có thể không handshake; TLS resumption có thể không gửi chain đầy đủ. Xem session/connection lifetime.

### Bài 13 — Protocol version mismatch

Client chỉ offer TLS 1.3, server chỉ hỗ trợ TLS 1.2. Bạn cần so gì trước khi thay cấu hình?

**Gợi ý:** client **supported_versions/effective SSLParameters**, server TLS policy, server alert/logs và JDK restrictions. Không bật TLS1.0/weak suites không cần thiết.

### Bài 14 — handshake_failure có xác định cipher không?

Java nhận **Received fatal alert: handshake_failure**. Có thể kết luận chắc không có cipher suite chung?

**Gợi ý:** không. Cần xem protocol versions, signature algorithms, key shares, SNI/mTLS, server logs và TLS policy. Đây là **alert chung** có nhiều cơ chế.

### Bài 15 — Server yêu cầu client certificate

JSSE log thấy **CertificateRequest**, client không tìm được alias private-key phù hợp và server đóng handshake. Cần bổ sung điều gì, và điều gì không nên làm?

**Gợi ý:** kiểm tra **KeyManager, keystore, clientAuth EKU, issuer/algorithms và client identity**; không giải quyết bằng việc import server CA vào keystore hoặc hạ mTLS policy tùy tiện.

### Bài 16 — unknown_ca đến từ phía nào?

Client Java nhận **Received fatal alert: unknown_ca**; server log ghi không tin issuer của client cert. JVM nào cần kiểm tra trust anchors?

**Gợi ý:** **server TLS endpoint** cần trust CA của client cert; phân biệt với client truststore tin certificate server. Đừng suy alert name là lỗi trust của bên nhận.

### Bài 17 — TLS thành công nhưng gRPC lỗi

Client JSSE hoàn tất TLS1.3, ALPN chọn h2; RPC trả HTTP status 200 nhưng **grpc-status=14**. Vì sao không sửa certificate?

**Gợi ý:** TLS và HTTP/2 đã đi qua; grpc-status=14 nghĩa **UNAVAILABLE** ở tầng RPC. Kiểm tra deadline, route, upstream resets, gRPC server logs/trailers.

### Bài 18 — ALPN chọn http/1.1

Ứng dụng cần gRPC/HTTP2, nhưng server chọn **http/1.1** sau handshake. Cần kiểm tra gì?

**Gợi ý:** ClientHello ALPN offers, server/gateway ALPN policy, TLS termination và HTTP2 backend support. Một TLS handshake thành công chưa bảo đảm gRPC protocol phù hợp.

### Bài 19 — HTTP proxy trả 407

Java client connect tới proxy:3128 thành công nhưng proxy trả HTTP 407 trước CONNECT. Có nên bật thêm certpath debug không?

**Gợi ý:** không. Đây là **HTTP proxy authentication** trước TLS tới origin; cần proxy credentials/config (không log secrets), CONNECT state và proxy owner.

### Bài 20 — TLS interception CA

Certificate Java nhận có issuer Corp-Inspection-CA nhưng direct laptop không qua proxy thấy public CA. Điều gì cần xác minh?

**Gợi ý:** corporate proxy/TLS termination và **CA distribution tới JVM truststore** theo chính sách. Không bypass inspection hoặc bật insecure mode.

### Bài 21 — Netty native SSL

Java gRPC dùng Netty **OpenSslContext**; bật javax.net.debug nhưng không có log. Có thể nói client chưa TLS handshake không?

**Gợi ý:** không. Provider không dùng JSSE có thể không log. Xem native OpenSSL/Netty provider logs, network trace, peer/ALPN và gRPC errors.

### Bài 22 — TLS ở sidecar

Ứng dụng Java gửi HTTP plaintext tới Envoy sidecar, Envoy dùng mTLS tới server. Muốn kiểm tra mTLS leg, có nên chỉ bật javax.net.debug của JVM ứng dụng?

**Gợi ý:** không. TLS leg thuộc **Envoy**, cần sidecar/ztunnel/gateway logs và effective TLS policy. JSSE app debug không chứng minh sidecar mTLS.

### Bài 23 — TLS vào HTTP plaintext port

Java gọi https://server:8080 nhưng server:8080 là HTTP plaintext. JSSE nhận **Unsupported or unrecognized SSL message**. Hướng nào hợp lý?

**Gợi ý:** xác định URL **scheme/port** và TLS termination mapping đúng; không import CA hoặc nới cipher vì server không xử lý TLS trên port ấy.

### Bài 24 — Chứng thư của hai replicas khác nhau

Một VIP có hai backends; replica A trình certificate mới hợp lệ, replica B trình certificate hết hạn. Client lỗi ngẫu nhiên sau rollout. Thiết kế phép thử ra sao?

**Gợi ý:** giữ **hostname/SNI**, xác định actual endpoint/backend mỗi new connection, so certificate serial/notAfter, LB rotation state, request timestamp và connection pool. Không đánh giá chỉ một mẫu tới VIP.

### Bài 25 — Lỗi IPv6 trước TLS

Client chọn AAAA IPv6 rồi TCP connect timeout; cùng hostname qua IPv4 TCP/TLS thành công. Bật ssl:handshake có đủ giải thích không?

**Gợi ý:** không. Phân biệt **IPv6 route, firewall, LB listener, SYN/SYN-ACK và IP family selection** trước khi đụng truststore.

### Bài 26 — Chia sẻ log an toàn

Một kỹ sư định gửi toàn bộ stderr của JVM dùng **ssl:handshake:trustmanager** lên ticket public. Có vấn đề gì?

**Gợi ý:** log có thể lộ **SNI, SAN, issuer, chain, topology, truststore path và identity metadata**. Thu đúng cửa sổ, redact, phân quyền, giữ raw trong storage an toàn và đặt retention.

### Bài 27 — TLS Finished rồi HTTP 503

Java log TLS Finished và peer verified; ingress log cùng request ID trả 503 vì no ready upstream. Có nên tăng logging sang javax.net.debug=all?

**Gợi ý:** không. Chuyển sang **Ingress/Service/EndpointSlice/Pod readiness**, backend/route logs. Tắt JSSE debug vì đã xác định handshake không phải blocker.

### Bài 28 — Viết kết luận khi chưa đủ chứng cứ

Bạn có: Java app SSLHandshakeException, JSSE có Produced ClientHello và **Received fatal alert: handshake_failure**, chưa có ServerHello chi tiết, server logs, actual SNI/backend IP hay negotiated protocol/cipher. Viết kết luận ngắn.

**Gợi ý:** “Ứng dụng Java đã tạo ClientHello nhưng nhận fatal alert handshake_failure. Chưa đủ bằng chứng khẳng định root cause là cipher, TLS version, SNI, client certificate hay policy server. Cần ghép client offers, actual server endpoint, server-side alert reason và proxy/TCP path theo time window; không nới cipher hoặc trust validation trước khi xác minh.”

## 65. Ghi nhớ

**javax.net.debug là công cụ quan sát TLS của JSSE, không phải công cụ sửa lỗi hoặc packet sniffer.** Khi cần, hãy bắt đầu bằng **-Djavax.net.debug=ssl:handshake trên đúng một JVM/canary, đúng cửa sổ ngắn**, bảo vệ logs và tắt cờ sau khi lấy đủ chứng cứ. Tránh **all, data, plaintext, packet/record** nếu chưa có lý do và phê duyệt đặc biệt. Ngay cả handshake log có thể chứa metadata nhạy cảm về chứng thư, hostname và hệ thống nội bộ.

Một chẩn đoán tốt lần lượt trả lời: **DNS đã cho IP nào? TCP tới peer/proxy thực đã established chưa? TLS provider nào xử lý? ClientHello/SNI/ALPN đã được gửi chưa? ServerHello và certificate có đến? TrustManager/KeyManager/hostname checks quyết định gì? TLS alert do bên nào phát? TLS Finished chưa? HTTP/gRPC/ingress backend đã trả gì?** Đọc **PKIX, SAN mismatch, mTLS, protocol/cipher mismatch, native TLS provider và proxy** trong đúng ngữ cảnh; không suy từ một dòng alert hoặc thiếu log.

**Không vô hiệu TrustManager, hostname verification, mTLS, CA constraints hay hạ protocol/cipher yếu để làm xanh màn hình.** Thay đổi chỉ được thực hiện khi đã xác minh cơ chế, đúng security/PKI/application owner, có rollback và nghiệm thu bằng **new TLS connection cùng hostname/SNI/identity**, sau đó kiểm tra **HTTP/gRPC business response, IPv4/IPv6, error rate, latency và bảo mật log**. Kiểm tra học thuật chuyên sâu và cải thiện nội dung tiếp tục ở STEP 6 theo quy trình module.
