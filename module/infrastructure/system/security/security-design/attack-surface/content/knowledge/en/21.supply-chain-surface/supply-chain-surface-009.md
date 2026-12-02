# Package maintainer

Package maintainer là cá nhân hoặc nhóm chịu trách nhiệm duy trì source code, quản lý issue, review thay đổi, phát hành phiên bản và bảo vệ package được phân phối qua registry. Package có thể là thư viện mã nguồn mở, package nội bộ, plugin, module, container image hoặc thành phần được dùng trong build và runtime. Quyền của maintainer thường cho phép thay đổi code mà nhiều dự án tin cậy; vì vậy, tài khoản, thiết bị, quy trình review và hệ thống phát hành của maintainer trở thành một phần quan trọng của attack surface chuỗi cung ứng.

**Package maintainer** là người hoặc nhóm có trách nhiệm kỹ thuật và/hoặc quyền vận hành đối với vòng đời package. Vai trò này có thể bao gồm quản lý repository, phê duyệt pull request, quản lý contributor, phát hành version, publish artifact, ký release, quản lý advisory và phản hồi sự cố. Không phải mọi maintainer đều cần tất cả quyền này; cần phân biệt người review source, người merge code, người publish package và người quản trị namespace/registry.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, kiểm kê package maintainer giúp xác định ai có thể thay đổi package, ai có thể phát hành artifact, credential và thiết bị nào được dùng, quy trình nào bảo vệ release, và package nào phụ thuộc vào quyền của maintainer đó. Mục tiêu là giảm nguy cơ chiếm tài khoản, lạm dụng quyền publish, chèn mã độc qua release, takeover package, social engineering và gián đoạn bảo trì.

## 1. Vì sao maintainer là một trust boundary?

Người dùng package thường không review từng dòng source của mỗi release. Họ dựa vào tên package, namespace, publisher, version, chữ ký, provenance và uy tín của dự án. Khi maintainer phát hành một phiên bản mới, người tiêu thụ có thể tự động tải và thực thi package đó trong build hoặc runtime.

Điều này tạo ra một chuỗi tin cậy:

1. Maintainer được cấp quyền trên repository hoặc package namespace.
2. Maintainer review, merge hoặc tạo release.
3. CI/CD lấy source và tạo artifact.
4. Registry nhận package hoặc image.
5. Consumer resolver tải phiên bản theo manifest, lockfile hoặc policy.
6. Package được cài, nạp hoặc thực thi trong môi trường của consumer.

Nếu một bước bị chiếm quyền, mã không được mong đợi có thể đi vào nhiều ứng dụng. Tài khoản maintainer có thể là mục tiêu trực tiếp, nhưng pipeline, thiết bị, token, email, domain, registry và quy trình khôi phục tài khoản cũng có thể là điểm xâm nhập.

### Luồng tin cậy của package

~~~~mermaid
flowchart LR
    M["Maintainer identity"] --> R["Source repository"]
    R --> V["Review / protected merge"]
    V --> B["Release CI builder"]
    B --> S["Signing / provenance"]
    S --> G["Package registry"]
    G --> C["Consumer build / runtime"]
    ID["IdP / MFA / recovery"] --> M
    SEC["Secrets / publish credentials"] --> B
    AUD["Audit / monitoring"] --> M
    AUD --> R
    AUD --> B
    AUD --> G
    classDef identity fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef process fill:#eaf2ff,stroke:#4776b8,color:#16365c
    classDef consumer fill:#eaf7ef,stroke:#43845a,color:#17452a
    class M,ID,SEC identity
    class R,V,B,S,G,AUD process
    class C consumer
~~~~

Sơ đồ là mô hình khái niệm. Một maintainer có thể publish trực tiếp từ workstation, CI có thể dùng token của maintainer, hoặc registry có thể tự động nhận artifact từ repository. Inventory phải mô tả luồng thực tế và xác định nơi nào có quyền tạo artifact được consumer tin cậy.

## 2. Phân biệt vai trò maintainer

Quyền maintainer không nên được xem là một vai trò duy nhất. Nhiều dự án có thể tách trách nhiệm source, review, release và quản trị.

| Vai trò | Trách nhiệm thường gặp | Quyền cần xem xét |
|---|---|---|
| Contributor | Đề xuất thay đổi code, tài liệu hoặc test | Tạo branch/PR, không tự publish |
| Reviewer | Kiểm tra thay đổi và chất lượng | Approve theo khu vực được giao |
| Code maintainer | Merge thay đổi, quản lý issue và roadmap | Merge protected branch, quản lý repository |
| Release maintainer | Tạo version và điều phối release | Trigger release workflow, tạo tag |
| Package publisher | Publish artifact lên registry | Publish đúng namespace/package |
| Registry owner | Quản lý namespace, team và policy | Thêm publisher, thu hồi quyền, quản lý package |
| Security contact | Tiếp nhận advisory và phối hợp xử lý | Truy cập báo cáo riêng tư, điều phối disclosure |
| Backup maintainer | Duy trì hoạt động khi maintainer chính vắng mặt | Quyền dự phòng theo phạm vi và quy trình |

Một người có thể giữ nhiều vai trò trong dự án nhỏ, nhưng cần ghi rõ quyền thực tế. Khi một tài khoản vừa có thể merge code, vừa publish package, vừa quản trị namespace, việc chiếm tài khoản đó có thể vượt qua nhiều lớp kiểm soát cùng lúc.

## 3. Discovery và inventory maintainer

Không chỉ lấy danh sách người được gán nhãn maintainer trên trang repository. Quyền publish có thể nằm trong registry team, token cá nhân, organization role, CI secret, cloud role hoặc quyền quản trị domain.

### Nguồn khám phá

- Source control organization, repository, team và branch protection.
- CODEOWNERS, required reviewer và merge rule.
- Package registry namespace, publisher/team membership và access token.
- CI/CD project, release workflow, environment và secret reference.
- Signing service, KMS/HSM policy và certificate.
- Identity provider, MFA enrollment, SSO assignment và recovery method.
- Domain registrar, DNS provider và email administration.
- Security advisory contact và disclosure mailbox.
- Repository webhook, bot, GitHub/GitLab App hoặc integration.
- Release history, package metadata và provenance/attestation.
- Audit log về login, permission change, tag, release và publish.
- Tài liệu ownership, succession và continuity plan.

### Trường inventory nên ghi

