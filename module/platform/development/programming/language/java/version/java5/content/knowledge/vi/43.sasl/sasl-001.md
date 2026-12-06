# SASL và cơ chế xác thực độc lập giao thức ứng dụng

## 1. SASL giải quyết bài toán nào?

SASL (Simple Authentication and Security Layer) là framework để một giao thức ứng dụng thương lượng cơ chế xác thực, trao đổi challenge/response và tùy chọn thiết lập lớp bảo vệ dữ liệu sau xác thực. Nó giúp ứng dụng dùng cơ chế xác thực đã được chuẩn hóa thay vì tự thiết kế giao thức credential riêng.

Trong Java, package `javax.security.sasl` cung cấp API tạo SASL client/server, xử lý challenge, lấy credential qua callback và bảo vệ dữ liệu bằng `wrap`/`unwrap` khi mechanism đã thương lượng hỗ trợ security layer.

SASL độc lập với giao thức ứng dụng. Nó có thể được tích hợp vào LDAP, SMTP, IMAP, XMPP hoặc protocol riêng. Mỗi protocol vẫn phải định nghĩa cách gửi mechanism name, challenge, response, success/failure và dữ liệu ứng dụng qua transport.

API SASL chuẩn có từ Java 5 và vẫn được dùng trong Java hiện đại. Cần chọn mechanism còn phù hợp, kiểm tra provider và tích hợp với TLS đúng cách; không chọn mechanism chỉ vì runtime cũ tình cờ cung cấp nó.

## 2. SASL không thay thế transport hoặc TLS

SASL và TLS giải quyết các lớp vấn đề khác nhau:

| Thành phần | Vai trò |
|---|---|
| TCP/socket/channel | Vận chuyển byte giữa hai đầu |
| TLS | Mã hóa và bảo vệ toàn vẹn transport, xác thực certificate của peer |
| SASL | Thương lượng mechanism xác thực và có thể tạo security layer cho dữ liệu ứng dụng |
| Giao thức ứng dụng | Định nghĩa framing, message, command và cách tích hợp SASL |

TLS thường bảo vệ toàn bộ kết nối. SASL thường được tích hợp tại một điểm trong protocol, ví dụ lệnh AUTH của SMTP hoặc SASL bind của LDAP.

Một kết nối có thể dùng TLS và SASL cùng lúc. TLS có thể xác thực server bằng certificate và mã hóa transport; SASL xác thực user hoặc service account theo mechanism được chọn.

SASL không phải một thuật toán mã hóa. Framework gọi mechanism provider; chính mechanism quyết định cách xác thực và liệu có security layer hay không.

## 3. Authentication identity và authorization identity

SASL phân biệt hai danh tính:

- **Authentication identity (authcid):** danh tính chứng minh mình là ai, ví dụ user hoặc service account.
- **Authorization identity (authzid):** danh tính mà client muốn hành động thay mặt sau khi xác thực.

Ví dụ, dịch vụ có thể xác thực bằng tài khoản service `billing-agent` nhưng muốn truy cập tài nguyên dưới quyền `billing-reader`. Server phải kiểm tra chính sách cho phép ánh xạ đó.

Không tự động cho phép client chọn authzid tùy ý. Xác thực thành công chỉ chứng minh credential hợp lệ theo mechanism; authorization vẫn cần quyết định của server.

Trong Java, `SaslClient` nhận authorization ID được yêu cầu khi tạo client; server có thể lấy authorization ID đã được chấp nhận bằng `SaslServer.getAuthorizationID()` sau khi authentication hoàn tất.

## 4. Vai trò của SASL client và server

| Phía | Kiểu chính | Trách nhiệm |
|---|---|---|
| Client | `SaslClient` | Nhận challenge, tạo response và bảo vệ dữ liệu gửi đi |
| Server | `SaslServer` | Nhận response, tạo challenge và xác định authorization ID |
| Cả hai | `Sasl` | Tìm provider và tạo client/server |
| Provider | `SaslClientFactory` / `SaslServerFactory` | Cung cấp implementation cho mechanism |
| Callback | `CallbackHandler` | Cung cấp credential, realm và quyết định authorization |

SASL không tự tạo socket hoặc gửi message. Ứng dụng phải chuyển challenge/response giữa client và server theo framing của protocol đang tích hợp.

## 5. Luồng challenge/response tổng quát

```text
Client application                         Server application
-----------------                         -----------------
Chọn mechanism  -------------------------> Chấp nhận mechanism
Tạo SaslClient                            Tạo SaslServer
     |                                           |
     |------ initial response (nếu có) -------->|
     |<---------------- challenge --------------|
     |------ response ------------------------->|
     |<--------------- challenge ---------------|
     |------ response ------------------------->|
     |                                           |
     |<---------- authentication success --------|
     |                                           |
     |<==== application data / security layer ===>|
```

Số vòng challenge phụ thuộc mechanism. Có mechanism gửi initial response; có mechanism bắt đầu bằng challenge từ server; có mechanism hoàn tất trong ít vòng hơn.

