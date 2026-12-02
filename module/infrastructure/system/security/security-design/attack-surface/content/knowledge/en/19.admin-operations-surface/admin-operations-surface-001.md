# Admin console

Admin console là giao diện quản trị cho phép người vận hành hoặc quản trị viên xem trạng thái hệ thống, thay đổi cấu hình, quản lý danh tính, xử lý sự cố và thực hiện các thao tác có ảnh hưởng lớn. Console có thể là trang quản trị của ứng dụng SaaS, cloud control plane, Kubernetes dashboard, database console, IAM portal, CI/CD interface hoặc công cụ hỗ trợ khách hàng. Vì console thường tập trung quyền cao và khả năng truy cập dữ liệu rộng, nó là mục tiêu hấp dẫn đối với kẻ tấn công.

**Admin console** là giao diện người dùng và tập hợp API phía sau dành cho các thao tác quản trị. Bề mặt tấn công gồm hostname và đường truy cập, cơ chế đăng nhập, session, authorization, API quản trị, hành động nhạy cảm, chức năng export/import, impersonation, tích hợp bên ngoài, quyền của operator và hệ thống audit. Một console được bảo vệ bằng SSO vẫn có thể gặp rủi ro nếu phân quyền sai, session bị chiếm, API không kiểm tra quyền hoặc thao tác nguy hiểm không được giám sát.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, kiểm kê admin console giúp xác định console nào tồn tại, ai có thể truy cập, quyền nào được cấp, dữ liệu và hệ thống nào có thể bị tác động, các đường truy cập gián tiếp và cách phát hiện thay đổi đặc quyền. Mục tiêu là giới hạn quyền quản trị theo nhiệm vụ, bảo vệ session và API, giảm khả năng lạm dụng thao tác nhạy cảm và duy trì bằng chứng kiểm toán có thể truy nguyên.

## 1. Admin console nằm ở đâu trong kiến trúc?

Admin console thường có frontend web hoặc desktop, backend API, identity provider, authorization service, database cấu hình và các adapter gọi tới hạ tầng hoặc dịch vụ khác. Một console có thể điều khiển nhiều hệ thống dù chỉ có một hostname.

Các thành phần thường gặp:

- **Admin frontend:** giao diện web/desktop dành cho operator.
- **Admin API:** endpoint thực hiện truy vấn và thao tác quản trị.
- **Identity provider:** SSO, OIDC, SAML, LDAP hoặc cơ chế xác thực khác.
- **Session/token service:** quản lý cookie, access token, refresh token và phiên đăng nhập.
- **Authorization layer:** RBAC, ABAC, policy engine hoặc permission service.
- **Privileged workflow:** phê duyệt, step-up authentication, JIT access và break-glass.
- **Control plane adapter:** thành phần gọi cloud API, Kubernetes API, database hoặc hệ thống nội bộ.
- **Audit pipeline:** ghi nhận đăng nhập, truy cập, thay đổi và kết quả thao tác.
- **Secret/config store:** lưu credential, integration key và cấu hình kết nối.
- **Support/automation integration:** công cụ hỗ trợ khách hàng, ticket, job hoặc bot có quyền quản trị.

### Luồng truy cập khái niệm

~~~~mermaid
flowchart LR
    U["Operator"] --> E["Managed device / access gateway"]
    E --> I["SSO / MFA / Identity provider"]
    I --> S["Session and token"]
    S --> F["Admin frontend"]
    F --> A["Admin API"]
    A --> Z["Authorization / policy"]
    Z --> W["Privileged workflow"]
    W --> C["Cloud / cluster / application control plane"]
    A --> L["Audit and security monitoring"]
    W --> L
    C --> L
    classDef user fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef control fill:#eaf2ff,stroke:#4776b8,color:#16365c
    classDef target fill:#eaf7ef,stroke:#43845a,color:#17452a
    class U,E,I,S user
    class F,A,Z,W,L control
    class C target
~~~~

Sơ đồ chỉ thể hiện các lớp chính. Thực tế có thể có nhiều API, service account, queue, worker và connector. Khi kiểm kê, phải xác định cả đường tương tác của frontend lẫn API mà console gọi trực tiếp hoặc gián tiếp.

## 2. Vì sao admin console là attack surface có mức tác động cao?

Console thường gom nhiều quyền vào một giao diện thuận tiện. Một tài khoản quản trị bị chiếm có thể thay đổi cấu hình bảo mật, tạo danh tính mới, đọc dữ liệu, cấp credential, triển khai code hoặc tắt logging. Ngay cả khi console chỉ là một thành phần giao diện, backend API của nó có thể là đường điều khiển trực tiếp tới control plane.

Các rủi ro chính:

- Phishing hoặc đánh cắp credential của operator.
- Session cookie, refresh token hoặc browser profile bị chiếm.
- Authorization kiểm tra ở frontend nhưng thiếu kiểm tra ở backend API.
- IDOR/BOLA cho phép truy cập object hoặc tenant ngoài phạm vi.
- CSRF kích hoạt hành động quản trị qua phiên đang đăng nhập.
- XSS chạy trong origin quản trị và thao tác bằng quyền của operator.
- Quyền admin quá rộng hoặc không tách nhiệm vụ.
- Thao tác nguy hiểm không có step-up, approval hoặc audit.
- API cũ, endpoint ẩn hoặc chức năng debug còn hoạt động.
- Export/download làm lộ dữ liệu hoặc secret.
- Support impersonation bị lạm dụng.
- Integration token hoặc automation identity có quyền rộng và vòng đời dài.
- Console public hoặc truy cập từ thiết bị không được quản lý.
- Audit bị tắt, sửa hoặc không liên kết được với người thực hiện.

Tác động phụ thuộc vào phạm vi quyền của console. Console quản lý một ứng dụng thử nghiệm có blast radius khác console điều khiển nhiều account cloud, production cluster hoặc dữ liệu khách hàng.

## 3. Phân loại console và mức độ nhạy cảm

