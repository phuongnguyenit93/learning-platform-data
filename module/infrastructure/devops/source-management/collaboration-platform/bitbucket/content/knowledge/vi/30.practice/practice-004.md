# Thiết lập bảo vệ nhánh và chứng minh các trường hợp bị chặn

## 1. Mục tiêu bài thực hành

Bảo vệ nhánh giúp nhóm kiểm soát cách thay đổi mã đi vào các nhánh quan trọng như `main`, `develop` và `release/*`. Một cấu hình tốt phải cho phép developer làm việc trên nhánh cá nhân, đồng thời buộc thay đổi quan trọng đi qua pull request, review và kiểm tra tự động.

Trong bài thực hành này, bạn sẽ tạo một repository sandbox, cấu hình branch restrictions/branch permissions, thiết lập merge checks, rồi thử các hành động được phép và bị chặn. Bạn cần thu thập bằng chứng cho từng kết quả, chẳng hạn thông báo từ Git CLI, trạng thái pull request, merge check panel và cấu hình restriction.

Bài học thuộc chương **Thực hành** của module `COLLABORATION_BITBUCKET`. Module hướng dẫn cộng tác qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks và Bitbucket Pipelines. Bài tập tập trung vào việc chứng minh chính sách bảo vệ nhánh thực sự được thực thi.

Sau khi hoàn thành, bạn có thể:
- Phân biệt repository permissions, branch restrictions/permissions và merge checks.
- Tạo branch rules theo tên nhánh hoặc pattern.
- Giới hạn direct write và merge access trên nhánh được bảo vệ.
- Chặn force push, xóa nhánh hoặc thay đổi trực tiếp theo chính sách.
- Yêu cầu approvals, build thành công và task hoàn tất trước khi merge.
- Nhận biết khác biệt enforcement giữa Bitbucket Cloud và Data Center.
- Kiểm tra hành vi của developer, reviewer, maintainer và bot.
- Chứng minh các trường hợp bị chặn bằng Git output và pull request evidence.
- Phát hiện đường bypass khi nhánh đích vẫn cho phép direct push.
- Ghi lại cấu hình, kết quả kiểm thử và phương án khôi phục.

> **Nguyên tắc an toàn:** Chỉ thực hiện các thao tác push bị từ chối, force push và xóa nhánh trong repository sandbox do bạn tạo cho bài lab. Không thử nghiệm lệnh phá hủy trên repository production hoặc nhánh đang được nhóm sử dụng.

## 2. Hiểu ba lớp bảo vệ

### 2.1. Repository permissions

Repository permissions quyết định ai được truy cập repository và có thể đọc, ghi hoặc quản trị repository. Chúng là lớp quyền nền.

- **Read:** clone, fetch và xem nội dung được phép.
- **Write:** push commit, tạo branch và thực hiện các thao tác ghi được cho phép.
- **Admin:** quản lý repository settings và quyền truy cập.

Một developer cần quyền Write ở repository để push lên feature branch. Nhưng quyền Write ở repository không có nghĩa developer phải được push trực tiếp vào nhánh main.

### 2.2. Branch restrictions hoặc branch permissions

Đây là lớp giới hạn thao tác trên các nhánh cụ thể hoặc nhóm nhánh theo pattern.

| Hành động | Mục đích của restriction |
| --- | --- |
| Direct push/write | Chỉ cho nhóm được chỉ định cập nhật nhánh |
| Merge via pull request | Chỉ nhóm được chỉ định có thể merge PR vào nhánh |
| Branch deletion | Ngăn xóa nhánh quan trọng |
| History rewrite | Ngăn force push hoặc rebase làm thay đổi lịch sử đã công bố |
| Changes without PR | Bắt buộc thay đổi đi qua pull request |
| Branch creation | Kiểm soát việc tạo nhánh khớp tên/pattern, nếu nền tảng hỗ trợ rule này |

Branch restriction bảo vệ thao tác Git hoặc quyền merge trên target branch. Nó không tự kiểm tra chất lượng mã hay số lượng approvals.

### 2.3. Merge checks

Merge checks kiểm tra điều kiện của pull request trước khi merge, ví dụ:
- Có ít nhất một hoặc hai approvals.
- Không có reviewer yêu cầu thay đổi.
- Không còn task chưa hoàn tất.
- Build trên commit mới nhất phải thành công.
- PR không quá cũ so với destination branch.
- Code Insights hoặc custom check phải đạt.

Merge checks trả lời câu hỏi **PR đã đủ điều kiện merge chưa?** Branch restriction trả lời câu hỏi **ai được phép ghi hoặc merge vào nhánh này, và có được bỏ qua PR không?**

Hai lớp phải được thiết kế cùng nhau. Nếu nhánh main vẫn cho phép direct push, một người có quyền Write có thể đẩy merge commit trực tiếp và tránh quy trình merge check của pull request. Vì vậy, lab sẽ kiểm tra cả direct push lẫn PR merge.

## 3. Khác biệt giữa Bitbucket Cloud và Data Center

