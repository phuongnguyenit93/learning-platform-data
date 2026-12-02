# Xác thực, phân quyền và ghi nhận truy cập

Một người dùng mở ứng dụng và nhấn **“Xem đơn hàng”**. Hệ thống cần giải quyết ít nhất ba câu hỏi khác nhau:

1. **Ai đang đưa ra yêu cầu này?** Có đủ bằng chứng đáng tin để xác định danh tính hoặc vai trò phiên hiện hành không?
2. **Chủ thể ấy có được phép xem đơn hàng cụ thể này không?** Có quyền đọc loại tài nguyên đó chưa đủ; đơn hàng phải thuộc đúng người, tổ chức hoặc phạm vi đã được ủy quyền.
3. **Có thể giải thích và điều tra về sau chuyện gì đã xảy ra không?** Những quyết định truy cập, thay đổi quyền và thao tác nhạy cảm có được ghi nhận đúng mức, bảo vệ và truy vết không?

Ba câu hỏi tương ứng với **xác thực (authentication)**, **phân quyền/ủy quyền (authorization)** và **ghi nhận truy cập (accounting/auditing)**. Chúng có quan hệ chặt chẽ nhưng **không thay thế nhau**. Một tài khoản đã đăng nhập hợp lệ vẫn có thể tìm cách xem dữ liệu của người khác. Một quyết định từ chối đúng vẫn có thể bị bỏ sót trong audit log. Một log đầy đủ cũng không ngăn được việc dữ liệu đã bị lộ nếu kiểm tra quyền sai.

Trong chương **An toàn thông tin** của môn **COMPUTER_SCIENCE_FUNDAMENTALS**, bài học kết nối tư duy logic, tập hợp và quan hệ, giao thức mạng, hệ điều hành, cơ sở dữ liệu, thuật toán và thiết kế chương trình để xây dựng một mô hình kiểm soát truy cập có thể giải thích và kiểm thử.

Sau bài học, bạn có thể:

- Phân biệt **identification, authentication, authorization, audit** và khái niệm **principal**, **credential**, **session**, **role**, **permission**.
- Mô tả đúng giới hạn của mật khẩu, MFA, passkey, cookie phiên, access token và giao thức định danh liên kết.
- Xây dựng quy tắc truy cập theo **RBAC, ABAC và quan hệ giữa người dùng với đối tượng**.
- Nhận diện lỗi **IDOR/BOLA**, lộ dữ liệu giữa các tenant, kiểm tra quyền chỉ ở giao diện, quyền quá rộng và lỗi **TOCTOU**.
- Thiết kế audit event có chủ thể, hành động, đối tượng, thời điểm, kết quả và correlation ID mà không ghi lộ bí mật.
- Đặt kiểm thử cho cả trường hợp **được phép lẫn bị từ chối**, cùng kế hoạch theo dõi và thu hồi quyền.

Các ví dụ Python, HTTP và SQL trong bài chủ yếu là **mẫu tư duy và mã minh họa**; một hệ thống production còn cần framework/library đáng tin, vận hành khóa, cấu hình triển khai, giám sát, khả năng chống lỗi và đánh giá theo mô hình đe dọa cụ thể. Không dùng các đoạn ngắn trong bài làm giải pháp bảo mật hoàn chỉnh.

## 1. Vì sao bảo mật truy cập không chỉ là màn hình đăng nhập?

Giả sử một ứng dụng quản lý hồ sơ sức khỏe có hai tài khoản, Lan và Minh. Lan đăng nhập bằng mật khẩu đúng, sau đó sửa URL:

```text
GET /api/records/152
GET /api/records/153
```

Nếu record `152` thuộc Lan nhưng `153` thuộc Minh, câu hỏi cốt lõi không phải **“Lan đã đăng nhập chưa?”**. Câu hỏi là **“Lan có quyền đọc record 153 tại thời điểm request này không?”**

Một hệ thống có thể xác thực tốt nhưng phân quyền sai:

```mermaid
flowchart LR
    U["Người dùng"] --> A["Xác thực danh tính"]
    A --> B{"Có quyền với đối tượng cụ thể?"}
    B -- "Có" --> C["Thực hiện thao tác"]
    B -- "Không" --> D["Từ chối"]
    C --> E["Ghi audit theo chính sách"]
    D --> E
```

### Ba đường biên cần tách

| Ranh giới | Cần trả lời | Ví dụ lỗi khi bỏ qua |
| --- | --- | --- |
| **Danh tính** | Đang tương tác với principal nào? | Nhầm token đã hết hạn thành đăng nhập hợp lệ |
| **Quyền** | Principal ấy được thao tác gì trên đối tượng nào? | Người A đọc hóa đơn của người B |
| **Bằng chứng/giám sát** | Hành động và quyết định truy cập được ghi, đối soát ra sao? | Không thể tìm ra ai đổi quyền admin |

Nếu hệ thống chỉ lưu “user đã login”, nó chưa đủ để cho phép đọc tất cả tài nguyên. Nếu chỉ ghi một dòng `Access denied` không có chủ thể hay request ID, người vận hành rất khó điều tra.

### Một hợp đồng truy cập là mệnh đề có thể kiểm tra

Ví dụ:

> “Một người dùng được xem đơn hàng khi đã xác thực và là chủ sở hữu đơn hàng hoặc có quyền hỗ trợ đã được cấp trong cùng tenant, với các điều kiện bổ sung phù hợp.”

Mệnh đề có thể chuyển thành hàm quyết định, test cases và audit event. Trái lại, phát biểu “mọi người trong hệ thống đều an toàn” quá mơ hồ để triển khai hay chứng minh.

## 2. AAA: Authentication, Authorization, Accounting

Trong nhiều tài liệu về an toàn mạng, cụm **AAA** chỉ ba nhóm chức năng:

- **Authentication:** xác minh những bằng chứng mà bên yêu cầu đưa ra để gắn yêu cầu với một principal.
- **Authorization:** quyết định principal được thực hiện thao tác nào trên tài nguyên nào, trong ngữ cảnh nào.
- **Accounting/auditing:** ghi nhận hoạt động hoặc quyết định phục vụ đối soát, điều tra, giám sát và trách nhiệm giải trình.

Một ví dụ gần gũi là tòa nhà văn phòng:

1. **Authentication:** nhân viên xuất trình thẻ và hệ thống kiểm tra thông tin hợp lệ.
2. **Authorization:** thẻ được phép mở cửa khu nào, vào giờ nào.
3. **Accounting:** hệ thống ghi nhận sự kiện qua cửa theo chính sách.

Một thẻ hợp lệ **không mở được mọi cửa**. Một sự kiện vào cửa được ghi nhận **không chứng minh người qua cửa đã làm gì bên trong phòng**. Đây cũng là giới hạn của từng chức năng khi áp dụng vào phần mềm.

### Identification khác authentication

**Identification** là việc nêu một danh tính được yêu cầu, ví dụ gõ username `lan`. **Authentication** là việc kiểm tra bằng chứng gắn với danh tính ấy, ví dụ một bước đăng nhập được bảo vệ.

Nếu API nhận:

```http
GET /profile?user_id=lan
```

thì tham số `user_id=lan` **không phải bằng chứng** caller chính là Lan. Không được dựa vào một field người dùng tự điền để xây danh tính tin cậy cho request.

### Authentication khác authorization

Một token xác thực hợp lệ nói rằng server có cơ sở liên hệ request với một chủ thể theo hợp đồng. Nó không tự cấp quyền:

```text
authenticated = true
is_admin = false
owner_of_record_153 = false

=> không được đọc record_153 nếu policy chỉ cho owner/admin.
```

### Accounting khác auditing

Trong một số hệ thống, **accounting** nhấn mạnh việc đo ai sử dụng bao nhiêu tài nguyên hoặc phiên kết nối; **auditing** nhấn mạnh bằng chứng kiểm soát, thay đổi và hành vi truy cập. Hai thuật ngữ chồng lấn, nhưng không nên đồng nhất **log số byte truyền** với **audit log thay đổi quyền**.

## 3. Principal, subject, identity và credential

**Principal** là thực thể được hệ thống xem là có danh tính/quyền, chẳng hạn:

- Người dùng cuối `user:42`.
- Tài khoản dịch vụ `service:invoice-worker`.
- Process chạy với một OS user/group.
- Ứng dụng OAuth client với danh tính đã đăng ký.
- Thiết bị được cấp chứng chỉ hoặc khóa.

**Subject** thường là thực thể đang thực hiện hành động trong một quyết định truy cập; **resource/object** là đối tượng bị thao tác. Tùy mô hình, subject có thể là phiên, process hoặc principal đã được ánh xạ.

### Identity không phải credential

Một danh tính có thể được xác minh bằng các credential khác nhau:

| Khái niệm | Vai trò |
| --- | --- |
| User ID | Định danh tài khoản trong hệ thống |
| Password/passkey | Bằng chứng/phương thức tham gia xác thực |
| Session ID | Tham chiếu tới một phiên đã được thiết lập |
| Access token | Vật mang thông tin/quyền truy cập theo hợp đồng |
| Client certificate | Phương tiện xác thực endpoint/client trong giao thức phù hợp |
| Role | Nhóm quyền, không phải tự thân một credential |
| Permission | Quy tắc cho phép/thao tác, không phải một danh tính |

Đổi mật khẩu **không nhất thiết đổi user ID**. Thu hồi một access token **không tự xóa tài khoản**. Cấp role `support-agent` **không chứng minh** một người đang giữ credential của tài khoản support.

### Nhiều danh tính trong một yêu cầu

Một HTTP request có thể đi qua:

```text
Người dùng Lan
   -> Browser session
   -> Reverse proxy / API gateway
   -> Order service chạy dưới service account
   -> Database connection có DB principal riêng
```

Cần biết **principal nào** được sử dụng ở mỗi tầng. Database có thể thấy `db_user=app_rw` chứ không biết người dùng cuối Lan, trừ khi ứng dụng truyền ngữ cảnh đáng tin theo cơ chế được thiết kế.

### Nhận diện và quyền của OS không thay quyền nghiệp vụ

Một process có quyền đọc file trên đĩa **không tự có quyền trả nội dung file đó cho mọi user API**. Quyền OS, DB và application bảo vệ những ranh giới khác nhau; một thiết kế đúng cần phối hợp chúng.

## 4. Luồng đăng nhập: ai phát biểu điều gì, ai kiểm chứng điều gì?

Trong một ứng dụng web dùng tài khoản/mật khẩu, trình tự khái niệm:

```mermaid
sequenceDiagram
    participant U as User/Browser
    participant S as Auth server
    participant D as Credential store
    U->>S: Username + password qua kênh bảo vệ
    S->>D: Tìm account và password verifier
    D-->>S: Hash + policy metadata
    S->>S: Kiểm tra password và điều kiện đăng nhập
    alt Thành công
        S-->>U: Thiết lập session/credential phiên
    else Thất bại
        S-->>U: Từ chối, không lộ dữ liệu nhạy cảm
    end
```

Trong hệ thống dùng MFA, passkey hay Identity Provider (IdP), số bước và bên tham gia sẽ khác. Đặc biệt, “xác thực bằng SSO” không có nghĩa mọi backend có quyền tin mọi request mang tên user trong header.

### Tin cậy chỉ sau khi kiểm tra

Một request như:

```http
GET /api/me
X-User-Id: 42
```

không có nghĩa caller là `user:42`. Nếu header được phép đi thẳng từ client ngoài vào backend rồi backend tin nó, client có thể tự nhận danh tính khác.

Trong hạ tầng có proxy xác thực, header danh tính chỉ có thể được tin **nếu boundary mạng, xác thực giữa proxy/backend, việc loại bỏ header không tin cậy và chính sách tin cậy đã được thiết kế đúng**.

### Tài khoản bị khóa, vô hiệu hóa và thu hồi phiên

Một credential có thể đã hợp lệ khi đăng nhập nhưng **tài khoản bị vô hiệu hóa sau đó**. Ứng dụng phải định nghĩa thời điểm thay đổi này có hiệu lực đối với các phiên/token đang tồn tại. Hệ thống chỉ kiểm tra một lần lúc login có thể để quyền cũ tồn tại lâu ngoài ý muốn.

## 5. Yếu tố xác thực và giới hạn của từng phương thức

Thường nhóm yếu tố xác thực thành:

1. **Something you know:** mật khẩu, PIN.
2. **Something you have:** thiết bị/khóa bảo mật, authenticator phù hợp.
3. **Something you are:** đặc điểm sinh trắc học được sử dụng theo cơ chế nhất định.

**MFA (Multi-Factor Authentication)** cần nhiều yếu tố **thực sự khác loại** theo mô hình; dùng hai mật khẩu không tự thành MFA. Một ứng dụng có thể dùng thêm tín hiệu rủi ro như thiết bị, vị trí, lịch sử hành vi, nhưng các tín hiệu ấy **không tự là yếu tố xác thực mạnh**.

### Bảng so sánh khái niệm

| Phương thức | Điểm mạnh chính | Hạn chế cần lưu ý |
| --- | --- | --- |
| Mật khẩu | Phổ biến, dễ triển khai giao diện | Phishing, reuse, credential stuffing |
| TOTP trên authenticator | Thêm một yếu tố, hoạt động không cần SMS | Mã có thể bị phishing theo thời gian thực |
| SMS OTP | Dễ tiếp cận trong một số bối cảnh | SIM swap, chiếm số, độ tin cậy mạng, phishing |
| Push approval | Có thể thuận tiện | Push fatigue/approval nhầm; cần ràng buộc ngữ cảnh |
| Security key/passkey FIDO | Có thể chống phishing nhờ ràng buộc origin/RP | Enrollment/recovery và quản lý thiết bị cần thiết kế |
| Client certificate/mTLS | Thích hợp một số service-to-service | Vận hành PKI, rotate/revoke, bảo vệ private key |

### Không dùng mã OTP như toàn bộ bằng chứng quyền truy cập

OTP thường chỉ phục vụ một bước **xác thực theo thời gian hoặc thử thách**. Sau khi xác minh, hệ thống vẫn phải tạo session an toàn, kiểm tra authorization cho request và ghi nhận hành động phù hợp.

### Khôi phục tài khoản là một phần của bảo mật

Nếu quy trình “quên mật khẩu” chỉ cần biết email hiển thị hoặc gọi hỗ trợ với thông tin dễ đoán, kẻ tấn công có thể bỏ qua MFA mạnh. Account recovery, thay thiết bị, đổi email, reset MFA và thông báo bất thường cần mức xác minh và bảo vệ cân xứng với độ nhạy tài khoản.

## 6. Mật khẩu: lưu password verifier, không lưu mật khẩu rõ

Trong một hệ thống xác thực bằng mật khẩu, server phải **xác minh** secret người dùng cung cấp mà không cần lưu mật khẩu gốc dưới dạng plaintext. Cách đúng là sử dụng **password hashing/KDF được thiết kế để xử lý mật khẩu**, ví dụ Argon2id với cấu hình thích hợp, hoặc cơ chế được khuyến nghị và hỗ trợ bởi nền tảng theo chính sách hiện hành.

### Vì sao hash thông thường chưa đủ?

Hàm hash nhanh như SHA-256 được thiết kế để tính nhanh, phù hợp nhiều tác vụ kiểm tra tính toàn vẹn. Nhưng người dùng thường chọn mật khẩu có entropy thấp hơn nhiều một khóa mật mã ngẫu nhiên. Kẻ tấn công có thể thử một số lượng lớn mật khẩu đoán được trên dữ liệu verifier bị lộ.

Password hashing chuyên dụng dùng **work factor** và trong một số thuật toán còn dùng **bộ nhớ đáng kể**, làm chi phí đoán thử mỗi mật khẩu cao hơn. Chi phí phải được hiệu chỉnh theo khả năng phần cứng, yêu cầu latency và nguy cơ DoS.

### Salt và pepper

- **Salt:** giá trị ngẫu nhiên riêng cho mỗi mật khẩu, thường **không bí mật**, được lưu cùng verifier. Salt giúp tránh những tài khoản có cùng mật khẩu tự cho cùng kết quả và ngăn bảng hash tái sử dụng đơn giản.
- **Pepper:** secret bổ sung do hệ thống quản lý ở nơi tách khỏi database verifier, nếu kiến trúc sử dụng. Pepper cần quản lý khóa, rotation và kế hoạch khi bị lộ.

Không dùng một “salt bí mật toàn hệ” thay cho salt ngẫu nhiên từng bản ghi. Và cũng không coi pepper là lý do được phép dùng thuật toán hash mật khẩu yếu.

### Mã giả quy trình xác minh

```text
Khi đăng ký/đổi mật khẩu:
    salt <- sinh ngẫu nhiên theo API an toàn
    verifier <- password_KDF(password, salt, parameters)
    store(account_id, verifier, parameters)

Khi đăng nhập:
    verifier, parameters <- lookup(account_id)
    result <- password_KDF_verify(candidate, verifier, parameters)
    nếu đúng và policy hợp lệ -> tiếp tục cấp phiên/MFA
    nếu sai -> từ chối, giới hạn nỗ lực, ghi security event
```

Hệ thống nên dùng **thư viện password hashing được duy trì**, không tự thiết kế một hàm mã hóa/mật mã bằng phép cộng hay nối chuỗi.

### Hash không phải encryption

Hash mật khẩu không nhằm để giải mã trở lại. Encryption hai chiều có chỗ dùng riêng, nhưng **không nên lưu mật khẩu người dùng theo cách chương trình thường ngày có thể giải mã để hiển thị**.

### So sánh verifier và cập nhật thuật toán

Phần lớn thư viện password hashing an toàn cung cấp cả chức năng **verify** và metadata thuật toán/parameters để nâng cấp verifier sau khi người dùng đăng nhập hợp lệ. Không tự thực hiện so sánh raw hash bằng những cách có thể gây lỗi thời gian hoặc encoding; dùng API thư viện thích hợp.

### Mật khẩu bị lộ qua những kênh khác

Ngay cả khi database lưu verifier đúng, plaintext password vẫn có thể bị lộ nếu:

