# Diễn tập di chuyển, phục hồi và đánh giá cấu hình Bitbucket của nhóm

Một kế hoạch di chuyển Bitbucket chỉ hoàn tất khi nhóm chứng minh được ba điều: dữ liệu đã tới đích đúng và đủ theo phạm vi đã chọn; hệ thống có thể phục hồi từ bản sao lưu hoặc standby trong thời gian mục tiêu; và các cấu hình cần thiết cho cộng tác phát triển vẫn được áp dụng. Một repository xuất hiện ở workspace mới chưa chứng minh rằng quyền truy cập, branch restrictions, merge checks, webhook, CI, runners, Jira và secrets đều hoạt động.

Bài thực hành này tổ chức một buổi rehearsal có kiểm soát cho một nhóm phát triển. Nhóm sẽ kiểm kê môi trường hiện tại, chọn kịch bản di chuyển, lập manifest và kế hoạch backup, thực hiện restore hoặc migration rehearsal, kiểm tra cấu hình sau khi chuyển, rồi đưa ra quyết định go/no-go dựa trên bằng chứng. Bài phân biệt ba tình huống thường gặp: di chuyển Bitbucket Data Center sang máy chủ Data Center mới; chuyển Bitbucket Server/Data Center sang Bitbucket Cloud bằng Bitbucket Cloud Migration Assistant (BCMA); và chuyển repository giữa hai Cloud workspaces.

Bài thuộc chương **Thực hành** của mô-đun **COLLABORATION_BITBUCKET**. Các hoạt động tập trung vào quản lý workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Pipelines, webhook, runners và bảo mật. Nội dung backup/restore Data Center áp dụng cho hệ thống tự quản trị; Cloud có mô hình backup do Atlassian quản lý và cần thêm bản sao Git do nhóm tự duy trì khi yêu cầu phục hồi độc lập.

> **Nguyên tắc của buổi rehearsal:** dùng sandbox hoặc bản sao cô lập, ghi lại trạng thái trước khi thao tác, chỉ chuyển writes sau khi có checkpoint, và không coi migration là thành công cho tới khi các luồng phát triển quan trọng đã được kiểm thử ở đích.

## 1. Mục tiêu thực hành

Sau bài này, người học có thể:

1. Phân biệt migration, backup/restore, high availability và disaster recovery.
2. Xác định RPO, RTO và RCO cho Bitbucket của nhóm.
3. Chọn đúng quy trình cho Data Center-to-Data Center, Data Center-to-Cloud hoặc Cloud workspace transfer.
4. Lập inventory repository, project, user, group, permission, integration và cấu hình CI.
5. Xác định bộ dữ liệu backup nhất quán của Bitbucket Data Center.
6. Phân biệt Zero Downtime Backup, DIY Backup và replication cho standby.
7. Tạo mirror clone để giữ bản sao Git độc lập cho Bitbucket Cloud.
8. Đọc BCMA pre-migration report và phân biệt dữ liệu được/không được chuyển.
9. Tái lập quyền, branch restrictions, merge checks, webhooks, runners, variables và Jira connections.
10. Thực hiện restore rehearsal trong môi trường staging và kiểm tra tính toàn vẹn.
11. Kiểm thử Git clone/fetch/push, PR, CI, webhook, Jira và deployment ở đích.
12. Chấm điểm cấu hình theo tiêu chí nội bộ và ghi nhận rủi ro còn lại.
13. Đưa ra quyết định go/no-go có điều kiện và chuẩn bị rollback.
14. Hoàn thiện báo cáo diễn tập với bằng chứng, người chịu trách nhiệm và thời hạn xử lý.

## 2. Kịch bản của buổi diễn tập

Một nhóm có 4 project và 18 repository, trong đó có repository ứng dụng, thư viện dùng chung và công cụ triển khai. Nhóm đang vận hành Bitbucket Data Center với Jira, CI server, webhook tới hệ thống thông báo và một số runner/agent riêng. Nhóm cần đánh giá khả năng phục hồi và chuẩn bị chuyển sang môi trường đích.

Sử dụng bộ dữ liệu mẫu sau để thực hành:

| Thuộc tính | Giá trị giả lập |
| --- | --- |
| Nhóm | Platform Engineering |
| Project | PAY, AUTH, PLAT, OPS |
| Repository quan trọng | payment-api, auth-service, deployment-config |
| Source | Bitbucket Data Center |
| Đích A | Data Center mới trong staging |
| Đích B | Bitbucket Cloud workspace platform-team |
| Jira | Jira Cloud hoặc Jira Data Center tùy lab |
| CI | Bamboo/Jenkins ở source; Pipelines hoặc CI tích hợp ở Cloud |
| Backup owner | Platform operations |
| Migration owner | Bitbucket administrator |
| Security reviewer | Security engineering |
| Acceptance owner | Đại diện các team repository |

Các tên project/repository ở trên là dữ liệu minh họa. Thay bằng sandbox của lớp học nếu có. Không chạy thử restore, force push, chuyển repository hoặc đổi quyền trên môi trường production.

## 3. Phân biệt các mục tiêu phục hồi

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| RPO — Recovery Point Objective | Nhóm chấp nhận mất tối đa bao nhiêu dữ liệu mới? | Tối đa 30 phút commit/PR activity |
| RTO — Recovery Time Objective | Nhóm cần dịch vụ hoạt động lại trong bao lâu? | Trong 4 giờ kể từ khi tuyên bố sự cố |
| RCO — Recovery Consistency Objective | Sau phục hồi, dữ liệu liên quan phải nhất quán đến mức nào? | Repository, database, PR state và quyền phải khớp cùng một recovery point |
| Backup | Có bản sao dữ liệu để khôi phục không? | Snapshot database và home directory |
| Restore rehearsal | Đã thử dùng bản sao đó để dựng lại hệ thống chưa? | Restore vào staging và chạy smoke tests |
| High availability (HA) | Làm sao duy trì dịch vụ khi một thành phần/node hỏng? | Cluster và các thành phần dự phòng trong cùng môi trường |
| Disaster recovery (DR) | Làm sao tiếp tục vận hành khi địa điểm chính không còn khả dụng? | Standby ở vùng/địa điểm khác và quy trình failover |
| Migration | Làm sao chuyển dữ liệu/cấu hình sang hệ thống đích? | BCMA từ Data Center sang Cloud |

RPO/RTO/RCO là mục tiêu do tổ chức xác định theo mức độ quan trọng của dịch vụ; không có một con số mặc định phù hợp cho mọi nhóm. Đừng dùng tần suất backup làm bằng chứng RPO đã đạt: phải đo timestamp của dữ liệu khôi phục được. Tương tự, RTO phải được đo từ lúc tuyên bố sự cố đến khi người dùng hoàn thành được thao tác phát triển quan trọng.

### 3.1. Chọn mục tiêu cho lab

Đặt mục tiêu giả lập:

- RPO mục tiêu: 30 phút cho Git và database.
- RTO mục tiêu: 4 giờ cho dịch vụ Git cơ bản.
- RCO: không có PR/commit được báo merged nhưng thiếu commit tương ứng; quyền và branch policy phải đúng theo manifest.

Đây là mục tiêu bài tập, không phải khuyến nghị chính thức của Atlassian. Nhóm có thể thay bằng SLA/SLO nội bộ.

## 4. Chọn đúng lộ trình

| Lộ trình | Công cụ/phương pháp | Trọng tâm kiểm tra |
| --- | --- | --- |
| Data Center → Data Center mới | Backup/restore hoặc migration instance theo hướng dẫn Data Center | Database, shared home, Mesh, encryption keys, base URL, node configuration, plugins |
| Data Center → Cloud | Bitbucket Cloud Migration Assistant (BCMA) | Pre-migration report, dữ liệu được/không được chuyển, user mapping, settings phải tái lập |
| Cloud workspace A → Cloud workspace B | Transfer repository và post-migration cleanup | Workspace ID/URL, projects, groups, permissions, deployment variables, workspace settings |
| Cloud → khôi phục repository | Mirror clone của nhóm và quy trình hỗ trợ Atlassian khi đủ điều kiện | Git refs độc lập, giới hạn backup managed của Cloud, thời hạn và phạm vi support restore |