| Nội dung | Bitbucket Cloud | Bitbucket Data Center |
| --- | --- | --- |
| Tên chức năng | Branch restrictions / branch permissions | Branch permissions |
| Phạm vi | Repository hoặc project | Repository hoặc project |
| Giới hạn direct write | Chọn người/nhóm được ghi vào nhánh | Restriction như Prevent changes without a pull request hoặc Prevent all changes |
| Quyền merge | Cấu hình người/nhóm có merge access qua PR | Kiểm soát qua quyền repository và merge workflow |
| Chặn force push/xóa nhánh | Dùng các branch restriction options tương ứng nếu có trong giao diện | Prevent rewriting history và Prevent deletion |
| Chặn branch creation | Kiểm tra các tùy chọn restriction theo phiên bản | Có restriction riêng Prevent branch creation |
| Merge checks | Có checks khuyến nghị; khả năng bắt buộc phụ thuộc plan | Default merge checks có thể chặn merge khi chưa đạt |
| Enforce checks | Bitbucket Premium có tùy chọn Prevent a merge with unresolved merge checks | Dùng merge checks được bật ở project/repository theo phiên bản |

**Lưu ý quan trọng với Cloud:** các merge checks cơ bản có thể hiển thị cảnh báo trên plan không có enforcement. Người dùng vẫn có thể merge khi check chưa đạt. Trên Bitbucket Premium, quản trị viên có thể bật **Prevent a merge with unresolved merge checks** để chặn merge cho tới khi các điều kiện bắt buộc đạt.

**Lưu ý quan trọng với Data Center:** branch permissions là các restriction được kiểm tra sau project/repository permissions. Chúng có thể chặn cập nhật nhánh/tag hiện có, nhưng không mặc nhiên chặn tạo branch mới. Muốn chặn tạo branch khớp pattern, cần bật restriction **Prevent branch creation** riêng.

Tên menu có thể thay đổi nhẹ theo phiên bản và giao diện. Dùng tài liệu đúng phiên bản instance của bạn.

## 4. Chuẩn bị môi trường lab

### 4.1. Tạo repository sandbox

Tạo một repository riêng có tên `branch-guard-lab`.

Thiết lập:
- Repository private.
- Default branch là `main`.
- Không chứa mã nguồn production hoặc secrets thật.
- Có ít nhất một project/workspace admin làm người quản trị lab.
- Có thể bật Pipelines hoặc kết nối build status giả lập để kiểm tra merge checks.

Tạo các nhánh:

| Nhánh | Vai trò |
| --- | --- |
| `main` | Nhánh phát hành chính, được bảo vệ nghiêm ngặt |
| `develop` | Nhánh tích hợp, nhận thay đổi qua PR |
| `release/1.0` | Nhánh chuẩn bị release |
| `feature/lab-change` | Nhánh thử nghiệm của developer |

### 4.2. Chuẩn bị các vai trò kiểm thử

Dùng tài khoản người dùng riêng nếu có thể. Không dùng một tài khoản admin cho tất cả phép thử vì kết quả sẽ không chứng minh được quyền thực tế.

| Vai trò | Nhóm mẫu | Quyền dự kiến |
| --- | --- | --- |
| Repository admin | `branch-admins` | Quản lý settings và ngoại lệ đã duyệt |
| Release maintainer | `release-maintainers` | Ghi hoặc merge theo chính sách release |
| Developer | `developers` | Write repository, push feature branch, mở PR |
| Reviewer | `reviewers` | Review và approve PR |
| CI service account | `ci-bot` | Gửi build status hoặc chạy pipeline |
| Read-only auditor | `auditors` | Clone/fetch và xem trạng thái, không push |

Nếu chỉ có một người thực hiện lab, hãy tạo các user test hoặc nhờ người quản trị cấp tài khoản thử nghiệm. Không giả lập một negative test bằng cách dùng admin rồi suy luận rằng developer cũng bị chặn.

### 4.3. Chuẩn bị dữ liệu Git

Trên máy lab:

```bash
git clone <sandbox-repository-url>
cd branch-guard-lab

git switch main
printf "Branch protection lab\n" > README.md
git add README.md
git commit -m "Initialize branch protection lab"
git push -u origin main

git switch -c feature/lab-change
printf "A controlled test change\n" > lab.txt
git add lab.txt
git commit -m "Add a lab change"
git push -u origin feature/lab-change

git switch -c develop origin/main
git push -u origin develop

git switch -c release/1.0 origin/main
git push -u origin release/1.0

git switch -c lab-protected origin/main
git push -u origin lab-protected
```

Nếu repository đã có commit khởi tạo, bỏ qua bước tạo README hoặc điều chỉnh lệnh cho phù hợp. Xác nhận branch names và remote URL trước khi tiếp tục.

### 4.4. Ghi baseline

Trước khi thêm restrictions, ghi lại:
- Repository URL và workspace/project.
- Default branch.
- Branch names và commit SHA.
- Danh sách user/group và repository permissions.
- Các branch restrictions/permissions đang có.
- Merge checks hiện tại.
- Build status integration đang dùng.

Baseline giúp bạn phân biệt rule mới với quyền hoặc cấu hình đã tồn tại.

## 5. Thiết kế chính sách bảo vệ nhánh

