# Quoting, phân cách đối số và nguy cơ coi dữ liệu là tùy chọn lệnh

Trong `DEVSECOPS_PIPELINE_SECURITY`, dữ liệu đầu vào từ pull request, webhook, branch, tag, commit message hoặc thao tác dispatch có thể đi qua nhiều lớp phân tích trước khi tới chương trình được gọi trên runner. Nếu dữ liệu bị ghép vào chuỗi lệnh, shell có thể diễn giải một phần nội dung thành cú pháp thực thi. Ngay cả khi đã quote đúng để giữ dữ liệu thành một đối số, chương trình đích vẫn có thể hiểu giá trị bắt đầu bằng dấu `-` là một tùy chọn lệnh. Hai vấn đề này cần được phân biệt và xử lý ở đúng lớp.

**Quoting** giữ nguyên ranh giới của giá trị khi shell phân tích lệnh. **Phân cách đối số** bảo đảm mỗi giá trị được truyền như một đối số riêng. **Option injection** xảy ra khi chương trình nhận một giá trị dữ liệu nhưng diễn giải nó như một tùy chọn điều khiển. Một pipeline an toàn phải bảo vệ cả ba lớp, đồng thời xác thực dữ liệu theo mục đích sử dụng.

## 1. Dữ liệu đi qua nhiều lớp phân tích

Một giá trị đầu vào trong pipeline có thể được xử lý qua nhiều bộ phân tích liên tiếp. Ví dụ, tiêu đề pull request được đặt trong một trường YAML, được nền tảng CI thay thế biểu thức, được đưa vào shell và cuối cùng được phân tích bởi CLI. Mỗi lớp có quy tắc quoting riêng.

| Lớp | Vai trò | Rủi ro nếu hiểu nhầm |
|---|---|---|
| YAML/JSON hoặc DSL pipeline | Phân tích cấu trúc workflow, chuỗi, danh sách và biến | Quote YAML chỉ giúp giữ đúng giá trị trong cấu hình; nó không tự bảo vệ khi giá trị được dùng làm lệnh shell. |
| Template/expression của CI | Thay thế context, input hoặc output trước khi job chạy | Dữ liệu không tin cậy được chèn trực tiếp vào phần mã script có thể thay đổi cú pháp của script. |
| Shell | Phân tích command, quote, biến, glob, redirect, substitution và toán tử | Nội suy chuỗi không an toàn có thể tạo thêm lệnh, redirect hoặc thay đổi số lượng đối số. |
| Bộ phân tích đối số của chương trình | Diễn giải `argv` thành option và positional argument | Một giá trị hợp lệ về mặt shell vẫn có thể bị coi là `--delete`, `-o` hoặc một option khác. |
| Logic của chương trình | Xử lý đường dẫn, tên branch, tên file, query hoặc tham số | Dữ liệu có thể vượt phạm vi dự kiến, trỏ tới tài nguyên sai hoặc kích hoạt hành vi ngoài hợp đồng đầu vào. |

Không có một cặp dấu nháy nào bảo vệ đồng thời tất cả các lớp. Cần xác định chính xác dữ liệu được thay thế ở đâu, shell nào thực thi script và chương trình đích phân tích đối số theo quy tắc nào.

### YAML quoting không phải shell quoting

YAML có thể dùng dấu nháy đơn, nháy kép hoặc block scalar để biểu diễn chuỗi. Những dấu nháy đó phục vụ parser YAML. Sau khi bộ điều phối đọc cấu hình, phần giá trị được truyền tiếp có thể trở thành biến môi trường hoặc nội dung script. Shell sẽ áp dụng quy tắc của nó ở thời điểm chạy.

Ví dụ cấu hình:

```yaml
steps:
  - name: Validate request
    run: |
      ./ci/validate.sh "${{ event.title }}"
```

