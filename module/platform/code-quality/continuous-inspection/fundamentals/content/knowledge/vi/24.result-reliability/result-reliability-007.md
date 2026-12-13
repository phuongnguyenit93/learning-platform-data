# Git metadata thiếu và nhận diện mã mới không chính xác

Trong quy trình đánh giá chất lượng mã liên tục, scanner không chỉ đọc nội dung các file source. Để liên kết finding với lịch sử thay đổi, xác định dòng mới, gán tác giả và phân tích pull request (PR), công cụ thường cần metadata từ hệ thống quản lý mã nguồn (SCM), đặc biệt là Git. Nếu CI checkout thiếu lịch sử, không lấy nhánh đích, bỏ mất thư mục `.git` hoặc chạy scanner trên một bản sao source không còn metadata, kết quả phân tích có thể thiếu thông tin hoặc nhận diện sai phạm vi mã mới.

Hậu quả thường thấy là finding cũ bị coi như mới, finding mới không được tính vào New Code, blame không xác định được tác giả, PR decoration không khớp với diff hoặc coverage được liên kết sai file. Những sai lệch này ảnh hưởng trực tiếp tới Quality Gate và quyết định review. Vì vậy, cần bảo đảm scanner nhận đúng repository, revision, lịch sử cần thiết, branch/ref và baseline trước khi diễn giải các chỉ số.

## 1. Git metadata là gì và vì sao scanner cần nó?

Git metadata là thông tin mà Git lưu để mô tả lịch sử và cấu trúc repository, bao gồm commit, parent commit, branch, tag, ref, author, committer, timestamp, file path và quan hệ giữa các revision. Phần lớn metadata này được lưu trong thư mục `.git`.

Các thông tin quan trọng với phân tích chất lượng gồm:

- **HEAD/commit SHA:** xác định chính xác revision đang được phân tích.
- **Commit history:** cho biết file và dòng mã được thêm, sửa hoặc xóa qua các commit.
- **Branch và remote refs:** xác định nhánh nguồn, nhánh đích và các revision có thể so sánh.
- **Merge base:** xác định điểm chung để tạo diff giữa nhánh nguồn và nhánh đích.
- **Git blame:** liên kết từng dòng hiện tại với commit đã tạo hoặc sửa dòng đó.
- **Tags/releases:** cung cấp mốc phiên bản để xác định baseline trong một số quy trình.
- **Author/committer identity:** hỗ trợ truy vết lịch sử và hiển thị người thay đổi mã.

Scanner có thể sử dụng SCM metadata để nhận diện dòng mới, liên kết finding với revision, xác định tác giả của dòng và phân tích thay đổi trong PR. Cách dùng cụ thể tùy analyzer, phiên bản, loại phân tích branch/PR và cấu hình project.

### Source code và Git metadata là hai thứ khác nhau

Một thư mục có đầy đủ `.java`, `.ts` hoặc `.py` không có nghĩa là đó là một Git checkout đầy đủ. Nếu chỉ copy source vào một thư mục tạm, tải archive source từ web hoặc đưa source vào container mà không đưa `.git`, scanner có thể đọc được mã nhưng không thể truy xuất lịch sử.

Do đó, cần xác minh không chỉ rằng source files tồn tại, mà còn rằng scanner đang chạy trong workspace có metadata Git tương ứng với đúng revision.

## 2. Git metadata được dùng trong những hoạt động nào?

| Hoạt động | Thông tin Git liên quan | Nếu thiếu hoặc sai |
|---|---|---|
| Xác định revision | HEAD và commit SHA | Report có thể gắn sai commit hoặc khó truy vết |
| Nhận diện mã mới | Diff, merge base, branch refs, baseline | New Code scope có thể sai hoặc không xác định |
| Blame/author attribution | Commit history và author metadata | Không xác định được tác giả dòng hoặc mất thông tin blame |
| PR analysis | Source branch, target branch, PR metadata và diff | Phân tích PR không đúng ngữ cảnh hoặc không thể tạo kết quả PR |
| Inline finding | File path, line và diff side | Finding có thể không gắn đúng dòng trong PR |
| So sánh lịch sử | Branch, tag, commit và analysis baseline | Metric giữa các lần chạy không thể so sánh đáng tin cậy |
| Coverage mapping | Revision và source path tương ứng | Report coverage có thể không khớp file đang phân tích |

