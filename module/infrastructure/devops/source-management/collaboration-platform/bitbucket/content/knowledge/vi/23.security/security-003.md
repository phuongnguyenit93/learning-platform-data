# Áp dụng quyền tối thiểu và tách nhiệm vụ quản trị, rà soát, triển khai

> **Mô-đun:** `COLLABORATION_BITBUCKET` — tổ chức cộng tác phát triển trên Bitbucket qua workspace, Git repository, phân quyền, branch, pull request và code review; sử dụng merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật để quản lý thay đổi mã và phát hành theo nhóm.  
> **Chương:** Bảo mật  
> **Phạm vi:** **Bitbucket Cloud**, bao gồm workspace, project, repository, pull request, Pipelines và deployment environments. Không áp nguyên xi các quyền/merge checks của **Bitbucket Data Center**. Tên người dùng, nhóm, repository, môi trường, tổ chức và lệnh trong bài là **minh họa**, không thay đổi hệ thống thật.  
> **Thời điểm tham khảo:** tháng 12/2026. Một số tính năng enforcement, deployment permissions, access controls và tổ chức tài khoản phụ thuộc **Bitbucket Cloud Premium**, Atlassian Guard hoặc loại workspace; xác minh gói và giao diện thật trước khi thiết kế chính sách.

## Mục tiêu học tập

Kết thúc bài học, người học có thể:

1. Giải thích **least privilege**, **need-to-know**, **separation of duties (SoD)**, **four-eyes review** và nguyên tắc **fail closed** trong cộng tác mã nguồn.
2. Nhận diện **Workspace**, **Project**, **Repository**, **Branch**, **Pull request**, **Pipeline**, **Deployment environment** là các phạm vi quyền **khác nhau**, có thể chồng lấn.
3. Phân biệt quyền **Read / Write / Admin** ở repository với **Read / Write / Create / Admin** ở project, cùng quyền workspace và quyền của nhóm.
4. Thiết kế ma trận vai trò Developer, Reviewer, Repository Admin, Release Approver, Deployer, Security Auditor và CI Bot; không cấp Admin chỉ để review hoặc deploy.
5. Cấu hình **nhóm thay vì quyền cá nhân**, hạn chế quyền kế thừa từ project/workspace và tránh mặc định cấp Write cho mọi repo mới.
6. Dùng **branch restrictions** để tách **Write access trực tiếp** với **Merge via pull request**, chống direct-push vượt kiểm tra.
7. Kết hợp approvals, default reviewers, unresolved tasks, build status của **commit mới nhất** và **Premium merge-check enforcement** đúng khả năng gói dịch vụ.
8. Dùng **deployment variables**, **deployment: staging/production**, **manual steps**, **Premium custom deployment permissions** và cloud IAM để hạn chế ai được deploy.
9. Chọn credential tối thiểu: repository access token, API token có scopes, **read-only SSH access key**, OIDC hoặc identity riêng cho integration; hiểu sự khác biệt quyền của token và quyền con người.
10. Áp dụng 2SV/MFA, IP allowlisting, audit logs, định kỳ rà soát quyền, offboarding và cơ chế khẩn cấp có kiểm toán.
11. Phát hiện và khắc phục rủi ro “một người vừa sửa code vừa tự duyệt rồi tự deploy” bằng quy trình và công cụ.
12. Thực hiện bài lab có kiểm soát, chứng minh cả các **hành động được phép** lẫn các **hành động bị chặn** mà không cần token hoặc môi trường production thật.

## 1. Quyền tối thiểu và tách nhiệm vụ giải quyết điều gì?

Trong một nhóm DevOps, cùng một thay đổi có thể đi qua chuỗi:

```mermaid
flowchart LR
  AUTHOR["Developer\nViết code & tạo PR"] --> REVIEW["Reviewer độc lập\nRà soát thay đổi"]
  REVIEW --> CI["CI / security checks\nKiểm tra commit mới nhất"]
  CI --> MERGE["Maintainer\nMerge theo chính sách"]
  MERGE --> STAGE["Deployer staging\nKiểm chứng"]
  STAGE --> APPROVAL{"Release approval\nĐã có bằng chứng?"}
  APPROVAL -- "Không" --> STOP["Không phát hành"]
  APPROVAL -- "Có" --> PROD["Prod deployer\nTriển khai có quyền hạn"]
  PROD --> AUDIT["Audit & monitoring"]
```

Nếu **cùng một tài khoản** có thể sửa source, thay rule branch/merge, tự merge, sửa pipeline, thay deployment secrets và chạy production deploy, rủi ro bao gồm:

- Bỏ qua reviewer, build checks hoặc findings bảo mật mà không ai phát hiện.
- Dùng nhầm hoặc cố ý dùng token production trong PR chưa được tin cậy.
- Thay branch restrictions trong lúc chuẩn bị release rồi khôi phục sau đó.
- Chạy release từ SHA chưa được kiểm thử/phê duyệt.
- Quản trị viên thay đổi quyền của chính mình hoặc cấp Admin cho tài khoản khác ngoài quy trình.
- Không xác định được ai **đề xuất**, ai **phê duyệt**, ai **thực thi** và ai **đối soát**.

**Least privilege**: chỉ cấp những hành động, tài nguyên, thời gian và môi trường thật sự cần thiết.  
**Separation of duties**: các nhiệm vụ xung đột lợi ích phải được phân cho **vai trò/nhân sự hoặc cơ chế kiểm soát độc lập**.  
**Four-eyes**: thay đổi nhạy cảm cần ít nhất **hai chủ thể độc lập** xem xét, không phải hai lần bấm của một người.

### 1.1. Ba ranh giới quan trọng

| Ranh giới | Câu hỏi thực hành | Kiểm soát |
| --- | --- | --- |
| **Quản trị** | Ai có thể đổi permissions, branch rules, variables, integrations? | Workspace/project/repository admin, approval, audit |
| **Rà soát** | Ai xác nhận code/CI/security findings đủ điều kiện merge? | Reviewers, PR approvals, merge checks, branch restrictions |
| **Triển khai** | Ai đưa **artifact/commit nào** tới staging/prod? | Deployment environment, deploy permissions, identity cloud, release sign-off |

Một **reviewer có quyền Read** có thể bình luận/approve PR nhưng không cần quyền Admin. Một **deployer** có thể cần Write để chạy pipeline, song không cần Admin trên mọi repository và không cần quyền sửa branch settings. Một **Admin** có khả năng thay chính sách, vì thế dù được phép về kỹ thuật, việc dùng quyền Admin cho công việc hằng ngày là rủi ro cần hạn chế.

### 1.2. Không có phân tách tuyệt đối chỉ bằng Bitbucket

Bitbucket cung cấp các lớp kỹ thuật, nhưng không thay thế:

- Quy trình phê duyệt release ngoài UI (nếu yêu cầu kiểm toán).
- Quản lý danh tính/nhóm do tổ chức chịu trách nhiệm.
- Cloud IAM và quyền của dịch vụ được triển khai.
- Kiểm soát bảo mật runner/self-hosted CI.
- Kiểm soát thay đổi cấu hình và quản trị sự cố.

**Phân tách tốt** thường là kết hợp kỹ thuật (**permissions, restrictions, checks**) với quy trình (**review độc lập, tạm cấp quyền, logging, dual control**).

## 2. Bản đồ phạm vi quyền trong Bitbucket Cloud

```mermaid
flowchart TD
  ORG["Atlassian organization\nQuản trị tổ chức / danh tính"] --> WS["Bitbucket workspace\nMembers, groups, settings"]
  WS --> PROJECT["Bitbucket project\nProject permissions / restrictions"]
  PROJECT --> REPO["Repository\nRead / Write / Admin"]
  REPO --> BRANCH["Branch main / release/*\nWrite & PR-merge rules"]
  REPO --> PR["Pull requests\nReview & merge checks"]
  REPO --> PIPE["Pipelines\nScript, variables, token"]
  PIPE --> ENV["Deployment environments\nstaging / production"]
  ENV --> CLOUD["External deployment target\nCloud IAM / cluster / secrets"]
```

Sơ đồ diễn giải **lớp quản trị**. Một user có thể được cấp quyền trực tiếp tại repo, từ nhóm, từ project hoặc từ workspace settings. Các loại quyền không mặc định cộng lại thành một vai trò đơn giản, nên phải kiểm tra **effective permission** theo tài khoản và phạm vi thật.

### 2.1. Repository: Read, Write, Admin

Theo [Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/):

| Quyền repository | Được làm thông thường | Không nên suy ra |
| --- | --- | --- |
| **Read** | Xem/clone/fork code, đọc PR và review theo khả năng UI | Không có quyền push source; không tự có quyền chạy production |
| **Write** | Góp code, push vào các nhánh **được branch rules cho phép** | Không có quyền chỉnh mọi repository settings; không tự được push vào `main` nếu bị hạn chế |
| **Admin** | Quản lý settings, repository access, branch restrictions, default reviewers, có thể xóa repo | Không nên sử dụng như quyền mặc định cho developer/deployer |

Ở repository **public**, việc có thể xem source công khai khác với quyền thay đổi source. Tách **visibility** với **Write/Admin**. Với repo **private**, Read cũng có nghĩa tiếp cận source có thể chứa IP/metadata nhạy cảm nên cần được xét theo nhu cầu.

### 2.2. Project có quyền Create

Project permissions trong Bitbucket Cloud hỗ trợ **Read / Write / Create / Admin** theo tài liệu. **Create** cho phép tạo repository trong phạm vi project và có thể được cấp Admin trên repository do mình tạo. Đây là điểm dễ bỏ qua khi đánh giá khả năng tạo mới một khu vực chứa source hoặc cấp quyền ban đầu.

| Project permission | Rủi ro/phạm vi cần xem |
| --- | --- |
| Read | Có thể thấy project và các repo thuộc phạm vi được cấp, tùy cấu hình |
| Write | Có thể góp mã trong repo thuộc phạm vi mà quyền áp dụng |
| **Create** | Có thể tạo repo và trở thành admin repo mới; không chỉ là quyền “đọc” |
| Admin | Quản trị project settings và project permissions, ảnh hưởng nhiều repositories |

Dù có bảng trên, **từng repo** vẫn có các grants/branch rules riêng. Đừng suy chỉ từ một ảnh chụp Project permissions rằng tất cả repository bên dưới có cùng effective access.

### 2.3. Workspace members và groups

- Workspace admin có ảnh hưởng rộng với cấu hình workspace và quản lý members.
- Groups dùng để cấp quyền hàng loạt thay vì gán riêng từng người.
- Default group/repository access có thể khiến **repository mới tự nhận quyền** của nhiều thành viên; cần kiểm tra trước khi tạo repo.
- Những workspaces tạo/quản lý bằng **Atlassian Administration** có thể có UI/default groups khác workspace truyền thống.
- Nếu một thành viên thuộc nhiều nhóm, **không** giả định thu hồi một group là đã hết quyền; phải xem mọi grants.