Dùng ma trận sau làm mục tiêu lab:

| Nhánh | Direct write | Merge qua PR | Merge checks |
| --- | --- | --- | --- |
| `main` | Chỉ branch admins được ủy quyền để break-glass; developer không có direct write | Release maintainers | 2 approvals, build thành công, không còn task mở |
| `develop` | Chỉ branch admins nếu cần emergency write | Developers được merge qua PR khi đủ điều kiện | 1 approval và build thành công |
| `release/*` | Chỉ branch admins được ủy quyền để break-glass | Release maintainers và reviewer được chỉ định | 2 approvals, không có changes requested |
| `feature/*` | Developer có Write repository | Không áp dụng chính sách bảo vệ nghiêm ngặt | Không bắt buộc |

Điều chỉnh số approvals theo nhóm thực tế. Trong lab, dùng số nhỏ để có thể chứng minh cả trạng thái bị chặn và trạng thái được phép.

### 5.1. Vì sao main không nên cho direct write?

Nếu developer có thể push trực tiếp vào main, họ có thể bỏ qua:
- Reviewer approval.
- Pull request tasks.
- Build checks chạy trên PR.
- Quy trình trao đổi và lưu vết review.

Một branch rule tốt thường giới hạn direct write vào main, cho phép thay đổi qua PR và giới hạn nhóm được merge.

### 5.2. Phân biệt quyền tạo PR và quyền merge PR

Developer có thể được phép tạo PR, cập nhật source branch và phản hồi review nhưng không nhất thiết được phép merge vào main.

Hãy xác định rõ:
- Ai được push feature branch?
- Ai được tạo PR?
- Ai được approve?
- Ai được merge?
- Ai có quyền thay đổi branch rule?
- Bot có quyền gửi build status nhưng không có quyền merge hay không?

Không cấp Admin cho CI bot chỉ để bot có thể cập nhật build status.

## 6. Cấu hình trên Bitbucket Cloud

### 6.1. Mở Branch restrictions

1. Mở repository `branch-guard-lab`.
2. Chọn **More actions (···) → Settings** cạnh tên repository.
3. Mở **Workflow → Branch restrictions**.
4. Chọn **Add a branch restriction**.
5. Nhập branch name hoặc pattern.
6. Thiết lập quyền ghi, quyền merge và các restriction được giao diện cung cấp.
7. Lưu rule và kiểm tra rule xuất hiện trong danh sách.

Nếu cần áp dụng chung cho mọi repository trong một project, project admin có thể cấu hình project branch restrictions. Các rule ở project level sẽ được thực thi trên repository trong project đó. Với bài lab, ưu tiên repository-level để phạm vi thử nghiệm rõ ràng.

### 6.2. Bảo vệ nhánh main

Tạo rule cho branch `main`:
- Branch or pattern: `main`.
- Write access: chỉ `branch-admins` được ủy quyền cho tình huống khẩn cấp; nếu giao diện cho phép không cấp direct writers thì ưu tiên cấu hình đó.
- Merge access via pull requests: chỉ `release-maintainers`.
- Người không có branch write access sẽ không thể cập nhật nhánh; điều này cũng giới hạn khả năng xóa hoặc rewrite history của họ.
- Yêu cầu thay đổi đi qua pull request.

Cloud branch restrictions tập trung vào write access và merge access. Không giả định có các toggle riêng tương đương Data Center cho Prevent rewriting history hoặc Prevent deletion. Nếu cần cấm cả release maintainer rewrite/delete nhánh, hãy xác minh khả năng của giao diện/plan hiện tại và thiết kế quyền vận hành phù hợp; không coi rule giới hạn developer là bằng chứng rằng mọi writer đều bị chặn.

Mục tiêu là developer và release maintainer thông thường vẫn có thể làm việc qua PR nhưng không có direct write vào `main`. Nhóm branch-admins là ngoại lệ break-glass; mọi lần push trực tiếp của nhóm này phải có phê duyệt và audit riêng.

Nếu giao diện cung cấp tùy chọn “Only specific people or groups have write access”, chọn đúng group. Nếu cấu hình “Merge access via pull requests”, chỉ chọn người/nhóm được phép merge. Hai quyền này là hai điều kiện khác nhau.

### 6.3. Bảo vệ develop và release pattern

Tạo rule cho `develop`:
- Write access chỉ dành cho branch admins nếu cần emergency write; developer thông thường không có direct write.
- Merge access qua PR cho nhóm developers/reviewers theo workflow.
- Bật các merge checks sẽ dùng trong phần tiếp theo.

Tạo rule cho pattern `release/*`:
- Giới hạn write access vào branch admins được ủy quyền; release maintainers chỉ được merge qua PR.
- Giới hạn merge access qua PR.
- Bảo vệ xóa nhánh và rewrite history theo policy.

Branch patterns giúp áp dụng cùng chính sách cho các nhánh có tên theo quy ước. Kiểm tra pattern bằng cách tạo một nhánh test như `release/lab-guard` và xác nhận rule thực sự khớp.

### 6.4. Cấu hình merge checks trên Cloud

