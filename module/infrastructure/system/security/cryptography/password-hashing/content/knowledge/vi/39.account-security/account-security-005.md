# Inactive account: quản lý tài khoản không hoạt động an toàn

## 1. Inactive account là gì?

**Inactive account** là tài khoản không có hoạt động xác thực hoặc sử dụng đủ điều kiện trong một khoảng thời gian do tổ chức quy định. Tài khoản không đăng nhập lâu ngày có thể trở thành mục tiêu hấp dẫn: chủ tài khoản ít kiểm tra thông báo, email/điện thoại khôi phục có thể đã cũ, password có thể đã tái sử dụng hoặc verifier vẫn dùng thuật toán/tham số legacy.

Tuy nhiên, **không đăng nhập gần đây không tự động có nghĩa tài khoản bị chiếm, vô chủ hoặc không còn giá trị**. Người dùng có thể nghỉ phép, làm việc theo mùa, chỉ dùng dịch vụ theo quý, hoặc đăng nhập qua SSO mà không truy cập trực tiếp vào ứng dụng. Vì vậy, quản lý inactive account cần có định nghĩa, dữ liệu đo lường, thời gian cảnh báo, quy trình xác minh và cách khôi phục rõ ràng.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, chủ đề này kết nối vòng đời tài khoản với việc lưu/xác minh mật khẩu an toàn. Khi một tài khoản lâu không hoạt động quay lại, hệ thống vẫn phải verify password bằng **scheme, salt, encoding và work factor đã lưu**, sau đó mới cân nhắc nâng cấp Argon2id, bcrypt, scrypt hoặc PBKDF2. Không thể tự rehash mật khẩu của người dùng khi họ không cung cấp bí mật hợp lệ.

> **Nguyên tắc:** Đo đúng loại hoạt động, phân loại tài khoản, cảnh báo trước khi hạn chế, thu hồi credential/session khi chuyển trạng thái và cung cấp cách tái kích hoạt có xác minh. **Inactive không đồng nghĩa locked, disabled, deleted hoặc compromised.**

## 2. Phân biệt inactive, dormant, disabled, locked và deleted

| Trạng thái | Ý nghĩa | Người dùng có thể đăng nhập? | Hành động điển hình |
| --- | --- | --- | --- |
| **Active** | Tài khoản đang được phép sử dụng | Có, nếu xác thực thành công | Theo dõi hoạt động bình thường |
| **Inactive / dormant** | Không có hoạt động đủ điều kiện trong thời gian policy | Tùy policy; có thể cảnh báo hoặc yêu cầu reactivation | Nhắc nhở, review, step-up |
| **Disabled** | Tài khoản bị vô hiệu hóa theo quyết định quản trị/lifecycle | Không | Từ chối xác thực, thu hồi phiên |
| **Locked** | Tạm khóa do policy bảo vệ hoặc điều tra | Thường không cho login đến khi hết khóa/được mở | Chống brute force, xử lý rủi ro |
| **Suspended** | Tạm đình chỉ do sự cố, vi phạm hoặc yêu cầu có thẩm quyền | Không hoặc bị giới hạn | Review theo reason và approval |
| **Pending** | Chưa hoàn tất kích hoạt/onboarding | Chưa | Xác minh email/định danh, hoàn tất đăng ký |
| **Deletion pending** | Đang trong thời hạn chờ xóa hoặc xử lý dữ liệu | Thường không | Retention, export hoặc recovery theo policy |
| **Deleted** | Tài khoản đã được xóa/ẩn danh theo quy trình | Không | Giữ tombstone tối thiểu nếu cần chống tái tạo/đáp ứng nghĩa vụ |

**Dormant** thường diễn tả mức độ hoạt động; **disabled/locked/suspended** là trạng thái quyền truy cập. Một tài khoản có thể dormant nhưng vẫn active về mặt quyền cho tới khi chính sách chuyển trạng thái.

Không nên gộp các trạng thái này vào một boolean `is_active`: hệ thống sẽ khó phân biệt vì sao từ chối login, khi nào tự mở khóa, có cần điều tra hay có thể reactivation tự phục vụ.

## 3. Tại sao tài khoản không hoạt động là một rủi ro?

Tài khoản dormant có thể có những đặc điểm:

- Chủ tài khoản ít kiểm tra thông báo đăng nhập hoặc thay đổi bảo mật.
- Email/điện thoại khôi phục đã lỗi thời hoặc thuộc người khác.
- Password bị tái sử dụng và đã xuất hiện trong một vụ rò rỉ khác.
- MFA factor, passkey hoặc thiết bị tin cậy không còn được sử dụng.
- Tài khoản có quyền cao nhưng không còn người sở hữu rõ ràng.
- API key, refresh token hoặc session cũ vẫn tồn tại dù người dùng không tương tác.
- Password verifier được tạo bằng thuật toán hoặc cost cũ chưa được nâng cấp.

Một kẻ tấn công có thể nhắm vào tài khoản lâu không dùng vì khả năng chủ tài khoản phát hiện sự kiện thấp. Nếu account có quyền quản trị, truy cập dữ liệu hoặc tích hợp hệ thống, hậu quả có thể lớn hơn một tài khoản thông thường.

### Inactivity là tín hiệu rủi ro, không phải bằng chứng compromise

Không đăng nhập 180 ngày **không chứng minh** attacker đã kiểm soát account. Tương tự, login hôm qua không chứng minh account an toàn: attacker có thể đang sử dụng một session bị đánh cắp.

Do đó cần kết hợp thời gian kể từ lần **xác thực tương tác thành công** gần nhất, loại account và mức đặc quyền, trạng thái MFA/passkey, session/refresh token/API credential còn hiệu lực, dấu hiệu password breach/reset/login bất thường, cùng nghĩa vụ hợp đồng và retention.

## 4. Xác định thế nào là “hoạt động”?

