# Thu thập sự kiện kiểm toán theo tính năng của tổ chức và gói trong Bitbucket Cloud

> **Chương:** Quản trị Cloud  
> **Module:** `COLLABORATION_BITBUCKET` — tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật để quản lý thay đổi mã và phát hành theo nhóm.  
> **Phạm vi:** Nhật ký kiểm toán (audit logs) của **Bitbucket Cloud workspace** và **Atlassian organization** khi liên kết Bitbucket; quyền truy cập, gói Bitbucket/Atlassian Guard, phạm vi events, tìm kiếm, export CSV, Events REST API, audit-log webhooks, lưu giữ, SIEM và điều tra. Nội dung phản ánh tài liệu chính thức được đối chiếu tại **15/12/2026**. Tên tổ chức, sự kiện và thông tin trong ví dụ là giả định. Không thực hiện thay đổi quyền production chỉ để tạo dữ liệu học tập.

Một nhóm DevOps quản lý workspace `commerce-team` và các repository `payment-api`, `storefront-web`, `shared-utils`. Trong một buổi trực, hệ thống tự động phát hiện một repository access key mới, một branch restriction bị sửa, sau đó webhook của repo chuyển sang địa chỉ chưa được phê duyệt. Câu hỏi của nhóm là: **Ai đã thay đổi? Thay đổi ở workspace/repository nào? Thời điểm và IP nào được ghi? Nhật ký còn giữ được bao lâu? Có thể xuất sang hệ thống SIEM hay không?**

Bitbucket Cloud và Atlassian Administration cung cấp **nhiều lớp bằng chứng**, nhưng không có một “nút Audit” duy nhất ghi lại mọi hoạt động Git, PR, Pipelines và tài khoản. Đặc biệt, **phạm vi event và khả năng lưu giữ/xuất phụ thuộc nguồn log, việc liên kết workspace với organization, quyền của người xem và subscription**.

**Nguyên tắc:** Trước khi thu thập, xác định **log source → entitlement → event coverage → retention → export path → correlation**. Khi một sự kiện không xuất hiện, không được tự kết luận sự kiện chưa từng xảy ra.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **Bitbucket workspace General Audit Log**, **Atlassian organization Audit log** và **lịch sử Git/PR/Pipelines/deployment**.
2. Giải thích vì sao một workspace cần được liên kết đúng organization để sự kiện của Bitbucket xuất hiện trong organization audit view.
3. Kiểm tra quyền **workspace admin**, **organization admin/unit admin** và gói **Atlassian Guard Standard/Premium** hoặc Enterprise liên quan.
4. Lập **ma trận khả dụng theo gói và loại dữ liệu**, không nhầm Bitbucket Premium với Guard Premium.
5. Sử dụng **Workspace settings → Security → Audit Log** để rà các thay đổi quyền, repository, project, access key hoặc webhook thuộc phạm vi hỗ trợ.
6. Sử dụng **admin.atlassian.com → Insights → Audit log** để lọc thời gian, actor, action, app và IP theo dữ liệu thực tế được cấp.
7. Hiểu event types có thể được rollout từng phần; không coi danh sách sự kiện theo kế hoạch là lời hứa mọi tenant đều có.
8. Phân biệt **mặc định xem 7 ngày**, **workspace log khoảng 30 ngày**, **Guard audit retention tới 365 ngày** và **giới hạn export CSV tới 10.000 sự kiện/180 ngày** theo các tài liệu riêng.
9. Chỉ ra điểm chưa thống nhất trong tài liệu về khả năng lưu organization logs **không có Guard** và cách kiểm chứng trong tenant.
10. Xuất CSV, chia khoảng thời gian để tránh giới hạn số dòng, lưu evidence với integrity và giới hạn quyền.
11. Đọc mô hình API tổ chức `GET /admin/v1/orgs/{orgId}/events-stream`, sử dụng cursor/time windows và token có quyền thích hợp.
12. Phân biệt Organizations Events API với **Audit Log Workspace Events API** phiên bản mới có phạm vi sản phẩm không đồng nhất.
13. Thiết kế audit-log webhook sang SIEM theo entitlement, kiểm soát retries, duplicate events và out-of-order delivery.
14. Tương quan audit events với Git commits, pull requests, Pipelines, Deployments và external Jenkins/Bamboo khi cần.
15. Tạo runbook xử lý thay đổi quyền, key, branch restriction, webhook hoặc API token đáng ngờ.
16. Áp dụng data minimization, retention, phân quyền truy cập và tiêu chí coverage cho một hệ thống thu thập kiểm toán tập trung.

**Điều kiện:** Người học có thể chỉ quan sát nếu được cấp quyền xem log. Workspace admin/organization admin cần thao tác theo chính sách. Các lệnh API chỉ là ví dụ **đọc**, phải dùng organization ID và credential được phê duyệt; không đưa API key/token vào tài liệu, repository hoặc log.

## 2. Kiểm toán là gì trong hệ sinh thái Bitbucket Cloud?

**Audit event** là bản ghi do hệ thống tạo khi một hành động thuộc danh mục được hỗ trợ xảy ra. Thông thường nó cho biết:

- **When:** thời gian sự kiện, thường có timestamp.
- **Who:** actor là account, app hoặc Atlassian system.
- **What:** hành động cụ thể, ví dụ thay đổi quyền.
- **Where:** đối tượng/phạm vi như workspace, project, repository hoặc organization.
- **Context:** địa chỉ IP, ứng dụng, nguồn liên quan, các trường bổ sung nếu được hệ thống ghi.
- **Identifier:** event ID hoặc định danh dùng khi export/correlation nếu có.

Không phải sự kiện nào cũng có đầy đủ sáu thành phần. Ví dụ automated system event có actor dạng system và có thể thiếu IP người dùng; không tự tạo một IP giả để “cho đủ schema”.

### 2.1. Audit log khác activity feed

| Dữ liệu | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Workspace audit log** | Ai đổi cấu hình/quyền workspace/repository? | User bị xóa khỏi workspace |
| **Organization audit log** | Ai đổi cài đặt tổ chức hoặc app được ghi nhận? | Chính sách xác thực thay đổi |
| **Git commit history** | File/source đã thay đổi thế nào? | Commit `abc123` sửa `bitbucket-pipelines.yml` |
| **PR activity** | Ai review/approve/merge và khi nào? | PR #42 được merge |
| **Pipelines logs** | CI step nào chạy, trạng thái và kết quả? | Build #271 thất bại |
| **Deployment history** | Artifact/commit được triển khai tới environment nào? | Staging run #271 |
| **External IdP logs** | Đăng nhập/SSO/MFA xảy ra thế nào? | IdP xác thực account |
| **Cloud provider/IAM logs** | Ai dùng credential thật để sửa hạ tầng? | Role deploy service |
| **SIEM** | Các sự kiện liên nguồn có liên quan không? | IP lạ + permission change + key addition |

Không cố ép dữ liệu Git hoặc Jenkins thành “Bitbucket Audit Log” chỉ vì SIEM đặt chúng trong cùng một index.

### 2.2. Vì sao cần nhiều nguồn?

Workspace Audit Log không ghi đầy đủ **mọi commit/diff hoặc từng lần Git clone**. Một commit làm lộ secret cần xác định từ Git history/PR scan; việc người dùng tạo một SSH/access key có thể nằm trong audit event được hỗ trợ; secret được dùng để gọi API có thể cần kiểm tra nguồn IdP, CI hoặc dịch vụ đích.

**Audit completeness** phải được đánh giá theo từng câu hỏi nghiệp vụ, không bằng việc “đã bật audit”.

## 3. Hai lớp audit chính của Bitbucket Cloud

Atlassian mô tả hai loại log Bitbucket Cloud:

1. **General audit log** tại Bitbucket **Workspace settings → Security → Audit Log**.
2. **Organization/enterprise-level audit log** trong Atlassian Administration, dùng để theo dõi sự kiện Bitbucket theo khả năng gói và khi workspace được liên kết tổ chức.

```text
Bitbucket Cloud workspace: commerce-team
          │
          ├── General Audit Log
          │     - Workspace admin
          │     - Changes to workspace/project/repo settings
          │     - No Guard required for this log
          │     - Default history ≈ last 30 days
          │
          └── Linked to Atlassian organization: commerce-org
                        │
                        ▼
                 Atlassian Administration
                 Insights → Audit log
                        │
                        ├── Organization/admin activities
                        ├── App admin/user activities (per entitlement)
                        ├── Filters, ALQL, CSV export
                        ├── Organizations Events API (when authorized)
                        └── Audit-log webhook (eligible Premium/Enterprise)
```

**Cảnh báo thiết kế:** Không coi việc có **Bitbucket Cloud Premium** đồng nghĩa có **Atlassian Guard Premium**, cũng không coi workspace audit log có cùng thời hạn lưu với organization audit log.

### 3.1. Nguồn thứ nhất — workspace log

Theo KB Bitbucket Cloud, workspace audit log:

- Chỉ dành cho **workspace admins**.
- Không yêu cầu **Atlassian Access/Guard** chỉ để truy cập General Audit Log.
- Theo dõi một tập sự kiện liên quan workspace, project, repository và một số account/security changes.
- Mặc định giữ sự kiện **khoảng 30 ngày gần nhất**.
- **Không** là lịch sử đầy đủ các commit hoặc thay đổi file.

### 3.2. Nguồn thứ hai — organization log

Organization audit log:

- Dành cho **organization/unit/site admins** theo mô hình quản lý và quyền hiện hành.
- Ghi các activities được hỗ trợ trên organization và Atlassian apps.
- Độ sâu event và thời gian lưu phụ thuộc gói, liên kết workspace và trạng thái rollout.
- Có giao diện lọc/search, khả năng export CSV và API.
- Một số tính năng đẩy trực tiếp events sang SIEM cần **Guard Premium** hoặc gói Enterprise tương ứng.

### 3.3. Cùng một hành động có thể xuất hiện ở hai nguồn?

Có thể có, nếu action được cả hai lớp hỗ trợ và organization đã liên kết workspace. Không tự giả định hai record có cùng event ID, field, thời gian ingest hay thông tin chi tiết. Khi tổng hợp, giữ **source** và **source event ID** riêng, sau đó tương quan bằng actor/time/object.

## 4. Bitbucket workspace log: xem ở đâu?

Với một workspace bạn có quyền quản trị:

1. Đăng nhập **bitbucket.org** vào đúng Atlassian account.
2. Chọn workspace cần điều tra, ví dụ `commerce-team`.
3. Mở **Workspace settings**.
4. Trong nhóm **Security**, chọn **Audit Log**.
5. Chọn hoặc lọc những sự kiện có sẵn trong giao diện.
6. Đặt phạm vi ngày giờ theo dữ liệu còn giữ, kiểm tra account/actor và target.
7. Mở chi tiết một record nếu UI hỗ trợ.
8. Ghi time, action, actor và resource để đối chiếu với nguồn khác.
9. Không chia sẻ ảnh chụp màn hình có email/IP/private repository với người không có quyền.
10. Nếu cần lưu vượt retention, chuyển sang quy trình export/collection được hỗ trợ; **không mặc định có Workspace Audit REST endpoint công khai**.

**Lưu ý:** UI có thể thay đổi hoặc không hiển thị menu vì role/entitlement. Kiểm tra bạn thực sự là workspace admin và đã chọn đúng workspace trước khi kết luận tính năng thiếu.

### 4.1. Ví dụ đọc sự kiện

Giả sử log hiển thị:

```text
Time:       2026-12-14T09:15:00Z    (minh họa)
Action:     Branch restrictions updated
Actor:      release-admin@example.test
Workspace:  commerce-team
Repository: payment-api
```

Đây là **record giả định** minh họa cách phân tích, không phải một trích xuất từ Bitbucket thật. Điều cần tiếp tục kiểm tra:

- Quy tắc cũ và mới nếu metadata còn có.
- Ai có quyền admin lúc thay đổi?
- Có change request hợp lệ không?
- Sau thời điểm đó có push/merge trái chính sách không?
- Có sự kiện thêm access key hoặc webhook gần thời điểm này không?

## 5. Các nhóm sự kiện Bitbucket mà Atlassian công bố

KB **Bitbucket Cloud audit log events** có danh mục sự kiện đang được triển khai từng phần. Dưới đây là nhóm **có thể được ghi nhận**, không bảo đảm mọi sự kiện đã xuất hiện ở tất cả tenant.

| Nhóm | Ví dụ hoạt động được Atlassian liệt kê | Ý nghĩa quản trị |
| --- | --- | --- |
| Workspace lifecycle | Workspace created/deleted, ID/name/privacy changed | Tác động phạm vi tổ chức, URLs |
| Workspace membership | User invited/accepted/added/removed | Đối chiếu onboarding/offboarding |
| Group permissions | User added/removed from group; group access changed | Rà leo thang đặc quyền |
| Workspace security | 2SV requirement, IP allowlist changes | Phát hiện suy yếu guardrail |
| Repository transfer | Repository moved into/out of workspace | Thay đổi sở hữu dữ liệu |
| Project | Created/deleted/updated, privacy/key/name changed | Quản trị cấp project |
| Project access | Project access keys và member permissions | Kiểm tra key/role mới |
| Repository | Created/deleted/updated, name/privacy changed | Quản lý tài nguyên |
| Repository access | Repository user permission, access key | Phát hiện người/key ngoài dự kiến |
| Branch policy | Branch restrictions added/removed/updated | Bảo vệ nhánh phát hành |
| Branch rights | Branch write/merge access changed | Kiểm tra đường bypass PR |
| PR defaults | Default reviewers/merge strategy thay đổi | Đánh giá tác động review |
| Integrations | Webhook added/removed, repository link | Phát hiện destination không được duyệt |
| Account (một phần) | SSH key/security key, 2SV, profile changes | Điều tra danh tính/tài khoản |

**Quan trọng:** Atlassian ghi rõ event list đang **incremental rollout**. Một event có trong KB **không phải chứng cứ** rằng tenant đã ghi event đó vào thời điểm cụ thể.

### 5.1. Không nhầm event catalog với thực tế ghi log

Kiểm chứng cần ba bằng chứng:

1. Sự kiện nằm trong danh mục tài liệu chính thức?
2. Tenant/gói/rollout có hỗ trợ không?
3. Một thay đổi **sandbox có chủ đích, được phép** có thực sự xuất hiện trong log không?

Nếu bước 3 thất bại, cần xác định lag, filter/role, coverage hoặc support case. Không bịa record để đánh dấu một control “PASS”.

### 5.2. Event có thể không ghi đầy đủ before/after

Một record “branch restriction updated” chưa chắc chứa mọi thuộc tính cũ và mới. Muốn biết diff thực tế có thể cần snapshot cấu hình, change ticket, Git policy-as-code hoặc REST API đọc trạng thái hiện tại.

Audit event là chứng cứ về **một hành động được ghi**, không đảm bảo tự có đủ dữ liệu để phục dựng mọi trạng thái trước đó.

## 6. Những điều không được kỳ vọng từ workspace audit log

**Không có bảo đảm** workspace audit log liệt kê:

- Từng `git clone`, `git fetch`, file được đọc.
- Toàn bộ nội dung commit, diff hay force-push chi tiết.
- Mọi code review comment hoặc PR build-status update.
- Từng Pipelines step log và container process.
- Toàn bộ request/response webhook.
- Từng lệnh trên self-hosted runner.
- Lịch sử sử dụng token ở cloud provider.
- Mọi thay đổi do external Jenkins/Bamboo thực hiện.
- Toàn bộ API calls của bên thứ ba.

Để trả lời những câu hỏi đó, dùng **bằng chứng chuyên biệt**:

| Cần điều tra | Nguồn bổ sung |
| --- | --- |
| File mã nào bị sửa? | Git commits, `git diff`, repository history |
| PR được approve/merge lúc nào? | PR activity/REST API |
| Branch restrictions hiện tại? | Repository settings/REST API |
| Jenkins/Bamboo chạy script nào? | External CI logs |
| Pipeline có sử dụng secret không? | Pipelines logs, config, IAM/network audit |
| Ai deploy prod? | Deployments history + cloud IAM log |
| Có unauthorized login? | Atlassian account/IdP security logs |
| Cloud token có được dùng? | Credential/service audit ngoài Bitbucket |

**Không có event** không đồng nghĩa **không có hành động**. Đây là ranh giới bắt buộc khi viết báo cáo compliance.

## 7. Organization và workspace: phải liên kết đúng

Atlassian đã chuyển Bitbucket workspace vào mô hình quản trị thống nhất hơn. Theo hướng dẫn chính thức, workspaces cần được **liên kết với Atlassian organization**, với mốc chính sách liên kết **15/03/2026** cho các workspaces chưa liên kết.

### 7.1. Vì sao liên kết quan trọng cho audit?

- Organization admin có thể thấy workspace trong Atlassian apps.
- Workspace activities được hỗ trợ có thể xuất hiện trong organization Audit log.
- Quản trị tập trung user/app/billing trở nên nhất quán hơn.
- Dữ liệu audit ở cấp organization không phải phép tổng hợp tất cả lịch sử workspace trước khi liên kết.

**Không hứa backfill events**: KB Bitbucket về Atlassian Guard ghi rằng organization log bắt đầu được điền **từ khi liên kết workspace với organization có Guard**. Nâng gói hoặc liên kết muộn không tạo ra các events trước đó.

### 7.2. Điều kiện quyền khi liên kết

Atlassian yêu cầu người thực hiện đồng thời là:

- **Bitbucket workspace admin** của workspace cần liên kết.
- **Atlassian organization admin** của organization đích.

Đây không phải thao tác dành cho tất cả repository maintainers.

### 7.3. Quy trình kiểm tra/liên kết

1. Vào **admin.atlassian.com** và chọn organization đúng.
2. Chọn **Apps → Atlassian apps**.
3. Kiểm tra workspace Bitbucket đã xuất hiện chưa.
4. Nếu chưa, organization/workspace admin có quyền dùng **More actions → Link Bitbucket** theo UI hiện hành.
5. Chọn workspace cần liên kết và làm theo hướng dẫn.
6. Xác nhận workspace xuất hiện trong danh sách apps.
7. Kiểm tra organization audit event phù hợp trong khoảng thời gian mới.
8. Kiểm tra gói Guard/Enterprise và phạm vi events trước khi tuyên bố organization log đã đầy đủ.
9. Ghi ngày liên kết, organization ID, workspace slug/UUID và owner vào inventory.
10. Không tạo/xóa workspace thật để “tạo sự kiện” trong bài lab.

### 7.4. Liên kết không tự thay đổi mọi quyền

Atlassian nói việc liên kết **không tự sửa** users/groups/permissions cũ của Bitbucket, billing ngay lập tức, CI integrations, service accounts hoặc API tokens. Do vậy không nhầm “linked” với “MFA đã bật cho mọi user” hoặc “đã thu hồi quyền repo”.

## 8. Gói sản phẩm ảnh hưởng gì?

Có ba nhóm entitlement phải kiểm tra riêng:

1. **Bitbucket Cloud plan**: Free/Standard/Premium và tính năng quản trị Bitbucket.
2. **Atlassian Guard subscription**: Standard hoặc Premium và security insights/audit organization.
3. **Các Atlassian app/Cloud Enterprise plans**: có thể bổ sung logging features cho các app được bao phủ.

**Không được suy ra một gói từ gói khác.**

### 8.1. Ma trận khả năng thực hành

| Tính năng | Điều kiện theo tài liệu hiện hành | Điểm cần xác minh |
| --- | --- | --- |
| Bitbucket General Audit Log | Workspace admin, **không cần Guard** riêng | UI, event types, retention ~30 ngày |
| Bitbucket events trong organization Audit | Workspace linked; khả năng Guard/plan phù hợp | Workspace hiện trong app list, events có thực |
| Organization Audit app/admin/user logs | Quyền org/unit và subscription theo app | Feature coverage by Guard Standard/Premium/Enterprise |
| Bitbucket app admin/user logs trong org | Bảng hỗ trợ liệt kê **Guard Standard hoặc Premium** | Event rollout và org link |
| Search/filter/ALQL | Organization audit view được cấp | Query syntax, role, data có sẵn |
| Organization CSV export | Role và audit events hiện có | UI export, 10.000 events/180 ngày |
| Organizations Events REST API | Organization admin/API key hoặc OAuth scope thích hợp | Endpoint, rate limit, plan availability |
| Organization audit-log webhook | **Guard Premium** hoặc Enterprise đủ điều kiện (Jira/Confluence/JSM) | Quyền org admin, Settings → Webhook |
| Audit event exclusions | **Guard Premium** hoặc eligible Enterprise | Ai có quyền đổi coverage |
| Git commit/PR history | Bitbucket repo permissions và APIs riêng | Không đồng nghĩa audit events |

### 8.2. Một chỗ tài liệu Atlassian chưa đồng nhất

Tại 15/12/2026, hai bài Atlassian Support mô tả khác nhau:

- **View audit log activities:** không có Guard/Enterprise thì organization-level logs **không lưu/không hiển thị**.
- **What activities does the audit log include?:** phần availability nêu **180 ngày** khi không có Guard.

