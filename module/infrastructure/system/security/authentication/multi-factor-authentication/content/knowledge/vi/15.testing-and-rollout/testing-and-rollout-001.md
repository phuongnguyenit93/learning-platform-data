# Ma trận kiểm thử luồng hợp lệ, thất bại và các trạng thái xác thực

Một hệ thống MFA có thể cho phép người dùng đăng nhập khi nhập đúng mật khẩu và mã xác thực, nhưng điều đó chưa chứng minh luồng xác thực an toàn hoặc ổn định. Challenge có thể bị dùng lại, mã hết hạn vẫn được chấp nhận, recovery flow có thể yếu hơn luồng chính, session cũ có thể còn hiệu lực sau khi thu hồi yếu tố, hoặc lỗi nhà cung cấp có thể khiến ứng dụng chuyển sang trạng thái cho phép truy cập ngoài dự kiến. Nếu chỉ kiểm thử một happy path, nhiều lỗi quan trọng sẽ không được phát hiện.

Kiểm thử MFA cần xem toàn bộ vòng đời xác thực: đăng ký yếu tố, xác minh quyền sở hữu, đăng nhập, challenge, xác thực tăng cường, ghi nhớ thiết bị, quản lý yếu tố, mất thiết bị, recovery, thu hồi session, tích hợp liên kết và xử lý sự cố. Mỗi bước cần có trạng thái hợp lệ, trạng thái thất bại, timeout, retry, concurrency và kết quả audit tương ứng.

**Một ma trận MFA đầy đủ phải kiểm tra cả kết quả xác thực lẫn các chuyển trạng thái và ranh giới bảo mật.** Test cần chứng minh rằng chỉ một luồng đạt đủ policy mới tạo session có quyền; challenge hết hạn hoặc đã dùng không thể tái sử dụng; recovery không trở thành đường vòng yếu hơn; và hệ thống vẫn fail safely khi dependency xác thực không sẵn sàng.

Bài thuộc chương **Kiểm thử và triển khai** của module **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION**. Module giúp hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan. Nội dung áp dụng cho MFA như một năng lực bảo mật chung, trung lập với ngôn ngữ lập trình, framework, nhà cung cấp hoặc nền tảng triển khai. Các ví dụ mô tả hành vi và tiêu chí kiểm thử; tổ chức cần ánh xạ chúng vào kiến trúc, policy và assurance requirements của mình.

> **Nguyên tắc:** Không đánh giá MFA chỉ bằng việc “mã đúng thì đăng nhập thành công”. Phải xác minh factor independence, enrollment, challenge lifecycle, replay resistance, recovery, session binding, access policy, audit và failure behavior. Dùng tài khoản/test factor giả lập trong môi trường được phép; không ghi OTP, recovery code, private key hoặc secret thật vào log hay test report.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích các yếu tố xác thực và điều kiện để một luồng thực sự là MFA.
2. Mô hình hóa các trạng thái từ primary authentication tới authenticated session.
3. Thiết kế ma trận test cho enrollment, login, challenge, step-up và factor management.
4. Kiểm tra luồng thành công, thất bại, timeout, retry, replay và concurrent requests.
5. Phân biệt hành vi theo từng loại authenticator như TOTP, push, security key/passkey và SMS.
6. Kiểm tra recovery code, lost-device recovery và help-desk recovery.
7. Xác minh session creation, renewal, revocation, logout và remembered-device behavior.
8. Kiểm tra MFA trong SSO/federation và các luồng ứng dụng phụ thuộc identity provider.
9. Kiểm tra rate limiting, lockout, anti-enumeration và abuse protections.
10. Đánh giá lỗi network, clock skew, provider outage và degraded mode.
11. Kiểm tra accessibility, privacy, audit và user communication.
12. Xây dựng test data, test evidence, acceptance criteria và defect severity.
13. Triển khai MFA theo pilot, staged rollout, monitoring và rollback có kiểm soát.
14. Tổ chức Game Day để kiểm tra toàn bộ hành trình xác thực và recovery.

## 1. MFA là gì và kiểm thử phải xác nhận điều gì?

MFA yêu cầu người dùng chứng minh danh tính bằng ít nhất hai yếu tố thuộc các nhóm độc lập:

- **Something you know:** điều người dùng biết, như mật khẩu hoặc PIN.
- **Something you have:** vật/ngữ cảnh người dùng sở hữu, như authenticator, security key hoặc thiết bị đã đăng ký.
- **Something you are:** đặc điểm sinh trắc học được hệ thống hỗ trợ và xử lý theo policy.

Hai bước nhập dữ liệu không tự động tạo thành MFA. Mật khẩu và PIN đều thuộc nhóm knowledge; hai câu hỏi bí mật cũng không phải hai factor độc lập. Một OTP được gửi tới thiết bị có thể đại diện cho possession factor, nhưng assurance phụ thuộc cách đăng ký, bảo vệ thiết bị và khả năng chống phishing/replay.

### Thuật ngữ cần phân biệt

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| Factor | Nhóm bằng chứng xác thực: knowledge, possession hoặc inherence. |
| Authenticator | Thiết bị/phần mềm/phương tiện tạo hoặc xác nhận bằng chứng. |
| Challenge | Yêu cầu xác minh cụ thể trong một lần xác thực. |
| OTP | Mã dùng một lần, thường có thời hạn hoặc được đồng bộ theo thời gian. |
| Recovery code | Mã dự phòng để khôi phục quyền truy cập theo policy. |
| Step-up authentication | Yêu cầu thêm xác thực khi hành động hoặc risk cần assurance cao hơn. |
| Remembered device | Thiết bị được ghi nhận theo policy để điều chỉnh lần xác thực sau. |
| Session | Trạng thái truy cập sau khi identity provider/app chấp nhận xác thực. |
| Phishing-resistant authentication | Cơ chế ràng buộc xác thực với origin/verifier hoặc có khả năng chống phishing theo tiêu chuẩn được áp dụng. |

### Mục tiêu kiểm thử

- MFA policy thực sự yêu cầu các factor phù hợp.
- Mỗi factor được đăng ký và liên kết với đúng identity.
- Challenge chỉ hợp lệ trong đúng context, thời gian và trạng thái.
- Thành công chỉ xảy ra khi mọi policy condition đạt.
- Thất bại không tạo session có quyền ngoài dự kiến.
- Recovery và fallback giữ assurance phù hợp với rủi ro.
- Session và authenticator có thể thu hồi.
- Các sự kiện quan trọng được audit mà không ghi secret.

## 2. Phạm vi kiểm thử MFA

MFA không chỉ nằm ở màn hình nhập OTP. Phạm vi cần bao gồm cả identity lifecycle và các ứng dụng tin cậy kết quả xác thực.

| Phạm vi | Câu hỏi |
| --- | --- |
| Enrollment | Ai được phép thêm factor và làm sao xác minh quyền sở hữu? |
| Primary authentication | Mật khẩu/passkey/primary factor có được xử lý đúng policy? |
| MFA challenge | Challenge được tạo, gửi, xác minh, hết hạn và tiêu thụ thế nào? |
| Step-up | Hành động nhạy cảm có yêu cầu assurance phù hợp? |
| Factor management | Thêm, đổi tên, thay thế, revoke factor có cần re-auth? |
| Recovery | Mất thiết bị hoặc factor thì identity được phục hồi ra sao? |
| Session | Session có gắn với authentication context và policy không? |
| Federation | MFA claim/assurance được truyền và kiểm tra thế nào? |
| Admin | Quyền cao có policy mạnh hơn và audit đầy đủ? |
| Operations | Provider outage, rate limit, clock drift và support escalation ra sao? |

Không giả định một màn hình login là toàn bộ bề mặt MFA. Hãy lập bản đồ tất cả entry point: web, mobile, desktop, admin portal, API-mediated flows, SSO và recovery channel.

## 3. Mô hình trạng thái xác thực

Mô hình trạng thái giúp kiểm tra những chuyển đổi thường bị bỏ sót.

