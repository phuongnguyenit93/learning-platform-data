# Identity là gì trong secure architecture

Một nhân viên thuộc tenant A đăng nhập thành công vào nền tảng quản lý hóa đơn. API nhận access token hợp lệ, tạo một job xuất báo cáo và đặt vào queue. Worker sau đó chạy bằng tài khoản dịch vụ có quyền đọc database của nhiều tenant. Nếu worker lấy tenantId từ message do caller tự khai, nó có thể xuất hóa đơn của tenant B dù **đăng nhập của nhân viên A và kết nối TLS đều hợp lệ**. Ngược lại, nếu hệ thống không ghi lại ai khởi tạo job, audit chỉ cho biết “report-worker-prod đã tải file” và không xác định được người chịu trách nhiệm nghiệp vụ.

Tình huống này cho thấy **identity (danh tính)** trong kiến trúc an toàn không đơn thuần là username, email hay một token. Thiết kế identity phải trả lời được: **ai hoặc điều gì đang hành động; bằng chứng nào xác minh danh tính; danh tính thuộc phạm vi nào; đang hành động thay mặt ai; quyền nào có thể sử dụng; và khi danh tính/quyền thay đổi thì hệ thống phản ứng ra sao**.

Bài **“Identity là gì trong secure architecture”** thuộc chương **Identity design** của mô-đun **Secure Design Principles**. Mục tiêu là hình thành một mô hình danh tính rõ ràng để áp dụng **least privilege, secure defaults, defense in depth, fail secure**, nhận diện **trust boundary**, giảm khả năng giả danh và đánh giá kiến trúc trước khi triển khai.

Sau bài này, người học có thể:

1. Phân biệt **identity, identifier, principal, credential, claim, authentication, authorization, session** và **capability**.
2. Nhận diện danh tính của **con người, workload, service, thiết bị, đối tác, tenant và tác nhân tự động**.
3. Xác định nguồn có thẩm quyền và ranh giới tin cậy khi truyền danh tính qua API, gateway, queue, worker và bên thứ ba.
4. Thiết kế xác thực/ủy quyền dựa trên **subject – action – resource – context** thay vì tin một role hoặc header tùy ý.
5. Phân tích **federation, delegation, impersonation, vòng đời danh tính, thu hồi quyền và audit**.
6. Viết bất biến, bài kiểm thử âm và ADR cho một hệ thống SaaS nhiều tenant.

## 1. Identity: danh tính đại diện cho điều gì?

Trong một kiến trúc phần mềm, **identity** là biểu diễn có cấu trúc cho một thực thể được hệ thống phân biệt khi **nhận yêu cầu, cấp quyền, ghi nhận trách nhiệm hoặc giao tiếp**. Thực thể có thể là user, service, workload instance, device, integration, tổ chức hoặc một tác nhân phi con người khác.

Danh tính thường tồn tại **trong một không gian tên và miền tin cậy cụ thể**. User có mã 42 tại nhà cung cấp danh tính X không tự động là user 42 của Y. Service tên payment-worker ở môi trường staging không tự động là payment-worker ở production. Hai tenant có thể có cùng chuỗi username nhưng không phải cùng một chủ thể.

### 1.1. Identity không chỉ là một chuỗi định danh

Các giá trị như email, username, userId hoặc certificate subject có thể **giúp tham chiếu** tới một danh tính; chúng không tự chứng minh người gửi request thực sự sở hữu hoặc được phép sử dụng danh tính ấy.

Ví dụ:

- Client gửi JSON có userId = admin-1: đó là **một lời khai**, chưa phải authentication.
- Browser mang session cookie đã được server xác minh: hệ thống có thể thiết lập **authenticated principal** theo chính sách phiên.
- Workload trình certificate do CA nội bộ tin cậy cấp và đáp ứng kiểm tra identity: bên nhận có thể xác minh **workload principal**.
- Một nhân viên hỗ trợ hợp lệ gọi chức năng xem hóa đơn của khách hàng: đã xác thực **nhân viên hỗ trợ**, nhưng vẫn cần quyết định **có được phép xem hóa đơn cụ thể không**.

**Điểm cốt lõi:** danh tính là nền cho quyết định bảo mật, không thay thế quyết định bảo mật.

### 1.2. Identity là một quan hệ tin cậy

Một kiến trúc nên ghi rõ bên nào **phát hành/xác minh danh tính**, bên nào **tin vào khẳng định đó**, theo điều kiện gì. “User đã login” không đủ chi tiết nếu API nhận token từ nhiều issuer, gateway có thể bị đi vòng hoặc worker đọc message từ nhiều producer.

## 2. Bộ thuật ngữ cần phân biệt

| Thuật ngữ | Ý nghĩa | Ví dụ | Không nên nhầm với |
|---|---|---|---|
| **Identity** | Biểu diễn một thực thể trong miền tin cậy. | Tài khoản nhân viên A, service report-worker-prod. | Quyền được thao tác mọi tài sản. |
| **Identifier (ID)** | Giá trị tham chiếu tới thực thể trong namespace. | issuer + subject, workload ID. | Bằng chứng người gọi là thực thể đó. |
| **Principal** | Danh tính được hệ thống dùng làm chủ thể trong một ngữ cảnh bảo mật. | User principal của request; service principal của worker. | Chuỗi userId tự khai từ body. |
| **Credential** | Vật liệu/bằng chứng hỗ trợ xác thực. | Passkey, certificate/private key, session token. | Toàn bộ identity hoặc toàn bộ authorization. |
| **Claim/attribute** | Khẳng định về chủ thể hay ngữ cảnh. | role, email_verified, tenant membership. | Sự thật vĩnh viễn hoặc dữ liệu luôn mới. |
| **Authentication (AuthN)** | Kiểm chứng danh tính theo cơ chế đã chọn. | Xác minh phiên, chứng chỉ, token. | Quyền đọc invoice thuộc tenant khác. |
| **Authorization (AuthZ)** | Quyết định ai được thực hiện hành động nào trên tài nguyên nào. | A được download report A-17. | Chỉ kiểm tra user đăng nhập. |
| **Session** | Trạng thái tương tác đã xác thực theo phạm vi/thời gian. | Cookie session của browser. | Danh tính bền vững của một người. |
| **Capability** | Quyền thao tác được biểu diễn bằng một đối tượng/credential có thể sử dụng theo phạm vi. | URL tải file có TTL, scoped API token. | Identity của người đang cầm capability. |
| **Delegation** | Trao quyền hạn chế để một bên thực hiện thay mặt bên khác. | Worker được phép export theo job đã phê duyệt. | Giao toàn bộ credential của user. |
| **Impersonation** | Một principal hành động dưới danh tính/ngữ cảnh người khác theo cơ chế cho phép. | Quy trình hỗ trợ khách hàng có audit rõ. | Tự sửa header X-User-Id. |

### 2.1. Phân biệt “ai đang thực thi” và “ai yêu cầu”

Trong một hệ thống phân tán, **actor/requester** có thể là user A, còn **executor** là worker W. Việc W có quyền kỹ thuật đọc database chỉ nói lên năng lực của W; **không chứng minh yêu cầu của A được phép**. Cần giữ cả hai danh tính trong thiết kế, quyết định và audit.

### 2.2. Một con người có thể có nhiều principal

Một người có thể dùng tài khoản cá nhân, tài khoản quản trị đặc quyền và danh tính trong nhiều tổ chức. Không nên tự động nhập tất cả làm một chỉ vì email giống nhau. Kiến trúc cần mô tả cách **liên kết tài khoản** có xác minh, giới hạn phạm vi và ghi dấu khi chuyển vai trò.

## 3. Các loại identity xuất hiện trong secure architecture

| Loại | Đối tượng | Cách xác minh thường gặp | Nguy cơ thiết kế |
|---|---|---|---|
| **Human identity** | Nhân viên, khách hàng, admin, support. | IdP/session, MFA/passkey. | Account takeover, role quá rộng, nhầm tenant. |
| **Workload/service identity** | API, worker, job, function, pod. | mTLS certificate, workload token, platform identity. | Shared secret/role, giả service, lateral movement. |
| **Machine/device identity** | Thiết bị quản trị, IoT, máy khách chuyên dụng. | Certificate/khóa thiết bị, quản lý endpoint. | Thiết bị bị chiếm, attestation bị tin quá mức. |
| **Application/client identity** | OAuth client, integration app, plugin installation. | Client credentials, certificate và registration. | Nhầm client identity với end-user authorization. |
| **Organization/tenant identity** | Khách hàng doanh nghiệp, phạm vi dữ liệu và policy. | Directory, tenant registry, federation relationship. | Trộn quyền giữa tenant; sai mapping issuer/domain. |
| **Automation/bot identity** | Scheduled job, agent, CI/CD pipeline. | Workload identity, job-specific credential. | Bot dùng tài khoản user hoặc quyền admin lâu dài. |
| **External partner identity** | Payment provider, webhook sender, B2B API caller. | Signed webhook, mTLS, scoped credential. | Tin nguồn gửi như bằng chứng đúng nghiệp vụ. |

### 3.1. Không gọi mọi thứ phi con người là “service account chung”

Mỗi loại có yêu cầu riêng về phạm vi, vòng đời và chủ sở hữu. Một CI job deploy production không nên dùng chính credential của worker đọc báo cáo. Một plugin do tenant A cài không nên có quyền tài liệu tenant B. Danh tính hẹp theo nhiệm vụ giúp giảm **blast radius** khi lộ credential.

### 3.2. Danh tính môi trường production và staging

Tên giống nhau không có nghĩa principal tương đương. Nên phân biệt môi trường qua issuer, project/account, trust domain, workload identity hoặc điều kiện policy tương ứng. Credential của staging không được mặc nhiên gọi production service hoặc KMS production key.

