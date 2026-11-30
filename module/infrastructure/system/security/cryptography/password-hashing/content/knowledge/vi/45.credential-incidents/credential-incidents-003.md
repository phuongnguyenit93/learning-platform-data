# Buộc reset mật khẩu

Khi xảy ra sự cố credential, nhóm vận hành phải quyết định tài khoản nào cần đổi mật khẩu, khi nào phải chặn đăng nhập bằng mật khẩu cũ và cách thu hồi các phiên đã được cấp trước đó. **Buộc reset mật khẩu** là biện pháp ứng phó có tác động trực tiếp tới người dùng: hệ thống đánh dấu tài khoản thuộc phạm vi rủi ro, yêu cầu thiết lập mật khẩu mới trước khi tiếp tục dùng phương thức xác thực bằng mật khẩu, đồng thời xử lý session và token có thể đã bị chiếm.

Bài **“Buộc reset mật khẩu”** thuộc chương **Sự cố credential** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Nội dung tập trung vào việc đưa ra quyết định dựa trên bằng chứng, xác định đúng nhóm tài khoản bị ảnh hưởng, triển khai luồng reset an toàn, đánh giá rủi ro khi password hash bị lộ và phối hợp thu hồi session, refresh token, API key hoặc credential liên quan.

> **Nguyên tắc:** Buộc reset khi có bằng chứng hoặc cơ sở đáng tin cậy cho thấy mật khẩu trong phạm vi có thể đã bị lộ, bị đoán hoặc bị sử dụng trái phép. Việc reset phải đi kèm containment và thu hồi quyền truy cập còn hiệu lực; chỉ đổi mật khẩu mà để session bị đánh cắp tiếp tục hoạt động thì sự cố chưa được xử lý đầy đủ.

## 1. Buộc reset mật khẩu là gì?

Buộc reset mật khẩu là một trạng thái bảo mật được áp dụng cho một tài khoản hoặc một nhóm tài khoản. Khi trạng thái này có hiệu lực:

- Người dùng không thể tiếp tục đăng nhập bằng mật khẩu hiện tại.
- Hệ thống hướng họ qua một quy trình khôi phục danh tính và đặt mật khẩu mới.
- Mật khẩu mới được lưu bằng password hashing phù hợp với policy hiện hành.
- Các session/refresh token hoặc credential liên quan được thu hồi theo phạm vi sự cố.
- Hệ thống ghi nhận trạng thái xử lý để hỗ trợ điều tra, audit và báo cáo.

Biện pháp này thường xuất hiện sau sự cố rò rỉ password, lộ database hash, phishing có khả năng lấy được mật khẩu, credential stuffing thành công, malware/keylogger hoặc lỗi ứng dụng làm lộ password.

### 1.1. Các hành động khác nhau cần phối hợp

| Hành động | Mục đích | Có thay thế buộc reset không? |
| --- | --- | --- |
| Buộc reset password | Ngăn dùng password cũ và yêu cầu đặt password mới | Là hành động chính khi password có nguy cơ bị lộ |
| Revoke session | Chấm dứt phiên đã xác thực trước đó | Không; session có thể còn hiệu lực dù password đã đổi |
| Revoke refresh token | Ngăn cấp access token mới từ refresh credential cũ | Không; cần làm song song khi có nguy cơ token bị lộ |
| Revoke API key | Chấm dứt quyền truy cập bằng key bị ảnh hưởng | Không; API key không được thay thế bằng password reset |
| Rotate service credential | Thay secret của workload/service identity | Không; cần quy trình riêng cho máy và dịch vụ |
| Disable account | Chặn toàn bộ truy cập trong khi điều tra | Có thể cần trong tình huống nghiêm trọng, nhưng tác động rộng hơn |
| Rehash-on-login | Nâng cost/format hash sau khi xác minh password đúng | Không; không làm password cũ mất hiệu lực |

**Password reset không tự động thu hồi mọi session.** Một ứng dụng phải có cơ chế session version, token family revocation hoặc danh sách revoke tương đương để các credential đã cấp trước sự cố không tiếp tục dùng được.

### 1.2. Phân biệt reset bắt buộc và đổi mật khẩu thông thường

Đổi mật khẩu thông thường do người dùng chủ động thực hiện, thường bắt đầu từ một session đang hợp lệ và có thể yêu cầu nhập password hiện tại hoặc step-up authentication.

Reset bắt buộc do tổ chức khởi tạo theo một incident policy. Người dùng có thể bị yêu cầu xác minh qua email, MFA, recovery code hoặc quy trình hỗ trợ danh tính. Nếu password cũ được xem là đã lộ, không nên dựa vào chính password đó làm bằng chứng duy nhất để cho phép reset.

## 2. Khi nào cần buộc reset?

Quyết định phải dựa trên loại dữ liệu bị lộ, khả năng attacker sử dụng credential và phạm vi tài khoản liên quan. Không phải mọi cảnh báo đăng nhập đều cần reset toàn bộ người dùng.

### 2.1. Trường hợp thường cần buộc reset

| Tín hiệu/sự cố | Phạm vi xem xét | Hướng xử lý |
| --- | --- | --- |
| Password plaintext xuất hiện trong log, trace, crash dump hoặc ticket | Mọi account có password nằm trong dữ liệu đó | Buộc reset ngay cho cohort bị lộ; thu hồi session liên quan |
| Database chứa password hash bị truy cập trái phép | Account có record trong snapshot/bản sao bị lấy | Đánh giá KDF, tham số, pepper và thời gian attacker có dữ liệu; có thể buộc reset theo mức độ nghiêm trọng |
| Password bị phishing/keylogger thu thập | Người dùng/nhóm thiết bị hoặc tenant liên quan | Buộc reset password bị lộ, revoke session/token và xử lý endpoint |
| Credential stuffing thành công | Account có dấu hiệu đăng nhập bằng credential tái sử dụng | Reset account bị xâm nhập hoặc có rủi ro cao; điều tra nguồn password |
| Password bị gửi tới endpoint/recipient sai do lỗi ứng dụng | Account và khoảng thời gian bị ảnh hưởng | Contain luồng lỗi, xác định cohort và buộc reset |
| Secret backup chứa dữ liệu password có thể giải mã hoặc plaintext | Cohort nằm trong backup bị lộ | Xử lý như sự cố lộ credential tương ứng |
| Pepper hoặc key bảo vệ password bị lộ | Record phụ thuộc key đó | Đánh giá khả năng offline verification; áp dụng reset/rotation theo threat model |

### 2.2. Trường hợp cần điều tra trước khi reset hàng loạt

