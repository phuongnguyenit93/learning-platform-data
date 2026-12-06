# Lựa chọn cơ chế từ nhà cung cấp và chính sách hiện hành

## 1. Bối cảnh và mục tiêu

SASL (Simple Authentication and Security Layer) tách phần xác thực khỏi giao thức ứng dụng. SMTP, IMAP, LDAP, XMPP và nhiều giao thức khác có thể dùng SASL để thương lượng một cơ chế xác thực như SCRAM, GSSAPI, EXTERNAL hoặc OAUTHBEARER.

Trong Java, package `javax.security.sasl` cung cấp API để ứng dụng tạo SASL client/server mà không phải tự triển khai từng cơ chế. Cơ chế cụ thể đến từ provider được đăng ký trong Java Security architecture. Vì vậy, một tên cơ chế có trong tiêu chuẩn không đồng nghĩa runtime hiện tại đã cài provider hỗ trợ nó.

Khi lựa chọn cơ chế, ứng dụng cần kết hợp ba nguồn thông tin:

1. **Cơ chế do peer quảng bá:** server và client phải có giao thức chung để trao đổi danh sách cơ chế được hỗ trợ.
2. **Cơ chế provider cài đặt:** các `SaslClientFactory` và `SaslServerFactory` hiện có trong runtime.
3. **Chính sách bảo mật của ứng dụng:** allowlist, yêu cầu TLS, channel binding, xác thực server, QOP và quy tắc loại bỏ cơ chế yếu hoặc lỗi thời.

Java 5 đã có API SASL chuẩn và cơ chế provider. Những API này vẫn có ý nghĩa trong ứng dụng Java hiện đại, nhưng việc triển khai production phải chạy trên JDK còn được duy trì và dùng cơ chế mật mã phù hợp chính sách hiện hành.

Sau bài học, bạn có thể:

- Liệt kê các factory SASL do provider đăng ký.
- Kiểm tra mechanism names mà factory hỗ trợ.
- Giao giữa danh sách cơ chế peer quảng bá với allowlist cục bộ.
- Tạo SASL client/server bằng `Sasl.createSaslClient()` và `createSaslServer()`.
- Dùng policy properties để lọc cơ chế theo thuộc tính bảo mật.
- Phân biệt xác thực với security layer `auth`, `auth-int`, `auth-conf`.
- Chọn cơ chế hiện hành theo khả năng triển khai, TLS và channel binding.
- Nhận diện cơ chế obsolete hoặc chỉ dùng cho tương thích cũ.

## 2. SASL mechanism và provider

Một SASL mechanism định nghĩa cách hai phía trao đổi challenge/response và xác minh danh tính. Ví dụ:

- `SCRAM-SHA-256`: xác thực challenge-response dựa trên mật khẩu và SHA-256.
- `GSSAPI`: tích hợp xác thực Kerberos/GSS-API trong môi trường phù hợp.
- `EXTERNAL`: dùng thông tin xác thực đã được cung cấp bởi lớp bảo vệ bên ngoài, thường là TLS client certificate.
- `OAUTHBEARER`: dùng OAuth 2.0 bearer token trong giao thức hỗ trợ.
- `PLAIN`: gửi thông tin xác thực dạng rõ trong SASL exchange; chỉ dùng khi kênh bên dưới đã được bảo vệ bằng TLS hoặc cơ chế tương đương.

Java không hard-code toàn bộ mechanism vào lớp `Sasl`. Các provider cài đặt factory:

| Factory | Vai trò |
| --- | --- |
| `SaslClientFactory` | Tạo `SaslClient` cho phía khởi tạo xác thực. |
| `SaslServerFactory` | Tạo `SaslServer` cho phía tiếp nhận xác thực. |

Một provider có thể hỗ trợ một số cơ chế, nhiều cơ chế hoặc không có cơ chế phù hợp. Cùng một ứng dụng có thể chạy trên các JDK/provider khác nhau và nhận tập mechanism khác nhau.

Không suy luận khả năng hỗ trợ từ tên JDK, tên provider hoặc tài liệu của một máy phát triển. Hãy kiểm tra factory trong đúng runtime triển khai và xác minh bằng tích hợp với peer thật.

## 3. Liệt kê factory do provider đăng ký

API `Sasl` cho phép duyệt các factory client và server:

~~~java
import java.util.Enumeration;
import java.util.HashMap;
import java.util.Map;
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClientFactory;
import javax.security.sasl.SaslServerFactory;

Map<String, Object> props = new HashMap<String, Object>();
props.put(Sasl.POLICY_NOPLAINTEXT, "true");

Enumeration clientFactories = Sasl.getSaslClientFactories();
while (clientFactories.hasMoreElements()) {
    SaslClientFactory factory =
            (SaslClientFactory) clientFactories.nextElement();
    String[] mechanisms = factory.getMechanismNames(props);

    for (int i = 0; i < mechanisms.length; i++) {
        System.out.println("Client: " + mechanisms[i]);
    }
}

