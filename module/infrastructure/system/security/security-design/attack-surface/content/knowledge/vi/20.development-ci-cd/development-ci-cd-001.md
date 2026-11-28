# Source repository

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Xác định các thành phần của source repository và các điểm truy cập trong hệ thống quản lý mã nguồn.
- Lập bản đồ repository hosting, Git endpoint, branch, tag, fork, mirror, submodule, LFS và các tích hợp.
- Đánh giá rủi ro từ visibility, membership, token, SSH key, deploy key, service account và quyền quản trị.
- Thiết kế bảo vệ branch, tag, pull request/merge request và quy trình review.
- Nhận diện secret, dữ liệu nhạy cảm và mã độc có thể tồn tại trong lịch sử Git, object, release hoặc fork.
- Kiểm soát webhook, Git application, OAuth integration, bot, package và artifact liên kết với repository.
- Bảo vệ tính toàn vẹn của commit, tag, release và provenance của source.
- Giám sát truy cập, thay đổi quyền, force push, secret exposure và hoạt động bất thường.
- Kiểm tra source repository trong phạm vi được phê duyệt bằng phương pháp read-only và bằng chứng có thể kiểm chứng.

## 1. Source repository là gì?

**Source repository** là nơi lưu trữ, quản lý phiên bản và cộng tác trên mã nguồn cùng các tài nguyên liên quan tới phần mềm. Repository có thể nằm trên nền tảng cloud như GitHub, GitLab, Bitbucket hoặc Azure Repos, hay trên hệ thống Git server tự quản trị.

Một repository thường chứa:
- Source code, script, cấu hình và file build.
- Git history gồm commit, tree, blob, tag và ref.
- Branch phục vụ phát triển và phát hành.
- Pull request hoặc merge request cùng review discussion.
- File cấu hình build, test, lint và deployment.
- Dependency manifest, lockfile và package metadata.
- Documentation, issue, release note và attachment.
- CODEOWNERS, policy và cấu hình repository.
- Git submodule, Git LFS pointer và nội dung liên kết.
- Workflow CI/CD hoặc cấu hình tích hợp với hệ thống khác.

Repository không chỉ là thư mục chứa file hiện tại. Git history, fork, mirror, cache, clone cục bộ và artifact được tạo từ repository cũng có thể chứa dữ liệu nhạy cảm hoặc mã độc.

## 2. Vì sao source repository thuộc attack surface?

Source repository là gốc tin cậy của quá trình phát triển phần mềm. Người có quyền sửa source hoặc thay đổi quy trình review có thể ảnh hưởng tới phần mềm được build và phát hành.

Rủi ro không chỉ đến từ việc đọc mã nguồn. Một principal có quyền ghi có thể:
- Thay đổi logic ứng dụng hoặc thêm mã độc.
- Thay đổi dependency, lockfile hoặc build script.
- Sửa workflow để lấy secret hoặc thay artifact.
- Thay đổi branch protection hoặc CODEOWNERS.
- Xóa hoặc viết lại lịch sử để che giấu hoạt động.
- Thay tag hoặc release để trỏ tới commit khác.
- Thêm webhook, app hoặc deploy key có quyền rộng.
- Đưa dữ liệu nhạy cảm vào commit, issue, release hoặc package.
- Tạo đường đi từ fork hoặc submodule không tin cậy vào repository chính.

### 2.1. Các tài sản cần kiểm kê

- Repository và project/group/organization chứa repository.
- Git HTTPS/SSH endpoint và API.
- Branch, tag, release và protected ref.
- User, team, bot, service account và external collaborator.
- SSH key, personal access token, app token và deploy key.
- Pull request/merge request và approval rule.
- CODEOWNERS, branch rule và repository ruleset.
- Fork, mirror, archive và clone được quản lý.
- Submodule, Git LFS và dependency source.
- Webhook, Git App, OAuth app và integration.
- Package registry, release asset và build artifact.
- CI workflow, runner permission và deployment environment.
- Secret scanning, audit log và backup.

### 2.2. Inventory tối thiểu

| Trường | Nội dung |
|---|---|
| Repository ID | ID ổn định của repository |
| Name/URL | Tên và canonical URL |
| Platform | Git hosting hoặc self-hosted server |
| Owner | Organization, group, project và nhóm chịu trách nhiệm |
| Visibility | Private, internal hoặc public |
| Purpose/classification | Mục đích và mức nhạy cảm |
| Default branch | Branch mặc định |
| Protected refs | Branch/tag có rule bảo vệ |
| Members | User, team, bot và external collaborator |
| Write/admin access | Principal có quyền ghi hoặc quản trị |
| Authentication | SSO, MFA, SSH, token và app identity |
| Integrations | Webhook, app, bot và CI connection |
| Forks/mirrors | Fork, mirror và bản sao được quản lý |
| Secrets policy | Scanning, push protection và rotation |
| Integrity | Commit/tag signing và release provenance |
| Audit/backup | Log, retention và khả năng phục hồi |
| Review | Owner, evidence, exception và ngày rà soát |

Inventory cần liên kết repository với application, owner, deployment pipeline, package registry và production service sử dụng source đó.

## 3. Kiến trúc và ranh giới tin cậy

Một luồng source điển hình bắt đầu từ developer workstation, đi qua Git hosting và review, sau đó được CI system checkout, build, test và tạo artifact.

~~~mermaid
flowchart LR
    A[Developer workstation] --> B[SSH / HTTPS identity]
    B --> C[Git hosting and repository]
    C --> D[Branch and tag policy]
    D --> E[Pull request review]
    E --> F[Protected merge]
    F --> G[CI checkout and build]
    G --> H[Artifact / package registry]
    H --> I[Release and deployment]
    C --> J[Webhooks / Git Apps]
    C --> K[Forks / mirrors / LFS]
    C --> L[Audit and backup]
~~~

Sơ đồ là mô hình khái niệm. Có tổ chức dùng self-hosted Git, mirror nhiều region, merge queue hoặc build service riêng. Cần xác định đâu là source of truth và nơi nào có quyền thay đổi source hoặc release.

### 3.1. Ranh giới tin cậy

- Developer workstation và credential lưu trên máy.
- Git hosting UI, API, SSH và HTTPS endpoint.
- Repository chính và branch/tag được bảo vệ.
- Fork của nhân viên, đối tác hoặc public contributor.
- Pull request từ branch hoặc repository không tin cậy.
- Bot, app, webhook và integration.
- CI runner, build service và deployment environment.
- Package registry và artifact store.
- Mirror, backup, clone và Git LFS storage.
- Organization identity provider và audit system.

### 3.2. Câu hỏi lập bản đồ

