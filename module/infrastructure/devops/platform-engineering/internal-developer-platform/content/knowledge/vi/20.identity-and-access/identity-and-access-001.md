# Tích hợp danh tính tổ chức và đăng nhập thống nhất

Internal Developer Platform (IDP) phục vụ nhiều nhóm phát triển, chủ sở hữu dịch vụ và nhân sự vận hành trong cùng một tổ chức. Người dùng cần truy cập portal, API và CLI bằng danh tính công việc đã được tổ chức quản lý; quyền truy cập phải phản ánh nhóm, vai trò và trạng thái làm việc hiện tại. Nếu IDP tự tạo tài khoản và mật khẩu riêng cho từng người, tổ chức sẽ phải quản lý nhiều nguồn danh tính, khó thu hồi quyền khi nhân sự chuyển nhóm hoặc nghỉ việc và khó áp dụng nhất quán các yêu cầu xác thực như MFA.

Tích hợp danh tính tổ chức và đăng nhập thống nhất (Single Sign-On, SSO) cho phép IDP tin cậy một Identity Provider (IdP) của tổ chức để xác thực người dùng. IDP đóng vai trò Relying Party hoặc Service Provider, nhận kết quả xác thực, ánh xạ danh tính vào tài khoản nội bộ và áp dụng authorization cho từng hành động. SSO giải quyết việc xác minh danh tính và phiên đăng nhập; nó không tự động quyết định người dùng được tạo dịch vụ, triển khai production hay đọc secret nào. Những quyền đó vẫn cần được quản lý bằng policy của IDP.

## 1. Phân biệt danh tính, xác thực và ủy quyền

Một tích hợp SSO an toàn cần tách ba khái niệm:

- **Identity (danh tính):** định danh ổn định của người hoặc workload, cùng các thuộc tính như tên hiển thị, email công việc, nhóm và tổ chức.
- **Authentication (xác thực):** xác minh chủ thể đang đăng nhập là ai, thường thông qua IdP, MFA và các chính sách truy cập của tổ chức.
- **Authorization (ủy quyền):** quyết định danh tính đã xác thực được phép thực hiện hành động nào trên service, project, environment hoặc tài nguyên nào.

Ví dụ, nhân viên đăng nhập portal thành công qua SSO chứng minh họ có danh tính hợp lệ trong tổ chức. Điều đó không đồng nghĩa họ có quyền triển khai production. IDP cần ánh xạ nhóm và quan hệ ownership từ nguồn tin cậy, sau đó đánh giá policy như `deployment.create` trên `svc-orders-api` ở môi trường `production`.

| Lớp | Trách nhiệm | Thành phần thường gặp |
|---|---|---|
| Identity lifecycle | Tạo, cập nhật, khóa và xóa danh tính | HR system, directory, identity governance |
| Authentication | Xác minh người dùng và phiên đăng nhập | Organizational IdP, MFA, conditional access |
| Federation/SSO | Truyền kết quả xác thực giữa IdP và IDP | OpenID Connect hoặc SAML 2.0 |
| Provisioning | Đồng bộ tài khoản và nhóm vào IDP | SCIM hoặc quy trình provisioning được quản lý |
| Authorization | Quyết định quyền trên hành động và tài nguyên | RBAC, ABAC, ReBAC và policy engine |
| Audit | Ghi nhận đăng nhập, thay đổi quyền và hành động | Identity audit, IDP audit log và SIEM |

## 2. Xác định vai trò của IdP và IDP

Trong mô hình liên kết danh tính, IdP của tổ chức xác thực người dùng và phát hành assertion hoặc token. IDP tin cậy IdP đó dựa trên cấu hình federation đã được thiết lập trước.

Với OpenID Connect (OIDC), IDP thường là Relying Party (RP) hoặc OIDC client; organizational IdP là OpenID Provider (OP). Với SAML 2.0, IDP đóng vai trò Service Provider (SP), còn hệ thống danh tính của tổ chức là Identity Provider.

IDP cần quản lý các thông tin cấu hình như issuer, client ID, redirect URI, metadata hoặc signing certificate, endpoint và phạm vi claim được yêu cầu. Những cấu hình này thuộc nhóm quản trị nền tảng, không phải tham số mà người dùng cuối có thể tự thay đổi.

