# Xử lý tên nhánh, đường dẫn và metadata như đầu vào không tin cậy

Trong module `DEVSECOPS_PIPELINE_SECURITY`, pipeline nhận dữ liệu từ nhiều nguồn: tên nhánh, tên tag, đường dẫn file, tiêu đề và nội dung pull request, commit message, nhãn, thông tin người gửi, input chạy thủ công, payload từ API và metadata do job trước tạo ra. Những giá trị này thường được dùng để chọn workflow, xây dựng lệnh, đặt tên artifact, tạo cache key, chọn runner hoặc quyết định môi trường triển khai.

Một giá trị trông giống metadata có thể do contributor hoặc hệ thống bên ngoài kiểm soát. Nếu đưa trực tiếp vào shell command, biểu thức workflow, đường dẫn file, tên artifact hoặc điều kiện phân quyền, dữ liệu đó có thể trở thành đầu vào cho command injection, path traversal, cache poisoning, log injection hoặc vượt qua security gate.

Nguyên tắc quan trọng là **xem metadata và input bên ngoài là dữ liệu không tin cậy cho đến khi được xác thực theo đúng mục đích sử dụng**. Tên nhánh hợp lệ không chứng minh người tạo nhánh đáng tin; đường dẫn nằm trong pull request không chứng minh file đó an toàn; một input có giá trị `production` không chứng minh người gửi có quyền triển khai production.

Bài học tập trung vào cách nhận diện nguồn dữ liệu, xác thực giá trị, sử dụng an toàn trong shell và file system, kiểm soát điều kiện trigger, bảo vệ artifact/cache và kiểm toán các quyết định dựa trên metadata.

## 1. Nhận diện dữ liệu không tin cậy trong pipeline

Metadata có thể đến từ nền tảng CI, người dùng, repository, dependency hoặc job khác. Cần phân biệt nguồn phát hành dữ liệu với mức độ tin cậy của chính giá trị đó. Nền tảng có thể cung cấp một trường metadata theo cấu trúc ổn định, nhưng nội dung trường như tiêu đề pull request hoặc tên nhánh vẫn có thể do người gửi chọn.

| Nguồn | Ví dụ dữ liệu | Rủi ro khi sử dụng trực tiếp |
|---|---|---|
| Pull request | Title, body, head branch, label, tên contributor | Shell injection, log injection, biểu thức điều kiện bị thao túng |
| Source control | Tên branch/tag, commit message, tên file thay đổi | Option injection, path traversal, nhầm ref hoặc bỏ qua kiểm tra |
| Workflow dispatch | Input thủ công, lựa chọn target, chuỗi phiên bản | Chọn sai môi trường, command injection, mở quyền ngoài ý muốn |
| Repository dispatch / API | Client payload, JSON fields, URL, tên package | Dữ liệu giả mạo, kích thước quá lớn, kiểu dữ liệu không đúng |
| Reusable workflow | Input và secret từ caller | Caller ít tin cậy truyền dữ liệu hoặc credential vượt phạm vi |
| Job trước | Output, artifact manifest, danh sách file, matrix JSON | Dữ liệu bị đầu độc hoặc thay đổi giữa các ranh giới job |
| Dependency/tool | Tên package, version, kết quả scan, metadata build | Nội dung do bên thứ ba kiểm soát, đầu ra không đúng định dạng |

Với GitHub Actions, những trường như `github.event.pull_request.title`, `github.event.pull_request.body`, `github.event.pull_request.head.ref`, `github.event.pull_request.head.label`, commit message và tên file thay đổi cần được coi là dữ liệu không tin cậy. Các input của `workflow_dispatch`, `workflow_call` và `repository_dispatch` cũng cần kiểm tra. `github.actor`, repository và ref do nền tảng cung cấp có thể là thuộc tính quan trọng để ra quyết định, nhưng vẫn phải so sánh với policy rõ ràng; không dùng chuỗi hiển thị làm bằng chứng ủy quyền.

### Phân biệt dữ liệu, danh tính và quyền

- **Dữ liệu:** chuỗi, đường dẫn, tên nhánh, title, label hoặc JSON payload. Dữ liệu cần kiểm tra kiểu, độ dài, ký tự và miền giá trị.
- **Danh tính:** tài khoản, ứng dụng, workflow identity hoặc workload identity được nền tảng xác thực. Danh tính cần được đối chiếu với issuer, repository, ref, audience và các claim có liên quan.
- **Quyền:** hành động mà danh tính được phép thực hiện trên tài nguyên cụ thể. Quyền phải được thực thi tại repository, registry, cloud, cluster hoặc environment đích.

Không nâng dữ liệu thành danh tính hoặc quyền. Ví dụ, input `requested_by=release-manager` không chứng minh người gửi là release manager; branch tên `trusted-release` không chứng minh branch đã được bảo vệ; label `approved` không thay thế approval do nền tảng ghi nhận.

## 2. Xây dựng luồng xử lý an toàn

Mỗi giá trị đầu vào nên đi qua một quy trình có thể kiểm tra trước khi được sử dụng:

