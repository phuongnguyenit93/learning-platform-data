# Diễn tập, chốt thời điểm chuyển đổi, kiểm tra và chuẩn bị quay lui

## 1. Mục tiêu bài học

Một lần chuyển Bitbucket sang nền tảng mới không kết thúc khi công cụ báo migration complete. Nhóm cần chứng minh dữ liệu đã chuyển đúng, quyền truy cập không bị mở rộng, developer có thể clone/push, pull request và code review hoạt động, CI/CD nhận đúng repository, và người dùng biết thời điểm bắt đầu làm việc trên hệ thống mới.

**Diễn tập migration** giúp đo thời gian thực tế và phát hiện lỗi trước production. **Cutover** là khoảng thời gian chuyển nguồn dữ liệu có thẩm quyền từ Bitbucket Server/Data Center sang Bitbucket Cloud. **Rollback plan** mô tả điều kiện dừng, cách quay lại nguồn cũ và cách xử lý các thay đổi phát sinh sau khi Cloud bắt đầu nhận dữ liệu mới.

Bài học thuộc chương **Di chuyển** của module `COLLABORATION_BITBUCKET`. Trọng tâm là chuyển từ Bitbucket Server/Data Center sang Bitbucket Cloud bằng Bitbucket Cloud Migration Assistant (BCMA), nhưng các nguyên tắc rehearsal, freeze, kiểm tra và quay lui cũng hữu ích khi dùng Git importer hoặc mirror/push.

Sau bài, bạn có thể:
- Phân biệt rehearsal, production migration, cutover, hypercare và rollback.
- Xây dựng test matrix cho repository, branches, tags, PRs, users, permissions, LFS, submodules, webhooks và CI.
- Đo thời gian migration, xác định downtime và lập buffer cho production.
- Viết runbook có người phụ trách, thời lượng, dependency, bằng chứng và điều kiện dừng.
- Xác định tiêu chí Go/No-Go trước khi mở Cloud cho người dùng.
- Lập lịch thông báo, freeze source, backup và chuyển quyền ghi.
- Thực hiện kiểm tra sau migration bằng Git, Bitbucket UI/API, pipeline và UAT.
- Phân biệt lỗi migration có thể chạy lại với lỗi cần khôi phục hoặc liên hệ Atlassian Support.
- Chuẩn bị phương án quay lại Data Center khi Cloud chưa nhận thay đổi mới.
- Xử lý tình huống Cloud đã có commit, PR hoặc cấu hình mới sau cutover.
- Duy trì một hệ thống có thẩm quyền duy nhất, tránh split-brain và dual-write.

> **Phạm vi:** Bài dùng kịch bản classic migration từ Bitbucket Data Center sang Bitbucket Cloud bằng BCMA. Hai môi trường không tự đồng bộ sau khi migration bắt đầu; thay đổi tiếp tục phát sinh ở Data Center không tự xuất hiện trên Cloud. Không có nút rollback một chạm để đảo ngược toàn bộ migration. Phải định nghĩa rõ nguồn có thẩm quyền, cách bảo toàn thay đổi và người có quyền quyết định quay lui trước ngày cutover.

## 2. Các khái niệm trong một lần chuyển đổi

| Giai đoạn | Ý nghĩa | Kết quả cần có |
| --- | --- | --- |
| Rehearsal / test migration | Diễn tập trên Cloud test workspace hoặc site riêng | Thời lượng, lỗi, test evidence, runbook đã chỉnh |
| UAT | Người dùng đại diện thử các tác vụ hằng ngày | Xác nhận workflow và các điểm khác biệt |
| Production migration | Chạy migration trên phạm vi production đã duyệt | Repository và dữ liệu được chuyển tới Cloud |
| Cutover | Freeze source, chạy bước cuối, xác minh và chuyển người dùng | Cloud trở thành hệ thống ghi chính thức |
| Hypercare | Giai đoạn hỗ trợ tăng cường sau khi mở Cloud | Lỗi được triage nhanh, người dùng hoạt động ổn định |
| Rollback | Dừng việc chuyển đổi và quay lại hệ thống trước đó theo runbook | Nguồn cũ được khôi phục làm hệ thống có thẩm quyền |
| Roll-forward | Sửa lỗi trên Cloud và tiếp tục vận hành ở đích | Cloud được giữ làm hệ thống chính |

Rehearsal là hoạt động kiểm tra trước production; nó không thay thế backup. UAT là kiểm tra tác vụ thực tế với người dùng; nó không chỉ là việc quản trị viên nhìn thấy repository trong Cloud. Rollback là một quyết định vận hành có điều kiện; nó không đồng nghĩa nhấn Stop trong BCMA.

### 2.1. Một hệ thống có thẩm quyền tại mỗi thời điểm

Trong cutover, nhóm phải biết nơi nào là nguồn chính thức để tạo commit, mở PR và thay đổi cấu hình.

```text
Trước cutover:
  Bitbucket Data Center = hệ thống ghi chính
  Bitbucket Cloud       = môi trường thử nghiệm / chưa mở ghi

Trong freeze:
  Data Center            = read-only
  Cloud                  = đang migration / kiểm tra

Sau Go-Live:
  Bitbucket Data Center = read-only / giữ để đối soát
  Bitbucket Cloud       = hệ thống ghi chính

Nếu rollback trước khi Cloud nhận thay đổi:
  Bitbucket Data Center = khôi phục quyền ghi
  Bitbucket Cloud       = khóa ghi, giữ để điều tra
```

Không cho phép hai môi trường cùng nhận thay đổi trong khi không có quy trình đồng bộ được thiết kế và kiểm soát. Nếu developer push vào cả hai phía, hai lịch sử có thể phân kỳ và không còn một nguồn dữ liệu chuẩn để đối soát.

## 3. Lập kế hoạch rehearsal

### 3.1. Rehearsal phải giống production ở những điểm quan trọng

Một lần diễn tập có giá trị cần sử dụng:
- Phiên bản Bitbucket Server/Data Center và BCMA tương thích với production.
- Cấu hình migration plan, workspace type và các lựa chọn user/group tương tự production.
- Tập repository đại diện theo kích thước, hoạt động và cấu trúc.
- Mạng, băng thông và quyền truy cập tương tự điều kiện cutover.
- Cùng quy trình xác minh, thông báo, freeze và chuyển CI/CD.
- Người phụ trách thực tế sẽ tham gia production migration.

Nếu dùng Cloud trial/sandbox, kiểm tra xem plan và tính năng có khác destination production không. Không dùng sandbox có nhiều quyền hơn production để kết luận rằng permission migration chắc chắn hoạt động giống nhau.

### 3.2. Chọn repository đại diện

Không chỉ diễn tập với một repository nhỏ và sạch. Chọn mẫu có các đặc điểm khác nhau:

| Nhóm mẫu | Ví dụ | Mục tiêu kiểm tra |
| --- | --- | --- |
| Repository nhỏ | Source code ít branch, không LFS | Kiểm tra luồng migration cơ bản |
| Repository lớn | Monorepo hoặc lịch sử dài | Đo thời gian, dung lượng, timeout |
| Repository nhiều branch/tag | Release branches và tags lâu năm | Kiểm tra refs và default branch |
| Repository nhiều PR | Open, merged, declined PR | Kiểm tra PR history, diff, comment, task |
| Repository có fork | Origin và personal/project forks | Kiểm tra phạm vi fork, liên kết và PR từ fork |
| Repository có LFS | Assets, media hoặc binary | Kiểm tra LFS objects ngoài Git data |
| Repository có submodules | File .gitmodules trỏ sang repo khác | Kiểm tra URL và credential sau migration |
| Repository nhạy cảm | Source nội bộ, secrets được quản lý | Kiểm tra visibility, group và permissions |
| Repository CI-intensive | Nhiều pipeline/build/deploy | Kiểm tra runner, variables, webhook và status |

