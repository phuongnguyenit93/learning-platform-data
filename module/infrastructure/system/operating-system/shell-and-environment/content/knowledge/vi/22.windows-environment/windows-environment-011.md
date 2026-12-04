# Chẩn đoán các cửa sổ terminal nhận giá trị khác nhau

Bạn mở hai tab **Windows Terminal** trên cùng máy Windows. Tab A chạy `python --version` bình thường; tab B báo không tìm thấy `python`. Một tab PowerShell hiện `$env:APP_ENV = 'dev'`, tab kia hiện `prod`. Bạn vừa sửa **Environment Variables** trong Windows Settings, nhưng cửa sổ CMD đang mở vẫn dùng PATH cũ. Đây là những triệu chứng phổ biến của **môi trường tiến trình, nguồn tạo process và cấu hình khởi động khác nhau**; không nhất thiết Windows đang bị lỗi.

Bài thuộc chương **Môi trường Windows** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là chẩn đoán có hệ thống sự khác biệt giữa các cửa sổ CMD, PowerShell, Windows Terminal, terminal tích hợp trong IDE và shell chạy script; vận dụng kiến thức về biến môi trường, `PATH`, command lookup, startup profile, phạm vi process, quoting, exit status và automation để sửa đúng nguyên nhân, **không làm hỏng cấu hình máy**.

> **Quy tắc cốt lõi:** Mỗi process Windows có một **khối biến môi trường của riêng nó**. Process con thường nhận bản sao môi trường do process cha cung cấp lúc được tạo, không phải một bảng biến sống mà mọi terminal đều tự cập nhật đồng bộ khi một cửa sổ hoặc Registry thay đổi.

## 1. Bắt đầu từ bốn hiện tượng dễ nhầm

| Hiện tượng quan sát | Giải thích có thể xảy ra | Cần kiểm tra |
| --- | --- | --- |
| Cửa sổ A thấy `APP_ENV=dev`, B thấy `prod` | Hai process có environment riêng, startup hook khác hoặc parent khác | Giá trị **Process** trong từng cửa sổ, process tree |
| Đã sửa User PATH nhưng terminal cũ chưa thấy | Process đang mở chưa nhận môi trường mới | Đóng/mở **đúng process cha**, kiểm tra giá trị Process |
| PowerShell chạy lệnh được, CMD không chạy được | Alias/function/cmdlet, profile hoặc PATH khác | `Get-Command -All`, `where.exe`, `PATH` và `PATHEXT` |
| Terminal chạy được nhưng CI/Task Scheduler không | User, session, working directory, environment và profile khác | Tài khoản thực thi, lệnh launcher, runtime, stdout/stderr |

Một số nguyên nhân cũng có thể đồng thời xuất hiện: ví dụ Windows Terminal được mở từ Explorer cũ và profile PowerShell lại tự thêm thư mục vào PATH. **Đừng sửa Registry trước khi xác định chính xác lớp tạo ra khác biệt.**

### 1.1. Các kết luận sai cần tránh

- “Cùng máy thì mọi cửa sổ phải có biến giống nhau.” — Sai: environment thuộc từng process.
- “Cùng Windows Terminal thì mọi tab cùng một shell.” — Sai: mỗi profile/tab có thể chạy chương trình riêng.
- “Sửa Environment Variables là mọi process đang chạy cập nhật ngay.” — Không được bảo đảm.
- “`echo %PATH%` trong CMD và `$env:PATH` trong PowerShell luôn giống nhau.” — Không nếu process, parent hoặc cấu hình khởi động khác.
- “Có tên lệnh trong PATH nghĩa là command được chọn giống nhau.” — Không; alias, function, cmdlet, current directory, `PATHEXT` và phiên bản cũng quan trọng.
- “Đóng một tab rồi mở tab mới chắc chắn nhận giá trị mới.” — Không nếu ứng dụng **cha tạo tab** vẫn đang dùng environment cũ.

## 2. Mô hình: Process cha tạo process con với môi trường của nó

Mô hình đơn giản:

```text
Windows sign-in / session
          |
          +---- Explorer.exe (environment tại thời điểm tạo)
          |        |
          |        +---- WindowsTerminal.exe
          |                 |
          |                 +---- tab PowerShell A
          |                 |
          |                 +---- tab CMD B
          |
          +---- IDE.exe (có thể mở từ parent khác)
                   |
                   +---- integrated terminal: pwsh
```

Đây là sơ đồ **minh họa**, không khẳng định mọi phiên Windows thực tế có process tree y hệt. Windows Terminal có thể dùng cơ chế single-instance/activation, tạo tab qua process/application còn sống, hoặc process được khởi chạy từ parent khác. Task Scheduler, Windows Service, SSH server, `runas`, WSL và CI runner cũng có cách cung cấp environment riêng.

### 2.1. Environment là một snapshot theo vòng đời process

Một chuỗi thường xảy ra:

1. Bạn đăng nhập; các process trong phiên nhận environment theo cơ chế Windows và cấu hình phiên.
2. Explorer/terminal/IDE được khởi động, mỗi process có **environment block**.
3. Terminal mở một shell con; shell nhận environment từ parent hoặc block được launcher chỉ định.
4. Shell profile hoặc câu lệnh như `$env:APP_ENV = 'test'` thay **môi trường của shell đó**.
5. Shell tạo process con; process con thường nhận các giá trị từ shell tại lúc tạo.
6. Bạn chỉnh User/Machine environment trong Settings; các process đã chạy **không tự đồng nhất ngay** với giá trị persistent mới.

Hai cửa sổ có thể mở sau nhau vài giây nhưng khác giá trị nếu được tạo từ **hai parent khác nhau** hoặc từ một parent chưa được khởi động lại.

### 2.2. Process con không gửi biến thay đổi ngược lên cha

Ví dụ trong PowerShell:

```powershell
$env:DEMO_COLOR = 'blue'
cmd /D /C "set DEMO_COLOR=red & set DEMO_COLOR"
Write-Output "parent=$env:DEMO_COLOR"
```

CMD con có thể in `DEMO_COLOR=red` khi truy vấn bằng `set DEMO_COLOR`, trong khi PowerShell cha vẫn in `parent=blue`. Cách kiểm tra bằng `set` cũng tránh bẫy **mở rộng `%VAR%` sớm** trong cùng dòng CMD. Để kiểm tra giá trị vừa được kế thừa mà không sửa nó, dùng lời gọi đơn giản:

```powershell
$env:DEMO_COLOR = 'blue'
cmd /D /C "echo child=%DEMO_COLOR%"
Write-Output "parent=$env:DEMO_COLOR"
```

Nếu không có startup hook sửa giá trị, CMD con thường nhận `blue` và PowerShell cha cũng giữ `blue` sau khi CMD kết thúc. Một lệnh `set` chạy bên trong CMD con **không thể trực tiếp đổi environment của PowerShell cha**.

**Bài học:** Mọi ví dụ thao tác biến demo nên dùng **tên riêng không nhạy cảm**, không thay `PATH` hoặc biến production chỉ để thử phạm vi.

## 3. Ba phạm vi cần phân biệt: Process, User, Machine

Trong Windows, nhiều công cụ quản lý biến môi trường theo các mức:

| Phạm vi | Ý nghĩa thực dụng | Ví dụ kiểm tra |
| --- | --- | --- |
| **Process** | Biến đang có hiệu lực của process hiện tại | `$env:NAME`; `[Environment]::GetEnvironmentVariable('NAME','Process')` |
| **User** | Cấu hình persistent áp dụng cho user tương ứng ở các phiên/process được tạo theo cơ chế hệ thống | `[Environment]::GetEnvironmentVariable('NAME','User')` |
| **Machine** | Cấu hình persistent cấp máy, thường cần quyền quản trị để sửa | `[Environment]::GetEnvironmentVariable('NAME','Machine')` |

**Không** hiểu User và Machine là hai hash map mà CMD/PowerShell đang tra cứu trực tiếp mỗi lần bạn gõ lệnh. Các giá trị persistent là **nguồn tạo dựng environment** cho những process/session về sau; giá trị Process thực tế có thể đã được chỉnh bởi parent, profile, service manager hoặc launcher.

### 3.1. Đọc ba nguồn trong PowerShell mà không thay cấu hình

```powershell
$name = 'DEMO_COLOR'

[pscustomobject]@{
    Name    = $name
    Process = [Environment]::GetEnvironmentVariable($name, 'Process')
    User    = [Environment]::GetEnvironmentVariable($name, 'User')
    Machine = [Environment]::GetEnvironmentVariable($name, 'Machine')
} | Format-List
```

Nếu một scope trả `$null`, không nhất thiết mọi scope khác cũng rỗng. **Giá trị Process mới là thứ một process đang dùng**, còn User/Machine giúp truy nguồn cấu hình persistent.

Khi xét biến như `PATH`, giá trị process có thể là kết quả ghép nhiều nguồn hoặc biến đổi do launcher; đừng kỳ vọng nó bằng đúng chuỗi User hoặc Machine.

### 3.2. PowerShell `Env:` phản ánh môi trường process đang chạy

```powershell
$env:DEMO_COLOR
Get-Item Env:DEMO_COLOR -ErrorAction SilentlyContinue
Get-ChildItem Env: | Where-Object Name -Like 'DEMO_*'
```

`Env:` là **environment provider**. Đọc nó trong PowerShell A không cho bạn giá trị trực tiếp của PowerShell B. Đây là điều phải ghi lại trước khi so sánh hai cửa sổ.

### 3.3. Không sửa persistent scope trong bước chẩn đoán đầu tiên

Các API như:

```powershell
# CÓ TÁC ĐỘNG LÂU DÀI nếu được thực thi với scope User/Machine:
# [Environment]::SetEnvironmentVariable('DEMO_COLOR', 'blue', 'User')
# [Environment]::SetEnvironmentVariable('DEMO_COLOR', 'blue', 'Machine')
```

có thể thay cấu hình cho những tiến trình/phiên về sau. Đừng chạy chúng để “kiểm tra xem có tác dụng không” trước khi biết ownership, quyền và ứng dụng nào phụ thuộc biến đó.

## 4. CMD, PowerShell và Windows Terminal là ba lớp khác nhau

| Thành phần | Chức năng | Biến được đọc bằng gì? |
| --- | --- | --- |
| **CMD.exe** | Shell/bộ phân tích lệnh kiểu batch của Windows | `%NAME%`, `set NAME` |
| **Windows PowerShell 5.1** | Shell/runtime dựa trên Windows PowerShell/.NET Framework | `$env:NAME`, `Get-ChildItem Env:` |
| **PowerShell 7+ (pwsh)** | Shell/runtime PowerShell mới, chạy đa nền tảng | `$env:NAME`, environment provider |
| **Windows Terminal** | Ứng dụng terminal, quản lý tab/pane/profile và hiển thị | Không phải shell parser của lệnh người dùng |
| **Conhost/console** | Hạ tầng hiển thị console của Windows | Không đồng nghĩa environment script |

Windows Terminal có thể chạy `cmd.exe`, `powershell.exe`, `pwsh.exe`, WSL hoặc chương trình khác theo profile. Hai tab có cùng giao diện **không có nghĩa** chúng đang chạy cùng interpreter, cùng user, cùng environment hay cùng startup file.

### 4.1. Bước đầu: nhận diện đúng chương trình shell

