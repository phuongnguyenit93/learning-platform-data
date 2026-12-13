# Git history không đủ và sai phạm vi so sánh thay đổi

Kết quả đánh giá chất lượng trên pull request (PR) chỉ đáng tin cậy khi công cụ nhìn thấy đủ thông tin Git và so sánh đúng phạm vi thay đổi. Nếu CI checkout repository với lịch sử quá nông, thiếu nhánh đích hoặc thiếu commit cơ sở, công cụ có thể không xác định được merge base, blame, mã mới hay những file thực sự thuộc PR. Ngược lại, nếu chọn sai hai mốc so sánh, báo cáo có thể tính cả thay đổi đã tồn tại ở nhánh đích hoặc bỏ sót thay đổi của PR.

Trong đánh giá chất lượng mã liên tục, phạm vi so sánh ảnh hưởng trực tiếp đến finding mới, coverage trên mã mới, duplication, complexity và quality gate. Một gate có thể thất bại vì báo cáo tính nhầm mã cũ; cũng có thể đạt giả tạo vì phần mã cần kiểm tra không được đưa vào diff. Vì vậy, nhóm cần hiểu commit graph, shallow clone, merge base và cách công cụ xác định “new code” trước khi diễn giải kết quả.

## 1. Vì sao Git history và phạm vi diff quan trọng?

Git lưu lịch sử dưới dạng đồ thị commit. Một commit xác định trạng thái cây mã và liên kết với commit cha. Nhánh là một tham chiếu di chuyển đến commit; khi PR được cập nhật, rebase hoặc merge, các tham chiếu và quan hệ tổ tiên có thể thay đổi.

Các công cụ CI và phân tích mã thường cần nhiều hơn snapshot source code hiện tại:

- Commit nguồn của PR để biết mã đang được đề xuất.
- Commit của nhánh đích để xác định điểm xuất phát của thay đổi.
- Merge base để xác định tổ tiên chung gần nhất của hai nhánh.
- Lịch sử commit để hỗ trợ blame, xác định tác giả hoặc phân tích thay đổi.
- Tag hoặc metadata phát hành nếu baseline chất lượng được gắn với phiên bản.

Nếu chỉ checkout một snapshot hoặc một số commit gần nhất, công cụ có thể thiếu dữ liệu để dựng quan hệ này. Nếu checkout đủ lịch sử nhưng dùng sai commit cơ sở, kết quả vẫn có thể sai. Do đó, hai điều kiện cần được kiểm tra riêng: **độ đầy đủ của dữ liệu Git** và **tính đúng đắn của phạm vi so sánh**.

## 2. Hiểu commit nguồn, commit đích và merge base

Giả sử nhánh `main` có commit `A`, sau đó nhánh tính năng được tạo và phát triển thành `B` rồi `C`. Trong lúc đó, `main` tiếp tục có commit `D`. PR đề xuất đưa nhánh tính năng vào `main`.

```mermaid
flowchart LR
    A((A)) --> B((B))
    B --> C((C))
    A --> D((D))
    C --> E((Merge result))
    D --> E
```

Trong sơ đồ, `A` là merge base; `C` là commit nguồn của nhánh tính năng; `D` là commit mới nhất của nhánh đích. Để xem thay đổi mà nhánh tính năng mang đến kể từ điểm phân nhánh, phạm vi thường dùng là từ merge base đến commit nguồn.

Các khái niệm cần phân biệt:

- **Head/source commit:** commit mới nhất trên nhánh nguồn mà PR đang đề xuất.
- **Base/target commit:** commit trên nhánh đích được dùng làm mốc tại thời điểm đánh giá.
- **Merge base:** commit tổ tiên chung được Git xác định giữa hai nhánh.
- **Merge commit hoặc synthetic merge commit:** commit tổng hợp do người dùng hoặc nền tảng CI tạo để mô phỏng kết quả hợp nhất.
- **New code baseline:** mốc mà công cụ chất lượng dùng để xác định phần mã mới. Baseline này có thể là merge base, một commit cố định, phiên bản phát hành hoặc khoảng thời gian do dự án cấu hình.