```mermaid
flowchart LR
    U[Nhân viên] --> P[IDP Portal]
    P -->|Chuyển hướng đăng nhập| I[Organizational IdP]
    I -->|Xác thực, MFA, policy| U
    I -->|Authorization response / token| P
    P --> V[Validate và map identity]
    V --> A[IDP Authorization]
    A --> R[Portal, API và hành động self-service]
    D[Directory / HR] -->|Provisioning user và group| S[SCIM / Provisioning]
    S --> V
```

Trong thực tế, provisioning có thể diễn ra trước hoặc sau lần đăng nhập đầu tiên. SSO xác minh danh tính tại thời điểm đăng nhập; provisioning bảo đảm IDP biết người dùng, nhóm và trạng thái tài khoản để áp dụng quyền cũng như quản lý vòng đời.

## 3. Chọn giao thức federation phù hợp

Hai giao thức phổ biến trong SSO doanh nghiệp là OpenID Connect và SAML 2.0. Chúng có cách biểu diễn thông tin và luồng giao tiếp khác nhau, vì vậy cần chọn theo khả năng của organizational IdP và loại client.

| Tiêu chí | OpenID Connect (OIDC) | SAML 2.0 |
|---|---|---|
| Nền tảng | Lớp định danh trên OAuth 2.0 | Chuẩn federation dựa trên XML assertion |
| Kết quả xác thực | ID Token, thường là JWT | SAML Assertion |
| Trao đổi thuộc tính | Claims trong token hoặc UserInfo endpoint | Attributes trong assertion |
| Phù hợp | Ứng dụng web/mobile/API hiện đại và tích hợp OAuth | Nhiều hệ thống doanh nghiệp và ứng dụng hỗ trợ SAML lâu năm |
| Khám phá cấu hình | OpenID Provider metadata/discovery | SAML metadata XML |
| Kiểm tra bảo mật | Issuer, audience, signature, nonce, state, PKCE và token validation | Signature, issuer, audience, recipient, destination, time conditions và request correlation |

Nếu organizational IdP hỗ trợ OIDC tốt, đây thường là lựa chọn thuận tiện cho portal và ứng dụng mới. SAML vẫn phù hợp khi tổ chức đã chuẩn hóa trên SAML hoặc ứng dụng tích hợp chỉ hỗ trợ giao thức này. Có thể hỗ trợ cả hai trong giai đoạn chuyển đổi, nhưng cần thống nhất một mô hình identity nội bộ để authorization không phụ thuộc giao thức đăng nhập.

## 4. Thiết kế luồng OIDC Authorization Code

Với portal web, luồng OIDC Authorization Code thường được dùng. Public client nên dùng Proof Key for Code Exchange (PKCE); confidential client phía server cần xác thực client theo phương thức được IdP hỗ trợ. Tránh dùng implicit flow cho ứng dụng mới.

Luồng khái quát:

1. Người dùng chọn đăng nhập bằng tài khoản tổ chức.
2. Portal tạo `state`, `nonce` và PKCE code verifier/challenge; lưu các giá trị giao dịch theo phiên trình duyệt.
3. Portal chuyển hướng người dùng đến authorization endpoint của IdP với client ID, redirect URI, scope và code challenge.
4. IdP xác thực người dùng, áp dụng MFA hoặc conditional access nếu policy yêu cầu.
5. IdP chuyển trình duyệt về redirect URI đã đăng ký cùng authorization code và `state`.
6. Portal xác minh `state`, sau đó đổi code lấy token qua token endpoint bằng PKCE và/hoặc client authentication phù hợp.
7. Backend xác minh ID Token và các claim bắt buộc, sau đó tạo phiên đăng nhập nội bộ.
8. IDP ánh xạ subject và thuộc tính vào tài khoản nội bộ rồi áp dụng authorization cho request tiếp theo.

`state` giúp chống CSRF trong luồng chuyển hướng; `nonce` liên kết ID Token với yêu cầu đăng nhập; PKCE giảm nguy cơ authorization code bị đánh cắp và sử dụng lại. Các giá trị này cần được sinh bằng nguồn ngẫu nhiên mật mã, gắn với giao dịch và kiểm tra đúng một lần.

## 5. Xác minh token và claim OIDC

Không được tin token chỉ vì nó được gửi từ trình duyệt hoặc có cấu trúc JWT hợp lệ. Backend cần xác minh chữ ký bằng khóa công khai phù hợp từ JWKS của issuer tin cậy và kiểm tra các claim theo hợp đồng.

Các kiểm tra quan trọng gồm:

- `iss` khớp chính xác issuer đã cấu hình.
- `aud` chứa client ID dự kiến; kiểm tra `azp` khi ngữ cảnh yêu cầu.
- `exp` và `iat` hợp lệ, có xét clock skew nhỏ được quy định.
- Chữ ký và thuật toán nằm trong danh sách được chấp nhận; không cho token tự chọn thuật toán yếu hoặc không an toàn.
- `nonce` khớp với giao dịch đăng nhập nếu đã gửi.
- Token được dùng đúng mục đích: ID Token xác thực phiên đăng nhập; access token dành cho resource server theo audience và scope của nó.
- `sub` được xử lý như định danh subject trong phạm vi issuer; không dùng email làm khóa định danh chính.

Ví dụ claim minh họa:

```json
{
  "iss": "https://login.example.org/tenant/v2.0",
  "sub": "00u7abc123xyz",
  "aud": "idp-portal-client",
  "exp": 1796123400,
  "iat": 1796119800,
  "nonce": "n-0S6_WzA2Mj",
  "email": "alex@example.org",
  "email_verified": true,
  "name": "Alex Nguyen",
  "groups": ["team-commerce", "developers"]
}
```

Đây là ví dụ minh họa, không phải token để sử dụng. `groups` không phải claim bắt buộc trong OIDC và cách cung cấp group phụ thuộc IdP. Một số IdP giới hạn kích thước token hoặc dùng group overage, yêu cầu client truy vấn API riêng. Nếu phải gọi API lấy nhóm, cần kiểm tra quyền, phân trang, cache và độ mới của dữ liệu.

## 6. Cấu hình SAML an toàn

Với SAML 2.0, SP và IdP trao đổi metadata để cấu hình entity ID, Single Sign-On endpoint, Assertion Consumer Service (ACS) URL và chứng thư ký. Assertion cần được xác minh trước khi tạo phiên đăng nhập.

Các kiểm tra thường cần gồm:

- Chữ ký assertion hoặc response hợp lệ theo cấu hình tin cậy; ưu tiên yêu cầu ký assertion và/hoặc response theo profile đã thống nhất.
- Issuer đúng với IdP đã đăng ký.
- Audience khớp SP entity ID.
- Recipient và Destination khớp endpoint dự kiến.
- `NotBefore` và `NotOnOrAfter` hợp lệ, có clock skew giới hạn.
- `InResponseTo` khớp AuthnRequest đang chờ đối với SP-initiated flow.
- Assertion ID chưa được sử dụng lại trong thời gian chống replay.
- Chứng thư ký còn hiệu lực và được xoay vòng theo quy trình.

Không nên tắt kiểm tra chữ ký hoặc audience để “làm cho SSO hoạt động”. Khi chứng thư IdP sắp hết hạn, cần nhập và kiểm thử chứng thư mới theo giai đoạn rollover, giữ khả năng chuyển đổi có kiểm soát và theo dõi thời điểm ngừng tin cậy chứng thư cũ.

## 7. Ánh xạ danh tính bên ngoài vào tài khoản nội bộ

IDP cần một định danh nội bộ ổn định để liên kết người dùng với service ownership, lịch sử hành động và quyền. Không nên dùng email hoặc display name làm khóa chính vì email có thể đổi, alias có thể thay đổi và tên hiển thị không nhất thiết duy nhất.

Một identity mapping có thể lưu:

| Thuộc tính | Ý nghĩa | Cách sử dụng |
|---|---|---|
| `issuer` | IdP đã xác thực danh tính | Phân biệt namespace của subject |
| `subject` | Định danh ổn định do issuer cấp | Khóa liên kết tài khoản federation |
| `internalUserId` | Định danh nội bộ của IDP | Liên kết ownership, audit và quyền |
| `email` | Địa chỉ liên hệ được IdP cung cấp | Hiển thị và thông báo; chỉ tin khi claim xác minh phù hợp |
| `displayName` | Tên hiển thị | Giao diện |
| `organizationId` | Tổ chức mà tài khoản thuộc về | Phân vùng dữ liệu và policy |
| `status` | Trạng thái tài khoản nội bộ | Active, suspended hoặc deprovisioned |
| `lastAuthenticatedAt` | Lần xác thực gần nhất | Điều tra và quản lý phiên |