Trong ví dụ này, nếu nền tảng thay `${{ event.title }}` trực tiếp vào nội dung `run` trước khi shell phân tích, dấu nháy kép trong script không đủ bảo vệ. Một tiêu đề có ký tự đóng quote và cú pháp shell có thể làm thay đổi mã lệnh được phân tích. Việc bọc toàn bộ giá trị YAML bằng dấu nháy kép cũng không giải quyết vấn đề vì rủi ro xảy ra ở lớp template và shell sau đó.

## 2. Phân biệt command injection và option injection

Hai dạng lỗi thường bị nhầm lẫn:

| Dạng | Điều xảy ra | Ví dụ khái niệm | Kiểm soát chính |
|---|---|---|---|
| Command injection | Dữ liệu làm thay đổi cú pháp shell hoặc tạo lệnh ngoài dự kiến | Giá trị có dấu nháy, dấu chấm phẩy hoặc command substitution được ghép vào script | Không chèn dữ liệu vào mã script; truyền qua biến môi trường hoặc đối số riêng; tránh `eval` và shell trung gian. |
| Option injection | Giá trị vẫn là một đối số nhưng CLI diễn giải nó như option | Tên file hoặc branch bắt đầu bằng `--config`, `-o` hoặc `--output=...` | Dùng `--` nếu CLI hỗ trợ, dùng option-value có ranh giới rõ, xác thực đầu vào và chọn API không dùng shell. |

Quoting đúng thường ngăn shell tách một chuỗi thành nhiều đối số hoặc mở rộng wildcard, nhưng không thay đổi nội dung của đối số. Nếu giá trị là `--help`, chương trình vẫn nhận đúng chuỗi `--help` và có thể hiểu đó là tùy chọn. Vì vậy, quote là cần thiết nhưng chưa đủ.

Ví dụ: câu lệnh `tool "$INPUT"` có thể truyền chính xác một đối số. Tuy nhiên, nếu `INPUT` bắt đầu bằng `--config`, CLI có thể diễn giải nó như một option. Nếu `tool` hỗ trợ dấu phân cách kết thúc option, dùng `tool -- "$INPUT"` khi giá trị là positional argument. Nếu giá trị là tham số của một option cụ thể, dùng cú pháp option-value được CLI hỗ trợ, ví dụ `tool --label "$INPUT"`, và xác minh parser không diễn giải giá trị đó thành option khác.

`--` chỉ có tác dụng nếu chương trình đích hỗ trợ quy ước này và đặt nó ở vị trí đúng. Không giả định mọi executable, subcommand hoặc nền tảng đều hiểu `--`. Nếu CLI không hỗ trợ, hãy dùng API/thư viện, tham số có tên, allowlist hoặc wrapper được thiết kế để nhận dữ liệu an toàn.

## 3. Truyền dữ liệu như dữ liệu, không tạo lại mã lệnh

Nguyên tắc quan trọng nhất là giữ mã lệnh cố định và truyền đầu vào qua kênh dữ liệu. Không nối chuỗi do người dùng kiểm soát vào script rồi yêu cầu shell phân tích lại.

### Không nội suy trực tiếp context vào script

Mẫu nguy hiểm thường gặp trong workflow:

```yaml
steps:
  - name: Unsafe validation
    run: |
      ./ci/validate-title.sh "${{ event.pull_request.title }}"
```

Giá trị được thay vào nội dung script trước khi shell chạy. Nếu giá trị chứa cú pháp đóng quote hoặc toán tử shell, nội dung script có thể thay đổi. Cách sửa là đưa giá trị vào môi trường của step rồi đọc biến như dữ liệu trong script. Ví dụ dưới đây dùng cú pháp biểu thức minh họa; tên context cần thay theo nền tảng.

```yaml
steps:
  - name: Validate title
    env:
      PR_TITLE: "${{ event.pull_request.title }}"
    run: |
      ./ci/validate-title.sh "$PR_TITLE"
```

Ở ví dụ này, giá trị không được chèn vào phần mã lệnh shell. Shell mở rộng biến trong dấu nháy kép thành một đối số; nội dung bên trong biến không được phân tích lại như cú pháp shell. Tuy vậy, vẫn cần xử lý option injection ở CLI và xác thực quy tắc nghiệp vụ của tiêu đề.