Enumeration serverFactories = Sasl.getSaslServerFactories();
while (serverFactories.hasMoreElements()) {
    SaslServerFactory factory =
            (SaslServerFactory) serverFactories.nextElement();
    String[] mechanisms = factory.getMechanismNames(props);

    for (int i = 0; i < mechanisms.length; i++) {
        System.out.println("Server: " + mechanisms[i]);
    }
}
~~~

`getSaslClientFactories()` và `getSaslServerFactories()` trả về các factory đã được đăng ký qua Java Security provider. `getMechanismNames(props)` trả tên các cơ chế mà factory có thể tạo theo các thuộc tính chính sách được truyền vào.

Ví dụ dùng `POLICY_NOPLAINTEXT` để yêu cầu factory loại cơ chế gửi mật khẩu dạng rõ. Đây là một bộ lọc hữu ích, nhưng không thay thế allowlist cụ thể và đánh giá TLS/QOP của ứng dụng.

Kết quả liệt kê chỉ cho biết factory tuyên bố hỗ trợ. Nó chưa chứng minh cơ chế có thể hoàn tất xác thực với peer, credential, TLS context và callback handler đang dùng.

## 4. Cơ chế được đăng ký không đồng nghĩa cơ chế có sẵn

IANA duy trì registry tên SASL mechanism và trạng thái sử dụng. Registry phân loại mục đích sử dụng như COMMON, LIMITED hoặc OBSOLETE; đây là thông tin đăng ký và mức độ sử dụng, không phải chứng nhận rằng một mechanism an toàn cho mọi ứng dụng.

Một số ví dụ thường gặp trong hệ thống hiện nay:

| Mechanism | Vai trò và chính sách lựa chọn |
| --- | --- |
| `SCRAM-SHA-256-PLUS` | Ưu tiên khi cả hai phía hỗ trợ đúng channel binding TLS. |
| `SCRAM-SHA-256` | Lựa chọn challenge-response tốt khi không có biến thể channel binding phù hợp. |
| `GSSAPI` | Phù hợp môi trường Kerberos có quản lý ticket, principal và cấu hình realm. |
| `EXTERNAL` | Phù hợp khi danh tính đã được xác thực ở lớp bên ngoài, ví dụ mutual TLS. |
| `OAUTHBEARER` | Dùng khi giao thức và provider hỗ trợ OAuth 2.0 bearer token; bắt buộc bảo vệ token bằng TLS. |
| `PLAIN` | Chỉ cân nhắc cho tương thích khi TLS đã được xác thực và bảo vệ đầy đủ; bản thân mechanism không cung cấp mã hóa hay integrity. |

Một số cơ chế cần tránh trong thiết kế mới:

- `DIGEST-MD5` được registry đánh dấu OBSOLETE.
- `LOGIN` và `XOAUTH2` không phải lựa chọn chuẩn hiện hành trong registry SASL; không nhầm tên cơ chế do một sản phẩm tự định nghĩa với cơ chế chuẩn.
- `CRAM-MD5` chỉ có mức sử dụng hạn chế và dựa trên MD5; không chọn cho hệ thống mới.
- `NTLM` có phạm vi tương thích riêng và không nên là mặc định cho thiết kế mới.
- `SPNEGO` và `SPNEGO-PLUS` có trạng thái MUST NOT be used trong registry SASL; không chọn chúng như cơ chế SASL mới.

Danh sách này là định hướng chọn cơ chế. Nếu một giao thức hoặc hệ thống cũ còn bắt buộc cơ chế không còn phù hợp, hãy xử lý như một ngoại lệ tương thích có thời hạn, cô lập phạm vi và lập kế hoạch loại bỏ. Không hạ chính sách toàn hệ thống chỉ để một peer cũ kết nối được.

## 5. Lấy danh sách cơ chế được peer quảng bá

SASL không tự định nghĩa một lệnh mạng chung để lấy danh sách mechanism cho mọi giao thức. Giao thức ứng dụng quyết định cách server quảng bá danh sách; ví dụ SMTP, IMAP, LDAP và XMPP có quy tắc trao đổi riêng.

Ứng dụng client cần:

1. Đọc danh sách mechanism từ peer theo đúng giao thức.
2. Chuẩn hóa và kiểm tra tên theo quy tắc của SASL.
3. Loại các tên không nằm trong allowlist cục bộ.
4. Giao danh sách còn lại cho API SASL theo thứ tự ưu tiên của client.
5. Xử lý trường hợp không có cơ chế chung.

