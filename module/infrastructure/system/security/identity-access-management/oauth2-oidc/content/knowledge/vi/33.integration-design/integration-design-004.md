# Tách adapter giao thức khỏi tài khoản và quyền nghiệp vụ

Một ứng dụng có thể đăng nhập người dùng qua nhiều OpenID Provider (OP), Identity Provider (IdP) hoặc hệ thống OAuth khác nhau. Mỗi provider có endpoint, claim, cách biểu diễn nhóm, quy tắc lỗi và khả năng mở rộng riêng. Nếu logic tài khoản và phân quyền phụ thuộc trực tiếp vào những chi tiết này, ứng dụng sẽ khó đổi provider, khó thêm phương thức đăng nhập và dễ gán nhầm quyền khi claim thay đổi.

Thiết kế bền vững đặt một adapter giao thức ở ranh giới bên ngoài. Adapter xử lý OAuth 2.0/OIDC, xác minh phản hồi và token, sau đó chuyển kết quả thành một biểu diễn danh tính chuẩn của ứng dụng. Miền tài khoản dùng biểu diễn đó để tìm hoặc tạo tài khoản nội bộ; miền authorization quyết định role, permission, tenant và quyền trên tài nguyên; miền session quản lý phiên ứng dụng. Mỗi miền chỉ nhận dữ liệu cần thiết và không phụ thuộc vào cấu trúc token của provider.

## 1. Vì sao cần tách adapter giao thức?

OAuth 2.0 và OIDC là giao thức trao đổi authorization và danh tính. Chúng không phải mô hình tài khoản hoặc mô hình quyền nghiệp vụ của mọi ứng dụng. Provider có thể phát hành claim nhóm, role, tenant hoặc thuộc tính với tên và ngữ nghĩa khác nhau. Nếu mã nghiệp vụ đọc trực tiếp những claim này ở mọi endpoint, ứng dụng sẽ gắn chặt với một provider cụ thể.

Ví dụ, provider A phát hành nhóm trong claim groups, provider B dùng roles, còn provider C trả thuộc tính tổ chức trong UserInfo. Nếu controller đơn hàng tự kiểm tra các trường đó, logic nghiệp vụ sẽ phải biết từng schema. Khi đổi provider hoặc sửa mapping, nhiều phần ứng dụng phải thay đổi đồng thời.

Tách adapter giúp:

- Cô lập chi tiết protocol, endpoint, token format, JWKS, introspection và callback ở lớp tích hợp.
- Chuẩn hóa danh tính từ nhiều provider về một hợp đồng nội bộ ổn định.
- Giữ mô hình tài khoản, role, permission và tenant thuộc quyền kiểm soát của ứng dụng.
- Thay provider hoặc thêm phương thức xác thực mà không viết lại logic nghiệp vụ.
- Kiểm thử xác minh giao thức và policy nghiệp vụ độc lập.
- Giảm nguy cơ claim tùy chỉnh từ provider vô tình trở thành quyền nội bộ.

Tách lớp không có nghĩa bỏ qua xác minh token. Adapter là ranh giới bảo mật: dữ liệu chỉ được đưa vào miền nội bộ sau khi adapter xác minh issuer, audience, chữ ký hoặc trạng thái token, thời hạn, nonce/state và các điều kiện của flow tương ứng.

## 2. Các miền trách nhiệm cần phân biệt

| Miền | Trách nhiệm | Không nên sở hữu |
|---|---|---|
| Protocol adapter | OIDC discovery, authorization redirect/callback, PKCE, state, nonce, token validation, UserInfo, provider-specific mapping. | Quy tắc nghiệp vụ như ai được duyệt hóa đơn hoặc xem đơn hàng nào. |
| Identity mapping | Chuẩn hóa issuer, subject, authentication context và các thuộc tính được phép sử dụng. | Tự quyết định role/permission chỉ từ tên claim. |
| Account domain | Local account, trạng thái tài khoản, liên kết external identity, onboarding và account recovery. | Mật khẩu hoặc private credential của provider. |
| Authorization domain | Role, permission, tenant, ownership, policy và quyết định truy cập. | Phụ thuộc trực tiếp vào token JSON hoặc tên claim của từng provider. |
| Session domain | Tạo, xoay vòng, timeout, kết thúc local session và ràng buộc với account. | Giả định OP session và RP session là một phiên duy nhất. |
| Resource/API layer | Xác minh access token theo hợp đồng và kiểm tra quyền trên từng tài nguyên. | Tin principal hoặc role do client tự gửi trong request. |