- Ghi log nguyên request body.
- Đưa mật khẩu vào URL/query string.
- Chia sẻ bằng email không bảo vệ.
- Bị phishing hoặc malware trên client.
- Thu thập qua kết nối không được bảo vệ.

**Lưu verifier đúng là điều kiện quan trọng, không phải bảo đảm toàn bộ luồng xác thực đã an toàn.**

## 7. Chống đoán mật khẩu, credential stuffing và enumeration

Một login endpoint cho phép thử vô hạn có thể bị lạm dụng để dò mật khẩu. Hai kiểu khác nhau:

- **Brute force / password guessing:** thử các mật khẩu khả dĩ với một hoặc nhiều account.
- **Credential stuffing:** dùng cặp username/password đã lộ từ nơi khác để thử tự động.

### Những cơ chế phòng thủ cần phối hợp

1. Giới hạn số lần thử theo **account, IP, device và tín hiệu rủi ro**, tránh chỉ một khóa đếm dễ bị né.
2. Backoff hoặc throttling có chính sách rõ, cân nhắc nguy cơ bị lợi dụng để khóa tài khoản người khác.
3. MFA/phishing-resistant authentication cho trường hợp nhạy cảm.
4. Phát hiện mật khẩu yếu hoặc đã lộ qua dịch vụ/chính sách phù hợp.
5. Giám sát tỷ lệ thất bại, source bất thường và đợt tăng request.
6. Bảo vệ cả **password reset, OTP verification, recovery, token issuance**, không chỉ đường `/login`.

### Enumeration

Nếu endpoint trả:

```text
"Username không tồn tại"
```

cho tài khoản lạ nhưng:

```text
"Sai mật khẩu"
```

cho tài khoản có thật, attacker có thể suy ra danh sách tài khoản. Thông báo công khai thường nên tránh lộ chi tiết không cần thiết, đồng thời log vận hành vẫn giữ lý do nội bộ với quyền hạn chặt.

Tuy nhiên, không thể cam kết chống enumeration chỉ bằng **một câu thông báo chung**; response time, luồng email reset và các thay đổi hành vi cũng có thể tạo tín hiệu. Cần đo và kiểm thử dưới threat model.

### Không lưu credential trong log

Log chỉ nên lưu metadata cần thiết như:

```json
{
  "event": "auth.login_failed",
  "principal_hint": "account:42",
  "reason_code": "INVALID_CREDENTIAL",
  "source_context": "redacted",
  "outcome": "deny"
}
```

Không đưa password, mã OTP, session cookie, access token hay secret recovery vào audit log. Ngay cả `principal_hint` cũng cần giới hạn truy cập và retention vì có thể là dữ liệu cá nhân.

## 8. MFA, passkey và ràng buộc xác thực với website

**MFA** làm tăng độ khó của việc chiếm tài khoản khi một yếu tố bị lộ. Nhưng không phải mọi phương thức MFA đều chống phishing ở cùng mức.

### TOTP

Ứng dụng authenticator có thể tạo mã một lần dựa trên secret chung và bước thời gian. Server kiểm tra mã theo **cửa sổ thời gian có giới hạn** và có thể áp thêm kiểm soát chống replay/rate limit.

Mã TOTP vẫn có thể bị trang phishing thu thập rồi dùng lại ngay tại dịch vụ thật, nên **có MFA không đồng nghĩa phishing-resistant**.

### WebAuthn/FIDO2/passkey

Trong mô hình WebAuthn, client và authenticator sử dụng **cặp khóa bất đối xứng**. Khóa riêng được bảo vệ theo mô hình của authenticator; server giữ thông tin khóa công khai tương ứng để xác minh chữ ký của một thử thách. Việc ràng buộc với **relying party ID/origin** giúp chống nhiều kiểu phishing chuyển tiếp.

```mermaid
sequenceDiagram
    participant U as Browser + Authenticator
    participant S as Relying Party Server
    U->>S: Bắt đầu authentication
    S-->>U: Challenge + RP context
    U->>U: Kiểm tra origin/RP, user verification theo policy
    U-->>S: Assertion có chữ ký và metadata
    S->>S: Verify challenge, RP, origin, signature và policy
    S-->>U: Thiết lập session phù hợp
```

Đây là mô hình khái niệm, không phải toàn bộ thông điệp WebAuthn. Server cần dùng **implementation chuẩn**, xác thực các trường theo phiên bản/giao thức và quản lý credential lifecycle đúng.

### Passkey không làm authorization biến mất

Passkey giúp xác thực chủ thể đáng tin hơn trước một số tấn công. Nhưng sau login, server vẫn phải kiểm tra:

```text
User 42 được đọc tài liệu 101?
User 42 được xóa tài liệu 101?
User 42 được cấp role admin cho user 99?
```

Ba câu hỏi có thể có **ba kết quả khác nhau** cho cùng một user đã xác thực bằng passkey.

### Recovery và step-up authentication

Thao tác nhạy cảm như đổi phương thức xác thực, xuất dữ liệu hàng loạt hoặc cấp quyền admin có thể yêu cầu **step-up authentication**, tức xác minh bổ sung theo chính sách trước khi thực hiện. Recovery phải được thiết kế với mức bảo đảm tương ứng; nếu có đường reset quá dễ, passkey mạnh không đủ bảo vệ toàn bộ tài khoản.

## 9. Session: đăng nhập một lần, xác thực các yêu cầu tiếp theo

Web application thường sử dụng **session** để liên kết nhiều request với một trạng thái đăng nhập. Trong mô hình server-side session:

1. Client xác thực.
2. Server tạo một **session identifier khó đoán**, liên kết với principal và metadata phiên trong nơi lưu trữ thích hợp.
3. Client gửi identifier cùng các request sau, thường qua cookie.
4. Server tra session, kiểm tra còn hiệu lực và áp authorization cho tài nguyên cụ thể.

```mermaid
flowchart LR
    B["Browser"] -- "Cookie chứa opaque session ID" --> S["API"]
    S --> T[("Session store")]
    T --> S
    S --> P{"Policy trên resource?"}
    P -- Allow --> R["Response"]
    P -- Deny --> D["403 / xử lý từ chối"]
```

### Session ID không phải username

Một session ID phải không dễ đoán; không dùng `session_id = user_id` hoặc giá trị đếm tăng đơn giản làm bearer credential. ID cần được tạo bằng nguồn ngẫu nhiên mật mã an toàn hoặc cơ chế tương đương do framework cung cấp.

### Session fixation

Nếu một session ID tồn tại **trước khi đăng nhập** và được giữ nguyên sau khi nâng cấp trạng thái xác thực, attacker có thể tìm cách buộc người dùng dùng một ID đã biết. Hệ thống nên **rotate/regenerate session identifier** khi có sự thay đổi đáng kể về mức đặc quyền theo cơ chế framework.

### Session lifetime

Thường có nhiều hạn:

- **Idle timeout:** hết hạn sau một thời gian không hoạt động.
- **Absolute lifetime:** không kéo dài vô hạn dù có hoạt động.
- **Reauthentication/step-up:** yêu cầu xác minh lại trước thao tác nhạy cảm.
- **Revocation:** logout, khóa tài khoản, sự kiện bảo mật có thể làm session không còn hiệu lực.

Việc thu hồi session phải được thực thi ở nơi **kiểm tra** session. Chỉ xóa cookie trên một browser không nhất thiết thu hồi một ID đã bị đánh cắp trên máy khác.

### Session store và hệ phân tán

Nếu API có nhiều replica, session có thể được quản lý trong storage chung hoặc cơ chế thích hợp. Khi vừa thu hồi session, các replica có thể có **cache lag**; cần xác định độ trễ thu hồi tối đa chấp nhận được và trường hợp không thể liên lạc session store.

## 10. Cookie phiên: Secure, HttpOnly, SameSite và phạm vi

HTTP cookie là một cơ chế browser gửi dữ liệu theo những quy tắc origin/domain/path và thuộc tính cookie. Với session cookie mang bearer credential, cần cấu hình phù hợp.

Ví dụ minh họa:

```http
Set-Cookie: __Host-session=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Trong cấu hình browser hiện đại hỗ trợ prefix `__Host-`, cookie này phải được đặt từ một kết nối an toàn, có `Secure`, `Path=/` và **không có `Domain`**, giúp ràng buộc phạm vi host chặt hơn. Giá trị placeholder `<opaque-id>` phải là một ID khó đoán thực sự.

### Từng thuộc tính giúp gì?

| Thuộc tính | Ý nghĩa chính | Không tự bảo đảm |
| --- | --- | --- |
| `Secure` | Chỉ gửi cookie qua kênh an toàn theo chính sách browser | Server không có lỗi authorization |
| `HttpOnly` | Script phía client không truy cập cookie qua API thông thường | Không ngăn mọi tác hại của XSS |
| `SameSite` | Hạn chế cookie trong một số ngữ cảnh cross-site | Không thay thế mọi biện pháp CSRF |
| `Path` | Xác định phạm vi path gửi cookie | Không phải ranh giới bảo mật mạnh giữa app cùng host |
| `Domain` | Quy định phạm vi domain/subdomain nếu cho phép | Không xác thực được danh tính ứng dụng |
| `Max-Age`/`Expires` | Tuổi cookie ở browser | Không thay logic thu hồi session tại server |

### Cookie do browser tự gửi

Nếu browser tự đính kèm session cookie cho một request, ứng dụng có thể gặp **CSRF**: kẻ tấn công khiến browser của người dùng gửi request trái ý muốn tới một website mà browser đang có cookie hợp lệ.

Vì vậy cookie an toàn cần đi cùng **CSRF protection**, thiết kế HTTP method đúng và kiểm tra origin/request theo mô hình phù hợp. Các biện pháp sẽ được phân tích ở phần sau.

### Không đặt secret vào URL

Session ID và token có thể bị ghi vào browser history, reverse proxy log, referer hoặc analytics nếu đặt trong query string. Nên tránh truyền bearer credential qua URL; dùng phương thức/header/cookie phù hợp với giao thức và threat model.

## 11. CSRF và XSS: hai rủi ro khác nhau quanh phiên đăng nhập

**Cross-Site Request Forgery (CSRF)** và **Cross-Site Scripting (XSS)** đều có thể ảnh hưởng ứng dụng web đã đăng nhập, nhưng có cơ chế khác nhau.

### CSRF

Browser có thể tự động gửi cookie tới website đang đăng nhập, kể cả khi request được kích hoạt từ một trang khác trong một số điều kiện. Nếu endpoint nhận thao tác thay đổi dữ liệu chỉ dựa vào cookie mà không kiểm tra ý định/ngữ cảnh thích hợp, kẻ tấn công có thể lừa browser gửi yêu cầu.

Ví dụ một endpoint đổi email:

```http
POST /account/change-email
Content-Type: application/x-www-form-urlencoded

new_email=example@invalid.test
```

Nếu request này mang session của nạn nhân do browser tự gửi, server phải có cơ chế xác minh yêu cầu hợp lệ, không được suy rằng **cookie hợp lệ đồng nghĩa chính người dùng đã chủ động yêu cầu**.

Biện pháp thường gặp:

- **CSRF token** được ràng buộc với session/ngữ cảnh theo thiết kế framework.
- Kiểm tra **Origin** hoặc metadata request phù hợp theo policy, với xử lý giá trị thiếu hợp lý.
- Thiết lập `SameSite` thích hợp theo nhu cầu UX và đường đăng nhập.
- Không thực hiện thao tác thay đổi trạng thái qua GET theo kiểu vô tình.
- Với giao thức/API dùng token thủ công trong header, đánh giá riêng khả năng bị browser hoặc website khác gọi; không áp dụng máy móc mọi quy tắc cookie.

### XSS

**XSS** xảy ra khi dữ liệu không tin cậy được đưa vào ngữ cảnh thực thi nội dung web mà không được mã hóa/kiểm soát đúng. Script độc hại có thể thao tác giao diện hoặc gửi request với quyền của phiên, ngay cả khi session cookie có `HttpOnly`.

Các biện pháp gồm:

- **Output encoding theo ngữ cảnh** HTML text, HTML attribute, URL, JavaScript hoặc CSS.
- Framework template có auto-escaping đúng và tránh tạo HTML động không an toàn.
- Hạn chế các API như `innerHTML` với dữ liệu chưa được kiểm soát.
- Content Security Policy (CSP) như lớp phòng thủ bổ sung.
- Xác thực input và quản lý thư viện, không dùng chỉ một regex làm giải pháp tổng thể.

### Phân biệt ngắn

| Tấn công | Cốt lõi | Ví dụ biện pháp |
| --- | --- | --- |
| CSRF | Browser gửi yêu cầu ngoài ý muốn nhưng mang cookie hợp lệ | CSRF token, Origin checks, SameSite, method discipline |
| XSS | Nội dung không tin cậy được thực thi trong ứng dụng web | Contextual output encoding, safe DOM APIs, CSP |

**Chặn CSRF không sửa được XSS và ngược lại.** Phân quyền server-side vẫn phải được áp dụng với mọi request dù nguồn kích hoạt là gì.

## 12. Access token, refresh token và bearer credential

Một **access token** là credential cho phép caller yêu cầu truy cập một API theo **phạm vi và điều kiện** được định nghĩa. Token có thể là một chuỗi opaque được server tra cứu hoặc là một cấu trúc có chữ ký như JWT; **loại token và cách kiểm tra là lựa chọn kiến trúc**.

### Bearer token

Với bearer token, ai giữ token hợp lệ thường có thể dùng nó trong phạm vi được cấp, trừ khi có ràng buộc bổ sung theo protocol. Vì vậy:

- Không ghi token rõ vào log hoặc URL.
- Dùng kênh truyền bảo vệ như TLS phù hợp.
- Giới hạn **lifetime, audience, scope và quyền**.
- Có kế hoạch thu hồi/rotation và xử lý rò rỉ.

Ví dụ request:

```http
GET /api/orders/OD-17
Authorization: Bearer <access-token>
```

Đây là **cú pháp minh họa**; không nên chép token thật vào tài liệu, repository hay output debug.

### Refresh token

Refresh token thường được dùng để xin access token mới mà không bắt người dùng đăng nhập lại toàn bộ theo cơ chế cho phép. Nó có thể có **thời hạn dài hơn** và là credential rất nhạy cảm.

Thiết kế cần xem:

- Lưu trữ an toàn theo loại client.
- Rotation và **reuse detection** khi protocol/issuer hỗ trợ.
- Thu hồi theo device/session/account.
- Phạm vi ràng buộc và xử lý client bị mất thiết bị.
- Không trao refresh token rộng rãi cho mọi backend downstream.

### Opaque token và token tự chứa

| Kiểu | Ưu điểm có thể có | Chi phí/giới hạn |
| --- | --- | --- |
| Opaque token | Server/introspection kiểm soát trạng thái trung tâm, có thể thu hồi nhanh hơn | Phụ thuộc lookup/introspection và khả năng cache |
| Token tự chứa có chữ ký | Resource server có thể kiểm tra chữ ký và claims cục bộ | Thu hồi sớm phức tạp hơn nếu token sống lâu |

Token tự chứa **không tự an toàn hơn** opaque token. Cả hai đều phải có issuer/audience/lifetime/policy phù hợp.

### Scope không thay kiểm tra quyền đối tượng

Token có scope `orders:read` có thể cho biết caller được dùng chức năng đọc đơn trong phạm vi đã cấp, nhưng **chưa chứng minh** caller được đọc **đơn OD-17**. Server vẫn cần kiểm tra quan hệ với đơn hàng, tenant và trạng thái.

## 13. JWT: chữ ký xác minh nguồn, không thay chính sách phân quyền

**JSON Web Token (JWT)** là một định dạng claim có các phần được mã hóa theo quy tắc của JWT/JWS/JWE. JWT thường gặp dưới dạng **JWS có chữ ký**, biểu diễn ba phần phân cách bằng dấu chấm; nhưng không phải mọi JWT đều là “ba phần Base64 và một chữ ký” trong mọi cấu hình.

### Một payload ví dụ

```json
{
  "iss": "https://identity.example.invalid",
  "sub": "user:42",
  "aud": "orders-api",
  "exp": 1796000000,
  "iat": 1795996400,
  "scope": "orders:read"
}
```

Đây là **claims minh họa**, không phải token có thể sử dụng. Timestamp và issuer chỉ phục vụ ví dụ.

### Một resource server cần kiểm tra gì?

Với JWT ký số dùng làm access token, tùy giao thức cần:

1. Token đúng format và loại mong đợi.
2. Chữ ký hợp lệ theo **thuật toán được cho phép**, khóa tin cậy và key ID/rotation được xử lý đúng.
3. `iss` đúng **issuer** mà API tin cậy cho loại token ấy.
4. `aud` chứa **audience** của API, tránh dùng token được phát cho dịch vụ khác.
5. `exp`, `nbf`, `iat` theo các quy tắc thời gian và clock skew đã định.
6. Claims bắt buộc, scope, client/subject binding và token status theo chính sách.
7. **Authorization trên resource cụ thể** sau khi token đã được xác thực.

Không cho dữ liệu từ header không tin cậy tự chọn thuật toán hoặc khóa ngoài policy của server. Không chấp nhận token vô chữ ký hoặc token ID tùy ý chỉ vì một parser trả ra JSON đọc được.

### Base64url không phải encryption

Payload một JWT dạng JWS thường có thể được **đọc** bởi người giữ token vì encode Base64url chỉ đổi cách biểu diễn. Không đặt password, secret hoặc dữ liệu cá nhân nhạy cảm trong claim chỉ vì token có chữ ký.

Chữ ký chứng minh token không bị sửa ngoài điều kiện của thuật toán/khóa, **không che nội dung**. Nếu cần bảo mật nội dung token, chọn giao thức/định dạng phù hợp và bảo vệ kênh/lưu trữ.

### Vấn đề thu hồi

Một JWT access token còn `exp` nhưng user đã bị khóa có thể vẫn được validator cục bộ chấp nhận nếu hệ thống **không có cơ chế thu hồi/phiên bản quyền/introspection** thích hợp. TTL ngắn, denylist, key rotation hay phiên bản quyền đều có tradeoff; phải chọn theo độ trễ thu hồi chấp nhận được.

### Không dùng decode như verify

Một hàm giải mã payload thành JSON **không tự xác minh chữ ký**. Khi dùng thư viện JWT, cần gọi đúng chức năng **verify/validate** với các tham số bị giới hạn bởi cấu hình server, không tin nội dung token tự tuyên bố là hợp lệ.

## 14. OAuth 2.0 và OpenID Connect: ủy quyền và đăng nhập liên kết

**OAuth 2.0** là một framework ủy quyền, thường dùng để cấp token cho client truy cập tài nguyên theo quyền đã được chấp thuận trong một phạm vi. **OpenID Connect (OIDC)** xây dựng trên OAuth 2.0 để cung cấp lớp **định danh và xác thực** cho ứng dụng theo giao thức.

### Vai trò khái niệm trong OAuth

- **Resource owner:** chủ thể sở hữu/quản lý quyền truy cập tài nguyên trong mô hình tương ứng.
- **Client:** ứng dụng muốn truy cập.
- **Authorization server:** cấp token sau quy trình phù hợp.
- **Resource server:** API/tài nguyên được bảo vệ, kiểm tra token và authorization.

### OAuth access token không mặc định là bằng chứng đăng nhập

Một ứng dụng nhận access token dùng để gọi `photos-api` không nên coi token đó tự là “ID token đăng nhập người dùng cho ứng dụng tôi”. OIDC có **ID token** với những yêu cầu kiểm tra riêng cho relying party/client.

### Authorization Code + PKCE

Một luồng phổ biến cho ứng dụng người dùng là **Authorization Code Flow với PKCE**:

```mermaid
sequenceDiagram
    participant U as Browser/User
    participant C as Client App
    participant I as Authorization Server/IdP
    participant R as Resource API
    U->>C: Bắt đầu đăng nhập/ủy quyền
    C->>I: Authorization request + code challenge + state/nonce theo protocol
    I->>U: Xác thực và lấy consent nếu cần
    I-->>C: Authorization code qua redirect
    C->>I: Đổi code + code verifier theo protocol
    I-->>C: Tokens phù hợp
    C->>R: Access token cho đúng audience
    R-->>C: Resource sau authorization
