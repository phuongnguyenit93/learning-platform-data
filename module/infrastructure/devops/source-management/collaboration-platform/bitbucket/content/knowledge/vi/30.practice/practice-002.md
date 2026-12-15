# Tạo repository và thực hiện quy trình nhánh đến pull request

## Mục tiêu bài thực hành

Trong mô-đun **COLLABORATION_BITBUCKET**, nhóm phát triển sử dụng workspace, project và repository Git để tổ chức mã nguồn; dùng branch để phát triển thay đổi độc lập; dùng pull request (PR) để trao đổi, review và kiểm soát việc hợp nhất mã. Quy trình này kết nối quyền truy cập repository, quy ước đặt tên branch, commit, code review, merge checks và lịch sử thay đổi.

Bài thực hành hướng dẫn bạn hoàn thành một vòng cộng tác từ đầu đến cuối:

1. Tạo project và repository riêng cho bài lab.
2. Cấp quyền phù hợp cho developer và reviewer.
3. Clone repository về máy và xác định default branch.
4. Tạo feature branch, chỉnh sửa file, commit và push.
5. Mở pull request từ feature branch vào default branch.
6. Review diff, trao đổi nhận xét, cập nhật thay đổi và approve.
7. Kiểm tra merge conditions, merge PR và đồng bộ local repository.
8. Xác minh kết quả trong Bitbucket và Git.

Sau khi hoàn thành, bạn có thể tạo repository Git private trong workspace/project; phân biệt quyền tạo repository, quyền đọc/ghi và quyền merge; thực hiện chu trình clone → branch → edit → commit → push; chọn đúng source branch và destination branch; viết mô tả PR đủ ngữ cảnh; review bằng comments, tasks và approval; xử lý yêu cầu chỉnh sửa; nhận biết branch restrictions và merge checks; xác minh commit đã được hợp nhất vào default branch.

> **Môi trường thực hành:** Hướng dẫn chính dùng Bitbucket Cloud. Phần cuối nêu các điểm khác biệt của Bitbucket Data Center. Thực hiện trên workspace/project/repository lab được phép sử dụng; giữ repository ở chế độ Private. Không dùng repository production, không thay đổi branch policy dùng chung của nhóm và không đưa token/password vào URL, script, commit hoặc log. Tên workspace, project, repository và người dùng trong bài là ví dụ giả lập.

## 1. Kịch bản và vai trò

### 1.1. Kịch bản

Nhóm phát triển cần tạo một repository để lưu tài liệu hướng dẫn cộng tác. Developer tạo file mô tả quy trình làm việc trên branch riêng. Reviewer kiểm tra thay đổi, để lại một góp ý, xác nhận phần cập nhật và approve PR. Người có quyền merge hợp nhất thay đổi vào default branch.

~~~text
Workspace: learning-platform-lab
Project: COLLAB
Repository: team-handbook-lab
Default branch: main (hoặc tên default branch hiện có)
Feature branch: feature/add-collaboration-workflow
File thay đổi: README.md

Vai trò:
  Repository admin: tạo repository và cấp quyền
  Developer: tạo branch, commit, push, mở PR
  Reviewer: đọc diff, comment, tạo task, approve
  Merger: kiểm tra điều kiện và merge PR
~~~

Một người có thể đảm nhiệm nhiều vai trò trong lab nhỏ, nhưng nên dùng hai tài khoản khác nhau cho developer và reviewer để trải nghiệm đúng quy trình review.

### 1.2. Quyền cần có

| Vai trò | Quyền tối thiểu cần kiểm tra | Công việc |
| --- | --- | --- |
| Workspace/project admin | Quyền quản trị workspace/project phù hợp | Tạo project hoặc cấp quyền quản trị |
| Repository admin | Admin trên repository | Tạo repository, cấu hình quyền và branch policy |
| Developer | Write trên repository | Clone, tạo branch, push và mở PR |
| Reviewer | Read hoặc cao hơn, và được cấp quyền truy cập repository | Xem diff, comment và approve |
| Merger | Write hoặc Admin trên repository, đồng thời thỏa merge checks | Merge PR |

Người review phải có quyền truy cập repository để được thêm làm reviewer. Người approve không nhất thiết phải có quyền merge; người thực hiện merge cần quyền Write hoặc Admin và phải đáp ứng chính sách của repository.

### 1.3. Chuẩn bị trước khi bắt đầu

- Có tài khoản Bitbucket và quyền truy cập workspace lab.
- Có quyền tạo project/repository hoặc có admin hỗ trợ tạo sẵn.
- Máy tính đã cài Git.
- Có quyền đọc/ghi repository qua HTTPS token hoặc SSH key theo chính sách tổ chức.
- Có tài khoản reviewer thứ hai, hoặc một thành viên khác tham gia review.
- Biết tên default branch của repository. Không mặc định mọi repository đều dùng main; một số repository có thể dùng master hoặc tên khác.

Kiểm tra Git:

~~~bash
git --version
git config --get user.name
git config --get user.email
~~~

Nếu chưa cấu hình tên/email cho commit, đặt cấu hình phù hợp. Có thể cấu hình ở cấp máy hoặc chỉ trong repository lab:

~~~bash
git config user.name "Lab Developer"
git config user.email "developer@example.com"
~~~

Dùng địa chỉ email giả lập hoặc địa chỉ tổ chức được phép. Không dùng danh tính của người khác.

## 2. Tạo project và repository trên Bitbucket Cloud

### 2.1. Tạo hoặc chọn workspace

1. Đăng nhập Bitbucket Cloud.
2. Chuyển đến workspace do nhóm chỉ định.
3. Xác nhận bạn đang ở đúng workspace trước khi tạo repository.
4. Nếu workspace chưa có project cho lab, tạo project mới với key và tên phù hợp, ví dụ:
   - Project name: Collaboration Lab
   - Project key: COLLAB
5. Nếu project đã tồn tại, chọn project đó thay vì tạo bản trùng.

Project giúp nhóm gom các repository liên quan và có thể áp dụng cấu hình/quyền ở cấp project tùy mô hình quản trị.

### 2.2. Tạo repository

Trong workspace:

1. Chọn **Create → Repository**.
2. Chọn đúng **Workspace**.
3. Chọn project **Collaboration Lab** hoặc project lab đã được cấp.
4. Nhập repository name: **team-handbook-lab**.
5. Chọn quyền truy cập **Private**.
6. Ở **Include a README?**, chọn **Yes** để khởi tạo repository có nội dung.
7. Chọn **Git** làm version control system.
8. Chọn **Create**.

Sau khi tạo, Bitbucket mở trang Source của repository. Kiểm tra:

- Repository nằm trong workspace/project đúng.
- Repository đang Private.
- README.md đã xuất hiện.
- Default branch đã được tạo.
- URL clone đúng repository.

Tên repository có thể được chuẩn hóa thành slug trong URL. Hãy dùng URL clone mà Bitbucket cung cấp, không tự đoán slug.

### 2.3. Cấp quyền cho developer và reviewer

Trong repository:

1. Mở **Repository settings**.
2. Tìm phần **User and group access** hoặc mục quản lý quyền tương ứng của giao diện hiện tại.
3. Thêm developer hoặc group developer với quyền **Write**.
4. Thêm reviewer với quyền **Read** hoặc mức quyền phù hợp theo policy của nhóm.
5. Giữ quyền Admin cho những người thực sự quản trị repository.
6. Lưu thay đổi.
7. Yêu cầu developer và reviewer xác nhận họ có thể mở repository bằng tài khoản riêng.

Nếu quyền được kế thừa từ project hoặc workspace, kiểm tra effective access thay vì cấp thêm một quyền repository trùng lặp. Ưu tiên group do IAM/team owner quản lý để thay đổi thành viên có thể kiểm soát tập trung.

### 2.4. Ghi lại thông tin repository

| Trường | Giá trị cần ghi |
| --- | --- |
| Workspace | Tên workspace lab |
| Project | Collaboration Lab / key thực tế |
| Repository | team-handbook-lab |
| Visibility | Private |
| Default branch | Giá trị hiển thị trong Bitbucket |
| Repository URL | URL clone do Bitbucket cung cấp |
| Developer | Tài khoản/group được cấp Write |
| Reviewer | Tài khoản/group có quyền truy cập |
| Repository admin | Người chịu trách nhiệm cấu hình |

Không ghi access token, app password, private key hoặc password vào bảng này.

## 3. Clone repository về máy

### 3.1. Lấy URL clone

1. Mở repository **team-handbook-lab**.
2. Chọn **Clone**.
3. Chọn HTTPS hoặc SSH theo chính sách của tổ chức.
4. Sao chép URL do Bitbucket cung cấp.

HTTPS cần token phù hợp với Bitbucket Cloud và được nhập qua credential manager/prompt. SSH cần key đã được đăng ký với tài khoản hoặc access configuration phù hợp. Không nhúng token vào URL.

### 3.2. Clone

Thay placeholder bằng URL clone vừa sao chép:

~~~bash
git clone <repository-clone-url>
cd team-handbook-lab
~~~

Nếu repository đã được clone trước đó, chuyển vào thư mục hiện có thay vì clone lồng vào nhau.

Kiểm tra remote và trạng thái:

~~~bash
git remote -v
git status
git branch --show-current
git branch -a
git log -1 --oneline
~~~

Kết quả mong đợi:

- Remote origin trỏ đến đúng repository lab.
- Working tree sạch.
- Local branch hiện tại là default branch hoặc branch được Bitbucket khởi tạo.
- Có ít nhất một commit khởi tạo nếu README được tạo lúc tạo repository.

### 3.3. Xác định default branch

Trong Bitbucket, mở **Repository settings → Repository details** hoặc phần repository details tương ứng để xem default branch. Có thể đối chiếu với danh sách branches và branch được đánh dấu default.