| Loại console | Chức năng thường gặp | Tài sản cần bảo vệ |
|---|---|---|
| SaaS application admin | User, tenant, billing, feature flag và cấu hình | Dữ liệu khách hàng, tenant boundary, account lifecycle |
| Cloud management console | Compute, network, storage, IAM và secrets | Cloud account, workload, network và data plane |
| Kubernetes dashboard | Workload, namespace, secret và cluster operation | Cluster, service account, node và application |
| Database admin console | Query, schema, user, backup và restore | Database, dữ liệu và credential |
| IAM/admin portal | User, group, role, policy và federation | Danh tính, token và quyền đặc quyền |
| CI/CD console | Pipeline, runner, artifact, deployment và secret | Source code, build integrity và production release |
| Security operations console | Alert, endpoint, incident và response action | Telemetry, endpoint và khả năng phản ứng |
| Customer support console | Xem hồ sơ, xử lý ticket và impersonation | Dữ liệu cá nhân, tenant và quyền hỗ trợ |
| Internal operations console | Job, queue, feature flag và service configuration | Availability, runtime và hệ thống nội bộ |

Không phải mọi giao diện có chữ “admin” đều có cùng mức rủi ro. Phân loại theo hành động thực tế, dữ liệu có thể xem và hệ thống có thể điều khiển.

## 4. Discovery và inventory admin console

Không chỉ tìm hostname có tên admin. Console có thể nằm trong subdomain riêng, đường dẫn ẩn, internal portal, cloud provider portal, desktop tool, API client hoặc chức năng quản trị trong ứng dụng chính.

### Nguồn khám phá

- DNS zone, certificate inventory và application catalog.
- Reverse proxy, ingress, gateway và load balancer route.
- Identity provider enterprise application và SSO assignment.
- Cloud account/project/subscription inventory.
- Kubernetes Ingress, Service, dashboard và management API.
- Application route, admin API và feature flag.
- CI/CD platform, runner management và deployment portal.
- Support tooling, CRM, customer success console và impersonation feature.
- Secrets manager, integration config và automation account.
- Browser access logs, VPN/ZTNA logs và audit events.
- IaC repository, deployment manifest và service catalog.

### Trường inventory nên ghi

| Trường | Nội dung cần ghi |
|---|---|
| Console ID/name | Tên và định danh duy nhất |
| URL/endpoint | Hostname, path, API base URL và listener |
| Environment | Development, staging, production |
| Business owner | Nhóm chịu trách nhiệm nghiệp vụ |
| Technical owner | Nhóm vận hành và phát triển |
| Function | User admin, IAM, billing, infrastructure, support hoặc chức năng khác |
| Data access | Loại dữ liệu có thể xem, export hoặc sửa |
| Control scope | Application, tenant, account, cluster, database hoặc organization |
| Identity provider | SSO/OIDC/SAML và phương thức MFA |
| Access path | Public, private, VPN, ZTNA, bastion hoặc managed device |
| Roles/permissions | Role, permission và thao tác đặc quyền |
| API dependencies | Backend API, service account và integration |
| Privileged actions | Delete, export, impersonate, credential, deploy, policy change |
| Session policy | Cookie, TTL, re-authentication và revoke |
| Audit | Event, retention, immutability và monitoring |
| Lifecycle | Owner, review date, exception và decommission status |

Đối chiếu console được khai báo với console đang hoạt động và API thực tế. Một giao diện bị ẩn khỏi menu vẫn có thể có endpoint; một console đã ngừng sử dụng vẫn có thể giữ SSO assignment hoặc credential.

## 5. Access path và network exposure

Console cần được tiếp cận qua đường quản trị có kiểm soát. Public exposure làm tăng khả năng bị dò tìm, phishing, credential stuffing và khai thác lỗi ứng dụng. Private network giảm phạm vi tiếp cận nhưng không thay thế authentication, authorization và bảo vệ endpoint.

Các câu hỏi:

- Console có public DNS hoặc public IP không?
- Có IPv4 và IPv6 listener nào?
- Có hostname cũ, alternate route hoặc admin API riêng không?
- Console có chỉ truy cập qua VPN/ZTNA hoặc managed device không?
- Có thể truy cập từ mạng guest, BYOD hoặc thiết bị chưa compliant không?
- Bastion hoặc access gateway có xác minh danh tính và ghi session không?
- Backend admin API có thể truy cập trực tiếp mà bỏ qua frontend/gateway không?
- Có internal service hoặc connector nào gọi API mà không qua cùng policy không?

### Nguyên tắc

- Giới hạn nguồn truy cập theo kiến trúc và nhiệm vụ.
- Ưu tiên private access, ZTNA hoặc gateway quản trị có xác thực mạnh.
- Không xem IP allowlist là bằng chứng danh tính.
- Bảo vệ admin API tương đương hoặc nghiêm hơn frontend.
- Chặn đường truy cập trực tiếp tới backend nếu phải đi qua gateway.
- Tách public application plane và admin control plane khi phù hợp.
- Kiểm tra DNS, certificate, alternate hostname và route cũ.
- Giám sát đăng nhập từ thiết bị, vị trí mạng hoặc ASN bất thường theo chính sách.

Nếu console bắt buộc public để hỗ trợ operator phân tán, cần kết hợp SSO, phishing-resistant MFA, conditional access, device posture, rate limit và phát hiện phiên bất thường.

## 6. Authentication: SSO, MFA và danh tính operator

Tài khoản quản trị cần gắn với danh tính cá nhân có thể truy nguyên. Tài khoản dùng chung làm mất khả năng xác định người thực hiện và gây khó thu hồi khi nhân sự đổi vai trò.

### Kiểm soát authentication

- Tích hợp IdP tập trung qua OIDC hoặc SAML khi phù hợp.
- Bắt buộc MFA cho mọi tài khoản có quyền quản trị.
- Ưu tiên phương thức phishing-resistant như passkey hoặc security key cho quyền cao.
- Dùng conditional access dựa trên device posture, risk signal và environment.
- Tắt hoặc hạn chế local password login nếu không có nhu cầu.
- Tắt tài khoản mặc định, guest hoặc test không cần thiết.
- Chặn password reuse và credential stuffing theo cơ chế phù hợp.
- Đặt rate limit, lockout/risk-based challenge và cảnh báo login bất thường.
- Đồng bộ vòng đời user/group với HR hoặc identity governance.
- Thu hồi phiên và credential khi nhân sự rời nhóm hoặc thiết bị bị mất.

### MFA không thay thế authorization

