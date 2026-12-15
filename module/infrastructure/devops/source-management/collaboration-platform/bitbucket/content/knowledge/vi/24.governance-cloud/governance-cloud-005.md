# Chuẩn hóa cấu hình project và repository trong nhiều nhóm

## Mục tiêu bài học

Trong mô-đun **COLLABORATION_BITBUCKET**, người học tổ chức cộng tác phát triển trên Bitbucket Cloud bằng workspace, repository Git, phân quyền, branch, pull request (PR), code review, merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật. Khi một workspace có nhiều đội và hàng chục hoặc hàng trăm repository, mỗi đội tự cấu hình theo một cách sẽ gây ra **configuration drift**: repository A yêu cầu review nhưng B cho merge thẳng; service C bật CI còn D chưa bảo vệ nhánh; một nhóm mới tạo repo trong project sai nên nhận quyền rộng hơn dự kiến.

Bài học thuộc chương **Quản trị Cloud** và giải quyết câu hỏi: **Làm thế nào thiết kế, áp dụng, kiểm tra và duy trì một bộ tiêu chuẩn cấu hình project/repository thống nhất mà vẫn cho phép từng nhóm có ngoại lệ hợp lý?**

Sau khi hoàn thành, bạn có thể:

1. Phân biệt **workspace, project, repository** và các mức cấu hình Bitbucket Cloud.
2. Tạo một **baseline** cho quyền, tên nhánh, pull request, reviewer, merge checks, CI, secrets, webhook, runner và bảo mật.
3. Hiểu cái gì **áp dụng trực tiếp từ project**, cái gì có **inheritance/override riêng**, và cái gì chỉ cấu hình được ở **repository hoặc workspace**.
4. Biết rằng **project branch restrictions không thể bị nới lỏng chỉ bằng rule của repository**, trong khi project default reviewers hoặc merge strategies có hành vi tùy loại cấu hình.
5. Lập quy trình tạo/chuyển repository giữa project, kiểm tra tác động quyền và thay đổi settings.
6. Đo configuration drift, xây ma trận kiểm thử, lập quy trình phê duyệt ngoại lệ và khôi phục.
7. Dùng giao diện và REST API **theo hướng đọc/kiểm kê**, không tự động sửa hàng loạt khi chưa có phê duyệt.
8. Thực hành phân loại cấu hình, xử lý repository lệch chuẩn và lập kế hoạch rollout nhiều đội.

> **Phạm vi:** Bài sử dụng **Bitbucket Cloud** (không phải Bitbucket Data Center), theo tài liệu Atlassian được kiểm tra tại **15/12/2026**. Tên workspace `team-platform`, projects, groups và repositories đều là ví dụ giả lập. Quyền, giá gói, đường dẫn giao diện, modules và REST scopes có thể thay đổi; kiểm tra lại tài liệu chính thức trước khi áp dụng. Không đổi quyền, tắt bảo vệ nhánh hoặc tự động cập nhật nhiều repository trên workspace thật để thử bài.

## 1. Vì sao tiêu chuẩn hóa quan trọng trong workspace nhiều đội?

### 1.1. Mỗi repository là một ranh giới thay đổi

Một workspace có thể gồm:

~~~text
Workspace: team-platform
│
├── Project: CORE
│   ├── orders-api
│   ├── payment-api
│   └── shared-contracts
│
├── Project: MOBILE
│   ├── mobile-ios
│   └── mobile-android
│
└── Project: PLATFORM
    ├── infrastructure-live
    ├── ci-templates
    └── internal-tools
~~~

Giả sử mỗi nhóm tự cấu hình:

| Chủ đề | `orders-api` | `mobile-ios` | `infrastructure-live` |
| --- | --- | --- | --- |
| Nhánh chính | `main` | `master` | `main` |
| Direct push | Chặn trên main | Cho phép nhiều người | Chỉ platform được phép |
| Review | 2 approvals | Không bắt buộc | 2 approvals + platform |
| CI | Build/test | Chạy thủ công | Validate IaC |
| Secrets | Deployment-scoped | Repository-scoped | Workspace-scoped lâu năm |
| Merge strategy | Squash | Merge commit | Merge commit |
| Webhook | Đã kiểm kê | Không rõ owner | URL cũ không ai quản |
| Fork | Private với hạn chế | Không kiểm tra | Cho phép theo mặc định |

Một số khác biệt là **hợp lý theo loại dự án**; một số là **lỗi quản trị**. Mục tiêu không phải ép mọi repo giống hệt nhau, mà đặt ra **mức tối thiểu bắt buộc** và **biến thể được phê duyệt**.

### 1.2. Những rủi ro của configuration drift

- Repo mới vô tình để **Public** hoặc bật fork ngoài ý muốn.
- Nhánh `main` không có branch restrictions, người có Write có thể force push hoặc xóa nhánh.
- Reviewer không được thêm vào PR hoặc không có ai chịu trách nhiệm code.
- Merge check chỉ hiển thị cảnh báo trong gói hiện tại, không thực sự chặn merge.
- CI tests chạy cho commit cũ thay vì **last commit** của PR.
- Pipelines variables dùng chung trên workspace bị lộ cho quá nhiều repository.
- Webhook, access token hoặc self-hosted runner không có owner và thời hạn.
- Repository được chuyển project nhưng nhóm không đánh giá lại project permissions và branch restrictions.
- Project thay đổi merge strategy nhưng repository đã tồn tại vẫn giữ override cũ.
- Chưa có inventory, rất khó chứng minh yêu cầu bảo mật được áp dụng trên toàn workspace.

### 1.3. Tiêu chuẩn hóa là một chu trình

~~~mermaid
flowchart TD
    A["Xác định baseline và owners"] --> B["Phân loại projects / repositories"]
    B --> C["Tạo mẫu cấu hình và policy"]
    C --> D["Thử sandbox + kiểm tra tác động"]
    D --> E["Triển khai theo nhóm nhỏ"]
    E --> F["Đo trạng thái hiệu lực / drift"]
    F --> G{"Đạt baseline?"}
    G -->|"Có"| H["Review định kỳ / onboarding repo mới"]
    G -->|"Chưa"| I["Điều tra và sửa hoặc duyệt ngoại lệ"]
    I --> F
    H --> F
~~~

**Điểm quan trọng:** Một tài liệu chuẩn viết xong không tự thay đổi Bitbucket settings. Cần owner, cơ chế áp dụng, kiểm chứng và báo cáo lệch chuẩn.

## 2. Ba tầng tổ chức: workspace → project → repository

### 2.1. Workspace là phạm vi tổ chức

Workspace là nơi tập hợp projects, repositories, người dùng và một số cấu hình chung như:

- Workspace membership/groups và quyền quản trị.
- Workspace access controls (một số khả năng chỉ có ở Premium).
- Workspace Pipelines variables và workspace runners.
- Workspace-level integrations/tokens theo chức năng được hỗ trợ.
- Các cài đặt governance mở rộng như **custom Forge merge checks** theo cấp workspace khi tính năng/gói cho phép.

**Không suy luận mọi cài đặt của repository đều có workspace-level default**. Một số settings (ví dụ URL webhook, deployment environment, forking, Pipelines YAML) vẫn cần quản lý riêng.

### 2.2. Project nhóm các repositories cùng ranh giới quản trị

Project giúp nhóm repositories phục vụ một sản phẩm, chức năng hoặc ranh giới truy cập. Theo Atlassian, project settings có các nhóm:

- **Project permissions** cho users và groups.
- **Project branch restrictions** và merge checks theo nhánh/pattern.
- **Project branching model**.
- **Project default reviewers**.
- **Project merge strategy**.
- Project details, access keys và metadata.

Dùng project để quản trị **những yêu cầu chung áp dụng cho nhiều repositories**, không chỉ làm folder hiển thị.

### 2.3. Repository chứa mã và nhiều setting riêng

Ở repository thường có:

- Mức **Private/Public**, chính sách fork, project được gắn.
- **Default branch**, branch restrictions chi tiết, override của project settings khi có hỗ trợ.
- Pull request settings, reviewers, merge strategies, default PR description.
- Git code `.bitbucket/CODEOWNERS` và `.bitbucket/teams.yaml`.
- `bitbucket-pipelines.yml`, caches, deployment environments/variables và runner labels.
- Repository variables, access tokens/keys, webhooks, repository links và ứng dụng tích hợp.
- Signed commits (tính năng/gói phù hợp), merge checks và CI status.

Chuyển repository vào một project **không có nghĩa** nội dung Git sẽ được Bitbucket viết lại theo template. Những file như `README.md`, `CODEOWNERS` và `bitbucket-pipelines.yml` vẫn là **mã trong repository** cần quản lý qua commit/PR.

### 2.4. Tầng nào là nguồn sự thật?

| Hạng mục | Nơi cấu hình phù hợp | Khi áp dụng nhiều repo cần lưu ý |
| --- | --- | --- |
| Danh tính và nhóm | Workspace / Atlassian Administration | Quyền nhân sự và số thành viên riêng với repo ACL |
| Quyền Read/Write/Create/Admin cho tập repo | **Project permissions** | Có tác dụng đối với **cả repositories hiện có và mới** |
| Hạn chế nhánh chung của project | **Project branch restrictions** | Được enforce trên mọi repo thuộc project |
| Cách đặt tên branch types | Project branching model | Kiểm tra repository **inheritance state** |
| Default reviewers chung | Project default reviewers | Repository settings có thể quy định khác |
| Default merge strategy | Project merge strategies | Repo mới nhận theo project; repo chuyển vào cần kiểm tra/bật inherit |
| Private/Public và fork policy | Repository; project privacy có ràng buộc | Không có “project private” thay cho kiểm tra từng repo |
| CODEOWNERS, README, PR template, Pipelines YAML | File trong Git repository | Dùng template + PR, **không tự kế thừa project** |
| CI variables dùng chung | Workspace/repository/deployment | Scope và precedence khác nhau |
| Deployment permissions/secrets | Repository deployment environments | Không tự thay thế merge checks |
| Webhook integrations | Repo/workspace theo chức năng | Owner, endpoint và secret cần kiểm kê |
| Self-hosted runner | Repository/workspace | Labels không phải cơ chế phân quyền |
| Custom Forge merge checks | Workspace/project/repo khi gói hỗ trợ | Required check cấp cao không thể tắt ở cấp thấp |

**Tổng kết:** Không có “một nút chuẩn hóa mọi repository”. Chọn đúng cơ chế cho mỗi loại setting.

## 3. Thiết kế phân loại và baseline cho nhiều nhóm

### 3.1. Đặt danh mục repository theo độ quan trọng