### Tránh `eval` và shell lồng nhau

`eval` yêu cầu shell phân tích lại một chuỗi như mã lệnh. Nếu chuỗi chứa dữ liệu đầu vào, ranh giới dữ liệu/mã đã bị phá vỡ. Tương tự, tạo một chuỗi command rồi chuyển cho `sh -c`, `bash -c` hoặc PowerShell `-Command` có thể tạo lại rủi ro injection.

Không nên làm như sau:

```bash
command_text="validator --title '$PR_TITLE'"
eval "$command_text"
```

Hãy gọi executable cố định và truyền đối số riêng:

```bash
validator --title "$PR_TITLE"
```

Nếu cần lựa chọn giữa nhiều thao tác, dùng cấu trúc điều kiện và allowlist trong mã. Không xây dựng tên lệnh tùy ý từ đầu vào rồi thực thi.

## 4. Quoting và phân cách đối số trong Bash/POSIX shell

Trong shell kiểu POSIX, dấu nháy kép quanh biến thường giữ giá trị thành một đối số và ngăn word splitting cùng pathname expansion. Dấu nháy đơn giữ nguyên nội dung literal, nhưng không thể trực tiếp chứa dấu nháy đơn mà không có cách biểu diễn phù hợp. Cách quan trọng nhất khi truyền biến là quote đúng vị trí.

| Cách viết | Hành vi | Đánh giá |
|---|---|---|
| `tool "$VALUE"` | Truyền giá trị như một đối số duy nhất | Thường là lựa chọn đúng cho một tham số dữ liệu. |
| `tool $VALUE` | Shell có thể tách từ và mở rộng wildcard | Không an toàn cho dữ liệu tùy ý. |
| `tool "$@"` | Giữ từng đối số ban đầu khi forward | Dùng để chuyển tiếp danh sách đối số trong script. |
| `tool "$*"` | Ghép các đối số thành một chuỗi duy nhất trong ngữ cảnh quote | Làm mất ranh giới đối số ban đầu. |
| `eval "tool $VALUE"` | Phân tích lại nội dung như mã shell | Tránh dùng với dữ liệu đầu vào. |

### Dùng `--` để kết thúc option khi CLI hỗ trợ

Đối với positional argument như tên file, `--` thường báo cho CLI rằng các đối số tiếp theo không còn là option. Ví dụ với `grep`:

```bash
pattern="$1"
file_path="$2"

grep -F -- "$pattern" "$file_path"
```

Ở đây `--` giúp `grep` không hiểu pattern bắt đầu bằng dấu `-` là option. Các giá trị vẫn được quote để mỗi giá trị giữ nguyên một đối số. Cần xác nhận CLI cụ thể hỗ trợ `--` và vị trí của nó đúng với cú pháp chương trình.

Với một chương trình nhận option có tên, dùng cách truyền giá trị theo hợp đồng của chương trình:

```bash
label="$1"
input_file="$2"

validator --label "$label" --input "$input_file"
```

Nếu parser có hỗ trợ cú pháp `--name=value`, có thể dùng `--label="$label"` để giá trị nằm cùng một token với tên option. Tuy nhiên, điều này vẫn phụ thuộc parser và không thay thế kiểm tra giá trị. Đọc tài liệu CLI, thử với đầu vào bắt đầu bằng dấu gạch ngang và xác minh chương trình nhận đúng giá trị.

### Dùng mảng để giữ ranh giới đối số

Khi cần xây dựng danh sách tham số động trong Bash, dùng array thay vì nối chuỗi:

```bash
args=(--format json --strict)

if [[ "$MODE" == "report" ]]; then
  args+=(--report)
fi

args+=(-- "$INPUT_PATH")
validator "${args[@]}"
```

`"${args[@]}"` mở rộng từng phần tử thành một đối số riêng. Một chuỗi chứa dấu cách hoặc ký tự wildcard vẫn nằm trong phần tử ban đầu. Dùng `${args[*]}` hoặc mở rộng mảng không quote có thể làm mất ranh giới. Lưu ý rằng `--` trong ví dụ chỉ phù hợp nếu `validator` hỗ trợ dấu kết thúc option.

