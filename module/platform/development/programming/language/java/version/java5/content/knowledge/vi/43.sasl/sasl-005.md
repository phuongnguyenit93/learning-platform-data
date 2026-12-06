# Phân biệt định danh xác thực và quyền đại diện

SASL (Simple Authentication and Security Layer) là framework để thương lượng cơ chế xác thực giữa client và server. Trong một phiên SASL, cần phân biệt hai danh tính:

- **Authentication identity (authcid):** danh tính đã chứng minh được bằng cơ chế SASL, ví dụ principal hoặc tài khoản thực sự cung cấp credential.
- **Authorization identity (authzid):** danh tính mà phiên kết nối yêu cầu được phép hành động dưới quyền của nó.

Hai danh tính có thể giống nhau, nhưng không bắt buộc. Một dịch vụ có thể xác thực người vận hành Alice rồi cho phép Alice đại diện một service account trong phạm vi được cấp. Server phải kiểm tra quyền đại diện trước khi chấp nhận authzid. Việc client gửi một authzid không tự cấp quyền mạo danh.

Java cung cấp SASL API trong `javax.security.sasl` từ Java 5, gồm `SaslClient`, `SaslServer`, `Sasl` và `AuthorizeCallback`. Những API này vẫn hữu ích với cơ chế SASL hiện đại được provider hỗ trợ. Cần chọn mechanism an toàn, cấu hình kênh truyền và thực hiện authorization policy riêng; không dựa vào các mechanism cũ chỉ vì chúng từng có mặt trong JDK.

## 1. Authentication và authorization là hai quyết định

Authentication trả lời câu hỏi: **peer đã chứng minh danh tính nào?**

Authorization trả lời câu hỏi: **danh tính đó được phép làm gì, trên tài nguyên nào, trong ngữ cảnh nào?**

Ví dụ:

| Thông tin | Giá trị |
| --- | --- |
| Người dùng đăng nhập | Alice |
| Authentication identity | `alice@example.test` |
| Authorization identity được yêu cầu | `billing-service` |
| Quyết định của server | Chỉ chấp nhận nếu Alice được phép đại diện billing-service |
| Principal của phiên sau khi được duyệt | `billing-service` |

SASL có thể xác thực Alice thành công nhưng server vẫn từ chối yêu cầu dùng quyền của billing-service. Khi đó authentication đã xác minh credential, nhưng phiên không được cấp authorization identity đã yêu cầu.

Không dùng một cờ “SASL complete” làm bằng chứng rằng người dùng có mọi quyền trong ứng dụng. Hoàn tất SASL chỉ hoàn tất trao đổi xác thực và thương lượng lớp bảo vệ theo mechanism; authorization nghiệp vụ vẫn cần kiểm tra riêng.

## 2. Authcid và authzid trong SASL

SASL định nghĩa hai định danh quan trọng:

| Thuật ngữ | Vai trò | Ai cung cấp/kiểm tra |
| --- | --- | --- |
| Authentication identity (authcid) | Danh tính được cơ chế xác thực chứng minh | Mechanism và credential callback xác định |
| Authorization identity (authzid) | Danh tính mà client muốn phiên được đại diện | Client yêu cầu; server quyết định có cho phép hay không |

Nếu client không yêu cầu authzid riêng, cơ chế thường dùng authcid làm authorization identity mặc định theo quy tắc của mechanism. Nếu client yêu cầu một authzid khác, server phải kiểm tra quan hệ cho phép giữa authcid và authzid.

Ví dụ:

- Authcid là `alice@example.test`.
- Authzid rỗng: phiên thường hành động dưới danh tính Alice sau khi server chấp nhận.
- Authzid là `report-reader`: server chỉ chấp nhận nếu Alice được cấp quyền đại diện danh tính report-reader.
- Authzid là `admin`: không được tự động chấp nhận chỉ vì client gửi chuỗi đó.

Authzid là một yêu cầu về ngữ cảnh quyền. Nó không phải password, token bí mật hay bằng chứng rằng người gửi sở hữu danh tính được yêu cầu.

## 3. Quy trình quyết định quyền đại diện

Một server nên xử lý theo thứ tự:

1. Thương lượng mechanism được policy cho phép.
2. Hoàn tất trao đổi SASL và xác minh credential của peer.
3. Lấy authentication identity do mechanism xác định.
4. Lấy authorization identity được yêu cầu.
5. Chuẩn hóa định danh theo quy tắc nhất quán của hệ thống.
6. Kiểm tra policy: authcid có được đại diện authzid trong service, tenant và phạm vi này không?
7. Chỉ khi được duyệt mới gắn effective identity vào security context của phiên.
8. Ghi audit event chứa cả authenticated identity và effective authorization identity.

