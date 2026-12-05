# Giải phóng ngữ cảnh bằng dispose và xử lý lỗi xác thực

## 1. Vì sao SASL cần quản lý vòng đời rõ ràng?

SASL (Simple Authentication and Security Layer) là framework để ứng dụng thương lượng cơ chế xác thực và, tùy cơ chế cùng chất lượng bảo vệ được chọn, thiết lập lớp bảo vệ dữ liệu sau xác thực. Java cung cấp API SASL trong package javax.security.sasl từ Java 5.

Hai interface cốt lõi là:

- SaslClient: giữ trạng thái xác thực phía client, xử lý challenge từ server và tạo response.
- SaslServer: giữ trạng thái xác thực phía server, xử lý response từ client và tạo challenge tiếp theo.

Cả hai đều có phương thức dispose(). Phương thức này cho phép implementation giải phóng tài nguyên và thông tin nhạy cảm mà cơ chế SASL đang giữ. Nếu không giải phóng đúng lúc, ứng dụng có thể giữ lại buffer, state của mechanism, credential tạm thời hoặc tài nguyên nội bộ lâu hơn cần thiết.

Bài thuộc chương **SASL** của module **JAVA_VERSION_JAVA5**. Nội dung tập trung vào vòng đời SaslClient/SaslServer, thời điểm dispose, xử lý SaslException và lỗi callback, phân biệt authentication với authorization, bảo vệ password, xử lý QOP và security layer, cũng như cleanup khi timeout/cancel/đóng kết nối. API SASL chuẩn từ Java 5 vẫn có giá trị; ví dụ không dựa vào cơ chế xác thực lỗi thời hoặc provider-specific.

## 2. Các giai đoạn vòng đời SASL

Một phiên SASL thường có các giai đoạn:

~~~text
Tạo SaslClient / SaslServer
          |
          v
Trao đổi challenge <-> response
          |
          v
Handshake SASL hoàn tất?
      /          \
    chưa          rồi
     |             |
tiếp tục           v
challenge       Đọc negotiated properties
                  |
                  v
          Có security layer?
             /        \
           có          không
           |             |
      wrap/unwrap      Dùng transport
      cho mỗi message  bảo vệ riêng
           \            /
            v          v
           Kết thúc kết nối
                  |
                  v
                dispose()
~~~

Dispose là bước kết thúc vòng đời của object SASL. Không gọi dispose ngay khi handshake hoàn tất nếu ứng dụng còn cần security layer của object đó để wrap/unwrap dữ liệu.

Nếu handshake thất bại, ứng dụng hủy kết nối hoặc tác vụ bị cancel, vẫn phải giải phóng object SASL đã tạo. Không tiếp tục dùng một context đã ở trạng thái lỗi như thể có thể khôi phục tùy ý.

## 3. dispose() làm gì?

SaslClient.dispose() và SaslServer.dispose() yêu cầu implementation giải phóng tài nguyên hệ thống hoặc thông tin nhạy cảm mà đối tượng SASL đang sử dụng. Cả hai phương thức có thể ném SaslException.

Các loại trạng thái có thể cần giải phóng tùy mechanism/provider:

- Buffer chứa dữ liệu challenge/response.
- State nội bộ của quá trình xác thực.
- Thông tin credential tạm thời.
- Tài nguyên mật mã hoặc tài nguyên native do provider quản lý.
- Trạng thái bảo vệ message như sequence number hoặc security-layer context.

Không nên giả định implementation luôn giữ đúng mọi loại dữ liệu trên; đó là chi tiết provider. Điểm quan trọng là ứng dụng phải gọi dispose khi kết thúc quyền sở hữu object để provider có cơ hội dọn dẹp.

Dispose không phải thao tác đóng socket. Ứng dụng vẫn phải đóng transport, channel, stream và buffer mạng theo ownership riêng.

Sau dispose, không gọi tiếp evaluateChallenge(), evaluateResponse(), wrap(), unwrap() hoặc đọc negotiated property. Hãy coi object đã hết vòng đời. API không cam kết dispose có thể gọi lặp an toàn; quản lý để chỉ dispose một lần.

## 4. Khi nào gọi dispose()?

