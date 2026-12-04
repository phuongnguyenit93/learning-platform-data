# Provider Env: và biến có tiền tố env

Trong PowerShell, một câu lệnh như `$env:APP_MODE = 'test'` có tác dụng khác với `$APP_MODE = 'test'`. Dấu `env:` không phải phần trang trí cho tên biến: nó trỏ đến **Environment provider**, nơi PowerShell trình bày các biến môi trường của **tiến trình đang chạy** dưới dạng một ổ đĩa logic `Env:`. Bạn có thể đọc một biến bằng `$env:APP_MODE` hoặc bằng những cmdlet làm việc với provider như `Get-Item Env:APP_MODE`; cả hai đều liên hệ tới environment của process hiện tại, chứ không phải một file trên ổ C:.

Bài nằm trong chương **PowerShell**, thuộc module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** về shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát, script, tiến trình và PATH. Đích học tập cụ thể là **“Provider Env: và biến có tiền tố env”**: hiểu ý nghĩa các cú pháp, đọc/ghi/xóa đúng biến, chọn phạm vi tác động và tránh nhầm PowerShell với Bash hoặc CMD.

**Sau bài này, bạn có thể:**

- Giải thích `Env:` là một **PowerShell drive (PSDrive)** do Environment provider cung cấp, không phải ổ đĩa vật lý hay registry.
- Phân biệt `$name`, `$env:NAME`, `Env:NAME` và `$PROFILE` theo cách dữ liệu được quản lý.
- Đọc biến qua `$env:NAME`, `Get-Item`, `Get-ChildItem`, `Test-Path` và `[Environment]::GetEnvironmentVariable`.
- Tạo, sửa, xóa biến **Process** qua cú pháp biến hoặc các cmdlet provider.
- Xử lý tên biến không phù hợp cú pháp tham chiếu đơn giản bằng cú pháp ngoặc nhọn hoặc đường dẫn literal.
- Biết quy tắc phân biệt hoa/thường trên Windows so với Linux/macOS.
- Hiểu khác biệt giữa không có biến, giá trị rỗng và giá trị khác rỗng, gồm lưu ý về phiên bản PowerShell.
- Giải thích quan hệ giữa process hiện tại, child process, User/Machine environment và PowerShell profile.
- Nối `PATH` theo dấu phân cách đúng nền tảng, có kiểm tra để không làm mất đường dẫn hiện có.
- Thực hành an toàn, phục hồi môi trường sau thử nghiệm và tránh lộ secret qua output/debug log.

## 1. Env: là gì?

PowerShell có các **provider** cung cấp một giao diện quản lý dữ liệu dạng cây/namespace nhất quán. FileSystem provider biểu diễn các file và thư mục; Environment provider biểu diễn **tập biến môi trường**.

~~~text
PowerShell
  |
  +-- FileSystem provider --> C:\, D:\ hoặc /home/...
  |
  +-- Environment provider --> Env:
  |                              |
  |                              +-- Path
  |                              +-- TEMP
  |                              +-- APP_MODE
  |
  +-- Variable provider ----> Variable:
  +-- Alias provider -------> Alias:
  +-- Function provider ----> Function:
~~~

Với `Env:`, một “item” đại diện cho một biến môi trường có **Name** và **Value**. PowerShell dùng chung các lệnh như `Get-Item` hoặc `Set-Item` cho nhiều provider, nhưng **ý nghĩa dữ liệu vẫn do provider quyết định**.

Ví dụ chỉ đọc:

~~~powershell
Get-PSDrive -Name Env
Get-PSProvider -PSProvider Environment
~~~

`Env:` thường xuất hiện trong phiên PowerShell như một PSDrive có tên `Env` được cung cấp bởi Environment provider. Đây **không phải thư mục trên đĩa, ổ đĩa mạng hoặc registry hive**.

### 1.1. Provider, PSDrive và item khác nhau

| Khái niệm | Trong bài này | Không nên hiểu là |
| --- | --- | --- |
| Provider | `Environment` | Một shell con chạy nền |
| PSDrive | `Env:` | Ổ C: hoặc thư mục thật |
| Item | `Env:APP_MODE` | File tên APP_MODE |
| Value | `'test'` | Nội dung được lưu tự động vào User registry |
| Variable expression | `$env:APP_MODE` | Biến PowerShell thông thường `$APP_MODE` |

Khi bạn gõ `Get-ChildItem Env:`, PowerShell liệt kê **biến môi trường của process**, không quét các file `.env` trên filesystem.

### 1.2. Vì sao cú pháp trông giống đường dẫn?

Các provider triển khai giao diện thống nhất để các cmdlet xử lý “item”, “child item”, “path”, “drive”. `Env:Path` là **provider path** bên trong PSDrive Env, khác với `C:\Tools` là filesystem path, dù cùng sử dụng lệnh `Get-Item`.

~~~powershell
# Hai provider, cùng tên cmdlet nhưng loại dữ liệu khác.
Get-Item -LiteralPath 'Env:Path'
Get-Item -LiteralPath $PSHOME
~~~

Lệnh thứ hai đọc metadata của directory `$PSHOME` trên filesystem, không truy cập environment variable.

## 2. $env:NAME là cách tham chiếu nhanh tới Environment provider

PowerShell có cú pháp dạng:

~~~powershell
$env:APP_MODE
~~~

Biểu thức này trả **giá trị** của environment variable `APP_MODE` trong process hiện tại, thường là một chuỗi, hoặc giá trị không tồn tại theo ngữ nghĩa runtime.

~~~powershell
$env:APP_MODE = 'development'
"Current APP_MODE = $env:APP_MODE"
~~~

Phép gán ở đây thay đổi **Process environment** của chính tiến trình PowerShell đang chạy. Các process khác đã mở trước đó không tự nhận giá trị mới, và phép gán này **không** ghi User/Machine environment lâu dài trên Windows.

### 2.1. Dấu đô la khác đường dẫn Env:

~~~powershell
# Lấy chuỗi giá trị trực tiếp:
$env:APP_MODE

# Lấy item từ provider:
Get-Item -LiteralPath 'Env:APP_MODE'
~~~

Lệnh `Get-Item` trả đối tượng có thông tin về biến; biểu thức `$env:APP_MODE` truy cập giá trị. Khi cần kiểm tra biến có tồn tại, đối tượng provider thường tiện hơn chỉ dùng điều kiện truthiness trên chuỗi.

### 2.2. Dùng trong chuỗi có nội suy

~~~powershell
$env:DEMO_ENV = 'ready'

# Double quotes: mở rộng biến:
"Status: $env:DEMO_ENV"

# Single quotes: giữ nguyên nội dung:
'Status: $env:DEMO_ENV'
~~~

Khi ghép thêm ký tự có thể khiến PowerShell hiểu nhầm phần tên biến, dùng ngoặc nhọn làm rõ phạm vi:

~~~powershell
"Value=${env:DEMO_ENV}; next=ok"
~~~

Từ `$env:NAME` đừng suy rằng tất cả shell đều sử dụng tiền tố này: Bash thường dùng `$NAME` hoặc `${NAME}`, CMD thường dùng `%NAME%`.

## 3. $NAME không giống $env:NAME

Một **PowerShell variable** thông thường nằm ở namespace biến của engine. Nó không tự biến thành environment variable của process.

~~~powershell
$APP_MODE = 'shell-variable'
$env:APP_MODE = 'environment-variable'

"PS variable: $APP_MODE"
"Environment: $env:APP_MODE"
~~~

Cả hai cùng tên `APP_MODE` nhưng lưu ở hai nơi khác nhau. Những lệnh chạy trong process con thường chỉ nhận **environment** phù hợp, không tự nhận mọi biến PowerShell của parent.

### 3.1. Variable: và Env: là hai provider khác nhau

~~~powershell
Get-Item -LiteralPath 'Variable:APP_MODE'
Get-Item -LiteralPath 'Env:APP_MODE'
~~~

| Cách tạo | Namespace | Có tự trở thành environment child? |
| --- | --- | --- |
| `$APP_MODE = 'a'` | PowerShell variable | Không |
| `Set-Variable -Name APP_MODE -Value 'a'` | PowerShell variable | Không |
| `$env:APP_MODE = 'a'` | Environment | Thường có cho child tạo sau đó |
| `Set-Item -LiteralPath Env:APP_MODE -Value 'a'` | Environment provider | Thường có cho child tạo sau đó |

Một biến như `$global:APP_MODE` chỉ chỉ định **scope của biến PowerShell**, không tương đương environment target Machine hoặc User. Từ “global” ở đây là phạm vi trong phiên/runspace PowerShell, **không phải toàn máy Windows**.

### 3.2. Không dùng set theo thói quen CMD

Trong PowerShell, `set` thông thường là alias cho `Set-Variable`:

~~~powershell
Get-Alias -Name set
~~~

Vì vậy gõ `set APP_MODE development` trong PowerShell **không tương đương** lệnh CMD `set "APP_MODE=development"`. Cách rõ ràng để đặt environment variable trong PowerShell là:

~~~powershell
$env:APP_MODE = 'development'
~~~

## 4. Đọc một environment item bằng Get-Item

~~~powershell
# Đọc một item theo đường dẫn Env:
Get-Item -LiteralPath 'Env:Path'

# Truy cập Name/Value:
$item = Get-Item -LiteralPath 'Env:Path'
$item.Name
$item.Value
~~~

`Get-Item` trả item đại diện biến, không trả một filesystem file. Nếu biến không tồn tại, `Get-Item` có thể phát lỗi “cannot find path” tùy `-ErrorAction`.

### 4.1. Đọc an toàn khi biến có thể chưa tồn tại

~~~powershell
$name = 'MYAPP_EXAMPLE_NOT_SET'

$item = Get-Item -LiteralPath "Env:$name" -ErrorAction SilentlyContinue

if ($null -eq $item) {
    'Not found in the current process environment'
}
else {
    'The variable exists in this process'
}
~~~

Không cần in `$item.Value` trong log khi giá trị có thể chứa token hoặc dữ liệu nhạy cảm. Ví dụ chỉ kiểm tra tồn tại.

### 4.2. Dùng Test-Path trước khi đọc

~~~powershell
if (Test-Path -LiteralPath 'Env:Path') {
    'The current process has a Path environment variable'
}
~~~

`Test-Path` kiểm tra sự tồn tại của item trong provider. Nó không khẳng định pathname được lưu trong biến `Path` là hợp lệ hoặc các executable trong PATH có thể chạy.

### 4.3. Lỗi đọc không đồng nghĩa biến rỗng

Một biến chưa có và một biến có chuỗi rỗng **có thể khác nhau**, tùy PowerShell version/provider. Không gộp hai trạng thái chỉ vì cả hai in ra một dòng trống; phần sau sẽ hướng dẫn kiểm tra tồn tại và ngữ nghĩa null/empty.

## 5. Liệt kê Env: với Get-ChildItem

~~~powershell
# Hiển thị các item environment của process hiện tại.
Get-ChildItem Env:
~~~

Kết quả là các object kiểu environment item (có `Name` và `Value`), dễ lọc, sắp xếp và truyền qua pipeline.

~~~powershell
# Liệt kê tên biến mà không in giá trị.
Get-ChildItem Env: |
    Sort-Object Name |
    Select-Object -ExpandProperty Name
~~~

Hoặc chỉ tìm các tên liên quan tới ứng dụng:

~~~powershell
Get-ChildItem Env: |
    Where-Object { $_.Name -like 'MYAPP_*' } |
    Select-Object Name
~~~

### 5.1. Cẩn thận khi chạy Get-ChildItem Env: trong CI

Environment có thể chứa access token, connection string, credential hoặc đường dẫn riêng tư. Lệnh `Get-ChildItem Env:` không đối số lọc mặc định có thể **hiển thị cả tên lẫn giá trị** lên terminal/log.

Để hỗ trợ chẩn đoán, chỉ xuất các trường được cho phép, chẳng hạn tên biến hoặc boolean “có/không”. Tránh ghi toàn bộ environment vào artifact CI, issue tracker hoặc đoạn chat công khai.

### 5.2. Có thể dùng gci, dir, ls?

Các alias như `gci` thường trỏ tới `Get-ChildItem`; cách hiển thị của alias như `dir` hoặc `ls` trong PowerShell có thể phụ thuộc phiên bản/profile và có thể che command native cùng tên.

Trong tài liệu và script cần dễ review, ưu tiên tên đầy đủ `Get-ChildItem Env:` để không nhầm với lệnh `ls` của Bash hoặc CMD `dir`.

## 6. Các thao tác provider và cú pháp giá trị

| Nhu cầu | Cách viết PowerShell | Loại kết quả |
| --- | --- | --- |
| Đọc giá trị | `$env:MYAPP_MODE` | Giá trị environment trong process |
| Đọc item | `Get-Item -LiteralPath 'Env:MYAPP_MODE'` | Đối tượng item |
| Kiểm tra tồn tại | `Test-Path -LiteralPath 'Env:MYAPP_MODE'` | Boolean |
| Liệt kê | `Get-ChildItem Env:` | Nhiều item |
| Gán Process | `$env:MYAPP_MODE = 'dev'` | Thay process hiện tại |
| Đặt item | `Set-Item -LiteralPath 'Env:MYAPP_MODE' -Value 'dev'` | Thay process hiện tại |
| Tạo item | `New-Item -Path 'Env:MYAPP_MODE' -Value 'dev'` | Tạo biến Process |
| Xóa item | `Remove-Item -LiteralPath 'Env:MYAPP_MODE'` | Xóa biến Process |

Bảng này mô tả **PowerShell provider**, không phải thao tác trên registry User/Machine. Nếu lưu lâu dài trên Windows là mục tiêu, phải dùng API/cơ chế cấu hình riêng và thực hiện với quyền phù hợp.

### 6.1. Không cần cd Env: để dùng các lệnh

~~~powershell
Get-ChildItem Env:
Get-Item Env:Path
~~~

Dù provider có hỗ trợ cách điều hướng quen thuộc của PSDrive, bạn không phải đổi current location sang `Env:` để đọc biến. Đặc biệt trong script, nên dùng **đường dẫn provider tường minh** vì lệnh tương đối phụ thuộc current location của PowerShell.
## 7. Tạo hoặc sửa biến bằng $env: và Set-Item

Hai cách phổ biến để đặt environment variable trong process hiện tại:

~~~powershell
$env:MYAPP_FEATURE = 'enabled'

Set-Item -LiteralPath 'Env:MYAPP_FEATURE' -Value 'disabled'

$env:MYAPP_FEATURE
~~~

Cả hai làm việc trên **environment của PowerShell process hiện tại**. Những process đã mở trước không tự nhận thay đổi; child được tạo sau thường kế thừa environment mới trừ khi launcher truyền một môi trường khác.

### 7.1. Set-Item dùng provider path

~~~powershell
$env:MYAPP_REGION = 'initial'
Set-Item -LiteralPath 'Env:MYAPP_REGION' -Value 'apac'
~~~

`Env:MYAPP_REGION` là path của Environment provider, không phải file hoặc biến `$MYAPP_REGION`. `-LiteralPath` hạn chế diễn giải wildcard trong tên biến.

Trái lại:

~~~powershell
Set-Variable -Name MYAPP_REGION -Value 'eu'
~~~

chỉ sửa **PowerShell variable**, không thay `$env:MYAPP_REGION`.

### 7.2. New-Item khi cần tạo một item mới

~~~powershell
# Tạo biến Process để minh họa.
New-Item -Path 'Env:MYAPP_SAMPLE' -Value 'first-value'
Get-Item -LiteralPath 'Env:MYAPP_SAMPLE'
~~~

Nếu item đã tồn tại, `New-Item` có thể phát lỗi theo provider/`-Force`. Khi cần cập nhật giá trị một biến đã biết, `Set-Item` hoặc `$env:NAME = ...` thường rõ hơn.

### 7.3. ErrorAction Stop giúp xử lý lỗi tường minh

~~~powershell
try {
    Set-Item -LiteralPath 'Env:MYAPP_SAMPLE' -Value 'updated' -ErrorAction Stop
    $result = Get-Item -LiteralPath 'Env:MYAPP_SAMPLE' -ErrorAction Stop
    "Updated to $($result.Value)"
}
catch {
    Write-Error "Cannot update variable: $($_.Exception.Message)"
}
~~~

Trong ví dụ, `Write-Error` có thể chỉ phát non-terminating error. Với script CI cần exit code nonzero, entry-point phải có hợp đồng rõ về `throw`/`exit`; không chỉ in lỗi rồi mặc định pipeline thành công.

## 8. Xóa một environment variable ở Process scope

~~~powershell
Remove-Item -LiteralPath 'Env:MYAPP_SAMPLE' -ErrorAction SilentlyContinue
Test-Path -LiteralPath 'Env:MYAPP_SAMPLE'
~~~

`Remove-Item Env:...` không xóa file trên đĩa và **không tự xóa biến đã lưu trong Windows User/Machine registry**.

### 8.1. Gán $null để xóa biến trong phiên

~~~powershell
$env:MYAPP_SAMPLE = 'temporary'

$env:MYAPP_SAMPLE = $null
~~~

Thao tác này chỉ ảnh hưởng **Process**. Nếu Windows User environment có cùng tên, một process mới từ nguồn môi trường phù hợp vẫn có thể nhận giá trị User đã lưu.

### 8.2. Xóa khác với chuỗi rỗng

~~~powershell
# Loại bỏ item:
$env:MYAPP_SAMPLE = $null

# Đặt giá trị rỗng:
$env:MYAPP_SAMPLE = ''
~~~

Hành vi gán **empty string** phụ thuộc phiên bản PowerShell. PowerShell 7.5 trở lên có hỗ trợ giữ biến tồn tại với giá trị rỗng trong những tình huống mà phiên bản trước có thể loại bỏ biến khi gán chuỗi rỗng. Không mặc định `''` và `$null` là đồng nghĩa trên mọi phiên bản.

