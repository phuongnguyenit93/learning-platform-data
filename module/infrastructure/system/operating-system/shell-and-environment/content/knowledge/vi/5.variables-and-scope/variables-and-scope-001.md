# Biến của shell và biến môi trường

Khi dùng dòng lệnh, ta thường viết `PROJECT=demo`, `export PATH=...`, `$HOME`, `$env:PATH` hoặc `set NAME=value`. Những cú pháp này có điểm chung là **đặt tên cho một giá trị**, nhưng chúng không cùng phạm vi hoạt động. Một giá trị chỉ tồn tại trong shell hiện tại chưa chắc được chương trình con nhìn thấy; ngược lại, một chương trình con có nhận được biến môi trường cũng không thể tự sửa biến của shell cha.

Bài thuộc chương **Biến và phạm vi** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Trọng tâm là phân biệt **biến của shell (shell variable)** với **biến môi trường (environment variable)**, hiểu việc truyền dữ liệu giữa các tiến trình, và áp dụng quy tắc tương ứng trong Bash, PowerShell và Windows Command Prompt. Những kiến thức này liên kết trực tiếp với việc cấu hình `PATH`, đường dẫn, quoting, script, pipeline, mã thoát và tự động hóa trong terminal/IDE/CI.

## 1. Hai loại biến khác nhau ở đâu?

**Biến của shell** là tên và giá trị mà bản thân shell dùng để lưu trạng thái hoặc tính toán. **Biến môi trường** là các cặp tên–giá trị thuộc môi trường của một **tiến trình**, thường được cung cấp cho tiến trình mới khi nó được khởi chạy. Shell vừa là một chương trình có biến nội bộ, vừa là một tiến trình có môi trường.

| Tiêu chí | Biến shell | Biến môi trường |
| --- | --- | --- |
| Mục đích | Lưu dữ liệu phục vụ shell, hàm, script và logic điều khiển. | Cấu hình tiến trình và các chương trình được nó khởi chạy. |
| Ai có thể truy cập? | Shell đang sở hữu biến và những phạm vi/ngữ cảnh của shell theo quy tắc riêng. | Tiến trình sở hữu môi trường; tiến trình con thường nhận môi trường ban đầu do cha cung cấp. |
| Định dạng | Tùy shell: Bash có chuỗi, mảng, thuộc tính biến; PowerShell có đối tượng .NET. | Thường là chuỗi tên–giá trị theo giao diện hệ điều hành; không tự mang cấu trúc đối tượng PowerShell. |
| Có tự truyền tới chương trình mới? | **Không nhất thiết**; cần cơ chế xuất biến hoặc đưa biến vào môi trường của con. | **Thông thường có**, nếu bên khởi chạy không lọc/thay thế môi trường. |
| Con sửa biến thì cha có đổi theo? | Không tự động. | Không tự động. |
| Lưu vĩnh viễn sau khi đóng terminal? | Không mặc định. | Không mặc định; phụ thuộc cấu hình người dùng, hệ thống hoặc nơi khởi tạo tiến trình. |

Không nên hiểu “biến môi trường” là một kho chung toàn hệ thống luôn cập nhật tức thì. **Mỗi tiến trình có môi trường riêng**. Khi tạo tiến trình con, hệ điều hành và chương trình khởi chạy thường cung cấp cho con một tập giá trị ban đầu. Sau đó hai tiến trình có thể thay đổi các giá trị của mình độc lập.

### Hình dung quan hệ cha – con

```mermaid
flowchart TD
    A["Shell cha<br/>biến nội bộ: COUNT=3<br/>môi trường: MODE=dev"] -->|"Khởi chạy, truyền môi trường"| B["Chương trình con<br/>MODE=dev"]
    A -->|"Khởi chạy, truyền môi trường"| C["Shell con<br/>MODE=dev"]
    B -->|"Đổi MODE=prod trong chính tiến trình con"| D["MODE=prod tại con"]
    D -.->|"Không tự cập nhật ngược"| A
```

Trong sơ đồ, `COUNT` là biến riêng chưa được xuất; `MODE` được đưa vào môi trường. Shell con chạy như **một chương trình mới** không tự biết mọi biến nội bộ của shell cha. Tuy nhiên, trong Bash, một *subshell* được tạo bằng cách sao chép ngữ cảnh shell có thể thấy bản sao của biến chưa export; cần phân biệt trường hợp này với chạy một Bash mới bằng `bash -c`.

## 2. Bash: khai báo biến shell, xuất biến môi trường

Trong Bash, phép gán cơ bản có dạng `NAME=value`, **không có dấu cách quanh `=`**:

```bash
project_name=demo
retry_count=3
printf 'Dự án: %s, số lần thử: %s\n' "$project_name" "$retry_count"
```

Hai biến trên được lưu trong Bash hiện tại. Nếu chưa được đánh dấu xuất, chương trình con khởi chạy qua cơ chế môi trường thông thường **không nhận được** chúng.

Để xuất biến vào môi trường của chương trình con, dùng `export`:

```bash
APP_MODE=development
export APP_MODE
printf 'Giá trị trong Bash: %s\n' "$APP_MODE"
printenv APP_MODE
```

