# Đối chiếu phạm vi hỗ trợ cho pull request, bình luận và lịch sử cộng tác

Một tổ chức muốn chuyển các repository Bitbucket sang một instance Data Center mới hoặc sang Bitbucket Cloud. Source code và Git commit history thường là phần dễ nhận diện nhất, nhưng nhóm phát triển còn dựa vào pull request (PR), review comments, inline/file comments, tasks, reviewer, attachments và dấu vết cộng tác để hiểu vì sao một thay đổi được chấp nhận. Nếu chỉ kiểm tra số repository và commit sau migration, nhóm có thể bỏ sót những phần lịch sử không được công cụ chuyển đi.

**Phạm vi hỗ trợ migration** là danh sách dữ liệu mà một phương pháp migration có thể export/import hoặc tạo lại ở đích. Mỗi loại dữ liệu có thể có quy tắc riêng: một công cụ giữ PR metadata nhưng không giữ activity feed; công cụ khác giữ file comments và attachments nhưng không giữ commit comments hoặc build status. Vì vậy, câu hỏi đúng không phải chỉ là “PR có được migrate không?”, mà phải hỏi “những thành phần nào của PR và lịch sử cộng tác được giữ, hiển thị lại và liên kết với đúng người dùng?”.

Bài thuộc chương **Di chuyển** của mô-đun **COLLABORATION_BITBUCKET**. Mô-đun học cách tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Pipelines, webhook, runner và bảo mật. Bài tập trung đối chiếu hai phương pháp Atlassian: **Data Center Migration** giữa các instance Bitbucket Server/Data Center và **Bitbucket Cloud Migration Assistant (BCMA)** khi chuyển Server/Data Center sang Cloud. Các workspace, project, repository và số liệu minh họa là giả định.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt Git history, PR metadata, PR comments, file comments, commit comments, tasks, attachments và activity feed.
2. Chọn đúng phương pháp migration theo đích đến: Data Center hay Cloud.
3. Đối chiếu dữ liệu được chuyển và không được chuyển bởi Data Center Migration.
4. Đối chiếu dữ liệu được chuyển và không được chuyển bởi Bitbucket Cloud Migration Assistant.
5. Hiểu khác biệt giữa comment trong PR và comment gắn vào commit.
6. Nhận diện việc flatten nested comments/tasks khi chuyển sang Cloud và khả năng comment nằm trong khu vực outdated comments.
7. Hiểu các điều kiện về user directory, username, inactive users, groups và permissions.
8. Sử dụng preview endpoint hoặc pre-migration report để kiểm tra scope trước khi chạy.
9. Lập inventory lịch sử cộng tác và xây dựng test matrix cho migration rehearsal.
10. Đề xuất cách lưu trữ hoặc chuyển thủ công dữ liệu ngoài phạm vi công cụ.
11. Đối chiếu số lượng PR, trạng thái, tác giả, reviewer, comment và attachment sau migration.
12. Ghi nhận giới hạn, bằng chứng và quyết định Go/No-Go cho việc cutover.

## 2. Trước hết phải phân biệt các loại lịch sử

“Lịch sử cộng tác” không phải một đối tượng duy nhất. Một repository có thể giữ Git commit history đầy đủ nhưng mất PR discussion; PR có thể được tạo lại nhưng không có attachments hoặc activity feed cũ.

| Loại dữ liệu | Ví dụ | Vì sao cần kiểm tra riêng? |
| --- | --- | --- |
| **Git repository history** | Branch, tag, commit, author/committer và commit message. | Đây là lịch sử source code trong Git object database. |
| **PR metadata** | PR ID/title/description/status, source/target branch, tác giả và reviewer. | Cho biết thay đổi nào được đề xuất và kết quả review. |
| **PR conversation comments** | Bình luận tổng quát trong phần Discussion của PR. | Ghi lại trao đổi và quyết định của nhóm. |
| **PR file/inline comments** | Comment gắn với file, dòng code hoặc diff. | Giữ ngữ cảnh review cụ thể của thay đổi. |
| **PR tasks** | Việc cần sửa hoặc theo dõi trong một PR. | Là một phần của review workflow, có trạng thái và người xử lý. |
| **Commit comments** | Comment gắn với commit trong repository. | Khác PR comment; có thể không nằm trong scope PR migration. |
| **Commit file comments** | Comment gắn với file/dòng trong một commit. | Không nên nhầm với PR file comments. |
| **PR attachments** | Ảnh, video, log hoặc file được đính kèm vào PR/comment. | Nội dung comment có thể còn nhưng tệp đính kèm không được chuyển. |
| **PR activity feed** | Sự kiện approve, update, reopen, reviewer changes và hoạt động khác. | Đây là chuỗi sự kiện; không tương đương danh sách comments. |
| **Build/review signals** | Build status, likes/reactions, watchers, approvals, merge checks. | Một số công cụ không chuyển các trạng thái hoặc cấu hình này. |
| **Identity và permission** | User, group, quyền repo/project và vai trò reviewer. | Lịch sử có thể còn nhưng người dùng hoặc quyền tại đích không khớp. |

### 2.1. Một PR có nhiều lớp dữ liệu

Ví dụ PR `PAY-184: Validate payment callback` có:

- Title, description, source branch và target branch.
- Trạng thái `MERGED`.
- Tác giả Alice và reviewer Bob/Chen.
- Diff của 3 file.
- 7 conversation comments, 4 inline comments và 2 tasks.
- Một ảnh đính kèm trong comment.
- Hoạt động approve, update và merge.
- Build status từ Jenkins.

Khi nói “PR đã migrate”, chưa thể kết luận tất cả các mục trên đã được giữ. Phải kiểm tra từng loại dữ liệu theo phương pháp và phiên bản công cụ.

### 2.2. Git commit history không phải PR history

Git lưu commit, branch, tag và quan hệ cha/con của commit. PR, review comments, tasks, reviewer, attachments và activity feed là dữ liệu quản lý cộng tác do Bitbucket lưu trong ứng dụng/database. Chuyển Git repository thành công không tự động chứng minh PR metadata hoặc review history đã được chuyển.

Một commit có thể tồn tại ở đích nhưng PR từng chứa commit đó không còn. Ngược lại, PR metadata có thể được tạo lại nhưng một số attachment hoặc sự kiện hoạt động không được giữ. Luôn lập hai nhóm kiểm tra riêng: **Git integrity** và **collaboration history**.

## 3. Hai phương pháp migration được đối chiếu

### 3.1. Data Center Migration

