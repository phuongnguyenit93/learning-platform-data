# Bảo vệ tài khoản quản trị và thông tin xác thực kênh gửi

Hệ thống cảnh báo thường có quyền truy cập vào nhiều thành phần nhạy cảm: Prometheus, Alertmanager, paging platform, email gateway, chat workspace, webhook receiver và danh bạ người trực. Một tài khoản quản trị bị chiếm quyền có thể thay đổi route, tắt alert, tạo silence, đọc nội dung incident hoặc thay credential của receiver. Một token gửi notification bị lộ có thể bị dùng để gửi tin giả, spam kênh vận hành hoặc truy cập dịch vụ ngoài dự kiến.

Bảo vệ hệ thống cảnh báo vì vậy cần hai lớp kiểm soát: quản trị danh tính của người và workload, đồng thời quản lý vòng đời của thông tin xác thực mà các kênh gửi sử dụng. Tài khoản quản trị cần quyền tối thiểu, xác thực mạnh và audit; service account cần danh tính riêng, phạm vi hẹp và credential có thể thu hồi; secret cần được lưu, phân phối, xoay vòng và kiểm tra theo quy trình.

Sau bài học này, bạn có thể:

- Phân biệt tài khoản người dùng, tài khoản quản trị, service account và credential của receiver.
- Thiết kế quyền tối thiểu cho Prometheus, Alertmanager và paging/notification platform.
- Bảo vệ tài khoản quản trị bằng SSO, MFA chống phishing, quyền tạm thời và quy trình break-glass.
- Lưu webhook token, API key, SMTP password và client certificate trong hệ thống quản lý secret.
- Xoay vòng, thu hồi và xác minh credential mà không làm mất đường truyền cảnh báo.
- Bảo vệ webhook bằng TLS, xác thực request, chống replay và giới hạn mạng.
- Theo dõi thay đổi quyền, route, receiver, silence và hoạt động quản trị.
- Ứng phó khi tài khoản hoặc thông tin xác thực bị lộ.

## 1. Xác định những danh tính cần bảo vệ

Một notification pipeline thường có nhiều loại danh tính. Không nên dùng chung một tài khoản quản trị hoặc một token cho tất cả thành phần.

| Loại danh tính | Ví dụ | Rủi ro nếu bị chiếm quyền |
|---|---|---|
| Human user | Kỹ sư trực, SRE, platform engineer. | Xem hoặc thay đổi cấu hình trong phạm vi được cấp. |
| Administrator | Quản trị Prometheus/Alertmanager, paging platform hoặc workspace. | Có thể thay route, receiver, policy, user và quyền truy cập. |
| Service account | Workload gửi alert tới gateway hoặc automation cập nhật cấu hình. | Có thể giả mạo workload hoặc truy cập API bằng quyền của service. |
| Receiver credential | Webhook token, API key, SMTP password, chat app token. | Có thể gửi thông báo giả, truy cập API hoặc lạm dụng quota. |
| Client identity | mTLS certificate, workload identity hoặc OAuth client. | Có thể mạo danh dịch vụ được tin cậy. |
| Break-glass identity | Tài khoản khẩn cấp dùng khi SSO hoặc hệ thống IAM lỗi. | Nếu không kiểm soát, tạo đường truy cập đặc quyền thường trực. |

Mỗi danh tính cần có owner, mục đích, phạm vi quyền, môi trường, thời hạn hoặc chu kỳ rà soát và cách thu hồi. Nếu không thể trả lời ai sở hữu một credential, credential đó cần được xem là rủi ro cần xử lý.

### Tách human identity và machine identity

- Mỗi người dùng truy cập bằng danh tính cá nhân, không dùng tài khoản chia sẻ.
- Mỗi integration hoặc workload có service account riêng.
- Không dùng token cá nhân của kỹ sư làm credential cố định cho automation.
- Không dùng cùng một credential cho staging và production.
- Không dùng một service account có quyền quản trị toàn bộ hệ thống chỉ để gửi notification.
- Khi người dùng đổi nhóm hoặc nghỉ việc, thu hồi quyền theo quy trình offboarding.

Tách danh tính giúp audit xác định ai đã thao tác, workload nào đã gọi API và credential nào cần thu hồi khi có sự cố.