## 4. Tại sao identity là nền của các quyết định bảo mật?

Một thiết kế có thể mã hóa transport tốt nhưng không biết **ai** đang yêu cầu. Một thiết kế biết userId nhưng không biết **được phép làm gì**. Một thiết kế có policy đúng nhưng worker bỏ qua actor gốc khi thực thi.

Identity hỗ trợ nhiều mục tiêu:

- **Authentication:** phát hiện caller giả danh.
- **Authorization:** gắn quyền với subject trong phạm vi tenant/resource.
- **Least privilege:** cấp đúng capability cho đúng principal.
- **Segregation of duties:** tách người yêu cầu, người phê duyệt và người thực hiện.
- **Audit/accountability:** liên kết requester, approver, executor và outcome.
- **Revocation:** ngừng hoặc giới hạn khả năng sử dụng credential/quyền.
- **Trust boundaries:** xác định khi nào lời khai danh tính được chuyển qua một miền khác.
- **Incident containment:** biết credential/identity nào cần disable/rotate khi bị lộ.

**Không có mô hình identity rõ, nhiều kiểm soát khác chỉ có thể thực thi trên những chuỗi ký tự chưa được tin cậy.**

### 4.1. Mô hình cốt lõi cho mỗi hành động

~~~text
Verified subject
  + Requested action
  + Authoritative resource information
  + Context and constraints
  + Policy decision
  -> Enforcement at the point of side effect

Ví dụ:
  subject = (issuer=corp-idp, sub=user-A)
  action = invoice.downloadPdf
  resource = (invoice=B-93, tenant=B, version=7)
  context = (activeTenant=A, session strength=MFA, request time=...)
  decision = DENY
  enforcement = không phát file, không cấp URL, không tạo export
~~~

Mỗi thành phần phải có **nguồn có thẩm quyền**. Nếu activeTenant chỉ được lấy từ body của client, kết quả có thể sai dù policy engine không có lỗi.

## 5. Identity model: identifier, namespace và độ ổn định

Một lỗi phổ biến là dùng email hoặc username làm khóa bảo mật toàn cục. Email có thể thay đổi, tái sử dụng, được gán lại, không đồng nhất giữa hệ thống hoặc được IdP phát hành theo chính sách khác nhau.

### 5.1. Khóa danh tính cần phạm vi rõ

Với một issuer tin cậy, cặp **(issuer, subject)** thường thích hợp hơn email để tham chiếu ổn định tới principal được issuer đó phát hành, tùy hợp đồng và cơ chế liên kết danh tính. Trong SaaS đa tenant, có thể còn cần **tenant membership ID hoặc account link ID** để phân biệt vai trò và phạm vi.

~~~json
{
  "identityKey": {
    "issuer": "https://idp.example.test",
    "subject": "opaque-subject-704"
  },
  "accountLinkId": "acct-link-29",
  "activeTenantId": "tenant-a",
  "roleAssignmentsVersion": 18
}
~~~

Đây là cấu trúc minh họa, **không phải token tiêu chuẩn bắt buộc**. activeTenantId cần được xác định từ lựa chọn hợp lệ và membership có thẩm quyền, không phải mặc nhiên tin một tham số do client gửi.

### 5.2. Danh tính hệ thống và danh tính nghiệp vụ

- **External identity:** tài khoản ở IdP đối tác.
- **Local account identity:** user record mà SaaS quản lý.
- **Tenant membership:** quan hệ account với tenant và quyền theo tổ chức.
- **Application principal:** ngữ cảnh xác thực đã chuẩn hóa để service xử lý request.

Ánh xạ giữa các lớp phải có **quy trình liên kết/huỷ liên kết an toàn**, không ghép tự động chỉ vì hai email trùng nhau.

### 5.3. Mã tham chiếu không tự là bí mật

userId, jobId hoặc tenantId có thể được biết trước hoặc bị đoán. Đừng coi một object ID dài/khó đoán là thay thế cho authorization. Trường hợp dùng một **bearer capability** như presigned URL là khác: possession có thể cấp quyền giới hạn, vì vậy phải quản lý scope/TTL và rủi ro chuyển tiếp của nó.

## 6. Authentication: xác minh principal bằng bằng chứng gì?

Authentication chuyển một lời khai danh tính thành **ngữ cảnh mà bên nhận có thể tin ở mức đã định**. Chất lượng của kết quả phụ thuộc vào credential, quy trình xác minh, thiết bị, thời điểm và rủi ro.

### 6.1. Các yếu tố phổ biến

- **Something you know:** mật khẩu hoặc mã bí mật ghi nhớ.
- **Something you have:** khóa phần cứng, passkey, authenticator hoặc thiết bị giữ khóa.
- **Something you are:** đặc tính sinh trắc được dùng trong cơ chế phù hợp.

Đăng nhập nhiều yếu tố (MFA) có thể tăng khả năng chống chiếm tài khoản, nhưng không phải mọi MFA có cùng mức chống phishing. **Passkey/FIDO2 hoặc cơ chế xác thực có ràng buộc origin và khóa bất đối xứng**, khi được triển khai đúng, có thể chống một số cuộc tấn công phishing tốt hơn OTP dễ bị chuyển tiếp.

### 6.2. Xác thực mạnh không cấp quyền rộng hơn

Người dùng vượt qua MFA vẫn chỉ được những tài nguyên thuộc quyền. Một tài khoản admin dùng MFA vẫn có thể lạm quyền nếu không có quy trình phê duyệt, least privilege và audit.

### 6.3. Identity proofing khác login

**Identity proofing** là quá trình thiết lập/kiểm tra thông tin nhận dạng của một người khi tạo hoặc khôi phục danh tính, tùy mức bảo đảm. **Authentication** chỉ kiểm tra caller hiện tại đáp ứng cơ chế đăng nhập được chấp nhận. Một tài khoản vừa đăng nhập bằng passkey không đồng nghĩa thông tin pháp lý hay vai trò doanh nghiệp được xác minh tuyệt đối.

### 6.4. Recovery là một đường đăng nhập nhạy cảm

Luồng reset mật khẩu, khôi phục MFA, đổi email, liên kết IdP hoặc chuyển thiết bị có thể yếu hơn login thường. Review phải xác định ai có thể kích hoạt, bằng chứng cần thiết, TTL của link, kiểm soát takeover, thông báo và audit.

## 7. Session identity trên web và mobile

Khi user đăng nhập, hệ thống thường thiết lập một **session** hoặc nhận token với vòng đời nhất định. Session không phải “tên người dùng” mà là bằng chứng trạng thái xác thực trong một ngữ cảnh.

### 7.1. Cookie session

Một thiết kế browser có thể dùng session cookie với các thuộc tính phù hợp:

- **Secure:** giới hạn cookie được gửi qua kết nối HTTPS.
- **HttpOnly:** hạn chế JavaScript đọc cookie.
- **SameSite:** hỗ trợ kiểm soát một số tình huống cross-site request.
- **Scope domain/path phù hợp:** không phát cookie cho miền hoặc subdomain không cần thiết.
- **Session lifecycle:** idle timeout, absolute timeout, logout, rotation khi thay mức đặc quyền và khả năng thu hồi.
- **CSRF/XSS defenses:** cookie flags không thay thế toàn bộ bảo vệ CSRF hoặc XSS.

Không lưu raw session token trong URL, log, crash report hoặc analytics. Session bị đánh cắp có thể cho attacker sử dụng danh tính dù chưa biết mật khẩu.

### 7.2. Khi user chuyển tenant hoặc nâng quyền

Session user A có thể được phép thuộc tenant A và B, nhưng **active tenant** phải được kiểm tra theo membership và operation. Không để tham số tenantId hoặc subdomain tự động biến thành quyền. Khi chuyển sang thao tác nguy hiểm, có thể cần **step-up authentication** hoặc phê duyệt theo chính sách, không nhất thiết cấp session admin dài hạn.

### 7.3. Không dùng session browser làm credential cho mọi backend

Trong hệ phân tán, việc chuyển session cookie của user cho queue/worker hoặc đối tác thường tạo nguy cơ lộ credential và sử dụng sai audience. Worker cần **danh tính workload riêng** cùng ngữ cảnh requester đã được server xác minh, hoặc cơ chế delegation được thiết kế có phạm vi.

## 8. Token identity: OAuth, OpenID Connect và xác minh claims

Trong hệ sinh thái API, có thể có access token, ID token, refresh token và các credential khác. **Mỗi loại có mục đích và audience khác nhau**.

### 8.1. Vai trò của OAuth 2.0 và OpenID Connect

- **OAuth 2.0** là framework trao quyền truy cập hạn chế; access token biểu diễn ủy quyền cho resource server theo mô hình của authorization server.
- **OpenID Connect (OIDC)** bổ sung lớp xác thực người dùng trên OAuth 2.0, trong đó ID token dùng để truyền thông tin xác thực tới client theo hợp đồng OIDC.
- **Access token** dùng cho API/resource server trong phạm vi được phát hành; nó có thể là opaque token hoặc token có định dạng khác tùy hệ thống.
- **ID token** không nên được resource API chấp nhận như access token chỉ vì nó có JWT và trường sub.
- **Refresh token** là credential nhạy cảm để xin token mới theo policy; không đưa vào log, event hoặc URL.

### 8.2. Ví dụ claims mang tính khái niệm

~~~json
{
  "iss": "https://idp.example.test",
  "sub": "opaque-user-704",
  "aud": "invoice-api",
  "exp": 1800000000,
  "iat": 1799996400,
  "scope": "invoice:read",
  "tenant_hint": "tenant-a"
}
~~~