1. **Xác định nguồn:** giá trị đến từ event, người dùng, repository, dependency hay job nào?
2. **Xác định mục đích:** dùng để hiển thị, so sánh, chọn file, tạo lệnh, chọn runner, tạo cache key hay cấp quyền?
3. **Kiểm tra kiểu và kích thước:** yêu cầu string, boolean, số, enum hay danh sách; đặt giới hạn độ dài và số phần tử.
4. **Xác thực theo ngữ cảnh:** dùng allowlist, schema, định dạng hoặc kiểm tra canonical path phù hợp với mục đích.
5. **Truyền dưới dạng dữ liệu:** dùng biến môi trường, tham số argv, API có tham số hoặc file an toàn; tránh ghép thành mã lệnh.
6. **Thực thi với quyền tối thiểu:** job chỉ nhận quyền và secret cần thiết, chạy trên runner phù hợp với mức tin cậy.
7. **Ghi nhận quyết định:** log nguồn, kết quả xác thực và hành động đã chọn mà không ghi secret hoặc nội dung nhạy cảm.

```mermaid
flowchart TD
    A[Event / branch / path / metadata] --> B[Phân loại nguồn và mục đích]
    B --> C[Kiểm tra schema, kiểu và giới hạn]
    C --> D{Giá trị hợp lệ?}
    D -->|Không| E[Từ chối và ghi nhận an toàn]
    D -->|Có| F[Chuẩn hóa và truyền như dữ liệu]
    F --> G[Kiểm tra quyền và điều kiện]
    G --> H{Được phép?}
    H -->|Không| E
    H -->|Có| I[Thực hiện job trong phạm vi tối thiểu]
    I --> J[Audit quyết định và kết quả]
```

Xác thực cú pháp và kiểm tra quyền là hai bước khác nhau. Một branch name có thể đúng định dạng Git nhưng vẫn không được phép chạy job phát hành. Một đường dẫn có thể nằm trong workspace nhưng file bên trong vẫn là mã không tin cậy. Một input có thể thuộc enum hợp lệ nhưng người gửi không có quyền chọn production.

## 3. Xử lý tên nhánh và tag

Tên nhánh và tag thường được dùng trong điều kiện trigger, lệnh Git, tên artifact, cache key và đường dẫn triển khai. Chúng do người tạo ref kiểm soát trong giới hạn quy tắc của Git; các ký tự hợp lệ vẫn có thể gây vấn đề khi được đưa vào shell hoặc công cụ khác.

### Không nội suy trực tiếp vào shell

Tránh chèn giá trị metadata vào nội dung `run` qua biểu thức `${{ ... }}`. Nếu tên nhánh hoặc title chứa cú pháp shell, phần nội suy có thể làm thay đổi lệnh được thực thi.

Mẫu không an toàn:

```yaml
steps:
  - name: Unsafe use of branch name
    run: ./ci/check-branch.sh "${{ github.head_ref }}"
```

Giá trị `github.head_ref` được chèn vào script trước khi shell chạy. Dấu nháy trong chuỗi không biến việc nội suy thành an toàn vì dữ liệu có thể chứa ký tự làm kết thúc chuỗi hoặc tạo cú pháp mới.

Đưa dữ liệu qua biến môi trường rồi dùng như một giá trị đã được quote:

```yaml
steps:
  - name: Validate branch metadata
    env:
      PR_HEAD_REF: ${{ github.event.pull_request.head.ref }}
    shell: bash
    run: |
      set -euo pipefail
      if ! git check-ref-format "refs/heads/${PR_HEAD_REF}" >/dev/null 2>&1; then
        echo "Invalid branch ref" >&2
        exit 1
      fi
      printf 'branch_ref_valid=true\n' >> "$GITHUB_OUTPUT"
```

Trong ví dụ, biểu thức chỉ được dùng để gán dữ liệu vào môi trường. Shell nhận giá trị qua `PR_HEAD_REF` và truyền nó như một đối số đã được quote. Prefix `refs/heads/` giúp kiểm tra một full ref; kết quả kiểm tra định dạng vẫn không chứng minh branch được phép phát hành. Job đặc quyền cần kiểm tra event, repository, ref và branch protection theo policy riêng.

### Dùng so sánh chính xác, không dựa vào tên gần giống

Không dùng kiểm tra substring hoặc prefix tùy tiện như “branch bắt đầu bằng `release`” để cấp quyền production. Các tên như `release-test`, `release-malicious` hoặc `release/feature` có thể thỏa điều kiện rộng ngoài dự kiến. Nếu policy chỉ cho phép một ref, so sánh full ref chính xác, đồng thời kiểm tra repository và event.

Với nhánh phát hành, cần:

- Bảo vệ branch/tag ở hệ thống quản lý source bằng rule yêu cầu review, hạn chế force-push và giới hạn người có quyền tạo tag.
- Kiểm tra event và ref cụ thể trong workflow; không chỉ kiểm tra tên hiển thị.
- Xác minh commit SHA và provenance của artifact được phát hành.
- Không cho phép input thủ công thay thế ref đã được kiểm soát mà không có bước phê duyệt.
- Không dùng tên branch làm credential, identity hoặc bằng chứng approval.

### Không biến tên nhánh thành lệnh hoặc đường dẫn

Nếu phải truyền tên nhánh cho Git hoặc công cụ CLI, dùng API/argv có tham số, quote biến và tách option khỏi operand bằng `--` khi lệnh hỗ trợ. Xác thực ref bằng công cụ hiểu quy tắc Git. Không dùng `eval`, `sh -c` với chuỗi được ghép từ metadata hoặc lệnh command substitution.