### 8.3. Chỉ xóa item mình kiểm soát

~~~powershell
$name = 'MYAPP_SAMPLE'
$path = 'Env:' + $name

if (Test-Path -LiteralPath $path) {
    Remove-Item -LiteralPath $path -ErrorAction Stop
    'Removed in current process'
}
else {
    'Not present in current process'
}
~~~

Không áp dụng ví dụ xóa cho `Path`, `SystemRoot` hoặc `TEMP` ở terminal đang làm việc thật; các ứng dụng được gọi sau đó có thể mất khả năng tìm executable hoặc directory tạm.

## 9. Missing, empty và nonempty là ba trạng thái

| Trạng thái | Ý nghĩa | Cách kiểm tra |
| --- | --- | --- |
| **Absent** | Không được khai báo | `Test-Path Env:NAME` trả false |
| **Present, empty** | Có tên nhưng giá trị rỗng | `Test-Path` true, `Value` là `''` |
| **Present, nonempty** | Có giá trị khác rỗng | `Test-Path` true, `Value` khác `''` |

Trong PowerShell version hỗ trợ biến có giá trị rỗng:

~~~powershell
$name = 'MYAPP_OPTION'
$path = 'Env:' + $name

if (-not (Test-Path -LiteralPath $path)) {
    'Absent'
}
else {
    $item = Get-Item -LiteralPath $path -ErrorAction Stop
    if ($item.Value -eq '') {
        'Present and empty'
    }
    else {
        'Present and nonempty'
    }
}
~~~

### 9.1. Truthiness không là phép kiểm tra tồn tại

~~~powershell
if ($env:MYAPP_OPTION) {
    'Truthy value'
}
else {
    'Could be absent or empty'
}
~~~

Đây không phải bài kiểm tra tồn tại. Những chuỗi có nội dung như `'false'` cũng không tự chuyển thành boolean `$false` nếu chỉ dùng như giá trị cấu hình.

### 9.2. IsNullOrEmpty có mục đích riêng

~~~powershell
$value = $env:MYAPP_OPTION
[string]::IsNullOrEmpty($value)
~~~

Hàm trên trả true với cả null và chuỗi rỗng. Dùng khi ứng dụng cố ý coi hai trạng thái như nhau; nếu hợp đồng cần phân biệt, hãy kiểm tra `Test-Path`/`Get-Item` và PowerShell version.

## 10. Tên biến đặc biệt và LiteralPath

Không phải environment variable nào cũng chỉ gồm chữ và dấu gạch dưới. Trên Windows có tên quen thuộc chứa dấu ngoặc, như:

~~~text
ProgramFiles(x86)
~~~

Dùng biểu thức ngoặc nhọn hoặc API nhận tên string:

~~~powershell
# Cú pháp PowerShell cho tên chứa ký tự đặc biệt:
${env:ProgramFiles(x86)}

[Environment]::GetEnvironmentVariable('ProgramFiles(x86)', 'Process')

Get-Item -LiteralPath 'Env:ProgramFiles(x86)' -ErrorAction SilentlyContinue
~~~

Tên có dấu chấm cũng có thể được dùng qua provider:

~~~powershell
Set-Item -LiteralPath 'Env:MYAPP.CONFIG' -Value 'demo'
Get-Item -LiteralPath 'Env:MYAPP.CONFIG'
${env:MYAPP.CONFIG}
~~~

Cú pháp ngoặc nhọn phân định rõ tên biến; không tự thay tên của item được đọc. Không tạo tên kỳ lạ nếu không cần, vì nó có thể làm giảm tương thích giữa OS/shell.

### 10.1. Validate tên lấy từ input

~~~powershell
$name = 'MYAPP_CONFIG'

# Quy tắc của ví dụ, không phải giới hạn mọi environment name trên OS.
if ($name -notmatch '^[A-Za-z_][A-Za-z0-9_]*$') {
    throw 'Unsupported variable name'
}

$path = 'Env:' + $name
Get-Item -LiteralPath $path -ErrorAction SilentlyContinue
~~~

### 10.2. Không dùng Invoke-Expression

~~~powershell
# KHÔNG dùng với tên từ input không tin cậy:
# Invoke-Expression ('$env:' + $name)
~~~

Truyền tên dưới dạng string cho `-LiteralPath` hoặc `[Environment]::GetEnvironmentVariable`, không biến dữ liệu nhập thành code.

## 11. Phân biệt chữ hoa/thường trên Windows và Unix-like

Trên **Windows**, environment names thông thường **không phân biệt hoa/thường**:

~~~powershell
$env:MYAPP_MODE = 'windows'
$env:myapp_mode
$env:MyApp_Mode
~~~

Trên **Linux/macOS**, environment names thường **phân biệt hoa/thường**:

~~~powershell
# Chỉ minh họa khi chạy PowerShell trên Linux/macOS:
$env:MYAPP_MODE = 'uppercase'
$env:myapp_mode = 'lowercase'

"Upper = $env:MYAPP_MODE"
"Lower = $env:myapp_mode"
~~~

### 11.1. Một convention giúp tránh lỗi đa nền tảng

Chọn tên uppercase nhất quán. Không dùng `MYAPP_MODE` và `myapp_mode` như hai biến nghiệp vụ khác nhau nếu cần script chạy trên Windows và Unix-like.

### 11.2. Cùng hệ điều hành, hai shell vẫn khác cú pháp

PowerShell trên Linux dùng `$env:NAME`; Bash trên Linux dùng `$NAME` hoặc `${NAME}`. Cùng truy cập cơ chế môi trường OS nhưng **không có cú pháp ngôn ngữ giống nhau**.

## 12. Process environment không phải User/Machine persistence

`Env:` biểu diễn environment của **tiến trình PowerShell hiện tại**, không là giao diện tự động quản lý các giá trị registry User/Machine của Windows.

Trên Windows, .NET hỗ trợ đọc:

~~~powershell
[Environment]::GetEnvironmentVariable('MYAPP_MODE', 'Process')
[Environment]::GetEnvironmentVariable('MYAPP_MODE', 'User')
[Environment]::GetEnvironmentVariable('MYAPP_MODE', 'Machine')
~~~

Ba target có thể có **giá trị khác nhau** cho cùng một tên biến.

### 12.1. Vì sao Env: không tự cập nhật khi User variable được sửa?

Một process đã chạy giữ environment riêng. Ghi User/Machine configuration mới không tự ghi đè bản môi trường của PowerShell đang mở.

~~~powershell
# Chỉ đọc tồn tại, không làm lộ nội dung.
$current = [Environment]::GetEnvironmentVariable('MYAPP_MODE', 'Process')
$saved   = [Environment]::GetEnvironmentVariable('MYAPP_MODE', 'User')

"Process exists: $($null -ne $current)"
"User exists: $($null -ne $saved)"
~~~

### 12.2. Ghi User/Machine là hành động khác với provider Env:

~~~powershell
# CHỈ MINH HỌA - ghi User configuration trên Windows:
# [Environment]::SetEnvironmentVariable(
#     'MYAPP_MODE', 'production', 'User'
# )
~~~

Đừng chạy lệnh ghi `User`/`Machine` chỉ để học Env provider. Chúng có tác động lâu dài lên các process tương lai và có thể cần quyền quản trị khi ghi Machine.

Trên Linux/macOS, không giả định các target `User` và `Machine` của API .NET mang nghĩa **Windows registry persistence**. Cấu hình môi trường dài hạn phụ thuộc shell startup, login/session manager và service configuration.
## 13. PATH là một biến môi trường đặc biệt

`PATH` (trên Windows thường hiển thị `Path`) là danh sách directory giúp shell và OS tìm executable. Hai lệnh sau đọc **Process PATH** của PowerShell:

~~~powershell
$env:PATH
Get-Item -LiteralPath 'Env:PATH'
~~~

Chúng không trực tiếp đọc riêng User PATH/Machine PATH ở Windows.

### 13.1. Dấu phân cách theo OS

| OS | PATH separator | Ví dụ |
| --- | --- | --- |
| Windows | `;` | `C:\Windows\System32;C:\Tools\Bin` |
| Linux/macOS | `:` | `/usr/bin:/opt/myapp/bin` |

Không hard-code `;` trong PowerShell đa nền tảng:

~~~powershell
$separator = [IO.Path]::PathSeparator
$parts = $env:PATH -split [regex]::Escape([string]$separator)
~~~

Trên Unix-like, biến `PATH` khác biến `Path` do tên phân biệt hoa/thường; dùng `$env:PATH` trong code portable.

### 13.2. Thứ tự PATH ảnh hưởng command lookup

~~~powershell
Get-Command git -ErrorAction SilentlyContinue
Get-Command git -All -CommandType Application -ErrorAction SilentlyContinue
~~~

PowerShell còn có alias/function/cmdlet precedence. Có directory trong PATH **không chứng minh** executable mong muốn đang được chạy.

## 14. Chỉ chỉnh PATH của process và phục hồi sau thử