Git metadata không tự quyết định mọi thứ. Ví dụ, định nghĩa New Code còn phụ thuộc cấu hình baseline của nền tảng chất lượng. Nhưng nếu dữ liệu Git không đầy đủ, nền tảng khó xác định đúng những thay đổi cần áp dụng định nghĩa đó.

## 3. Shallow clone và ảnh hưởng tới lịch sử

Để tăng tốc CI, một số nền tảng chỉ tải một số commit gần nhất thay vì toàn bộ lịch sử. Cách checkout này thường được gọi là **shallow clone**.

Ví dụ, checkout với độ sâu một commit có thể chỉ tải revision hiện tại và một phần tối thiểu của repository. Điều này đủ cho một số build/test đơn giản, nhưng có thể thiếu parent history, merge base hoặc commit cần thiết cho blame.

### Dấu hiệu shallow clone

Có thể kiểm tra bằng lệnh:

```bash
git rev-parse --is-shallow-repository
```

Kết quả `true` cho biết repository hiện tại là shallow repository. Kết quả `false` cho biết repository không được đánh dấu shallow, nhưng vẫn cần xác minh branch/ref và lịch sử cần thiết có thực sự tồn tại.

### Vì sao depth nhỏ gây sai lệch?

- `git blame` có thể không truy được commit cũ hơn phần lịch sử đã tải.
- Merge base với target branch có thể không có sẵn.
- Scanner có thể không phân biệt được dòng cũ và dòng mới chính xác.
- Một số finding không được gán tác giả hoặc thiếu SCM metadata.
- PR analysis có thể không tạo được diff đúng nếu target ref không được fetch.
- Định nghĩa New Code theo reference branch hoặc mốc lịch sử có thể không hoạt động như mong đợi.

Không phải mọi loại phân tích đều cần toàn bộ lịch sử repository. Tuy nhiên, với PR analysis và các công cụ dựa vào blame/diff, full history hoặc ít nhất đủ commit/ref cần thiết thường là cấu hình an toàn hơn. Cần theo hướng dẫn của scanner đang sử dụng.

### Cấu hình checkout full history

Ví dụ GitHub Actions:

```yaml
steps:
  - name: Checkout
    uses: actions/checkout@v4
    with:
      fetch-depth: 0
```

`fetch-depth: 0` yêu cầu checkout toàn bộ lịch sử theo cấu hình action. Phiên bản action cần được pin theo chính sách repository và cập nhật có kiểm soát.

Ví dụ GitLab CI:

```yaml
variables:
  GIT_DEPTH: "0"
```

Thiết lập này yêu cầu runner không giới hạn độ sâu clone theo biến cấu hình trên. Cần kiểm tra các override ở project/group/runner và log checkout để xác nhận hành vi thực tế.

Nếu full clone quá tốn thời gian, có thể fetch đủ target branch và lịch sử cần cho merge base/blame theo hướng dẫn của scanner. Không nên chỉ tăng depth tùy ý rồi giả định đã đủ; hãy xác minh ref và commit cần thiết.

## 4. Thiếu branch hoặc remote ref

Một CI job có thể checkout source branch nhưng không tải target branch của PR. Khi đó, source files và commit hiện tại vẫn có, nhưng scanner không có đủ thông tin để so sánh hai phía.

Ví dụ, PR từ `feature/order-validation` vào `main`. Nếu runner chỉ fetch nhánh feature mà không có `origin/main`, lệnh xác định merge base có thể thất bại hoặc nền tảng không nhận ra đúng target branch.

### Kiểm tra các ref hiện có

```bash
git branch --show-current
git branch -a
git show-ref --heads --tags
git remote -v
```

Trong CI, HEAD có thể ở trạng thái detached HEAD; đây không tự động là lỗi. Điều quan trọng là commit SHA đúng và các ref/metadata cần thiết cho phân tích có sẵn. Không nên yêu cầu runner luôn checkout local branch nếu nền tảng CI chủ động checkout một commit cụ thể.

### Fetch target branch

Ví dụ với remote `origin` và target branch `main`:

```bash
git fetch --no-tags origin \
  +refs/heads/main:refs/remotes/origin/main
```

Sau đó có thể kiểm tra merge base:

```bash
git merge-base HEAD origin/main
```

