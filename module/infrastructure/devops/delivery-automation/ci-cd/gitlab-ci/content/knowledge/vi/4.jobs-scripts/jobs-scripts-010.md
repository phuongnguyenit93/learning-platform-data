# Khác biệt giữa shell Linux, PowerShell và công cụ có sẵn

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Một job GitLab CI thực thi các lệnh trong `before_script` và `script` thông qua shell do runner cung cấp. Vì vậy, cùng một câu lệnh có thể chạy được trên runner Linux nhưng thất bại trên runner Windows, hoặc ngược lại. Kết quả còn phụ thuộc công cụ nào đã được cài trong máy runner hay container image.

Bài học này giúp người học chọn đúng shell, viết script tương thích với môi trường thực thi và kiểm tra các công cụ cần thiết trước khi chạy pipeline. Sau bài học, người học có thể:

- Phân biệt Bash/POSIX shell với PowerShell và nhận biết shell nào đang chạy job.
- Giải thích vai trò của hệ điều hành, executor, runner shell và container image.
- Viết các lệnh cơ bản để đọc biến môi trường, duyệt file, kiểm tra công cụ và xử lý mã thoát.
- Nhận diện khác biệt về cú pháp, dấu nháy, đường dẫn, pipeline và cách xử lý lỗi.
- Dùng `command -v`, `Get-Command` và lệnh phiên bản để xác minh công cụ có sẵn.
- Tổ chức job riêng cho Linux và Windows khi dự án cần build hoặc kiểm thử đa nền tảng.

## 1. Shell nào thực thi lệnh trong job?

GitLab đọc `.gitlab-ci.yml` để xác định job và các lệnh cần chạy. GitLab Runner nhận job, chuẩn bị môi trường rồi thực thi lệnh bằng shell được cấu hình cho runner. Shell là chương trình thông dịch lệnh và cũng quy định cú pháp của script.

Các môi trường phổ biến gồm:

| Môi trường | Shell thường gặp | Đặc điểm |
| --- | --- | --- |
| Linux runner | Bash hoặc POSIX `sh` | Dùng cú pháp Unix, biến môi trường dạng `$NAME`, công cụ như `grep`, `sed`, `awk`, `find`. |
| Windows runner | PowerShell (`pwsh` hoặc `powershell`) | Dùng cmdlet, biến dạng `$name`, biến môi trường dạng `$env:NAME`, đường dẫn thường có dấu `\`. |
| Windows Command Prompt | `cmd.exe` | Dùng cú pháp batch như `%NAME%`, `if`, `for` và các lệnh như `dir`, `copy`. |

PowerShell cũng có thể chạy trên Linux và macOS. Ngược lại, Windows có thể cài Git Bash hoặc các shell Unix khác. Do đó, tên hệ điều hành và tên shell có liên quan nhưng không đồng nghĩa. Một runner Linux có thể dùng `pwsh` nếu đã cài PowerShell và được cấu hình như vậy; một runner Windows có thể dùng PowerShell hoặc `cmd.exe` tùy cấu hình.

Trong GitLab Runner, shell thường được chọn ở cấu hình runner, ví dụ `bash`, `sh`, `pwsh` hoặc `powershell`. File `.gitlab-ci.yml` không có trường `shell` chung để đổi shell tùy ý cho từng lệnh. Nếu cần shell khác, runner phải hỗ trợ và được cấu hình phù hợp; job cũng cần được định tuyến đến runner đó.

## 2. Executor, image và công cụ được cài đặt

Executor quyết định cách runner chuẩn bị môi trường chạy job. Hai trường hợp thường gặp:

- **Shell executor:** lệnh chạy trực tiếp trên máy cài GitLab Runner. Job sử dụng công cụ, biến môi trường, quyền truy cập và cấu hình của máy đó. Khóa `image` trong job không tạo container cho Shell executor.
- **Docker executor:** runner tạo container từ image được chọn trong `.gitlab-ci.yml` hoặc cấu hình runner. Công cụ có sẵn phụ thuộc nội dung image. Image Linux nhẹ có thể chỉ có BusyBox `sh`; không thể mặc định Bash, `curl`, `git`, `python` hoặc `jq` đều đã được cài.

Ví dụ:

```yaml
linux_check:
  stage: test
  image: node:22-bookworm-slim
  script:
    - bash --version
    - node --version
    - npm --version
