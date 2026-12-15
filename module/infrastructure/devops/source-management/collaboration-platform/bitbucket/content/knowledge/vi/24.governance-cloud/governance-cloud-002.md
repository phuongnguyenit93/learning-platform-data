# Lựa chọn gói theo nhu cầu quyền, kiểm tra hợp nhất và tài nguyên

Một nhóm mới dùng Bitbucket Cloud thường bắt đầu từ **Free**, sau đó cân nhắc **Standard** khi tăng số thành viên, dùng nhiều Bitbucket Pipelines hoặc Git LFS, rồi xét **Premium** nếu phải thực thi những quy định nghiêm ngặt về tích hợp mã, triển khai và truy cập kho mã. Tuy nhiên, chọn gói chỉ dựa vào **số người hoặc giá trên mỗi người** thường dẫn tới sai lầm: gói có thể đủ build minutes nhưng **không cưỡng chế được merge checks**; hoặc có Premium nhưng quản trị viên chưa bật kiểm tra bắt buộc nên pull request (PR) vẫn có thể được hợp nhất khi thiếu approvals.

Mục tiêu của bài là giúp người học **chọn gói dựa trên yêu cầu quyền, khả năng chặn merge và ngân sách tài nguyên thực tế**, rồi kiểm chứng các giả định trên workspace Bitbucket Cloud. Nội dung thuộc chương **Quản trị Cloud** của mô-đun **COLLABORATION_BITBUCKET**, gắn lựa chọn gói với workspace, repository Git, phân quyền, branch, pull request và code review, merge checks, Bitbucket Pipelines, webhook, runner, gói phần mềm, triển khai và bảo mật làm việc nhóm.

> **Kết luận khởi đầu:** **Free** phù hợp học tập và nhóm rất nhỏ; **Standard** giải quyết quy mô cộng tác, CI và Packages nhưng các **built-in merge checks chủ yếu mang tính cảnh báo**; **Premium** cần thiết khi tổ chức yêu cầu **ngăn merge nếu checks chưa đạt**, quyền triển khai chi tiết và kiểm soát private content nâng cao. **Premium không tự bật những chính sách này** — admin phải cấu hình và thử một PR vi phạm. Giá, hạn mức và các tính năng thay đổi theo thời điểm, hợp đồng và cách tính phí của Atlassian.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt gói **Bitbucket Cloud Free, Standard, Premium** và không nhầm với **Atlassian Guard** hoặc **Premium Runners**.
2. Lập bảng yêu cầu về **số thành viên, Read/Write/Admin, branch permissions, PR review, merge checks, deployment permissions**.
3. Giải thích rõ **branch restrictions có thể ngăn thao tác Git/merge** khác với **merge checks advisory** trên gói không phải Premium.
4. Xác định điều kiện **Premium + “Prevent a merge with unresolved merge checks”** khi cần thực thi quy trình review/build bắt buộc.
5. Phân biệt kiểm tra thường (approvals, reviewer tasks, build status) và một số **Premium-only rules** như reset approvals, required custom checks.
6. So sánh các giới hạn minh họa: **users, Pipelines minutes, Git LFS, Packages, runners, deployment environments**.
7. Tính đúng **build minutes theo tổng thời gian của các steps và hệ số kích cỡ 1x/2x/4x/8x**, kể cả steps chạy song song.
8. Giải thích vì sao **self-hosted runner minutes không tiêu thụ Cloud build minutes**, nhưng vẫn có chi phí host, quản trị và tùy chọn Premium Runners.
9. Tách **hạn mức nền tảng và overage** khỏi chi phí seat subscription, Packages Storage/Network và các dịch vụ Atlassian khác.
10. Đề xuất một gói cho ba tình huống thực tế và tạo bằng chứng kiểm tra, kế hoạch nâng/hạ gói có kiểm soát.

## 2. Chọn gói theo bốn chiều, không chỉ giá

Một quyết định có thể mô tả bằng bốn nhóm yêu cầu:

| Trục đánh giá | Câu hỏi cần trả lời | Nếu bỏ qua |
| --- | --- | --- |
| **Quyền/cộng tác** | Bao nhiêu users? Ai có Read/Write/Admin? Cần token ở mức repo/project/workspace? | Cấp quyền quá rộng hoặc thiếu quyền automation |
| **Chất lượng merge** | Có bắt buộc reviews, build checks, không unresolved tasks trước merge? | PR fail CI vẫn có thể được merge ở gói chỉ cảnh báo |
| **Bảo mật/phát hành** | Có cần require 2SV, IP allowlist, signed commits, chỉ nhóm release mới deploy production? | Gói không hỗ trợ điều kiện compliance |
| **Tài nguyên và ngân sách** | Build minutes, LFS, Packages, CI size, concurrency và runner costs bao nhiêu? | Phát sinh overage, pipeline bị nghẽn hoặc thất bại |

~~~mermaid
flowchart TD
    A["Xác định số users và repo workflows"] --> B{"Bắt buộc merge checks / Premium policy?"}
    B -->|"Có"| P["Đánh giá Bitbucket Cloud Premium"]
    B -->|"Không"| C{"Trên 5 users hoặc cần Packages / quota lớn?"}
    C -->|"Không"| F["Đánh giá Free"]
    C -->|"Có"| S["Đánh giá Standard"]
    F --> Q["Ước lượng build minutes, LFS và chi phí"]
    S --> Q
    P --> Q
    Q --> R["Kiểm entitlement/usage thực tế trên workspace"]
    R --> T["Thử branch/merge/deploy policies trên sandbox"]
    T --> U["Chốt plan + owner + lịch review"]
~~~

**Đọc đúng sơ đồ:** Có thể quyết định **Premium ngay khi nhóm chỉ có 4 người** nếu yêu cầu cưỡng chế merge checks là bắt buộc. Ngược lại, **20 developers dùng Standard** có thể hợp lý nếu governance chủ yếu là review khuyến nghị và có kiểm soát khác được phê duyệt. Lựa chọn cuối cùng là quyết định quản trị/rủi ro, không phải quy tắc “cứ đủ N người thì Premium”.

## 3. Bảng so sánh Free, Standard và Premium

Bảng dưới đây tổng hợp tài liệu **Bitbucket Cloud** đối chiếu **tháng 12/2026**. Đây là **hạn mức mặc định tham khảo**, không phải cam kết cho mọi hợp đồng, workspace trial, nonprofit/academic, hay tính năng đang beta.

| Nhu cầu/tính năng | Free | Standard | Premium |
| --- | --- | --- | --- |
| Số thành viên trả phí/tham gia | Tối đa **5 users** | **Không có giới hạn 5-user của Free** | **Không có giới hạn 5-user của Free** |
| Public/private Git repositories | Có | Có | Có |
| Git branches, PRs và code reviews | Có | Có | Có |
| Repository Read/Write/Admin và branch restrictions | Có theo quyền/cấu hình | Có | Có |
| Built-in merge checks được cấu hình | **Advisory/warning** | **Advisory/warning** | **Có thể enforce** |
| Chặn merge với unresolved merge checks | **Không** | **Không** | **Có**, phải bật tùy chọn chặn |
| Reset approvals khi PR source đổi | Không có quy tắc Premium tương ứng | Không | Có theo cấu hình Premium |
| Custom checks kiểu Forge | Xem khả năng theo app; không required | Xem khả năng theo app; không required | Có tùy chọn **Required** và khả năng mức project theo docs |
| Pipelines minutes mặc định/tháng | **50** | **2.500** | **3.500** |
| Git LFS storage mặc định | **1 GB** | **5 GB** | **10 GB** |
| Pipelines CI/CD | Có | Có | Có |
| Bitbucket Packages (npm, Maven, NuGet, PyPI, container) | **Không** theo gói hiện hành | **Có**, có limits/usage | **Có**, có limits/usage |
| Custom deployment permissions theo environment | Không | Không | **Có** |
| Require 2SV cho private content workspace | Không thuộc Premium controls | Không thuộc Premium controls | **Có** |
| IP allowlisting cho private content workspace | Không | Không | **Có** |
| Workspace/project access tokens | Không | Không | **Có** |
| Repository access tokens | Có theo tính năng hiện hành | Có | Có |
| Require verified signed commits ở repo/project/workspace | Không có enforcement Premium | Không có enforcement Premium | **Có** |
| Smart Mirroring và một số enterprise controls | Không | Không | Theo điều kiện Premium |
| Self-hosted Pipelines runners | Có loại runner cơ bản | Có | Có; Premium Runners là lựa chọn thêm |

**Rất quan trọng:** “Có thể enforce” khác “đã enforce”. Nếu workspace **Premium** nhưng admin chỉ thiết lập `Minimum number of approvals = 2` mà **không** bật `Prevent a merge with unresolved merge checks`, không được mặc định quy tắc đã chặn merge. Phải kiểm tra behavior bằng một PR thử có **0 approvals/build fail**.

### 3.1. Những chức năng không nên dùng làm điểm khác biệt giả

- **Git, PR, code review và branch permissions** đều là năng lực cốt lõi của Bitbucket Cloud; không cần mua Premium chỉ vì muốn tạo PR.
- **Jira integration** có thể dùng ở các plan, nhưng có thể cần Jira subscription/quyền riêng; đừng tính nó là phần “miễn phí toàn bộ Jira”.
- **SSO/SAML và SCIM** thường thuộc **Atlassian Guard/organization entitlement**, không tự xuất hiện chỉ vì nâng Bitbucket Premium.
- **Pipelines artifacts** và **LFS** là những loại lưu trữ khác nhau; quota LFS không phải tổng dung lượng mọi Git repository hay Packages.
- **Package Registry** trên Standard/Premium có đồng hồ đo Storage/Network riêng; không được coi là miễn phí không giới hạn.

## 4. Giá tiền: hiểu đúng cập nhật 2026 và đơn vị tính

