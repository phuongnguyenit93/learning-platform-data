# Audit hoạt động khôi phục

**Audit hoạt động khôi phục tài khoản** là việc ghi lại những sự kiện bảo mật quan trọng trong quá trình người dùng lấy lại quyền truy cập, để hệ thống có thể trả lời: **đã có yêu cầu gì, khi nào, qua phương thức nào, ai hoặc thành phần nào thực hiện, quyết định của chính sách là gì và những thay đổi nào thực sự được ghi nhận?** Audit giúp điều tra sự cố, phát hiện hành vi bất thường, kiểm soát hoạt động hỗ trợ thủ công và chứng minh một số bước đã được thực hiện theo quy trình.

Bài thuộc chương **Khôi phục tài khoản** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Phạm vi module là lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, phân biệt **password hashing một chiều** với mã hóa có thể giải mã, lựa chọn **Argon2id, bcrypt, scrypt, PBKDF2**, dùng salt riêng, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. Trong bối cảnh đó, audit cần bao quát **reset token, khôi phục MFA/passkey, đổi phương thức liên hệ, thao tác hỗ trợ và các phiên đăng nhập** liên quan, nhưng tuyệt đối **không ghi mật khẩu gốc hoặc các bí mật có thể dùng để chiếm tài khoản**.

> **Nguyên tắc:** audit phải **đủ thông tin để điều tra** nhưng **không tạo kho bí mật thứ hai**. Ghi nhận hành động, kết quả, dấu thời gian, chủ thể và bằng chứng chính sách ở mức cần thiết; không ghi password, raw reset token, OTP, recovery code, session token, pepper hoặc toàn bộ password hash vào log.

## 1. Tại sao khôi phục tài khoản cần audit riêng?

Đăng nhập bằng mật khẩu dựa trên việc server xác minh một ứng viên với password hash đã lưu. Trong **khôi phục tài khoản**, người dùng có thể **không biết hoặc không thể sử dụng mật khẩu/MFA hiện tại**. Hệ thống phải cho phép một con đường khác, chẳng hạn liên kết qua email đã xác minh, recovery code, passkey khác hoặc xác minh danh tính có kiểm soát.

Đây là con đường nhạy cảm: nếu thiết kế yếu, kẻ tấn công có thể **đi vòng những biện pháp bảo vệ thường dùng ở đăng nhập**. Audit cần giúp trả lời ít nhất:

1. Một yêu cầu khôi phục có thực sự được tạo không? Từ endpoint/kênh nào, vào lúc nào?
2. Có bao nhiêu lần cấp lại hoặc dùng sai token? Có dấu hiệu dò đoán, spam hay quấy rối không?
3. Bước xác minh quyền kiểm soát kênh khôi phục đã đạt theo **chính sách nào**? Có thao tác override không?
4. Việc thay password hash, gỡ MFA, thêm passkey hoặc đổi email khôi phục **có được commit thành công** không?
5. Reset token đã được tiêu thụ một lần và những token liên quan đã bị vô hiệu hóa chưa?
6. Các phiên đăng nhập/refresh token cũ đã được xử lý theo chính sách chưa? Có đăng nhập bất thường ngay sau đó không?
7. Có nhân viên hỗ trợ hoặc quản trị viên can thiệp không? Vai trò, căn cứ và phê duyệt nào đi kèm?
8. Người dùng đã được thông báo về thay đổi quan trọng chưa, và thông báo có được gửi thành công không?

Không có audit phù hợp, đội ứng phó sự cố có thể thấy **“mật khẩu đã đổi”** mà không biết đó là một lần reset hợp lệ, quy trình hỗ trợ sai, hay một token bị đánh cắp. Ngược lại, ghi log quá nhiều bí mật sẽ khiến chính hệ thống audit trở thành mục tiêu tấn công.

## 2. Audit trail, application log, security alert và thông báo người dùng khác nhau thế nào?

| Thành phần | Mục tiêu | Ví dụ | Ranh giới |
| --- | --- | --- | --- |
| **Audit trail** | Lưu lịch sử sự kiện và quyết định có thể kiểm tra lại | `ACCOUNT_RECOVERY_COMPLETED`, actor, policy version, thời gian | Không chứa secret; cần tính toàn vẹn và thời hạn lưu |
| **Application/diagnostic log** | Chẩn đoán lỗi hệ thống | DB timeout, SMTP retry, KDF resource error | Không ghi request body, raw token hoặc dữ liệu nhạy cảm |
| **Security monitoring/alert** | Phát hiện hành vi cần điều tra sớm | Nhiều lần reset thất bại, nhiều tài khoản từ một nguồn | Là tín hiệu, không tự chứng minh đã có tấn công |
| **Thông báo người dùng** | Giúp chủ tài khoản nhận biết hoạt động nhạy cảm | “Mật khẩu đã được đặt lại” | Không tiết lộ token, mật khẩu mới hay thông tin nội bộ |
| **Trạng thái xác thực** | Quyết định có được cấp/thu hồi quyền hay không | Reset token đã dùng, MFA chưa hoàn tất | Không được suy từ việc log đã ghi thành công |

**Audit không phải kiểm soát phòng ngừa thay thế.** Một sự kiện `RECOVERY_TOKEN_ACCEPTED` trong log không làm token an toàn hơn; tính an toàn đến từ entropy, TTL, phạm vi mục đích, một lần sử dụng và xác minh đúng. Audit giúp **quan sát, phát hiện sai lệch và điều tra** sau hoặc trong quá trình thực hiện.

**Thông báo người dùng cũng không đồng nghĩa audit.** Email cảnh báo có thể đến chậm hoặc thất bại; sự kiện đổi mật khẩu đã commit vẫn phải có dấu vết nội bộ bền vững. Không nên rollback một thay đổi mật khẩu thành công chỉ vì dịch vụ email gửi thông báo tạm không khả dụng, trừ khi chính sách kiến trúc đã thiết kế rõ ràng theo hướng khác.

## 3. Mô hình đe dọa đối với audit khôi phục

Audit cần được thiết kế từ cách đối tượng tấn công có thể lợi dụng đường khôi phục:

| Tình huống | Điều cần điều tra | Audit tối thiểu hữu ích |
| --- | --- | --- |
| **Thử email/username hàng loạt** | Endpoint có bị dùng để dò tài khoản không? | Request rate, nguồn, kết quả giới hạn ở mức nội bộ |
| **Spam email/SMS reset** | Ai bị nhắm tới, số lần phát hành và điều kiện throttle? | Số request, delivery attempt, policy decision |
| **Token reset bị đánh cắp** | Token được trình từ đâu, lúc nào, đã tiêu thụ chưa? | Sự kiện xác minh/tiêu thụ, request correlation, thuộc tính nguồn cần thiết |
| **Đua hai request cùng token** | Có hơn một lần reset thành công không? | Token record reference không bí mật, transaction outcome, credential version |
| **Bypass hoặc reset MFA qua hỗ trợ** | Ai phê duyệt và thực thi, bằng chứng nào được chấp nhận? | Actor role, workflow ID, phương thức, policy/approval reference |
| **Đổi email khôi phục rồi reset mật khẩu** | Có chuỗi thay đổi nhạy cảm trong khoảng ngắn không? | Hai sự kiện liên kết theo account và thời gian |
| **Chiếm phiên sau reset** | Session cũ đã thu hồi chưa, có sử dụng bất thường không? | Revocation outcome, session family reference, sự kiện xác thực sau reset |
| **Nhân viên xóa/sửa dấu vết** | Có thay đổi trái phép đối với hệ thống audit không? | Audit admin access/change, tính toàn vẹn, sự kiện xuất dữ liệu |

