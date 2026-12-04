# Policy riêng cho người dùng khách và tài khoản tổ chức

Trong hệ thống OAuth 2.0 và OpenID Connect (OIDC) đa tenant, một ứng dụng có thể phục vụ nhiều tổ chức, người dùng cá nhân và cộng tác viên bên ngoài. Các nhóm này có quan hệ tin cậy, vòng đời tài khoản và quyền truy cập khác nhau. **Người dùng khách (guest)** thường là người thuộc tổ chức khác nhưng được mời vào một tenant tài nguyên; **tài khoản tổ chức (member/workforce account)** thuộc tổ chức quản lý tenant; còn **tài khoản cá nhân (consumer account)** có thể đăng nhập mà không đại diện cho một tổ chức. Danh tính dịch vụ/workload lại là một loại principal riêng, không phải người dùng.

Không thể suy ra quyền chỉ từ việc người dùng đăng nhập thành công hoặc có access token hợp lệ. Resource server phải xác định issuer, subject, tenant đang hoạt động, loại quan hệ thành viên, client, audience, scope và quyền trên object. Một guest có thể được phép đọc một workspace hoặc dự án được chia sẻ nhưng không được truy cập hồ sơ nhân sự, cấu hình quản trị hay dữ liệu tenant khác. Một member cũng không mặc nhiên có quyền quản trị mọi tài nguyên trong tổ chức.

Trong module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, policy đa tenant cần kết hợp xác thực OIDC, authorization OAuth, quản lý membership và ranh giới dữ liệu. OAuth/OIDC không định nghĩa một mô hình tenant thống nhất cho mọi sản phẩm; các claim như `tenant_id`, `tid`, `roles` hoặc `groups` phụ thuộc issuer/profile. Bài học áp dụng cho web, mobile và dịch vụ, không phụ thuộc Java, Spring hoặc Spring Security.

## 1. Phân biệt các loại principal

Trước khi thiết kế policy, cần phân loại đúng principal. Các nhãn “guest”, “member” và “consumer” mô tả quan hệ với tổ chức hoặc tenant; chúng không phải một mức độ tin cậy được bảo đảm bởi OAuth/OIDC.

| Loại principal | Quan hệ với tenant | Ví dụ | Nguyên tắc mặc định |
| --- | --- | --- | --- |
| Member / workforce account | Tài khoản được tổ chức quản lý trực tiếp trong tenant. | Nhân viên, quản trị viên nội bộ. | Quyền dựa trên membership, vai trò, nhóm, trạng thái việc làm và policy của tổ chức. |
| Guest / external collaborator | Danh tính có nguồn gốc bên ngoài nhưng được mời hoặc cấp membership vào tenant tài nguyên. | Nhà thầu, đối tác, khách hàng được chia sẻ workspace. | Quyền giới hạn theo lời mời, mục đích, thời hạn và tài nguyên được chia sẻ. |
| Consumer / personal account | Người dùng cá nhân, không nhất thiết thuộc tổ chức. | Khách hàng đăng nhập bằng tài khoản cá nhân. | Chỉ truy cập dữ liệu cá nhân và tài nguyên được cấp rõ ràng; không mặc nhiên nhận quyền workforce. |
| Workload / service identity | Danh tính của ứng dụng hoặc dịch vụ, không phải con người. | Background worker, API service, automation. | Dùng quyền ứng dụng tối thiểu và policy service-to-service; không giả làm guest/member. |

Một người có thể là member của tenant A, guest của tenant B và đồng thời sở hữu một consumer account riêng. Hệ thống phải biểu diễn quan hệ này theo từng tenant thay vì gắn một nhãn toàn cục vào email hoặc username.

### Tài khoản guest không phải tài khoản yếu hơn về mặt xác thực

Guest có thể xác thực bằng identity provider (IdP) của tổ chức chủ quản, bằng tài khoản cá nhân hoặc một phương thức federation được tenant chấp nhận. Nguồn xác thực có thể mạnh hoặc yếu tùy IdP và chính sách. Guest cần bị giới hạn quyền theo quan hệ với tenant tài nguyên, nhưng không nên mặc định rằng mọi guest đều có xác thực kém hơn member.