| Tình huống | Hành động |
|---|---|
| SASL handshake thất bại | Dispose object đã tạo và đóng/reset phiên transport |
| Authentication hoàn tất, QOP là auth | Đọc thông tin cần thiết; dispose khi phiên SASL không còn được dùng |
| QOP là auth-int hoặc auth-conf | Giữ object để wrap/unwrap cho đến khi security layer kết thúc |
| Client/server đóng kết nối | Dispose object và giải phóng transport |
| Request bị timeout hoặc cancel | Dừng tác vụ, đóng transport theo policy, dispose object |
| Callback hoặc provider ném lỗi | Không tái sử dụng context lỗi; dispose và xử lý lỗi |
| Kết nối bị peer đóng bất ngờ | Dispose context trong cleanup của connection |

Nếu ứng dụng chỉ dùng SASL để xác thực và mọi bảo vệ dữ liệu sau đó do TLS đảm nhiệm, có thể dispose sau khi handshake hoàn tất và đã đọc các negotiated properties cần thiết. Nếu SASL security layer được thương lượng, giữ object đến khi không còn message nào cần wrap/unwrap.

Không dispose object khi một thread khác còn đang dùng nó. SaslClient/SaslServer là các object có state; không mặc định chúng thread-safe hoặc reentrant. Mỗi connection nên có ownership rõ ràng và serialize các thao tác trên cùng context.

## 5. Tạo SaslClient và kiểm tra mechanism được hỗ trợ

Sasl.createSaslClient() tìm provider có thể tạo một trong các mechanism được yêu cầu:

~~~java
import java.util.HashMap;
import java.util.Map;
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClient;
import javax.security.sasl.SaslException;

String[] mechanisms = new String[] {
    "SCRAM-SHA-256",
    "GSSAPI"
};

Map<String, Object> properties =
    new HashMap<String, Object>();

SaslClient client = Sasl.createSaslClient(
    mechanisms,
    authorizationId,
    "my-protocol",
    serverName,
    properties,
    clientCallbackHandler
);

if (client == null) {
    throw new SaslException(
        "Không có SASL provider hỗ trợ mechanism được phép"
    );
}
~~~

Ví dụ minh họa danh sách mechanism được ứng dụng cho phép. Cơ chế thực tế phải được chọn theo server, provider và chính sách triển khai. Không giả định mọi JDK đều cài cùng provider hoặc cùng mechanism.

Nếu không có mechanism phù hợp, createSaslClient() có thể trả null. Đây là trường hợp cần xử lý rõ; không được tiếp tục như thể client đã được tạo.

Không tự động thử mechanism yếu hơn sau khi authentication thất bại. Việc fallback không kiểm soát có thể tạo downgrade path. Danh sách mechanism được phép phải được cấu hình trước và server phải chọn trong tập mà client chấp nhận.

## 6. Tạo SaslServer và xử lý mechanism không khả dụng

Phía server tạo SaslServer cho mechanism đã được chọn trong giao thức ứng dụng:

~~~java
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslException;
import javax.security.sasl.SaslServer;

SaslServer server = Sasl.createSaslServer(
    selectedMechanism,
    "my-protocol",
    serverName,
    serverProperties,
    serverCallbackHandler
);

if (server == null) {
    throw new SaslException(
        "Server không có provider cho mechanism đã chọn"
    );
}
~~~

SaslServer chỉ nên được tạo sau khi server xác nhận mechanism thuộc allowlist của mình. Không tin mechanism name do client gửi lên mà không kiểm tra.

Nếu server không hỗ trợ mechanism, từ chối phiên xác thực với lỗi protocol phù hợp. Không chuyển sang một mechanism khác mà client không yêu cầu hoặc không có trong chính sách.

SaslServer giữ trạng thái của một phiên xác thực. Tạo instance riêng cho từng connection/authentication exchange; không dùng chung một object cho nhiều client.

## 7. Challenge-response và vai trò của isComplete()

SaslClient và SaslServer quản lý trạng thái handshake. Phía client dùng:

- hasInitialResponse() để biết mechanism có initial response hay không.
- evaluateChallenge() để xử lý challenge và tạo response.
- isComplete() để biết authentication exchange đã hoàn tất.

Phía server dùng:

- evaluateResponse() để xử lý response và tạo challenge tiếp theo nếu cần.
- isComplete() để biết authentication exchange đã hoàn tất.
- getAuthorizationID() để lấy authorization identity sau khi hoàn tất.

Giao thức ứng dụng phải định nghĩa cách truyền mechanism name, challenge, response, token rỗng và tín hiệu thành công/thất bại. SASL API không tự gửi bytes qua socket và không quy định framing cho mọi protocol.

Ví dụ pseudo-code phía client:

~~~java
if (client.hasInitialResponse()) {
    byte[] initial = client.evaluateChallenge(new byte[0]);
    transport.sendSaslResponse(initial);
}

while (!client.isComplete()) {
    byte[] challenge = transport.readSaslChallenge();
    byte[] response = client.evaluateChallenge(challenge);
    transport.sendSaslResponse(response);
}
~~~

Đây là pseudo-code vì transport framing phụ thuộc protocol cụ thể. Một số protocol phân biệt token null với token có độ dài 0; không tự đổi null thành empty array hoặc ngược lại nếu đặc tả giao thức không cho phép.

Phía server cũng cần gọi evaluateResponse() theo đúng thứ tự response mà protocol quy định. Chỉ coi xác thực thành công khi SASL object báo complete và giao thức ứng dụng đã xử lý kết quả cuối theo đúng framing.

## 8. Handshake hoàn tất chưa có nghĩa connection đã đóng

Sau khi client.isComplete() hoặc server.isComplete() trả true, authentication exchange đã hoàn tất. Nhưng connection có thể còn tiếp tục dùng SASL security layer.

Các bước sau handshake thường là:

1. Đọc negotiated properties.
2. Xác định QOP được chọn.
3. Nếu QOP là auth, dùng lớp bảo vệ của transport (thường là TLS) cho dữ liệu tiếp theo.
4. Nếu QOP là auth-int hoặc auth-conf, dùng SaslClient/SaslServer wrap/unwrap cho dữ liệu ứng dụng theo protocol.
5. Giữ SASL object đến khi security layer không còn được sử dụng.
6. Dispose khi đóng connection hoặc kết thúc quyền sở hữu context.

Không dispose ngay sau isComplete() nếu còn cần wrap/unwrap. Việc xác thực hoàn tất và việc sử dụng security layer là hai mốc khác nhau.

## 9. Đọc negotiated properties sau khi hoàn tất

Các negotiated properties chỉ có ý nghĩa sau khi authentication exchange hoàn tất. Ví dụ QOP:

~~~java
if (!client.isComplete()) {
    throw new IllegalStateException(
        "Chưa thể đọc negotiated properties"
    );
}

Object qopValue = client.getNegotiatedProperty(Sasl.QOP);

if (qopValue == null) {
    throw new SaslException(
        "Provider không cung cấp negotiated QOP"
    );
}

String qop = qopValue.toString();
~~~

Sasl.QOP có thể nhận các giá trị chuẩn:

| QOP | Ý nghĩa |
|---|---|
| auth | Xác thực |
| auth-int | Xác thực và integrity cho message |
| auth-conf | Xác thực, integrity và confidentiality cho message |

Không suy luận QOP từ cấu hình yêu cầu. Hãy kiểm tra giá trị thực tế đã thương lượng. Client và server cần có policy tương thích; nếu ứng dụng bắt buộc integrity hoặc confidentiality, phải từ chối kết nối nếu kết quả là auth.

Không đọc negotiated property trước khi complete và không giữ object chỉ để đọc property sau khi đã dispose.

## 10. Cấu hình QOP theo yêu cầu bảo vệ

Ứng dụng có thể truyền property khi tạo client/server:

~~~java
Map<String, Object> properties =
    new HashMap<String, Object>();

properties.put(
    Sasl.QOP,
    "auth-conf,auth-int"
);
~~~

Ví dụ này yêu cầu provider thương lượng một trong các mức có integrity; nó không cho phép chỉ authentication. Server cũng phải được cấu hình policy phù hợp.

Nếu ứng dụng chấp nhận QOP auth vì TLS đã bảo vệ toàn bộ transport, hãy ghi rõ quyết định đó trong policy. SASL QOP auth không tự cung cấp integrity hoặc confidentiality cho message.