**Giới hạn nhận thức:** một sự kiện `RECOVERY_SUCCEEDED` chỉ cho biết **hệ thống đã cho phép** quy trình thành công theo trạng thái/chính sách khi đó. Nó **không tự chứng minh** người thao tác là chủ tài khoản thật. Email của nạn nhân có thể bị chiếm hoặc nhân viên hỗ trợ có thể bị lừa bằng social engineering.

## 4. Các mốc cần audit trong vòng đời khôi phục

Không chỉ log `PASSWORD_CHANGED` ở cuối. Một luồng đầy đủ có nhiều mốc:

```mermaid
flowchart TD
    A["Yêu cầu khôi phục"] --> B["Kiểm tra rate limit và điều kiện"]
    B --> C{"Có phát hành challenge hợp lệ?"}
    C -->|Không| D["Audit: bị từ chối/giới hạn"]
    C -->|Có| E["Audit: challenge issued + delivery queued"]
    E --> F["Trình token/recovery proof"]
    F --> G{"Xác minh hợp lệ?"}
    G -->|Không| H["Audit: verification rejected"]
    G -->|Có| I["Transaction: tiêu thụ proof và thay credential"]
    I --> J["Audit outbox: recovery committed"]
    J --> K["Thu hồi token/phiên liên quan"]
    K --> L["Thông báo bảo mật và giám sát"]
```

Các mốc quan trọng gồm:

1. **Request accepted/rejected:** nhận yêu cầu, input hợp lệ hay bị chặn theo chính sách chống lạm dụng.
2. **Challenge issued:** token hoặc phương thức khôi phục đã được cấp thành công theo chính sách. Không ghi **raw token**.
3. **Delivery queued/sent/failed:** tác vụ gửi tới kênh đã xác minh đã được xếp hàng, chuyển cho nhà cung cấp hay thất bại. Phân biệt **queued** với **delivered**; hệ thống thường không thể chứng minh người nhận đã đọc email.
4. **Challenge presented:** một lần thử xác minh token/recovery code được gửi; ghi kết quả nhưng không ghi giá trị bí mật.
5. **Challenge rejected:** sai, hết hạn, đã dùng, sai mục đích hoặc bị thu hồi; phân loại nguyên nhân nội bộ có kiểm soát.
6. **Recovery approved:** những yếu tố/quy tắc bắt buộc đã đạt, có mã phiên bản chính sách.
7. **Credential changed/committed:** password hash mới, MFA, passkey hoặc kênh khôi phục thực sự đã thay đổi trong database.
8. **Challenges/sessions revoked:** những token/phiên cần thu hồi được xử lý, có kết quả từng bước.
9. **User notification queued/sent/failed:** thông báo sau hành động được xử lý, có retry/idempotency.
10. **Support/admin override:** thao tác thủ công, ai thực hiện, vì sao, phê duyệt bởi ai và phần quyền nào đã dùng.

**Không ghi “success” trước khi transaction commit.** Một HTTP handler có thể đã gọi hàm cập nhật nhưng transaction sau đó rollback. Audit phải phân biệt rõ **attempted**, **approved** và **committed**.

## 5. Thiết kế taxonomy sự kiện có ý nghĩa

Các tên sự kiện nên **ổn định, rõ hành động, phân biệt kết quả** và có phiên bản schema, để truy vấn/alert không phụ thuộc vào các đoạn text tuỳ hứng.

| Event type minh họa | Khi nào phát sinh? | Severity tham khảo |
| --- | --- | --- |
| `ACCOUNT_RECOVERY_REQUESTED` | Người dùng/client bắt đầu luồng khôi phục | Thông tin |
| `ACCOUNT_RECOVERY_THROTTLED` | Request bị chặn theo rate limit/risk policy | Cảnh báo khi có mẫu bất thường |
| `RECOVERY_CHALLENGE_ISSUED` | Challenge được tạo có điều kiện | Thông tin |
| `RECOVERY_DELIVERY_QUEUED` | Thông báo chứa link/code được xếp hàng | Thông tin |
| `RECOVERY_DELIVERY_FAILED` | Gửi không thành công sau xử lý | Cảnh báo vận hành tùy mức |
| `RECOVERY_PROOF_REJECTED` | Token/code hoặc bằng chứng không hợp lệ | Chỉ báo an ninh khi lặp hoặc tăng đột biến |
| `RECOVERY_PROOF_ACCEPTED` | Bằng chứng được chấp nhận, chưa chắc credential đã đổi | Thông tin nhạy cảm |
| `ACCOUNT_RECOVERY_COMPLETED` | Thay đổi credential đã được commit | Sự kiện an ninh quan trọng |
| `RECOVERY_CHALLENGE_CONSUMED` | Token một lần đã được tiêu thụ đúng | Sự kiện an ninh |
| `RECOVERY_CHALLENGES_REVOKED` | Các challenge còn lại bị hủy | Sự kiện an ninh |
| `AUTH_SESSIONS_REVOKED` | Session/refresh token được thu hồi theo chính sách | Sự kiện an ninh |
| `RECOVERY_MFA_CHANGE_REQUESTED` | Có yêu cầu thay/gỡ yếu tố MFA trong recovery | Cần đánh giá rủi ro |
| `RECOVERY_MFA_FACTOR_CHANGED` | Yếu tố MFA/passkey được thay thành công | Mức cao |
| `RECOVERY_CONTACT_CHANGED` | Email/điện thoại khôi phục được thay | Mức cao |
| `RECOVERY_SUPPORT_OVERRIDE` | Nhân viên dùng quyền ngoại lệ | Mức cao; có audit phê duyệt |
| `RECOVERY_SECURITY_NOTICE_QUEUED` | Cảnh báo tới người dùng được xếp hàng sau commit | Thông tin |

**Severity trong bảng chỉ là gợi ý thiết kế**: một tổ chức có thể dùng hệ thống phân loại khác. Không tự gửi cảnh báo pager mỗi lần người dùng quên mật khẩu; nên dựa trên mẫu hành vi, loại sự kiện và độ nhạy tài khoản.

### Phân biệt các trạng thái có vẻ giống nhau