Ghi lại tên chính xác. Trong phần tiếp theo, thay placeholder DEFAULT_BRANCH bằng tên đó. Nếu default branch là master, dùng master; không đổi tên branch chỉ để khớp ví dụ.

## 4. Tạo feature branch

### 4.1. Quy ước đặt tên

Tên branch nên ngắn, có ý nghĩa và cho biết loại công việc. Ví dụ:

| Prefix | Mục đích | Ví dụ |
| --- | --- | --- |
| feature/ | Tính năng mới | feature/add-collaboration-workflow |
| bugfix/ | Sửa lỗi | bugfix/fix-readme-link |
| hotfix/ | Sửa lỗi khẩn cấp | hotfix/restore-build |
| docs/ | Thay đổi tài liệu | docs/update-contribution-guide |
| chore/ | Công việc bảo trì | chore/update-tooling |

Ưu tiên chữ cái Latin, số, dấu gạch ngang, dấu gạch dưới và dấu gạch chéo. Tránh khoảng trắng và ký tự đặc biệt để tên branch tương thích với Git, shell và công cụ CI.

### 4.2. Đồng bộ default branch

Trước khi tạo branch:

~~~bash
git fetch origin
git switch DEFAULT_BRANCH
git pull --ff-only origin DEFAULT_BRANCH
~~~

Thay DEFAULT_BRANCH bằng tên branch thực tế. Lệnh pull với --ff-only chỉ cập nhật khi có thể fast-forward; nếu local branch đã diverge, Git sẽ dừng để bạn xử lý rõ ràng.

### 4.3. Tạo branch mới

~~~bash
git switch -c feature/add-collaboration-workflow
~~~

Kiểm tra:

~~~bash
git branch --show-current
git status
~~~

Kết quả mong đợi là branch hiện tại có tên **feature/add-collaboration-workflow** và working tree chưa có thay đổi.

Sơ đồ:

~~~mermaid
gitGraph
    commit id: "Initial README"
    branch feature/add-collaboration-workflow
    checkout feature/add-collaboration-workflow
    commit id: "Add workflow guide"
~~~

Feature branch tách khỏi default branch để developer có thể commit và push thay đổi trong khi phần còn lại của nhóm tiếp tục làm việc trên branch chính.

## 5. Thực hiện thay đổi và tạo commit

### 5.1. Chỉnh sửa README.md

Mở README.md bằng editor. Giữ nội dung hiện có và thêm phần sau ở cuối file:

~~~markdown
## Quy trình cộng tác

1. Tạo feature branch từ default branch mới nhất.
2. Thực hiện thay đổi trên feature branch.
3. Kiểm tra diff và chạy các kiểm tra phù hợp.
4. Commit với thông điệp mô tả rõ thay đổi.
5. Push branch lên Bitbucket.
6. Mở pull request và chỉ định reviewer.
7. Xử lý nhận xét, cập nhật commit và chờ approval.
8. Merge pull request khi các điều kiện được đáp ứng.

### Quy ước

- Không commit trực tiếp lên default branch.
- Mỗi pull request nên tập trung vào một mục tiêu.
- Mô tả pull request cần nêu mục đích, phạm vi và cách kiểm tra.
- Không commit password, API token, private key hoặc dữ liệu bí mật.
~~~

Lưu file. Nếu editor hỏi encoding, giữ UTF-8.

### 5.2. Kiểm tra thay đổi trước khi stage

~~~bash
git status --short
git diff --check
git diff -- README.md
~~~

Kiểm tra:

- Chỉ có file dự kiến được thay đổi.
- Không có whitespace errors.
- Không có token, password, key hoặc file cá nhân.
- Nội dung README không xóa nhầm thông tin khởi tạo.
- Diff chỉ thể hiện phần bổ sung mong muốn.

### 5.3. Stage và commit

~~~bash
git add README.md
git diff --cached
git commit -m "docs: add collaboration workflow"
~~~

Commit message nên nói rõ thay đổi. Ví dụ:

- docs: add collaboration workflow
- feat: add repository setup guide
- fix: correct clone instructions

Tránh message chung chung như update, changes hoặc test.

Kiểm tra commit:

~~~bash
git status
git log -1 --oneline
git show --stat --oneline HEAD
~~~

Kết quả mong đợi: commit mới nằm trên feature branch; working tree sạch.

## 6. Push feature branch lên Bitbucket

Chạy:

~~~bash
git push -u origin feature/add-collaboration-workflow
~~~

Tham số -u thiết lập upstream để những lần push/pull tiếp theo có thể dùng tên branch hiện tại mà không cần chỉ rõ remote/branch.

Xác minh:

~~~bash
git branch -vv
git ls-remote --heads origin
~~~

Mở repository trên Bitbucket, vào **Branches** và xác nhận branch **feature/add-collaboration-workflow** đã xuất hiện.

Nếu lệnh push bị từ chối:

- Xác nhận remote URL.
- Kiểm tra token/SSH key và credential helper.
- Kiểm tra developer có Write permission.
- Kiểm tra branch restriction có áp dụng với tên branch này không.
- Đọc thông báo pre-receive hook nếu có.

Không tăng quyền lên Admin để vượt lỗi push. Tìm đúng nguyên nhân và giữ branch policy của nhóm.

## 7. Tạo pull request

### 7.1. Mở form tạo PR

Trong repository:

1. Chọn **Create → Pull request**.
2. Kiểm tra **Source** là repository lab và branch **feature/add-collaboration-workflow**.
3. Kiểm tra **Destination** là cùng repository và default branch đã ghi ở bước 3.
4. Xem trước danh sách commits và diff.
5. Nhập title và description.
6. Chọn reviewer đã được cấp quyền truy cập repository.
7. Nếu chưa sẵn sàng review, dùng Draft pull request nếu giao diện/phiên bản hỗ trợ.
8. Chọn **Create pull request**.

Không đảo source và destination. Source là nơi chứa thay đổi; destination là branch sẽ nhận thay đổi sau khi merge.

### 7.2. Viết tiêu đề và mô tả PR

Ví dụ:

~~~text
Title:
docs: add collaboration workflow to README

Description:
## Mục đích
Bổ sung hướng dẫn cơ bản để developer hiểu quy trình branch, commit và pull request.

## Thay đổi
- Thêm các bước tạo feature branch.
- Mô tả cách commit và push.
- Ghi lại quy tắc review và merge.
- Nhắc nhở không đưa secrets vào repository.

## Cách kiểm tra
- Đã xem lại README.md trên feature branch.
- Đã chạy git diff --check.
- Không có file ngoài phạm vi tài liệu bị thay đổi.

## Lưu ý cho reviewer
Vui lòng kiểm tra thứ tự các bước và tính rõ ràng của quy ước.
~~~

Mô tả PR nên trả lời: vì sao cần thay đổi, thay đổi những file/phần nào, có ảnh hưởng đến behavior hoặc quy trình nào, đã kiểm tra bằng cách nào và reviewer cần chú ý điều gì.

Nếu PR liên quan issue/ticket, thêm mã tham chiếu theo quy ước của nhóm.

### 7.3. Kiểm tra PR trước khi gửi review

Trong PR:

- **Overview:** title, description, author, reviewers và trạng thái.
- **Commits:** danh sách commit thuộc PR.
- **Files changed/Diff:** các dòng thay đổi.
- **Activity:** comments, tasks và các sự kiện liên quan.
- **Builds/Checks:** kết quả pipeline hoặc build status nếu repository đã tích hợp.

Đảm bảo diff chỉ chứa thay đổi của feature branch. Nếu PR báo không có commits hoặc diff trống, kiểm tra source branch, destination branch và commit đã push.

## 8. Thực hiện code review

### 8.1. Công việc của reviewer

Reviewer mở PR và kiểm tra theo thứ tự:

1. Đọc title và description để hiểu mục đích.
2. Kiểm tra source/destination branch.
3. Mở **Files changed** và đọc toàn bộ diff.
4. Xem commits để xác định phạm vi thay đổi.
5. Kiểm tra logic, tính đầy đủ, khả năng bảo trì và coding/documentation conventions.
6. Xem kết quả build/test nếu có.
7. Đặt câu hỏi hoặc comment tại đúng file/dòng cần thảo luận.
8. Tạo task nếu có việc cần tác giả xử lý.
9. Chọn trạng thái review phù hợp: approve hoặc yêu cầu thay đổi theo quy trình của nhóm.

Một comment tốt mô tả vấn đề, lý do và đề xuất cụ thể. Ví dụ:

~~~text
Comment:
Phần này chưa nói rõ branch được tạo từ default branch mới nhất.
Đề nghị bổ sung bước fetch/pull trước khi tạo feature branch để
giảm nguy cơ phát triển trên nền commit cũ.
~~~

Không approve chỉ vì PR đã được tạo. Reviewer phải đọc diff và xác nhận thay đổi đáp ứng yêu cầu.

### 8.2. Comment, task và approval khác nhau

| Hành động | Ý nghĩa | Kết quả |
| --- | --- | --- |
| Comment | Trao đổi hoặc giải thích | Tạo thảo luận |
| Inline comment | Nhận xét tại file/dòng cụ thể | Giữ feedback gắn với diff |
| Task | Ghi việc cần hoàn thành | Theo dõi hạng mục còn mở |
| Approve | Xác nhận reviewer chấp nhận thay đổi | Tăng số approval theo merge checks |
| Request changes | Báo PR cần sửa trước khi chấp nhận | PR cần xử lý feedback/policy |

Comment không tự động thay thế approval. Task chưa hoàn tất có thể làm merge check không đạt nếu repository yêu cầu không còn task mở.

### 8.3. Thực hiện review trên Bitbucket Cloud

