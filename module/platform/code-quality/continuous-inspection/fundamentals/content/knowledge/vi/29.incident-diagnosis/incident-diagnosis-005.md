# Mã mới bị nhận diện sai do nhánh đích hoặc Git history

Trong continuous inspection, nhiều quality gate áp dụng điều kiện riêng cho **mã mới (new code)** để ngăn thay đổi mới làm tăng nợ kỹ thuật trong khi nhóm vẫn xử lý legacy code theo kế hoạch. Tuy nhiên, scanner có thể phân loại sai phạm vi mã mới nếu pipeline phân tích nhầm nhánh đích, không lấy đủ Git history, thiếu reference branch hoặc dùng một baseline không còn phù hợp.

Triệu chứng thường gặp là một PR nhỏ đột nhiên bị coi như toàn bộ file hoặc cả module đều là mã mới; issue cũ xuất hiện trong báo cáo new code; coverage trên mã mới giảm bất thường; hoặc cùng một commit cho kết quả khác nhau giữa local và CI. Những trường hợp này có thể làm quality gate fail dù source change không tạo ra lượng nợ tương ứng.

Trong module **Continuous Inspection Fundamentals**, new-code scope ảnh hưởng trực tiếp đến issue, coverage, duplication và quality gate. Khi số liệu bất thường, cần xác minh source revision, target branch, merge base, reference branch, Git history và cấu hình new-code definition trước khi sửa code hoặc nới gate. Mục tiêu là để scanner so sánh đúng phần thay đổi với đúng mốc tham chiếu.

## 1. New code được xác định như thế nào?

New code là phần source được công cụ xem là mới theo một định nghĩa hoặc baseline đã cấu hình. Cách xác định cụ thể phụ thuộc nền tảng phân tích và chế độ branch/PR. Một số hệ thống so sánh nhánh hiện tại với reference/target branch; một số dùng mốc phiên bản trước, ngày bắt đầu hoặc một khoảng thời gian; một số kết hợp Git SCM metadata và blame để xác định nguồn gốc dòng mã.

Vì vậy, không nên mặc định rằng “new code” luôn có nghĩa là các dòng xuất hiện trong `git diff` của commit cuối cùng. Hãy xác định chính xác công cụ đang dùng chế độ nào, baseline nào và cần những Git refs/history nào.

### 1.1. Các kiểu định nghĩa thường gặp

| Kiểu định nghĩa | Cách hiểu | Rủi ro khi cấu hình sai |
|---|---|---|
| Reference branch | So sánh nhánh đang phân tích với một nhánh tham chiếu | Sai target/reference làm phạm vi thay đổi quá lớn hoặc quá nhỏ |
| Previous version | So sánh với phiên bản phân tích/phát hành trước | Version metadata không đúng làm xác định sai mốc |
| Since date | Xem mã được thêm sau một ngày/mốc thời gian | Đồng hồ, timezone hoặc mốc ngày sai làm lệch phạm vi |
| Pull request diff | Phân tích thay đổi trong PR so với target/base theo cách tích hợp của công cụ | PR metadata hoặc target SHA không đúng làm sai diff |
| SCM/blame-based attribution | Dùng Git history để biết dòng mã được thêm/sửa trong lịch sử nào | Shallow clone hoặc thiếu commit làm blame không đầy đủ |

Một sản phẩm có thể kết hợp nhiều cơ chế hoặc có hành vi khác nhau giữa branch analysis và PR analysis. Cần xem tài liệu và log của phiên bản scanner/server đang triển khai.

### 1.2. Vì sao nhánh đích quan trọng?

Khi phân tích PR, hệ thống thường cần biết nhánh nguồn và nhánh đích để xác định phần thay đổi. Nếu PR từ `feature/payment` nhắm vào `main` nhưng pipeline gửi nhầm `release/1.x` làm target, merge base và diff có thể khác đáng kể.

Ví dụ:

```text
PR source: feature/payment
Expected target: main
Actual target sent to scanner: release/1.x
```

Nếu `main` và `release/1.x` đã lệch nhau nhiều, công cụ có thể xem nhiều dòng hiện hữu là khác biệt so với target được gửi. Kết quả new-code measures không còn phản ánh thay đổi mà reviewer đang xem.

### 1.3. Vì sao Git history quan trọng?

Scanner hoặc integration có thể cần commit ancestry, merge base, refs và blame metadata. Nếu clone chỉ chứa vài commit gần nhất hoặc không fetch target branch, công cụ có thể không xác định được mốc so sánh. Một số công cụ báo lỗi rõ; một số có thể fallback hoặc tạo kết quả không như mong đợi.

Thiếu history không đồng nghĩa source sai. Nó có nghĩa scanner không có đủ thông tin SCM để xác định chính xác quan hệ giữa các revision.

## 2. Nhận diện triệu chứng new code bị phân loại sai

Những dấu hiệu sau thường cho thấy cần điều tra baseline/Git thay vì bắt đầu sửa từng finding:

- PR chỉ sửa vài dòng nhưng gần như toàn bộ file bị đánh dấu new code.
- Nhiều issue lâu năm đột nhiên chuyển thành issue mới.
- New-code coverage giảm mạnh dù PR không thay đổi test scope hoặc logic đáng kể.
- Duplication trên mã mới tăng đột biến sau khi đổi target branch.
- Local analysis và CI analysis cho phạm vi new code khác nhau.
- Cùng một commit cho kết quả khác nhau giữa hai lần chạy.
- Scanner log cảnh báo thiếu SCM blame, shallow clone hoặc không tìm thấy reference branch.
- PR decoration hiển thị target branch không đúng với PR thực tế.
- Sau rebase, squash merge hoặc force-push, số liệu new code thay đổi bất thường.

### 2.1. Phân biệt lỗi baseline với thay đổi source thật

Trước tiên, so sánh diff thực tế giữa source và target. Nếu diff lớn đúng như dự kiến, phạm vi new code có thể hợp lệ. Nếu diff nhỏ nhưng scanner đánh dấu toàn file, cần kiểm tra rename detection, line endings, generated source, target SHA và SCM metadata.

Không kết luận là lỗi scanner chỉ vì số liệu khác mong đợi. Cần có bằng chứng từ Git và log phân tích.

## 3. Xác minh PR source, target và commit SHA

Một PR cần được định danh bằng nhiều giá trị, không chỉ branch name:

- **Source branch:** nhánh chứa thay đổi của contributor.
- **Source/head SHA:** commit cụ thể được phân tích.
- **Target/base branch:** nhánh mà PR hướng tới.
- **Target/base SHA:** trạng thái cụ thể của nhánh đích tại thời điểm phân tích.
- **Merge base:** commit tổ tiên chung mà Git dùng làm điểm so sánh ba chiều.
- **Merge-result SHA:** revision tổng hợp source và target nếu nền tảng tạo merged result.
- **Pipeline/run ID:** lần chạy CI tạo kết quả.
- **Analysis task ID:** tác vụ server xử lý report scanner.

Tên branch là con trỏ di chuyển. `main` hôm nay có thể trỏ tới commit khác ngày mai. Khi điều tra, ghi SHA cụ thể thay vì chỉ ghi `main` hoặc `feature/payment`.

### 3.1. Xem thông tin branch và commit hiện tại

```bash
git status --short --branch
git branch -vv
git log --oneline --decorate -12
git rev-parse HEAD
```

Các lệnh này giúp xác định workspace đang ở branch nào, HEAD trỏ tới commit nào và lịch sử gần nhất có những commit gì.

### 3.2. Xác nhận target branch đã fetch

```bash
git branch -r
git show-ref --verify refs/remotes/origin/main
git show-ref --verify refs/remotes/origin/release/1.x
```