Có thể viết gọn `export APP_MODE=development`. Trong Bash, `export` đánh dấu biến để được đưa vào môi trường của những chương trình khởi chạy tiếp theo. Nó **không tạo một tiến trình mới** và không làm biến trở nên dùng chung giữa mọi terminal.

### Thí nghiệm chứng minh khác biệt

Toàn bộ ví dụ được đặt trong cặp `( ... )` để tránh lưu lại các biến thử nghiệm vào shell đang dùng:

```bash
(
  unset LESSON_SHELL_ONLY LESSON_ENV_SHARED

  LESSON_SHELL_ONLY='chi-bash-cha-biet'
  LESSON_ENV_SHARED='con-co-the-doc'
  export LESSON_ENV_SHARED

  printf 'Trong Bash cha: %s\n' "$LESSON_SHELL_ONLY"
  bash -c 'printf "Bash con: shell-only=[%s], exported=[%s]\n" "$LESSON_SHELL_ONLY" "$LESSON_ENV_SHARED"'
)
```

Giá trị `LESSON_SHELL_ONLY` trong Bash con thường rỗng vì nó không được export; `LESSON_ENV_SHARED` vẫn có giá trị vì Bash con nhận môi trường khi được khởi chạy. Ví dụ này chủ động `unset` hai tên trong subshell trước khi kiểm tra, tránh ảnh hưởng của giá trị đã tồn tại.

**Đừng nhầm với subshell sau:**

```bash
(
  lesson_local='duoc-sao-chep'
  ( printf 'Subshell lồng nhau thấy: %s\n' "$lesson_local" )
  bash -c 'printf "Bash mới nhận: [%s]\n" "$lesson_local"'
)
```

Biến chưa export có thể xuất hiện trong subshell lồng nhau vì Bash tạo ngữ cảnh con từ trạng thái shell. Trong khi đó, một `bash -c` mới khởi động nhận **môi trường đã export**, không nhận toàn bộ bảng biến nội bộ của Bash gọi nó.

### Xem biến và thuộc tính export

| Lệnh Bash | Tác dụng |
| --- | --- |
| `printf '%s\n' "$NAME"` | In giá trị biến trong shell hiện tại. |
| `declare -p NAME` | Xem khai báo và thuộc tính của một biến Bash, nếu biến có tồn tại. |
| `export -p` | Liệt kê các tên biến đang được đánh dấu xuất và giá trị của chúng. |
| `printenv NAME` | Đọc giá trị biến môi trường với tên xác định, nếu có. |
| `env` | Liệt kê môi trường mà `env` nhận được từ shell. |
| `unset NAME` | Xóa biến/tên trong shell hiện tại và không đưa nó vào môi trường các con về sau. |
| `export -n NAME` | Trong Bash, bỏ thuộc tính export nhưng giữ giá trị biến shell. |

Ví dụ về thuộc tính export:

```bash
(
  LESSON_FLAG='internal'
  declare -p LESSON_FLAG
  export LESSON_FLAG
  declare -p LESSON_FLAG
  export -n LESSON_FLAG
  declare -p LESSON_FLAG
)
```

`declare -p` cho thấy sự thay đổi thuộc tính xuất của biến. `export -n` là cú pháp Bash; khi viết script POSIX `sh`, không nên giả định mọi shell hỗ trợ cùng tập tùy chọn.

**Lưu ý an toàn:** `env`, `export -p` và các lệnh liệt kê tất cả biến có thể vô tình in token, mật khẩu hoặc khóa truy cập. Trong log CI và khi hỗ trợ từ xa, chỉ in **tên biến cần kiểm tra** hoặc kiểm tra sự hiện diện thay vì in giá trị bí mật.

## 3. Phạm vi theo tiến trình: con kế thừa, cha không bị sửa

Xét ba kiểu thay đổi trong Bash:

| Thao tác | Shell hiện tại | Chương trình con tạo sau đó |
| --- | --- | --- |
| `NAME=value` | Có biến `NAME` trong shell. | Không tự nhận `NAME` nếu biến chưa export. |
| `export NAME=value` | Có biến và thuộc tính export. | Thường nhận `NAME=value`. |
| `NAME=value command` | Phép gán tạm thời được đưa vào môi trường của lệnh ở vị trí đó (với lệnh ngoài). | Lệnh `command` nhận giá trị mới; thay đổi này không làm biến cha tồn tại lâu dài theo ví dụ lệnh ngoài. |
| `env NAME=value command` | Không tự thay biến trong shell cha. | `env` chạy `command` với môi trường có tên/giá trị chỉ định. |
| `unset NAME` | Xóa biến trong shell. | Con tạo **sau đó** không được truyền tên ấy từ shell qua môi trường. |

Ví dụ tạo môi trường **chỉ cho một lệnh ngoài**:

```bash
(
  unset LESSON_TEMP_MODE
  LESSON_TEMP_MODE=once bash -c 'printf "Con: %s\n" "$LESSON_TEMP_MODE"'
  printf 'Cha sau lệnh: [%s]\n' "$LESSON_TEMP_MODE"
)
```