~~~powershell
$directory = Join-Path $HOME 'myapp-bin'

if (-not (Test-Path -LiteralPath $directory -PathType Container)) {
    throw "Directory does not exist: $directory"
}

$separator = [IO.Path]::PathSeparator
$originalPath = $env:PATH

try {
    $entries = @()
    if (-not [string]::IsNullOrEmpty($originalPath)) {
        $entries = @(([string]$originalPath) -split [regex]::Escape([string]$separator))
    }
    if ($entries -notcontains $directory) {
        $env:PATH = if ([string]::IsNullOrEmpty($originalPath)) {
            $directory
        }
        else {
            "$directory$separator$originalPath"
        }
    }

    'PATH was changed for this process only'
}
finally {
    $env:PATH = $originalPath
}
~~~

Đây là **mẫu minh họa cho directory đã xác minh**, không phải bộ chỉnh PATH production: chưa chuẩn hóa symlink/`..` hoặc xác minh ownership. Ví dụ đã có nhánh xử lý PATH gốc rỗng để tránh tạo entry rỗng khi nối chuỗi, và không ghi registry User/Machine.

### 14.1. Vì sao entry rỗng và directory không tin cậy nguy hiểm?

Trong nhiều cơ chế lookup Unix-like, entry PATH rỗng có thể khiến shell tìm executable ở **working directory**. Windows cũng có các bước tìm executable ngoài PATH tùy API. Không đặt directory do bên khác có quyền ghi lên đầu PATH của ứng dụng có quyền cao.

### 14.2. Không ghi Process PATH tổng hợp vào User PATH

~~~powershell
# KHÔNG KHUYẾN NGHỊ:
# [Environment]::SetEnvironmentVariable('Path', $env:PATH, 'User')
~~~

Process PATH có thể đã kết hợp Machine PATH, User PATH và chỉnh sửa từ launcher. Ghi nguyên nó vào User PATH dễ gây trùng lặp và đổi thứ tự tìm executable.

## 15. Env: khác với PowerShell profile

PowerShell có **profile scripts** chạy khi một phiên shell khởi động theo host/option. Profile có thể đặt `$env:NAME`, nhưng đó thường chỉ là thao tác **Process environment**, không tự ghi Windows User registry.

~~~powershell
$PROFILE
$PROFILE.CurrentUserAllHosts
$PROFILE.CurrentUserCurrentHost
~~~

Ví dụ một dòng trong profile (không tự ghi file thật):

~~~powershell
$env:MYAPP_THEME = 'dark'
~~~

### 15.1. -NoProfile không xóa environment được kế thừa

Một child `pwsh -NoProfile` không chạy các PowerShell profile thông thường, nhưng **vẫn có thể thừa hưởng môi trường** của parent. Nếu parent đã đặt `MYAPP_THEME` trước khi tạo child, child có thể thấy biến dù không chạy profile.

### 15.2. $PROFILE khác $env:PROFILE

`$PROFILE` là biến tự động của PowerShell chứa pathname profile. `$env:PROFILE` là environment variable tên PROFILE nếu có. Tương tự, `$HOME` và `$env:HOME` không phải luôn là cùng nguồn giá trị trên Windows.
## 16. Môi trường được kế thừa khi tạo child process

~~~text
PowerShell parent: MYAPP_STAGE=before
     |
     +-- Child A được tạo -> thường nhận before
     |
     +-- Parent đổi MYAPP_STAGE=after
     |
     +-- Child B được tạo -> thường nhận after
~~~

Parent và child giữ **environment độc lập**. Child A đổi biến trong môi trường của nó không làm PowerShell parent tự cập nhật. Launcher có thể cung cấp environment khác nên không có bảo đảm mọi child luôn nhận bản sao y hệt parent.

### 16.1. Function khác executable

Một function PowerShell chạy trong cùng process có thể gán `$env:NAME`, rồi code sau đó trong process nhìn thấy thay đổi. Một external executable thường chạy trong process con; lệnh gán environment bên trong nó **không truyền ngược** vào PowerShell caller.

Do đó dot-source một file script vào shell hiện tại có thể khác việc mở một PowerShell process mới để chạy script về giá trị môi trường còn lại sau khi hoàn thành.

## 17. PowerShell, CMD và Bash dùng cú pháp khác nhau

| Shell | Đọc environment | Gán trong process hiện tại |
| --- | --- | --- |
| PowerShell | `$env:MYAPP_STAGE` | `$env:MYAPP_STAGE = 'test'` |
| CMD | `%MYAPP_STAGE%` | `set "MYAPP_STAGE=test"` |
| Bash | `$MYAPP_STAGE` hoặc `${MYAPP_STAGE}` | `export MYAPP_STAGE=test` |

### 17.1. PowerShell khởi chạy CMD trên Windows

~~~powershell
$env:MYAPP_STAGE = 'from-powershell'

# CMD child nhận môi trường từ parent, nếu launcher không override.
& $env:ComSpec /d /c 'set MYAPP_STAGE'
~~~

`$env:ComSpec` thông thường chỉ tới CMD executable trên Windows. Trong môi trường không đáng tin hoặc đã bị tùy chỉnh, cần xác minh executable trước khi gọi. `/d` yêu cầu CMD bỏ qua AutoRun khi hỗ trợ.

CMD nhìn thấy biến không có nghĩa PowerShell đã ghi User registry; đây là **kế thừa Process environment**.

### 17.2. WSL/Git Bash có quy tắc riêng

Bash trong WSL có environment Linux và lớp interoperability, không đồng nhất với User/Machine registry của PowerShell native. Git Bash/MSYS cũng có cơ chế chuyển đổi PATH riêng. Khi chuyển script, phải kiểm tra OS, shell, cách truyền biến và separator thực.

## 18. Giá trị environment là chuỗi, không tự có kiểu

~~~powershell
$env:MYAPP_RETRIES = '3'
$env:MYAPP_ENABLED = 'false'
~~~

Một chuỗi `'false'` có nội dung thường vẫn truthy trong PowerShell:

~~~powershell
if ($env:MYAPP_ENABLED) {
    'This text is nonempty, not necessarily boolean true'
}
~~~

Cần parse/validate theo hợp đồng:

~~~powershell
[int]$retries = 0
if (-not [int]::TryParse($env:MYAPP_RETRIES, [ref]$retries)) {
    throw 'MYAPP_RETRIES must be an integer'
}

[bool]$enabled = $false
if (-not [bool]::TryParse($env:MYAPP_ENABLED, [ref]$enabled)) {
    throw 'MYAPP_ENABLED must be true or false'
}

"Retries=$retries Enabled=$enabled"
~~~

### 18.1. Array PowerShell không tự truyền nguyên kiểu cho child

Nếu cần danh sách directory hoặc chế độ, hãy định nghĩa **định dạng chuỗi** rõ như PATH list theo separator hoặc JSON có schema và parse/validate. Child nhận environment theo representation của OS, không tự nhận một PowerShell array object.

### 18.2. Unset khác empty và default

Một ứng dụng có thể quy định không có `MYAPP_RETRIES` thì default 3, chuỗi rỗng thì lỗi, `'0'` là tắt retry. `if ($env:MYAPP_RETRIES)` gộp nhiều trường hợp. Kiểm tra sự tồn tại qua provider trước khi parse.
## 19. Lab an toàn: đọc, tạo, sửa và phục hồi Env:

Lab chỉ thay đổi **một biến Process** có tên riêng, không đụng User/Machine registry, file hay thư mục. Nếu biến đã tồn tại trong phiên của bạn, code lưu trạng thái ban đầu để khôi phục trong `finally`.

~~~powershell
$name = 'MYAPP_ENV_PROVIDER_LAB'
$path = 'Env:' + $name

$originalExists = Test-Path -LiteralPath $path
$originalValue = if ($originalExists) {
    (Get-Item -LiteralPath $path).Value
}
else {
    $null
}

try {
    # Tạo/sửa giá trị của chính PowerShell process.
    if (Test-Path -LiteralPath $path) {
        Set-Item -LiteralPath $path -Value 'created-for-lab' -ErrorAction Stop
    }
    else {
        New-Item -Path $path -Value 'created-for-lab' -ErrorAction Stop | Out-Null
    }

    "Exists: $(Test-Path -LiteralPath $path)"

    $item = Get-Item -LiteralPath $path -ErrorAction Stop
    "Item name: $($item.Name)"
    "Item value: $($item.Value)"

    Set-Item -LiteralPath $path -Value 'updated-for-lab' -ErrorAction Stop
    "Updated: $env:MYAPP_ENV_PROVIDER_LAB"

    Remove-Item -LiteralPath $path -ErrorAction Stop
    "Exists after remove: $(Test-Path -LiteralPath $path)"
}
finally {
    # Phục hồi Process environment về trạng thái lúc vào lab.
    if ($originalExists) {
        Set-Item -LiteralPath $path -Value $originalValue -ErrorAction Stop
    }
    else {
        Remove-Item -LiteralPath $path -ErrorAction SilentlyContinue
    }
}
~~~

