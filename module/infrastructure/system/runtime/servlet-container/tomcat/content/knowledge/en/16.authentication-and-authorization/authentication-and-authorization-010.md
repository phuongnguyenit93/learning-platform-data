# Bảo vệ credential và lựa chọn cơ chế băm mật khẩu

Ứng dụng Java chạy trên Apache Tomcat thường nhận thông tin đăng nhập, tạo session và kiểm tra quyền truy cập. Mật khẩu người dùng có thể được xác minh bằng Tomcat `Realm` hoặc bằng framework của ứng dụng, nhưng trong cả hai trường hợp, việc lưu trữ sai cách đều có thể khiến một vụ rò rỉ database dẫn đến chiếm đoạt hàng loạt tài khoản. Ngoài mật khẩu, hệ thống còn phải bảo vệ credential của JDBC DataSource, API key, client secret, private key và tài khoản quản trị Tomcat.

Bài học thuộc chương **Xác thực và phân quyền** của module vận hành Tomcat. Nội dung giải thích cách chọn thuật toán băm mật khẩu thích ứng, quản lý salt/pepper/cost, cấu hình `CredentialHandler` và `Realm` trên Tomcat 10.1, chuyển đổi verifier legacy, tránh rò credential ở log và cấu hình, cùng quy trình kiểm thử trên staging.

**Nguyên tắc nền tảng:** Mật khẩu do con người chọn nên được băm bằng thuật toán chuyên dụng như Argon2id, scrypt, bcrypt hoặc PBKDF2 với tham số phù hợp; không lưu plaintext, Base64 hay SHA-256 một lần. Password hashing bảo vệ dữ liệu khi bị lộ, nhưng không thay thế HTTPS, MFA, chống brute force hoặc quản lý session.

## 1. Phân loại credential trước khi chọn biện pháp bảo vệ

Không phải credential nào cũng nên được xử lý như mật khẩu người dùng.

| Loại credential | Ví dụ | Cách bảo vệ phù hợp |
|---|---|---|
| Mật khẩu do người dùng chọn | Password đăng nhập web | Password KDF có salt riêng, cost và metadata thuật toán |
| Session ID | Cookie `JSESSIONID` | ID ngẫu nhiên khó đoán, cookie an toàn, rotate và invalidate |
| API key entropy cao | Token ngẫu nhiên 256 bit | Chỉ hiển thị khi tạo, lưu verifier/hash/HMAC, scope và revocation |
| Mật khẩu kết nối database | Password cho JDBC DataSource | Secret manager hoặc cơ chế cấu hình được kiểm soát, cấp quyền tối thiểu và rotation |
| OAuth client secret | Credential của ứng dụng | Secret manager/HSM/KMS, không đưa vào WAR hoặc log |
| TLS private key | Key của HTTPS Connector | Keystore được bảo vệ, giới hạn quyền đọc và quản lý vòng đời chứng chỉ |
| Reset-password token | Token dùng một lần | Random token, thời hạn ngắn, verifier trong DB và thu hồi sau sử dụng |
| Account quản trị Tomcat | Manager/Host Manager user | Password verifier an toàn, giới hạn mạng, role và cơ chế kiểm soát truy cập |

Mật khẩu người dùng không cần được giải mã: login chỉ cần kiểm tra ứng viên vừa nhập có tạo ra verifier khớp bản ghi đã lưu hay không. Ngược lại, Tomcat phải lấy được secret của database ở runtime để kết nối; chỉ băm password JDBC sẽ không giúp client đăng nhập database theo giao thức thông thường.

### 1.1. Ai chịu trách nhiệm xác thực?

~~~mermaid
flowchart TD
    A["Request đăng nhập qua HTTPS"] --> B{"Mô hình xác thực"}
    B --> C["Container-managed"]
    B --> D["Application-managed"]
    B --> E["IdP / SSO"]
    C --> F["Tomcat Authenticator + Realm"]
    F --> G["CredentialHandler"]
    G --> H["Credential store"]
    D --> I["Security Framework / Password Encoder"]
    I --> H
    E --> J["OIDC / SAML, external IdP"]
    H --> K["Kết quả xác thực"]
    J --> K
    K --> L["Session, principal và authorization"]
~~~

- **Container-managed security:** Tomcat `Realm` đọc user, role và credential; `CredentialHandler` so khớp giá trị đã lưu.
- **Application-managed security:** Servlet hoặc framework tự gọi password encoder; cài một handler trong Tomcat không tự thay đổi thuật toán framework đang dùng.
- **Identity provider:** IdP có thể giữ mật khẩu người dùng; Tomcat/app vẫn phải bảo vệ client secret, token, session và cấu hình kết nối IdP.

Không triển khai hai luồng xác thực độc lập mà không xác định rõ source of truth và format verifier.

## 2. Vì sao mật khẩu phải được băm bằng thuật toán chuyên dụng?

Khi bảng user bị đọc trộm, bên tấn công có thể thử đoán password **offline**. Rate limit của endpoint login không chặn được việc đoán trên máy của họ. Nếu database lưu mật khẩu dạng rõ, người tấn công không cần đoán. Nếu database chỉ lưu SHA-256 một lần, họ có thể tính hash rất nhanh cho lượng lớn mật khẩu phổ biến.

### 2.1. So sánh encoding, encryption và hashing

| Cách lưu | Nhận xét | Có phù hợp password người dùng? |
|---|---|---|
| Plaintext | Đọc được ngay khi database/file bị lộ | **Không** |
| Base64, hex | Chỉ là cách biểu diễn dữ liệu; có thể đảo ngược | **Không** |
| AES encryption | Có thể giải mã nếu lấy được key; tăng yêu cầu bảo vệ key | Thông thường **không** |
| MD5/SHA-1/SHA-256 trực tiếp | Hàm băm nhanh, phù hợp tác vụ khác nhưng không chống đoán offline tốt | **Không** |
| SHA-256 cộng một salt cố định | Vẫn nhanh, salt dùng chung làm giảm lợi ích bảo vệ | **Không** |
| Argon2id, scrypt, bcrypt, PBKDF2 | Có cost điều chỉnh, tạo verifier chuyên dụng | **Có**, nếu cấu hình đúng |