Sơ đồ:

```text
SASL exchange completes
          |
          v
  Authentication identity
          |
          v
  Requested authorization ID
          |
          v
  Authorization policy
       /       \\
    deny       allow
     |           |
 reject       set effective
 session      authorization ID
                 |
                 v
          application session
```

Nếu authorization bị từ chối, không tạo session ứng dụng với authzid đã yêu cầu. Không âm thầm chuyển sang một danh tính đặc quyền mặc định; nếu mechanism quy định fallback về authcid khi authzid rỗng, hãy áp dụng đúng quy tắc đó và ghi nhận danh tính hiệu lực.

## 4. Java SASL API

Các thành phần chính:

| API | Vai trò |
| --- | --- |
| `Sasl` | Tạo SASL client/server từ mechanism và provider đã cài |
| `SaslClient` | Phía client, xử lý challenge từ server và tạo response |
| `SaslServer` | Phía server, xử lý response từ client và tạo challenge |
| `CallbackHandler` | Cung cấp credential hoặc trả lời yêu cầu của mechanism |
| `AuthorizeCallback` | Chuyển authentication ID và authorization ID tới policy server |
| `SaslException` | Báo lỗi trong quá trình SASL |

`Sasl.createSaslClient()` và `Sasl.createSaslServer()` tìm provider có thể tạo mechanism được yêu cầu. Nếu không có provider phù hợp, factory có thể trả về `null`. Ứng dụng phải xử lý trường hợp này rõ ràng; không tự hạ xuống mechanism yếu hơn ngoài policy.

SASL API không định nghĩa framing mạng cho mọi giao thức. Ứng dụng hoặc protocol tích hợp phải quy định cách chuyển challenge/response, độ dài message, timeout và thứ tự frame.

## 5. Client yêu cầu authorization identity

Client truyền authorization ID vào `Sasl.createSaslClient()`:

```java
String[] mechanisms = new String[] { "GSSAPI" };
String authorizationId = "report-reader";
String protocol = "my-service";
String serverName = "service.example.test";

Map<String, String> properties =
        new HashMap<String, String>();
properties.put(Sasl.QOP, "auth-conf");

SaslClient client = Sasl.createSaslClient(
        mechanisms,
        authorizationId,
        protocol,
        serverName,
        properties,
        clientCallbackHandler);

if (client == null) {
    throw new SaslException(
            "No SASL provider supports the requested mechanism");
}
```

Trong ví dụ, client yêu cầu phiên dùng authzid `report-reader`. Server vẫn phải xác thực credential và quyết định authcid đó có được đại diện report-reader hay không.

`clientCallbackHandler` xử lý các callback cần thiết cho mechanism, chẳng hạn credential hoặc thông tin realm. Với GSSAPI, danh tính thường dựa trên Kerberos credentials/cache và cấu hình principal; cơ chế cụ thể phụ thuộc provider.

Không lấy authzid từ một trường request rồi tin rằng nó đã được cấp quyền. Đây là dữ liệu đầu vào cần được server kiểm tra.

## 6. Server tạo SASL mechanism

Server tạo `SaslServer` với mechanism, tên dịch vụ, tên máy chủ và callback handler:

```java
String mechanism = "GSSAPI";
String protocol = "my-service";
String serverName = "service.example.test";

Map<String, String> properties =
        new HashMap<String, String>();
properties.put(Sasl.QOP, "auth-conf");

SaslServer server = Sasl.createSaslServer(
        mechanism,
        protocol,
        serverName,
        properties,
        serverCallbackHandler);

if (server == null) {
    throw new SaslException(
            "No SASL server provider for " + mechanism);
}
```

`protocol` là tên dịch vụ trong ngữ cảnh SASL; `serverName` xác định máy chủ đích theo mechanism. Giá trị cần thống nhất với client và cấu hình Kerberos/TLS/protocol tương ứng.

Server callback handler có thể nhận callback lấy credential hoặc callback authorization. Không ghi password, keytab, token hay nội dung credential vào log.

## 7. AuthorizeCallback quyết định quyền đại diện

`AuthorizeCallback` mang hai giá trị:

- `getAuthenticationID()`: danh tính mà mechanism vừa xác thực.
- `getAuthorizationID()`: danh tính mà client yêu cầu phiên được đại diện.

Server trả quyết định bằng `setAuthorized(boolean)`. Nếu chấp nhận, gọi `setAuthorizedID(String)` để đặt danh tính hiệu lực đã canonicalize:

```java
final AuthorizationPolicy policy =
        applicationAuthorizationPolicy;

CallbackHandler authorizationHandler =
        new CallbackHandler() {
    public void handle(Callback[] callbacks)
            throws IOException, UnsupportedCallbackException {
        for (int i = 0; i < callbacks.length; i++) {
            if (callbacks[i] instanceof AuthorizeCallback) {
                AuthorizeCallback callback =
                        (AuthorizeCallback) callbacks[i];

                String authenticationId =
                        callback.getAuthenticationID();
                String requestedAuthorizationId =
                        callback.getAuthorizationID();

                String effectiveId =
                        requestedAuthorizationId == null
                        || requestedAuthorizationId.length() == 0
                        ? authenticationId
                        : requestedAuthorizationId;

                boolean allowed = policy.canActAs(
                        authenticationId, effectiveId);

                callback.setAuthorized(allowed);
                if (allowed) {
                    callback.setAuthorizedID(effectiveId);
                }
            } else {
                throw new UnsupportedCallbackException(callbacks[i]);
            }
        }
    }
};
```

`AuthorizationPolicy` là interface nghiệp vụ của ứng dụng, không phải class JDK. Ví dụ:

```java
public interface AuthorizationPolicy {
    boolean canActAs(
            String authenticationId,
            String authorizationId);
}
```

Đoạn callback trên chỉ minh họa phần xử lý `AuthorizeCallback`. Callback handler thực tế phải xử lý thêm các callback credential mà mechanism đang dùng yêu cầu, hoặc ủy quyền chúng tới handler credential chuyên biệt. Callback không được hỗ trợ phải bị từ chối rõ ràng.

Chính sách nên deny by default. Không dùng điều kiện kiểu “authzid khác rỗng thì cho phép”, không kiểm tra bằng prefix chuỗi lỏng lẻo và không cho phép mọi principal trong cùng realm đại diện mọi service account.

## 8. Dùng authorization ID sau khi SASL hoàn tất

Server chỉ lấy authorization ID sau khi SASL exchange hoàn tất:

```java
byte[] challenge = server.evaluateResponse(clientResponse);

if (server.isComplete()) {
    String effectiveAuthorizationId =
            server.getAuthorizationID();

    establishApplicationSession(effectiveAuthorizationId);
}
```

Trong vòng lặp thực tế, server gửi `challenge` cho client theo protocol framing, nhận response tiếp theo và gọi `evaluateResponse()` cho tới khi `isComplete()` trả true. Có mechanism hoàn tất sau một response; mechanism khác cần nhiều vòng challenge/response.

Không gọi `getAuthorizationID()` trước khi `isComplete()`. Nếu authorization bị từ chối, cơ chế phải thất bại hoặc server phải từ chối tạo session theo semantics của provider.

`SaslServer.getAuthorizationID()` trả danh tính đã được cơ chế xác thực và authorization callback chấp nhận. Ứng dụng nên dùng giá trị hiệu lực này làm principal của session, đồng thời lưu authcid riêng cho audit và truy vết.

## 9. Challenge-response và trạng thái client

Phía client xử lý challenge bằng `evaluateChallenge()`:

```java
byte[] response = new byte[0];

if (client.hasInitialResponse()) {
    response = client.evaluateChallenge(new byte[0]);
}

// Gửi response qua protocol framing của ứng dụng.
// Khi nhận challenge tiếp theo:
byte[] nextResponse = client.evaluateChallenge(serverChallenge);

if (client.isComplete()) {
    Object negotiatedQop =
            client.getNegotiatedProperty(Sasl.QOP);
}
```

Đoạn code chỉ mô tả API SASL; protocol mạng phải quy định khi nào gửi initial response, cách biểu diễn response rỗng và cách xử lý challenge/response null. Không tự thêm một frame rỗng nếu giao thức cụ thể không yêu cầu.

Client cũng cần kiểm tra mechanism đã thương lượng và các thuộc tính bảo vệ sau khi hoàn tất. Không suy luận rằng server đã chấp nhận mọi quyền ứng dụng chỉ vì client báo `isComplete()`.

## 10. QOP: authentication, integrity và confidentiality