## 2. Bảo vệ tài khoản quản trị

Tài khoản quản trị có thể thay đổi chính sách cảnh báo và đường truyền thông báo. Một thao tác sai hoặc độc hại có thể làm đội trực không nhận được page khi incident xảy ra.

### Dùng danh tính cá nhân và SSO

- Dùng danh tính cá nhân liên kết với identity provider của tổ chức.
- Bật SSO khi nền tảng hỗ trợ và tích hợp với quy trình joiner/mover/leaver.
- Không chia sẻ username/password quản trị giữa các thành viên.
- Yêu cầu xác thực mạnh khi truy cập giao diện hoặc API quản trị.
- Tách tài khoản công việc thông thường khỏi tài khoản có quyền quản trị cao.
- Giới hạn truy cập giao diện quản trị qua mạng nội bộ, VPN hoặc identity-aware proxy theo chính sách.

SSO giúp tập trung thu hồi và audit, nhưng không tự động bảo đảm mọi session đều an toàn. Cần kiểm soát session lifetime, thiết bị, MFA, quyền truy cập và khả năng thu hồi token/session.

### MFA chống phishing

Ưu tiên phương thức MFA chống phishing như security key hoặc passkey được tổ chức hỗ trợ. TOTP có thể là phương án bổ sung khi chưa thể triển khai phương thức mạnh hơn. SMS OTP không nên là lớp bảo vệ duy nhất cho tài khoản có quyền cao vì phụ thuộc số điện thoại và mạng viễn thông.

Đối với tài khoản quản trị:

- Bắt buộc MFA theo chính sách tổ chức.
- Yêu cầu xác thực lại cho thao tác nhạy cảm nếu nền tảng hỗ trợ.
- Bảo vệ quy trình khôi phục MFA và thay thiết bị.
- Cảnh báo khi đăng nhập từ vị trí, thiết bị hoặc thời điểm bất thường.
- Thu hồi session khi phát hiện tài khoản bị xâm phạm.

### Quyền tối thiểu và RBAC

Role-based access control (RBAC) giúp cấp quyền theo nhiệm vụ. Không phải mọi kỹ sư đều cần quyền sửa receiver hoặc thay đổi thông tin xác thực.

| Vai trò | Quyền gợi ý | Quyền cần hạn chế |
|---|---|---|
| Viewer / on-call observer | Xem alert, dashboard, trạng thái notification và runbook. | Không sửa route, receiver hoặc user. |
| On-call responder | Acknowledge, cập nhật incident, tạo silence theo phạm vi và thời hạn được phép. | Không quản trị user hoặc secret toàn hệ thống. |
| Rule maintainer | Thay đổi rule trong repository và quy trình deploy được duyệt. | Không tự ý cấp quyền admin cho mình. |
| Alerting administrator | Quản lý route, receiver, template và policy. | Quyền được cấp cho nhóm nhỏ, có audit và review. |
| Security administrator | Quản lý identity, MFA, role và audit policy. | Không dùng quyền này cho tác vụ vận hành thường ngày. |
| Automation identity | Chỉ gọi API hoặc gửi notification cần thiết. | Không có interactive login hoặc quyền admin rộng. |

RBAC cần gắn với hành động thực tế của từng nền tảng. Nếu Alertmanager hoặc công cụ triển khai không cung cấp đủ phân quyền chi tiết, có thể đặt reverse proxy, API gateway hoặc workflow phê duyệt ở trước API quản trị.

### Quyền tạm thời và phê duyệt

Với thao tác nhạy cảm như thay đổi receiver production, xoay credential hoặc sửa route toàn cục:

- Cấp quyền theo thời hạn ngắn khi cần.
- Yêu cầu ticket hoặc change record.
- Dùng phê duyệt hai người cho thay đổi có thể làm mất đường page trọng yếu.
- Ghi lại người yêu cầu, người duyệt, thời điểm và nội dung thay đổi.
- Tự động thu hồi quyền khi hết thời hạn nếu nền tảng hỗ trợ.

Không để quyền admin thường trực chỉ vì việc cấp lại quyền mất thời gian.

## 3. Thiết kế tài khoản break-glass

Break-glass là danh tính khẩn cấp dùng khi cơ chế truy cập bình thường, chẳng hạn SSO hoặc identity provider, không khả dụng. Đây là một phần của kế hoạch phục hồi, không phải tài khoản dự phòng để sử dụng hằng ngày.