SHA-256 vẫn hữu ích cho integrity, HMAC và chữ ký số. Việc SHA-256 được xem là an toàn về collision không có nghĩa một vòng SHA-256 thích hợp để lưu password dễ đoán.

### 2.2. Hash không làm mật khẩu bất khả xâm phạm

Password KDF chỉ **tăng chi phí cho mỗi lần thử đoán**. Những password ngắn, nằm trong danh sách phổ biến hoặc đã bị lộ vẫn có thể bị tìm ra. Cần bổ sung:

- Chính sách password/passphrase phù hợp.
- Chặn password đã xuất hiện trong dữ liệu rò rỉ.
- MFA cho account và hành động có rủi ro.
- Rate limit/credential-stuffing detection.
- Phân quyền tối thiểu cho database và backup chứa verifier.
- Quy trình reset và thu hồi credential.

## 3. Salt: ngẫu nhiên, riêng cho từng verifier

Salt là dữ liệu ngẫu nhiên được đưa vào KDF cùng password. Mỗi lần tạo verifier mới cần salt mới, kể cả một user đặt lại cùng mật khẩu.

~~~text
User A:  password + saltA + cost -> verifierA
User B:  password + saltB + cost -> verifierB

Khi saltA != saltB, verifierA và verifierB thường khác nhau
dù hai user chọn password giống nhau.
~~~

Salt giúp giảm lợi ích của bảng băm tạo sẵn và ngăn việc nhìn hash trùng để suy ra hai tài khoản dùng chung password. **Salt không phải secret**: có thể lưu ngay cạnh verifier.

Nguyên tắc:

- Dùng CSPRNG, ví dụ `java.security.SecureRandom` hoặc để thư viện KDF tự sinh salt.
- Không dùng username, email, thời gian hiện tại hoặc chuỗi cố định làm salt.
- Không tái sử dụng một salt cho mọi tài khoản.
- Lưu salt và định dạng encoding đủ để verifier đọc được.
- Nếu dùng 16 byte salt ngẫu nhiên như ví dụ trong bài, cần lưu đủ 16 byte hoặc representation tương ứng.

## 4. Work factor: cân bằng phòng thủ và năng lực Tomcat

Thuật toán password hashing thường có tham số để khiến việc kiểm tra mật khẩu tốn tài nguyên:

- **Argon2id:** dung lượng bộ nhớ `m`, số lượt `t`, mức song song `p`.
- **scrypt:** cost `N`, block size `r` và parallelization `p`.
- **bcrypt:** work factor logarithmic, thường gọi là cost.
- **PBKDF2:** số lần lặp và hàm HMAC như HMAC-SHA256.

Khi tăng cost, cả bên phòng thủ lẫn bên thử đoán đều phải chi nhiều tài nguyên hơn. Điều này làm brute force offline đắt hơn nhưng cũng khiến request login dùng nhiều CPU/RAM.

### 4.1. Cách benchmark

1. Chọn thuật toán, phiên bản thư viện/JDK và chính sách bảo mật.
2. Dùng tham số tham khảo từ hướng dẫn bảo mật cập nhật.
3. Đo thời gian hash/verify p50, p95, p99 trên hạ tầng tương tự production.
4. Chạy thử nhiều login đồng thời và tình huống burst.
5. Theo dõi CPU, memory, GC, Tomcat busy threads và thời gian truy cập credential store.
6. Thiết lập rate limit và số phép verify đồng thời tối đa.
7. Ghi cost vào verifier để còn đọc được record cũ sau khi nâng mức bảo vệ.
8. Định kỳ benchmark lại khi phần cứng, traffic và chính sách thay đổi.

Ví dụ, nếu mỗi phép Argon2id yêu cầu khoảng 19 MiB vùng làm việc, 100 phép verify đồng thời có thể cần gần 1,9 GiB chỉ cho vùng này, chưa kể RAM của JVM và implementation. Đây là phép tính minh họa, không phải đo đạc thực tế.

**Không nâng cost vô hạn:** một thuật toán quá chậm có thể làm login endpoint trở thành mục tiêu denial-of-service.

## 5. Lựa chọn Argon2id, scrypt, bcrypt hoặc PBKDF2

Hướng dẫn OWASP Password Storage Cheat Sheet tại thời điểm viết bài đưa ra các điểm khởi đầu sau; phải đánh giá lại khi triển khai và kiểm tra thay đổi theo phiên bản tài liệu.

| Thuật toán | Ưu điểm | Khi nào chọn | Tham số tham khảo |
|---|---|---|---|
| **Argon2id** | Memory-hard, chủ động điều chỉnh chi phí bộ nhớ và CPU | Ưu tiên cho ứng dụng mới khi có thư viện uy tín | `m=19456 KiB, t=2, p=1` hoặc cấu hình tương đương |
| **scrypt** | Memory-hard, có trên nhiều thư viện | Khi Argon2id không phù hợp/không khả dụng | `N=2^17, r=8, p=1` |
| **bcrypt** | Triển khai rộng, tương thích hệ thống legacy | Khi hệ thống đang dùng bcrypt, thư viện an toàn | Cost tối thiểu 10, điều chỉnh theo tải |
| **PBKDF2-HMAC-SHA256** | Chuẩn lâu năm, có trong JCA/JDK, dễ tích hợp Tomcat | Môi trường yêu cầu FIPS hoặc dùng `SecretKeyCredentialHandler` | Từ khoảng 600.000 iterations theo OWASP |

### 5.1. Argon2id

Argon2id là lựa chọn tốt cho ứng dụng mới vì chi phí bộ nhớ làm việc thử đoán hàng loạt trên phần cứng song song trở nên đắt hơn. Khi dùng Argon2id:

- Dùng implementation uy tín, được duy trì và có kiểm thử.
- Ưu tiên format chuẩn của thư viện, thường là **PHC string** chứa thuật toán, version, cost, salt và hash.
- Kiểm tra memory cost theo số request xác thực đồng thời.
- Giữ tham số `p` đúng nghĩa mức song song của KDF; không nhầm nó với số thread của Connector.
- Không tự triển khai lại thuật toán mật mã.

Tomcat 10.1 không cung cấp `Argon2idCredentialHandler` dựng sẵn trong danh sách handler tiêu chuẩn. Nếu authentication nằm ở framework/app, dùng Argon2id password encoder của framework. Nếu Realm phải verify Argon2id, cần custom CredentialHandler được thiết kế và audit hoặc chuyển xác thực sang thành phần hỗ trợ trực tiếp.

### 5.2. scrypt

scrypt cũng là memory-hard KDF. Các tham số `N`, `r`, `p` không tương đương iteration count của PBKDF2; đừng sao chép các con số giữa hai thuật toán.

Dùng scrypt nếu hệ thống có thư viện đã kiểm chứng và không dùng được Argon2id; lưu đầy đủ cost và salt.

### 5.3. bcrypt và giới hạn 72 byte

Nhiều implementation bcrypt chỉ xử lý tối đa 72 byte input. Không cắt password dài một cách âm thầm, vì hai password có cùng 72 byte đầu có thể cho cùng verifier.

Cần tính theo byte encoding (thường UTF-8), không chỉ số ký tự Unicode. Không tự ý pre-hash bằng SHA-256 rồi bcrypt để vượt giới hạn: các cách ghép không được thiết kế có thể gặp vấn đề null byte và password shucking.

### 5.4. PBKDF2

PBKDF2-HMAC-SHA256 sử dụng nhiều vòng HMAC thay vì chạy SHA-256 một lần. Khi có yêu cầu FIPS, cần dùng provider/cryptographic module phù hợp; **chỉ chọn tên PBKDF2 không tự chứng minh FIPS compliance**.

Trong Java thường có:

~~~java
SecretKeyFactory factory =
    SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");
~~~

PBKDF2 không memory-hard như Argon2id/scrypt, nhưng có ưu điểm sẵn trong JCA và tương thích cơ chế built-in của Tomcat.

## 6. Pepper: lớp bảo vệ bổ sung tách khỏi database

Pepper là một secret được dùng thêm trong quá trình tạo/xác minh verifier, khác với salt:

| Thuộc tính | Salt | Pepper |
|---|---|---|
| Có bí mật không? | Không | Có |
| Riêng cho từng password? | Có | Thường dùng chung cho nhiều password |
| Lưu ở đâu? | Cùng verifier | Secret manager/KMS/HSM tách khỏi database |
| Có dễ rotate không? | Tạo mới khi đổi password | Thường phức tạp vì phải rehash/reset |
| Thay được KDF? | Không | Không |

Có các mô hình pre-hash pepper hoặc post-hash HMAC với key bí mật. Cần dùng thiết kế từ thư viện/chính sách đã được đánh giá, không tùy tiện nối chuỗi pepper vào password rồi gọi một hash nhanh.

Nếu attacker có cả DB và pepper, lợi ích phân tách biến mất. Vì vậy:

- Không lưu pepper trong `tomcat-users.xml`, WAR, mã nguồn hay backup chung DB.
- Quản lý version key và khả năng khôi phục khi secret manager lỗi.
- Thiết kế kế hoạch rotate/thu hồi trước khi sử dụng.
- Pepper mất hoặc bị rotate sai có thể khiến tất cả user không còn đăng nhập được nếu không có đường chuyển đổi.

## 7. Lưu format verifier có thuật toán và cost

Verifier phải chứa đủ metadata để kiểm tra ở thời điểm tương lai. Dạng khái niệm:

~~~text
<algorithm-id>$<parameters-or-version>$<salt>$<derived-hash>
~~~

Ví dụ chỉ để minh họa, **không phải verifier thật**:

~~~text
argon2id$v=19$m=19456,t=2,p=1$<salt>$<hash>
pbkdf2-sha256$600000$<salt-base64>$<hash-base64>
~~~

PHC string của Argon2id có format cụ thể do thư viện sinh ra, thường bắt đầu `$argon2id$`. Tomcat `SecretKeyCredentialHandler` lại dùng dạng riêng với salt và derived key hex. Hai hệ thống cùng nói “PBKDF2” chưa chắc đọc được verifier của nhau.

### 7.1. Không quên khả năng nâng cấp

Khi policy thay đổi:

- Người dùng mới được tạo verifier theo cost/algorithm mới.
- Verifier cũ vẫn được đọc bằng cấu hình/migration policy tương thích trong thời gian chuyển tiếp.
- Sau login thành công, ứng dụng có thể hash lại password với policy mới.
- Với user không còn đăng nhập, cần chính sách yêu cầu đổi password hoặc reset.

Không thể suy ra password gốc từ verifier cũ để chuyển sang KDF mới. Hash lại **chuỗi hash cũ** không tương đương với hash password gốc.

## 8. Tomcat Realm và CredentialHandler

Với container-managed authentication, Tomcat `Realm` quản lý nguồn username, credential và role. Realm có thể nằm trong `Engine`, `Host` hoặc `Context`, với phạm vi áp dụng khác nhau.

Những Realm thường gặp:

- `UserDatabaseRealm`: dùng UserDatabase, thường dựa trên `conf/tomcat-users.xml`.
- `DataSourceRealm`: dùng bảng user/role trong database qua JNDI DataSource.
- `JNDIRealm`: tích hợp LDAP/directory.
- `JAASRealm`: dựa trên JAAS LoginModule.
- `CombinedRealm` và `LockOutRealm`: ghép nhiều Realm hoặc hỗ trợ lockout.

