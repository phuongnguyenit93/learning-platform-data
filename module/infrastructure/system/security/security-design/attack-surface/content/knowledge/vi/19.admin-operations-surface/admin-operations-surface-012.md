# Support tool: bề mặt tấn công của công cụ hỗ trợ và vận hành

**Support tool** là công cụ nội bộ được nhân viên hỗ trợ, customer success, vận hành hoặc kỹ sư sử dụng để tra cứu, chẩn đoán và xử lý vấn đề của khách hàng hay hệ thống. Công cụ có thể là support console, admin portal, ticketing integration, dashboard tra cứu tài khoản, chức năng impersonation, remote assistance, data export, feature flag console hoặc giao diện thực hiện thao tác hỗ trợ có kiểm soát.

Support tool thường tập trung quyền truy cập mạnh vào một giao diện: tìm kiếm người dùng, xem thông tin tài khoản, đọc trạng thái giao dịch, xem log, thay đổi cấu hình, mở khóa tài khoản, khởi tạo hoàn tiền hoặc truy cập môi trường production. Nếu tài khoản nhân viên bị chiếm, quyền hỗ trợ quá rộng hoặc công cụ không ghi nhận đầy đủ hành động, attacker có thể lạm dụng quyền nội bộ để đọc dữ liệu khách hàng, giả danh người dùng, thay đổi trạng thái nghiệp vụ hoặc mở đường truy cập sâu hơn.

Trong quản lý admin và operations attack surface, cần kiểm kê công cụ, người dùng nội bộ, vai trò, tích hợp, dữ liệu có thể xem, hành động có thể thực hiện, đường kết nối đến production, cơ chế phê duyệt và audit. Mục tiêu là để mỗi thao tác hỗ trợ có mục đích rõ ràng, phạm vi hẹp, thời hạn giới hạn, sự đồng ý phù hợp khi cần và bằng chứng có thể truy vết.

## Support tool nằm ở đâu trong kiến trúc?

Support tool thường nằm giữa nhân viên và nhiều hệ thống nội bộ. Nó có thể truy cập dữ liệu trực tiếp hoặc gọi API thông qua backend-for-admin. Một công cụ duy nhất đôi khi kết nối đến identity provider, ticketing, CRM, database, billing, log platform, feature flag service và hệ thống triển khai.

~~~mermaid
flowchart LR
    STAFF[Support agent / operator] --> SSO[SSO / MFA / device policy]
    SSO --> PORTAL[Support console]
    TICKET[Ticket / case system] --> PORTAL
    PORTAL --> POLICY[Authorization / approval]
    POLICY --> AUDIT[Audit and evidence]
    POLICY --> API[Support backend API]
    API --> CUSTOMER[Customer / account service]
    API --> BILLING[Billing / payment service]
    API --> LOGS[Logs / diagnostics]
    API --> ADMIN[Restricted admin operations]
    CUSTOMER --> DATA[(Customer data)]
    BILLING --> DATA2[(Transaction data)]
    AUDIT --> SIEM[Security monitoring]
~~~

Sơ đồ là mô hình khái quát. Một số support tool có thể đọc trực tiếp từ data warehouse; một số gọi API nghiệp vụ; một số dùng workflow engine để thực hiện hành động có phê duyệt. Cần xác định nơi policy thực sự được thực thi và những API hoặc database nào có thể bị gọi trực tiếp để bỏ qua giao diện.

## Vì sao Support tool là bề mặt tấn công đặc biệt?

Support tool thường có quyền rộng hơn ứng dụng khách hàng thông thường vì cần xử lý nhiều loại tình huống. Những quyền này có thể tạo ra tác động lớn:

- **Sensitive data access:** xem thông tin cá nhân, liên hệ, giao dịch, hồ sơ hỗ trợ hoặc dữ liệu kỹ thuật.
- **Account takeover assistance:** đổi email, reset MFA, mở khóa, thu hồi session hoặc thay đổi phương thức xác thực.
- **Impersonation:** thao tác trong ngữ cảnh người dùng để tái hiện lỗi hoặc kiểm tra trải nghiệm.
- **Financial operations:** hoàn tiền, điều chỉnh phí, thay trạng thái thanh toán hoặc cấp tín dụng.
- **Privileged configuration:** thay feature flag, quota, entitlement hoặc cấu hình tenant.
- **Data export:** tải hàng loạt dữ liệu hoặc tạo báo cáo chứa thông tin nhạy cảm.
- **Remote assistance:** truy cập phiên trình duyệt, màn hình, log hoặc file do khách hàng cung cấp.
- **Production diagnostics:** xem trace, query metadata, health và thông tin triển khai.
- **Cross-tenant reach:** tìm kiếm hoặc thao tác trên nhiều tenant từ cùng một giao diện.

Một support agent hợp lệ có thể bị lừa qua phishing, social engineering, ticket giả hoặc yêu cầu khẩn cấp. Do đó, không thể chỉ dựa vào việc nhân viên đã đăng nhập SSO để cho phép mọi hành động.

## Phân loại support tool và mức tác động