Không dùng hướng dẫn Cloud workspace transfer cho migration từ Data Center. Atlassian khuyến nghị BCMA cho Server/Data Center sang Cloud; Cloud workspace-to-workspace là quy trình khác. <https://support.atlassian.com/migration/docs/cloud-migration-methods-for-bitbucket/> <https://support.atlassian.com/bitbucket-cloud/kb/how-to-migrate-a-bitbucket-cloud-workspace-to-another-workspace/>

## 5. Vai trò và quyền trong buổi diễn tập

| Vai trò | Trách nhiệm | Bằng chứng cần tạo |
| --- | --- | --- |
| Exercise lead | Điều phối timeline, checkpoint và quyết định tiếp tục/dừng | Run sheet, biên bản go/no-go |
| Bitbucket admin | Kiểm tra cấu hình, tạo plan, quản lý workspace/repository | Settings inventory, migration report |
| Database/storage admin | Tạo snapshot/replica và phục hồi dữ liệu | Snapshot IDs, timestamps, restore log |
| CI/CD owner | Kiểm tra job, webhook, variables, runners và build status | Pipeline/build test evidence |
| Security reviewer | Kiểm tra quyền, tokens, SSH keys, SSO và secrets | Permission diff, security findings |
| Repository owner | Xác minh refs, PR, review workflow và nội dung code | Repository acceptance record |
| Jira/integration owner | Kiểm tra AppLinks/OAuth, issue links và webhook | Integration test record |

Phân tách người thực hiện và người phê duyệt các bước có ảnh hưởng lớn. Ví dụ, người tạo migration plan không tự xác nhận toàn bộ quyền production đã đúng; repository owner hoặc security reviewer cần kiểm tra độc lập.

## 6. Giai đoạn 1 — Kiểm kê môi trường nguồn

Trước khi tạo backup hoặc migration plan, lập inventory có thể đối chiếu được. Không chỉ đếm repository; ghi lại cả quan hệ và cấu hình quyết định cách nhóm làm việc.

### 6.1. Inventory repository và Git

Ghi các trường:

| Trường | Mô tả |
| --- | --- |
| Project key/name | Project chứa repository |
| Repository slug/name | Tên và URL clone |
| Default branch | Branch mặc định |
| Branches/tags | Số lượng và refs quan trọng |
| Fork relationship | Repository có phải fork hoặc có fork children không |
| Git LFS | Có lưu object qua LFS không |
| Submodules | Có file cấu hình submodule và URL ngoài không |
| Size/activity | Kích thước và hoạt động gần nhất |
| Owner/criticality | Team sở hữu và mức độ quan trọng |

Với repository quan trọng, ghi lại commit SHA của default branch và một số release tags để đối chiếu sau migration. Repository Git mirror chỉ phản ánh Git refs; nó không thay thế bản sao PR comments, tasks, settings hoặc user permissions.

### 6.2. Inventory người dùng và quyền

Kiểm tra:

- Global/system administrators và workspace administrators.
- Project/repository administrators.
- User groups, group membership và external directories/identity provider.
- Read, write, create repository, fork và merge permissions.
- Branch restrictions, branch patterns và exceptions.
- Default reviewers, merge checks và merge strategies.
- SSH access keys, deploy keys và service accounts.
- Tokens, scopes, owners, consumers và expiry.

Ghi lại effective access cho các vai trò điển hình: developer, reviewer, release engineer, CI bot và read-only auditor. Khi so sánh source/target, so quyền thực tế chứ không chỉ so tên group.

### 6.3. Inventory tích hợp và vận hành

| Nhóm | Ví dụ cần ghi |
| --- | --- |
| Jira | Application Links/OAuth, issue keys, development panel |
| CI | Bamboo, Jenkins, custom CI, build status publisher |
| Cloud Pipelines | bitbucket-pipelines.yml, variables, deployment environments |
| Runners/agents | Workspace/repository runner, labels, network access |
| Webhooks | Project/repository scope, events, endpoint, secret owner |
| Packages/artifacts | Registry, storage, credentials, retention |
| Security | SSO, SCIM, SSH keys, access tokens, secret scanning |
| Observability | Logs, metrics, alerts, audit events, health checks |
| Plugins/apps | Marketplace apps, custom hooks, external data stores |
| Network | DNS, TLS, proxy, firewall, allowlist, SMTP |

### 6.4. Manifest mẫu

Tạo manifest trong khu vực tài liệu của buổi diễn tập. Không đưa token, private key, password hoặc secret plaintext vào manifest.

~~~yaml
exercise:
  name: bitbucket-migration-rehearsal
  environment: staging
  source: bitbucket-dc-source
  target: bitbucket-cloud-target
  owner: platform-operations
  objectives:
    rpo_minutes: 30
    rto_minutes: 240
repositories:
  - project: PAY
    slug: payment-api
    default_branch: main
    criticality: high
    lfs: false
    submodules: true
    owner: payments-team
  - project: AUTH
    slug: auth-service
    default_branch: main
    criticality: high
    lfs: true
    submodules: false
    owner: identity-team
integrations:
  jira: required
  ci: required
  webhooks: required
  deployment: required
evidence:
  pre_migration_report: pending
  backup_manifest: pending
  restore_test: pending
  permission_review: pending
  acceptance_tests: pending
~~~

Manifest chỉ là ví dụ để thống nhất dữ liệu bài tập; không phải schema cấu hình được Bitbucket tự đọc.

## 7. Giai đoạn 2 — Lập kế hoạch backup cho Data Center

Bitbucket Data Center cần backup nhất quán của các nguồn dữ liệu cốt lõi:

1. Shared home directory chứa repository data, logs, plugins và cấu hình.
2. Database chứa pull requests, comments, users, groups, permissions và metadata.
3. Home directory của từng Mesh node nếu instance dùng Mesh.

Phải giữ cả encryption keys và secured configuration trong shared home:

- shared/keys — encryption keys.
- shared/secured — secured configuration data.
- shared/secrets-config.yaml — cấu hình encrypted secrets.

Nếu mất các file này, instance có thể không giải mã được secrets và không hoạt động đúng sau restore. Remote OpenSearch index có thể được xây dựng lại từ dữ liệu home và database; tuy vậy search có thể bị ảnh hưởng trong thời gian reindex. Files của plugin lưu ngoài các data source trên cần phương án backup riêng theo hướng dẫn nhà cung cấp. <https://confluence.atlassian.com/bitbucketserver/data-recovery-and-backups-776640050.html>

### 7.1. Lịch backup mẫu

Atlassian khuyến nghị backup ít nhất hàng ngày, retention tối thiểu một tháng, lưu offsite và thường xuyên restore vào staging để chứng minh backup dùng được. Nhóm có RPO thấp hơn cần thiết kế lịch snapshot/replication tương ứng với mục tiêu đã duyệt.

| Hoạt động | Lịch mẫu trong lab | Bằng chứng |
| --- | --- | --- |
| Database backup/snapshot | Theo RPO đã chọn | Snapshot ID, DB timestamp |
| Shared home snapshot | Cùng cửa sổ nhất quán với database | Snapshot ID, filesystem timestamp |
| Mesh home snapshot | Mỗi Mesh node trong cùng recovery set | Node, snapshot ID |
| Encryption keys/secured config | Cùng recovery set, lưu an toàn | Manifest và checksum, không lộ key |
| Offsite copy | Sau khi snapshot hoàn tất | Storage location, checksum |
| Restore rehearsal | Hàng tháng hoặc theo policy | Restore report, elapsed time |