Không tin danh sách do peer quảng bá như một chính sách an toàn. Server có thể không hỗ trợ cơ chế mạnh, bị cấu hình sai hoặc bị một trung gian can thiệp nếu thương lượng chưa được bảo vệ. Client phải áp dụng allowlist và chính sách riêng, không tự động chấp nhận cơ chế yếu nhất mà hai bên cùng có.

### 5.1. Thứ tự ưu tiên thuộc chính sách client

Ví dụ allowlist theo thứ tự ưu tiên:

~~~java
String[] localPreference = new String[] {
    "SCRAM-SHA-256-PLUS",
    "SCRAM-SHA-256",
    "GSSAPI",
    "EXTERNAL",
    "OAUTHBEARER"
};
~~~

Danh sách trên chỉ là chính sách minh họa. Ứng dụng phải bỏ cơ chế không phù hợp với giao thức, credential, provider hoặc TLS channel hiện tại. Ví dụ `EXTERNAL` chỉ có ý nghĩa khi lớp ngoài đã xác thực danh tính; `GSSAPI` cần môi trường Kerberos; `OAUTHBEARER` cần token và giao thức tích hợp OAuth.

Không tự thêm `PLAIN` vào fallback chung. Nếu bắt buộc hỗ trợ PLAIN để tương thích, chỉ bật trong nhánh cấu hình riêng sau khi xác nhận TLS đang hoạt động và certificate của server đã được kiểm tra.

### 5.2. Giao danh sách peer, allowlist và provider

Ví dụ dưới đây tạo danh sách cơ chế theo thứ tự ưu tiên cục bộ, chỉ giữ cơ chế đồng thời được peer quảng bá và có client factory trong runtime:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Enumeration;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClientFactory;

public static String[] selectClientMechanisms(
        String[] peerOffers,
        String[] localPreference,
        Map<String, ?> props) {

    Set<String> peer = new HashSet<String>(
            Arrays.asList(peerOffers));
    Set<String> installed = new HashSet<String>();

    Enumeration<SaslClientFactory> factories =
            Sasl.getSaslClientFactories();
    while (factories.hasMoreElements()) {
        SaslClientFactory factory = factories.nextElement();
        String[] names = factory.getMechanismNames(props);
        installed.addAll(Arrays.asList(names));
    }

    List<String> selected = new ArrayList<String>();
    for (int i = 0; i < localPreference.length; i++) {
        String mechanism = localPreference[i];
        if (peer.contains(mechanism) && installed.contains(mechanism)) {
            selected.add(mechanism);
        }
    }

    return selected.toArray(new String[selected.size()]);
}
~~~

Hàm này chỉ thực hiện giao ba danh sách. Allowlist chính là `localPreference`; `peerOffers` đến từ parser của giao thức; `installed` được lấy từ các factory SASL trong runtime. Sau khi chọn, ứng dụng vẫn cần kiểm tra điều kiện riêng như TLS/channel binding, credential, QOP và chính sách cho từng mechanism.

Nếu mảng kết quả rỗng, không có cơ chế nào đáp ứng đồng thời ba điều kiện. Từ chối kết nối hoặc yêu cầu cấu hình peer/provider phù hợp; không tự thêm một cơ chế yếu để làm cho kết nối thành công.

## 6. Tạo SASL client

Chữ ký chính:

~~~java
Sasl.createSaslClient(
        String[] mechanisms,
        String authorizationId,
        String protocol,
        String serverName,
        Map<String, ?> props,
        CallbackHandler callbackHandler)
~~~

Ví dụ:

~~~java
import java.util.HashMap;
import java.util.Map;
import javax.security.auth.callback.CallbackHandler;
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClient;
import javax.security.sasl.SaslException;

String[] mechanisms = new String[] {
    "SCRAM-SHA-256-PLUS",
    "SCRAM-SHA-256"
};

Map<String, Object> props = new HashMap<String, Object>();
props.put(Sasl.POLICY_NOPLAINTEXT, "true");
props.put(Sasl.SERVER_AUTH, "true");
props.put(Sasl.QOP, "auth");

CallbackHandler callbackHandler = credentialCallbackHandler;

SaslClient client = Sasl.createSaslClient(
        mechanisms,
        null,               // authorizationId: dùng mặc định theo cơ chế
        "my-protocol",
        "service.example.com",
        props,
        callbackHandler);

if (client == null) {
    throw new SaslException(
            "No installed provider can create an allowed SASL client");
}
~~~

`mechanisms` là danh sách theo thứ tự ưu tiên của client, sau khi đã giao với cơ chế server quảng bá và allowlist. `protocol` và `serverName` phải khớp định danh dịch vụ mà giao thức yêu cầu; chúng có thể ảnh hưởng đến Kerberos service principal hoặc cơ chế cụ thể.

`authorizationId` là danh tính mà client muốn hành động thay mặt. Nó khác authentication identity mà cơ chế xác minh. Chỉ đặt giá trị này khi giao thức và máy chủ cho phép ủy quyền; không dùng nó thay username đăng nhập một cách tùy tiện.