Nếu lệnh không trả về commit hợp lệ, cần kiểm tra tên remote, branch, quyền fetch, shallow history và việc source branch có thực sự bắt nguồn từ target branch đó không.

Trong pipeline PR, target branch cần được lấy từ metadata PR hoặc cấu hình CI, không hardcode `main` nếu repository dùng nhiều nhánh đích như `develop`, `release/*` hoặc nhánh hỗ trợ phiên bản.

## 5. Merge base và cách xác định phần thay đổi

Merge base là commit chung gần nhất theo quan hệ tổ tiên giữa hai revision. Nó thường được dùng để xác định phần thay đổi của nhánh nguồn so với nhánh đích.

Ví dụ:

```text
A---B---C---D  origin/main
     \
      E---F    feature/order-validation (HEAD)
```

Trong sơ đồ này, `B` có thể là merge base giữa `origin/main` và `feature/order-validation`. Phần thay đổi của nhánh feature được đánh giá so với điểm chung phù hợp, theo cách tạo diff của nền tảng.

Nếu thiếu commit `B` hoặc target ref, Git không thể tính merge base chính xác. Nếu target branch đã tiến lên và pipeline sử dụng nhầm một revision khác, diff và phạm vi New Code cũng có thể khác.

### Lệnh chẩn đoán

```bash
git merge-base HEAD origin/main
git diff --stat origin/main...HEAD
git diff --name-status origin/main...HEAD
```

Ba chấm trong `git diff base...head` dùng merge base để so sánh thay đổi từ điểm chung tới HEAD. Cần hiểu cách SCM/CI platform xác định diff vì một số nền tảng tạo merge commit hoặc synthetic merge ref; không nên thay thế metadata PR chính thức bằng lệnh tự tạo diff nếu scanner yêu cầu cách khác.

## 6. Git blame và attribution

`git blame` cho biết commit gần nhất chịu trách nhiệm cho từng dòng trong file theo lịch sử hiện có. Analyzer có thể sử dụng dữ liệu này để liên kết issue với tác giả dòng hoặc xác định dòng đã thay đổi.

Ví dụ:

```bash
git blame -L 20,35 -- src/main/java/com/example/OrderService.java
```

Lệnh hiển thị thông tin commit và tác giả cho các dòng được chỉ định. Nếu file mới, lịch sử bị giới hạn, file được copy/rename hoặc repository không có `.git`, kết quả blame có thể không đầy đủ.

### Nguyên nhân thường gặp của blame thiếu

- Shallow clone không có commit cũ cần thiết.
- `.git` không được đưa vào workspace nơi scanner chạy.
- Scanner chạy ở thư mục khác với repository root.
- File đã được tạo mới hoặc di chuyển, lịch sử rename không đủ.
- Checkout chỉ lấy một phần source bằng sparse checkout.
- File được sinh trong build và không có lịch sử Git tương ứng.
- Author metadata thiếu hoặc không nhất quán.

Thiếu blame không có nghĩa source code bị lỗi. Đây là thiếu dữ liệu SCM, nhưng nó có thể khiến việc gán tác giả, phân loại issue và nhận diện thay đổi kém chính xác. Cần xử lý nguyên nhân metadata trước khi kết luận về chất lượng mã.

## 7. Nhận diện mã mới và baseline

**New Code** là phạm vi mã được xem là mới theo định nghĩa của project hoặc quy trình phân tích. New Code có thể được xác định dựa trên PR diff, reference branch, previous version, mốc phân tích hoặc khoảng thời gian tùy nền tảng và cấu hình.

Các khái niệm cần phân biệt:

- **Source revision:** commit cụ thể đang được phân tích.
- **Target/reference branch:** nhánh dùng để so sánh với nhánh đang phát triển.
- **Merge base:** điểm chung để xác định diff giữa hai nhánh.
- **New Code definition:** quy tắc xác định phạm vi mã mới.
- **Baseline analysis:** kết quả phân tích hoặc mốc được dùng làm điểm tham chiếu.

Một số nền tảng có thể hỗ trợ New Code theo previous version, reference branch, ngày bắt đầu hoặc một analysis cụ thể. Tên tùy chọn và hành vi thay đổi theo sản phẩm/phiên bản. Cần xác nhận cấu hình đang có hiệu lực thay vì giả định mọi project dùng cùng một baseline.

### Vì sao New Code có thể bị nhận diện sai?