```

**PKCE** ràng buộc lần đổi authorization code với proof ban đầu, giúp giảm rủi ro code interception theo threat model. Các tham số như `state`, `nonce`, redirect URI và issuer validation phục vụ những vai trò khác nhau; ứng dụng phải dùng đúng quy tắc cho protocol/flow của mình.

### Consent không đồng nghĩa quyền vô hạn

Người dùng đồng ý cho ứng dụng đọc một phạm vi dữ liệu không tự cấp quyền admin của toàn hệ thống. Access token vẫn phải có scope, audience và điều kiện đối tượng; API không được tin rằng đã có màn hình consent thì không cần kiểm tra quyền.

### SSO và logout

Single Sign-On (SSO) cho phép dùng một phiên với IdP để truy cập nhiều ứng dụng theo giao thức, nhưng **logout tại ứng dụng, logout IdP và thu hồi token downstream có thể là những hành động khác nhau**. Cần định nghĩa session lifecycle và các luồng front-channel/back-channel nếu sử dụng.

## 15. Xác thực máy với máy và danh tính dịch vụ

Không phải mọi yêu cầu đến từ con người. Một worker tự động có thể gọi API hóa đơn mỗi giờ, hoặc một service đọc message từ queue rồi ghi kết quả vào database.

### Service identity khác user identity

`service:inventory-worker` có thể được xác thực là một chương trình/điểm cuối đáng tin theo cơ chế mTLS, workload identity hoặc token phù hợp. Điều đó **không đồng nghĩa** worker được đọc mọi dữ liệu mọi tenant.

Một yêu cầu chạy thay người dùng có thể cần biết:

- **Actor:** service thực hiện request.
- **Subject/on-behalf-of:** người dùng hoặc thực thể mà service đang phục vụ.
- **Delegation:** quyền cụ thể đã được ủy quyền.
- **Resource tenant/context:** dữ liệu thuộc tổ chức nào.

Các khái niệm này phải được thể hiện theo protocol được tin cậy, không dựa vào chuỗi `X-User-Id` do caller ngoài tự đặt.

### mTLS

**Mutual TLS** cho phép hai đầu xác thực lẫn nhau bằng chứng chỉ/khóa theo cấu hình trust và policy. Nó có thể giúp xác định danh tính service ở lớp kênh truyền, nhưng **resource server vẫn phải ánh xạ chứng chỉ/service identity sang permissions và kiểm tra thao tác cụ thể**.

### API key

API key thường là bearer secret hoặc định danh kèm bí mật, dùng cho truy cập từ client/service trong những hệ thống nhất định. Thiết kế nên:

- Cấp key riêng cho từng client/ứng dụng và phạm vi.
- Chỉ lưu/truyền theo cách phù hợp, tránh đưa vào URL/log.
- Hỗ trợ rotation/revocation.
- Rate-limit và giám sát theo key.
- Không coi một key dùng chung cho mọi service là danh tính đủ chi tiết để audit.

### Workload identity và secret rotation

Trong hạ tầng hiện đại, hệ thống có thể cấp token ngắn hạn dựa trên danh tính workload được xác thực, giảm nhu cầu gắn secret tĩnh dài hạn vào source code. Nhưng điều kiện bootstrap, quyền cấp token và rotation vẫn phải bảo vệ. Một credential hết hạn/được rotate không được làm toàn bộ retry loop ghi log token ra ngoài khi lỗi.

## 16. Authorization như một hàm quyết định

Xác thực trả lời **ai đang yêu cầu**. Phân quyền trả lời **yêu cầu đó có được phép không** theo chính sách của hệ thống.

Một cách mô hình hóa:

\[
\operatorname{Allow}(s,a,r,c)\in\{\mathrm{true},\mathrm{false}\},
\]

trong đó:

- `s` (*subject/principal*): chủ thể.
- `a` (*action*): thao tác, ví dụ read, update, delete, approve.
- `r` (*resource*): đối tượng cụ thể, ví dụ đơn hàng OD-17.
- `c` (*context*): tenant, thời gian, môi trường, trạng thái đối tượng và thuộc tính liên quan.

Ví dụ:

```text
Allow(user=42, action="orders.read", resource=OD-17, context=tenant-A)
=> true nếu policy và dữ liệu đáng tin cùng xác nhận.

Allow(user=42, action="orders.delete", resource=OD-17, context=tenant-A)
=> có thể false dù read=true.
```

### Permission là cặp hành động–đối tượng hoặc phạm vi

Một role `report-viewer` có thể cho phép:

```text
reports.list  trong tenant A
reports.read  với report thuộc tenant A
```

nhưng không cho phép:

```text
reports.delete
users.grant_admin
secrets.read
```

**Scope** thường là phạm vi quyền trong một token hoặc policy, nhưng phạm vi ấy vẫn phải được ánh xạ tới **resource và context đang thao tác**.

### Default deny

Một chính sách an toàn thường dùng:

\[
\text{Nếu không chứng minh được Allow, quyết định Deny.}
\]

Nguyên tắc này đặc biệt quan trọng khi thiếu field, tenant không xác định, token không hợp lệ hoặc policy service bị lỗi. Tuy vậy cần thiết kế các đường **khôi phục/hỗ trợ vận hành** có kiểm soát để tránh sự cố availability khi policy store không hoạt động.

### Chính sách phải được thực thi tại điểm đáng tin

Giao diện có thể ẩn nút “Xóa”, nhưng user vẫn có thể gửi HTTP request trực tiếp. Vì vậy authorization phải được **enforce ở server/resource boundary**, không dựa riêng vào trạng thái UI hoặc logic JavaScript trên trình duyệt.

## 17. Mô hình access-control matrix, ACL và capability

Trong tư duy khoa học máy tính, một hệ thống có thể được mô hình bằng **ma trận truy cập**:

| Subject \ Resource | Đơn OD-1 | Đơn OD-2 | Danh mục sản phẩm | Bảng nhân viên |
| --- | --- | --- | --- | --- |
| Khách Lan | read | deny | read | deny |
| Khách Minh | deny | read | read | deny |
| Nhân viên hỗ trợ | read theo tenant/policy | read theo tenant/policy | read | deny |
| Quản trị nhân sự | deny | deny | read | read/update |

Các ô thể hiện **tập thao tác** được phép, không chỉ yes/no nếu mỗi tài nguyên có nhiều hành động.

### Access Control List (ACL)

Với mỗi **resource**, lưu danh sách principal/role và quyền được cấp cho nó. Ví dụ:

```text
Document DOC-7:
    owner: user:42       -> read, update, delete
    editor: group:team5  -> read, update
    viewer: user:81      -> read
```

ACL phù hợp một số hệ thống chia sẻ file và tài liệu, nhưng cần xử lý inheritance, nhóm, thu hồi và cách policy mặc định tương tác.

### Capability

Một **capability** là tham chiếu/credential chứa quyền đối với tài nguyên theo mô hình hệ thống. Sở hữu capability có thể cho phép thao tác mà không cần tra ACL theo cùng cách, tùy implementation.

Khả năng ủy quyền, truyền capability, thu hồi hoặc giới hạn thời hạn cần được thiết kế rõ. Không xem “link chia sẻ có token bí mật” là hoàn toàn vô hại: ai có link/token có thể có quyền trong phạm vi link, và link có thể bị lộ.

### ACL/capability và RBAC/ABAC có thể kết hợp

Một ứng dụng có thể:

- Dùng role `editor` cho quyền chung.
- Dùng ACL để chia sẻ tài liệu cụ thể.
- Dùng attribute tenant, trạng thái khóa, độ nhạy và thời gian để hạn chế thêm.

Các mô hình không nhất thiết loại trừ nhau. Điều quan trọng là có **quy tắc tổng hợp** rõ khi nhiều nguồn quyền cùng áp dụng.

## 18. RBAC: quyền theo vai trò

**Role-Based Access Control (RBAC)** gán permission cho role và role cho user/principal. Thay vì cấp trực tiếp từng quyền lẻ cho hàng nghìn người, hệ thống quản lý nhóm quyền có tên và ý nghĩa.

```mermaid
flowchart LR
    U1["User Lan"] --> R1["Role: viewer"]
    U2["User Minh"] --> R2["Role: editor"]
    R1 --> P1["reports.read"]
    R2 --> P1
    R2 --> P2["reports.update"]
    R2 --> P3["reports.create"]
```

### Mô hình quan hệ

Gọi:

- `U` là tập user.
- `R` là tập role.
- `P` là tập permission.
- `UA\subseteq U\times R` là quan hệ user–role.
- `PA\subseteq R\times P` là quan hệ role–permission.

Quyền hiệu lực của user `u` có thể được tính:

\[
\operatorname{Perm}(u)
=\{p\in P:\exists r\in R,\ (u,r)\in UA\land(r,p)\in PA\}.
\]

Đây là mô hình RBAC đơn giản, chưa tính session activation, role hierarchy hay ràng buộc xung đột nhiệm vụ.

### Vì sao RBAC dễ quản lý?

Khi người dùng chuyển từ role viewer sang editor, quản trị viên thay **gán role**, không phải duyệt và sửa từng permission lẻ trên mọi API.

### Role explosion

Nếu mỗi nhóm, tenant, dự án, trạng thái và vùng dữ liệu đều được biểu diễn thành một role riêng, số role có thể tăng rất nhanh:

```text
editor-tenant-A-project-1
editor-tenant-A-project-2
editor-tenant-B-project-1
...
```

Khi đó nên cân nhắc **role cho chức năng** và **attribute/relationship cho phạm vi**, thay vì tạo role cho mọi tổ hợp.

### Role hierarchy và separation of duties

Một hệ có thể cho role quản lý kế thừa quyền của role nhân viên, nhưng kế thừa phải được định nghĩa theo policy và tránh vô tình tạo quyền mạnh.

**Separation of Duties (SoD)** tách những trách nhiệm nhạy cảm, ví dụ người tạo yêu cầu chi tiền không thể tự duyệt yêu cầu đó. Hai người cùng có role `finance` không đủ nếu hệ thống không kiểm tra **người tạo khác người duyệt** ở chính giao dịch.

## 19. ABAC: thuộc tính của chủ thể, tài nguyên và ngữ cảnh

**Attribute-Based Access Control (ABAC)** quyết định quyền từ những thuộc tính đáng tin của subject, resource, action và environment.

Ví dụ chính sách:

> “Cho phép đọc tài liệu khi user thuộc cùng tenant, có chức năng đọc tài liệu, mức phân loại của tài liệu không vượt quyền được cấp, và tài liệu không ở trạng thái pháp lý hạn chế.”

Một mô hình khái niệm:

\[
\operatorname{Allow}(u,\mathrm{read},d,c)=
\mathrm{Authenticated}(u)
\land\mathrm{SameTenant}(u,d)
\land\mathrm{HasReadPermission}(u,d)
\land\mathrm{ClearanceOK}(u,d)
\land\mathrm{ContextOK}(c).
\]

### Ví dụ policy

```python
def may_view_document(principal, document, context) -> bool:
    if not principal["authenticated"]:
        return False
    if principal["tenant_id"] != document["tenant_id"]:
        return False
    if "documents.read" not in principal["permissions"]:
        return False
    if document["classification"] > principal["clearance"]:
        return False
    if document["locked"] and not context["legal_exception_approved"]:
        return False
    return True
```

**Quan trọng:** đây là pseudo-implementation minh họa. Các thuộc tính `principal` và `document` phải lấy từ **nguồn đáng tin**, không lấy `tenant_id` hay `permissions` do caller tự gửi trong body/query. Cần thêm validation về loại và giá trị, xử lý lỗi/thiếu field, policy precedence và audit trước khi triển khai thật.

### Lợi ích và chi phí

ABAC cho phép diễn tả quyền theo ngữ cảnh linh hoạt hơn RBAC đơn giản, nhưng:

- Policy có thể khó đọc và khó kiểm thử hơn.
- Attribute có thể stale, bị thay trong thời gian xử lý.
- Nguồn thuộc tính có thể không đáng tin.
- Caching policy decision có thể tạo cửa sổ giữ quyền cũ.

Vì vậy không chỉ hỏi “chính sách đúng không”, mà còn hỏi **dữ liệu đầu vào của chính sách đến từ đâu và mới tới mức nào**.

## 20. ReBAC: phân quyền theo quan hệ

**Relationship-Based Access Control (ReBAC)** biểu diễn quyền bằng **quan hệ giữa các chủ thể và tài nguyên**, rất phù hợp với hệ thống nhiều tổ chức, nhóm, dự án và tài liệu.

Ví dụ đồ thị:

```mermaid
flowchart LR
    U["User Lan"] -- "member" --> T["Team Kế toán"]
    T -- "editor" --> P["Project Báo cáo"]
    P -- "contains" --> D["Document DOC-12"]
```

Một policy có thể cho phép Lan cập nhật DOC-12 nếu Lan là thành viên Team Kế toán và team có quan hệ editor với project chứa tài liệu.

### Đồ thị quan hệ không tự cho phép mọi đường

Nếu `Lan→Team→Project→Document` tồn tại, vẫn cần xác định **loại cạnh nào** có ý nghĩa cấp quyền và phép hợp thành nào được phép. Quan hệ `follows` hoặc `viewed` không nên vô tình bị coi là quan hệ `editor`.

### Bài toán thay đổi quan hệ

Khi Lan rời Team Kế toán, hệ thống phải cập nhật quyền hiệu lực. Nếu các service cache danh sách membership trong 10 phút, Lan có thể tiếp tục được cho phép trong khoảng ấy theo thiết kế; mức chấp nhận được tùy độ nhạy.

### Kết hợp RBAC, ABAC, ReBAC

Ví dụ:

```text
Allow document.update nếu:
    user có chức năng editor chung (RBAC)
    AND user có quan hệ editor tới project chứa document (ReBAC)
    AND document.tenant_id == user.active_tenant_id (ABAC)
    AND document.status != "archived" (ABAC)
```

Đây là một mô hình tổ hợp. Nếu thiết kế thay `AND` thành `OR` sai chỗ, quyền có thể mở rộng vượt ý định. **Policy composition** là phần phải được đặc tả và kiểm thử rõ.

## 21. PEP, PDP và nơi thực thi chính sách

Trong thiết kế kiểm soát truy cập, hai vai trò khái niệm thường được phân biệt:

- **Policy Enforcement Point (PEP):** điểm nhận request và **thực thi** quyết định, cho phép hay từ chối thao tác.
- **Policy Decision Point (PDP):** thành phần **đánh giá** chính sách để đưa ra quyết định.

Có thể còn có **Policy Information Point (PIP)** cung cấp thuộc tính và **Policy Administration Point (PAP)** quản lý chính sách theo kiến trúc.

```mermaid
flowchart LR
    C["Caller"] --> PEP["PEP: API/DB boundary"]
    PEP --> PDP["PDP: evaluate policy"]
    PDP --> PIP["Nguồn thuộc tính đáng tin"]
    PIP --> PDP
    PDP -- "Allow / Deny + obligations" --> PEP
    PEP --> DB[("Dữ liệu nếu Allow")]
    PEP --> AUD["Audit event"]
```

### PDP có thể nằm cùng process hoặc ở dịch vụ riêng

Không phải mọi ứng dụng cần một authorization server độc lập. Với hệ thống nhỏ, một hàm policy được dùng nhất quán trong service có thể dễ kiểm soát hơn. Khi số service/policy tăng, tách một policy engine có thể giúp thống nhất nhưng đồng thời thêm **network latency, availability và caching**.

### Không thực hiện side effect trước khi kiểm tra

Sai về thứ tự:

```text
UPDATE balance
IF authorized(user):
    return success
ELSE:
    return 403
