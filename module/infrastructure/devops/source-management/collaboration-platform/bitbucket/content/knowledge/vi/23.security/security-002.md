# Phối hợp SSO, chính sách danh tính và quản lý tổ chức khi được hỗ trợ

Một nhóm phát triển dùng Bitbucket để quản lý mã nguồn thường đồng thời dùng Jira, Confluence, dịch vụ CI/CD và nhiều tài khoản nhà thầu. Nếu người dùng phải đăng nhập riêng từng công cụ, bộ phận IT khó áp dụng chính sách xác thực thống nhất và khó thu hồi quyền đúng lúc khi người dùng chuyển nhóm hoặc nghỉ việc. **Single Sign-On (SSO)**, **quản lý danh tính cấp tổ chức**, **user provisioning** và **quyền truy cập repository** giúp giải quyết các phần khác nhau của vấn đề này, nhưng chúng **không phải một tính năng duy nhất**.

Trên **Bitbucket Cloud**, đăng nhập trình duyệt có thể được điều phối qua **Atlassian organization + Atlassian Guard Standard + identity provider (IdP)**. Tuy nhiên, **Git qua SSH**, **Git qua HTTPS**, **REST API**, **Pipelines tokens**, quyền **workspace/repository** và **deployment secrets** là những lớp khác cần quản lý riêng. Một người đăng nhập SSO thành công **không tự có quyền đọc repository**, và một tài khoản bị xóa khỏi nhóm repository **không tự đồng nghĩa mọi token/SSH key ngoài phạm vi đó đã được kiểm kê**.

Bài học thuộc chương **Bảo mật** của mô-đun **COLLABORATION_BITBUCKET**. Nội dung gắn quản trị danh tính với Bitbucket workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Pipelines, webhook, runner và bảo mật phát hành theo nhóm.

> **Quy tắc trung tâm (đối chiếu 12/2026):** Thiết kế theo bốn lớp độc lập: **(1) Ai là người dùng?** — Atlassian account/IdP; **(2) Người đó xác thực thế nào?** — SAML SSO/MFA/chính sách tổ chức; **(3) Người đó được truy cập tài nguyên nào?** — app/workspace/project/repository roles; **(4) Chương trình hoặc Git CLI truy cập bằng credential nào?** — SSH keys, API/access tokens, OAuth, CI identity. Không coi việc bật SSO là thay thế ba lớp còn lại. **Chỉ áp dụng các tính năng thật sự có trong plan và mô hình quản trị của workspace.**

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **Atlassian organization**, **Bitbucket workspace**, **repository**, **managed account**, **IdP** và **authentication policy**.
2. Giải thích SAML SSO phục vụ **đăng nhập**, SCIM phục vụ **vòng đời tài khoản**, còn quyền Bitbucket điều khiển **authorization**.
3. Xác định những điều kiện cần cho **Atlassian Guard Standard** và những kiểm soát riêng của **Bitbucket Cloud Premium**.
4. Phác thảo trình tự **verify domain → claim managed accounts → IdP directory → SAML → pilot policy → enforce SSO**.
5. Hiểu sự khác nhau giữa workspace được tạo trong **Atlassian Administration** và workspace cũ được **link** vào organization.
6. Trình bày giới hạn hiện tại: **SCIM account provisioning được hỗ trợ, nhưng không tự đồng bộ nhóm SCIM vào Bitbucket repository/workspace groups**.
7. Lập phương án kiểm thử **MFA, đăng nhập SSO, tài khoản ngoài domain, tài khoản khẩn cấp và offboarding**.
8. Phân biệt **browser SSO** với Git SSH, HTTPS API token và CI/service credentials.
9. Áp dụng nguyên tắc **least privilege**, kiểm toán nhóm/quyền repository và thu hồi secrets/keys/token khi thay đổi nhân sự.
10. Đối chiếu **Cloud** với **Bitbucket Data Center** mà không sao chép tùy tiện cấu hình SAML hoặc user directory.

## 2. Mô hình bốn lớp: danh tính, xác thực, ủy quyền, máy móc

~~~mermaid
flowchart TD
    H["HR/IT: nhân sự và trạng thái làm việc"] --> IDP["Identity provider: Microsoft Entra ID / Okta / IdP được duyệt"]
    IDP -->|"SAML SSO và MFA"| A["Atlassian account / managed account"]
    IDP -->|"SCIM account provisioning (khi cấu hình)"| A
    A --> ORG["Atlassian organization: authentication policies"]
    ORG --> BB["Bitbucket Cloud workspace"]
    BB --> REPO["Project/repository permissions"]
    REPO --> PR["Push, PR, review, merge, Pipelines"]
    CI["CI, Git CLI, integrations"] -->|"SSH / token / OAuth: quản lý riêng"| BB
    ORG -. "không tự cấp quyền repo" .-> REPO
~~~

**Đọc sơ đồ đúng cách:** IdP giúp xác nhận người dùng; organization áp chính sách xác thực với **managed accounts**; Bitbucket có tầng **app access/workspace/repository permissions**. Tài khoản CI và Git credentials cần được xét độc lập. Mũi tên nét đứt nhấn mạnh SSO/SCIM **không tự làm cho người dùng trở thành admin repository**.

| Câu hỏi vận hành | Lớp chịu trách nhiệm chính | Ví dụ |
| --- | --- | --- |
| Ai là nhân viên được quản lý? | Domain verification, account claim, IdP/HR | `dev@company.example` là managed account |
| Xác thực bằng gì? | SAML SSO, MFA, authentication policy | Mọi nhân viên đăng nhập qua IdP |
| Người dùng có quyền vào Bitbucket không? | App/workspace access và admin | Được cấp quyền sử dụng workspace |
| Có được push vào repository? | Repository roles/branch restrictions | Write trên `checkout-api`, không được push trực tiếp `main` |
| Có được merge PR? | Repository roles, merge checks, branch permissions | Có permission và các checks đạt |
| Bot được gọi REST API? | OAuth/scoped API/access token, token owner | Bot chỉ có `pullrequest:read` hoặc scope phù hợp |
| Runner có được deploy Production? | Deployment permissions, environment secrets, runner/host security | CI runner không tự mang prod credential |

**Authentication** trả lời “ai đang yêu cầu?”, **authorization** trả lời “được làm gì?”. **SCIM provisioning** tạo/cập nhật/vô hiệu hóa tài khoản; nó **không phải giao thức đăng nhập** như SAML.

## 3. Các thành phần tổ chức trong Bitbucket Cloud

### 3.1. Atlassian organization

**Atlassian organization** là không gian quản trị cấp doanh nghiệp tại `https://admin.atlassian.com`. Tại đây admin có thể quản lý domain được xác minh, tài khoản do tổ chức quản lý, IdP directories, authentication policies và những quyền/ứng dụng được hỗ trợ.

**Organization admin** không mặc nhiên có mọi quyền Git trong từng private repository. Mô hình phân quyền của ứng dụng vẫn phải được kiểm tra, nhất là các workspace lịch sử đã có group/admin riêng.

### 3.2. Bitbucket workspace

**Workspace** tổ chức các repositories, projects và quyền cộng tác Bitbucket Cloud. Workspace có **ID/slug** riêng và có thể được quản trị theo các mô hình khác nhau:

- Workspace mới được tạo từ **Atlassian Administration**, tích hợp mô hình app/user administration mới.
- Workspace cũ có thể đang quản lý người dùng/nhóm trong giao diện Bitbucket, hoặc đủ điều kiện **link** tới organization và chuyển dần theo lộ trình quản trị tập trung.

**Không mặc định các menu hoặc API user-management giống nhau ở mọi workspace**. Kiểm tra workspace thực tế đang được quản lý từ đâu trước khi viết runbook.

### 3.3. Repository/project permissions

Quyền repo/project quyết định ai có **Read**, **Write** hay **Admin** theo mô hình Bitbucket hiện hành. Branch restrictions, PR approvals, merge checks và deployment permissions là các lớp kiểm soát cụ thể hơn.

Ví dụ người dùng đăng nhập SSO là `dev@company.example`:

~~~text
Atlassian account: ACTIVE / managed
SAML SSO: SUCCESS
Bitbucket workspace access: GRANTED
Repository checkout-api: READ
Repository payment-core: NO ACCESS
Branch main: protected, direct push blocked
Pull request review: quyền theo repo/nhóm
~~~

Không suy ra người này có Write/Admin chỉ từ trạng thái SSO SUCCESS.

### 3.4. Identity provider (IdP)

IdP có thể là **Microsoft Entra ID**, **Okta**, AD FS hoặc một nhà cung cấp SAML được hỗ trợ. IdP thường quản lý mật khẩu, MFA, Conditional Access và nguồn dữ liệu nhân viên. Atlassian đóng vai **service provider** trong luồng SAML.

**IdP administrator** và **Atlassian organization administrator** có thể là hai nhóm người khác nhau. Cả hai phải phối hợp để tránh lỗi certificate, metadata, email/NameID hoặc khóa đăng nhập toàn công ty.

## 4. Tính năng nào cần Guard, Bitbucket Premium hoặc điều kiện khác?

Không dùng chữ “Premium” chung chung: **Atlassian Guard Standard/Premium** và **Bitbucket Cloud Premium** là **những dịch vụ/gói khác nhau**.

