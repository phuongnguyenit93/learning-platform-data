# Bàn giao workspace và lập danh mục cấu hình cần phục hồi

Một workspace **Bitbucket Cloud** không chỉ gồm những repository Git. Khi một nhóm tiếp quản hệ thống, đổi đơn vị vận hành, chuyển workspace sang tổ chức Atlassian khác hoặc phải khôi phục sau sự cố, mã nguồn chỉ là **một phần** của những thứ cần bảo toàn. Những thành phần khác gồm: người quản trị, nhóm/quyền truy cập, cấu hình project, branch restrictions, merge checks, pull requests, Bitbucket Pipelines, deployment environments, runner, webhooks, OAuth integrations, access tokens, SSH keys, Packages và lịch sử hoạt động.

Nếu chỉ chạy `git clone` cho từng repository rồi tuyên bố “đã sao lưu Bitbucket”, nhóm có thể phục hồi commit nhưng **không có reviewer approvals, không biết cấu hình branch cũ, thiếu deployment variables hoặc không thể phát hành**. Ngược lại, nếu chỉ bàn giao một danh sách admin và screenshot settings mà không kiểm chứng khả năng truy cập source, tổ chức có thể mất quyền quản trị khi người phụ trách cũ rời công ty.

Bài học thuộc chương **Quản trị Cloud** của mô-đun **`COLLABORATION_BITBUCKET`**. Mục tiêu là tổ chức bàn giao workspace có kiểm soát, phân loại tài sản, lập **danh mục cấu hình phục hồi (recovery inventory)**, xác định thứ tự phục hồi và thực hành diễn tập an toàn. Nội dung gắn với workspace, repository Git, phân quyền, branch, PR, code review, merge checks, Pipelines, webhook, runner và các biện pháp bảo mật trong cộng tác, thay đổi mã và phát hành theo nhóm.

> **Phạm vi:** Áp dụng cho **Bitbucket Cloud**, không coi hướng dẫn này là phương án sao lưu database của Bitbucket Data Center. Những tính năng, URL, quotas, quyền API, trạng thái và cách tổ chức quản trị có thể thay đổi theo loại workspace và gói dịch vụ. Tất cả workspace, repository, host, email, RPO/RTO và tên secret trong ví dụ là **minh họa**. Bản bài học không thực hiện sao lưu, chuyển quyền hay gọi API thật; các thao tác có thể gây thay đổi chỉ được thực hiện sau phê duyệt và trên đúng môi trường.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **bàn giao vận hành**, **sao lưu dữ liệu**, **chuyển/migrate workspace** và **khôi phục sau sự cố**.
2. Xác định tài sản của Bitbucket Cloud theo **workspace → project → repository → CI/CD/integrations**.
3. Lập inventory có **owner, nơi cấu hình, phạm vi, mức quan trọng, phương pháp ghi nhận, cách tạo lại, nguồn secret và bằng chứng kiểm thử**.
4. Giải thích tại sao `git clone --mirror` bảo vệ lịch sử Git nhưng **không phải bản sao đầy đủ** PR/settings/Pipelines/Packages.
5. Đánh giá Git LFS, Downloads, wiki, attachments và artifact khác với Git objects.
6. Xác định đúng nơi cấp quyền đối với **org-provisioned workspace** và **legacy workspace đã link** với Atlassian organization.
7. Tài liệu hóa branch restrictions, merge checks, reviewer defaults, webhooks, Pipelines, runner và deployment permissions.
8. Bảo vệ secret: **chỉ ghi tên biến, mục đích và secret reference**, không chép giá trị token/private key vào bản bàn giao.
9. Lập RPO/RTO, thứ tự phục hồi, quy trình kiểm thử read-only và diễn tập phục hồi trên workspace thử nghiệm.
10. Nghiệm thu bàn giao với chủ sở hữu cũ/mới, kiểm chứng quyền và lập kế hoạch xử lý những cấu hình không có cách export tự động.

## 2. Bốn công việc khác nhau nhưng có liên hệ

| Công việc | Câu hỏi | Kết quả cần có | Không bảo đảm điều gì? |
| --- | --- | --- | --- |
| **Bàn giao workspace** | Ai sở hữu và biết vận hành hệ thống? | Owner, RACI, tài sản, quyền, runbook, lịch rà soát và chữ ký bàn giao. | Không tự tạo bản sao dữ liệu. |
| **Backup/snapshot** | Nếu dữ liệu mất, ta còn bản sao nào? | Git mirrors và dữ liệu/metadata được thu thập, kiểm chứng và bảo quản. | Không tự tái tạo mọi quyền, cấu hình cloud hay secret. |
| **Migration/transfer** | Di chuyển từ workspace A sang B thế nào? | Kế hoạch thay owner/URL, cấp lại quyền, cấu hình lại integrations và kiểm thử. | Không đồng nghĩa phục hồi sau hỏng hóc; chuyển repo có hành vi khác tạo lại. |
| **Disaster recovery (DR)** | Khi Bitbucket hoặc quyền vận hành mất, trở lại được không? | Phương án dựng lại ở nơi phù hợp, thứ tự khôi phục, RTO/RPO, evidence. | Không thể hứa khôi phục mọi đối tượng nếu chưa có bản ghi/sản phẩm hỗ trợ. |

**Nguyên tắc:** “Có backup” chỉ có ý nghĩa khi **đã thử restore** và chứng minh hệ thống được khôi phục đủ để đáp ứng nhu cầu phát triển, review, CI và phát hành an toàn.

### 2.1. Ví dụ nhầm lẫn

- “Đã `git clone --mirror` mọi repo, vậy đã giữ cả PR comments.” — **Sai**: PR là metadata ứng dụng; mirror Git không chứa toàn bộ PR discussions/approvals.
- “Đã chuyển quyền sở hữu repo, nên nhóm/quyền repo sẽ giữ nguyên.” — **Không nên giả định**: tài liệu transfer nói repository mất các access groups cũ và không tự nhận nhóm mặc định ở đích.
- “Đã link Bitbucket workspace với Atlassian organization, nên quyền thành viên đã migrate.” — **Sai** với legacy workspace: linking **không phải conversion**.
- “Pipelines YAML đã ở Git, vậy production deploy chạy lại được.” — **Chưa đủ**: cần variables, deployment environment, secrets, runner, IAM, permissions.
- “Atlassian có snapshot nên tổ chức không cần inventory.” — **Sai**: phạm vi hỗ trợ phục hồi Git core không thay thế việc giữ cấu hình, chính sách và tài sản bên ngoài.

## 3. Phạm vi bàn giao: không bỏ sót lớp nào

~~~mermaid
flowchart TD
    O["Atlassian organization / identity"]
    W["Bitbucket Cloud workspace"]
    P["Projects + repository inventory"]
    G["Git refs / LFS / Downloads / wiki"]
    M["PR history / review / merge policy"]
    C["Pipelines / deployments / runners"]
    X["Webhooks / OAuth / Jira / Packages"]
    S["Secrets + IAM / owner / external systems"]
    O --> W
    W --> P
    P --> G
    P --> M
    P --> C
    W --> X
    C --> S
    X --> S
~~~

Bàn giao phải mô tả cả **bên trong Bitbucket** và **phụ thuộc ở ngoài** như Git clone trên máy developer, DNS webhook, secrets manager, container registry, cloud IAM, server deploy và lịch chạy automation.

### 3.1. Những tài sản có thể mất theo các kiểu khác nhau

| Loại tài sản | Dữ liệu cấu thành | Nguy cơ khi mất | Phương pháp bảo vệ |
| --- | --- | --- | --- |
| **Git repository** | Commits, branches, tags, Git refs. | Mất source/version history. | Mirror clone định kỳ, verify refs, phục hồi thử. |
| **Git LFS** | Binary objects được Git pointer tham chiếu. | Mirror có pointer nhưng không có binary thật. | Lưu LFS objects theo quy trình riêng, verify checkout. |
| **PR/code review** | Titles, descriptions, comments, tasks, approvals, merge details. | Mất quyết định review và audit trail. | API/export metadata theo phạm vi khả dụng, retention/compliance. |
| **Workspace/project/repo settings** | Permissions, privacy, branching model, restrictions, reviewers. | Repo mới thiếu quality gates hoặc quyền sai. | Inventory + snapshot API/UI, IaC nếu hỗ trợ. |
| **Pipelines/deployments** | YAML, variables, environments, schedules, runners, caches. | Build/release không chạy hoặc chạy với quyền sai. | Giữ config, secret references, runbook và bản phục hồi thử. |
| **Integrations** | Webhooks, OAuth consumers, Jira link, external automation. | Tích hợp ngừng chạy hoặc gửi dữ liệu sai endpoint. | Registry endpoints, owners, credential references, kiểm tra lại sau restore. |
| **Packages/releases** | Container images, package versions, digests/checksums. | Không thể deploy artifact đã duyệt. | Inventory packages, khả năng xuất/replicate sang nơi được phê duyệt. |
| **Governance/billing/audit** | Org link, admin roles, plan, security controls, logs. | Mất quản trị, license hoặc bằng chứng tuân thủ. | Ownership, policy records, audit export theo hỗ trợ. |