```

Khi kiểm tra quyền sau thay đổi, việc trả 403 không “hoàn tác” được side effect đã commit. PEP phải ngăn thao tác trái phép **trước/đồng thời với điểm ghi có hiệu lực** theo transaction đúng.

### Không dùng “fail open” vô tình

Nếu PDP timeout, code như:

```python
try:
    allowed = policy_check()
except Exception:
    allowed = True  # Sai cho tài nguyên cần bảo vệ.
```

có thể biến sự cố authorization thành **bỏ qua phân quyền**. Default deny là nguyên tắc phù hợp cho các thao tác nhạy cảm; với hệ thống cần availability cao, thiết kế policy cache và điều kiện sử dụng khi mất kết nối phải được **định nghĩa tường minh**.

### Không nhầm policy decision với policy enforcement

Một PDP trả `allow` không bảo đảm backend sẽ tuân theo nếu developer bỏ qua kết quả ở một endpoint. Cần kiểm thử **mỗi entry point**: HTTP, background job, GraphQL resolver, batch export, WebSocket, CLI nội bộ và thao tác DB.

## 22. IDOR/BOLA: truy cập sai đối tượng khi chỉ kiểm tra đã đăng nhập

**Insecure Direct Object Reference (IDOR)** và **Broken Object Level Authorization (BOLA)** chỉ nhóm lỗi mà user có thể dùng một định danh đối tượng để truy cập tài nguyên **không thuộc quyền của mình**. Đây là một trong những lỗi API nguy hiểm nhất vì API trông rất hợp lệ.

### Ví dụ

API:

```http
GET /api/invoices/INV-0027
Authorization: Bearer <token-user-A>
```

Server kiểm tra token hợp lệ rồi:

```sql
SELECT *
FROM invoices
WHERE invoice_id = :invoice_id;
```

Nếu không kiểm tra tenant/owner/policy, user A có thể đọc hóa đơn của user B chỉ bằng cách chỉ ra `invoice_id` khác. Vấn đề **không phải** ID quá dễ đoán; ngay cả UUID ngẫu nhiên cũng không thay quyền truy cập.

### Query ràng buộc phạm vi

Một ví dụ đơn giản hơn:

```sql
SELECT invoice_id, amount_minor, status
FROM invoices
WHERE invoice_id = :invoice_id
  AND tenant_id = :authenticated_tenant_id;
```

Trong đó `:authenticated_tenant_id` phải lấy từ ngữ cảnh đã được xác thực/ủy quyền tại server, **không tin tham số tenant_id do client tự chọn**. Nếu tài nguyên còn có chính sách owner, chia sẻ, trạng thái pháp lý, query cần phối hợp kiểm tra phù hợp; **same tenant** không tự cấp mọi quyền.

### Read, update, delete đều cần kiểm tra

Không chỉ endpoint GET. Một user có thể bị từ chối đọc nhưng vẫn gửi:

```http
PATCH /api/invoices/INV-0027
DELETE /api/invoices/INV-0027
```

Mỗi thao tác có permission riêng. Việc frontend không hiển thị nút không thay server-side authorization.

### Kết quả 403 và 404

Khi tài nguyên tồn tại nhưng user không có quyền, có hệ thống trả **403 Forbidden**, có hệ thống dùng **404 Not Found** để không xác nhận sự tồn tại của tài nguyên. Lựa chọn phải nhất quán với threat model và hợp đồng API; đừng làm lộ sự tồn tại qua chênh lệch thông báo, thời gian và các endpoint khác.

### Không nhầm phân trang với bảo mật

API list trả 20 hóa đơn/trang nhưng nếu query danh sách **không lọc tenant**, nó đã lộ dữ liệu dù endpoint detail được bảo vệ. Authorization phải kiểm soát **mọi tập kết quả**, bao gồm search, export, aggregation và count.

## 23. Multi-tenancy: cùng hệ thống, khác ranh giới dữ liệu

Một ứng dụng SaaS có thể phục vụ nhiều tổ chức trong cùng cơ sở dữ liệu hoặc hạ tầng. Mỗi tổ chức là một **tenant** theo mô hình ứng dụng. User có thể thuộc **một hoặc nhiều tenant**, với vai trò khác nhau ở từng tenant.

### Ba lớp cần khớp nhau

1. **Subject membership:** user hiện đang được cấp quyền trong tenant nào?
2. **Resource ownership:** đối tượng thuộc tenant nào?
3. **Action policy:** trong tenant đó, user có vai trò/quan hệ/thao tác tương ứng không?

Ví dụ:

```text
user:42
  tenant:A -> role:admin
  tenant:B -> role:viewer

document:777
  tenant:B
  classification:internal
```

User có role admin ở tenant A **không mặc định** có quyền admin với document 777 ở tenant B.

### Chọn active tenant

Một giao diện có thể cho user chọn tenant đang làm việc. Giá trị `active_tenant_id` cần được kiểm tra với **membership đáng tin và resource target**. Không được lấy `X-Tenant-Id` do client gửi rồi coi đó là quyền admin tương ứng.

### Scoping trong database

Một pattern hữu ích:

```sql
UPDATE documents
SET title = :new_title
WHERE id = :document_id
  AND tenant_id = :trusted_tenant_id
  AND owner_user_id = :authenticated_user_id;
```

Đây là **một ví dụ policy owner-only**, không bao quát sharing/role/ABAC. Server cần kiểm tra affected rows, xử lý transaction và bảo vệ dữ liệu ngược chiều. Ở hệ lớn, có thể dùng **Row-Level Security (RLS)** làm defense in depth, nhưng phải cấu hình DB role, session context và connection pooling cẩn thận.

### Không để tenant “rơi khỏi” pipeline

Rò rỉ dữ liệu còn có thể xuất hiện ở:

- Cache key chỉ dùng `document_id` mà thiếu tenant.
- Search index không lọc tenant.
- Object storage path hoặc pre-signed URL được cấp quá rộng.
- Background export chạy service account nhưng không giới hạn scope.
- Queue event thiếu tenant, consumer dùng context mặc định.
- Metrics hoặc report tổng hợp không áp row filter.

**Ranh giới tenant phải theo dữ liệu qua mọi đường truy cập**, không chỉ màn hình chính.

## 24. Least privilege, deny-by-default và phân tách nhiệm vụ

**Nguyên tắc đặc quyền tối thiểu (least privilege)** yêu cầu mỗi principal chỉ có những quyền **cần thiết** để hoàn thành nhiệm vụ trong **phạm vi, thời gian và điều kiện** đã được xác định.

### Ví dụ tài khoản dịch vụ

Thay vì:

```text
service:reporting
role:database-superuser
```

có thể cấp:

```text
service:reporting
permission:SELECT đối với reporting_view thuộc tenant/phạm vi đã định
permission:ghi vào khu vực output riêng
no permission:DELETE bảng giao dịch, ALTER schema, đọc secret
```

Nếu service bị khai thác, phạm vi tác động được giảm theo quyền thực cấp. Least privilege không làm bug biến mất nhưng **giảm blast radius**.

### Theo thời gian

Một người cần quyền admin để sửa một sự cố có thể được cấp **quyền tạm thời** qua quy trình phê duyệt và hết hạn. Cần audit ai yêu cầu, ai duyệt, từ lúc nào, thu hồi lúc nào.

### Phân tách nhiệm vụ

Trong thanh toán:

- Người tạo yêu cầu chuyển tiền không được duyệt chính yêu cầu đó.
- Người có quyền cập nhật số tài khoản nhận không mặc định có quyền phê duyệt chuyển tiền.
- Người quản trị hệ thống không nhất thiết được đọc dữ liệu khách hàng nguyên bản.

SoD phải được kiểm tra ở **giao dịch**, không chỉ trong danh sách role. Một người có hai role do nhiều nguồn cấp có thể vô tình phá chính sách nếu không có ràng buộc.

### Break-glass access

Tình huống khẩn cấp có thể cần đường truy cập nâng quyền được giám sát. Đường này phải có **trường hợp kích hoạt, phê duyệt hoặc kiểm soát thay thế, thời hạn, ghi nhận đầy đủ và rà soát sau sự kiện**, tránh tạo một “mật khẩu admin vĩnh viễn dùng chung” không thể truy trách nhiệm.

## 25. Phân quyền từ OS và database tới business logic

Các cơ chế bảo vệ hoạt động ở nhiều tầng:

| Tầng | Principal thường được thấy | Kiểm soát ví dụ |
| --- | --- | --- |
| OS/filesystem | UID/GID, token process, ACL | Process có được mở tệp hoặc socket không? |
| Network | IP/port/identity kết nối theo policy | Kết nối tới DB port có được phép không? |
| Transport/TLS | Endpoint/chứng chỉ theo giao thức | Channel có xác thực và bảo mật không? |
| Database | DB user/role, RLS/session context | Query có được đọc bảng/hàng nhất định không? |
| Application | End user/tenant/role/relationship | User có được xem invoice này không? |
| Domain transaction | Người tạo/duyệt/trạng thái nghiệp vụ | Có được xác nhận thanh toán này không? |

### Lớp dưới không tự thay lớp trên

Một DB user `app_rw` có quyền `SELECT` mọi hóa đơn để phục vụ ứng dụng. Nếu API không kiểm tra caller, **DB permission vẫn cho ứng dụng lấy hóa đơn của người khác**. Ngược lại, dù API kiểm tra đúng, một DB credential bị lộ với quyền quá rộng vẫn có thể gây thiệt hại.

### Defense in depth

Hạn chế đường truy cập theo mạng, DB role, bảng/view, RLS và application policy giúp tạo nhiều lớp bảo vệ. Nhưng tránh thiết kế hai lớp cùng tin **một thuộc tính do client tự cung cấp**: khi nguồn danh tính bị giả mạo, cả hai có thể cùng thất bại.

### Quyền object storage

Một API trả pre-signed URL để tải tài liệu cần kiểm tra quyền **trước khi cấp URL** và giới hạn method, path/key, thời hạn theo cơ chế storage. URL đã cấp có thể là một capability tạm thời; thu hồi quyền ứng dụng **không chắc lập tức thu hồi URL** đã phát nếu storage không hỗ trợ cơ chế tương ứng.

### Truy cập từ job nền

Worker chạy không có user login tương tác vẫn cần xác thực service và biết **phạm vi công việc**: tenant, object ID, action, delegated authority. Không để worker tự coi `queue message từ hệ thống nội bộ` là đáng tin vô điều kiện nếu producer hoặc broker boundary có thể bị lạm dụng.

## 26. TOCTOU, quyền thay đổi và những quyết định bị lỗi thời

**Time Of Check To Time Of Use (TOCTOU)** là tình huống điều kiện được kiểm tra ở một thời điểm nhưng thay đổi trước lúc hành động có hiệu lực.

Giả sử service:

1. Đọc thấy user 42 còn quyền `orders.refund`.
2. Trả về chương trình xử lý để tính toán 3 giây.
3. Trong khoảng đó, admin thu hồi quyền user 42.
4. Service tiếp tục hoàn tiền dựa trên **kết quả check cũ**.

Mức độ đúng/sai phụ thuộc hợp đồng: có hệ thống cho phép request **đã được chấp thuận lúc bắt đầu** hoàn tất; hệ khác yêu cầu quyền còn hiệu lực **ngay lúc commit**. Phải định nghĩa rõ.

### Check cùng transaction hoặc boundary phù hợp

Với những thao tác cần ràng buộc quyền và trạng thái đối tượng tại thời điểm commit, nên phối hợp:

- Transaction và isolation của database.
- Predicate/update có điều kiện.
- Lock/version check khi cần.
- Policy trên DB hoặc authorization được thực thi gần nguồn dữ liệu.

Ví dụ một tài liệu không được xóa nếu đang bị giữ vì pháp lý:

```sql
DELETE FROM documents
WHERE id = :document_id
  AND tenant_id = :trusted_tenant_id
  AND legal_hold = FALSE;
```

Lệnh này chỉ minh họa ràng buộc **trạng thái đối tượng** tại thời điểm thực hiện; điều kiện principal/permission vẫn phải được bảo vệ theo chính sách thích hợp, không nghĩ rằng query đã giải quyết mọi authorization.

### Policy cache và stale permissions

Nếu authorization service cache quyết định `allow` trong 5 phút:

- Tăng hiệu năng, giảm network calls.
- Nhưng người bị thu hồi role có thể vẫn được chấp nhận nếu backend dùng kết quả cũ.

Các lựa chọn: TTL ngắn, cache version/policy revision, invalidation event, check lại quyền nhạy cảm, hoặc tra trung tâm với bảo đảm latency/availability rõ. **Không có cấu hình cache tối ưu chung**, mà là đánh đổi giữa hiệu năng và thời gian hiệu lực của thu hồi.

### Audit sự kiện thu hồi

Khi role bị thay đổi, cần lưu **ai thay**, **tài khoản đích**, **role cũ/mới** theo chính sách, **lý do/ticket** khi cần và thời điểm có hiệu lực. Đồng thời, định nghĩa session/token hiện hữu xử lý ra sao.

## 27. Authorization trong code: tránh phân tán chính sách

Một lỗi phổ biến là mỗi endpoint tự viết điều kiện quyền khác nhau:

```python
# Endpoint A:
if current_user.is_admin or order.owner_id == current_user.id:
    ...

# Endpoint B:
if current_user.is_admin:
    ...

# Endpoint C:
if current_user:
    ...  # Lỗi: chỉ check có login.
```

Khi nghiệp vụ thay đổi, người lập trình có thể sửa endpoint A mà quên B/C. Giải pháp là **đặc tả policy có tên, sử dụng nhất quán**, kèm test ở các đường truy cập.

### Một interface policy khái niệm

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Principal:
    user_id: str
    tenant_id: str
    permissions: frozenset[str]
    active: bool


@dataclass(frozen=True)
class Order:
    id: str
    tenant_id: str
    owner_id: str
    status: str


def can_read_order(principal: Principal, order: Order) -> bool:
    if not principal.active:
        return False
    if principal.tenant_id != order.tenant_id:
        return False
    if order.owner_id == principal.user_id:
        return "orders.read_own" in principal.permissions
    return "orders.read_any_in_tenant" in principal.permissions


def can_cancel_order(principal: Principal, order: Order) -> bool:
    return (
        principal.active
        and principal.tenant_id == order.tenant_id
        and order.owner_id == principal.user_id
        and "orders.cancel_own" in principal.permissions
        and order.status == "PENDING"
    )
```

### Giới hạn của hàm thuần

Các dataclass được khởi tạo từ **nguồn dữ liệu đã xác thực/đáng tin**, không phải từ request JSON tự do. Chức năng policy chỉ ra quyết định trên snapshot thuộc tính đầu vào; khi thuộc tính thay đổi trước thao tác ghi, cần transaction/đồng bộ để bảo vệ điều kiện tại lúc commit.

### Test both allow and deny

```python
lan = Principal("u42", "tenant-A",
                frozenset({"orders.read_own", "orders.cancel_own"}), True)
own = Order("OD-1", "tenant-A", "u42", "PENDING")
other = Order("OD-2", "tenant-A", "u99", "PENDING")
foreign = Order("OD-3", "tenant-B", "u42", "PENDING")

assert can_read_order(lan, own)
assert not can_read_order(lan, other)
assert not can_read_order(lan, foreign)
assert can_cancel_order(lan, own)
assert not can_cancel_order(lan, other)
```

Test trên **không thay integration test** kiểm tra handler HTTP, middleware, database query, job và cache đều gọi đúng policy.

### Từ unit test tới property test

Một vài bất biến hữu ích:

- Nếu principal bị vô hiệu hóa thì **mọi quyền nhạy cảm phải bị từ chối**.
- Không có đường truy cập nào dùng tenant A để đọc dữ liệu tenant B ngoài policy được phép rõ.
- Một người chỉ có `read` không tự có `delete`.
- Permission chưa được định nghĩa thì mặc định deny.
- Nếu resource bị legal hold, không ai được bypass ngoài cơ chế ngoại lệ đã phê duyệt.

Property-based testing có thể sinh nhiều tổ hợp user/role/tenant/status để tìm lỗi logic ngoài những ví dụ thủ công.

## 28. Audit log: tại sao “log mọi request” vẫn chưa đủ?

**Audit log** ghi bằng chứng có cấu trúc về **những sự kiện liên quan tới truy cập và thay đổi quan trọng**. Nó giúp trả lời những câu hỏi như:

- Ai đã đăng nhập hoặc bị từ chối?
- Ai xuất một bộ dữ liệu nhạy cảm?
- Ai cấp quyền admin cho ai, khi nào?
- Một hành động được cho phép hay bị chặn vì policy nào?
- Khi xảy ra sự cố, có thể nối các bước của request qua nhiều dịch vụ không?

Một access log chỉ ghi:

```text
2026-11-29T10:00:01Z GET /api/orders/OD-17 200
```

có thể **thiếu** user ID, tenant, decision, lý do/role, trace ID và các sự kiện nội bộ dẫn tới thay đổi dữ liệu. Nó có ích cho vận hành nhưng chưa đủ cho mọi câu hỏi audit.

### Audit event nên có hợp đồng

Tùy use case, một sự kiện có thể gồm:

| Nhóm trường | Ví dụ | Cần chú ý |
| --- | --- | --- |
| Event ID | UUID/ID duy nhất | Hỗ trợ dedup/đối soát |
| Event type | `auth.login_success`, `access.denied` | Dùng taxonomy thống nhất |
| Actor/principal | `user:42`, `service:reporting` | Nguồn danh tính tin cậy |
| Action | `orders.export` | Cấp độ nghiệp vụ, không chỉ HTTP verb |
| Resource | `order:OD-17` | Tránh log payload nhạy cảm |
| Tenant/scope | `tenant-A` | Giới hạn truy cập log giữa tenant |
| Outcome | `allow`, `deny`, `success`, `failure` | Phân biệt quyết định và kết quả |
| Reason/policy version | `POLICY_NO_ACCESS` | Không lộ policy bí mật ra phản hồi công khai |
| Timestamp | UTC + nguồn clock | Không dùng làm bằng chứng nhân quả duy nhất |
| Correlation | trace/request/message ID | Nối event qua hệ phân tán |
| Actor context | app, device class, network zone | Giới hạn dữ liệu cá nhân |