- `RECOVERY_PROOF_ACCEPTED` không đồng nghĩa `ACCOUNT_RECOVERY_COMPLETED`.
- `RECOVERY_DELIVERY_QUEUED` không đồng nghĩa email đã được người nhận đọc.
- `AUTH_SESSIONS_REVOKED` không đồng nghĩa mọi access token tự chứa đã hết hạn ngay nếu hệ thống chưa có cơ chế thu hồi/kiểm tra phù hợp.
- `PASSWORD_HASH_UPDATED` chỉ phản ánh dữ liệu được lưu; không thay cho thông tin về **phương thức phê duyệt** thay đổi đó.
- `RECOVERY_SUPPORT_OVERRIDE` cần phân biệt **yêu cầu**, **phê duyệt** và **thực thi**, vì đó có thể là ba actor khác nhau.

## 6. Cấu trúc một bản ghi audit an toàn

Một sự kiện audit nên có các trường mà **server tự tạo hoặc xác nhận**, tránh phụ thuộc vào chuỗi tự khai của client:

| Trường | Mục đích | Lưu ý an toàn |
| --- | --- | --- |
| `event_id` | Định danh duy nhất để deduplicate và đối soát | Dùng ID do server tạo, không mang token |
| `event_type`, `schema_version` | Loại sự kiện và phiên bản cấu trúc | Tránh đổi ý nghĩa âm thầm |
| `occurred_at_utc` | Thời điểm sự kiện thực tế | Đồng hồ đồng bộ, UTC, giữ thứ tự tương đối |
| `recorded_at_utc` | Thời điểm audit được lưu/nhận | Có thể khác `occurred_at` khi gửi qua queue |
| `recovery_flow_id` | Liên kết các bước của một quy trình | ID ngẫu nhiên phía server, **không phải reset token** |
| `request_id`, `trace_id` | Truy ngược request/transaction liên quan | Không chèn secret vào tracing metadata |
| `subject_ref` | Tài khoản chịu tác động | ID nội bộ hoặc định danh thay thế có kiểm soát |
| `actor_type`, `actor_ref` | Người dùng, support, service hoặc system | Không mặc định client tự khai là actor đáng tin |
| `channel`, `method` | Email, passkey, recovery code, help desk... | Không log nội dung token/code |
| `decision`, `outcome` | Được chấp thuận/từ chối, đã commit hay thất bại | Không nhầm policy decision với DB outcome |
| `policy_version` | Chính sách được dùng lúc quyết định | Hữu ích khi chính sách thay đổi |
| `approval_ref` | Liên kết đến phê duyệt thủ công được kiểm soát | Không nhúng tài liệu định danh nhạy cảm nguyên bản |
| `network_context` | Một phần tín hiệu nguồn để điều tra | IP/UA có thể là dữ liệu cá nhân và do client tác động |
| `credential_version_before/after` | Truy trạng thái khi đổi mật khẩu | Không lưu hash, salt hay secret |
| `transaction_ref` | Nối event với thay đổi DB thực sự | Không ghi password hoặc token vào bản ghi |

Không phải mọi sự kiện đều có đủ các trường. Ví dụ, một yêu cầu reset với **identifier chưa được xác nhận** chưa chắc có `subject_ref`. Nếu gán ngay email nhập vào `subject_ref` rồi ghi audit như **tài khoản đã xác minh**, log có thể tạo bằng chứng sai.

### Ví dụ JSON **không chứa bí mật**

```json
{
  "schema_version": 1,
  "event_id": "evt_7d8f27",
  "event_type": "ACCOUNT_RECOVERY_COMPLETED",
  "occurred_at_utc": "2026-11-29T10:00:00Z",
  "recorded_at_utc": "2026-11-29T10:00:01Z",
  "recovery_flow_id": "flow_b3e012",
  "request_id": "req_8a4d99",
  "subject_ref": "usr_internal_204",
  "actor_type": "self_service_recovery",
  "channel": "verified_email",
  "method": "opaque_reset_token",
  "decision": "approved",
  "outcome": "committed",
  "policy_version": "recovery-policy-v3",
  "credential_version_before": 12,
  "credential_version_after": 13
}
```

Các ID, timestamp và policy version trên là **dữ liệu minh họa**, không trỏ tới người dùng thật. Không nên nhúng thêm `token`, `otp`, `new_password`, `password_hash`, `authorization`, `cookie` hoặc `reset_link` vào JSON để “tiện debug”.

**Mốc thời gian** giúp tái dựng sự kiện nhưng một thứ tự có vẻ hợp lý trong log chưa chứng minh mọi thao tác có quan hệ nhân quả. Khi có nhiều máy/queue, cần kết hợp `recovery_flow_id`, `transaction_ref` và trạng thái commit để hiểu chính xác.

## 7. Những dữ liệu **không bao giờ nên ghi** vào audit

Audit thường có phạm vi truy cập rộng hơn kho xác thực gốc. Nếu log chứa đầy đủ các secret, việc làm đúng password hashing và token storage sẽ bị vô hiệu về mặt thực tế.

| Dữ liệu | Vì sao nguy hiểm nếu ghi lại? | Thay thế phù hợp |
| --- | --- | --- |
| **Mật khẩu cũ/mới, mật khẩu thử sai** | Truy cập audit tương đương lấy plaintext | Chỉ ghi kết quả/loại hành động |
| **Raw reset token, toàn bộ URL chứa token** | Có thể trực tiếp đặt mật khẩu khi token còn hiệu lực | `recovery_flow_id`, event ID, trạng thái token |
| **OTP/MFA code, recovery code, backup code** | Có thể vượt qua yếu tố xác thực hoặc khôi phục | Ghi phương thức và kết quả, không ghi giá trị |
| **Passkey private key, TOTP seed** | Bí mật xác thực lâu dài | Ghi credential ID an toàn/nội bộ, loại thay đổi |
| **Session cookie, access/refresh token, API key** | Cho phép chiếm phiên hoặc truy cập API | Session family reference không mang quyền |
| **Pepper, KMS secret, private key** | Lộ bí mật hạ tầng | Ghi mã phiên bản chính sách hoặc key alias không nhạy cảm nếu thực sự cần |
| **Password hash đầy đủ, salt, encoded PHC** | Tạo bản sao dữ liệu cho tấn công ngoại tuyến | Ghi thuật toán và thay đổi policy ở mức cần thiết |
| **Tài liệu định danh/selfie nguyên bản** | Rủi ro riêng tư rất cao, có thể không cần cho audit | Trỏ đến hồ sơ xác minh có kiểm soát và thời hạn lưu riêng |
| **Email/SMS body chứa link reset** | Chứa bearer credential | Ghi delivery job ID/trạng thái, không ghi body |
| **Request/response body nguyên bản** | Có thể chứa toàn bộ các giá trị trên | Log cấu trúc trường được allowlist |

**Không lưu một phần token hoặc vài ký tự mật khẩu** để tiện hỗ trợ. Trong hệ thống có khả năng kết hợp nhiều log, ngay cả phần đầu/cuối secret cũng có thể tăng rủi ro và tạo thói quen xử lý sai.

