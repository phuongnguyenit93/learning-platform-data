# Registration endpoint

## Mục tiêu bài học

Sau bài này, bạn có thể nhận diện các endpoint tạo danh tính và đăng ký tài khoản trong bề mặt tấn công, phân biệt đăng ký tự phục vụ, lời mời, đăng ký qua SSO và provisioning từ hệ thống khác, đồng thời đánh giá cách xác minh danh tính, cấp quyền ban đầu và gắn tài khoản với tenant. Bạn cũng sẽ biết cách giảm lạm dụng tự động, tránh lộ thông tin tài khoản, bảo vệ token xác minh, theo dõi vòng đời đăng ký và kiểm thử quy trình trong phạm vi được phê duyệt.

## 1. Registration endpoint là gì?

**Registration endpoint** là giao diện hoặc API tiếp nhận yêu cầu tạo danh tính, tài khoản, hồ sơ người dùng hoặc liên kết người dùng với một tổ chức. Endpoint có thể phục vụ biểu mẫu đăng ký trên website, ứng dụng di động, lời mời tham gia tenant, đăng ký qua nhà cung cấp danh tính hoặc quy trình provisioning tự động.

Ví dụ các endpoint và luồng liên quan:

- Đăng ký tài khoản mới, chẳng hạn `POST /register` hoặc `POST /api/users`.
- Bắt đầu xác minh email hoặc số điện thoại.
- Xác nhận địa chỉ email, số điện thoại hoặc lời mời tham gia tổ chức.
- Chấp nhận lời mời, tạo membership hoặc hoàn tất hồ sơ.
- Đăng ký hoặc liên kết tài khoản qua OpenID Connect/SAML SSO.
- Tạo tài khoản theo cơ chế Just-in-Time (JIT) khi người dùng đăng nhập SSO lần đầu.
- Provisioning hoặc đồng bộ danh tính từ hệ thống quản lý người dùng, ví dụ SCIM.
- Tạo tài khoản dịch vụ hoặc workload identity qua quy trình quản trị.

Một luồng đăng ký có thể gồm nhiều endpoint, dịch vụ và hệ thống phụ thuộc: giao diện client, API gateway, identity service, email/SMS provider, identity provider, tenant service, database và hệ thống chống gian lận. Mỗi điểm chuyển tiếp có thể tạo rủi ro riêng.

Đăng ký là một thao tác bảo mật quan trọng vì nó tạo ra một danh tính mới và thường cấp quyền truy cập ban đầu. Nếu quy trình cho phép người gửi tự chọn role, tenant hoặc trạng thái xác minh, một lỗi có thể dẫn đến tài khoản giả mạo, chiếm quyền hoặc truy cập dữ liệu của tổ chức khác.

## 2. Các mô hình đăng ký và ranh giới tin cậy

Không phải mọi ứng dụng đều mở đăng ký công khai. Cần xác định mô hình thực tế vì mỗi mô hình có giả định và kiểm soát khác nhau.

| Mô hình | Cách hoạt động | Rủi ro cần chú ý |
|---|---|---|
| Self-service registration | Người dùng tự gửi thông tin để tạo tài khoản | Bot, spam, giả mạo email, enumeration và cấp quyền quá rộng |
| Invitation-based registration | Người có quyền gửi lời mời, người nhận chấp nhận để tham gia | Token bị lộ, lời mời sai tenant/role, lời mời bị dùng lại |
| Enterprise SSO / JIT | Tài khoản được tạo khi người dùng đăng nhập qua IdP doanh nghiệp | Trust sai issuer, account linking sai, claim hoặc group mapping quá rộng |
| Admin-provisioned | Quản trị viên hoặc bộ phận vận hành tạo tài khoản | Lạm dụng quyền quản trị, thiếu phê duyệt và audit trail |
| SCIM / automated provisioning | Hệ thống nguồn tạo, cập nhật hoặc vô hiệu hóa danh tính qua API | Token provisioning bị lộ, mapping sai và đồng bộ quyền không nhất quán |
| Service/workload identity | Quy trình kỹ thuật tạo danh tính cho ứng dụng hoặc workload | Secret dài hạn, danh tính không owner và quyền vượt nhu cầu |