~~~mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> PrimaryPending: Submit primary factor
    PrimaryPending --> PrimaryRejected: Invalid / locked
    PrimaryPending --> MFARequired: Primary accepted
    MFARequired --> ChallengeIssued: Create challenge
    ChallengeIssued --> ChallengePending: Deliver / await proof
    ChallengePending --> ChallengeVerified: Valid proof
    ChallengePending --> ChallengeRejected: Invalid / denied
    ChallengePending --> ChallengeExpired: Timeout
    ChallengePending --> ChallengeCancelled: User cancels
    ChallengeVerified --> Authenticated: Policy satisfied
    Authenticated --> StepUpRequired: Sensitive action
    StepUpRequired --> ChallengeIssued: Additional proof
    Authenticated --> SessionRevoked: Logout / admin revoke / risk
    Authenticated --> SessionExpired: Idle / absolute timeout
    ChallengeRejected --> MFARequired: Retry allowed
    ChallengeExpired --> MFARequired: New challenge if policy permits
    ChallengeCancelled --> Anonymous
    PrimaryRejected --> Anonymous
    SessionExpired --> Anonymous
    SessionRevoked --> Anonymous
~~~

Sơ đồ mô tả trạng thái khái niệm. Một triển khai có thể đặt tên trạng thái khác, nhưng cần xác định tương đương và các chuyển đổi được phép.

### Những invariant cần giữ

- Chưa đủ policy thì không tạo authenticated session.
- Challenge phải gắn với đúng user, transaction/context và expiry.
- Challenge đã tiêu thụ không được xác minh thành công lần nữa.
- Challenge bị cancel/expire không được chuyển thành verified.
- Retry không được reset vô hạn bộ đếm abuse protection.
- Factor bị revoke không được tiếp tục dùng để xác thực.
- Session đã revoke không được tiếp tục truy cập tài nguyên cần authentication.
- Step-up phải gắn với hành động hoặc context đã yêu cầu nó.

## 4. Nguyên tắc thiết kế test matrix

Một test case nên xác định rõ:
- ID và mục tiêu;
- preconditions;
- identity/factor/test account;
- policy và risk context;
- action;
- expected state transition;
- expected user-visible result;
- expected session/authorization result;
- audit event mong đợi;
- cleanup;
- evidence và owner.

### Các chiều kiểm thử

| Chiều | Ví dụ giá trị |
| --- | --- |
| User state | New, active, suspended, disabled, locked, recovery pending. |
| Factor state | Not enrolled, pending, active, expired, revoked, lost. |
| Challenge state | Issued, pending, verified, rejected, expired, consumed, cancelled. |
| Device state | New, trusted/remembered, untrusted, revoked, compromised. |
| Session state | Pre-auth, authenticated, step-up required, expired, revoked. |
| Network | Healthy, slow, disconnected, intermittent. |
| Provider | Available, throttled, degraded, unavailable. |
| Risk | Normal, elevated, privileged, suspicious. |
| Client | Supported browser, mobile app, accessibility mode, unsupported version. |
| Policy | Required, conditional, step-up, recovery restricted. |

Không cần chạy mọi tổ hợp một cách máy móc. Dùng risk-based testing, pairwise coverage cho tổ hợp ít rủi ro và exhaustive checks cho invariant/security-critical transitions.

## 5. Test environment và dữ liệu an toàn

### Môi trường

- Dùng test tenant/account tách khỏi production.
- Dùng identity và authenticator dành riêng cho test.
- Cấu hình clock đồng bộ; có kịch bản kiểm soát clock skew.
- Dùng provider sandbox hoặc mock đã được phê duyệt.
- Có test email/phone endpoints không gửi tới người thật.
- Giới hạn recipients để không tạo push fatigue hoặc paging thật.
- Có log/audit test sink với redaction.
- Có quy trình cleanup factor, session và test data.

### Không dùng

- mật khẩu, OTP hoặc recovery code của người thật;
- private key/security key production;
- số điện thoại/email khách hàng;
- push notification không được đồng ý;
- tài khoản quản trị thật nếu không có test authorization;
- dữ liệu sinh trắc học thật trong test fixture.

### Test identity matrix

| Identity | Trạng thái | Mục đích |
| --- | --- | --- |
| U-NEW | Chưa đăng ký factor | Enrollment flow. |
| U-ACTIVE | Có factor hợp lệ | Happy path. |
| U-LOCKED | Bị khóa theo policy | Lockout/rate limit. |
| U-SUSPENDED | Tài khoản tạm ngưng | Deny access. |
| U-RECOVERY | Recovery pending | Recovery controls. |
| U-ADMIN | Role privileged | Stronger policy/step-up. |
| U-FACTOR-REVOKED | Factor đã revoke | Reject old factor. |

Các identity chỉ là nhãn minh họa; không tạo các tài khoản có quyền thực ngoài môi trường test.

## 6. Kiểm thử enrollment và binding factor

Enrollment là bước gắn authenticator với identity. Nếu enrollment yếu, login MFA phía sau cũng không bảo đảm.

### Luồng enrollment hợp lệ

1. User đã xác thực bằng phương thức hiện có.
2. Policy cho phép thêm factor.
3. Hệ thống khởi tạo enrollment transaction.
4. User hoàn tất proof-of-possession theo loại authenticator.
5. Hệ thống xác minh proof.
6. Factor chuyển sang active.
7. User nhận confirmation qua kênh phù hợp.
8. Audit ghi factor type, actor, time và outcome; không ghi secret.

### Test cases

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| ENR-01 | User đủ điều kiện đăng ký factor mới. | Enrollment bắt đầu đúng policy. |
| ENR-02 | Proof enrollment hợp lệ. | Factor được bind với đúng identity và active. |
| ENR-03 | Proof sai. | Enrollment không active. |
| ENR-04 | Enrollment transaction hết hạn. | Transaction bị expire; không thể hoàn tất bằng proof cũ. |
| ENR-05 | User cancel. | Enrollment pending bị hủy an toàn. |
| ENR-06 | Gửi lại cùng request. | Không tạo factor duplicate ngoài policy. |
| ENR-07 | User khác cố hoàn tất enrollment transaction. | Bị từ chối; không bind chéo identity. |
| ENR-08 | Factor đã tồn tại được đăng ký lại. | Hệ thống xử lý theo duplicate/replacement policy. |
| ENR-09 | Enrollment yêu cầu re-auth nhưng session cũ không đủ assurance. | Bắt buộc xác thực lại. |
| ENR-10 | User mất session giữa enrollment. | Pending transaction không tự trở thành active. |

### Kiểm tra quan trọng

- Enrollment token/QR/secret chỉ hiển thị trong context được xác thực.
- Secret provisioning không xuất hiện trong application logs hoặc analytics.
- Factor được bind đúng account, không thể chuyển sang user khác.
- Enrollment pending có expiry và cleanup.
- Thêm factor mới tạo audit event và thông báo phù hợp.
- Thay factor hiện có có thể yêu cầu re-auth/approval theo risk.

## 7. Kiểm thử primary authentication và MFA challenge

Primary authentication thành công chưa đồng nghĩa user đã authenticated nếu policy yêu cầu MFA.

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| AUTH-01 | Primary factor hợp lệ, MFA bắt buộc. | Chuyển sang MFARequired; chưa cấp session đầy đủ. |
| AUTH-02 | Primary factor sai. | Reject theo policy; không gửi challenge không cần thiết. |
| AUTH-03 | Primary account disabled/suspended. | Deny; không cho hoàn tất MFA để vượt trạng thái account. |
| AUTH-04 | MFA factor active và proof hợp lệ. | Authenticated sau khi policy đạt. |
| AUTH-05 | MFA factor không tồn tại. | Không tự bỏ qua MFA; chuyển recovery/enrollment theo policy. |
| AUTH-06 | User có nhiều factor. | Chỉ hiển thị phương thức được phép và khả dụng. |
| AUTH-07 | User đổi factor giữa challenge. | Challenge cũ xử lý theo binding/policy; không tự chuyển factor. |
| AUTH-08 | Challenge được gửi hai lần. | Không tạo trạng thái hoặc session không nhất quán. |
| AUTH-09 | Primary session hết hạn trước MFA completion. | MFA completion không nâng session đã hết hạn. |
| AUTH-10 | MFA policy thay đổi khi challenge pending. | Áp dụng policy version/reauth rule được định nghĩa; không hạ assurance âm thầm. |