| Khả năng | Nơi cấu hình | Điều kiện theo tài liệu Atlassian | Mục đích |
| --- | --- | --- | --- |
| Domain verification/claim managed accounts | Atlassian Administration | Organization/admin và quyền domain | Xác định tài khoản tổ chức |
| SAML SSO cho managed users | Atlassian Administration + IdP | **Atlassian Guard Standard** hoặc entitlement tương ứng | Xác thực tập trung |
| Authentication policies đa nhóm | Atlassian Administration | **Guard Standard** cho nhiều policies/SSO | Rollout khác mức rủi ro |
| SCIM 2.0 account provisioning | Atlassian Administration + IdP | **Guard Standard** | Create/update/deactivate accounts |
| Bắt buộc 2SV cho managed accounts không SSO | Authentication policy | Một số tính năng 2SV cơ bản có trên nhiều gói | Tăng an toàn đăng nhập |
| SSO MFA khi enforced SAML | IdP | MFA/Conditional Access của IdP | Áp chính sách xác thực doanh nghiệp |
| Require 2SV cho private workspace content | Bitbucket workspace Access controls | **Bitbucket Cloud Premium** | Kiểm soát private content |
| IP allowlisting cho private content | Bitbucket workspace Access controls | **Bitbucket Cloud Premium** | Giới hạn mạng truy cập source |
| Bitbucket repository roles/branch restrictions | Bitbucket | Quyền admin và tính năng theo gói | Authorization Git |
| Audit logs cấp organization | Atlassian Administration | Phụ thuộc Guard/plan và phạm vi events | Giám sát thay đổi |

**Đặc biệt:** SAML SSO qua Guard không phải bằng chứng workspace đã mua **Bitbucket Premium**, và Bitbucket Premium cũng **không tự kích hoạt SAML SSO** nếu chưa có Guard/organization/IdP tương ứng.

**Điều kiện “khi được hỗ trợ”** trong tiêu đề rất quan trọng: một tính năng có thể phụ thuộc gói, nơi quản trị workspace, kiểu Atlassian account, loại user, IdP, phiên bản Cloud rollout hoặc loại Bitbucket Data Center. Hãy xác định **capability matrix thực tế của tổ chức** trước khi bật chính sách hàng loạt.

## 5. Verify domain và claim managed accounts

### 5.1. Vì sao cần xác minh domain?

Một organization chỉ có thể **quản lý danh tính người dùng mang domain mà tổ chức chứng minh quyền sở hữu**. Ví dụ tổ chức quản lý `company.example` có thể xác minh quyền sở hữu domain này trước khi **claim** những Atlassian accounts phù hợp.

Quy trình tổng quát:

~~~text
1. Kiểm kê domain đang dùng trong công ty và công ty con.
2. Chọn Atlassian organization chính xác.
3. Xác minh quyền sở hữu domain bằng phương thức Atlassian cung cấp.
4. Rà soát tài khoản hiện có mang domain và quyền truy cập sản phẩm.
5. Chọn cách claim phù hợp với policy.
6. Thông báo người dùng rằng tài khoản sẽ được tổ chức quản lý.
7. Theo dõi trạng thái managed accounts và authentication policies.
~~~

Atlassian hỗ trợ các phương thức xác minh như **DNS-based verification** theo hướng dẫn Admin; admin cần phối hợp chủ DNS để tránh tạo sai record. **Không chỉnh DNS production chỉ từ ví dụ trong bài**.

### 5.2. Verify khác claim

| Hành động | Ý nghĩa | Lỗi suy luận |
| --- | --- | --- |
| Verify domain | Chứng minh organization sở hữu domain | “Mọi tài khoản đã được quản lý” |
| Claim accounts | Chuyển các Atlassian accounts đủ điều kiện thành managed | “Mọi tài khoản có quyền Bitbucket” |
| Assign authentication policy | Quy định cách managed users xác thực | “Người dùng có quyền repo” |
| Grant app/workspace access | Cho phép sử dụng Bitbucket workspace | “Người dùng được phép merge mọi PR” |
| Grant repository role | Phân quyền repo cụ thể | “Đã có MFA/SSO” |

Không phải mọi account có email domain đều luôn claim được; có thể có **account đã thuộc organization khác** hoặc yêu cầu lựa chọn claim một phần theo chính sách.

### 5.3. Review trước claim

Trước khi claim số lượng lớn:

- Kiểm tra người dùng trùng tên/email, tài khoản nhân viên đã nghỉ và tài khoản dịch vụ.
- Tìm các Atlassian organizations khác đang quản lý domain/account.
- Xác định nhóm nào dùng Jira/Confluence/Bitbucket bên ngoài organization này.
- Thống kê những admin cần duy trì quyền truy cập trong thời gian migration.
- Xác nhận ảnh hưởng thông báo cho người dùng, chính sách email và hợp đồng/chi phí Guard.
- Dùng **test cohort** trước thay vì áp mọi account tức thì.

**Không tự claim domain hoặc di chuyển quyền sở hữu tài khoản vì muốn thêm một bài test SSO**. Đây là thay đổi nhận dạng cấp doanh nghiệp, cần owner và change approval rõ.

## 6. Liên kết Bitbucket workspace với Atlassian organization

### 6.1. Workspace tạo từ Atlassian Administration

Với mô hình quản trị mới, organization admin có thể tạo Bitbucket workspace tại:

~~~text
admin.atlassian.com
  → chọn đúng organization
  → Atlassian apps / Apps
  → Add app
  → Bitbucket
  → tên workspace và xác nhận
~~~

Sau đó việc quản lý app access và người dùng có thể tập trung trong Atlassian Administration, tùy mô hình workspace. Người có quyền repo vẫn cần được cấp quyền thực tế.

### 6.2. Workspace cũ và chức năng Link Bitbucket

Tài liệu Atlassian có hướng dẫn liên kết workspace cũ đủ điều kiện:

~~~text
Atlassian Administration
  → chọn organization
  → Apps / Atlassian apps
  → More actions
  → Link Bitbucket
  → chọn workspace đủ điều kiện và xác nhận
~~~

**Phải có quyền admin cần thiết cả ở organization và workspace** và workspace phải **eligible** để link. Không phải mọi workspace luôn xuất hiện trong danh sách được link.

### 6.3. Ba điều không tự xảy ra sau link

Theo tài liệu chính thức:

1. **Không tự đổi users/groups/repository permissions/admin roles** hiện hữu trong Bitbucket chỉ vì workspace được link.
2. **Không tự sửa integration credentials, service accounts, Pipelines, API tokens** đang dùng.
3. **Không tự gộp billing hoặc chuyển plan** chỉ vì liên kết.

Với workspace cũ, có thể có giai đoạn users/groups vẫn được quản lý trong Bitbucket, dù organization đã liên kết để làm audit/Guard. Mô hình quản trị tập trung sẽ khác giữa workspace cũ và workspace tạo mới trong Atlassian Administration.

### 6.4. Không dễ rollback thao tác link

Atlassian KB hiện mô tả **workspace đã link không thể đơn giản unlink hoặc chuyển sang organization khác**. Vì vậy:

- Chỉ định đúng organization đích và owner pháp lý/billing.
- Kiểm tra workspace ID, admin hiện tại, tích hợp Jira và phạm vi người dùng.
- Chạy change approval trước hành động link.
- Chuẩn bị migration plan cho users/groups khi có thay đổi quản trị tập trung.
- Không dùng nút Link Bitbucket trên workspace production như một thao tác thử.

**Liên kết organization là quyết định kiến trúc/quản trị**, không phải một cách bật SSO tạm thời rồi undo bằng một lần click.

## 7. SSO là gì và áp dụng được ở đâu?

**SAML 2.0 SSO** cho phép một người dùng truy cập Bitbucket Cloud và các ứng dụng Atlassian khác bằng cơ chế xác thực của tổ chức. IdP tạo assertion có chữ ký, Atlassian xác minh assertion/identity rồi cấp phiên truy cập web theo chính sách.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant B as Bitbucket Cloud
    participant A as Atlassian identity/SSO
    participant I as IdP doanh nghiệp
    U->>B: Mở bitbucket.org / private repo
    B->>A: Yêu cầu xác thực
    A->>I: Redirect SAML khi policy yêu cầu
    I->>U: Password/passkey + MFA/Conditional Access
    U->>I: Hoàn tất xác thực
    I-->>A: SAML assertion hợp lệ
    A-->>B: Phiên đăng nhập Atlassian
    B->>B: Kiểm tra app/workspace/repo permission
    B-->>U: Chỉ hiển thị những nội dung được phép
~~~

### 7.1. SAML không tự thêm vào repository

**SSO xác minh danh tính**, nhưng sau khi login Bitbucket vẫn kiểm quyền:

~~~text
SSO=SUCCESS và repository READ       → xem/clone theo chính sách
SSO=SUCCESS và repository NO ACCESS  → vẫn không xem được repo private
SSO=SUCCESS và repository WRITE      → push theo branch restrictions
SSO=SUCCESS và repo ADMIN            → quản trị repo trong quyền thực tế
~~~

Nếu một user không phải thành viên workspace hoặc không có app access đúng, SAML login hoàn tất **không chứng minh** người đó được cấp Bitbucket repository access.

### 7.2. Managed accounts và domain

SAML SSO cho managed users áp dụng trên những account thuộc **verified domains** đã gắn với IdP directory/policy tương ứng. Một contractor dùng `consultant@vendor.example` chưa được organization claim **không tự chịu cùng managed-user authentication policy** của `company.example`.

Với **external user security**, Atlassian có chính sách riêng cho những ứng dụng được hỗ trợ; **không mặc định policy SSO của external users áp đầy đủ lên Bitbucket**. Kiểm tra bảng app support hiện hành và dùng Bitbucket workspace/repository access controls cho collaborator ngoài domain.

### 7.3. Đăng nhập web khác Git/REST API

Một cookie SSO trong trình duyệt **không phải** password của Git CLI, SSH key hay REST token. User đã hoàn tất MFA trên IdP có thể vẫn gặp `fatal: Authentication failed` khi `git push` qua HTTPS nếu credential Git không hợp lệ.

