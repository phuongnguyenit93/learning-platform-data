# Trạng thái của phiên: biến, tùy chọn, alias và hàm

## 1. Một phiên shell lưu giữ những gì?

Khi mở một phiên Bash hoặc PowerShell, bạn không chỉ có một nơi để nhập lệnh. Shell còn ghi nhớ các giá trị, quy tắc và định nghĩa được tạo trong quá trình làm việc. Tập hợp đó gọi là **trạng thái của phiên** (*session state*). Trạng thái giải thích vì sao cùng một câu lệnh có thể chạy khác nhau ở hai cửa sổ terminal hoặc sau khi mở lại shell.

Trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, việc quản lý trạng thái là nền tảng để làm chủ môi trường dòng lệnh: đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát, script, tiến trình và cấu hình `PATH`. Hiểu đúng trạng thái giúp bạn tự động hóa công việc theo cách có thể lặp lại, chẩn đoán và kiểm tra.

Sau bài này, bạn có thể:

- Nhận diện **biến**, **biến môi trường**, **tùy chọn shell**, **alias** và **hàm** trong một phiên làm việc.
- Tạo, xem, thay đổi và xóa các thành phần trạng thái bằng Bash hoặc PowerShell.
- Phân biệt giá trị tồn tại trong phiên hiện tại, phạm vi hàm/script, tiến trình con và phiên mới.
- Dự đoán thay đổi nào được kế thừa, thay đổi nào chỉ tồn tại tạm thời, và khi nào cần cấu hình khởi động để duy trì chúng.
- Kiểm tra trạng thái trước khi chạy script nhằm tránh phụ thuộc ngầm vào cấu hình của máy.

## 2. Các nhóm trạng thái chính

| Nhóm | Nội dung shell ghi nhớ | Ví dụ Bash | Ví dụ PowerShell |
|---|---|---|---|
| **Biến** | Giá trị dùng trong biểu thức và câu lệnh | `project=demo`, `$project` | `$project = 'demo'` |
| **Biến môi trường** | Giá trị gắn với môi trường tiến trình, thường được chuyển tới tiến trình con | `export APP_MODE=dev` | `$env:APP_MODE = 'dev'` |
| **Tùy chọn và thiết lập** | Quy tắc ảnh hưởng cách shell phân tích/thực thi lệnh hoặc xử lý lỗi | `set -o pipefail`, `shopt -s nullglob` | `Set-StrictMode`, `$ErrorActionPreference` |
| **Alias** | Tên thay thế cho một lệnh hoặc tên lệnh khác, theo cơ chế riêng của từng shell | `alias ll='ls -la'` | `Set-Alias -Name ll -Value Get-ChildItem` |
| **Hàm** | Khối lệnh được đặt tên, có thể nhận tham số và được gọi nhiều lần | `greet() { ...; }` | `function Show-Greeting { ... }` |

Ngoài những nhóm trạng thái trong bảng, shell còn duy trì thư mục làm việc hiện tại, lịch sử lệnh, thông tin tiến trình/job và các trạng thái khác. Không phải mọi trạng thái này đều có cùng **phạm vi** hoặc cùng **cơ chế lưu trữ**.

Một ví dụ dễ thấy:

```bash
project='demo'             # biến shell
export APP_MODE='dev'      # biến môi trường
set -o pipefail            # tùy chọn Bash
alias ll='ls -la'          # alias
greet() { printf 'Xin chào, %s\n' "$1"; } # hàm
```

Các câu lệnh trên thay đổi phiên Bash đang chạy. Chúng **không tự ghi vào file cấu hình**, cũng không sửa tất cả cửa sổ terminal khác.

### Sơ đồ phạm vi cần nhớ

```mermaid
flowchart TD
    P["Shell cha (trạng thái phiên hiện tại)"] -->|"khởi chạy"| C["Tiến trình con"]
    P -->|"mở phiên mới"| N["Shell mới"]
    P -->|"gọi hàm hoặc nguồn lệnh"| S["Mã thực thi trong phiên"]
    C -->|"nhận bản sao môi trường được truyền"| E["Biến môi trường con"]
    N -->|"đọc cấu hình khởi động tùy chế độ"| F["Trạng thái ban đầu"]
    S -->|"tùy quy tắc scope và loại thao tác"| P
```

