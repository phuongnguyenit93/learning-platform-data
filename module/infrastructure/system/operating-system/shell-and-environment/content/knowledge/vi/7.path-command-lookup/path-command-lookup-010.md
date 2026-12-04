# Đường dẫn tuyệt đối để xác định rõ chương trình

Khi nhập `git`, `python`, `node` hoặc `tool`, shell cần xác định **lệnh nào** sẽ được chạy. Trên cùng một máy có thể tồn tại nhiều chương trình mang tên giống nhau trong các thư mục khác nhau của `PATH`; một alias hoặc hàm trong shell cũng có thể che tên executable thực sự. Khi chuyển một script từ terminal sang CI/CD hoặc container, sự khác biệt này dễ gây lỗi hoặc khiến chương trình chạy không đúng phiên bản.

Trong chương **PATH và tìm lệnh** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này tập trung vào **đường dẫn tuyệt đối (absolute path)** để chỉ định executable rõ ràng khi dùng **Bash, PowerShell và Command Prompt**. Ta sẽ học cách tìm đường dẫn đúng, kiểm tra điều kiện thực thi, phân biệt đường dẫn với tính toàn vẹn của chương trình, xử lý dấu cách, shebang và các tình huống tự động hóa an toàn, dễ kiểm tra.

> Các vị trí `/usr/bin/git`, `/opt/tools/bin/report`, `C:\Program Files\Git\cmd\git.exe` trong ví dụ đều **chỉ mang tính minh họa**. Không nên giả định chương trình chắc chắn tồn tại tại các đường dẫn đó trên máy của bạn.

## 1. Đường dẫn tuyệt đối giải quyết vấn đề gì?

Giả sử Bash có môi trường:

```text
PATH=/opt/company/bin:/usr/local/bin:/usr/bin

/opt/company/bin/git
/usr/bin/git
```

Nếu cả hai chương trình tồn tại và được phép thực thi, lệnh:

```bash
git --version
```

thường chọn một định nghĩa theo quy tắc của shell và thứ tự tìm kiếm. Một thay đổi `PATH` có thể làm bản được chọn khác đi.

Ngược lại:

```bash
/usr/bin/git --version
```

chỉ định rằng **Bash phải thử chạy tệp tại `/usr/bin/git`**. Shell không dùng `PATH` để tìm một chương trình tên đơn `git` cho lời gọi đó. Vì thế, đường dẫn tuyệt đối có ích khi bạn muốn tránh chọn nhầm executable và giữ kết quả dễ tái lập.

Tuy nhiên, nó **không khẳng định** tệp ở vị trí đó có đúng phiên bản, không bị thay thế hoặc có đủ quyền thực thi. Đó là những bước xác minh riêng.

## 2. Nhận diện đường dẫn tuyệt đối, tương đối và tên đơn

| Môi trường | Cú pháp ví dụ | Loại | Đặc điểm |
| --- | --- | --- | --- |
| Bash/Unix | `/usr/bin/git` | Tuyệt đối | Bắt đầu từ thư mục gốc `/` |
| Bash/Unix | `./bin/git` | Tương đối | Bắt đầu từ thư mục hiện tại |
| Bash/Unix | `../bin/git` | Tương đối | Bắt đầu từ thư mục cha |
| Bash/Unix | `git` | Tên đơn | Cần phân giải bằng shell và có thể qua `PATH` |
| Windows | `C:\Tools\git.exe` | Tuyệt đối theo ổ | Có tên ổ và dấu `\` chỉ gốc |
| Windows | `C:Tools\git.exe` | Tương đối theo ổ | **Không** có nghĩa là `C:\Tools\git.exe` |
| Windows | `\Tools\git.exe` | Tương đối theo gốc ổ/provider | Chưa chỉ rõ ổ |
| Windows | `.\Tools\git.exe` | Tương đối | Dựa vào thư mục hiện tại |
| Windows | `\\fileserver\team\tool.exe` | UNC đầy đủ | Đường dẫn tài nguyên mạng |

Điểm dễ nhầm nhất trên Windows:

```text
C:\Tools\app.exe     đầy đủ từ gốc ổ C
C:Tools\app.exe      tương đối theo ổ C
\Tools\app.exe       từ gốc ổ hiện hành (trong ngữ cảnh FileSystem)
.\Tools\app.exe      từ thư mục làm việc hiện tại
```

Vì vậy, đừng coi `C:Tools\app.exe` hoặc `\Tools\app.exe` là lựa chọn thay thế cho `C:\Tools\app.exe` trong một script cần tính xác định.

## 3. Tên đơn và đường dẫn có gốc được xử lý khác nhau

Sơ đồ khái quát cho Bash:

```text
          Nhập lệnh
              |
      +-------+--------+
      |                |
      v                v
     git         /usr/bin/git
      |                |
      v                |