### Quyết định Allow khác hành động Success

Nếu policy cho phép xóa file nhưng filesystem báo lỗi I/O, ta có:

```text
authorization_decision = ALLOW
operation_outcome = FAILED
```

Hai điều này khác nhau. Một event chỉ ghi `allowed=true` không chứng minh thao tác đã xảy ra; event chỉ ghi `success=true` không tự chứng minh quyền đã được kiểm tra đúng.

### Không lưu quá nhiều

Ghi nguyên HTTP body, query, cookie, token, dữ liệu y tế hoặc số thẻ thanh toán có thể tạo **một kho rủi ro mới**. Audit cần nguyên tắc **data minimization** và masking/pseudonymization phù hợp với yêu cầu điều tra và pháp luật liên quan.

## 29. Thiết kế event schema: ai, làm gì, với gì, kết quả ra sao?

Một audit event có cấu trúc giúp tìm kiếm, kiểm thử và đối soát tốt hơn log text tự do.

Ví dụ (dữ liệu giả):

```json
{
  "event_id": "evt-10023",
  "event_type": "authorization.decision",
  "occurred_at": "2026-11-29T10:00:01.120Z",
  "recorded_at": "2026-11-29T10:00:01.128Z",
  "service": "orders-api",
  "actor_type": "user",
  "actor_id": "user:42",
  "tenant_id": "tenant-A",
  "action": "orders.read",
  "resource_type": "order",
  "resource_id": "OD-17",
  "decision": "deny",
  "reason_code": "RESOURCE_NOT_IN_SCOPE",
  "policy_version": "2026-11-22.3",
  "trace_id": "trace-example-77",
  "request_id": "req-example-17"
}
```

### Phân biệt hai thời điểm

- `occurred_at`: thời điểm phát sinh sự kiện theo clock của nguồn.
- `recorded_at`: thời điểm collector/store ghi nhận, có thể ở node khác.

Trong hệ phân tán, hai giá trị này có thể lệch vì network delay, queue và clock skew. Không nên giả định sự kiện có `occurred_at` nhỏ hơn luôn có quan hệ nhân quả trước sự kiện khác.

### Stable IDs và privacy

`actor_id` nên là định danh ổn định trong phạm vi cần audit, nhưng người đọc log không mặc định được xem đầy đủ hồ sơ cá nhân. Nếu yêu cầu privacy cao, có thể dùng mã tham chiếu/pseudonymization và chỉ giải mã/đối chiếu theo quyền kiểm soát riêng.

### Thiết kế outcome đúng

Ví dụ một thao tác đổi role:

```text
event_type = "iam.role_grant"
actor_id = "admin:7"
target_principal_id = "user:42"
role = "reports-editor"
tenant_id = "tenant-A"
operation_outcome = "success"
authorization_decision = "allow"
approval_reference = "ticket-281"
```

Đây là **sự kiện thay đổi quyền**, không phải chỉ một event `HTTP POST 200`. Với tác vụ nhiều bước, cần ghi trạng thái phù hợp như **requested, approved, applied, revoked**, tránh kết luận granted khi chưa áp thành công.

### Audit record không phải dữ liệu có thể tự tin hoàn toàn

Một event có nội dung JSON hợp lệ vẫn có thể bị phát giả nếu producer không được xác thực, thời gian bị sửa hoặc log collector không bảo vệ nguồn. Audit cần quản lý **source identity, integrity, quyền ghi và chuỗi xử lý**.

## 30. Hệ thống ghi nhận: từ ứng dụng tới nơi lưu bền

Một kiến trúc thu nhận audit có thể gồm:

```mermaid
flowchart LR
    A["API / Auth service / Database"] --> E["Structured audit events"]
    E --> Q["Collector / Message pipeline"]
    Q --> S[("Audit storage")]
    S --> D["Search / Detection"]
    S --> R["Review / Investigation"]
```

Những câu hỏi cần trả lời:

1. Event được tạo tại điểm nào: **trước hay sau** commit?
2. Nếu collector không sẵn sàng, application **chờ, dùng buffer bền, hay bỏ event**?
3. Có khả năng event **mất, đến trễ hoặc đến trùng** không?
4. Ai được **ghi, đọc, xóa, sửa cấu hình retention**?
5. Lỗi audit có ảnh hưởng tới thao tác nghiệp vụ hay không, theo chính sách nào?

### Ghi event trước commit có thể gây sai

Nếu service ghi log `payment.completed` rồi transaction DB rollback, audit có thể báo một khoản thanh toán hoàn tất **không tồn tại**. Vì vậy cần phân biệt `payment.attempted`, `payment.authorized`, `payment.committed` và đảm bảo event gắn đúng **điểm có hiệu lực**.

### Transactional outbox

Một cách thường dùng: ghi **business change** và **outbox event** trong cùng transaction của một DB, sau đó một process phát event sang message pipeline. Điều đó giảm nguy cơ “DB commit thành công nhưng không có record event để phát”. Tuy nhiên publisher/consumer còn có thể retry và tạo sự kiện **trùng**, nên cần dedup và định nghĩa delivery semantics.

### Khi audit là yêu cầu bắt buộc

Với một số thao tác quan trọng, tổ chức có thể quy định **không thực hiện nếu không thể ghi audit theo mức bền vững bắt buộc**. Hệ khác cho phép xử lý tiếp với buffer cục bộ và cảnh báo khẩn cấp. Không có policy “fail open/fail closed” duy nhất phù hợp mọi loại sự kiện; phải phân loại theo tác động và yêu cầu lưu dấu vết.

### Audit store không phải cùng quyền với ứng dụng

Nếu process ứng dụng có thể **xóa hoặc sửa vô hạn** audit records của chính nó, việc điều tra sau khi process bị chiếm có thể không đáng tin. Nên tách quyền/role và thiết kế storage theo nguyên tắc **append/restrict deletion**, cùng retention và quy trình khôi phục.

## 31. Bảo vệ quyền riêng tư trong log và thiết kế retention

Audit log thường chứa nhiều thông tin liên kết một người với hành động, tài nguyên và thời điểm. Dù mục tiêu là an toàn, tập log ấy vẫn là một **nguồn dữ liệu nhạy cảm**.

### Data minimization

Hỏi **trường nào thực sự cần**:

- Cần ID đơn hàng để xác định sự kiện, hay phải ghi cả địa chỉ giao hàng?
- Cần principal ID để điều tra, hay phải đưa tên đầy đủ và email vào mọi log?
- Cần kết quả authorization, hay cần copy toàn bộ token?
- Cần vị trí địa lý chính xác, hay chỉ cần dấu hiệu vùng/network zone có rủi ro?

Thông thường, **không ghi credential, token, cookie, mật khẩu, OTP, mã khôi phục, dữ liệu thanh toán đầy đủ hoặc nội dung riêng tư** trừ khi có yêu cầu đặc biệt được kiểm soát chặt và cơ sở xử lý phù hợp.

### Redaction tại nguồn

Một logging middleware không nên mặc định in toàn bộ header/request body của endpoint đăng nhập:

```text
BAD:
POST /login body={"email":"...","password":"my-secret"}
Authorization: Bearer abc...

BETTER:
event=auth.login_failed
principal_ref=account:42
request_id=req-17
reason_code=INVALID_CREDENTIAL
credential_fields=OMITTED
```

Đừng chỉ che vài ký tự trong giao diện xem log, vì bytes gốc có thể **đã được lưu vào aggregator hoặc backup**.

### Retention và quyền truy cập

Một chính sách cần xác định:

- **Mục đích** ghi và đọc.
- **Thời gian lưu** theo quy định nghiệp vụ/pháp luật áp dụng.
- Những vai trò được phép xem/điều tra/xuất log.
- Chính sách mã hóa, quản lý khóa và truy xuất.
- Cách xử lý yêu cầu xóa dữ liệu theo nghĩa vụ pháp lý và kỹ thuật liên quan.
- Trường hợp **legal hold** và kiểm soát đặc biệt.

Không nên tuyên bố một thời gian lưu mặc định là luôn đúng cho mọi quốc gia/ngành. Retention phải dựa vào **yêu cầu áp dụng cụ thể**.

### Giới hạn tìm kiếm và export

Người có quyền xem audit log của tenant A không mặc định được xuất log tenant B. Việc **tìm kiếm/xuất chính audit log** cũng có thể cần audit: ai truy cập dữ liệu giám sát, từ đâu và để làm gì.

## 32. Integrity và tamper-evident logging

Khi sự cố xảy ra, một trong những câu hỏi quan trọng là: **log có bị xóa hoặc sửa không?**

### Log integrity

Một số biện pháp:

- Quyền ghi chỉ cấp cho thành phần cần thiết.
- Quyền xóa/đổi retention được tách khỏi application writer.
- Ghi tới hệ thống lưu trữ tập trung, phân vùng và backup phù hợp.
- Giám sát những khoảng trống bất thường trong luồng event.
- Có thể sử dụng cơ chế **append-only/WORM** theo khả năng thiết bị và chính sách.
- Kiểm chứng integrity, xác thực nguồn và đối soát giữa các điểm ghi độc lập.

### Hash chain khái niệm

Một chuỗi có thể tính:

\[
h_i = H(h_{i-1}\Vert \mathrm{canonical}(event_i)).
\]

Ở đó `H` là hàm hash phù hợp và `canonical(event_i)` là biểu diễn byte được định nghĩa ổn định, `\Vert` là phép nối bytes. Nếu thay một event ở giữa mà vẫn giữ hash chain và **đầu mối tin cậy độc lập**, việc sửa có thể bị phát hiện.

### Hash chain có giới hạn

Nếu attacker có quyền sửa **mọi event, mọi hash và cả checkpoint cuối** lưu cùng nơi, họ có thể tính lại chuỗi. Vì vậy hash chain đơn lẻ **không tự bảo đảm log bất biến**.

Muốn chứng cứ chống sửa mạnh hơn, cần cân nhắc:

- Chốt hash/checkpoint tới hệ thống/miền tin cậy độc lập.
- Chữ ký/MAC với khóa được quản lý tách biệt.
- Quy tắc số thứ tự, phát hiện đoạn log bị cắt hoặc mất.
- Đồng bộ và kiểm tra định kỳ, bảo vệ thời điểm/nguồn ghi.

### Chữ ký khác bí mật

Chữ ký có thể xác minh integrity/origin theo thuật toán và quản lý khóa phù hợp, nhưng không mã hóa nội dung. Một log có chữ ký vẫn có thể làm lộ thông tin nếu quá nhiều người được đọc plaintext.

### Audit không thay sao lưu

Log có thể cho biết ai xóa tài liệu, nhưng để **khôi phục tài liệu** cần backup/version history hoặc cơ chế lưu dữ liệu nguồn thích hợp. Ngược lại, backup tồn tại không tự ghi lại ai gây sự cố.

## 33. Đồng hồ phân tán, trace ID và giới hạn của việc sắp log

Trong hệ nhiều server, log các node có timestamp riêng. Nếu clock A nhanh hơn clock B, khi sort event theo `occurred_at` ta có thể thấy:

```text
10:00:00.015Z  B receives request
10:00:00.025Z  A sends request
```

Điều đó không chứng minh B nhận trước khi A gửi. Cần phân biệt **timestamp vật lý** với quan hệ **send-before-receive**, cùng sai lệch clock, queue và thời điểm ghi log.

### Một chuỗi sự kiện có thể gắn ID

```text
trace_id: tr-202
request_id: req-88

A: authn.verified (principal=user:42)
A: authz.allow (orders.read, OD-17)
A: downstream.request (to invoice service)
B: downstream.received (request=req-88)
B: invoice.read.succeeded
A: http.response.sent
```

Trật tự nhân quả giữa các bước có thể suy từ **RPC linkage, request/message ID và local program order**, ngay khi timestamp lệch. Trace giúp nối các span, nhưng **trace ID không thay chứng cứ đã commit** và không tự cung cấp exactly-once.

### Ghi nhiều loại thời điểm

Một audit event có thể có `occurred_at` từ service và `ingested_at` từ log collector. Cần biết giá trị nào để:

- Điều tra thời điểm người dùng thực hiện thao tác.
- Đo độ trễ đưa log tới nơi lưu.
- Phát hiện sự kiện đến muộn.
- Sắp event theo thứ tự business version/commit log khi cần.

Không dùng `ingested_at` làm “thời gian chính xác nhất” cho sự kiện gốc nếu message có thể đến trễ; cũng không dùng `occurred_at` làm total commit order nếu clock không có bảo đảm tương ứng.

### Quy tắc kiểm chứng

Khi audit một thay đổi nhạy cảm, nên kết hợp:

1. Event application ở điểm policy.
2. Transaction/DB audit hoặc version/commit metadata khi thích hợp.
3. Idempotency/correlation IDs.
4. Event log của token/role changes.
5. Thông tin về clock synchronization, độ trễ và tình trạng mất log.

**Một dòng log đơn lẻ hiếm khi đủ** để kết luận toàn bộ chuỗi sự kiện phân tán.

## 34. Phát hiện bất thường và phản ứng từ audit

Audit chỉ có giá trị vận hành khi những sự kiện quan trọng được **phân tích** và có quy trình phản ứng phù hợp.

### Một số tín hiệu đáng theo dõi

| Tín hiệu | Khả năng cần điều tra | Không nên kết luận vội |
| --- | --- | --- |
| Login failures tăng vọt | Credential stuffing, lỗi cấu hình client | Mọi thất bại đều là tấn công |
| MFA reset hàng loạt | Compromise, lỗi quy trình, đợt hỗ trợ | Mọi reset đều bất hợp pháp |
| Cấp role admin ngoài giờ thông thường | Privilege escalation hoặc công việc khẩn cấp | Chỉ dựa vào giờ là đủ kết án |
| Export dữ liệu tăng bất thường | Exfiltration, batch job mới | Mọi export đều là lộ dữ liệu |
| Policy denies hàng loạt cho một API | Client bug, scanning, rollout lỗi | Luôn do hacker |
| Thiếu log đột ngột | Collector lỗi, service down, bypass | Không có sự kiện nào xảy ra |
| Token sử dụng từ ngữ cảnh khác lạ | Token leak, thay thiết bị, NAT/VPN | IP khác là bằng chứng chắc chắn |

### Alert cần ngữ cảnh

Một rule “5 login failures trong 10 phút” có thể gây báo động giả cho người dùng nhập sai và bị lợi dụng làm khóa account. Cần phối hợp **tần suất, phạm vi, hành vi trước/sau, loại tài khoản và mức độ rủi ro**.

### Sự kiện nào thường cần ưu tiên?

- Thay đổi role/permission của account có đặc quyền.
- Thay đổi cấu hình IdP, MFA, SSO, signing keys.
- Tắt audit hoặc thay retention/collector.
- Truy cập dữ liệu nhạy cảm ngoài phạm vi thường lệ.
- Thất bại authorization số lượng lớn hoặc thử nhiều resource IDs.
- Các lần xác thực từ thiết bị/ngữ cảnh đáng ngờ theo policy.

### Incident response

Một quy trình điều tra thường gồm **phát hiện → xác minh → khoanh vùng → khắc phục → phục hồi → rút kinh nghiệm**. Audit event là nguồn chứng cứ, không phải cơ chế tự động ngăn sự cố. Việc thu hồi token, khóa account hoặc chặn IP cần cân nhắc tác động phụ, tránh gây sự cố lớn hơn do phản ứng tự động thiếu điều kiện.

## 35. Case study 1: API hóa đơn và lỗi IDOR giữa hai tenant

Giả sử SaaS có tenant A, B. User `u42` thuộc tenant A và được xem hóa đơn của A.

### Phiên bản API lỗi

```python
# Mã giả: KHÔNG dùng như API production.
def get_invoice_bad(request, invoice_id):
    if not request.user.is_authenticated:
        return {"error": "login required"}, 401
    invoice = db.get_invoice(invoice_id)
    return invoice.to_dict(), 200
```

Lỗi là server chỉ biết request đã xác thực, không kiểm tra **invoice thuộc tenant nào** và user có quyền với invoice cụ thể.

### Phiên bản kiểm soát hơn

```python
def get_invoice_conceptual(principal, invoice_id):
    if principal is None or not principal.active:
        raise AuthenticationRequired()

    # Repository chỉ nhận tenant đáng tin từ auth context.
    invoice = repo.find_invoice(
        invoice_id=invoice_id,
        tenant_id=principal.active_tenant_id,
    )
    if invoice is None:
        raise NotFoundOrNotVisible()

    if not policy.can_read_invoice(principal, invoice):
        audit.record("invoices.read", invoice.id, "deny")
        raise Forbidden()

    audit.record("invoices.read", invoice.id, "allow")
    return invoice.to_public_dto()
```

Đây là mã **khái niệm** để chỉ những ranh giới, không phải Python độc lập có thể chạy (các class/repository chưa được định nghĩa). Cần thêm transaction, xử lý lỗi audit, validation/serialization, bảo vệ tải đồng thời và kiểm tra quyền **trong mọi đường truy cập khác**.

### Tại sao query phải scope ngay từ đầu?

Nếu repository tìm global invoice trước rồi log nội dung chi tiết khi deny, server có thể đã **lấy và ghi lộ dữ liệu** ngoài tenant vào log/metrics. Scoping truy vấn sớm giúp giảm cơ hội xử lý dữ liệu không liên quan, nhưng vẫn không thay authorization nghiệp vụ.

### Bộ test tối thiểu

| Test | Kỳ vọng |
| --- | --- |
| u42 đọc invoice thuộc A mà được cấp quyền | 200, DTO đúng field |
| u42 đọc invoice thuộc B | Từ chối/không lộ nội dung |
| u42 xóa invoice A khi chỉ có read | Từ chối |
| User bị vô hiệu hóa dùng session cũ | Từ chối theo policy |
| Search/export hóa đơn qua tenant | Không trả record ngoài phạm vi |
| Audit được bật | Ghi đúng actor/action/outcome mà không chứa secret |