Đồng thời, cần rà soát **reverse proxy, API gateway, CDN, web server, APM, trace, crash report, message broker, email provider và hỗ trợ khách hàng**: một trường có thể được redact trong application audit nhưng lại bị ghi nguyên vẹn trong access log.

### Digest của reset token có nên ghi audit không?

Việc lưu **SHA-256 digest của token CSPRNG entropy cao** trong **bảng reset token** có thể phù hợp để xác minh token. Nhưng audit thường **không cần** ghi cả digest đó: nó tạo một mối liên kết bền vững giữa log và secret record, làm tăng dữ liệu nhạy cảm cần bảo vệ. Nên dùng **ID bản ghi không mang quyền** hoặc `recovery_flow_id` do server tạo để đối soát, với phân quyền phù hợp.

## 8. Quyền riêng tư: log ít nhưng vẫn điều tra được

Thao tác khôi phục thường chạm tới **email, số điện thoại, IP, User-Agent, thiết bị, vị trí và phương thức xác minh**. Chúng có thể là dữ liệu cá nhân. Audit phải tuân theo mục đích sử dụng, quyền truy cập, thời hạn lưu và chính sách bảo vệ dữ liệu áp dụng.

### Một số lựa chọn thiết kế

- **Định danh nội bộ:** chỉ ghi `subject_ref` sau khi account đã được xác định theo logic server. Không ghi nguyên identifier người dùng nhập trong mọi sự kiện thất bại.
- **Pseudonym hóa:** có thể dùng giá trị tham chiếu hoặc **HMAC có khóa quản lý riêng** để liên kết sự kiện theo identifier mà không lưu trực tiếp email. Giá trị HMAC ổn định vẫn có thể được coi là dữ liệu cá nhân/pseudonymous; bảo vệ khóa và cân nhắc khả năng liên kết lâu dài.
- **Ngữ cảnh mạng:** chỉ ghi IP hoặc thành phần/độ chi tiết thực sự cần cho giám sát, với thời hạn lưu và quyền truy cập phù hợp. Đừng suy ra danh tính chắc chắn từ IP hoặc User-Agent.
- **Dữ liệu hỗ trợ thủ công:** lưu `approval_ref` trỏ đến hồ sơ với quyền chặt chẽ, tránh sao chép toàn bộ ảnh giấy tờ, câu trả lời bảo mật hoặc bản ghi cuộc gọi vào audit.
- **Tách cấp độ truy cập:** kỹ sư vận hành cần thống kê lỗi có thể không cần nhìn thấy toàn bộ dữ liệu của chủ tài khoản; chỉ nhóm điều tra được phép truy sâu.
- **Retention:** xác định thời hạn theo mục đích, rủi ro, yêu cầu tổ chức/pháp luật; không giữ vô thời hạn chỉ vì “log có thể hữu ích”.

**Pseudonymization không phải ẩn danh tuyệt đối.** Nếu một người có quyền truy vấn dữ liệu đối chiếu hoặc khóa HMAC, họ có thể liên kết các sự kiện. Cần kiểm soát quyền và ghi audit truy cập chính hệ thống audit.

## 9. Ghi audit **cùng** thay đổi credential để tránh mất dấu vết

Một thiết kế nguy hiểm:

```python
# ANTI-PATTERN: ghi password trước, audit sau ở hai bước rời rạc.
database.set_new_password_hash(user_id, new_hash)
audit_service.emit("ACCOUNT_RECOVERY_COMPLETED", user_id)
```

Nếu database commit thành công nhưng tiến trình chết hoặc audit service lỗi, mật khẩu đã đổi **không có bản ghi audit**. Ngược lại, nếu ghi `COMPLETED` trước rồi transaction đổi mật khẩu rollback, audit lại báo thành công giả.

### Mẫu transactional outbox

Một cách phổ biến là lưu **thay đổi credential** và **outbox event** trong cùng transaction của database nguồn:

```text
Trong cùng một DB transaction:
  1. Kiểm tra và tiêu thụ reset token đủ điều kiện (one-time)
  2. Cập nhật password hash mới và credential_version
  3. Thu hồi các challenge liên quan cần xử lý trong DB này
  4. INSERT outbox event ACCOUNT_RECOVERY_COMPLETED
  5. COMMIT tất cả hoặc ROLLBACK tất cả

Sau commit:
  outbox worker -> kho audit có kiểm soát
                -> phát hiện bất thường / cảnh báo
                -> notification / session-revocation workers
```

**Những điều cần làm rõ:**

1. Sự kiện `COMPLETED` chỉ được coi là thực sự phát sinh khi transaction chứa thay đổi credential **đã commit**.
2. Outbox worker có thể gửi lại cùng sự kiện khi retry; phía nhận cần **idempotency** theo `event_id`. “At-least-once delivery” không tự bảo đảm đúng một bản ghi nếu thiếu deduplication.
3. Không xóa outbox trước khi có cơ chế xác nhận đã chuyển/ghi bền vững. Theo dõi **backlog, retry, dead-letter** và cảnh báo khi không chuyển được.
4. Audit store ở hệ thống khác không tự nằm trong transaction DB gốc. Outbox giúp tránh khoảng trống giữa **đổi mật khẩu** và **tạo sự kiện bền vững**, nhưng quy trình downstream vẫn cần kiểm soát lỗi.
5. Nếu một hành động rủi ro cao bắt buộc phải có audit bền vững theo chính sách, hệ thống cần thiết kế **fail closed hoặc cơ chế lưu bền thay thế**, không tự động bỏ qua ghi event chỉ để thao tác được “thành công”.
6. Event nên chứa **trạng thái và tham chiếu**, không đưa mật khẩu, token hoặc hash gốc vào payload outbox để “đối soát”.

### Mã giả Python cho transaction

```python
# PSEUDOCODE: db, policy, hasher và outbox là giao diện giả định.
def complete_recovery(token_digest, proposed_password, context):
    if not policy.allow_new_password(proposed_password):
        return public_password_policy_error()

    # KDF chạy trước transaction để hạn chế thời gian giữ khóa DB.
    # Hash được sinh bằng Argon2id (hoặc KDF hiện hành) và SALT MỚI.
    new_encoded_hash = hasher.hash(proposed_password)

    with db.transaction() as tx:
        token = tx.consume_token_if_eligible(
            digest=token_digest,
            purpose="password_reset",
            now_utc=tx.database_now(),
        )
        if token is None:
            tx.rollback()
            return public_invalid_or_expired_link()

        changed = tx.update_password_if_version_matches(
            user_id=token.user_id,
            expected_version=token.credential_version,
            new_password_hash=new_encoded_hash,
        )
        if not changed:
            tx.rollback()
            return public_invalid_or_expired_link()

        tx.revoke_related_recovery_tokens(token.user_id)

        event = {
            "event_id": tx.new_event_id(),
            "event_type": "ACCOUNT_RECOVERY_COMPLETED",
            "schema_version": 1,
            "recovery_flow_id": token.flow_id,
            "subject_ref": token.user_id,
            "actor_type": "self_service_recovery",
            "outcome": "committed",
            "policy_version": policy.version,
            "request_id": context.safe_request_id,
            # KHÔNG ghi token, mật khẩu, password hash, session ID gốc.
        }
        tx.insert_audit_outbox_event(event)
        tx.commit()

    # Sau commit: workers độc lập xử lý audit, session và notification.
    return public_password_reset_success()
```