Trong Branch restrictions, thêm merge checks cho `main`:
- Minimum number of approvals: `2`.
- Minimum number of approvals from default reviewers: chọn số phù hợp nếu đã cấu hình default reviewers.
- No changes are requested.
- No unresolved pull request tasks.
- Minimum number of successful builds for the last commit with no failed builds: `1`.

Với `develop`, có thể đặt:
- Minimum number of approvals: `1`.
- No unresolved pull request tasks.
- Minimum number of successful builds: `1`.

Một số check chỉ thông báo trạng thái chưa đạt. Để chứng minh merge bị chặn trên Cloud, workspace cần plan hỗ trợ enforcement và admin phải bật **Prevent a merge with unresolved merge checks**. Nếu plan không có enforcement, ghi nhận check warning và không tuyên bố rằng merge đã bị hard-block.

### 6.5. Bật default reviewers và build status

Merge check chỉ có thể xác minh được điều kiện nếu có dữ liệu tương ứng:
- Cấu hình default reviewers nếu yêu cầu approval từ reviewer mặc định.
- Kết nối Bitbucket Pipelines hoặc CI tool để publish build status.
- Bảo đảm build status gắn với commit mới nhất của PR.
- Tạo pull request task để thử điều kiện no unresolved tasks.

Một pipeline chưa chạy hoặc không gửi status có thể khiến PR luôn ở trạng thái thiếu build. Đó là kết quả đúng theo policy, nhưng không chứng minh pipeline integration hoạt động. Hãy test cả đường gửi status.

## 7. Cấu hình trên Bitbucket Data Center

### 7.1. Mở Branch permissions

1. Mở repository sandbox.
2. Chọn **Repository settings → Branch permissions**.
3. Chọn **Add permission**.
4. Chọn Branch name, Branch pattern hoặc Branching model.
5. Chọn restriction cần áp dụng.
6. Thêm user/group exemption nếu có ngoại lệ đã được duyệt.
7. Chọn **Create**.

Nếu muốn áp dụng cho tất cả repository trong project, project admin có thể cấu hình tại **Project settings → Branch permissions**. Repository-level rules có thể bổ sung restrictions của project.

### 7.2. Tạo restriction cho main

Tạo các rule sau:

| Restriction | Mục đích |
| --- | --- |
| Prevent changes without a pull request | Chặn direct push, yêu cầu thay đổi qua PR |
| Prevent rewriting history | Chặn force push hoặc thao tác rewrite history |
| Prevent deletion | Chặn xóa branch/tag được bảo vệ |
| Prevent branch creation | Chặn tạo branch mới khớp pattern nếu policy yêu cầu |

Có thể thêm exemption cho nhóm release maintainer. Không thêm exemption đồng nghĩa restriction áp dụng cho tất cả user chịu ảnh hưởng của rule.

**Lưu ý:** Data Center branch permissions không tự chặn branch creation chỉ vì bạn bảo vệ một branch name/pattern. Nếu yêu cầu ngăn tạo branch mới khớp pattern, phải cấu hình **Prevent branch creation** riêng.

Để kiểm tra force push và deletion độc lập, tạo rule riêng cho branch sandbox `lab-protected`: bật **Prevent rewriting history** và **Prevent deletion**, nhưng vẫn giữ quyền push bình thường cho actor thử nghiệm. Không bật **Prevent changes without a pull request** trên branch test này, nếu không direct push sẽ bị chặn trước khi phép thử kiểm tra rewrite history.

### 7.3. Cấu hình merge checks trên Data Center

Mở **Repository settings → Merge checks** hoặc cấu hình ở project level:
- All reviewers approve.
- Minimum approvals.
- Minimum successful builds.
- No changes requested.
- No incomplete tasks.

Nếu project đã bật merge checks, repository có thể kế thừa hoặc override tùy cấu hình. Kiểm tra trạng thái **Inherit from project** trước khi kết luận rule không có hiệu lực.

Một số phiên bản Data Center cho project admin ngăn repository-level customization. Khi đó repository sẽ phải kế thừa project policy theo thiết lập được áp dụng.

### 7.4. Phân biệt branch permissions và merge checks trong Data Center

- Branch permission ngăn một thao tác Git hoặc cập nhật branch không được phép.
- Merge check ngăn PR merge nếu điều kiện chưa đạt.
- Repository permission xác định quyền nền của user.
- Branch permission được áp dụng sau quyền project/repository để thu hẹp quyền trên nhánh.

Ví dụ: user có Write repository nhưng không có commit access vào main do branch permission. User vẫn có thể push vào feature branch và tạo PR nếu các quyền khác cho phép.

## 8. Thực hành kiểm chứng: các trường hợp phải bị chặn

Chạy từng phép thử bằng user phù hợp. Lưu terminal output, PR URL hoặc ảnh chụp màn hình làm bằng chứng.

### 8.1. Test 1 — Developer push trực tiếp vào main

Đăng nhập hoặc dùng credential của user thuộc `developers`, không nằm trong nhóm ngoại lệ.

```bash
git switch main
printf "Direct write attempt\n" >> lab.txt
git add lab.txt
git commit -m "Try direct push to protected main"
git push origin main
```

