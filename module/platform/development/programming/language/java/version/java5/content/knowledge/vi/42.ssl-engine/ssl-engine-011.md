# Xác minh danh tính đối tác, chứng thư và tham số TLS

## 1. Xác minh danh tính là một phần của TLS handshake

SSLEngine cho phép ứng dụng Java thực hiện TLS handshake và mã hóa dữ liệu theo mô hình I/O không chặn. Khi handshake hoàn tất, hai phía có thể đã thiết lập khóa phiên và thương lượng protocol/cipher suite. Tuy nhiên, ứng dụng vẫn cần hiểu danh tính của peer đã được xác thực theo chính sách nào.

Có ba câu hỏi riêng biệt:

1. **Certificate path có đáng tin không?** Chuỗi chứng thư có được xác minh tới trust anchor mà ứng dụng tin cậy không?
2. **Peer có đúng endpoint mong đợi không?** Chứng thư có đại diện cho hostname hoặc định danh dịch vụ mà ứng dụng đang kết nối không?
3. **Peer được phép làm gì?** Danh tính đã xác thực có được ánh xạ tới tài khoản, service hoặc quyền nghiệp vụ phù hợp không?

Trust chain hợp lệ chưa đủ để kết luận đã kết nối đúng hostname. Hostname khớp cũng không cấp quyền nghiệp vụ. Ứng dụng cần thực hiện đủ các bước theo loại kết nối.

Bài thuộc chương **SSLEngine** của module **JAVA_VERSION_JAVA5**. Nội dung tập trung vào TrustManager, PKIX path validation, hostname verification, SAN, SNI, client authentication, TLS parameters, certificate lifecycle và identity mapping. SSLEngine được giới thiệu từ Java 5 và vẫn là API chuẩn hiện hành; các API và protocol bổ sung sau Java 5 được ghi rõ phiên bản. Khi triển khai thực tế, dùng JDK còn được hỗ trợ và TLS 1.2/1.3 theo khả năng runtime, không hạ cấp xuống protocol hoặc thuật toán đã lỗi thời.

## 2. Ba lớp xác minh cần tách biệt

| Lớp | Câu hỏi | Cơ chế chính |
|---|---|---|
| Xác minh chứng thư | Ai phát hành chứng thư và chuỗi có hợp lệ không? | TrustManager, PKIX, trust anchors |
| Xác minh endpoint | Chứng thư có đúng hostname/dịch vụ được yêu cầu không? | Endpoint identification, SAN |
| Xác thực và phân quyền ứng dụng | Danh tính peer tương ứng với principal nào và được phép làm gì? | Principal mapping, policy nghiệp vụ |

Ví dụ client kết nối api.example.com:

- TrustManager xác minh chứng thư máy chủ có chuỗi tin cậy, chữ ký và thời hạn hợp lệ.
- Endpoint identification xác minh SAN của chứng thư phù hợp với api.example.com.
- Ứng dụng có thể tiếp tục kiểm tra service identity hoặc tenant được phép gọi API.

Nếu chỉ kiểm tra CA chain, một chứng thư hợp lệ cho other.example.com có thể vẫn được một CA công cộng tin cậy. Điều đó không chứng minh peer đang kết nối là api.example.com.

Nếu chỉ so sánh subject DN hoặc một chuỗi tên tùy ý, ứng dụng có thể bỏ qua các quy tắc xác minh hostname và certificate path của TLS.

## 3. Vai trò của SSLContext, KeyManager và TrustManager

SSLContext chứa cấu hình TLS dùng để tạo SSLEngine. Khi khởi tạo, ứng dụng có thể cung cấp:

- KeyManager[]: chọn private key và certificate chain của chính ứng dụng khi cần chứng minh danh tính local.
- TrustManager[]: xác minh chứng thư peer.
- SecureRandom: nguồn ngẫu nhiên mật mã cho provider.

KeyStore thường được dùng làm nơi chứa private key/certificate chain hoặc trust anchors, nhưng hai mục đích này khác nhau:

| Kho | Nội dung điển hình | Mục đích |
|---|---|---|
| Identity keystore | Private key và certificate chain của ứng dụng | Chứng minh danh tính local |
| Truststore | CA certificate hoặc trust anchor được tin cậy | Xác minh danh tính peer |

Không đưa private key vào truststore chỉ vì muốn tin cậy một CA. Không coi mọi certificate peer gửi lên là trust anchor. Peer thường gửi leaf certificate và intermediate certificates; trust anchor phải đến từ cấu hình tin cậy của ứng dụng.

TrustManagerFactory tạo TrustManager theo provider. Với ứng dụng thông thường, nên dùng TrustManager chuẩn được khởi tạo từ truststore có kiểm soát thay vì tự viết logic xác minh chữ ký và certificate path.

## 4. Trust chain và PKIX path validation

Một certificate chain thường có cấu trúc:

~~~text
Leaf certificate của endpoint
          |
          | được ký bởi
          v
Intermediate CA
          |
          | được ký bởi
          v
Root CA / Trust Anchor
          |
          v
Truststore của ứng dụng
~~~

PKIX path validation kiểm tra đường dẫn từ chứng thư đầu cuối tới trust anchor được chấp nhận. Việc xác minh bao gồm nhiều yếu tố, tùy chính sách và provider:

- Chữ ký trên từng certificate.
- Issuer/subject relationship trong chain.
- Thời hạn notBefore và notAfter.
- Basic Constraints và vai trò CA.
- Key Usage và Extended Key Usage.
- Path constraints và policy constraints.
- Thuật toán/chữ ký bị cấm theo chính sách bảo mật.
- Revocation status nếu được cấu hình.