Một hệ thống nhỏ có thể triển khai nhiều miền trong cùng một service hoặc module. Điều quan trọng là giữ ranh giới logic và hợp đồng dữ liệu rõ ràng, để thay đổi giao thức không buộc thay đổi mô hình nghiệp vụ.

## 3. Luồng tổng quát từ provider đến tài khoản nội bộ

Quy trình có thể chia thành các bước:

1. Client bắt đầu OIDC Authorization Code Flow và tạo state, nonce cùng PKCE verifier/challenge.
2. Provider xác thực người dùng và trả authorization code về redirect URI đã đăng ký.
3. Protocol adapter kiểm tra state, đổi code tại token endpoint bằng PKCE và xác minh ID token.
4. Adapter lấy các claim cần thiết từ ID token hoặc UserInfo, sau khi xác minh nguồn và quyền truy cập.
5. Adapter chuẩn hóa thành Authentication Result nội bộ, gồm issuer, subject, authentication context và thuộc tính đã được cho phép.
6. Identity mapping tìm external identity theo cặp issuer và subject.
7. Account domain tìm local account đã liên kết, hoặc chạy onboarding/linking theo policy.
8. Authorization domain tải role, permission, tenant và policy nội bộ.
9. Session domain tạo local session sau khi account và policy đã được kiểm tra.
10. Resource server tiếp tục xác minh access token và áp dụng authorization cho các API.

Điểm quan trọng: adapter không trả một kết luận chung kiểu “người dùng là admin”. Nó trả kết quả xác thực đã được kiểm chứng. Tài khoản và quyền nội bộ được xác định ở các miền tương ứng.

## 4. Hợp đồng dữ liệu chuẩn hóa từ adapter

Adapter nên tạo một cấu trúc nội bộ ổn định, không để domain phụ thuộc vào payload JWT thô. Ví dụ các trường:

| Trường nội bộ | Ý nghĩa | Nguồn và cách sử dụng |
|---|---|---|
| issuer | OP/IdP đã phát hành kết quả. | Lấy từ issuer đã xác minh, không lấy từ request tùy ý. |
| subject | Định danh subject trong phạm vi issuer. | Claim sub đã xác minh. |
| client_id | Client nhận kết quả xác thực. | Client registration và token/profile đã xác minh. |
| authenticated_at | Thời điểm xác thực nếu có. | Claim auth_time theo OIDC và policy provider. |
| authentication_context | Mức hoặc phương thức xác thực. | Chuẩn hóa acr/amr theo mapping đã thỏa thuận. |
| email | Email nếu ứng dụng cần. | Claim được xác minh theo policy; không dùng làm khóa định danh duy nhất. |
| email_verified | Trạng thái xác minh email từ provider. | Chỉ phản ánh kết quả theo chính sách provider. |
| display_name | Tên hiển thị tùy chọn. | Claim profile, không dùng làm định danh. |
| provider_session_id | Session identifier nếu flow/provider hỗ trợ. | Dùng cho logout/session correlation; không thay local session ID. |
| received_at | Thời điểm adapter nhận kết quả. | Thời gian nội bộ để audit và xử lý freshness. |

Không phải ứng dụng nào cũng cần mọi trường. Hợp đồng nên tối thiểu, có phiên bản và ghi rõ trường bắt buộc/tùy chọn, nguồn, kiểu dữ liệu, ngữ nghĩa, độ tin cậy và chính sách lưu trữ. Không đưa access token, refresh token hoặc toàn bộ ID token vào Authentication Result nếu domain không cần chúng.

### Ví dụ Authentication Result

    AuthenticationResult
      issuer: https://id.example.com
      subject: user-2481
      client_id: orders-web
      authenticated_at: 2026-12-04T10:00:00Z
      authentication_context:
        assurance: mfa
        methods: [password, otp]
      email: user@example.com
      email_verified: true

Đây là biểu diễn nội bộ minh họa sau khi adapter đã xác minh token và claim. Domain không được tự tạo Authentication Result từ JSON do browser gửi lên.

## 5. External identity và local account là hai thực thể khác nhau

External identity là danh tính do provider quản lý. Local account là tài khoản trong sản phẩm, gắn với dữ liệu và quyền nghiệp vụ. Một local account có thể liên kết một hoặc nhiều external identity nếu sản phẩm cho phép; một external identity không nên bị gắn đồng thời vào nhiều local account nếu policy không cho phép.