### 7.2. Zero Downtime Backup và DIY Backup

| Chiến lược | Cách làm | Yêu cầu/đánh đổi |
| --- | --- | --- |
| Zero Downtime Backup (ZDB) | Database snapshot nhất quán và block-level filesystem snapshots | Cần filesystem hỗ trợ atomic block snapshot; giảm khoảng cách giữa snapshot DB và filesystem |
| DIY Backup | Khóa Bitbucket trong thời gian ngắn để tạo snapshot/copy nhất quán | Có downtime ngắn; phải triển khai đúng script và quy trình vendor |
| Stop-and-snapshot | Dừng dịch vụ rồi snapshot database và file data | Cách đơn giản hơn về tính nhất quán nhưng downtime dài hơn |

ZDB/DIY cần dùng công cụ snapshot của filesystem và database vendor. Không tự ghép một bản sao database từ thời điểm này với shared home từ thời điểm khác nếu không có cơ chế đảm bảo consistency hoặc point-in-time recovery tương ứng.

### 7.3. Vì sao rsync live không phải backup nhất quán?

Repository có thể thay đổi trong lúc filesystem đang được copy. Nếu copy từng file đang ghi mà không khóa hoặc snapshot nguyên tử, bản sao có thể chứa trạng thái repository không nhất quán. Atlassian nêu rsync không đáp ứng yêu cầu replication DR cho shared home vì repository có thể thay đổi trong quá trình truyền; dùng atomic snapshot-level replication cho dữ liệu filesystem cần giữ nguyên trạng thái Git.

## 8. Giai đoạn 3 — Tạo backup manifest và kiểm tra bản sao

Mỗi backup set cần có manifest để biết chính xác thành phần nào thuộc cùng một recovery point.

~~~text
Backup set: BB-2026-12-15T0100Z
Source instance: bitbucket-dc-01
Database snapshot/PITR target: db-snap-20261215-0102
Shared home snapshot: home-snap-20261215-0102
Mesh node 1 snapshot: mesh-01-snap-20261215-0102
Mesh node 2 snapshot: mesh-02-snap-20261215-0102
Encryption keys: included in secured backup package
Secrets config: included in secured backup package
OpenSearch: rebuildable; not included in this backup set
Checksum manifest: sha256-manifest.txt
Offsite copy: verified
Restore test: pending
~~~

Không lưu tên file hoặc đường dẫn có chứa bí mật. Manifest nên ghi ID snapshot, timestamp, hệ thống nguồn, phiên bản Bitbucket, thành phần có/không có, checksum và owner.

### 8.1. Kiểm tra checksum

Ví dụ với file backup đã xuất ra:

~~~bash
sha256sum database.dump
sha256sum shared-home-snapshot.tar
sha256sum mesh-node-01-snapshot.tar
sha256sum -c sha256-manifest.txt
~~~

Lệnh ví dụ chỉ áp dụng khi backup artifact là file có thể hash. Với volume snapshot của cloud provider hoặc storage array, dùng cơ chế kiểm tra snapshot và metadata của nhà cung cấp. Checksum chứng minh artifact không đổi trong quá trình lưu/chuyển; nó không chứng minh dữ liệu bên trong là một recovery point nhất quán.

### 8.2. Kiểm tra retention và quyền

- Bản backup được lưu ở vị trí tách khỏi hệ thống nguồn.
- Người có quyền xóa production không mặc nhiên có quyền xóa backup.
- Encryption keys có thể truy cập khi khôi phục nhưng được bảo vệ riêng.
- Retention đáp ứng policy và yêu cầu pháp lý.
- Có log về việc tạo, sao chép, xác minh và xóa backup.
- Backup set được đánh dấu không dùng được nếu thiếu một thành phần bắt buộc.

## 9. Giai đoạn 4 — Diễn tập restore Data Center trong staging

Restore rehearsal phải diễn ra trên môi trường cô lập. Không để staging kết nối tới database production, shared home production, SMTP thật hoặc Jira production nếu có thể tạo side effect.

### 9.1. Chuẩn bị staging

1. Chọn recovery set đã có manifest và checksum.
2. Chuẩn bị phiên bản Bitbucket và các thành phần tương thích với backup.
3. Chuẩn bị database, shared home, Mesh home và key material.
4. Cấu hình DNS/hostname riêng cho staging.
5. Chặn outbound webhook/email hoặc thay bằng receiver sandbox.
6. Tách credentials và secrets khỏi production.
7. Ghi thời điểm bắt đầu restore.

### 9.2. Restore theo đúng recovery set

Quy trình restore cụ thể phụ thuộc backup strategy và database/filesystem vendor. Với physical move sang máy chủ Data Center mới, chuyển installation và home, cập nhật BITBUCKET_HOME, chuẩn bị DBMS đích, rồi dùng Database Migration Wizard nếu DB mới được instance nhìn thấy hoặc export/import nếu không thể kết nối trực tiếp. Database Migration Wizard không được chạy khi có hơn một cluster node đang hoạt động; thực hiện theo hướng dẫn phiên bản và trước khi khởi động nhiều node. Nếu dùng export/import, cập nhật JDBC properties trong shared/bitbucket.properties.

1. Dừng tất cả Bitbucket nodes và các dịch vụ liên quan theo tài liệu phiên bản.
2. Restore database từ snapshot/backup thuộc recovery set.
3. Restore shared home snapshot tương ứng.
4. Restore home của từng Mesh node nếu sử dụng Mesh.
5. Restore encryption keys, secured configuration và secrets config từ bản sao an toàn.
6. Kiểm tra cấu hình database, search, proxy, mail và node endpoints trỏ tới staging.
7. Khởi động theo thứ tự được tài liệu của phiên bản yêu cầu.
8. Theo dõi application logs và integrity checks.

Không dùng một lệnh restore chung cho mọi phiên bản hoặc mọi nhà cung cấp. Script DIY của Atlassian là ví dụ cần được cấu hình và kiểm thử cho đúng filesystem/database của tổ chức; không chạy nguyên mẫu trên production.

### 9.3. Integrity Checker

Với Data Center, có thể bật integrity check sau restore bằng thuộc tính sau trong shared/bitbucket.properties:

~~~properties
disaster.recovery=true
~~~

Khi khởi động, Bitbucket chạy integrity check trên một cluster node để tìm và xử lý một số điểm không nhất quán giữa database và home directory. Theo dõi banner trạng thái và application log; sau khi kiểm tra xong và hệ thống hoạt động bình thường, đặt lại:

~~~properties
disaster.recovery=false
~~~

Integrity Checker không thay thế kiểm tra Git object integrity. Nó cũng không thể tái tạo commit, PR activity hoặc dữ liệu đã không có trong backup. Nếu nghi repository bị hỏng nội bộ, dùng Git integrity checks như git fsck theo hướng dẫn và quy trình hỗ trợ phù hợp. <https://confluence.atlassian.com/bitbucketserver/running-integrity-checks-in-bitbucket-data-center-834210568.html>

Integrity Checker có thể điều chỉnh trạng thái PR khi phát hiện database và filesystem không khớp; các điều chỉnh được ghi vào PR activity và có thể phát sinh notifications. Vì vậy, khi restore rehearsal, phải dùng staging đã cô lập khỏi Jira/email/webhook production và đọc log của checker trước khi mở môi trường cho người dùng.

### 9.4. Smoke test sau restore