Protocol ứng dụng phải quy định cách biểu diễn mechanism name, response rỗng, challenge rỗng, kết quả thành công và lỗi. Không giả định mọi protocol dùng cùng wire format.

## 6. Các API SASL cốt lõi

| API | Công việc |
|---|---|
| `Sasl.createSaslClient` | Tạo client cho danh sách mechanism được ưu tiên |
| `Sasl.createSaslServer` | Tạo server cho mechanism đã chọn |
| `SaslClient.evaluateChallenge` | Xử lý challenge và tạo response |
| `SaslServer.evaluateResponse` | Xử lý response và tạo challenge tiếp theo nếu cần |
| `SaslClient.isComplete` / `SaslServer.isComplete` | Kiểm tra trao đổi authentication đã hoàn tất |
| `SaslClient.wrap` / `unwrap` | Bảo vệ dữ liệu ứng dụng ở client khi có security layer |
| `SaslServer.wrap` / `unwrap` | Bảo vệ dữ liệu ứng dụng ở server khi có security layer |
| `dispose` | Giải phóng trạng thái và tài nguyên mechanism |

Wrap/unwrap chỉ được dùng sau khi authentication hoàn tất và khi QOP đã thương lượng yêu cầu security layer.

## 7. Chọn mechanism còn phù hợp

SASL là framework; API Java không bảo đảm mọi mechanism đều có trong mọi JDK hoặc provider. Cần chọn mechanism theo protocol, threat model, identity infrastructure và khả năng provider.

| Mechanism | Trường hợp sử dụng | Điểm cần kiểm soát |
|---|---|---|
| SCRAM-SHA-256 | Password challenge/response với salted verifier | Dùng provider hỗ trợ; bảo vệ verifier và chọn biến thể phù hợp |
| SCRAM-SHA-256-PLUS | SCRAM có channel binding | Cả hai bên phải hỗ trợ cùng channel binding type |
| GSSAPI | Tích hợp Kerberos và danh tính service | Service principal, ticket, realm và cấu hình GSS |
| EXTERNAL | Dùng danh tính đã xác thực ở lớp bên ngoài, thường là TLS client certificate | Ánh xạ certificate identity sang account/authorization |
| OAUTHBEARER | Dùng bearer token theo hệ sinh thái OAuth | Audience, expiry, scope, TLS và xử lý token |
| PLAIN | Gửi authcid/password theo định dạng mechanism đơn giản | Chỉ dùng bên trong TLS đã xác thực |

Các mechanism trên vẫn cần provider tương ứng. Không giả định JDK mặc định có SCRAM, OAUTHBEARER hoặc mọi biến thể channel binding. Kiểm tra provider trên runtime thực tế và xác nhận cả client lẫn server hỗ trợ mechanism đã chọn.

Không đưa cơ chế password yếu hoặc đã lỗi thời vào allowlist chỉ để tương thích. Nếu peer chỉ hỗ trợ cơ chế không còn đạt policy, nâng cấp peer hoặc đánh giá ngoại lệ có giới hạn riêng.

## 8. Provider discovery và danh sách mechanism

`Sasl.createSaslClient` tìm factory đã đăng ký có thể tạo một trong các mechanism client được yêu cầu. Nếu không có provider phù hợp, method trả về null.

Có thể liệt kê mechanism mà các client factory công bố:

```java
import java.util.Enumeration;
import java.util.HashMap;
import java.util.Map;
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClientFactory;

Map<String, Object> properties = new HashMap<String, Object>();

Enumeration<SaslClientFactory> factories =
        Sasl.getSaslClientFactories();

while (factories.hasMoreElements()) {
    SaslClientFactory factory = factories.nextElement();

    for (String mechanism : factory.getMechanismNames(properties)) {
        System.out.println(mechanism);
    }
}
```

Danh sách factory có thể thay đổi theo JDK, provider, classpath/module path và cấu hình runtime. Việc mechanism xuất hiện trong danh sách không chứng minh nó đáp ứng security policy. Ứng dụng vẫn phải áp dụng allowlist và kiểm tra cấu hình provider.

## 9. Tạo SaslClient

Client cung cấp danh sách mechanism theo thứ tự ưu tiên, authorization ID mong muốn, tên service protocol, hostname server, properties và CallbackHandler:

```java
import java.util.HashMap;
import java.util.Map;
import javax.security.auth.callback.CallbackHandler;
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClient;

String[] mechanisms = {
        "SCRAM-SHA-256-PLUS",
        "SCRAM-SHA-256"
};

Map<String, Object> properties = new HashMap<String, Object>();
properties.put(Sasl.QOP, "auth-conf,auth-int,auth");
properties.put(Sasl.POLICY_NOPLAINTEXT, "true");
properties.put(Sasl.SERVER_AUTH, "true");

CallbackHandler callbackHandler = createClientCallbackHandler();

SaslClient client = Sasl.createSaslClient(
        mechanisms,
        null,                   // Authzid mặc định theo mechanism.
        "imap",                 // Tên service/protocol.
        "mail.example.com",     // Hostname server.
        properties,
        callbackHandler);

if (client == null) {
    throw new IllegalStateException(
            "No installed SASL client provider supports the allowed mechanisms");
}
```

