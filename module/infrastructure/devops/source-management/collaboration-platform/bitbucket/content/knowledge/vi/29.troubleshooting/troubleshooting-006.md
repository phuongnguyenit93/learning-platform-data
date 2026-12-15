# Giải quyết xung đột và kết quả kiểm tra bị lỗi thời

Pull request có thể không merge được dù code đã được review và CI từng báo xanh. Hai nguyên nhân thường gặp là **xung đột giữa source branch và destination branch**, và **kết quả kiểm tra không còn áp dụng cho commit hiện tại**. Xung đột xảy ra khi Git không thể tự kết hợp thay đổi; kết quả kiểm tra bị lỗi thời khi build, Code Insights report hoặc approval phản ánh một trạng thái source/target cũ hơn trạng thái đang được yêu cầu merge.

Muốn xử lý đúng, cần phân biệt ba lớp trạng thái: **Git graph và nội dung file**, **trạng thái pull request/merge checks**, và **kết quả CI/Code Insights gắn với commit hoặc merge result cụ thể**. Một build thành công trên commit cũ không chứng minh commit mới an toàn; một PR hết conflict cũng không có nghĩa build và review đã được cập nhật.

Bài học thuộc chương **Xử lý sự cố** của mô-đun **COLLABORATION_BITBUCKET**. Người học thực hành chẩn đoán và xử lý Git conflicts, PR merge failures, build statuses, merge checks và Code Insights trong quy trình cộng tác trên Bitbucket. Nội dung phân biệt Bitbucket Data Center với Bitbucket Cloud ở những chỗ hành vi hoặc cấu hình khác nhau.

> **Quy tắc cốt lõi:** giải quyết conflict bằng một commit có nội dung đã được kiểm tra, sau đó chạy lại các kiểm tra trên commit mới nhất (hoặc merge result commit nếu dùng merge queue). Không đánh dấu một build cũ thành thành công cho commit mới nếu CI chưa thực sự kiểm thử commit đó.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao source branch có thể xung đột với destination branch.
2. Phân biệt content conflict, modify/delete, add/add, rename và binary conflict.
3. Dùng Git để fetch, merge hoặc rebase destination branch vào source branch.
4. Đọc conflict markers và kiểm tra danh sách file chưa được resolve.
5. Hoàn tất hoặc hủy merge/rebase an toàn.
6. Đẩy commit giải quyết conflict và xác nhận PR cập nhật.
7. Phân biệt build status của commit cũ với build status của commit mới.
8. Chẩn đoán merge check yêu cầu số build thành công trên latest commit.
9. Hiểu vì sao nhiều build status FAILED vẫn làm Cloud merge check thất bại dù lần chạy gần nhất thành công.
10. Thiết kế build status key ổn định cho từng job CI.
11. Làm mới Code Insights reports/annotations khi diff thay đổi.
12. Kiểm tra approvals, requested changes và merge checks theo đúng nền tảng.
13. Xử lý transactional failure và trạng thái PR cập nhật bất đồng bộ.
14. Hiểu merge queue kiểm tra merge result commit và cần chạy lại khi kết quả không còn đại diện cho thay đổi sẽ merge.
15. Lập runbook, ma trận xác minh và bằng chứng sau xử lý.

## 2. Hiểu các trạng thái liên quan

| Thành phần | Đại diện cho điều gì? | Khi nào có thể lỗi thời? |
| --- | --- | --- |
| Source branch | Commit và nội dung nhóm đề xuất | Khi có commit mới, rebase, amend hoặc force-push |
| Destination branch | Trạng thái code sẽ nhận thay đổi | Khi có PR khác hoặc commit mới được merge |
| Pull request diff | Chênh lệch giữa source và destination theo merge base | Khi một trong hai branch thay đổi |
| Merge conflict | Git không thể tự kết hợp một số thay đổi | Khi source/target cùng thay đổi nội dung hoặc cấu trúc liên quan |
| Build status | Kết quả CI gắn với một commit SHA | Khi source branch tiến tới SHA mới hoặc build chạy trên commit khác |
| Code Insights report | Báo cáo chất lượng/annotation từ công cụ | Khi code hoặc diff được phân tích thay đổi |
| Approval / requested changes | Phản hồi của reviewer về một phiên bản PR | Khi source diff thay đổi; cách reset phụ thuộc nền tảng/cấu hình |
| Merge queue result | Commit kết hợp PR với target hiện tại và có thể các PR trước trong queue | Khi target hoặc queue thay đổi |

### 2.1. Ví dụ một PR có trạng thái không đồng bộ

~~~text
PR #42
  Source branch: feature/payment-timeout
  Source HEAD:   a1b2c3d
  Target branch: main
  Target HEAD:   e4f5a6b

CI:
  a1b2c3d -> SUCCESSFUL

Sau đó developer push commit mới:
  Source HEAD:   9c8d7e6

Kết quả:
  Build SUCCESSFUL của a1b2c3d vẫn là lịch sử hợp lệ
  nhưng không chứng minh code tại 9c8d7e6 đã pass.
~~~

Một PR có thể đồng thời hết conflict nhưng vẫn chưa đủ điều kiện merge vì commit mới chưa có build thành công, approvals đã bị reset hoặc Code Insights chưa được cập nhật.

## 3. Vì sao xảy ra merge conflict?

Git tạo merge base chung giữa hai branch rồi tính thay đổi từ base tới source và từ base tới target. Nếu hai phía sửa những vùng không thể tự kết hợp, Git yêu cầu người phát triển quyết định nội dung cuối.

Các tình huống thường gặp:

| Loại conflict | Ví dụ | Cách quyết định |
| --- | --- | --- |
| Content conflict | Hai branch sửa cùng dòng hoặc vùng gần nhau | Kết hợp ý định của hai thay đổi |
| Add/add | Hai branch cùng tạo file cùng đường dẫn | Chọn một file hoặc hợp nhất nội dung |
| Modify/delete | Một branch sửa file, branch kia xóa file | Xác định file còn cần thiết không |
| Rename/rename | Hai branch đổi tên cùng file theo hai hướng | Chọn tên đích và cập nhật references |
| Rename/modify | Một branch đổi tên, branch kia sửa file ở tên cũ | Giữ rename và áp dụng thay đổi phù hợp |
| Binary conflict | Hai branch thay đổi cùng ảnh, archive hoặc file nhị phân | Chọn artifact đúng hoặc tạo lại file |
| Directory/file | Một phía tạo file, phía kia tạo thư mục cùng tên | Điều chỉnh cấu trúc và đường dẫn |
| Submodule conflict | Hai phía cập nhật gitlink tới commit submodule khác nhau | Chọn commit submodule đã được xác minh |