### Cần audit cả thay đổi chính sách

Một nhân viên support có thể được cấp quyền tạm xem hóa đơn tenant A để xử lý sự cố. Cần audit **lý do cấp quyền, ai duyệt, thời gian hiệu lực, truy cập đã thực hiện và lúc thu hồi**. Chỉ có dòng `GET 200` không đủ để xem truy cập có đúng mục đích không.

## 36. Case study 2: cấp quyền quản trị có hai người phê duyệt

Một tổ chức yêu cầu mọi lần cấp quyền `billing-admin` phải do **người đề xuất khác người phê duyệt** và chỉ có hiệu lực trong một thời hạn.

### Trạng thái công việc

```mermaid
flowchart LR
    A["REQUESTED"] --> B{"Approver hợp lệ, khác requester?"}
    B -- "Không" --> R["REJECTED"]
    B -- "Có" --> C["APPROVED"]
    C --> D["APPLIED"]
    D --> E["EXPIRED / REVOKED"]
```

### Kiểm tra tách trách nhiệm

Ví dụ policy:

```text
approval.allowed nếu:
    actor đã xác thực với mức bảo đảm cần thiết
    AND actor có permission "roles.approve"
    AND actor.id != request.requester_id
    AND request.status == "REQUESTED"
    AND request.target_role thuộc phạm vi actor được duyệt
    AND approvals/policy conditions đều thỏa
```

Người có role admin chung không tự được phép bỏ qua `actor.id != requester_id` nếu SoD là bất biến bắt buộc.

### Transaction và race

Hai người cùng phê duyệt một request có thể tạo cập nhật đua. Nên dùng **state transition có điều kiện/version check hoặc transaction**, không chỉ đọc status rồi update ở một bước tách rời.

### Audit của quy trình

Mỗi chuyển trạng thái có event riêng:

- `role_grant.requested` với requester, target, role, lý do/ticket.
- `role_grant.approved` với approver và kết quả policy.
- `role_grant.applied` sau khi quyền thật sự có hiệu lực.
- `role_grant.revoked` hoặc `expired` khi quyền bị thu hồi.

Nếu việc áp quyền vào các hệ thống downstream là bất đồng bộ, `APPROVED` **không đồng nghĩa** `APPLIED`. Giữa các trạng thái cần có ID yêu cầu, retry có kiểm soát và reconciliation.

## 37. Case study 3: nghi ngờ lộ session/token

Một người dùng báo tài khoản có hoạt động bất thường. Hệ thống ghi nhận cùng principal có hai phiên hoạt động từ những ngữ cảnh khác nhau và có các yêu cầu export dữ liệu.

### Không kết luận chỉ từ IP

IP có thể thay đổi vì di động, NAT, VPN hoặc proxy. Hai IP khác nhau không phải bằng chứng chắc chắn bị chiếm account. Nhưng đây là **tín hiệu rủi ro** cần kết hợp thời điểm, thiết bị, loại thao tác và lịch sử phiên.

### Luồng kiểm tra

```mermaid
flowchart TD
    S["Phát hiện hoạt động đáng ngờ"] --> V["Xác minh sự kiện và actor"]
    V --> C["Đánh giá phạm vi token/session liên quan"]
    C --> R["Thu hồi, khóa hoặc step-up theo risk policy"]
    R --> K["Xoay credential/key khi cần"]
    K --> A["Đối soát truy cập, audit và điều tra"]
    A --> F["Khôi phục account và phòng tái diễn"]
```

### Câu hỏi quyết định

1. Credential nào có thể bị lộ: password, session ID, access token, refresh token hay khóa API?
2. Token có audience/scope/lifetime nào?
3. Resource server kiểm tra revocation theo cơ chế nào?
4. Có active session khác của người dùng cần giữ để tránh gây gián đoạn không?
5. Có nguy cơ attacker **đã tải dữ liệu** trước khi token bị thu hồi không?
6. Ai được xem audit log điều tra và làm sao bảo vệ dữ liệu nhạy cảm trong log?

### Đổi mật khẩu không tự thu hồi tất cả token

Tùy thiết kế, phiên và refresh token có thể tồn tại độc lập với verifier mật khẩu. Quy trình xử lý sự cố cần định nghĩa rõ: reset password sẽ thu hồi session nào, refresh tokens nào và credential của thiết bị nào, với thời gian hiệu lực tối đa ra sao.

### Bản ghi audit minh họa

```json
{
  "event_type": "session.revoked",
  "actor_id": "security-operator:9",
  "target_principal_id": "user:42",
  "session_ref": "session-ref-7",
  "reason_code": "SUSPECTED_COMPROMISE",
  "ticket_ref": "INC-204",
  "outcome": "success",
  "trace_id": "trace-incident-7"
}
```

Không ghi session ID bí mật thật vào log; dùng một **tham chiếu an toàn** phù hợp phục vụ đối soát. Thao tác thu hồi và ghi audit cần được bảo vệ theo phân quyền chuyên biệt.

### Bài học

Một alert không phải bằng chứng cuối cùng, nhưng **phản ứng phải có cơ sở và giới hạn**. Quan trọng nhất là có đường xác định credential nào đã được cấp, thu hồi được ở đâu, và truy vết những hành động nhạy cảm có thể đã xảy ra.

## 38. Case study 4: xuất dữ liệu hàng loạt và audit end-to-end

Một nhân viên hỗ trợ được cấp permission đọc một số hồ sơ khách hàng. Họ muốn tải một CSV gồm 100.000 bản ghi để xử lý công việc.

### Vì sao read permission chưa đủ?

**Đọc từng record** và **export hàng loạt** có mức rủi ro khác nhau:

- Khả năng lấy dữ liệu với quy mô lớn.
- Khả năng nội dung bị lưu xuống máy cá nhân.
- Khả năng file export sống lâu ngoài thời gian session.
- Rủi ro nhiều tenant/field nhạy cảm bị đưa vào cùng file.

Do đó có thể cần permission **`customers.export` riêng**, kiểm tra purpose/ticket, hạn mức, step-up authentication và phạm vi trường dữ liệu.

### Pipeline minh họa

```mermaid
flowchart TD
    U["User yêu cầu export"] --> A["Authenticate + authorize export"]
    A --> B["Ghi yêu cầu export với scope, ticket"]
    B --> Q["Queue job với principal/tenant context đáng tin"]
    Q --> W["Worker xác thực danh tính service và job scope"]
    W --> D[("DB query đã scope tenant/field")]
    D --> F["Ghi artifact bảo vệ, có thời hạn"]
    F --> E["Đánh dấu job READY và audit"]
    E --> L["Kiểm tra quyền trước cấp link tải"]
    L --> C["Client tải qua kênh bảo vệ"]
```

### Hai thời điểm cần kiểm quyền

1. **Lúc xin export:** caller có quyền yêu cầu job với phạm vi này không?
2. **Lúc tải artifact:** caller hiện tại có quyền nhận file không, job còn hiệu lực không?

Nếu quyền bị thu hồi sau khi job tạo nhưng trước khi user tải, hệ thống cần quy định có hủy/ẩn artifact hay vẫn cho phép theo phê duyệt ban đầu; quyết định phụ thuộc data classification và policy. Không được mặc định “đã tạo link thì ai có link cũng xem được mãi”.

### Audit theo mốc nghiệp vụ

| Event | Thời điểm | Metadata chính |
| --- | --- | --- |
| `export.requested` | Request được ghi nhận | actor, tenant, filter scope, ticket |
| `export.authorized` | Quyết định policy | action, policy version, outcome |
| `export.started` | Worker bắt đầu | job ID, worker identity |
| `export.completed` | Artifact sẵn sàng | row count, artifact reference, integrity metadata |
| `export.downloaded` | Có sự kiện tải theo điểm đo | user/session, artifact, thời điểm |
| `export.expired` | Artifact bị vô hiệu hóa/xóa theo policy | lifecycle và retention |

Không log toàn bộ 100.000 record vào audit, vì khi đó audit store có thể tạo **một bản sao dữ liệu nhạy cảm không được kiểm soát**.

### CSV formula injection và dữ liệu đầu ra

Nếu CSV chứa trường người dùng có thể sửa, cần bảo vệ việc trình bảng tính diễn giải text thành công thức ngoài ý muốn. Đây là vấn đề **định dạng trao đổi dữ liệu**, không giải quyết bằng xác thực user tải file.

### Kết quả “downloaded” phải được định nghĩa

Nếu server log “download completed” sau khi đã gửi bytes tới network socket, chưa chắc người dùng đã mở/đọc file; connection có thể mất giữa chừng. Audit nên dùng **tên event đúng với điểm quan sát** như `download_response_started`, `bytes_sent` hoặc một trạng thái xác nhận ứng dụng riêng nếu có cơ sở.

### Bài học

Một chức năng export an toàn yêu cầu **quyền khác biệt theo rủi ro, định danh xuyên job, truy vấn có scope, artifact có vòng đời, bảo mật nội dung và audit ở các điểm commit/quan sát thích hợp**.

## 39. Những ngộ nhận thường gặp

### “Đăng nhập thành công nghĩa là có thể xem mọi tài nguyên”

Không. Authentication chỉ cung cấp danh tính/phiên theo hợp đồng. Authorization quyết định **đúng hành động trên đúng resource trong đúng context**.

### “Username trong request là bằng chứng danh tính”

Không. Caller có thể tự gửi username, user_id hoặc email. Chỉ tin principal từ **cơ chế xác thực đáng tin**.

### “Role admin ở tenant A là admin cả tenant B”

Không. Role cần có **phạm vi tenant** và kiểm tra trên resource mục tiêu.

### “Ẩn nút Xóa trên frontend là đủ”

Không. API/server vẫn có thể bị gọi trực tiếp; phải enforce policy ở boundary đáng tin.

### “ID khó đoán thay cho object authorization”

Không. UUID ngẫu nhiên giảm một số khả năng đoán nhưng người không có quyền **vẫn không được truy cập** object nếu biết ID.

### “Có scope `orders:read` thì đọc được mọi order”

Không. Scope không tự thay owner/tenant/object-level policy.

### “TLS xác thực server thì đã phân quyền người dùng”

Không. TLS bảo vệ/xác thực kênh theo thiết kế; quyền nghiệp vụ là lớp riêng.

### “Hash SHA-256 nhanh với salt là password storage tối ưu”

Không mặc định. Password hashing cần thuật toán/parameters được thiết kế chống đoán mật khẩu, ví dụ Argon2id hoặc cơ chế phù hợp.

### “Salt phải được giấu để bảo mật”

Salt thường **không bí mật**; nó cần khác nhau/ngẫu nhiên theo bản ghi. Pepper mới là secret bổ sung nếu sử dụng.

### “MFA nào cũng chống phishing ngang nhau”

Không. TOTP/SMS có thể bị phish/replay trong cửa sổ; FIDO/WebAuthn có ràng buộc origin/RP theo protocol.

### “Có passkey thì không cần phân quyền”

Không. Passkey giúp xác thực; vẫn phải kiểm tra role, resource, tenant và action.

### “Cookie có HttpOnly khiến XSS vô hại”

Không. XSS có thể thao tác UI và gửi request với session hợp lệ dù không đọc cookie qua JS.

### “SameSite thay thế mọi biện pháp CSRF”

Không. Cần đánh giá context/browser và dùng CSRF token/Origin validation/chính sách phù hợp.

### “JWT được Base64 nên không ai đọc được payload”

Không. Base64url là encoding; claim có thể đọc được. Chữ ký không mã hóa nội dung.

### “Decode JWT thành JSON đồng nghĩa đã verify”

Không. Phải kiểm chữ ký, thuật toán, issuer, audience, thời gian và policy tương ứng.

### “JWT tự thu hồi ngay khi user logout”

Không. Token tự chứa có thể tiếp tục hợp lệ đến hạn trừ khi thiết kế có revocation/short lifetime/key hoặc version strategy phù hợp.

### “OAuth access token là ID token đăng nhập”

Không. OAuth ủy quyền truy cập tài nguyên; OIDC định nghĩa lớp định danh và ID token với kiểm tra dành cho relying party.

### “API key biết được user thật đã thực hiện request”

Không nhất thiết. Key thường xác định client/service theo scope; nếu nhiều người dùng chung key, audit không tự quy về cá nhân.

### “mTLS service có quyền đọc mọi tenant”

Không. Xác thực service không tự cấp permissions nghiệp vụ cho mọi resource.

### “RBAC giải quyết mọi điều kiện theo owner, tenant, thời gian”

RBAC cơ bản gán role→permission. Những ràng buộc theo resource/context có thể cần ABAC/ReBAC/policy bổ sung.

### “Thêm role càng nhiều thì luôn dễ quản lý”

Không. **Role explosion** có thể khiến policy khó kiểm soát, khó thu hồi và dễ cấp nhầm.

### “ACL/capability giống nhau hoàn toàn”

Không. ACL thường lấy resource làm tâm để liệt kê quyền; capability trao một tham chiếu/credential có quyền theo mô hình. Thu hồi/ủy quyền và trust boundary khác nhau.

### “PDP trả allow là thao tác chắc chắn thành công”

Không. PEP phải thực thi allow đúng, và operation có thể thất bại vì lỗi DB/OS. **Decision** và **outcome** khác nhau.

### “Policy service lỗi thì tạm allow mọi request để giảm downtime”

Đây có thể là một lỗ hổng nghiêm trọng. Default deny hoặc failover/cache phải theo **risk policy rõ**, không tự mở quyền khi lỗi.

### “Truy vấn có tenant filter là đủ cho mọi permission”

Không. Cùng tenant vẫn có owner, role, classification, state và action riêng.

### “Row-Level Security của DB thay thế toàn bộ authorization ứng dụng”

Không. RLS giúp bảo vệ dữ liệu ở DB theo cấu hình nhưng còn có quy tắc workflow, dữ liệu ngoài DB, job và chính sách nghiệp vụ.

### “Check quyền một lần lúc bắt đầu rồi có thể dùng mãi”

Không nếu policy yêu cầu quyền tại thời điểm sử dụng hoặc quyền đã bị thu hồi. Cần giải quyết stale decision và TOCTOU.

### “Ghi log mọi HTTP request là đủ audit”

Không. Log truy cập có thể thiếu actor, target, policy, outcome, giao dịch và thay đổi quyền.

### “Ghi audit event allow nghĩa là đã commit”

Không. `allow` là quyết định authorization; operation outcome có thể fail hoặc chưa hoàn tất.

### “Log có timestamp UTC thì đủ suy thứ tự nhân quả giữa server”

Không. Đồng hồ vẫn có offset/drift; cần correlation IDs và message/transaction ordering.

### “Hash chain bảo đảm không ai xóa được log”

Không. Nếu attacker sửa luôn chain và anchor, có thể không phát hiện. Cần trust anchor/kiểm chứng độc lập và chính sách storage.

### “Log có nhiều dữ liệu nhạy cảm càng tốt cho điều tra”

Không. Log dư thừa có thể trở thành kênh lộ token, PII và bí mật. Cần data minimization và phân quyền xem log.

### “Có alert là chắc chắn bị tấn công”

Không. Alert là tín hiệu, cần xác minh dựa trên nhiều nguồn chứng cứ, false positives và bối cảnh.

### “Đổi mật khẩu chắc chắn thu hồi tất cả session”

Không, trừ khi session/token lifecycle được thiết kế và thực thi như vậy.

### “Có log export completed nghĩa là người dùng đã mở file”

Không. Phải định nghĩa event theo **điểm hệ thống quan sát được**, không suy trạng thái của thiết bị người dùng từ một phản hồi mạng.

### “Audit store có quyền admin chung với app vẫn là bất biến”

Không. Nếu attacker chiếm app có thể sửa/xóa log, khả năng điều tra giảm. Tách quyền và bảo vệ integrity/retention là cần thiết.

## 40. Bài tập thực hành

Hãy làm trước khi đọc đáp án. Với mỗi bài, ghi rõ **chủ thể, thao tác, tài nguyên, ngữ cảnh, nguồn tin cậy và điều gì được quan sát**. Khi đề cập một công nghệ, phân biệt tính chất của giao thức với cấu hình cụ thể.

**Bài 1 — AAA.** Một nhân viên đăng nhập thành công, được phép mở báo cáo nhưng không được xóa, và mọi lần export được ghi nhận. Hành động nào tương ứng authentication, authorization và auditing?

**Bài 2 — Identity.** API nhận `GET /me?user_id=99` từ một browser chưa có session/token hợp lệ. Có được xem caller là user 99 không? Vì sao?

**Bài 3 — Principal.** Một user gửi lệnh qua web tới reporting worker chạy bằng service account. Database nhìn thấy `db_user=reporter`. Có thể kết luận DB đã xác thực user cuối không? Cần những ngữ cảnh nào?

**Bài 4 — Mật khẩu.** Vì sao không nên lưu plaintext password hay chỉ SHA-256 đơn giản? Salt và password KDF có vai trò gì?

**Bài 5 — Salt.** Hai user có cùng mật khẩu. Nếu có salt ngẫu nhiên riêng, password verifiers có nhất thiết giống nhau không? Salt có phải secret không?

**Bài 6 — Login attacks.** Một endpoint cho phép thử 100.000 mật khẩu/phút và thông báo rõ username tồn tại. Nêu ít nhất ba rủi ro và ba nhóm biện pháp.

**Bài 7 — MFA.** Vì sao mã TOTP bị phishing trong thời gian thực có thể vẫn nguy hiểm? WebAuthn/passkey hỗ trợ chống phishing bằng ràng buộc gì?

**Bài 8 — Account recovery.** Hệ có passkey nhưng reset MFA chỉ cần trả lời câu hỏi bảo mật dễ đoán. Điểm yếu nằm ở đâu?

**Bài 9 — Session fixation.** Vì sao nên rotate session ID sau khi user login hoặc nâng quyền?