Khi checkout ref từ pull request để chạy test, cần đánh giá mức tin cậy của mã được checkout. Một branch hợp lệ có thể chứa script độc hại. Không chạy mã đó trên runner có secret, quyền publish hoặc kết nối quản trị nếu không có ranh giới cô lập phù hợp.

## 4. Xử lý đường dẫn file và path metadata

Đường dẫn có thể đến từ danh sách file thay đổi, input thủ công, manifest, artifact hoặc output của một action. Nếu dùng trực tiếp làm tham số file system, giá trị có thể trỏ ra ngoài workspace, ghi đè file nhạy cảm hoặc lợi dụng symlink.

### Các dạng rủi ro

- **Path traversal:** `../`, nhiều cấp thư mục cha hoặc biến thể separator để thoát khỏi thư mục gốc.
- **Đường dẫn tuyệt đối:** `/etc/...`, `C:\...`, UNC path hoặc đường dẫn tới volume khác.
- **Symlink:** một đường dẫn trông nằm trong workspace nhưng trỏ tới file ngoài workspace.
- **Option injection:** tên file bắt đầu bằng `-` bị công cụ hiểu là tùy chọn.
- **Tên file bất thường:** dấu cách, tab, newline, ký tự Unicode hoặc ký tự điều khiển làm hỏng cách tách chuỗi.
- **Khác biệt hệ điều hành:** slash/backslash, drive letter, case sensitivity và quy tắc chuẩn hóa khác nhau giữa Linux và Windows.
- **Archive traversal:** tên entry trong ZIP/TAR thoát khỏi thư mục đích khi giải nén.

### Xác thực path theo thư mục gốc

Không chỉ kiểm tra chuỗi có chứa `..` hay không. Hãy chuẩn hóa và giải quyết đường dẫn theo semantics của hệ điều hành, sau đó xác nhận đường dẫn cuối cùng vẫn nằm trong thư mục gốc được phép. Kiểm tra symlink và loại file trước khi đọc, ghi hoặc thực thi.

Ví dụ minh họa bằng Python cho một file đã tồn tại:

```python
from pathlib import Path
import os

workspace = Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True)
raw_path = os.environ["INPUT_PATH"]

if not raw_path or "\x00" in raw_path:
    raise SystemExit("Invalid path input")

candidate = (workspace / raw_path).resolve(strict=True)
try:
    relative = candidate.relative_to(workspace)
except ValueError:
    raise SystemExit("Path escapes the workspace")

if not relative.parts or not candidate.is_file():
    raise SystemExit("Expected a file inside the workspace")
```

`resolve()` giúp xử lý `..` và symlink hiện có trước khi so sánh. Ví dụ chỉ minh họa kiểm tra một file đã tồn tại; thao tác ghi file hoặc xử lý thư mục có thể cần kiểm tra riêng, kiểm soát symlink và chống race condition. Nếu kẻ tấn công có thể thay symlink đồng thời giữa lúc kiểm tra và lúc mở file, cần dùng API file system an toàn hơn như mở tương đối từ directory handle với chế độ không theo symlink.

Không dùng phép so sánh chuỗi đơn giản như `candidate.startswith(workspace)`: thư mục `/workspace/repo-evil` có thể bắt đầu bằng chuỗi `/workspace/repo` nhưng không phải thư mục con của nó. Dùng phép so sánh path-aware như `relative_to()` hoặc `path.relative()` rồi kiểm tra kết quả.

### Truyền path an toàn cho công cụ

- Quote biến và truyền path thành một đối số riêng.
- Dùng `--` trước danh sách path nếu công cụ hỗ trợ để tên file bắt đầu bằng dấu gạch ngang không bị hiểu là option.
- Không ghép path thành lệnh shell, không dùng `eval` và không chạy file chỉ vì metadata chỉ tới nó.
- Chỉ cho phép các thư mục cần thiết như `src/`, `docs/` hoặc `policy/` nếu nghiệp vụ có thể xác định allowlist.
- Khi giải nén archive, xác thực từng entry sau chuẩn hóa; từ chối entry tuyệt đối hoặc thoát khỏi thư mục đích.
- Không để path từ pull request điều khiển vị trí ghi credential, cấu hình runner hoặc file triển khai.

### Xử lý danh sách file thay đổi

Tên file trong Git có thể chứa dấu cách, tab và newline. Không xử lý đầu ra `git diff --name-only` bằng cách tách từng dòng nếu tên file đến từ repository không tin cậy. Dùng định dạng NUL-separated như `git diff --name-only -z`, rồi đọc theo delimiter NUL. Khi truyền từng path sang công cụ, quote và dùng `--`.

Ví dụ Bash:

```bash
while IFS= read -r -d '' changed_path; do
  printf 'Changed path length: %s\n' "${#changed_path}"
  ./ci/check-one-file.sh -- "$changed_path"
done < <(git diff --name-only -z "$BASE_SHA" "$HEAD_SHA")
```

`BASE_SHA` và `HEAD_SHA` trong ví dụ phải là commit ID đã được lấy từ nguồn đáng tin cậy và xác thực định dạng trước khi dùng. Script nhận path cần xử lý `--` đúng cách và tự kiểm tra path nằm trong phạm vi cho phép. Không in toàn bộ tên file chưa lọc nếu log có thể bị lợi dụng để tạo dòng giả hoặc nội dung gây nhầm lẫn.