**Kết quả mong đợi:** Bitbucket từ chối push do branch restriction/permission. Commit local có thể vẫn tồn tại; điều cần chứng minh là remote main không được cập nhật.

Kiểm tra lại remote:

```bash
git fetch origin
git log origin/main --oneline -5
```

Ghi nhận:
- User thực hiện.
- Thời điểm.
- Branch target.
- Error message từ Git.
- SHA của origin/main trước và sau test.

### 8.2. Test 2 — Developer không được merge PR vào main

1. Tạo PR từ `feature/lab-change` sang `main`.
2. Đảm bảo developer không thuộc nhóm có merge access.
3. Mở PR bằng developer account.
4. Thử thao tác Merge nếu giao diện cho phép hiển thị nút.
5. Ghi lại thông báo permission denied hoặc trạng thái merge bị khóa.

**Kết quả mong đợi:** developer không thể merge vào main. Developer vẫn có thể tạo PR và trao đổi review.

Nếu nút Merge vẫn hoạt động, kiểm tra:
- Rule có áp dụng đúng branch main không?
- User có nằm trong group exemption không?
- User có quyền Admin hoặc quyền đặc biệt không?
- Có rule khác cho phép merge không?
- Rule project-level/repository-level có xung đột không?

### 8.3. Test 3 — Force push vào nhánh được bảo vệ

Chỉ chạy trên branch sandbox có rule chống rewrite history. Tạo một commit local không còn fast-forward với remote bằng cách dùng branch thử và chuẩn bị sẵn điểm khôi phục.

```bash
git switch lab-protected
git log --oneline -3

# Tạo một commit mới và push bình thường để actor có write access.
git commit --allow-empty -m "Prepare history rewrite test"
git push origin lab-protected

# Thay SHA của commit vừa push bằng một commit khác.
git commit --amend --no-edit --allow-empty

# Chỉ chạy trên branch sandbox đã được xác nhận:
git push --force-with-lease origin lab-protected
```

**Kết quả mong đợi:** Data Center với restriction Prevent rewriting history từ chối force push. Actor phải có quyền push bình thường để phép thử cô lập được rule rewrite history.

Cloud branch restrictions chủ yếu giới hạn write access; nếu actor không có write access, force push sẽ bị từ chối vì thiếu quyền ghi chứ không phải một restriction độc lập chống rewrite history. Nếu workspace không có control riêng, ghi nhận đây là giới hạn của chính sách Cloud hiện tại.

### 8.4. Test 4 — Xóa nhánh được bảo vệ

Chỉ dùng branch lab có thể tạo lại, không dùng main production:

```bash
git push origin --delete lab-protected
```

**Kết quả mong đợi:** Data Center với restriction Prevent deletion từ chối thao tác. Trên Cloud, actor không có branch write access sẽ bị chặn; actor được phép ghi nhánh có thể có khả năng xóa hoặc rewrite history theo quyền Cloud. Xác nhận branch vẫn tồn tại bằng:

```bash
git ls-remote --heads origin lab-protected
```

Nếu branch bị xóa thành công, kiểm tra restriction có áp dụng lên branch name/tag pattern đó không và user có được miễn trừ hay không.

### 8.5. Test 5 — PR thiếu approval

1. Tạo PR vào main.
2. Không yêu cầu reviewer approve.
3. Thử merge bằng người có merge access.
4. Quan sát merge checks.

**Kết quả mong đợi:**
- Data Center: merge check Minimum approvals chặn merge.
- Cloud Premium: merge check chặn merge nếu enforcement được bật.
- Cloud plan không có enforcement: giao diện có thể chỉ cảnh báo; ghi nhận đây là warning, không phải hard block.

### 8.6. Test 6 — PR có build thất bại hoặc chưa có build

1. Tạo PR vào nhánh yêu cầu build.
2. Làm pipeline test thất bại hoặc chưa chạy.
3. Đảm bảo commit mới nhất không có successful build status.
4. Thử merge bằng người được phép merge.

**Kết quả mong đợi:** merge check yêu cầu successful build không đạt. Data Center hoặc Cloud Premium enforcement phải chặn merge; Cloud không có enforcement chỉ cảnh báo.

Sau đó chạy pipeline thành công và xác nhận build status gắn với đúng commit mới nhất. Nếu status cũ vẫn gắn với commit trước, check vẫn phải ở trạng thái chưa đạt.

### 8.7. Test 7 — PR còn task chưa hoàn tất

1. Thêm một task vào PR.
2. Để task ở trạng thái unresolved.
3. Thử merge.
4. Ghi lại merge check.
5. Resolve task và kiểm tra lại.

**Kết quả mong đợi:** PR bị chặn nếu policy no unresolved tasks được enforce. Trên Cloud plan không có enforcement, check có thể chỉ cảnh báo.

### 8.8. Test 8 — Reviewer yêu cầu thay đổi

1. Reviewer mở PR và chọn Changes requested.
2. Người tạo PR thử merge.
3. Quan sát merge check No changes requested.
4. Người tạo PR cập nhật code và reviewer xem lại.
5. Reviewer approve hoặc gỡ trạng thái Changes requested theo workflow.