| Trường | Nội dung cần ghi |
|---|---|
| Package ID | Tên, ecosystem, namespace và registry |
| Repository | Source URL, project ID và default branch |
| Maintainer | Danh tính cá nhân hoặc nhóm |
| Role | Contributor, reviewer, code maintainer, publisher, registry owner |
| Scope | Package, repository, namespace, organization hoặc registry |
| Identity | SSO, account ID, MFA và recovery path |
| Device | Managed device, security key và endpoint posture |
| Permissions | Read, write, merge, tag, publish, delete, admin |
| Credential | Token, SSH key, signing key và service identity |
| Release path | Manual publish, CI workflow, registry integration |
| Approval | Required reviewer, release approval và separation of duties |
| Provenance | Builder identity, attestation và signature policy |
| Audit | Log source, retention, alert và owner |
| Continuity | Backup maintainer, succession và emergency contact |
| Review | Owner, last access review, exception và expiry |

Đối chiếu quyền được khai báo với quyền hiệu lực tại repository, registry, IdP và CI. Một maintainer có thể đã rời dự án nhưng token hoặc quyền trong registry vẫn còn hiệu lực.

## 4. Account takeover và bảo vệ danh tính maintainer

Tài khoản maintainer thường có giá trị cao vì có thể thay đổi code hoặc phát hành package. Attacker có thể nhắm vào mật khẩu, session, email, thiết bị, token, recovery method hoặc quy trình hỗ trợ tài khoản.

### Đường chiếm tài khoản thường gặp

- Phishing trang đăng nhập source control hoặc registry.
- OAuth consent phishing để cấp quyền cho ứng dụng độc hại.
- Credential stuffing hoặc password reuse.
- Chiếm email dùng để reset mật khẩu.
- Đánh cắp session cookie hoặc refresh token.
- Malware hoặc extension độc hại trên workstation.
- Lạm dụng personal access token hoặc SSH key bị lộ.
- Social engineering với helpdesk hoặc registry support.
- SIM swap hoặc recovery yếu nếu dùng SMS.
- Lạm dụng thiết bị dùng chung hoặc máy không được quản lý.

### Biện pháp

- Bật MFA cho tất cả account có quyền duy trì hoặc publish package.
- Ưu tiên passkey hoặc security key chống phishing.
- Dùng SSO/IdP và conditional access khi nền tảng hỗ trợ.
- Dùng password manager và mật khẩu riêng cho từng dịch vụ.
- Bảo vệ email và domain recovery bằng MFA mạnh.
- Thu hồi session và token khi thiết bị mất hoặc có dấu hiệu compromise.
- Giới hạn OAuth app và review consent định kỳ.
- Bảo vệ endpoint bằng disk encryption, EDR và cập nhật bảo mật.
- Hạn chế đăng nhập tài khoản maintainer trên thiết bị cá nhân không được quản lý.
- Bật cảnh báo đăng nhập mới, thay đổi MFA và recovery method.

MFA giúp giảm rủi ro credential theft nhưng không ngăn mọi hình thức session hijacking, token theft hoặc social engineering. Quyền publish và release vẫn cần kiểm soát riêng.

## 5. MFA, passkey và recovery workflow

Maintainer cần có khả năng khôi phục tài khoản khi mất thiết bị mà không tạo đường bypass dễ bị lạm dụng.

Kiểm tra:

- Phương thức MFA nào được hỗ trợ và phương thức nào đang được đăng ký?
- Có bắt buộc MFA cho publish, token creation và quyền admin không?
- Có cho phép tắt MFA qua email hoặc support ticket không?
- Recovery code được lưu ở đâu và ai có thể truy cập?
- Có thể thêm security key mới mà không có xác minh bổ sung không?
- Có thông báo khi recovery method hoặc MFA device thay đổi không?
- Có session/token cũ còn hiệu lực sau khi reset không?

### Nguyên tắc recovery

- Ưu tiên passkey/security key và recovery code được bảo vệ.
- Tách recovery identity khỏi email account thông thường khi có thể.
- Yêu cầu xác minh bổ sung cho việc reset MFA của publisher.
- Gửi cảnh báo qua kênh độc lập khi thay đổi recovery.
- Revoke session và token cũ sau sự kiện recovery theo policy.
- Ghi audit đầy đủ cho helpdesk-assisted recovery.
- Có quy trình xác minh danh tính maintainer trước khi thay đổi quyền registry.

Một quy trình recovery yếu có thể vô hiệu hóa các biện pháp MFA mạnh. Đánh giá cả account, email, domain, IdP và hỗ trợ của nhà cung cấp.

## 6. Least privilege và quyền trên repository

Maintainer chỉ nên có quyền cần thiết cho nhiệm vụ. Quyền repository và quyền registry cần được tách riêng vì merge code không nhất thiết phải đồng nghĩa với publish package.

### Các quyền cần phân biệt

- Read source và issue.
- Create branch hoặc pull request.
- Approve thay đổi.
- Merge vào protected branch.
- Tạo hoặc xóa tag/release.
- Sửa workflow và CI configuration.
- Quản lý webhook hoặc app integration.
- Đọc hoặc sửa repository secret.
- Publish/delete package.
- Quản lý namespace/team và cấp quyền publisher.

### Kiểm soát

- Dùng team/group theo vai trò thay vì gán quyền cá nhân tùy tiện.
- Tách quyền review, merge, publish và registry administration khi khả thi.
- Hạn chế admin role và owner role.
- Dùng branch protection và required review.
- Chỉ cho maintainer phù hợp sửa release workflow và signing policy.
- Review quyền định kỳ và khi người dùng đổi vai trò.
- Thu hồi quyền ngay khi maintainer rời dự án.
- Dùng quyền tạm thời cho thao tác quản trị hiếm gặp.

Không dùng quyền organization owner cho công việc release thường ngày. Quyền ở cấp organization có thể ảnh hưởng nhiều repository và package hơn phạm vi nhiệm vụ.

## 7. Tách quyền review, merge và publish

Một quy trình release mạnh cần giảm khả năng một tài khoản đơn lẻ tự tạo thay đổi, phê duyệt và phát hành mà không có kiểm soát độc lập.

### Mô hình separation of duties

