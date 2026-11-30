# Credential rotation: thay mới thông tin xác thực an toàn

Một tổ chức phát hiện mật khẩu của một nhóm người dùng có thể đã bị lộ. Đội vận hành cần thay đổi credential, thu hồi phiên đăng nhập, cập nhật khóa pepper và bảo đảm người dùng lấy lại quyền truy cập an toàn. Nếu chỉ chạy một câu SQL thay chuỗi hash hoặc yêu cầu mọi người đổi mật khẩu ngay lập tức mà không có kế hoạch, hệ thống có thể làm hỏng verifier, khóa nhầm tài khoản hoặc tạo ra một luồng reset dễ bị chiếm dụng.

**Credential rotation** là quá trình thay mới một thông tin xác thực hoặc bí mật được dùng để chứng minh danh tính, giới hạn thời gian credential cũ còn hiệu lực và kiểm soát việc chuyển đổi giữa các phiên bản. Trong hệ thống password hashing, cần phân biệt rõ **đổi mật khẩu**, **rehash verifier**, **xoay pepper**, **xoay session/refresh token**, **xoay API key** và **xoay khóa mã hóa dữ liệu**. Chúng có liên quan nhưng không phải cùng một thao tác.

Module **Security Cryptography Password Hashing** hướng dẫn lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, work factor, nâng cấp hash và bảo vệ luồng đăng nhập. Bài **“Credential rotation”** thuộc chương **Account security**, tập trung vào cách thay credential có kiểm soát mà vẫn bảo toàn khả năng xác minh, quản lý phiên và khôi phục tài khoản.

Nguyên tắc cốt lõi: **không thể biến một password hash một chiều thành verifier mới của cùng mật khẩu nếu không có lại mật khẩu gốc**. Hãy dùng rehash-on-login khi người dùng cung cấp mật khẩu đúng, hoặc recovery có xác thực để đặt mật khẩu mới. Với pepper và các loại token, phải có kế hoạch riêng cho key version, thời gian overlap, revoke, audit và rollback.

## 1. Credential là gì?

Credential là dữ liệu hoặc yếu tố được dùng để chứng minh một chủ thể có quyền truy cập. Trong một hệ thống có password authentication, nhiều loại credential có thể cùng tồn tại:

| Credential | Vai trò | Ví dụ | Cách lưu/quản lý thường gặp |
| --- | --- | --- | --- |
| **Mật khẩu** | Bí mật người dùng biết | Passphrase | Không lưu plaintext; lưu password verifier bằng KDF |
| **Password verifier** | Dữ liệu để xác minh ứng viên mật khẩu | Argon2id PHC string, bcrypt string | CSDL credential, salt/cost tự mô tả |
| **Pepper** | Bí mật bổ sung ngoài CSDL | HMAC key trong KMS/HSM | Secret manager/HSM, có key version |
| **Session token** | Chứng minh phiên đã xác thực | Opaque cookie token | Token ngẫu nhiên; thường lưu digest/hash để tra cứu |
| **Refresh token** | Cấp access token mới | Opaque refresh token | Rotation khi sử dụng, phát hiện reuse, revoke family |
| **API key** | Cho phép ứng dụng/service gọi API | Secret key có prefix và secret | Lưu digest, scope, owner, expiration và trạng thái |
| **MFA factor** | Yếu tố xác thực bổ sung | TOTP seed, passkey credential | Lưu và bảo vệ theo giao thức; không đưa vào password hash |
| **Khóa mã hóa dữ liệu** | Bảo vệ dữ liệu at rest/in transit | DEK/KEK | KMS/HSM, key hierarchy và quy trình rotation riêng |

**Password verifier không phải mật khẩu**, và session token cũng không phải password hash. Nếu dùng cùng một cơ chế rotation cho mọi loại credential, có thể dẫn tới sai lầm như “rehash session token bằng Argon2id” hoặc “đổi pepper bằng cách đổi prefix trong PHC”.

## 2. Phân biệt các thao tác rotation

| Thao tác | Điều gì thay đổi? | Cần biết mật khẩu bản rõ? | Tác động tới phiên |
| --- | --- | --- | --- |
| **Password change** | Người dùng chọn mật khẩu mới; tạo verifier mới | Có mật khẩu mới; thường xác minh mật khẩu hiện tại hoặc step-up | Thường tăng credential version và revoke phiên theo policy |
| **Password reset** | Đặt lại mật khẩu sau recovery | Không cần mật khẩu cũ; cần xác minh quyền recovery | Thường thu hồi phiên và reset token cũ |
| **Verifier rehash** | Cùng mật khẩu, thuật toán/cost/salt mới | **Có**, thường từ lần login đúng | Có thể giữ phiên hiện tại nếu policy cho phép; cần CAS/version |
| **Pepper rotation** | Thay key bí mật bổ sung | Phụ thuộc cách pepper được dùng; nhiều thiết kế cần password lúc verify/reset | Không nhất thiết đổi session, trừ khi có sự cố lộ key |
| **Session rotation** | Thay session ID/token | Không cần mật khẩu nếu phiên còn hợp lệ | Token cũ bị vô hiệu hóa hoặc chuyển trạng thái |
| **Refresh token rotation** | Mỗi lần dùng phát token mới | Không cần mật khẩu ở mỗi lần refresh | Token cũ bị đánh dấu đã dùng; reuse có thể revoke cả family |
| **API key rotation** | Cấp key mới, overlap rồi revoke key cũ | Không | Ảnh hưởng client/service dùng API key |
| **Encryption key rotation** | Thay khóa mã hóa dữ liệu | Không nhất thiết | Không trực tiếp thay password verifier hoặc phiên |

### Ba khái niệm không được đánh đồng

1. **Rehash** không đổi mật khẩu người dùng. Nó thay cách biểu diễn verifier của cùng một mật khẩu sau khi ứng dụng đã xác minh đúng.
2. **Password change/reset** thay bí mật mà người dùng dùng để đăng nhập.
3. **Pepper rotation** thay một khóa bổ sung của hệ thống. Khả năng xoay mà không cần người dùng đăng nhập phụ thuộc cấu trúc pepper cụ thể; không thể giả định luôn làm được.

## 3. Khi nào nên yêu cầu người dùng đổi mật khẩu?

Không nên buộc người dùng thay mật khẩu theo một chu kỳ tùy tiện nếu không có bằng chứng hoặc yêu cầu rủi ro cụ thể. Việc đổi thường xuyên có thể khiến người dùng chọn mật khẩu dễ đoán, thêm số thứ tự hoặc tái sử dụng bí mật cũ.