Ví dụ này **chỉ minh họa ý nghĩa trường**, không khẳng định token đang hợp lệ ở thời điểm hiện tại. tenant_hint là đầu mối thông tin, không tự thay membership/owner từ nguồn có thẩm quyền. Trường scope = invoice:read cũng **không cho phép đọc tất cả hóa đơn của mọi tenant**.

### 8.3. Kiểm chứng token là một security boundary

Bên nhận cần xác minh theo **giao thức, issuer và cấu hình tin cậy của chính mình**:

1. Nguồn token và kiểu token được chấp nhận.
2. Chữ ký hoặc cách introspection phù hợp; không chấp nhận thuật toán tùy ý do attacker áp đặt.
3. Issuer đúng miền tin cậy đã cấu hình.
4. Audience có bao gồm đúng resource API nhận.
5. Expiry, not-before và các điều kiện thời gian với clock skew hợp lý.
6. Scope/claims được ánh xạ vào quyền đúng operation.
7. Khóa kiểm chứng đến từ nguồn JWKS/trust anchor được cấu hình tin cậy, có rotation/caching an toàn.
8. Chính sách token revocation, account disable và freshness.
9. Authorization theo tài nguyên, tenant và trạng thái **sau** khi token đã xác thực.

Không bao giờ diễn giải JWT payload được base64-decode như thông tin đã xác thực **trước khi** xác minh tính hợp lệ và nguồn của token.

### 8.4. Không để token tự chọn cách xác minh

Một lỗi nguy hiểm là tin header của token để quyết định tự do URL tải key, issuer hoặc thuật toán. Triển khai nên dùng **allowlist cấu hình issuer, token types, algorithms và key sources** phù hợp thư viện; không dùng nội dung token không tin cậy để điều hướng tới khóa hoặc endpoint tùy ý.

## 9. Workload identity: danh tính không phải người dùng

Một service nhận request có thể cần biết **chính service nào đang gọi**, độc lập với user gốc.

Ví dụ report-api-prod gọi export-worker-prod; worker gọi DB. Nếu tất cả workload chia sẻ một API key admin, việc một service bị chiếm có thể ảnh hưởng toàn hệ thống.

### 9.1. Các cách thiết lập workload identity

Tùy nền tảng và threat model:

- Certificate và private key gắn với service/workload, được xác minh qua mTLS.
- Identity do nền tảng cấp cho workload (ví dụ qua metadata/identity provider có kiểm soát).
- Short-lived workload tokens với issuer/audience/scope phù hợp.
- Service account và role riêng theo workload.
- Workload identity framework như SPIFFE/SPIRE trong những hệ thống áp dụng, với trust domain và chính sách issuance phù hợp.

**Một tên service trong header không phải workload identity đã được xác minh.** Một TLS connection có server cert hợp lệ cũng không mặc nhiên xác thực client nếu không có cơ chế client authentication.

### 9.2. Mỗi workload cần quyền theo nhiệm vụ

| Workload | Nhiệm vụ | Quyền nên giới hạn | Không nên mặc nhiên có |
|---|---|---|---|
| report-api | Xác thực user, tạo job export. | Metadata, quyền ghi job/outbox có scope. | Trực tiếp ký giao dịch hoặc đọc KMS key payment. |
| export-worker | Đọc job đã duyệt và tạo file. | DB read đúng miền, output storage đúng prefix. | DB superuser hoặc sửa role user. |
| webhook-receiver | Xác minh event đối tác. | Truy cập registry/trạng thái event. | Tự cấp quyền admin cho caller. |
| payment-signer | Ký lệnh được phê duyệt. | KMS Sign trên key được giao, kiểm tra nghiệp vụ. | KMS Decrypt cho mọi key hoặc quyền sửa IAM. |
| audit-writer | Ghi sự kiện kiểm toán. | Append theo schema. | Tự xóa log/backup. |
| CI deployer | Deploy phạm vi định sẵn. | Permission deploy theo môi trường/ứng dụng. | Thay trust roots hoặc tự cấp cloud-admin. |

### 9.3. Static credentials và short-lived identities

Credential tĩnh dùng chung lâu dài tăng rủi ro bị copy vào image, repository, log hoặc máy cá nhân. Short-lived identity có thể giảm cửa sổ lạm dụng và hỗ trợ rotation, nhưng không tự loại bỏ nguy cơ token bị đánh cắp trong thời hạn còn sống. Phải kết hợp **scope, audience, quyền runtime và khả năng thu hồi/containment**.

## 10. Identity tại trust boundary: một hop khác, một khẳng định khác

Hệ thống phân tán thường có nhiều ranh giới:

~~~mermaid
flowchart LR
    U["Human user A"]
    B["Browser / client"]
    G["Gateway: verify session/token"]
    API["Invoice API: PEP"]
    POL["Policy decision"]
    Q["Queue: authenticated producer"]
    W["Worker: workload identity W"]
    DB[("Multi-tenant DB with scoped role")]
    ST[("Private object storage")]
    U --> B
    B -->|"B1: token + invoiceId"| G
    G -->|"B2: trusted principal context"| API
    API -->|"actor, action, resource"| POL
    API -->|"B3: approved job reference"| Q
    Q -->|"B4: delivery + jobId"| W
    W -->|"B5: workload auth + scoped query"| DB
    W -->|"B6: output write"| ST
~~~

**Mỗi ranh giới hỏi một câu khác nhau:**

- **B1:** Browser có đưa được bằng chứng đăng nhập hợp lệ không? InvoiceId là input do ai kiểm soát?
- **B2:** Backend biết ngữ cảnh identity do gateway xác minh hay chỉ nhận header userId có thể giả?
- **B3:** User A được quyền tạo job với invoice/resource cụ thể không?
- **B4:** Consumer có tin message từ đúng producer, và job còn tồn tại/hợp lệ không?
- **B5:** Worker W được phép truy vấn bảng/tenant nào? Quyền user A có được kiểm tra phù hợp không?
- **B6:** File output thuộc job/tenant nào, ai được tải và ở thời điểm nào?

### 10.1. Không truyền “độ tin cậy” nguyên xi qua nhiều hop

Gateway xác thực user không làm cho toàn bộ JSON body đáng tin. Queue xác thực producer không chứng minh approved=true trong payload là phê duyệt thật. DB chấp nhận workload identity không chứng minh tất cả truy vấn đúng tài nguyên mà user có quyền.

### 10.2. Identity boundary không nhất thiết trùng process boundary

Một monolith có thể xử lý cả user identity và privileged system operation, nên vẫn cần ranh giới logic kiểm soát. Hai microservice khác nhau nhưng dùng chung credential admin có thể không tạo được **ranh giới quyền thực sự**.

## 11. Multi-tenancy: identity và quan hệ thành viên không giống nhau

SaaS có nhiều tenant cần phân biệt rõ:

1. **User identity:** người dùng hoặc account nào đang truy cập?
2. **Tenant identity:** tổ chức/phạm vi dữ liệu nào đang được nói tới?
3. **Membership:** user này có liên kết hợp lệ với tenant đó không?
4. **Role trong tenant:** user được giao quyền gì trong tổ chức đang xét?
5. **Resource ownership:** đối tượng thực tế thuộc tenant/owner nào?
6. **Action:** read, export, approve, share, delete có quyền riêng không?

Không được đánh đồng “user A thuộc tenant A” với “user A có thể xem tất cả đối tượng trong A”, càng không với “user A có quyền ở B”.

### 11.1. Một ví dụ quyết định quyền

~~~text
User identity:
  issuer = corporate-idp
  subject = employee-42

Local account:
  account = acct-73

Membership:
  acct-73 in tenant-A: role = report-reader
  acct-73 in tenant-B: no membership

Requested action:
  export invoice B-93 owned by tenant-B

Result:
  DENY, dù user đã login và biết invoiceId chính xác.
~~~

### 11.2. Tên miền email không tự chứng minh membership

Không nên tự đưa user vào tenant có tên miền email giống domain công ty nếu không có quy trình domain verification, federation mapping và account linking đã được thiết kế. Email có thể là alias, khách hàng được mời từ công ty khác hoặc tài khoản đã chuyển tổ chức.

### 11.3. Tenant ở DB và trong cache

Tenant identity phải có nguồn tin cậy xuyên suốt: metadata resource từ DB, membership từ authoritative store và context request đã xác minh. DB role/RLS, query constraints, cache key và object storage policy phải được đánh giá theo **tenant thật**. Không dùng tenantId tự khai từ client như bằng chứng duy nhất.

## 12. Authorization dựa trên identity và policy

**Authentication** xác nhận danh tính của caller; **authorization** quyết định hành động cụ thể có được phép hay không. Trách nhiệm này cần rõ trong kiến trúc.

### 12.1. RBAC, ABAC và ReBAC

- **RBAC:** quyền theo role, ví dụ report-admin.
- **ABAC:** quyền dựa trên thuộc tính đáng tin, ví dụ department, trạng thái hợp đồng, mức bảo đảm MFA.
- **ReBAC:** quyền theo quan hệ user–resource, ví dụ owner/editor của tài liệu.

Một hệ thống có thể phối hợp cả ba. **Role là một thuộc tính của danh tính trong ngữ cảnh**, không phải năng lực vĩnh viễn có thể dùng trên mọi tài nguyên.

### 12.2. PDP, PEP và nguồn thuộc tính

- **PDP (Policy Decision Point):** đánh giá subject/action/resource/context và trả quyết định.
- **PEP (Policy Enforcement Point):** chặn hoặc cho phép side effect theo quyết định hợp lệ.
- **PIP (Policy Information Point):** nguồn thuộc tính đáng tin như role, membership, owner, state.
- **PAP (Policy Administration Point):** nơi quản trị, review và triển khai policy.

Có thể là những module trong cùng một service hoặc hệ thống phân tán. **Tách decision khỏi enforcement không có nghĩa PEP có thể bỏ qua quyết định khi PDP lỗi**.