Ngược lại, việc một guest dùng IdP doanh nghiệp hoặc có MFA cũng không tự động cấp quyền member. Xác thực chứng minh một danh tính theo issuer; membership và authorization xác định danh tính đó được làm gì trong tenant.

## 2. Home tenant và resource tenant

Trong mô hình B2B, cần phân biệt:

- **Home tenant:** tổ chức hoặc identity domain quản lý danh tính gốc của người dùng.
- **Resource tenant:** tổ chức sở hữu ứng dụng, API hoặc dữ liệu mà người dùng muốn truy cập.

Ví dụ, nhân viên của đối tác `partner.example` được mời vào workspace của `company.example`. Danh tính gốc do home tenant của đối tác quản lý, nhưng quyền đọc workspace được cấp trong resource tenant của công ty.

```mermaid
flowchart LR
    U[Người dùng thuộc đối tác] --> H[Home tenant / IdP của đối tác]
    H -->|Xác thực và federation| R[Resource tenant của công ty]
    R --> M[Guest membership và policy]
    M --> A[Ứng dụng / Resource Server]
    A --> D[Workspace được chia sẻ]
```

Resource tenant phải xác minh rằng issuer và subject được chấp nhận, người dùng đã được mời hoặc có membership hợp lệ, và quyền được cấp chỉ trong phạm vi resource tenant. Không được coi việc home tenant đã xác thực người dùng là bằng chứng rằng người đó có quyền truy cập mọi dữ liệu của resource tenant.

Một số nền tảng tạo một guest principal/object nội bộ trong resource tenant để ánh xạ tới danh tính bên ngoài. Khi đó, cần lưu rõ liên kết giữa danh tính gốc `(iss, sub)` và guest principal trong tenant đích. Không dùng email làm khóa liên kết duy nhất.

## 3. Issuer và subject phải được ràng buộc đúng

Trong OIDC, `sub` là định danh subject trong phạm vi issuer. Hai issuer khác nhau có thể phát hành cùng giá trị `sub` cho hai người khác nhau. Vì vậy, khóa danh tính nên dựa trên cặp `(iss, sub)` theo issuer tin cậy, không chỉ dựa vào `sub`, email, display name hoặc username.

Ví dụ:

```json
{
  "iss": "https://idp.partner.example",
  "sub": "00u-18492",
  "aud": "collaboration-client",
  "exp": 1796385600
}
```

Đây là danh tính do issuer `https://idp.partner.example` khẳng định. Resource tenant cần có một bản ghi membership riêng, ví dụ:

```text
resource_tenant: company-01
external_identity:
  issuer: https://idp.partner.example
  subject: 00u-18492
membership_type: guest
status: active
```

Nếu cùng email được xác thực bởi issuer khác, không tự động gộp hai identity record. Email có thể thay đổi, được tái sử dụng hoặc chưa được xác minh; ngay cả email đã xác minh cũng không thay thế một quy trình account linking có bằng chứng và consent phù hợp.

### Pairwise subject và account linking

OIDC có thể dùng pairwise subject identifier để một RP nhận `sub` khác nhau theo sector/client. Vì vậy, không giả định một người có cùng `sub` ở mọi ứng dụng. Nếu cần liên kết cùng một người qua nhiều client hoặc tenant, phải dùng cơ chế liên kết danh tính được issuer hỗ trợ hoặc quy trình xác minh riêng, có audit và kiểm soát chiếm đoạt tài khoản.

Không tự suy luận rằng hai tài khoản thuộc cùng người chỉ vì cùng email, tên hoặc số điện thoại. Khi liên kết account, cần xác minh quyền kiểm soát cả hai tài khoản theo chính sách, xử lý xung đột và cho phép gỡ liên kết khi cần.

## 4. Tenant discovery và chọn đúng nơi xác thực

Một ứng dụng phục vụ nhiều tổ chức có thể cần xác định IdP hoặc tenant trước khi chuyển người dùng đến authorization endpoint. Cách phổ biến là người dùng nhập email/tên tổ chức, chọn workspace hoặc dùng một domain hint để gợi ý home realm.

