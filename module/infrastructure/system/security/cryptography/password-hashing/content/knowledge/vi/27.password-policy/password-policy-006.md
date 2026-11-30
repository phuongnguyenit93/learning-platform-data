# Quy tắc reset: thiết kế chính sách đặt lại mật khẩu an toàn và có thể thực thi

**Quy tắc reset mật khẩu** (*password reset policy*) là tập hợp các điều kiện xác định **khi nào tài khoản cần đặt lại mật khẩu, ai được phép khởi tạo việc đó, bằng chứng nào đủ để hoàn tất, mật khẩu mới phải đáp ứng yêu cầu gì, và phiên truy cập cũ được xử lý ra sao**. Đây là quy tắc của **vòng đời thông tin xác thực**, không chỉ là thời gian sống của một đường link gửi qua email.

Một chính sách kém có thể gây hai loại thiệt hại đối lập. Nếu quá lỏng, đối thủ lợi dụng đường “quên mật khẩu” để chiếm quyền mà không phải vượt password hashing hoặc MFA. Nếu quá cứng nhắc, hệ thống buộc đổi mật khẩu liên tục, khuyến khích đặt mật khẩu dễ đoán hoặc biến yêu cầu reset thành công cụ quấy rối người dùng. Vì vậy, một chính sách tốt phải **dựa trên mức rủi ro và bằng chứng**, có cơ chế phục hồi hợp lệ, nhưng vẫn thực thi bằng những kiểm soát kỹ thuật có thể kiểm thử.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu là lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing một chiều với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, work factor, nâng cấp hash và bảo vệ luồng đăng nhập. Bài thuộc chương **Chính sách mật khẩu**, tập trung vào **quy tắc reset** và sự phối hợp giữa chính sách mật khẩu, xác thực lại, khôi phục tài khoản, hash mới và quản lý phiên.

## 1. Phân biệt reset, change, rehash và recovery

Các thuật ngữ thường được dùng lẫn nhau, nhưng quyền truy cập và tác động của chúng khác nhau.

| Thao tác | Người dùng có cần biết mật khẩu hiện tại? | Bằng chứng cần có | Kết quả đối với credential |
|---|---|---|---|
| **Đổi mật khẩu** (*password change*) | Thường có, hoặc phải xác thực lại bằng phương pháp được phê duyệt | Phiên hợp lệ, recent reauthentication/MFA theo mức rủi ro | Hash mới từ mật khẩu mới với salt mới |
| **Đặt lại mật khẩu** (*password reset*) | **Không nhất thiết** | Token hoặc quy trình khôi phục có quyền thay credential | Hash mới từ mật khẩu mới với salt mới |
| **Bắt buộc reset** (*forced reset*) | Không nhất thiết biết mật khẩu cũ | Quyết định bảo mật của hệ thống, sau đó người dùng chứng minh quyền khôi phục | Credential cũ không còn đủ điều kiện đăng nhập theo chính sách |
| **Rehash/nâng cấp hash** | Cần biết plaintext hợp lệ lúc verify hoặc lúc người dùng đặt mới | Xác minh password đúng; hoàn tất điều kiện cần theo policy | Hash mới của **cùng** mật khẩu, salt và/hoặc chi phí mới |
| **Khôi phục MFA/email** | Không đồng nhất với reset password | Chính sách khôi phục yếu tố/kênh riêng | Có thể ảnh hưởng kênh truy cập, nhưng không tự là quyền đổi password |

**Rehash không đồng nghĩa reset.** Nếu một tài khoản còn bcrypt cost thấp, hệ thống có thể rehash sau đăng nhập đúng mà không bắt người dùng chọn mật khẩu khác, khi chưa có bằng chứng mật khẩu bị lộ. Nhưng nếu **mật khẩu gốc đã bị tiết lộ**, chỉ tăng cost và sinh salt mới cho cùng mật khẩu không giải quyết việc đối thủ có thể biết chính chuỗi mật khẩu đó.

## 2. Khi nào nên yêu cầu người dùng đặt lại mật khẩu?

Một chính sách hiện đại nên **ưu tiên reset dựa trên sự kiện và nguy cơ**, thay vì thay đổi định kỳ máy móc mà không có bằng chứng rủi ro. Các tổ chức có thể có nghĩa vụ đặc biệt theo ngành hoặc quy định; phải ghi rõ ngoại lệ và cơ sở áp dụng.

### Những tín hiệu có thể kích hoạt reset

1. **Xác nhận mật khẩu hoặc plaintext credential đã bị tiết lộ:** cần thay bí mật thực sự, không chỉ thay salt.
2. **Bằng chứng có căn cứ về chiếm quyền tài khoản** (*account takeover*): đăng nhập hoặc hành động trái phép, đổi kênh khôi phục bất thường hoặc phiên bị đánh cắp.
3. **Sự cố password hash bị sao chép:** đánh giá thuật toán, salt, work factor, phạm vi và khả năng dò đoán ngoại tuyến để quyết định reset bắt buộc hoặc biện pháp tương ứng.
4. **Phát hiện mật khẩu đang dùng nằm trong tập đã bị lộ:** có thể yêu cầu chọn mật khẩu mới theo chính sách đánh giá rủi ro, kể cả khi chưa có bằng chứng tài khoản đã bị chiếm.
5. **Reset do người dùng yêu cầu:** quên mật khẩu, mất quyền truy cập hoặc muốn thay mật khẩu vì nghi ngờ lộ.
6. **Tài khoản được tạo bằng mật khẩu tạm hợp lệ theo quy trình đặc thù:** yêu cầu đặt mật khẩu riêng ở lần sử dụng đầu tiên; không gửi plaintext mật khẩu tạm qua email một cách tùy tiện.
7. **Quản trị viên kích hoạt biện pháp bảo vệ có kiểm soát:** áp dụng cho nhóm tài khoản trong một sự cố được phê duyệt, có audit và thông báo.
8. **Phát hiện cơ chế lưu trữ lỗi thời:** nâng cấp hash hoặc reset tùy thực tế; riêng việc nâng tham số không luôn bắt buộc thay plaintext nếu không có nguy cơ mật khẩu đã lộ.

### Những lý do không nên tự động suy ra phải reset

- **Đã qua 30/60/90 ngày** mà không có tín hiệu rủi ro, nếu không bị một yêu cầu chuyên biệt ràng buộc.
- **Người dùng đăng nhập từ thiết bị mới** nhưng đã hoàn tất xác thực mạnh và không có tín hiệu bất thường khác.
- **Thư viện Argon2id/bcrypt được nâng cấp** nhưng vẫn có thể verify hash cũ và rehash sau xác thực hợp lệ.
- **Một yêu cầu reset được gửi tới email người dùng**, vì chính request đó có thể do đối thủ tạo ra nhằm quấy rối.
- **Có vài lần nhập mật khẩu sai**, vì có thể là gõ nhầm hoặc đối thủ cố tình khiến nạn nhân bị buộc đổi liên tục.
- **Tài khoản chưa bật MFA**, khi biện pháp thích hợp hơn là hỗ trợ bật MFA hoặc áp dụng chính sách xác thực bổ sung.

Không có quy tắc “mọi mật khẩu đều phải đổi định kỳ thì mới an toàn” cho mọi hoàn cảnh. Việc reset quá thường xuyên có thể dẫn tới chuỗi biến thể dễ dự đoán, làm gia tăng chi phí hỗ trợ và chặn người dùng hợp lệ.