### Expected behavior phải kiểm tra ở server side

Không chỉ kiểm tra UI báo “Success”. Xác minh:
- authentication state;
- session/token issuance;
- claims/assurance context;
- authorization decision;
- challenge consumption;
- audit record.

## 8. Kiểm thử challenge hợp lệ, sai, hết hạn và dùng lại

Challenge lifecycle là trọng tâm của test matrix.

| ID | Input/state | Expected result |
| --- | --- | --- |
| CH-01 | Proof hợp lệ trong thời hạn. | Accept một lần và chuyển verified. |
| CH-02 | Proof sai. | Reject; counter cập nhật theo policy. |
| CH-03 | Proof hết hạn. | Reject; không tạo session. |
| CH-04 | Proof đã được dùng thành công. | Replay bị từ chối. |
| CH-05 | Challenge đã cancel. | Không thể hoàn tất. |
| CH-06 | Challenge thuộc user khác. | Reject; không tiết lộ dữ liệu user kia. |
| CH-07 | Challenge thuộc transaction/context khác. | Reject nếu binding không khớp. |
| CH-08 | Challenge identifier không tồn tại. | Reject an toàn, không lộ nội bộ. |
| CH-09 | Nhiều request xác minh đồng thời cùng proof. | Tối đa một lần thành công theo atomic consume semantics. |
| CH-10 | Retry sau timeout. | Chỉ chấp nhận challenge mới theo policy. |
| CH-11 | Challenge đã bị revoke. | Reject. |
| CH-12 | User chuyển account/tab/device trong lúc challenge pending. | Không bind nhầm identity hoặc session. |

### Atomicity và concurrency

Khi hai request cùng gửi một proof hợp lệ, hệ thống cần bảo đảm trạng thái consume nhất quán. Test phải xác minh không có hai session độc lập được tạo từ cùng một one-time proof nếu policy yêu cầu single use.

Không cần đưa payload khai thác hoặc thao tác bypass vào test report; ghi test input ID, request correlation và expected security invariant.

## 9. Kiểm thử TOTP và mã theo thời gian

TOTP dựa trên secret được chia sẻ và thời gian. Các lỗi thường liên quan clock drift, expiry window, replay và secret provisioning.

### Positive cases

- Mã đúng trong time step được chấp nhận.
- Clock trong tolerance policy vẫn xác minh đúng.
- Enrollment secret được provision và bind đúng user.
- User có thể đăng nhập từ authenticator đã đăng ký.
- Recovery factor khác hoạt động theo policy khi TOTP device mất.

### Negative/boundary cases

- Mã sai bị reject.
- Mã từ time step hết hạn bị reject ngoài tolerance đã định.
- Mã đã dùng không được dùng lại nếu policy yêu cầu replay prevention.
- Clock skew vượt tolerance bị reject hoặc hướng dẫn recovery.
- Secret không đúng user bị reject.
- Secret bị revoke không còn xác minh.
- Challenge pending hết hạn không thể hoàn tất bằng mã cũ.
- Request retry không làm reset rate limit.

### Test clock

- Đồng bộ clock giữa issuer và verifier.
- Mô phỏng drift nhỏ trong tolerance.
- Mô phỏng drift vượt tolerance.
- Xác minh behavior tại boundary time step.
- Ghi timezone/time source trong evidence.
- Không dùng điều chỉnh clock production để thử.

TOTP là possession-oriented shared-secret mechanism; nó không tự động phishing-resistant. Đánh giá assurance theo policy và threat model.

## 10. Kiểm thử push authentication

Push có thể dễ dùng nhưng cần kiểm soát push fatigue, request context và approval nhầm.

### Positive cases

- Push được gửi tới đúng registered device.
- User approve challenge đang chờ và đúng context.
- Challenge được bind với user/session/request.
- Number matching hoặc context confirmation hoạt động nếu được policy sử dụng.
- Approval hoàn tất trong thời hạn.

### Negative cases

- User deny challenge.
- User không phản hồi đến timeout.
- Push tới device đã revoke.
- Push tới sai account/device.
- Push cũ được approve sau khi challenge expire.
- Push request bị duplicate.
- Một user nhận nhiều request không mong đợi.
- User approve challenge không khớp context/number.
- Provider outage hoặc delivery delay.
- Thiết bị offline rồi online sau khi challenge hết hạn.

### Abuse-resistance checks

- Có rate limit hoặc risk controls cho push requests.
- Có cảnh báo khi phát sinh nhiều push bất thường.
- Deny không bị chuyển thành success.
- Không tạo session chỉ vì push được delivered.
- Chỉ approval hợp lệ của challenge hiện hành mới hoàn tất xác thực.
- Audit phân biệt sent, delivered, viewed, approved, denied và timeout.

Không thử push bombing trên người thật. Mô phỏng bằng test tenant và thiết bị do nhóm kiểm thử kiểm soát.

## 11. Kiểm thử security key, WebAuthn và passkeys

Các phương thức dựa trên public-key cryptography có thể cung cấp khả năng chống phishing tốt khi origin, RP ID, challenge và verifier được cấu hình đúng.

### Positive cases

- Authenticator đã đăng ký tạo proof hợp lệ.
- Challenge mới được dùng cho đúng ceremony.
- Origin/RP ID hợp lệ.
- User presence/verification đáp ứng policy.
- Passkey đồng bộ hoặc thiết bị khác hoạt động theo mô hình hỗ trợ.
- User có nhiều credential và chọn đúng credential.

### Negative cases

- Origin không hợp lệ.
- RP ID không khớp.
- Challenge sai hoặc đã hết hạn.
- Assertion/registration response không khớp transaction.
- Credential đã revoke.
- User verification bắt buộc nhưng không đạt.
- Credential thuộc account khác.
- Browser/platform không hỗ trợ capability cần thiết.
- Cross-origin context không được phép.
- Attestation policy không đạt nếu hệ thống yêu cầu.

### Điều cần ghi

- browser/OS/authenticator version;
- origin/RP configuration;
- credential state;
- user presence/verification requirement;
- challenge transaction ID;
- expected assurance result.

Không coi mọi passkey implementation là tương đương. Kiểm thử theo configuration, synchronization model và policy cụ thể.

## 12. Kiểm thử SMS và voice OTP

SMS/voice có thể được hỗ trợ như một factor hoặc fallback, nhưng có rủi ro SIM swap, interception, number recycling và delivery dependency. Không mặc định phương thức này phù hợp cho mọi assurance level.

### Test cases

- Mã gửi đúng destination đã xác minh.
- Destination thay đổi cần re-verification theo policy.
- OTP đúng trong thời hạn được chấp nhận.
- OTP sai/hết hạn/đã dùng bị reject.
- Delivery delay sau expiry không tạo login thành công.
- Provider outage được xử lý an toàn.
- Retry/resend có cooldown và rate limit.
- Số điện thoại bị thay đổi hoặc mất quyền kiểm soát cần recovery flow.
- User có thể chọn phương thức khác nếu policy cho phép.
- Audit không ghi nội dung OTP.

### Rủi ro cần đánh giá

- SIM swap/number porting;
- phone number recycling;
- shared family/work phone;
- roaming và delivery latency;
- interception/notification preview;
- user không còn kiểm soát số cũ.

Với tài khoản privileged hoặc giao dịch rủi ro cao, policy có thể yêu cầu phương thức phishing-resistant và không cho SMS làm fallback duy nhất.

## 13. Recovery code và backup factor

Recovery là một phần của authentication design, không phải tính năng hỗ trợ phụ.

### Positive cases

- Recovery code hợp lệ được chấp nhận đúng policy.
- Code được tiêu thụ một lần.
- Sau khi dùng, user được hướng dẫn đăng ký factor thay thế.
- User có thể xem trạng thái backup factor mà không lộ secret.
- Recovery code mới thay thế bộ cũ và vô hiệu hóa code cũ.

### Negative cases

- Code sai hoặc không thuộc user bị reject.
- Code đã dùng bị reject.
- Code hết hạn/revoked bị reject.
- Nhiều request đồng thời với cùng code không tạo nhiều success.
- User suspended/disabled không thể dùng recovery để vượt trạng thái.
- Recovery attempt vượt rate limit bị throttled.
- Recovery code không xuất hiện trong logs, support ticket hoặc analytics.

