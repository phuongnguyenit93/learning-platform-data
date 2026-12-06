# CallbackHandler và việc cung cấp thông tin xác thực

## 1. CallbackHandler đứng ở đâu trong SASL?

`CallbackHandler` là điểm nối giữa cơ chế SASL và ứng dụng đang chạy. Khi một cơ chế cần tên đăng nhập, mật khẩu, realm hoặc quyết định ủy quyền, nó gửi một mảng `Callback` tới phương thức `handle(Callback[])`. Ứng dụng đọc yêu cầu đó, lấy dữ liệu từ nguồn credential phù hợp và điền kết quả vào từng callback.

`CallbackHandler` không tự gửi mật khẩu qua mạng, không tự thực hiện handshake TLS và không quyết định thuật toán SASL. Nó chỉ cung cấp dữ liệu hoặc quyết định cục bộ mà cơ chế SASL yêu cầu.

Ví dụ, một SASL client có thể cần:

- Tên người dùng qua `NameCallback`.
- Mật khẩu qua `PasswordCallback`.
- Realm qua `RealmCallback` hoặc `RealmChoiceCallback`.

Một SASL server có thể cần:

- Tên định danh được gửi trong thông điệp xác thực.
- Mật khẩu hoặc credential verifier lấy từ kho xác thực.
- Quyết định có cho phép một authentication identity hành động dưới một authorization identity hay không, thông qua `AuthorizeCallback`.

`CallbackHandler` thuộc JAAS package `javax.security.auth.callback`. SASL API trong `javax.security.sasl` được đưa vào Java 5 và vẫn là API chuẩn cho tích hợp xác thực theo cơ chế. Các ví dụ trong bài dùng cú pháp Java 5; triển khai thực tế phải chạy trên JDK còn được hỗ trợ và chọn SASL mechanism phù hợp với chính sách bảo mật hiện tại.

## 2. Luồng xác thực SASL và vai trò của callback

SASL là framework xác thực và tùy chọn thiết lập security layer giữa client và server. Ứng dụng giao thức chịu trách nhiệm chuyển các token SASL giữa hai đầu; SASL mechanism xử lý challenge-response; CallbackHandler cung cấp dữ liệu cục bộ khi mechanism cần.

Luồng tổng quát:

1. Client và server thống nhất hoặc lựa chọn SASL mechanism mà cả hai hỗ trợ.
2. Ứng dụng tạo `SaslClient` hoặc `SaslServer` với `CallbackHandler` tương ứng.
3. Client tạo token đầu tiên nếu mechanism yêu cầu.
4. Ứng dụng gửi token qua giao thức của nó.
5. Server đưa token vào `SaslServer.evaluateResponse(byte[])`.
6. Khi mechanism cần credential hoặc quyết định quyền, nó gọi CallbackHandler.
7. Server tạo challenge tiếp theo hoặc đánh dấu xác thực hoàn tất.
8. Client đưa challenge vào `SaslClient.evaluateChallenge(byte[])`; CallbackHandler có thể được gọi để lấy thông tin cần thiết.
9. Lặp cho đến khi cả hai phía hoàn tất trao đổi.
10. Nếu mechanism thương lượng security layer, ứng dụng bảo vệ dữ liệu tiếp theo bằng `wrap()` và `unwrap()`.

CallbackHandler chỉ được gọi ở phía cần dữ liệu hoặc quyết định cục bộ. Không phải mọi mechanism đều yêu cầu cùng callback, cùng thứ tự callback hoặc cùng số lần gọi.

### 2.1. Callback là yêu cầu cục bộ, không phải token mạng

Một đối tượng `NameCallback` hoặc `PasswordCallback` không được gửi trực tiếp cho peer. Nó là object trong JVM để mechanism hỏi ứng dụng.

Sau khi CallbackHandler điền dữ liệu, mechanism dùng dữ liệu đó để tạo hoặc kiểm tra token SASL. Chính token được ứng dụng giao thức chuyển qua mạng.

Do đó, log mảng callback không phải cách quan sát an toàn. Callback có thể giữ prompt, tên tài khoản, realm hoặc dữ liệu xác thực nhạy cảm.

### 2.2. Client và server có trách nhiệm khác nhau

| Phía | Callback thường gặp | Trách nhiệm |
| --- | --- | --- |
| Client | NameCallback, PasswordCallback, RealmCallback, RealmChoiceCallback | Cung cấp danh tính và secret của người dùng |
| Server | NameCallback, PasswordCallback, AuthorizeCallback, callback riêng của mechanism | Tìm credential, xác minh và quyết định quyền truy cập |
| Cả hai | Callback do provider hoặc mechanism mở rộng | Xử lý đúng theo tài liệu của mechanism |

Bảng chỉ là các trường hợp thường gặp. CallbackHandler phải được thiết kế theo mechanism được cấu hình, không dựa vào giả định rằng mọi SASL provider đều chỉ dùng các callback trên.

## 3. Hợp đồng của CallbackHandler

Interface có một phương thức:

```java
public interface CallbackHandler {
    void handle(Callback[] callbacks)
            throws IOException, UnsupportedCallbackException;
}
```

Ý nghĩa các thành phần:

- `callbacks` chứa các yêu cầu mà mechanism muốn ứng dụng xử lý.
- `IOException` dùng khi không thể lấy dữ liệu từ nguồn credential hoặc xảy ra lỗi I/O trong quá trình xử lý.
- `UnsupportedCallbackException` dùng khi handler không hỗ trợ loại callback được yêu cầu.

Handler phải xử lý mọi callback mà nó nhận diện và từ chối rõ ràng callback không hỗ trợ. Không bỏ qua callback lạ rồi trả về bình thường, vì mechanism có thể tiếp tục với dữ liệu chưa được cung cấp.

### 3.1. Không giả định thứ tự callback

Một lần gọi `handle()` có thể chứa nhiều callback. Handler không nên phụ thuộc cứng vào thứ tự phần tử trong mảng trừ khi tài liệu của mechanism quy định rõ.

Ví dụ phía server có thể cần biết authentication ID trước khi tra mật khẩu. Có thể duyệt mảng lần đầu để lấy NameCallback, sau đó duyệt lần nữa để điền PasswordCallback và xử lý AuthorizeCallback.

### 3.2. Một handler có thể được gọi nhiều lần

Một cơ chế có thể gọi handler nhiều lần trong suốt quá trình xác thực. Mỗi lần gọi có thể yêu cầu dữ liệu khác nhau. Vì vậy:

- Không giả định constructor handler tương ứng với đúng một callback.
- Không xóa secret ngay sau callback đầu tiên nếu mechanism còn cần callback khác.
- Có chính sách giải phóng secret sau khi SASL exchange kết thúc.
- Không giữ trạng thái request dùng chung giữa nhiều kết nối.

### 3.3. Lỗi phải fail closed

Nếu không lấy được password, không xác định được realm hoặc không quyết định được authorization, handler phải báo lỗi hoặc từ chối. Không trả về một giá trị mặc định yếu chỉ để handshake tiếp tục.

Một tài khoản không tồn tại, secret store không sẵn sàng hoặc callback không được hỗ trợ đều cần được phân loại thành lỗi xác thực có thể quan sát ở tầng ứng dụng.

## 4. Các callback phổ biến trong SASL

Callback cụ thể phụ thuộc SASL mechanism. Các callback chuẩn thường gặp:

| Callback | Dữ liệu cần xử lý | Phương thức thường dùng |
| --- | --- | --- |
| `NameCallback` | Authentication name hoặc tên người dùng | `getDefaultName()`, `getName()`, `setName(String)` |
| `PasswordCallback` | Password dạng char array | `setPassword(char[])`, `getPassword()`, `clearPassword()` |
| `RealmCallback` | Realm dạng chuỗi | `getDefaultText()`, `getText()`, `setText(String)` |
| `RealmChoiceCallback` | Chọn một realm trong danh sách | `getChoices()`, `getDefaultChoice()`, `setSelectedIndex(int)` |
| `AuthorizeCallback` | Quyết định authorization identity | `getAuthenticationID()`, `getAuthorizationID()`, `setAuthorized(boolean)`, `setAuthorizedID(String)` |

Callback khác có thể được provider hoặc cơ chế riêng sử dụng. Handler nên chỉ hỗ trợ những callback cần thiết cho mechanism đã chọn và từ chối callback không mong đợi.

## 5. NameCallback: cung cấp authentication identity

`NameCallback` mang prompt và có thể có default name. Client thường điền tên tài khoản mà người dùng đã chọn hoặc ứng dụng đã xác thực trước đó.

Ví dụ:

```java
NameCallback nameCallback = (NameCallback) callbacks[i];

String defaultName = nameCallback.getDefaultName();

nameCallback.setName(configuredUserName);
```

Trong handler thực tế, tên đăng nhập nên đến từ session hoặc danh tính đã được xác thực ở tầng ứng dụng. Không lấy một tên bất kỳ từ callback prompt rồi coi đó là danh tính đã được xác minh.

### 5.1. NameCallback không xác minh người dùng

`setName()` chỉ điền tên để mechanism sử dụng. Nó không chứng minh người gửi sở hữu tài khoản đó. Bằng chứng xác thực đến từ cơ chế SASL và credential tương ứng.

Ở phía server, `getDefaultName()` có thể chứa authentication ID do mechanism trích xuất từ thông điệp. Server dùng định danh đó để tra credential; vẫn phải xác minh password, key hoặc bằng chứng tương ứng.

### 5.2. Không nhầm authentication ID với authorization ID

Authentication ID cho biết chủ thể đã chứng minh danh tính. Authorization ID cho biết chủ thể muốn hành động dưới danh tính nào. Hai giá trị có thể giống nhau, nhưng không bắt buộc.

Ví dụ: một dịch vụ có thể đăng nhập bằng tài khoản kỹ thuật nhưng được phép thao tác trong một tenant hoặc vai trò cụ thể. Việc ánh xạ phải được chính sách server chấp thuận.

## 6. PasswordCallback: cung cấp và bảo vệ mật khẩu

`PasswordCallback` dùng để yêu cầu hoặc chuyển password dưới dạng `char[]`. Kiểu mảng ký tự cho phép ứng dụng ghi đè vùng nhớ sau khi dùng, trong khi `String` là immutable và không thể chủ động xóa nội dung.