Trong PowerShell:

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
(Get-Process -Id $PID).ProcessName
Get-Location
```

Trong CMD:

```bat
echo COMSPEC=%COMSPEC%
ver
cd
```

`COMSPEC` thường trỏ tới chương trình CMD được hệ thống dùng cho một số trường hợp, nhưng **không đủ chứng minh cửa sổ hiện tại do chương trình nào quản lý**. `ver` cho biết phiên bản Windows liên quan, không phải version PowerShell.

## 5. Lệnh so sánh tối thiểu ở hai cửa sổ

Trong **hai cửa sổ PowerShell**, chạy **cùng một bộ lệnh đọc-only**, không in secret:

```powershell
"PID=$PID"
"Shell=$($PSVersionTable.PSVersion)"
"Location=$((Get-Location).Path)"
"APP_ENV=$env:APP_ENV"
"DEMO_COLOR=$env:DEMO_COLOR"

[pscustomobject]@{
    ScopeProcess = [Environment]::GetEnvironmentVariable('DEMO_COLOR', 'Process')
    ScopeUser    = [Environment]::GetEnvironmentVariable('DEMO_COLOR', 'User')
    ScopeMachine = [Environment]::GetEnvironmentVariable('DEMO_COLOR', 'Machine')
} | Format-List
```

Để chẩn đoán `PATH`, **không nhất thiết in toàn bộ lên nơi công khai** vì PATH có thể chứa tên user, thư mục dự án nhạy cảm, hoặc đường dẫn nội bộ. Khi được phép kiểm tra cục bộ:

```powershell
$env:PATH -split [regex]::Escape([IO.Path]::PathSeparator) |
    ForEach-Object { "PATH entry: $_" }
```

Trong Windows, PATH thường dùng dấu `;` làm phân cách. `[IO.Path]::PathSeparator` giúp tránh hardcode dấu phân cách khi bài học cũng được đọc trong PowerShell đa nền tảng. Với `-split` là regex, biểu thức `[regex]::Escape(...)` giúp diễn đạt rõ việc tách theo dấu phân cách literal.

### 5.1. Ghi PID để không nhầm “cửa sổ” với “process”

`$PID` là ID của **PowerShell process hiện tại**, không phải ID của tab Windows Terminal. Một tab có thể chạy shell mới, restart, hoặc kết nối tới process riêng. So sánh PID giúp biết bạn có đang xem **hai process khác nhau** hay không, nhưng PID không tự chứng minh chúng có chung parent hoặc đã được tạo bằng cùng environment.

### 5.2. Đọc CMD tương đương

```bat
echo APP_ENV=%APP_ENV%
echo DEMO_COLOR=%DEMO_COLOR%
echo PATH=%PATH%
echo PATHEXT=%PATHEXT%
cd
```

Trong CMD, `%NAME%` là cú pháp expansion. Nếu biến chưa đặt, `%NAME%` có thể mở rộng thành chuỗi rỗng; một dòng `echo NAME=%NAME%` không phân biệt được “unset” và “đặt chuỗi rỗng” trong mọi trường hợp.

Nếu cần biết biến có tồn tại, có thể dùng:

```bat
if defined DEMO_COLOR (
    echo DEMO_COLOR is defined
) else (
    echo DEMO_COLOR is not defined
)
```

**Không dùng hai đoạn PowerShell và CMD như hai parser đồng nhất.** Một phần khác biệt bạn thấy có thể đến từ **quy tắc expansion**, không phải môi trường thực khác nhau.

## 6. Vì sao vừa sửa Environment Variables mà terminal cũ chưa nhận?

Trên Windows, người dùng có thể thay persistent environment thông qua giao diện **Environment Variables** trong System Properties/Settings hoặc công cụ tương ứng. Điều dễ nhầm là việc lưu thành công **nguồn cấu hình** không làm các process đã chạy tự động thay toàn bộ environment block của chúng.

Một dòng thời gian thực tế:

```text
09:00  Explorer A được tạo với APP_ENV=dev
09:05  Windows Terminal B được mở từ A, kế thừa APP_ENV=dev
09:06  PowerShell C được mở trong B, nhận APP_ENV=dev
09:10  Người dùng sửa User APP_ENV=prod trong Environment Variables
09:11  User scope mới có thể trả prod; PowerShell C vẫn có dev
09:12  Nếu tab D được tạo từ parent còn giữ dev, D cũng có thể nhận dev
09:15  Một process mới từ parent đã cập nhật phù hợp có thể nhận prod
```

Các mốc và tên process chỉ minh họa. Cơ chế thông báo thay đổi của Windows không biến môi trường thành một “biến toàn cục sống”.

### 6.1. Khi nào mở terminal mới vẫn nhận biến cũ?

- **Windows Terminal vẫn còn chạy:** Đóng tab chưa chắc thoát hẳn ứng dụng đã dùng làm parent hoặc process broker.
- **IDE vẫn chạy:** Terminal tích hợp mới thường thừa hưởng environment từ IDE đã được khởi động trước khi giá trị User/Machine đổi.
- **Explorer/session chưa cập nhật:** Process tạo ứng dụng mới có thể vẫn dùng snapshot cũ.
- **Lệnh chạy qua launcher riêng:** Task Scheduler, Windows Service hoặc ứng dụng quản lý tiến trình cung cấp block riêng.
- **Profile shell ghi đè:** Dù process nhận giá trị mới, PowerShell profile hoặc CMD AutoRun lại đặt một giá trị cũ.
- **User khác:** Cửa sổ elevated, `runas`, Remote Desktop hoặc service account có thể có nguồn User khác.

Đừng đồng nhất “cửa sổ được mở sau” với “process được tạo từ môi trường persistent mới nhất”.

### 6.2. Thông báo thay đổi không phải cập nhật cưỡng bức

Windows có cơ chế truyền thông báo cấu hình môi trường như `WM_SETTINGCHANGE` với chủ đề environment cho những ứng dụng quan tâm. Một số chương trình có thể nhận và cập nhật một phần môi trường của chúng, nhưng **không có bảo đảm mọi process, shell, child hoặc terminal tab sẽ lập tức nhận giá trị mới**.

Do đó, chỉ gửi hoặc nhìn thấy thông báo không đủ để kết luận lỗi đã được khắc phục. Phải **đo lại giá trị Process trong đúng shell đích**.

### 6.3. Quy trình refresh ít rủi ro

1. **Lưu công việc** đang mở, không vội kill terminal/IDE hoặc Explorer.
2. Kiểm tra persistent User/Machine bằng API read-only; xác nhận thay đổi thật đã lưu.
3. Kiểm tra Process trong cửa sổ cũ và mới; ghi rõ thời điểm tạo/nguồn launcher.
4. Thoát **toàn bộ instance ứng dụng terminal/IDE** cần làm mới, không chỉ một tab nếu ứng dụng còn process nền.
5. Khởi chạy lại từ một nguồn parent đã có môi trường đúng; khi cần và được phép, tạo phiên đăng nhập mới.
6. Nếu vẫn sai, kiểm tra profile/AutoRun và account. Đừng sửa User/Machine PATH lặp đi lặp lại mà chưa biết điều gì đang overwrite.

Đối với production, trình quản lý service có cơ chế **restart service/job** riêng; không cố thay environment một process đang chạy bằng cách sửa giao diện Windows rồi hy vọng nó tự nhận.

## 7. Phân biệt environment ở process cha và process con

Một sự khác biệt có tính quyết định: **process được tạo từ đâu**.

Ví dụ bạn đặt một biến chỉ trong PowerShell A:

```powershell
$env:DEMO_BRANCH = 'A'
```

Rồi từ chính PowerShell A gọi:

```powershell
cmd /D /C "echo DEMO_BRANCH=%DEMO_BRANCH%"
```

CMD con thường nhìn thấy `A`. Nhưng nếu bạn mở **một tab mới từ Windows Terminal B vốn đã chạy trước đó**, tab ấy không bắt buộc kế thừa biến vừa đặt trong PowerShell A.

### 7.1. Khi nào process con kế thừa?

Trên Windows, khi tạo process, API có thể để child nhận bản sao môi trường từ parent, **hoặc cung cấp một environment block tùy chỉnh**. Framework như Task Scheduler, service manager, launcher, IDE, container runtime và công cụ CI có thể dùng cơ chế này.

Vì thế, sơ đồ “child luôn copy chính xác parent” là **mặc định thường gặp**, không phải định luật cho mọi API tạo process.

### 7.2. Truy vết parent PID trên Windows

Trong PowerShell trên Windows, khi `Get-CimInstance` và lớp `Win32_Process` khả dụng:

```powershell
$me = Get-CimInstance Win32_Process -Filter "ProcessId = $PID"

[pscustomobject]@{
    ProcessId       = $me.ProcessId
    ParentProcessId = $me.ParentProcessId
    Name            = $me.Name
} | Format-List
```

Một parent PID giúp định hướng điều tra, nhưng:

- PID có thể đã được tái sử dụng hoặc parent đã thoát.
- Process tree có thể khác hình dung vì terminal broker, launcher hoặc service.
- Truy cập WMI/CIM có thể bị hạn chế bởi quyền hoặc chính sách.
- **Đừng công bố command line đầy đủ của mọi process** chỉ để điều tra vì có thể chứa token/argument nhạy cảm.

### 7.3. Không sửa biến ở cửa sổ khác bằng một lệnh `set`

```powershell
$env:DEMO_BRANCH = 'A'
```

chỉ thay process PowerShell hiện tại và thường những child tạo **sau đó** kế thừa giá trị mới. Nó không thay PowerShell B đang chạy, không chỉnh User/Machine registry, không cập nhật Windows Terminal broker hoặc IDE cha.

Muốn các cửa sổ tương lai dùng một giá trị chung, phải chọn **nguồn cấu hình và thời điểm tạo process** thích hợp thay vì gán vào một shell rồi kỳ vọng mọi tab biết.

## 8. Biến Process có thể khác nguồn User và Machine hợp lệ

Một giá trị Process khác User/Machine không tự là lỗi. Ví dụ:

- Công cụ phát triển thiết lập `APP_ENV=test` chỉ cho một build.
- Một venv hoặc SDK launcher thêm thư mục vào PATH cho process con.
- Một terminal profile chạy script khởi tạo đặt biến mới.
- User và Machine đều định nghĩa biến cùng tên; hệ thống/launcher giải quyết theo cơ chế xây dựng môi trường.
- Một chương trình dùng `CreateProcess` hoặc API tương đương với block environment tự cung cấp.

### 8.1. Không tự ghép User + Machine cho mọi biến

Đối với PATH, Windows có cơ chế tổng hợp các nguồn cấu hình trong những tình huống phổ biến. Nhưng với một biến khác như `APP_ENV`, bạn **không nên lấy chuỗi User nối Machine** và gọi đó là Process.

Ngay cả PATH, thứ tự và cách mở rộng còn phụ thuộc cách process được tạo và sửa sau đó. **Giá trị Process tại điểm thực thi** mới quyết định việc tìm executable trong process hiện tại.

### 8.2. Một diagnostic nhận biết “đã bị overwrite ở startup”

Trong PowerShell A:

```powershell
$name = 'APP_ENV'
$processValue = [Environment]::GetEnvironmentVariable($name, 'Process')
$userValue = [Environment]::GetEnvironmentVariable($name, 'User')
$machineValue = [Environment]::GetEnvironmentVariable($name, 'Machine')