`createSaslClient()` có thể trả `null` nếu không provider nào tạo được client cho danh sách mechanism và thuộc tính đã đưa vào. Điều này khác với lỗi xác thực: lúc đó quá trình SASL exchange chưa bắt đầu. Hãy ghi nhận provider/mechanism được yêu cầu và xử lý fallback theo allowlist, không tự chuyển sang cơ chế yếu hơn.

## 7. Tạo SASL server

Server chỉ nên tạo cơ chế mà chính sách triển khai cho phép và mà client đã chọn trong quá trình thương lượng của giao thức:

~~~java
Map<String, Object> props = new HashMap<String, Object>();
props.put(Sasl.POLICY_NOPLAINTEXT, "true");
props.put(Sasl.QOP, "auth-conf,auth-int,auth");

SaslServer server = Sasl.createSaslServer(
        selectedMechanism,
        "my-protocol",
        "service.example.com",
        props,
        serverCallbackHandler);

if (server == null) {
    throw new SaslException(
            "No installed provider can create the selected SASL server");
}
~~~

Server không nên chấp nhận bất kỳ mechanism nào chỉ vì provider có factory. `selectedMechanism` phải nằm trong allowlist server, được giao thức cho phép và đáp ứng chính sách TLS/QOP/credential. Nếu client chọn cơ chế không được phép, từ chối xác thực.

`createSaslServer()` trả `null` khi không provider nào tạo được server cho cơ chế và cấu hình đó. Hãy phân biệt lỗi thiếu provider với lỗi credential hoặc lỗi trong challenge-response.

## 8. Policy properties của SASL

Các thuộc tính chuẩn trong lớp `Sasl` cho phép yêu cầu một số đặc tính. Provider có thể dùng chúng khi liệt kê mechanism và tạo client/server.

| Constant | Ý nghĩa chính sách |
| --- | --- |
| `Sasl.POLICY_NOPLAINTEXT` | Không dùng cơ chế gửi mật khẩu dạng rõ. |
| `Sasl.POLICY_NOACTIVE` | Không dùng cơ chế dễ bị tấn công chủ động theo định nghĩa policy SASL. |
| `Sasl.POLICY_NODICTIONARY` | Không dùng cơ chế dễ bị tấn công từ điển theo policy. |
| `Sasl.POLICY_NOANONYMOUS` | Không cho phép cơ chế anonymous. |
| `Sasl.POLICY_FORWARD_SECRECY` | Yêu cầu thuộc tính forward secrecy nếu cơ chế/provider hỗ trợ. |
| `Sasl.POLICY_PASS_CREDENTIALS` | Yêu cầu cơ chế có thể truyền credential theo đặc tả SASL. |

Ví dụ:

~~~java
Map<String, Object> props = new HashMap<String, Object>();
props.put(Sasl.POLICY_NOPLAINTEXT, "true");
props.put(Sasl.POLICY_NOANONYMOUS, "true");
props.put(Sasl.POLICY_NODICTIONARY, "true");
props.put(Sasl.SERVER_AUTH, "true");
~~~

Các policy flag là yêu cầu đối với provider/mechanism, không phải phép kiểm tra độc lập do ứng dụng tự thực hiện. Không phải provider nào cũng hỗ trợ mọi thuộc tính hoặc diễn giải chúng giống nhau trong mọi cơ chế. Kiểm tra tài liệu provider, danh sách mechanism trả về và kết quả xác thực thực tế.

`POLICY_NOPLAINTEXT` không có nghĩa mọi dữ liệu sau xác thực đã được mã hóa. Nó liên quan đến cách cơ chế xử lý password; bảo vệ dữ liệu ứng dụng sau xác thực được quyết định bởi QOP security layer hoặc TLS.

## 9. QOP: xác thực, integrity và confidentiality

SASL có thuộc tính Quality of Protection (QOP):

| Giá trị | Ý nghĩa |
| --- | --- |
| `auth` | Chỉ xác thực; SASL không cung cấp integrity/confidentiality layer cho dữ liệu ứng dụng tiếp theo. |
| `auth-int` | Có integrity protection cho dữ liệu ứng dụng. |
| `auth-conf` | Có integrity và confidentiality protection cho dữ liệu ứng dụng. |

Client có thể đưa danh sách ưu tiên:

~~~java
props.put(Sasl.QOP, "auth-conf,auth-int,auth");
~~~

Server cũng cấu hình tập QOP được chấp nhận. Hai bên thương lượng giá trị chung mà mechanism/provider hỗ trợ. Sau khi hoàn tất, đọc thuộc tính đã thương lượng:

~~~java
String qop = (String) client.getNegotiatedProperty(Sasl.QOP);
~~~