## 5. Xử lý title, body, commit message và label

Các trường văn bản tự do thường chứa dấu nháy, newline, Markdown, HTML, ký tự điều khiển hoặc chuỗi giống cú pháp shell. Chúng phù hợp để hiển thị sau khi encode/escape theo ngữ cảnh, nhưng không phù hợp để ghép trực tiếp vào lệnh hoặc policy.

### Shell injection qua expression

Tránh:

```yaml
steps:
  - name: Unsafe pull request title
    run: echo "PR title: ${{ github.event.pull_request.title }}"
```

Thay bằng:

```yaml
steps:
  - name: Handle pull request title as data
    env:
      PR_TITLE: ${{ github.event.pull_request.title }}
    shell: bash
    run: |
      set -euo pipefail
      if (( ${#PR_TITLE} > 256 )); then
        echo "Pull request title is too long" >&2
        exit 1
      fi
      printf 'title_length=%s\n' "${#PR_TITLE}"
```

Ví dụ không in nội dung title, chỉ đo độ dài. Nếu cần hiển thị title, xử lý như dữ liệu văn bản và escape theo nơi hiển thị. Trong Bash, luôn quote biến (`"$PR_TITLE"`), dùng `printf` với format cố định và không dùng `eval` hoặc `sh -c` để thực thi nội dung biến.

Với PowerShell, lấy giá trị qua `$env:PR_TITLE` và truyền như dữ liệu; không chèn trực tiếp expression vào chuỗi script. Với Node.js, ưu tiên `spawn()` hoặc `execFile()` với danh sách đối số và `shell: false`. Với Python, dùng `subprocess.run([...], shell=False)` thay vì tạo một chuỗi lệnh. Dù dùng ngôn ngữ nào, dữ liệu vẫn cần được xác thực theo mục đích.

### Log injection và workflow command

Không ghi nguyên văn metadata tùy ý vào log nếu nó có thể chứa newline, ký tự điều khiển hoặc chuỗi có ý nghĩa đặc biệt với runner. Nội dung có thể làm giả dòng log, tạo annotation gây nhầm lẫn hoặc bị trình xử lý workflow command diễn giải. Hãy giới hạn độ dài, loại bỏ ký tự điều khiển không cần thiết và encode theo định dạng log.

Nếu cần lưu văn bản nhiều dòng vào `$GITHUB_OUTPUT` hoặc `$GITHUB_ENV`, không ghi trực tiếp giá trị chưa kiểm tra theo dạng `NAME=value`: newline có thể tạo thêm biến hoặc output. Ưu tiên output dạng enum/ID đã xác thực; nếu thật sự cần nhiều dòng, dùng delimiter ngẫu nhiên và kiểm tra delimiter không xuất hiện như một dòng độc lập trong dữ liệu, hoặc truyền nội dung qua file/artifact có kiểm soát. Không dùng dữ liệu tự do làm tên biến.

Không coi việc runner che secret trong log là bộ lọc dữ liệu. Masking không chặn log injection, không ngăn gửi dữ liệu qua network và có thể không nhận ra giá trị đã được biến đổi.

### Escape theo ngữ cảnh hiển thị

- HTML cần HTML-escape; không đưa title/body vào HTML thô.
- Markdown cần xử lý ký tự điều khiển, link và cú pháp có thể tạo nội dung giả mạo.
- JSON cần serializer chuẩn; không tự nối chuỗi thành JSON.
- SQL cần prepared statement hoặc API có tham số, không nối chuỗi metadata vào truy vấn.
- Shell cần argv hoặc biến môi trường được quote, không nối chuỗi thành lệnh.

Một chuỗi được escape an toàn trong HTML chưa chắc an toàn trong shell. Không có một hàm “sanitize” dùng chung cho mọi ngữ cảnh.

## 6. Xác thực input của workflow và API

Input thủ công và payload từ API có thể điều khiển target, phiên bản, package, path hoặc số lượng job. Cần định nghĩa hợp đồng input trước khi dùng.

### Schema và allowlist

Với mỗi input, xác định:

- Kiểu dữ liệu: string, boolean, integer, enum, object hay array.
- Độ dài tối thiểu/tối đa, miền số và số lượng phần tử.
- Pattern hoặc allowlist hợp lệ.
- Giá trị mặc định và hành vi khi thiếu/null.
- Có được phép chứa Unicode, whitespace hoặc newline không.
- Ai được gửi input và input có thể ảnh hưởng quyền hay môi trường nào.

Ví dụ, `target` chỉ có thể là `staging` hoặc `production`; `version` phải theo quy tắc phiên bản của dự án; `package` chỉ được chọn trong danh sách package đã phê duyệt; `path` phải nằm trong thư mục gốc được phép. Từ chối giá trị sai thay vì âm thầm sửa thành giá trị khác, vì việc tự sửa có thể khiến pipeline thao tác lên tài nguyên không mong muốn.

### Không dùng input để chọn môi trường tùy ý

Không đưa input tự do trực tiếp vào tên environment, runner label, cloud role hoặc namespace. Nếu người dùng có thể gửi `production`, điều đó chỉ là yêu cầu; hệ thống vẫn phải xác minh danh tính người gửi và yêu cầu approval.