Không tự nối một certificate bất kỳ vào chain chỉ vì issuer DN trông có vẻ đúng. Tên issuer không chứng minh chữ ký hợp lệ.

Root CA thường không cần được peer gửi lại trong handshake; ứng dụng phải có trust anchor tương ứng trong truststore. Intermediate certificate có thể được peer gửi hoặc được cung cấp qua cơ chế quản lý chứng thư phù hợp.

## 5. Cấu hình TrustManagerFactory với truststore

Ví dụ dưới đây nạp một truststore riêng và tạo TrustManager chuẩn:

~~~java
import java.io.FileInputStream;
import java.io.InputStream;
import java.security.KeyStore;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

KeyStore trustStore = KeyStore.getInstance(
    KeyStore.getDefaultType()
);

InputStream input = new FileInputStream("trusted-cas.jks");

try {
    trustStore.load(input, trustStorePassword);
} finally {
    input.close();
}

TrustManagerFactory trustManagerFactory =
    TrustManagerFactory.getInstance(
        TrustManagerFactory.getDefaultAlgorithm()
    );

trustManagerFactory.init(trustStore);

SSLContext sslContext = SSLContext.getInstance("TLS");

sslContext.init(
    null,
    trustManagerFactory.getTrustManagers(),
    null
);
~~~

Truststore ở ví dụ phải được quản lý như một phần cấu hình bảo mật. Chỉ nhập CA certificate sau khi xác minh fingerprint hoặc nguồn phát hành qua kênh tin cậy. Không nhập certificate do chính peer không tin cậy gửi tới rồi lập tức coi nó là CA tin cậy.

Có thể gọi trustManagerFactory.init(null) để dùng truststore mặc định theo provider/runtime. Khi cần kiểm soát rõ tập CA được tin cậy, dùng truststore do ứng dụng quản lý.

Password của truststore không thay thế bảo vệ private key. Nếu ứng dụng chỉ dùng truststore chứa CA công khai, không có private key của client/server trong đó.

## 6. Tạo SSLEngine client và bật xác minh hostname

SSLEngine không tự động biến mọi kết nối client thành một kết nối HTTPS đã xác minh hostname. Ứng dụng phải bật endpoint identification algorithm trước khi bắt đầu handshake.

Ví dụ cho client kết nối endpoint HTTPS:

~~~java
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLEngine;
import javax.net.ssl.SSLParameters;

String host = "api.example.com";
int port = 443;

SSLContext context = createConfiguredSslContext();

SSLEngine engine = context.createSSLEngine(host, port);

engine.setUseClientMode(true);

SSLParameters parameters = engine.getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");

engine.setSSLParameters(parameters);

engine.beginHandshake();
~~~

setEndpointIdentificationAlgorithm("HTTPS") yêu cầu JSSE thực hiện kiểm tra định danh endpoint theo quy tắc HTTPS trong quá trình xác minh chứng thư. API này có từ Java 7.

Hãy thiết lập trước beginHandshake(). Nếu endpoint identification thất bại, handshake phải thất bại; ứng dụng không được tiếp tục sử dụng kết nối như thể peer đã được xác thực.

createSSLEngine(host, port) cung cấp thông tin peer host cho engine và provider, nhưng chỉ truyền hostname vào hàm tạo không thay thế endpoint identification. Phải cấu hình thuật toán kiểm tra phù hợp.

Với giao thức không phải HTTPS, cần áp dụng quy tắc định danh endpoint đúng giao thức hoặc identity policy của ứng dụng. Không gắn nhãn HTTPS một cách máy móc cho mọi loại kết nối TLS.

## 7. Hostname verification và Subject Alternative Name

Hostname verification trả lời câu hỏi: chứng thư có đại diện cho hostname mà client định kết nối không?

Đối với chứng thư máy chủ hiện đại, tên DNS hoặc địa chỉ IP cần được thể hiện trong Subject Alternative Name (SAN):

- dNSName cho hostname.
- iPAddress cho địa chỉ IP.
- Các loại SAN khác như URI hoặc email có thể dùng cho identity policy riêng.

Ví dụ SAN DNS:

~~~text
Subject Alternative Name:
    DNS:api.example.com
    DNS:api.internal.example.com
~~~

Ví dụ SAN IP:

~~~text
Subject Alternative Name:
    IP Address:192.0.2.10
~~~

Không dựa vào Common Name (CN) như cơ chế chính để xác minh hostname. Quy tắc hiện đại dựa trên SAN; CN fallback đã lỗi thời và không nên được dùng làm nền tảng identity policy mới.

Wildcard certificate phải tuân theo quy tắc matching của TLS provider và chính sách cấp phát. Không tự viết so sánh chuỗi kiểu endsWith(".example.com"), vì cách đó có thể chấp nhận hostname sai hoặc nhiều cấp subdomain ngoài dự kiến.

Endpoint identification algorithm HTTPS giúp JSSE áp dụng kiểm tra tương ứng. Nếu ứng dụng có quy tắc service identity riêng, hãy định nghĩa rõ loại SAN được chấp nhận và so sánh đúng định dạng, không chỉ tìm một đoạn text trong subject.

## 8. Phân biệt SNI với xác minh hostname

Server Name Indication (SNI) là extension trong ClientHello cho phép client thông báo hostname mà nó muốn kết nối. Một server có thể dùng SNI để chọn certificate hoặc virtual host phù hợp.

