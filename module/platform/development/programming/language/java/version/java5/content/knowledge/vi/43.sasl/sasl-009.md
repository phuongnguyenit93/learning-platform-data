# Phối hợp bảo vệ đường truyền và bảo vệ thông tin bí mật

## 1. TLS và SASL bảo vệ hai lớp khác nhau

Trong ứng dụng Java giao tiếp qua mạng, xác thực danh tính và bảo vệ dữ liệu truyền đi là hai yêu cầu liên quan nhưng không đồng nhất. TLS bảo vệ kênh truyền bằng mã hóa và kiểm tra tính toàn vẹn, đồng thời có thể xác thực máy chủ hoặc cả hai phía bằng chứng thư. SASL cung cấp khung thương lượng cơ chế xác thực và, tùy cơ chế, có thể tạo thêm lớp bảo vệ thông điệp.

Java đưa API SASL vào từ Java 5 trong package `javax.security.sasl`. API này vẫn có mặt trong Java hiện đại. Tuy nhiên, API chuẩn chỉ cung cấp khung tích hợp; cơ chế SASL cụ thể phụ thuộc provider, thư viện và giao thức ứng dụng.

Khi triển khai mới, cần phối hợp các lớp theo mục tiêu:

- Dùng TLS hiện đại để bảo vệ đường truyền, xác minh chứng thư và hostname theo vai trò.
- Dùng SASL để xác thực danh tính người dùng/dịch vụ và thương lượng quyền truy cập.
- Chỉ dùng SASL security layer khi giao thức hoặc kiến trúc cần integrity/confidentiality ở lớp SASL.
- Quản lý password, token, keytab và chứng thư qua nguồn bí mật được kiểm soát.
- Chọn mechanism hiện hành, có hỗ trợ từ cả client lẫn server; không suy đoán mechanism có sẵn chỉ vì JDK có API SASL.

Java 5 là mốc xuất hiện của API, không phải khuyến nghị chạy một runtime Java 5 cũ trong production. Các ví dụ lõi dùng cú pháp Java 5; phần cấu hình TLS hiện đại và mechanism bổ sung được ghi rõ phụ thuộc JDK/provider.

## 2. Phân biệt vai trò TLS và SASL

| Khả năng | TLS | SASL |
| --- | --- | --- |
| Mã hóa dữ liệu trên đường truyền | Có, qua record protocol | Chỉ khi mechanism thương lượng QOP có confidentiality |
| Bảo vệ tính toàn vẹn | Có, qua TLS record | Có thể có với QOP auth-int/auth-conf |
| Xác thực máy chủ | Qua certificate path và hostname verification | Tùy mechanism và thuộc tính server authentication |
| Xác thực người dùng/dịch vụ | Có thể qua client certificate | Là mục tiêu chính của SASL |
| Authorization ID | Không định nghĩa trực tiếp mô hình SASL authorization ID | Có thể phân biệt authentication identity và authorization identity |
| Bảo vệ sau proxy kết thúc TLS | Không tự kéo dài qua proxy TLS terminator | SASL security layer có thể bảo vệ tiếp giữa hai SASL endpoint nếu kiến trúc và mechanism hỗ trợ |

TLS trả lời câu hỏi: dữ liệu đang đi qua một kênh được mã hóa và peer TLS có được xác minh theo chính sách không? SASL trả lời câu hỏi: peer hoặc người dùng đang chứng minh danh tính bằng mechanism nào, và danh tính đó được phép hoạt động dưới authorization identity nào?

Không dùng thành công của một lớp để suy ra lớp còn lại đã hoàn thành. TLS handshake thành công không tự xác thực tài khoản ứng dụng. SASL authentication thành công cũng không tự mã hóa mọi byte ứng dụng.

## 3. Kiến trúc khuyến nghị: thiết lập TLS trước, chạy SASL bên trong TLS

Với giao thức ứng dụng hỗ trợ TLS, thứ tự phổ biến là:

1. Mở kết nối TCP.
2. Hoàn tất TLS handshake và xác minh certificate/hostname.
3. Chỉ sau khi TLS sẵn sàng mới bắt đầu SASL exchange.
4. Xác thực mechanism, kiểm tra server authentication và authorization.
5. Thương lượng QOP; xác định có SASL security layer hay không.
6. Trao đổi application data qua các lớp đã thống nhất.

~~~mermaid
flowchart TD
    A[TCP connection] --> B[TLS handshake]
    B --> C{Certificate and hostname valid?}
    C -->|No| X[Abort connection]
    C -->|Yes| D[SASL mechanism exchange]
    D --> E{SASL authentication complete?}
    E -->|No| X
    E -->|Yes| F[Check authorization identity]
    F --> G{Negotiated QOP}
    G -->|auth| H[Application data over TLS]
    G -->|auth-int or auth-conf| I[SASL security layer]
    I --> J[TLS transport]
    H --> J
    J --> K[Peer]
~~~

Sơ đồ mô tả một kết nối trong đó SASL message và application data đều đi qua TLS. Nếu giao thức dùng STARTTLS, phải hoàn tất nâng cấp TLS trước khi gửi thông tin xác thực SASL. Không gửi password, token hoặc SASL initial response trước khi TLS được xác minh.

## 4. TLS bảo vệ điều gì?

TLS hiện đại cung cấp:

- Confidentiality: bên thứ ba trên đường truyền không đọc được nội dung.
- Integrity: thay đổi dữ liệu trong quá trình truyền bị phát hiện.
- Server authentication: client kiểm tra chứng thư máy chủ và hostname.
- Mutual authentication tùy chọn: server yêu cầu chứng thư client khi mô hình triển khai cần.

TLS không tự quyết định người dùng được phép truy cập tenant, topic, mailbox hoặc API nào. Sau khi xác thực ở TLS hoặc SASL, ứng dụng vẫn cần authorization theo principal, role, scope và resource.

Với triển khai mới, dùng JDK còn được hỗ trợ, bật TLS 1.2/1.3 theo chính sách tương thích, dùng trust store được quản lý và giữ các thuật toán yếu trong danh sách disabled của runtime. TLS 1.3 cần runtime hiện đại; không giả định nó có trên Java 5 chỉ vì module học API xuất hiện từ phiên bản đó.

Ví dụ cấu hình client HTTPS trên JDK 7 trở lên, đặt endpoint identification trước khi bắt đầu handshake:

~~~java
SSLSocket socket = (SSLSocket)
        SSLSocketFactory.getDefault().createSocket(host, port);

socket.setUseClientMode(true);

SSLParameters parameters = socket.getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
socket.setSSLParameters(parameters);

socket.startHandshake();
~~~

Đoạn mã dùng API endpoint identification của JDK 7+ và minh họa giao thức HTTPS. Với giao thức khác, dùng quy tắc xác minh hostname phù hợp giao thức đó. Không tắt hostname verification để khắc phục lỗi chứng thư; nếu ứng dụng dùng STARTTLS, thực hiện cấu hình tương đương trên socket sau khi nâng cấp và trước khi gửi SASL credential.

## 5. SASL authentication không mặc định mã hóa application data

SASL là framework thương lượng authentication mechanism. Một số mechanism chỉ xác thực; một số có thể cung cấp thêm integrity hoặc confidentiality qua SASL security layer.

Sau khi authentication hoàn tất, cần đọc QOP đã thương lượng bằng `getNegotiatedProperty(Sasl.QOP)`. Không đoán QOP từ tên mechanism hoặc cấu hình mong muốn.

Nếu QOP là `auth`, SASL đã xác thực nhưng không tạo lớp wrap/unwrap bảo vệ thông điệp. Khi đó, TLS phải đảm nhiệm mã hóa và integrity cho dữ liệu trên đường truyền.

Nếu QOP là `auth-int`, SASL security layer cung cấp integrity. Nếu QOP là `auth-conf`, lớp SASL cung cấp integrity và confidentiality. Các mức này chỉ dùng được khi mechanism/provider hỗ trợ và hai phía thương lượng thành công.

## 6. Ba mức QOP của SASL

Thuộc tính `Sasl.QOP` mô tả quality of protection mà client/server chấp nhận:

| Giá trị | Ý nghĩa | Cách phối hợp |
| --- | --- | --- |
| `auth` | Chỉ xác thực; không có SASL message security layer | Thường phù hợp khi TLS đã bảo vệ toàn bộ kênh |
| `auth-int` | Authentication và message integrity | Dùng khi cần lớp integrity ở SASL endpoint |
| `auth-conf` | Authentication, integrity và confidentiality | Dùng khi cơ chế hỗ trợ và cần bảo vệ thông điệp tại SASL layer |

Khi cần SASL security layer, cả hai phía phải cấu hình QOP tương thích. Ví dụ, client và server có thể chấp nhận danh sách `auth-conf,auth-int,auth` theo thứ tự chính sách của ứng dụng. Kết quả thực tế vẫn do mechanism/provider và quá trình thương lượng quyết định.

Không yêu cầu `auth-conf` một cách mù quáng nếu mechanism không hỗ trợ. Hãy kiểm tra negotiated QOP sau khi authentication hoàn tất và từ chối kết nối nếu kết quả thấp hơn yêu cầu bảo mật.

## 7. Chọn mechanism SASL còn phù hợp

Tên mechanism được gửi trong giao thức phải được hỗ trợ ở cả hai phía. Với hệ thống hiện đại, có thể xem xét các nhóm sau tùy hạ tầng:

| Mechanism | Trường hợp sử dụng | Lưu ý bảo mật |
| --- | --- | --- |
| `SCRAM-SHA-256` | Xác thực password theo challenge-response | Không gửi password trực tiếp; dùng TLS cho confidentiality |
| `SCRAM-SHA-256-PLUS` | SCRAM có channel binding | Chỉ chọn khi client, server và provider hỗ trợ đúng channel binding |
| `GSSAPI` | Tích hợp Kerberos/SSO trong môi trường doanh nghiệp | Quản lý principal, ticket, keytab và service name chặt chẽ |
| `OAUTHBEARER` | Xác thực bằng OAuth 2.0 bearer token trong giao thức hỗ trợ | Bắt buộc bảo vệ token bằng TLS; kiểm tra audience, scope, expiry |
| `EXTERNAL` | Dùng danh tính đã xác thực bởi lớp ngoài, thường là TLS client certificate | Chỉ dùng khi TLS peer authentication và ánh xạ danh tính được cấu hình đúng |

Đây là các lựa chọn theo ngữ cảnh, không phải danh sách provider nào cũng triển khai sẵn. SCRAM, OAUTHBEARER hoặc biến thể channel-binding có thể cần provider SASL bổ sung. GSSAPI cần cấu hình Kerberos phù hợp. EXTERNAL chỉ có ý nghĩa khi lớp xác thực bên ngoài thực sự cung cấp danh tính tin cậy.