Không yêu cầu auth-int/auth-conf rồi bỏ qua việc gọi wrap()/unwrap(). Khi security layer được thương lượng, mọi message ứng dụng thuộc phạm vi SASL phải đi qua lớp bảo vệ tương ứng theo protocol.

## 11. wrap() và unwrap() sau khi xác thực

Khi QOP yêu cầu security layer, client và server dùng wrap/unwrap để bảo vệ dữ liệu:

~~~java
byte[] protectedMessage = client.wrap(
    applicationBytes,
    0,
    applicationBytes.length
);

transport.send(protectedMessage);
~~~

Phía nhận:

~~~java
byte[] protectedMessage = transport.readProtectedMessage();

byte[] applicationMessage = server.unwrap(
    protectedMessage,
    0,
    protectedMessage.length
);
~~~

Đoạn code là minh họa; phía client/server phải dùng đúng object tương ứng và đúng framing của protocol.

Wrap/unwrap là stateful. Ứng dụng phải giữ đúng thứ tự message và không để nhiều thread gọi đồng thời trên cùng SASL object nếu provider không bảo đảm thread safety. Không trộn message đã wrap với message raw trên cùng security-layer stream.

Khi connection kết thúc, dừng mọi producer/consumer đang dùng SASL object rồi mới dispose.

## 12. Phân biệt lỗi xác thực với lỗi transport

Không phải mọi lỗi trong SASL exchange đều có cùng nguyên nhân:

| Nhóm lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Mechanism/authentication | Credential sai, challenge không hợp lệ, proof không khớp | Từ chối xác thực, dispose context |
| Callback | Callback không được hỗ trợ, credential store lỗi | Dừng exchange, ghi nhận lỗi nội bộ |
| Transport | Socket đóng, timeout, I/O lỗi | Đóng/reset connection, dispose context |
| Protocol/framing | Token sai thứ tự, độ dài không hợp lệ | Từ chối phiên, không tiếp tục parse token |
| Policy | Mechanism/QOP không được phép | Từ chối, không fallback yếu hơn |
| Cleanup | dispose() ném SaslException | Ghi nhận cleanup failure, không che lỗi chính |

SaslException là exception chính của SASL mechanism và có thể chứa cause. Lỗi đọc/ghi transport thường là IOException. CallbackHandler.handle() có thể ném IOException hoặc UnsupportedCallbackException.

Không gửi nguyên văn stack trace, tên tài khoản, password hoặc chi tiết credential store cho peer. Phía client chỉ nên nhận thông báo xác thực thất bại đủ tổng quát; log nội bộ cần correlation ID và thông tin kỹ thuật đã được lọc.

## 13. Xử lý SaslException trong challenge-response

SaslException có thể xuất hiện khi evaluateChallenge(), evaluateResponse(), wrap(), unwrap() hoặc dispose() gặp lỗi cơ chế/provider.

Ví dụ phía client:

~~~java
try {
    byte[] response = client.evaluateChallenge(challenge);
    transport.sendSaslResponse(response);
} catch (SaslException e) {
    auditAuthenticationFailure(
        client.getMechanismName(),
        "SASL mechanism failed"
    );

    closeConnection();
    throw e;
}
~~~

Sau lỗi mechanism, không tiếp tục dùng cùng client object để thử một challenge khác trừ khi đặc tả mechanism và provider quy định rõ khả năng đó. Với authentication exchange đã lỗi, chính sách an toàn thường là kết thúc phiên, dispose object và yêu cầu một phiên mới nếu được phép.

Không log challenge/response raw. Token có thể chứa proof, nonce, dữ liệu định danh hoặc thông tin có thể bị dùng lại trong phân tích bảo mật.

## 14. CallbackHandler và lỗi callback

CallbackHandler là cầu nối giữa SASL mechanism và ứng dụng để lấy thông tin như username, password, realm hoặc quyết định authorization.

Các callback thường gặp:

- NameCallback: lấy tên người dùng hoặc identity.
- PasswordCallback: lấy password/secret cần thiết cho mechanism.
- RealmCallback và RealmChoiceCallback: chọn realm nếu mechanism yêu cầu.
- AuthorizeCallback: quyết định authentication identity có được dùng cho authorization identity được yêu cầu hay không.