Merge base và new code baseline có thể trùng nhau trong một quy trình PR, nhưng không phải lúc nào cũng giống nhau. Công cụ phân tích có thể áp dụng định nghĩa mã mới riêng; cần kiểm tra cấu hình thực tế.

## 3. Shallow clone và các dấu hiệu thiếu Git history

Shallow clone là bản sao repository chỉ tải một phần lịch sử, thường giới hạn theo số commit hoặc độ sâu. CI thường dùng cách này để giảm thời gian checkout và dung lượng tải xuống.

Ví dụ, một checkout chỉ lấy commit mới nhất có thể đủ để biên dịch source, nhưng không đủ để xác định tổ tiên chung giữa nhánh PR và nhánh đích nếu merge base nằm ngoài phần lịch sử đã tải. Khi đó:

- `git log` chỉ hiển thị một phần lịch sử.
- `git blame` có thể không truy ngược được đến commit gốc.
- `git merge-base` có thể không tìm thấy tổ tiên chung vì thiếu dữ liệu.
- Công cụ phân tích PR có thể báo thiếu SCM data hoặc không tính được mã mới.
- Finding có thể không được liên kết chính xác với commit hoặc dòng mã.

### Nhận biết repository đang shallow

Chạy các lệnh sau trong workspace CI:

```bash
git rev-parse --is-shallow-repository
git log --oneline --decorate -n 20
git branch -a --contains HEAD
```

Lệnh đầu trả về `true` nếu repository là shallow. Hai lệnh sau giúp quan sát lịch sử và các tham chiếu hiện có, nhưng không tự chứng minh rằng đã có đủ dữ liệu để so sánh PR.

Kiểm tra merge base giữa nhánh đích và nhánh nguồn:

```bash
git merge-base origin/main HEAD
```

Nếu không tìm thấy merge base, có thể nhánh đích chưa được fetch, lịch sử bị giới hạn quá sâu hoặc hai ref không có quan hệ tổ tiên như dự kiến. Cần xác minh ref và lịch sử trước khi kết luận.

### Khi nào cần full history?

Không phải mọi pipeline đều cần toàn bộ lịch sử. Một số bước build hoặc unit test chỉ cần snapshot hiện tại. Tuy nhiên, phân tích PR, blame, xác định baseline lâu dài hoặc các công cụ yêu cầu SCM history có thể cần lịch sử đầy đủ hoặc ít nhất đủ để chứa merge base và các commit liên quan.

Nếu tài liệu của scanner yêu cầu full clone, hãy cấu hình tải toàn bộ lịch sử cho job phân tích. Nếu công cụ chỉ cần một phạm vi xác định, có thể fetch nhánh đích và đủ commit để tìm merge base, sau đó xác minh kết quả. Đừng chọn depth tùy ý mà không kiểm tra.

## 4. Fetch đúng nhánh và commit trước khi tính diff

Một repository có thể có commit nguồn nhưng chưa có remote-tracking ref của nhánh đích. Khi đó, lệnh diff hoặc merge-base có thể thất bại hoặc sử dụng một ref cũ còn sót trong workspace.

Ví dụ với remote `origin` và nhánh đích `main`:

```bash
git fetch origin main
git fetch --unshallow origin
git rev-parse HEAD
git rev-parse origin/main
git merge-base origin/main HEAD
```

Lệnh `git fetch --unshallow` chuyển repository shallow thành repository có lịch sử đầy đủ khi remote cung cấp lịch sử đó. Không cần chạy lệnh này nếu repository đã đầy đủ; có thể kiểm tra trước bằng `git rev-parse --is-shallow-repository`.

Nếu muốn tải một số nhánh và lịch sử có chọn lọc, cần cấu hình refspec rõ ràng. Tên nhánh đích trong PR có thể không phải `main`; hãy lấy tên hoặc SHA từ payload của sự kiện CI thay vì hardcode một nhánh mặc định.

### Ví dụ fetch có kiểm soát