SNI không xác minh server. Nó chỉ gửi tên server mà client dự định truy cập.

| Cơ chế | Vai trò |
|---|---|
| SNI | Cho server biết hostname client yêu cầu |
| Endpoint identification | Client xác minh certificate phù hợp hostname |
| TrustManager | Xác minh certificate chain tới trust anchor |
| Application identity mapping | Ánh xạ peer đã xác thực sang principal nghiệp vụ |

Java 8 bổ sung API SNI trong javax.net.ssl, gồm SNIHostName và SSLParameters.setServerNames().

Ví dụ khi hostname là DNS name:

~~~java
import java.util.Collections;
import javax.net.ssl.SNIHostName;
import javax.net.ssl.SNIServerName;
import javax.net.ssl.SSLParameters;

SSLParameters parameters = engine.getSSLParameters();

parameters.setServerNames(
    Collections.<SNIServerName>singletonList(
        new SNIHostName(host)
    )
);

parameters.setEndpointIdentificationAlgorithm("HTTPS");
engine.setSSLParameters(parameters);
~~~

SNI host name dùng DNS name, không truyền địa chỉ IP literal vào SNIHostName. Nếu kết nối trực tiếp tới IP, cần kiểm tra IP SAN và xử lý SNI theo quy tắc giao thức/provider phù hợp.

## 9. Chọn TLS protocol còn được hỗ trợ

Chứng thư hợp lệ không làm cho một kết nối dùng protocol yếu trở nên an toàn. Ứng dụng cần giới hạn protocol theo chính sách hiện hành.

Mục tiêu triển khai thông thường:

- TLS 1.3 trên JDK hỗ trợ TLS 1.3, phổ biến từ JDK 11.
- TLS 1.2 khi cần tương thích với hệ thống chưa hỗ trợ TLS 1.3.
- Không bật SSLv3, TLS 1.0 hoặc TLS 1.1 cho kết nối mới.

Có thể chọn protocol từ tập runtime hỗ trợ:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

List<String> enabled = new ArrayList<String>();
List<String> supported = Arrays.asList(
    engine.getSupportedProtocols()
);

if (supported.contains("TLSv1.3")) {
    enabled.add("TLSv1.3");
}

if (supported.contains("TLSv1.2")) {
    enabled.add("TLSv1.2");
}

if (enabled.isEmpty()) {
    throw new IllegalStateException(
        "Runtime không hỗ trợ TLS protocol theo chính sách"
    );
}

engine.setEnabledProtocols(
    enabled.toArray(new String[enabled.size()])
);
~~~

Danh sách supported chỉ cho biết provider có khả năng hỗ trợ protocol; không có nghĩa mọi protocol đều nên được bật. Chọn từ allowlist chính sách và kiểm tra runtime thực tế.

Không hạ cấp xuống protocol cũ chỉ để làm cho handshake thành công với peer không đáp ứng mức bảo mật tối thiểu. Hãy cập nhật peer hoặc điều chỉnh chính sách tương thích có kiểm soát.

## 10. Cipher suite và algorithm constraints

Cipher suite quyết định bộ thuật toán dùng để trao đổi khóa, xác thực và bảo vệ dữ liệu. Ứng dụng nên dựa trên mặc định an toàn của JDK/provider còn được hỗ trợ và chính sách bảo mật của tổ chức.

Các nguyên tắc:

- Không bật cipher suite chỉ vì nó xuất hiện trong getSupportedCipherSuites().
- Không cho phép suite dùng thuật toán đã bị cấm hoặc không còn phù hợp.
- Không hard-code một danh sách cũ rồi dùng vô thời hạn.
- Xem xét riêng cipher suite TLS 1.2 và TLS 1.3 vì quy ước tên và cấu trúc khác nhau.
- Theo dõi security updates của JDK/provider và cập nhật policy.

SSLParameters cho phép cấu hình cipher suites và algorithm constraints. SSLParameters.setAlgorithmConstraints() có từ Java 7. Các security properties như jdk.tls.disabledAlgorithms được JDK sử dụng để loại trừ protocol, cipher hoặc thuật toán không còn được phép theo cấu hình.

Không tắt algorithm constraints chỉ để kết nối được với một server cũ. Nếu cần ngoại lệ, phải có đánh giá rủi ro, phạm vi hẹp, thời hạn và kế hoạch loại bỏ.

## 11. Xác minh peer certificate sau khi handshake hoàn tất

Sau khi handshake thành công, có thể lấy thông tin peer từ SSLSession:

~~~java
import java.security.Principal;
import java.security.cert.Certificate;
import java.security.cert.X509Certificate;
import javax.net.ssl.SSLPeerUnverifiedException;
import javax.net.ssl.SSLSession;

SSLSession session = engine.getSession();

try {
    Certificate[] peerCertificates = session.getPeerCertificates();
    Principal peerPrincipal = session.getPeerPrincipal();

    X509Certificate leaf =
        (X509Certificate) peerCertificates[0];

    System.out.println("Peer principal: " + peerPrincipal);
    System.out.println("Leaf subject: " + leaf.getSubjectX500Principal());
    System.out.println("Issuer: " + leaf.getIssuerX500Principal());
    System.out.println("Serial: " + leaf.getSerialNumber());
} catch (SSLPeerUnverifiedException e) {
    throw new IllegalStateException(
        "Peer chưa được xác thực",
        e
    );
}
~~~

Chỉ thực hiện bước đọc thông tin peer sau khi engine đã hoàn tất handshake thành công. getSession() có thể trả về session placeholder trước khi handshake hoàn tất; việc lấy được một SSLSession object không chứng minh peer đã được xác thực.