Một quy trình break-glass an toàn cần:

- Tài khoản hoặc phương thức truy cập được tạo và phê duyệt trước.
- Credential được lưu trong kho bảo mật có kiểm soát truy cập và audit.
- Chỉ một nhóm rất nhỏ có quyền lấy credential.
- Có quy trình xác minh danh tính người yêu cầu.
- Gửi cảnh báo độc lập khi credential được truy cập hoặc tài khoản đăng nhập.
- Ghi lại lý do, thời điểm, thao tác và người chịu trách nhiệm.
- Xoay credential ngay sau khi sử dụng.
- Rà soát định kỳ để chắc chắn phương thức vẫn hoạt động.

Không gửi mật khẩu break-glass qua email, chat hoặc ticket. Không để tài khoản này miễn MFA mà không có biện pháp thay thế được phê duyệt. Nếu nền tảng yêu cầu một cơ chế khẩn cấp ngoại lệ, phải bảo vệ bằng lưu trữ vật lý/kỹ thuật phù hợp và audit sau sử dụng.

## 4. Bảo vệ service account và workload identity

Service account là danh tính cho một workload hoặc integration, không phải một tài khoản dùng chung cho cả đội.

### Nguyên tắc thiết kế

- Một service account cho một integration hoặc một ranh giới tin cậy rõ ràng.
- Chỉ cấp scope/API permission cần thiết.
- Giới hạn theo environment, project, workspace hoặc receiver.
- Không cấp quyền quản trị UI nếu workload chỉ cần gửi notification.
- Tắt interactive login nếu nền tảng hỗ trợ.
- Dùng workload identity hoặc credential ngắn hạn thay cho secret tĩnh khi có thể.
- Đặt owner, purpose, created_at, expires_at và quy trình thu hồi.
- Audit lần gọi API và phát hiện token được dùng từ nguồn bất thường.

Ví dụ, Prometheus hoặc một notification gateway có thể cần gửi alert tới endpoint nội bộ. Danh tính của thành phần gửi chỉ nên được phép gọi đúng endpoint đó; không cần quyền đọc toàn bộ danh bạ hoặc thay đổi user trong paging platform.

### Tránh credential dùng chung

Nếu cùng một token được dùng bởi nhiều receiver, khi một integration bị lộ sẽ khó xác định nguồn rò rỉ và phải xoay credential trên nhiều hệ thống. Dùng credential riêng giúp:

- Thu hồi một integration mà không làm gián đoạn integration khác.
- Audit chính xác nguồn gọi API.
- Đặt quota và scope riêng.
- Xoay vòng theo mức rủi ro và lịch của từng owner.
- Kiểm thử thay đổi trên staging trước production.

## 5. Những thông tin xác thực trong kênh gửi

Các kênh notification thường dùng nhiều loại credential:

| Credential | Mục đích | Kiểm soát chính |
|---|---|---|
| Webhook bearer token | Xác thực request tới webhook receiver. | Secret store, scope hẹp, rotation và revoke. |
| API key | Gọi API của paging/chat/email provider. | Key riêng theo integration, quota và expiry nếu có. |
| SMTP username/password | Xác thực với mail relay. | Account chuyên dụng, quyền gửi giới hạn và TLS. |
| OAuth client secret | Lấy access token cho integration. | Confidential client, scope tối thiểu và rotation. |
| OAuth refresh token | Lấy access token mới. | Lưu như secret dài hạn, giới hạn audience và thu hồi. |
| Chat bot token | Gửi thông báo vào workspace hoặc channel. | Chỉ cấp quyền gửi vào channel cần thiết. |
| Client certificate/private key | Xác thực workload qua mTLS. | Secret manager, expiry monitoring và rotation có overlap. |
| Signing secret | Ký hoặc xác minh webhook. | HMAC, timestamp, replay protection và rotation. |

Không đặt tất cả credential trong một file cấu hình có cùng quyền đọc. Chia nhỏ theo integration và cấp quyền đọc cho đúng workload.

## 6. Lưu trữ secret an toàn