"Process: $processValue"
"User:    $userValue"
"Machine: $machineValue"
```

Nếu User là `prod` nhưng Process là `dev`, các giả thuyết cần điều tra gồm **parent cũ, startup script, launcher override hoặc session khác**. Chưa đủ để kết luận Registry hỏng.

## 9. PATH khác nhau: khác giá trị hay khác quy tắc tìm lệnh?

Trong Windows, `PATH` là chuỗi danh sách các thư mục được tìm khi giải quyết executable trong những cơ chế liên quan. Nhưng “gõ tên lệnh” còn đi qua **lớp phân giải của shell**.

| Lệnh | Điều cần nhớ |
| --- | --- |
| `where.exe git` | Công cụ Windows tìm file theo quy tắc của `where.exe`, PATH và phần mở rộng được hỗ trợ |
| `Get-Command git -All` | PowerShell hiển thị các command được tìm theo cơ chế PowerShell, kể cả alias/function/cmdlet/application |
| `Get-Alias git` | Kiểm tra alias có tên tương ứng, nếu có |
| `Get-Item Env:PATH` | Xem chuỗi PATH của **PowerShell hiện tại** |
| `echo %PATH%` | Xem chuỗi PATH theo CMD hiện tại |
| `echo %PATHEXT%` | Xem phần mở rộng executable được CMD tra cứu theo quy tắc PATHEXT |

### 9.1. Lưu ý `where` trong PowerShell

Trong PowerShell, `where` thường là alias của `Where-Object`, **không phải** công cụ tìm executable của Windows. Hãy gọi rõ:

```powershell
where.exe python
Get-Command python -All -ErrorAction SilentlyContinue
```

`where.exe` không phản ánh đầy đủ **alias/function/cmdlet** của PowerShell. Hai kết quả khác nhau không nhất thiết PATH khác nhau; có thể **quy tắc command lookup** khác nhau.

### 9.2. `PATHEXT` và cách chọn executable của CMD

Trong CMD, một tên trần như `tool` có thể được thử với các extension trong `PATHEXT`, thường gồm `.COM`, `.EXE`, `.BAT`, `.CMD`. Thứ tự extension và directory có thể ảnh hưởng file được chọn.

```bat
echo PATHEXT=%PATHEXT%
where.exe git
where.exe python
```

PowerShell cũng có quy tắc tìm application trên Windows, nhưng **không suy rằng CMD và PowerShell sẽ luôn chọn cùng loại command chỉ vì `PATHEXT` giống nhau**. PowerShell có thêm precedence của cmdlet/function/alias.

### 9.3. Current directory và tên trần

CMD và PowerShell cũng có thể khác về cách xử lý executable trong current directory. Trong PowerShell, đối với một file executable ở directory hiện tại, thường cần gọi **đường dẫn tường minh**:

```powershell
.\tool.exe
```

Nếu `tool.exe` thực sự tồn tại trong current directory và không có tên khác trùng, cú pháp trên nhắm rõ file đó. Chỉ gọi `tool` có thể ưu tiên command theo cơ chế PowerShell và PATH; đừng coi hai cách gọi tương đương.

**An toàn:** Tránh thêm thư mục current directory hoặc thư mục writable bởi người lạ vào đầu PATH chỉ để tiện gõ tên. Đó có thể là đường dẫn thực thi mã không mong muốn.

## 10. App Execution Aliases và các nguồn lệnh ngoài PATH quen thuộc

Trên Windows, một số tên executable như `python.exe` có thể được giải quyết qua **App Execution Aliases** hoặc các shim/launcher đặc thù. Khi đó, kết quả `where.exe python` có thể trỏ đến một file stub/alias trong thư mục như `WindowsApps` (phụ thuộc cấu hình của máy), không nhất thiết trỏ tới bản Python do nhóm bạn muốn dùng.

Những nguồn gây lệch phiên bản còn có:

- Microsoft Store/App Execution Aliases;
- Python launcher hoặc các version cài cạnh nhau;
- Conda/venv/Poetry/Pipenv activation;
- Node version manager, Java SDK managers;
- Scoop, Chocolatey, winget-installed applications;
- VS Code terminal profile hoặc task runner;
- WSL/Docker cung cấp một filesystem và PATH khác.

### 10.1. Quy trình xác định `python` thực sự là gì

Trong PowerShell:

```powershell
Get-Command python -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source, Definition

where.exe python
```

Sau đó, nếu command tồn tại và nguồn đáng tin:

```powershell
python --version
```

Cẩn trọng: chạy executable từ PATH là **thực thi chương trình thực**. Nếu PATH có directory không tin cậy, hãy xác minh đường dẫn/nguồn trước khi chạy nó. `python --version` thường ít tác động nhưng vẫn là code được thực thi từ file đã chọn.

### 10.2. Đừng sửa Machine PATH chỉ vì một alias bị ưu tiên

Nếu `WindowsApps` hoặc một shim xuất hiện trước bản Python mong muốn, hãy xác định **cơ chế cụ thể** và chính sách cài đặt/toolchain. Sửa Machine PATH toàn cục có thể ảnh hưởng rất nhiều ứng dụng khác; đôi khi giải pháp tốt hơn là gọi đường dẫn interpreter tuyệt đối hoặc cấu hình venv/launcher cho project.

### 10.3. Quyền file cũng quan trọng

Một tên công cụ xuất hiện trong `where.exe` không chứng minh:

- File còn tồn tại ở thời điểm thực thi sau đó;
- User có quyền chạy/truy cập dependency cần thiết;
- Binary thuộc đúng publisher và version;
- Nó không bị thay bởi một executable cùng tên ở directory đứng trước.

Khi chẩn đoán toolchain, ghi lại **command path, version và nguồn cài** trong phạm vi dữ liệu được phép, không chỉ “tìm thấy tên”.

## 11. `set`, `setx` và API .NET: tên giống, phạm vi khác

Một lỗi thường gặp: người dùng gõ `setx APP_ENV prod` trong CMD và ngay lập tức chạy `echo %APP_ENV%`. Câu lệnh thứ hai vẫn có thể in giá trị cũ. Điều này không phải bằng chứng `setx` thất bại: `setx` chủ yếu **ghi cấu hình persistent cho process tương lai**, không cập nhật environment block của CMD đang chạy.

| Thao tác | Phạm vi chính | Cửa sổ hiện tại có đổi ngay không? |
| --- | --- | --- |
| CMD `set "APP_ENV=dev"` | CMD process hiện tại | Có |
| PowerShell `$env:APP_ENV = 'dev'` | PowerShell process hiện tại | Có |
| PowerShell `[Environment]::SetEnvironmentVariable('APP_ENV','dev','Process')` | Process hiện tại | Có |
| `setx APP_ENV dev` | Cấu hình persistent của user theo quy tắc `setx` | **Không** tự cập nhật CMD hiện tại |
| `setx APP_ENV dev /M` | Cấu hình persistent Machine; đòi quyền phù hợp | **Không** tự cập nhật process đang chạy |
| `[Environment]::SetEnvironmentVariable(..., 'User')` | Cấu hình persistent cho user | Không bảo đảm process hiện tại đổi |
| `[Environment]::SetEnvironmentVariable(..., 'Machine')` | Cấu hình persistent cấp máy | Không bảo đảm process hiện tại đổi |

### 11.1. Demo an toàn: chỉ dùng biến Process

Trong PowerShell demo:

```powershell
$env:DEMO_SOURCE = 'current-process'

"PowerShell sees: $env:DEMO_SOURCE"
[Environment]::GetEnvironmentVariable('DEMO_SOURCE', 'Process')
```

Hai cách đọc thường thấy cùng `current-process`. Mở một tab **không được tạo từ process này** không có lý do tự nhận biến đó.

Trong CMD demo:

```bat
set "DEMO_SOURCE=cmd-current-process"
echo DEMO_SOURCE=%DEMO_SOURCE%
```

Hai lệnh này đổi/đọc environment của CMD đó, không ghi vào User/Machine persistent scope.

### 11.2. `setx` không nên dùng làm cách sửa PATH tức thời

```bat
rem CHỈ MINH HỌA — không chạy để thử bừa:
rem setx APP_ENV production
rem setx PATH "C:\SomeFolder;%PATH%"
```

Những rủi ro khi ghi PATH persistent bằng `setx` hoặc script tự ghép chuỗi:

- Ghi đè giá trị cũ hoặc thứ tự tìm executable.
- Lưu chuỗi có expansion theo ngữ cảnh không mong muốn.
- Có thể làm mất phần tử hoặc cắt/truncate giá trị ở giới hạn liên quan công cụ/phiên bản.
- Nhân đôi đường dẫn, đưa executable không tin cậy lên đầu.
- Không cập nhật cửa sổ hiện tại như người dùng kỳ vọng.

**Không tự sửa PATH ở User/Machine khi chỉ cần chạy một build.** Hãy dùng environment Process trong phiên build, thiết lập của runner, hoặc gọi binary bằng đường dẫn cụ thể.

### 11.3. Nếu phải sửa persistent scope

Đây là thao tác quản trị có hậu quả vượt một tab. Trước khi thay:

1. Xác định **đúng account và scope**.
2. Ghi lại giá trị cũ theo phương án backup được phê duyệt, tránh đưa secret vào log.
3. Xác nhận đường dẫn/giá trị và quyền sở hữu.
4. Chọn GUI/API chuẩn của hệ quản lý, không overwrite toàn PATH bằng mẫu copy trên mạng.
5. Xác minh giá trị persistent đã lưu.
6. Khởi chạy process mới từ parent đã cập nhật, đo lại **Process**.
7. Có kế hoạch rollback nếu công cụ khác bị ảnh hưởng.

### 11.4. Xem User/Machine bằng Registry để chẩn đoán, không chỉnh tay

Trên Windows có Registry, một số cấu hình environment persistent nằm ở:

- `HKEY_CURRENT_USER\Environment`;
- `HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Control\Session Manager\Environment`.

Một lệnh read-only với tên demo:

```bat
reg query "HKCU\Environment" /v DEMO_SOURCE
```

Nếu khóa hoặc giá trị không tồn tại, `reg query` có thể trả nonzero. Không kết luận Process không có biến chỉ vì User key không có giá trị tương ứng. **Không dùng `reg add`/`reg delete` để chữa vấn đề chưa chẩn đoán.**

## 12. CMD: expansion có thể khiến hai dòng tưởng cùng giá trị lại khác

CMD phân tích `%VAR%` theo **thời điểm** riêng; khi có block ngoặc, expansion bằng dấu phần trăm có thể được thực hiện trước khi từng lệnh trong block chạy.

### 12.1. Ví dụ một khối ngoặc

```bat
@echo off
setlocal
set "DEMO_COUNT=old"

(
    set "DEMO_COUNT=new"
    echo Inside block with percent: %DEMO_COUNT%
)

echo After block: %DEMO_COUNT%
endlocal
```

Trong kịch bản trên, `Inside block with percent` có thể in `old`, dù lệnh `set` bên trong khối đã gán `new`. Sau block, dòng `echo After block` được parse ở thời điểm sau và có thể in `new`.

**Đây là vấn đề parsing trong cùng CMD**, không chứng minh Windows đã dùng environment khác giữa hai dòng.

### 12.2. Delayed expansion dùng `!VAR!`

```bat
@echo off
setlocal EnableDelayedExpansion
set "DEMO_COUNT=old"

(
    set "DEMO_COUNT=new"
    echo Inside block delayed: !DEMO_COUNT!
)

endlocal
```

Với delayed expansion bật, `!DEMO_COUNT!` trong ví dụ có thể in `new`. Tuy nhiên ký tự `!` trong dữ liệu thật có thể bị xử lý không mong muốn khi delayed expansion bật. Không bật nó vô điều kiện cho dữ liệu path/secret chưa hiểu rõ.

### 12.3. `SETLOCAL` là scope của batch, không phải User Environment

```bat
@echo off
set "DEMO_MODE=caller"