**Không ép mọi nhóm tài sản vào một công cụ backup duy nhất.** Có dữ liệu nằm trong Git, có dữ liệu chỉ xem qua API/UI, có secrets không thể đọc lại, và có phụ thuộc ở hệ thống khác.

## 4. Xác định kiểu workspace trước khi bàn giao

Bitbucket Cloud hiện có hai cách quản lý workspace đáng chú ý:

1. **Workspace tạo trong Atlassian Administration:** app access, user invitation và assignment một số admin roles do **Atlassian Administration** quản lý; project/repository content permissions vẫn được quản lý trong Bitbucket.
2. **Legacy Bitbucket workspace đã liên kết (linked):** user groups, memberships, admin roles và các cấu hình cũ vẫn theo mô hình Bitbucket được duy trì sau link. **Link không phải chuyển đổi user-management model.**

Vì vậy inventory phải có:
- Atlassian organization **name/ID** và owner.
- Bitbucket workspace **slug/UUID**, loại workspace, trạng thái linked và thời điểm kiểm chứng.
- Những ai là **Organization admin**, **Workspace/app admin**, **User access admin**, **Project admin** và **Repository admin**.
- Nơi thực tế để **mời/gỡ người dùng** và nơi thực tế để **cấp quyền nội dung Git**.
- Admin dự phòng; phương án khôi phục nếu admin cũ mất tài khoản hoặc SSO gặp lỗi.

### 4.1. Không bàn giao qua một tài khoản cá nhân duy nhất

Hướng tránh:
- Một nhân viên giữ workspace admin, toàn bộ deploy keys và access tokens nhưng không có owner phụ.
- Private SSH key của họ lưu ở runner hoặc một máy laptop không có quy trình rotate.
- OAuth consumer do cá nhân tạo nhưng không còn người biết callback/secret.
- Pipeline production chỉ hoạt động vì credential ở home directory của họ.

Cách đúng:
1. Chỉ định **primary owner**, **backup owner** và **approver**.
2. Cấp quyền cho người tiếp nhận theo **vai trò tối thiểu**.
3. Kiểm thử người mới **đăng nhập độc lập** và thao tác quản trị đúng phạm vi.
4. Chuyển quyền sở hữu tài sản, token và secrets qua hệ thống có audit.
5. **Thu hồi quyền cũ khi đã kiểm chứng tiếp nhận**, không xóa trước khi xác nhận hệ thống còn vận hành.
6. Đóng biên bản với bằng chứng, không chỉ xác nhận miệng.