- Repository nào là source of truth?
- Ai có quyền đọc, ghi, merge và admin?
- Branch hoặc tag nào có thể phát hành production?
- Có fork public hoặc mirror bên ngoài không?
- Pull request từ fork có chạy workflow nào?
- App hoặc bot nào có quyền truy cập repository?
- Secret có thể được workflow đọc trong ngữ cảnh nào?
- Submodule và dependency lấy từ nguồn nào?
- Release artifact có liên kết tới commit cụ thể không?
- Audit log được giữ ở đâu và ai có thể xóa?

## 4. Repository hosting và visibility

Visibility xác định ai có thể khám phá hoặc truy cập repository. Tên gọi và semantics khác nhau giữa nền tảng.

Các mức phổ biến:
- **Private:** chỉ principal được cấp quyền mới truy cập.
- **Internal:** người dùng thuộc enterprise hoặc organization có thể truy cập theo policy.
- **Public:** mọi người có thể xem nội dung công khai.

### 4.1. Public repository

Public repository có thể là chủ đích cho open source, SDK hoặc tài liệu. Cần review nội dung hiện tại và toàn bộ history trước khi public.

Rủi ro:
- Secret hoặc dữ liệu nội bộ bị công khai.
- Internal hostname, topology và endpoint bị lộ.
- File cấu hình hoặc sample chứa dữ liệu thật.
- Issue, discussion, release asset hoặc package để lộ thông tin khác source.
- Contributor không tin cậy gửi pull request có nội dung độc hại.

### 4.2. Private không đồng nghĩa an toàn

Private repository vẫn có thể bị lộ qua:
- Token hoặc SSH key bị đánh cắp.
- External collaborator không còn cần quyền.
- App cài đặt với quyền quá rộng.
- Fork private được giữ sau khi nhân viên rời tổ chức.
- Mirror hoặc backup không có access control tương đương.
- Download archive, clone hoặc artifact được lưu ở nơi khác.

### 4.3. Internal visibility

Internal repository có thể hữu ích cho chia sẻ trong enterprise, nhưng không nên mặc định mọi nhân viên đều cần quyền đọc. Phân loại source theo độ nhạy cảm, intellectual property và khả năng chứa secret.

### 4.4. Thay đổi visibility

Chuyển private thành public là thay đổi có tác động lớn. Trước khi thay đổi:
- Quét file hiện tại và toàn bộ history.
- Kiểm tra issue, discussion, release, package và attachment.
- Xác nhận license, owner và quyền công bố.
- Xem xét fork, mirror và artifact liên quan.
- Có approval và audit.
- Kiểm tra lại sau khi thay đổi.

## 5. Identity và quyền truy cập repository

Repository access cần được cấp theo vai trò và nhiệm vụ thực tế. Tên role khác nhau theo nền tảng, nhưng thường có các nhóm quyền đọc, triage, ghi, maintain và admin.

### 5.1. Human identity

Mỗi developer và operator dùng danh tính cá nhân gắn với identity provider của tổ chức. Tránh tài khoản dùng chung vì không thể truy vết hành động đáng tin cậy.

### 5.2. Team và group

Ưu tiên cấp quyền qua team/group có owner và quy trình lifecycle. Rà soát thành viên khi đổi nhóm, đổi dự án hoặc nghỉ việc.

### 5.3. External collaborator

Đối tác, contractor và contributor bên ngoài cần:
- Owner nội bộ.
- Repository và permission cụ thể.
- Thời hạn truy cập hoặc lịch review.
- MFA/SSO theo policy.
- Quy trình thu hồi khi hợp đồng kết thúc.

### 5.4. Bot và machine identity

Bot, service account và automation cần danh tính riêng, mục đích rõ và credential có thể rotation. Không dùng tài khoản cá nhân của developer cho automation dài hạn.

### 5.5. Quyền admin

Admin có thể thay đổi visibility, member, branch rule, webhook, app, secret và repository setting. Giới hạn số admin, dùng privileged access workflow và audit thay đổi.

### 5.6. Least privilege

Tách các quyền:
- Read source.
- Push branch.
- Approve review.
- Merge protected branch.
- Create/release tag.
- Manage webhook/app.
- Manage secrets and environments.
- Change repository settings.
- Delete hoặc transfer repository.

Không cấp quyền admin chỉ vì người dùng cần merge code hoặc xem CI status.

## 6. Authentication: SSO, MFA, SSH và HTTPS

Git hosting thường hỗ trợ nhiều phương thức authentication.

### 6.1. SSO và MFA

Dùng SSO qua identity provider và yêu cầu MFA theo policy. Với enterprise, đồng bộ provisioning/deprovisioning và kiểm soát session. Xác minh cả tài khoản local hoặc account recovery path không bị bỏ qua SSO.

### 6.2. SSH key

SSH key cho phép developer hoặc automation xác thực Git operation. Cần:
- Dùng key riêng theo thiết bị hoặc workload.
- Ưu tiên key algorithm và độ dài được tổ chức phê duyệt.
- Bảo vệ private key bằng OS keystore hoặc hardware-backed key khi phù hợp.
- Không chia sẻ private key.
- Thu hồi key khi mất thiết bị hoặc đổi vai trò.
- Theo dõi key không sử dụng và key không rõ owner.

### 6.3. HTTPS token

Personal access token (PAT), OAuth token hoặc app token có thể cấp quyền qua HTTPS/API. Giới hạn scope, repository selection, expiry và owner. Ưu tiên token ngắn hạn hoặc token do app cấp khi nền tảng hỗ trợ.

### 6.4. Credential helper

Credential helper có thể lưu token trong OS keychain hoặc secret store. Tránh lưu token dạng plaintext trong file cấu hình, script, terminal history hoặc log.

### 6.5. SSH agent forwarding

Agent forwarding tiện cho truy cập nhiều máy nhưng có thể cho host trung gian sử dụng agent trong thời gian kết nối. Chỉ bật khi cần, tin cậy host trung gian và giới hạn session.

### 6.6. Token rotation và revocation

Khi token nghi bị lộ:
- Thu hồi token.
- Xác định repository và API scope.
- Kiểm tra audit log và operation history.
- Xoay secret downstream nếu token đã truy cập chúng.
- Tạo token mới với scope nhỏ và expiry rõ.
- Xác minh automation không còn dùng token cũ.

## 7. Personal access token, deploy key và app permission

### 7.1. Personal access token

PAT gắn với user và có thể kế thừa quyền của user trong phạm vi scope. Token rộng hoặc tồn tại lâu làm tăng blast radius khi bị lộ.

Dùng fine-grained token nếu nền tảng hỗ trợ; giới hạn repository, permission và expiry. Không lưu PAT trong source hoặc workflow file.

### 7.2. Deploy key