Hai phát biểu này **không đủ nhất quán** để hứa với một organization không có Guard rằng có 180 ngày dữ liệu. Cách xử lý đúng là:

1. Xác định subscription và org model cụ thể.
2. Đăng nhập admin.atlassian.com với quyền phù hợp.
3. Kiểm tra thực tế có Audit log tab và events nào.
4. Xem coverage/retention thực tế được Atlassian hiển thị.
5. Nếu yêu cầu compliance, xác nhận với Atlassian Support hoặc contract trước khi ký cam kết.
6. Không dùng workspace General Audit Log 30 ngày để suy ra organization logs 180/365 ngày.

### 8.3. Guard Standard khác Guard Premium

Bảng app coverage của Atlassian hiện liệt kê **Bitbucket app admin log và app user log** cho **Guard Standard và Guard Premium**, nhưng **audit-log webhook** dùng chuyển realtime qua HTTP yêu cầu **Guard Premium hoặc một số Cloud Enterprise plans**.

Một tổ chức có thể **xem được log nhưng chưa được phép cấu hình stream webhook**. Đây là khác biệt cốt lõi khi chọn phương án SIEM integration.

## 9. Retention: ba con số dễ nhầm

| Phạm vi | Con số tài liệu | Nghĩa thực tế |
| --- | --- | --- |
| Bitbucket workspace General Audit | **~30 ngày mặc định** | Không trông chờ tự xem lại nhiều tháng |
| Organization audit với Guard Standard/Premium | **tối đa 365 ngày**, áp dụng từ **01/10/2026** | Organization search/view phù hợp dữ liệu được ghi |
| Organization Audit view ban đầu | **7 ngày mặc định** | Chỉ là date filter ban đầu, không phải retention |
| Organization CSV export | **tối đa 10.000 activities từ 180 ngày gần nhất** | Giới hạn kênh export, khác giới hạn xem |
| Bitbucket KB về Guard (cũ hơn) | **180 ngày** | Thông tin 2025, cần đối chiếu mốc 365 ngày mới |
| Không Guard | **Chưa nhất quán giữa tài liệu** | Phải kiểm tra entitlement và tenant |

**Cần phân biệt:** Hệ thống có thể **lưu 365 ngày** nhưng UI **CSV export chỉ lấy 180 ngày** theo bài Export audit log. Cần chọn API/collection khác phù hợp nếu yêu cầu bảo quản dài hơn; kiểm tra eligibility và API trước khi thiết kế.

### 9.1. Không có dữ liệu hồi tố

Nếu một workspace chỉ liên kết organization vào ngày 10/12/2026, organization audit có thể không có dữ liệu Bitbucket ngày 01/10/2026, dù Guard giữ tới 365 ngày. **Retention window không tạo lại events chưa từng được thu thập.**

### 9.2. Mốc “7 ngày” là filter

Khi mới vào Audit log, UI thường hiển thị 7 ngày gần nhất. Muốn điều tra 60 ngày trước, phải **đổi date range**. Đừng báo “không có event” vì chỉ nhìn mặc định 7 ngày.

### 9.3. Thời gian có thể chưa đồng bộ ngay

Atlassian nói event mới có thể mất **vài phút** mới xuất hiện trong organization audit view. Nếu vừa đổi một setting rồi không thấy record lập tức, kiểm tra ingest delay và filter trước.

## 10. Ai được xem và xuất dữ liệu kiểm toán?

| Vai trò | Quyền quan sát thường có | Lưu ý |
| --- | --- | --- |
| Bitbucket workspace admin | Workspace General Audit Log | Không mặc định là organization admin |
| Repository admin | Quản trị repository và dữ liệu theo quyền | Không tự có quyền workspace audit |
| Organization admin | Organization audit theo entitlement | Có thể cấu hình export/API/webhook |
| Unit admin | Logs trong đơn vị được giao | Không nhất thiết thấy tổ chức khác |
| Site admin (mô hình quản trị cũ) | Site audit theo khả năng cũ | UI và phạm vi khác organization |
| Security analyst | Theo phân quyền được cấp/qua SIEM | Không nên dùng admin login chia sẻ |
| Ordinary developer | Git/PR/Pipelines theo repo permission | Không tự được xem org admin audit |

**Phân quyền log là quyền nhạy cảm** vì events có thể tiết lộ tên người dùng, email, IP, repository names, project settings và cấu trúc nội bộ.

### 10.1. Tách người chỉnh setting khỏi người kiểm toán

Một mô hình governance tốt:

- Workspace admins quản lý quyền Bitbucket.
- Organization admins quản lý security policies/Guard.
- Security/audit team có quyền xem evidence qua kênh được kiểm soát.
- SIEM ingestion identity chỉ có quyền **read** events cần thiết.
- Người quản trị export không dùng chung credential với CI release.

Không yêu cầu share mật khẩu org admin hoặc API key qua chat để “xem nhanh”.

## 11. Xem organization audit log

Với organization admin có quyền:

1. Truy cập **admin.atlassian.com**.
2. Chọn organization đúng nếu tài khoản quản lý nhiều organizations.
3. Mở **Insights → Audit log**.
4. Kiểm tra organization/unit/site đang được lọc.
5. Chọn **Activity → All events** hoặc category liên quan.
6. Dùng search theo actor email/name, action hoặc object có trong UI.
7. Đặt **date range** chính xác; mặc định chỉ 7 ngày gần nhất.
8. Chọn **Apply**.
9. Mở một record để xem panel chi tiết.
10. Ghi lại source, event identifier, timestamp, actor, action, object, IP nếu được cung cấp.
11. Đối chiếu với workspace log và Git/PR/Pipelines khi cần.
12. Nếu thiếu log, kiểm tra gói/organization link/rollout/retention, không giả định ngay là sự kiện không xảy ra.

### 11.1. Trường thông tin trong organization audit

Theo trang Atlassian **View audit log activities**, các cột có thể gồm:

- Activity type.
- Date/time.
- Actor.
- App.
- Location.
- IP address.

Actor có thể là người dùng **hoặc Atlassian system**, và một số trường không được ghi cho mọi event.

### 11.2. Bảo vệ managed accounts để có coverage

Atlassian lưu ý những events gắn với **managed accounts**, ví dụ một số API-token activities, có thể phụ thuộc domain được claim và account được tổ chức quản lý. Để tăng coverage:

- Xem tổ chức đã verify/claim domain theo quy trình chưa.
- Phân biệt managed vs unmanaged/external accounts.
- Kiểm tra SSO/IdP event source riêng.
- Không hứa organization log có đầy đủ hoạt động token của mọi external account.
- Ghi coverage gap vào báo cáo audit thay vì suy ra hành vi chưa xảy ra.

## 12. Lọc sự kiện: ưu tiên câu hỏi điều tra

Ví dụ nhóm trực muốn biết **ai làm mất kiểm soát repository chính**:

1. Chọn date range quanh thời điểm phát hiện.
2. Tìm event action về **branch restrictions**.
3. Xem repository `payment-api`.
4. Tương quan event thay đổi group/repo permissions.
5. Xem events về access key hoặc SSH key.
6. Xem events về webhook creation/removal.
7. Kiểm tra commit/PR/merge activity trên `main`.
8. Nếu có deployment, đối chiếu run/digest với Deployments và cloud logs.
9. Xác minh actor/role, IP, change ticket.
10. Ghi rõ event nào có bằng chứng, event nào không có coverage.

### 12.1. Bộ lọc mẫu

| Câu hỏi | Các filter nên dùng | Dữ liệu phụ |
| --- | --- | --- |
| Ai thêm user mới? | User added to workspace, nhóm, time | Directory/group membership |
| Ai đổi branch restriction? | Branch restrictions updated, repo | Repository settings snapshot |
| Ai thêm repository key? | Repository Access key added | Danh sách keys hiện hành |
| Ai xóa repo? | Repository deleted | Change request, backup |
| Ai đổi webhook? | Webhook added/removed | Webhook URL hiện tại, delivery logs |
| Ai bật/tắt 2SV requirement? | Workspace 2SV requirement events | Authentication policy/IdP |
| Ai chuyển repo giữa workspaces? | Repository transferred | Owner mapping, access review |
| Vì sao deploy production lạ? | Permission events + CI/deploy timestamps | Pipelines, cloud provider audit |

Không coi event “Webhook added” tự tiết lộ toàn bộ nội dung webhook secret. Tránh đưa secrets vào dữ liệu audit.

## 13. Tìm kiếm nâng cao bằng ALQL

**Audit Log Query Language (ALQL)** được Atlassian hỗ trợ trong organization audit view để lọc có cấu trúc, tương tự cảm giác dùng JQL nhưng **không phải SQL**.

### 13.1. Khi nào dùng?

- Một basic search trả quá nhiều results.
- Muốn phân biệt actor và object.
- Muốn kết hợp thời gian, app/action và điều kiện khác.
- Muốn lưu truy vấn phục vụ audit định kỳ.

### 13.2. Quy trình

1. Mở Organization Audit log.
2. Chọn chế độ **ALQL** bên cạnh search bar nếu được hiển thị.
3. Xem tài liệu **ALQL fields, operators, keywords** cho các field dùng được.
4. **Đặt điều kiện `created`** theo cú pháp ngày giờ hợp lệ; tài liệu nêu đây là field bắt buộc.
5. Kết hợp actor/action/app theo schema thực tế.
6. Kiểm tra preview/query errors trước khi áp dụng.
7. Ghi lại truy vấn và time zone trong hồ sơ kiểm toán.

**Ví dụ mô tả mục tiêu, không phải ALQL copy-paste:**

```text
created within 2026-12-01 .. 2026-12-15
AND actor = admin@example.test
AND app = Bitbucket
AND action category = repository permissions
```

Tài liệu ALQL mô tả `created` có thể nhận timestamp đầy đủ hoặc `YYYY-MM-DD`; ngày dạng `YYYY-MM-DD` được hiểu từ **00:00:00 UTC**. Vì vậy cần chuẩn hóa timezone khi so sánh với thời điểm Việt Nam.

### 13.3. Không dùng tên field tự bịa

Trong log thực tế, action names và field types có thể khác bản mô tả tiếng Anh. Không viết query `repository=...` chỉ vì bạn muốn field đó tồn tại: hãy kiểm tra **ALQL fields** hoặc UI hiện hành.

## 14. Export organization audit log sang CSV

Atlassian hướng dẫn:

1. Vào **Atlassian Administration → Insights → Audit log**.
2. Chọn filters và date range phù hợp.
3. Nhấn **Export log** ở góc trên.
4. Chọn **Export**.
5. Chờ email thông báo **Your audit log is ready to download**.
6. Mở email và tải CSV xuống kho được phê duyệt.
7. **Link tải từ email hết hạn sau một ngày**; nếu quá hạn, export lại.
8. Kiểm tra CSV header, số dòng, min/max timestamp và filter thực tế.
9. Lưu bằng chứng theo quy trình mã hóa, phân quyền, retention và legal hold.