Alias / hàm / builtin   |
và tra cứu PATH         |
      |                |
      v                v
 Chọn executable      Đường dẫn tệp chỉ định
      |                |
      +--------+-------+
               |
               v
     Hệ điều hành thử thực thi
```

Đối với **tên có dấu `/`** trong Bash, shell xem đó là đường dẫn và không tra cứu tên đơn qua `PATH`. Với đường dẫn tuyệt đối, vị trí được xác định từ gốc hệ thống tệp; với `./tool` hoặc `../tool`, đường dẫn vẫn phụ thuộc thư mục làm việc.

Một đường dẫn tuyệt đối cũng tránh việc gọi nhầm alias hoặc function mang **tên đơn** trùng executable. Tuy nhiên, chương trình đã chạy **vẫn có thể gọi các chương trình con thông qua `PATH`**: bỏ qua tìm tên cho executable chính không đồng nghĩa vô hiệu hóa toàn bộ biến `PATH`.

## 4. Trên Bash: tìm đường dẫn executable trước khi gọi

Những công cụ hữu ích:

```bash
command -v git
command -V git
type -a git
type -P git
```

| Lệnh | Mục đích | Giới hạn |
| --- | --- | --- |
| `command -v git` | Kiểm tra Bash có nhận diện tên `git` không | Có thể trả alias, function, builtin, không chỉ executable |
| `command -V git` | Mô tả tên được nhận diện là gì | Dành cho chẩn đoán bằng mắt |
| `type -a git` | Liệt kê các định nghĩa/ứng viên cùng tên | Phụ thuộc shell và môi trường hiện tại |
| `type -P git` | Tìm executable ngoài theo `PATH` | Tùy chọn riêng của **Bash**, không phải mọi `sh` |

Nếu yêu cầu **một tệp executable** thay vì một tên bất kỳ, `type -P` thường thích hợp hơn `command -v`. Ví dụ:

```bash
git_exe=$(type -P git) || {
  printf 'ERROR: cannot find external git executable\n' >&2
  exit 127
}