Không chọn mechanism chỉ vì nó xuất hiện trong danh sách provider. Tránh các cơ chế dựa trên digest lỗi thời hoặc challenge-response yếu như CRAM-MD5 và DIGEST-MD5; không dùng chúng làm lựa chọn mới. Cũng không coi mechanism authentication-only là biện pháp mã hóa đường truyền.

## 8. Java SASL API là framework, không phải bộ mechanism đầy đủ

Các lớp chính trong Java:

- `Sasl`: tạo SASL client/server và định nghĩa tên thuộc tính chuẩn.
- `SaslClient`: phía khởi tạo exchange, xử lý challenge và tạo response.
- `SaslServer`: phía xác minh response và tạo challenge.
- `SaslClientFactory` và `SaslServerFactory`: provider tạo instance theo mechanism.
- `CallbackHandler`: cung cấp thông tin xác thực hoặc xử lý authorization callback.
- `SaslException`: lỗi trong quá trình tạo hoặc vận hành SASL.

`Sasl.createSaslClient()` không tự đảm bảo JDK có mechanism mà ứng dụng yêu cầu. Provider được tìm qua cơ chế Java Security Provider. Cần kiểm tra factory/mechanism names trong runtime triển khai và cấu hình provider giống nhau giữa môi trường test và production.

## 9. Kiểm tra mechanism provider hỗ trợ

Có thể duyệt các factory được cài trong runtime:

~~~java
import java.util.Enumeration;
import java.util.HashMap;
import java.util.Map;
import javax.security.sasl.SaslClientFactory;
import javax.security.sasl.SaslServerFactory;

Map<String, String> properties =
        new HashMap<String, String>();

Enumeration<SaslClientFactory> clients =
        Sasl.getSaslClientFactories();

while (clients.hasMoreElements()) {
    SaslClientFactory factory = clients.nextElement();
    String[] names = factory.getMechanismNames(properties);

    for (int i = 0; i < names.length; i++) {
        System.out.println("Client mechanism: " + names[i]);
    }
}

Enumeration<SaslServerFactory> servers =
        Sasl.getSaslServerFactories();

while (servers.hasMoreElements()) {
    SaslServerFactory factory = servers.nextElement();
    String[] names = factory.getMechanismNames(properties);

    for (int i = 0; i < names.length; i++) {
        System.out.println("Server mechanism: " + names[i]);
    }
}
~~~

Danh sách factory có thể thay đổi theo provider, JDK, cấu hình security và classpath. Cần xác nhận mechanism có cả client factory và server factory nếu ứng dụng vận hành cả hai vai trò.

Không tự động chọn mechanism đầu tiên trả về. Hãy dùng allowlist mechanism đã được đánh giá, rồi kiểm tra rằng runtime hiện tại đáp ứng allowlist đó. Nếu không có mechanism đủ mạnh, fail startup hoặc từ chối kết nối thay vì hạ xuống cơ chế yếu hơn.

## 10. Tạo SaslClient với mechanism được cho phép

Ví dụ tạo client dùng SCRAM-SHA-256 khi provider có hỗ trợ:

~~~java
import java.util.HashMap;
import java.util.Map;
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClient;
import javax.security.sasl.SaslException;

String[] allowedMechanisms =
        new String[] { "SCRAM-SHA-256" };

Map<String, String> properties =
        new HashMap<String, String>();

// TLS đã bảo vệ đường truyền; mechanism này chỉ cần SASL authentication.
properties.put(Sasl.QOP, "auth");

// Yêu cầu mechanism xác thực server nếu mechanism hỗ trợ thuộc tính này.
properties.put(Sasl.SERVER_AUTH, "true");

SaslClient client = Sasl.createSaslClient(
        allowedMechanisms,
        null,
        "example-service",
        serverHost,
        properties,
        callbackHandler);

if (client == null) {
    throw new SaslException(
            "No configured SASL client mechanism is available");
}
~~~

`authorizationId` truyền vào là danh tính mà client muốn được ủy quyền sau authentication; `null` thường có nghĩa dùng authentication identity làm authorization identity theo cơ chế. `protocol` là tên dịch vụ của giao thức, còn `serverName` là tên máy chủ mà mechanism dùng trong ngữ cảnh xác thực.

`Sasl.SERVER_AUTH` yêu cầu server authentication ở mechanism hỗ trợ thuộc tính này. Nó không thay thế kiểm tra certificate và hostname của TLS.

## 11. Vòng challenge-response của SaslClient

SASL exchange gồm token challenge/response. Cách đóng khung token trên mạng do giao thức ứng dụng quy định; Java SASL API không tự tạo framing TCP cho ứng dụng.

Luồng tổng quát:

1. Tạo `SaslClient` với mechanism allowlist và callback handler.
2. Kiểm tra `hasInitialResponse()`.
3. Nếu có initial response, gọi `evaluateChallenge()` với challenge rỗng theo quy tắc của protocol/mechanism rồi gửi response.
4. Nhận challenge tiếp theo từ giao thức.
5. Gọi `evaluateChallenge(challenge)` và gửi response.
6. Lặp đến khi `isComplete()` trả true.
7. Kiểm tra server authentication và negotiated properties trước khi cho phép application operation.