| Nhóm công cụ | Ví dụ | Rủi ro cần kiểm soát |
|---|---|---|
| Customer lookup | Tra cứu tài khoản, trạng thái subscription, thông tin liên hệ | Tìm kiếm quá rộng, lộ dữ liệu và truy cập chéo tenant |
| Account recovery | Reset MFA, đổi email, mở khóa tài khoản | Account takeover và bỏ qua quy trình xác minh chủ tài khoản |
| Impersonation | Xem ứng dụng như người dùng hoặc tenant | Thực hiện hành động thay người dùng và lạm dụng phiên giả danh |
| Billing support | Tra cứu hóa đơn, hoàn tiền, điều chỉnh phí | Gian lận tài chính và thay đổi giao dịch trái phép |
| Case/ticket console | Ticket, attachment, customer conversation | Social engineering, file độc hại và dữ liệu nhạy cảm trong ticket |
| Diagnostics | Log, trace, query status, feature flags | Lộ secret, topology, payload và quyền sửa cấu hình |
| Data export | Xuất CSV, báo cáo, hồ sơ hoặc audit | Exfiltration hàng loạt, retention và chia sẻ sai người |
| Remote assistance | Chia sẻ màn hình, remote session hoặc browser support | Chiếm quyền phiên, lộ thông tin xác thực và hành động ngoài consent |
| Operations console | Quản lý job, queue, tenant setting hoặc service state | Thao tác đặc quyền và ảnh hưởng nhiều khách hàng |
| Break-glass tool | Truy cập khẩn cấp khi quy trình thường không hoạt động | Bỏ qua kiểm soát, credential tồn tại lâu và thiếu review sau sự cố |

Nên phân loại theo hành động và dữ liệu thực tế, không chỉ theo tên sản phẩm. Một dashboard chỉ đọc cũng có thể có mức rủi ro cao nếu nó hiển thị token, thông tin tài chính hoặc dữ liệu của nhiều tenant.

## Danh tính nhân viên và xác thực

Support tool cần xác minh danh tính nhân viên bằng hệ thống identity được tổ chức quản lý. Tài khoản chia sẻ giữa nhiều agent làm mất khả năng quy trách nhiệm và khiến việc thu hồi quyền khi nhân viên đổi nhóm trở nên khó khăn.

Các kiểm soát nên có:

- SSO qua identity provider được phê duyệt.
- MFA chống phishing cho quyền nhạy cảm, ưu tiên passkey hoặc security key khi khả thi.
- Conditional access theo thiết bị, vị trí rủi ro và trạng thái bảo mật thiết bị.
- Tài khoản nhân viên riêng; không dùng tài khoản dùng chung hoặc tài khoản khách hàng.
- Session lifetime, idle timeout và reauthentication theo mức tác động.
- Thu hồi session khi nhân viên nghỉ việc, chuyển nhóm hoặc có dấu hiệu compromise.
- Tách danh tính người dùng thường ngày khỏi danh tính quản trị đặc quyền.
- Kiểm soát service account và machine identity mà support tool dùng để gọi backend.

SSO và MFA xác minh nhân viên đăng nhập, nhưng không quyết định họ được xem khách hàng nào hoặc thực hiện thao tác gì. Authorization phải được kiểm tra ở backend trên từng request và từng hành động.

## RBAC, ABAC và quyền theo phạm vi hỗ trợ

Support tool thường cần kết hợp vai trò nhân viên với ngữ cảnh của ticket, tenant, sản phẩm và mức độ nhạy cảm.

- **RBAC:** vai trò như L1 support, L2 support, billing specialist, security responder hoặc support administrator.
- **ABAC:** thuộc tính như tenant được phân công, region, product tier, ticket category, data classification và thời hạn truy cập.
- **Resource-scoped access:** chỉ cho phép xem hoặc thao tác trên customer/account/resource cụ thể.
- **Action-scoped access:** quyền xem, sửa, export, impersonate, refund hoặc reset identity được tách riêng.
- **Just-in-time access:** cấp quyền bổ sung trong thời gian ngắn theo yêu cầu và phê duyệt.

Không nên cấp quyền toàn bộ tenant hoặc mọi khách hàng chỉ vì nhân viên thuộc nhóm support. Quyền cần gắn với nhiệm vụ thực tế và được giới hạn theo ticket hoặc case khi có thể.

| Vai trò | Quyền điển hình | Giới hạn |
|---|---|---|
| L1 support | Tra cứu trạng thái cơ bản, xem thông tin đã che một phần | Chỉ khách hàng/ticket được phân công; không xem secret hoặc export |
| L2 support | Chẩn đoán sâu hơn, xem log đã lọc, cập nhật một số trường hỗ trợ | Cần ticket hợp lệ và audit; không tự thay đổi identity factor |
| Billing specialist | Tra cứu giao dịch và xử lý hoàn tiền trong hạn mức | Phê duyệt bổ sung trên ngưỡng; tách người tạo và người duyệt |
| Identity recovery agent | Thực hiện quy trình khôi phục tài khoản | Xác minh chủ tài khoản, approval và audit đặc biệt |
| Security responder | Điều tra sự cố, xem telemetry nhạy cảm | Quyền tạm thời, incident reference và review sau sự cố |
| Support admin | Quản lý cấu hình support tool và role | Tách quản trị công cụ khỏi quyền truy cập dữ liệu khách hàng |

## Ticket-scoped access và xác minh mục đích

Ticket hoặc case giúp ghi nhận lý do nhân viên cần truy cập dữ liệu. Tuy nhiên, chỉ yêu cầu nhập ticket ID không đủ nếu ticket không được xác minh hoặc nhân viên có thể tự tạo ticket để mở quyền rộng.