```

Job này yêu cầu runner có executor hỗ trợ image và image có các chương trình tương ứng. Nếu đổi image sang Alpine, shell mặc định thường là BusyBox `sh`; muốn dùng cú pháp riêng của Bash, cần chọn image có Bash hoặc cài Bash trước khi gọi.

Job Windows có thể dùng Windows Shell executor với PowerShell đã cài trên máy runner:

```yaml
windows_check:
  stage: test
  tags:
    - windows
    - pwsh
  script:
    - $PSVersionTable.PSVersion
    - Get-Command git, node, npm
```

Hai tag ở ví dụ là nhãn do quản trị viên gán cho runner. Runner phải có đủ tất cả tag mà job yêu cầu mới có thể nhận job. Tag chỉ chọn runner phù hợp; tag không cài PowerShell, Node.js hoặc công cụ nào khác.

Nếu dùng Docker executor trên Windows, runner cần được cấu hình để chạy Windows container và image phải tương thích với host. Không thể lấy một image Linux rồi mong job thực thi như Windows chỉ bằng cách thêm tag `windows`.

## 3. So sánh cú pháp và cách làm việc

Các lệnh có cùng mục đích có thể khác tên và cách truyền tham số giữa Bash và PowerShell:

| Mục đích | Bash / POSIX shell | PowerShell |
| --- | --- | --- |
| Đọc biến môi trường | `echo "$CI_PROJECT_DIR"` | `Write-Output $env:CI_PROJECT_DIR` |
| Gán biến cho tiến trình con | `export APP_ENV=test` | `$env:APP_ENV = 'test'` |
| Liệt kê file | `ls -la` | `Get-ChildItem -Force` |
| Tìm chuỗi trong file | `grep -n 'ERROR' app.log` | `Select-String -Path app.log -Pattern 'ERROR'` |
| Tạo thư mục | `mkdir -p dist` | `New-Item -ItemType Directory -Force -Path dist` |
| Sao chép file | `cp source.txt dist/` | `Copy-Item source.txt dist/` |
| Xóa thư mục | `rm -rf dist` | `Remove-Item dist -Recurse -Force` |
| Tìm chương trình | `command -v git` | `Get-Command git` |
| In thư mục hiện tại | `pwd` | `Get-Location` |

Trong PowerShell, một số lệnh quen thuộc như `ls`, `cp`, `rm` có thể tồn tại dưới dạng alias, nhưng chúng ánh xạ tới cmdlet PowerShell và không nhất thiết hỗ trợ mọi tham số của lệnh Unix cùng tên. Ví dụ `rm -rf` là cú pháp của Unix; trong PowerShell hãy dùng `Remove-Item -Recurse -Force`.

Đường dẫn nên được tạo từ biến do GitLab cung cấp thay vì hard-code thư mục máy cụ thể. `CI_PROJECT_DIR` chứa đường dẫn thư mục làm việc của repository trên runner:

```bash
# Bash
project_dir="$CI_PROJECT_DIR"
output_dir="$project_dir/dist"
mkdir -p "$output_dir"
```

```powershell
# PowerShell
$projectDir = $env:CI_PROJECT_DIR
$outputDir = Join-Path $projectDir 'dist'
New-Item -ItemType Directory -Force -Path $outputDir | Out-Null
```

Trong `.gitlab-ci.yml`, đường dẫn artifact thường nên khai báo tương đối với thư mục dự án và dùng cùng tên trên các hệ điều hành, ví dụ `dist/`. Khi script cần đường dẫn tuyệt đối, dùng `CI_PROJECT_DIR`, `Join-Path` hoặc cơ chế tương đương của shell.

## 4. Biến, dấu nháy và dữ liệu truyền qua pipeline

Trong Bash, `$NAME` được mở rộng thành giá trị biến. Dấu nháy đơn giữ nguyên nội dung bên trong; dấu nháy kép vẫn cho phép mở rộng biến và command substitution:

```bash
APP_ENV='test'
echo '$APP_ENV'   # In nguyên văn $APP_ENV
echo "$APP_ENV"  # In test
```

PowerShell cũng dùng dấu nháy đơn để giữ chuỗi nguyên văn và dấu nháy kép để mở rộng biến:

```powershell
$appEnv = 'test'
Write-Output '$appEnv'   # In nguyên văn $appEnv
Write-Output "$appEnv"  # In test
```

Tuy cùng có `$`, biến môi trường được truy cập khác nhau:

```bash
export APP_ENV='test'
echo "$APP_ENV"
```

```powershell
$env:APP_ENV = 'test'
Write-Output $env:APP_ENV
```

Không viết `export APP_ENV=test` trong PowerShell hoặc `$env:APP_ENV = 'test'` trong Bash. Cần phân biệt biến shell với biến môi trường: biến được export trong Bash hoặc được gán qua `$env:` trong PowerShell mới được truyền cho các tiến trình con theo cách thông thường.

YAML cũng có quy tắc dấu nháy riêng. Dùng block scalar `|` khi cần viết nhiều dòng lệnh, đặc biệt với script PowerShell có nhiều câu lệnh:

```yaml
windows_check:
  tags:
    - windows
    - pwsh
  script:
    - |
      $ErrorActionPreference = 'Stop'
      Write-Output "Project: $env:CI_PROJECT_PATH"
      Get-ChildItem -Force