Sơ đồ chỉ là bản đồ tư duy: lệnh nội bộ, subshell, script, hàm và chương trình bên ngoài có quy tắc riêng. **Điểm quan trọng:** shell cha, tiến trình con và phiên mở mới không phải một vùng trạng thái duy nhất.

## 3. Biến shell: đặt tên cho giá trị trong phiên

### 3.1. Trong Bash

```bash
project='lesson-07'
printf 'Dự án: %s\n' "$project"

count=3
printf 'Số mục: %s\n' "$count"

declare -p project count   # xem khai báo và giá trị
unset project              # xóa biến
```

Không đặt khoảng trắng hai bên `=` trong phép gán Bash: `project = demo` sẽ được hiểu như một lệnh tên `project` với các đối số `=` và `demo`. Dấu nháy kép quanh `"$project"` giúp giá trị có dấu cách không bị Bash tách từ hoặc mở rộng ký tự đại diện khi truyền vào lệnh.

Bash thường lưu biến dưới dạng chuỗi, đồng thời hỗ trợ thuộc tính và kiểu như số nguyên (`declare -i`), mảng chỉ số (`declare -a`) và mảng kết hợp (`declare -A`). Các chi tiết này hữu ích ở phần viết script, nhưng trước mắt hãy phân biệt **tên biến** với **giá trị của biến**.

```bash
workspace='My Projects'
printf '<%s>\n' "$workspace"  # một đối số: <My Projects>
```

Nếu biến chưa được định nghĩa, `"$workspace"` (khi không bật chế độ `nounset`) thường mở rộng thành chuỗi rỗng. Khi bật `set -u`, truy cập biến chưa được định nghĩa thường gây lỗi; vì vậy script cần chủ động kiểm tra hoặc cung cấp giá trị mặc định.

### 3.2. Trong PowerShell

```powershell
$project = 'lesson-07'
$count = 3
Write-Output "Dự án: $project; số mục: $count"

Get-Variable -Name project, count
Remove-Variable -Name project
```

Biến PowerShell có thể chứa số, chuỗi, đối tượng, mảng và nhiều loại .NET khác. Phần lớn cmdlet nhận đối tượng trực tiếp; PowerShell không áp dụng bước tách từ kiểu Bash lên giá trị của một biến khi truyền cho cmdlet.

Bạn có thể kiểm tra trạng thái mà không cần sửa nó:

```powershell
Get-Variable -Name ErrorActionPreference
Get-Variable -Name PSVersionTable
```

Lưu ý: `$PSVersionTable` là biến hệ thống chứa thông tin phiên bản; không dùng nó làm nơi lưu dữ liệu cá nhân.

## 4. Biến shell và biến môi trường không giống nhau

### 4.1. Bash: `export` quyết định điều gì được chuyển đi

```bash
local_note='chỉ trong shell'
export APP_MODE='development'

bash -c 'printf "APP_MODE=%s; local_note=%s\n" "$APP_MODE" "${local_note-<không có>}"'
```

Trong ví dụ, Bash con nhận `APP_MODE` qua môi trường do shell cha truyền cho tiến trình mới; `local_note` không được đánh dấu `export` nên không được truyền theo cách đó. Tên `local_note` ở đây chỉ là một biến thường; nó **không** phải từ khóa khai báo `local`.

Với Bash, có hai thao tác thường gặp:

```bash
export APP_MODE='development'    # gán và đưa biến vào môi trường con
export APP_MODE                  # đánh dấu export cho biến đã tồn tại
unset APP_MODE                   # bỏ biến ở phiên đang chạy
```

Một cách truyền giá trị chỉ cho một lần gọi chương trình:

```bash
APP_MODE=test bash -c 'printf "Chế độ: %s\n" "$APP_MODE"'
```

Giá trị tạm trong ví dụ được gắn vào môi trường của lần gọi `bash` này; không cần thay đổi `APP_MODE` lâu dài trong shell cha. **Cần phân biệt** một chương trình nhận giá trị môi trường với việc nó có thể sửa ngược môi trường của shell cha: tiến trình con không thể làm điều đó qua gán biến thông thường.

### 4.2. PowerShell: `$name` và `$env:NAME`

```powershell
$localNote = 'biến PowerShell'
$env:APP_MODE = 'development'

Get-Item Env:APP_MODE
Write-Output $env:APP_MODE
```