Client handler thường lấy secret từ nguồn credential đã được kiểm soát rồi gọi `setPassword(char[])`:

```java
PasswordCallback passwordCallback =
        (PasswordCallback) callbacks[i];

char[] copy = storedPassword.clone();

try {
    passwordCallback.setPassword(copy);
} finally {
    Arrays.fill(copy, '\0');
}
```

`PasswordCallback.setPassword()` lưu bản sao của password theo hợp đồng API. Handler có thể xóa bản sao tạm sau khi setter hoàn tất. Secret gốc của handler vẫn cần được giải phóng khi không còn cần thiết.

### 6.1. Đọc password và xóa bản sao

`getPassword()` trả về bản sao của password. Nếu ứng dụng tự đọc giá trị đó, hãy xóa bản sao sau khi sử dụng:

```java
char[] password = passwordCallback.getPassword();

try {
    // Chỉ sử dụng trong phạm vi cần thiết.
    verifyOrUse(password);
} finally {
    if (password != null) {
        Arrays.fill(password, '\0');
    }
    passwordCallback.clearPassword();
}
```

Trong thực tế, callback thường được mechanism quản lý và provider có trách nhiệm sử dụng/giải phóng dữ liệu của nó. Ứng dụng không nên tự can thiệp vào callback sau khi đã trả quyền điều khiển cho mechanism nếu không sở hữu vòng đời đó. Ví dụ trên minh họa cách xử lý khi chính ứng dụng là bên đọc password.

### 6.2. Không chuyển password sang String

Tránh các cách sau:

```java
String passwordText = new String(password);
logger.info("password=" + passwordText);
```

Tạo String làm phát sinh bản sao immutable có thể tồn tại lâu hơn dự kiến. Không log password, token, response SASL hoặc nội dung callback có thể chứa secret.

### 6.3. Xóa secret trong handler

Một handler giữ password trong field cần có phương thức giải phóng rõ ràng:

```java
public synchronized void clear() {
    Arrays.fill(password, '\0');
}
```

Chỉ gọi clear sau khi SASL exchange đã kết thúc hoặc bị hủy. Nếu handler được dùng đồng thời cho nhiều exchange, thao tác clear có thể phá hỏng một exchange đang chạy. Ưu tiên handler hoặc credential snapshot theo từng phiên xác thực.

Xóa mảng ký tự là biện pháp giảm thời gian secret nằm trong bộ nhớ, không phải bảo đảm xóa mọi bản sao trong JVM, provider hoặc hệ điều hành.

## 7. RealmCallback và RealmChoiceCallback

Một số cơ chế SASL yêu cầu realm để phân biệt miền xác thực. Realm có thể đại diện cho một vùng, domain hoặc namespace tài khoản tùy giao thức.

`RealmCallback` cung cấp một giá trị realm mặc định hoặc cho phép handler đặt realm:

```java
RealmCallback realmCallback =
        (RealmCallback) callbacks[i];

String realm = configuredRealm;

if (realm == null) {
    realm = realmCallback.getDefaultText();
}

if (realm == null) {
    throw new IOException("No SASL realm is configured");
}

realmCallback.setText(realm);
```

`RealmChoiceCallback` được dùng khi mechanism đưa ra nhiều realm để chọn. Handler phải chọn theo cấu hình hoặc chính sách tài khoản, không tùy tiện chọn phần tử đầu tiên.

```java
RealmChoiceCallback choiceCallback =
        (RealmChoiceCallback) callbacks[i];

String[] choices = choiceCallback.getChoices();
int selectedIndex = -1;

for (int j = 0; j < choices.length; j++) {
    if (configuredRealm.equals(choices[j])) {
        selectedIndex = j;
        break;
    }
}

if (selectedIndex < 0) {
    throw new IOException("Configured realm is not available");
}

choiceCallback.setSelectedIndex(selectedIndex);
```

Realm là dữ liệu theo mechanism. Không giả định mọi SASL mechanism đều có realm hoặc cùng cách diễn giải realm.

## 8. AuthorizeCallback: quyết định danh tính được phép hành động

`AuthorizeCallback` thường được dùng phía server sau khi mechanism xác định authentication identity. Nó mang hai giá trị:

- Authentication ID: danh tính đã xác thực.
- Authorization ID: danh tính mà client muốn sử dụng sau xác thực.

Server phải kiểm tra chính sách trước khi gọi `setAuthorized(true)`.

Ví dụ quy tắc mặc định chỉ cho phép hai danh tính giống nhau:

```java
AuthorizeCallback authorizeCallback =
        (AuthorizeCallback) callbacks[i];

String authenticationId =
        authorizeCallback.getAuthenticationID();

String authorizationId =
        authorizeCallback.getAuthorizationID();

boolean allowed = authenticationId != null
        && authenticationId.equals(authorizationId);

authorizeCallback.setAuthorized(allowed);

if (allowed) {
    authorizeCallback.setAuthorizedID(authorizationId);
}
```

Đây là chính sách tối thiểu minh họa. Ứng dụng có thể hỗ trợ impersonation hoặc delegation, nhưng phải kiểm tra quan hệ đó bằng ACL, role mapping hoặc chính sách ủy quyền tập trung.

