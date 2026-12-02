# MFA enrollment

MFA enrollment là quy trình đăng ký và liên kết một hoặc nhiều yếu tố xác thực bổ sung với danh tính của người dùng hoặc workload. Đây là thời điểm hệ thống xác định yếu tố nào sẽ được tin cậy trong các lần đăng nhập tiếp theo, vì vậy quy trình đăng ký có ảnh hưởng trực tiếp đến độ an toàn của toàn bộ cơ chế MFA.

Trong quản lý identity attack surface, cần xem MFA enrollment như một tập hợp điểm vào và hành động nhạy cảm: bắt đầu đăng ký, xác minh yếu tố, kích hoạt, thêm yếu tố thứ hai, thay thiết bị, đổi số điện thoại, xóa yếu tố, cấp mã khôi phục và phục hồi quyền truy cập. Nếu một tác nhân có thể thêm yếu tố của họ vào tài khoản sau khi chỉ vượt qua một bước xác thực yếu, MFA có thể bị vô hiệu hóa về mặt thực tế dù hệ thống vẫn hiển thị tài khoản đã bật MFA.

Mục tiêu là bảo đảm yếu tố được liên kết đúng với chủ tài khoản, bảo vệ bí mật đăng ký, xác minh quyền sở hữu yếu tố, kiểm soát thay đổi và cung cấp quy trình phục hồi có độ tin cậy tương đương. Inventory cần mô tả các endpoint, luồng danh tính, loại yếu tố, điều kiện kích hoạt, quyền cần thiết, bên phụ thuộc và sự kiện giám sát.

## 1. MFA enrollment là gì?

Multi-Factor Authentication (MFA) yêu cầu người dùng chứng minh danh tính bằng ít nhất hai yếu tố thuộc các nhóm khác nhau, thường là thứ người dùng biết, thứ người dùng sở hữu hoặc đặc điểm sinh trắc học. MFA enrollment là quy trình thiết lập và gắn yếu tố xác thực vào một tài khoản hoặc danh tính.

Các hành động thường nằm trong vòng đời enrollment:

- Bắt đầu thiết lập MFA sau khi đăng nhập hoặc trong quy trình onboarding.
- Chọn loại yếu tố được tổ chức hỗ trợ.
- Tạo thông tin đăng ký, chẳng hạn TOTP secret, passkey challenge hoặc push registration request.
- Xác minh người dùng kiểm soát yếu tố bằng một proof hợp lệ.
- Liên kết credential với đúng account, tenant và authenticator.
- Kích hoạt yếu tố và cập nhật chính sách đăng nhập.
- Thêm, thay thế, đổi tên hoặc xóa yếu tố đã đăng ký.
- Tạo và sử dụng recovery code hoặc phương thức phục hồi.
- Thu hồi yếu tố khi thiết bị mất, nhân sự rời tổ chức hoặc có dấu hiệu bị xâm phạm.

Enrollment không kết thúc ở bước quét QR hoặc nhấn nút “Enable MFA”. Hệ thống cần xác minh yếu tố đã được thiết lập, lưu trạng thái an toàn, thông báo cho chủ tài khoản và quản lý các thay đổi tiếp theo. Một yếu tố chỉ nên được xem là active sau khi hoàn tất bằng chứng xác minh theo đúng loại authenticator.

## 2. Vì sao enrollment là một phần quan trọng của identity attack surface?

MFA thường được xem là một lớp bảo vệ đăng nhập, nhưng quy trình đăng ký và thay đổi yếu tố có thể trở thành đường đi vòng qua lớp bảo vệ đó. Nếu kẻ tấn công chiếm được phiên đăng nhập yếu hoặc lừa được bộ phận hỗ trợ, họ có thể thêm yếu tố do mình kiểm soát, xóa yếu tố của nạn nhân hoặc thay đổi phương thức khôi phục.

Các tình huống rủi ro thường gặp:

- **Enrollment không đủ xác minh:** chỉ cần mật khẩu hoặc một session cũ là có thể thêm authenticator mới.
- **Session bị chiếm:** kẻ tấn công dùng phiên đã đăng nhập để đăng ký thiết bị của họ.
- **MFA fatigue:** người dùng bị gửi nhiều push request và vô tình chấp thuận một yêu cầu không mong đợi.
- **Recovery yếu hơn MFA:** quy trình quên thiết bị cho phép khôi phục bằng thông tin dễ đoán hoặc xác minh danh tính không đáng tin cậy.
- **Thay đổi yếu tố không có cảnh báo:** chủ tài khoản không biết yếu tố mới hoặc số điện thoại đã được thêm.
- **Helpdesk bị lợi dụng:** quy trình hỗ trợ cho phép reset MFA mà không có bằng chứng danh tính đủ mạnh.
- **Enrollment race condition:** nhiều yêu cầu đăng ký đồng thời hoặc token setup có thể bị tái sử dụng, gắn nhầm account hay vượt qua trạng thái pending.
- **Secret bị lộ:** TOTP seed, QR code, recovery code hoặc registration token xuất hiện trong log, telemetry, screenshot hay ticket.

Rủi ro cần được đánh giá theo khả năng một tác nhân thay đổi tập hợp yếu tố được tin cậy, khả năng chiếm tài khoản sau thay đổi và phạm vi hệ thống mà tài khoản có thể truy cập.

## 3. Các loại yếu tố và đặc tính bảo mật

Mỗi phương thức có cách enrollment và rủi ro khác nhau. Inventory nên ghi loại authenticator, phương thức xác minh, khả năng chống phishing, cơ chế phục hồi và chính sách được áp dụng.

