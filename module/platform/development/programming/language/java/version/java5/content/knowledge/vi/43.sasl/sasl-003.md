# Trao đổi challenge, response và trạng thái hoàn tất

## 1. SASL là một giao thức trao đổi có trạng thái

SASL (Simple Authentication and Security Layer) là framework chuẩn hóa cách ứng dụng thương lượng cơ chế xác thực và trao đổi dữ liệu xác thực qua một giao thức nền. SASL không tự định nghĩa một kiểu mật khẩu hay một thuật toán xác thực duy nhất. Nó cung cấp khung để client và server chọn mechanism, gửi challenge/response và xác định khi nào xác thực hoàn tất.

Một phiên SASL thường gồm:

1. Server công bố các mechanism được chấp nhận.
2. Client chọn một mechanism phù hợp với policy.
3. Client và server trao đổi các message challenge/response theo thứ tự mà mechanism yêu cầu.
4. Hai phía xác định trạng thái hoàn tất.
5. Server ánh xạ identity đã xác thực sang authorization identity.
6. Nếu thương lượng quality of protection phù hợp, hai phía có thể dùng security layer để bảo vệ dữ liệu sau xác thực.

Trong Java, package `javax.security.sasl` cung cấp API SASL từ Java 5. Các interface này vẫn được dùng trong Java hiện đại; mechanism cụ thể phụ thuộc provider và policy của ứng dụng.

## 2. Challenge và response là gì?

Challenge là dữ liệu một phía gửi để yêu cầu phía kia chứng minh khả năng xác thực. Response là dữ liệu trả lời challenge theo thuật toán của mechanism đã chọn.

Ví dụ khái niệm:

~~~text
Server -> Client: challenge-1
Client -> Server: response-1
Server -> Client: challenge-2
Client -> Server: response-2
Server -> Client: success / final challenge
Client -> Server: final response (nếu mechanism yêu cầu)
~~~

Số vòng trao đổi không cố định. Một mechanism có thể cần một lượt, nhiều lượt, hoặc có initial response từ client trước challenge đầu tiên của server. Một số mechanism còn có bước xác minh cuối từ server để client biết mình đang giao tiếp với server hợp lệ.

Không được giả định mọi SASL mechanism luôn có đúng một cặp challenge/response. Cấu trúc và nội dung message do mechanism quy định.

## 3. Challenge/response là byte opaque

Trong Java SASL API, challenge và response được biểu diễn bằng `byte[]`. Ứng dụng truyền nguyên byte array giữa client và server mà không tự phân tích cấu trúc mechanism.

Các nguyên tắc:

- Không tự chuyển byte[] thành String theo charset mặc định.
- Không trim, đổi encoding hoặc chuẩn hóa byte.
- Không tự nối nhiều token nếu protocol framing chưa quy định.
- Không ghi challenge/response chứa dữ liệu xác thực vào log.
- Không giả định payload là JSON, XML, Base64 hay chuỗi username/password.

Nếu giao thức nền là text, nó có thể yêu cầu encoding hoặc Base64 ở lớp framing. Việc encode/decode phải tuân theo giao thức nền, sau đó đưa đúng byte payload cho SASL engine.

## 4. Client và server có state machine riêng

Java định nghĩa hai interface:

- `SaslClient`: giữ trạng thái phía client và tạo response từ challenge.
- `SaslServer`: giữ trạng thái phía server và tạo challenge từ response.

Hai phía tiến triển độc lập nhưng phải tuân theo thứ tự message của giao thức nền. Client không tự kết luận đã xác thực thành công chỉ vì đã gửi response cuối. Server cũng không nên cấp quyền trước khi mechanism báo complete và authorization được chấp thuận.

Mỗi phiên kết nối cần instance client/server riêng. Không chia sẻ cùng một instance cho nhiều kết nối hoặc nhiều luồng trao đổi đồng thời.

## 5. Vai trò của SaslClient

Các phương thức quan trọng:

| API | Vai trò |
| --- | --- |
| `hasInitialResponse()` | Cho biết mechanism có initial response từ client hay không |
| `evaluateChallenge(byte[])` | Xử lý challenge và tạo response tiếp theo |
| `isComplete()` | Cho biết trao đổi phía client đã hoàn tất |
| `getMechanismName()` | Tên mechanism đang dùng |
| `getNegotiatedProperty(String)` | Đọc thuộc tính đã thương lượng |
| `wrap(byte[], int, int)` | Bảo vệ dữ liệu gửi đi nếu security layer được thương lượng |
| `unwrap(byte[], int, int)` | Giải bảo vệ dữ liệu nhận được |
| `dispose()` | Giải phóng trạng thái/tài nguyên của client |

`evaluateChallenge` có thể được gọi nhiều lần trong một phiên, theo state machine của mechanism. Gọi sau khi exchange đã complete hoặc truyền challenge sai thứ tự có thể gây SaslException hoặc lỗi trạng thái.

Theo hợp đồng API, `evaluateChallenge` trả `null` khi exchange phía client đã hoàn tất và không còn response cần gửi. Một `byte[0]` là token có độ dài zero; nó khác với `null` và adapter phải giữ đúng khác biệt này khi đóng gói message theo protocol nền.

## 6. Vai trò của SaslServer

Các phương thức quan trọng:

| API | Vai trò |
| --- | --- |
| `evaluateResponse(byte[])` | Xử lý response và tạo challenge kế tiếp nếu cần |
| `isComplete()` | Cho biết trao đổi phía server đã hoàn tất |
| `getMechanismName()` | Tên mechanism đã chọn |
| `getAuthorizationID()` | Authorization identity sau khi xác thực hoàn tất |
| `getNegotiatedProperty(String)` | Đọc thuộc tính đã thương lượng |
| `wrap(byte[], int, int)` | Bảo vệ dữ liệu gửi đi nếu security layer được thương lượng |
| `unwrap(byte[], int, int)` | Giải bảo vệ dữ liệu nhận được |
| `dispose()` | Giải phóng trạng thái/tài nguyên của server |

`evaluateResponse` trả về challenge để gửi lại client; theo hợp đồng API, nó trả `null` khi authentication exchange phía server đã hoàn tất và không còn challenge cần gửi. Ứng dụng vẫn nên kiểm tra `isComplete()`, thực hiện authorization và tuân thủ tín hiệu success/final data của protocol nền trước khi cấp session.

Tương tự phía client, challenge `byte[0]` là một challenge rỗng có thật, còn `null` từ API biểu thị không còn challenge vì server-side exchange đã complete. Không chuyển đổi hai trường hợp này thành cùng một trạng thái trong transport adapter.

## 7. Initial response không giống challenge đầu tiên

Một số mechanism cho phép client gửi dữ liệu ngay khi bắt đầu. `SaslClient.hasInitialResponse()` cho biết có bước này hay không.

Nếu trả true, ứng dụng gọi `evaluateChallenge(new byte[0])` để lấy initial response theo hợp đồng SASL API. Byte array rỗng trong trường hợp này là tín hiệu khởi tạo; nó không có nghĩa người dùng gửi một mật khẩu rỗng.

Nếu trả false, ứng dụng chờ challenge đầu tiên từ server rồi gọi evaluateChallenge với payload nhận được.

Không tự gửi initial response khi mechanism không yêu cầu. Giao thức nền cũng cần phân biệt “không có initial response” với “initial response có độ dài zero”; cách biểu diễn hai trường hợp phụ thuộc framing của protocol.

Ví dụ xử lý response tiếp theo ở client:

~~~java
byte[] response = client.evaluateChallenge(challenge);
if (response == null) {
    // Client-side exchange đã complete; không gửi token response mới.
} else {
    // Kể cả response.length == 0, đây vẫn là token rỗng cần encode
    // theo quy tắc framing của protocol nền.
    sendSaslToken(response);
}
~~~

Phía server áp dụng quy tắc tương tự với giá trị trả về của `evaluateResponse`: null có nghĩa server-side exchange complete; byte array rỗng vẫn là challenge rỗng cần được xử lý theo protocol.

## 8. Luồng trao đổi tổng quát

Pseudocode mô tả cách phối hợp hai engine:

~~~text
client = create SaslClient(mechanism, callbacks, properties)
server = create SaslServer(mechanism, callbacks, properties)