Ranh giới tin cậy thường xuất hiện khi dữ liệu đăng ký đi từ người dùng đến identity service, khi một email hoặc số điện thoại được xác minh, khi lời mời được đổi thành membership, hoặc khi claim từ IdP bên ngoài được dùng để tạo tài khoản nội bộ.

Không nên coi email đã xác minh là bằng chứng đầy đủ về danh tính ngoài đời thực. Việc xác minh email chủ yếu chứng minh người đăng ký có khả năng nhận thông điệp tại địa chỉ đó ở thời điểm xác minh. Với dịch vụ có yêu cầu danh tính hoặc độ tin cậy cao, cần xác định mức identity proofing phù hợp với rủi ro và mục đích nghiệp vụ.

## 3. Vòng đời đăng ký và các điểm kiểm soát

Một quy trình tự đăng ký thường có các bước: nhận yêu cầu, kiểm tra dữ liệu, tạo bản ghi chờ xác minh, gửi thông điệp xác minh, xác nhận quyền kiểm soát kênh liên lạc, hoàn tất tài khoản và cấp quyền ban đầu.

```mermaid
flowchart TD
    A[Người dùng gửi yêu cầu đăng ký] --> B[Validate input và chống lạm dụng]
    B --> C{Yêu cầu hợp lệ?}
    C -->|Không| X[Từ chối hoặc phản hồi chung]
    C -->|Có| D[Tạo registration pending]
    D --> E[Tạo token xác minh]
    E --> F[Gửi email/SMS]
    F --> G[Người dùng xác nhận]
    G --> H[Kiểm tra token, mục đích và thời hạn]
    H --> I{Token hợp lệ?}
    I -->|Không| Y[Từ chối và ghi nhận]
    I -->|Có| J[Hoàn tất tài khoản và cấp quyền tối thiểu]
    J --> K[Audit, thông báo và giám sát]
```

Ở mỗi bước, hãy xác định:

- Chủ thể gửi request và cách xác minh danh tính của họ.
- Dữ liệu được nhận, lưu trữ hoặc gửi sang bên thứ ba.
- Trạng thái tài khoản trước và sau thao tác.
- Quyền hoặc membership được tạo ra.
- Token, mã xác minh hoặc bí mật được phát hành.
- Điều kiện thất bại, retry, hết hạn và thu hồi.
- Sự kiện nào được ghi log và ai chịu trách nhiệm.

Không phải mọi hệ thống đều cần xác minh email trước khi tạo bản ghi tài khoản. Tuy nhiên, trạng thái `pending`, `verified`, `active`, `suspended` và `disabled` cần được phân biệt rõ; quyền truy cập phải phụ thuộc vào trạng thái và chính sách đã được xác nhận.

## 4. Các rủi ro chính của registration endpoint

### 4.1. Account enumeration

Account enumeration xảy ra khi phản hồi đăng ký tiết lộ địa chỉ email hoặc tên người dùng đã tồn tại hay chưa. Ví dụ, endpoint trả “email đã được đăng ký” cho một địa chỉ có tài khoản và “đăng ký thành công” cho địa chỉ chưa tồn tại. Kẻ tấn công có thể dùng khác biệt này để xây dựng danh sách tài khoản.

Tín hiệu lộ thông tin không chỉ nằm ở nội dung response. Status code, kích thước response, thời gian xử lý, hành vi gửi email hoặc khác biệt ở bước tiếp theo cũng có thể làm lộ trạng thái tài khoản.

Biện pháp giảm thiểu:

- Dùng phản hồi chung, chẳng hạn thông báo rằng nếu thông tin đủ điều kiện thì hướng dẫn tiếp theo sẽ được gửi.
- Giữ hành vi và thời gian phản hồi tương đối nhất quán khi có thể.
- Không xác nhận công khai email có tài khoản trong các luồng đăng ký, khôi phục hoặc mời tham gia.
- Giới hạn tần suất kiểm tra và theo dõi hành vi thử nhiều địa chỉ.
- Cung cấp hướng dẫn riêng cho người dùng qua kênh đã xác minh.

Không phải mọi sản phẩm đều cần che hoàn toàn trạng thái tài khoản trong mọi trường hợp. Quyết định cần cân bằng quyền riêng tư, khả năng sử dụng và rủi ro; nếu cần tiết lộ, hãy xác định rõ đối tượng được phép nhận thông tin và kênh phù hợp.