### 3.1. Conflict không nhất thiết là lỗi của Git

Git không hiểu nghiệp vụ của source code. Ví dụ một branch đổi đơn vị thời gian từ giây sang mili giây, branch khác đổi timeout mặc định. Git có thể ghép văn bản thành công nhưng kết quả logic vẫn sai. Vì vậy, ngay cả khi không có conflict marker, cần xem lại diff và chạy test sau khi cập nhật target.

### 3.2. PR conflict và conflict trong local working tree

- **PR conflict:** Bitbucket phát hiện source và target không thể merge tự động theo trạng thái hiện tại.
- **Local conflict:** thao tác merge/rebase/cherry-pick trong clone tạo ra file chưa resolve.

Thông báo PR là dấu hiệu cần xử lý; nội dung xung đột cụ thể thường được giải quyết trong Git client rồi push trở lại source branch.

## 4. Chuẩn bị trước khi giải quyết conflict

Trước khi merge hoặc rebase target vào source:

1. Xác nhận đang ở đúng repository và đúng source branch.
2. Kiểm tra working tree; commit hoặc stash công việc chưa hoàn tất.
3. Fetch trạng thái mới nhất từ remote.
4. Xác nhận destination branch đúng với target của PR.
5. Trao đổi với người đang cùng làm trên source branch nếu branch được chia sẻ.
6. Ghi nhận commit SHA hiện tại để có thể đối chiếu.

~~~bash
git status --short
git branch --show-current
git remote -v
git fetch origin --prune
git log --oneline --decorate -8
~~~

Nếu working tree có thay đổi chưa commit, dừng lại và xử lý theo quy trình của nhóm. Không bắt đầu merge/rebase khi chưa hiểu những thay đổi local có thể bị ảnh hưởng.

### 4.1. Kiểm tra branch source và target

~~~bash
git branch -vv
git log --oneline --graph --decorate --all -20
git merge-base HEAD origin/main
~~~

Thay origin/main bằng remote-tracking branch thực tế của PR. Lệnh git merge-base giúp tìm commit chung; git log --graph giúp nhận ra source đang đi sau target, có commit phân kỳ hay đã được cập nhật.

## 5. Chọn merge hay rebase?

Hai cách phổ biến để đưa thay đổi mới từ target vào source:

| Cách | Lệnh | Lịch sử | Push sau xử lý |
| --- | --- | --- | --- |
| Merge target vào source | git merge origin/main | Giữ các commit hiện tại và tạo merge commit nếu cần | Push bình thường |
| Rebase source lên target | git rebase origin/main | Phát lại commit source trên nền target mới, SHA commit thay đổi | Thường cần force-with-lease nếu branch đã push |

Chọn theo quy ước repository:

- Dùng **merge** khi branch được nhiều người cùng sử dụng hoặc nhóm muốn tránh viết lại lịch sử.
- Dùng **rebase** khi branch feature cá nhân, nhóm muốn lịch sử tuyến tính và policy cho phép.
- Không tự ý rebase branch đang được nhiều người cùng push.
- Kiểm tra merge strategy và branch permissions của repository trước khi chọn.

Merge strategy mà Bitbucket dùng khi merge PR (merge commit, fast-forward, rebase, squash) là một quyết định riêng ở bước merge cuối. Việc cập nhật source branch để giải quyết conflict không bắt buộc phải dùng cùng strategy với thao tác merge PR.

## 6. Giải quyết conflict bằng merge

Ví dụ PR có source feature/payment-timeout, target main.

### 6.1. Fetch target và merge vào source

~~~bash
git fetch origin --prune
git switch feature/payment-timeout
git merge origin/main
~~~

Nếu Git báo conflict, thao tác merge đang dở và repository có các file chưa resolve. Không push trạng thái này lên remote.

### 6.2. Xem file bị conflict

~~~bash
git status
git diff --name-only --diff-filter=U
git diff --cc
~~~

git status liệt kê trạng thái từng file. --diff-filter=U lọc file chưa merge. git diff --cc hiển thị combined diff để hiểu các phía đã thay đổi gì.

### 6.3. Đọc conflict markers

Một conflict text thường có dạng:

~~~text
<<<<<<< HEAD
timeout = 30
=======
timeout = 45
>>>>>>> origin/main
~~~

- Phần sau <<<<<<< là nội dung của phía đang checkout trong merge.
- Phần giữa ======= và >>>>>>> là nội dung từ phía được merge vào.
- Các marker chỉ là dấu phân vùng; chúng không phải nội dung cuối.

Người xử lý phải chọn một giá trị hoặc kết hợp logic hai phía. Xóa marker mà không quyết định nội dung sẽ làm code sai hoặc file không hợp lệ.

### 6.4. Resolve, stage và hoàn tất

~~~bash
git add src/config/timeout.yml
git diff --cached
git diff --check
git merge --continue
~~~

Lặp lại với tất cả file conflict. Sau khi merge hoàn tất, chạy test liên quan và kiểm tra commit graph:

~~~bash
git status
git log --oneline --graph -10
git push origin feature/payment-timeout
~~~

Push commit giải quyết conflict lên source branch của PR. PR vẫn mở; Bitbucket sẽ cập nhật diff/conflict state theo trạng thái mới.

### 6.5. Hủy merge nếu cần dừng

Nếu nhận ra đang merge nhầm target hoặc chưa sẵn sàng resolve, có thể hủy thao tác đang dở:

~~~bash
git merge --abort
git status
~~~

Hủy merge trước khi tiếp tục với branch đúng. Lệnh abort an toàn nhất khi working tree sạch trước khi bắt đầu merge; nếu đã có thay đổi local từ trước, kiểm tra và bảo toàn chúng trước khi thao tác.

## 7. Giải quyết conflict bằng rebase

Rebase phát lại từng commit source trên target mới. Mỗi commit được replay có thể tạo conflict riêng; cần giải quyết lần lượt.