Deploy key thường gắn với một repository và được dùng để clone hoặc push từ automation. Kiểm tra:
- Read-only hay read/write.
- Repository được gắn.
- Owner và mục đích.
- Private key được lưu ở đâu.
- Có thể rotation và revoke không.
- Key có được dùng chung giữa nhiều project không.

Không cấp write access nếu job chỉ cần checkout source.

### 7.3. Git App và OAuth App

App có thể được cài ở cấp organization hoặc repository và yêu cầu quyền đọc/ghi. Review requested permissions, installed repositories, webhook subscriptions, token expiry và app owner.

Gỡ app không còn owner hoặc không còn use case. Kiểm tra quyền thực tế sau khi thay đổi.

### 7.4. Machine user

Nếu nền tảng yêu cầu machine user, dùng identity chuyên biệt, owner rõ, MFA/SSO theo khả năng và credential rotation. Không để tài khoản machine có quyền admin toàn organization nếu chỉ cần một repository.

### 7.5. Permission review

Rà soát quyền định kỳ và sau sự kiện:
- Nhân viên rời tổ chức.
- Đổi team hoặc project.
- Đối tác kết thúc hợp đồng.
- App hoặc bot bị thay thế.
- Token không còn hoạt động.
- Repository chuyển owner hoặc visibility.

## 8. Branch, tag và protected refs

Branch và tag là các tham chiếu tới commit. Một branch hoặc tag có thể quyết định source được build và phát hành.

### 8.1. Default branch

Bảo vệ default branch bằng review, status check và hạn chế force push/deletion. Không cho phép direct push nếu quy trình yêu cầu pull request.

### 8.2. Protected branch và ruleset

Các rule thường gặp:
- Require pull request/merge request.
- Require approval từ reviewer đủ điều kiện.
- Require status checks.
- Dismiss stale approvals khi code thay đổi.
- Require review từ CODEOWNERS.
- Require signed commits nếu policy yêu cầu.
- Block force push và branch deletion.
- Restrict who can push hoặc merge.
- Require linear history hoặc merge queue nếu phù hợp.

Cần kiểm tra rule có thực sự áp dụng cho branch quan trọng và có bypass principal nào.

### 8.3. Tag protection

Release tag có thể được dùng để build artifact production. Bảo vệ tag pattern, hạn chế tạo/xóa/di chuyển tag và ghi lại release source commit.

### 8.4. Force push

Force push có thể viết lại branch history và làm mất dấu vết review hoặc thay đổi source đã được phê duyệt. Chỉ cho phép ngoại lệ có owner, lý do và audit.

### 8.5. Branch deletion

Không xóa branch release hoặc branch đang được dùng làm evidence trước khi xác nhận retention và traceability. Branch feature có thể được dọn sau merge theo policy.

### 8.6. Bypass list

Admin hoặc bot có thể bypass branch rule tùy nền tảng. Bypass cần rất hạn chế, có audit và review. Rule không có ý nghĩa nếu quá nhiều principal có thể bỏ qua.

## 9. Pull request, merge request và code review

Pull request/merge request là ranh giới đưa thay đổi từ contributor vào repository chính.

Rủi ro:
- Reviewer phê duyệt nhưng code thay đổi sau đó.
- Self-approval hoặc reviewer không độc lập.
- CODEOWNERS thiếu path quan trọng.
- Bot tự approve hoặc merge ngoài policy.
- Pull request từ fork kích hoạt workflow có quyền cao.
- Diff lớn, binary hoặc generated file che giấu thay đổi.
- Review bỏ sót dependency hoặc workflow modification.

### 9.1. Review độc lập

Yêu cầu reviewer phù hợp với vùng code. Tách author khỏi approver cho thay đổi nhạy cảm. Với quyền đặc biệt, deployment, authentication hoặc cryptography, yêu cầu owner chuyên môn.

### 9.2. Stale approval

Khi commit mới được push sau approval, approval cũ có thể không còn đại diện cho code cuối cùng. Cấu hình dismiss stale approval hoặc yêu cầu re-approval.

### 9.3. CODEOWNERS

CODEOWNERS xác định owner theo path để hỗ trợ review. Bảo vệ chính file CODEOWNERS và kiểm tra rule match theo thứ tự nền tảng. Không để contributor tự loại bỏ owner khỏi path nhạy cảm mà không có review độc lập.

Ví dụ nội dung CODEOWNERS:

~~~text
# Example ownership rules
* @platform-maintainers
/security/ @security-team
/.github/ @developer-platform
/deploy/ @release-engineering
~~~

Tên team trong ví dụ chỉ minh họa. Cần dùng cú pháp và team slug phù hợp với Git hosting thực tế.

### 9.4. Status check

Status check cần gắn với commit cụ thể và nguồn đáng tin. Kiểm tra check name, provider, branch context và cách xử lý check bị bỏ qua hoặc không chạy.

### 9.5. Review workflow và generated code

Review file workflow, dependency manifest, lockfile, build script, Dockerfile, Terraform, policy và code generation. Các file này có thể thay đổi quyền hoặc hành vi của pipeline mà không làm thay đổi business code.

## 10. Git object model và lịch sử source

Git lưu dữ liệu dưới dạng object:
- **Blob:** nội dung file.
- **Tree:** cấu trúc thư mục và tham chiếu tới blob/tree.
- **Commit:** snapshot tree cùng metadata và parent commit.
- **Tag:** tham chiếu có thể chứa metadata hoặc chữ ký.
- **Ref:** tên trỏ tới commit như branch hoặc tag.

Git history không phải bản sao lưu bất biến tuyệt đối. Branch có thể bị force push, tag có thể bị di chuyển và object không còn được tham chiếu có thể được dọn theo garbage collection.

### 10.1. Secret trong history

Xóa file secret khỏi branch hiện tại không xóa blob khỏi các commit cũ. Secret có thể vẫn nằm trong:
- Commit cũ.
- Branch hoặc tag khác.
- Reflog hoặc dangling object.
- Fork và mirror.
- Clone cục bộ.
- Pull request diff hoặc cache.
- CI log và artifact.

Nếu secret đã được commit, phải coi secret có khả năng bị lộ: revoke/rotate trước, sau đó mới xử lý history và bản sao theo incident procedure.

### 10.2. History rewrite

Rebase, filter-repo hoặc force push có thể loại bỏ nội dung khỏi lịch sử đang tham chiếu, nhưng không bảo đảm xóa mọi bản sao bên ngoài. Cần xác định fork, clone, cache, backup, artifact và retention.

### 10.3. Commit metadata

Commit author, committer, email, timestamp và message có thể tiết lộ thông tin cá nhân hoặc cấu trúc nội bộ. Kiểm tra email policy, tên nội bộ và dữ liệu không nên công khai.