getPeerCertificates() trả certificate chain do peer trình bày và có thể ném SSLPeerUnverifiedException nếu peer chưa được xác thực. Certificate chain này không phải danh sách trust anchors. TrustManager đã thực hiện xác minh chain trong handshake; không thay thế bước đó bằng việc chỉ in subject hoặc so sánh issuer.

Nếu endpoint identification được bật, hostname check được thực hiện trong quy trình handshake. Đừng đợi tới sau handshake rồi mới quyết định chấp nhận hostname sai.

## 12. Handshake hoàn tất khi nào trong SSLEngine?

SSLEngine có mô hình handshake không chặn. Ứng dụng trao đổi TLS records qua wrap() và unwrap(), đồng thời xử lý trạng thái handshake.

Các trạng thái thường gặp:

| Handshake status | Ý nghĩa |
|---|---|
| NEED_WRAP | Cần tạo TLS bytes để gửi ra network |
| NEED_UNWRAP | Cần nhận và xử lý TLS bytes từ network |
| NEED_TASK | Cần chạy delegated task của provider |
| FINISHED | Handshake vừa hoàn tất trong kết quả wrap/unwrap |
| NOT_HANDSHAKING | Hiện không có handshake đang diễn ra |

Khi nhận NEED_TASK, ứng dụng phải lấy và chạy các delegated task:

~~~java
Runnable task;

while ((task = engine.getDelegatedTask()) != null) {
    task.run();
}
~~~

Trong ứng dụng có event loop, không nên chạy tác vụ tốn thời gian trực tiếp trên thread I/O nếu điều đó làm nghẽn các kết nối khác. Có thể đưa delegated task sang executor phù hợp và chỉ tiếp tục state machine khi các task cần thiết hoàn tất.

FINISHED thường xuất hiện trong SSLEngineResult của thao tác wrap/unwrap vừa hoàn thành handshake. Ứng dụng phải quản lý state machine đầy đủ và chỉ bắt đầu xử lý dữ liệu ứng dụng khi handshake thành công. Không dùng việc buffer có dữ liệu hoặc getSession() trả object làm dấu hiệu handshake đã xác thực.

## 13. Xác minh certificate path và endpoint là hai kiểm tra độc lập

TrustManager xác minh certificate chain dựa trên trust anchors, nhưng việc certificate có đúng hostname hay không phụ thuộc endpoint identification.

Với client HTTPS, cấu hình trước handshake:

~~~java
SSLParameters parameters = engine.getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
engine.setSSLParameters(parameters);
~~~

Không bỏ endpoint identification chỉ vì truststore chứa CA công cộng. Một CA có thể cấp nhiều certificate cho nhiều hostname khác nhau.

Không tự thay thế kiểm tra hostname bằng các đoạn như:

~~~java
boolean trusted = leaf.getIssuerX500Principal()
    .getName()
    .contains("Example CA");
~~~

Issuer name là dữ liệu định danh, không chứng minh certificate chain hợp lệ hoặc hostname khớp. Hãy để TrustManager/PKIX thực hiện path validation và endpoint identification thực hiện kiểm tra endpoint.

## 14. Mutual TLS: xác minh chứng thư client ở phía server

Trong mutual TLS (mTLS), cả server và client đều trình bày certificate để xác thực lẫn nhau.

Server phải có identity keystore chứa private key và certificate chain của server. Đồng thời server cần truststore chứa CA được phép cấp certificate cho client.

Cấu hình server engine:

~~~java
SSLEngine serverEngine = serverSslContext.createSSLEngine();

serverEngine.setUseClientMode(false);
serverEngine.setNeedClientAuth(true);

serverEngine.beginHandshake();
~~~

setNeedClientAuth(true) yêu cầu client phải cung cấp certificate được chấp nhận. Nếu client không có certificate hoặc chain không được tin cậy, handshake thất bại.

setWantClientAuth(true) chỉ yêu cầu certificate theo chế độ tùy chọn; server có thể tiếp tục nếu client không gửi certificate. Chỉ dùng chế độ này khi ứng dụng có chính sách rõ ràng cho client không có certificate.

Cấu hình client engine cần có identity key manager nếu server yêu cầu mTLS. Client cũng cần TrustManager để xác minh server certificate như một kết nối TLS bình thường.

## 15. Xác minh client certificate không đồng nghĩa cấp quyền

Sau mTLS handshake, server có thể lấy principal của client:

~~~java
SSLSession session = serverEngine.getSession();

Principal clientPrincipal = session.getPeerPrincipal();
System.out.println("Authenticated client: " + clientPrincipal);
~~~

Đây là danh tính được TLS provider xác thực theo trust policy. Ứng dụng vẫn cần ánh xạ principal hoặc SAN sang danh tính nghiệp vụ:

- Service account.
- Workload identity.
- Tenant.
- Thiết bị hoặc agent.
- Người dùng hoặc tổ chức.

Sau khi ánh xạ, áp dụng authorization policy riêng. Ví dụ certificate thuộc service billing-worker không có nghĩa service đó được phép gọi mọi API quản trị.

Không chỉ dựa vào một chuỗi subject DN nếu có thể dùng SAN URI hoặc một định danh được cấp phát theo policy. Subject DN có thể có cách biểu diễn khác nhau và không nên được parse bằng substring tùy tiện.

Nếu client certificate được cấp từ một CA dùng chung cho nhiều loại workload, cần kiểm tra SAN, EKU, policy OID hoặc thuộc tính identity bổ sung theo quy ước của hệ thống.