1. Target branch chưa được fetch hoặc sai tên.
2. Merge base không tồn tại do shallow clone.
3. CI phân tích commit khác với commit của PR.
4. Scanner không nhận được metadata PR hoặc branch.
5. New Code definition trỏ tới baseline không còn phù hợp.
6. Project được rename/restructure khiến mapping repository hoặc source path sai.
7. Source files được copy sang workspace khác mà thiếu `.git`.
8. Phân tích trên merge commit hoặc synthetic ref không đúng cách tích hợp mong đợi.

### Ví dụ sai lệch

Giả sử `main` đã có một finding từ tháng trước. PR mới chỉ sửa một file khác. Nếu scanner không lấy đủ history hoặc baseline bị đặt sai, finding cũ có thể bị phân loại thành New Code. Quality Gate có thể fail dù PR không tạo finding đó.

Ngược lại, nếu thay đổi mới không được so sánh với target branch chính xác, một finding mới có thể bị coi là issue cũ và không được áp dụng vào điều kiện gate trên mã mới.

## 8. Metadata PR phải khớp với revision đang phân tích

Với PR analysis, scanner hoặc CI integration thường cần:

- PR/MR key hoặc ID.
- Source branch.
- Target/base branch.
- Commit SHA của source revision.
- Repository/project identity.
- Merge base hoặc dữ liệu SCM tương đương.

Một số CI integration tự phát hiện metadata từ environment variables. Nếu chạy scanner trong một job/container riêng, metadata có thể không được truyền sang. Nếu phải khai báo thủ công, hãy lấy giá trị từ CI context và theo tài liệu đúng scanner/server version.

Ví dụ cấu hình khái niệm:

```text
PULL_REQUEST_ID=128
SOURCE_BRANCH=feature/order-validation
TARGET_BRANCH=main
SOURCE_COMMIT_SHA=4a9c21e...
```

Đây là các tên biến minh họa, không phải tên biến chuẩn của một CI platform. Không tự đặt PR ID hoặc branch name theo suy đoán; sử dụng metadata do hệ thống SCM/CI cung cấp.

### Tránh phân tích nhầm commit

Một pipeline có thể chạy nhiều job hoặc retry. Hãy bảo đảm build, test, coverage và scanner đều thuộc cùng commit SHA. Nếu scanner chạy trên `HEAD` sau khi một script đã checkout hoặc cập nhật branch khác, report có thể không còn khớp với test report.

Ghi SHA vào log và metadata của report giúp xác minh:

```bash
git rev-parse HEAD
git status --short
```

Nếu working tree có thay đổi ngoài commit, cần hiểu chúng đến từ code generation, patch step hay thao tác checkout. Báo cáo cần phản ánh chính xác source được phân tích.

## 9. Git metadata trong môi trường container và workspace tạm

Một nguyên nhân phổ biến là pipeline checkout repository trên runner, sau đó copy source vào container hoặc thư mục tạm để chạy scanner. Nếu chỉ copy `src/` và file build mà bỏ `.git`, scanner mất lịch sử.

Các tình huống thường gặp:

- Docker build context loại `.git` bằng `.dockerignore`.
- Scanner chạy trong container chỉ mount source directory.
- Artifact source được giải nén từ archive thay vì checkout Git.
- Build job và analysis job chạy ở runner khác nhưng chỉ chuyển artifact compiled classes.
- Workspace bị xóa hoặc tái tạo trước bước phân tích.
- Sparse checkout không chứa file hoặc lịch sử cần cho analysis.

### Cách xử lý

- Chạy scanner trong checkout còn `.git` khi scanner cần SCM metadata.
- Nếu chạy container, mount repository và metadata theo cách an toàn, hoặc checkout đúng revision trong container.
- Giữ nguyên repository root và source path mapping.
- Không giả định artifact source đã giải nén có thể thay thế Git checkout.
- Nếu build và scan ở các job khác nhau, chuyển metadata/report đúng cách hoặc checkout lại cùng commit SHA.
- Không đưa credential hoặc file nhạy cảm trong `.git` vào image phát hành; chỉ cung cấp metadata cần thiết cho job phân tích với quyền phù hợp.

## 10. Source path mapping và coverage report