Phần Git/automation được xử lý riêng ở mục 15–16.

## 8. Chuẩn bị SAML SSO theo tổ chức

### 8.1. Những điều kiện bắt buộc

Theo hướng dẫn Atlassian Guard:

1. Có **Atlassian organization admin**.
2. Có entitlement **Atlassian Guard Standard** (hoặc tương đương được Atlassian cấp).
3. Domain người dùng nội bộ đã được **verify/claim** phù hợp.
4. Đã tạo **identity provider directory** và link verified domains tới directory.
5. Có IdP SAML 2.0 cấu hình đúng **entity ID, assertion consumer URL, certificate, NameID/email mapping**.
6. HTTPS/TLS cho đường liên lạc; đồng hồ hệ thống IdP được đồng bộ **NTP**.
7. Có **nhóm thí điểm** và phương án quản trị khẩn cấp trước khi bật enforce toàn bộ.

**Không tự điền SAML Entity ID, Sign-in URL, x509 certificate hoặc NameID từ ví dụ Internet**. Các giá trị phải lấy từ **cấu hình thật của Atlassian organization/IdP**.

### 8.2. Trình tự triển khai an toàn

~~~mermaid
flowchart TD
    A["Chọn owner, change approval và kiểm kê tài khoản"] --> B["Verify domain + claim managed accounts"]
    B --> C["Tạo IdP directory, link verified domains"]
    C --> D["Cấu hình SAML metadata/certificate hai phía"]
    D --> E["Tạo authentication policy thí điểm"]
    E --> F["Thêm 1-5 test users và thử nhiều kịch bản"]
    F --> G{"Login/MFA/recovery/pass?"}
    G -->|"Không"| H["Sửa cấu hình, không mở rộng policy"]
    H --> F
    G -->|"Có"| I["Enforce SSO cho cohort thí điểm"]
    I --> J["Giám sát lỗi, kiểm quyền Bitbucket/Jira"]
    J --> K["Rollout dần, giữ break-glass và rollback plan"]
~~~

Không thay đổi toàn bộ users sang policy SSO chỉ vì một admin thử đăng nhập thành công. Test cần bao gồm cả **users mới/chưa provisioned, IdP down, expired session, email change, contractors và Git/API automations**.

## 9. Cấu hình SAML SSO và authentication policy

### 9.1. Nơi cấu hình trong Atlassian Administration

Đường dẫn giao diện theo tài liệu:

~~~text
https://admin.atlassian.com
  → chọn organization
  → Security
  → User security
  → Authentication policies
  → chọn policy / Add policy
  → Edit
  → Use SAML single sign-on
  → cấu hình IdP nếu được chuyển tới màn hình IdP
  → Enforce single sign-on
~~~

Với những organization có nhiều directories/policies, menu có thể xuất hiện bên trong **Identity providers → Directory → Authentication policies**. Dùng tên menu hiện hành trong tenant thay vì coi mọi screenshot của tài liệu cũ là chính xác tuyệt đối.

### 9.2. Mẫu kế hoạch policy (không phải YAML API)

~~~yaml
# KHÔNG phải cấu hình có thể import vào Atlassian.
# Đây là bản thiết kế policy để thảo luận.
organization: commerce-example
verified_domain: company.example
identity_provider: "Corporate SAML IdP"
pilot_policy:
  members: ["sso-pilot-01", "sso-pilot-02"]
  enforce_saml_sso: true
  mfa_owner: "Identity Provider"
  monitor_login_failures: true
standard_employee_policy:
  members: "managed employees after approved rollout"
  enforce_saml_sso: true
break_glass_policy:
  members: "strictly controlled emergency administrators"
  enforce_saml_sso: false
  require_strong_independent_mfa: true
~~~

**Đừng copy cấu trúc này vào `bitbucket-pipelines.yml`**: đây chỉ là **tài liệu kiến trúc**. Atlassian authentication policy được cấu hình tại Administration hoặc API được hỗ trợ, không phải biến YAML của repository.

### 9.3. Phải bật enforce sau khi cấu hình IdP

Lưu metadata SAML/IdP **chưa có nghĩa mọi managed user đã bắt buộc dùng SSO**. Theo Atlassian, bạn phải **enforce single sign-on trong authentication policy** có đúng members. Nếu bỏ bước này, user có thể tiếp tục phương thức đăng nhập khác theo settings hiện tại.

### 9.4. MFA khi SAML SSO enforced

Khi organization **enforce SAML SSO**, việc thiết lập MFA/2-step verification cho quá trình xác thực cần được quản lý **ở IdP**. Không giả định bắt buộc 2SV trong Atlassian authentication policy vẫn là nơi điều khiển MFA cho SAML login.

Ví dụ doanh nghiệp:

~~~text
IdP:
  yêu cầu MFA chống phishing khi có thể
  điều kiện device compliance/network theo risk
  thiết lập backup/recovery và group policy

Atlassian organization:
  managed user thuộc SAML-enforced authentication policy

Bitbucket:
  app/workspace/repository permissions và branch restrictions
~~~

### 9.5. Tránh lockout

Atlassian khuyến nghị test SSO trước khi bật rộng và có đường cứu hộ cho admin. Nếu bắt buộc SSO đối với người **chưa được provisioned trong IdP**, họ **có thể không đăng nhập được**. Với organization-admin accounts, có thể duy trì policy riêng dành cho tài khoản khẩn cấp theo chính sách và đánh giá rủi ro.

**Không dùng break-glass như tài khoản chung ai cũng biết mật khẩu.** Cần quyền tối thiểu, MFA độc lập, chủ sở hữu xác định, quản lý credential bằng vault, audit sử dụng và diễn tập định kỳ.

## 10. Authentication policies: quản lý theo cohort

Atlassian organization có **default authentication policy** cho managed accounts. Khi claim/provision user mới, user thường được đặt vào default policy. Với **Guard Standard**, có thể tạo nhiều policies để thử áp bảo mật khác nhau trước rollout.

### 10.1. Các settings thường có

| Setting | Mục đích | Lưu ý khi có SSO |
| --- | --- | --- |
| SAML SSO enforcement | Bắt buộc login qua IdP | Cần Guard Standard và membership đúng |
| Two-step verification | Yêu cầu lớp xác thực bổ sung | Khi enforced SAML, MFA cấu hình ở IdP |
| Password requirements | Sức mạnh/độ tuổi mật khẩu Atlassian | Có thể không còn là nơi điều khiển với SAML |
| Session expiration / idle duration | Giới hạn phiên đăng nhập | Phụ thuộc entitlement và loại session |
| Third-party login controls | Kiểm phương thức ngoài IdP | Xem đúng behavior của tenant |
| User API token settings | Cho phép/chặn token của managed users | **Có ngoại lệ quan trọng với Bitbucket tokens**, xem mục 15 |
| Passkey settings | Cho phép/quản trị passkey managed users | Kiểm mức hỗ trợ hiện hành |

### 10.2. Một kế hoạch rollout theo nhóm

| Cohort | Ví dụ | Cách làm |
| --- | --- | --- |
| **Pilot IT** | 2–5 nhân viên IT | Enforce SAML và kiểm phục hồi |
| **Developers** | Nhóm Checkout | SSO + MFA tại IdP, kiểm Git/CI |
| **Admins** | Org/workspace admins | SSO theo policy và đường break-glass hợp lệ |
| **External collaborators** | Nhà thầu/email vendor | Xác định policy áp được theo app, kiểm repo access riêng |
| **Service/automation** | Bot CI/CD | Không áp mô hình interactive user MFA một cách máy móc |

### 10.3. Default policy không được dùng vô tình

Nếu **default policy** có SSO enforced, account mới được claim hoặc provision có thể tự nhận policy này. Khi user chưa tồn tại trong IdP hoặc email mapping sai, họ có nguy cơ **không đăng nhập được**.

Vì vậy:

1. Kiểm tra default policy membership.
2. Xác định account types sẽ tự được thêm.
3. Tạo policy thí điểm trước.
4. Có kiểm tra Identity Directory/SCIM sync và recovery.
5. Giám sát số lần login failure, support tickets và break-glass attempts.

## 11. SCIM provisioning khác SSO thế nào?

**SCIM 2.0** là giao thức provisioning từ IdP tới Atlassian organization, giúp đồng bộ create/update/deactivate accounts.

| Tình huống | SAML SSO | SCIM |
| --- | --- | --- |
| Người dùng nhập mật khẩu/passkey vào IdP | **Có**, xác thực | Không |
| IdP gửi assertion để Atlassian cấp phiên | **Có** | Không |
| Tạo/đồng bộ Atlassian account | Có thể qua JIT nếu cấu hình hỗ trợ | **Có**, theo provisioning |
| Đồng bộ thuộc tính user | Không phải chức năng chính | **Có** |
| Deactivate managed account khi nghỉ việc | Không tự là quy trình provisioning | **Có** nếu được cấu hình |
| Cấp Write cho `payment-core` | **Không** | **Không tự** |
| Tự cập nhật Bitbucket repo groups | **Không** | **Chưa hỗ trợ group sync Bitbucket theo tài liệu hiện hành** |

### 11.1. Quy trình vòng đời

~~~mermaid
flowchart TD
    A["HR: employee joins"] --> B["IdP tạo user, thuộc tính và group"]
    B --> C["SCIM đồng bộ Atlassian managed account"]
    C --> D["Authentication policy: SSO/MFA"]
    D --> E["Org/app/workspace access riêng"]
    E --> F["Bitbucket repository/group/branch roles riêng"]
    F --> G["User login + Git/PR/CI"]
    H["HR: move/leave"] --> I["IdP thay đổi/deactivate"]
    I --> J["SCIM cập nhật managed account"]
    J --> K["Rà Bitbucket groups, SSH keys, API tokens, bots"]
    K --> L["Audit offboarding hoàn tất"]