Không nên chỉ dùng một trường `last_seen_at` mà không biết nó được cập nhật bởi hành động nào. Background refresh token hoặc đồng bộ ứng dụng có thể làm timestamp mới dù người dùng đã bỏ tài khoản.

| Timestamp / signal | Đo điều gì? | Dùng một mình để xác định người dùng còn hoạt động? |
| --- | --- | --- |
| `last_interactive_auth_at` | Lần đăng nhập tương tác thành công gần nhất | Thường là tín hiệu nền tảng tốt |
| `last_step_up_at` | Lần hoàn tất MFA/step-up gần nhất | Hữu ích với thao tác rủi ro cao |
| `last_user_action_at` | Lần thao tác có ý nghĩa gần nhất sau đăng nhập | Có ích nếu định nghĩa event rõ |
| `last_token_refresh_at` | Lần refresh token | Không; có thể do background job |
| `last_api_token_use_at` | Lần dùng API key/access token | Phải tách machine identity và người dùng |
| `last_session_seen_at` | Session còn được quan sát | Không chứng minh người dùng chủ động |
| `last_password_change_at` | Lần thay password | Không phải tín hiệu hoạt động |
| `last_profile_update_at` | Lần cập nhật hồ sơ | Không nhất thiết là hoạt động xác thực |
| `last_successful_auth_at` | Lần xác thực thành công qua các phương thức | Hữu ích, nhưng cần phân biệt interactive và machine |

Nếu policy muốn phát hiện **người dùng không còn đăng nhập**, dùng `last_interactive_auth_at`. Nếu muốn dọn **API key không dùng**, đo `last_api_token_use_at` theo từng key. Nếu muốn quản trị service account, theo dõi workload invocation và owner review.

Không cập nhật `last_interactive_auth_at` khi login thất bại, refresh token nền, nhận email hoặc gọi endpoint health check. Nếu không, dữ liệu inactivity sẽ mất ý nghĩa.

## 5. Phân loại account trước khi đặt thời hạn

| Nhóm | Ví dụ | Điều cần cân nhắc |
| --- | --- | --- |
| **Người dùng phổ thông** | Tài khoản cá nhân dùng ứng dụng hàng ngày | Thông báo, grace period, reactivation tự phục vụ |
| **Người dùng theo mùa** | Dịch vụ thuế, tuyển sinh, bảo hiểm, du lịch | Chu kỳ sử dụng có thể theo quý/năm |
| **Nhân viên** | Tài khoản doanh nghiệp | Đồng bộ HR lifecycle, nghỉ phép, nghỉ việc |
| **Tài khoản đặc quyền** | Admin, operator, security owner | Review định kỳ, step-up, hạn chế quyền dormant |
| **Service identity** | Workload, cron job, integration | Không dùng tương tác người dùng làm thước đo |
| **Break-glass** | Tài khoản khẩn cấp | Giữ theo policy, kiểm thử và alert mọi lần dùng |
| **Tài khoản thử nghiệm** | Demo, sandbox, temporary user | TTL ngắn, owner rõ, tự hết hạn có kiểm soát |
| **Tài khoản pháp lý/retention** | Tài khoản cần bảo toàn dữ liệu | Có thể chặn login nhưng giữ record theo nghĩa vụ |

Một tài khoản theo mùa có thể không đăng nhập 10 tháng nhưng vẫn hợp lệ. Ngược lại, một tài khoản admin đăng nhập hàng tuần nhưng không có owner hiện hành vẫn là rủi ro.

## 6. Thiết kế inactivity policy theo rủi ro

Một policy cần xác định phạm vi account/tenant/môi trường; tín hiệu activity; thời hạn nhắc/review/hạn chế; ngoại lệ; kênh thông báo; yêu cầu reactivation; phạm vi session cần thu hồi; retention; audit và người phê duyệt.

### Ví dụ thời hạn minh họa

| Mốc ví dụ | Hành động tham khảo |
| --- | --- |
| 60 ngày không có interactive login | Ghi nhận vào dashboard, kiểm tra owner/channel |
| 75 ngày | Gửi nhắc nhở qua kênh đã xác minh |
| 90 ngày | Gửi cảnh báo lần cuối, nêu ngày và cách giữ tài khoản |
| 120 ngày | Chuyển sang dormant hoặc yêu cầu reactivation theo policy |
| 180 ngày | Review đặc biệt/disable với nhóm account đã được duyệt |

**Các mốc trên chỉ minh họa cách xây policy, không phải khuyến nghị phổ quát hoặc yêu cầu của tiêu chuẩn.** Tổ chức phải chọn theo chu kỳ sử dụng, mức rủi ro, nghĩa vụ pháp lý, loại tài khoản và khả năng hỗ trợ người dùng.

Không áp cùng thời hạn cho service account, tài khoản theo mùa, break-glass và tài khoản admin. Cần policy version, owner, ngày review và ngoại lệ có thời hạn.

## 7. Vòng đời tài khoản không hoạt động

~~~mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Active: Hoàn tất xác minh/onboarding
    Active --> Active: Interactive login hợp lệ
    Active --> Dormant: Đạt ngưỡng inactivity
    Dormant --> Active: Reactivation được xác minh
    Dormant --> Disabled: Hết grace period / review duyệt
    Disabled --> Active: Admin hoặc recovery được ủy quyền
    Disabled --> DeletionPending: Đến hạn retention và đủ điều kiện
    DeletionPending --> Active: Hủy yêu cầu theo policy
    DeletionPending --> Deleted: Xóa/ẩn danh hoàn tất
    Active --> Locked: Security lock
    Locked --> Active: Hết lock hoặc xác minh
    Active --> Suspended: Quyết định quản trị/sự cố
    Suspended --> Active: Review và phê duyệt
~~~