```bash
git fetch origin \
  "+refs/heads/${BASE_BRANCH}:refs/remotes/origin/${BASE_BRANCH}"

git merge-base "refs/remotes/origin/${BASE_BRANCH}" HEAD
```

Biến `BASE_BRANCH` cần được lấy từ thông tin PR đã xác thực và xử lý an toàn trong shell. Nếu scanner yêu cầu full history, fetch riêng nhánh đích vẫn chưa đủ; cần tải thêm lịch sử theo yêu cầu công cụ.

## 5. Phân biệt `git diff A..B` và `git diff A...B`

Đây là một nguồn nhầm lẫn phổ biến khi xác định phạm vi PR. Cú pháp ba dấu chấm của `git diff` có ý nghĩa khác cú pháp hai dấu chấm.

| Lệnh | Ý nghĩa trong `git diff` | Khi dùng |
|---|---|---|
| `git diff A B` | So sánh trực tiếp cây mã tại A và B | Muốn biết khác biệt giữa hai snapshot cụ thể |
| `git diff A..B` | Tương đương so sánh A với B | Muốn so sánh hai endpoint đã chọn |
| `git diff A...B` | So sánh merge base của A và B với B | Muốn xem thay đổi trên nhánh B kể từ điểm chung với A |

Ví dụ để xem thay đổi của nhánh PR `feature/payment` so với nhánh đích `main`:

```bash
git diff origin/main...feature/payment
```

Lệnh ba dấu chấm phù hợp với cách diễn giải “những thay đổi trên nhánh PR kể từ điểm phân nhánh chung”. Trong khi đó:

```bash
git diff origin/main..feature/payment
```

so sánh trực tiếp snapshot của hai ref. Nếu `main` đã tiến thêm commit sau khi nhánh tính năng tách ra, diff hai endpoint có thể chứa cả thay đổi trên `main`, khiến báo cáo bị hiểu nhầm là thay đổi của PR.

**Lưu ý:** cú pháp `A..B` trong `git log` dùng để biểu diễn tập commit có thể truy cập từ B nhưng không từ A; không được suy diễn ngữ nghĩa đó sang `git diff`. Với `git diff`, hai dấu chấm là so sánh hai endpoint.

### Xác minh merge base bằng lệnh tường minh

Khi muốn tránh nhầm cú pháp, có thể lấy merge base rồi diff trực tiếp:

```bash
BASE=$(git merge-base origin/main HEAD)
git diff "$BASE" HEAD
```

Trước khi dùng, cần xác minh biến `BASE` có giá trị. Nếu lệnh merge-base thất bại, dừng việc công bố kết quả phân tích PR và điều tra lịch sử/ref. Không thay bằng một SHA bất kỳ chỉ để pipeline tiếp tục.

## 6. Sai phạm vi so sánh làm sai kết quả chất lượng như thế nào?

Nếu phạm vi diff không đúng, mọi chỉ số dựa trên mã mới đều có thể bị ảnh hưởng.

### Bao gồm cả thay đổi đã có trên nhánh đích

Nếu so sánh trực tiếp snapshot nhánh đích mới nhất với nhánh PR theo cách không phù hợp, các thay đổi đã được đưa vào nhánh đích sau khi PR tách nhánh có thể xuất hiện trong báo cáo. Điều này có thể làm tăng số dòng mới, coverage denominator, duplication hoặc complexity được tính cho PR.

### Bỏ sót một phần thay đổi của PR

Nếu base ref hoặc merge base được chọn quá mới, một số commit của nhánh PR có thể bị coi như đã thuộc baseline. Finding mới, dòng mã thay đổi hoặc test cần thiết có thể bị bỏ qua.

### Phân tích nhầm commit tổng hợp

Một số nền tảng tạo synthetic merge commit để mô phỏng kết quả hợp nhất. Nếu pipeline build commit này nhưng scanner lại nhận SHA của source branch, hoặc ngược lại, báo cáo có thể không đại diện cho cùng một trạng thái mã. Cần ghi rõ source SHA, base SHA và SHA thực tế được build/scan.