## 3. Ma trận quyết định theo sự kiện và mức chắc chắn

| Sự kiện | Mức thông tin đã biết | Quyết định gợi ý | Không nên khẳng định |
|---|---|---|---|
| Mật khẩu **mới** bị chặn khi tạo do nằm trong tập mật khẩu đã lộ | Đầu vào vừa chọn thuộc tập rủi ro | Từ chối mật khẩu này tại form, đề nghị chọn khác | Tài khoản hiện tại chắc chắn bị xâm nhập |
| Mật khẩu **hiện tại** được phát hiện trong tập giá trị đã lộ | Giá trị không còn phù hợp | Yêu cầu hoặc ưu tiên thay mật khẩu theo policy | Hệ thống của ta chắc chắn bị rò rỉ |
| Có nhiều lần login thất bại | Có dấu hiệu thử đoán | Rate limit, phát hiện abuse, có thể step-up; chưa mặc định reset | Mật khẩu đã bị biết |
| Có bằng chứng login trái phép | Khả năng chiếm quyền đáng tin | Force reset, thu hồi phiên, điều tra MFA/email | Mọi dữ liệu đã bị đọc nếu chưa xác minh |
| Bị lộ bảng Argon2id/bcrypt/PBKDF2/scrypt hash | Có nguy cơ thử offline; độ lớn phụ thuộc tham số và mật khẩu | Phân tích nguy cơ và phạm vi, quyết định reset/rotation | Lộ hash đồng nghĩa lộ plaintext của tất cả người dùng |
| Xác nhận plaintext mật khẩu có thể bị truy cập | Rủi ro trực tiếp với bí mật gốc | Force reset và ứng phó phiên/MFA theo mức độ | Chỉ tăng work factor đã khôi phục bí mật |
| Chỉ cần tăng cost KDF từ chính sách cũ | Hash lưu trữ cần nâng cấp | Rehash khi verify đúng, hoặc reset có kiểm soát nếu không thể chuyển đổi | Mọi tài khoản phải chọn mật khẩu mới vì thuật toán được cập nhật |
| Người dùng nhấn “quên mật khẩu” | Có một yêu cầu reset, chưa xác minh chủ tài khoản | Gửi thử thách theo quota tới kênh hợp lệ, chưa thay credential | Người gửi request là chủ tài khoản |

**Một quyết định force reset phải có bằng chứng hoặc điều kiện chính sách đủ rõ**, có người/cơ chế chịu trách nhiệm và đường khiếu nại. Không nên để client tự gắn cờ “nguy cơ cao” rồi ép người khác reset hoặc gửi email vô hạn.

## 4. Các trạng thái chính sách cần được quản lý

Thay vì dùng duy nhất boolean `must_change_password` trong giao diện, hệ thống nên mô tả trạng thái đủ để các dịch vụ hiểu **quyền và điều kiện đang có hiệu lực**.

~~~text
account_security:
  account_id
  password_policy_version
  credential_version
  password_action_state
  password_action_reason_code
  password_action_created_at
  password_action_resolved_at
  session_security_epoch
  account_status

password_reset_challenge:
  challenge_id
  account_id
  purpose = "password-reset"
  token_digest
  issued_at
  expires_at
  consumed_at
  revoked_at
  challenge_version
~~~

Các trường này là **mô hình dữ liệu minh họa**, không phải DDL bắt buộc. `password_action_reason_code` nên là mã nội bộ có kiểm soát, không lưu plaintext mật khẩu hoặc chi tiết điều tra không cần thiết. `credential_version` là phiên bản bản ghi để xử lý cạnh tranh; nó **khác** phiên bản thuật toán password KDF và phiên bản chính sách.

### Vòng đời một yêu cầu reset bắt buộc

~~~mermaid
stateDiagram-v2
    [*] --> NORMAL: Credential hợp lệ theo policy
    NORMAL --> ROTATION_REQUIRED: Sự kiện rủi ro hoặc quy tắc hợp lệ
    ROTATION_REQUIRED --> RECOVERY_PENDING: Khởi tạo thử thách
    RECOVERY_PENDING --> ROTATION_REQUIRED: Token hết hạn / sai / bị hủy
    RECOVERY_PENDING --> NEW_CREDENTIAL_COMMITTED: Xác thực quyền + commit mật khẩu mới
    NEW_CREDENTIAL_COMMITTED --> SESSION_RECONCILIATION: Áp dụng thu hồi / xác thực lại
    SESSION_RECONCILIATION --> NORMAL: Đã hoàn tất chính sách
~~~

**Không nên xóa trạng thái force reset chỉ vì email thông báo được gửi.** Trạng thái phải được giải quyết khi hệ thống có bằng chứng rằng **credential mới đã commit** và các điều kiện khác của chính sách đã thực sự được thực thi.

### Phân quyền khi đang ở trạng thái phải reset

Tùy nguy cơ, ứng dụng có thể:

- Từ chối mọi đăng nhập bằng mật khẩu cũ và chỉ cung cấp đường khôi phục.
- Cho phép một **phiên giới hạn** chỉ để hoàn tất reset nếu đã chứng minh quyền phù hợp, không truy cập API nghiệp vụ.
- Yêu cầu step-up/recovery bổ sung đối với tài khoản quyền cao.
- Thu hồi các phiên/tokens cũ theo chính sách; không cấp quyền đầy đủ chỉ nhờ một cờ client cho biết đã đổi mật khẩu.

Điểm chung là **server phải thực thi trạng thái**, không dựa vào frontend tự chuyển hướng người dùng sang màn hình đổi mật khẩu.

## 5. Đường tự phục vụ khi người dùng quên mật khẩu

Một luồng self-service reset điển hình:

1. Người dùng gửi định danh tài khoản qua HTTPS.
2. Server kiểm tra rate limit, dữ liệu đầu vào và quyền phát hành thử thách.
3. Server trả **thông báo trung tính**, không xác nhận định danh có tài khoản hay không.
4. Nếu tài khoản hợp lệ, server tạo token CSPRNG đủ entropy, lưu digest/HMAC và TTL, gửi tới **kênh đã đăng ký theo policy**.
5. Người dùng mở link; GET không tự consume token, đổi mật khẩu hoặc cấp phiên đầy đủ.
6. Người dùng nhập mật khẩu mới trong trang chính thức; server kiểm tra token, chính sách mật khẩu và giới hạn tài nguyên.
7. Server tạo password hash mới với salt mới bằng KDF được phê duyệt.
8. Trong transaction ngắn, server **kiểm tra lại** token chưa hết hạn/chưa dùng/chưa bị thu hồi, consume token và thay credential nguyên tử.
9. Server thu hồi/điều chỉnh phiên, đánh dấu giải quyết force reset khi thích hợp, ghi audit và gửi thông báo an toàn.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant API as Reset API
    participant DB as Account/Challenge store
    participant MAIL as Kênh đã đăng ký
    participant KDF as Password KDF
    participant S as Session service

    U->>API: Yêu cầu reset qua TLS
    API->>API: Rate limit + phản hồi không liệt kê tài khoản
    API->>DB: Tạo challenge có purpose/TTL/single-use
    API->>MAIL: Xếp hàng thông báo theo quota
    API-->>U: Nếu đủ điều kiện sẽ nhận hướng dẫn
    U->>API: GET trang reset (không consume)
    API-->>U: Form chọn mật khẩu mới
    U->>API: POST token + password mới
    API->>DB: Kiểm tra token còn hạn và scope
    API->>API: Kiểm tra mật khẩu mới và giới hạn chi phí
    API->>KDF: Hash password mới với salt CSPRNG mới
    KDF-->>API: Encoded password hash
    API->>DB: Transaction: recheck token + consume + replace credential
    DB-->>API: Commit / conflict / expired
    alt Commit thành công
        API->>S: Áp dụng revocation / credential epoch
        API-->>U: Reset thành công theo policy
    else Không hợp lệ hoặc xung đột
        API-->>U: Hướng dẫn khôi phục an toàn
    end
