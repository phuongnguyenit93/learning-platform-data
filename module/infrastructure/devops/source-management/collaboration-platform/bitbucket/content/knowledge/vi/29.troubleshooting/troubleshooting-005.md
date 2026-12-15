# Chẩn đoán pull request không thể hợp nhất dù đã được phê duyệt

> **Mô-đun:** COLLABORATION_BITBUCKET — học tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request và code review. Người học áp dụng merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật để quản lý thay đổi mã và phát hành theo nhóm.  
> **Chương:** Xử lý sự cố.  
> **Phạm vi:** Bitbucket Cloud pull requests, branch restrictions, merge checks, build statuses và Git conflicts. Tên nhánh, user, commit, workspace và log trong bài là ví dụ giả định.  
> **Ngày tham chiếu:** 15/12/2026. Giao diện và điều kiện theo plan có thể thay đổi; đối chiếu tài liệu Bitbucket Cloud hiện hành và settings thực tế của workspace trước khi thay đổi policy.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt trạng thái reviewer approval với điều kiện cho phép merge.
2. Đọc Merge checklist để xác định chính xác check nào chưa đạt.
3. Chẩn đoán số lượng approvals, default reviewers, self-approval, changes requested và approval reset.
4. Kiểm tra build status của commit mới nhất, build đang chạy và build thất bại.
5. Xử lý unresolved pull request tasks và custom merge checks.
6. Kiểm tra source branch đang ở trạng thái Draft hay Ready for review.
7. Phân biệt lỗi merge conflict, branch behind và lỗi quyền truy cập.
8. Đọc branch restrictions và xác định ai được merge vào target branch.
9. Cập nhật source branch an toàn bằng Sync now hoặc Git CLI.
10. Điều tra lỗi UI “Something went wrong” và biết khi nào cần Atlassian Support.
11. Xây dựng quy trình triage theo triệu chứng, bằng chứng và phạm vi ảnh hưởng.
12. Hoàn thành bài lab khắc phục một PR đã approved nhưng vẫn không thể merge.

## 1. Hiểu đúng trạng thái “Approved” và “Mergeable”

Trong Bitbucket, reviewer bấm **Approve** nghĩa là họ chấp thuận thay đổi ở góc độ code review. Điều đó không tự động chứng minh pull request đã đáp ứng tất cả điều kiện merge.

Một PR có thể đã được approve nhưng vẫn chưa merge được vì:

- Chưa đủ số lượng approvals hoặc chưa đủ approvals từ default reviewers.
- PR author là người duy nhất approve; approval của author không được tính vào minimum approvals check.
- Một reviewer vẫn đang ở trạng thái Changes requested.
- Có task chưa được resolve.
- Build của commit mới nhất chưa thành công, còn đang chạy hoặc đã thất bại.
- Source branch đã thay đổi sau khi reviewer approve và policy reset approvals.
- Source branch đã tụt quá số commit cho phép so với destination branch.
- Có merge conflict.
- Người đang thao tác không có quyền merge vào target branch.
- PR vẫn là Draft.
- Custom merge check chưa trả kết quả hoặc trả trạng thái fail.

```mermaid
flowchart TD
    A["PR được reviewer approve"] --> B{"PR đã Ready for review?"}
    B -- "Không: Draft" --> D["Chuyển sang Ready for review"]
    B -- "Có" --> C{"Merge checklist có check chưa đạt?"}
    C -- "Có" --> E["Đọc từng check: approvals, tasks, builds, changes, behind"]
    C -- "Không" --> F{"Có conflict?"}
    F -- "Có" --> G["Resolve conflict trên source branch"]
    F -- "Không" --> H{"Người thao tác có merge access?"}
    H -- "Không" --> I["Kiểm tra repository role và branch restrictions"]
    H -- "Có" --> J{"Có custom check hoặc lỗi backend?"}
    J -- "Có" --> K["Kiểm tra custom check result hoặc liên hệ Atlassian Support"]
    J -- "Không" --> L["Chọn merge strategy và merge"]
    E --> C
    D --> C
    G --> C
    I --> C
    K --> C
```

**Thứ tự chẩn đoán:** bắt đầu từ trạng thái PR và Merge checklist; sau đó kiểm tra conflict, quyền merge và lỗi thực thi. Đừng yêu cầu reviewer approve lại nếu chưa xác định approval thực sự bị reset hoặc không đạt điều kiện nào.

## 2. Thu thập bằng chứng trước khi thay đổi

Trước khi sửa policy hoặc cập nhật branch, ghi lại:

| Bằng chứng | Cần ghi nhận | Mục đích |
| --- | --- | --- |
| PR URL / ID | Repository, PR number | Định danh sự cố |
| Source branch | Tên branch và commit hash mới nhất | Xác định code được review |
| Destination branch | Tên branch và commit hash hiện tại | Xác định target |
| PR status | Draft, Ready for review, Open, Merged, Declined | Xác định trạng thái vòng đời |
| Approval state | Reviewer, trạng thái, thời điểm | Xác định approval còn hiệu lực |
| Merge checklist | Check nào warning/fail/pending | Khoanh vùng điều kiện chưa đạt |
| Build status | Build UUID, commit hash, trạng thái | Kiểm tra build đúng commit |
| Tasks | Số task open và người phụ trách | Kiểm tra unresolved tasks |
| Branch restrictions | Branch pattern, merge access, write access | Kiểm tra policy |
| Workspace plan | Free/Standard/Premium hoặc plan hiện hành | Xác định check chỉ cảnh báo hay có thể enforce |
| Error message | Nội dung, thời điểm, thao tác gây lỗi | Phân biệt policy block và backend error |