~~~java
if (client.hasInitialResponse()) {
    byte[] initialResponse =
            client.evaluateChallenge(new byte[0]);

    if (initialResponse != null) {
        protocol.sendSaslResponse(initialResponse);
    }
}

while (!client.isComplete()) {
    byte[] challenge = protocol.receiveSaslChallenge();
    byte[] response = client.evaluateChallenge(challenge);

    if (response != null) {
        protocol.sendSaslResponse(response);
    }
}
~~~

`protocol.receiveSaslChallenge()` và `protocol.sendSaslResponse()` là phần đóng khung riêng của giao thức ứng dụng, không phải method của JDK. Một số protocol gửi challenge đầu tiên từ server; protocol khác hỗ trợ initial response. Hãy tuân theo đặc tả wire protocol thay vì áp dụng vòng lặp mẫu một cách máy móc.

## 12. Tạo SaslServer và xác minh response

Phía server tạo `SaslServer` cho một mechanism đã được allowlist:

~~~java
SaslServer server = Sasl.createSaslServer(
        "SCRAM-SHA-256",
        "example-service",
        serverHost,
        properties,
        callbackHandler);

if (server == null) {
    throw new SaslException(
            "No configured SASL server mechanism is available");
}
~~~

Server nhận response token từ protocol rồi gọi `evaluateResponse()`:

~~~java
byte[] challenge = server.evaluateResponse(clientResponse);

if (challenge != null) {
    protocol.sendSaslChallenge(challenge);
}

if (server.isComplete()) {
    String authorizationId = server.getAuthorizationID();
    authorizationService.checkAccess(authorizationId);
}
~~~

Đây là đoạn minh họa một bước exchange; protocol thực tế cần lặp challenge/response cho đến khi server hoàn tất và gửi trạng thái thành công cuối cùng theo wire protocol. Không công bố authentication success cho client trước khi mechanism và protocol exchange hoàn tất.

Server phải xác minh authorization identity và áp dụng chính sách quyền. Authentication chứng minh danh tính; authorization quyết định danh tính đó được làm gì.

## 13. CallbackHandler quản lý credential

SASL provider không nên lấy password hoặc token từ chuỗi hardcode trong source. Provider yêu cầu thông tin qua `CallbackHandler`. Tùy mechanism, callback có thể gồm:

- `NameCallback`: authentication identity hoặc username.
- `PasswordCallback`: password cần thiết cho mechanism.
- `RealmCallback` và `RealmChoiceCallback`: realm trong mechanism hỗ trợ.
- `AuthorizeCallback`: quyết định authorization identity ở server.
- Callback riêng của provider cho token, ticket hoặc credential chuyên biệt.

Handler phải chỉ xử lý callback đã biết và ném `UnsupportedCallbackException` cho callback không hỗ trợ. Không trả dữ liệu giả hoặc mặc định cho callback không hiểu.

Ví dụ cấu trúc handler phía client:

~~~java
public void handle(Callback[] callbacks)
        throws IOException, UnsupportedCallbackException {

    for (int i = 0; i < callbacks.length; i++) {
        Callback callback = callbacks[i];

        if (callback instanceof NameCallback) {
            NameCallback name = (NameCallback) callback;
            name.setName(authenticationId);
        } else if (callback instanceof PasswordCallback) {
            PasswordCallback password =
                    (PasswordCallback) callback;

            char[] secret =
                    credentialStore.loadPassword(authenticationId);

            if (secret == null) {
                throw new IOException("Credential is unavailable");
            }

            password.setPassword(secret);
            java.util.Arrays.fill(secret, '\0');
        } else {
            throw new UnsupportedCallbackException(callback);
        }
    }
}
~~~

`credentialStore` là abstraction của ứng dụng để lấy secret từ secret manager hoặc kho credential được bảo vệ. Ví dụ chỉ minh họa cách truyền dữ liệu; cần bổ sung callback theo mechanism/provider đang triển khai. Không log callback, password, token hoặc response token.

## 14. Phân biệt authentication identity và authorization identity

SASL có thể phân biệt:

- Authentication identity: danh tính đã chứng minh credential, thường gọi là authcid.
- Authorization identity: danh tính mà client muốn hành động thay mặt, thường gọi là authzid.

Ví dụ một dịch vụ đăng nhập bằng service account nhưng cần truy cập một mailbox hoặc resource được ủy quyền. Server không được tự động chấp nhận mọi authorization ID mà client yêu cầu.

Phía server dùng `AuthorizeCallback` hoặc logic authorization tương ứng để xác minh việc ủy quyền. Chỉ đặt authorized true khi chính sách cho phép. Nếu không có cơ chế impersonation/delegation hợp lệ, giữ authorization ID bằng authentication identity.

Không dùng authorization ID do client gửi như một role hoặc tenant đã được tin cậy. Phải ánh xạ sang principal nội bộ và kiểm tra resource access ở tầng ứng dụng.

## 15. Thương lượng và kiểm tra QOP sau authentication

Sau khi client hoàn tất:

~~~java
if (!client.isComplete()) {
    throw new SaslException("SASL exchange is incomplete");
}

String qop = (String) client.getNegotiatedProperty(Sasl.QOP);

if (qop == null) {
    throw new SaslException("SASL QOP was not negotiated");
}