if client.hasInitialResponse:
    send client.evaluateChallenge(empty bytes) as initial response
else:
    wait for the initial challenge defined by the server mechanism/protocol

while client or server is not complete:
    deliver server challenge to client
    clientResponse = client.evaluateChallenge(challenge)
    send clientResponse to server

    serverChallenge = server.evaluateResponse(clientResponse)
    if serverChallenge exists:
        send serverChallenge to client

    process any mechanism-specific final token
    check client.isComplete and server.isComplete

if both sides are complete:
    continue with authorization and negotiated security policy
else:
    fail the authentication exchange
~~~

Đây là khung điều phối, không phải thuật toán wire protocol hoàn chỉnh. Một số protocol đóng gói initial response, challenge rỗng, final success và final data theo cách riêng. Adapter SASL phải tuân thủ đúng RFC/protocol nền đang triển khai.

## 9. Trạng thái complete có ý nghĩa gì?

`isComplete()` trả true khi engine đã hoàn tất phần trao đổi xác thực theo mechanism. Nó không tự chứng minh rằng ứng dụng đã cấp quyền truy cập.

Phân biệt ba trạng thái:

- Authentication exchange complete: SASL mechanism đã hoàn thành các bước của nó.
- Authorization accepted: server chấp nhận authorization identity được yêu cầu.
- Application session ready: ứng dụng đã hoàn thành policy bổ sung như role, tenant, account state và security layer.

Chỉ chuyển kết nối sang trạng thái authenticated/authorized khi server-side SASL complete và bước authorization của ứng dụng thành công. Client cũng nên chờ tín hiệu thành công cuối cùng theo protocol nền; không coi việc gửi response cuối là đủ.

## 10. Final challenge và final response

Một số mechanism cần server gửi token cuối sau khi nhận response của client. Token này có thể giúp client xác minh server đã tính cùng transcript/credential context và không bị giả mạo.

Ứng dụng phải chuyển final challenge qua `SaslClient.evaluateChallenge` ngay cả khi client đã gửi response trước đó. Client có thể trả về final response rỗng hoặc payload khác tùy mechanism; adapter phải tuân thủ protocol framing.

Không bỏ qua final token chỉ vì server-side isComplete đã true. Server và client có thể đạt complete ở các thời điểm khác nhau theo semantics của mechanism và protocol. Chỉ đánh dấu toàn bộ exchange thành công khi protocol nền đã xác nhận trạng thái cuối theo đúng hợp đồng.

## 11. Tạo SaslClient và SaslServer

Java dùng `Sasl` factory để tìm provider mechanism:

~~~java
Map<String, Object> properties = new HashMap<String, Object>();

SaslClient client = Sasl.createSaslClient(
        new String[] { "SCRAM-SHA-256" },
        authorizationId,
        protocol,
        serverName,
        properties,
        clientCallbackHandler);

if (client == null) {
    throw new SaslException("No client provider for requested mechanism");
}

SaslServer server = Sasl.createSaslServer(
        "SCRAM-SHA-256",
        protocol,
        serverName,
        properties,
        serverCallbackHandler);

if (server == null) {
    throw new SaslException("No server provider for requested mechanism");
}
~~~

Ví dụ minh họa một mechanism hiện đại nếu provider đã cài đặt hỗ trợ. Không phải mọi JDK mặc định đều cung cấp SCRAM-SHA-256; ứng dụng phải kiểm tra provider và phiên bản triển khai thực tế.

Factory có thể trả null nếu không có provider phù hợp. Đây là khác biệt với SaslException: null thường cho biết không tìm được mechanism implementation tương ứng; SaslException báo lỗi tạo engine hoặc cấu hình.

Các biến như `authorizationId`, `protocol`, `serverName` và hai CallbackHandler trong snippet là cấu hình do ứng dụng cung cấp. Phương thức gọi factory cần xử lý `SaslException` và không được fallback sang mechanism ngoài allow-list.

## 12. Chọn mechanism theo policy

Không chọn mechanism chỉ vì nó có trong danh sách server công bố. Client cần áp dụng policy tối thiểu:

- Chỉ chấp nhận mechanism đã được phê duyệt.
- Ưu tiên mechanism có khả năng chống replay và bảo vệ credential phù hợp.
- Xác minh server identity khi mechanism/protocol yêu cầu.
- Không hạ cấp sang cơ chế yếu hơn một cách im lặng.
- Dùng TLS đúng cách khi mechanism gửi credential dạng có thể đọc được trên đường truyền.
- Kiểm tra provider có thực sự triển khai mechanism và các thuộc tính cần thiết.

SCRAM-SHA-256 là một lựa chọn challenge-response hiện đại khi provider hỗ trợ. GSSAPI phù hợp môi trường Kerberos/SSO. EXTERNAL dùng identity đã được xác lập bởi lớp bảo mật ngoài như chứng thư client. PLAIN chỉ nên dùng qua TLS đã xác thực server và cấu hình đúng.

Tránh triển khai mới dựa trên các mechanism cũ hoặc yếu như DIGEST-MD5, CRAM-MD5 hay cơ chế không còn đáp ứng policy bảo mật hiện đại.

## 13. CallbackHandler cung cấp thông tin xác thực

Java SASL dùng `javax.security.auth.callback.CallbackHandler` để tách việc lấy credential khỏi cơ chế SASL. Provider có thể yêu cầu các callback như:

- `NameCallback`: tên đăng nhập.
- `PasswordCallback`: mật khẩu/secret.
- `RealmCallback` hoặc `RealmChoiceCallback`: realm trong cơ chế cần realm.
- `AuthorizeCallback`: server quyết định authentication identity có được phép dùng authorization identity yêu cầu hay không.

Callback cụ thể phụ thuộc mechanism. Không giả định mọi mechanism đều yêu cầu username/password; GSSAPI hoặc EXTERNAL có thể dựa trên credential/context khác.

CallbackHandler phải lấy credential từ kho an toàn, không hard-code mật khẩu trong source và không ghi password/token vào log. Xóa nội dung PasswordCallback sau khi provider không còn cần theo vòng đời API.

## 14. Authentication identity và authorization identity

Authentication identity (authcid) là danh tính mà client chứng minh trong quá trình SASL. Authorization identity (authzid) là danh tính mà client muốn được phép hành động thay mặt.

Hai giá trị có thể giống hoặc khác nhau. Server cần áp dụng policy để quyết định authcid có được phép sử dụng authzid đó không.

`AuthorizeCallback` cho phép server thực hiện quyết định này:

~~~java
public void handle(Callback[] callbacks)
        throws IOException, UnsupportedCallbackException {
    for (int i = 0; i < callbacks.length; i++) {
        if (callbacks[i] instanceof AuthorizeCallback) {
            AuthorizeCallback callback =
                    (AuthorizeCallback) callbacks[i];

            boolean allowed = authorizationPolicy.allows(
                    callback.getAuthenticationID(),
                    callback.getAuthorizationID());

            callback.setAuthorized(allowed);
            if (allowed) {
                callback.setAuthorizedID(
                        callback.getAuthorizationID());
            }
        } else {
            throw new UnsupportedCallbackException(callbacks[i]);
        }
    }
}
~~~

`SaslServer.getAuthorizationID()` chỉ nên được dùng sau khi authentication exchange complete và authorization được chấp thuận. Không dùng username do client gửi như bằng chứng authorization.

## 15. Thuộc tính được thương lượng: QOP

`Sasl.QOP` xác định quality of protection được thương lượng:

| Giá trị | Ý nghĩa |
| --- | --- |
| `auth` | Chỉ xác thực; không có integrity/confidentiality layer từ SASL |
| `auth-int` | Có integrity protection cho dữ liệu sau xác thực |
| `auth-conf` | Có integrity và confidentiality protection |

Ứng dụng có thể yêu cầu một tập QOP được chấp nhận qua properties khi tạo engine, nhưng kết quả thực tế phụ thuộc mechanism/provider và policy hai phía.

Sau khi complete, đọc negotiated property từ client/server và xác minh nó thuộc mức ứng dụng cho phép. Nếu ứng dụng yêu cầu auth-conf mà kết quả chỉ là auth, phải từ chối session thay vì tiếp tục truyền dữ liệu nhạy cảm.