Những tình huống có cơ sở để yêu cầu thay mật khẩu:

- Có bằng chứng hoặc nghi ngờ đáng tin cậy rằng mật khẩu bị lộ.
- Phát hiện credential stuffing hoặc đăng nhập trái phép có liên quan.
- Một hệ thống lưu mật khẩu sai cách và cần xử lý rủi ro.
- Người dùng báo mật khẩu bị lộ hoặc thiết bị/kênh khôi phục bị chiếm.
- Tổ chức có yêu cầu pháp lý/chính sách đã được phê duyệt cho một nhóm cụ thể.
- Tài khoản dùng verifier legacy quá yếu và đến hạn ngừng hỗ trợ.

**Tăng work factor hoặc đổi thư viện không tự động yêu cầu người dùng đổi mật khẩu.** Nếu người dùng đăng nhập thành công bằng mật khẩu hiện tại, ứng dụng có thể rehash verifier từ candidate đó. Nếu password đã bị lộ, rehash chỉ bảo vệ bản ghi mới tốt hơn; nó **không làm cho bí mật đã bị đối thủ biết trở nên bí mật lại**. Trong trường hợp đó phải thay mật khẩu và đánh giá việc thu hồi phiên.

## 4. Password change: đổi mật khẩu khi người dùng còn đăng nhập

Luồng đổi mật khẩu thường cần xác minh lại người dùng trước khi thay credential. Với tài khoản có MFA, policy có thể yêu cầu **step-up authentication** hoặc xác minh yếu tố bổ sung.

Một quy trình điển hình:

1. Người dùng gửi yêu cầu đổi mật khẩu qua HTTPS.
2. Kiểm tra session hợp lệ, CSRF protection và trạng thái account.
3. Yêu cầu mật khẩu hiện tại hoặc step-up/MFA theo policy.
4. Kiểm tra mật khẩu mới theo chính sách độ dài, blocklist mật khẩu bị lộ và giới hạn byte.
5. Tạo verifier mới bằng Argon2id hoặc password KDF được phê duyệt, salt CSPRNG riêng.
6. Trong transaction, cập nhật verifier và tăng credential_version.
7. Thu hồi hoặc xoay các phiên theo policy; ghi audit event không chứa bí mật.
8. Thông báo thay đổi qua kênh liên hệ đã xác minh; không gửi mật khẩu mới.

### Không làm lộ mật khẩu trong quá trình đổi

- Không đưa password cũ/mới vào log, trace, analytics hoặc error report.
- Không ghi mật khẩu vào queue để hash sau.
- Không gửi mật khẩu mới trong email hoặc tin nhắn thông báo.
- Không tự trim, lowercase, bỏ dấu hoặc cắt password.
- Không dùng password mới làm session token hay reset token.
- Không lưu password tạm thời trong cache phân tán để một worker khác xử lý.

**Đổi mật khẩu phải là một thao tác nguyên tử ở tầng credential**: nếu cập nhật verifier thành công nhưng tăng version/revoke state thất bại theo thiết kế, hệ thống có thể để lại trạng thái không nhất quán. Dùng transaction và cơ chế outbox cho các tác vụ phụ thuộc khi phù hợp.

## 5. Password reset: recovery là một đường xác thực

Reset mật khẩu dành cho người dùng không còn nhớ mật khẩu hiện tại hoặc phải thay mật khẩu do sự cố. Nó không phải form nhập email rồi cho đổi ngay.

Một luồng reset an toàn thường gồm:

1. Người dùng yêu cầu khôi phục.
2. API trả thông điệp chung, không tiết lộ email/account có tồn tại.
3. Hệ thống tạo reset token bằng CSPRNG với entropy cao, gắn account và mục đích.
4. Lưu digest token thay vì token bản rõ; đặt TTL ngắn, một lần sử dụng và trạng thái revoke.
5. Gửi link tới kênh khôi phục đã xác minh; cố định domain và route, dùng HTTPS.
6. GET chỉ hiển thị trang; không tiêu thụ token vì email scanner có thể mở link tự động.
7. POST xác nhận token, kiểm tra hạn, trạng thái, account và mật khẩu mới.
8. Trong transaction, đổi verifier, tăng credential_version, đánh dấu token đã dùng và tạo sự kiện revoke session.
9. Thu hồi các reset token khác và phiên cũ theo policy; thông báo thay đổi bảo mật.

**Reset token là bearer credential**: ai có token hợp lệ có thể sử dụng nó. Không ghi token vào log, referrer, analytics, trace hoặc URL được chuyển tiếp sang domain bên thứ ba. Nếu token xuất hiện trong URL, cấu hình Referrer-Policy, không tải tài nguyên bên thứ ba trên trang reset và đổi token lấy phiên reset giới hạn quyền một cách an toàn.

### Không bỏ MFA chỉ vì người dùng quên password

Nếu tài khoản có MFA, recovery cần xét cả rủi ro mất yếu tố MFA. Một email khôi phục đơn lẻ không mặc nhiên có mức đảm bảo tương đương mật khẩu + MFA. Thiết kế recovery phải có quy trình riêng cho mất thiết bị, mã dự phòng, xác minh danh tính hoặc hỗ trợ thủ công có audit.

## 6. Password hashing không thể tự rotation offline

Giả sử verifier cũ là:

\[
V_{\mathrm{old}}=\operatorname{bcrypt}(P,s_{\mathrm{old}},c_{\mathrm{old}}).
\]

Mục tiêu là verifier mới:

\[
V_{\mathrm{new}}=\operatorname{Argon2id}(P,s_{\mathrm{new}},m,t,p).
\]

Nếu hệ thống chỉ có V_old, salt và cost, **không thể tạo V_new chuẩn của cùng password bằng một phép chuyển đổi tổng quát**. Password hashing được thiết kế là hàm một chiều; database không lưu password để đọc lại.

### Hai cách nâng cấp hợp lệ

| Cách | Điều kiện | Kết quả |
| --- | --- | --- |
| **Rehash-on-login** | Người dùng nhập password và verifier cũ xác minh thành công | Hash cùng password với thuật toán/cost mới, salt mới |
| **Reset password** | Người dùng hoàn tất recovery và chọn password mới | Hash password mới bằng policy hiện tại |

Không được:

- Đổi prefix bcrypt thành Argon2id.
- Sửa cost trong chuỗi PHC nhưng giữ digest cũ.
- Lấy hash cũ rồi gọi Argon2id và tuyên bố đó là verifier chuẩn của password gốc.
- Brute-force toàn bộ password để lấy plaintext làm migration.
- Rehash khi password candidate không khớp.