### 7.1. Bắt đầu rebase

~~~bash
git fetch origin --prune
git switch feature/payment-timeout
git rebase origin/main
~~~

Khi Git dừng vì conflict, xem file:

~~~bash
git status
git diff --name-only --diff-filter=U
~~~

Sửa file, stage và tiếp tục:

~~~bash
git add src/config/timeout.yml
git diff --cached
git rebase --continue
~~~

Nếu commit tiếp theo cũng conflict, lặp lại cho tới khi rebase hoàn tất.

### 7.2. Hủy rebase khi chọn sai hướng

~~~bash
git rebase --abort
git status
~~~

git rebase --abort đưa branch về trạng thái trước khi rebase bắt đầu theo khả năng của Git. Vì vậy cần bắt đầu từ working tree sạch và giữ lại mọi thay đổi quan trọng trước thao tác.

### 7.3. Push sau rebase

Rebase tạo SHA mới cho các commit được phát lại. Nếu branch đã có trên remote, push thường có thể bị từ chối vì lịch sử đã thay đổi.

~~~bash
git push --force-with-lease origin feature/payment-timeout
~~~

Chỉ dùng --force-with-lease khi:

- Nhóm cho phép rewrite history của branch đó.
- Đã fetch trạng thái remote mới nhất.
- Đã trao đổi với người khác đang làm trên branch.
- Đã xác nhận không ghi đè commit mới của đồng đội.

--force-with-lease giúp từ chối push nếu remote đã thay đổi ngoài kỳ vọng, nhưng không thay thế việc phối hợp trên branch dùng chung. Nếu không chắc, chọn merge thay vì rebase.

## 8. Xử lý các trường hợp conflict đặc biệt

### 8.1. Modify/delete

Một phía sửa file, phía kia xóa file. Hỏi:

- File còn được sử dụng không?
- Thay đổi của phía sửa đã được chuyển sang module/file mới chưa?
- Các references, tests, build scripts còn trỏ tới file không?

Nếu giữ file, khôi phục nội dung cần thiết rồi stage. Nếu xóa, xác nhận việc xóa không làm mất thay đổi nghiệp vụ và stage trạng thái xóa.

### 8.2. Add/add

Hai phía cùng tạo file cùng tên. So sánh hai nội dung và hợp nhất thành một file duy nhất; kiểm tra import, schema, test fixtures và references.

### 8.3. Rename/rename hoặc rename/modify

Dùng git status để xác định tên file ở mỗi phía. Chọn một tên cuối, cập nhật import/path/documentation và kiểm tra file không bị nhân đôi. Với case-sensitive path, kiểm tra cả môi trường Windows và Linux nếu dự án build trên cả hai.

### 8.4. Binary files

Git thường không thể hợp nhất nội dung nhị phân. Chọn version đúng theo nguồn nghiệp vụ, hoặc tạo lại artifact từ source. Với ảnh thiết kế, tài liệu nhị phân hoặc file model, nên nhờ owner xác nhận trước khi bỏ một phía.

### 8.5. Submodule

Submodule conflict thường là xung đột gitlink: hai branch trỏ tới hai commit khác nhau của repository con. Chọn commit submodule đã được kiểm tra, vào repository con để xác minh commit tồn tại, rồi stage đường dẫn submodule trong repository cha.

### 8.6. Chọn ours hoặc theirs

Trong một merge thông thường, --ours là phiên bản của branch đang checkout, --theirs là phiên bản được merge vào. Có thể dùng:

~~~bash
git checkout --ours -- path/to/file
git checkout --theirs -- path/to/file
~~~

Đây là lựa chọn thay toàn bộ file bằng một phía; không dùng khi cần hợp nhất hai thay đổi. **Trong rebase, ý nghĩa thực tế của ours/theirs dễ gây nhầm** vì Git đang replay commit lên upstream; hãy đọc git status, git show và nội dung hai phía trước khi dùng. Sau khi chọn, vẫn phải review và test file.

## 9. Kiểm tra kết quả sau khi resolve

Một thao tác resolve chỉ hoàn tất về kỹ thuật khi không còn file unmerged và nội dung cuối đã được kiểm tra.

~~~bash
git status
git diff --check
git diff --cached
git diff origin/main...HEAD
~~~

Checklist:

- Không còn conflict markers như <<<<<<<, =======, >>>>>>>.
- Không bỏ sót thay đổi có ý nghĩa từ source hoặc target.
- Không có file vô tình bị xóa, đổi tên hoặc stage nhầm.
- Không còn file unmerged trong git status.
- Tests liên quan và static checks chạy thành công.
- Commit mới được push lên source branch.
- PR diff và conflict banner đã cập nhật.

Đừng chỉ tìm marker bằng text search rồi kết luận sạch; marker có thể xuất hiện hợp lệ trong tài liệu test. Kết hợp git status, git diff và review nội dung.

## 10. PR vẫn báo conflict sau khi đã push

Các nguyên nhân phổ biến:

1. Push nhầm branch hoặc nhầm remote.
2. Commit resolve chưa được push.
3. Một file conflict khác vẫn chưa resolve.
4. Target branch lại có commit mới sau lần fetch.
5. PR đang trỏ tới source/target khác với branch local.
6. Bitbucket chưa hoàn tất xử lý cập nhật trạng thái PR bất đồng bộ.

Chẩn đoán:

~~~bash
git branch --show-current
git remote -v
git status
git fetch origin --prune
git log --oneline --decorate -8
git merge-base HEAD origin/main
~~~

Đối chiếu source HEAD với commit mới nhất trên remote branch và target branch với PR. Refresh trang PR sau khi push. Nếu target tiếp tục thay đổi, lặp lại quy trình cập nhật source và resolve conflict.

Với Bitbucket Data Center, việc cập nhật trạng thái PR sau khi source/target thay đổi có thể chạy bất đồng bộ. Nếu merge attempt thất bại do transactional failure, chờ một khoảng ngắn, refresh PR để tải trạng thái mới nhất rồi thử lại khi trạng thái đã ổn định; không click merge liên tục.

## 11. Hiểu build status gắn với commit SHA

CI báo kết quả cho một commit cụ thể, thường thông qua commit SHA. Bitbucket hiển thị build statuses trong pull request theo commit; một commit có thể có nhiều build statuses từ các job/integration khác nhau.