Ví dụ kiểm tra phía client:

~~~java
String qop = (String) saslClient.getNegotiatedProperty(Sasl.QOP);
if (!"auth-conf".equals(qop)) {
    throw new SaslException("Required confidentiality was not negotiated");
}
~~~

Phía server cũng phải áp dụng policy tương ứng trước khi đánh dấu session sẵn sàng. Nếu protocol cho phép nhiều mức QOP, chọn danh sách chấp nhận ngay khi tạo engine và xác minh kết quả thực tế sau complete.

Không nhầm QOP auth với TLS. QOP auth không mã hóa traffic; nếu cần confidentiality, dùng TLS hoặc SASL auth-conf theo thiết kế đã được đánh giá.

## 16. Security layer: wrap và unwrap

Nếu QOP thương lượng là auth-int hoặc auth-conf, SASL mechanism có thể cung cấp security layer cho dữ liệu ứng dụng:

~~~java
byte[] protectedData = saslClient.wrap(
        message, 0, message.length);

byte[] plainData = saslClient.unwrap(
        receivedData, 0, receivedData.length);
~~~

Ở server dùng các phương thức tương ứng trên SaslServer. Chỉ gọi wrap/unwrap sau khi exchange complete và khi mechanism đã thương lượng security layer phù hợp.

Nếu QOP là auth, ứng dụng không được giả định wrap/unwrap sẽ cung cấp mã hóa hay integrity. Phải kiểm tra negotiated property trước khi gửi dữ liệu cần bảo vệ.

## 17. Framing dữ liệu sau SASL security layer

Kết quả wrap là byte array đã được bảo vệ. Protocol nền phải đóng khung các token này thành message có thể truyền qua socket/stream. Khi nhận, adapter lấy đúng một token đã framing rồi truyền vào unwrap.

Các nguyên tắc:

- Không gộp hoặc tách token tùy ý nếu framing không cho phép.
- Tôn trọng giới hạn kích thước token và negotiated buffer size.
- Xử lý partial network read/write ở lớp transport.
- Không đưa ciphertext SASL vào parser ứng dụng trước khi unwrap.
- Không bỏ qua lỗi integrity/decryption.

`Sasl.MAX_BUFFER` và `Sasl.RAW_SEND_SIZE` có thể cung cấp thông tin giới hạn buffer theo mechanism. Đây là thuộc tính cần kiểm tra sau thương lượng; ứng dụng vẫn cần hard limit riêng để tránh cấp phát không giới hạn.

## 18. TLS và channel binding

SASL thường chạy bên trong một protocol như LDAP, SMTP, IMAP, XMPP hoặc một giao thức ứng dụng riêng. TLS và SASL giải quyết các lớp khác nhau:

- TLS bảo vệ kênh transport, xác thực server theo chứng thư và mã hóa dữ liệu trên đường truyền.
- SASL xác thực client/application identity và có thể thương lượng security layer riêng.
- Channel binding, nếu mechanism hỗ trợ, ràng buộc xác thực SASL với kênh TLS cụ thể để giảm nguy cơ relay/MITM.

Không phải mọi SASL mechanism hoặc JDK provider đều hỗ trợ channel binding qua một property chuẩn chung. Cần kiểm tra cơ chế và provider cụ thể; không tự giả định chỉ bật TLS là đã có channel binding.

Nếu dùng PLAIN, phải xác thực danh tính server và thiết lập TLS trước khi gửi credential. Nếu dùng GSSAPI hoặc SCRAM mechanism có biến thể channel binding, tuân thủ đúng cấu hình của provider và protocol nền.

## 19. Lỗi và thất bại trong exchange

Các lỗi thường gặp:

| Tình huống | Xử lý |
| --- | --- |
| Không tìm thấy provider mechanism | Factory trả null; từ chối hoặc chọn mechanism khác theo policy |
| Sai challenge/response state | Hủy exchange, không tiếp tục bằng token cũ |
| Credential sai | Trả lỗi xác thực chung theo protocol |
| Server không chấp nhận authzid | Không cấp authorization |
| QOP thấp hơn policy | Từ chối session |
| Token malformed/quá lớn | Từ chối và giới hạn tài nguyên |
| SaslException | Đánh dấu exchange thất bại, cleanup |
| Transport EOF/timeout | Hủy exchange và giải phóng trạng thái |