### Hash-of-hash là một scheme khác

Có thể tính Argon2id(old_verifier) về mặt kỹ thuật, nhưng đó là verifier theo cấu trúc khác. Muốn verify phải tính legacy hash của candidate trước rồi xác minh lớp ngoài. Cách này vẫn phụ thuộc thuật toán cũ, format cũ và semantics cũ; bản dump legacy đã bị đánh cắp trước khi wrapping vẫn có thể bị dò theo chi phí cũ.

**Không dùng hash-of-hash làm giải pháp rotation mặc định.** Rehash-on-login và forced reset dễ giải thích, dễ kiểm thử và dễ gỡ bỏ legacy hơn.

## 7. Rehash-on-login: nâng cấp mà không đổi password

Khi người dùng nhập password đúng, ứng dụng đã có candidate trong request được bảo vệ. Đây là thời điểm có thể tạo verifier mới:

```mermaid
flowchart TD
    A[Nhận password candidate qua TLS] --> B[Đọc verifier và credential version]
    B --> C[Validate format/cost allowlist]
    C --> D[Verify theo scheme và tham số đã lưu]
    D --> E{Password đúng?}
    E -->|Không| F[AUTH_FAILED chung]
    E -->|Có| G{Cần và được phép rehash?}
    G -->|Không| H[MFA và session policy]
    G -->|Có| I[Hash candidate bằng policy mới, salt mới]
    I --> J[CAS update verifier/version]
    J --> K{CAS thành công?}
    K -->|Có| H
    K -->|Không| L[Credential stale; đọc lại và xử lý]
```

Các bước quan trọng:

1. Đọc verifier từ database và nhận diện scheme bằng allowlist.
2. Kiểm tra giới hạn kích thước, cost, memory và phiên bản trước khi chạy KDF.
3. Xác minh password candidate bằng **đúng thuật toán, salt, cost và input policy cũ**.
4. Chỉ sau khi verify thành công mới đánh giá needs_rehash.
5. Tạo verifier mới từ candidate đã xác minh bằng policy hiện tại.
6. Cập nhật bằng CAS/version để tránh ghi đè password vừa được đổi/reset.
7. Hoàn tất MFA và kiểm tra trạng thái account trước khi cấp session.

### Không dùng check_needs_rehash() như lệnh downgrade

API check_needs_rehash() có thể trả true khi verifier khác cấu hình writer hiện tại. Nếu cấu hình đã rollback từ Argon2id 128 MiB xuống 64 MiB, một hash 128 MiB có thể bị coi là khác cấu hình và rehash xuống thấp hơn.

Tách:

- **Format/cost khác writer:** chỉ là thông tin.
- **Verifier yếu hơn baseline được phê duyệt:** có thể đủ điều kiện nâng cấp.
- **Verifier mạnh hơn writer do rollback:** không tự hạ cost.
- **Thuật toán/version không hỗ trợ hoặc record hỏng:** xử lý unavailable/recovery, không fail-open.

Không có một phép so sánh đơn giản áp dụng cho mọi combination Argon2id m/t/p, scrypt N/r/p, bcrypt cost và PBKDF2 iterations. Chính sách nâng cấp cần review profile cụ thể.

## 8. Xoay pepper: key rotation khác rehash

Salt và pepper có vai trò khác nhau:

| Thành phần | Salt | Pepper |
| --- | --- | --- |
| Tính chất | Ngẫu nhiên riêng cho từng verifier | Bí mật dùng chung hoặc theo phạm vi/key version |
| Nơi lưu | Cùng verifier/metadata trong CSDL | Tách khỏi CSDL, ví dụ secret manager/HSM |
| Mục đích | Ngăn hash trùng và làm giảm hiệu quả bảng tính trước | Thêm một lớp bảo vệ khi chỉ database bị lộ |
| Có cần bí mật? | Không | Có |
| Rotation | Salt mới khi tạo verifier mới | Quy trình key rotation riêng, phụ thuộc construction |

### Pepper được dùng ở đâu?

Một thiết kế có thể dùng HMAC với pepper trước password KDF, hoặc HMAC bảo vệ kết quả sau KDF. Những construction này **không tương đương** và có đặc tính rotation khác nhau.

- Nếu pepper được dùng **trước KDF** để biến đổi password thành input, thường cần password candidate để tính lại theo pepper mới. Có thể giữ key cũ chỉ để verify trong overlap rồi rehash khi login/reset.
- Nếu dùng MAC ở **lớp ngoài** và lưu intermediate value để xác minh, khả năng tính lại MAC có thể khác; đây là format tùy chỉnh, phải đánh giá việc lưu intermediate và threat model.
- Nếu chỉ mã hóa dữ liệu ở trạng thái lưu bằng DEK/KEK, đó là encryption key rotation; không tự động thay đổi password KDF.

**Không giả định có thể xoay mọi pepper offline.** Trước khi chọn construction, cần ghi rõ input/output, key ID, encoding, cách verify legacy, cách thay key và phương án khi KMS không truy cập được.

### Dual-read, single-write

Một quy trình pepper rotation thường có các giai đoạn:

1. Tạo key version mới trong KMS/HSM và kiểm tra quyền truy cập.
2. Triển khai code có thể **đọc/verify** credential dùng key cũ và key mới theo pepper_key_id.
3. Chuyển mọi thao tác tạo verifier mới sang key mới.
4. Khi người dùng đăng nhập đúng, verify với key cũ rồi tạo verifier theo key mới nếu construction cho phép.
5. Theo dõi số credential còn phụ thuộc key cũ.
6. Khi không còn record cần key cũ hoặc đã xử lý recovery, thu hồi key cũ theo quy trình.

Không để client chọn pepper_key_id. Key ID phải là metadata server-side đã được kiểm soát, không phải bí mật nhưng không được tin dữ liệu do client gửi.

### KMS unavailable

Nếu không truy cập được pepper cần thiết:

- Không bỏ qua pepper rồi thử xác minh yếu hơn.
- Không ghi một verifier mới không pepper trong khi policy yêu cầu pepper.
- Không tính sự cố KMS là password mismatch.
- Trả trạng thái dịch vụ không thể xác minh, giám sát và khôi phục phụ thuộc.
- Chỉ dùng recovery theo quy trình đã xác minh nếu cần.

## 9. Session rotation và thu hồi phiên

Sau password change/reset, câu hỏi tiếp theo là: **các phiên đã đăng nhập trước đó có còn hiệu lực không?**