Nếu ứng dụng yêu cầu `auth-conf`, không được tiếp tục như thể chỉ có `auth` là đủ khi thương lượng không đạt yêu cầu. Từ chối kết nối hoặc chọn một cơ chế/kênh bảo vệ khác theo chính sách.

QOP là khả năng của SASL mechanism. Không phải cơ chế nào cũng cung cấp security layer. Ví dụ OAUTHBEARER và PLAIN không tự bảo vệ integrity/confidentiality cho dữ liệu ứng dụng sau xác thực; TLS vẫn cần thiết nếu cần bảo vệ kênh.

## 10. TLS, channel binding và chống downgrade

SASL và TLS giải quyết các lớp vấn đề khác nhau:

- TLS bảo vệ kênh truyền, xác thực server bằng certificate và có thể xác thực client bằng certificate.
- SASL xác thực ở lớp ứng dụng và có thể thương lượng security layer tùy mechanism.
- Channel binding liên kết kết quả xác thực SASL với kênh bảo mật bên dưới để giảm nguy cơ một kẻ trung gian tách hai lớp bảo mật.

Nếu peer quảng bá danh sách mechanism qua kênh chưa được bảo vệ, một trung gian có thể loại bỏ cơ chế mạnh và chỉ để lại cơ chế yếu hơn. Đây là downgrade attack. Chính sách nên:

1. Thiết lập TLS trước SASL khi giao thức hỗ trợ và xác thực certificate đầy đủ.
2. Ưu tiên biến thể channel binding như `SCRAM-SHA-256-PLUS` khi cả hai phía triển khai đúng.
3. Không tự hạ xuống mechanism yếu khi cơ chế ưu tiên thất bại vì lỗi xác thực hoặc lỗi bảo mật.
4. Bảo vệ danh sách mechanism và quá trình thương lượng theo quy tắc của giao thức.
5. Ghi log lý do lựa chọn/từ chối mà không ghi password, bearer token hoặc challenge nhạy cảm.

Channel binding phải dùng dữ liệu từ đúng TLS session và đúng loại binding mà mechanism quy định. Không tự tạo chuỗi channel-binding, không tái sử dụng giá trị từ kết nối khác và không coi tên `-PLUS` đơn thuần là bằng chứng đã binding đúng.

## 11. Chính sách lựa chọn theo nhóm cơ chế

### 11.1. SCRAM-SHA-256 và SCRAM-SHA-256-PLUS

SCRAM dùng challenge-response và salted password verifier thay vì gửi password dạng rõ trong SASL exchange. Với hệ thống mới, SHA-256 là lựa chọn phù hợp hơn các biến thể SHA-1 cũ.

- Ưu tiên `SCRAM-SHA-256-PLUS` khi channel binding được hỗ trợ và cấu hình đúng.
- Dùng `SCRAM-SHA-256` khi không thể dùng PLUS nhưng vẫn đáp ứng chính sách.
- Kiểm tra cấu hình iteration count, salt và lưu trữ verifier ở server theo RFC.
- Không tự hạ về SCRAM-SHA-1 hoặc mechanism yếu hơn nếu chính sách yêu cầu SHA-256.

SCRAM không tự cung cấp confidentiality cho dữ liệu ứng dụng sau authentication. Nếu cần bảo vệ payload, dùng TLS hoặc security layer mà mechanism thực sự hỗ trợ.

### 11.2. GSSAPI

`GSSAPI` thường được dùng với Kerberos trong môi trường domain/enterprise. Việc chọn nó cần:

- Principal dịch vụ đúng với protocol và server name.
- Ticket và credential được quản lý theo chính sách Kerberos.
- Đồng bộ thời gian, realm và cấu hình trust phù hợp.
- Cấu hình QOP và kiểm tra security layer đã thương lượng nếu dùng wrap/unwrap.

Không chọn GSSAPI chỉ vì nó có trong provider; nếu hệ thống không có Kerberos infrastructure hoặc service principal không khớp, cơ chế sẽ không hoạt động.

### 11.3. EXTERNAL

`EXTERNAL` sử dụng danh tính đã được xác thực bởi một lớp bên ngoài. Một trường hợp phổ biến là TLS mutual authentication, trong đó client certificate được kiểm tra trước SASL.

SASL EXTERNAL không tự chứng minh certificate hợp lệ. TLS layer phải kiểm tra chain, hostname/identity, expiry, revocation policy và ánh xạ certificate sang account theo chính sách của ứng dụng. Không cho client tự khai một authorization ID rồi xem đó là danh tính đã xác thực.

### 11.4. OAUTHBEARER

`OAUTHBEARER` mang OAuth 2.0 bearer token qua SASL. Bearer token có thể dùng được bởi bất kỳ bên nào nắm giữ nó; do đó TLS là bắt buộc để bảo vệ token trên đường truyền.