Ví dụ:

| Commit | Job | Kết quả |
| --- | --- | --- |
| a1b2c3d | Unit tests | SUCCESSFUL |
| a1b2c3d | Integration tests | SUCCESSFUL |
| a1b2c3d | Security scan | SUCCESSFUL |
| 9c8d7e6 | Unit tests | INPROGRESS |
| 9c8d7e6 | Integration tests | Chưa có |
| 9c8d7e6 | Security scan | Chưa có |

Nếu 9c8d7e6 là latest commit, ba kết quả của a1b2c3d không thể thay thế các kiểm tra cần chạy trên commit mới. Điều này xảy ra sau:

- Push thêm commit.
- Rebase source branch.
- Amend hoặc squash commit.
- Resolve conflict và tạo merge commit.
- Force-push thay lịch sử source branch.

### 11.1. Cách xác định build có đúng commit không

1. Lấy latest source SHA từ PR/branch.
2. Mở Build/CI job và xem commit SHA mà job thực sự checkout.
3. So sánh hai SHA.
4. Xác nhận build status đang hiển thị cho đúng SHA đó.
5. Nếu khác nhau, trigger build mới hoặc sửa webhook/CI trigger.

Không chỉ dựa vào tên branch hoặc build gần nhất theo thời gian. Một job có thể đang chạy từ commit cũ nếu webhook bị trễ hoặc pipeline checkout sai ref.

## 12. Merge checks và kết quả build bị lỗi thời

Merge checks là điều kiện bảo vệ target branch. Một PR có thể có build xanh nhưng vẫn không đạt merge check vì:

- Build xanh thuộc commit cũ.
- Chưa đủ số build bắt buộc trên latest commit.
- Có build FAILED hoặc INPROGRESS chưa được xử lý.
- Một required build cụ thể chưa được báo cáo.
- Code Insights report/annotation chưa đáp ứng điều kiện.
- PR còn thiếu approval hoặc task chưa hoàn tất.
- Source branch đã thay đổi và cần review/build lại.

### 12.1. Bitbucket Data Center

Data Center có các merge checks mặc định như:

- All reviewers approve.
- Minimum approvals.
- Minimum successful builds.
- No changes requested.
- No incomplete tasks.

Có thể thêm custom merge checks và Code Insights merge checks. Required builds có thể yêu cầu các build cụ thể phải thành công trên target branches được chọn; khả năng/cách cấu hình phụ thuộc phiên bản và CI integration. Kiểm tra cả project-level và repository-level settings vì repository có thể kế thừa hoặc override cấu hình project.

Minimum successful builds và Required builds phải được đọc theo đúng cấu hình CI của repository. Với Required builds của Data Center, Atlassian nêu rõ build được chọn phải thành công trên **latest commit của source branch** đối với target branches được bảo vệ. Các merge check minimum successful builds cũng được dùng để chặn PR khi build chưa đạt; khi source có commit mới, hãy xác minh status gắn với SHA mới và chạy lại các job cần thiết.

### 12.2. Bitbucket Cloud

Cloud hiển thị build statuses theo từng commit trong PR. Với workspace Premium, repository admin có thể yêu cầu:

- Một số lượng successful builds trên latest commit.
- Không có failed builds trên latest commit.

Merge checks có thể được đề xuất hoặc enforced tùy plan và cấu hình. Premium có thêm các tùy chọn như reset approvals khi source branch thay đổi, giữ approvals nếu diff không đổi và ngăn merge khi còn unresolved merge checks. Kiểm tra cấu hình thật của workspace/repository trước khi suy luận một approval cũ có còn hiệu lực hay không.

### 12.3. Phân biệt build cũ với build lỗi

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| SUCCESSFUL trên SHA cũ | Build đã pass code cũ | Chạy lại trên latest SHA nếu cần |
| Không có status trên latest SHA | CI chưa báo kết quả cho commit mới | Kiểm trigger/checkout và chạy build |
| INPROGRESS trên latest SHA | Build chưa kết thúc | Chờ kết quả hoặc điều tra job bị treo |
| FAILED trên latest SHA | Build mới nhất có lỗi | Sửa code/build environment và chạy lại |
| SUCCESSFUL nhưng merge check vẫn fail | Có thể thiếu job, còn failed status khác hoặc status key sai | Kiểm tất cả statuses, keys và required builds |

## 13. Nhiều build statuses trên cùng commit trong Bitbucket Cloud

Atlassian có một tình huống cụ thể: một commit có hai build statuses FAILED và một SUCCESSFUL. Merge check “minimum number of successful builds for the last commit with no failed builds and no in progress builds” vẫn fail vì merge check đánh giá **tất cả build statuses gắn với latest source commit**, không chỉ status mới nhất theo thời gian.

### 13.1. Ví dụ status key không ổn định

Một Jenkins job gửi status cho cùng commit nhiều lần:

| Lần chạy | key | state |
| --- | --- | --- |
| Build 1 | unit-184 | FAILED |
| Build 2 | unit-185 | FAILED |
| Build 3 | unit-186 | SUCCESSFUL |

Ba status khác key vẫn tồn tại. Merge check có thể nhìn thấy hai FAILED và chặn merge dù build gần nhất thành công.

### 13.2. Dùng key ổn định cho cùng logical job

Với API tạo commit build status, dùng cùng key cho những lần chạy lại của **cùng một logical job**. Status mới sẽ ghi đè status cũ có cùng key:

~~~json
{
  "key": "unit-tests",
  "name": "Unit tests",
  "state": "SUCCESSFUL",
  "url": "https://ci.example.com/job/unit-tests/186",
  "description": "Tests passed for the current commit"
}
~~~

Ví dụ này chỉ minh họa payload; URL CI và commit endpoint cần được thay theo môi trường. Dùng key khác nhau cho các job độc lập như unit-tests, integration-tests và security-scan, để mỗi required job có status riêng. Không dùng chung một key cho nhiều job vì kết quả của job này có thể ghi đè job khác.

### 13.3. Không sửa xanh bằng cách ghi status giả

Không gửi SUCCESSFUL chỉ để vượt merge check khi job chưa thực sự chạy hoặc chưa pass. Nếu status cũ sai do lỗi CI integration:

1. Kiểm tra job đã checkout đúng SHA chưa.
2. Xác minh kết quả thực tế của job.
3. Sửa key mapping hoặc status publishing logic.
4. Gửi status hợp lệ theo commit SHA và logical job.
5. Xác nhận PR hiển thị trạng thái mới.

## 14. Chẩn đoán build status không được cập nhật

Khi latest commit không có status hoặc status vẫn cũ:

### 14.1. Kiểm tra trigger

- Webhook push/PR event có được gửi không?
- CI job có được trigger từ đúng repository không?
- Branch filter có loại source branch không?
- Job có bị skip do path filter hoặc condition không?
- CI queue có đang tắc hoặc runner/agent offline không?

### 14.2. Kiểm tra checkout SHA

Trong CI log, in SHA thực tế:

~~~bash
git rev-parse HEAD
git status --short
~~~

So sánh với latest source SHA của PR. Nếu CI dùng shallow clone, detached HEAD hoặc merge ref, cần xác định chính xác commit đang được kiểm tra.

### 14.3. Kiểm tra status publisher

- API call có trả thành công không?
- Status gắn vào commit SHA nào?
- Key có ổn định cho cùng job không?
- State có dùng đúng enum INPROGRESS, SUCCESSFUL hoặc FAILED không?
- URL trỏ tới build log có truy cập được không?
- CI đang gửi status lên đúng workspace/repository không?

### 14.4. Kiểm tra nhiều integration

Nếu Jenkins, Bamboo, Pipelines và security scanner cùng gửi status, lập bảng job/key. Một job cũ có thể gửi FAILED muộn sau khi job mới đã SUCCESSFUL. Kiểm timestamp, commit SHA và key để xác định nguồn status đang làm merge check fail.

## 15. Code Insights report và annotation bị lỗi thời

Code Insights có thể hiển thị static analysis, security scan, unit tests, coverage, build status và annotations trên pull request.

Ở một số phiên bản Bitbucket Server/Data Center cũ, annotation có thể hiện thông báo **possibly obsolete** khi cả source và target cùng thay đổi một file. Bitbucket không thể xác định annotation trên dòng cũ còn chính xác hay không vì nội dung/dòng đã thay đổi. Đây là hành vi phụ thuộc phiên bản; tài liệu Code Insights Data Center hiện hành mô tả reports và annotations nhưng không nêu cảnh báo này trong mọi phiên bản. Nếu UI của instance đang dùng hiển thị cảnh báo, đừng coi report là chắc chắn sai: reviewer cần xác minh theo diff hiện tại và yêu cầu scanner tạo kết quả mới khi phù hợp.

Quy trình:

1. Xác định commit SHA và diff mà report phân tích.
2. So sánh với source/target hiện tại của PR.
3. Trigger scanner/test lại trên commit mới hoặc merge result theo policy.
4. Publish report/annotations mới với reporter key phù hợp.
5. Kiểm tra annotation có còn nằm trên changed lines liên quan không.
6. Nếu lỗi là thật, sửa code; nếu annotation cũ không còn áp dụng, thay report theo API/integration được hỗ trợ.

Code Insights merge checks có thể yêu cầu report tồn tại, report pass/fail theo điều kiện hoặc không có annotation ở mức severity bị cấm trên diff. Không bỏ qua check chỉ vì annotation được đánh dấu possibly obsolete; cập nhật report để reviewer có bằng chứng hiện tại.

## 16. Approvals và requested changes sau khi source branch đổi

Một approval là đánh giá của reviewer về thay đổi họ đã xem. Khi source branch thay đổi, reviewer cần kiểm tra lại diff trước khi merge.

### 16.1. Bitbucket Cloud

Với Premium, admin có thể cấu hình:

- Reset approvals khi source branch được sửa đổi.
- Giữ approvals nếu diff không thay đổi, ví dụ empty commit hoặc rebase không làm thay đổi diff.
- Reset requested changes khi source branch được sửa đổi.

Nếu workspace bật reset approvals, sau mỗi push làm source branch đổi, reviewers cần approve lại. Nếu không bật, vẫn nên yêu cầu reviewer xem lại phần diff mới theo quy trình nhóm.

### 16.2. Bitbucket Data Center

Data Center có merge checks như minimum approvals, all reviewers approve, no changes requested và no incomplete tasks. Hành vi chi tiết phụ thuộc phiên bản, plugin/custom merge checks và cấu hình project/repository. Không giả định tùy chọn reset approvals của Cloud Premium tồn tại giống hệt trong Data Center.

### 16.3. Cách xử lý

- Xem activity của PR để xác định source SHA thay đổi lúc nào.
- Kiểm reviewer nào đã xem commit/diff mới.
- Xử lý requested changes còn tồn tại.
- Xác nhận đủ approvals theo merge checks.
- Chạy lại các kiểm tra bắt buộc trên code mới.

## 17. Target branch thay đổi trong khi PR đang mở

Khi target branch nhận commit mới, source có thể trở nên behind hoặc conflict. Một số merge check Cloud có thể giới hạn số commit source được phép behind target.

Quy trình:

1. Fetch target mới nhất.
2. Xác định source có conflict hay chỉ behind.
3. Nếu chỉ behind, cập nhật source bằng merge/rebase theo policy.
4. Nếu có conflict, resolve theo các phần trước.
5. Push source mới.
6. Chạy lại CI và cập nhật approvals/reports theo cấu hình.

Không đồng nhất behind với conflict: branch có thể behind mà Git vẫn merge tự động được. Ngược lại, chỉ một thay đổi nhỏ cùng dòng cũng có thể tạo conflict dù branch chỉ behind một commit.

## 18. Merge queue và merge result commit

Merge queue kiểm tra thay đổi trong bối cảnh code thực tế sẽ được merge vào target, thay vì chỉ kiểm source branch độc lập.

### 18.1. Cách hoạt động

1. PR được thêm vào queue.
2. Bitbucket tạo merge result commit từ PR, target hiện tại và tùy cấu hình là các PR đứng trước trong queue.
3. CI chạy trên merge result commit.
4. Nếu required checks pass, Bitbucket cập nhật target và đánh dấu PR merged.
5. Nếu conflict hoặc check fail, PR bị loại khỏi queue và không merge.

### 18.2. Vì sao kết quả có thể lỗi thời?