MFA xác minh thêm yếu tố khi đăng nhập, nhưng không quyết định user được sửa tài nguyên nào. Một user đã xác thực mạnh vẫn có thể có quyền quá rộng hoặc bị lừa phê duyệt thao tác. Authentication, authorization và transaction approval cần được thiết kế riêng.

## 7. Session, cookie và token lifecycle

Admin console thường giữ phiên đăng nhập để operator không phải xác thực lại cho mọi thao tác. Session bị đánh cắp có thể cho phép truy cập console mà không cần biết mật khẩu.

### Session cookie

- Dùng HTTPS toàn bộ và bật cookie Secure.
- Bật HttpOnly để JavaScript không đọc cookie session.
- Chọn SameSite phù hợp với luồng SSO và yêu cầu cross-site.
- Dùng cookie host-only khi có thể; hạn chế domain scope rộng.
- Không đặt session ID trong URL hoặc log.
- Rotate session ID sau login, MFA và privilege elevation.
- Đặt idle timeout và absolute lifetime phù hợp.
- Revoke session khi logout, password reset, account disable hoặc risk event.

Ví dụ cấu hình cookie minh họa:

~~~~http
Set-Cookie: __Host-admin_session=<opaque-value>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~~

Giá trị cookie phải là opaque session identifier ngẫu nhiên. Không nhúng role, secret hoặc dữ liệu cá nhân vào cookie nếu không có thiết kế bảo vệ phù hợp. SameSite cần được chọn theo luồng đăng nhập; cấu hình không phù hợp có thể làm hỏng callback SSO hoặc tạo lỗ hổng CSRF.

### Access token và refresh token

- Giới hạn audience, scope và thời hạn token.
- Không lưu token quản trị trong localStorage nếu có lựa chọn an toàn hơn.
- Bảo vệ refresh token bằng rotation, reuse detection và revoke.
- Không gửi token qua query string hoặc referrer.
- Xác minh issuer, audience, signature, expiry và claims ở backend.
- Không chấp nhận token chỉ vì frontend đã kiểm tra.
- Tách token của console khỏi token của automation hoặc service-to-service.

## 8. Authorization và phân tách nhiệm vụ

Console thường cung cấp nhiều role như viewer, operator, support, security admin, billing admin và super admin. Tên role không đủ để đánh giá quyền; cần map tới hành động API thực tế và resource scope.

### Nguyên tắc least privilege

- Tạo role theo nhiệm vụ, không theo cấp bậc chung chung.
- Tách quyền xem, export, sửa, xóa, cấp quyền và quản trị policy.
- Scope quyền theo tenant, project, account, environment hoặc resource.
- Không mặc định mọi operator được truy cập production.
- Dùng JIT elevation cho quyền cần trong thời gian ngắn.
- Review group membership và role assignment định kỳ.
- Hạn chế quyền tự cấp hoặc tự nâng role.
- Tách người yêu cầu, người phê duyệt và người thực thi khi tác động lớn.

### Ví dụ ma trận quyền

| Vai trò | Xem dữ liệu vận hành | Sửa cấu hình | Quản lý user/role | Export dữ liệu | Thao tác production |
|---|---|---|---|---|---|
| Viewer | Có | Không | Không | Không mặc định | Không |
| Operator | Có | Theo service scope | Không | Theo phê duyệt | Theo JIT |
| Support | Dữ liệu tối thiểu | Không | Không | Hạn chế | Không mặc định |
| IAM admin | Metadata identity | Policy theo phạm vi | Có | Audit theo policy | Không mặc định |
| Security admin | Security telemetry | Security policy | Theo nhiệm vụ | Có kiểm soát | Theo approval |
| Break-glass admin | Theo incident | Tạm thời | Tạm thời | Chỉ khi cần | Có, trong phạm vi incident |

Ma trận chỉ là mẫu. Cần xây dựng theo chức năng thực tế, tránh gán role rộng chỉ để đơn giản hóa giao diện.

## 9. Backend API và kiểm tra quyền ở server

Ẩn nút hoặc menu trên frontend không bảo vệ API. Người dùng có thể gọi trực tiếp endpoint, thay đổi object ID hoặc gửi request khác với luồng UI bình thường.

### Các lỗi thường gặp

- API chỉ kiểm tra user đã đăng nhập, không kiểm tra permission trên action.
- Backend tin role hoặc tenant ID do client gửi.
- API kiểm tra quyền ở frontend nhưng bỏ qua ở server.
- Một endpoint bulk/export có quyền rộng hơn endpoint xem từng object.
- GraphQL resolver hoặc nested resource không áp dụng authorization nhất quán.
- API version cũ còn hoạt động và thiếu kiểm tra mới.
- Background job thực thi yêu cầu đã được cấp quyền lúc enqueue nhưng không kiểm tra lại trạng thái khi chạy.

### Kiểm soát

- Xác minh identity và permission ở mỗi API operation nhạy cảm.
- Kiểm tra object-level authorization cho từng resource.
- Lấy tenant/project scope từ context đã xác thực.
- Kiểm tra quyền cả ở bulk operation, export, download và nested object.
- Dùng deny-by-default cho action chưa có policy.
- Tách read API và mutation API khi giúp đơn giản hóa quyền.
- Version hóa và deprecate endpoint cũ.
- Kiểm tra quyền ở worker khi thực thi job bất đồng bộ.
- Ghi audit cho thay đổi đặc quyền và dữ liệu nhạy cảm.

Một user có quyền read trên một object không mặc nhiên có quyền export toàn bộ collection hoặc xem object cùng loại thuộc tenant khác.

## 10. CSRF, XSS và clickjacking trong console

Admin console thường xử lý session cookie và có quyền cao. Lỗi web security phổ biến có thể gây tác động lớn hơn so với ứng dụng thông thường.

### Cross-Site Request Forgery (CSRF)

CSRF có thể khiến browser đang đăng nhập gửi request thay đổi trạng thái tới console. Kiểm soát:

- Dùng CSRF token hoặc cơ chế chống CSRF tương đương cho state-changing request.
- Kiểm tra Origin/Referer theo policy phù hợp.
- Dùng SameSite cookie như một lớp hỗ trợ, không coi là kiểm soát duy nhất.
- Không thực hiện thay đổi trạng thái bằng GET.
- Yêu cầu step-up hoặc confirmation cho hành động có tác động cao.
- Bảo vệ cả API dùng cookie và endpoint legacy.