~~~

**Reset token là quyền đặt một mật khẩu mới, không phải mật khẩu hoặc access token đăng nhập.** Nó không tự cho phép đổi email, vô hiệu MFA, xuất dữ liệu hoặc gọi API với quyền của tài khoản.

## 6. Thời hạn và việc sử dụng reset token

Thử thách khôi phục phải có **thời hạn đủ ngắn theo mô hình đe dọa nhưng vẫn phù hợp khả năng giao email và trải nghiệm người dùng**. Không có một TTL cố định phù hợp tất cả sản phẩm.

Một quy tắc rõ ràng:

\[
\operatorname{usable}=(t_{\mathrm{server}} < t_{\mathrm{expires}})
\land \neg\operatorname{consumed}
\land \neg\operatorname{revoked}
\land \operatorname{purposeValid}.
\]

Tại thời điểm `serverNow == expiresAt`, token **đã hết hạn** nếu chính sách xác định so sánh `now < expiresAt`. Đồng hồ và thời gian hết hạn do **server có thẩm quyền** kiểm soát, không tin thời gian browser hoặc giá trị `expires_at` do client gửi.

Ví dụ minh họa, **không phải thời hạn chuẩn bắt buộc**:

~~~text
issued_at  = 2026-11-29T10:00:00Z
expires_at = 2026-11-29T10:20:00Z

10:19:59Z -> có thể còn hiệu lực nếu chưa bị dùng/thu hồi
10:20:00Z -> hết hạn
10:20:01Z -> hết hạn
~~~

### Token nên được quản lý như thế nào?

- **Ngẫu nhiên mạnh:** CSPRNG, ví dụ 32 byte ngẫu nhiên mã hóa URL-safe, không tạo từ timestamp/email/account ID.
- **Đúng scope:** gắn với `account_id`, `purpose=password-reset`, policy/recovery case tương ứng.
- **Chỉ dùng một lần:** sau khi commit đặt password thành công thì không thể dùng lại, dù TTL chưa hết.
- **Thu hồi:** khi phát link mới theo chiến lược chỉ một token đang hoạt động, sau reset thành công hoặc khi có sự kiện bảo mật quan trọng.
- **Không lưu token thô trong database:** ưu tiên digest/HMAC của token ngẫu nhiên đủ entropy; bảo vệ log, URL, analytics, email và backup.
- **Giới hạn thử đoán:** mã OTP ngắn phải có số lần thử tối đa rất chặt; ngay cả token dài vẫn cần rate limit chống DoS.
- **Kiểm tra cuối:** xác nhận TTL và trạng thái token **lúc commit**, không chỉ khi mở GET hoặc trước khi chạy KDF.

Đối với token ngẫu nhiên đủ entropy, một digest như `SHA256(rawToken)` có thể phù hợp để tra cứu, với quyền truy cập và quy tắc bảo vệ thích hợp. **Điều này không có nghĩa SHA-256 trực tiếp phù hợp để lưu mật khẩu do con người chọn.** Mật khẩu có entropy thấp, cần password KDF chậm và salt riêng.

### Xử lý gửi lại token

Một cách làm rõ ràng là phát **token mới**, timestamp/TTL mới và **thu hồi token cũ** nếu chính sách cho một thử thách active. Nếu cho phép nhiều token chưa dùng cùng tồn tại, từng token phải giữ TTL riêng và tất cả token khác phải được vô hiệu sau một lần reset thành công.

**Không gia hạn cùng một token cũ vô hạn** bằng cách cộng TTL mỗi lần nhấn “gửi lại”. Đặt quota theo mục tiêu email, nguồn và toàn dịch vụ để không biến reset thành công cụ spam.

## 7. Quy tắc đối với mật khẩu mới

Sau khi quyền đặt lại đã được xác minh, hệ thống phải quyết định **mật khẩu mới có được chấp nhận hay không**. Chính sách cần dễ hiểu và hướng đến khả năng chống đoán.

### Những yêu cầu nên ưu tiên

1. **Độ dài tối thiểu hợp lý** theo loại tài khoản và khả năng hỗ trợ mật khẩu dài/passphrase của ứng dụng.
2. **Hỗ trợ mật khẩu dài** và trình quản lý mật khẩu; giới hạn byte đầu vào được đặt vì nhu cầu tài nguyên/thuật toán, không phải để ép mật khẩu ngắn.
3. **Từ chối mật khẩu nằm trong tập đã bị lộ hoặc quá phổ biến**, dùng nguồn kiểm tra an toàn và không gửi plaintext ra ngoài tùy tiện.
4. **Tránh mật khẩu cũ đã được xác định không an toàn**, đặc biệt nếu reset do sự cố lộ credential.
5. **Không cưỡng bức các quy tắc thành phần quá máy móc** như phải có đúng một chữ hoa, một số và một ký tự đặc biệt nếu chúng tạo các biến thể dễ đoán.
6. **Quy tắc Unicode/encoding nhất quán**, không tự động trim hoặc biến đổi ký tự ngoài chính sách đã công bố.
7. **Chính sách lưu trữ an toàn:** lưu duy nhất password hash tự mô tả với salt và cost; không lưu plaintext hoặc bản mã giải mã được.

### Không áp đặt quy tắc một cách mâu thuẫn

| Chính sách | Vấn đề có thể phát sinh | Cách tiếp cận hợp lý |
|---|---|---|
| “Bắt đổi mỗi 30 ngày” | Khuyến khích biến thể tuần tự và tăng support | Chỉ áp dụng khi có yêu cầu rõ; ưu tiên reset theo nguy cơ |
| “Mật khẩu phải có 1 ký tự đặc biệt” | Có thể không tăng nhiều độ khó thực tế | Ưu tiên độ dài, tính duy nhất và danh sách bị lộ |
| “Không được dán mật khẩu” | Làm khó trình quản lý mật khẩu | Cho phép paste/autofill ở các giao diện hợp lệ |
| “Giới hạn 12 ký tự” | Cản trở passphrase dài và mật khẩu tạo ngẫu nhiên | Hỗ trợ độ dài thích hợp và giới hạn byte hợp lý |
| “Hash mới khác hash cũ nên password chắc chắn đã đổi” | Salt mới tự làm hai hash khác nhau | Kiểm tra plaintext tương ứng theo policy trong ngữ cảnh bảo vệ |
| “Dùng bcrypt 72 ký tự là đủ” | Nhiều triển khai bcrypt chỉ xử lý **72 byte**, không phải ký tự | Xác định đúng byte/encoding và tránh cắt ngầm |
| “Từ chối mọi ký tự Unicode vì dễ quản lý” | Làm hạn chế khả năng đặt mật khẩu | Xử lý UTF-8/normalization có chủ đích, tương thích verify |

### Cách kiểm tra việc dùng lại mật khẩu