- Một IP có nhiều lần đăng nhập sai nhưng không có đăng nhập thành công.
- Một người dùng đăng nhập từ thiết bị hoặc vị trí mới nhưng MFA và tín hiệu khác vẫn bình thường.
- Một cảnh báo threat intelligence chưa xác nhận password của dịch vụ này bị lộ.
- Một file log có username nhưng không chứa password hoặc token.
- Một database query bất thường chưa chứng minh có dữ liệu credential bị đọc ra ngoài.

Trong các trường hợp này, có thể cần rate limit, step-up authentication, revoke session của account cụ thể hoặc giám sát tăng cường. Không nên mặc định reset toàn bộ người dùng chỉ từ một chỉ báo đơn lẻ.

### 2.3. Ma trận quyết định

| Mức độ bằng chứng | Ví dụ | Hành động gợi ý |
| --- | --- | --- |
| Xác nhận password plaintext bị lộ | Secret xuất hiện trong log công khai | Buộc reset ngay cohort xác định được |
| Xác nhận hash store bị exfiltrate | Có bản sao database hash ngoài vùng kiểm soát | Incident commander đánh giá toàn bộ cohort và quyết định reset theo severity; cân nhắc buộc reset diện rộng |
| Xác nhận một số account bị chiếm | Có session/token bất thường và hành động trái phép | Revoke session/token, reset account bị ảnh hưởng, điều tra lan rộng |
| Nghi ngờ credential reuse | Credential stuffing có match ở một số account | Reset account bị xác nhận/high-risk; tăng bảo vệ các account còn lại |
| Chỉ có tín hiệu yếu | Login fail tăng, chưa có match | Điều tra và bảo vệ online; chưa đủ cơ sở reset hàng loạt |

Đây là khung ra quyết định, không thay thế incident policy, yêu cầu pháp lý hoặc đánh giá của người chịu trách nhiệm. Nếu tổ chức có nghĩa vụ thông báo hoặc mốc thời gian bắt buộc, incident commander cần phối hợp với pháp chế/privacy và security leadership.

## 3. Xác định phạm vi tài khoản bị ảnh hưởng

Reset đúng cohort quan trọng không kém reset nhanh. Phạm vi quá hẹp bỏ sót tài khoản; phạm vi quá rộng gây gián đoạn, tăng tải KDF, tạo áp lực cho support và làm người dùng mất niềm tin.

### 3.1. Dựa trên bằng chứng và mốc thời gian

Xác định:

1. Dữ liệu nào bị lộ: password plaintext, hash, salt, pepper, reset token, session token hay API key.
2. Khoảng thời gian dữ liệu bị truy cập.
3. Hệ thống, tenant, region, database, backup hoặc log stream liên quan.
4. Tài khoản có record trong nguồn dữ liệu đó.
5. Tài khoản đã đổi password sau mốc bị lộ hay chưa.
6. Có credential reuse hoặc session activity đáng ngờ sau mốc đó không.

Không dùng riêng thời điểm phát hiện làm thời điểm bắt đầu. Attacker có thể đã truy cập trước khi alert được kích hoạt; cần xác định earliest plausible compromise.

### 3.2. Xây dựng cohort

Một cohort nên được xác định bằng tiêu chí có thể tái lập, ví dụ:

- Account ID có credential record trong snapshot bị lấy.
- Account thuộc tenant sử dụng phiên bản ứng dụng có lỗi.
- Account đã đăng nhập qua endpoint bị lộ trong khoảng thời gian xác định.
- Account có API key/session family được tạo trong giai đoạn bị xâm phạm.

Ưu tiên dùng ID nội bộ và truy vấn có audit. Tránh xuất danh sách email/password ra file không kiểm soát chỉ để điều phối reset.

### 3.3. Loại trừ có căn cứ

Một tài khoản có thể không cần reset nếu có bằng chứng rõ ràng rằng:

- Password được thay sau thời điểm compromise và credential store mới chưa bị ảnh hưởng.
- Account không có password credential trong hệ thống bị lộ.
- Dữ liệu liên quan đã được mã hóa/bảo vệ theo cách khiến attacker không có khả năng sử dụng, và security review xác nhận rủi ro thấp.

Việc loại trừ cần ghi lại tiêu chí và người phê duyệt. Không loại trừ chỉ vì người dùng chưa đăng nhập kể từ incident.

### 3.4. Tách người dùng, admin và service identity

Không nên xử lý mọi credential như nhau:

- Người dùng tương tác: password, MFA, recovery channel, session.
- Admin/privileged user: ưu tiên containment, step-up, xác minh ngoài băng và thu hồi session/token.
- Service account: secret/API key/certificate, workload identity, rotation và deployment.
- Vendor/partner identity: phối hợp owner và kênh liên lạc đã xác thực.
- Emergency/break-glass account: quy trình đặc biệt, kiểm tra khả năng truy cập dự phòng và audit.

Reset password người dùng không xoay vòng secret của service account. Mỗi loại identity phải có danh sách credential và owner riêng.

## 4. Đánh giá sự cố lộ password hash

Password hashing được thiết kế để làm chậm việc đoán password ngoại tuyến. Tuy nhiên, hash store bị lấy vẫn là sự cố credential: attacker có thể thử password candidate mà không bị rate limit của login endpoint.

### 4.1. Thông tin cần thu thập

- Thuật toán: Argon2id, bcrypt, scrypt, PBKDF2 hoặc thuật toán cũ.
- Tham số cost trong từng record.
- Salt có riêng cho từng password và đủ ngẫu nhiên không.
- Password input có bị truncate/normalize khác nhau giữa các phiên bản không.
- Pepper có được dùng không và key có bị lộ cùng database không.
- Có bản backup, replica, export hoặc log chứa cùng dữ liệu không.
- Attacker có thể đã lấy dữ liệu từ thời điểm nào và giữ bản sao bao lâu.

### 4.2. KDF mạnh làm giảm rủi ro nhưng không xóa incident

Argon2id với memory/time cost phù hợp, salt ngẫu nhiên riêng và triển khai đúng làm tăng chi phí đoán offline. bcrypt, scrypt và PBKDF2 cũng có thể bảo vệ password store nếu được cấu hình đúng theo policy và môi trường.

Nhưng:

- Password yếu vẫn có thể bị đoán.
- Hash legacy với cost thấp dễ bị ưu tiên thử trước.
- Password reuse khiến một password bị đoán ở một dịch vụ có thể mở đường vào dịch vụ khác.
- Salt không phải bí mật và không ngăn đoán offline; nó ngăn việc tái sử dụng precomputation/rainbow table theo cùng salt.
- Pepper chỉ có ích khi attacker không lấy được key và hệ thống quản lý key đúng cách.

Không thể kết luận “hash an toàn nên không cần reset” chỉ từ tên thuật toán. Phải xem tham số, password population, key exposure và thời gian attacker có dữ liệu.