### Cross-Site Scripting (XSS)

XSS trong origin quản trị có thể chạy JavaScript trong phiên operator. Kiểm soát:

- Encode output theo đúng HTML, attribute, JavaScript, CSS hoặc URL context.
- Tránh render HTML tùy ý từ dữ liệu user hoặc ticket.
- Dùng Content Security Policy phù hợp.
- Hạn chế script third-party và kiểm soát dependency.
- Sanitize nội dung rich text bằng thư viện được duy trì.
- Dùng Trusted Types khi nền tảng hỗ trợ.
- Không dựa vào HttpOnly để coi XSS đã được xử lý; script vẫn có thể thao tác UI và gọi API bằng session.

### Clickjacking

Console có thể bị nhúng trong iframe để lừa operator nhấp nút. Dùng frame-ancestors trong CSP hoặc X-Frame-Options phù hợp, và chỉ cho phép embedding nếu có nhu cầu được kiểm soát.

## 11. Re-authentication và step-up cho hành động nhạy cảm

Đăng nhập một lần không nên đủ cho mọi thao tác quản trị. Một session đang hoạt động có thể bị bỏ quên, chia sẻ máy hoặc bị chiếm.

Các hành động nên xem xét step-up:

- Tạo hoặc xóa admin account.
- Thay đổi IAM policy, role hoặc federation.
- Cấp, xoay vòng hoặc thu hồi credential.
- Export dữ liệu nhạy cảm hoặc toàn bộ tenant.
- Xóa account, database, backup hoặc production resource.
- Thay đổi network exposure, firewall hoặc security group.
- Tắt logging, monitoring hoặc security control.
- Impersonate user/customer.
- Deploy artifact hoặc thay đổi release policy.
- Khôi phục backup hoặc thực hiện data migration.

Step-up có thể yêu cầu MFA lại, xác minh thiết bị, nhập lý do, approval của người thứ hai hoặc thời gian chờ. Chọn theo tác động và khả năng đảo ngược của hành động.

## 12. JIT access, approval và break-glass

JIT (Just-In-Time) cấp quyền đặc quyền trong khoảng thời gian ngắn cho một nhiệm vụ cụ thể. Break-glass là cơ chế truy cập khẩn cấp khi luồng xác thực hoặc quản trị thông thường không khả dụng.

### JIT workflow

1. Operator mở yêu cầu gắn với incident, change hoặc ticket.
2. Nêu target, action, scope và thời hạn cần thiết.
3. Owner hoặc approver xác minh lý do và tác động.
4. Hệ thống cấp role tạm thời với TTL.
5. Operator thực hiện thao tác qua session được giám sát.
6. Hết hạn, role và session tự thu hồi.
7. Audit lưu yêu cầu, người duyệt, target, thời gian và kết quả.

### Break-glass

- Giữ số lượng break-glass identity tối thiểu.
- Bảo vệ credential trong vault hoặc cơ chế offline có kiểm soát.
- Yêu cầu nhiều người tham gia khi có thể.
- Cảnh báo ngay khi identity được sử dụng.
- Giới hạn scope và thời gian.
- Ghi lại lý do, incident và mọi thao tác.
- Xoay vòng credential sau khi dùng.
- Kiểm tra định kỳ khả năng truy cập và quy trình khôi phục.

Break-glass không nên trở thành lối đăng nhập thường ngày. Nếu được sử dụng, cần có review sau sự kiện và xác minh các thay đổi phát sinh.

## 13. Impersonation và hỗ trợ khách hàng

Một số support console cho phép nhân viên xem hoặc impersonate phiên của khách hàng để tái hiện lỗi. Đây là khả năng nhạy cảm vì operator có thể thấy dữ liệu hoặc thực hiện hành động trong context của user.

Các rủi ro:

- Support impersonation không cần ticket hoặc approval.
- Operator có thể truy cập tenant không được giao.
- Khách hàng không biết hoặc không thể nhận biết phiên hỗ trợ.
- Impersonation cho phép thay đổi dữ liệu hoặc giao dịch.
- Audit chỉ ghi user bị impersonate, không ghi operator thật.
- Phiên hỗ trợ tồn tại lâu hoặc không có nút kết thúc.

### Kiểm soát

- Tách chế độ view-only và action-capable impersonation.
- Yêu cầu ticket, lý do và approval cho dữ liệu nhạy cảm.
- Giới hạn tenant, user và thời gian.
- Hiển thị banner rõ ràng khi đang impersonate.
- Ghi cả operator identity, target identity và hành động.
- Chặn các thao tác không cần cho support như thay đổi credential, MFA hoặc payment destination.
- Cho phép kết thúc phiên và revoke token ngay.
- Thông báo cho customer khi policy hoặc pháp luật yêu cầu.

Không dùng credential của khách hàng để đăng nhập. Impersonation phải là chức năng được thiết kế, có audit và giới hạn rõ.

## 14. Export, download, bulk action và data leakage

Admin console có thể cung cấp export CSV/JSON, download report, backup, log bundle hoặc bulk update. Những chức năng này có thể làm lộ lượng dữ liệu lớn trong một thao tác.

Đánh giá:

- Ai có thể export và loại dữ liệu nào?
- Có kiểm tra tenant/resource scope trước khi tạo export không?
- Export được tạo bất đồng bộ có thể tải bởi ai?
- URL download có thời hạn và ràng buộc danh tính không?
- File có được lưu trong bucket private và mã hóa không?
- Có masking field, row limit hoặc approval không?
- Có log người yêu cầu, số record, phạm vi và thời gian tải không?
- CSV có thể gây formula injection khi mở bằng spreadsheet không?
- File có retention và deletion policy không?

Biện pháp:

- Tách quyền xem khỏi quyền export.
- Áp dụng field-level/row-level filtering.
- Giới hạn kích thước, số record và tần suất.
- Dùng signed URL ngắn hạn có kiểm soát identity nếu phù hợp.
- Không dùng URL download công khai hoặc khó đoán.
- Mask dữ liệu không cần thiết.
- Sanitize CSV cell bắt đầu bằng ký tự có thể bị spreadsheet hiểu là công thức.
- Audit cả lúc tạo export và lúc tải xuống.
- Xóa file tạm theo TTL và xác minh backup policy.