Trong OIDC, cặp `iss` và `sub` là định danh federation phù hợp để liên kết tài khoản. Khi một người đổi email hoặc tên, tài khoản nội bộ vẫn giữ nguyên. Nếu tổ chức thay IdP hoặc subject identifier, cần quy trình account linking/migration được xác minh, không tự động ghép chỉ dựa trên email trùng.

## 8. Ánh xạ group và role vào authorization của IDP

Group từ organizational directory có thể giúp quản lý quyền theo nhóm công việc. Ví dụ, `team-commerce` có thể được ánh xạ thành membership trong nhóm sở hữu dịch vụ; `platform-operators` có thể nhận quyền vận hành một số tài nguyên nền tảng.

Không nên biến mọi group bên ngoài thành quyền trực tiếp mà không có mapping được quản lý. IDP nên duy trì một lớp ánh xạ:

| Group bên ngoài | Nhóm/role nội bộ | Phạm vi |
|---|---|---|
| `org-dev-team-commerce` | `team-commerce` | Ownership của các dịch vụ thuộc nhóm |
| `org-platform-engineering` | `platform-operator` | Hành động vận hành nền tảng theo policy |
| `org-security-reviewers` | `security-approver` | Phê duyệt hành động cần security review |
| `org-all-developers` | `developer` | Quyền phát triển cơ bản trong project được cấp |

Role nội bộ cần giới hạn theo tài nguyên và hành động. Thành viên `developer` không mặc nhiên có quyền trên mọi dịch vụ; thành viên `platform-operator` cũng không nên mặc nhiên có quyền đọc mọi secret ứng dụng. Authorization cần kết hợp role với ownership, environment, resource attributes và policy.

Group display name có thể đổi. Nếu IdP cung cấp immutable group ID, nên dùng ID đó làm khóa mapping và lưu display name chỉ để hiển thị. Với nested groups, cần xác định IdP có trả membership hiệu lực hay chỉ group trực tiếp; không được giả định hành vi giống nhau giữa các nhà cung cấp.

## 9. Đồng bộ user và group bằng SCIM

System for Cross-domain Identity Management (SCIM 2.0) là giao thức provisioning để hệ thống danh tính tạo, cập nhật, tìm kiếm và vô hiệu hóa user/group ở ứng dụng đích. SCIM bổ sung cho SSO: SSO xác thực khi người dùng đăng nhập, còn SCIM đồng bộ vòng đời danh tính và membership.

Luồng điển hình:

1. Quản trị viên cấu hình IDP như một ứng dụng đích trong organizational IdP.
2. IdP tạo hoặc cập nhật user/group qua SCIM API.
3. IDP xác thực SCIM client, kiểm tra schema và xử lý provisioning event.
4. IDP liên kết external ID với internal user/group ID.
5. Khi group membership thay đổi, IDP cập nhật quan hệ nội bộ và tính lại quyền liên quan.
6. Khi user bị deprovision, IDP khóa hoặc vô hiệu hóa tài khoản, thu hồi phiên và xử lý quyền/tài nguyên theo policy.

SCIM không phải giao thức đăng nhập và SCIM bearer token không nên được dùng như access token của người dùng. Endpoint SCIM cần xác thực mạnh, TLS, quyền tối thiểu, audit, rate limit và bảo vệ khỏi việc đọc hoặc sửa dữ liệu ngoài tổ chức.

## 10. Xử lý sự kiện provisioning lặp, sai thứ tự và mất kết nối

Provisioning event có thể được gửi lại, đến sai thứ tự hoặc thất bại tạm thời. Ví dụ, một lệnh cập nhật group có thể đến trước lệnh tạo group do retry; một user bị deprovision có thể được cập nhật profile muộn hơn.

IDP nên:

- Xử lý thao tác create/update theo cách idempotent khi có thể.
- Dùng external ID ổn định và lưu mapping với internal ID.
- Kiểm tra version, timestamp hoặc trạng thái nguồn để tránh cập nhật cũ ghi đè trạng thái mới.
- Hỗ trợ pagination, filter và xử lý response chuẩn SCIM.
- Retry lỗi tạm thời với backoff, nhưng không lặp vô hạn khi token hoặc schema sai.
- Chạy reconciliation định kỳ để so sánh user/group ở nguồn với dữ liệu nội bộ.
- Ghi audit và trạng thái đồng bộ để nhóm vận hành xử lý lỗi.