Nên chọn ít nhất một repository có mỗi đặc điểm quan trọng trong inventory. Nếu một loại dữ liệu không tồn tại ở source, ghi rõ là không áp dụng thay vì bỏ qua trong test report.

### 3.3. Lập baseline trước rehearsal

Ghi lại số liệu source tại một thời điểm xác định:
- Tổng số project và repository trong phạm vi.
- Số branch, tag và default branch theo repository.
- Commit SHA của các release hoặc mốc quan trọng.
- Số PR theo trạng thái open, merged và declined.
- Số comment/task và mẫu PR có reviewer.
- Danh sách users/groups và permission hiệu lực.
- Git LFS usage, danh sách LFS pointer và các object cần thiết.
- Submodule paths và URL.
- Webhooks, merge checks, default reviewers, branch restrictions.
- CI jobs, pipeline variables, deployment environments và service accounts.
- Jira links, app integrations và Marketplace apps.
- Repository visibility và project membership.

Baseline là điểm so sánh trước/sau. Không chỉ ghi “đã có 40 repository”; hãy giữ danh sách slug, SHA, trạng thái PR và permission matrix để điều tra được chênh lệch.

### 3.4. Xác định mục tiêu rehearsal

Trước khi bắt đầu, đặt câu hỏi cần trả lời:
1. Có thể hoàn tất migration với phạm vi và tốc độ upload hiện tại không?
2. Thời gian chạy công cụ là bao lâu?
3. Bao lâu để kiểm tra repository và PR?
4. Bao lâu để tái tạo webhooks, merge checks, reviewers và CI?
5. Người dùng cần bao lâu để đăng nhập và hoàn tất UAT?
6. Có thể đưa hệ thống về trạng thái read-only hoặc khôi phục quyền ghi đúng thời điểm không?
7. Nếu BCMA thất bại giữa chừng, nhóm có thể nhận diện dữ liệu đã chuyển một phần không?
8. Nếu Cloud đã nhận thay đổi mới, nhóm sẽ xử lý thế nào?

Rehearsal nên chạy từ bước chuẩn bị đến khi UAT kết thúc, không dừng ngay khi BCMA báo complete.

## 4. Diễn tập migration từ đầu đến cuối

### 4.1. Chuẩn bị test workspace

1. Tạo workspace Cloud test riêng, không dùng workspace production làm nơi thử.
2. Xác định plan và user access phù hợp với kịch bản production.
3. Chuẩn bị Atlassian Administration, domain, SSO/SCIM nếu tổ chức dùng.
4. Kiểm tra user email, group name, slug và project mapping.
5. Cài BCMA phiên bản tương thích với source.
6. Kiểm tra network/outbound access từ source tới Atlassian.
7. Chuẩn bị test users đại diện cho admin, developer, reviewer và read-only user.
8. Ghi lại ngày giờ, BCMA version, source version và migration plan name.

Không dùng dữ liệu production nhạy cảm trong môi trường test nếu chưa được phê duyệt. Có thể chọn project/repository đại diện đã được làm sạch hoặc dùng quy trình masking phù hợp.

### 4.2. Chạy pre-migration checks

Trong BCMA:
1. Kết nối source instance với Cloud workspace.
2. Chọn project/repository mẫu.
3. Chọn user/group/permission options theo thiết kế.
4. Đọc toàn bộ warning và blocker.
5. Lưu pre-migration report hoặc ghi lại chi tiết từng lỗi.
6. Sửa blocker và refresh checks.
7. Chỉ chạy khi owner chấp nhận các warning còn lại.

Không coi dấu tick xanh ở mọi mục là bằng chứng rằng mọi cấu hình ngoài phạm vi BCMA sẽ tự chuyển. Webhooks, merge checks, default reviewers, CI integrations, LFS và các app data cần test riêng.

### 4.3. Chạy migration và ghi thời gian

Ghi lại các mốc:
- Thời điểm bắt đầu.
- Thời điểm BCMA chuyển từng repository hoặc nhóm dữ liệu.
- Thời điểm kết thúc.
- Thời gian chờ xử lý lỗi.
- Thời gian tạo lại cấu hình thủ công.
- Thời gian kiểm tra Git/PR/permissions.
- Thời gian UAT và thời gian cần để khắc phục.

BCMA có thể hoàn tất migration nhưng vẫn trả lỗi cho một số mục. Phải mở Cloud workspace, kiểm tra từng repository và ghi lại kết quả. Một trạng thái complete with errors không phải là một lần rehearsal đạt toàn bộ acceptance criteria.

### 4.4. Rehearsal thất bại giữa chừng

Nếu cần Stop migration:
- Ghi lại job, repository đã hoàn tất và repository chưa hoàn tất.
- Lưu lỗi, logs, timestamps và support ZIP nếu cần.
- Không chạy lại ngay khi chưa hiểu dữ liệu partial ở destination.
- Kiểm tra repository đã tồn tại ở Cloud và liệu chúng đã được sửa đổi hay chưa.
- Chỉ xóa repository partial khi runbook xác nhận có thể xóa an toàn và không có dữ liệu mới cần giữ.
- Nếu source/destination đã thay đổi hoặc trạng thái không rõ, dừng và nhờ Atlassian Support hướng dẫn.

BCMA ghi rõ Stop sẽ yêu cầu bắt đầu lại migration trong tương lai; dữ liệu đã migrate một phần có thể vẫn còn trong Cloud workspace. Với các repository chưa được cập nhật từ lần thử trước, có thể tiếp tục mà không xóa; nếu chúng đã thay đổi, cần xử lý xung đột trước khi chạy lại.
## 5. Xác minh kết quả rehearsal

### 5.1. Kiểm tra Git repository

Dùng một máy sạch để clone repository Cloud:

```bash
git clone <cloud-repository-url>
cd <repository-folder>

# Branches và remote refs
git branch -a
git ls-remote origin

# Tags
git tag --list

# Commit history
git log --oneline --decorate -30

# So sánh commit quan trọng
git rev-parse <release-tag-or-branch>
```

Đối chiếu source và Cloud:
- Default branch đúng.
- Các branch cần thiết tồn tại.
- Tags và release refs có SHA mong đợi.
- Commit history có thể truy cập.
- Clone/fetch hoạt động bằng SSH và HTTPS theo phương thức tổ chức sử dụng.
- Người dùng không có quyền ghi không thể push.

Nếu dùng mirror/import thay vì BCMA, phạm vi metadata sẽ khác. Không áp dụng tiêu chí PR history của BCMA cho một Git-only import.

### 5.2. Kiểm tra pull request

Chọn PR đại diện cho:
- Open PR chưa review.
- Open PR có nhiều reviewer/comment/task.
- Merged PR gắn với commit release.
- Declined PR còn giá trị tra cứu.
- PR có file diff lớn hoặc generated files.
- PR từ fork nếu có.

Kiểm tra title, description, source/target branch, status, diff, author, reviewer, comments và tasks theo khả năng của migration method. Ghi nhận các khác biệt hiển thị, comment cũ hoặc attachment không được chuyển.

### 5.3. Kiểm tra user và permissions