**Lưu ý nguồn:** [Organize workspace members into groups](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/), [Configure project permissions](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/).

## 3. Ma trận phân quyền tối thiểu theo vai trò

Ma trận dưới đây là **phương án thiết kế**, không phải những role được Bitbucket tạo sẵn. Những vai trò `Release Approver`, `Security Auditor`, `Prod Deployer` là **vai trò nghiệp vụ do tổ chức định nghĩa**, được hiện thực bằng groups, repository permissions, branch restrictions, deployment permissions và hệ thống approval.

| Vai trò nghiệp vụ | Repository | PR review/merge | Pipelines/deploy | Admin & secrets |
| --- | --- | --- | --- | --- |
| **Developer** | Write ở repo liên quan | Tạo PR, review peer; không tự merge khi chưa đủ checks | Build/test không có prod secrets | Không có repo/workspace Admin |
| **Independent Reviewer** | Read hoặc Write theo nhu cầu | Review, approve/request changes; không tự bypass checks | Có thể xem CI, không cần deploy prod | Không cần Admin |
| **Repository Maintainer** | Write, Admin chỉ khi thực sự quản trị | Merge vào protected branch theo rule & approvals | Build/release theo policy, không tự sở hữu cloud role prod | Admin hạn chế người |
| **Repo Admin** | Admin repo có trách nhiệm cụ thể | Cấu hình reviewer/branch restrictions; nên có peer approval khi đổi rule | Quản lý CI settings theo phân công | Không làm “người ký phát hành duy nhất” |
| **Workspace/Project Admin** | Quản lý groups/projects theo phạm vi | Không cần là reviewer thường trực mọi PR | Không mặc định có credential production | Quyền nhạy cảm, audit thường xuyên |
| **Release Approver** | Read; Write nếu yêu cầu trigger và policy | Xác nhận SHA, artifact, kết quả test, thay đổi | Phê duyệt qua quy trình/ticket/giải pháp kiểm soát | Không cần Admin |
| **Staging Deployer** | Write ở repo chứa pipeline | Không phải người tự duyệt PR của mình | Được phép deploy staging | Staging identity riêng |
| **Production Deployer** | Ít nhất Write nếu chạy Pipelines deploy | Theo release decision độc lập | Nằm trong allowlist production environment (Premium) | Token/role prod tối thiểu; không tự thay policy |
| **Security/Audit Reviewer** | Read theo phạm vi, có thể cần xem audit | Đọc findings, review ngoại lệ | Xem logs/report đã redact | Không cần quyền thay variables hoặc source |
| **CI Bot / Integration** | Token repository scope phù hợp | Ghi build status/report nếu cần, không mặc định merge | Chỉ đúng pipeline/action được giao | Credential riêng, expiry, không chung tài khoản admin |

### 3.1. Những cặp quyền nên tránh trên cùng một chủ thể

- Người sửa **branch restrictions/merge checks** đồng thời có thể **bỏ qua** chúng mà không có audit hoặc phê duyệt.
- Người viết code trên PR đồng thời là **người phê duyệt độc lập duy nhất**.
- Người tạo/revoke **production cloud role** đồng thời là **người triển khai duy nhất**, không có review.
- Bot có `repository:admin` chỉ để đọc source/đẩy commit status.
- Workspace runner chạy PR không tin cậy đồng thời có đường mạng và token production.
- Người xem security findings đồng thời có thể **xóa/suppress mọi finding** không cần lý do.

**Không phải tất cả cặp này đều được Bitbucket chặn tự động.** Tổ chức có thể dùng policy và audit để bù ở nhóm nhỏ, với người chịu trách nhiệm rõ ràng.

### 3.2. Quy tắc phân quyền theo nhiệm vụ

Trước khi cấp quyền, điền:

```text
Task:
Specific resource: workspace / project / repository / environment
Required action: read / create / write / merge / deploy / manage
Scope: one repo, one project, one environment, or all?
Reason / ticket:
Approver:
Duration / expiry:
Account or token owner:
Evidence of effective access:
How to revoke:
```

Nếu yêu cầu là “xem kết quả PR và viết comment”, không cấp Admin. Nếu yêu cầu là “deploy staging”, không cấp cloud production Admin.

## 4. Thiết kế groups tránh cấp riêng từng người

Giả sử workspace `acme-engineering` có project `commerce` và hai repo: `checkout-api`, `order-service`. Nhóm có thể tạo:

| Group gợi ý | Quyền đề xuất | Ghi chú |
| --- | --- | --- |
| `commerce-dev-checkout` | Repo checkout-api Write, branch feature/* | Không tự có quyền Write main |
| `commerce-reviewers` | Read trên repo được review | Review không cần Admin |
| `commerce-maintainers` | Merge via PR trên main theo restrictions | Không có quyền tắt checks nếu không là Admin |
| `commerce-repo-admins` | Admin một số repo | Số lượng nhỏ, thay đổi phải được review/audit |
| `commerce-security-audit` | Read và xem reports/logs theo phân quyền | Không cấp Write chỉ để xem |
| `commerce-release-staging` | Write + staging deployment allowance | Credential staging riêng |
| `commerce-release-prod` | Write + production deployment allowance | Chỉ nhóm đủ điều kiện, Premium nếu enforce |
| `workspace-admins` | Workspace management | Hạn chế người và 2SV/MFA |
| `external-contractors` | Read/Write cực hẹp, thời hạn | Không tự kế thừa toàn workspace |

### 4.1. Các bước cấu hình nhóm

Người có quyền workspace admin:

1. Mở đúng workspace Bitbucket Cloud.
2. Vào **Workspace settings → Access management → User groups** (hoặc trang tương đương trong Atlassian Administration tùy loại workspace).
3. Tạo group theo **chức năng** chứ không chỉ theo tên cá nhân.
4. Cấu hình **Default repository access** ở mức tối thiểu; nếu không cần kế thừa, chọn **None**.
5. Thêm thành viên thật sự cần quyền, kiểm tra danh sách.
6. Tại **Project settings → Project permissions** và **Repository settings → Repository permissions**, thêm đúng nhóm và cấp quyền phù hợp.
7. Đọc lại quyền ở **repo mục tiêu**; đừng chỉ nhìn group settings.
8. Ghi owner, ngày review lại và ticket cho nhóm nhạy cảm.

### 4.2. Cạm bẫy default access

Atlassian ghi chú groups có thể được áp dụng vào repository khi repository mới được tạo. Nếu default group `Developers` có Write, repo mới nhạy cảm có thể kế thừa phạm vi truy cập rộng hơn dự kiến.

**Trước khi tạo repository nhạy cảm**:

- Xác minh workspace default groups.
- Kiểm tra project permission kế thừa và inherited settings.
- Chọn repository **private** nếu source không công khai.
- Gỡ grants không cần và xác nhận bằng một tài khoản test hạn quyền.
- Chỉ sau đó mới thêm production-related secrets hoặc tích hợp.

### 4.3. Cạm bẫy thu hồi quyền

Một người có thể có quyền qua:

```text
Project group "commerce-dev" -> Write
Repository direct grant -> Admin
Workspace default group -> Read
Extra reviewer group -> Read
```

Nếu chỉ xóa người khỏi `commerce-dev`, quyền Admin **trực tiếp** vẫn tồn tại. Khi offboarding hoặc đổi vai trò, xem **tất cả đường cấp quyền** và tokens/SSH keys có liên quan.

## 5. Tách Write trực tiếp và Merge via pull request bằng branch restrictions

Quyền `Write` ở repository cho phép contributor push **những branch không bị hạn chế**. Để bảo vệ `main`/`release/*`, Bitbucket Cloud có **Branch restrictions**.

### 5.1. Hai quyền không phải một

| Hành động | Quy tắc riêng có thể áp dụng | Vì sao quan trọng |
| --- | --- | --- |
| `git push origin feature/COM-142` | Repo Write và branch rule của feature | Developer làm việc thường xuyên |
| `git push origin main` | **Write access** trên branch `main` | Cần ngăn direct push bypass PR checks |
| Merge PR vào `main` | **Merge access via pull requests** | Giới hạn maintainer/release integrator |
| Đổi branch restrictions | Repository/project Admin | Nguy cơ thay policy trước merge |
| Force push/xóa branch | Additional branch restrictions | Ngăn viết lại lịch sử/xóa nhánh |
| Bot/Pipelines push version bump | Pipelines write access hoặc exception được thiết kế | Không mở Write main cho mọi bot |

### 5.2. Cấu hình cho nhánh main (trên repo lab)

Người có quyền repository admin:

1. Mở repository → **Repository settings**.
2. Vào **Workflow → Branch restrictions**.
3. Chọn **Add a branch restriction**.
4. Chọn branch `main` bằng **exact name**, không lẫn `Main` hoặc `master`.
5. Ở **Write access**, chỉ cấp một danh sách rất hẹp hoặc ngăn direct writes theo policy.
6. Ở **Merge access via pull requests**, chọn nhóm `commerce-maintainers` hoặc người được ủy quyền.
7. Bật hạn chế xóa/force push nếu phù hợp và tính năng hỗ trợ.
8. Kiểm tra các restrictions khác có overlap với `main` (`*`, `release/*`).
9. Lưu, yêu cầu người có quyền thấp kiểm thử một hành động **không gây thay đổi production**.
10. Ghi link policy, owner, người phê duyệt và kết quả readback.

**Quan trọng về overlapping rules:** nhiều branch restrictions có thể cùng áp lên một branch; đừng suy “rule cụ thể nhất luôn thắng” theo trực giác. Atlassian có bảng ví dụ conflicts. Cần kiểm tra effective permissions và thử trên branch lab trước khi sửa `main` thực.

### 5.3. Direct merge qua Git có thể bypass PR checks

Atlassian có KB cho tình huống:

```bash
# VÍ DỤ ĐỂ HIỂU RỦI RO, KHÔNG CHẠY TRÊN NHÁNH MAIN THẬT:
git switch main
git merge feature/COM-142
git push origin main
```

Nếu push trực tiếp vào protected destination **được phép**, Bitbucket có thể nhận ra commit merge và đánh dấu PR MERGED dù các merge checks của PR chưa đạt. Do đó **bật merge checks nhưng không khóa direct write** chưa phải cơ chế hoàn chỉnh.

Cần kết hợp:

1. Branch write restriction hạn chế direct push.
2. PR merge restriction hạn chế người được merge.
3. Approvals và build checks trên commit mới nhất.
4. Premium enforcement nếu mục tiêu là **ngăn** merge khi checks fail.
5. Audit các direct pushes và quyền ngoại lệ.

### 5.4. Pipelines write access không phải “bot Admin”

Atlassian hỗ trợ **Pipelines write access** theo source branch tin cậy cho một số automation push vào protected destination, với scopes Git phù hợp (`read:git:bitbucket` và `write:git:bitbucket` theo hướng dẫn hiện hành). Nên dùng capability này nếu cần tự động sửa version/changelog thay vì tạo một bot với `repository:admin` toàn cục.

Chỉ cho **đúng source branch và pipeline đã review**, không tạo wildcard cho mọi feature branch. Một job có quyền ghi nhánh bảo vệ có thể ảnh hưởng release; bảo vệ YAML, runner và credentials của job đó.

## 6. Tách người tạo PR, reviewer và người được merge

### 6.1. Mô hình four-eyes

Một PR từ Developer A nên có ít nhất một Reviewer B **khác người tạo** để:

- Kiểm tra mục đích thay đổi, test, dependency/security risks.
- Đánh giá các file nhạy cảm như `bitbucket-pipelines.yml`, IaC, policies.
- Xác minh build/scan trên **source commit hiện hành**.
- Yêu cầu sửa đổi hoặc mở PR tasks khi cần.
- Ghi nhận người review và thời điểm.

**Atlassian lưu ý:** PR author có thể bấm approve PR của chính mình trong một số UI flows, nhưng approval đó **không được tính vào minimum approvals** của merge check. Dù vậy, đừng dựa vào một nút approve để chứng minh kiểm tra độc lập khi tổ chức yêu cầu hai người thật.

### 6.2. Default reviewers không tự là “required approval”

Người quản trị repository/project có thể cấu hình **Default reviewers** để Bitbucket tự thêm người review cho các PR phù hợp.

- Điều này giúp không quên mời reviewer.
- **Không tự đảm bảo reviewer đã approve.**
- Để đặt yêu cầu, cấu hình merge checks như **Minimum number of approvals** hoặc **Minimum number of approvals from default reviewers** khi được hỗ trợ.
- Kiểm tra tác động khi người được chỉ định nghỉ phép, rời nhóm hoặc thiếu quyền xem repo.
- Với code nhạy cảm, tham khảo **Code Owners**/quy trình specialist review nếu tính năng gói & cú pháp hỗ trợ; không đồng nhất có file CODEOWNERS với approval gate.
- Nếu reviewer chỉ có Read, không cấp Write/Admin chỉ để họ được xem và bình luận PR.