Coverage report thường ghi đường dẫn source theo môi trường tạo report. Ví dụ test job chạy ở `/builds/group/project`, còn scanner chạy trong `/workspace/app`. Nếu đường dẫn trong report không khớp với source root mà scanner nhận diện, coverage có thể không được gắn vào file tương ứng.

Git metadata và source path mapping có quan hệ nhưng không đồng nhất:

- Git xác định revision, file path và lịch sử.
- Coverage report mô tả file/line đã được thực thi trong test.
- Scanner liên kết report với source file trong workspace.
- New Code definition xác định phạm vi thay đổi để áp dụng metric.

Nếu một trong các mapping sai, coverage trên mã mới có thể thiếu hoặc không chính xác.

### Kiểm tra đường dẫn

- Xem report XML để biết source path được ghi như thế nào.
- Xác nhận scanner chạy từ đúng repository root.
- Kiểm tra source directories và test directories.
- Xác minh file trong report tồn tại trong checkout hiện tại.
- Tránh tạo report từ một commit rồi import vào analysis của commit khác.
- Giữ cấu hình path mapping trong build/CI và review khi workspace thay đổi.

## 11. Các lệnh Git hữu ích để chẩn đoán

Chạy các lệnh dưới đây trong đúng workspace mà scanner sẽ sử dụng.

```bash
# Xác nhận đang ở trong Git repository
git rev-parse --is-inside-work-tree

# Xác nhận revision hiện tại
git rev-parse HEAD

# Kiểm tra shallow clone
git rev-parse --is-shallow-repository

# Xem branch và remote refs hiện có
git branch -a
git remote -v

# Kiểm tra target branch có được fetch không
git show-ref --verify refs/remotes/origin/main

# Kiểm tra merge base với target branch
git merge-base HEAD origin/main

# Xem diff và danh sách file thay đổi
git diff --stat origin/main...HEAD
git diff --name-status origin/main...HEAD

# Kiểm tra blame trên một vùng source
git blame -L 20,35 -- src/main/java/com/example/OrderService.java
```

Thay `origin/main` bằng remote/branch thực tế của PR. Một lệnh thất bại có thể do ref chưa fetch, tên branch khác hoặc repository không có lịch sử cần thiết; không nên tự động kết luận Git repository bị hỏng.

### Bảng chẩn đoán nhanh

| Triệu chứng | Khả năng nguyên nhân | Kiểm tra tiếp theo |
|---|---|---|
| `is-inside-work-tree` trả false | Scanner đang ở ngoài repository hoặc workspace không có `.git` | Kiểm tra working directory và mount/copy step |
| `is-shallow-repository` trả true | Checkout bị giới hạn depth | Kiểm tra checkout config và fetch history |
| Không tìm thấy `origin/main` | Target branch chưa fetch hoặc remote khác | Kiểm tra PR metadata, remote và refspec |
| `merge-base` không trả kết quả | Thiếu history hoặc hai nhánh không có tổ tiên chung như mong đợi | Fetch target và đủ lịch sử, xác minh đúng repository |
| `git blame` không truy được dòng | Lịch sử thiếu, file mới hoặc đường dẫn sai | Kiểm tra commit history, path và clone depth |
| Finding cũ xuất hiện như mới | Baseline hoặc diff sai | So sánh target SHA, merge base và New Code definition |
| Coverage không khớp file | Report path/source root/revision không đồng nhất | Kiểm tra XML và scanner log |
| PR analysis không có thông tin PR | Thiếu PR metadata hoặc scanner không nhận CI context | Kiểm tra integration và tham số PR theo phiên bản |

## 12. Ví dụ cấu hình CI để giữ Git metadata

### GitHub Actions

```yaml
steps:
  - name: Checkout repository
    uses: actions/checkout@v4
    with:
      fetch-depth: 0

  - name: Verify Git metadata
    run: |
      git rev-parse --is-inside-work-tree
      git rev-parse HEAD
      git rev-parse --is-shallow-repository
      git branch -a

  - name: Build and test
    run: ./mvnw -B clean verify

  - name: Run quality analysis
    run: ./mvnw -B sonar:sonar
```

Đây là ví dụ minh họa. Phiên bản action và Maven scanner plugin cần được pin theo chính sách dự án; goal và cấu hình phân tích phải tương thích với server. CI integration có thể tự nhận metadata PR khi chạy đúng event/context. Nếu scanner chạy trong job khác, cần bảo đảm metadata được truyền và checkout cùng commit.