Một hệ thống có thể:

- Revoke tất cả session của account.
- Giữ session hiện tại sau step-up, nhưng revoke các phiên khác.
- Tăng credential_version hoặc session_epoch và yêu cầu phiên kiểm tra version.
- Xoay session ID sau khi xác thực lại để ngăn session fixation.
- Thu hồi refresh token family và yêu cầu đăng nhập lại.

Lựa chọn phụ thuộc mức độ sự cố, loại session, thiết bị và UX. Nếu password bị nghi lộ, thường cần xem xét **thu hồi toàn bộ phiên và refresh token**; chỉ thay password mà giữ mọi bearer token cũ có thể không đủ.

### Session token không phải password verifier

Session token thường là giá trị ngẫu nhiên có entropy cao, không phải password do người dùng chọn. Có thể lưu digest của token để so khớp token khi request đến; không cần Argon2id với memory cost cao cho mỗi token tra cứu nếu token được sinh đủ entropy và hệ thống dùng cơ chế phù hợp.

Không log cookie hoặc Authorization. Không dùng trace ID, request ID hoặc account ID làm session secret.

### Credential version

Một schema có thể có:

| Field | Ý nghĩa |
| --- | --- |
| credential_version | Tăng khi password/verifier thay đổi |
| session_epoch | Tăng khi cần vô hiệu hóa nhiều session |
| password_changed_at | Thời điểm đổi/reset mật khẩu |
| pepper_key_id | Phiên bản pepper cần để verify, nếu áp dụng |

Session có thể lưu version lúc phát hành và kiểm tra version hiện tại khi cần. Cách kiểm tra mỗi request hay dùng cache có TTL là trade-off giữa hiệu năng và thời gian revoke; phải được định nghĩa trong threat model.

## 10. Refresh token rotation và reuse detection

Refresh token sống lâu hơn access token và có thể tạo access token mới. Nếu refresh token bị đánh cắp, attacker có thể tiếp tục duy trì quyền truy cập.

Một mô hình rotation:

1. Client gửi refresh token hiện tại.
2. Server xác minh token và trạng thái token family.
3. Server phát refresh token mới, lưu digest của token mới.
4. Đánh dấu token cũ đã dùng/revoked trong cùng transaction.
5. Nếu token cũ đã dùng lại, có thể là dấu hiệu replay; revoke cả family và yêu cầu xác thực lại theo policy.

**Không chỉ đơn giản xóa token cũ sau khi phát token mới mà không giữ trạng thái reuse** nếu hệ thống cần phát hiện token bị replay. Thiết kế token family, grace period và retry phải tránh việc request mạng lặp hợp lệ khiến khóa nhầm người dùng.

Refresh token rotation là cơ chế cho bearer token; không áp dụng Argon2id password hashing cho token ngẫu nhiên như thể chúng là mật khẩu con người.

## 11. API key rotation cho service và integration

API key thường được dùng bởi ứng dụng, job hoặc đối tác. Một quy trình rotation cần tránh downtime:

1. Tạo key mới gắn với cùng owner/scope cần thiết.
2. Cấp key mới qua kênh secret delivery phù hợp.
3. Cho client chuyển sang key mới; theo dõi usage theo key ID không bí mật.
4. Xác nhận traffic hợp lệ đã dùng key mới.
5. Revoke key cũ sau thời gian overlap đã phê duyệt.
6. Nếu key cũ bị lộ, rút ngắn overlap hoặc revoke ngay và xử lý sự cố.

Lưu digest của API key nếu token có entropy cao và được sinh ngẫu nhiên; chỉ hiển thị secret một lần theo policy. Có thể dùng prefix không bí mật để định tuyến record. Không ghi key vào log, trace hoặc source code.

API key rotation không tự động đổi password verifier của user. Hai hệ credential cần inventory, owner, expiry và audit riêng.

## 12. Quy trình incident: credential bị lộ

Khi có dấu hiệu mật khẩu, pepper hoặc token bị lộ, cần đánh giá **loại credential nào bị ảnh hưởng** trước khi chọn biện pháp:

| Tình huống | Hành động có thể cần |
| --- | --- |
| Password plaintext bị lộ | Bắt buộc đổi password; kiểm tra reuse; revoke sessions/tokens; thông báo theo policy |
| Password DB dump bị lộ | Đánh giá thuật toán/cost, crack exposure, yêu cầu đổi password theo risk; bảo vệ backup; giám sát account takeover |
| Pepper bị lộ nhưng DB chưa rõ | Xem phạm vi key, loại verifier phụ thuộc, rotate key, yêu cầu password reset/rehash tùy construction |
| Session cookie/token bị lộ | Revoke session/token family, xoay phiên, điều tra request sử dụng |
| Refresh token bị replay | Revoke token family, yêu cầu xác thực lại và điều tra thiết bị |
| API key bị lộ | Revoke key, cấp key mới, giới hạn scope và rà usage |
| KMS/HSM compromise | Kích hoạt incident key management, xác định key version/data phụ thuộc và kế hoạch recovery |

### Các bước ứng phó

1. **Xác nhận tín hiệu và phạm vi**: loại secret, hệ thống, thời điểm, nhóm account, key version và bản sao dữ liệu.
2. **Containment**: vô hiệu hóa token/key bị lộ, chặn nguồn abuse, giảm quyền truy cập vào kho credential.
3. **Preserve evidence**: giữ audit log và telemetry an toàn; không tạo thêm bản sao password/verifier.
4. **Rotate/recover**: thực hiện password change/reset, pepper rotation hoặc session/API token revoke đúng loại.
5. **Invalidate**: tăng session epoch/credential version theo policy, thu hồi token cũ.
6. **Notify**: thông báo qua kênh đã xác minh, không gửi secret mới trong thông báo.
7. **Monitor**: theo dõi đăng nhập bất thường, reset request, refresh token reuse và KDF errors.
8. **Review**: xác định nguyên nhân, sửa control và kiểm tra các backup/replica có chứa dữ liệu cũ.

**Rehash password verifier không xử lý được mọi sự cố lộ credential.** Nếu đối thủ đã biết plaintext password, verifier mới của cùng password không ngăn họ đăng nhập. Nếu token bị đánh cắp, đổi password mà không revoke token có thể để attacker giữ phiên.

## 13. Database transaction và concurrency khi rotation

Một password change thường cập nhật nhiều trạng thái:

- verifier mới;
- credential version;
- password changed timestamp;
- reset token state;
- session epoch/revoke event;
- audit/outbox event.