Thay tên branch ví dụ bằng target thực tế. Nếu ref không tồn tại, pipeline có thể chưa fetch target branch hoặc remote tracking ref chưa được cập nhật.

### 3.3. Kiểm tra metadata của CI event

So sánh các giá trị từ CI event với Git checkout:

| Metadata | Cần xác minh |
|---|---|
| Repository | Đúng repository nguồn và project scanner |
| PR/MR ID | Đúng yêu cầu review |
| Source branch | Đúng nhánh đóng góp |
| Source/head SHA | Khớp `git rev-parse HEAD` hoặc revision scanner phân tích |
| Target branch | Khớp target trong PR hiện tại |
| Target SHA | Là revision target được pipeline dùng |
| Merge base | Git tính được và phù hợp với quan hệ source/target |
| Analysis task | Thuộc đúng run và revision |

Nếu event metadata và checkout không khớp, sửa trigger/checkout/scanner parameters trước khi diễn giải metric.

## 4. Kiểm tra merge base và diff thực tế

Git merge base là tổ tiên chung tốt nhất của hai commit theo đồ thị ancestry. Nhiều quy trình PR dùng quan hệ này để xác định thay đổi giữa source và target.

### 4.1. Tính merge base

```bash
git merge-base origin/main HEAD
```

Nếu lệnh không trả về commit, có thể thiếu history, target ref chưa fetch hoặc hai nhánh không có common ancestor trong dữ liệu hiện tại.

### 4.2. Xem diff ba chấm

```bash
git diff --stat origin/main...HEAD
git diff --name-status origin/main...HEAD
git diff origin/main...HEAD
```

Trong Git, `A...B` ở `git diff` thường so sánh merge base của A/B với B. Đây thường là cách hữu ích để xem thay đổi của nhánh feature kể từ điểm phân nhánh. Tuy nhiên, nền tảng PR và scanner có thể dùng API/diff calculation riêng; hãy đối chiếu với PR diff hiển thị trên SCM.

### 4.3. So sánh với diff hai chấm

```bash
git diff --stat origin/main..HEAD
```

Hai chấm so sánh trực tiếp hai tree tại hai endpoint, không đồng nghĩa với diff PR kể từ merge base. Nếu target branch đã nhận nhiều commit mới, kết quả có thể bao gồm thay đổi phía target mà source chưa tích hợp. Không dùng nhầm phép so sánh này làm kết luận về PR scope.

### 4.4. Đọc đồ thị commit

```bash
git log --graph --oneline --decorate --all -30
```

Đồ thị giúp nhìn thấy source đã merge target chưa, có merge commit nào, có nhánh lịch sử tách biệt hoặc commit bị viết lại không.

## 5. Kiểm tra shallow clone và Git history thiếu

CI thường tối ưu thời gian checkout bằng cách clone nông (shallow clone). Nếu fetch depth quá nhỏ, runner có thể chỉ có vài commit gần HEAD và thiếu merge base hoặc blame history cần thiết.

### 5.1. Kiểm tra repository có shallow không

```bash
git rev-parse --is-shallow-repository
git rev-parse --git-dir
git log --oneline --all --max-count=30
```

Nếu lệnh đầu trả về `true`, repository hiện là shallow clone. Điều này không phải lúc nào cũng sai, nhưng có thể không đủ cho phân tích cần merge base hoặc blame.

### 5.2. Fetch thêm history

Với GitHub Actions, ví dụ checkout đủ history:

```yaml
- uses: actions/checkout@v4
  with:
    fetch-depth: 0
```

Với GitLab CI, có thể cấu hình clone depth phù hợp hoặc fetch thêm history trong job:

```yaml
variables:
  GIT_DEPTH: "0"
```

Hoặc fetch target branch rõ ràng:

```bash
git fetch --no-tags origin main
```