### 4.3. Đánh giá theo cohort và profile

| Record | Yếu tố rủi ro | Câu hỏi cần trả lời |
| --- | --- | --- |
| Argon2id profile hiện tại | Memory/time cost, password strength | Attacker có thể thử được bao nhiêu candidate trong ngân sách khả dĩ? |
| Argon2id legacy | Cost thấp hơn policy hiện tại | Có cần ưu tiên reset hoặc rehash sau xác minh không? |
| bcrypt | Cost và giới hạn input lịch sử | Password dài có bị truncate theo implementation không? |
| scrypt | N/r/p và memory cap | Có profile yếu hoặc parser cho phép cost quá lớn không? |
| PBKDF2 | PRF và iterations | Iterations có thấp so với policy hiện hành không? |
| Hash tự thiết kế/fast hash | Không có password KDF phù hợp | Coi là rủi ro nghiêm trọng; cần kế hoạch reset và migration |

Nếu attacker có hash store nhưng không có pepper, rủi ro khác với trường hợp họ lấy cả pepper. Nếu key/pepper bị lộ, đánh giá cần tính đến khả năng attacker kiểm tra candidate ngoại tuyến mà không còn lớp bí mật đó.

### 4.4. Không “nâng cấp” hash bị lộ bằng cách hash lại chuỗi hash

Không thể đổi hash cũ thành hash mới tương đương password gốc bằng cách bọc encoded hash trong Argon2id. Làm vậy biến encoded hash thành password giả và có thể tạo ra credential mới sai semantics.

Các cách hợp lệ:

- Sau khi người dùng chứng minh password cũ đúng và policy cho phép, hash password vừa nhập theo profile mới.
- Buộc người dùng đặt password mới qua recovery flow an toàn.
- Vô hiệu hóa password credential cũ nếu không còn được phép xác minh.

Không yêu cầu người dùng gửi password qua email/chat/support để “rehash thủ công”.

## 5. Mô hình trạng thái account khi buộc reset

Trạng thái reset nên được lưu rõ ràng, có version và có audit. Tránh chỉ dùng một thông báo UI hoặc một cờ tạm thời ở frontend.

### 5.1. Trạng thái tối thiểu

Ví dụ các trạng thái logic:

| Trạng thái | Ý nghĩa | Đăng nhập bằng password |
| --- | --- | --- |
| `ACTIVE` | Account hoạt động bình thường | Cho phép sau khi verify và các kiểm soát khác |
| `RESET_REQUIRED` | Cần hoàn tất reset trước khi dùng password | Không cho cấp session ứng dụng |
| `RECOVERY_PENDING` | Đang xác minh danh tính/khôi phục | Chỉ cho phép recovery flow giới hạn |
| `DISABLED` | Account bị vô hiệu hóa do incident hoặc quyết định quản trị | Không cho phép |
| `ACTIVE_AFTER_RESET` | Reset hoàn tất và credential mới đã được lưu | Cho phép theo policy |

Đây là ví dụ mô hình; hệ thống có thể dùng state machine khác. Điều quan trọng là backend enforce state trên mọi đường đăng nhập, refresh và token exchange.

### 5.2. Cờ reset phải gắn với credential version

Một thiết kế có thể lưu:

- `password_version` hoặc `credential_version`.
- `password_reset_required_at`.
- `password_reset_incident_id` hoặc reference nội bộ.
- `password_changed_at`.
- `session_epoch` hoặc `tokens_valid_after`.

Khi buộc reset, tăng version/epoch phù hợp và đánh dấu password reset required. Khi reset thành công, cập nhật password hash và version trong transaction nhất quán.

Không đưa incident ID nhạy cảm hoặc dữ liệu điều tra chi tiết vào response người dùng nếu có thể làm lộ phạm vi investigation.

### 5.3. Atomic update

Việc reset cần tránh trạng thái nửa chừng:

1. Kiểm tra recovery proof còn hợp lệ và chưa được dùng.
2. Tạo password hash mới với policy hiện tại.
3. Trong transaction, kiểm tra version/state chưa thay đổi ngoài dự kiến.
4. Lưu hash mới, clear reset-required, tăng credential/session version.
5. Đánh dấu recovery token đã dùng một cách atomic.
6. Ghi audit event không chứa password/hash/token.
7. Sau commit, thu hồi hoặc làm mất hiệu lực session/token cũ theo thiết kế.

Nếu transaction thất bại, không đánh dấu token đã dùng trước khi biết credential update có thành công hay không. Nếu DB không thể cập nhật nguyên tử tất cả record, thiết kế saga/state rõ ràng và có retry idempotent.

## 6. Luồng reset bắt buộc an toàn

Một luồng tham khảo:

```mermaid
flowchart TD
    A[Incident được xác nhận] --> B[Xác định cohort]
    B --> C[Đánh dấu RESET_REQUIRED]
    C --> D[Revoke session và refresh token]
    D --> E[Thông báo qua kênh đã xác minh]
    E --> F[Người dùng mở recovery flow]
    F --> G[Xác minh recovery proof]
    G --> H{Proof hợp lệ và chưa dùng?}
    H -- Không --> I[Từ chối và ghi audit an toàn]
    H -- Có --> J[Thiết lập password mới]
    J --> K[Hash theo policy hiện tại]
    K --> L[Atomic update credential và token]
    L --> M[Revoke credential còn sót / cập nhật epoch]
    M --> N[Account hoạt động theo policy]
```

### 6.1. Đánh dấu account trước khi gửi thông báo

Khi đã có quyết định incident:

- Ghi danh sách cohort hoặc tiêu chí truy vấn có thể tái lập.
- Đặt `RESET_REQUIRED` ở backend.
- Ngăn login password tạo session.
- Thu hồi session/refresh token theo phạm vi đã duyệt.
- Sau đó gửi thông báo hướng dẫn.

Nếu gửi email trước rồi mới đánh dấu account, người dùng có thể tiếp tục đăng nhập bằng password cũ trong khoảng trống đó. Với incident đang diễn ra, thứ tự này có thể tạo cửa sổ rủi ro.

### 6.2. Không khóa đường recovery

`RESET_REQUIRED` không nên đồng nghĩa chặn mọi request. Người dùng cần tiếp cận recovery flow, xác minh danh tính và đặt password mới. Hãy phân biệt:

- Password login: bị chặn.
- Recovery endpoint: được phép với rate limit và token proof.
- MFA/recovery method: chỉ dùng theo policy, không tự động bỏ qua.
- Admin/support override: có kiểm soát, audit và step-up.

### 6.3. Không cấp session đầy đủ trước khi reset xong