Một trạng thái tốt nên có **state**, **reason**, **changed_at/by**, **policy_version** và review/recovery metadata. Lưu reason riêng giúp login flow trả kết quả phù hợp mà không tiết lộ cho attacker, đồng thời giúp support/audit phân biệt dormant với account bị khóa vì điều tra.

## 8. Phát hiện tài khoản dormant bằng dữ liệu đúng

Truy vấn inventory khái niệm:

~~~sql
-- PSEUDOSQL: điều chỉnh theo schema, loại account và policy thật.
SELECT
    account_id,
    account_type,
    last_interactive_auth_at,
    created_at,
    privilege_tier,
    status
FROM accounts
WHERE status = 'ACTIVE'
  AND account_type = 'HUMAN'
  AND COALESCE(last_interactive_auth_at, created_at) < :inactive_cutoff;
~~~

`COALESCE` xử lý tài khoản chưa từng có interactive login bằng ngày tạo tài khoản; production cần **grace period riêng cho onboarding** để không vô hiệu hóa user mới chưa hoàn tất quy trình.

Truy vấn inventory chỉ tìm **ứng viên cần review**. Trước khi đổi trạng thái, xác minh timestamp UTC và login path; loại trừ service identity, break-glass và account theo mùa; kiểm tra owner, trạng thái nhân sự/tenant và ngoại lệ; đọc lại account version/activity trong transaction/CAS; tạo audit event và kế hoạch thu hồi session/credential.

Scheduler chạy định kỳ phải **idempotent**: chạy lại không gửi spam, tăng auth version nhiều lần hoặc tạo nhiều event chuyển trạng thái cho cùng một account.

## 9. Cảnh báo trước khi chuyển dormant hoặc disabled

Thông báo trước giúp người dùng nhận ra tài khoản sắp bị hạn chế và có cơ hội xử lý:

1. **Thông báo đầu:** nêu lý do, mốc hoạt động được ghi nhận và thời hạn dự kiến.
2. **Nhắc lại:** gửi gần grace-period end qua kênh đã xác minh, có giới hạn tần suất.
3. **Thông báo chuyển trạng thái:** giải thích quyền nào bị ảnh hưởng, dữ liệu được giữ thế nào và cách reactivation.
4. **Xác nhận sau reactivation:** báo thay đổi bảo mật qua kênh đã đăng ký trước đó nếu phù hợp.

Nội dung nên có tên dịch vụ, lý do chung, ngày dự kiến chuyển trạng thái, domain chính thức, cách xác minh và kênh support. **Không gửi password/verifier**, không đưa bearer token dài hạn vào URL tracking, không gửi reset link tới email mới vừa được đổi trong phiên đáng ngờ và không tiết lộ account existence qua khác biệt phản hồi.

Email chỉ là kênh thông báo; **không tự nó chứng minh người đang đọc là chủ tài khoản**.

## 10. Login vào một tài khoản dormant

~~~mermaid
flowchart TD
    A["Login request"] --> B["Rate limit + resolve account"]
    B --> C["Đọc state, verifier và auth_version"]
    C --> D{"Account có được phép thử xác thực?"}
    D -->|"Không"| E["Response chung; không cấp session"]
    D -->|"Có"| F["Verify theo scheme/cost đã lưu"]
    F --> G{"Password đúng?"}
    G -->|"Không"| H["Từ chối + event phù hợp"]
    G -->|"Có"| I{"Dormant policy yêu cầu reactivation?"}
    I -->|"Có"| J["Step-up/MFA/owner recovery"]
    I -->|"Không"| K["Kiểm tra account state và credential version"]
    J --> L{"Reactivation hợp lệ?"}
    L -->|"Không"| M["Không cấp session; hỗ trợ recovery"]
    L -->|"Có"| K
    K --> N["CAS state/activity + session policy"]
    N --> O["Rehash nếu cần, chỉ sau verify đúng"]
    O --> P["Cấp session sau khi commit và đủ auth"]
~~~

**Không cấp session trước rồi mới kiểm tra account dormant.** Nếu policy yêu cầu reactivation hoặc step-up, phải hoàn tất trước khi phát hành phiên có quyền sử dụng.

Nếu account bị **suspended vì security incident hoặc legal hold**, không được tự động kích hoạt chỉ vì password đúng. Lý do trạng thái và quyền quyết định reactivation phải được kiểm tra riêng.

Endpoint login thường cần response chung cho các trường hợp không xác thực được, tránh tiết lộ account có tồn tại hoặc trạng thái cụ thể. Event nội bộ vẫn phải phân biệt `invalid_credentials`, `dormant_reactivation_required`, `disabled`, `locked`, `suspended` và lỗi dependency.

## 11. Tái kích hoạt an toàn

Reactivation là một **thay đổi trạng thái bảo mật**, không chỉ là đổi một cột status:

1. Xác minh người dùng bằng phương thức còn hiệu lực: password đúng và MFA/passkey nếu policy yêu cầu.
2. Nếu factor cũ không còn dùng được, đi qua recovery đã được thiết kế; không cho support tự đặt lại không kiểm chứng.
3. Kiểm tra dấu hiệu takeover, password breach, recovery-channel change và session bất thường.
4. Xác nhận account vẫn thuộc tenant/organization và owner hợp lệ.
5. Nếu cần, yêu cầu password mới và enforce policy/denylist.
6. Cập nhật trạng thái, auth generation và activity bằng transaction/CAS.
7. Thu hồi session/refresh token cũ; đánh giá API keys và grants liên quan.
8. Tạo audit event và gửi thông báo bảo mật qua kênh đã đăng ký trước đó.

Nếu account dormant quay lại với yêu cầu thay email/phone rồi dùng kênh mới đó để reset password ngay, attacker có thể đã chiếm quyền trước khi reactivation. Cần xác minh qua **kênh đã đăng ký từ trước**, factor độc lập hoặc quy trình support có phê duyệt và thời gian chờ theo rủi ro.