| Công đoạn | Người/identity | Kiểm soát |
|---|---|---|
| Đề xuất code | Contributor | PR, issue hoặc change record |
| Review | Reviewer khác tác giả | Required review, CODEOWNERS |
| Merge | Maintainer được cấp quyền | Protected branch và status check |
| Build | CI builder identity | Workflow được bảo vệ, runner cách ly |
| Sign | Signing service | Policy theo source, workflow và artifact |
| Publish | Publisher identity | Namespace và package scope cụ thể |
| Promote/release | Release approver | Approval và provenance verification |

Với dự án nhỏ, một người có thể phải đảm nhận nhiều bước. Khi không thể tách người, nên tăng kiểm soát kỹ thuật: protected workflow, immutable artifact, signing service, audit và approval độc lập cho thao tác nhạy cảm.

## 8. Branch protection và review integrity

Branch protection giúp ngăn thay đổi trực tiếp hoặc merge không qua review vào nhánh phát hành. Tuy nhiên, rule chỉ hữu ích nếu maintainer không thể tự ý bỏ qua hoặc thay đổi rule mà không có audit.

Các điểm cần kiểm tra:

- Force push và branch deletion có bị hạn chế không?
- Required review có yêu cầu reviewer khác tác giả không?
- CODEOWNERS có áp dụng cho release workflow, script và signing config không?
- Required status check có thể bị bỏ qua hoặc giả mạo không?
- Admin có thể bypass rule không và bypass có được audit không?
- Review bị stale khi commit mới được push không?
- Tag/release có được bảo vệ không?
- Workflow có chạy trên commit đã review hay lấy source mới nhất sau review?

### Biện pháp

- Bảo vệ branch phát hành và release tag.
- Bắt buộc review cho code, dependency manifest, lockfile và CI workflow.
- Yêu cầu CODEOWNERS phù hợp với file nhạy cảm.
- Hạn chế bypass và ghi audit mọi lần bypass.
- Dùng signed commit/tag khi phù hợp với mô hình trust.
- Xác minh commit digest trong release workflow.
- Tách quyền quản trị branch rule khỏi contributor thông thường.

Review cần kiểm tra cả thay đổi gián tiếp như script cài đặt, workflow, package manifest, release action và registry configuration.

## 9. Pull request review và contributor trust

Maintainer nhận code từ contributor bên ngoài, bot, fork và automation. Nội dung PR có thể thay đổi code, test, build script, dependency, workflow hoặc tài liệu hướng dẫn cài đặt.

Rủi ro:

- PR chứa mã độc được giấu trong diff lớn.
- Reviewer bị social engineering để merge khẩn cấp.
- Bot hoặc account bị chiếm gửi update độc hại.
- Test fixture hoặc snapshot chứa dữ liệu/command nguy hiểm.
- Thay đổi workflow cấp secret cho untrusted code.
- Dependency update thêm package mới hoặc đổi registry.

### Quy trình review

- Dùng PR nhỏ, có mục đích và mô tả rõ.
- Review file nhạy cảm và thay đổi dependency riêng.
- Kiểm tra workflow, script, build config và release automation.
- Xác minh tác giả và bot identity khi có dấu hiệu bất thường.
- Chạy test trên runner không có secret cho PR chưa tin cậy.
- Không chạy script tùy ý trên workstation maintainer chỉ để kiểm tra PR.
- Yêu cầu review bổ sung cho thay đổi có khả năng thay đổi release.
- Ghi lý do và bằng chứng khi emergency merge.

Không đánh giá contributor chỉ dựa trên danh tiếng hoặc lịch sử đóng góp. Account lâu năm vẫn có thể bị chiếm quyền.

## 10. Personal access token, API token và SSH key

Token và SSH key có thể cho phép thay đổi repository, tạo release hoặc publish package mà không cần đăng nhập tương tác. Credential cũ thường bị quên khi maintainer đổi thiết bị hoặc rời dự án.

### Rủi ro

- Personal access token có scope toàn organization.
- Token không có expiry hoặc không được rotate.
- Token nằm trong script, dotfile, CI variable hoặc shell history.
- SSH private key không có passphrase hoặc được dùng ở nhiều dịch vụ.
- Token publish được chia sẻ giữa nhiều maintainer.
- Token có quyền delete/overwrite package không cần thiết.
- Credential không được revoke sau khi account bị compromise.

### Biện pháp

- Ưu tiên token ngắn hạn và fine-grained scope.
- Dùng OIDC/workload identity cho CI thay token cá nhân nếu có thể.
- Tạo credential riêng cho từng mục đích và publisher.
- Giới hạn repository, package, operation và environment.
- Lưu credential trong vault hoặc secret manager.
- Không commit token hoặc private key vào source.
- Theo dõi last-used, owner và expiry.
- Rotate/revoke credential khi đổi vai trò, mất thiết bị hoặc có incident.
- Không dùng credential publish trực tiếp trên workstation nếu có release CI an toàn hơn.

Credential được gọi là fine-grained vẫn cần review effective permission và resource scope. Một token có thể có quyền rộng thông qua team hoặc organization policy.

## 11. Registry account và package namespace

Quyền trên source repository và quyền trên package registry có thể do hai hệ thống quản lý khác nhau. Maintainer có thể mất quyền repository nhưng vẫn giữ quyền publish trên registry, hoặc ngược lại.

Kiểm tra:

- Ai là owner của package namespace?
- Publisher được gán trực tiếp hay qua team?
- Có package scope riêng cho organization không?
- Ai có thể transfer, rename hoặc delete package?
- Có thể overwrite cùng version không?
- Có package owner không còn hoạt động không?
- Có token cũ hoặc robot account không?
- Có package trùng tên với namespace public không?
- Registry có audit và notification cho publisher change không?

### Biện pháp

- Dùng organization/team namespace.
- Tách package publisher khỏi registry administrator.
- Giới hạn publish theo package name hoặc namespace.
- Bật MFA và policy mạnh cho registry account.
- Hạn chế transfer/delete/overwrite.
- Dùng immutable version nếu nền tảng hỗ trợ.
- Review publisher membership định kỳ.
- Theo dõi ownership transfer và package rename.
- Bảo vệ quy trình reclaim package bị bỏ hoang.

Package namespace là một tài sản có giá trị. Việc chiếm quyền một tên package phổ biến có thể tác động tới nhiều consumer hơn việc chiếm một repository riêng lẻ.

## 12. Release workflow và build provenance

Release workflow biến source thành artifact mà consumer tải. Nếu maintainer có thể sửa workflow hoặc trigger build với source không được review, attacker có thể phát hành package không phản ánh source repository.

### Các điểm cần kiểm tra