### 6.3. Approval trở nên “cũ” sau khi có commit mới

Giả sử A tạo PR với commit SHA `a1b2c3`, B approve. Sau đó A push commit `d4e5f6` thay đổi Dockerfile hoặc secret handling.

Nếu policy yêu cầu review code mới, cần **review lại phần thay đổi**; kiểm tra setting có thể yêu cầu approvals mới khi source branch thay đổi (đặc biệt các merge checks Premium). Không coi approval trước đó tự chứng minh commit mới đã được review.

### 6.4. Reviewer và maintainer có thể trùng người không?

Trong nhóm nhỏ có thể một maintainer vừa review vừa merge, **nhưng người review phải khác author** khi chính sách yêu cầu độc lập. Nếu tổ chức yêu cầu “hai người duyệt + người triển khai độc lập”, cần thiết kế **ba chủ thể hoặc các kiểm soát bù**; Bitbucket không tự biết sơ đồ ký duyệt nghiệp vụ.

### 6.5. Nguyên tắc review theo rủi ro

| Loại thay đổi | Reviewer nên có | Evidence cần xem |
| --- | --- | --- |
| Code feature thông thường | Peer developer | Tests, diff, ticket |
| Authentication/authorization | App security/maintainer | Threat model, negative tests |
| `bitbucket-pipelines.yml` | CI owner + reviewer độc lập | Token/runner/deployment scopes |
| IaC/network firewall | Platform/security reviewer | Plan, least-privilege ACL |
| Database migration | DB owner + app reviewer | Backward compatibility, rollback |
| Dependency security upgrade | Maintainer/security reviewer | Advisory, lockfile, scan |
| Release policy/branch rule | Repo admin khác + security/governance owner | Change request, before/after policy |

## 7. Merge checks phải được áp dụng đúng mức enforcement

**Merge checks** kiểm tra các điều kiện trước khi merge PR, nhưng **“có cấu hình điều kiện” khác “bắt buộc phải đạt”** trên Bitbucket Cloud.

### 7.1. Các checks thường gặp

Theo [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/):

| Merge check | Cần xác minh | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| Minimum number of approvals | Có đủ approval theo policy | PR chưa được peer review |
| Minimum approvals from default reviewers | Các reviewer được chỉ định đã approve đủ | Bỏ qua người chịu trách nhiệm code |
| No changes requested | Không còn trạng thái Changes requested | Merge dù reviewer đang phản đối |
| No unresolved PR tasks | Các nhiệm vụ cần giải quyết đã đóng | Bỏ qua finding/action item |
| Minimum successful builds for **last commit**, with no failed/in-progress builds | CI chạy trên **commit mới nhất**, đủ pass | Merge commit mới chưa được kiểm tra |
| Max commits behind destination | Không quá lệch branch đích | Integration risk cao, kiểm thử lỗi thời |
| Custom merge checks (nếu cấu hình hỗ trợ) | Điều kiện từ Forge/integration | Quy trình riêng không được enforce |

**Chỉ số ví dụ** như “2 approvals, 1 successful build” là policy của tổ chức, không phải yêu cầu mặc định cho mọi Bitbucket repo.

### 7.2. Advisory và required

- Bitbucket Cloud cho phép **suggest/recommend merge checks** trên nhiều gói.
- Với **Premium**, có thể bật **Prevent a merge with unresolved merge checks** để yêu cầu phải thỏa điều kiện.
- Chỉ nhìn thấy cảnh báo “2 checks not met” không chứng minh Merge button bị khóa ở mọi plan.
- Cần kiểm tra kết quả thực tế từ tài khoản lab **không có quyền admin/bypass**, không chỉ ảnh chụp settings.
- Nếu repo không có Premium/enforcement, phải ghi rõ **có nguy cơ advisory-only**, dùng quy trình review, branch restrictions và release approval bù đắp; không ghi tài liệu rằng hệ thống tự ngăn mọi merge.

### 7.3. Build xanh và bản commit cũ

```text
Commit A: tests PASS, security PASS
Developer pushes commit B with pipeline change
Current PR source HEAD: B

Nếu checks chỉ nhìn A:
  --> B chưa được xác minh.

Policy đúng:
  --> CI cho B; không có failed/in progress; đủ required checks.
```

Kiểm tra rằng:

1. Pipeline PR được trigger bởi source commit B.
2. Scanner/test thực sự chạy theo rule, không bị skip do path conditions.
3. CI/commit status là PASS trên SHA B.
4. Nếu source branch bị cập nhật sau approval, chính sách re-review được áp dụng.
5. Không có direct-write bypass vào destination branch.

### 7.4. Nhiều builds: count không chứng minh mọi loại check

Merge check `minimum number of successful builds` **không mặc định** bắt buộc **đúng tên security scan** mà tổ chức mong muốn. Có thể PR có một build thành công trong khi scanner chưa từng chạy.

Thiết kế khuyến nghị:

- Gom các bước bắt buộc trong **một pipeline gate** mà chỉ pass khi test + security scan hoàn thành.
- Hoặc dùng cơ chế checks có thể yêu cầu đúng status/custom rule theo khả năng Bitbucket Cloud/gói sản phẩm.
- Thiết kế trạng thái **missing/failed/pending** phải được xử lý, không xem thiếu report là thành công.
- Luôn kiểm tra điều kiện trên **SHA hiện tại**.

Không lấy Code Insights report `result: FAILED` làm bằng chứng merge được ngăn, nếu build status còn SUCCESSFUL và không có required check tương ứng.

## 8. Phân tách quyền sửa pipeline với quyền sử dụng secrets

`bitbucket-pipelines.yml` là **code điều khiển quá trình thực thi**. Người có quyền sửa nó có thể thay lệnh chạy của step sau khi code đã được merge. Khi step đó có deployment secrets hoặc cloud IAM role, việc sửa pipeline có thể tác động hạ tầng ngoài Git.

### 8.1. Ba đối tượng cần bảo vệ

| Đối tượng | Rủi ro | Kiểm soát |
| --- | --- | --- |
| **YAML và script CI** | Thay command để lộ token hoặc bypass scan | Review PR, branch restrictions, protected pipeline code |
| **Pipelines variables** | Một repo/step nhìn thấy secrets quá rộng | Repo/workspace/deployment scopes, Secured, rotate |
| **Runner / cloud credentials** | Job có thể truy cập LAN, registry hoặc production IAM | Runner isolation, OIDC/IAM, ACL và deploy permissions |

Một token được đánh dấu **Secured** có thể được Bitbucket che trong logs, **nhưng mã độc vẫn có thể đọc và gửi secret ra ngoài** nếu step được cấp secret đó và egress cho phép. Bởi vậy tránh cho PR từ nguồn chưa tin cậy chạy trên runner có quyền production.

### 8.2. Chọn scope biến

| Biến | Scope hợp lý | Không nên làm |
| --- | --- | --- |
| `SERVICE_NAME` | Repository | Ghi tên vào nhiều file nếu hay đổi |
| `ORG_NAME` (không nhạy cảm) | Workspace nếu nhiều repo dùng chung | Mặc định workspace toàn quyền vì chỉ một repo cần |
| `TEST_API_URL` | Repository hoặc deployment test | Dùng endpoint production cho unit tests |
| `STAGING_DEPLOY_TOKEN` | Deployment `staging`, Secured | Đặt workspace-wide với nhiều repo |
| `PROD_DEPLOY_TOKEN` | Deployment `production`, Secured hoặc dùng OIDC | Đưa vào PR pipeline/repo variable thông thường |
| `BUILD_VERSION` | Metadata/output variable không nhạy cảm | Dùng output variable để chuyển secret |
| `BITBUCKET_COMMIT` | Built-in | Tự tạo token/variable cùng tên để ghi đè |

Atlassian mô tả precedence runtime: **Pipeline > Deployment > Repository > Workspace** với biến cùng tên và trong scope áp dụng. Một deployment variable **không có trong step thường** chỉ vì branch tên `production`. Cần gắn `deployment: production` ở step hoặc stage theo tài liệu.

### 8.3. Vì sao cần bảo vệ pipeline configuration

Trong pull request, reviewer phải đọc thay đổi:

- `bitbucket-pipelines.yml`: tạo step nào, thêm `deployment: production` không?
- `scripts/deploy.sh`, `.npmrc`, Terraform/Kubernetes manifests: có chuyển secret vào command/log không?
- `image:`, `pipe:` và build scripts: có trỏ tới image không tin cậy không?
- `runs-on`: có chuyển job từ cloud runner sang **self-hosted runner có mạng nội bộ** không?
- `output-variables`: có cố chuyển secret giữa steps không?
- Custom pipeline variables: có cho phép người chạy nhập giá trị override production endpoint/token không?
- `trigger: manual`: có bị xóa khiến production deploy chạy tự động không?

**Không coi việc chỉ review file ứng dụng là đủ.** Một thay đổi nhỏ trong pipeline YAML có thể ảnh hưởng đường triển khai nhiều hơn một PR feature thông thường.

### 8.4. Tách runner theo độ tin cậy

```text
Runner pool public-pr:
  không có production network, không có deploy token.

Runner pool internal-ci:
  chỉ build/test với đường mạng dependency cần thiết.

Runner pool release:
  network ACL hẹp tới artifact registry/production deploy target,
  nhận job từ branch/pipeline tin cậy,
  dùng role cloud tối thiểu.
```

Đây là **phương án kiến trúc**, không phải nhãn runner tự tạo ra ACL. Labels như `release.runner` chỉ có tác dụng scheduler **chọn runner**, không ngăn code độc hại nếu người chạy có thể thay YAML/labels mà thiếu kiểm soát.

## 9. Tách quyền triển khai staging và production

### 9.1. Manual trigger không tương đương approval độc lập

Một step khai báo `trigger: manual` chỉ có nghĩa người dùng phải **chủ động kích hoạt**; nó **không tự đảm bảo người bấm đã được release approver khác phê duyệt**, và cũng không phải là cơ chế tối thiểu hóa cloud IAM.

Để kiểm soát production, cần:

1. Môi trường `production` được định nghĩa đúng.
2. Step/stage có `deployment: production`.
3. **Production deployment variables** scoped đúng environment (hoặc OIDC theo policy).
4. **Custom deployment permissions** giới hạn người/nhóm/branches khi gói và quyền hỗ trợ.
5. Release approval nghiệp vụ trước khi bấm, ghi ticket/SHA/artifact digest.
6. Cloud IAM/service account chỉ cho phép đúng loại thao tác.
7. Audit logs + deployment dashboard + rollback plan.

### 9.2. Quyền Custom deployment permissions (Premium)

Theo [Set custom deployment permissions for your environments](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/):

- Chỉ khả dụng với **Bitbucket Cloud Premium**.
- Repository phải bật **Pipelines** và có **deployment environment**.
- Người thay deployment permissions cần **Repository Admin**.
- Người bấm chạy pipeline/deployment phải có **ít nhất repository Write**.
- Có thể giới hạn **users/groups**, **branch source** được deploy tới environment.
- Một user được liệt kê trong allowed deployers **nhưng chỉ có Read repo** sẽ không tự có quyền chạy deploy.
- Điều kiện khi bị chặn/cần chờ có thể phụ thuộc loại trigger; phải kiểm tra UI và quyền người chạy.

### 9.3. Các bước quản lý environment

Repository admin (trong repo lab):

1. Vào **Repository settings → Pipelines → Deployments**.
2. Chọn `test`/`staging`/`production` hoặc thêm môi trường phù hợp.
3. Xác minh **environment type** (Test/Staging/Production) và **tên đúng với YAML**.
4. Thêm variables môi trường, đặt **Secured** cho secrets.
5. Nếu có Premium, mở **Deployment permissions** của production.
6. Cấp quyền cho group `commerce-release-prod` thay vì từng người nếu phù hợp.
7. Giới hạn branches được phép deploy, ví dụ `main`/`release/*` theo policy.
8. Lưu và kiểm thử bằng tài khoản Write **được cho phép** và **không được cho phép**.
9. Ghi bằng chứng điều kiện pass/deny, owner và ngày review lại.
10. Không nới quyền production để tránh một lỗi permission; điều tra đúng scope.

### 9.4. Ví dụ pipeline: build → staging → production

Giả sử repository lab có hai scripts đã được review: `./scripts/deploy.sh` và `./scripts/smoke-test.sh`. **Các scripts này không được Bitbucket tự tạo**.

```yaml
image: atlassian/default-image:4

pipelines:
  pull-requests:
    "**":
      - step:
          name: PR checks without deployment secrets
          script:
            - ./scripts/test.sh
            - ./scripts/security-check.sh

  branches:
    main:
      - step:
          name: Verify release candidate
          script:
            - ./scripts/test.sh
            - ./scripts/build.sh

      - stage:
          name: Deploy and verify staging
          deployment: staging
          steps:
            - step:
                name: Deploy staging
                script:
                  - test -n "$STAGING_DEPLOY_TOKEN"
                  - ./scripts/deploy.sh staging
            - step:
                name: Smoke test staging
                script:
                  - ./scripts/smoke-test.sh staging

      - step:
          name: Deploy production after independent approval
          deployment: production
          trigger: manual
          script:
            - test -n "$PROD_DEPLOY_TOKEN"
            - ./scripts/deploy.sh production
```

**Điều kiện và giới hạn ví dụ:**

- Không phải YAML triển khai hoàn chỉnh: scripts/test image/artifacts/cloud integration phải được chuẩn bị.
- Step production **không** phải step đầu tiên của branch pipeline, phù hợp hạn chế manual-step.
- Không đặt production token trong repository/workspace scope nếu chỉ cần dùng khi deploy production.
- `trigger: manual` là một lớp thao tác; **không thay Premium deployment permissions và phê duyệt độc lập**.
- `deployment: production` chỉ dùng biến environment khi step được phép và thực thi theo runtime.
- Nếu hai steps trong staging cần cùng environment variables, dùng **deployment stage** thay vì một deployment step và một step thường không thấy secrets.
- **Deployment type order** phải theo Test → Staging → Production nếu pipeline có nhiều môi trường.
- PR pipelines nên không có production credentials; scripts và runner của PR là code chưa được tin cậy tuyệt đối.
- Không cho developer thay `scripts/deploy.sh` trên protected branch ngoài PR approval.

### 9.5. Ma trận “ai làm gì” trong release

| Vai trò | Đề nghị release | Xem kết quả CI | Đổi prod variables | Kích hoạt prod deploy | Phê duyệt business release |
| --- | --- | --- | --- | --- | --- |
| Developer | Có | Có | Không | Không | Không |
| Reviewer | Có thể | Có | Không | Không | Review code, không thay release sign-off |
| Release Approver | Có | Có | Không | Theo policy, tốt nhất tách khỏi deployer | **Có** |
| Prod Deployer | Theo quy trình | Có | Không | **Có**, theo allowlist | Không tự duyệt đề nghị của chính mình |
| Repo Admin | Không mặc định | Có | Có thể theo trách nhiệm | Không nên là deployer duy nhất | Không tự cho mình ngoại lệ |
| Security Auditor | Không | Có | Không | Không | Audit/đánh giá rủi ro, không tự deploy |

Ở nhóm nhỏ không thể luôn có đủ 6 người, nên phải chọn **compensating controls** như peer approval từ nhóm khác, signed release ticket và audit định kỳ.

## 10. Token, SSH keys và service identities: cấp ít nhất có thể

### 10.1. Lựa chọn credential theo công việc

| Nhu cầu | Credential phù hợp | Phạm vi tối thiểu |
| --- | --- | --- |
| Người dùng làm việc qua Git/HTTPS | **Atlassian API token** theo user + scopes | Chỉ quyền thực người đó có và scope cần |
| CI ngoài chỉ clone **một repo** | **Repository access token Read** hoặc read-only SSH access key | Một repo |
| Integration chỉ đọc PR | Repo/project access token scope Pull requests Read nếu API hỗ trợ | Không cần Write/Admin |
| CI cập nhật Code Insights/build status | Token có scopes ghi status/report đúng endpoint | Repo cụ thể, identity riêng |
| Release bot ghi version vào branch hạn chế | Quyền push theo branch/Pipelines write feature khi có | Đúng branch/source, không dùng workspace Admin |
| CI quản lý nhiều repo trong project | Project access token (Premium) nếu thật sự cần | Một project, scopes hẹp |
| Tool quản lý nhiều projects | Workspace access token (Premium) nếu không có giải pháp hẹp hơn | Workspace, thao tác cụ thể |
| Deploy tới cloud | **OIDC federation** + IAM role ngắn hạn khi khả dụng | Role theo repo/branch/environment |
| Truy cập registry cần credentials | Registry token có read-only hoặc publish scope | Đúng registry/image path |

### 10.2. Repository, project và workspace access tokens

[Access tokens](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/) nêu:

- **Repository access token** gắn với **một repo**, phù hợp nhất khi chỉ một repo cần.
- **Project access token** (Premium) có thể ảnh hưởng các repositories trong project.
- **Workspace access token** (Premium) có phạm vi cả workspace.
- Token được tạo với **limited scopes**, có thể có expiry, không thể xem lại giá trị sau khi tạo; muốn đổi quyền cần thay/recreate theo tài liệu.
- Token không thể dùng để đăng nhập tài khoản người dùng trên giao diện Bitbucket.
- Có giới hạn số token của từng phạm vi theo Atlassian (tài liệu hiện hành mô tả 25 cho mỗi workspace/project/repo).
- Token không tự có 2FA/2SV như người dùng; bảo vệ bằng **scope hẹp, lưu trữ bí mật, hạn dùng, rotation và policy thực thi**.

**Lời khuyên:** không dùng project/workspace token chỉ để GET một repo. Phạm vi rộng làm tăng blast radius khi token bị lộ.

### 10.3. Quyền scopes là quyền khác với vai trò con người

Tài liệu repository access-token permissions phân biệt:

- `repository` / repository Read: đọc source.
- `repository:write`: thay source.
- `repository:admin`: quản trị cấu hình, default reviewers, branch permissions và nhiều settings.
- Pull request scopes là nhóm riêng, **không nên suy repository Read tự gồm mọi quyền PR API**.
- Webhooks/Pipelines/Runners/API cũng có scopes riêng tùy token type.

**Không copy chuỗi scopes từ API token loại này sang access token loại khác** mà không đọc contract tương ứng. Atlassian API token (của user), OAuth scopes và resource access tokens có thể khác tên và granularity. Trước khi tạo token, mở docs của **API endpoint cần gọi** và chỉ cấp quyền tối thiểu cho thao tác.

### 10.4. Read-only repository access key cho clone

**Repository Access Key** là public SSH key được thêm vào repository để cho phép **clone/pull read-only** qua SSH; không phải user SSH key có quyền push.

Ứng dụng hợp lý:

- Build server chỉ cần checkout source code.
- Công cụ đọc dependencies/source của repo cụ thể.
- Một deploy process cần pull source nhưng không cần ghi.