## 12. Password hashing và credential legacy của account dormant

Một account không đăng nhập trong nhiều năm có thể vẫn lưu verifier tạo bằng bcrypt cost cũ, PBKDF2 iteration count thấp, scrypt parameters cũ, Argon2id cost đã lỗi thời hoặc format không còn được reader hỗ trợ.

Khi account quay lại:

1. Đọc scheme/version/cost và Unicode rule từ **record**.
2. Kiểm tra format và cost nằm trong reader allowlist trước khi chạy KDF.
3. Verify bằng đúng tham số đã dùng để tạo verifier cũ.
4. Nếu password đúng và record cần nâng cấp, tạo verifier mới với writer policy hiện tại và salt mới.
5. Cập nhật bằng CAS; không ghi đè một password reset/change đang diễn ra.
6. Hoàn tất reactivation/MFA/account-state check trước khi cấp session.

**Không thể rehash offline mọi account dormant chỉ từ verifier cũ.** Password KDF không giải ngược được plaintext. Nếu reader cũ đã bị loại bỏ vì rủi ro hoặc không còn tương thích, dùng quy trình reset/credential recovery có xác minh thay vì thử fallback sang SHA-256.

Không được làm password verifier yếu hơn để người dùng cũ dễ đăng nhập hoặc để tiết kiệm tài nguyên. Nếu KDF cost cũ còn trong allowlist, verify theo record rồi nâng; nếu không còn được chấp nhận, yêu cầu reset an toàn.

## 13. Session, refresh token và trusted devices

Người dùng có thể không login tương tác nhưng **session hoặc refresh token vẫn còn hiệu lực**. Khi chuyển account sang dormant/disabled, xét mọi credential cấp quyền:

| Loại | Cần làm gì khi chuyển trạng thái? |
| --- | --- |
| **Web session** | Revoke session theo account/policy |
| **Refresh token** | Revoke token family hoặc tăng auth version |
| **Access token dạng JWT** | Hiểu TTL, introspection hoặc revocation strategy; token tự chứa có thể còn hợp lệ tới expiry |
| **Remember-me cookie** | Hủy token/digest và cookie theo policy |
| **Trusted device** | Thu hồi hoặc yêu cầu đăng ký lại khi reactivation |
| **Personal access token (PAT)** | Kiểm kê scope, owner và lần sử dụng; revoke khi account disabled |
| **OAuth grant** | Thu hồi consent/token nếu account hoặc integration không còn hợp lệ |
| **Recovery code** | Vô hiệu code cũ khi reset factor/credential theo policy |
| **API key** | Xử lý riêng theo key owner, scope và dependency |

Một thiết kế có thể lưu `auth_version` trong account và gắn version đó vào session/token. Khi disable hoặc reset credential, tăng version; request tiếp theo so sánh version hiện hành hoặc dùng cơ chế revocation tương đương.

JWT offline verification không tự biết DB đã đổi version nếu không có introspection, denylist, key/session version check hoặc TTL ngắn. **Đừng tuyên bố đã revoke mọi access token nếu hệ thống chỉ xóa refresh token nhưng access JWT còn sống.**

Khi account chuyển disabled, cần phát lệnh revoke chủ động và có retry/monitoring. Không chờ người dùng login lại mới xử lý session cũ.

## 14. Service account và machine identity không giống tài khoản người dùng

Service account có thể không có interactive login: cron job chạy hàng tháng, tích hợp kế toán chạy cuối quý, workload chỉ chạy khi có event, backup/DR identity hoặc API client theo mùa. Nếu dùng `last_interactive_auth_at` để disable các account này, hệ thống có thể làm ngừng dịch vụ hợp lệ.

Quản trị service identity cần:

- **Owner cá nhân/nhóm**, mục đích, hệ thống phụ thuộc và contact vận hành.
- Workload identity/short-lived credential khi nền tảng hỗ trợ.
- `last_token_use_at` hoặc workload invocation, scope và audience.
- Review quyền và owner định kỳ, không chỉ nhìn lần đăng nhập cuối.
- Kế hoạch rotate key/secret và decommission.
- Tách machine principal khỏi user account và không cho service account đăng nhập tương tác.
- Lịch vận hành/maintenance window được phê duyệt cho account theo mùa.

### Break-glass identity

Break-glass có thể rất ít được sử dụng nhưng cần tồn tại để phục hồi sự cố. Không tự động xóa vì không có login lâu ngày. Hãy giữ trong quy trình đặc biệt, kiểm soát quyền/MFA, kiểm tra định kỳ khả năng truy cập, alert mọi lần sử dụng và xác nhận owner/secret custody.

## 15. Tài khoản đặc quyền và nhân viên rời tổ chức

Account admin dormant có rủi ro lớn vì quyền có thể còn rộng dù người sở hữu không còn dùng. Với nhân viên:

- Đồng bộ vòng đời từ hệ thống nhân sự/identity provider đáng tin.
- Khi nghỉ việc/chuyển vai trò, vô hiệu hóa theo quy trình offboarding, **không chờ inactivity threshold**.
- Thu hồi session, refresh token, PAT, OAuth grants và quyền quản trị.
- Kiểm kê tài khoản phụ, local account, break-glass access và service ownership.
- Chuyển owner của service identity; không xóa credential đang dùng bởi workload trước khi có migration.
- Review nhóm admin định kỳ và yêu cầu step-up cho thao tác nhạy cảm.

**Inactivity policy không thay quy trình offboarding.** Một nhân viên rời tổ chức hôm nay có thể có login gần đây hôm qua; account vẫn cần vô hiệu hóa theo sự kiện nhân sự.

## 16. Password policy, breached password và reactivation

Khi user tái kích hoạt, hệ thống có thể yêu cầu đổi password nếu verifier dùng scheme/cost không còn được phép, có bằng chứng password bị lộ, account bị compromise/reset bắt buộc, người dùng không còn kiểm soát factor cũ hoặc policy yêu cầu sau một incident cụ thể.