Không thể so sánh chuỗi hash cũ và mới để kết luận plaintext khác nhau vì **salt khác sẽ tạo hash khác**. Nếu cần từ chối đúng mật khẩu hiện tại:

~~~text
if passwordVerifier.verify(currentStoredHash, candidateNewPassword):
    reject("Hãy chọn mật khẩu khác mật khẩu hiện tại")
else:
    createNewPasswordHash(candidateNewPassword, freshSalt, currentPolicy)
~~~

Việc verify này tốn thêm một phép KDF và cần nằm trong giới hạn tài nguyên. Nếu luật cấm dùng lại nhiều mật khẩu cũ, có thể đánh giá lịch sử **password hash có salt riêng** theo một policy có giới hạn; không lưu lịch sử plaintext hay hash nhanh không salt. Với tài khoản có mật khẩu đã lộ, kiểm soát không dùng lại bí mật đã bị xâm phạm quan trọng hơn việc tạo hash mới cho **chính bí mật đó**.

## 8. Reset mật khẩu không được làm yếu MFA

Tài khoản có MFA cần một chính sách recovery tương xứng. Nếu đường login yêu cầu mật khẩu + MFA nhưng một link reset email có thể **đồng thời xóa mọi yếu tố MFA**, thì đường khôi phục trở thành lối đi vòng.

Quy tắc nên tách các quyền:

| Quyền | Có thể được cấp bằng điều kiện gì? | Không nên cho phép |
|---|---|---|
| Đặt mật khẩu mới | Token/reset flow đã xác minh đúng account/purpose và chính sách | Tự hủy MFA hoặc cấp full session khi chưa đủ yếu tố |
| Đăng ký lại MFA | Recovery MFA riêng với bằng chứng phù hợp, có thể step-up | Dựa chỉ vào biết ngày sinh hoặc caller ID |
| Đổi email khôi phục | Xác thực lại hoặc quy trình mất kênh cũ có assurance phù hợp | Chứng minh quyền tài khoản cũ bằng OTP gửi tới **email mới** vừa khai báo |
| Cấp phiên đầy đủ | Các yếu tố bắt buộc và account state đều hợp lệ | Token reset được dùng như access token hoặc MFA bypass |
| Thu hồi phiên | Quyền hệ thống đã kiểm tra và được audit | Client có thể thu hồi/khóa tài khoản khác tùy tiện |

### Với người dùng mất cả email và MFA

Không nên hứa rằng support có thể “khôi phục ngay” dựa trên thông tin cá nhân công khai. Một phương án an toàn có thể dùng recovery code phát từ trước, passkey/thiết bị dự phòng hoặc thẩm định tăng cường và phê duyệt độc lập cho tài khoản quyền cao.

Khi tất cả bằng chứng đều mất, đôi khi **không thể xác minh đủ chắc chắn để cấp lại quyền**. Chính sách phải giải thích cách khiếu nại/hỗ trợ và giới hạn của việc khôi phục, thay vì tạo một đường override bí mật khiến MFA chỉ có tác dụng trên màn hình đăng nhập.

## 9. Force reset phải được thực thi ở server và mọi đường đăng nhập

Một cờ yêu cầu reset ở database không tự bảo vệ tài khoản nếu API vẫn phát hành access token hoặc tiếp tục chấp nhận phiên cũ.

### Mô hình chính sách cho trạng thái reset

~~~text
PasswordAction = {
  NONE,
  CHANGE_RECOMMENDED,
  RESET_REQUIRED,
  ACCOUNT_RECOVERY_REVIEW
}
~~~

- `CHANGE_RECOMMENDED`: có thông điệp và đường đổi mật khẩu, có thể chưa chặn mọi quyền tùy mức rủi ro.
- `RESET_REQUIRED`: đường xác thực phải áp dụng hạn chế đã định trước khi cấp phiên/cho tiếp tục sử dụng.
- `ACCOUNT_RECOVERY_REVIEW`: sự kiện nguy cơ cao có thể cần kiểm tra thêm, thay vì tự gửi một link reset đủ mở tài khoản.

### Các điểm kiểm tra bắt buộc

1. **Login qua web/mobile/legacy API:** cùng tôn trọng trạng thái reset và MFA, không có endpoint cũ cấp token chỉ bằng password.
2. **Refresh token/session renewal:** không gia hạn quyền cũ sau khi policy yêu cầu revocation.
3. **API nghiệp vụ:** nếu mô hình yêu cầu từ chối phiên cũ, phải kiểm tra security epoch, session status hoặc cơ chế thu hồi tương đương.
4. **Recovery endpoint:** không cho token quá hạn/đã dùng giải quyết trạng thái reset.
5. **Đổi/đặt lại password:** chỉ chuyển trạng thái sang hoàn tất sau commit thành công và các điều kiện chính sách đã được xử lý.
6. **Admin override:** phải có phân quyền, lý do, phê duyệt khi cần và audit, không cho tùy ý xóa flag reset.

Không đơn thuần tin `mustReset=false` do client truyền. **Quyết định quyền được thực thi ở server** dựa trên bản ghi hiện hành và phiên bản bảo mật.

## 10. Password hashing khi reset: salt mới và work factor hiện hành

**Reset đúng luôn tạo password hash mới từ mật khẩu mới do người dùng cung cấp**, trừ trường hợp luồng đã được thiết kế đặc thù không dùng password nữa.

~~~text
Trước reset:
  stored = Argon2id(oldPassword, oldSalt, oldParameters)

Sau reset hợp lệ:
  newSalt = CSPRNG(...)
  stored = Argon2id(newPassword, newSalt, approvedCurrentParameters)
~~~

Những dòng này chỉ minh họa logic. Thực tế nên dùng API `hash` cấp cao tạo salt mới tự động và lưu chuỗi hash tự mô tả, thay vì tự ghép digest/salt hoặc viết SHA-256 trực tiếp.

| Thuật toán | Yêu cầu khi reset | Cần tránh |
|---|---|---|
| **Argon2id** | Salt mới, m/t/p đã benchmark và kiểm soát RAM/CPU | Cho client chọn tham số hoặc nhận cost cực lớn không giới hạn |
| **bcrypt** | Salt 128 bit mới do thư viện sinh, cost policy hiện hành | Bỏ qua giới hạn xử lý **72 byte** của nhiều triển khai |
| **scrypt** | Salt ngẫu nhiên mới, N/r/p và độ dài đầu ra được phê duyệt | Cạn bộ nhớ khi nhiều request reset song song |
| **PBKDF2-HMAC** | Salt ngẫu nhiên mới, PRF/iterations/dkLen phiên bản hóa | Dùng iterations cũ quá thấp hoặc SHA-256 trực tiếp |
| **MD5/SHA-1/SHA-256 trực tiếp** | **Không dùng làm password hash mới** | Tưởng rằng có MFA hoặc reset token mạnh là đủ chống offline cracking |

**Tăng cost và đổi salt không bảo đảm bảo vệ mật khẩu cũ đã bị lộ.** Nếu kẻ tấn công đã biết `oldPassword`, reset phải yêu cầu một **plaintext secret mới**, không chỉ rehash lại chuỗi cũ. Một bản sao hash trước đó đã bị lấy cắp cũng không biến mất khi tổ chức cập nhật database hiện tại.

### Tham số và khả năng chịu tải