### Baseline quality không khớp với diff PR

PR diff thường trả lời “nhánh này đã thay đổi gì so với điểm chung?”. New code baseline của công cụ chất lượng có thể trả lời “mã nào được thêm kể từ phiên bản hoặc mốc phân tích?”. Nếu nhóm dùng hai khái niệm này thay thế nhau mà không cấu hình thống nhất, báo cáo trên PR và báo cáo tổng thể có thể cho kết quả khác nhau.

| Sai lệch | Hệ quả có thể gặp | Dấu hiệu cần kiểm tra |
|---|---|---|
| Thiếu merge base | Scanner không xác định được phạm vi PR | Log SCM thiếu dữ liệu, merge-base thất bại |
| Base ref cũ hoặc sai nhánh | Báo cáo tính thừa hoặc thiếu thay đổi | SHA base không khớp payload PR |
| Dùng diff hai endpoint thay vì merge-base diff | Bao gồm thay đổi trên nhánh đích | Diff chứa commit/file không thuộc nhánh PR |
| Dùng synthetic merge SHA không nhất quán | Build và scan mô tả hai trạng thái mã khác nhau | SHA trong manifest khác SHA scanner nhận |
| New code baseline sai | Coverage và finding mới bị tính sai phạm vi | Baseline công cụ khác định nghĩa nhóm dự kiến |
| File rename/copy không được nhận diện đúng | Thống kê thay đổi hoặc finding có thể bị gán sai | Báo cáo coi rename là xóa file cũ và thêm file mới |

## 7. Rename, delete và thay đổi cấu trúc thư mục

Git lưu snapshot của cây file; rename thường được phát hiện bằng cách so sánh nội dung giữa hai commit, chứ không phải lúc nào cũng là một thao tác rename được lưu như một loại object riêng. Công cụ diff có thể nhận diện file rename dựa trên độ tương đồng và ngưỡng cấu hình.

Điều này quan trọng với phân tích chất lượng:

- Một file được đổi tên có thể bị báo thành file bị xóa và file mới nếu công cụ không nhận diện rename.
- Finding cũ có thể không được nối sang đường dẫn mới.
- Coverage trên mã mới có thể bị tính lại nếu công cụ xem file mới là toàn bộ nội dung mới.
- Di chuyển package hoặc module có thể làm thay đổi phạm vi phân tích nếu include/exclude path không được cập nhật.

Khi PR chủ yếu di chuyển hoặc đổi tên file, hãy xem diff với tùy chọn phát hiện rename phù hợp và kiểm tra báo cáo của scanner. Ví dụ:

```bash
git diff --find-renames origin/main...HEAD
git diff --summary origin/main...HEAD
```

Ngưỡng phát hiện rename có thể ảnh hưởng kết quả; không nên ép công cụ nhận mọi cặp file là rename. Cần xác minh nội dung và ý nghĩa thay đổi.

## 8. Rebase, merge nhánh đích và force push

Trong thời gian PR mở, nhánh đích có thể nhận commit mới. Nhánh nguồn cũng có thể được rebase, merge nhánh đích hoặc force push. Những thao tác này thay đổi commit graph và có thể làm merge base hoặc source SHA thay đổi.

### Khi nhánh đích cập nhật

Pipeline nên lấy commit đích hiện tại theo sự kiện hoặc ref được CI cung cấp, rồi xác định merge base mới. Nếu nhánh đích đã tiến lên, phạm vi PR có thể khác lần chạy trước. Cần chạy lại phân tích trên đúng cặp commit thay vì dùng báo cáo cũ.

### Khi nhánh nguồn được rebase

Rebase tạo commit mới với SHA khác, dù nội dung thay đổi có thể tương đương. Các finding cần được đối chiếu theo nội dung và rule thay vì chỉ theo SHA hoặc số dòng. Scanner cần chạy lại trên commit mới.

### Khi force push

Force push có thể thay thế lịch sử nhánh nguồn. CI cần kiểm tra rằng commit SHA được sự kiện chỉ định vẫn tồn tại và đã được checkout. Không nên dùng artifact từ lần chạy trước như kết quả cho SHA mới chỉ vì PR number không đổi.