setlocal
set "DEMO_MODE=inside"
echo Inside=%DEMO_MODE%
endlocal

echo Outside=%DEMO_MODE%
```

Mẫu trên mô tả `SETLOCAL`/`ENDLOCAL` giới hạn environment trong batch theo quy tắc CMD. Nó không hứa rollback file, Registry, network hay chương trình con đã chạy. Nếu bạn gõ trực tiếp vào CMD tương tác, dùng `set` trong một cửa sổ thử nghiệm và tránh nhầm scope batch với User/Machine persistent environment.

### 12.4. Quote trong CMD không phải quote của PowerShell

Trong CMD, dạng:

```bat
set "DEMO_PATH=C:\Program Files\Acme\bin"
```

giúp tránh đưa dấu nháy ngoài ý muốn vào **giá trị** biến khi gán. Trong PowerShell:

```powershell
$env:DEMO_PATH = 'C:\Program Files\Acme\bin'
```

là phép gán theo cú pháp PowerShell. Không copy dấu `%`, `$env:` hay escaping của một shell sang shell khác.

## 13. PowerShell profile có thể làm cửa sổ giống nhau về OS nhưng khác biến

Mỗi phiên PowerShell có thể đọc profile tùy phiên bản và host. Các profile thường dùng cho prompt, alias, completion, import module, thiết lập SDK và environment.

Đọc đường dẫn profile của **chính phiên hiện tại**:

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition

$PROFILE
$PROFILE.CurrentUserCurrentHost
$PROFILE.CurrentUserAllHosts
$PROFILE.AllUsersCurrentHost
$PROFILE.AllUsersAllHosts
```

Đường dẫn/host có thể khác giữa Windows PowerShell 5.1, PowerShell 7+, terminal tích hợp VS Code và console thông thường. Có thể profile chưa tồn tại; cần dùng `Test-Path -LiteralPath` để kiểm tra.

### 13.1. Chạy shell mới không nạp profile để tách nguyên nhân

Nếu có PowerShell 7:

```powershell
pwsh -NoProfile
```

Hoặc Windows PowerShell:

```powershell
powershell.exe -NoProfile
```

Trong process mới, kiểm tra `$env:APP_ENV` và `$env:PATH`, sau đó dùng `exit` để quay về parent. `-NoProfile` **không xóa environment từ parent**, nhưng nó giúp tách tác động của profile PowerShell khỏi những giá trị đã được kế thừa.

Nếu hai phiên mới có/không profile khác nhau, nghi ngờ script profile hoặc module import lúc startup. Nếu chúng giống nhau nhưng khác một cửa sổ cũ, xem parent/session/snapshot.

### 13.2. `$PROFILE` không phải một đường dẫn chung của mọi host

Một người sửa profile của `powershell.exe` nhưng đang chạy `pwsh.exe`, hoặc sửa profile `CurrentUserCurrentHost` của Windows Terminal nhưng terminal tích hợp VS Code dùng host khác. Kết quả: một cửa sổ nhận PATH/plugin mới, cửa sổ khác không nhận.

**Chẩn đoán tốt:** Ghi lại `$PSVersionTable`, `$PROFILE`, host và cấu hình đang nạp trước khi tự sửa đồng thời tất cả profile files.

### 13.3. Thay biến trong profile là side effect của shell sau khi tạo

```powershell
# Mẫu minh họa trong profile, không nhất thiết nên dùng:
$env:DEMO_PROFILE = 'from-profile'
```

Giá trị có thể xuất hiện ở PowerShell có nạp profile, nhưng không có ở `pwsh -NoProfile`. Điều đó có thể hoàn toàn đúng vì profile thực thi sau khi process được tạo.

Với script automation, nên chạy không phụ thuộc profile và nhận environment qua **hợp đồng cấu hình tường minh**, thay vì cố chạy profile cá nhân từ CI để lấy một biến.

## 14. CMD AutoRun và Windows PowerShell không khởi tạo giống nhau

CMD có cơ chế **AutoRun** của Command Processor theo cấu hình Windows. Những lệnh AutoRun có thể thay environment, working directory hoặc in banner mỗi lần CMD khởi tạo.

Để thử bỏ qua AutoRun **cho một CMD con**:

```bat
cmd /D /C "echo Child APP_ENV=%APP_ENV%"
```

Trong CMD, `/D` vô hiệu hóa xử lý AutoRun cho phiên được gọi; `/C` thực thi lệnh rồi kết thúc. Khi gọi từ **PowerShell**, cần cẩn trọng về quoting và nơi expansion xảy ra; ví dụ trên thể hiện câu lệnh CMD, không phải template dùng cho mọi parser.

### 14.1. So sánh có AutoRun và không AutoRun

Nếu giá trị chỉ khác ở CMD thông thường nhưng `cmd /D` thấy nguồn khác, hãy kiểm tra **cấu hình AutoRun đang có** với quyền phù hợp. Không xóa Registry keys ngay vì một ứng dụng khác có thể phụ thuộc vào chúng.

### 14.2. Profile của PowerShell khác AutoRun của CMD

- `pwsh -NoProfile`: bỏ profile PowerShell theo cơ chế của PowerShell.
- `cmd /D`: bỏ AutoRun theo cơ chế của CMD.
- Windows Terminal: là host launcher, **không tự thay thế** cả hai cơ chế trên.
- Script chạy từ Task Scheduler: có thể có cả command parser/launcher riêng và environment được task cấp.

Vì thế, “mở terminal mới trong Windows Terminal” không đủ để kết luận lệnh CMD và PowerShell đã dùng cùng startup config.

## 15. Windows Terminal settings và terminal tích hợp IDE

Các lớp có thể thay đổi môi trường trước khi bạn gõ lệnh:

- Cấu hình profile chọn executable (`cmd.exe`, `powershell.exe`, `pwsh.exe`, WSL).
- Startup command/arguments trong profile hoặc shortcut.
- Working directory mặc định của tab/pane.
- Một số cơ chế setting/launcher cho phép cung cấp environment block hoặc command khởi tạo.
- IDE có thể đặt biến cho terminal tích hợp hoặc task execution.
- Plugin SDK/venv/terminal extension có thể thêm PATH.

### 15.1. Đường khởi chạy quan trọng hơn nhãn tab

Hai tab cùng được đặt tên `PowerShell` có thể dùng:

```text
Tab A: powershell.exe  (Windows PowerShell)
Tab B: pwsh.exe        (PowerShell 7+)
```

Với profile files khác nhau và command discovery khác nhau. Thậm chí hai tab đều chạy `pwsh.exe` vẫn có thể nhận environment khác nếu được tạo từ những launcher hoặc thời điểm khác nhau.

### 15.2. IDE terminal và IDE task không nhất thiết giống nhau

Một terminal tích hợp trong VS Code có thể kế thừa environment của VS Code khi ứng dụng được mở. Một **task** hoặc debug configuration có thể cung cấp môi trường riêng, dùng shell khác, có working directory riêng hoặc chạy qua process không giống tab terminal.

Nếu `python` hoạt động trong tab terminal nhưng task `build` thất bại, hãy kiểm tra **chính command/task runner**, không chỉ profile của tab.

### 15.3. Relaunch đúng ứng dụng, không chỉ đóng tab

Nếu parent IDE/Windows Terminal vẫn chạy với environment cũ, mở tab con có thể lại nhận cùng snapshot. Khi không ảnh hưởng công việc đang mở, **thoát hẳn** ứng dụng parent rồi mở lại từ nguồn đã được cập nhật; xác nhận bằng `$PID`, process parent và giá trị Process.

**Không tự kill Explorer hoặc hàng loạt process** chỉ để “refresh env” khi chưa biết tác động. Trong hệ có quản lý phiên, đăng xuất/đăng nhập theo quy trình được phép thường rõ ràng hơn việc sửa Registry liên tục.

## 16. User, quyền Administrator và phiên đăng nhập khác nhau

Một terminal bình thường và một terminal mở bằng **Run as administrator** có thể khác nhau theo nhiều chiều:

- Access token, integrity level và quyền thực thi.
- Parent/launcher và thời điểm tạo process.
- Thư mục làm việc khởi đầu.
- User account thực sự, đặc biệt khi UAC yêu cầu nhập **credential của tài khoản khác**.
- Profile của PowerShell/CMD và environment được kế thừa.
- Registry User scope nếu process chạy dưới account khác.

**Không khẳng định mọi cửa sổ Administrator luôn có PATH khác.** Nếu dùng cùng account và launcher tương đương, nhiều giá trị có thể trùng; điều quan trọng là **đo đúng tài khoản và process**.

### 16.1. Nhận diện user và quyền

Trong PowerShell trên Windows:

```powershell
whoami
whoami /user
whoami /groups
```

`whoami /groups` có thể hiển thị SID và trạng thái nhóm, phục vụ điều tra quyền. Đừng đăng công khai kết quả chi tiết trên môi trường nhạy cảm nếu có thông tin nội bộ.

Kiểm tra một process có đang dùng Windows identity nào bằng công cụ có thẩm quyền; không chỉ dựa vào dòng `Administrator: PowerShell` trên title bar.

### 16.2. UAC không có nghĩa User environment luôn lấy từ cùng account

Nếu UAC nâng quyền **cùng user**, User environment có thể tương ứng cùng user, trong khi token khác. Nếu bạn dùng **credential khác**, nguồn User persistent và profile có thể thuộc account khác.

Một lỗi hay gặp: cài một tool “cho user A” rồi chạy terminal bằng account admin B và kỳ vọng `where.exe tool` tìm thấy file ở `C:\Users\A\...`. Ngược lại, cài phần mềm dưới admin B có thể khiến user A không có PATH entry.

### 16.3. Đừng dùng Administrator để sửa PATH một cách mù quáng

Việc nâng quyền có thể làm lệnh chạy được vì đường dẫn, UAC hoặc file permission khác, nhưng chưa chắc sửa đúng nguyên nhân. Một câu hỏi quan trọng: script cần chạy với **user nào trong production**? Hãy kiểm tra và quản lý PATH/credential ở đúng user hoặc service account đó.

## 17. Task Scheduler, Windows Service và CI runner dùng môi trường riêng

Các công cụ tự động hóa Windows thường chạy trong **một process/session khác** với terminal của người đăng nhập.

| Cách chạy | Điểm khác thường gặp | Nguồn cấu hình nên kiểm tra |
| --- | --- | --- |
| Task Scheduler | User, logon type, working directory, environment khác | Task action, account, “Start in”, process env |
| Windows Service | Service account, lifecycle, environment manager | Service configuration, startup, credential policy |
| CI agent trên Windows | Agent có thể được cài như service, PATH tại lúc khởi chạy | Runner configuration, toolchain, process env |
| PowerShell Remoting | Phiên remote do host tạo, profile/session config riêng | Remote account, endpoint, version, PATH |
| Remote Desktop | Session khác, có thể user/account khác | Logon session, launcher, env snapshot |
| IDE task | Task runner có thể dùng env/working directory riêng | Task/debug config và IDE parent |

### 17.1. Task Scheduler và “Start in”

Nếu task gọi:

```text
Program/script: C:\Tools\report.cmd
Arguments:      --mode daily
Start in:       C:\Work\Reports
```

thì **Start in** liên quan đến current working directory của task theo cách Task Scheduler dùng. Nếu để trống, không nên suy task tự dùng directory chứa `report.cmd` hay directory bạn đang đứng trong terminal.

Khi script dùng `.\config.json`, cần xác định working directory của **chính task process**; giải pháp tốt hơn thường là dùng đường dẫn cấu hình rõ ràng.