`$localNote` là biến trong hệ thống biến của PowerShell; `$env:APP_MODE` là biến môi trường của **tiến trình PowerShell**. Chương trình được khởi chạy từ phiên này thường nhận bản sao các biến môi trường thích hợp.

Để gỡ biến môi trường trong tiến trình hiện tại:

```powershell
Remove-Item Env:APP_MODE
```

Thay đổi bằng `$env:...` chỉ sửa môi trường tiến trình hiện tại và những tiến trình được khởi chạy sau đó có thể kế thừa nó. Nó không mặc nhiên ghi một biến môi trường bền vững vào cấu hình người dùng hoặc toàn hệ điều hành. Mặt khác, **biến môi trường tồn tại ở mức tiến trình**, vì vậy gọi một khối lệnh PowerShell ở child scope vẫn có thể làm thay đổi `$env:...` của cùng tiến trình, dù các biến PowerShell cục bộ không rò ra ngoài.

### 4.3. `PATH` cũng là trạng thái môi trường

`PATH` là một ví dụ nổi bật về biến môi trường ảnh hưởng cách shell tìm chương trình ngoài:

```bash
printf '%s\n' "$PATH"
command -v git
```

```powershell
$env:Path -split [IO.Path]::PathSeparator
Get-Command git -All
```

Khi sửa `PATH` trong phiên, những lệnh tìm kiếm sau đó có thể tìm thấy một chương trình khác. Việc thêm thư mục vào `PATH` nên dùng đường dẫn đã kiểm tra và cơ chế ghép đường dẫn đúng với hệ điều hành. Tránh ghi đè toàn bộ `PATH` khi chỉ muốn thêm một mục.

## 5. Tùy chọn shell và các thiết lập ảnh hưởng hành vi

### 5.1. Bash: `set`, `shopt` và trạng thái hiện tại

Bash có hai nhóm lệnh thiết lập phổ biến:

| Nhóm | Kiểm tra | Bật | Tắt | Ví dụ hành vi |
|---|---|---|---|---|
| Tùy chọn `set -o` | `set -o` | `set -o pipefail` | `set +o pipefail` | Cách tính trạng thái kết thúc pipeline |
| Tùy chọn `shopt` | `shopt` | `shopt -s nullglob` | `shopt -u nullglob` | Cách mở rộng mẫu file không khớp |

Thử tùy chọn trong **subshell** để không làm thay đổi phiên cha:

```bash
(
  set -o pipefail
  shopt -s nullglob
  printf 'Đã bật pipefail và nullglob trong subshell\n'
)
```

`pipefail` khiến trạng thái pipeline phản ánh lệnh thất bại phù hợp quy tắc Bash, thay vì chỉ lấy trạng thái của lệnh cuối như mặc định. `nullglob` làm mẫu glob không khớp tên file nào biến mất khi mở rộng, thay vì giữ nguyên chuỗi mẫu.

Các tùy chọn khác cần nhận biết:

- `set -u` (`nounset`): cảnh báo/lỗi khi mở rộng nhiều trường hợp biến chưa định nghĩa.
- `set -x` (`xtrace`): in dấu vết lệnh sau một số bước mở rộng; hữu ích khi gỡ lỗi, nhưng **có thể làm lộ giá trị nhạy cảm** vào log.
- `set -e` (`errexit`): có quy tắc ngoại lệ phụ thuộc ngữ cảnh `if`, `while`, `&&`, `||` và pipeline; đừng xem đây là cơ chế xử lý lỗi hoàn chỉnh.
- `set -o noclobber`: ngăn nhiều phép `>` vô tình ghi đè file đã tồn tại; không thay thế quy trình ghi file an toàn.

Các tùy chọn shell có thể làm thay đổi kết quả script mà không xuất hiện rõ trong dòng lệnh được chạy. Vì vậy, script quan trọng nên thiết lập rõ những tùy chọn mà nó dựa vào và chủ động kiểm tra trạng thái lệnh cần thiết.

### 5.2. PowerShell: tùy chọn và biến ưu tiên

PowerShell không dùng chung cơ chế `set -o` của Bash. Một số thiết lập hành vi đến từ lệnh quản lý chế độ hoặc biến ưu tiên (*preference variables*):

```powershell
Get-Variable ErrorActionPreference
Get-Variable DebugPreference

& {
    Set-StrictMode -Version Latest
    $ErrorActionPreference = 'Stop'
    Write-Output 'Thiết lập đang có hiệu lực trong scope của khối này'
}
```