Data Center Migration được dùng để:

- Hợp nhất nhiều Bitbucket instance.
- Chuyển từ Bitbucket Server sang Bitbucket Data Center.
- Export/import có chọn lọc project và repository giữa các Bitbucket Data Center instance.

Công cụ này chuyển Git data cùng pull requests, comments và attachment history. Tính năng yêu cầu đích là khách hàng có **Bitbucket Data Center instance**. Tài liệu Data Center 10.4 mô tả điều khiển export/import bằng REST calls và cung cấp preview endpoint để xem phạm vi trước khi thực hiện.

### 3.2. Bitbucket Cloud Migration Assistant (BCMA)

BCMA được Atlassian phát triển để chuyển repository và PR từ Bitbucket Server/Data Center sang Bitbucket Cloud. Công cụ hỗ trợ chọn project/repository, chọn user và theo dõi migration plan. Tài liệu hiện hành yêu cầu Bitbucket Server/Data Center version **7.0 trở lên** để cài và sử dụng BCMA.

BCMA có thể chuyển Git repository history và một phần PR collaboration data. Nó không chuyển toàn bộ PR activity, attachments, repository settings hay Marketplace app data. Cloud destination cần là workspace phù hợp; một số lựa chọn về groups, permissions, branch permissions và branching models chỉ có trong workspace được quản lý qua Atlassian Administration.

### 3.3. Không dùng nhầm hai phương pháp

| Câu hỏi | Data Center Migration | Bitbucket Cloud Migration Assistant |
| --- | --- | --- |
| Đích đến | Bitbucket Data Center. | Bitbucket Cloud workspace. |
| Trường hợp dùng | Consolidation, Server → Data Center, Data Center → Data Center. | Server/Data Center → Cloud. |
| Git history | Có. | Có; gồm branches, tags và commits. |
| PR metadata/comments | Có PR metadata, PR user info, PR comments và PR file comments. | Có PR title/description/status/diff/comments/tasks/authors/reviewers. |
| PR attachments | Có, với một số giới hạn về liên kết cross-repository. | Không được chuyển bởi BCMA. |
| PR activity feed | Không nằm trong danh sách entities được hỗ trợ. | Không được chuyển. |
| Commit comments | Không được chuyển. | Không được liệt kê là dữ liệu được chuyển; không giả định sẽ còn. |
| Third-party app data | Không tự chuyển; plugin có thể tự triển khai migration API. | Không nằm trong phạm vi BCMA; cần vendor/app-specific migration. |
| Identity | User không được chuyển; permissions match theo username. | Có thể chọn user để migrate; groups/permissions phụ thuộc loại workspace. |

Không có phương pháp nào trong hai phương pháp trên đồng nghĩa “mọi lịch sử cộng tác được giữ nguyên hoàn toàn”. Hãy dùng bảng chi tiết ở các phần sau và report của chính migration plan.

## 4. Phạm vi PR và comment của Data Center Migration

Tài liệu Bitbucket Data Center 10.4 liệt kê rõ các entity PR được export/import:

| Entity | Export | Import | Ghi chú |
| --- | --- | --- | --- |
| Pull request metadata | Có | Có | Dữ liệu metadata của PR. |
| PR user info | Có | Có | Thông tin user liên quan tới PR. |
| PR comments | Có | Có | Comment gắn với pull request. |
| PR attachments | Có | Có | Attachment của pull request. |
| PR file comments | Có | Có | Comment gắn với file/diff trong PR. |
| Git repository | Có | Có | Git data của repository. |

Đây là phạm vi được ghi rõ trong bảng entity của tài liệu Data Center Migration. Không mở rộng kết luận này sang commit comments, tasks hoặc mọi loại event lịch sử.

### 4.1. Những dữ liệu cộng tác không được chuyển

Tài liệu Data Center 10.4 liệt kê các mục sau trong phần **Data/settings not migrated**:

- Git LFS objects.
- Access keys và HTTP access tokens.
- Webhooks.
- Default reviewers và default tasks.
- Merge strategies, merge checks và hooks.
- Branching model và branch permissions.
- Commit comments và commit file comments.
- Tasks.
- Likes/reactions.
- Linked Jira issues.
- Build status.
- Watchers.

Một số cấu hình khác có trong bảng entity hỗ trợ, ví dụ project description/permissions, repository default branch, fork metadata, repository user/group/public permissions và Git hooks on disk. Tuy vậy, chỉ dựa vào đúng các hàng được đánh dấu hỗ trợ trong tài liệu phiên bản đang chạy; không suy luận rằng mọi repository settings đều được export/import.

### 4.2. Giới hạn attachment trong comment

Data Center Migration có thể chuyển PR attachments và PR file comments. Tuy nhiên, nếu một comment trong PR tham chiếu đến attachment được upload trong **repository khác**, attachment có thể không được import thành công. Nội dung comment còn lại không bị ảnh hưởng; phần attachment có thể thiếu.

Ví dụ:

1. Người dùng upload ảnh vào comment PR của repository `payments-api`.
2. Người đó copy URL ảnh sang comment PR ở repository `checkout-web`.
3. Khi migrate hai repository, comment ở `checkout-web` có thể còn nhưng attachment được tham chiếu từ repository khác không được import.

Vì vậy, ngoài việc đếm attachments, cần kiểm tra các comment có liên kết tới tệp từ repository khác.

### 4.3. Identity và quyền trong Data Center migration

Data Center Migration **không migrate user account**. Permissions của project/repository có thể được chuyển và được ghép theo **username**. Atlassian khuyến nghị source và destination kết nối cùng một user directory trước migration.

Nếu destination thiếu user tương ứng, permissions có thể không được chuyển và import job ghi warning. Nếu hai user directory khác nhau nhưng có username trùng, permission có thể bị gán nhầm cho người khác. Đây là rủi ro bảo mật nghiêm trọng; phải đối chiếu username với danh tính thực, không chỉ dựa vào chuỗi username.

### 4.4. Plugin và dữ liệu ứng dụng

Third-party plugins và dữ liệu của chúng không tự được chuyển bởi Data Center Migration. Plugin có thể tự triển khai migration thông qua API do Atlassian cung cấp. Nếu app lưu review state, policy result hoặc custom PR metadata, phải hỏi vendor hoặc owner app về quy trình export/import riêng.

### 4.5. Preview trước khi export

Data Center Migration cung cấp **preview REST endpoint** để xem phạm vi export trước khi chạy. Preview có tính đến fork hierarchy và các fork hierarchy luôn được migrate đầy đủ. Dùng preview để kiểm tra repository/project được chọn, disk space và những nhánh fork có thể được đưa vào phạm vi.