1. Mở PR từ notification hoặc danh sách pull requests cần review.
2. Đọc tab **Files changed**.
3. Chọn biểu tượng comment tại dòng cần góp ý.
4. Viết nhận xét cụ thể.
5. Nếu có nhiều nhận xét, dùng **Start review** để gom comment/task rồi **Finish review** theo giao diện.
6. Chọn **Approve** khi đã kiểm tra xong và chấp nhận thay đổi.
7. Nếu cần sửa, để lại feedback và chọn trạng thái review tương ứng với quy trình nhóm.

Người có quyền Read hoặc cao hơn có thể comment và approve PR trên Bitbucket Cloud. Người merge vẫn cần quyền Write hoặc Admin và phải thỏa các điều kiện merge.

## 9. Xử lý feedback và cập nhật PR

### 9.1. Developer đọc nhận xét

Developer quay lại PR, đọc comments và tasks. Phân loại:

- Phải sửa trước khi merge.
- Cần làm rõ bằng câu trả lời.
- Có thể ghi nhận thành công việc khác.
- Không đồng ý: giải thích bằng lý do kỹ thuật và trao đổi với reviewer.

Không đóng task hoặc resolve comment chỉ để làm PR sạch. Chỉ resolve sau khi đã xử lý hoặc hai bên thống nhất cách giải quyết.

### 9.2. Sửa trên cùng feature branch

Chuyển về branch:

~~~bash
git switch feature/add-collaboration-workflow
git pull --ff-only
~~~

Cập nhật README theo góp ý, ví dụ thêm câu yêu cầu đồng bộ default branch trước khi tạo feature branch. Sau đó:

~~~bash
git diff --check
git diff -- README.md
git add README.md
git commit -m "docs: clarify branch preparation"
git push
~~~

Vì branch đã có upstream từ bước push đầu tiên, có thể dùng git push mà không cần ghi lại remote và branch.

### 9.3. Xác nhận PR được cập nhật

Quay lại PR:

- Commit mới xuất hiện trong tab Commits.
- Diff thể hiện phần sửa.
- Reviewer có thể xem comment cũ và phần cập nhật.
- Task đã xử lý được resolve theo thỏa thuận.
- Approval được đánh giá lại theo policy hiện hành.

Nếu repository yêu cầu reset approvals khi source branch thay đổi, reviewer có thể cần review và approve lại. Không giả định approval trước đó luôn còn hiệu lực sau khi có commit mới.

## 10. Kiểm tra merge conditions

### 10.1. Kiểm tra trước khi merge

Trước khi merge, xác nhận:

- Source và destination đúng.
- PR không có conflict chưa giải quyết.
- Reviewers đã hoàn tất review.
- Số approval đạt yêu cầu.
- Không còn task mở nếu policy yêu cầu.
- Build/Pipeline status đạt yêu cầu nếu có tích hợp.
- Không có thay đổi ngoài phạm vi.
- Người merge có quyền Write/Admin.

### 10.2. Branch restrictions và merge checks

Repository admin có thể cấu hình policy cho default branch hoặc pattern branch.

Ví dụ policy lab:

| Quy tắc | Mục tiêu |
| --- | --- |
| Branch pattern: main | Áp dụng cho default branch nếu tên là main |
| Hạn chế direct write | Developer gửi thay đổi qua PR |
| Merge access qua PR | Chỉ người/nhóm được phép mới merge |
| Minimum approvals: 1 | Có ít nhất một reviewer approve |
| No unresolved pull request tasks | Không còn task mở |
| Successful build required | Build của commit mới nhất phải thành công nếu CI được tích hợp |

Trên Bitbucket Cloud, khả năng **enforce** merge checks phụ thuộc plan. Một số check có thể được đề xuất/cảnh báo trên plan không có Premium; để chặn merge khi check chưa đạt có thể cần Premium. Kiểm tra tính năng và plan của workspace trước khi coi check là một rào cản bắt buộc.

Branch restriction và merge checks cần được cấu hình cùng nhau. Nếu developer vẫn có quyền push trực tiếp vào main, họ có thể cập nhật branch mà không đi qua PR merge flow. Với branch quan trọng, hạn chế direct write theo policy và thử nghiệm bằng tài khoản developer trong sandbox.

### 10.3. Cấu hình policy trong lab (tùy chọn, cần repository admin)

Chỉ thực hiện nếu bạn có quyền admin trên repository lab:

1. Mở repository.
2. Chọn **More actions (…) → Settings**.
3. Mở **Branch restrictions**.
4. Thêm restriction cho đúng default branch.
5. Cấu hình quyền ghi/merge theo vai trò.
6. Thêm merge checks phù hợp plan và mục tiêu lab.
7. Lưu và kiểm tra rule áp dụng đúng branch.
8. Đăng nhập bằng developer account để xác minh hành vi bị chặn/được phép.

Nếu workspace có branch restriction cấp project, kiểm tra rule kế thừa trước khi thêm rule repository để tránh tạo policy chồng chéo.