Nếu provisioning bị gián đoạn, IDP cần có chính sách rõ: quyền mới chưa đồng bộ có thể chưa được cấp; quyền đã thu hồi nhưng chưa đồng bộ là rủi ro cần phát hiện sớm. Với nhóm đặc quyền, có thể cần đồng bộ nhanh hơn, reconciliation thường xuyên hơn và cảnh báo khi dữ liệu quá cũ.

## 11. Quản lý vòng đời nhân sự và thu hồi quyền

Vòng đời danh tính thường bắt đầu từ hệ thống HR hoặc directory, qua organizational IdP rồi đến các ứng dụng như IDP. Các sự kiện quan trọng gồm gia nhập, chuyển nhóm, thay đổi vai trò, nghỉ việc, nghỉ dài hạn hoặc tài khoản bị nghi xâm phạm.

Một quy trình offboarding cần xác định:

- Vô hiệu hóa đăng nhập mới hoặc thu hồi phiên đang hoạt động.
- Thu hồi refresh token hoặc credential federation theo khả năng của hệ thống.
- Gỡ group membership và quyền nội bộ được ánh xạ.
- Thu hồi quyền sở hữu hoặc chuyển owner của service, repository và resource.
- Xử lý API token, SSH key, PAT hoặc credential do người dùng tạo.
- Chuyển giao approval đang chờ và trách nhiệm on-call.
- Giữ audit history theo retention policy, không xóa dấu vết vận hành cần thiết.

Khi nhân viên chuyển nhóm, không nên chỉ thêm quyền mới mà quên quyền cũ. Cần tính lại membership, ownership và role theo nguồn có thẩm quyền. Các tài nguyên vẫn tồn tại sau khi người tạo nghỉ việc cần được chuyển cho nhóm sở hữu thay vì gắn vĩnh viễn với một tài khoản cá nhân.

## 12. Kết hợp SSO với MFA và conditional access

Organizational IdP thường là nơi áp dụng MFA, thiết bị tin cậy, vị trí, mức rủi ro đăng nhập và các chính sách truy cập có điều kiện. IDP cần tin cậy kết quả xác thực theo đúng issuer và kiểm tra các claim hoặc context được IdP cung cấp nếu policy của nền tảng cần chúng.

Đối với hành động rủi ro cao như production deploy, cấp quyền đặc quyền hoặc restore dữ liệu, tổ chức có thể yêu cầu xác thực tăng cường (step-up authentication). Với OIDC, có thể sử dụng các claim như `acr` hoặc `amr` khi IdP hỗ trợ và khi semantics được thống nhất. Không nên giả định mọi IdP phát cùng định dạng hoặc mức bảo đảm; cần xác minh hợp đồng với nhà cung cấp.

MFA ở thời điểm đăng nhập không tự động có nghĩa người dùng đã thực hiện step-up gần thời điểm hành động. Policy có thể yêu cầu `auth_time` còn mới, mức assurance cụ thể hoặc một luồng xác thực lại. Nếu không đáp ứng, IDP yêu cầu người dùng xác thực tăng cường trước khi tiếp tục.

## 13. Quản lý session, token và đăng xuất

Sau khi xác thực thành công, IDP thường tạo phiên đăng nhập riêng. Cần phân biệt phiên của IDP với phiên ở organizational IdP: đăng xuất khỏi một ứng dụng không nhất thiết kết thúc phiên SSO ở IdP, và ngược lại.

Các quyết định cần xác định:

- Thời hạn idle và absolute của phiên IDP.
- Cách gia hạn phiên và xử lý refresh token nếu được dùng.
- Thu hồi phiên khi user bị deprovision hoặc rủi ro tài khoản tăng.
- Cách xử lý token hết hạn, chữ ký key rotation và IdP outage.
- Logout local, RP-initiated logout và hỗ trợ front-channel/back-channel logout nếu IdP cung cấp.
- Hành vi khi người dùng mở nhiều tab hoặc nhiều thiết bị.

Token nên được bảo vệ theo mô hình client. Với web app có backend, thường ưu tiên giữ token phía server và dùng cookie phiên `Secure`, `HttpOnly`, `SameSite` phù hợp. Tránh lưu token dài hạn trong `localStorage`. Cookie cần chống CSRF theo thiết kế ứng dụng; XSS vẫn là rủi ro cần kiểm soát bằng output encoding, CSP và các biện pháp bảo vệ khác.