### 17.2. Task và Service không tự đọc PowerShell profile cá nhân

Nếu task khởi chạy `powershell.exe`/`pwsh.exe`, startup có thể phụ thuộc option và chính chương trình được gọi. Một lệnh task sử dụng `-NoProfile` sẽ không lấy các alias/path plugin profile cá nhân đã thêm.

Tương tự, một Windows Service thường không phải một terminal interactive có profile được nạp theo cách user mở tab. Cần cung cấp biến, quyền và dependency ở **service/task runner**.

### 17.3. Thay User/Machine PATH chưa chắc tác động tới service đang chạy

Một CI agent/service đang chạy giữ environment block của nó cho đến khi được cập nhật hoặc tái tạo theo cơ chế manager. Do đó, sau khi thay persistent PATH, phải xem **chính sách restart/refresh agent** được tổ chức chấp thuận; không giả định job tiếp theo đã lấy PATH mới.

**An toàn vận hành:** Không restart service production chỉ để kiểm tra một giả thuyết PATH; cần change window/quyền và đánh giá tác động.

## 18. WSL, Git Bash và MSYS: tên shell giống nhưng environment không tương đương

Windows Terminal có thể mở một tab **WSL Bash** cạnh tab PowerShell. Đây không phải hai shell cùng xử lý một environment block theo cùng ngữ nghĩa:

| Môi trường | Đường dẫn thường dùng | Cách kiểm tra |
| --- | --- | --- |
| PowerShell trên Windows | `C:\Tools\bin`, dấu `;` trong PATH | `$env:PATH` |
| CMD trên Windows | `C:\Tools\bin`, `%PATH%` | `echo %PATH%` |
| Bash trong WSL | `/usr/bin`, `/mnt/c/...`, dấu `:` trong PATH | `printf '%s\n' "$PATH"` |
| Git Bash/MSYS | Đường dẫn POSIX-like và lớp chuyển đổi với Windows | `printf '%s\n' "$PATH"` và `type -a` |

WSL có các cơ chế giao tiếp và chuyển đổi môi trường với Windows, chẳng hạn cấu hình liên quan việc đưa Windows PATH vào WSL. Không suy rằng thay User PATH của Windows sẽ **ngay lập tức** sửa PATH trong một WSL session đã chạy, hoặc rằng `C:\Tools` có thể dùng nguyên văn làm đường dẫn Bash.

### 18.1. Lệnh kiểm tra trong WSL Bash

```bash
printf 'Shell=%s\n' "$0"
printf 'PATH=%s\n' "$PATH"
pwd
command -v python3
```

Nếu shell thực tế là Bash trong WSL, các lệnh này kiểm tra môi trường **Linux process**. `command -v python3` có thể chọn Python Linux, khác với `where.exe python` của PowerShell Windows.

### 18.2. Git Bash không phải WSL

Git Bash thường chạy qua môi trường MSYS/Git for Windows với quy tắc chuyển đổi path/argument và startup file riêng. WSL chạy một Linux environment theo subsystem. Dù cả hai có prompt `$`, không nên áp dụng kết luận về PATH, process và toolchain giữa chúng nếu chưa đo.

### 18.3. Path có khoảng trắng và cú pháp escape

Trong PowerShell:

```powershell
& 'C:\Program Files\Example\tool.exe' --version
```

Trong CMD:

```bat
"C:\Program Files\Example\tool.exe" --version
```

Trong Bash/WSL:

```bash
"/mnt/c/Program Files/Example/tool.exe" --version
```

Đường dẫn và tool trong ba đoạn đều **chỉ minh họa**, không bảo đảm file thật tồn tại. Mục tiêu là thấy **quoting và pathname phụ thuộc shell**, không phải tự sao chép dấu ngoặc vào PATH entry hoặc command của môi trường khác.

## 19. Windows environment variables không phải filesystem hay token bảo mật

Windows thường xử lý tên biến environment theo cách **không phân biệt hoa/thường**, nhưng cú pháp hiển thị và API của các shell khác nhau; shell Unix/WSL thường **phân biệt hoa/thường**.

```powershell
$env:DEMO_MODE = 'one'
$env:demo_mode
```

Trên Windows, hai tên trên thường truy cập cùng biến environment. Trên Linux/Bash, `DEMO_MODE` và `demo_mode` là hai tên khác nhau. **Đừng viết script đa nền tảng dựa vào việc Windows tự đồng nhất case.**

### 19.1. Giá trị rỗng, không tồn tại và giá trị mặc định

Trong PowerShell, để đọc biến có thể không tồn tại mà không đoán:

```powershell
$value = [Environment]::GetEnvironmentVariable('DEMO_MODE', 'Process')
if ($null -eq $value) {
    'DEMO_MODE is not present in this process'
} else {
    "DEMO_MODE is present: $value"
}
```

Tùy PowerShell version, xử lý assignment chuỗi rỗng vào `Env:` có thể có khác biệt; nếu cần phân biệt empty/unset, xác minh chính xác **runtime và API**. Trong CMD, `set "NAME="` thường là thao tác xóa biến khỏi environment CMD.

### 19.2. Không dùng environment làm kho bí mật không kiểm soát

Environment có thể chứa secret do CI/launcher cấp, nhưng nhiều công cụ chẩn đoán `Get-ChildItem Env:` hoặc `set` **in hàng loạt tên và giá trị** ra console/log. Không tự dump toàn environment ra ticket hoặc công cụ chat công khai.

Khi kiểm tra lỗi PATH, chỉ đọc **các biến cụ thể cần thiết**; có thể mask user paths hoặc token trong log theo chính sách. Biến environment không phải kênh xác thực quyền; một process có thể hiển thị `APP_ENV=prod` mà credential vẫn không có quyền production.

## 20. Sơ đồ quyết định: khác Process, User hay startup?

```text
Hai cửa sổ nhận giá trị khác nhau
                  |
                  v
      Đọc Process ở cả hai cửa sổ
                  |
        +---------+----------+
        |                    |
   Giá trị khác          Giá trị giống
        |                    |
        v                    v
 Kiểm tra User/Machine    Kiểm tra parser/
 và quá trình tạo          lookup/profile/
 process                   working directory
        |
    +---+--------------------+
    |                        |
 User/Machine cũng       Persistent giống nhau
 khác giữa account       nhưng Process khác
    |                        |
    v                        v
 Xác định account/       Parent snapshot cũ?
 session/credential      Startup hook overwrite?
                         Launcher/task override?
                                |
                                v
                      Test shell -NoProfile
                      / CMD /D + kiểm tra
                      parent, PID và thời gian
                                |
                                v
                       Sửa đúng nguồn,
                       tạo process mới,
                       xác minh Process
```

### 20.1. Mỗi lớp chỉ trả lời một phần câu hỏi

- `User/Machine`: nguồn persistent nào đã lưu?
- `Process`: câu lệnh trong shell **hiện tại** thấy gì?
- **Parent/launcher**: môi trường được truyền vào từ đâu?
- **Startup profile/AutoRun**: có lệnh nào sửa environment **sau khi process được tạo**?
- **Command lookup**: tên `python`/`git` được giải quyết thành file hoặc alias nào?
- **Working directory**: đường dẫn tương đối trỏ tới đâu?
- **Token/account**: quyền truy cập tài nguyên là của ai?

**Không nhảy từ “hai PATH khác nhau” sang “phải sửa Registry”** khi chưa biết giá trị khác ở lớp nào.

## 21. Playbook chẩn đoán hai cửa sổ Windows mà không sửa cấu hình

Mục tiêu là thu **bằng chứng đủ để phân biệt nguyên nhân**, không phải chụp toàn bộ Registry/environment lên màn hình. Hãy chọn **một biến không nhạy cảm** như `DEMO_MODE` hoặc `APP_ENV`, và **một command** như `python`/`git` cần kiểm tra.

### Bước 1 — Ghi đối tượng được so sánh

Trong PowerShell A và B:

```powershell
"PID: $PID"
"PowerShell version: $($PSVersionTable.PSVersion)"
"PowerShell edition: $($PSVersionTable.PSEdition)"
"Working directory: $((Get-Location).Path)"
```

Ghi rõ cửa sổ là Windows Terminal, PowerShell console, IDE terminal hay task runner; chúng không tương đương.

### Bước 2 — So Process, User, Machine

```powershell
$name = 'APP_ENV'

foreach ($scope in 'Process', 'User', 'Machine') {
    $value = [Environment]::GetEnvironmentVariable($name, $scope)
    '{0,-8} {1}' -f $scope, $value
}
```

**Chỉ dùng tên biến không chứa secret**. Nếu scope nào không có giá trị, output có thể chỉ hiển thị cột trống; trong báo cáo có thể thêm nhãn `<unset>`.

### Bước 3 — Kiểm tra command được chọn

```powershell
Get-Command git -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source, Definition

where.exe git
```

Kết quả có thể khác do alias/function. Nếu `where.exe` báo không tìm thấy, điều đó không có nghĩa PowerShell không có **cmdlet/function cùng tên**.

### Bước 4 — Tách lỗi profile

Từ cửa sổ được phép tạo process thử:

```powershell
pwsh -NoProfile
```

Trong child, chạy lại Bước 2–3, rồi:

```powershell
exit
```

Nếu máy chỉ có Windows PowerShell 5.1, thay bằng `powershell.exe -NoProfile`. **So sánh cùng interpreter/version** nếu có thể; đổi đồng thời PowerShell 5.1 sang 7+ cũng có thể gây khác command/module behavior.

### Bước 5 — Kiểm tra parent và thời điểm đổi cấu hình

Nếu Process khác nhưng User/Machine giống, xác định parent app/IDE/Windows Terminal có chạy từ trước khi sửa persistent environment không. **Không bắt đầu bằng việc kill Explorer**; thử relaunch một terminal/IDE đã lưu công việc từ nguồn environment tin cậy.

### Bước 6 — Kiểm tra runtime cần chạy thật

Nếu mục tiêu là Task Scheduler, CI service, container hoặc IDE task, cần kiểm tra **bên trong chính runtime đó**. Một terminal tương tác cùng tên shell không chứng minh service đang nhận cùng PATH.

### Bước 7 — Báo kết luận đúng mức

```text
Observed:
  Window A Process APP_ENV=dev
  Window B Process APP_ENV=prod
  Both User APP_ENV=prod
  Both Machine APP_ENV=unset

Hypothesis:
  A inherited an older snapshot or was overwritten at startup.

Next verification:
  Compare A startup profile / parent and relaunch from updated parent.

Not concluded:
  Registry is corrupt.
```

Nêu rõ **quan sát** khác **giả thuyết**; không công bố nguyên nhân khi chưa xác minh.

## 22. Hàm PowerShell đọc-only để so sánh giá trị theo scope

Helper dưới đây chỉ đọc các **tên biến được người vận hành cho phép**, không dump toàn environment:

```powershell
function Show-EnvironmentScope {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [ValidatePattern('^[A-Za-z_][A-Za-z0-9_]*$')]
        [string[]] $Name
    )

    foreach ($item in $Name) {
        foreach ($scope in 'Process', 'User', 'Machine') {
            $value = [Environment]::GetEnvironmentVariable($item, $scope)

            [pscustomobject]@{
                PID   = $PID
                Name  = $item
                Scope = $scope
                Value = if ($null -eq $value) { '<unset>' } else { $value }
            }
        }
    }
}

Show-EnvironmentScope -Name DEMO_MODE,APP_ENV | Format-Table -AutoSize
```