Nếu cập nhật từng bước không nguyên tử, có thể xuất hiện trạng thái một phần. Ví dụ password mới đã lưu nhưng reset token vẫn dùng được, hoặc session revoke event thất bại mà hệ thống vẫn báo thành công.

### SQL CAS minh họa

```sql
-- Pseudocode PostgreSQL: new_verifier đã được tạo sau khi
-- kiểm tra password mới và xác minh quyền thay đổi credential.
BEGIN;

UPDATE local_password_credentials
SET password_verifier = :new_verifier,
    credential_version = credential_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND credential_version = :observed_version;

-- Ứng dụng phải kiểm tra đúng 1 row được cập nhật.
-- Nếu 0 row: ROLLBACK và xử lý stale credential.

UPDATE password_reset_tokens
SET consumed_at = CURRENT_TIMESTAMP
WHERE token_id = :token_id
  AND account_id = :account_id
  AND consumed_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP;

-- Kiểm tra đúng 1 token được tiêu thụ trước COMMIT.
-- Ghi outbox event để worker revoke session sau commit.
INSERT INTO security_outbox(event_type, account_id, created_at)
VALUES ('credential.rotated', :account_id, CURRENT_TIMESTAMP);

COMMIT;
```

Đây là **pseudocode**: phải điều chỉnh schema, isolation level và cách kiểm tra row count theo DB thật. Không giữ transaction mở trong khi chạy Argon2id; tính KDF ngoài transaction, sau đó CAS/transaction ngắn để ghi kết quả.

### Rehash-on-login và reset đồng thời

Kịch bản:

1. Request A đọc verifier cũ và verify password đúng.
2. Request B hoàn tất reset bằng mật khẩu mới, tăng credential_version.
3. Request A tính rehash từ mật khẩu cũ.
4. A cập nhật không điều kiện và ghi đè B.

CAS ngăn A ghi đè B. Nếu CAS thất bại, **không cấp session dựa trên credential cũ**. Đọc lại trạng thái và xác minh theo policy hoặc yêu cầu thử lại.

### Transactional outbox

Nếu revoke session diễn ra ở service khác, không thể giả định một transaction DB bao trùm được mọi dịch vụ. Một transactional outbox có thể ghi sự kiện credential.rotated cùng transaction cập nhật verifier; worker xử lý revoke theo kiểu idempotent. Cần có retry, dead-letter handling, audit và giới hạn thời gian để session cũ không còn hiệu lực quá lâu ngoài dự kiến.

## 14. Python: rehash-on-login với Argon2id và CAS contract

Ví dụ dưới đây minh họa:

- Verify verifier đã lưu.
- Chỉ rehash sau khi password đúng.
- Tạo verifier mới từ candidate với salt mới.
- Dùng callback CAS để cập nhật có điều kiện.
- Phân biệt mismatch, unavailable và credential stale.

Đây là mã giáo dục, không phải endpoint production hoàn chỉnh. Nó chỉ minh họa Argon2id-to-Argon2id; legacy bcrypt/PBKDF2/scrypt phải được xử lý bằng thư viện và format tương ứng.

```python
from dataclasses import dataclass
from enum import Enum
import re
from typing import Callable

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    HashingError,
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


class LoginStatus(str, Enum):
    PASSWORD_MATCH_PENDING_MFA = "password_match_pending_mfa"
    MISMATCH = "mismatch"
    UNAVAILABLE = "unavailable"
    CREDENTIAL_STALE = "credential_stale"


@dataclass(frozen=True)
class Credential:
    account_id: str
    verifier: str
    version: int


@dataclass(frozen=True)
class LoginResult:
    status: LoginStatus
    credential_version: int | None = None


old_policy = PasswordHasher(
    type=Type.ID,
    memory_cost=32768,  # KiB: profile ví dụ
    time_cost=2,
    parallelism=1,
)

current_policy = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB: profile ví dụ; cần benchmark
    time_cost=3,
    parallelism=1,
)

# Hợp đồng callback: cập nhật nếu account, version và verifier
# vẫn đúng như bản ghi đã đọc; thao tác phải atomic ở DB.
CasUpdate = Callable[[Credential, str], bool]

# Parser minh họa chỉ chấp nhận các profile Argon2id đã duyệt.
# Production cần parser PHC được kiểm chứng và cost/resource caps.
PHC_PATTERN = re.compile(
    r"\$argon2id\$v=19\$m=(\d+),t=(\d+),p=(\d+)"
    r"\$[A-Za-z0-9+/]{22}\$[A-Za-z0-9+/]{43}"
)
APPROVED_PROFILES = {
    (32768, 2, 1),
    (65536, 3, 1),
    (131072, 3, 1),
}


def parse_profile(verifier: str) -> tuple[int, int, int]:
    if not isinstance(verifier, str) or len(verifier) > 180:
        raise ValueError("Invalid verifier size")
    match = PHC_PATTERN.fullmatch(verifier)
    if match is None:
        raise ValueError("Unsupported PHC format")
    profile = tuple(map(int, match.groups()))
    if profile not in APPROVED_PROFILES:
        raise ValueError("Unapproved KDF profile")
    return profile


def verify_and_rehash(
    candidate: str,
    row: Credential,
    cas_update: CasUpdate,
) -> LoginResult:
    if not isinstance(candidate, str):
        return LoginResult(LoginStatus.UNAVAILABLE)

    # Validate format/cost trước KDF; admission control và input
    # byte caps vẫn phải được áp dụng ở tầng service.
    try:
        stored_profile = parse_profile(row.verifier)
    except ValueError:
        return LoginResult(LoginStatus.UNAVAILABLE)

    try:
        matched = old_policy.verify(row.verifier, candidate)
    except VerifyMismatchError:
        return LoginResult(LoginStatus.MISMATCH)
    except (InvalidHashError, VerificationError, ValueError, MemoryError):
        return LoginResult(LoginStatus.UNAVAILABLE)

    if not matched:
        return LoginResult(LoginStatus.MISMATCH)

    try:
        # Ví dụ chỉ nâng profile legacy cụ thể lên baseline.
        # Hash baseline giữ nguyên; hash canary mạnh hơn không bị hạ.
        needs_upgrade = stored_profile == (32768, 2, 1)
        if not needs_upgrade:
            return LoginResult(
                LoginStatus.PASSWORD_MATCH_PENDING_MFA,
                row.version,
            )
        replacement = current_policy.hash(candidate)
    except (HashingError, InvalidHashError, VerificationError,
            ValueError, MemoryError):
        return LoginResult(LoginStatus.UNAVAILABLE)

    if not cas_update(row, replacement):
        return LoginResult(LoginStatus.CREDENTIAL_STALE)

    # Đây mới chỉ là bước password. Service vẫn phải xác minh MFA,
    # account state và session policy trước khi cấp quyền.
    return LoginResult(
        LoginStatus.PASSWORD_MATCH_PENDING_MFA,
        row.version + 1,
    )
```