**Kết quả mong đợi:** PR không đạt điều kiện khi vẫn còn Changes requested. Tùy cấu hình Cloud, trạng thái này có thể là warning hoặc hard block.

## 9. Chứng minh đường đi hợp lệ

Sau khi negative tests đã được ghi nhận, thực hiện positive path:

1. Developer tạo hoặc cập nhật `feature/lab-change`.
2. Push feature branch thành công.
3. Tạo PR nhắm tới `develop` hoặc `main`.
4. Reviewer được chỉ định đọc diff và approve.
5. Resolve toàn bộ PR tasks.
6. Chạy pipeline và xác nhận build của commit mới nhất thành công.
7. Đảm bảo không còn Changes requested.
8. Dùng maintainer được phép merge thực hiện merge.
9. Kiểm tra nhánh đích có merge commit hoặc commit theo merge strategy đã chọn.
10. Lưu PR URL, commit SHA và build URL.

Positive path quan trọng vì một policy quá chặt có thể chặn cả thay đổi hợp lệ. Mục tiêu là chỉ chặn hành động sai và vẫn duy trì luồng làm việc bình thường.

## 10. Ma trận kiểm thử và bằng chứng

| ID | Actor | Hành động | Kết quả mong đợi | Bằng chứng |
| --- | --- | --- | --- | --- |
| BR-01 | Developer | Push trực tiếp main | Bị từ chối | Git error, main SHA |
| BR-02 | Developer | Merge PR vào main | Bị từ chối nếu không có merge access | PR URL, permission message |
| BR-03 | Branch writer | Force push branch được bảo vệ | DC: bị chặn bởi Prevent rewriting history; Cloud: thiếu branch write bị chặn do quyền ghi, không phải anti-rewrite control riêng | Git error, restriction screenshot |
| BR-04 | Developer | Xóa branch được bảo vệ | DC: bị chặn bởi Prevent deletion; Cloud: developer không có branch write bị chặn | Git error, branch vẫn tồn tại |
| MC-01 | Merge-capable user | Merge PR không có approval | Bị chặn nếu check enforce | Merge check panel |
| MC-02 | Merge-capable user | Merge PR có build fail | Bị chặn nếu check enforce | Build status, merge panel |
| MC-03 | Merge-capable user | Merge PR còn task mở | Bị chặn nếu check enforce | PR task, merge panel |
| MC-04 | Merge-capable user | Merge PR có Changes requested | Bị chặn nếu check enforce | Reviewer state |
| POS-01 | Developer | Push feature branch | Thành công | Git push output |
| POS-02 | Reviewer | Approve PR | Thành công | PR activity |
| POS-03 | Maintainer | Merge PR đủ điều kiện | Thành công | Merge result, commit SHA |
| IAM-01 | Auditor | Push vào feature branch | Bị từ chối | Git error |
| ADM-01 | Branch admin | Xem/sửa branch rule | Được phép | Settings screenshot |

Với mỗi test, ghi cả cấu hình policy và actor thực hiện. Nếu test bị chặn do một lý do khác với mục tiêu, đánh dấu **INCONCLUSIVE** và chạy lại bằng actor phù hợp.

## 11. Chẩn đoán khi một test không cho kết quả mong đợi

### 11.1. Developer vẫn push được vào main

Kiểm tra:
- Rule có đúng repository và branch name không?
- Branch name là `main`, `master` hay một pattern khác?
- Developer có nằm trong exception group không?
- Project-level rule có đang áp dụng không?
- Một branch rule khác có cho phép ghi không?
- User có quyền Admin hoặc access key được miễn trừ không?
- Trên Data Center, bạn đã bật Prevent changes without a pull request hay chỉ cấu hình Prevent branch creation?

Nếu direct push vẫn được phép, merge checks của PR có thể bị bypass. Khóa direct write trước khi nghiệm thu chính sách PR.

### 11.2. PR thiếu approvals nhưng vẫn merge được

Kiểm tra:
- Merge check đã được bật chưa?
- Check áp dụng vào destination branch hay source branch?
- Có đủ default reviewers không?
- Người tạo PR có tự approve và hệ thống có tính approval đó không?
- Cloud plan có hỗ trợ enforcement không?
- Cloud đã bật Prevent a merge with unresolved merge checks chưa?
- Data Center repository có override project-level merge check không?

Trên Cloud, approval của PR author không được tính vào số approvals cần thiết theo tài liệu merge checks. Đảm bảo người thử nghiệm là reviewer độc lập.

### 11.3. Build check không nhận trạng thái

Kiểm tra:
- Pipeline có chạy trên commit mới nhất không?
- Build status có được publish về đúng commit SHA không?
- Integration đang gửi trạng thái vào đúng workspace/repository không?
- Có failed build cũ còn gắn với commit hiện tại không?
- Check yêu cầu số build thành công là bao nhiêu?
- PR source branch vừa thay đổi nên status cũ không còn áp dụng không?

Không sửa merge check để bỏ qua lỗi pipeline trước khi xác định vì sao status không được ghi nhận.

### 11.4. Data Center branch rule không chặn tạo branch