~~~

### 11.2. Giới hạn quan trọng của group sync

Atlassian tài liệu hóa:

- SCIM provisioning **có thể tạo/cập nhật/deactivate Atlassian accounts**, bao gồm accounts sử dụng Bitbucket Cloud.
- **Đồng bộ các nhóm từ IdP tới nhóm Bitbucket** chưa có hỗ trợ tự động tương đương một số Jira/Confluence use cases.
- Các **Bitbucket workspace groups/repository permissions** cần được quản lý qua UI/API hoặc quy trình riêng theo mô hình workspace.

Do đó một IdP group như `bitbucket-developers` **không đồng nghĩa** được Atlassian SCIM ánh xạ thành repository Write cho mọi dự án. Nhóm cần một **bảng mapping và quy trình cấp/thu hồi quyền** có người chịu trách nhiệm, rồi kiểm tra hiệu lực trên repo.

### 11.3. JIT (Just-In-Time) khác SCIM

SAML **Just-In-Time provisioning** có thể tạo/cập nhật account khi người dùng login lần đầu nếu tính năng được cấu hình. SCIM có thể chuẩn bị account từ trước và cập nhật khi IdP thay đổi.

**Không bật JIT và SCIM song song mà không hiểu precedence/mapping**; có thể gây tài khoản trùng/thuộc tính không nhất quán. Kiểm tra tài liệu IdP cụ thể, claim domain và test user lifecycle trước khi áp rộng.

## 12. Quản lý app access, groups và repository permissions

### 12.1. User tồn tại không đồng nghĩa có quyền app

Quy trình thường cần **ít nhất hai quyết định**:

1. User có quyền **sử dụng Bitbucket workspace/app**?
2. User có quyền gì ở **project/repository cụ thể**?

Trong workspace quản lý tập trung từ Atlassian Administration, app/user access được thực hiện qua các menu Administration được hỗ trợ. Trong workspace cũ, group membership có thể vẫn quản lý qua **Bitbucket Workspace settings → User groups** và UI repository.

### 12.2. Ma trận least-privilege ví dụ

| Vai trò | Checkout repo | Payment-core repo | Workspace admin | Production deploy |
| --- | --- | --- | --- | --- |
| Developer Checkout | Write, PR review | No Access | Không | Không |
| Reviewer Platform | Read/Review | Read/Review | Không | Không |
| Release Engineer | Read/Write theo nhu cầu | Read theo nhu cầu | Không mặc nhiên | Chỉ theo deployment policy |
| Security Auditor | Read và audit (nếu cần) | Read và audit (nếu cần) | Không mặc nhiên | Không |
| Workspace Admin | Quản trị workspace theo nhiệm vụ | Không suy luận tự động mọi hành động | Có | Không mặc nhiên |
| CI Bot | Token scopes tối thiểu | Không nếu không cần | Không | Chỉ deploy token/env được phê duyệt |

Đây là **bảng policy tham khảo của tổ chức**, không phải bộ vai trò mà Bitbucket tự tạo sẵn. Với **Admin** của workspace, quyền và hành vi thực tế phụ thuộc nền tảng/mô hình tổ chức; không cấp admin để giải quyết lỗi một PR thiếu Read.

### 12.3. Branch restrictions và review vẫn cần thiết

Ngay cả developer đã đăng nhập SSO + MFA và có Write:

- Branch `main` vẫn nên có **branch restrictions** chống direct push theo policy.
- PR cần code review, approvals, tests, merge checks phù hợp.
- Không nên cho người viết code tự thay rule để tự merge.
- Production deployment có owner/approval riêng, không vì là SSO user mà được deploy.

**SSO xác nhận người dùng, không xác nhận chất lượng commit**. Đây là hai mục tiêu bảo mật khác nhau.

## 13. Cộng tác với người ngoài domain và đối tác

Một workspace có thể mời contractor dùng email khác domain nội bộ. Tài khoản này **không nhất thiết do organization sở hữu/quản lý**.

### 13.1. Điều phải kiểm tra

1. User được mời vào workspace nào và repo nào?
2. Account có bị claim bởi organization khác hay không?
3. Guard **external user policy** có áp cho sản phẩm/scope này không?
4. Workspace có dùng Premium 2SV/IP allowlisting không?
5. Có policy giới hạn branch, forks, pull request access, artifact và pipeline secrets?
6. Khi hợp đồng kết thúc, có quy trình **thu hồi quyền và audit** không?

**Không khẳng định external-user SSO policy tự bảo vệ toàn bộ Bitbucket Cloud**: tài liệu external user security có bảng ứng dụng được hỗ trợ và những giới hạn riêng, cần đối chiếu trước khi triển khai. Với Bitbucket, cách chắc chắn hơn là **quản lý workspace/repository roles, Premium access controls và token access** dựa trên khả năng thật.

### 13.2. Nguyên tắc dành cho partner

~~~text
External contributor:
  repo access      : chỉ repository cần cộng tác
  permission       : Read hoặc Write khi được phê duyệt
  branch policy    : PR + review, không direct push vào main
  CI secrets       : không cấp production secrets vào untrusted PR
  token / SSH      : cá nhân, audit và thu hồi khi hết hợp đồng
  expiration       : review quyền theo ngày kết thúc hợp đồng
~~~

Nếu cần chia sẻ code nhưng không muốn lộ toàn bộ repository, cân nhắc cấu trúc project/repo và package được phép, không chỉ hy vọng SSO che file riêng lẻ.

## 14. Bitbucket Premium access controls: 2SV và IP allowlisting

Theo Bitbucket Cloud, **Premium Access controls** là lớp bổ sung cho workspace/private content:

| Kiểm soát | Mục tiêu | Cần nhớ |
| --- | --- | --- |
| **Require two-step verification** | Yêu cầu người dùng bật 2SV để truy cập private content | Không thay thế SAML policy hoặc IdP MFA |
| **IP allowlisting** | Chỉ cho truy cập private content từ IP/CIDR được phép | Git clone/push/pull cũng bị ảnh hưởng |
| **Repository permissions** | Giới hạn repo users được xem/ghi | 2SV + IP đúng **không cấp Read/Write** |
| **Branch restrictions** | Bảo vệ ref/merge workflow | Không thay thế network/IP policy |

**Giới hạn phạm vi quan trọng:** Access controls dành cho **private repositories/snippets và Git/source data**. Theo Atlassian, một số **metadata như PR title, comment, repository name không nhất thiết chịu cùng giới hạn**; không sử dụng IP allowlist để khẳng định mọi thông tin Bitbucket đều được che.

### 14.1. Bật 2SV/IP ở workspace

Đường dẫn tổng quát theo UI:

~~~text
Bitbucket Cloud
  → chọn workspace
  → Workspace settings
  → Access controls
  → Require two-step verification / IP allowlisting
~~~

**Chỉ workspace admin được ủy quyền** thực hiện. Trước khi bật IP allowlist:

- Kiểm IP egress của developer VPN, CI runners, office proxy, deployment systems.
- Xác định IPv4/IPv6/CIDR, thay đổi NAT và remote employees.
- Thử clone/push/REST API từ những khu vực hợp lệ.
- Có phương án hỗ trợ nếu nhiều developer tự khóa truy cập.

### 14.2. Không nhầm 2SV Bitbucket với SSO MFA

| Câu hỏi | Trả lời |
| --- | --- |
| IdP bắt buộc MFA có nghĩa Bitbucket Premium 2SV setting đã tự bật? | **Không nhất thiết**; là hai lớp/config riêng |
| Premium 2SV có tự tạo IdP/SAML integration? | **Không** |
| SSO đã bật thì Git SSH key có tự được thu hồi khi IdP account đổi? | Không tự suy luận; phải kiểm tra account/SSH/key lifecycle |
| IP allowlist có thể chặn CI self-hosted ở vùng IP khác? | **Có** với private content/Git operations |
| Public repo có được IP allowlist bảo vệ giống private repo? | **Không theo mô hình này** |

## 15. Git qua SSH/HTTPS, API tokens và SSO

### 15.1. Browser SSO không phải Git authentication

Trong trình duyệt:

~~~text
Bitbucket Cloud → Atlassian login → corporate IdP → MFA → browser session
~~~

Trong terminal Git có những cách khác:

~~~text
git@bitbucket.org:commerce/checkout-api.git
  → SSH private key tương ứng public key đã được đăng ký

https://bitbucket.org/commerce/checkout-api.git
  → Git HTTPS credentials, hiện sử dụng API token theo phương thức được hỗ trợ

REST API:
  → OAuth 2.0 / scoped API token / repository/project/workspace access token
     tùy endpoint và phạm vi quyền
~~~

Đừng dùng **mật khẩu IdP/SAML** làm Git HTTPS password. SSO browser session cũng không cho phép một script `curl` tự ý truy cập API.

### 15.2. Chính sách Bitbucket API tokens hiện hành

Theo tài liệu Bitbucket:

- **API tokens** thay thế lâu dài **app passwords** và có scopes.
- Từ **09/09/2025** không thể tạo app password mới; app passwords cũ bị **vô hiệu hóa vào 09/06/2026**.
- Token có thể được giới hạn mục đích/scopes/workspace theo loại.
- API token **không dùng đăng nhập giao diện Bitbucket**, cũng không yêu cầu thực hiện MFA mỗi khi gọi API.
- API tokens thuộc người dùng và phải được quản lý/cấp hạn/thu hồi riêng.