Tên biến và behavior phụ thuộc phiên bản/cấu hình runner. Sau khi fetch, xác minh lại ref, merge base và diff. Không giả định thay đổi cấu hình depth đã khiến mọi ref cần thiết tự xuất hiện.

### 5.3. Khi nào cần full history?

Nếu analyzer cần SCM blame hoặc merge base nằm xa hơn fetch depth hiện tại, cần lấy đủ commit ancestry. Một số pipeline chỉ cần fetch target và đủ lịch sử để tìm common ancestor; một số tích hợp yêu cầu full history. Dùng mức fetch theo tài liệu công cụ và kiểm chứng trên repository thực tế.

### 5.4. Partial clone và missing objects

Partial clone có thể trì hoãn tải một số Git objects. Nếu pipeline không thể lấy object cần thiết do network, promisor remote hoặc cấu hình fetch, các lệnh history có thể thất bại. Kiểm tra log Git fetch và đảm bảo runner có thể truy cập remote cần thiết.

## 6. Kiểm tra SCM blame và line attribution

Một số analyzer dùng Git blame để gắn dòng mã với commit/author/date, hỗ trợ xác định mã mới theo mốc hoặc xác định nguồn gốc issue. Nếu blame không có hoặc không chính xác, new-code attribution có thể bị ảnh hưởng.

### 6.1. Xem blame tại file nghi vấn

```bash
git blame -w -- path/to/PaymentService.java
```

`-w` bỏ qua khác biệt whitespace khi xác định blame. Có thể dùng `-L` để giới hạn một đoạn dòng:

```bash
git blame -w -L 80,140 -- path/to/PaymentService.java
```

So sánh commit/date được gán với lịch sử thực tế. Nếu nhiều dòng cũ đều bị gán cho commit mới bất thường, kiểm tra file có bị format toàn bộ, replace, rename hoặc rewrite history không.

### 6.2. Blame có thể thay đổi sau formatting hoặc file rewrite

Một commit chỉ thay đổi line endings, format hoặc indentation trên toàn file có thể khiến blame khó theo dõi dòng gốc, tùy cách analyzer và Git nhận diện. Dùng `.git-blame-ignore-revs` nếu nền tảng và công cụ hỗ trợ, để đánh dấu commit formatting lớn cần bỏ qua khi blame. Cần bảo đảm analyzer thực sự đọc file ignore này; không giả định mọi scanner tự áp dụng.

### 6.3. Rename và copy detection

Khi file đổi tên hoặc di chuyển, Git có thể nhận diện rename dựa trên similarity thay vì lưu một đối tượng rename riêng. Nếu nội dung thay đổi lớn cùng lúc, rename detection có thể không liên kết được lịch sử như mong muốn. Kiểm tra:

```bash
git diff --summary origin/main...HEAD
git diff --find-renames --name-status origin/main...HEAD
```

Nếu cần, tách rename/move khỏi refactor nội dung để lịch sử dễ theo dõi và review.

## 7. Các thao tác Git có thể làm thay đổi new-code scope

Git history là đồ thị commit; thao tác viết lại lịch sử có thể đổi SHA, ancestry và merge base ngay cả khi nội dung cuối gần giống nhau.

### 7.1. Rebase

Rebase phát lại commit của feature trên một base mới, tạo commit SHA mới. Nếu rebase đúng target và scanner nhận đúng target ref, diff PR có thể vẫn tương đương về nội dung. Nhưng merge base và attribution có thể thay đổi.

Sau rebase:

- Xác minh HEAD mới.
- Fetch target mới nhất.
- Tính lại merge base.
- Xem diff PR và SCM blame.
- Chạy scanner lại trên revision mới.

Không coi kết quả gate của SHA trước rebase là kết quả của SHA mới.

### 7.2. Squash merge

Squash merge tạo một commit mới chứa tổng thay đổi của PR thay vì giữ nguyên từng commit nguồn trong nhánh đích. Nếu pipeline sau merge dùng reference branch hoặc version-based baseline, cần hiểu mốc phân tích đã chuyển thế nào. Không dùng commit SHA của PR trước merge để đại diện cho commit squash trong target.