Ghi lại thời điểm theo cùng timezone. Nếu có thể, lưu ảnh chụp Merge checklist và trạng thái Builds trước khi cập nhật source branch hoặc thay đổi reviewer statuses.

**Không gửi token, password, cookie, private key hoặc secret trong ảnh chụp/log đính kèm ticket.**

## 3. Bắt đầu từ Merge checklist

Khi người dùng mở hộp thoại Merge, Bitbucket có thể hiển thị Merge checklist. Các dòng có cảnh báo cho biết điều kiện chưa đạt. Reviewer hoặc repository administrator có thể xem các merge checks ở panel bên phải của PR.

| Dòng trong checklist | Ý nghĩa | Việc cần kiểm tra |
| --- | --- | --- |
| At least N approvals | Chưa đủ số approvals | Đếm approvals hợp lệ, loại approval của PR author |
| At least N approvals from default reviewers | Chưa đủ default reviewers đã approve | Kiểm tra danh sách default reviewers và trạng thái từng người |
| No changes are requested | Có reviewer đang yêu cầu thay đổi | Xử lý feedback và trạng thái Changes requested |
| Resolved pull request tasks | Có task còn mở | Resolve task sau khi xác minh nội dung đã sửa |
| At least N successful builds on last commit | Commit mới nhất chưa có đủ build thành công | Kiểm tra Builds panel và commit hash |
| No failed builds on last commit | Commit mới nhất có build thất bại | Mở build log và sửa nguyên nhân |
| Maximum number of commits behind destination | Source branch tụt quá ngưỡng cho phép | Sync/rebase/merge destination vào source branch |
| Custom merge check | App-based check chưa đạt hoặc chưa có result | Xem tên Forge app, trạng thái và phạm vi check |

Nếu tất cả điều kiện hiển thị đã đạt nhưng merge vẫn lỗi, chuyển sang kiểm tra Draft state, branch permission, conflict, custom check và lỗi server.

## 4. Chẩn đoán approvals và reviewer status

### 4.1. Đếm đúng số approvals

Một merge check có thể yêu cầu:

- Minimum number of approvals.
- Minimum number of approvals from default reviewers.

Đây là hai điều kiện khác nhau. PR có thể có đủ hai approvals tổng cộng nhưng vẫn thiếu một approval từ nhóm default reviewers.

**Approval của PR author không được tính** vào số approvals cần cho merge check. Ví dụ:

| Người | Vai trò | Trạng thái | Có tính vào minimum approvals? |
| --- | --- | --- | --- |
| Alice | PR author | Approved | Không |
| Bob | Default reviewer | Approved | Có |
| Carol | Reviewer | Approved | Có |
| David | Default reviewer | Pending | Không |

Nếu policy yêu cầu 2 approvals và 2 approvals từ default reviewers, ví dụ trên có thể vẫn chưa đạt điều kiện default reviewers vì chỉ Bob trong nhóm default reviewers đã approve.

Kiểm tra đúng danh sách reviewer đang được cấu hình tại Repository settings → Default reviewers. Người có quyền đọc repository nhưng không nằm trong default reviewers không thay thế được điều kiện “approvals from default reviewers”.

### 4.2. Reviewer đã approve nhưng trạng thái khác vẫn còn

Một PR có thể đồng thời có:

- Reviewer A: Approved.
- Reviewer B: Changes requested.
- Reviewer C: Pending.

Nếu merge check yêu cầu **No changes are requested**, approval của A không xóa trạng thái Changes requested của B.

Cách xử lý:

1. Mở Activity/Reviewers của PR.
2. Xác định reviewer đang có trạng thái Changes requested.
3. Đọc comment và yêu cầu sửa đổi.
4. Cập nhật source branch để xử lý feedback.
5. Yêu cầu reviewer xác nhận lại theo quy trình team.
6. Kiểm tra Merge checklist sau khi trạng thái reviewer thay đổi.

Không yêu cầu reviewer xóa Changes requested chỉ để mở khóa merge nếu feedback chưa được xử lý.

### 4.3. Approval bị reset sau khi source branch thay đổi

Trên Bitbucket Premium, workspace có thể bật **Reset approvals when the source branch is modified**. Khi source branch có thay đổi, PR sẽ mất approvals và reviewer phải review/approve lại.

Một tùy chọn liên quan là **Keep approvals if there is no change to the diff in the pull request**. Tùy chọn này có thể giữ approvals nếu branch thay đổi nhưng diff không đổi, ví dụ thêm empty commit hoặc rebase không làm thay đổi nội dung diff.

Quy trình chẩn đoán:

1. Ghi commit hash tại thời điểm reviewer approve (nếu có).
2. So sánh với source branch HEAD hiện tại.
3. Xem Activity để xác định có push/rebase/force push sau approval không.
4. Kiểm tra branch restriction có bật reset approvals không.
5. Nếu approval đã reset, yêu cầu reviewer review lại đúng diff mới.
6. Nếu diff không thay đổi nhưng approval vẫn bị reset, kiểm tra setting “Keep approvals…” và plan hiện hành.

Không dùng approval cũ cho một diff đã thay đổi nếu policy yêu cầu review lại.

## 5. Chẩn đoán build status và Bitbucket Pipelines

Merge check về build thường kiểm tra **commit mới nhất của source branch**. Việc một commit cũ đã pass không có nghĩa HEAD mới nhất đủ điều kiện merge.

### 5.1. Các trạng thái thường gặp

| Build status | Ý nghĩa | Hành động |
| --- | --- | --- |
| Successful | Build của commit đó thành công | Kiểm tra có đủ số lượng build theo policy không |
| In progress | Build vẫn đang chạy | Chờ kết quả; nếu policy yêu cầu không có build in progress thì chưa thể merge |
| Failed | Có build thất bại | Mở build log, sửa lỗi và chạy lại |
| No status / missing | Chưa có build status cho commit | Kiểm tra pipeline trigger hoặc CI status reporter |
| Status attached to older commit | Build không thuộc HEAD mới nhất | Chạy build cho commit hiện tại |

Bitbucket hiển thị build statuses theo từng commit trong tab Commits và Builds panel. Merge check có thể yêu cầu số lượng successful builds trên last commit và không có failed/in-progress build.

### 5.2. Kiểm tra khi dùng Bitbucket Pipelines

1. Mở PR → Builds panel.
2. Xác định commit hash của source branch hiện tại.
3. Kiểm tra pipeline có chạy cho đúng commit đó không.
4. Nếu pipeline chưa chạy, xem bitbucket-pipelines.yml, branch filters và pull-request pipeline conditions.
5. Mở pipeline log để tìm lỗi test, dependency, image, cache, artifact hoặc deployment.
6. Nếu pipeline thành công nhưng PR không nhận status, xác minh status được gắn vào đúng commit và repository.
7. Chạy lại pipeline sau khi sửa lỗi.
8. Xác nhận Merge checklist cập nhật.

### 5.3. Kiểm tra khi dùng CI bên ngoài

Bitbucket có thể nhận build status từ build tool integration hoặc Commit Status REST API. Nếu Jenkins/Bamboo/CI khác chỉ ghi status vào một commit cũ, merge check vẫn có thể fail.

Kiểm tra:

- CI job lấy đúng source commit hash.
- CI service identity có quyền cập nhật build status.
- Status key/name đúng theo integration.
- Status được gửi cho commit SHA của source branch, không phải merge result hoặc branch khác.
- Build status không bị ghi đè bởi job cũ hoặc pipeline duplicate.
- Webhook/trigger không bỏ lỡ push mới.

Không tự tạo status SUCCESS giả để vượt qua check. Build status phải đại diện cho kết quả thực tế của đúng commit.

## 6. Kiểm tra unresolved tasks và Changes requested

### 6.1. Pull request tasks

Task là một mục công việc gắn với PR, có thể được tạo từ comment trên dòng code hoặc PR discussion. Nếu merge check yêu cầu **No unresolved pull request tasks**, chỉ cần một task còn open là checklist chưa đạt.

Quy trình:

1. Mở tab Overview/Activity của PR.
2. Lọc các task chưa hoàn thành.
3. Đọc nội dung và xác định file/dòng code liên quan.
4. Kiểm tra commit sửa lỗi đã được push.
5. Resolve task sau khi xác nhận thay đổi đã giải quyết vấn đề.
6. Refresh PR và kiểm tra checklist.

Không resolve task thay cho việc sửa code. Task có thể được giữ open để yêu cầu follow-up nếu team cần theo dõi.

### 6.2. Changes requested khác unresolved task

- **Changes requested** là trạng thái review của reviewer.
- **Unresolved task** là một mục công việc đang mở trong PR.

Một PR có thể không còn task nhưng vẫn có reviewer đang yêu cầu thay đổi; hoặc tất cả reviewer đã approve nhưng còn task chưa resolve. Kiểm tra hai điều kiện riêng.

## 7. Source branch đang behind destination branch

Bitbucket có merge check **Maximum number of commits behind destination branch**. Nếu source branch tụt quá ngưỡng đã cấu hình, PR có thể chưa đạt điều kiện merge.

Ví dụ:

- Destination main đã có 12 commits mới.
- Source feature/payment-retry chỉ có 2 commits sau base chung.
- Branch restriction yêu cầu source không được behind quá 5 commits.

Khi đó PR có thể yêu cầu đồng bộ source branch với destination.

### 7.1. Dùng Sync now

1. Mở PR.
2. Xem thông báo source branch đang behind.
3. Chọn **Sync now** nếu thao tác được cho phép.
4. Xác nhận cập nhật source branch.
5. Kiểm tra conflict nếu phát sinh.
6. Chờ build mới chạy.
7. Kiểm tra approvals có bị reset theo policy không.