### 10.4. Dangling object

Git object có thể không còn được branch hoặc tag tham chiếu nhưng vẫn tồn tại trong object database. Điều tra history cần hiểu object lifecycle và không giả định object không được tham chiếu đã bị xóa.

## 11. Secret scanning và bảo vệ dữ liệu trong source

Secret thường xuất hiện do developer vô tình commit file cấu hình hoặc log. Ví dụ:
- API key, cloud access key và PAT.
- Private key, certificate private material.
- Database password và connection string.
- Signing key và deployment credential.
- OAuth client secret, webhook secret và token.
- Test data chứa thông tin cá nhân.
- Backup, dump, log hoặc file export.

### 11.1. Phòng ngừa

- Dùng secret manager và environment injection.
- Cung cấp sample config không chứa credential thật.
- Dùng .gitignore cho file local.
- Bật secret scanning và push protection nếu có.
- Thêm pre-commit hoặc pre-push check như lớp hỗ trợ.
- Review file mới, binary và generated output.
- Dùng credential riêng cho development và production.

### 11.2. .gitignore không phải biện pháp xóa dữ liệu

.gitignore chỉ ảnh hưởng file chưa được track hoặc được xử lý theo trạng thái phù hợp. Nó không tự loại file đã commit khỏi history. Cần xác minh file có đang được Git track không.

### 11.3. Secret scanning

Quét cả working tree, commit history, branch, tag và nội dung liên quan theo phạm vi công cụ hỗ trợ. Cấu hình redact output để scanner không in secret đầy đủ vào CI log.

### 11.4. Push protection

Push protection có thể chặn một số secret đã nhận diện trước khi chúng được đưa vào repository. Exception cần approval, lý do và audit; không tạo allowlist rộng để bỏ qua kiểm tra.

### 11.5. Phản ứng khi phát hiện secret

1. Xác định loại secret, owner và hệ thống đích.
2. Thu hồi hoặc rotate secret ngay theo mức độ rủi ro.
3. Xác định commit, branch, tag, fork và thời gian exposure.
4. Kiểm tra audit log và sử dụng credential.
5. Xử lý history và bản sao theo quy trình.
6. Xoay credential downstream nếu cần.
7. Bổ sung scanning, push protection và training.

Không chỉ xóa dòng secret hoặc rewrite history rồi coi sự cố đã kết thúc.

## 12. File cấu hình, build script và developer tooling

Source repository thường chứa file có thể thay đổi cách code được build hoặc thực thi.

Các vị trí cần review:
- Dockerfile và container build context.
- Makefile, shell script và build wrapper.
- Maven/Gradle/npm/pnpm/yarn configuration.
- GitHub Actions, GitLab CI hoặc pipeline definition.
- Terraform, Helm chart và Kubernetes manifest.
- .gitconfig, .gitattributes và .gitmodules.
- Editor config, devcontainer và task runner.
- Package manager hook và lifecycle script.
- Test fixture, migration và database seed.

### 12.1. Build script

Build script có thể thực thi lệnh trên developer workstation hoặc CI runner. Review command, downloaded tool, plugin, shell expansion, network fetch và permission.

### 12.2. Package lifecycle script

Một số package manager chạy script khi install/build. Dependency hoặc script bị thay đổi có thể thực thi code trong môi trường có credential. Pin dependency và review script có quyền cao.

### 12.3. Developer environment

Devcontainer, IDE task, plugin manifest hoặc bootstrap script có thể chạy lệnh tự động. Không chạy cấu hình từ repository không tin cậy trên máy có credential production.

### 12.4. Git hooks

Git hook phía client thường không tự được chuyển qua clone theo cách thông thường, nhưng template, core.hooksPath hoặc tooling có thể cài hook. Self-hosted server có thể có server-side hook. Review nguồn hook và không chạy script chưa tin cậy.

## 13. Fork, mirror và clone

Fork và mirror tạo thêm bản sao source, đôi khi nằm ngoài quyền kiểm soát của owner repository gốc.

### 13.1. Fork

Fork có thể thuộc user, organization hoặc namespace khác. Rủi ro gồm:
- Source private bị copy sang nơi có policy yếu hơn.
- Fork còn tồn tại sau khi user rời tổ chức.
- Pull request từ fork chứa code hoặc workflow không tin cậy.
- Secret được thêm vào fork và không được quét.
- Fork đồng bộ chậm, chứa code hoặc dependency lỗi thời.

### 13.2. Mirror

Mirror phục vụ availability, migration hoặc CI. Cần bảo vệ credential đồng bộ, destination permission, sync direction và lịch cập nhật. Tránh mirror có quyền ghi ngược vào source of truth ngoài quy trình.

### 13.3. Clone cục bộ

Clone có thể chứa toàn bộ Git history và object. Máy developer cần disk encryption, screen lock, endpoint protection và quy trình xóa khi thiết bị thanh lý hoặc mất.

### 13.4. Archive và bundle

Git archive, bundle và source zip có thể chứa source hoặc metadata cần bảo vệ. Kiểm soát nơi lưu, thời hạn và quyền chia sẻ.

### 13.5. Xóa repository và fork

Xóa repository gốc không bảo đảm xóa mọi fork, clone, package, artifact hoặc cache. Cần quy trình offboarding và data lifecycle cho từng bản sao.

## 14. Git submodule và external source reference

Submodule cho phép repository tham chiếu tới một repository khác tại commit cụ thể. File .gitmodules chứa URL và path.

Rủi ro:
- Submodule URL trỏ tới repository không còn được kiểm soát.
- Contributor thay URL sang nguồn độc hại.
- Credential của parent repository bị dùng cho submodule.
- CI checkout submodule tự động từ mạng không tin cậy.
- Submodule trỏ tới commit không được review hoặc không tồn tại.
- Recursive submodule làm mở rộng dependency graph.

Biện pháp:
- Allowlist host và repository nguồn.
- Review thay đổi .gitmodules.
- Pin commit cụ thể và xác minh owner.
- Hạn chế credential được dùng khi checkout.
- Không tự động cấp token rộng cho submodule ngoài tổ chức.
- Kiểm tra recursive submodule và dependency provenance.

## 15. Git LFS và file lớn

Git Large File Storage (LFS) lưu pointer trong Git repository và nội dung file ở LFS server hoặc object storage.

Rủi ro:
- File nhị phân lớn không được quét như source text.
- LFS endpoint có policy truy cập khác Git host.
- Credential LFS bị lộ hoặc dùng chung.
- File cũ còn tồn tại sau khi pointer bị xóa.
- Artifact chứa model, dataset, certificate hoặc dump nhạy cảm.
- Clone có thể tải file lớn gây resource exhaustion.