**Cảnh báo quan trọng theo tài liệu Bitbucket Cloud API tokens:** Cài đặt organization quản lý việc tạo/sử dụng user API tokens trong Atlassian Administration **không áp đầy đủ cho API tokens dùng riêng với Bitbucket**. Do đó không tuyên bố “đã chặn API tokens tại Guard policy, Bitbucket Git/API không thể dùng token”. Cần **kiểm tra loại token thực, scope và cơ chế hạn chế/revoke của chính Bitbucket**.

### 15.3. So sánh credentials

| Credential | Dùng cho | Phụ thuộc SSO browser? | Cần quản lý riêng? |
| --- | --- | --- | --- |
| SAML session | Đăng nhập Atlassian/Bitbucket web | **Có**, theo policy | Session, IdP, MFA |
| User SSH key | Git SSH clone/fetch/push | **Không phải SAML assertion** | Key ownership, passphrase, revoke |
| Atlassian/Bitbucket user API token | HTTPS Git/API theo scopes | **Không đăng nhập lại SSO mỗi API call** | Scopes, expiry, revoke |
| Repository access token | API/Git trong phạm vi repo được hỗ trợ | Machine credential | Quyền/rotation riêng |
| Project/workspace token | API/Git theo phạm vi và endpoint | Machine credential | Giới hạn quyền, owner riêng |
| OAuth 2.0 integration | App được cấp quyền theo grant/scopes | Theo flow OAuth | Grants, client secrets, refresh tokens |
| Pipelines native token | Automation trong step theo quyền runtime | Không phải session của nhân viên | Scope, secrets, logs |
| Runner registration token | Agent kết nối scheduler | Không phải SSO | Bảo vệ command/config host |

### 15.4. Không lưu token trong Git remote URL

Ví dụ cấu hình remote không chứa password:

~~~bash
# Đọc URL hiện hành; chỉ chia sẻ output sau khi chắc chắn đã che token.
git remote -v

# Dạng SSH URL chuẩn:
git remote set-url origin git@bitbucket.org:commerce/checkout-api.git

# Hoặc HTTPS URL KHÔNG kèm token:
git remote set-url origin https://bitbucket.org/commerce/checkout-api.git
~~~

`git remote set-url` **thay đổi local Git configuration**. Chỉ chạy trên repository cá nhân được phép và sau khi lựa chọn credential manager/SSH hợp lệ. Không dán `https://user:token@bitbucket.org/...` vào scripts, vì token có thể lộ qua logs, history hoặc error output.

### 15.5. Các ngoại lệ khi offboarding

Thu hồi quyền của một user có thể ảnh hưởng hoạt động tokens gắn tài khoản đó, nhưng không được **mặc định** mọi access token, SSH key, service account, OAuth app, deployment key và runner credential đã tự biến mất. Cần **kiểm kê theo loại và scope**, thu hồi hoặc rotate những credentials liên quan.

## 16. Tài khoản dịch vụ, Pipelines, webhook, runner và Git automation

### 16.1. Người dùng khác automation

Một nhân viên đăng nhập SSO có thể đi nghỉ việc. Nếu production deployment dựa vào **API token cá nhân của người đó**, pipeline có thể hỏng khi tài khoản bị disable/secret hết hạn; tệ hơn, token có quyền quá rộng và không có owner rõ.

Thiết kế tốt hơn:

1. Gắn automation với **service/integration identity hoặc scoped access token** mà nền tảng hỗ trợ.
2. Tạo **owner/team** và record mục đích, scope, expiry, rotation.
3. Tách CI **read** khỏi release **write/deploy** credentials.
4. Dùng secrets manager/deployment variables, không hardcode YAML.
5. Khi cần cloud provider, cân nhắc **OIDC/short-lived credentials** thay vì key lâu hạn.
6. Audit mọi mutation (push, PR merge, package publish, deployment, webhook action).

### 16.2. Các ví dụ phạm vi token

| Job | Quyền hợp lý | Tránh |
| --- | --- | --- |
| Clone và kiểm thử | Repo read / Git fetch | Workspace admin token |
| PR report/Code Insights | Quyền đọc PR + ghi report cần thiết | Repo delete/policy admin |
| Bot comment PR | Scope cần cho comment | Quyền merge nếu không dùng |
| Auto merge có kiểm soát | PR write + branch policy | Tắt merge checks để merge |
| Publish Packages | Ghi package trên repo tương ứng | User token có quyền mọi repo |
| Deploy Staging | Deployment/env access tới Staging | Production secret trong PR job |
| Webhook receiver | Secret xác minh chữ ký, scoped API token nếu cần | Cho webhook tự nắm admin token |
| Self-hosted runner | Runner registration secret riêng | Sử dụng runner token như REST API password |

### 16.3. Cấu trúc luồng CI an toàn

~~~mermaid
flowchart TD
    PR["PR từ developer (SSO user)"] --> TEST["CI checks: token read-only, no prod secrets"]
    TEST --> REVIEW["Review + branch/merge policy"]
    REVIEW --> MAIN["Merge vào protected main"]
    MAIN --> REL["Release pipeline: scoped publish/deploy identity"]
    REL --> APPROVAL["Manual gate / deployment permissions"]
    APPROVAL --> PROD["Production: short-lived/least-privilege credentials"]
    PROD --> AUDIT["Audit: commit, actor, artifact digest, deployment"]
~~~

SSO bảo đảm nguồn identity của người dùng, nhưng **CI script vẫn có thể chứa mã không đáng tin** nếu PR không được review. Không inject production secrets vào pipeline của contributors chưa tin cậy.

## 17. Onboarding: user mới gia nhập nhóm phát triển

**Bối cảnh:** công ty có organization `commerce-example`, Bitbucket workspace `commerce`, người mới `lan@company.example` tham gia nhóm Checkout.

### Quy trình chuẩn

1. HR/IT xác minh người dùng được tuyển dụng và thuộc phòng ban.
2. IdP tạo identity, group và yêu cầu MFA theo chính sách.
3. Domain `company.example` đã được verify và account được claim/provision thành managed.
4. SCIM cập nhật Atlassian account theo provisioning contract, nếu bật.
5. Authentication policy áp SAML SSO; user đăng nhập browser thành công.
6. Admin cấp **Bitbucket app/workspace access** theo mô hình quản trị thực tế.
7. Repo owner cấp **Read/Write cho đúng repository**; không tự cấp workspace admin.
8. User tạo SSH key riêng hoặc API token scope hẹp để Git CLI hoạt động.
9. User thử `git clone`, tạo branch và PR vào protected branch.
10. Reviewer/CI kiểm tra code; PR vẫn chịu merge checks/branch restrictions.

### Acceptance criteria

~~~text
Managed account: ACTIVE
SSO login: PASS
IdP MFA: PASS
Workspace access: authorized
Repo checkout-api: WRITE (nếu nhiệm vụ cần)
Repo payment-core: NO ACCESS
Direct push to main: DENIED by branch policy
Feature branch + PR: ALLOWED
Git auth: working with individual SSH key/token
Production deploy: NOT granted by default
~~~

Mẫu này chỉ để **kiểm thử hành vi**, không phải script hay record mặc định mà Bitbucket tự tạo.

## 18. Offboarding: đổi nhóm, rời công ty hoặc mất thiết bị

### 18.1. Vì sao disable ở IdP chưa phải toàn bộ?

Khi một nhân viên nghỉ việc, IdP/SCIM có thể vô hiệu hóa Atlassian managed account. Tuy nhiên, tổ chức còn phải kiểm kê:

- Những **workspace/repository/group roles** cũ.
- **SSH keys** do người đó từng sử dụng.
- **User API tokens**, kể cả Bitbucket-specific tokens không chịu mọi Guard policy.
- **Repository/project/workspace access tokens** mà người đó tạo hoặc làm owner.
- **OAuth integrations, service identities** và CI/deployment secrets.
- **Runner hosts**, registry credentials, webhook secret và cloud IAM grants.
- Pending invites/approval requests, PR ownership, automation schedules.

Không mặc định disable account sẽ revoke tất cả **machine credentials độc lập** hoặc xóa Git commits. Git lịch sử cần được bảo toàn để audit.

### 18.2. Runbook offboarding

~~~text
T0: HR/IT nhận thông tin kết thúc quyền
T1: IdP disable/SCIM deactivate managed account
T2: Atlassian org admin xác minh account state và sessions
T3: Bitbucket workspace/repo owner thu hồi memberships, nhóm và quyền
T4: Rà SSH keys, API/access tokens, OAuth app grants, bot owners
T5: Rotate/revoke secrets liên quan Pipeline, webhook, runner, registry
T6: Chuyển quyền sở hữu repo/projects/CI jobs, không làm gián đoạn release
T7: Rà log đăng nhập và mutation bất thường
T8: Ghi ticket offboarding CLOSED với evidence và reviewer
~~~

### 18.3. Những trường hợp cần xử lý riêng

| Tình huống | Nguy cơ | Hành động |
| --- | --- | --- |
| Nhân viên có repo Admin | Có thể thay branch restrictions/tokens | Thu hồi admin và rà audit |
| Người đó giữ API token CI | Pipeline fail sau disable hoặc token còn hoạt động | Chuyển sang service identity, rotate |
| Có SSH key trên thiết bị bị mất | Git access nếu key bị lộ | Revoke SSH key, kiểm sessions/keys |
| Contractor ngoài managed domain | SCIM không kiểm soát account | Thu hồi workspace/repo access và tokens |
| Workspace admin duy nhất nghỉ | Mất quyền điều hành và incident response | Chuyển owner, bảo đảm admin dự phòng |
| Nhân viên vẫn có Jira access | Lẫn Bitbucket/Atlassian app access | Rà app access độc lập |
| User đang giữ approval quan trọng | Thay đổi reviewer/ownership | Rà PR/merge approvals theo policy |