`createClientCallbackHandler` là hàm ứng dụng tự triển khai để lấy credential an toàn. Nếu mechanism PLUS yêu cầu channel binding, provider phải được cấu hình theo tài liệu riêng; chỉ thêm hậu tố PLUS vào tên mechanism không tự cung cấp channel binding data.

Nếu policy bắt buộc channel binding, không âm thầm fallback từ SCRAM-PLUS xuống SCRAM thường khi channel binding không khả dụng.

## 10. Ý nghĩa protocol và serverName

Hai tham số chuỗi trong hàm tạo client/server có ý nghĩa riêng:

- `protocol`: tên service/protocol đang dùng SASL, ví dụ `ldap`, `imap`, `smtp` hoặc tên service được hệ thống quy định.
- `serverName`: tên host server theo quy ước mechanism/provider, thường là hostname chuẩn của dịch vụ.

Không dùng language name, URL đầy đủ hoặc địa chỉ tùy ý thay cho hai tham số này. Với GSSAPI/Kerberos, service name và hostname có thể ảnh hưởng principal đích; cấu hình sai sẽ làm xác thực thất bại hoặc xác thực nhầm service.

Client nên dùng hostname canonical đã xác định từ cấu hình kết nối và phải nhất quán với TLS endpoint identity.

## 11. Initial response và hasInitialResponse

Một số mechanism cần client gửi response đầu tiên mà không chờ server challenge. Kiểm tra `SaslClient.hasInitialResponse`:

```java
if (client.hasInitialResponse()) {
    byte[] initialResponse = client.evaluateChallenge(new byte[0]);

    // Gửi initialResponse theo framing của protocol ứng dụng.
    sendInitialSaslResponse(initialResponse);
}
```

`evaluateChallenge` vẫn là API tạo response; challenge rỗng được dùng để yêu cầu initial response theo cơ chế của client. Protocol có thể đặt initial response cùng message chọn mechanism hoặc trong frame kế tiếp.

Nếu mechanism không có initial response, client chờ challenge đầu tiên từ server rồi mới gọi evaluateChallenge. Không gửi một response rỗng chỉ vì ứng dụng muốn bắt đầu trước.

## 12. Xử lý challenge phía client

Mỗi khi protocol nhận challenge từ server, chuyển bytes vào `evaluateChallenge` rồi gửi response do client tạo:

```java
while (!client.isComplete()) {
    byte[] challenge = readSaslChallenge();

    byte[] response = client.evaluateChallenge(challenge);

    if (response != null) {
        sendSaslResponse(response);
    }
}
```

`readSaslChallenge` và `sendSaslResponse` là adapter do protocol ứng dụng định nghĩa; chúng phải xử lý framing, encoding và giới hạn kích thước message.

Không tự chuyển challenge bytes sang String UTF-8 nếu mechanism quy định dữ liệu nhị phân. Challenge/response là byte array; chỉ protocol adapter mới quyết định cách đóng gói lên transport.

## 13. Tạo SaslServer

Server tạo SASL server cho mechanism đã được protocol chọn và dùng CallbackHandler để truy xuất credential hoặc quyết định authorization:

```java
import java.util.HashMap;
import java.util.Map;
import javax.security.auth.callback.CallbackHandler;
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslServer;

Map<String, Object> properties = new HashMap<String, Object>();
properties.put(Sasl.QOP, "auth-conf,auth-int,auth");

CallbackHandler callbackHandler = createServerCallbackHandler();

SaslServer server = Sasl.createSaslServer(
        "SCRAM-SHA-256",
        "imap",
        "mail.example.com",
        properties,
        callbackHandler);

if (server == null) {
    throw new IllegalStateException(
            "No installed SASL server provider supports the selected mechanism");
}
```

Server chỉ nên tạo mechanism đã được policy cho phép và đã được client/server protocol thương lượng. Không nhận mechanism name bất kỳ từ client rồi tạo server không giới hạn.

Với mechanism yêu cầu channel binding hoặc thông tin bên ngoài, cần cấu hình provider và transport integration tương ứng trước khi xử lý response.

## 14. Xử lý response phía server

Server đưa mỗi response từ client vào `evaluateResponse`. Method trả về challenge tiếp theo hoặc null nếu không cần challenge:

```java
while (!server.isComplete()) {
    byte[] response = readSaslResponse();

    byte[] challenge = server.evaluateResponse(response);

    if (challenge != null) {
        sendSaslChallenge(challenge);
    }
}

String authorizationId = server.getAuthorizationID();
```

`getAuthorizationID` chỉ được gọi sau khi server báo authentication complete. Nếu mechanism thất bại, provider có thể ném `SaslException`; protocol adapter cần gửi authentication failure theo wire protocol mà không tiết lộ chi tiết nội bộ.