Một yêu cầu truy cập nên gắn với:

- Ticket/case ID có thật và đang ở trạng thái phù hợp.
- Khách hàng hoặc tenant được liên kết với ticket.
- Nhân viên được phân công hoặc thuộc nhóm xử lý được phép.
- Mục đích truy cập và loại dữ liệu cần xem.
- Hành động cụ thể: view, update, export, impersonate hoặc recovery.
- Thời gian hiệu lực và điều kiện kết thúc.
- Approval của người có thẩm quyền nếu thao tác nhạy cảm.

Backend phải kiểm tra ticket assignment và resource scope mỗi lần sử dụng quyền. Không tin ticket ID, tenant ID hoặc reason do browser gửi mà chưa xác minh ở server. Khi ticket đóng hoặc nhân viên bị gỡ khỏi case, quyền tạm thời cần hết hiệu lực.

## Customer consent và ranh giới hỗ trợ

Một số hoạt động hỗ trợ cần sự đồng ý của khách hàng, đặc biệt khi xem dữ liệu chi tiết, impersonate, chia sẻ màn hình hoặc điều khiển phiên. Consent phải cụ thể, có thể hiểu được và giới hạn đúng mục đích.

Các nguyên tắc:

- Nêu rõ dữ liệu hoặc phiên nào sẽ được truy cập.
- Nêu mục đích, phạm vi và thời lượng hỗ trợ.
- Không dùng consent cho một hoạt động để suy rộng sang hoạt động khác.
- Ghi nhận thời điểm, người chấp thuận, kênh và phiên bản nội dung consent.
- Cho phép khách hàng kết thúc phiên hoặc rút consent khi phù hợp.
- Không yêu cầu khách hàng gửi password, MFA code, recovery code hoặc private key cho agent.
- Che thông tin thanh toán, token và dữ liệu không cần thiết trong phiên chia sẻ.
- Có quy trình xác minh danh tính khách hàng trước các thao tác account recovery.

Consent không thay thế authorization nội bộ. Nhân viên vẫn cần có quyền phù hợp và thao tác vẫn phải tuân theo policy, ticket scope và audit.

## Impersonation và delegated access

Impersonation cho phép nhân viên quan sát hoặc thao tác trong ngữ cảnh tài khoản khách hàng để tái hiện lỗi. Đây là chức năng nhạy cảm vì có thể tạo cảm giác như hành động xuất phát từ khách hàng và làm mờ ranh giới giữa nhân viên với người dùng.

### Phân biệt chế độ

| Chế độ | Mục đích | Kiểm soát |
|---|---|---|
| Read-only view-as | Xem giao diện/dữ liệu như khách hàng | Không cho thực hiện side effect; ghi rõ nhân viên đang xem thay |
| Assisted session | Khách hàng đồng ý và cùng theo dõi phiên hỗ trợ | Consent, thời hạn, indicator và nút kết thúc |
| Delegated action | Nhân viên thực hiện một hành động cụ thể thay khách hàng | Scope action, approval và audit riêng |
| Full impersonation | Phiên có quyền gần như người dùng | Tránh nếu không cần; nếu ngoại lệ thì time-bound, approval và giám sát tăng cường |

Ưu tiên read-only view-as hoặc delegated action có scope hẹp thay cho phiên impersonation toàn quyền. Khi cần thao tác thay khách hàng, backend nên giữ danh tính nhân viên là actor và khách hàng là subject/target; không ghi nhận hành động như thể khách hàng tự thực hiện.

### Yêu cầu thiết kế

- Không cấp token khách hàng dài hạn cho nhân viên.
- Dùng session/token đặc biệt có audience và scope chỉ dành cho support.
- Ràng buộc tenant, user, resource, action và ticket/case.
- Đặt thời hạn ngắn và thu hồi khi kết thúc phiên.
- Hiển thị banner/indicator rõ trong support console và nếu phù hợp trong trải nghiệm khách hàng.
- Tách hành động nhạy cảm như đổi password, reset MFA, thêm payment method hoặc export dữ liệu khỏi quyền view-as.
- Ghi audit cả actor nhân viên, subject khách hàng, reason, ticket và hành động.
- Không cho impersonation tạo thêm quyền hoặc thay đổi identity của nhân viên.
- Chặn truy cập các chức năng không được phép trong support context.

### Ví dụ delegated support token

~~~json
{
  "sub": "support-agent-184",
  "actor_type": "employee",
  "subject_customer": "customer-392",
  "tenant": "tenant-21",
  "scope": ["customer.profile.read", "subscription.status.read"],
  "ticket_id": "CASE-10482",
  "purpose": "investigate subscription display issue",
  "aud": "support-backend",
  "exp": 1795862400
}
~~~

Đây là payload minh họa, không phải định dạng token hoàn chỉnh. Token thực tế cần chữ ký hoặc cơ chế bảo vệ tương đương, issuer tin cậy, audience được xác minh, thời hạn ngắn, nonce/session reference nếu cần và policy kiểm tra ở backend. Các trường trong payload không tự tạo quyền nếu issuer không được phép cấp chúng.

## Just-in-time access và approval

Quyền hỗ trợ nhạy cảm nên được cấp khi cần và tự hết hạn. Quy trình JIT thường gồm:

1. Nhân viên mở yêu cầu từ ticket hoặc incident hợp lệ.
2. Hệ thống xác định resource, action, dữ liệu và thời gian cần thiết.
3. Policy kiểm tra vai trò, training status, conflict of interest và hạn mức.
4. Người duyệt độc lập xem lý do, phạm vi và tác động.
5. Hệ thống cấp quyền tạm thời hoặc token scoped.
6. Mọi request được kiểm tra lại theo scope và expiry.
7. Khi hoàn tất, quyền bị thu hồi hoặc tự hết hạn.
8. Audit và review sau khi sử dụng.

Không nên dùng approval một lần để cấp quyền rộng không thời hạn. Người duyệt không nên là chính người yêu cầu đối với hành động có tác động lớn. Có thể yêu cầu dual control cho hoàn tiền lớn, reset identity factor, thay đổi owner, export dữ liệu hàng loạt hoặc thao tác ảnh hưởng nhiều tenant.

## Break-glass và truy cập khẩn cấp

Break-glass là cơ chế truy cập đặc biệt khi quy trình bình thường không đáp ứng được sự cố nghiêm trọng. Nó cần tồn tại để duy trì khả năng ứng phó, nhưng dễ bị lạm dụng nếu credential dùng thường xuyên hoặc không có giám sát.

Kiểm soát nên có:

- Chỉ kích hoạt cho incident có mức độ và lý do rõ.
- Danh tính đặc biệt được bảo vệ bằng MFA mạnh và credential lưu an toàn.
- Quyền tối thiểu theo hệ thống/operation cần khôi phục.
- Thời hạn ngắn và tự động hết hiệu lực.
- Alert ngay khi được kích hoạt hoặc khi có thao tác đặc quyền.
- Ghi lại actor, approver, incident ID, lý do, resource và hành động.
- Không dùng break-glass để bỏ qua audit hoặc che giấu danh tính.
- Review độc lập sau sự cố; thay credential nếu đã dùng secret tĩnh.
- Diễn tập định kỳ và xác minh cơ chế hoạt động khi identity provider gặp sự cố.

Nếu break-glass không có audit trực tuyến do sự cố hạ tầng, cần ghi log cục bộ được bảo vệ và đồng bộ lại ngay khi hệ thống phục hồi. Không nên để tài khoản khẩn cấp trở thành tài khoản vận hành hàng ngày.

## Data minimization, masking và export

Support agent thường không cần xem toàn bộ dữ liệu khách hàng. Công cụ nên hiển thị dữ liệu tối thiểu để giải quyết case.

Ví dụ:

- Hiển thị vài ký tự cuối của email hoặc số điện thoại khi chỉ cần xác nhận record.
- Che PAN/payment identifier và không hiển thị CVV hoặc authentication secret.
- Ẩn access token, refresh token, password hash, recovery code và private key.
- Hiển thị trạng thái giao dịch thay vì toàn bộ payload thanh toán.
- Dùng log đã lọc và bỏ trường nhạy cảm.
- Tách quyền xem metadata khỏi quyền xem nội dung.

### Export controls

Export làm tăng nguy cơ dữ liệu rời khỏi môi trường kiểm soát. Cần:

- Chỉ cấp quyền export cho vai trò có nhu cầu.
- Giới hạn tenant, trường dữ liệu, số bản ghi và thời gian truy vấn.
- Yêu cầu ticket, purpose và approval theo mức nhạy cảm.
- Tạo file trong vùng lưu trữ riêng, mã hóa và giới hạn người nhận.
- Dùng link tải có thời hạn ngắn và xác thực lại khi tải.
- Watermark hoặc gắn metadata người xuất, thời gian và case nếu phù hợp.
- Ghi audit số lượng bản ghi, loại dữ liệu và kết quả export.
- Đặt retention tự động và xóa file sau thời hạn.
- Ngăn export token, secret hoặc dữ liệu không cần thiết.

Không gửi file export qua email cá nhân, ticket attachment công khai hoặc kênh không được phê duyệt. Nếu khách hàng cần bản sao dữ liệu của chính họ, ưu tiên quy trình self-service hoặc data subject request có xác minh riêng.

## Remote assistance và session security

Remote assistance có thể gồm chia sẻ màn hình, remote browser, điều khiển trình duyệt, log capture hoặc upload file. Công cụ cần kiểm soát cả phiên nhân viên lẫn phiên khách hàng.

Các yêu cầu:

- Khởi tạo phiên bằng ticket và consent rõ ràng.
- Dùng session ID ngẫu nhiên, thời hạn ngắn và liên kết với agent/customer.
- Chỉ cho phép điều khiển khi khách hàng chấp thuận riêng.
- Có indicator rõ khi đang chia sẻ hoặc điều khiển.
- Cho phép khách hàng dừng phiên ngay.
- Không thu thập password, MFA code hoặc nội dung clipboard nhạy cảm.
- Che trường password và payment data trong màn hình chia sẻ khi khả thi.
- Không lưu recording mặc định nếu không có nhu cầu và consent phù hợp.
- Nếu ghi recording, mã hóa, giới hạn người xem, retention và audit.
- Không cho phiên remote truy cập các tab, file hoặc hệ thống ngoài phạm vi hỗ trợ.
- Kết thúc phiên phải thu hồi token, đóng channel và xóa temporary artifact theo policy.