Đoạn trên chỉ minh họa thứ tự và ranh giới transaction, không phải mã production hoàn chỉnh. Trong hệ thống thật còn có kiểm tra token đã hết hạn/chưa dùng, rate limit, giao dịch đồng thời, quyền khôi phục, xử lý lỗi DB và chính sách xoay phiên. Điều quan trọng với **audit** là không có trường hợp **credential đã đổi nhưng bản ghi outbox bắt buộc chưa được commit**.

## 10. Tính toàn vẹn, chống sửa/xóa và kiểm soát truy cập audit

Audit có ít giá trị nếu chính người gây sự cố có thể sửa hoặc xóa dấu vết mà không để lại bằng chứng.

### Lớp bảo vệ thiết yếu

- **Append-only ở lớp ứng dụng:** thao tác ghi thêm event; không cập nhật ý nghĩa của sự kiện cũ. Nếu cần sửa dữ liệu, tạo một **sự kiện hiệu đính** thay vì ghi đè.
- **Tách quyền:** dịch vụ khôi phục chỉ có quyền ghi event/outbox cần thiết; không có quyền xóa kho audit dài hạn. Nhóm vận hành đọc theo vai trò.
- **Kho lưu bền và kiểm soát retention:** áp dụng phân quyền, sao lưu, chính sách xóa theo yêu cầu và bảo vệ chống chỉnh sửa trái phép. Một số hệ thống dùng WORM/object lock khi phù hợp.
- **Kiểm tra tính toàn vẹn:** có thể dùng chữ ký/HMAC, chuỗi băm giữa các bản ghi, đối soát batch và lưu mốc kiểm chứng ở hệ thống tách biệt. Quản lý khóa kiểm chứng riêng và có kế hoạch rotation.
- **Audit chính audit:** đọc, export, thay đổi retention, cấu hình collector, gỡ alert và sửa quyền truy cập log cần có dấu vết độc lập.
- **Bảo vệ kênh gửi:** TLS, xác thực service-to-service, giới hạn topic/queue và chống ghi event giả.

**Không nên nói “append-only = không thể bị sửa”**. DBA có đặc quyền cao, người quản trị storage hoặc kẻ tấn công kiểm soát key vẫn có thể tác động lên hệ thống nếu thiếu lớp độc lập. Tamper-evident giúp **phát hiện** một số thay đổi, không tự làm log bất biến tuyệt đối.

### Đảm bảo chính xác của event

Sự kiện audit cần phản ánh **nguồn đáng tin cậy**. Đừng lấy `actor_role="admin"` từ body HTTP để chứng minh quản trị viên đã thao tác; role phải được xác định từ hệ thống phân quyền và phiên đã xác thực. Đừng ghi `verified=true` chỉ vì frontend gửi trường đó.

Với tác vụ bất đồng bộ, lưu rõ thời điểm `occurred_at`, `recorded_at` và kết quả mỗi bước. Đồng hồ của các máy có thể lệch; cần đồng bộ thời gian và sử dụng correlation ID/transaction reference để hỗ trợ tái dựng.

## 11. Audit khi khôi phục MFA, passkey và thay kênh liên hệ

Khôi phục tài khoản không nhất thiết chỉ là **đặt mật khẩu mới**. Người dùng có thể mất điện thoại nhận OTP, khóa bảo mật, passkey hoặc quyền truy cập email. Những hành động sau có thể khiến hệ thống **hạ mức bảo vệ** nếu bị lạm dụng.

| Hành động nhạy cảm | Audit cần ghi | Kiểm soát đi kèm |
| --- | --- | --- |
| **Bỏ/đặt lại MFA** | Yêu cầu, phương pháp xác minh, policy/approval, actor, kết quả | Chứng minh quyền đủ mạnh; không để reset password tự gỡ MFA |
| **Thêm/xóa passkey** | Thay đổi loại credential, credential ref, actor, thời gian | Yêu cầu xác thực lại hoặc recovery assurance phù hợp |
| **Đổi email/số điện thoại khôi phục** | Giá trị tham chiếu trước/sau ở mức phù hợp, phương thức phê duyệt | Thông báo qua kênh cũ nếu còn an toàn, thời gian chờ khi cần |
| **Sử dụng recovery code** | Code slot hoặc recovery item ID không bí mật, outcome, lần dùng | Code chỉ dùng một lần, lưu kiểm tra phù hợp, không log code |
| **Support override** | Ticket/case ref, tác nhân thực hiện, phê duyệt, căn cứ policy, thay đổi thực tế | Xác minh độc lập, phân tách nhiệm vụ, giám sát đặc biệt |
| **Khôi phục tài khoản đặc quyền** | Mọi thay đổi credential và session, actor, policy, review | Kiểm soát tăng cường và phê duyệt ngoài kênh có rủi ro |

**Lưu ý về mức tin cậy:** một reset token gửi tới email có thể phù hợp để đổi **mật khẩu** theo chính sách nhưng **không mặc định đủ** để xóa tất cả yếu tố MFA hoặc đổi email chính. Hệ thống cần định nghĩa yêu cầu bằng chứng theo **độ nhạy của từng hành động**, rồi audit cả quyết định lẫn kết quả.

### Hành động của nhân viên hỗ trợ

Một nhân viên hỗ trợ có thể giúp chủ tài khoản khôi phục trong trường hợp đặc biệt. Nhưng luồng hỗ trợ có rủi ro **social engineering** và lạm dụng đặc quyền, nên audit cần làm rõ:

1. Ai đã **mở case** và ai là nhân viên thực hiện?
2. Phương thức xác minh nào được sử dụng, và chính sách nào cho phép? Không ghi nguyên câu trả lời bảo mật hoặc tài liệu bí mật vào audit.
3. Có cần người thứ hai phê duyệt không? `approval_ref` nào xác nhận?
4. Quyền được cấp có đúng phạm vi và thời gian không?
5. Có sự kiện nào đã **thực sự commit**: đổi password, xóa MFA, thay email, thu hồi session?
6. Chủ tài khoản có được thông báo qua kênh độc lập không?

Không cho phép nhân viên “đọc lại mật khẩu cũ” để giúp người dùng: hệ thống password hashing đúng **không có cơ chế giải mã** mật khẩu gốc. Hỗ trợ phải thực hiện một quy trình đặt lại hoặc khôi phục được kiểm soát.

## 12. Dùng audit để phát hiện hành vi bất thường