### 7.3. Merge commit

Merge commit có hai parent và thể hiện việc tích hợp target vào source hoặc source vào target. Nếu pipeline phân tích merge result, cần lưu cả source SHA, target SHA và merge-result SHA. Nếu chỉ gửi một SHA không đúng loại, scanner có thể phân tích trạng thái khác với PR head mong đợi.

### 7.4. Cherry-pick

Cherry-pick tạo commit mới trên nhánh khác, thường có SHA khác dù patch tương tự. Nếu dự án dùng release branch hoặc backport, new-code scope có thể khác so với PR gốc. Cần xác định baseline của nhánh nhận cherry-pick và chính sách phân tích tương ứng.

### 7.5. Force-push

Force-push có thể loại bỏ commit trước và thay bằng lịch sử mới. Pipeline cũ có thể vẫn chạy và hoàn tất muộn. Mọi kết quả cần gắn đúng SHA; không publish trạng thái của commit cũ như kết quả của head mới.

### 7.6. Commit formatting lớn

Một commit format toàn bộ file có thể làm nhiều dòng bị xem là thay đổi hoặc thay đổi blame attribution. Nếu mục tiêu chỉ là format, cân nhắc tách commit formatting riêng, ghi nhận nó trong ignore-revs nếu chính sách cho phép và xác minh analyzer có hỗ trợ.

## 8. Kiểm tra cấu hình new-code definition

Sau khi xác minh Git data, xem cấu hình baseline/reference trên hệ thống phân tích.

Các câu hỏi cần trả lời:

- Project đang dùng new-code definition nào?
- PR analysis có nhận đúng target/reference branch không?
- Branch analysis có dùng reference branch đã cấu hình không?
- Reference branch có tồn tại và đã được cập nhật không?
- Baseline là version, date hay branch comparison?
- Có project-level override hoặc global default không?
- Profile/exclusion có thay đổi cùng thời điểm không?
- Cấu hình có hiệu lực cho analysis task hiện tại hay task cũ?

### 8.1. Reference branch không tồn tại hoặc sai tên

Nếu cấu hình trỏ tới `develop` nhưng repository đã chuyển sang `main`, hệ thống có thể không tìm được reference hoặc dùng fallback tùy sản phẩm. Cần sửa cấu hình qua quy trình owner, xác minh branch thực sự và chạy analysis mới.

### 8.2. Target branch thay đổi trong khi PR đang mở

Giả sử PR được mở từ `feature/payment` tới `main`. Trong lúc review, `main` nhận nhiều commit mới. Merge base giữa source và target có thể vẫn là điểm cũ, nhưng target SHA và merge result đã đổi. Một số hệ thống cập nhật PR analysis theo target hiện tại; số khác yêu cầu pipeline mới hoặc cập nhật branch metadata.

Hãy xác minh target SHA mà CI event và scanner sử dụng, không chỉ target branch name.

### 8.3. Đổi baseline không phải cách chữa finding cũ

Đổi reference branch hoặc mốc new-code có thể làm issue cũ rời khỏi tập mã mới. Điều này có thể hợp lệ khi chiến lược phát triển thay đổi, nhưng phải có lý do, owner và ghi nhận tác động. Không dịch baseline để làm gate pass hoặc che legacy issue.

## 9. Quy trình chẩn đoán theo thứ tự

Khi new-code scope có vẻ sai, thực hiện lần lượt:

1. Ghi project, PR/MR ID, source/head SHA, target branch/SHA và analysis task ID.
2. Xác minh runner checkout đúng source revision.
3. Xác nhận target/reference ref tồn tại trong local clone.
4. Kiểm tra repository có shallow không.
5. Fetch target và history cần thiết.
6. Tính merge base và xem diff ba chấm.
7. So sánh diff với SCM PR UI.
8. Kiểm tra blame ở file bị nhận diện sai.
9. Kiểm tra rename, formatting, line ending và generated source.
10. Xác minh new-code definition và project/PR parameters.
11. Kiểm tra log scanner về SCM warnings và branch metadata.
12. Chạy lại analysis trên đúng SHA và task mới.
13. So sánh new-code scope, findings và measures trước/sau.

Không thay threshold hoặc suppress issue trong lúc chưa xác định được nguyên nhân phân loại sai. Nếu source scope sai, sửa source/target/history/config trước rồi mới đánh giá gate.

## 10. Ví dụ: PR bị xem toàn bộ file là mã mới do thiếu history

Một PR chỉ thêm 12 dòng vào `PaymentService.java`, nhưng scanner hiển thị gần như toàn bộ file là new code và coverage trên mã mới giảm mạnh.

Điều tra:

1. CI log cho thấy checkout dùng fetch depth nhỏ.
2. `git rev-parse --is-shallow-repository` trả về `true`.
3. `git merge-base origin/main HEAD` không tìm được merge base do thiếu commit ancestry.
4. Target ref có tồn tại nhưng history chưa đủ.
5. Sau khi fetch đầy đủ history, merge base được xác định và diff ba chấm chỉ còn 12 dòng như PR UI.
6. Scanner chạy lại trên cùng source SHA với SCM data đầy đủ; new-code scope trở về đúng phạm vi.

Hướng sửa là điều chỉnh checkout/fetch depth và bảo đảm target history sẵn có trước scanner. Không cần sửa source hoặc hạ coverage gate vì nguyên nhân là dữ liệu SCM không đầy đủ.

## 11. Ví dụ: sai target branch làm thay đổi phạm vi mã mới

Một PR hướng tới `main`, nhưng workflow dùng biến mặc định của repository để gửi `develop` làm target. `main` và `develop` có lịch sử và nội dung khác nhau đáng kể.

Điều tra:

- PR metadata xác nhận target là `main`.
- Log workflow cho thấy scanner parameter đang nhận `develop`.
- `git diff origin/develop...HEAD` khác rõ với diff `origin/main...HEAD`.
- New-code report bao gồm nhiều file không nằm trong PR diff.

Hướng sửa:

1. Lấy target branch từ event PR đáng tin cậy.
2. Fetch đúng target ref.
3. Truyền đúng PR/branch parameters theo tài liệu scanner.
4. Xác minh source SHA, target SHA và merge base.
5. Chạy analysis mới và so sánh scope với PR diff.

Không hardcode một target branch dùng chung cho mọi PR nếu repository hỗ trợ nhiều target branch.

## 12. Ví dụ: blame bị nhiễu bởi commit formatting

Một PR chỉ thay đổi một điều kiện trong class cũ, nhưng analyzer đánh dấu hầu hết các dòng trong class là new code. Git history cho thấy commit trước đó đã format toàn file, đổi line endings và indentation.

Điều tra:

1. Xem `git blame -w` để kiểm tra attribution.
2. Xem log commit formatting và diff summary.
3. Xác định file có nội dung logic gần như không đổi nhưng blame bị gán lại.
4. Kiểm tra analyzer có hỗ trợ ignore-revs file hoặc cơ chế tương đương không.
5. Nếu được hỗ trợ, thêm commit formatting vào ignore list theo policy và chạy lại.
6. Nếu không hỗ trợ, tách/ghi nhận lịch sử formatting và dùng baseline/PR diff phù hợp theo hướng dẫn sản phẩm.

Không tự thêm `.git-blame-ignore-revs` rồi giả định scanner đã đọc nó. Cần xác nhận bằng log hoặc kết quả phân tích.

## 13. GitHub Actions và GitLab CI: các điểm cần kiểm tra

### 13.1. GitHub Actions