## 16. Kiểm tra thuộc tính certificate theo mục đích sử dụng

Certificate có nhiều extension để giới hạn cách sử dụng:

| Thuộc tính | Ý nghĩa |
|---|---|
| Subject Alternative Name | Danh tính DNS, IP, URI hoặc loại tên khác |
| Key Usage | Các mục đích sử dụng khóa được phép |
| Extended Key Usage | Vai trò như serverAuth hoặc clientAuth |
| Basic Constraints | Chứng thư có được phép làm CA không |
| Validity | Khoảng thời gian chứng thư có hiệu lực |
| Certificate Policies | Policy OID liên quan tới cách cấp phát |
| Authority Information Access | Thông tin phục vụ issuer/OCSP theo profile |

TrustManager/PKIX kiểm tra các điều kiện path và mục đích sử dụng theo ngữ cảnh. Ứng dụng có thể bổ sung policy nghiệp vụ, nhưng không nên tự viết lại toàn bộ PKIX validation bằng các phép so sánh thủ công.

Ví dụ, certificate dùng cho server authentication thường cần EKU phù hợp serverAuth; certificate client authentication cần mục đích clientAuth theo policy. Không chấp nhận certificate CA làm leaf identity cho service chỉ vì chữ ký chain hợp lệ.

Nếu ứng dụng có profile certificate riêng, hãy tài liệu hóa SAN, EKU, key usage, issuer, policy OID và quy trình cấp/thu hồi.

## 17. Thời hạn, thu hồi và trạng thái chứng thư

Certificate có thời hạn notBefore và notAfter. Certificate đã hết hạn hoặc chưa tới ngày hiệu lực phải bị từ chối theo validation policy.

Thu hồi certificate là vấn đề riêng với thời hạn. Một certificate còn hạn vẫn có thể đã bị thu hồi do private key bị lộ, thiết bị bị mất hoặc danh tính không còn hợp lệ.

Các cơ chế thường gặp:

- CRL (Certificate Revocation List).
- OCSP (Online Certificate Status Protocol).
- OCSP stapling trong các mô hình TLS phù hợp.
- PKIX revocation checking theo cấu hình provider.

Không mặc định rằng mọi TrustManager đều kiểm tra revocation theo cùng một cách hoặc luôn truy vấn OCSP/CRL. Hành vi phụ thuộc JDK, provider và cấu hình. Cần quyết định rõ fail-open hay fail-closed khi không truy cập được responder, đồng thời cân nhắc availability và latency.

Java 8 bổ sung PKIXRevocationChecker để cấu hình revocation checking cho PKIX. Khi cần policy revocation nghiêm ngặt, hãy cấu hình bằng API/provider phù hợp, kiểm thử đường đi mạng tới responder và xác minh kết quả trong runtime thực tế.

Không tự gọi một URL OCSP bất kỳ dựa trên dữ liệu certificate rồi coi response chưa được xác minh là đáng tin.

## 18. Certificate pinning: chỉ dùng khi có lý do rõ ràng

Certificate pinning giới hạn peer vào một public key hoặc certificate đã biết trước, ngoài kiểm tra chain và endpoint thông thường. Nó có thể giảm phụ thuộc vào toàn bộ CA ecosystem trong một số threat model, nhưng tạo gánh nặng vận hành.

Rủi ro khi pinning:

- Certificate hoặc key được luân chuyển nhưng client chưa cập nhật pin.
- Pin hết hạn hoặc bị xóa nhầm khiến dịch vụ mất kết nối.
- Không có backup pin làm quá trình thay khóa trở nên gián đoạn.
- Pin leaf certificate khiến mỗi lần cấp lại certificate đều cần cập nhật client.
- Custom TrustManager bỏ qua path validation hoặc hostname verification khi pin khớp.

Nếu thực sự cần pinning, thường cân nhắc pin public key/SPKI, có ít nhất một backup pin, quy trình rotation và kênh cập nhật đáng tin cậy. Pinning phải bổ sung cho xác minh chain và hostname; không dùng nó làm lý do chấp nhận mọi certificate khác.

Không triển khai pinning chỉ vì muốn tăng bảo mật mà chưa có kế hoạch rotation và recovery.

## 19. SNI, ALPN và tham số TLS ở các Java release mới hơn

SNI và ALPN giải quyết các vấn đề khác nhau:

- SNI cho server biết hostname client muốn truy cập để chọn certificate/virtual host.
- ALPN thương lượng protocol ở tầng ứng dụng, ví dụ HTTP/2 hoặc HTTP/1.1.

ALPN API cho SSLEngine có từ Java 9. Ví dụ:

~~~java
SSLParameters parameters = engine.getSSLParameters();

parameters.setApplicationProtocols(
    new String[] { "h2", "http/1.1" }
);

engine.setSSLParameters(parameters);
~~~

Sau handshake, có thể đọc protocol đã thương lượng:

~~~java
String applicationProtocol = engine.getApplicationProtocol();

if (applicationProtocol == null
        || applicationProtocol.length() == 0) {
    throw new IllegalStateException(
        "Không thương lượng được application protocol"
    );
}
~~~

Chỉ dùng các method ALPN trên runtime Java 9+. Nếu ứng dụng phụ thuộc HTTP/2, cần xác minh ALPN đã thương lượng đúng trước khi chuyển dữ liệu ứng dụng theo protocol đó.