Audit trở nên hữu ích khi được kết hợp với **phát hiện và phản ứng** theo tín hiệu bảo mật. Không nên chỉ giữ log để tra cứu sau vài tháng.

Một số mẫu nên giám sát:

- Nhiều yêu cầu recovery từ **cùng nguồn** tới nhiều identifier trong thời gian ngắn.
- Một tài khoản nhận **liên tục nhiều liên kết reset**, hoặc nhiều thất bại sử dụng token/code rồi có lần thành công.
- **Reset thành công ngay sau khi đổi phương thức liên hệ**, đặc biệt từ thiết bị/kênh không quen thuộc.
- **Gỡ MFA hoặc thêm passkey mới** trong quá trình recovery, rồi xuất hiện đăng nhập hoặc hành động rủi ro.
- Một nhân viên hỗ trợ thực hiện **nhiều override bất thường** hoặc vượt ngưỡng/phạm vi được phân quyền.
- Thao tác khôi phục liên quan tới tài khoản đặc quyền, dịch vụ quản trị hoặc tổ chức có mức rủi ro cao.
- Kho audit **mất dữ liệu, backlog tăng, collector bị tắt** hoặc thay đổi quyền truy cập/log retention bất thường.

### Ví dụ bảng tín hiệu và phản ứng

| Tín hiệu | Hành động gợi ý | Cần tránh |
| --- | --- | --- |
| Tăng đột biến request reset từ một nguồn | Rate limit, xác minh chống bot, giám sát | Tự kết luận tất cả là tấn công; IP chia sẻ có thể hợp lệ |
| Nhiều code/token bị từ chối | Giới hạn thử, tăng quan sát, hỗ trợ người dùng | Log token/code từng lần để “đối chiếu” |
| Recovery thành công rồi đổi email + MFA | Yêu cầu kiểm tra tăng cường, cân nhắc đình chỉ phiên rủi ro | Tự động khóa vĩnh viễn chỉ từ một tín hiệu |
| Support override ngoài giờ/ngoài scope | Alert security, kiểm tra ticket và phê duyệt | Tiết lộ tài liệu định danh cho mọi người có quyền xem dashboard |
| Audit outbox tồn đọng lâu | Alert vận hành, kiểm tra retry/collector | Bỏ event hoặc đánh dấu “delivered” khi chưa chắc lưu bền |

**Ngưỡng số lượng, thời gian và điểm rủi ro cần được hiệu chỉnh** theo sản phẩm, quy mô, nhóm người dùng và tỷ lệ sai báo. Không có một ngưỡng như “5 lần trong 10 phút” phù hợp cho mọi hệ thống. Cần kiểm tra chất lượng tín hiệu, độ trễ phát hiện và khả năng phản ứng mà không gây khóa nhầm hàng loạt.

### Một chuỗi sự kiện đáng chú ý

```text
09:00 RECOVERY_CONTACT_CHANGED
09:03 ACCOUNT_RECOVERY_REQUESTED
09:04 RECOVERY_CHALLENGE_ISSUED
09:05 RECOVERY_PROOF_ACCEPTED
09:05 ACCOUNT_RECOVERY_COMPLETED
09:06 RECOVERY_MFA_FACTOR_CHANGED
09:07 AUTH_SESSION_CREATED  (nguồn mới)
```

Các mốc trên **chỉ là ví dụ mô phỏng**. Chuỗi này đáng xem xét vì một số **yếu tố bảo vệ đã thay đổi gần nhau**, nhưng không tự chứng minh có chiếm quyền tài khoản. Cần đối chiếu nguồn, phê duyệt, trạng thái trước/sau, kênh thông báo và phản hồi người dùng.

## 13. Thử nghiệm tính đầy đủ và đúng đắn của audit

Một hệ thống được xem là có audit tốt không chỉ khi bảng `audit_events` có dữ liệu, mà khi **mọi trường hợp quan trọng** tạo đúng sự kiện, không ghi secret và vẫn nhất quán khi có lỗi/race.

| Tình huống kiểm thử | Điều cần kiểm chứng |
| --- | --- |
| Identifier không tồn tại yêu cầu reset | Phản hồi công khai trung tính; log không giả khẳng định account có thật |
| Identifier có thật yêu cầu reset | Event request/challenge/delivery đúng mốc; không log raw token |
| Reset token sai/hết hạn/đã dùng | Audit thất bại theo policy; không tiết lộ trạng thái chi tiết ra client |
| Token hợp lệ, password hash mới commit | Event `COMPLETED` và outbox commit cùng thay đổi credential |
| KDF lỗi hoặc policy không đạt | Không đổi password, không ghi event thành công giả |
| Hai request dùng cùng token đồng thời | Chỉ một transaction commit, không có hai event thành công |
| Reset và đổi mật khẩu trong phiên diễn ra cùng lúc | Version/locking ngăn ghi đè ngoài ý muốn; audit phân biệt kết quả |
| SMTP/notification lỗi sau commit | Password state nhất quán; audit có event notification failure và retry |
| Audit collector mất kết nối | Outbox giữ sự kiện, backlog/alert hoạt động, không âm thầm bỏ mất |
| Support override không có phê duyệt | Bị từ chối, ghi actor và policy decision; không thay credential |
| Support override hợp lệ | Ghi case ref, approver, actor, credential change và notification |
| Đổi MFA/passkey qua recovery | Event loại riêng, chính sách xác minh phù hợp, không xóa yếu tố khác âm thầm |
| Log export hoặc thay đổi retention | Có audit truy cập/quản trị kho log, áp dụng phân quyền |

### Kiểm thử redaction đầu cuối

Tạo dữ liệu giả có dấu hiệu nhận diện rõ ràng (ví dụ `TEST_SECRET_NOT_FOR_LOGS`) rồi chạy quy trình trong môi trường kiểm thử được phép. Sau đó kiểm tra **toàn bộ** kênh log được cho phép đọc:

```text
Application audit -> DB/outbox -> queue -> collector -> SIEM
HTTP ingress/proxy -> access log
Email job -> provider log
APM/tracing -> error report
Support case -> ticket attachment
```

Không có log chứa **mật khẩu, reset token, recovery code, TOTP seed, JWT/cookie hoặc URL đầy đủ mang token**. Chỉ kiểm tra một hàm `audit.emit()` trong mã nguồn là chưa đủ để bảo đảm những thành phần khác không vô tình lưu secret.

### Kiểm thử tamper và idempotency

- Thử gửi lại cùng `event_id` nhiều lần: kho nhận nên tránh tính một thay đổi thành nhiều sự kiện khác nhau mà không lưu thông tin retry cần thiết.
- Thử sửa hoặc xóa bản ghi bằng quyền ứng dụng thông thường: thao tác trái phép phải bị chặn và ghi nhận.
- Thử ngắt mạng giữa commit DB và truyền outbox: khi hệ thống phục hồi, sự kiện cần được gửi lại đúng.
- Thử đảo thứ tự event khi queue gửi trễ: dashboard và điều tra phải dựa vào thời gian/correlation, không coi thứ tự nhận luôn là thứ tự xảy ra.
- Thử mất đồng bộ đồng hồ: điều tra không được suy từ timestamp đơn lẻ rằng một bước chắc chắn xảy ra trước bước khác.

