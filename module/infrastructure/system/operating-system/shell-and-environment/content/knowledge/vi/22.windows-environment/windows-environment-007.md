# Phân biệt xóa biến và gán rỗng theo công cụ hoặc phiên bản

> **Chương:** Môi trường Windows  
> **Trọng tâm:** Một biến môi trường **không tồn tại** (*unset/missing*) khác một biến **tồn tại nhưng chứa chuỗi rỗng** (*set to empty string*). Trong Windows, hai trạng thái này có thể bị công cụ dòng lệnh hiển thị giống nhau, và hành vi gán `''` thay đổi theo **cmd.exe, Windows PowerShell 5.1, PowerShell 7.5+, .NET runtime, Win32 API** hoặc phạm vi lưu biến. Bài trình bày các cách kiểm tra an toàn và hậu quả đối với script, process con, PATH và cấu hình ứng dụng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **không có biến**, **giá trị rỗng**, **chỉ có khoảng trắng**, **chuỗi `0`** và **giá trị `$null` trong PowerShell**.
2. Giải thích vì sao `set "DEMO="` trong `cmd.exe` là **xóa biến** trong environment hiện tại, không phải tạo giá trị rỗng bền vững.
3. Nắm mốc **PowerShell 7.5**: `$env:DEMO = ''` có thể giữ biến tồn tại nhưng rỗng; trong Windows PowerShell 5.1 và PowerShell trước 7.5, hành vi tương ứng thường là xóa biến.
4. Dùng `Remove-Item Env:\NAME` để **xóa rõ ý định** và dùng `Test-Path`/`Get-Item` để kiểm tra sự hiện diện thay vì chỉ in giá trị.
5. Phân biệt `[Environment]::SetEnvironmentVariable()` cho process với các overload `User` và `Machine`; hiểu thay đổi của **.NET 9**.
6. Không nhầm biến của **process hiện tại** với biến persistent thuộc **User/Machine** trong Registry; hiểu tại sao process đang chạy không tự đồng bộ môi trường mới.
7. Tránh dùng `setx` như lệnh xóa, tránh ghi đè `PATH`, và biết khi nào cần quyền quản trị.
8. Giải thích hệ quả của chuỗi rỗng đối với **đối số chương trình, biến cấu hình, điều kiện và process con**.
9. Đối chiếu Bash `unset NAME` với `export NAME=''` và sự khác nhau giữa Windows native, WSL, Git Bash.
10. Thực hành bằng biến giả, có kiểm tra/khôi phục, không sửa biến hệ thống hoặc thông tin bí mật.

**Quy ước:** Ví dụ luôn dùng tên thử nghiệm `LP_ENV_EMPTY_DEMO_2026`. Không áp dụng lệnh xóa cho `PATH`, `PATHEXT`, `TEMP`, `COMSPEC`, `HOME`, token truy cập hay biến cấu hình thật của một dịch vụ.

## 2. Mô hình dữ liệu: tên biến có thể vắng mặt hoặc mang giá trị

Với environment variable, chỉ nhìn output của `echo` thường không đủ để phân biệt trạng thái:

~~~text
Environment của một process:

Trường hợp A: không có khóa          Trường hợp B: khóa tồn tại, giá trị rỗng
  {...}                                {...}
  (không có DEMO)                      DEMO = ""

Trường hợp C: khóa tồn tại, giá trị khoảng trắng
  DEMO = " "

Trường hợp D: khóa tồn tại, giá trị số dưới dạng chuỗi
  DEMO = "0"
~~~

| Trạng thái | Có khóa tên `DEMO`? | Giá trị | Đánh giá |
|---|---|---|---|
| **Unset/missing** | Không | Không có giá trị | “Không cung cấp cấu hình”. |
| **Set but empty** | Có | Chuỗi độ dài **0** | “Cấu hình đã được cung cấp, nhưng cố ý trống”. |
| **Whitespace** | Có | Ví dụ một ký tự space | Không giống chuỗi rỗng; có thể không hợp lệ theo quy tắc app. |
| **String zero** | Có | Chuỗi `0` | Không rỗng, không phải số 0 trừ khi app parse. |
| **Literal text null** | Có | Chuỗi `null` | Không phải PowerShell `$null`. |

### 2.1. Vì sao trạng thái thiếu và rỗng quan trọng?

Ứng dụng có thể quyết định:

~~~text
APP_REGION không tồn tại --> dùng default "auto"
APP_REGION=""          --> cố ý không chọn region / báo lỗi input rỗng
APP_REGION="west"      --> dùng region west
~~~

Đây chỉ là **hợp đồng ứng dụng minh họa**: một số app coi hai trạng thái là như nhau, một số app yêu cầu phân biệt. Khi viết script, không đoán ý nghĩa; kiểm tra tài liệu của chương trình đích.

### 2.2. Null trong ngôn ngữ lập trình khác chuỗi rỗng

Trong PowerShell:

~~~powershell
$empty = ''
$nothing = $null

$null -eq $empty         # False
$empty.Length            # 0
~~~

`$null` là giá trị đặc biệt của ngôn ngữ PowerShell. `''` là một `System.String` có độ dài bằng 0. Tuy nhiên, khi cả hai được đưa vào **API environment variable** thì cách xử lý còn phụ thuộc API, runtime và phiên bản PowerShell.

**Chú ý:** `[string]::IsNullOrEmpty($value)` trả `True` cả khi `$value` là `$null` và khi nó là `''`; phép thử này **không xác nhận khóa environment variable còn tồn tại**.

## 3. Ba phạm vi của biến môi trường Windows

Không thể trả lời “biến đã xóa chưa?” mà bỏ qua **phạm vi**.

~~~text
Registry (lưu lâu dài)
  Machine  ----+
  User     ----+----> environment tạo cho một process mới (theo môi trường launcher)
                            |
                            v
                   Process shell / ứng dụng
                      |                 |
               PowerShell/cmd       child process mới
                      |
                      +--> thay đổi Process chỉ ảnh hưởng shell này
                           và process con được khởi chạy sau đó
~~~

### 3.1. Process: tồn tại trong process hiện tại

Ví dụ trong PowerShell:

~~~powershell
$env:LP_ENV_EMPTY_DEMO_2026 = 'hello'
~~~

Đây là thay đổi **environment của PowerShell process hiện tại**. Process con được tạo **sau** thay đổi thường nhận bản sao môi trường tại lúc khởi chạy. Nó không tự sửa environment của process cha, process chị em hay mọi terminal khác.

### 3.2. User: cấu hình lưu cho một tài khoản Windows

Windows lưu các biến persistent thuộc User ở một vị trí cấu hình người dùng, thường liên quan đến Registry `HKEY_CURRENT_USER\Environment`. Các công cụ quản lý có thể thay đổi giá trị này cho **những process sẽ được tạo sau đó** theo cơ chế cập nhật environment của launcher.

Thay đổi ở User **không có nghĩa** `$env:NAME` trong PowerShell hiện tại lập tức thay theo Registry. Tương tự, một terminal đang mở có thể tiếp tục giữ environment cũ.

### 3.3. Machine: cấu hình ở cấp hệ thống

Biến persistent thuộc Machine liên quan đến cấu hình toàn máy và thường cần quyền quản trị để thay đổi. Một biến Machine có thể ảnh hưởng nhiều ứng dụng/phiên mới. **Không thực hành xóa/đặt rỗng biến Machine trong bài này.**

### 3.4. Đừng nhầm giá trị trong Registry với environment hiện tại

| Câu hỏi | Nơi kiểm tra |
|---|---|
| Biến `DEMO` có trong process PowerShell này không? | `Env:` provider hoặc `[Environment]::GetEnvironmentVariables('Process')`. |
| Một User setting có lưu trong cấu hình lâu dài không? | `[Environment]::GetEnvironmentVariables('User')` trên Windows hoặc công cụ quản lý Registry tương ứng. |
| Máy có một Machine setting không? | `[Environment]::GetEnvironmentVariables('Machine')` với quyền phù hợp, **chỉ đọc**. |
| Một process con có thấy gì không? | Kiểm tra **trong process con** với môi trường thực được kế thừa. |

Thứ tự ưu tiên/ghép User và Machine vào environment process mới phụ thuộc launcher, session và môi trường hệ thống. Không suy từ một giá trị Registry rằng mọi process đang chạy đã nhận cùng giá trị đó.

## 4. Bảng nhanh: cùng thao tác, kết quả khác theo công cụ/phiên bản

| Công cụ / runtime | Cách viết | Kết quả đối với **Process** |
|---|---|---|
| `cmd.exe` | `set "DEMO="` | Xóa biến khỏi environment của `cmd`. |
| Windows PowerShell **5.1** | `$env:DEMO = ''` | Thường **xóa** biến. |
| PowerShell **7.0–7.4** | `$env:DEMO = ''` | Theo hành vi trước 7.5: **xóa** biến. |
| PowerShell **7.5+** | `$env:DEMO = ''` | **Giữ biến tồn tại**, giá trị chuỗi rỗng. |
| PowerShell **7.5+** | `$env:DEMO = $null` | **Xóa** biến khỏi environment của session. |
| PowerShell (Env provider) | `Remove-Item -LiteralPath 'Env:\DEMO'` | Xóa biến (nên kiểm tra tồn tại và lỗi). |
| `.NET Framework / .NET ≤ 8` | `SetEnvironmentVariable("DEMO", "")` | Hành vi cũ: xóa biến. |
| `.NET 9+` | `SetEnvironmentVariable("DEMO", "")` | Tạo/giữ biến với chuỗi rỗng ở Process scope. |
| Win32 `SetEnvironmentVariableW` | `lpValue = NULL` | Xóa biến process. |
| Win32 `SetEnvironmentVariableW` | `lpValue = L""` | Đặt giá trị rỗng (khác NULL ở mức API). |

**Điểm bẫy:** Có ít nhất **ba tầng phiên bản**: phiên bản PowerShell, phiên bản .NET runtime và API/cmdlet được gọi. Đừng cho rằng câu lệnh được viết trong PowerShell 7.5 thì mọi overload của .NET và mọi công cụ Windows sẽ có cùng ngữ nghĩa. Các kết quả trên nói về **Process**, chưa phải User/Machine persistent.