Đăng xuất local nên hủy phiên IDP và xóa cookie an toàn. Nếu cần đăng xuất cả IdP, dùng cơ chế logout được hỗ trợ và công bố rõ hành vi. Không nên hứa rằng nút logout của IDP sẽ kết thúc mọi phiên ở mọi ứng dụng nếu hệ thống federation không hỗ trợ global logout.

## 14. Bảo vệ tài khoản đặc quyền và tài khoản khẩn cấp

Tài khoản quản trị IDP có thể cấp quyền, thay policy, cấu hình federation và truy cập thông tin vận hành. Không nên để tài khoản đặc quyền chỉ phụ thuộc vào một luồng SSO duy nhất mà không có kế hoạch khôi phục.

Một mô hình phù hợp có thể gồm:

- Tài khoản quản trị cá nhân có MFA mạnh và quyền được cấp theo nhiệm vụ.
- Just-in-time elevation với thời hạn, phạm vi và lý do.
- Tách quyền cấu hình IdP federation khỏi quyền phê duyệt production action khi cần separation of duties.
- Tài khoản break-glass được bảo vệ, giám sát và kiểm tra định kỳ.
- Quy trình thu hồi quyền, đổi credential và review sau khi sử dụng break-glass.
- Audit riêng cho thay đổi issuer, certificate, redirect URI, group mapping và policy.

Tài khoản khẩn cấp không nên dùng hàng ngày hoặc chia sẻ giữa nhiều người. Thông tin truy cập cần được lưu theo cơ chế bảo mật của tổ chức và có quy trình kiểm tra khả năng sử dụng khi IdP chính gặp sự cố.

## 15. Quản lý nhiều tổ chức hoặc nhiều IdP

Một IDP nội bộ có thể phục vụ nhiều công ty con, đơn vị hoặc tenant có IdP riêng. Trong trường hợp đó, cần phân biệt tenant/organization với issuer và subject. Một cặp `iss`/`sub` phải được liên kết trong đúng organization context; không ghép danh tính giữa hai issuer chỉ vì email giống nhau.

Các yêu cầu cần làm rõ:

- Organization được xác định từ domain đã xác minh, invitation hoặc lựa chọn tenant được kiểm soát như thế nào?
- Một user có thể thuộc nhiều organization hay không?
- Group và role có phạm vi toàn tổ chức hay riêng tenant?
- Tài nguyên, service catalog và audit có được phân vùng theo tenant không?
- Khi domain hoặc IdP thay đổi, quy trình chuyển identity mapping ra sao?
- Một tài khoản có thể đăng nhập qua nhiều IdP; làm sao tránh account takeover qua account linking không an toàn?

Không nên tự động tin mọi email thuộc một domain để cấp quyền thành viên. Domain verification chỉ là một phần của quá trình xác định tổ chức; quyền cần dựa trên federation đã cấu hình, provisioning hoặc invitation được xác minh và policy nội bộ.

## 16. Tích hợp danh tính người dùng với workload identity

SSO dành cho người dùng tương tác. Pipeline, controller, operator và ứng dụng gọi API tự động cần workload identity riêng. Không nên dùng tài khoản cá nhân hoặc refresh token của nhân viên làm credential lâu dài cho automation.

Workload identity có thể dựa trên:

- OIDC federation giữa CI/CD provider và cloud hoặc IDP API.
- Service account hoặc identity gắn với runtime.
- Short-lived token với audience, scope và subject được giới hạn.
- mTLS hoặc cơ chế xác thực máy với máy được tổ chức quản lý.

IDP cần phân biệt rõ người khởi tạo với workload thực thi. Audit có thể ghi `initiatedBy` là user/service owner và `executedBy` là workload identity. Quyền của workload cần giới hạn theo action và resource; không cấp quyền quản trị tổng quát chỉ vì pipeline cần triển khai một dịch vụ.

## 17. Bảo vệ cấu hình federation và khóa ký

SSO trở thành ranh giới tin cậy quan trọng của IDP. Sai issuer, redirect URI hoặc signing key có thể cho phép kẻ tấn công giả mạo kết quả xác thực hoặc chiếm phiên.

Các biện pháp cần có:

- Chỉ cấu hình issuer và endpoint từ metadata/discovery được xác minh.
- Đăng ký redirect URI chính xác; tránh wildcard rộng hoặc redirect do người dùng kiểm soát.
- Bảo vệ client secret nếu dùng confidential client; lưu trong secret manager và xoay vòng định kỳ.
- Chỉ chấp nhận thuật toán ký và key type được phê duyệt.
- Hỗ trợ JWKS key rotation và cache key có thời hạn hợp lý.
- Theo dõi certificate expiry và quy trình rollover đối với SAML.
- Giới hạn quyền quản trị cấu hình federation và ghi audit thay đổi.
- Kiểm thử issuer/audience mismatch, replay, CSRF, nonce mismatch và redirect manipulation.

Không đưa client secret, private signing key hoặc token vào source control, log hay file cấu hình công khai. Khi thay đổi cấu hình federation, nên kiểm thử với tài khoản thử nghiệm và có phương án quay lại cấu hình đã biết tốt.

## 18. Xử lý sự cố khi IdP hoặc provisioning không sẵn sàng

Organizational IdP có thể bị gián đoạn, token endpoint không truy cập được hoặc provisioning connector bị lỗi. Hành vi của IDP cần được thiết kế theo rủi ro.

| Tình huống | Hành vi nên cân nhắc |
|---|---|
| IdP không khả dụng khi đăng nhập mới | Không tự xác thực người dùng; hiển thị lỗi tạm thời và hướng dẫn hỗ trợ |
| Phiên hiện tại còn hợp lệ | Tiếp tục theo session policy, nhưng không kéo dài vô hạn |
| JWKS endpoint tạm thời lỗi | Có thể dùng key đã cache trong giới hạn an toàn; không chấp nhận key lạ hoặc bỏ kiểm tra chữ ký |
| SCIM provisioning lỗi | Ghi trạng thái sync lỗi, retry có kiểm soát và cảnh báo khi dữ liệu quá cũ |
| User bị deprovision nhưng event chưa đến | Reconciliation và quy trình khẩn cấp để thu hồi quyền khi có tín hiệu đáng tin cậy |
| Group mapping không hợp lệ | Không tự cấp role mặc định; dùng default deny và yêu cầu sửa mapping |
| IdP chính gặp sự cố diện rộng | Chỉ dùng break-glass theo quy trình đặc biệt, có giới hạn và audit tăng cường |

Không nên fail open bằng cách cho phép đăng nhập khi không thể xác minh token hoặc tự động gán role mặc định. Nếu có session đang hoạt động, cần cân bằng tính sẵn sàng với nguy cơ tài khoản đã bị thu hồi; thời hạn session, revocation và kiểm tra quyền cần phản ánh mức độ nhạy cảm của hành động.

## 19. Ghi audit và giám sát hoạt động danh tính

Audit cần giúp điều tra ai đã đăng nhập, qua IdP nào, thuộc tổ chức nào, group nào thay đổi và quyền nào được cấp hoặc thu hồi. Không nên lưu toàn bộ token hoặc assertion thô nếu không có nhu cầu và kiểm soát đặc biệt.

Các sự kiện hữu ích:

- Login success/failure, issuer, client, thời điểm và correlation ID.
- MFA hoặc step-up result ở mức thông tin được phép lưu.
- User/group provision, update, suspend và deprovision.
- Group mapping hoặc role assignment thay đổi.
- Session create, revoke, expiry và logout.
- Thay đổi federation metadata, redirect URI, client credential hoặc signing certificate.
- Quyết định authorization và hành động đặc quyền.
- Sử dụng break-glass và kết quả review sau hành động.

Audit log cần có quyền truy cập hạn chế, tính toàn vẹn và retention phù hợp. Không ghi password, access token, refresh token, client secret, private key hoặc assertion chứa dữ liệu nhạy cảm vào log ứng dụng. Khi cần điều tra, dùng subject ID, issuer, request ID và event ID để liên kết bản ghi.

## 20. Kiểm thử và vận hành tích hợp SSO

Tích hợp SSO cần được kiểm thử cả luồng thành công lẫn trường hợp lỗi. Một bộ test nên gồm:

1. Người dùng mới đăng nhập và được liên kết đúng với internal user ID.
2. Người dùng đã tồn tại đổi email nhưng giữ nguyên subject; không tạo tài khoản trùng.
3. Token sai issuer, audience, signature, expiry hoặc nonce bị từ chối.
4. Redirect URI không đăng ký hoặc `state` không khớp bị từ chối.
5. SAML assertion sai audience, recipient, chữ ký hoặc hết hạn bị từ chối.
6. Group membership thay đổi và quyền nội bộ được cập nhật đúng.
7. User bị deprovision thì phiên và quyền bị thu hồi theo SLA đã định.
8. SCIM event trùng hoặc sai thứ tự không tạo tài khoản/nhóm sai.
9. JWKS key rotation hoặc SAML certificate rollover không làm gián đoạn ngoài kế hoạch.
10. IdP outage không khiến IDP bỏ qua xác thực hoặc tự cấp quyền.
11. Người dùng thuộc nhiều organization được phân vùng đúng.
12. Workload identity không thể sử dụng quyền của user hoặc workload khác.