- Release có được tạo từ protected branch hoặc signed tag không?
- Workflow có được pin theo version/commit không?
- Runner có ephemeral và tách khỏi job không tin cậy không?
- Job có quyền publish chỉ trong bước release không?
- Build có lấy dependency từ registry được duyệt không?
- Artifact digest có được ghi lại không?
- Provenance/attestation có liên kết source commit và builder identity không?
- Có thể build lại từ cùng source để so sánh không?
- Release có thể được tạo thủ công ngoài CI không?

### Biện pháp

- Dùng release pipeline được bảo vệ và review.
- Pin action/plugin/reusable workflow theo immutable reference.
- Xác minh source commit, tag và trigger.
- Dùng builder identity riêng.
- Tạo provenance gắn với artifact digest.
- Hạn chế publish permission ở đúng job cần thiết.
- Tách build, sign, publish và promote theo trust boundary.
- Audit release event, actor, workflow và artifact.

Provenance giúp consumer biết artifact được tạo từ đâu và bởi builder nào. Nó không chứng minh source code vô hại; cần kết hợp review, test, policy và bảo vệ maintainer.

## 13. Publish token và credential của release

Publish credential cho phép đưa artifact vào registry. Nếu credential bị lộ, attacker có thể publish version độc hại hoặc thay đổi metadata package.

Kiểm soát:

- Không lưu publish token trong repository hoặc image.
- Dùng credential ngắn hạn hoặc trusted publishing/OIDC nếu registry hỗ trợ.
- Giới hạn publisher identity vào package cụ thể.
- Chỉ cấp token cho protected release workflow.
- Không cấp token publish cho PR hoặc test job.
- Tách publish credential khỏi signing key.
- Có rotation/revocation và incident procedure.
- Bật notification/audit cho publish event.
- Dùng immutable release/version nếu hỗ trợ.
- Kiểm tra artifact digest trước và sau khi upload.

Nếu nền tảng yêu cầu token dài hạn, đặt secret trong vault, hạn chế scope, kiểm tra expiry và xác định owner chịu trách nhiệm.

## 14. Signing key và bảo vệ chữ ký

Chữ ký package có thể giúp consumer xác minh artifact đến từ một identity được tin cậy và không bị thay đổi sau khi ký. Tuy nhiên, nếu maintainer hoặc runner có thể lấy private key thô, account takeover có thể biến thành việc ký artifact độc hại.

### Biện pháp

- Giữ signing key trong KMS, HSM hoặc signing service khi phù hợp.
- Hạn chế ai có thể yêu cầu ký và artifact nào được ký.
- Ràng buộc signer policy với repository, commit, workflow và release context.
- Không đặt private key trong source, runner image hoặc artifact.
- Tách quyền quản trị key khỏi quyền publish.
- Dùng key rotation và revocation plan.
- Audit signing request, signer identity và digest.
- Verify chữ ký trước khi promote hoặc deploy.
- Bảo vệ backup và recovery của key.

Chữ ký xác minh key/identity đã ký và nội dung khớp digest. Nếu signing identity bị chiếm hoặc policy cho phép ký mọi nội dung, chữ ký hợp lệ vẫn có thể gắn với package độc hại.

## 15. Provenance, attestation và trusted publishing

Provenance ghi lại nguồn và quy trình tạo artifact; attestation là bằng chứng có cấu trúc được ký hoặc phát hành bởi identity có thể xác minh. Trusted publishing cho phép registry tin cậy một CI identity thông qua federation thay vì dùng token publish dài hạn.

Các claim nên được xem xét:

- Source repository và immutable commit digest.
- Release tag và branch protection context.
- Workflow identity và builder environment.
- Build materials/dependency digest.
- Artifact digest.
- Publisher/signer identity.
- Thời điểm và kết quả policy.

### Kiểm soát

- Xác minh issuer và trust root của attestation.
- Kiểm tra source repository, workflow và commit thuộc policy.
- Giới hạn OIDC trust theo audience và claims cụ thể.
- Không dùng wildcard trust cho mọi repository nếu không cần.
- Gắn attestation với digest, không chỉ tên/version.
- Từ chối hoặc quarantine release thiếu provenance theo policy.
- Lưu bằng chứng cùng package metadata.

Trusted publishing giảm token dài hạn nhưng không tự bảo vệ workflow. Nếu attacker sửa workflow được phép phát hành, federation vẫn có thể cấp quyền publish.

## 16. Domain, email và account recovery của dự án

Package maintainer có thể phụ thuộc vào domain và email để quản lý tài khoản, xác minh ownership, phát hành advisory hoặc khôi phục quyền. Domain bị chiếm có thể làm gián đoạn dự án hoặc hỗ trợ takeover.

Kiểm tra:

- Domain registrar có MFA mạnh và account owner rõ không?
- DNS có được bảo vệ khỏi thay đổi trái phép không?
- Email admin có recovery path độc lập không?
- Mailing list và security contact có moderator không?
- Có domain hết hạn hoặc DNS record không còn owner không?
- Có thể nhận email reset từ domain alias cũ không?
- Web site/documentation có link tới registry/repository chính thức không?

Biện pháp:

- Bảo vệ registrar và DNS bằng MFA mạnh, role separation và alert.
- Bật auto-renew và kiểm soát billing.
- Giới hạn ai có thể sửa MX, TXT và domain delegation.
- Duy trì email security contact và backup contact.
- Thu hồi mailbox/alias của maintainer đã rời dự án.
- Ghi rõ domain chính thức trong package metadata và documentation.
- Theo dõi domain expiry, DNS change và certificate issuance.

## 17. Maintainer succession và bus factor

Dự án phụ thuộc vào một maintainer duy nhất có thể gặp rủi ro cả về availability lẫn bảo mật. Nếu người đó mất quyền truy cập, nghỉ việc hoặc không thể phản hồi sự cố, package có thể không được vá hoặc registry ownership không thể quản lý.

### Rủi ro

- Không có backup maintainer.
- Chỉ một người có quyền publish hoặc quản trị namespace.
- Recovery code hoặc signing key chỉ một người giữ.
- Không có tài liệu release process.
- Ownership transfer không có quy trình xác minh.
- Maintainer kiệt sức và dễ bị social engineering qua yêu cầu khẩn cấp.
- Người kế nhiệm không biết dependency graph hoặc incident history.

### Biện pháp