Cần:
- Kiểm soát LFS endpoint và authentication.
- Quét file theo loại và classification.
- Giới hạn size, quota và retention.
- Rà soát file pointer cùng object thực.
- Bảo vệ LFS storage và backup.
- Xác minh xóa dữ liệu theo policy, không chỉ xóa pointer.

## 16. Webhook và repository integration

Webhook gửi event repository tới dịch vụ bên ngoài. Git App hoặc OAuth integration có thể đọc, ghi hoặc quản lý repository qua API.

Rủi ro:
- Webhook URL trỏ tới endpoint không còn owner.
- Secret webhook yếu hoặc không được xác minh.
- Event giả mạo hoặc replay.
- App có quyền rộng hơn use case.
- Token integration không rotation.
- Payload webhook chứa source metadata hoặc branch name nhạy cảm.
- Endpoint nhận webhook bị SSRF hoặc injection.
- Bot có quyền merge hoặc thay đổi branch rule.

### 16.1. Bảo vệ webhook

- Dùng HTTPS.
- Xác minh signature/HMAC theo cơ chế nền tảng.
- Dùng secret riêng, đủ mạnh và rotation.
- Kiểm tra timestamp/event ID và chống replay nếu hỗ trợ.
- Xác thực nguồn theo cơ chế đáng tin cậy của nền tảng.
- Chỉ subscribe event cần thiết.
- Giới hạn egress và destination.
- Không tin payload trước khi xác minh chữ ký.

### 16.2. App permission

Review app installation, repository selection, requested permissions, token lifecycle và webhook subscriptions. Ưu tiên quyền chỉ đọc khi integration không cần ghi.

### 16.3. OAuth integration

Giới hạn scope, redirect URI và token lifetime. Kiểm tra refresh token, consent, app owner và quy trình revoke.

### 16.4. Bot và automation

Bot có thể tạo PR, label, comment hoặc merge. Hạn chế quyền, giới hạn branch và kiểm soát nguồn event kích hoạt bot. Không để bot chạy command từ comment không tin cậy với quyền cao.

## 17. Package registry, release asset và artifact liên kết

Repository có thể liên kết tới package registry hoặc release asset. Source và artifact cần truy vết hai chiều.

Cần kiểm tra:
- Ai có quyền publish package.
- Package name/namespace và ownership.
- Tag/version có thể bị ghi đè không.
- Release asset có hash và provenance không.
- Package public/private có đúng classification không.
- Dependency registry mirror có trust policy không.
- Artifact có chứa secret, debug symbol hoặc source map không.
- Xóa repository có ảnh hưởng package lifecycle không.

### 17.1. Package namespace

Chiếm lại package name hoặc namespace sau khi xóa/đổi tên repository có thể tạo rủi ro dependency confusion hoặc package substitution. Kiểm soát namespace ownership và quy trình decommission.

### 17.2. Immutable release

Với release production, lưu commit SHA, tag, artifact digest và build provenance. Không chỉ dựa vào tag có thể di chuyển.

### 17.3. Artifact retention

Artifact có thể chứa source map, binary, debug file, build log hoặc test data. Áp dụng classification, access control, retention và deletion policy.

## 18. Commit signing, tag signing và source integrity

Chữ ký giúp xác minh nội dung commit/tag được ký bởi key hoặc identity tương ứng. Chữ ký không chứng minh code an toàn hoặc người ký có quyền phê duyệt thay đổi.

### 18.1. Signed commit

Có thể dùng GPG, SSH signing hoặc cơ chế nền tảng hỗ trợ. Xác minh:
- Key thuộc đúng developer hoặc automation identity.
- Key được bảo vệ và có lifecycle.
- Signing policy được enforce trên protected branch nếu cần.
- Revocation và rotation được xử lý.
- Bot signing key không bị chia sẻ.

### 18.2. Signed tag

Tag phát hành có thể được ký để xác minh release reference. Bảo vệ quyền tạo tag và kiểm tra signature trước khi build/deploy.

### 18.3. Verified badge không phải approval

Verified signature chỉ xác minh quan hệ key/identity theo trust configuration. Cần review độc lập, status checks và release approval riêng.

### 18.4. Source provenance

Lưu metadata liên kết:
- Repository canonical URL.
- Commit SHA.
- Tag và signature.
- Builder identity.
- Build workflow/version.
- Dependency/materials.
- Artifact digest.
- Attestation/provenance.

## 19. CI workflow và source trust boundary

Workflow CI thường được lưu cùng repository. Thay đổi workflow có thể thay đổi quyền mà code nhận được trong quá trình build.

Rủi ro:
- Pull request từ fork kích hoạt workflow.
- Workflow dùng token có quyền write rộng.
- Secret được cấp cho job không cần.
- Action/plugin được tham chiếu bằng tag mutable.
- Script tải tool từ URL không xác minh.
- Workflow có thể sửa branch, release hoặc package.
- Self-hosted runner giữ credential sau job.
- Cache hoặc artifact dùng chung giữa trust domain khác nhau.

### 19.1. Fork pull request

Không cấp secret production hoặc write token cho code không tin cậy từ fork. Tách validation job không cần secret khỏi deployment/release job. Review sự khác biệt giữa các trigger event theo nền tảng.

### 19.2. Workflow permission

Cấp quyền token tối thiểu theo job. Read-only checkout nên là mặc định khi không cần ghi. Tách quyền package publish, release và deployment.

### 19.3. Pin action và dependency

Pin action/plugin quan trọng theo immutable commit hoặc digest khi nền tảng hỗ trợ. Review source, publisher, permission và update process.

### 19.4. Environment protection

Production environment cần approval, branch/tag restriction, secret scope và audit. Không để workflow từ branch không tin cậy triển khai production.

### 19.5. Self-hosted runner

Runner có thể truy cập network nội bộ và credential host. Tách runner theo trust level, dùng ephemeral runner khi phù hợp và dọn workspace/cache sau job.

## 20. Secret, configuration và policy trong repository

Ngoài source code, repository có thể chứa cấu hình quyết định bảo mật deployment.

Các file cần review:
- Environment sample và config template.
- Kubernetes manifest, Helm chart và Kustomize overlay.
- Terraform, CloudFormation và policy file.
- Dockerfile, compose file và container entrypoint.
- CI workflow và release script.
- Database migration và seed data.
- Certificate chain, public key và private key.
- Test fixture, snapshot và mock response.

### 20.1. Secret reference

Ưu tiên reference tới secret manager thay vì giá trị thật. Đảm bảo sample config không sao chép credential production.

### 20.2. Policy change

Thay đổi IAM, network policy, admission policy hoặc deployment role cần review bởi owner phù hợp. CODEOWNERS và branch protection nên bao phủ thư mục nhạy cảm.