- Target branch thay đổi.
- Một PR trước trong queue được merge hoặc bị loại.
- Source branch của PR thay đổi.
- Merge result commit được tạo lại với SHA khác.

Build thành công trên source commit chưa chắc đáp ứng required build của merge queue nếu queue yêu cầu kiểm tra merge result commit. Khi merge result thay đổi, chạy lại queue build.

### 18.3. Data Center và Cloud

Bitbucket Data Center 10.4/10.5 và Bitbucket Cloud có tài liệu về merge queues. Khả năng cấu hình, quyền và execution types khác nhau theo platform/version. Kiểm tra queue status, merge result SHA và required build trước khi chẩn đoán.

## 19. Transactional failure và PR state cập nhật bất đồng bộ

Data Center có thể báo transactional failure khi merge strategy thực hiện quy trình nhiều bước (ví dụ rebase rồi merge) nhưng branch thay đổi trong lúc thao tác, khiến bước tiếp theo không còn áp dụng được.

Cách xử lý:

1. Không lặp lại merge ngay lập tức.
2. Chờ một khoảng ngắn để xử lý bất đồng bộ hoàn tất.
3. Refresh PR để tải source/target state mới nhất.
4. Fetch remote branches và so sánh SHA.
5. Kiểm conflict và merge checks.
6. Thử lại khi trạng thái đã ổn định.

Nếu lỗi tái diễn, xem application logs, audit trail và lịch sử push/merge để tìm thay đổi đồng thời. Đừng tự tay sửa database hoặc thay đổi refs trên server.

## 20. Lỗi auto-merge bị hủy

Trong Data Center 8.15 trở lên, auto-merge có thể chờ merge checks hoàn tất rồi tự merge. Bitbucket có thể hủy auto-merge khi:

- PR có merge conflicts.
- Source branch có code changes mới.
- Target branch bị đổi.
- Merge checks timeout.
- PR không merge được trong thời gian giới hạn.
- Merge strategy được chọn không còn áp dụng được.
- Người yêu cầu auto-merge không còn active hoặc không có quyền merge.

Khi auto-merge bị hủy, kiểm lý do trên PR activity/email notification. Cập nhật source/target, chạy lại checks và đặt auto-merge lại nếu policy cho phép. Không coi trạng thái auto-merge requested là bằng chứng PR chắc chắn sẽ merge.

## 21. Quy trình xử lý end-to-end

~~~mermaid
flowchart TD
    A["PR cannot merge"] --> B{"Conflict?"}
    B -->|Yes| C["Fetch target and inspect Git status"]
    C --> D["Merge or rebase target into source"]
    D --> E["Resolve files and test"]
    E --> F["Push resolved source commit"]
    B -->|No| G["Inspect merge checklist"]
    F --> G
    G --> H{"Latest commit has required checks?"}
    H -->|No| I["Trigger CI / refresh Code Insights"]
    H -->|Yes| J["Check approvals, tasks and branch rules"]
    I --> J
    J --> K{"All checks pass?"}
    K -->|No| L["Fix failing check or reviewer feedback"]
    L --> I
    K -->|Yes| M["Refresh PR and merge / queue"]
~~~

Trình tự khuyến nghị:

1. Xác nhận source branch, target branch và latest SHA.
2. Xử lý conflict nếu có.
3. Push commit mới lên source.
4. Chờ CI chạy trên latest SHA.
5. Cập nhật Code Insights.
6. Kiểm approvals, requested changes và tasks.
7. Kiểm required builds/merge checks.
8. Nếu dùng merge queue, xác nhận merge result build pass.
9. Refresh PR và merge theo policy.
10. Kiểm target branch sau merge và theo dõi deployment.

## 22. Ma trận chẩn đoán nhanh

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần xem | Hành động |
| --- | --- | --- | --- |
| PR báo merge conflict | Source/target cùng thay đổi | PR conflict banner, git status | Resolve locally, push source |
| Conflict vừa hết lại xuất hiện | Target có commit mới | Target HEAD và merge base | Fetch target, resolve lại |
| Git báo unmerged paths | Merge/rebase chưa hoàn tất | git status, git diff --name-only --diff-filter=U | Resolve mọi file rồi continue |
| Merge bị transactional failure | Branch đổi trong lúc merge | PR activity, source/target SHA | Chờ, refresh, fetch và retry |
| Build xanh nhưng merge check fail | Build thuộc SHA cũ | Latest source SHA và build SHA | Trigger build trên latest SHA |
| Không có build trên latest commit | CI trigger/branch filter lỗi | CI logs và webhook delivery | Sửa trigger và chạy build |
| Cloud merge check vẫn thấy FAILED | Nhiều status key trên cùng SHA | Danh sách statuses và key | Dùng stable key cho cùng logical job |
| Required build thiếu | Job cụ thể chưa báo status | Required build config và CI job | Chạy job và publish đúng key |
| Code Insights possibly obsolete | Source và target cùng đổi file | Report SHA và diff hiện tại | Chạy scanner và publish report mới |
| Approval bị mất | Cloud Premium reset approvals hoặc policy | Merge settings, PR activity | Reviewer xem diff mới và approve lại |
| Requested changes còn tồn tại | Reviewer chưa clear hoặc reset behavior khác | Reviewer status | Xử lý feedback và kiểm policy |
| PR behind target | Target có commit mới | Commits behind / branch graph | Sync target vào source |
| Auto-merge bị hủy | Conflict, changes, timeout hoặc permission | PR activity/email | Sửa nguyên nhân và đặt lại |
| Merge queue build fail | Merge result commit khác source SHA | Queue status, merge result SHA | Chạy lại required build trên merge result |
| Build status không hiện | CI chưa publish hoặc sai repo/commit | API response, CI publisher logs | Sửa integration/status publisher |

## 23. Runbook: giải quyết conflict và cập nhật PR

Ví dụ source feature/payment-timeout, target main.

~~~bash
# 1. Bắt đầu từ working tree sạch
git status --short

# 2. Lấy trạng thái mới nhất
git fetch origin --prune

# 3. Chuyển tới source branch
git switch feature/payment-timeout

# 4. Merge target vào source
git merge origin/main

# 5. Xem các file chưa resolve
git status
git diff --name-only --diff-filter=U