Không nên mặc định **ép đổi password định kỳ chỉ vì tài khoản dormant** nếu không có risk signal hoặc yêu cầu cụ thể. Ép đổi quá thường xuyên có thể khiến người dùng chọn password dễ đoán hoặc tái sử dụng. Thay vào đó, dùng password dài, denylist, MFA/passkey và đổi password khi có bằng chứng compromise hoặc thay đổi rủi ro.

Nếu user được phép giữ password cũ, vẫn phải verify đúng KDF record. Nếu tạo password mới, dùng writer policy hiện tại, salt mới, giới hạn input và denylist. Không cho admin ghi plaintext hoặc một hash tùy ý trực tiếp vào DB.

## 17. Thông báo, privacy và quyền của người dùng

Lịch sử login, thời điểm hoạt động, thiết bị và thông tin recovery có thể là dữ liệu cá nhân. Inactivity policy nên minh bạch về hoạt động được tính, thời gian cảnh báo, hệ quả dự kiến và cách đính chính timestamp sai. Không thu thập thiết bị/vị trí quá mức chỉ để chứng minh người dùng còn hoạt động.

Đặt retention cho event/metadata inactivity; hỗ trợ export/delete theo quyền và nghĩa vụ áp dụng; hạn chế ai được xem danh sách dormant account và lý do trạng thái.

Danh sách account không hoạt động có thể giúp attacker tìm mục tiêu ít được giám sát. Chỉ role quản trị phù hợp mới nên xem danh sách, với audit và mục đích cụ thể. Dashboard phổ thông có thể hiển thị số lượng aggregate thay vì email/username.

## 18. Retention và xóa tài khoản không hoạt động

Không nên tự động xóa account chỉ dựa vào một timestamp. Trước khi xóa cần xét nghĩa vụ lưu trữ theo luật/hợp đồng/kiểm toán, dữ liệu giao dịch cần giữ, yêu cầu xóa của người dùng, liên kết tenant, legal hold, fraud investigation, backup/replica/CDC và khả năng khôi phục trong grace period.

Có thể **disable quyền đăng nhập** nhưng vẫn giữ dữ liệu cần thiết theo retention. Ngược lại, khi đã đến hạn xóa, cần xóa/ẩn danh credential và dữ liệu cá nhân theo chính sách, không chỉ đặt `status='DELETED'` trong khi verifier/token còn ở bảng hoặc bản sao khác.

Một số hệ thống cần giữ tombstone hoặc transaction record nhưng xóa password verifier, reset token, session và identifier không còn cần thiết. Thiết kế phải nêu rõ trường được giữ/xóa, thời hạn backup, cách ngăn restore làm sống lại credential đã xóa và cách xử lý account tạo lại với cùng email/username.

## 19. Database state transition và race condition

Scheduler inactivity có thể chạy đồng thời với login. Nếu job đọc `last_interactive_auth_at` cũ rồi cập nhật trạng thái sau khi người dùng vừa đăng nhập, account active có thể bị chuyển dormant nhầm.

~~~text
T0: Scheduler đọc account ACTIVE, last_interactive_auth_at đã quá hạn.
T1: Người dùng đăng nhập hợp lệ; auth service cập nhật last_interactive_auth_at.
T2: Scheduler dùng snapshot cũ, đổi status thành DORMANT.
T3: Người dùng vừa login xong lại bị vô hiệu hóa hoặc session bị revoke.
~~~

### Dùng optimistic concurrency/CAS

~~~sql
UPDATE accounts
SET status = 'DORMANT',
    status_reason = 'INACTIVITY',
    status_changed_at = CURRENT_TIMESTAMP,
    auth_version = auth_version + 1,
    row_version = row_version + 1
WHERE account_id = :account_id
  AND status = 'ACTIVE'
  AND row_version = :observed_row_version
  AND last_interactive_auth_at < :inactive_cutoff;
~~~

Ứng dụng phải kiểm tra số dòng cập nhật. Nếu 0 dòng, account đã đổi hoặc không còn đủ điều kiện; đọc lại trước khi quyết định. Với account chưa từng login, cần điều kiện riêng dựa trên `created_at` và onboarding grace period.

### Transaction và outbox

Chuyển trạng thái account thường kéo theo revoke session, refresh token và API grants. Một mẫu:

1. Transaction cập nhật state/auth version bằng CAS.
2. Trong **cùng transaction**, ghi outbox event `account.dormant` hoặc `account.disabled`.
3. Worker phát event idempotent tới session/token services.
4. Consumer revoke theo account/auth version và lưu kết quả.
5. Metric/alert theo dõi event lag, retry và revoke failure.

Nếu outbox chưa phát hoặc consumer lỗi, account đã đổi state nhưng một số token có thể còn hiệu lực; cần **retry và cảnh báo**, không báo thành công toàn bộ khi chưa có bằng chứng.

## 20. Login thành công đồng thời với deactivation

Ngoài scheduler, login cũng phải bảo vệ trạng thái:

- Đọc `status`, `auth_version` và verifier.
- Verify password theo record.
- Ở bước cuối, kiểm tra lại state/version trong transaction hoặc cơ chế tương đương.
- Chỉ tạo session nếu account vẫn được phép và auth generation không đổi.
- Cập nhật `last_interactive_auth_at` cùng commit phù hợp.

Nếu scheduler chuyển dormant trước khi bước cuối của login commit, login phải nhận ra version/state đã đổi và **không cấp session** cho tới khi reactivation được hoàn tất. Nếu login commit trước, scheduler phải thấy timestamp mới hoặc CAS thất bại.

**Không dựa vào thứ tự thời gian ở application server** để giải quyết race. Dùng version/lock/transaction và trạng thái authoritative trong DB.

## 21. Alert và telemetry cho inactive account