```

YAML chỉ lưu nội dung script; shell được cấu hình trên runner mới phân tích các câu lệnh bên trong. Dấu nháy YAML không tự biến Bash thành PowerShell hoặc ngược lại.

## 5. Mã thoát và cách phát hiện lỗi

GitLab Runner dựa vào kết quả thực thi để xác định job thành công hay thất bại. Mã thoát bằng `0` thường biểu thị thành công; mã khác `0` biểu thị lỗi theo quy ước của chương trình.

Trong Bash, `$?` là mã thoát của lệnh gần nhất. Có thể dùng `set -euo pipefail` để yêu cầu script dừng khi lệnh đơn giản thất bại, biến chưa được gán hoặc một thành phần trong pipeline thất bại:

```bash
set -euo pipefail
npm ci
npm test
```

`set -e` có ngoại lệ theo ngữ cảnh như điều kiện `if`, các nhánh `&&`/`||` và một số cấu trúc pipeline. Với bước quan trọng, hãy kiểm tra rõ mã thoát và không giả định mọi lỗi đều làm shell dừng.

Trong PowerShell, `$?` là giá trị Boolean cho biết câu lệnh gần nhất thành công hay thất bại. `$LASTEXITCODE` lưu mã thoát của chương trình native gần nhất, chẳng hạn `git`, `node` hoặc `npm`. Vì vậy, khi gọi chương trình bên ngoài, nên kiểm tra `$LASTEXITCODE`:

```powershell
$ErrorActionPreference = 'Stop'

npm ci
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

npm test
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
```

`$ErrorActionPreference = 'Stop'` giúp biến nhiều lỗi của cmdlet thành lỗi dừng, nhưng không nên dùng nó thay cho việc kiểm tra mã thoát của chương trình native. Hành vi xử lý native command cũng có khác biệt giữa các phiên bản PowerShell; kiểm tra `$LASTEXITCODE` giúp thể hiện rõ ý định của pipeline.

Một điểm khác biệt quan trọng là pipeline của Bash truyền luồng văn bản giữa các tiến trình, trong khi pipeline của PowerShell truyền các đối tượng .NET. Ví dụ `grep` lọc các dòng văn bản; `Where-Object` lọc đối tượng theo thuộc tính. Khi chuyển một lệnh từ shell này sang shell khác, hãy chuyển đổi cả cách dữ liệu được biểu diễn, không chỉ thay tên lệnh.

## 6. Công cụ có sẵn và cách kiểm tra trước khi dùng

Không phải mọi runner hoặc image đều có cùng bộ công cụ. Một job có thể thất bại trước khi chạy logic chính vì thiếu `git`, `bash`, `curl`, `jq`, Node.js, Java, Python, PowerShell hoặc một package manager.

Trên Linux, dùng `command -v` để kiểm tra chương trình:

```bash
for tool in bash git curl jq node npm; do
  if command -v "$tool" >/dev/null 2>&1; then
    printf '%s: %s\n' "$tool" "$(command -v "$tool")"
  else
    printf 'Thiếu công cụ: %s\n' "$tool" >&2
    exit 1
  fi
done

git --version
node --version
npm --version
```

Trên PowerShell, dùng `Get-Command` để kiểm tra chương trình và đường dẫn được phân giải:

```powershell
$requiredTools = @('git', 'node', 'npm')
$missingTools = @()

foreach ($tool in $requiredTools) {
    $command = Get-Command $tool -ErrorAction SilentlyContinue
    if ($null -eq $command) {
        $missingTools += $tool
    } else {
        Write-Output "$tool : $($command.Source)"
    }
}

if ($missingTools.Count -gt 0) {
    throw "Thiếu công cụ: $($missingTools -join ', ')"
}