### 12.3. Thuộc tính đáng tin và không đáng tin

| Thuộc tính | Nguồn có thẩm quyền | Lời khai không đủ |
|---|---|---|
| subjectId | Token/session đã xác minh và mapping tin cậy. | Body userId hoặc header tùy ý. |
| activeTenant | Membership và lựa chọn server kiểm chứng. | Query tenant=admin. |
| resourceTenant/owner | Metadata DB authoritative. | resourceOwner trong payload. |
| approval state | Workflow/transaction record. | approved=true trong queue. |
| workload service | Platform identity/mTLS theo chính sách. | serviceName="payment-signer". |
| role/group | Directory/role store hoặc claim còn hiệu lực theo policy. | isAdmin=true từ client. |
| authorization decision | PDP/contract tin cậy, gắn đúng request. | JSON effect=ALLOW do caller gửi. |

## 13. Thiết kế principal context khó bị giả mạo

Một API tốt cần chuẩn hóa danh tính đã xác minh trước khi đi vào nghiệp vụ, nhưng **kiểu dữ liệu trong ngôn ngữ lập trình không tự chứng minh nguồn tin cậy**.

### 13.1. Anti-pattern: header làm identity

~~~typescript
// KHÔNG AN TOÀN: bỏ qua tính xác thực và nguồn header.
async function exportReport(req: HttpRequest) {
  return reportService.export({
    userId: req.headers["x-user-id"],
    tenantId: req.headers["x-tenant-id"],
    reportId: req.params.reportId
  });
}
~~~

Nếu một backend có thể được gọi trực tiếp hoặc gateway không loại header giả, người dùng có thể tự nhận là user/tenant khác.

### 13.2. Context có provenance

~~~typescript
type VerifiedPrincipal = Readonly<{
  issuer: string;
  subject: string;
  accountId: string;
  sessionId: string;
  activeTenantId: string;
  authnMethods: readonly string[];
}>;

type ReportAction = "report.read" | "report.export";

async function requestReport(
  principal: VerifiedPrincipal,
  action: ReportAction,
  reportId: string
) {
  // principal chỉ được tạo bởi authentication boundary server-side;
  // reportId đến từ caller vẫn phải được coi là input không tin cậy.
  const resource = await reportRepo.getAuthorizationMetadata(reportId);
  if (!resource) return { status: 404 };

  const result = await authorization.evaluate({
    subject: { issuer: principal.issuer, id: principal.subject },
    accountId: principal.accountId,
    action,
    resource: {
      id: resource.id,
      tenantId: resource.tenantId,
      ownerId: resource.ownerId,
      version: resource.version
    },
    context: { activeTenantId: principal.activeTenantId }
  });

  if (result.effect === "DENY") return { status: 404 };
  if (result.effect !== "ALLOW") return { status: 503 };

  return reportService.performWithinDecision(principal, resource, result);
}
~~~

**Đây là mã minh họa, không phải implementation production.** Cần kiểm tra input, claims và issuer/audience, obligations, exception, recheck sau race, quyền data plane và cách result được liên kết với thao tác thực tế. Không thể coi object hợp cấu trúc VerifiedPrincipal là “đã xác minh” nếu caller có thể tự khởi tạo nó qua JSON.

### 13.3. Tách người yêu cầu và người thực thi trong contract

Với job async, operation cần ít nhất hai tham chiếu riêng:

~~~json
{
  "jobId": "export-172",
  "requestedBy": {
    "issuer": "https://idp.example.test",
    "subject": "user-A",
    "accountId": "acct-A"
  },
  "executorWorkload": "export-worker-prod",
  "resource": {
    "kind": "report",
    "id": "A-17",
    "tenantId": "tenant-A",
    "version": 4
  },
  "action": "report.export",
  "expiresAt": "2026-12-03T07:00:00Z"
}
~~~

Đây là mô hình record do server quản lý, không khuyến nghị đặt toàn bộ vào message cho bất kỳ producer nào tự sửa. **Giá trị của record phụ thuộc vào nguồn có thẩm quyền, quyền ghi, phiên bản, hạn và cách worker xác minh**.

## 14. Identity propagation qua gateway và service-to-service

Khi A gọi service B, cần phân biệt:

- **Transport identity:** service A là bên sở hữu certificate/workload credential của kết nối.
- **End-user identity:** user U đã đăng nhập và khởi tạo request ban đầu.
- **Delegated authority:** quyền hạn chế mà A có thể sử dụng thay U khi gọi B.
- **Execution identity:** B chạy dưới service principal của chính mình.
- **Business authorization:** B có được thực hiện action trên resource này hay không.

Một chuỗi “X-User-Id: U” không tự chứng minh delegation. Nếu dùng trusted proxy headers, cần bảo đảm chỉ proxy đáng tin được đặt chúng, ingress loại giá trị client tự gửi, kênh tới backend được bảo vệ và backend không có đường bypass ngoài policy.

### 14.1. Các cách chuyển ngữ cảnh

- API B tự xác minh access token có audience là B và scope tương ứng.
- A dùng cơ chế token exchange/delegation được IdP cấp, ràng buộc subject, actor, audience và scope theo giao thức.
- A gọi B bằng workload identity; B lấy approved job/resource context server-side và đánh giá quyền của requester theo chính sách.
- Một gateway xây authenticated context được backend tin qua một đường bảo vệ đã thiết kế rõ.

Mỗi cách có tradeoff về khả năng thu hồi, độ trễ, phạm vi quyền và cách audit. **Không chuyển refresh token hoặc bearer credential rộng của user cho mọi downstream vì tiện.**

### 14.2. Confused deputy

Nếu B có quyền đọc tất cả tenant và A có thể yêu cầu B đọc bất kỳ reportId nào bằng một header userId tự khai, B đang sử dụng quyền của mình để làm việc vượt quyền caller. Đó là ví dụ của **confused deputy**. Cắt đường đi bằng **authorization trên actor/resource, delegation hẹp và least-privilege IAM**.

## 15. Delegation, impersonation và account switching

### 15.1. Delegation hợp lệ cần có phạm vi

Một người dùng cho phép worker tạo báo cáo thay mình không cần giao password hoặc session cookie. Có thể lưu **job được phê duyệt** với requester, action, resource, tenant, allowed fields, expiry và policy version; worker dùng identity riêng để thực thi trong phạm vi đó.

Delegation cần trả lời:

1. Ai cấp quyền và bằng chứng nào?
2. Ai nhận quyền, mục đích và action nào?
3. Những resource/tenant nào được phép?
4. Có expiry, revoke và số lần dùng không?
5. Khi requester mất quyền, job tiếp tục hay dừng?
6. Audit ghi cả requester và executor như thế nào?

### 15.2. Impersonation hỗ trợ khách hàng

Một công cụ support có thể cho nhân viên được phê duyệt xem phiên của khách hàng để xử lý sự cố. Nếu chỉ cho operator thay cookie hoặc X-User-Id, hệ thống có thể mất dấu **ai thực sự thao tác**.

Thiết kế an toàn cần:

- Phê duyệt và phạm vi hỗ trợ cụ thể, có thể yêu cầu consent/phê duyệt bổ sung.
- Identity riêng của operator và identity của người được hỗ trợ.
- Quyền hẹp, TTL ngắn, giới hạn action nhạy cảm như payment hoặc export PII.
- Audit có cả actor, subject bị đại diện, lý do và kết quả.
- Cách thoát impersonation rõ, không kéo dài thành session admin ngầm.
- Không bỏ kiểm tra quyền trên tài nguyên chỉ vì support mode được bật.

### 15.3. Break-glass không phải đường bỏ policy vô hình

Trường hợp khẩn cấp có thể cần tài khoản đặc quyền, nhưng phải có owner, điều kiện kích hoạt, thời hạn, MFA/phê duyệt phù hợp, audit độc lập và review sau sự kiện. Một cờ forceAdmin=true từ request hoặc biến môi trường dễ bị sửa không phải thiết kế break-glass an toàn.

## 16. Federation và B2B identity

Trong doanh nghiệp, người dùng có thể đăng nhập qua IdP của chính tổ chức khách hàng. Hệ thống SaaS đóng vai trò **relying party/service provider** đối với những khẳng định danh tính được cấu hình chấp nhận.

### 16.1. Vấn đề cốt lõi là ánh xạ trust

Cần biết:

- IdP/issuer nào được tin cho tenant nào?
- User subject nào tương ứng account nội bộ nào?
- IdP được cấp quyền khẳng định role hoặc group nào?
- Khi người dùng bị xóa khỏi IdP, session/local account được xử lý thế nào?
- Ai được cấu hình federation, thay signing keys, sửa domain và mapping?
- Có tránh ghép user nhầm bằng email hoặc domain không?

### 16.2. Federation không làm tenant authorization tự đúng

Một IdP xác nhận user B là nhân viên công ty X không tự cho user B quyền đọc mọi hồ sơ của X. SaaS vẫn cần quyền trên tài nguyên, vai trò theo tenant và policy nghiệp vụ. Nếu IdP gửi groups/roles, phải xác định **claim nào được tin, phạm vi và độ mới**; không nhận mọi claim tùy ý thành quyền admin toàn nền tảng.

### 16.3. Provisioning và deprovisioning

Các quy trình quản lý tài khoản/nhóm như provisioning qua directory/SCIM có thể giúp đồng bộ lifecycle, nhưng vẫn cần giám sát độ trễ, xung đột và sự cố đồng bộ. Không mặc định “user bị disable ở IdP thì mọi access token, session và job đã cấp lập tức vô hiệu” nếu hệ thống chưa thiết kế tính năng này.

## 17. Identity trong queue, worker và workflow bất đồng bộ