### 20.3. Configuration drift

So sánh cấu hình trong source với cấu hình đang chạy. Repository có thể sạch nhưng deployment drift hoặc secret ngoài repository vẫn tạo rủi ro.

## 21. Audit log và monitoring repository

Audit log giúp xác định ai truy cập, thay đổi hoặc quản trị repository.

### 21.1. Sự kiện cần thu thập

- Login, SSO, MFA và session event.
- Clone, fetch và API access nếu nền tảng ghi nhận.
- Member/team permission change.
- Visibility, transfer hoặc delete repository.
- Branch/tag create, delete và force push.
- Pull request approval, merge và bypass.
- Ruleset, CODEOWNERS và security setting change.
- Token, deploy key, SSH key và app installation.
- Webhook create/update/delete và delivery failure.
- Secret scanning alert và push protection bypass.
- Release/package publish hoặc overwrite.
- Workflow permission và environment change.

### 21.2. Tín hiệu bất thường

- Principal mới được cấp admin hoặc write.
- Repository private chuyển thành public.
- Branch protection bị tắt hoặc bypass.
- Force push vào branch release.
- Tag production bị xóa hoặc di chuyển.
- Token mới có scope rộng hoặc không có expiry.
- App mới được cài trên nhiều repository.
- Clone hoặc download tăng đột biến.
- Secret scanning phát hiện credential.
- Webhook destination thay đổi.
- Release được publish từ commit không dự kiến.
- Workflow thay đổi quyền token hoặc secret scope.

### 21.3. Bảo vệ audit

Đẩy audit log tới hệ thống tập trung với retention và access control riêng. Repository admin không nên có khả năng xóa dấu vết tập trung. Đồng bộ thời gian và lưu correlation ID.

### 21.4. Alert và response owner

Mỗi alert cần owner, severity, evidence và runbook. Ví dụ, public visibility change hoặc branch protection removal cần alert ưu tiên cao.

## 22. Backup, retention và data lifecycle

Git hosting có thể cung cấp backup hoặc replication nhưng không nên mặc định backup bao gồm mọi dữ liệu liên quan.

Kiểm tra:
- Git object và refs.
- Issue, pull request, review và comment.
- Wiki, release và attachment.
- LFS object.
- Repository setting và ruleset.
- Webhook, app installation và secret configuration.
- Audit log.
- Package registry và artifact.
- Fork, mirror và external clone.

### 22.1. Backup security

Backup cần encryption, access control, retention và restore test. Tách quyền backup khỏi quyền admin repository nếu có thể.

### 22.2. Restore

Khôi phục cần xác minh branch/tag, commit integrity, permissions, hooks, ruleset, webhook và integration. Restore source mà thiếu security setting có thể mở lại repository ngoài ý muốn.

### 22.3. Deletion và legal hold

Xác định thời hạn giữ repository, fork, package, artifact và backup. Xóa theo policy và bảo toàn evidence khi có incident hoặc legal hold.

### 22.4. Offboarding

Khi nhân viên rời tổ chức:
- Thu hồi user access và session.
- Thu hồi SSH key, PAT và app token do user quản lý.
- Review fork và mirror.
- Chuyển ownership của repository và automation.
- Xác minh token không còn được dùng trong pipeline.

## 23. Quản lý repository self-hosted

Self-hosted Git server bổ sung attack surface ở hạ tầng, hệ điều hành và dịch vụ vận hành.

Cần kiểm tra:
- OS và package patch.
- Git hosting application version.
- Reverse proxy, TLS và certificate.
- SSH/HTTPS listener.
- Database và object storage backend.
- Admin console và API.
- Backup, replication và disaster recovery.
- Runner/worker và job execution.
- LDAP/SSO/SCIM integration.
- Audit log và log forwarding.
- File permission, repository storage path và service account.

### 23.1. SSH shell và Git service

Tách quyền shell quản trị khỏi quyền Git operation. Người dùng Git không nên có shell host ngoài yêu cầu vận hành.

### 23.2. Storage path

Repository storage chứa Git object và có thể chứa dữ liệu nhiều project. Bảo vệ file permission, encryption, backup và service identity.

### 23.3. Admin API

Giới hạn network, authentication và role. Tắt endpoint quản trị không dùng và theo dõi thay đổi configuration.

### 23.4. Patch và vulnerability management

Theo dõi security advisory của Git hosting platform, Git, SSH server, reverse proxy, database và dependency. Có kế hoạch backup trước upgrade và kiểm thử restore.

## 24. Quản lý thay đổi và exception

Thay đổi repository có thể ảnh hưởng source integrity và production release.

Những thay đổi cần review:
- Visibility, owner và member.
- Branch/tag protection và bypass list.
- CODEOWNERS và approval rule.
- SSH key, token, deploy key và app permission.
- Webhook và integration.
- Workflow, secret và environment permission.
- Submodule, LFS và package registry.
- Release tag và signing policy.
- Backup/retention và repository deletion.

Exception cần:
- Lý do nghiệp vụ.
- Owner và approver.
- Repository/ref/resource cụ thể.
- Quyền hoặc rule được nới.
- Thời hạn hết hiệu lực.
- Bằng chứng kiểm soát bù trừ.
- Lịch rà soát và điều kiện thu hồi.

Không để exception vĩnh viễn chỉ vì automation cũ phụ thuộc vào quyền rộng.

## 25. Ứng phó sự cố source repository

Khi nghi ngờ repository bị truy cập trái phép, source bị sửa hoặc secret bị lộ:

### Bước 1: Xác định phạm vi

Ghi repository ID, platform, owner, branch/tag, principal, commit SHA, thời điểm và alert liên quan.

### Bước 2: Bảo toàn bằng chứng

Thu thập audit log, member/permission snapshot, branch rules, PR review, commit/tag signature, webhook/app config và release history. Lưu evidence ở nơi có access control độc lập.

### Bước 3: Containment

Theo incident commander:
- Thu hồi token, SSH key, deploy key hoặc app credential bị nghi lộ.
- Disable principal hoặc integration bị xâm phạm.
- Chặn merge hoặc release nếu source integrity chưa được xác minh.
- Khóa branch/tag nhạy cảm nếu cần.
- Giới hạn visibility hoặc network access theo quy trình.
- Bảo toàn repository, fork và audit evidence.

### Bước 4: Đánh giá source change

So sánh commit, tree và tag với bản tin cậy. Kiểm tra workflow, dependency, build script, submodule, LFS và release asset. Xác định code đã được build hoặc deploy chưa.

### Bước 5: Đánh giá secret exposure

Xác định secret trong current tree, history, fork, clone, log, artifact và package. Revoke/rotate secret trước khi xử lý history.