### Giới hạn và điều chỉnh trước production

- Ví dụ không xử lý nhiều thuật toán legacy. Cần dispatch theo scheme/version từ server-side record và allowlist.
- old_policy.verify() dùng tham số được encode trong verifier, nhưng **đầu vào record vẫn phải được giới hạn trước KDF** để tránh memory exhaustion.
- check_needs_rehash() trong ví dụ chỉ minh họa một luồng tăng policy; khi rollback, cần upgrade policy độc lập để không tự hạ cost.
- Callback CAS phải kiểm tra account ID, credential version và verifier cũ trong một UPDATE/transaction nguyên tử.
- Không lưu candidate vào queue, session, log, trace hoặc exception.
- PASSWORD_MATCH_PENDING_MFA không phải trạng thái đã đăng nhập; chưa cấp session đầy đủ.
- Nếu CAS conflict, phải kiểm tra lại credential state; không bỏ qua conflict để cấp session.

## 15. Python: thiết kế API rotation cho refresh token

Ví dụ rút gọn sau minh họa refresh token ngẫu nhiên và lưu digest để tra cứu. Nó **không phải password hashing** và không thay thế thiết kế OAuth/OIDC hoặc session store của framework.

```python
import hashlib
import secrets


def issue_refresh_token() -> tuple[str, str]:
    # Token entropy cao, do CSPRNG sinh; chỉ trả plaintext một lần
    # qua kênh bảo vệ cho client.
    raw = secrets.token_urlsafe(32)
    digest = hashlib.sha256(raw.encode("ascii")).hexdigest()
    return raw, digest


def rotate_refresh_token(current_token: str, token_store):
    # Tạo token mới trước, nhưng chỉ trả cho client nếu thao tác
    # rotate_atomic xác nhận token cũ và lưu digest mới trong một
    # transaction nguyên tử (consume old + insert new + family).
    old_digest = hashlib.sha256(current_token.encode("ascii")).hexdigest()
    new_raw, new_digest = issue_refresh_token()
    if not token_store.rotate_atomic(
        old_digest=old_digest,
        new_digest=new_digest,
    ):
        return None
    return new_raw
```

**Chú ý:** rotate_atomic là hợp đồng giả định của token store, không phải API chuẩn có sẵn. Implementation production phải kiểm tra token cũ còn hiệu lực/chưa dùng/đúng family, consume nó và insert digest mới trong **một transaction nguyên tử**. Chỉ trả token plaintext cho client sau khi transaction thành công; không ghi log hoặc lưu lại.

Vì refresh token có entropy cao, SHA-256 digest thường đủ để tránh lưu token bản rõ trong token store nếu thiết kế phù hợp. Không dùng cùng kết luận đó cho password do người dùng chọn; password cần password KDF chậm như Argon2id.

## 16. Chính sách overlap và thu hồi credential cũ

Rotation thường cần một khoảng thời gian để client hoặc service chuyển sang credential mới. Nhưng overlap quá dài sẽ kéo dài cửa sổ mà credential cũ còn có thể bị lạm dụng.

| Loại credential | Overlap có thể dùng? | Cách kết thúc |
| --- | --- | --- |
| Password | Không nên cho hai password cùng đăng nhập như hai secret độc lập nếu không có yêu cầu đặc biệt | Verifier mới thay verifier cũ trong transaction |
| Pepper key | Có thể dual-read cũ/mới trong giai đoạn chuyển tiếp | Không còn verifier phụ thuộc key cũ; thu hồi theo key lifecycle |
| Session token | Tùy policy, có thể giữ phiên hiện tại hoặc revoke tất cả | Revoke theo session epoch hoặc token record |
| Refresh token | Token cũ bị consume; phát hiện reuse | Revoke token family khi reuse theo policy |
| API key | Có thể cho key mới và cũ chạy đồng thời trong thời gian ngắn | Revoke key cũ sau xác nhận client đã chuyển |
| Encryption key | Có thể cần đọc dữ liệu cũ và ghi bằng key mới | Re-encrypt/rewrap theo kế hoạch, sau đó retire key |

**Dual-read/single-write** là mẫu phổ biến cho key hoặc format rotation: đọc được phiên bản cũ và mới trong thời gian chuyển tiếp, nhưng chỉ tạo record mới bằng phiên bản đã chọn. Nó không có nghĩa giữ vô thời hạn mọi key cũ.

### Deadline và exception

Đặt ngày hết hỗ trợ credential cũ, theo dõi số lượng còn lại và xác định ai có quyền gia hạn. Mọi exception phải có owner, lý do, thời hạn và biện pháp bù. Không để key cũ tồn tại chỉ vì một tài khoản dormant chưa được xử lý; có thể cần forced recovery hoặc quy trình account lifecycle phù hợp.

## 17. Quản lý mật khẩu bị lộ và blocklist

Password rotation có hiệu quả khi mật khẩu mới **không tiếp tục nằm trong danh sách dễ đoán hoặc đã bị lộ**.

Khi đặt/đổi mật khẩu:

- Kiểm tra mật khẩu mới với blocklist các password phổ biến/đã biết bị lộ theo chính sách.
- Cho phép passphrase dài và password manager.
- Không áp dụng quy tắc bắt buộc đổi định kỳ tùy tiện nếu không có căn cứ rủi ro.
- Không cắt hoặc trim input; quy tắc Unicode/UTF-8 phải nhất quán.
- Giới hạn byte đầu vào để bảo vệ tài nguyên, nhưng tránh khóa tài khoản legacy ngoài dự kiến.
- Thông báo khi password change/reset thành công và cung cấp kênh báo cáo nếu người dùng không thực hiện.

Nếu sử dụng dịch vụ kiểm tra mật khẩu bị lộ bên ngoài, cần bảo vệ truy vấn để không gửi plaintext password. Có thể dùng cơ chế privacy-preserving như k-anonymity range query hoặc giải pháp nội bộ phù hợp; không truyền password đầy đủ tới bên thứ ba.

## 18. Rate limiting và bảo vệ các endpoint rotation