### Forward đối số trong script

Nếu script wrapper nhận các đối số từ caller và chuyển tiếp chúng, dùng `"$@"`:

```bash
#!/usr/bin/env bash
set -euo pipefail

exec trusted-tool "$@"
```

Không dùng `eval`, `"$*"` hoặc `$@` không quote để chuyển tiếp. Nếu wrapper cần thêm option cố định, đặt chúng riêng và xác định rõ vị trí `--` theo cú pháp của chương trình.

## 5. Option injection và tên bắt đầu bằng dấu gạch ngang

Một file có tên `--output=/tmp/result` vẫn là tên file hợp lệ trên nhiều hệ thống. Nếu gọi `tool "$FILE"` mà không có dấu phân cách option, chương trình có thể hiểu giá trị đó là option. Tương tự, branch name, tên package, query hoặc giá trị do người dùng nhập có thể trùng với option hợp lệ.

Các biện pháp:

1. Đưa positional argument sau `--` khi CLI hỗ trợ.
2. Với option có giá trị, dùng cú pháp option-value chính thức của CLI và giữ giá trị trong cùng ranh giới đối số khi parser yêu cầu.
3. Xác thực dữ liệu theo định dạng nghiệp vụ. Ví dụ, tên branch có thể được kiểm tra theo quy tắc Git ref; tên environment có thể chỉ được chọn từ allowlist.
4. Với đường dẫn, ưu tiên API nhận đường dẫn literal hoặc chế độ `--literal-path` nếu công cụ cung cấp; kiểm tra đường dẫn nằm trong workspace hoặc thư mục cho phép.
5. Không giả định `--` giải quyết mọi vấn đề. Nó không ngăn path traversal, symlink, wildcard do chương trình tự xử lý hoặc logic nguy hiểm trong chính CLI.
6. Nếu chương trình không có cách truyền dữ liệu an toàn, dùng thư viện/API phù hợp hoặc viết wrapper nhỏ có kiểm thử và hợp đồng đầu vào rõ ràng.

Ví dụ với Git, tên ref nên được xác thực bằng công cụ kiểm tra ref trước khi dùng trong lệnh khác. Việc quote chuỗi branch không chứng minh chuỗi đó là ref hợp lệ, và việc thêm `--` không thay thế validation của Git.

## 6. PowerShell và chương trình native trên Windows

PowerShell có quy tắc quoting và gọi executable khác Bash. Dấu nháy kép và đơn có ý nghĩa riêng trong PowerShell; toán tử gọi `&` có thể thực thi đường dẫn executable được xác định; array có thể giữ danh sách đối số. Tuy nhiên, cách PowerShell chuyển đối số tới chương trình native còn phụ thuộc phiên bản PowerShell và cơ chế parsing của executable.

Ví dụ gọi chương trình native với executable cố định và các đối số riêng:

```powershell
$exe = 'C:\Tools\validator.exe'
$label = $env:PR_TITLE
$inputPath = $env:INPUT_PATH

$arguments = @('--label', $label, '--input', $inputPath)
& $exe @arguments

if ($LASTEXITCODE -ne 0) {
    throw "validator failed with exit code $LASTEXITCODE"
}
```

Mảng `$arguments` giữ các giá trị tách biệt ở phía PowerShell. Nhưng executable native vẫn có parser riêng, nên cần xác minh cách nó hiểu dấu cách, dấu nháy và giá trị bắt đầu bằng `-`. Nếu CLI hỗ trợ `--`, đặt dấu phân cách đúng vị trí theo tài liệu của nó. Đừng giả định mọi chương trình Windows đều xử lý option giống nhau.

Một số lưu ý khi viết PowerShell cho pipeline:

- Dùng executable cố định và toán tử gọi `&`; tránh tạo chuỗi command rồi dùng `Invoke-Expression`.
- Dùng array để xây dựng đối số và truyền bằng splatting (`@arguments`) khi phù hợp.
- Dùng `-LiteralPath` cho cmdlet hỗ trợ để tránh wildcard expansion không mong muốn trong đường dẫn.
- Kiểm tra `$LASTEXITCODE` sau khi gọi executable native; `$?` phản ánh trạng thái lệnh PowerShell gần nhất và không thay thế mọi trường hợp kiểm tra exit code native.
- Dùng `ValidateSet`, kiểu dữ liệu hoặc allowlist cho các giá trị có miền hợp lệ rõ ràng.
- Kiểm thử với chuỗi chứa dấu cách, dấu nháy, Unicode, ký tự wildcard và dấu gạch ngang đầu chuỗi.

Không dùng `Invoke-Expression` với dữ liệu từ pull request hoặc webhook. Nó yêu cầu PowerShell phân tích một chuỗi thành mã và tạo lại nguy cơ command injection.

## 7. Đưa dữ liệu không tin cậy vào workflow CI an toàn

Các nền tảng CI thường cung cấp context và expression để lấy tiêu đề pull request, commit message, branch name hoặc dispatch input. Cần kiểm tra cách nền tảng đánh giá expression và thời điểm thay thế nó.

Mẫu tổng quát an toàn hơn:

```yaml
steps:
  - name: Process user input
    env:
      USER_VALUE: "${{ event.input }}"
    run: |
      ./ci/process-input.sh "$USER_VALUE"
```

Trong mẫu này, expression được đưa vào một biến môi trường của step thay vì chèn vào phần mã script. Shell script nhận giá trị dưới dạng một đối số đã quote. Cần tiếp tục kiểm soát option injection ở chương trình đích và không cấp secret hoặc quyền ghi cho job chỉ xử lý dữ liệu không tin cậy.

Nếu đầu vào cần được truyền qua file, hãy ghi theo cơ chế an toàn của nền tảng và đọc file như dữ liệu. Tránh tạo script tạm bằng cách nối nội dung người dùng vào file mã. Khi dùng output giữa các job, kiểm tra nguồn tạo, run ID, schema và quyền ghi; output do job không tin cậy tạo không tự trở thành dữ liệu được tin cậy.

Đối với webhook, xác minh chữ ký và nguồn sự kiện trước khi sử dụng dữ liệu để kích hoạt hành động. Chữ ký xác nhận nguồn theo cơ chế tích hợp nhưng không biến mọi trường trong payload thành lệnh an toàn; vẫn phải xác thực cấu trúc, kích thước, kiểu và giá trị từng trường.

## 8. Xác thực đầu vào theo mục đích sử dụng

Quoting và phân cách đối số bảo vệ ranh giới truyền dữ liệu; validation quyết định dữ liệu đó có hợp lệ trong nghiệp vụ hay không. Cần xác định miền giá trị cho từng loại input.

| Loại dữ liệu | Kiểm tra nên áp dụng | Tránh |
|---|---|---|
| Branch/tag/ref | Kiểm tra cú pháp ref và chính sách nhánh/tag được phép | Ghép chuỗi tùy ý vào lệnh Git hoặc biểu thức điều kiện. |
| Tên environment | Allowlist như `dev`, `staging`, `production`; xác minh người yêu cầu có quyền | Dùng input trực tiếp để chọn role hoặc tài khoản cloud. |
| Đường dẫn file | Giới hạn trong thư mục dự kiến, xử lý canonical path và symlink theo chính sách | Tin rằng quote hoặc `--` ngăn path traversal. |
| Tên package/image | Kiểm tra registry, namespace, repository và digest/tag theo policy | Cho phép input tùy ý chọn registry hoặc image có quyền triển khai. |
| Số lượng/thời gian | Parse kiểu số, giới hạn min/max và đơn vị | Truyền chuỗi vào tham số có thể kích hoạt cú pháp hoặc giá trị ngoài phạm vi. |
| Tên job/target | Chọn từ danh sách định trước và kiểm tra quyền | Dùng input để tạo tên tài nguyên hoặc target bất kỳ. |
| Nội dung text/query | Giới hạn kích thước, encoding và hợp đồng nghiệp vụ; truyền qua đối số hoặc stdin | Nội suy trực tiếp vào script hoặc option không được kiểm soát. |