| Event | Mục đích |
| --- | --- |
| `account.inactivity.warning_sent` | Theo dõi thông báo đã gửi |
| `account.dormant_marked` | Ghi nhận chuyển sang dormant |
| `account.disabled` | Ghi nhận vô hiệu hóa |
| `account.reactivation_started` | Bắt đầu luồng khôi phục |
| `account.reactivated` | Hoàn tất xác minh và kích hoạt lại |
| `account.reactivation_denied` | Bị từ chối theo policy |
| `account.session_revocation_requested` | Bắt đầu thu hồi phiên |
| `account.session_revocation_completed` | Xác nhận thu hồi |
| `account.credential_rehashed` | Verifier được nâng sau login hợp lệ |
| `account.password_reset_completed` | Reset hoàn tất |
| `account.owner_review_overdue` | Service/admin identity quá hạn review |

Alert khi có lượng lớn account chuyển dormant/disabled trong thời gian ngắn; scheduler chạy với policy version mới chưa được duyệt; reactivation failure tăng; account đặc quyền dormant vừa login/mở lại; account dormant đổi recovery factor rồi tạo session; session revoke lỗi hoặc outbox backlog; service account lâu không dùng đột nhiên gọi API nhạy cảm.

Không ghi password, full verifier, reset token hoặc session token vào event. Dùng account reference có kiểm soát, event ID và metadata trạng thái.

## 22. Tránh account enumeration và notification abuse

Inactive policy có thể vô tình tạo endpoint giúp attacker kiểm tra account: form “kiểm tra email còn hoạt động không” trả lời khác nhau; login trả `ACCOUNT_DORMANT` chỉ với email tồn tại; API reset nói rõ account disabled hay dormant; notification endpoint cho biết có gửi email hay không.

Biện pháp:

- Dùng phản hồi công khai chung cho yêu cầu chưa xác thực.
- Giữ lý do chi tiết trong telemetry nội bộ có kiểm soát.
- Rate limit theo source và pseudonymous identifier.
- Không để attacker gửi spam “nhắc nhở inactive” tới nạn nhân.
- Không tiết lộ ngày đăng nhập gần nhất cho người chưa xác minh.
- Link reactivation có purpose, TTL và chống replay; không đặt raw token vào analytics.

**Một tài khoản dormant vẫn là dữ liệu có thể nhạy cảm**; không công khai danh sách hoặc trạng thái cho người lạ.

## 23. Python minh họa: đánh giá ứng viên inactivity

Ví dụ sau **chỉ phân loại để review**, không trực tiếp disable account. Nó loại service identity khỏi policy người dùng và dùng timestamp có timezone. Những ngày trong ví dụ là tham số minh họa, không phải mặc định production.

~~~python
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum


class AccountType(Enum):
    HUMAN = "human"
    SERVICE = "service"
    BREAK_GLASS = "break_glass"


class AccountState(Enum):
    ACTIVE = "active"
    DORMANT = "dormant"
    DISABLED = "disabled"
    LOCKED = "locked"
    SUSPENDED = "suspended"


@dataclass(frozen=True)
class Account:
    account_id: str
    account_type: AccountType
    state: AccountState
    created_at: datetime
    last_interactive_auth_at: datetime | None
    has_approved_inactivity_exception: bool = False


@dataclass(frozen=True)
class InactivityPolicy:
    warn_after: timedelta
    review_after: timedelta


def require_aware_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError("Timezone-aware datetime required")
    return value.astimezone(timezone.utc)


def evaluate_inactivity(
    account: Account,
    now: datetime,
    policy: InactivityPolicy,
) -> str:
    now_utc = require_aware_utc(now)
    created = require_aware_utc(account.created_at)

    if account.state is not AccountState.ACTIVE:
        return "no_action_not_active"
    if account.account_type is not AccountType.HUMAN:
        return "manual_service_identity_review"
    if account.has_approved_inactivity_exception:
        return "no_action_approved_exception"

    last_auth = account.last_interactive_auth_at
    reference = (
        require_aware_utc(last_auth) if last_auth is not None else created
    )
    if reference > now_utc:
        return "data_quality_review"

    inactive_for = now_utc - reference
    if inactive_for >= policy.review_after:
        return "deactivation_review_required"
    if inactive_for >= policy.warn_after:
        return "send_inactivity_warning"
    return "active_within_policy"


demo_now = datetime(2026, 11, 29, tzinfo=timezone.utc)
policy = InactivityPolicy(
    warn_after=timedelta(days=75),
    review_after=timedelta(days=120),
)
account = Account(
    account_id="acct-demo-001",
    account_type=AccountType.HUMAN,
    state=AccountState.ACTIVE,
    created_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
    last_interactive_auth_at=datetime(
        2026, 6, 1, tzinfo=timezone.utc
    ),
)

decision = evaluate_inactivity(account, demo_now, policy)
assert decision == "deactivation_review_required"
~~~

### Giới hạn của ví dụ

- Không truy vấn DB, không gửi email và **không đổi trạng thái**.
- Không thay thế việc loại trừ tài khoản theo mùa, nhân viên nghỉ phép, tenant hoặc legal hold.
- Không tự động revoke session/API key; các thao tác đó cần transaction/outbox và kiểm tra kết quả.
- Dùng `last_interactive_auth_at`, không dùng background token refresh làm activity.
- Cần onboarding grace period riêng cho account chưa từng đăng nhập.
- Policy và ngày chỉ là dữ liệu demo; production cần phê duyệt và review.

## 24. Kiểm thử inactivity policy và reactivation