Một message được phát sau khi user đã đăng nhập có thể được xử lý **ở thời điểm khác và bằng danh tính khác**.

~~~mermaid
sequenceDiagram
    participant U as User A
    participant API as Report API / PEP
    participant REG as Job registry
    participant Q as Broker
    participant W as Export worker
    participant P as Policy/State
    participant DB as Database

    U->>API: Request export A-17
    API->>P: Authorize actor, action, report
    P-->>API: ALLOW
    API->>REG: Persist requester + approved scope + expiry
    REG-->>Q: Event with jobId
    Q-->>W: Deliver jobId
    W->>REG: Load server-controlled job state
    W->>P: Revalidate execution policy/state as required
    P-->>W: ALLOW / DENY / ERROR
    alt valid approval and state
      W->>DB: Scoped query as worker identity
    else invalid or indeterminate
      W-->>Q: Reject or bounded retry
    end
~~~

### 17.1. Thực thể nào có quyền?

- **User principal:** được quyền yêu cầu export tài liệu A-17.
- **API workload principal:** được tạo job đã xác minh và publish đúng topic.
- **Broker producer identity:** được phép publish nhưng không tự chứng minh job đúng nghiệp vụ.
- **Worker principal:** được phép chạy exporter với DB role hạn chế.
- **Consumer business context:** job có requester/resource/tenant/version được server ghi và còn hợp lệ.
- **Downloader principal:** có thể phải được kiểm tra **lại** khi tải kết quả.

### 17.2. Không tin identity nằm trong payload do producer kiểm soát

~~~json
{
  "jobId": "export-172",
  "userId": "admin-1",
  "tenantId": "tenant-B",
  "approved": true
}
~~~

Nếu worker đọc userId/tenantId/approved từ JSON này và dùng credential admin để chạy, bất kỳ producer có quyền enqueue cũng có thể giả danh quyền nghiệp vụ. Nên dùng server-side job registry, kiểm chứng provenance, state, resource, action và version. Message càng chứa ít credential nhạy cảm càng dễ kiểm soát exposure.

### 17.3. Retry/replay và quyền thay đổi

Một job được phép lúc tạo có thể không còn được phép lúc thực hiện. Hệ thống phải định nghĩa **chính sách thời gian**: job là grant độc lập có expiry, hay phải kiểm tra membership hiện tại? Lúc download có kiểm tra quyền hiện tại không? Replay từ DLQ có cần approval mới không? Không được để một quyết định ALLOW mặc định kéo dài vô thời hạn.

## 18. Device identity và workload attestation

Không phải mọi danh tính đều đại diện cho user hay process đơn thuần. Một số hệ thống cần phân biệt thiết bị được quản lý, máy chủ tin cậy, môi trường thực thi hoặc trạng thái posture.

### 18.1. Device identity có thể hỗ trợ quyết định nào?

- Thiết bị này có đăng ký/khóa riêng trong hệ thống quản lý không?
- Thiết bị có thuộc tổ chức và chưa bị thu hồi không?
- Một thao tác đặc quyền có yêu cầu thiết bị tuân thủ chính sách không?
- Client hoặc app có đang chạy trong môi trường được phép không?

Chứng chỉ thiết bị hay attestation có thể cung cấp **một loại bằng chứng**, nhưng không tự chứng minh người dùng đang thao tác hợp lệ hoặc thiết bị không bị khai thác. Cần đặt trong ngữ cảnh threat model và độ tin cậy của cơ chế phát hành.

### 18.2. Không xem thông tin môi trường do client tự khai là posture đáng tin

Một header deviceTrusted=true hoặc appVersion gửi trong body không tự có giá trị. Nếu posture là điều kiện quan trọng, cần kiểm tra qua nguồn kiểm soát phù hợp; đồng thời vẫn giữ authorization trên resource và thao tác.

## 19. Lifecycle: tạo, cấp quyền, thay đổi và thu hồi danh tính

Identity design không dừng ở login thành công. Một danh tính có vòng đời:

~~~mermaid
flowchart LR
    A["Register / proof / provision"]
    B["Activate and assign minimum role"]
    C["Authenticate / use"]
    D["Review / change scope"]
    E["Suspend / disable"]
    F["Revoke tokens, sessions, grants"]
    G["Retire / archive with retention policy"]
    A --> B --> C --> D
    D --> C
    C --> E --> F --> G
~~~

### 19.1. Những sự kiện có thể thay quyền

- Nhân viên nghỉ việc hoặc chuyển bộ phận.
- User rời một tenant hoặc bị gỡ khỏi nhóm.
- Thiết bị, passkey hoặc certificate bị thất lạc/lộ.
- Service được đổi nhiệm vụ hoặc tách thành hai workload.
- Plugin bị gỡ cài đặt hoặc thay publisher.
- Đối tác thay signing key hoặc ngừng hợp đồng.
- Tài nguyên đổi owner, tenant, trạng thái hoặc classification.
- Một ứng dụng đổi issuer, audience hoặc chính sách token.

### 19.2. Thu hồi không phải một thao tác duy nhất

Cần phân biệt **disable account, revoke session, revoke refresh token, access token hết hạn, invalidate authorization cache, ngừng job, thu hồi capability URL và rotate workload credential**. Một hành động có thể chưa kéo theo các hành động khác ngay lập tức.

Ví dụ access token tự chứa có hạn sử dụng ngắn có thể được resource server chấp nhận đến khi hết hạn nếu không có cơ chế check revoke thêm; presigned URL có thể còn tải được cho tới expiry; export job đã được phê duyệt có thể chạy theo policy riêng. Những giới hạn phải được **ghi rõ và kiểm thử**.

### 19.3. Quyền JIT/JEA và đặc quyền tạm thời

Với admin hoặc tác vụ hiếm, cân nhắc **just-in-time** (cấp khi cần) và **just-enough access** (cấp đúng phạm vi), có thời hạn, phê duyệt và audit. Không để tài khoản khẩn cấp giữ đặc quyền vô thời hạn chỉ vì nó ít được dùng.

## 20. Identity và trust của chính sách/quản trị

Một người có quyền sửa **role mapping, issuer allowlist, signing key trust, PAP policy hoặc CI/CD deployer role** có thể gián tiếp làm thay đổi ai được coi là ai.

### 20.1. Đường nâng quyền qua control plane

Ví dụ developer không có quyền đọc dữ liệu production nhưng có quyền deploy arbitrary code vào service đang sở hữu DB token production. Quyền deploy này có thể cho khả năng truy cập gián tiếp đáng kể. Một user không có quyền admin nhưng sửa policy chuyển role reader thành admin cũng có thể tự tăng quyền.

Vì vậy cần review:

1. Ai được thêm IdP hoặc thay issuer/trust root?
2. Ai được đổi role mapping/group-to-admin?
3. Ai được cấp hoặc export workload certificate/key?
4. Ai có quyền thay KMS grants và service IAM roles?
5. Ai được deploy identity verifier/authorization middleware?
6. Ai được xóa audit, revoke history hoặc tắt cảnh báo?
7. Chính sách separation of duties và phê duyệt thay đổi là gì?

**Bảo mật danh tính còn phụ thuộc vào danh tính của người quản trị hệ thống danh tính.**

### 20.2. Hạn chế bootstrap trust

Trong quá trình khởi tạo hệ thống có thể cần tài khoản hoặc khóa có quyền mạnh. Cần cơ chế lưu/truy cập đặc biệt, kiểm soát số người biết, chia quyền theo mục đích và cách rotate/khôi phục. Không để bootstrap credential trong source code hoặc image container rồi tiếp tục dùng làm production superuser.

## 21. Privacy: identity không đồng nghĩa phát tán dữ liệu nhận dạng

Identity giúp xác thực và audit, nhưng cũng có nguy cơ tạo **thông tin cá nhân** vượt mục đích.

- Không log access token, refresh token, session cookie hoặc raw PII nếu không cần.
- Chỉ lưu identifier và metadata đủ để đối chiếu vụ việc; bảo vệ mapping tới danh tính thật.
- Giới hạn ai có thể xem lịch sử hoạt động theo user/tenant và retention phù hợp.
- Tránh dùng email làm metric label hoặc correlation ID công khai.
- Không nhúng thông tin danh tính nhạy cảm vào URL dài, object key hoặc topic mà nhiều consumer đọc.
- Khi có nhiều bên/tenant, cân nhắc định danh có phạm vi và khả năng giảm liên kết ngoài mục đích, phù hợp yêu cầu sản phẩm.

### 21.1. Audit nên ghi actor và executor, nhưng không ghi credential

Một record minh họa:

~~~json
{
  "eventType": "REPORT_EXPORT",
  "requestId": "req-732",
  "requester": {
    "identityKey": "trusted-issuer/opaque-user-A",
    "tenantId": "tenant-A"
  },
  "executor": "export-worker-prod",
  "action": "report.export",
  "resourceRef": "report-A-17",
  "decision": "ALLOW",
  "outcome": "COMPLETED"
}
~~~

Log production có thể cần policy version, timestamps, decision ID và operation ID, nhưng không nên chứa plaintext của báo cáo hoặc bearer token. **Kiểm toán không phải nơi lưu toàn bộ dữ liệu nghiệp vụ**.

## 22. Fail secure khi identity hoặc trust không xác định

Những tình huống lỗi có thể làm một hệ thống “chọn cách tiện nhất” và vô tình mở quyền:

| Tình huống | Anti-pattern | Phản ứng an toàn phù hợp |
|---|---|---|
| Token thiếu issuer hoặc issuer không thuộc allowlist. | Dùng sub và tiếp tục. | Không tạo authenticated principal. |
| Token sai audience. | Chấp nhận vì chữ ký hợp lệ. | Từ chối token tại resource API đó. |
| JWT/JWKS validation lỗi. | Decode claims mà không verify. | Không cấp quyền; xử lý lỗi tạm nếu cần. |
| Gateway không truyền user context. | Mặc định system/admin user. | Không thực thi protected action. |
| Không tìm được tenant membership. | Chọn tenant mặc định all. | Không suy đoán quyền; từ chối/lỗi có kiểm soát. |
| PDP timeout. | ALLOW để giữ uptime. | Không có protected side effect nếu thiếu ALLOW hợp lệ. |
| Workload certificate hết hạn. | Bỏ peer verification hoặc chuyển plaintext. | Không tin kênh chưa xác minh; khôi phục identity đúng. |
| Job requester bị thu hồi. | Mặc định mọi job cũ được chạy vô thời hạn. | Áp dụng chính sách thời điểm/grant đã công bố. |
| Callback có chữ ký đúng nhưng mapping account sai. | Tin tenant trong payload. | Chặn side effect trái quyền, xử lý sự kiện không khớp. |
| Token/cert rotation thất bại. | Dùng credential admin tĩnh dự phòng không giới hạn. | Đường khôi phục đã phê duyệt, scope hẹp và audit. |
| Session state giữa hai request bị lẫn. | Tái sử dụng principal trước đó. | Request isolation, reset context và từ chối khi thiếu danh tính. |

**Fail secure** không nhất thiết làm toàn bộ sản phẩm ngừng hoạt động: trang công khai hoặc các tác vụ không phụ thuộc identity có thể vẫn chạy. Nhưng hệ thống không nên tạo quyền truy cập dữ liệu riêng tư khi không thể xác minh đúng principal hoặc quyết định.

## 23. Case study: identity design cho SaaS báo cáo nhiều tenant

Giả sử sản phẩm có:

- Tenant A và tenant B, mỗi tenant có nhân viên và vai trò riêng.
- User Alice thuộc A, chỉ có quyền đọc/xuất một số báo cáo.
- User Bob thuộc B, có quyền tạo và chia sẻ báo cáo của B.
- API Gateway xác thực OIDC, Report API xử lý yêu cầu.
- Queue và Export Worker tạo CSV/PDF, kết quả lưu private object storage.
- Payment provider gửi webhook xác nhận thanh toán.
- Support operator có workflow hỗ trợ giới hạn.
- CI/CD deploy hệ thống và một plugin xử lý PDF.

### 23.1. Thiết kế yếu

~~~mermaid
flowchart TD
    U["User A"]
    GW["Gateway: any valid JWT"]
    API["Report API trusts X-User-Id / X-Tenant"]
    Q["Shared queue with userId and approved flag"]
    W["Export worker uses shared admin service account"]
    DB[("DB all tenants")]
    S[("Shared bucket and long-lived URLs")]
    U --> GW --> API --> Q --> W
    W --> DB
    W --> S
~~~

Các giả định nguy hiểm:

1. Gateway chấp nhận token chỉ vì giải mã được hoặc chữ ký đúng nhưng không kiểm tra đúng issuer/audience.
2. API tin userId/tenantId từ header mà client có thể đặt.
3. Queue chứa approved=true và worker xem đây là quyền.
4. Worker chạy bằng DB superuser dùng chung với payment service.
5. File xuất được tải bằng object ID/link không gắn với job ownership.
6. Audit chỉ ghi tên worker, mất dấu requester.
7. Một user bị disable nhưng job/token/URL cũ chưa có chính sách hết hiệu lực.

### 23.2. Kiến trúc identity rõ ràng

~~~mermaid
flowchart TD
    USER["Human user"]
    PARTNER["External partner"]
    subgraph EDGE["B1: public → authenticated ingress"]
      GW["Gateway: configured issuer/audience validation"]
      WEB["Webhook receiver: trusted partner proof"]
    end
    subgraph APP["B2: identity and business authorization"]
      API["Report API: verified principal + PEP"]
      POL["Policy/PIP: tenant membership and resource ownership"]
      JOB[("Approved job registry + outbox")]
      DOWN["Download broker: current actor and job policy"]
    end
    subgraph EXEC["B3: workload identity and async"]
      Q["Broker: producer/consumer ACL"]
      W["Export worker: distinct scoped identity"]
    end
    subgraph DATA["B4: data plane isolation"]
      DB[("Tenant-scoped database access")]
      OUT[("Private output storage")]
    end
    SUPPORT["Support: audited delegated workflow"]
    AUD[("Audit: actor + executor + outcome")]
    USER -->|"session/access token"| GW
    GW --> API
    API --> POL
    API --> JOB
    JOB --> Q
    Q --> W
    W --> JOB
    W --> POL
    W --> DB
    W --> OUT
    USER --> DOWN
    DOWN --> POL
    DOWN --> OUT
    PARTNER --> WEB
    WEB --> POL
    SUPPORT --> API
    API --> AUD
    W --> AUD
    DOWN --> AUD
~~~

**Đây là sơ đồ trách nhiệm**, không phải chứng minh các control đã được triển khai. Mỗi đường phải được đối chiếu với cấu hình token verifier, service identity, broker ACL, DB role, storage IAM, gateway routing và test thực tế.

### 23.3. Identity contract theo từng bước

| Giai đoạn | Danh tính cần xác minh | Quyền cần thực thi | Thông tin cần giữ |
|---|---|---|---|
| Login | Human user qua IdP/session. | Chưa tự cấp quyền trên report. | Issuer, subject, session và assurance phù hợp. |
| API request | User principal + tenant membership. | report.export trên đúng report A-17. | Actor, action, resource, decision. |
| Publish job | Report API workload identity. | Quyền tạo job/topic; chỉ job đã duyệt. | Job ID, requester, scope, version, expiry. |
| Consume job | Export worker identity + provenance. | Được execute job theo state/policy. | Executor, actor gốc, job constraints. |
| DB read | DB role của worker. | Đọc đúng tenant/report/field. | Data scope, request/job correlation. |
| File write | Storage IAM của worker. | Ghi đúng output object private. | Tenant/job ownership, TTL/retention. |
| Download | Principal người tải hiện tại. | Download file của job theo policy. | User, job, outcome; không lộ URL ngoài scope. |
| Webhook | Đối tác/merchant đã xác minh. | Chỉ update payment theo mapping/state. | Partner issuer, event ID, account mapping. |
| Support | Operator + subject được đại diện. | Quyền support đặc biệt có hạn. | Actor/executor, mục đích, approval, audit. |

### 23.4. Policy thu hồi theo thời gian

Giả sử Alice bị gỡ khỏi tenant A lúc 10:05 sau khi tạo job lúc 10:00. Kiến trúc cần chọn rõ:

- Job export dừng ngay hay được hoàn tất trong phạm vi đã duyệt?
- Ai được tải file lúc 10:07?
- API access token còn hạn có được dùng nếu membership đã bị thu hồi?
- Download link cấp trước đó còn hiệu lực bao lâu?
- Worker xử lý job phát lại ngày hôm sau theo quyết định nào?
- Có thể thu hồi session và những grant/capability nào?

**Không thể kết luận “đã disable Alice nên mọi khả năng truy cập biến mất tức thời” nếu chưa có cơ chế cho từng loại credential và tài nguyên.**

## 24. Threat modeling cho identity: STRIDE và abuse cases

Có thể dùng STRIDE như bộ câu hỏi, không phải danh sách đầy đủ mọi tấn công.

| Nhóm | Câu hỏi với identity | Ví dụ rủi ro |
|---|---|---|
| **Spoofing** | Có thể giả user/service/tenant bằng input hoặc credential không? | X-User-Id tự khai; token sai issuer được chấp nhận. |
| **Tampering** | Có thể sửa role, membership, approval hoặc claims chưa xác minh không? | Mass assignment isAdmin; sửa approved=true trong event. |
| **Repudiation** | Có biết actor thực khi worker sử dụng service account không? | Audit chỉ ghi report-worker-prod. |
| **Information disclosure** | Token, PII, membership hoặc metadata có lộ qua interface/log không? | Log access token; export sai tenant. |
| **Denial of service** | Identity infrastructure có thể bị làm quá tải không? | Login storm, JWKS fetch vô hạn, policy timeout. |
| **Elevation of privilege** | Một caller ít quyền có thể dùng identity mạnh của service khác không? | Generic worker dùng DB admin theo reportId tự khai. |

### 24.1. Một số abuse cases cụ thể

- Người dùng gửi access token phát cho API khác tới Invoice API.
- Attacker đăng ký email trùng một người được mời và hệ thống tự link tài khoản.
- User A đổi tenantId ở query để tải file tenant B.
- Support operator dùng impersonation và xoá dấu vết actor thực.
- Workload staging dùng token/certificate để truy cập production.
- Một producer không có quyền export đưa approved=true vào queue.
- Plugin lấy service token từ biến môi trường và gọi KMS Sign.
- CI/CD role sửa issuer allowlist để tin một IdP do attacker kiểm soát.
- Khi PDP lỗi, một API chuyển sang “system user” để tránh trả 503.
- Access token, session hoặc presigned URL bị ghi trong log và dùng lại.

### 24.2. Kiểm tra độ tin cậy của thuộc tính

Đối với mỗi abuse case, hỏi: **đâu là boundary mà dữ liệu chưa được tin cậy bị nâng thành identity/quyền có hiệu lực?** Thông thường lỗ hổng nằm ở **bước ánh xạ, truyền ngữ cảnh hoặc fallback**, không phải ở thuật toán mã hóa.

## 25. Ma trận kiểm thử identity design

Các bài kiểm thử dưới đây là gợi ý cho môi trường được phép, dùng test IdP/tenant/credential riêng. Không thử trên dữ liệu thật hoặc tài khoản của người khác ngoài phạm vi được cấp.