Secret cần được lưu trong hệ thống quản lý bí mật được tổ chức phê duyệt, chẳng hạn cloud secret manager, Vault hoặc cơ chế secret store tương đương. Hệ thống này nên hỗ trợ access policy, audit, versioning, rotation và revoke.

### Không lưu secret trong source control

Không commit các giá trị sau vào Git:

- Webhook URL chứa token.
- API key hoặc bearer token.
- SMTP password.
- OAuth client secret hoặc refresh token.
- Private key của certificate.
- Mật khẩu tài khoản quản trị.
- File export chứa session cookie hoặc credential.

Ngay cả repository private cũng không phải nơi lưu secret. Lịch sử Git có thể giữ giá trị cũ sau khi xóa khỏi phiên bản mới.

Nếu secret đã bị commit:

1. Coi secret là đã lộ.
2. Thu hồi hoặc xoay credential tại provider.
3. Kiểm tra audit log và usage.
4. Xóa hoặc làm sạch lịch sử repository theo quy trình của tổ chức nếu cần.
5. Kiểm tra fork, cache, artifact, CI log và bản sao.
6. Không chỉ xóa dòng secret rồi coi sự cố đã kết thúc.

### Không nhầm Base64 với mã hóa

Kubernetes Secret thường biểu diễn dữ liệu dưới dạng Base64 trong manifest. Base64 chỉ là encoding, không phải encryption. Bảo vệ Secret bằng RBAC, encryption at rest trong control plane theo cấu hình nền tảng, hạn chế quyền đọc, audit và secret management phù hợp.

Ưu tiên external secret store hoặc cơ chế workload identity nếu môi trường hỗ trợ. Nếu phải dùng Kubernetes Secret, không đưa giá trị thật vào Git; kiểm soát cách tạo, đồng bộ, mount và thu hồi.

### Truyền secret tới workload

Ưu tiên:

- Workload identity để lấy credential ngắn hạn.
- Secret manager agent hoặc external secret controller được quản trị.
- Mount secret dưới dạng file với quyền truy cập giới hạn nếu ứng dụng hỗ trợ.
- Chỉ truyền biến môi trường khi nền tảng không có lựa chọn tốt hơn và đã đánh giá rủi ro.

Secret trong environment variable có thể xuất hiện trong process inspection, crash dump, diagnostic bundle hoặc log do cấu hình sai. Không in toàn bộ environment trong debug. Không đưa secret vào command-line argument vì có thể xuất hiện trong process list hoặc audit log.

## 7. Cấu hình receiver không làm lộ credential

Alertmanager receiver có thể chứa endpoint hoặc thông tin xác thực tùy integration. Hãy kiểm tra schema của phiên bản đang triển khai và cách hệ thống inject secret.

Ví dụ cấu hình chỉ mô tả receiver webhook nội bộ, không nhúng token vào URL:

~~~yaml
receivers:
  - name: oncall-gateway
    webhook_configs:
      - url: https://notify-gateway.internal/v1/alerts
        send_resolved: true
~~~

Ví dụ này chỉ minh họa routing tới gateway. Xác thực request phải được thiết kế ở lớp được hỗ trợ, chẳng hạn mTLS, reverse proxy có authentication hoặc gateway nhận workload identity. Không giả định mọi phiên bản hoặc integration Alertmanager hỗ trợ cùng một trường secret hay cơ chế auth.

### Kiểm soát file cấu hình

- Giới hạn quyền đọc file Alertmanager config và file được render từ secret.
- Không bật debug log làm lộ header hoặc credential.
- Bảo vệ backup, artifact và bản export cấu hình.
- Kiểm tra template không in toàn bộ request headers hoặc payload nhạy cảm.
- Hạn chế quyền truy cập API reload và endpoint quản trị.
- Tách cấu hình theo environment và chỉ cấp secret đúng môi trường.
- Dùng review và change approval cho thay đổi receiver production.

Nếu cấu hình được sinh trong CI/CD, đảm bảo secret không xuất hiện trong job output, cache, artifact hoặc command echo. Chỉ log tên secret reference hoặc version, không log giá trị.

## 8. Bảo vệ webhook và API notification

Webhook là đường truyền hai chiều giữa hệ thống gửi và receiver. Cần bảo vệ cả endpoint nhận lẫn credential hoặc danh tính của bên gửi.

### Bảo vệ kết nối