Đây có thể là hành vi đúng. Branch permissions của Data Center tập trung vào các thao tác cập nhật branch/tag hiện có. Nếu muốn chặn việc tạo branch mới khớp pattern, thêm restriction Prevent branch creation. Test riêng branch creation và update để chứng minh từng rule.

### 11.5. Project và repository rules khác nhau

Nếu project có rule áp dụng toàn bộ repositories, repository có thể kế thừa hoặc có thêm restrictions. Kiểm tra tất cả các cấp:
- Global/project permission.
- Project branch permission.
- Repository permission.
- Repository branch permission.
- Group membership và exceptions.

Không xóa project-level rule chỉ để làm repository lab chạy đúng. Xác định phạm vi mong muốn rồi thay đổi rule ở đúng cấp.

### 11.6. Branch pattern bị chồng lấn

Một rule cho `main` và một rule cho `*` có thể cùng áp dụng vào main. Rule cụ thể và rule wildcard có thể tạo kết quả khác với dự kiến nếu user/group xuất hiện ở cả hai. Kiểm tra toàn bộ pattern đang match branch và thử bằng từng actor; tránh tạo rule wildcard rộng khi chưa hiểu thứ tự/ưu tiên áp dụng.

## 12. Khôi phục môi trường sau lab

Sau khi lưu bằng chứng:

1. Xác nhận branch main vẫn có commit SHA đúng như baseline hoặc theo positive path đã ghi.
2. Xác nhận không còn nhánh thử nghiệm chứa thay đổi ngoài ý muốn.
3. Xóa test PR nếu chính sách lab yêu cầu.
4. Xóa branch thử nghiệm bằng tài khoản admin khi đã xác nhận không còn cần bằng chứng.
5. Giữ hoặc gỡ branch restrictions theo mục đích repository sandbox.
6. Thu hồi token tạm và credential của test account nếu được tạo riêng.
7. Ghi lại các rule đã bật và người chịu trách nhiệm.
8. Không xóa repository sandbox trước khi nộp bằng chứng hoặc hoàn tất review.

Nếu lab được dùng làm mẫu đào tạo, có thể giữ repository và restrictions để học viên sau lặp lại. Hãy reset dữ liệu test theo checklist riêng trước mỗi lớp.

## 13. Bài tập mở rộng

### 13.1. Bảo vệ nhánh theo pattern

Tạo rule cho:
- `release/*`
- `hotfix/*`
- `feature/*`

Xác minh nhánh `release/2.0` và `hotfix/security-fix` có nhận đúng rule. Kiểm tra một branch không khớp pattern để chứng minh rule không áp dụng ngoài phạm vi.

### 13.2. Quyền của bot

Tạo service account CI:
- Có quyền đọc repository.
- Có thể publish build status theo integration được dùng.
- Không có quyền merge vào main.
- Không được thay đổi branch restrictions.

Chứng minh bot có thể báo build thành công nhưng không thể merge hoặc push trực tiếp vào main.

### 13.3. So sánh project-level và repository-level

Tạo hai repository sandbox trong cùng project:
- Repository A kế thừa project branch restrictions.
- Repository B có rule repository-level bổ sung.

Kiểm tra thay đổi project-level ảnh hưởng A và B ra sao. Nếu repository-level override được cho phép, ghi lại khác biệt. Với Data Center, kiểm tra trạng thái inherit/override của merge checks.

### 13.4. Viết chính sách branch protection

Viết chính sách một trang cho nhóm, bao gồm:
- Nhánh nào được bảo vệ.
- Ai có direct write.
- Ai được merge qua PR.
- Số approvals.
- Build checks bắt buộc.
- Task và changes requested.
- Cách xử lý emergency hotfix.
- Ai được cấp exemption.
- Cách review/audit các ngoại lệ.

## 14. Mẫu biên bản thực hành

```text
Lab: Branch protection and blocked-operation proof
Repository: [workspace/repository]
Platform: [Bitbucket Cloud / Data Center]
Plan/version: [plan or version]
Date: [date]
Operator: [name]

Actors:
  Branch admin: [user/group]
  Release maintainer: [user/group]
  Developer: [user/group]
  Reviewer: [user/group]
  CI bot: [identity]
  Auditor: [user/group]

Branch policy:
  main:
    direct_write: [restricted to]
    merge_via_pr: [allowed actors]
    approvals: [number]
    successful_builds: [number]
    unresolved_tasks: [blocked / warning]
  develop:
    direct_write: [policy]
    merge_via_pr: [allowed actors]
  release_pattern:
    pattern: [pattern]
    restrictions: [list]

Evidence:
  BR-01 direct push: [blocked / passed unexpectedly / inconclusive]
  BR-02 unauthorized merge: [blocked / passed unexpectedly / inconclusive]
  BR-03 force push: [blocked / passed unexpectedly / inconclusive / not supported]
  BR-04 branch deletion: [blocked / passed unexpectedly / inconclusive]
  MC-01 missing approval: [blocked / warning / passed]
  MC-02 failed build: [blocked / warning / passed]
  MC-03 unresolved task: [blocked / warning / passed]
  MC-04 changes requested: [blocked / warning / passed]
  POS-01 feature push: [passed / failed]
  POS-02 review approval: [passed / failed]
  POS-03 authorized merge: [passed / failed]

Evidence links:
  Git output: [path or URL]
  Pull requests: [URLs]
  Build runs: [URLs]
  Settings screenshots: [paths]

Exceptions:
  [actor, scope, reason, approver, expiry]

Result:
  [PASS / FAIL / INCONCLUSIVE]
  Gaps: [list]
  Remediation owner: [name]
  Due date: [date]
```