if (!"auth".equals(qop)
        && !"auth-int".equals(qop)
        && !"auth-conf".equals(qop)) {
    throw new SaslException("Unsupported negotiated QOP");
}
~~~

Server cũng cần kiểm tra `server.getNegotiatedProperty(Sasl.QOP)`. Không chỉ kiểm tra client; hai phía cần áp dụng cùng chính sách tối thiểu.

Nếu kiến trúc yêu cầu TLS làm lớp bảo vệ đường truyền, QOP `auth` có thể đủ cho SASL mechanism xác thực-only. Nếu yêu cầu SASL security layer, chấp nhận `auth-int` hoặc `auth-conf` theo chính sách, và từ chối nếu provider chỉ thương lượng được `auth`.

## 16. Khi nào dùng SASL wrap/unwrap?

Chỉ gọi `SaslClient.wrap()` và `unwrap()` sau khi client hoàn tất authentication và negotiated QOP xác nhận cơ chế có security layer phù hợp.

Ví dụ client gửi message qua SASL security layer:

~~~java
if (!"auth-conf".equals(qop)) {
    throw new SaslException(
            "This operation requires SASL confidentiality");
}

byte[] protectedMessage =
        client.wrap(message, 0, message.length);

tlsOutput.write(protectedMessage);
tlsOutput.flush();
~~~

Ở phía server, byte nhận được từ TLS input stream đã được TLS giải mã; sau đó server dùng `SaslServer.unwrap()` để lấy plaintext SASL. Hướng ngược lại dùng `SaslServer.wrap()` và `SaslClient.unwrap()`.

Nếu QOP là `auth`, không có SASL security layer để wrap/unwrap application data. Dữ liệu ứng dụng vẫn phải đi qua TLS stream. Không gọi wrap/unwrap chỉ vì method tồn tại.

## 17. Thứ tự lớp dữ liệu khi phối hợp TLS và SASL

Khi QOP là `auth-conf` hoặc `auth-int`, thứ tự xử lý thông điệp thường là:

**Gửi:**

1. Application tạo plaintext message.
2. SASL client wrap message thành SASL-protected token.
3. Token đi qua TLS output stream.
4. TLS mã hóa token thành record rồi gửi qua TCP.

**Nhận:**

1. TCP nhận TLS record.
2. TLS xác minh integrity và giải mã record.
3. SASL server unwrap token.
4. Application nhận plaintext message.

~~~mermaid
flowchart LR
    A[Application plaintext] --> B[SASL wrap]
    B --> C[TLS encrypt]
    C --> D[TCP network]
    D --> E[TLS decrypt]
    E --> F[SASL unwrap]
    F --> G[Application plaintext]
~~~

Nếu QOP là `auth`, bỏ bước SASL wrap/unwrap; application data vẫn nằm trong TLS. Không đảo thứ tự lớp: nhận phải giải mã TLS trước rồi mới unwrap SASL vì SASL token đang được chuyên chở bên trong TLS.

## 18. TLS và SASL security layer có cần mã hóa hai lần?

Nếu TLS đã bảo vệ từ client đến server và SASL endpoint trùng với TLS endpoint, QOP `auth` thường tránh mã hóa lặp không cần thiết. TLS đã cung cấp confidentiality và integrity cho kênh.

Tuy nhiên, SASL security layer có thể hữu ích khi TLS kết thúc ở proxy nhưng SASL endpoint ở phía sau, hoặc khi kiến trúc cần integrity/confidentiality giữa hai SASL peer xuyên qua một vùng trung gian. Khi đó cần đánh giá chính xác trust boundary, endpoint thực tế và cách proxy xử lý token.

Mã hóa hai lần không tự động làm hệ thống an toàn hơn. Nó có thể tăng CPU, latency và độ phức tạp key management. Chọn QOP theo threat model, endpoint thực tế và yêu cầu giao thức; không bật auth-conf chỉ để có cảm giác "mạnh hơn".

## 19. Channel binding giảm nguy cơ tách rời xác thực khỏi kênh TLS

Một số mechanism hỗ trợ channel binding, ví dụ biến thể SCRAM có hậu tố `-PLUS`. Channel binding liên kết proof SASL với đặc tính của kênh TLS, giúp giảm nguy cơ attacker đứng giữa kết thúc một kênh TLS riêng rồi chuyển tiếp SASL exchange sang kênh khác.

Chỉ dùng biến thể channel-binding khi:

- Client và server cùng hỗ trợ đúng mechanism PLUS.
- TLS channel binding data được lấy và truyền theo API/provider contract.
- Hai phía xác minh cùng channel binding type và dữ liệu tương ứng.
- Ứng dụng từ chối downgrade về mechanism không có binding khi chính sách yêu cầu binding.

Java SASL API chuẩn là framework; không phải provider nào cũng cung cấp cùng cách cấu hình channel binding. Kiểm tra tài liệu mechanism/provider cụ thể và test bằng kết nối thật. Không tự tạo channel-binding value bằng cách nối certificate hoặc TLS session string.

## 20. Bảo vệ password, token và Kerberos credential

SASL exchange có thể cần password, OAuth token hoặc credential Kerberos. Quản lý các dữ liệu này như secret:

- Lấy password/token từ secret manager hoặc credential store được kiểm soát.
- Dùng thời hạn ngắn, audience và scope hẹp cho OAuth access token.
- Không ghi secret vào log, exception message, metrics label hoặc trace attribute.
- Không đặt password/token vào system property hoặc command line.
- Không giữ credential trong singleton mutable nếu nhiều tenant/request dùng chung.
- Giới hạn quyền đọc keytab và cấu hình Kerberos principal.
- Xóa mảng char[] tạm khi không còn cần; giảm bản sao và thời gian tồn tại trong heap.
- Có quy trình rotate, revoke và xử lý credential bị lộ.

TLS bảo vệ secret khi truyền, không bảo vệ secret đã lưu trong file cấu hình, heap dump, log hoặc secret store. Cần bảo vệ từng nơi lưu trữ riêng.

## 21. OAUTHBEARER và token lifecycle

`OAUTHBEARER` cho phép dùng OAuth 2.0 bearer token trong SASL exchange của giao thức hỗ trợ. Token là credential có quyền đại diện cho subject/scope; bất kỳ bên nào lấy được token có thể sử dụng nó trong phạm vi token cho phép.

Khi sử dụng:

- Chỉ gửi token qua TLS đã xác minh peer.
- Kiểm tra issuer, audience, expiry và scope ở phía server theo hệ thống OAuth.
- Dùng token ngắn hạn và quyền tối thiểu.
- Làm mới token qua OAuth flow được thiết kế riêng, không tái dùng token hết hạn.
- Xử lý lỗi invalid-token theo protocol mà không tiết lộ token.
- Xác minh SASL provider thực sự hỗ trợ OAUTHBEARER và callback/token format cần thiết.

SASL không thay thế authorization server hoặc việc kiểm tra claims. Server ứng dụng phải xác minh token theo chính sách tin cậy; không chấp nhận token chỉ vì client đã gửi nó trong SASL frame.

## 22. GSSAPI/Kerberos trong môi trường doanh nghiệp

`GSSAPI` thường được dùng để tích hợp SASL với Kerberos. Nó phù hợp môi trường có domain identity, service principal, ticket và key distribution center được quản trị.

Các điểm cần quản lý:

- Service principal phải khớp service name và hostname mà client xác thực.
- Keytab chỉ được đọc bởi tài khoản hệ điều hành cần thiết.
- Ticket có lifetime và renewal policy rõ ràng.
- Đồng bộ thời gian giữa các hệ thống.
- Không chia sẻ keytab rộng hoặc đưa nội dung keytab vào image/log.
- Kiểm tra mutual authentication và QOP thực tế sau khi thương lượng.

GSSAPI có thể hỗ trợ SASL security layer tùy provider và cấu hình. Hãy kiểm tra QOP đã thương lượng; không suy ra confidentiality chỉ từ việc dùng Kerberos.

## 23. EXTERNAL và danh tính từ TLS client certificate

`EXTERNAL` dùng danh tính đã được xác lập bởi một lớp bảo mật bên ngoài SASL, thường là TLS client certificate. Mechanism này không tự tạo TLS và cũng không tự xác minh chứng thư.

Để dùng đúng:

1. TLS server yêu cầu client certificate theo chính sách.
2. Client gửi certificate trong TLS handshake.
3. Server xác minh certificate path, usage, validity và revocation policy.
4. Server ánh xạ certificate identity sang principal nội bộ.
5. SASL EXTERNAL sử dụng external identity đó.
6. Authorization layer kiểm tra principal có quyền thực hiện thao tác hay không.

Nếu TLS không yêu cầu client authentication, EXTERNAL không thể tự tạo ra danh tính client tin cậy. Không ánh xạ subject DN tùy tiện thành role; certificate identity cần mapping được quản lý và có kiểm soát.

## 24. STARTTLS, downgrade và thứ tự xác thực

Một số giao thức bắt đầu bằng kết nối không mã hóa rồi nâng cấp TLS qua lệnh STARTTLS. Ứng dụng phải kiểm soát trạng thái rõ ràng:

- Yêu cầu STARTTLS theo protocol.
- Xác nhận server chấp nhận và bắt đầu TLS handshake.
- Xác minh certificate và hostname.
- Chỉ sau khi TLS hoàn tất mới quảng bá/chọn mechanism SASL có thể dùng.
- Không gửi SASL initial response hoặc credential trước TLS.
- Nếu TLS bắt buộc mà server không hỗ trợ, đóng kết nối thay vì tiếp tục ở cleartext.
- Ngăn client tự động fallback sang endpoint hoặc cơ chế yếu hơn mà không có chính sách.

Không coi việc server trả lời "STARTTLS supported" là bằng chứng TLS đã hoạt động. Chỉ chuyển state sang secure sau khi TLS handshake thành công và xác minh peer xong.

## 25. Xử lý lỗi, dispose và đóng phiên

SASL client/server giữ trạng thái trong suốt exchange. Sau khi kết thúc hoặc khi có lỗi, giải phóng tài nguyên:

~~~java
SaslClient client = null;

try {
    client = Sasl.createSaslClient(
            mechanisms,
            authorizationId,
            protocol,
            serverName,
            properties,
            callbackHandler);

    if (client == null) {
        throw new SaslException("No SASL mechanism available");
    }

    // Thực hiện exchange theo framing của application protocol.
} finally {
    if (client != null) {
        try {
            client.dispose();
        } catch (SaslException e) {
            // Ghi nhận lỗi cleanup đã được làm sạch, không log secret.
        }
    }
}
~~~