Trong ví dụ này, tên `LESSON_TEMP_MODE` không tồn tại lâu dài ở shell gọi. Với các *special builtin* POSIX, quy tắc tồn tại của phép gán có thể khác; ở đây ta dùng chương trình ngoài `bash` để minh họa trường hợp nhất quán.

Một cách khác:

```bash
(
  unset LESSON_TEMP_MODE
  env LESSON_TEMP_MODE=once bash -c 'printf "Con: %s\n" "$LESSON_TEMP_MODE"'
  printf 'Cha sau lệnh: [%s]\n' "$LESSON_TEMP_MODE"
)
```

`env` là một chương trình/công cụ dùng để điều chỉnh môi trường khi gọi lệnh. Với nhiều hệ Unix-like, có thể dùng `env -u NAME command` để loại bỏ một tên khỏi môi trường của lệnh con, nhưng khả năng hỗ trợ tùy triển khai `env`.

### Vì sao lệnh con không thể thay biến của cha?

Một chương trình có thể đọc môi trường mà nó nhận và tự thay đổi môi trường của chính nó, chẳng hạn ứng dụng đọc `APP_MODE` rồi đặt lại `APP_MODE` nội bộ. Nhưng thay đổi đó **không truyền ngược** đến Bash cha.

```bash
(
  export LESSON_LEVEL=parent
  bash -c 'LESSON_LEVEL=child; export LESSON_LEVEL; printf "Trong con: %s\n" "$LESSON_LEVEL"'
  printf 'Trở lại cha: %s\n' "$LESSON_LEVEL"
)
```

Kết quả mong đợi: chương trình con in `child`; Bash cha vẫn in `parent`. Muốn chương trình ngoài cung cấp giá trị cho shell cha, cần một **cơ chế giao tiếp có chủ đích**: in ra stdout để shell gán, ghi tệp rồi đọc lại, hoặc giao thức IPC. Nó không thể “export ngược” vào môi trường cha chỉ bằng lệnh `export` chạy trong con.

Ví dụ nhận kết quả qua stdout:

```bash
result=$(bash -c 'printf "%s" computed-value')
printf 'Giá trị shell cha đã nhận: %s\n' "$result"
```

Bash cha chủ động nhận chuỗi do chương trình con xuất ra rồi gán cho biến của mình. Đây là **command substitution**, không phải môi trường tự đồng bộ; nhớ quote `"$result"` khi dùng giá trị có khoảng trắng hoặc ký tự đặc biệt.

## 4. Phạm vi biến trong hàm Bash và khi chạy script

Ngoài ranh giới tiến trình, shell còn có **phạm vi tên biến (variable scope)** do ngôn ngữ quy định. Trong Bash, phép gán biến bên trong hàm **mặc định có thể thay đổi biến của shell gọi**; dùng `local` để tạo biến có phạm vi cục bộ theo hàm.

```bash
(
  lesson_count=1

  change_global() {
    lesson_count=2
  }

  change_local() {
    local lesson_count=99
    printf 'Trong hàm local: %s\n' "$lesson_count"
  }

  change_global
  printf 'Sau change_global: %s\n' "$lesson_count"

  change_local
  printf 'Sau change_local: %s\n' "$lesson_count"
)
```

Giá trị sau `change_global` là `2`; `change_local` in `99` nhưng sau khi hàm kết thúc, `lesson_count` bên ngoài vẫn là `2`. Bash sử dụng cơ chế phạm vi cục bộ động (*dynamic scoping*) cho các biến `local`; nếu các hàm lồng nhau cùng truy cập tên biến, cần cân nhắc rõ nơi biến được định nghĩa.

### Chạy script và nạp script trong shell hiện tại

| Cách chạy trong Bash | Tiến trình/ngữ cảnh | Thay đổi biến có trở về shell gọi? |
| --- | --- | --- |
| `bash script.sh` | Bash mới được khởi chạy. | Không, dù script có `export`; đó là môi trường của tiến trình con. |
| `./script.sh` có shebang phù hợp | Thường chạy chương trình/script bên ngoài. | Không tự động. |
| `source ./script.sh` hoặc `. ./script.sh` | Chạy lệnh của script trong ngữ cảnh shell hiện tại. | Có thể sửa biến, hàm, thư mục, tùy nội dung script. |
| `( NAME=value; ... )` | Subshell tách trạng thái của Bash gọi. | Thay đổi không truyền ngược lên cha. |
| `{ NAME=value; ...; }` | Nhóm lệnh trong shell hiện tại trong trường hợp thông thường. | Có thể thay đổi trạng thái shell. |

`source` hữu ích khi cần nạp một tập biến/hàm vào phiên hiện tại. Tuy nhiên, `source` **thực thi mã shell**, không chỉ đọc các cặp khóa–giá trị; không source một tệp không đáng tin cậy.

Các lệnh trong pipeline cũng có thể chạy ở các tiến trình con/subshell. Ví dụ Bash:

```bash
(
  count=0
  printf 'one\n' | while IFS= read -r line; do
    count=1
  done
  printf 'Count ngoài pipeline: %s\n' "$count"
)
```

Ở cấu hình Bash mặc định, vòng `while` trong pipeline thường chạy trong subshell nên `count` bên ngoài vẫn là `0`. Có ngoại lệ tùy *job control* và tùy chọn `lastpipe`. Đây là lỗi thường gặp khi một biến “được gán trong vòng lặp” nhưng không giữ giá trị sau pipeline.