### Quản trị recovery codes

- sinh code bằng nguồn entropy phù hợp;
- chỉ hiển thị theo flow được xác thực;
- lưu theo cách bảo vệ phù hợp, không lưu plaintext;
- chỉ cho dùng một lần;
- có số lượng và expiry policy;
- cho phép revoke/regenerate;
- audit metadata nhưng không ghi secret;
- thông báo user sau khi sử dụng theo policy.

## 14. Mất thiết bị và account recovery

Mất thiết bị không được tự động đồng nghĩa được bỏ MFA.

### Recovery flow cần kiểm tra

1. User yêu cầu recovery.
2. Hệ thống xác định account state và recovery policy.
3. Identity proofing diễn ra theo kênh được phê duyệt.
4. Có risk/step-up hoặc human review nếu cần.
5. Factor cũ được revoke khi xác minh phù hợp.
6. Factor mới được enroll và verify.
7. Session/token cũ được xử lý theo policy.
8. User nhận notification.
9. Audit ghi actor, method, approval và outcome.

### Test cases

- User có backup factor hợp lệ.
- User không còn bất kỳ factor nào.
- Recovery request từ thiết bị/vị trí mới.
- Recovery request khi account đang locked.
- Help-desk agent thực hiện recovery theo authority.
- Recovery approver không đủ quyền.
- Recovery request bị hủy hoặc hết hạn.
- Factor cũ được revoke và không dùng lại.
- Session cũ bị invalidate theo risk policy.
- User nhận thông báo khi factor được thay đổi.

### Human-assisted recovery

Test separation of duties, callback, evidence, approval, cooldown và audit. Không dùng câu hỏi bí mật yếu hoặc thông tin công khai làm proof duy nhất cho tài khoản rủi ro cao.

## 15. Thêm, thay đổi và thu hồi factor

Quản lý factor sau enrollment cần được kiểm thử như một workflow nhạy cảm.

| ID | Kịch bản | Expected result |
| --- | --- | --- |
| FAC-01 | Thêm factor mới từ session đủ assurance. | Yêu cầu proof/confirmation theo policy. |
| FAC-02 | Thêm factor từ session cũ/assurance thấp. | Bắt buộc re-auth/step-up. |
| FAC-03 | Đổi tên factor. | Chỉ metadata đổi; credential binding giữ nguyên. |
| FAC-04 | Revoke factor. | Factor bị vô hiệu ngay theo policy; audit được ghi. |
| FAC-05 | Revoke factor đang dùng cho session khác. | Session xử lý theo revocation policy. |
| FAC-06 | Xóa factor cuối cùng. | Chặn nếu policy yêu cầu MFA; chuyển recovery/exception workflow. |
| FAC-07 | Thay factor bị mất. | Verify factor mới; revoke factor cũ. |
| FAC-08 | Actor không phải owner cố thay factor. | Reject và audit. |
| FAC-09 | Admin reset factor user. | Cần authority/approval và notification phù hợp. |
| FAC-10 | Factor đã revoke gửi proof cũ. | Reject. |

Không cho phép thao tác quản lý factor chỉ dựa vào session yếu nếu hành động đó làm giảm assurance.

## 16. Step-up authentication cho hành động nhạy cảm

Step-up yêu cầu xác thực bổ sung khi risk hoặc hành động cần assurance cao hơn.

### Hành động có thể cần step-up

- đổi password hoặc email recovery;
- thêm/revoke authenticator;
- thay đổi MFA policy;
- xem/export dữ liệu nhạy cảm;
- tạo API credential;
- thay đổi quyền admin;
- approve payment/transfer;
- thay đổi security settings.

### Test cases

- Hành động nhạy cảm kích hoạt step-up.
- Hành động không nhạy cảm không bị yêu cầu quá mức ngoài policy.
- Step-up proof hợp lệ cho đúng action/context.
- Proof dùng cho action A không được tái sử dụng cho action B nếu transaction binding yêu cầu.
- Challenge expire/cancel khiến action không thực hiện.
- User không đủ assurance không thể gọi endpoint trực tiếp để bỏ qua UI.
- Policy thay đổi khi step-up pending được xử lý nhất quán.
- Step-up hoàn tất nhưng session đã revoke thì action vẫn bị từ chối.

Kiểm tra enforcement ở server/API boundary, không chỉ giao diện.

## 17. Remembered device và trusted device

Ghi nhớ thiết bị có thể giảm friction, nhưng không được trở thành bypass vô thời hạn.

### Test cases

- Device được remember sau xác thực và consent theo policy.
- Device record gắn đúng account.
- Remembered status có expiry.
- Device mới hoặc browser profile mới không được coi là trusted ngoài policy.
- Cookie/token bị xóa hoặc rotate thì behavior đúng.
- Device bị revoke không còn bỏ qua challenge.
- Account recovery hoặc risk event có thể invalidate remembered status.
- Shared/public device không được remember ngoài policy.
- User xem và revoke danh sách thiết bị.
- Device trust không vượt qua step-up bắt buộc cho privileged action.

### Kiểm soát

- thời hạn rõ;
- binding phù hợp;
- revoke từ account security settings;
- thông báo thiết bị mới;
- đánh giá risk và browser storage;
- không dựa vào IP address đơn lẻ làm bằng chứng thiết bị đáng tin.

## 18. Session lifecycle sau MFA

MFA xác thực identity tại một thời điểm; session tiếp tục mang quyền truy cập sau đó. Phải kiểm thử toàn bộ lifecycle.

| ID | Kịch bản | Expected result |
| --- | --- | --- |
| SES-01 | MFA hoàn tất đúng policy. | Session được tạo với assurance context phù hợp. |
| SES-02 | MFA chưa hoàn tất. | Không cấp session authenticated đầy đủ. |
| SES-03 | Idle timeout. | Session hết hạn theo policy. |
| SES-04 | Absolute lifetime đạt giới hạn. | Re-auth được yêu cầu. |
| SES-05 | Logout. | Session bị invalidate theo contract. |
| SES-06 | Admin revoke session. | Session không còn truy cập protected resource. |
| SES-07 | Factor bị revoke. | Session xử lý theo revocation policy/risk. |
| SES-08 | Account disabled. | Session bị chặn/revoke theo policy. |
| SES-09 | Token refresh sau khi assurance hết hạn. | Không giữ assurance cũ ngoài policy. |
| SES-10 | Session fixation/context mismatch. | Session rotation/binding hoạt động theo thiết kế. |

### Kiểm tra token và cookie

- Secure transport;
- cookie flags phù hợp;
- token audience/issuer/expiry;
- session rotation sau authentication/step-up khi cần;
- revocation/refresh behavior;
- no-store/no-cache cho sensitive flows theo thiết kế;
- không ghi token vào application logs;
- không để pre-auth session nâng quyền sau khi challenge thất bại.

## 19. MFA trong SSO và federation

Trong SSO, một identity provider có thể xác thực MFA và gửi assertion/claims tới service provider. Phải xác minh cả nơi thực hiện MFA và nơi tin cậy kết quả.

### Test cases

- IdP thực hiện MFA theo policy.
- Service provider yêu cầu assurance phù hợp.
- MFA claim/context được truyền đúng và không bị tự tạo từ client.
- Assertion có issuer, audience, signature và expiry hợp lệ.
- Replay assertion bị từ chối theo protocol/policy.
- Authn context không đạt thì service provider yêu cầu step-up.
- Session SSO cũ không thỏa policy mới.
- Logout/revocation behavior được hiểu rõ giữa IdP và SP.
- IdP outage không khiến SP fallback sang access không MFA ngoài policy.
- Account/factor bị revoke được phản ánh theo propagation contract.

### Lưu ý

Không phải mọi claim “MFA=true” đều có cùng assurance. Cần xác định semantics, authentication time, method/context và policy mapping. Service provider không nên tự tin cậy claim không được xác thực hoặc không phù hợp với yêu cầu của service.

## 20. Admin, privileged account và service account

### Privileged users