Nếu recovery flow cần session tạm để điều hướng, dùng một recovery context có quyền tối thiểu, TTL ngắn và scope giới hạn. Không phát access token đầy đủ rồi chỉ dựa vào frontend để nhắc reset.

## 7. Recovery token và liên kết reset

Liên kết reset là credential bearer: ai có token có thể hoàn tất recovery nếu không có bước xác minh bổ sung. Vì vậy, token phải được bảo vệ như secret đăng nhập.

### 7.1. Sinh token

- Dùng CSPRNG của nền tảng.
- Có entropy đủ lớn; token ngẫu nhiên tối thiểu 128 bit, thường chọn 256 bit.
- Không dùng timestamp, username, account ID hoặc UUID dự đoán được làm bí mật duy nhất.
- Token gắn với account, mục đích, incident/cohort và thời hạn.
- Mỗi token có thể dùng một lần.

Ví dụ dạng token minh họa:

```text
reset_token = BASE64URL(CSPRNG(32 bytes))
```

Đây là ví dụ cấu trúc; dùng API CSPRNG và encoding an toàn của runtime. Không tự viết bộ sinh số ngẫu nhiên.

### 7.2. Lưu token an toàn

Không cần lưu token plaintext trong database. Có thể lưu digest/HMAC của token để khi người dùng gửi token, hệ thống tính lại và so sánh:

- Token digest/HMAC.
- Account ID nội bộ.
- Purpose = password-reset.
- Incident/cohort reference.
- `expires_at`.
- `consumed_at` hoặc trạng thái consumed.
- Credential version lúc token được phát hành.

Nếu dùng HMAC key, quản lý key trong secret manager/KMS và có quy trình rotation. Không log token hoặc URL chứa token.

### 7.3. TTL và one-time use

Đặt TTL ngắn theo threat model và trải nghiệm recovery; không có một giá trị đúng cho mọi hệ thống. Khi token hết hạn, người dùng yêu cầu token mới qua cùng luồng đã rate limit.

Token phải được consume atomically. Hai request đồng thời không được cùng dùng một token để reset hai lần. Dùng transaction, conditional update hoặc compare-and-swap để chỉ một request thắng.

### 7.4. Không rò token qua URL

URL reset có thể xuất hiện trong:

- Reverse proxy/access log.
- Browser history.
- Referrer header khi trang tải tài nguyên bên thứ ba.
- Analytics, session replay hoặc crash reporting.
- Email security scanner và link preview.
- Screenshot hoặc support ticket.

Giảm rủi ro bằng cách:

- Dùng HTTPS.
- Không tải script/analytics bên thứ ba trên trang reset nhạy cảm.
- Đặt `Referrer-Policy: no-referrer`.
- Redact query/path token khỏi proxy, APM và application logs.
- Sau khi xác minh token, đổi sang recovery session giới hạn rồi loại token khỏi URL bằng redirect an toàn.
- Không đặt token trong fragment/query mà client gửi tiếp tới dịch vụ bên thứ ba.

### 7.5. Chống CSRF và replay

Recovery flow cần chống CSRF theo mô hình ứng dụng. Token reset chứng minh quyền sở hữu liên kết, nhưng không tự động bảo vệ mọi request tiếp theo. Dùng CSRF token/origin checks phù hợp, cookie `Secure`, `HttpOnly`, `SameSite` và kiểm tra method/content type.

Không cho phép GET request thực hiện thay đổi password. Email scanner có thể tự mở link; GET chỉ nên hiển thị trang xác nhận hoặc khởi tạo bước không làm consume token. Hành động reset cuối cùng phải là POST có xác nhận rõ ràng.

## 8. Xác minh người dùng và chống account enumeration

### 8.1. Phản hồi yêu cầu reset phải chung

Khi người dùng yêu cầu reset, response không nên tiết lộ account có tồn tại, có nằm trong incident cohort hay không.

Ví dụ:

```text
Nếu tài khoản đủ điều kiện, hướng dẫn sẽ được gửi qua
kênh liên hệ đã đăng ký. Nếu không, hãy kiểm tra thông tin
hoặc liên hệ bộ phận hỗ trợ.
```

Nội dung này là ví dụ. Cần giữ response code, body và hành vi đủ tương đồng giữa account tồn tại/không tồn tại trong phạm vi có thể, đồng thời tránh gửi thông báo lặp vô hạn.

### 8.2. Xác minh recovery channel

Kênh email/điện thoại phải được xem xét theo threat model:

- Nếu email account có thể đã bị chiếm, email reset một mình không đủ bảo đảm.
- Nếu MFA bị phishing hoặc thiết bị bị malware kiểm soát, không mặc định MFA hiện tại vẫn an toàn.
- Recovery code nên được dùng một lần và có thể bị thu hồi.
- Với privileged account, có thể cần xác minh ngoài băng hoặc quy trình hai người phê duyệt.

### 8.3. Không dựa vào password cũ khi nó đã bị lộ

Trong luồng đổi mật khẩu thông thường, nhập password hiện tại là biện pháp re-auth hữu ích. Trong incident buộc reset do password có thể bị lộ, password cũ không nên là bằng chứng duy nhất. Hãy dùng recovery proof độc lập và step-up phù hợp.

### 8.4. Account không có recovery channel

Không tạo mật khẩu tạm chung cho nhóm người dùng và không gửi password mới qua email/chat. Chuyển sang quy trình hỗ trợ danh tính có:

- Kiểm tra bằng chứng phù hợp với loại tài khoản.
- Xác nhận qua kênh liên hệ đã biết từ trước khi incident.
- Audit người xử lý và lý do override.
- Giới hạn thời gian/quyền của recovery context.
- Quy trình escalation cho admin/privileged identity.

Không thu thập quá mức giấy tờ hoặc dữ liệu nhạy cảm nếu không cần thiết cho mục tiêu xác minh.

## 9. Password mới phải được lưu như thế nào?

Sau khi recovery proof hợp lệ, password mới được xử lý theo policy password storage hiện hành.

### 9.1. Hash bằng password KDF

- Ưu tiên Argon2id khi môi trường và thư viện hỗ trợ phù hợp.
- Dùng salt ngẫu nhiên riêng cho mỗi password.
- Chọn memory/time/parallelism theo benchmark và security policy.
- Lưu encoded hash có algorithm/version/parameters để có thể verify và nâng cấp.
- Không mã hóa reversible password để có thể gửi lại cho người dùng.
- Không log password, salt, hash output hoặc token.

Nếu phải dùng bcrypt, scrypt hoặc PBKDF2 vì tương thích/tuân thủ, dùng cấu hình đã được security review và có lộ trình nâng cấp.

### 9.2. Kiểm tra password yếu hoặc đã bị lộ