Tương tự, gọi `SaslServer.dispose()` khi server-side exchange và security layer không còn được dùng. Không tái sử dụng cùng SaslClient/SaslServer cho connection mới.

Nếu SASL exchange thất bại, không cho application operation tiếp tục dưới danh tính chưa được xác thực. Đóng hoặc reset connection theo quy tắc protocol; không bỏ qua challenge cuối cùng hay giả định response đã gửi đồng nghĩa authentication thành công.

## 26. Thread safety và phạm vi sở hữu

`SaslClient` và `SaslServer` là stateful object gắn với một exchange/connection. Không chia sẻ một instance cho nhiều connection hoặc gọi đồng thời từ nhiều thread nếu provider không công bố hợp đồng hỗ trợ.

Một mô hình dễ kiểm soát:

- Mỗi connection sở hữu một TLS session/socket hoặc engine.
- Mỗi SASL exchange có SaslClient hoặc SaslServer riêng.
- Một event loop hoặc thread sở hữu state của connection.
- Delegated/background work được chuyển về owner thread trước khi tiếp tục state machine.
- Không chia sẻ callback handler mutable giữa tenant/request nếu handler giữ credential hoặc identity hiện hành.
- Chỉ cache cấu hình bất biến và provider metadata; không cache SASL session như singleton.

Nếu dùng thread pool, cleanup connection và SASL object trong lifecycle của task. Không để state authentication của request trước tồn tại trong worker context của request sau.

## 27. Kiểm thử phối hợp TLS và SASL

Bộ kiểm thử nên bao phủ từng lớp và thứ tự kết hợp:

1. TLS certificate hợp lệ và hostname đúng.
2. Certificate hết hạn, sai hostname hoặc không được trust phải bị từ chối.
3. TLS handshake thất bại thì không được gửi SASL credential.
4. SASL đúng password/token hoàn tất exchange.
5. Password/token sai bị từ chối và không cấp authorization.
6. Mechanism không nằm trong allowlist bị từ chối.
7. Provider thiếu mechanism bắt buộc làm startup/connection fail rõ ràng.
8. Negotiated QOP thấp hơn policy bị từ chối.
9. QOP auth không gọi SASL wrap/unwrap.
10. QOP auth-int/auth-conf bảo vệ đúng dữ liệu hai chiều nếu mechanism hỗ trợ.
11. Channel binding mismatch bị từ chối khi PLUS được yêu cầu.
12. OAuth token sai audience, hết hạn hoặc sai scope bị từ chối.
13. GSSAPI sai service principal hoặc ticket hết hạn bị từ chối.
14. EXTERNAL không có client certificate hợp lệ bị từ chối.
15. STARTTLS bị từ chối hoặc downgrade không được phép thì connection đóng.
16. Proxy TLS termination được kiểm thử theo đúng trust boundary.
17. Secret không xuất hiện trong log, trace, exception hoặc metric.
18. Dispose và reconnect không làm tái sử dụng trạng thái SASL cũ.
19. Partial I/O và disconnect giữa challenge-response được xử lý an toàn.
20. Client và server dùng provider/version khác nhau vẫn thương lượng đúng policy.

Test thành công cần xác minh không chỉ `isComplete()`, mà cả negotiated mechanism, QOP, server authentication, authorization identity và trạng thái TLS.

## 28. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ SASL luôn mã hóa application data | Dữ liệu có thể chỉ được authentication | Dùng TLS và kiểm tra QOP |
| Nghĩ TLS authentication thay thế SASL authorization | Người dùng có thể thiếu kiểm tra quyền ứng dụng | Ánh xạ principal và kiểm tra quyền riêng |
| Gửi SASL trước STARTTLS | Credential có thể lộ trên mạng | Hoàn tất TLS trước exchange |
| Chọn mechanism đầu tiên provider trả về | Có thể chọn mechanism ngoài policy | Allowlist mechanism đã đánh giá |
| Giả định JDK có SCRAM/OAUTHBEARER | Factory có thể không tạo được client/server | Kiểm tra provider và fail rõ |
| Chỉ cấu hình QOP nhưng không đọc negotiated value | Hai phía có thể dùng mức thấp hơn mong đợi | Kiểm tra negotiated property ở cả hai phía |
| Gọi wrap/unwrap khi QOP auth | Không có security layer tương ứng | Chỉ gọi khi QOP và mechanism hỗ trợ |
| Dùng token lâu hạn hoặc scope rộng | Tăng thiệt hại khi lộ token | Token ngắn hạn, audience/scope hẹp |
| Tin authorization ID từ client | Impersonation hoặc truy cập trái phép | AuthorizeCallback và policy server |
| Coi EXTERNAL tự xác minh certificate | Chấp nhận danh tính chưa được chứng minh | Xác thực TLS client certificate trước |
| Dùng channel binding không đồng nhất | Client/server không liên kết cùng TLS channel | Kiểm tra provider, type và binding data |
| Chia sẻ SaslClient giữa connection | Trạng thái challenge bị trộn | Instance riêng cho mỗi exchange |
| Log challenge/response | Lộ credential-derived material | Redact toàn bộ SASL token |
| Fallback khi TLS/mechanism lỗi | Hạ cấp bảo mật | Fail closed theo policy |
| Quên dispose | Giữ credential và state lâu hơn cần thiết | Cleanup trong finally/lifecycle |

## 29. Bài tập thực hành