Với PR workflow, checkout cần có đủ history và target ref theo yêu cầu phân tích. Ví dụ:

```yaml
steps:
  - name: Checkout source revision
    uses: actions/checkout@v4
    with:
      ref: ${{ github.event.pull_request.head.sha }}
      fetch-depth: 0

  - name: Fetch PR target
    run: git fetch --no-tags origin "${{ github.event.pull_request.base.ref }}"

  - name: Verify source revision
    run: test "$(git rev-parse HEAD)" = "${{ github.event.pull_request.head.sha }}"

  - name: Inspect merge base
    run: git merge-base "origin/${{ github.event.pull_request.base.ref }}" HEAD
```

Đây là ví dụ minh họa; cách checkout PR head, merge ref và quyền fetch có thể khác theo workflow/event. Nếu nền tảng cung cấp merge-result SHA, cần xác định rõ muốn phân tích head hay merge result và ghi nhận cả source/target SHA.

### 13.2. GitLab CI

Với GitLab, kiểm tra các biến như `CI_COMMIT_SHA`, `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME`, `CI_MERGE_REQUEST_TARGET_BRANCH_NAME` và `CI_MERGE_REQUEST_DIFF_BASE_SHA` khi có trong loại pipeline/version tương ứng. Không giả định mọi biến tồn tại trong mọi pipeline source.

Ví dụ kiểm tra:

```yaml
variables:
  GIT_DEPTH: "0"

inspect-git-context:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - test "$(git rev-parse HEAD)" = "$CI_COMMIT_SHA"
    - git show-ref --verify "refs/remotes/origin/$CI_MERGE_REQUEST_TARGET_BRANCH_NAME"
    - git merge-base "origin/$CI_MERGE_REQUEST_TARGET_BRANCH_NAME" HEAD
```

Ví dụ cần điều chỉnh theo refspec/runner behavior của dự án. Nếu target ref không được fetch tự động, thêm bước fetch phù hợp rồi xác minh lại.

## 14. Các lỗi thường gặp và cách khắc phục

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
|---|---|---|
| Toàn bộ file thành new code | Shallow clone hoặc blame không đầy đủ | Kiểm tra shallow status, fetch history và xem blame |
| Diff scanner lớn hơn PR UI | Sai target branch/SHA hoặc dùng phép so sánh khác | Đối chiếu event metadata, merge base và PR diff |
| Không tìm thấy reference branch | Chưa fetch hoặc cấu hình sai tên | Fetch đúng ref và kiểm tra new-code definition |
| `git merge-base` không trả kết quả | Thiếu history hoặc không có common ancestor | Fetch sâu hơn, kiểm tra repository ancestry |
| Local và CI phân loại khác nhau | Khác refs, clone depth, scanner config hoặc tool version | So sánh build/analysis metadata và Git refs |
| Sau rebase, gate thay đổi mạnh | Merge base/SHA/blame thay đổi | Xác minh target mới và chạy lại trên SHA mới |
| Sau formatting, cả file bị coi là mới | Blame bị ảnh hưởng bởi rewrite/line ending | Kiểm tra blame và ignore-revs support |
| Issue cũ chuyển thành issue mới | Baseline/reference branch dịch chuyển | Kiểm tra new-code definition và target SHA |
| PR từ nhánh release có scope bất thường | Pipeline dùng nhầm default target `main` | Lấy target từ PR event, không hardcode |
| Gate cũ được hiển thị sau force-push | Pipeline/task cũ hoàn tất muộn | Gắn result với đúng SHA và task ID |
| Rename bị tính như xóa/thêm toàn bộ | Rename detection không nhận ra lịch sử | Kiểm tra diff summary, tách rename và content change |
| Shallow clone false nhưng thiếu target ref | Repository đủ depth nhưng chưa fetch target | Kiểm tra remote refs và fetch đúng target |

## 15. Những việc không nên làm khi new code bị nhận diện sai