Remote assistance không nên được dùng để yêu cầu khách hàng cài phần mềm hoặc chạy lệnh không rõ nguồn. Agent cần hướng dẫn minh bạch, có thể dừng và ghi lại hành động được phép.

## Ticketing integration và social engineering

Ticket là nguồn ngữ cảnh hữu ích nhưng cũng là dữ liệu không tin cậy. Kẻ tấn công có thể gửi ticket giả, đính kèm file độc hại, đưa URL lừa đảo hoặc giả danh lãnh đạo để thúc ép agent.

Kiểm soát:

- Xác minh người yêu cầu qua kênh đã đăng ký trước khi thao tác account recovery hoặc financial action.
- Không coi nội dung ticket hoặc email là approval.
- Không mở attachment trực tiếp trên máy có quyền admin; dùng sandbox hoặc file scanning.
- Chặn macro/script và loại file không cần thiết.
- Kiểm tra URL, redirect và domain trước khi truy cập.
- Không chạy lệnh hoặc query do ticket cung cấp mà chưa review.
- Tách dữ liệu khách hàng khỏi lệnh vận hành; không tự động thực thi text từ ticket.
- Dùng workflow approval trong hệ thống tin cậy, không qua screenshot hoặc lời nhắn.
- Đào tạo agent nhận diện social engineering và quy trình xác minh độc lập.

Ticket content có thể chứa prompt, script hoặc yêu cầu thao tác nguy hiểm. Support tool không nên biến nội dung tự do thành lệnh trực tiếp đến production.

## Backend API và quyền thực thi

Support console chỉ là giao diện. Nếu backend API không kiểm tra quyền, attacker có thể gọi API trực tiếp hoặc thay tham số để vượt UI. Mỗi request cần xác minh:

- Nhân viên đang đăng nhập và session còn hiệu lực.
- Vai trò được phép thực hiện action.
- Ticket/case hợp lệ và nhân viên có quyền xử lý.
- Resource thuộc tenant/customer trong phạm vi.
- Action và field được phép thay đổi.
- Approval còn hiệu lực và đúng resource/action.
- JIT grant chưa hết hạn hoặc bị thu hồi.
- Mục đích và consent được đáp ứng nếu cần.
- Request có correlation ID để audit.

Ví dụ pseudocode:

~~~typescript
async function viewCustomerCase(ctx, customerId, caseId) {
  const agent = requireAuthenticatedEmployee(ctx);
  const auditContext = {
    actorId: agent.id,
    action: "customer.profile.read",
    customerId,
    caseId,
    requestId: ctx.requestId
  };

  try {
    const supportCase = await cases.get(caseId);
    if (!supportCase || supportCase.status === "closed") {
      throw new NotFoundError();
    }

    requireCaseAssignment(agent, supportCase);
    requireCustomerInCase(customerId, supportCase);
    requirePermission(agent, "customer.profile.read");
    requirePurposeRecorded(ctx, caseId);

    const customer = await customers.getScoped({
      customerId,
      tenantId: supportCase.tenantId
    });

    await audit.record({
      ...auditContext,
      tenantId: supportCase.tenantId,
      result: "allowed"
    });

    return maskSupportFields(customer);
  } catch (error) {
    if (isAuthorizationFailure(error) || error instanceof NotFoundError) {
      await audit.record({
        ...auditContext,
        result: "denied",
        denialCode: safePolicyErrorCode(error)
      });
    }
    throw error;
  }
}
~~~

Đây là ví dụ minh họa luồng kiểm tra ở backend. Middleware xác thực cần ghi nhận riêng các lần đăng nhập hoặc xác thực thất bại trước khi có employee identity. Các hàm kiểm tra lấy actor từ session đã xác thực, không từ body do browser gửi; truy vấn dữ liệu phải giới hạn tenant ở database/service layer; các quyết định cho phép và từ chối cần có audit. Chỉ ghi mã lỗi/policy code an toàn, không ghi payload hoặc dữ liệu nhạy cảm. Với thao tác đặc quyền, cần dùng audit sink bền vững và quy định rõ hành vi khi audit service không khả dụng. Không chỉ kiểm tra quyền ở frontend.

## Audit trail và phát hiện lạm dụng

Support tool cần ghi lại ai đã xem hoặc thay đổi dữ liệu, lý do, ticket, phạm vi và kết quả. Audit nên có khả năng chống sửa đổi và được gửi đến hệ thống giám sát độc lập.

Các trường hữu ích:

- Timestamp đồng bộ và request/correlation ID.
- Actor employee ID, role và authentication context.
- Customer/tenant/resource ID ở dạng được phép lưu.
- Ticket/case/incident ID và purpose.
- Action, field hoặc dữ liệu được truy cập.
- Approval ID, approver và thời gian hiệu lực.
- JIT grant/session ID và thời điểm hết hạn.
- Impersonation/delegated session ID và subject.
- Result, denial reason và error category.
- Source device/session, network context và support tool version.
- Export ID, số bản ghi, loại dữ liệu và người nhận.

Không ghi password, token, private key, MFA code hoặc payload nhạy cảm nguyên văn vào audit. Audit cần ghi đủ metadata để điều tra nhưng không tạo thêm kho dữ liệu nhạy cảm.