Với GitHub Actions, có thể khai báo input dạng `choice` để hỗ trợ giao diện, nhưng cần kiểm tra lại giá trị ở job. Nên dùng job riêng với environment cố định, điều kiện so sánh chính xác và protection rule riêng:

```yaml
on:
  workflow_dispatch:
    inputs:
      target:
        description: Deployment target
        type: choice
        required: true
        options:
          - staging
          - production

permissions:
  contents: read

jobs:
  deploy-staging:
    if: inputs.target == 'staging'
    environment: staging
    permissions:
      contents: read
      id-token: write
    steps:
      - run: ./ci/deploy-staging.sh

  deploy-production:
    if: inputs.target == 'production'
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - run: ./ci/deploy-production.sh
```

Ví dụ là cấu trúc minh họa; cần pin action nếu có dùng action và thiết lập protection rule cho environment production. Giá trị input không tự cấp quyền. Job production vẫn phải được giới hạn theo actor/ref, approval và trust policy OIDC ở phía hệ thống đích. Không tạo tên environment hoặc runner động từ chuỗi tùy ý của người gửi.

### Giới hạn payload và matrix

Payload JSON có thể chứa danh sách rất lớn hoặc cấu trúc lồng sâu. Trước khi tạo matrix:

- Parse JSON bằng parser chuẩn; không dùng `eval` hoặc biến JSON thành mã.
- Kiểm tra schema, kiểu, trường bắt buộc và trường không được hỗ trợ.
- Giới hạn kích thước payload, độ sâu, số phần tử và số job được tạo.
- Chỉ map giá trị đến runner label, package hoặc target nằm trong allowlist.
- Không cho dữ liệu đầu vào điều khiển `runs-on` để chọn runner đặc quyền.
- Không cho payload tự đặt `continue-on-error`, bỏ gate hoặc thay đổi permission.

Nếu workflow nhận input từ `workflow_call`, xác minh caller và chỉ truyền secret cần thiết. `secrets: inherit` có thể mở rộng quyền cho reusable workflow; chỉ sử dụng khi đã hiểu caller/callee, quyền hiệu lực và mã được thực thi.

## 7. Điều kiện trigger không phải cơ chế phân quyền

Branch filter, path filter và biểu thức `if` quyết định khi nào job được chạy. Chúng giúp giới hạn bề mặt thực thi nhưng không thay thế quyền ở repository, identity provider hoặc hệ thống đích.

Các nguyên tắc:

- Dùng so sánh chính xác với event, repository, ref và actor/identity khi policy yêu cầu.
- Xem branch name và metadata pull request là dữ liệu do contributor kiểm soát; không dùng label hoặc title làm bằng chứng approval.
- Path filter chỉ chọn workflow cần chạy. Không để security gate bắt buộc biến mất khi một file policy hoặc script bị sửa ngoài danh sách path.
- Tránh điều kiện phủ định rộng như “không phải pull request thì được deploy”; liệt kê các event/ref được phép.
- Kiểm tra trạng thái dependency và gate khi dùng `needs`, `always()`, `failure()` hoặc `continue-on-error`.
- Đặt quyền ở mức tối thiểu ngay cả khi điều kiện hiện tại có vẻ hạn chế trigger.
- Bảo vệ branch/tag và yêu cầu review workflow ở nền tảng quản lý source.

Ví dụ, `if: github.ref == 'refs/heads/main'` không đủ để chứng minh workflow đến từ repository đúng, commit đã được duyệt hoặc artifact có provenance hợp lệ. Hệ thống đích cần xác minh token OIDC theo issuer, audience, repository, ref, workflow identity và environment; deploy job cần xác minh digest/provenance trước khi triển khai.

## 8. Bảo vệ cache, artifact và tên tài nguyên

Tên nhánh, path, package version và metadata thường được đưa vào artifact name, cache key, container tag, concurrency group hoặc deployment identifier. Nếu các giá trị này do job không tin cậy tạo ra, chúng có thể gây va chạm, nhầm lẫn, đầu độc cache hoặc làm lộ dữ liệu.

### Cache

- Không dùng cache được ghi bởi pull request không tin cậy làm đầu vào tin cậy cho job phát hành nếu chưa có xác minh độc lập.
- Phân vùng cache theo repository và mức tin cậy; tách cache dependency, cache build và cache chứa dữ liệu nhạy cảm.
- Dùng lockfile hash, toolchain version và commit/trust domain phù hợp trong key; tránh chỉ dựa vào tên branch do người dùng đặt.
- Không lưu secret, token, credential hoặc file cấu hình nhạy cảm trong cache.
- Xác minh nguồn cache và tính toàn vẹn trước khi sử dụng; có thể bỏ cache khi không xác định được nguồn.

### Artifact và package

- Dùng run ID, commit SHA và digest làm định danh máy; tên hiển thị có thể chứa metadata đã giới hạn nhưng không được dùng làm bằng chứng nguồn gốc.
- Không cho tên file hoặc path từ input điều khiển vị trí ghi tùy ý.
- Dùng registry có kiểm soát truy cập và chính sách chống ghi đè cho phiên bản phát hành.
- Liên kết artifact với provenance, SBOM và source revision; xác minh digest trước khi promote/deploy.
- Không triển khai artifact chỉ vì tên hoặc tag khớp với chuỗi do người gửi cung cấp.