Nên có tài khoản thử nghiệm đại diện cho developer, service owner, platform operator, approver và user bị khóa. Kiểm tra định kỳ mapping và quyền thực tế giúp phát hiện group cũ, role dư thừa hoặc provisioning drift.

## 21. Ví dụ: nhân viên đăng nhập và được cấp quyền theo nhóm

Một nhân viên mới thuộc `team-commerce` được tạo trong directory của tổ chức. Organizational IdP provision user và group vào IDP qua SCIM. IDP liên kết external user ID với internal user ID, ánh xạ group `org-dev-team-commerce` thành membership `team-commerce` và gán role developer trong phạm vi các project được nhóm sở hữu.

Khi nhân viên mở portal, IDP chuyển hướng sang IdP qua OIDC Authorization Code với PKCE. IdP xác thực người dùng và yêu cầu MFA theo policy. Backend xác minh chữ ký, issuer, audience, expiry, nonce và subject. IDP tạo session, tra cứu membership đã provision và cho phép người dùng xem các dịch vụ thuộc phạm vi nhóm.

Người dùng có thể tạo service từ template trong môi trường development nếu policy cho phép. Khi muốn triển khai production, authorization kiểm tra thêm service ownership, environment và approval. SSO chỉ cung cấp danh tính đã xác thực; quyền triển khai được quyết định ở lớp authorization của IDP.

Khi nhân viên chuyển sang nhóm khác, SCIM cập nhật membership. IDP loại bỏ quan hệ ownership cũ, thêm quan hệ mới theo policy và ghi audit. Khi nhân viên nghỉ việc, tài khoản bị deprovision, phiên đăng nhập bị thu hồi theo cơ chế hỗ trợ, credential cá nhân bị vô hiệu hóa và các dịch vụ đang sở hữu được chuyển giao cho nhóm.

## 22. Mẫu rà soát trước khi đưa SSO vào sử dụng

| Thành phần | Câu hỏi cần xác định |
|---|---|
| Identity source | Hệ thống nào là nguồn có thẩm quyền cho user, group và trạng thái nhân sự? |
| Federation | Dùng OIDC, SAML hay cả hai; issuer/entity ID nào được tin cậy? |
| Client configuration | Client ID, redirect URI, ACS và endpoint được quản lý thế nào? |
| Token/assertion | Signature, issuer, audience, expiry, nonce/state hoặc SAML conditions được xác minh ra sao? |
| Identity mapping | External subject được liên kết với internal user ID như thế nào? |
| Group mapping | Group ID nào ánh xạ thành role hoặc team; nested group được xử lý thế nào? |
| Provisioning | SCIM user/group create, update, suspend và delete được hỗ trợ ra sao? |
| Authorization | Role được giới hạn theo service, resource và environment như thế nào? |
| MFA/step-up | Hành động nào cần assurance hoặc xác thực lại? |
| Session | Thời hạn, refresh, revocation và logout được định nghĩa thế nào? |
| Workload identity | Pipeline và automation dùng danh tính máy nào, quyền gì? |
| Offboarding | Thu hồi session, group, token, ownership và credential theo quy trình nào? |
| Resilience | IdP hoặc SCIM lỗi thì hệ thống xử lý ra sao? |
| Audit | Có thể truy vết đăng nhập, provisioning, mapping và quyền thay đổi không? |
| Recovery | Có break-glass được kiểm soát và diễn tập không? |

Tích hợp danh tính tổ chức và SSO giúp IDP sử dụng một nguồn xác thực thống nhất, giảm tài khoản rời rạc và hỗ trợ quản lý vòng đời nhân sự. Khi federation được xác minh chặt chẽ, subject được ánh xạ ổn định, group provisioning có reconciliation và authorization được đánh giá riêng theo tài nguyên, nền tảng có thể cung cấp trải nghiệm đăng nhập thuận tiện mà vẫn giữ quyền kiểm soát cho từng hành động self-service.