- Dùng HTTPS với certificate hợp lệ.
- Ưu tiên mTLS khi các bên hỗ trợ và có quy trình cấp/thu hồi certificate.
- Giới hạn inbound bằng network policy, firewall hoặc private connectivity.
- Không mở receiver ra Internet nếu không cần.
- Đặt rate limit và payload size limit.
- Kiểm tra content type và schema payload.
- Không redirect request có authorization header sang host không tin cậy.

### Xác thực và chống replay

Nếu receiver hỗ trợ signed webhook:

- Xác minh HMAC/signature bằng secret đang hiệu lực.
- Kiểm tra timestamp trong một cửa sổ chấp nhận ngắn.
- Dùng event ID hoặc delivery ID để chống xử lý trùng.
- So sánh chữ ký theo cách constant-time nếu tự triển khai.
- Hỗ trợ giai đoạn overlap khi xoay signing secret.
- Ghi audit kết quả xác minh nhưng không ghi secret hoặc chữ ký nhạy cảm.

Nếu sender không hỗ trợ signature, dùng phương thức xác thực khác đã được kiểm chứng như mTLS, private network và authentication gateway. Không tự thêm query-string token vào URL vì URL có thể xuất hiện trong proxy log, browser history hoặc monitoring.

### Idempotency và retry

Sender có thể retry khi response bị mất dù receiver đã xử lý thành công. Receiver cần:

- Nhận diện event/page identity ổn định.
- Lưu trạng thái xử lý để tránh tạo ticket hoặc incident trùng.
- Trả response rõ ràng khi event đã được xử lý.
- Xử lý retry có giới hạn và backoff.
- Không coi mỗi lần retry là một incident mới.

## 9. Rotation và thu hồi credential

Credential tĩnh có thể bị lộ, hết hạn hoặc không còn owner. Rotation phải là quy trình vận hành được kiểm thử, không phải thao tác thủ công chỉ khi có incident.

### Quy trình rotation không gián đoạn

Nếu provider hỗ trợ nhiều credential đồng thời:

1. Tạo credential mới với scope và expiry phù hợp.
2. Lưu vào secret manager dưới version mới.
3. Cấp quyền cho đúng workload đọc version mới.
4. Cập nhật integration hoặc receiver theo rollout có kiểm soát.
5. Gửi synthetic notification và xác nhận delivery/acknowledgement.
6. Theo dõi lỗi xác thực và usage của credential cũ.
7. Thu hồi credential cũ sau khi xác nhận mọi sender đã chuyển.
8. Ghi audit và cập nhật inventory.

Nếu provider chỉ cho phép một credential:

- Lập cửa sổ thay đổi và xác định thời gian gián đoạn có thể xảy ra.
- Chuẩn bị credential mới, config rollback và owner.
- Cập nhật nhanh theo quy trình được duyệt.
- Kiểm tra end-to-end ngay sau thay đổi.
- Có kênh dự phòng độc lập nếu notification chính tạm thời mất.

Không thu hồi credential cũ trước khi sender mới được xác minh nếu quy trình hỗ trợ overlap. Ngược lại, khi credential đã bị nghi ngờ lộ, ưu tiên containment và revoke ngay theo incident response, sau đó khôi phục đường gửi bằng credential mới.

### Lịch rotation và expiry

Tần suất phụ thuộc loại credential, khả năng của provider và chính sách tổ chức. Dùng:

- Expiry ngắn cho token có thể tự động cấp lại.
- Rotation định kỳ cho secret tĩnh.
- Rotation ngay khi nghi ngờ lộ, người sở hữu rời tổ chức hoặc scope thay đổi.
- Theo dõi ngày hết hạn của certificate và OAuth credential.
- Cảnh báo trước thời điểm hết hạn đủ lâu để có thời gian xử lý.

Không chọn một chu kỳ cố định cho mọi loại secret mà không xét khả năng rotate và rủi ro gián đoạn. Tự động hóa rotation tốt hơn lịch nhắc thủ công, nhưng phải có kiểm thử sau mỗi lần đổi.

## 10. Inventory và ownership của credential

Một inventory nên cho biết secret nào tồn tại, dùng ở đâu và ai chịu trách nhiệm, nhưng không chứa giá trị secret.