SASL có thể thương lượng Quality of Protection (QOP):

| QOP | Ý nghĩa |
| --- | --- |
| `auth` | Xác thực; không cung cấp integrity/confidentiality layer của SASL |
| `auth-int` | Xác thực và integrity protection cho dữ liệu sau handshake |
| `auth-conf` | Xác thực, integrity và confidentiality protection cho dữ liệu sau handshake |

Thuộc tính `Sasl.QOP` có thể nhận danh sách giá trị được phép, ví dụ `auth-conf,auth-int`. Hai phía phải thương lượng được giá trị chung theo policy. Sau khi hoàn tất, kiểm tra `getNegotiatedProperty(Sasl.QOP)` thay vì giả định provider đã chọn mức mong muốn.

Khi mechanism thương lượng security layer, dữ liệu ứng dụng phải đi qua `SaslClient.wrap()/unwrap()` hoặc `SaslServer.wrap()/unwrap()` tương ứng. Nếu QOP chỉ là `auth`, dữ liệu sau SASL không được SASL mã hóa hoặc bảo vệ integrity.

TLS vẫn có thể cần thiết để bảo vệ toàn bộ transport, xác thực server và bảo vệ metadata. Không nhầm QOP auth với mã hóa. Nếu dùng TLS và SASL security layer đồng thời, xác định rõ lớp nào chịu trách nhiệm cho confidentiality/integrity và kiểm tra cấu hình hai đầu.

## 11. Chọn mechanism còn phù hợp

SASL là framework; mức an toàn phụ thuộc mechanism, provider, credential và cấu hình:

| Mechanism | Cách dùng | Lưu ý |
| --- | --- | --- |
| GSSAPI | Kerberos-based authentication, thường dùng trong môi trường doanh nghiệp | Cần principal, ticket và cấu hình realm/service đúng |
| SCRAM-SHA-256 | Challenge-response dựa trên salted password verifier | Chọn provider hỗ trợ; dùng SHA-256 profile hiện hành và lưu verifier đúng cách |
| EXTERNAL | Dựa trên danh tính đã xác lập bởi lớp bảo vệ ngoài, thường là TLS client certificate | Phải xác minh certificate chain, hostname/identity mapping và revocation theo policy |
| OAUTHBEARER | Dùng bearer token trong hệ sinh thái hỗ trợ mechanism | Xác minh issuer, audience, expiry, scope và trạng thái token |
| PLAIN | Gửi authcid/password theo định dạng SASL PLAIN | Chỉ dùng trên kênh được bảo vệ như TLS; không dùng trên kết nối không mã hóa |

Danh sách mechanism thực tế phụ thuộc provider được cài và protocol tích hợp. `Sasl.createSaslClient()` hoặc `createSaslServer()` không bảo đảm mọi JDK có sẵn SCRAM-SHA-256 hoặc OAUTHBEARER. Kiểm tra provider và phiên bản đang triển khai.

Tránh mechanism cũ hoặc yếu như CRAM-MD5 và DIGEST-MD5 trong hệ thống mới. Không bật anonymous hoặc cơ chế không mật khẩu nếu ứng dụng yêu cầu định danh người dùng. Không tự động fallback từ mechanism mạnh xuống PLAIN hoặc mechanism yếu hơn khi thương lượng thất bại.

## 12. SASL PLAIN và bảo vệ transport

SASL PLAIN có payload logic gồm ba trường phân cách bằng byte NUL:

```text
authorization-id NUL authentication-id NUL password
```

Nó không tự mã hóa password. Nếu dùng PLAIN, bắt buộc bảo vệ channel bằng TLS đã xác thực đúng server và cấu hình certificate hợp lệ. Không ghi payload hoặc password vào log, trace hay exception.

Ngay cả khi TLS đang bật, vẫn phải kiểm tra hostname và certificate chain. Nếu client kết nối tới server giả mạo, TLS không bảo vệ credential khỏi endpoint giả đó.

Với mechanism dựa trên password, dùng credential callback và secret store an toàn. Tránh lưu password dạng plaintext; cơ chế lưu verifier phải phù hợp với mechanism cụ thể. Không dùng hash nhanh tổng quát làm password storage.

## 13. Quyền đại diện và chống confused deputy

Quyền đại diện tạo rủi ro confused deputy: một service có quyền rộng bị người dùng lợi dụng để hành động thay một principal khác.

Policy nên kiểm tra tối thiểu:

- Authcid đã xác thực có được phép đại diện authzid không?
- Phạm vi đại diện là toàn bộ service hay chỉ một nhóm thao tác?
- Quyền có giới hạn theo tenant, resource, thời hạn hoặc request context không?
- Danh tính đích có đang bị khóa, thu hồi hoặc vô hiệu hóa không?
- Có cần phê duyệt riêng cho quyền admin hoặc thao tác nhạy cảm không?

Ví dụ, Alice được phép đại diện `report-reader` để đọc báo cáo trong tenant A không có nghĩa Alice được phép đại diện `billing-admin` hoặc truy cập tenant B.

Không lấy authzid do client yêu cầu làm role trực tiếp. Hãy ánh xạ identity sang principal nội bộ, sau đó áp dụng authorization policy cho từng operation và resource.

## 14. Canonicalization và audit identity

Hai chuỗi identity có thể trông giống nhau nhưng khác về chữ hoa/thường, Unicode normalization, realm, alias hoặc domain. Chính sách so sánh phải thống nhất:

- Quy định canonical format cho principal.
- Xác định realm/domain và quy tắc phân biệt hoa thường.
- Xử lý alias theo directory hoặc identity provider đáng tin cậy.
- Không tự loại bỏ phần realm hoặc tenant nếu nó có ý nghĩa bảo mật.
- Không chuẩn hóa chuỗi theo cách làm hai principal khác nhau trở thành một.

Audit event nên giữ tối thiểu:

| Trường | Mục đích |
| --- | --- |
| Authenticated identity | Ai đã chứng minh credential |
| Requested authorization identity | Client yêu cầu đại diện ai |
| Effective authorization identity | Phiên thực sự được cấp dưới danh tính nào |
| SASL mechanism | Cơ chế đã thương lượng |
| QOP | Mức bảo vệ dữ liệu đã thương lượng |
| Service/server identity | Dịch vụ đích |
| Decision and reason code | Chấp nhận/từ chối và lý do |
| Timestamp and connection/request ID | Truy vết sự kiện |

Không ghi password, raw token, keytab, challenge bí mật hoặc payload chứa credential. Log phải được bảo vệ khỏi sửa đổi và giới hạn quyền truy cập.

## 15. Lifecycle, lỗi và sử dụng đồng thời

`SaslClient` và `SaslServer` là đối tượng có trạng thái của một phiên. Không chia sẻ một instance cho nhiều connection hoặc nhiều thread xử lý đồng thời.

Thực hành:

- Tạo SASL client/server riêng cho mỗi connection.
- Giới hạn số vòng challenge-response, kích thước token và thời gian handshake.
- Xử lý `SaslException` như lỗi xác thực/protocol; không tiếp tục session chưa hoàn tất.
- Đóng hoặc dispose SASL state theo lifecycle của connection bằng `dispose()` khi kết thúc.
- Chỉ chuyển sang application protocol sau khi exchange hoàn tất và authorization đã được chấp nhận.
- Nếu SASL security layer được thương lượng, áp dụng wrap/unwrap cho mọi message thuộc phạm vi bảo vệ.
- Không gọi wrap/unwrap sau khi dispose hoặc khi session chưa complete.

Provider có thể phát sinh exception khác nhau theo mechanism. Hãy xử lý lỗi theo policy, trả thông báo bên ngoài đủ tổng quát và giữ chi tiết kỹ thuật trong log bảo vệ.

## 16. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng authcid làm quyền ứng dụng mà không kiểm tra policy | Authentication bị nhầm thành authorization | Tách principal xác thực và effective principal |
| Tin authzid client gửi lên | Người dùng có thể yêu cầu đại diện tài khoản đặc quyền | Dùng AuthorizeCallback và deny by default |
| Cho phép mọi authcid đại diện mọi authzid | Tạo đường impersonation/confused deputy | Policy theo principal, service, tenant và scope |
| Lấy getAuthorizationID() trước khi complete | Session chưa có identity hiệu lực | Chỉ đọc sau isComplete() |
| Chỉ ghi authzid vào audit | Mất dấu người thực sự đăng nhập | Ghi cả authenticated ID và effective authorization ID |
| Dùng PLAIN không có TLS | Password có thể bị đọc trên đường truyền | Chỉ dùng PLAIN trên TLS đã xác thực |
| Nghĩ QOP auth có mã hóa | Dữ liệu sau SASL có thể không được bảo vệ | Kiểm tra negotiated QOP; dùng TLS hoặc auth-int/auth-conf theo policy |
| Không kiểm tra mechanism được provider hỗ trợ | Factory có thể trả null hoặc cơ chế không được triển khai | Kiểm tra provider, fail nếu không có mechanism được phép |
| Fallback xuống mechanism yếu | Downgrade attack hoặc mất policy | Chỉ chấp nhận danh sách mechanism đã cấu hình |
| Chia sẻ SaslServer giữa các connection | Trộn trạng thái challenge và identity | Tạo instance riêng cho mỗi connection |
| Không canonicalize identity | Bypass policy do alias/case/realm khác nhau | Chuẩn hóa theo quy tắc directory và realm |
| Coi SASL authorization là phân quyền mọi thao tác | Principal hợp lệ có thể vượt quyền resource | Kiểm tra authorization cho từng operation/resource |
| Log credential hoặc token | Lộ bí mật xác thực | Redact secret, giới hạn và bảo vệ audit log |