| Loại yếu tố | Cách đăng ký thường gặp | Đặc tính và rủi ro cần xem xét |
|---|---|---|
| TOTP authenticator app | Server tạo shared secret, người dùng thêm vào ứng dụng qua QR hoặc nhập mã; xác minh mã đầu tiên | Mã thay đổi theo thời gian; secret cần được bảo vệ; có thể bị phishing hoặc sao chép nếu seed bị lộ |
| Push notification | Ứng dụng thiết bị được đăng ký và liên kết với account; xác minh bằng challenge | Thuận tiện nhưng có nguy cơ push fatigue; cần context, number matching hoặc xác nhận rõ ràng |
| SMS OTP | Xác minh số điện thoại bằng mã gửi qua SMS | Dễ triển khai nhưng chịu rủi ro SIM swap, chuyển tiếp tin nhắn và chiếm quyền số điện thoại |
| Voice OTP | Gọi đến số điện thoại đã xác minh | Có rủi ro tương tự SMS và phụ thuộc mạng điện thoại; không phù hợp làm lựa chọn mạnh cho mọi tài khoản |
| FIDO2/WebAuthn security key | Server tạo challenge, authenticator tạo credential key pair và ký challenge | Có khả năng chống phishing nhờ ràng buộc origin/RP ID; cần quản lý nhiều khóa và quy trình mất thiết bị |
| Passkey | Tạo WebAuthn credential trên thiết bị hoặc hệ sinh thái đồng bộ | Có thể chống phishing; cần hiểu mô hình đồng bộ, thiết bị và khôi phục của nhà cung cấp |
| Smart card/certificate | Cấp hoặc liên kết certificate/credential phần cứng | Cần quản lý PKI, cấp phát, thu hồi, thiết bị và PIN |
| Recovery code | Tạo tập mã dùng một lần sau khi xác minh enrollment | Là phương thức phục hồi; ai sở hữu mã có thể khôi phục quyền nên phải bảo vệ như bí mật nhạy cảm |

Không phải mọi phương thức đều có mức bảo đảm tương đương. SMS và voice OTP có thể hữu ích như phương án chuyển tiếp hoặc dự phòng theo chính sách, nhưng không nên được xem là tương đương với phương thức chống phishing như WebAuthn/passkey. Việc cho phép fallback yếu có thể làm giảm mức bảo vệ của toàn bộ tài khoản.

## 4. Luồng enrollment tổng quát

Một luồng enrollment an toàn cần liên kết yêu cầu với danh tính đã xác minh, tạo credential ở trạng thái pending, kiểm tra bằng chứng sở hữu và chỉ sau đó mới kích hoạt.

```mermaid
flowchart TD
    A[Người dùng đã xác thực] --> B[Step-up hoặc re-authentication]
    B --> C[Chọn loại authenticator]
    C --> D[Tạo registration challenge/secret]
    D --> E[Người dùng thiết lập yếu tố]
    E --> F[Proof of possession]
    F --> G{Bằng chứng hợp lệ?}
    G -->|Không| H[Giữ pending hoặc hủy enrollment]
    G -->|Có| I[Liên kết credential với account]
    I --> J[Kích hoạt và ghi audit event]
    J --> K[Thông báo chủ tài khoản]
    K --> L[Cập nhật inventory và trạng thái MFA]
```

Các bước quan trọng:

1. Xác định đúng account, tenant và người đang yêu cầu thay đổi.
2. Yêu cầu xác thực lại hoặc step-up phù hợp với mức nhạy cảm của hành động.
3. Tạo challenge hoặc secret có entropy phù hợp, ràng buộc với account và có thời hạn ngắn.
4. Hiển thị hoặc chuyển thông tin enrollment qua kênh được bảo vệ.
5. Xác minh proof of possession theo giao thức của authenticator.
6. Chuyển credential từ pending sang active theo thao tác nguyên tử.
7. Ghi nhận loại yếu tố, credential identifier và metadata cần thiết, không ghi bí mật.
8. Gửi thông báo độc lập cho chủ tài khoản về thay đổi.

Nếu enrollment thất bại hoặc hết hạn, credential pending cần được hủy hoặc dọn theo chính sách. Không để một secret setup chưa xác minh tồn tại vô thời hạn hoặc có thể được kích hoạt sau khi session gốc đã hết hiệu lực.

## 5. Xác minh danh tính trước khi đăng ký yếu tố

Enrollment thay đổi cách tài khoản được xác thực trong tương lai, do đó cần bảo đảm người yêu cầu có quyền thực hiện thay đổi. Chỉ có một session hợp lệ chưa chắc đủ, đặc biệt khi session có thể đã tồn tại lâu hoặc được tạo từ một lần đăng nhập có mức xác thực thấp.

Các biện pháp có thể áp dụng:

- Yêu cầu nhập lại mật khẩu hoặc xác thực bằng yếu tố hiện có trước khi thêm yếu tố mới.
- Dùng step-up authentication cho tài khoản đặc quyền hoặc hành động có tác động lớn.
- Kiểm tra thời điểm xác thực gần nhất và mức bảo đảm của phiên hiện tại.
- Ràng buộc enrollment transaction với account, session, tenant, loại authenticator và challenge cụ thể.
- Xác minh thiết bị hoặc kênh nhận thông báo theo policy của tổ chức.
- Áp dụng thời gian chờ hoặc xác minh bổ sung cho thay đổi có rủi ro cao, chẳng hạn thêm số điện thoại khôi phục hoặc xóa yếu tố cuối cùng.
- Yêu cầu quy trình proofing riêng khi người dùng mất toàn bộ yếu tố hiện có.

Không nên dựa vào thông tin cá nhân dễ tìm như ngày sinh, địa chỉ hoặc câu hỏi bảo mật làm bằng chứng duy nhất để reset MFA. Những thông tin này thường có thể bị biết, đoán hoặc thu thập qua nguồn khác.