| Trường inventory | Ví dụ |
|---|---|
| Secret ID | pager-prod-webhook-v3 |
| Purpose | Gửi alert tới on-call gateway. |
| Owner | Team observability. |
| Consumer | Alertmanager production. |
| Environment | Production. |
| Scope | Chỉ gửi alert tới một gateway. |
| Created / rotated | Thời điểm tạo và lần xoay gần nhất. |
| Expiry | Ngày hết hạn nếu provider hỗ trợ. |
| Storage reference | Đường dẫn hoặc ID trong secret manager, không phải giá trị. |
| Last verified | Lần synthetic delivery gần nhất. |
| Revocation procedure | Tài liệu hoặc bước thu hồi được phê duyệt. |

Rà soát inventory định kỳ để tìm:

- Secret không còn consumer.
- Credential không có owner.
- Token có quyền rộng hơn nhu cầu.
- Secret chưa rotate theo chính sách.
- Certificate sắp hết hạn.
- Credential staging bị dùng ở production.
- Một token được chia sẻ cho nhiều integration.

Thu hồi secret không còn sử dụng để giảm bề mặt tấn công.

## 11. Audit và phát hiện thao tác quản trị bất thường

Audit log cần ghi được ai đã làm gì, vào lúc nào, trên đối tượng nào và kết quả ra sao.

Các sự kiện nên theo dõi:

- Đăng nhập admin, thất bại MFA hoặc thay đổi phương thức xác thực.
- Tạo, sửa, xóa user, role và service account.
- Tạo, đọc, rotate hoặc revoke secret.
- Thay đổi route, receiver, template hoặc integration.
- Thay đổi Alertmanager config và reload.
- Tạo silence diện rộng hoặc silence kéo dài bất thường.
- Thay đổi inhibition rule có thể che cảnh báo.
- Thay đổi notification destination hoặc escalation policy.
- API call từ service account ngoài nguồn hoặc thời gian bình thường.
- Break-glass account được sử dụng.

### Cảnh báo cho hành vi nhạy cảm

Ưu tiên cảnh báo khi:

- Một admin mới được tạo hoặc được cấp quyền cao.
- MFA bị tắt hoặc recovery method bị đổi.
- Receiver production bị thay endpoint.
- Credential bị truy cập từ workload không được đăng ký.
- Có nhiều lần xác thực thất bại hoặc API call bất thường.
- Silence được tạo cho nhiều service hoặc thời hạn dài.
- Break-glass được kích hoạt.

Không gửi secret, password hoặc token vào audit log. Ghi secret ID, version, actor, operation và kết quả thay vì giá trị.

### Bảo vệ chính audit pipeline

Audit log cần được gửi tới nơi lưu trữ có quyền ghi hạn chế, retention rõ ràng và khả năng phát hiện sửa/xóa. Người quản trị Alertmanager không nên đồng thời có quyền xóa toàn bộ bằng chứng audit về thao tác của mình nếu có thể tách quyền.

## 12. Bảo vệ kênh gửi theo từng loại

### Email và SMTP

- Dùng account gửi chuyên dụng, không dùng mailbox cá nhân của nhân viên.
- Chỉ cấp quyền gửi qua relay hoặc sender identity được phê duyệt.
- Bắt buộc TLS theo chính sách mail gateway.
- Bảo vệ SMTP password hoặc OAuth credential trong secret manager.
- Theo dõi quota, bounce, authentication failure và sender reputation.
- Giới hạn người nhận hoặc domain nếu yêu cầu vận hành cho phép.
- Không đưa nội dung nhạy cảm của incident vào email không được bảo vệ.

### Chat và collaboration platform

- Dùng bot/app identity riêng cho từng integration hoặc workspace.
- Chỉ cấp quyền gửi vào channel cần thiết.
- Không cấp quyền đọc toàn workspace nếu chỉ cần gửi message.
- Xoay bot token khi đổi owner hoặc nghi ngờ lộ.
- Rà soát app installation và channel membership.
- Không dùng incoming webhook URL như một secret có thể chia sẻ công khai.

### SMS và voice provider

