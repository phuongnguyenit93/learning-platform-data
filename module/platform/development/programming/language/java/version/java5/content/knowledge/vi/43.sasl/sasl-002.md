# Vai trò SaslClient và SaslServer

SASL (Simple Authentication and Security Layer) là framework để hai đầu kết nối thương lượng một cơ chế xác thực và trao đổi các token challenge-response. Trong Java, `SaslClient` đại diện cho phía khởi tạo xác thực: nó nhận challenge từ server và tạo response. `SaslServer` đại diện cho phía xác minh: nó nhận response, kiểm tra thông tin xác thực và có thể phát challenge tiếp theo. Khi cơ chế hoàn tất, hai phía có thể chỉ xác thực danh tính hoặc tiếp tục dùng security layer để bảo vệ dữ liệu ứng dụng.

SASL không tự mở socket, không tự đóng gói token theo framing của giao thức ứng dụng và cũng không thay thế TLS. Ứng dụng hoặc protocol adapter phải chuyển token giữa client/server, quyết định cơ chế được phép, cung cấp credential qua callback và xử lý dữ liệu sau xác thực. Các API `javax.security.sasl` được đưa vào Java 5 và vẫn còn dùng trong Java hiện đại.

Bài thuộc chương **SASL** của module `JAVA_VERSION_JAVA5`. Module hệ thống hóa các nền tảng Java 5 còn thiết thực hiện nay; bài tập trung vào vai trò của hai endpoint, vòng đời challenge-response, xác thực và ủy quyền, callback, QOP, security layer và các nguyên tắc triển khai an toàn.

## 1. SASL giải quyết việc gì?

Một ứng dụng client/server cần xác thực thường phải giải quyết nhiều vấn đề: chọn cơ chế xác thực, trao đổi challenge và response, kiểm tra credential, xác định người dùng được phép hành động dưới danh tính nào, và có thể bảo vệ dữ liệu sau khi xác thực.

SASL chuẩn hóa phần framework và hợp đồng API để các giao thức ứng dụng có thể dùng nhiều cơ chế xác thực qua cùng một mô hình. Cơ chế SASL cụ thể quyết định cách tạo token, thuật toán mật mã, số vòng trao đổi và khả năng cung cấp integrity/confidentiality.

SASL thường xuất hiện trong các giao thức client/server như mail, directory, messaging và database protocol. Ứng dụng cần chọn mechanism phù hợp với giao thức, danh tính, chính sách bảo mật và các provider đang cài đặt.

## 2. Hai vai trò đối xứng nhưng khác nhiệm vụ

| Thành phần | Vai trò | Công việc chính |
| --- | --- | --- |
| `SaslClient` | Endpoint khởi tạo xác thực | Nhận challenge, tạo response, theo dõi trạng thái client |
| `SaslServer` | Endpoint xác minh xác thực | Nhận response, kiểm tra credential, phát challenge tiếp theo |
| `SaslClientFactory` | Factory phía client | Tạo client cho một mechanism phù hợp |
| `SaslServerFactory` | Factory phía server | Tạo server cho mechanism được chọn |

Client không tự quyết định server có chấp nhận danh tính hay không. Server là phía đánh giá response theo mechanism và chính sách xác thực của hệ thống. Ngược lại, server không tự tạo response thay client; nó chỉ gửi challenge và xác minh các token nhận được.

## 3. Sơ đồ challenge-response

```text
Client application                         Server application
       |                                           |
       |---- đề xuất/chọn mechanism -------------->|
       |                                           |
       | SaslClient                                | SaslServer
       |                                           |
       |---- initial response (nếu có) ----------->|
       |                                           | evaluateResponse()
       |<---------------- challenge ---------------|
       | evaluateChallenge()                       |
       |                                           |
       |---------------- response ---------------->|
       |                                           | evaluateResponse()
       |<------------ challenge tiếp theo ---------|
       |              ...                          |
       |                                           |
       |<------ xác thực hoàn tất theo protocol --->|
       |                                           |
       |==== application data / security layer ====|
```

Số vòng không cố định. Một mechanism có thể có initial response, một hoặc nhiều challenge, final server token, hoặc không cần thêm challenge. Protocol adapter phải chuyển token cho đến khi cơ chế hoàn tất theo đúng state machine của nó.

## 4. SASL không thay thế protocol framing

`SaslClient` và `SaslServer` chỉ xử lý byte token. Chúng không quy định cách token được truyền qua TCP, TLS, WebSocket hay một protocol frame cụ thể.