## 15. Secret, credential và integration management

Console có thể hiển thị hoặc quản lý API key, client secret, webhook secret, database password, certificate và cloud credential. Việc xem hoặc tạo secret phải là thao tác đặc quyền riêng.

Kiểm soát:

- Không hiển thị lại secret thô sau khi tạo nếu không cần.
- Mask secret trong UI, log, error và browser telemetry.
- Lưu secret trong secret manager hoặc vault.
- Tách quyền xem metadata, tạo, rotate, revoke và reveal secret.
- Không lưu secret trong URL, localStorage hoặc analytics event.
- Có expiry, rotation và owner cho integration credential.
- Thu hồi credential khi integration bị xóa hoặc owner rời tổ chức.
- Giới hạn scope, audience và resource của token.
- Audit mọi thao tác reveal, download, rotate và revoke.
- Không cho admin console ghi secret vào support ticket hoặc screenshot mặc định.

Console cũng cần bảo vệ secret của chính nó: client secret IdP, signing key, database credential và token tới cloud/control plane.

## 16. API token, automation và service identity

Không phải mọi thao tác admin đều do con người thực hiện. Script, bot, CI/CD pipeline và integration có thể gọi admin API bằng service identity.

Rủi ro:

- Token không có owner hoặc thời hạn.
- Automation dùng quyền super admin.
- Token được copy vào repository, pipeline log hoặc máy cá nhân.
- Service account không bị thu hồi khi integration kết thúc.
- API token không có scope theo environment/resource.
- Không phân biệt hành động của automation và người dùng.

Biện pháp:

- Identity riêng cho từng automation và integration.
- Workload identity/federation thay cho long-lived secret khi có thể.
- Scope hẹp theo API operation và resource.
- TTL, rotation và revoke rõ ràng.
- Lưu secret trong vault hoặc secret store của pipeline.
- Giới hạn source network và runner identity.
- Ghi audit với actor, client ID, job/run ID và correlation ID.
- Tách token production khỏi dev/test.
- Review automation account và permission định kỳ.

## 17. Admin API, versioning và endpoint legacy

Console có thể dùng nhiều API version hoặc endpoint nội bộ không xuất hiện trong giao diện. Endpoint legacy thường tồn tại lâu hơn frontend và có thể bỏ sót kiểm soát mới.

Rà soát:

- API route list và OpenAPI/spec.
- REST, GraphQL, RPC và WebSocket management endpoint.
- API version cũ và compatibility route.
- Debug/diagnostic endpoint.
- Bulk operation và batch endpoint.
- Internal API được gọi từ browser.
- API của mobile/desktop admin client.
- Webhook callback và integration endpoint.

Biện pháp:

- Duy trì inventory API và owner.
- Áp dụng authentication/authorization ở mọi endpoint.
- Tắt endpoint không còn dùng.
- Version hóa và có deprecation date.
- Rate limit theo identity, operation và resource.
- Validate schema và giới hạn payload.
- Kiểm tra CORS, CSRF và WebSocket origin.
- Không để API nội bộ tin rằng chỉ frontend mới có thể gọi.

## 18. Audit log và accountability

Admin console phải cho phép trả lời ai đã làm gì, với target nào, vào thời điểm nào, theo quyền nào và kết quả ra sao. Log đăng nhập đơn thuần không đủ để điều tra thay đổi cấu hình hoặc truy cập dữ liệu.

### Event cần ghi

- Login, logout, MFA challenge, failed authentication và session revoke.
- Role/group assignment, JIT grant và privilege elevation.
- View hoặc export dữ liệu nhạy cảm theo policy.
- Create/update/delete user, tenant, resource và configuration.
- Secret reveal, create, rotate và revoke.
- Impersonation start/stop và action trong phiên.
- Deployment, rollback, backup/restore và data migration.
- Thay đổi firewall, network, IAM, logging và security policy.
- Break-glass use và post-event review.
- Thay đổi API token, integration và service identity.

### Trường audit

| Trường | Mục đích |
|---|---|
| Actor | User/service identity thực hiện |
| Effective identity | Danh tính được impersonate hoặc delegated |
| Action | Operation được yêu cầu |
| Target | Resource, tenant, account hoặc environment |
| Before/after | Diff cấu hình nếu phù hợp |
| Timestamp | Thời điểm đồng bộ và chính xác |
| Source | Device, session, IP/network và client |
| Authorization | Role, scope, approval hoặc JIT grant |
| Reason | Ticket, incident hoặc business purpose |
| Result | Success, denied, failed hoặc partial |
| Correlation | Request ID, trace ID, job/run ID |

Log cần được gửi tới hệ thống tập trung với quyền ghi hạn chế, retention phù hợp và bảo vệ khỏi sửa/xóa bởi chính operator đang được giám sát. Không ghi password, token, cookie hoặc secret thô vào audit.

## 19. Monitoring và phát hiện hành vi quản trị bất thường

Console cần phát hiện cả hành vi đăng nhập bất thường lẫn thao tác có rủi ro cao.

### Tín hiệu cần theo dõi

- Đăng nhập từ thiết bị mới, network hoặc thời điểm bất thường.
- MFA fatigue, nhiều lần thất bại hoặc session song song bất thường.
- Privilege elevation ngoài ticket/change window.
- Tạo admin account, group hoặc API token mới.
- Export lượng dữ liệu lớn hoặc nhiều tenant.
- Impersonation không có lý do hoặc kéo dài bất thường.
- Thay đổi IAM, firewall, logging, backup hoặc security control.
- Secret reveal/rotate/revoke ngoài quy trình.
- API gọi trực tiếp từ client hoặc IP không thường dùng.
- Break-glass identity được sử dụng.
- Console hoặc admin API có route/listener mới.
- Audit pipeline bị dừng, lag hoặc thay đổi retention.

### Detection logic