Trong reset flow, có thể kiểm tra password mới với danh sách password phổ biến/bị lộ bằng phương thức bảo vệ quyền riêng tư phù hợp. Không gửi password plaintext tới dịch vụ bên ngoài nếu chưa có đánh giá dữ liệu và pháp lý.

Khuyến khích passphrase dài, cho phép password manager và paste. Tránh quy tắc thành phần máy móc khiến người dùng chọn password dễ đoán. Không bắt buộc thay đổi định kỳ vô lý sau khi incident đã được xử lý, trừ khi policy/risk yêu cầu.

### 9.3. Unicode và độ dài

Giữ semantics nhất quán giữa đăng ký, login và reset:

- Không âm thầm truncate input.
- Giới hạn byte/code point hợp lý để chống DoS nhưng vẫn cho phép passphrase dài.
- Nếu normalize Unicode, phải áp dụng cùng quy tắc ở mọi luồng và có kiểm thử tương thích.
- Không trim hoặc biến đổi password theo cách bất ngờ.
- Với bcrypt, xử lý rõ giới hạn input của implementation và tránh tạo hành vi khác nhau giữa reset và login.

### 9.4. Không tái sử dụng credential cũ

Sau reset, hash mới phải đại diện password mới. Không tái dùng encoded hash cũ, salt cũ hoặc password tạm được chia sẻ. Nếu dùng password history, chỉ lưu verifier phù hợp theo policy; không lưu plaintext lịch sử.

## 10. Thu hồi session, refresh token và các credential khác

Đổi password không tự động làm access token đã cấp mất hiệu lực. Cần xử lý toàn bộ đường truy cập có liên quan.

### 10.1. Session cookie

Khi buộc reset:

- Revoke session server-side hoặc tăng `session_epoch`.
- Xóa/đánh dấu session store record theo account/cohort.
- Kiểm tra session trên mọi request nhạy cảm.
- Đặt cookie hết hạn ở client nếu có thể, nhưng không dựa riêng vào cookie deletion.
- Không để session cũ được khôi phục qua backup/cache stale.

Nếu session là stateless JWT, cần chiến lược version/epoch, denylist hoặc thời hạn ngắn kết hợp refresh revocation. JWT đã ký không tự biến mất chỉ vì password hash đổi.

### 10.2. Refresh token family

Revoke refresh token family bị ảnh hưởng. Nếu token rotation được dùng, phát hiện reuse của token cũ và revoke cả family theo policy. Đảm bảo refresh endpoint kiểm tra credential/session epoch hoặc trạng thái revoke.

### 10.3. Access token

Nếu access token sống lâu và resource server không kiểm tra trạng thái tập trung, nó có thể tiếp tục hoạt động tới khi hết hạn. Đánh giá:

- TTL hiện tại.
- Có introspection hoặc revocation check không.
- Có `credential_version`/`session_epoch` trong claim và được resource server enforce không.
- Có thể thu hồi ngay ở mọi region hay không.

Đừng tuyên bố “đã revoke toàn bộ” nếu chỉ xóa refresh token nhưng access token vẫn hợp lệ trong nhiều giờ.

### 10.4. API key, personal access token và OAuth grant

Credential stuffing hoặc database incident có thể ảnh hưởng token riêng biệt. Xác định token nào được lưu ở đâu, scope nào, owner nào và thời gian truy cập. Thu hồi/rotate các token có khả năng bị lộ; yêu cầu tích hợp tạo token mới qua luồng quản trị an toàn.

Không hiển thị lại secret mới nhiều lần. Chỉ hiển thị một lần khi phát hành và hướng dẫn cập nhật secret trong hệ thống tiêu thụ.

### 10.5. Service account và workload identity

Service identity thường không thể tự đặt password qua email. Thực hiện rotation có phối hợp:

1. Xác định service owner và dependency.
2. Cấp secret/key/certificate mới trong secret manager hoặc workload identity provider.
3. Cập nhật consumer và triển khai theo rollout.
4. Xác minh traffic dùng credential mới.
5. Thu hồi credential cũ.
6. Theo dõi lỗi và có rollback có kiểm soát.

Không reset một service account bằng mật khẩu tạm dùng chung; không để credential cũ và mới cùng tồn tại vô thời hạn.

## 11. Thông báo người dùng trong incident

Thông báo cần rõ hành động, thời hạn và kênh hỗ trợ, đồng thời không tiết lộ dữ liệu điều tra vượt mức cần thiết.

### 11.1. Nội dung nên có

- Vì sao người dùng cần hành động ở mức có thể công bố.
- Việc cần làm: mở trang chính thức, xác minh và đặt password mới.
- Session hoặc thiết bị có thể đã bị đăng xuất.
- Hướng dẫn kiểm tra MFA/recovery method.
- Kênh hỗ trợ chính thức và cách nhận diện phishing.
- Điều tổ chức đã làm: chặn password cũ, thu hồi session/token trong phạm vi phù hợp.
- Mốc thời gian nếu có deadline thực sự.

### 11.2. Kênh thông báo

Ưu tiên kênh đã xác minh và kênh thứ hai cho nhóm rủi ro cao. Không chỉ gửi email nếu chính email có thể đã bị chiếm. Có thể kết hợp banner sau đăng nhập bằng recovery context, thông báo trong ứng dụng, hotline đã công bố hoặc liên hệ quản trị tenant.

### 11.3. Tránh tạo thêm phishing opportunity

- Không yêu cầu người dùng reply email kèm password.
- Không yêu cầu gửi MFA code, recovery code hoặc session cookie.
- Không dùng link rút gọn hoặc domain gần giống domain chính thức.
- Nêu domain chính thức để người dùng tự nhập nếu họ không tin link.
- Nhắc rằng support không bao giờ cần password hoặc one-time code.

### 11.4. Ví dụ thông báo

```text
Tiêu đề: Cần đặt lại mật khẩu để bảo vệ tài khoản

Chúng tôi đang xử lý một sự cố liên quan đến thông tin xác thực
và yêu cầu bạn đặt mật khẩu mới trước lần sử dụng tiếp theo.

Hãy tự mở ứng dụng hoặc truy cập domain chính thức đã biết,
sau đó làm theo hướng dẫn khôi phục tài khoản. Bạn có thể cần
đăng nhập lại trên các thiết bị sau khi hoàn tất.

Không gửi mật khẩu, mã MFA hoặc recovery code qua email hay chat.
Nếu cần hỗ trợ, hãy dùng kênh hỗ trợ được công bố trong ứng dụng.
```

Điều chỉnh câu chữ theo sự kiện đã được xác nhận. Không khẳng định password plaintext bị lộ nếu evidence chỉ cho thấy hash store bị truy cập.

## 12. Runbook ứng phó buộc reset

Một runbook giúp các nhóm thực hiện đúng thứ tự và tránh bỏ sót session/token.