| Kiểm tra | Thao tác | Kết quả mong muốn |
| --- | --- | --- |
| Đăng nhập | Admin và user test đăng nhập | Đúng identity, không dùng production SSO callback |
| Repository browse | Mở repository quan trọng | Metadata và default branch hiển thị |
| Git clone/fetch | Clone hoặc fetch repository test | Thành công, đúng commit SHA |
| Branch/tag | Đối chiếu refs với manifest | Refs quan trọng có mặt |
| Pull request | Mở PR lịch sử và PR test | Status, comments, tasks phù hợp recovery point |
| Permissions | Thử bằng developer/reviewer/read-only | Quyền đúng theo source snapshot |
| SSH/HTTPS | Clone bằng phương thức được phép | Authentication và authorization hợp lệ |
| CI integration | Chạy build sandbox | Agent truy cập đúng staging |
| Jira/webhook | Dùng receiver sandbox | Không gửi event sang production |
| Search | Tìm repository/code | Search hoạt động hoặc reindex có theo dõi |

### 9.5. Đo RPO và RTO

- RPO thực tế = thời điểm sự kiện cuối cùng có mặt trong bản khôi phục so với thời điểm sự cố giả lập.
- RTO thực tế = thời gian từ lúc tuyên bố sự cố đến khi user test hoàn tất luồng Git/PR quan trọng.
- RCO đạt khi dữ liệu liên quan không có mâu thuẫn ngoài mức chấp nhận và mọi sai khác đã được ghi nhận.

Ghi cả thời gian chờ restore, integrity check, reindex, kiểm tra quyền và smoke tests. Không dừng đồng hồ RTO khi trang đăng nhập vừa mở nếu developer vẫn chưa clone/fetch/push được.

## 10. Giai đoạn 5 — Diễn tập DR standby cho Data Center

DR standby khác với restore từ backup: standby được cập nhật liên tục hoặc định kỳ để giảm thời gian chuyển dịch vụ. Mô hình điển hình có Bitbucket/Mesh standby ở trạng thái cold, trong khi shared file system và database replica ở trạng thái warm.

### 10.1. Thành phần cần replication

- Shared home trên filesystem hỗ trợ atomic snapshot-level replication.
- Database replica cập nhật liên tục theo RPO.
- Home của từng Mesh node và standby Mesh node tương ứng nếu dùng Mesh.
- Search server có thể replication ít thường xuyên hơn hoặc rebuild khi standby khởi động.
- Dữ liệu plugin lưu ngoài các thành phần trên cần phương án riêng.

Không dùng rsync live để replication repository data nếu không có cơ chế khóa/snapshot bảo đảm nhất quán. Atlassian yêu cầu công nghệ filesystem replication duy trì integrity của Git repositories; database và Mesh home cũng phải được đồng bộ phù hợp. <https://confluence.atlassian.com/bitbucketserver/disaster-recovery-guide-for-bitbucket-data-center-833940586.html>

### 10.2. Quy trình test standby an toàn

Trước khi bật standby để diễn tập:

1. Cô lập standby khỏi production network và integrations.
2. Tạm dừng replication tới standby database.
3. Promote database replica cho phép ghi trong môi trường test.
4. Tạm dừng replication tới shared home và promote filesystem.
5. Làm tương tự cho từng Mesh standby home.
6. Sửa bitbucket.properties trên standby: JDBC URL, search endpoint, disaster.recovery và mọi endpoint trỏ production.
7. Chỉ khi đã xác nhận cô lập mới start Mesh và Bitbucket.
8. Kiểm tra logs, consistency và smoke tests.
9. Sau khi test, stop Bitbucket; reset database/filesystem/Mesh về trạng thái có thể replication lại.

Atlassian cảnh báo rằng chạy standby chưa cô lập có thể ghi dữ liệu vào production, phát notification/email hoặc làm hỏng khả năng phục hồi. Đây là checkpoint bắt buộc của buổi diễn tập; nếu chưa chứng minh được replication đã pause và endpoints đã tách, không khởi động standby. <https://confluence.atlassian.com/bitbucketserver/disaster-recovery-guide-for-bitbucket-data-center-833940586.html>

### 10.3. Failover và failback

Failover thật cần được phê duyệt theo incident runbook. Ở mức khái quát:

- Chặn writes vào primary hoặc xác nhận primary không thể nhận writes.
- Promote database và filesystem standby.
- Promote/start Mesh standby.
- Sửa cấu hình Bitbucket cho endpoints standby.
- Start một node Bitbucket, kiểm tra logs và consistency.
- Chuyển DNS/proxy/load balancer sau khi xác nhận.
- Mở các node còn lại và kiểm tra Git operations.

Failback không chỉ đổi DNS về primary. Cần đồng bộ dữ liệu phát sinh ở standby trở lại primary hoặc chuyển vai trò primary/standby theo kế hoạch đã thử nghiệm. Chọn một recovery point mới, dừng writes trong cửa sổ cutover và xác minh toàn bộ thành phần trước khi đưa traffic về.

## 11. Giai đoạn 6 — Sao lưu repository Bitbucket Cloud

Bitbucket Cloud quản lý backup nền tảng cho mục tiêu disaster recovery. Atlassian mô tả snapshot repository theo giờ và hỗ trợ restore core repository content trong cửa sổ 7 ngày. Tuy nhiên, backup do Atlassian quản lý không phải cơ chế self-service để khôi phục repository mà user đã xóa. Nhóm vẫn nên có bản sao Git độc lập nếu cần chủ động kiểm tra refs, lưu trữ dài hạn hoặc di chuyển.

### 11.1. Mirror clone một repository

~~~bash
git clone --mirror git@ssh.bitbucket.org:workspace-id/payment-api.git
cd payment-api.git
git show-ref
git fsck --full --strict
~~~

Mirror clone là bare repository chứa commit history và extended refs của remote repository. Nó không có working directory. Lưu bản mirror ở storage độc lập, mã hóa theo policy và ghi timestamp, source URL, commit refs, checksum và người chịu trách nhiệm.

### 11.2. Giới hạn của mirror clone

Mirror clone sao lưu Git history và refs, nhưng không sao lưu actual Git LFS objects vì LFS dùng object storage riêng. Với repository có LFS, fetch toàn bộ LFS objects và kiểm tra chúng riêng:

~~~bash
git lfs fetch --all
git lfs fsck
~~~

Lưu LFS objects ở storage độc lập theo quy trình của nhóm. Mirror clone cũng không bao gồm toàn bộ cấu hình workspace/repository, PR comments/tasks, user/group permissions, webhook definitions, Pipelines variables, runner registrations hoặc deployment environments. Các metadata này cần inventory/export riêng theo tính năng/API được hỗ trợ.

### 11.3. Phân biệt platform backup với bản sao của nhóm

| Loại | Ai quản lý? | Dùng cho | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| Atlassian-managed backup | Atlassian | Disaster recovery nền tảng | Không phải self-service restore mọi metadata hoặc repository do user xóa |
| Git mirror clone | Nhóm vận hành | Lưu Git history/refs độc lập | Không giữ PR/workspace settings và secrets |
| Export/inventory cấu hình | Admin/automation của nhóm | Tái lập permissions, branch rules, webhooks, Pipelines | Phải cập nhật theo thay đổi và kiểm tra format/API |
| Marketplace app backup | Theo vendor app | Dữ liệu riêng của app | Cần kiểm tra khả năng export/import của từng vendor |

Atlassian nêu backup Cloud được quản lý cho disaster recovery; tài liệu riêng về Git mirror hướng dẫn tạo bản sao bare chứa history và refs. Không nhầm hai mục tiêu này. <https://support.atlassian.com/migration/docs/differences-administering-bitbucket-data-center-and-cloud/> <https://support.atlassian.com/bitbucket-cloud/kb/backup-git-repositories/>

## 12. Giai đoạn 7 — Diễn tập Data Center sang Cloud bằng BCMA

BCMA là phương thức Atlassian khuyến nghị cho migration từ Bitbucket Server/Data Center sang Cloud. Công cụ cho phép chọn project/repository, lập migration plan, chạy pre-migration checks và xem lỗi/cảnh báo trước khi thực hiện. Luôn đọc pre-migration report cho đúng plan và phiên bản công cụ; danh sách được/không được chuyển có thể thay đổi.