### 4.1. Đừng chép giá cũ vào ngân sách

Trang giá công khai hiện hành của Atlassian hiển thị mức tham khảo **Standard từ 3,65 USD/user/tháng** và **Premium từ 8 USD/user/tháng** ở lớp giá tương ứng. Atlassian đã công bố bảng giá thay đổi hiệu lực từ **13/10/2026** đối với một số mức sử dụng. Một số trang tài liệu hỗ trợ cũ vẫn có ví dụ **3 USD/6 USD**, **15/30 USD cho 1–5 users**, hoặc mô hình khác — không sử dụng chúng làm hóa đơn cho kỳ ngân sách hiện tại.

**Giá thực tế phụ thuộc:**

- Số người được tính phí và cách tính **progressive user tiers**.
- Monthly/annual contract, ưu đãi, hợp đồng cũ và phương án gia hạn.
- Vùng địa lý, currency, thuế/phí và tổ chức thanh toán.
- Workspace đã chuyển sang billing engine mới hay chưa.
- Build-minute/LFS/Packages overages và Premium Runners nếu có.
- Subscription **Atlassian Guard**, Jira, Marketplace apps hoặc cloud provider **tách riêng**.

Để lập ngân sách chính thức, dùng **Plans & pricing** và **Atlassian Administration → Billing and subscriptions** tại đúng organization, không chỉ nhân giá niêm yết với số Git commits.

### 4.2. Minh họa seat cost (không phải báo giá)

Giả sử workspace **20 users**, toàn bộ nằm trong một mức giá minh họa 3,65/8,00 USD và bỏ qua thuế, giảm giá, seat tier đặc biệt:

~~~text
Standard:
  20 users x 3,65 USD ≈ 73,00 USD/tháng

Premium:
  20 users x 8,00 USD  ≈ 160,00 USD/tháng

Chênh lệch seat subscription ≈ 87,00 USD/tháng
~~~

**Đây là một phép tính giả định để hiểu đơn vị**, chưa bao gồm CI overages, Packages, runner infrastructure, taxes hoặc billing rules cụ thể. Với workspace có nhiều users hơn hoặc annual contract, phải thay bằng **bảng giá tier và quote thực tế**, không nhân cố định mọi người với một rate.

### 4.3. Billing scopes: workspace và organization

Tài liệu Bitbucket đang chuyển dịch quy trình thanh toán về **Atlassian Administration**. Việc đo các meters có thể tổng hợp theo **organization**, trong khi bảng **Workspace settings / Pipelines usage** giúp phân tích theo repository và workspace.

~~~text
Atlassian organization
  ├─ Billing/subscriptions: seats + plans
  ├─ Usage → Meters:
  │    Pipelines Build Minutes
  │    Git LFS Storage
  │    Packages Storage
  │    Packages Network
  └─ Bitbucket workspaces/repositories:
       phân tích chi phí/usage theo repo trong phạm vi được hỗ trợ
~~~

**Không giả định mọi workspace được cấp bộ build minutes độc lập hoàn toàn** khi organization dùng usage aggregation/billing mới. Khi dự báo, xác minh **quota scope** và màn hình meters tương ứng tenant thực.

## 5. Phân quyền: không đánh đồng nâng gói với cấp quyền

Để lựa chọn gói theo nhu cầu quyền, trước hết phải hiểu quyền cốt lõi:

| Quyền/đối tượng | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| **Workspace admin** | Quản lý workspace settings và người dùng theo mô hình hỗ trợ | Có tác động rộng, không trao chỉ để review PR |
| **Project admin** | Chính sách, quyền và tài nguyên trong project | Không đồng nhất mọi nơi với workspace admin |
| **Repository Read** | Xem, clone và fetch nội dung private repo được phép | Không được push |
| **Repository Write** | Push/đề xuất thay đổi theo branch policies | Không đồng nghĩa được merge vào protected branch |
| **Repository Admin** | Quản trị repository/policies/tokens theo chức năng | Cần giữ tối thiểu, rà thay đổi |
| **Branch restriction** | Chặn hoặc hạn chế direct write/merge vào refs cụ thể | Có thể enforce thao tác Git bất kể merge checks advisory |
| **Deployment permission** | Giới hạn ai được trigger deploy environment | Custom permissions chi tiết là Premium |
| **API/access token scopes** | Giới hạn automation đọc/ghi theo repo/project/workspace | Loại token và scope có thể phụ thuộc gói |

### 5.1. Thiết kế roles theo nhiệm vụ

| Persona | Quyền thường cần | Không nên cấp mặc định |
| --- | --- | --- |
| Developer | Write trên repo nhóm, tạo PR | Workspace admin |
| Reviewer | Read/Write theo vai trò, approve/comment | Production deployment |
| Release engineer | Quyền trigger deployment được phê duyệt | Repo admin ở mọi repo |
| Security auditor | Read/audit metadata cần thiết | Write/force push |
| CI bot | Repo read, ghi report/PR comment theo job | Workspace-wide admin token |
| Contractor | Quyền hẹp, thời hạn có hạn | Truy cập mọi repos Internal |

Đây là **policy mẫu**, không phải những role dựng sẵn tên Developer/Reviewer trong UI. Phải ánh xạ sang permissions thực tế và kiểm tra người dùng có thể làm gì bằng một tài khoản thử.

### 5.2. Tokens theo phạm vi: gói nào có?

Tài liệu **Bitbucket Cloud Access tokens** phân biệt:

- **Repository access token:** cho một repository, phù hợp bot clone/report đơn repo.
- **Project access token:** dùng cho một project, **Premium-only**.
- **Workspace access token:** dùng cho một workspace, **Premium-only**.

Điểm quyết định không phải “Premium có token mạnh hơn” mà là **nguy cơ phải dùng user token quyền rộng vì thiếu scoped machine identity đúng nhu cầu**. Nếu bot chỉ phục vụ một repo, **không cần workspace token** kể cả khi có Premium.

**Token là secrets**: đặt owner, scopes nhỏ, expiry/rotation, audit. SSO browser không tự biến thành token CI, và branch restrictions/permissions vẫn có hiệu lực theo token actor/capability cụ thể.

## 6. Branch restrictions khác merge checks ở đâu?

Đây là điểm rất dễ dẫn tới quyết định gói sai.

### 6.1. Branch permissions/restrictions

**Branch restrictions** điều khiển **người/nhóm nào được viết trực tiếp, merge hoặc thay ref** với branch/pattern như `main`, `release/*`. Chúng hoạt động như **quy tắc truy cập** và có thể chặn một thao tác Git ngay cả khi workspace không mua Premium.

Ví dụ:

~~~text
main:
  direct writes: hạn chế theo nhóm release
  merge via PR: chỉ nhóm có quyền merge
  delete/rewrite: cấm theo policy

