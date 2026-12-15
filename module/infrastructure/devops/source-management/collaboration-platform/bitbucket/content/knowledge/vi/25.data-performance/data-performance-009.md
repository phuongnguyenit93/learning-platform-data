# Kiểm thử phục hồi và xác nhận tính đầy đủ của dữ liệu

Một bản backup Bitbucket chỉ có giá trị khi tổ chức **khôi phục được dữ liệu cần thiết và chứng minh dữ liệu sau khôi phục đầy đủ, chính xác, nhất quán và có thể sử dụng**. Một file mirror tồn tại, API export trả về HTTP 200 hoặc pipeline báo xanh chưa đủ để kết luận phục hồi đạt yêu cầu. Có thể vẫn thiếu branch/tag, Git LFS objects, pull request metadata, merge checks, deployment variables, quyền repository hoặc package release mà production đang sử dụng.

Bài học này hướng dẫn cách **kiểm thử phục hồi và xác nhận tính đầy đủ của dữ liệu** trong Bitbucket Cloud. Người học xây dựng baseline trước sự cố, khôi phục vào môi trường thử nghiệm, đối chiếu số lượng và định danh, kiểm tra nội dung Git/LFS, xác minh cấu hình và quyền, thử các luồng PR/CI/CD, ghi nhận sai lệch và đưa ra quyết định nghiệm thu.

Bài thuộc chương **Dữ liệu và hiệu năng** của mô-đun **COLLABORATION_BITBUCKET**. Trong bối cảnh workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật, khả năng phục hồi dữ liệu giúp nhóm tiếp tục quản lý thay đổi mã và phát hành theo nhóm sau khi lỗi dữ liệu, chuyển workspace hoặc gián đoạn vận hành.

> **Phạm vi:** Áp dụng cho **Bitbucket Cloud**, Git, Git LFS, REST API và các thành phần CI/CD liên quan. Không áp dụng nguyên xi cho Bitbucket Data Center. Các repository, workspace, UUID, branch, artifact, checksum và RPO/RTO trong ví dụ là dữ liệu minh họa. Chỉ chạy thao tác có ghi lên **repository/workspace test được phê duyệt**; không force-push, xóa dữ liệu hoặc khôi phục đè production trong bài thực hành.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **backup thành công**, **restore thành công**, **data completeness** và **service recovery**.
2. Xây dựng baseline dữ liệu trước khi backup hoặc chuyển workspace.
3. Kiểm tra Git mirror bằng refs, commit IDs, object integrity và file manifests.
4. Xác minh Git LFS objects đã được tải và phục hồi, không chỉ có pointer files.
5. Kiểm tra danh sách repository/project/PR/webhook/variables bằng REST API có pagination đầy đủ.
6. Phân biệt dữ liệu Git với PR history, permissions, branch restrictions, Pipelines, deployments, secrets, Packages và audit.
7. Đối chiếu source và destination bằng số lượng, UUID, hashes, trạng thái, timestamps và business rules.
8. Thiết kế positive/negative tests cho quyền Read/Write/Admin, protected branches, merge checks, webhook và pipeline.
9. Đo RPO/RTO thực tế và đánh giá các sai lệch ảnh hưởng tới người dùng/phát hành.
10. Lập biên bản nghiệm thu phục hồi với bằng chứng, ngoại lệ, người chịu trách nhiệm và quyết định go/no-go.

## 2. Các khái niệm phải phân biệt

| Khái niệm | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| **Backup** | Có bản sao dữ liệu tại thời điểm xác định không? | Snapshot ID, mirror, API export, checksum và timestamp. |
| **Restore** | Có đưa được bản sao vào môi trường mục tiêu không? | Repo/refs/objects/cấu hình đã tạo lại, log thao tác. |
| **Completeness** | Có đủ những thành phần thuộc phạm vi yêu cầu không? | Reconciliation matrix, count, IDs, manifest và danh sách ngoại lệ. |
| **Integrity** | Nội dung có bị hỏng hoặc thay đổi ngoài ý muốn không? | Git object checks, SHA/checksum, LFS validation. |
| **Consistency** | Những phần liên quan có cùng trạng thái logic không? | Branch/PR/build/artifact/permission đối chiếu. |
| **Recoverability** | Người dùng có thể tiếp tục công việc đúng chính sách không? | Clone, PR, review, CI, deploy test và quyền âm. |
| **Performance** | Phục hồi có đạt RTO và chịu được tải cần thiết không? | Thời gian, throughput, API latency, queue và error rate. |

**Backup không đồng nghĩa restore; restore không đồng nghĩa completeness; completeness không đồng nghĩa ứng dụng đã hoạt động an toàn.** Cần kiểm thử ở cả lớp dữ liệu và luồng nghiệp vụ.

### 2.1. Ví dụ

Nhóm Payments backup repository **payments-api**:
- Mirror clone chạy thành công.
- **git fsck** không báo lỗi.
- Branch **main** và tag **v2.4.0** có trong mirror.
- Nhưng file model lớn trong Git LFS chỉ còn pointer; binary không được tải.
- Repo mới thiếu branch restrictions và deployment variables.
- PR cũ không được đối chiếu đầy đủ, pipeline release không chạy được.

Kết quả này **đạt một phần kiểm tra Git core**, nhưng **không đạt nghiệm thu phục hồi dịch vụ**. Cần ghi từng phần pass/fail, không gộp thành một nhãn “backup OK”.

## 3. Xác định phạm vi dữ liệu và tiêu chí đầy đủ

~~~mermaid
flowchart TD
    W["Workspace / projects"]
    R["Repositories"]
    G["Git commits / branches / tags"]
    L["Git LFS objects"]
    P["PR / reviews / comments / tasks"]
    A["Access / groups / branch restrictions"]
    C["Pipelines / variables / deployments / runners"]
    I["Webhooks / OAuth / Jira / integrations"]
    K["Packages / Downloads / artifacts"]
    W --> R
    R --> G
    R --> L
    R --> P
    R --> A
    R --> C
    W --> I
    W --> K
~~~

| Lớp | Ví dụ | Cách kiểm tra |
| --- | --- | --- |
| Workspace/project | Workspace UUID, project key, privacy | Metadata/API/UI, danh mục project. |
| Git repository | Commit history, branch, tag, refs | Mirror, show-ref, fsck, hashes. |
| Git LFS | Binary được pointer tham chiếu | Fetch/push all LFS, checkout và checksum. |
| PR/review | PR state, approvals, comments, tasks | API/UI snapshot, số lượng theo state, export. |
| Access control | Users/groups, repo roles, branch restrictions | API/UI snapshot, test danh tính thật. |
| Pipelines | YAML, variables, deployments, schedules | Commit SHA, settings, secret references, run test. |
| Runners | Registration, labels, scope, host | Runner inventory, test queue và isolation. |
| Integrations | Webhooks, OAuth consumers, Jira links | Endpoint/event/owner, test event. |
| Packages | Docker/npm/Maven/NuGet/PyPI versions | Version/digest/checksum và quyền pull. |
| Downloads/wiki/attachments | Release files, docs, binary attachments | Inventory và checksum riêng. |
| Audit | Admin/config changes, security events | Export/log source và retention. |

**Không dùng số lượng repository làm đại diện cho toàn bộ workspace.** Một workspace có thể giữ hàng trăm repo nhưng thiếu project permissions, LFS, production variables hoặc integrations quan trọng.

### 3.1. Xác định in-scope và out-of-scope