## 14. Liên hệ với password hashing và chuyển đổi thuật toán

Khôi phục mật khẩu thường kết thúc bằng **tạo password hash mới**. Bản ghi mới cần dùng salt ngẫu nhiên riêng từ **CSPRNG**, password KDF chuyên dụng và tham số được đo trên hạ tầng:

| Thuật toán | Đặc tính cần hiểu | Audit ở mức nào? |
| --- | --- | --- |
| **Argon2id** | KDF memory-hard với `memory_cost`, `time_cost`, `parallelism` | Có thể ghi identifier của **policy version**; không log chuỗi PHC/password |
| **scrypt** | KDF có chi phí bộ nhớ theo `N,r,p` | Ghi chính sách áp dụng nếu cần; không ghi derived key |
| **bcrypt** | Salt + cost, nhiều triển khai giới hạn đầu vào **72 byte** | Ghi sự kiện nâng cấp KDF legacy, không log plaintext |
| **PBKDF2** | Lặp HMAC/PRF theo iterations, chủ yếu tăng chi phí tính | Ghi policy/version đủ cho kiểm toán, không ghi salt/hash vào audit |

Password hashing **không phải mã hóa có thể giải mã**. Hệ thống không nên tạo log chứa mật khẩu cũ/mới để hỗ trợ rehash. Khi người dùng reset thành công, thư viện tạo **hash mới từ mật khẩu mới**, không thể suy mật khẩu gốc từ hash cũ. Với tài khoản legacy, audit nên ghi **loại chuyển đổi** và trạng thái, không xuất bản ghi hash gốc.

### Audit sự kiện nâng cấp hash

Một ứng dụng có thể rehash khi đăng nhập sau khi xác minh mật khẩu đúng, hoặc tạo hash mới khi reset. Các trường hợp đó cần phân biệt:

- `PASSWORD_REHASHED_AFTER_LOGIN`: cùng mật khẩu vừa xác minh, chuyển sang chính sách mới với salt mới.
- `PASSWORD_RESET_COMPLETED`: người dùng đặt **mật khẩu mới** qua luồng recovery đã được ủy quyền.
- `PASSWORD_CHANGED_AUTHENTICATED`: đổi mật khẩu từ phiên đăng nhập đủ quyền, theo chính sách reauthentication.

Ba sự kiện đều có thể dẫn đến `password_hash` thay đổi, nhưng ý nghĩa **quyền và quy trình** khác nhau. Phân loại giúp điều tra chính xác và tránh kết luận sai rằng mọi thay đổi hash đều là “người dùng quên mật khẩu”.

**Lưu ý:** một reset thành công **không thu hồi** hash/password cũ đã bị đánh cắp ở bản dump trước đó. Nếu nghi ngờ lộ dữ liệu, cần xem xét chính sách reset, đổi password tại những dịch vụ tái sử dụng, thu hồi phiên, cảnh báo người dùng và điều tra lỗ hổng nguồn.

## 15. Tình huống thực hành: nhân viên hỗ trợ bỏ MFA trước khi reset mật khẩu

**Bối cảnh giả định:** một khách hàng cho biết bị mất thiết bị MFA và không truy cập được email cũ. Một nhân viên hỗ trợ xác minh bằng thông tin dễ thu thập công khai, sau đó tạm tắt MFA và đổi email khôi phục để khách hàng yêu cầu reset mật khẩu. Vài phút sau có đăng nhập từ thiết bị chưa từng thấy. Một tuần sau khách hàng nói chưa từng liên hệ hỗ trợ.

Nhóm an ninh tìm được duy nhất log:

```text
2026-11-29 10:02 password updated user=204
2026-11-29 10:05 login success user=204
```

Log này **thiếu ngữ cảnh**: mật khẩu thay từ self-service hay help desk? MFA bị đổi khi nào? Ai phê duyệt? Email nào được sử dụng? Có thông báo tới kênh cũ không?

### Audit trail cải thiện

```text
10:00 RECOVERY_SUPPORT_CASE_OPENED  case=C918 actor=support_17
10:01 RECOVERY_IDENTITY_CHECKED     case=C918 method=policy_v3
10:02 RECOVERY_OVERRIDE_REQUESTED   case=C918 action=mfa_reset
10:03 RECOVERY_OVERRIDE_APPROVED    case=C918 approver=reviewer_04
10:04 RECOVERY_MFA_FACTOR_CHANGED   case=C918 outcome=committed
10:05 RECOVERY_CONTACT_CHANGED      case=C918 outcome=committed
10:06 ACCOUNT_RECOVERY_COMPLETED    flow=F442 outcome=committed
10:06 AUTH_SESSIONS_REVOKED         subject=usr_internal_204
10:07 RECOVERY_SECURITY_NOTICE_QUEUED subject=usr_internal_204
10:09 AUTH_SESSION_CREATED          subject=usr_internal_204 risk=new_device
```

Các ID, giờ và tên sự kiện chỉ để mô phỏng. Một audit trail như vậy cho phép truy vấn **ai thực hiện/duyệt, phương thức xác minh, chính sách và chuỗi thay đổi**. Nó vẫn **không chứng minh danh tính khách hàng đã được xác minh đúng**: phương thức `policy_v3` có thể quá yếu, người duyệt có thể bị lừa, hoặc kênh liên hệ có thể bị chiếm.

### Những câu hỏi điều tra

1. Chính sách nào cho phép recovery khi **mất đồng thời MFA và email**? Có cần xác minh tăng cường hoặc thời gian chờ?
2. Nhân viên và người duyệt có thực sự là hai người khác nhau với quyền hợp lệ?
3. Những bằng chứng nào đã được sử dụng? Chúng có nằm trong kho có quyền hạn chặt chẽ, thay vì trong audit log công khai rộng rãi không?
4. Việc tắt MFA và đổi email có đúng thứ tự/điều kiện chính sách? Có thể gộp các bước thành một đường bypass không?
5. Có thông báo tới kênh liên hệ cũ hoặc kênh an toàn khác không, và người dùng có phản hồi?
6. Có phiên cũ chưa thu hồi hoặc token recovery khác còn hợp lệ sau khi credential thay đổi không?
7. Có hành vi tương tự trên nhiều tài khoản do cùng nhân viên hỗ trợ thực hiện không?

### Bài học từ tình huống

Audit **không thay thế quy trình xác minh mạnh**. Nếu nhân viên có thể tự phê duyệt reset MFA mà không có kiểm soát, việc ghi log chi tiết chỉ giúp phát hiện/hậu kiểm sau thiệt hại. Phòng vệ cần kết hợp **phân tách nhiệm vụ, xác minh độc lập, hạn chế quyền hỗ trợ, cảnh báo thay đổi nhạy cảm và giám sát bất thường**.