### 4.2. Automated signup, spam và resource abuse

Bot có thể tạo hàng loạt tài khoản để gửi spam, lạm dụng trial, chiếm tài nguyên, phát tán nội dung hoặc làm tăng chi phí email/SMS. Một endpoint đăng ký công khai có thể trở thành nguồn tiêu thụ CPU, database, mã xác minh và quota của nhà cung cấp.

Các kiểm soát thường dùng:

- Rate limit theo nhiều tín hiệu như IP, subnet, device/session, địa chỉ liên hệ và tenant.
- Giới hạn số lần gửi lại email/SMS, thời gian chờ và ngân sách theo khoảng thời gian.
- Phát hiện mẫu đăng ký bất thường, tốc độ cao hoặc nhiều tài khoản có đặc điểm giống nhau.
- Dùng CAPTCHA hoặc cơ chế kiểm tra tương tác theo rủi ro, có phương án tiếp cận thay thế.
- Xác minh email/số điện thoại trước khi cấp quyền có giá trị hoặc cho phép sử dụng trial.
- Áp dụng quota cho tài nguyên miễn phí và theo dõi chi phí từ nhà cung cấp.
- Có cơ chế chặn, trì hoãn hoặc review thủ công khi tín hiệu rủi ro cao.

Rate limit chỉ theo IP có thể ảnh hưởng người dùng chung mạng hoặc không hiệu quả với bot phân tán. Kết hợp nhiều tín hiệu và điều chỉnh theo ngữ cảnh giúp giảm cả lạm dụng lẫn false positive. CAPTCHA là một lớp hỗ trợ, không thay thế rate limit, xác minh danh tính hoặc kiểm soát nghiệp vụ.

### 4.3. Verification bypass và token bị lạm dụng

Email hoặc SMS verification giúp chứng minh quyền kiểm soát một kênh liên lạc. Nếu token yếu, có thể đoán, dùng lại hoặc không gắn với đúng mục đích, người khác có thể xác minh thay chủ tài khoản hoặc chấp nhận lời mời ngoài dự kiến.

Token xác minh cần:

- Được tạo bằng nguồn ngẫu nhiên mật mã với entropy phù hợp.
- Gắn với đúng tài khoản hoặc yêu cầu đăng ký, đúng kênh và đúng mục đích.
- Có thời hạn ngắn và được dùng một lần.
- Được lưu dưới dạng hash hoặc cơ chế bảo vệ tương đương khi phù hợp.
- Bị vô hiệu hóa sau khi sử dụng, hết hạn, đổi địa chỉ liên lạc hoặc yêu cầu mới thay thế.
- Được kiểm tra và tiêu thụ nguyên tử để tránh hai request đồng thời cùng sử dụng token.
- Không bị ghi nguyên dạng vào log, analytics hoặc hệ thống theo dõi bên thứ ba.

Đường dẫn xác minh thường chứa token trong URL. Cần hạn chế rò rỉ qua access log, browser history, referrer và script bên thứ ba. Một cách triển khai là đổi token lấy trạng thái xác minh ở endpoint chuyên biệt rồi chuyển hướng sang URL sạch; trang xác minh không nên tải analytics hoặc tài nguyên bên thứ ba trước khi xử lý token.

Một số hệ thống email security tự động mở hoặc kiểm tra liên kết. Vì vậy, cần thiết kế bước xác nhận sao cho việc prefetch không vô tình hoàn tất thao tác nhạy cảm hoặc tiêu thụ lời mời trước khi người dùng thực sự chấp nhận. Có thể hiển thị trang xác nhận và yêu cầu thao tác rõ ràng trước khi hoàn tất membership hoặc hành động có tác động.

### 4.4. Mass assignment và tự cấp quyền

Mass assignment xảy ra khi backend gán trực tiếp nhiều trường từ request vào model hoặc bản ghi mà không giới hạn trường được phép. Nếu client có thể gửi `role`, `isAdmin`, `emailVerified`, `tenantId`, `accountStatus` hoặc `billingPlan`, họ có thể tác động đến thuộc tính chỉ server hoặc quản trị viên được phép quyết định.