## 5. PowerShell: biến ngôn ngữ và biến môi trường là hai không gian tên

PowerShell có cú pháp và mô hình phạm vi khác Bash. Trong PowerShell:

- `$mode` là **biến PowerShell**. Giá trị có thể là chuỗi, số, mảng hoặc đối tượng .NET; biến này **không tự biến thành biến môi trường** của chương trình native.
- `$env:MODE` là truy cập **biến môi trường** của tiến trình PowerShell qua `Env:` provider.
- `$HOME`, `$PWD` và `$PID` là những **biến tự động PowerShell**; chúng không đồng nghĩa `$env:HOME`, `$env:PWD` hay `$env:PID`.
- `$global:name`, `$script:name` và `$local:name` chỉ định phạm vi biến PowerShell. Chúng không có nghĩa tự động export sang tiến trình con.

Ví dụ:

```powershell
$project = 'demo'                 # Biến PowerShell
$env:LESSON_PROJECT = 'demo'      # Biến môi trường của tiến trình
Write-Output $project
Write-Output $env:LESSON_PROJECT
Get-Variable project
Get-Item Env:LESSON_PROJECT
Remove-Item Env:LESSON_PROJECT
```

`Remove-Item Env:LESSON_PROJECT` xóa tên môi trường của tiến trình hiện tại; nó **không xóa** biến PowerShell `$project`. Với ví dụ thực hành, nên chọn tên riêng chưa được ứng dụng khác dùng.

### Quan sát không gian tên trong PowerShell

| Cú pháp/lệnh | Ý nghĩa |
| --- | --- |
| `$name` | Đọc biến PowerShell trong phạm vi phù hợp. |
| `Get-Variable name` | Xem biến PowerShell và thông tin liên quan. |
| `Remove-Variable name` | Xóa một biến PowerShell theo phạm vi được áp dụng. |
| `$env:NAME` | Đọc/ghi biến môi trường của tiến trình. |
| `Get-Item Env:NAME` | Xem biến môi trường có tên cụ thể. |
| `Get-ChildItem Env:` | Liệt kê biến môi trường; cẩn trọng với thông tin nhạy cảm. |
| `Remove-Item Env:NAME` | Xóa biến môi trường tại tiến trình PowerShell. |
| `[Environment]::GetEnvironmentVariable('NAME', 'Process')` | Đọc biến môi trường ở phạm vi tiến trình bằng .NET. |

Trên **Windows**, tên biến môi trường thường được xử lý không phân biệt chữ hoa–thường; trên **Linux/macOS**, chúng thường phân biệt chữ hoa–thường. Vì vậy `$env:Path` và `$env:PATH` có thể tương đương trên Windows nhưng không nên giả định tương đương trên Unix-like.

### Một chương trình con có nhận `$project` không?

Trong PowerShell trên Windows, có thể dùng ví dụ có khôi phục giá trị môi trường ban đầu để quan sát:

```powershell
$project = 'only-powershell-variable'
$prior = [Environment]::GetEnvironmentVariable('LESSON_SHARED_MODE', 'Process')

try {
    $env:LESSON_SHARED_MODE = 'visible-to-child'
    cmd.exe /c 'set LESSON_SHARED_MODE'
    Write-Output "Biến PowerShell: $project"
}
finally {
    [Environment]::SetEnvironmentVariable('LESSON_SHARED_MODE', $prior, 'Process')
}
```

`cmd.exe` là chương trình ngoài và có thể đọc `LESSON_SHARED_MODE` do PowerShell đặt trong môi trường. Biến `$project` vẫn là biến PowerShell; nó không được gửi sang `cmd.exe` theo cách đó. Phần `finally` khôi phục giá trị môi trường cũ kể cả khi có lỗi. Ví dụ dùng `cmd.exe` nên chạy trên Windows; trên Linux/macOS có thể dùng chương trình ngoài `printenv LESSON_SHARED_MODE` nếu đã cài.

### Phạm vi biến và hàm PowerShell

PowerShell tạo phạm vi mới cho nhiều cách gọi function và script. Có thể minh họa:

```powershell
$lessonValue = 'ngoai-ham'

function Invoke-LessonScope {
    $lessonValue = 'trong-ham'
    "Trong hàm: $lessonValue"
}

Invoke-LessonScope
"Ngoài hàm: $lessonValue"
Remove-Item Function:Invoke-LessonScope
```

Trong lời gọi hàm thông thường, phép gán `$lessonValue` tạo/cập nhật biến ở phạm vi hàm; sau khi hàm kết thúc, giá trị ở phạm vi gọi vẫn là `ngoai-ham`. Nếu muốn cố ý thay đổi biến ở phạm vi cao hơn, PowerShell có cú pháp như `$script:lessonValue` hoặc `$global:lessonValue`, nhưng việc sử dụng biến toàn cục cần được kiểm soát vì gây tác động lên các lệnh khác trong phiên.