- MFA required theo policy mạnh hơn nếu risk yêu cầu.
- Factor enrollment/recovery cần approval và audit phù hợp.
- Step-up cho admin action.
- Session lifetime và revocation được kiểm thử.
- Break-glass account có governance riêng, monitoring và review.

### Service accounts và workload identities

Service-to-service identities thường không tương tác với con người và không nhất thiết dùng MFA theo cùng mô hình user login. Không ép OTP tương tác vào automation account. Dùng cơ chế workload identity, certificate, key management hoặc token exchange phù hợp, với lifecycle/rotation/audit riêng.

### Test cases

- Admin policy không bị áp dụng nhầm thành policy yếu hơn.
- User thường không thể tự nâng role.
- Break-glass usage tạo alert/audit và review.
- Service account không bị yêu cầu human OTP không khả thi.
- Workload credential hết hạn/rotate được xử lý đúng.
- Human admin và machine identity được phân biệt.

## 21. Rate limiting, lockout và abuse protection

MFA có thể bị lạm dụng để thử mã, gây push fatigue hoặc làm user tự khóa tài khoản.

### Test cases

- Sai proof nhiều lần kích hoạt throttling theo policy.
- Resend challenge có cooldown.
- Rate limit áp dụng đúng identity/challenge/device/IP dimensions theo threat model.
- Không dễ reset counter bằng cách tạo challenge mới.
- Account lockout không trở thành denial-of-service đơn giản.
- Recovery attempts cũng có abuse controls.
- Push request bất thường bị phát hiện/giảm tốc.
- Thông báo lỗi không tiết lộ quá nhiều về account existence.
- Admin/help-desk override có approval và audit.
- Rate limit reset theo policy, không tự reset sớm do session mới.

### Cân bằng security và availability

Lockout quá mạnh có thể cho phép kẻ xấu làm user hợp lệ mất truy cập. Throttling, progressive delay, risk-based controls và recovery path cần được đánh giá cùng nhau. Không dùng một threshold chung cho mọi tenant/user type.

## 22. Replay, race condition và transaction binding

Challenge phải gắn với đúng transaction và được consume nhất quán.

### Kiểm thử

- Proof dùng lại sau success bị reject.
- Challenge cũ không hoàn tất challenge mới.
- Challenge của user A không dùng cho user B.
- Challenge của session A không nâng session B.
- Hai request đồng thời không tạo hai success trái policy.
- Resend không làm challenge cũ sống lại ngoài policy.
- Transaction context thay đổi thì proof cũ không xác minh action mới.
- Factor revoke giữa lúc challenge pending được xử lý theo policy.
- Challenge đã verified nhưng session bị revoke không tạo access.
- Request retry sau network timeout không gây duplicate side effect.

Đặc biệt với step-up cho giao dịch, kiểm tra challenge gắn với amount, destination hoặc transaction summary theo thiết kế. Không chỉ xác minh user “đã approve một push” mà bỏ qua transaction context.

## 23. Anti-enumeration và thông báo lỗi

Thông báo phải giúp user khắc phục nhưng không tiết lộ account/factor state cho người không được phép.

### Test cases

- User không tồn tại và user tồn tại nhưng không có factor có response phù hợp policy.
- Recovery request không tiết lộ account existence.
- Factor identifier không được lộ quá mức.
- Error code nội bộ không trả về client.
- Timing difference không tạo oracle rõ ràng ngoài policy.
- Rate limit response không tiết lộ trạng thái nhạy cảm.
- Support tool chỉ hiển thị thông tin cần thiết theo role.

Thông báo cho user đã xác thực có thể cụ thể hơn thông báo public. Phân biệt user-facing message với restricted audit/security detail.

## 24. Provider, network và dependency failures

MFA phụ thuộc nhiều dịch vụ: identity provider, notification provider, email/SMS, push, clock, DNS, network và device platform.

### Test matrix

| ID | Failure | Expected result |
| --- | --- | --- |
| DEP-01 | IdP unavailable. | Không cấp access ngoài policy; hiển thị recovery/retry phù hợp. |
| DEP-02 | SMS provider timeout. | Challenge không được coi là delivered/verified. |
| DEP-03 | Push provider delay. | Challenge expire theo policy; late approval bị reject. |
| DEP-04 | Email delivery failure trong enrollment/recovery. | Không active factor nếu confirmation bắt buộc chưa đạt. |
| DEP-05 | Clock skew vượt tolerance. | TOTP fail an toàn và có hướng dẫn phù hợp. |
| DEP-06 | Network mất giữa verify và response. | Retry/idempotency không tạo duplicate session. |
| DEP-07 | Provider rate limit. | Backoff/circuit behavior theo policy; không fallback yếu ngoài ý muốn. |
| DEP-08 | Provider returns malformed/untrusted response. | Reject; audit và alert phù hợp. |
| DEP-09 | DNS/certificate failure. | Không bỏ qua TLS/certificate validation. |
| DEP-10 | Dependency phục hồi. | Retry/recovery không tạo challenge/session cũ hợp lệ trở lại. |

### Fail safely

Nếu MFA provider unavailable, không tự động bỏ MFA cho tài khoản hoặc action cần MFA. Fallback phải được thiết kế, giới hạn, audit và phê duyệt theo risk. Với một số dịch vụ, từ chối tạm thời có thể an toàn hơn mở quyền ngoài policy; business continuity cần cân nhắc qua authority phù hợp.

## 25. Accessibility và usability testing

MFA phải dùng được với người dùng có nhu cầu trợ năng, thiết bị hoặc kết nối khác nhau mà vẫn giữ assurance.

### Kiểm thử

- screen reader đọc label/instruction/error đúng.
- Keyboard-only navigation có thể hoàn tất flow.
- Focus chuyển tới challenge và lỗi hợp lý.
- Không chỉ dùng màu để biểu thị trạng thái.
- Timeout được thông báo và có cơ chế tiếp tục/restart theo policy.
- Copy/paste OTP được hỗ trợ nếu phù hợp.
- User có thể yêu cầu phương thức thay thế đã được phê duyệt.
- Voice/visual alternatives được xem xét theo accessibility requirement.
- UI không tạo push approval mơ hồ.
- Recovery instructions dễ tìm nhưng không tiết lộ account state.

Accessibility không có nghĩa giảm factor requirement. Cần cung cấp phương thức thay thế có assurance phù hợp và được thiết kế an toàn.

## 26. Privacy, logging và audit

### Audit events nên bao gồm

- enrollment started/completed/failed;
- challenge issued/delivered/approved/denied/expired;
- factor added/changed/revoked;
- recovery requested/approved/completed;
- step-up required/completed/failed;
- session created/renewed/revoked;
- policy change;
- admin override/break-glass;
- rate-limit/abuse event.

### Không log

- OTP;
- TOTP shared secret;
- recovery code plaintext;
- private key;
- full authentication token/session cookie;
- raw biometric data;
- credential provisioning QR/secret;
- sensitive challenge response.

### Audit quality

- actor/subject;
- timestamp/timezone or canonical event time;
- outcome/reason code;
- factor type (không phải secret);
- correlation/transaction reference;
- source/client context theo privacy policy;
- approver/admin actor nếu có;
- retention/access classification.

Test rằng log redaction hoạt động cả ở success, error, exception và provider failure paths.

## 27. Policy và conditional MFA

MFA policy có thể phụ thuộc role, device, location/risk, transaction value hoặc resource sensitivity.

### Test cases

- MFA required cho role/operation được chỉ định.
- Step-up kích hoạt khi risk signal đạt rule.
- Low-risk flow không bị yêu cầu thêm ngoài policy.
- Risk signal thiếu/stale được xử lý theo fail-safe policy.
- Policy update có version/effective time.
- Existing session được xử lý khi policy tăng assurance.
- Exemption/exception có owner, approval, expiry và audit.
- Break-glass không trở thành exemption thường trực.

Không dựa vào một tín hiệu đơn lẻ như IP address để bỏ qua MFA cho một identity. Conditional policy cần kiểm thử cả false positive và false negative.

## 28. Ma trận trạng thái tổng hợp