`CredentialHandler` là thành phần được khai báo **bên trong Realm** để so sánh credential người dùng nhập với verifier lưu trong Realm.

### 8.1. Những CredentialHandler quan trọng trong Tomcat 10.1

| Implementation | Chức năng | Ghi chú bảo mật |
|---|---|---|
| `MessageDigestCredentialHandler` | Digest qua `MessageDigest`, hỗ trợ nhiều format legacy | Nếu không cấu hình algorithm có thể so sánh **plaintext** |
| `SecretKeyCredentialHandler` | Tạo/xác minh verifier qua `SecretKeyFactory` như PBKDF2 | Phải khai báo rõ thuật toán, salt, iterations, key length |
| `NestedCredentialHandler` | Kiểm tra lần lượt các handler con | Hỗ trợ migration, không tự rehash/ghi DB |
| Custom CredentialHandler | Xử lý format khác theo nhu cầu | Cần audit, quản lý dependency/classloader, test nghiêm túc |

**Cảnh báo:** Tomcat có thể tạo `MessageDigestCredentialHandler` mặc định nếu Realm không khai báo handler. Không nên kết luận rằng mặc định Realm đang băm mật khẩu an toàn.

### 8.2. Khác với framework authentication

Nếu ứng dụng dùng Spring Security hoặc một thư viện password encoder riêng, cấu hình `CredentialHandler` của Tomcat không tự áp dụng cho bảng user do framework quản lý. Phải xác định thật rõ luồng `login -> verifier -> source of truth` trước khi sửa.

## 9. Cấu hình PBKDF2 trong Tomcat DataSourceRealm

Ví dụ **fragment** cho Tomcat 10.1, đặt trong Context có JNDI DataSource tên `jdbc/AuthDB` và schema tương ứng:

~~~xml
<Context>
    <Realm
        className="org.apache.catalina.realm.DataSourceRealm"
        dataSourceName="jdbc/AuthDB"
        localDataSource="true"
        userTable="app_users"
        userNameCol="username"
        userCredCol="password_verifier"
        userRoleTable="app_user_roles"
        roleNameCol="role_name">

        <CredentialHandler
            className="org.apache.catalina.realm.SecretKeyCredentialHandler"
            algorithm="PBKDF2WithHmacSHA256"
            iterations="600000"
            saltLength="16"
            keyLength="256" />

    </Realm>
</Context>
~~~

Đây không phải toàn bộ Context descriptor để copy vào server chưa chuẩn bị. `localDataSource="true"` phải khớp nơi DataSource được khai báo; nếu dùng Global JNDI Resource, cần cấu hình đúng scope. Tên bảng/cột là ví dụ, không được Tomcat tạo tự động.

Trong cấu hình này:

- `algorithm` phải có trong JCA provider được Tomcat/JDK sử dụng.
- `iterations` là số vòng PBKDF2 dùng khi sinh verifier mới.
- `saltLength` tính theo byte; `keyLength` tính theo bit.
- Cột `password_verifier` phải đủ dài để chứa salt/iterations/hash encoding.
- DataSourceRealm đọc user và role; nó **không tự quản lý đăng ký user hoặc cập nhật password**.
- Tài khoản JDBC dùng bởi Realm chỉ cần quyền thích hợp; không nên cấp quyền DBA.

### 9.1. Format verifier của Tomcat

`SecretKeyCredentialHandler` hỗ trợ dạng:

~~~text
<salt-hex>$<iteration-count>$<derived-key-hex>
~~~

Ví dụ ký hiệu:

~~~text
a1b2c3...$600000$9e8f7a...
~~~

Đây là placeholder, không dùng để đăng nhập. Format này không giống format PBKDF2 tùy biến của framework/app dù primitive KDF trùng tên. `keyLength` cần tương thích với cấu hình đã dùng để tạo verifier.

### 9.2. Tạo verifier bằng digest utility

Tomcat có utility `digest.sh` trên Linux hoặc `digest.bat` trên Windows. Khi tạo verifier PBKDF2 để dùng với Realm, phải chọn đúng handler, thuật toán, iterations, salt/key length.

Cú pháp minh họa trong **môi trường lab**:

~~~bash
"$CATALINA_HOME/bin/digest.sh" \
  -h org.apache.catalina.realm.SecretKeyCredentialHandler \
  -a PBKDF2WithHmacSHA256 \
  -i 600000 -s 16 -k 256 \
  -f /secure-lab/password-input.txt
~~~

`-f` đọc password test từ file, một password mỗi dòng. Chỉ dùng file test được giới hạn quyền, xóa sau khi sử dụng. Không để mật khẩu thật trong command line, shell history, CI output hoặc ticket. Output của tiện ích chứa verifier, cũng cần giới hạn truy cập vì có thể được dùng để đoán password offline.

Xác minh login bằng một tài khoản test trên đúng runtime đích trước khi dùng production.

## 10. MessageDigestCredentialHandler và legacy credential

Tomcat có `MessageDigestCredentialHandler` để tương thích nhiều định dạng lưu trữ cũ, ví dụ digest hex, `{MD5}`, `{SHA}`, `{SSHA}` và `salt$iterationCount$digest`.

Ví dụ **cấu hình legacy không khuyến nghị**:

~~~xml
<CredentialHandler
    className="org.apache.catalina.realm.MessageDigestCredentialHandler"
    algorithm="SHA-256"
    iterations="1"
    saltLength="0" />
~~~

Một vòng SHA-256 không salt dễ bị thử đoán offline. Không xem việc chuyển từ MD5 sang SHA-512 trực tiếp là đã giải quyết bảo mật mật khẩu; các digest này đều được thiết kế tính nhanh.

### 10.1. Tránh nhầm với HTTP DIGEST

`DIGEST` là một cơ chế HTTP authentication truyền thống. Trong môi trường legacy, nó có yêu cầu riêng về verifier HA1 và MD5. Điều đó **khác** với lựa chọn KDF hiện đại để lưu mật khẩu người dùng.