### 12.1. Kiểm tra readiness

- Xác nhận phiên bản source đáp ứng yêu cầu BCMA hiện hành.
- Xác nhận workspace đích đã được tạo và thuộc tổ chức mong muốn.
- Kiểm tra user email hợp lệ/duy nhất và user migration selection.
- Kiểm tra repository slug/name không trùng theo quy tắc Cloud.
- Xử lý repository vượt giới hạn hiện hành theo preflight report.
- Xem fork repositories và PR đang mở từ fork; Atlassian khuyến nghị xử lý PR từ fork trước migration vì fork association có thể mất.
- Kiểm tra Marketplace apps, custom hooks và external integrations.
- Kiểm tra SSO, Git authentication, SSH và HTTP token strategy.
- Xác định thời điểm freeze writes và truyền thông cho team.

### 12.2. Đọc phạm vi dữ liệu được chuyển

Theo tài liệu BCMA hiện hành, Git repositories có thể mang theo branches, tags và commits; một số dữ liệu PR như title, description, status, diff, comments, tasks, authors và reviewers cũng được chuyển. Với workspace được Atlassian Administration quản lý, BCMA có tùy chọn migration groups, permissions và branch permissions/branching models. Phải xác nhận các lựa chọn thực tế trong plan.

### 12.3. Những phần cần lập kế hoạch riêng

Tài liệu Atlassian hiện liệt kê nhiều dữ liệu không được BCMA chuyển tự động, gồm:

- Fork relationship/association.
- Git LFS content (cần migrate thủ công).
- URL submodule trong cấu hình code.
- Pull request attachments và activity feed.
- Repository settings như default reviewers, webhooks, merge checks và build statuses.
- User metadata như settings, avatar, password, timezone, SSH keys và app passwords.
- Marketplace app data.
- Project settings/permissions theo phạm vi workspace và migration option.

Nhóm cần kiểm tra lại danh sách này với pre-migration report và tài liệu “What gets migrated” mới nhất tại thời điểm rehearsal. Không hardcode một con số giới hạn repository size từ tài liệu cũ; dùng preflight report của BCMA đang chạy. <https://support.atlassian.com/migration/docs/what-gets-migrated-with-bitbucket-cloud-migration-assistant/>

### 12.4. Chạy rehearsal plan

1. Tạo migration plan với tên, workspace đích và danh sách project/repository pilot.
2. Kết nối source base URL với Cloud destination.
3. Cho phép Atlassian truy cập migration data theo quy trình xác thực.
4. Chọn users/groups/permissions theo workspace type và mục tiêu.
5. Chạy pre-migration checks.
6. Đọc từng error/warning; ghi owner và cách xử lý.
7. Chạy migration rehearsal trên nhóm repository pilot.
8. Lưu migration logs/report và thời gian thực tế.
9. Không bật production writes ở target trong lúc còn đối chiếu source.

### 12.5. Post-migration cleanup

Sau BCMA, kiểm tra và cấu hình lại:

- User groups, members và repository permissions.
- Default reviewers.
- Branch permissions/restrictions và branching model.
- Merge checks và merge strategies.
- Webhooks và receiver secrets.
- Build status integration/CI connections.
- Jira Cloud/Data Center connection.
- SSH keys, access tokens và credentials.
- Git LFS objects và submodule URLs.
- Marketplace apps và dữ liệu plugin.
- Local remote URLs, clone instructions và documentation.

Atlassian yêu cầu kiểm tra repositories, commits, branches, permissions, default reviewers, branch permissions, webhooks, merge checks và thử chức năng với các team sau migration. <https://support.atlassian.com/migration/docs/after-migrating-to-bitbucket-cloud/>

## 13. Giai đoạn 8 — Diễn tập chuyển Cloud workspace

Chuyển repository giữa hai Bitbucket Cloud workspaces là quy trình khác BCMA. Workspace đích có thể có ID mới, làm repository URLs thay đổi. Nhóm cần ghi lại settings trước khi transfer và kiểm tra post-migration cleanup.

### 13.1. Trước khi transfer

- Tạo workspace đích và project tương ứng.
- Xác nhận admin của source và target workspace.
- Thông báo lịch chuyển cho team.
- Inventory user groups, project/repository permissions.
- Ghi deployment variables và scope của từng biến.
- Ghi project settings: access keys, branch restrictions, branching model, merge strategies, default reviewers.
- Ghi workspace settings: privacy, forking, access controls, workspace SSH keys, runners và workspace variables.
- Lập danh sách local clones và CI jobs cần đổi remote URL.

### 13.2. Transfer repository

1. Mở Repository settings ở source.
2. Chọn Repository details/Manage repository theo giao diện hiện hành.
3. Chọn Transfer repository.
4. Nhập Workspace ID của workspace đích.
5. Gửi transfer request.
6. Workspace admin đích mở email và accept repository transfer.
7. Xác nhận repository xuất hiện trong project đích.
8. Cập nhật remote URL của local clones và automation.

### 13.3. Cấu hình cần tái lập

Atlassian lưu ý deployment variables không được transfer trong quy trình workspace-to-workspace; nhóm phải ghi lại và tạo lại sau khi chuyển. Project settings và workspace settings như access keys, branch restrictions, branching model, merge strategies, default reviewers, SSH keys, runners và workspace variables cũng cần được kiểm tra/cấu hình tại đích. <https://support.atlassian.com/bitbucket-cloud/kb/how-to-migrate-a-bitbucket-cloud-workspace-to-another-workspace/>

## 14. Giai đoạn 9 — Đánh giá cấu hình Bitbucket sau migration

Sau khi dữ liệu tới đích, chấm điểm tám miền cấu hình. Đây là rubric nội bộ cho bài tập, không phải điểm chứng nhận hoặc thang điểm chính thức của Atlassian.

Thang điểm:

- **0 — Thiếu:** chưa cấu hình hoặc không có bằng chứng.
- **1 — Một phần:** có cấu hình nhưng chưa kiểm thử, còn ngoại lệ hoặc thiếu owner.
- **2 — Đạt:** cấu hình đúng theo baseline đã duyệt và có bằng chứng test.

| Miền đánh giá | Câu hỏi kiểm tra | Bằng chứng |
| --- | --- | --- |
| Data protection | Backup/restore hoặc Cloud mirror có chạy và kiểm chứng được không? | Backup manifest, restore report, checksum |
| Repository integrity | Branches/tags/commits quan trọng có khớp không? | SHA/ref comparison, Git fsck |
| Identity & permissions | Users/groups/effective permissions có đúng không? | Access matrix, test accounts |
| Branch governance | Branch restrictions, reviewers, merge checks và strategies có đúng không? | Settings export/screenshots, PR test |
| CI/CD | Build, variables, deployments, runners/agents hoạt động không? | Pipeline logs, build status, runner test |
| Integrations | Jira, webhook, CI callbacks và package registry có hoạt động không? | Event delivery, Jira panel, API response |
| Security | SSH keys, tokens, SSO, secured variables và secret rotation đã hoàn tất chưa? | Credential inventory không chứa secret, auth test |
| Operations | Logs, metrics, alerts, audit và ownership có sẵn không? | Dashboard, alert test, runbook |

### 14.1. Diễn giải điểm

| Tổng điểm | Diễn giải bài tập |
| --- | --- |
| 14–16 | Có thể đề xuất go nếu không có critical blocker và tất cả acceptance gates đạt |
| 10–13 | Conditional go; phải có action owner, deadline và chấp thuận rủi ro |
| 0–9 | No-go; cần hoàn thiện các miền cấu hình yếu trước cutover |

Một critical blocker làm quyết định **no-go bất kể tổng điểm**:

- Không có backup/restore test dùng được.
- Database và repository data không nhất quán.
- Admin hoặc developer permissions rộng hơn mức được duyệt.
- Encryption keys/secured secrets không thể phục hồi.
- Production webhook/CI có thể bị kích hoạt kép trong cutover.
- Branch protection/merge checks quan trọng chưa được tái lập.
- Chưa có cách rollback hoặc không xác định được ai có quyền quyết định.

## 15. Acceptance tests sau migration

Chạy acceptance test theo repository pilot và nhóm người dùng đại diện.

| ID | Kiểm tra | Thao tác | Tiêu chí đạt |
| --- | --- | --- | --- |
| A01 | Repository inventory | Đối chiếu project/repository list | Không thiếu repository trong scope |
| A02 | Git refs | So commit SHA, branches và tags quan trọng | Refs khớp manifest hoặc sai khác đã giải thích |
| A03 | Git integrity | Chạy Git integrity check trên bản sao/clone | Không có lỗi object không được xử lý |
| A04 | Clone/fetch | Clone bằng HTTPS và SSH nếu được hỗ trợ | Authentication và fetch thành công |
| A05 | Push branch | Push branch thử theo permission matrix | Developer được push đúng phạm vi |
| A06 | Protected branch | Thử thao tác bị cấm trên branch bảo vệ | Server từ chối đúng policy |
| A07 | Pull request | Tạo PR pilot | Source/target, reviewer và diff đúng |
| A08 | Merge checks | Thử PR thiếu build/approval rồi PR đủ điều kiện | Check chặn/cho phép đúng policy |
| A09 | Permissions | Thử admin, developer, reviewer, read-only | Effective access khớp baseline |
| A10 | Webhook | Gửi push/PR test event | Receiver nhận đúng một event và verify auth |
| A11 | CI | Chạy build trên target repository | Checkout đúng SHA và status xuất hiện |
| A12 | Runner | Chạy job trên runner/agent được yêu cầu | Labels, network và secrets đúng |
| A13 | Jira | Commit/PR có issue key | Development panel hiển thị dữ liệu đúng |
| A14 | Secrets | Chạy integration test không in secret | Consumer hoạt động, log không lộ secret |
| A15 | LFS/submodule | Fetch LFS objects và submodules | Không thiếu object hoặc URL cũ |
| A16 | Audit/monitoring | Thử alert hoặc truy vấn log | Sự kiện quan trọng được ghi nhận |

Không dùng một lần mở repository trên UI làm bằng chứng duy nhất. Acceptance cần cả thao tác Git, quyền, PR, CI và integration.

## 16. Đối chiếu dữ liệu trước và sau migration

Lập bảng so sánh theo repository:

| Hạng mục | Source baseline | Target result | Kết luận |
| --- | --- | --- | --- |
| Repository slug | payment-api | payment-api | Match |
| Default branch | main | main | Match |
| Main SHA | SHA nguồn | SHA đích | Match/Investigate |
| Release tags | Danh sách tags | Danh sách tags | Match/Investigate |
| Open PR count | Số PR tại freeze | Số PR ở đích | Explain delta |
| Reviewers | Danh sách source | Danh sách target | Match/Remediate |
| Branch restrictions | Policy source | Policy target | Match/Remediate |
| Merge checks | Rules source | Rules target | Match/Remediate |
| Webhooks | Endpoint/events source | Endpoint/events target | Match/Remediate |
| CI status | Job/key source | Job/key target | Match/Remediate |

Với BCMA, không so sánh mù số lượng PR nếu migration plan đã loại bỏ/đóng PR hoặc có thay đổi trong thời gian freeze. Ghi rõ phạm vi đã chọn và trạng thái tại thời điểm chốt writes.

### 16.1. Kiểm tra refs bằng Git

Trên mirror hoặc clone test:

~~~bash
git show-ref --heads
git show-ref --tags
git fsck --full --strict
git log --oneline --decorate -10
~~~

So sánh branch/tag quan trọng và commit SHA với source manifest. Git fsck kiểm tra object database của repository; nó không xác minh Jira links, PR metadata, permissions hoặc webhooks.

## 17. Cutover rehearsal và freeze window

Một buổi cutover rehearsal cần có timeline và checkpoint. Ví dụ:

| Giai đoạn | Hoạt động | Checkpoint |
| --- | --- | --- |
| T-7 ngày | Inventory, cleanup và preflight | Không còn lỗi migration blocker |
| T-3 ngày | Restore/BCMA rehearsal và test cấu hình | Acceptance pilot đạt |
| T-1 ngày | Xác nhận owner, thông báo, backup và rollback | Go/no-go rehearsal được duyệt |
| T-60 phút | Freeze writes theo kế hoạch | Commit SHA cuối đã ghi |
| T0 | Chạy migration/restore/cutover theo runbook | Logs và timestamps được lưu |
| T+30 phút | Kiểm repo, quyền, branch policy và integrations | Smoke tests đạt |
| T+2 giờ | Team pilot kiểm thử workflow | Không có critical failure |
| T+1 ngày | Review issue còn lại và sign-off | Owner chấp nhận kết quả |

Mốc thời gian là ví dụ. Điều chỉnh theo quy mô repository, thời lượng migration, RTO và khả năng hỗ trợ của các team.

### 17.1. Kiểm soát writes

- Thông báo freeze và người có quyền kết thúc freeze.
- Chặn hoặc hạn chế writes trên source theo runbook.
- Ghi SHA cuối cùng của các repository quan trọng.
- Tránh để source và target cùng nhận writes không có cơ chế đồng bộ.
- Chỉ mở target writes khi acceptance gates đạt.
- Giữ source read-only trong thời gian rollback window nếu policy cho phép.

## 18. Quyết định go/no-go

**Go** khi:

- Migration/restore scope được đối chiếu với manifest.
- Không có repository hoặc Git refs quan trọng bị thiếu.
- Quyền truy cập và branch policies được tái lập.
- PR, merge checks và reviewer workflow hoạt động.
- CI/webhook/Jira/runners được kiểm thử thành công.
- Secrets và keys có thể sử dụng mà không lộ ra logs.
- Backup/rollback point được giữ an toàn.
- Owner của từng miền ký xác nhận.

**Conditional go** khi chỉ còn lỗi không critical, có workaround rõ ràng, owner, deadline và người chấp thuận rủi ro.

**No-go** khi có critical blocker, dữ liệu không nhất quán, thiếu backup phục hồi được, quyền truy cập không kiểm soát hoặc không có phương án rollback.

### 18.1. Decision log mẫu

~~~text
Exercise: BB-MIG-REH-01
Decision: CONDITIONAL GO
Scope: PAY/payment-api, AUTH/auth-service
Evidence:
  - BCMA pre-migration report: reviewed
  - Repository refs: passed
  - Permission review: passed
  - Webhook tests: passed
  - CI tests: one runner pending
Open risks:
  - AUTH runner registration incomplete
Owner: identity-platform
Due date: 2026-12-20
Approver: migration change owner
Rollback point: source instance remains read-only
~~~

Ví dụ này chỉ minh họa cấu trúc decision log, không phải kết quả diễn tập thật.

## 19. Rollback plan

Rollback phụ thuộc lộ trình:

### Data Center → Data Center mới

- Giữ source instance và backup point cho đến khi target được chấp nhận.
- Nếu target không đạt, ngừng writes ở target.
- Xác định commit/PR activity phát sinh sau cutover.
- Nếu cần quay lại source, lập kế hoạch đồng bộ thay đổi hoặc phục hồi source theo recovery point đã duyệt.
- Không tự động bật writes ở source khi target đã nhận commit mới; phải giải quyết nguy cơ split-brain.

### Data Center → Cloud

- Giữ source ở trạng thái read-only trong rollback window.
- Nếu quay lại source, ghi nhận writes/PRs phát sinh trên Cloud.
- Đồng bộ các commit cần giữ bằng quy trình đã kiểm thử.
- Reconcile user/permission changes và integration events.
- Chỉ tuyên bố rollback hoàn tất sau khi Git refs và PR state đã được đối chiếu.