### 14.1. Giới hạn cụ thể của export

Trang Atlassian Export Audit Log nêu:

- Tối đa **10.000 activities** mỗi file CSV export.
- Chỉ gồm events trong **180 ngày gần nhất**.
- Nếu đang bật search/filter, chỉ **các events khớp filter** được xuất.

Vì vậy một organization có thể có 70.000 events/tuần nhưng export rộng chỉ trả 10.000. Nếu không kiểm tra row count/date range sẽ có nguy cơ **mất dữ liệu im lặng trong báo cáo**.

### 14.2. Chia windows để không vượt giới hạn

Ví dụ cần 30 ngày events, chia:

```text
Window A: 2026-11-15T00:00:00Z .. 2026-11-20T00:00:00Z
Window B: 2026-11-20T00:00:00Z .. 2026-11-25T00:00:00Z
Window C: 2026-11-25T00:00:00Z .. 2026-11-30T00:00:00Z
Window D: 2026-11-30T00:00:00Z .. 2026-12-05T00:00:00Z
Window E: 2026-12-05T00:00:00Z .. 2026-12-10T00:00:00Z
Window F: 2026-12-10T00:00:00Z .. 2026-12-15T00:00:00Z
```

Các windows là minh họa với convention **[from, to)**; UI thực tế có thể dùng inclusive boundaries. Khi xuất theo ngày, phải kiểm tra chồng biên và **deduplicate bằng event ID/khóa ổn định**, không bỏ sót record lúc 00:00.

Nếu một window vẫn có 10.000 events, chia nhỏ tiếp hoặc dùng API cho workload lớn.

### 14.3. Không thay retention bằng việc chỉ tạo CSV

CSV có giá trị nếu:

- Được lưu an toàn trên hệ thống được tổ chức phê duyệt.
- Có owner, backup, retention, access log và khả năng tìm kiếm.
- Có integrity hash và thời điểm export.
- Có kiểm chứng không thiếu dòng do limit.
- Không bị overwrite/rename lẫn tổ chức hoặc workspace.

Một file export nằm trên laptop cá nhân không phải hệ thống kiểm toán dài hạn có kiểm soát.

## 15. Tổ chức evidence export có cấu trúc

Mẫu thư mục **minh họa**, không tạo thư mục thực trong bài:

```text
audit-evidence/
└── commerce-org/
    └── 2026-12/
        ├── manifest.json
        ├── events-2026-12-01_2026-12-05.csv
        ├── events-2026-12-05_2026-12-10.csv
        └── events-2026-12-10_2026-12-15.csv
```

**Manifest minh họa:**

```json
{
  "organization": "commerce-org",
  "source": "Atlassian Administration Audit log",
  "collected_at_utc": "2026-12-15T08:00:00Z",
  "time_range_start_utc": "2026-12-01T00:00:00Z",
  "time_range_end_utc": "2026-12-15T00:00:00Z",
  "files": [
    {
      "name": "events-2026-12-01_2026-12-05.csv",
      "row_count": 0,
      "sha256": "REPLACE_WITH_REAL_HASH"
    }
  ],
  "notes": "Fictional example; real counts/hashes must be computed."
}
```

Không coi giá trị `row_count: 0` trong ví dụ là dữ liệu thật. Trong sản phẩm, phép tính SHA-256 được thực hiện trên file **sau export**, ghi hash vào manifest được quản lý tách biệt để phát hiện thay đổi trái phép.

### 15.1. Metadata tối thiểu của mỗi đợt

- Organization/workspace source.
- Người/identity export.
- Time range UTC và filter.
- Thời điểm export UTC.
- Số dòng và số event IDs distinct.
- File hash SHA-256.
- Phiên bản transformation/normalization.
- Kho lưu, quyền truy cập, retention.
- Exceptions: không đủ quyền, missing coverage, API failures hoặc 10k limit.

## 16. Organizations Events REST API: tự động lấy organization log

Atlassian cung cấp **Organizations REST API** với nhóm Events. Đây là **API cấp Atlassian Administration**, không phải endpoint giả định của Bitbucket repository REST API.

Base:

```text
https://api.atlassian.com/admin
```

Một số endpoints:

```text
GET /v1/orgs/{orgId}/events
GET /v1/orgs/{orgId}/events-stream
GET /v1/orgs/{orgId}/event-actions
```

- `/events` dùng các filters nâng cao theo API.
- `/events-stream` dùng cách **poll** và phân trang theo thời gian/cursor, phù hợp thu thập liên tục.
- `/event-actions` giúp khám phá action types trong API theo quyền.

### 16.1. Đọc-only, không làm thay đổi repository

Ví dụ sau chỉ mô tả một request, không thực thi:

```bash
# Token và org ID được đưa vào bằng secure runtime/secret store.
# Không paste giá trị thật vào terminal được ghi lại hoặc issue.
curl --fail-with-body --silent --show-error \
  --request GET \
  --header "Authorization: Bearer $ATLASSIAN_ORG_API_KEY" \
  --header "Accept: application/json" \
  "https://api.atlassian.com/admin/v1/orgs/$ATLASSIAN_ORG_ID/events-stream"
```

**Yêu cầu:** Organization ID thật, credential hợp lệ và quyền xem events; nhiều môi trường dùng **organization API key**, hoặc OAuth có scope `read:events:admin` theo hướng dẫn Organizations REST API. Không nhầm org API key với **Bitbucket scoped user API token**: hai cơ chế khác nhau và một token Bitbucket không mặc nhiên gọi được Cloud Admin events API.

### 16.2. Phân trang cursor

Phản hồi có thể cung cấp:

```json
{
  "data": [
    {
      "id": "fictional-event-001",
      "type": "events",
      "attributes": {
        "time": "2026-12-14T09:15:00Z",
        "action": "fictional.audit.action"
      }
    }
  ],
  "meta": {
    "next": "CURSOR_PLACEHOLDER"
  },
  "links": {
    "next": "NEXT_PAGE_LINK_PLACEHOLDER"
  }
}
```

JSON trên được **rút gọn/giả định** để mô tả shape, không phải payload chính thức của một action cụ thể. Luôn đọc chính xác schema API và dùng **cursor/link tiếp theo do server cung cấp**, không tự tạo cursor.

### 16.3. Thu thập theo time window

Để poll:

1. Chọn `from`/`to` trong giới hạn API.
2. Gửi request với token được cấp.
3. Xử lý `data` và lưu **event ID, source, timestamps**.
4. Nếu có next cursor, tiếp tục cho đến hết.
5. Chỉ checkpoint window khi tất cả pages đã được lưu xác nhận.
6. Ghi ingest timestamp.
7. Dùng overlap window nhỏ để tránh lag, deduplicate bằng ID.
8. Cân nhắc clock skew/time zones.
9. Kiểm tra số lượng và bẫy các lỗi API.
10. So với UI trong pilot để xác minh coverage.

### 16.4. Rate limits

Tài liệu Organizations Events API mô tả endpoint filtered query `/events` có giới hạn khoảng **10 requests/phút per user và per API path** theo thay đổi từ 2025, và khuyến nghị chuyển workload polling sang `/events-stream` để tránh hạn chế query.

Không viết collector gọi `GET /events` mỗi giây. Tuân thủ `429`, `Retry-After` nếu cung cấp, backoff, jitter và quota theo tài liệu cập nhật.

## 17. Đừng nhầm hai họ “Audit Log REST API”

Atlassian có tài liệu tên rất giống nhau:

| API family | Ví dụ URL | Phạm vi tài liệu |
| --- | --- | --- |
| **Organizations REST API — Events** | `/admin/v1/orgs/{orgId}/events-stream` | Organization audit events |
| **Audit Log REST API — Workspace Events** | `/audit-log/v1/...` | Workspace audit events được tài liệu mô tả cho **Jira/Confluence workspaces** |
| **Bitbucket Cloud REST API** | `/2.0/repositories/{workspace}/{repo_slug}/...` | Repository/commits/PRs, không phải tổ chức audit stream mặc định |

Tại thời điểm đối chiếu, **Audit Log REST API v1** mới mô tả Workspace Events cho **Jira và Confluence**, không bảo đảm nó đã hỗ trợ Bitbucket giống nhau.

**Lỗi dễ gặp:** đọc tên “Workspace Events API” rồi áp URL đó cho Bitbucket workspace slug. Phải kiểm tra schema, product applicability, authentication và release notes trước.

### 17.1. Khi nào dùng Bitbucket REST API?

Nếu cần đầy đủ Git commits, PRs hoặc configuration state thay vì audit action:

```text
GET /2.0/repositories/{workspace}/{repo_slug}/commits
GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests
```

Đó là **history/resource APIs**. Chúng có thể hỗ trợ điều tra nhưng không tự bổ sung actor/IP cho mọi thao tác hoặc tạo sự kiện audit đầy đủ.

## 18. Một collector tối thiểu: luồng dữ liệu và kiểm soát lỗi

```text
Atlassian Administration (Events API)
                │
                ▼
    Scheduled read-only collector
    - per-organization cursor
    - pagination
    - rate limiting
    - overlap windows
    - retries
                │
                ▼
       Durable raw event storage
    - source and schema retained
    - event IDs for dedup
    - encrypted / restricted
                │
                ▼
       Normalize / enrich context
    - actor, action, org, workspace
    - UTC timestamps, IP if present
                │
                ▼
         SIEM search and alerts
                │
                ▼
       Incident response + evidence
```

### 18.1. Pseudocode không phụ thuộc SDK

```text
checkpoint = read_last_successful_checkpoint()
window = choose_window_with_overlap(checkpoint, now)
cursor = null

repeat:
    response = GET organization events-stream(window, cursor)
    if response == 429:
        backoff_and_retry()
    if response is failure:
        stop_and_alert_without_advancing_checkpoint()

    for event in response.data:
        validate_minimum_schema(event)
        durable_write_if_new(source, orgId, event.id, event)

    cursor = response.next_cursor
until cursor is null

verify_saved_counts()
save_checkpoint(window.end)
```

**Điều kiện quan trọng:** Không cập nhật checkpoint trước khi durable storage xác nhận dữ liệu đã được ghi; nếu API hoặc collector crash giữa trang, chạy lại phải **idempotent**.

### 18.2. Tại sao giữ raw và normalized?