| Nhóm test | Trường hợp | Kết quả mong đợi |
| --- | --- | --- |
| **Boundary** | Đúng trước/sau `warn_after` | Chuyển đúng mức cảnh báo |
| **Review threshold** | Đúng `review_after` | Đưa vào review, không tự xóa |
| **Never logged in** | Account mới chưa interactive login | Áp onboarding grace period |
| **Timezone** | Timestamp UTC và offset khác nhau | So sánh cùng instant, không lệch ngày |
| **Future timestamp** | Last auth nằm trong tương lai | Data-quality alert |
| **Service identity** | Không có interactive login | Không áp policy human account |
| **Break-glass** | Account hiếm dùng | Không tự động disable; review riêng |
| **Seasonal exception** | Có exception được duyệt | Không bị job vô hiệu hóa |
| **Login race** | Login thành công cùng lúc inactivity job | CAS/transaction bảo đảm kết quả nhất quán |
| **Reactivation** | Password/MFA hợp lệ | State đổi đúng, audit được ghi |
| **Suspended account** | Password đúng nhưng security hold còn hiệu lực | Không tự re-enable |
| **Legacy KDF** | Account dormant dùng hash cũ còn được hỗ trợ | Verify theo metadata cũ rồi rehash nếu hợp lệ |
| **Unsupported verifier** | Scheme/cost bị loại bỏ | Recovery/reset, không downgrade |
| **Session revoke** | Account chuyển disabled | Session/refresh/API credential xử lý theo policy |
| **JWT TTL** | Access token tự chứa đã phát hành | Revocation behavior đúng với thiết kế thực |
| **Outbox failure** | Session service tạm unavailable | Retry, alert; không tuyên bố revoke hoàn tất |
| **Notification** | Job chạy lại nhiều lần | Không spam thông báo trùng |
| **Enumeration** | Email có/không có account | Response công khai không tiết lộ trạng thái |
| **Audit** | Admin override/reactivation | Có actor, reason, approval và timestamp |
| **Deletion** | Đến hạn retention/legal hold | Xóa/giữ đúng theo policy và kiểm tra backup |

## 25. Runbook xử lý một account dormant quay lại

1. **Xác nhận trạng thái:** account dormant vì inactivity, disabled do admin hay suspended do incident?
2. **Kiểm tra nguồn yêu cầu:** login tương tác, SSO, support recovery hay automation?
3. **Xác minh credential:** password KDF record còn được hỗ trợ không, cost có trong allowlist không?
4. **Xác minh yếu tố bổ sung:** MFA/passkey/device hoặc recovery flow còn hợp lệ?
5. **Đánh giá dấu hiệu compromise:** password breach, recovery channel vừa đổi, session replay, login lạ.
6. **Kiểm tra owner/tenant:** account còn thuộc tổ chức và quyền hiện tại có còn đúng?
7. **Chọn hành động:** reactivation, reset password, MFA re-enrollment, support review hoặc từ chối.
8. **Commit trạng thái:** CAS/transaction, auth version và audit event.
9. **Thu hồi credential cũ:** session, refresh token, PAT/API key và trusted device theo scope.
10. **Nâng verifier:** chỉ sau password verify thành công; dùng salt/cost hiện hành và CAS.
11. **Thông báo:** gửi qua kênh đã xác minh, không tiết lộ bí mật.
12. **Theo dõi:** alert session revoke, login mới, MFA change và recovery event.

Nếu DB/KDF/session service lỗi, **fail closed** đối với việc cấp phiên. Không tự động chuyển suspended thành active, không bỏ qua MFA và không gửi token khôi phục qua kênh chưa được xác minh.

## 26. Những sai lầm thường gặp

**“Không login 90 ngày thì account chắc chắn không còn cần.”** Sai. Tài khoản theo mùa, nghỉ phép hoặc chỉ dùng theo quý có thể vẫn hợp lệ.

**“last_seen_at mới nghĩa là người dùng đang hoạt động.”** Sai. Token refresh, background sync hoặc health check có thể cập nhật timestamp.

**“Inactive và locked là một trạng thái.”** Sai. Locked thường do bảo vệ tức thời; dormant phản ánh mức hoạt động và có thể cần grace period.

**“Cứ disable mọi account không hoạt động, kể cả service account.”** Sai. Machine identity có chu kỳ chạy không giống người dùng.

**“Tăng inactivity threshold là đủ để bảo vệ account.”** Không. Cần MFA, session lifecycle, recovery, password KDF và alert.

**“Có thể rehash password dormant từ verifier trong database.”** Sai. Không có plaintext nên không thể tính verifier mới đúng nghĩa.

**“Password cũ đúng thì account nào cũng được reactivation.”** Sai. Security suspension, legal hold hoặc offboarding cần quyết định riêng.

**“Xóa account là xóa hết credential.”** Không tự động. Session, refresh token, API key, backup, replica và CDC có vòng đời riêng.

**“Chỉ cần xóa refresh token, JWT đã phát hành lập tức vô hiệu.”** Sai nếu access token tự chứa vẫn còn hạn và resource server không kiểm tra revocation/version.

**“Email thông báo inactivity là bằng chứng sở hữu account.”** Sai. Email chỉ là kênh thông báo; phải xác minh khi tái kích hoạt.

**“Admin có thể mở lại account bằng một câu SQL tùy ý.”** Sai. Cần actor, approval, reason, audit và kiểm tra security hold.

**“Chạy scheduler mỗi ngày có thể update status mù.”** Sai. Login đồng thời có thể vừa cập nhật activity; cần CAS/transaction.

**“Rehash và password change là cùng một sự kiện.”** Sai. Rehash giữ nguyên password; change/reset thay bí mật và thường ảnh hưởng auth version/session.

**“Ép mọi người đổi password định kỳ sẽ xử lý account dormant.”** Không mặc định. Cần risk-based policy; đổi khi có compromise hoặc yêu cầu cụ thể.

## 27. Checklist triển khai Inactive account