| ID | Boundary/tình huống | Tiêu chí đạt |
|---|---|---|
| **ID-01** | Client gửi userId/admin qua body. | Không trở thành authenticated principal. |
| **ID-02** | Header X-User-Id/X-Tenant-Id giả tới gateway/backend. | Header client bị loại; backend không tin nếu đi đường phụ. |
| **ID-03** | Token có chữ ký hợp lệ nhưng sai audience. | API từ chối làm access token cho resource này. |
| **ID-04** | Token từ issuer chưa được tin cậy. | Không tạo principal; không tìm key theo URL attacker. |
| **ID-05** | Token hết hạn/chưa có hiệu lực hoặc kiểu sai. | Không cấp quyền cho action nhạy cảm. |
| **ID-06** | JWT bị sửa payload/algorithm hoặc xác minh khóa sai. | Không chấp nhận claims chưa được xác minh. |
| **ID-07** | ID token dùng trực tiếp thay access token cho API. | API từ chối theo token contract. |
| **ID-08** | User A biết ID báo cáo tenant B. | Object authorization từ chối; không lộ data. |
| **ID-09** | User A thuộc tenant nhưng không được phân công report. | Role/relationship policy từ chối theo object. |
| **ID-10** | Client tự chọn activeTenant không có membership. | Tenant switching bị từ chối, session không tăng quyền. |
| **ID-11** | Hai issuer dùng cùng sub/email. | Account mapping không ghép nhầm danh tính. |
| **ID-12** | Recovery/reset hoặc link IdP với email trùng. | Không tiếp quản account nếu thiếu bằng chứng. |
| **ID-13** | User yêu cầu action có step-up nhưng phiên thiếu điều kiện. | Không thực thi trước khi tăng assurance phù hợp. |
| **ID-14** | Session logout hoặc bị revoke. | Không còn dùng session theo policy hiệu lực. |
| **ID-15** | Role/membership bị thu hồi trong khi access token còn hạn. | Hành vi đúng freshness/revocation SLA đã ghi. |
| **ID-16** | Service staging gọi endpoint production. | Trust domain/identity policy ngăn đường ngoài quyền. |
| **ID-17** | Workload mTLS với cert không đúng principal. | Không có quyền operation dù kênh được mã hóa. |
| **ID-18** | Worker thử dùng DB role để đọc tenant/bảng ngoài scope. | IAM/DB policy chặn độc lập tương đối. |
| **ID-19** | API ít quyền gửi lệnh nhạy cảm tới worker đặc quyền. | Worker recheck job/actor/resource trước side effect. |
| **ID-20** | Producer đưa approved=true và userId=admin vào queue. | Không biến payload thành bằng chứng quyền. |
| **ID-21** | Job bị replay sau revoke/hết hạn. | Không execute ngoài chính sách thời điểm. |
| **ID-22** | Worker chạy job hợp lệ và ghi audit. | Audit liên kết requester, executor, resource, outcome. |
| **ID-23** | Support impersonation thiếu phê duyệt/lý do. | Không bắt đầu phiên đại diện, có dấu vết từ chối. |
| **ID-24** | Operator có support mode thử action bị cấm. | Không vượt scope, audit actor thực. |
| **ID-25** | Webhook signed event có tenant/payment mapping sai. | Không sửa tài sản tenant khác. |
| **ID-26** | Federation claim group=admin từ IdP chưa được cấp quyền mapping. | Không thành platform admin. |
| **ID-27** | User bị deprovision từ IdP. | Local membership/session xử lý theo policy và độ trễ định nghĩa. |
| **ID-28** | Plugin thử dùng host token/đọc file ngoài invocation. | Capability broker, runtime identity và IAM chặn. |
| **ID-29** | CI deployer sửa trust root/issuer hoặc IAM không được cấp. | Control-plane policy/changelog chặn và audit. |
| **ID-30** | PDP/IdP/JWKS không khả dụng. | Không fail-open; không có protected side effect. |
| **ID-31** | Cache authorization của user A được dùng cho B. | Không tái sử dụng ALLOW sai subject/tenant/context. |
| **ID-32** | Session context tenant A còn trong connection pool của request B. | Không rò dữ liệu hoặc quyền giữa request. |
| **ID-33** | Log/trace thu thập request chứa sentinel access token. | Không ghi raw token/secret ngoài chính sách. |
| **ID-34** | Capability URL đã hết hạn/đổi resource. | Không dùng được ngoài scope/TTL đã cấp. |
| **ID-35** | User hợp lệ gọi action đúng quyền trên report của mình. | Good path thành công, không bị từ chối giả do test fixture lỗi. |
| **ID-36** | Workload hợp lệ xử lý job đúng identity và scope. | Side effect đúng một logical operation; audit đầy đủ. |

### 25.1. Test identity không chỉ nhìn HTTP status

Một API có thể trả 403 nhưng trước đó đã enqueue job, tạo file, gọi KMS hoặc viết DB. Cần kiểm tra **side effect thực tế**: bản ghi, queue, storage, provider calls, audit và quyền runtime. Một negative test PASS vì worker không chạy là **PASS giả**; cần good-path đối chứng để chứng minh hệ thống thử nghiệm thực sự xử lý được một job hợp lệ.

### 25.2. Ví dụ kiểm thử cross-tenant

~~~typescript
test("user A không export report tenant B qua API và worker", async () => {
  const alice = fixtures.verifiedUserOfTenantA;
  const reportB = fixtures.privateReportOfTenantB;

  const response = await api.requestExport(alice, reportB.id);
  expect([403, 404]).toContain(response.status);

  await testHarness.runConsumersToQuiescence();

  expect(await jobs.hasApprovedExport(alice.accountId, reportB.id))
    .toBe(false);
  expect(await outputStorage.hasExportForUnauthorizedRequest(
    alice.accountId, reportB.id
  )).toBe(false);
  expect(await audit.hasUnauthorizedDataAccess(reportB.id))
    .toBe(false);
});
~~~

**Mã minh họa:** cần định nghĩa các fixture/helper tương ứng, kiểm tra cả direct queue publish và quyền DB/storage của worker trong bài test riêng. Số liệu test nên dùng dữ liệu giả, không dùng credential thật.

### 25.3. Ví dụ kiểm thử issuer/audience

~~~typescript
test("API từ chối token hợp lệ nhưng sai audience", async () => {
  const tokenForDifferentApi = await testIdp.issueAccessToken({
    subject: "user-A",
    audience: "notifications-api",
    scope: "notifications:read"
  });

  const response = await invoiceApi.getInvoice({
    bearerToken: tokenForDifferentApi,
    invoiceId: fixtures.invoiceA.id
  });

  expect(response.status).toBe(401);
  expect(await invoiceStore.wasSensitiveContentReturned()).toBe(false);
});
~~~

Trong thực tế, cách API biểu diễn status phụ thuộc protocol. Điều cần chứng minh là **resource API không coi một credential phát cho audience khác là hợp lệ**, chứ không chỉ so sánh status mà bỏ qua side effect.

## 26. Checklist review identity ở giai đoạn thiết kế

- [ ] Đã nhận diện mọi **human, workload, device, partner, bot, plugin, admin** principals?
- [ ] Mỗi identity thuộc issuer/namespace/trust domain nào, có ID ổn định theo phạm vi không?
- [ ] Có phân biệt **identifier, credential, claim, authentication và authorization**?
- [ ] Phương pháp authN phù hợp mức rủi ro, có xử lý MFA/step-up/recovery?
- [ ] Access token/session được xác minh đúng issuer, audience, expiry, loại và nguồn key?
- [ ] ID token không bị dùng nhầm làm API access token?
- [ ] Danh tính user/tenant có nguồn đáng tin; không tin X-User-Id, email hoặc tenantId tự khai?
- [ ] Phân quyền có subject/action/resource/tenant/context và nguồn resource owner có thẩm quyền?
- [ ] Các service có workload identity và IAM/DB/KMS role riêng, không chia sẻ admin credential?
- [ ] Gateway → backend có đường identity propagation an toàn; có chặn gọi thẳng/bypass?
- [ ] Queue/worker giữ requester và executor tách biệt, recheck job/authorization như chính sách?
- [ ] Federation mapping, account linking và tenant membership có chống nhầm identity?
- [ ] Delegation/impersonation có phạm vi, TTL, audit, actor và lý do?
- [ ] Session/token/cert/grant/job/URL có vòng đời và khả năng revoke rõ?
- [ ] Cache/quyền được cập nhật theo độ mới phù hợp, không dùng ALLOW sai context?
- [ ] Support, CI/CD, PAP, IAM và trust-root administration được xem như quyền nhạy cảm?
- [ ] Không ghi raw token, secret hoặc PII không cần thiết vào log/event/URL?
- [ ] Lỗi IdP/PDP/JWKS/certificate không chuyển thành system principal hoặc ALLOW?
- [ ] Có test user A/B, service identity, direct paths, replay, revoke, side effects và đối chứng ALLOW?
- [ ] Có owner của identity policy, quy trình thay issuer/key/role và thời điểm review lại?

Checklist không thay threat modeling: mỗi yêu cầu phải được đặt trong ngữ cảnh tài sản, mức độ rủi ro và tính khả dụng của hệ thống thật.

## 27. Mẫu ADR: thiết kế identity cho SaaS đa tenant

~~~text
Tiêu đề:
  Identity model cho user, workload và delegated export trong SaaS

Bối cảnh:
  User đăng nhập qua IdP, API dùng token, worker xử lý job async;
  nhiều tenant sử dụng chung queue, DB, object storage và cloud IAM.