Server phải bảo đảm response đến đúng phiên SASL và đúng thứ tự. Không ghép response từ hai connection hoặc tái sử dụng trạng thái server cho request khác.

## 15. CallbackHandler cung cấp credential

Provider không nên tự đọc file cấu hình hoặc hỏi người dùng trực tiếp. Nó yêu cầu thông tin qua `CallbackHandler`. Các callback thường gặp:

| Callback | Mục đích |
|---|---|
| `NameCallback` | Lấy authentication identity hoặc username |
| `PasswordCallback` | Lấy password dưới dạng char array |
| `RealmCallback` | Lấy realm mặc định |
| `RealmChoiceCallback` | Chọn một realm trong danh sách |
| `AuthorizeCallback` | Quyết định authcid có được dùng authzid hay không |

Không phải mechanism nào cũng yêu cầu tất cả callback. Provider cụ thể có thể yêu cầu callback riêng; ứng dụng phải kiểm tra tài liệu provider và xử lý callback không hỗ trợ bằng `UnsupportedCallbackException`.

## 16. Ví dụ CallbackHandler cho password

Ví dụ sau minh họa cách nhận NameCallback và PasswordCallback. `CredentialStore` là abstraction của ứng dụng, không phải API JDK:

```java
import java.io.IOException;
import java.util.Arrays;
import javax.security.auth.callback.Callback;
import javax.security.auth.callback.CallbackHandler;
import javax.security.auth.callback.NameCallback;
import javax.security.auth.callback.PasswordCallback;
import javax.security.auth.callback.UnsupportedCallbackException;

public final class PasswordCallbacks implements CallbackHandler {
    private final CredentialStore credentialStore;

    public PasswordCallbacks(CredentialStore credentialStore) {
        this.credentialStore = credentialStore;
    }

    public void handle(Callback[] callbacks)
            throws IOException, UnsupportedCallbackException {
        for (Callback callback : callbacks) {
            if (callback instanceof NameCallback) {
                NameCallback name = (NameCallback) callback;
                name.setName(resolveIdentity(name));
            } else if (callback instanceof PasswordCallback) {
                PasswordCallback password =
                        (PasswordCallback) callback;

                char[] secret = credentialStore.loadPassword(
                        resolveIdentityFromContext());

                if (secret == null) {
                    throw new IOException("Credential is unavailable");
                }

                try {
                    password.setPassword(secret);
                } finally {
                    Arrays.fill(secret, '\0');
                }
            } else {
                throw new UnsupportedCallbackException(callback);
            }
        }
    }
}
```

Các hàm `resolveIdentity`, `resolveIdentityFromContext` và `CredentialStore` thuộc ứng dụng. Ví dụ cần được điều chỉnh theo callback thực tế mà mechanism provider phát ra.

PasswordCallback lưu password dưới dạng char array và có method `clearPassword`. Không chuyển password thành String nếu không cần thiết, không log credential và xóa bản sao tạm sau khi đã chuyển cho callback.

Không phải mọi SCRAM provider đều yêu cầu plaintext password; server có thể cần salted verifier hoặc dữ liệu credential chuyên biệt. Hãy dùng credential model mà provider yêu cầu, không tự suy ra từ ví dụ password callback.

## 17. AuthorizeCallback và quyết định quyền

Authentication và authorization phải được xử lý riêng. Server có thể nhận `AuthorizeCallback` để kiểm tra authcid có được hành động dưới authzid yêu cầu hay không:

```java
import javax.security.sasl.AuthorizeCallback;

AuthorizeCallback authorize = (AuthorizeCallback) callback;

String authenticationId = authorize.getAuthenticationID();
String requestedAuthorizationId = authorize.getAuthorizationID();

boolean allowed = authorizationPolicy.isAllowed(
        authenticationId,
        requestedAuthorizationId);

authorize.setAuthorized(allowed);

if (allowed) {
    authorize.setAuthorizedID(
            authorizationPolicy.canonicalIdentity(
                    authenticationId,
                    requestedAuthorizationId));
}
```

`authorizationPolicy` là policy của ứng dụng. Khi được cho phép, đặt authorization ID chuẩn hóa để `SaslServer.getAuthorizationID` trả về danh tính mà server thực sự chấp nhận.

Không mặc định cho phép nếu authzid bằng chuỗi rỗng, khác authcid hoặc không tồn tại. Quy tắc mặc định phụ thuộc mechanism và protocol; server phải có policy tường minh.

## 18. QOP: authentication, integrity và confidentiality

Quality of Protection (QOP) xác định mức bảo vệ dữ liệu sau authentication:

| QOP | Ý nghĩa | Bảo vệ |
|---|---|---|
| `auth` | Authentication | Xác thực; không có SASL security layer cho dữ liệu |
| `auth-int` | Authentication + integrity | Phát hiện sửa đổi dữ liệu |
| `auth-conf` | Authentication + confidentiality | Mã hóa và bảo vệ toàn vẹn dữ liệu |