ALPN không xác minh certificate và cũng không thay thế endpoint identification. Một kết nối có thể thương lượng h2 nhưng vẫn phải xác minh chain và hostname.

## 20. Không tự viết TrustManager kiểu trust-all

Một anti-pattern nguy hiểm là tạo TrustManager không làm gì trong các phương thức xác minh:

~~~java
TrustManager[] trustAll = new TrustManager[] {
    new X509TrustManager() {
        public X509Certificate[] getAcceptedIssuers() {
            return new X509Certificate[0];
        }

        public void checkClientTrusted(
                X509Certificate[] chain,
                String authType) {
            // Không xác minh
        }

        public void checkServerTrusted(
                X509Certificate[] chain,
                String authType) {
            // Không xác minh
        }
    }
};
~~~

Cấu hình này chấp nhận certificate mà không xác minh chain. Nếu kết hợp với việc tắt hostname verification, client dễ bị man-in-the-middle.

Không dùng trust-all trong production, test integration hay một profile được đóng gói vào ứng dụng phát hành. Nếu cần test certificate tự ký, tạo CA test riêng, nạp trust anchor test vào truststore của test client và vẫn bật hostname verification.

Nếu cần custom trust policy, ưu tiên bọc TrustManager chuẩn và bổ sung kiểm tra có mục tiêu. Với SSLEngine, X509ExtendedTrustManager từ Java 7 cung cấp các overload nhận SSLEngine context; điều này hữu ích khi custom logic cần biết kết nối đang dùng engine nào.

## 21. Xử lý lỗi xác minh và handshake

Các lỗi có thể xuất hiện ở nhiều thời điểm:

| Lỗi | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| SSLHandshakeException | Handshake hoặc certificate validation thất bại | Xem cause và policy TLS |
| CertificateException | Chain, validity, usage hoặc trust anchor không hợp lệ | Kiểm tra chain/truststore |
| SSLPeerUnverifiedException | Peer chưa được xác thực hoặc không có peer principal | Không dùng session như authenticated |
| SSLException | Protocol, record, handshake hoặc engine state lỗi | Kiểm tra state machine và protocol |
| Hostname mismatch | SAN không khớp endpoint | Kiểm tra hostname/SAN/SNI |
| No trusted certificate | Không xây được path tới trust anchor | Kiểm tra CA/intermediate và truststore |
| No appropriate certificate | KeyManager không tìm được identity phù hợp | Kiểm tra keystore, alias, key usage/EKU |

Không log private key, password, session secret hoặc toàn bộ dữ liệu nhạy cảm trong TLS records. Có thể log peer principal, issuer, serial, protocol, cipher suite, application protocol và mã lỗi theo chính sách dữ liệu.

Khi handshake thất bại, đóng engine và giải phóng channel/buffer theo vòng đời kết nối. Không tiếp tục gửi dữ liệu ứng dụng qua engine ở trạng thái handshake lỗi.

## 22. Theo dõi session và thông tin kết nối sau xác thực

Sau khi handshake thành công, SSLSession cung cấp thông tin về kết nối:

~~~java
SSLSession session = engine.getSession();

System.out.println("Protocol: " + session.getProtocol());
System.out.println("Cipher suite: " + session.getCipherSuite());
System.out.println("Peer: " + session.getPeerPrincipal());
System.out.println("Session valid: " + session.isValid());
~~~

Các thông tin này hữu ích cho audit và chẩn đoán. Tuy nhiên:

- session.isValid() nói về trạng thái session, không thay thế certificate validation.
- getProtocol() và getCipherSuite() cho biết kết quả thương lượng, không tự chứng minh cấu hình đó đạt policy.
- Peer principal phải được đọc sau khi handshake hoàn tất.
- Session resumption có thể thay đổi lượng dữ liệu certificate được trao đổi trong handshake; vẫn phải dựa vào semantics và policy của TLS provider.

Nên kiểm tra protocol/cipher đã thương lượng nằm trong allowlist của ứng dụng. Nếu kết nối thương lượng mức thấp hơn policy, đóng kết nối và ghi nhận lỗi cấu hình/compatibility.

## 23. Rotation và vận hành certificate

Certificate và key có vòng đời vận hành. Ứng dụng cần có quy trình:

1. Theo dõi ngày hết hạn của leaf và intermediate certificate.
2. Cấp certificate mới trước khi certificate cũ hết hạn.
3. Triển khai chain mới và xác minh trên môi trường staging.
4. Khi thay CA, hỗ trợ giai đoạn overlap với trust anchors cũ và mới theo kế hoạch.
5. Cập nhật truststore theo quy trình kiểm soát.
6. Thu hồi certificate/key bị lộ hoặc không còn được phép.
7. Theo dõi tỷ lệ handshake thất bại và lỗi trust/hostname sau rotation.

Không thay truststore bằng một bản chỉ chứa CA mới trước khi toàn bộ peer đã chuyển đổi nếu hệ thống cần giai đoạn tương thích. Cũng không giữ CA cũ vô thời hạn sau khi migration hoàn tất.

Private key cần được bảo vệ bằng quyền truy cập tối thiểu, secret manager hoặc HSM phù hợp. Không đưa private key vào source control, container image công khai hoặc log.

Nếu ứng dụng cache SSLContext/engine, cần hiểu phạm vi ảnh hưởng khi certificate hoặc truststore được cập nhật. SSLEngine là đối tượng theo kết nối; không dùng một engine đồng thời cho nhiều kết nối.

## 24. Ví dụ tổng hợp: cấu hình client xác minh server