- Có ít nhất một backup maintainer phù hợp.
- Dùng nhóm/team ownership thay cho phụ thuộc một account.
- Tài liệu hóa release, signing, registry và incident workflow.
- Kiểm tra định kỳ quyền của backup maintainer.
- Bảo vệ key recovery và emergency access theo dual control.
- Có quy trình chuyển giao và thu hồi quyền cũ.
- Duy trì security contact và lịch trực cho package quan trọng.

Không cấp quyền admin rộng cho nhiều người chỉ để giảm bus factor. Thiết kế backup access có scope và audit rõ ràng.

## 18. Maintainer social engineering và contributor abuse

Maintainer thường nhận yêu cầu hỗ trợ, báo lỗi, đề xuất patch, tài trợ, lời mời hợp tác hoặc thông báo bảo mật. Attacker có thể lợi dụng áp lực thời gian, danh tiếng, lòng tin và quy trình cộng đồng.

Các tình huống:

- Contributor giả danh người dùng hoặc nhà tài trợ.
- Yêu cầu merge hotfix khẩn cấp không qua review.
- Gửi file, archive hoặc binary độc hại để maintainer chạy thử.
- Mời maintainer cài IDE extension hoặc GitHub App không cần thiết.
- Gửi advisory giả yêu cầu tải proof-of-concept.
- Mạo danh registry support để yêu cầu token hoặc reset MFA.
- Chiếm account contributor lâu năm rồi gửi PR có thay đổi nhỏ.

### Biện pháp

- Không chạy file hoặc script từ issue/PR trên workstation có credential.
- Dùng sandbox cho reproduction và test không tin cậy.
- Xác minh yêu cầu account/recovery qua kênh chính thức.
- Không chia sẻ token, recovery code hoặc private key qua chat/email.
- Review app integration và OAuth permission trước khi cấp.
- Có quy trình security report riêng và người tiếp nhận dự phòng.
- Yêu cầu review độc lập cho thay đổi release workflow hoặc dependency.
- Dùng issue template và disclosure channel để giảm áp lực xử lý ngoài quy trình.

## 19. Package takeover và ownership transfer

Package takeover có thể xảy ra khi attacker chiếm tài khoản owner, chiếm domain/email, khai thác quy trình reclaim package hoặc nhận chuyển giao quyền publish không được xác minh. Một package bị bỏ hoang cũng có thể được chuyển cho maintainer mới.

Các điểm cần kiểm tra:

- Ai có quyền transfer package/repository?
- Có thông báo tới owner hiện tại và backup contact không?
- Có thời gian chờ hoặc xác minh độc lập trước transfer không?
- Package bị abandoned có quy trình reclaim chính thức không?
- Namespace có bị giải phóng sau khi xóa package không?
- Tên package có thể bị đăng ký lại bởi người khác không?
- Consumer có pin source/namespace rõ không?

Biện pháp:

- Hạn chế transfer/delete quyền package.
- Yêu cầu xác minh nhiều kênh cho ownership transfer.
- Giữ audit lịch sử owner và publisher.
- Dùng namespace organization có governance.
- Không tái sử dụng tên package đã có consumer mà không có kế hoạch chuyển tiếp.
- Thông báo consumer về thay đổi owner/publisher.
- Xác minh release mới sau transfer bằng provenance và review độc lập.

## 20. Security advisory và coordinated disclosure

Maintainer cần có cách tiếp nhận báo cáo lỗ hổng mà không buộc người báo cáo công khai chi tiết khai thác trước khi bản vá sẵn sàng.

### Thành phần quy trình

- Security policy hoặc SECURITY.md.
- Kênh liên hệ bảo mật được giám sát.
- Backup contact khi maintainer chính vắng mặt.
- Quy trình xác minh báo cáo và severity.
- Phương thức chia sẻ reproduction an toàn.
- Phân công người vá và reviewer.
- Release bản sửa và advisory.
- Kế hoạch thông báo consumer.
- Quy trình CVE/CNA hoặc ecosystem advisory nếu phù hợp.

### Kiểm soát

- Không yêu cầu reporter gửi secret hoặc dữ liệu production.
- Giới hạn quyền truy cập issue bảo mật.
- Không công khai chi tiết khai thác trước khi có phối hợp phù hợp.
- Duy trì thời gian phản hồi và escalation.
- Kiểm tra patch bằng test regression.
- Phát hành bản sửa và advisory với affected/fixed version rõ.
- Thông báo registry và downstream consumer khi cần.
- Lưu audit và quyết định disclosure.

Không phải mọi dự án có cùng nguồn lực hoặc nghĩa vụ disclosure. Cần công bố kênh liên hệ và kỳ vọng phản hồi thực tế.

## 21. Package release và version integrity

Maintainer có thể tạo tag, changelog, package archive, container image hoặc metadata release. Sai khác giữa source tag và artifact có thể khiến consumer không nhận đúng code đã review.

Kiểm tra:

- Tag có được tạo từ commit đã review không?
- Tag có immutable hoặc protected không?
- Artifact có được build từ tag hay từ branch thay đổi?
- Có thể publish lại cùng version không?
- Changelog và package metadata có phản ánh đúng source không?
- Artifact digest có được lưu và công bố không?
- Có thể xóa/overwrite release mà không có audit không?
- Registry có hỗ trợ immutable version hoặc provenance không?

Biện pháp:

- Bảo vệ release tag và version.
- Gắn artifact với commit digest.
- Dùng version bất biến và cấm overwrite khi có thể.
- Lưu checksum và provenance.
- Tách quyền tạo tag khỏi quyền publish.
- Kiểm tra package archive sau khi upload.
- Theo dõi publish/delete event.
- Có quy trình yanking/quarantine version bị compromise.

Version string giống nhau không đảm bảo nội dung package giống nhau nếu registry cho phép overwrite. Dùng digest để định danh nội dung.

## 22. Maintainer của package nội bộ

Package nội bộ thường được dùng giữa nhiều service hoặc team. Rủi ro có thể đến từ quyền source control, registry private, CI secret, developer workstation và sự phụ thuộc vào một nhóm nhỏ.

Các điểm cần kiểm tra:

- Ai có quyền publish package nội bộ?
- Team nào có quyền đọc, ghi hoặc xóa namespace?
- Có phân tách dev, staging và production package không?
- Private registry có thể fallback sang public source không?
- Package có owner và support lifecycle không?
- Release có required review và provenance không?
- Service consumer có pin version/digest không?
- Nhân sự rời nhóm có bị thu hồi quyền ở cả source và registry không?