Ứng dụng còn phải:

- Lấy token từ authorization server theo flow phù hợp.
- Kiểm tra audience, scope, issuer, expiry và quyền của token ở phía resource server.
- Không log token hoặc nội dung challenge chứa token.
- Xử lý token hết hạn/revocation theo giao thức và chính sách OAuth.

RFC 7628 quy định OAUTHBEARER không cung cấp security layer bảo vệ dữ liệu ứng dụng sau xác thực. Dùng TLS hoặc cơ chế bảo vệ kênh khác cho phần trao đổi tiếp theo.

### 11.5. PLAIN chỉ trong kênh được bảo vệ

SASL PLAIN truyền authorization identity, authentication identity và password trong một thông điệp có thể khôi phục được. Bản thân cơ chế không mã hóa và không bảo vệ integrity.

Chỉ dùng PLAIN khi:

- TLS đã được thiết lập trước SASL hoặc có lớp bảo vệ tương đương.
- Client xác thực certificate/identity của server.
- Server không quảng bá PLAIN trên kết nối không bảo vệ.
- Ứng dụng có lý do tương thích rõ ràng và không có cơ chế phù hợp hơn.

Không bật PLAIN qua kết nối TCP thuần. Không coi `POLICY_NOPLAINTEXT` là thay thế cho việc xác minh TLS.

## 12. Callback và quản lý credential

Provider SASL dùng `CallbackHandler` để lấy thông tin như username, password, realm hoặc quyết định authorization. Các callback phổ biến:

- `NameCallback`: lấy authentication name.
- `PasswordCallback`: lấy password.
- `RealmCallback` và `RealmChoiceCallback`: chọn realm.
- `AuthorizeCallback`: kiểm tra authentication identity có được phép dùng authorization identity yêu cầu hay không.

Ví dụ callback handler cần đặt password và xóa bản sao sau khi provider lấy:

~~~java
import javax.security.auth.callback.Callback;
import javax.security.auth.callback.CallbackHandler;
import javax.security.auth.callback.NameCallback;
import javax.security.auth.callback.PasswordCallback;
import javax.security.auth.callback.UnsupportedCallbackException;
import java.io.IOException;

public final class CredentialHandler implements CallbackHandler {
    private final String userName;
    private final char[] password;

    public CredentialHandler(String userName, char[] password) {
        this.userName = userName;
        this.password = (char[]) password.clone();
    }

    public void handle(Callback[] callbacks)
            throws IOException, UnsupportedCallbackException {
        for (int i = 0; i < callbacks.length; i++) {
            Callback callback = callbacks[i];

            if (callback instanceof NameCallback) {
                ((NameCallback) callback).setName(userName);
            } else if (callback instanceof PasswordCallback) {
                ((PasswordCallback) callback).setPassword(password);
            } else {
                throw new UnsupportedCallbackException(callback);
            }
        }
    }

    public void clear() {
        java.util.Arrays.fill(password, '\u0000');
    }
}
~~~

Ví dụ rút gọn này minh họa callback cơ bản. Provider có thể yêu cầu callback khác; handler production cần hỗ trợ đúng tập callback của cơ chế đã chọn và xử lý `AuthorizeCallback` theo chính sách. Không mặc định mọi SASL mechanism chỉ cần username/password.

`PasswordCallback` có phương thức `clearPassword()`. Sau khi hoàn tất xác thực hoặc khi thất bại, xóa password trong callback và các bản sao mà ứng dụng còn sở hữu. Không ghi credential vào log, exception message hoặc metric label.

Đối với OAUTHBEARER, handler cần cung cấp token theo callback contract của provider; không chuyển bearer token vào `PasswordCallback` trừ khi provider và cơ chế quy định rõ cách đó.

## 13. SASL exchange và vòng đời client/server

SASL API không tự vận chuyển challenge/response. Giao thức ứng dụng phải chuyển byte giữa hai phía:

~~~text
Client                                  Server
  |                                       |
  |---- mechanism / initial response ---->|
  |<------------- challenge --------------|
  |--------------- response ------------->|
  |<------------ challenge/result --------|
  |                                       |
  +---- authentication complete ----------+
~~~

Ở phía client, `SaslClient.evaluateChallenge(byte[])` nhận challenge và trả response. Ở phía server, `SaslServer.evaluateResponse(byte[])` nhận response và có thể trả challenge tiếp theo hoặc `null` khi không cần gửi thêm byte. Giao thức ứng dụng quyết định cách đóng gói, giới hạn kích thước và xử lý trạng thái hoàn tất.

Khi `isComplete()` trả true, có thể lấy thuộc tính đã thương lượng như QOP. Nếu mechanism cung cấp security layer, ứng dụng dùng `wrap()` trước khi gửi dữ liệu và `unwrap()` sau khi nhận dữ liệu. Không gọi security layer trước khi authentication hoàn tất.