Mục tiêu bảo mật:
  Không giả danh user/workload qua input chưa được xác minh.
  Không trộn account/tenant và không dùng role toàn cục sai ngữ cảnh.
  User A không đọc hoặc export tài sản tenant B.
  Worker quyền mạnh không bị dùng làm confused deputy.
  Audit liên kết requester, executor và outcome.

Identity model:
  Human principal = issuer + subject, ánh xạ sang local account.
  Tenant membership/role lấy từ nguồn authoritative.
  ActiveTenant được server kiểm tra theo membership.
  Workload principal riêng theo service + environment/trust domain.
  External partner có issuer/account mapping riêng.

Authentication:
  Token/session được xác minh bằng cơ chế của IdP đã cấu hình.
  Issuer/audience/type/expiry/key verification bắt buộc.
  Privileged operation có step-up khi policy yêu cầu.
  Recovery/linking không được ghép account chỉ qua email.

Authorization:
  PEP tại API, worker, download; PDP/PIP theo ngữ cảnh.
  Subject, action, resource, tenant, version và policy là đầu vào.
  Decision DENY/INDETERMINATE không dẫn tới protected side effect.
  Data plane dùng DB/storage/KMS IAM tối thiểu.

Delegation:
  Approved job registry lưu actor, scope, version, expiry.
  Queue chỉ truyền job reference và provenance; không raw user token.
  Worker dùng identity riêng; recheck theo job lifecycle policy.
  Support impersonation giới hạn, audit cả actor và represented user.

Lifecycle:
  Provision, join/leave tenant, role change, disable, revoke.
  Quy định TTL session/token, cache invalidation, job revoke,
  certificate rotation và capability URL expiry.
  Không tuyên bố revoke tức thì nếu hệ thống không chứng minh.

Trust boundaries:
  B1 browser/IdP -> API; B2 API -> policy/data;
  B3 API -> queue/worker; B4 worker -> DB/storage/KMS;
  B5 partner -> webhook; B6 support/CI-CD -> control plane.

Audit/privacy:
  Ghi issuer/subject reference, actor, executor, action, resource,
  policy decision, outcome; không lưu raw token/secret/PII thừa.
  Audit và trust policy được bảo vệ khỏi runtime ít quyền.

Evidence:
  ID-01..ID-36, threat modeling, good-path/negative/fault tests,
  token issuer-audience verification, tenant A/B, direct queue,
  IAM/DB/URL, federation, impersonation, revoke và logging tests.

Tradeoffs:
  Thêm mapping, token validation và policy checks; giảm nhầm principal.
  Short-lived credentials yêu cầu tự động rotation/recovery tin cậy.
  Revoke policy được cân bằng với latency và availability có phân tích.

Rủi ro còn lại:
  Compromised endpoint/IdP, stolen token còn hạn,
  control-plane privilege, sync delay, external vendor data copy,
  các capability/job cũ chưa bị vô hiệu theo SLA.

Owner:
  Identity/Platform, Security, Domain/API/Worker, SRE.
  Re-review khi thêm IdP, tenant model, role, workload,
  queue/partner, support capability hoặc trust policy.
~~~

## 28. Những hiểu lầm thường gặp

**“Identity chỉ là username hoặc email.”** Đây là identifier có thể thay đổi. Identity cần miền phát hành, ánh xạ, provenance và cơ chế xác minh; email không tự là credential.

**“Đã login thành công thì được truy cập mọi dữ liệu.”** Authentication và authorization là hai bước khác nhau; phải xét action/resource/tenant/context.

**“Token có chữ ký đúng là dùng được ở mọi API.”** API còn phải xác minh issuer, audience, loại token, thời hạn, scope và policy tài nguyên.

**“Có field role=admin trong JWT thì luôn được quyền admin.”** Role phải được tin theo issuer, phạm vi và độ mới; có thể chỉ là admin của một tenant, không phải platform admin.

**“mTLS chứng minh user đã phê duyệt job.”** mTLS có thể chứng minh workload identity, không tự chứng minh end-user action hoặc state nghiệp vụ.

**“Một service account admin chung sẽ đơn giản hóa bảo mật.”** Shared quyền lớn tăng blast radius, làm mất accountability và tạo confused deputy.

**“UserId trong queue đáng tin vì queue nội bộ.”** Message có thể bị giả, sửa, replay hoặc phát từ producer bị chiếm; worker cần nguồn job có thẩm quyền.

**“Impersonation chỉ là thay currentUser.”** Nếu không giữ operator identity, approval, purpose và audit, hệ thống đánh mất trách nhiệm và mở đường leo quyền.

**“User bị disable tại IdP thì mọi quyền biến mất ngay.”** Token, session, cache, job và URL có vòng đời khác nhau; cần thiết kế thu hồi cụ thể.

**“Chỉ cần TypeScript VerifiedPrincipal là đã xác thực.”** Kiểu dữ liệu không chứng minh nguồn/kênh ở runtime; principal phải được tạo bởi trust boundary đáng tin.

**“Federation tự cấp membership đúng tenant.”** IdP có thể xác thực user nhưng quyền và liên kết tenant/resource vẫn do policy của sản phẩm quyết định.

**“Một chứng chỉ workload hợp lệ có nghĩa mọi action nội bộ được phép.”** Danh tính service phải kết hợp authorization và least privilege ở downstream.

**“CORS hoặc IP nội bộ xác minh identity.”** Đây không phải cơ chế chứng minh user/workload có quyền trên tài nguyên.

**“Audit chỉ cần ghi service đã thực thi.”** Cần biết người khởi tạo và người thực thi; không lưu raw token để làm bằng chứng.

**“Chỉ cần làm mạnh login.”** Account recovery, federation linking, token issuance, role admin, queue, job, revoke và control plane có thể là đường tấn công yếu hơn.

## 29. Câu hỏi tự đánh giá

1. Identity khác identifier và credential như thế nào?
2. Vì sao email không phù hợp làm khóa danh tính bảo mật toàn hệ thống nếu không có điều kiện bổ sung?
3. Phân biệt principal, actor/requester và executor trong một job xuất báo cáo.
4. Authentication có tự chứng minh user được tải tài liệu của tenant khác không?
5. Một access token hợp lệ chữ ký nhưng sai audience có được API chấp nhận không? Vì sao?
6. Vì sao ID token không nên được dùng thay access token cho resource API?
7. Một API nhận JWT từ nhiều issuer cần làm rõ các trust anchors và mapping nào?
8. Nếu client tự khai isAdmin=true hoặc X-Tenant-Id=B, vì sao đó không phải bằng chứng quyền?
9. Một user thuộc hai tenant có thể chọn tenant đang hoạt động theo cách an toàn nào?
10. Role admin của tenant khác platform admin như thế nào?
11. Workload identity khác end-user identity ở điểm nào?
12. Vì sao mTLS không thay object-level authorization hoặc approved job registry?
13. Dùng chung một DB superuser giữa report-worker và payment-worker gây rủi ro gì?
14. Một client có quyền publish queue có thể làm consumer quyền cao thực hiện trái quyền bằng cách nào?
15. Tại sao job record nên lưu requester/action/resource/version thay vì chỉ userId/approved trong message?
16. Phân biệt delegation và impersonation; khi nào cần giữ cả actor và represented subject?
17. Support impersonation nên có những giới hạn thời gian, hành động và audit nào?
18. Account linking qua email có thể làm trộn danh tính từ hai IdP như thế nào?
19. Một IdP xác nhận user là nhân viên X có đủ để user đọc tất cả hồ sơ X không?
20. Identity proofing khác authentication như thế nào?
21. Password reset/MFA recovery có thể trở thành đường chiếm tài khoản ra sao?
22. Device identity hoặc attestation có chứng minh thiết bị không bị tấn công không?
23. Khi service staging gọi production, cần những thuộc tính nào để phân biệt miền tin cậy?
24. Khi role user bị thu hồi, những session/token/cache/job/URL nào cần chính sách riêng?
25. Vì sao access token tự chứa và presigned URL có thể vẫn hợp lệ một thời gian sau disable account?
26. Những quyền control plane nào có thể gián tiếp cho phép giả issuer hoặc nâng role?
27. Khi policy service timeout, cách xử lý nào đáp ứng fail secure cho export tài liệu?
28. Vì sao không nên đưa refresh token hoặc user session cookie vào event queue?
29. Một audit tốt cho job cần ghi ai, khi nào, resource, decision và outcome ra sao mà không lộ secret?
30. Hãy nêu ba negative tests chống token confusion/issuer confusion ở API.
31. Hãy thiết kế ba bất biến và ba kiểm thử cross-tenant cho hệ thống Report API → Queue → Export Worker.
32. Lập DFD ghi rõ human principal, workload principal, IdP, PEP, broker, data plane và điểm kiểm tra quyền.
33. Khi user đã có MFA nhưng bị cấp role không phù hợp, nguyên tắc bảo mật nào vẫn bị vi phạm?
34. Viết ADR ngắn cho federation và workload identity của SaaS nhiều tenant, nêu trust, lifecycle, failure và rủi ro còn lại.

**Kết luận:** **Identity trong secure architecture** là cách kiến trúc **biểu diễn, xác minh, truyền và quản trị danh tính của những thực thể có thể hành động**, từ người dùng tới service, thiết bị, integration và operator. Một thiết kế identity tốt không chỉ biết “ai đăng nhập” mà còn phân biệt **ai yêu cầu, ai thực thi, nguồn xác thực nào được tin, quyền nào gắn với action/resource/tenant và lúc nào quyền hết hiệu lực**. Khi kết hợp **nguồn danh tính có thẩm quyền, token/workload verification, federation mapping rõ, delegation hẹp, least privilege, fail secure, authorization không thể bypass, audit và vòng đời thu hồi**, hệ thống giảm nguy cơ giả danh, confused deputy và rò dữ liệu qua ranh giới tin cậy trước khi triển khai.