| Endpoint | Rủi ro | Kiểm soát |
| --- | --- | --- |
| Login | Brute force, credential stuffing | Rate limit đa chiều, MFA/risk controls, KDF concurrency cap |
| Password change | CSRF, session bị chiếm, password mới yếu | Re-auth/step-up, CSRF, blocklist, audit |
| Password reset request | Email/SMS flooding, enumeration | Response chung, rate limit theo account/source/device |
| Reset completion | Token brute force/replay, token leak | CSPRNG, TTL, one-time use, digest-at-rest, atomic consume |
| Pepper rotation operation | Sai key version, mất khả năng verify | RBAC, approval, audit, staged rollout |
| Session revoke | Abuse để logout hàng loạt | Authorization chặt, idempotency, audit |
| API key create/revoke | Privilege escalation hoặc key leak | Scope tối thiểu, step-up, one-time secret display |

Argon2id/scrypt tốn RAM; endpoint login và reset cần admission control. Không để một bot buộc service chạy hàng nghìn KDF đồng thời. Khi thiếu tài nguyên, trả trạng thái unavailable/rate-limited theo đúng nguyên nhân; không giảm work factor hoặc bypass verification.

## 19. Logging, trace và audit trong rotation

Rotation là hành động bảo mật quan trọng, cần audit nhưng **không ghi secret**.

### Log/trace có thể ghi

- Event name: password.changed, password.reset.completed, pepper.version.activated, session.family.revoked.
- Kết quả: success, denied, conflict, unavailable.
- Service, environment, policy version và thời điểm.
- Request/trace ID ngẫu nhiên để liên kết.
- Account reference nội bộ trong **audit store có kiểm soát** nếu thật sự cần.
- Loại credential và key version, không ghi key value.

### Không ghi

- Password cũ/mới hoặc candidate.
- Encoded verifier đầy đủ, salt nếu không cần.
- Pepper, HMAC key, KMS plaintext output.
- Reset token, OTP, recovery code, session/refresh token, API key.
- Cookie, Authorization, request body hoặc SQL parameter values.

Trace sampling không thay audit. Sự kiện đổi password, revoke session và rotate API key cần audit event bền vững theo policy, kể cả khi trace bị drop.

## 20. Runbook mẫu: rotate password verifier policy

Giả sử tổ chức chuyển từ bcrypt cost cũ sang Argon2id với baseline đã benchmark.

### Trước triển khai

1. Inventory số lượng verifier theo scheme/version/cost; không export password hoặc hash vào báo cáo.
2. Xác định phiên bản thư viện, input encoding, bcrypt 72-byte behavior và legacy prehash/pepper.
3. Chọn Argon2id policy và benchmark p50/p95/p99, peak RSS, concurrency trên hạ tầng đại diện.
4. Mở rộng schema để lưu PHC string; kiểm tra driver/ORM round-trip byte-exact.
5. Deploy reader có thể verify legacy và Argon2id; kiểm thử tất cả phiên bản có thể rollback.
6. Thiết lập feature flag write policy, allowlist read, KDF concurrency cap và metric.
7. Chuẩn bị recovery cho account dormant và quy trình incident nếu phát hiện password compromise.

### Khi triển khai

1. Bật Argon2id cho đăng ký, đổi và reset password mới.
2. Bật rehash-on-login cho legacy verifier khi password verify đúng.
3. Cập nhật bằng CAS, tăng credential version và bảo toàn MFA.
4. Theo dõi login success, mismatch, unavailable, rehash count, CAS conflict, p99, RSS và 429/503.
5. Không tự động downgrade hash mạnh hơn nếu writer policy bị rollback.
6. Nếu có sự cố, dừng **ghi mới** theo policy canary; giữ khả năng verify các record đã ghi.

### Sau triển khai

1. Theo dõi tỷ lệ verifier legacy theo account, không chỉ số lượt login.
2. Gửi thông báo và thực hiện forced reset khi tới deadline hoặc có incident.
3. Thu hồi key/session/token cũ theo từng loại credential.
4. Khi không còn dependency, retire thuật toán/key cũ có phê duyệt.
5. Kiểm tra backup, replica và telemetry vẫn còn dữ liệu cũ hay không.
6. Ghi nhận quyết định, người chịu trách nhiệm và bằng chứng kiểm thử.

## 21. Ma trận kiểm thử credential rotation

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Password change với password hiện tại đúng | Verifier mới được tạo, version tăng |
| Password change với password hiện tại sai | Không đổi credential |
| Password mới nằm trong blocklist | Từ chối và không lưu |
| Password mới Unicode | Encode/normalization nhất quán theo policy |
| Rehash-on-login đúng password | Verifier mới được tạo từ candidate, salt mới |
| Rehash-on-login sai password | Không rehash |
| Legacy bcrypt/PBKDF2/scrypt | Verify theo đúng metadata và semantics đã lưu |
| Cost/hash format bị sửa | Từ chối trước KDF hoặc trả unavailable |
| check_needs_rehash sau rollback | Không tự hạ cost của verifier mạnh hơn |
| Reset token hết hạn | Không đổi password |
| Reset token dùng lại | Không thành công lần thứ hai |
| Hai request consume cùng token | Chỉ một request thành công |
| Reset và login/rehash đồng thời | CAS ngăn ghi đè credential mới |
| Password change thành công | Session revoke/rotation theo policy |
| MFA chưa hoàn tất | Không cấp session đầy đủ |
| Pepper cũ trong overlap | Verify được theo key ID cũ |
| Pepper mới tạo verifier | Writer chỉ dùng key version mới |
| KMS unavailable | Không bỏ pepper hoặc coi là mismatch |
| Pepper cũ hết dependency | Retire key theo approval và recovery plan |
| Refresh token reuse | Phát hiện replay và revoke family theo policy |
| API key overlap | Client chuyển key mới, key cũ bị revoke đúng hạn |
| Outbox worker lỗi | Retry idempotent; không mất sự kiện revoke |
| Trace/log redaction | Không xuất password, verifier, pepper hoặc token |
| Rate limiting | Không cho phép KDF concurrency vô hạn |
| Rollback deployment | Bản rollback verify được mọi format đã ghi |
| Account dormant | Có recovery/forced reset khi legacy support kết thúc |

## 22. Tình huống tự đánh giá

### Tình huống A — Đổi cost có phải đổi password?

Hệ thống tăng Argon2id memory cost từ baseline lên mức mới. Nhóm sản phẩm muốn bắt tất cả người dùng đặt password mới.

**Câu hỏi:** Có cần thiết không?