### Khi có merge commit hoặc merge queue

Nếu nền tảng dùng merge queue, commit được kiểm tra có thể là commit tổng hợp khác với head của PR. Hãy lưu đủ metadata để phân biệt kết quả cho head PR, merge candidate và commit sau hợp nhất. Chính sách quality gate cần chỉ rõ kết quả nào là điều kiện bắt buộc.

## 9. Cấu hình checkout trong CI

Tên tham số khác nhau giữa nền tảng CI. Nguyên tắc chung là: lấy đúng commit, fetch đủ ref và history mà công cụ cần, rồi kiểm tra merge base trước khi chạy phân tích.

### Ví dụ GitHub Actions

Action checkout thường cho phép cấu hình độ sâu lịch sử. Với job phân tích cần toàn bộ history, có thể cấu hình:

```yaml
steps:
  - name: Checkout repository
    uses: actions/checkout@v4
    with:
      fetch-depth: 0

  - name: Verify Git context
    shell: bash
    run: |
      git rev-parse --is-shallow-repository
      git rev-parse HEAD
      git merge-base "origin/${GITHUB_BASE_REF}" HEAD
```

`fetch-depth: 0` yêu cầu lấy toàn bộ lịch sử theo hành vi của action. Trong dự án thực tế, cần bảo đảm base ref đã được fetch và tên ref phù hợp với event; ví dụ trên minh họa kiểm tra cho PR, không thay thế cấu hình đầy đủ về quyền và refspec.

### Ví dụ GitLab CI

GitLab Runner có thể giới hạn độ sâu clone thông qua biến cấu hình như `GIT_DEPTH`. Job phân tích cần lịch sử đầy đủ có thể đặt:

```yaml
variables:
  GIT_DEPTH: "0"

quality-analysis:
  script:
    - git rev-parse --is-shallow-repository
    - git rev-parse HEAD
    - git fetch origin "$CI_MERGE_REQUEST_TARGET_BRANCH_NAME"
    - git merge-base "origin/$CI_MERGE_REQUEST_TARGET_BRANCH_NAME" HEAD
    - ./gradlew check
```

Đây là ví dụ khái niệm. Tùy cấu hình runner và refspec, remote-tracking ref có thể cần được tạo hoặc cập nhật rõ ràng; cần xác minh bằng `git branch -r` và SHA thực tế. Nếu analyzer yêu cầu toàn bộ history, chỉ fetch target branch với depth mặc định có thể vẫn chưa đủ.

### Khi chỉ cần lịch sử có giới hạn

Có thể dùng depth có giới hạn nếu:

- Base SHA và source SHA được xác định rõ.
- Merge base nằm trong phần history đã fetch.
- Scanner không yêu cầu full history hoặc blame sâu hơn.
- Pipeline xác minh merge base và phạm vi diff trước khi công bố kết quả.

Nếu bất kỳ điều kiện nào không đáp ứng, hãy tăng depth hoặc fetch full history theo tài liệu công cụ.

## 10. Xác minh phạm vi diff trước khi phân tích

Trước khi chạy scanner, nên có một bước kiểm tra độc lập để xác nhận CI đang phân tích đúng phạm vi. Bước này có thể lưu metadata và danh sách file thay đổi làm artifact chẩn đoán.

Các lệnh hữu ích:

```bash
# Xác nhận repository có shallow hay không
git rev-parse --is-shallow-repository

# Ghi lại hai endpoint
git rev-parse HEAD
git rev-parse origin/main

# Tính merge base
git merge-base origin/main HEAD

# Xem file thay đổi kể từ merge base
git diff --name-status origin/main...HEAD

# Xem thống kê diff
git diff --stat origin/main...HEAD

# Xem commit chỉ có trên nhánh PR
git log --oneline origin/main..HEAD
```