Client/server có thể cấu hình property `Sasl.QOP` bằng danh sách giá trị được phép, theo thứ tự preference của provider. Giá trị thực tế phải được kiểm tra sau khi handshake.

Nếu ứng dụng yêu cầu confidentiality, đừng chấp nhận `auth` hoặc `auth-int` chỉ vì peer không hỗ trợ `auth-conf`. Hãy từ chối kết nối hoặc áp dụng policy khác đã được định nghĩa rõ.

TLS có thể cung cấp confidentiality/integrity ở transport layer. Việc có cần SASL security layer thêm hay không phụ thuộc kiến trúc, protocol và threat model.

## 19. Kiểm tra QOP đã thương lượng

Sau khi authentication hoàn tất, lấy negotiated property `Sasl.QOP`:

```java
if (!client.isComplete()) {
    throw new IllegalStateException("SASL exchange is incomplete");
}

String qop = (String) client.getNegotiatedProperty(Sasl.QOP);

if (!"auth-conf".equals(qop)) {
    throw new SecurityException(
            "This connection requires SASL confidentiality");
}
```

Ví dụ yêu cầu chính sách chỉ chấp nhận `auth-conf`. Nếu ứng dụng chấp nhận nhiều QOP, cần kiểm tra giá trị theo allowlist thay vì chỉ kiểm tra khác null.

Không đọc negotiated property trước khi authentication hoàn tất. Provider có thể ném IllegalStateException hoặc chưa có giá trị hợp lệ.

## 20. Dùng wrap/unwrap khi có security layer

Khi QOP là `auth-int` hoặc `auth-conf`, dữ liệu ứng dụng phải đi qua SASL security layer:

```java
byte[] plain = encodeApplicationMessage(message);

byte[] protectedBytes = client.wrap(
        plain, 0, plain.length);

// Gửi protectedBytes qua transport theo framing của protocol.
```

Ở phía server:

```java
byte[] protectedBytes = readProtectedMessage();

byte[] plain = server.unwrap(
        protectedBytes, 0, protectedBytes.length);

ApplicationMessage message = decodeApplicationMessage(plain);
```

Chiều ngược lại dùng `SaslServer.wrap` ở server và `SaslClient.unwrap` ở client. Khi QOP là `auth`, không có security layer để dùng cho application data; protocol gửi dữ liệu theo transport bình thường.

Không gọi wrap/unwrap trước khi isComplete trả true. Cũng không bỏ qua wrap/unwrap khi đã thương lượng `auth-int` hoặc `auth-conf`, vì khi đó dữ liệu cần được bảo vệ bằng layer mà mechanism thiết lập.

## 21. Kích thước message và buffer của security layer

SASL security layer có giới hạn kích thước dữ liệu. Một số mechanism công bố negotiated property như `Sasl.MAX_BUFFER` và `Sasl.RAW_SEND_SIZE`.

- MAX_BUFFER mô tả giới hạn buffer nhận theo cơ chế/provider.
- RAW_SEND_SIZE mô tả kích thước dữ liệu tối đa có thể gửi trước khi cần chia nhỏ theo security layer.

Không giả định một message ứng dụng lớn có thể truyền trong một lần wrap. Nếu dữ liệu vượt giới hạn, chia thành các chunk theo property và framing protocol; ở phía nhận, ghép lại đúng message.

Giới hạn kích thước cũng là một phần của bảo vệ chống resource exhaustion. Đặt maximum frame size ở protocol layer và không cấp phát mảng tùy ý dựa trên length do peer gửi.

## 22. Các property thường dùng

`Sasl` định nghĩa một số property chuẩn để client/server yêu cầu hoặc thương lượng đặc tính:

| Property | Mục đích |
|---|---|
| `Sasl.QOP` | Danh sách QOP được chấp nhận |
| `Sasl.STRENGTH` | Mức strength mà provider/mechanism hỗ trợ |
| `Sasl.SERVER_AUTH` | Yêu cầu xác thực server ở phía client khi mechanism hỗ trợ |
| `Sasl.MAX_BUFFER` | Giới hạn receive buffer |
| `Sasl.RAW_SEND_SIZE` | Giới hạn raw data có thể gửi |
| `Sasl.POLICY_NOPLAINTEXT` | Loại mechanism gửi password dạng plaintext theo policy |
| `Sasl.POLICY_NOACTIVE` | Loại mechanism dễ bị active attack theo phân loại provider |
| `Sasl.POLICY_NODICTIONARY` | Loại mechanism dễ bị dictionary attack theo phân loại provider |
| `Sasl.POLICY_NOANONYMOUS` | Loại mechanism anonymous |
| `Sasl.POLICY_FORWARD_SECRECY` | Yêu cầu thuộc tính forward secrecy theo khả năng mechanism |
| `Sasl.POLICY_PASS_CREDENTIALS` | Policy liên quan việc truyền credential |

Các property này là tiêu chí cho provider/mechanism; chúng không thay thế việc chọn allowlist mechanism và đánh giá chuẩn mật mã. Provider có thể không hỗ trợ một property hoặc mechanism có thể không đáp ứng policy như ứng dụng kỳ vọng.