CallbackHandler.handle() có thể ném IOException hoặc UnsupportedCallbackException. Không nên trả về giá trị mặc định khi gặp callback không hiểu; hãy từ chối nếu callback đó cần thiết cho policy.

Ví dụ xử lý PasswordCallback cần xóa bản sao tạm trong handler và chỉ gọi `clearPassword()` sau khi SASL exchange đã đọc xong callback:

~~~java
PasswordCallback passwordCallback =
    (PasswordCallback) callback;

char[] password = loadPasswordForUser(userName);

try {
    passwordCallback.setPassword(password);
} finally {
    java.util.Arrays.fill(password, '\0');
}
// Lưu ý: chỉ gọi passwordCallback.clearPassword() sau khi
// evaluateChallenge()/evaluateResponse() trả về, không gọi trong handle().
~~~

Ví dụ giả định password được lấy từ credential store đáng tin cậy. Nếu loadPasswordForUser trả null hoặc lỗi, phải xử lý như lỗi credential nội bộ. Không log password, không chuyển thành String nếu không cần vì String không thể được xóa nội dung một cách chủ động.

SASL mechanism có thể giữ bản sao nội bộ của credential hoặc dẫn xuất mật mã. dispose() tạo cơ hội cho provider giải phóng state đó; nó không thay thế việc ứng dụng xóa các bản sao mà ứng dụng tự tạo.

## 15. Authentication identity và authorization identity

Authentication trả lời “peer chứng minh mình là ai?”. Authorization trả lời “peer được phép hành động dưới danh tính nào?”.

SASL có thể nhận authorization ID từ client và dùng AuthorizeCallback ở server để quyết định mapping:

~~~java
AuthorizeCallback authorize =
    (AuthorizeCallback) callback;

String authenticationId = authorize.getAuthenticationID();
String requestedAuthorizationId = authorize.getAuthorizationID();

String mappedId = mapIdentity(
    authenticationId,
    requestedAuthorizationId
);

if (mappedId != null) {
    authorize.setAuthorized(true);
    authorize.setAuthorizedID(mappedId);
} else {
    authorize.setAuthorized(false);
}
~~~

Server không nên chấp nhận authorization ID tùy ý chỉ vì authentication đã thành công. Mapping phải dựa trên policy, tenant, role hoặc service identity được quản lý.

Sau khi SaslServer.isComplete() trả true, có thể đọc server.getAuthorizationID(). Không gọi trước khi complete; authorization identity chưa được xác lập.

Dispose không xóa hoặc thay thế session đăng nhập của ứng dụng. Ứng dụng vẫn phải quản lý principal, session, token và quyền truy cập theo vòng đời riêng.

## 16. Bảo vệ credential và dữ liệu nhạy cảm

Một số quy tắc khi xử lý credential trong SASL:

- Dùng callback để truy xuất secret từ credential store thay vì hard-code trong source.
- Xóa PasswordCallback bằng clearPassword() sau khi mechanism dùng xong.
- Xóa char[] do ứng dụng tạo khi không còn cần.
- Hạn chế số bản sao password và thời gian tồn tại trong bộ nhớ.
- Không log challenge, response, password, derived key hoặc security token.
- Không đưa credential vào exception message.
- Dùng cơ chế phù hợp với TLS và chính sách xác thực của hệ thống.
- Không chọn mechanism chỉ vì nó dễ triển khai nếu cơ chế đó không đáp ứng yêu cầu bảo mật.

SASL PLAIN truyền thông tin xác thực theo dạng có thể khôi phục từ payload mechanism; chỉ sử dụng khi được bảo vệ bởi TLS đã xác minh đúng server identity và policy cho phép. Không dùng PLAIN qua kết nối không mã hóa.

Không đưa các mechanism đã lỗi thời hoặc bị loại bỏ khỏi chính sách vào danh sách ưu tiên. Kiểm tra provider và tài liệu nền tảng để chọn mechanism hiện còn được hỗ trợ.

## 17. Dispose khi kết nối thành công nhưng không dùng security layer

Nếu QOP là auth và TLS hoặc transport khác đảm nhiệm integrity/confidentiality, SASL object có thể được dispose sau khi:

1. Handshake hoàn tất.
2. Ứng dụng đọc các negotiated properties cần thiết.
3. Authorization identity đã được xác nhận và mapping sang principal.
4. Không còn gọi wrap()/unwrap() trên object.

Sau đó ứng dụng tiếp tục phiên giao thức với lớp bảo vệ transport đã chọn.

Không dispose trước khi lấy authorization ID hoặc negotiated property cần thiết. Không giữ object lâu hơn chỉ vì connection còn mở nếu SASL object không còn được sử dụng.

## 18. Dispose khi có SASL security layer

Nếu QOP là auth-int hoặc auth-conf, SASL object còn cần thiết sau authentication để bảo vệ message. Quy trình:

1. Giữ client/server object gắn với connection.
2. Serialize wrap()/unwrap() theo đúng thứ tự protocol.
3. Xử lý lỗi security layer như lỗi connection.
4. Khi đóng connection, ngừng các thao tác đang chạy.
5. Gọi dispose() đúng một lần.
6. Giải phóng buffer và transport.

Nếu ứng dụng dispose ngay sau authentication, các message sau đó không còn được bảo vệ bằng SASL. Nếu ứng dụng gọi wrap/unwrap sau dispose, hành vi không được đảm bảo.

Không chia sẻ cùng SASL object giữa nhiều connection hoặc nhiều user.

## 19. Timeout, cancellation và đóng kết nối

SASL API không tự quản lý timeout tổng thể cho socket hoặc protocol exchange. Ứng dụng phải giới hạn thời gian chờ challenge/response ở tầng transport và orchestration.

Khi timeout hoặc cancellation:

- Đánh dấu exchange đã bị hủy để không nhận thêm challenge.
- Đóng hoặc reset connection theo protocol.
- Ngăn thread khác tiếp tục gọi evaluate/wrap/unwrap.
- Dispose SASL object.
- Hủy task đọc/ghi và giải phóng buffer.
- Ghi nhận timeout/cancel riêng với invalid credential.

Không tái sử dụng cùng SaslClient/SaslServer sau timeout giữa handshake. Một challenge đến muộn có thể làm state machine không còn đồng bộ với peer.

Nếu cancellation xảy ra trong khi dispose đang chạy, không gọi dispose lần thứ hai từ một nhánh cleanup khác. Dùng ownership hoặc cờ lifecycle được đồng bộ hóa để đảm bảo một nơi chịu trách nhiệm cleanup.

## 20. Mẫu quản lý cleanup bằng try/finally

Java 5 chưa có try-with-resources hoặc suppressed exceptions. Ứng dụng cần giữ lỗi chính và không để lỗi dispose vô tình che mất lỗi authentication/transport.

Một helper có thể ghi nhận lỗi cleanup:

~~~java
import java.util.logging.Level;
import java.util.logging.Logger;
import javax.security.sasl.SaslClient;
import javax.security.sasl.SaslException;

public final class SaslCleanup {

    private static final Logger LOG =
        Logger.getLogger(SaslCleanup.class.getName());

    public static void disposeClient(
            SaslClient client,
            Throwable primaryFailure) throws SaslException {

        if (client == null) {
            return;
        }

        try {
            client.dispose();
        } catch (SaslException cleanupFailure) {
            if (primaryFailure == null) {
                throw cleanupFailure;
            }

            LOG.log(
                Level.WARNING,
                "SASL client dispose failed while handling another error",
                cleanupFailure
            );
        }
    }
}
~~~

Sử dụng trong một phạm vi sở hữu client:

~~~java
SaslClient client = createClient();
Throwable primaryFailure = null;

try {
    runAuthenticationAndConnection(client);
} catch (SaslException e) {
    primaryFailure = e;
    throw e;
} catch (IOException e) {
    primaryFailure = e;
    throw e;
} catch (RuntimeException e) {
    primaryFailure = e;
    throw e;
} catch (Error e) {
    primaryFailure = e;
    throw e;
} finally {
    SaslCleanup.disposeClient(client, primaryFailure);
}
~~~

Ví dụ này giữ object trong suốt runAuthenticationAndConnection(), bao gồm cả thời gian security layer còn hoạt động. Nếu dispose là lỗi duy nhất, helper ném SaslException; nếu đã có lỗi chính, cleanup failure được log để không thay thế lỗi ban đầu.