**Offboarding xong** phải có **bằng chứng quyền không còn**, không chỉ một email “IdP đã disable”.

## 19. Tài khoản khẩn cấp (break-glass) và khôi phục SSO

### 19.1. Vì sao cần?

Nếu IdP outage, SAML signing certificate hết hạn hoặc metadata bị cấu hình sai, **mọi managed admin trong SSO-enforced policy có thể không vào được** Atlassian Administration để sửa.

Atlassian khuyến nghị có **authentication policy tách biệt** cho admin/test users theo kịch bản phù hợp. Một số tổ chức dùng **tài khoản admin ngoài verified domain**, được bảo vệ MFA độc lập, làm kênh khôi phục (cần tuân chính sách và kiểm tra hỗ trợ thực tế).

### 19.2. Thiết kế an toàn

- Chỉ một số ít tài khoản được phê duyệt, không dùng chung hàng ngày.
- MFA chống phishing hoặc security key, backup/recovery codes lưu trong vault.
- Admin privileges đủ để xử lý IdP/SAML incident, không thêm quyền Git write vô ích.
- Mọi lần sử dụng được báo SOC/owner và audit.
- Thử **đăng nhập tài khoản dự phòng định kỳ**, không chờ tới incident mới phát hiện không dùng được.
- Review quyền/policy sau mỗi thay đổi domain, organization, Guard và IdP.
- Khi phục hồi, áp lại SSO policy/certificate sau khi test thí điểm.

**Không bảo người dùng bỏ MFA, tắt firewall hoặc xóa toàn bộ chính sách để chữa lockout**. Recovery cần là thay đổi đã phê duyệt, có scope hẹp và rollback.

### 19.3. Tình huống diễn tập

~~~text
Nguyên nhân: SAML signing certificate hết hạn
Ảnh hưởng: managed employees không login Bitbucket web
Phát hiện: login failure tăng, IdP sign-ins có lỗi cert/NameID
Hành động:
  1. Xác nhận phạm vi ảnh hưởng.
  2. Dùng emergency admin hợp lệ và IdP admin.
  3. Cập nhật đúng metadata/certificate SAML tại hai phía.
  4. Kiểm thử 1-2 managed users tại pilot policy.
  5. Rollout lại SSO, xác minh Jira/Bitbucket login.
  6. Rà Git/API/Pipelines hoạt động riêng.
  7. Ghi incident/audit và cải thiện cảnh báo certificate expiry.
~~~

## 20. Audit và giám sát các thay đổi danh tính

### 20.1. Xem ở đâu?

| Nguồn | Dữ liệu có ích | Giới hạn |
| --- | --- | --- |
| IdP sign-in/security logs | Login, MFA failure, Conditional Access, SAML | Không phải Git change history |
| Atlassian Administration audit logs | Domain, policy, managed account, app/security changes | Phạm vi/retention phụ thuộc gói, chưa bao hết mọi Git event |
| Bitbucket workspace audit log | Workspace/project/repo config, user membership và events được hỗ trợ | Không phải đầy đủ line-by-line commit history |
| Bitbucket Git logs/PR activity | Ai commit/push, review, merge và branch activity | Commit author có thể không là authenticated actor duy nhất |
| Pipelines logs | Runner/job, build/release steps và errors | Có thể chứa secret nếu cấu hình sai |
| API token/activity insights | Token owner, thời điểm dùng, expiry | Kiểm coverage Bitbucket-specific token riêng |
| Registry/deployment audit | Publish, deploy, artifact digest, actor | Không chứng minh mọi user/IdP state |

Atlassian công bố audit logs trong **Atlassian Administration** có **mức retention theo plan và thay đổi theo thời gian**; tài liệu hiện nêu mốc thay đổi từ **01/10/2026**. Không copy các con số 30/180/365 ngày từ trang tài liệu cũ vào SLA mà chưa kiểm **loại log, plan, tenant và export policy**.

### 20.2. Sự kiện nên cảnh báo

1. Thêm/xóa **organization admin** hoặc workspace admin ngoài change window.
2. Domain verify/claim hoặc chuyển SSO policy bất thường.
3. SAML metadata/certificate/IdP config thay đổi.
4. User nghỉ việc vẫn có repo access/token activity.
5. Tăng Git HTTPS/API 401/403 sau rollout SSO.
6. Nhiều users bị đặt nhầm policy không có SSO/MFA.
7. SSH key/tokens được thêm vào tài khoản privileged.
8. Bật/tắt IP allowlist, branch restrictions, merge checks bất thường.
9. Bot/runner/deploy token được dùng ngoài giờ hoặc vượt scope.
10. Số lượng external collaborators tăng không có expiry/owner.

### 20.3. Audit có thể không đầy đủ

Atlassian lưu ý các event Bitbucket audit được triển khai theo giai đoạn; không phải mọi loại commit/PR/repository mutation đều có trong log tổ chức. Với điều tra bảo mật, kết hợp **Bitbucket UI/REST API**, Git refs/commit history, IdP logs và CI logs; không tuyên bố Guard audit log chứa mọi thay đổi mã nguồn.

## 21. Bitbucket Data Center: SSO và danh tính không giống Cloud

**Bitbucket Data Center** là hệ thống do tổ chức tự host. Theo tài liệu Atlassian Data Center:

- SSO trong sản phẩm hỗ trợ **SAML 2.0** từ phiên bản có tính năng tương ứng, ví dụ Bitbucket Data Center **7.12+**.
- Có thể dùng IdP bên ngoài và/hoặc **Crowd/LDAP directory** tùy cấu hình instance.
- SSO **chỉ xử lý authentication**; quyền repository/project, nhóm và access phải cấu hình trong **user directory hoặc Bitbucket Data Center**.
- Product admin cần kiểm **bản Data Center, reverse proxy, TLS, login fallback, user directory** và plugin/SSO mode đang áp dụng.

| Chủ đề | Bitbucket Cloud | Bitbucket Data Center |
| --- | --- | --- |
| Quản lý account | Atlassian accounts, organization/Guard | Directory nội bộ/LDAP/Crowd tùy instance |
| SSO | Guard SAML/Google Workspace theo hỗ trợ Cloud | SAML/Crowd theo tính năng phiên bản Data Center |
| Provisioning | SCIM vào Atlassian organization | Tùy directory/config của instance |
| Quyền repo | Cloud workspace/project/repo | Data Center projects/repos và groups |
| Policy admin | `admin.atlassian.com` với Cloud workspace theo mô hình tương ứng | Data Center admin console |
| Git/API authentication | SSH/HTTPS API tokens/access tokens theo Cloud | HTTP tokens/PAT/SSH theo bản DC |
| Audit | Cloud workspace/org audit | Data Center audit log và hệ thống giám sát nội bộ |

**Không áp quy trình verify Cloud domain/Guard Standard cho một Data Center instance như thể chúng là cùng sản phẩm**, và không dùng Bitbucket Cloud API tokens ở một server Data Center mà chưa xác nhận hỗ trợ.

## 22. Các hiểu lầm thường gặp

| Nhận định sai | Vì sao sai? | Cách hiểu đúng |
| --- | --- | --- |
| “Đã có SSO là người dùng được vào mọi repo.” | SSO là authentication. | App/workspace/repo roles riêng |
| “Có SCIM là nhóm Bitbucket tự sync từ IdP.” | Group sync Bitbucket còn giới hạn. | Quản lý nhóm/quyền Bitbucket riêng |
| “Verify domain là toàn bộ account đã claim.” | Verify và claim khác nhau. | Rà eligible accounts và claim |
| “Link workspace vào org sẽ tự đổi permissions.” | Atlassian nêu không đổi hiện trạng. | Cần migration/permission review |
| “Link sai organization có thể unlink ngay.” | Không hỗ trợ dễ dàng theo KB hiện hành. | Thực hiện change approval trước |
| “Bitbucket Premium là Guard Standard.” | Hai sản phẩm/gói khác nhau. | Lập capability matrix |
| “Guard API-token block vô hiệu hóa mọi Bitbucket API token.” | Bitbucket-specific tokens có ngoại lệ. | Kiểm soát/revoke tại lớp Bitbucket |
| “SSO password dùng cho `git push`.” | Git CLI dùng SSH/HTTPS credentials riêng. | SSH key hoặc API token hợp lệ |
| “2SV Bitbucket Premium đồng nghĩa IdP MFA.” | Không phải cùng setting. | Kiểm cả hai theo policy |
| “IP allowlist bảo vệ mọi metadata Bitbucket.” | Chủ yếu private content/source. | Xem giới hạn cụ thể |
| “Nhân viên bị SCIM deactivated thì CI token mọi nơi hết quyền.” | Machine credentials có lifecycle riêng. | Rà và thu hồi tokens/keys |
| “Account có quyền Read nên được merge.” | Merge cần quyền và checks phù hợp. | Branch restrictions/PR policy |
| “External users đều chịu managed-user policy.” | Không sở hữu domain/account. | Xem external policies theo app và repo roles |
| “Đã có audit log sẽ thấy mọi Git change.” | Audit events có giới hạn. | Kết hợp Git/PR/IdP/CI |
| “Runner labels là lớp bảo mật.” | Labels định tuyến job. | Host/network/secrets/permissions |
| “Mở admin để sửa lỗi SSO là nhanh nhất.” | Tăng privilege không cần thiết. | Thử policy và recovery theo runbook |

## 23. Ma trận kiểm thử trước khi rollout SSO