- Dùng account tổ chức và MFA cho portal quản trị.
- Tách quyền xem billing, quản lý số điện thoại và tạo API key.
- Giới hạn destination và rate/quota để giảm nguy cơ spam hoặc chi phí bất thường.
- Bảo vệ API key và theo dõi usage.
- Cảnh báo khi có thay đổi sender ID, số gọi ra hoặc routing.
- Không đọc secret hoặc thông tin xác thực trong voice prompt.

### Paging/on-call platform

- Tách quyền responder, schedule manager và organization admin.
- Dùng danh tính cá nhân cho acknowledge và thay đổi lịch trực.
- Bảo vệ API token dùng để cập nhật schedule hoặc escalation.
- Audit thay đổi primary/secondary on-call và escalation policy.
- Có quy trình khôi phục quyền truy cập khi SSO lỗi.

## 13. Bảo vệ Prometheus và Alertmanager

Prometheus và Alertmanager thường được đặt trong mạng vận hành, nhưng không nên mặc định rằng endpoint của chúng an toàn chỉ vì không public Internet.

Các kiểm soát nên cân nhắc:

- Đặt UI và API quản trị sau reverse proxy hoặc identity-aware access layer.
- Bật TLS cho kết nối phù hợp và xác minh certificate.
- Giới hạn network access tới endpoint reload, admin và API.
- Tách quyền xem metrics khỏi quyền thay đổi cấu hình.
- Giới hạn quyền đọc file cấu hình chứa receiver integration.
- Quản lý file config và secret bằng pipeline có review.
- Không expose endpoint quản trị ra Internet công khai.
- Theo dõi thay đổi flags, config, route và receiver.
- Bảo vệ backup và snapshot có chứa secret.

Khả năng xác thực và authorization tích hợp phụ thuộc phiên bản và cách triển khai. Nếu ứng dụng không cung cấp RBAC đầy đủ, đặt lớp kiểm soát truy cập bên ngoài và kiểm thử mọi đường truy cập trực tiếp để tránh bypass proxy.

## 14. Ứng phó khi tài khoản hoặc credential bị lộ

Khi nghi ngờ credential bị lộ, cần ưu tiên ngăn lạm dụng nhưng vẫn duy trì khả năng gửi cảnh báo.

### Quy trình xử lý

1. **Xác định loại credential:** admin account, service account, webhook token, API key, SMTP password, OAuth secret hay certificate.
2. **Xác định phạm vi:** môi trường, receiver, quyền và workload có thể sử dụng credential.
3. **Containment:** khóa user/session hoặc revoke token theo mức độ và quy trình incident.
4. **Khôi phục đường gửi:** tạo credential mới, cập nhật secret store và kiểm tra receiver bằng synthetic alert.
5. **Kiểm tra audit:** tìm API call, login, config change, route change, silence hoặc notification bất thường.
6. **Rà soát nơi rò rỉ:** Git history, CI logs, artifact, backup, shell history, ticket và chat.
7. **Thu hồi bản sao:** rotate các credential liên quan và thu hồi session/token còn hiệu lực.
8. **Xác minh:** xác nhận chỉ integration hợp lệ còn hoạt động và cảnh báo vẫn tới đúng receiver.
9. **Ghi nhận:** lưu timeline, tác động, quyết định và hành động ngăn tái diễn.

### Nếu admin account bị chiếm quyền

- Thu hồi session và token của tài khoản.
- Khóa hoặc giảm quyền theo quy trình IAM.
- Kiểm tra tài khoản mới, role mới và MFA/recovery method bị thay đổi.
- Kiểm tra receiver, route, silence và inhibition vừa bị sửa.
- Xác minh có notification destination lạ hoặc webhook mới không.
- Khôi phục cấu hình từ nguồn đã review sau khi xác minh tính toàn vẹn.
- Bắt buộc xác thực lại và reset phương thức xác thực bị ảnh hưởng.

### Nếu webhook/API credential bị lộ

- Revoke credential tại provider hoặc receiver.
- Tạo credential mới với scope tối thiểu.
- Cập nhật secret reference và rollout integration.
- Kiểm tra usage, quota và các request không hợp lệ.
- Gửi synthetic alert và xác minh delivery.
- Xóa credential khỏi các artifact hoặc bản sao theo quy trình.

Không chỉ xóa secret khỏi file hiện tại rồi coi sự cố đã được xử lý. Credential cũ phải được thu hồi vì bản sao có thể còn ở nhiều nơi.