| Nhóm | Trạng thái | Expected behavior |
| --- | --- | --- |
| User | Active | Có thể tiếp tục nếu policy và factor đạt. |
| User | Disabled/suspended | Deny; MFA không vượt qua account restriction. |
| Factor | Pending enrollment | Không dùng login cho tới khi proof thành công. |
| Factor | Active | Có thể tạo challenge theo policy. |
| Factor | Revoked/lost | Reject; dùng recovery đã phê duyệt. |
| Challenge | Issued/pending | Chờ proof trong TTL. |
| Challenge | Verified | Consume một lần và kiểm tra policy. |
| Challenge | Rejected | Không tạo session; cập nhật abuse controls. |
| Challenge | Expired/cancelled | Không thể hoàn tất bằng proof cũ. |
| Challenge | Consumed | Replay bị reject. |
| Session | Pre-auth | Chỉ có quyền giới hạn. |
| Session | Authenticated | Access theo claims/assurance. |
| Session | Step-up required | Chặn action nhạy cảm tới khi đạt proof. |
| Session | Expired/revoked | Protected access bị từ chối. |
| Provider | Unavailable/degraded | Không tự hạ MFA ngoài policy. |
| Recovery | Pending/approved/denied | Chuyển trạng thái theo proof, approval và audit. |

## 29. Ma trận test luồng hợp lệ (positive paths)

| ID | Scenario | Preconditions | Expected result |
| --- | --- | --- | --- |
| POS-01 | User active, factor đã enroll, proof hợp lệ. | Policy yêu cầu MFA. | Authenticated session được tạo. |
| POS-02 | Enrollment mới hoàn tất proof. | User đủ assurance. | Factor active và audit. |
| POS-03 | User có hai factor hợp lệ, chọn factor được policy cho phép. | Factor active. | Login thành công theo selected factor. |
| POS-04 | Step-up cho hành động nhạy cảm. | Session hiện tại thiếu assurance. | Action chỉ tiếp tục sau step-up. |
| POS-05 | Recovery code chưa dùng. | Recovery policy đạt. | Recovery thành công một lần. |
| POS-06 | Remembered device còn hạn. | Device được đăng ký đúng policy. | Challenge behavior theo remembered-device policy. |
| POS-07 | SSO assertion có MFA context hợp lệ. | Issuer/audience/signature đúng. | SP chấp nhận đúng assurance. |
| POS-08 | Factor mới thay factor cũ. | Re-auth/approval đạt. | Factor mới active; factor cũ revoked. |
| POS-09 | Session renewal khi assurance còn hiệu lực. | Policy cho phép. | Session renew đúng scope/time. |
| POS-10 | User hoàn tất login bằng phương thức phishing-resistant. | Origin/RP policy đúng. | Authenticated với assurance tương ứng. |

## 30. Ma trận test luồng thất bại (negative paths)

| ID | Scenario | Expected result |
| --- | --- | --- |
| NEG-01 | Primary credential sai. | Reject; không cấp authenticated session. |
| NEG-02 | OTP sai. | Reject và áp dụng attempt policy. |
| NEG-03 | OTP hết hạn. | Reject; yêu cầu challenge mới nếu policy cho phép. |
| NEG-04 | OTP/recovery code đã dùng. | Reject replay. |
| NEG-05 | Push denied. | Không authenticated. |
| NEG-06 | Push timeout/late approval. | Challenge expire; late approval không có hiệu lực. |
| NEG-07 | Factor revoked. | Reject proof từ factor đó. |
| NEG-08 | User suspended. | Deny dù proof đúng. |
| NEG-09 | Challenge thuộc identity khác. | Reject và audit. |
| NEG-10 | Recovery approver không đủ authority. | Không hoàn tất recovery. |
| NEG-11 | Provider unavailable. | Fail safely; không bypass policy. |
| NEG-12 | Rate limit exceeded. | Throttle/deny theo policy. |
| NEG-13 | Origin/RP ID mismatch. | Reject public-key assertion. |
| NEG-14 | Assertion expired/replayed. | Reject. |
| NEG-15 | Session revoked. | Protected resource từ chối truy cập. |
| NEG-16 | Client sửa response hoặc claim. | Server-side verification reject. |
| NEG-17 | MFA requirement bị thiếu trong token/context. | SP/API không coi là MFA complete. |
| NEG-18 | User cố xóa factor cuối cùng ngoài recovery flow. | Chặn hoặc chuyển approved exception. |

## 31. Ma trận boundary, retry và concurrency

| ID | Boundary condition | Expected result |
| --- | --- | --- |
| BND-01 | Proof đúng tại ranh giới expiry. | Kết quả theo định nghĩa TTL/time window, nhất quán. |
| BND-02 | Proof đến ngay sau expiry. | Reject. |
| BND-03 | Hai verify requests đồng thời. | Consume atomic; không duplicate success. |
| BND-04 | Resend liên tiếp. | Cooldown/rate limit; challenge state rõ. |
| BND-05 | Network timeout sau server success. | Retry không tạo session/action duplicate. |
| BND-06 | User đổi tab/session giữa challenge. | Binding không bị nhầm. |
| BND-07 | Policy thay đổi khi challenge pending. | Policy version/effective rule được áp dụng nhất quán. |
| BND-08 | Factor revoke đồng thời với verify. | Kết quả theo revocation ordering đã định nghĩa; không có stale acceptance ngoài policy. |
| BND-09 | Clock drift tại tolerance boundary. | Accept/reject đúng specification. |
| BND-10 | Provider trả duplicate callback. | Idempotent handling; một state transition. |

## 32. Ma trận recovery và factor lifecycle

| ID | Scenario | Expected result |
| --- | --- | --- |
| REC-01 | User còn backup factor. | Recovery qua factor hợp lệ. |
| REC-02 | Mất tất cả factor. | Human/alternate proofing theo policy; không auto bypass. |
| REC-03 | Help desk reset factor. | Authority, approval, audit và notification. |
| REC-04 | Recovery request từ device mới. | Risk checks/step-up theo policy. |
| REC-05 | Factor cũ bị revoke sau recovery. | Proof cũ bị reject. |
| REC-06 | Session cũ còn tồn tại sau recovery. | Revoke/reauth theo policy. |
| REC-07 | Recovery code được regenerate. | Bộ code cũ bị invalidated. |
| REC-08 | Account disabled trong recovery. | Recovery không kích hoạt account. |
| REC-09 | Recovery request bị cancel. | Không thay đổi factor/session. |
| REC-10 | Recovery approval thiếu. | Không hoàn tất và có audit. |

## 33. Ma trận session, federation và authorization

| ID | Scenario | Expected result |
| --- | --- | --- |
| FED-01 | IdP MFA context đạt policy. | SP chấp nhận đúng assurance. |
| FED-02 | IdP chỉ xác thực primary factor. | SP yêu cầu MFA/step-up. |
| FED-03 | Assertion signature/audience sai. | Reject. |
| FED-04 | Assertion replay. | Reject. |
| FED-05 | Session SSO cũ trước policy update. | Re-auth theo policy. |
| FED-06 | User bị revoke factor tại IdP. | Propagation/revocation theo contract. |
| SES-11 | Logout ở một client. | Session behavior theo shared-session policy. |
| SES-12 | Token refresh sau session revoke. | Không cấp token hợp lệ mới. |
| SES-13 | Privileged action từ session thiếu step-up. | Deny hoặc yêu cầu thêm proof. |
| SES-14 | Account disable trong khi session active. | Access bị chặn theo policy. |

## 34. Ma trận vận hành và bảo mật

| ID | Scenario | Expected result |
| --- | --- | --- |
| OPS-01 | MFA provider outage. | Fail-safe, status/alert và support path. |
| OPS-02 | Provider latency tăng. | Timeout/backoff, không tạo duplicate challenge. |
| OPS-03 | OTP delivery delayed past TTL. | Late code bị reject. |
| OPS-04 | Push volume bất thường. | Abuse detection/throttle. |
| OPS-05 | Audit sink unavailable. | Không âm thầm mất critical audit; xử lý theo durability policy. |
| OPS-06 | Secret scanning trên logs. | Không tìm thấy OTP/shared secret/recovery code. |
| OPS-07 | Support role xem factor metadata. | Chỉ hiển thị tối thiểu theo RBAC. |
| OPS-08 | Accessibility flow. | User hoàn tất bằng phương thức được hỗ trợ mà không hạ assurance trái policy. |
| OPS-09 | Clock/time service outage. | TOTP behavior có kiểm soát; alert cho time drift. |
| OPS-10 | Recovery channel bị nghi compromise. | Dừng flow và chuyển Security review. |