| Kịch bản | Input/đối tượng | Kết quả mong muốn |
| --- | --- | --- |
| Managed user đúng IdP | `dev@company.example` | SSO và MFA thành công |
| Managed user chưa provisioned IdP | User được claim nhưng IdP thiếu | Login bị chặn có chủ đích; không rollout hàng loạt |
| Sai SAML NameID/email | IdP gửi email sai mapping | Dừng pilot, sửa mapping, không ép account khác |
| SAML certificate hết hạn | IdP assertion không verify | Alert và recovery theo runbook |
| User có SSO nhưng no repo access | User chưa được cấp Read | Không truy cập private repo |
| User SSO + Read trên repo | Role Read | Clone/fetch hợp lệ; push bị chặn |
| User SSO + Write, main protected | Có branch restrictions | Feature branch push được, main push bị chặn |
| User không bật 2SV, workspace Premium require 2SV | Account chưa đạt | Private content bị hạn chế theo policy |
| Developer từ IP chưa allowlist | Ngoài VPN/corporate egress | Private Git clone bị chặn |
| Runner từ IP riêng | Egress không nằm allowlist | Job clone có thể fail; cần IP policy đúng |
| User Git HTTPS dùng SSO password | Credential sai | Auth fail; dùng API token đúng |
| App password tạo mới năm 2026 | Legacy method | Không tạo được, dùng scoped API tokens |
| SCIM disable managed user | User offboard | Account deactivated; kiểm quyền/tokens bổ sung |
| IdP group mới | `bitbucket-checkout-writers` | Không giả định repo roles tự sync |
| Nhà thầu ngoài verified domain | `dev@partner.example` | Quyền theo app/repo/external policy thực tế |
| Break-glass admin | IdP outage | Có đường xử lý được phê duyệt, MFA/audit |
| Pipeline uses service token | Bot không có web SSO session | Vẫn theo token scope/permissions |
| Org link workspace cũ | Permission snapshot trước/sau | Không tự thay existing groups/roles |
| Không đủ Guard entitlement | Subscription chưa bật | Không tuyên bố enforce SAML/SCIM đã hoạt động |
| Chưa có Bitbucket Premium | Workspace Standard | Không giả định IP allowlist Premium hiện diện |
| Audit log thiếu event | Git branch push cụ thể | Tra Git/REST/PR logs bổ sung |

## 24. Tình huống thực hành: tổ chức Commerce đưa Bitbucket vào SSO

**Bối cảnh giả lập:** công ty có 120 developers, các nhóm Checkout/Payments/Platform, Jira/Confluence trên Atlassian Cloud và hai Bitbucket workspaces. HR/IT dùng Microsoft Entra ID, muốn nhân viên đăng nhập SSO, tự deactivate accounts khi nghỉ việc, đồng thời giữ **repository least privilege** và không làm hỏng Git/CI.

### Giai đoạn A — Kiểm kê

1. Xác định **Atlassian organizations** hiện hữu, verified domains và Guard entitlement.
2. Tìm hai workspace đang thuộc organization nào, có workspace cũ đủ điều kiện link hay đã tập trung user management.
3. Kiểm kê **organization admins, workspace admins, repositories, user groups, external collaborators**.
4. Kiểm tra Git/REST automation đang dùng app passwords cũ, API tokens, OAuth, SSH, runner secrets.
5. Ghi rõ protected branches, merge checks và deployment permissions.

**Sản phẩm đầu ra:** sơ đồ trust boundaries và danh sách owners, không cần thay đổi production.

### Giai đoạn B — Thiết kế policies

~~~text
IdP policy:
  employees → SAML SSO + MFA
  admins    → stricter MFA and recovery
  contractors → per vendor/role policy

Atlassian organization:
  verify company.example
  claim managed accounts
  pilot authentication policy (5 users)
  SCIM provisioning for account lifecycle

Bitbucket workspace:
  map repo roles separately
  Premium 2SV/IP allowlist only if entitlement/policy
  PR branch restrictions and merge checks

Automation:
  inventory API/SSH/access tokens
  scope/rotate/revoke by owner, not by browser SSO
~~~

### Giai đoạn C — Pilot

1. Dùng tenant/sandbox hoặc cohort đã được phê duyệt.
2. Verify/claim domain theo quy trình owner.
3. Tạo IdP directory, cấu hình SAML metadata/certificate chính thức.
4. Tạo policy SSO thí điểm với 2–5 managed users, có admin recovery độc lập.
5. Chạy bảng test ở mục 23: login, MFA, wrong email, no repo access, Git SSH/HTTPS, CI tokens.
6. Bật SCIM theo đúng IdP directory, thử create/update/deactivate một account sandbox.
7. Xác minh user vẫn cần được cấp **workspace/repo permissions riêng**, không mặc định map SCIM group.
8. Rà audit logs không chứa token hay thông tin nhạy cảm.

### Giai đoạn D — Rollout

1. Tăng cohort theo đợt, thông báo helpdesk và developers.
2. Hướng dẫn chuyển Git HTTPS app passwords cũ sang API tokens nếu còn cấu hình cũ.
3. Xác minh deploy bots và Pipelines vẫn chạy; tránh phụ thuộc token cá nhân có thể deactivated.
4. Giám sát 401/403, login failures, repo access denials và runner errors.
5. Review user roles/branch policies, không cấp rộng để “chữa lỗi login”.
6. Sau khi ổn định mới thay default policy/đưa phần còn lại vào SSO theo approval.

### Giai đoạn E — Offboarding và đánh giá

1. Giả lập một nhân viên chuyển từ Payments sang Checkout.
2. Đổi IdP group/account status, kiểm thay đổi SCIM.
3. Rà và cập nhật **Bitbucket repository permissions độc lập**, giảm quyền ở Payments.
4. Revoke/rotate tokens/SSH keys, nếu cần do user chuyển nhiệm vụ.
5. Kiểm kết quả: Checkout Write đúng, Payments No Access, mọi CI service identity vẫn hoạt động.
6. Ghi evidence không chứa secret và owner phê duyệt.

### Biên bản nghiệm thu đề xuất

~~~text
Organization          : commerce-example
Workspaces            : commerce-dev, commerce-platform
Identity provider     : Microsoft Entra ID
Verified domains      : company.example
Managed accounts      : claimed/provisioned per approved scope
SSO pilot policy      : ENABLED (approved test cohort)
IdP MFA               : VERIFIED
SCIM account lifecycle: VERIFIED
Bitbucket group sync  : NOT ASSUMED / MANAGED SEPARATELY
Repository permissions: REVIEWED
Git SSH/HTTPS         : VERIFIED WITH PROPER CREDENTIALS
Automation tokens     : INVENTORIED / OWNERS IDENTIFIED
Emergency access      : TESTED AND AUDITED
Offboarding           : VERIFIED
Production rollout    : APPROVED / NOT APPROVED
~~~

Đây là **mẫu tài liệu nội bộ**, không có API nào tự sinh tất cả các trường trên. Không nhập thông tin tài khoản thật, SAML certificate private key, recovery codes hoặc tokens vào báo cáo công khai.

## 25. Câu hỏi tự kiểm tra

1. **SSO kiểm soát gì?** Xác thực đăng nhập người dùng qua IdP, không tự cấp quyền repository.
2. **SCIM dùng làm gì?** Provision/update/deactivate accounts; không phải giao thức đăng nhập.
3. **Muốn enforce SAML SSO cho managed users cần gì?** Domain verified/claimed, IdP directory, Guard Standard và authentication policy đúng.
4. **Làm thế nào xác minh domain?** Theo quy trình domain verification Atlassian với quyền sở hữu DNS/phương thức được hỗ trợ.
5. **Verify domain có tự chuyển mọi account thành managed không?** Không; cần claim những accounts đủ điều kiện.
6. **Atlassian organization khác Bitbucket workspace ở đâu?** Organization quản trị identity/security cấp doanh nghiệp; workspace quản lý repositories và cộng tác Git.
7. **Link workspace cũ vào org có tự thay Bitbucket groups không?** Không.
8. **Link workspace có luôn undo được không?** Không theo giới hạn Atlassian hiện tại; cần phê duyệt trước.
9. **Enforce SAML trong organization thay thế thao tác gì tại IdP?** Không thay MFA/identity policies của IdP; cần phối hợp cả hai.
10. **Tại sao phải có pilot policy?** Tránh lockout hàng loạt khi IdP/mapping sai.
11. **Break-glass account là gì?** Tài khoản/quy trình quản trị khẩn cấp được bảo vệ và audit độc lập.
12. **SCIM group sync có tự thêm users vào nhóm Bitbucket hiện hành không?** Không được mặc định; Bitbucket group sync còn giới hạn.
13. **Managed account active có nghĩa có Git Write?** Không; repo role và branch restrictions riêng.
14. **Cloud Premium access controls có hai khả năng chính nào?** Require 2SV và IP allowlisting cho private content.
15. **Bitbucket Premium có tự mang Guard Standard SSO không?** Không.
16. **SAML login có cấp credential cho `git clone` qua SSH không?** Không; phải có SSH key/credential riêng.
17. **Git HTTPS còn dùng app passwords năm 2026 không?** App passwords đã bị vô hiệu hóa vào tháng 6/2026; dùng API tokens.
18. **Guard policy chặn API tokens có chắc chặn riêng Bitbucket API tokens không?** Không; có ngoại lệ được Atlassian nêu.
19. **External contractor có chịu managed-user policy không?** Không tự động; phụ thuộc account/domain và app support.
20. **MFA ở đâu khi enforced SAML?** Tại IdP.
21. **IP allowlist Premium có bảo vệ public repo như private repo không?** Không theo phạm vi access controls này.
22. **Một user rời công ty chỉ cần deactivate IdP là xong?** Không; rà repo roles và machine credentials, bots, runners.
23. **Audit Guard có chứa mọi Git commit/diff không?** Không; cần kết hợp Git/REST/PR logs.
24. **Data Center dùng Guard Cloud giống hệt không?** Không; cấu hình SAML/directory và quyền theo Data Center instance.
25. **Trong PR pipeline, user SSO có tự được quyền deploy production không?** Không; deployment permissions và token riêng.