### 4.1. Tài liệu chính thức xác nhận mốc thay đổi

Microsoft mô tả từ **PowerShell 7.5** có thể giữ environment variable với giá trị rỗng bằng cú pháp `$env:NAME = ''` và `Set-Item Env:NAME ''`. Tài liệu tương thích **.NET 9** cũng nêu thay đổi từ việc xem `string.Empty` như xóa biến sang chấp nhận nó là giá trị rỗng. Nguồn liên kết ở cuối bài.

### 4.2. Trường hợp khó nhất: `$null` với API .NET

Đừng khái quát `$env:NAME = $null` thành `[Environment]::SetEnvironmentVariable('NAME',$null)`. **Cú pháp PowerShell**, **Environment provider** và **API .NET** là ba giao diện khác nhau; tài liệu một số phiên bản còn trình bày kết quả `$null` của API khác biệt. Nếu mục tiêu là **xóa rõ ràng**, dùng `Remove-Item Env:\NAME` trong PowerShell và xác minh khóa đã mất; nếu gọi API .NET từ chương trình, tuân theo tài liệu **đúng runtime/overload** và tự kiểm thử.

## 5. Kiểm tra phiên bản trước khi chọn cách gán

### 5.1. Trong PowerShell

~~~powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
[System.Environment]::Version
~~~

Output phụ thuộc máy. `$PSVersionTable.PSVersion` là phiên bản PowerShell; `[System.Environment]::Version` cho biết một phần phiên bản runtime, **không thay thế** thông tin cụ thể về host, API hay provider được gọi.

### 5.2. Trong cmd.exe

~~~bat
ver
where.exe powershell.exe
where.exe pwsh.exe
~~~

`where.exe pwsh.exe` có thể báo không tìm thấy nếu PowerShell 7 không cài hoặc không nằm trong PATH. Windows PowerShell 5.1 thường dùng `powershell.exe`, trong khi PowerShell 7 dùng `pwsh.exe`. **Không** dùng việc cả hai executable có mặt để suy phiên bản shell đang chạy; hãy truy vấn `$PSVersionTable` trong chính shell cần kiểm tra.

## 6. cmd.exe: `set NAME=` là xóa, không phải gán chuỗi rỗng

### 6.1. Cú pháp an toàn cho khoảng trắng và dấu đặc biệt

Trong `cmd.exe`, dùng:

~~~bat
set "LP_ENV_EMPTY_DEMO_2026=hello world"
~~~

Mẫu `set "NAME=value"` giúp tránh đưa dấu nháy vào giá trị và giảm rủi ro dư dấu cách cuối dòng. So với:

~~~bat
set LP_ENV_EMPTY_DEMO_2026=hello world
~~~

thì giá trị của biến được lấy từ mọi ký tự sau dấu bằng, bao gồm khoảng trắng cuối dòng nếu có. Trong script được chỉnh bằng công cụ khác, khoảng trắng vô hình gây lỗi so sánh khó phát hiện.

### 6.2. Xóa biến trong process cmd

~~~bat
set "LP_ENV_EMPTY_DEMO_2026="
~~~

Trong CMD, giá trị rỗng theo cú pháp `set` **làm biến không còn tồn tại** trong environment của process CMD hiện tại. Đây là quy tắc đã được Microsoft ghi rõ cho `set VARIABLE=`. Nó không phải một trạng thái “khóa hiện diện với giá trị rỗng” có thể quan sát bằng `set`.

### 6.3. `if defined`: hỏi có biến theo mô hình CMD

~~~bat
set "LP_ENV_EMPTY_DEMO_2026=alpha"
if defined LP_ENV_EMPTY_DEMO_2026 echo variable is defined

set "LP_ENV_EMPTY_DEMO_2026="
if not defined LP_ENV_EMPTY_DEMO_2026 echo variable is not defined
~~~

Output thường là:

~~~text
variable is defined
variable is not defined
~~~

Đoạn này phù hợp khi CMD **tự gán hoặc xóa** biến. Nếu một process native tạo biến có giá trị rỗng ở mức Win32, không dựa riêng vào mọi phương pháp hiển thị của CMD để kết luận trạng thái thực sự; xem phần API và kiểm tra bằng công cụ hỗ trợ phân biệt khóa/giá trị.

### 6.4. `echo %NAME%` không phải phép kiểm tra presence