Tầng giao thức phải tự quy định:

- Cách gửi tên mechanism và tập mechanism được hỗ trợ.
- Cách biểu diễn token rỗng, token null và độ dài token.
- Cách đóng khung token để bên nhận biết ranh giới thông điệp.
- Cách báo lỗi xác thực hoặc từ chối mechanism.
- Cách phân biệt token cuối cùng của handshake với application data.

Không nối các token thành một chuỗi văn bản tùy ý hoặc giả định mỗi lần đọc socket tương ứng đúng một token. TCP là byte stream; framing phải do protocol layer đảm nhiệm.

## 5. Tạo SaslClient bằng factory

Ứng dụng client thường gọi `Sasl.createSaslClient()` với danh sách mechanism được phép:

```java
String[] mechanisms = configuredMechanisms;
String authorizationId = requestedAuthorizationId;
String protocol = "example-protocol";
String serverName = expectedServerName;
Map<String, String> properties = new HashMap<String, String>();
CallbackHandler callbackHandler = clientCallbackHandler;

SaslClient client = Sasl.createSaslClient(
    mechanisms,
    authorizationId,
    protocol,
    serverName,
    properties,
    callbackHandler
);

if (client == null) {
    throw new SaslException("No supported client mechanism");
}
```

`Sasl.createSaslClient()` tìm factory từ các provider SASL đã cài đặt và tạo client cho mechanism phù hợp trong danh sách. Kết quả `null` có nghĩa không tìm được factory tương thích; ứng dụng cần báo lỗi cấu hình hoặc thương lượng lại theo chính sách protocol.

Danh sách mechanism nên được sắp theo thứ tự ưu tiên của client. Server vẫn phải kiểm tra và chọn mechanism từ allowlist của mình; thứ tự client gửi không thể ghi đè chính sách server.

`protocol` và `serverName` là thông tin ngữ cảnh được mechanism dùng khi cần, ví dụ xác định dịch vụ và máy chủ đích. Chúng không phải địa chỉ socket và không thay thế kiểm tra danh tính server ở tầng TLS hoặc cơ chế xác thực tương ứng.

## 6. Tạo SaslServer cho mechanism đã chọn

Phía server tạo `SaslServer` với mechanism mà protocol đã chọn:

```java
String mechanism = selectedMechanism;
String protocol = "example-protocol";
String serverName = configuredServiceName;
Map<String, String> properties = new HashMap<String, String>();
CallbackHandler callbackHandler = serverCallbackHandler;

SaslServer server = Sasl.createSaslServer(
    mechanism,
    protocol,
    serverName,
    properties,
    callbackHandler
);

if (server == null) {
    throw new SaslException("No server factory for mechanism");
}
```

`Sasl.createSaslServer()` trả về `null` nếu không có provider/factory hỗ trợ mechanism yêu cầu. Server phải kiểm tra mechanism nằm trong allowlist và được phép theo chính sách trước khi tạo instance.

Không chọn mechanism chỉ vì client đề xuất. Server phải quyết định mechanism được chấp nhận dựa trên mức bảo vệ, khả năng provider, danh tính, thuật toán và chính sách triển khai.

## 7. Factory và provider discovery

`SaslClientFactory` và `SaslServerFactory` là SPI để provider cung cấp cơ chế SASL. `Sasl` có thể tìm các factory thông qua cơ chế provider của Java Security.

Các API khám phá:

- `Sasl.getSaslClientFactories()` liệt kê client factory đã đăng ký.
- `Sasl.getSaslServerFactories()` liệt kê server factory đã đăng ký.
- `Sasl.createSaslClient()` tạo client từ các factory phù hợp.
- `Sasl.createSaslServer()` tạo server cho mechanism cụ thể.

Việc một tên mechanism xuất hiện trong cấu hình ứng dụng không bảo đảm runtime có provider hỗ trợ. Cần kiểm tra provider trong môi trường triển khai và kiểm thử cùng phiên bản JDK/thư viện thực tế.

## 8. Cơ chế SASL và lựa chọn mechanism

Mechanism là phần định nghĩa giao thức xác thực cụ thể: cách tạo challenge, tính response, xác minh secret, bảo vệ chống replay và có thể tạo security layer.

Khi chọn mechanism, đánh giá:

- Cơ chế có được tiêu chuẩn hiện hành và chính sách tổ chức chấp nhận không?
- Provider client và server có hỗ trợ cùng mechanism không?
- Cơ chế có đáp ứng yêu cầu mutual authentication không?
- Cơ chế có hỗ trợ QOP cần thiết không?
- Cơ chế có phụ thuộc TLS, Kerberos, credential store hoặc cấu hình ngoài nào không?
- Cách quản lý key/secret, rotation và thu hồi credential ra sao?

Không dùng mechanism yếu hoặc đã lỗi thời chỉ vì nó có sẵn trên một runtime cũ. Danh sách mechanism phải được cấu hình rõ, kiểm thử định kỳ và cập nhật theo tiêu chuẩn bảo mật hiện hành.

## 9. Initial response của SaslClient

Một số mechanism cần client gửi token đầu tiên trước khi server gửi challenge. Kiểm tra `hasInitialResponse()`:

```java
if (client.hasInitialResponse()) {
    byte[] initialResponse = client.evaluateChallenge(new byte[0]);
    if (initialResponse != null) {
        sendSaslToken(initialResponse);
    }
}
```

Nếu `hasInitialResponse()` trả false, client chờ challenge đầu tiên từ server. Nếu trả true, protocol adapter lấy initial response bằng cách gọi `evaluateChallenge()` với challenge rỗng theo hợp đồng API.

Hãy phân biệt mảng byte có độ dài zero với giá trị `null`. Một token rỗng vẫn có thể là thông điệp hợp lệ; protocol framing phải giữ được khác biệt giữa token rỗng, không có token và trạng thái kết thúc.

## 10. Client xử lý challenge bằng evaluateChallenge()

Khi nhận challenge từ server, client chuyển token vào `evaluateChallenge()`:

```java
byte[] response = client.evaluateChallenge(challenge);
if (response != null) {
    sendSaslToken(response);
}
```

Method cập nhật trạng thái nội bộ của mechanism và trả response cần gửi lại. Nó có thể trả `null` nếu mechanism không cần gửi response ở bước đó; protocol adapter phải xử lý theo framing của giao thức và state machine, không tự biến null thành chuỗi rỗng.

Không tự diễn giải nội dung challenge hoặc tính response bên ngoài mechanism. Làm vậy sẽ phá vỡ tính đóng gói của provider và dễ tạo lỗi mật mã.

## 11. Server xử lý response bằng evaluateResponse()

Server đưa token client gửi vào `evaluateResponse()`:

```java
byte[] nextChallenge = server.evaluateResponse(response);
if (nextChallenge != null) {
    sendSaslToken(nextChallenge);
}
```

Method kiểm tra response theo cơ chế SASL và có thể trả challenge tiếp theo. Nếu trả `null`, không có challenge cần gửi ở bước đó; điều này không tự động có nghĩa handshake đã hoàn tất. Kiểm tra `server.isComplete()` để biết trạng thái xác thực.

Không chấp nhận danh tính chỉ vì method không ném exception. Ứng dụng phải xác nhận trạng thái hoàn tất và lấy authorization identity sau khi cơ chế hoàn tất.

## 12. Theo dõi isComplete() ở cả hai phía

`SaslClient.isComplete()` và `SaslServer.isComplete()` cho biết quá trình xác thực của từng endpoint đã hoàn tất hay chưa.

Client và server có thể chuyển sang complete ở những thời điểm khác nhau vì mechanism có thể cần final token từ một phía. Protocol adapter phải chuyển final challenge/response theo cơ chế và chỉ chuyển sang application protocol khi trạng thái hai phía cùng đáp ứng điều kiện hoàn tất.

Không dừng trao đổi chỉ vì một bên đã complete nếu mechanism còn yêu cầu final token hoặc protocol cần xác nhận kết quả ở phía kia. Ngược lại, không tiếp tục gọi evaluate method sau khi mechanism đã hoàn tất.

## 13. Authentication identity và authorization identity

SASL phân biệt hai danh tính:

- **Authentication identity (authcid)**: tài khoản hoặc principal chứng minh credential của mình.
- **Authorization identity (authzid)**: danh tính mà client muốn được phép đại diện sau khi xác thực.

Client truyền authorization ID vào factory khi tạo `SaslClient`. Giá trị `null` thường yêu cầu dùng authentication identity làm authorization identity. Chuỗi rỗng là một giá trị riêng; không tự đồng nhất nó với `null` mà phải theo quy ước của mechanism và protocol.

Server chỉ chấp nhận authzid nếu chính sách cho phép authcid đại diện cho danh tính đó. Không tự động coi một authcid hợp lệ có quyền truy cập mọi authzid. Đây là ranh giới quan trọng giữa xác thực và phân quyền.