- `[Environment]::GetEnvironmentVariable` ở đây chỉ **đọc**.
- `$PID` phân biệt process, nhưng không tự cho biết parent.
- `ValidatePattern` kiểm tra cú pháp tên, **không chứng nhận tên biến không chứa secret**.
- Danh sách tên phải được xét duyệt trước khi in ra console/log.
- PATH có thể dài và chứa thông tin nội bộ; không công khai toàn chuỗi chỉ để chẩn đoán.

Helper chạy trong **PowerShell hiện tại**. Nó không tự lấy environment của một PID khác: cần thực thi tại từng cửa sổ muốn so sánh, hoặc dùng cơ chế quan sát được quản trị cấp phép.

### 22.1. Trường hợp khác biệt có kiểm soát

Trong PowerShell A:

```powershell
$env:DEMO_MODE = 'A'
Show-EnvironmentScope -Name DEMO_MODE | Format-Table
```

Trong PowerShell B độc lập:

```powershell
$env:DEMO_MODE = 'B'
Show-EnvironmentScope -Name DEMO_MODE | Format-Table
```

Hai Process values khác nhau là **hành vi dự kiến**. Nếu chỉ thay Process, User/Machine không bị hai phép gán trên chỉnh sửa.

### 22.2. Khôi phục biến demo Process

Nếu chắc chắn `DEMO_MODE` chưa tồn tại trước bài thử, trong PowerShell demo bạn có thể xóa:

```powershell
Remove-Item Env:DEMO_MODE -ErrorAction SilentlyContinue
```

Đừng xóa biến có giá trị trước đó. Nếu biến đã tồn tại, hãy lưu và khôi phục trạng thái ban đầu; tốt hơn nên thử trong PowerShell con riêng rồi `exit`.

## 23. Thử kế thừa environment mà không viết Registry

Ví dụ chỉ dùng biến demo Process:

```powershell
$env:DEMO_INHERIT = 'value-from-parent'

# CMD được tạo như child của PowerShell hiện tại.
cmd /D /C "echo CMD sees %DEMO_INHERIT%"

"PowerShell parent sees $env:DEMO_INHERIT"
```

Nếu không có override từ launcher, CMD con thường thấy giá trị được PowerShell cha đặt. Thử thay giá trị **trong child**:

```powershell
$env:DEMO_INHERIT = 'parent'

cmd /D /C "set DEMO_INHERIT=child & set DEMO_INHERIT"

"PowerShell still sees $env:DEMO_INHERIT"
```

Ở dòng CMD có hai lệnh, `set DEMO_INHERIT` ở vế sau **đọc biến đang có** khi chạy, không dùng `%DEMO_INHERIT%` dễ gặp bẫy expansion sớm. PowerShell cha không đổi vì hai process có environment riêng.

### 23.1. Biến Process không tác động ngược thời gian

Child chạy trước khi parent thay `DEMO_INHERIT` không tự cập nhật. Child tạo sau thường nhận giá trị tại thời điểm tạo nếu launcher không override. Không cần sửa Machine PATH để chứng minh điều này.

### 23.2. Startup profile có thể ghi đè giá trị kế thừa

Nếu profile có dòng:

```powershell
# Ví dụ, không cần đặt thật:
$env:DEMO_INHERIT = 'profile-overridden'
```

PowerShell con có profile có thể ghi đè `DEMO_INHERIT=parent` sau khi khởi chạy. `pwsh -NoProfile` giúp tách yếu tố startup profile, nhưng **không xóa môi trường do parent truyền vào**.

## 24. Xác minh đã sửa đúng nguyên nhân

Không chỉ thấy `where.exe tool` trả kết quả rồi kết luận đã xong. Xác nhận theo **hậu điều kiện cần thiết**:

| Mục tiêu | Bằng chứng nên có |
| --- | --- |
| Hai cửa sổ nhận cùng một biến | `Process` đúng trong **cả hai process** |
| CLI chọn đúng executable | `Get-Command -All`/`where.exe`, path và version được xác minh |
| User config persistent có hiệu lực | User scope đúng **và** process mới từ launcher phù hợp nhận giá trị |
| CMD và PowerShell nhất quán | Đã kiểm tra parser/alias/function/PATHEXT sau khi so environment |
| IDE task chạy được | Chạy lại **chính task runner**, không chỉ tab terminal |
| Task Scheduler/CI chạy được | Job thật báo status, tool path và exit code theo hợp đồng |
| Service production dùng config mới | Service restart/reconfigure theo quy trình và xác nhận runtime |
| Không tạo side effect ngoài ý muốn | User/Machine không bị chỉnh khi chỉ cần Process |

### 24.1. Báo cáo nguyên nhân có kiểm chứng

```text
Issue:
  Integrated terminal resolves old tool; standalone PowerShell sees new.

Evidence:
  User PATH updated at 10:00.
  IDE parent started before 10:00.
  New standalone PowerShell from updated launcher resolves expected tool.

Action:
  Save work and restart IDE through approved workflow.

Validation:
  New IDE terminal Process PATH and Get-Command match expected tool.
```

Cách trình bày này tránh vòng lặp “thử `setx` thêm lần nữa” mà không có bằng chứng.

### 24.2. Đừng coi nhãn UI là bằng chứng

Một tab tên `PowerShell 7`, prompt nhiều màu hoặc IDE status bar ghi `venv` có thể chỉ là nhãn theme/launcher. Hãy xác minh interpreter path, `$PSVersionTable`, môi trường Process, command path và runtime **ở nơi tác vụ sẽ chạy**.

### 24.3. Chẩn đoán không có nghĩa chạy executable bất kỳ

Ngay cả `python --version` hay `git --version` vẫn là **thực thi chương trình** từ PATH. Trong máy production có PATH không tin cậy, phải xem nguồn binary trước. Không nâng quyền, kill process, sửa Registry, restart service hoặc thay persistent PATH khi chưa được phép và chưa xác định nguyên nhân.

## 25. Bảng chẩn đoán theo triệu chứng thường gặp

| Triệu chứng | Khả năng cần kiểm tra trước | Cách phân biệt |
| --- | --- | --- |
| Một cửa sổ có `APP_ENV=dev`, cửa sổ khác `prod` | Process snapshot/parent/startup profile | So Process/User/Machine và `-NoProfile` |
| Vừa sửa User PATH nhưng PowerShell cũ không đổi | Process không tự refresh | Tạo process mới từ parent đã cập nhật |
| Tab Windows Terminal mới vẫn thấy PATH cũ | Terminal/broker/IDE parent còn chạy | Thoát app phù hợp rồi relaunch có kiểm soát |
| CMD nhận `python` nhưng PowerShell chạy command khác | Alias/function/cmdlet/PATHEXT | `Get-Command -All` và `where.exe` |
| `where.exe python` trỏ `WindowsApps` | App Execution Alias/stub | Xác minh source và toolchain |
| PATH hai process giống nhưng version khác | Lệnh đang chọn từ function/alias hoặc relative path | Kiểm tra command type và resolved path |
| PowerShell 5.1 khác PowerShell 7 | Profile/module/runtime khác | `$PSVersionTable` và `$PROFILE` |
| PowerShell `-NoProfile` khác phiên bình thường | Profile thay env hoặc command | Xem script profile được nạp |
| CMD `/D` khác CMD thông thường | AutoRun | Kiểm tra cấu hình AutoRun |
| `%DEMO%` in giá trị cũ trong block | Early expansion của CMD | Thử `!DEMO!` trong demo delayed expansion |
| Terminal elevated khác terminal thường | Account/token/parent/profile | `whoami`, user scope, process env |
| Terminal tích hợp IDE khác standalone | IDE được mở từ môi trường cũ hoặc task override | Xem parent/launch config |
| Task Scheduler không tìm `git` | Account, PATH, Start in hoặc launcher | Kiểm tra runtime của chính task |
| Windows Service vẫn dùng setting cũ | Service đang chạy với environment cũ | Quy trình quản lý service/restart được phép |
| WSL Bash thấy path Linux khác CMD | Hai hệ môi trường và path semantics | `echo "$PATH"` trong WSL vs `echo %PATH%` |
| Git Bash khác WSL dù cùng hiện dấu `$` | Runtime/translation/toolchain khác | `command -v` trong từng shell |
| App báo access denied dù PATH đúng | Quyền file/credential/token khác | Identity, ACL và nguồn executable |
| Cửa sổ A có giá trị mới sau khi đăng nhập lại | Snapshot session/parent cũ | So với Process trước và sau login |

### 25.1. Thứ tự kiểm tra được khuyến nghị

1. **Đúng cửa sổ và interpreter?** Ghi PID/shell version, không tin title.
2. **Đúng biến cần xem?** So `Process` trước, chỉ một vài tên được phép.
3. **Cấu hình User/Machine là gì?** Đọc, chưa sửa.
4. **Process được sinh từ đâu?** Parent, session, thời điểm, launcher.
5. **Startup có overwrite không?** `-NoProfile`/`/D` trong process thử.
6. **Nếu lỗi command, lệnh được chọn là gì?** Alias/function/application/path/`PATHEXT`.
7. **Có khác account/quyền không?** UAC, runas, service user.
8. **Có phải WSL/MSYS/runner không?** Điều chỉnh mô hình env theo platform.
9. **Đã xác định nguyên nhân?** Sửa đúng lớp, không đổi Machine PATH bừa bãi.
10. **Hậu điều kiện đạt chưa?** Kiểm tra process/job thật sau khi tạo lại.

### 25.2. Một báo cáo sự cố không nên làm gì?

Đừng đăng `Get-ChildItem Env:` hoặc `set` toàn bộ lên diễn đàn/ticket: environment có thể chứa secret. Đừng đưa nguyên PATH nếu nó chứa đường dẫn nội bộ nhạy cảm. Đừng yêu cầu người khác chạy `setx PATH ...`, `reg delete` hoặc nâng quyền chỉ để kiểm tra một giả thuyết. Nêu **những quan sát tối thiểu đã được làm sạch** và cách tái hiện.

## 26. Bài thực hành và đáp án

**Nguyên tắc:** Các bài đầu dùng lệnh đọc-only hoặc biến `DEMO_*` phạm vi Process, nên thử trong cửa sổ/PowerShell con riêng. Bài liên quan Registry, system PATH, service, tài khoản Administrator chỉ **phân tích**, không yêu cầu thực thi thao tác quản trị.

### Bài A — Hai PowerShell khác giá trị Process

Trong A:

```powershell
$env:DEMO_MODE = 'A'
```

Trong B:

```powershell
$env:DEMO_MODE = 'B'
```

**Đáp án:** Hai cửa sổ có environment block riêng. Nếu chỉ gán `$env:` thì User/Machine persistent không bị thay. Hai process cùng máy nhưng khác giá trị là bình thường.

### Bài B — Child kế thừa giá trị parent

```powershell
$env:DEMO_MODE = 'parent'
cmd /D /C "echo %DEMO_MODE%"
```

**Đáp án:** CMD con thường nhận `parent` từ process PowerShell đã tạo nó nếu launcher không cung cấp block khác. Không cần đọc lại persistent User/Machine để thấy giá trị này.

### Bài C — Child đổi biến có làm parent đổi theo?

```powershell
$env:DEMO_MODE = 'parent'
cmd /D /C "set DEMO_MODE=child & set DEMO_MODE"
"Parent=$env:DEMO_MODE"
```

**Đáp án:** CMD con có thể in `DEMO_MODE=child`, PowerShell cha vẫn giữ `parent`. Thay đổi environment của child không được tự đồng bộ ngược lên parent.