**Đặc biệt:** chạy một file `.\demo.ps1` trong PowerShell thường thực thi trong **cùng tiến trình PowerShell** nhưng ở *script scope* riêng. Dùng **dot-sourcing** `. .\demo.ps1` (dấu chấm, khoảng trắng, đường dẫn) để chạy trong phạm vi gọi nếu chủ đích muốn các định nghĩa/biến của script tác động tới caller. Đừng nhầm *script scope* với tiến trình con.

### PowerShell và môi trường ở phạm vi Process/User/Machine

Trên Windows, .NET có thể đọc hoặc ghi biến môi trường theo phạm vi `Process`, `User` hoặc `Machine`. Chẳng hạn:

```powershell
[Environment]::GetEnvironmentVariable('PATH', 'Process')
[Environment]::GetEnvironmentVariable('PATH', 'User')
[Environment]::GetEnvironmentVariable('PATH', 'Machine')
```

Các giá trị này không nhất thiết giống nhau: môi trường của tiến trình đã được hình thành khi tiến trình khởi chạy, và có thể đã bị thay đổi thêm. Phạm vi `User` và `Machine` dùng cơ chế lưu cấu hình môi trường của Windows; trên Linux/macOS, cách quản lý môi trường và tính lâu dài khác, không áp dụng nguyên xi ba tầng này.

Không nên gọi phương thức ghi biến vào phạm vi `User` hoặc `Machine` chỉ để thử nghiệm bài học, vì nó có thể ảnh hưởng những phiên làm việc sau hoặc ứng dụng khác.

## 6. Windows Command Prompt: `set` và `setx`

Trong **`cmd.exe`**, phần lớn biến được truy cập bằng cú pháp `%NAME%`; lệnh `set` đặt biến môi trường cho **tiến trình cmd hiện tại** và các chương trình con được tạo sau đó:

```bat
set "LESSON_MODE=development"
echo %LESSON_MODE%
cmd /c set LESSON_MODE
set "LESSON_MODE="
```

`set "NAME=value"` là cách viết giúp hạn chế khoảng trắng thừa ngoài giá trị. Lệnh `cmd /c set LESSON_MODE` tạo một `cmd.exe` con để in biến môi trường được truyền xuống. Lệnh cuối xóa biến `LESSON_MODE` khỏi môi trường của cmd hiện tại. Nếu tên này đã có giá trị quan trọng từ trước, hãy lưu và khôi phục theo quy tắc batch phù hợp thay vì xóa.

Trong batch, `setlocal` và `endlocal` cho phép cô lập thay đổi môi trường trong phạm vi tệp batch:

```bat
@echo off
setlocal
set "LESSON_BUILD_MODE=temporary"
echo Trong batch: %LESSON_BUILD_MODE%
endlocal
```

Sau `endlocal`, các thay đổi môi trường được thực hiện trong phạm vi `setlocal` được hoàn tác. Nếu không đóng bằng `endlocal`, batch vẫn tự khôi phục khi kết thúc trong những trường hợp thông thường. Quy tắc này khác với `local` của Bash và scope của PowerShell.

Lệnh **`setx`** trên Windows dùng để lưu biến môi trường ở cấu hình người dùng hoặc hệ thống để **các tiến trình được tạo trong tương lai** có thể nhận giá trị mới. Nó **không cập nhật tự động môi trường của chính cửa sổ cmd/PowerShell hiện tại**. Không dùng `setx` một cách tùy tiện cho `PATH`: việc ghi giá trị có thể làm mất cấu trúc động hoặc gây thay đổi ngoài dự tính ở các phiên sau.

### Bảng cú pháp thường dùng

| Nhu cầu | Bash | PowerShell | `cmd.exe` |
| --- | --- | --- | --- |
| Tạo biến chỉ phục vụ shell | `name=value` | `$name = 'value'` | Biến `set` là biến môi trường của cmd. |
| Đặt biến môi trường | `export NAME=value` | `$env:NAME = 'value'` | `set "NAME=value"` |
| Đọc biến shell | `printf '%s\n' "$name"` | `$name` | Không có không gian tên biến shell riêng tương đương Bash. |
| Đọc biến môi trường | `printf '%s\n' "$NAME"` / `printenv NAME` | `$env:NAME` | `echo %NAME%` |
| Xóa biến | `unset NAME` | `Remove-Item Env:NAME` hoặc `Remove-Variable name` tùy loại | `set "NAME="` |
| Chỉ truyền cho một lệnh | `NAME=value command` hoặc `env NAME=value command` | Tạo môi trường theo `Start-Process`/API hoặc đặt tạm rồi khôi phục | `setlocal` và `endlocal` trong batch |
| Cách cô lập thay đổi | Subshell `( ... )` hoặc tiến trình riêng. | Phạm vi biến trong hàm/script; môi trường cần được lưu và khôi phục hoặc chạy tiến trình mới. | `setlocal`/`endlocal`. |

Mọi lệnh trong bảng phải được thực thi trong **đúng shell**; ký hiệu `$env:NAME` của PowerShell không phải phép lấy biến môi trường trong Bash.

## 7. Biến môi trường và `PATH`

`PATH` là ví dụ điển hình của biến môi trường: shell và chương trình sử dụng nó trong quá trình tìm executable. Thay đổi `PATH` trong một phiên có thể ảnh hưởng **lệnh được chọn khi gõ tên trần**, và các tiến trình con tạo sau đó thường nhận `PATH` mới.