- Baseline theo operator role, workload và environment.
- Kết hợp identity risk, device posture, action sensitivity và target.
- Phát cảnh báo theo chuỗi hành động, ví dụ tạo token rồi export dữ liệu.
- Phát hiện thao tác hàng loạt và truy cập chéo tenant.
- Tự động yêu cầu step-up hoặc tạm dừng action khi risk cao theo policy.
- Gắn alert với session và audit event để điều tra nhanh.

Không nên chỉ cảnh báo theo IP hoặc vị trí. Một operator hợp lệ có thể làm việc từ nhiều mạng; tín hiệu nên kết hợp danh tính, thiết bị, scope và hành vi.

## 20. Browser, endpoint và third-party script

Admin console thường được sử dụng trên browser có nhiều extension, profile và ứng dụng tích hợp. Nếu endpoint bị malware hoặc browser extension độc hại chiếm quyền, session quản trị có thể bị lạm dụng.

Biện pháp:

- Dùng managed device cho quyền cao.
- Tách browser profile công việc và tài khoản cá nhân.
- Hạn chế extension và chỉ cho phép extension được duyệt.
- Bật endpoint protection, disk encryption và screen lock.
- Cập nhật browser và OS.
- Dùng phishing-resistant MFA.
- Hạn chế third-party script trên origin quản trị.
- Dùng CSP, Subresource Integrity khi phù hợp và dependency review.
- Không nhúng analytics hoặc chat widget không cần thiết vào admin origin.
- Tránh mở console trong shared/public computer.

Với console đặc biệt nhạy cảm, có thể dùng privileged access workstation hoặc browser isolation theo mô hình tổ chức.

## 21. Multi-tenant console và object-level authorization

SaaS admin console thường có khả năng quản lý nhiều tenant. Ranh giới tenant cần được kiểm tra ở mọi API và mọi chức năng bulk/export.

Các lỗi:

- UI lọc tenant nhưng API nhận tenant ID tùy ý.
- Search endpoint trả object ngoài tenant.
- Export job chạy bằng service account có quyền toàn hệ thống.
- Support operator được gán quyền toàn tenant thay vì tenant cụ thể.
- Cache hoặc background task giữ tenant context sai.
- URL download không ràng buộc tenant và actor.

Kiểm soát:

- Lấy tenant context từ identity/session đã xác minh.
- Kiểm tra membership và object ownership ở backend.
- Gắn tenant scope vào query, job và export artifact.
- Dùng service identity có quyền đúng tenant hoặc data partition.
- Test cross-tenant bằng hai tenant thử nghiệm.
- Audit target tenant và actor riêng biệt.
- Không dùng ID khó đoán như biện pháp authorization.

## 22. Configuration change, deployment và dangerous operation

Admin console có thể thay đổi cấu hình trực tiếp hoặc kích hoạt pipeline. Một thay đổi có thể ảnh hưởng nhiều dịch vụ và tạo ra đường tấn công mới.

Các thao tác nhạy cảm:

- Mở public listener hoặc thay firewall.
- Thay DNS, certificate hoặc TLS policy.
- Cấp IAM role hoặc thay federation.
- Tắt MFA, audit, alert hoặc security policy.
- Sửa backup retention hoặc xóa backup.
- Thay image, artifact, command hoặc deployment target.
- Thay webhook, connector hoặc outbound destination.
- Thay encryption key hoặc secret reference.
- Xóa tenant, user, database hoặc production resource.

Kiểm soát:

- Phân loại hành động theo tác động và khả năng đảo ngược.
- Yêu cầu preview/diff trước khi áp dụng.
- Dùng approval hai người cho thay đổi diện rộng.
- Step-up authentication trước thao tác nguy hiểm.
- Có change ticket, reason và rollback plan.
- Dùng IaC/pipeline có review thay cho sửa tay khi phù hợp.
- Tách quyền thay đổi policy khỏi quyền vận hành thông thường.
- Thực hiện dry-run hoặc validation trước khi apply.
- Theo dõi kết quả và xác minh trạng thái sau thay đổi.

## 23. Error handling và thông tin nội bộ

Console có thể hiển thị stack trace, query, path, tenant ID, cloud resource ID hoặc cấu hình backend khi lỗi. Thông tin này có thể giúp kẻ tấn công hiểu topology và dependency.

Biện pháp:

- Hiển thị lỗi tổng quát cho user; giữ chi tiết trong log bảo vệ.
- Không trả secret, token, stack trace hoặc connection string.
- Dùng correlation ID để hỗ trợ tra cứu.
- Che dữ liệu nhạy cảm trong form validation và API error.
- Tránh lộ tên account/project/tenant ngoài quyền.
- Kiểm tra error behavior ở frontend, API và background job.
- Không đưa nội dung request nhạy cảm vào telemetry hoặc crash report.

## 24. Inventory và đánh giá effective privilege

Inventory console cần kết nối user/group, role, API, resource và hành động. Chỉ liệt kê tài khoản admin là chưa đủ.

Các bước:

1. Xác định console, frontend, API và các control plane được điều khiển.
2. Thu thập identity provider, SSO assignment và group mapping.
3. Lập danh sách role, permission, scope và privileged action.
4. Liên kết operator với group, role và JIT entitlement.
5. Kiểm tra service account, API token, bot và integration.
6. Xác định API endpoint và background job tương ứng.
7. Đánh giá export, impersonation, secret management và bulk action.
8. Đối chiếu access path, device policy và network restriction.
9. Xác minh audit coverage và detection.
10. So sánh quyền hiện tại với nhiệm vụ và thu hẹp ngoại lệ.

### Ma trận inventory mẫu

| Console | Actor | Role | Scope | API/action | Approval | Audit |
|---|---|---|---|---|---|---|
| Cloud admin | Platform operator | Network operator | Một account | Sửa security group | JIT/change | Có |
| SaaS support | Support agent | View-only | Tenant được giao | Xem profile đã mask | Ticket | Có |
| IAM portal | Identity admin | Role manager | Một organization | Gán group/role | Hai người | Có |
| CI/CD admin | Release operator | Deploy approver | Một production project | Approve release | Change record | Có |

Ma trận cần bổ sung API token, service identity và quyền kế thừa từ group/policy. Một actor có thể nhận quyền từ nhiều nguồn, vì vậy cần tính effective privilege.

## 25. Controlled validation và kiểm thử