Một đợt force reset diện rộng có thể đồng thời tạo nhiều phép KDF đắt đỏ. Nếu dùng Argon2id memory-hard, cần giới hạn số tác vụ đang chạy, hàng đợi hữu hạn và benchmark theo loại máy. **Không tự giảm work factor chỉ vì hệ thống đang bị quá tải**; điều đó có thể khiến những tài khoản vừa reset lại có hash yếu.

## 11. Giao dịch nguyên tử và chống race condition

Một token reset có thể được gửi đồng thời bởi hai tab, hoặc người dùng đổi mật khẩu ở thiết bị A trong khi request reset ở thiết bị B đang tạo hash. Nếu ứng dụng chỉ kiểm tra trạng thái bằng `SELECT` rồi ghi không điều kiện, có thể xảy ra:

- **Replay:** một token dùng nhiều lần để đặt các mật khẩu khác nhau.
- **Overwrite:** một reset cũ ghi đè mật khẩu vừa thay đổi qua luồng an toàn khác.
- **Thông báo sai:** người dùng nhận “reset thành công” dù credential chưa commit.
- **Mất đồng bộ phiên:** password đã thay nhưng session revocation hoặc reset-required state chưa được áp dụng.

### Một cách phối hợp bằng phiên bản credential và token

~~~text
function completePasswordReset(rawToken, newPassword, request):
    requireTLSAndValidInput(request)
    enforceResetRateLimits(request)
    validateTokenSyntaxAndSize(rawToken)

    challenge = loadChallengeByDigest(rawToken)
    if challenge is absent or wrongPurpose(challenge):
        return genericResetFailure()
    if challenge.consumed or challenge.revoked or serverNow() >= challenge.expiresAt:
        return genericResetFailure()

    validateNewPasswordPolicy(newPassword)
    withBoundedKdfPermit():
        replacementHash = passwordHasher.hash(
            encodeByCurrentPasswordPolicy(newPassword),
            approvedCurrentPolicy
        )  # Salt mới.

    begin short transaction
        # Recheck trong commit: quyền có thể hết hạn khi KDF đang chạy.
        claimed = consumeChallengeIf(
            challenge.id,
            purpose = "password-reset",
            notConsumed = true,
            notRevoked = true,
            expiresAtAfter = trustedTimeAtFinalCheck()
        )
        if not claimed:
            rollback
            return genericResetFailure()

        replacePasswordHashAndIncrementCredentialVersion(
            accountId = challenge.accountId,
            expectedAccountState = allowedStateForReset(challenge),
            newHash = replacementHash
        )
        invalidateOutstandingRecoveryChallenges(challenge.accountId)
        resolvePasswordResetRequirementIfConditionsMet(challenge.accountId)
        recordRevocationEpochAndAuditEvent(challenge.accountId)
        enqueueSecurityNoticeInOutbox(challenge.accountId)
    commit

    ensureSessionPolicyIsEnforced(challenge.accountId)
    return safeResetSuccessResponse()
~~~

Đây là **mã giả**, không phải API có thể sao chép vào production. Nếu bất kỳ cập nhật bắt buộc nào thất bại, transaction phải **rollback cả việc consume token và thay password hash**. Với những hệ thống tách database credential và session store, cần thiết kế rõ **thời điểm quyền cũ hết hiệu lực** và kiểm soát tính nhất quán giữa các dịch vụ.

**Không chạy Argon2id/scrypt/bcrypt/PBKDF2 trong transaction đang khóa dòng credential lâu**. Tính hash trước, sau đó dùng transaction ngắn có điều kiện cuối và chống xung đột. Nếu policy yêu cầu phát hiện việc credential đã đổi trong lúc xử lý, thêm điều kiện theo `credential_version` hoặc **reset/security epoch được ràng buộc lúc phát hành token**; mọi trường hợp thay credential cạnh tranh phải vô hiệu thử thách cũ theo quy tắc.

### Ví dụ SQL có điều kiện

~~~sql
-- Minh họa việc tăng credential_version sau khi quyền reset
-- đã được claim hợp lệ trong cùng transaction.
UPDATE account_credential
SET password_hash = :new_encoded_hash,
    credential_version = credential_version + 1,
    password_changed_at = :server_time
WHERE account_id = :account_id
  AND credential_version = :expected_version;
~~~

Nếu số dòng cập nhật là **0**, có xung đột hoặc trạng thái đã thay đổi. Không báo thành công và không ghi đè vô điều kiện. Với reset do chiếm quyền, có thể có chính sách đặc thù chấp nhận thay credential sau khi chứng minh lại danh tính, nhưng **quyết định đó phải rõ ràng và được thực thi**, không để race mặc định lựa chọn ai thắng.

## 12. Quản lý phiên và token sau reset

Reset mật khẩu là một sự kiện bảo mật, nhưng **thay password hash không tự động làm một session cookie hoặc refresh token đã cấp trở nên vô hiệu**.

| Đối tượng | Quyết định cần có trong chính sách |
|---|---|
| Phiên hiện tại của người dùng | Giữ lại sau reauth phù hợp, giới hạn quyền hoặc yêu cầu login lại? |
| Phiên trên thiết bị khác | Thu hồi theo sự cố và mức rủi ro, có hỗ trợ “đăng xuất mọi thiết bị”? |
| Refresh token và remember-me | Rotation/revocation khi credential_version/security_epoch thay đổi? |
| Access token tự chứa | API downstream kiểm tra trạng thái thu hồi/epoch hay chỉ chờ hết hạn? |
| Partial MFA/recovery sessions | Vô hiệu hóa khi password/MFA thay đổi? |
| Tài khoản quyền cao | Có yêu cầu step-up và thu hồi toàn bộ phiên rủi ro cao không? |

Nếu dùng `session_security_epoch`:

~~~text
account.session_security_epoch = 12
session.issue_epoch            = 11

API policy:
  nếu issue_epoch < account.session_security_epoch
  -> từ chối phiên / yêu cầu xác thực lại
~~~

Đây là mô hình minh họa. Nó chỉ có tác dụng nếu điểm kiểm tra token **thực sự đọc hoặc được đồng bộ** epoch/revocation. Một JWT có thể tiếp tục được chấp nhận tới khi hết hạn nếu không có cơ chế xác minh trạng thái mới.

### Reset không đương nhiên bỏ MFA

Quyền đặt mật khẩu mới chỉ nên giúp người dùng đặt mật khẩu mới. Nếu MFA đã được yêu cầu trước đó, cần **giữ yêu cầu MFA hoặc có quy trình khôi phục MFA riêng**. Không cấp phiên đầy đủ chỉ vì token reset vừa được sử dụng hợp lệ.

## 13. Chống account enumeration, spam và reset abuse

Endpoint “quên mật khẩu” thường cho phép người chưa đăng nhập gửi định danh account. Nếu response khác nhau rõ rệt:

~~~text
Email tồn tại   -> "Đã gửi link reset"
Email không tồn -> "Tài khoản không tồn tại"
~~~

đối thủ có thể dò danh sách người dùng. Một phản hồi trung tính hơn:

> Nếu địa chỉ này có tài khoản đủ điều kiện, chúng tôi sẽ gửi hướng dẫn đặt lại mật khẩu.

Thông điệp trung tính không đồng nghĩa gửi email đến mọi địa chỉ hoặc chạy password KDF để làm timing giống nhau. Cần phối hợp:

1. **Rate limit đa chiều** theo tài khoản/định danh mục tiêu, nguồn tin cậy, luồng, thiết bị khi phù hợp và quota toàn hệ thống.
2. **Resend cooldown/deduplication** để một đối thủ không thể làm ngập hộp thư nạn nhân.
3. **Giới hạn số lần thử token/OTP**, đặc biệt nếu dùng mã ngắn.
4. **Bảo vệ timing và phản hồi** giữa tài khoản có/không có thật, nhưng không tạo DoS bằng dummy KDF không giới hạn.
5. **GET link không có side effect**: email scanner có thể truy cập trước người dùng.
6. **Token không thể thay đổi account ID trên URL để áp dụng cho nạn nhân khác**: backend ràng buộc token với account/purpose.
7. **Audit hành vi abuse** mà không log plaintext password, raw token hoặc dữ liệu riêng tư không cần thiết.
8. **Không tự force reset chỉ vì đối thủ spam request**: quyết định bắt buộc reset cần bằng chứng/điều kiện policy đáng tin.

Người dùng trên cùng NAT hoặc trường học có thể chia sẻ IP; bot có thể phân tán qua nhiều IP. Vì thế không chỉ dựa IP hoặc khóa tài khoản vĩnh viễn vì request sai từ nguồn không đáng tin.

## 14. Mẫu quy tắc chính sách có thể triển khai

Thay vì viết “cần reset khi hệ thống thấy cần”, hãy mô tả từng quy tắc theo **điều kiện đầu vào, bằng chứng, quyết định, quyền người dùng và tiêu chí giải quyết**.

### Rule RP-01 — Mật khẩu người dùng vừa chọn nằm trong tập đã lộ

~~~text
WHEN:
  newPassword matches approved breached/common-password screening
THEN:
  reject chosen password before storing a credential
  show actionable, neutral guidance
DO NOT:
  assert that this account has already been compromised
~~~

### Rule RP-02 — Phát hiện mật khẩu đang dùng có nguy cơ đã bị lộ

~~~text
WHEN:
  current password is assessed unsafe under approved evidence policy
THEN:
  set password rotation state according to risk tier
  notify via trusted channel
  enforce new password not equal to compromised secret
  consider active sessions/MFA exposure
DO NOT:
  treat rehash of same plaintext as sufficient by itself
~~~

### Rule RP-03 — Xác nhận hoặc nghi ngờ có căn cứ về chiếm quyền

~~~text
WHEN:
  credible account takeover or high-risk credential exposure is confirmed
THEN:
  protect access immediately according to incident policy
  require authorized recovery/reset before full access
  revoke or invalidate affected sessions
  review recovery email and MFA changes
  preserve audit evidence without secrets
DO NOT:
  assume a password reset alone removes stolen sessions
~~~

### Rule RP-04 — Người dùng quên mật khẩu

~~~text
WHEN:
  unauthenticated reset request is received
THEN:
  respond without account enumeration
  issue scoped, random, expiring, single-use challenge if eligible
  enforce per-target/source/global rate limits
  require proof before changing credential
DO NOT:
  reveal whether an identifier has an account
  accept a new email/phone as proof of ownership by itself
~~~

### Rule RP-05 — Nâng cấp thuật toán/chi phí KDF

~~~text
WHEN:
  stored hash is valid but has legacy parameters
THEN:
  verify with stored algorithm/salt/cost
  rehash with fresh salt and current policy after approved verification
  use conditional update to prevent overwriting a newer credential
DO NOT:
  force plaintext password change solely due to a cost update,
  unless a separate risk or regulation requires it
~~~

Những rule này cần có **version, owner, thời điểm hiệu lực, danh sách ngoại lệ được phê duyệt và đường audit**. Khi policy đổi, không nên để ứng dụng web, mobile, API legacy và support diễn giải mỗi nơi một cách.

## 15. Ví dụ triển khai chính sách kiểm tra mật khẩu mới

Mã giả sau chỉ minh họa lớp **quyết định chính sách**, không thay API password hashing chuẩn:

~~~text
function evaluateNewPassword(candidate, accountContext, resetReason):
    requireAppropriateByteAndLengthBounds(candidate)

    if matchesApprovedBreachedPasswordDataset(candidate):
        return Reject("Chọn mật khẩu khác, duy nhất và khó đoán")

    if violatesDocumentedPasswordLengthPolicy(candidate):
        return Reject("Mật khẩu chưa đáp ứng yêu cầu độ dài")

    if resetReason.requiresDifferentPlaintextSecret:
        # Chỉ kiểm tra nếu có thể xác minh an toàn theo credential hiện tại
        # hoặc lịch sử được phép lưu; giới hạn số phép KDF.
        if passwordVerifier.verify(
            accountContext.currentHash,
            candidate
        ):
            return Reject("Mật khẩu mới không được trùng mật khẩu hiện tại")

    return Accept()

function saveNewPasswordAfterAuthorizedReset(account, candidate, proof):
    requireAuthorizedRecoveryProof(proof, account)
    requireAccept(evaluateNewPassword(
        candidate, account, proof.resetReason
    ))
    withBoundedKdfPermit():
        encoded = approvedPasswordHasher.hash(
            candidate,
            approvedCurrentPolicy
        ) # Thư viện sinh salt CSPRNG mới.
    atomicConsumeProofAndCommitCredential(account, proof, encoded)
    enforceSessionAndSecurityEpochPolicy(account)
~~~

**Các kiểm tra trước hash không được làm lộ bí mật** qua log hoặc API bên ngoài. Nếu dùng một tập mật khẩu bị lộ bên thứ ba, phải đánh giá giao thức hạn chế tiết lộ hoặc dùng dữ liệu cục bộ; không gửi plaintext mật khẩu ra dịch vụ tùy tiện. Nếu kết quả kiểm tra không có trong tập bị lộ, điều đó **không chứng minh** mật khẩu chắc chắn chưa từng bị tiết lộ.

### Định dạng hash và tham số đang dùng

Không nên lưu chỉ một digest không rõ nguồn:

~~~text
SAI:
  password_hash = SHA256(newPassword)

ĐÚNG theo mô hình:
  password_hash = passwordHasher.hash(newPassword)
  # Ví dụ hash Argon2id dạng PHC tự chứa thuật toán,
  # version, m/t/p, salt và digest.
~~~

Khi đăng nhập, `passwordHasher.verify(storedHash, candidate)` phải dùng chính salt và cost của bản ghi đã lưu; **không sinh salt mới trong bước verify**. Chỉ khi thực sự tạo credential thay thế mới sinh salt mới.

## 16. Tình huống thực hành

### Tình huống A — Mọi tài khoản bị buộc đổi mật khẩu theo lịch

Doanh nghiệp bắt tất cả người dùng đổi mật khẩu mỗi 30 ngày mà không xét loại tài khoản, sự cố hay độ an toàn mật khẩu.

**Phân tích:** Quy tắc có thể tăng gánh nặng và thúc đẩy biến thể dễ đoán. Nên xem lại yêu cầu tuân thủ cụ thể; nếu không có nghĩa vụ bắt buộc, ưu tiên mật khẩu dài/duy nhất, kiểm tra mật khẩu đã lộ, MFA, giám sát rủi ro và reset khi có sự kiện đáng tin.

### Tình huống B — Admin gửi “reset” cho một người dùng rồi xem như đã đổi

Một quản trị viên nhấn nút gửi email và hệ thống lập tức xóa cờ `RESET_REQUIRED`, dù người dùng chưa đặt mật khẩu mới.