### 8.1. Không tự động chấp nhận authorization ID

Không làm như sau:

```java
authorizeCallback.setAuthorized(true);
authorizeCallback.setAuthorizedID(
        authorizeCallback.getAuthorizationID()
);
```

Cách này cho phép client tự chọn danh tính hiệu lực mà không có kiểm tra quyền. Đó là lỗi phân quyền nghiêm trọng.

### 8.2. Authorization identity có thể được ánh xạ

Nếu chính sách cho phép một service account hành động dưới một identity khác, server nên trả về identity hiệu lực đã được chuẩn hóa và được chính sách chấp thuận:

```java
String effectiveId = authorizationPolicy.authorize(
        authenticationId,
        authorizationId
);

if (effectiveId == null) {
    authorizeCallback.setAuthorized(false);
} else {
    authorizeCallback.setAuthorized(true);
    authorizeCallback.setAuthorizedID(effectiveId);
}
```

Không dùng giá trị do client yêu cầu làm effective ID nếu policy trả về một identity khác.

## 9. Client CallbackHandler: ví dụ Java 5

Ví dụ dưới đây xử lý NameCallback, PasswordCallback và RealmCallback. Handler nhận dữ liệu từ cấu hình phiên; trong ứng dụng thật, secret nên được nạp từ credential store hoặc secret manager đã được kiểm soát.

```java
import java.io.IOException;
import java.util.Arrays;
import javax.security.auth.callback.Callback;
import javax.security.auth.callback.CallbackHandler;
import javax.security.auth.callback.NameCallback;
import javax.security.auth.callback.PasswordCallback;
import javax.security.sasl.RealmCallback;
import javax.security.auth.callback.UnsupportedCallbackException;

public class ClientSaslCallbackHandler
        implements CallbackHandler {

    private final String userName;
    private final String realm;
    private final char[] password;

    public ClientSaslCallbackHandler(
            String userName,
            String realm,
            char[] password) {

        if (userName == null || password == null) {
            throw new IllegalArgumentException(
                    "userName and password are required"
            );
        }

        this.userName = userName;
        this.realm = realm;
        this.password = (char[]) password.clone();
    }

    public synchronized void handle(Callback[] callbacks)
            throws IOException, UnsupportedCallbackException {

        for (int i = 0; i < callbacks.length; i++) {
            Callback callback = callbacks[i];

            if (callback instanceof NameCallback) {
                NameCallback name = (NameCallback) callback;
                name.setName(userName);

            } else if (callback instanceof PasswordCallback) {
                PasswordCallback passwordRequest =
                        (PasswordCallback) callback;

                char[] copy = (char[]) password.clone();

                try {
                    passwordRequest.setPassword(copy);
                } finally {
                    Arrays.fill(copy, '\0');
                }

            } else if (callback instanceof RealmCallback) {
                RealmCallback realmRequest =
                        (RealmCallback) callback;

                String selectedRealm = realm;

                if (selectedRealm == null) {
                    selectedRealm = realmRequest.getDefaultText();
                }

                if (selectedRealm == null) {
                    throw new IOException(
                            "No SASL realm is configured"
                    );
                }

                realmRequest.setText(selectedRealm);

            } else {
                throw new UnsupportedCallbackException(
                        callback,
                        "Unsupported SASL client callback"
                );
            }
        }
    }

    public synchronized void clear() {
        Arrays.fill(password, '\0');
    }
}
```

Các điểm đáng chú ý:

- Constructor sao chép password để handler sở hữu vùng nhớ riêng.
- `handle()` chỉ xử lý các callback được thiết kế cho client này.
- Bản sao tạm được xóa trong finally.
- Callback không hỗ trợ bị từ chối rõ ràng.
- Phương thức `clear()` chỉ được gọi sau khi phiên SASL đã kết thúc.

Nếu mechanism sử dụng `RealmChoiceCallback` hoặc callback riêng, bổ sung xử lý theo tài liệu của mechanism thay vì bỏ qua.

## 10. Server CallbackHandler: lấy credential và kiểm tra quyền

Server cần tìm credential theo authentication ID rồi để SASL mechanism xác minh bằng chứng từ client. Không nên lưu password plaintext nếu cơ chế triển khai cho phép dùng credential verifier phù hợp. Một số mechanism cần password gốc hoặc dạng verifier đặc thù; chọn kho credential theo yêu cầu chính xác của mechanism.

Ví dụ abstraction cho kho password:

```java
public interface CredentialStore {
    // Trả về một char[] mới do caller sở hữu.
    char[] loadPassword(String authenticationId)
            throws IOException;
}

public interface AuthorizationPolicy {
    // Trả về effective authorization ID; null nghĩa là từ chối.
    String authorize(
            String authenticationId,
            String requestedAuthorizationId)
            throws IOException;
}
```

Server handler có thể xử lý NameCallback, PasswordCallback và AuthorizeCallback. Để không phụ thuộc thứ tự callback, trước tiên lấy authentication ID rồi mới điền password:

```java
import java.io.IOException;
import java.util.Arrays;
import javax.security.sasl.AuthorizeCallback;
import javax.security.auth.callback.Callback;
import javax.security.auth.callback.CallbackHandler;
import javax.security.auth.callback.NameCallback;
import javax.security.auth.callback.PasswordCallback;
import javax.security.auth.callback.UnsupportedCallbackException;

public class ServerSaslCallbackHandler
        implements CallbackHandler {

    private final CredentialStore credentialStore;
    private final AuthorizationPolicy authorizationPolicy;

    public ServerSaslCallbackHandler(
            CredentialStore credentialStore,
            AuthorizationPolicy authorizationPolicy) {

        if (credentialStore == null
                || authorizationPolicy == null) {
            throw new IllegalArgumentException(
                    "credentialStore and authorizationPolicy are required"
            );
        }

        this.credentialStore = credentialStore;
        this.authorizationPolicy = authorizationPolicy;
    }

    public void handle(Callback[] callbacks)
            throws IOException, UnsupportedCallbackException {

        String authenticationId = null;

        for (int i = 0; i < callbacks.length; i++) {
            if (callbacks[i] instanceof NameCallback) {
                NameCallback name = (NameCallback) callbacks[i];

                authenticationId = name.getDefaultName();

                if (authenticationId == null) {
                    authenticationId = name.getName();
                }
            }
        }

        for (int i = 0; i < callbacks.length; i++) {
            Callback callback = callbacks[i];

            if (callback instanceof NameCallback) {
                // Server dùng identity do mechanism cung cấp.
                if (authenticationId == null) {
                    throw new IOException(
                            "SASL authentication identity is missing"
                    );
                }

            } else if (callback instanceof PasswordCallback) {
                if (authenticationId == null) {
                    throw new IOException(
                            "Cannot load password without an identity"
                    );
                }

                PasswordCallback request =
                        (PasswordCallback) callback;

                char[] secret =
                        credentialStore.loadPassword(authenticationId);

                if (secret == null) {
                    throw new IOException(
                            "No credential is available for this identity"
                    );
                }

                try {
                    request.setPassword(secret);
                } finally {
                    Arrays.fill(secret, '\0');
                }

            } else if (callback instanceof AuthorizeCallback) {
                AuthorizeCallback request =
                        (AuthorizeCallback) callback;

                String authnId = request.getAuthenticationID();
                String authzId = request.getAuthorizationID();

                String effectiveId = authorizationPolicy.authorize(
                        authnId,
                        authzId
                );

                if (effectiveId == null) {
                    request.setAuthorized(false);
                } else {
                    request.setAuthorized(true);
                    request.setAuthorizedID(effectiveId);
                }

            } else {
                throw new UnsupportedCallbackException(
                        callback,
                        "Unsupported SASL server callback"
                );
            }
        }
    }
}
```

Ví dụ này là khung tích hợp. CredentialStore phải trả về mảng mới mà caller có thể xóa; nếu store trả về buffer dùng chung, việc xóa sẽ làm hỏng dữ liệu của thành phần khác. Với mechanism không yêu cầu password gốc, hãy ưu tiên verifier hoặc API credential chuyên dụng thay vì buộc lưu plaintext.

### 10.1. Không tiết lộ tài khoản có tồn tại hay không

Thông báo cho client nên tránh phân biệt quá chi tiết giữa tài khoản không tồn tại và mật khẩu sai nếu điều đó tạo ra account enumeration. Server có thể ghi diagnostic nội bộ có kiểm soát nhưng trả lỗi giao thức tổng quát.

Không ghi password, challenge response hoặc credential verifier vào log.

## 11. Tạo SaslClient và SaslServer với CallbackHandler

SASL API nhận CallbackHandler khi tạo client hoặc server. Ứng dụng giao thức vẫn chịu trách nhiệm chuyển token qua kết nối.

Ví dụ tạo client:

```java
Map<String, Object> properties =
        new HashMap<String, Object>();

properties.put(Sasl.QOP, "auth");

SaslClient client = Sasl.createSaslClient(
        new String[] { "SCRAM-SHA-256" },
        null,
        "example-protocol",
        "server.example.com",
        properties,
        callbackHandler
);

if (client == null) {
    throw new IllegalStateException(
            "No provider supports the selected SASL mechanism"
    );
}
```

Tên mechanism ở đây là ví dụ về cơ chế hiện đại; provider triển khai phải được kiểm tra để xác nhận có hỗ trợ. Không giả định mọi JDK đều cài sẵn SCRAM-SHA-256.

Ví dụ tạo server:

```java
SaslServer server = Sasl.createSaslServer(
        "SCRAM-SHA-256",
        "example-protocol",
        "server.example.com",
        properties,
        serverCallbackHandler
);

if (server == null) {
    throw new IllegalStateException(
            "No provider supports the selected SASL mechanism"
    );
}
```

Nếu factory trả về null, mechanism không có provider phù hợp. Đây là lỗi cấu hình/provider, không phải bằng chứng password sai.

### 11.1. Authorization ID khi tạo client

Tham số authorization ID có thể là null để mechanism dùng danh tính mặc định theo hợp đồng của nó. Nếu ứng dụng yêu cầu client hành động dưới identity khác, phải truyền authorization ID rõ ràng và để server kiểm tra qua AuthorizeCallback.