Import thường mất nhiều thời gian hơn export do cần indexing và validation. Thời gian phụ thuộc dataset, tải hệ thống, số PR và số repository; không lấy benchmark chung làm cam kết cho instance thực tế.

## 5. Phạm vi PR và comment của Bitbucket Cloud Migration Assistant

### 5.1. PR data được chuyển

Tài liệu BCMA hiện hành liệt kê:

| PR data | Có được chuyển? | Ghi chú |
| --- | --- | --- |
| Title | Có | Tiêu đề PR. |
| Description | Có | Nội dung mô tả PR. |
| Status | Có | Open, merged hoặc declined. |
| Code diff | Có | Thông tin diff của PR. |
| Comments | Có | Comments trong phạm vi PR migration. |
| Tasks | Có | Tasks gắn với PR. |
| Authors | Có | User tạo PR. |
| Reviewers | Có | User được gắn vào PR. |

BCMA cũng chuyển Git repository information, bao gồm branches, tags và commits. Việc chuyển users có thể chọn all users hoặc chọn theo những repository đã chọn và user access/PR involvement.

### 5.2. Nested comments và tasks bị flatten

BCMA chuyển comments và tasks, nhưng cách hiển thị ở Cloud có thể khác:

- Nested comments và tasks trước đây được hiển thị dạng thread có thể bị **flatten**.
- Nội dung có thể xuất hiện trong phần thân chính của PR và right sidebar.
- Một số comments không thấy ngay sau migration có thể nằm trong phần **outdated comments** của PR.

Điều này có nghĩa “comment được migrate” không nhất thiết đồng nghĩa “cấu trúc thread, vị trí và cách hiển thị giữ nguyên”. Nếu nhóm dựa vào reply chain để hiểu quyết định review, phải kiểm tra mẫu PR có nested comments và ghi nhận cách Cloud hiển thị.

### 5.3. Những dữ liệu PR không được BCMA chuyển

BCMA không chuyển:

- **Pull request attachments**, ví dụ ảnh hoặc video đính kèm.
- **Pull request activity feed**.

Do đó, comment có thể còn nhưng file đính kèm và chuỗi sự kiện hoạt động không được giữ. Nếu attachment là bằng chứng review hoặc compliance, phải lưu riêng trước cutover.

### 5.4. Repository và settings có giới hạn

BCMA không giữ một số quan hệ hoặc dữ liệu repository:

- Fork repository có thể được migrate nhưng mất link/association với fork gốc và được xem như repository bình thường.
- Git LFS content không được BCMA chuyển tự động; có thể migrate thủ công sau đó và cần cài/cấu hình Git LFS ở Cloud.
- Cấu hình URL trong `.gitmodules` không tự cập nhật; owner/partner phải sửa liên kết repository sau migration.
- Repo settings như default reviewers, webhook management, merge checks và build statuses không được BCMA chuyển theo bảng phạm vi hiện hành.
- Marketplace app data không thuộc phạm vi BCMA; phải kiểm tra app vendor và cách export/import riêng.

Với open PR từ fork, Atlassian khuyến nghị cân nhắc merge các PR này trước migration để tránh mất dữ liệu do fork association không được giữ.

### 5.5. Groups, permissions và branch permissions

Một số tính năng quản lý user/group của BCMA chỉ khả dụng với **Atlassian-administered workspaces** thuộc tổ chức trong Atlassian Administration:

- Có thể chọn migrate groups.
- Có thể chọn migrate permissions cho users/groups.
- Có tùy chọn migrate branch permissions và branching models.
- Có thể chọn migrate toàn bộ users hoặc tập users liên quan tới repositories/PR đã chọn.

Các điểm cần chú ý:

1. Nếu không migrate groups, group chưa có ở Cloud có thể bị loại khỏi permission mapping.
2. Nếu group trùng tên đã tồn tại ở Cloud, người dùng có thể được hợp nhất vào group đó; điều này có thể cấp quyền truy cập ngoài dự kiến.
3. Inactive users có thể được chuyển sang Cloud nhưng không giữ permissions hoặc branching model association.
4. Nếu dùng workspace không được quản lý qua Atlassian Administration, không giả định các lựa chọn groups/permissions/branch permissions sẽ khả dụng.
5. Một số tài liệu tổng quan vẫn liệt kê branch permissions trong nhóm repo settings không được migrate; trang hướng dẫn BCMA hiện hành mô tả riêng tùy chọn migrate branch permissions/branching models cho Atlassian-administered workspaces. Vì vậy, **pre-migration report của plan và cấu hình workspace cụ thể** phải là nguồn xác nhận cuối cùng.

## 6. Bảng đối chiếu chi tiết

| Dữ liệu | Data Center Migration: Server/DC → DC | BCMA: Server/DC → Cloud |
| --- | --- | --- |
| Git commits, branches, tags | Có | Có |
| PR metadata | Có | Có |
| PR title/description/status | Thuộc PR metadata | Có, được liệt kê rõ |
| PR code diff | Thuộc PR data | Có |
| PR authors/reviewers | PR user info được hỗ trợ; user mapping theo username | Có; chọn user migration |
| PR conversation comments | Có | Có |
| PR file/inline comments | Có | Comments được hỗ trợ, nhưng tài liệu không tách riêng loại file comment; cần kiểm tra plan và sample PR |
| PR tasks | Không được liệt kê trong entity hỗ trợ; tasks nằm trong not migrated | Có; nested tasks có thể flatten |
| PR attachments | Có | Không |
| PR attachment cross-repo links | Attachment có thể thiếu; comment text vẫn còn | Attachments không được migrate |
| PR activity feed | Không được liệt kê là entity hỗ trợ | Không |
| Commit comments | Không | Không được liệt kê là migrated |
| Commit file comments | Không | Không được liệt kê là migrated |
| Standalone/default tasks | Default tasks và Tasks không được migrate | BCMA có PR tasks; không đồng nghĩa default tasks hoặc task ngoài PR được chuyển |
| Likes/reactions | Không | Không được liệt kê là migrated |
| Linked Jira issues | Không | Không được liệt kê trong PR data được migrate; kiểm tra link behavior riêng |
| Build status | Không | Không |
| Webhooks | Không | Không |
| Merge checks | Không | Không |
| Default reviewers | Không | Không |
| Branch permissions/model | Không theo bảng Data Center Migration | Có tùy chọn cho Atlassian-administered workspaces; xác minh report |
| User accounts | Không migrate; permissions match theo username | Có thể chọn users để migrate |
| Groups/permissions | Project/repo permissions được hỗ trợ theo entity list; users không migrate | Có tùy chọn cho Atlassian-administered workspaces |
| Third-party app data | Không tự migrate; plugin có thể dùng API riêng | Không thuộc BCMA; cần vendor-specific path |
| Git LFS objects | Không; phải migrate riêng | Không tự động; migrate thủ công sau |
| Fork association | Fork hierarchy được preview và migrate đầy đủ | Repository có thể chuyển nhưng mất fork association |