Các giá trị này chỉ là tín hiệu định tuyến. Chúng không phải bằng chứng xác thực và không được dùng để tự cấp quyền. Ví dụ, domain `partner.example` có thể gợi ý IdP của đối tác, nhưng server vẫn phải kiểm tra issuer trả về có thuộc danh sách tin cậy và có được phép cho client/tenant đó hay không.

Thực hành an toàn:

- Dùng danh sách issuer/tenant đã onboarding và được quản trị.
- Ràng buộc authorization transaction với issuer dự kiến, client ID, redirect URI, state và PKCE verifier.
- Xác minh `iss` trong response/token theo issuer của transaction; không chọn issuer từ token chưa xác minh.
- Chỉ lấy discovery metadata/JWKS từ endpoint đã được tin cậy hoặc được quản trị viên phê duyệt.
- Không cho query parameter như `tenant`, `domain_hint` hoặc `idp` thay đổi trust configuration.
- Khi không xác định được tenant/issuer, yêu cầu người dùng chọn lại hoặc từ chối; không fallback sang issuer bất kỳ.

Nếu một client hỗ trợ nhiều issuer, cần chống authorization server mix-up: mỗi giao dịch lưu issuer dự kiến và chỉ đổi authorization code tại token endpoint của issuer đó.

## 5. Policy riêng cho member và guest

Policy nên phân biệt quyền theo loại membership, mục đích truy cập và tài nguyên. Một ma trận khởi đầu:

| Hành động/tài nguyên | Member | Guest | Ghi chú |
| --- | --- | --- | --- |
| Hồ sơ cá nhân của chính mình | Cho phép theo policy tài khoản. | Cho phép trong phạm vi hồ sơ guest. | Không cho sửa thuộc tính do tổ chức quản lý nếu không được ủy quyền. |
| Workspace được chia sẻ | Theo vai trò và membership. | Chỉ trong workspace/nhóm được mời. | Guest không có quyền đọc toàn bộ tenant chỉ vì đã đăng nhập. |
| Danh bạ nội bộ | Theo policy tổ chức. | Mặc định hạn chế hoặc chỉ hiển thị thông tin cần thiết. | Tránh lộ email, sơ đồ tổ chức và thông tin nhân sự. |
| Báo cáo tài chính/nhân sự | Theo vai trò và object policy. | Mặc định từ chối trừ khi được cấp rõ ràng. | Dữ liệu nhạy cảm cần phê duyệt riêng. |
| Quản lý thành viên/role | Chỉ role quản trị được cấp. | Mặc định từ chối. | Guest không tự mời hoặc nâng quyền người khác. |
| Cấu hình tenant và security | Role quản trị phù hợp. | Từ chối theo mặc định. | Quyền quản trị không suy ra từ IdP bên ngoài. |
| API service-to-service | Dùng workload identity và application permission. | Không áp dụng. | Không dùng guest user làm danh tính dịch vụ. |

Đây là baseline, không phải quy tắc bắt buộc cho mọi sản phẩm. Một đối tác có thể được cấp quyền quản trị workspace cụ thể, nhưng quyền đó cần được gán có chủ đích và giới hạn ở đúng object/tenant.

### Không dùng một role “external” chung cho mọi guest

Guest có thể là nhà thầu IT, kiểm toán viên, khách hàng, nhà cung cấp hoặc cộng tác viên dự án. Các vai trò này có mục đích và mức truy cập khác nhau. Nên dùng role/relationship theo công việc, chẳng hạn `project-reviewer`, `support-contact` hoặc `workspace-editor`, kết hợp resource-level policy. Không cấp một role `external-user` có quyền rộng cho mọi người bên ngoài.

## 6. Membership và vòng đời lời mời

Guest access thường bắt đầu bằng invitation hoặc một quy trình onboarding có phê duyệt. Invitation cần gắn với resource tenant, người mời, người được mời, mục đích, nhóm/tài nguyên, thời hạn và trạng thái.

Một vòng đời điển hình:

1. Người trong tenant yêu cầu mời cộng tác viên và nêu mục đích truy cập.
2. Policy kiểm tra người mời có quyền mời guest và tài nguyên có cho phép chia sẻ bên ngoài không.
3. Hệ thống gửi lời mời tới địa chỉ/identity được chỉ định, với token invitation ngẫu nhiên, một lần và có hạn.
4. Người nhận xác thực tại IdP được chấp nhận và chứng minh quyền kiểm soát identity được mời.
5. Resource tenant liên kết identity đã xác minh với guest membership; nếu identity không khớp, không tự động redeem lời mời.
6. Người có thẩm quyền phê duyệt role/resource nếu policy yêu cầu.
7. Membership được kích hoạt với quyền và thời hạn cụ thể.
8. Đến hạn hoặc khi mục đích kết thúc, membership bị thu hồi; session, grant và token liên quan được xử lý theo policy.

Không coi việc nhận email hoặc biết invitation URL là đủ để chứng minh người dùng là đúng người được mời. Link invitation phải có entropy cao, thời hạn ngắn, chỉ dùng một lần và không chứa quyền lâu dài. Nếu email được chuyển tiếp, người khác không được tự động nhận quyền chỉ vì họ mở được link.

## 7. Consent và quyền ứng dụng theo tenant

OAuth phân biệt quyền delegated thay mặt người dùng và application permissions mà ứng dụng dùng bằng danh tính của chính nó. Trong môi trường tổ chức, tenant administrator có thể cần phê duyệt quyền ứng dụng ảnh hưởng đến nhiều người dùng hoặc dữ liệu tổ chức.

| Loại quyền | Chủ thể cấp/ủy quyền | Ví dụ | Kiểm soát |
| --- | --- | --- | --- |
| Delegated permission | Người dùng, đôi khi cần admin consent theo policy. | Ứng dụng đọc lịch của người dùng đang đăng nhập. | Scope và consent gắn với user/client/tenant; resource server vẫn kiểm tra quyền object. |
| Application permission | Quản trị viên hoặc quy trình quản trị tenant cấp cho ứng dụng. | Service đọc dữ liệu theo lịch chạy nền. | Quyền rộng cần phê duyệt, owner, giới hạn resource và audit. |
| Guest delegated access | Guest đồng ý hoặc được cấp theo policy tổ chức. | Đọc workspace đã chia sẻ. | Guest chỉ được truy cập tài nguyên được mời và policy cho phép. |

Admin consent không có nghĩa ứng dụng được phép truy cập mọi dữ liệu không giới hạn. Resource server phải áp dụng scope, role, tenant, object-level authorization và điều kiện nghiệp vụ. Cũng cần có cách xem lại, thu hồi consent và đánh giá ảnh hưởng khi ứng dụng thay đổi scope.

Không dùng `prompt=consent` như một cách ép người dùng chấp thuận quyền không cần thiết. Consent screen cần hiển thị ứng dụng, nhà phát hành, resource và quyền theo cách rõ ràng. Các quyền nhạy cảm cần giải thích mục đích và chỉ yêu cầu khi tính năng thực sự cần.

## 8. Claim trong token và tenant context

Access token có thể chứa claim để resource server xác định subject, client, audience, scope, tenant hoặc role. Tuy nhiên, OAuth/OIDC core không chuẩn hóa một claim tenant chung cho mọi issuer. Một số nền tảng dùng `tid`, một số dùng `tenant_id`, `org_id`, group/role claim hoặc một cơ chế riêng.

Ví dụ minh họa:

```json
{
  "iss": "https://identity.example.com/tenant/company-01",
  "sub": "guest-7391",
  "aud": "https://workspace.api.example",
  "scope": "workspace.read",
  "tenant_id": "company-01",
  "membership_type": "guest",
  "exp": 1796385600
}
```

Các claim `tenant_id` và `membership_type` trong ví dụ là claim riêng của profile minh họa, không phải claim bắt buộc của OAuth/OIDC. Resource server chỉ được tin chúng nếu issuer đã được xác minh, claim có định nghĩa và nguồn phát hành có thẩm quyền.

### Phân biệt home tenant và resource tenant trong token