### Enrollment trong onboarding

Với tài khoản mới, tổ chức cần xác minh danh tính trước hoặc trong quá trình cấp tài khoản theo mức bảo đảm phù hợp. Việc gửi lời mời đến email công ty không tự động chứng minh người đang mở lời mời là đúng nhân viên nếu mailbox hoặc invitation token bị chiếm.

Invitation token cần có entropy cao, thời hạn giới hạn, chỉ sử dụng một lần và được ràng buộc với account cùng mục đích. Nếu onboarding yêu cầu thiết lập MFA trước khi cấp quyền truy cập hệ thống nhạy cảm, cần kiểm tra rằng không có route hoặc API khác cho phép bỏ qua trạng thái enrollment bắt buộc.

## 6. TOTP enrollment và bảo vệ shared secret

TOTP tạo mã dùng một lần từ shared secret và thời gian hiện tại. Trong quá trình enrollment, server tạo secret cho một account, cung cấp thông tin provisioning cho authenticator app và yêu cầu người dùng nhập mã để chứng minh đã thiết lập đúng.

Luồng cơ bản:

1. Người dùng hoàn tất re-authentication.
2. Server tạo secret ngẫu nhiên và bản ghi pending gắn với account.
3. Server hiển thị QR/provisioning URI qua phiên được bảo vệ.
4. Người dùng quét QR bằng authenticator app.
5. Người dùng nhập mã hiện tại do app tạo.
6. Server xác minh mã trong cửa sổ thời gian được cấu hình.
7. Nếu hợp lệ, server kích hoạt TOTP factor và thông báo cho người dùng.

Shared secret là bí mật lâu dài. Nếu secret bị lộ, tác nhân có thể tạo mã hợp lệ trong thời gian secret còn hiệu lực. Vì vậy:

- Tạo secret bằng nguồn ngẫu nhiên mật mã an toàn.
- Không ghi secret hoặc provisioning URI vào application log, analytics, crash report hay support ticket.
- Chỉ hiển thị secret trong luồng enrollment được xác thực và hạn chế thời gian.
- Bảo vệ secret khi lưu trữ, chẳng hạn mã hóa bằng khóa được quản lý an toàn hoặc cơ chế bảo vệ tương đương.
- Xóa secret pending khi enrollment thất bại hoặc hết hạn.
- Giới hạn số lần thử mã và xử lý replay theo chính sách.
- Không dùng cùng một TOTP secret cho nhiều tài khoản hoặc nhiều người dùng.

QR code chứa thông tin provisioning tương đương secret. Screenshot, clipboard, browser extension hoặc công cụ hỗ trợ có thể làm lộ nó; giao diện cần nhắc người dùng không chia sẻ QR và không gửi qua kênh hỗ trợ.

## 7. Push enrollment và chống MFA fatigue

Push enrollment liên kết một thiết bị hoặc ứng dụng xác thực với tài khoản. Tùy sản phẩm, thiết bị có thể tạo key pair hoặc registration token để server gửi challenge đến đúng thiết bị.

Kiểm soát cần xem xét:

- Yêu cầu re-authentication trước khi liên kết thiết bị mới.
- Xác minh registration response bằng credential của thiết bị, không chỉ dựa vào một mã hiển thị.
- Gắn thiết bị với account, tenant và định danh ứng dụng cụ thể.
- Ghi metadata thiết bị cần thiết như tên do người dùng đặt, thời điểm đăng ký và trạng thái; hạn chế thu thập thông tin riêng tư không cần thiết.
- Thông báo cho chủ tài khoản khi thiết bị mới được liên kết.
- Cho phép xem và thu hồi thiết bị đã đăng ký.
- Giới hạn số thiết bị và số yêu cầu push theo policy.

MFA fatigue xảy ra khi người dùng nhận nhiều yêu cầu push và có thể chấp thuận chỉ để loại bỏ thông báo. Để giảm nguy cơ:

- Dùng number matching hoặc challenge hiển thị ngữ cảnh đăng nhập nếu nền tảng hỗ trợ.
- Hiển thị thông tin đủ để người dùng nhận ra yêu cầu không mong đợi, chẳng hạn ứng dụng hoặc vị trí ở mức phù hợp.
- Rate limit push request và phát hiện chuỗi từ chối hoặc hết hạn bất thường.
- Không gửi push lặp vô hạn khi người dùng không phản hồi.
- Hướng dẫn người dùng từ chối yêu cầu không do họ khởi tạo và báo cáo sự cố.

Push approval không nên là một nút “Allow” không có ngữ cảnh cho mọi lần đăng nhập. Với tài khoản rủi ro cao, cân nhắc phương thức chống phishing và yêu cầu xác minh bổ sung.

## 8. WebAuthn, FIDO2 và passkey enrollment

WebAuthn cho phép website đăng ký public-key credential với authenticator. Trong enrollment, server tạo challenge và các tham số như RP ID, user handle và yêu cầu authenticator; client chuyển yêu cầu đến authenticator; authenticator tạo credential key pair và trả về attestation/credential response; server xác minh rồi lưu public key cùng metadata cần thiết.

Điểm cần kiểm tra:

- Challenge được tạo ngẫu nhiên, dùng một lần, có thời hạn và gắn với đúng session/account.
- RP ID và origin được cấu hình chính xác theo domain của ứng dụng.
- Server xác minh origin, RP ID hash, challenge, cờ user presence/user verification và chữ ký theo quy tắc WebAuthn.
- Credential ID được liên kết với đúng user và không bị gắn nhầm giữa tenant.
- Private key không được gửi hoặc lưu trên server; server lưu public key và metadata credential.
- Chính sách user verification và authenticator attachment phù hợp với yêu cầu bảo đảm.
- Attestation được yêu cầu khi có lý do quản trị thiết bị rõ ràng; không thu thập attestation vượt nhu cầu.
- Người dùng có thể đăng ký nhiều passkey hoặc security key theo chính sách để giảm nguy cơ mất thiết bị đơn lẻ.