**Cách đọc bảng:** “Không được liệt kê” nghĩa là tài liệu phạm vi không xác nhận dữ liệu đó được chuyển. Không tự suy diễn thành “chắc chắn mất mọi dấu vết”; hãy kiểm tra report, API và dữ liệu thực tế trên staging. Tuy nhiên, cũng không được cam kết giữ dữ liệu khi công cụ không công bố hỗ trợ.

## 7. Chọn phương pháp theo đích đến và yêu cầu lịch sử

### 7.1. Nếu chuyển Server/Data Center sang một Data Center instance khác

Ưu tiên đánh giá Data Center Migration khi cần giữ PR file comments và attachments, hoặc cần chuyển project/repository giữa các instance tự quản lý. Trước khi chọn, xác nhận:

- Cả hai instance đáp ứng yêu cầu phiên bản/license của công cụ.
- Có thể kết nối user directory phù hợp ở source và destination.
- Có đủ disk space cho Git data, attachment archive, indexing và database.
- Project/repository name conflicts đã được xử lý.
- Third-party app data có kế hoạch riêng.
- Git LFS objects và các entity ngoài bảng hỗ trợ có kế hoạch riêng.

### 7.2. Nếu chuyển Server/Data Center sang Cloud

Ưu tiên đánh giá BCMA. Trước khi chọn, xác nhận:

- Source đang chạy Bitbucket Server/Data Center 7.0 trở lên.
- Có workspace Cloud phù hợp; nếu cần groups/permissions/branch permissions migration, workspace phải thuộc tổ chức Atlassian Administration.
- User email và identity mapping đã được chuẩn bị.
- PR attachments/activity feed có thể lưu trữ ngoài BCMA.
- Git LFS objects và submodule URLs có kế hoạch hậu migration.
- Repo settings, webhook, merge checks, build statuses và Marketplace app data được cấu hình lại hoặc migrate bằng cách riêng.

### 7.3. Nếu mục tiêu là giữ nguyên toàn bộ audit history

Không nên chọn công cụ chỉ dựa trên tuyên bố “migrate pull requests”. Hãy phân rã yêu cầu compliance thành từng entity:

1. PR metadata và trạng thái.
2. Comment body, author, timestamp, thread và vị trí file/dòng.
3. PR tasks và trạng thái task.
4. Attachments và URL tham chiếu.
5. Approvals, reviewer assignments và activity feed.
6. Commit comments và commit file comments.
7. Build status, merge checks, reactions, watchers và linked Jira issues.
8. User identity, group membership và permission tại thời điểm migration.

Nếu một entity bắt buộc không được công cụ hỗ trợ, phải có kế hoạch archive/alternate migration trước khi quyết định cutover.

## 8. Quy trình Data Center Migration

### 8.1. Chuẩn bị source và destination

1. Xác định project/repository cần di chuyển và quyền của người thực hiện.
2. Xác nhận Data Center license và version compatibility.
3. Kết nối source và destination với cùng user directory nếu có thể.
4. So sánh usernames giữa hai instance; xử lý account trùng tên nhưng khác người.
5. Kiểm tra project/repository name conflicts trên destination.
6. Đo Git data, attachments, database và disk space.
7. Kiểm kê app data, Git LFS, webhooks, merge checks, hooks, tasks và commit comments cần xử lý riêng.

### 8.2. Preview và export

Data Center Migration cung cấp REST API để điều khiển export/import. Dùng preview endpoint trước để kiểm tra scope; preview tính đến fork hierarchies và các fork trong hierarchy được migrate đầy đủ.

Trình tự:

1. Chọn project/repository trong phạm vi.
2. Gọi preview và lưu response.
3. Đối chiếu danh sách repository, fork hierarchy và kích thước dữ liệu.
4. Chạy export theo API/hướng dẫn đúng phiên bản.
5. Lưu archive, log, warnings và metadata của export.
6. Xác minh archive được tạo đầy đủ trước khi chuyển sang destination.

### 8.3. Import và hậu kiểm

1. Chạy import trên destination theo API/hướng dẫn tương ứng.
2. Theo dõi indexing, validation và import warnings.
3. Kiểm tra project/repository names; project trùng tên có thể bị đổi tên khi import.
4. Kiểm tra permissions được ghép đúng username.
5. Kiểm tra PR metadata, PR user info, comments, file comments và attachments.
6. Kiểm tra các comment có attachment tham chiếu từ repository khác.
7. Xác nhận dữ liệu ngoài scope đã được lưu/trích xuất riêng.

Import thường lâu hơn export do cần indexing và validation. Thời gian phụ thuộc dataset, tải hệ thống, số PR và số repository; không lấy benchmark chung làm cam kết cho instance thực tế.

### 8.4. Kiểm soát user mapping

Data Center Migration không tạo user trên destination. Permission của project/repository được ghép theo username. Vì vậy:

- So sánh source/destination directory trước khi import.
- Không để một username của nhân viên cũ trùng với username của người khác ở destination.
- Kiểm tra warnings về user không tồn tại.
- Kiểm tra một nhóm user đại diện: author, reviewer, project admin, repository admin và inactive/deleted user.
- Xác minh permission sau import bằng account thực tế.

## 9. Quy trình Bitbucket Cloud Migration Assistant

### 9.1. Điều kiện trước khi bắt đầu

1. Tạo/chọn Bitbucket Cloud workspace phù hợp.
2. Xác minh Cloud plan cần thiết cho migration; tài liệu BCMA hướng dẫn dùng Standard hoặc Premium.
3. Xác nhận source Server/Data Center version 7.0 trở lên.
4. Cài phiên bản BCMA mới nhất được hỗ trợ từ Atlassian Marketplace.
5. Kiểm tra network/firewall để source có thể kết nối dịch vụ Atlassian cần thiết.
6. Xác định user, group, repository và project trong phạm vi.

### 9.2. Tạo migration plan