Không coi việc client yêu cầu một authorization ID là quyền đã được cấp.

### 11.2. Xử lý challenge và response

Client xử lý challenge:

```java
byte[] response = client.evaluateChallenge(challengeFromServer);
```

Server xử lý response:

```java
byte[] challenge = server.evaluateResponse(responseFromClient);
```

Token trả về được ứng dụng giao thức chuyển tới peer. Khi `isComplete()` trả true, SASL authentication exchange đã hoàn tất theo mechanism. Ứng dụng vẫn phải kiểm tra kết quả và chính sách cấp quyền trước khi cho phép thao tác nghiệp vụ.

### 11.3. Giải phóng SASL object

Sau khi kết nối kết thúc hoặc xác thực thất bại, gọi `dispose()` trên SaslClient/SaslServer nếu object đã được tạo. Đồng thời gọi phương thức clear của handler do ứng dụng quản lý sau khi không còn callback nào cần secret.

Không chia sẻ một SaslClient hoặc SaslServer cho nhiều phiên kết nối đồng thời. Mỗi exchange cần state và callback context riêng.

## 12. Chọn SASL mechanism và bảo vệ credential

CallbackHandler không làm cho một SASL mechanism yếu trở nên an toàn. Cần chọn mechanism theo threat model và khả năng provider.

Một số lựa chọn có thể gặp trong hệ thống hiện đại:

- **SCRAM-SHA-256 hoặc biến thể mạnh hơn được hệ thống hỗ trợ:** dùng challenge-response và cơ chế xác minh mật khẩu theo thiết kế của SCRAM; phải xác nhận provider và cấu hình thực tế.
- **GSSAPI:** tích hợp Kerberos và credential của môi trường doanh nghiệp; cần quản lý ticket, principal và realm đúng cách.
- **EXTERNAL:** dùng danh tính đã được xác thực ở lớp ngoài, ví dụ chứng thư client trong TLS; lớp SASL phải xác minh cách ánh xạ identity.
- **PLAIN:** chỉ truyền credential khi kênh đã được bảo vệ bằng TLS có xác minh server và chính sách transport bắt buộc mã hóa. Không dùng PLAIN trên kết nối cleartext.

Không thiết kế hệ thống mới dựa vào cơ chế digest dùng MD5 hoặc cơ chế xác thực đã lỗi thời. Nếu một hệ thống cũ vẫn buộc phải tương tác, hãy cô lập và lập kế hoạch thay thế; không lấy chúng làm ví dụ chuẩn cho triển khai mới.

### 12.1. QOP và security layer

SASL có thể thương lượng quality of protection:

| QOP | Ý nghĩa |
| --- | --- |
| `auth` | Chỉ xác thực |
| `auth-int` | Xác thực và bảo vệ toàn vẹn dữ liệu |
| `auth-conf` | Xác thực, toàn vẹn và bảo mật dữ liệu |

Không phải mechanism nào cũng hỗ trợ mọi QOP. Ứng dụng phải kiểm tra QOP đã thương lượng sau khi exchange hoàn tất và chỉ dùng security layer nếu mechanism cung cấp.

Nếu ứng dụng dùng TLS để bảo vệ transport, QOP `auth` có thể là lựa chọn phù hợp cho SASL mechanism chỉ xác thực; TLS vẫn phải được cấu hình độc lập. Không suy ra rằng callback đã cung cấp password nghĩa là dữ liệu sau xác thực được mã hóa.

### 12.2. Xác minh danh tính server

Client cần xác minh đúng server trước khi gửi credential. Với TLS, kiểm tra certificate chain và hostname; không tắt xác minh hostname để vượt qua lỗi chứng thư. SASL mechanism có server authentication riêng cũng phải được cấu hình và kiểm tra theo cơ chế.

## 13. Xử lý callback không hỗ trợ và callback riêng

Một mechanism có thể yêu cầu callback không nằm trong danh sách chuẩn mà handler đã hỗ trợ. Ví dụ provider có thể dùng callback mở rộng để lấy credential đặc thù hoặc tương tác với hệ thống đăng nhập.

Khi nhận callback không hỗ trợ:

```java
throw new UnsupportedCallbackException(
        callback,
        "Callback is not supported by this authentication flow"
);
```

Không ép callback lạ thành NameCallback hoặc PasswordCallback chỉ vì tên prompt có vẻ tương tự. Kiểm tra class, hợp đồng provider và tài liệu mechanism trước khi bổ sung hỗ trợ.

Nếu callback yêu cầu người dùng nhập dữ liệu tương tác, hãy xác định rõ môi trường có giao diện hay không. Server headless không nên chờ console prompt trong request thread; credential phải đến từ nguồn quản lý phù hợp.

## 14. Thread-safety và vòng đời credential

`CallbackHandler` không tự cung cấp bảo đảm thread-safety. Nếu handler chứa password, realm hoặc trạng thái của một request, việc chia sẻ giữa nhiều kết nối có thể gây rò rỉ danh tính hoặc secret.

Các nguyên tắc:

- Tạo handler theo phiên SASL hoặc theo authentication context riêng.
- Không lưu password hiện tại trong static field.
- Không thay đổi identity hoặc secret trong lúc handle đang chạy.
- Không gọi clear khi exchange còn có thể yêu cầu callback.
- Đồng bộ hóa nếu thật sự phải chia sẻ trạng thái mutable.
- Giữ SASL client/server state riêng theo kết nối.
- Giải phóng secret và SASL object sau thành công, thất bại hoặc timeout.

Một handler stateless có thể chia sẻ nếu toàn bộ dependency của nó thread-safe và không giữ credential theo request. Tuy nhiên, cần kiểm tra cách provider gọi handler và bảo đảm các callback không mang trạng thái dùng chung ngoài ý muốn.

## 15. Phân loại lỗi xác thực và xử lý vận hành

| Tình huống | Biểu hiện | Cách xử lý |
| --- | --- | --- |
| Callback không hỗ trợ | UnsupportedCallbackException | Kiểm tra mechanism/provider và bổ sung handler có kiểm soát |
| Credential store lỗi | IOException | Dừng exchange, ghi lỗi nội bộ đã làm sạch |
| Không tìm thấy credential | IOException hoặc lỗi xác thực theo chính sách | Fail closed, tránh tiết lộ tài khoản |
| Password sai | SASL authentication failure | Từ chối phiên, áp dụng rate limit và audit |
| Authorization bị từ chối | AuthorizeCallback không được cấp quyền | Không cho thao tác nghiệp vụ |
| Mechanism không có provider | SaslClient/SaslServer factory trả null | Cài hoặc cấu hình provider được phê duyệt |
| Realm không hợp lệ | Realm callback không được đáp ứng | Kiểm tra realm cấu hình và tài khoản |
| TLS hoặc xác minh server lỗi | Lỗi ở transport/TLS layer | Dừng trước khi gửi credential |
| Exchange timeout hoặc bị hủy | Token exchange không hoàn tất | Hủy state, dispose object và xóa secret |

Không retry vô hạn khi password sai. Áp dụng rate limit, backoff, audit và quy tắc khóa tài khoản theo chính sách hệ thống. Không trả thông tin chi tiết về kho credential cho client.

## 16. Các lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ CallbackHandler tự gửi password qua mạng | Hiểu sai trách nhiệm API | Handler chỉ điền callback cục bộ |
| Chỉ xử lý NameCallback | Mechanism cần Password/Realm sẽ thất bại | Xử lý đúng callback của mechanism |
| Bỏ qua callback không biết | Exchange tiếp tục với dữ liệu thiếu | Ném UnsupportedCallbackException |
| Dùng String cho password | Secret có thể tồn tại lâu trong heap | Dùng char[] và xóa bản sao |
| Log callback hoặc token | Lộ thông tin xác thực | Log metadata đã làm sạch |
| Dùng cùng handler cho nhiều user | Lẫn credential giữa các phiên | Tách handler theo authentication context |
| Đồng nhất authentication ID và authorization ID | Cho phép impersonation sai chính sách | Xác minh qua AuthorizeCallback |
| Luôn setAuthorized(true) | Leo thang quyền | Kiểm tra ACL/role mapping |
| Coi realm là bắt buộc cho mọi mechanism | Handler không tương thích mechanism khác | Xử lý theo callback thực tế |
| Chọn realm đầu tiên tùy tiện | Có thể xác thực sai miền tài khoản | Chọn realm từ cấu hình đã xác thực |
| Dùng PLAIN trên cleartext | Mật khẩu có thể bị đọc trên đường truyền | Chỉ dùng khi TLS đã được xác minh |
| Coi SASL auth là mã hóa dữ liệu | Dữ liệu sau xác thực có thể vẫn cleartext | Dùng TLS hoặc QOP auth-int/auth-conf phù hợp |
| Tin rằng mọi JDK có cùng mechanism | Factory trả null hoặc provider khác nhau | Kiểm tra provider trên runtime đích |
| Không dispose SASL object | Giữ state/tài nguyên lâu hơn cần thiết | Dispose khi exchange kết thúc |
| Không xóa secret khi hủy | Tăng thời gian secret ở trong bộ nhớ | Clear buffer và hủy context |

## 17. Checklist triển khai CallbackHandler

- SASL mechanism đã được chọn từ allowlist được phê duyệt chưa?
- Provider trên JDK triển khai có hỗ trợ mechanism đó không?
- Client đã xác minh server trước khi gửi credential chưa?
- CallbackHandler có xử lý đúng callback mà mechanism yêu cầu không?
- Callback không hỗ trợ có bị từ chối rõ ràng không?
- Password có được xử lý bằng char[] và xóa bản sao tạm không?
- Credential có đến từ secret store hoặc nguồn quản lý phù hợp không?
- Authentication ID và authorization ID có được tách riêng không?
- AuthorizeCallback có kiểm tra ACL/role mapping không?
- Realm có được chọn theo cấu hình tin cậy không?
- Không có password, token hoặc callback nhạy cảm trong log?
- Handler và SASL state có được cô lập theo phiên không?
- TLS hoặc SASL QOP có bảo vệ dữ liệu sau xác thực theo yêu cầu không?
- Exchange có timeout, rate limit và audit phù hợp không?
- SaslClient/SaslServer có được dispose sau khi hoàn tất hoặc thất bại không?
- Secret có được xóa khi phiên bị hủy hoặc kết thúc không?