Khóa nhận diện external identity nên là cặp (issuer, subject), vì sub chỉ duy nhất trong phạm vi issuer. Email, username và tên hiển thị có thể thay đổi, được tái sử dụng hoặc có mức xác minh khác nhau.

Mô hình dữ liệu tham khảo:

    local_account
      account_id
      status
      created_at
      updated_at

    external_identity
      identity_id
      account_id
      issuer
      subject
      provider_key
      linked_at
      last_authenticated_at

    UNIQUE(issuer, subject)

    account_profile
      account_id
      display_name
      contact_email
      locale

Local account giữ ID nội bộ ổn định. External identity giữ mối liên kết đến provider. Profile nội bộ có thể được cập nhật từ provider theo quy tắc đồng bộ rõ ràng, nhưng không nên ghi đè mọi trường mỗi lần đăng nhập.

### Không tự động liên kết theo email

Hai provider có thể phát hành cùng một email cho hai danh tính khác nhau; email có thể chưa xác minh, thay đổi hoặc được tái sử dụng. Không tự động gộp tài khoản chỉ vì email trùng nhau, kể cả khi cả hai provider phát hành email_verified=true, trừ khi có policy và bằng chứng liên kết được đánh giá rõ.

Quy trình linking an toàn thường yêu cầu người dùng đang xác thực với local account hiện tại, xác thực riêng danh tính mới, hiển thị tài khoản sắp liên kết, yêu cầu xác nhận và kiểm tra external identity chưa thuộc account khác. Ghi audit cho cả link và unlink.

## 6. Mapping claim không đồng nghĩa mapping quyền

Adapter có thể chuẩn hóa các thuộc tính danh tính và authentication context. Mapping role/permission cần được quản lý bởi authorization domain hoặc một policy mapping riêng có phê duyệt.

Ví dụ provider A gửi groups=[finance], provider B gửi roles=[finance_approver]. Hai claim có vẻ tương tự nhưng chưa chắc cùng ngữ nghĩa, phạm vi hoặc nguồn quản trị. Trước khi dùng, tổ chức cần xác định:

- Claim do ai quản lý và ai có quyền cấp/gỡ?
- Claim áp dụng global, tenant hay resource?
- Claim có thời hạn hoặc có thể thay đổi nhanh không?
- Provider có bảo đảm claim đã được xác minh hay chỉ là dữ liệu profile?
- Ứng dụng có chấp nhận claim này làm đầu vào policy hay chỉ hiển thị?

Một mapping có kiểm soát có thể dùng bảng:

| Provider | Claim bên ngoài | Điều kiện | Local role/attribute |
|---|---|---|---|
| Provider A | groups=finance | Issuer A, tenant mapping hợp lệ, claim thuộc allowlist | finance_viewer |
| Provider B | roles=finance_approver | Issuer B, client đúng, claim có nguồn quản trị đã thỏa thuận | finance_approver_candidate |
| Provider C | organization_id | Organization đã được liên kết với tenant nội bộ | tenant_reference |

Tên role candidate nhấn mạnh rằng claim chỉ là đầu vào. Authorization domain vẫn quyết định có cấp role thực tế hay không, có thể cần phê duyệt hoặc kiểm tra thêm. Không chuyển mọi provider group thành quyền quản trị nội bộ.

## 7. Miền authorization quyết định quyền nghiệp vụ

Authorization domain nên dùng principal nội bộ đã được xác định, không phụ thuộc trực tiếp vào claim name của provider. Principal có thể gồm:

- Local account ID.
- External identity reference để audit.
- Tenant context được xác định từ membership nội bộ.
- Role và permission do ứng dụng quản lý.
- Authentication context cần cho policy step-up.

Ví dụ, người dùng có external identity hợp lệ và local account đang hoạt động. Điều đó chỉ cho phép ứng dụng xác định ai đang đăng nhập. Để đọc một đơn hàng, API còn phải kiểm tra local account có membership trong tenant của đơn, có permission orders.read và có quan hệ phù hợp với resource.

Không dùng scope OAuth như role nghiệp vụ. Scope orders.read cho biết client được phép gọi nhóm API đọc đơn theo hợp đồng; nó không cho biết người dùng có quyền đọc mọi đơn. Resource server cần kết hợp token scope với authorization policy nội bộ.