Biện pháp:

- Quản lý package owner trong service catalog hoặc registry metadata.
- Dùng team-based permission và scoped publisher.
- Tách namespace theo domain/environment khi cần.
- Dùng CI identity thay credential cá nhân.
- Review package dependency và release workflow.
- Có deprecation và migration policy.
- Theo dõi consumer và artifact bị ảnh hưởng khi package nội bộ bị compromise.

Không xem private registry là đáng tin mặc định. Quyền truy cập, quy trình publish và nguồn gốc artifact vẫn cần kiểm soát.

## 23. Maintainer và package ecosystem

Mỗi ecosystem có mô hình quyền và phát hành khác nhau. Cần đánh giá theo cơ chế thật của registry và source control.

| Ecosystem | Tài sản maintainer thường gặp | Điểm cần kiểm tra |
|---|---|---|
| npm | npm account, organization, package scope, automation token | 2FA, trusted publishing, granular token và package access |
| PyPI | PyPI account, project owner/maintainer, publisher | 2FA, trusted publisher, project role và release history |
| RubyGems | RubyGems account, gem owner và API key | MFA, key scope, owner transfer và gem ownership |
| Maven Central | Namespace, publishing account và signing material | Namespace verification, release staging và signing |
| NuGet | Package owner, organization và API key | Key scope/expiry, owner permission và package reservation |
| crates.io | Crate owner/team và API token | Token scope, owner list và publish workflow |
| Go modules | Repository owner và module path | Tag/source integrity, proxy behavior và module checksum |
| Container registry | Repository/namespace, robot account và registry role | Push/pull/delete, immutable tag, signing và retention |

Tên cơ chế và khả năng của provider thay đổi theo thời gian. Xác minh tài liệu hiện hành của registry trước khi thiết kế policy; không suy ra mọi ecosystem có cùng mô hình MFA, trusted publishing hoặc immutable version.

## 24. Monitoring và phát hiện hành vi maintainer bất thường

Theo dõi maintainer cần bao phủ account, repository, registry, release pipeline và signing service. Đăng nhập thành công không phải dấu hiệu duy nhất cần quan sát.

### Event nên ghi

- Login, MFA enrollment/removal, recovery và session revoke.
- OAuth app consent và token creation.
- SSH key, deploy key và personal access token change.
- Team membership, role và repository permission change.
- Branch protection, CODEOWNERS và workflow change.
- Tag creation/deletion và release publish.
- Package owner, publisher hoặc namespace transfer.
- Publish, overwrite, yank, delete và unpublish event.
- Signing request, key policy change và attestation issue.
- Security advisory access và disclosure workflow.

### Cảnh báo

- Maintainer login từ thiết bị hoặc vị trí mới có risk cao.
- MFA bị tắt hoặc recovery method thay đổi.
- Token mới có scope rộng hoặc thời hạn dài.
- Publisher mới được thêm ngoài change process.
- Release ngoài lịch sử hoặc ngoài workflow được phép.
- Package version bị overwrite hoặc artifact digest thay đổi.
- Workflow/branch protection bị nới lỏng.
- Signing key được sử dụng bởi workflow không dự kiến.
- Ownership transfer hoặc package delete bất thường.
- Nhiều package được publish liên tiếp từ cùng identity.

### Metadata cần giữ

- Actor và effective identity.
- Package/repository/namespace.
- Action và permission scope.
- Source IP/device/session.
- Commit/tag/version và artifact digest.
- Workflow/builder/signer identity.
- Approval/reason/change record.
- Result, timestamp và correlation ID.

Không log password, token, private key hoặc recovery code. Audit cần được gửi tới hệ thống có quyền truy cập tách biệt khỏi maintainer đang được giám sát.

## 25. Maintainer incident response

Khi nghi ngờ tài khoản maintainer, repository hoặc publish pipeline bị compromise, cần xác định cả credential lẫn package artifact có thể bị ảnh hưởng.

### Quy trình phản ứng

1. Xác định package, namespace, repository, maintainer và khoảng thời gian nghi ngờ.
2. Revoke session, token, SSH key và OAuth grant có nguy cơ bị lộ.
3. Tạm dừng publish hoặc chuyển package sang quarantine theo khả năng registry.
4. Bảo toàn audit log, release metadata, CI log và artifact digest.
5. Kiểm tra thay đổi source, workflow, branch protection, tag và publisher membership.
6. Xác định package version nào được publish trong thời gian ảnh hưởng.
7. Kiểm tra signing request, provenance và builder identity.
8. Thu hồi signing credential hoặc cập nhật trust policy nếu cần.
9. Phát hành bản sửa từ môi trường và identity đã xác minh.
10. Thông báo consumer, registry và ecosystem security contact theo quy trình.
11. Kiểm tra các package khác dùng chung maintainer, token, runner hoặc namespace.
12. Khôi phục quyền với least privilege và thêm backup maintainer.
13. Thực hiện post-incident review và cập nhật detection.

Chỉ reset mật khẩu không đủ nếu attacker đã tạo token, SSH key, OAuth app, publisher identity hoặc workflow mới. Cần rà soát mọi đường truy cập bền vững và artifact đã được phát hành.

## 26. Package quarantine, yanking và consumer notification

Khi một release bị nghi ngờ, maintainer cần phối hợp với registry và consumer để hạn chế tải mới và xử lý artifact đã được sử dụng.

Các hành động có thể gồm:

- Mark version deprecated hoặc yanked theo khả năng ecosystem.
- Block/quarantine package version trong registry proxy.
- Revoke publisher token và signer trust.
- Phát hành version sạch với source và provenance mới.
- Cập nhật advisory nêu affected version và fixed version.
- Thông báo consumer và cung cấp hướng dẫn nâng cấp.
- Theo dõi package mirror/cache và artifact repository downstream.
- Xác định liệu package đã được vendored hoặc đóng gói vào container.

Yank/unpublish có thể không xóa bản sao đã tải, cache hoặc lockfile. Incident response cần xác định consumer bị ảnh hưởng và yêu cầu rebuild/redeploy nếu cần.

## 27. Succession, continuity và emergency release

Maintainer có thể vắng mặt khi xảy ra lỗ hổng nghiêm trọng hoặc outage. Quy trình emergency cần cho phép phát hành bản sửa kịp thời mà vẫn có accountability.

Biện pháp:

- Có backup maintainer với quyền đã xác minh.
- Duy trì security contact và escalation path.
- Tài liệu hóa release process và signer recovery.
- Có quy trình emergency approval và ghi lý do.
- Dùng dual control cho key recovery hoặc namespace transfer.
- Không chia sẻ account cá nhân để thay người vắng mặt.
- Sau emergency release, thực hiện review độc lập và đối chiếu artifact.
- Thu hồi quyền tạm và credential được tạo trong sự cố.

## 28. Maintainer policy và governance

Chính sách maintainer nên xác định trách nhiệm, điều kiện cấp quyền và cách xử lý thay đổi nhạy cảm. Policy cần đủ rõ để maintainer biết hành động nào cần review hoặc approval.

Các nội dung nên có:

- Tiêu chí trở thành maintainer và cách xác minh identity.
- Vai trò, scope và quyền mặc định.
- MFA và endpoint requirements.
- Quy trình review/merge/release.
- Quy tắc token, signing key và secret handling.
- Cách quản lý contributor và automation.
- Security advisory và disclosure.
- Package transfer, succession và decommission.
- Incident response và consumer notification.
- Access review, audit retention và exception.

### Review định kỳ

- Kiểm tra maintainer còn hoạt động và còn cần quyền không.
- Xác minh backup contact và succession.
- Review publisher/token/SSH key và last-used.
- Kiểm tra branch protection và workflow permission.
- Đối chiếu package owner ở source control với registry.
- Kiểm tra signer policy và provenance verification.
- Đóng ngoại lệ đã hết hạn.

## 29. Controlled validation và kiểm thử

Kiểm thử chỉ thực hiện trên repository, package namespace, registry account, CI workflow và identity được phê duyệt. Dùng package thử nghiệm vô hại và registry sandbox. Không thử chiếm tài khoản maintainer thật, publish package độc hại lên public registry hoặc làm gián đoạn release production.

Các bước xác minh:

1. Đối chiếu maintainer list với repository, registry và IdP.
2. Xác minh MFA, recovery và session policy cho account có quyền publish.
3. Kiểm tra role separation giữa reviewer, merger, publisher và registry admin.
4. Xác minh branch protection, CODEOWNERS và required review.
5. Kiểm tra token scope, expiry, owner và last-used.
6. Xác minh CI publish identity không dùng credential cá nhân nếu có thể.
7. Kiểm tra release workflow chạy từ protected source và runner phù hợp.
8. Xác minh signing key nằm ngoài runner và signer policy giới hạn.
9. Kiểm tra provenance/attestation gắn với artifact digest.
10. Dùng package thử nghiệm để xác minh publish, immutable version và audit.
11. Kiểm tra notification khi thêm publisher, đổi MFA hoặc transfer ownership.
12. Xác minh backup maintainer và emergency release workflow.
13. Kiểm tra quy trình revoke token/session và quarantine release.
14. Đối chiếu consumer notification và hướng dẫn xử lý version bị ảnh hưởng.

### Tiêu chí hoàn tất

- Mọi package có owner và backup contact.
- Maintainer identity được xác minh và bảo vệ bằng MFA mạnh.
- Quyền source, review, publish và registry admin được phân tách hợp lý.
- Token và key có scope, owner, expiry và rotation/revoke process.
- Release chỉ xuất phát từ source và workflow được bảo vệ.
- Artifact có digest, signature/provenance theo policy.
- Audit bao phủ account, permission, release và package ownership change.
- Có quy trình incident response, quarantine và consumer notification.

## 30. Lỗi quản lý thường gặp

| Lỗi | Rủi ro | Biện pháp |
|---|---|---|
| Một account có quyền admin ở repository, registry và signer | Account takeover tạo release độc hại | Tách quyền và dùng signer service |
| Maintainer không bật MFA mạnh | Phishing/credential theft | Passkey/security key và conditional access |
| Token publish dài hạn, scope rộng | Credential bị lạm dụng lâu dài | Token ngắn hạn hoặc trusted publishing |
| Không có backup maintainer | Không thể vá hoặc phản ứng khi owner vắng mặt | Succession và backup role |
| Review và publish do cùng một identity không có kiểm soát | Thay đổi không được kiểm tra độc lập | Separation of duties hoặc approval bổ sung |
| Branch protection có thể bypass không audit | Merge trái phép vào release branch | Hạn chế bypass và immutable audit |
| Registry owner không khớp repository owner | Quyền publish còn sót hoặc bị takeover | Đối chiếu source/registry ownership |
| Release thủ công từ workstation | Khó tái lập và dễ lộ credential | Protected CI release và provenance |
| Signing key nằm trong runner | Runner compromise có thể ký package độc hại | KMS/HSM/external signer |
| Ownership transfer không xác minh | Package takeover | Multi-channel verification và audit |
| Không theo dõi package version bị compromise | Consumer tiếp tục tải artifact độc hại | Quarantine/yank và notification |
| Security contact không hoạt động | Lỗ hổng không được xử lý kịp | Backup contact và escalation |

## 31. Ưu tiên rủi ro

Đánh giá dựa trên quyền của maintainer, mức độ phổ biến/quan trọng của package, khả năng phát hành, độ mạnh của quy trình và số consumer có thể bị ảnh hưởng.

| Tình huống | Tác động tiềm tàng | Ưu tiên |
|---|---|---|
| Tài khoản publisher của package được dùng rộng bị chiếm | Phát hành mã độc tới nhiều consumer | Rất cao |
| Token publish dài hạn có quyền toàn namespace | Chiếm quyền phát hành nhiều package | Rất cao |
| Maintainer có thể sửa source, workflow, ký và publish không review | Bỏ qua nhiều trust boundary | Rất cao |
| Signing key có thể đọc từ workstation/runner | Ký artifact độc hại sau compromise | Cao |
| Package không có backup maintainer hoặc security contact | Chậm vá và không xử lý incident | Cao |
| Ownership transfer hoặc publisher change không có alert | Takeover khó phát hiện | Cao |
| Maintainer chỉ có quyền review, không có publish | Blast radius thấp hơn nhưng vẫn cần bảo vệ account | Theo dõi |
| Package ít được dùng, có owner và release process rõ | Rủi ro phụ thuộc exposure và consumer | Theo dõi |

Không xếp hạng chỉ dựa trên số maintainer hoặc lượt tải. Cần xem quyền thực tế, package namespace, khả năng ký/phát hành và artifact mà consumer tin cậy.