Biện pháp bảo vệ:

- Dùng allowlist các trường đầu vào được phép cho từng endpoint.
- Tạo role, trạng thái xác minh, trạng thái tài khoản và quyền quản trị ở phía server theo policy.
- Lấy tenant từ lời mời đã được xác minh hoặc context đáng tin cậy, không tin giá trị tùy ý từ body.
- Kiểm tra quyền của người mời khi tạo membership hoặc lời mời.
- Tách DTO/input model khỏi database entity để tránh gán hàng loạt.
- Ghi audit khi role, tenant hoặc trạng thái tài khoản được thay đổi.

Tài khoản mới nên nhận quyền tối thiểu phù hợp với mô hình sản phẩm. Không cấp role quản trị hoặc quyền toàn tenant chỉ vì người dùng tự chọn loại tài khoản trong biểu mẫu.

### 4.5. Invitation abuse và tenant confusion

Lời mời có thể tạo membership trong một tổ chức hoặc tenant. Nếu token không ràng buộc với tenant, người nhận, role và người mời, có thể xảy ra chấp nhận lời mời sai tổ chức hoặc nhận quyền ngoài dự kiến.

Lời mời nên được gắn với:

- Tenant hoặc tổ chức đích.
- Địa chỉ người nhận hoặc danh tính cụ thể theo chính sách.
- Role và phạm vi quyền đã được người mời có thẩm quyền chọn.
- Người gửi lời mời và quyền của họ tại thời điểm tạo.
- Thời hạn, trạng thái và mã định danh dùng một lần.
- Điều kiện hủy, thay thế hoặc thu hồi.

Khi chấp nhận, server phải lấy tenant và role từ bản ghi invitation đã xác minh, kiểm tra lời mời còn hiệu lực và người nhận đáp ứng điều kiện. Không tin tenant ID hoặc role được gửi lại từ client. Với email được chuyển tiếp, cần quyết định lời mời có được phép dùng bởi người khác hay phải ràng buộc với đúng địa chỉ nhận.

### 4.6. SSO và account linking sai

Đăng ký qua SSO có thể tạo tài khoản tự động khi người dùng đăng nhập lần đầu. Rủi ro xuất hiện nếu ứng dụng tin claim không đúng issuer, không kiểm tra audience, state hoặc nonce, hoặc tự động liên kết tài khoản chỉ dựa trên email chưa được xác minh.

Với OpenID Connect, cần xác minh chữ ký token, issuer, audience, thời hạn, nonce và các claim theo flow. Định danh ổn định của người dùng thường cần gắn với cặp issuer và subject (`iss` + `sub`) theo chính sách. Nếu liên kết với tài khoản hiện có, cần xác minh quyền kiểm soát cả hai danh tính và có quy trình rõ ràng; không tự động gộp chỉ vì hai profile có cùng chuỗi email.

Group hoặc role claim từ IdP cần được ánh xạ theo allowlist và kiểm tra nguồn phát hành. Một group name do IdP bên ngoài cung cấp không tự động tương đương role quản trị nội bộ.

### 4.7. Race condition, replay và đăng ký trùng

Hai request đồng thời có thể cùng vượt qua kiểm tra “email chưa tồn tại” rồi tạo hai bản ghi. Một token có thể được gửi đồng thời đến nhiều request nếu trạng thái sử dụng không được cập nhật nguyên tử. Request lặp có thể gửi nhiều email hoặc tạo nhiều membership.

Hãy dùng ràng buộc unique ở database cho định danh cần duy nhất, transaction hoặc thao tác nguyên tử cho việc tiêu thụ token, idempotency key khi phù hợp và xử lý retry có kiểm soát. Không dựa riêng vào bước kiểm tra trước khi ghi vì trạng thái có thể thay đổi giữa lúc kiểm tra và lúc tạo bản ghi.

## 5. Thiết kế dữ liệu và trạng thái tài khoản

Đăng ký nên tạo ra trạng thái rõ ràng thay vì coi mọi request thành công là tài khoản hoạt động hoàn chỉnh.

Ví dụ các trạng thái:

| Trạng thái | Ý nghĩa | Quyền phù hợp |
|---|---|---|
| Pending | Đã nhận yêu cầu nhưng chưa hoàn tất xác minh | Không truy cập chức năng cần danh tính đã xác minh |
| Verified | Đã xác minh kênh hoặc bước proofing được yêu cầu | Chỉ cấp quyền theo policy tiếp theo |
| Active | Tài khoản đủ điều kiện sử dụng | Quyền tối thiểu theo role và tenant |
| Invited | Có lời mời đang chờ người nhận chấp nhận | Chưa có membership hoạt động |
| Suspended | Tạm dừng do policy hoặc điều tra | Không cho phép đăng nhập hoặc thao tác theo chính sách |
| Disabled | Đã vô hiệu hóa | Không cấp phiên hoặc quyền mới |
| Deleted/retired | Đã xử lý theo chính sách vòng đời | Không thể tái sử dụng danh tính theo cách gây nhầm lẫn |

Trạng thái cần được chuyển đổi bằng hành động được phép và ghi audit. Ví dụ, người dùng không thể tự gửi `emailVerified: true` hoặc `status: active` để bỏ qua quy trình. Cần xác định riêng trạng thái tài khoản, trạng thái địa chỉ liên lạc, trạng thái membership và trạng thái identity proofing; chúng có thể khác nhau.

## 6. Quyền riêng tư và giảm thiểu dữ liệu đăng ký

Biểu mẫu đăng ký thường thu thập email, tên, số điện thoại, tổ chức, quốc gia hoặc thông tin phục vụ xác minh. Thu thập quá nhiều dữ liệu làm tăng tác động khi database, log hoặc nhà cung cấp bị xâm phạm.

Nguyên tắc cần áp dụng:

- Chỉ thu thập trường cần thiết cho mục đích tạo tài khoản và yêu cầu pháp lý/nghiệp vụ đã xác định.
- Nêu rõ mục đích, thời hạn lưu giữ và cách người dùng quản lý dữ liệu.
- Không yêu cầu thông tin nhạy cảm nếu không có nhu cầu và cơ sở phù hợp.
- Bảo vệ dữ liệu trong truyền tải, lưu trữ, backup và log.
- Không gửi toàn bộ dữ liệu đăng ký đến analytics hoặc công cụ bên thứ ba nếu không cần.
- Có quy trình xóa hoặc ẩn danh bản đăng ký bỏ dở theo chính sách.
- Giới hạn người và service account có thể đọc dữ liệu đăng ký.

Thông báo lỗi cần hữu ích nhưng không tiết lộ dữ liệu của tài khoản khác. Log nên ghi event ID, kết quả, nguồn và correlation ID; tránh ghi mật khẩu, token xác minh, session cookie hoặc nội dung thông tin cá nhân không cần thiết.

## 7. Kiểm kê registration endpoint

Mỗi luồng tạo danh tính nên được ghi nhận như một tài sản trong identity attack surface inventory.

Các trường cần có:

| Trường | Mục đích |
|---|---|
| Endpoint/Flow ID | Định danh ổn định của luồng đăng ký |
| URL và method | Địa chỉ, HTTP method hoặc giao thức |
| Registration model | Self-service, invitation, SSO/JIT, admin, SCIM hoặc workload |
| Exposure | Internet, partner, internal hoặc privileged |
| Accepted identity attributes | Email, phone, issuer/subject, group hoặc device identity |
| Verification/proofing | Cách xác minh kênh hoặc danh tính |
| Account state transitions | Các trạng thái và điều kiện chuyển đổi |
| Initial roles/tenant | Quy tắc cấp quyền và gắn tổ chức ban đầu |
| Token lifecycle | Loại token, expiry, one-time use, revoke và storage |
| Abuse controls | Rate limit, quota, CAPTCHA/risk checks và review |
| Dependencies | Email/SMS, IdP, tenant service, database và fraud service |
| Owner | Nhóm sở hữu identity flow và dữ liệu |
| Logging/alerts | Sự kiện được ghi và cảnh báo |
| Last verified | Thời điểm và bằng chứng xác minh gần nhất |

Ví dụ bản ghi minh họa:

```yaml
flow_id: ID-SELF-SIGNUP-01
endpoint: /api/v1/registration
method: POST
registration_model: self_service
exposure: internet
verification: email_one_time_token
initial_state: pending
activation_condition: verified_email_and_policy_check
initial_role: customer
tenant_assignment: server_controlled
token_policy:
  single_use: true
  short_lived: true
  stored_as_hash: true
abuse_controls:
  rate_limit: enabled
  resend_cooldown: enabled
  risk_review: enabled
dependencies:
  - identity-service
  - email-provider
owner: identity-platform-team
last_verified: 2026-11-15
```

Đây là ví dụ cấu trúc. Không lưu token thực, password, session hoặc dữ liệu cá nhân thật trong inventory.

## 8. Kiểm thử registration endpoint có kiểm soát

Kiểm thử cần xác định rõ domain, endpoint, môi trường, loại tài khoản thử nghiệm, tenant, provider email/SMS giả lập, giới hạn tốc độ và thao tác được phép. Không gửi hàng loạt email/SMS đến người thật, không tạo tài khoản rác trên production và không sử dụng danh sách địa chỉ cá nhân ngoài phạm vi.

Một quy trình kiểm tra an toàn:

1. **Xác nhận scope:** kiểm tra endpoint, môi trường, owner, test accounts và dữ liệu thử nghiệm.
2. **Lập sơ đồ luồng:** xác định request, validation, token, email/SMS, verification callback, account state và role assignment.
3. **Kiểm tra input:** xác minh server chỉ nhận trường được phép, giới hạn kích thước và kiểm tra định dạng/giá trị.
4. **Kiểm tra enumeration:** so sánh response cho địa chỉ thử nghiệm mới và đã tồn tại, gồm status, nội dung và hành vi gửi thông báo.
5. **Kiểm tra token:** xác minh token hết hạn, dùng lại, sai mục đích, sai tài khoản và request đồng thời đều bị xử lý an toàn.
6. **Kiểm tra quyền ban đầu:** thử các giá trị role/tenant/status không được phép bằng dữ liệu thử nghiệm và xác nhận server bỏ qua hoặc từ chối.
7. **Kiểm tra invitation/SSO:** xác minh tenant, người nhận, issuer, audience, state, nonce và mapping role trong kịch bản được phép.
8. **Kiểm tra abuse controls:** đánh giá rate limit, cooldown, quota và phản ứng với mẫu đăng ký thử nghiệm có kiểm soát.
9. **Kiểm tra audit:** xác nhận sự kiện được ghi đúng và không lưu token hoặc dữ liệu nhạy cảm nguyên dạng.
10. **Retest:** xác minh thay đổi khắc phục và cập nhật inventory, owner, bằng chứng.

Ưu tiên xác minh bằng cấu hình, code review, test harness và sandbox email/SMS. Nếu cần kiểm tra runtime, dùng số lượng nhỏ tài khoản thử nghiệm và dừng theo ngưỡng đã thống nhất. Không thử credential của người khác, không chiếm tài khoản thật và không tạo tải gây ảnh hưởng dịch vụ.

## 9. Phát hiện, giám sát và ứng phó lạm dụng

Các sự kiện đáng theo dõi gồm:

- Tăng đột biến số yêu cầu đăng ký hoặc xác minh.
- Nhiều địa chỉ liên hệ được gửi từ cùng IP, thiết bị hoặc mẫu hành vi.
- Nhiều lần gửi lại email/SMS hoặc chi phí nhà cung cấp tăng bất thường.
- Token xác minh hết hạn, sai, bị replay hoặc được sử dụng từ ngữ cảnh bất thường.
- Tài khoản được tạo với role, tenant hoặc thuộc tính không theo policy.
- Nhiều invitation được tạo hoặc chấp nhận trong thời gian ngắn.
- Thay đổi bất thường trong mapping group/role từ IdP.
- Tạo tài khoản dịch vụ hoặc workload identity ngoài quy trình được phê duyệt.
- Nhiều registration pending không hoàn tất hoặc tài khoản mới có hành vi lạm dụng.

Khi phát hiện, cần xác định phạm vi tài khoản và tenant bị ảnh hưởng, dừng hoặc giới hạn luồng tạo tài khoản nếu cần, thu hồi token/lời mời liên quan, vô hiệu hóa tài khoản rủi ro theo quy trình, bảo toàn log và điều tra nguồn gốc. Nếu nghi ngờ token hoặc credential của IdP/provisioning bị lộ, cần phối hợp owner xoay vòng hoặc thu hồi và rà soát các tài khoản đã được tạo trong thời gian rủi ro.