**Kỳ vọng:** sau khi `Set-Item`, item tồn tại và có giá trị. Sau `Remove-Item`, `Test-Path` trả false. Cuối lab, biến được phục hồi về trạng thái đầu vào trong process hiện tại.

### 19.1. Vì sao cần try/finally?

Một lỗi khi đọc/ghi biến có thể làm chương trình rời `try`. Nếu process vẫn chạy và PowerShell thực hiện normal unwind, `finally` có cơ hội phục hồi trạng thái. Nhưng `finally` **không bảo đảm chạy** nếu process bị kết thúc cưỡng bức hoặc OS gặp sự cố.

### 19.2. Nếu biến ban đầu có giá trị rỗng

Ở runtime hỗ trợ giữ giá trị rỗng, `$originalExists` giúp phân biệt item đã tồn tại nhưng có `Value = ''` với item chưa tồn tại. Với runtime cũ, các thao tác empty string có thể có ngữ nghĩa khác; kiểm tra phiên bản đích nếu bài toán cần trạng thái rỗng nguyên vẹn.

### 19.3. Không dùng tên biến hệ thống làm bài thử

Không chạy thử trên `PATH`, `SystemRoot`, `ComSpec`, `TEMP` hoặc biến công cụ đang phụ thuộc. Biến riêng có prefix rõ giúp giảm nguy cơ ảnh hưởng các lệnh khác trong terminal.

## 20. Lab: child PowerShell nhìn thấy environment snapshot

Nếu môi trường hỗ trợ local `Start-Job`, có thể tạo một PowerShell background job (thường là process riêng) để thấy giá trị được truyền từ parent.

~~~powershell
$name = 'MYAPP_ENV_CHILD_LAB'
$path = 'Env:' + $name

$wasPresent = Test-Path -LiteralPath $path
$oldValue = if ($wasPresent) {
    (Get-Item -LiteralPath $path).Value
}
else {
    $null
}

$job = $null

try {
    $env:MYAPP_ENV_CHILD_LAB = 'value-before-job'

    $job = Start-Job -ErrorAction Stop -ScriptBlock {
        # Chỉ đọc environment ở bên trong job.
        [pscustomobject]@{
            ProcessId = $PID
            Value     = $env:MYAPP_ENV_CHILD_LAB
        }
    }

    # Sửa parent sau khi job đã khởi chạy.
    $env:MYAPP_ENV_CHILD_LAB = 'value-after-job'

    Wait-Job -Job $job | Out-Null
    $result = Receive-Job -Job $job -ErrorAction Stop

    "Parent now: $env:MYAPP_ENV_CHILD_LAB"
    "Child reported: $($result.Value)"
}
finally {
    if ($null -ne $job) {
        if ($job.State -eq 'Running') {
            Stop-Job -Job $job -ErrorAction SilentlyContinue
        }
        Remove-Job -Job $job -Force -ErrorAction SilentlyContinue
    }

    if ($wasPresent) {
        Set-Item -LiteralPath $path -Value $oldValue
    }
    else {
        Remove-Item -LiteralPath $path -ErrorAction SilentlyContinue
    }
}
~~~

**Kỳ vọng ở local process job thông thường:** parent thấy `value-after-job`, child thấy `value-before-job` nếu job khởi tạo environment trước khi parent sửa. Tuy nhiên **thời điểm tạo process và thực thi job có thể khác nhau**, và các job types khác có cơ chế truyền/serialize context riêng. Bài học chính là phải phân biệt environment snapshot/lifecycle, không dựa vào timing ngẫu nhiên như một API đồng bộ.

### 20.1. Start-Job khác function trong cùng process

Một function gọi trực tiếp trong PowerShell không tự tạo process mới và có thể sửa `$env:NAME` của parent. `Start-Job` thông thường chạy ngoài process; remote/custom/thread jobs có ngữ nghĩa riêng. Không chọn job type mà chưa kiểm tra isolation và sharing model.

### 20.2. Đừng dùng sleep làm cơ chế đồng bộ production

Một child `Start-Sleep -Seconds 1` không chứng minh đã sẵn sàng nhận data; quá trình spawn phụ thuộc tải máy. Khi cần chắc chắn worker đã khởi tạo, dùng giao thức **readiness** hoặc IPC phù hợp thay vì tăng số giây sleep rồi hy vọng ổn định.

## 21. Bảo mật: environment có thể chứa secret

Một môi trường process đôi khi chứa token, connection string hoặc key do CI/host cấp. Vì `Get-ChildItem Env:` có thể liệt kê **mọi giá trị**, việc dán output vào ticket, commit log hoặc gửi cho người khác có thể làm lộ bí mật.

Không làm:

~~~powershell
# KHÔNG chạy trong CI có secrets nếu log công khai:
# Get-ChildItem Env: | Out-File './all-environment.txt'
# Get-ChildItem Env: | ConvertTo-Json
~~~

Thay vào đó:

~~~powershell
$names = @('MYAPP_REGION', 'MYAPP_MODE')

foreach ($name in $names) {
    [pscustomobject]@{
        Name   = $name
        Exists = Test-Path -LiteralPath ('Env:' + $name)
    }
}
~~~

Chỉ in các tên được phép công bố và trạng thái có/không. Tên biến cũng có thể tiết lộ kiến trúc nội bộ, nên tránh xuất danh sách không cần thiết.

### 21.1. Child thường có thể nhận secret environment

Nếu parent có `$env:API_TOKEN`, child được tạo với environment kế thừa có thể nhận token đó. Chỉ khởi chạy executable tin cậy và dùng cơ chế **giảm quyền/giảm phạm vi environment** khi phù hợp.

### 21.2. Biến environment không phải kho secret lâu dài

Trên Windows, lưu secret trực tiếp vào User/Machine environment registry có thể làm tăng thời gian/phạm vi tồn tại. Trên Unix-like, export secret có thể khiến nhiều child nhận ngoài ý muốn. Ưu tiên secret store, credential provider, CI secret injection và những cơ chế được tổ chức phê duyệt.

### 21.3. Tên biến từ nguồn không tin cậy

Đừng ghép tên thành code `Invoke-Expression`. Hãy validate tên và dùng `-LiteralPath` để thao tác provider, hoặc API nhận tên dưới dạng string. Tránh tiếp nhận environment variable thay thế `PATH`, `PSModulePath` hay các biến ảnh hưởng command/module loading từ nguồn không tin cậy.
## 22. Những environment variables thường gặp trong PowerShell

| Biến | Vai trò điển hình | Lưu ý |
| --- | --- | --- |
| `PATH` / `Path` | Tìm executable | Separator/case phụ thuộc OS |
| `TEMP`, `TMP` | Vị trí file tạm trong nhiều môi trường | Không bảo đảm cùng tên trên mọi OS |
| `USERPROFILE` | Home directory ở Windows thường gặp | Không tự đồng nghĩa `$HOME` |
| `HOME` | Home directory trong nhiều Unix-like environment | Có thể thiếu trên Windows |
| `ComSpec` | CMD executable trên Windows thông thường | Không có ở Linux/macOS bình thường |
| `PSModulePath` | Các directory PowerShell tìm module | Ảnh hưởng module discovery/loading |
| `CI` | Cờ của một số CI runner | Không phải biến mọi PowerShell tự tạo |
| `APP_*` | Convention của ứng dụng | Ý nghĩa do ứng dụng xác định |

Không sửa biến hệ thống chỉ để thử Env provider; thay đổi các biến trên có thể làm những công cụ tiếp theo hoạt động khác.

### 22.1. $PWD và $env:PWD không đồng nhất

~~~powershell
$PWD
Get-Location

# Chỉ đọc environment variable tên PWD nếu có.
$env:PWD
~~~

`$PWD` là biến tự động PowerShell nói về current location. `$env:PWD` là environment variable tên PWD, có thể không tồn tại. Gán `$env:PWD` **không thay đổi working directory** của PowerShell.

### 22.2. PSModulePath và trust

~~~powershell
# Chỉ quan sát trong môi trường không nhạy cảm.
$env:PSModulePath

# PowerShell tự dò module khả dụng.
Get-Module -ListAvailable
~~~

`PSModulePath` ảnh hưởng module discovery. Một directory do bên khác có quyền ghi, nếu được thêm lên trước, có thể khiến PowerShell tìm/nạp module không mong muốn. Xác minh path, owner, permission và module source trước khi sửa.

### 22.3. Biến có đuôi HOME không tự tạo executable

`$env:MYAPP_HOME` có thể chứa một directory, nhưng PowerShell không tự thêm directory ấy vào PATH chỉ vì tên biến có chữ HOME. Ứng dụng phải quy định rõ sử dụng biến thế nào.

## 23. Env: khác FileSystem, Variable: và Registry

~~~powershell
Get-Item -LiteralPath 'Env:PATH'
Get-Item -LiteralPath 'Variable:PATH' -ErrorAction SilentlyContinue
Get-Item -LiteralPath $PSHOME
~~~

Ba lệnh có thể đọc ba nguồn khác nhau:

- `Env:PATH`: biến môi trường trong process.
- `Variable:PATH`: PowerShell variable tên PATH, **nếu nó tồn tại**.
- `$PSHOME`: directory cài đặt PowerShell trên filesystem.

Trên Windows có Registry provider, các đường dẫn như `HKCU:\Environment` nói về giá trị registry cấp tài khoản; không phải Environment provider. **Set-Item Env:NAME không tự ghi HKCU.**

### 23.1. Provider Env: không tự nạp file .env

Một project có thể chứa file `.env`:

~~~text
MYAPP_MODE=development
MYAPP_DATA=./data
~~~

Nhưng `Get-Item Env:MYAPP_MODE` chỉ đọc **environment process**, không tự parse filesystem file `.env`. Một framework, tool hoặc script có thể chủ động đọc file đó theo hợp đồng riêng.

Không source/Invoke-Expression một file `.env` không tin cậy như PowerShell code; data không được biến thành lệnh khi thiếu validation.

### 23.2. Đường dẫn tương đối không nói rõ provider

~~~powershell
# Một lệnh có thể hiểu PATH là file trong current filesystem location.
Get-Item PATH -ErrorAction SilentlyContinue

# Còn lệnh này chọn rõ Environment provider.
Get-Item -LiteralPath 'Env:PATH'
~~~

Trong script, chỉ định `Env:` tường minh để kết quả không phụ thuộc current location của PowerShell.
## 24. Chẩn đoán Env: không đúng kỳ vọng

Khi đọc/ghi biến không hoạt động, hãy kiểm tra lần lượt:

1. **Shell**: PowerShell, CMD hay Bash?
2. **Version/platform**: `$PSVersionTable.PSVersion`, Windows hay Unix-like?
3. **Namespace**: `$env:NAME` hay `$NAME`/`Variable:NAME`?
4. **Process**: shell cha, child, job, remote session?
5. **Tên biến**: có ngoặc/dấu chấm, khác hoa/thường trên Unix-like?
6. **Tồn tại**: `Test-Path -LiteralPath 'Env:NAME'`?
7. **Giá trị**: có bị rỗng, thiếu hoặc không đúng schema?
8. **Lệnh ghi**: `Set-Item` có gặp non-terminating error?
9. **Scope**: Process hay cần Windows User/Machine persistence?
10. **PATH**: separator, thứ tự directory, executable thật?
11. **Thời điểm**: parent đã tạo child trước hay sau khi thay đổi?
12. **Bảo mật**: có secret nào bị in vào log không?

### 24.1. Bộ chẩn đoán chỉ đọc, không xuất value

~~~powershell
$names = @('MYAPP_MODE', 'MYAPP_CONFIG', 'PSModulePath')

$report = foreach ($name in $names) {
    [pscustomobject]@{
        Name     = $name
        IsSet    = Test-Path -LiteralPath ('Env:' + $name)
        ShellPid = $PID
    }
}

$report
~~~

Script không in token, password hay toàn bộ environment; chỉ in các tên cụ thể được chọn và trạng thái tồn tại.

### 24.2. Lỗi có thể không nằm ở Environment provider

`Get-Item Env:MISSING` có thể báo lỗi vì biến chưa tồn tại. Nhưng `Get-Command mytool` không tìm được executable còn có thể do file chưa cài, permission, PATH order, alias/function shadowing hoặc launcher khác.

Đọc nguyên nhân trước khi sửa User/Machine registry. Đừng xóa PATH, PSModulePath, SystemRoot hoặc ComSpec ở phiên đang làm việc để thử.

## 25. Case study: terminal A thấy tool, terminal B không

Giả sử trên Windows, một người dùng chạy trong PowerShell A:

~~~powershell
# Ví dụ lý thuyết: directory phải được xác minh trước khi dùng.
$env:PATH = "C:\Tools\MyApp\bin;$env:PATH"
~~~

Command `myapp.exe` tìm được ở A, nhưng PowerShell B đã mở từ trước không tìm được.

**Phân tích:**

1. A chỉ thay **Process PATH**.
2. B là process đã chạy độc lập, không tự nhận environment của A.
3. Child khởi chạy sau từ A có thể thừa hưởng PATH mới.
4. Nếu muốn các phiên tương lai cùng thấy tool, cần cấu hình ở launcher/User scope hoặc cơ chế cài đặt phù hợp.
5. Sau khi lưu User PATH, terminal host/IDE cũ vẫn có thể giữ environment cũ.
6. Nếu executable chưa cài đúng, sửa PATH không khắc phục nguyên nhân.

### 25.1. Chẩn đoán an toàn

~~~powershell
"PowerShell PID=$PID"
"PowerShell version=$($PSVersionTable.PSVersion)"

Get-Command myapp -CommandType Application -ErrorAction SilentlyContinue

"Process PATH exists: $(Test-Path -LiteralPath 'Env:PATH')"
~~~

Chỉ xuất PATH thực khi log được kiểm soát. Với service/CI, kiểm tra environment **ngay trong đúng process/account chạy công việc**, không chỉ trong terminal cá nhân.

### 25.2. Khi nào cần lưu lâu dài?

Chỉ lưu User/Machine variable khi có nhu cầu qua phiên mới và được cho phép. Với CI, service và toolchain project, môi trường do runner/installer/service cấu hình rõ thường dễ tái hiện hơn việc thay Windows PATH của mọi process thủ công.
## 26. Bảng lỗi thường gặp và hướng chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra hoặc xử lý |
| --- | --- | --- |
| `$MYAPP_MODE` khác `$env:MYAPP_MODE` | Variable: khác Env: | Kiểm tra namespace rõ |
| `Get-Item Env:NAME` báo không thấy | Không có biến Process | `Test-Path` và kiểm tra nguồn cấu hình |
| `Get-ChildItem Env:` in secret | Liệt kê cả Name/Value | Chỉ chọn Name hoặc cờ tồn tại |
| `Set-Variable` không thay environment | Nó sửa PowerShell variable | Dùng `Set-Item Env:` hoặc `$env:` |
| `set` trong PowerShell khác CMD | `set` là alias Set-Variable | Dùng `$env:NAME = 'value'` |
| Biến mất sau khi đóng shell | Chỉ sửa Process | Chọn persistence nếu thật sự cần |
| User biến mới mà terminal cũ vẫn giữ giá trị | Environment snapshot cũ | Restart đúng parent/host |
| Child sửa biến nhưng parent vẫn như cũ | Process isolation | Output/IPC thay vì đẩy ngược biến |
| `$env:Path` sai trên Linux | Unix-like phân biệt hoa/thường | Dùng tên chuẩn `PATH` |
| `$env:HOME` không có ở Windows | Không phải OS nào cũng tạo biến HOME | Dùng `$HOME`/API phù hợp |
| `'false'` vẫn vào nhánh if | Chuỗi nonempty là truthy | Parse boolean theo schema |
| `ProgramFiles(x86)` khó tham chiếu | Tên có dấu ngoặc | Ngoặc nhọn hoặc `-LiteralPath` |
| Giá trị rỗng bị hiểu là absent | Null/empty khác nhau theo version | `Test-Path` + `Get-Item` |
| PATH có nhưng executable không chạy | File chưa cài, quyền, alias shadowing | `Get-Command -All` và file thực |
| PATH dài/trùng sau nhiều lần nạp profile | Nối directory lặp | Bảo toàn giá trị cũ, tránh duplicate |
| Process PATH khác User PATH | Nhiều nguồn/launcher edits | Đọc scope riêng |
| Script CI khác terminal cá nhân | Identity/environment CI riêng | Khai báo dependency trong CI |
| Module không tìm được | `PSModulePath`/module source sai | Kiểm tra trust và module discovery |
| Secret bị in vào error report | Dump environment quá rộng | Lọc log, xử lý lộ secret theo policy |
| `Set-Item` lỗi mà script chạy tiếp | Non-terminating error | `-ErrorAction Stop`, xác minh readback |

### 26.1. Đừng sửa biến thiết yếu chỉ để thử

Xóa `Env:PATH`, `Env:PSModulePath` hoặc `Env:TEMP` có thể khiến command tiếp theo trong terminal gặp lỗi. Hãy tạo biến riêng có prefix dễ nhận biết, lưu trạng thái ban đầu và dùng `try/finally` để dọn.

### 26.2. Biến tồn tại chưa chứng minh ứng dụng hợp lệ

`Get-Item Env:MYAPP_DATA` có thể trả đúng chuỗi, nhưng ứng dụng vẫn lỗi nếu directory không tồn tại, quyền không đủ, giá trị sai schema hoặc command bị che khuất. Cần kiểm tra **cả environment và điều kiện nghiệp vụ**.

### 26.3. Environment value là dữ liệu, không phải code

Không ghép giá trị biến vào `Invoke-Expression`. Hãy parse, validate và truyền qua các API parameter phù hợp, tránh làm dữ liệu không tin cậy thành lệnh thực thi.
## 27. Bài tập thực hành có đáp án