git --version
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
node --version
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
npm --version
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
```

Các lệnh chẩn đoán hữu ích khác:

| Câu hỏi | Linux | PowerShell |
| --- | --- | --- |
| Đang chạy hệ điều hành nào? | `uname -a` hoặc `cat /etc/os-release` | `Get-CimInstance Win32_OperatingSystem` trên Windows; `$PSVersionTable` cho phiên bản PowerShell. |
| Shell nào đang có? | `command -v bash; command -v sh` | `Get-Command pwsh, powershell -ErrorAction SilentlyContinue` |
| Thư mục dự án là gì? | `printf '%s\n' "$CI_PROJECT_DIR"` | `Write-Output $env:CI_PROJECT_DIR` |
| PATH chứa gì? | `printf '%s\n' "$PATH"` | `$env:PATH -split ';'` trên Windows. |
| Phiên bản Git? | `git --version` | `git --version` rồi kiểm tra `$LASTEXITCODE`. |

`command -v` và `Get-Command` chỉ cho biết chương trình có thể được tìm thấy trong môi trường hiện tại; chúng không chứng minh chương trình hoạt động đúng hoặc có đúng phiên bản mà dự án yêu cầu. Hãy chạy thêm lệnh `--version` và kiểm tra tính năng thực tế nếu job phụ thuộc vào một phiên bản cụ thể.

## 7. Chọn image và chuẩn hóa công cụ

Khi dùng Docker executor, nên chọn image đã có sẵn đúng runtime và công cụ cho job. Ví dụ:

- Image Node.js cho job cài package, kiểm thử hoặc build frontend.
- Image .NET SDK cho job build ứng dụng .NET.
- Image Java JDK cho job biên dịch ứng dụng Java.
- Image PowerShell chính thức khi job cần `pwsh` trên môi trường container được hỗ trợ.
- Image nội bộ đã cài sẵn các công cụ bảo mật, đóng gói hoặc triển khai mà nhóm sử dụng.

Trên Debian/Ubuntu, công cụ thường được cài bằng `apt-get`; trên Alpine, dùng `apk`. Không nên đưa lệnh `apt-get install` vào image Alpine hoặc `apk add` vào image Debian. Cài công cụ trong mỗi job có thể tăng thời gian chạy, phụ thuộc mạng và yêu cầu quyền phù hợp. Với pipeline chạy thường xuyên, nhóm nên tạo image CI dùng chung, ghim tag hoặc digest và cập nhật theo lịch có kiểm soát.

Với Shell executor, công cụ được quản lý trên máy runner. Quản trị viên cần bảo đảm phiên bản ổn định, PATH đúng, quyền truy cập phù hợp và không để job của project khác dùng chung tài khoản có quyền quá rộng. Không nên giả định một công cụ có mặt trên máy lập trình viên cũng sẽ có trên runner.

Runner tags nên mô tả năng lực cần thiết, ví dụ `linux`, `docker`, `windows`, `pwsh`, `gpu` hoặc `deploy-staging`. Dùng tag để chọn runner, còn image hoặc cấu hình máy runner quyết định công cụ thực tế. Job yêu cầu nhiều tag thì runner phải khớp tất cả các tag đó.

## 8. Ví dụ pipeline kiểm tra trên Linux và Windows

Giả sử dự án Node.js cần chạy kiểm thử trên cả Linux lẫn Windows. Dùng job riêng để mỗi nền tảng thực thi lệnh phù hợp với shell của runner:

```yaml
stages:
  - verify

linux_test:
  stage: verify
  image: node:22-bookworm-slim
  script:
    - bash -euo pipefail -c 'command -v git; git --version; node --version; npm --version; npm ci; npm test'

windows_test:
  stage: verify
  tags:
    - windows
    - pwsh
  script:
    - |
      $ErrorActionPreference = 'Stop'
      $required = @('git', 'node', 'npm')
      foreach ($tool in $required) {
          if ($null -eq (Get-Command $tool -ErrorAction SilentlyContinue)) {
              throw "Missing required tool: $tool"
          }
      }

      git --version
      if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
      node --version
      if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
      npm --version
      if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
      npm ci
      if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
      npm test
      if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