## 14. Lấy danh tính sau khi xác thực

Sau khi `SaslServer.isComplete()` trả true, server có thể lấy authorization identity:

```java
if (!server.isComplete()) {
    throw new SaslException("SASL exchange is incomplete");
}

String authorizationId = server.getAuthorizationID();
authorizeApplicationAccess(authorizationId);
```

`SaslClient` không có method `getAuthorizationID()`. Client chỉ biết authorization ID mà ứng dụng đã yêu cầu khi tạo instance; giá trị được yêu cầu không phải bằng chứng server đã chấp thuận. Phía server lấy danh tính được ủy quyền bằng `SaslServer.getAuthorizationID()` sau khi `isComplete()` trả về true, rồi áp dụng authorization policy của ứng dụng.

Authorization ID là đầu vào cho chính sách ứng dụng: kiểm tra role, tenant, scope, ACL hoặc quyền trên tài nguyên. Xác thực SASL thành công không đồng nghĩa người dùng có quyền thực hiện mọi thao tác.

## 15. CallbackHandler giữ credential ngoài protocol code

SASL dùng `CallbackHandler` để mechanism yêu cầu thông tin cần thiết từ ứng dụng. Callback phổ biến tùy mechanism:

| Callback | Mục đích |
| --- | --- |
| `NameCallback` | Lấy username hoặc authentication identity |
| `PasswordCallback` | Lấy password/secret khi mechanism cần |
| `RealmCallback` | Lấy realm mặc định hoặc được yêu cầu |
| `RealmChoiceCallback` | Chọn một realm trong danh sách |
| `AuthorizeCallback` | Kiểm tra authcid có được phép dùng authzid không |

Không phải mechanism nào cũng dùng tất cả callback. `CallbackHandler` phải xử lý đúng loại callback mà provider yêu cầu và từ chối callback không được hỗ trợ thay vì trả dữ liệu giả.

## 16. Callback phía client

Client callback thường lấy tên đăng nhập, secret và realm từ credential store hoặc cơ chế đăng nhập của ứng dụng:

```java
public void handle(Callback[] callbacks)
        throws IOException, UnsupportedCallbackException {
    for (int i = 0; i < callbacks.length; i++) {
        Callback callback = callbacks[i];

        if (callback instanceof NameCallback) {
            ((NameCallback) callback).setName(loadUserName());
        } else if (callback instanceof PasswordCallback) {
            char[] password = loadPassword();
            ((PasswordCallback) callback).setPassword(password);
            Arrays.fill(password, (char) 0);
        } else {
            throw new UnsupportedCallbackException(callback);
        }
    }
}
```

Đây là skeleton minh họa. `PasswordCallback.setPassword()` lưu một bản sao của mảng ký tự, vì vậy có thể xóa mảng nguồn ngay sau khi gọi method này. Bản sao nội bộ của callback vẫn cần được xóa bằng `PasswordCallback.clearPassword()` sau khi mechanism đã đọc xong. Callback handler có thể giữ tham chiếu tới PasswordCallback được cấp trong lần gọi SASL hiện tại và cung cấp bước cleanup sau khi lời gọi `evaluateChallenge()` hoặc `evaluateResponse()` tương ứng trả về; không gọi `clearPassword()` ngay bên trong `handle()` trước khi provider đọc callback. Trong code production, xử lý trường hợp credential store không trả password, tránh để nhiều bản sao secret tồn tại lâu và không ghi password, token hoặc challenge nhạy cảm vào log.

## 17. Callback phía server và kiểm tra ủy quyền

Server callback có thể tra cứu credential verifier, kiểm tra realm và xác nhận quyền đại diện:

```java
if (callback instanceof AuthorizeCallback) {
    AuthorizeCallback authorize = (AuthorizeCallback) callback;
    String authcid = authorize.getAuthenticationID();
    String authzid = authorize.getAuthorizationID();

    boolean allowed = authorizationService
        .mayActAs(authcid, authzid);

    authorize.setAuthorized(allowed);
    if (allowed) {
        authorize.setAuthorizedID(authzid);
    }
}
```

Trong ứng dụng thật, không lưu mật khẩu dạng rõ để so sánh trực tiếp. Chọn cơ chế lưu credential phù hợp với mechanism, dùng secret verifier an toàn và áp dụng chính sách khóa tài khoản, rate limit, rotation và audit.