### Tách quyết định xác thực và quyết định truy cập

    Protocol adapter:
      Is the provider response valid?
      Which external subject authenticated?

    Account domain:
      Which local account is linked?
      Is this account active?

    Authorization domain:
      Which tenant and permissions apply?
      May this principal perform this action on this resource?

    Session domain:
      Should a local application session be created or continued?

Mỗi câu hỏi có đầu vào và chủ sở hữu riêng. Không dùng một boolean authenticated để đại diện cho mọi quyết định.

## 8. Session domain không phụ thuộc OP session

Sau khi xác minh OIDC result và ánh xạ account, ứng dụng có thể tạo local session. Session domain quản lý session ID, cookie, idle timeout, absolute timeout, session rotation, logout và trạng thái thiết bị.

OP session và RP local session có vòng đời riêng. OP có thể còn SSO session khi local session hết hạn; local session cũng có thể còn tồn tại sau khi OP session bị kết thúc nếu RP chưa nhận được logout event. Ứng dụng cần chính sách rõ cho:

- Tạo session sau xác thực thành công và account policy cho phép.
- Xoay session ID sau login hoặc thay đổi đặc quyền.
- Cookie Secure, HttpOnly, SameSite và host/path scope.
- Logout cục bộ, RP-Initiated Logout và Front/Back-Channel Logout nếu provider hỗ trợ.
- Thu hồi refresh grant và xử lý access token còn hạn.
- Yêu cầu xác thực lại khi thao tác cần mức assurance hoặc freshness cao.

Không dùng refresh token grant hoặc Token Exchange để reset idle timeout như thể người dùng vừa tương tác. Token mới không tự chứng minh người dùng vừa xác thực lại.

## 9. Adapter interface và thay đổi provider

Một adapter có thể cung cấp các thao tác ở mức ứng dụng:

    begin_login(request_context) -> AuthorizationRedirect
    complete_login(callback_parameters) -> AuthenticationResult
    begin_logout(local_session) -> Optional<ProviderLogoutRedirect>
    normalize_provider_error(error) -> IntegrationError

Các interface này là hợp đồng khái niệm. Chúng không nên làm lộ thư viện OAuth cụ thể hoặc JSON response của provider ra domain. Adapter chịu trách nhiệm:

- Chọn issuer/provider theo cấu hình server-side.
- Tạo và lưu state, nonce, PKCE verifier.
- Kiểm tra callback và đổi authorization code.
- Xác minh ID token và UserInfo theo issuer/audience.
- Chuẩn hóa lỗi provider thành mã lỗi nội bộ không chứa secret.
- Thực hiện logout provider theo capability đã xác nhận.
- Ghi audit kỹ thuật mà không lưu token hoặc credential.

Khi thêm provider mới, triển khai adapter riêng hoặc cấu hình adapter chung với profile rõ ràng. Không thêm điều kiện kiểu if provider A ở mọi service nghiệp vụ. Các khác biệt provider-specific nên nằm trong adapter và mapping configuration có version.

## 10. Xử lý lỗi và tính nhất quán giữa các miền

Các lỗi giao thức và lỗi nghiệp vụ cần được phân biệt:

| Nhóm lỗi | Ví dụ | Xử lý |
|---|---|---|
| Protocol validation | State sai, issuer/audience không khớp, chữ ký sai, nonce sai. | Từ chối kết quả; không tạo local session. |
| Provider availability | Discovery/token/UserInfo endpoint timeout. | Trả lỗi đăng nhập tạm thời; không bỏ qua xác minh. |
| Identity mapping | External identity chưa liên kết hoặc bị liên kết với account khác. | Chuyển onboarding/linking hoặc từ chối theo policy; không tự ghép bằng email. |
| Account state | Local account bị khóa hoặc xóa. | Không tạo session; ghi audit và hiển thị thông báo phù hợp. |
| Authorization | Account hoạt động nhưng thiếu permission/tenant membership. | Không cấp quyền resource; trả lỗi phù hợp như 403. |
| Session issuance | Không lưu được session hoặc không xoay được session ID. | Không báo đăng nhập thành công nếu phiên không được tạo an toàn. |

Tạo account, liên kết identity và cấp session có thể liên quan nhiều bước. Cần thiết kế giao dịch hoặc quy trình bù trừ để tránh trạng thái nửa chừng. Ví dụ, nếu identity đã được ghi liên kết nhưng session creation thất bại, người dùng có thể thử lại mà không tạo thêm account trùng. Các thao tác linking/unlinking cần tính idempotent và có unique constraint ở database.