Trong các lệnh ví dụ, thay `origin/main` bằng base ref thực tế của PR. Lệnh `git log origin/main..HEAD` liệt kê commit có thể truy cập từ `HEAD` nhưng không từ `origin/main`; đây là phép so sánh tập commit, khác với cách `git diff` xác định thay đổi cây mã.

### Kiểm tra tính hợp lệ

Pipeline nên dừng hoặc đánh dấu phân tích không hoàn tất nếu:

- Không resolve được source SHA hoặc base SHA.
- Không tìm thấy merge base trong trường hợp công cụ yêu cầu.
- Repository vẫn shallow trong khi scanner yêu cầu full history.
- Diff không hợp lý, ví dụ chứa phần lớn repository khi PR chỉ sửa một module nhỏ.
- Commit được build không trùng với commit được scanner phân tích.
- Base branch trong payload sự kiện không trùng với ref được dùng để tính diff.

Không nên tiếp tục và công bố gate như thể đã đánh giá thành công nếu phạm vi đầu vào chưa được xác minh.

## 11. Liên hệ với coverage, duplication, complexity và quality gate

Khi phạm vi diff đúng, công cụ mới có cơ sở để xác định mã mới và tính các chỉ số liên quan.

### Coverage trên mã mới

Nếu diff bao gồm quá nhiều file, mẫu số coverage có thể tăng vì các dòng không thuộc PR bị tính vào. Nếu diff bỏ sót file mới, coverage có thể cao giả tạo vì các dòng cần kiểm thử không được đưa vào phạm vi. Hãy kiểm tra danh sách file và định nghĩa new code của scanner trước khi diễn giải phần trăm.

### Duplication

Sai phạm vi có thể làm các đoạn mã cũ trên nhánh đích bị coi là duplication mới, hoặc bỏ qua đoạn trùng do PR tạo ra. Khi có file rename, cần xác minh công cụ nhận diện file cũ và mới như thế nào.

### Complexity

Nếu analyzer tính complexity trên mã mới hoặc thay đổi của phương thức, base sai có thể làm thay đổi phạm vi phương thức được đánh giá. Chỉ số tổng thể của module và chỉ số trên mã mới không nhất thiết có cùng mẫu số.

### Finding và quality gate

Finding “new” phụ thuộc vào baseline và cách đối chiếu với kết quả trước. Nếu baseline không đúng, cảnh báo cũ có thể bị xem là mới hoặc cảnh báo mới bị phân loại thành cũ. Quality gate khi đó phản ánh dữ liệu sai phạm vi, dù scanner đã chạy xong.

| Kết quả bất thường | Khả năng liên quan đến Git | Bằng chứng cần xem |
|---|---|---|
| Coverage mã mới giảm đột ngột | Diff bao gồm thêm mã không thuộc PR | Base SHA, merge base, file list và coverage denominator |
| Không có finding mới dù PR thêm logic lớn | Diff hoặc baseline bỏ sót phần mã mới | Source SHA, new code definition, SCM log |
| Nhiều finding cũ trở thành finding mới | Baseline hoặc lịch sử phân tích không khớp | Baseline revision, commit history và rule profile |
| Duplication tăng mạnh sau rename | Công cụ không nhận diện file rename | `git diff --summary`, file path và cấu hình rename |
| Gate khác nhau giữa hai lần chạy cùng PR | Base branch hoặc source commit đã đổi | CI event payload, source/base SHA và run ID |

## 12. Gắn metadata Git với báo cáo phân tích

Mỗi lần phân tích PR nên lưu đủ thông tin để tái hiện cách xác định phạm vi. Metadata tối thiểu có thể gồm:

- Repository và loại sự kiện CI.
- PR number, source branch và target branch.
- Source SHA, base SHA và merge-base SHA.
- Commit SHA thực tế được build và scan.
- Trạng thái shallow clone và cách fetch history.
- Danh sách file thay đổi hoặc thống kê diff.
- New code baseline và phiên bản cấu hình scanner.
- CI run ID và thời điểm phân tích.

Ví dụ manifest minh họa:

```json
{
  "repository": "order-service",
  "event": "pull_request",
  "pull_request": 247,
  "source_branch": "feature/payment",
  "target_branch": "main",
  "source_sha": "a18c42f9d2e765b104567890abcdef0123456789",
  "target_sha": "c31b8d7e6f5a43210987654321abcdef012345678",
  "merge_base_sha": "71aa902bc3d4e5f67890123456789abcdef012345",
  "analyzed_sha": "a18c42f9d2e765b104567890abcdef0123456789",
  "git_history": {
    "is_shallow": false,
    "diff_strategy": "merge-base-to-source"
  },
  "analysis": {
    "new_code_baseline": "merge-base",
    "quality_profile_revision": "profile-v8",
    "ci_run_id": "quality-9182"
  }
}
```

Các SHA và ID trên chỉ là dữ liệu ví dụ. Trong pipeline thật, hãy tạo manifest từ metadata CI và lệnh Git đã chạy; không nhập tay SHA hoặc ghi nhãn `is_shallow: false` nếu chưa kiểm tra repository.

## 13. Quy trình xử lý khi phát hiện history hoặc diff sai

Khi scanner báo thiếu SCM data hoặc danh sách file thay đổi không hợp lý, thực hiện theo thứ tự:

1. Xác nhận event, repository, source SHA và target SHA từ CI payload.
2. Xác minh `HEAD` thực tế có trùng với commit dự kiến được phân tích không.
3. Kiểm tra `git rev-parse --is-shallow-repository`.
4. Xác nhận base branch đã được fetch và remote-tracking ref trỏ đúng SHA.
5. Tính `git merge-base` và kiểm tra kết quả có hợp lệ.
6. Tạo diff từ merge base đến source commit; đối chiếu danh sách file với nội dung PR.
7. Nếu thiếu history, fetch thêm hoặc chuyển sang full history theo yêu cầu scanner.
8. Chạy lại phân tích trên cùng source/base pair và lưu metadata mới.
9. Chỉ công bố finding, metric và quality gate sau khi xác nhận phạm vi.

Nếu vẫn không tìm được merge base sau khi fetch đầy đủ, hãy kiểm tra xem hai ref có thực sự thuộc cùng lịch sử, repository có dùng fork khác remote, nhánh đích có bị thay thế hoặc sự kiện CI có cung cấp ref không đúng hay không. Không tự chọn commit gần nhất theo thời gian làm base thay thế.

## 14. Checklist review Git history và phạm vi PR

- [ ] Sự kiện CI cung cấp đúng repository, PR, source branch và target branch.
- [ ] Source SHA và base SHA được ghi nhận đầy đủ.
- [ ] Commit được build và scan trùng với commit dự kiến.
- [ ] Repository không shallow nếu công cụ yêu cầu full history.
- [ ] Base ref đã được fetch và trỏ đúng commit tại thời điểm đánh giá.
- [ ] Merge base được tính thành công khi quy trình cần nó.
- [ ] Phạm vi diff dùng đúng semantics, ví dụ merge-base-to-source cho thay đổi của nhánh PR.
- [ ] Không nhầm `git diff A..B` với `git diff A...B`.
- [ ] File rename, delete và di chuyển module được kiểm tra khi có liên quan.
- [ ] New code baseline của scanner được phân biệt với merge base của PR.
- [ ] Coverage, duplication, complexity và finding mới được tính trên đúng phạm vi.
- [ ] Metadata Git, scanner configuration và CI run được lưu cùng báo cáo.
- [ ] Pipeline không công bố quality gate đạt khi SCM data hoặc phạm vi diff chưa hợp lệ.

Git history không đủ và phạm vi so sánh sai có thể làm kết quả phân tích PR thiếu hoặc thừa dữ liệu. Khi CI checkout đúng commit, fetch đủ lịch sử, xác định merge base và kiểm tra semantics của diff, nhóm có thể tin cậy hơn vào finding mới, coverage, duplication, complexity và quality gate. Đây là nền tảng để review thay đổi đúng phạm vi và đưa ra quyết định chất lượng dựa trên bằng chứng.