Không nên chỉ dựa vào số lượng đăng ký để khóa người dùng. Kết hợp nhiều tín hiệu, áp dụng step-up verification khi cần và có quy trình xử lý false positive để tránh chặn nhầm người dùng hợp lệ.

## 10. Ví dụ: đăng ký khách hàng và lời mời nhân viên

Giả sử một nền tảng SaaS hỗ trợ hai luồng: khách hàng tự đăng ký và quản trị viên mời nhân viên vào tenant.

**Luồng khách hàng:** người dùng gửi email và mật khẩu; server kiểm tra input, tạo bản ghi `pending`, gửi email xác minh và chỉ kích hoạt tài khoản sau khi token hợp lệ. Tài khoản mới nhận role `customer` mặc định. Tenant được tạo theo quy tắc server hoặc gắn theo quy trình đã xác minh; client không thể tự đặt role quản trị.

**Luồng lời mời:** quản trị viên có quyền mời người dùng vào tenant cụ thể và chọn một role trong tập quyền họ được phép cấp. Server lưu tenant, email người nhận, role, người mời, thời hạn và trạng thái token. Khi người nhận chấp nhận, server xác minh token còn hiệu lực, đúng người nhận theo chính sách và người mời vẫn có quyền cần thiết. Membership được tạo từ bản ghi invitation, không lấy role hoặc tenant từ request chấp nhận.

Nhóm bảo mật kiểm tra bằng hai tenant thử nghiệm. Họ xác nhận lời mời tenant A không thể tạo membership tenant B, role không thể bị thay đổi ở request chấp nhận, token chỉ dùng một lần và việc gửi lại không làm phát sinh nhiều membership. Với đăng ký khách hàng, phản hồi cho email mới và email đã tồn tại không tiết lộ trạng thái tài khoản ngoài chính sách đã định.

## 11. Theo dõi thay đổi và quản lý vòng đời

Registration flow thay đổi khi thêm phương thức đăng nhập, đổi email provider, thay đổi chính sách tenant, thêm role, tích hợp IdP hoặc cập nhật yêu cầu proofing. Những thay đổi này cần được review như thay đổi bề mặt tấn công danh tính.

Nên theo dõi:

- Endpoint hoặc phương thức đăng ký mới.
- Trường dữ liệu mới được thu thập hoặc gửi cho bên thứ ba.
- Thay đổi token format, expiry, one-time use hoặc verification flow.
- Thay đổi role mặc định, tenant assignment hoặc quyền của người mời.
- Thay đổi IdP, issuer, audience, group claim hoặc account linking.
- Thay đổi rate limit, CAPTCHA, quota và risk scoring.
- Thay đổi trạng thái tài khoản hoặc điều kiện kích hoạt.
- Thay đổi SCIM scope, provisioning token và quyền service account.
- Thay đổi chính sách retention, xóa tài khoản và xử lý đăng ký bỏ dở.

Có thể đưa schema/API diff, policy diff và kiểm tra mapping role vào CI/CD. Mọi thay đổi ảnh hưởng đến quyền ban đầu, tenant hoặc cách xác minh nên có owner và bằng chứng phê duyệt. Khi ngừng một phương thức đăng ký, cần vô hiệu hóa endpoint, thu hồi token và credential liên quan, cập nhật tài liệu và xử lý các lời mời hoặc bản ghi pending còn tồn tại.

Một số chỉ số có thể theo dõi:

- Tỷ lệ registration flow có owner, threat model và policy được ghi nhận.
- Số tài khoản pending quá hạn hoặc không hoàn tất.
- Tỷ lệ token xác minh hết hạn, replay hoặc bị từ chối.
- Số lần gửi email/SMS trên mỗi tài khoản, IP hoặc khoảng thời gian.
- Số tài khoản mới được tạo với quyền ngoài baseline.
- Số invitation hết hạn, bị thu hồi hoặc được chấp nhận bất thường.
- Số tài khoản được tạo qua SSO/JIT và provisioning theo từng IdP.
- Thời gian phát hiện và xử lý một đợt đăng ký tự động bất thường.