Passkey có thể được đồng bộ giữa các thiết bị tùy hệ sinh thái. Tổ chức cần hiểu mô hình đồng bộ và khôi phục của nhà cung cấp, cũng như chính sách thiết bị được quản lý. Passkey có khả năng chống phishing nhờ ràng buộc origin/RP ID, nhưng việc bảo vệ account recovery và thiết bị vẫn rất quan trọng.

## 9. Enrollment API và các điểm vào nhạy cảm

Quy trình enrollment thường được triển khai qua nhiều API hoặc endpoint. Mỗi điểm vào cần có owner, phương thức xác thực, quyền, giới hạn và trạng thái vòng đời.

| Nhóm endpoint | Ví dụ hành động | Kiểm soát cần xác minh |
|---|---|---|
| Enrollment initiation | Bắt đầu đăng ký TOTP/passkey/push | Re-authentication, CSRF, rate limit, transaction binding |
| Challenge/secret retrieval | Lấy QR, TOTP provisioning URI hoặc WebAuthn options | Session/account binding, TTL, không cache, không log secret |
| Enrollment verification | Xác minh OTP, assertion hoặc device response | Challenge one-time, retry limit, protocol validation |
| Factor activation | Chuyển yếu tố pending thành active | Atomic state transition, authorization, audit |
| Factor listing | Liệt kê yếu tố đã đăng ký | Chỉ chủ tài khoản hoặc admin được ủy quyền; không lộ secret |
| Factor rename | Đổi tên thiết bị/yếu tố | Re-auth phù hợp, audit và không thay đổi credential identity |
| Factor removal | Xóa hoặc revoke yếu tố | Step-up, không để mất yếu tố cuối cùng ngoài quy trình recovery |
| Recovery code generation | Tạo bộ mã phục hồi mới | Step-up, invalidation bộ mã cũ, hiển thị một lần |
| Phone/email change | Thay kênh nhận OTP hoặc recovery | Xác minh kênh mới và bảo vệ thay đổi danh tính |
| Helpdesk reset | Nhân viên hỗ trợ reset MFA | Proofing, phân tách nhiệm vụ, phê duyệt và audit |

Một API `POST /mfa/enroll/verify` có thể là điểm vào quan trọng hơn trang cài đặt MFA vì nó quyết định credential nào được kích hoạt. Cần kiểm tra cả API backend và giao diện người dùng; ẩn nút trên UI không thay thế authorization ở server.

## 10. Thiết kế inventory cho MFA enrollment

Inventory nên mô tả từng luồng và điểm vào, không lưu giá trị bí mật của authenticator.

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | Enrollment flow ID, endpoint ID, application ID | Liên kết với ứng dụng và API |
| Loại yếu tố | TOTP, push, SMS, WebAuthn, passkey, smart card | Xác định phương thức được hỗ trợ |
| Khởi tạo | Initiation endpoint, session requirement, step-up rule | Xác định ai có thể bắt đầu |
| Xác minh | Challenge type, proof method, retry/TTL policy | Xác định yếu tố được chứng minh ra sao |
| Binding | Account, tenant, device/credential ID | Xác định credential được liên kết với ai |
| Kích hoạt | Pending/active/revoked state, activation condition | Theo dõi trạng thái vòng đời |
| Recovery | Recovery code, helpdesk, alternate factor, proofing | Đánh giá đường phục hồi |
| Change controls | Add/remove/replace, re-auth, notification, cooling-off | Bảo vệ thay đổi yếu tố |
| Exposure | Internet, internal, admin, partner | Xác định khả năng tiếp cận |
| Ownership | IAM owner, application owner, support owner | Giao trách nhiệm |
| Monitoring | Event type, alert, audit destination | Theo dõi bất thường |
| Evidence | Source, observed_at, review date, policy reference | Truy vết và đánh giá độ mới |

Ví dụ bản ghi luồng enrollment:

```yaml
enrollment_flow_id: workforce-webauthn-enrollment
application: workforce-identity-portal
factor_type: webauthn_passkey
endpoints:
  initiate: /api/v1/mfa/webauthn/options
  verify: /api/v1/mfa/webauthn/verify
  remove: /api/v1/mfa/factors/{credentialId}
exposure: internet
preconditions:
  authenticated_session: required
  recent_reauthentication: required
challenge_policy:
  single_use: true
  ttl_seconds: 300
binding:
  account_and_tenant: enforced
  credential_state: pending_then_active
change_controls:
  notify_account_owner: true
  audit_event: required
recovery:
  helpdesk_proofing: approved_process
owner: identity-platform
lifecycle_status: active
```

Các giá trị chỉ minh họa. Inventory không được chứa TOTP secret, private key, raw recovery code, session cookie, access token hoặc QR provisioning URI. Chỉ lưu metadata và tham chiếu đến hệ thống quản lý credential nếu cần.

## 11. Recovery code và phương thức phục hồi

Recovery code cho phép người dùng lấy lại quyền truy cập khi mất authenticator hoặc không thể sử dụng yếu tố chính. Đây là một phần của attack surface vì ai sở hữu mã hợp lệ có thể vượt qua bước MFA theo chính sách phục hồi.

Thiết kế cần xem xét:

- Tạo mã bằng bộ sinh ngẫu nhiên mật mã an toàn với entropy phù hợp.
- Mỗi mã chỉ dùng một lần và được vô hiệu hóa sau khi sử dụng.
- Lưu verifier/hash an toàn thay vì lưu raw code có thể đọc lại.
- Chỉ hiển thị bộ mã khi tạo; yêu cầu người dùng lưu trữ an toàn.
- Khi tạo bộ mã mới, vô hiệu hóa bộ cũ theo một giao dịch nhất quán.
- Yêu cầu xác thực mạnh trước khi tạo hoặc xoay bộ mã.
- Thông báo cho chủ tài khoản khi recovery code được tạo hoặc sử dụng.
- Rate limit các lần thử và cảnh báo khi có nhiều lần thất bại.

Quy trình recovery không nên cho phép tạo yếu tố mới chỉ bằng email hoặc SMS nếu những kênh đó có mức bảo đảm thấp hơn yếu tố đang bảo vệ tài khoản. Nếu cần xác minh thủ công, phải có quy trình proofing riêng, người phê duyệt, bằng chứng, audit và kiểm soát chống social engineering.

## 12. Thay đổi, thay thế và xóa yếu tố

Thêm hoặc xóa yếu tố có thể thay đổi trực tiếp khả năng chiếm tài khoản. Những thao tác này cần được xem là hành động nhạy cảm và bảo vệ tương xứng.

Các nguyên tắc:

- Yêu cầu step-up hoặc re-authentication trước khi thêm, thay thế hoặc xóa yếu tố.
- Thông báo qua kênh đã đăng ký trước đó khi có yếu tố mới hoặc thay đổi recovery channel.
- Không cho phép xóa yếu tố cuối cùng nếu tài khoản vẫn bắt buộc MFA, trừ quy trình phục hồi đã được phê duyệt.
- Khi thay thế thiết bị, xác minh yếu tố hiện có hoặc dùng recovery proofing có độ tin cậy phù hợp.
- Có thể áp dụng cooling-off hoặc xác minh bổ sung cho tài khoản đặc quyền và thay đổi rủi ro cao.
- Thu hồi credential bị mất hoặc bị nghi ngờ xâm phạm và cập nhật trạng thái ngay.
- Xem xét revoke session/refresh token hoặc yêu cầu đăng nhập lại sau thay đổi nhạy cảm.
- Ghi audit event cho cả yêu cầu thành công và thất bại.

Việc xóa một yếu tố không nên âm thầm làm giảm policy MFA của tài khoản. Nếu người dùng xóa passkey cuối cùng, hệ thống cần yêu cầu phương thức thay thế hoặc chuyển sang quy trình recovery đã được kiểm soát.

## 13. Helpdesk và quy trình reset MFA

Helpdesk thường có quyền hỗ trợ người dùng mất thiết bị hoặc không thể đăng nhập. Nếu quy trình reset yếu hơn enrollment ban đầu, bộ phận hỗ trợ có thể trở thành đường vòng để chiếm tài khoản.

Kiểm soát nên bao gồm:

- Quy trình xác minh danh tính dựa trên bằng chứng đã được tổ chức phê duyệt, không chỉ dựa vào thông tin công khai hoặc câu hỏi dễ đoán.
- Phân biệt yêu cầu của người dùng với yêu cầu do quản lý hoặc bộ phận khác gửi.
- Xác nhận qua kênh liên lạc đã có trong hồ sơ trước sự kiện khi phù hợp.
- Phân tách người tiếp nhận và người phê duyệt với tài khoản đặc quyền hoặc tài khoản có giá trị cao.
- Ghi nhận ticket, lý do, bằng chứng proofing, người thực hiện, người phê duyệt và thời điểm.
- Cấp quyền reset có thời hạn, scope hẹp và chỉ dùng cho một account cụ thể.
- Thông báo trực tiếp cho chủ tài khoản sau khi reset hoặc enrollment mới.
- Theo dõi yêu cầu lặp lại, yêu cầu ngoài giờ và pattern nhắm vào nhiều tài khoản.

Không yêu cầu người dùng gửi mật khẩu, OTP, recovery code hoặc QR secret cho nhân viên hỗ trợ. Nhân viên hỗ trợ không cần biết mã bí mật để xác minh danh tính hoặc hướng dẫn thiết lập.

## 14. Trust boundary trong MFA enrollment

Enrollment đi qua nhiều ranh giới tin cậy: người dùng và browser, browser và identity service, identity service và authenticator, ứng dụng và nhà cung cấp push/SMS, helpdesk và hệ thống quản trị. Mỗi ranh giới có dữ liệu hoặc bằng chứng khác nhau.

```mermaid
flowchart LR
    U[Người dùng / Browser] -->|Session và re-auth| I[Identity Service]
    I -->|Challenge / provisioning| A[Authenticator]
    A -->|Proof of possession| I
    I -->|Credential metadata| S[(Credential Store)]
    I -->|Audit event| L[Security Logging]
    I -->|Enrollment notification| N[Notification Service]
    H[Helpdesk] -->|Approved recovery request| R[Recovery Workflow]
    R --> I
```

Tại mỗi ranh giới, hãy trả lời:

- Danh tính của bên gửi được xác minh bằng gì?
- Challenge hoặc secret có bị lộ qua URL, log, clipboard, analytics hay support ticket không?
- Dữ liệu có được mã hóa khi truyền và khi lưu không?
- Credential có được ràng buộc với đúng account, tenant và transaction không?
- Bên trung gian có thể thay đổi, phát lại hoặc chuyển hướng proof không?
- Ai có quyền tạo, kích hoạt, thu hồi hoặc reset credential?
- Sự kiện có được ghi lại và thông báo cho chủ tài khoản không?

Nếu dùng nhà cung cấp SMS hoặc push, cần hiểu trách nhiệm của nhà cung cấp, dữ liệu được chia sẻ, API credential, callback và cách xác minh phản hồi. Việc nhận phản hồi “sent” từ nhà cung cấp không chứng minh người dùng đã nhận hoặc kiểm soát thiết bị.