- Không nới quality gate chỉ để bỏ trạng thái fail do baseline sai.
- Không exclude cả file/package khi chưa xác định nguyên nhân.
- Không đổi reference branch để làm issue cũ biến mất khỏi new-code scope.
- Không dùng kết quả scanner của commit trước cho commit sau rebase/force-push.
- Không chỉ tăng fetch depth mà không kiểm tra target ref và merge base.
- Không giả định scanner luôn dùng cùng cách tính diff với `git diff` hoặc PR UI.
- Không kết luận blame đúng chỉ vì `git blame` chạy thành công; cần kiểm tra attribution tại dòng nghi vấn.
- Không gộp commit formatting lớn với thay đổi logic nếu có thể tách để giữ history dễ hiểu.
- Không bỏ qua SCM warning trong scanner log nếu quality gate dựa trên new-code measures.

## 16. Checklist xác minh new-code scope

- [ ] Đã xác định chính xác source/head SHA được phân tích.
- [ ] Đã xác định đúng target branch và target SHA.
- [ ] Đã xác định pipeline phân tích PR head hay merge result.
- [ ] Target/reference branch tồn tại trong clone.
- [ ] Git history đủ để tính merge base và blame theo yêu cầu công cụ.
- [ ] Đã kiểm tra `git rev-parse --is-shallow-repository`.
- [ ] Đã tính merge base và so sánh diff ba chấm.
- [ ] Diff Git phù hợp với PR diff của SCM hoặc khác biệt đã được giải thích.
- [ ] Đã xem blame ở file/dòng bị nhận diện sai.
- [ ] Đã kiểm tra rename, formatting, line endings và generated source.
- [ ] New-code definition/reference branch đúng với policy.
- [ ] Scanner log không có cảnh báo SCM/history chưa được xử lý.
- [ ] Rule/profile/exclusions/baseline không thay đổi ngoài dự kiến.
- [ ] Kết quả được tạo từ analysis task mới của đúng commit.
- [ ] Gate và measures được kiểm tra lại sau khi sửa Git context.

## 17. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| New code | Phần source được xem là mới theo baseline/definition của công cụ |
| Target/base branch | Nhánh đích mà PR muốn tích hợp vào |
| Source/head SHA | Commit cụ thể trên nhánh nguồn được phân tích |
| Merge base | Tổ tiên chung được Git xác định giữa hai revision |
| Reference branch | Nhánh tham chiếu dùng làm baseline trong một số chế độ phân tích |
| Shallow clone | Repository clone chỉ có một phần lịch sử commit |
| Git history | Đồ thị commit và quan hệ ancestry trong repository |
| SCM blame | Metadata gán dòng mã với commit/author theo Git history |
| Rebase | Phát lại commit trên một base khác, tạo SHA mới |
| Squash merge | Gộp nhiều commit thành một commit khi tích hợp |
| Merge result | Revision kết hợp source và target để kiểm tra |
| Force-push | Cập nhật ref bằng lịch sử viết lại/thay thế |
| Rename detection | Cơ chế nhận diện file được di chuyển/đổi tên qua similarity |
| New-code definition | Cấu hình quy định mốc và phạm vi mã mới |

Khi mã mới bị nhận diện sai, hãy kiểm tra Git context trước khi thay đổi code hoặc quality gate. Xác minh source/head SHA, target branch/SHA, merge base, độ đầy đủ của history, SCM blame và new-code definition; sau đó đối chiếu diff với PR thực tế và log scanner. Shallow clone, target ref sai, rebase, squash, force-push, rename hoặc commit formatting đều có thể làm thay đổi phạm vi được xem là mới. Khi đã sửa đúng refs/history/config, chạy analysis mới trên đúng revision và xác nhận lại coverage, duplication, findings cùng quality gate. Cách tiếp cận dựa trên bằng chứng giúp tránh hạ tiêu chuẩn chất lượng chỉ để che một lỗi baseline hoặc Git history.