**Phân tích:** Gửi thông báo hoặc phát token **không đồng nghĩa** credential đã thay. Trạng thái reset chỉ được giải quyết khi thao tác đặt password mới commit và các điều kiện chính sách tương ứng hoàn tất. Quyền admin phải được audit và có hạn mức chống quấy rối.

### Tình huống C — Token reset đã hết hạn lúc người dùng gửi form

Link còn hạn lúc mở trang nhưng hết hạn sau khi người dùng nhập mật khẩu mới, ngay trước khi backend commit.

**Phân tích:** Server phải recheck TTL và unused/revoked state ở transaction cuối. Không được dựa vào kiểm tra khi GET hoặc đồng hồ UI. Nếu hết hạn, hướng dẫn xin token mới theo quota và **không thay credential**.

### Tình huống D — Reset mật khẩu đồng thời ở hai thiết bị

Hai request cùng dùng một token để đặt hai mật khẩu khác nhau, hoặc một request reset trùng lúc người dùng đổi mật khẩu trong phiên cũ.

**Phân tích:** Token phải được consume nguyên tử, cập nhật credential dùng version/CAS, xử lý conflict không ghi đè mù. Nếu chưa commit thành công, không trả thông báo “đã đổi”.

### Tình huống E — Quản trị viên ép reset hàng nghìn tài khoản sau lộ database

Hệ thống xác nhận bản sao password hash cũ có thể đã bị truy cập. Nhiều người reset cùng lúc khiến CPU/RAM quá tải.

**Phân tích:** Không dùng SHA-256 trực tiếp hoặc hạ cost Argon2id để tăng throughput. Cần ưu tiên theo nguy cơ, giới hạn KDF đồng thời, hàng đợi hữu hạn, scale trong ngân sách và có thông báo chính xác theo bằng chứng. Nếu hash cũ đã bị lộ, không cho rằng rehash cùng plaintext xóa được dữ liệu trong tay đối thủ.

### Tình huống F — Reset password tự động vô hiệu MFA

Tài khoản dùng MFA bắt buộc. Link reset qua email cho phép đặt password mới đồng thời xóa mọi yếu tố MFA, rồi tạo session có quyền đầy đủ.

**Phân tích:** Reset password và reset MFA có phạm vi quyền khác nhau. Cần giữ/chứng minh lại yếu tố bắt buộc hoặc dùng luồng recovery MFA riêng có mức tin cậy phù hợp, không cấp full session trước khi hoàn tất xác thực.

### Tình huống G — Mật khẩu được “đổi” nhưng chỉ khác hash

Người dùng nhập lại đúng mật khẩu trước đó. Do thư viện sinh salt mới, chuỗi hash mới khác chuỗi hash cũ nên hệ thống đánh dấu hoàn tất yêu cầu thay bí mật.

**Phân tích:** Salt khác làm hash khác, nhưng **plaintext có thể giống hệt**. Khi reset bắt buộc vì lộ mật khẩu, cần áp dụng quy tắc không dùng lại bí mật đó, không dựa vào so sánh hai hash có salt khác nhau.

### Tình huống H — Kẻ tấn công spam request reset cho email nạn nhân

Mỗi request tạo một link mới và email mới, đồng thời hệ thống tự đặt `RESET_REQUIRED` cho tài khoản mục tiêu.

**Phân tích:** Đây là đường quấy rối và DoS. Request công khai chỉ được **khởi tạo thử thách** theo quota, không tự chứng minh nạn nhân đã gặp sự cố. Phải giới hạn resend, xử lý idempotency và chỉ force reset từ tín hiệu/chính sách đáng tin.

### Tình huống I — Đổi KDF từ PBKDF2 sang Argon2id

Nhóm hệ thống muốn bắt mọi người đổi mật khẩu ngay vì hash cũ cần nâng cấp, dù không có bằng chứng plaintext bị lộ và thư viện vẫn verify PBKDF2 an toàn trong giai đoạn chuyển tiếp.

**Phân tích:** Có thể rehash khi người dùng xác minh thành công và đủ điều kiện, với salt mới và Argon2id policy, hoặc dùng reset có kiểm soát nếu di trú không thể hoàn thành theo yêu cầu. **Nâng cấp định dạng/chi phí** khác với yêu cầu **chọn plaintext khác**.

### Tình huống J — Người dùng không còn quyền truy cập email cũ

Người gọi nói đã mất email nên đề nghị support gửi reset token tới địa chỉ mới họ vừa cung cấp, kèm ảnh giấy tờ đơn giản.

**Phân tích:** Email mới chỉ chứng minh người yêu cầu kiểm soát kênh mới. Phải dùng phương thức recovery đã đăng ký trước hoặc thẩm định tăng cường có chính sách, không để support bỏ MFA/đổi kênh bằng thông tin dễ giả mạo.

## 17. Bộ kiểm thử nghiệm thu cho quy tắc reset

| Ca kiểm thử | Hành vi mong đợi |
|---|---|
| Người dùng yêu cầu reset cho account có/không tồn tại | Phản hồi trung tính và rate limit, không dễ liệt kê tài khoản |
| Một bên thứ ba yêu cầu reset cho nạn nhân | Không tự thay credential hoặc force reset chỉ vì request |
| Token hợp lệ chưa hết hạn | Có thể dùng **một lần** khi quyền và trạng thái account hợp lệ |
| `serverNow == expiresAt` hoặc đã quá hạn | Token bị từ chối, không cập nhật password hash |
| Trang reset được mở trước hạn, POST sau hạn | Từ chối tại commit, không tin đồng hồ client |
| Token đã consumed/revoked/sai purpose | Từ chối an toàn và có giới hạn thử |
| Hai request reset cùng token đồng thời | Chỉ tối đa một commit thành công |
| Reset xung đột với đổi mật khẩu hoặc rehash | Không ghi đè credential mới hơn, xử lý CAS đúng |
| Đã phát email reset nhưng chưa đổi password | `RESET_REQUIRED` không được tự xóa |
| Password mới bằng password bị lộ | Từ chối nếu policy yêu cầu bí mật mới |
| Password mới nằm trong tập đã lộ/phổ biến | Chặn theo policy mà không gửi plaintext tùy tiện |
| Password mới dài và chứa Unicode hợp lệ | Được xử lý nhất quán theo encoding/giới hạn byte |
| bcrypt gặp mật khẩu vượt 72 byte | Không cắt ngầm hoặc chấp nhận sai do truncation |
| Reset password có MFA bắt buộc | Không tự vô hiệu MFA hoặc cấp session đầy đủ |
| Tài khoản quyền cao hoặc bị điều tra ATO | Quy trình xác thực/recovery đúng mức, không bỏ qua review |
| Hash mới sau reset | KDF được phê duyệt, salt mới, cost hiện hành, verify mật khẩu mới đúng |
| Tài khoản legacy với hash yếu | Reset tạo credential mới đúng policy, không tiếp tục tạo hash cũ |
| Reset thành công và còn refresh token cũ | Áp dụng revocation/epoch theo policy ở mọi điểm chấp nhận token |
| KDF pool quá tải do reset hàng loạt | Giới hạn tài nguyên, queue hữu hạn, không hạ work factor |
| Email resend bị spam | Cooldown/quota/deduplication hoạt động; không gửi vô hạn |
| Email scanner tự mở GET | Không consume token, không đổi credential |
| Provider email chỉ báo accepted | Không coi là đã delivered/actioned/đổi mật khẩu |
| DB lỗi sau khi claim token | Transaction rollback, không báo reset thành công |
| Client cố gửi TTL/algorithm/cost riêng | Không override được chính sách server |
| KMS/pepper lỗi nếu có | Fail closed, không bỏ pepper hay dùng fallback yếu |
| Log/analytics/ticket support | Không có plaintext password, OTP, raw token, pepper hoặc hash nhạy cảm không cần thiết |
| Policy version thay đổi khi reset đang xử lý | Quy tắc được phiên bản hóa; quyết định cuối không bị nâng/hạ quyền ngoài ý muốn |
| Người dùng thật bị chặn do mất kênh | Có đường recovery/escalation tương xứng, không có bypass tùy tiện |