`Set-StrictMode` khiến PowerShell nghiêm ngặt hơn với một số tình huống sử dụng biến/thuộc tính hoặc cú pháp. `$ErrorActionPreference` điều khiển phản ứng mặc định với **lỗi không kết thúc** của nhiều cmdlet: `'Stop'` thường chuyển các lỗi này thành lỗi kết thúc để có thể bắt bằng `try/catch`. Chúng không biến mọi mã thoát khác 0 của chương trình native thành ngoại lệ trong mọi phiên bản PowerShell.

`& { ... }` gọi script block trong **child scope**: thay đổi biến PowerShell cục bộ hoặc thiết lập scope như trong ví dụ thường chỉ có hiệu lực trong scope đó. Tuy nhiên, thao tác lên tài nguyên dùng chung, file, tiến trình, đối tượng mutable hoặc `$env:...` có thể vẫn để lại tác dụng sau khi scope kết thúc.

Ví dụ xử lý lỗi có kiểm soát:

```powershell
try {
    Get-Item -LiteralPath './file-khong-ton-tai-007.txt' -ErrorAction Stop
}
catch {
    Write-Output "Không đọc được file: $($_.Exception.Message)"
}
```

Đây là lỗi dự kiến cho mục đích học tập. Không cần thay đổi `$ErrorActionPreference` của toàn phiên chỉ để kiểm tra một lệnh: nhiều cmdlet hỗ trợ tham số `-ErrorAction` theo từng lần gọi.

## 6. Alias: tên viết tắt được shell nhớ

### 6.1. Bash: alias là thao tác thay thế khi phân tích lệnh

```bash
alias ll='ls -la'
alias ll
type -a ll
unalias ll
```

Trong phiên Bash tương tác, `ll` được thay bằng chuỗi `ls -la` theo quy tắc mở rộng alias. Alias chủ yếu thích hợp cho thao tác gõ tay. Có ba giới hạn cần lưu ý:

1. Alias **không phải hàm**: nó không có tham số đặt tên hoặc cấu trúc kiểm soát riêng.
2. Bash thường **không mở rộng alias trong shell không tương tác**, trừ khi bật `expand_aliases`; sự mở rộng còn diễn ra lúc **đọc/phân tích** lệnh, nên alias định nghĩa trong cùng một khối được đọc trước có thể chưa có tác dụng như mong muốn.
3. Alias là trạng thái của shell; không tự biến thành lệnh mà chương trình ngoài có thể gọi, cũng không tự tồn tại ở shell mới.

Ví dụ cấu hình alias thường đặt trong file khởi động thích hợp của shell tương tác; khi viết script, ưu tiên hàm hoặc lời gọi chương trình trực tiếp.

### 6.2. PowerShell: alias ánh xạ tên lệnh

```powershell
Set-Alias -Name ll007 -Value Get-ChildItem
Get-Alias -Name ll007
Get-Command ll007
ll007
Remove-Item Alias:ll007
```

Alias của PowerShell ánh xạ một tên sang tên lệnh khác, không phải một chuỗi lệnh kèm đối số tùy ý như alias Bash. Vì vậy, không dùng `Set-Alias` để nhúng cố định nhiều tham số hoặc pipeline; hãy viết hàm khi cần hành vi đó.

PowerShell có các alias dựng sẵn như `dir` hoặc `ls` trỏ đến cmdlet trong một số môi trường. Tên lệnh có thể bị alias hoặc function che khuất; dùng `Get-Command <tên> -All` để xem cách PowerShell phân giải tên.

## 7. Hàm: lệnh có tên, tham số và phạm vi

### 7.1. Hàm Bash

```bash
greet() {
  local person="${1:-bạn}"
  printf 'Xin chào, %s!\n' "$person"
}

greet 'Minh'
greet
type -a greet
unset -f greet
```

Trong Bash, `$1` là tham số vị trí thứ nhất của hàm; `${1:-bạn}` dùng `bạn` khi tham số thứ nhất không có hoặc rỗng. `local` tạo biến có phạm vi cục bộ cho hàm (và các hàm được gọi bên trong có thể nhìn thấy nó theo cơ chế phạm vi động của Bash). Nếu bỏ `local`, phép gán có thể vô tình sửa biến của shell đang gọi.

Hàm Bash chạy trong môi trường shell hiện tại trong trường hợp thông thường; vì thế nó có thể sửa biến, thư mục làm việc và tùy chọn của phiên:

```bash
project='outer'
change_project() {
  project='inner'
}
change_project
printf '%s\n' "$project"  # inner
unset -f change_project
unset project
```

Trong những ngữ cảnh dùng subshell hoặc pipeline, hàm có thể chạy trong một môi trường thực thi khác và thay đổi của nó không quay về shell cha. Bash hỗ trợ `export -f` cho một số trường hợp truyền định nghĩa hàm sang **Bash con**; đây là cơ chế riêng của Bash, không phải biến môi trường thông dụng mà mọi chương trình đều gọi như một hàm.

### 7.2. Hàm PowerShell

```powershell
function Show-Greeting {
    param([string]$Name = 'bạn')
    "Xin chào, $Name!"
}

Show-Greeting -Name 'Minh'
Show-Greeting
Get-Command Show-Greeting
Remove-Item Function:Show-Greeting
```

PowerShell hỗ trợ tham số có tên, kiểu dữ liệu, pipeline và cơ chế xử lý lỗi của các lệnh PowerShell. Hàm có scope cục bộ khi được gọi theo cách thông thường; việc gán một biến cùng tên trong hàm thường tạo/thay đổi biến ở scope cục bộ, trừ khi ghi rõ scope khác.

```powershell
$project = 'outer'
function Change-Project {
    $project = 'inner'
    Write-Output "Bên trong hàm: $project"
}
Change-Project
Write-Output "Bên ngoài hàm: $project" # outer
Remove-Item Function:Change-Project
Remove-Variable project
```

Đừng suy rằng mọi thay đổi từ hàm đều bị cô lập: hàm vẫn có thể sửa `$global:...`, `$env:...`, file hoặc đối tượng được chia sẻ. **Scope quản lý cách phân giải tên biến, không tạo một vùng cô lập hoàn toàn cho tất cả tác dụng phụ.**

## 8. Vòng đời trạng thái: phiên, scope, tiến trình và script

### 8.1. Bash: thực thi trực tiếp, subshell và source

| Cách thực thi | Ví dụ | Ảnh hưởng điển hình |
|---|---|---|
| Lệnh ngay trong shell hiện tại | `project=demo` | Biến còn ở phiên hiện tại sau lệnh. |
| Hàm thông thường | `my_function` | Có thể sửa biến shell cha; `local` hạn chế phạm vi biến. |
| Subshell | `( project=demo )` | Thay đổi biến shell chỉ tồn tại trong môi trường subshell. |
| Script chạy bởi Bash con | `bash ./script.sh` | Biến không export của shell cha không tự được chuyển tới script; thay đổi trong script không quay lại shell cha. |
| Nạp script vào shell hiện tại | `source ./settings.sh` hoặc `. ./settings.sh` | Các phép gán, định nghĩa hàm, alias và tùy chọn có thể tác động trực tiếp đến phiên đang dùng. |
| Chương trình ngoài | `python3 app.py` | Thường nhận môi trường được truyền cho tiến trình; không sửa ngược biến shell cha bằng phép gán thông thường. |

Kiểm tra subshell bằng đoạn lệnh tự chứa:

```bash
state='ngoài'
(
  state='trong'
  set -o noclobber
  printf 'Bên trong subshell: %s\n' "$state"
)
printf 'Bên ngoài subshell: %s\n' "$state"  # ngoài
unset state
```

Dấu `(...)` tạo môi trường subshell. Với pipeline, một số phần cũng có thể chạy trong subshell; Bash có ngoại lệ theo chế độ và tùy chọn như `lastpipe`. Vì vậy, không nên dựa vào việc tăng biến bên trong vòng lặp `while` nhận dữ liệu từ pipeline rồi mong nó luôn còn ở shell cha.

**Lưu ý với `source`:** nội dung script chạy trong phiên đang dùng, bao gồm cả thao tác đổi thư mục, sửa `PATH`, alias hoặc tùy chọn. Chỉ source file đã đọc và tin cậy. Nếu chỉ cần chạy một chương trình, gọi nó dưới dạng tiến trình riêng thường dễ kiểm soát tác dụng phụ hơn.

### 8.2. PowerShell: scope và môi trường tiến trình

PowerShell thường có các scope `Global`, `Script` và `Local`; một scope con có thể đọc biến ở scope cha nhưng phép gán biến thường tác động đến scope hiện tại. Có thể nêu rõ scope:

```powershell
$scriptValue = 'outer'
& {
    $scriptValue = 'inner'
    Write-Output "Trong child scope: $scriptValue"
}
Write-Output "Ngoài child scope: $scriptValue" # outer
Remove-Variable scriptValue
```

Hai cách gọi script block khác nhau:

```powershell
& { $lessonValue = 'chỉ trong child scope' }
$lessonValue  # thường không có giá trị mới ở scope cha

. { $lessonValue = 'trong scope hiện tại' }
$lessonValue  # trong scope hiện tại
Remove-Variable lessonValue
```

`&` là toán tử gọi trong child scope; `.` (dấu chấm theo sau là dấu cách) thực thi script block trong scope hiện tại, gọi là *dot sourcing*. Khi chạy file `.ps1`, `& ./script.ps1` hoặc gọi đường dẫn script thông thường tạo script scope; `. ./script.ps1` đưa định nghĩa và gán biến vào scope gọi hiện tại. Không source các script chưa biết nội dung.

Các scope là cơ chế quản lý **biến/alias/hàm của PowerShell**, trong khi `$env:` là môi trường của toàn tiến trình. Thực hành sau minh họa khác biệt và khôi phục giá trị môi trường khi xong:

```powershell
$previousEnv = $env:LP_LESSON_SESSION_007
try {
    $state = 'outside'
    & {
        $state = 'inside'
        $env:LP_LESSON_SESSION_007 = 'changed-in-child-scope'
    }
    Write-Output "Biến PowerShell: $state"          # outside
    Write-Output "Biến môi trường: $env:LP_LESSON_SESSION_007"
}
finally {
    if ($null -eq $previousEnv) {
        Remove-Item Env:LP_LESSON_SESSION_007 -ErrorAction SilentlyContinue
    } else {
        $env:LP_LESSON_SESSION_007 = $previousEnv
    }
    Remove-Variable state, previousEnv -ErrorAction SilentlyContinue
}
```

Đoạn trên chứng minh **child scope vẫn có thể thay đổi môi trường chung của tiến trình PowerShell**; đó là khác biệt quan trọng so với môi trường subshell Bash thường được tạo cho `(...)`.

## 9. Vì sao mở terminal mới thường không giữ thay đổi?

Trạng thái tạo bằng `project=demo`, `alias ll=...` hay `function ...` thường sống trong phiên shell hiện tại. Khi kết thúc tiến trình shell, những định nghĩa chỉ nằm trong bộ nhớ đó biến mất. Phiên mới có trạng thái ban đầu từ hệ điều hành, biến môi trường được kế thừa và các file cấu hình khởi động mà shell thực sự đọc.

| Thành phần | Bash | PowerShell |
|---|---|---|
| File cấu hình thường gặp | `~/.bashrc` cho Bash tương tác không login; file profile login như `~/.bash_profile` tùy trường hợp | Các file profile xác định qua `$PROFILE`, theo người dùng/host |
| Đọc lại cấu hình trong phiên | `source ~/.bashrc` (nếu file có và phù hợp) | `. $PROFILE` (nếu profile tồn tại và đã kiểm tra nội dung) |
| Bỏ qua profile khi chạy thử | `bash --noprofile --norc` để tránh nhiều cơ chế khởi tạo Bash | `pwsh -NoProfile` hoặc `powershell -NoProfile` |
| Phạm vi mặc định của một lần gán | Phiên shell hiện tại, trừ môi trường subshell | Scope PowerShell hiện tại |

Cách shell khởi động còn phụ thuộc chế độ **login/non-login**, **interactive/non-interactive**, bản phát hành và cách terminal/IDE khởi chạy shell. Đừng mặc định một file cấu hình cụ thể luôn được nạp trong mọi phiên.

Bạn có thể xem đường dẫn profile PowerShell mà không sửa file:

```powershell
$PROFILE
Test-Path -LiteralPath $PROFILE
```

Trong Bash, `printf '%s\n' "$-"` hiển thị các cờ trạng thái của shell; nếu chuỗi có `i`, shell đang tương tác. Kiểm tra bằng `shopt -q login_shell` nếu cần biết Bash có phải login shell hay không.