`BASIC` truyền credential dưới dạng Base64 trong header; Base64 không mã hóa dữ liệu. Với BASIC và FORM, phải bắt buộc HTTPS/TLS, dù database đã lưu password hash an toàn.

## 11. NestedCredentialHandler và lộ trình migration

Một hệ thống cũ có thể lưu verifier của nhiều thuật toán. `NestedCredentialHandler` cho phép thử nhiều handler theo thứ tự khai báo.

Fragment ví dụ:

~~~xml
<Realm className="org.apache.catalina.realm.DataSourceRealm"
       dataSourceName="jdbc/AuthDB"
       localDataSource="true"
       userTable="app_users"
       userNameCol="username"
       userCredCol="password_verifier"
       userRoleTable="app_user_roles"
       roleNameCol="role_name">

    <CredentialHandler
        className="org.apache.catalina.realm.NestedCredentialHandler">
        <CredentialHandler
            className="org.apache.catalina.realm.SecretKeyCredentialHandler"
            algorithm="PBKDF2WithHmacSHA256"
            iterations="600000"
            saltLength="16"
            keyLength="256" />
        <!-- Chỉ dùng legacy tạm thời trong migration. -->
        <CredentialHandler
            className="org.apache.catalina.realm.MessageDigestCredentialHandler"
            algorithm="SHA-256" />
    </CredentialHandler>
</Realm>
~~~

**Không hiểu sai:** NestedCredentialHandler xác thực nhiều format, **không tự cập nhật** hash cũ trong database. Nếu một người dùng được xác thực bởi handler SHA-256, bản ghi vẫn có thể là SHA-256 cho đến khi application/account manager thực hiện đổi password hoặc rehash.

Quy trình hợp lý:

1. Kiểm kê số lượng tài khoản theo format cũ.
2. Thiết kế parser/version format rõ ràng và test compatibility.
3. Triển khai khả năng verify cả cũ và mới tạm thời.
4. Mọi password mới/đổi password được tạo bằng policy mới.
5. Với application-managed authentication, rehash khi login thành công rồi cập nhật có kiểm soát.
6. Với Realm đọc DB không tự ghi password, dùng thành phần quản lý account riêng hoặc buộc reset.
7. Theo dõi tỷ lệ credential legacy còn lại và quyết định thời điểm ngừng hỗ trợ.
8. Gỡ handler cũ và kiểm thử rollback/rollout trên nhiều Tomcat instance.

Không dùng verifier plaintext/hash quá yếu mãi chỉ để tránh reset mật khẩu. Kế hoạch security cần có thời hạn kết thúc migration.

## 12. Ví dụ Java: PBKDF2 cho ứng dụng tự quản lý mật khẩu

Đây là ví dụ về **application-level** hashing, không phải format lưu trực tiếp cho Tomcat `SecretKeyCredentialHandler`. Nếu dùng một framework có password encoder, nên ưu tiên encoder đã được kiểm toán thay vì tự duy trì parser và KDF.

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;

import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

public final class PasswordHashes {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int SALT_BYTES = 16;
    private static final int KEY_BITS = 256;
    private static final int CURRENT_ITERATIONS = 600_000;

    private PasswordHashes() {}

    public static String create(char[] password)
            throws GeneralSecurityException {

        byte[] salt = new byte[SALT_BYTES];
        RANDOM.nextBytes(salt);

        byte[] derived = derive(password, salt, CURRENT_ITERATIONS);
        try {
            Base64.Encoder encoder =
                Base64.getUrlEncoder().withoutPadding();

            return "pbkdf2-sha256$"
                + CURRENT_ITERATIONS + "$"
                + encoder.encodeToString(salt) + "$"
                + encoder.encodeToString(derived);
        } finally {
            Arrays.fill(derived, (byte) 0);
        }
    }

    public static boolean matches(char[] password, String stored)
            throws GeneralSecurityException {

        if (stored == null || stored.length() > 256) {
            return false;
        }

        String[] parts = stored.split("\\$", -1);
        if (parts.length != 4
                || !"pbkdf2-sha256".equals(parts[0])) {
            return false;
        }

        int iterations;
        byte[] salt;
        byte[] expected;

        try {
            iterations = Integer.parseInt(parts[1]);

            // Ví dụ giới hạn tránh cost tùy ý từ record lỗi.
            if (iterations < 100_000 || iterations > 2_000_000) {
                return false;
            }

            Base64.Decoder decoder = Base64.getUrlDecoder();
            salt = decoder.decode(parts[2]);
            expected = decoder.decode(parts[3]);

        } catch (IllegalArgumentException ex) {
            return false;
        }

        if (salt.length != SALT_BYTES
                || expected.length != KEY_BITS / 8) {
            return false;
        }

        byte[] actual = derive(password, salt, iterations);
        try {
            return MessageDigest.isEqual(actual, expected);
        } finally {
            Arrays.fill(actual, (byte) 0);
            Arrays.fill(expected, (byte) 0);
        }
    }

    private static byte[] derive(
            char[] password, byte[] salt, int iterations)
            throws GeneralSecurityException {

        PBEKeySpec spec =
            new PBEKeySpec(password, salt, iterations, KEY_BITS);

        try {
            return SecretKeyFactory
                .getInstance("PBKDF2WithHmacSHA256")
                .generateSecret(spec)
                .getEncoded();
        } finally {
            spec.clearPassword();
        }
    }
}
~~~

Giới hạn của ví dụ:

- Lưu theo format `pbkdf2-sha256$iterations$salt-base64$hash-base64` **khác** format của Tomcat handler dùng hex.
- Parser giới hạn iterations/kích thước để phòng verify dữ liệu sai hoặc làm KDF tiêu tốn tài nguyên vô hạn.
- Trong hệ thống có dữ liệu legacy cost thấp hơn, cần có migration policy riêng; không tự loại bỏ mọi user cũ.
- `char[]` có thể xóa được một số bản sao, nhưng HTTP/framework/JVM có thể đã tạo `String` hoặc bản sao khác.
- Không tự ghi password/verifier vào log hoặc trả về client.
- Cần thêm rate limit, MFA, password policy, session management và kiểm thử trong tích hợp thực.