Thử bằng tài khoản thực tế thuộc từng vai trò:
- Workspace/repository administrator.
- Project administrator.
- Developer có Write access.
- Reviewer chỉ có Read access.
- User thuộc group đồng bộ qua IdP/SCIM.
- Service account hoặc bot.

Thực hiện:
- Đăng nhập và truy cập repository được cấp quyền.
- Truy cập repository không được cấp quyền và xác nhận bị từ chối.
- Clone/pull theo quyền Read.
- Push thử trong repository test theo quyền Write.
- Mở PR, review, comment và merge theo quyền.
- Kiểm tra group membership và effective permissions.

Không xác minh quyền chỉ bằng danh sách group. Permission hiệu lực có thể đến từ workspace, project, repository hoặc group khác; cần kiểm tra hành động thực tế bằng user đại diện.

### 5.4. Kiểm tra tích hợp và cấu hình

- Tạo lại webhooks và kiểm tra delivery response.
- Cấu hình default reviewers và branch restrictions.
- Cấu hình merge checks; thử PR vi phạm rule để xác minh merge bị chặn.
- Kết nối Jira và kiểm tra commit/branch/PR association.
- Cập nhật CI credentials, SSH keys và repository URLs.
- Chạy pipeline build/test/deploy trên branch thử.
- Kiểm tra artifacts, caches, deployment environments và environment permissions.
- Cài lại Marketplace apps có Cloud equivalent và kiểm tra dữ liệu app.
- Kiểm tra Git LFS objects và recursive submodule clone.
- Xác minh audit log, SSO, SCIM và quy trình offboarding.

### 5.5. Kiểm tra thao tác hằng ngày bằng UAT

Mời đại diện từ từng nhóm thực hiện các tác vụ thật:
1. Clone repository mới.
2. Tạo branch và push commit.
3. Tạo pull request.
4. Yêu cầu reviewer và nhận review.
5. Thêm comment/task và resolve task.
6. Chạy CI và đọc build result.
7. Sửa code sau review và push commit mới.
8. Merge theo merge checks.
9. Xem commit/PR liên kết với Jira issue.
10. Tạo release tag hoặc chạy deployment thử nếu thuộc phạm vi.

Ghi lại người thử, bước thực hiện, kết quả mong đợi, kết quả thực tế, ảnh/log bằng chứng và mức độ nghiêm trọng. UAT nên có cả power users và người dùng ít thao tác để phát hiện vấn đề về giao diện, URL, quyền và tài liệu onboarding.

## 6. Xây dựng test matrix và acceptance criteria

### 6.1. Test matrix

| ID | Nhóm | Kịch bản | Kết quả mong đợi | Bằng chứng |
| --- | --- | --- | --- | --- |
| GIT-01 | Git | Clone repository mẫu | Clone hoàn tất, checkout đúng default branch | Log clone, SHA |
| GIT-02 | Git | So sánh branch/tag | Refs quan trọng khớp baseline | Lệnh git ls-remote, tag list |
| GIT-03 | Git | Fetch commit release cũ | Commit lịch sử đọc được | Commit SHA |
| GIT-04 | Git | User Read thử push | Push bị từ chối | Terminal output |
| PR-01 | PR | Mở PR mẫu | Title, description, branches và status đúng | PR URL |
| PR-02 | PR | Review/comment/task | Reviewer, comments và tasks hiển thị đúng theo scope | PR screenshot |
| PR-03 | PR | Merge PR | Merge policy được thực thi | Merge result |
| IAM-01 | IAM | Developer đăng nhập | Được truy cập đúng repository | User/test record |
| IAM-02 | IAM | User ngoài phạm vi truy cập repo | Bị từ chối | Access denied |
| IAM-03 | IAM | User Read thử push | Không thể ghi | Git error |
| LFS-01 | LFS | Clone file LFS | Binary thật được tải, không chỉ pointer | File hash/size |
| SUB-01 | Submodule | Recursive clone | Submodule URL và credential hoạt động | Clone log |
| CI-01 | CI | Chạy build/test | Pipeline thành công | Build URL |
| CI-02 | CI | Push branch/PR | Trigger đúng event, không chạy trùng | Pipeline history |
| WEB-01 | Webhook | Gửi test event | Endpoint nhận và phản hồi thành công | Delivery log |
| SEC-01 | Security | Kiểm tra secret | Không lộ token/key trong logs/repo | Security scan |
| JIRA-01 | Integration | Mở issue có commit key | Development panel hiển thị dữ liệu đúng | Jira issue URL |
| OPS-01 | Operations | Thử freeze source | User thường không thể push/merge | Permission diff, push denied |
| OPS-02 | Operations | Restore quyền source | Quyền trở lại đúng baseline | Permission diff |
| DR-01 | Recovery | Thực hiện tabletop rollback | Team biết trigger, owner, thao tác và data handling | Exercise record |

### 6.2. Tiêu chí nghiệm thu rehearsal

Đặt tiêu chí cụ thể trước khi chạy. Ví dụ:
- 100% repository trong phạm vi thử nghiệm được nhận diện và có trạng thái rõ.
- 100% default branch và release refs quan trọng khớp baseline.
- Không có lỗi mất dữ liệu ở repository hoặc PR được đánh dấu critical.
- Các vai trò truy cập đúng phạm vi; không có quyền ghi ngoài dự kiến.
- Git LFS và submodules có thể lấy nội dung thực tế.
- Các pipeline và webhook trọng yếu hoạt động.
- Các merge checks bắt buộc được thực thi.
- UAT không còn lỗi P0/P1 chưa có phương án xử lý.
- Thời lượng rehearsal và cutover nằm trong cửa sổ downtime được phê duyệt.
- Backup và rollback rehearsal có bằng chứng hoàn thành.

Đây là ví dụ acceptance criteria. Chủ sở hữu hệ thống phải điều chỉnh theo RTO, RPO, số repository và mức độ quan trọng của dịch vụ. Không lấy một tỷ lệ tổng thể tốt để che giấu một repository quan trọng bị lỗi.

### 6.3. Phân loại lỗi

| Mức | Ví dụ | Quyết định |
| --- | --- | --- |
| P0 – Critical | Mất dữ liệu, lộ quyền truy cập nhạy cảm, source và Cloud cùng nhận ghi không kiểm soát | No-Go, dừng cutover |
| P1 – High | Không thể clone/push, PR quan trọng không truy cập, CI release không chạy | No-Go cho đến khi sửa hoặc có biện pháp được owner phê duyệt |
| P2 – Medium | Một webhook ít quan trọng lỗi, một số metadata hiển thị khác | Có thể chấp nhận nếu có owner, workaround và deadline |
| P3 – Low | Khác biệt UI, bookmark hoặc tài liệu onboarding | Ghi nhận và xử lý trong hypercare |

Một lỗi P2/P3 không tự động được bỏ qua. Người chịu trách nhiệm nghiệp vụ cần xác nhận tác động và chấp nhận rủi ro bằng văn bản.

## 7. Đo thời lượng và xác định cửa sổ cutover

### 7.1. Tính tổng thời gian, không chỉ thời gian BCMA chạy

Tổng downtime thực tế có thể bao gồm:

```text
Tổng cutover window =
  thông báo và khóa thay đổi
  + backup / xác nhận backup
  + kiểm tra cuối source
  + chạy production migration
  + cấu hình thủ công sau migration
  + kiểm tra dữ liệu và quyền
  + UAT nhanh / smoke tests
  + chuyển remote URLs và CI
  + buffer xử lý lỗi
  + quyết định Go/No-Go
```