## 11. Merge pull request

Khi tất cả điều kiện đạt:

1. Người có quyền merge mở PR.
2. Kiểm tra lại diff và approval.
3. Chọn **Merge**.
4. Chọn merge strategy theo convention của nhóm.
5. Kiểm tra tùy chọn đóng source branch sau khi merge.
6. Xác nhận merge.
7. Ghi nhận PR URL/ID và commit merge trong ticket/lab evidence.

### 11.1. Chọn merge strategy

| Strategy | Đặc điểm | Khi nào phù hợp |
| --- | --- | --- |
| Merge commit | Tạo merge commit, giữ quan hệ nhánh | Muốn giữ rõ lịch sử nhánh |
| Squash | Gộp nhiều commit thành một commit trên destination | Feature branch có nhiều commit nhỏ, muốn lịch sử gọn |
| Fast-forward | Di chuyển branch đích tiến tới commit mới nếu lịch sử cho phép | Nhóm muốn lịch sử tuyến tính |
| Rebase (trong workflow trước merge) | Đặt commit của feature branch lên nền mới | Nhóm có quy ước lịch sử tuyến tính; cần tuân thủ quy trình |

Tên và lựa chọn strategy có thể khác theo phiên bản/cấu hình repository. Dùng strategy được team quy định. Không force-push hoặc rewrite history trên branch dùng chung nếu chưa được phép.

### 11.2. Xác minh trên Bitbucket

Sau merge:

- PR hiển thị trạng thái **Merged**.
- Commit hoặc merge commit xuất hiện trong destination branch.
- README trên default branch có phần “Quy trình cộng tác”.
- Source branch đã được đóng hoặc còn tồn tại theo lựa chọn.
- Build/pipeline sau merge chạy đúng nếu repository đã cấu hình.

## 12. Đồng bộ local repository sau merge

Trên máy developer:

~~~bash
git fetch origin
git switch DEFAULT_BRANCH
git pull --ff-only origin DEFAULT_BRANCH
git log --oneline --decorate -5
git status
~~~

Thay DEFAULT_BRANCH bằng tên branch thực tế. Xác nhận README đã có thay đổi được merge và working tree sạch.

Nếu muốn xóa local feature branch sau khi đã xác nhận merge:

~~~bash
git branch -d feature/add-collaboration-workflow
~~~

Nếu branch remote được giữ lại và nhóm đã thống nhất xóa:

~~~bash
git push origin --delete feature/add-collaboration-workflow
~~~

Chỉ xóa branch feature sau khi xác nhận PR đã merge và branch không còn được dùng cho công việc khác. Không xóa default branch hoặc branch đang được người khác sử dụng.

## 13. Quy trình tổng thể

~~~mermaid
flowchart TD
    A["Tạo project/repository Private"] --> B["Cấp quyền developer và reviewer"]
    B --> C["Clone repository"]
    C --> D["Xác định default branch"]
    D --> E["Tạo feature branch"]
    E --> F["Chỉnh sửa file và kiểm tra diff"]
    F --> G["Commit và push branch"]
    G --> H["Tạo pull request"]
    H --> I["Reviewer đọc diff, comment và tạo task"]
    I --> J{"Cần chỉnh sửa?"}
    J -->|Có| K["Developer sửa, commit và push"]
    K --> I
    J -->|Không| L["Reviewer approve"]
    L --> M{"Merge checks đạt?"}
    M -->|Không| N["Xử lý build, approval, task hoặc conflict"]
    N --> I
    M -->|Có| O["Người có quyền merge PR"]
    O --> P["Đồng bộ default branch và xác minh"]
~~~

Luồng này thể hiện vòng phản hồi chính: review có thể yêu cầu nhiều lần cập nhật; mỗi commit mới được push lên source branch sẽ cập nhật cùng PR.

## 14. Biến thể trên Bitbucket Data Center

Các khái niệm Git và PR giống nhau, nhưng vị trí menu có thể khác Cloud.

### 14.1. Tạo repository

1. Mở project trên Bitbucket Data Center.
2. Chọn **Create repository**.
3. Nhập repository name và slug theo quy ước.
4. Chọn quyền truy cập ban đầu phù hợp.
5. Tạo repository.
6. Cấp project/repository permissions cho developer và reviewer theo chính sách.
7. Dùng clone URL HTTPS hoặc SSH do instance cung cấp.

Data Center có thể dùng context path trong URL, ví dụ **/scm/PROJECT/repository.git**. Luôn copy URL từ giao diện của instance.

### 14.2. Branch và PR

Có thể tạo branch từ giao diện Bitbucket hoặc Git CLI. Để tạo PR:

1. Mở repository.
2. Chọn **Create pull request** ở sidebar.
3. Chọn source branch và destination branch.
4. Kiểm tra Diff và Commits.
5. Nhập title/description và reviewers.
6. Tạo PR.
7. Reviewer comment/approve; developer push commit mới lên source branch để cập nhật PR.
8. Merge khi policy và quyền cho phép.