### Tín hiệu bất thường

- Một agent tra cứu số lượng khách hàng lớn hơn baseline.
- Truy cập khách hàng không liên quan đến ticket được phân công.
- Nhiều lần impersonation hoặc reset MFA trong thời gian ngắn.
- Export hàng loạt hoặc truy vấn ngoài giờ không có incident.
- Agent xem dữ liệu nhạy cảm nhưng không có ticket/purpose.
- Thay đổi role, approval hoặc support policy bất thường.
- Break-glass được kích hoạt nhiều lần hoặc ngoài incident.
- Một session support gọi API từ thiết bị hoặc mạng bất thường.
- Agent thực hiện thao tác tài chính vượt mẫu công việc thông thường.
- Có request backend bị từ chối liên tục do thử tenant/resource khác.

Alert cần kết hợp ngữ cảnh và tránh kết luận tự động chỉ từ một tín hiệu. Một agent xử lý chiến dịch support lớn có thể có lượng lookup tăng hợp lệ; hệ thống nên so sánh với ticket assignment, approval và kế hoạch đã biết.

## Thiết kế Support tool inventory

Mỗi công cụ hoặc chức năng nhạy cảm cần một bản ghi rõ owner, người dùng, dữ liệu, action và đường kết nối.

| Trường | Nội dung cần ghi |
|---|---|
| Tool ID | Định danh ổn định của support tool |
| Tool / function | Tên console, feature hoặc integration |
| Owner | Nhóm sản phẩm, security và vận hành |
| Users / roles | Agent, specialist, operator và admin role |
| Authentication | SSO, MFA, device policy và session lifetime |
| Backend services | API, database, CRM, billing, logs và admin systems |
| Data classification | Dữ liệu có thể xem, sửa, export hoặc truyền |
| Resource scope | Tenant, customer, ticket, region và environment |
| Actions | View, update, export, impersonate, reset, refund hoặc admin |
| Authorization | RBAC/ABAC, object scope, action scope và deny rule |
| Approval | Approver, threshold, dual control và workflow |
| Consent | Nội dung, thời điểm, phạm vi và bằng chứng đồng ý |
| JIT / break-glass | Grant, duration, expiry, activation và review |
| Session controls | Reauthentication, idle timeout, revoke và remote session |
| Integrations | Ticketing, SSO, secret manager, remote support và webhook |
| Audit / monitoring | Event fields, retention, alert và log protection |
| Export / retention | Data fields, destination, expiry và deletion |
| Lifecycle / evidence | Active/deprecated, review date, test và owner |

Không lưu token, secret, customer payload hoặc file export vào inventory. Dùng reference đến policy, workflow và hệ thống lưu trữ được bảo vệ. Nếu một tool có nhiều chức năng, ghi quyền theo từng chức năng nhạy cảm thay vì chỉ một mức role chung.

## Quy trình khám phá và đánh giá Support tool

### 1. Xác định phạm vi công cụ

Liệt kê support console, admin portal, CRM/ticket integration, remote assistance, export utility, feature flag console, diagnostics và break-glass tool. Xác định owner, môi trường, nhóm người dùng và hệ thống backend mà mỗi công cụ kết nối.

### 2. Lập bản đồ dữ liệu và hành động

Ghi dữ liệu agent có thể xem, sửa, export hoặc impersonate. Xác định hành động ảnh hưởng tài khoản, thanh toán, cấu hình, session, quyền hoặc nhiều tenant. Phân loại mức nhạy cảm và hậu quả nếu bị lạm dụng.

### 3. Xác minh danh tính và quyền

Kiểm tra SSO, MFA, device posture, session, role, group mapping, RBAC/ABAC và service identity. Xác minh quyền ở backend cho từng action/resource; tìm quyền dùng chung hoặc quyền không có owner.

### 4. Kiểm tra ticket, purpose và consent

Đối chiếu ticket assignment, trạng thái case, customer verification, purpose, consent và approval. Kiểm tra quyền có tự hết hạn khi ticket đóng hoặc agent chuyển nhóm không.

### 5. Đánh giá impersonation và privileged action

Kiểm tra view-as, delegated action, reset MFA, account recovery, refund, export, feature flag và break-glass. Xác minh actor/subject được ghi riêng, scope hẹp, thời hạn ngắn và approval độc lập.

### 6. Đánh giá tích hợp và data protection

Kiểm tra ticket attachment, webhook, remote session, log/trace, secret access, export file, storage, download link và retention. Xác minh dữ liệu nhạy cảm được masking và không đi vào log hoặc kênh không được phép.

### 7. Kiểm thử và quan sát

Dùng tài khoản nhân viên thử nghiệm, tenant giả lập và case không chứa dữ liệu thật. Kiểm tra truy cập chéo tenant, thao tác ngoài ticket, token hết hạn, approval thiếu, consent bị rút, export limit, session revoke và audit. Đối chiếu alert với hành vi thử nghiệm.

### 8. Ghi nhận, ưu tiên và cập nhật inventory

Ghi tool, function, role, data, action, resource scope, approval, consent, backend, audit, owner và mức ưu tiên. Theo dõi remediation và cập nhật khi thêm chức năng, tích hợp, role hoặc quyền mới.

## Ví dụ: hỗ trợ khách hàng không cần full impersonation