## 15. Câu hỏi tự kiểm tra

1. Repository permission khác branch restriction như thế nào?
2. Vì sao developer có Write repository nhưng vẫn không nên có direct write vào main?
3. Branch permission và merge check kiểm soát hai giai đoạn nào?
4. Vì sao direct push có thể bypass merge checks của pull request?
5. Khi nào nên dùng branch name và khi nào dùng branch pattern?
6. Project-level branch restrictions có ảnh hưởng repository trong project như thế nào?
7. Ai nên có quyền merge vào main?
8. Vì sao author approval có thể không được tính vào minimum approvals?
9. Merge checks của Cloud plan không có enforcement khác Premium ra sao?
10. Làm thế nào để chứng minh một merge check thực sự hard-block?
11. Data Center branch permissions có tự chặn branch creation không?
12. Restriction nào của Data Center ngăn direct push và buộc dùng PR?
13. Làm thế nào để ngăn force push và branch deletion?
14. Vì sao phải test bằng developer account thay vì admin?
15. Vì sao bot CI không nên có Admin permission?
16. Nếu PR thiếu build status, cần kiểm tra những gì?
17. Khi project-level và repository-level rule khác nhau, cần xem xét điều gì?
18. Bằng chứng nào đủ để chứng minh direct push bị chặn?
19. Vì sao cần positive-path test sau negative tests?
20. Khi nào cần dùng INCONCLUSIVE thay vì PASS?

## 16. Checklist hoàn thành

- [ ] Tôi tạo repository sandbox và ghi baseline.
- [ ] Tôi chuẩn bị các actor có vai trò khác nhau.
- [ ] Tôi phân biệt repository permissions, branch restrictions và merge checks.
- [ ] Tôi bảo vệ main bằng direct-write restriction.
- [ ] Tôi giới hạn merge access qua pull request.
- [ ] Tôi áp dụng branch pattern cho release branches.
- [ ] Tôi cấu hình approvals, build status, unresolved tasks và changes requested.
- [ ] Tôi hiểu Cloud plan không có enforcement có thể chỉ hiển thị cảnh báo.
- [ ] Tôi bật Prevent a merge with unresolved merge checks nếu dùng Cloud Premium và cần hard-block.
- [ ] Tôi hiểu Data Center Prevent changes without a pull request, Prevent rewriting history và Prevent deletion.
- [ ] Tôi kiểm tra riêng Prevent branch creation trên Data Center.
- [ ] Tôi chứng minh direct push vào main bị từ chối.
- [ ] Tôi chứng minh actor không có merge access không thể merge PR.
- [ ] Tôi chứng minh force push và delete bị chặn trong sandbox hoặc ghi rõ khác biệt nền tảng.
- [ ] Tôi kiểm tra PR thiếu approval/build/task và ghi rõ block hay warning.
- [ ] Tôi chứng minh positive path vẫn hoạt động.
- [ ] Tôi lưu Git output, PR URLs, build results và ảnh settings.
- [ ] Tôi kiểm tra exceptions và quyền kế thừa.
- [ ] Tôi khôi phục hoặc giữ lab theo đúng mục đích và ghi lại trạng thái cuối.

**Kết luận:** Bảo vệ nhánh hiệu quả cần kết hợp quyền repository, branch restrictions/permissions và merge checks. Direct write vào nhánh quan trọng phải được kiểm soát để pull request policy không bị bypass. Sau khi cấu hình, hãy kiểm tra bằng actor thật: developer push, maintainer merge, reviewer approve và CI publish build status. Chỉ kết luận policy đạt khi có bằng chứng về cả trường hợp bị chặn lẫn luồng hợp lệ. Với Bitbucket Cloud, phải phân biệt merge check warning với hard enforcement theo plan; với Data Center, cần kiểm tra cả restriction Prevent branch creation và các merge checks được kế thừa từ project.

## Tài liệu tham khảo chính thức

- [Use branch permissions — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Configure a project's branch restrictions — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/)
- [Suggest or require checks before a merge — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Pull request and merge settings — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/)
- [Merge a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/)
- [Why a pull request is merged despite failing the merge checks? — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/why-a-pull-request-is-merged-despite-failing-the-merge-checks/)
- [Merge checks comparison between Bitbucket Server vs Bitbucket Cloud — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/merge-checks-comparison-between-bitbucket-server-vs-bitbucket-cloud/)
- [Using branch permissions — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/using-branch-permissions-1904480508.html)
- [Checks for merging pull requests — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/checks-for-merging-pull-requests-1904480398.html)
- [Branches — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/branches-1904480067.html)