### 12.1. Chuẩn bị

1. Mở incident record và chỉ định incident commander.
2. Xác nhận loại credential/dữ liệu bị ảnh hưởng.
3. Ghi mốc thời gian compromise sớm nhất có thể.
4. Xác định cohort và nguồn bằng chứng.
5. Đánh giá severity, blast radius và nghĩa vụ thông báo.
6. Chốt hành động: reset cohort nào, revoke gì, disable account nào.
7. Xác nhận capacity cho reset traffic và KDF workload.
8. Chuẩn bị support playbook và thông báo.

### 12.2. Containment

- Vá hoặc tắt endpoint/feature làm lộ credential.
- Thu hồi quyền truy cập của attacker và containment hệ thống nguồn.
- Đóng đường truy cập tới log/backup/database bị lộ.
- Đánh dấu cohort `RESET_REQUIRED`.
- Chặn login bằng password cũ cho cohort.
- Revoke session, refresh token và credential khác theo phạm vi.
- Bảo toàn evidence cần cho điều tra; tránh phá hủy log/bản sao pháp chứng.

### 12.3. Recovery

- Mở recovery flow đã kiểm thử.
- Rate limit request và giới hạn KDF concurrency.
- Gửi thông báo theo cohort và mức độ ưu tiên.
- Xác minh recovery proof và MFA/recovery channel.
- Hash password mới theo policy.
- Consume reset token atomic.
- Cập nhật credential/session version.
- Revoke token cũ và xác minh không còn đường refresh.
- Theo dõi tỷ lệ hoàn tất, lỗi và account bị khóa ngoài ý muốn.

### 12.4. Sau recovery

- Xác nhận mọi account trong cohort đã reset hoặc có disposition được phê duyệt.
- Điều tra account chưa hoàn tất và đường hỗ trợ.
- Kiểm tra session/token còn hiệu lực.
- Theo dõi credential stuffing, phishing và login anomaly sau incident.
- Xác nhận backup/replica/exports không còn đường truy cập của attacker.
- Hoàn thiện timeline, root cause, impact và corrective actions.

## 13. Capacity và vận hành trong đợt reset diện rộng

Buộc reset hàng loạt có thể tạo burst đăng nhập, email, recovery token, DB write và password hashing. Một đợt reset thiếu chuẩn bị có thể khiến hệ thống tự gây outage.

### 13.1. Dự báo tải

Ước lượng:

- Số account trong cohort.
- Tỷ lệ người dùng hoàn tất trong 1 giờ/1 ngày.
- Reset token issue/verify rate.
- Hash mới mỗi giây.
- Tỷ lệ retry, token expired và support-assisted recovery.
- Tải MFA, email/SMS provider, DB, Redis và session store.

Không giả định toàn bộ người dùng reset cùng lúc. Tuy vậy, cần kiểm tra burst khi thông báo được gửi đồng loạt hoặc khi người dùng quay lại đầu ngày làm việc.

### 13.2. Giới hạn KDF

Password hash mới phải dùng policy được duyệt. Đặt semaphore/bounded queue cho hash operations và rate limit recovery endpoint. Tách quota cho login bình thường, reset và admin-assisted recovery nếu cần, nhưng tổng budget phải tuân thủ RAM/CPU của instance.

Không giảm work factor cho đợt reset chỉ để tăng throughput. Nếu capacity không đủ, phân đợt thông báo, mở rộng hạ tầng, dùng queue cho **email notification** và kiểm soát tốc độ recovery. Không đưa plaintext password vào queue.

### 13.3. Idempotency và retry

Người dùng có thể bấm link nhiều lần, refresh trang hoặc gửi lại request do mạng chập chờn. Dùng idempotency/state machine để:

- Không consume token hai lần.
- Không tạo nhiều password update cạnh tranh.
- Không gửi vô hạn email/SMS.
- Cho phép yêu cầu token mới khi token hết hạn.
- Trả kết quả chung, không tiết lộ trạng thái account.

### 13.4. Phân đợt và ưu tiên

Có thể triển khai theo cohort/tenant/region, nhưng phải giữ một policy bảo mật nhất quán. Ưu tiên account admin/privileged hoặc account có dấu hiệu bị chiếm theo incident commander. Không để account rủi ro cao tiếp tục dùng password cũ chỉ vì muốn giảm tải support.

## 14. Audit, logging và telemetry

Audit cần đủ để tái dựng sự kiện mà không tạo thêm kho bí mật.

### 14.1. Event nên ghi

- Incident/cohort reference.
- Account ID nội bộ hoặc pseudonymous ID được kiểm soát.
- Thời điểm đặt `RESET_REQUIRED`.
- Session/refresh token revoke outcome.
- Reset token issued/expired/consumed (không ghi token).
- Recovery proof type và kết quả ở mức không tiết lộ secret.
- Password hash update success/failure.
- Credential/session version change.
- Support/admin override và approver.

### 14.2. Không ghi

- Password cũ hoặc mới.
- Encoded password hash, salt hoặc pepper.
- Reset URL đầy đủ hoặc reset token.
- MFA code/recovery code.
- Session cookie, access token hoặc refresh token.
- Toàn bộ request body chứa credential.

### 14.3. Metrics tổng hợp

| Metric | Mục đích |
| --- | --- |
| `credential_reset_required_total` | Số account được đánh dấu theo cohort |
| `credential_reset_completed_total` | Số reset hoàn tất |
| `credential_reset_failed_total` | Lỗi recovery/reset |
| `credential_reset_token_issued_total` | Số token phát hành |
| `credential_reset_token_rejected_total` | Token sai/hết hạn/đã dùng |
| `credential_session_revoked_total` | Session revoke outcomes |
| `credential_refresh_revoked_total` | Refresh token family revoke outcomes |
| `credential_reset_kdf_duration_seconds` | Thời gian hash password mới |
| `credential_reset_queue_wait_seconds` | Thời gian chờ KDF admission |

Labels chỉ nên là cohort type, operation, outcome, region hoặc profile ID hữu hạn. Không gắn email, username, account ID, token hoặc hash làm metric label.

## 15. Kiểm soát quyền và phê duyệt

Buộc reset là hành động có ảnh hưởng lớn. Quyền kích hoạt phải được giới hạn và audit.

### 15.1. Phân quyền

- Incident commander quyết định phạm vi và thời điểm theo policy.
- Security engineer thực hiện containment và cấu hình.
- Identity/platform owner kiểm tra state, token và session semantics.
- Support xử lý recovery khó nhưng không được xem password.
- Legal/privacy/comms tham gia khi cần thông báo hoặc nghĩa vụ pháp lý.

### 15.2. Hai người phê duyệt