**Gợi ý trả lời:** Không nhất thiết. Nếu người dùng đăng nhập đúng, ứng dụng có thể rehash cùng password với salt/cost mới. Password change chỉ cần khi có bằng chứng password bị lộ hoặc policy rủi ro yêu cầu.

### Tình huống B — Password DB dump đã bị lấy

Một attacker lấy được bcrypt verifier cũ. Hệ thống rehash-on-login thành Argon2id nhưng người dùng vẫn giữ password cũ.

**Câu hỏi:** Rehash có làm password đã bị crack trở nên bí mật lại không?

**Gợi ý trả lời:** Không. Attacker có thể đã biết plaintext từ dump cũ. Cần đánh giá forced password reset, revoke session và incident response; rehash chỉ bảo vệ bản ghi mới tốt hơn.

### Tình huống C — Pepper rotation offline

Nhóm dùng HMAC pepper trước Argon2id và muốn thay pepper cho mọi verifier bằng một script chỉ đọc database.

**Câu hỏi:** Có thể tính verifier mới chuẩn mà không có password không?

**Gợi ý trả lời:** Thông thường không. Phải verify bằng pepper cũ khi người dùng nhập password, rồi tạo verifier với pepper mới; hoặc recovery/reset. Giữ key cũ chỉ trong overlap được kiểm soát.

### Tình huống D — Session vẫn sống sau reset

Người dùng reset password do nghi bị chiếm tài khoản, nhưng session cookie cũ vẫn hoạt động.

**Câu hỏi:** Đã rotation đầy đủ chưa?

**Gợi ý trả lời:** Chưa nếu threat model yêu cầu revoke. Cần thu hồi session/refresh token family, tăng session epoch hoặc kiểm tra credential version, đồng thời điều tra hành vi trước reset.

### Tình huống E — Reset token bị mở bởi email scanner

Email gateway tự động mở link reset bằng GET, làm token bị tiêu thụ trước khi người dùng nhấn.

**Câu hỏi:** Thiết kế cần đổi gì?

**Gợi ý trả lời:** GET chỉ hiển thị trang; chỉ POST có CSRF protection và token hợp lệ mới tiêu thụ token. Dùng token one-time, TTL, digest-at-rest và kiểm tra transaction.

### Tình huống F — Rehash ghi đè password mới

Login A verify password cũ. Reset B cập nhật password mới. A hoàn thành Argon2id hash và UPDATE không điều kiện.

**Câu hỏi:** Cơ chế nào ngăn việc này?

**Gợi ý trả lời:** CAS trên credential version/verifier cũ. Nếu version đổi, A không được ghi đè hoặc cấp session dựa trên credential stale.

### Tình huống G — KMS lỗi

Pepper key không truy cập được. Nhóm tạm bỏ pepper để người dùng vẫn đăng nhập.

**Câu hỏi:** Vì sao không an toàn?

**Gợi ý trả lời:** Đường verify đã thay đổi semantics và có thể cho phép xác minh yếu hơn. Trả unavailable, phục hồi KMS hoặc dùng recovery đã xác minh; không fail-open.

### Tình huống H — API key và password dùng chung bảng

Nhóm phát triển muốn chạy Argon2id trên API key để rotation đồng nhất.

**Câu hỏi:** Có cần cùng cơ chế không?

**Gợi ý trả lời:** Không. Password do con người chọn có entropy thấp nên cần password KDF chậm. API key nên được sinh ngẫu nhiên với entropy cao, lưu digest phù hợp, quản lý scope/owner/expiry và overlap/revoke riêng.

## 23. Checklist credential rotation

1. **Phân loại credential:** password, verifier, pepper, session, refresh token, API key và encryption key.
2. **Xác định trigger:** user request, suspected compromise, policy expiry, algorithm/work factor upgrade hoặc key incident.
3. **Chọn hành động đúng:** password change/reset khác verifier rehash; pepper rotation khác session revoke.
4. **Không kỳ vọng đảo ngược hash:** rehash cùng password chỉ khi có candidate đúng; nếu không, recovery/reset.
5. **Giữ semantics legacy:** bcrypt 72 byte, Unicode, prehash, salt, cost và pepper key ID.
6. **Tạo verifier mới an toàn:** Argon2id hoặc KDF được phê duyệt, salt riêng, cost benchmark.
7. **Không downgrade:** upgrade policy riêng; không dùng needs_rehash đơn độc khi rollback.
8. **Bảo vệ recovery:** token CSPRNG, TTL, one-time use, digest-at-rest, CSRF và account enumeration controls.
9. **Atomic update:** transaction, CAS, credential version và outbox cho revoke event.
10. **Quản lý session:** revoke/rotate cookie, refresh token family và credential/session epoch theo policy.
11. **Pepper lifecycle:** KMS/HSM, dual-read/single-write, key version, overlap và retirement.
12. **API key lifecycle:** scope tối thiểu, one-time secret display, overlap ngắn, usage tracking và revoke.
13. **Rate limiting:** login/reset/change/refresh/revoke, KDF concurrency cap và bounded queue.
14. **Audit/logging:** ghi hành động và kết quả, không ghi password, verifier, pepper, reset/session token.
15. **Monitoring:** rehash count, legacy fraction theo account, CAS conflict, KMS errors, token reuse và login p95/p99.
16. **Incident response:** phân biệt lộ password, DB hash, pepper, session token và API key.
17. **Rollback:** giữ reader tương thích với format/key đã ghi; dừng write canary nhưng không phá read path.
18. **Kiểm thử:** reset replay, concurrent requests, KMS failure, MFA, rollback, Unicode và redaction.
19. **Xử lý dormant accounts:** deadline, thông báo, forced recovery và owner rõ ràng.
20. **Retire an toàn:** chỉ bỏ key/algorithm/token cũ sau khi không còn dependency hoặc đã xử lý account còn lại.

**Credential rotation là một quy trình quản lý vòng đời xác thực, không phải một lệnh hash lại tất cả dữ liệu.** Password verifier chỉ được nâng cấp chuẩn khi ứng dụng có mật khẩu đã xác minh hoặc người dùng đặt mật khẩu mới qua recovery. Pepper cần key lifecycle riêng; session và refresh token cần rotation/revocation; API key cần scope, overlap và thu hồi; mọi cập nhật credential phải chống race bằng version/CAS và bảo toàn MFA. Khi kết hợp các bước này với Argon2id hoặc password KDF phù hợp, salt riêng, rate limiting, audit và kế hoạch incident, hệ thống có thể thay credential cũ có kiểm soát mà không làm lộ bí mật hoặc vô tình giữ quyền truy cập cho attacker.