Trên Java 7+, có thể dùng Throwable.addSuppressed() để gắn lỗi cleanup vào exception chính. API đó không có trong Java 5 nên không dùng trong ví dụ tương thích Java 5.

Phía server áp dụng cùng nguyên tắc với SaslServer.dispose(). Không để nhiều tầng cùng sở hữu một object mà không xác định ai là nơi cleanup cuối cùng.

## 21. Không retry bằng mechanism yếu hơn sau lỗi xác thực

Một lỗi credential hoặc challenge không hợp lệ không phải lý do để tự động chuyển sang mechanism yếu hơn.

Ví dụ quy trình nguy hiểm:

~~~text
Mechanism mạnh thất bại
        |
        v
Thử mechanism khác ít bảo vệ hơn
        |
        v
Chấp nhận đăng nhập
~~~

Cách này có thể tạo downgrade attack hoặc khiến chính sách xác thực bị vô hiệu hóa khi peer cố tình gây lỗi.

Cách xử lý phù hợp:

- Chỉ thương lượng mechanism trong allowlist.
- Client xác định trước các mechanism có thể chấp nhận.
- Server chọn mechanism trong tập giao nhau theo policy.
- Nếu mechanism đã chọn thất bại, kết thúc exchange.
- Nếu cần thử lại, bắt đầu một connection/session mới theo policy và không hạ mức bảo vệ.
- Ghi nhận lý do nội bộ nhưng không tiết lộ chi tiết credential cho peer.

Không fallback từ cơ chế xác thực có integrity/confidentiality sang auth-only nếu ứng dụng yêu cầu security layer.

## 22. Kiểm thử dispose và lỗi xác thực

Kiểm thử lifecycle cần xác minh dispose được gọi trong cả đường thành công và thất bại:

| Tình huống | Kết quả mong đợi |
|---|---|
| Client handshake thành công, QOP auth | Đọc properties, mapping identity rồi dispose |
| Client handshake thành công, QOP auth-int | Giữ client đến khi connection kết thúc |
| Server handshake thành công, QOP auth-conf | Giữ server để unwrap/wrap message |
| Không có provider cho mechanism | Từ chối, không dùng object null |
| Credential sai | Dừng exchange và dispose |
| Callback không được hỗ trợ | Dừng exchange và cleanup |
| Transport bị đóng giữa challenge | Dispose và đóng/reset connection |
| Timeout giữa handshake | Không tái sử dụng context |
| dispose() ném SaslException | Ghi nhận cleanup failure |
| Lỗi chính đồng thời dispose lỗi | Giữ lỗi chính, log lỗi cleanup |
| Client bị cancel khi đang wrap | Serialize/cancel thao tác rồi dispose |
| Authorization ID không được phép | Từ chối authorization dù authentication đã thành công |
| QOP không đạt policy | Từ chối trước khi gửi dữ liệu ứng dụng |
| Mechanism mạnh thất bại | Không tự động downgrade |
| Kết nối đóng bình thường | Dừng I/O rồi dispose đúng một lần |

Dùng test provider hoặc test mechanism được kiểm soát để mô phỏng dispose failure, callback failure và handshake failure. Không ghi credential hoặc token thật vào fixture.

## 23. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Không gọi dispose | Giữ resource/secret lâu hơn cần thiết | Dispose trong cleanup của connection |
| Dispose ngay sau isComplete | Mất khả năng wrap/unwrap nếu có security layer | Giữ object đến khi connection kết thúc |
| Gọi wrap/unwrap sau dispose | Dùng context đã hết vòng đời | Ràng buộc ownership và lifecycle |
| Dùng SaslClient chung nhiều thread | Race trong state và sequence | Serialize hoặc dùng một object mỗi connection |
| Không xử lý createSaslClient trả null | NullPointerException hoặc bỏ qua policy | Từ chối nếu không có provider |
| Không kiểm tra isComplete | Đọc negotiated properties quá sớm | Chờ handshake hoàn tất |
| Nuốt SaslException | Tiếp tục dùng context lỗi | Dừng exchange, dispose |
| Log challenge/response | Rò rỉ dữ liệu xác thực | Log metadata đã lọc |
| Không clear PasswordCallback | Credential lưu trong memory lâu hơn | clearPassword và xóa bản sao char[] |
| Chấp nhận authorization ID tùy ý | Authentication bị hiểu nhầm thành quyền truy cập | AuthorizeCallback và policy mapping |
| QOP yêu cầu nhưng không wrap/unwrap | Message không được bảo vệ như policy | Kiểm tra QOP và áp dụng security layer |
| Fallback mechanism yếu | Downgrade | Allowlist và fail closed |
| Dispose failure che lỗi chính | Mất nguyên nhân gốc | Giữ primary exception, log cleanup failure |
| Đóng socket nhưng quên dispose | Còn state SASL trong ứng dụng | Cleanup cả transport và SASL context |