Data Center version khác nhau có thể hỗ trợ draft PR, reviewer rules, merge checks và merge strategy khác nhau. Đối chiếu tài liệu đúng version đang chạy.

## 15. Tình huống lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không thấy workspace/project | Đăng nhập sai account hoặc chưa được cấp quyền | Xác nhận account và workspace access |
| Không tạo được repository | Thiếu quyền tạo project/repository hoặc slug xung đột | Nhờ admin cấp quyền, chọn tên/slug khác |
| Clone báo repository not found | Sai URL hoặc thiếu quyền Read | Copy lại Clone URL và kiểm tra quyền |
| Clone/push báo authentication failed | Token hết hạn, sai username hoặc credential cache cũ | Xác minh loại token, scope và credential helper |
| Push báo permission denied | Thiếu Write hoặc branch restriction | Kiểm tra repository permission và branch policy |
| Branch đã tồn tại | Tên branch trùng | Fetch và dùng branch hiện có hoặc chọn tên khác sau khi kiểm tra |
| PR không có commits | Chưa push commit hoặc chọn sai source branch | Kiểm tra git log, remote branch và source/destination |
| PR diff có file ngoài dự kiến | Branch chứa commit/thay đổi không liên quan | Kiểm tra base branch, diff và tách commit/branch |
| Không thêm được reviewer | User chưa có repository access hoặc account sai | Cấp quyền truy cập và chọn đúng account |
| Reviewer không thấy PR | Notification/filter/workspace hoặc permission | Mở danh sách PR và kiểm tra reviewer/account |
| Approval không đủ | Merge check yêu cầu nhiều approval hơn | Thêm reviewer phù hợp và chờ approval |
| Merge bị block | Conflict, task mở, build fail hoặc check chưa đạt | Đọc trạng thái từng check và xử lý đúng nguyên nhân |
| PR bị đánh dấu merged ngoài quy trình | Có direct push/merge commit vào branch đích | Hạn chế direct write và yêu cầu merge qua PR |
| Sau merge local vẫn thấy code cũ | Chưa fetch/pull default branch | Fetch và pull đúng branch |
| Không xóa được local branch | Branch chưa merge hoặc đang checkout | Chuyển sang default branch, xác minh merge rồi xóa |
| Pipeline không chạy | YAML/trigger/permission/runner chưa cấu hình | Kiểm tra Pipelines config và runner/integration |

## 16. Bài thực hành mở rộng — Bật kiểm soát merge cho default branch

**Chỉ làm trên repository lab và khi có quyền repository admin.**

### Mục tiêu

Kiểm chứng rằng thay đổi lên default branch phải qua PR, có review và đáp ứng các điều kiện merge đã cấu hình.

### Nhiệm vụ

1. Mở Repository settings → Branch restrictions.
2. Tạo rule cho default branch.
3. Hạn chế direct write theo vai trò.
4. Cấu hình merge access qua pull request theo nhóm được phép.
5. Nếu plan hỗ trợ enforcement, yêu cầu tối thiểu một approval.
6. Nếu có CI, yêu cầu build của commit mới nhất thành công.
7. Nếu policy có task check, yêu cầu không còn task mở.
8. Tạo một branch thử nghiệm và PR chưa đủ approval.
9. Xác minh merge bị cảnh báo hoặc bị chặn đúng theo plan.
10. Approve và hoàn tất điều kiện còn thiếu.
11. Merge PR qua giao diện.
12. Xác nhận default branch nhận commit.

### Kết quả mong đợi

- Developer không thể push trực tiếp vào default branch nếu rule đã được cấu hình và áp dụng.
- PR hiển thị trạng thái approval/build/task.
- Người merge phải có quyền phù hợp.
- Merge chỉ thành công khi điều kiện enforcement của plan và repository được đáp ứng.

Nếu workspace Cloud không có Premium, một số merge checks có thể chỉ hiển thị cảnh báo và vẫn cho phép merge. Ghi nhận đúng kết quả theo plan, không kết luận policy đã enforce chỉ vì check được hiển thị.

## 17. Bài nộp và tiêu chí đánh giá

### 17.1. Bằng chứng cần nộp

| Bằng chứng | Nội dung |
| --- | --- |
| E1 — Repository | Trang repository thể hiện workspace/project, tên và Private visibility |
| E2 — Permissions | Danh sách developer/reviewer với mức quyền đã cấp; che email nhạy cảm nếu cần |
| E3 — Git clone | Output đã redact của remote, branch và trạng thái repository |
| E4 — Feature branch | Branch hiển thị trong Bitbucket và local Git |
| E5 — Commit | Commit message và file thay đổi |
| E6 — Push | Branch trên remote |
| E7 — Pull request | Source, destination, title, description và reviewer |
| E8 — Review | Comment/task và approval |
| E9 — Merge | PR trạng thái Merged và commit xuất hiện trên default branch |
| E10 — Local verification | Git log và working tree sau đồng bộ |