Nếu callback không chấp nhận authzid, server phải từ chối authorization. Không tự đổi sang một tài khoản đặc quyền hoặc bỏ qua callback để handshake tiếp tục.

## 18. Properties điều khiển chính sách SASL

Tham số `props` truyền vào factory giúp ứng dụng yêu cầu mức bảo vệ hoặc giới hạn cơ chế. Các key chuẩn thường dùng:

| Property | Ý nghĩa |
| --- | --- |
| `Sasl.QOP` | Quality of Protection được chấp nhận, như `auth`, `auth-int`, `auth-conf` |
| `Sasl.SERVER_AUTH` | Client yêu cầu xác thực server khi mechanism hỗ trợ |
| `Sasl.POLICY_NOPLAINTEXT` | Loại mechanism dễ bị tấn công thụ động đơn giản, chẳng hạn cơ chế để lộ password |
| `Sasl.POLICY_NOANONYMOUS` | Loại mechanism anonymous |
| `Sasl.MAX_BUFFER` | Giới hạn buffer nhận cho security layer nếu mechanism hỗ trợ |
| `Sasl.RAW_SEND_SIZE` | Giới hạn kích thước dữ liệu thô gửi trong security layer |

Provider và mechanism có thể hỗ trợ tập property khác nhau. Không giả định mọi mechanism hiểu mọi property; kiểm tra tài liệu provider và xác minh negotiated properties sau khi hoàn tất.

## 19. QOP: auth, auth-int và auth-conf

QOP mô tả mức bảo vệ dữ liệu sau xác thực:

| QOP | Bảo vệ | Ý nghĩa |
| --- | --- | --- |
| `auth` | Xác thực | Xác thực danh tính; không cung cấp integrity/confidentiality cho application data qua SASL layer |
| `auth-int` | Integrity | Phát hiện dữ liệu bị sửa đổi |
| `auth-conf` | Confidentiality và integrity | Mã hóa và kiểm tra tính toàn vẹn dữ liệu |

Client và server có thể đưa ra danh sách QOP ưu tiên, nhưng kết quả cuối do mechanism/provider thương lượng. Nếu ứng dụng yêu cầu confidentiality, phải kiểm tra negotiated QOP là `auth-conf`; không suy luận từ việc authentication thành công.

## 20. Kiểm tra negotiated properties

Sau khi client/server hoàn tất, đọc QOP đã thương lượng:

```java
if (!client.isComplete()) {
    throw new SaslException("Client exchange is incomplete");
}

Object qopValue = client.getNegotiatedProperty(Sasl.QOP);
String qop = qopValue == null ? null : qopValue.toString();

if (!"auth-conf".equals(qop)) {
    throw new SaslException("Confidentiality is required");
}
```

Phía server cũng nên kiểm tra negotiated property theo chính sách của nó. Nếu client yêu cầu `auth-conf` nhưng kết quả chỉ là `auth` hoặc `auth-int`, phải từ chối kết nối nếu confidentiality là bắt buộc.

Không giả định giá trị property có sẵn trước khi `isComplete()` trả true. Trước thời điểm đó, mechanism chưa hoàn tất thương lượng.

## 21. wrap() và unwrap() khi có security layer

Nếu QOP thương lượng là `auth-int` hoặc `auth-conf`, application data phải đi qua security layer của SASL:

```java
byte[] protectedData = client.wrap(
    plainData, 0, plainData.length
);
sendApplicationFrame(protectedData);

byte[] plainReceived = client.unwrap(
    protectedFrame, 0, protectedFrame.length
);
processApplicationData(plainReceived);
```

Phía server dùng `SaslServer.wrap()` và `SaslServer.unwrap()` tương ứng. Chỉ gọi các method này sau khi xác thực hoàn tất và mechanism đã thương lượng security layer. Nếu QOP là `auth`, truyền application data theo transport/protocol bình thường; không giả định `wrap()`/`unwrap()` luôn khả dụng.

Token SASL handshake và dữ liệu application được bảo vệ là hai loại thông điệp khác nhau. Protocol adapter phải biết trạng thái để không đưa application frame vào `evaluateChallenge()` hoặc nhầm challenge cuối thành dữ liệu ứng dụng.

## 22. Phân biệt SASL security layer và TLS

TLS bảo vệ kênh truyền ở tầng transport: mã hóa, integrity và thường xác thực server bằng certificate. SASL thực hiện xác thực theo mechanism và có thể cung cấp security layer ở tầng ứng dụng.