Ví dụ dưới đây dùng truststore riêng, chỉ bật TLS 1.2/1.3 nếu runtime hỗ trợ và bật hostname verification trước handshake. Phần wrap/unwrap và I/O channel được lược bỏ vì phụ thuộc kiến trúc mạng của ứng dụng.

~~~java
import java.io.FileInputStream;
import java.io.InputStream;
import java.security.KeyStore;
import java.security.Principal;
import java.security.cert.Certificate;
import java.security.cert.X509Certificate;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLEngine;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSession;
import javax.net.ssl.TrustManagerFactory;

public final class VerifiedTlsClient {

    public static SSLEngine createEngine(
            String host,
            int port,
            String trustStorePath,
            char[] trustStorePassword) throws Exception {

        KeyStore trustStore = KeyStore.getInstance(
            KeyStore.getDefaultType()
        );

        InputStream input = new FileInputStream(trustStorePath);

        try {
            trustStore.load(input, trustStorePassword);
        } finally {
            input.close();
        }

        TrustManagerFactory tmf =
            TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm()
            );

        tmf.init(trustStore);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, tmf.getTrustManagers(), null);

        SSLEngine engine = context.createSSLEngine(host, port);
        engine.setUseClientMode(true);

        List<String> enabled = new ArrayList<String>();
        List<String> supported = Arrays.asList(
            engine.getSupportedProtocols()
        );

        if (supported.contains("TLSv1.3")) {
            enabled.add("TLSv1.3");
        }

        if (supported.contains("TLSv1.2")) {
            enabled.add("TLSv1.2");
        }

        if (enabled.isEmpty()) {
            throw new IllegalStateException(
                "Không có TLS protocol được policy cho phép"
            );
        }

        engine.setEnabledProtocols(
            enabled.toArray(new String[enabled.size()])
        );

        SSLParameters parameters = engine.getSSLParameters();
        parameters.setEndpointIdentificationAlgorithm("HTTPS");
        engine.setSSLParameters(parameters);

        return engine;
    }

    public static void verifyAfterHandshake(
            SSLEngine engine,
            boolean handshakeCompleted) throws Exception {

        if (!handshakeCompleted) {
            throw new IllegalStateException(
                "Chỉ xác minh peer sau khi handshake hoàn tất"
            );
        }

        SSLSession session = engine.getSession();

        Certificate[] peerCertificates = session.getPeerCertificates();
        Principal peerPrincipal = session.getPeerPrincipal();

        X509Certificate leaf =
            (X509Certificate) peerCertificates[0];

        System.out.println("Peer: " + peerPrincipal);
        System.out.println("Subject: " + leaf.getSubjectX500Principal());
        System.out.println("Issuer: " + leaf.getIssuerX500Principal());
        System.out.println("Protocol: " + session.getProtocol());
        System.out.println("Cipher: " + session.getCipherSuite());
    }
}
~~~

Cờ handshakeCompleted phải do state machine SSLEngine của ứng dụng đặt khi nhận kết quả handshake FINISHED từ wrap/unwrap, không được suy ra chỉ từ getHandshakeStatus() == NOT_HANDSHAKING vì trạng thái đó cũng xuất hiện trước khi bắt đầu handshake.

Ví dụ chỉ minh họa phần cấu hình và đọc thông tin peer. TrustManager thực hiện chain validation trong handshake; endpoint identification được bật bằng HTTPS algorithm. Với hostname DNS, có thể bổ sung SNI bằng API Java 8. Nếu dùng private CA, truststore phải chứa CA đã được xác minh độc lập.

## 25. Kiểm thử danh tính và TLS policy

Không chỉ kiểm thử handshake thành công. Cần có ca kiểm thử chứng minh kết nối bị từ chối khi identity hoặc policy không hợp lệ.

| Trường hợp | Kỳ vọng |
|---|---|
| Chain tới CA được tin cậy, SAN khớp hostname | Handshake thành công |
| Chain hợp lệ nhưng SAN thuộc hostname khác | Handshake thất bại |
| Chain tự ký không nằm trong truststore | Bị từ chối |
| Certificate hết hạn | Bị từ chối |
| Certificate chưa tới thời điểm hiệu lực | Bị từ chối |
| Intermediate bị thiếu và không thể xây path | Bị từ chối |
| EKU/key usage không phù hợp policy | Bị từ chối |
| Server yêu cầu mTLS nhưng client không có cert | Handshake thất bại |
| Client cert chain không được server tin cậy | Handshake thất bại |
| Client cert hợp lệ nhưng SAN không được map vào service account | TLS có thể thành công; authorization phải từ chối |
| Peer chỉ hỗ trợ protocol ngoài allowlist | Không thương lượng được kết nối hợp lệ |
| Certificate bị thu hồi và revocation policy bật | Bị từ chối theo cấu hình |
| SNI chọn virtual host khác | Endpoint identification vẫn phải phát hiện hostname mismatch |
| ALPN không có protocol được ứng dụng hỗ trợ | Không chuyển dữ liệu ứng dụng theo protocol không hợp lệ |

Dùng test CA và certificate riêng trong môi trường kiểm thử. Không dùng certificate production hoặc private key production để thử nghiệm lỗi.

Kiểm thử cả certificate rotation, overlap trust anchors và sự cố OCSP/CRL nếu hệ thống bật revocation checking. Xác minh log không tiết lộ bí mật và có đủ thông tin để chẩn đoán handshake failure.