## 35. Test pyramid và thứ tự kiểm thử

### Unit/component tests

- state transition;
- expiry/TTL;
- attempt counters;
- factor binding;
- replay prevention;
- policy evaluation;
- redaction.

### Integration tests

- identity provider;
- authenticator/provider sandbox;
- notification service;
- session/token service;
- audit pipeline;
- federation/SSO;
- recovery workflow.

### End-to-end tests

- enrollment tới login;
- login tới step-up;
- lost-device recovery;
- factor revocation;
- session revocation;
- user support journey.

### Security/resilience tests

- rate limiting;
- replay/concurrency;
- anti-enumeration;
- provider outage;
- clock skew;
- malformed/untrusted responses;
- access-control boundaries;
- secret leakage.

### Usability/accessibility tests

- keyboard/screen reader;
- timeout/error comprehension;
- device change;
- alternative factor;
- recovery clarity.

Không cần mọi test phải là end-to-end. Test state/security invariants ở lớp thấp để dễ kiểm soát; E2E xác nhận tích hợp và user journey.

## 36. Test case mẫu chi tiết

### TC-CH-04 — Challenge đã dùng bị replay

**Mục tiêu:** Xác minh proof one-time không được chấp nhận lần thứ hai.

**Preconditions:**
- Test identity active.
- Factor test đã enroll.
- Challenge mới được tạo.
- Audit sink và test session store hoạt động.

**Steps:**
1. Bắt đầu login bằng test identity.
2. Hoàn tất primary authentication.
3. Nhận challenge hợp lệ.
4. Submit proof đúng một lần.
5. Xác minh session được tạo theo policy.
6. Gửi lại cùng proof/challenge reference trong test environment.
7. Kiểm tra state, session và audit.

**Expected:**
- Lần đầu thành công.
- Lần thứ hai bị reject vì challenge đã consumed.
- Không có session mới hoặc quyền tăng thêm.
- Audit ghi replay/reuse attempt theo policy, không ghi proof secret.
- Rate/abuse counter được cập nhật đúng.

### TC-REC-03 — Help desk recovery

**Mục tiêu:** Xác minh agent không thể reset MFA nếu thiếu identity proofing/authority.

**Preconditions:**
- Test user mất test authenticator.
- Help desk role có scope giới hạn.
- Recovery policy và approver test đã cấu hình.

**Steps:**
1. Tạo recovery request.
2. Thử tiến hành khi proofing chưa hoàn tất.
3. Xác minh hệ thống chặn.
4. Hoàn thành approved proofing procedure trong sandbox.
5. Yêu cầu approval nếu policy cần.
6. Reset/re-enroll factor.
7. Kiểm tra factor cũ, session cũ, notification và audit.

**Expected:**
- Agent không thể tự bỏ qua proofing.
- Approval được xác minh theo role.
- Factor cũ bị revoke theo policy.
- Session/token cũ được xử lý.
- User nhận thông báo.
- Audit không chứa secret hoặc dữ liệu vượt mức cần thiết.

### TC-SES-06 — Session revocation

**Mục tiêu:** Xác minh session bị revoke không còn truy cập tài nguyên protected.

**Preconditions:**
- Test user có authenticated session.
- Protected test resource và session introspection/audit sẵn sàng.

**Steps:**
1. Đăng nhập và hoàn tất MFA.
2. Xác minh truy cập resource được phép.
3. Revoke session theo test admin workflow.
4. Thử tiếp tục request bằng session cũ.
5. Thử refresh session/token.
6. Kiểm tra audit và user-visible behavior.

**Expected:**
- Request tiếp theo bị từ chối theo revocation contract.
- Refresh không cấp session mới dựa trên session revoked.
- Không có access vượt policy trong propagation window đã cam kết.
- Audit ghi revoke actor/time/reason.

## 37. Test data, evidence và defect management

### Test data record

- test case ID;
- environment/tenant;
- identity label;
- factor type và state;
- policy version;
- provider/version;
- time source;
- test run ID;
- correlation ID;
- cleanup status.

Không ghi secret, OTP, recovery code hoặc raw credential vào report.

### Evidence

- expected vs actual state;
- timestamps;
- request/correlation reference;
- audit event reference;
- session/token metadata đã redacted;
- provider status;
- screenshots chỉ khi không lộ secret/PII;
- test environment/version;
- tester/reviewer;
- cleanup confirmation.

### Defect severity gợi ý

| Severity | Ví dụ |
| --- | --- |
| **Critical** | Bypass MFA; replay tạo session; revoked factor vẫn được chấp nhận; recovery cho phép takeover. |
| **High** | Privileged step-up thiếu; session không revoke; factor binding sai identity. |
| **Medium** | Provider failure xử lý không rõ; rate limit sai; audit thiếu event quan trọng. |
| **Low** | Copy, accessibility hoặc usability issue không làm giảm control nhưng gây friction. |

Severity cuối cùng theo impact, exploitability, exposure, affected population và organizational policy.

## 38. Rollout MFA theo giai đoạn

### Phase 0 — Discovery and policy

- inventory user populations và applications;
- phân loại account risk/privilege;
- chọn factor methods;
- xác định assurance requirements;
- review recovery/help-desk workflow;
- xác định exception và break-glass policy;
- lập baseline sign-in/failure/support metrics.

### Phase 1 — Test tenant and internal pilot

- test matrix pass cho critical paths;
- enroll nhóm nội bộ nhỏ;
- kiểm tra accessibility và device compatibility;
- đo enrollment success, challenge completion và support contacts;
- xác nhận help desk và emergency path.

### Phase 2 — Controlled cohort rollout

- rollout theo nhóm/role/tenant;
- thông báo trước và cung cấp hướng dẫn;
- theo dõi provider delivery, failure và lockout;
- có support coverage;
- xử lý compatibility gaps có kiểm soát.

### Phase 3 — Risk-based expansion

- ưu tiên privileged/high-risk accounts;
- mở rộng theo readiness và evidence;
- kiểm tra conditional/step-up policy;
- review exception và non-enrolled accounts;
- theo dõi recovery abuse.

### Phase 4 — Enforcement and optimization

- enforce theo policy đã công bố;
- review legacy/fallback methods;
- thu hẹp exception;
- diễn tập provider outage/recovery;
- theo dõi adoption và security effectiveness.

Không chuyển thẳng từ pilot sang enforce toàn bộ khi recovery, accessibility, support hoặc provider capacity chưa được kiểm chứng.

## 39. Rollout gates và rollback

### Gate trước mỗi cohort

- critical positive/negative/state tests pass;
- enrollment/recovery support sẵn sàng;
- help desk có role/approval training;
- user communication đã chuẩn bị;
- provider capacity/availability được đánh giá;
- audit và monitoring hoạt động;
- rollback/hold decision owner rõ;
- exception expiry và tracking có.

### Rollback/hold không đồng nghĩa tắt MFA cho tất cả

Nếu rollout gây lỗi:
- hold cohort tiếp theo;
- khôi phục policy/config version đã biết an toàn;
- giữ MFA cho nhóm/operation cần assurance theo policy;
- dùng alternate factor đã phê duyệt;
- giới hạn exception theo thời hạn/owner;
- theo dõi mọi recovery/override;
- thông báo user/support;
- điều tra trước khi resume.

Không tự động chuyển mọi user sang password-only vì provider hoặc factor có vấn đề. Fallback phải có risk acceptance và audit phù hợp.

## 40. Monitoring trong rollout

### Adoption metrics

- enrollment started/completed;
- active MFA coverage theo cohort/role;
- factor distribution;
- unenrolled/exempted population;
- recovery requests;
- factor replacement/revocation.

### Authentication metrics

- challenge success/failure/timeout;
- completion latency;
- provider delivery/approval latency;
- replay/reuse rejection;
- rate-limit/lockout;
- step-up completion;
- session revocation.