**Cấu hình bền vững là một quyết định riêng:** nếu muốn alias/hàm tự có mỗi lần mở phiên mới, hãy lưu vào đúng file cấu hình khởi động sau khi biết file nào được shell đọc. Với biến môi trường dùng cho ứng dụng, cần chọn nơi cấu hình phù hợp hệ điều hành và phạm vi yêu cầu; chỉnh biến trong một phiên không tự cập nhật cấu hình vĩnh viễn.

## 10. Thứ tự ưu tiên tên lệnh: alias và hàm có thể che lệnh ngoài

Một phiên có thể định nghĩa alias hoặc hàm trùng tên với lệnh có sẵn. Điều này làm thay đổi **lệnh nào thực sự được chạy**, ngay cả khi `PATH` không đổi.

Trong Bash:

```bash
type -a echo
type -a ls
command -v ls
```

`type -a` giúp liệt kê các cách phân giải tên mà Bash nhận biết: alias, hàm, builtin và đường dẫn chương trình. `command` có thể bỏ qua bước tìm hàm khi gọi tên lệnh; `builtin` yêu cầu dùng builtin nếu có. Cần hiểu ngữ cảnh alias vẫn có thể được mở rộng ở giai đoạn phân tích trước khi gọi `command`.

Trong PowerShell:

```powershell
Get-Command ls -All
Get-Command Get-ChildItem -All
Get-Alias | Select-Object -First 5 Name, Definition
```

Thứ tự phân giải tên lệnh của PowerShell thường ưu tiên **alias → function → cmdlet → chương trình ngoài**. `Get-Command -All` giúp phát hiện tên bị che khuất. Dùng tên đầy đủ của cmdlet hay đường dẫn chương trình khi cần hành vi rõ ràng trong script.

## 11. Thực hành có thể kiểm tra và hoàn tác

### Bài thực hành A: trạng thái Bash

Mở một Bash tương tác. Thực hiện trong subshell để các thay đổi không lưu lại ở phiên chính:

```bash
(
  lesson_var='temporary'
  export LP_SHELL_LESSON_MODE='practice'
  set -o pipefail
  shopt -s nullglob

  lesson_func() {
    local who="${1:-người học}"
    printf 'Xin chào %s; chế độ: %s\n' "$who" "$LP_SHELL_LESSON_MODE"
  }

  lesson_func 'Lan'
  declare -p lesson_var
  type -a lesson_func
  printf 'pipefail: '
  set -o | grep '^pipefail'
)

printf 'Sau subshell: <%s>\n' "${lesson_var-<không còn>}"
```

**Quan sát dự kiến:** trong subshell, biến, hàm và tùy chọn đều được nhận diện. Khi về shell cha, `lesson_var` không có giá trị mới; các chỉnh sửa chỉ thực hiện trong subshell không làm đổi trạng thái shell cha.

### Bài thực hành B: trạng thái PowerShell

```powershell
& {
    $lessonVar = 'temporary'
    Set-Alias -Name ll007 -Value Get-ChildItem

    function Show-Lesson {
        param([string]$Name)
        "Xin chào $Name"
    }

    Show-Lesson -Name 'Lan'
    Get-Alias -Name ll007
    Get-Command Show-Lesson
    Get-Variable lessonVar
}

Get-Command Show-Lesson -ErrorAction SilentlyContinue
Get-Alias -Name ll007 -ErrorAction SilentlyContinue
```

**Quan sát dự kiến:** trong khối `& { ... }`, alias, hàm và biến đều tồn tại; ngoài khối, các định nghĩa chỉ tạo trong child scope thường không còn khả dụng. Không cần ghi file hay sửa PowerShell profile.

### Bài thực hành C: xử lý lỗi phụ thuộc trạng thái

Giả sử script trên máy A chạy tốt nhưng máy B báo “command not found” hoặc “The term ... is not recognized”. Hãy kiểm tra theo thứ tự:

1. Tên gọi được phân giải thành alias, hàm, cmdlet, builtin hay chương trình ngoài?
2. Shell hiện tại là Bash hay PowerShell; có cùng phiên bản và chế độ khởi động không?
3. Những biến liên quan có tồn tại, nằm đúng scope và được export/truyền cho tiến trình con khi cần không?
4. Các tùy chọn xử lý glob, lỗi hoặc pipeline có khác nhau giữa hai phiên không?
5. Script có phụ thuộc vào alias/hàm từ file profile riêng của người dùng không?

Chỉ khi biết phần trạng thái nào khác nhau, bạn mới có cơ sở chỉnh script hoặc cấu hình.