### 12.1. Xóa input password khi có quyền sở hữu buffer

~~~java
char[] password = readPasswordFromRequest(); // Hàm minh họa.
try {
    boolean valid = PasswordHashes.matches(password, storedVerifier);
    // Xử lý trạng thái xác thực.
} finally {
    java.util.Arrays.fill(password, '\0');
}
~~~

`readPasswordFromRequest()` không phải API Servlet có sẵn. Không nên tự viết parser request HTTP chỉ để tránh kiểu `String`; ưu tiên framework được kiểm toán, đồng thời giảm thời gian lưu plaintext trong RAM khi khả thi.

## 13. Rehash-on-login, reset và cập nhật đồng thời

Khi user đăng nhập bằng password đúng nhưng verifier có cost/algorithm cũ, hệ thống có thể nâng cấp ngay:

~~~text
Đọc credential record và version
  -> Verify bằng thuật toán của record
  -> Sai: trả lỗi chung
  -> Đúng:
       Nếu verifier đã đạt policy mới: hoàn tất login
       Nếu verifier quá cũ:
          Tạo verifier mới từ password vừa nhập
          UPDATE record WHERE id=? AND version/old_hash=?
          Nếu cập nhật thất bại: đọc lại record và xử lý cạnh tranh
          Rotate session ID theo security policy
~~~

Điều kiện cập nhật theo `version` hoặc `old_hash` tránh ghi đè password vừa được user thay ở request khác. Hãy ưu tiên database transaction/CAS phù hợp với thiết kế lưu trữ.

### 13.1. Không có plaintext thì không tự nâng cấp tương đương được

Không có cách lấy lại password gốc từ hash để chạy một KDF mới đầy đủ. Với tài khoản không đăng nhập lâu ngày, có thể đặt deadline buộc reset hoặc hạn chế truy cập đến khi đổi password.

### 13.2. Chu trình reset password

- Trả response không tiết lộ account có tồn tại không.
- Sinh token reset ngẫu nhiên, hạn ngắn, một lần sử dụng.
- Lưu verifier của token cùng expiry và scope; không ghi token vào log.
- Xác thực token trước khi nhận password mới.
- Sinh salt mới, verifier mới theo cost hiện tại.
- Thu hồi token reset và session/token liên quan theo chính sách.
- Gửi thông báo hoạt động thay đổi password mà không gửi mật khẩu.

## 14. Bảo vệ secret trong Tomcat configuration và JNDI

Realm có thể dùng database username/password để truy cập credential store. Secret này **khác** password của end user và phải được cung cấp an toàn cho Tomcat ở runtime.

### 14.1. DataSource password

Ví dụ ý tưởng cấu hình:

~~~xml
<Resource name="jdbc/AuthDB"
          auth="Container"
          type="javax.sql.DataSource"
          driverClassName="org.postgresql.Driver"
          url="jdbc:postgresql://db.internal:5432/auth"
          username="auth_reader"
          password="VALUE_FROM_MANAGED_SECRET_SOURCE"
          maxTotal="20" />
~~~

`VALUE_FROM_MANAGED_SECRET_SOURCE` chỉ là placeholder. **Tomcat không tự thay thế mọi chuỗi placeholder tùy ý**: phải dùng đúng cơ chế property source, JNDI, secret injection hoặc credential provider mà hạ tầng đã triển khai và kiểm thử.

Không lưu mật khẩu thật trong source, WAR, image, `server.xml` được phân phối rộng, pipeline artifact hoặc ticket.

Các biện pháp:

- Tài khoản Realm chỉ cần quyền đọc bảng user/role nếu luồng này không cập nhật DB.
- Phân tách account phục vụ xác thực và account quản lý/đổi password.
- Giới hạn quyền đọc file cấu hình và mount secret.
- Mã hóa backup, giới hạn retention và log audit truy cập.
- Chuẩn bị rotation không làm connection pool ngừng phục vụ ngoài ý muốn.

### 14.2. tomcat-users.xml, Manager và Host Manager

`$CATALINA_BASE/conf/tomcat-users.xml` có thể là nguồn user của UserDatabaseRealm và giao diện Manager/Host Manager. Cần hạn chế quyền truy cập hệ điều hành và bảo vệ verifier theo CredentialHandler đã chọn.

- Không bật các tài khoản mặc định/credential dễ đoán cho production.
- Chỉ cấp role Manager/Host Manager cho đúng người cần.
- Giới hạn truy cập Manager bằng firewall/VPN, không mở public nếu không cần.
- Dùng account riêng biệt, không tái sử dụng mật khẩu của DB hoặc tài khoản ứng dụng.
- Không ghi mật khẩu quản trị trong command line, CI log, script dễ đọc hoặc hướng dẫn triển khai.

## 15. TLS, form authentication, logging và credential lifetime

### 15.1. Hash trong DB không bảo vệ password đang truyền qua HTTP

Password được hash ở server sau khi đã được nhận. Nếu người dùng gửi qua HTTP cleartext, kẻ đứng trên đường truyền vẫn có thể xem password.