### Concurrency và runner label

Concurrency group được tạo từ metadata có thể gây va chạm hoặc hủy nhầm lần chạy khác. Dùng namespace cố định theo repository/trust domain, kết hợp ID đã xác thực. Runner label phải được map từ enum allowlist; không nhận label tự do từ branch, payload hoặc title. Một giá trị `self-hosted` hoặc label nội bộ có thể đưa job không tin cậy lên máy có quyền truy cập mạng nhạy cảm.

## 9. Xử lý metadata từ pull request và fork

Pull request là kênh đóng góp quan trọng nhưng có thể chứa mã và metadata do bên ngoài kiểm soát. Cần phân biệt hai loại tin cậy:

- **Metadata:** title, body, branch name, labels, tên file và commit message. Chỉ dùng sau khi xác thực và encode theo ngữ cảnh.
- **Mã nguồn:** script, workflow, dependency, Dockerfile và nội dung build. Khi đến từ fork hoặc contributor chưa được tin cậy, coi là mã có thể thực thi hành vi tùy ý.

Một job chỉ đọc metadata vẫn có thể không an toàn nếu in dữ liệu thô vào log hoặc đưa nó vào command. Một job không có shell injection vẫn có thể nguy hiểm nếu checkout rồi chạy script của pull request trên runner có secret.

Với pull request từ fork:

- Cấp token read-only hoặc quyền thấp nhất nền tảng cho phép; không truyền secret production hoặc credential publish.
- Chạy trên runner tạm thời, cô lập và không có đường truy cập mạng nội bộ không cần thiết.
- Không thực thi mã PR trong event có quyền cao như `pull_request_target`.
- Nếu cần kiểm tra nội dung, dùng parser/linter trong môi trường không có secret; phân biệt bước đọc file với bước thực thi file.
- Không cho label hoặc comment của pull request tự động cấp quyền bỏ qua gate. Nếu cần lệnh điều khiển qua comment, xác minh actor, repository, command allowlist và approval qua API đáng tin cậy.
- Kiểm tra source repository, base repository, head repository, commit SHA và event trước khi tạo artifact hoặc cập nhật trạng thái.

Không giả định pull request nội bộ luôn đáng tin. Tài khoản nội bộ có thể bị chiếm, contributor có thể mắc lỗi hoặc workflow có thể bị sửa. Quyền và runner vẫn cần được giới hạn theo job.

## 10. Truyền dữ liệu giữa các step và job

Output, environment file và artifact là các kênh chuyển dữ liệu qua ranh giới. Dữ liệu đã được kiểm tra ở một step không nhất thiết còn an toàn khi được dùng trong ngữ cảnh khác.

### Output và environment file

- Chỉ xuất các trường cần thiết, ưu tiên ID, enum hoặc digest đã xác thực.
- Không dùng dữ liệu tự do làm tên output hoặc tên biến môi trường.
- Tránh ghi raw multiline value vào `$GITHUB_OUTPUT` hoặc `$GITHUB_ENV`; newline có thể tạo thêm record.
- Nếu phải truyền nhiều dòng, dùng delimiter duy nhất được tạo ngẫu nhiên và xác minh không trùng với dòng nội dung, hoặc truyền qua file có kiểm soát.
- Ở job nhận, xác thực lại kiểu, độ dài và miền giá trị; không tin output chỉ vì nó đến từ job trước.

### Artifact manifest

Manifest nên có schema phiên bản, giới hạn kích thước và trường rõ ràng. Với artifact quan trọng, liên kết manifest với digest của artifact và provenance được ký. Job nhận phải xác minh chữ ký, danh tính builder, source revision và policy trước khi dùng. Không để manifest do job không tin cậy quyết định runner, quyền hoặc môi trường triển khai.

### JSON và dữ liệu có cấu trúc

Parse JSON bằng parser chuẩn; kiểm tra schema và giới hạn. Không dùng `jq`/script theo cách ghép biểu thức từ chuỗi không tin cậy nếu có thể truyền tham số an toàn. Khi serialize trở lại, dùng serializer chuẩn để escape ký tự. Không dùng JSON payload như đoạn shell, YAML hoặc template chưa kiểm soát.

## 11. Những mẫu không an toàn và cách thay thế