Nhưng:

- Một key có thể được cấp cho nhiều repositories, vì vậy đánh giá blast radius nếu private key bị lộ.
- Không dùng read-only key cho push/merge, vì nó không được thiết kế để ghi.
- Bảo vệ private key, known-hosts, môi trường runner và rotation.
- Nếu service chỉ cần artifact deploy, cân nhắc **read-only package registry** thay vì clone toàn bộ source.

Nguồn: [Set up Repository Access keys on Linux](https://support.atlassian.com/bitbucket-cloud/docs/set-up-repository-access-keys-on-linux/).

### 10.5. API tokens thay app passwords: mốc 2026

Atlassian đã ngừng **tạo app passwords từ ngày 09/09/2025**; các app passwords còn lại **bị vô hiệu hóa ngày 09/06/2026**. Vì vậy vào **tháng 12/2026**, không xây integration mới dựa trên app password. Dùng **API tokens với scopes** hoặc resource access tokens/OIDC theo use case.

Cần phân biệt authentication syntax:

- Git qua HTTPS và REST API có thể có yêu cầu **username khác nhau** khi dùng API token. Đọc tài liệu riêng cho Git và REST.
- Không sử dụng mật khẩu tài khoản Atlassian cá nhân làm automation credential.
- Không đặt token trong clone URL committed vào scripts hoặc pipelines.
- Khi phát hiện hệ thống còn tham chiếu app password cũ, điều tra/migrate theo hướng dẫn, **không cấp Admin rộng hơn** để “sửa 401”.

Nguồn: [Revoke an App password](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/), [Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/).

### 10.6. OIDC cho cloud deployment

Thay vì lưu AWS/GCP/Azure access keys dài hạn trong repository variables, có thể dùng **Bitbucket Pipelines OIDC** theo hỗ trợ của cloud provider:

```yaml
pipelines:
  branches:
    main:
      - step:
          name: Validate release metadata
          script:
            - test -n "$BITBUCKET_COMMIT"
      - step:
          name: Production role exchange (outline)
          deployment: production
          trigger: manual
          oidc: true
          script:
            - test -n "$BITBUCKET_STEP_OIDC_TOKEN"
            - echo "OIDC identity available; cloud role exchange follows approved policy"
```

**Chỉ minh họa kiểm tra sự hiện diện**; không tự cấp cloud role hay deploy. Nhà cung cấp cloud cần **trust policy** hẹp theo repository, environment và claims được hỗ trợ. `oidc: true` không tự cấp IAM Admin và không thay thủ tục phê duyệt release.

## 11. 2SV/MFA, IP allowlisting và hạn chế private content

Cơ chế repository permissions là một lớp. Bitbucket Cloud còn có kiểm soát truy cập private content:

| Biện pháp | Điều kiện thông thường | Mục đích |
| --- | --- | --- |
| **2SV/MFA cá nhân** | Nên bật cho người dùng trên mọi plan | Giảm rủi ro account takeover |
| **Enforce 2SV cho workspace private content** | **Premium access control** | Chặn user chưa bật 2SV khi truy cập private repo |
| **IP allowlisting** | **Premium access control** | Giới hạn nguồn truy cập private content |
| **SSO/Atlassian Guard** | Theo tổ chức/subscription | Quản lý danh tính và chính sách truy cập |
| **Repository privacy** | Repo private/public | Giới hạn xem source |
| **Token scopes** | Từng token | Giới hạn automation actions |
| **Cloud IAM/network ACL** | Hạ tầng deploy | Giới hạn đích ngoài Bitbucket |

### 11.1. Bật 2SV và giới hạn theo IP

Người quản trị workspace Premium:

1. Xác minh workspace và subscription hỗ trợ **Access controls**.
2. Bật 2SV cho **tài khoản admin của chính mình** trước, tránh tự khóa quản trị.
3. Mở **Workspace settings → Access management → Access controls**.
4. Bật **Require two-step verification** cho private content nếu tổ chức đã chuẩn bị onboarding.
5. Nếu dùng allowlist, thêm IP/CIDR từ mạng/VPN **đã được network team xác nhận**.
6. Kiểm tra hành vi truy cập từ môi trường hợp lệ và không hợp lệ bằng tài khoản lab.
7. Có **break-glass** đã phê duyệt khi VPN/IdP lỗi để không làm gián đoạn quy trình incident.
8. Ghi và audit thay đổi; không thêm `0.0.0.0/0` rồi gọi đó là allowlist bảo mật.

**Giới hạn:** Atlassian cảnh báo IP/2SV access controls bảo vệ **private source/Git data**; một số metadata như PR title, comment, repo name **không nhất thiết được hạn chế giống hệt**. Không đặt secrets hoặc dữ liệu khách hàng vào PR title/comment.

### 11.2. 2SV không thay token governance

Token của bot/resource không tự “đăng nhập MFA” như người dùng. Mục tiêu là giảm quyền và lifetime, kiểm tra secret storage, cloud IAM, credential rotation và audit; không coi MFA trên tài khoản developer là bằng chứng token CI không thể bị lộ.

## 12. Audit logs, chứng cứ và giới hạn của khả năng kiểm toán

### 12.1. Hai kiểu bằng chứng cần phân biệt

| Nguồn | Loại thông tin | Không nên suy |
| --- | --- | --- |
| **Bitbucket workspace audit log** | Các sự kiện quyền/cấu hình workspace, project, repo được hỗ trợ | Không phải toàn bộ Git commits/diff |
| **Atlassian Guard audit** | Enterprise-level logs/sự kiện theo plan và org-linked workspace | Không bảo đảm mọi event/retention giống nhau |
| **Git history/commit API** | Ai commit, SHA, nội dung thay đổi | Không tự xác nhận ai phê duyệt deployment |
| **PR activity** | Author, reviewers, comments, approvals, merge events | Không chứa toàn bộ IAM state |
| **Pipelines/deployments** | Build run, commit, environment, trigger, outcome | Không thay cloud deployment logs |
| **Cloud IAM/registry audit** | Ai sử dụng role/token, push/deploy resource | Không thể suy hoàn toàn từ Bitbucket UI |

### 12.2. Workspace audit log

Theo [Bitbucket Cloud audit log events](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-audit-log-events/):

- **Workspace Settings → Security → Audit Log** cung cấp general audit log về một số sự kiện; không nhất thiết yêu cầu subscription Atlassian Guard cho mọi event chung.
- **Enterprise-level audit** có thể yêu cầu **Atlassian Guard** và liên kết workspace với Atlassian organization đúng.
- Các sự kiện audit **được rollout tăng dần**, không phải mỗi tenant đều nhìn giống nhau.
- Workspace audit log có thể giữ **30 ngày mặc định** theo tài liệu; retention của Guard và loại log khác cần kiểm tra riêng.
- Log có thể ghi group membership, quyền repository/project, branch restrictions, access keys, webhook changes và nhiều administrative actions.
- **Không** cung cấp đầy đủ lịch sử commits hoặc every repository content change; cần dùng Git/REST API và công cụ bổ sung nếu audit yêu cầu.

### 12.3. Các thay đổi quyền nên theo dõi

- Workspace admin/group mới hoặc bị xóa.
- Project/repository access được tăng từ Read → Write/Admin.
- Default access mới tạo repo được thay đổi.
- Branch restriction `main` bị nới hoặc xóa.
- Merge checks bị tắt hoặc đổi yêu cầu approvals/builds.
- Default reviewers bị thay đổi.
- Repo chuyển Private → Public.
- Repository access key, workspace/project/repo access token bị tạo/revoked (trong phạm vi log hỗ trợ).
- Pipelines variables, deployment permissions hoặc runner settings thay đổi; **kiểm tra nguồn log cụ thể**, không giả định mọi trường đều được audit ở mọi plan.
- External app/webhook được thêm, có quyền đọc source hoặc gửi dữ liệu ra ngoài.

### 12.4. Mẫu bằng chứng thay quyền

```text
Change ID: SEC-LAB-142
Time (UTC and timezone):
Requested by:
Approved by (independent person):
Executor:
Scope: workspace/project/repo/branch/environment
Previous access:
New access:
Reason & expiry:
Affected groups/tokens:
Verified by:
Access denied tests:
Audit event link / timestamp:
Rollback/revocation plan:
```

**Không đưa private tokens, recovery codes hoặc sensitive user identifiers vào audit ticket công khai.** Bằng chứng dùng tài khoản lab hoặc IDs đã redact theo policy.

## 13. Chu kỳ cấp, rà soát và thu hồi quyền

### 13.1. Onboarding theo vai trò

1. Xác thực danh tính/SSO và 2SV theo chính sách.
2. Xác định team, project và repo cụ thể cần dùng.
3. Thêm vào **groups theo nhiệm vụ**, không tự gán workspace Admin.
4. Cấp repo Read/Write tối thiểu; không cấp direct Write protected branches.
5. Với reviewer, thêm vào default/code owner process khi cần nhưng không nâng Admin.
6. Với deployer, cấp repo Write **chỉ nếu phải chạy Pipelines**, rồi allowlist đúng environment theo Premium.
7. Cho người mới hiểu protected branches và quy tắc báo cáo findings.
8. Thử **positive and negative access tests** bằng tài khoản ít quyền.
9. Đặt thời hạn review cho contractor hoặc temporary access.

### 13.2. Khi chuyển nhóm hoặc đổi vai trò

- Rút quyền của nhóm cũ **trước hoặc đồng thời** cấp quyền nhóm mới.
- Kiểm tra direct grants, multiple groups, project permissions và token/SSH keys cá nhân.
- Rà soát ownership của webhook, external CI integration, package registry credentials và cloud IAM.
- Không để người đã rời nhóm vẫn là reviewer/approved deployer của ứng dụng cũ.
- Với nhân sự mới quản trị production, yêu cầu đào tạo/quy trình release trước khi cho phép deploy.

### 13.3. Offboarding và incident

1. Disable/remove membership theo quy trình tổ chức và SSO policy.
2. Thu hồi direct repo/project/workspace grants.
3. Kiểm tra các groups khác mà người đó còn là thành viên.
4. Thu hồi **personal API tokens**, SSH public keys có liên quan, app grants và service credentials do họ sở hữu khi policy yêu cầu.
5. Chuyển ownership của bot và external integrations sang service identity bền vững, không để gắn vào tài khoản nghỉ việc.
6. Rotate secrets nếu từng được sử dụng chung hoặc có dấu hiệu bị sao chép.
7. Kiểm tra deployment permissions, branch exemptions và code owners/default reviewers.
8. Lưu audit evidence, xác minh **người đã rời không còn clone/push/merge/deploy** bằng công cụ kiểm tra được phê duyệt.
9. Rà soát lịch sử hành vi bất thường khi có chỉ dấu compromise.

### 13.4. Chu kỳ review định kỳ

| Tần suất ví dụ | Nội dung | Người phụ trách |
| --- | --- | --- |
| Mỗi lần onboarding/transfer/offboarding | Nhóm, direct grants, token/SSH, deployer | Team owner + IT/security |
| Trước mỗi release lớn | Reviewer/maintainer/deployer và artifact SHA | Release owner |
| Hàng tháng | Branch rule, prod deployment allowlist, bot scopes | Repo/platform admin |
| Hàng quý | Workspace/project/repo roles, admin count, orphan accounts | Governance/security |
| Sau sự cố | Chính sách, audit coverage, credential rotation | Incident commander |

Tần suất ở bảng là **khuyến nghị minh họa**, không phải yêu cầu Atlassian chung hay compliance standard. Thực tế tùy risk tier, thời hạn hợp đồng và tiêu chuẩn doanh nghiệp.

## 14. Ngoại lệ, quyền khẩn cấp và kiểm soát bù

### 14.1. Khi thiếu người để tách nhiệm vụ tuyệt đối

Nhóm ba người có thể không đủ để tách riêng repo admin, maintainer, security reviewer, production operator. Khi đó:

- Một người có thể giữ **hai vai trò nghiệp vụ**, nhưng thay đổi của họ phải có **review từ người khác** ở hành động nhạy cảm.
- Dùng release ticket và người phê duyệt bên ngoài repo nếu cần.
- Hạn chế Admin thường trực; cấp tạm khi xử lý sự cố và thu hồi sau.
- Lưu audit evidence rõ lý do, thời gian, quyền trước/sau.
- Có kiểm tra hậu sự cố khi cần break-glass.

### 14.2. Break-glass không phải shortcut hằng ngày

Mẫu hành động khẩn cấp:

```text
Incident severity: SEV-1 (giả định)
Reason: production outage, rollback required
Requestor: on-call engineer
Independent approver: incident commander / security owner
Temporary permission: deploy production environment only
Allowed artifact: last-known-good immutable digest
Expires at:
Observability: deployment log + cloud IAM audit
After-action: revoke temporary access, incident review
```

Đừng biến break-glass account thành user dùng hằng ngày, hoặc lưu token khẩn cấp trong pipeline YAML. Phải có quy trình phê duyệt và truy vết phù hợp khi hệ thống normal approvals đang outage.

### 14.3. Quy trình thay branch restrictions/merge checks

1. Ghi mục tiêu/ảnh hưởng của thay đổi.
2. Xuất/ghi lại config hiện hành (không lộ secrets).
3. Một admin đề xuất, một admin/governance reviewer khác xác nhận.
4. Thử trên repository/branch lab nếu có thể.
5. Thực thi trong thời gian đã được cho phép.
6. Kiểm tra **hành động bị chặn** và **hành động được phép** bằng tài khoản phù hợp.
7. Theo dõi audit và log CI trong khoảng nhạy cảm.
8. Nếu sai, rollback theo config trước đó và ghi lý do.

**Không tắt protected branch chỉ vì một CI check đang lỗi.** Điều tra scan/runner/merge status và dùng exception có owner/timebox nếu chính sách cho phép.

## 15. Cạm bẫy bảo mật thường bị hiểu sai

| Nhận định sai | Thực tế |
| --- | --- |
| “Developer có repo Write thì luôn push được main.” | Branch restrictions có thể chặn direct write theo branch. |
| “Read-only reviewer không approve PR được.” | Review là chức năng khác push; kiểm tra UI/permission riêng. |
| “Default reviewers bảo đảm PR phải có approval.” | Chỉ tự thêm reviewer; cần checks và enforcement phù hợp. |
| “PR author approve chính mình là đủ một required approval.” | Atlassian nói self-approval **không tính** vào required minimum approvals. |
| “Có merge check tức là bị chặn nếu không đạt.” | Nhiều plan có advisory; Premium mới enforce theo cấu hình. |
| “CI build xanh nghĩa tất cả security scans đã chạy.” | Cần kiểm tra **đúng gate và commit mới nhất**. |
| “Chặn PR merge tức không ai bypass được bằng Git push.” | Nếu direct-write được phép, có thể push merge commit bypass PR checks. |
| “Deployer chỉ cần Read repo vì nằm trong deployment allowlist.” | Với Bitbucket Pipelines, user cần ít nhất **Write** để trigger pipeline. |
| “Manual trigger chính là hai người ký release.” | Manual là thao tác; approval độc lập phải được thiết kế rõ. |
| “Deployment token đặt workspace Secured vẫn chỉ prod thấy.” | Scope workspace rộng, không tự hạn chế theo environment. |
| “Secured variable không thể bị code đọc.” | Script đã được cấp biến vẫn có thể truy cập và exfiltrate. |
| “Repository SSH access key có thể push nếu server admin tạo.” | Repository access key là **read-only**. |
| “Project/Workspace access token luôn tốt hơn repo token.” | Scope rộng hơn, thường **blast radius lớn hơn**, và có điều kiện Premium. |
| “App passwords vẫn dùng được như trước.” | App passwords đã bị tắt sau **09/06/2026**; dùng API token. |
| “2SV trên người dùng bảo vệ cả CI bot token.” | Token có rủi ro riêng, cần scopes/expiry/secrets management. |
| “IP allowlist khiến mọi metadata PR trở thành bí mật.” | Atlassian phân biệt private Git data và một số metadata. |
| “Xóa user khỏi một group tức đã mất mọi quyền.” | Có thể còn direct/project/other group grants. |
| “Bitbucket audit log lưu toàn bộ commit/diff mã nguồn.” | Không; dùng Git/REST + nguồn audit khác để truy vết code. |
| “Runner label prod là network firewall.” | Label chỉ chọn runner, không tự hạn chế egress/IAM. |
| “Có secret cloud IAM prod nên phải cho admin repository.” | Thao tác deploy dùng role hẹp, không yêu cầu repo Admin thường trực. |

## 16. Case study: nhóm Commerce tách người viết code, reviewer và deployer

### 16.1. Bối cảnh

Giả sử có một Bitbucket Cloud workspace:

```text
Workspace: acme-engineering
Project: commerce
Repository: checkout-api
Protected branch: main
Developer branch: feature/COM-142

Staging environment: staging
Production environment: production

Business flow:
  PR -> peer review + CI -> merge main
     -> staging smoke tests -> release approval
     -> production deployment -> monitoring
```

Nhóm có bảy người/tài khoản:

| Nhân vật (giả định) | Vai trò | Điều muốn làm |
| --- | --- | --- |
| An | Developer | Thực hiện COM-142, tạo PR |
| Bình | Peer Reviewer | Review code của An, approve khi đạt |
| Chi | Repository Maintainer | Merge PR đủ điều kiện vào main |
| Dũng | Repo Admin | Quản lý permissions/branch checks |
| Em | QA/Staging Deployer | Chạy staging và xác nhận smoke tests |
| Giang | Release Approver | Xác nhận kế hoạch phát hành và artifact |
| Hà | Production Deployer | Chạy prod deploy theo sự cho phép |
| `bot-checkout-ci` | CI service identity | Build/test/report; không thay policy |

Các nhân vật ở bảng có thể thuộc những nhóm khác nhau. Trong nhóm nhỏ hơn, một người có thể đảm nhiệm nhiều nhiệm vụ, nhưng vẫn cần **approval độc lập/compensating controls** khi quyền xung đột.

### 16.2. Ma trận trách nhiệm RACI đơn giản

Các chữ viết tắt:
- **R – Responsible:** người thực hiện.
- **A – Accountable:** người chịu trách nhiệm cuối.
- **C – Consulted:** người được tham vấn.
- **I – Informed:** người nhận thông tin.

| Công việc | Developer An | Reviewer Bình | Maintainer Chi | Admin Dũng | QA Em | Approver Giang | Deployer Hà |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Viết code và test | **R/A** | C | I | I | C | I | I |
| Review PR | C | **R/A** | C | I | I | I | I |
| Chạy checks | I | C | I | I | C | I | I |
| Merge sau checks | I | C | **R/A** | I | I | I | I |
| Thay branch policy | I | C | C | **R** | I | **A** | I |
| Deploy staging | I | I | C | I | **R/A** | I | I |
| Phê duyệt release | I | C | C | I | C | **R/A** | C |
| Deploy production | I | I | I | I | I | **A** | **R** |
| Rà soát audit sau release | I | C | I | C | I | **A** | C |

**RACI là thiết kế nghiệp vụ**, không có nghĩa Bitbucket Cloud tự thêm các role `A/R/C/I` vào Settings. Cần map sang groups/permissions và quy trình phê duyệt.

### 16.3. Cấu hình quyền thực tế

1. Repo `checkout-api`: **Private**.
2. An thuộc `commerce-dev-checkout` → repository **Write** (nhánh feature, không direct-write main).
3. Bình thuộc `commerce-reviewers` → repository **Read** hoặc Write nếu còn đóng góp code.
4. Chi thuộc `commerce-maintainers` → quyền **Merge via pull request** trên `main` theo branch restrictions.
5. Dũng thuộc nhóm repo admins nhỏ → **Admin** settings, không mặc nhiên là người merge/deploy.
6. Em có repo **Write** nếu cần kích hoạt Pipeline và được allowlist **staging**.
7. Hà có repo **Write** để run deployment và được allowlist **production** (nếu **Premium**).
8. Giang là người phê duyệt release nghiệp vụ, có thể chỉ cần Read và đọc evidence, **không** có quyền sửa code/production variables.
9. CI bot có credential đúng scope để clone/report, không `repository:admin`.

### 16.4. Một thay đổi đạt yêu cầu

```mermaid
flowchart TD
    A["An push feature/COM-142"] --> PR["Mở PR vào main"]
    PR --> B["Bình review độc lập"]
    PR --> CI["CI chạy trên HEAD mới nhất"]
    B --> DECISION{"Approve + no unresolved tasks?"}
    CI --> GATE{"Build/security gate PASS?"}
    DECISION -- "Không" --> STOP["Yêu cầu sửa, không merge"]
    GATE -- "Không" --> STOP
    DECISION -- "Có" --> MERGE{"Chi được merge & checks enforced?"}
    GATE -- "Có" --> MERGE
    MERGE -- "Không" --> STOP
    MERGE -- "Có" --> STAGE["Em deploy staging"]
    STAGE --> QA{"Smoke tests PASS?"}
    QA -- "Không" --> STOP
    QA -- "Có" --> APPROVAL["Giang approve release + digest"]
    APPROVAL --> PROD["Hà trigger production deploy"]
    PROD --> AUDIT["Audit & monitoring"]
```

Với Premium, chỉ cho phép nhóm prod deployer chạy deployment step và enforce merge checks. Nếu không có Premium, phải ghi rõ controls nào **chỉ advisory**, bổ sung approval/role cloud độc lập, và không khẳng định chính sách đã được sản phẩm chặn tự động.

### 16.5. Bốn lần kiểm thử phủ định

Trước khi xem policy “xong”, thực hiện trong **repository lab được phép**:

| Thử nghiệm | Kết quả mong muốn | Nếu thất bại |
| --- | --- | --- |
| An thử direct push vào protected main với account lab | **Bị từ chối** | Sửa branch write rule, xem grants khác |
| An tạo PR, không có Bình approve, Chi thử merge | **Không được merge** nếu Premium required checks; nếu chỉ advisory, ghi risk | Bật enforcement hoặc tăng quy trình kiểm soát |
| Em có Write, được staging nhưng không có trong prod deploy allowlist | Staging **được**, production **bị từ chối** trên Premium | Kiểm tra deploy environment/permissions |
| Hà được prod allowlist nhưng không có Repo Write | **Không thể trigger** deploy chỉ nhờ allowlist | Cấp đúng Repo Write theo nhu cầu, không cấp Admin |

Không thử `git push`/`deploy` có thể gây hại trên production. Dùng branch và environment lab, xác nhận tài khoản test không có credential thật.

### 16.6. Khi phát sinh sự cố

Giả sử Hà chạy sai image digest:

- Không tự sửa `bitbucket-pipelines.yml` trực tiếp trên `main` để deploy lại chưa review.
- Dùng rollback/redeploy workflow được phép và artifact còn hợp lệ.
- Giang hoặc incident commander xác nhận quyết định, giữ evidence.
- Đối chiếu Pipeline run, deployment event, digest và cloud audit logs.
- Nếu token production có dấu hiệu bị lộ, isolate/rotate/revoke đúng scope.
- Sau sự cố xem liệu quyền và approvals có đã được cấu hình phù hợp hay bị bypass.

## 17. Bài thực hành: thiết kế và kiểm chứng phân quyền tối thiểu

### 17.1. Môi trường thực hành

**Chỉ dùng workspace/repository thử nghiệm** hoặc mô phỏng trên giấy nếu không có quyền admin. Không tạo token thật/nhóm production, không thay protected branch của nhóm khác và không thử bypass trên repo production.

```text
Workspace lab: acme-sod-lab
Project lab: commerce-lab
Repository lab: checkout-api-training
Branch chính: main
Source branch: feature/COM-142
Environments: staging, production (chỉ tên lab)
Sample roles: developer, reviewer, maintainer, deployer
```

Chuẩn bị:
- Repo riêng tư được cho phép sử dụng.
- Workspace/project/repo admin trong lab nếu cần đổi permissions.
- Ít nhất hai tài khoản thử có phạm vi quyền khác nhau, hoặc bảng mô phỏng.
- Không dùng secrets/credentials production.
- Pipelines cấu hình mẫu `build`/`staging`/`production` nếu gói hỗ trợ.
- Ghi subscription và bật Premium/enforcement **chỉ khi tenant thật sự có**.

### 17.2. Bài A — Xác định từng quyền

1. Xác định developer cần repository **Write** để push branch cá nhân.
2. Cho reviewer mức **Read** nếu chỉ cần review; không cấp Admin.
3. Cấp cho maintainer khả năng **Merge via PR** trên `main`, tránh direct Write nếu không cần.
4. Tách repo admin quản lý settings khỏi release approver nghiệp vụ.
5. Chọn prod deployer có **Repo Write + production deployment permissions** nếu Premium.
6. Định nghĩa bot chỉ cần clone/đọc status và chọn đúng token/read-only key.
7. Liệt kê quyền nào **không được cấp** cho từng vai trò, kèm lý do.

### 17.3. Bài B — Cấu hình groups

1. Tạo nhóm `lab-developers`, `lab-reviewers`, `lab-maintainers`.
2. Đặt default repository access ở mức tối thiểu.
3. Cấp nhóm vào đúng project/repo, không cấp quá rộng workspace.
4. Kiểm tra bằng user thử có nhiều grants để minh họa effective permissions.
5. Ghi lại quyền trước/sau bằng bảng và timestamp (không chụp bí mật/token).
6. Thu hồi một grant và xác minh **các grants khác có thể vẫn tồn tại**.

### 17.4. Bài C — Protected branch và merge checks

1. Tạo **branch restriction** cho `main` tại repo lab.
2. Tách Write access và Merge via PR.
3. Thêm default reviewer khác PR author.
4. Thiết lập điều kiện test/build trên **commit mới nhất**.
5. Nếu Premium, bật required enforcement; nếu không, ghi **advisory**.
6. Kiểm tra trực quan người không được push main và người được merge có điều kiện.
7. Thử tạo commit B sau khi commit A được approve và xác minh policy review/CI tương ứng.
8. Kiểm tra restrictions wildcard có overlap không.

### 17.5. Bài D — Staging/production separation

1. Tạo `staging` và `production` như **lab environments**.
2. Định nghĩa một biến **không nhạy cảm**, ví dụ `API_BASE_URL` khác ở hai môi trường.
3. Đảm bảo step `deployment: staging` nhận giá trị staging, step `deployment: production` nhận giá trị production.
4. Đặt `trigger: manual` ở production step **sau** một step build/verify.
5. Nếu Premium, thêm allowed staging/prod deployers khác nhau, ghi kết quả kiểm thử.
6. Cho phép user lab có Repo Write nhưng **không** có prod allowlist thử kích hoạt production **trong lab**; ghi kết quả bị từ chối.
7. Giải thích manual step **không phải** hai người ký approve.
8. Không đưa token hoặc cloud credentials thật vào bài thực hành.

### 17.6. Bài E — Credentials và access review

1. So repository access token Read với workspace access token về blast radius.
2. Giải thích vì sao repository **SSH access key** dùng được clone nhưng không push.
3. Chọn API token/scopes phù hợp cho một automation chỉ đọc PR, có expiry.
4. Lập checklist thu hồi quyền khi người thay team.
5. Xác định nơi xem audit log thay đổi group/branch.
6. Phân biệt log quyền và Git commits/deployment events.
7. Ghi cách rotate token và ai có trách nhiệm giữ secret.

### 17.7. Rubric đánh giá

| Tiêu chí | Bằng chứng |
| --- | --- |
| Least privilege | Mỗi quyền gắn đúng nhiệm vụ/tài nguyên/thời hạn |
| Phân tách SoD | Không một người tự đề nghị, tự duyệt, tự deploy mà không có kiểm soát |
| Workspace/project/repo | Phân biệt phạm vi và inheritance |
| Nhóm | Không cấp rải rác từng người khi có group phù hợp |
| Branch | Direct Write và Merge via PR được tách |
| Review | Có independent reviewer và kiểm tra commit mới |
| Merge checks | Hiểu advisory và Premium enforce |
| CI | Gate fail trên build hiện tại, không dùng status cũ |
| Deployment | Manual khác approved; staging/prod roles khác nhau |
| Token | Scope tối thiểu, không chung admin token |
| Secure variables | Secrets ở scope hợp lý, không in logs |
| 2SV/IP | Xác minh plan và bảo vệ private content |
| Audit/offboarding | Có evidence và thu hồi cả direct grants |
| Positive access | Đúng người được làm |
| Negative access | Người không có quyền bị từ chối |
| Tính trung thực | Ghi UNKNOWN khi thiếu quyền/gói để kiểm chứng |

## 18. Chẩn đoán lỗi phân quyền và tách nhiệm vụ

| Triệu chứng | Nguyên nhân hay gặp | Cách kiểm tra |
| --- | --- | --- |
| Người không thuộc nhóm dev vẫn có Write | Direct grant, project/workspace group khác | Tìm mọi nguồn cấp quyền |
| Xóa khỏi group nhưng vẫn clone được | Còn Read từ group khác/direct/token | Kiểm tra effective access, revoke token |
| User chỉ Read không chạy được Pipelines deploy | Cần ít nhất repository Write để trigger | Cấp Write đúng repo nếu nhiệm vụ thật sự cần |
| Người có Write không push được main | Branch write restriction | Dùng feature branch + PR; không gỡ rule bừa |
| Maintainer không merge được PR | Merge via PR restriction hoặc approvals/checks | Kiểm tra role + branch rules + CI state |
| PR author tự approve nhưng merge check vẫn thiếu approval | Self-approval không tính | Thêm reviewer độc lập |
| Default reviewer chưa approve mà PR vẫn merge | Chưa yêu cầu approval hoặc chỉ advisory | Cấu hình checks/enforcement |
| Bật “minimum builds” mà scanner bị skip | Check chỉ đếm successful builds | Composite gate hoặc custom required mechanism |
| Merge checks đỏ nhưng vẫn có Merge | Gói không enforce hoặc policy sai | Xem Premium/Prevent merge settings |
| PR hiển thị MERGED dù checks fail | Direct Git push/merge bypass | Khóa direct Write protected branch |
| Build PASS trên commit A, PR đang ở B | CI chưa chạy latest commit hoặc status stale | Re-run trên B và cập nhật review |
| Prod step tự động chạy | Quên `trigger: manual` hoặc pipeline thiết kế sai | Review YAML sau PR; không chỉ dựa manual |
| Prod step manual nhưng ai cũng bấm được | Chưa có deployment permissions hoặc không Premium | Kiểm tra gói, allowed users/branches, cloud IAM |
| User có trong prod allowlist nhưng không thể deploy | Chỉ có repo Read; cần Write | Kiểm tra cả hai lớp |
| Staging nhận prod token | Đặt secret scope workspace/repo hoặc tên trùng | Chuyển về deployment scope, rotate |
| CI bot được phép sửa branch settings | Token có scope Admin rộng | Thu hồi, tạo lại với scopes hẹp |
| App password 401 sau 06/2026 | App password đã ngừng hoạt động | Dùng API token đúng loại/scopes |
| Repo access key clone được nhưng push fail | Access key SSH chỉ Read | Dùng cơ chế Write có kiểm soát nếu cần |
| Token có scope Read nhưng API PR 403 | PR scope khác repository scope | Đọc API endpoint required scopes |
| 2SV access controls không bật được | Không Premium hoặc admin chưa bật 2SV của mình | Kiểm tra plan/account |
| User từ IP lạ không clone private repo | Workspace Premium IP allowlist | Kiểm tra VPN/NAT/allowlist hợp lệ |
| Audit log thiếu commit/diff | Audit log không phải Git commit history | Kết hợp Git/REST và PR activity |
| Không thấy vài audit events | Rollout hoặc quyền subscription khác nhau | Kiểm tra docs tenant/Guard và retention |
| Người nghỉ việc vẫn là deployer | Deployment allowlist/group khác, service identity | Offboarding đầy đủ |
| Reviewer được cấp Admin để xử lý PR | Nhầm quyền review với quyền cấu hình | Rút Admin, cấp Read/Write phù hợp |
| Không ai có thể merge/deploy khi nghỉ phép | Quá ít người đủ điều kiện hoặc policy thiếu backup | Thiết kế người thay thế và break-glass audit |
| Runner có label prod, nhưng job vào LAN toàn bộ | Network ACL không hạn chế | Tách runner pool, kiểm soát network/IAM |
| Biến Secured không hiện value khi xem UI | Đây là hành vi bảo vệ | Không thử reveal, replace/rotate nếu cần |

### 18.1. Quy trình xử lý từ ít rủi ro đến nhiều rủi ro

1. Xác định **ai** bị thiếu/thừa quyền, **ở scope nào**, **hành động gì**.
2. Xem cấp repo/project/workspace và groups/direct grants trước.
3. Nếu liên quan `main`, xem branch restrictions và overlap, không bỏ kiểm soát trước.
4. Nếu PR, xem author/reviewer, SHA mới nhất, build/approval/tasks và plan enforcement.
5. Nếu deployment, kiểm tra Repo Write, allowed env users/branches, `deployment:` trong YAML và cloud IAM.
6. Nếu bot/API, kiểm tra token type, scope, expiry và identity, không in credential.
7. Nếu access từ ngoài mạng, kiểm tra 2SV, Premium IP controls và SSO.
8. Ghi reason/time, dùng **lab/tài khoản test** tái hiện kết quả được phép/bị chặn.
9. Với lỗi thật, sửa **ít quyền nhất có thể**, không mở Admin toàn cục.
10. Readback config/evidence, ghi ticket và lịch rà soát.

## 19. Checklist đưa quyền vào sản xuất

| # | Kiểm tra | Người xác nhận | Trạng thái |
| --- | --- | --- | --- |
| 1 | Workspace/project/repo đúng, repo privacy được duyệt | Workspace/repo owner | PASS/FAIL/UNKNOWN |
| 2 | Workspace admins được giới hạn và có 2SV | Security/governance | PASS/FAIL/UNKNOWN |
| 3 | Default groups/repo access không mở quá rộng | Workspace admin | PASS/FAIL/UNKNOWN |
| 4 | Project Create/Admin chỉ cấp người quản lý | Project owner | PASS/FAIL/UNKNOWN |
| 5 | Developer chỉ Write repo/branch cần dùng | Repo owner | PASS/FAIL/UNKNOWN |
| 6 | Reviewer độc lập được thêm, không cần Admin | Tech lead | PASS/FAIL/UNKNOWN |
| 7 | Main/release branch khóa direct push và force push | Repo admin | PASS/FAIL/UNKNOWN |
| 8 | Merge via PR chỉ maintainer được phép | Repo admin | PASS/FAIL/UNKNOWN |
| 9 | Build/approval/task checks khớp latest commit | CI owner | PASS/FAIL/UNKNOWN |
| 10 | Có ghi rõ advisory hoặc Premium-enforced status | Repo admin | PASS/FAIL/UNKNOWN |
| 11 | Prod deployment chỉ đúng người/branch nếu Premium | Release owner | PASS/FAIL/UNKNOWN |
| 12 | Prod credentials/roles không có trong PR builds | Platform/security | PASS/FAIL/UNKNOWN |
| 13 | Manual trigger + release approval độc lập | Release owner | PASS/FAIL/UNKNOWN |
| 14 | Bot/token/SSH keys có scopes hạn chế, expiry/rotation | Integration owner | PASS/FAIL/UNKNOWN |
| 15 | Runner/network tách môi trường nhạy cảm | Platform owner | PASS/FAIL/UNKNOWN |
| 16 | Có audit logs/PR/build/deploy evidence đủ nhu cầu | Security/auditor | PASS/FAIL/UNKNOWN |
| 17 | Offboarding/backup approver/break-glass đã định nghĩa | Governance owner | PASS/FAIL/UNKNOWN |
| 18 | Đã test **positive và negative access** bằng tài khoản lab | Tester độc lập | PASS/FAIL/UNKNOWN |

**PASS** phải có bằng chứng; **UNKNOWN** khi chưa có quyền/không có tính năng để kiểm chứng. Không đổi UNKNOWN thành PASS vì “đáng lẽ Bitbucket sẽ chặn”.

## 20. Câu hỏi tự kiểm tra

1. Least privilege và separation of duties khác nhau thế nào?
2. Vì sao Write repository không đồng nghĩa được push vào `main`?
3. Repo Admin có quyền gì mà reviewer thường không cần?
4. Project permission `Create` làm tăng rủi ro gì?
5. Tại sao default group access cần kiểm tra trước khi tạo repo private?
6. Người thuộc nhiều nhóm sẽ thế nào nếu chỉ bị xóa khỏi một nhóm?
7. Branch **Write access** khác **Merge access via PR** như thế nào?
8. Vì sao PR merge checks không thể thay thế hoàn toàn branch restrictions?
9. Tại sao PR vẫn có thể MERGED sau direct Git push dù checks chưa đạt?
10. Có nên cấp bot repository Admin chỉ để cập nhật build status không?
11. Default reviewers khác yêu cầu minimum approval như thế nào?
12. Author tự approve PR có tính vào minimum approvals không?
13. Vì sao commit mới sau approval có thể cần review lại?
14. Build check trên commit A có bảo đảm commit B an toàn không?
15. Tại sao “một build PASS” chưa bảo đảm SAST/SCA đã chạy?
16. Merge checks trên Standard/Free và Premium khác nhau thế nào?
17. `trigger: manual` có phải cơ chế duyệt độc lập không?
18. Deployment permissions có trên plan nào?
19. Một người có Repo Read nhưng nằm trong prod allowlist có chạy Pipelines deployment được không?
20. Một deployment variable có tự xuất hiện trong PR step thường không?
21. Vì sao không nên đặt production token ở workspace variables?
22. Secured variable có ngăn script độc hại exfiltrate secret không?
23. Repository SSH access key có push vào repo được không?
24. Token repo/project/workspace khác nhau về blast radius như thế nào?
25. Vì sao việc cấp API token scopes phải dựa theo endpoint cụ thể?
26. App passwords còn hoạt động sau 09/06/2026 không?
27. 2SV và IP allowlisting bảo vệ private content theo điều kiện gói nào?
28. IP allowlisting có tự làm PR titles/comments thành dữ liệu mật không?
29. Bitbucket audit log có cung cấp toàn bộ Git commit history không?
30. Vì sao cần kết hợp PR/Pipelines/deployments với cloud IAM audit khi điều tra release?
31. Khi người rời team, những nguồn quyền nào cần thu hồi?
32. Khi không đủ nhân sự tách vai trò, có thể áp dụng compensating controls nào?
33. Tại sao runner label không phải firewall rule?
34. Test quyền phải bao gồm hai loại kết quả positive và negative nào?
35. Khi policy chỉ advisory, báo cáo quản trị phải ghi trạng thái nào?

## 21. Tài liệu tham khảo chính thức

### Phân quyền workspace, project và repository

- [Atlassian — Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/): repository Read/Write/Admin.
- [Atlassian — Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/): workspace members và nhóm.
- [Atlassian — Organize workspace members into groups](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/): default access, group membership và repository inheritance.
- [Atlassian — Configure project permissions](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/): Read/Write/Create/Admin và quản lý access của project.
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): direct Write vs PR Merge, branch patterns và overlapping restrictions.
- [Atlassian — Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/): branch restrictions ở project và Pipelines write access.
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/): default reviewers, merge restrictions và custom checks.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): approvals/builds/tasks, latest commit, Premium enforcement.
- [Atlassian — Why a PR is merged despite failing merge checks](https://support.atlassian.com/bitbucket-cloud/kb/why-a-pull-request-is-merged-despite-failing-the-merge-checks/): direct Git merge/push bypass nếu Write không bị hạn chế.

### Pipelines, deployment và credentials

- [Atlassian — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/): môi trường Test/Staging/Production, vars và dashboard.
- [Atlassian — Set custom deployment permissions](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/): Premium, repo Admin cấu hình, người dùng cần Repo Write để chạy.
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): secured variables và scope theo workspace/repo/deployment.
- [Atlassian — Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): YAML, branch/PR, manual steps và deployment.
- [Atlassian — Access tokens](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/): repository/project/workspace token scopes/expiry/Premium.
- [Atlassian — Repository access-token permissions](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-token-permissions/): granular scopes đọc/ghi/admin, PR/webhooks/Pipelines.
- [Atlassian — Repository access keys on Linux](https://support.atlassian.com/bitbucket-cloud/docs/set-up-repository-access-keys-on-linux/): SSH read-only clone/pull.
- [Atlassian — Revoke an app password](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/): chuyển sang API tokens và mốc 2025/2026.
- [Atlassian — Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/): token tạm/cloud trust policy.

### 2SV/MFA, access controls và audit

- [Atlassian — Control access to private content in a workspace](https://support.atlassian.com/bitbucket-cloud/docs/control-access-to-private-content-in-a-workspace/): Premium 2SV/IP allowlisting, giới hạn bảo vệ private source.
- [Atlassian — Manage two-step verification](https://support.atlassian.com/atlassian-account/docs/manage-two-step-verification-for-your-atlassian-account/): 2SV cá nhân và recovery.
- [Atlassian — Bitbucket Cloud audit log events](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-audit-log-events/): audit workspace/admin, Guard, event coverage và retention.
- [Atlassian — Audit log activities database](https://support.atlassian.com/security-and-access-policies/docs/audit-log-activities-database/): taxonomy log sự kiện Atlassian/Bitbucket.
- [Atlassian — What activities does the audit log include?](https://support.atlassian.com/security-and-access-policies/docs/accessing-audit-log-activities/): phân quyền và phạm vi log theo product/license.
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): sử dụng branch restrictions cùng review/merge checks trong quy trình.

> **Ghi nhớ:** **Quyền ít nhất** nghĩa là mỗi người/bot chỉ có thể làm đúng công việc trên đúng tài nguyên trong thời gian cần thiết. **Tách nhiệm vụ** nghĩa là quản trị policy, phê duyệt code và phát hành production có cơ chế kiểm soát độc lập. Trong Bitbucket Cloud, phải kết hợp **groups + repository/project access + branch restrictions + independent review + latest-commit CI + Premium enforcement khi có + deployment permissions + scoped secrets/IAM + audit/offboarding**. Quyền được cấu hình chỉ đáng tin khi bạn đã kiểm chứng cả hành động **được phép** và hành động **bị từ chối**; không dùng một bước manual hay cảnh báo PR làm bằng chứng rằng kiểm soát đã được enforce.