Không nên “sanitize” bằng cách xóa một vài ký tự nguy hiểm rồi tiếp tục sử dụng chuỗi như cũ. Cách đó dễ bỏ sót cú pháp và có thể thay đổi ý nghĩa dữ liệu. Hãy xác định định dạng cho phép, từ chối giá trị ngoài hợp đồng hoặc ánh xạ input sang một giá trị nội bộ đã được kiểm soát.

## 9. Truyền qua stdin hoặc file khi dữ liệu không phù hợp làm đối số

Một số dữ liệu dài, nhiều dòng hoặc có ký tự đặc biệt nên được truyền qua stdin hoặc file thay vì command-line argument. Cách này giúp tránh một số vấn đề quoting và giới hạn độ dài đối số, nhưng không loại bỏ yêu cầu xác thực nội dung.

Ví dụ Bash:

```bash
printf '%s' "$USER_VALUE" | trusted-parser --input -
```

Ví dụ PowerShell:

```powershell
$env:USER_VALUE | & 'C:\Tools\trusted-parser.exe' '--input' '-'
if ($LASTEXITCODE -ne 0) {
    throw "trusted-parser failed"
}
```

Chỉ dùng `-` làm ký hiệu stdin nếu chương trình hỗ trợ. Nếu dùng file tạm, tạo file trong thư mục riêng của job, giới hạn quyền truy cập, tránh tên file do người dùng quyết định và xóa sau khi hoàn tất. Chương trình nhận stdin vẫn có thể hiểu nội dung là biểu thức, truy vấn hoặc cấu hình; cần dùng parser an toàn và giới hạn chức năng tương ứng.

## 10. Ví dụ end-to-end: kiểm tra tiêu đề pull request

Giả sử workflow cần kiểm tra tiêu đề pull request và lưu kết quả. Một thiết kế tốt giữ workflow script cố định, truyền tiêu đề qua môi trường, dùng đối số riêng và không cho phép giá trị trở thành option.

Workflow minh họa:

```yaml
steps:
  - name: Validate pull request title
    env:
      PR_TITLE: "${{ event.pull_request.title }}"
    run: |
      ./ci/validate-title.sh "$PR_TITLE"
```

Script Bash minh họa:

```bash
#!/usr/bin/env bash
set -euo pipefail

title="${1:?title is required}"

if [[ ${#title} -gt 200 ]]; then
  echo "title is too long" >&2
  exit 2
fi

if ! [[ "$title" =~ ^[A-Za-z0-9[:space:][:punct:]]+$ ]]; then
  echo "title contains unsupported characters" >&2
  exit 2
fi

exec title-checker --title "$title"
```

Trong ví dụ, script kiểm tra độ dài và miền ký tự theo một quy tắc minh họa. Nếu `title-checker` có parser hỗ trợ option-value rõ ràng, `--title "$title"` giữ tên option và giá trị ở hai đối số; nếu parser có thể hiểu giá trị bắt đầu bằng dấu gạch ngang như option mới, cần dùng cú pháp `--title=value` hoặc cơ chế kết thúc option theo tài liệu CLI. Nếu tiêu đề cần cho phép mọi ký tự Unicode, thay regex bằng validation phù hợp với quy tắc nghiệp vụ thay vì loại bỏ ký tự tùy tiện.

Ví dụ này cũng cần chạy trên runner cách ly, với quyền chỉ đọc và không có secret phát hành. Một script được quote đúng vẫn có thể có lỗ hổng logic hoặc CLI nguy hiểm; truyền dữ liệu an toàn không thay thế phân quyền và isolation.

## 11. Kiểm thử quoting và option parsing

Kiểm thử nên xác nhận không chỉ script chạy thành công mà còn số lượng và nội dung đối số được chương trình nhận. Có thể dùng một chương trình stub trong môi trường thử nghiệm để ghi lại từng argument riêng biệt, sau đó đối chiếu với đầu vào mong đợi.