### Bước 6: Khôi phục integrity

Khôi phục branch/tag từ commit tin cậy theo quy trình. Xác minh signature, review và status check. Không force push hoặc rewrite history khi chưa bảo toàn bằng chứng và xác định ảnh hưởng tới clone/fork.

### Bước 7: Phục hồi và theo dõi

Khôi phục permission tối thiểu, ruleset, webhook và app đã xác minh. Kiểm tra artifact/release và deployment. Theo dõi principal, branch và token liên quan.

### Bước 8: Rút kinh nghiệm

Cập nhật inventory, access review, branch protection, secret scanning, app permission và alert. Thêm kiểm thử ngăn tái diễn.

## 26. Quy trình kiểm thử source repository có kiểm soát

### Bước 1: Xác nhận phạm vi

Ghi platform, organization/group, repository, branch/tag, principal test, quyền được phép và thao tác bị cấm. Không kiểm tra repository ngoài quyền.

### Bước 2: Thu thập metadata read-only

Lấy visibility, owner, default branch, member, team, protected refs, app, webhook, fork và release metadata. Không xuất token hoặc secret.

### Bước 3: Kiểm tra quyền

Dùng các principal test đã phê duyệt để xác nhận read/write/admin. Kiểm tra cả quyền trực tiếp, team/group, app và bot.

### Bước 4: Kiểm tra branch protection

Xác nhận branch release yêu cầu PR, approval, status check và không cho force push/delete. Kiểm tra bypass principal và tag protection.

### Bước 5: Kiểm tra review workflow

Review CODEOWNERS, stale approval, self-approval, status check source và quyền merge. Dùng pull request fixture nếu cần kiểm tra end-to-end.

### Bước 6: Kiểm tra secret

Dùng secret scanner ở chế độ redact trên working tree/history theo phạm vi được phê duyệt. Không đưa secret test thật vào repository production.

### Bước 7: Kiểm tra integration

Rà soát app, webhook, OAuth, deploy key, submodule và LFS. Xác minh owner, permission, destination và expiry.

### Bước 8: Kiểm tra integrity

Xác minh commit/tag signature, release source SHA và artifact digest. Không thay đổi tag production để thử.

### Bước 9: Kiểm tra audit

Tạo thao tác read-only hoặc event test được phê duyệt để xác nhận audit ghi actor, resource, action và timestamp.

### Bước 10: Ghi bằng chứng

Ghi repository, principal test, ref, policy, kết quả và thời điểm. Che token, private key, secret và dữ liệu nhạy cảm.

## 27. Ví dụ lệnh kiểm tra Git read-only

Các lệnh sau minh họa việc xem trạng thái local repository. Chạy trong working copy được phép và kiểm tra output trước khi lưu báo cáo.

Xem branch và working tree:

~~~bash
git status --short --branch
~~~

Liệt kê branch local và remote:

~~~bash
git branch --all --verbose --no-abbrev
~~~

Xem lịch sử commit gần đây:

~~~bash
git log --all --oneline --decorate --graph -n 50
~~~

Liệt kê tên remote mà không in URL:

~~~bash
git remote
~~~

Liệt kê file đang được Git track:

~~~bash
git ls-files
~~~

Kiểm tra cấu trúc Git object database:

~~~bash
git fsck --full --no-reflogs
~~~

Các lệnh trên không thay đổi repository. Tuy nhiên, branch name, commit message, path và object metadata vẫn có thể nhạy cảm. Không dùng git remote -v hoặc in toàn bộ config vào ticket nếu URL có thể chứa credential. Không chạy lệnh clean, reset, filter-repo, gc, push --force hoặc delete trong bước kiểm kê.

### 27.1. Kiểm tra repository platform

Dùng giao diện hoặc API read-only của nền tảng để lấy:
- Repository visibility và owner.
- Branch/tag protection.
- Collaborator/team permissions.
- App installation và webhook.
- Secret scanning status.
- Release và package metadata.
- Audit log.

Dùng token read-only với scope hẹp. Không ghi token vào command line hoặc shell history.

## 28. Ví dụ thực tế: bảo vệ repository của dịch vụ thanh toán

Một nhóm phát triển payment service trong Git hosting enterprise. Repository chứa source API, migration, workflow CI, deployment manifest và dependency lockfile. CI build container image rồi publish vào registry.

Quy trình đánh giá:

1. **Lập bản đồ:** xác định repository source of truth, owner, branch release, CI workflow, registry và deployment environment.
2. **Visibility:** repository private; external collaborator có owner và expiry.
3. **Identity:** developer dùng SSO/MFA; bot release có machine identity riêng.
4. **Access:** developer thường chỉ có quyền write; admin được giới hạn; PAT có scope và expiry nhỏ.
5. **Branch:** main và release branch được bảo vệ, yêu cầu PR, CODEOWNERS và status check.
6. **Review:** thay đổi payment authorization, workflow, dependency và deployment cần owner tương ứng.
7. **Secrets:** không lưu signing key hoặc registry password trong source; dùng secret manager và short-lived credential.
8. **Workflow:** pull request từ fork không nhận production secret; release job chỉ chạy từ protected ref.
9. **Integrity:** release tag được bảo vệ và ký; artifact digest liên kết với commit SHA.
10. **Dependency:** lockfile được review, package source được allowlist và dependency scanning được bật.
11. **Integration:** webhook signature được xác minh; app chỉ có quyền repository cần thiết.
12. **Monitoring:** alert cho branch protection change, force push, token mới, app installation và secret alert.
13. **Recovery:** backup bao gồm Git object, LFS và repository metadata; restore được kiểm thử.
14. **Kiểm thử:** principal fixture không thể push trực tiếp vào protected branch hoặc publish release.

Kết quả mong muốn là chỉ thay đổi đã được review mới có thể đi vào release branch, credential không nằm trong source và artifact có thể truy vết tới commit tin cậy.

## 29. Mẫu inventory cho source repository

Ví dụ metadata minh họa:

~~~yaml
repository_id: PAYMENTS-SERVICE-001
platform: enterprise-git-host
owner: payments-platform
visibility: private
classification: confidential
source_of_truth: true
default_branch: main
protected_refs:
  branches:
    - main
    - release/*
  tags:
    - v*
access:
  sso_required: true
  mfa_required: true
  direct_admins: restricted
  external_collaborators: owner_and_expiry_required
  machine_identities: dedicated
branch_policy:
  pull_request_required: true
  approvals_required: 2
  codeowners_required: true
  stale_approval_dismissal: enabled
  status_checks_required: true
  force_push: prohibited
  deletion: restricted
integrations:
  apps_allowlisted: true
  webhooks_signed: true
  deploy_keys_reviewed: true
  submodules_allowlisted: true
  lfs_access_controlled: true
secrets:
  scanning: enabled
  push_protection: enabled
  secret_manager_used: true
integrity:
  commit_signing: required_for_release
  tag_signing: required
  artifact_digest_recorded: true
audit:
  permission_changes: monitored
  ref_changes: monitored
  app_changes: monitored
  retention: approved-policy
backup:
  git_objects: protected
  lfs_objects: protected
  metadata: included
  restore_tested: true
review:
  owner: payments-platform
  date: "2027-05-01"
~~~

Các giá trị chỉ mang tính minh họa. Inventory thật cần phản ánh nền tảng, rule, identity, branch và integration đã được xác minh.

## 30. Những sai lầm thường gặp

**Cho rằng private repository không thể bị lộ:** token, fork, mirror, app và clone có thể làm source đi ra ngoài.

**Chỉ kiểm tra file hiện tại:** secret hoặc dữ liệu nhạy cảm có thể còn trong Git history và object không còn được tham chiếu.

**Xóa secret khỏi commit mới:** credential đã commit cần revoke/rotate; rewrite history không xóa mọi bản sao.

**Cấp admin cho mọi maintainer:** admin có thể thay visibility, permission, webhook và security setting.

**Không bảo vệ tag:** release tag có thể bị di chuyển để trỏ tới commit khác.

**Không bảo vệ CODEOWNERS:** contributor có thể thay đổi reviewer rule cho code nhạy cảm.

**Chấp nhận approval cũ sau khi code đổi:** reviewer có thể chưa xem commit cuối cùng.

**Cho fork PR đọc secret:** code không tin cậy có thể lấy credential từ workflow.

**Dùng PAT dài hạn và scope rộng:** token bị lộ có blast radius lớn và khó rotation.

**Dùng deploy key write khi chỉ cần read:** credential automation có quyền vượt nhu cầu.

**Tin commit signature là code an toàn:** chữ ký xác minh signer/key, không thay thế review và policy.

**Không kiểm soát submodule:** source ngoài có thể thay đổi hoặc không còn owner.

**Bỏ qua Git LFS:** nội dung file lớn có thể chứa secret dù pointer trong repository sạch.

**Không bảo vệ webhook:** endpoint có thể nhận event giả hoặc app có quyền quá rộng.

**Không kiểm tra release artifact:** package hoặc binary có thể không tương ứng với commit đã review.

**Không bảo vệ backup và fork:** xóa repository gốc không xóa các bản sao khác.

## 31. Checklist rà soát source repository

- [ ] Repository có owner, purpose, classification và source of truth rõ ràng.
- [ ] Visibility phù hợp với dữ liệu và intellectual property.
- [ ] SSO/MFA được áp dụng theo policy.
- [ ] User, team, external collaborator và machine identity được rà soát.
- [ ] Admin, write, merge và release permission được tách.
- [ ] SSH key, PAT, deploy key và app token có owner, scope và expiry.
- [ ] Default branch và release branch được bảo vệ.
- [ ] Tag production có protection và signing policy.
- [ ] Force push, deletion và bypass list bị hạn chế.
- [ ] Pull request yêu cầu review độc lập và status check đáng tin.
- [ ] Stale approval được xử lý sau khi code thay đổi.
- [ ] CODEOWNERS bao phủ file workflow, security, build và deployment.
- [ ] Workflow từ fork không nhận production secret hoặc quyền write rộng.
- [ ] Secret scanning bao phủ working tree và history theo policy.
- [ ] Push protection và secret manager được sử dụng khi phù hợp.
- [ ] Secret đã commit được revoke/rotate trước khi rewrite history.
- [ ] Submodule và Git LFS endpoint có owner và access policy.
- [ ] Fork, mirror, archive và clone được quản lý.
- [ ] Webhook signature, app permission và OAuth scope được rà soát.
- [ ] Package/release asset có provenance và digest.
- [ ] Commit/tag signing được xác minh theo policy.
- [ ] Self-hosted Git server và storage được patch/hardening.
- [ ] Audit ghi permission, visibility, ref, integration và release change.
- [ ] Có alert cho public visibility, force push, tag movement và app/token change.
- [ ] Backup bao gồm Git object, LFS và repository metadata.
- [ ] Restore và offboarding được kiểm thử.
- [ ] Có quy trình ứng phó repository compromise và secret exposure.
- [ ] Owner, exception expiry và lịch review được cập nhật.

## 32. Kết luận

Source repository là gốc tin cậy của quá trình phát triển và phát hành phần mềm. Attack surface gồm Git hosting, visibility, identity, token, SSH, branch/tag, pull request, history, secret, submodule, LFS, webhook, app, workflow, package, artifact, mirror và backup.

Thiết kế an toàn cần quản lý quyền theo least privilege, bảo vệ branch và tag, yêu cầu review độc lập, kiểm soát integration, quét secret trên toàn history và xác minh source integrity tới artifact. Khi credential hoặc secret bị lộ, phải revoke/rotate và đánh giá mọi bản sao trước khi xử lý history. Audit và inventory cần bao phủ cả repository chính lẫn fork, mirror, LFS, package và CI integration để phát hiện thay đổi ngoài dự kiến.

## Thuật ngữ cần nhớ

- **Source repository:** nơi lưu trữ và quản lý phiên bản mã nguồn.
- **Git object:** đơn vị dữ liệu Git như blob, tree, commit hoặc tag.
- **Ref:** tham chiếu tới commit, ví dụ branch hoặc tag.
- **Default branch:** branch mặc định của repository.
- **Protected branch:** branch được áp dụng rule hạn chế thay đổi.
- **Protected tag:** tag được giới hạn quyền tạo, sửa hoặc xóa.
- **Pull request/merge request:** yêu cầu review và hợp nhất thay đổi.
- **CODEOWNERS:** file xác định owner/reviewer theo đường dẫn.
- **PAT:** Personal Access Token, token gắn với user.
- **Deploy key:** SSH key gắn với repository cho automation.
- **Fork:** bản sao repository thuộc namespace khác.
- **Mirror:** bản sao được đồng bộ giữa các Git server.
- **Git LFS:** cơ chế lưu file lớn ngoài Git object database thông thường.
- **Submodule:** repository được tham chiếu từ repository khác.
- **Webhook:** cơ chế gửi event repository tới endpoint bên ngoài.
- **Commit signing:** ký commit để xác minh signer và nội dung.
- **Provenance:** thông tin nguồn gốc và quy trình tạo artifact.
- **Secret scanning:** phát hiện credential hoặc dữ liệu nhạy cảm trong source.
- **Push protection:** kiểm soát ngăn secret được đẩy lên repository.
- **Least privilege:** chỉ cấp quyền tối thiểu cần thiết.