Các câu hỏi chỉ dùng biến demo hoặc tình huống giả lập. Không cần sửa Windows registry, PATH đang sử dụng hay User/Machine configuration.

### Bài tập A — Env: là gì?

**Hỏi:** `Env:` là ổ đĩa vật lý, registry hive, hay một PowerShell drive do provider cung cấp?

**Đáp án:** Một PSDrive của **Environment provider**, biểu diễn những environment variables trong **process hiện tại**.

### Bài tập B — Hai biến giống tên

~~~powershell
$MYAPP_REGION = 'eu'
$env:MYAPP_REGION = 'apac'
~~~

**Hỏi:** Hai biểu thức `$MYAPP_REGION` và `$env:MYAPP_REGION` trả gì?

**Đáp án:** Tương ứng `eu` và `apac`; chúng thuộc hai namespace khác nhau.

### Bài tập C — Value so với item

~~~powershell
$env:MYAPP_FLAG = 'on'
$one = $env:MYAPP_FLAG
$two = Get-Item -LiteralPath 'Env:MYAPP_FLAG'
~~~

**Hỏi:** `$one` và `$two` có cùng kiểu/ý nghĩa không?

**Đáp án:** Không. `$one` là chuỗi giá trị; `$two` là object của Environment provider có thông tin tên/giá trị.

### Bài tập D — Kiểm tra tồn tại

**Yêu cầu:** Kiểm tra `MYAPP_FLAG` có tồn tại trong process mà không in value.

~~~powershell
Test-Path -LiteralPath 'Env:MYAPP_FLAG'
~~~

### Bài tập E — Đặt và xóa Process variable

~~~powershell
$env:MYAPP_FLAG = 'temporary'
Remove-Item -LiteralPath 'Env:MYAPP_FLAG'
~~~

**Hỏi:** Lệnh xóa có tự xóa giá trị User/Machine trong Windows registry không?

**Đáp án:** Không. Phép gán `$env:` và `Remove-Item Env:` ở đây chỉ thao tác **Process environment**.

### Bài tập F — Empty có thể vẫn là present

Một runtime PowerShell hỗ trợ biến rỗng, item `Env:MYAPP_FLAG` tồn tại với `Value = ''`. `if ($env:MYAPP_FLAG)` cho kết quả false. Có thể kết luận biến chưa tồn tại không?

**Đáp án:** Không. Dùng `Test-Path`, `Get-Item` và kiểm tra PowerShell version.

### Bài tập G — Tên có ngoặc

**Yêu cầu:** Đọc biến có tên `ProgramFiles(x86)` mà không phụ thuộc parser tên ngắn.

~~~powershell
${env:ProgramFiles(x86)}
[Environment]::GetEnvironmentVariable('ProgramFiles(x86)', 'Process')
~~~

### Bài tập H — CMD và PowerShell khác nhau

**Hỏi:** `set MYAPP_FLAG on` trong PowerShell có tương đương CMD `set "MYAPP_FLAG=on"` không?

**Đáp án:** Không. Trong PowerShell `set` thường là alias `Set-Variable`. Dùng `$env:MYAPP_FLAG = 'on'` để cập nhật environment của process.
### Bài tập I — Biến trong child

PowerShell A đặt `$env:MYAPP_FLAG = 'parent'` rồi tạo PowerShell child B. B đổi biến thành `'child'` và thoát.

**Hỏi:** A có tự thấy `'child'` không?

**Đáp án:** Không. Child thường nhận bản sao environment; thay đổi của child không ghi ngược vào parent.

### Bài tập J — PATH separator

**Hỏi:** Dấu `;` có dùng để tách PATH trong PowerShell trên Linux như Windows không?

**Đáp án:** Không. Dùng `[IO.Path]::PathSeparator`: thường `;` trên Windows và `:` trên Unix-like.

### Bài tập K — Windows và Linux khác case

**Hỏi:** `$env:MYAPP_FLAG` và `$env:myapp_flag` có luôn là cùng một biến không?

**Đáp án:** Không. Windows thường không phân biệt hoa/thường, Unix-like thường phân biệt.

### Bài tập L — Boolean dưới dạng string

~~~powershell
$env:MYAPP_ENABLED = 'false'

if ($env:MYAPP_ENABLED) {
    'Enabled?'
}
~~~

**Hỏi:** Tại sao thông điệp vẫn có thể xuất hiện?

**Đáp án:** `'false'` là một chuỗi không rỗng, không phải boolean false. Dùng `[bool]::TryParse` hoặc parser theo schema ứng dụng.

### Bài tập M — PowerShell profile hay User environment?

Một profile chứa:

~~~powershell
$env:MYAPP_THEME = 'dark'
~~~

**Hỏi:** CMD mới được tạo độc lập có chắc thấy `MYAPP_THEME` không?

**Đáp án:** Không. Profile chỉ sửa environment của những PowerShell process thực thi nó; không tự lưu Windows User registry.

### Bài tập N — Module không tìm thấy

`Import-Module MyModule` thất bại. Có nên thêm directory ngẫu nhiên vào `$env:PSModulePath` không?

**Đáp án:** Không. Xác minh module đã được cài, tên/version/đường dẫn chính xác, quyền và nguồn code đáng tin. Sau đó mới thiết kế thay đổi module lookup ở phạm vi nhỏ nhất cần thiết.

### Bài tập O — Process khác User

~~~powershell
$env:MYAPP_MODE = 'test'
[Environment]::GetEnvironmentVariable('MYAPP_MODE', 'User')
~~~

**Hỏi:** Lệnh thứ hai có bắt buộc trả `test` không?

**Đáp án:** Không. User target là nguồn cấu hình khác với Process environment.

### Bài tập P — Tên từ input

Một script nhận tên environment variable từ API. Vì sao không viết:

~~~powershell
# KHÔNG dùng với input không tin cậy:
# Invoke-Expression ('$env:' + $requestedName)
~~~

**Đáp án:** Nó biến input thành PowerShell code, tăng rủi ro thực thi lệnh không mong muốn. Validate tên và truyền string cho `Get-Item -LiteralPath ('Env:' + $requestedName)` hoặc API .NET.

## 28. Quy trình kiểm thử và xác minh trước khi dùng Env: trong script

Một quy trình áp dụng được cho script thật:

1. **Xác định hợp đồng**: biến nào bắt buộc, biến nào tùy chọn, có default hay không?
2. **Xác định nơi cấp phát**: CLI/CI, parent process, PowerShell profile hay Windows User/Machine?
3. **Xác định shell/version**: PowerShell 5.1 hay PowerShell 7.x và hệ điều hành.
4. **Xác định nguồn tin cậy**: ai có quyền đặt biến, có thể thay PATH/module loading không?
5. **Đọc sự tồn tại trước**: `Test-Path -LiteralPath` nếu cần phân biệt absent/empty.
6. **Parse giá trị**: đừng dùng truthiness thay boolean/integer/schema validation.
7. **Chỉ thay Process khi thử**: đặt tên demo riêng, lưu giá trị cũ.
8. **Bảo vệ cleanup**: dùng `try/finally` để phục hồi Process environment khi có thể.
9. **Thử child invocation**: xác minh snapshot được nhận, không suy từ variable trong parent.
10. **Kiểm tra command/module discovery** nếu sửa PATH hoặc PSModulePath.
11. **Tránh log giá trị nhạy cảm**: dùng báo cáo tên/boolean hoặc giá trị đã che theo chính sách.
12. **Đánh giá persistence riêng**: nếu cần dùng qua phiên mới, cấu hình đúng launcher/User/app, có rollback.
13. **Thử cả trường hợp absent, empty, hợp lệ và không hợp lệ**.
14. **Ghi rõ phạm vi tác động** trong README/script usage, không nói mơ hồ “đã set biến toàn hệ thống”.

### 28.1. Guard đầu vào cho một script PowerShell

~~~powershell
# Chỉ đọc biến, không tự ghi môi trường.
$path = 'Env:MYAPP_OUTPUT_DIR'

if (-not (Test-Path -LiteralPath $path)) {
    throw 'MYAPP_OUTPUT_DIR must be configured'
}

$value = (Get-Item -LiteralPath $path -ErrorAction Stop).Value

if ([string]::IsNullOrWhiteSpace($value)) {
    throw 'MYAPP_OUTPUT_DIR must be nonempty'
}

if (-not (Test-Path -LiteralPath $value -PathType Container)) {
    throw 'MYAPP_OUTPUT_DIR does not point to an existing directory'
}

'The directory has passed preliminary validation'
~~~

**Giới hạn:** `Test-Path` chỉ là kiểm tra sơ bộ; đường dẫn có thể thay đổi trước thao tác thực, và việc tồn tại không xác nhận app có quyền đọc/ghi hoặc path không phải symlink tới nơi không mong đợi. Với thao tác nhạy cảm, dùng API và cơ chế truy cập/transaction phù hợp.

### 28.2. Script không nên tạo User variable ngầm