Một Java client kết nối dịch vụ qua TLS rồi xác thực bằng SASL. Dịch vụ hỗ trợ SCRAM-SHA-256 và OAUTHBEARER. Hệ thống yêu cầu dữ liệu được mã hóa trên đường truyền, token không được lộ, và chỉ user có authorization ID hợp lệ mới được truy cập resource.

**Câu hỏi:**

1. TLS và SASL đảm nhiệm những phần nào khác nhau?
2. Vì sao phải hoàn tất TLS handshake trước SASL exchange?
3. SASL QOP auth có mã hóa application data không?
4. Khi nào cần auth-int hoặc auth-conf?
5. Vì sao phải kiểm tra negotiated QOP?
6. JDK SASL API có bảo đảm SCRAM-SHA-256 được cài sẵn không?
7. SCRAM-SHA-256-PLUS thêm ràng buộc nào?
8. OAUTHBEARER cần kiểm tra các thuộc tính token nào?
9. GSSAPI phù hợp với môi trường nào?
10. EXTERNAL dựa trên lớp xác thực nào?
11. Authentication identity khác authorization identity ra sao?
12. Vai trò của CallbackHandler là gì?
13. Vì sao không đặt password/token trong properties map?
14. Khi QOP auth-conf, thứ tự wrap TLS và SASL khi gửi là gì?
15. Nếu server không hỗ trợ TLS bắt buộc, client nên làm gì?
16. Vì sao SaslClient phải có phạm vi riêng cho từng connection?

### Đáp án định hướng

1. TLS bảo vệ kênh và peer TLS; SASL xác thực mechanism và authorization identity, đôi khi cung cấp security layer.
2. Để credential và token không bị gửi trên cleartext transport.
3. Không; auth chỉ xác thực, TLS phải bảo vệ confidentiality/integrity.
4. Khi cần SASL security layer ở hai SASL endpoint hoặc giao thức yêu cầu.
5. Để chắc chắn mức bảo vệ thực tế đáp ứng policy, không chỉ mức đã đề nghị.
6. Không; mechanism phụ thuộc provider.
7. Channel binding liên kết SASL proof với TLS channel.
8. Issuer, audience, expiry, scope và chữ ký/validity theo trust configuration.
9. Môi trường doanh nghiệp dùng Kerberos và service principal.
10. Một lớp ngoài đã xác thực, thường là TLS client certificate.
11. Authentication identity chứng minh credential; authorization identity là danh tính được phép hành động.
12. Cung cấp username/password/realm hoặc xử lý authorization callback theo mechanism.
13. Vì dễ lộ qua log, dump hoặc cấu hình; dùng secret store và callback.
14. Application → SASL wrap → TLS encrypt; khi nhận TLS decrypt → SASL unwrap.
15. Đóng kết nối, không fallback cleartext.
16. SaslClient là stateful, giữ tiến trình challenge-response và negotiated state.

## 30. Checklist triển khai

Trước khi đưa phối hợp TLS/SASL vào production, kiểm tra:

1. **Runtime:** dùng JDK còn được hỗ trợ và provider đã được xác minh?
2. **TLS:** protocol, trust store, certificate path và hostname verification đúng?
3. **Ordering:** SASL chỉ bắt đầu sau TLS handshake thành công?
4. **Mechanism:** allowlist chỉ chứa mechanism hiện hành được phê duyệt?
5. **Provider:** cả client/server factory có mechanism cần thiết?
6. **Server auth:** client xác minh server theo mechanism và TLS?
7. **Credentials:** password/token/keytab lấy từ nguồn bí mật có kiểm soát?
8. **Authorization:** authentication ID và authorization ID được kiểm tra riêng?
9. **QOP:** negotiated QOP được đọc và so với policy?
10. **Security layer:** chỉ wrap/unwrap khi mechanism và QOP hỗ trợ?
11. **Channel binding:** mechanism PLUS được cấu hình và xác minh đúng nếu policy yêu cầu?
12. **OAuth:** token ngắn hạn, audience/scope hẹp và expiry được kiểm tra?
13. **Kerberos:** principal, keytab, ticket lifetime và time sync được quản lý?
14. **EXTERNAL:** TLS client identity đã được xác minh và mapping rõ ràng?
15. **Fallback:** TLS/mechanism yếu hoặc thiếu hỗ trợ dẫn đến fail closed?
16. **Lifecycle:** SaslClient/SaslServer được dispose và không dùng chung giữa connection?
17. **Logging:** không log password, token, challenge hoặc response?
18. **Testing:** có test TLS failure, SASL failure, QOP downgrade, token expiry và authorization denial?
19. **Boundaries:** xác định rõ TLS termination, SASL endpoint và nơi plaintext xuất hiện?
20. **Operations:** có rotation, revocation, metrics và cảnh báo cho lỗi xác thực?

Phối hợp TLS và SASL đúng cách đòi hỏi phân định rõ trách nhiệm của từng lớp. TLS bảo vệ đường truyền và xác minh peer; SASL xác thực danh tính ứng dụng, kiểm tra authorization và chỉ cung cấp lớp bảo vệ thông điệp khi mechanism thương lượng QOP tương ứng. Dùng TLS trước SASL, chọn mechanism hiện hành được provider hỗ trợ, kiểm tra negotiated QOP, bảo vệ secret và fail closed khi chính sách không đạt. Đây là cách tích hợp Java SASL còn phù hợp với hệ thống Java hiện đại.