Mỗi nhóm dữ liệu phải có:
- **In-scope:** bắt buộc phục hồi để tiếp tục vận hành hoặc tuân thủ.
- **Conditional:** chỉ phục hồi khi ứng dụng/team còn sử dụng.
- **Out-of-scope:** không cần phục hồi, có quyết định và owner chấp thuận.
- **Unknown:** chưa biết có tồn tại hay không; không được tự coi là out-of-scope.

Ví dụ:

| Đối tượng | Phạm vi | Lý do | Owner |
| --- | --- | --- | --- |
| payments-api Git refs | In-scope | Source của production | Payments |
| Git LFS model binaries | In-scope | Build cần model | ML Platform |
| PR comments 5 năm trước | Conditional | Compliance retention | Engineering Governance |
| Pipeline cache | Out-of-scope | Có thể tái tạo | CI Platform |
| Production deployment variables | In-scope | Release cần credential | Security/Platform |
| Webhook tới hệ thống cũ | Unknown | Chưa xác minh owner | Integrations |

Không loại dữ liệu chỉ vì khó export; hãy ghi rõ rủi ro và xin quyết định từ owner.

## 4. Baseline trước khi backup hoặc restore

Một phép kiểm thử chỉ có ý nghĩa nếu có **baseline** để so sánh. Baseline phải được chụp tại thời điểm rõ ràng, với cùng phạm vi và định nghĩa đếm.

### 4.1. Baseline cho workspace

Ghi nhận:
- Workspace slug/UUID, privacy, user-management model và organization link status.
- Project key/UUID và số lượng project.
- Repository UUID/slug, project, privacy, default branch, archived/disabled status.
- Số lượng branch/tag/ref và commit SHA của các nhánh quan trọng.
- PR counts theo trạng thái OPEN/MERGED/DECLINED, theo repository và khoảng thời gian.
- Users/groups và quyền Read/Write/Admin; direct grants và inherited/project grants nếu có.
- Branch restrictions, merge checks, default reviewers, merge strategies.
- Pipelines enabled, schedules, deployment environments, runner scopes/labels.
- Webhooks, OAuth consumers, Jira/Compass/Slack integration.
- Packages, version/tag/digest và Downloads liên quan.
- Git LFS usage và danh sách LFS objects cần thiết.

### 4.2. Baseline theo thời điểm

Mỗi snapshot cần:
- snapshot_id duy nhất.
- captured_at theo UTC và timezone rõ ràng.
- source_workspace_uuid và repository UUID.
- capture_started_at/capture_finished_at.
- API principal/credential alias đã dùng (không ghi secret).
- Phạm vi endpoint và filter/query.
- Số trang, số record, lỗi, retry và những mục không đọc được.
- Commit SHA/ref baseline cho repo đang có thay đổi.
- Người xác nhận và nơi lưu evidence.

Nếu snapshot nhiều giờ trong khi developer vẫn push/merge, dữ liệu có thể thay đổi giữa các lần đọc. Khi cần đối chiếu chính xác:
1. Chọn cửa sổ backup và thông báo freeze/change window nếu được phép.
2. Ghi commit/ref watermark ở đầu và cuối.
3. Hoặc thực hiện hai lượt đọc, đối chiếu thay đổi trong khoảng capture.
4. Ghi những đối tượng mới/đã đổi trong thời gian chụp.
5. Không tự loại chúng để làm số liệu khớp.

### 4.3. Chuẩn hóa danh tính đối tượng

Không chỉ đối chiếu tên hiển thị. Hãy dùng:
- UUID/ID do Bitbucket cung cấp nếu có.
- Workspace + repository slug kết hợp UUID.
- Commit hash cho Git.
- PR ID kèm repository UUID.
- Environment/runner/webhook identifier theo API/UI.
- Artifact digest hoặc checksum.

Khi transfer sang workspace mới, URL và workspace ID có thể đổi; hãy duy trì **mapping source ID → destination ID**, không ép ID mới phải bằng ID cũ.

## 5. Ma trận tiêu chí kiểm thử phục hồi

Trước khi bắt đầu, định nghĩa **tiêu chí đạt** cho từng loại dữ liệu.

| Miền dữ liệu | Kiểm tra số lượng | Kiểm tra nội dung | Kiểm tra chức năng |
| --- | --- | --- | --- |
| Projects/repos | Count và UUID/slug inventory | Privacy, project mapping | Mở đúng repo bằng owner |
| Git | Refs/commit counts | Object integrity, SHA, trees | Clone/fetch/checkout |
| LFS | OID count/size | SHA-256 object verify | Checkout binary thực |
| PR/review | Counts theo state | IDs, dates, comments/activities sample | Mở PR/đọc review context |
| Permissions | User/group/role counts | Direct/inherited grants | Positive/negative auth test |
| Branch policy | Rule count/pattern | Rule parameters/exceptions | Push/merge test bị chặn đúng |
| Pipelines | Config/variable/schedule count | YAML SHA, scopes, secret refs | Run test pipeline |
| Deployments | Environment count | Branch/permission/config | Deploy staging test |
| Runners | Active/registered counts | Labels, scope, version, owner | Job chạy đúng runner |
| Webhooks | Endpoint/event count | Event subscriptions/status | Test delivery/consumer |
| Packages | Version/tag count | Digest/checksum/metadata | Pull/install đúng version |
| Audit | Event count/range | Actor/time/action | Truy vấn evidence |

**Count match là điều kiện cần, không phải điều kiện đủ.** Hai hệ thống cùng có 20 repositories nhưng 2 repo bị tráo slug hoặc thiếu tag release vẫn là phục hồi sai.

## 6. Git mirror: kiểm tra refs, objects và nội dung

Atlassian hướng dẫn **git clone --mirror** để tạo bản sao Git chứa **lịch sử commit và các refs mở rộng được remote quảng bá**, ở dạng bare repository không có working directory.

### 6.1. Tạo mirror trên nguồn được phép

Ví dụ chỉ chạy trên repo test hoặc trong quy trình backup đã được phê duyệt:

~~~bash
git clone --mirror \
  git@bitbucket.org:acme-eng/payments-api.git \
  payments-api.git
~~~

Cập nhật mirror hiện có:

~~~bash
git -C payments-api.git remote update --prune
~~~

Tùy chọn **--prune** loại các refs đã bị xóa khỏi remote trong mirror theo mục đích đồng bộ. Nếu chính sách yêu cầu giữ **lịch sử refs đã xóa**, hãy giữ snapshot bất biến theo ngày riêng; đừng chỉ duy trì một mirror cập nhật đè liên tục.

### 6.2. Kiểm tra object integrity

~~~bash
git -C payments-api.git fsck --full --strict
~~~

Lệnh kiểm tra object graph và phát hiện lỗi integrity như object thiếu/hỏng hoặc cấu trúc không hợp lệ. Kết quả có thể báo dangling objects; không tự kết luận mọi dangling object đều là lỗi, nhưng cần ghi nhận và điều tra theo baseline, refs và chính sách garbage collection.

Kiểm tra refs:

~~~bash
git -C payments-api.git show-ref
git -C payments-api.git for-each-ref --format="%(refname) %(objectname)"
~~~

Tạo manifest cho refs quan trọng:

~~~bash
git -C payments-api.git rev-parse refs/heads/main
git -C payments-api.git rev-parse refs/tags/v2.4.0
~~~

Đối chiếu với source baseline đã chụp. Nếu tag là annotated tag, lưu cả object ID tag và peeled commit ID khi cần; không chỉ so tên tag.

### 6.3. So sánh refs nguồn và đích

Từ nguồn, lấy refs quảng bá:

~~~bash
git ls-remote --heads --tags \
  git@bitbucket.org:acme-eng/payments-api.git
~~~

Từ mirror, liệt kê:

~~~bash
git -C payments-api.git show-ref
~~~

Chuẩn hóa kết quả thành manifest đã sort, đối chiếu:
- Tất cả branch trong phạm vi cần giữ.
- Tags và commit/object ID.
- Default branch và branch protection (cấu hình riêng, không nằm trong Git refs).
- Các refs đặc biệt/extended refs theo phạm vi backup.
- Branch vừa tạo/xóa trong thời gian snapshot.

Không yêu cầu source/destination phải giống **mọi ref tạm** nếu chính sách chỉ phục hồi refs đã công bố. Hãy định nghĩa rõ scope và lý do loại trừ.

### 6.4. Kiểm tra file content và checkout

Trên bản clone test:

~~~bash
git clone payments-api.git payments-api-restore-test
git -C payments-api-restore-test checkout main
git -C payments-api-restore-test status --short
git -C payments-api-restore-test rev-parse HEAD
~~~

Kiểm tra:
- Checkout đúng commit SHA theo baseline.
- Không có file bị thiếu/không đọc được.
- Build/test smoke test chạy được trong môi trường test.
- Submodules trỏ đến repo còn tồn tại và credential có quyền.
- Git attributes, symlinks, executable bit và line endings được giữ theo yêu cầu.
- File lớn dùng LFS không bị nhầm với nội dung binary thật.

**Không chạy build scripts từ repository chưa được tin cậy trên runner có secret production.**