## 24. Bài tập tự kiểm tra

### Bài 1 — dispose()

SaslClient.dispose() và SaslServer.dispose() dùng để làm gì?

**Đáp án:** Yêu cầu SASL provider giải phóng tài nguyên và thông tin nhạy cảm mà context đang sử dụng.

### Bài 2 — Thời điểm dispose

Có nên dispose ngay khi isComplete() trả true không?

**Đáp án:** Chỉ khi không còn cần context. Nếu QOP auth-int hoặc auth-conf, phải giữ object để wrap/unwrap message đến khi connection kết thúc.

### Bài 3 — Provider không hỗ trợ

Sasl.createSaslClient() trả null có ý nghĩa gì?

**Đáp án:** Không có provider tạo được client cho danh sách mechanism và cấu hình đã yêu cầu. Ứng dụng phải từ chối hoặc xử lý theo policy.

### Bài 4 — QOP

auth-int khác auth như thế nào?

**Đáp án:** auth-int bổ sung integrity cho message; auth chỉ xác thực và không cung cấp security layer integrity/confidentiality.

### Bài 5 — Callback

Sau khi cung cấp password cho PasswordCallback, ứng dụng nên làm gì?

**Đáp án:** Gọi clearPassword() và xóa bản sao char[] do ứng dụng tạo khi không còn cần.

### Bài 6 — Authentication và authorization

Authentication thành công có tự động cho phép authorization ID bất kỳ không?

**Đáp án:** Không. Server phải xác minh AuthorizeCallback và áp dụng policy mapping riêng.

### Bài 7 — Cleanup failure

Nếu dispose() ném SaslException khi đang xử lý lỗi transport, ứng dụng nên làm gì?

**Đáp án:** Giữ lỗi transport làm lỗi chính, ghi nhận cleanup failure và không để lỗi cleanup che nguyên nhân ban đầu.

### Bài 8 — Downgrade

Có nên tự động thử mechanism yếu hơn khi mechanism mạnh thất bại không?

**Đáp án:** Không. Chỉ thương lượng mechanism trong allowlist; lỗi xác thực phải kết thúc exchange theo policy.

## 25. Ghi nhớ khi áp dụng trong Java hiện đại

**dispose() kết thúc vòng đời của SaslClient/SaslServer và cho provider cơ hội giải phóng state cùng thông tin nhạy cảm.** Gọi dispose trong cleanup khi handshake thất bại, connection đóng, timeout hoặc cancellation. Không dispose ngay sau isComplete nếu SASL security layer còn cần wrap/unwrap message.

Authentication, authorization và transport là ba phần riêng. Kiểm tra isComplete trước khi đọc negotiated properties; xác minh authorization identity bằng policy; kiểm tra QOP thực tế và dùng security layer nếu auth-int/auth-conf được thương lượng. Nếu QOP chỉ là auth, transport như TLS phải đảm nhiệm bảo vệ dữ liệu.

Xử lý SaslException, IOException và lỗi CallbackHandler theo đúng tầng; không log token hoặc password; clear PasswordCallback và các bản sao credential. Giữ lỗi chính khi dispose cũng thất bại, không tái sử dụng context lỗi và không downgrade sang mechanism yếu hơn. API SASL có từ Java 5 vẫn được dùng trong ứng dụng hiện đại khi kết hợp mechanism/provider còn được hỗ trợ và policy TLS phù hợp.