## 16. Ngộ nhận thường gặp

**“Càng log nhiều càng bảo mật.”** Sai. Log plaintext, reset token, mã MFA hoặc password hash tạo thêm bề mặt tấn công. Audit phải **đủ nhưng tối thiểu**, ưu tiên metadata sự kiện và tham chiếu không mang quyền.

**“Có event `RECOVERY_SUCCESS` nghĩa là đúng chủ tài khoản thực hiện.”** Không. Nó chỉ xác nhận quy trình **đã chấp nhận** yêu cầu. Nếu kênh email bị chiếm hoặc support bị lừa, event vẫn có thể là “success”.

**“Ghi event ngay trước UPDATE là đủ để chứng minh mật khẩu đã đổi.”** Không. Transaction có thể rollback. Audit `COMPLETED` phải gắn với **commit** hoặc phân biệt rõ trạng thái attempted/approved/committed.

**“Audit log ở cùng DB mặc định là bất biến.”** Không. Đặc quyền quản trị và lỗi cấu hình có thể cho phép sửa/xóa. Cần phân quyền, lưu độc lập khi phù hợp, đối soát, bảo vệ storage và cơ chế phát hiện sửa đổi.

**“Hash SHA-256 của token reset có thể đưa vào audit thoải mái.”** Không nên. Digest token có thể được lưu ở bảng token để verify, nhưng audit thường chỉ cần record ref/flow ID và trạng thái; tránh nhân bản dữ liệu xác thực.

**“Ẩn email trong log là đã ẩn danh tất cả.”** Không. ID ổn định, IP, device ID, correlation ID và HMAC của email có thể vẫn liên kết đến người thật; cần đánh giá dữ liệu cá nhân và quyền truy cập.

**“Bật SIEM là không cần audit các thao tác support.”** Không. SIEM chỉ phân tích tín hiệu được gửi; nếu workflow support không tạo event về actor, approval và credential change, rất khó tái dựng trách nhiệm.

**“Một event đã gửi vào queue là chắc chắn đã được lưu.”** Không. Phải kiểm soát retry/ack, outbox backlog và dedup; queue/collector có thể lỗi hoặc gửi trùng.

**“Password hashing mạnh như Argon2id là đủ để bảo vệ recovery.”** Không. Argon2id bảo vệ **mật khẩu lưu trữ**, không thay thế entropy/TTL của reset token, xác minh kênh khôi phục, MFA recovery policy hay audit.

## 17. Checklist thiết kế và câu hỏi tự kiểm tra

### Checklist audit hoạt động khôi phục

- [ ] Đã lập danh sách các sự kiện quan trọng từ **request → challenge → verification → credential change → revocation → notification**?
- [ ] Có phân biệt **attempted, rejected, approved, committed, delivered/failed** thay vì ghi một cờ `success` mơ hồ?
- [ ] Mỗi event có `event_id`, timestamp UTC, `recovery_flow_id`, actor/subject phù hợp, loại hành động, outcome và policy version khi cần?
- [ ] Không ghi mật khẩu, hash đầy đủ, reset token/digest, OTP, recovery code, session cookie, pepper hoặc URL chứa token vào audit?
- [ ] Đã kiểm tra redaction qua **proxy, trace/APM, email/queue, support ticket, SIEM** thay vì chỉ app logger?
- [ ] Có chính sách **pseudonymization, quyền truy cập, thời hạn lưu và xóa dữ liệu** phù hợp?
- [ ] Có gắn event thành công với **transaction commit**, dùng outbox hoặc phương án nhất quán tương đương?
- [ ] Collector có idempotency, retry, backlog monitoring và cảnh báo khi không thể lưu event bền vững?
- [ ] Audit store có phân quyền, chống sửa/xóa trái phép, theo dõi export/retention change và kiểm tra toàn vẹn?
- [ ] Có audit riêng cho **thay/gỡ MFA, passkey, email khôi phục, recovery code và support override**?
- [ ] Những thao tác support rủi ro cao có `case_ref`, actor, chính sách và phê duyệt được kiểm soát?
- [ ] Có cảnh báo hành vi bất thường nhưng đã hiệu chỉnh ngưỡng và xử lý false positive?
- [ ] Có kiểm thử **two-request race, lỗi DB, thiếu audit collector, gửi lại queue, clock skew, token sai/hết hạn và account enumeration**?
- [ ] Mọi thao tác reset vẫn dùng token ngẫu nhiên CSPRNG, TTL, one-time và password KDF với **salt mới**, đồng thời xử lý session/MFA an toàn?

### Câu hỏi tự kiểm tra

1. Audit trail giúp trả lời những câu hỏi nào mà một dòng `password updated` không thể trả lời?
2. Vì sao **raw reset token** và **password hash đầy đủ** không nên nằm trong audit dù password hash không phải plaintext?
3. `RECOVERY_PROOF_ACCEPTED` và `ACCOUNT_RECOVERY_COMPLETED` khác nhau thế nào? Khi nào event `COMPLETED` mới được ghi bền vững?
4. Tại sao application log và audit trail có thể có mục đích/lifecycle khác nhau?
5. Nếu DB đổi mật khẩu đã commit nhưng audit service bị ngắt mạng, **transactional outbox** giúp giảm khoảng trống bằng cách nào?
6. Vì sao event gửi qua queue có thể xuất hiện nhiều lần, và `event_id` hỗ trợ idempotency ra sao?
7. Nếu nhân viên hỗ trợ gỡ MFA, những thông tin actor, approval và policy nào nên audit nhưng không log bí mật xác minh?
8. Làm sao phân biệt **tín hiệu nghi vấn** với bằng chứng chắc chắn rằng một người dùng đã bị chiếm tài khoản?
9. Vì sao pseudonym hóa email bằng HMAC không tự làm dữ liệu log trở thành ẩn danh tuyệt đối?
10. Những kênh nào ngoài application audit có thể vô tình ghi reset token qua URL hoặc request body?
11. Trong trường hợp thay email khôi phục → reset mật khẩu → thêm passkey nhanh chóng, audit hỗ trợ điều tra và giám sát như thế nào?
12. Vì sao phải kết hợp audit với **rate limiting, recovery policy mạnh, MFA/passkey, salt riêng và password KDF** thay vì coi log là lớp phòng thủ duy nhất?

**Ghi nhớ:** audit khôi phục tài khoản phải **theo được hành động và kết quả đáng tin cậy xuyên suốt quy trình**, từ yêu cầu ban đầu đến commit thay đổi credential và xử lý phiên. Hãy ghi event có cấu trúc, actor/subject/correlation/policy/outcome phù hợp; giữ audit **bền vững, có kiểm soát truy cập, hạn chế sửa đổi và không chứa secret**. Audit giúp phát hiện và điều tra, nhưng không thay thế reset token an toàn, password hashing bằng KDF có salt riêng, kiểm soát MFA/recovery hay các biện pháp chống chiếm quyền tài khoản.