## 15. Các đường tấn công thường gặp

Một attack path thường kết hợp session, quy trình enrollment, recovery và quyền tài khoản.

```mermaid
flowchart TD
    A[Chiếm session hoặc mật khẩu] --> B[Truy cập trang quản lý MFA]
    B --> C[Enrollment thiếu step-up]
    C --> D[Thêm authenticator của attacker]
    D --> E[Đăng nhập lại bằng yếu tố mới]
    E --> F[Truy cập dữ liệu hoặc chức năng được cấp quyền]
```

Đây là chuỗi giả định để phân tích; từng bước phải được xác minh trong môi trường cụ thể. Các tình huống khác:

- **SIM swap/recovery channel takeover:** số điện thoại bị chiếm, sau đó được dùng để nhận OTP hoặc reset yếu tố.
- **Helpdesk social engineering:** kẻ tấn công giả danh nhân viên và thuyết phục hỗ trợ reset MFA.
- **TOTP seed exposure:** QR code hoặc provisioning URI bị lưu trong log hay screenshot dùng chung.
- **Push fatigue:** người dùng chấp thuận một yêu cầu push không do họ khởi tạo.
- **Recovery code theft:** mã khôi phục bị lưu trong email, file cloud hoặc ticket có quyền truy cập rộng.
- **Pending enrollment reuse:** challenge hết hạn hoặc đã dùng vẫn có thể kích hoạt credential.
- **Concurrent enrollment:** nhiều transaction thay đổi trạng thái cùng lúc khiến credential không đúng account được kích hoạt hoặc trạng thái MFA không nhất quán.
- **Factor downgrade:** kẻ tấn công thêm phương thức yếu hơn hoặc xóa phương thức mạnh nhất để sử dụng fallback.

Khi phân tích, ghi rõ điểm bắt đầu, điều kiện tiên quyết, quyền cần có, bước đã xác minh, tác động và kiểm soát có thể cắt đường dẫn. Không suy ra toàn bộ attack path chỉ từ một log enrollment bất thường.

## 16. Bảo vệ transaction và trạng thái enrollment

Enrollment là một chuỗi nhiều bước, do đó cần quản lý trạng thái rõ ràng và chống tái sử dụng challenge.

Một mô hình trạng thái có thể gồm:

| Trạng thái | Ý nghĩa | Chuyển trạng thái hợp lệ |
|---|---|---|
| Not enrolled | Chưa có yếu tố tương ứng | Bắt đầu enrollment sau khi xác minh quyền |
| Pending | Challenge/secret đã tạo nhưng chưa xác minh | Verify thành công hoặc expire/cancel |
| Active | Credential đã được xác minh và liên kết | Revoke, replace hoặc remove theo policy |
| Suspended | Tạm ngừng do rủi ro hoặc yêu cầu quản trị | Reactivate sau khi xác minh hoặc revoke |
| Revoked | Credential không còn được chấp nhận | Enrollment mới với transaction mới |
| Expired | Challenge hoặc credential tạm thời hết hạn | Khởi tạo transaction mới |

Các yêu cầu kỹ thuật:

- Challenge có entropy cao, TTL ngắn, dùng một lần và ràng buộc với account/session.
- Kiểm tra state transition phía server; không tin trạng thái do client gửi.
- Thực hiện kích hoạt theo thao tác nguyên tử để không có trạng thái một phần.
- Dùng idempotency hoặc transaction identifier để xử lý retry an toàn.
- Không cho phép verify một challenge đã bị consume, revoke hoặc expire.
- Giới hạn số transaction pending trên mỗi account và dọn transaction cũ.
- Xử lý đồng thời để hai yêu cầu không thể ghi đè hoặc kích hoạt credential ngoài ý muốn.
- Kiểm tra CSRF cho thao tác thay đổi trạng thái được gửi từ browser session.

## 17. Logging, audit và phát hiện bất thường

MFA enrollment cần audit rõ ràng vì thay đổi yếu tố là sự kiện bảo mật có ý nghĩa cao. Log nên ghi metadata cần thiết, không lưu bí mật.

Các sự kiện nên theo dõi:

- Enrollment started, verification failed/succeeded, factor activated.
- Factor added, renamed, replaced, suspended, removed hoặc revoked.
- Recovery code generated, rotated hoặc used.
- Phone/email recovery channel changed.
- Helpdesk reset requested, approved, denied và completed.
- Re-authentication/step-up failed hoặc bị bỏ qua.
- Challenge expired, reused hoặc có nhiều lần verify thất bại.
- Thay đổi policy MFA hoặc fallback method.
- Đăng nhập đầu tiên sau khi thêm yếu tố mới.

Metadata hữu ích gồm account ID, tenant, factor type, credential reference, session ID không nhạy cảm, source context ở mức phù hợp, device metadata tối thiểu, timestamp, result, reason code, approver và correlation ID.

Không ghi raw TOTP secret, QR payload, OTP, recovery code, private key, session cookie, access token hoặc toàn bộ assertion. Log cần được giới hạn quyền truy cập, bảo vệ khỏi sửa đổi trái phép và lưu theo chính sách.

Các tín hiệu cần xem xét:

- Thêm yếu tố ngay sau đăng nhập từ thiết bị hoặc vị trí mới.
- Nhiều lần enrollment hoặc recovery thất bại trong thời gian ngắn.
- Xóa yếu tố mạnh ngay sau khi thêm yếu tố yếu hơn.
- Nhiều tài khoản được reset bởi cùng một helpdesk operator hoặc cùng nguồn bất thường.
- Thay đổi số điện thoại/email recovery rồi lập tức reset MFA.
- Enrollment challenge được sử dụng lại hoặc xác minh sau thời hạn.
- Push request tăng đột biến hoặc người dùng liên tục từ chối.
- Tài khoản đặc quyền thêm yếu tố mà không có step-up hoặc approval theo policy.