| Mẫu rủi ro | Vì sao nguy hiểm | Cách xử lý |
|---|---|---|
| Nội suy `${{ github.head_ref }}` trực tiếp trong `run` | Giá trị có thể làm thay đổi cú pháp shell | Truyền qua `env`, quote biến và xác thực ref |
| `eval "$INPUT"` | Thực thi dữ liệu như mã lệnh | Parse theo schema và gọi chương trình với argv |
| `sh -c "$COMMAND_FROM_INPUT"` | Ghép dữ liệu thành lệnh tùy ý | Dùng script cố định, tham số tách biệt |
| `tool $PATH_FROM_PR` không quote | Word splitting và glob expansion | Quote biến, dùng `--`, kiểm tra canonical path |
| Kiểm tra `path.startswith(root)` | Có thể chấp nhận thư mục có prefix giống root | Dùng path-aware relative check và resolve symlink |
| Tách file path bằng newline | Tên file có thể chứa newline | Dùng NUL-separated output và parser phù hợp |
| Dùng branch name làm quyền deploy | Tên branch không chứng minh approval hoặc identity | Kiểm tra protected ref, identity, environment và provenance |
| Ghi title thô vào `$GITHUB_OUTPUT` | Newline có thể tạo output giả | Giới hạn/encode hoặc dùng delimiter an toàn |
| Chọn runner từ input tự do | Có thể chọn runner nội bộ/đặc quyền | Map enum allowlist sang label cố định |
| Dùng cache chung cho PR và release | Cache có thể bị đầu độc từ job không tin cậy | Tách trust domain và xác minh nguồn cache |
| Dùng tag artifact do người dùng gửi | Tag có thể bị ghi đè hoặc trỏ tới nội dung khác | Xác minh digest và provenance |
| Dùng title/label làm approval | Metadata có thể bị người gửi thay đổi | Dùng approval record và identity từ nền tảng |

## 12. Quy trình review thay đổi liên quan đến input

Mỗi thay đổi trigger, path filter, biểu thức, input hoặc cách dùng metadata nên có phần đánh giá bảo mật trong pull request. Người review có thể đi theo trình tự:

1. **Liệt kê nguồn:** xác định mọi trường metadata/input mới hoặc đã thay đổi, ai có thể kiểm soát và event nào mang chúng vào.
2. **Xác định sink:** tìm nơi giá trị được dùng: shell, Git, file path, environment file, log, JSON/YAML, cache key, artifact name, runner, matrix hoặc điều kiện deploy.
3. **Kiểm tra cách truyền:** xác nhận dữ liệu không bị ghép thành code, option hoặc path ngoài phạm vi.
4. **Kiểm tra xác thực:** xem kiểu, độ dài, allowlist, regex, canonicalization và xử lý giá trị thiếu/sai.
5. **Kiểm tra quyền:** xác định job có secret, token, runner hoặc network nào khi xử lý dữ liệu đó.
6. **Kiểm tra trường hợp biên:** quote, newline, Unicode, dấu gạch ngang, path traversal, symlink, payload lớn, danh sách rỗng và giá trị bất ngờ.
7. **Kiểm thử từ chối:** chứng minh input sai, ref sai, path ngoài root, runner label không hợp lệ và actor không có quyền đều bị chặn.
8. **Kiểm tra audit:** log phải cho biết nguồn, quyết định và lý do từ chối mà không ghi nội dung nhạy cảm.

Những file cần owner review thường gồm workflow, script CI, script deploy, parser metadata, policy, Dockerfile, action nội bộ và cấu hình runner. CODEOWNERS chỉ định reviewer; branch protection hoặc ruleset phải được cấu hình để bắt buộc approval.

## 13. Kiểm thử bảo mật cho metadata và path

Nên có bộ test đại diện cho các lớp đầu vào. Dữ liệu kiểm thử nên được tạo trong repository sandbox và chạy trên runner không có secret.

| Loại input | Ví dụ kiểm thử | Kết quả mong đợi |
|---|---|---|
| Branch name | Dấu nháy, ký tự shell, dấu gạch ngang đầu, tên gần giống `main` | Không thực thi shell; chỉ ref được allowlist mới qua gate |
| PR title/body | Newline, chuỗi giống command, Markdown/HTML, chuỗi rất dài | Không tạo lệnh, log giả hoặc output giả; giới hạn độ dài |
| Path | `../`, absolute path, drive path, UNC path, backslash | Bị từ chối nếu ra ngoài root hoặc sai định dạng |
| Symlink | File trong workspace trỏ ra ngoài workspace | Bị phát hiện hoặc thao tác bị giới hạn trong root |
| Filename | Dấu cách, tab, newline, tên bắt đầu bằng `-` | Được truyền nguyên vẹn như một đối số; không bị tách hoặc thành option |
| Workflow input | Enum sai, chuỗi rỗng, boolean giả dạng string, số ngoài miền | Bị từ chối theo schema |
| JSON payload | Thiếu field, field thừa, object lồng sâu, array quá lớn | Parser xử lý an toàn; schema và giới hạn được áp dụng |
| Runner selection | Label nội bộ hoặc label không tồn tại | Không chọn runner ngoài allowlist |
| Cache/artifact | Key collision, tag bị ghi đè, digest không khớp | Không dùng dữ liệu chưa xác minh cho release |
| Output file | Giá trị chứa newline hoặc delimiter giả | Không tạo biến/output bổ sung |

Ngoài test input, kiểm tra hành vi thực tế của runner: job từ fork không nhận secret; job đọc metadata không có quyền deploy; token OIDC sai repository/ref/audience bị hệ thống đích từ chối; path ngoài workspace không thể đọc/ghi; cache không tin cậy không được dùng làm đầu vào phát hành.

## 14. Logging, audit và ứng phó

Log cần đủ thông tin để giải thích quyết định của pipeline nhưng không trở thành một kênh thực thi hoặc rò rỉ dữ liệu. Ghi nhận:

- Loại event, repository ID, workflow run ID, commit SHA và danh tính đã được nền tảng xác thực.
- Tên trường metadata đã dùng và kết quả validation, ví dụ `branch_ref_valid=false` hoặc `input_target=staging` sau allowlist.
- Lý do từ chối, rule/policy version và job đã thực hiện quyết định.
- Digest artifact, provenance identity, runner identity và môi trường đích khi có phát hành.
- Approval record và kết quả deploy.