## 15. Kiểm thử kiểm soát truy cập và secret lifecycle

Kiểm thử nên xác minh cả trường hợp được phép và bị từ chối.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Viewer mở trang alert | Có thể xem dữ liệu được phép, không sửa receiver. |
| Responder tạo silence trong phạm vi | Thành công theo quyền và thời hạn policy. |
| Responder sửa admin role | Bị từ chối và được audit. |
| Service account gửi alert | Chỉ gọi đúng endpoint được cấp. |
| Service account gọi API quản trị | Bị từ chối. |
| Credential hết hạn | Request thất bại rõ ràng và alert về integration health được phát. |
| Credential cũ sau rotation | Bị từ chối sau thời điểm revoke. |
| Credential mới sau rotation | Synthetic notification thành công. |
| Webhook signature sai hoặc timestamp cũ | Receiver từ chối request. |
| Webhook gửi trùng event ID | Không tạo side effect hoặc incident trùng. |
| Break-glass được truy cập | Audit và cảnh báo độc lập được tạo. |
| Admin thay receiver production | Có phê duyệt, audit và xác minh end-to-end. |

### Kiểm tra định kỳ

- Rà soát quyền admin và service account theo lịch.
- Kiểm tra expiry và rotation của token/certificate.
- Thử revoke credential test và xác minh đường gửi báo lỗi.
- Thử quy trình break-glass trong môi trường được phép.
- Quét secret trong repository và pipeline artifacts.
- Xác minh audit log được chuyển tới nơi lưu trữ độc lập.
- Kiểm tra synthetic notification sau mỗi lần đổi credential.

## 16. Checklist bảo vệ tài khoản và kênh gửi

### Danh tính và quyền

- [ ] Người dùng quản trị dùng danh tính cá nhân, không dùng tài khoản chia sẻ.
- [ ] SSO và MFA mạnh được bật theo chính sách.
- [ ] Có RBAC và quyền tối thiểu cho viewer, responder, maintainer và admin.
- [ ] Quyền đặc quyền được cấp tạm thời khi có thể.
- [ ] Service account riêng cho từng integration và environment.
- [ ] Break-glass có owner, audit, cảnh báo và quy trình xoay sau sử dụng.
- [ ] Offboarding thu hồi user, session, token và quyền liên quan.

### Secret và receiver

- [ ] Webhook/API/SMTP/OAuth/client certificate được lưu trong secret manager.
- [ ] Không có secret trong Git, command line, log, artifact hoặc ticket.
- [ ] Secret được phân tách theo integration và environment.
- [ ] Quyền đọc secret chỉ cấp cho workload cần dùng.
- [ ] Có owner, inventory, expiry và rotation schedule.
- [ ] Rotation được kiểm tra bằng synthetic notification.
- [ ] Credential cũ được revoke sau khi chuyển đổi hoặc ngay khi bị lộ.
- [ ] Receiver có TLS và cơ chế authentication phù hợp.
- [ ] Webhook có replay protection/idempotency khi cần.

### Audit và vận hành

- [ ] Có audit cho login, role, secret, receiver, route và silence.
- [ ] Có cảnh báo cho thao tác admin nhạy cảm.
- [ ] Audit log được bảo vệ khỏi sửa/xóa trái phép.
- [ ] Prometheus/Alertmanager UI và API được giới hạn truy cập.
- [ ] Có quy trình incident cho credential compromise.
- [ ] Có kênh dự phòng khi credential hoặc provider chính bị thu hồi.
- [ ] Có kiểm thử access denied và credential rotation định kỳ.

## Kết luận

Bảo vệ tài khoản quản trị và thông tin xác thực kênh gửi là điều kiện để hệ thống cảnh báo đáng tin cậy. Dùng danh tính cá nhân, MFA mạnh, RBAC và quyền tạm thời cho con người; dùng service account riêng, scope hẹp và workload identity cho máy; lưu secret trong hệ thống quản lý bí mật, không commit hoặc ghi log; và xoay vòng bằng quy trình có xác minh delivery. Audit thay đổi quyền, receiver, route và silence giúp phát hiện hành vi bất thường. Khi credential bị lộ, thu hồi nhanh, kiểm tra dấu vết và khôi phục đường gửi bằng credential mới đã được kiểm thử.