### Bài D — `setx` khác `set`

Bạn chạy `setx DEMO_MODE dev` rồi lập tức `echo %DEMO_MODE%` trong cùng CMD.

**Đáp án:** `setx` ghi persistent setting cho những process/phiên tương lai theo cơ chế Windows; CMD hiện tại có thể vẫn giữ giá trị cũ. `set` chỉ chỉnh process hiện tại. Không cần thực thi `setx` để chứng minh bằng bài học.

### Bài E — User mới nhưng Process cũ

User scope có `APP_ENV=prod`, còn PowerShell đang mở có `APP_ENV=dev`.

**Đáp án:** Có thể shell được tạo từ trước lúc User scope đổi, hoặc parent/profile đã ghi đè. So parent/timestamp và `-NoProfile`, **chưa có bằng chứng Registry hỏng**.

### Bài F — Mở tab mới vẫn thấy PATH cũ

Bạn đóng tab PowerShell nhưng **Windows Terminal app** vẫn chạy, sau đó mở tab mới thấy PATH cũ.

**Đáp án:** Process/launcher tạo tab mới có thể vẫn giữ snapshot cũ. Khi được phép và đã lưu công việc, thoát hẳn Terminal rồi khởi chạy lại từ nguồn đã cập nhật; đo Process PATH chứ không chỉ nhìn UI.

### Bài G — `where` trong PowerShell

```powershell
where python
where.exe python
```

**Đáp án:** `where` có thể là alias của `Where-Object`, không phải Windows `where.exe`. Gọi `where.exe` rõ ràng để tìm application và dùng `Get-Command -All` để xem đầy đủ kết quả PowerShell.

### Bài H — PATH giống nhưng tên command khác kết quả

PowerShell có function `git` trong profile, CMD chỉ có `git.exe` trong PATH.

**Đáp án:** `git` trong PowerShell có thể được giải quyết thành function trước executable; CMD không có cùng function. Kiểm tra `Get-Command git -All`/`where.exe git`, không chỉ so chuỗi PATH.

### Bài I — `PATHEXT` là gì?

```bat
echo %PATHEXT%
```

**Đáp án:** `PATHEXT` giúp CMD xác định các phần mở rộng executable khi người dùng gọi tên không có extension. Thứ tự/giá trị có thể ảnh hưởng việc chọn `tool.cmd` hay `tool.exe`.

### Bài J — CMD block đọc giá trị cũ

```bat
set "DEMO_COUNT=old"
(
  set "DEMO_COUNT=new"
  echo %DEMO_COUNT%
)
```

**Đáp án:** CMD có thể mở rộng `%DEMO_COUNT%` khi parse toàn block, nên in `old`. Đây là **expansion timing**, không phải process environment thay đổi giữa hai lệnh.

### Bài K — Delayed expansion khắc phục điều gì?

```bat
setlocal EnableDelayedExpansion
set "DEMO_COUNT=old"
(
  set "DEMO_COUNT=new"
  echo !DEMO_COUNT!
)
endlocal
```

**Đáp án:** Trong block, `!DEMO_COUNT!` có thể hiện `new` nhờ delayed expansion. Dữ liệu chứa ký tự `!` cần được xử lý cẩn thận vì nó có thể bị biến đổi.

### Bài L — `SETLOCAL` có ghi User setting không?

Một batch dùng `setlocal` và `set "DEMO_MODE=inner"` rồi `endlocal`.

**Đáp án:** Không. Đó là cơ chế scope environment trong CMD/batch. Nó không viết User/Machine persistent environment và không rollback file/Registry đã bị lệnh khác sửa.

### Bài M — PowerShell `-NoProfile` giúp xác nhận điều gì?

PowerShell có profile đặt `$env:APP_ENV='test'`. Phiên `pwsh -NoProfile` nhận `APP_ENV=dev`.

**Đáp án:** Profile có thể ghi đè giá trị được kế thừa từ parent. `-NoProfile` không xóa environment nhưng giúp tách một lớp startup hook. Cần kiểm tra cùng version/host nếu muốn so sánh công bằng.

### Bài N — CMD `/D` khác CMD thường

Một lệnh chạy trong `cmd /D /C` không còn in banner và biến `DEMO_MODE` có giá trị khác.

**Đáp án:** Nghi ngờ CMD AutoRun đã in banner hoặc gán biến. Xác minh cấu hình AutoRun với quyền thích hợp, không xóa Registry ngay.

### Bài O — Chạy Administrator nên tự có PATH đúng?

Bạn chạy tool bằng quyền Administrator và thấy PATH khác user thường.

**Đáp án:** Có thể account khác, parent khác, thời điểm tạo process khác hoặc profile khác. Elevation không phải phương pháp chuẩn sửa command lookup; xác định identity và runtime thật trước.

### Bài P — VS Code đã mở trước khi sửa User PATH

User sửa PATH rồi mở integrated terminal mới, nhưng CLI vẫn chọn version cũ.

**Đáp án:** IDE parent có thể đang giữ environment cũ hoặc terminal/task config override. Lưu công việc, khởi động lại IDE theo quy trình và kiểm tra ngay trong terminal/task thực.

### Bài Q — Task Scheduler chạy từ thư mục nào?

Một task gọi `C:\Tools\report.cmd` nhưng script dùng `.\settings.json`.

**Đáp án:** `.\settings.json` theo working directory của task process, không tự theo đường dẫn script. Cần khai báo “Start in” hoặc dùng path cấu hình rõ ràng.

### Bài R — Windows Service đọc `~/.bashrc` không?

Một service chạy Python trên Windows nhưng người quản trị sửa cấu hình PowerShell profile để thay PATH.

**Đáp án:** Service không có lý do tự đọc PowerShell profile cá nhân. Cần cung cấp PATH/config qua service manager/runner phù hợp và restart theo quy trình, không dựa vào dotfile.

### Bài S — WSL có cùng PATH Windows không?

Trong PowerShell `$env:PATH` có `C:\Tools`; trong WSL Bash `$PATH` không thấy thư mục tương ứng.

**Đáp án:** WSL dùng Linux environment/path semantics với interop/config riêng. Không giả định giá trị Windows User PATH tự đồng bộ vào mọi WSL session.

### Bài T — Git Bash và WSL cùng dấu `$`

Cả hai có prompt `$` nhưng `command -v python` cho kết quả khác nhau.

**Đáp án:** Đây là hai runtime/toolchain khác; một là môi trường Git Bash/MSYS trên Windows, một là Linux trong WSL. Prompt giống không làm PATH hoặc executable đồng nhất.

### Bài U — `WindowsApps` trong kết quả Python lookup

`where.exe python` tìm một entry WindowsApps trước Python venv của dự án.

**Đáp án:** Có thể App Execution Alias/stub hoặc thứ tự PATH đang ưu tiên entry đó. Xác minh executable và version thực, không vội sửa Machine PATH toàn cục.

### Bài V — Tên biến khác chữ hoa/thường

Trên Windows, `$env:DEMO_MODE` và `$env:demo_mode` thường đọc cùng một giá trị.

**Đáp án:** Windows environment name thường không phân biệt case; Bash trên Linux/WSL thường phân biệt. Script đa nền tảng nên dùng tên nhất quán và kiểm tra trên đúng OS.

### Bài W — Biến không tồn tại có giống chuỗi rỗng?

Trong PowerShell, `[Environment]::GetEnvironmentVariable('DEMO_UNKNOWN','Process')` trả `$null`.

**Đáp án:** Đây là dấu hiệu biến không được đặt theo API đó. Đừng tự đồng nhất unset với một chuỗi rỗng nếu logic yêu cầu phân biệt. Quy tắc gán giá trị rỗng của `Env:` còn phụ thuộc PowerShell version.

### Bài X — Xem mọi biến environment có an toàn?

Một đồng nghiệp đề nghị chạy `Get-ChildItem Env:` rồi gửi toàn bộ output lên ticket công khai.

**Đáp án:** Không. Environment có thể chứa access token, credential hoặc đường dẫn nội bộ. Chỉ trích những tên biến được phép và mask giá trị nhạy cảm.

### Bài Y — `setx PATH` là phương pháp chữa nhanh?

Một máy có User PATH dài, người học muốn `setx PATH "C:\Tool;%PATH%"`.

**Đáp án:** Có rủi ro ghi đè/truncate/nhân đôi và expansion không mong muốn; lệnh cũng không cập nhật ngay process hiện tại. Hãy quản lý PATH bằng nguồn chuẩn, backup, phân loại scope và xác minh tool thực.

### Bài Z — Process PATH khác User/Machine PATH

User PATH và Machine PATH đều đúng, nhưng Process PATH vẫn khác.

**Đáp án:** Giá trị Process là môi trường hiệu lực lúc process chạy. Nó có thể được xây dựng từ nhiều nguồn, kế thừa parent và chỉnh bởi profile/toolchain. Không tự ghép lại các chuỗi rồi coi đó là Process chính xác.

### Bài AA — Đường dẫn có khoảng trắng

```powershell
& 'C:\Program Files\Example\tool.exe' --version
```

**Đáp án:** Trong PowerShell, `&` thực thi đường dẫn được quote như một command. Đây là ví dụ cú pháp; file có thể không tồn tại. Đừng bỏ quote khi path chứa dấu cách.

### Bài AB — Exit status không phải environment state

```powershell
where.exe nonexistent-example-tool
$LASTEXITCODE
```

**Đáp án:** `$LASTEXITCODE` phản ánh mã trả từ chương trình native vừa chạy; nonzero không có nghĩa `PATH` không tồn tại, chỉ nói công cụ tìm kiếm không tìm được đích theo quy tắc áp dụng.

### Bài AC — Vì sao không nên sửa Registry ngay?

Hai terminal có PATH khác, một người kết luận phải xóa `HKCU\Environment\Path`.

**Đáp án:** Thiếu bằng chứng. Có thể một process cũ hoặc profile overwrite; xóa Registry persistent có thể làm các ứng dụng khác hỏng. So Process/User/Machine và parent trước, rồi sửa đúng nguồn đã xác minh.

### Bài AD — Chẩn đoán xong thì kiểm chứng gì?

Bạn restart IDE sau khi sửa PATH. Integrated terminal đã tìm được `python`, nhưng task build vẫn thất bại.

**Đáp án:** Cần kiểm tra **chính task runner**: shell/interpreter, executable path/version, environment, working directory và exit code. Thành công ở tab terminal chưa chứng minh task dùng cùng runtime.

## 27. Các tình huống thực tế: chọn lời giải ít tác động nhất

### 27.1. Dev mới cài Git, CMD cũ không nhận

**Quan sát:** `where.exe git` trong CMD cũ không tìm thấy, nhưng User PATH mới đã chứa thư mục Git và một CMD mới từ parent cập nhật tìm được.

**Giải pháp:** Đóng đúng CMD cũ hoặc relaunch app parent nếu cần; không viết lại PATH lần nữa. Xác minh `where.exe git` và version khi executable đáng tin.

### 27.2. IDE terminal khác PowerShell standalone

**Quan sát:** IDE mở từ buổi sáng, PATH User được cập nhật buổi chiều. Standalone PowerShell mới thấy executable, integrated terminal vẫn thấy phiên bản cũ.

**Giải pháp:** So env của IDE terminal và process mới, lưu công việc, restart IDE theo quy trình được phép. Nếu task/debug vẫn khác, kiểm tra terminal/task environment settings riêng.

### 27.3. PowerShell chạy `gco` nhưng CMD không hiểu