Ví dụ cấu hình `POLICY_NOPLAINTEXT=true` không biến một mechanism yếu thành an toàn và không tự bật TLS. Luôn xác minh negotiated mechanism/QOP và cấu hình provider thực tế.

## 23. TLS channel binding và cơ chế PLUS

Channel binding gắn xác thực SASL với một kênh bảo mật bên dưới, thường là TLS. Mục tiêu là hạn chế tình huống một kết nối TLS bị chuyển tiếp hoặc thay thế trong khi SASL xác thực trên một kênh khác.

SCRAM-PLUS là ví dụ mechanism có channel binding. Hai đầu phải đồng thuận về channel binding type và cùng tính dữ liệu binding từ đúng TLS connection.

Không giả định `SSLContext` hoặc `SSLEngine` tự động truyền channel binding data vào mọi SASL provider. API chuẩn SASL không bảo đảm mọi mechanism/provider có cùng cách cấu hình channel binding; kiểm tra tài liệu provider và protocol adapter.

Nếu policy yêu cầu channel binding, từ chối kết nối khi provider không hỗ trợ hoặc không thể xác minh binding. Không tự fallback sang mechanism không có binding mà không có quyết định policy.

## 24. Tích hợp SASL bên trong TLS

Một kiến trúc phổ biến là hoàn tất TLS trước, sau đó thực hiện SASL bên trong kết nối đã bảo vệ:

```text
Client                                  Server
  |                                       |
  |========== TLS handshake =============>|
  |<========= TLS established ============|
  |                                       |
  |------ SASL mechanism negotiation ---->|
  |<------------- challenge --------------|
  |-------------- response -------------->|
  |<----------- authentication success ----|
  |                                       |
  |========== application protocol =======|
```

TLS bảo vệ challenge/response và credential trong transport. SASL xác thực user/service theo cơ chế của ứng dụng. Nếu dùng PLAIN, TLS là điều kiện bắt buộc để không gửi password qua transport không mã hóa.

Với SCRAM hoặc mechanism có security layer, cần quyết định có sử dụng QOP `auth-int`/`auth-conf` bên trong TLS hay chỉ dựa vào TLS. Không cấu hình hai lớp bảo vệ mà không hiểu tác động về tương thích, hiệu năng và framing.

## 25. Cơ chế negotiation và chống downgrade

Client có thể cung cấp nhiều mechanism theo thứ tự ưu tiên, nhưng server/protocol phải chọn một mechanism nằm trong allowlist của cả hai bên.

Các nguyên tắc:

- Chỉ quảng bá mechanism được policy cho phép.
- Xác minh mechanism được chọn nằm trong danh sách client đã gửi.
- Không tự fallback sang cơ chế yếu hơn khi cơ chế mạnh thất bại.
- Không cho phép peer sửa đổi danh sách mechanism hoặc downgrade qua một kênh không được bảo vệ.
- Ghi nhận mechanism và QOP cuối cùng để audit mà không log credential/token.

Một lần authentication thất bại do mechanism không hỗ trợ không phải lý do để bật mechanism cũ. Hãy sửa provider hoặc thống nhất capability giữa client/server.

## 26. Protocol framing vẫn là trách nhiệm của ứng dụng

SASL trao đổi byte array nhưng không định nghĩa một wire framing duy nhất cho mọi protocol. Protocol adapter phải xác định:

- Cách gửi mechanism name.
- Cách encode challenge/response bytes.
- Cách biểu diễn response rỗng hoặc null.
- Giới hạn độ dài frame.
- Message báo success/failure.
- Thời điểm chuyển từ authentication phase sang application data.
- Cách đóng hoặc reset phiên SASL.

Ví dụ, SMTP AUTH có cú pháp riêng để encode challenge/response; LDAP SASL bind dùng protocol operation riêng. Không lấy framing của một protocol áp dụng sang protocol khác.

Với protocol tự thiết kế, dùng length-prefix hoặc framing đã được đặc tả, giới hạn kích thước và xử lý partial read/write. Không dùng `readLine()` cho dữ liệu nhị phân SASL.

## 27. Lỗi và vòng đời SASL

Các lỗi thường gặp:

| Loại lỗi | Nguyên nhân |
|---|---|
| Không tạo được client/server | Provider không hỗ trợ mechanism |
| `SaslException` khi evaluate | Challenge/response sai, credential không hợp lệ hoặc mechanism thất bại |
| `IOException` từ callback | Credential store hoặc hệ thống bên ngoài gặp lỗi |
| `UnsupportedCallbackException` | CallbackHandler không hỗ trợ callback provider yêu cầu |
| Authentication chưa complete | Thiếu challenge/response hoặc protocol kết thúc sớm |
| Wrap/unwrap thất bại | Security layer không hợp lệ hoặc dữ liệu bị thay đổi |

Sau khi kết thúc phiên hoặc gặp lỗi, gọi `dispose` để giải phóng trạng thái mechanism:

```java
try {
    // Trao đổi challenge/response và application data.
} finally {
    if (client != null) {
        client.dispose();
    }
}
```

Phía server thực hiện tương tự với `SaslServer.dispose`. Không tái sử dụng SaslClient/SaslServer cho connection mới; tạo instance riêng cho từng authentication exchange.

## 28. Concurrency và quản lý session

Một SaslClient hoặc SaslServer đại diện cho trạng thái của một lần trao đổi SASL. Không dùng chung instance cho nhiều connection hoặc nhiều handshake đồng thời.

Mô hình dễ quản lý:

- Một client/server instance cho mỗi SASL exchange.
- Một CallbackHandler hoặc context credential phù hợp với exchange.
- Một protocol state machine quản lý thứ tự challenge/response.
- Dispose khi thành công, thất bại, timeout hoặc connection đóng.
- Giới hạn số exchange đồng thời và thời gian hoàn tất authentication.

Không giữ password, token hoặc challenge trong cache lâu hơn cần thiết. Nếu callback handler gọi database/identity provider, đặt timeout và giới hạn concurrency để SASL handshake không làm cạn thread pool.

## 29. Bảo mật credential và mechanism

SASL chỉ an toàn khi mechanism, credential handling và protocol integration được cấu hình đúng:

- Dùng mechanism hiện hành như SCRAM-SHA-256, GSSAPI, EXTERNAL hoặc OAUTHBEARER khi hạ tầng hỗ trợ.
- Chỉ dùng PLAIN bên trong TLS đã xác thực.
- Không log password, bearer token, SCRAM proof, challenge hoặc response nhạy cảm.
- Dùng TLS hostname verification và truststore chuẩn khi bảo vệ transport.
- Bảo vệ credential store; không lưu password plaintext nếu cơ chế có thể dùng verifier phù hợp.
- Áp dụng rate limit, lockout policy và timeout cho authentication attempt.
- Giới hạn frame/challenge size để chống resource exhaustion.
- Không tự viết mechanism mật mã hoặc sửa challenge/response bytes.
- Kiểm tra authorization identity riêng sau authentication.

Đối với bearer token, kiểm tra audience, issuer, expiry và scope; không xem token hợp lệ là tự động được phép truy cập mọi tài nguyên.

## 30. Ví dụ kiểm tra kết quả và authorization identity phía server

Sau khi server hoàn tất authentication, lấy identity và kiểm tra quyền ứng dụng:

```java
if (!server.isComplete()) {
    throw new IllegalStateException("SASL is not complete");
}

String authenticatedAuthorizationId =
        server.getAuthorizationID();

if (!accessPolicy.mayOpenSession(authenticatedAuthorizationId)) {
    throw new SecurityException("Access denied");
}

// Chỉ tạo application session sau khi cả SASL và authorization thành công.
createApplicationSession(authenticatedAuthorizationId);
```

`accessPolicy` và `createApplicationSession` thuộc ứng dụng. Không tạo session trước khi kiểm tra authorization; authentication success không đồng nghĩa user có quyền dùng service hoặc tài nguyên cụ thể.

## 31. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nghĩ SASL tự gửi challenge qua socket | Hai phía không trao đổi được | Tích hợp với framing protocol |
| Chọn mechanism không kiểm tra provider | Runtime không tạo được client/server | Discovery và kiểm thử provider |
| Cho client chọn mechanism không giới hạn | Downgrade hoặc chọn cơ chế yếu | Allowlist ở server |
| Dùng PLAIN trên transport không mã hóa | Lộ password | Chỉ dùng trong TLS đã xác thực |
| Dùng chung SaslClient giữa các connection | Lẫn trạng thái authentication | Instance riêng cho mỗi exchange |
| Gọi wrap trước khi complete | Lỗi trạng thái | Hoàn tất handshake trước |
| Không wrap khi QOP là auth-int/auth-conf | Dữ liệu thiếu integrity/confidentiality | Dùng security layer cho mọi message |
| Nhầm authcid với authzid | Cấp quyền sai danh tính | Kiểm tra AuthorizeCallback và policy |
| Cho phép mọi authzid | Privilege escalation | Authorization mapping tường minh |
| Không giới hạn challenge/frame size | Cạn bộ nhớ | Giới hạn kích thước và timeout |
| Log challenge/response/token | Rò rỉ credential | Log metadata không nhạy cảm |
| Giả định SCRAM có sẵn trong mọi JDK | Không tạo được mechanism | Cài provider phù hợp và kiểm tra |
| Fallback sang mechanism yếu khi lỗi | Downgrade | Fail closed và sửa capability |
| Không dispose client/server | Giữ trạng thái/tài nguyên lâu hơn cần thiết | Dispose ở finally |
| Cho rằng TLS tự tạo channel binding cho SASL | Mechanism PLUS không được ràng buộc đúng kênh | Cấu hình provider/protocol adapter rõ ràng |

## 32. Bài thực hành