Không chụp hoặc nộp token, Authorization header, password, private key hay URL chứa secret.

### 17.2. Rubric

| Tiêu chí | Điểm |
| --- | ---: |
| Tạo đúng project/repository, giữ Private và ghi default branch | 10 |
| Cấp quyền đúng cho developer/reviewer/admin | 10 |
| Clone và xác minh remote/working tree | 10 |
| Tạo branch đúng quy ước và từ default branch mới nhất | 10 |
| Chỉnh sửa, kiểm tra diff và commit rõ ràng | 15 |
| Push branch và xác minh remote | 10 |
| Tạo PR đúng source/destination, mô tả đầy đủ | 10 |
| Thực hiện review, comment/task và approval | 10 |
| Kiểm tra merge conditions, merge đúng quyền | 10 |
| Đồng bộ local và cung cấp evidence an toàn | 5 |
| **Tổng** | **100** |

Mức đạt đề xuất: **80/100**, đồng thời không có lỗi nghiêm trọng về quyền truy cập hoặc lộ credential.

### 17.3. Câu hỏi phản tư

1. Vì sao không nên phát triển trực tiếp trên default branch?
2. Source branch và destination branch khác nhau như thế nào?
3. Tại sao reviewer phải có quyền truy cập repository?
4. Comment khác approval ở điểm nào?
5. Vì sao một commit mới có thể làm approval cần được review lại?
6. Merge checks có ý nghĩa gì khi branch vẫn cho phép direct push?
7. Khi fetch thành công nhưng push thất bại, cần kiểm tra những quyền nào?
8. Sau khi merge, vì sao cần fetch/pull lại local repository?
9. Trong nhóm nhiều developer, vì sao cần quy ước branch name và commit message?
10. Vì sao không lưu token trong remote URL hoặc file README?

## 18. Checklist hoàn thành bài lab

### Repository và access

- [ ] Đã chọn đúng workspace và project.
- [ ] Repository được tạo bằng Git và để Private.
- [ ] README khởi tạo tồn tại.
- [ ] Đã xác định default branch.
- [ ] Developer có Write permission.
- [ ] Reviewer có quyền truy cập repository.
- [ ] Chỉ người cần thiết có Admin.

### Git workflow

- [ ] Đã clone đúng URL.
- [ ] Đã xác minh remote origin.
- [ ] Đã fetch và cập nhật default branch.
- [ ] Đã tạo feature branch từ default branch mới nhất.
- [ ] Đã chỉnh sửa file đúng phạm vi.
- [ ] Đã chạy git diff --check.
- [ ] Commit message mô tả rõ thay đổi.
- [ ] Đã push branch và xác minh remote.

### Pull request và review

- [ ] Source/destination branch đúng.
- [ ] Title và description có đủ ngữ cảnh.
- [ ] Đã thêm reviewer có quyền truy cập.
- [ ] Đã đọc diff và commits.
- [ ] Reviewer đã comment/task khi cần.
- [ ] Developer đã xử lý feedback.
- [ ] Reviewer đã approve.
- [ ] Build và merge checks đã được kiểm tra nếu có.

### Merge và xác minh

- [ ] Người merge có quyền Write/Admin.
- [ ] PR không còn conflict hoặc điều kiện bắt buộc chưa đạt.
- [ ] Đã chọn merge strategy theo convention.
- [ ] PR hiển thị Merged.
- [ ] Thay đổi có trên default branch.
- [ ] Local repository đã fetch/pull.
- [ ] Working tree sạch.
- [ ] Evidence đã được lưu mà không chứa secrets.

## Tài liệu Atlassian chính thức

- [Create a repository in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-in-bitbucket-cloud/): tạo repository, chọn workspace/project, visibility và README.
- [Create and push a branch](https://support.atlassian.com/bitbucket-cloud/docs/create-and-push-a-branch/): tạo branch, checkout, commit và push.
- [Branch a repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-a-repository/): quy ước branch và cách tạo branch qua UI/Git.
- [Create a pull request for review](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/): chọn source/destination, mô tả PR và reviewer.
- [Review a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-a-pull-request/): xem diff, comment và approve/decline.
- [Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/): inline comments, tasks, review status và mark files as viewed.
- [Merge a pull request in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request-in-bitbucket-cloud/): merge strategy, xử lý branch behind và conflict.
- [Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/): branch restrictions, default reviewers, merge strategies và PR descriptions.
- [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): approvals, tasks, successful builds và điều kiện Premium.
- [Create a pull request — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/create-a-pull-request-776640384.html): quy trình PR trên Data Center; đối chiếu version instance.
- [Pull requests — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/pull-requests-776639997.html): branch workflow, review và merge trên Data Center.

> **Kết quả cần đạt:** Repository lab đã có một feature branch và một pull request được review, approve và merge vào default branch. Người học phải giải thích được quyền của từng vai trò, các bước Git đã thực hiện và điều kiện đã được kiểm tra trước khi merge.