## 32. Quản lý thay đổi và vòng đời maintainer

Quyền maintainer thay đổi khi có người mới, người rời dự án, package transfer, đổi registry hoặc thay release workflow. Mỗi thay đổi cần cập nhật inventory và xác minh credential cũ.

| Giai đoạn | Việc cần làm |
|---|---|
| Onboarding | Xác minh identity, MFA, thiết bị và nhiệm vụ |
| Cấp quyền | Gán role tối thiểu theo package/repository |
| Review | Kiểm tra quyền merge, publish, signer và registry |
| Release | Dùng protected workflow, approval và provenance |
| Access review | Kiểm tra member, token, key và last-used |
| Thay đổi vai trò | Thu hẹp hoặc chuyển quyền, rotate credential liên quan |
| Offboarding | Revoke session, token, SSH key, OAuth grant và registry role |
| Transfer | Xác minh owner mới, backup maintainer và consumer communication |
| Incident | Quarantine release, revoke credential và khôi phục trust |

Không chỉ xóa user khỏi repository. Cần kiểm tra registry, organization, IdP, CI secret, signing service, domain/email và integration để thu hồi mọi quyền còn lại.

## 33. Ví dụ áp dụng: bảo vệ maintainer của package phổ biến

Một nhóm duy trì thư viện mã nguồn mở được nhiều ứng dụng sử dụng. Ba maintainer có quyền merge; một trong số đó giữ token publish dài hạn trên workstation. Release được tạo thủ công từ máy cá nhân, signing key nằm trong home directory và registry cho phép thêm publisher mà không có approval thứ hai.

Một maintainer nhận email giả danh registry support, đăng nhập vào trang phishing và để lộ session. Attacker thêm publisher mới, tạo release có thay đổi trong install script và publish package. Một số consumer tự động cập nhật phiên bản mới.

Nhóm phản ứng:

1. Tạm dừng publish và quarantine version bị nghi ngờ.
2. Revoke session, token, SSH key và OAuth grant của account bị chiếm.
3. Kiểm tra publisher list, release history, workflow và signing event.
4. Xác định artifact digest, thời điểm publish và consumer có thể bị ảnh hưởng.
5. Phát hành advisory và thông báo consumer theo quy trình.
6. Tạo release sạch từ commit đã review trên runner ephemeral.
7. Chuyển signing sang external signer và publish bằng trusted CI identity.
8. Thêm backup maintainer và required approval cho publisher change.

Nhóm thiết kế lại:

| Thành phần | Trước đây | Sau khi gia cố |
|---|---|---|
| Maintainer login | Password và MFA chưa đồng nhất | SSO/MFA phishing-resistant |
| Publisher | Token cá nhân dài hạn | CI identity ngắn hạn, package scope |
| Release | Manual từ workstation | Protected release workflow |
| Review | Một maintainer có thể tự merge | Required review độc lập |
| Signing | Private key trên workstation | External signer với policy |
| Registry owner | Thay đổi không có approval thứ hai | Dual control và audit |
| Backup | Không có người dự phòng | Backup maintainer được kiểm tra |
| Incident | Liên hệ qua email cá nhân | Security contact và escalation rõ |

Kiểm thử sau thay đổi xác minh contributor không thể publish, maintainer chỉ publish package được giao, release workflow chỉ chạy từ protected tag, signer từ chối artifact không có provenance hợp lệ và publisher transfer tạo alert. Nhóm cũng diễn tập revoke token và quarantine release bằng package thử nghiệm.

Ví dụ cho thấy maintainer không chỉ là người viết code. Họ kiểm soát một phần trust chain từ source tới artifact, nên identity, release process và continuity đều cần được bảo vệ.

## 34. Chỉ số theo dõi

Các chỉ số hữu ích:

- Số package có owner và backup maintainer.
- Tỷ lệ maintainer có MFA phishing-resistant.
- Số account có quyền owner/admin hoặc publish rộng.
- Số token publish dài hạn, không owner hoặc quá hạn.
- Tỷ lệ release qua protected CI workflow.
- Tỷ lệ artifact release có signature/provenance hợp lệ.
- Số publisher/owner/registry permission change.
- Số release ngoài workflow hoặc ngoài lịch sử.
- Số branch protection bypass và emergency merge.
- Thời gian revoke credential sau offboarding/incident.
- Thời gian phản hồi security report.
- Số package thiếu security contact hoặc succession plan.
- Số exception và credential sắp hết hạn.

Định nghĩa mẫu số và phạm vi package. Tỷ lệ MFA cao không đủ nếu publisher token vẫn dài hạn, signing key nằm trên runner hoặc một account có thể thay đổi mọi bước release.

## 35. Danh sách tự kiểm tra

Trước khi coi package maintainer đã được quản lý, hãy kiểm tra:

1. Mỗi package có owner, maintainer role và backup contact rõ ràng không?
2. Đã xác định quyền trên repository, registry, namespace, CI và signing service chưa?
3. Account maintainer có MFA phishing-resistant và recovery an toàn không?
4. Email, domain, IdP và thiết bị maintainer có được bảo vệ không?
5. Quyền review, merge, publish và registry admin có được phân tách hợp lý không?
6. Branch protection, CODEOWNERS và release tag có được bảo vệ không?
7. Token, SSH key và OAuth grant có owner, scope, expiry và revoke process không?
8. Release có chạy từ source đã review trên builder identity được tin cậy không?
9. Publish credential có ngắn hạn và chỉ cấp cho release job không?
10. Signing key có nằm ngoài workstation/runner và signer policy có giới hạn không?
11. Artifact có digest, provenance/attestation và signature được xác minh không?
12. Ownership transfer, publisher change và package delete có dual control/audit không?
13. Security advisory có contact, backup contact và disclosure workflow không?
14. Có succession plan và emergency release process không?
15. Monitoring có phát hiện account takeover, token creation, publisher change và release bất thường không?
16. Incident response có thể revoke credential, quarantine package và thông báo consumer không?

Nếu chưa thể trả lời, hãy ghi rõ package, repository, registry, maintainer, role, credential, release workflow, signer và người chịu trách nhiệm xác minh. Một package-maintainer inventory hữu ích phải cho biết ai có thể thay đổi source, ai có thể phát hành artifact, quyền đó được bảo vệ và kiểm toán ra sao, cũng như cách duy trì dự án và khôi phục niềm tin khi maintainer hoặc release pipeline bị compromise.