printf 'Selected executable: %s\n' "$git_exe"
"$git_exe" --version
```

Ở đây, `"$git_exe"` nằm ở **vị trí tên lệnh**, còn `--version` là đối số riêng. Dấu nháy kép giữ đường dẫn có khoảng trắng thành **một đối số**.

### 4.1. Đường dẫn trả về đã thật sự tuyệt đối chưa?

Nếu `PATH` chứa thư mục **tương đối**, công cụ tìm lệnh có thể trả kết quả còn phụ thuộc vị trí hiện tại. Muốn kiểm tra **dạng cú pháp Unix**:

```bash
case "$git_exe" in
  /*) printf 'Absolute Unix path\n' ;;
  *)
    printf 'Not an absolute Unix path: %s\n' "$git_exe" >&2
    ;;
esac
```

Kiểm tra này chỉ chứng minh đường dẫn **bắt đầu bằng `/`**, không chứng minh tệp tồn tại hoặc đáng tin cậy. Trong runner quan trọng, ưu tiên các mục `PATH` tuyệt đối và thư mục do tổ chức quản lý.

### 4.2. Hàm trùng tên có thể che executable

Thử trong subshell để không làm hỏng cấu hình phiên:

```bash
(
  git() {
    printf 'A custom git function was called\n'
  }

  git --version

  external_git=$(type -P git) || {
    printf 'External git not found\n' >&2
    exit 127
  }

  "$external_git" --version
)
```

Lệnh `git --version` thứ nhất đi vào **function**. Lệnh thứ hai dùng executable tìm được theo `PATH`. Đây là ví dụ cho thấy **“Bash có một tên lệnh”** khác với **“đã xác định đúng tệp thực thi”**.

## 5. Gọi absolute path và kiểm tra trước trên Bash

Ví dụ chương trình được cấu hình tại đường dẫn rõ ràng:

```bash
#!/usr/bin/env bash

tool_exe='/opt/tools/bin/report'

if [[ ! -f "$tool_exe" ]]; then
  printf 'ERROR: not a regular file: %s\n' "$tool_exe" >&2
  exit 127
fi

if [[ ! -x "$tool_exe" ]]; then
  printf 'ERROR: not executable: %s\n' "$tool_exe" >&2
  exit 126
fi

"$tool_exe" --version
```

`-f` kiểm tra tệp thông thường, `-x` kiểm tra điều kiện thực thi của tài khoản hiện tại. Các phép thử có thể **thành công nhưng khi chạy vẫn lỗi** do thiếu trình thông dịch, thư viện phụ thuộc, sai kiến trúc hoặc chính sách bảo mật; nội dung tệp cũng có thể thay đổi sau kiểm tra.

Trong Unix, theo quy ước shell thường thấy, không tìm được lệnh liên quan mã `127`, còn tìm được nhưng không thực thi được liên quan mã `126`. Với executable đã chạy, mã thoát là quy ước của **chính chương trình**. Đọc `stderr` và mã thoát thực tế trước khi chẩn đoán.

### 5.1. Đường dẫn có khoảng trắng và đối số

```bash
report_exe='/opt/My Tools/bin/report'
output_file='/tmp/weekly reports/result.txt'

# Đường dẫn chương trình là một từ; tham số là từ khác:
"$report_exe" --output "$output_file"
```

Những cách viết sau không chính xác:

```bash
# Có thể bị tách từ và glob expansion:
# $report_exe --output $output_file

# Cả tham số bị nhầm thành một phần tên chương trình:
# "$report_exe --output $output_file"
```

Khi có nhiều đối số, Bash có **mảng** để bảo toàn ranh giới từng đối số:

```bash
args=(--output "$output_file" --verbose)
"$report_exe" "${args[@]}"
```

Đây là minh họa về **quoting và truyền đối số**; các option chỉ hợp lệ nếu chương trình thực tế hỗ trợ chúng.

## 6. PowerShell: dùng call operator với đường dẫn đầy đủ

Đối với PowerShell, một **chuỗi chứa đường dẫn** không tự động có nghĩa là lệnh thực thi:

```powershell
# Đây chỉ là chuỗi, không gọi executable:
'C:\Program Files\Git\cmd\git.exe'
```

Để **gọi chương trình**, dùng toán tử `&`:

```powershell
& 'C:\Program Files\Git\cmd\git.exe' --version
```

Điều này đặc biệt quan trọng với đường dẫn có khoảng trắng. Ví dụ qua biến:

```powershell
$gitExe = 'C:\Program Files\Git\cmd\git.exe'

if (-not (Test-Path -LiteralPath $gitExe -PathType Leaf)) {
    throw "Git executable not found: $gitExe"
}

& $gitExe --version
```

`Test-Path -LiteralPath` không coi `[`, `]` hoặc `*` trong đường dẫn là wildcard; đồng thời chỉ xác nhận tệp có thể được nhận diện theo FileSystem provider, **không phải kiểm chứng tính toàn vẹn**.

### 6.1. Xem executable đã chọn bằng `Get-Command`

```powershell
Get-Command git -All |
    Format-Table CommandType, Name, Source, Definition -AutoSize

Get-Command -Name git -CommandType Application -All
```

`Get-Command` có thể trả các loại **Alias, Function, Cmdlet, Application, ExternalScript**. Để lấy một ứng viên ứng dụng:

```powershell
$gitApp = Get-Command -Name git -CommandType Application -All -ErrorAction SilentlyContinue |
    Select-Object -First 1

if ($null -eq $gitApp) {
    throw 'Git executable not found'
}

$gitPath = $gitApp.Path
Write-Output "Selected executable: $gitPath"
& $gitPath --version
```

`$gitApp.Path` là thuộc tính đường dẫn của `ApplicationInfo`. Mẫu này **khám phá executable qua môi trường hiện tại** rồi gọi theo đường dẫn. Nó hữu ích để tránh alias cùng tên, nhưng **chưa khóa phiên bản** nếu thứ tự cài đặt hoặc `PATH` thay đổi giữa những lần chạy.

### 6.2. Khác biệt giữa executable và script PowerShell

```powershell
# Native executable:
& 'C:\Tools\reporter.exe' --version

# Script PowerShell:
& 'C:\Scripts\build.ps1'
```

`.ps1` được chạy theo cơ chế của **PowerShell engine**, còn `.exe` là executable native. Script còn phụ thuộc chính sách thực thi, các module và lệnh con; **đường dẫn script tuyệt đối không tự biến nó thành executable native độc lập**.

Muốn gọi một PowerShell mới bằng chương trình xác định rõ:

```powershell
$pwshExe = 'C:\Program Files\PowerShell\7\pwsh.exe'
$jobFile = 'C:\Scripts\build.ps1'

if (-not (Test-Path -LiteralPath $pwshExe -PathType Leaf)) {
    throw "PowerShell executable missing: $pwshExe"
}
if (-not (Test-Path -LiteralPath $jobFile -PathType Leaf)) {
    throw "Script missing: $jobFile"
}

& $pwshExe -NoProfile -NonInteractive -File $jobFile
if ($LASTEXITCODE -ne 0) {
    throw "Script failed with exit code: $LASTEXITCODE"
}
```

Chỉ dùng ví dụ sau khi xác nhận phiên bản PowerShell 7 và script thực sự tồn tại. Trên máy chỉ có Windows PowerShell 5.1, `pwsh.exe` có thể không được cài ở vị trí trên.

## 7. Command Prompt (`cmd.exe`): đường dẫn tuyệt đối và nháy kép

Trong CMD, muốn chạy executable ở đường dẫn có dấu cách, thường viết:

```bat
"C:\Program Files\Git\cmd\git.exe" --version
```

Trong batch file, có thể lưu đường dẫn:

```bat
@echo off
set "TOOL_EXE=C:\Tools\reporter.exe"

if not exist "%TOOL_EXE%" (
  echo ERROR: executable not found 1>&2
  exit /b 127
)

"%TOOL_EXE%" --version
exit /b %ERRORLEVEL%
```

Mẫu trên dùng cú pháp **CMD**: `%VAR%` để mở rộng biến, `exit /b` để kết thúc batch với mã thoát, khác `$var` trong Bash và PowerShell. Nếu dùng `%ERRORLEVEL%` **bên trong** khối ngoặc với những câu lệnh làm thay đổi trạng thái, cần lưu ý quy tắc mở rộng biến của CMD; ở đây mã thoát được đọc **sau** khối kiểm tra.

`where git` trong CMD hoặc `where.exe git` trong PowerShell giúp xem các executable được Windows tìm thấy, nhưng **không tự cố định executable để chạy**. Dùng đường dẫn thực tế được phê duyệt trong script nếu mục tiêu là một bản cài xác định.

## 8. Absolute path bỏ qua `PATH` ở đâu và không bỏ qua ở đâu?

| Vấn đề | Gọi tên đơn | Gọi executable tuyệt đối |
| --- | --- | --- |
| Tìm executable chính qua `PATH` | Thường có | Không cần |
| Alias/function cùng tên đơn che lệnh | Có thể | Thường tránh được |
| Cần đúng tệp tồn tại và được thực thi | Có | Có |
| Chương trình có thể gọi lệnh con qua `PATH` | Có | **Vẫn có** |
| Phụ thuộc thư mục làm việc hiện tại | Có thể | **Vẫn có thể** |
| Phụ thuộc biến môi trường ứng dụng | Có thể | **Vẫn có** |
| Bảo đảm phiên bản/tính toàn vẹn tệp | Không | **Không** |
| Có thể dùng trên mọi hệ điều hành | Không | **Không** |

Ví dụ:

```bash
/opt/tools/bin/report --config ./config.json
```

Executable là absolute path, nhưng `./config.json` vẫn **tương đối theo thư mục làm việc hiện tại**. Nếu muốn cố định tệp cấu hình trong triển khai:

```bash
/opt/tools/bin/report --config /etc/acme/report.json
```

Hai chuỗi đường dẫn trên là minh họa. Chương trình thực tế có thể có option khác. Ý chính là **đường dẫn chương trình** và **đường dẫn dữ liệu** là hai vấn đề riêng.

## 9. Đường dẫn tuyệt đối không phải định danh nội dung bất biến

Giả sử:

```text
/opt/tools/current/bin/tool
               |
               +--> /opt/tools/releases/2.4/bin/tool
```

Nếu `current` là một **symlink**, đường dẫn vẫn là absolute nhưng **đích của symlink có thể được đổi**. Ngoài ra, ai đó có quyền ghi thư mục có thể thay executable mà không đổi chuỗi đường dẫn.

Có thể phân biệt ba mức độ:

1. **Tên đơn:** `tool` — chưa nói executable nào.
2. **Đường dẫn tuyệt đối:** `/opt/tools/current/bin/tool` — xác định nơi tìm tệp.
3. **Danh tính/phát hành đã xác minh:** phiên bản, chữ ký hoặc hash đối chiếu với nguồn đáng tin, kết hợp quyền bảo vệ thư mục.

Ví dụ:

```bash
/opt/tools/current/bin/tool --version
```

là bước kiểm tra phiên bản hữu ích, nhưng **không đủ** để chứng minh file chưa bị chỉnh sửa. Trên Windows:

```powershell
Get-FileHash -LiteralPath 'C:\Tools\reporter.exe' -Algorithm SHA256
```

chỉ tính digest. Digest cần được so sánh với **giá trị tham chiếu được xác thực** nếu muốn kiểm tra toàn vẹn; tự tính rồi in hash không chứng minh an toàn.

**Nguyên tắc:** chạy executable từ thư mục được cấp quyền hợp lý, không cho bên không đáng tin ghi đè; kiểm soát nguồn cài, cập nhật và phiên bản khi tác vụ quan trọng.

## 10. Gọi chương trình trong CI/CD với đường dẫn cấu hình

Đối với CI, có hai chiến lược thường dùng:

- **Chuẩn hóa toolchain và `PATH`:** setup step cài đúng phiên bản, sau đó gọi tên `tool`.
- **Dùng đường dẫn executable cụ thể:** setup step xuất đường dẫn đã xác định hoặc job cấu hình absolute path đến công cụ đã duyệt.

Không nên hardcode một vị trí của máy phát triển rồi giả định runner nào cũng giống. Có thể nhận absolute path từ cấu hình và kiểm tra ngay lúc chạy.

Ví dụ Bash:

```bash
#!/usr/bin/env bash

tool_exe=${TOOL_EXE:-}

if [[ -z "$tool_exe" ]]; then
  printf 'ERROR: TOOL_EXE is required\n' >&2
  exit 2
fi

case "$tool_exe" in
  /*) ;;
  *)
    printf 'ERROR: TOOL_EXE must be an absolute Unix path\n' >&2
    exit 2
    ;;
esac

if [[ ! -f "$tool_exe" || ! -x "$tool_exe" ]]; then
  printf 'ERROR: unavailable executable: %s\n' "$tool_exe" >&2
  exit 126
fi

"$tool_exe" --version
```

Nếu đường dẫn bắt buộc không hợp lệ, script **báo lỗi rõ**, không âm thầm tìm bản khác theo `PATH`. Lưu ý, chỉ kiểm tra `/*` và `-x` chưa chứng minh đường dẫn an toàn; nếu biến này đến từ nguồn không tin cậy phải xác thực vị trí và quyền.

Ví dụ PowerShell cho môi trường hỗ trợ .NET hiện đại:

```powershell
param(
    [Parameter(Mandatory = $true)]
    [string] $ToolExe
)

if (-not [System.IO.Path]::IsPathFullyQualified($ToolExe)) {
    throw "ToolExe must be fully qualified: $ToolExe"
}

if (-not (Test-Path -LiteralPath $ToolExe -PathType Leaf)) {
    throw "Executable not found: $ToolExe"
}

& $ToolExe --version
if ($LASTEXITCODE -ne 0) {
    throw "Tool failed with exit code: $LASTEXITCODE"
}
```

`[System.IO.Path]::IsPathFullyQualified` yêu cầu runtime .NET có hỗ trợ phương thức này; không áp dụng mù quáng cho mọi Windows PowerShell cũ. Phép kiểm tra đường dẫn đầy đủ **không xác minh** tính tin cậy của executable. Hãy bảo đảm chương trình native, không nhầm một tệp không thể thực thi với ứng dụng.

## 11. Script và shebang có thể còn dùng `PATH`

Trên Unix, tệp script có thể bắt đầu bằng **shebang** để chỉ trình thông dịch.

Giả sử tệp `/opt/jobs/backup.sh` chứa:

```bash
#!/usr/bin/env bash
printf 'Backup job started\n'
```

Khi gọi:

```bash
/opt/jobs/backup.sh
```

đường dẫn script đã tuyệt đối, **nhưng trình thông dịch `bash` có thể vẫn được tìm qua `PATH`** do shebang gọi `/usr/bin/env bash`.

So sánh:

| Cách gọi | Cố định được gì? | Phần còn thay đổi |
| --- | --- | --- |
| `bash /opt/jobs/backup.sh` | Script được chỉ định | `bash` vẫn được shell tìm theo tên |
| `/bin/bash /opt/jobs/backup.sh` | Interpreter và script được chỉ định | File nội dung, lệnh con, phụ thuộc khác |
| `/opt/jobs/backup.sh` có shebang `#!/usr/bin/env bash` | Script có đường dẫn đầy đủ | `env` tìm `bash` qua `PATH` |
| `/opt/tools/bin/tool` | Executable chính ở vị trí chỉ định | Phụ thuộc hệ thống và dữ liệu của chương trình |

Không phải mọi Unix đều có `/bin/bash` hoặc `/usr/bin/env` tại cùng vị trí. Để cố định interpreter, cần biết rõ môi trường triển khai chứ không chỉ viết cứng một đường dẫn phổ biến.

Trên Windows, `.ps1` được PowerShell engine chạy và có thể phụ thuộc module, môi trường, chính sách thực thi. **Đường dẫn script tuyệt đối** không đồng nghĩa **đường dẫn trình thông dịch tuyệt đối**.

## 12. Xác định absolute path tương đối theo vị trí script

Trong dự án di chuyển giữa nhiều máy, đôi khi muốn lấy một executable đi kèm dự án mà không hardcode `/opt/...` hay `C:\...`.

Giả sử có cấu trúc:

```text
project/
├── scripts/
│   └── run.sh
└── bin/
    └── reporter
```

Trong Bash:

```bash
#!/usr/bin/env bash

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P) || exit 1
project_dir=$(cd -- "$script_dir/.." && pwd -P) || exit 1
reporter="$project_dir/bin/reporter"

if [[ ! -f "$reporter" || ! -x "$reporter" ]]; then
  printf 'ERROR: reporter missing or not executable: %s\n' "$reporter" >&2
  exit 126
fi

"$reporter" --version
```

`pwd -P` cho đường dẫn vật lý đến thư mục đã chuyển vào. Ví dụ không tự giải quyết **mọi trường hợp symlink trỏ tới tệp script**; dự án đóng gói bằng symlink cần thiết kế thêm.

Trong PowerShell, khi mã nằm trong một tệp `.ps1`, biến tự động `$PSScriptRoot` cho biết thư mục của script:

```powershell
$reporter = Join-Path -Path $PSScriptRoot -ChildPath '..\bin\reporter.exe'
$reporter = [System.IO.Path]::GetFullPath($reporter)

if (-not (Test-Path -LiteralPath $reporter -PathType Leaf)) {
    throw "Reporter not found: $reporter"
}

& $reporter --version
```

Với cấu trúc dự án được kiểm soát, **absolute path dựng từ vị trí script** thường cân bằng giữa tính di động và khả năng xác định executable. `$PSScriptRoot` có ý nghĩa khi chạy trong script, không mặc định giống nhau ở mọi câu lệnh prompt tương tác.

## 13. Windows UNC và WSL: “đầy đủ” không có nghĩa “an toàn để chạy”

Một đường dẫn UNC:

```text
\\fileserver\team\tools\reporter.exe
```

là đường dẫn mạng đầy đủ, không cần ánh xạ ký tự ổ. Tuy nhiên, khi chạy executable trên share còn có rủi ro **quyền chia sẻ, mất kết nối, policy, thay đổi tệp trên máy chủ** và vấn đề độ tin cậy. Không thực thi một đường dẫn mạng không được quản lý chỉ vì chuỗi đã đầy đủ.

Đối với WSL, một đường dẫn Windows có thể tương ứng với vị trí mount:

```text
Windows:  C:\Tools\reporter.exe
WSL:      /mnt/c/Tools/reporter.exe
```

Điều này phụ thuộc **cấu hình WSL và interop**, không phải phép thay `\` thành `/` áp dụng cho mọi tệp. PowerShell Windows, Bash WSL và Bash Linux dùng quy tắc tên đường dẫn và thực thi khác nhau.

## 14. Khi nào dùng tên lệnh, khi nào dùng đường dẫn tuyệt đối?

| Tình huống | Lựa chọn thích hợp | Vì sao |
| --- | --- | --- |
| Thao tác thủ công trong terminal | Tên lệnh như `git`, `ls` | Tiện, tận dụng cấu hình người dùng |
| Script đa nền tảng cần tính di động | Tên lệnh + kiểm tra phụ thuộc/phiên bản | Vị trí cài đặt giữa các máy có thể khác |
| Runner cố định, cần bản tool được duyệt | Absolute path được kiểm soát | Tránh chọn nhầm executable cùng tên |
| Tool đóng gói cùng dự án | Absolute path từ vị trí script | Không phụ thuộc thư mục làm việc của caller |
| Có nhiều phiên bản tool trên máy | Đường dẫn chỉ định rõ và xác minh phiên bản | Không dựa duy nhất thứ tự `PATH` |
| Đường dẫn trỏ thư mục không đáng tin | **Không chạy** đến khi xác minh | Đường dẫn đầy đủ không chứng minh an toàn |
| Đường dẫn tool do bên ngoài cung cấp | Kiểm tra allowlist/nguồn tin cậy trước khi gọi | Tránh thực thi tệp tùy ý |

**Đường dẫn tuyệt đối không phải mục tiêu tự thân.** Mục tiêu là **chọn đúng executable bằng cách có thể giải thích và kiểm chứng**. Trên hệ thống đa nền tảng, cấu hình toolchain, pin phiên bản và quản lý phân phối có thể hiệu quả hơn việc hardcode đường dẫn một máy.

## 15. Khi absolute path vẫn lỗi: các tình huống chẩn đoán

| Hiện tượng | Điều cần xem xét |
| --- | --- |
| `No such file or directory` | Tệp bị thiếu, đường dẫn sai hoặc interpreter trong shebang không tồn tại |
| `Permission denied` | Quyền execute/traverse, mount options hoặc chính sách bảo mật |
| `Exec format error` | Định dạng executable, kiến trúc hoặc interpreter không phù hợp |
| Đúng path nhưng chạy bản khác mong muốn | Symlink/chương trình được cập nhật hoặc thay đổi |
| Chạy được ở terminal nhưng CI thất bại | Khác tài khoản, môi trường, working directory, thư viện phụ thuộc |
| PowerShell chỉ in chuỗi đường dẫn | Quên call operator `&` |
| Native executable chạy nhưng gọi tool con sai | Tool con vẫn tìm theo `PATH` |
| Mapped drive/UNC chạy không được trên service | Không cùng tài khoản/phiên, thiếu quyền mạng hoặc policy |
| `./tool` chạy ở thư mục này nhưng lỗi ở thư mục khác | Đường dẫn tương đối dựa trên current directory |

Ví dụ chẩn đoán Bash:

```bash
printf 'Requested executable: %s\n' "$tool_exe"
printf 'Working directory: %s\n' "$PWD"

if [[ -e "$tool_exe" ]]; then
  printf 'Path exists\n'
else
  printf 'Path missing\n' >&2
fi

if [[ -x "$tool_exe" ]]; then
  printf 'Execution permission seems available\n'
fi
```

Ví dụ PowerShell:

```powershell
Write-Output "Requested executable: $ToolExe"
Get-Location
Test-Path -LiteralPath $ToolExe -PathType Leaf
```

Tránh ghi thông tin nhạy cảm vào log. Kết quả `Test-Path = True` hoặc `-x = True` không bảo đảm executable đã qua mọi chính sách bảo mật hoặc chạy đúng chức năng.

## 16. Những ngộ nhận cần tránh

1. **“Tên có dấu `/` là tuyệt đối.”** Sai: `./tool` chứa `/` nhưng vẫn tương đối.
2. **“`C:tool.exe` là tệp ở gốc C.”** Sai: phải viết `C:\tool.exe` nếu muốn gốc ổ C.
3. **“`command -v` chỉ trả file executable.”** Sai: có thể trả alias/function/builtin.
4. **“Đường dẫn tuyệt đối bỏ qua hoàn toàn `PATH`.”** Sai: chỉ bỏ qua lookup tên executable trực tiếp, các chương trình con có thể còn dùng `PATH`.
5. **“Đường dẫn đã cố định thì nội dung tệp cũng cố định.”** Sai: symlink hoặc executable có thể bị thay thế.
6. **“Tệp có quyền execute chắc chắn chạy được.”** Sai: có thể thiếu interpreter, thư viện hoặc gặp chính sách chặn.
7. **“PowerShell chạy đường dẫn ở trong nháy đơn.”** Sai: đó là biểu thức chuỗi, cần `&` để gọi.
8. **“Absolute path cũng cố định working directory.”** Sai: đây là hai yếu tố độc lập.
9. **“Script có absolute path sẽ dùng đúng interpreter.”** Sai nếu shebang dùng `/usr/bin/env bash`.
10. **“Một đường dẫn tuyệt đối chạy được trên mọi OS.”** Sai: đường dẫn, định dạng executable và interpreter khác nhau.

## 17. Bài tập thực hành

### Bài A — Phân loại đường dẫn

```text
/usr/bin/git
./bin/git
../bin/git
C:\Tools\git.exe
C:Tools\git.exe
\Tools\git.exe
\\server\share\tools\git.exe
```

**Đáp án:** `/usr/bin/git` là absolute Unix; `C:\Tools\git.exe` là drive-absolute Windows; `\\server\share\tools\git.exe` là UNC đầy đủ. Các chuỗi còn lại là tương đối theo thư mục, ổ hoặc gốc ổ hiện hành.

### Bài B — So sánh `command -v` và `type -P`

```bash
command -v printf
type -a printf
type -P printf
```

**Quan sát:** `printf` thường là builtin Bash, có thể đồng thời tồn tại file executable riêng. `type -P` chỉ tìm bản executable ngoài theo `PATH` khi có, còn `command -v` có thể nhận diện builtin.

### Bài C — Hàm trùng tên executable

```bash
(
  date() {
    printf 'Mock date function\n'
  }

  date

  date_exe=$(type -P date) || {
    printf 'External date not found\n' >&2
    exit 127
  }

  "$date_exe"
)
```

**Quan sát:** `date` đầu tiên gọi function; `"$date_exe"` thử chạy chương trình bên ngoài. Thử nghiệm trong subshell nên không thay function của phiên chính.

### Bài D — PowerShell nhận diện đúng executable

```powershell
Get-Command -Name git -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source, Definition

Get-Command -Name git -CommandType Application -All -ErrorAction SilentlyContinue |
    Select-Object Name, Path
```

**Quan sát:** Nếu có Git, ta thấy executable và các định nghĩa khác; nếu chưa cài, kết quả có thể rỗng. Không cần thực thi hay chỉnh cấu hình máy.

### Bài E — Đường dẫn có khoảng trắng trên Windows

Giả sử executable tin cậy thực sự nằm tại `C:\Program Files\Tool Box\tool.exe`. Cách gọi:

PowerShell:

```powershell
& 'C:\Program Files\Tool Box\tool.exe' --version
```

Command Prompt:

```bat
"C:\Program Files\Tool Box\tool.exe" --version
```

Hai lệnh có **cùng ý định** nhưng dùng cú pháp shell khác nhau. Không chạy nếu tệp chỉ là tên ví dụ và không tồn tại.

### Bài F — Dự đoán tác dụng của `PATH`

Giả sử có:

```text
PATH=/opt/team/bin:/usr/bin
/opt/team/bin/tool
/usr/bin/tool
```

**Câu hỏi:** Khi Bash gọi `tool` và `/usr/bin/tool`, executable nào được chọn?

**Đáp án:** với tên `tool`, nếu không có lớp lệnh khác che tên và hai file có thể chạy, `PATH` thường ưu tiên bản ở `/opt/team/bin`. Với `/usr/bin/tool`, Bash thử đúng đường dẫn đã ghi. Nhưng nếu `/usr/bin/tool` là symlink, đích nội dung vẫn có thể thay đổi.

## 18. Checklist trước khi đưa script vào CI

- [ ] Đã phân biệt executable ngoài với alias, function, builtin hoặc script?
- [ ] Đường dẫn chọn **thật sự tuyệt đối**, không phải `./...` hoặc `C:...`?
- [ ] Đã xác minh vị trí, phiên bản và nguồn cài executable cần thiết?
- [ ] Đã quote đường dẫn chứa khoảng trắng đúng cú pháp shell?
- [ ] Đã biết interpreter của script, đặc biệt khi có shebang dùng `env`?
- [ ] Đã kiểm tra môi trường tiến trình, working directory, file cấu hình và lệnh con?
- [ ] Đã kiểm soát quyền ghi vào thư mục chứa executable/symlink?
- [ ] Script có báo lỗi rõ thay vì âm thầm tìm executable khác khi bản được chọn bị thiếu?
- [ ] Đã thử trong đúng tài khoản/CI runner/container thực tế?

**Ghi nhớ:** `/absolute/path/to/tool` trong Bash và `& 'C:\absolute\path\tool.exe'` trong PowerShell giúp **chỉ rõ tệp mà shell sẽ thử thực thi**, giảm rủi ro chọn nhầm chương trình do `PATH` hoặc tên lệnh trùng. Nhưng **đường dẫn tuyệt đối không tự bảo đảm phiên bản, tính toàn vẹn, quyền thực thi hoặc môi trường độc lập**. Kết hợp đường dẫn được kiểm soát, quoting đúng, kiểm tra trước khi chạy và báo lỗi minh bạch để tự động hóa an toàn, dễ kiểm chứng.