### Cloud workspace A → B

- Giữ source workspace trong thời gian chuyển tiếp theo policy.
- Không xóa source workspace khi chưa xác nhận repo, settings và dependencies ở target.
- Nếu transfer ngược, xác nhận workspace owner, URL, groups, variables, runners và remotes.

Rollback không phải chỉ là đổi DNS hoặc đổi remote URL. Nó phải xử lý writes mới, quyền, integrations và dữ liệu phát sinh sau cutover.

## 20. Troubleshooting trong buổi diễn tập

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Restore xong nhưng PR metadata thiếu | Database không cùng recovery point với home | Kiểm tra manifest/timestamp và integrity logs |
| Repository thiếu branch/tag | Chọn sai recovery set hoặc migration scope | Đối chiếu refs và pre-migration report |
| Integrity Checker báo inconsistency | Snapshot DB/home lệch thời điểm | Đọc log, xác định recovery window và điều chỉnh snapshot strategy |
| Integrity Checker không phát hiện Git corruption | Checker chỉ so database với home | Chạy Git fsck cho repository bị nghi ngờ |
| Encrypted settings không hoạt động | Thiếu keys/secured/secrets config | Khôi phục đúng key material từ secured backup |
| Mesh push fail sau DR | Mesh home replica không nhất quán | Kiểm tra node logs và repository replication |
| Search results thiếu | Index chưa rebuild hoặc search server chưa đồng bộ | Theo dõi reindex; kiểm tra core Git/PR separately |
| BCMA preflight fail | User/email, repo slug, project metadata hoặc size issue | Xử lý lỗi theo report rồi chạy lại preflight |
| Fork PR gặp vấn đề | Fork relationship không được giữ | Merge/close PR từ fork trước migration theo hướng dẫn |
| Cloud thiếu webhooks | BCMA không chuyển webhook definitions | Recreate webhook và test event |
| Cloud user thiếu quyền | Groups/permissions chưa migrate hoặc target workspace type không hỗ trợ option | Recreate groups/grants và test bằng user đại diện |
| Pipelines không deploy | Deployment variables không transfer | Tạo lại variables theo scope |
| Runner không nhận job | Runner registration/labels/network chưa thiết lập | Register lại và test labels/network |
| Jira Development panel trống | Integration chưa nối lại hoặc issue keys không được nhận | Kết nối Jira, kiểm permissions và issue-key links |
| Local clone push vào source cũ | Remote URL chưa cập nhật | Thay remote URL và kiểm bằng git remote -v |
| Cloud restore không self-service | Managed backup không phải user-driven restore | Kiểm support eligibility và dùng mirror backup của nhóm |
| Backup artifact sai checksum | Copy lỗi hoặc manifest không khớp | Cách ly artifact, tạo lại bản sao |

## 21. Bài thực hành 1 — Restore rehearsal Data Center

**Đầu vào:** backup set sandbox gồm database, shared home, Mesh home nếu dùng, encryption keys và manifest.

Thực hiện:

1. Xác minh checksum và timestamps của recovery set.
2. Chuẩn bị staging cô lập khỏi production.
3. Restore database, shared home, Mesh home và key material.
4. Cấu hình endpoint cho staging.
5. Bật integrity check theo tài liệu phiên bản nếu cần.
6. Theo dõi logs và kết quả checker.
7. Chạy clone/fetch, PR, permission và CI smoke tests.
8. Đo RPO/RTO và ghi findings.
9. Tắt integrity check sau khi hoàn tất nếu đã bật.
10. Lưu restore report và owner sign-off.

**Bằng chứng cần nộp:** backup manifest, checksum result, restore timeline, Git refs comparison, integrity log summary và smoke-test matrix.

## 22. Bài thực hành 2 — BCMA migration rehearsal

**Đầu vào:** Data Center sandbox và Cloud workspace thử nghiệm.

Thực hiện:

1. Inventory projects, repositories, forks, users, groups, apps và integrations.
2. Đọc Bitbucket pre-migration checklist.
3. Tạo BCMA plan cho một nhóm repository pilot.
4. Chạy pre-migration checks và lưu errors/warnings.
5. Phân loại dữ liệu migrated/manual/not supported.
6. Chạy migration rehearsal.
7. Kiểm branches, tags, commits và PR metadata.
8. Tái lập groups/permissions, default reviewers, branch permissions và merge checks theo scope.
9. Tạo lại webhooks, CI connection, Jira link, SSH credentials và variables cần thiết.
10. Chạy acceptance matrix và tạo decision log.

**Bằng chứng cần nộp:** pre-migration report, migration logs, repository comparison, permission diff, webhook/CI/Jira tests và go/no-go decision.

## 23. Bài thực hành 3 — Cloud workspace transfer

**Đầu vào:** hai Cloud workspaces sandbox.

Thực hiện:

1. Tạo project và nhóm người dùng ở workspace đích.
2. Ghi lại deployment variables và workspace settings.
3. Ghi branch restrictions, merge strategies, default reviewers và access keys.
4. Transfer một repository thử nghiệm và accept request ở đích.
5. Xác nhận repository URL mới.
6. Tạo lại permissions, variables, SSH keys, runners và project settings.
7. Cập nhật local remote bằng URL đích.
8. Chạy clone/fetch/push, PR và Pipelines tests.

**Bằng chứng cần nộp:** source/target workspace IDs, transfer confirmation, settings checklist, remote test và acceptance record.

## 24. Báo cáo kết quả diễn tập

Dùng mẫu dưới đây để bàn giao cho migration owner:

~~~text
BITBUCKET MIGRATION / RESTORE REHEARSAL REPORT

1. Scope
   Source:
   Target:
   Migration path:
   Projects/repositories:
   Exercise date:
   Participants:

2. Recovery objectives
   Target RPO:
   Measured RPO:
   Target RTO:
   Measured RTO:
   RCO result:

3. Data validation
   Repository inventory:
   Branches/tags/commits:
   Pull requests:
   Git integrity:
   LFS/submodules:

4. Configuration assessment
   Data protection: 0/1/2
   Repository integrity: 0/1/2
   Identity and permissions: 0/1/2
   Branch governance: 0/1/2
   CI/CD: 0/1/2
   Integrations: 0/1/2
   Security: 0/1/2
   Operations: 0/1/2
   Total:

5. Acceptance tests
   Passed:
   Failed:
   Blocked:
   Evidence location:

6. Risks and remediation
   Finding:
   Severity:
   Owner:
   Due date:

7. Decision
   GO / CONDITIONAL GO / NO-GO
   Approver:
   Rollback point:
   Conditions:
~~~

Không đưa secret hoặc dữ liệu cá nhân không cần thiết vào báo cáo. Link tới log/evidence cần tuân theo quyền truy cập của tổ chức.

## 25. Checklist trước khi kết thúc buổi diễn tập

**Scope và inventory**

- [ ] Chọn đúng lộ trình migration/restore.
- [ ] Có owner cho repository, backup, CI, security và integrations.
- [ ] Manifest có repository, refs, users, permissions và integrations.
- [ ] Đã chốt RPO/RTO/RCO cho buổi tập.

**Data protection**

- [ ] Data Center backup gồm database, shared home, Mesh home và encryption keys nếu áp dụng.
- [ ] Database/home snapshots thuộc cùng recovery set.
- [ ] Checksum/metadata snapshot đã xác minh.
- [ ] Backup offsite và retention đúng policy.
- [ ] Restore rehearsal đã chạy trong staging.
- [ ] Cloud mirror backup có thể clone và Git fsck.
- [ ] Đã hiểu giới hạn restore của Atlassian-managed Cloud backups.

**Migration**