Nếu BCMA chạy 90 phút nhưng tái tạo webhooks, merge checks và kiểm tra CI mất thêm 3 giờ, cửa sổ cutover phải phản ánh toàn bộ 4,5 giờ cộng buffer.

### 7.2. Dùng rehearsal để ước lượng

Ghi thời gian cho từng loại repository:
- Repository nhỏ.
- Repository trung bình.
- Repository lớn.
- Repository có LFS.
- Fork hierarchy.
- Repository nhiều PR.

Không ngoại suy đơn giản bằng cách nhân tổng thời gian của một repository với số lượng repository. Migration có thể bị ảnh hưởng bởi upload bandwidth, API throttling, concurrency, số PR và workload của source. BCMA có thể cần chạy theo từng migration và Atlassian khuyến nghị chỉ chạy một migration tại một thời điểm.

### 7.3. Chọn thời điểm

Chọn khung giờ:
- Ít developer và CI jobs hoạt động.
- Có đầy đủ admin, network, identity, CI/CD và business owners.
- Có thời gian cho UAT sau migration.
- Có thể duy trì support/on-call trong hypercare.
- Không trùng release lớn, freeze tài chính hoặc thời điểm cao điểm nghiệp vụ.

Nếu cửa sổ không đủ để chạy migration, kiểm tra và quyết định, hãy dời lịch. Không cắt bỏ validation chỉ để kịp thời điểm công bố.

### 7.4. Buffer và điểm dừng

Runbook nên có:
- Thời gian dự kiến từng bước.
- Thời gian tối đa được phép cho từng bước.
- Mốc phải đưa ra quyết định Go/No-Go.
- Buffer xử lý lỗi.
- Thời điểm cuối cùng có thể rollback mà vẫn đáp ứng RTO.
- Người có quyền kéo dài freeze hoặc hủy cutover.

Đặt deadline rõ cho từng bước để tránh trạng thái source bị freeze vô thời hạn trong khi không ai quyết định.

## 8. Chuẩn bị runbook production

Runbook là tài liệu điều hành chính trong cutover. Mỗi bước phải có người chịu trách nhiệm, người xác minh, thời lượng, dependency, thao tác, kết quả mong đợi và phương án nếu thất bại.

### 8.1. Vai trò

| Vai trò | Trách nhiệm |
| --- | --- |
| Migration lead | Điều phối timeline, họp Go/No-Go, quyết định dừng theo thẩm quyền |
| Bitbucket DC admin | Backup, freeze, BCMA, source permission và logs |
| Cloud admin | Workspace, user/group, repository permissions, merge checks |
| Git owner | Đối chiếu branches/tags/commits, LFS và submodules |
| CI/CD owner | Credentials, webhooks, pipeline, runner và deployment |
| Identity/security owner | SSO/SCIM, group mapping, secrets và audit |
| Business owner | Chấp nhận rủi ro nghiệp vụ, UAT và phê duyệt cutover |
| Communications lead | Thông báo freeze, URL mới, trạng thái và hướng dẫn |
| Incident commander | Điều phối rollback/roll-forward nếu có sự cố |

Một người có thể kiêm nhiều vai trò ở tổ chức nhỏ, nhưng mỗi nhiệm vụ cần một owner rõ ràng.

### 8.2. Runbook cần có

- Migration scope và source/destination URLs.
- Danh sách project/repository và owner.
- Phiên bản Bitbucket/BCMA.
- Baseline và pre-migration report.
- Backup locations, thời điểm và người xác nhận.
- Thời gian bắt đầu/kết thúc từng bước.
- Các lệnh và thao tác cần chạy.
- Quy trình freeze/unfreeze.
- Tiêu chí Go/No-Go.
- Danh sách test và bằng chứng cần thu thập.
- Thứ tự bật integrations, CI và webhook.
- Rollback triggers, owner và steps.
- Support contacts và escalation path.
- Thông báo người dùng và hypercare roster.

### 8.3. Ví dụ dòng runbook

| Thứ tự | Bước | Owner | Dependency | Thời lượng dự kiến | Bằng chứng |
| ---: | --- | --- | --- | --- | --- |
| 1 | Gửi thông báo maintenance | Communications | Lịch đã duyệt | 10 phút | Announcement URL |
| 2 | Xác nhận source backup | DC admin | Backup hoàn tất | 15 phút | Backup ID/checksum |
| 3 | Freeze source writes | DC admin | Người dùng đã thông báo | 20 phút | Permission diff, push denied |
| 4 | Chạy BCMA production plan | Migration lead/DC admin | Preflight pass | Theo rehearsal | BCMA job report |
| 5 | Xác minh Git và PR | Git owner | Migration complete | Theo test matrix | SHA/PR evidence |
| 6 | Cấu hình permissions/integrations | Cloud/CI/security | Data available | Theo rehearsal | Access/pipeline logs |
| 7 | Smoke test và UAT nhanh | Test owners | Config complete | Theo rehearsal | Test results |
| 8 | Go/No-Go | Business owner/lead | Tất cả evidence | 15 phút | Decision record |
| 9 | Công bố Cloud URL | Communications | Go decision | 10 phút | Announcement |
| 10 | Bắt đầu hypercare | All owners | Cloud live | Theo lịch | Incident channel |

Thời lượng trên chỉ là ví dụ để điền runbook. Dùng số đo từ rehearsal để thay thế, không dùng bảng này làm cam kết thời gian chung.
## 9. Chuẩn bị freeze và backup trước cutover

### 9.1. Thông báo freeze

Thông báo trước cho:
- Developer và reviewer.
- Repository/project admins.
- CI/CD owners và service accounts.
- Security/identity team.
- Jira/Confluence admins nếu tích hợp.
- Product owners và release managers.
- Helpdesk/on-call.

Nêu rõ:
- Ngày giờ bắt đầu và kết thúc freeze.
- Hành động bị khóa: push, merge, tạo repo, thay đổi permissions, webhook/config changes.
- Cách xử lý commit chưa push.
- URL/status page trong thời gian migration.
- Kênh báo sự cố.
- Khi nào được phép tiếp tục làm việc trên Cloud.

### 9.2. Đóng băng thay đổi và backup

Trước production migration:
1. Yêu cầu developer push các thay đổi còn giữ.
2. Ghi nhận các branch/PR còn hoạt động.
3. Tạm dừng CI jobs có thể push tag, cập nhật branch hoặc thay đổi repository.
4. Tạm dừng bot/automation ghi vào source.
5. Tạo backup nhất quán cho Bitbucket home/shared home và database theo hướng dẫn phiên bản đang dùng.
6. Nếu dùng Mesh, bao gồm home của từng Mesh node theo backup strategy.
7. Kiểm tra backup job thành công, dung lượng và khả năng restore.
8. Lưu snapshot metadata, logs và permission inventory.
9. Xác nhận người có quyền phục hồi backup và thời gian dự kiến.

Không chỉ lưu file backup rồi giả định có thể restore. Cần có bằng chứng kiểm tra integrity và đã từng thử restore trong staging.

### 9.3. Đưa Bitbucket Data Center về trạng thái read-only

Bitbucket Data Center quản lý quyền theo nhiều lớp: global, project và repository. Project permissions có thể được kế thừa xuống repositories; repository permissions có thể bổ sung hoặc điều chỉnh quyền. Với cutover, phải kiểm tra cả quyền trực tiếp và quyền qua group.