Một policy nội bộ có thể có ba mức:

| Mức | Ví dụ | Yêu cầu tối thiểu |
| --- | --- | --- |
| **Tier A — Critical** | Payment, identity, production IaC | Private, hạn chế Write/Admin, PR review chặt, kiểm tra build, deployment approvals |
| **Tier B — Service** | API/worker nội bộ | Private, review, CI, branch restrictions, owner và secrets riêng |
| **Tier C — Sandbox** | Demo, học tập, thử nghiệm | Dùng account/repo riêng, không có production secrets, owner và vòng đời rõ |

Đây là **mô hình do tổ chức tự quy định**, không phải các tier mặc định của Bitbucket Cloud. Có thể gọi `critical`, `standard`, `experimental` hoặc tên phù hợp khác.

### 3.2. Những thành phần baseline nên có

Đề xuất 12 nhóm yêu cầu:

1. **Ownership:** mỗi repository có team owner, technical owner và backup.
2. **Metadata:** tên, mô tả, project, visibility, chủ đề/bộ phận.
3. **Permissions:** groups được cấp quyền đúng, số Admin tối thiểu.
4. **Branch policy:** bảo vệ `main`/`release/*`, chặn force/delete và direct push không được phép.
5. **PR policy:** reviewer, CODEOWNERS, yêu cầu approvals và tasks.
6. **Merge checks:** successful builds trên last commit, không có unresolved checks, enforce khi gói hỗ trợ.
7. **Merge strategy:** squash/merge commit theo loại repo.
8. **CI:** `bitbucket-pipelines.yml`, code/test/security checks bắt buộc.
9. **Secrets:** phạm vi repository/deployment phù hợp, không hardcode.
10. **Integrations:** webhooks, access tokens, runners có owner, scopes, rotation.
11. **Release:** tags, artifact provenance và deployment permissions.
12. **Audit:** thay đổi policy có ticket/phê duyệt, kiểm tra drift định kỳ.

Không nhất thiết cùng một owner thực hiện cả 12 mục. Nhóm Security đặt baseline; Platform cung cấp template/automation; các product teams chịu trách nhiệm chất lượng mã và exceptions hợp lệ.

### 3.3. Mẫu policy khái niệm

Ví dụ **file chuẩn nội bộ**, **không phải** cú pháp mà Bitbucket tự đọc:

~~~yaml
# example-governance-policy.yml
# CONVENTION ONLY - not an official Bitbucket settings file.
policy_version: "2026.12"
workspace: team-platform

tiers:
  critical:
    repository_private: true
    main_branch: main
    prohibit_force_push: true
    require_pull_request: true
    required_approvals: 2
    require_successful_builds_last_commit: true
    require_all_tasks_resolved: true
    deployment_approval: true

  standard:
    repository_private: true
    main_branch: main
    prohibit_force_push: true
    require_pull_request: true
    required_approvals: 1
    require_successful_builds_last_commit: true

exceptions:
  approval_required: true
  expires_after_days: 90
  owner_required: true
~~~

**Cảnh báo:** Đây là bản mô tả mong muốn phục vụ kiểm toán/automation nội bộ, không có tác dụng nếu chỉ commit. Muốn enforcement phải cấu hình **đúng settings trong Bitbucket Cloud** và xác minh gói có hỗ trợ.

### 3.4. Chọn chính sách chung nhưng vẫn linh hoạt

| Bắt buộc toàn nhóm | Có thể tùy chỉnh theo repository |
| --- | --- |
| Main/release branches không bị xóa/force push ngoài quy trình | Prefix `feature/` hoặc `topic/` theo convention |
| Có reviewer thực sự có quyền đọc mã | Danh sách CODEOWNERS theo file/directory |
| Có CI checks bắt buộc theo loại mã | Ngôn ngữ/framework và test command |
| Secrets không lộ vào Git/log | Tên deployment variables hoặc cloud identity |
| Có owner, backup và lịch rà soát | Merge strategy khi repo cần giữ lịch sử đặc biệt |
| Không tắt yêu cầu bảo mật bằng repo override | Phần mở rộng riêng đã được Security phê duyệt |

Mục tiêu là **chuẩn hóa nguyên tắc**, không ép nhóm mobile chạy kiểm thử Maven hoặc nhóm backend dùng Xcode.

## 4. Tạo project đúng cách để chuẩn hóa ngay từ đầu

### 4.1. Xác định ranh giới project

Trước khi tạo project, hỏi:

- Các repository này có cùng owner, mức độ nhạy cảm và người cần truy cập không?
- Cùng một rule branch/merge áp dụng hợp lý không?
- Nhóm có cùng lịch review và cấu trúc release không?
- Có nhóm ngoài tổ chức hoặc nhà thầu chỉ được xem một phần mã không?
- Nếu một thành viên được `Project Write`, **họ có nên được Write vào mọi repo của project?**
- Project cần public hay private? Có repo đang Public không?

Nếu câu trả lời về quyền khác quá nhiều, **tách project** sẽ an toàn hơn việc gắn tất cả vào một project lớn rồi cố dùng repository exceptions.

### 4.2. Tạo project trên Cloud

Theo Atlassian:

1. Workspace admin chọn **Create → Project**.
2. Đặt `Name` ngắn, phản ánh team/sản phẩm.
3. Xác nhận `Key` là định danh project, ví dụ `CORE`; dùng naming convention và tránh đổi không cần thiết.
4. Ghi `Description`: owner, mục đích, mức bảo mật, nhóm.
5. Chọn **This is a private project** nếu phù hợp.
6. Tạo project rồi cấu hình **Project permissions, Branch restrictions, Default reviewers, Branching model, Merge strategies**.
7. Chỉ sau khi baseline được kiểm tra, tạo/di chuyển repositories vào project.
8. Ghi project owner/backup và ngày kiểm tra lại.

**Lưu ý privacy:** Theo Atlassian, **private project chỉ chứa private repositories**. Public project vẫn có thể chứa private repositories; public project name/metadata không đồng nghĩa source code bên trong đều public.

### 4.3. Giới hạn và điều kiện cần kiểm tra

Tài liệu tạo project nêu ví dụ giới hạn:

- **30 project default reviewers**.
- **70 project branch restrictions**.
- Mỗi branch restriction tối đa **20 users** và **10 groups**.

Các con số này có thể thay đổi theo sản phẩm/gói. Khi policy cần nhiều hơn, tránh nhân bản hàng chục quy tắc cá nhân; dùng **groups**, phân chia project và tối giản patterns. Không tự viết automation tạo hàng trăm branch restrictions mà không xem quota/limits.

### 4.4. Sử dụng project key có hệ thống

Đề xuất quy ước:

~~~text
CORE     Các service nền tảng nghiệp vụ
MOBILE   Mobile apps
PLAT     Infrastructure & developer tooling
SEC      Security tooling
LAB      Repository học tập/sandbox
~~~

Một project key nên dễ phân biệt, không chứa dữ liệu mật và không thay đổi tùy tiện. Trong REST API, project thường được định danh qua `{project_key}`, cần chọn đúng workspace để tránh nhầm hai project trùng key ở hai workspaces khác nhau.

## 5. Project permissions: chuẩn hóa quyền trên tất cả repository

### 5.1. Bốn mức quyền có thứ bậc

Bitbucket Cloud project permissions gồm **Read, Write, Create, Admin**. Theo Atlassian, quyền cao hơn bao gồm quyền thấp hơn:

| Project permission | Quyền chính | Điều cần nhớ |
| --- | --- | --- |
| **Read** | Đọc nội dung của mọi repository trong project | Không tự cho phép push |
| **Write** | Đọc và ghi nội dung mọi repository trong project | Không tự vượt branch restrictions |
| **Create** | Tạo repository trong project, đồng thời có Write/Read trên các repo | **Không** chỉ là “được tạo repo”, phạm vi rộng hơn |
| **Admin** | Quản trị project và repositories bên trong, settings và permissions | Rất nhạy cảm; cần ít owner |
| **None / không cấp** | Không cấp quyền qua project | Có thể còn quyền từ repo/group khác |

**Quan trọng:** `Create` bao gồm `Write` và `Read`; không cho nhân viên phụ trách provisioning Create nếu họ không nên có Write vào tất cả mã của project. Cân nhắc tách service/provisioning identity hoặc phân công project khác.

### 5.2. Project permission áp dụng cho repo hiện có và repo mới

Atlassian xác nhận **project permissions áp dụng cho tất cả repositories thuộc project, cũ và mới**. Người có Repo Admin có thể **xem** project permissions được áp dụng, nhưng **không sửa** quyền kế thừa ở cấp repository.

Ví dụ:

~~~text
Project CORE
  group core-dev:   Project Write
  group core-audit: Project Read
  group core-admin: Project Admin

Repos:
  orders-api (đã tồn tại)
  payments-api (đã tồn tại)
  billing-api (mới tạo)

core-dev nhận quyền Write ở cả ba repos theo Project Write.
~~~

Nhưng điều này **không xóa** những quyền repository trực tiếp đã tồn tại. Khi cần thu hồi, phải kiểm tra cả project, group, workspace và repository permissions.

### 5.3. Cách cấu hình project permissions

1. Workspace → **Projects → View all projects**.
2. Chọn project đúng.
3. Chọn dấu **More actions (…) → Settings** cạnh tên project.
4. Dưới **General**, mở **Project permissions**.
5. Chọn **Add users or groups**.
6. Chọn group, ví dụ `core-dev` hoặc `core-audit`.
7. Chọn mức Read/Write/Create/Admin theo baseline.
8. Lưu, đối chiếu danh sách quyền và kiểm tra 2 repository đại diện.
9. Ghi ticket/owner đã phê duyệt.
10. Định kỳ rà soát cả quyền **direct** của repo để phát hiện khoản cấp dư.

Đối với thay đổi nhiều groups/users, UI có chức năng bulk edit/remove **trong project**. **Không** lạm dụng bulk edit cho toàn workspace khi chưa kiểm tra danh sách chọn.

### 5.4. Ví dụ ma trận quyền nhiều nhóm

| Group | CORE | MOBILE | PLAT | Lý do |
| --- | --- | --- | --- | --- |
| `core-dev` | Write | None | Read nếu cần | Phát triển dịch vụ CORE |
| `mobile-dev` | Read | Write | None | Chỉ phụ thuộc API public của CORE |
| `platform-ci` | Read | Read | Write | Quản lý template/tooling, không tự deploy production |
| `security-audit` | Read | Read | Read | Đánh giá độc lập |
| `core-owners` | Admin | None | None | Quản trị CORE |
| `workspace-admins` | Theo vai trò cao | Theo vai trò cao | Theo vai trò cao | Chỉ người thực sự phải quản workspace |