Trên Unix-like, các thư mục trong `PATH` được phân tách bằng dấu **`:`**. Trong Windows, thường là dấu **`;`**. Thay đổi sai có thể khiến lệnh đang dùng không tìm thấy, hoặc vô tình ưu tiên một executable khác có cùng tên.

Ví dụ Bash, **chỉ in giá trị dự kiến** mà không thay đổi biến:

```bash
tool_dir="$HOME/bin"
printf 'PATH nếu thêm thư mục: %s:%s\n' "$tool_dir" "$PATH"
```

Nếu thực sự cần áp dụng cho phiên Bash:

```bash
export PATH="$HOME/bin:$PATH"
```

Lệnh này thêm `$HOME/bin` ở đầu danh sách tìm executable của phiên hiện tại và tiến trình con. Chỉ làm vậy khi thư mục được kiểm soát và đường dẫn có lý do rõ ràng; đưa thư mục có thể ghi bởi nguồn không tin cậy vào đầu `PATH` có thể khiến chạy nhầm executable.

Ví dụ PowerShell để **hiển thị** một giá trị `PATH` dự kiến theo nền tảng:

```powershell
$toolDir = Join-Path $HOME 'bin'
$separator = [IO.Path]::PathSeparator
"PATH dự kiến: $toolDir$separator$env:PATH"
```

`[IO.Path]::PathSeparator` lấy ký tự phân tách danh sách đường dẫn phù hợp với nền tảng đang chạy PowerShell. Để ghi `PATH` cho tiến trình hiện tại, dùng `$env:PATH = ...` sau khi đã kiểm tra kỹ; phiên khác đang mở sẽ không tự nhận thay đổi.

## 8. Thời điểm biến tồn tại và cấu hình lâu dài

Một biến được gán trong terminal thường chỉ còn hiệu lực trong **tiến trình shell đó** và những tiến trình con mà nó khởi chạy. Đóng terminal, đăng nhập lại hoặc chạy một job CI khác có thể tạo một shell có môi trường mới.

Cần phân biệt ba tầng:

1. **Giá trị ở tiến trình hiện tại:** ví dụ `export API_BASE_URL=...` trong Bash, `$env:API_BASE_URL=...` trong PowerShell, `set ...` trong cmd.
2. **Nguồn khởi tạo tiến trình:** terminal, IDE, trình quản lý dịch vụ, shell cha, SSH server, container runtime hoặc CI runner quyết định phần lớn môi trường ban đầu.
3. **Cấu hình được nạp khi tạo phiên mới:** cấu hình shell như `~/.bashrc` và profile phù hợp, tệp cấu hình người dùng/hệ thống, environment của container/job hoặc cấu hình Windows.

Trong Bash, file cấu hình được đọc phụ thuộc loại shell: *interactive/login/non-login*. `~/.bashrc` thường dành cho Bash tương tác không phải login, nhưng môi trường thực tế và script cấu hình có thể khác. Một thay đổi trong `~/.bashrc` không tự xuất hiện ở một tiến trình CI không nạp file đó.

Với PowerShell, profile như `$PROFILE` có thể chạy lệnh thiết lập biến khi một phiên mới bắt đầu, trừ khi chế độ khởi chạy bỏ qua profile (chẳng hạn `-NoProfile`). Biến môi trường của tiến trình này vẫn độc lập với biến của những cửa sổ đã khởi chạy trước đó.

### File `.env` không phải phép màu

Nhiều ứng dụng dùng file `.env` để cấu hình. **Bash, PowerShell và hệ điều hành không tự động đọc mọi file có tên `.env`**. Ứng dụng hoặc công cụ cần chủ động nạp file theo cú pháp của nó.

Đừng mặc định có thể gọi `source .env` trong Bash để đọc bất kỳ file `.env`: `source` thực thi **mã shell**, còn định dạng `.env` ở các framework có thể khác Bash và có thể chứa dữ liệu không đáng tin cậy. Nên sử dụng trình nạp cấu hình tương ứng với ứng dụng.

## 9. Quoting, kiểu dữ liệu và lỗi thường gặp

### Biến trong Bash thường được dùng như chuỗi

Bash có mảng và thuộc tính số nguyên, nhưng phần lớn biến môi trường thông thường là **chuỗi**. Không nên giả định một chương trình con nhận được mảng hoặc đối tượng như trong tiến trình cha.

```bash
message='hello world'
printf 'Đúng một đối số: [%s]\n' "$message"
printf 'Giữ nguyên ký hiệu: %s\n' '$message'
```

Trong Bash, `"$message"` mở rộng biến bên trong nháy kép và giữ giá trị thành một đối số. Nháy đơn `'$message'` giữ nguyên ký tự đô la. Nếu dùng `$message` không quote ở vị trí đối số, Bash có thể thực hiện **word splitting** và pathname expansion ngoài dự tính.

Cú pháp gán của Bash cũng khác PowerShell:

```bash
TEAM_NAME='platform'
export TEAM_NAME
printf '%s\n' "$TEAM_NAME"
```