Nguồn: [Atlassian — Backup Bitbucket Cloud Git repositories](https://support.atlassian.com/bitbucket-cloud/kb/backup-git-repositories/).

## 7. Git LFS: xác minh binary chứ không chỉ pointer

Git LFS thay file lớn bằng **pointer text file** trong Git, còn binary thật lưu trong LFS object storage. Vì vậy Git mirror/commit hash có thể hoàn toàn đúng nhưng dữ liệu binary vẫn thiếu.

### 7.1. Inventory LFS

Trong working clone test:

~~~bash
git lfs ls-files --all --long
~~~

Ghi nhận:
- Đường dẫn file.
- LFS object ID (OID, thường dựa trên SHA-256).
- Kích thước.
- Commit/branch/tag tham chiếu.
- Tổng số objects và tổng bytes theo phạm vi.
- Những file cần cho build/test/release hiện tại.

### 7.2. Fetch và kiểm tra LFS objects

~~~bash
git lfs fetch --all origin
git lfs fsck
~~~

- fetch --all lấy LFS objects được tham chiếu bởi refs mà client fetch theo hỗ trợ.
- fsck kiểm tra object đã tải và pointer/content liên quan.
- Không chỉ chạy trên HEAD của main nếu production cần assets ở release tags hoặc branches cũ.
- Xác minh đúng Git LFS version và cấu hình endpoint/auth trước khi đánh giá lỗi.

### 7.3. Giới hạn transfer repository có LFS

Tài liệu Atlassian hiện nêu **repository có Git LFS files không thể transfer trực tiếp** trong Bitbucket Cloud vì owner mới không tự có quyền truy cập LFS files, làm hỏng các references. Workaround được hướng dẫn là clone, fetch tất cả LFS objects, tạo repo mới, push Git refs và push LFS objects riêng:

~~~bash
# Thực hiện trong working clone LFS đã được xác minh.
git lfs fetch --all origin

# Repo đích phải được tạo trước và có quyền truy cập.
git remote add new-origin git@bitbucket.org:acme-eng/payments-api-restore.git

# Đẩy refs Git và LFS objects riêng biệt.
git push -u new-origin --all
git lfs push --all new-origin
~~~

**Giới hạn của workaround:** Git history và LFS files được copy, nhưng metadata như issues/PR không được copy theo cách này; users và access permissions phải thiết lập lại. Không dùng workaround này rồi báo cáo rằng toàn bộ repository application state đã được chuyển.

### 7.4. Tiêu chí đạt LFS

- Số OID và kích thước objects trong scope khớp baseline.
- Mọi OID quan trọng đều tải được.
- Hash của binary đã materialize khớp OID/checksum kỳ vọng.
- Checkout đúng commit tạo file thật, không chỉ pointer.
- Build/test liên quan LFS chạy được.
- Không còn URL/auth endpoint trỏ về workspace cũ.
- Những objects không thể lấy được được ghi là **FAIL/EXCEPTION**, có owner và quyết định.

Nguồn: [Atlassian — Git LFS limitations](https://support.atlassian.com/bitbucket-cloud/docs/current-limitations-for-git-lfs-with-bitbucket/); [Use Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/).

## 8. Xác nhận tính đầy đủ của REST API export

Bitbucket Cloud REST API 2.0 dùng pagination cho nhiều collection như workspaces, projects, repositories, refs, PRs, webhooks và các tài nguyên khác.

### 8.1. Quy tắc pagination

Response collection có thể chứa:

~~~json
{
  "pagelen": 50,
  "values": [
    {"slug": "payments-api"},
    {"slug": "billing-web"}
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/acme-eng?page=2"
}
~~~

Đây là ví dụ cấu trúc minh họa. Quy tắc:
1. Lưu values của trang hiện tại.
2. Nếu response có next, gọi **đúng URL next** do server trả.
3. Tiếp tục đến khi không còn next.
4. Không tự dựng page=2, page=3; có collection dùng iterator với next URL không thể đoán.
5. size có thể không xuất hiện; không dùng nó làm điều kiện duy nhất xác định đã lấy đủ dữ liệu.
6. Ghi số trang, số record, thời điểm và lỗi/retry.
7. Kiểm tra các record trùng lặp hoặc thiếu theo ID/UUID sau khi ghép trang.

### 8.2. Pseudocode kiểm tra completeness

~~~python
# Pseudocode: minh họa logic, không phải script chạy production.
url = first_page_url
records = []
seen_ids = set()
pages = 0

while url is not None:
    response = GET(url, auth=read_only_credential)
    assert response.status == 200

    page_values = response.json["values"]
    pages += 1

    for item in page_values:
        assert item["uuid"] not in seen_ids
        seen_ids.add(item["uuid"])
        records.append(item)

    url = response.json.get("next")

write_snapshot(
    records=records,
    page_count=pages,
    record_count=len(records),
    captured_at=utc_now()
)
~~~

Trong triển khai thật:
- Chỉ theo next URL thuộc API host được cho phép.
- Thêm timeout, retry giới hạn, exponential backoff/jitter cho 429/5xx.
- Dừng và đánh dấu **INCOMPLETE** nếu trang giữa bị lỗi; không xuất snapshot một phần như snapshot hoàn chỉnh.
- Lưu error list và checkpoint để tiếp tục có kiểm soát.
- Không ghi token, Authorization header hoặc payload nhạy cảm vào log.
- Xác minh scope/permissions đủ cho endpoint; một response 403 không được coi là collection rỗng.

### 8.3. Count reconciliation

Sau khi export:
- So sánh count theo từng collection với UI/owner report hoặc nguồn độc lập.
- Đối chiếu UUID/ID, không chỉ display name.
- Phát hiện record trùng, orphan và liên kết tới repo/project không tồn tại.
- Phân biệt not found, permission denied, not in scope và empty collection.
- Ghi những endpoint không thể export và phương pháp kiểm chứng thay thế.

**Pagination hoàn tất chỉ chứng minh đã duyệt hết các trang API trong phạm vi response đó**, không chứng minh API trả về mọi loại dữ liệu workspace hay lịch sử mà tổ chức muốn giữ.

Nguồn: [Atlassian Developer — Bitbucket REST API pagination](https://developer.atlassian.com/cloud/bitbucket/rest/intro/#pagination).

## 9. PR, review và dữ liệu nghiệp vụ

### 9.1. PR không phải Git object

Một PR gắn với:
- Source/destination repository và branch.
- Commit hashes tại thời điểm mở/cập nhật.
- Author, reviewers, approvals và trạng thái.
- Comments, inline discussions, tasks.
- Build statuses, merge strategy và merge commit.
- Thời gian tạo/cập nhật/merge/decline.
- Jira issue links và webhook activity.

Git mirror giữ commits/refs nhưng **không đại diện toàn bộ PR discussions, approvals và UI history**.

### 9.2. Kiểm tra PR counts và trạng thái

Tạo baseline theo:
- OPEN, MERGED, DECLINED và các trạng thái API hỗ trợ.
- Repository UUID, PR ID.
- Khoảng thời gian tạo/merge.
- Author, source/destination branch.
- Merge commit SHA.
- Số comments/activities theo phạm vi endpoint.
- Những PR quan trọng liên quan release/security incident.

Không chỉ export PR OPEN mặc định rồi báo đã giữ mọi PR.

### 9.3. Giới hạn của dữ liệu PR sau migration

- REST API có thể cung cấp metadata/activities/comments theo scope và permissions.
- Export JSON không có nghĩa import sang workspace mới sẽ tái tạo nguyên vẹn PR UI, approvals hoặc mọi liên kết.
- Repository transfer có thể giữ những dữ liệu được tài liệu hỗ trợ, nhưng không giả định mọi PR discussion/metadata đều có thể khôi phục giống hệt.
- Workaround Git + LFS push không copy issues/PR metadata.
- Không tự tạo approvals/comments giả để làm bản phục hồi có vẻ đầy đủ.

Nếu cần lưu evidence lịch sử review, giữ export bất biến và ghi rõ **historical evidence**, không trình bày như trạng thái PR đang hoạt động.

### 9.4. PR acceptance tests

1. Mở PR test từ feature branch vào main.
2. Kiểm tra title, description, source/destination, commit SHA.
3. Xác minh reviewer defaults và quyền đọc diff.
4. Thử PR thiếu approval; xác nhận behavior theo merge policy/plan.
5. Thử build failure; xác nhận merge check nếu được cấu hình cưỡng chế.
6. Đọc comments/tasks của PR test và đối chiếu snapshot.
7. Merge PR test sau approval theo quy trình; xác nhận merge commit và branch target.
8. Ghi evidence, không sử dụng PR production để thử phá chính sách.

## 10. Quyền và policy: xác nhận behavior bằng test

Số lượng users/groups trong export không chứng minh quyền đúng. Cần đối chiếu:
- Workspace/project/repository roles.
- Direct grants và group grants.
- Access groups bị thay đổi khi repository transfer.
- Branch restrictions theo pattern.
- Merge checks và enforcement theo plan.
- Access keys, SSH keys, resource access tokens và expiry.
- Workspace privacy, forking policy, IP/2SV controls.
- Deployment permissions và release approvers.

### 10.1. Ma trận positive/negative tests

| Actor | Thao tác | Kết quả kỳ vọng |
| --- | --- | --- |
| Repo Read | Clone và fetch | Thành công |
| Repo Read | Push branch | Bị từ chối |
| Repo Write | Push feature branch | Thành công nếu branch rules cho phép |
| Repo Write | Sửa repository permissions | Bị từ chối nếu thiếu Admin |
| User không có repo access | Clone private repo | Bị từ chối |
| Developer | Push trực tiếp protected main | Bị chặn theo branch restrictions |
| Developer | Merge PR thiếu approval | Bị chặn nếu policy cưỡng chế |
| Developer | Merge PR build failed | Bị chặn nếu check được enforce |
| Release approver | Chấp thuận deployment test | Thành công theo permission |
| User không có deployment access | Trigger production | Bị từ chối |

**Không suy ra quyền từ tên group hoặc role trong file export.** Thử bằng danh tính test thật và lưu kết quả HTTP/CLI/UI đã khử thông tin nhạy cảm.

## 11. Pipelines, variables, deployments và runner

### 11.1. YAML chỉ là một phần dữ liệu

bitbucket-pipelines.yml có thể nằm trong Git, nhưng pipeline thực sự còn phụ thuộc:
- Pipeline enable/disable settings.
- Workspace/repository/deployment variables.
- Deployment environments, branch restrictions và permissions.
- Schedules, custom pipelines, build artifacts, caches.
- Runner registrations, labels, scope, host, runtime version.
- Cloud IAM role, OIDC trust policy, network routes và external secrets.
- Registry credentials, signing keys, release artifacts và webhook.
- Build minutes/concurrency/runner capacity theo plan.

### 11.2. Deployment variables và secured secrets

Tài liệu Cloud-to-Cloud migration của Atlassian nêu **deployment variables hiện không được transfer** theo quy trình đó; cần ghi nhận và tạo lại ở workspace đích. Những variable đã được mask/secured **không nên được xem là dữ liệu có thể export plaintext**.

Inventory chỉ ghi:
- Key/name, scope và secured flag.
- Environment dùng biến.
- Purpose, owner, expiry/rotation.
- Secret manager reference.
- Quy trình tái cấp và test.

Không ghi secret value vào backup manifest, log hoặc tài liệu học.

### 11.3. Runner validation

- Runner có tồn tại và online không?
- Đúng workspace/repository scope và labels?
- Host/OS/runtime version được hỗ trợ?
- Có đủ network/DNS/firewall access?
- Docker daemon/service và resource capacity có hoạt động?
- Runner có đang nằm trong trust zone đúng?
- Job test chạy đúng runner, không vô tình dùng runner production cho untrusted PR?

Nếu runner registration/token phải tạo lại, dùng luồng registration hiện hành và owner được ủy quyền. Không copy credential runner cũ vào tài liệu hoặc kho backup.

### 11.4. Kiểm tra Pipeline end-to-end

1. Chạy validation step chỉ đọc trên branch test.
2. Kiểm tra dependency resolution và cache miss behavior.
3. Chạy unit/integration test bằng dữ liệu giả lập.
4. Xác minh build artifact đúng commit SHA.
5. Kiểm tra deployment environment/permissions.
6. Chạy deployment tới staging/test target.
7. Kiểm tra health endpoint, logs và rollback.
8. Chỉ kiểm tra production bằng health/read-only verification được phê duyệt.

## 12. Webhooks, OAuth, Jira và external integrations

Mỗi integration cần kiểm tra **hai đầu**: cấu hình Bitbucket và endpoint/ứng dụng nhận sự kiện.

### 12.1. Webhooks

Đối chiếu:
- Workspace/repository scope.
- Hook ID, endpoint alias, event types.
- Active/disabled status.
- Secret reference và cách xác minh chữ ký/nguồn.
- TLS certificate, DNS, allowlist, retry/timeout.
- Owner và consumer system.
- Event delivery ID và idempotency behavior.

Kiểm thử bằng PR/push event trên repo test. Xác nhận:
- Event đến đúng endpoint.
- Receiver xác thực nguồn.
- Xử lý duplicate event không tạo duplicate action.
- Lỗi endpoint có retry/backoff theo thiết kế.
- Payload/log không lộ token hoặc secret.

### 12.2. OAuth/Jira/ứng dụng khác

Kiểm tra:
- OAuth consumer name, owner, client ID, callback URL, scopes.
- Secret reference và cách rotate.
- Người dùng đã cấp App authorization khi cần 3LO.
- Jira workspace/site/project mapping, issue keys và workflow automation.
- API token/access token có owner, scope, expiry và trạng thái.
- Khi restore/migration, cần re-authorize hoặc tạo credential mới không.

Không giả định việc restore repository sẽ tái tạo token, grants, OAuth secrets hoặc Jira automation.

## 13. Packages, Downloads và artifact releases

### 13.1. Packages registry

Với từng package:
- Registry type: container, npm, Maven, NuGet, PyPI.
- Workspace namespace và repository liên kết.
- Package name, visibility Private/Internal, roles.
- Version/tag list, digest/checksum, publish timestamp.
- Source commit SHA và pipeline ID.
- Immutable tag rules cho container nếu dùng.
- Registry retention/quota và phương án replicate/export.

### 13.2. Artifact validation

Với container:
- Pull đúng image digest, không chỉ tag.
- So digest với release manifest.
- Scan/verify signature nếu quy trình yêu cầu.
- Chạy smoke test trong staging.

Với package:
- Tải đúng version.
- Kiểm tra checksum và metadata.
- Cài dependency trong build test.
- Xác minh không có secret/file không được phép trong package.

Với Downloads:
- Inventory file name, size, version, checksum và owner.
- Kiểm tra link download và quyền truy cập.
- Không coi Downloads là Git history.

## 14. So sánh dữ liệu bằng checksum và manifest

### 14.1. Khi nào dùng checksum?

Checksum hữu ích cho:
- Backup archive.
- Git LFS objects.
- Binary Downloads.
- Release artifacts/container layers nếu có digest.
- Snapshot JSON/CSV export.
- File manifests được xuất từ checkout commit cố định.

Checksum **không** chứng minh dữ liệu có đủ đối tượng; một archive thiếu 3 file vẫn có checksum hợp lệ. Cần kết hợp **manifest + checksum + expected inventory**.

### 14.2. Tạo SHA-256 cho file backup

Trên Windows PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\payments-api-backup.tar
~~~

Trên Linux/macOS:

~~~bash
sha256sum payments-api-backup.tar
~~~

Lưu:
- File name/path tương đối.
- Size bytes.
- SHA-256.
- Created time UTC.
- Snapshot ID.
- Source repo/commit.
- Tool/version.
- Operator/job ID.

Không ghi đường dẫn chứa tên user cá nhân hoặc thông tin nhạy cảm nếu inventory có quyền đọc rộng.

### 14.3. File manifest từ Git checkout

Sau khi checkout đúng commit SHA:

~~~bash
git -C payments-api-restore-test rev-parse HEAD
git -C payments-api-restore-test ls-tree -r --full-tree HEAD
~~~

Có thể tạo manifest gồm path, mode, blob object ID, size và checksum của binary materialized (đặc biệt LFS). Khi so sánh:
- Normalize path separator.
- Không bỏ qua symlink/executable bit.
- Xác định file sinh ra trong build có thuộc baseline không.
- Phân biệt line ending transformations với nội dung thay đổi.
- Lọc secret/private data trước khi lưu manifest rộng quyền.

### 14.4. So sánh release artifacts

Ví dụ record:

~~~json
{
  "repository": "payments-api",
  "commit": "abc123-placeholder",
  "pipeline_id": "pipeline-test-1042",
  "package": "crg.apkg.io/acme-eng/payments-api",
  "tag": "2.4.0",
  "digest": "sha256:example-digest",
  "artifact_checksum": "sha256:example-file-checksum",
  "verified_at": "2026-12-15T00:00:00Z"
}
~~~

Đây là schema minh họa của nhóm vận hành, không phải response Bitbucket. Digest/checksum thực phải được đọc từ registry/build system và kiểm tra độc lập.

## 15. Đo hiệu năng và độ ổn định trong quá trình restore

Một hệ thống có đủ dữ liệu nhưng restore mất quá lâu hoặc không chịu được tải vẫn chưa đáp ứng yêu cầu phục hồi.

### 15.1. Chỉ số nên thu thập

| Chỉ số | Ý nghĩa |
| --- | --- |
| Backup duration | Thời gian hoàn thành snapshot/mirror. |
| Restore duration | Thời gian đưa dữ liệu vào đích. |
| RPO achieved | Thời điểm dữ liệu mới nhất có thể khôi phục so với sự cố. |
| RTO achieved | Thời gian từ kích hoạt DR tới khi chức năng thiết yếu hoạt động. |
| Git clone/fetch time | Người dùng lấy source được nhanh đến mức nào. |
| LFS fetch throughput | Tải binary lớn có đáp ứng nhu cầu không. |
| API export throughput | Số record/phút, pagination, retry và lỗi. |
| Pipeline queue/start time | Runner/capacity có đáp ứng không. |
| CI duration | Build/test sau restore có chậm bất thường không. |
| Error rate | 401/403/404/429/5xx, LFS failure, timeout. |
| Artifact pull time | Consumer có tải được release đúng version không. |

### 15.2. RPO và RTO

- **RPO**: mức mất dữ liệu theo thời gian được chấp nhận.
- **RTO**: thời gian mục tiêu để khôi phục dịch vụ cần thiết.

Ví dụ nội bộ (chỉ minh họa, không phải cam kết Atlassian):

| Tài sản | RPO | RTO | Cách đo |
| --- | --- | --- | --- |
| Repo source chính | 4 giờ | 8 giờ | Commit SHA mới nhất trong mirror/restore |
| Branch/merge policy | Sau mỗi lần thay đổi được duyệt | Trước khi mở merge | Rule diff và negative PR test |
| LFS release assets | 24 giờ | 12 giờ | OID/checksum + checkout |
| Production deployment config | Theo thay đổi | 12 giờ | Secret refs và staging deployment test |
| PR audit evidence | Theo retention policy | Theo compliance requirement | API snapshot/export availability |
| Dev runner | Có thể tái tạo | 48 giờ | Runner registration + test job |

**Đo thực tế:** ghi thời điểm bắt đầu sự cố giả lập, thời điểm snapshot gần nhất, thời điểm restore hoàn tất, thời điểm test nghiệp vụ đầu tiên pass. Không lấy thời gian chạy script đơn lẻ làm RTO nếu còn phải cấu hình quyền và kiểm tra CI.

## 16. Tính nhất quán khi dữ liệu thay đổi trong lúc backup

Một workspace hoạt động liên tục có thể thay đổi giữa các lần export:
- Repo có commit mới sau khi mirror.
- PR chuyển OPEN → MERGED trong lúc API đang phân trang.
- User được thêm/xóa khỏi group.
- Deployment variable được rotate.
- Webhook event được cập nhật.
- Package tag đổi digest.

### 16.1. Chiến lược snapshot

**Phương án A — Change freeze có kiểm soát**
1. Thông báo thời gian freeze.
2. Dừng các thao tác write có thể ảnh hưởng baseline.
3. Ghi commit/ref watermark.
4. Chụp Git và metadata.
5. Ghi timestamp hoàn tất.
6. Mở freeze sau xác nhận.

**Phương án B — Snapshot online có đối chiếu**
1. Chụp timestamp bắt đầu.
2. Lấy dữ liệu nhiều lần hoặc đọc audit/events trong khoảng chụp.
3. Ghi watermark trước/sau.
4. Xác định đối tượng thay đổi trong capture window.
5. Chạy incremental capture/đối chiếu cho phần thay đổi.
6. Ghi rõ giới hạn consistency của từng nguồn.

Không giả định REST API collection là transaction snapshot nhất quán trên mọi endpoint. Nếu API không bảo đảm point-in-time, phải có bước reconciliation bổ sung.

### 16.2. Đối chiếu event giữa nguồn và đích

Ví dụ một PR merge trong lúc export:
- API trang đầu được đọc trước merge.
- PR chuyển state.
- Trang sau được đọc sau merge.
- Snapshot có thể chứa trạng thái khác thời điểm giữa các trang.

Cách xử lý:
- Lưu snapshot timestamp và PR ID/state.
- Lấy lại các record thay đổi trong window.
- Đối chiếu merge commit SHA.
- Không tính một PR ở hai state như hai PR khác nhau.
- Giữ audit evidence cho trường hợp không thể tái tạo chính xác historical view.

## 17. Kiểm thử transfer repository và workspace migration

### 17.1. Repository ownership transfer

Tài liệu Atlassian cho biết repository transfer:
- Chuyển repository sang owner/workspace mới sau khi destination chấp nhận.
- Giữ commit history, issue tracker và wiki theo phạm vi tài liệu.
- Cập nhật repository URL trên server.
- **Mất access groups cũ** và không tự inherit default access groups của destination; phải cấu hình lại quyền.

Do đó sau transfer cần kiểm tra:
1. Repo xuất hiện trong workspace/project đích.
2. Repo slug/URL và clone remotes được cập nhật.
3. Commit refs, tags và default branch đúng.
4. User/group access được cấp lại đúng; không còn group cũ ngoài ý muốn.
5. Project-level branch restrictions, merge strategies, reviewers và access keys được đối chiếu.
6. LFS limitations: repo có LFS files hiện không thể transfer trực tiếp theo tài liệu.
7. PR/issues/wiki/attachments và những metadata cần giữ được đối chiếu theo từng chức năng, không suy ra chỉ từ commit history.

### 17.2. Workspace-to-workspace migration

Atlassian migration guide nêu những việc cần thực hiện sau khi tạo workspace đích:
- Tạo lại projects.
- Transfer repos và accept transfer.
- Tạo groups/users và cấp access.
- Tạo lại deployment variables.
- Cấu hình project settings: access keys, branch restrictions, branching model, merge strategies, default reviewers.
- Cấu hình workspace privacy/forking/access controls, SSH keys, runners và workspace variables.
- Cập nhật remote URLs do workspace ID có thể khác.

### 17.3. Migration acceptance checklist

| Kiểm tra | Bằng chứng |
| --- | --- |
| Project structure | Project keys/UUID mapping và repo membership |
| Repo transfer | Owner accepted, destination URL |
| Git history | Refs, commit SHAs, fsck |
| Access groups | Positive/negative permission tests |
| Deployment variables | Secret references, recreate logs, health checks |
| Branch restrictions | Config diff và push/merge negative tests |
| Default reviewers/merge strategy | UI/API snapshot và PR test |
| Runners/SSH keys | Re-register/reissue và test job |
| LFS | OID/size/checksum và checkout |
| Packages | Version/digest pull test |
| Webhooks/OAuth | Endpoint/event/authorization test |
| Local remotes | git remote -v đã cập nhật |
| Audit | Change ticket, actor, timestamps, signoff |

Nguồn: [Migrate a Bitbucket Cloud workspace to another workspace](https://support.atlassian.com/bitbucket-cloud/kb/how-to-migrate-a-bitbucket-cloud-workspace-to-another-workspace/); [Transfer repository ownership](https://support.atlassian.com/bitbucket-cloud/docs/transfer-repository-ownership/).

## 18. Atlassian Cloud snapshot và trách nhiệm backup của nhóm

Theo bài hướng dẫn Atlassian cập nhật **09/11/2026**:
- Atlassian thực hiện **hourly snapshot backups** của repositories và lưu tại AWS.
- Support có thể khôi phục **core repository content trong cửa sổ 7 ngày** tính từ thời điểm mất dữ liệu, theo policy được công bố.
- Atlassian hướng dẫn khách hàng tự backup từng repo bằng **git clone --mirror**.

Điều này **không có nghĩa Atlassian đang cung cấp cho khách hàng một bản export đầy đủ mọi workspace data**. Không suy ra snapshot core repository bao gồm:
- Tất cả PR discussion/approval metadata.
- Workspace/project/repository permissions.
- Branch restrictions/merge checks.
- Pipeline/deployment variables và plaintext secrets.
- Webhooks/OAuth consumer secrets.
- Runner host/config và cloud IAM.
- Packages/Downloads/wiki/attachments ngoài phạm vi tài liệu snapshot.
- Các hệ thống ngoài Bitbucket như Jira, registry, cloud database.

Khi có corruption hoặc data loss:
1. Giữ nguyên hiện trạng, dừng hành động có thể ghi đè.
2. Xác định repository, thời điểm và phạm vi lỗi.
3. Nếu trong cửa sổ hỗ trợ, mở Atlassian Support ticket sớm; đừng chờ quá 7 ngày.
4. Đối chiếu snapshot/mirror độc lập và RPO nội bộ.
5. Chỉ restore vào đích đã xác nhận, có approval và rollback.
6. Kiểm thử integrity/completeness trước khi mở lại quyền ghi.

Nguồn: [Atlassian — Backup Bitbucket Cloud Git repositories](https://support.atlassian.com/bitbucket-cloud/kb/backup-git-repositories/).

## 19. Ma trận kiểm thử phục hồi end-to-end

Dùng repository/workspace test được phê duyệt, dữ liệu giả lập và runner không có quyền production.

| ID | Phép thử | Kết quả mong đợi | Bằng chứng |
| --- | --- | --- | --- |
| **T01** | Đếm projects/repos so baseline | Count và UUID mapping khớp hoặc exception được giải thích | Inventory diff |
| **T02** | REST pagination đến hết next | Không bỏ trang, không duplicate IDs | Page count, record count |
| **T03** | Git mirror refs | Branch/tag/commit SHA trong scope khớp | show-ref manifest |
| **T04** | git fsck --full --strict | Không có lỗi object không giải thích được | Log đã lưu |
| **T05** | Checkout commit quan trọng | Working tree đúng commit, build smoke test pass | Commit SHA, test result |
| **T06** | Git LFS fetch/check | OID và binary materialized khớp | LFS list/checksum |
| **T07** | PR state/metadata sample | PR IDs/states/comments trong scope đối chiếu | PR export diff |
| **T08** | User Read clone | Thành công đúng repo | Test actor, timestamp |
| **T09** | User Read push | Bị từ chối | CLI/API status |
| **T10** | User Write push feature | Thành công theo policy | Commit/ref |
| **T11** | Push protected main | Bị chặn theo branch rule | Denial evidence |
| **T12** | PR thiếu approval/build | Không merge nếu enforcement được cấu hình | PR test record |
| **T13** | Webhook event | Receiver xác minh và xử lý đúng | Delivery ID, consumer log |
| **T14** | Pipeline test | Đúng runner, variables và artifact | Run ID, artifact checksum |
| **T15** | Deployment staging | Health check pass, không dùng production secret | Deployment ID |
| **T16** | Production variable chưa provision | Fail-safe, không deploy giả thành công | Pipeline failure evidence |
| **T17** | Package pull | Đúng version/digest/checksum | Registry metadata |
| **T18** | Repo transfer access groups | Groups cũ không được mặc định còn; quyền mới đúng | ACL diff |
| **T19** | Workspace migration settings | Branch/merge/runner/variables được tái tạo | Config diff |
| **T20** | RPO/RTO measurement | Nằm trong mục tiêu hoặc gap có owner | Timeline |
| **T21** | Backup archive checksum | SHA-256 sau copy không đổi | Checksum manifest |
| **T22** | Negative access ngoài phạm vi | Không đọc/ghi tài nguyên ngoài quyền | Denial evidence |

**Không dùng production để thực hiện T09/T11/T12/T16.** Những ca từ chối quyền phải chạy trên repository test; không force-push hoặc cố ý làm hỏng dữ liệu thật.

## 20. Quy trình diễn tập phục hồi

### 20.1. Chuẩn bị

1. Chọn workspace/repository test do owner phê duyệt.
2. Tạo baseline có snapshot ID, thời điểm và inventory.
3. Tạo Git mirror và bản LFS backup trong kho được duyệt.
4. Lưu API exports đã phân trang.
5. Lưu configuration manifests, secret references và runbooks.
6. Xác định RPO/RTO và acceptance criteria.
7. Cấp credentials test read-only, tách khỏi production.
8. Chuẩn bị người quan sát và incident/change ticket.

### 20.2. Thực hiện restore

1. Tạo workspace/repository đích test.
2. Restore Git refs và verify object integrity.
3. Restore LFS objects và verify binary content.
4. Tạo lại projects, access groups và repository permissions.
5. Tạo branch restrictions/merge checks.
6. Tạo lại pipeline variables từ secret manager; không nhập secret vào tài liệu.
7. Re-register runner và integrations test.
8. Khôi phục packages/artifacts theo digest đã kiểm tra.
9. Chạy ma trận T01–T22 trong phạm vi phù hợp.
10. Ghi thời gian từng bước và mọi sai lệch.

### 20.3. Đánh giá và kết thúc

- Tính tỷ lệ record/refs/objects được khôi phục so với baseline.
- Ghi lỗi toàn vẹn, lỗi thiếu dữ liệu và sai quyền.
- Phân biệt **critical failure** với **minor metadata gap**.
- Đánh giá RPO/RTO thực tế.
- Có owner và deadline cho từng gap.
- Security/Platform/Repository owner ký nghiệm thu.
- Chỉ mở ghi/merge/deploy theo quyết định go/no-go.
- Đặt ngày diễn tập lại và cập nhật runbook.

## 21. Phân loại sai lệch và quyết định nghiệm thu

| Mức | Ví dụ | Quyết định |
| --- | --- | --- |
| **Critical** | Mất commit release, LFS model production, production branch rule, credential/permission quá rộng | **No-go**; khắc phục và test lại |
| **High** | Thiếu deployment variable, runner cần thiết, webhook release hoặc package digest | No-go cho luồng phụ thuộc; có thể mở phần không bị ảnh hưởng theo phê duyệt |
| **Medium** | Thiếu một số PR comments cũ nhưng có evidence lưu trữ khác | Owner/compliance đánh giá; ghi exception |
| **Low** | Cache/build artifact có thể tái tạo | Có thể chấp nhận nếu rebuild và RTO đạt |
| **Unknown** | Chưa biết phạm vi LFS/PR/secret/permission | Không tự coi là pass; bổ sung khảo sát |

### 21.1. Tiêu chí nghiệm thu tối thiểu

Một recovery test chỉ được đánh dấu **PASS** khi:
- Phạm vi được định nghĩa và có baseline.
- Tất cả in-scope critical assets được đối chiếu.
- Không có lỗi integrity chưa giải thích.
- Missing data/permissions/settings được ghi rõ.
- Các positive và negative access tests đạt.
- Branch/merge/CI/deployment controls được kiểm tra.
- RPO/RTO đo được và đạt hoặc ngoại lệ được owner chấp thuận.
- Evidence có thể tái kiểm tra và không chứa secret.
- Có signoff của owner và người có thẩm quyền.

**Không dùng tỷ lệ phần trăm tổng hợp để che mất một dữ liệu P0 bị thiếu.** Nếu 99.9% objects có nhưng thiếu tag release production hoặc branch protection, phục hồi có thể vẫn không đạt.

## 22. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Mirror clone xong nhưng thiếu branch | Snapshot khác thời điểm hoặc refs không được quảng bá/định nghĩa trong scope | So ls-remote, show-ref, baseline refs |
| git fsck báo lỗi object | Backup thiếu/corrupt hoặc repository có issue | Lặp lại trên bản sao khác, so snapshot và mở Support case |
| git fsck báo dangling objects | Object không còn reachable từ refs | Đánh giá theo policy; không mặc định corruption |
| Commit SHA đúng nhưng checkout thiếu binary | Git LFS object không được backup | git lfs ls-files --all, fetch/check và checksum |
| LFS transfer không hoạt động | Bitbucket Cloud chặn transfer repo có LFS | Dùng workaround clone/fetch/push LFS theo docs |
| API export chỉ có 100 record | Chưa theo next pagination | Lặp tới khi không còn next |
| Count API khác UI | Permission/filter/state/pagination khác nhau hoặc snapshot drift | Chuẩn hóa scope, timestamp, query và account |
| API 403 | Credential thiếu scope/quyền | Kiểm tra actor và endpoint scopes |
| API 429 | Rate limit | Backoff/jitter, checkpoint, giảm concurrency |
| PR counts khớp nhưng comments thiếu | Chỉ export PR collection, không lấy activities/comments | Lấy endpoint liên quan và ghi giới hạn |
| Repo mới có code nhưng developer không clone | Access groups không chuyển/permissions thiếu | Cấp lại nhóm/quyền và negative/positive tests |
| Pipeline YAML còn mà deploy không chạy | Missing vars, runner, environment hoặc IAM | Recreate config/secret references và test staging |
| Secret trong UI không copy được | Secured variable không export plaintext | Reissue từ secret manager |
| Webhook tồn tại nhưng event không tới | Endpoint, secret, TLS, allowlist hoặc event config sai | Test delivery và kiểm tra receiver |
| Artifact pull sai digest | Tag mutable hoặc package không được replicate đúng | Pull theo digest và so release manifest |
| RTO vượt mục tiêu | Export/restore chậm, LFS lớn, runner/permissions chưa chuẩn bị | Đo từng bước, tối ưu và diễn tập lại |
| Test pass nhưng production vẫn lỗi | Môi trường test không đại diện hoặc external dependencies khác | So sánh environment/identity/network và acceptance scope |
| Backup script chỉ lấy một phần repository | Không xử lý API pagination hoặc thiếu quyền | Kiểm tra page log, scope và inventory đối chiếu |

## 23. Bài tập thực hành: phục hồi Payments API

### 23.1. Bối cảnh

Workspace **acme-eng** có repository **payments-api**:
- Branch chính **main** và release tags **v2.3.0**, **v2.4.0**.
- Dùng Git LFS cho file model lớn.
- PR bắt buộc review và build pass.
- Bitbucket Pipelines dùng deployment environment **staging** và **production**.
- Self-hosted Linux Docker runner phục vụ integration tests.
- Webhook gửi PR events tới Jira và dashboard.
- Docker package **crg.apkg.io/acme-eng/payments-api** có các version đã phát hành.

Nhóm Platform nhận một backup snapshot và một bản Git mirror, cần chứng minh có thể khôi phục an toàn vào workspace test.

### 23.2. Nhiệm vụ

1. Ghi baseline: workspace/repo UUID, default branch, refs, tags, PR counts, variables, runners, hooks, package digests.
2. Xác định scope in/out/unknown và criticality.
3. Kiểm tra mirror bằng show-ref, rev-parse, fsck --full --strict.
4. Checkout release commit v2.4.0 và chạy smoke build/test.
5. Liệt kê Git LFS OIDs, fetch all và kiểm tra binary thật bằng checksum.
6. Export projects/repos/PRs/webhooks qua REST API và theo hết next.
7. Đối chiếu counts/IDs, phát hiện duplicate, missing và permission errors.
8. Tạo repo test đích, restore refs/LFS.
9. Cấp lại Read/Write/Admin cho các danh tính test theo matrix.
10. Tạo branch restrictions và merge checks; thử các ca bị từ chối.
11. Tạo lại pipeline variables bằng secret test, không dùng secret production.
12. Re-register runner test và xác minh labels/scope/network.
13. Tạo webhook receiver test, xác minh event/idempotency.
14. Pull package version theo digest và chạy smoke test.
15. Đo thời gian backup/restore/first successful test để tính RPO/RTO.
16. Lập report pass/fail/exception và đề xuất go/no-go.
17. Dọn credential test theo quy trình; giữ evidence đã khử bí mật.

### 23.3. Tiêu chí đạt

| Tiêu chí | Kết quả |
| --- | --- |
| Git refs | Refs/commit IDs trong scope khớp baseline |
| Git integrity | Không có object error chưa giải thích |
| LFS | OID, size, binary checksum và checkout khớp |
| API completeness | Không thiếu trang/record trong scope |
| PR evidence | Counts/state/metadata đối chiếu; gaps được ghi rõ |
| Permissions | Read/Write/Admin đúng; các negative tests bị chặn |
| Branch/merge | Protected branch và checks hoạt động |
| Pipelines | Build/test chạy bằng cấu hình/runner được tái tạo |
| Secrets | Không lộ giá trị, được cấp từ test secret store |
| Webhooks | Event đến đúng endpoint, duplicate được xử lý |
| Packages | Digest/version chính xác và có thể pull |
| RPO/RTO | Đo được và đạt mục tiêu hoặc exception được duyệt |
| Nghiệm thu | Có evidence, owner, signoff và quyết định go/no-go |

## 24. Checklist kiểm thử phục hồi và xác nhận đầy đủ

**Baseline**
- [ ] Snapshot ID, UTC timestamp, workspace/repo UUID và scope rõ.
- [ ] Danh sách project/repo được đối chiếu.
- [ ] Git refs, commit SHA, tags và default branches được ghi.
- [ ] PR counts theo state, review evidence và các khoảng thời gian được xác định.
- [ ] Permissions, branch rules, merge checks được snapshot.
- [ ] Pipelines, variables, deployments, runners và integrations có inventory.
- [ ] Packages, Downloads, LFS và external dependencies có owner.

**Git/LFS**
- [ ] Git mirror được tạo và verify show-ref/fsck.
- [ ] Source/destination refs được đối chiếu.
- [ ] Checkout commit quan trọng và smoke tests pass.
- [ ] LFS objects được fetch và verify riêng.
- [ ] Không coi pointer file là binary đã phục hồi.
- [ ] Backup archive có checksum và integrity evidence.

**API và metadata**
- [ ] REST API export có read permissions đủ.
- [ ] Theo next đến hết pagination.
- [ ] Không bỏ trang lỗi hoặc duplicate IDs.
- [ ] Counts được so với baseline/UI/owner report.
- [ ] PR comments/activities và giới hạn metadata được ghi rõ.
- [ ] Snapshot window và dữ liệu thay đổi trong lúc capture được đối chiếu.

**Permissions và CI/CD**
- [ ] User Read/Write/Admin được test.
- [ ] Protected branch push/merge tests bị chặn đúng.
- [ ] Merge checks được xác minh theo plan/enforcement.
- [ ] Deployment variables được tái cấp từ secret manager.
- [ ] Runner labels/scope/host được kiểm tra.
- [ ] Pipeline test pass; production không bị chạm ngoài approval.
- [ ] Webhook/OAuth/Jira integrations được kiểm thử hai đầu.
- [ ] Package digest/version được xác minh.

**Nghiệm thu**
- [ ] RPO/RTO được đo, không suy đoán.
- [ ] Tất cả critical assets pass.
- [ ] Unknown/missing data có owner và quyết định.
- [ ] Không có secret trong logs/evidence.
- [ ] Có positive/negative tests và restore drill.
- [ ] Có signoff, rollback/cutover plan và ngày diễn tập tiếp theo.

## 25. Tài liệu Atlassian tham khảo

1. [Backup Bitbucket Cloud Git repositories](https://support.atlassian.com/bitbucket-cloud/kb/backup-git-repositories/) — Git mirror, hourly snapshot và cửa sổ hỗ trợ khôi phục core repository content 7 ngày; cập nhật 09/11/2026.
2. [The Bitbucket Cloud REST API — Pagination](https://developer.atlassian.com/cloud/bitbucket/rest/intro/#pagination) — response next, values, size optional và cách đi hết collection.
3. [Current limitations for Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/current-limitations-for-git-lfs-with-bitbucket/) — repository có LFS không thể transfer trực tiếp và workaround clone/fetch/push.
4. [Use Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/) — pointer/object storage và cách sử dụng Git LFS.
5. [Migrate a Bitbucket Cloud workspace to another workspace](https://support.atlassian.com/bitbucket-cloud/kb/how-to-migrate-a-bitbucket-cloud-workspace-to-another-workspace/) — projects, transfer repos, deployment variables, permissions, settings và runners phải tái tạo.
6. [Transfer repository ownership](https://support.atlassian.com/bitbucket-cloud/docs/transfer-repository-ownership/) — dữ liệu đi kèm transfer, URL đổi và access groups bị mất.
7. [Bitbucket Cloud REST API — Pullrequests](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/) — PR list, details và activity resources.
8. [Bitbucket Cloud REST API — Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/) — repository metadata và related operations.
9. [Bitbucket Cloud REST API — Branch restrictions](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-branch-restrictions/) — kiểm tra branch restrictions.
10. [Bitbucket Cloud REST API — Pipelines](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pipelines/) — pipeline configuration, variables và execution resources.
11. [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/) — workspace/repository/deployment variables và secured secrets.
12. [Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/) — deployment environments, permissions và environment variables.
13. [Bitbucket Cloud REST API — Webhooks](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-webhooks/) — webhook configuration/events.
14. [Bitbucket Cloud — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/) — merge policy và reviewer configuration.
15. [Bitbucket Cloud — Packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/) — package versions, registry và access.

## 26. Ghi nhớ

**Kiểm thử phục hồi phải chứng minh dữ liệu đủ và hệ thống hoạt động đúng quyền, không chỉ chứng minh lệnh backup chạy thành công.** Hãy tạo baseline có timestamp/UUID, kiểm tra Git refs và object integrity, xác minh LFS binary riêng, theo hết pagination của API, đối chiếu PR/review metadata và tái tạo branch restrictions, permissions, Pipelines, deployment variables, runners, webhooks và package digests. Dùng **manifest + checksum + functional tests** để kiểm tra cả nội dung lẫn khả năng sử dụng; count match đơn lẻ không đủ. Đo RPO/RTO, ghi rõ giới hạn dữ liệu không thể export/restore và chỉ nghiệm thu khi critical assets đạt positive/negative tests. **Một lần restore chỉ thực sự đạt khi nhóm có thể tiếp tục clone, review, build và phát hành an toàn theo chính sách đã duyệt, với bằng chứng có thể kiểm tra lại.**