Một quy trình freeze có kiểm soát:

1. Export hoặc ghi nhận permission matrix hiện tại ở global/project/repository.
2. Giữ một nhóm admin vận hành nhỏ có thể điều khiển migration.
3. Gỡ quyền Write/Admin khỏi user/group thông thường ở project và repository theo danh sách đã duyệt.
4. Kiểm tra các quyền kế thừa từ project và các nhóm được đồng bộ từ LDAP/IdP.
5. Tạm dừng service accounts, bots, CI jobs và automation có thể push/merge.
6. Kiểm tra các credential SSH/HTTP và đường ghi từ hệ thống ngoài.
7. Dùng một tài khoản developer thông thường thử push và merge; xác nhận thao tác ghi bị từ chối.
8. Dùng tài khoản Read xác nhận clone/fetch vẫn hoạt động nếu quy trình cần người dùng tra cứu.
9. Ghi lại thời điểm freeze và người xác minh.

Permission Read trong Bitbucket Data Center cho phép browse/clone/pull và thao tác PR đọc/comment; nó không cho phép push hoặc merge. Write và Admin có quyền push/merge, nên phải rà soát cả hai cấp permission. Không giả định rằng đổi một repository permission sẽ loại bỏ Write được kế thừa từ project.

Không sửa trực tiếp database hoặc repository filesystem để ép read-only. Nếu tổ chức dùng maintenance mode, reverse proxy hoặc firewall rule để chặn ghi, hãy thử nghiệm trước và giữ lối truy cập admin cần thiết.

### 9.4. Xác minh freeze có hiệu lực

Dùng ít nhất ba phép thử:
- User developer không thể push commit.
- User developer không thể merge PR.
- Service account/CI không thể ghi vào source.

Kiểm tra thêm repository creation, tag push và automation tạo release. Một banner “đang bảo trì” không ngăn Git client hoặc bot ghi dữ liệu; phải kiểm chứng quyền thực tế.

### 9.5. Giữ nguyên bằng chứng trước freeze

Ghi lại:
- Thời gian commit cuối cùng được chấp nhận ở source.
- Default branch SHA theo repository.
- Branch/tag refs.
- PR đang mở.
- Permission export.
- Webhook endpoints và trạng thái.
- CI pipeline runs đang chạy hoặc đang chờ.
- LFS usage và danh sách object quan trọng.

Dữ liệu này giúp so sánh khi migration hoàn tất hoặc khi phải quay lui.

## 10. Chốt Go/No-Go trước khi chạy production

### 10.1. Điều kiện Go

Chỉ cho phép chạy production khi:
- Rehearsal end-to-end đã hoàn thành và có biên bản.
- UAT của đại diện các nhóm đã đạt.
- BCMA version và source version tương thích.
- Pre-migration blockers đã được giải quyết.
- Warnings còn lại có owner chấp nhận và workaround.
- Repository inventory và migration scope đã được phê duyệt.
- Cloud workspace/plan/users/groups đã sẵn sàng.
- Backup source đã được xác minh.
- Freeze plan và rollback plan đã được diễn tập.
- Cutover window có đủ thời gian theo rehearsal và buffer.
- Tất cả owner/on-call cần thiết có mặt.
- Không có release hoặc thay đổi lớn xung đột với lịch.

### 10.2. Điều kiện No-Go

Dừng trước production migration nếu:
- Backup không thành công hoặc chưa thể chứng minh khả năng restore.
- Repository quan trọng không thể migrate trong rehearsal.
- Permission có thể mở quyền ngoài dự kiến.
- LFS objects hoặc submodules quan trọng chưa có phương án.
- CI/CD không thể truy cập repository đích.
- UAT còn lỗi P0/P1.
- Không đủ thời gian để kiểm tra sau migration.
- Không có owner quyết định rollback.
- Chưa có cách khóa ghi ở source và xác minh freeze.
- Destination có dữ liệu xung đột hoặc không có chỗ xử lý partial migration.

### 10.3. Ghi quyết định

Quyết định Go/No-Go phải ghi:
- Ngày giờ.
- Người tham dự.
- Phạm vi migration.
- Blockers/warnings còn lại.
- Backup reference.
- Rollback owner.
- Thời điểm quyết định tiếp theo.
- Chữ ký/approval của business owner và migration lead.

Không chuyển sang production chỉ vì đã đặt lịch. Nếu một dependency quan trọng không đạt, dời cutover và giữ source hoạt động theo trạng thái bình thường.

## 11. Thực hiện production cutover

### 11.1. Trước giờ freeze

- Nhắc lại thời gian maintenance.
- Xác nhận tất cả developer đã push thay đổi.
- Kiểm tra source và Cloud workspace.
- Xác nhận backup mới nhất.
- Kiểm tra BCMA plan đã lưu đúng workspace và scope.
- Chuẩn bị danh sách owner và kênh incident.
- Xác nhận không có migration job khác đang chạy.

### 11.2. Bắt đầu cutover

1. Gửi thông báo freeze.
2. Dừng hoặc drain CI jobs có khả năng ghi.
3. Áp dụng permission freeze ở Data Center.
4. Thử push/merge bằng tài khoản thường và service account.
5. Ghi commit SHA cuối cùng ở source.
6. Xác nhận backup và rollback owner.
7. Kiểm tra lại migration plan, project/repository scope và warning.
8. Chạy BCMA production migration.
9. Theo dõi từng repository, status, logs và error details.
10. Không chạy đồng thời một migration BCMA thứ hai.
11. Sau khi job kết thúc, mở Cloud workspace và xác minh dữ liệu.
12. Cấu hình permissions, branch rules, webhooks, merge checks, Jira, CI/CD và các tích hợp còn thiếu.
13. Chạy smoke tests và UAT nhanh.
14. Tổ chức Go/No-Go cuối trước khi mở Cloud cho toàn bộ người dùng.

### 11.3. Trạng thái migration

| Kết quả | Hành động |
| --- | --- |
| Success | Vẫn phải kiểm tra Git, PR, permissions và integrations |
| Success with errors | Mở Cloud workspace, kiểm tra từng mục, ghi lỗi và quyết định sửa/Support trước khi mở |
| Failed | Giữ source frozen hoặc quay lại theo rollback decision; lưu report/ZIP và liên hệ Support khi cần |
| Stopped | Xác định repository partial, kiểm tra destination trước khi chạy lại |

Không dùng trạng thái job làm tiêu chí nghiệm thu duy nhất. Một repository có thể migrate thành công nhưng thiếu dữ liệu ngoài phạm vi hoặc cấu hình tích hợp chưa được tái tạo.

### 11.4. Go-Live

Chỉ sau khi có quyết định Go:
- Cho phép người dùng đăng nhập Cloud.
- Cấp quyền theo group và repository.
- Cập nhật remote URLs và hướng dẫn clone mới.
- Bật pipeline/webhook theo thứ tự đã thử.
- Theo dõi push, PR, build và deployment đầu tiên.
- Gửi thông báo Cloud là hệ thống ghi chính thức.
- Giữ Data Center read-only trong rollback window đã xác định.
- Không mở lại quyền ghi ở Data Center trong khi Cloud đang là nguồn chính.

## 12. Kiểm tra sau migration và hypercare

### 12.1. Smoke tests