Tránh ghi raw title/body, payload đầy đủ, secret, token, URL có credential hoặc nội dung file nhạy cảm. Nếu cần điều tra, lưu dữ liệu gốc trong kho audit có kiểm soát truy cập và retention phù hợp, thay vì phát tán vào log build công khai.

Khi phát hiện metadata bị lợi dụng:

1. Dừng hoặc cô lập workflow/runner có khả năng thực thi dữ liệu không an toàn.
2. Thu hồi token hoặc secret có thể đã bị lộ; kiểm tra quyền OIDC và service identity.
3. Xác định event, actor, repository, commit, ref, input và job run liên quan.
4. Kiểm tra log, artifact, cache, output và file system để tìm dữ liệu bị chèn hoặc thay thế.
5. Chặn digest/artifact bị ảnh hưởng và xác minh các lần deploy trong khoảng thời gian liên quan.
6. Sửa code xử lý input, thêm test hồi quy và cập nhật policy để phát hiện mẫu tương tự.

Không chỉ đổi tên branch hoặc xóa pull request rồi coi sự cố đã kết thúc. Nếu dữ liệu đã làm thay đổi lệnh, ghi file, tạo artifact hoặc lấy credential, cần truy vết toàn bộ hành động phát sinh từ lần chạy đó.

## 15. Checklist và chỉ số kiểm soát

### Checklist cho mỗi workflow

- [ ] Nguồn của branch, path, title, label, input và payload đã được xác định.
- [ ] Metadata không được nội suy trực tiếp vào script hoặc command.
- [ ] Shell variable được quote; lệnh dùng argv và không dùng `eval`/`sh -c` với dữ liệu đầu vào.
- [ ] Path được chuẩn hóa, giải quyết symlink và giới hạn trong root được phép.
- [ ] File path có thể chứa newline được xử lý bằng delimiter an toàn như NUL.
- [ ] Input được kiểm tra schema, kiểu, độ dài, allowlist và số lượng phần tử.
- [ ] Branch/ref không được dùng như bằng chứng identity hoặc approval.
- [ ] Runner label, environment, role và resource được chọn từ policy cố định.
- [ ] Secret và token chỉ được cấp cho job cần thiết.
- [ ] Cache và artifact được phân vùng theo trust domain và xác minh digest/provenance.
- [ ] Output/environment file không thể bị chèn thêm record qua newline.
- [ ] Log không chứa raw metadata nguy hiểm hoặc secret.
- [ ] Có test cho input hợp lệ, input sai và trường hợp biên.

### Chỉ số nên theo dõi

- Tỷ lệ workflow dùng biến môi trường/argv an toàn thay vì nội suy metadata vào shell.
- Tỷ lệ input và payload được xác thực bằng schema hoặc allowlist.
- Số trường hợp path traversal, option injection hoặc log injection được phát hiện.
- Tỷ lệ job xử lý pull request không tin cậy chạy trên runner cô lập và không có secret.
- Tỷ lệ cache/artifact phát hành có nguồn gốc và digest được xác minh.
- Số workflow dùng input tự do để chọn runner, environment hoặc quyền truy cập.
- Thời gian xử lý và thu hồi credential khi phát hiện input bị lợi dụng.

Các chỉ số cần được kiểm chứng bằng cấu hình thực tế, test từ chối và log runner. Một workflow có thể không ghi nhận sự cố vì chưa bị thử thách; điều đó không chứng minh dữ liệu đầu vào đã được xử lý an toàn.

## 16. Câu hỏi tự đánh giá

1. Những trường metadata nào do contributor hoặc hệ thống bên ngoài kiểm soát và chúng đi tới những sink nào?
2. Có biểu thức `${{ ... }}` nào được nội suy trực tiếp vào `run`, command hoặc script không?
3. Nếu branch name hoặc title chứa dấu nháy, newline hay ký tự shell, job có vẫn xử lý nó như dữ liệu không?
4. Path có thể trỏ ra ngoài workspace qua `..`, absolute path, symlink hoặc khác biệt Windows/Linux không?
5. Danh sách file thay đổi có được đọc bằng delimiter an toàn khi tên file chứa newline không?
6. Input chọn môi trường hoặc runner có được giới hạn bằng allowlist và approval độc lập không?
7. Job từ fork có thể đọc secret, cache tin cậy hoặc truy cập mạng nội bộ không?
8. Output từ job trước có được xác thực lại trước khi dùng để tạo command, path hoặc quyết định deploy không?
9. Artifact và cache có được ràng buộc với digest, source revision và trust domain không?
10. Log có đủ bằng chứng để truy vết mà không ghi raw metadata nhạy cảm hoặc nội dung có thể bị runner diễn giải không?

Pipeline an toàn phải giữ được ranh giới giữa dữ liệu và lệnh, giữa metadata và danh tính, giữa điều kiện trigger và quyền thực thi. Khi branch name, path và metadata được xác thực theo đúng mục đích, truyền như dữ liệu và xử lý trong job có quyền tối thiểu, một pull request hoặc input bên ngoài sẽ khó biến thành đường thực thi lệnh hay đường đi tới secret và production.