**Bài 10 — Logout.** Client xóa session cookie, nhưng server vẫn chấp nhận session ID bị đánh cắp. Logout đã thu hồi credential phía server chưa?

**Bài 11 — Cookie.** Giải thích mục đích của `Secure`, `HttpOnly` và `SameSite`. Có thuộc tính nào một mình thay tất cả kiểm tra quyền không?

**Bài 12 — CSRF/XSS.** Browser gửi request đổi email với cookie phiên hợp lệ từ một trang khác; tình huống này gợi ý rủi ro gì? Nếu script do input độc hại chạy trên trang thật thì đó là gì?

**Bài 13 — Bearer token.** Vì sao không nên đặt access token vào URL hoặc log? Scope `orders:read` có tự cho phép đọc đơn của mọi người không?

**Bài 14 — JWT.** Một chương trình chỉ Base64url decode payload và thấy `sub=user:42`. Đủ để tin danh tính và cấp quyền chưa? Cần kiểm tra những gì?

**Bài 15 — Audience.** Access token được cấp với `aud=photos-api` nhưng request gọi `payments-api`. Resource server nên xử lý ra sao theo một hợp đồng chỉ nhận token có audience đúng?

**Bài 16 — Revocation.** User bị khóa nhưng JWT tự chứa còn hạn 20 phút. Nếu API chỉ verify chữ ký/exp mà không có cơ chế thu hồi, rủi ro gì?

**Bài 17 — OAuth/OIDC.** Phân biệt OAuth access token và OIDC ID token về mục đích; PKCE giúp giải quyết nhóm nguy cơ nào?

**Bài 18 — Service auth.** Worker dùng mTLS để chứng minh danh tính service. Có phải vậy là được xem mọi tenant không? Nêu hai kiểm tra bổ sung.

**Bài 19 — Access matrix.** Một user có `reports.read` nhưng không có `reports.delete`. Có thể suy ra quyền delete từ read không? Vì sao nên biểu diễn từng action riêng?

**Bài 20 — RBAC.** User được gán role `viewer`, role này có `documents.read`. Mô tả quan hệ user–role–permission và một giới hạn của RBAC thuần.

**Bài 21 — ABAC.** User và tài liệu cùng tenant, user có chức năng đọc, nhưng classification của tài liệu vượt clearance. Nếu policy là phép AND của ba điều kiện, quyết định?

**Bài 22 — ReBAC.** Lan thuộc Team K, Team K là editor của Project P, document D thuộc P. Những quan hệ nào phải được định nghĩa trước khi kết luận Lan có quyền update D?

**Bài 23 — PDP/PEP.** PDP trả `DENY`, nhưng controller bỏ qua và ghi DB. Lỗi thuộc phần nào? Nếu PDP timeout, có nên mặc định `ALLOW` mọi thao tác?

**Bài 24 — IDOR.** Lan đăng nhập hợp lệ nhưng thay invoice ID để truy cập hóa đơn của Minh. Lỗi cần kiểm thử ở tầng nào? UUID không đoán được có đủ thay authorization không?

**Bài 25 — Multi-tenant.** User có role admin trong tenant A và viewer trong B. Có được xóa tài liệu tenant B dựa vào role admin ở A không?

**Bài 26 — List/export.** Endpoint detail lọc tenant đúng nhưng endpoint `/export` không lọc tenant. Hệ thống đã an toàn với IDOR/BOLA chưa?

**Bài 27 — RLS.** DB triển khai Row-Level Security. Có còn cần business authorization ở API không? Nêu hai lý do.

**Bài 28 — Least privilege.** Reporting service chỉ cần xem một view và ghi vào thư mục output riêng. Cấp DB superuser và quyền xóa mọi bucket có phù hợp không?

**Bài 29 — SoD.** Người tạo yêu cầu chuyển tiền cũng có role `finance`. Có nên cho phép họ duyệt chính request ấy nếu policy yêu cầu hai người khác nhau?

**Bài 30 — TOCTOU.** User được cho phép hủy đơn, nhưng đơn chuyển sang trạng thái `SHIPPED` trước khi lệnh hủy commit. Kiểm tra cũ có đủ không? Gợi ý một kỹ thuật DB.

**Bài 31 — Policy cache.** Role của user vừa bị thu hồi nhưng một API cache `ALLOW` trong 10 phút. Đây là một vấn đề gì, và những tradeoff nào cần quyết định?

**Bài 32 — Audit event.** Một yêu cầu có policy `ALLOW` nhưng DB rollback. Audit nên ghi `decision` và `operation outcome` thế nào để không tạo ấn tượng đã thành công?

**Bài 33 — Audit schema.** Nêu tối thiểu tám loại metadata hữu ích để điều tra một lần đọc tài liệu nhạy cảm mà không lưu nội dung tài liệu.

**Bài 34 — Clock.** Log service B có timestamp sớm hơn log A dù B nhận RPC từ A. Có thể suy rằng B xử lý trước không? Nên dựa vào những trường nào khác?

**Bài 35 — Privacy.** Có nên log toàn bộ request body của login, MFA reset và export dữ liệu không? Vì sao?

**Bài 36 — Tamper evidence.** Một chuỗi log có `h_i=H(h_{i-1}||event_i)` nhưng cùng admin có thể sửa mọi log và hash cuối. Chuỗi ấy có tự chống sửa không?

**Bài 37 — Alert.** Trong 5 phút có 500 lỗi login từ nhiều IP tới một account. Có thể là tấn công; còn giả thuyết lành tính nào? Alert cần hành động/kiểm tra ra sao?

**Bài 38 — Case study role grant.** Một yêu cầu cấp quyền đang `APPROVED` nhưng worker chưa áp sang hệ thống đích. Audit có nên ghi đã `APPLIED` không? Cần ràng buộc giao dịch/đối soát nào?

**Bài 39 — Case study export.** Job export hoàn tất, user bị thu hồi quyền trước khi tải. Có được gửi file bằng link cũ không? Những điểm kiểm soát nào cần thiết?

**Bài 40 — Thiết kế tổng hợp.** Hãy mô tả kiến trúc bảo vệ API `GET /orders/{id}` và `POST /orders/{id}/refund` cho SaaS nhiều tenant: xác thực, phân quyền, kiểm tra trạng thái, chống yêu cầu lặp, audit và quy tắc thu hồi.

## 41. Đáp án và lời giải bài tập

### Bài 1 — AAA

**Authentication:** kiểm tra credential để xác định nhân viên đang đăng nhập. **Authorization:** cho phép đọc báo cáo nhưng không cho phép xóa. **Auditing:** ghi sự kiện export và metadata cần thiết để đối soát. Một quyết định allow không tự chứng minh thao tác đã hoàn thành.

### Bài 2 — Identity

**Không.** `user_id=99` là giá trị do caller cung cấp và không phải bằng chứng xác thực. API cần xác định principal từ session/token/chứng chỉ được kiểm tra theo hợp đồng, sau đó mới trả resource và áp authorization.

### Bài 3 — Nhiều principal

**Không thể kết luận** database đã xác thực user cuối. DB thấy service credential của reporting worker; cần ngữ cảnh user/tenant/delegation được truyền qua boundary đáng tin, và service phải kiểm tra permission trước khi query dữ liệu. OS/DB principal khác end-user identity.

### Bài 4 — Password storage

Plaintext password khiến một sự cố lộ DB trực tiếp lộ secret. SHA-256 đơn giản tính quá nhanh và cho phép thử mật khẩu đoán được với chi phí thấp. Dùng **password hashing/KDF chuyên dụng** như Argon2id với work factor/salt thích hợp, lưu verifier và metadata cần thiết, không thiết kế hash thủ công.

### Bài 5 — Salt

Với salt ngẫu nhiên riêng, các verifier của hai account có cùng password **thường khác nhau**, giảm khả năng phát hiện password reuse chỉ từ hash và tái sử dụng bảng tính sẵn. Salt **không cần bí mật**; điều quan trọng là chất lượng, độ dài/ngẫu nhiên và tính riêng biệt theo record. Pepper là secret bổ sung nếu có.

### Bài 6 — Login và enumeration

Rủi ro: đoán password tự động, credential stuffing, enumeration và có thể DoS bằng thử sai. Phòng thủ: rate limiting/throttling theo nhiều tín hiệu, MFA/thiết lập đăng nhập chống phishing, kiểm soát account recovery/OTP, thông báo không lộ tồn tại tài khoản và giám sát bất thường. Chỉ khóa account cứng sau vài lần sai có thể bị lạm dụng gây từ chối dịch vụ.

### Bài 7 — MFA và passkey

TOTP có thể bị thu thập qua trang phishing và dùng ngay trong cửa sổ hiệu lực. WebAuthn/FIDO dùng public-key challenge và **ràng buộc với relying party ID/origin** theo browser/authenticator, giúp chống nhiều hình thức phishing credential. Vẫn cần quản lý thiết bị/recovery và kiểm quyền sau xác thực.

### Bài 8 — Recovery

**Đường khôi phục là mắt xích yếu.** Nếu reset MFA chỉ dựa trên câu trả lời dễ đoán, attacker có thể đi vòng quanh passkey mạnh. Cần kiểm chứng danh tính và policy recovery phù hợp độ nhạy, thông báo thay đổi, thời gian chờ hoặc kiểm soát bổ sung khi cần.

### Bài 9 — Session fixation

Nếu ID từ trước login được giữ nguyên sau khi đăng nhập, attacker có thể biết/kiểm soát một ID mà sau đó trở thành phiên có quyền. **Regenerate/rotate session ID** khi nâng mức xác thực, tránh gắn đặc quyền mới vào một identifier cũ có thể đã bị lộ.

### Bài 10 — Logout

**Chưa**, nếu server tiếp tục chấp nhận ID bị đánh cắp. Xóa cookie chỉ làm browser của user ngừng gửi cookie đó; cần invalidate session server-side hoặc cơ chế thu hồi theo loại token để những bản sao không được dùng tiếp.

### Bài 11 — Cookie attributes

`Secure` giới hạn việc gửi cookie qua kết nối an toàn theo browser; `HttpOnly` chặn đọc cookie bằng JavaScript thông thường; `SameSite` giảm một số ngữ cảnh cross-site gửi cookie. Không thuộc tính nào **thay authorization trên resource**, chống mọi XSS hoặc giải quyết toàn bộ CSRF.

### Bài 12 — CSRF vs XSS

Yêu cầu đổi email do trang khác kích hoạt mà browser tự mang cookie gợi ý **CSRF**. Script không tin cậy chạy trong origin ứng dụng gợi ý **XSS**. Phòng thủ khác nhau: CSRF token/Origin checks/SameSite và safe HTML/DOM output encoding/CSP tương ứng, cùng kiểm tra quyền server.

### Bài 13 — Bearer token và scope

Bearer token là credential; URL/log có thể bị lưu lại, sao chép hoặc lộ cho hệ thống thứ ba. Scope `orders:read` chỉ là một phần policy; vẫn phải kiểm tra **đúng order, tenant/owner và context**, không cho đọc mọi đơn của mọi người.

### Bài 14 — JWT validation

**Chưa đủ.** Decode không bằng verify. Cần kiểm **signature/algorithm/key**, issuer, audience, token type, exp/nbf/iat theo policy, trạng thái thu hồi nếu cần, scope và authorization cấp đối tượng. `sub=user:42` chỉ là claim, chưa đáng tin trước khi token được xác minh.

### Bài 15 — Audience mismatch

`payments-api` phải **từ chối** access token dành cho `photos-api` theo hợp đồng audience đã định. Token ký đúng bởi issuer vẫn không được tự dùng chéo dịch vụ, vì có thể gây token substitution/confused deputy.

### Bài 16 — JWT revocation

Nếu API chỉ kiểm tra chữ ký/hạn, nó có thể chấp nhận token còn hạn của user đã bị khóa thêm tối đa khoảng 20 phút trong ví dụ. Cần định nghĩa cơ chế **thu hồi/phiên bản quyền/introspection/short-lived token**, với tradeoff latency, availability và độ trễ hiệu lực.

### Bài 17 — OAuth, OIDC, PKCE

OAuth access token cho phép client gọi **resource server trong scope/audience**. OIDC ID token phục vụ xác thực/nhận diện tại **relying party** theo giao thức và kiểm tra riêng. PKCE ràng buộc authorization code với verifier của client trong authorization code flow, giảm nguy cơ dùng code bị chặn/đánh cắp trong threat model phù hợp.

### Bài 18 — mTLS không tự cấp mọi quyền

**Không.** mTLS xác thực service endpoint theo trust/policy, không chứng minh mọi request hợp lệ cho mọi tài nguyên. Cần kiểm tra **permission của service**, **tenant và resource scope**, cùng delegated user context/authorization khi service hành động thay người khác.

### Bài 19 — Ma trận quyền

Không. Quyền `read` và `delete` là **hai action khác nhau**, có tác động khác nhau. Tách action giúp thể hiện least privilege và test chính xác những kết quả allow/deny.

### Bài 20 — RBAC

User gắn với role `viewer`, role gắn với permission `documents.read` nên user có thể được phép đọc theo phạm vi policy. RBAC đơn giản **chưa diễn tả** tài liệu thuộc owner/tenant nào, classification, thời gian hoặc trạng thái; cần kiểm soát context và resource bằng ABAC/ReBAC hoặc policy bổ sung.

### Bài 21 — ABAC

**Deny.** Trong chính sách là phép AND, một điều kiện `classification≤clearance` không thỏa khiến toàn biểu thức false, dù user cùng tenant và có quyền đọc loại tài liệu. Nếu có ngoại lệ, ngoại lệ phải được định nghĩa, phê duyệt và kiểm tra riêng.

### Bài 22 — ReBAC

Phải định nghĩa rằng **membership trong Team K** cùng quan hệ `Team K editor Project P` **truyền quyền editor** tới document D thuộc P, đồng thời xác định inheritance, tenant boundaries và policy trạng thái tài liệu. Không phải mọi đường trong đồ thị đều cấp quyền; chỉ những loại cạnh/quy tắc được cho phép.

### Bài 23 — PDP/PEP

Lỗi thuộc **enforcement**: PEP/controller không tuân quyết định DENY. Khi PDP timeout, default allow tất cả là một lỗi nghiêm trọng với tài nguyên nhạy cảm; cần cơ chế **deny hoặc policy fallback/cache được định nghĩa rõ**, không tự “mở cửa” vì dịch vụ policy bị lỗi.

### Bài 24 — IDOR/BOLA

Kiểm tra ở **API/resource boundary và nơi query dữ liệu**, với owner/tenant/permission đúng, không chỉ login. UUID khó đoán không phải quyền. Cần test đổi ID, list/search/export, các action write và những nguồn dữ liệu khác cùng đối tượng.

### Bài 25 — Quyền trong tenant

**Không.** User là admin ở A nhưng chỉ viewer ở B; quyền phải được gắn **đúng tenant B** và hành động `delete` trên document cụ thể. Có role rộng ở tenant khác không phải đường hợp lệ để nâng quyền.

### Bài 26 — Export không lọc tenant

**Chưa an toàn.** Đường export có thể lộ dữ liệu hàng loạt ngoài phạm vi dù endpoint detail kiểm tra đúng. Authorization cần được áp cho mọi data path, cả search, list, count, export, background job và cache.

### Bài 27 — RLS và policy ứng dụng

**Có.** RLS bảo vệ những hàng DB theo policy/DB session role, nhưng API vẫn cần kiểm soát workflow như approve/refund, data ngoài DB, service-to-service delegation, object storage và resource-specific actions. Connection pool/context RLS sai cũng có thể khiến bảo vệ DB không đúng; cần defense in depth.

### Bài 28 — Least privilege

**Không.** Cấp DB superuser và quyền xóa bucket vượt xa nhu cầu báo cáo, tăng blast radius. Nên cấp read vào view/table được phép và write vào output scope riêng, giới hạn thời gian và quyền quản lý secret.

### Bài 29 — Separation of Duties

**Không** nếu policy SoD quy định requester và approver phải khác nhau. Điều kiện phải được kiểm tra trên request cụ thể trong transaction/workflow, không chỉ xem cả hai có role `finance`.

### Bài 30 — TOCTOU và trạng thái đơn

**Không đủ.** Đơn đã `SHIPPED` nên điều kiện `status=PENDING` cần được kiểm tra tại **lúc cập nhật có hiệu lực**. Có thể dùng conditional update trong transaction:

```sql
UPDATE orders
SET status = 'CANCELLED'
WHERE id = :id
  AND tenant_id = :trusted_tenant
  AND status = 'PENDING';
```

Sau đó kiểm tra affected rows; authorization của principal vẫn phải được phối hợp trong boundary phù hợp, không mặc định query trên là đủ.

### Bài 31 — Cache quyền

Đây là **stale authorization decision**. Cần xác định độ trễ thu hồi tối đa và đánh đổi giữa cache performance/availability với nguy cơ quyền cũ. Những kỹ thuật gồm TTL ngắn, invalidation, versioned policy/role, check trực tiếp cho thao tác rủi ro cao.

### Bài 32 — Decision khác outcome

`authorization_decision=allow`, nhưng `operation_outcome=failed/rolled_back` theo nguyên nhân thực. Không được ghi `payment.completed` hoặc `document.deleted` nếu transaction đã rollback. Có thể ghi event `operation.attempted` và `operation.failed` để phản ánh các mốc.

### Bài 33 — Audit schema

Ít nhất tám nhóm thông tin:

1. Event ID duy nhất.
2. Event type.
3. Actor/principal ID.
4. Action.
5. Resource type/ID tham chiếu.
6. Tenant/scope.
7. Authorization decision.
8. Operation outcome.
9. Reason/policy version.
10. UTC timestamp với nguồn/ý nghĩa.
11. Trace/request ID.
12. Service/endpoint identity.

Chỉ giữ những field cần thiết, bảo vệ quyền xem và **không log nội dung tài liệu, cookie hoặc token**.

### Bài 34 — Clock và causality