Chạy ngay sau khi cấu hình xong:
- Clone một repository quan trọng.
- Fetch branch/tag.
- Push branch thử theo quyền.
- Mở PR và chạy reviewer flow.
- Xác minh merge checks.
- Chạy CI pipeline.
- Kiểm tra webhook delivery.
- Xác minh Jira link.
- Clone repository có LFS.
- Clone repository có submodule.
- Kiểm tra user Read không thể push.
- Kiểm tra admin có thể quản lý repository và permissions.

### 12.2. Theo dõi các tín hiệu

Trong hypercare, theo dõi:
- Clone/fetch/push latency và failure rate.
- PR creation, review, merge errors.
- Permission denied hoặc unauthorized access.
- Pipeline failures, runner availability và artifact upload.
- Webhook delivery errors.
- LFS download/upload failures.
- Jira integration failures.
- User login, SSO/SCIM provisioning.
- Support tickets và phản hồi từ từng nhóm.
- Các thay đổi ngoài dự kiến trên source cũ.

### 12.3. Hypercare roster

| Vai trò | Trực hỗ trợ | Phạm vi |
| --- | --- | --- |
| Bitbucket admin | Migration window + ngày đầu | Repo, permissions, PR |
| CI/CD owner | Migration window + ngày đầu | Pipelines, runners, webhooks |
| Identity/security | Theo lịch on-call | SSO, SCIM, access, audit |
| Developer representative | Theo lịch UAT | Clone, branch, push, review |
| Business owner | Điểm quyết định | Go/No-Go và ưu tiên xử lý |

Xác định kênh báo lỗi và mức độ phản hồi. Các lỗi làm dừng release hoặc khiến user có quyền ngoài dự kiến phải được ưu tiên cao hơn các lỗi giao diện nhỏ.
## 13. Thiết kế rollback plan

### 13.1. Rollback không phải reverse migration tự động

BCMA chuyển dữ liệu từ source sang Cloud. Trong classic migration, hai hệ thống không còn được đồng bộ tự động sau khi quá trình bắt đầu. Nếu người dùng tiếp tục tạo commit/PR trên Data Center sau thời điểm migration, các thay đổi đó không tự xuất hiện trên Cloud.

Do đó rollback cần xác định:
- Nguồn nào là hệ thống ghi chính tại thời điểm quyết định.
- Cloud đã nhận thay đổi mới chưa.
- Source Data Center còn đầy đủ dữ liệu và có thể phục hồi không.
- Các commit/PR/cấu hình nào phải bảo toàn.
- Ai có quyền quyết định rollback.
- Cần bao nhiêu thời gian để khôi phục dịch vụ.
- Dữ liệu nào có thể cần reconcile thủ công.

### 13.2. Ba cửa sổ rollback

| Thời điểm | Trạng thái dữ liệu | Phương án |
| --- | --- | --- |
| Trước production migration | Source chưa freeze, Cloud test độc lập | Hủy lịch, giữ source hoạt động; sửa lỗi và diễn tập lại |
| Trong cutover, Cloud chưa mở ghi | Source read-only, Cloud chưa có commit/PR mới | Dừng go-live, khóa Cloud, khôi phục quyền ghi source sau khi xác nhận trạng thái |
| Sau khi Cloud đã nhận ghi | Cloud và source có thể phân kỳ | Freeze cả hai, đối soát delta, quyết định roll-forward hoặc reconcile thay đổi trước khi quay lại |

Cửa sổ rollback phải được tính theo thời điểm Cloud mở ghi, không chỉ theo thời điểm BCMA báo complete.

### 13.3. Rollback trước khi Cloud nhận ghi

Nếu Cloud chưa mở cho người dùng và không có dữ liệu mới cần giữ:
1. Dừng bước go-live.
2. Khóa quyền ghi ở Cloud và giữ workspace ở trạng thái kiểm soát.
3. Lưu migration report, logs và trạng thái repository.
4. Xác nhận source Data Center vẫn nguyên vẹn.
5. Khôi phục quyền Write/Admin theo permission baseline.
6. Dùng developer account thử push/merge trên source.
7. Khôi phục CI jobs và automation trỏ về source.
8. Gửi thông báo quay lại hệ thống cũ.
9. Ghi incident, nguyên nhân và điều kiện cho lần diễn tập tiếp theo.

Không xóa Cloud workspace hoặc partial repositories cho tới khi đã lưu bằng chứng và có quyết định của owner. Dữ liệu partial có thể cần cho việc điều tra hoặc chạy lại.

### 13.4. Rollback sau khi Cloud đã nhận ghi

Đây là trường hợp khó hơn vì Cloud có thể đã có dữ liệu không tồn tại trên source.

Trình tự:
1. Ngừng nhận thay đổi mới trên Cloud và Data Center.
2. Giữ hai hệ thống ở trạng thái read-only.
3. Ghi lại commit SHA cuối cùng ở mỗi repository.
4. Liệt kê commits, branches, tags và PRs được tạo sau cutover.
5. Xác định thay đổi cấu hình: permissions, branch restrictions, webhooks, merge checks và CI variables.
6. Xác định hướng xử lý: roll-forward trên Cloud hoặc reconcile thay đổi về Data Center.
7. Backup cả hai phía trước khi thực hiện reconciliation.
8. Thực hiện merge/cherry-pick hoặc import dữ liệu theo kế hoạch được review.
9. Kiểm tra commit ancestry, branch divergence, PR history và quyền truy cập.
10. Chỉ mở ghi trên một hệ thống sau khi owner xác nhận delta đã được bảo toàn.
11. Ghi rõ những metadata không thể tái tạo tự động và chấp nhận bằng văn bản nếu có.

Không chạy lệnh force push hoặc mirror push để ép hai hệ thống giống nhau nếu chưa phân tích ancestry và refs. Một lệnh mirror có thể xóa refs đích; cherry-pick có thể tạo SHA mới; PR comments, tasks và activity feed không được tái tạo chỉ bằng Git.

### 13.5. Roll-forward hay rollback?

| Tình huống | Hướng thường phù hợp | Lý do |
| --- | --- | --- |
| Một webhook hoặc merge check cấu hình sai | Roll-forward | Sửa cấu hình trên Cloud thường ít rủi ro hơn quay lại toàn nền tảng |
| Một nhóm không có quyền truy cập | Roll-forward | Sửa group/repository permissions và xác minh |
| Một repository thiếu commit quan trọng trước khi Cloud mở ghi | Rollback hoặc chạy lại có kiểm soát | Chưa có Cloud delta nên quay lại dễ hơn |
| Nhiều repository mất dữ liệu quan trọng | Rollback hoặc migration lại theo Support | Ảnh hưởng tính toàn vẹn dữ liệu |
| Cloud đã có nhiều commit mới và CI release | Roll-forward thường ít mất dữ liệu hơn | Rollback cần reconcile toàn bộ thay đổi mới |
| Lộ quyền truy cập hoặc dữ liệu nhạy cảm | Incident response trước, sau đó quyết định | Cần khóa access, thu hồi token và đánh giá phạm vi lộ dữ liệu |

Bảng là hướng dẫn quyết định, không phải quy tắc tự động. Business owner và incident commander cần đánh giá RTO/RPO, mức độ ảnh hưởng và khả năng giữ nguyên dữ liệu.

## 14. Xử lý lỗi BCMA và migration partial

### 14.1. Stop không đồng nghĩa rollback

BCMA cho phép Stop migration đang chạy. Tuy nhiên:
- Phải bắt đầu lại migration trong lần tiếp theo.
- Dữ liệu đã chuyển một phần có thể còn trong Cloud.
- Nếu repository đã được tạo và thay đổi sau lần thử, migration tiếp theo có thể báo Invalid repository.
- Chỉ xóa repository partial theo hướng dẫn và sau khi xác định không có dữ liệu mới cần giữ.