Sau khi kết thúc, gọi `dispose()` để giải phóng trạng thái và tài nguyên của client/server. Việc đóng socket hoặc TLS connection vẫn do lớp giao thức quản lý riêng.

## 14. Xử lý provider và lỗi không có mechanism chung

Các trường hợp cần phân biệt:

| Tình huống | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| Factory không liệt kê mechanism | Provider không quảng bá hỗ trợ với policy hiện tại. | Kiểm tra provider, cấu hình và policy; không giả định mechanism tồn tại. |
| `createSaslClient()` trả `null` | Không factory nào tạo được client phù hợp. | Báo không có mechanism chung; chỉ thử lại với allowlist đã phê duyệt. |
| `createSaslServer()` trả `null` | Provider không tạo được server cho cơ chế được chọn. | Từ chối cơ chế và kiểm tra triển khai server/provider. |
| `SaslException` khi tạo hoặc trao đổi | Lỗi cơ chế, callback, cấu hình hoặc protocol exchange. | Ghi mã lỗi an toàn, không log secret; đóng hoặc reset session theo giao thức. |
| Peer không hỗ trợ cơ chế tối thiểu | Hai bên không có lựa chọn đạt chính sách. | Từ chối kết nối; không hạ cấp ngoài chính sách. |

Không tự động fallback sau mọi `SaslException`. Lỗi password sai, server authentication thất bại hoặc channel binding không hợp lệ không phải lý do để thử PLAIN hay mechanism yếu hơn.

## 15. Kiểm thử chính sách lựa chọn

Một bộ kiểm thử nên xác minh cả lựa chọn hợp lệ và hành vi từ chối:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Provider hỗ trợ SCRAM-SHA-256-PLUS và peer quảng bá | Chọn PLUS khi TLS channel binding hợp lệ. |
| Peer không quảng bá PLUS nhưng có SCRAM-SHA-256 | Chọn SCRAM-SHA-256 nếu policy cho phép. |
| Provider không có cơ chế trong allowlist | Không có client/server; báo lỗi rõ ràng. |
| Peer chỉ quảng bá DIGEST-MD5 | Từ chối theo chính sách hiện hành. |
| Peer chỉ quảng bá PLAIN trên TCP không TLS | Từ chối. |
| PLAIN trên TLS đã xác thực và được bật cho tương thích | Chỉ chấp nhận nếu policy riêng cho phép. |
| OAUTHBEARER thiếu TLS | Từ chối vì bearer token không được bảo vệ. |
| Server certificate không hợp lệ | Dừng trước SASL hoặc từ chối kết nối. |
| QOP yêu cầu auth-conf nhưng kết quả chỉ auth | Từ chối, không tiếp tục như thể đã có confidentiality. |
| Input callback không hỗ trợ callback provider yêu cầu | Thất bại rõ ràng; bổ sung handler phù hợp thay vì bỏ qua callback. |
| Credential sai | Từ chối; không fallback sang mechanism yếu hơn. |

Kiểm thử phải chạy trên đúng JDK, provider và cấu hình TLS dự kiến triển khai. Kiểm thử chỉ dựa vào `getMechanismNames()` chưa đủ; cần chạy exchange đầy đủ giữa client và server hoặc với peer tương thích.

## 16. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| Mechanism có trong IANA registry thì JDK chắc chắn hỗ trợ. | Cần provider cài đặt factory; kiểm tra runtime thực tế. |
| Provider liệt kê mechanism nghĩa là xác thực chắc chắn thành công. | Credential, callback, TLS, server và peer vẫn có thể không tương thích. |
| Client nên dùng thứ tự mechanism do server gửi. | Client áp dụng preference và allowlist cục bộ để chống downgrade. |
| `POLICY_NOPLAINTEXT` bảo vệ mọi dữ liệu sau xác thực. | Nó lọc cơ chế xử lý password dạng rõ; QOP/TLS bảo vệ payload. |
| `auth` tương đương `auth-int` hoặc `auth-conf`. | `auth` chỉ xác thực; hai giá trị còn lại cung cấp integrity hoặc confidentiality theo mechanism. |
| SCRAM-SHA-256 tự mã hóa application data. | SCRAM xác thực; dùng TLS hoặc security layer phù hợp cho payload. |
| `-PLUS` chỉ là tên khác của SCRAM. | Biến thể PLUS yêu cầu channel binding được thiết lập đúng. |
| OAUTHBEARER tự bảo vệ bearer token. | Phải dùng TLS để bảo vệ token trên đường truyền. |
| PLAIN an toàn vì nằm trong SASL. | PLAIN không mã hóa; chỉ dùng qua kênh được bảo vệ và xác thực. |
| EXTERNAL tự xác thực certificate. | TLS layer phải xác minh certificate và ánh xạ danh tính. |
| Có thể fallback sang mechanism yếu hơn sau mọi lỗi. | Lỗi credential, TLS hoặc binding phải dừng; không hạ cấp ngoài policy. |
| Một CallbackHandler username/password dùng được cho mọi mechanism. | Provider có thể yêu cầu realm, authorization hoặc token callback khác. |