| Khả năng | TLS | SASL |
| --- | --- | --- |
| Bảo vệ transport | Có | Không tự tạo transport |
| Xác thực server | Thường qua certificate và hostname validation | Có nếu mechanism hỗ trợ và được yêu cầu |
| Xác thực user/service | Không phải mục tiêu chính của TLS server certificate | Là mục tiêu chính của SASL |
| Integrity/confidentiality application data | Bảo vệ toàn bộ kênh TLS | Chỉ khi QOP/security layer tương ứng được thương lượng |

SASL không thay thế TLS khi cần bảo vệ toàn bộ kết nối, bảo vệ metadata transport hoặc xác minh server bằng PKI. Một số mechanism không tạo security layer; khi đó TLS thường là lớp bảo vệ phù hợp. Nếu dùng cả hai, xác định rõ lớp nào chịu trách nhiệm cho từng thuộc tính bảo mật.

## 23. Xử lý lỗi và từ chối xác thực

Các lỗi có thể xảy ra ở nhiều giai đoạn:

- Không có provider hoặc factory phù hợp.
- Mechanism không được server cho phép.
- Callback không lấy được credential.
- Response sai hoặc challenge không hợp lệ.
- Authentication thành công nhưng authorization bị từ chối.
- QOP thương lượng không đáp ứng chính sách.
- Token vượt giới hạn hoặc framing sai.
- Peer ngắt kết nối giữa handshake.

Không tiết lộ chi tiết nội bộ như username tồn tại hay không, password đúng một phần, verifier hoặc nội dung challenge. Trả lỗi protocol phù hợp và ghi log bảo mật ở mức đủ điều tra nhưng không chứa secret.

## 24. Dispose và vòng đời instance

Sau khi kết thúc handshake hoặc khi có lỗi, gọi `dispose()` để mechanism giải phóng tài nguyên:

```java
try {
    // Chạy challenge-response và application exchange.
} finally {
    if (client != null) {
        client.dispose();
    }
}
```

Phía server gọi `server.dispose()` tương tự. Đảm bảo dispose cả khi handshake thất bại, timeout hoặc peer đóng kết nối. Không tái sử dụng một instance đã dispose cho một phiên xác thực khác; tạo instance mới cho mỗi exchange.

## 25. Không chia sẻ instance giữa nhiều kết nối

`SaslClient` và `SaslServer` chứa trạng thái của một phiên challenge-response, bao gồm bước hiện tại, negotiated properties và trạng thái security layer. Thiết kế mỗi instance cho một phiên kết nối; không dùng chung một client/server object cho nhiều người dùng hoặc nhiều socket đồng thời.

Tách factory/provider (có thể được dùng để tạo instance) khỏi instance xác thực (gắn với một phiên cụ thể). Đồng bộ hóa tùy tiện quanh một instance dùng chung không thay thế được thiết kế lifecycle riêng cho từng kết nối.

## 26. Ví dụ state machine ở mức protocol adapter

Một protocol adapter có thể tổ chức vòng trao đổi như sau:

```text
1. Server kiểm tra mechanism trong allowlist và tạo SaslServer.
2. Client tạo SaslClient từ danh sách mechanism được phép.
3. Nếu client.hasInitialResponse(), client tạo token ban đầu và gửi.
4. Server nhận token, gọi evaluateResponse(), gửi challenge nếu có.
5. Client nhận challenge, gọi evaluateChallenge(), gửi response nếu có.
6. Lặp bước 4-5 theo framing và state machine của protocol.
7. Chuyển final token nếu mechanism yêu cầu.
8. Xác nhận client.isComplete() và server.isComplete().
9. Kiểm tra authorization ID và negotiated QOP ở hai phía.
10. Chuyển sang application data; wrap/unwrap nếu có security layer.
11. Dispose instance khi phiên kết thúc.
```

Đây là trình tự khái quát, không phải một vòng lặp byte-for-byte dùng được cho mọi mechanism. Một số protocol có thông điệp success riêng hoặc biểu diễn token cuối theo quy tắc riêng; adapter phải tuân theo đặc tả protocol và mechanism.

## 27. Cấu hình QOP và chính sách client

Ví dụ client yêu cầu confidentiality, yêu cầu xác thực server và loại mechanism anonymous/plaintext theo chính sách:

```java
Map<String, String> properties = new HashMap<String, String>();
properties.put(Sasl.QOP, "auth-conf");
properties.put(Sasl.SERVER_AUTH, "true");
properties.put(Sasl.POLICY_NOANONYMOUS, "true");
properties.put(Sasl.POLICY_NOPLAINTEXT, "true");
```