Một tín hiệu đơn lẻ không nhất thiết là xâm nhập. Kết hợp với login risk, device posture, helpdesk event và hoạt động sau enrollment để xác định mức độ ưu tiên.

## 18. Kiểm thử MFA enrollment có phạm vi

Kiểm thử nên dùng tài khoản, thiết bị và dữ liệu giả lập được phê duyệt. Mục tiêu là xác minh quy trình enrollment và thay đổi yếu tố không thể bị bỏ qua hoặc sử dụng lại ngoài ý muốn.

Kế hoạch kiểm thử cần ghi:

- Ứng dụng, tenant, environment và endpoint trong phạm vi.
- Loại yếu tố được kiểm tra: TOTP, push, WebAuthn, SMS hoặc recovery.
- Tài khoản thử nghiệm, role và trạng thái MFA ban đầu.
- Các thao tác được phép: initiate, verify, activate, remove, revoke và recovery.
- Số lần thử, rate limit, TTL và giới hạn kết nối.
- Dữ liệu/secret thử nghiệm và nơi lưu bằng chứng.
- Hành động bị loại trừ như reset tài khoản thật, gửi SMS đến số cá nhân hoặc thay đổi policy production.
- Người liên hệ, điều kiện dừng và cách khôi phục trạng thái thử nghiệm.

Các trường hợp kiểm tra có thể gồm:

1. Enrollment không có session hợp lệ bị từ chối.
2. Session cũ hoặc thiếu step-up không thể thêm yếu tố theo policy.
3. Challenge sai, hết hạn hoặc đã dùng không thể kích hoạt credential.
4. Credential pending không được dùng để đăng nhập trước khi xác minh.
5. Credential được liên kết đúng account và tenant.
6. Một user không thể xóa yếu tố của account khác bằng cách thay ID trong request.
7. Xóa yếu tố cuối cùng yêu cầu phương thức thay thế hoặc recovery flow.
8. Recovery code chỉ dùng một lần và bộ mã cũ bị vô hiệu hóa sau khi xoay.
9. Thay đổi yếu tố tạo audit event và thông báo theo policy.
10. Revoke session hoặc credential làm mất hiệu lực kết nối liên quan theo thiết kế.
11. Các yêu cầu đồng thời không tạo trạng thái MFA sai hoặc kích hoạt credential ngoài transaction.
12. Secret không xuất hiện trong log, analytics, error message hoặc ticket.

Không kiểm tra bằng cách chiếm tài khoản thật, yêu cầu helpdesk reset ngoài quy trình hoặc gửi push/SMS không được phê duyệt. Nếu phát hiện khả năng enrollment trái phép, dừng ở mức bằng chứng tối thiểu cần thiết và báo owner.

## 19. Quản lý vòng đời và thay đổi MFA

MFA enrollment là một phần của vòng đời danh tính từ onboarding đến offboarding.

| Giai đoạn | Việc cần thực hiện | Inventory cần cập nhật |
|---|---|---|
| Onboarding | Xác minh danh tính, yêu cầu yếu tố phù hợp và hoàn tất enrollment | Factor type, trạng thái, policy và owner |
| Vận hành | Rà soát yếu tố, thiết bị, recovery method và hoạt động bất thường | Last review, device/credential reference, trạng thái |
| Thay thiết bị | Xác minh người dùng, đăng ký yếu tố mới và thu hồi thiết bị cũ | Quan hệ credential cũ/mới và audit |
| Mất thiết bị | Dùng recovery proofing, revoke credential mất và đăng ký lại | Incident/recovery reference, trạng thái yếu tố |
| Thay đổi vai trò | Cập nhật yêu cầu MFA theo mức quyền mới | Policy áp dụng và step-up requirement |
| Tạm khóa | Thu hồi session hoặc yếu tố theo chính sách | Suspended/revoked state và lý do |
| Offboarding | Thu hồi yếu tố, session, recovery method và quyền liên quan | Revoked/retired cùng thời điểm |

Khi người dùng chuyển sang vai trò đặc quyền, policy có thể yêu cầu phương thức mạnh hơn hoặc nhiều yếu tố dự phòng. Khi nhân sự rời tổ chức, việc vô hiệu hóa tài khoản cần bao gồm credential, session, thiết bị tin cậy, recovery channel và tích hợp liên quan.

## 20. Ưu tiên rủi ro trong MFA enrollment

Ưu tiên xử lý theo khả năng thay đổi tập hợp yếu tố, mức bảo đảm của xác minh, giá trị tài khoản và tác động sau khi chiếm quyền.

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Account value | Tài khoản có quyền quản trị, truy cập dữ liệu nhạy cảm hoặc điều khiển hạ tầng không? |
| Enrollment proof | Người yêu cầu có phải chứng minh bằng yếu tố hiện có hoặc step-up không? |
| Factor strength | Phương thức được thêm có chống phishing và phù hợp policy không? |
| Recovery assurance | Recovery có yếu hơn đáng kể so với MFA đang bật không? |
| Transaction binding | Challenge có gắn với account/session và dùng một lần không? |
| Change notification | Chủ tài khoản có được thông báo độc lập không? |
| Privilege and scope | Yếu tố mới có thể dùng cho nhiều ứng dụng hoặc tenant không? |
| Monitoring | Có audit, alert và người xử lý không? |
| Abuse resistance | Có rate limit, lockout an toàn và chống social engineering không? |

Các trường hợp thường cần ưu tiên cao:

- Có thể thêm yếu tố mới chỉ bằng mật khẩu hoặc session cũ.
- Có thể xóa yếu tố mạnh mà không xác minh lại.
- Recovery hoặc helpdesk reset không có proofing và audit đáng tin cậy.
- TOTP secret hoặc recovery code bị ghi vào log hoặc hiển thị ngoài phiên an toàn.
- Tài khoản đặc quyền có thể dùng SMS hoặc fallback yếu để bỏ qua policy mạnh hơn.
- Challenge có thể được tái sử dụng hoặc gắn nhầm account.
- Không có cảnh báo khi yếu tố hoặc recovery channel thay đổi.

## 21. Ví dụ thực hành: phát hiện enrollment yếu cho tài khoản nhân viên

Một tổ chức yêu cầu nhân viên bật MFA sau khi đăng nhập portal. Trong quá trình rà soát, nhóm phát hiện endpoint thêm TOTP chỉ kiểm tra session cookie; không yêu cầu xác thực lại và không thông báo cho người dùng sau khi kích hoạt. Session có thể tồn tại nhiều giờ trên thiết bị dùng chung.

Nhóm phân tích:

| Quan sát | Rủi ro | Hướng xử lý |
|---|---|---|
| Enrollment chỉ dựa vào session hiện tại | Session bị chiếm có thể được dùng để thêm yếu tố attacker kiểm soát | Yêu cầu re-auth/step-up phù hợp trước enrollment |
| TOTP secret hiển thị trong trang setup | Screenshot hoặc log phía client có thể làm lộ seed | Giới hạn hiển thị, không log provisioning URI và dọn pending secret |
| Không có thông báo sau khi thêm yếu tố | Chủ tài khoản khó phát hiện thay đổi trái phép | Gửi notification độc lập và audit event |
| Không giới hạn số lần verify | Có thể thử mã nhiều lần | Rate limit, retry cap và cảnh báo |
| Recovery chỉ cần email | Kênh email bị chiếm có thể trở thành đường vòng MFA | Thiết kế proofing recovery có bảo đảm phù hợp |

Nhóm tạo tài khoản thử nghiệm, xác minh session không có step-up bị từ chối, challenge hết hạn không kích hoạt được, secret không xuất hiện trong log và notification được gửi sau khi enrollment hoàn tất. Sau khi khắc phục, nhóm cập nhật inventory endpoint, factor policy, owner và quy trình helpdesk.

## 22. Sai lầm thường gặp

- **Coi bật MFA là hoàn tất:** không kiểm tra cách yếu tố được đăng ký, thay thế và phục hồi.
- **Chỉ yêu cầu mật khẩu khi thêm yếu tố:** bỏ qua session bị chiếm hoặc xác thực cũ.
- **Kích hoạt trước khi xác minh:** credential pending có thể được dùng ngoài ý muốn.
- **Dùng recovery yếu hơn đăng nhập:** tạo đường vòng qua chính sách MFA.
- **Coi SMS tương đương phương thức chống phishing:** bỏ qua rủi ro chiếm số điện thoại và fallback downgrade.
- **Tin push approval không có ngữ cảnh:** làm tăng nguy cơ MFA fatigue.
- **Lưu TOTP seed hoặc recovery code trong log:** biến telemetry thành nguồn bí mật.
- **Không ràng buộc challenge với account/session:** có thể gây replay hoặc binding sai.
- **Cho phép xóa yếu tố cuối cùng không có recovery flow:** tài khoản mất lớp bảo vệ bắt buộc.
- **Không thông báo thay đổi:** chủ tài khoản không nhận ra enrollment trái phép.
- **Helpdesk reset không có proofing:** tạo điểm yếu qua social engineering.
- **Không thu hồi session và credential cũ:** thiết bị mất hoặc tài khoản bị chiếm vẫn giữ quyền.

## 23. Checklist quản lý MFA enrollment

- [ ] Mọi loại yếu tố và endpoint enrollment đã được kiểm kê.
- [ ] Chủ tài khoản được xác minh trước khi bắt đầu enrollment.
- [ ] Hành động nhạy cảm yêu cầu re-authentication hoặc step-up phù hợp.
- [ ] Challenge/secret có entropy, TTL, binding và trạng thái one-time phù hợp.
- [ ] Credential chỉ active sau khi proof of possession hợp lệ.
- [ ] TOTP secret, QR, token và recovery code không xuất hiện trong log hoặc ticket.
- [ ] WebAuthn/passkey được xác minh đúng challenge, origin, RP ID và credential binding.
- [ ] Push enrollment có kiểm soát thiết bị và biện pháp giảm MFA fatigue.
- [ ] Origin, session, CSRF và authorization được kiểm tra trên API enrollment.
- [ ] Add/remove/replace factor có step-up, audit và notification.
- [ ] Recovery code dùng một lần, được lưu an toàn và có quy trình rotate.
- [ ] Helpdesk reset có proofing, approval, phân tách nhiệm vụ và audit.
- [ ] Challenge replay, concurrent enrollment và trạng thái pending được kiểm soát.
- [ ] Session/credential bị revoke khi mất thiết bị, offboarding hoặc có sự cố.
- [ ] Có cảnh báo cho enrollment, factor removal, recovery và thay đổi bất thường.
- [ ] Kiểm thử sử dụng tài khoản/thiết bị thử nghiệm, phạm vi và điều kiện dừng rõ ràng.
- [ ] Inventory, policy và tài liệu được cập nhật khi quy trình enrollment thay đổi.

MFA enrollment là điểm gốc của niềm tin dành cho authenticator. Khi danh tính được xác minh, challenge được ràng buộc, credential chỉ kích hoạt sau proof hợp lệ, recovery được bảo vệ và mọi thay đổi được giám sát, tổ chức có thể giảm nguy cơ kẻ tấn công tự thêm yếu tố, hạ cấp MFA hoặc chiếm tài khoản qua quy trình hỗ trợ.