## 18. Bài tập tự kiểm tra

1. CallbackHandler có vai trò gì trong SASL?
2. Callback có phải token được gửi qua mạng không?
3. Phương thức chính của CallbackHandler có chữ ký như thế nào?
4. IOException và UnsupportedCallbackException dùng trong trường hợp nào?
5. NameCallback cung cấp thông tin gì?
6. PasswordCallback dùng char[] có lợi ích gì?
7. Vì sao cần gọi clearPassword hoặc xóa bản sao secret?
8. RealmCallback khác RealmChoiceCallback thế nào?
9. AuthorizeCallback phân biệt những identity nào?
10. Vì sao authentication thành công chưa đồng nghĩa authorization thành công?
11. Vì sao handler không nên phụ thuộc thứ tự callback?
12. Vì sao callback không hỗ trợ phải bị từ chối?
13. Client và server thường dùng callback khác nhau thế nào?
14. Vì sao không nên dùng cùng handler mutable cho nhiều phiên?
15. SASL PLAIN cần điều kiện bảo vệ nào?
16. QOP auth, auth-int và auth-conf khác nhau thế nào?
17. Vì sao phải xác minh server trước khi gửi password?
18. Khi SaslClient factory trả null, nguyên nhân thường là gì?
19. Vì sao cần dispose SaslClient/SaslServer?
20. CallbackHandler có tự mã hóa dữ liệu ứng dụng sau xác thực không?

**Gợi ý đáp án:**

1. Cung cấp credential hoặc quyết định cục bộ cho SASL mechanism.
2. Không. Callback là object cục bộ trong JVM.
3. handle(Callback[]) ném IOException và UnsupportedCallbackException.
4. IOException cho lỗi lấy dữ liệu/I/O; UnsupportedCallbackException cho callback không được hỗ trợ.
5. Authentication name hoặc username.
6. Có thể chủ động ghi đè vùng nhớ; String immutable.
7. Giảm thời gian secret tồn tại trong bộ nhớ.
8. RealmCallback đặt một realm; RealmChoiceCallback chọn trong danh sách realm.
9. Authentication ID và authorization ID.
10. Vì người đã xác thực có thể không được phép hành động dưới identity yêu cầu.
11. Provider có thể gửi callback theo thứ tự khác nhau.
12. Để không tiếp tục với dữ liệu xác thực thiếu hoặc sai.
13. Client thường cung cấp user/password/realm; server tra credential và quyết định authorization.
14. Có thể làm lẫn danh tính hoặc secret giữa các kết nối.
15. Phải chạy trên TLS đã xác minh server và bảo vệ toàn bộ transport.
16. auth chỉ xác thực; auth-int thêm toàn vẹn; auth-conf thêm bảo mật dữ liệu.
17. Để tránh gửi credential tới server giả mạo.
18. Không có provider hỗ trợ mechanism được chọn.
19. Để giải phóng state và tài nguyên khi exchange kết thúc.
20. Không. Handler chỉ cung cấp callback; TLS hoặc SASL security layer đảm nhiệm bảo vệ dữ liệu.

## 19. Tài liệu tham khảo

- [Java SE API — CallbackHandler](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/security/auth/callback/CallbackHandler.html): hợp đồng handle và exception.
- [Java SE API — PasswordCallback](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/security/auth/callback/PasswordCallback.html): quản lý password dạng char array.
- [Java SE API — NameCallback](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/security/auth/callback/NameCallback.html): tên xác thực và default name.
- [Java SE API — AuthorizeCallback](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/AuthorizeCallback.html): authentication ID, authorization ID và quyết định cấp quyền.
- [Java SE API — Sasl](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/Sasl.html): tạo SASL client/server và thuộc tính cấu hình.
- [Java SE API — SaslClient](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/SaslClient.html): challenge-response, negotiated properties và dispose.
- [Java SE API — SaslServer](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/SaslServer.html): xử lý response, xác định authorization ID và dispose.
- [RFC 4422 — Simple Authentication and Security Layer (SASL)](https://www.rfc-editor.org/rfc/rfc4422): mô hình SASL, mechanism và security layer.
- [RFC 5802 — Salted Challenge Response Authentication Mechanism (SCRAM)](https://www.rfc-editor.org/rfc/rfc5802): cơ chế challenge-response SCRAM; khi triển khai mới, chọn biến thể hash hiện đại được provider và giao thức hỗ trợ.
- [RFC 7677 — SCRAM-SHA-256 and SCRAM-SHA-256-PLUS](https://www.rfc-editor.org/rfc/rfc7677): định nghĩa biến thể SCRAM-SHA-256.

**Ghi nhớ:** CallbackHandler là cầu nối giữa SASL mechanism và nguồn credential của ứng dụng. Xử lý callback đúng theo mechanism, dùng char[] cho password, từ chối callback không hỗ trợ, tách authentication ID khỏi authorization ID và chỉ cấp quyền sau khi policy xác nhận. CallbackHandler không thay thế xác minh TLS, lựa chọn mechanism an toàn hoặc security layer bảo vệ dữ liệu sau xác thực.