Bắt buộc HTTPS cho login và các trang xử lý session. Một `web.xml` fragment:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Account Pages</web-resource-name>
        <url-pattern>/login</url-pattern>
        <url-pattern>/account/*</url-pattern>
    </web-resource-collection>
    <user-data-constraint>
        <transport-guarantee>CONFIDENTIAL</transport-guarantee>
    </user-data-constraint>
</security-constraint>
~~~

Cấu hình này hỗ trợ container-managed transport guarantee. Vẫn cần đúng Connector/TLS hoặc reverse proxy, xử lý forwarded metadata an toàn, HSTS và cookie `Secure` phù hợp.

### 15.2. Log không được chứa credential

Không ghi:

- Request body chứa password.
- Header `Authorization` hoặc bearer/API token.
- Cookie `JSESSIONID` và reset link.
- Password hash/verifier hoặc pepper.
- JDBC connection string chứa password.
- Full error stack có lộ secret qua tham số.

Có thể log request correlation ID, thời điểm, loại lỗi xác thực, kết quả, thông tin account đã xử lý theo chính sách và tín hiệu rate limit. Tránh dùng username/email thô làm metric label gây cardinality cao.

### 15.3. Heap dump cũng là dữ liệu nhạy cảm

Heap dump có thể chứa password hiện còn trong RAM, `String`, `char[]`, verifier, token và thông tin cấu hình. Phải giới hạn quyền đọc, mã hóa/lưu trữ phù hợp và xóa theo retention policy. Không tự động upload heap dump vào công cụ công khai.

## 16. Online attack: chống brute force, credential stuffing và enumeration

Password hashing làm chậm tấn công offline; nó **không đủ** để bảo vệ login endpoint khi bị thử mật khẩu trực tiếp.

Các lớp bảo vệ cần phối hợp:

- Rate limit theo account, IP, dải nguồn, device risk và toàn hệ thống.
- Concurrency limit cho phép hash password, tránh bão hòa Tomcat worker.
- MFA, đặc biệt với tài khoản quản trị và thao tác nhạy cảm.
- Password reset và breach-password checking.
- Không báo “không tìm thấy username” khác hẳn “password sai”.
- Hạn chế sự khác biệt thời gian quá lớn giữa account tồn tại và không tồn tại.
- Kiểm tra input length và encoding trước KDF, nhưng không cắt password âm thầm.
- Theo dõi login failure, lockout và IP/account bất thường.

`LockOutRealm` của Tomcat có thể cung cấp chính sách khóa tạm, nhưng lockout quá chặt có thể bị lợi dụng gây từ chối dịch vụ cho người dùng hợp lệ; nó không thay rate limit, MFA hoặc KDF.

### 16.1. Chú ý password Unicode

- Cho phép password dài theo chính sách hợp lý; tránh áp đặt các quy tắc composition quá rắc rối.
- Xác định encoding và chính sách normalization nhất quán giữa register và login.
- Không bất ngờ thay normalization đối với dữ liệu production khi chưa có migration.
- Với bcrypt, giới hạn 72 **byte** (trong nhiều implementation) là điểm cần kiểm thử.
- Không dùng trim/lowercase password một cách vô ý.

## 17. Triển khai trên nhiều Tomcat node

Nếu có nhiều instance Tomcat dùng chung database hoặc session store:

1. Mọi node phải verify được format hiện có.
2. KDF provider/JDK và password policy cần tương thích.
3. Cost tạo verifier mới nên thống nhất trên toàn cụm.
4. Pepper/secret version phải được phân phối an toàn đến các node liên quan.
5. Khi rollout format mới, node cũ phải có khả năng đọc hoặc có chiến lược rollout tương thích.
6. Rollback mã ứng dụng không thể “rollback” verifier vừa được ghi theo thuật toán mới trừ khi ứng dụng cũ đọc được format ấy.
7. Sau đổi password, kiểm tra session và cached principal/role có được cập nhật theo chính sách hay không.

Không chỉ xác nhận login trên một node rồi cho rằng toàn bộ cluster hoạt động đúng.

## 18. Các lỗi thường gặp và cách điều tra

| Triệu chứng | Khả năng xảy ra | Kiểm tra |
|---|---|---|
| Login lỗi sau bật PBKDF2 | Hash cũ không đúng format handler mới | Kiểm tra format/version bằng dữ liệu test |
| `NoSuchAlgorithmException` | Provider không hỗ trợ `PBKDF2WithHmacSHA256` | Kiểm tra JDK/JCA provider của instance |
| Realm khởi động nhưng user không đăng nhập | Sai tên JNDI resource, bảng hoặc cột | Kiểm tra Realm scope, DataSource và schema |
| Account login được node A nhưng sai node B | Cấu hình/pepper/provider khác nhau | So sánh release và config theo node |
| UserDatabaseRealm còn plaintext | Chưa có handler hoặc credential chưa được chuyển | Kiểm tra cấu hình, không in password ra log |
| Verifier bị cắt | Cột database quá ngắn | Đo chiều dài record thật và điều chỉnh schema |
| Login p99 tăng mạnh | Iterations/cost hoặc đồng thời quá cao | Benchmark và giới hạn concurrency |
| Bật NestedCredentialHandler nhưng hash không đổi | Handler chỉ verify, không tự rehash | Bổ sung account management flow |
| Password Unicode lỗi sau deploy | Thay encoding/normalization | Đối chiếu phiên bản code và test |
| Truy cập DB vẫn lộ secret | Password nằm trong config/log/backup | Secret manager, permission và rotation |

### 18.1. Chẩn đoán mà không làm lộ dữ liệu

Trên staging có thể log dưới dạng:

~~~text
auth.result=FAILED
auth.backend=DataSourceRealm
auth.algorithm_family=PBKDF2
auth.error_category=INVALID_CREDENTIAL
auth.request_id=...
~~~

Không thêm password, hash, session ID hoặc Authorization header vào log. Nếu cần điều tra account cụ thể, dùng audit store có giới hạn quyền theo chính sách.

## 19. Bài lab: triển khai và kiểm thử PBKDF2 trên Tomcat

Mục tiêu là cấu hình handler an toàn hơn cho Realm, xác minh format, đo hiệu năng và thử migration trên dữ liệu **giả lập**.

### Bước 1. Chuẩn bị

- Tomcat 10.1 và JDK hỗ trợ PBKDF2-HMAC-SHA256.
- Database test chứa bảng `app_users` và `app_user_roles` cùng JDBC DataSource.
- Web application có resource được bảo vệ bằng container-managed authentication.
- Account test có role được cấp đúng; không dùng password thật.
- Môi trường cô lập, không mở Manager ra Internet.

### Bước 2. Cấu hình CredentialHandler

Áp dụng fragment `DataSourceRealm` + `SecretKeyCredentialHandler` ở mục 9, với đúng JNDI name/scope, bảng/cột và cost đã chọn cho lab.

### Bước 3. Tạo verifier thử nghiệm

Dùng `digest.sh`/`digest.bat`, chỉ định thuật toán, iterations, salt length, key length và input file được bảo vệ. Kiểm tra format `salt$iterations$hash` và ghi verifier vào cột tương ứng.

Không đưa input password hoặc verifier vào báo cáo công khai.

### Bước 4. Kiểm thử logic

- Password đúng → đăng nhập thành công, role đúng.
- Password sai → bị từ chối bằng thông báo chung.
- Verifier format hỏng → fail an toàn, log không lộ dữ liệu.
- Tài khoản không tồn tại → không tiết lộ thông tin nhạy cảm.
- Đổi password/reset → verifier mới có salt mới.
- Logout → session bị invalidated theo ứng dụng/framework.

### Bước 5. Benchmark và giới hạn concurrency

Đo verify p50/p95/p99 khi tăng iterations theo policy. Tạo burst nhỏ có kiểm soát, xem CPU, heap, Tomcat busy threads và error rate; tránh làm ảnh hưởng hệ thống dùng chung.

### Bước 6. Thử chuyển đổi legacy

Tạo account test legacy SHA-256 và account PBKDF2. Trên lab, cấu hình `NestedCredentialHandler` để verify hai dạng, rồi xác nhận rằng bản ghi SHA-256 **không tự được thay bằng PBKDF2**. Bổ sung quy trình reset hoặc rehash-on-login ở thành phần quản lý user.

### Bước 7. Báo cáo

| Kiểm tra | Kết quả kỳ vọng | Số đo thực tế |
|---|---|---|
| Realm kết nối credential store | PASS | Ghi kết quả |
| Password PBKDF2 đúng | Login thành công | Ghi kết quả |
| Password sai | Từ chối an toàn | Ghi kết quả |
| Hash sai format | Fail an toàn | Ghi kết quả |
| Secret không trong log | PASS | Ghi kết quả |
| Tải login đồng thời | Trong SLO và ngân sách | Ghi kết quả |
| Legacy migration | Có quy trình update/reset riêng | Ghi kết quả |
| TLS và session | PASS | Ghi kết quả |

## 20. Checklist trước production

### Lưu trữ và mật mã

- [ ] Không lưu mật khẩu dạng rõ, Base64 hoặc MD5/SHA trực tiếp.
- [ ] Có KDF phù hợp: Argon2id/scrypt hoặc PBKDF2 khi có ràng buộc.
- [ ] Salt ngẫu nhiên riêng cho mỗi verifier.
- [ ] Cost được benchmark dưới tải thực tế.
- [ ] Verifier lưu được thuật toán/version/cost để nâng cấp.
- [ ] Không cắt password dài ngoài ý muốn, đặc biệt với bcrypt.
- [ ] Nếu dùng pepper, secret được tách khỏi DB và có kế hoạch rotation.

### Tomcat và Realm

- [ ] Đã xác định container-managed, framework-managed hay IdP.
- [ ] Realm đặt đúng `Engine`/`Host`/`Context`.
- [ ] CredentialHandler có algorithm/cost/salt/key length rõ.
- [ ] Verifier trong store đúng format handler.
- [ ] Handler plaintext/legacy có hạn chót chuyển đổi.
- [ ] User/role store và JNDI resource có quyền tối thiểu.
- [ ] Manager/Host Manager chỉ cho phép account và mạng quản trị hợp lệ.

### Ứng dụng và vận hành

- [ ] Login bắt buộc HTTPS và session cookie an toàn.
- [ ] MFA, rate limit và credential stuffing detection phù hợp.
- [ ] Password reset dùng token một lần và revoke đúng.
- [ ] Password/verifier/Authorization không trong log, tracing và metric.
- [ ] Secret quản lý qua nguồn được bảo vệ, không nằm trong WAR.
- [ ] Có runbook credential leak, database secret rotation và thu hồi session.
- [ ] Các node trong cluster tương thích verifier và secret version.
- [ ] Đã thử upgrade/rollback/migration trên staging và kiểm thử Unicode.

## 21. Kết quả cần đạt sau bài học

Người học có thể giải thích vì sao password cần KDF thích ứng, chọn thuật toán và tham số dựa trên threat model, phân biệt salt/pepper, cấu hình PBKDF2 trong Tomcat Realm và sinh verifier đúng format. Đồng thời, người học biết giới hạn của `NestedCredentialHandler`, thiết kế chuyển đổi credential legacy, bảo vệ secret trong JNDI/Manager, và chứng minh bằng kiểm thử rằng xác thực, log, TLS và rollout nhiều node hoạt động an toàn.

## Tài liệu tham khảo

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): thuật toán, salt, pepper, work factor và migration.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): login, chống enumeration và bảo vệ mật khẩu.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): token reset và quy trình thay mật khẩu.
- [Apache Tomcat 10.1 — CredentialHandler](https://tomcat.apache.org/tomcat-10.1-doc/config/credentialhandler.html): handler, các thuộc tính và format verifier.
- [Apache Tomcat 10.1 — Realm](https://tomcat.apache.org/tomcat-10.1-doc/config/realm.html): Realm và DataSourceRealm.
- [Apache Tomcat 10.1 — Realm Configuration How-To](https://tomcat.apache.org/tomcat-10.1-doc/realm-howto.html): cấu hình xác thực và công cụ digest.
- [Apache Tomcat 10.1 — Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html): hardening runtime, Manager và ứng dụng.
- [NIST Digital Identity Guidelines](https://pages.nist.gov/800-63-4/): tham chiếu chính sách mật khẩu và xác thực; kiểm tra phiên bản áp dụng theo tổ chức.