Không retry cùng challenge/response trên một instance đã vào trạng thái lỗi. Tạo phiên mới theo policy, có rate limit và backoff; tránh để endpoint xác thực trở thành oracle tiết lộ credential hoặc account existence.

## 20. Timeout, giới hạn và chống replay

SASL exchange có thể cần nhiều vòng round-trip. Mỗi connection cần giới hạn:

- Thời gian tổng của authentication exchange.
- Thời gian chờ từng challenge/response.
- Kích thước tối đa của từng token.
- Số vòng trao đổi nếu protocol có thể giới hạn.
- Số phiên xác thực đồng thời.
- Số lần thất bại theo account, source hoặc connection.
- Bộ nhớ giữ state và credential callback.

Chống replay phụ thuộc mechanism và protocol. Chọn mechanism có nonce/challenge/transcript semantics phù hợp; không tự thêm nonce bên ngoài nếu không được chuẩn hóa. Không tái sử dụng response của một phiên cho phiên khác.

## 21. Cleanup và vòng đời engine

Sau khi thành công hoặc thất bại, giải phóng SASL engine:

~~~java
try {
    // Thực hiện challenge/response theo protocol.
    runAuthenticationExchange(client, server);
} finally {
    if (client != null) {
        client.dispose();
    }
    if (server != null) {
        server.dispose();
    }
}
~~~

Ví dụ minh họa cleanup; hai biến client/server chỉ xuất hiện nếu ứng dụng quản lý cả hai phía trong test harness. Trong production client và server thường nằm ở hai tiến trình khác nhau.

`dispose()` có thể ném `SaslException`; phương thức bao quanh cần khai báo hoặc xử lý lỗi cleanup. Nếu cả exchange lẫn dispose đều lỗi, giữ lỗi exchange làm nguyên nhân chính và ghi nhận lỗi cleanup riêng, tránh che mất lỗi ban đầu.

Không tái sử dụng SaslClient/SaslServer sau dispose. Mỗi kết nối cần instance mới và state riêng. Credential callback, byte array nhạy cảm và buffer tạm cần được giữ trong phạm vi ngắn nhất có thể; xóa nội dung có thể xóa được sau khi hoàn tất.

## 22. Logging và chẩn đoán an toàn

Log nên đủ để chẩn đoán nhưng không làm lộ thông tin xác thực:

Nên log:
- Mã request/connection đã được tạo riêng.
- Mechanism đã chọn.
- QOP được thương lượng.
- Kết quả thành công/thất bại ở mức tổng quát.
- Lý do provider/configuration không đáp ứng policy.
- Thời gian exchange và số vòng trao đổi.

Không log:
- Password, bearer token, secret key.
- Challenge/response payload.
- Raw credential callback.
- Token sau wrap/unwrap.
- Authorization data hoặc identity nếu policy phân loại là nhạy cảm.

Không trả stack trace, tên provider nội bộ hoặc chi tiết credential cho client. Dùng error code chung theo protocol và giữ diagnostic chi tiết trong log bảo vệ.

## 23. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Giả định mọi mechanism chỉ có một challenge | Sai state machine | Tuân thủ mechanism/protocol cụ thể |
| Bỏ qua initial response | Client/server lệch trạng thái | Kiểm tra hasInitialResponse |
| Coi byte[] là String | Hỏng payload hoặc lộ credential | Truyền byte nguyên vẹn |
| Coi response cuối là xác thực thành công | Bỏ qua final verification | Chờ complete và success theo protocol |
| Coi isComplete là authorization | Cấp quyền quá mức | Kiểm tra authzid/role/tenant riêng |
| Chia sẻ SaslClient giữa connection | Trộn state và race | Instance riêng cho từng phiên |
| Không kiểm tra provider trả null | NullPointerException hoặc fallback ngoài policy | Kiểm tra factory result |
| Chọn mechanism yếu để tương thích | Hạ mức bảo vệ | Allow-list mechanism hiện đại |
| Dùng PLAIN không có TLS | Credential có thể bị đọc trên đường truyền | Chỉ dùng qua TLS đã xác thực server |
| Bỏ qua QOP | Truyền dữ liệu không được bảo vệ như yêu cầu | Kiểm tra negotiated property |
| Gọi wrap/unwrap khi chưa complete | Sai trạng thái hoặc lỗi engine | Chỉ dùng sau thương lượng |
| Bỏ final challenge | Không xác minh server | Xử lý token cuối theo mechanism |
| Trả null từ callback tùy tiện | Provider không thể resolve credential/identity | Xử lý callback theo loại và policy |
| Không dispose engine | Giữ state/credential lâu hơn cần thiết | Cleanup trên mọi đường đi |
| Log challenge/response | Rò rỉ dữ liệu xác thực | Redact payload và credential |