Quy trình ở mức tổng quát:

1. Mở BCMA và chọn tạo migration plan.
2. Kết nối Cloud workspace đích.
3. Nhập source Bitbucket base URL.
4. Chọn user cần migrate.
5. Chọn project/repository cần chuyển.
6. Xem pre-migration report trong Review and Migrate.
7. Đọc toàn bộ errors và warnings; sửa dữ liệu hoặc ghi nhận ngoại lệ.
8. Xác nhận lựa chọn groups/permissions/branch permissions nếu workspace đủ điều kiện.
9. Chạy migration và theo dõi tiến trình.
10. Kiểm tra kết quả ở Cloud và thực hiện post-migration tasks.

BCMA thêm dữ liệu vào workspace Cloud mà không ghi đè dữ liệu hiện có. Vì vậy, trước khi chạy, kiểm tra tên project/repository và các dữ liệu đã tồn tại ở đích để tránh xung đột hoặc hợp nhất không mong muốn.

### 9.3. Một migration tại một thời điểm

Atlassian khuyến nghị chỉ chạy **một migration tại một thời điểm**. Có known issue khi chạy nhiều migration đồng thời có thể khiến migration thất bại. Nếu cần chia theo wave, chạy từng plan theo thứ tự, lưu report và xác nhận xong wave trước khi bắt đầu wave tiếp theo.

### 9.4. Kiểm tra comments sau migration

Sau khi BCMA chạy xong:

- Mở PR mẫu có comment thường và nested reply.
- Kiểm tra comments/tasks có bị flatten không.
- Kiểm tra phần main body và right sidebar.
- Kiểm tra outdated comments nếu không thấy một comment.
- Kiểm tra tác giả/reviewer có được map tới đúng Cloud user không.
- Kiểm tra PR attachment và activity feed được lưu riêng vì không được BCMA chuyển.

Không dùng số lượng PR thành công làm bằng chứng duy nhất cho việc review conversation được bảo toàn.

## 10. Lập inventory lịch sử cộng tác trước migration

### 10.1. Ma trận inventory tối thiểu

| Trường | Mục đích |
| --- | --- |
| Project/repository key | Xác định phạm vi migration. |
| Repository size và Git object size | Ước lượng export/import và kiểm tra giới hạn. |
| Branch/tag/commit count | Đối chiếu Git history. |
| Open/merged/declined PR count | Đối chiếu PR status. |
| PR author/reviewer list | Đối chiếu identity mapping. |
| Conversation comment count | Đo lượng trao đổi trong PR. |
| Inline/file comment count | Kiểm tra ngữ cảnh review theo dòng. |
| Task count/open task count | Kiểm tra review tasks. |
| Attachment count/size | Chuẩn bị archive ngoài scope nếu cần. |
| PR activity events | Xác định lịch sử sự kiện phải lưu riêng. |
| Commit comments/file comments | Tách khỏi PR comments để không bỏ sót. |
| Build statuses/reactions/watchers | Xác định các tín hiệu không được chuyển. |
| Webhooks/merge checks/default reviewers | Chuẩn bị cấu hình lại tại đích. |
| User/group/permission mapping | Đảm bảo danh tính và quyền chính xác. |
| App-specific data | Giao cho app owner/vendor. |

### 10.2. Chọn PR mẫu theo rủi ro

Không chỉ lấy PR gần nhất. Chọn các PR đại diện:

- PR mở, merged và declined.
- PR có nhiều comment, nested replies và outdated comments.
- PR có inline/file comments ở nhiều file.
- PR có tasks đã mở, đã hoàn tất và task chưa xử lý.
- PR có attachments trong comment và attachments được tham chiếu từ repository khác.
- PR có nhiều reviewers, author inactive hoặc user đã rời tổ chức.
- PR từ fork và PR liên kết với Jira.
- PR cũ có diff phức tạp hoặc branch đã bị xóa.

Với từng PR mẫu, lưu source URL/ID, trạng thái, tác giả, reviewer, số comment, file comment, task và attachment để so sánh sau migration.

### 10.3. Phân loại dữ liệu theo cách xử lý

| Nhóm | Ví dụ | Hành động |
| --- | --- | --- |
| Native migration | PR metadata/comments được công cụ hỗ trợ. | Kiểm tra trong report và sample destination. |
| Native nhưng có biến đổi hiển thị | BCMA nested comments/tasks. | Kiểm tra flattening, outdated comments và vị trí hiển thị. |
| Native nhưng có điều kiện | BCMA groups/permissions/branch permissions. | Xác minh workspace administration và plan options. |
| Manual migration | Git LFS objects, PR attachments trên Cloud. | Dùng quy trình manual riêng, kiểm tra checksum/link. |
| Reconfiguration | Webhooks, merge checks, build statuses, default reviewers. | Tạo lại từ inventory và test lại. |
| Archive-only/unsupported | PR activity feed, commit comments hoặc reactions tùy phương pháp. | Lưu bản export/report có thể tra cứu; không hứa khôi phục UI nguyên dạng. |
| Vendor-specific | Marketplace app data. | Làm việc với vendor/owner app. |

## 11. Xác minh dữ liệu sau migration

### 11.1. Đối chiếu Git history

Đối với từng repository mẫu:

1. Xác nhận repository tồn tại ở đích và đúng project.
2. Đối chiếu default branch.
3. So sánh danh sách branch và tag.
4. So sánh commit count hoặc kiểm tra các commit SHA đại diện.
5. Kiểm tra fork relationship nếu phương pháp đích có hỗ trợ.
6. Kiểm tra Git LFS objects và submodule URLs riêng.

Git history đạt không đồng nghĩa PR history đạt. Ghi kết quả Git và collaboration vào hai phần khác nhau trong report.

### 11.2. Đối chiếu PR metadata

Với từng PR mẫu:

- Tìm PR bằng source ID/title hoặc migration mapping nếu có.
- So sánh title, description và source/target branch.
- So sánh trạng thái open/merged/declined.
- So sánh code diff và commit range.
- Kiểm tra tác giả/reviewer có ánh xạ đúng người không.
- Kiểm tra liên kết Jira hoặc build status nếu quy trình phụ thuộc chúng.

Nếu PR status hoặc author/reviewer khác dự kiến, ghi rõ source identity, destination identity và warning từ migration plan/import job.

### 11.3. Đối chiếu comments và tasks

Đừng chỉ đếm tổng comment. Kiểm tra:

| Kiểm tra | Data Center Migration | BCMA |
| --- | --- | --- |
| PR conversation comment | Kiểm tra comment body, author và PR association. | Kiểm tra body, author và vị trí sau khi thread có thể flatten. |
| PR file/inline comment | Được liệt kê hỗ trợ; kiểm tra file path/diff context. | Không được tài liệu tách riêng rõ ràng; xác minh trên PR mẫu và report. |
| Nested replies | Kiểm tra thread structure ở đích. | Xác nhận flattening và outdated comments. |
| PR tasks | Không được liệt kê hỗ trợ. | Được chuyển; kiểm tra task state và cách hiển thị. |
| Commit comments | Không được chuyển. | Không được liệt kê hỗ trợ. |
| Attachments | Được hỗ trợ, trừ trường hợp link cross-repository có thể thiếu. | Không được chuyển. |

Một comment có thể còn text nhưng mất attachment hoặc mất vị trí inline. Một task có thể được chuyển nhưng không còn đúng cách hiển thị thread. Ghi rõ từng sai khác thay vì đánh dấu “comments pass” chung chung.

### 11.4. Đối chiếu identity và permissions

- Kiểm tra PR author/reviewer ở một số PR cũ và mới.
- Kiểm tra user inactive/deleted.
- Kiểm tra username trùng giữa các directory.
- Kiểm tra project/repository permissions bằng account thử nghiệm.
- Với Cloud, kiểm tra user invalid email được chuyển thành inactive.
- Với Cloud groups, kiểm tra group name collision và thành viên được hợp nhất.
- Với branch permissions, xác minh option migration và kết quả thực tế.

Không chỉ kiểm tra trang PR hiển thị tên người dùng. Thử đăng nhập bằng user tương ứng và xác nhận quyền trên repository/branch.

### 11.5. Đối chiếu attachments và activity

Với Data Center Migration:

- Mở attachment trong PR/comment.
- Kiểm tra attachment link trỏ tới repository khác.
- Kiểm tra PR file comments và nội dung ảnh/video.

Với BCMA:

- Không mong đợi PR attachments xuất hiện từ migration assistant.
- Đối chiếu archive thủ công đã lưu.
- Không mong đợi PR activity feed cũ được tái tạo.
- Kiểm tra liệu các sự kiện quan trọng đã được đưa vào audit archive hoặc báo cáo compliance riêng.

## 12. Xử lý dữ liệu ngoài phạm vi migration

### 12.1. Lập archive có thể tra cứu

Nếu dữ liệu không được chuyển nhưng cần giữ cho audit hoặc tra cứu:

1. Xác định dữ liệu và thời gian retention theo chính sách.
2. Dùng API/export/report được hỗ trợ hoặc yêu cầu vendor cung cấp export.
3. Lưu nội dung, author, timestamp, repository key, PR ID/URL và commit SHA khi có.
4. Với attachment, lưu file gốc, checksum, tên file và quan hệ với comment.
5. Lưu trong kho được phân quyền và backup.
6. Ghi mapping source ID → destination ID nếu đối tượng có tương ứng.
7. Thử khôi phục khả năng tra cứu từ archive trước cutover.

Archive không tương đương dữ liệu native trong giao diện Bitbucket. Đánh dấu rõ đâu là native object, đâu là bản lưu phục vụ audit.

### 12.2. PR attachments

Nếu chuyển sang Cloud, BCMA không chuyển PR attachments. Trước cutover:

- Inventory attachment theo repository/PR/comment.
- Export file gốc bằng cách được hỗ trợ.
- Ghi author, timestamp, tên file và URL source.
- Lưu checksum để kiểm tra file không bị thay đổi.
- Đưa link archive vào tài liệu migration hoặc hệ thống lưu trữ được phê duyệt.

Không tự động upload lại hàng loạt attachments vào PR mới nếu chưa kiểm tra quyền, retention và liên kết tới comment gốc.

### 12.3. Git LFS và submodules

Git LFS object không được chuyển tự động bởi hai công cụ trong bảng phạm vi:

- Data Center Migration yêu cầu migrate LFS objects riêng.
- BCMA yêu cầu migrate thủ công sau đó và cài/cấu hình Git LFS ở Cloud.

Submodule vẫn có thể xuất hiện trong Git history, nhưng URL trong file cấu hình submodule không tự được sửa cho destination. Sau khi migrate, kiểm tra từng URL và quyền truy cập của repository phụ.

### 12.4. Cấu hình lại workflow ở đích

Tạo inventory và cấu hình lại các mục như:

- Webhooks và shared secrets.
- Merge checks và merge strategies.
- Default reviewers và default tasks.
- Branching model và branch permissions nếu không được migrate.
- Build status integration.
- Access keys, HTTP tokens và CI credentials.
- Repository hooks và app settings.
- Marketplace app data hoặc custom app state.

Chạy test positive/negative sau khi cấu hình lại. Ví dụ PR đủ approval/build phải được phép merge; PR thiếu approval hoặc build fail phải bị chặn đúng policy.

## 13. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Chỉ kiểm tra commit count. | Bỏ sót PR comments, attachments và activity feed. | Lập inventory riêng cho Git và collaboration history. |
| Cho rằng mọi comment đều giống nhau. | Nhầm PR comment với commit comment/file comment. | Phân loại theo loại object và vị trí comment. |
| Cho rằng Data Center Migration chuyển tất cả PR-related data. | Mất tasks, commit comments, reactions, build status hoặc webhook. | Đọc danh sách entity supported và not migrated. |
| Cho rằng BCMA giữ nguyên thread comments. | Nested comments/tasks có thể flatten. | Test PR có nested replies và outdated comments. |
| Cho rằng BCMA giữ attachment/activity feed. | Mất tệp đính kèm và chuỗi sự kiện hoạt động. | Archive riêng trước cutover. |
| Không kiểm tra user directory. | Permission không chuyển hoặc gán nhầm cho người trùng username. | Đồng bộ directory và xác minh identity. |
| Bỏ qua inactive users. | Inactive users ở Cloud không có permissions/branch model. | Xem danh sách user và chọn cách xử lý. |
| Không kiểm tra workspace type ở Cloud. | Groups/permissions/branch permission options không khả dụng. | Dùng Atlassian-administered workspace nếu cần các tùy chọn đó. |
| Chạy nhiều BCMA plans cùng lúc. | Migration có thể fail do known issue. | Chạy một migration tại một thời điểm. |
| Cho rằng app data tự migrate. | Mất custom fields, review state hoặc report history. | Lập kế hoạch riêng với app vendor. |
| Không kiểm tra fork relationship. | PR từ fork có thể mất association. | Xử lý open PR từ fork trước migration. |
| Không lưu pre-migration report/import warnings. | Không có bằng chứng về scope và ngoại lệ. | Lưu report, archive và log vào change record. |