## 17. Bài tập tự kiểm tra

**Câu 1.** Vì sao phải kiểm tra factory trong runtime thay vì chỉ nhìn IANA registry?

**Đáp án:** Registry ghi nhận tên và trạng thái cơ chế; provider mới quyết định runtime có factory triển khai để tạo client/server hay không.

**Câu 2.** `Sasl.getSaslClientFactories()` dùng để làm gì?

**Đáp án:** Liệt kê các `SaslClientFactory` đã được đăng ký bởi Java Security provider.

**Câu 3.** `Sasl.createSaslClient()` trả `null` có nghĩa gì?

**Đáp án:** Không factory nào tạo được client phù hợp với danh sách mechanism và thuộc tính đã cung cấp.

**Câu 4.** Vì sao client cần allowlist riêng thay vì chấp nhận thứ tự mechanism của server?

**Đáp án:** Để chỉ chọn cơ chế được chính sách cục bộ phê duyệt và giảm nguy cơ downgrade.

**Câu 5.** Khác biệt giữa QOP `auth`, `auth-int` và `auth-conf` là gì?

**Đáp án:** `auth` chỉ xác thực; `auth-int` bổ sung integrity; `auth-conf` bổ sung integrity và confidentiality cho dữ liệu ứng dụng.

**Câu 6.** Khi nào nên ưu tiên `SCRAM-SHA-256-PLUS`?

**Đáp án:** Khi cả hai phía hỗ trợ và channel binding với TLS được thiết lập, xác minh đúng.

**Câu 7.** Vì sao OAUTHBEARER cần TLS?

**Đáp án:** Bearer token có thể bị sử dụng bởi bất kỳ bên nào lấy được token; TLS bảo vệ token khi truyền.

**Câu 8.** PLAIN có thể dùng trên TCP thuần không?

**Đáp án:** Không. Bản thân PLAIN không mã hóa hoặc bảo vệ integrity; chỉ cân nhắc trên kênh TLS đã xác thực hoặc lớp bảo vệ tương đương.

## Ghi nhớ

SASL mechanism đến từ provider, không được bảo đảm có sẵn chỉ vì đã đăng ký tiêu chuẩn. Duyệt `SaslClientFactory`/`SaslServerFactory`, kiểm tra mechanism names, giao danh sách peer quảng bá với allowlist và preference cục bộ, rồi tạo client/server qua API `Sasl`. Dùng policy properties như `POLICY_NOPLAINTEXT`, yêu cầu QOP phù hợp và kiểm tra kết quả đã thương lượng. Ưu tiên SCRAM-SHA-256, biến thể PLUS khi channel binding đúng, GSSAPI trong hạ tầng Kerberos, EXTERNAL khi danh tính TLS đã được xác thực và OAUTHBEARER qua TLS. Chỉ dùng PLAIN trên kênh được bảo vệ cho tương thích có kiểm soát; từ chối mechanism obsolete hoặc fallback làm yếu chính sách.

### Tài liệu tham khảo

- [IANA — SASL Mechanisms Registry](https://www.iana.org/assignments/sasl-mechanisms): tên mechanism, intended usage và trạng thái đăng ký.
- [RFC 4422 — SASL Framework](https://www.rfc-editor.org/rfc/rfc4422): kiến trúc SASL, cơ chế và security layer.
- [RFC 7677 — SCRAM-SHA-256 and SCRAM-SHA-256-PLUS](https://www.rfc-editor.org/rfc/rfc7677): SCRAM SHA-256 và biến thể channel binding.
- [RFC 9266 — Channel Bindings for TLS](https://www.rfc-editor.org/rfc/rfc9266): cập nhật channel binding TLS dùng với cơ chế xác thực.
- [RFC 4752 — GSSAPI SASL Mechanism](https://www.rfc-editor.org/rfc/rfc4752): tích hợp GSS-API/Kerberos với SASL.
- [RFC 4616 — PLAIN SASL Mechanism](https://www.rfc-editor.org/rfc/rfc4616): giới hạn bảo mật và yêu cầu lớp bảo vệ dữ liệu cho PLAIN.
- [RFC 7628 — SASL OAuth Mechanisms](https://www.rfc-editor.org/rfc/rfc7628): OAUTHBEARER và yêu cầu bảo vệ bearer token.
- [Java SE API — javax.security.sasl](https://docs.oracle.com/javase/8/docs/api/javax/security/sasl/package-summary.html): SASL factories, client/server và policy properties trong JCA.