- Raw payload bảo tồn ngữ cảnh và schema gốc.
- Normalized view giúp các nguồn có chung field `actor`, `action`, `time`.
- Schema có thể thay đổi; có raw để reprocess.
- Các trường nhạy cảm cần được giới hạn ở cả hai lớp.
- SIEM filters/alert rules dựa normalized fields, nhưng incident analyst có thể cần raw bằng chứng.

### 18.3. Không tự “điền” trường bị thiếu

Nếu event thiếu IP hoặc target repository, để giá trị rỗng/unknown; không đoán theo actor hoặc URL gần nhất. Mọi enrichment từ nguồn khác cần trường `enrichment_source` hoặc dấu hiệu riêng để tránh nhầm với dữ liệu Atlassian gốc.

## 19. Audit-log webhooks: luồng gần thời gian thực

Atlassian Administration hỗ trợ **audit-log webhooks** để gửi sự kiện sang hệ thống khác như SIEM collector, nhưng theo tài liệu cần:

- **Organization admin**.
- **Atlassian Guard Premium** hoặc **Enterprise plan đủ điều kiện** cho Jira/Confluence/JSM.
- Endpoint nhận HTTP được quản trị và có xác thực.

Đây **không phải** repository webhooks (`repo:push`, `pullrequest:updated`) và không phải Bitbucket Pipelines trigger. Webhook này gửi **audit activities** được organization log ghi nhận.

### 19.1. Cấu hình trong UI

1. Mở **Atlassian Administration → Insights → Audit log**.
2. Chọn **Settings**.
3. Mở tab **Webhook**.
4. Chọn **Add webhook**.
5. Đặt tên dễ nhận dạng, ví dụ `audit-siem-primary`.
6. Nhập webhook URL của endpoint thu thập được đội security chấp thuận.
7. Nếu cần, cấu hình **Authorization header** theo phương thức được hỗ trợ.
8. Save.
9. Thực hiện **Test** từ UI nếu có.
10. Kiểm tra receiver đã ghi nhận event và HTTP response.
11. Theo dõi delivery errors, retries, backlog và độ trễ.
12. Ghi owner, secret rotation, data classification và runbook.

Atlassian hiện mô tả tối đa **3 audit-log webhooks cho một organization**.

### 19.2. Khác với Bitbucket repository webhook

| Thuộc tính | Bitbucket repository webhook | Organization audit-log webhook |
| --- | --- | --- |
| Nguồn | Git/repo/PR event | Organization audit activity |
| UI | Repository settings → Webhooks | Admin → Insights → Audit log → Settings |
| Mục tiêu | CI/CD/integrations | Security monitoring, audit collection |
| Quyền | Repository admin/webhook rights | Organization admin + entitlement |
| Payload | Bitbucket event schema | Audit activity schema |
| Retention | Không mặc định là event store | Kết hợp org audit retention |
| Kiểm soát | Event subscription riêng | Audit event availability/exclusions |

Đừng đăng ký `repo:push` webhook tới SIEM rồi nghĩ đã có đầy đủ organization audit events.

## 20. Tính chất phân phối audit-log webhooks

Atlassian Support nêu những giới hạn cụ thể:

- **Retries:** có thể thử lại tối đa **3 lần** khi gửi không thành công.
- **Ordering:** events **không được bảo đảm đến theo thứ tự thời gian**.
- **Duplicates:** một event có thể được gửi **nhiều lần với cùng thông tin và ID**.
- **No public SLO:** không có cam kết SLO công khai về uptime/delivery time.
- **Asynchronous:** việc gửi là bất đồng bộ, có thể có độ trễ.

### 20.1. Thiết kế receiver idempotent

```text
Receive audit webhook
      │
      ▼
Authenticate / authorize sender and endpoint
      │
      ▼
Validate JSON schema and size
      │
      ▼
Compute key: (organization_id, event_id, source)
      │
      ▼
Already seen?
  ├─ Yes → acknowledge, do not duplicate
  └─ No  → durable storage → acknowledge
                      │
                      ▼
                Normalize / SIEM
```

Receiver nên **trả thành công chỉ sau khi đã có khả năng lưu trữ bền vững**, không thừa nhận sự kiện rồi mất nó trong hàng đợi không có backup.

### 20.2. Không suy ra event order từ lúc nhận

Để dựng timeline:

- Ưu tiên event timestamp do nguồn ghi.
- Lưu cả `ingested_at` để biết thời gian hệ thống bạn nhận.
- Phân biệt clock của từng nguồn và xử lý timezone.
- Giữ thứ tự tương đối với cùng actor/resource nhưng không khẳng định causal chain chỉ vì hai events gần nhau.
- Dùng event ID để deduplicate.

### 20.3. Khi webhook thất bại nhiều lần

Vì retries có giới hạn và không có public SLO, cần có **polling API hoặc định kỳ export đối soát** theo entitlement. Không xem webhook là nguồn bằng chứng duy nhất cho retention lâu dài.

## 21. Event exclusions: giảm nhiễu có thể gây mất bằng chứng

Organization Audit log có tính năng **event exclusions** cho các gói được hỗ trợ (Guard Premium hoặc eligible Enterprise).

- Event bị exclude sẽ **không được lưu** từ lúc cấu hình.
- Record **trước khi exclude** vẫn còn trong thời hạn lưu.
- Nếu bật trở lại, events trong thời gian bị loại **không được backfill**.
- Các excluded events cũng không hiện trong UI, không có cho Audit API và không được gửi qua webhook.

Theo tài liệu, một số third-party Jira/Confluence API request events có thể mặc định bị exclude để giảm volume. Không suy rộng rằng mọi Bitbucket API call đều có dạng event tương đương.

### 21.1. Quy trình thay đổi exclusion an toàn

1. Xác định mục đích (giảm volume, data minimization, legal).
2. Xác định event types cần loại và hậu quả cho điều tra.
3. Xin phê duyệt từ security/compliance owner.
4. Document before/after policy và thời điểm UTC.
5. Không exclude key/permission/security events quan trọng khi chưa đánh giá rủi ro.
6. Đo volume và coverage sau thay đổi.
7. Giữ khả năng khôi phục quy tắc, nhưng biết **dữ liệu giai đoạn loại bỏ không phục hồi**.
8. Audit những người được quyền sửa event exclusions.

Đừng “giải quyết quá nhiều cảnh báo” bằng cách bỏ thu thập chính các events chứng minh tài khoản bị chiếm.

## 22. Bộ schema chuẩn hóa cho SIEM

Một bản ghi normalized nên có:

| Trường | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `source_system` | `bitbucket-workspace-audit`, `atlassian-org-audit` | Bắt buộc để biết nguồn |
| `organization_id` | Org chứa event | Có thể không áp dụng workspace log |
| `workspace_slug` | Workspace nếu xác định được | Không tự đoán |
| `event_id` | ID gốc | Có thể thiếu ở export; dùng khóa thay thế được document |
| `event_time_utc` | Nguồn ghi thời điểm | Không nhầm ingest time |
| `ingested_at_utc` | Collector nhận/lưu | Theo thời gian hệ thống riêng |
| `actor_id` | Atlassian account/app ID | Tránh dùng chỉ display name |
| `actor_email` | Email nếu có | PII, cần RBAC |
| `action` | Event type/action | Giữ chuỗi gốc |
| `object_type` | Workspace/project/repo/key/... | Có thể cần enrichment |
| `object_id` | Resource ID/slug | Giữ nguyên định danh |
| `ip_address` | IP nếu có | Không tự suy actor location |
| `result` | Success/failure nếu có | Nhiều events chỉ ghi hành động đã xảy ra |
| `raw_reference` | Path/hash của payload gốc | Hỗ trợ forensics |

**Schema là khuyến nghị tổ chức**, không phải danh sách field Bitbucket luôn cung cấp.

### 22.1. Ví dụ event normalized giả định

```json
{
  "source_system": "bitbucket-workspace-audit",
  "organization_id": "commerce-org",
  "workspace_slug": "commerce-team",
  "event_id": "example-001",
  "event_time_utc": "2026-12-14T09:15:00Z",
  "ingested_at_utc": "2026-12-14T09:18:00Z",
  "actor_id": "example-user-42",
  "action": "Branch restrictions updated",
  "object_type": "repository",
  "object_id": "payment-api",
  "ip_address": null,
  "raw_reference": "sample-only"
}
```

**Toàn bộ là dữ liệu mô phỏng.** Giá trị `organization_id` ở workspace log là metadata từ collector, không khẳng định workspace record gốc có field đó.

### 22.2. Nguồn thời gian và UTC

Ở Việt Nam (UTC+07:00), một sự kiện lúc **16:15 ngày 14/12/2026** tương ứng **09:15 UTC** cùng ngày. Tất cả correlation, export windows và alert rules nên lưu timestamp UTC/offset rõ ràng, tránh sai lệch khi team ở nhiều múi giờ.

## 23. Xây detection rules dựa trên audit events

Audit log hữu ích khi tạo ra **hành động điều tra** chứ không chỉ lưu dữ liệu.

| Rule đề xuất | Dữ liệu đầu vào | Mức ưu tiên gợi ý | Hành động |
| --- | --- | --- | --- |
| Access key thêm vào repo nhạy cảm | Repository Access key added | Cao | Xác minh owner và change request |
| Branch restriction bị xóa | Branch restrictions removed | Cao | Kiểm tra Git/PR/merge sau thời điểm |
| Repository chuyển workspace | Repository transferred | Cao | Xác minh ownership và access |
| Workspace privacy đổi | Workspace privacy changed | Cao | Đánh giá khả năng lộ source |
| Người dùng được thêm vào nhóm admin | User added to group | Cao nếu nhóm nhạy cảm | Xác minh approve |
| Webhook đích mới | Webhook added | Trung bình/cao | Kiểm tra destination và secret |
| Workspace 2SV requirement tắt | 2SV requirement disabled | Cao | Incident/change review |
| Repository deleted | Repository deleted | Cao | Backup/migration confirmation |
| SSH/security key bất thường | Key added events nếu hỗ trợ | Tùy đối tượng | Owner verification |
| Nhiều role changes liên tiếp | Audit action sequence | Cao nếu bất thường | Correlate actor/IP |
| Event stream ngừng | Collector health | Cao | Điều tra ingestion/entitlement |
| Data bị giới hạn 10k rows | Export integrity check | Trung bình/cao | Chia windows, thu đủ |

Các detection rules trên **chỉ có hiệu lực khi event được ghi, thu thập và có đủ context**. Không ghi nhận “control fully covered” nếu nguồn dữ liệu chưa được verify.

### 23.1. Cảnh báo dựa trên ngữ cảnh

“User added to group” là sự kiện bình thường khi onboarding. Chỉ tăng độ ưu tiên khi:

- Nhóm đó có quyền admin hoặc prod deploy.
- Action xảy ra ngoài change window.
- Actor thuộc account hiếm khi quản trị.
- Có nhiều changes nhạy cảm gần nhau.
- IP/device khác mẫu hoạt động (nếu dữ liệu hợp lệ).
- Không có ticket/approval.

Không tự gọi tất cả permission change là sự cố.

## 24. Điều tra mẫu: branch restriction bị gỡ trước khi merge

### 24.1. Bối cảnh giả định

```text
2026-12-14 09:15Z  Branch restrictions removed
2026-12-14 09:21Z  Repository Access key added
2026-12-14 09:25Z  PR #42 merged
2026-12-14 09:34Z  Pipelines release job started
```

Các mốc này **giả định** để luyện correlation. Thực tế record PR và Pipelines có thể phải lấy từ các hệ thống riêng.

### 24.2. Quy trình điều tra

1. Xác định workspace/repository và owner.
2. Xem workspace audit log sự kiện **restriction removed**.
3. Nếu org linked/entitled, tìm cùng khoảng trong organization audit.
4. Ghi actor ID, timestamp UTC và IP nếu có.
5. Kiểm tra **trạng thái branch restriction hiện hành**, có policy bị tắt không.
6. Kiểm tra role của actor lúc thay đổi và change request.
7. Xem `Repository Access key added`, fingerprint/owner, read/write scope theo dữ liệu cho phép.
8. Xem PR #42: reviewers, approvals, merge commit SHA.
9. Xem Git commits trên branch quan trọng trong giai đoạn mở restriction.
10. Xem Pipelines/job run và deployment history.
11. Nếu có dấu hiệu compromise, phối hợp thu hồi key/quyền theo runbook.
12. Lưu audit evidence và ghi rõ nguồn, coverage, exclusions.

### 24.3. Kết luận đúng cách

**Có thể kết luận:** “Audit log ghi nhận action thay đổi branch restriction ở thời điểm X, actor Y, repository Z; Git/PR history ghi nhận merge M sau đó.”

**Không được kết luận ngay:** “Y cố tình lấy cắp mã nguồn” nếu chưa có bằng chứng mục đích, quyền, truy cập hoặc nguồn log bổ sung.

### 24.4. Khi log 30 ngày đã hết hạn

Nếu phát hiện sau hai tháng, workspace General Audit Log có thể không còn record. Phải tìm archive/SIEM/organization audit (nếu đã hoạt động từ trước); không tìm ra trong UI **không** có nghĩa event chưa xảy ra.

## 25. Điều tra mẫu: webhook bị thay sang miền lạ

### 25.1. Tín hiệu

Workspace audit liệt kê `Webhook added`; repository hiện có một URL webhook chưa được phê duyệt.

### 25.2. Kiểm chứng

- Workspace/repo nào có webhook?
- Người tạo là ai, có quyền admin hợp lệ không?
- URL/domain có thuộc hệ thống CI/DLP được duyệt không?
- Event subscriptions gồm push/PR hay events nhạy cảm khác?
- Dữ liệu payload có thể chứa thông tin nội bộ gì?
- Có webhooks cũ bị xóa trong cùng khoảng không?
- Có related group/role/key changes không?
- Có build pipeline/secret-access đáng ngờ cùng thời gian không?

**Không gửi payload nhạy cảm tới URL lạ chỉ để test**. Nếu cần kiểm tra, ưu tiên log đã tồn tại hoặc test trên sandbox với payload giả.

### 25.3. Hành động khắc phục

Khi đã xác minh không được ủy quyền:

1. Ngừng webhook hoặc vô hiệu hóa theo quyền/chính sách.
2. Bảo lưu evidence trước khi sửa.
3. Xem data exfiltration risk và delivery history nếu có.
4. Kiểm tra tokens/credentials bị lộ và rotate nếu cần.
5. Giới hạn ai có quyền tạo webhook.
6. Xem lại approvals/branch restrictions và account security.
7. Viết post-incident findings và bổ sung alert.

## 26. Điều tra mẫu: API token hoặc access key đáng ngờ

Không phải tất cả token usage đều nằm trong Bitbucket audit log. Phải phân biệt:

- Atlassian account user API tokens.
- Bitbucket repository/project/workspace access tokens.
- SSH access keys.
- OAuth/Marketplace app access.
- CI service account credentials.
- Cloud provider IAM credentials.

### 26.1. Một chuỗi evidence hợp lý

```text
Atlassian account / org audit:
    account/security/token-related event (if logged)
             │
             ▼
Bitbucket workspace audit:
    repository access key / permission event
             │
             ▼
Bitbucket repository / PR history:
    commit, merge, settings state
             │
             ▼
External CI / deployment / cloud IAM:
    token use or resource change
```

Không gom mọi “token created” vào một loại nếu quyền/nguồn khác nhau.

### 26.2. Khi nghi key bị lộ

- Kiểm tra loại key/token và quyền hiện hữu.
- Revoke hoặc rotate theo runbook và quyền.
- Kiểm tra downstream CI dependencies.
- Đối chiếu Git/PR/deployment/registry logs.
- Giữ event evidence; không paste secret vào hồ sơ điều tra.
- Kiểm tra account 2SV/passkey/SSO status nếu cần.
- Xác định vì sao credential bị lộ, không chỉ xóa và tạo lại.

## 27. Kiến trúc SIEM: pull API hay push webhook?

| Tiêu chí | Scheduled Events API polling | Organization Audit Webhook |
| --- | --- | --- |
| Gói | Tùy quyền/API/entitlement org | Guard Premium hoặc eligible Enterprise |
| Cách hoạt động | Collector chủ động GET theo cursor | Atlassian gửi HTTP event |
| Độ trễ | Phụ thuộc lịch chạy và API | Gần thời gian thực nhưng không có SLO công khai |
| Xử lý thiếu mạng | Retry/backfill theo retention | Retries hữu hạn; phải bổ sung reconciliation |
| Thứ tự events | Phải dựa timestamps/cursor | Không bảo đảm order |
| Duplicates | Có thể do overlap/retry | Có thể có cùng event ID |
| Bảo mật | Org API key/OAuth token read-only | HTTPS receiver và auth header |
| Khối lượng | Rate-limit và pagination | Receiver throughput + retries |
| Lưu trữ lâu dài | Kho do tổ chức quản lý | Kho do tổ chức quản lý |
| Điểm yếu | Có thể chậm, token expiry, request failures | Webhook delivery không bảo đảm 100% |

### 27.1. Khi nào kết hợp cả hai?

Nếu yêu cầu phát hiện sớm và completeness:

```text
Audit webhook → SIEM near-real-time alerts
       +
Events API polling → scheduled reconciliation/backfill
       +
Periodic CSV export → independent evidence sampling
```

Cần kiểm tra thực tế subscription trước khi hứa cả ba khả dụng.

### 27.2. Tránh import cùng event ba lần

Chuẩn hóa ID/source, deduplicate theo `(organization_id, source, event_id)` với quy trình rõ ràng. Nếu CSV thiếu ID ổn định, dùng khóa thay thế gồm action/actor/time/target kết hợp raw hash **chỉ khi được document**, đồng thời ghi cảnh báo khả năng collision.

## 28. Bảo mật pipeline thu thập logs

Một collector chạy bằng CI hoặc server có đặc quyền nhạy cảm vì nó chứa **organization API key** đọc dữ liệu quản trị.

### 28.1. Biện pháp bắt buộc

- Token/API key lưu trong secret manager, không commit Git.
- Credential chỉ có quyền đọc events đúng nhu cầu.
- Thiết lập expiry/rotation và người chịu trách nhiệm.
- Không chạy collector có org API key trên PR chưa được review.
- CI job có network egress phù hợp nhưng không giữ nhiều cloud roles.
- Không log Authorization headers hoặc token values.
- Output events gửi tới storage được mã hóa và phân quyền.
- Giới hạn API retries/backoff theo quota.
- Có cảnh báo collector không lấy được dữ liệu.
- Kiểm tra sự thay đổi của scripts/config qua PR review.
- Lưu checksum/manifest cho output.

### 28.2. Không dùng repository-scoped token thay org admin credential

Một `read:repository:bitbucket` token chỉ đọc code **không tự** có quyền `read:events:admin`. Tách rõ Bitbucket REST credentials và Atlassian Organizations REST credentials; không cấp organization admin credential cho mọi repo pipeline.

### 28.3. Không làm lộ PII qua alert

Một alert có thể chỉ cần:

```text
High risk: Repository branch restriction changed
Workspace: commerce-team
Repository: payment-api
Time: 2026-12-14T09:15:00Z
Incident ID: SEC-1234
Details: secure SIEM link
```

Không gửi toàn bộ danh sách email/IP/tokens qua kênh chat rộng chỉ vì webhook có payload. Dùng link tới SIEM đã kiểm soát quyền.

## 29. Tuân thủ: retention, quyền xem và bảo vệ dữ liệu

Audit data có thể chứa dữ liệu cá nhân:

- Email/ID actor.
- Địa chỉ IP và vị trí suy đoán.
- Tên repository/project.
- Hành động account/security.
- Thông tin về user access và nhóm quyền.
- Một số context khác tùy event.

Cần:

1. Đặt **mục đích** thu thập: security, audit/compliance, troubleshooting.
2. Chỉ thu fields cần thiết theo policy.
3. Định nghĩa người được xem raw/normalized logs.
4. Mã hóa khi truyền/lưu.
5. Thiết lập retention theo luật/chính sách công ty.
6. Bảo vệ bằng RBAC và audit accesses vào SIEM.
7. Có quy trình legal hold/incident freeze khi cần.
8. Không tùy tiện chuyển log chứa thông tin nội bộ sang bên thứ ba.
9. Document data region/processor nếu export ngoài Atlassian.
10. Kiểm tra việc xóa/ẩn danh khi hết retention phù hợp quy định.

**Khả năng có thể lưu 365 ngày trên Atlassian không có nghĩa doanh nghiệp được phép lưu vô hạn**. Phải tuân thủ cơ sở pháp lý và chính sách privacy.

## 30. Kiểm thử coverage: có sự kiện thật hay chỉ có catalog?

Một control chỉ được gọi là **đã kiểm thử** khi có bằng chứng từ tenant.

### 30.1. Bài thử không phá hủy

Trong workspace sandbox và với quyền phù hợp:

1. Ghi lại tên workspace/repo thử và thời gian UTC.
2. Xin phép thay đổi một setting **không nhạy cảm** có thể hoàn tác, ví dụ repo description.
3. Thực hiện thay đổi qua UI bằng account quản trị sandbox.
4. Chờ khoảng ngắn theo ingest delay.
5. Kiểm tra workspace Audit Log event phù hợp **nếu tenant hỗ trợ**.
6. Nếu org linked/entitled, tìm trong organization Audit log.
7. Ghi có/không event, fields, lag, source và độ dài retention.
8. Hoàn tác nếu cần và kiểm tra event tương ứng.
9. Không xem absence là lỗi nếu action không nằm trong coverage đã cam kết.
10. Không làm thay đổi production permissions, remove branch rules hoặc tạo token thật để test.