### 14.2. Success with errors

Khi BCMA báo success with errors:
1. Mở Cloud workspace.
2. Xem repository nào đã migrate.
3. Đối chiếu từng lỗi với migration report.
4. Kiểm tra repository/PR thực tế.
5. Lưu ZIP backup của source nếu cần hỗ trợ.
6. Quyết định tạo migration mới, xử lý thủ công hoặc liên hệ Atlassian Support.
7. Không mở toàn bộ Cloud cho user nếu lỗi ảnh hưởng dữ liệu hoặc quyền quan trọng.

### 14.3. Failed migration

- Lưu report, log và thời điểm lỗi.
- Kiểm tra storage, network, source health và destination partial data.
- Không tự cài lại BCMA hoặc xóa dữ liệu khi chưa đọc hướng dẫn troubleshooting cho đúng lỗi.
- Nếu lỗi không thể xử lý bằng preflight/runbook, tạo support ZIP và liên hệ Atlassian Support.
- Giữ source ở trạng thái an toàn và ghi rõ ai có quyền unfreeze.

## 15. Các lỗi thường gặp trong rehearsal và cutover

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Rehearsal quá ngắn so với production | Chỉ chọn repository nhỏ | Bổ sung repo lớn, nhiều PR, LFS và fork hierarchy |
| Production vượt downtime | Chỉ đo thời gian BCMA | Đo cả backup, config, UAT, CI và buffer |
| Source tiếp tục nhận push | Freeze chỉ dựa vào thông báo | Gỡ Write/Admin, dừng bots/CI và test push denied |
| User vẫn merge PR trong freeze | Write permission vẫn được kế thừa | Kiểm tra project/repo permission và test merge |
| Cloud có partial repositories sau Stop | BCMA không tự rollback dữ liệu đã chuyển | Đối soát partial state trước khi chạy lại |
| Migration báo complete nhưng repo thiếu dữ liệu | Chưa kiểm tra từng repository | So sánh SHA, refs và baseline |
| PR thiếu attachments/comments | Dữ liệu ngoài phạm vi hoặc khác cách hiển thị | Kiểm tra loại dữ liệu BCMA hỗ trợ và lưu riêng |
| Developer push về source cũ sau go-live | Remote URL cũ hoặc source chưa read-only | Freeze source, kiểm tra divergence và hướng dẫn update remote |
| CI push tag vào source cũ | Service account chưa bị freeze | Dừng automation và xác minh mọi credential ghi |
| Pipeline Cloud không chạy | Token, SSH key, webhook hoặc runner chưa cấu hình | Test từng tích hợp bằng pipeline canary |
| User nhận quá nhiều quyền | Group collision hoặc permission inheritance | Audit effective permissions và sửa group mapping |
| LFS chỉ checkout pointer | LFS objects chưa chuyển | Chuyển LFS riêng và test download |
| Submodule clone thất bại | URL hoặc credential vẫn trỏ source | Cập nhật file .gitmodules và test recursive clone |
| Cloud webhook gửi sự kiện trùng | Webhook source chưa disable | Tắt endpoint cũ và xác minh event flow |
| Rollback gây mất commit Cloud | Không kiểm tra delta sau cutover | Freeze cả hai, export/compare commits trước khi chuyển |
| Force push làm mất refs | Dùng mirror/force push không review | Khôi phục từ backup, dừng ghi và kiểm tra refs |
| Source bị mở lại quá sớm | Chưa có Go/No-Go hoặc Cloud vẫn đang ghi | Chỉ mở một hệ thống có thẩm quyền |
| Không thể quyết định rollback | Không có owner và trigger | Ghi decision authority, deadline và RTO trước cutover |
## 16. Bài thực hành: diễn tập và quay lui một migration

### 16.1. Bối cảnh

Một tổ chức có Bitbucket Data Center với 80 repositories, 12 repository quan trọng, nhiều PR đang mở, Git LFS và một số webhooks kết nối CI. Họ chuyển sang Bitbucket Cloud bằng BCMA.

Dữ liệu rehearsal giả định:

| Chỉ số | Kết quả |
| --- | ---: |
| Repository được chọn | 12 |
| Repository migrate thành công | 12 |
| PR được kiểm tra | 30 |
| LFS repositories | 3 |
| Submodule repositories | 2 |
| CI integrations | 4 |
| Thời gian BCMA | 95 phút |
| Tạo lại cấu hình | 55 phút |
| Smoke tests/UAT | 45 phút |
| Tổng thời gian trước buffer | 195 phút |

### 16.2. Phần A — Viết test plan

Chọn:
- Hai repository quan trọng có nhiều branch/tag.
- Một monorepo lớn.
- Một repository có LFS.
- Một repository có submodule.
- Một repository có fork và open PR.
- Một repository có quyền truy cập nhạy cảm.

Tạo test matrix, ghi baseline SHA/refs/PR/permissions và chọn user đại diện cho mỗi vai trò.

### 16.3. Phần B — Diễn tập

Thực hiện trên workspace test:
1. Tạo migration plan.
2. Chạy pre-migration checks.
3. Lưu warnings và blockers.
4. Chạy BCMA.
5. Đo thời gian.
6. Đối chiếu Git và PR data.
7. Cấu hình lại webhooks/merge checks.
8. Chạy CI và LFS tests.
9. Mời developer/reviewer UAT.
10. Ghi issue, owner, mức độ và thời hạn xử lý.

Lặp lại rehearsal sau khi sửa lỗi quan trọng. Không chỉ sửa tài liệu mà phải chạy lại test có khả năng chứng minh lỗi đã hết.

### 16.4. Phần C — Chốt cửa sổ production

Từ số liệu giả định:
- Migration: 95 phút.
- Cấu hình lại: 55 phút.
- Smoke tests/UAT: 45 phút.
- Tổng trước buffer: 195 phút.

Nhóm cần cộng thời gian backup, freeze, kiểm tra cuối, thông báo và buffer. Nếu cửa sổ maintenance chỉ có 3 giờ, phải giảm scope, tối ưu quy trình hoặc dời lịch; không được bỏ smoke tests để ép vừa lịch.

### 16.5. Phần D — Mô phỏng No-Go

Giả sử sau migration:
- Một repository quan trọng thiếu release tag.
- Hai user có quyền Write ngoài dự kiến.
- Một pipeline release không thể lấy LFS object.
- Source Data Center vẫn đang read-only.
- Cloud chưa mở ghi cho toàn bộ developer.

Quyết định:
1. Có được Go-Live không?
2. Repository nào là blocker?
3. Có thể sửa tag/permission/LFS ngay trên Cloud không?
4. Khi nào cần rollback?
5. Ai có quyền quyết định?
6. Làm sao xác nhận source không bị thay đổi?

### 16.6. Phần E — Mô phỏng rollback sau khi Cloud đã có commit

Giả sử Cloud đã mở ghi và developer tạo 15 commits, 3 PR, một release tag mới. Sau đó phát hiện một lỗi nghiêm trọng khiến phải quay lại Data Center.

Lập kế hoạch:
1. Freeze Cloud và Data Center.
2. Export commit refs từ cả hai hệ thống.
3. So sánh SHA và ancestry theo repository.
4. Liệt kê PR/commit/comment/task phát sinh sau cutover.
5. Quyết định roll-forward hoặc reconcile về source.
6. Backup hai phía.
7. Reconcile commits/refs bằng quy trình được review.
8. Ghi rõ metadata nào không thể tự đồng bộ.
9. Chỉ mở ghi trên một hệ thống sau khi nghiệm thu.