## 14. Bài thực hành tổng hợp

### 14.1. Bối cảnh giả định

Nhóm Platform có source Bitbucket Data Center với hai project:

- Project PAY: repository payments-api và checkout-web.
- Project PLATFORM: repository shared-pipelines.

Nhóm cân nhắc hai phương án: chuyển sang một Data Center instance mới hoặc chuyển sang Bitbucket Cloud. Repository payments-api có PR mở/đã merge, inline comments, nested replies, tasks, attachments, build statuses và Jira links.

### 14.2. Inventory PR mẫu

| PR | Trạng thái | Conversation comments | File comments | Tasks | Attachments | Reviewer |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| PAY-184 | Merged | 7 | 4 | 2 | 1 | Bob, Chen |
| PAY-201 | Open | 12 | 8 | 3 | 2 | Alice, Minh |
| PAY-219 | Declined | 3 | 1 | 0 | 0 | Chen |
| WEB-052 | Merged | 5 | 6 | 1 | 1 | Bob |

Các con số trên chỉ dùng để luyện tập. Trong bài thực tế, lấy số liệu từ source instance và pre-migration report/export.

### 14.3. Chọn phương pháp

1. Nếu đích là Data Center, chọn Data Center Migration và kiểm tra PR metadata/comments/file comments/attachments.
2. Nếu đích là Cloud, chọn BCMA và kiểm tra PR title/status/diff/comments/tasks/authors/reviewers.
3. Ghi nhận PR attachments/activity feed không được BCMA chuyển.
4. Ghi nhận commit comments/tasks/build status/webhooks/merge checks ngoài phạm vi Data Center Migration.
5. Chọn archive/manual migration cho dữ liệu bắt buộc còn lại.

### 14.4. Kiểm thử trên staging

Tạo một bản migration rehearsal với các PR đại diện:

1. PAY-184 để kiểm tra merged PR, attachments và comments.
2. PAY-201 để kiểm tra open PR, nested replies, tasks và reviewer mapping.
3. PAY-219 để kiểm tra declined status.
4. WEB-052 để kiểm tra inline comments và attachment link giữa repository.
5. Một PR có author/reviewer inactive hoặc username mapping đặc biệt.

Sau migration, so sánh:

- PR status, title, description và diff.
- Author/reviewer identity.
- Comment body, author và thread display.
- File comment position và outdated comments.
- Task count/state.
- Attachment open/download và checksum.
- Activity feed, build status và linked Jira issue.

### 14.5. Ma trận kiểm thử

| ID | Kiểm thử | Data Center Migration | BCMA |
| --- | --- | --- | --- |
| M01 | Git branches/tags/commits. | Pass nếu source/target Git data khớp. | Pass nếu Git data khớp. |
| M02 | PR title/description/status. | Kiểm tra PR metadata. | Kiểm tra các trường được liệt kê. |
| M03 | PR conversation comments. | Kiểm tra body/author/PR link. | Kiểm tra body/author và flattening. |
| M04 | PR file comments. | Kiểm tra file comments. | Xác minh sample vì docs không tách riêng rõ loại này. |
| M05 | Nested comments/tasks. | Kiểm tra cấu trúc được import. | Xác nhận flattening/outdated comments. |
| M06 | PR tasks. | Không mong đợi native migration. | Kiểm tra task count/state. |
| M07 | PR attachments. | Kiểm tra file và cross-repository links. | Không mong đợi BCMA chuyển. |
| M08 | PR activity feed. | Không nằm trong entity support list. | Không được chuyển. |
| M09 | Commit comments/file comments. | Không được chuyển. | Không được liệt kê hỗ trợ. |
| M10 | User/reviewer mapping. | Kiểm tra cùng directory và username. | Kiểm tra user selection và inactive users. |
| M11 | Permissions/groups. | Kiểm tra permission match theo username. | Kiểm tra Atlassian-administered workspace và group mapping. |
| M12 | Webhooks/merge checks/build status. | Cấu hình lại. | Cấu hình lại. |
| M13 | Git LFS. | Migrate riêng. | Migrate thủ công. |
| M14 | Fork association. | Preview fork hierarchy. | Kiểm tra association bị mất và xử lý PR từ fork. |

### 14.6. Tiêu chí đạt

Người học đạt yêu cầu khi:

- Giải thích được vì sao PR metadata không đồng nghĩa toàn bộ PR activity.
- Chọn đúng migration path theo destination.
- Xác định đúng PR comments/file comments/commit comments/tasks/attachments.
- Đọc được pre-migration report hoặc preview.
- Phát hiện được các dữ liệu cần archive hoặc reconfigure.
- Đối chiếu được identity và permissions sau migration.
- Ghi được các ngoại lệ và kết luận Go/No-Go dựa trên bằng chứng.

## 15. Checklist trước khi cutover

**Scope và nguồn dữ liệu**

- [ ] Đã xác định migration destination là Data Center hay Cloud.
- [ ] Đã chọn đúng Data Center Migration hoặc BCMA.
- [ ] Đã inventory Git repositories, branches, tags và commits.
- [ ] Đã inventory PR metadata và trạng thái.
- [ ] Đã tách PR conversation comments khỏi file comments và commit comments.
- [ ] Đã inventory PR tasks, default tasks, attachments và activity feed.
- [ ] Đã inventory build status, reactions, watchers, Jira links và app data.

**Identity và permission**

- [ ] Data Center: source/destination directory và usernames đã được đối chiếu.
- [ ] Data Center: user thiếu ở destination và username collision đã được xử lý.
- [ ] Cloud: đã chọn user migration và xử lý email không hợp lệ.
- [ ] Cloud: workspace administration type đã được xác nhận.
- [ ] Cloud: group name collision và permission merge đã được kiểm tra.
- [ ] Inactive users và branch permission association đã được đánh giá.

**Migration rehearsal**

- [ ] Data Center: preview REST endpoint và export scope đã được lưu.
- [ ] Cloud: pre-migration report và warnings đã được lưu.
- [ ] Có PR mẫu open/merged/declined và nhiều kiểu comments/tasks.
- [ ] Nested comments, outdated comments và inline comments đã được kiểm tra.
- [ ] Attachments đã được kiểm tra hoặc archive.
- [ ] Fork relationship, LFS và submodules đã có kế hoạch.
- [ ] Third-party app data có vendor/owner và kế hoạch riêng.
- [ ] BCMA chỉ chạy một migration tại một thời điểm.