**Sync now cần write access trên branch liên quan.** Nếu branch restriction chặn người đang thao tác ghi vào source hoặc destination branch, Sync now có thể báo “Unable to sync branch”. Kiểm tra branch restrictions và yêu cầu administrator cấp quyền phù hợp hoặc thực hiện sync theo quy trình được tổ chức cho phép.

### 7.2. Đồng bộ bằng Git CLI

Nếu team dùng merge thay vì rebase, có thể cập nhật source branch như sau:

```bash
git fetch origin
git switch feature/payment-retry
git merge origin/main

# Resolve conflicts in the editor, then:
git add <resolved-file>
git commit

# Push the updated source branch
git push origin feature/payment-retry
```

Nếu team dùng rebase, thay git merge origin/main bằng quy trình rebase đã thống nhất. Rebase thay đổi commit IDs; kiểm tra branch policy và approval reset trước khi push.

Sau khi đồng bộ:

- Xác nhận source branch chứa cập nhật từ destination.
- Xử lý conflict nếu có.
- Chạy lại tests/build.
- Kiểm tra reviewer status.
- Kiểm tra Merge checklist.

## 8. Chẩn đoán merge conflicts

Khi destination branch có thay đổi đụng cùng vùng code với source branch, Bitbucket có thể báo conflict. Khi PR có merge conflict, nút Merge không thể dùng để hợp nhất.

### 8.1. Nhận biết

- PR hiển thị thông báo conflicts.
- Merge button bị disable hoặc không thể hoàn tất.
- Bitbucket chỉ ra các file có conflict nếu hỗ trợ hiển thị.
- Merge thử nghiệm tại local báo CONFLICT.

### 8.2. Resolve conflict tại local

Ví dụ merge destination main vào source feature/payment-retry:

```bash
git fetch origin
git switch feature/payment-retry
git merge origin/main

# Open conflicted files and resolve conflict markers.
# Then stage and commit the resolution.
git add src/payment/retry.ts
git commit -m "Resolve conflicts with main"

# Update the pull request source branch
git push origin feature/payment-retry
```

Sau push:

1. Mở lại PR.
2. Xác nhận conflict banner đã biến mất.
3. Xác nhận diff vẫn đúng và không mất thay đổi của source branch.
4. Chờ build chạy trên commit mới.
5. Kiểm tra approvals; nếu policy reset approvals, reviewer phải approve lại.
6. Kiểm tra toàn bộ Merge checklist.

### 8.3. Tránh resolve conflict sai cách

- Không dùng git checkout --theirs hoặc --ours hàng loạt khi chưa hiểu mỗi file.
- Không force push nếu không có approval và kế hoạch.
- Không xóa file hoặc bỏ commit chỉ để làm mất conflict marker.
- Kiểm tra tests/integration sau khi resolve.
- Nếu source branch có nhiều contributor, thông báo trước khi rebase/force push.

## 9. Kiểm tra branch permissions và merge access

Có hai lớp quyền cần phân biệt:

1. **Repository permission:** user có quyền read, write hoặc admin trên repository.
2. **Branch restriction:** target branch có thể giới hạn ai được push hoặc merge qua pull request.

Có write access ở repository không đồng nghĩa chắc chắn được merge vào mọi branch.

### 9.1. Khi Merge button không xuất hiện

Atlassian xác nhận nếu target branch có branch restriction, người dùng không nằm trong danh sách **Merge via Pull Requests** có thể không nhìn thấy Merge button.

Administrator cần kiểm tra:

1. Mở Repository settings → Branch restrictions.
2. Tìm rule khớp target branch, ví dụ main, release/* hoặc branch pattern khác.
3. Mở tab Branch permissions.
4. Kiểm tra **Merge access via pull requests**.
5. Xác nhận user hoặc group của user có trong danh sách được phép merge.
6. Kiểm tra user có write/admin permission ở repository.
7. Lưu policy sau khi xác nhận với repository owner.
8. Người dùng refresh PR và kiểm tra Merge button.

### 9.2. Khi Sync now không hoạt động

Sync now thực hiện một thao tác cập nhật branch, nên cần write access phù hợp trên branch liên quan. Nếu branch restriction không cho phép người thao tác push vào source/destination branch, thao tác có thể thất bại.

Không tắt branch restriction rộng hơn mức cần thiết. Nếu cần thay đổi tạm thời:

- Có administrator phê duyệt.
- Ghi lại policy hiện tại.
- Chỉ thay đúng rule/branch cần thiết.
- Thực hiện sync.
- Khôi phục policy ngay sau đó.
- Xác minh user khác không được cấp thêm quyền ngoài ý muốn.

### 9.3. Kiểm tra rule áp dụng đúng branch pattern

Một rule main không nhất thiết áp dụng cho release/1.2; một rule release/* có thể áp dụng cho nhiều nhánh. Kiểm tra đúng target branch của PR và tất cả rules có thể match branch đó.

Không sửa rule của main khi PR đang merge vào release/2.4 trừ khi đã chứng minh rule đó liên quan.

## 10. Kiểm tra Draft PR và trạng thái vòng đời

Bitbucket Cloud hỗ trợ Draft pull requests. Draft có thể được approve hoặc nhận review comments, nhưng **không đủ điều kiện merge cho đến khi được chuyển sang Ready for review**.

Kiểm tra:

1. PR có nhãn Draft hay không.
2. Activity có ghi Ready for review hay chưa.
3. Người tạo PR hoặc người có quyền phù hợp có thể chọn Mark as ready for review.
4. Sau khi chuyển trạng thái, kiểm tra Merge checklist lại.

Nếu PR đã Ready for review nhưng vẫn không merge được, tiếp tục các bước kiểm tra merge checks và branch permissions. Không nhầm Draft status với reviewer approval.

## 11. Chẩn đoán custom merge checks

Ngoài built-in merge checks, Bitbucket Cloud hỗ trợ **custom merge checks** được cung cấp bởi Forge apps.

Custom check có thể kiểm tra những điều kiện đặc thù như:

- Security scan phải đạt.
- License/compliance policy phải đạt.
- Issue key hoặc release metadata phải hợp lệ.
- Required approval từ nhóm cụ thể.
- Artifact hoặc test report phải tồn tại.
- Quy trình nội bộ cần thêm điều kiện trước merge.

### 11.1. Khi check không hiển thị hoặc chưa có kết quả

- Xác định PR target branch có khớp branch pattern của custom check không.
- Xác nhận Forge app đã được cài vào workspace.
- Xác nhận custom merge checks feature đã được enable.
- Kiểm tra check có được bật ở workspace, project hoặc repository level không.
- Kiểm tra check được đánh dấu required hay chỉ là informational.
- Xác định check là pre-merge hay on-merge.
- Mở check details và kiểm tra result/error.

Atlassian lưu ý PR được tạo trước khi custom check được enable có thể chưa hiển thị result ngay. Khi thử merge, check còn thiếu có thể được đưa vào queue và chạy; merge bị chặn cho tới khi required check có kết quả đạt.

### 11.2. Phân biệt custom và built-in checks

| Built-in merge checks | Custom merge checks |
| --- | --- |
| Có sẵn trong branch restrictions | Cần Forge app cung cấp check |
| Ví dụ approvals, tasks, builds, commits behind | Ví dụ security scan hoặc policy riêng |
| Workspace admin cấu hình custom built-in settings theo tài liệu | Workspace admin enable app/check; repository/project admin cấu hình theo quyền |
| Enforcement của built-in unresolved checks phụ thuộc Premium | Custom check required/enforcement cũng phụ thuộc plan và phạm vi cấu hình hiện hành |

Nếu custom check fail do app error, không tự tắt check để merge. Ghi check name, result, timestamp và liên hệ app owner/workspace admin.

## 12. Lỗi “Something went wrong” khi bấm Merge

Nếu Merge checklist đã đạt, không có conflict, người dùng có merge permission nhưng Bitbucket vẫn báo **“Something went wrong”**, hãy kiểm tra xem đó có phải lỗi backend cụ thể hay không.

Atlassian có KB ghi nhận một nguyên nhân là file `.lock` trên target branch của repository khiến merge thất bại.

Cách xử lý:

1. Ghi PR URL, target branch, thời điểm lỗi và nội dung error.
2. Xác nhận lỗi lặp lại với cùng PR hay nhiều PR.
3. Chụp Merge checklist và xác nhận các điều kiện đều đạt.
4. Kiểm tra Atlassian status page nếu nhiều repository/workspace bị ảnh hưởng.
5. Mở Atlassian Support ticket, cung cấp PR URL, repository, target branch và timestamp.
6. Nêu rõ khả năng có lock file trên target branch để Support điều tra.
7. Không tự thao tác filesystem hoặc tìm/xóa lock file trong Bitbucket Cloud.

Đây là trường hợp cần Atlassian Support xử lý ở backend. Không force push hoặc thử merge bằng nhiều user liên tiếp để vượt lỗi.

## 13. PR tự chuyển sang Merged dù checklist chưa đạt

Một tình huống ngược lại có thể gây nhầm lẫn: PR được đánh dấu **Merged** dù merge checks chưa đạt.

Atlassian mô tả một số tình huống Bitbucket Cloud tự đánh dấu PR là merged khi:

- Một PR khác được merge và đã bao gồm toàn bộ commits của PR đang mở.
- Source branch bị force push/rewrite làm diff của PR trở nên rỗng.
- Merge commit được tạo ở local và push trực tiếp vào destination branch, khiến các thay đổi của PR đã xuất hiện trên target.

Trong trường hợp local merge/push trực tiếp, merge checks có thể bị bypass dù workspace dùng Premium enforced merge checks.

Để bảo vệ branch quan trọng:

- Giới hạn direct write vào main và production branches.
- Dùng **Merge via Pull Requests** permission để chỉ cho phép người được chọn merge PR.
- Không để CI/service account có quyền push thẳng vào protected branch nếu workflow yêu cầu merge checks.
- Kiểm tra source branch và commit graph khi PR tự chuyển Merged.
- Dùng git merge-base và commit OIDs để xác định commits của PR đã có trong destination hay chưa.

Đừng coi PR tự chuyển Merged là bằng chứng các merge checks đã được thực thi.

## 14. Quy trình triage theo triệu chứng

| Triệu chứng | Kiểm tra đầu tiên | Hướng xử lý |
| --- | --- | --- |
| PR hiện Approved nhưng checklist còn warning | Merge checklist | Xử lý đúng check chưa đạt |
| Đủ approvals nhưng vẫn thiếu approval check | Author approval/default reviewer/reset approval | Đếm approvals hợp lệ và kiểm tra policy |
| Reviewer đã approve nhưng Changes requested còn tồn tại | Reviewer statuses | Xử lý feedback và xác nhận trạng thái |
| Build xanh nhưng build check fail | Commit hash của build | Chạy build cho source HEAD mới nhất |
| Task chưa hoàn thành | PR tasks | Resolve sau khi xác minh sửa đổi |
| Source branch behind | Commits behind check | Sync/rebase/merge destination vào source |
| Merge button không xuất hiện | Branch restriction | Kiểm tra Merge via Pull Requests permission |
| Sync now báo Unable to sync | Write restriction trên branch | Kiểm tra quyền ghi source/destination |
| Merge button disabled và có conflict | Git merge conflict | Resolve local rồi push source |
| PR Draft đã approve | PR status | Mark as Ready for review |
| Custom check pending/missing | Forge app và check scope | Chờ/kiểm tra custom check execution |
| “Something went wrong” dù checklist đạt | Backend error/target branch lock | Thu thập bằng chứng và mở Support ticket |
| PR tự chuyển Merged | Commit đã có trong target hoặc diff rỗng | Kiểm tra merge base và direct push policy |

## 15. Runbook: xử lý một PR đã approve nhưng chưa merge được

### 15.1. Tiếp nhận

Thu thập PR URL, source/target branch, source HEAD SHA, user đang merge, thời gian, plan workspace và ảnh Merge checklist.

### 15.2. Kiểm tra theo thứ tự

1. PR có đang Draft không?
2. Merge button có hiển thị không?
3. Merge checklist còn warning/check pending nào?
4. Approval count có loại approval của author không?
5. Có đủ approvals từ default reviewers không?
6. Có reviewer nào đang Changes requested không?
7. Source branch có thay đổi sau approval không?
8. Có unresolved tasks không?
9. Có build status thành công cho source HEAD không?
10. Có build fail/in progress cho source HEAD không?
11. Source branch có behind destination quá ngưỡng không?
12. Có merge conflict không?
13. User hiện tại có write/admin permission và Merge via Pull Requests permission không?
14. Có custom merge check required chưa đạt không?
15. Nếu mọi điều kiện đạt, lỗi merge có phải lỗi backend không?

### 15.3. Áp dụng remediation

- Thiếu approvals: yêu cầu reviewer đủ điều kiện approve.
- Changes requested: xử lý code feedback và reviewer status.
- Build fail/missing: sửa pipeline hoặc CI status reporting.
- Tasks open: xác minh và resolve tasks.
- Branch behind: sync source branch, giải quyết conflict và chạy build lại.
- Conflict: resolve local, commit và push.
- Permission: administrator cập nhật đúng user/group và branch pattern.
- Draft: chuyển sang Ready for review.
- Custom check: sửa lỗi hoặc chờ check đạt.
- Backend error: mở Atlassian Support ticket.

### 15.4. Xác minh sau khi sửa

- PR vẫn target đúng branch.
- Diff không mất hoặc thêm thay đổi ngoài dự kiến.
- Source HEAD có build thành công.
- Reviewer statuses còn hợp lệ theo policy.
- Merge checklist không còn unresolved required checks.
- Người thao tác có merge permission.
- Merge strategy được chọn đúng workflow.
- Sau merge, destination branch có commit mong đợi và CI/release automation chạy đúng.

## 16. Case study: PR thanh toán đã được approve nhưng không merge vào main

### 16.1. Tình huống giả định

PR `feature/payment-retry` → `main` có:

- 2 reviewer approve.
- 1 default reviewer chưa approve.
- 1 reviewer khác vẫn có Changes requested.
- Build thành công ở commit cũ; source branch vừa nhận commit mới.
- 1 task vẫn open.
- `main` yêu cầu 2 approvals, 1 approval từ default reviewer, 2 successful builds trên last commit và không có unresolved tasks.
- Workspace Premium bật Prevent a merge with unresolved merge checks và Reset approvals when source branch is modified.

Người tạo PR nhìn thấy 2 approvals nhưng Merge checklist vẫn báo warning.

### 16.2. Phân tích

1. Approval count có thể đạt 2, nhưng điều kiện default reviewer chưa đạt.
2. Changes requested vẫn tồn tại nên check “No changes are requested” chưa đạt.
3. Build chỉ thuộc commit cũ, không phải source HEAD mới.
4. Task chưa resolve.
5. Source branch vừa thay đổi nên Premium policy reset approvals; cần reviewer review lại diff mới.
6. Nếu source branch behind main, cần sync theo branch policy.

### 16.3. Khắc phục

1. Đọc Changes requested và sửa code.
2. Resolve task sau khi kiểm tra commit sửa.
3. Sync source branch với main nếu vượt behind threshold.
4. Chạy lại pipeline trên commit mới.
5. Yêu cầu default reviewer và reviewer đủ điều kiện approve lại.
6. Kiểm tra không còn Changes requested.
7. Xác nhận Merge checklist toàn bộ required checks đều đạt.
8. Người có Merge via Pull Requests permission thực hiện merge.

### 16.4. Tiêu chí hoàn tất

- Đủ approvals hợp lệ và default reviewer approval.
- Không còn Changes requested.
- Không còn unresolved tasks.
- Có đủ successful builds cho source HEAD.
- Không có failed/in-progress builds theo policy.
- Source branch không behind quá ngưỡng.
- Không có conflicts.
- Merge button hiển thị cho người thao tác.
- PR merge thành công và main nhận đúng commit.

Đây là tình huống giả định để luyện tập; số approvals/builds là policy mẫu, không phải mặc định của Bitbucket.

## 17. Bài thực hành: tìm nguyên nhân merge block

### 17.1. Mục tiêu

Chẩn đoán một PR đã approved nhưng không thể merge bằng cách đọc checklist, reviewer state, build status và branch restrictions.

### 17.2. Dữ liệu lab

```text
Repository: commerce/payment-api
Workspace plan: Premium
Source branch: feature/payment-retry
Destination branch: main
PR status: OPEN
Source HEAD: a81f3c9
Reviewers:
  - alice (author): APPROVED
  - bob (default reviewer): APPROVED
  - carol (reviewer): CHANGES_REQUESTED
  - david (default reviewer): PENDING

Merge checks:
  - Minimum approvals: 2
  - Minimum default reviewer approvals: 2
  - No changes requested
  - No unresolved pull request tasks
  - 2 successful builds on last commit, no failed/in-progress builds
  - Maximum commits behind destination: 3
  - Reset approvals when source branch is modified
  - Prevent a merge with unresolved merge checks

Builds:
  - commit 6d12b88: SUCCESS
  - commit a81f3c9: IN PROGRESS

Tasks:
  - 1 unresolved task

Branch permissions:
  - Merge via pull requests: payments-maintainers
  - Current user: developer-junior
```

### 17.3. Nhiệm vụ

1. Liệt kê tất cả merge checks chưa đạt.
2. Giải thích vì sao Alice không được tính vào minimum approvals.
3. Xác định default reviewer nào chưa approve.
4. Giải thích tác động của Changes requested.
5. Xác định vì sao build SUCCESS ở commit cũ không đủ.
6. Xác định task cần xử lý.
7. Kiểm tra current user có merge access không.
8. Lập thứ tự remediation để không chạy build/review lặp lại không cần thiết.
9. Xác định khi nào approvals cần reset.
10. Viết biên bản xác minh trước và sau remediation.

### 17.4. Rubric

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| Approval logic | Loại self-approval, kiểm tra default reviewers |
| Reviewer status | Nhận ra Changes requested vẫn còn |
| Build status | Kiểm tra đúng source HEAD và build in progress |
| Task | Không bỏ sót unresolved task |
| Permissions | Kiểm tra Merge via Pull Requests |
| Branch state | Kiểm tra commits behind và conflicts |
| Plan/policy | Hiểu Premium enforcement và approval reset |
| Remediation | Sửa đúng nguyên nhân, không bypass check |
| Verification | Checklist đạt, PR merge thành công |

## 18. Checklist vận hành cho repository administrators

Trước khi yêu cầu developer thử merge lại:

- [ ] Đã xác nhận PR không ở trạng thái Draft.
- [ ] Đã xác định target branch và rule áp dụng.
- [ ] Đã kiểm tra Minimum approvals.
- [ ] Đã kiểm tra approvals from default reviewers.
- [ ] Đã kiểm tra author self-approval không được tính.
- [ ] Đã kiểm tra Changes requested.
- [ ] Đã kiểm tra approval reset sau source branch modification.
- [ ] Đã kiểm tra unresolved tasks.
- [ ] Đã kiểm tra successful builds trên source HEAD.
- [ ] Đã kiểm tra failed/in-progress builds.
- [ ] Đã kiểm tra maximum commits behind destination.
- [ ] Đã kiểm tra merge conflicts.
- [ ] Đã kiểm tra user/group trong Merge via Pull Requests.
- [ ] Đã kiểm tra custom merge checks và Forge app.
- [ ] Đã xác nhận plan có hỗ trợ enforcement cần thiết.
- [ ] Đã ghi lại error và timestamp nếu là backend failure.
- [ ] Đã giữ branch protections và không bypass policy.
- [ ] Đã xác minh merge result sau khi hoàn tất.

## 19. Câu hỏi tự kiểm tra

1. Vì sao reviewer approval không đồng nghĩa PR đã mergeable?
2. Approval của PR author có được tính vào minimum approvals check không?
3. Minimum approvals khác minimum approvals from default reviewers như thế nào?
4. Vì sao Changes requested có thể chặn merge dù reviewer khác đã approve?
5. Unresolved pull request task là gì?
6. Build status cần gắn với commit nào để đáp ứng check last commit?
7. Một build SUCCESS trên commit cũ có đủ không?
8. Vì sao build đang In progress có thể giữ PR ở trạng thái chưa merge được?
9. Vì sao cần kiểm tra failed builds trên commit mới nhất?
10. Maximum commits behind destination branch check dùng để làm gì?
11. Sync now thực hiện thao tác nào về mặt Git?
12. Vì sao Sync now có thể báo Unable to sync branch?
13. Merge conflict ảnh hưởng Merge button như thế nào?
14. Có thể resolve conflict trực tiếp bằng cách xóa conflict marker mà không chạy test không?
15. Repository write permission khác Merge via Pull Requests permission thế nào?
16. Khi nào Merge button có thể không hiển thị?
17. Branch restriction pattern có thể áp dụng cho những branch nào?
18. Vì sao PR Draft dù đã approved vẫn không thể merge?
19. Khi nào Premium reset approvals sau source branch modification?
20. Keep approvals if there is no change to the diff dùng để làm gì?
21. Reset requested changes when the source branch is modified khác reset approvals ra sao?
22. Built-in merge checks có enforcement giống nhau trên mọi plan không?
23. Prevent a merge with unresolved merge checks có ý nghĩa gì?
24. Custom merge check cần thành phần nào để chạy?
25. Vì sao PR cũ có thể chưa thấy custom check result ngay sau khi bật?
26. Custom check required khác custom check informational như thế nào?
27. Nếu custom merge check fail do Forge app lỗi, ai cần xử lý?
28. Lỗi “Something went wrong” khi merge có thể liên quan lock file nào?
29. Vì sao không tự xóa lock file trên Bitbucket Cloud?
30. Vì sao PR có thể tự chuyển Merged dù merge checks chưa đạt?
31. Làm thế nào bảo vệ main khỏi direct push bypassing PR merge checks?
32. Khi source branch bị force push làm diff rỗng, PR có thể thay đổi trạng thái ra sao?
33. Khi nào nên yêu cầu reviewer approve lại?
34. Những bằng chứng nào cần thu thập trước khi sửa branch restrictions?
35. Vì sao cần xác minh diff sau khi resolve conflicts?
36. Một PR được xem là hoàn tất khi những điều kiện nào đã được xác minh?

## 20. Tài liệu tham khảo chính thức

### Merge checks, approvals và build status

- [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): built-in merge checks, approvals, default reviewers, tasks, builds, commits behind và Premium enforcement.
- [Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/): Merge checklist, warnings, quyền merge và merge strategies.
- [Check build status in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/): build status theo commit và Premium build restrictions.
- [Review a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-a-pull-request/): approve, comment và decline.
- [Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/): review workflow và reviewer statuses.
- [Draft pull requests](https://support.atlassian.com/bitbucket-cloud/docs/draft-pull-requests/): Draft và điều kiện Ready for review trước merge.

### Branch permissions và conflicts

- [Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/): branch restrictions, merge access và merge settings.
- [Merge button is not visible on Bitbucket Cloud pull request](https://support.atlassian.com/bitbucket-cloud/kb/merge-button-is-not-visible-on-bitbucket-cloud-pull-request/): merge button bị ẩn do thiếu Merge via Pull Requests permission.
- [Resolve merge conflicts](https://support.atlassian.com/bitbucket-cloud/docs/resolve-merge-conflicts/): resolve conflicts bằng local Git và push source branch.
- [Bitbucket Cloud pull request “Unable to sync branch”](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-pull-request-unable-to-sync-branch/): branch restrictions và write permission khi Sync now.
- [Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/): branch restrictions, merge strategies và default reviewers.

### Custom checks và lỗi đặc biệt

- [Set up and use custom merge checks](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-custom-merge-checks/): Forge app, required checks, inheritance và check execution.
- [Something went wrong error when merging a Pull Request](https://support.atlassian.com/bitbucket-cloud/kb/something-went-wrong-error-when-merging-a-pull-request/): target branch lock file và quy trình liên hệ Support.
- [Why a pull request is merged despite failing the merge checks?](https://support.atlassian.com/bitbucket-cloud/kb/why-a-pull-request-is-merged-despite-failing-the-merge-checks/): local merge/push, direct push và cách bảo vệ target branch.
- [Pull Request merged automatically. Why?](https://support.atlassian.com/bitbucket-cloud/kb/pull-request-merged-automatically-why/): PR được đánh dấu merged khi commits đã có trong destination hoặc diff trở nên rỗng.

> **Ghi nhớ:** Một PR đã được approve vẫn có thể bị chặn bởi merge checks, build status, unresolved tasks, Draft state, merge conflict hoặc branch permissions. Đọc Merge checklist và kiểm tra source HEAD trước khi yêu cầu approve lại. Giữ branch restrictions để bảo vệ main, không bypass check bằng direct push. Nếu checklist đã đạt nhưng Bitbucket báo lỗi backend, lưu bằng chứng và liên hệ Atlassian Support.