**Không.** NTP drift/offset, queue và instrumentation khiến timestamp giữa host không so trực tiếp được như total causal order. Dùng **trace/request/message ID, local event order, send→receive relation và DB commit metadata**, cùng quan sát clock uncertainty.

### Bài 35 — Privacy

**Không nên log toàn bộ request body**. Nó có thể chứa password, OTP, recovery secret, token và nội dung dữ liệu cá nhân. Chỉ log event schema/metadata đã chọn, redact từ nguồn, kiểm soát retention/access và tránh đưa secret vào pipeline trung tâm.

### Bài 36 — Hash chain

**Không.** Attacker có thể sửa mọi event và tính lại toàn chuỗi nếu cũng thay được hash/checkpoint cuối. Cần **trust anchor/kiểm chứng độc lập, chữ ký/MAC hoặc checkpoint bên ngoài phạm vi kẻ tấn công**, cùng kiểm soát xóa và detection gap.

### Bài 37 — Alert login

Có thể do credential stuffing, nhưng cũng có thể là client lỗi phiên bản, script kiểm thử được phép, hệ thống SSO lỗi hoặc người dùng có automation nhập credential cũ. Cần tương quan account/IP/device, phân loại endpoint và kết quả, xác minh trước khi khóa hàng loạt; áp throttling phù hợp, thông báo và quy trình ứng cứu khi nguy cơ cao.

### Bài 38 — Role grant có trạng thái

**Không.** `APPROVED` chỉ cho biết phê duyệt; `APPLIED` phải dựa trên kết quả thay đổi quyền thật. Cần ID request, transaction hoặc outbox, retry/dedup, ghi event theo transition, kiểm tra trạng thái downstream và reconciliation để không bỏ sót hoặc ghi lặp.

### Bài 39 — Export sau thu hồi quyền

Phải theo **policy đã được định nghĩa**, và trong đa số hệ thống dữ liệu nhạy cảm cần **kiểm tra quyền lại lúc tải**, giới hạn URL/expiry và có khả năng vô hiệu hóa artifact. Quyền ở lúc yêu cầu job không tự chứng minh caller còn quyền khi download; cũng cần bảo vệ file tồn tại trong storage và audit những lần truy cập.

### Bài 40 — Thiết kế tổng hợp

Một kiến trúc khả thi:

1. **Authenticate** session/token qua cơ chế server đáng tin; kiểm lifetime/revocation theo policy.
2. **Build principal context** từ nguồn xác thực: user, active tenant được xác minh, permissions, assurance.
3. **Read endpoint:** query order có tenant scope, kiểm owner/share/role và classification; chỉ trả DTO được phép.
4. **Refund endpoint:** yêu cầu permission `orders.refund` riêng, kiểm trạng thái order, policy SoD hoặc hạn mức nếu cần; thực hiện authorization gần điểm commit/transaction để tránh TOCTOU.
5. **Idempotency:** key gắn với ý định refund, target order và principal/scope; lưu kết quả có unique constraint/transaction để retry không hoàn tiền hai lần.
6. **Audit:** sự kiện request/authorization/operation commit hoặc fail, actor/action/resource, tenant, request/trace ID, policy version, không lộ secret/payment details.
7. **Revocation:** định nghĩa thu hồi role/session/token hiệu lực ở những API nào, cache TTL tối đa và cách xử lý request đang chạy.
8. **Test:** authenticated allow, unauthenticated deny, cross-tenant deny, read không suy ra refund, status không phù hợp, duplicate retry, DB rollback, audit outage và concurrent requests.

Mục tiêu không phải một middleware “check role” duy nhất, mà là **chuỗi các bảo đảm được kiểm tra tại đúng ranh giới**.

**Tổng kết bài tập:** Đúng danh tính, đúng quyền và đúng audit là ba mục tiêu độc lập nhưng phối hợp. Một token được ký đúng vẫn có thể được dùng sai audience; một query đúng tenant vẫn có thể cho thao tác sai; một event `ALLOW` vẫn có thể không phản ánh giao dịch đã commit. Hệ thống cần kiểm chứng từng mệnh đề bằng chính nguồn dữ liệu và giao thức có thẩm quyền.

## 42. Checklist triển khai xác thực, phân quyền và audit

Checklist này giúp biến kiến thức thành câu hỏi có thể **kiểm tra trên thiết kế, code, cấu hình, test và log**. Đừng đánh dấu “đạt” chỉ vì có tên một công nghệ trong sơ đồ.

### A. Nhận dạng và xác thực

1. **Principal được xác định ở đâu?** Có boundary đáng tin giữa caller không tin cậy và identity provider/server không?
2. **Identifier và credential có bị nhầm không?** Username, email, `user_id` không phải bằng chứng login.
3. **Có dùng giao thức/libraries được duy trì không?** Không tự sáng chế cryptography/password verification.
4. **Password verifier lưu đúng không?** Thuật toán password hashing/KDF, salt, parameters và migration?
5. **Có giới hạn thử credential không?** Login, OTP, reset/recovery, token endpoints đều được bảo vệ?
6. **Có MFA/step-up theo mức rủi ro không?** Đã hiểu khác biệt giữa TOTP và phishing-resistant WebAuthn?
7. **Account recovery có yếu hơn login quá mức không?** Quy trình khôi phục bị kiểm soát và audit không?
8. **Identity bị vô hiệu hóa sẽ ảnh hưởng các phiên hiện hành ra sao?** Có SLA về thời gian thu hồi?
9. **Service identity và end-user identity được tách không?** Có cơ chế delegation rõ khi service hành động thay user?

### B. Session, token và giao thức

10. **Session ID có khó đoán và được rotate đúng lúc không?** Có chống session fixation?
11. **Cookie có thuộc tính phù hợp không?** `Secure`, `HttpOnly`, `SameSite`, Domain/Path, lifetime?
12. **Có đánh giá CSRF và XSS riêng không?** Cookie flags không đủ cho mọi tình huống.
13. **Token có được giữ khỏi URL/log/repository không?** Bearer secret có lifecycle và storage phù hợp?
14. **Validator kiểm chữ ký đúng cách không?** Không dùng chỉ decode làm verify?
15. **Issuer, audience, token type và thời gian có được kiểm tra không?** Có clock skew policy?
16. **Scope có gắn với resource không?** Token `read` không tự được đọc mọi tenant.
17. **Refresh token có rotation/revocation theo client type không?** Có reuse detection khi được hỗ trợ?
18. **OAuth/OIDC flow phù hợp chưa?** Redirect URIs, state, nonce, PKCE và ID/access token dùng đúng mục đích?
19. **Sự cố lộ token được xử lý thế nào?** Có khả năng thu hồi và đối soát truy cập?

### C. Quyết định và thực thi quyền

20. **Policy có định nghĩa subject/action/resource/context không?** Không chỉ có boolean `is_admin` toàn hệ.
21. **Mặc định là deny không?** Khi thiếu field, PDP lỗi hoặc quyền không rõ, policy gì áp dụng?
22. **RBAC/ABAC/ReBAC có được tổng hợp đúng không?** `AND`/`OR`, inheritance và exception đã có test?
23. **Nguồn attribute có đáng tin không?** Tenant/role không lấy tùy tiện từ request body?
24. **Object-level authorization được enforce không?** Detail, list, search, count, export, batch/job?
25. **Có phân quyền từng action không?** Read không tự cho update/delete/export/approve.
26. **Multi-tenant scoping đầy đủ không?** DB query, cache key, storage, event và search index?
27. **Role admin có phạm vi không?** Admin tenant A không mặc định admin tenant B.
28. **Có least privilege cho service/DB/OS không?** Quyền tạm thời, rotation và phân tách trách nhiệm?
29. **Có kiểm tra SoD tại giao dịch không?** Người tạo khác người duyệt theo bất biến?
30. **TOCTOU được xử lý không?** Quyền/trạng thái thay đổi từ check tới commit?
31. **Policy cache có độ trễ thu hồi đã định không?** Thao tác nhạy cảm có cần recheck?
32. **PEP thực sự chặn side effect không?** Không chỉ ghi log/ẩn UI rồi vẫn commit?
33. **Các đường quyền khẩn cấp có bị giám sát không?** Break-glass/step-up/approval có thời hạn và audit?

### D. Ghi nhận truy cập và bảo vệ chứng cứ

34. **Event taxonomy có rõ không?** `auth.login_failed` khác `authorization.denied` và `operation.failed`.
35. **Audit event có actor/action/resource/outcome không?** Có tenant, policy version, correlation ID khi cần?
36. **Có phân biệt decision và operation result không?** Cho phép không đồng nghĩa commit thành công.
37. **Có phân biệt occurred/ingested/committed time không?** Clock skew và truyền log được tính đến?
38. **Có ngăn credential/PII vào log không?** Redaction tại nguồn, schema data minimization?
39. **Ai được đọc/export/xóa log?** Audit store và app writer có được tách quyền?
40. **Log có chống sửa và phát hiện mất đoạn không?** Tamper evidence/anchor độc lập khi cần?
41. **Collector chậm hoặc lỗi thì sao?** Buffer, retry, loss policy, delivery/idempotency đã rõ?
42. **Audit có bền đúng mốc không?** Event commit gắn đúng business transaction hoặc reconciliation?
43. **Retention/backup/restore hợp lý không?** Chính sách riêng theo yêu cầu áp dụng, quyền và khả năng khôi phục?
44. **Giám sát bất thường có false-positive strategy không?** Alert, xác minh và incident response?
45. **Người điều tra truy cập log có được audit không?** Bảo vệ audit trên chính audit store.

### E. Kiểm thử bắt buộc

46. **Unauthenticated request** bị từ chối đúng, không rò dữ liệu qua lỗi.
47. **Authenticated nhưng thiếu permission** bị từ chối; chỉ có read không thực hiện delete/export.
48. **Đổi object ID/tenant** không truy cập được dữ liệu ngoài phạm vi ở mọi endpoint.
49. **Token sai audience/issuer/expired** bị từ chối, token decode được nhưng chữ ký sai không được tin.
50. **Logout/thu hồi role/session** có hiệu lực trong giới hạn đã cam kết ở mọi replica.
51. **Hai request đồng thời** không vượt trạng thái/quyền bắt buộc và không tạo side effect trùng.
52. **Audit outage** không khiến các thao tác nhạy cảm tự fail-open ngoài policy.
53. **Event không chứa secret**, nhưng vẫn đủ metadata để điều tra theo mục đích.
54. **Đường export/job nền** giữ tenant scope và dùng service identity phù hợp.
55. **Incident drill** thử truy dấu và thu hồi credential trên một môi trường được phép.

### Bảng quyết định nhanh

| Tình huống | Câu hỏi cần hỏi đầu tiên | Cơ chế trọng tâm |
| --- | --- | --- |
| User chưa đăng nhập | Có bằng chứng danh tính hợp lệ? | Authentication/session/token |
| User đọc order người khác | Có quyền trên order cụ thể? | Object-level authorization |
| Một admin có quyền ở tenant khác | Phạm vi role ở đâu? | RBAC + tenant scoping |
| Worker gọi API thay user | Actor và delegated subject là ai? | Service identity + delegation |
| Login endpoint bị thử liên tục | Có credential attack và rate policy? | Throttling, MFA, monitoring |
| Cần đổi email thanh toán | Có đủ mức xác thực gần đây? | Step-up/recovery policy |
| Cần thu hồi quyền gấp | Validator/cache/replica còn tin gì? | Revocation/TTL/invalidation |
| API allow nhưng DB rollback | Event nào thể hiện outcome thật? | Audit decision vs commit |
| Log xuất hiện từ hai server sai thứ tự | Nguồn clock và quan hệ nhân quả? | Trace ID, clock context |
| Có sự kiện export nhạy cảm | Actor, scope, ticket, row count, artifact? | Structured audit + investigation |
| Mất audit collector | Có được tiếp tục thao tác không? | Risk policy, durable buffer |
| Sự cố liên quan admin | Ai đã cấp quyền, khi nào, có phê duyệt? | SoD, privileged access audit |

## 43. Bảng thuật ngữ và tổng kết

### Từ vựng cần nhớ

| Thuật ngữ | Giải thích ngắn |
| --- | --- |
| **Identification** | Việc nêu/khai báo danh tính được yêu cầu |
| **Authentication (AuthN)** | Kiểm tra bằng chứng gắn request với principal |
| **Authorization (AuthZ)** | Quyết định thao tác trên resource có được phép không |
| **Accounting / auditing** | Ghi nhận sử dụng, quyết định và sự kiện quan trọng để đối soát/điều tra |
| **Principal / subject** | Thực thể có danh tính/quyền / thực thể đang hành động trong policy |
| **Credential** | Bằng chứng/phương tiện xác thực, như password, key, token |
| **MFA / passkey** | Nhiều yếu tố xác thực / phương thức mật mã khóa công khai trong mô hình phù hợp |
| **Password verifier / salt** | Dữ liệu xác minh password / giá trị riêng hỗ trợ password KDF |
| **Session** | Trạng thái hoặc credential liên kết các request với phiên xác thực |
| **Bearer token** | Credential thường có thể dùng bởi ai nắm giữ nó trong phạm vi hiệu lực |
| **JWT** | Định dạng token claims, cần kiểm tra chữ ký/claim theo trường hợp |
| **OAuth / OIDC** | Framework ủy quyền / lớp định danh dựa trên OAuth |
| **CSRF / XSS** | Yêu cầu ngoài ý muốn mang phiên / script không tin cậy chạy trong ngữ cảnh web |
| **Permission / role / scope** | Quyền thao tác / nhóm quyền / phạm vi được cấp |
| **ACL / capability** | Danh sách quyền theo resource / tham chiếu hoặc credential có quyền |
| **RBAC** | Quyền theo vai trò |
| **ABAC** | Quyền theo thuộc tính và ngữ cảnh |
| **ReBAC** | Quyền theo quan hệ giữa chủ thể và đối tượng |
| **PEP / PDP** | Điểm thực thi / điểm quyết định chính sách |
| **Default deny** | Nếu không đủ cơ sở cho phép thì từ chối |
| **IDOR / BOLA** | Lỗi truy cập sai đối tượng do thiếu authorization ở cấp object |
| **Tenant** | Miền tổ chức/khách hàng có ranh giới dữ liệu và quyền riêng |
| **Least privilege** | Chỉ cấp quyền cần thiết theo chủ thể, tác vụ, phạm vi, thời gian |
| **Separation of Duties** | Tách người/quyền thực hiện và phê duyệt thao tác nhạy cảm |
| **TOCTOU** | Điều kiện thay đổi giữa lúc kiểm tra và sử dụng |
| **Audit event / correlation ID** | Bằng chứng sự kiện có cấu trúc / ID nối các bước xuyên dịch vụ |
| **Tamper-evident log** | Log có cơ chế hỗ trợ phát hiện sửa đổi khi trust assumptions đúng |
| **Retention** | Chính sách thời hạn và điều kiện lưu/thu hồi log |
| **Revocation** | Vô hiệu hóa quyền/credential/session trước hoặc khi hết thời hạn |

### Sơ đồ kết nối toàn bài

```mermaid
flowchart TD
    C["Request từ người dùng hoặc service"] --> I["Xác minh AuthN và phiên/credential"]
    I -- "Sai" --> D1["Deny + security event"]
    I -- "Đúng" --> P["Principal + trusted context"]
    P --> Z["AuthZ: action + resource + tenant + policy"]
    Z -- "Deny" --> D2["Từ chối + audit decision"]
    Z -- "Allow" --> E["Enforce tại resource/transaction"]
    E --> O["Operation outcome / commit state"]
    O --> A["Audit outcome + correlation"]
    D1 --> L["Audit pipeline bảo vệ"]
    D2 --> L
    A --> L
    L --> M["Giám sát + điều tra + retention"]
```

### Năm nguyên tắc then chốt

1. **Danh tính không đồng nghĩa quyền:** username, token hay session chỉ có ý nghĩa sau khi xác thực đúng, và quyền phải được kiểm tra với tài nguyên/hoạt động đang được yêu cầu.
2. **Quyền phải đúng phạm vi:** có role `editor` chưa đủ nếu đối tượng nằm trong tenant khác, đã khóa hoặc yêu cầu approval.
3. **Kiểm soát ở ranh giới thực thi:** UI, API gateway, policy engine, database và worker phải phối hợp; một bước bị bỏ qua có thể mở đường truy cập trái phép.
4. **Quyết định truy cập khác kết quả thao tác:** `ALLOW` không chứng minh `COMMITTED`; timeout không chứng minh chưa xảy ra side effect.
5. **Audit là hệ thống dữ liệu cần bảo vệ:** phải ghi đúng ngữ nghĩa, đủ bằng chứng nhưng không lộ secret, có kiểm soát toàn vẹn/quyền/retention và nhận thức được giới hạn thời gian trong hệ phân tán.

### Kết luận cuối bài

**Xác thực** giúp xác định caller đang gắn với principal nào theo những bằng chứng được kiểm chứng. **Phân quyền** dùng principal ấy cùng hành động, đối tượng và ngữ cảnh để quyết định một thao tác cụ thể có được phép hay không. **Ghi nhận truy cập** xây dựng dấu vết phục vụ vận hành, đối soát và điều tra, đồng thời phải được bảo vệ để không trở thành nơi lộ dữ liệu mới.

Ba nhiệm vụ đó liên kết trực tiếp với những khái niệm nền tảng của khoa học máy tính: quan hệ và tập hợp trong RBAC/ReBAC, hàm logic trong ABAC, trạng thái/phiên trong hệ điều hành, credential và giao thức trên mạng, transaction và isolation trong database, cũng như độ trễ/đồng hồ khác nhau trong hệ thống phân tán.

Khi một hệ thống trả lời được **“ai đã yêu cầu, quyền nào cho phép hoặc từ chối, thao tác thực sự đã đến trạng thái nào và bằng chứng được lưu thế nào”** bằng những quy tắc có thể kiểm chứng, hệ thống ấy mới có nền tảng để bảo vệ dữ liệu và xử lý sự cố **một cách nhất quán, có trách nhiệm và đáng tin cậy**.