### 30.2. Bảng kết quả kiểm thử

| Control | Expected | Observed | Pass/fail/reason |
| --- | --- | --- | --- |
| Workspace audit menu | Workspace admin xem được | Ghi theo UI | TBD |
| Event cho thay đổi sandbox | Có nếu action type được rollout | Ghi event ID | TBD |
| Organization link | Workspace hiện trong Apps | Ghi link state | TBD |
| Organization audit log | Có events theo entitlement | Ghi filter/date | TBD |
| CSV export | Email và file hợp lệ | Row count/hash | TBD |
| API polling | 200 và cursor/pages | Log metadata | TBD |
| Webhook feature | Tab hiện với plan | Ghi entitlement | TBD |
| SIEM ingestion | Event ID được lưu một lần | Ghi SIEM query | TBD |

`TBD` là trạng thái **chưa kiểm chứng**, không phải PASS.

## 31. Runbook khi organization log không có dữ liệu

**Triệu chứng:** Workspace audit log có event, nhưng admin.atlassian.com không có record.

1. Kiểm tra organization ID và workspace thật.
2. Kiểm tra workspace đã được link chưa và từ ngày nào.
3. Kiểm tra account đang xem có organization/unit admin đúng phạm vi không.
4. Kiểm tra subscription Guard/Enterprise và app coverage.
5. Thay date filter mặc định 7 ngày bằng khoảng cần thiết.
6. Tìm action đúng tên và user/actor alias.
7. Kiểm tra managed account/domain claim khi event liên quan account.
8. Chờ ingest delay hợp lý, kiểm tra lại.
9. Kiểm tra rollout sự kiện đã có trong tenant chưa.
10. Kiểm tra event exclusions nếu tính năng tồn tại.
11. Kiểm tra retention có vượt window không.
12. Nếu cần, tạo support ticket kèm time UTC, source/actor/action và event ID workspace (không gửi secret).
13. Document rõ **coverage gap** cho báo cáo compliance.

**Không tự kết luận “Guard bị lỗi”** chỉ vì một event không hiện khi tenant chưa link hoặc không có entitlement.

## 32. Troubleshooting theo triệu chứng

| Hiện tượng | Nguyên nhân có thể | Kiểm tra | Hướng xử lý |
| --- | --- | --- | --- |
| Workspace không thấy Audit Log | Không phải workspace admin hoặc UI khác | Workspace role, Security menu | Nhờ admin xác minh quyền |
| Workspace log không có event cũ | Hết khoảng 30 ngày mặc định | Event timestamp, archived exports | Xem org/SIEM/backup |
| Organization Audit tab không hiện | Subscription/role/org model không phù hợp | Guard/Enterprise, admin roles | Kiểm tra entitlement/support |
| Org log không có Bitbucket events | Workspace chưa linked hoặc link muộn | Apps → Atlassian apps | Link có quyền, không backfill |
| Org view chỉ có 7 ngày | Date filter mặc định | Filter dates | Đổi date range |
| Event vừa xảy ra chưa hiện | Ingest delay vài phút | Timestamp/refresh | Kiểm tra lại và đối chiếu |
| Event type có trong KB nhưng tenant không thấy | Incremental rollout | Feature availability, support | Ghi coverage gap |
| Actor email không tìm được | Managed account scope hoặc alias | Domain claim, account ID | Dùng fields hợp lệ |
| CSV chỉ có 10.000 events | Export cap | Row count/date span | Chia windows hoặc dùng API |
| CSV không có dữ liệu quá 180 ngày | Export UI limitation | Export documentation | Dùng collection được hỗ trợ khác |
| CSV download link không mở | Email link hết hạn 1 ngày | Email timestamp | Export lại |
| Audit data 365 ngày nhưng CSV không đủ | View retention khác export window | Guard docs, export docs | Lập phương án API/archive |
| API `/events` trả 429 | Filtered endpoint rate limit | Request rate | Backoff, dùng polling API |
| API trả 401 | Org credential/token lỗi | Auth method/expiry | Rotate đúng loại token |
| API trả 403 | Role/scope/entitlement thiếu | `read:events:admin`, org access | Cấp đúng quyền |
| API trả 404 | Org ID/path sai hoặc không được phép xem | Org mapping/docs | Sửa ID/URL |
| Collector mất một trang events | Cursor/checkpoint ghi sớm | Logs/manifest | Retry chưa checkpoint, dedup |
| SIEM có sự kiện trùng | Retry hoặc window overlap | Event IDs | Deduplicate |
| SIEM timeline ngược | Out-of-order webhook | Event time vs ingest time | Sort theo source event time |
| Audit webhook không thấy | Chưa Guard Premium/Enterprise phù hợp | Plan, Settings | Chọn API/CSV theo entitlement |
| Audit webhook gửi thất bại | Receiver/TLS/auth/timeout | Delivery info, endpoint logs | Fix receiver, reconcile |
| Webhook bị mất event | Retries hữu hạn, không có SLO | Counts/API polling | Backfill/reconcile |
| Events bị mất do exclusions | Event type không được lưu | Exclusion settings | Restore rule cho tương lai |
| Không thấy Git clone/commit diff | Audit không bao phủ hành động | Git/PR/other logs | Thu thập nguồn chuyên biệt |
| User thay role nhưng không thấy before/after | Event có thể thiếu detail | Permission snapshots/tickets | Bổ sung evidence |
| API khác có tên Audit Log trả Bitbucket 404 | Nhầm Jira/Confluence Workspace Events | Product applicability | Dùng Org Events API |
| Alert chứa dữ liệu cá nhân vượt cần thiết | SIEM forwarding/permission rộng | Raw vs summarized payload | Minimize/redact/RBAC |

### 32.1. Điều tra theo bảy tầng

```text
(1) Source: workspace audit, org audit hay Git/Pipelines?
    ▼
(2) Identity: role có được xem đúng nguồn không?
    ▼
(3) Entitlement/link: org/Guard/workspace connected?
    ▼
(4) Coverage: event type được rollout và không excluded?
    ▼
(5) Time: UTC, filter 7 ngày, retention, ingest lag?
    ▼
(6) Export/transport: CSV 10k, API cursor, webhook retry?
    ▼
(7) Evidence: raw, hash, actor, resource, correlation?
```

Nếu một tầng chưa PASS, không tuyên bố “đã có đầy đủ audit trail”.

## 33. Bài thực hành

### Bài A — Phân loại nguồn log

Với các câu hỏi sau, chọn nguồn chính và nguồn bổ sung:

1. Ai thêm member vào workspace?
2. Ai xóa branch restriction?
3. File `bitbucket-pipelines.yml` bị sửa ở commit nào?
4. PR nào đã merge vào `main`?
5. Jenkins job nào phát hành image?
6. Ai thêm repository access key?
7. User đăng nhập qua SSO ở IP nào?
8. Production đang chạy image digest gì?
9. Atlassian authentication policy bị đổi khi nào?
10. Một webhook mới hướng đến miền ngoài được tạo bởi ai?

**Yêu cầu:** không chọn “Audit Log” cho tất cả. Giải thích khác biệt giữa action event và Git/CI history.

### Bài B — Vẽ entitlement matrix

Tổ chức có ba nhóm:

```text
Team A: Bitbucket workspace admin, không có Guard
Team B: Organization admin + Guard Standard
Team C: Organization admin + Guard Premium
```

Hãy điền:

| Nhu cầu | A | B | C |
| --- | --- | --- | --- |
| Xem workspace General Audit | Theo workspace admin | Theo workspace admin | Theo workspace admin |
| Organization log Bitbucket | Cần kiểm chứng/entitlement | Nếu workspace linked và supported | Nếu workspace linked và supported |
| Organization CSV | Cần org access/data | Theo org role | Theo org role |
| Organization audit webhook | Không mặc định | Không đủ chỉ với Guard Standard | Có nếu org admin, plan và setting hỗ trợ |
| Query Organizations Events API | Cần credential/role riêng | Cần credential/role riêng | Cần credential/role riêng |

Giải thích vì sao **Bitbucket Premium** không được dùng thay **Guard Premium** trong cột audit webhook.

### Bài C — Kiểm tra retention

Giả sử hôm nay 15/12/2026:

1. Workspace log có một event từ 45 ngày trước: có chắc còn không?
2. Organization có Guard Standard đã thu thập từ 01/10/2026: có thể tra hơn 60 ngày không?
3. CSV export của org có thể lấy sự kiện 300 ngày trước chỉ nhờ đổi filter không?
4. Nếu workspace mới link org ngày 10/12, có backfill sự kiện ngày 01/12 không?
5. Nếu KB Bitbucket cũ nói Guard 180 ngày nhưng trang Guard 2026 nói 365, cần kiểm chứng thế nào?

### Bài D — Thiết kế xuất CSV không mất bản ghi

Một tổ chức có 65.000 audit events/tuần. Nếu nút Export giới hạn 10.000:

- Cần chia thành bao nhiêu khoảng ban đầu?
- Xử lý thế nào nếu một khoảng vẫn có 12.000 events?
- Ghi row count, timestamps và hashes ở đâu?
- Làm sao phát hiện trùng ở biên?
- Cần kiểm tra download link email trong thời hạn nào?
- Vì sao một file 10.000 rows chưa chứng minh đã thu đủ?

### Bài E — Collector Events API

Mô tả pseudo-flow:

```text
GET /admin/v1/orgs/{orgId}/events-stream
  → save events
  → follow server cursor
  → retry 429 with backoff
  → checkpoint only after durable write
```

Nêu cách bảo vệ org API key, xử lý page tiếp theo, dedup, và cảnh báo khi không còn events được ingest.

### Bài F — Webhook delivery và trùng lặp

Một SIEM nhận ba lần cùng event ID và một event mới đến trước event cũ.

- Điều này có trái tài liệu audit webhook không?
- Dedup theo khóa nào?
- Sắp xếp timeline bằng timestamp nào?
- Có nên chỉ dùng webhook để bảo đảm completeness không?
- Khi webhook retries thất bại, nguồn reconciliation là gì?
- Những gói nào cần để bật audit webhook?

### Bài G — Điều tra mất branch restriction

Từ các bằng chứng giả định:

```text
09:15Z Branch restrictions removed
09:21Z Repository Access key added
09:25Z PR #42 merged
09:34Z Production deployment started
```