## 26. Checklist triển khai phối hợp danh tính

**Quản trị tổ chức**

- [ ] Xác định đúng Atlassian organization, domains và owner.
- [ ] Xác minh Guard Standard/plan/support của SAML, SCIM và authentication policies.
- [ ] Đã review domain verification/claim và tài khoản có thể bị ảnh hưởng.
- [ ] Xác định mô hình workspace: tạo từ Admin hay workspace cũ đã link.
- [ ] Không link workspace tới organization khác khi chưa có approval.
- [ ] Có ít nhất hai admin có trách nhiệm và emergency access đã kiểm thử.

**SSO và vòng đời tài khoản**

- [ ] IdP directory và SAML metadata/certificate khớp cấu hình chính thức.
- [ ] IdP NTP, HTTPS/TLS, MFA/Conditional Access và recovery sẵn sàng.
- [ ] Pilot policy với test users, không enforce toàn bộ ngay.
- [ ] Default policy phù hợp với quy trình claim/provision users mới.
- [ ] SCIM account create/update/deactivate đã kiểm thử.
- [ ] **Không mặc định Bitbucket SCIM group sync**: có mapping/review thủ công hoặc automation API an toàn.
- [ ] External collaborators được đánh giá policy theo app và role thực tế.

**Bitbucket authorization**

- [ ] Rà workspace/project/repository Read/Write/Admin.
- [ ] Không cấp admin để giải quyết lỗi SSO hoặc Git token.
- [ ] Branch restrictions/PR review/merge checks được cấu hình.
- [ ] Premium Access controls 2SV/IP chỉ dùng khi workspace thực sự có entitlement.
- [ ] Có quy trình rà quyền khi đổi nhóm, nghỉ việc hoặc hợp đồng hết hạn.

**Git, API và CI**

- [ ] Git SSH keys, HTTPS API tokens, OAuth và access tokens đã được kiểm kê.
- [ ] Không dùng app passwords đã bị vô hiệu hóa (06/2026).
- [ ] Không dựa vào Guard API-token settings như chính sách bao trùm mọi Bitbucket token.
- [ ] Bot CI/service identities có owner, expiry/rotation và scopes hẹp.
- [ ] Runner registration secrets/webhook secrets/deployment tokens được quản trị riêng.
- [ ] Không để production secrets xuất hiện trong untrusted PR pipelines.

**Giám sát và xử lý sự cố**

- [ ] Có nhật ký IdP, Atlassian org, Bitbucket và CI đúng phạm vi/retention.
- [ ] Alert về admin changes, SAML config, auth failures, SSH/API tokens bất thường.
- [ ] Test IdP outage/SAML certificate expiry và emergency admin.
- [ ] Runbook offboarding có bước thu hồi account, repo permissions và credentials.
- [ ] Audit evidence được bảo vệ, không chứa passwords/token/private keys.
- [ ] Đã được owner phê duyệt rollout và có phương án recovery từng cohort.

## 27. Tổng kết và tài liệu tham khảo

**Để phối hợp SSO, chính sách danh tính và quản lý tổ chức trên Bitbucket, đừng chỉ bật một nút “Enforce SSO”.** Một triển khai bền vững cần:

1. **Tổ chức và domain:** chọn organization chính xác, verify/claim managed accounts.
2. **IdP và xác thực:** cấu hình SAML SSO, MFA tại IdP và authentication policy có pilot/recovery.
3. **Vòng đời:** sử dụng SCIM khi hỗ trợ để provision/deactivate accounts, nhưng không giả định đồng bộ Bitbucket groups.
4. **Quyền Bitbucket:** cấp app/workspace/repository roles theo least privilege, giữ branch restrictions và merge checks.
5. **Git và CI:** bảo vệ SSH/API tokens, scoped access credentials, runner/webhook/deploy identities độc lập với browser SSO.
6. **Hạ tầng bảo mật:** nếu dùng **Bitbucket Premium**, cân nhắc require 2SV và IP allowlisting cho private content.
7. **Audit/khôi phục:** có emergency admin, offboarding runbook và bằng chứng vận hành thực tế.

**Nguồn Atlassian chính thức đã đối chiếu:**

1. [Atlassian — Configure SAML single sign-on with an identity provider](https://support.atlassian.com/security-and-access-policies/docs/configure-saml-single-sign-on-with-an-identity-provider/) — prerequisites, verified domains, IdP directory, policies, pilot và SSO enforcement.
2. [Atlassian — Authentication policy settings for your organizations](https://support.atlassian.com/security-and-access-policies/docs/authentication-policy-settings-for-your-organizations/) — SSO, 2SV, user API tokens, session controls.
3. [Atlassian — Understand authentication policies](https://support.atlassian.com/security-and-access-policies/docs/understand-authentication-policies/) — cohorts, membership, default policy và giới hạn khi SAML.
4. [Atlassian — Verify a domain to manage accounts](https://support.atlassian.com/user-management/docs/verify-a-domain-to-manage-accounts/) — domain verification, claim accounts và managed identities.
5. [Atlassian — Understand user provisioning](https://support.atlassian.com/provisioning-users/docs/understand-user-provisioning/) — SCIM 2.0 lifecycle và giới hạn Bitbucket group sync.
6. [Atlassian — Atlassian Guard app and plan availability](https://support.atlassian.com/security-and-access-policies/docs/atlassian-guard-product-and-plan-availability/) — entitlement SAML, SCIM và các tính năng theo app.
7. [Atlassian — Add an Atlassian app or link Bitbucket workspace to your organization](https://support.atlassian.com/organization-administration/docs/add-a-new-product-to-your-organization/) — create/link workspace và ảnh hưởng lên permissions/billing/integrations.
8. [Atlassian — What is a workspace?](https://support.atlassian.com/bitbucket-cloud/docs/what-is-a-workspace/) — workspace cũ so với mô hình Atlassian Administration.
9. [Atlassian — Linking a Bitbucket Cloud workspace to an organization](https://support.atlassian.com/bitbucket-cloud/kb/linking-your-bitbucket-cloud-workspace-to-an-atlassian-organization/) — eligibility và admin requirements.
10. [Atlassian — How to remove or unlink a Bitbucket workspace from an organization](https://support.atlassian.com/bitbucket-cloud/kb/how-to-remove-or-unlink-already-linked-bitbucket-workspace-from-an-organization/) — giới hạn unlink/transfer.
11. [Atlassian — Bitbucket Cloud and Atlassian Guard feature applicability](https://support.atlassian.com/bitbucket-cloud/kb/what-are-the-features-applicable-to-bitbucket-cloud-with-atlassian-guard-subscription/) — SSO, audit và group sync notes.
12. [Atlassian — Control access to private content in a workspace](https://support.atlassian.com/bitbucket-cloud/docs/control-access-to-private-content-in-a-workspace/) — Premium require 2SV/IP allowlisting và phạm vi private content.
13. [Atlassian — Enable two-step verification](https://support.atlassian.com/bitbucket-cloud/docs/enable-two-step-verification/) — 2SV Bitbucket account.
14. [Atlassian — API tokens for Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens/) — HTTPS/API token scopes và **ngoại lệ policy Atlassian Admin đối với Bitbucket tokens**.
15. [Atlassian — Revoke an app password](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/) — mốc app passwords ngừng tạo và bị vô hiệu hóa.
16. [Atlassian — Enforce two-step verification for managed users](https://support.atlassian.com/security-and-access-policies/docs/enforce-two-step-verification/) — 2SV và MFA khi có SAML SSO.
17. [Atlassian — Organize workspace members into groups](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/) — quyền groups và repo access.
18. [Atlassian — Bitbucket Cloud audit log events](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-audit-log-events/) — event coverage, giới hạn logs.
19. [Atlassian — What activities does the audit log include?](https://support.atlassian.com/security-and-access-policies/docs/accessing-audit-log-activities/) — plan-specific organization audit log activity và retention.
20. [Atlassian — Atlassian Cloud external user security](https://support.atlassian.com/security-and-access-policies/docs/what-is-external-user-security/) — supported apps và giới hạn phạm vi external-user controls.
21. [Atlassian — SAML single sign-on for Atlassian Data Center applications](https://confluence.atlassian.com/enterprise/saml-single-sign-on-for-atlassian-data-center-applications-857050705.html) — SSO Data Center chỉ xử lý authentication, permissions riêng.
22. [Atlassian — Understand user API tokens](https://support.atlassian.com/security-and-access-policies/docs/understand-user-api-tokens/) — audit/revoke token của managed users.

*Lưu ý nền tảng và thời điểm:* Bài được biên soạn theo tài liệu Atlassian đối chiếu **tháng 12/2026**. Atlassian đang thay đổi cách quản lý Bitbucket Cloud workspaces trong Atlassian Administration; tên menu, entitlement, quản lý nhóm và migration trạng thái có thể khác nhau giữa tenants. **Không bật/enforce SSO, claim domain, link workspace, thay policy hoặc thu hồi token production chỉ để làm bài tập**: cần quyền organization/workspace admin, change approval và pilot/recovery plan. Nội dung này là một bài học thiết kế và vận hành, không phải cam kết mọi tính năng đang khả dụng trong tenant của người học.