Một khách hàng báo rằng trang subscription hiển thị sai trạng thái. L1 agent cần kiểm tra thông tin cơ bản; nếu không giải quyết được, L2 specialist cần xem log đã lọc. Không cần agent đăng nhập như khách hàng hoặc lấy password.

Luồng được thiết kế:

1. Agent đăng nhập support console qua SSO và MFA.
2. Agent mở ticket đã được phân công cho đúng tenant.
3. Backend xác minh assignment, role và purpose.
4. L1 chỉ xem customer ID, subscription status và vài trường liên hệ đã masking.
5. Nếu cần, agent yêu cầu L2 access với phạm vi log và thời hạn cụ thể.
6. L2 specialist được duyệt quyền JIT chỉ đọc log đã redaction trong 30 phút.
7. Nếu cần tái hiện giao diện, agent mở read-only view-as với customer consent và indicator rõ.
8. Agent không thể đổi email, reset MFA, thêm payment method hoặc thực hiện refund từ view-as.
9. Mọi lần xem dữ liệu, cấp quyền, mở phiên và kết thúc phiên được audit.
10. Khi ticket đóng hoặc hết hạn, JIT grant và view-as session bị thu hồi.

| Tình huống | Kết quả mong đợi |
|---|---|
| Agent không được phân công mở ticket | Từ chối |
| Agent tra cứu tenant khác bằng cách sửa customer ID | Từ chối ở backend |
| L1 thử xem log nhạy cảm | Yêu cầu role/approval phù hợp |
| L2 JIT grant hết hạn | Request mới bị từ chối |
| Customer consent bị rút | View-as/remote session kết thúc |
| Agent thử reset MFA từ view-as | Từ chối vì action không thuộc scope |
| Export vượt giới hạn | Yêu cầu approval hoặc bị chặn |
| Break-glass được kích hoạt | Alert, audit và review sau sự cố |

Ví dụ cho thấy support có thể chẩn đoán vấn đề bằng dữ liệu tối thiểu và quyền theo case. Nếu cần thao tác có tác động, hãy dùng workflow riêng cho đúng action thay vì nâng toàn bộ phiên thành impersonation toàn quyền.

## Ưu tiên rủi ro Support tool

Các yếu tố nên dùng khi xếp hạng:

- Công cụ truy cập dữ liệu của nhiều tenant hoặc dữ liệu nhạy cảm.
- Nhân viên có thể reset MFA, đổi email, impersonate hoặc thực hiện giao dịch.
- Quyền được cấp theo role rộng, không có ticket/resource scope.
- Backend tin UI hoặc header do browser gửi mà không kiểm tra quyền.
- Export không giới hạn hoặc file không có expiry/retention.
- Không có audit cho view, impersonation, approval hoặc break-glass.
- Remote assistance không có consent/indicator hoặc không thể kết thúc phiên.
- Ticket attachment và URL không được xử lý như dữ liệu không tin cậy.
- Service account của support tool có quyền DBA/admin quá rộng.
- JIT grant không hết hạn hoặc người duyệt đồng thời là người yêu cầu.

| Mức ưu tiên | Dấu hiệu gợi ý | Hành động |
|---|---|---|
| Khẩn cấp | Tài khoản/support tool có thể truy cập hàng loạt dữ liệu hoặc thực hiện takeover/financial action ngoài quyền; audit không đủ | Giới hạn chức năng/identity liên quan theo quy trình ứng phó, thu hồi session và điều tra |
| Cao | Quyền rộng, impersonation toàn quyền, export không kiểm soát hoặc backend thiếu resource authorization | Tách action, giới hạn scope, thêm approval và audit |
| Trung bình | Masking, consent, retention, alert hoặc review quyền chưa đầy đủ | Hoàn thiện theo kế hoạch và xác minh bằng test |
| Thấp | Tool có owner, quyền theo case, JIT, consent và audit đầy đủ | Duy trì rà soát định kỳ |

Đây là khung tham khảo. Mức ưu tiên thực tế cần dựa trên dữ liệu, hành động có thể thực hiện, số tenant bị ảnh hưởng, khả năng phát hiện và bằng chứng lạm dụng.

## Kiểm thử và xác minh sau khắc phục

Kiểm thử cần chứng minh support agent chỉ truy cập và thực hiện đúng phạm vi:

- Nhân viên không có role không thể đăng nhập hoặc gọi backend API.
- Agent chỉ xem customer/resource thuộc ticket được phân công.
- Sửa customer ID, tenant ID, case ID hoặc action không vượt authorization.
- Quyền view không tự cấp quyền update, export hoặc impersonate.
- JIT grant hết hạn và bị thu hồi đúng thời điểm.
- Approval phải đến từ người có quyền độc lập và đúng resource/action.
- Customer consent được ghi nhận, có scope và có thể kết thúc phiên khi phù hợp.
- Impersonation giữ riêng actor nhân viên và subject khách hàng trong audit.
- View-as không thể reset MFA, đổi email, refund hoặc thao tác ngoài scope.
- Export bị giới hạn trường, số lượng, tenant, người nhận và thời hạn.
- Remote session có indicator, timeout, revoke và không thu thập credential.
- Ticket attachment/URL được xử lý như dữ liệu không tin cậy.
- Break-glass tạo alert, có expiry và review sau sử dụng.
- Secret của support backend không được log hoặc dùng chung không cần thiết.
- Audit ghi cả allowed và denied action mà không lưu payload nhạy cảm.
- Alert phát hiện lookup/export/impersonation bất thường theo baseline.