Một script library chỉ cần đọc `MYAPP_OUTPUT_DIR` không nên tự gọi `SetEnvironmentVariable(..., 'User')` để “sửa thiếu biến”. Việc ghi lâu dài có thể tạo side effect ngoài dự kiến đối với các ứng dụng khác. Nếu cần bootstrap cấu hình, hãy có command/setup flow rõ, có quyền và rollback.
## 29. Bảng Đúng/Sai để tự kiểm tra

| Phát biểu | Đúng/Sai | Giải thích |
| --- | --- | --- |
| “`Env:` là một ổ đĩa vật lý” | Sai | Đây là PSDrive của Environment provider |
| “`$env:NAME` đọc process environment” | Đúng | Truy cập giá trị qua environment namespace |
| “`$NAME` luôn giống `$env:NAME`” | Sai | Biến PowerShell và environment khác nhau |
| “`Get-Item Env:NAME` trả cùng loại dữ liệu với `$env:NAME`” | Sai | Item object khác string value |
| “`Get-ChildItem Env:` có thể liệt kê secret” | Đúng | Có thể hiển thị các Value nhạy cảm |
| “`Set-Item Env:NAME` mặc định ghi Windows User registry” | Sai | Thao tác Process environment |
| “`New-Item Env:NAME` tạo file mới trên đĩa” | Sai | Tạo environment item |
| “`Remove-Item Env:NAME` xóa luôn Machine variable” | Sai | Không tự xóa cấu hình Machine |
| “`$env:NAME = $null` dùng để loại bỏ biến Process” | Đúng | Theo PowerShell environment variable semantics |
| “Gán `''` và `$null` tương đương trên mọi PowerShell version” | Sai | Có khác biệt empty-string behavior |
| “`Test-Path Env:NAME` kiểm tra tồn tại item” | Đúng | Không chỉ xem truthiness |
| “Biến có tên ProgramFiles(x86) cần cú pháp phù hợp” | Đúng | Dùng ngoặc nhọn hoặc LiteralPath |
| “Mọi Windows/Linux đều phân biệt case tên env giống nhau” | Sai | Windows thường không; Unix-like thường có |
| “Trên Linux, `$env:Path` luôn giống `$env:PATH`” | Sai | Có thể là hai tên khác nhau |
| “PATH separator luôn là `;` trong PowerShell” | Sai | Phụ thuộc OS |
| “`$env:PSModulePath` có thể ảnh hưởng module loading” | Đúng | Đây là đường tìm module |
| “`$PROFILE` là cùng biến với `$env:PROFILE`” | Sai | Từ hai namespace khác nhau |
| “`pwsh -NoProfile` xóa environment được kế thừa” | Sai | Bỏ profile scripts, không xóa environment của parent |
| “Child process sửa environment thì parent tự đổi” | Sai | Process thường giữ bản sao riêng |
| “Function trong cùng process có thể sửa `$env:NAME` của caller” | Đúng | Không tạo process mới nếu gọi bình thường |
| “`'false'` tự được hiểu là boolean false” | Sai | Đây là chuỗi, cần parse |
| “`Set-Variable` tương đương `Set-Item Env:NAME`” | Sai | Khác provider/namespace |
| “Một file .env tự xuất hiện trong Env provider” | Sai | Phải được app/tool nạp tường minh |
| “Sửa Process PATH phải ghi lại User PATH” | Sai | Hai phạm vi riêng biệt |
| “Biến User mới chắc chắn xuất hiện trong terminal cũ” | Sai | Environment snapshot có thể cũ |
| “Bài tập Env: nên thử trước với biến riêng Process-only” | Đúng | Giảm ảnh hưởng, dễ rollback |
| “Environment không nên được dump vào CI logs công khai” | Đúng | Có thể chứa credential/token |
| “Biến tồn tại chứng minh directory trong nó hợp lệ” | Sai | Còn phải validate đường dẫn/quyền |
## 30. Checklist trước khi sử dụng Env: trong script thật

- [ ] Tôi biết `Env:` là PSDrive của Environment provider, **không phải filesystem hay registry**?
- [ ] Tôi phân biệt `$NAME`, `$env:NAME` và `Env:NAME`?
- [ ] Tôi biết `$PROFILE` khác `$env:PROFILE`?
- [ ] Khi cần item, tôi sử dụng `Get-Item -LiteralPath` thay vì nhầm với giá trị chuỗi?
- [ ] Tôi hiểu `Get-ChildItem Env:` có thể tiết lộ dữ liệu nhạy cảm?
- [ ] Tôi chỉ chọn các tên/giá trị được phép xuất vào log?
- [ ] Tôi sử dụng `Test-Path` để kiểm tra tồn tại thay vì chỉ `if ($env:NAME)`?
- [ ] Tôi đã xử lý tình huống absent, empty và nonempty phù hợp runtime?
- [ ] Tôi biết hành vi empty string có thể khác giữa các PowerShell version?
- [ ] Tôi dùng `$null` hoặc `Remove-Item` khi thật sự muốn loại bỏ biến Process?
- [ ] Tôi biết `New-Item`, `Set-Item` và `Remove-Item` tại `Env:` chỉ tác động Process scope?
- [ ] Tôi không nghĩ `Set-Variable` hoặc alias `set` làm thay environment?
- [ ] Biến có dấu ngoặc/dấu chấm được đọc qua `-LiteralPath` hoặc cú pháp ngoặc nhọn?
- [ ] Tên biến lấy từ input đã được validate thay vì đưa vào `Invoke-Expression`?
- [ ] Tôi biết Windows thường không phân biệt case của environment names, còn Linux/macOS thường có?
- [ ] Trong PowerShell đa nền tảng, tôi dùng `$env:PATH` với đúng chữ hoa?
- [ ] Tôi dùng `[IO.Path]::PathSeparator` thay vì hard-code `;` cho mọi OS?
- [ ] Tôi chỉ thêm directory vào PATH nếu đường dẫn hiện có và đáng tin?
- [ ] Tôi đã kiểm tra thứ tự executable lookup khi PATH thay đổi?
- [ ] Tôi không ghi Process PATH tổng hợp vào Windows User PATH?
- [ ] Tôi biết `PSModulePath` ảnh hưởng module discovery và code-loading trust?
- [ ] Tôi không sửa các biến thiết yếu như PATH, TEMP, SystemRoot trong lab tùy tiện?
- [ ] Tôi biết một function và một external process có khả năng sửa environment của caller khác nhau?
- [ ] Tôi xác định parent, child, job hoặc remote process **nào** cần giá trị?
- [ ] Tôi không kỳ vọng thay đổi ở child tự quay về parent?
- [ ] Tôi đã phân biệt Process environment với User/Machine configuration trên Windows?
- [ ] Tôi biết User/Machine values mới không tự cập nhật mọi terminal/IDE đang mở?
- [ ] Nếu cần persistence, tôi đã có quyền, review, backup và rollback phù hợp?
- [ ] Tôi không dùng PowerShell profile thay cho app/service configuration mà không xác định scope?
- [ ] Tôi hiểu `-NoProfile` không xóa environment được thừa hưởng từ parent?
- [ ] Biến được parse thành kiểu dữ liệu theo schema, không dựa vào truthiness của chuỗi?
- [ ] Khi cần phân biệt missing và empty, logic dùng đúng API/version?
- [ ] Script có `-ErrorAction Stop` hoặc kiểm tra readback tại những bước bắt buộc?
- [ ] Tôi có `try/finally` để phục hồi biến demo Process-only sau thực hành?
- [ ] Tôi không lưu secret vào User/Machine environment hay dump toàn bộ Env: vào log không kiểm soát?
- [ ] Tôi chỉ tạo child từ executable tin cậy và xem xét environment child được kế thừa?
- [ ] Những file `.env` được parse như dữ liệu theo schema, không tự đánh giá như code?
- [ ] Tôi đã kiểm tra cả success, missing, empty, invalid input, child inheritance và PATH lookup?
- [ ] Kết quả cuối được xác minh trong **đúng process/account** chạy ứng dụng, không chỉ trong terminal của tôi?

**Kết luận:** trong PowerShell, `Env:` là một **PSDrive của Environment provider**, còn `$env:NAME` là cú pháp truy cập nhanh giá trị biến môi trường trong **process hiện tại**. Các cmdlet `Get-ChildItem`, `Get-Item`, `Test-Path`, `Set-Item`, `New-Item` và `Remove-Item` thao tác trên cùng namespace nhưng trả về hoặc thay đổi **item** theo ngữ nghĩa provider. `$NAME`, `Variable:NAME` và `$PROFILE` không phải environment variable chỉ vì tên tương tự. Trên Windows, **Process**, **User** và **Machine** là ba phạm vi cần phân biệt; thay đổi `Env:` không tự lưu lâu dài và không sửa các process đã mở. Trên Linux/macOS, tên biến có thể phân biệt hoa/thường và PATH separator khác Windows. Muốn dùng môi trường đáng tin cậy, hãy **validate tên/giá trị, kiểm soát quyền và nguồn code, thử với biến Process riêng, phục hồi sau thử, không lộ secret**, và chỉ chọn persistence khi thực sự cần.