Kiểm thử không chỉ xác minh một email được gửi hay hai hash khác nhau. Phải chứng minh **đúng người được cấp quyền**, **đúng mật khẩu mới được lưu**, **token không thể replay**, **phiên cũ được xử lý** và **các đường đăng nhập đều thực thi trạng thái reset**. Dùng đồng hồ giả lập để kiểm tra biên TTL và thử nghiệm đồng thời ở database, không chỉ gọi API một lần trong môi trường phát triển.

## 18. Những lỗi thiết kế cần tránh

| Sai lầm | Vì sao nguy hiểm | Điều chỉnh |
|---|---|---|
| Bắt đổi mật khẩu định kỳ cho mọi người mà không xét nguy cơ | Tăng gánh nặng, khuyến khích mẫu mật khẩu đoán được | Ưu tiên thay khi có bằng chứng sự cố hoặc ràng buộc rõ |
| Dùng câu hỏi bảo mật dễ biết thay cho quyền khôi phục | Dễ bị social engineering/data breach | Recovery code/passkey hoặc xác minh tăng cường theo policy |
| Gửi plaintext password tạm qua email | Lộ credential trong hộp thư, forwarding và log | Token scope hẹp, TTL/single-use để người dùng tự đặt mật khẩu |
| Gửi email reset xong tự xóa cờ bắt buộc reset | Tài khoản vẫn dùng được mật khẩu cũ | Chỉ giải quyết sau commit theo policy |
| Token dùng nhiều lần hoặc gia hạn mãi | Replay và mở rộng cửa sổ chiếm quyền | Token mới, TTL, consume nguyên tử, revoke |
| Reset đồng thời không có CAS | Ghi đè credential vừa thay | Cập nhật có điều kiện, version/transaction |
| Rehash same password rồi coi là đã đổi bí mật bị lộ | Đối thủ có thể đã biết plaintext | Bắt dùng mật khẩu **khác**, duy nhất, an toàn |
| Hash mật khẩu mới bằng MD5/SHA-1/SHA-256 trực tiếp | Dò đoán offline quá nhanh | Argon2id/bcrypt/scrypt/PBKDF2 với salt/cost phù hợp |
| Reset qua email tự động tắt MFA | Đường bypass yếu tố thứ hai | Tách quyền reset password và MFA recovery |
| Chỉ redirect frontend khi force reset | API/token cũ vẫn sử dụng được | Enforce chính sách ở backend và các điểm tiêu thụ token |
| Đổi salt lúc verify trước khi người dùng nhập đúng | Hash không khớp với bản ghi | Verify với hash/salt/cost đã lưu, salt mới chỉ khi tạo hash |
| Bỏ qua byte length/Unicode | Có thể gây lỗi xác minh hoặc bcrypt truncation | Chính sách encoding rõ, giới hạn thực tế |
| Server chạy KDF không giới hạn khi reset hàng loạt | CPU/RAM bị làm cạn | Admission control, KDF semaphore, queue hữu hạn |
| Lộ có/không có account qua phản hồi | Account enumeration | Thông điệp trung tính và kiểm soát timing/rate limit |

## 19. Checklist triển khai chính sách reset

- [ ] Phân biệt rõ đổi mật khẩu, đặt lại, forced reset, rehash và khôi phục MFA/email.
- [ ] Reset bắt buộc được kích hoạt bởi sự kiện/chính sách đủ căn cứ, không tự động do một request ẩn danh.
- [ ] Không áp dụng thay mật khẩu định kỳ tùy tiện khi không có nghĩa vụ hoặc lý do rủi ro tương xứng.
- [ ] Có bảng rule có version/owner/audit, quy định mức bằng chứng và hành vi từng trạng thái.
- [ ] Luồng reset không tiết lộ tài khoản có tồn tại hay không; có rate limit theo nguồn/mục tiêu/tổng dịch vụ.
- [ ] Token khôi phục được sinh bằng CSPRNG, có account/purpose binding, TTL, single-use và lưu digest/HMAC thích hợp.
- [ ] GET link không consume token; POST hoàn tất kiểm tra lại quyền và TTL tại transaction cuối.
- [ ] Resend có quota/cooldown; chính sách token active và việc thu hồi token cũ được ghi rõ.
- [ ] Người dùng được hướng dẫn chọn mật khẩu dài, duy nhất, không thuộc tập mật khẩu đã lộ; hỗ trợ password manager.
- [ ] Nếu reset vì mật khẩu đã bị lộ, hệ thống yêu cầu **bí mật mới**, không coi rehash cùng plaintext là đã xử lý xong.
- [ ] Hash mới dùng Argon2id/bcrypt/scrypt/PBKDF2 được phê duyệt, **salt CSPRNG mới** và work factor benchmark.
- [ ] Không lưu plaintext, không dùng mã hóa giải mã được làm kho password, không log raw token/pepper/OTP.
- [ ] Có cơ chế version/CAS và transaction nguyên tử khi consume token và cập nhật credential.
- [ ] Có chính sách xử lý session, refresh token, credential/security epoch và khả năng thu hồi tại downstream.
- [ ] Reset password không tự cấp quyền đổi email, hủy MFA hoặc bypass xác thực đầy đủ.
- [ ] Support có quyền tối thiểu, quy trình thẩm định khi mất mọi yếu tố và audit cho override rủi ro cao.
- [ ] Có giới hạn CPU/RAM cho password KDF và không hạ cost khi nhiều người reset cùng lúc.
- [ ] Thông báo người dùng đúng bằng chứng và trạng thái thực thi, không nói “đã đổi” chỉ vì email được gửi.
- [ ] Đã kiểm thử token expiry/replay, concurrency, legacy KDF, Unicode, provider/KMS lỗi và khả năng chống enumeration.
- [ ] Có quy trình xử lý tài khoản không thể phục hồi, hỗ trợ người dùng hợp lệ và rà soát false positive.

**Kết luận:** **Quy tắc reset mật khẩu** phải trả lời được **khi nào cần đổi bí mật, ai có quyền thực hiện, token hợp lệ tới đâu, mật khẩu mới có được chấp nhận và quyền truy cập cũ bị xử lý thế nào**. Không nên ép mọi người đổi định kỳ chỉ để có dấu hiệu “đã nâng bảo mật”, cũng không được dùng một link email không kiểm soát để bỏ qua MFA. Khi reset hợp lệ, server phải tạo **password hash mới bằng KDF chuyên dụng với salt ngẫu nhiên và chi phí được phê duyệt**, consume token nguyên tử, kiểm soát phiên và ghi audit. **Chính sách reset tốt gắn bằng chứng rủi ro với hành động bảo vệ thật**, đồng thời duy trì một đường khôi phục an toàn và khả dụng cho người dùng hợp lệ.