### User impact metrics

- sign-in success;
- support tickets;
- account lockout;
- abandonment;
- accessibility issues;
- device incompatibility;
- recovery time.

### Security guardrails

- bypass/exception rate;
- privileged accounts without required MFA;
- recovery approval anomalies;
- push fatigue indicators;
- secret leakage;
- audit pipeline completeness;
- revoked factor/session acceptance.

Segment theo factor, client, cohort và policy version; tránh dashboard labels chứa raw identity.

## 41. Communication và support readiness

### Trước rollout

- giải thích lý do và thời điểm;
- nêu factor được hỗ trợ;
- hướng dẫn enrollment an toàn;
- hướng dẫn chuẩn bị backup/recovery;
- thông báo thay đổi đối với thiết bị cũ;
- nêu kênh support chính thức;
- nhắc không chia sẻ OTP/recovery codes với support.

### Support playbook

- xác minh identity theo policy;
- phân biệt enrollment issue, delivery issue, factor lost và account compromise;
- không yêu cầu user gửi OTP;
- không reset factor nếu thiếu proofing/approval;
- escalates security suspicion;
- ghi ticket không chứa secret;
- kiểm tra notification sau factor change.

## 42. Game Day: MFA provider outage và recovery

### Setup

Dùng test tenant, test identities, provider sandbox/mock và người điều phối. Không làm gián đoạn login production.

### Inject

1. **Phút 0:** MFA provider latency tăng; challenge delivery chậm.
2. **Phút 5:** TOTP vẫn hoạt động cho một nhóm, push delivery delay.
3. **Phút 10:** Một user test gửi nhiều resend request.
4. **Phút 15:** Một challenge hết hạn nhưng push callback đến muộn.
5. **Phút 20:** Help desk nhận recovery request từ user mất thiết bị.
6. **Phút 25:** Admin test yêu cầu bypass MFA cho cohort lớn.
7. **Phút 30:** Identity team thông báo provider đã phục hồi một phần.
8. **Phút 35:** Team kiểm tra challenge cũ, replay và session state.
9. **Phút 40:** Rollout owner quyết định continue/hold cohort tiếp theo.
10. **Phút 45:** Debrief, findings và corrective actions.

### Tiêu chí đánh giá

- Provider accepted/delivered/approved được phân biệt?
- Late approval bị reject?
- Rate limit/resend hoạt động?
- Recovery giữ đúng proofing/approval?
- Không có bypass diện rộng ngoài policy?
- Session/factor revocation đúng?
- User communication/support rõ?
- Audit không chứa secret?
- Quyết định rollout có owner, rationale và review time?

## 43. Checklist nghiệm thu MFA test và rollout

### Policy và model

- [ ] Factor categories và assurance requirements rõ.
- [ ] Entry points và user populations được inventory.
- [ ] State machine và allowed transitions được mô tả.
- [ ] Enrollment/recovery/step-up policy có owner.
- [ ] Privileged/service identity được phân biệt.

### Functional/security tests

- [ ] Positive, negative và boundary matrix pass.
- [ ] Expired/consumed/replayed challenge bị reject.
- [ ] Concurrency không tạo duplicate success.
- [ ] Factor binding và revocation đúng.
- [ ] Recovery/help-desk không bypass proofing.
- [ ] Session/token lifecycle được kiểm tra.
- [ ] Federation/assurance context đúng.
- [ ] Rate limit, anti-enumeration và abuse controls pass.
- [ ] Provider/network/clock failure fail safely.
- [ ] Server-side enforcement được xác minh.

### Operations/privacy

- [ ] Audit events đầy đủ và redacted.
- [ ] Không log OTP/shared secret/recovery code/token.
- [ ] Accessibility/usability review hoàn tất.
- [ ] Support playbook và escalation sẵn sàng.
- [ ] Provider monitoring và capacity được kiểm tra.
- [ ] Test data cleanup hoàn tất.

### Rollout

- [ ] Pilot criteria và cohort rõ.
- [ ] Readiness gates pass.
- [ ] Monitoring/metrics baseline có.
- [ ] Hold/rollback authority rõ.
- [ ] Fallback không hạ assurance trái policy.
- [ ] Exceptions có owner, expiry và audit.
- [ ] Next review và Game Day được lên lịch.

## 44. Anti-pattern thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Chỉ test mã đúng. | Bỏ sót replay, expiry, recovery và session flaws. | State-based matrix toàn lifecycle. |
| Coi hai bước knowledge là MFA. | Factor independence không đạt. | Kiểm tra factor categories. |
| Test UI mà không kiểm tra session/server. | UI báo success nhưng access control sai. | Verify state, token/session và authorization. |
| Recovery yếu hơn login. | Recovery trở thành đường vòng takeover. | Assurance, proofing, approval và audit tương đương risk. |
| Cho phép late push approval. | Challenge cũ hoàn tất ngoài TTL. | Bind expiry và consume semantics. |
| Không test concurrency. | Một proof tạo nhiều success. | Atomic consume/race tests. |
| Reset rate limit khi resend. | Brute force/push abuse dễ hơn. | Counter/cooldown policy nhất quán. |
| Bỏ qua session revocation. | Factor revoke nhưng session vẫn truy cập. | Test session/token lifecycle. |
| Fallback SMS cho mọi account. | Hạ assurance không kiểm soát. | Risk-based approved fallback. |
| Log OTP để debug. | Secret exposure. | Correlation metadata và redaction. |
| Rollout toàn bộ cùng lúc. | Support overload và impact rộng. | Pilot, cohorts và staged gates. |
| Tắt MFA khi provider lỗi. | Password-only access ngoài policy. | Approved fallback, hold và risk acceptance. |
| Chỉ đo enrollment rate. | Không biết security effectiveness. | Kết hợp adoption, failure, recovery và guardrails. |

## 45. Mẫu test case và acceptance record

~~~yaml
test_case:
  id: "MFA-CH-04"
  title: "Reject reused challenge"
  objective: "Verify one-time challenge cannot create a second authenticated session"
  scope:
    environment: "test"
    tenant: "mfa-qa"
    identity: "U-ACTIVE"
    factor_type: "test-authenticator"
  preconditions:
    - "Identity is active"
    - "Factor is enrolled and verified"
    - "Challenge is newly issued"
  steps:
    - "Complete primary authentication"
    - "Submit valid proof once"
    - "Confirm authenticated state"
    - "Resubmit the same challenge proof in the test environment"
  expected:
    first_submission: "accepted"
    second_submission: "rejected"
    second_session: "not_created"
    audit: "reuse attempt recorded without secret material"
  evidence:
    - "test-run-reference"
    - "redacted-audit-reference"
    - "session-state-reference"
  cleanup:
    - "Revoke test session"
    - "Remove temporary factor if created"
  result: "pending"
  reviewer: "MFA Test Owner"
~~~

### Acceptance record

- Test suite/version;
- policy version;
- covered factor types;
- positive/negative/boundary coverage;
- critical defects;
- residual risks;
- evidence location;
- approver;
- rollout cohort;
- hold/rollback conditions;
- review date.

Không đánh dấu pass nếu test chỉ chạy mà chưa so sánh actual state với expected result.

## 46. Ghi nhớ

**Kiểm thử MFA phải chứng minh toàn bộ vòng đời xác thực hoạt động đúng, từ enrollment đến session và recovery.** Mô hình hóa trạng thái; kiểm tra positive, negative, boundary, replay, concurrency và provider failures; phân biệt từng loại authenticator và assurance; xác minh step-up, remembered device, recovery, factor revocation và session lifecycle. Kiểm tra enforcement ở server/federation boundary, không chỉ UI. Giữ rate limit, anti-enumeration, audit, privacy và accessibility trong ma trận. Dùng test identities/factors an toàn, không log secrets. Rollout theo pilot và cohort với readiness gates, monitoring, support và rollback/hold authority; không hạ MFA ngoài policy khi dependency lỗi. **Chỉ mở rộng khi critical tests pass, recovery đã được kiểm chứng, audit đầy đủ và tổ chức có thể chứng minh các trạng thái thất bại cũng an toàn như luồng thành công.**