Ví dụ chỉ cho phép `auth-conf` vì confidentiality là yêu cầu bắt buộc. Nếu nghiệp vụ cho phép fallback, có thể cấu hình danh sách QOP theo thứ tự ưu tiên; sau handshake vẫn phải kiểm tra negotiated QOP và từ chối phiên nếu kết quả thấp hơn chính sách.

`POLICY_NOPLAINTEXT` là chính sách lọc mechanism theo đặc tính của mechanism; nó không thay thế TLS và không bảo đảm mọi credential/token khác đều được mã hóa trên transport. Khi cơ chế không cung cấp confidentiality, dùng TLS nếu cần bảo vệ kênh.

## 28. Kiểm thử hai phía và token exchange

Một test SASL cần kiểm tra cả client lẫn server bằng cùng provider/mechanism:

1. Tạo `SaslClient` với mechanism được cấu hình.
2. Tạo `SaslServer` cho đúng mechanism.
3. Gửi initial response nếu client có.
4. Chuyển từng token giữa `evaluateChallenge()` và `evaluateResponse()`.
5. Xác nhận cả hai phía hoàn tất theo giao thức.
6. Kiểm tra authorization ID và negotiated QOP.
7. Nếu QOP có security layer, kiểm tra round-trip `wrap()`/`unwrap()`.
8. Dispose cả hai instance trong mọi nhánh kết thúc.

Không chỉ mock `SaslClient` hoặc `SaslServer` rồi khẳng định cơ chế xác thực hoạt động. Cần integration test với provider thực tế, credential test và protocol framing thực tế.

## 29. Kiểm thử lỗi và giới hạn token

Ngoài happy path, test cần bao gồm:

- Mechanism không được provider hỗ trợ.
- Server từ chối mechanism nằm ngoài allowlist.
- Sai password hoặc credential verifier.
- Callback nhận loại callback không hỗ trợ.
- Authcid hợp lệ nhưng authzid không được phép.
- Token sai thứ tự, token bị lặp hoặc token không hợp lệ.
- Token vượt giới hạn kích thước protocol.
- Peer đóng kết nối giữa các vòng challenge-response.
- QOP thương lượng thấp hơn yêu cầu.
- Security layer phát hiện dữ liệu bị sửa hoặc token không hợp lệ.

Giới hạn kích thước token trước khi cấp phát buffer lớn. Không để một peer chưa xác thực buộc server giữ lượng bộ nhớ không giới hạn bằng cách gửi token khổng lồ hoặc kéo dài handshake vô hạn. Đặt timeout và giới hạn số vòng theo protocol/mechanism nếu phù hợp.

## 30. Cách ghi log và quan sát vận hành

Log vận hành nên giúp xác định cơ chế và kết quả mà không làm lộ bí mật:

- Ghi mechanism đã chọn, protocol/service name và thời gian handshake.
- Ghi kết quả success/failure và nhóm nguyên nhân đã chuẩn hóa.
- Ghi QOP đã thương lượng và authorization ID theo chính sách dữ liệu.
- Ghi số vòng/token size nếu hữu ích, không ghi nội dung token.
- Không log password, challenge-response, credential verifier hoặc key material.
- Theo dõi tỷ lệ lỗi theo mechanism/provider và timeout.

Không phản hồi lỗi chi tiết giúp kẻ tấn công phân biệt tài khoản không tồn tại với password sai. Có thể ghi chi tiết hơn ở log nội bộ có kiểm soát nhưng vẫn phải loại bỏ secret và hạn chế quyền truy cập.

## 31. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ SASL tự mở socket | Không có nơi truyền token | Protocol adapter vận chuyển và đóng khung token |
| Nghĩ server tự chọn mọi thứ an toàn | Client có thể ép cơ chế yếu nếu server không lọc | Server dùng allowlist và policy |
| Coi `evaluateResponse()` trả null là complete | Bỏ qua final token hoặc state | Kiểm tra `isComplete()` và protocol state |
| Chỉ kiểm tra client complete | Server có thể chưa xác minh xong | Theo dõi cả hai phía và final exchange |
| Nhầm authcid với authzid | Cấp quyền đại diện sai | Xác minh authorization riêng |
| Không xử lý callback | Không lấy credential hoặc bỏ qua kiểm tra quyền | Triển khai CallbackHandler theo mechanism |
| Ghi secret/token vào log | Lộ credential hoặc dữ liệu xác thực | Log metadata đã lọc |
| Nghĩ QOP auth nghĩa là đã mã hóa | Application data có thể không được bảo vệ | Kiểm tra negotiated QOP |
| Gọi wrap/unwrap trước khi complete | Security layer chưa sẵn sàng | Chỉ dùng sau handshake và khi QOP hỗ trợ |
| Dùng SASL thay TLS cho mọi dữ liệu | Có thể không bảo vệ toàn bộ transport | Kết hợp TLS theo yêu cầu |
| Dùng chung instance cho nhiều socket | Trộn state giữa các phiên | Một instance cho mỗi exchange |
| Không dispose khi lỗi | Giữ tài nguyên hoặc secret lâu hơn cần thiết | Dispose trong cleanup |