```

Trong ví dụ:

- `linux_test` dùng Docker image Debian có Node.js và gọi Bash tường minh. `-euo pipefail` giúp các lệnh kiểm tra và kiểm thử trả lỗi rõ ràng.
- `windows_test` được định tuyến tới runner có đủ hai tag `windows` và `pwsh`. Runner phải được cấu hình để dùng PowerShell và cài Git, Node.js, npm.
- Cả hai job đều kiểm tra sự hiện diện và phiên bản công cụ trước khi cài package và chạy test.
- Nếu một lệnh native trong PowerShell trả mã thoát khác `0`, script kết thúc với mã đó để GitLab đánh dấu job thất bại.

Tên tag trong ví dụ là quy ước của nhóm, không phải tag mặc định do GitLab tự tạo. Nếu runner Windows đang dùng Windows PowerShell 5.1, hãy kiểm tra cú pháp và module có tương thích hay không; ưu tiên PowerShell 7 (`pwsh`) khi dự án cần cùng một phiên bản PowerShell trên nhiều hệ điều hành.

Trong dự án thực tế, có thể chuyển phần lệnh dài vào `scripts/ci-linux.sh` và `scripts/ci-windows.ps1`, sau đó gọi file tương ứng trong job. Cách này giúp script có thể được chạy thử cục bộ và được review độc lập. Nếu dự án có lệnh npm script, hãy ưu tiên các công cụ cross-platform hoặc script Node.js thay vì phụ thuộc vào `sed`, `grep`, `rm` hoặc cú pháp riêng của một shell.

## 9. Lỗi thường gặp khi chuyển job giữa các shell

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `bash: command not found` | Image hoặc máy runner không cài Bash; image Alpine thường chỉ có BusyBox `sh`. | Chọn image có Bash, cài Bash hoặc viết script tương thích POSIX `sh`. |
| `export is not recognized` | Lệnh Bash được chạy bằng PowerShell hoặc `cmd.exe`. | Dùng `$env:NAME = 'value'` trong PowerShell hoặc `%NAME%` trong batch. |
| `rm` không nhận `-rf` | PowerShell đang phân giải `rm` thành alias của `Remove-Item`. | Dùng `Remove-Item -Recurse -Force`. |
| Job thành công dù lệnh native báo lỗi | Script PowerShell không kiểm tra `$LASTEXITCODE`. | Kiểm tra mã thoát sau từng lệnh native quan trọng và `exit` với mã lỗi. |
| Job không tìm thấy file | Đường dẫn hard-code theo hệ điều hành hoặc dùng sai thư mục làm việc. | Dùng `CI_PROJECT_DIR`, `Join-Path` và đường dẫn tương đối phù hợp. |
| Job ở trạng thái pending | Không có runner khớp tất cả tag được yêu cầu hoặc runner đang không hoạt động. | Kiểm tra tag, executor, trạng thái và quyền truy cập runner. |
| Lệnh có trên máy cá nhân nhưng không có trên CI | Công cụ chưa được cài trong image hoặc runner host. | Kiểm tra bằng `command -v`/`Get-Command`, ghim image và chuẩn hóa toolchain. |
| Script chạy khác nhau giữa Bash và PowerShell | Khác biệt về quote, biến, pipeline, glob và mã thoát. | Viết script riêng cho từng shell hoặc chuyển logic sang công cụ cross-platform. |

Khi điều tra, hãy xem log từ đầu job để xác định image, runner, shell và lệnh đầu tiên thất bại. Chạy lại đúng lệnh trong cùng image hoặc môi trường runner sẽ giúp tái hiện lỗi tốt hơn việc thử trên một máy phát triển khác hệ điều hành.

## 10. Nguyên tắc viết script chạy ổn định trên runner

- Chọn shell và executor có chủ đích; ghi rõ runner tag cần thiết cho từng nền tảng.
- Không suy luận rằng `image` sẽ tự chọn shell hoặc cài đủ mọi công cụ.
- Dùng `CI_PROJECT_DIR` và đường dẫn tương đối để tránh phụ thuộc thư mục máy cụ thể.
- Kiểm tra công cụ bằng `command -v` hoặc `Get-Command`, sau đó xác minh phiên bản.
- Dùng quy tắc mã thoát phù hợp: `$?` trong Bash là mã số; trong PowerShell dùng `$LASTEXITCODE` cho chương trình native.
- Giữ script Linux và Windows riêng khi cú pháp hoặc công cụ khác nhau; dùng script cross-platform khi điều đó làm giảm trùng lặp.
- Ưu tiên image CI đã chuẩn hóa, ghim phiên bản và tránh cài lại nhiều công cụ ở mỗi job.
- Không ghi token, mật khẩu hoặc dữ liệu nhạy cảm ra log trong quá trình chẩn đoán.
- Kiểm tra script trong đúng image và shell mà runner sẽ sử dụng trước khi dựa vào kết quả CI.

Khi hiểu shell, executor và bộ công cụ thực tế, người phát triển có thể giải thích vì sao một lệnh hoạt động ở máy cá nhân nhưng thất bại trong GitLab CI. Việc chọn đúng runner, chuẩn hóa image và xác minh công cụ giúp job build, kiểm thử và triển khai chạy nhất quán hơn trên Linux lẫn Windows.