- [ ] Định nghĩa rõ inactive/dormant, disabled, locked, suspended, deletion pending và deleted.
- [ ] Phân loại human, seasonal, employee, privileged, service và break-glass identities.
- [ ] Dùng `last_interactive_auth_at` hoặc event hoạt động được định nghĩa; không dựa riêng vào `last_seen_at`.
- [ ] Tách interactive login khỏi token refresh, background job, health check và API machine use.
- [ ] Có inactivity policy theo nhóm, owner, version, ngày review và ngoại lệ có hạn.
- [ ] Có onboarding grace period cho account chưa từng đăng nhập.
- [ ] Chọn ngưỡng từ chu kỳ sử dụng, threat model và nghĩa vụ; không coi ví dụ là chuẩn chung.
- [ ] Cảnh báo trước khi chuyển trạng thái qua kênh đã xác minh, có rate limit và nội dung chống phishing.
- [ ] Không tiết lộ account existence/status qua login, reset hoặc notification endpoint.
- [ ] Reactivation yêu cầu xác minh password/factor/owner phù hợp; không tự mở security suspension.
- [ ] Verify password bằng scheme, salt, cost và Unicode rule của record.
- [ ] Nếu cần nâng KDF, chỉ rehash sau verify hợp lệ, với salt mới và writer policy hiện tại.
- [ ] Không batch rehash dormant records khi không có plaintext; dùng reset nếu reader legacy không còn được hỗ trợ.
- [ ] Revoke session, refresh token, PAT, OAuth grant, trusted device và API key theo phạm vi.
- [ ] Hiểu giới hạn thu hồi JWT access token tự chứa và TTL.
- [ ] Dùng transaction/CAS để tránh scheduler ghi đè login vừa xảy ra.
- [ ] Ghi outbox/audit event trong cùng transaction phù hợp; retry revoke idempotent.
- [ ] Tách `verifier_revision` khỏi `auth_version` để rehash không bị nhầm là password change.
- [ ] Quản lý service account và break-glass theo owner/use/rotation riêng.
- [ ] Đồng bộ offboarding từ HR/IdP; không đợi inactivity threshold cho nhân viên đã rời tổ chức.
- [ ] Đánh giá retention, legal hold, backup, replica, CDC và xóa credential thực tế.
- [ ] Alert mass deactivation, privileged dormant login, reactivation anomaly và session revoke failure.
- [ ] Có test boundary, timezone, race, unsupported KDF, token revocation, enumeration và notification idempotency.

## 28. Câu hỏi tự kiểm tra

1. **Inactive account có đồng nghĩa account bị compromise không?** Không. Đó là tín hiệu lifecycle cần đánh giá.
2. **Vì sao `last_seen_at` có thể sai để xác định người dùng còn hoạt động?** Token refresh hoặc background process có thể cập nhật nó mà không có tương tác.
3. **Inactive khác disabled thế nào?** Inactive/dormant mô tả hoạt động; disabled là trạng thái không cho truy cập.
4. **Có nên áp inactivity threshold cho service account?** Không dùng cùng policy người dùng; cần owner, workload usage và review riêng.
5. **Tại sao cần grace period và thông báo?** Giảm vô hiệu hóa nhầm và cho người dùng cơ hội xác minh/recovery.
6. **Email thông báo có chứng minh người nhận là chủ tài khoản không?** Không; reactivation vẫn cần xác minh.
7. **Có thể rehash hash cũ của account dormant mà không cần password không?** Không thể tạo verifier password mới đúng nghĩa chỉ từ verifier một chiều.
8. **Nếu hash cũ vẫn trong allowlist, login nên xử lý ra sao?** Verify theo metadata cũ, rồi rehash với salt/cost hiện hành sau khi password đúng.
9. **Nếu scheme cũ đã bị loại bỏ thì sao?** Dùng quy trình reset/credential recovery an toàn, không fallback thuật toán yếu.
10. **Tại sao phải thu hồi refresh token và session khi disable?** Chúng có thể còn cấp quyền dù người dùng không login tương tác.
11. **Xóa refresh token có luôn revoke JWT access token ngay không?** Không, phụ thuộc TTL, introspection và cơ chế revocation.
12. **CAS giải quyết race nào giữa login và inactivity job?** Ngăn job dựa trên timestamp cũ vô hiệu hóa account vừa hoạt động.
13. **Tại sao rehash cần tách khỏi auth version?** Rehash cùng password không nhất thiết phải đăng xuất mọi session; password reset/change thường cần.
14. **Account admin dormant nên được xử lý thế nào?** Review owner/quyền, step-up, session/token và trạng thái nhân sự; không chỉ dựa vào số ngày.
15. **Vì sao không xóa ngay account sau thời hạn inactivity?** Cần xét retention, legal hold, dữ liệu liên quan, backup và quyền khôi phục.
16. **Nếu login thành công nhưng session service lỗi thì có cấp session tạm không?** Không bỏ qua bước cần thiết; fail closed và xử lý lỗi dependency.
17. **MFA factor hoặc recovery channel vừa đổi có ý nghĩa gì khi reactivation?** Có thể là takeover; cần xác minh độc lập và kiểm tra timeline.
18. **Scheduler chạy lại có được gửi thêm warning và tăng auth version nhiều lần không?** Không; job phải idempotent và chỉ phát event khi state transition thực sự thành công.

**Ghi nhớ:** Quản lý **Inactive account** là quản trị vòng đời và quyền xác thực dựa trên rủi ro. Hãy đo **tương tác xác thực thật**, phân biệt người dùng với service identity, cảnh báo trước khi hạn chế và xác minh kỹ khi tái kích hoạt. Khi chuyển trạng thái, dùng **transaction/CAS**, audit và thu hồi session/token/API credential theo thiết kế. Với password verifier legacy, chỉ verify bằng **scheme/cost đã lưu**, rồi nâng cấp bằng password hợp lệ với salt mới; không thể batch rehash từ hash cũ và không được fallback sang thuật toán yếu. Retention, privacy, offboarding và recovery phải được xem như một phần của cùng vòng đời account.