**Bối cảnh:** Một dịch vụ mail nội bộ dùng TLS để bảo vệ transport và SASL để xác thực user. Hệ thống có nhiều provider và cần kiểm soát mechanism được phép.

### Bài A — Provider và mechanism

1. Liệt kê SaslClientFactory và mechanism names mà runtime công bố.
2. Xác định provider hỗ trợ SCRAM-SHA-256 hoặc GSSAPI.
3. Tạo client với allowlist mechanism.
4. Xử lý trường hợp createSaslClient trả null.
5. Ghi lại provider/mechanism được triển khai ở từng môi trường.

### Bài B — Challenge/response

1. Tạo SaslClient và SaslServer với cùng mechanism.
2. Xử lý initial response nếu hasInitialResponse trả true.
3. Chuyển challenge/response byte arrays qua protocol adapter.
4. Lặp đến khi cả hai phía complete.
5. Kiểm tra authentication failure và timeout.

### Bài C — Callback và authorization

1. Viết CallbackHandler cho NameCallback/PasswordCallback.
2. Nạp credential từ secret store.
3. Không chuyển password thành String hoặc ghi log.
4. Xử lý AuthorizeCallback.
5. Từ chối authzid không được policy cho phép.

### Bài D — QOP và security layer

1. Yêu cầu QOP theo policy.
2. Đọc negotiated QOP sau khi complete.
3. Nếu auth-int/auth-conf, dùng wrap/unwrap.
4. Kiểm tra message lớn hơn raw send size.
5. Đảm bảo không gửi plaintext khi confidentiality là yêu cầu bắt buộc.

### Bài E — TLS và vận hành

1. Thiết lập TLS trước SASL.
2. Xác thực hostname server và trust chain.
3. Kiểm tra SCRAM-PLUS/channel binding nếu provider hỗ trợ.
4. Thử provider thiếu mechanism và xác minh fail closed.
5. Thêm timeout, rate limit, audit metadata và dispose.

**Tiêu chí hoàn thành:** chọn đúng provider/mechanism, trao đổi challenge/response theo framing protocol, quản lý credential qua callback, phân biệt authcid/authzid, kiểm tra QOP, dùng security layer đúng lúc và tích hợp SASL với TLS an toàn.

## 33. Ghi nhớ trọng tâm

- SASL là framework xác thực độc lập protocol; ứng dụng vẫn phải vận chuyển challenge/response.
- `Sasl.createSaslClient` và `createSaslServer` tìm provider hỗ trợ mechanism đã chọn.
- API SASL không bảo đảm mọi mechanism đều có sẵn; kiểm tra provider và allowlist trên runtime thực tế.
- `SaslClient` xử lý challenge bằng `evaluateChallenge`; `SaslServer` xử lý response bằng `evaluateResponse`.
- `hasInitialResponse` xác định client có response ban đầu trước challenge hay không.
- Authentication identity và authorization identity là hai khái niệm riêng.
- CallbackHandler cung cấp credential và quyết định authorization; xử lý callback không hỗ trợ bằng lỗi rõ ràng.
- QOP auth, auth-int, auth-conf lần lượt biểu thị authentication, integrity và confidentiality.
- Sau khi complete, kiểm tra QOP; dùng wrap/unwrap khi security layer được thương lượng.
- PLAIN chỉ dùng bên trong TLS đã xác thực; không gửi password trên transport không mã hóa.
- SCRAM, GSSAPI, EXTERNAL và OAUTHBEARER là các lựa chọn tùy provider/hạ tầng; không giả định chúng có sẵn trong JDK mặc định.
- Channel binding cần mechanism/provider và transport integration tương thích; không tự động có chỉ vì dùng TLS.
- Protocol adapter chịu trách nhiệm framing, timeout, giới hạn kích thước và success/failure.
- Tạo client/server riêng cho mỗi exchange và gọi dispose khi kết thúc.
- Kiểm tra authorization sau authentication; mechanism thành công không tự cấp quyền nghiệp vụ.
- `javax.security.sasl` là API chuẩn từ Java 5 và vẫn áp dụng trong Java hiện đại.

### Tài liệu tham khảo chuẩn

- [Java SE API — Sasl](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/Sasl.html)
- [Java SE API — SaslClient](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/SaslClient.html)
- [Java SE API — SaslServer](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/SaslServer.html)
- [Java SE API — CallbackHandler](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/security/auth/callback/CallbackHandler.html)
- [Java SE API — AuthorizeCallback](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/AuthorizeCallback.html)
- [RFC 4422 — Simple Authentication and Security Layer (SASL)](https://www.rfc-editor.org/rfc/rfc4422.html)
- [RFC 5802 — Salted Challenge Response Authentication Mechanism (SCRAM)](https://www.rfc-editor.org/rfc/rfc5802.html)
- [RFC 7677 — SCRAM-SHA-256 and SCRAM-SHA-256-PLUS](https://www.rfc-editor.org/rfc/rfc7677.html)
- [RFC 7628 — A Set of SASL Mechanisms for OAuth](https://www.rfc-editor.org/rfc/rfc7628.html)