`TEAM_NAME = platform` có khoảng trắng quanh dấu `=` sẽ bị Bash hiểu như yêu cầu chạy lệnh tên `TEAM_NAME` với đối số, chứ không phải phép gán biến hợp lệ.

### PowerShell lưu đối tượng và nội suy chuỗi

```powershell
$count = 3
$items = @('alpha', 'beta')
$mode = 'dev'
Write-Output "Mode: $mode"
Write-Output 'Mode: $mode'
```

`$count` là số, `$items` là mảng và `$mode` là chuỗi. Dấu nháy kép cho phép nội suy biến, còn nháy đơn giữ nguyên văn bản. Khi truyền dữ liệu cho **chương trình ngoài**, cần hiểu PowerShell chuyển các giá trị thành chuỗi đối số như thế nào; đối tượng .NET không tự được truyền nguyên vẹn qua môi trường.

Với đối tượng hoặc biểu thức phức tạp trong chuỗi PowerShell, có thể dùng dạng `$($expression)`, ví dụ `"Process: $($PID)"`. Quy tắc này khác hoàn toàn cú pháp command substitution `$(...)` của Bash.

### Khi chương trình không nhìn thấy biến

Một lỗi phổ biến:

```bash
API_MODE=dev
bash -c 'printf "API_MODE=[%s]\n" "$API_MODE"'
```

Bash con thường in rỗng vì `API_MODE` chưa được export. Sửa theo mục đích:

```bash
export API_MODE=dev
bash -c 'printf "API_MODE=[%s]\n" "$API_MODE"'
```

Một trường hợp khác: đặt `$mode = 'dev'` trong PowerShell rồi chạy chương trình native mong nhận `MODE` từ môi trường. Cần chủ động đặt `$env:MODE` hoặc truyền đối số cấu hình chính thức cho chương trình đó.

## 10. An toàn và tính xác định trong tự động hóa

Biến môi trường tiện cho cấu hình, nhưng có những giới hạn quan trọng:

- **Đừng coi biến môi trường là kho bí mật an toàn tuyệt đối.** Ứng dụng con, công cụ chẩn đoán và một số cơ chế kiểm tra tiến trình có thể tiếp cận chúng; lệnh in môi trường hoặc log verbose dễ làm lộ dữ liệu. Với bí mật, ưu tiên cơ chế secret manager của nền tảng và chỉ cấp quyền tối thiểu.
- **Phân biệt tên biến có và không có giá trị.** Một biến được đặt thành chuỗi rỗng có thể khác biến hoàn toàn không tồn tại. API và shell có thể trả về giá trị khác nhau khi tra cứu.
- **Không tin mọi biến đều hợp lệ.** `HOME`, `PATH`, `TMPDIR`, `TEMP`, `LANG` hoặc biến cấu hình riêng có thể bị sửa, thiếu hoặc chứa đường dẫn không tồn tại. Kiểm tra trước khi dùng để ghi/xóa tệp.
- **Tránh ghi đè biến đang dùng của người khác.** Trong thử nghiệm, dùng tên riêng và khôi phục giá trị trước đó hoặc làm trong tiến trình con/subshell.
- **Cẩn thận với `PATH` và chương trình trùng tên.** Đưa thư mục không tin cậy lên đầu `PATH` tạo rủi ro chạy nhầm executable.
- **Đừng dựa vào môi trường tương tác khi chạy CI.** CI thường có user, home, thư mục làm việc và bộ biến riêng; cấu hình cần được khai báo rõ ở job và xác minh phạm vi được truyền.
- **Cẩn thận với dòng lệnh chứa bí mật.** Mã nguồn, lịch sử shell, lệnh in hoặc log CI có thể ghi lại giá trị nhạy cảm; không minh họa mật khẩu thật.

Ví dụ kiểm tra an toàn một biến cấu hình trong Bash **mà không in giá trị**:

```bash
if [ -n "$SERVICE_ENDPOINT" ]; then
  printf 'SERVICE_ENDPOINT đã được cấu hình và không rỗng\n'
else
  printf 'SERVICE_ENDPOINT chưa được cấu hình hoặc đang rỗng\n' >&2
fi
```

Dòng kiểm tra trên không phân biệt “chưa đặt” với “đã đặt nhưng rỗng”. Nếu cần phân biệt hai trạng thái đó trong Bash, có thể dùng phép kiểm tra sự tồn tại `[[ -v SERVICE_ENDPOINT ]]` (Bash hỗ trợ) thay vì chỉ kiểm tra chuỗi rỗng.

## 11. Quy trình xử lý lỗi cấu hình biến

Giả sử một script chạy đúng ở terminal nhưng ứng dụng trong CI lại báo thiếu `APP_MODE`. Có thể chẩn đoán theo thứ tự:

1. **Xác nhận shell và tiến trình:** script do Bash, PowerShell, cmd hay một executor khác chạy? Terminal đang gõ lệnh và CI job có phải cùng tiến trình/môi trường không?
2. **Phân biệt biến shell và biến môi trường:** Bash dùng `declare -p APP_MODE` và `printenv APP_MODE`; PowerShell dùng `Get-Variable` và `Get-Item Env:APP_MODE`, tùy loại biến.
3. **Xác định nơi gán biến:** trong chính tiến trình, script được source/dot-source, hay script được chạy như tiến trình khác? Có dùng `export` trong Bash hay `$env:` trong PowerShell không?
4. **Kiểm tra thứ tự khởi chạy:** biến được gán **trước** hay **sau** khi tạo tiến trình con? Một tiến trình đã khởi chạy không nhận thay đổi của cha về sau theo cơ chế kế thừa thông thường.
5. **Kiểm tra quoting, phân biệt hoa/thường và giá trị:** tên biến có khớp không, có bị quote sai hoặc tạo thành chuỗi rỗng không? Chú ý hệ Unix-like phân biệt hoa–thường.
6. **Kiểm tra nơi nạp cấu hình:** shell tương tác có đọc profile nhưng CI lại bỏ qua? Công cụ có thực sự đọc file `.env` hay chỉ nhận biến từ môi trường?
7. **Xác minh mà không lộ bí mật:** kiểm tra sự tồn tại hoặc giá trị giả lập; dùng đầu ra và mã thoát để chứng minh chương trình nhận cấu hình đúng.

Khi vấn đề liên quan đến `PATH`, cũng cần kiểm tra chương trình thực sự được phân giải bằng `type -a name` trong Bash hoặc `Get-Command name -All` trong PowerShell.

## 12. Bài thực hành

### Bài A — Biến shell và export trong Bash

Chạy trong Bash:

```bash
(
  unset LESSON_A LESSON_B
  LESSON_A='not-exported'
  export LESSON_B='exported'

  printf 'Cha A=%s; B=%s\n' "$LESSON_A" "$LESSON_B"
  bash -c 'printf "Con A=[%s], B=[%s]\n" "$LESSON_A" "$LESSON_B"'
)
```

Hãy dự đoán hai giá trị mà Bash con in, rồi giải thích điều gì thay đổi nếu thêm `export LESSON_A` trước lời gọi `bash -c`.

### Bài B — Phạm vi hàm và subshell trong Bash

```bash
(
  counter=1
  increase() { counter=2; }
  increase
  printf 'Sau hàm: %s\n' "$counter"

  ( counter=3; printf 'Trong subshell: %s\n' "$counter" )
  printf 'Sau subshell: %s\n' "$counter"
)
```

Câu hỏi: vì sao gán trong hàm có thể thay đổi `counter` của shell hiện tại, nhưng gán trong subshell không truyền ngược? Thử thêm `local counter=10` trong một hàm mới để quan sát giới hạn phạm vi.

### Bài C — PowerShell: hai loại biến khác nhau

```powershell
$lessonMode = 'internal'
$prior = [Environment]::GetEnvironmentVariable('LESSON_MODE', 'Process')

try {
    $env:LESSON_MODE = 'visible-child'
    Get-Variable lessonMode
    Get-Item Env:LESSON_MODE
    cmd.exe /c 'set LESSON_MODE'
}
finally {
    [Environment]::SetEnvironmentVariable('LESSON_MODE', $prior, 'Process')
}
```

Ví dụ dành cho PowerShell trên Windows. Hãy xác định biến nào là biến PowerShell, biến nào truyền tới `cmd.exe`; lý giải vì sao `$lessonMode` không tự thành biến môi trường.

### Bài D — CMD và thời gian tồn tại của biến

Lưu đoạn sau thành tệp batch `lesson-env.cmd`, rồi chạy từ Command Prompt. `setlocal` và `endlocal` áp dụng trong tệp batch:

```bat
@echo off
setlocal
set "LESSON_FLAG=inside"
echo %LESSON_FLAG%
cmd /c set LESSON_FLAG
endlocal
```

Hãy giải thích vai trò `setlocal`/`endlocal` và việc tạo `cmd.exe` con. Nếu cần xác minh sau `endlocal`, chạy thêm `set LESSON_FLAG`; nếu biến đã tồn tại từ trước, giá trị ban đầu có thể được khôi phục.

### Bài E — Tình huống CI

Một CI runner chạy:

```bash
API_ENDPOINT=https://example.invalid
bash -c 'printf "Endpoint=[%s]\n" "$API_ENDPOINT"'
```

Kết quả `Endpoint=[]`. Hãy trả lời:

1. Tại sao biến xuất hiện trong shell gọi nhưng không xuất hiện ở Bash con?
2. Cần sửa như thế nào nếu muốn chỉ lệnh `bash -c` nhận giá trị, và nếu muốn tất cả tiến trình con về sau nhận giá trị?
3. Nếu thay lệnh Bash bằng ứng dụng Java/Python, cơ chế truyền biến có khác về nguyên tắc không?
4. Có nên in mọi biến môi trường vào log CI để tìm nguyên nhân? Vì sao?

Sau bài học, bạn cần có thể trả lời chính xác **biến thuộc phạm vi shell hay môi trường của tiến trình**, **khi nào biến được đưa vào môi trường con**, và **việc gán/xóa có ảnh hưởng đến tiến trình nào**. Đó là nền tảng để viết script Bash/PowerShell có thể kiểm tra, cấu hình `PATH` đúng và xử lý các lỗi cấu hình xuất hiện trong quá trình tự động hóa.