Với reset toàn tenant, privileged identities hoặc hành động diện rộng, cân nhắc approval hai người. Approval cần xác nhận:

- Cohort query/version.
- Số lượng account dự kiến.
- Tác động login/session/API.
- Recovery channel đã sẵn sàng.
- Capacity và support readiness.
- Rollback/exception plan.

Không để một tài khoản support có thể tự ý bỏ `RESET_REQUIRED` cho chính mình hoặc một nhóm admin mà không có audit.

### 15.3. Break-glass

Break-glass account phải có cách recovery riêng, được lưu giữ an toàn, theo dõi chặt và kiểm thử định kỳ. Khi incident ảnh hưởng cả identity provider hoặc recovery channel, phải bảo đảm còn một đường quản trị độc lập đã được phê duyệt.

## 16. Rollback và xử lý ngoại lệ

Một khi password cũ có khả năng bị lộ, không nên rollback bằng cách cho phép password cũ đăng nhập trở lại chỉ để giảm support load.

### 16.1. Rollback kỹ thuật

Nếu recovery flow mới lỗi:

- Tắt rollout mới hoặc quay về phiên bản code tương thích.
- Giữ trạng thái `RESET_REQUIRED` cho cohort.
- Khôi phục recovery flow đã được kiểm thử.
- Không xóa reset marker hoặc mở lại password cũ.
- Kiểm tra token đã phát hành và trạng thái consume để tránh replay.

### 16.2. Account bị đánh dấu nhầm

Nếu phát hiện cohort query sai:

1. Dừng mở rộng cohort.
2. Xác định chính xác account bị ảnh hưởng nhầm.
3. Đánh giá xem password/session của họ có thực sự an toàn không.
4. Có phê duyệt trước khi gỡ reset-required.
5. Thông báo minh bạch và hỗ trợ người dùng nếu họ đã bị đăng xuất.
6. Ghi lại nguyên nhân và biện pháp ngăn tái diễn.

Không gỡ cờ hàng loạt bằng một câu lệnh không có điều kiện hoặc audit.

### 16.3. Người dùng không hoàn tất reset

Theo incident policy, account có thể tiếp tục bị chặn password login cho tới khi hoàn tất. Có thể gửi nhắc nhở qua kênh đã xác minh, nhưng không kéo dài token cũ vô hạn. Account quan trọng cần escalation tới owner/support.

## 17. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Chỉ đổi password mà không revoke session | Attacker giữ session cũ | Tăng epoch/revoke session và refresh token |
| Reset mọi account từ một alert yếu | Gián đoạn diện rộng và mất niềm tin | Dựa trên evidence và cohort |
| Chỉ reset account đã báo cáo sự cố | Bỏ sót các account khác trong blast radius | Truy vấn cohort theo nguồn dữ liệu và thời gian |
| Dùng password cũ làm bằng chứng reset | Attacker biết password cũng có thể reset | Recovery proof độc lập |
| Gửi password tạm qua email | Email bị chiếm có thể chiếm tiếp account | Link/token one-time; người dùng tự đặt password |
| Token reset sống quá lâu | Tăng cửa sổ replay | TTL theo policy và one-time atomic consume |
| Log đầy đủ reset URL | Token trở thành secret bị lộ trong log | Redact query/path và referrer |
| GET link lập tức đổi password | Email scanner có thể consume token | GET chỉ hiển thị; POST xác nhận |
| Chỉ xóa cookie ở trình duyệt | Session server-side vẫn còn | Revoke server-side/epoch |
| Chỉ revoke refresh token | Access token cũ có thể còn hiệu lực | Xem xét access token TTL/introspection/epoch |
| Hash lại encoded hash cũ | Tạo credential sai semantics | Hash password mới sau proof hợp lệ |
| Giảm KDF cost khi reset hàng loạt | Làm yếu password storage | Capacity plan, admission và phân đợt |
| Dùng cùng một pool không giới hạn | Reset traffic làm nghẽn login | Bounded pool và quota theo workload |
| Gửi thông báo trước khi chặn password cũ | Có cửa sổ tiếp tục đăng nhập | Đánh dấu/chặn và revoke trước khi thông báo |
| Chỉ gửi email tới mailbox có thể bị chiếm | Attacker kiểm soát recovery | Step-up/out-of-band phù hợp |
| Bỏ qua service account | Workload credential vẫn bị lộ | Rotation theo owner/dependency |

## 18. Ví dụ tình huống

### Tình huống A: Database hash bị exfiltrate

Điều tra xác nhận attacker tải một bản sao bảng credential. Bảng chứa Argon2id và một phần bcrypt/PBKDF2 legacy.

**Cách xử lý:**

1. Xác định snapshot, thời điểm và account cohort.
2. Phân loại hash theo scheme/profile và kiểm tra pepper exposure.
3. Đánh giá password strength/reuse và khả năng cracking.
4. Incident commander quyết định phạm vi buộc reset; ưu tiên record yếu hoặc account privileged theo policy.
5. Chặn password login cho cohort đã chọn và revoke session/token theo risk.
6. Mở recovery flow, hash password mới theo policy hiện tại.
7. Theo dõi completion, login anomalies và credential stuffing.

Không kết luận tất cả hash đã bị crack; cũng không kết luận Argon2id khiến incident vô hại.

### Tình huống B: Password plaintext xuất hiện trong log

Một lỗi debug ghi password vào log stream có quyền truy cập rộng. Log đã được replicate sang hệ thống phân tích.

**Cách xử lý:** Tắt logging lỗi, hạn chế truy cập và bảo toàn evidence; tìm cohort theo request/account reference trong log mà không xuất password thêm lần nữa; buộc reset account bị ảnh hưởng; thu hồi session/token; xóa hoặc xử lý bản sao log theo retention/legal hold policy.

### Tình huống C: Credential stuffing có đăng nhập thành công

Một nhóm account đăng nhập thành công từ nguồn tự động, có hành vi tạo API token và đổi recovery email.

**Cách xử lý:** Revoke session và token, khóa các hành động nhạy cảm, khôi phục recovery channel sau xác minh, buộc reset account bị chiếm và điều tra token/API key được tạo. Không chỉ gửi email yêu cầu đổi password.

### Tình huống D: Phishing lấy password và session

Người dùng nhập password vào trang giả và có thể đã bị lấy cookie/session.

**Cách xử lý:** Revoke session ngay, buộc reset password, kiểm tra MFA method/recovery method, thu hồi refresh token và token tích hợp có dấu hiệu bị truy cập. Hướng dẫn kiểm tra thiết bị và cảnh báo phishing.

### Tình huống E: Reset campaign gây quá tải

Thông báo tới hàng trăm nghìn người dùng cùng lúc. Email provider, Redis và Argon2id worker pool đều có backlog.