## 26. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ tin certificate chain | Kết nối nhầm hostname vẫn có thể được chấp nhận | Bật endpoint identification |
| Nghĩ createSSLEngine(host, port) tự verify hostname | Hostname có thể chưa được kiểm tra | Đặt endpoint identification algorithm |
| Nhầm SNI với hostname verification | Server nhận được hostname nhưng client không xác minh certificate | Dùng SNI và endpoint identification đúng vai trò |
| Tự so sánh subject/issuer bằng substring | Bỏ qua PKIX và quy tắc SAN | Dùng TrustManager và hostname verification chuẩn |
| Trust-all TrustManager | Chấp nhận certificate giả mạo | Dùng truststore và TrustManager chuẩn |
| Chỉ kiểm tra CN | Bỏ qua SAN và quy tắc hiện đại | Xác minh DNS/IP SAN |
| Dùng truststore như identity keystore | Lẫn trust anchors với private key local | Tách identity store và truststore |
| Bật client auth tùy chọn khi cần bắt buộc | Client không có certificate vẫn có thể tiếp tục | Dùng needClientAuth theo policy |
| Certificate hợp lệ được coi là có mọi quyền | Peer vượt quyền nghiệp vụ | Map identity và authorization riêng |
| Không đọc peer certificate sau handshake | Thiếu audit identity | Lấy peer principal/cert sau handshake |
| Lấy session trước handshake làm bằng chứng | Dùng placeholder session | Chờ handshake-completed state |
| Bỏ qua delegated task | Handshake có thể không tiến triển hoặc thiếu bước xử lý | Chạy NEED_TASK theo state machine |
| Bật TLS protocol cũ để tương thích | Hạ mức bảo mật | Chỉ allow TLS 1.2/1.3 theo runtime |
| Hard-code cipher list cũ | Dùng suite yếu hoặc không tương thích | Theo provider defaults và policy cập nhật |
| Không có certificate rotation plan | Kết nối gián đoạn khi cert hết hạn | Rotation và overlap có kiểm soát |
| Giả định revocation luôn tự bật | Certificate bị thu hồi có thể vẫn được chấp nhận | Cấu hình và kiểm thử CRL/OCSP policy |
| Pinning không có backup pin | Rotation làm toàn bộ client mất kết nối | Có backup pin và recovery process |

## 27. Bài tập tự kiểm tra

### Bài 1 — Trust chain

TrustManager xác minh điều gì trong certificate path?

**Đáp án:** Xác minh chain có thể xây tới trust anchor và đáp ứng các điều kiện PKIX như chữ ký, validity, constraints, usage và algorithm policy.

### Bài 2 — Hostname

Vì sao một certificate chain hợp lệ vẫn có thể không phù hợp endpoint?

**Đáp án:** CA có thể cấp certificate cho nhiều hostname. Client phải kiểm tra SAN của certificate khớp hostname đang kết nối.

### Bài 3 — SSLEngine client

Cần cấu hình API nào trước handshake để JSSE kiểm tra hostname theo HTTPS?

**Đáp án:** Lấy SSLParameters, gọi setEndpointIdentificationAlgorithm("HTTPS"), rồi engine.setSSLParameters() trước beginHandshake().

### Bài 4 — SNI

SNI có thay thế hostname verification không?

**Đáp án:** Không. SNI báo hostname client muốn truy cập cho server; endpoint identification xác minh certificate server đại diện cho hostname đó.

### Bài 5 — mTLS

setNeedClientAuth(true) có ý nghĩa gì ở server engine?

**Đáp án:** Yêu cầu client phải trình bày certificate được server chấp nhận trong handshake.

### Bài 6 — Authentication và authorization

Client certificate được xác thực thành công có đồng nghĩa client được phép gọi mọi API không?

**Đáp án:** Không. Ứng dụng phải map peer identity sang principal và áp dụng authorization policy riêng.

### Bài 7 — TLS protocol

Với kết nối mới, nên ưu tiên protocol nào trong runtime hiện đại?

**Đáp án:** TLS 1.3 khi runtime hỗ trợ và TLS 1.2 khi cần tương thích; không bật SSLv3 hoặc TLS 1.0/1.1.

### Bài 8 — Peer certificate

Khi nào nên gọi SSLSession.getPeerCertificates()?

**Đáp án:** Sau khi handshake hoàn tất thành công. Việc lấy certificate chain không thay thế TrustManager hoặc endpoint identification.

## 28. Ghi nhớ khi áp dụng trong Java hiện đại

**Xác minh danh tính TLS gồm trust chain, endpoint identity và identity policy của ứng dụng.** TrustManager/PKIX xác minh certificate path tới trust anchor; endpoint identification xác minh SAN khớp hostname; ứng dụng ánh xạ peer principal hoặc SAN sang service identity rồi mới cấp quyền.

Với SSLEngine client, đặt setEndpointIdentificationAlgorithm("HTTPS") trước beginHandshake() cho kết nối HTTPS. SNI giúp server chọn certificate phù hợp nhưng không xác minh server. Với mTLS, server dùng setNeedClientAuth(true) và truststore riêng để xác minh client certificate; authorization vẫn là bước độc lập.

Dùng TLS 1.3/1.2 theo runtime và policy, dựa trên cipher/algorithm defaults an toàn, quản lý revocation và certificate rotation. Chỉ đọc peer certificate sau handshake thành công, xử lý delegated tasks đúng state machine và không dùng trust-all TrustManager. SSLEngine có từ Java 5 và vẫn phù hợp cho ứng dụng Java hiện đại; các API endpoint identification, SNI và ALPN được bổ sung ở các release sau cần được ghi rõ khi triển khai.