# 6. Sau khi sửa file, stage và hoàn tất
git add src/config/timeout.yml
git diff --cached
git diff --check
git merge --continue

# 7. Chạy test, sau đó push source
git push origin feature/payment-timeout
~~~

Sau push:

- Xác nhận PR hiển thị source SHA mới.
- Xác nhận conflict banner biến mất.
- Xác nhận CI đã trigger trên SHA mới.
- Xác nhận approvals/Code Insights được cập nhật.
- Kiểm merge checklist trước khi merge.

## 24. Runbook: xử lý build status Cloud không nhất quán

**Tình huống:** latest source commit có hai build statuses FAILED và một SUCCESSFUL do cùng một CI job retry nhiều lần nhưng mỗi lần gửi key khác nhau.

1. Mở PR, chọn Commits/Builds để xem status của latest source commit.
2. Lấy commit SHA và liệt kê mọi build statuses của SHA đó bằng API phù hợp.
3. Nhóm statuses theo logical job và key.
4. Xác minh job đã thực sự chạy trên SHA hiện tại.
5. Sửa publisher để dùng key ổn định cho cùng logical job.
6. Chạy lại job trên latest SHA.
7. Publish trạng thái mới với key tương ứng.
8. Kiểm merge check lại sau khi Bitbucket nhận status.

Ví dụ quy ước:

| Logical job | Key ổn định |
| --- | --- |
| Unit tests | unit-tests |
| Integration tests | integration-tests |
| Security scan | security-scan |
| License scan | license-scan |

Không dùng một key duy nhất cho mọi job. Mỗi check độc lập cần key riêng; lần retry của chính job đó mới dùng lại key cũ.

## 25. Runbook: Code Insights bị lỗi thời

1. Ghi source SHA, target SHA và report timestamp.
2. Kiểm tra file/dòng annotation trên diff mới.
3. Nếu source hoặc target đã thay đổi, trigger scanner lại.
4. Publish report và annotations cho trạng thái mới.
5. Kiểm merge check yêu cầu report key/status/severity.
6. Reviewer đọc lại các annotation trên diff hiện tại.

Nếu công cụ không thể tạo report mới, ghi rõ lỗi tích hợp và owner xử lý. Không xóa annotation hoặc vô hiệu hóa merge check chỉ để mở khóa PR.

## 26. Bài thực hành 1: giải quyết content conflict

**Bối cảnh:** hai developer cùng sửa timeout trong file config/application.yml. Target main đổi timeout từ 30 lên 45 giây; source feature thêm retry logic nhưng vẫn giữ 30 giây.

Thực hiện:

1. Tạo repository sandbox và hai branch.
2. Sửa cùng một dòng ở hai branch.
3. Merge target vào source để tạo conflict.
4. Dùng git status và git diff --cc xác định hai phía.
5. Chọn timeout đúng theo yêu cầu nghiệp vụ và giữ retry logic.
6. Stage, hoàn tất merge và chạy test.
7. Push source và xác minh PR hết conflict.

**Kết quả cần nộp:** conflict diff ban đầu, file cuối, commit SHA và test result.

## 27. Bài thực hành 2: làm mới build status

**Bối cảnh:** PR có build SUCCESSFUL trên commit A; developer resolve conflict và push commit B. Merge check yêu cầu build pass trên latest commit.

Thực hiện:

1. Ghi SHA của A và B.
2. Xác nhận status A vẫn xanh nhưng status B chưa có.
3. Chạy CI trên B.
4. Xác minh CI checkout B bằng git rev-parse HEAD.
5. Publish build status cho B.
6. Xác nhận merge check được cập nhật.

**Kết quả cần nộp:** SHA A/B, CI log đã lược bỏ secrets và trạng thái merge check.

## 28. Bài thực hành 3: sửa lỗi nhiều build statuses

**Bối cảnh:** Bitbucket Cloud merge check vẫn fail dù build mới nhất pass vì cùng commit có nhiều status keys từ các lần retry.

Thực hiện trong workspace/repository sandbox:

1. Tạo một commit test.
2. Publish FAILED status với key unit-tests-old.
3. Publish SUCCESSFUL status với key unit-tests-new.
4. Quan sát merge check khi cấu hình yêu cầu không có failed build.
5. Thực hiện lại với cùng một key unit-tests cho lần retry của cùng job.
6. So sánh kết quả và giải thích vì sao key ổn định cập nhật status cũ.

Không thử nghiệm bằng cách publish status giả cho commit production. Dùng sandbox và build thực sự.

## 29. Câu hỏi tự kiểm tra