## 24. Bài tập thực hành

**Bài tập 1 — Vẽ state machine.** Chọn một SASL mechanism hiện đại được provider hỗ trợ. Ghi rõ initial response, challenge, response và final token; đánh dấu thời điểm client/server isComplete.

**Bài tập 2 — API client/server.** Tạo SaslClient và SaslServer bằng Sasl factory trong test harness. Kiểm tra trường hợp provider không có mechanism và xử lý null.

**Bài tập 3 — Initial response.** Viết adapter kiểm tra hasInitialResponse. So sánh mechanism có và không có initial response; phân biệt byte array rỗng với không có message.

**Bài tập 4 — Final verification.** Mô phỏng server gửi final challenge. Đảm bảo client evaluateChallenge token cuối trước khi protocol báo thành công.

**Bài tập 5 — Authorization ID.** Dùng AuthorizeCallback để cho phép authcid dùng authzid theo policy. Test trường hợp bị từ chối và xác minh không tạo session được cấp quyền.

**Bài tập 6 — QOP.** Thương lượng auth, auth-int và auth-conf nếu provider hỗ trợ. Kiểm tra negotiated property và chỉ gọi wrap/unwrap khi security layer phù hợp.

**Bài tập 7 — Transport framing.** Đóng gói challenge/response byte[] vào framing của protocol test. Test partial read/write, token rỗng và token vượt giới hạn.

**Bài tập 8 — TLS policy.** Thử mechanism PLAIN chỉ sau khi TLS server identity đã được xác minh. Xác minh ứng dụng từ chối khi transport không an toàn.

**Bài tập 9 — Cleanup và timeout.** Mô phỏng timeout, credential sai và transport đóng giữa exchange. Xác minh dispose được gọi và state không được tái sử dụng.

**Bài tập 10 — Security logging.** Kiểm tra log không chứa password, challenge, response, token hoặc secret sau khi xác thực thất bại/thành công.

## 25. Ghi nhớ

- SASL là framework xác thực có trạng thái; số vòng challenge/response phụ thuộc mechanism và protocol nền.
- Challenge/response trong Java là byte[] opaque; không tự decode, trim hoặc ghi log payload.
- SaslClient xử lý challenge bằng evaluateChallenge; SaslServer xử lý response bằng evaluateResponse.
- hasInitialResponse quyết định có initial response; byte array rỗng không đồng nghĩa không có message.
- isComplete chỉ nói exchange đã hoàn tất; authorization và application session readiness là các bước riêng.
- Server phải kiểm tra authcid/authzid bằng policy, thường thông qua AuthorizeCallback.
- Chỉ dùng security layer wrap/unwrap sau khi exchange complete và QOP đã được xác minh.
- auth, auth-int và auth-conf có mức bảo vệ khác nhau; không giả định auth cung cấp mã hóa.
- TLS bảo vệ transport; channel binding phụ thuộc mechanism/provider và không phải property chung được mọi provider hỗ trợ.
- Chọn mechanism hiện đại theo allow-list/provider; tránh cơ chế cũ hoặc yếu trong triển khai mới.
- Giới hạn token, thời gian, số vòng và số phiên; cleanup bằng dispose trên cả success và failure.
- Package javax.security.sasl và các API client/server có từ Java 5 và vẫn áp dụng trong Java hiện đại.