**Post-migration**

- [ ] Git history và PR history được kiểm tra riêng.
- [ ] PR author/reviewer mapping chính xác.
- [ ] Comment/task counts và cách hiển thị được đối chiếu.
- [ ] Attachment archive/link được xác minh.
- [ ] Webhooks, merge checks, build status, default reviewers và hooks đã cấu hình lại.
- [ ] Permissions và branch restrictions được test positive/negative.
- [ ] Ngoại lệ được ghi trong migration report và change record.

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao Git history và PR history phải kiểm tra riêng?  
**Đáp án:** Git lưu commit/branch/tag; PR, comments, tasks, attachments và activity feed là dữ liệu cộng tác riêng của Bitbucket.

**Câu 2.** Data Center Migration phù hợp với đích nào?  
**Đáp án:** Hợp nhất instance, Server sang Data Center hoặc chuyển project/repository giữa các Data Center instance.

**Câu 3.** BCMA phù hợp với đích nào?  
**Đáp án:** Chuyển Bitbucket Server/Data Center sang Bitbucket Cloud.

**Câu 4.** Data Center Migration có chuyển PR file comments không?  
**Đáp án:** Có, entity PR File comments được liệt kê trong bảng export/import.

**Câu 5.** Data Center Migration có chuyển commit comments không?  
**Đáp án:** Không; commit comments và commit file comments nằm trong danh sách không được migrate.

**Câu 6.** Data Center Migration có chuyển PR attachments không?  
**Đáp án:** Có, nhưng attachment được tham chiếu từ một repository khác có thể không import thành công.

**Câu 7.** Data Center Migration có chuyển tasks không?  
**Đáp án:** Không; tasks và default tasks nằm trong danh sách không được migrate.

**Câu 8.** Data Center Migration có tạo user trên destination không?  
**Đáp án:** Không. Permission được ghép theo username; nên dùng cùng user directory.

**Câu 9.** BCMA chuyển những trường PR nào?  
**Đáp án:** Title, description, status, code diff, comments, tasks, authors và reviewers.

**Câu 10.** Nested comments/tasks hiển thị thế nào sau BCMA?  
**Đáp án:** Có thể bị flatten và hiển thị trong phần thân PR/right sidebar.

**Câu 11.** Nếu thiếu comment sau BCMA, cần kiểm tra đâu?  
**Đáp án:** Khu vực outdated comments của PR.

**Câu 12.** BCMA có chuyển PR attachments và activity feed không?  
**Đáp án:** Không.

**Câu 13.** BCMA có chuyển Git LFS objects tự động không?  
**Đáp án:** Không; cần migration thủ công và cấu hình Git LFS ở Cloud.

**Câu 14.** Điều gì xảy ra với fork association khi chuyển bằng BCMA?  
**Đáp án:** Repository có thể được migrate nhưng mất link/association với fork gốc.

**Câu 15.** BCMA có thể migrate groups/permissions ở mọi workspace không?  
**Đáp án:** Không. Các tùy chọn này chỉ khả dụng cho Atlassian-administered workspaces.

**Câu 16.** Inactive users có giữ permissions/branch model association khi chuyển Cloud không?  
**Đáp án:** Không; inactive users có thể được chuyển nhưng không giữ các association này.

**Câu 17.** Data Center Migration preview endpoint dùng để làm gì?  
**Đáp án:** Xem scope export trước migration; preview tính đến fork hierarchy.

**Câu 18.** Vì sao không nên chạy nhiều BCMA migrations cùng lúc?  
**Đáp án:** Atlassian ghi nhận known issue có thể khiến migration thất bại khi chạy đồng thời.

**Câu 19.** Khi nào phải làm việc với Marketplace app vendor?  
**Đáp án:** Khi app lưu dữ liệu riêng hoặc có review/policy metadata cần export/import ngoài phạm vi migration tool.

**Câu 20.** Bằng chứng tối thiểu để kết luận PR history đã được migrate tốt là gì?  
**Đáp án:** Đối chiếu PR metadata/status, author/reviewer, comment/file comment, task, attachment và các ngoại lệ với report và PR mẫu; không chỉ đếm PR.

## 17. Ghi nhớ

Phạm vi migration của Bitbucket phụ thuộc đích đến và công cụ. **Data Center Migration** giữa các instance tự quản lý hỗ trợ PR metadata, PR user info, PR comments, PR attachments và PR file comments; nhưng không chuyển commit comments, tasks, reactions, build status, webhooks, merge checks hoặc third-party app data theo bảng hỗ trợ hiện hành. **Bitbucket Cloud Migration Assistant** chuyển PR title/description/status/diff/comments/tasks/authors/reviewers, nhưng nested comments/tasks có thể flatten và PR attachments/activity feed không được chuyển. Identity cũng khác: Data Center migration ghép permissions theo username mà không tạo user; BCMA có lựa chọn user/group/permission migration trong điều kiện workspace phù hợp. Trước cutover, hãy đọc preview/pre-migration report, kiểm thử PR mẫu, archive dữ liệu ngoài scope và cấu hình lại workflow ở đích.

### Tài liệu tham khảo chính thức

- [Atlassian — Export and import projects and repositories, Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/export-and-import-projects-and-repositories-1822591900.html): phạm vi Data Center Migration, entity PR, attachments, comments, permissions, preview và dữ liệu không được chuyển.
- [Atlassian — What gets migrated with Bitbucket Cloud Migration Assistant](https://support.atlassian.com/migration/docs/what-gets-migrated-with-bitbucket-cloud-migration-assistant/): Git history, PR metadata, comments/tasks, exclusions và repository settings.
- [Atlassian — Use the Bitbucket Cloud Migration Assistant to migrate](https://support.atlassian.com/migration/docs/use-the-bitbucket-cloud-migration-assistant-to-migrate/): điều kiện phiên bản, chọn users/repositories, comment flattening, branch permissions, groups và permissions.
- [Atlassian — Bitbucket pre-migration checklist](https://support.atlassian.com/migration/docs/plan-your-bitbucket-server-to-cloud-migration/): chuẩn bị source, dữ liệu hỗ trợ, user/group strategy và Marketplace apps.
- [Atlassian — Cloud migration methods for Bitbucket](https://support.atlassian.com/migration/docs/cloud-migration-methods-for-bitbucket/): so sánh các phương pháp migration cho Bitbucket.