Một token có thể cần thể hiện tenant của danh tính gốc và tenant đang truy cập. Không được dùng một trường mơ hồ cho cả hai ý nghĩa. Nếu profile triển khai cần cả hai, hãy định nghĩa rõ:

- Tenant quản lý identity/home organization.
- Tenant sở hữu resource mà request đang truy cập.
- Membership/role của subject trong resource tenant.
- Issuer phát hành claim và cách resource server xác minh.

Không suy ra resource tenant từ email domain hoặc home tenant. Một guest có thể thuộc home tenant A nhưng đang được cấp quyền trong resource tenant B.

## 9. Authorization phải kiểm tra tenant và object

Token hợp lệ và có scope `workspace.read` không có nghĩa guest được đọc mọi workspace. Mỗi request cần xác minh:

1. Token được cấp bởi issuer tin cậy và dành cho API hiện tại (`aud`).
2. Subject được ánh xạ tới identity record đúng theo `(iss, sub)`.
3. Membership trong resource tenant còn hoạt động và chưa hết hạn.
4. Principal thuộc loại member/guest/consumer/workload nào theo record đáng tin cậy.
5. Principal có role hoặc relationship phù hợp với action.
6. Object thuộc tenant đang hoạt động và nằm trong phạm vi được chia sẻ.
7. Trạng thái object và điều kiện nghiệp vụ cho phép hành động.

Ví dụ truy vấn đọc workspace cần đưa tenant và quan hệ chia sẻ vào điều kiện:

```sql
SELECT w.workspace_id, w.name
FROM workspaces w
JOIN workspace_memberships m
  ON m.tenant_id = w.tenant_id
 AND m.workspace_id = w.workspace_id
WHERE w.tenant_id = :verified_resource_tenant
  AND w.workspace_id = :requested_workspace
  AND m.subject_key = :verified_issuer_subject
  AND m.status = 'active'
  AND m.expires_at > CURRENT_TIMESTAMP;
```

Đây là ví dụ khái niệm. Policy thực tế có thể dựa trên guest principal nội bộ thay vì issuer-subject trực tiếp. Điểm quan trọng là tenant context và membership phải đến từ nguồn đã xác minh, không lấy quyền từ `tenant_id` do client gửi.

## 10. Policy theo loại dữ liệu và mức nhạy cảm

Guest access nên được xác định theo dữ liệu và mục đích, không chỉ theo tên role. Ví dụ:

| Phân loại dữ liệu | Member | Guest | Điều kiện bổ sung |
| --- | --- | --- | --- |
| Tài liệu dự án được chia sẻ | Theo project role. | Chỉ tài liệu thuộc dự án được mời. | Có thể hạn chế download/export. |
| Tài liệu nội bộ chung | Theo nhóm và policy tổ chức. | Từ chối mặc định. | Cần chia sẻ rõ ràng nếu có nhu cầu. |
| Dữ liệu khách hàng | Theo nhiệm vụ và quyền nghiệp vụ. | Chỉ dữ liệu cần cho hợp đồng/case được giao. | Tenant, object và purpose binding. |
| Nhân sự, payroll, bảo mật | Role chuyên biệt. | Từ chối mặc định. | Phê duyệt riêng, step-up auth và audit. |
| Cấu hình tenant | Tenant administrator. | Từ chối mặc định. | Không cho guest tự thay đổi trust/federation. |

Các biện pháp bổ sung có thể gồm read-only, watermark, hạn chế tải xuống, session timeout ngắn, yêu cầu MFA/step-up, thiết bị tuân thủ, mạng tin cậy hoặc phê duyệt cho thao tác nhạy cảm. Các điều kiện này nên được thực thi tại policy layer và resource server, không chỉ ẩn nút trên giao diện.

## 11. Điều kiện xác thực và mức bảo đảm

Tổ chức có thể yêu cầu mức xác thực khác nhau theo loại principal hoặc độ nhạy cảm của hành động. Ví dụ, truy cập tài liệu dự án có thể chấp nhận MFA từ home IdP đã được tin cậy; thao tác quản trị tenant có thể yêu cầu step-up authentication theo policy resource tenant.