Kiểm thử chỉ thực hiện trên console, API, identity và environment được phê duyệt. Dùng tài khoản thử nghiệm, tenant giả lập và resource không nhạy cảm. Không thực hiện thay đổi destructive, export dữ liệu thật hoặc thử leo thang quyền trên production ngoài phạm vi được duyệt.

### Các trường hợp kiểm tra

- User chưa đăng nhập không truy cập được frontend/API quản trị.
- MFA và conditional access được áp dụng cho role nhạy cảm.
- Session hết hạn, logout và revoke có hiệu lực.
- Cookie có Secure, HttpOnly và SameSite phù hợp.
- CSRF protection chặn request thay đổi trạng thái không hợp lệ.
- XSS output encoding, CSP và clickjacking policy hoạt động.
- Backend API kiểm tra action permission và object-level authorization.
- User không thể đổi tenant/object ID để truy cập resource khác.
- Viewer không thể gọi mutation API trực tiếp.
- Export, download và bulk action áp dụng đúng scope và audit.
- Impersonation có ticket, banner, giới hạn thời gian và operator audit.
- JIT/step-up/approval được yêu cầu cho thao tác nhạy cảm.
- Break-glass được cảnh báo, audit và thu hồi sau phiên.
- API token/automation identity có scope, expiry và owner.
- Audit pipeline ghi actor, target, action, result và correlation ID.
- Endpoint legacy/debug không còn hoạt động ngoài inventory.

### Tiêu chí hoàn tất

- Mọi console và API có owner, purpose và scope.
- Identity cá nhân, MFA và session policy phù hợp.
- Effective privilege tối thiểu và có JIT cho quyền cao.
- Backend kiểm tra quyền trên từng action/resource.
- Tenant isolation được xác minh.
- Hành động nhạy cảm có step-up/approval khi cần.
- Audit không thể bị operator thông thường sửa hoặc xóa.
- Có detection cho account, role, export và config change bất thường.

## 26. Xử lý khi admin console bị xâm nhập

Khi có dấu hiệu console hoặc operator session bị chiếm:

1. Xác định console, actor, session, device, IP/network và thời gian.
2. Revoke session, refresh token và credential có nguy cơ bị lộ.
3. Tạm dừng JIT grant, API token hoặc integration identity liên quan theo incident policy.
4. Kiểm tra role/group mới, user mới, key mới và policy thay đổi.
5. Rà soát export, secret reveal, impersonation và bulk action.
6. Kiểm tra thay đổi trên cloud, cluster, database, CI/CD và ứng dụng downstream.
7. Bảo toàn audit log và evidence; xác minh pipeline log không bị gián đoạn.
8. Khôi phục cấu hình từ source of truth đã xác minh và đánh giá tác động.
9. Rotate secret/key nếu có khả năng bị truy cập.
10. Kiểm tra persistence như webhook, service account, automation token hoặc scheduled job.
11. Thông báo owner và các nhóm incident response theo quy trình.
12. Thực hiện post-incident review và cập nhật inventory/detection.

Chỉ đổi mật khẩu không đủ nếu attacker đã tạo token, role, webhook hoặc service identity mới. Cần kiểm tra cả các cơ chế duy trì quyền truy cập.

## 27. Lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Biện pháp |
|---|---|---|
| Console public không có conditional access | Tăng khả năng dò tìm và credential attack | Private access hoặc kiểm soát identity/device |
| Tài khoản admin dùng chung | Không truy nguyên actor và khó thu hồi | Danh tính cá nhân và JIT |
| MFA chỉ áp dụng ở login nhưng không có step-up | Session bị chiếm có thể làm thao tác nguy hiểm | Re-authentication/approval theo action |
| Frontend ẩn chức năng nhưng API không kiểm tra | Gọi trực tiếp API vượt quyền UI | Server-side authorization |
| Tenant ID do client quyết định | Cross-tenant access | Derive context từ identity và kiểm tra object |
| Cookie session thiếu bảo vệ | Session theft hoặc CSRF | Secure, HttpOnly, SameSite và CSRF token |
| XSS trong admin origin | Script thao tác bằng quyền operator | Output encoding, CSP và dependency control |
| Export không giới hạn | Rò rỉ dữ liệu hàng loạt | Tách permission, approval, limit và audit |
| Impersonation không ghi operator thật | Lạm dụng support và khó điều tra | Actor/target audit, banner và TTL |
| API token admin dài hạn | Credential compromise kéo dài | Scope hẹp, expiry, rotation và vault |
| Break-glass dùng thường ngày | Bypass quy trình và giảm accountability | Chỉ dùng incident, alert và review |
| Audit có thể bị xóa bởi admin | Mất bằng chứng | Centralized immutable logging |
| Endpoint legacy/debug còn hoạt động | Bỏ sót policy mới | API inventory và decommission |
| Automation dùng super admin | Một pipeline compromise ảnh hưởng toàn hệ thống | Workload identity và least privilege |

## 28. Ưu tiên rủi ro

Đánh giá dựa trên khả năng tiếp cận, quyền, loại dữ liệu, hành động có thể thực hiện và phạm vi hệ thống bị tác động.

| Tình huống | Tác động tiềm tàng | Ưu tiên |
|---|---|---|
| Public admin console cho phép đăng nhập bằng credential yếu hoặc thiếu MFA | Chiếm tài khoản quản trị | Rất cao |
| Admin API thiếu object/tenant authorization | Truy cập hoặc sửa dữ liệu ngoài scope | Rất cao |
| Session operator có quyền super admin và không có step-up | Lạm dụng toàn bộ quyền khi session bị chiếm | Rất cao |
| Export hoặc impersonation không audit | Rò rỉ dữ liệu và khó truy nguyên | Cao |
| Automation token có quyền admin và không expiry | Persistence sau khi pipeline/host bị compromise | Cao |
| Audit có thể bị sửa bởi console admin | Mất bằng chứng và che giấu hành vi | Cao |
| Console internal có SSO, MFA, JIT và audit | Rủi ro giảm theo các lớp kiểm soát | Theo dõi |
| Viewer chỉ đọc metadata đã mask | Phạm vi quyền hẹp hơn | Theo dõi |

Không xếp hạng chỉ dựa trên việc console có public hay private. Cần xem authentication, effective permission, API behavior, target scope và khả năng giám sát.