### 16.7. Biên bản diễn tập

```text
Migration: [project name]
Source: [Bitbucket Data Center URL]
Destination: [Bitbucket Cloud workspace]
Source version: [version]
BCMA version: [version]

Rehearsal:
  Date: [date]
  Scope: [projects/repositories]
  Baseline captured: [yes/no]
  Preflight blockers: [count/details]
  Warnings: [count/details]
  BCMA duration: [minutes]
  Manual configuration: [minutes]
  Smoke test/UAT: [minutes]
  Total observed downtime: [minutes]

Validation:
  Branch/tag/commit checks: [pass/fail]
  Pull request checks: [pass/fail]
  User/group/permission audit: [pass/fail]
  Git LFS/submodules: [pass/fail]
  Webhooks/CI/CD/Jira: [pass/fail]
  UAT owners: [names/roles]
  Open P0/P1 issues: [count]

Cutover:
  Planned freeze: [date/time]
  Planned Go/No-Go: [date/time]
  Backup reference: [ID/location]
  Freeze verification: [owner/evidence]
  Rollback decision owner: [role]
  Rollback deadline: [date/time]
  RTO/RPO: [targets]

Decision:
  [GO / NO-GO]
  Approver: [name/role]
  Outstanding risks: [list]
  Next action: [action/owner/date]
```

## 17. Câu hỏi tự kiểm tra

1. Rehearsal khác production migration như thế nào?
2. Vì sao cần diễn tập từ đầu đến cuối?
3. Những repository nào nên có trong mẫu rehearsal?
4. Vì sao phải ghi baseline branches, tags và commit SHA?
5. UAT cần có những vai trò người dùng nào?
6. Test matrix nên bao gồm Git LFS và submodules ra sao?
7. Vì sao thời gian BCMA không phải tổng downtime?
8. Một migration runbook cần những thông tin gì?
9. Go/No-Go khác trạng thái Success của BCMA như thế nào?
10. Vì sao phải test push denied trong source freeze?
11. Quyền Read khác Write/Admin trong Bitbucket Data Center thế nào?
12. Vì sao cần kiểm tra permission được kế thừa từ project?
13. Stop BCMA có xóa dữ liệu đã migrate một phần không?
14. Khi nào có thể cần xóa repository partial trước lần chạy lại?
15. Vì sao classic migration không tự đồng bộ Data Center và Cloud?
16. Rollback trước khi Cloud mở ghi khác rollback sau khi Cloud nhận commit mới thế nào?
17. Vì sao không thể dùng một lệnh force push để quay lui toàn bộ nền tảng?
18. Khi nào roll-forward có thể ít rủi ro hơn rollback?
19. Những kiểm tra nào cần hoàn thành trước khi mở Cloud cho developer?
20. Vì sao phải giữ Data Center read-only trong rollback window?
21. Ai có quyền quyết định rollback và deadline quyết định phải được ghi ở đâu?
22. Khi nào được phép mở lại quyền ghi ở source?

## 18. Checklist hoàn thành

- [ ] Tôi phân biệt rehearsal, UAT, cutover, hypercare, rollback và roll-forward.
- [ ] Tôi biết classic migration không tự đồng bộ source và destination sau khi bắt đầu.
- [ ] Tôi chọn repository mẫu có kích thước, PR, fork, LFS, submodule và permissions đa dạng.
- [ ] Tôi ghi baseline branches, tags, SHA, PRs, users, groups và integrations.
- [ ] Tôi chạy pre-migration checks và lưu warning/blocker.
- [ ] Tôi đo toàn bộ downtime gồm migration, cấu hình lại, smoke tests và UAT.
- [ ] Tôi có test matrix với owner và bằng chứng.
- [ ] Tôi mời developer, reviewer, admin, CI/CD và business owner tham gia UAT.
- [ ] Tôi có runbook với bước, owner, dependency, duration và expected result.
- [ ] Tôi có Go/No-Go criteria và decision authority.
- [ ] Tôi backup source và xác minh khả năng restore trước production.
- [ ] Tôi freeze Data Center bằng permission và kiểm tra project/repository inheritance.
- [ ] Tôi dừng CI/bot/service account có khả năng ghi.
- [ ] Tôi thử push/merge bằng user thường để xác nhận source read-only.
- [ ] Tôi chạy migration production một cách có kiểm soát.
- [ ] Tôi kiểm tra Git, PR, users, permissions, LFS, submodules, webhooks và CI.
- [ ] Tôi giữ source read-only sau Go-Live trong rollback window.
- [ ] Tôi có rollback plan riêng cho trước và sau khi Cloud nhận thay đổi mới.
- [ ] Tôi biết Stop BCMA không phải rollback và có thể để lại partial data.
- [ ] Tôi chỉ mở ghi trên một hệ thống có thẩm quyền tại một thời điểm.
- [ ] Tôi có hypercare roster và kênh incident.
- [ ] Tôi có biên bản nghiệm thu và phê duyệt kết thúc rollback window.

**Kết luận:** Một lần chuyển Bitbucket thành công cần rehearsal có dữ liệu đại diện, UAT thực tế, runbook có owner và thời gian, backup đã kiểm chứng, freeze source có thể xác minh và tiêu chí Go/No-Go rõ ràng. Trong cutover, Data Center phải ngừng nhận ghi trước khi Cloud trở thành hệ thống chính. Nếu Cloud chưa nhận thay đổi mới, nhóm có thể khóa Cloud và khôi phục source theo runbook. Nếu Cloud đã có commits hoặc PR mới, phải freeze cả hai phía và reconcile dữ liệu trước khi quay lại. Giữ một hệ thống ghi chính duy nhất giúp tránh phân kỳ lịch sử và mất thay đổi trong giai đoạn quan trọng nhất.

## Tài liệu tham khảo chính thức

- [Test your migration to cloud — Atlassian Support](https://support.atlassian.com/migration/docs/test-your-server-to-cloud-migration)
- [Bitbucket pre-migration checklist — Atlassian Support](https://support.atlassian.com/migration/docs/plan-your-bitbucket-server-to-cloud-migration/)
- [Use the Bitbucket Cloud Migration Assistant to migrate — Atlassian Support](https://support.atlassian.com/migration/docs/use-the-bitbucket-cloud-migration-assistant-to-migrate/)
- [After migrating to Bitbucket Cloud — Atlassian Support](https://support.atlassian.com/migration/docs/after-migrating-to-bitbucket-cloud/)
- [Reduce your migration downtime — Atlassian Support](https://support.atlassian.com/migration/docs/reduce-your-migration-downtime)
- [Cloud Transformation Guide — Atlassian](https://www.atlassian.com/migration/plan/cloud-guide)
- [Migrate using a lift and shift method — Atlassian Support](https://support.atlassian.com/migration/docs/migrate-using-a-lift-and-shift-method/)
- [Using repository permissions — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/using-repository-permissions-776639771.html)
- [Using project permissions — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/using-project-permissions-776639801.html)
- [Using branch permissions — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/using-branch-permissions-776639777.html)
- [Migrating Bitbucket Data Center to another server — Atlassian Documentation](https://confluence.atlassian.com/bitbucketserverm0930/migrating-bitbucket-data-center-to-another-server-1431541664.html)