Chỉ số cần có định nghĩa và ngưỡng phù hợp với mô hình kinh doanh. Tỷ lệ đăng ký thất bại cao có thể là dấu hiệu bot, nhưng cũng có thể do email delivery hoặc lỗi người dùng; cần đối chiếu với telemetry và phản hồi từ provider.

## 12. Những hiểu lầm thường gặp

- **“Email đã xác minh nghĩa là danh tính đã được chứng minh.”** Nó chủ yếu chứng minh quyền kiểm soát địa chỉ email tại thời điểm xác minh.
- **“URL xác minh khó đoán là đủ.”** Token cần gắn đúng mục đích, tài khoản và thời hạn, dùng một lần và có thể thu hồi.
- **“CAPTCHA ngăn được mọi bot.”** CAPTCHA chỉ là một tín hiệu; cần rate limit, quota, phân tích rủi ro và giám sát.
- **“Người dùng được chọn role khi đăng ký.”** Role và quyền ban đầu phải do server cấp theo policy.
- **“Lời mời được gửi qua email nên chỉ người nhận dùng được.”** Email có thể bị chuyển tiếp hoặc bị chiếm; cần ràng buộc token và người nhận theo chính sách.
- **“Cùng email thì có thể tự động gộp tài khoản SSO.”** Account linking cần xác minh issuer, subject và quyền kiểm soát cả hai danh tính.
- **“Kiểm tra email tồn tại trước khi insert là đủ chống trùng.”** Cần unique constraint và thao tác nguyên tử để xử lý race condition.
- **“Tắt đăng ký là xóa hết bề mặt tấn công.”** Invitation, SSO/JIT, SCIM, admin provisioning và service identity vẫn có thể tạo danh tính.
- **“Log toàn bộ request giúp điều tra tốt hơn.”** Log có thể làm lộ password, token và dữ liệu cá nhân; cần ghi sự kiện tối thiểu và che dữ liệu.

## 13. Checklist registration endpoint review

- [ ] Đã liệt kê self-service, invitation, SSO/JIT, admin, SCIM và service identity flow chưa?
- [ ] Mỗi endpoint có owner, môi trường, exposure và dependency rõ ràng chưa?
- [ ] Dữ liệu đăng ký được giới hạn theo mục đích và có chính sách retention không?
- [ ] Phản hồi có tránh lộ trạng thái tài khoản ngoài chính sách không?
- [ ] Rate limit, quota, resend cooldown và kiểm soát bot có được áp dụng nhiều chiều không?
- [ ] Token xác minh đủ ngẫu nhiên, gắn đúng mục đích/tài khoản, hết hạn, dùng một lần và có thể thu hồi không?
- [ ] Token có được bảo vệ khỏi log, referrer, analytics và email prefetch không?
- [ ] Backend có allowlist trường và ngăn client tự đặt role, tenant, verified hoặc status không?
- [ ] Lời mời có gắn tenant, người nhận, role, người mời và thời hạn không?
- [ ] SSO kiểm tra issuer, audience, signature, state, nonce và account linking an toàn không?
- [ ] Có unique constraint, transaction/idempotency và xử lý replay/race condition không?
- [ ] Tài khoản pending, verified, active, suspended và disabled có quyền rõ ràng không?
- [ ] Log và cảnh báo có phát hiện lạm dụng mà không lưu secret hoặc dữ liệu nhạy cảm nguyên dạng không?
- [ ] Kiểm thử dùng tài khoản, tenant và provider sandbox trong phạm vi được phê duyệt chưa?
- [ ] Thay đổi endpoint, role, tenant mapping và verification flow có được review và cập nhật inventory không?

## Kết luận

Registration endpoint tạo ra danh tính và quyền truy cập ban đầu, vì vậy cần được xem là một phần trọng yếu của identity attack surface. Khi kiểm kê đầy đủ các luồng tự đăng ký, lời mời, SSO và provisioning; bảo vệ xác minh và token; cấp role/tenant ở phía server; kiểm soát lạm dụng và theo dõi trạng thái tài khoản, đội ngũ có thể giảm tài khoản giả mạo, ngăn cấp quyền sai và duy trì quy trình đăng ký an toàn trong suốt vòng đời hệ thống.