**Quan sát:** `Get-Command gco` thấy alias/function được profile định nghĩa, còn CMD không biết `gco`.

**Giải pháp:** Đây không phải lỗi PATH. Dùng executable Git với đối số cụ thể trong script, hoặc tổ chức API toolchain được hỗ trợ; không ép CMD nạp một alias PowerShell.

### 27.4. CI agent vẫn dùng tool cũ sau khi chỉnh Machine PATH

**Quan sát:** Runner đang chạy như Windows Service; phiên console admin mới dùng tool mới nhưng job CI vẫn chọn tool cũ.

**Giải pháp:** Đánh giá environment của **agent service**, cấu hình toolchain của job và quy trình restart được phê duyệt; không kill agent production khi chưa có quyền/change window.

### 27.5. Python trong WSL khác Python trên host Windows

**Quan sát:** `command -v python3` ở WSL trỏ `/usr/bin/python3`, còn `Get-Command python` ở PowerShell trỏ đường dẫn Windows.

**Giải pháp:** Gắn rõ interpreter và dependency theo môi trường thực thi dự án; không kỳ vọng PATH Windows và Linux tương đương hoặc sửa một bên sẽ tự sửa bên kia.

## 28. Câu hỏi tự kiểm tra

1. **Hai terminal trên cùng máy có bắt buộc nhận cùng environment không?** Không. Mỗi process có environment block riêng.
2. **Environment của process con thường đến từ đâu?** Từ bản sao do parent/launcher cung cấp tại thời điểm tạo.
3. **Process con đổi biến thì process cha có tự đổi không?** Không.
4. **User Environment là gì?** Nguồn cấu hình persistent gắn với user tương ứng, dùng để xây dựng môi trường của process/session phù hợp.
5. **Machine Environment là gì?** Nguồn cấu hình persistent ở mức máy.
6. **Process Environment khác User/Machine ở đâu?** Nó là giá trị **đang có hiệu lực** trong process hiện tại, có thể đã được kế thừa hoặc thay đổi.
7. **Sửa biến bằng `$env:NAME` trong PowerShell thay scope nào?** Process PowerShell hiện tại.
8. **`set NAME=value` trong CMD có viết User Registry không?** Không.
9. **`setx NAME value` có cập nhật ngay CMD đang chạy không?** Không được kỳ vọng; chủ yếu ghi persistent configuration cho process tương lai.
10. **`setx /M` cần lưu ý gì?** Chỉnh persistent Machine scope, thường cần quyền phù hợp và có thể ảnh hưởng rộng.
11. **Đã đổi User PATH, đóng tab rồi mở tab mới, sao vẫn cũ?** Parent Terminal/IDE/broker có thể vẫn giữ snapshot cũ.
12. **`WM_SETTINGCHANGE` có làm mọi process tự cập nhật environment không?** Không bảo đảm; phải kiểm tra Process.
13. **Windows Terminal có phải shell parser không?** Không; nó là ứng dụng terminal host, có thể chạy CMD/PowerShell/WSL.
14. **Có thể hai tab cùng tên PowerShell chạy phiên bản khác nhau không?** Có; `powershell.exe` và `pwsh.exe` khác runtime.
15. **`$PID` trong PowerShell chỉ gì?** PID của process PowerShell hiện tại.
16. **Có PID là biết chắc parent và environment không?** Không; cần quan sát process tree và launcher phù hợp.
17. **Process creation có thể cung cấp environment block tùy chỉnh không?** Có, nên child không luôn sao chép nguyên parent.
18. **Làm sao đọc Process, User, Machine bằng PowerShell?** `[Environment]::GetEnvironmentVariable(name, scope)`.
19. **Vì sao User PATH đúng mà Process PATH vẫn sai?** Có thể inherited snapshot cũ, profile hoặc launcher override.
20. **Có nên tự nối User PATH + Machine PATH để đo Process PATH không?** Không; cần đọc environment hiệu lực của process.
21. **`Get-Command -All` giúp gì?** Cho thấy command PowerShell tìm được, gồm nhiều loại command và application.
22. **Vì sao `where.exe` khác `where` trong PowerShell?** `where` thường là alias `Where-Object`, còn `where.exe` là Windows executable.

23. **`PATHEXT` trong CMD có ích gì?** Quy định những phần mở rộng được thử theo cơ chế tìm executable của CMD.
24. **Current directory có được PowerShell tự chọn file giống CMD không?** Không hoàn toàn; PowerShell thường yêu cầu đường dẫn tường minh như `.\tool.exe`.
25. **`WindowsApps` trong output `where.exe python` gợi ý gì?** Có thể App Execution Alias/stub; cần xác minh interpreter thực.
26. **Alias PowerShell có thể khiến cùng PATH nhưng lệnh chạy khác không?** Có.
27. **`pwsh -NoProfile` giúp tách nguyên nhân gì?** Bỏ qua PowerShell startup profiles, vẫn giữ environment được kế thừa.
28. **PowerShell 5.1 và 7+ có cùng profile path bắt buộc không?** Không.
29. **CMD `/D` dùng để làm gì?** Bỏ cơ chế AutoRun CMD cho phiên tương ứng.
30. **`%VAR%` trong CMD block có thể hiển thị giá trị cũ không?** Có, do thời điểm expansion.
31. **Delayed expansion dùng ký hiệu nào?** `!VAR!` khi chế độ này được bật.
32. **Vì sao delayed expansion cần cẩn trọng với dữ liệu?** Nội dung có `!` có thể bị xử lý khác dự kiến.
33. **`SETLOCAL`/`ENDLOCAL` có viết persistent environment không?** Không; chúng điều khiển scope environment của batch.
34. **Cửa sổ Administrator luôn dùng User PATH khác không?** Không; cần xác định account/token/launcher thực tế.
35. **Task Scheduler có lấy working directory từ nơi bạn mở CMD không?** Không thể giả định; kiểm tra task action và “Start in”.
36. **Windows Service có tự đọc PowerShell profile của người đăng nhập không?** Không phải quy tắc mặc định.
37. **WSL Bash dùng cùng cú pháp PATH với Windows không?** Không; Linux PATH thường phân cách bằng `:`, path cũng khác.
38. **Git Bash có phải WSL không?** Không; cơ chế runtime và chuyển đổi path khác nhau.
39. **Tên environment trên Windows có phân biệt case như Linux Bash không?** Thông thường không; script đa nền tảng nên chọn tên nhất quán.
40. **Có nên gửi toàn bộ `Get-ChildItem Env:` lên ticket?** Không; có thể lộ secret và đường dẫn nội bộ.
41. **Process PATH giống nhau có chứng minh binary được chọn giống nhau?** Không; function, alias, extension và command lookup còn ảnh hưởng.
42. **Lệnh `where.exe` trả nonzero là mã lỗi của cái gì?** Mã của công cụ tìm file, không phải mã chương trình đích.
43. **Vì sao không sửa Machine PATH ngay khi hai cửa sổ khác nhau?** Vì nguyên nhân có thể là process snapshot/profile/launcher và việc sửa Machine PATH ảnh hưởng rộng.
44. **Kết quả nào xác nhận đã sửa vấn đề CI?** Chạy lại **job/runner thật** với đúng interpreter, tool path và kết quả mong đợi.
45. **Bài học quan trọng nhất là gì?** Chẩn đoán theo lớp Process → persistent User/Machine → parent/startup → command lookup → runtime thật, rồi sửa đúng nguồn và xác minh lại.

## 29. Checklist chẩn đoán và khắc phục có kiểm soát

### 29.1. Quan sát trước khi sửa

- [ ] Đã biết chính xác cửa sổ đang chạy CMD, Windows PowerShell, PowerShell 7, WSL hay Git Bash?
- [ ] Đã xác định Windows Terminal là **host**, không phải shell parser?
- [ ] Đã ghi PID, version shell và working directory cho từng cửa sổ?
- [ ] Đã chọn tên biến **không nhạy cảm** để so sánh?
- [ ] Đã đọc `Process` trong **mỗi process**, không chỉ User/Machine?
- [ ] Đã phân biệt nguồn persistent User và Machine với environment đang có hiệu lực?
- [ ] Đã kiểm tra account, UAC, session và quyền khi hai process khác nhau?
- [ ] Đã xác định parent/launcher nếu nghi environment snapshot cũ?
- [ ] Đã xác định thời điểm sửa persistent environment và thời điểm tạo process?
- [ ] Đã xem startup profile/AutoRun có ghi đè giá trị không?

### 29.2. Xác định command lookup và PATH

- [ ] Đã kiểm tra `Get-Command -All` bên cạnh `where.exe` khi dùng PowerShell?
- [ ] Đã hiểu `where` trong PowerShell có thể là alias `Where-Object`?
- [ ] Đã kiểm tra `PATHEXT` và cách CMD resolve executable không có extension?
- [ ] Đã loại trừ alias/function/cmdlet trùng tên executable?
- [ ] Đã xem App Execution Aliases, shim, venv hoặc version manager khi dùng Python/Node/Git?
- [ ] Đã phân biệt `.\tool.exe` trong PowerShell với cách CMD tìm executable?
- [ ] Đã xác minh đường dẫn và version thực của công cụ, không chỉ text của PATH?
- [ ] Đã kiểm tra PATH entries không chứa thư mục writable bởi user không tin cậy ở vị trí ưu tiên?
- [ ] Đã hiểu PATH của WSL/Git Bash không phải bản sao chuỗi Windows PATH?

### 29.3. Sửa và xác nhận đúng phạm vi

- [ ] Đã phân biệt `set`/`$env:` Process với `setx`/User/Machine persistent?
- [ ] Không chỉnh Machine/User PATH chỉ để làm một process build chạy được?
- [ ] Không dùng `setx PATH` sao chép mù quáng gây overwrite/truncate?
- [ ] Đã có backup/change control trước mọi sửa đổi persistent environment?
- [ ] Đã tránh kill Explorer, terminal, IDE hoặc service đang có công việc chưa lưu?
- [ ] Nếu relaunch, đã thoát đúng parent app theo quy trình an toàn?
- [ ] Đã thử `pwsh -NoProfile`/`powershell.exe -NoProfile` hoặc CMD `/D` khi cần cô lập startup?
- [ ] Đã kiểm tra value mới trong process được **tạo lại** thay vì chỉ nhìn Registry?
- [ ] Đã chạy lại task, service, CI job hoặc IDE task **thực sự** cần kết quả?
- [ ] Đã tách nguyên nhân khác biệt môi trường khỏi lỗi parser/quoting?
- [ ] Không công bố token, password hoặc toàn bộ environment trong log/ticket?
- [ ] Đã ghi nhận nguyên nhân, bằng chứng và bước xác minh, không chỉ “đã mở tab mới”?

**Ghi nhớ:** Mỗi cửa sổ CMD/PowerShell/WSL là một ngữ cảnh process/runtime có thể được sinh từ **parent, phiên đăng nhập và startup configuration khác nhau**. Windows Terminal chỉ là host, còn User/Machine Environment là nguồn persistent cho process tương lai; giá trị trong **Process** mới là thứ shell đang dùng. `set` hoặc `$env:` thay process hiện tại, còn `setx` và API User/Machine thay nguồn cấu hình lâu dài theo cơ chế riêng. Khi hai terminal khác nhau, hãy **so Process → User/Machine → parent/launcher → startup profile/AutoRun → PATH và command lookup → runtime thật**, rồi mới sửa đúng lớp và xác nhận kết quả. Không tăng quyền, viết lại toàn PATH hoặc restart service chỉ để che lấp một khác biệt chưa được giải thích.