Nguồn: [What is a workspace?](https://support.atlassian.com/bitbucket-cloud/docs/what-is-a-workspace/); [Atlassian admin roles](https://support.atlassian.com/user-management/docs/what-are-the-different-types-of-admin-roles/).

## 5. Thiết kế danh mục cấu hình phục hồi (recovery inventory)

Một inventory tốt trả lời **bảy câu hỏi** cho mỗi tài sản:

1. **Đối tượng là gì?** — workspace/project/repository/CI token/webhook...
2. **Đang ở đâu?** — URL/UUID/slug và môi trường.
3. **Ai sở hữu?** — technical owner, business owner, admin, escalation.
4. **Quan trọng đến đâu?** — criticality, confidentiality, dependency, RPO/RTO.
5. **Được ghi nhận ở đâu?** — Git mirror, API snapshot, UI evidence, IaC, secret manager.
6. **Phục hồi thế nào?** — thao tác theo thứ tự, điều kiện, các phần phải nhập tay.
7. **Đã kiểm chứng chưa?** — timestamp, người kiểm thử, link bằng chứng, pass/fail.

### 5.1. Trường dữ liệu chuẩn hóa

| Trường | Ví dụ | Lưu ý |
| --- | --- | --- |
| `asset_id` | `bb-repo-payments-api` | ID ổn định trong inventory nội bộ. |
| `asset_type` | `repository`, `runner`, `webhook` | Phân loại chuẩn. |
| `workspace_uuid` / `repo_uuid` | UUID do Bitbucket cung cấp | Không chỉ dựa vào display name. |
| `path_or_url` | `acme-eng/payments-api` | Ghi URL hiện tại; migration có thể đổi. |
| `owner` / `backup_owner` | Platform / Payments lead | Có kênh liên hệ, người phê duyệt. |
| `confidentiality` | internal / restricted | Quyền đọc bản inventory. |
| `criticality` | P0 / P1 / P2 | Ưu tiên restore theo tác động. |
| `source_of_truth` | Git/IaC/Bitbucket UI/secret manager | Tránh hai bản trái ngược. |
| `capture_method` | Git mirror, REST GET, manual screenshot | Mô tả khả năng tự động hóa. |
| `backup_location` | Kho backup mã hóa được phê duyệt | Không lưu token ở đây. |
| `secret_ref` | `vault/prod/bb/webhook/payment` | **Không phải giá trị secret**. |
| `rebuild_steps` | ID runbook/đường dẫn tài liệu | Có owner và thứ tự. |
| `last_verified_at` | Ngày chạy restore drill | Không ghi “pass” nếu chưa làm. |
| `dependencies` | IAM, DNS, registry, cloud runner | Phụ thuộc ngoài Bitbucket. |

### 5.2. Ba mức yêu cầu chứng cứ

- **Khả năng quan sát:** biết setting đang là gì ở thời điểm snapshot.
- **Khả năng tái tạo:** có đủ hướng dẫn hoặc IaC để tạo lại tương đương.
- **Khả năng phục hồi:** đã chạy thử và xác nhận behavior chính xác bằng test.

Ví dụ screenshot branch restrictions chỉ đạt **quan sát**; JSON snapshot + runbook có thể hỗ trợ **tái tạo**; sau restore một PR thiếu approval bị từ chối mới có bằng chứng **phục hồi kiểm soát**.

## 6. Mẫu inventory YAML an toàn

Đoạn sau là **tệp mẫu của đội vận hành**, **không phải** schema export chính thức của Bitbucket và không chứa secret thật.

~~~yaml
schema_version: 1
workspace:
  slug: acme-eng
  uuid: "{WORKSPACE_UUID_FROM_BITBUCKET}"
  administration_model: legacy-linked
  atlassian_organization: "Acme"
  owner: platform-team
  backup_owner: security-team
  reviewed_at: "2026-12-15"

assets:
  - id: bb-repo-payments-api
    type: repository
    project_key: PAY
    repo_slug: payments-api
    repo_uuid: "{REPOSITORY_UUID_FROM_BITBUCKET}"
    visibility: private
    importance: P0
    source_of_truth: bitbucket-git
    capture:
      git: mirror-clone
      lfs: separate-verified-object-backup
      config: rest-plus-manual-record
    backup_reference: "approved-backup-index/payments-api"
    runbook: "DR-BB-REPO-01"
    owner: payments-team
    last_restore_test: null

  - id: bb-deploy-payments-production
    type: deployment-environment
    repository: payments-api
    importance: P0
    source_of_truth: bitbucket-and-cloud-iam
    variables:
      - key: DEPLOY_ROLE
        secured: false
      - key: DEPLOY_WEBHOOK_SECRET
        secured: true
        secret_ref: "secrets-manager/payments/prod/webhook"
    runbook: "DR-BB-DEPLOY-02"
    owner: platform-release-team
    last_restore_test: null

  - id: bb-webhook-payments-pr
    type: repository-webhook
    repository: payments-api
    events:
      - "pullrequest:created"
      - "pullrequest:updated"
    destination_alias: "internal-pr-observer"
    endpoint_reference: "integration-inventory/pr-observer"
    secret_ref: "secrets-manager/payments/bitbucket/webhook"
    runbook: "DR-BB-HOOK-03"
    owner: engineering-productivity
~~~

**Giải thích:**
- `null` ở `last_restore_test` nghĩa là **chưa có bằng chứng**, không tự đánh dấu PASS.
- `secret_ref` chỉ tham chiếu vị trí có thể được chủ thể có quyền truy cập ở secrets manager.
- `destination_alias` có thể phù hợp hơn công khai hostname nội bộ trong tài liệu rộng quyền đọc.
- Nếu inventory chứa thông tin private repository và cấu trúc mạng, hãy phân loại **restricted** và kiểm soát quyền đọc.

## 7. Ưu tiên khôi phục bằng RPO và RTO

**RPO — Recovery Point Objective:** Mức mất dữ liệu tối đa được tổ chức chấp nhận, tính theo thời gian.  
**RTO — Recovery Time Objective:** Khoảng thời gian tối đa mục tiêu để đưa dịch vụ trở lại mức hoạt động cần thiết.

Ví dụ **chỉ mang tính minh họa**, cần được chủ sở hữu chấp thuận:

| Tài sản | Ưu tiên | RPO mục tiêu | RTO mục tiêu | Tiêu chí khôi phục |
| --- | --- | --- | --- | --- |
| Repo `payments-api` và source release | P0 | 4 giờ | 8 giờ | Clone, checkout refs, test/build pass. |
| Branch restrictions/merge checks `main` | P0 | Theo mỗi lần thay đổi policy | Trước khi mở quyền merge | PR sai điều kiện bị chặn. |
| Production deployment/credentials | P0 | Cấu hình hiện hành | 12 giờ | Có thể phát hành **sau approval** bằng role đúng. |
| Webhook Jira PR | P1 | 24 giờ | 24 giờ | Event được nhận và xử lý không trùng. |
| PR discussion/audit evidence | P1 | Theo retention/compliance | Theo nghĩa vụ tuân thủ | Truy vấn được phạm vi metadata có bản sao. |
| Dev-only runner và cache | P2 | Có thể tái tạo | 48 giờ | Runner sạch, CI run đúng labels. |

**Không sao chép RPO/RTO này thành SLA thực tế của Atlassian.** Đây là mục tiêu nội bộ để chọn tần suất snapshot, ngân sách và quy trình. Để đáp ứng RPO 4 giờ, phương pháp sao lưu phải thực sự tạo snapshot đủ thường xuyên và có kết quả kiểm tra.

### 7.1. Phụ thuộc trước–sau khi restore

~~~mermaid
flowchart TD
    I["Identity / org app access"] --> W["Workspace + admin owners"]
    W --> P["Projects + repo permissions"]
    P --> G["Git refs / LFS"]
    P --> C["Branch restrictions / merge checks"]
    G --> B["Build / test / packages"]
    C --> B
    S["Secrets manager + IAM"] --> D["Deployments + runners"]
    B --> D
    H["Webhook / integrations"] --> V["End-to-end validation"]
    D --> V
~~~

**Không mở quyền merge/push rộng để “phục hồi cho nhanh”**. Các kiểm soát Git/CI/production cần được tái lập **trước** khi cho user tiếp tục thao tác nhánh bảo vệ hoặc release.

## 8. Git backup: mirror clone có gì và thiếu gì?

### 8.1. Sao lưu Git refs

Atlassian hướng dẫn `git clone --mirror` để tạo bản sao Git repository. Một mirror có lịch sử commit và các refs được quảng bá từ remote, không có working tree thông thường.

Ví dụ lệnh **mô tả**, chỉ thực hiện khi có quyền và kho backup được quản lý:

~~~bash
# Lệnh minh họa; thay workspace/repo và đích bằng giá trị thật.
git clone --mirror \
  git@bitbucket.org:acme-eng/payments-api.git \
  payments-api.git

# Kiểm tra dữ liệu Git ở bản sao.
git -C payments-api.git show-ref
git -C payments-api.git fsck --full
~~~

Khi cần cập nhật mirror đã có:

~~~bash
# Chỉ chạy trong repository bare mirror đúng owner/path.
git -C payments-api.git remote update --prune
git -C payments-api.git fsck --full
~~~

**Điều kiện bảo mật:**
- Backup credential chỉ nên có **Read** ở các repo cần sao lưu.
- Backup repository chứa source private, phải mã hóa, giới hạn quyền, retention và tách khỏi runner không tin cậy.
- Ghi commit SHA/ref count/checksum hoặc snapshot ID để đối chiếu.
- Chạy theo lịch và alert khi backup thất bại.
- **Đừng chạy `git push --mirror` lên repo có sẵn dữ liệu** khi chưa có change approval: mirror push có thể **thêm, cập nhật hoặc xóa refs** ở destination.

Nguồn: [Atlassian — Backup Bitbucket Cloud Git repositories](https://support.atlassian.com/bitbucket-cloud/kb/backup-git-repositories/).

### 8.2. Clone thường khác mirror

| Phương pháp | Lợi ích | Giới hạn |
| --- | --- | --- |
| `git clone` | Có working tree để phát triển, checkout. | Không nên coi là đầy đủ mọi ref/metadata backup. |
| `git clone --mirror` | Sao lưu Git refs/history phù hợp snapshot Git. | Không tự sao lưu PR state, workspace config, webhook, Pipelines variables, LFS binaries. |
| Repository transfer | Đổi owner/workspace trong Bitbucket Cloud theo UI. | Không phải bản backup; mất access groups và cần kiểm tra settings ở đích. |
| REST API snapshot | Ghi metadata/config mà API hỗ trợ. | Không thay Git backup hoặc secrets manager; nhiều đối tượng cần xử lý riêng. |

### 8.3. Git LFS cần backup và phục hồi riêng

Repository Git LFS chứa **pointer file** trong Git history, còn binary lớn ở LFS storage. `git clone --mirror` không chứng minh tất cả binary LFS đã nằm trong bản backup.

Quy trình:
1. Phát hiện repo dùng Git LFS bằng `.gitattributes` và thống kê của dự án.
2. Cài Git LFS phiên bản tương thích trên máy backup.
3. Tải tất cả LFS objects cần thiết qua lệnh Git LFS được hỗ trợ, **độc lập** với Git mirror.
4. Đảm bảo backup store có cả object binaries và metadata mapping.
5. Trong **bài restore thử**, checkout đúng commit và chạy `git lfs pull`/lệnh phù hợp để xác minh file thật, không chỉ pointer.
6. Kiểm tra file size/checksum và khả năng truy cập credential, quota LFS.

Ví dụ trên một bản clone test **có remote LFS hợp lệ**:

~~~bash
git lfs ls-files
git lfs fetch --all origin
git lfs fsck
~~~

Lệnh trên **có thể tốn dung lượng và mạng**, chỉ dùng khi backup host được phép truy cập tất cả đối tượng liên quan; phải xác minh tác dụng của phiên bản Git LFS và cấu hình bare/nonbare của repository trước khi automation. Không giả định lệnh hoàn tất nếu remote/quota giới hạn.

Nguồn: [Use Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/).

### 8.4. Những thứ không thuộc Git mirror

- Pull request titles, descriptions, comments, tasks và approvals.
- User/groups/permissions hoặc access tokens.
- Branch restrictions, merge checks, default reviewers.
- Pipelines run history, deployment environments, variables.
- Webhooks, OAuth consumers, Jira links và runner registrations.
- Repository Downloads, Packages registry, một số attachments.
- Wiki nằm ở repository Git riêng khi loại workspace hỗ trợ — cần backup riêng.
- Đối tượng được lưu trong sản phẩm Atlassian hoặc bên thứ ba như Jira issues, Confluence pages, cloud registry.

## 9. PR, code review và audit evidence

Khi phục hồi workspace, **Git commit có thể còn nhưng ngữ cảnh review không còn** nếu không có bản ghi bổ sung.

### 9.1. Những trường PR cần ghi nhận

| Trường | Ý nghĩa |
| --- | --- |
| PR ID, repository UUID | Liên kết tới đúng repo và PR. |
| Title/description/state | Mục đích và trạng thái OPEN/MERGED/DECLINED. |
| Source/destination branch, commit SHA | Phạm vi thay đổi. |
| Author, reviewers, approvals/tasks | Bằng chứng trách nhiệm review. |
| Comments, inline discussions | Quyết định và câu hỏi trong review. |
| Merge commit/strategy/merged by/time | Truy vết nội dung thực sự vào nhánh đích. |
| Build status/commit checks | Liên hệ CI, không tự chứng minh toàn bộ test. |
| Jira issue links | Ngữ cảnh sản phẩm và quy trình công việc. |

### 9.2. Những giới hạn cần nói rõ

- API có thể liệt kê PR và một số hoạt động/nhận xét theo permissions và pagination, nhưng **không đảm bảo khôi phục được nguyên vẹn ID, timestamp, approval history hoặc UI thread** trên một workspace khác.
- Nếu compliance yêu cầu giữ review evidence, phải chọn công cụ export/retention được phê duyệt và kiểm thử phạm vi dữ liệu lấy được.
- File attachments có thể có đường dẫn/permissions/retention riêng.
- Link Jira không đồng nghĩa issue Jira được sao lưu trong Bitbucket.
- Đừng tạo giả **review approvals** ở workspace mới để làm hồ sơ trông như cũ; ghi rõ điều gì là **historical export** và điều gì là **new review**.

### 9.3. Gợi ý export metadata

Bitbucket Cloud REST API có các endpoint **pull requests** và **pull request activities/comments**. Tùy permission có thể trích xuất danh sách qua GET để lưu có kiểm soát. Khi export:
- Lặp toàn bộ **pagination** cho đến khi hết `next`.
- Thu thập nhiều trạng thái PR, không chỉ OPEN mặc định.
- Lưu timestamp, workspace/repository UUID và snapshot time.
- Không giả định UI và API có đầy đủ metadata nhất quán cho mọi loại PR.
- Không copy dữ liệu cá nhân hoặc nội dung confidential sang kho backup rộng quyền.
- Dùng link tới nguồn gốc khi hệ thống vẫn còn, kết hợp bản snapshot phục vụ khôi phục.

Nguồn: [Atlassian — Bitbucket Cloud REST API: Pullrequests](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/).

## 10. Quyền truy cập: danh mục phải có cả người, nhóm và token

### 10.1. Những quyền cần đưa vào inventory

- Organization admin và Bitbucket app access admins theo loại workspace.
- Workspace admin / nhóm default, project-level permissions.
- Repository Read/Write/Admin và các quyền user được gán trực tiếp.
- Reviewer defaults, merge restriction exceptions.
- Access tokens ở mức workspace, project, repository.
- Personal Atlassian API tokens liên quan automation có owner rõ.
- SSH public keys, repository access keys, project access keys và deploy keys.
- OAuth consumers/grants, bot/service identities và app integrations.
- CI/CD credentials: deployment IAM roles, OIDC trust, runner registration.
- Các tài khoản người dùng không còn hoạt động hoặc contractors có expiry.

**Tài liệu hóa PUBLIC KEY fingerprint và owner được phép**, nhưng **không sao chép SSH private key** sang inventory. Access token phải được tái cấp, rotate hoặc tham chiếu bằng secret manager, chứ không xuất plaintext cho người tiếp nhận.

### 10.2. Rà soát quyền tối thiểu

| Vai trò | Nhu cầu | Quyền nên có |
| --- | --- | --- |
| Developer | Clone, push feature, PR | Repo/project Write; không admin mặc định |
| Reviewer | Xem và approve PR | Read/Write theo workflow |
| Repository maintainer | Branch/merge policy | Repo Admin trong phạm vi cần |
| Platform operator | Workspace/project CI | Workspace/app admin hoặc runner owner thích hợp |
| Security reviewer | Audit và policy review | Read-only evidence, quyền đổi policy theo phê duyệt |
| Release bot | Xuất bản package/deploy | Token/role chỉ trong environment cần |
| Backup service | Sao lưu Git và API metadata | Read-only repository/API scopes đủ phạm vi |
| Contractor | Một repo trong thời gian ngắn | Read/Write hẹp, có ngày hết hạn |

**Không cấp một token Workspace Admin chỉ để script backup GET repository list**. Các endpoint REST có OAuth/API token scopes riêng; đối chiếu tài liệu từng operation và test quyền tối thiểu.

## 11. Branch restrictions, merge checks và reviewer defaults

Bản Git mirror bảo toàn refs nhưng **không giữ chính sách Git ở Bitbucket UI**. Đây là phần rất dễ bị quên sau transfer hoặc tạo lại repo.

### 11.1. Cần chụp những gì?

- Default branch và **branching model** (production/development, prefixes).
- Project/repository branch restrictions theo **pattern/name**.
- Ai được push vào nhánh bảo vệ; ai bị chặn force-push/delete.
- Ai được merge PR, những trường hợp override/exception.
- Merge checks: approval count, tasks resolved, build statuses, default reviewer approvals, checks cưỡng chế theo plan.
- Allowed merge strategies, auto-merge/merge queue nếu có.
- Default reviewers ở mức project/repository theo tính năng.
- Signed-commit policy, public/private, forking policy và các access controls cần thiết.

### 11.2. Ví dụ bản ghi kiểm soát

| Cấu hình | Trạng thái mẫu | Cách kiểm tra sau restore |
| --- | --- | --- |
| Branch `main` | Cấm direct push ngoài release automation | Push thử từ user Write không ngoại lệ bị từ chối. |
| Force-push | Cấm trên `main` | Negative test không thực hiện phá thật trên repo production. |
| Merge approvals | Ít nhất 2 reviewers | PR test thiếu approval không thể merge nếu policy cưỡng chế. |
| Build checks | Phải có build pass | PR test build fail bị chặn. |
| Merge strategies | Chỉ chiến lược được duyệt | Merge dialog đúng tùy chọn. |
| Default reviewers | Nhóm Code Owners | Tạo PR test được gợi ý reviewer đúng. |

**Không hứa merge checks được cưỡng chế ở mọi gói:** phải đối chiếu Bitbucket plan và mức enforce. Một rule tồn tại trên UI chưa đủ; cần kiểm chứng behavior.

### 11.3. Đọc branch restrictions qua REST

Bitbucket Cloud REST có endpoint:

~~~text
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/branch-restrictions
~~~

API yêu cầu quyền admin scope của repository theo loại credential, **không nhất thiết chỉ repo Read**. Chụp JSON snapshot và đồng thời xem project-level settings vì có rule có thể áp dụng từ project.

Nguồn: [Bitbucket Cloud REST — Branch restrictions](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-branch-restrictions/), [Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/).

## 12. Pipelines, deployment environments và runner

### 12.1. YAML trong Git mới chỉ là bước đầu

`bitbucket-pipelines.yml` định nghĩa nhiều phần của CI, nhưng pipeline thực sự có thể còn phụ thuộc:

- Pipeline enabled/disabled và repository settings.
- Workspace/repository/deployment variables và mức `secured`.
- Deployment environments, permissions, branch rules và approval.
- Runner registrations, scope repo/workspace, labels, platform/OS và host.
- Cached dependencies và build artifacts (có retention).
- Pipelines schedules/custom triggers, shared pipelines nếu dùng.
- Cloud IAM roles, OIDC issuer/audience/subject conditions, bên ngoài Bitbucket.
- Registry credentials, signing keys, release artifacts và webhook endpoints.
- Build minutes/concurrency/runner capacity theo plan.

### 12.2. Danh mục CI/CD cần phục hồi

| Nhóm | Cấu hình cần ghi | Rủi ro nếu quên |
| --- | --- | --- |
| Pipelines | YAML commit SHA, default/branch/PR/custom workflows, enabled status | CI không chạy hoặc chạy sai branch. |
| Variables | Tên, scope workspace/repo/deployment, secured flag, secret reference | Build thiếu env, deployment mất credential. |
| Deployments | Tên/UUID environment, permissions, approvals và branch policy | Có thể deploy sai môi trường hoặc không thể deploy. |
| Runners | Runner UUID, type, labels, host owner, network zone, version | Job queue vô hạn hoặc dùng máy không tin cậy. |
| Schedules | Cron/timezone/branch, owner | Automation không chạy định kỳ. |
| Artifacts | Storage, retention, registry, build provenance, digest | Không thể lấy artifact đã duyệt. |
| Cloud IAM | Role ARN, OIDC trust policy, boundary, resource allowlist | Token mới không thể deploy hoặc có quyền quá rộng. |

### 12.3. Secured variables không thể được coi là dữ liệu backup thông thường

Theo Atlassian, **secured variables được mask**, và giá trị secured variables trong UI **không chỉnh trực tiếp mà phải thay mới hoặc xóa**. Đừng cố export plaintext values từ API/log/runner để đưa vào inventory.

Nên ghi:
- **Tên biến** và **scope** (workspace/repository/deployment).
- `secured=true/false`.
- Purpose, owner, expiry/rotation cycle, dependency.
- **Secret manager reference**, không ghi giá trị.
- Người/role được phép **tái cấp** secret trong recovery.
- Cách xác minh secret mới hoạt động bằng **read-only/health-check**, không in secret ra log.

**Lưu ý được Atlassian cảnh báo trong hướng dẫn Cloud-to-Cloud workspace migration:** **Deployment variables không được transfer** cùng repo theo quy trình được mô tả; phải lập danh sách và tái tạo chúng ở đích. Với secured secrets, cách an toàn là lấy lại từ approved secret manager hoặc rotate cấp mới, **không dựa vào việc đọc ngược trên UI**.

Nguồn: [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/); [Migrate a Bitbucket Cloud workspace to another workspace](https://support.atlassian.com/bitbucket-cloud/kb/how-to-migrate-a-bitbucket-cloud-workspace-to-another-workspace/).

### 12.4. Runner không tự “đi theo” repo khi migration

Một runner tự quản có:
- Host/VM/container với tài nguyên và network riêng.
- Token đăng ký, workspace/repository scope, label, runtime type.
- Quyền OS/Docker daemon và IAM/network reachability.
- Logs, cache, packages, service dependencies.

Khi chuyển workspace, **kiểm tra lại runner registration và labels**; có thể cần tạo runner mới ở phạm vi đúng, cấu hình lại secrets, firewall và IAM. Không copy token đăng ký cũ sang host khác hoặc cho PR chưa tin cậy dùng runner production để “khắc phục queue”.

## 13. Webhooks, OAuth, Jira và tích hợp bên ngoài

Những cấu hình này thường có cả **đầu Bitbucket** lẫn **đầu hệ thống đích**.

### 13.1. Danh mục webhook

Ghi:
- Scope: workspace hay repository.
- Event types (ví dụ `repo:push`, `pullrequest:created`, `pullrequest:updated`).
- Endpoint alias/URL, owner, TLS và chính sách xác thực webhook.
- Secret reference và ngày rotate.
- Active/disabled status, timeout/retry policy.
- Consumer app, queue, idempotency và endpoint health test.
- Hệ thống đích có allowlist nguồn, DNS/cert và rate-limit hay không.

Endpoint REST GET minh họa:

~~~text
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/hooks
~~~

Tùy credential cần **webhook read scope**. Response có thể chứa metadata nhạy cảm như endpoint URL hoặc trạng thái secret; phải redact và giới hạn quyền người xem snapshot.

### 13.2. OAuth consumers và app authorizations

- OAuth consumer thuộc workspace nào?
- App owner, callback URL, scopes, client ID.
- Client secret lưu tại secret manager nào?
- Có user grants/App authorizations nào là phần luồng chính?
- Nếu consumer bị xóa hoặc user revoke, app nào sẽ ngừng truy cập?
- Có môi trường dev/staging/prod dùng consumer riêng không?

Không chỉ khôi phục OAuth consumer bằng tên cũ và cho rằng **toàn bộ user grants, client IDs/secrets** quay lại. Nhiều credential/authorization có thể phải cấp mới và user phải chấp thuận lại.

### 13.3. Jira/Confluence và webhook downstream

- Jira Cloud/Data Center integration thuộc workspace/repo nào?
- Các issue keys, PR links và automation rules thuộc Jira site/project nào?
- Thao tác merge PR kích hoạt transition/workflow nào?
- API token và OAuth app được ai quản lý?
- Hệ thống ở phía Jira có audit/backup riêng không?

**Không nhầm** Jira issue dữ liệu nằm trong Jira với dữ liệu Git nằm trong Bitbucket. Phục hồi Bitbucket repo không tự khôi phục Jira workflow, automation rules hoặc webhook consumer state.

Nguồn: [Bitbucket REST — Webhooks](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-webhooks/); [Bitbucket REST — Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/).

## 14. Packages, releases, Downloads, wiki và các đối tượng khác

### 14.1. Packages/release inventory

Ghi theo từng package:
- Registry ecosystem: container, npm, Maven, NuGet, PyPI.
- Workspace namespace, package name và repository liên kết.
- Private/Internal visibility và roles đọc/publish.
- Các versions/tags đang được production/staging tham chiếu.
- Digest/checksum, pipeline ID, Git commit SHA.
- Policy immutable container tags, retention và owner.
- Phương án **replicate/export/tải lại artifact** vào kho được phê duyệt khi client/registry hỗ trợ.
- Quyền/repository identity cần để tái publish khi disaster recovery.

**Không giả định repository Git chứa mọi image binary hoặc package version.** Cần kiểm chứng phương án duy trì release artifact độc lập với Git và tránh rebuild không kiểm soát khi cần khôi phục production.

### 14.2. Repository Downloads và wiki

- **Downloads:** Liệt kê những file có liên quan phát hành, checksum, retention và nguồn tải; không nằm trong Git mirror thông thường.
- **Wiki:** Khi workspace/repo hỗ trợ built-in wiki, kiểm tra nó có Git repository riêng và backup theo luồng đó. Với **workspace mới tạo trong Atlassian Administration**, Atlassian nêu built-in issues/wikis không được hỗ trợ tương tự loại legacy; không giả định mọi repo đều có wiki.
- **Attachments:** Tệp trong PR comments hoặc issue/wiki có thể cần cơ chế lưu riêng; không suy ra từ refs Git.
- **Snippets/forks:** Xác định snippets và forks có giá trị nghiệp vụ; danh sách/ownership có thể ngoài một repo thông thường.
- **Audit/Pipelines artifacts:** Retention giới hạn theo sản phẩm/gói; không coi chúng là nơi lưu dài hạn đáp ứng compliance.

Nguồn: [Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/); [What is a workspace?](https://support.atlassian.com/bitbucket-cloud/docs/what-is-a-workspace/).

## 15. API inventory: thu thập có quyền tối thiểu

Bitbucket Cloud REST API 2.0 cung cấp nhiều **GET endpoints** có thể dùng lập danh mục. Tuy nhiên **không có nghĩa có một endpoint export toàn bộ workspace thành một file rồi import lại hoàn chỉnh**.

### 15.1. Các nhóm endpoint hữu ích

| Đối tượng | GET endpoint điển hình | Cần chú ý |
| --- | --- | --- |
| Workspace metadata | `/2.0/workspaces/{workspace}` | UUID, slug, visibility, metadata. |
| Projects | `/2.0/workspaces/{workspace}/projects` | Lặp trang, ghi project key/UUID và settings. |
| Repositories | `/2.0/repositories/{workspace}` | Chụp repo UUID, slug, project, privacy. |
| Branch restrictions | `/2.0/repositories/{workspace}/{repo}/branch-restrictions` | Cần admin scope theo credential; ghi rules/patterns. |
| Pull requests | `/2.0/repositories/{workspace}/{repo}/pullrequests` | Chọn states, lấy comments/activities riêng. |
| Webhooks | `/2.0/repositories/{workspace}/{repo}/hooks` | Được phép đọc metadata hook, che host/secret nếu cần. |
| Repository Pipelines variables | `/2.0/repositories/{workspace}/{repo}/pipelines_config/variables` | Ghi key/secured flag, **không dùng làm secret backup**. |
| Pipelines/deployments | API groups Pipelines và Deployments | Ghi environment, runs, schedules, runner dependencies. |

**Scopes khác nhau từng endpoint.** Ví dụ REST branch restrictions có OAuth scope `repository:admin` hoặc API token `admin:repository:bitbucket`; webhook list dùng scope khác. Không tạo một admin token toàn quyền dùng cho mọi tác vụ nếu có thể tách export jobs.

### 15.2. Ví dụ đọc snapshot không làm thay đổi Bitbucket

~~~bash
# MẪU CHO MÔI TRƯỜNG TEST; không chạy nguyên văn với placeholder.
# BB_READ_TOKEN lấy từ credential store có quyền đọc phù hợp.
# Shell tracing phải tắt, không in token vào log.
curl --fail --show-error --silent \
  --request GET \
  --url "https://api.bitbucket.org/2.0/workspaces/acme-eng" \
  --header "Authorization: Bearer $BB_READ_TOKEN" \
  --header "Accept: application/json"

curl --fail --show-error --silent \
  --request GET \
  --url "https://api.bitbucket.org/2.0/workspaces/acme-eng/projects" \
  --header "Authorization: Bearer $BB_READ_TOKEN" \
  --header "Accept: application/json"
~~~

Đây chỉ là **hai request minh họa**; không phải script backup production. Header chứa token có thể xuất hiện trong process list ở một số môi trường CLI, nên automation thật cần credential handling an toàn và logs redact.

### 15.3. Đừng bỏ qua pagination

Nhiều endpoint trả về:

~~~json
{
  "pagelen": 20,
  "values": [
    {"type": "repository", "slug": "payments-api"},
    {"type": "repository", "slug": "billing-web"}
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/acme-eng?page=2"
}
~~~

Ví dụ chỉ mô tả cấu trúc, không phải phản hồi đầy đủ.

Quy tắc:
1. Lấy trang đầu, lưu metadata, số lượng và timestamp.
2. Theo chính xác `next` response **trong host API đã cho phép**; không tự đoán số trang.
3. Lặp đến khi không còn `next`, xét quota/rate-limit.
4. Kiểm tra lỗi 401/403/429/5xx, retry bounded backoff khi thích hợp.
5. Phân biệt `404` do không có tài nguyên với 404 do quyền ẩn resource.
6. So danh sách với UI/quyền owner và báo thiếu trong inventory.

**Không để API response hoặc webhook metadata chứa secret vào stdout/CI artifacts công khai**. Snapshot JSON phải có classification và ACL.

## 16. Hai cách tạo lại: backup restore và workspace migration

### 16.1. Khi workspace vẫn tồn tại, mất Git refs/repository

- Xác định incident, phạm vi dữ liệu bị mất và ai có quyền khôi phục.
- Kiểm tra trạng thái theo chính sách Atlassian Support trước khi thao tác.
- Lấy mirror snapshot cuối đã được kiểm chứng, đối chiếu refs và RPO.
- Chọn repository thử để kiểm tra integrity.
- Chỉ khi có approval mới push refs vào **đích được chỉ định**, tránh overwrite source có nội dung.
- Nếu dùng LFS, khôi phục objects và verify checkout.
- Đối chiếu branch protections, PR/CI settings và data owner; giữ evidence.

**Tài liệu Atlassian cập nhật 09/11/2026** nói họ có snapshot repositories **theo giờ** và Support có thể khôi phục **core repository content trong cửa sổ 7 ngày kể từ mất dữ liệu** theo backup policy được công bố. Đây **không phải cam kết tự khôi phục toàn bộ workspace settings, PR metadata hoặc mọi secret**; hãy liên hệ Support theo tình huống và không coi đây là hệ thống backup nội bộ duy nhất.

Nguồn: [Backup Bitbucket Cloud Git repositories](https://support.atlassian.com/bitbucket-cloud/kb/backup-git-repositories/).

### 16.2. Khi chuyển workspace A sang workspace B

Theo tài liệu migration Cloud-to-Cloud:
1. Lập inventory, xác định organization và loại user-management cũ/mới.
2. Tạo **workspace đích**, nhận diện workspace ID và owner.
3. **Tạo lại projects** ở workspace đích.
4. Thực hiện repository transfer theo quyền; người/owner đích cần **accept transfer**.
5. Gán repository vào project đích.
6. Cấp lại users/groups/repository permissions cần thiết.
7. Tạo lại các project settings như access keys, branch restrictions, branching model, merge strategies, default reviewers.
8. Cấu hình workspace settings, privacy, forking, SSH keys, access controls, runners và variables.
9. **Tạo lại deployment variables**, không giả định chúng chuyển theo.
10. Cập nhật Git remotes, CI URL, webhook callback, Jira links và bên ngoài nếu workspace ID đổi.
11. Kiểm tra Git refs, PR references, Pipelines và release bằng một bài test nghiệm thu.
12. Không xóa workspace cũ cho đến khi hoàn thành xác minh và rollback plan.

Tài liệu về repository ownership transfer lưu ý **repository mất access groups cũ và không tự inherit default groups ở owner đích**. Đây là rủi ro bảo mật và vận hành lớn nhất nếu mặc định “transfer xong là giữ nguyên ACL”.

**Transfer khác với mirror restore:** Bitbucket có cơ chế chuyển repo nội bộ cùng các dữ liệu được hỗ trợ; `git clone --mirror` sang một repo mới **không đưa toàn bộ PR lịch sử vào UI**. Đừng mô tả hai phương pháp tương đương.

Nguồn: [Migrate a Bitbucket Cloud workspace to another workspace](https://support.atlassian.com/bitbucket-cloud/kb/how-to-migrate-a-bitbucket-cloud-workspace-to-another-workspace/); [Transfer repository ownership](https://support.atlassian.com/bitbucket-cloud/docs/transfer-repository-ownership/).

### 16.3. Khi workspace bị mất quyền quản trị

Đừng khởi đầu bằng việc tạo workspace mới. Trước tiên:
- Xác định user-management model.
- Liên hệ Organization admin/User access admin hoặc legacy Workspace admin.
- Kiểm tra managed account, SSO, app access và workspace role.
- Xác định có admin dự phòng hay không.
- Kiểm tra Bitbucket Premium IP allowlist/2SV access controls.
- Theo runbook khôi phục tài khoản và hỗ trợ Atlassian nếu cần.
- Không tắt SSO, 2SV hay branch protections toàn workspace chỉ để xử lý một tài khoản.

## 17. Thứ tự phục hồi có kiểm soát

Có thể dùng quy trình **P0 → P1 → P2**:

~~~mermaid
flowchart TD
    A["Khoanh vùng sự cố, approval, RPO/RTO"]
    B["Khôi phục danh tính/owner và workspace"]
    C["Projects + content permissions"]
    D["Git refs + LFS + settings"]
    E["Branch restrictions + merge checks"]
    F["Pipelines + secrets refs + runners"]
    G["Webhooks / Jira / Packages"]
    H["End-to-end tests + signoff"]
    A --> B --> C --> D --> E --> F --> G --> H
~~~

### 17.1. Bước 0: kích hoạt phương án và đóng băng thay đổi

- Incident commander xác nhận phạm vi và ưu tiên.
- Tạm dừng scheduled writes/deployments khi có nguy cơ ghi vào đích sai.
- Chụp hiện trạng và log liên quan trước khi thay đổi.
- Ghi backup snapshot version, người điều phối và tài nguyên có thể bị ảnh hưởng.
- Lựa chọn **restore in place** hay **restore to isolated test/new workspace**.

### 17.2. Bước 1: identity, owners, workspace/project

- Xác minh Organization admin và workspace/admin dự phòng.
- Kiểm tra workspace ID, org-link model, app user management.
- Khôi phục project structure/permissions tối thiểu.
- Xác định repo privacy và những user/service sẽ tiếp tục truy cập.

### 17.3. Bước 2: Git data và chính sách mã nguồn

- Đối chiếu Git refs, commit SHAs và LFS objects.
- Đảm bảo default branch/branching model được đặt đúng.
- Tạo lại branch restrictions, merge checks và reviewer defaults trước khi mở merge.
- Kiểm tra một PR test không hợp lệ **bị chặn** nếu chính sách yêu cầu.

### 17.4. Bước 3: CI/CD, secrets và integrations

- Đọc đúng `bitbucket-pipelines.yml` theo commit.
- Tạo lại deployment environments/variables từ **approved secret store**; rotate credential khi cần.
- Đăng ký runner đúng trust zone, OS, labels và network.
- Bật pipeline đúng phạm vi, không kích hoạt production deployment ngoài kế hoạch.
- Tạo webhooks/OAuth/Jira integrations với owner và token mới theo nhu cầu.
- Kiểm tra Packages/release images có đủ digest.

### 17.5. Bước 4: nghiệm thu

- Test clone/PR/CI/release health với tài khoản được phép.
- Test negative permissions, không chỉ đường “happy path”.
- Đối chiếu inventory cũ/mới, lưu chênh lệch và exceptions.
- Có signoff từ code owner, platform owner, security và release owner.
- Mở lại quyền merge/deploy theo phê duyệt; theo dõi vài chu kỳ PR/release tiếp theo.

## 18. RACI và hồ sơ bàn giao

RACI chỉ xác định trách nhiệm; các thao tác vẫn cần **role thực tế** trong Atlassian/Bitbucket.

| Hoạt động | Chủ sở hữu cũ | Platform/Workspace admin mới | Security/IAM | Repo/Release owner |
| --- | --- | --- | --- | --- |
| Kiểm kê repos/projects và owner | R | **A/R** | C | C |
| Giao quyền org/app/workspace admin | C | R | **A/R** | I |
| Git mirror và backup validation | C | **A/R** | C | R |
| Chính sách branch/merge/review | C | R | C | **A/R** |
| Tái cấp secrets và tokens | I | R | **A/R** | C |
| Re-register runner/CI pipelines | C | **A/R** | C | R |
| Webhook/OAuth/Jira integration | R | **A/R** | C | C |
| Release artifacts/Packages | C | R | C | **A/R** |
| DR test và nghiệm thu cuối | R | **A/R** | C | **R** |

### 18.1. Biên bản bàn giao nên ghi

- Phạm vi workspaces/projects/repos chính xác.
- Thời điểm snapshot và điểm phục hồi có thể tin cậy.
- Người bàn giao, người tiếp nhận, backup owner và kênh escalation.
- Những việc **hoàn thành**, **chưa có dữ liệu**, **không thể export** và **chưa được thử restore**.
- Danh sách credential cần **re-issue/rotate**, không đính kèm plaintext.
- Kết quả positive/negative test và link evidence.
- Rủi ro còn lại, deadline, owner chịu trách nhiệm.
- Quy tắc thu hồi quyền người bàn giao và ngày review sau chuyển giao.

**Không ghi “đã backup 100%”** khi còn bất cứ nhóm dữ liệu có trạng thái unknown hoặc restore chưa thử.

## 19. Kiểm thử khả năng phục hồi: an toàn và có đo lường

### 19.1. Diễn tập không phá production

Thực hành ưu tiên:
- Workspace/repository **test riêng** do tổ chức phê duyệt.
- Dữ liệu Git và secrets **giả lập**; không copy credential production.
- Mirror backup + khôi phục vào repo test mới, không ghi đè repo nguồn.
- Tạo cấu hình branch restrictions và merge checks tương đương mẫu.
- Dùng runner không có network/credential production.
- Tạo webhook receiver test và kiểm tra event vào đúng endpoint.
- Test permission bằng danh tính test, không dùng quyền admin để “giả lập” người dùng thông thường.

### 19.2. Ma trận kiểm thử phục hồi

| Ca | Nội dung kiểm tra | Kỳ vọng |
| --- | --- | --- |
| **T1** | Restore Git mirror vào repo test | Branches/tags/commit SHAs khớp snapshot. |
| **T2** | Checkout commit có LFS pointer | File binary thực được tải/kiểm chứng, không chỉ pointer. |
| **T3** | Repo test mới thiếu branch rules | Phát hiện và không mở merge cho đến khi tạo lại. |
| **T4** | User Repo Read clone | Thành công theo quyền. |
| **T5** | User không có Repo Read clone private repo | Bị từ chối. |
| **T6** | Repo Write push `main` khi restricted | Bị chặn theo policy. |
| **T7** | PR thiếu approval/CI | Không merge được **nếu enforcement được cấu hình/plan hỗ trợ**. |
| **T8** | Repo transfer sang workspace test | Access groups không bị giả định còn; kiểm tra và cấp lại đúng. |
| **T9** | Deployment variable chưa tái cấp | CI fail-safe, không deploy thành công giả. |
| **T10** | Tái cấp variable qua secret manager | CI health test pass, không in secret. |
| **T11** | Runner label sai hoặc runner offline | Phát hiện job queue và sửa scope/labels, không mượn runner prod sai vùng. |
| **T12** | Webhook PR event | Receiver test nhận event đúng, idempotency phù hợp. |
| **T13** | OAuth consumer chưa cấp lại grant | Integration fail rõ ràng, có hướng reauthorize. |
| **T14** | Release image reference | Digest/phiên bản đúng có sẵn ở registry được duyệt. |
| **T15** | Workspace admin cũ bị gỡ quyền | Admin dự phòng còn kiểm soát hệ thống. |
| **T16** | Đọc snapshot metadata phân trang | Không thiếu project/repo/PR do pagination. |
| **T17** | Restore audit/review metadata | Biết chính xác phần export được; không nhận giả UI-history hoàn chỉnh. |
| **T18** | Diễn tập trong thời gian mục tiêu | RTO/RPO thực tế được đo, gap có owner. |

### 19.3. Bằng chứng nên giữ

- Snapshot IDs, thời điểm và checksum.
- Danh sách Git refs trước/sau, số lượng LFS objects được kiểm chứng.
- Diff settings cấu hình trước/sau.
- Pipeline run ID, CI status, webhook delivery ID đã khử thông tin nhạy cảm.
- Danh sách test và kết quả có chữ ký owner.
- Ghi ngoại lệ: thiếu dữ liệu, quyền chưa đủ, API không hỗ trợ, restore thủ công.
- Ngày diễn tập tiếp theo.

**Không kiểm thử bằng cách xóa repo thật, xóa workspace thật hoặc chạy `git push --mirror` vào production.**

## 20. Tình huống thực hành: tiếp quản workspace Payments

### 20.1. Bối cảnh

Công ty Acme có:
- Atlassian organization `Acme`.
- Bitbucket workspace legacy-linked `acme-eng`.
- Project `PAY` với hai repos `payments-api` và `payments-shared`.
- Nhánh bảo vệ `main`, bắt buộc PR review và CI.
- Pipelines có Linux Docker runner nội bộ cho integration test và production deployment qua OIDC.
- Webhook PR tới Jira và integration analytics.
- Container package `payments-api` dùng khi phát hành.
- Người quản trị ban đầu sắp chuyển bộ phận.

Nhóm Platform mới có **hai tuần chuyển giao** nhưng chỉ được điều chỉnh production sau change approval.

### 20.2. Nhiệm vụ học viên

1. Nhận diện workspace là legacy-linked, xác minh quản trị thành viên còn ở đâu.
2. Lập danh sách organization admin, workspace admin, project/repo admin và backup owner.
3. Lập asset inventory cho hai repo: UUID, project key, private/public, Git refs, LFS nếu có.
4. Xác định phương án Git mirror định kỳ, kiểm tra `fsck`, bảo quản encrypted backups.
5. Liệt kê những metadata PR cần export và giới hạn không thể phục hồi nguyên trạng.
6. Chụp branch restrictions, merge checks và reviewer defaults.
7. Mô tả quyền users/groups, service identities, token/SSH keys cần re-issue khi bàn giao.
8. Liệt kê Pipeline steps, deployment environments, runner labels/hosts, schedules.
9. Với secured variables: ghi **name, scope, secret_ref**, không ghi value.
10. Lập record webhook với event types, endpoint alias, auth secret reference.
11. Lập record OAuth consumers/Jira connections và owner.
12. Kiểm tra container image phiên bản đang chạy theo digest và khả năng pull lại.
13. Tạo bản DR test trong workspace/repo test, không động production.
14. Restore Git refs/LFS rồi thiết lập repo permissions/branch checks theo snapshot.
15. Chạy test PR review, CI test, webhook và credential health-check.
16. Lập RACI, đặt RPO/RTO mục tiêu và ghi gap còn lại.
17. Khi người quản trị cũ rời vai trò, thu hồi admin/token đúng thời điểm sau signoff.
18. Nộp biên bản với kết quả từng test, owner và kế hoạch review tiếp theo.

### 20.3. Tiêu chí chấm

| Tiêu chí | Mức đạt |
| --- | --- |
| **Phạm vi** | Có đủ workspace/project/repo/CI/integrations/external dependencies. |
| **Danh mục** | Có owner, UUID/URL, nguồn, backup method, restore steps và evidence. |
| **Git backup** | Có mirror và kiểm tra refs; biết giới hạn PR/settings/LFS. |
| **Bảo mật** | Không có token/private keys trong inventory/log/backup trái quyền. |
| **Đúng chính sách** | Branch restrictions/merge checks được tái tạo và negative-test. |
| **CI/CD** | Deployment variables, runners và OIDC IAM roles được ghi rõ cách khôi phục. |
| **Migration awareness** | Hiểu transfer mất access groups và deployment variables không tự chuyển. |
| **RPO/RTO** | Có mục tiêu, đo kết quả và gap owner. |
| **Vận hành** | Có backup admin, offboarding và runbook khôi phục. |
| **Nghiệm thu** | Có signoff, test evidence và ngoại lệ minh bạch. |

## 21. Chẩn đoán lỗi thường gặp

| Vấn đề | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Mirror clone thành công nhưng không thấy PR comments | PR không nằm trong Git history | Export PR metadata riêng, lưu trong kho có retention. |
| Restore Git rồi binary LFS thiếu | Chỉ backup Git pointers | Backup/restore LFS objects, verify checkout. |
| Repo chuyển owner nhưng nhóm không truy cập được | Transfer mất access groups, không inherit defaults | Cấp lại repo/project groups đúng owner và test. |
| `bitbucket-pipelines.yml` còn mà deploy không chạy | Thiếu deployment variable, runner, secret/IAM | Dựng môi trường, vars, runner, IAM theo inventory. |
| Secret trong UI không copy được | Secured variable không phải plaintext export | Re-issue/rotate từ secret manager, không cố đọc log. |
| Pipeline queue quá lâu | Runner offline/sai label/scope | Kiểm tra runner inventory, registration, capacity. |
| Webhook vẫn trỏ workspace/repo cũ | URL/consumer phụ thuộc workspace ID cũ | Cập nhật endpoint/config ở cả hai đầu, test delivery. |
| OAuth app ngừng hoạt động sau chuyển | Client/grant/token không còn hợp lệ | Re-register/re-authorize theo owner, tránh reuse secret cũ. |
| Jira issue không xuất hiện sau Git restore | Jira nằm ngoài dữ liệu Git | Phục hồi phía Jira theo kế hoạch riêng, kiểm tra kết nối. |
| Branch rule có trên snapshot nhưng PR vẫn merge thiếu check | Sai scope/enforcement/plan hoặc rule chưa apply | Test negative case, đối chiếu Premium requirements. |
| Repo clone trả 403 sau chuyển workspace | Project/repo permission, account access, token sai | Kiểm tra từng tầng ACL và credential. |
| Người nhận có workspace admin nhưng không mời được user | Workspace org-provisioned; app access ở Atlassian Admin | Chuyển yêu cầu đến org/user access admin. |
| Có Git mirror nhưng không thể phục hồi nguyên PR UI | Backup không bao gồm server-side PR history | Nêu rõ giới hạn, không nhận đã có full clone. |
| Packages bị mất phiên bản release cũ | Git source khác registry artifact | Tạo chính sách retain/replicate image/package và verify digest. |
| Backup script chỉ lấy 100 repo đầu | Không xử lý `next` pagination | Theo tất cả trang và đối chiếu số lượng inventory. |
| Audit thiếu sự kiện quan trọng | Log retention/feature/plan khác hoặc export trễ | Kiểm tra nguồn log và retention, thiết kế archive theo policy. |
| Thay admin rồi khóa mất quyền workspace | Không có backup owner hoặc luồng IAM sai | Dùng runbook emergency access, không tắt security controls diện rộng. |

## 22. Checklist bàn giao workspace

**Phạm vi và người chịu trách nhiệm**
- [ ] Workspace ID/UUID, org link status, user-management model được xác minh.
- [ ] Có primary/backup owner, escalation và RACI.
- [ ] Danh sách project/repositories đầy đủ, đã xử lý pagination.
- [ ] Những hệ thống bên ngoài (Jira, cloud IAM, registry, webhook receiver) có owner.
- [ ] Có các mục chưa biết hoặc chưa export được với owner/đầu việc rõ ràng.

**Git và metadata**
- [ ] Có backup Git mirror có lịch biểu và kiểm chứng refs.
- [ ] Những repo dùng LFS có backup/restore binary riêng.
- [ ] Downloads, wiki, snippets và Packages quan trọng được kiểm kê.
- [ ] PR review/audit history có phương án export/retention và nêu rõ giới hạn.
- [ ] Backup store mã hóa, có ACL, retention, chống sửa/xóa và kiểm tra integrity.

**Quyền và policies**
- [ ] Organization/workspace/project/repo admins và backup admins được ghi nhận.
- [ ] Users/groups và Read/Write/Admin được snapshot phù hợp mô hình workspace.
- [ ] Branch restrictions, merge checks, default reviewers, merge strategies được ghi.
- [ ] Đã test quyền repo và merge controls sau restore.
- [ ] Token/keys có owner và secret reference; không đính kèm plaintext.

**Pipelines, integrations và releases**
- [ ] Pipelines YAML, enabled status, schedules và runners được ghi.
- [ ] Variables có scope/key/secured flag và nguồn re-provision.
- [ ] Deployment environment/permissions/OIDC trust được kiểm kê.
- [ ] Webhook events/endpoints/secret refs và OAuth/Jira integrations có owner.
- [ ] Container/package versions và digests được ghi cùng commit/pipeline.
- [ ] CI test và deployment health-check chỉ dùng môi trường được phê duyệt.

**Khôi phục và nghiệm thu**
- [ ] RPO/RTO được chủ sở hữu ký duyệt, không suy từ SLA nhà cung cấp.
- [ ] Có restore runbook theo thứ tự, read-only test trước mutation.
- [ ] Đã diễn tập trên workspace/repository test và ghi kết quả PASS/FAIL.
- [ ] Có negative tests cho quyền và branch merge checks.
- [ ] Các giới hạn không thể export/restore được mô tả trung thực.
- [ ] Có signoff, cutover/rollback plan và ngày review định kỳ.
- [ ] Admin/credential cũ được thu hồi sau khi xác minh tiếp nhận thành công.

## 23. Tài liệu Atlassian tham khảo

1. [Bitbucket Cloud — Backup Git repositories](https://support.atlassian.com/bitbucket-cloud/kb/backup-git-repositories/) — mirror clone, bản snapshot do Atlassian vận hành và phạm vi support restore core repository content; bản cập nhật 09/11/2026.
2. [Migrate a Bitbucket Cloud workspace to another workspace](https://support.atlassian.com/bitbucket-cloud/kb/how-to-migrate-a-bitbucket-cloud-workspace-to-another-workspace/) — tạo projects, transfer repos, nhóm/quyền, deployment variables, workspace settings và URLs.
3. [Transfer repository ownership](https://support.atlassian.com/bitbucket-cloud/docs/transfer-repository-ownership/) — cần chấp thuận ở đích, thay repo URL, quyền access groups không tự bảo toàn.
4. [Bitbucket Cloud REST API — Workspaces](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-workspaces/) — workspace metadata và project list.
5. [Bitbucket Cloud REST API — Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/) — danh sách repos, settings và webhooks.
6. [Bitbucket Cloud REST API — Branch restrictions](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-branch-restrictions/) — liệt kê/thiết lập branch protections và scopes.
7. [Bitbucket Cloud REST API — Pullrequests](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/) — PR records và activity APIs.
8. [Bitbucket Cloud REST API — Pipelines](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pipelines/) — pipelines config, variables, runs và APIs.
9. [Bitbucket Cloud REST API — Webhooks](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-webhooks/) — webhook events và integration inventory.
10. [Bitbucket Cloud — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/) — secured variables, scopes và giới hạn quản lý secret.
11. [Bitbucket Cloud — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/) — branch/merge controls, default reviewers và settings.
12. [Bitbucket Cloud — Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/) — objects ngoài Git và quy trình lưu trữ.
13. [Bitbucket Cloud — What is a workspace?](https://support.atlassian.com/bitbucket-cloud/docs/what-is-a-workspace/) — org-provisioned so với legacy-linked, quản trị người dùng.
14. [Bitbucket Cloud — Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/) — registry packages, versions và quyền truy cập.
15. [Bitbucket Cloud audit log events](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-audit-log-events/) — các events và phạm vi audit.
16. [Atlassian Organization admin roles](https://support.atlassian.com/user-management/docs/what-are-the-different-types-of-admin-roles/) — org/app/user access roles trong quy trình bàn giao.
17. [Bitbucket Cloud — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — mức cưỡng chế quality gates và khác biệt theo plan.

## 24. Ghi nhớ

**Bàn giao workspace phải bàn giao cả khả năng vận hành và khả năng phục hồi, không chỉ Git URL hoặc tài khoản admin.** Hãy lập inventory theo workspace → project → repository → PR/CI/CD/integrations, chỉ rõ owner, mức quan trọng, nguồn cấu hình, secret references, backup method, runbook và lần thử phục hồi cuối. `git clone --mirror` là công cụ sao lưu **Git history/refs**, không tự sao lưu **LFS binaries, PR review, branch rules, secured variables, webhooks, Packages hay runner registrations**. Khi chuyển workspace, phải kiểm tra **access groups**, tạo lại project/workspace settings và **deployment variables**; không mặc định mọi thứ tự đi theo repo. Cuối cùng, quản trị quyền đúng mô hình Atlassian organization/Bitbucket workspace, giữ secrets ngoài bản bàn giao, thử restore trong môi trường cách ly và nghiệm thu bằng **positive/negative tests** cùng RPO/RTO đã đo. Một bản bàn giao tốt cho phép nhóm mới biết **ai chịu trách nhiệm, có thể làm gì, phục hồi thế nào và bằng chứng nào cho thấy hệ thống thực sự an toàn sau sự cố**.