**Cách xử lý:** Bounded queue cho notification, rate limit yêu cầu reset, admission control cho KDF, phân đợt theo cohort và scale hạ tầng theo benchmark. Giữ password cũ bị chặn cho cohort đã đánh dấu; không hạ cost để giảm backlog.

### Tình huống F: Email reset bị chiếm

Attacker kiểm soát mailbox của một người dùng và có thể lấy link reset.

**Cách xử lý:** Không xem email là bằng chứng đủ trong mọi tình huống. Dùng step-up/recovery method độc lập, kiểm tra thay đổi mailbox gần đây, revoke session và escalation hỗ trợ danh tính nếu có dấu hiệu mailbox compromise.

### Tình huống G: Token reset bị mở bởi email scanner

Một hệ thống bảo vệ email tự truy cập URL trước người dùng.

**Cách xử lý:** GET không consume token và không đổi password. Chỉ POST sau hành động xác nhận của người dùng mới thực hiện reset; token vẫn phải one-time và atomic.

### Tình huống H: Access JWT tiếp tục hoạt động

Nhóm vận hành đã xóa refresh token nhưng access JWT có TTL dài và resource server không introspect.

**Cách xử lý:** Đánh giá khả năng revoke bằng epoch/version hoặc denylist, giảm TTL cho tương lai và xác định thời điểm token cũ hết hiệu lực. Báo cáo incident phải nói rõ giới hạn revoke nếu chưa thể vô hiệu hóa ngay.

### Tình huống I: Admin bị đánh dấu reset nhưng không có recovery channel

Admin account thuộc cohort bị ảnh hưởng và mailbox công ty cũng nằm trong incident.

**Cách xử lý:** Dùng quy trình xác minh ngoài băng, hai người phê duyệt, thiết bị quản trị tin cậy hoặc break-glass đã được chuẩn bị. Giữ account bị chặn cho tới khi proof đủ mạnh.

### Tình huống J: Service account dùng chung secret

Nhiều workload dùng chung một password/API key bị lộ trong backup.

**Cách xử lý:** Lập dependency map, xác định owner, cấp credential riêng mới cho từng workload, rollout consumer, quan sát traffic và revoke secret cũ. Sau incident, loại bỏ shared secret và chuyển sang workload identity khi phù hợp.

## 19. Ma trận kiểm thử recovery

| Test | Mục tiêu | Kết quả mong đợi |
| --- | --- | --- |
| Account `RESET_REQUIRED` đăng nhập password | Chặn password cũ | Không cấp session ứng dụng |
| Account không nằm cohort | Không ảnh hưởng ngoài phạm vi | Luồng bình thường theo policy |
| Reset token hợp lệ | Hoàn tất recovery | Hash mới lưu thành công |
| Token hết hạn | Chặn replay | Yêu cầu token mới |
| Token đã consume | Chặn dùng lại | Không có lần reset thứ hai |
| Hai request consume đồng thời | Atomicity | Chỉ một request thành công |
| Token sai account/purpose | Chống substitution | Từ chối |
| Token credential version cũ | Chống stale proof | Từ chối hoặc yêu cầu proof mới |
| Email scanner GET | Không làm reset | Token chưa consume |
| CSRF/origin sai | Bảo vệ recovery action | Request bị từ chối |
| Account không tồn tại | Anti-enumeration | Response chung |
| Rate limit reset | Chống abuse | Bounded traffic và audit |
| KDF quá tải | Admission control | Reject/queue bounded, không fallback yếu |
| Password mới yếu/bị lộ | Enforce policy | Yêu cầu password khác |
| Hash update lỗi | Transaction correctness | Không clear reset-required |
| Session cũ | Thu hồi quyền | Session không còn truy cập |
| Refresh token cũ | Chặn refresh | Token family bị revoke |
| Access JWT cũ | Kiểm tra giới hạn revoke | Epoch/introspection/TTL được enforce |
| API key bị ảnh hưởng | Credential rotation | Key cũ không còn hiệu lực |
| Service identity | Rotation workload | Consumer chuyển sang credential mới |
| Audit/telemetry | Bảo vệ bí mật | Không log password/hash/token/URL |
| Rollback recovery service | Duy trì containment | Password cũ vẫn bị chặn |

## 20. Checklist vận hành

- [ ] Incident có owner/incident commander và severity rõ ràng.
- [ ] Đã xác định loại dữ liệu credential bị lộ và thời điểm compromise sớm nhất.
- [ ] Cohort được xác định bằng tiêu chí có thể tái lập và có audit.
- [ ] Quyết định reset có căn cứ và đã được phê duyệt theo policy.
- [ ] Đã đánh dấu `RESET_REQUIRED` ở backend trước khi gửi thông báo.
- [ ] Password login bị chặn nhưng recovery flow vẫn truy cập được.
- [ ] Session và refresh token được revoke theo blast radius.
- [ ] Access token, API key, OAuth grant và service credential đã được đánh giá riêng.
- [ ] Recovery token ngẫu nhiên, TTL hữu hạn, one-time và consume atomic.
- [ ] Token không bị lộ qua log, analytics, referrer hoặc email tooling.
- [ ] GET không thực hiện reset; POST có CSRF/origin protection.
- [ ] Recovery proof độc lập với password cũ khi password có thể đã lộ.
- [ ] Anti-enumeration và rate limit được kiểm tra.
- [ ] Password mới được hash theo policy KDF hiện hành.
- [ ] Không có password tạm, password plaintext trong queue hoặc log.
- [ ] KDF capacity, bounded queue và reset campaign được kiểm thử.
- [ ] Admin/service identity có quy trình riêng.
- [ ] Support có hướng dẫn xác minh và escalation; không yêu cầu secret.
- [ ] Metrics/audit đủ để theo dõi completion nhưng không chứa bí mật.
- [ ] Rollback không mở lại password cũ hoặc session đã revoke.
- [ ] Account chưa hoàn tất reset có disposition rõ ràng.
- [ ] Incident report ghi impact, timeline, root cause và corrective actions.

**Kết luận:** **Buộc reset mật khẩu** là một quyết định ứng phó dựa trên bằng chứng và phạm vi ảnh hưởng. Quy trình hiệu quả phải xác định cohort chính xác, chặn password cũ, xác minh recovery an toàn, lưu password mới bằng KDF phù hợp và thu hồi session/token đã cấp. Với sự cố lộ hash, cần đánh giá thuật toán, tham số, salt, pepper và password reuse thay vì chỉ nhìn tên KDF. Kết hợp runbook, rate limit, capacity planning, audit an toàn và truyền thông rõ ràng giúp khôi phục tài khoản mà không tạo thêm đường chiếm quyền trong lúc xử lý incident.