- [ ] BCMA pre-migration report đã được đọc.
- [ ] Fork, LFS, submodules và Marketplace apps đã có phương án.
- [ ] Users/groups/permissions được xác minh theo target workspace type.
- [ ] Default reviewers, branch rules và merge checks đã được kiểm tra.
- [ ] Webhooks, CI, Jira, variables và runners đã được tái lập.
- [ ] Local remotes và automation URLs đã cập nhật.

**Acceptance và governance**

- [ ] Git refs/integrity đã kiểm tra.
- [ ] Clone/fetch/push tests đạt.
- [ ] Protected branch và merge checks hoạt động.
- [ ] CI/build status/Pipelines/runner hoạt động.
- [ ] Jira/webhook/deployment integrations hoạt động.
- [ ] Permission review và secret review đạt.
- [ ] RPO/RTO được đo và ghi nhận.
- [ ] Go/no-go decision có bằng chứng và approver.
- [ ] Rollback plan có owner và recovery point.

## 26. Câu hỏi tự kiểm tra

1. **Backup và migration khác nhau thế nào?** Backup tạo điểm phục hồi; migration chuyển dữ liệu/cấu hình sang hệ thống đích.
2. **RPO đo điều gì?** Lượng dữ liệu tối đa tổ chức chấp nhận mất tính theo thời gian hoặc điểm dữ liệu.
3. **RTO đo điều gì?** Thời gian mục tiêu để khôi phục dịch vụ sử dụng được.
4. **RCO hướng tới điều gì?** Mức nhất quán giữa dữ liệu liên quan sau phục hồi.
5. **Ba nguồn dữ liệu cốt lõi của Data Center backup là gì?** Shared home, database và Mesh home của từng node nếu sử dụng Mesh.
6. **Vì sao phải backup encryption keys và secured config?** Để giải mã secrets và khôi phục cấu hình bảo mật.
7. **OpenSearch index có bắt buộc trong backup core không?** Có thể rebuild từ home/database, nhưng search bị ảnh hưởng trong thời gian tái tạo.
8. **ZDB cần điều kiện quan trọng nào?** Atomic block-level filesystem snapshots và database snapshots nhất quán.
9. **Vì sao live rsync không phù hợp để replicate repository data?** Repository có thể thay đổi trong lúc copy, tạo bản sao không nhất quán.
10. **Integrity Checker kiểm tra gì?** Mismatch giữa database và home directory.
11. **Integrity Checker có phát hiện mọi Git object corruption không?** Không; repository corruption nội bộ cần Git integrity check như git fsck.
12. **Integrity Checker có tái tạo commit bị thiếu khỏi backup không?** Không; dữ liệu không có trong backup không thể được khôi phục bởi checker.
13. **Vì sao DR standby cần cô lập trước khi test?** Tránh replication, notification hoặc writes từ standby ảnh hưởng production.
14. **BCMA là gì?** Bitbucket Cloud Migration Assistant, công cụ Atlassian khuyến nghị cho Server/Data Center sang Cloud.
15. **BCMA có chuyển Git branches/tags/commits không?** Có, theo scope repository được chọn.
16. **BCMA có chuyển toàn bộ webhooks và merge checks không?** Không; các cấu hình này cần được kiểm tra và tái lập theo tài liệu hiện hành.
17. **Vì sao phải đọc pre-migration report?** Nó xác định lỗi/cảnh báo và phạm vi dữ liệu của đúng migration plan.
18. **BCMA có giữ fork association không?** Fork repository có thể được chuyển nhưng mất liên kết fork; xử lý PR từ fork trước migration theo hướng dẫn.
19. **Cloud workspace transfer có làm URL repository đổi không?** Có thể, nếu workspace ID mới khác.
20. **Deployment variables có transfer trong Cloud workspace transfer không?** Atlassian nêu chúng không được transfer; cần ghi và tạo lại.
21. **Mirror clone giữ gì?** Git history và extended refs; không giữ toàn bộ PR metadata hoặc workspace settings.
22. **Cloud backup managed có phải self-service restore repository bị user xóa không?** Không; Atlassian nêu backup managed phục vụ disaster recovery, không khôi phục repository bị user xóa theo cách self-service.
23. **Vì sao cần test runner sau migration?** Runner registration, labels, network và workspace scope có thể phải cấu hình lại.
24. **Khi nào quyết định no-go?** Khi có critical blocker như backup không restore được, data inconsistency hoặc quyền/secret chưa kiểm soát.
25. **Vì sao rollback cần xử lý writes sau cutover?** Vì source và target có thể phát sinh lịch sử khác nhau; chỉ đổi URL không hợp nhất được dữ liệu.

## 27. Tài liệu Atlassian chính thức đã đối chiếu

1. [Data recovery and backups — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver/data-recovery-and-backups-776640050.html) — thành phần backup, encryption keys, tần suất/retention/offsite và ZDB/DIY.
2. [Disaster recovery guide for Bitbucket Data Center — 11.0](https://confluence.atlassian.com/bitbucketserver/disaster-recovery-guide-for-bitbucket-data-center-833940586.html) — replication, standby, Mesh, DR testing, failover và failback.
3. [Running integrity checks in Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/running-integrity-checks-in-bitbucket-data-center-834210568.html) — integrity checker, giới hạn và Git fsck.
4. [Bitbucket pre-migration checklist](https://support.atlassian.com/migration/docs/plan-your-bitbucket-server-to-cloud-migration/) — chuẩn bị team, user, app, repository và Cloud migration.
5. [Cloud migration methods for Bitbucket](https://support.atlassian.com/migration/docs/cloud-migration-methods-for-bitbucket/) — phương thức migration và BCMA.
6. [Use the Bitbucket Cloud Migration Assistant to migrate](https://support.atlassian.com/migration/docs/use-the-bitbucket-cloud-migration-assistant-to-migrate/) — tạo plan, preflight và thực hiện migration.
7. [What gets migrated with Bitbucket Cloud Migration Assistant](https://support.atlassian.com/migration/docs/what-gets-migrated-with-bitbucket-cloud-migration-assistant/) — dữ liệu được/không được chuyển và pre-migration report.
8. [After migrating to Bitbucket Cloud](https://support.atlassian.com/migration/docs/after-migrating-to-bitbucket-cloud/) — kiểm tra repository, permissions, branch permissions, webhooks, merge checks và Jira.
9. [Migrate a Bitbucket Cloud workspace to another workspace](https://support.atlassian.com/bitbucket-cloud/kb/how-to-migrate-a-bitbucket-cloud-workspace-to-another-workspace/) — transfer repository, groups, variables, runners và settings.
10. [Backup Bitbucket Cloud Git repositories](https://support.atlassian.com/bitbucket-cloud/kb/backup-git-repositories/) — mirror clone và backup repository Cloud.
11. [Differences administering Bitbucket Data Center and Cloud](https://support.atlassian.com/migration/docs/differences-administering-bitbucket-data-center-and-cloud/) — khác biệt quản trị và backup managed trên Cloud.
12. [Migrating Bitbucket Data Center to another server — Data Center 10.1](https://confluence.atlassian.com/bitbucketserver101/migrating-bitbucket-data-center-to-another-server-1721011373.html) — chuyển installation/home, database migration wizard, BITBUCKET_HOME và bitbucket.properties.
13. [Connect Bitbucket to an external database — Data Center 10.1](https://confluence.atlassian.com/bitbucketserver101/connect-bitbucket-to-an-external-database-1721011360.html) — điều kiện và giới hạn của Database Migration Wizard.

*Lưu ý phiên bản:* BCMA, giới hạn repository, các lựa chọn user/group/permission migration và Cloud workspace settings có thể thay đổi. Trước migration thật, dùng phiên bản BCMA hiện hành, pre-migration report của đúng plan và tài liệu Atlassian mới nhất. Bài tập này là runbook diễn tập; không thay thế change approval, backup policy, vendor-specific restore procedure hoặc incident response plan của tổ chức.