Các claim OIDC như `acr`, `amr` hoặc `auth_time` có thể giúp RP đánh giá ngữ cảnh xác thực nếu issuer hỗ trợ và có semantics được thống nhất. Không được diễn giải một giá trị `amr` tùy ý thành “MFA mạnh” nếu không có mapping và trust agreement rõ ràng.

Resource tenant cần xác định:

- IdP nào được chấp nhận cho loại guest/member cụ thể.
- Mức assurance tối thiểu cho dữ liệu/hành động nhạy cảm.
- Có yêu cầu xác thực lại hoặc step-up khi quyền thay đổi không.
- Thời gian tối đa từ lần xác thực gần nhất (`auth_time`) nếu policy yêu cầu.
- Cách xử lý khi home IdP không cung cấp claim assurance cần thiết.

Không tự hạ yêu cầu MFA chỉ vì guest không thuộc hạ tầng danh tính nội bộ. Nếu IdP bên ngoài không đáp ứng yêu cầu, có thể yêu cầu phương thức xác thực bổ sung hoặc từ chối truy cập dữ liệu nhạy cảm.

## 12. Federation và quản lý issuer tin cậy

Khi cho phép nhiều tổ chức đăng nhập, resource tenant cần quản lý danh sách issuer/IdP tin cậy và điều kiện onboarding. Không bật trust với mọi issuer chỉ vì họ có endpoint OIDC hợp lệ.

Quy trình onboarding IdP có thể gồm:

1. Xác minh tổ chức và domain bằng quy trình độc lập.
2. Thu thập issuer và metadata từ kênh quản trị đáng tin cậy.
3. Kiểm tra issuer, authorization endpoint, token endpoint, JWKS URI và TLS.
4. Đăng ký client/redirect URI và phương thức client authentication phù hợp.
5. Thống nhất claim mapping, subject identifier, assurance và logout behavior.
6. Kiểm thử key rotation, issuer mismatch, audience mismatch và lỗi discovery.
7. Phê duyệt, gán owner và lịch rà soát trust.

Domain hint hoặc email suffix chỉ có thể giúp chọn IdP; không đủ để xác minh tổ chức hoặc cấp quyền guest. Nếu issuer thay đổi hoặc metadata không thể xác minh, dừng flow và yêu cầu quy trình quản trị xử lý.

## 13. Quản lý thay đổi và thu hồi guest membership

Guest access thường có mục đích và thời hạn. Resource tenant cần quản lý vòng đời từ lúc mời đến khi thu hồi:

- Gắn sponsor/owner nội bộ chịu trách nhiệm cho từng guest.
- Lưu mục đích, resource, role, ngày bắt đầu và ngày hết hạn.
- Yêu cầu owner gia hạn nếu cộng tác tiếp tục.
- Rà soát guest không hoạt động hoặc không còn quan hệ hợp đồng.
- Thu hồi membership khi dự án kết thúc, sponsor rời tổ chức hoặc có dấu hiệu rủi ro.
- Thu hồi session/grant/token liên quan theo khả năng AS và resource server.
- Xóa hoặc ẩn danh dữ liệu theo retention policy; không xóa audit cần thiết cho điều tra.

SCIM hoặc provisioning API có thể đồng bộ user/group lifecycle giữa các hệ thống nếu được hỗ trợ. Tuy nhiên, deprovisioning ở home tenant không tự động bảo đảm resource tenant đã thu hồi mọi session/token. Cần xác định sự kiện nào được truyền, thời gian đồng bộ và cách xử lý khi connector lỗi.

Nếu access token là JWT được xác minh cục bộ, token có thể còn hiệu lực tới `exp` sau khi membership bị thu hồi. Với tài nguyên nhạy cảm, cân nhắc access token TTL ngắn, introspection, denylist/session version hoặc kiểm tra membership hiện tại.

## 14. Workload identity và application permission trong tenant

Ứng dụng nền hoặc service-to-service nên dùng workload identity/client registration riêng. Không tạo một “guest service account” dùng chung để chạy automation.

Các nguyên tắc:

- Mỗi workload có identity riêng, owner và môi trường rõ ràng.
- Application permission được cấp theo tenant và resource cụ thể.
- Admin consent phải có phê duyệt, scope tối thiểu và lịch rà soát.
- Credential được bảo vệ bằng KMS/HSM, workload federation hoặc secret manager.
- Token có audience hẹp và TTL phù hợp.
- Resource server phân biệt app-only token với delegated user token theo profile/claim đã định nghĩa.
- Không giả định app-only permission tương đương quyền của member hoặc guest.

Một workload có thể được phép xử lý dữ liệu nhiều tenant, nhưng đó là quyền service-level đặc biệt, cần policy, isolation và audit riêng. Không suy ra quyền cross-tenant chỉ vì workload chạy trong cùng cluster hoặc dùng cùng client ID.

## 15. Threat scenario: giả mạo tenant qua request parameter

API nhận:

```http
GET /api/workspaces/finance
X-Tenant-ID: tenant-victim
Authorization: Bearer <access-token>
```

Nếu server tin trực tiếp `X-Tenant-ID`, một guest của tenant A có thể đổi header thành tenant B. Dù access token hợp lệ, API có thể truy vấn nhầm dữ liệu tenant B.

Phòng vệ:

- Xác minh token và xác định principal.
- Lấy tenant context từ membership/claim có nguồn tin cậy.
- Nếu client chọn tenant, kiểm tra membership của subject trong tenant đó.
- Đưa tenant predicate vào truy vấn dữ liệu.
- Kiểm tra object-level permission và log quyết định.

Header/query/body chỉ là input; không phải bằng chứng membership.

## 16. Threat scenario: account linking sai do trùng email

Một guest được mời tới `person@example.com`. Kẻ tấn công kiểm soát một IdP khác cũng phát hành email đó hoặc email chưa được xác minh. Nếu hệ thống tự gộp tài khoản theo email, attacker có thể nhận guest membership hoặc dữ liệu đã chia sẻ cho người khác.

Phòng vệ:

- Liên kết theo `(iss, sub)` đã xác minh và record invitation.
- Xác minh đúng identity được mời; không chỉ so sánh email.
- Yêu cầu xác nhận/step-up khi thay đổi identity binding.
- Không tự động merge khi issuer thay đổi hoặc pairwise subject khác.
- Audit thao tác link/unlink và cho phép khôi phục khi phát hiện nhầm.

## 17. Threat scenario: guest giữ quyền sau khi hợp đồng kết thúc

Guest được mời vào dự án trong 90 ngày. Dự án kết thúc nhưng membership không có expiry hoặc sponsor không rà soát. Guest vẫn có thể truy cập tài liệu qua session cũ hoặc access token chưa hết hạn.

Phòng vệ:

- Bắt buộc có sponsor, purpose và expiry cho guest access.
- Tự động nhắc owner rà soát trước hạn.
- Thu hồi membership và session khi kết thúc mục đích.
- Thu hồi refresh token/grant theo khả năng AS.
- Giảm TTL access token hoặc kiểm tra membership hiện tại cho dữ liệu nhạy cảm.
- Rà soát cache, signed URL, background job và dữ liệu export.

## 18. Threat scenario: guest được cấp application permission quá rộng

Một guest được cấp role cộng tác viên nhưng ứng dụng lại dùng client credential có application permission đọc toàn bộ dữ liệu tenant. Nếu backend không ràng buộc thao tác với guest subject và resource policy, guest có thể kích hoạt dịch vụ thực hiện hành động bằng quyền ứng dụng rộng hơn quyền của họ.

Phòng vệ:

- Tách delegated user flow khỏi app-only workload flow.
- Không để endpoint người dùng gọi có thể tùy ý sử dụng quyền ứng dụng rộng.
- Kiểm tra subject/tenant/object trước khi workload thực hiện thao tác.
- Giới hạn application permission và resource/audience.
- Audit cả user principal lẫn workload actor.

## 19. Kiểm thử policy cho guest và organizational account

Kiểm thử cần bao gồm cả luồng đúng và luồng bị từ chối:

| Principal | Tenant context | Resource/action | Kết quả mong đợi |
| --- | --- | --- | --- |
| Member active | Tenant A | Đọc tài liệu thuộc nhóm được cấp | Cho phép nếu role/relationship phù hợp. |
| Guest active | Tenant A | Đọc workspace được mời | Cho phép trong phạm vi invitation. |
| Guest active | Tenant A | Đọc workspace không được chia sẻ | Từ chối. |
| Guest hết hạn | Tenant A | Đọc tài liệu cũ | Từ chối; xử lý session/token theo policy. |
| Guest từ home tenant B | Resource tenant A | Truy cập dữ liệu tenant B | Từ chối nếu không có membership/policy tương ứng. |
| Consumer account | Tenant A | Truy cập workforce admin API | Từ chối theo mặc định. |
| Member tenant A | Tenant B | Truy cập object tenant B | Từ chối nếu không có membership tại B. |
| Guest với email trùng nhưng issuer khác | Tenant A | Redeem invitation đã gửi cho identity khác | Từ chối hoặc yêu cầu xác minh liên kết. |
| Workload identity | Tenant A | Gọi API bằng application permission được cấp | Cho phép đúng resource/scope; audit theo workload. |
| Guest | Tenant A | Yêu cầu application permission/admin consent | Từ chối; guest không tự cấp quyền tenant-wide. |

Các ca kiểm thử bổ sung:

- Thay `tenant_id` trong header, query, path và body.
- Dùng token đúng chữ ký nhưng sai issuer hoặc audience.
- Dùng token có `sub` trùng giữa hai issuer.
- Thay domain hint hoặc IdP selection để thử issuer mix-up.
- Replay invitation, redeem invitation bằng email/identity khác.
- Thử account linking khi email trùng, đổi hoặc chưa verified.
- Thu hồi membership trong lúc access token vẫn còn hạn.
- Thay đổi group/role và kiểm tra cache/claim cũ.
- Kiểm tra consent delegated và application permissions riêng biệt.
- Kiểm tra guest truy cập nested object, export, download, search và background job.

## 20. Checklist thiết kế policy đa tenant

- [ ] Phân loại member, guest, consumer và workload identity riêng biệt.
- [ ] Phân biệt home tenant với resource tenant.
- [ ] Xác minh issuer tin cậy và ràng buộc identity theo `(iss, sub)`.
- [ ] Không tự động account-link chỉ bằng email, username hoặc display name.
- [ ] Dùng domain hint/tenant selection làm định tuyến, không làm bằng chứng authorization.
- [ ] Lưu guest membership, sponsor, purpose, role/resource và expiry.
- [ ] Xác minh invitation gắn với đúng identity được mời, có expiry và one-time use.
- [ ] Đặt baseline guest quyền hẹp; cấp quyền theo workspace/project/object cụ thể.
- [ ] Tách delegated permissions khỏi application permissions.
- [ ] Yêu cầu admin consent có kiểm soát cho quyền ứng dụng tenant-wide.
- [ ] Chỉ tin tenant/role/group claim từ issuer và profile đã xác minh.
- [ ] Resource server kiểm tra audience, membership, tenant boundary và object-level authorization.
- [ ] Không tin tenant ID do client tự gửi nếu chưa đối chiếu membership.
- [ ] Áp dụng assurance/step-up theo độ nhạy cảm của dữ liệu và hành động.
- [ ] Có quy trình deprovision, thu hồi session/grant/token và xử lý token còn hạn.
- [ ] Dùng workload identity riêng cho service-to-service, không giả làm user.
- [ ] Audit invitation, account linking, consent, tenant switching và quyền cross-tenant.
- [ ] Kiểm thử guest/member/consumer/workload và các tình huống issuer, tenant, object sai.

Policy đa tenant an toàn bắt đầu bằng việc xác định đúng danh tính và quan hệ của nó với tenant đang sở hữu tài nguyên. Guest được xác thực bởi home IdP nhưng chỉ có quyền trong resource tenant khi membership và policy tại tenant đó cho phép. Member cũng chỉ có quyền theo vai trò và object cụ thể. Khi tách rõ issuer, subject, tenant, consent, delegated/app permission và vòng đời membership, hệ thống giảm nguy cơ giả mạo tenant, account linking sai và guest giữ quyền quá hạn.