feature/*:
  writes: developer đúng repo
  merge into main: qua PR workflow
~~~

Đây là **bản mô tả policy**, không phải cấu hình YAML cho Pipelines. Branch restrictions thường được thiết lập tại **Repository settings → Branch restrictions** hoặc **Project settings → Branch restrictions** nếu tổ chức muốn tái sử dụng cho nhiều repos.

### 6.2. Merge checks

**Merge checks** kiểm tra tình trạng PR tại thời điểm hợp nhất:

- Đã đủ số approvals chưa?
- Reviewers mặc định đã approve chưa?
- Có ai đang **Changes requested** không?
- Có unresolved PR tasks không?
- Commit cuối có đủ **successful builds**, không có failed/in-progress builds theo rule không?
- Source branch có quá xa destination branch không?
- Có custom checks tương ứng không?

Nếu **Free/Standard**, khi không đạt built-in merge checks, Bitbucket thường **hiển thị cảnh báo** nhưng người có quyền merge vẫn có thể chọn merge. Đây là **advisory**, không phải bắt buộc theo nghĩa cưỡng chế.

Nếu **Premium** và workspace/repo bật **`Prevent a merge with unresolved merge checks`**, Bitbucket **ngăn thao tác merge** khi checks chưa đạt. Đây là một trong những lý do rõ nhất để chọn Premium.

### 6.3. So sánh hành vi

| Tình trạng | Branch restriction | Merge check |
| --- | --- | --- |
| Developer không có quyền direct push `main` | **Chặn push**, nếu rule được cấu hình | Không quyết định direct push |
| Developer có quyền merge PR nhưng CI đang đỏ | Vẫn có thể thỏa permission merge | Free/Standard: warning; Premium + enforce: **block** |
| PR không đủ 2 approvals | Không phải nội dung branch access thông thường | Free/Standard: warning; Premium + enforce: block |
| Review task chưa giải quyết | Không phải branch write ACL | Free/Standard: warning; Premium + enforce: block |
| Người không được phép merge `main` | **Chặn merge** theo restriction | Check đạt cũng **không cấp thêm quyền** |
| Pipeline xanh trên commit cũ | Không quyết định | Phải dùng check của **latest/source commit** theo rule |

**Kết hợp cả hai:** Branch restrictions để **giới hạn ai** được push/merge; merge checks để **giới hạn điều kiện PR**. Nâng Premium không tự thay thế thiết kế quyền Git.

## 7. Quy tắc merge phổ biến và điều kiện Premium

### 7.1. Ví dụ chính sách cho branch `main`

~~~text
Branch pattern                     : main
Direct write                       : chỉ nhóm được cấp phép
Merge access via PR                : nhóm release + maintainers
Minimum approvals                  : 2
Minimum default-reviewer approvals : 1
No Changes requested               : true
No unresolved PR tasks             : true
Successful builds on latest commit : >= 1
Maximum commits behind main        : 0 hoặc ngưỡng đã phê duyệt
When source changes                : reset approvals (nếu Premium)
Enforce unresolved checks          : true (chỉ khi Premium)
~~~

**Không dùng bảng này như lệnh có thể import.** Các tên option và menu có thể khác theo project/repository, plan hoặc Forge app. Điều kiện `>=1 successful build` không nói rõ **suite nào** là bắt buộc; nhóm cần thiết kế CI để build status phản ánh đúng các kiểm thử quan trọng.

### 7.2. Thực hiện trong UI

1. Mở repository (hoặc project) thử đã có branch `main`.
2. Chọn **More actions (…) → Settings → Branch restrictions**.
3. Chọn **Add a branch restriction** cho `main` hoặc pattern phù hợp.
4. Cấu hình **Branch permissions**: ai được direct write, ai được merge via PR.
5. Mở **Merge checks/Merge settings**, chọn minimum approvals, tasks, build status.
6. Trên **Premium**, tìm/bật **`Prevent a merge with unresolved merge checks`**.
7. **Save**, dùng PR thử không có approvals và build failed để kiểm hành vi thật.
8. Sau đó thử PR thỏa các điều kiện và user có quyền merge.

**Không tự “kiểm tra bằng cách merge một PR thật chưa đạt policy”.** Hãy dùng repository sandbox hoặc PR giả không đưa mã ra production. Tính năng và UI có thể thay đổi; xác minh plan entitlement ở đúng workspace.

### 7.3. Approval invalidation và Premium

Một rủi ro phổ biến: reviewer approve PR, tác giả push commit mới thay đổi logic sau approval, sau đó merge ngay. Bitbucket Premium cung cấp **reset approvals khi source branch thay đổi**, và khả năng giữ approvals nếu diff không đổi theo điều kiện được hỗ trợ.

Khi tổ chức yêu cầu **mọi thay đổi sau approval đều được review lại**, đây là điều kiện đáng cân nhắc Premium. Nhưng vẫn phải thử:

- Push commit thay đổi code thật.
- Rebase/empty commit không làm thay đổi diff.
- Reviewer đưa `Changes requested` rồi tác giả sửa code.
- Người tạo PR tự approve (approval của tác giả không được tính trong minimum approvals theo docs).

Không mặc định nâng Premium làm quy trình bảo vệ luôn đúng khi một rule chưa được cấu hình.

## 8. Custom merge checks và phạm vi project

Bitbucket hỗ trợ **custom merge checks** do ứng dụng Forge cung cấp. Ví dụ một rule kiểm:

~~~text
Security attestation của commit = valid
SAST/secret scanning = passed
Release Jira issue = approved
Coverage threshold = đạt
Artifact digest = đã được scan
~~~

Các điều kiện trên là **ví dụ logic của một app do tổ chức triển khai/cài đặt**, không phải tất cả đều là built-in checks.

Theo tài liệu:

- Cần **Forge app** cung cấp custom check và quyền quản trị phù hợp.
- Workspace admin có thể cấu hình checks theo khả năng hỗ trợ.
- Với **Premium**, có thể chọn **Required** để **ngăn merge** nếu check fail.
- Khả năng **quản lý ở mức project** là một trong các tính năng Premium được nêu cho custom checks.
- Không có Forge app/check thực thì một tick box không tự tạo được security scan.

~~~mermaid
flowchart TD
    PR["PR tới main"] --> A["Built-in checks: approvals, tasks, builds"]
    PR --> C["Forge custom check: compliance"]
    A --> D{"Các checks đã đạt?"}
    C --> D
    D -->|"Không, Free/Standard"| W["Warning; vẫn cần branch permissions"]
    D -->|"Không, Premium Required"| X["Merge bị chặn"]
    D -->|"Có"| P["Kiểm quyền merge theo branch restriction"]
    P --> M["Authorized merge"]
~~~

**Quan trọng:** Built-in checks và custom checks là hai nhóm; **“custom merge checks available”** không đồng nghĩa **“required custom check đang enforce”**. Dùng PR fail test để xác minh cả hai.

## 9. Tài nguyên Pipelines: con số và đơn vị

### 9.1. Hạn mức mặc định

| Hạn mức tham khảo | Free | Standard | Premium |
| --- | ---: | ---: | ---: |
| Atlassian-hosted Pipelines build minutes/tháng | **50** | **2.500** | **3.500** |
| Git LFS storage | **1 GB** | **5 GB** | **10 GB** |
| Steps tối đa trong một pipeline YAML | **100** | **100** | **100** |
| Khả năng 2x step | Theo giới hạn hiện hành | Có | Có |
| 4x/8x step size | Xem entitlement | Có | Có |
| Self-hosted runner option | Có | Có | Có |
| Packages (Storage/Network meters) | Không native Packages theo gói | Có | Có |

Tài liệu **Limitations of Bitbucket Pipelines** và **Plans & pricing** có thể thay đổi theo kỳ phát hành, đặc biệt các giới hạn **concurrent steps, extra build minutes và runner tiers**. Trước khi lập SLA, cần kiểm tra trực tiếp plan details và release documentation.

### 9.2. Một build minute không luôn bằng một phút đồng hồ

Theo Atlassian, **build minutes bị tính theo runtime của từng step và kích cỡ**. Ví dụ:

~~~text
Step A: 10 phút chạy 1x  → 10 build minutes
Step B: 10 phút chạy 2x  → 20 build minutes
Step C: 10 phút chạy 4x  → 40 build minutes
Step D: 10 phút chạy 8x  → 80 build minutes
~~~

**Parallel steps** giúp giảm thời gian chờ trên lịch, nhưng tổng phút tính phí là **tổng của từng step**. Hai steps chạy song song mỗi step 6 phút ở 1x có wall-clock khoảng 6 phút (bỏ overhead) nhưng vẫn tính **12 build minutes**.

### 9.3. Công thức dự báo

~~~text
Build minutes tháng =
  Σ (số lần chạy step_i trong tháng
      × thời gian thực chạy trung bình của step_i (phút)
      × hệ số size của step_i)

Allowance còn lại =
  quota plan - build minutes đã dùng

Overage dự báo =
  max(0, build minutes dự báo - quota đã cấp)
~~~

Đây là công thức **ước lượng**, không tính tất cả chi tiết rounding/billing tier của backend. Trong hóa đơn, dựa vào số đo thật trên **Usage → Meters** và **Workspace Pipelines usage**.

### 9.4. Cấu hình YAML tăng step size

~~~yaml
image: node:22-bookworm

pipelines:
  pull-requests:
    '**':
      - step:
          name: Fast unit tests
          size: 1x
          script:
            - npm ci
            - npm test
      - step:
          name: Integration tests
          size: 2x
          script:
            - npm ci
            - npm run test:integration
~~~

**Điều kiện chạy:** repository phải có npm scripts phù hợp và Pipelines bật. `size: 2x` **không tự làm test nhanh gấp đôi**; nó cấp thêm resource, nhưng cũng có thể tăng build minutes tiêu thụ nếu runtime không giảm tương xứng.

### 9.5. Vì sao CI tăng sử dụng bất ngờ?

- Cùng một push vừa kích hoạt `branches/default` vừa kích hoạt `pull-requests`.
- Mỗi lần push lại chạy integration suite nặng dù chỉ thay README.
- Pipeline sử dụng `size: 4x/8x` cho job đơn giản.
- Retry/re-run vì flaky tests.
- Parallel matrix nhân số steps chạy.
- Container image đầu vào lớn, pull dependencies từ đầu không có cache.
- Scheduled nightly scan từ nhiều repos cùng dùng build minutes của organization.

**Đừng tăng gói trước khi phân biệt “thiếu capacity thật” và “workflow lãng phí”.** Có thể tối ưu pipeline để Standard phù hợp, nhưng **không được bỏ mandatory security checks chỉ để giảm bill**.

## 10. Bài toán sử dụng Pipelines có số liệu

### 10.1. Bộ số liệu giả lập

Một workspace có:

| Workload | Số lần/tháng | Runtime trung bình | Size | Build minutes |
| --- | ---: | ---: | ---: | ---: |
| PR unit test | 264 | 5 phút | 1x | 1.320 |
| PR integration test | 132 | 4 phút | 2x | 1.056 |
| Release pipeline | 4 | 15 phút | 2x | 120 |
| **Tổng** | | | | **2.496** |

**So sánh hạn mức:**

- **Free (50 phút)**: không phù hợp nếu workload giữ nguyên.
- **Standard (2.500 phút)**: còn **4 phút** trước khi vượt ngưỡng — dự báo rất rủi ro vì retry/re-run, đột biến commits và làm thêm tính năng.
- **Premium (3.500 phút)**: còn **1.004 phút** headroom nhưng không chỉ dựa vào lý do quota để nâng.

Nếu nhóm cần **enforced merge checks**, Premium có thể được chọn **bất kể** 2.496 phút có nằm trong Standard. Nếu **không** cần Premium controls, nhóm có thể tối ưu/increase allowance đúng loại và so tổng chi phí.

### 10.2. Ví dụ hiệu quả hơn bằng tối ưu kỹ thuật

Giả sử integration test giảm từ 4 xuống 3 phút do cache tốt và test fixtures nhẹ, vẫn size 2x:

~~~text
PR integration before: 132 × 4 × 2 = 1.056 build minutes
PR integration after : 132 × 3 × 2 =   792 build minutes
Tiết kiệm                                 264 build minutes/tháng
Tổng mới                              2.232 build minutes/tháng
~~~

**Không được thay giả định runtime bằng số “ước lượng đẹp” trên spreadsheet**. Đo ít nhất một khoảng thời gian đại diện của CI, bao gồm PR bình thường, builds thất bại và re-runs, rồi điều chỉnh dự báo.

### 10.3. Overage không phải nâng gói ngay

Theo tài liệu billing Atlassian, additional Cloud build minutes trên Standard/Premium có mức tham khảo **10 USD/1.000 phút**. Nếu thiếu 100–300 phút một tháng, phải so:

~~~text
Phương án A: giữ Standard, tối ưu steps, mua usage bổ sung khi cần
Phương án B: nâng Premium để có các controls/hạn mức bổ sung
Phương án C: chuyển vài workload sang self-hosted runner có quản trị
Phương án D: kết hợp tối ưu + Premium vì yêu cầu audit/merge enforcement
~~~

**Không được khẳng định Free cũng tự mua overage giống Standard/Premium**; điều kiện mua/thanh toán phụ thuộc plan, billing engine và workspace hiện hành.

## 11. Git LFS: dung lượng khác Git repository

**Git LFS (Large File Storage)** phục vụ các file lớn như media, datasets, binary test fixtures, model weights được trỏ từ Git. Bitbucket Cloud có quota tham khảo **1/5/10 GB** theo Free/Standard/Premium.

### 11.1. Ví dụ tính storage

~~~text
Repository A: 2,4 GB LFS assets
Repository B: 1,8 GB LFS assets
Repository C: 0,9 GB LFS assets
--------------------------------
Tổng đang dùng: 5,1 GB
~~~

Với Standard 5 GB, nhóm đã **vượt 0,1 GB** trong ví dụ, dù mỗi repo nhìn riêng có vẻ nhỏ. Cần xem **usage ở scope thật của organization/workspace**, tránh nhầm Git history size, Docker image size và Pipelines artifacts với LFS.

### 11.2. Bốn cách tối ưu

1. Không commit file build/`node_modules` hoặc backup database vào Git.
2. Dùng `.gitignore` và `.gitattributes` để định rõ loại file theo LFS.
3. Dùng object storage/artifact registry cho dữ liệu cần retention riêng.
4. Lập chính sách retention khi nhiều versions của binary lớn được lưu trong LFS.

**Không xóa ngẫu nhiên Git LFS objects trên repository production** để chữa lỗi quota: có thể làm hỏng clone/history, cần quy trình migration và đánh giá dependencies.

### 11.3. Giá overage LFS

Theo trang billing, Standard/Premium có mức tham khảo **10 USD/100 GB LFS bổ sung** trên mỗi kỳ tương ứng. Đơn vị mua/đo có thể theo khối; nếu vượt 0,1 GB **không nhất thiết trả theo 0,1/100 của gói**. Dùng bảng billing thực tế để dự báo.

## 12. Packages và nguồn tài nguyên mới trên Cloud

Từ năm 2026, **Bitbucket Packages** hỗ trợ container/OCI, Maven, npm, NuGet và PyPI ở những workspace đủ điều kiện. **Standard/Premium** có quyền dùng native package registry; **Free không được mặc định có tính năng này**.

### 12.1. Hai loại usage riêng

| Meter | Đơn vị | Ví dụ |
| --- | --- | --- |
| **Packages Storage** | GB lưu các package/image versions | 3 image × 500 MB × 10 versions ≈ 15 GB |
| **Packages Network** | GB egress/download | Package 1 GB tải 10 lần ≈ 10 GB |

Với build matrix CI, ngay cả khi artifact được upload một lần, **100 jobs tải cùng một image lớn** có thể tạo egress đáng kể. Quota build minutes và package network là **hai nguồn chi phí khác nhau**.

### 12.2. Mức giá tham khảo

Trang Atlassian billing công bố overage Packages Storage khoảng **0,35 USD/GB/tháng** và Packages Network khoảng **0,70 USD/GB**, theo chính sách/allowance đang áp dụng. Đây là giá tham khảo, không tính thuế/ưu đãi/contract riêng.

Ví dụ:

~~~text
Phần storage overage được tính phí: 20 GB
Phần network overage được tính phí: 80 GB
Giả sử đều được tính đúng đơn giá niêm yết:
  Storage: 20 × 0,35 = 7,00 USD
  Network: 80 × 0,70 = 56,00 USD
  Tổng overage ví dụ = 63,00 USD
~~~

**Đây là tính trên phần vượt allowance, không phải mọi usage**. Phải lấy allowance/billing scope thực từ organization, không mặc định mọi package upload đều bị tính overage.

### 12.3. Khi nào Standard đã đủ?

Nếu nhóm chỉ cần **publish/consume internal npm/NuGet/PyPI/container images**, repository-linked permissions và artifact storage thông thường, **Standard có thể đủ**. Không cần chọn Premium **chỉ vì muốn native Packages**.

Nếu đồng thời yêu cầu **enforced merge checks**, **project/workspace access token** cho bot tập trung, **custom deploy permissions** hoặc **IP allowlist**, đánh giá Premium riêng trên các điều kiện đó.

### 12.4. Tránh lộ package

- Native Packages **Private** theo repository permissions; **Internal** có thể đọc được bởi mọi workspace member theo docs.
- Xem lại package visibility khi cấp Internal, vì artifact có thể chứa code/source maps không muốn chia sẻ.
- Không publish nhầm npm package lên npmjs.com, PyPI lên pypi.org, NuGet lên nuget.org do client default.
- Pin versions/digests, scan/attest và chỉ publish từ pipeline/branch được phê duyệt.

## 13. Deployment permissions: từ quyền merge tới quyền phát hành

Một ứng dụng có thể có 50 developers nhưng chỉ 3 người được triển khai production. **Quyền merge vào `main` không nên tự cấp quyền deploy Production.**

### 13.1. Quản lý environments

Trong Bitbucket Pipelines, bước deployment được đánh dấu:

~~~yaml
pipelines:
  branches:
    main:
      - step:
          name: Verify source
          script:
            - echo "Run approved build and quality checks here"
      - step:
          name: Production deployment review - dry run
          deployment: production
          trigger: manual
          script:
            - echo "DRY RUN: no production mutation performed"
~~~

**Đây là khung dry-run**, không triển khai ứng dụng. `deployment: production` đưa step vào phạm vi environment, hỗ trợ **deployment variables và tracking**, còn `trigger: manual` yêu cầu người dùng có quyền kích hoạt bước. **Manual step không phải tương đương custom deployment permissions hoặc release approval**.

### 13.2. Free/Standard và Premium

| Câu hỏi | Free/Standard | Premium |
| --- | --- | --- |
| Có thể dùng deployment environments? | Có theo limits | Có |
| Có thể định nghĩa `deployment: production`? | Có | Có |
| Có thể dùng manual steps? | Có | Có |
| Có thể quản lý variables riêng cho environment? | Có theo tính năng hỗ trợ | Có |
| **Custom deployment permissions** theo user/group | **Không thuộc gói** | **Có** |
| Giới hạn user/group được trigger Prod theo policy chi tiết | Phải dùng cơ chế khác/điều kiện còn lại | Dùng custom permissions với repo write và policy |
| Tự động/scheduled deployment có luôn bypass permissions? | Không nên giả định | **Không**; custom restriction có thể khiến job bị pause |

Atlassian mô tả custom deployment permissions là **Premium-only**, cấu hình ở **Repository settings → Pipelines → Deployments → environment → Deployment permissions**. Người được thêm vào danh sách vẫn phải có **quyền Write** cần thiết đối với repository để chạy pipeline; chỉ được liệt kê trong deployment allowlist không tự cấp Git Write.

### 13.3. Khi nào đây là điều kiện bắt buộc?

~~~text
Policy yêu cầu:
  Developers: PR + CI + merge
  QA: review + Staging deployment
  Release Engineers: Production deployment
  Automation: không dùng long-lived production admin token

Nếu phân quyền tới Production phải cưỡng chế trong Bitbucket:
  → cần xem Premium custom deployment permissions.
~~~

Nếu tổ chức đã có một **deployment orchestrator độc lập** với chính sách quyền nghiêm ngặt, có thể giữ Standard cho Bitbucket nhưng **phải kiểm định end-to-end** rằng Bitbucket CI không thể tự vượt qua cổng phát hành. Không được xem một lệnh `echo "Approved"` trong YAML của developer là approval thực.

## 14. Các kiểm soát bảo mật Premium cần đánh giá riêng

### 14.1. Require two-step verification (2SV)

Bitbucket Premium có thể **bắt buộc 2SV** đối với người truy cập **private workspace content**. Không nhầm “từng user có thể bật 2SV” với “workspace admin yêu cầu mọi user dùng 2SV”.

### 14.2. IP allowlisting

Premium có thể giới hạn truy cập source Git/private content theo **địa chỉ IP/CIDR** được duyệt. Ví dụ:

~~~text
Mạng công ty/VPN:       được phép truy cập private Git data
Self-hosted CI egress:  phải nằm trong allowlist nếu clone private repo
Địa chỉ cá nhân khác:   bị từ chối theo access controls
~~~

**Chú ý:** Private source/Git data có thể được bảo vệ, nhưng một số **metadata như PR title, comment và repository name không nhất thiết chịu cùng restriction** theo Atlassian. Không quảng bá IP allowlist như cơ chế bảo vệ mọi bit thông tin Bitbucket.

### 14.3. Require signed commits

Theo tài liệu Cloud, **require verified signature cho commits được push** ở repository/project hoặc workspace là **Premium-only**. Nó giúp chống nhận những commit không có chữ ký hợp lệ, nhưng phải chuẩn bị:

- Devs có GPG/SSH signing keys phù hợp.
- CI bots tạo commits có signing policy, không dùng key tùy tiện.
- Bitbucket-signed system commits (merge commit/browser edits) được cấu hình nếu cần.
- Thử các merge strategies, lịch sử commit cũ, force-push và third-party integrations.

**Signed commit không chứng minh code an toàn**; nó chỉ tăng mức tin cậy về nguồn xác thực. PR review, scanning và branch restrictions vẫn phải hoạt động.

### 14.4. Atlassian Guard không nằm trong cùng phép so sánh

Một organization có thể cần **SAML SSO, SCIM provisioning, managed account authentication policies**. Những thứ này thuộc **Atlassian Guard Standard/organization identity controls** khi được hỗ trợ.

~~~text
Bitbucket Cloud Premium:
  enforced merge checks, IP allowlist,
  custom deployment permissions, required signed commits...

Atlassian Guard Standard:
  SAML SSO, SCIM accounts, authentication policies...

Premium Runners:
  capacity/concurrency và runner features bổ sung...
~~~

**Ba loại entitlement khác nhau**. Không mua Premium và mặc nhiên ghi “SSO/SCIM included” trên bảng governance nếu chưa có hợp đồng Guard và IdP setup tương ứng.

## 15. Self-hosted runners và sự khác nhau giữa Cloud minutes và runner costs

### 15.1. Runner không nhất thiết miễn phí toàn phần

Bitbucket hỗ trợ **self-hosted runners**: repository runner phục vụ một repo; workspace runner có thể phục vụ nhiều repos cùng workspace. Theo Atlassian, **thời gian build chạy trên self-hosted runners không bị tính vào Cloud build minutes**.

Nhưng doanh nghiệp phải tự trả:

- Host/VM/Kubernetes compute, RAM, disk, registry pulls và điện/mạng.
- Cập nhật OS/Docker/Java/agent, bảo mật network và credentials.
- Người vận hành, logs/monitoring, backup/disaster recovery.
- Chi phí **Premium Runners** nếu kích hoạt các tính năng/concurrency tính phí.
- Chi phí network/artifact registries ngoài Bitbucket.

**Không kết luận Standard đủ CI chỉ vì có 10 self-hosted runners**: phải xem runner labels, capacity/queue, tính năng và giới hạn đồng thời hiện hành.

### 15.2. Hai loại “Premium” hay bị nhầm

| Tên | Ý nghĩa | Điều kiện/chi phí |
| --- | --- | --- |
| **Bitbucket Cloud Premium plan** | Seat plan với enforced merge/security/deployment policies | Theo người dùng/gói |
| **Premium Runners** | Tính năng runner nâng cao: runner groups, queue priority, concurrency, storage, update... | Tùy workspace đã bật, số concurrent slots và billing |

Atlassian mô tả một số tình huống **Standard workspace dùng Premium Runners** có mức concurrent slot mặc định khác **Premium workspace**, và tăng concurrency có thể thu phí riêng. Tài liệu runner năm 2026 cũng nêu **Free Runners vs Premium Runners** và các giới hạn khác nhau; không coi mọi con số là bất biến vì sản phẩm đang cập nhật.

### 15.3. Kiểm tra trước khi dựa vào runners

1. Mở **Workspace settings → Pipelines → Workspace runners**.
2. Kiểm loại **Free/Premium Runners** hiện hành và khả năng cấu hình concurrency.
3. Kiểm số runner **Online**, platform/architecture và `runs-on` labels.
4. Đo thời gian **step queue** và số jobs chạy đồng thời.
5. Kiểm logs/reports khi job thiếu resource hoặc image pull failure.
6. Lập TCO cho host + agent ops + premium runner slots.
7. Thử workload sandbox vào giờ cao điểm, không chỉ lúc workspace rảnh.

### 15.4. Ví dụ workload có thể chuyển sang runner

~~~yaml
pipelines:
  custom:
    integration-on-self-hosted:
      - step:
          name: Test on approved Linux Docker runner
          runs-on:
            - self.hosted
            - linux
            - pool.integration
          script:
            - echo "Replace with approved integration tests"
~~~

**Điều kiện:** phải có Linux Docker runner thật đang Online và gắn `pool.integration`. Đây là ví dụ smoke test, không phải một cách tự tạo runner. Labels chỉ **định tuyến**, không phải bảo vệ secrets/production access.

## 16. Code Insights, Jira, webhook và hệ sinh thái bên thứ ba

### 16.1. Code Insights

**Code Insights** cho phép đưa báo cáo (coverage, static analysis, security findings) vào PR/code review. Bảng pricing Atlassian liệt kê một mức hạn chế **3 integrations** trên Free/Standard và **unlimited** trên Premium ở các loại tích hợp được hỗ trợ.

Không suy ra cứ mua Premium là đã có SAST tool hay vulnerability scanner; **công cụ phải được cài/kết nối**, tạo report đúng commit/PR và có quyền phù hợp. Nếu cần biến report thành **required custom merge check**, lại phải xem Forge app/Required/Premium như mục 8.

### 16.2. Jira và collaboration

Jira integration giúp liên kết issue keys, commits, PR, build/deployment status. **Nó không chứng minh đã mua Jira phù hợp hoặc giải quyết việc Atlassian Cloud bỏ native Bitbucket Issues/Wikis vào 2026**.

Nếu doanh nghiệp dùng Jira Cloud làm issue tracker, chi phí và app access Jira cần xét **riêng**. Code merge policy cần gắn trạng thái build và approvals thực tế; “ticket Done” không tự chứng minh deployment an toàn.

### 16.3. Webhooks và automation

Webhooks, REST API và OAuth/apps có thể hỗ trợ notifications/automation trên nhiều plan, nhưng:

- Có quyền tạo webhook hay token phù hợp không?
- Có rate limits, event delivery retries và duplicate prevention không?
- Bot có được tự merge/deploy hay chỉ report?
- Credential có expiry/rotation, owner và audit không?
- Custom integration hoặc Marketplace app có license riêng không?

**Không nâng Premium chỉ vì muốn gửi webhook**, cũng không tin webhook có thể thay thế một native required merge check mà chưa đánh giá enforcement và lỗ hổng bypass.

## 17. Xác định mức độ quản trị trước khi chọn gói

### 17.1. Level 0 — học tập/sandbox

~~~text
Người dùng        : 1–5
Repository        : vài repo sandbox
PR               : voluntary review
CI               : rất ít, dưới 50 min/tháng
LFS              : dưới 1 GB
Packages         : không cần native Packages
Mandatory checks : không yêu cầu
~~~

**Đánh giá:** Free là điểm bắt đầu hợp lý. Nhưng không dùng Free như giải pháp thay thế chính sách audit nếu source production có ràng buộc bắt buộc approvals/build.

### 17.2. Level 1 — nhóm phát triển đang tăng trưởng

~~~text
Người dùng        : 12–25
Repository        : nhiều private repos
PR               : review policy có chủ sở hữu
CI               : 1.500–2.300 min/tháng
LFS              : 2–4 GB
Packages         : dùng npm/NuGet/PyPI internal
Mandatory checks : cảnh báo được chấp nhận theo risk assessment
~~~

**Đánh giá:** Standard có thể đủ nếu kiểm soát tổ chức **chấp nhận advisory checks** hoặc có gate độc lập được thẩm định. Đặt branch restrictions để giới hạn **ai** được merge. Không quảng bá Standard là đã **chặn** mọi PR thiếu approvals.

### 17.3. Level 2 — ứng dụng nhạy cảm có policy bắt buộc

~~~text
Người dùng            : 8–40
Source branch         : protected main/release
Approvals             : tối thiểu 2
Build                 : CI last commit phải pass
Review tasks          : không còn unresolved
Approval invalidation : source đổi phải review lại
Production            : chỉ release group được deploy
Private content       : require 2SV / IP allowlist
Signed commits        : bắt buộc
~~~

**Đánh giá:** Premium phù hợp vì các điều kiện **enforced merge checks, deployment permissions và security controls** là yêu cầu chính, ngay cả khi số users/CI minutes đủ Standard.

### 17.4. Level 3 — doanh nghiệp đa workspace

~~~text
Người dùng            : hàng trăm, phân theo nhiều teams
Workspaces            : engineering, platform, vendor, sandbox
Identity              : SSO/SCIM/managed accounts
Policy                : project-level branch/merge checks
Automation            : scoped repo/project/workspace tokens
Runner                : pool chung, concurrency cao
Supply chain          : signed commits, package provenance
Cost                  : organization-level meters và chargeback
~~~

**Đánh giá:** Có thể cần **Premium + Atlassian Guard + runner capacity** nhưng phải đánh giá **từng workspaces, từng quyền và các hợp đồng độc lập**. Một workspace dùng Premium không tự chuyển mọi workspace khác sang Premium hoặc tự làm các nhóm/permissions đồng bộ.

## 18. Ma trận quyết định theo yêu cầu bắt buộc

Thay vì hỏi “Premium có đáng tiền không?”, hãy viết các điều kiện và bằng chứng:

| Yêu cầu | Mức ưu tiên | Free | Standard | Premium | Bằng chứng cần kiểm |
| --- | --- | --- | --- | --- | --- |
| Hỗ trợ 4 users, Git + PR | MUST | Đạt | Đạt | Đạt | Test clone/PR/review |
| 18 users | MUST | Không đạt | Đạt | Đạt | Member count |
| Không direct push `main` trừ maintainers | MUST | Có khả năng | Có | Có | Test branch restriction |
| PR thiếu 2 approvals **không thể** merge | MUST | **Không** với advisory | **Không** | **Có**, nếu enforce | Test PR 0 approvals |
| CI build fail **không thể** merge | MUST | **Không** với advisory | **Không** | **Có**, nếu enforce | Test last-commit fail |
| Chặn unresolved PR tasks | MUST | Advisory | Advisory | Enforced khi bật | Test unresolved task |
| 3.000 Cloud build minutes/tháng | MUST | Thiếu | Thiếu 500 trước overage | Trong quota | Usage forecast + extra minutes cost |
| 8 GB LFS | MUST | Thiếu | Thiếu 3 GB trước overage | Trong quota | Usage meter |
| Native npm/NuGet/PyPI Packages | MUST | Không | Có | Có | Package sandbox |
| Chỉ release group deploy Prod trong Bitbucket | MUST | Không có custom permission | Không có custom permission | Có | User-denied test |
| Project/workspace scoped automation token | SHOULD | Không | Không | Có | Token UI/API |
| Required signed commits | SHOULD | Không | Không | Có | Unsigned push denied |
| SAML SSO và SCIM | MUST | Phụ thuộc Guard | Phụ thuộc Guard | Phụ thuộc Guard | Guard/IdP entitlement |

**Một hàng MUST không đạt có thể loại cả plan**, dù nó rẻ hơn hoặc có quota CI thừa. Nếu thay bằng control ngoài Bitbucket, phải có **risk acceptance** và **chứng cứ chặn bypass** của bộ phận được ủy quyền.

## 19. Kịch bản ngân sách: so gói và overage đúng cách

### 19.1. Tổng chi phí dự kiến (TCO)

~~~text
Monthly TCO =
  Bitbucket seat subscription
  + Pipelines build-minute overage
  + Git LFS overage
  + Packages Storage overage
  + Packages Network overage
  + Premium Runners extra/concurrency (nếu bật)
  + Self-hosted infrastructure/operations
  + Atlassian Guard / Jira / Marketplace app fees
  + Chi phí vận hành/tuân thủ liên quan
~~~

Đây là **mô hình quyết định**, không phải công thức API invoice của Atlassian. Dữ liệu **seat pricing** và **meter** có thể có đơn vị, chu kỳ và scope khác nhau.

### 19.2. Tính chi phí trên cùng một kịch bản

Giả sử:

~~~text
20 users
Cloud build forecast: 2.496 minutes/month
LFS: 4,2 GB
Packages: có sử dụng nhưng không vượt allowance được báo
Yêu cầu: không bắt buộc enforced PR checks
~~~

Khi đó Standard có thể đáp ứng quota danh nghĩa **2.500 phút/5 GB LFS**, nhưng headroom CI chỉ 4 phút. Các lựa chọn:

1. **Tối ưu CI** và giữ Standard nếu giữ được chất lượng/giới hạn.
2. **Tính overage** khi vượt 2.500; so với chênh lệch seat pricing.
3. **Chuyển test phù hợp sang runner** khi có nguồn vận hành an toàn/cost hiệu quả.
4. **Nâng Premium** nếu governance muốn mandatory merge/deployment/security controls; headroom phút chỉ là lợi ích phụ.

Nếu yêu cầu thay bằng:

~~~text
PR phải có 2 approvals + 1 successful build cuối cùng,
không unresolved tasks, chặn merge bằng nền tảng.
~~~

thì lựa chọn phải xét **Premium enforcement** trước khi so overage. Không dùng phép toán “Standard rẻ hơn 87 USD/tháng” làm lý do bỏ một yêu cầu **MUST**.

### 19.3. Sai lầm của tính theo wall-clock

Một nhóm báo “job chạy nhanh còn 5 phút” nhưng có 4 test matrix steps chạy cùng lúc, mỗi step 5 phút ở 2x:

~~~text
Wall-clock (bỏ overhead): xấp xỉ 5 phút
Build minutes           : 4 steps × 5 min × 2 = 40 phút
~~~

Chọn plan theo **40 build minutes**, không theo “5 phút đồng hồ”. Điều này có thể quyết định nhóm nên tối ưu suite, đổi size hoặc quản lý trigger.

## 20. Nâng và hạ gói: thao tác billing có rủi ro vận hành

### 20.1. Trước khi nâng lên Premium

1. Xác nhận **workspace và organization** đúng, tránh mua nhầm.
2. Kiểm tra hiện tại Free/Standard, số users tính phí, cycle, monthly/annual billing.
3. Ghi yêu cầu bắt buộc: merge checks, deploy permissions, IP allowlist, signed commits, token scope.
4. Chụp/ghi lại policy snapshot không chứa secret: branch restrictions, approvals, CI.
5. Có **billing admin** để xem giá và **workspace/repo admins** cấu hình features; hai vai trò không tự là một.
6. Lấy quote/ước lượng tổng chi phí gồm meters/Guard/runner.
7. Chuẩn bị PR sandbox cho **negative enforcement test**.
8. Phê duyệt thay đổi và thông báo developers/release team.

### 20.2. Đường dẫn tham khảo để đổi plan

Theo Atlassian:

~~~text
Bitbucket Cloud
  → chọn workspace
  → Workspace settings
  → Plans and billing / Plan details
  → Upgrade plan hoặc Change plan
  → chọn Standard / Premium theo entitlement
  → kiểm thông tin thanh toán/phê duyệt
~~~

Billing mới có thể được quản lý tại:

~~~text
admin.atlassian.com
  → chọn organization
  → Billing and subscriptions
  → Subscription / usage/plan details
~~~

**Đây không phải lệnh tự động và không nên thao tác trong bài lab trên workspace thật**. Quyền billing, tên menu và phương thức thanh toán có thể khác nhau theo tổ chức.

### 20.3. Sau khi nâng gói

- Bật **Prevent a merge with unresolved merge checks** cho branches/patterns thực sự cần.
- Cấu hình reset approvals và custom required checks nếu yêu cầu.
- Thiết lập deployment permissions, 2SV/IP access controls và signed commits **theo change plan**.
- Kiểm repo/project/workspace access tokens và inventory automation.
- Xem lại quotas/meters/runners và cost alerts.
- Chạy PR **đỏ**, PR **thiếu approvals**, PR **unresolved tasks**, user **không có deploy permission**.

Chỉ đánh dấu governance **PASS** khi kết quả thử thực tế cho thấy thao tác bị chặn theo mục tiêu, không chỉ khi billing status chuyển sang Premium.

### 20.4. Trước khi hạ từ Premium xuống Standard/Free

**Đây là thay đổi có thể làm mất controls bắt buộc.** Cần:

1. Kiểm kê toàn bộ Premium features đang dùng (required checks, deploy permissions, allowlist, tokens, signed commits).
2. Xác định controls sẽ mất hoặc biến thành advisory, đặc biệt **merge enforcement**.
3. Đề xuất biện pháp thay thế được owner phê duyệt, nếu có.
4. Kiểm users count: về Free cần **không vượt 5 users** và đáp ứng hạn mức.
5. Rà Pipelines build minutes, LFS, Packages và runners trước khi đổi.
6. Sao lưu policy/evidence theo bảo mật, không xuất secrets công khai.
7. Hẹn cửa sổ thay đổi, chạy tests quyền/code merge/deploy sau downgrade.

Trang Atlassian billing lưu ý downgrade có thể **làm mất Premium settings đã lưu** trong những tình huống nhất định. Không thử hạ gói để “tiết kiệm một ngày” trên môi trường production rồi mong mọi policy vẫn nguyên.

## 21. Hướng dẫn thiết lập baseline governance tối thiểu

### 21.1. Baseline trên Free/Standard

Dù không có enforced merge checks, nhóm vẫn nên:

1. Tách workspace/project/repository permissions theo least privilege.
2. Hạn chế direct writes vào `main` bằng **branch restrictions**.
3. Dùng PR thay vì force-push, gán reviewers/default reviewers.
4. Tạo checklist minimum approvals/build status/tasks **để cảnh báo**.
5. Chạy unit/integration tests trên **commit mới nhất** và không nuốt exit code.
6. Yêu cầu người có quyền merge xem warnings và không merge khi chưa có approval **theo policy con người**.
7. Theo dõi ngoại lệ và kiểm toán những merge vượt cảnh báo; cân nhắc Premium nếu cần enforcement đáng tin cậy.
8. Giới hạn tokens, runner access, artifact/secrets, có quy trình offboarding.

**Điểm yếu cần ghi rõ trong risk register:** người có quyền merge vẫn có thể bỏ qua cảnh báo built-in merge checks. Branch restriction giới hạn ai được merge nhưng **không biến một người được phép merge thành không thể bỏ qua mọi warning**.

### 21.2. Baseline trên Premium

Bổ sung:

1. **Required merge checks** và negative tests.
2. **Review after updates**: reset approvals theo policy.
3. Required custom Forge checks khi có use case và app tương thích.
4. **Custom deployment permissions** bảo vệ Staging/Production nếu cần.
5. **Require 2SV**, IP allowlisting cho private content khi yêu cầu.
6. **Require signed commits** và signed system commits khi phù hợp.
7. Token project/workspace scoped cho automation có owner rõ.
8. Audit định kỳ quyền và kiểm tra cấu hình vẫn đang bật.

## 22. RACI: ai chịu trách nhiệm quyết định plan và policy?

| Công việc | Workspace admin | Repo/project admin | Platform/DevOps | Security/Compliance | Billing/Finance |
| --- | --- | --- | --- | --- | --- |
| Kiểm kê users/workspaces | **A/R** | C | I | C | C |
| Thiết kế branch permissions | C | **A/R** | C | C | I |
| Thiết lập PR merge checks | C | **A/R** | C | C | I |
| Đặt required compliance checks | C | R | R | **A** | I |
| Ước lượng build minutes/LFS | C | R | **A/R** | I | C |
| Kiểm Packages Storage/Network | C | R | **A/R** | I | C |
| Xác định runner capacity | C | C | **A/R** | C | C |
| Quyết định gói/ngân sách | C | C | C | C | **A/R** |
| Cấu hình production permissions | C | R | R | **A** | I |
| Kiểm tra triển khai đúng policy | R | R | R | **A** | I |

**RACI ở đây là mô hình minh họa**, không phải nhóm role có sẵn trong Bitbucket. A = accountable, R = responsible, C = consulted, I = informed. Mỗi công ty điều chỉnh theo mô hình phê duyệt, tránh nhiều A xung đột cho một thay đổi bảo mật.

### 22.1. Decision record

Lưu ngắn gọn:

~~~text
Decision ID       : GOV-2026-014
Workspace         : commerce
Plan proposed     : Premium
Reason MUST #1    : enforce 2 approvals + successful CI latest commit
Reason MUST #2    : custom Production deployment permissions
Reason SHOULD     : IP allowlist private repos
Expected users    : 20
Pipelines forecast: 2.496 build minutes/month
LFS forecast      : 4.2 GB
Packages          : internal, budget metered separately
Runner choice     : shared Linux Docker pool, independent cost
Guard requirement : SSO evaluated separately
Approval          : security owner + billing owner
Verification      : sandbox PR denied when CI failed
Review date       : next quarterly governance review
~~~

Đây là **mẫu biên bản**, không phải một API record của Atlassian. Đừng ghi số thẻ thanh toán, access tokens hoặc bí mật sản xuất vào tài liệu governance.

## 23. Troubleshooting: chọn gói đúng mà hành vi vẫn sai

| Triệu chứng | Nguyên nhân có thể | Kiểm tra/hướng xử lý |
| --- | --- | --- |
| Premium rồi PR vẫn merge khi CI fail | Chưa bật `Prevent a merge with unresolved merge checks` hoặc sai branch scope | Kiểm rule, dùng PR fail trên `main` |
| Có 2 approvals nhưng commit mới chưa được review | Reset approvals chưa bật | Xem Premium reset approvals/policy |
| Standard hiển thị minimum approvals nhưng không chặn merge | Built-in checks **advisory** | Không coi warning là enforcement; cân nhắc Premium |
| User không direct push `main` được | Branch restriction hoạt động | Kiểm access, không nhầm với CI merge check |
| Reviewer đã pass nhưng user vẫn không merge được | Branch merge access thiếu, conflict hoặc permission khác | Kiểm quyền repo và restrictions |
| Custom Forge check không hiển thị | App chưa cài/không cung cấp check | Cài/kiểm app, scopes và plan |
| Custom check hiện nhưng fail vẫn merge | Không đánh dấu Required/Premium chưa enforce | Kiểm setting, dùng negative test |
| Production deploy có thể chạy từ người không thuộc release | Custom deployment permissions thiếu/sai | Kiểm Premium env ACL, thử user bị từ chối |
| Manual step bị pause dù release job tự động | Deployment permissions có thể chặn scheduled/automated jobs | Dùng approved operator resume theo policy |
| Thấy Git SSO không hoạt động sau upgrade Premium | SSO thuộc Guard/IdP riêng | Kiểm organization/Guard và domain claim |
| IP allowlist chặn developers | VPN egress IP/CIDR sai | Rà IP, cập nhật an toàn theo admin |
| IP allowlist chặn runner clone | CI egress IP không được cho phép | Kiểm runner/network, đừng tắt allowlist |
| Require signed commits chặn Git push | Developer/CI commit chưa ký hợp lệ | Hướng dẫn ký commit, kiểm bot/merge strategy |
| Package Registry không có trên Free | Packages cần Standard/Premium | Xem plan, nâng khi có nhu cầu |
| Không tạo được project access token | Premium-only feature | Dùng repo token hoặc đánh giá nâng Premium |
| Cloud minutes tăng dù job nhanh | Parallel steps, 2x/4x/8x, retries | Tính tổng size-weighted runtime |
| 2.500 minutes hết trước dự báo | Cấu hình branch/default + PR trùng | Phân tích usage per repo/job, sửa triggers |
| Dùng self-hosted mà vẫn thấy phí CI | Có Cloud steps khác trong pipeline hoặc Premium Runners costs | Tách meter Build Minutes vs Runner costs |
| Build bị queue | Concurrent capacity/runner labels | Xem runner Online, pool, queue/plan |
| LFS > quota nhưng repo code nhỏ | LFS là storage meter riêng | Xem LFS usage theo scope thực |
| Packages egress cao | CI tải image/package nhiều lần | Kiểm cache/versioning, usage meters |
| Billing báo số khác spreadsheet | Progressive tier/tax/annual/allowance/overage | Dùng invoice/Atlassian billing |
| Không sửa plan được | Thiếu billing admin hoặc workspace entitlement | Nhờ đúng admin, không nâng Git Admin bừa |
| Sau downgrade required checks mất | Hạ gói làm mất Premium features/settings | Kích hoạt rollback plan, review policy |
| Mỗi workspace có quota khác kỳ vọng | Billing mới gộp organization meters | Kiểm organization scope và plan details |

### 23.1. Gỡ lỗi theo thứ tự ngắn nhất

~~~text
1. Xác nhận workspace và plan thực.
2. Xác nhận người dùng/role và branch target.
3. Phân biệt branch restriction với merge check.
4. Kiểm Premium entitlement và nút enforce.
5. Kiểm latest commit CI, reviewers, tasks, custom check apps.
6. Kiểm deployment environment permissions.
7. Xem Pipelines usage, LFS, Packages và runner queues.
8. So số liệu billing/plan và dự báo.
9. Dùng sandbox PR/user để thử hành vi.
10. Ghi decision và controls owners.
~~~

## 24. Bài thực hành: đánh giá hai workspace giả lập

**Mục tiêu:** người học đưa ra lựa chọn gói, giải thích bằng **bằng chứng** chứ không chỉ “Premium nhiều chức năng hơn”.

### 24.1. Workspace A — Student Lab

~~~text
Users                      : 4
Repositories               : 6
PR review                  : 1 người xem, không bắt buộc chặn
Monthly CI forecast        : 40 build minutes
Git LFS                    : 0.4 GB
Packages                   : không
Production deployment      : không
Enforced merge checks MUST : không
~~~

**Bài tập:**

1. Chọn gói tối thiểu thỏa yêu cầu.
2. Tạo repository sandbox có branch `main` và branch restriction.
3. Tạo PR fail CI nhưng **không merge thật**; nhận biết warning khác block.
4. Viết 2 rủi ro khi dùng Free cho mã production.
5. Xác định trigger nào có thể làm 40 phút thành hơn 50 phút.

**Đáp án gợi ý:** Free nếu hiện trạng/entitlement đúng. Cần theo dõi 10 phút headroom, và không tuyên bố merge checks được enforce.

### 24.2. Workspace B — Commerce Production

~~~text
Users                      : 20
Repositories               : 15
Monthly CI forecast        : 2,496 build minutes
Git LFS                    : 4.2 GB
Packages                   : npm + NuGet nội bộ
Security requirement       : chỉ phép từ corporate/VPN IP
Merge requirement          : 2 approvals + last commit successful build
                             + no unresolved tasks, PHẢI CHẶN nếu thiếu
Production deployment      : chỉ release group
Automation                 : project token cho bot CI
~~~

**Bài tập:**

1. Khoanh những requirement **MUST** mà Standard không đáp ứng native.
2. Chọn plan và chỉ ra vì sao **2.496 < 2.500** vẫn không giải quyết yêu cầu merge.
3. Chọn 4 negative tests để chứng minh enforcement.
4. Đề xuất kế hoạch token/CI/prod deployment ít quyền nhất.
5. Dự báo chi phí seat theo con số công bố, sau đó đối chiếu billing thực và Guard/runner costs.

**Đáp án gợi ý:** Premium do **enforced merge checks, IP allowlist, custom deployment permissions và project access token**, không chỉ vì số phút. Sau upgrade phải bật chính sách và kiểm end-to-end trên sandbox.

### 24.3. Kịch bản thay đổi yêu cầu

Giả sử Workspace B **không còn** yêu cầu native enforced merge, IP allowlist, custom deployment permissions hoặc project tokens, và bộ phận security chấp thuận một orchestrator bên ngoài có kiểm soát tương đương. Khi đó:

- **Standard** có thể được cân nhắc lại.
- Số phút 2.496 quá sát quota, nên lập phương án tối ưu/mua thêm.
- Native Packages vẫn dùng được ở Standard.
- Cần chứng minh external gates thực sự ngăn deploy/merge ngoài chính sách.
- Phải ghi lại risk acceptance và audit evidence, không xóa controls trước approval.

### 24.4. Tiêu chí nghiệm thu

| Điều kiện | Minh chứng |
| --- | --- |
| Có danh sách yêu cầu MUST/SHOULD | Bảng nhu cầu theo 4 trục |
| Có so sánh plan | Matrix Free/Standard/Premium |
| Phân biệt branch restrictions và merge checks | Mô tả 2 hành vi khác nhau |
| Biết Premium chưa tự enforce | Kết quả PR negative test |
| Tính CI minutes đúng | Bảng 2.496 phút đã nhân step size |
| Tính LFS/Packages riêng | Usage meters đúng loại |
| Xét token/permissions theo scope | Repo/project/workspace token matrix |
| Tách Guard và Premium Runners | TCO có mục riêng |
| Có phương án downgrade an toàn | Policy inventory + rollback plan |
| Không lộ secret trong bằng chứng | Report chỉ có tên policy, build/status và redacted IDs |

## 25. Câu hỏi tự kiểm tra

1. **Vì sao không chọn gói chỉ theo số users?** Vì governance/enforcement và tài nguyên có thể quyết định trước.
2. **Free có giới hạn users nào?** Tối đa 5 theo pricing tham khảo.
3. **Standard và Premium có cần giới hạn 5 users của Free không?** Không.
4. **Branch restrictions và merge checks khác gì?** Một loại giới hạn người/nhóm thao tác trên branches, loại kia kiểm điều kiện PR.
5. **Built-in merge checks trên Standard có chặn merge khi thiếu approval không?** Không mặc định; thường advisory/warning.
6. **Premium bắt buộc chặn PR chưa đạt ngay sau khi thanh toán không?** Không; phải bật `Prevent a merge with unresolved merge checks` đúng scope.
7. **Có phải PR author tự approve sẽ được tính vào số approvals yêu cầu?** Không theo rule minimum approvals.
8. **Reset approvals khi source branch đổi có ích gì?** Giảm rủi ro code mới không được review sau approval cũ.
9. **Required Forge custom merge checks cần gì?** App có custom check và Premium Required/enforcement.
10. **Ai không được phép merge `main` nhưng checks pass thì sao?** Branch restriction vẫn chặn.
11. **Cloud minutes/tháng của Free, Standard, Premium?** 50, 2.500, 3.500 theo tài liệu.
12. **LFS tương ứng?** 1, 5, 10 GB.
13. **Hai steps 1x chạy song song 8 phút mỗi step dùng bao nhiêu build minutes?** 16, không phải 8.
14. **Một step 2x chạy 5 phút tính bao nhiêu?** 10 build minutes.
15. **Dùng 4x cho unit test luôn làm tiết kiệm minutes?** Không; nếu không giảm runtime đủ, chi phí minutes tăng.
16. **Self-hosted build có trừ Cloud build minutes không?** Theo Atlassian không, nhưng host/ops/Premium Runner costs còn.
17. **Premium Runners có giống Bitbucket Premium plan không?** Không, là entitlement/chi phí liên quan runner.
18. **Standard có native Packages không?** Có theo điều kiện Packages Standard/Premium.
19. **Packages Network khác Packages Storage?** Network là egress/download, Storage là GB lưu versions.
20. **Project và workspace access tokens cần gói nào theo docs?** Bitbucket Cloud Premium.
21. **Repository access token có cần Premium không?** Không cùng giới hạn Premium project/workspace tokens.
22. **Custom deployment permissions có trên Standard không?** Không, Premium-only.
23. **Nâng Premium có tự bật SSO/SCIM không?** Không; đánh giá Guard/IdP riêng.
24. **Require signed commits có phải Premium-only?** Có theo tài liệu.
25. **IP allowlist bảo vệ toàn bộ PR metadata không?** Không nên giả định; phạm vi chủ yếu private content/Git data.
26. **LFS 6 GB trên Standard có luôn không bị tính phí không?** Không; vượt allowance 5 GB cần xét overage.
27. **Khi usage gần 2.500 phút, cách xử lý đầu tiên là gì?** Đo theo repo/step và tối ưu trước khi mua/nâng.
28. **Vì sao sau downgrade phải kiểm merge checks lại?** Premium settings/enforcement có thể mất.
29. **SSO/Guard cost được tính vào Bitbucket seat plan tự động chưa?** Không được mặc định.
30. **Bằng chứng mạnh nhất rằng merge checks đã enforce?** PR không đạt rule bị ngăn merge trên đúng branch và user có quyền merge.

## 26. Checklist chọn gói và kiểm chứng

**Nhu cầu và quyền**

- [ ] Ghi số users hiện tại/dự báo, plan, workspace/organization thật.
- [ ] Đã phân quyền repo/project/workspace theo least privilege.
- [ ] Có bảng MUST/SHOULD cho branch restrictions, code review và merge policy.
- [ ] Không nhầm branch permissions với built-in advisory merge checks.
- [ ] Nếu bắt buộc chặn merge, xác minh Premium và đã bật enforcement.
- [ ] Có negative test cho approvals, latest-commit builds, tasks.
- [ ] Review code changes sau approval theo policy.
- [ ] Xác định token requirements: repo vs project/workspace.

**Bảo mật và phát hành**

- [ ] Đã tách Atlassian Guard SSO/SCIM khỏi Bitbucket Premium.
- [ ] Nếu cần private content 2SV/IP controls, xác minh Premium entitlement.
- [ ] Có kế hoạch allowlist cho VPN/CI runners để tránh lockout.
- [ ] Nếu cần verified signed commits, đã thử Git CLI/CI/bot.
- [ ] Production deployment permissions đúng người/nhóm.
- [ ] Secrets/token/runner identities không bị cấp rộng cho PR.
- [ ] Jira, Code Insights, webhook, Forge/Marketplace costs được xét riêng.

**Tài nguyên**

- [ ] Đã lấy số build minutes thật theo repo/step và hệ số size.
- [ ] Có dự báo 3 tháng, kể cả retries/parallel/scheduled jobs.
- [ ] Đã tính Git LFS storage khác Git repository/code size.
- [ ] Đã tính Packages Storage và Packages Network theo meters.
- [ ] Hiểu runners self-hosted không dùng Cloud minutes nhưng có TCO.
- [ ] Đã kiểm queue/concurrency/Premium Runners nếu dùng.
- [ ] Đã có cost budget và trigger giám sát overage.
- [ ] Đã kiểm current pricing/billing tại organization.

**Chuyển đổi plan**

- [ ] Có owner/billing approver, change ticket, risk assessment.
- [ ] Có snapshot policy và chi tiết Premium settings đang dùng.
- [ ] Sau upgrade, admin đã bật controls và thử behavior.
- [ ] Trước downgrade, đã tìm controls bị mất và kế hoạch thay thế.
- [ ] Không downgrade production chỉ để thử UI.
- [ ] Đã ghi decision, evidence, exceptions và lịch review.

## 27. Tổng kết và tài liệu tham khảo

**Lựa chọn gói Bitbucket Cloud nên bắt đầu từ chính sách, sau đó mới tính quota và giá:**

1. **Free**: hợp cho nhóm tối đa 5 users với nhu cầu CI/LFS nhỏ và review không yêu cầu native enforcement.
2. **Standard**: cho nhóm lớn hơn, CI/LFS tăng và dùng native Packages, nhưng **built-in merge checks không tự chặn PR chưa đạt**.
3. **Premium**: khi cần **enforced merge checks**, quyền deployment chi tiết, IP allowlisting/require 2SV, signed commits và project/workspace-scoped automation tokens.
4. **Pipelines & meters**: tính build minutes theo từng step **nhân size**, không theo wall-clock; tách LFS, Packages Storage/Network và runner costs.
5. **Governance vận hành**: mua gói đúng chưa đủ — phải **bật policies, test negative cases, theo dõi usage và audit liên tục**.

### Nguồn Atlassian chính thức (đối chiếu tháng 12/2026)

1. [Bitbucket Cloud — Plans & pricing](https://www.atlassian.com/software/bitbucket/pricing) — ba gói, user-tier pricing, quyền và tài nguyên.
2. [Atlassian — Cloud pricing changes effective 13 October 2026](https://wac-cdn-a.atlassian.com/licensing/future-pricing/cloud/list/pricing-tables) — điều chỉnh giá, monthly progressive tiers/annual.
3. [Atlassian — Limitations of Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/limitations-of-bitbucket-pipelines/) — 50/2.500/3.500 minutes, 1/5/10 GB LFS, steps limits.
4. [Atlassian — Manage your plan and billing](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/) — organization usage meters, Pipelines usage, overages và plan changes.
5. [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — advisory vs `Prevent a merge with unresolved merge checks` trên Premium.
6. [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/) — giới hạn write/merge trên branch patterns.
7. [Atlassian — Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/) — áp branch permissions/merge settings đồng nhất trong project.
8. [Atlassian — Set up and use custom merge checks](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-custom-merge-checks/) — Forge checks, Premium Required và project-level admin.
9. [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/) — Pipelines step size, resources và build minute multipliers.
10. [Atlassian — Parallel step options](https://support.atlassian.com/bitbucket-cloud/docs/parallel-step-options/) — parallel runtime so với tổng build minutes.
11. [Atlassian — How build minutes/seconds are calculated](https://support.atlassian.com/bitbucket-cloud/kb/how-build-minutes-seconds-are-calculated-in-bitbucket-cloud/) — ví dụ 2x/4x/8x và bước song song.
12. [Atlassian — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/) — repository/workspace runners, self-hosted usage, queues và Premium Runners.
13. [Atlassian — Configure runner concurrency and inspect step queue](https://support.atlassian.com/bitbucket-cloud/docs/configure-runner-concurrency-and-inspect-step-queue/) — concurrent slots, queue và billing runners.
14. [Atlassian — Set custom deployment permissions for your environments](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/) — Premium-only authorization, Write permission và behavior scheduled runs.
15. [Atlassian — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/) — environments, deployment variables, history và permissions.
16. [Atlassian — Control access to private content in a workspace](https://support.atlassian.com/bitbucket-cloud/docs/control-access-to-private-content-in-a-workspace/) — Premium require 2SV/IP allowlist và giới hạn metadata.
17. [Atlassian — Access tokens](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/) — repository vs Premium project/workspace tokens và token scopes.
18. [Atlassian — Require signed commits for a repository](https://support.atlassian.com/bitbucket-cloud/docs/require-signed-commits/) — Premium verified-signature enforcement.
19. [Atlassian — Require signed commits for a project](https://support.atlassian.com/bitbucket-cloud/docs/require-signed-commits-for-a-project/) — chính sách signed commits ở project.
20. [Atlassian — Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/) — native packages Standard/Premium, Private/Internal và permissions.
21. [Atlassian — Guard product and plan availability](https://support.atlassian.com/security-and-access-policies/docs/atlassian-guard-product-and-plan-availability/) — tách SSO/SCIM khỏi Bitbucket Premium.
22. [Atlassian — Manage Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/) — LFS file storage/cách dùng và giới hạn.
23. [Atlassian — Configure Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/) — triggers, `size`, `runs-on`, steps và deployment fields.

*Lưu ý tính cập nhật:* Những giá trị quota và plan features trong bài được kiểm tra qua nguồn Atlassian vào **tháng 12/2026**. Một số trang hỗ trợ vẫn chứa **giá cũ** và Atlassian đang chuyển mô hình organization billing, Premium Runners và Packages. Vì vậy **không dùng bài này thay báo giá hoặc cấu hình entitlement thật**. Đối chiếu bảng giá/Usage Meters ở đúng organization, hỏi billing admin và **thử negative PR/deployment cases trên sandbox** trước khi nâng, hạ hoặc áp dụng policies cho repository production. Bitbucket Data Center là sản phẩm self-managed với licensing/quyền/CI khác, không sử dụng bảng Free–Standard–Premium Cloud để quyết định Data Center.