### GitLab CI

```yaml
variables:
  GIT_DEPTH: "0"

quality-analysis:
  stage: analyze
  script:
    - git rev-parse --is-inside-work-tree
    - git rev-parse HEAD
    - git branch -a
    - ./mvnw -B clean verify sonar:sonar
```

Đây cũng là ví dụ tổng quát. Cần xác minh runner có fetch target branch và các ref cần thiết, đồng thời kiểm tra biến `GIT_DEPTH` có bị cấu hình cấp cao hơn ghi đè không. Với pipeline nhiều stage/job, mỗi job cần có workspace và metadata phù hợp.

### Không dùng lệnh fetch cố định cho mọi PR

Trong pipeline tổng quát, target branch có thể thay đổi. Nên lấy target branch từ event/PR metadata, xác thực giá trị đó và fetch ref tương ứng. Không ghép trực tiếp input không tin cậy vào shell command; dùng cơ chế quoting và API/checkout action phù hợp với nền tảng.

## 13. Detached HEAD không đồng nghĩa thiếu Git metadata

CI thường checkout một commit SHA trực tiếp và để HEAD ở trạng thái detached. Đây là hành vi bình thường: runner không cần tạo local branch để build một commit xác định.

Detached HEAD chỉ cho biết HEAD không trỏ tới một branch local. Nó không tự làm mất commit history hoặc `.git`. Nếu commit, refs, target branch và metadata PR vẫn có, scanner có thể phân tích bình thường.

Khi điều tra, hãy kiểm tra các dữ liệu cần thiết thay vì cố tạo branch local một cách máy móc:

- `git rev-parse HEAD` có đúng source commit không?
- Repository có `.git` và history cần thiết không?
- Target branch/ref có sẵn không?
- Merge base có xác định được không?
- PR metadata có được cung cấp cho scanner không?

## 14. Author identity và blame không nhất quán

Git commit có thể lưu author và committer khác nhau. Email trong commit cũng có thể không trùng với email tài khoản SCM. Điều này ảnh hưởng tới cách hiển thị tác giả hoặc liên kết người chịu trách nhiệm trong một số nền tảng.

Các nguyên nhân gồm:

- Máy lập trình viên dùng email cá nhân thay vì email tổ chức.
- Commit được tạo bởi bot hoặc automation.
- Repository đã được import từ hệ thống SCM khác.
- Lịch sử được rewrite hoặc squash merge.
- `.mailmap` hoặc cấu hình ánh xạ danh tính chưa được áp dụng trong công cụ liên quan.

Kiểm tra thông tin commit bằng:

```bash
git log -n 5 --format="%h %an <%ae> | %cn <%ce>"
```

Nên thống nhất quy tắc email/identity cho commit và tài khoản SCM. Không sửa lịch sử đã phát hành chỉ để thay đổi attribution nếu chưa đánh giá tác động; có thể cần xử lý mapping ở nền tảng hoặc quy trình import phù hợp.

## 15. Khi nào có thể tắt SCM integration?

Một số analyzer cho phép tắt hoặc bỏ qua SCM integration. Điều này có thể hữu ích với source archive, mã sinh tự động hoặc trường hợp không có repository metadata. Tuy nhiên, với phân tích branch/PR và nhận diện New Code, tắt SCM có thể làm giảm độ chính xác hoặc mất chức năng.

Chỉ xem xét khi:

- Source thực sự không có Git history và không thể checkout repository.
- Phạm vi phân tích là mã sinh tự động hoặc artifact không có lịch sử phù hợp.
- Nền tảng có cách cấu hình khác để cung cấp revision/baseline cần thiết.
- Nhóm đã hiểu tính năng nào bị ảnh hưởng và có chấp nhận giới hạn đó.

Không nên tắt SCM chỉ để làm biến mất cảnh báo blame hoặc để pipeline pass. Trước tiên hãy sửa checkout, fetch history, branch refs hoặc workspace path. Nếu phải bỏ qua SCM, cần ghi rõ phạm vi, tác động và owner.

## 16. Quy trình điều tra New Code sai lệch

Khi Quality Gate báo finding hoặc coverage trên New Code bất thường, hãy điều tra theo thứ tự:

1. **Xác định revision:** lấy commit SHA mà scanner thực sự phân tích.
2. **Xác minh workspace:** kiểm tra scanner chạy trong repository có `.git` hay chỉ trong source copy.
3. **Kiểm tra history:** xem repository có shallow không và commit cần thiết có sẵn không.
4. **Kiểm tra refs:** xác nhận source branch, target branch và remote refs.
5. **Kiểm tra merge base:** so sánh diff với target branch đúng của PR.
6. **Kiểm tra metadata PR:** xác minh PR ID, source/target branch và CI event.
7. **Kiểm tra New Code definition:** xác nhận baseline/reference branch/previous version theo cấu hình project.
8. **Kiểm tra blame:** thử `git blame` trên file có finding bất thường.
9. **Kiểm tra report path:** bảo đảm coverage và scanner dùng cùng source revision/path.
10. **Chạy lại analysis:** sau khi sửa checkout/metadata, phân tích lại cùng revision để so sánh kết quả.

Không nên xử lý finding hoặc thay đổi Quality Gate trước khi xác định nguyên nhân dữ liệu SCM sai. Nếu baseline sai, điều chỉnh rule/threshold có thể che vấn đề thay vì sửa nguồn dữ liệu.

## 17. Ví dụ: finding cũ bị coi là mới do thiếu target branch

Một PR từ `feature/payment-retry` vào `main` được CI checkout với depth một. Job có source code mới nhưng không fetch `origin/main`. Scanner không thể xác định merge base như mong đợi. Báo cáo sau đó cho thấy một số issue lịch sử trong file được sửa xuất hiện trong nhóm New Code.

Nhóm điều tra:

1. `git rev-parse --is-shallow-repository` trả `true`.
2. `git branch -a` không có `origin/main`.
3. `git merge-base HEAD origin/main` thất bại vì ref không tồn tại.
4. CI được cấu hình fetch full history và target branch từ PR metadata.
5. Scanner chạy lại trên cùng commit SHA.
6. Finding được phân loại lại theo diff thực tế; gate phản ánh đúng các thay đổi mới.

Ví dụ cho thấy một gate fail có thể xuất phát từ thiếu dữ liệu Git, không nhất thiết do PR vừa tạo ra tất cả finding được báo.

## 18. Checklist bảo đảm Git metadata và New Code đáng tin cậy

- [ ] Scanner chạy trong workspace có `.git` của đúng repository.
- [ ] `git rev-parse HEAD` khớp commit SHA của PR/pipeline.
- [ ] Đã kiểm tra shallow clone và fetch đủ history cần thiết.
- [ ] Source branch và target branch/ref được lấy từ metadata chính thức.
- [ ] Target branch đã được fetch vào remote ref mà scanner hoặc CI sử dụng.
- [ ] `git merge-base` xác định được điểm chung phù hợp.
- [ ] Git blame chạy được trên các file cần phân tích, hoặc trường hợp thiếu được giải thích.
- [ ] CI không copy source sang workspace khác rồi bỏ mất `.git` trước khi scanner chạy.
- [ ] Scanner nhận đúng PR ID, source branch, target branch và revision nếu cần khai báo.
- [ ] New Code definition/baseline của project được xác minh.
- [ ] Build, test, coverage report và scanner dùng cùng commit SHA.
- [ ] Source path trong coverage report khớp với source root của analysis.
- [ ] Detached HEAD được đánh giá đúng, không bị nhầm với mất metadata.
- [ ] Author identity và email commit nhất quán theo chính sách SCM.
- [ ] Sau khi sửa checkout/metadata, đã chạy lại analysis và so sánh kết quả.

## Kết luận

Nhận diện mã mới chính xác phụ thuộc vào sự kết hợp giữa source revision, lịch sử Git, branch refs, merge base, PR metadata và định nghĩa baseline của nền tảng chất lượng. Shallow clone, thiếu target branch, mất thư mục `.git`, chạy scanner trên source copy hoặc metadata PR không khớp đều có thể làm finding, blame và New Code bị sai lệch. Khi CI checkout đủ dữ liệu, xác minh HEAD/ref/merge base, giữ scanner trong đúng workspace và liên kết report với cùng commit SHA, nhóm có thể tin cậy hơn vào coverage, finding và Quality Gate trên mã mới. Nếu kết quả bất thường, hãy kiểm tra SCM metadata trước khi thay đổi rule hoặc ngưỡng chất lượng.