Không rollback một account đã tồn tại chỉ vì provider tạm thời timeout. Không xóa external identity khi local logout thông thường. Không xóa dữ liệu nghiệp vụ chỉ vì người dùng unlink một provider.

## 11. Bảo mật và quyền riêng tư tại ranh giới adapter

Adapter xử lý token và claim nhạy cảm nên cần các biện pháp:

- Discovery và JWKS chỉ lấy từ issuer đã cấu hình, qua HTTPS; kiểm tra issuer chính xác.
- Xác minh chữ ký, audience, thời hạn, token type, nonce và các claim bắt buộc theo flow/profile.
- Dùng Authorization Code + PKCE S256; state ngẫu nhiên và gắn với browser/session.
- Không log authorization code, access token, refresh token, ID token, client secret hoặc private key.
- Giới hạn claim được lấy từ UserInfo và claim được chuyển vào Authentication Result.
- Không đưa token thô vào domain event, message queue hoặc audit record.
- Giữ secret/private key trong secret manager/KMS/HSM theo khả năng; public client không nhúng secret dùng chung.
- Bảo vệ callback khỏi script bên thứ ba, open redirect và CSRF.
- Kiểm soát cache claim và mapping để role cũ không tiếp tục có hiệu lực vô hạn.
- Có quy trình thu hồi credential, logout, xóa mapping và xử lý sự cố.

### Quyền riêng tư

Ứng dụng chỉ yêu cầu scope và claim cần cho tính năng. Provider consent không thay thế thông báo quyền riêng tư hoặc lựa chọn xử lý dữ liệu ở cấp ứng dụng. Xác định rõ claim nào được lưu, mục đích, thời gian lưu, ai truy cập và cách cập nhật/xóa. Không lưu toàn bộ UserInfo như một bản sao hồ sơ nếu ứng dụng chỉ cần subject và một email liên hệ.

## 12. Sơ đồ kiến trúc và checklist

Ranh giới kiến trúc có thể hình dung như sau:

    External Provider (OP/AS)
             |
             | OIDC/OAuth protocol, tokens, claims
             v
       Protocol Adapter
             |
             | Verified Authentication Result
             v
       Identity Mapping
             |
             v
        Account Domain
             |
             +--------------------+
             |                    |
             v                    v
      Session Domain       Authorization Domain
             |                    |
             v                    v
       Application UI       Resource/API Policy
                                  |
                                  v
                           Protected Resources

Trước khi đưa tích hợp vào môi trường thật, hãy xác nhận:

1. Adapter là nơi duy nhất xử lý chi tiết OIDC/OAuth provider; domain không parse JWT hoặc đọc claim provider trực tiếp.
2. Authentication Result có hợp đồng ổn định, tối thiểu và chỉ được tạo sau xác minh đầy đủ.
3. External identity được khóa bằng cặp issuer và subject; không tự động link theo email.
4. Local account và external identity là thực thể riêng, có unique constraint và audit.
5. Role, permission, tenant và ownership do authorization domain quản lý; claim ngoài chỉ là đầu vào theo mapping được duyệt.
6. OAuth scope được kiểm tra riêng với quyền nghiệp vụ trên từng resource.
7. Local session có lifecycle riêng với OP session và token lifetime.
8. Lỗi protocol, provider, account, authorization và session được phân biệt.
9. Thay provider không yêu cầu sửa domain model hoặc các service nghiệp vụ.
10. Claim được tối thiểu hóa, có chính sách lưu/xóa và không đưa token thô vào log/event.
11. Account linking, unlinking, provisioning và deprovisioning có xác minh, idempotency và audit.
12. Có kiểm thử issuer/audience sai, subject pairwise, email thay đổi, claim không mong đợi, provider timeout, account bị khóa và quyền tenant sai.

Adapter giao thức giúp cô lập khác biệt giữa các provider và biến kết quả OAuth/OIDC đã xác minh thành một hợp đồng danh tính nội bộ. Account domain sở hữu tài khoản và liên kết danh tính; authorization domain sở hữu role, permission và policy; session domain sở hữu phiên ứng dụng. Khi giữ các trách nhiệm này tách biệt, tổ chức có thể thay provider hoặc thêm phương thức đăng nhập mà không làm thay đổi quy tắc nghiệp vụ và không vô tình trao quyền nội bộ chỉ vì một claim xuất hiện trong token.