| Đầu vào thử | Lỗi cần phát hiện | Kết quả mong đợi |
|---|---|---|
| `value with spaces` | Word splitting | Chương trình nhận một đối số duy nhất nếu hợp đồng yêu cầu một giá trị. |
| `*` hoặc `file?.txt` | Pathname expansion | Ký tự wildcard được truyền nguyên vẹn khi dữ liệu cần literal. |
| `--help` hoặc `-o` | Option injection | Giá trị được xử lý như dữ liệu/positional argument theo hợp đồng, không kích hoạt option ngoài ý muốn. |
| Dấu nháy đơn và kép | Thay đổi ranh giới quote | Script không phát sinh lệnh hoặc thay đổi số đối số. |
| Dấu chấm phẩy, `$()` hoặc backtick | Command substitution/operator injection | Nội dung được truyền nguyên vẹn như dữ liệu, không được thực thi. |
| Dấu gạch chéo và `../` | Path traversal | Đường dẫn ngoài thư mục cho phép bị từ chối. |
| Chuỗi Unicode và nhiều dòng | Encoding và xử lý newline | Dữ liệu được giữ đúng encoding và không phá cấu trúc giao thức. |
| Chuỗi rỗng | Thiếu giá trị hoặc mất đối số | Chương trình phân biệt rõ chuỗi rỗng với tham số không được cung cấp. |
| Giá trị rất dài | Giới hạn môi trường/argv | Bị giới hạn theo policy hoặc chuyển qua stdin/file an toàn. |

Đối với CI, thử cả giá trị được truyền qua expression, environment variable, output giữa job và file artifact. Xác minh rằng dữ liệu không xuất hiện trong log dưới dạng secret hoặc bị ghi vào file có quyền truy cập rộng. Kiểm thử option injection phải dùng đúng CLI và phiên bản được triển khai, bởi parser khác nhau có thể xử lý `--` hoặc option-value khác nhau.

## 12. Checklist review

- [ ] Xác định mọi nguồn input có thể do người dùng hoặc hệ thống bên ngoài kiểm soát.
- [ ] Phân biệt YAML quoting, template expansion, shell quoting và CLI option parsing.
- [ ] Không nội suy trực tiếp dữ liệu không tin cậy vào phần mã script của workflow.
- [ ] Không dùng `eval`, `Invoke-Expression` hoặc shell lồng nhau với dữ liệu đầu vào.
- [ ] Quote biến shell và giữ ranh giới từng đối số; dùng array và `"$@"` khi phù hợp.
- [ ] Dùng `--` chỉ khi CLI hỗ trợ và đặt đúng vị trí; kiểm tra option injection riêng.
- [ ] Xác thực branch/ref, environment, đường dẫn, package và target theo allowlist hoặc hợp đồng rõ ràng.
- [ ] Dùng API/thư viện hoặc stdin/file an toàn khi dữ liệu dài hoặc phức tạp.
- [ ] Kiểm tra exit code của executable native và phân biệt lỗi thực thi với lỗi nghiệp vụ.
- [ ] Job xử lý input không tin cậy chạy với quyền tối thiểu, runner cách ly và không có secret phát hành.
- [ ] Kiểm thử đầu vào có dấu cách, wildcard, dấu nháy, ký tự shell, dấu gạch ngang, Unicode và chuỗi rỗng.
- [ ] Log, output và artifact không làm lộ dữ liệu nhạy cảm hoặc trở thành nguồn lệnh cho job đặc quyền.

Quoting đúng giữ dữ liệu ở đúng ranh giới khi truyền qua shell; phân cách đối số giữ từng giá trị riêng; validation giới hạn dữ liệu theo hợp đồng; và xử lý option injection ngăn CLI hiểu dữ liệu như lệnh điều khiển. Kết hợp các lớp này với quyền tối thiểu và runner cách ly giúp pipeline xử lý input bên ngoài mà không biến input thành hành vi thực thi ngoài dự kiến.