Hãy viết timeline, ghi source của từng bằng chứng, phân biệt điều **đã được ghi** và điều **chưa được chứng minh**, đề xuất thu hồi quyền và bảo tồn evidence phù hợp.

### Bài H — Đánh giá coverage khi event catalog chưa rollout

Một event `Webhook added` nằm trong KB nhưng không có ở tenant sandbox.

- Kiểm tra workspace/role nào?
- Có thể do event type chưa rollout không?
- Có thể do filter 7 ngày không?
- Organization link/entitlement ảnh hưởng thế nào?
- Có event exclusions không?
- Báo cáo với auditor nên ghi “PASS”, “FAIL” hay “UNVERIFIED/COVERAGE GAP”?

### Bài I — Bảo vệ dữ liệu cá nhân

SIEM nhận event chứa actor email, IP và resource metadata. Thiết kế:

- Ai xem raw log?
- Ai chỉ nhận alert tóm tắt?
- Dữ liệu được mã hóa ở đâu?
- Thời hạn lưu theo policy?
- Cách xử lý legal hold?
- Cách quản lý service identity đọc organization log?
- Vì sao không copy toàn bộ CSV lên laptop cá nhân?

## 34. Câu hỏi tự đánh giá

1. Hai loại Bitbucket Cloud audit logs là gì?
2. Workspace General Audit Log nằm ở menu nào?
3. Ai được xem workspace audit log theo tài liệu?
4. Workspace General Audit Log có yêu cầu Atlassian Guard không?
5. Retention mặc định workspace audit khoảng bao lâu?
6. Workspace audit có đầy đủ mọi Git commit/diff không?
7. Organization audit log nằm ở đâu?
8. Organization admin khác workspace admin ở điểm nào?
9. Vì sao workspace phải link đúng Atlassian organization?
10. Quy trình link workspace cần những quyền gì?
11. Link workspace hôm nay có hồi tố mọi events quá khứ không?
12. Guard Standard/Premium khác Bitbucket Standard/Premium ra sao?
13. Bitbucket app admin/user logs được liệt kê trong những Guard plans nào?
14. Audit-log webhook cần những entitlement nào?
15. Vì sao tổ chức không có Guard cần kiểm tra tenant thay vì mặc định có 180 ngày?
16. Tại sao trang View audit log mặc định chỉ 7 ngày?
17. Guard Standard/Premium retention mới từ 01/10/2026 là bao lâu?
18. Tài liệu Bitbucket KB cũ mô tả mốc retention Guard bao lâu?
19. CSV export giới hạn số sự kiện và thời gian như thế nào?
20. Link email tải CSV hết hạn khi nào?
21. Vì sao phải chia export time windows?
22. Vì sao cần tính SHA-256 cho file evidence?
23. ALQL là SQL hay ngôn ngữ truy vấn audit?
24. Field nào bắt buộc khi lập ALQL query theo tài liệu?
25. API `/admin/v1/orgs/{orgId}/events-stream` dùng làm gì?
26. Vì sao `/events-stream` phù hợp hơn `/events` khi polling liên tục?
27. API cần loại credential/quyền nào?
28. Vì sao Bitbucket repo API token không tự truy cập organization audit API?
29. API Audit Log Workspace Events v1 hiện được mô tả cho những app nào?
30. Audit webhook có bảo đảm đúng thứ tự không?
31. Audit webhook có thể gửi trùng cùng ID không?
32. Audit webhook retry tối đa bao nhiêu lần theo tài liệu?
33. Có public SLO cho audit webhook không?
34. Event exclusions ảnh hưởng dữ liệu tương lai và lịch sử thế nào?
35. Vì sao event catalog không bảo đảm tenant có mọi event?
36. Managed account/domain claim có liên quan tới event coverage nào?
37. Nếu organization audit thiếu IP, có nên tự suy ra theo timezone không?
38. Muốn biết file nào đổi trong một commit, dùng nguồn nào?
39. Muốn biết ai deploy production, cần những sources nào?
40. Vì sao event “Branch restriction removed” không tự chứng minh hành vi cố ý gây hại?
41. Một SIEM nên lưu `event_time` và `ingest_time` riêng không?
42. Vì sao logs cần retention riêng tại tổ chức dù Atlassian giữ 365 ngày?
43. Vì sao không cấp org API key cho CI chạy PR chưa review?
44. Người phụ trách compliance phải ghi điều gì nếu event bị loại/không rollout?
45. Những dấu hiệu nào khiến bạn nghi collector đã mất dữ liệu?

**Tiêu chí đạt:** Người học phân biệt chính xác workspace/organization audit và nguồn Git/CI; thiết kế ma trận theo entitlement/role; xác nhận retention/export giới hạn; mô tả collection bằng CSV/API/webhook có kiểm soát duplicate/ordering; hoàn thành case điều tra và viết được coverage gap một cách trung thực.

## 35. Checklist vận hành thu thập sự kiện kiểm toán

### Quản trị và entitlement

- [ ] Xác định đúng organization ID và workspace slugs/UUIDs.
- [ ] Xác định workspace đã linked từ thời điểm nào.
- [ ] Có owner/role cho workspace log và organization log.
- [ ] Kiểm tra subscription Guard Standard/Premium hoặc Enterprise thực tế.
- [ ] Không đồng nhất Bitbucket plan với Guard plan.
- [ ] Xác minh event catalog được rollout trong tenant.
- [ ] Document trường hợp không Guard chưa rõ availability/retention.
- [ ] Có lịch rà gói và feature changes.

### Thu thập

- [ ] Đã xác định nguồn workspace audit và organization audit riêng.
- [ ] Date range UTC đúng, không để mặc định 7 ngày khi điều tra dài.
- [ ] Có lịch export trước retention deadline.
- [ ] CSV được chia khi gần 10.000 events.
- [ ] Có row counts, min/max timestamps, distinct IDs, file hashes.
- [ ] API collector dùng scope/credential đúng.
- [ ] Cursor và checkpoint được lưu bền vững.
- [ ] Retry/backoff cho 429 và network errors.
- [ ] Không chấp nhận webhook là guaranteed exactly-once.
- [ ] Có dedup và out-of-order handling.
- [ ] Có reconciliation nếu webhook/API ingestion thất bại.
- [ ] Có cảnh báo event volume giảm bất thường.

### Bảo mật

- [ ] Org credentials trong secret manager, rotation và expiry có owner.
- [ ] PR jobs không nhận org API key.
- [ ] Receiver dùng HTTPS và xác thực theo hỗ trợ.
- [ ] Raw logs/encrypted storage có RBAC.
- [ ] PII/IP/email được xử lý theo policy và retention.
- [ ] SIEM alert chỉ mang metadata tối thiểu.
- [ ] Audit evidence được bảo tồn khi có incident/legal hold.
- [ ] Changes event exclusions được quản trị và kiểm toán.

### Coverage và điều tra

- [ ] Có bảng events cần thiết theo threat model.
- [ ] Không nhầm KB catalog với tenant event coverage.
- [ ] Không dùng workspace audit thay Git/PR/Pipelines history.
- [ ] Có correlation theo actor, object, source SHA, time.
- [ ] Có runbook cho key/role/branch/webhook changes.
- [ ] Các coverage gaps được ghi rõ, không giả định vắng event là vắng hành động.
- [ ] Evidence có source, event ID, UTC time, người thu thập và integrity hash.
- [ ] Các báo cáo không khẳng định SLA/độ đầy đủ mà nhà cung cấp không cam kết.

## 36. Tài liệu tham khảo chính thức

Các nguồn dưới đây thuộc **Atlassian Bitbucket Cloud** và **Atlassian Administration/Guard**. Các tính năng, retention và entitlement có thể thay đổi sau ngày đối chiếu; khi sử dụng production cần kiểm tra lại documentation và tenant.

- [Bitbucket Cloud audit log events — Atlassian Support KB](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-audit-log-events/)
- [Bitbucket Cloud audit log in Atlassian Guard — Atlassian Support KB](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-audit-log-in-atlassian-guard)
- [Add a new Atlassian app or collection to your organization — Link Bitbucket](https://support.atlassian.com/organization-administration/docs/add-a-new-product-to-your-organization/)
- [What activities does the audit log include? — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/accessing-audit-log-activities)
- [View audit log activities — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/view-audit-log-activities/)
- [Export audit log — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/export-audit-logs/)
- [Audit log activities database — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/audit-log-activities-database/)
- [Monitor and audit activity in your organization — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/monitor-and-audit-activity-in-your-organization/)
- [What is advanced search in audit log? (ALQL) — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/what-is-advanced-search-in-audit-log/)
- [ALQL fields — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/alql-fields/)
- [Send audit log activities to another tool using webhooks — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/learn-more-about-audit-log-webhooks)
- [Manage event exclusions from your audit log — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/manage-event-exclusions-from-your-audit-log/)
- [Atlassian Guard app and plan availability — Atlassian Support](https://support.atlassian.com/security-and-access-policies/docs/atlassian-guard-product-and-plan-availability/)
- [Organizations REST API — Events](https://developer.atlassian.com/cloud/admin/organization/rest/api-group-events/)
- [Organizations REST API — Authentication and rate limits](https://developer.atlassian.com/cloud/admin/organization/rest/)
- [Cloud Admin authorization scopes](https://developer.atlassian.com/cloud/admin/scopes/)
- [Audit Log REST API — Workspace Events (Jira/Confluence scope)](https://developer.atlassian.com/cloud/admin/audit-log/rest/intro/)
- [Bitbucket Cloud REST API — Workspaces](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-workspaces/)
- [Bitbucket Cloud REST API — Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/)
- [Bitbucket Cloud REST API — Commits](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commits/)
- [Bitbucket Cloud REST API — Pull requests](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/)
- [Bitbucket Cloud — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/)
- [Bitbucket Cloud — Manage webhooks](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/)

**Ghi nhớ:** Thu thập sự kiện kiểm toán trong Bitbucket Cloud **phụ thuộc nguồn log, phạm vi organization/workspace, quyền và gói**. Workspace General Audit Log ghi một tập thay đổi quản trị trong khoảng thời gian mặc định ngắn; organization audit qua Atlassian Administration cung cấp bối cảnh rộng hơn khi workspace được liên kết và entitlement phù hợp. Phân biệt **365 ngày retention Guard** với **7 ngày filter mặc định** và **giới hạn CSV 10.000 events/180 ngày**; không mặc định mọi tenant không Guard có organization history vì tài liệu chưa thống nhất. Với SIEM, dùng export/API/webhooks theo gói, **deduplicate, reconcile, bảo vệ PII và giữ evidence có integrity**. Audit log không thay thế Git, PR, Pipelines, Deployments hoặc cloud IAM logs khi cần điều tra toàn diện.