1. **Merge conflict là gì?** Git không thể tự kết hợp một số thay đổi giữa hai branch.
2. **Conflict thường xuất hiện khi nào?** Source và target sửa cùng vùng hoặc cùng đường dẫn theo cách không thể tự kết hợp.
3. **PR conflict được giải quyết ở đâu?** Thường resolve trong local Git client rồi push source branch.
4. **Lệnh fetch remote mới nhất là gì?** git fetch origin --prune.
5. **Lệnh merge target vào source là gì?** git merge origin/main khi đang checkout source branch.
6. **Lệnh rebase source lên target là gì?** git rebase origin/main.
7. **Lệnh liệt kê file chưa resolve là gì?** git diff --name-only --diff-filter=U.
8. **Khi merge conflict đã resolve, dùng lệnh nào để tiếp tục?** git merge --continue.
9. **Khi rebase conflict đã resolve, dùng lệnh nào?** git rebase --continue.
10. **Lệnh hủy merge đang dở là gì?** git merge --abort.
11. **Lệnh hủy rebase đang dở là gì?** git rebase --abort.
12. **Khi nào nên ưu tiên merge thay vì rebase?** Khi branch dùng chung hoặc không được phép rewrite history.
13. **Vì sao rebase có thể cần force push?** Vì các commit được replay có SHA mới.
14. **--force-with-lease bảo vệ điều gì?** Từ chối ghi đè nếu remote đã thay đổi ngoài kỳ vọng; vẫn cần phối hợp với đồng đội.
15. **Build status gắn với đối tượng nào?** Commit SHA cụ thể.
16. **Vì sao build cũ không đủ cho commit mới?** Nội dung code đã thay đổi và chưa được kiểm thử trên SHA mới.
17. **Data Center minimum successful builds check xem commit nào?** Latest commit trên source branch.
18. **Cloud merge check successful builds on last commit kiểm tra điều gì?** Số build thành công và trạng thái lỗi/in-progress trên latest source commit.
19. **Vì sao Cloud merge check vẫn fail khi build cuối pass?** Có thể còn status FAILED khác trên cùng commit.
20. **Status key ổn định có tác dụng gì?** Lần chạy lại cùng logical job ghi đè status cũ cùng key.
21. **Có nên dùng một key cho mọi CI job không?** Không; mỗi logical job độc lập cần key riêng.
22. **Code Insights annotation possibly obsolete có nghĩa gì?** Source và target có thể cùng thay đổi file khiến vị trí annotation không còn chắc chắn.
23. **Cloud Premium có thể làm gì với approvals khi source branch đổi?** Reset approvals theo cấu hình; có tùy chọn giữ nếu diff không thay đổi.
24. **Có thể giả định Data Center có cùng reset-approval setting không?** Không; kiểm tra version, plugin và cấu hình thực tế.
25. **Merge queue build chạy trên commit nào?** Merge result commit đại diện cho PR kết hợp với target/queue hiện tại.
26. **Điều gì làm merge queue result lỗi thời?** Target, source hoặc các PR đứng trước trong queue thay đổi.
27. **Transactional failure trong Data Center là gì?** Branch thay đổi trong lúc quy trình merge nhiều bước khiến bước sau không còn áp dụng được.
28. **Khi transactional failure xảy ra nên làm gì?** Chờ, refresh PR, fetch branch mới nhất và thử lại khi trạng thái ổn định.
29. **Vì sao PR có thể hết conflict nhưng vẫn chưa merge được?** Build, approval, task hoặc Code Insights check có thể chưa đạt.
30. **Khi nào được merge?** Khi conflict đã hết, checks áp dụng cho trạng thái code mới nhất đã pass và quyền/policy cho phép.

## 30. Checklist xử lý conflict và stale checks

**Git conflict**

- [ ] Đúng repository, source branch và destination branch.
- [ ] Working tree sạch hoặc thay đổi local đã được bảo toàn.
- [ ] Fetch target mới nhất trước khi merge/rebase.
- [ ] Đã chọn merge hoặc rebase theo workflow của nhóm.
- [ ] Tất cả unmerged files đã được resolve.
- [ ] Conflict markers không còn trong nội dung cuối.
- [ ] Đã review staged diff và chạy tests.
- [ ] Đã push source branch và xác nhận PR hết conflict.

**Build status và merge checks**

- [ ] Latest source SHA đã được ghi nhận.
- [ ] CI checkout đúng SHA.
- [ ] Tất cả required jobs đã chạy và pass.
- [ ] Không còn FAILED/INPROGRESS status không mong muốn trên latest SHA.
- [ ] Build status key ổn định theo logical job.
- [ ] Required builds/merge checks được kiểm theo đúng platform/version.
- [ ] Code Insights report và annotations phản ánh diff mới.
- [ ] Merge queue result commit đã được validate nếu dùng queue.

**Review và hoàn tất**

- [ ] Reviewers đã xem diff mới.
- [ ] Approvals/requested changes đáp ứng policy.
- [ ] PR tasks đã hoàn tất.
- [ ] Transactional failure/auto-merge cancellation đã được xử lý.
- [ ] PR được refresh và trạng thái checks mới nhất đã được xác nhận.
- [ ] Target branch sau merge được kiểm tra.

## 31. Tài liệu Atlassian và Git chính thức đã đối chiếu

1. [Resolve merge conflicts — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/resolve-merge-conflicts/) — cập nhật destination branch vào source, giải quyết markers, commit và push.
2. [Pull request merge strategies — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/pull-request-merge-strategies-1822591185.html) — conflict behavior, transactional failures và merge strategies.
3. [Merge a pull request — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/merge-a-pull-request-1822591138.html) — merge checks, auto-merge và các lý do auto-merge bị hủy.
4. [Checks for merging pull requests — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/checks-for-merging-pull-requests-776640039.html) — default merge checks, required builds và Code Insights checks.
5. [View builds information in Bitbucket — Bitbucket Data Center 10.0](https://confluence.atlassian.com/bitbucketserver100/view-builds-information-in-bitbucket-1680279434.html) — build status trên PR, commit và branch.
6. [Check build status in a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/) — build statuses theo commit và Cloud merge checklist.
7. [Suggest or require checks before a merge — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — latest-commit builds, reset approvals/requested changes và merge enforcement.
8. [Merge check fails when commit build statuses are created via Bitbucket Cloud API](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-pull-request-merge-check-functionality-doesnt-work-for-commit-build-status-updated-through-api/) — nhiều status keys trên một commit và cách dùng key ổn định; cập nhật 26/09/2025.
9. [Code Insights — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver/code-insights-966660485.html) — reports, annotations, diff và code coverage.
10. [Manage pull requests with merge queues — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/manage-pull-requests-with-merge-queues-1721012227.html) — merge result commit và required builds.
11. [Manage pull requests with merge queues — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/manage-pull-requests-with-merge-queues/) — queue order, build result và xử lý PR bị loại khỏi queue.
12. [Git merge documentation](https://git-scm.com/docs/git-merge) — merge, continue và abort.
13. [Git rebase documentation](https://git-scm.com/docs/git-rebase) — rebase, continue, abort và replay commits.
14. [Git push documentation](https://git-scm.com/docs/git-push) — push và force-with-lease.
15. [Code Insights — Bitbucket Server 5.0 (tài liệu phiên bản cũ)](https://confluence.atlassian.com/bitbucketserver050/code-insights-964970397.html) — mô tả cảnh báo possibly obsolete cho annotations khi cả hai branch cùng sửa file.

*Lưu ý phiên bản:* Hành vi merge checks, approvals, auto-merge, Code Insights và merge queues có thể khác theo Bitbucket Data Center version, Cloud plan, plugin CI và repository settings. Các ví dụ Git sử dụng remote origin, source feature/payment-timeout và target main; thay theo repository thực tế. Trước khi force-push hoặc thay đổi branch policy, xác nhận branch owner và workflow của nhóm. Không đánh dấu build xanh nếu CI chưa chạy và pass trên commit cần merge.