## 17. Bài tập thực hành

### Bài 1 — Phân biệt authcid và authzid

Alice xác thực thành công nhưng yêu cầu authzid là `billing-admin`. Hai giá trị này có vai trò gì?

**Đáp án:** authcid là danh tính đã chứng minh của Alice; authzid là danh tính mà phiên yêu cầu được đại diện. Server phải kiểm tra Alice có quyền đại diện billing-admin không.

### Bài 2 — AuthorizeCallback

Callback nào chuyển authcid và authzid tới server policy?

**Đáp án:** `AuthorizeCallback`; đọc bằng `getAuthenticationID()` và `getAuthorizationID()`, trả kết quả bằng `setAuthorized()`.

### Bài 3 — Danh tính hiệu lực

Khi nào server nên gọi `SaslServer.getAuthorizationID()`?

**Đáp án:** sau khi `server.isComplete()` trả true và authorization đã được mechanism/callback chấp nhận.

### Bài 4 — Deny by default

Policy không tìm thấy quan hệ giữa authcid và authzid. Nên chấp nhận hay từ chối?

**Đáp án:** từ chối. Chỉ cấp quyền đại diện khi có grant rõ ràng.

### Bài 5 — QOP

`auth`, `auth-int` và `auth-conf` khác nhau thế nào?

**Đáp án:** auth chỉ xác thực; auth-int bổ sung integrity; auth-conf bổ sung integrity và confidentiality cho security layer SASL.

### Bài 6 — PLAIN

SASL PLAIN có tự mã hóa password không?

**Đáp án:** không. Chỉ dùng trên TLS đã xác thực server hoặc channel bảo vệ tương đương.

### Bài 7 — Mechanism provider

Ứng dụng yêu cầu SCRAM-SHA-256 nhưng factory trả null. Có nên tự fallback xuống CRAM-MD5?

**Đáp án:** không. Báo không có provider hỗ trợ mechanism được policy cho phép và bổ sung provider phù hợp.

### Bài 8 — Audit

Một phiên đại diện service account cần ghi những identity nào?

**Đáp án:** authenticated identity của người thực hiện, requested authorization identity và effective authorization identity sau khi policy chấp nhận.

## Ghi nhớ

- Authcid trả lời ai đã xác thực; authzid trả lời phiên được yêu cầu hành động dưới danh tính nào.
- Authentication thành công không đồng nghĩa authorization được chấp nhận.
- Authzid do client gửi là yêu cầu không đáng tin cậy cho tới khi server kiểm tra.
- `AuthorizeCallback` là điểm tích hợp policy authcid → authzid trong Java SASL.
- Chỉ dùng `SaslServer.getAuthorizationID()` sau khi exchange hoàn tất; dùng danh tính hiệu lực cho session và giữ authcid cho audit.
- Java có `javax.security.sasl` từ Java 5; provider/mechanism thực tế phụ thuộc runtime và thư viện cài đặt.
- Ưu tiên mechanism hiện hành như GSSAPI, SCRAM-SHA-256, EXTERNAL hoặc OAUTHBEARER khi hệ sinh thái hỗ trợ; PLAIN chỉ trên channel được bảo vệ.
- QOP auth không mã hóa dữ liệu; kiểm tra QOP đã thương lượng và dùng TLS/security layer phù hợp.
- Quyền đại diện phải có scope, tenant, resource và thời hạn rõ ràng; deny by default để tránh confused deputy.
- Ghi audit cả authenticated identity, requested authzid và effective authzid; không log credential hoặc token.