## 32. Bài thực hành

### Bài 1: Vai trò client

**Câu hỏi:** `SaslClient.evaluateChallenge()` nhận gì và trả gì?

**Đáp án:** Nhận challenge byte từ server và trả response byte mà client cần gửi lại, hoặc null nếu bước đó không cần response.

### Bài 2: Vai trò server

**Câu hỏi:** `SaslServer.evaluateResponse()` có thể trả null. Có thể kết luận xác thực hoàn tất không?

**Đáp án:** Không. Kiểm tra `SaslServer.isComplete()` và trạng thái protocol; null chỉ nói rằng bước hiện tại không có challenge cần gửi.

### Bài 3: Hai danh tính

**Câu hỏi:** Authentication ID và authorization ID khác nhau thế nào?

**Đáp án:** Authentication ID chứng minh credential; authorization ID là danh tính mà client muốn đại diện. Server phải kiểm tra quyền đại diện.

### Bài 4: QOP

**Câu hỏi:** QOP `auth` có mã hóa application data bằng SASL không?

**Đáp án:** Không. Nó chỉ xác thực; muốn integrity/confidentiality qua SASL layer cần `auth-int` hoặc `auth-conf`.

### Bài 5: Provider

**Câu hỏi:** `Sasl.createSaslServer()` trả null. Nguyên nhân thường gặp?

**Đáp án:** Không có server factory/provider hỗ trợ mechanism được yêu cầu trong runtime hiện tại.

### Bài 6: Vòng đời

**Câu hỏi:** Có thể dùng lại một `SaslClient` sau khi dispose cho kết nối tiếp theo không?

**Đáp án:** Không. Tạo instance mới cho mỗi phiên xác thực và dispose instance cũ khi kết thúc.

## 33. Quy tắc áp dụng trong Java hiện đại

1. Dùng `SaslClient` ở phía khởi tạo xác thực và `SaslServer` ở phía xác minh.
2. Để factory/provider tạo instance; kiểm tra trường hợp không có provider phù hợp.
3. Để server quyết định mechanism trong allowlist theo chính sách bảo mật.
4. Để protocol adapter chịu trách nhiệm framing, vận chuyển token và final success message.
5. Dùng `hasInitialResponse()`, `evaluateChallenge()`, `evaluateResponse()` và `isComplete()` theo state machine.
6. Phân biệt authentication identity với authorization identity; kiểm tra quyền đại diện ở server.
7. Dùng `CallbackHandler` để lấy credential và kiểm tra authorization; không hardcode secret.
8. Kiểm tra negotiated QOP trước khi chuyển sang application data.
9. Chỉ gọi `wrap()`/`unwrap()` khi security layer đã được thương lượng và hoàn tất.
10. Dùng TLS khi cần bảo vệ toàn bộ transport hoặc mechanism không cung cấp confidentiality.
11. Giới hạn token, số vòng và thời gian handshake; không log secret/token.
12. Dispose mỗi instance và tạo instance riêng cho từng kết nối.

`SaslClient` và `SaslServer` là hai nửa của cùng một cơ chế xác thực. Client tạo response theo challenge, server xác minh và điều phối kết quả; protocol adapter kết nối hai phía và quản lý framing. Khi tách rõ authentication, authorization, QOP và TLS, ứng dụng Java có thể dùng SASL đúng vai trò, kiểm soát mechanism và tránh nhầm lẫn giữa xác thực thành công với một kênh truyền đã được mã hóa.

## Tài liệu API tham khảo

- [SaslClient — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/SaslClient.html)
- [SaslServer — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/SaslServer.html)
- [Sasl — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/Sasl.html)
- [CallbackHandler — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/security/auth/callback/CallbackHandler.html)
- [AuthorizeCallback — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/AuthorizeCallback.html)