~~~bat
echo(%LP_ENV_EMPTY_DEMO_2026%
~~~

Trong batch, expansion `%NAME%` có thể cho output giống nhau khi biến không tồn tại hoặc chứa giá trị rỗng. Dùng `if defined` theo giới hạn CMD, và nếu cần kiểm tra phân biệt thật sự với biến rỗng do API tạo, dùng PowerShell 7.5+ hoặc thư viện/API có hỗ trợ.

**Lưu ý về thời điểm expansion:** Khi nhiều lệnh đặt trong cùng một khối `(...)` của CMD, `%NAME%` thường được mở rộng khi cả khối được parse, *trước* khi từng lệnh `set` chạy. Vì vậy, đừng cho rằng:

~~~bat
(
    set "LP_ENV_EMPTY_DEMO_2026=new"
    echo %LP_ENV_EMPTY_DEMO_2026%
)
~~~

sẽ in `new`. Đó là chủ đề về **parsing/expansion**, tách biệt khỏi trạng thái xóa hay rỗng. Khi cần giá trị cập nhật giữa các câu lệnh trong khối, học cơ chế delayed expansion `!NAME!` hoặc tách khối đúng cách và lưu ý ảnh hưởng của ký tự `!` lên dữ liệu.

### 6.5. `setlocal` và `endlocal`: khoanh vùng trong batch

~~~bat
@echo off
setlocal DisableDelayedExpansion

set "LP_ENV_EMPTY_DEMO_2026=temporary"
echo Inside local scope: %LP_ENV_EMPTY_DEMO_2026%

set "LP_ENV_EMPTY_DEMO_2026="
if not defined LP_ENV_EMPTY_DEMO_2026 echo Deleted within local scope

endlocal
~~~

Trong **batch file**, `setlocal` khoanh vùng các thay đổi environment và `endlocal` khôi phục environment của CMD process trước khi vào scope. Đây là cách thử và viết batch an toàn hơn so với sửa biến ngoài phiên. Không coi `setlocal` có ý nghĩa như một command hoạt động ở mọi ngữ cảnh dòng lệnh tương tác ngoài batch.

### 6.6. `cmd /C` chỉ thay process con

~~~powershell
cmd.exe /D /C 'set "LP_ENV_EMPTY_DEMO_2026=temp"'
~~~

Đây là lệnh được gọi **từ PowerShell** minh họa rằng thay đổi chỉ diễn ra trong `cmd.exe` con rồi biến mất khi nó thoát. Không kỳ vọng `$env:LP_ENV_EMPTY_DEMO_2026` của PowerShell cha được cập nhật bởi lệnh CMD này.

Để kiểm tra cùng một process CMD sau gán, hãy viết các lệnh trong một file `.cmd` hoặc vào đúng một phiên CMD con; đừng khởi chạy hai lần `cmd /C` độc lập rồi mong thấy trạng thái chung.

## 7. PowerShell: phân biệt `''` và `$null` theo phiên bản

### 7.1. Windows PowerShell 5.1 và PowerShell trước 7.5

Trong Windows PowerShell 5.1 và các phiên bản PowerShell 7 trước 7.5, phép:

~~~powershell
$env:LP_ENV_EMPTY_DEMO_2026 = ''
~~~

được xử lý như **xóa biến môi trường** khỏi session. Gán:

~~~powershell
$env:LP_ENV_EMPTY_DEMO_2026 = $null
~~~

cũng có ý nghĩa xóa trong tình huống này. Không thể suy rằng vì `''` là chuỗi rỗng ở ngôn ngữ PowerShell thì provider ở mọi phiên bản sẽ giữ khóa rỗng.

### 7.2. PowerShell 7.5 trở lên

PowerShell 7.5 thay đổi hành vi:

~~~powershell
$env:LP_ENV_EMPTY_DEMO_2026 = ''
Test-Path -LiteralPath 'Env:\LP_ENV_EMPTY_DEMO_2026'
~~~

Trong môi trường phù hợp, kết quả:

~~~text
True
~~~

Biến **tồn tại**, nhưng giá trị có độ dài bằng 0. Xóa bằng:

~~~powershell
$env:LP_ENV_EMPTY_DEMO_2026 = $null
Test-Path -LiteralPath 'Env:\LP_ENV_EMPTY_DEMO_2026'
~~~

Kết quả:

~~~text
False
~~~

Đây là thay đổi của **PowerShell environment variable syntax**. Không nhầm với giá trị `$null` của một biến PowerShell thường, nơi kiểu và API khác.

### 7.3. Cách xóa thể hiện ý định rõ và dùng được nhiều phiên bản

~~~powershell
$path = 'Env:\LP_ENV_EMPTY_DEMO_2026'
if (Test-Path -LiteralPath $path) {
    Remove-Item -LiteralPath $path -ErrorAction Stop
}
~~~

Ưu điểm:

- Tên cmdlet `Remove-Item` thể hiện đúng ý định **remove**, không dùng mẹo chuỗi rỗng.
- Khi có lỗi provider/quyền, `-ErrorAction Stop` cho phép script xử lý qua `try/catch`.
- Không phụ thuộc khả năng giữ giá trị rỗng xuất hiện từ PowerShell 7.5.

Nếu có tên biến chứa ký tự wildcard theo quy tắc provider, `-LiteralPath` tránh expansion tên đó. Với tên biến được lấy từ input, vẫn cần validate giới hạn hợp lệ trước khi tạo path.

### 7.4. `Set-Item` cũng có khác biệt với `''`

~~~powershell
Set-Item -LiteralPath 'Env:\LP_ENV_EMPTY_DEMO_2026' -Value 'present'
Set-Item -LiteralPath 'Env:\LP_ENV_EMPTY_DEMO_2026' -Value ''
~~~

Tài liệu PowerShell xác nhận từ **7.5**, Environment provider với `Set-Item` có thể giữ giá trị `''` mà không xóa khóa. Trên phiên bản cũ hơn, đừng dựa vào câu lệnh thứ hai để tạo biến “present-but-empty”.

Thay vì chỉ dựa vào output của `Get-Item` sau gán, nên đo cả sự **tồn tại** và **độ dài**.

### 7.5. `Remove-Item` khác `Clear-Item`

PowerShell có hai verb với ý định khác nhau: `Remove-Item` là loại bỏ item, còn `Clear-Item` là làm sạch nội dung của item theo cách provider hỗ trợ. Với Environment provider, cách diễn giải “clear” còn phụ thuộc implementation/phiên bản. **Không dùng `Clear-Item` như một cách đảm bảo giữ biến tồn tại với chuỗi rỗng** cho mọi PowerShell.

Khi cần xóa: dùng `Remove-Item`. Khi cần giữ biến rỗng: kiểm tra PowerShell `7.5+` và xác minh bằng `Test-Path`; với môi trường cũ, chọn cơ chế tạo environment khi khởi chạy child hoặc native API hỗ trợ.

### 7.6. Tránh lệnh vô tình xóa biến cấu hình thiết yếu

Đừng chuyển trực tiếp ví dụ sau sang biến thực:

~~~powershell
# KHÔNG thực hành với các biến hệ thống:
# $env:PATH = ''
# $env:TEMP = $null
# Remove-Item Env:\COMSPEC
~~~

Đặc biệt, `PATH` rỗng/xóa có thể làm thất bại việc tìm executable, toolchain hoặc script kế tiếp. Chỉ dùng tên lab và khôi phục trạng thái khi cần thử.

## 8. Phân biệt trạng thái bằng API thay vì chỉ in giá trị

### 8.1. `Test-Path Env:` kiểm tra sự hiện diện

~~~powershell
$name = 'LP_ENV_EMPTY_DEMO_2026'
$envPath = 'Env:\LP_ENV_EMPTY_DEMO_2026'

if (Test-Path -LiteralPath $envPath) {
    Write-Output 'present'
}
else {
    Write-Output 'missing'
}
~~~

Với PowerShell 7.5+ và biến đã đặt thành chuỗi rỗng, nhánh `present` vẫn đúng. Trong PowerShell 5.1, cùng phép `$env:NAME = ''` trước đó thường làm biến biến mất, nên nhánh `missing` đúng.

### 8.2. `Get-Item` giúp đọc giá trị khi biết biến tồn tại

~~~powershell
if (Test-Path -LiteralPath $envPath) {
    $item = Get-Item -LiteralPath $envPath -ErrorAction Stop
    Write-Output ('present; length={0}' -f $item.Value.Length)
}
else {
    Write-Output 'missing'
}
~~~

Không truy cập `.Value.Length` khi chưa kiểm tra biến có tồn tại: biến có thể không tìm thấy và cmdlet gây lỗi. Trong production, đối tượng vẫn có thể bị thay đổi giữa kiểm tra và truy xuất (*time of check/time of use*); khi quan trọng, bọc trong `try/catch`.

### 8.3. `GetEnvironmentVariables()`: kiểm tra khóa trong từ điển

~~~powershell
$name = 'LP_ENV_EMPTY_DEMO_2026'
$map = [Environment]::GetEnvironmentVariables()

if ($map.Contains($name)) {
    $value = [string]$map[$name]
    Write-Output ('present; length={0}' -f $value.Length)
}
else {
    Write-Output 'missing'
}
~~~

`GetEnvironmentVariables()` (không tham số) trả về dictionary chứa tên và giá trị của environment **process hiện tại**. Khi khóa tồn tại mà giá trị là `''`, `$map.Contains($name)` vẫn đúng, còn độ dài là `0`. Cách này giúp tránh đánh đồng “thiếu khóa” với “giá trị null/empty” ở tầng hiển thị.

Trên Windows, tên environment variable theo quy tắc hệ thống thông thường **không phân biệt hoa/thường**. Tuy nhiên, khi so sánh/gộp dữ liệu từ Registry, JSON, các OS khác và dictionary của ngôn ngữ, đừng dựa vào một quy tắc case chung cho mọi nguồn.

### 8.4. `GetEnvironmentVariable()` một mình chưa đủ trong mọi môi trường

~~~powershell
$value = [Environment]::GetEnvironmentVariable('LP_ENV_EMPTY_DEMO_2026')
Write-Output ('null-or-empty={0}' -f [string]::IsNullOrEmpty($value))
~~~

Nếu biến không tồn tại, method thường trả `$null`. Nếu biến tồn tại với giá trị rỗng trong runtime có hỗ trợ, method có thể trả chuỗi `''`. Nhưng hàm `IsNullOrEmpty` trả `True` cho **cả hai**; cần kiểm tra presence riêng khi hợp đồng ứng dụng yêu cầu phân biệt.

### 8.5. Không dùng so sánh “truthy” cho cấu hình nhạy về empty

~~~powershell
# Không đủ khi cần phân biệt missing và empty:
if ($env:LP_ENV_EMPTY_DEMO_2026) {
    Write-Output 'nonempty value'
}
~~~

Điều kiện trên chỉ cho biết giá trị có “truthy” theo PowerShell hay không; `$null`, `''` và một số dạng giá trị khác đều có thể đi vào nhánh false. Nếu ứng dụng cần phân biệt, kiểm tra riêng **có khóa** và **nội dung giá trị**:

~~~powershell
if (-not (Test-Path -LiteralPath 'Env:\LP_ENV_EMPTY_DEMO_2026')) {
    Write-Output 'config missing; consider a default'
}
elseif ($env:LP_ENV_EMPTY_DEMO_2026 -eq '') {
    Write-Output 'config explicitly empty'
}
else {
    Write-Output 'config has a nonempty value'
}
~~~

## 9. .NET: thay đổi quan trọng bắt đầu từ .NET 9

### 9.1. API Process scope, hành vi trước và sau .NET 9

Ví dụ C# khái niệm:

~~~csharp
Environment.SetEnvironmentVariable("LP_ENV_EMPTY_DEMO_2026", "");
~~~

Theo tài liệu thay đổi tương thích của Microsoft:

| Runtime | Gán `string.Empty` với `Environment.SetEnvironmentVariable(name, value)` | Gán `null` |
|---|---|---|
| .NET Framework / .NET trước **9** | Xóa biến Process. | Xóa biến Process. |
| .NET **9+** | Tạo/giữ biến Process có giá trị rỗng. | Xóa biến Process theo hợp đồng .NET. |

Điều này là **thay đổi hành vi**, không phải lỗi cú pháp. Một ứng dụng .NET được nâng runtime có thể bắt đầu phân biệt hai trạng thái trước đây cùng dẫn tới xóa biến.

### 9.2. Cần tách **runtime** với **lệnh PowerShell**

PowerShell 7.5 chạy trên nền .NET mới hơn các phiên bản trước; phần `$env:NAME = ''` được PowerShell xử lý theo provider của mình. Trình biên dịch C#, `ProcessStartInfo`, .NET API và PowerShell Env provider không phải một giao diện duy nhất.

Khi cần hành vi đúng qua nhiều runtime, **đừng thay ngầm `$null` bằng `''` hoặc ngược lại**. Tài liệu tương thích .NET 9 yêu cầu dùng `null` để xóa ở overload Process, và dùng `string.Empty` để giữ biến rỗng.

### 9.3. `ProcessStartInfo.Environment` có quy tắc riêng

Trong C#/.NET, một ứng dụng có thể tạo process con với environment được sửa riêng:

~~~csharp
using System;
using System.Diagnostics;

var psi = new ProcessStartInfo("example-program");
psi.UseShellExecute = false;

// Gửi khóa hiện diện nhưng giá trị rỗng cho child:
psi.Environment["LP_ENV_EMPTY_DEMO_2026"] = "";

// Nếu mục tiêu là không có khóa, xóa tường minh:
psi.Environment.Remove("LP_ENV_EMPTY_DEMO_2026");

// Không chạy psi ở ví dụ này: executable là placeholder.
~~~

Đoạn mã là ví dụ về **cách cấu hình environment của child trước khi khởi chạy**, không thực thi chương trình thật. Việc sửa `psi.Environment` không tự thay environment của process hiện tại.

Thay đổi tương thích .NET 9 cũng nêu rằng trước đây phép:

~~~csharp
psi.Environment["LP_ENV_EMPTY_DEMO_2026"] = null;
~~~

có thể tạo **giá trị rỗng** cho child, nhưng từ .NET 9 lại mang nghĩa **xóa khóa khỏi environment của child**. Vì vậy, tránh dựa vào `null` để biểu diễn chuỗi rỗng; dùng `""` cho empty, `Remove` cho missing.

### 9.4. Tại sao ưu tiên `Remove` thay cho “gán giá trị đặc biệt”?

Một operation tên `Remove` rõ nghĩa hơn và ít bị ảnh hưởng bởi thay đổi cách chuyển đổi `null` hoặc empty string:

~~~csharp
psi.Environment.Remove("LP_ENV_EMPTY_DEMO_2026");
~~~

Tương tự trong PowerShell, `Remove-Item -LiteralPath 'Env:\NAME'` diễn đạt đúng ý định xóa.

### 9.5. Cảnh báo về overload `User` và `Machine`

`SetEnvironmentVariable(name, value, EnvironmentVariableTarget.Process)` và overload với `User` / `Machine` **khác phạm vi lưu**. Thay đổi empty string ở .NET 9 không cho phép suy rằng mọi cách gọi với `User` / `Machine` đều giữ một giá trị rỗng trong Registry.

Theo tài liệu PowerShell về biến persistent trên Windows, **gán chuỗi rỗng ở User/Machine scope được dùng để xóa giá trị lưu lâu dài**. Bài này chỉ **giới thiệu**, không chạy ví dụ thay đổi Registry.

## 10. Win32 API: phân biệt con trỏ NULL và chuỗi độ dài 0

Windows có API `SetEnvironmentVariableW` ở tầng native:

~~~c
// Ví dụ API khái niệm; không biên dịch hoặc chạy trong lab.
SetEnvironmentVariableW(L"LP_ENV_EMPTY_DEMO_2026", L"");
SetEnvironmentVariableW(L"LP_ENV_EMPTY_DEMO_2026", NULL);
~~~

Ở đây:

- `L""` là chuỗi Unicode **rỗng**. Nó không phải con trỏ null.
- `NULL` là con trỏ null; tài liệu Microsoft chỉ rõ `lpValue = NULL` thì biến bị **xóa khỏi environment của current process**.
- Hàm chỉ ảnh hưởng **process hiện tại**, không làm thay đổi environment của process khác hoặc những biến lưu lâu dài ở User/Machine.

Đây là lý do mô hình Windows ở tầng API **có thể biểu diễn** biến hiện diện với chuỗi rỗng dù `cmd.exe set NAME=` không cung cấp cách tạo trạng thái ấy. Không nên cố tạo “rỗng thật” bằng thủ thuật escape khoảng trắng hoặc quote trong CMD: `' '` là whitespace, `'""'` là hai ký tự dấu nháy khi được lưu như giá trị, **không** phải chuỗi rỗng.

### 10.1. Kiểm chứng kết quả API

Nếu đang phát triển chương trình gọi Win32, cần phân biệt:

1. Kết quả trả về của `SetEnvironmentVariableW`.
2. Mã lỗi qua `GetLastError` khi thao tác thất bại.
3. Có khóa hay không sau thao tác.
4. Giá trị độ dài 0 hay giá trị không rỗng.

Không chỉ gọi `GetEnvironmentVariableW` rồi kiểm tra độ dài mà bỏ qua quy tắc trả về và `GetLastError`: độ dài 0 có thể cần phân biệt “biến rỗng” với “biến không tồn tại”.

## 11. User/Machine persistent: đừng mang quy tắc Process áp dụng bừa

### 11.1. Chỉ đọc biến persistent để quan sát

Trong PowerShell chạy **trên Windows**, có thể đọc cấu hình User/Machine:

~~~powershell
$userVars = [Environment]::GetEnvironmentVariables('User')
$machineVars = [Environment]::GetEnvironmentVariables('Machine')

# Chỉ kiểm tra tên giả, không in tất cả environment:
$userVars.Contains('LP_ENV_EMPTY_DEMO_2026')
$machineVars.Contains('LP_ENV_EMPTY_DEMO_2026')
~~~

Nếu biến thử nghiệm chưa từng được lưu persistent, hai kết quả thường là `False`. Không làm thí nghiệm ghi persistent để cố tạo kết quả `True`; chỉ cần hiểu dictionary đại diện cho **phạm vi khác** với Process.

### 11.2. API ghi cấu hình User/Machine

Ví dụ **lý thuyết**, được comment có chủ đích:

~~~powershell
# KHÔNG chạy trong bài lab, vì có thể tác động cấu hình lâu dài.
# [Environment]::SetEnvironmentVariable('LP_ENV_EMPTY_DEMO_2026', 'hello', 'User')
# [Environment]::SetEnvironmentVariable('LP_ENV_EMPTY_DEMO_2026', '', 'User')
# [Environment]::SetEnvironmentVariable('LP_ENV_EMPTY_DEMO_2026', '', 'Machine')
~~~

Trên Windows, overload `User` và `Machine` được dùng để thay đổi Registry-backed environment. Theo hướng dẫn Microsoft, **đặt chuỗi rỗng ở những scope này là thao tác xóa biến persistent**, khác ý nghĩa của empty string ở Process scope trên runtime hiện đại.

Chỉ thay `User` hoặc `Machine` khi có yêu cầu cấu hình thực, phạm vi được duyệt, backup và cơ chế kiểm tra sau thay đổi. `Machine` thường cần quyền admin và ảnh hưởng rộng.

### 11.3. Một biến có thể “biến mất” ở User nhưng vẫn còn trong Process

Giả sử:

~~~text
Trước:
  User Registry:   DEMO = "user-value"
  Process A:       DEMO = "user-value"

Sau khi xóa ở User Registry:
  User Registry:   (không có DEMO)
  Process A:       DEMO = "user-value"   <-- vẫn là môi trường cũ
  Process B:       tùy launcher và môi trường cha lúc được tạo
~~~

Process đã chạy thường **không tự đồng bộ** environment theo Registry. Ngược lại, xóa `$env:DEMO` ở Process A không có nghĩa xóa `DEMO` đã lưu trong User/Machine.

### 11.4. Thông báo thay đổi môi trường không sửa trực tiếp mọi process

Windows và công cụ cấu hình hệ thống có cơ chế thông báo thay đổi cài đặt môi trường, ví dụ `WM_SETTINGCHANGE` trong những tình huống phù hợp. Nhưng ứng dụng có quyền quyết định có phản ứng/đọc lại cấu hình hay không. **Không** coi thông báo này là một phép cập nhật tự động môi trường của mọi process đang chạy.

## 12. setx.exe: lưu lâu dài không phải là lệnh xóa hiện tại

`setx` khác `set` của CMD:

| Lệnh | Phạm vi thay đổi thường gặp | Cần biết |
|---|---|---|
| `cmd.exe: set "DEMO=abc"` | Process CMD hiện tại. | Child sau đó có thể thừa hưởng; process cha không thay đổi. |
| `cmd.exe: set "DEMO="` | Xóa biến khỏi Process CMD. | Không xóa User/Machine persistent. |
| `setx DEMO abc` | Lưu biến User cho phiên tương lai theo cấu hình Windows. | Không cập nhật CMD hiện tại. |
| `setx DEMO abc /M` | Lưu biến Machine (cần quyền thích hợp). | Có phạm vi toàn máy, không dùng tùy tiện. |

### 12.1. Vì sao không dùng setx để xóa?

Tài liệu Microsoft nêu `setx` dùng **tạo/sửa** biến persistent, **không dùng để xóa** những giá trị User/Machine đã lưu. Không suy từ `set "NAME="` rằng `setx NAME ""` sẽ có cùng tác dụng ở Registry; việc xử lý quote và giá trị có thể khác nhau.

Nếu cần xóa một biến persistent thật, dùng giao diện cấu hình Windows được phê duyệt hoặc API User/Machine phù hợp và xác minh hậu điều kiện — không thử bằng `setx`.

### 12.2. setx không cập nhật cửa sổ đang chạy

~~~text
CMD hiện tại:
  setx APP_MODE test    --> ghi cấu hình persistent
  echo %APP_MODE%       --> có thể vẫn là giá trị trước đó

Terminal/ứng dụng mới:
  APP_MODE phụ thuộc environment mà launcher cung cấp khi tạo process
~~~

Không hiểu lầm “lệnh báo thành công” thành “mọi terminal đang chạy đã nhận giá trị mới”. Khi cần biến cho script hiện tại, thay đổi Process scope ngay trong chính process đó hoặc cung cấp trực tiếp cho command.

### 12.3. Rủi ro với PATH và giá trị dài

Microsoft cảnh báo `setx` có thể **mở rộng** các tham chiếu biến trong giá trị khi ghi và tài liệu còn nêu giới hạn độ dài/truncation trong tình huống sử dụng. Điều này đặc biệt nguy hiểm với `PATH`: ghi lại một PATH mở rộng/dài có thể làm mất thành phần hoặc đứt chuỗi tham chiếu.

Không thực hành:

~~~bat
rem KHÔNG chạy: minh họa hành vi có rủi ro đối với cấu hình hệ thống.
rem setx PATH "%PATH%;C:\Tools"
rem setx PATH "C:\Tools" /M
~~~

Nếu cần sửa PATH lâu dài, dùng quy trình quản trị thích hợp, sao lưu giá trị cũ, kiểm tra kết quả và phạm vi. Nếu chỉ cần tool trong một script, ưu tiên `PATH` của process hiện tại mà không động chạm Registry.

## 13. Biến của process cha, process con và “xóa tạm thời”

### 13.1. Child nhận environment khi khởi chạy

~~~text
PowerShell A (parent)
  DEMO = "parent"
       |
       +--> start cmd.exe B
                    |
                    +--> B nhận bản sao DEMO="parent"
                    +--> B xóa DEMO bằng set "DEMO="
                    +--> B kết thúc

PowerShell A vẫn có DEMO="parent".
~~~

Không có cơ chế tự động để một child dùng `set` hoặc `$env:` và làm thay đổi trực tiếp biến môi trường của parent. Kết quả có thể khác nếu parent và child **giao tiếp qua file, IPC hoặc API quản lý khác**, nhưng đó là giao thức riêng, không phải inheritance environment mặc định.

### 13.2. Xóa trước khi chạy child để tránh truyền biến

Giả sử một ứng dụng con không được phép nhận một biến chứa secret. Đối với một shell controller, có thể tạo môi trường riêng **cho child** thay vì thay global/parent environment. Cơ chế cụ thể phụ thuộc launcher:

- Với .NET `ProcessStartInfo.Environment`, dùng `Remove(name)` trên environment riêng của child.
- Với CMD trong batch, dùng `setlocal` rồi xóa trong scope trước khi gọi child.
- Với PowerShell, có thể dùng các cơ chế truyền environment riêng của phiên bản/runtime được hỗ trợ hoặc tạo process con dưới một môi trường mới; đừng vô tình xóa biến khỏi session làm việc lâu dài.

**Không in secret để kiểm chứng**. Chỉ kiểm tra **khóa có tồn tại** trong process con và đảm bảo chính sách không cho phép lộ giá trị.

### 13.3. Cần xác định “unset” trước hay sau khi start?

| Thời điểm | Kết quả |
|---|---|
| Parent xóa biến trước khi tạo child | Child mới thường không nhận biến từ parent. |
| Parent xóa biến sau khi child đã start | Child đang chạy thường không tự mất giá trị đã nhận. |
| Child tự xóa biến trong phiên riêng | Parent không tự đổi. |
| User/Machine thay đổi sau khi cả hai đã chạy | Không bảo đảm hai process tự nhận thay đổi. |

Đây cũng là lý do kiểm thử environment phải thực hiện **trong process thực tế đang chạy nghiệp vụ**, không chỉ trong terminal phát triển.

## 14. Cú pháp tương tự trên Unix và Bash: unset không giống empty

Trong POSIX shell hoặc Bash:

~~~sh
unset LP_ENV_EMPTY_DEMO_2026

LP_ENV_EMPTY_DEMO_2026=''
export LP_ENV_EMPTY_DEMO_2026
~~~

Khác với CMD, hai lệnh có mục đích khác nhau:

- `unset NAME`: xóa biến shell/environment khỏi ngữ cảnh shell hiện tại.
- `NAME=''` rồi `export NAME`: tạo biến được xuất sang environment với chuỗi rỗng.

Kiểm tra presence bằng parameter expansion POSIX:

~~~sh
if [ "${LP_ENV_EMPTY_DEMO_2026+x}" = x ]; then
    printf '%s\n' 'variable is set'
else
    printf '%s\n' 'variable is unset'
fi
~~~

Với biến hiện diện nhưng rỗng, kiểm tra `-z` vẫn đúng:

~~~sh
if [ -z "$LP_ENV_EMPTY_DEMO_2026" ]; then
    printf '%s\n' 'empty or unset by value-only check'
fi
~~~

Vì vậy phải kết hợp kiểm tra **presence** và **giá trị** nếu ứng dụng cần phân biệt. Trong WSL, Git Bash, Cygwin hoặc MSYS2, hãy biết script đang chạy trong Unix-like shell nào và process đích là Windows native hay Unix; không tự áp ngữ nghĩa `cmd.exe set` lên Bash.

### 14.1. Bảng đối chiếu bốn cú pháp phổ biến

| Mục tiêu | POSIX sh/Bash | cmd.exe | PowerShell 7.5+ |
|---|---|---|---|
| Đặt giá trị `hello` | `export NAME=hello` | `set "NAME=hello"` | `$env:NAME = 'hello'` |
| **Xóa** khóa | `unset NAME` | `set "NAME="` | `Remove-Item Env:\NAME` hoặc `$env:NAME=$null` |
| **Giữ khóa rỗng** | `export NAME=''` | Không thực hiện được bằng `set NAME=`. | `$env:NAME = ''` |
| Kiểm tra missing vs empty | `${NAME+x}` và `-z` | `if defined` theo giới hạn CMD | `Test-Path Env:\NAME` và `Get-Item` |

Đây là **so sánh ngữ nghĩa**, không phải bộ lệnh có thể copy trực tiếp từ cột này sang cột khác. Trên PowerShell 5.1, hàng “giữ khóa rỗng” bằng cú pháp `$env:NAME = ''` **không đạt mục đích**.

## 15. Ứng dụng thực tế: default, override và secret

### 15.1. Một chương trình dùng default khi **thiếu** khóa

Giả sử ứng dụng có hợp đồng:

~~~text
LP_APP_ENDPOINT missing --> dùng endpoint mặc định
LP_APP_ENDPOINT ""      --> báo lỗi "endpoint was explicitly cleared"
LP_APP_ENDPOINT "...url" --> dùng URL người vận hành nhập
~~~

Nếu script chỉ làm:

~~~powershell
if ([string]::IsNullOrEmpty($env:LP_APP_ENDPOINT)) {
    Write-Output 'use default'
}
~~~

thì đã **gộp hai trạng thái khác nhau**. Mẫu tốt hơn, chỉ đọc:

~~~powershell
if (-not (Test-Path -LiteralPath 'Env:\LP_APP_ENDPOINT')) {
    Write-Output 'configuration missing'
}
elseif ($env:LP_APP_ENDPOINT -eq '') {
    Write-Output 'configuration explicitly empty'
}
else {
    Write-Output 'configuration supplied'
}
~~~

Đây là minh họa cách xử lý theo hợp đồng; không nên in giá trị endpoint/secret ra log. Với PowerShell trước 7.5, nhánh “explicitly empty” ít khi được tạo qua phép gán `$env:...=''` nhưng vẫn có thể xuất hiện từ environment khởi chạy bằng cơ chế khác.

### 15.2. Empty không có nghĩa “vô hiệu hóa một tùy chọn” ở mọi ứng dụng

Một công cụ có thể quy định:

- Missing: dùng mặc định.
- Empty: cấu hình không hợp lệ.
- `false`, `0` hoặc `off`: tắt tính năng.

Không đưa `NAME=''` vào một script deploy chỉ vì muốn “không dùng giá trị cũ” khi chưa biết ứng dụng diễn giải empty thế nào. Trong CMD nó có thể **xóa biến**, làm ứng dụng chọn lại default, trái hẳn ý định muốn “cấu hình rỗng rõ ràng”.

### 15.3. Secret: xóa environment không thu hồi những gì đã lộ

Nếu biến chứa token, việc xóa biến ở một shell:

- Không thu hồi token đã được ứng dụng đọc, lưu trong bộ nhớ hoặc gửi qua mạng.
- Không xóa token khỏi process con đã khởi chạy trước đó.
- Không xóa secret khỏi log, dump hoặc lịch sử shell.
- Không thay thế cơ chế **rotate/revoke credential** của hệ thống.

Khi buộc phải kiểm chứng, chỉ in trạng thái **present/missing** và không in giá trị.

### 15.4. PATH rỗng và PATH bị xóa có thể tạo lỗi khác nhau

Windows dùng `PATH` để tra cứu executable; nhiều công cụ còn có logic fallback hoặc tham chiếu environment riêng. Một script gán rỗng `PATH` rồi chạy `cmd`, `powershell` hay tiện ích ngoài có thể không tìm được chương trình.

Tình huống nguy hiểm hơn là:

~~~bat
rem Không chạy trên máy thật; có thể làm hỏng command lookup trong CMD.
rem set "PATH="
~~~

Nếu thật sự cần thay PATH của process con để test, hãy dùng launcher có environment riêng và executable **đường dẫn tuyệt đối**, kiểm tra dữ liệu giả, không thay đổi biến toàn máy. Có thể kiểm tra file thực thi bằng `Get-Command`, `where.exe` theo môi trường đang xét.

### 15.5. Chuỗi chứa dấu cách không phải empty

~~~powershell
$testValue = ' '
Write-Output $testValue.Length               # 1
Write-Output ([string]::IsNullOrEmpty($testValue))   # False
Write-Output ([string]::IsNullOrWhiteSpace($testValue)) # True
~~~

`IsNullOrWhiteSpace` có ý nghĩa riêng, không được dùng thay `IsNullOrEmpty` một cách vô thức. Một số cấu hình cho phép khoảng trắng là dữ liệu hợp lệ; việc tự động `Trim()` cũng có thể làm sai hợp đồng ứng dụng.

### 15.6. Windows không phân biệt hoa/thường ở tên environment

Trong Windows native, `DEMO` và `demo` thường tham chiếu cùng một environment variable theo quy tắc so sánh tên của hệ thống. Điều này khác môi trường Unix, nơi tên `FOO` và `foo` có thể là **hai biến khác nhau**. Khi truyền biến qua WSL, container, SSH hoặc launcher cross-platform, không giả định quy tắc tên luôn giống nhau.

## 16. Lỗi thường gặp và cách chẩn đoán

### 16.1. “Đặt `$env:NAME = ''` thì biến biến mất trên máy này, nhưng máy kia vẫn còn”

**Nguyên nhân:** Khác phiên bản PowerShell; từ 7.5 hỗ trợ giữ giá trị rỗng. **Cách sửa:** Đo `$PSVersionTable.PSVersion`, kiểm tra presence bằng `Test-Path Env:` và quy định rõ cần empty hay delete.

### 16.2. “`set NAME=` không tạo biến rỗng trong CMD”

**Nguyên nhân:** CMD `set` coi giá trị rỗng là xóa. **Cách sửa:** Nếu cần missing, đây là thao tác đúng. Nếu cần present-but-empty, dùng API/launcher hỗ trợ và xác minh trong process đích.

### 16.3. “`echo %NAME%` không hiện gì nên nghĩ biến không tồn tại”

**Nguyên nhân:** Giá trị rỗng và missing có thể hiển thị giống nhau. **Cách sửa:** Kiểm tra khóa, không chỉ đọc chuỗi; khi cần phân biệt thật sự, dùng provider hoặc API có biểu diễn trạng thái rỗng.

### 16.4. “`GetEnvironmentVariable()` trả dữ liệu rỗng nên nghĩ đã xóa”

**Nguyên nhân:** Kết quả có thể là `$null` hoặc `''`; `IsNullOrEmpty` không phân biệt. **Cách sửa:** Kết hợp `GetEnvironmentVariables().Contains(name)`.

### 16.5. “`Set-Item Env:\NAME -Value ''` hoạt động khác hai máy”

**Nguyên nhân:** Environment provider hỗ trợ giữ empty string từ PowerShell 7.5. **Cách sửa:** Chọn ngữ nghĩa theo phiên bản và xác minh với `Test-Path`.

### 16.6. “`Remove-Item` báo không tìm thấy đường dẫn”

**Nguyên nhân:** Biến đã bị xóa hoặc chưa từng tồn tại. **Cách sửa:** Kiểm tra presence trước khi Remove; quyết định trạng thái missing đã là thành công hay lỗi theo nghiệp vụ.

### 16.7. “`Clear-Item` không cho trạng thái mong muốn”

**Nguyên nhân:** Clear mang nghĩa làm sạch giá trị tùy provider, không phải một quy tắc cross-version bảo đảm present-but-empty. **Cách sửa:** Dùng `Remove-Item` để xóa; dùng thao tác gán `''` có kiểm chứng ở phiên bản hỗ trợ nếu cần empty.

### 16.8. “Nâng .NET lên 9 làm API gán `string.Empty` giữ biến thay vì xóa”

**Nguyên nhân:** Breaking change .NET 9. **Cách sửa:** Nếu muốn xóa, truyền `null` theo hợp đồng `Environment.SetEnvironmentVariable` của .NET 9, hoặc dùng API Remove thích hợp cho dictionary; viết test regression.

### 16.9. “`ProcessStartInfo.Environment[name]=null` sau nâng runtime xóa biến”

**Nguyên nhân:** .NET 9 thay đổi cách xử lý null của environment dictionary cho child. **Cách sửa:** Dùng `""` khi muốn child nhận empty, và `Remove` khi muốn missing.

### 16.10. “Đặt biến bằng setx rồi CMD hiện tại không thấy”

**Nguyên nhân:** `setx` ghi cấu hình persistent cho môi trường tương lai, không tự sửa environment process đang chạy. **Cách sửa:** Khởi tạo môi trường cho process mới theo cơ chế launcher phù hợp, hoặc đặt biến Process riêng nếu cần dùng ngay.

### 16.11. “Dùng setx để xóa mà không xóa được persistent variable”

**Nguyên nhân:** `setx` không phải công cụ xóa Registry-backed User/Machine env. **Cách sửa:** Dùng interface cấu hình hoặc API thích hợp, tránh thử trên biến thật khi chưa có backup.

### 16.12. “Xóa User variable nhưng terminal cũ vẫn có giá trị”

**Nguyên nhân:** Mỗi process giữ bản môi trường của mình. **Cách sửa:** Kiểm tra riêng Process/User/Machine, không kỳ vọng tự đồng bộ.

### 16.13. “Child vẫn thấy token sau khi parent xóa token”

**Nguyên nhân:** Child được tạo trước khi xóa; giá trị đã được kế thừa. **Cách sửa:** Kiểm soát environment ngay khi launch, thu hồi token nếu đã rò rỉ; không chỉ sửa parent.

### 16.14. “Hai công cụ báo khác nhau về biến cùng tên”

**Nguyên nhân:** Chúng chạy trong process khác, runtime khác, hoặc một công cụ dùng Registry scope còn công cụ kia đọc Process. **Cách sửa:** Ghi rõ process, thời điểm, phiên bản, scope và API của từng phép kiểm tra.

### 16.15. “Tên biến khác chữ hoa/thường tạo hai mục trong một môi trường”

**Nguyên nhân:** Trộn kết quả Windows và Unix hoặc dictionary chưa chuẩn hóa. **Cách sửa:** Áp dụng quy tắc case theo OS/process đích; không ghi đè key khác chỉ vì chuyển đổi chữ hoa/thường.

### 16.16. “Gán một dấu cách để giả làm rỗng”

**Nguyên nhân:** `' '` có độ dài 1, không phải chuỗi rỗng. **Cách sửa:** Chỉ dùng whitespace khi app có hợp đồng chấp nhận nó.

### 16.17. “Xóa PATH khiến công cụ phía sau không chạy”

**Nguyên nhân:** PATH điều khiển command lookup. **Cách sửa:** Không thử trên biến hệ thống; khoanh vùng test trong child và dùng executable path rõ.

### 16.18. “Ghi giá trị bằng setx khiến PATH bị cắt hoặc tham chiếu bị bung”

**Nguyên nhân:** Giới hạn/behavior của `setx` với độ dài và mở rộng reference. **Cách sửa:** Không dùng `setx PATH ...` như thói quen; dùng quy trình quản lý cấu hình có backup và xác minh.

### 16.19. “Biến không có, nhưng ứng dụng vẫn chạy theo giá trị cũ”

**Nguyên nhân:** Ứng dụng có thể đã cache cấu hình trong bộ nhớ hoặc dùng default/file config khác. **Cách sửa:** Xem hợp đồng ứng dụng, kiểm tra process đích và thời điểm nó đọc environment.

### 16.20. “Dùng `$env:NAME` làm điều kiện và bỏ qua giá trị `0`”

**Nguyên nhân:** Trộn ngữ nghĩa Boolean, string, missing và empty. **Cách sửa:** Kiểm tra presence trước rồi parse giá trị theo schema; không dựa vào conversion ngầm.

## 17. Lab PowerShell: cùng phép gán, khác phiên bản

**Mục tiêu:** Quan sát trực tiếp `present`, `missing`, `length=0` trên PowerShell đang chạy. Lab **chỉ thay một biến giả trong process hiện tại**, không sửa Registry, User/Machine, PATH hoặc file nào. Nếu tên thử nghiệm đã tồn tại, lab **dừng trước khi thay đổi** để không đụng vào dữ liệu đang có.

### 17.1. Chạy trọn khối trong PowerShell

~~~powershell
& {
    $name = 'LP_ENV_EMPTY_DEMO_2026'
    $path = 'Env:\LP_ENV_EMPTY_DEMO_2026'

    if (Test-Path -LiteralPath $path) {
        throw 'Demo variable already exists; use a separate test session'
    }

    function Show-DemoEnvironment {
        param(
            [string]$Step,
            [string]$Name
        )

        $map = [Environment]::GetEnvironmentVariables()
        if ($map.Contains($Name)) {
            $value = [string]$map[$Name]
            Write-Output ('{0}: present length={1}' -f $Step, $value.Length)
        }
        else {
            Write-Output ('{0}: missing' -f $Step)
        }
    }

    try {
        Write-Output ('PowerShell version: {0}' -f $PSVersionTable.PSVersion)

        $env:LP_ENV_EMPTY_DEMO_2026 = 'alpha'
        Show-DemoEnvironment -Step 'nonempty' -Name $name

        $env:LP_ENV_EMPTY_DEMO_2026 = ''
        Show-DemoEnvironment -Step 'assigned-empty' -Name $name

        $env:LP_ENV_EMPTY_DEMO_2026 = $null
        Show-DemoEnvironment -Step 'assigned-null' -Name $name

        $env:LP_ENV_EMPTY_DEMO_2026 = 'beta'
        Set-Item -LiteralPath $path -Value '' -ErrorAction Stop
        Show-DemoEnvironment -Step 'set-item-empty' -Name $name

        if (Test-Path -LiteralPath $path) {
            Remove-Item -LiteralPath $path -ErrorAction Stop
        }
        Show-DemoEnvironment -Step 'removed' -Name $name
    }
    finally {
        # Chỉ dọn biến thử nghiệm; không đụng biến người dùng khác.
        if (Test-Path -LiteralPath $path) {
            Remove-Item -LiteralPath $path -ErrorAction Stop
        }
    }
}
~~~

### 17.2. Kết quả dự kiến trên Windows PowerShell 5.1 / PowerShell trước 7.5

~~~text
PowerShell version: 5.1.x   (hoặc 7.0–7.4)
nonempty: present length=5
assigned-empty: missing
assigned-null: missing
set-item-empty: missing
removed: missing
~~~

### 17.3. Kết quả dự kiến trên PowerShell 7.5+

~~~text
PowerShell version: 7.5.x   (hoặc mới hơn)
nonempty: present length=5
assigned-empty: present length=0
assigned-null: missing
set-item-empty: present length=0
removed: missing
~~~

Số phiên bản thực tế được in từ phiên của người học, không phải ký tự `x` cố định. Nếu kết quả khác kỳ vọng, kiểm tra phiên bản/provider/runtime hoặc cách môi trường được tạo. Lab đo **trạng thái thực** thay vì ép kết quả mong muốn.

### 17.4. Giải thích từng chuyển trạng thái

1. `'alpha'` đặt giá trị độ dài 5.
2. `''` làm hành vi phân nhánh theo phiên bản PowerShell.
3. `$null` qua cú pháp `$env:` mang nghĩa xóa trong PowerShell mới; ở phiên cũ cũng xóa.
4. `Set-Item Env:` có thay đổi khả năng giữ empty từ 7.5.
5. `Remove-Item` xóa rõ ràng nếu khóa còn tồn tại.
6. `finally` dọn phần thử nghiệm nếu xảy ra lỗi sau khi tạo biến.

### 17.5. Bài tập mở rộng

1. Đổi giá trị `'alpha'` thành `' '`. Chiều dài và `IsNullOrWhiteSpace` ra sao?
2. Sau `assigned-empty`, thêm `Test-Path -LiteralPath $path`. Trên hai phiên bản kết quả khác nhau thế nào?
3. Đổi `'beta'` thành `'0'`. Tên biến có còn tồn tại và length bằng mấy?
4. Sau `assigned-null`, thử `[Environment]::GetEnvironmentVariables().Contains($name)` thay vì in `$env:NAME`. Nó chứng minh điều gì?
5. Đề xuất cách xử lý nếu script cần **bảo đảm khóa tồn tại và rỗng** trên Windows PowerShell 5.1. Vì sao không chỉ dựa vào `$env:NAME=''`?

**Tiêu chí đạt:** Giải thích đúng bảng kết quả theo phiên bản; không để lại biến thử nghiệm và không sửa User/Machine persistent.

## 18. Lab cmd.exe: setlocal, giá trị có nội dung và xóa

**Mục tiêu:** Xác minh `set "NAME="` mang nghĩa xóa trong CMD, và hiểu `setlocal` giúp phục hồi environment của batch. Không cần admin, không tác động Registry.

### 18.1. Tạo một file batch mới trong thư mục thực hành

Tạo file `demo-env-delete.cmd` trong một thư mục bạn sở hữu, **không ghi đè file có sẵn**. Nội dung:

~~~bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "LP_ENV_EMPTY_DEMO_2026=alpha"
if defined LP_ENV_EMPTY_DEMO_2026 (
    echo after-set: defined
) else (
    echo after-set: missing
)

set "LP_ENV_EMPTY_DEMO_2026="
if defined LP_ENV_EMPTY_DEMO_2026 (
    echo after-empty: defined
) else (
    echo after-empty: missing
)

endlocal
echo batch completed
~~~

### 18.2. Chạy bằng CMD, hoặc từ PowerShell qua CMD con

Trong CMD:

~~~bat
cmd.exe /D /C demo-env-delete.cmd
~~~

Trong PowerShell, nếu file nằm tại working directory:

~~~powershell
& cmd.exe /D /C '.\demo-env-delete.cmd'
~~~

### 18.3. Kết quả dự kiến

~~~text
after-set: defined
after-empty: missing
batch completed
~~~

`setlocal` giữ việc thay đổi environment trong scope batch và `endlocal` khôi phục environment của CMD process gọi batch. Nếu chạy từ PowerShell, toàn bộ thay đổi cũng nằm trong CMD child, không đẩy ngược vào PowerShell cha.

### 18.4. Thử nghiệm có kiểm soát

- Thêm một dấu cách **sau** chữ `alpha` trong lệnh `set NAME=alpha ` không có quote để thấy rủi ro trailing whitespace; không làm trên biến thật.
- Thử `set "NAME= "` rồi `if defined NAME`. Chuỗi một space vẫn là giá trị **không rỗng**.
- Thêm `set "NAME=0"`; đây là chuỗi một ký tự, không phải biến bị xóa.
- Dùng `setlocal` lồng nhau nếu muốn hiểu cách environment quay về giá trị ở scope ngoài.

Không dùng demo để xóa `PATH`, `TEMP` hay `COMSPEC`. Nếu một lệnh batch có output khác dự kiến, kiểm tra có chạy đúng dưới `cmd.exe` không, có đặt trong dấu ngoặc gây percent expansion sớm hay không và có bật delayed expansion không.

## 19. Lab .NET trong PowerShell: quan sát thay đổi từ runtime

**Mục tiêu:** Dùng `[Environment]::SetEnvironmentVariable()` trong **Process scope**, kiểm tra khóa qua dictionary, quan sát mốc phiên bản .NET. Lab không dùng User/Machine hoặc Registry.

### 19.1. Chạy đoạn nhỏ

~~~powershell
& {
    $name = 'LP_ENV_EMPTY_DEMO_2026'
    $path = 'Env:\LP_ENV_EMPTY_DEMO_2026'

    if (Test-Path -LiteralPath $path) {
        throw 'Demo variable already exists; skip this test'
    }

    try {
        [Environment]::SetEnvironmentVariable($name, 'alpha')
        Write-Output ('value-set: {0}' -f
            [Environment]::GetEnvironmentVariables().Contains($name))

        [Environment]::SetEnvironmentVariable($name, '')
        $map = [Environment]::GetEnvironmentVariables()

        if ($map.Contains($name)) {
            Write-Output ('after-empty: present length={0}' -f
                ([string]$map[$name]).Length)
        }
        else {
            Write-Output 'after-empty: missing'
        }
    }
    finally {
        if (Test-Path -LiteralPath $path) {
            Remove-Item -LiteralPath $path -ErrorAction Stop
        }
    }
}
~~~

### 19.2. Kết quả dự kiến theo runtime

| Runtime của lệnh .NET | Dòng đầu | Dòng thứ hai |
|---|---|---|
| Trước .NET 9 / .NET Framework | `value-set: True` | `after-empty: missing` |
| .NET 9+ | `value-set: True` | `after-empty: present length=0` |

Khác biệt này đến từ API `Environment.SetEnvironmentVariable`, không phải thay đổi của CMD `set`. Nếu PowerShell là 7.5+, khả năng cao runtime phù hợp với nhánh mới; tuy nhiên khi chẩn đoán vấn đề, ghi lại **phiên bản runtime thực** thay vì suy đoán.

### 19.3. Vì sao không thử `$null` trong cùng lab?

Tài liệu về PowerShell và .NET trong các thế hệ khác nhau có những cách mô tả riêng cho `$null` khi gọi method .NET. Để tránh dạy một quy tắc sai cho toàn bộ runtime/overload, bài lab chỉ kiểm tra **empty string** và dùng **Remove-Item** để cleanup. Ở ứng dụng .NET thật, hãy dựa vào tài liệu đúng version (đặc biệt breaking change .NET 9), chọn API có ngữ nghĩa rõ và kiểm thử.

## 20. Thiết kế kiểm thử regression cho ứng dụng phụ thuộc biến rỗng

### 20.1. Đừng chỉ kiểm tra output hiển thị

Một test đầy đủ nên kiểm tra ít nhất:

| Điều cần test | Ví dụ điều kiện | Tại sao |
|---|---|---|
| Khóa **không tồn tại** | `Contains(name) == false` | Chứng minh unset, không chỉ “in ra trống”. |
| Khóa tồn tại, giá trị rỗng | `Contains(name) == true` và `value.Length == 0` | Chứng minh present-but-empty. |
| Giá trị chứa khoảng trắng | `value.Length == 1` khi value là `' '` | Không nhầm whitespace với empty. |
| Giá trị `'0'` | `value == '0'` | Không ép kiểu Boolean/số ngoài ý muốn. |
| Child inheritance | Kiểm tra môi trường **trong child** | Không suy từ trạng thái của parent. |
| User/Machine settings | So sánh với nguồn persistent **chỉ đọc** | Tách scope Registry và Process. |
| Không rò secret | Log chỉ trạng thái / chiều dài phù hợp | Tránh in giá trị nhạy cảm. |

### 20.2. Ma trận tối thiểu trước khi triển khai

| Nền tảng | Chương trình | Hai hành vi cần xác nhận |
|---|---|---|
| Windows | `cmd.exe` | `set "NAME="` xóa; `setlocal` khôi phục. |
| Windows | Windows PowerShell 5.1 | `$env:NAME=''` thường xóa; `Remove-Item` xóa tường minh. |
| Windows | PowerShell 7.5+ | `$env:NAME=''` giữ rỗng; `$env:NAME=$null` xóa. |
| Windows | .NET Framework / .NET 8 | Method SetEnvironmentVariable với empty có hành vi cũ. |
| Windows | .NET 9+ | Method SetEnvironmentVariable với empty giữ present-but-empty. |
| Windows | Launcher ProcessStartInfo | `"name" = ""` so với `Remove("name")`. |
| Linux/WSL | POSIX sh/Bash | `unset NAME` so với `export NAME=''`. |

Không nhất thiết mỗi hệ thống phải cài đủ tất cả phiên bản; mục tiêu là **document dependency** để test trên môi trường thực cần hỗ trợ. Nếu app chỉ chạy trên một phiên bản, hãy pin version và viết test tương ứng thay vì áp dụng suy luận rộng.

### 20.3. Viết postcondition thay vì chỉ tin exit code

Sau thao tác xóa hoặc gán:

1. Đọc lại **đúng scope** và **đúng process**.
2. Xác minh **khóa còn tồn tại hay không**.
3. Nếu còn, xác minh giá trị chính xác và độ dài chuỗi.
4. Nếu sẽ launch child, kiểm tra environment mà child thực nhận.
5. Ghi nhận bản PowerShell/.NET/cmd của pipeline kiểm thử.

Một script có thể chạy xong và trả exit code 0 nhưng trạng thái môi trường **không đúng hợp đồng** do khác phiên bản. Test nên báo lỗi nếu postcondition không đạt.

## 21. Câu hỏi tự kiểm tra

1. Khác biệt cơ bản giữa biến environment **missing** và **present-but-empty** là gì?
2. Chuỗi `' '` có phải empty string không?
3. `'0'` có phải biến không tồn tại không?
4. Vì sao `[string]::IsNullOrEmpty()` không đủ để xác nhận biến hiện diện?
5. Trong CMD, `set "NAME="` có nghĩa gì?
6. Cách viết CMD nào giúp tránh dấu cách vô ý cuối giá trị?
7. Vì sao `echo %NAME%` không đáng tin để phân biệt missing/empty?
8. `setlocal` và `endlocal` giúp gì trong file `.cmd`?
9. Vì sao CMD gán biến trong child không sửa environment của PowerShell cha?
10. Trên Windows PowerShell 5.1, `$env:NAME = ''` thường làm gì?
11. Từ PowerShell phiên bản nào `$env:NAME = ''` có thể giữ khóa rỗng?
12. Trên PowerShell 7.5+, `$env:NAME = $null` có tác dụng gì?
13. Lệnh nào xóa item `Env:` rõ nghĩa và dùng được qua nhiều phiên bản PowerShell?
14. `Set-Item Env:\NAME -Value ''` có cùng hành vi ở 5.1 và 7.5+ không?
15. Vì sao không coi `Clear-Item` là một cách bảo đảm giữ empty cross-version?
16. `Test-Path -LiteralPath Env:\NAME` kiểm tra điều gì?
17. Làm sao dùng `GetEnvironmentVariables()` để phân biệt missing/empty?
18. Sự khác nhau giữa `GetEnvironmentVariable(name)` và `GetEnvironmentVariables().Contains(name)` là gì?
19. .NET 9 thay đổi hành vi nào của `Environment.SetEnvironmentVariable(name, string.Empty)`?
20. `ProcessStartInfo.Environment[name] = null` thay đổi ý nghĩa như thế nào từ .NET 9?
21. Trong `ProcessStartInfo.Environment`, cách biểu diễn xóa rõ ràng nhất là gì?
22. Ở tầng Win32, `lpValue = NULL` khác `lpValue = L""` thế nào?
23. `EnvironmentVariableTarget.Process` khác `User` và `Machine` ở đâu?
24. Vì sao xóa biến ở Registry User chưa làm terminal đang mở mất biến?
25. Thay đổi Machine environment có nguy cơ gì?
26. `setx` và `set` khác phạm vi ra sao?
27. Có nên dùng `setx` để xóa một biến persistent không?
28. Vì sao `setx PATH ...` có thể gây hỏng PATH?
29. Biến bị xóa trong parent sau khi child khởi chạy có biến mất khỏi child không?
30. Dùng cách nào để bảo đảm child không nhận biến nhạy cảm?
31. Bash `unset NAME` khác `export NAME=''` ra sao?
32. Vì sao không áp quy tắc tên biến Windows lên môi trường Unix?
33. Việc xóa biến chứa token có đủ thu hồi credential không?
34. Vì sao một lệnh gán `''` chạy đúng ở .NET 8 có thể đổi kết quả ở .NET 9?
35. Bước xác minh bắt buộc sau khi đặt/xóa biến là gì?

## 22. Đáp án gợi ý

1. Missing không có khóa; present-but-empty có khóa với string length 0.
2. Không. Nó có một ký tự khoảng trắng.
3. Không. `'0'` là giá trị chuỗi một ký tự.
4. Vì hàm trả True cho cả `$null` và `''`.
5. Xóa biến môi trường khỏi process CMD hiện tại.
6. `set "NAME=value"`.
7. Vì expansion có thể cho cùng kết quả hiển thị khi missing và empty.
8. Khoanh vùng thay đổi và khôi phục environment khi rời scope trong batch.
9. Child có bản environment riêng, không cập nhật parent tự động.
10. Thường xóa biến khỏi environment session.
11. Từ PowerShell 7.5.
12. Xóa biến khỏi environment của session.
13. `Remove-Item -LiteralPath 'Env:\NAME'` (có kiểm tra tồn tại, xử lý lỗi).
14. Không. Từ 7.5 Env provider có thể giữ empty string.
15. Vì ngữ nghĩa Clear phụ thuộc provider/phiên bản, không đồng nghĩa “preserve empty” toàn cục.
16. Kiểm tra biến environment có tồn tại trong provider của process hiện tại.
17. Dùng `Contains(name)` cho presence, sau đó đọc giá trị/`Length`.
18. Method một tên trả giá trị, còn dictionary có thể kiểm tra khóa tồn tại riêng.
19. Trước .NET 9 thường xóa; từ .NET 9 đặt/giữ chuỗi rỗng.
20. Trước .NET 9 có thể đặt empty trong environment child; từ 9 dùng null để xóa.
21. `psi.Environment.Remove(name)`.
22. Native NULL xóa; con trỏ tới chuỗi rỗng biểu diễn giá trị rỗng.
23. Process chỉ thuộc process; User/Machine là cấu hình persistent trong Windows.
24. Process đang chạy giữ environment riêng đã được tạo từ trước.
25. Có thể ảnh hưởng nhiều phiên mới/dịch vụ và cần quyền thích hợp.
26. Set thay environment CMD hiện tại; setx ghi cấu hình persistent cho tương lai.
27. Không. Dùng công cụ/API quản lý User/Machine phù hợp.
28. Có nguy cơ expansion tham chiếu và cắt ngắn dữ liệu theo giới hạn công cụ.
29. Không tự động; child đã nhận bản environment khi được tạo.
30. Cấu hình environment riêng **trước khi launch**, ví dụ Remove từ `ProcessStartInfo.Environment`.
31. Unset xóa khóa; export biến bằng empty string giữ khóa xuất sang child.
32. Windows không phân biệt hoa/thường theo tên biến, Unix có thể phân biệt.
33. Không; phải quản lý thu hồi/rotate và các bản sao đã lộ.
34. Vì đây là behavioral breaking change, cần regression test theo runtime.
35. Đọc lại đúng process/scope, kiểm tra sự hiện diện của khóa và giá trị mong muốn, rồi test inheritance nếu liên quan.

## 23. Checklist lựa chọn thao tác an toàn

| Câu hỏi trước khi sửa biến | Quy tắc thực hành |
|---|---|
| **Tôi muốn xóa khóa hay tạo khóa rỗng?** | Viết rõ `unset/delete` hoặc `set-empty` trong yêu cầu, không dùng lẫn. |
| **Đang dùng cmd.exe hay PowerShell?** | CMD `set "NAME="` xóa; PowerShell có quy tắc phiên bản khác. |
| **PowerShell là 5.1 hay 7.5+?** | Kiểm tra `$PSVersionTable.PSVersion` trước khi dựa vào `''`. |
| **Lệnh dùng Env provider hay .NET method?** | Không suy nghĩa `$null` giống nhau qua mọi API. |
| **.NET runtime có từ 9 không?** | Kiểm tra trước khi phụ thuộc `SetEnvironmentVariable(name,"")`. |
| **Mục tiêu là Process, User hay Machine?** | Chọn scope đúng và tránh ghi persistent nếu không cần. |
| **Cần xóa hiện tại?** | Trong CMD dùng `set "NAME="`; PowerShell dùng `Remove-Item`. |
| **Cần present-but-empty?** | PowerShell 7.5+ có `$env:NAME=''`; API/runtime khác phải kiểm chứng. |
| **Cần xóa khỏi environment child?** | Xóa khỏi environment chuẩn bị cho child **trước khi start**. |
| **Có đang thử trên PATH/TEMP/PATHEXT?** | Không; dùng biến giả, không gây hỏng toolchain. |
| **Giá trị có thể là '0' hoặc ' '?** | So sánh đúng chuỗi và dùng schema, không ép Boolean ngầm. |
| **Sử dụng `setx`?** | Nhớ setx tạo/sửa persistent, không dùng để xóa; tránh setx PATH. |
| **Có vừa thay Registry không?** | Process đang chạy có thể vẫn giữ bản cũ; xác minh trong process cần dùng. |
| **Có cần user/machine permissions?** | Chỉ chỉnh khi được ủy quyền, có backup và kiểm tra tác động. |
| **Có tiết lộ secret khi debug?** | Log trạng thái presence/empty thay vì nội dung giá trị. |
| **Có xử lý lỗi?** | Bắt lỗi và xác minh postcondition; mã thoát 0 chưa đủ. |
| **Có test trên nhiều phiên bản?** | Dùng ma trận CMD / Windows PS 5.1 / PS 7.5+ / .NET tương ứng. |

### 23.1. Quyết định nhanh theo mục đích

~~~text
            Cần thay đổi environment variable?
                             |
                             v
                  Chọn phạm vi cần sửa
                  /                   \
             Process               User/Machine
                |                      |
                v                      v
       Muốn khóa tồn tại?        Yêu cầu được duyệt?
          /           \             /        \
        Không          Có          Không      Có
          |             |            |         |
    Xóa tường minh     Giá trị        Dừng   API/công cụ persistent
    Remove-Item /      có rỗng?             phù hợp + backup
    cmd set NAME=      /     \                    |
                    Có      Không                v
                     |         |          Kiểm tra Registry
                 Kiểm tra     Set giá trị     và process mới
                 phiên bản
                     |
                     v
                Chạy thử và xác minh
                presence + value length
~~~

### 23.2. Bốn mệnh đề dễ nhớ

1. **Thiếu biến không đồng nghĩa giá trị rỗng.**
2. **Chuỗi rỗng không đồng nghĩa `$null` trong mọi API.**
3. **Environment của process không đồng nghĩa cấu hình User/Machine.**
4. **Một tool thay đổi hành vi theo phiên bản thì test phải ghi nhận phiên bản.**

## 24. Tài liệu tham khảo chính thức

Các nguồn sau giúp kiểm tra hành vi theo **đúng phiên bản**:

- [Microsoft Learn — about_Environment_Variables (PowerShell 7.5)](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_environment_variables?view=powershell-7.5). Giới thiệu `$env:NAME = ''`, `$null`, Environment provider và phạm vi Windows.
- [Microsoft Learn — .NET 9 breaking change: Support for empty environment variables](https://learn.microsoft.com/en-us/dotnet/core/compatibility/core-libraries/9.0/empty-env-variable). Mốc thay đổi `Environment.SetEnvironmentVariable` và `ProcessStartInfo.Environment`.
- [Microsoft Learn — Environment.SetEnvironmentVariable API](https://learn.microsoft.com/en-us/dotnet/api/system.environment.setenvironmentvariable). Tài liệu về overload, Process/User/Machine và runtime.
- [Microsoft Learn — Windows cmd.exe set](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/set_1). Quy định việc xóa khi gọi `set NAME=`.
- [Microsoft Learn — Windows cmd.exe setx](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/setx). Phạm vi persistent và rủi ro khi sửa PATH.
- [Microsoft Learn — Win32 SetEnvironmentVariableW](https://learn.microsoft.com/en-us/windows/win32/api/processenv/nf-processenv-setenvironmentvariablew). Phân biệt `lpValue=NULL` và chuỗi Unicode rỗng trong process.

**Lưu ý về nhiều tầng API:** Khi tài liệu PowerShell và API .NET mô tả `$null` khác nhau trong một ví dụ, đừng đoán từ tên giống nhau rằng mọi overload có cùng hành vi. Hãy ghi rõ phiên bản PowerShell/.NET, kiểm tra **postcondition** trong process thực và dùng thao tác xóa rõ ý nghĩa khi cần xóa.

## 25. Tổng kết

Trong Windows, **biến không tồn tại** và **biến tồn tại với giá trị rỗng** khác nhau về dữ liệu, nhưng không phải công cụ nào cũng giữ được sự khác biệt ấy. `cmd.exe set "NAME="` **xóa biến**. Với PowerShell, mốc **7.5** cho phép `$env:NAME = ''` giữ khóa rỗng; các phiên bản trước thường xem đó là xóa. Với .NET, mốc **9** thay đổi cách xử lý `string.Empty` trong `Environment.SetEnvironmentVariable` và `null` trong environment dictionary chuẩn bị cho process con.

Để vận hành an toàn, phải tách **Process** khỏi **User/Machine**. `setx` và các API lưu persistent không cập nhật tất cả terminal đang chạy; xóa biến trong child không sửa parent, và xóa biến trong parent sau lúc child đã start không thu hồi bản môi trường mà child nhận trước đó.

**Ghi nhớ cuối bài:** Khi yêu cầu là **xóa**, dùng thao tác xóa rõ ràng và xác minh khóa không tồn tại. Khi yêu cầu là **gán rỗng**, phải kiểm tra **công cụ, runtime và phiên bản** có hỗ trợ giữ khóa rỗng, rồi xác minh **presence + length** trong **đúng process và scope**. Không thử những quy tắc này bằng cách xóa PATH hoặc biến hệ thống thật.