**Cảnh báo:** Đây là thiết kế đề xuất, không phải quyền tự tạo bởi Bitbucket. Với dữ liệu đặc biệt nhạy cảm, thay vì cấp project Read rộng, cấp repository Read hẹp hoặc tách project.

### 5.5. Dấu hiệu cấp quyền sai

- Developer QA bất ngờ có Write vào repo backend nhạy cảm vì được thêm vào `Project Write`.
- Nhóm “provision repositories” có `Create` và do đó có Write vào toàn project.
- Xóa Repo Write của một người nhưng họ vẫn push được do **Project Write**.
- Chuyển repo sang project có group Admin rộng hơn mà không review quyền.
- User không thấy project trong UI do membership hoặc chưa có quyền phù hợp.

Không xử lý bằng cách đổi repo thành public hay tắt restrictions. Phải truy nguồn quyền ở **cấp cao nhất** rồi xử lý theo approval.

## 6. Project branch restrictions: kiểm soát nhánh trên mọi repository

### 6.1. Tại sao không cấu hình từng repo?

Với một project gồm 25 repositories, nếu người quản trị tạo 25 bộ rule khác nhau, khả năng drift tăng. **Project branch restrictions** cho phép đặt quy tắc write/merge trên project và Bitbucket thực thi trên **mọi repository thuộc project**.

Ví dụ baseline cho `main`:

- Cấm force push hoặc delete branch trong các trường hợp policy yêu cầu.
- Hạn chế direct push.
- Chỉ nhóm release maintainers được merge qua PR.
- Đặt merge checks tối thiểu cho code review và build result.
- Có thể thêm restrictions theo `release/*`, `hotfix/*` hoặc branch types.

### 6.2. Đường dẫn cấu hình

1. Mở **Projects → project → More actions (…) → Settings**.
2. Chọn **Branch restrictions**.
3. Chọn **Add a branch restriction**.
4. Chọn branch name, pattern hoặc branch type.
5. Cấu hình write access, merge access và merge checks.
6. Lưu.
7. Kiểm tra ít nhất một repo đang có `main` và một repo có nhánh tương ứng `release/*`.
8. Ghi change ticket cùng lý do, scope và test evidence.

Project branch restrictions được thực thi như restrictions ở repository và **không phải một gợi ý văn bản**. Nhưng hiệu lực merge check phụ thuộc plan và tùy chọn enforcement.

### 6.3. Project rule không thể bị repo nới lỏng

Atlassian có KB: **Cannot override project level merge check at repository level**. Nếu project quy định chặt hơn, một repo không thể đơn giản tạo rule “Everyone can merge” để bỏ qua giới hạn cấp project.

Ví dụ:

~~~text
Project CORE:
  main chỉ nhóm core-release được merge qua PR.
  main yêu cầu 2 approvals.

Repo orders-api:
  local rule: Everyone with repository access can merge.
  local check: 0 approvals.

Kết quả:
  Không tự suy ra repo đã nới lỏng project policy.
  Hiệu lực phải thỏa các restrictions áp dụng ở cấp project.
~~~

**Không áp dụng phép toán “repo override project” một cách máy móc cho branch restrictions.** Với rules chồng lấn, Atlassian có các quy tắc ưu tiên cụ thể; phải kiểm tra effective behavior thay vì dựa trên thứ tự cấu hình trong UI.

### 6.4. Branch glob và vùng chồng lấn

Ví dụ:

~~~text
main
release/*
hotfix/*
feature/*
*
~~~

- Rule `main` bảo vệ nhánh tích hợp.
- Rule `release/*` bảo vệ các nhánh phát hành.
- Rule `*` có thể khớp nhiều nhánh và **chồng lấn** với rule cụ thể.
- Một branch có thể chịu ảnh hưởng của **nhiều restrictions**.

Một policy quá rộng có thể khiến cả team không push được. Ví dụ rule deny write cho `*` cộng với rule chưa cấp exception rõ ràng cho `main` có thể chặn cả người bootstrap repo.

**Không sửa rule production bằng cách thử ngẫu nhiên.** Tạo project sandbox và dùng tài khoản thử có quyền khác nhau để xác minh.

### 6.5. Quan hệ với Pipelines write access

Atlassian hỗ trợ branch restriction cho phép **Pipelines từ source branch cụ thể** đẩy cập nhật vào nhánh protected, với yêu cầu scopes `read:git:bitbucket` và `write:git:bitbucket` của step.

Ứng dụng:

- Job phiên bản hóa tự tạo commit changelog.
- Release automation cập nhật version file.
- Bot quản lý dependency có quy trình review.

Tuy nhiên, đây là **ngoại lệ nhạy cảm**. Chỉ cho phép source branch tin cậy, bảo vệ YAML/branch của pipeline đó và kiểm tra script không bị PR chưa review sửa để đẩy mã trực tiếp. Không bật mọi branch vì “CI cần chạy”.

## 7. Merge checks: cảnh báo khác với bắt buộc

### 7.1. Merge checks là gì?

Merge checks kiểm tra điều kiện của PR trước khi merge:

- Số approvals tối thiểu.
- Approvals của default reviewers.
- Không có `Changes requested`.
- Không còn unresolved PR tasks.
- Số builds thành công cho **last commit** và không có builds thất bại, theo lựa chọn.
- Số commit source branch đang đứng sau destination branch.
- Reset approvals khi source thay đổi.
- Custom Forge merge checks khi được hỗ trợ.

### 7.2. Premium quyết định khả năng enforce built-in merge checks

Theo Atlassian:

- Các gói không có chế độ enforce có thể **cảnh báo** khi merge checks chưa đạt, nhưng người có quyền vẫn có thể merge.
- **Bitbucket Cloud Premium** có tùy chọn **Prevent a merge with unresolved merge checks** để thực sự ngăn merge khi checks bắt buộc chưa đạt.
- Một số merge checks nâng cao cũng chỉ có ở Premium.
- Không gắn nhãn “enforced” cho policy chỉ hiện cảnh báo trên UI.

Đây là khác biệt quan trọng giữa **documented desired state** và **effective enforcement**.

### 7.3. Mẫu baseline merge checks

| Điều kiện | Standard services | Critical services |
| --- | --- | --- |
| Approvals | 1 | 2 hoặc hơn theo policy |
| Default reviewer approvals | Theo yêu cầu | Có owner độc lập nếu policy yêu cầu |
| Unresolved tasks | Không còn | Không còn |
| Successful builds | Ít nhất 1 cho last commit | Build/test/security được kiểm soát đầy đủ |
| Failed build | Không cho phép theo check được chọn | Không cho phép |
| Reset approvals sau code change | Cân nhắc | Khuyến nghị, gói phù hợp |
| Enforcement | Kiểm tra plan; cảnh báo chưa đủ | Premium với `Prevent a merge...` |
| Exception | Có approval + expiry | Approval thêm từ Security/Platform |

Không dùng một CI job `echo ok` chỉ để đáp ứng “1 passing build”. Merge check đánh giá trạng thái build, nhưng **chất lượng build step** phụ thuộc nội dung YAML và scripts. Bảo vệ `bitbucket-pipelines.yml` bằng PR review phù hợp.

### 7.4. Custom Forge merge checks ở nhiều cấp

Bitbucket Cloud có **custom merge checks** do Forge app cung cấp. Theo tài liệu:

- Có thể cấu hình ở **workspace, project và repository**, khi tính năng/gói phù hợp.
- **Required** check ở cấp cao được kế thừa; cấp dưới không thể tắt check Required đó.
- Các cấp có thể có checks bổ sung, thậm chí cùng một loại check xuất hiện tại nhiều cấp cho kết quả độc lập.
- Workspace/project-level settings và required custom checks là khả năng **Premium**.

Do đó, custom checks là lựa chọn cho tổ chức muốn policy chặt trên nhiều teams, nhưng đòi hỏi **app owner**, governance cho scopes, lifecycle và availability. Không có app Forge là không tự có một custom check mới.

## 8. Project branching model: chuẩn hóa tên nhánh nhưng phải kiểm tra inheritance

### 8.1. Quy ước nhánh điển hình

Theo Atlassian:

| Branch type | Prefix gợi ý | Mục đích |
| --- | --- | --- |
| Development | `main` hoặc `develop` | Nhánh tích hợp |
| Production | Tên theo workflow | Nhánh nguồn của release production |
| Feature | `feature/` | Tính năng |
| Release | `release/` | Chuẩn bị bản phát hành |
| Bugfix | `bugfix/` | Sửa lỗi |
| Hotfix | `hotfix/` | Sửa lỗi khẩn cấp |

Project branching model giúp Bitbucket gợi ý tạo branch và PR phù hợp. Nó **không tự tạo branch, bắt buộc Git naming convention hoặc bảo vệ branch** chỉ bằng một setting. Để hạn chế push/merge phải kết hợp branch restrictions.

### 8.2. Cấu hình tại project

1. Workspace → Projects → chọn project.
2. More actions (…) → Settings.
3. Trong **Workflow**, chọn **Branching model**.
4. Đặt development/production branch và prefix của branch types.
5. Lưu với quyền phù hợp; tài liệu nêu **workspace admin** cần thiết cho cấu hình branching model cấp project.
6. Kiểm tra repository đã inherit và các nhánh thực tế tồn tại.
7. Kiểm tra lại rule branch restrictions theo branch types sau thay đổi.

### 8.3. Inheritance không được giả định cho mọi repo

Project branching model có thể được **kế thừa** bởi repository khi bật cơ chế inherit. Nhưng repo có thể đang dùng cấu hình riêng; việc đổi project settings không chứng minh repo đã dùng mô hình mới.

Atlassian cung cấp REST:

~~~http
GET https://api.bitbucket.org/2.0/workspaces/{workspace}/projects/{project_key}/branching-model
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/branching-model
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/effective-branching-model
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/override-settings
~~~

Đây là **mẫu đường dẫn chỉ đọc**, chưa gồm auth. Phải dùng quyền/scopes tương ứng; đáng chú ý endpoint `override-settings` yêu cầu scope quản trị repository trong tài liệu. Không tự gắn nhãn mọi GET là “không cần quyền admin”.

### 8.4. Default delete-source-branch là lựa chọn riêng

Project có thể đặt **Delete source branch by default** khi merge PR; theo tài liệu mặc định là Off và việc bật chỉ áp dụng lựa chọn mặc định cho **PR được tạo sau khi thay đổi**. Người merge có thể bỏ chọn tùy quyền/branch restrictions.

**Không coi “xóa branch sau merge” là policy lưu trữ bắt buộc** nếu chỉ bật checkbox default. Với repo critical, bảo vệ release/hotfix branches theo policy trước khi bật chế độ dọn branch tự động.

## 9. Project merge strategy: mới tạo và chuyển vào không giống nhau

### 9.1. Vì sao cần thống nhất merge strategy?

Một số quy ước:

| Chiến lược | Ảnh hưởng lịch sử | Khi dùng |
| --- | --- | --- |
| **Squash** | Gom thay đổi PR thành một commit | Dễ xem lịch sử tính năng |
| **Merge commit** | Giữ graph và commits của PR | Truy vết nhánh/release phức tạp |
| **Fast-forward** | Lịch sử tuyến tính khi điều kiện Git phù hợp | Nhóm cần linear history |

Tên và tập strategy thực tế tùy UI/repository settings. Không tự coi mọi gói/PR đều có đủ lựa chọn.

### 9.2. Cấp project hỗ trợ default strategy

Project admin có thể mở **Project settings → Workflow → Merge strategies**, chọn **Default merge strategy** rồi Save.

Theo Atlassian:

- Repo **tạo mới** trong project nhận default merge strategy từ project.
- Với repository **đã tồn tại rồi được thêm/chuyển vào project**, phải vào repository và **bật kế thừa project settings** để áp dụng.
- Repository có thể đang dùng custom strategy/override; phải kiểm tra.

### 9.3. Thử nghiệm để phát hiện lệch chuẩn

~~~text
Project CORE:
  Default merge strategy: Squash

Repo A mới tạo trong CORE:
  Actual strategy: Squash (đã xác minh)

Repo B từng thuộc LAB và được chuyển vào CORE:
  Actual strategy: Merge commit
  Inheritance: chưa bật theo project

Kết luận:
  Không thể nói tất cả CORE repos đã chuẩn chỉ vì project=Squash.
  Phải đối chiếu Repo B và chủ động inherit theo kế hoạch.
~~~

**Không đổi merge strategy đồng loạt khi nhóm đang release** nếu sẽ gây khó tương thích với các công cụ, commit conventions hoặc audit workflow hiện có. Cần rollout theo nhóm và rollback plan.

## 10. Project default reviewers và CODEOWNERS

### 10.1. Project default reviewers

Project admin có thể chọn **Project settings → Pull Requests → Default reviewers → Add reviewers**.

- Project default reviewers là những người được thêm tự động vào PR của các repositories trong project, **trừ khi repo settings quy định khác**.
- Người được chọn phải là **workspace member** và có ít nhất **Read project permission**, theo Atlassian.
- Số lượng default reviewers có giới hạn theo dự án.
- Chỉ thêm người thực sự có khả năng review; không biến mọi PR thành danh sách 30 người không ai chịu trách nhiệm.

### 10.2. Repository default reviewers và project settings

Ví dụ:

~~~text
Project CORE:
  Default reviewers: core-architecture-team

Repo payments-api:
  Default reviewers repo-specific: payments-maintainers

Policy:
  Kiểm tra UI và PR thực tế xem repo sử dụng reviewer set nào.
  Không giả định luôn là union hoặc luôn là override cho mọi trường hợp.
~~~

Project default reviewers có hành vi “unless otherwise specified in repository settings” theo tài liệu. Vì vậy **phải thử** một PR nháp mới trong repo cụ thể sau khi thay đổi để biết danh sách reviewer được thêm như mong muốn.

### 10.3. CODEOWNERS theo đường dẫn tệp

Để chọn reviewer theo mã thay đổi, mỗi repo có thể chứa `.bitbucket/CODEOWNERS`:

~~~text
# .bitbucket/CODEOWNERS - ví dụ sandbox
* @team-platform/core-reviewers
services/payments/** @team-platform/payment-owners
infra/** @team-platform/platform-reviewers
~~~

- File ở **`.bitbucket/CODEOWNERS`** tại root.
- Rules có cú pháp gần `.gitignore`.
- **Rule khớp sau cùng có ưu tiên cao hơn** khi nhiều rule cùng khớp một file.
- Bitbucket đọc CODEOWNERS từ **destination branch** của PR.
- Group ownership có các chiến lược chọn reviewer như `random`, `all` và `least_busy` khi cấu hình.
- Default reviewers và CODEOWNERS reviewers theo tài liệu có cơ chế **bổ sung**, nhưng cần kiểm tra danh sách PR thực tế và loại reviewer.

Không tự cho rằng PR thêm CODEOWNERS lên feature branch sẽ áp dụng reviewer ngay khi PR **target `main`** nếu `main` chưa có file mới.

### 10.4. Reviewer assignment khác merge enforcement

| Cơ chế | Có thêm reviewer? | Có tự chặn merge khi reviewer chưa approve? |
| --- | --- | --- |
| Project default reviewers | Có, theo settings | Không |
| Repository default reviewers | Có, theo settings | Không |
| CODEOWNERS | Có, theo file/path | Không |
| Merge check minimum approvals | Không thay danh sách reviewer | Cảnh báo hoặc enforce tùy gói/policy |
| Custom Forge required merge check | Theo logic app | Có thể enforce khi Premium và đã cấu hình |

Do đó, một policy **“mọi PR cần hai approvals”** phải gồm **cơ chế thêm reviewer hợp lý + merge check phù hợp**, không chỉ khai báo CODEOWNERS.

## 11. Repository privacy, fork policy và signed commits

### 11.1. Project private không miễn kiểm tra repo privacy

Atlassian nêu:

- **Private project** chỉ chứa **private repositories**.
- **Public project** có thể chứa private repositories.
- Repository **Public** có thể được bất kỳ ai xem/fork.
- Repository **Private** chỉ người có quyền mới xem được, và có thể đặt chính sách fork riêng.

Trong baseline, cần ghi cả:

~~~text
Project visibility: Private / Public
Repository is_private: true / false
Fork policy: theo yêu cầu cộng tác/đối tác
Owner of privacy change: Security + Repo admin
~~~

Không chuyển một repository chứa secret/history nhạy cảm sang Public để “dễ truy cập”. Một khi dữ liệu đã public, chuyển lại Private không thu hồi các bản copy đã được clone/fork.

### 11.2. Quy tắc fork theo nhu cầu

Các trường hợp:

- Nhóm nội bộ cộng tác bằng branch trong cùng repo: không nhất thiết cần fork.
- Đối tác ngoài dùng fork: phải đánh giá quyền, dữ liệu private và quy trình PR.
- Repo public: fork công khai có thể xảy ra; không coi fork setting private áp dụng tương đương.
- Hạ tầng hoặc source có secrets/hardcoded credentials: cần xử lý secret trước khi nghĩ tới fork.

Để kiểm tra: **Repository settings → Repository details → Access level / Forking** theo giao diện.

### 11.3. Signed commits

Bitbucket Cloud hỗ trợ yêu cầu **signed commits** theo điều kiện gói/tính năng. Đây là cấu hình ở repository được Atlassian tài liệu hóa. Nếu baseline Critical yêu cầu ký commit:

1. Kiểm tra plan và tính năng khả dụng.
2. Đánh giá người và automation có hỗ trợ ký commit.
3. Bật trên repo sandbox trước.
4. Thử push ký/không ký, PR, merge commit và bot CI.
5. Bật rollout theo nhóm có thông báo trước.

**Không bật bắt buộc signed commits hàng loạt** khi release automation chưa thể ký; có thể chặn công việc hợp lệ.

## 12. Pipelines: tiêu chuẩn hóa file cấu hình và variables

### 12.1. `bitbucket-pipelines.yml` là mã trong repository

Project không tự áp một `bitbucket-pipelines.yml` chung lên mọi repository. Có thể dùng:

- Starter repository/template do Platform duy trì.
- PR mẫu để thêm file chuẩn khi tạo repo mới.
- Shared Pipelines hoặc cơ chế cấu hình dùng chung được Bitbucket hỗ trợ, nếu phù hợp plan và workflow.
- Kiểm tra tự động rằng repo có các jobs bắt buộc.
- Merge checks đòi build statuses của last commit.

Không chỉ đặt file template trong repository `ci-templates` rồi suy ra mọi repo khác đã inherit.

### 12.2. Pipeline mẫu an toàn

Ví dụ cho một repository có `README.md`:

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Validate repository metadata
        script:
          - test -s README.md
          - echo "Metadata present"

  pull-requests:
    '**':
      - step:
          name: PR baseline checks
          script:
            - test -s README.md
            - echo "Run real unit and security checks in production CI"
~~~

Ví dụ chỉ minh họa luồng, **không phải kiểm tra bảo mật đủ mạnh**. Trong repo thực tế, phải thay bằng test theo ngôn ngữ, lint, SAST/dependency scan và kiểm tra artifact tương ứng. Đừng để một job `echo` trở thành bằng chứng duy nhất cho merge checks.

### 12.3. Precedence của Pipelines variables

Atlassian mô tả thứ tự ưu tiên:

~~~text
Pipeline variable
  > Deployment variable
    > Repository variable
      > Workspace variable
~~~

Giải thích:

- **Workspace variables:** cấu hình dùng chung nhiều repos; cần workspace admin.
- **Repository variables:** thay giá trị cho riêng repository; repo admin quản lý.
- **Deployment variables:** tách theo test/staging/production; có thể override repo/workspace.
- **Pipeline variables:** biến tùy run/định nghĩa có ưu tiên cao theo cơ chế tài liệu hóa.

### 12.4. Thiết kế scope secret tránh drift

| Giá trị | Scope nên cân nhắc | Lý do |
| --- | --- | --- |
| Tên môi trường/phương thức log không bí mật | Workspace hoặc YAML | Dễ dùng chung |
| API URL riêng của service | Repository/deployment | Môi trường khác giá trị |
| Cloud production credential | Deployment, secured/OIDC nếu có | Giới hạn quyền và phạm vi |
| Token publish package một repo | Repository hoặc native scoped credentials | Không cho mọi repo dùng chung |
| Registry read-only token dùng chung | Workspace nếu thực sự cần và được phê duyệt | Kiểm tra tác động nhiều repository |
| Release version | Pipeline artifact/version input | Không hardcode vào secret |

**Secured variables không đồng nghĩa an toàn tuyệt đối** khi pipeline script không đáng tin hoặc in biến qua dạng biến đổi. Không đặt credential rộng ở workspace nếu chỉ một repo cần.

### 12.5. Runners và self-hosted boundary

- Workspace runner có thể phục vụ nhiều repos, repository runner hẹp hơn.
- `runs-on` labels giúp scheduler chọn runner, **không phải quyền security**.
- Nhóm có quyền sửa Pipelines YAML có thể thay script chạy trên runner được cấp.
- Nếu runner có network access vào production, phải kiểm tra quyền deploy, secret scope và PR branch behavior.
- Mọi runner có owner, phiên bản, loại, labels và runbook bảo trì.
- Không bật `on-fail: ignore` cho kiểm tra chất lượng/bảo mật bắt buộc chỉ để pipeline xanh.

## 13. Webhooks, tokens và tích hợp cần có owner

### 13.1. Một webhook bỏ quên cũng là configuration drift

Ví dụ:

~~~text
Repo orders-api
  webhook: https://ci-old.example.invalid/bitbucket
  event: repo:push
  owner: unknown
  auth/secret: unknown
  created: years ago
~~~

Vấn đề không chỉ là URL cũ: webhook có thể gửi metadata mã, commit/PR details và tạo công việc bên ngoài theo sự kiện. Cần:

1. Kiểm kê endpoint, events, owner và mục đích.
2. Xác định hệ thống nhận còn được duy trì.
3. Kiểm tra HTTPS, xác thực và event verification theo loại webhook.
4. Thiết kế retries/idempotency khi nhận event.
5. Xóa/disable theo change process, không làm mất CI quan trọng.
6. Rà soát định kỳ hoặc khi team/repo được chuyển giao.

### 13.2. Access tokens và keys

Đề xuất bảng inventory:

| Credential | Scope | Owner | Expiry/rotation | Usage |
| --- | --- | --- | --- | --- |
| Repository access token | Repo `orders-api` | CI owner | Theo policy | Git/API trong repo |
| Project access token | Project `CORE` | Platform | Theo policy | Công việc chung có quyền hẹp |
| Workspace access token | Workspace `team-platform` | Workspace admin | Theo policy | Quản trị/CI được duyệt |
| Deploy key SSH | Một repo hoặc scope hỗ trợ | Bot/CI owner | Theo policy | Git clone |
| Runner registration credential | Một runner UUID | Platform | Theo lifecycle | Agent kết nối Bitbucket |

**Không lưu giá trị token trong inventory.** Chỉ lưu tên/reference trong secret manager, owner, scope, quyền, thời hạn và trạng thái.

### 13.3. Tránh tạo bot accounts không cần thiết

Khi cần automation đọc/ghi Git/API, kiểm tra loại token/tính năng Bitbucket hỗ trợ để cấp quyền **theo tài nguyên**. Không tạo một workspace member “robot-admin” dùng chung nếu có thể dùng token scope hẹp, có expiry, rotation và audit.

Tuy nhiên, một số API quản trị có giới hạn loại token được phép gọi; không đoán access token nào cũng thay được user API token. Phải xem scope và endpoint cụ thể.

## 14. Tạo repository mới theo chuẩn (golden path)

### 14.1. Không mở quyền và CI cùng lúc mà không kiểm tra

Quy trình mẫu:

~~~text
Yêu cầu tạo repository
        ↓
Chọn project + tier + owner
        ↓
Kiểm tra project permissions và restrictions
        ↓
Tạo repo Private trong đúng project
        ↓
Xác nhận default branch/branching model/merge strategy
        ↓
Thêm README, CODEOWNERS, Pipelines YAML bằng PR
        ↓
Kiểm tra reviewers, build statuses, secrets/runner
        ↓
Thử quyền Read/Write/Merge trên sandbox
        ↓
Ghi inventory + nhận bàn giao
~~~

### 14.2. Checklist provisioning

1. **Request:** mô tả mục đích, team owner, người duyệt và loại dữ liệu.
2. **Placement:** chọn project tương ứng với mức nhạy cảm và quyền chung.
3. **Naming:** ví dụ `orders-api`, `orders-worker`; không dùng tên chứa tài liệu nội bộ nhạy cảm.
4. **Privacy:** mặc định Private nếu không được duyệt Public.
5. **Admin:** tối thiểu hai người chịu trách nhiệm hoặc một group quản trị phù hợp.
6. **Project ACL:** kiểm tra các groups nhận Read/Write/Create/Admin từ project.
7. **Branch:** tạo `main`; kiểm tra project branch restrictions có cho bootstrap không.
8. **Inheritance:** kiểm tra branching model và merge strategy, không tin project baseline đã đủ.
9. **Reviewers:** project default reviewers, repo override, CODEOWNERS.
10. **CI:** có kiểm tra thực sự, merge check phản ánh last commit.
11. **Secrets:** dùng scope hẹp, không mở production variables cho PR chưa review.
12. **Integration:** webhook, tokens, runner có owner.
13. **Audit:** ghi ngày tạo, template version và evidence.
14. **Release:** xác định tag/release/deployment policy nếu cần.

### 14.3. Cảnh báo khi bootstrap nhánh mới

Atlassian có KB: **No default branch generated when creating a repository**. Nếu project branch restriction chặn Write vào tên development branch cần tạo, người tạo repo có thể không tạo được nhánh ban đầu.

Ví dụ:

~~~text
Project branching model: develop
Project restriction: không ai được push trực tiếp develop
Repo mới: chưa có branch nào

Kết quả có thể:
  tạo repository thành công nhưng không khởi tạo default branch.

Cách xử lý:
  điều chỉnh bootstrap permission theo change plan
  hoặc nhờ admin tạo nhánh bằng đường hợp lệ;
  sau đó khôi phục protections.
~~~

**Không nên tắt project branch restrictions lâu dài** chỉ để tạo repo. Thiết kế quy trình bootstrap từ đầu, với người được phép và dấu vết.

### 14.4. Repo templates: không phải chính sách áp dụng tự động

Một starter repository có thể chứa:

~~~text
starter-service/
├── README.md
├── .editorconfig
├── .gitignore
├── .bitbucket/
│   ├── CODEOWNERS
│   └── teams.yaml
├── bitbucket-pipelines.yml
├── docs/
│   ├── ownership.md
│   └── release-process.md
└── src/
    └── ...
~~~

Các file phải được **copy/khởi tạo** trong repo mới và được review. Sau này, khi template thay đổi, các repositories đã tạo **không tự cập nhật**. Cần policy versioning và công cụ/giai đoạn rollout.

## 15. Di chuyển repository giữa projects

### 15.1. Khi nào cần chuyển?

- Nhóm/tài sản được giao lại cho team khác.
- Monorepo được tách hoặc gom services.
- Repo sandbox trở thành production.
- Repo có dữ liệu nhạy cảm cần project ACL khác.
- Project cũ bị phân loại sai ngay lúc tạo.

Việc chuyển project **không phải thao tác mỹ thuật**, vì có thể thay đổi **effective project permissions** và **branch restrictions**.

### 15.2. Điều kiện về project privacy

Theo Atlassian:

- Repo cần nằm trong **cùng workspace** để thêm vào project mới bằng thao tác thay Project.
- Không thể chuyển **public repository vào private project**.
- Nếu chuyển repo sang workspace khác, đó là **repository ownership transfer**, không chỉ chọn project.

Không chuyển repo private/public tùy tiện để vượt ràng buộc. Chuyển quyền sở hữu workspace là quy trình khác, có thể ảnh hưởng URL, tokens, integrations và billing.

### 15.3. Runbook di chuyển an toàn

1. Lập **current state** của repo: project, privacy, permissions, branch restrictions, merge checks, default reviewers, branching model/merge strategy, Pipelines, webhooks/tokens.
2. Lập **target state** của project mới: nhóm Read/Write/Create/Admin, protected branches và default reviewers.
3. Lấy approval của cả **source owner** và **destination owner**.
4. Kiểm tra các automation đang dùng project key, URL/repository metadata.
5. Chọn thời điểm ít release, tạm ngưng các thay đổi governance đồng thời nếu cần.
6. Trong **Repository settings → Project**, chọn project mới và **Save repository details**.
7. Kiểm tra quyền hiệu lực từ project mới, đặc biệt nhóm mới được Write/Admin.
8. Đối chiếu project branch restrictions và merge checks; repo rules không làm yếu policy dự án mới.
9. Xác nhận inherit/override của branching model/merge strategy/default reviewers.
10. Chạy PR sandbox và CI smoke test.
11. Kiểm tra webhooks, tokens/runner labels và integrations.
12. Ghi biên bản, owners, link evidence và kế hoạch rollback.

**Không áp dụng trên repo production trực tiếp** nếu chưa đánh giá permission impact và có cửa sổ thay đổi.

## 16. Kiểm tra trạng thái hiệu lực: desired state khác actual state

### 16.1. Bốn loại kết quả audit

| Kết quả | Ý nghĩa | Hành động |
| --- | --- | --- |
| **Compliant** | Actual khớp baseline và chức năng đã kiểm thử | Ghi nhận evidence |
| **Drift** | Actual khác baseline, chưa có exception | Tạo ticket điều tra/sửa |
| **Approved exception** | Lệch chuẩn được owner/Security phê duyệt có thời hạn | Theo dõi expiry |
| **Unknown/Not verified** | Không đủ quyền, dữ liệu API thiếu hoặc chưa kiểm thử enforcement | Không ghi PASS; bổ sung evidence |

Không gộp **Unknown** vào **Compliant**. Một API 403 không chứng minh settings đúng hoặc sai.

### 16.2. Mẫu baseline-vs-actual

| Control ID | Desired | Actual | Outcome |
| --- | --- | --- | --- |
| GOV-001 | Repo Private | Private | Compliant |
| GOV-002 | Project Write chỉ `core-dev` | `core-dev` + `all-contractors` | Drift — nghiêm trọng |
| GOV-003 | Main protected | Có project restriction | Cần kiểm thử effective behavior |
| GOV-004 | 2 approvals + enforced | 2 approvals, chỉ cảnh báo | Drift — chưa enforce |
| GOV-005 | CODEOWNERS từ `main` | Chỉ có trên feature branch | Drift |
| GOV-006 | Merge strategy Squash | Repo override Merge commit | Exception hoặc Drift |
| GOV-007 | CI last commit passing | Chỉ test commit trước | Drift |
| GOV-008 | Token có owner/expiry | Không có owner | Drift |
| GOV-009 | Repo không public | Public nhưng đã được duyệt | Approved exception |
| GOV-010 | Deployment production được bảo vệ | Chưa kiểm tra | Unknown |

### 16.3. Bằng chứng hiệu lực

Một control được xem là đã kiểm tra chỉ khi có **một hoặc nhiều bằng chứng phù hợp**:

- Screenshot/UI setting từ Bitbucket **không lộ dữ liệu nhạy cảm**.
- GET API response của đúng workspace/project/repo, ghi timestamp và người xác minh.
- PR thử nghiệm cho thấy check không đạt và merge bị chặn (nếu policy yêu cầu enforce).
- Git clone/push thử với tài khoản sandbox có quyền được thiết kế.
- Pipeline run trên last commit có status expected.
- Deployment sandbox chứng minh người không được phép không chạy được.
- CODEOWNERS trong destination branch tạo reviewer đúng.

**Không kiểm chứng bảo vệ production bằng cách thử force push hoặc xóa main thật.** Dùng sandbox với cấu hình tương ứng và kiểm tra settings/evidence của production.

## 17. REST API hỗ trợ inventory và phát hiện drift

### 17.1. Khi nào dùng REST API?

Một workspace lớn khó kiểm tra hàng trăm settings bằng tay. Bitbucket Cloud REST API 2.0 có thể hỗ trợ:

- Liệt kê projects và repositories.
- Đọc project permissions.
- Đọc project default reviewers.
- Đọc branching model cấp project/repo.
- Đọc state inheritance của repository.
- Liệt kê branch restrictions của repository.
- Tìm metadata repo như `is_private`, `fork_policy`, `project`, `mainbranch`.
- Xuất report không chứa secret.

REST API **không thay toàn bộ kiểm thử UI/effective behavior**. Một số endpoints yêu cầu scopes cao ngay cả khi chỉ dùng GET.

### 17.2. Ví dụ GET kiểm kê, chỉ dùng placeholder

~~~http
# Liệt kê projects trong workspace
GET https://api.bitbucket.org/2.0/workspaces/team-platform/projects
Authorization: Bearer <REDACTED_ACCESS_TOKEN>
Accept: application/json

# Đọc chi tiết một project
GET https://api.bitbucket.org/2.0/workspaces/team-platform/projects/CORE
Authorization: Bearer <REDACTED_ACCESS_TOKEN>
Accept: application/json

# Liệt kê repositories theo workspace (có phân trang)
GET https://api.bitbucket.org/2.0/repositories/team-platform
Authorization: Bearer <REDACTED_ACCESS_TOKEN>
Accept: application/json

# Kiểm tra branch restrictions trong một repository
GET https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/branch-restrictions
Authorization: Bearer <REDACTED_ACCESS_TOKEN>
Accept: application/json

# Kiểm tra state inheritance của settings repo
GET https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/override-settings
Authorization: Bearer <REDACTED_ACCESS_TOKEN>
Accept: application/json
~~~

**Không copy token thật** vào một file Markdown, shell history, Jira ticket hoặc Git repository. Đây là các HTTP requests minh họa; endpoint `override-settings` và branch restrictions có thể đòi **admin-scoped token** theo tài liệu, dù request chỉ GET. Cần account/permission thích hợp; không nhờ team cấp full admin token chỉ để chạy báo cáo nếu không thật sự cần.

### 17.3. Các endpoint quản trị quan trọng

| Tài nguyên | Endpoint hoặc nhóm REST |
| --- | --- |
| Projects | `GET /workspaces/{workspace}/projects` |
| Project detail | `GET /workspaces/{workspace}/projects/{project_key}` |
| Project default reviewers | `GET /workspaces/{workspace}/projects/{project_key}/default-reviewers` |
| Project group permission | `GET /workspaces/{workspace}/projects/{project_key}/permissions-config/groups` |
| Repositories | `GET /repositories/{workspace}` |
| Repo detail | `GET /repositories/{workspace}/{repo_slug}` |
| Repository branch restrictions | `GET /repositories/{workspace}/{repo_slug}/branch-restrictions` |
| Project branching model | `GET /workspaces/{workspace}/projects/{project_key}/branching-model` |
| Effective repo branching model | `GET /repositories/{workspace}/{repo_slug}/effective-branching-model` |
| Repo inheritance state | `GET /repositories/{workspace}/{repo_slug}/override-settings` |

**Không tự tạo endpoint project branch restriction CRUD** chỉ vì repo có `/branch-restrictions`. REST reference cần được đọc theo từng resource, và đôi khi UI hỗ trợ khả năng mà API công khai chưa trình bày tương đương.

### 17.4. Phân trang và partial failures

Nhiều endpoints trả:

~~~json
{
  "pagelen": 10,
  "values": [
    {"type": "repository", "name": "orders-api"}
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/team-platform?page=2"
}
~~~

- Đọc tất cả pages theo trường `next` trước khi kết luận đã inventory đủ.
- Không copy nguyên response chứa thông tin cá nhân/secret ra kênh công khai.
- Xử lý `401/403` (auth/permission), `404` (sai slug/resource/không có quyền) và `429` (rate limiting).
- Có backoff/retry phù hợp, không đẩy hàng nghìn request liên tục vào workspace.
- Ghi report **Unknown** cho repo không đọc được; không im lặng bỏ qua.
- Kiểm tra repo đã đổi project giữa lúc audit để tránh kết luận sai.

### 17.5. Cẩn trọng với loại token và scopes

Tài liệu Bitbucket REST API phân biệt:

- OAuth/Connect legacy scopes.
- Forge app scopes và Atlassian API token scopes.
- Repository/project/workspace access tokens có những **giới hạn endpoint**, đặc biệt với permissions APIs.
- Dữ liệu project/repository có thể cần quyền admin ở resource ngay cả khi là GET.

Khi thiết kế audit automation:

1. Chọn service identity/approver hợp lệ.
2. Cấp đúng scopes cho **từng endpoint**.
3. Chỉ dùng GET trong giai đoạn inventory.
4. Không tự tạo token có quyền DELETE/WRITE rộng để làm báo cáo định kỳ.
5. Lưu token trong secret manager, đặt expiry và owner.
6. Bổ sung approvals và dry-run trước bất kỳ PUT/POST/DELETE nào.
7. Theo dõi API limits và lưu bằng chứng theo chính sách dữ liệu.

## 18. Tự động hóa chuẩn hóa mà không gây sự cố hàng loạt

### 18.1. Ba mức automation

| Mức | Hành động | Rủi ro |
| --- | --- | --- |
| **Inventory-only** | GET, report, diff desired/actual | Thấp, nhưng vẫn cần bảo vệ thông tin |
| **Propose changes** | Sinh issue/PR/change plan; con người duyệt | Trung bình, cần kiểm tra scope |
| **Enforce/apply** | Thực thi POST/PUT/DELETE settings hàng loạt | Cao; có thể chặn Git push/merge hoặc mở quyền |

Nên bắt đầu **inventory-only** để biết baseline và drift, không xây một script “fix all” ngay.

### 18.2. Safe rollout: canary project

Quy trình:

1. Chốt `policy_version` và người chịu trách nhiệm.
2. Chọn một **project sandbox** có repos thử nghiệm.
3. Chạy inventory, xác định drift hiện có.
4. Áp settings từng nhóm nhỏ có phê duyệt.
5. Test quyền Read/Write, PR merge và CI trên sandbox.
6. Triển khai đến một project ít nhạy cảm.
7. Quan sát support tickets, blocked merges và pipelines.
8. Tạo kế hoạch theo từng project/tier Critical/Standard.
9. Chỉ mở rộng khi không có lỗi ngoài dự kiến.
10. Ghi rollback plan cụ thể, không dùng “tắt hết restrictions” làm cách khôi phục mặc định.

### 18.3. Tránh xung đột khi áp dụng trên project có nhiều nhóm

Ví dụ Platform team thay project branch restrictions trong lúc Product team đổi repo override. Điều này có thể gây:

- Merge bị chặn bất ngờ.
- Admin tưởng repository config đã đủ nới lỏng.
- PR đang mở có reviewer/checks thay đổi.
- Automation rerun không đúng policy version.

Cách phòng:

- Có **change window** và owners cho thay đổi policy cấp project.
- Thông báo trước tới team leads.
- Không thay nhiều loại settings quan trọng đồng thời.
- Dùng change ticket ghi danh sách affected repositories.
- Ghi before/after state và evidence.
- Kiểm thử **repo cũ + repo mới + repo chuyển project**.
- Có đầu mối incident khi release bị chặn.

### 18.4. Policy drift không phải lúc nào cũng là lỗi

Ví dụ ngoại lệ hợp lệ:

~~~text
Control: GOV-MERGE-01
Baseline: squash default
Repository: infrastructure-live
Exception: preserve merge commits for audit/release graph
Approver: Platform owner + Security
Expiration/review date: 2027-03-31
Compensating control: 2 approvals, signed tags, reproducible builds
Evidence: ticket + PR test
~~~

**Exception** cần có owner, lý do, thời hạn và control bù. Nếu không có expiry, ngoại lệ có thể trở thành drift vĩnh viễn.

## 19. Quản trị thay đổi và phân công trách nhiệm

### 19.1. Mô hình RACI gợi ý

Quy ước: **R** = người thực hiện, **A** = người chịu trách nhiệm cuối, **C** = tham vấn, **I** = được thông báo.

| Công việc | Workspace owner | Project owner | Repo/team owner | Security | Platform |
| --- | --- | --- | --- | --- | --- |
| Ban hành baseline | A | C | C | R | R |
| Tạo project | A/R | C | I | C | C |
| Cấp Project Admin | A | R | I | C | C |
| Cấu hình project branch restrictions | A hoặc delegated project owner | R | C | C | R |
| Cấu hình repo CODEOWNERS | I | C | A/R | C | C |
| Thay merge checks Critical | A | R | C | A/C | R |
| Sửa CI template | I | C | A/C | C | R |
| Thay secrets/runner/webhooks | I | C | A | C | R |
| Phê duyệt exception | I | A | R | A/C | C |
| Kiểm toán drift | A | R | R | C | R |
| Chuyển repository project | A khi cần | A | R | C | R |
| Ứng phó policy incident | I | A | R | C | R |

Đây là **mẫu quản trị**, không tự là Bitbucket permissions. Với hai vai trò cùng ghi A/C, tổ chức cần chọn rõ **một người phê duyệt cuối** cho từng loại thay đổi trước khi triển khai.

### 19.2. Quy trình thay đổi settings quan trọng

1. Mô tả **desired state** và vì sao cần thay.
2. Liệt kê project/repos/branches/users bị ảnh hưởng.
3. Xác định khác biệt giữa project-level và repo-level.
4. Chụp/export before-state an toàn.
5. Phân tích tác động quyền, CI, PR, Pipelines và integrations.
6. Xin approval theo tier và change window.
7. Thử trên sandbox có cấu hình tương đương.
8. Áp dụng có kiểm soát, ghi user/role và thời điểm.
9. Verify expected behavior với test matrix.
10. Ghi after-state, update inventory/exception register.
11. Theo dõi CI/merge/push incidents sau thay đổi.
12. Rollback **đúng rule đã đổi** nếu cần, tránh nới lỏng toàn bộ project.

## 20. Bài thực hành A — Thiết kế baseline ba project

**Chỉ làm trên giấy hoặc workspace sandbox được cấp phép.** Dữ liệu:

~~~text
Workspace: team-platform

CORE:
  orders-api
  payments-api
  contracts-sdk

MOBILE:
  mobile-ios
  mobile-android

PLAT:
  terraform-production
  pipeline-helpers

Groups:
  core-dev
  mobile-dev
  platform-dev
  security-reviewers
  project-admins
~~~

### Nhiệm vụ

1. Gán Tier Critical/Standard cho từng repo, giải thích.
2. Đề xuất Project permissions Read/Write/Create/Admin cho groups.
3. Xác định ai được tạo repo trong `PLAT` và hệ quả của quyền Create.
4. Đề xuất project branch restrictions cho `main` và `release/*`.
5. Xác định gói cần có để enforce merge checks.
6. Chọn default reviewers cấp project và CODEOWNERS cấp repo.
7. Đề xuất merge strategy cho CORE và PLAT.
8. Quy định visibility/fork policy cho repo Critical.
9. Xác định secret scopes cho CI/deploy production.
10. Lập RACI và inventory fields bắt buộc.

### Mẫu trả lời rút gọn

| Project | Project Write | Project Admin | Baseline chính |
| --- | --- | --- | --- |
| CORE | `core-dev` | `core-owners` | Review + CI + protected main |
| MOBILE | `mobile-dev` | `mobile-owners` | Mobile build/review + protected main |
| PLAT | `platform-dev` chọn lọc | `platform-owners` | Critical approval, IaC scan, deployment controls |

Nếu `contracts-sdk` cần được nhiều nhóm đọc, cân nhắc Project Read cho nhóm được phép hoặc một project riêng cho shared libraries. **Không cấp cả CORE Write chỉ để một người có thể đọc SDK**.

### Tiêu chí đạt

- Bạn không nhầm `Create` chỉ là quyền tạo mà quên nó bao gồm Write.
- Project quyền rộng được kiểm soát theo trust boundary.
- CI và merge checks thực sự enforce theo plan/setting.
- CODEOWNERS và reviewer settings không bị nhầm thành quyền merge.

## 21. Bài thực hành B — Phát hiện drift khi repo chuyển project

### Tình huống

~~~text
Repo: orders-api

Trước:
  Project LAB
  Project group lab-dev: Write
  Repo merge strategy: Merge commit (local override)
  No branch restriction on main
  PR review: 1 default reviewer
  Pipelines: no required security check

Chuyển vào:
  Project CORE
  Project group core-dev: Write
  Project branch restriction: main protected + 2 approvals
  Project merge strategy: Squash
  Project default reviewers: core-reviewers
  Premium enforcement: enabled
~~~

### Nhiệm vụ

1. Khi chuyển repo sang CORE, những quyền nào có thể thay đổi ngay?
2. Rule branch restriction main của CORE có được thực thi trên orders-api không?
3. Repo tự đổi sang Squash chỉ vì project default là Squash không? Cần kiểm tra gì?
4. Repo default reviewers có thể khác project defaults không?
5. CODEOWNERS của repo thuộc branch nào được dùng khi tạo PR vào `main`?
6. CI test thiếu security checks có tự xuất hiện nhờ chuyển project không?
7. Nếu repo tạo rule “Everyone can merge”, có bỏ được restriction CORE không?
8. Nếu reviewer chưa đủ approvals, điều gì xảy ra khi bật Premium enforcement?
9. Lập bảng Desired/Actual/Drift/Owner/Remediation cho 6 controls.
10. Nêu rollback plan nếu chuyển project làm gián đoạn CI/PR.

### Bảng mẫu

| Control | Desired CORE | Actual sau khi chuyển | Kết quả |
| --- | --- | --- | --- |
| Project Write | `core-dev` | Inherited từ CORE | Kiểm tra quyền phát sinh |
| Main restriction | Protected | CORE rule được enforce | Test effective merge |
| Merge strategy | Squash | Có thể local Merge commit | Cần bật/kiểm tra inherit |
| Reviewer | `core-reviewers` | Repo settings có thể khác | Cần kiểm tra PR mới |
| CI security | Required jobs | Không tự thêm vào YAML | Drift, tạo PR sửa CI |
| Privacy | Private | Giữ theo repo | Kiểm tra không Public |

### Bài học

**Project placement thay đổi một số quyền/rules ngay nhưng không thay toàn bộ file và override của repository.** Rollout thành công cần so sánh actual state sau khi chuyển, không chỉ nhìn project name.

## 22. Bài thực hành C — Kiểm toán 8 repositories không sửa cấu hình thật

### Dữ liệu giả lập

~~~csv
repo,project,is_private,project_write_group,main_protected,approvals,merge_enforced,ci_present,merge_strategy_inherited,owner
orders-api,CORE,true,core-dev,true,2,true,true,true,team-core
payments-api,CORE,true,core-dev,true,2,true,true,true,team-payments
contracts-sdk,CORE,true,core-dev,true,1,true,true,false,team-core
mobile-ios,MOBILE,true,mobile-dev,true,1,true,true,true,team-mobile
mobile-android,MOBILE,true,mobile-dev,false,1,true,true,true,team-mobile
terraform-production,PLAT,true,platform-dev,true,2,true,true,true,platform
pipeline-helpers,PLAT,true,platform-dev,true,1,true,true,false,platform
public-demo,LAB,false,lab-dev,false,0,false,false,false,education
~~~

Giả sử baseline:

~~~text
CORE:
  private, main protected, 2 approvals, enforced, CI present.

MOBILE:
  private, main protected, 1 approval, enforced, CI present.

PLAT:
  private, main protected, 2 approvals for critical repos,
  CI present, merge strategy reviewed.

LAB:
  public allowed with approval; no production secret.
~~~

### Nhiệm vụ

1. Xác định repositories **Compliant**, **Drift**, hoặc **Need verification**.
2. Vì sao `contracts-sdk` có 1 approval có thể lệch CORE baseline?
3. Vì sao `mobile-android` không đạt vì `main_protected=false`?
4. `pipeline-helpers` có `merge_strategy_inherited=false` có chắc là lỗi không?
5. Vì sao `public-demo` không thể tự đánh giá Fail chỉ từ `is_private=false`?
6. Dữ liệu CSV có chứng minh CI gồm security scan hay chỉ chứng minh có YAML?
7. Những quyền nào cần GET API có scope quản trị để đọc?
8. Nếu audit bị `403` với một repo, nên ghi trạng thái nào?
9. Đề xuất thứ tự sửa dựa trên mức độ rủi ro.
10. Tạo mẫu issue nêu owner, desired, actual, risk, approval và deadline.
11. Giải thích vì sao không chạy script sửa tất cả rows cùng lúc.
12. Nêu cách xác minh sau sửa bằng PR/branch tests.

### Gợi ý kết luận

- `orders-api`, `payments-api` và `mobile-ios` có thể **Compliant trên các trường được thể hiện**, nhưng vẫn cần kiểm thử thực tế.
- `contracts-sdk` cần xem lại approval baseline và merge strategy inheritance.
- `mobile-android` có **Drift** vì main chưa được bảo vệ.
- `terraform-production` cần kiểm tra owner/approval và CI là kiểm tra IaC thật.
- `pipeline-helpers` phải xác minh merge strategy actual; false inheritance không tự chứng minh strategy sai nếu exception hợp lệ.
- `public-demo` có thể là ngoại lệ LAB đã được duyệt, nhưng phải chắc không có secrets.
- Dữ liệu CSV không chứa toàn bộ effective settings, nên không cho phép kết luận mọi mục đều an toàn.

## 23. Những lỗi vận hành thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| Người mới tạo repo không có default branch | Project restriction chặn bootstrap branch | Kiểm tra project branching model và quyền bootstrap |
| Người đã xóa Repo Write vẫn push được | Có Project Write/Create/Admin hoặc group khác | Kiểm tra effective project/group permissions |
| Repo Admin không sửa được project ACL | Project permission được kế thừa, chỉ project admin sửa | Sửa ở Project settings qua người có quyền |
| Repository tạo mới nhận sai project | Automation không gửi project key hoặc chọn sai mặc định | Kiểm tra project khi provisioning; REST create behavior |
| Repo chuyển project rồi CI vẫn lỗi | Git YAML, variables, runner, webhook không tự đổi | Xem Pipeline logs và config trong repo |
| Project có 2 approvals nhưng PR vẫn merge thiếu approvals | Merge checks chỉ cảnh báo, chưa enforce Premium hoặc rule không match | Kiểm tra plan, Prevent a merge và branch pattern |
| Repo muốn nới project restriction | Project rule vẫn được enforce | Dùng exception/project redesign, không override giả |
| Project merge strategy Squash nhưng repo vẫn Merge commit | Repo override hoặc chưa inherit khi chuyển | Bật inheritance có phê duyệt, kiểm tra actual |
| Default reviewers sai sau chuyển project | Repo settings đã chỉ định reviewers khác | Kiểm tra Project/Repo Default reviewers và PR mới |
| CODEOWNERS không thêm reviewer | File chỉ ở source branch, path/glob sai, thiếu quyền | Xem destination branch, user/group và PR diff |
| CI xanh nhưng code bảo mật không được chạy | Job bị skip/ignore, build last commit không phản ánh đầy đủ | Kiểm tra YAML, run, merge check |
| Runners không nhận việc | `runs-on` không khớp labels/scope | Kiểm tra runner inventory, Online |
| Repo có secret rộng từ workspace | Workspace variables quá nhiều người/repos sử dụng | Thu hẹp scope, rotate credentials |
| Webhook không còn ai sở hữu | Team thay đổi, endpoint cũ | Inventory, xác nhận owner, ngừng theo change plan |
| Signed commit enforcement chặn bot | Bot không ký commit hoặc key không đúng | Chuẩn bị signing/rollout trước |
| API audit trả `403` | Token thiếu scope hoặc không được phép | Theo endpoint scopes, report Unknown |
| Drift report sai vì chỉ lấy page đầu | Không xử lý `next` | Pagination toàn bộ, thống kê số items |
| Tạo public repo trong private project không được | Private project chỉ chứa private repos | Điều chỉnh classification, không nới confidentiality tùy tiện |
| Project settings đổi nhưng một số repo cũ không đổi | Một số setting cần explicit inherit | Kiểm tra `override-settings`/repo UI |
| PR review quá nhiều người | Default reviewers/group CODEOWNERS cấu hình quá rộng | Thiết kế reviewer selection và approvals |
| Nhiều project quá nhỏ/quá lớn | Tách group sai trust boundary | Review taxonomy, dựa trên permissions/ownership |
| Mất quyền phát hành sau chuẩn hóa | Rule mới chặn CI push/deploy | Kiểm tra bot scopes và source branch exemption |
| Rule overlap khó hiểu | `*`, `main`, branch types cùng áp dụng | Test effective branch permissions trên sandbox |

## 24. Câu hỏi tự kiểm tra

1. Vì sao workspace nhiều nhóm có nguy cơ configuration drift?
2. Workspace, project và repository khác nhau về scope quản trị thế nào?
3. Có phải mọi repository setting đều tự động inherit từ project?
4. Project permissions có áp dụng cho repositories đã tồn tại không?
5. `Project Create` có bao gồm Write và Read không?
6. Repo Admin có sửa Project Write đã được kế thừa không?
7. Vì sao cấp Project Read có thể quá rộng với repo nhạy cảm?
8. Project branch restriction có áp dụng cho mọi repo thuộc project không?
9. Repo có thể tạo rule “Everyone can merge” để bỏ project-level restriction không?
10. Branch `*` và `main` có thể chồng lấn restriction không?
11. Merge check “2 approvals” trên gói chưa enforce có chắc chặn merge không?
12. Cần tùy chọn nào của Premium để chặn merge chưa đạt checks?
13. Build check nên xem commit nào trong PR?
14. Project branching model có tự tạo/chặn mọi branch name không?
15. Vì sao repo chuyển vào project cần kiểm tra inheritance của merge strategy?
16. Project default reviewers và repo default reviewers có thể khác nhau không?
17. CODEOWNERS được đọc từ source hay destination branch của PR?
18. CODEOWNERS có tự chặn merge nếu người được chỉ định không approve không?
19. Project private và repository private khác nhau ra sao?
20. Public repo có chuyển thẳng vào private project được không?
21. `bitbucket-pipelines.yml` có tự copy sang mọi repository nhờ project settings không?
22. Thứ tự precedence Pipeline/Deployment/Repository/Workspace variables là gì?
23. Vì sao shared workspace secret tạo rủi ro trên nhiều repositories?
24. Runner labels có là security boundary không?
25. Khi di chuyển repo sang project mới, bước quan trọng nhất về quyền là gì?
26. Repo chỉ có YAML CI đơn giản có chắc đáp ứng security controls không?
27. API GET `/override-settings` có thể cần loại scope nào?
28. Nếu API trả 403, có được đánh dấu repo Compliant không?
29. Một “approved exception” khác “drift” ở những thuộc tính nào?
30. Vì sao không apply settings hàng loạt mà chưa test canary?
31. Branch protection cấp project có thể chặn tạo default branch ở repo mới không?
32. Một reviewer được thêm tự động có nghĩa PR đã đạt approval requirement không?
33. Khi nào nên dùng custom Forge merge checks ở workspace/project cấp cao?
34. Một repo Public trong project Public có tự an toàn để đưa mã nội bộ lên không?
35. Tại sao template repo chỉ là phương tiện tạo mã, không là enforcement policy?
36. Những bằng chứng gì cần lưu sau một lần chuẩn hóa project?

### Gợi ý đáp án trọng tâm

- **Câu 3:** Không; tùy setting. Quyền/restrictions cấp project khác cơ chế inheritance của branching model/merge strategy.
- **Câu 4:** Có, Project permissions áp dụng cũ và mới.
- **Câu 5:** Có; Create bao gồm Write/Read.
- **Câu 9:** Không; không thể nới lỏng project-level restrictions bằng rule ở repo.
- **Câu 11:** Không; nếu chỉ warning, người có quyền vẫn có thể merge.
- **Câu 12:** Premium và `Prevent a merge with unresolved merge checks`.
- **Câu 13:** Last commit của PR trong trường hợp check build tương ứng.
- **Câu 15:** Repo chuyển có thể giữ local override cho merge strategy, cần bật inherit.
- **Câu 17:** Destination branch.
- **Câu 18:** Không; cần merge check riêng, khả năng enforce tùy plan.
- **Câu 20:** Không.
- **Câu 21:** Không; phải copy/triển khai code qua Git/PR.
- **Câu 22:** Pipeline > Deployment > Repository > Workspace.
- **Câu 24:** Không; runner labels chỉ dùng để chọn worker.
- **Câu 28:** Không; Unknown/Not verified.
- **Câu 29:** Có owner, approval, expiry và compensating control.
- **Câu 30:** Có thể vô tình ngăn push/merge, mở quyền hoặc làm hỏng CI hàng loạt.
- **Câu 31:** Có; Atlassian có KB riêng về trường hợp này.

## 25. Checklist áp dụng chuẩn hóa trong nhiều nhóm

- [ ] Project taxonomy dựa trên trust boundary, ownership và nhu cầu permission.
- [ ] Có policy/baseline versioned, phân loại Critical/Standard/Sandbox nếu cần.
- [ ] Mọi project có owner/backup và description.
- [ ] Project permissions Read/Write/Create/Admin được rà soát; không cấp Create quá rộng.
- [ ] Project branch restrictions được cấu hình/kiểm chứng cho main và release branches.
- [ ] Không có kế hoạch “nới” project restriction bằng repo override giả.
- [ ] Merge checks thực sự enforce trên Premium nếu policy yêu cầu ngăn merge.
- [ ] CI build status phản ánh kiểm tra thật và last commit.
- [ ] Branching model và merge strategy được kiểm tra cả project settings lẫn repo inheritance.
- [ ] Repo mới và repo chuyển project đã được kiểm tra kỹ thuật bootstrap.
- [ ] Default reviewers có quyền phù hợp; CODEOWNERS nằm ở destination branch.
- [ ] Reviewer assignment không bị nhầm thành merge approval enforcement.
- [ ] Repo privacy/fork policy/signed commits được kiểm tra theo tier.
- [ ] `bitbucket-pipelines.yml`, README và CODEOWNERS đã được đưa vào repo qua PR.
- [ ] Secrets theo phạm vi phù hợp; không in credential trong logs.
- [ ] Runners, webhooks, access tokens và deployment settings có owner.
- [ ] Có inventory desired/actual với trạng thái Compliant/Drift/Exception/Unknown.
- [ ] Audit REST API dùng đúng scopes và xử lý pagination/403/429.
- [ ] Change plan có affected repos, approval, before/after state và rollback.
- [ ] Đã kiểm thử sandbox/canary trước khi rollout rộng.
- [ ] Mọi ngoại lệ có owner, lý do, expiry và kiểm soát bù.
- [ ] Có lịch kiểm tra drift và recertification theo owner.
- [ ] Không thay đổi hàng loạt trên production chỉ để hoàn thành bài thực hành.

## Tài liệu tham khảo chính thức

- [Atlassian — Configure project settings](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-settings/): danh mục settings project của Bitbucket Cloud.
- [Atlassian — Create a project](https://support.atlassian.com/bitbucket-cloud/docs/create-a-project/): project key, private project, repository và giới hạn cấu hình.
- [Atlassian — Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/): Read, Write, Create, Admin; áp dụng mọi repo thuộc project.
- [Atlassian — Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/): branch permissions/merge checks cấp project, enforce trên repositories.
- [Atlassian KB — Cannot override project level merge check at repository level](https://support.atlassian.com/bitbucket-cloud/kb/cannot-override-project-level-merge-check-at-repository-level/): vì sao repo không thể nới project restriction.
- [Atlassian — Configure a project's branching model](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branching-model/): development/production branches, types/prefix và default branch deletion.
- [Atlassian — Set up a merge strategy for a project](https://support.atlassian.com/bitbucket-cloud/docs/set-up-a-merge-strategy-for-a-project/): merge strategies và inheritance cho repos cũ.
- [Atlassian — Add default reviewers to a project](https://support.atlassian.com/bitbucket-cloud/docs/add-default-reviewers-to-a-project/): project reviewers và quyền Read project.
- [Atlassian — Set up and use code owners](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-code-owners/): `.bitbucket/CODEOWNERS`, destination branch, group strategies.
- [Atlassian — Use pull requests for code review](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/): default reviewers và CODEOWNERS bổ sung.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): checks, last commit, warning vs Premium enforcement.
- [Atlassian — Set up and use custom merge checks](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-custom-merge-checks/): Forge checks workspace/project/repo và inheritance required checks.
- [Atlassian — Add repositories to a project](https://support.atlassian.com/bitbucket-cloud/docs/add-repositories-to-a-project/): di chuyển repo cùng workspace và giới hạn public/private.
- [Atlassian KB — No default branch generated when creating repository](https://support.atlassian.com/bitbucket-cloud/kb/no-default-branch-is-generated-when-creating-a-repository-in-bitbucket-cloud/): branch restrictions chặn bootstrap.
- [Atlassian — Set repository privacy and forking options](https://support.atlassian.com/bitbucket-cloud/docs/set-repository-privacy-and-forking-options/): Public/Private, fork policies.
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): scopes và thứ tự ưu tiên biến Pipelines.
- [Atlassian — Set custom deployment permissions](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/): quyền deploy và hạn chế theo environment.
- [Atlassian Developer — Bitbucket Cloud REST API: Projects](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-projects/): endpoints project/default reviewers/permissions.
- [Atlassian Developer — Bitbucket Cloud REST API: Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/): repo metadata, override settings và inheritance state.
- [Atlassian Developer — Bitbucket Cloud REST API: Branch restrictions](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-branch-restrictions/): GET branch rules, API scopes và overlap.
- [Atlassian Developer — Bitbucket Cloud REST API: Branching model](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-branching-model/): project/repo/effective branching model endpoints.
- [Atlassian — Bitbucket Cloud audit log events](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-audit-log-events/): các sự kiện audit khi policy và repository settings đổi.

> **Ghi nhớ:** Chuẩn hóa Bitbucket Cloud cho nhiều nhóm không phải thao tác “copy mọi setting vào mọi repo”. Hãy đặt **quyền và restrictions chung đúng cấp project**, kiểm tra **inheritance/override** theo từng loại setting, quản lý **CODEOWNERS và Pipelines YAML trong Git**, bảo vệ secrets/integrations, rồi đo **effective configuration** bằng audit và kiểm thử. Mọi thay đổi trên nhiều project cần owner, kế hoạch triển khai theo nhóm, ngoại lệ có thời hạn và bằng chứng không làm yếu quy trình PR/CI/CD.