Dùng nhân viên thử nghiệm, case giả lập và dữ liệu tổng hợp. Không thử truy cập dữ liệu khách hàng thật ngoài phạm vi, không impersonate tài khoản thật khi chưa có consent và phê duyệt, và không tạo refund/reset MFA thật để chứng minh kiểm soát.

## Duy trì Support tool inventory theo vòng đời

Support surface thay đổi khi thêm chức năng, nhóm nhân viên, integration hoặc quyền backend. Cần cập nhật inventory khi:

- Thêm support console, admin page, API hoặc remote assistance feature.
- Thêm role, group mapping, service account hoặc backend integration.
- Thêm trường dữ liệu có thể xem, sửa hoặc export.
- Thay quy trình account recovery, MFA reset, impersonation hoặc delegated action.
- Thay ticket assignment, approval threshold hoặc consent wording.
- Thay JIT duration, session lifetime, break-glass hoặc revocation.
- Thay log, trace, export destination, retention hoặc masking.
- Thay quyền database/cloud của support backend.
- Phát hiện social engineering, unauthorized lookup, export hoặc abuse.

Đưa review quyền support vào onboarding/offboarding và chuyển nhóm nhân viên. Rà soát định kỳ role không dùng, grant quá hạn, tool không owner và service account có quyền rộng. Khi ngừng tool, thu hồi identity, session, token, webhook, API key và network path; xử lý file export và recording theo retention.

Các chỉ số hữu ích gồm tỷ lệ support action gắn ticket, tỷ lệ role được review, số JIT grant hết hạn đúng hạn, số impersonation session, số export theo role, số lần truy cập ngoài assignment, thời gian thu hồi session sau offboarding, số break-glass activation và tỷ lệ audit event đầy đủ.

## Những nhầm lẫn thường gặp

- **Support agent là nhân viên nên mặc nhiên đáng tin.** Tài khoản nhân viên có thể bị chiếm hoặc bị social engineering; từng action vẫn cần authorization.
- **Có ticket ID là đủ lý do truy cập.** Ticket phải hợp lệ, liên quan resource, được phân công và phù hợp action.
- **SSO/MFA giải quyết toàn bộ bảo mật support tool.** Chúng xác minh đăng nhập; không thay thế quyền theo tenant, case và hành động.
- **Impersonation chỉ để xem giao diện.** Một số implementation có thể tạo side effect như người dùng; cần read-only hoặc delegated scope.
- **Consent cho xem màn hình đồng nghĩa cho phép export dữ liệu.** Consent phải cụ thể theo hoạt động và thời hạn.
- **Ẩn nút trên UI là đủ.** Backend API phải tự kiểm tra role, resource, ticket, approval và expiry.
- **Audit chỉ cần ghi thay đổi.** Việc xem dữ liệu, export, impersonation và truy cập bị từ chối cũng có thể quan trọng.
- **Break-glass có thể dùng thường xuyên vì tiện.** Nó là đường khẩn cấp, cần expiry, alert và review.
- **Support log không nhạy cảm.** Log/trace có thể chứa token, thông tin cá nhân, nội dung ticket và topology.
- **Export là chức năng báo cáo thông thường.** File export tạo bản sao dữ liệu ngoài môi trường kiểm soát và cần expiry/retention.
- **Remote assistance không cần indicator nếu khách hàng đã mở ticket.** Khách hàng cần biết khi nào phiên được chia sẻ/điều khiển và có thể kết thúc.
- **Ticket content là chỉ thị tin cậy.** Attachment, URL và nội dung tự do phải được xử lý như input không tin cậy.

## Tự kiểm tra

1. Support tool khác admin console thông thường ở những bề mặt truy cập và dữ liệu nào?
2. Vì sao SSO/MFA không thay thế authorization theo ticket và tenant?
3. Phân biệt read-only view-as, assisted session, delegated action và full impersonation.
4. Ticket-scoped access cần xác minh những thuộc tính nào?
5. Customer consent cần cụ thể và có thời hạn ra sao?
6. JIT access và dual control giúp giảm rủi ro thao tác nhạy cảm như thế nào?
7. Break-glass cần có những kiểm soát và review nào?
8. Export và remote assistance tạo ra rủi ro dữ liệu nào?
9. Backend API cần kiểm tra những điều kiện gì ở mỗi request?
10. Những sự kiện nào cần được ghi audit và dùng để phát hiện lạm dụng?

## Kết luận

Support tool tập trung khả năng truy cập dữ liệu và thao tác vận hành của nhiều hệ thống, vì vậy có thể trở thành đường tấn công có tác động lớn nếu quyền quá rộng hoặc thiếu truy vết. Quản lý an toàn cần xác minh nhân viên, giới hạn quyền theo ticket/tenant/action, dùng JIT và approval cho thao tác nhạy cảm, kiểm soát consent và impersonation, giảm thiểu dữ liệu hiển thị, bảo vệ export/remote session và ghi audit độc lập. Khi support tool được kiểm kê cùng backend API, identity, integration và vòng đời nhân viên, tổ chức có thể giải quyết vấn đề khách hàng mà vẫn giữ được ranh giới truy cập rõ ràng.