## 29. Quản lý vòng đời và thay đổi

Admin console cần được review khi thêm chức năng, API, role, integration hoặc control plane mới.

| Giai đoạn | Việc cần làm |
|---|---|
| Yêu cầu | Ghi owner, user group, purpose, data và control scope |
| Thiết kế | Xác định access path, IdP, role, API và privileged action |
| Review | Đánh giá session, CSRF/XSS, tenant isolation, export và audit |
| Phê duyệt | Owner, security và platform xác nhận quyền/tác động |
| Triển khai | Qua pipeline có review, policy check và rollback |
| Xác minh | Test role, API, session, step-up, audit và alert |
| Vận hành | Review group, token, session, access log và drift |
| Thu hồi | Disable console, API, DNS, SSO assignment, token và integration |

Console tạm thời hoặc portal hỗ trợ chiến dịch cần expiry. Khi decommission, xác minh cả frontend, API, DNS, certificate, service identity, webhook, database credential và audit retention.

## 30. Ví dụ áp dụng: bảo vệ SaaS admin console

Một nền tảng SaaS có console quản trị user, tenant, billing và cấu hình production. Nhân viên support cần xem hồ sơ khách hàng để xử lý ticket; platform operator cần triển khai thay đổi; IAM admin quản lý group và role. Ban đầu, tất cả dùng một role admin và một số API export được gọi trực tiếp từ browser.

Nhóm inventory xác định console có thể đọc nhiều tenant, tạo API token, impersonate user và thay đổi cấu hình billing. Một số thao tác không yêu cầu MFA lại, và audit chỉ ghi user đang được impersonate.

Nhóm thiết kế lại:

| Thành phần | Thiết kế | Kiểm soát |
|---|---|---|
| Authentication | SSO qua IdP | Phishing-resistant MFA và managed device |
| Session | Cookie host-only, TTL và revoke | Rotation sau elevation, idle/absolute timeout |
| Support | Role view-only theo tenant/ticket | Mask field, banner và operator/target audit |
| Platform operator | Role theo service/environment | JIT và approval cho production |
| IAM admin | Quyền quản lý group/role riêng | Step-up và dual approval cho quyền cao |
| Export | Permission riêng và giới hạn scope | Ticket, row limit, signed download TTL và audit |
| Admin API | Authorization ở backend | Object-level và tenant scope |
| Automation | Service identity riêng | Workload federation, scope hẹp và expiry |
| Audit | Centralized security log | Immutable retention và alert |

Nhóm bổ sung CSRF token, CSP, output encoding và frame-ancestors policy. API export xác minh quyền trên từng tenant, không dùng tenant ID do browser gửi làm nguồn quyết định. Impersonation chỉ cho phép view-only theo ticket; mọi action được ghi với cả operator và target identity. Thao tác tạo token, thay đổi billing hoặc cấp role yêu cầu step-up và approval theo mức tác động.

Kiểm thử staging xác minh support agent không thể truy cập tenant ngoài ticket, viewer không thể gọi mutation API, session revoke có hiệu lực, export URL hết hạn và audit ghi đầy đủ actor/target. Nhóm cũng kiểm tra automation token không thể thay đổi IAM policy và break-glass use tạo alert ngay lập tức.

Ví dụ cho thấy admin console cần được bảo vệ như một control plane: identity, session, authorization, API, workflow và audit phải cùng thực thi ranh giới quyền.

## 31. Chỉ số theo dõi

Các chỉ số hữu ích:

- Số admin console và admin API theo environment/control scope.
- Tỷ lệ console có owner, purpose và inventory API.
- Tỷ lệ admin user dùng SSO và phishing-resistant MFA.
- Số tài khoản dùng chung, local login và guest admin còn hoạt động.
- Số role có quyền super admin hoặc scope đa tenant.
- Số JIT grant, thời lượng grant và grant quá hạn.
- Số API token/automation identity không owner hoặc không expiry.
- Số export, impersonation và secret reveal theo actor/tenant.
- Số session revoke, login risk và MFA failure.
- Số API authorization denial và cross-tenant attempt.
- Tỷ lệ privileged action có step-up/approval và audit.
- Thời gian phát hiện thay đổi role, user, token hoặc security policy.
- Số endpoint legacy/debug và console không còn owner.

Định nghĩa rõ mẫu số, nguồn telemetry và phạm vi. Tỷ lệ MFA cao không chứng minh console an toàn nếu API vẫn thiếu authorization hoặc token automation có quyền rộng.

## 32. Danh sách tự kiểm tra

Trước khi coi admin console đã được quản lý, hãy kiểm tra:

1. Đã kiểm kê frontend, admin API, hostname, endpoint và control plane liên quan chưa?
2. Mỗi console có business owner, technical owner, purpose và environment không?
3. Access path có giới hạn theo network, managed device và identity policy không?
4. Operator dùng danh tính cá nhân, SSO và MFA phù hợp không?
5. Session cookie, token, TTL, rotation và revoke có được kiểm soát không?
6. Role/permission có least privilege, scope theo resource/tenant và review định kỳ không?
7. Backend kiểm tra authorization trên từng action và object không?
8. CSRF, XSS, clickjacking, CORS và WebSocket origin đã được kiểm tra chưa?
9. Hành động nhạy cảm có step-up, JIT hoặc dual approval phù hợp không?
10. Impersonation có ticket, TTL, banner và audit actor/target không?
11. Export, download, bulk action và secret reveal có giới hạn và audit không?
12. API token, bot, connector và automation identity có owner, scope và expiry không?
13. Endpoint legacy/debug và API version cũ đã được xử lý chưa?
14. Audit log có actor, target, action, result, reason và correlation ID không?
15. Monitoring có phát hiện privilege change, export, impersonation và break-glass không?
16. Có quy trình incident response để revoke session/token và kiểm tra persistence không?

Nếu chưa thể trả lời, hãy ghi rõ console, actor, role, scope, API, privileged action và người chịu trách nhiệm xác minh. Một admin-console inventory hữu ích phải cho biết ai có thể truy cập giao diện nào, thực hiện hành động gì trên tài nguyên nào, qua đường nào, quyền được cấp trong bao lâu và hệ thống có thể phát hiện cũng như thu hồi quyền đó ra sao.