## 12. Các lỗi phổ biến và cách tránh

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra/sửa |
|---|---|---|
| Biến in đúng ở shell hiện tại nhưng rỗng trong chương trình con | Bash chưa `export`; hoặc PowerShell chỉ tạo biến `$name`, không tạo `$env:NAME` | Kiểm tra `export -p` hoặc `Env:`; chuyển giá trị qua tham số nếu thích hợp |
| Biến thay đổi trong vòng lặp pipeline Bash nhưng bên ngoài không đổi | Vòng lặp chạy trong subshell do pipeline | Kiểm tra vị trí thực thi; cân nhắc chuyển hướng đầu vào hoặc cấu trúc không phụ thuộc thay đổi xuyên subshell |
| Alias gõ tay chạy, nhưng trong script Bash không hoạt động | Bash không tương tác thường không bật mở rộng alias; alias mở rộng lúc phân tích | Dùng hàm hoặc lệnh đầy đủ trong script |
| Hàm PowerShell đặt biến nhưng ngoài hàm vẫn là giá trị cũ | Hàm có scope cục bộ | Trả kết quả từ hàm và gán tại nơi gọi; chỉ dùng scope rõ ràng khi cần |
| Thay đổi `$env:...` bên trong `& { }` vẫn còn sau đó | Biến môi trường thuộc tiến trình, không chỉ scope PowerShell | Lưu giá trị cũ và khôi phục sau thử nghiệm |
| Mở terminal mới thì mất alias hoặc hàm | Định nghĩa chỉ trong phiên cũ | Lưu vào đúng profile nếu cần dùng lâu dài |
| Script chỉ chạy trên máy của tác giả | Phụ thuộc biến, tùy chọn, alias hoặc phiên bản shell không được khai báo | Kiểm tra điều kiện đầu vào và thiết lập trạng thái rõ ràng trong script |
| Lệnh `PATH` trỏ đến chương trình ngoài ý muốn | Thứ tự thư mục hoặc tên bị alias/hàm che | Bash: `type -a`; PowerShell: `Get-Command -All` |

Khi tự động hóa, tránh in giá trị bí mật vào log, tránh `set -x` trong đoạn xử lý secret, và không đặt token vào profile chỉ để tiện gõ. Các lệnh và script đã được kiểm tra nên khởi tạo đủ trạng thái cần dùng, truyền đầu vào minh bạch và trả mã thoát có thể kiểm chứng.

## 13. Câu hỏi tự đánh giá

1. Bash có biến `token='abc'` nhưng một lệnh `bash -c 'echo "$token"'` không thấy giá trị. Vì sao? Có hai cách truyền giá trị nào phù hợp?
2. `export` có làm biến Bash tự tồn tại sau khi đóng terminal và mở lại không?
3. Bash alias khác hàm ở điểm nào khi cần tham số và logic điều kiện?
4. Khi bật `set -o pipefail` trong `(...)`, tùy chọn đó có tự tồn tại ở shell cha không?
5. PowerShell dùng `$mode` và `$env:MODE` khác nhau như thế nào?
6. Sau khi gọi `& { $value = 'new' }`, vì sao `$value` ở scope cha có thể không thay đổi, trong khi `$env:MODE` chỉnh trong khối vẫn có hiệu lực?
7. Khi script chạy khác giữa hai máy, vì sao cần kiểm tra alias, hàm và tùy chọn trước khi sửa logic nghiệp vụ?

**Gợi ý trả lời:** (1) Biến Bash chưa được export; có thể `export` khi thực sự cần hoặc truyền qua đối số; (2) không; (3) alias là thay thế tên/cú pháp, hàm có cấu trúc và tham số; (4) không; (5) biến PowerShell so với môi trường tiến trình; (6) scope PowerShell khác môi trường chung của tiến trình; (7) vì trạng thái phiên có thể thay đổi đối số, cách phân giải lệnh hoặc cách xử lý lỗi.

Một phiên shell là **môi trường thực thi có trạng thái**. Biến giữ dữ liệu, tùy chọn điều khiển hành vi, alias đổi cách gọi lệnh và hàm đóng gói thao tác. Khi hiểu phạm vi của từng loại trạng thái cùng sự khác biệt giữa Bash và PowerShell, bạn có thể tạo script nhất quán, hạn chế tác dụng phụ và kiểm tra được kết quả trong các phiên làm việc khác nhau.
