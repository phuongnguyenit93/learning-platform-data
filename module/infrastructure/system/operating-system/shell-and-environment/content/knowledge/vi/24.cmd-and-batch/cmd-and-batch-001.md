# Phiên cmd.exe và cách dùng chế độ chạy lệnh

Bạn mở **Command Prompt** trên Windows, gõ `cmd /C "echo hello"` thì chương trình in `hello` rồi quay về cửa sổ ban đầu. Nhưng `cmd /K "echo hello"` lại để bạn ở một phiên CMD mới; `cmd /D /C ...` bỏ qua cơ chế AutoRun khi tạo phiên; một file `.bat` có thể thực thi hàng chục lệnh mà không cần người dùng gõ từng dòng. Những khác biệt này không phải chi tiết giao diện: chúng quyết định **process nào chạy lệnh, phiên nào còn tồn tại, biến môi trường nằm trong phạm vi nào và lỗi được truyền ra sao**.

Bài thuộc chương **CMD và batch** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Trong phạm vi học môi trường dòng lệnh, đường dẫn, quoting, biến môi trường, luồng I/O, pipeline, mã thoát và tự động hóa, bài này tập trung vào **phiên `cmd.exe` và những chế độ gọi nó để chạy lệnh**. Bạn sẽ thực hành `/C`, `/K`, `/D`, nhận biết các option liên quan, xử lý batch và hiểu lúc nào cần dùng PowerShell thay vì giả định hai shell tương đương.

> **Nguyên tắc:** `cmd.exe` vừa là một chương trình Windows có thể được khởi chạy thành process mới, vừa là một **trình thông dịch lệnh**. Cùng một chuỗi lệnh có thể được gõ trong phiên tương tác, truyền qua `/C`, chạy từ `.bat`/`.cmd` hoặc gọi bởi chương trình khác. **Nguồn gọi, quoting, environment và cách thoát** quyết định kết quả.

## 1. CMD, console và Windows Terminal không phải một khái niệm

Trong môi trường Windows:

| Thành phần | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **`cmd.exe`** | Shell/command interpreter của Windows: phân tích `&`, `|`, `%VAR%` và thực thi lệnh nội bộ | `dir`, `set`, `echo`, `if`, `for` |
| **Command Prompt** | Tên thường dùng cho trải nghiệm gõ lệnh của CMD | Cửa sổ mở `cmd.exe` |
| **Windows Terminal** | Terminal emulator quản lý tab/pane, rendering, profile | Một tab CMD, một tab PowerShell |
| **Conhost/console infrastructure** | Hạ tầng console mà ứng dụng dòng lệnh dùng | I/O console của chương trình Windows |
| **PowerShell** | Shell khác, có parser, cmdlet, pipeline đối tượng, profile riêng | `Get-ChildItem`, `$env:PATH` |
| **Batch file** | File văn bản chứa các lệnh cho CMD xử lý theo quy tắc batch | `build.cmd`, `deploy.bat` |

Windows Terminal **không tự hiểu** `%PATH%`, `IF ERRORLEVEL` hoặc `CALL` như CMD. Nó mở một profile rồi process shell bên trong thực thi. Hai tab trông giống nhau có thể đang chạy `cmd.exe`, `powershell.exe`, `pwsh.exe`, WSL hoặc chương trình khác.

### 1.1. Nhận diện phiên hiện tại

Trong CMD:

```bat
ver
echo COMSPEC=%COMSPEC%
echo CD=%CD%
```

`ver` cho biết thông tin phiên bản hệ thống theo CMD. `%COMSPEC%` thường trỏ tới command interpreter được cấu hình, nhưng là biến môi trường **có thể sửa**; nó không phải phép chứng thực process đang hiển thị. `%CD%` là đường dẫn hiện hành khi command extensions hỗ trợ giá trị động này.

Nếu bạn gõ `$env:PATH` vào CMD, nó **không** có ý nghĩa như trong PowerShell. Nếu gõ `echo %PATH%` vào PowerShell, `%PATH%` cũng không tự được parser PowerShell mở rộng theo cách CMD. Muốn so sánh, chạy từng cú pháp trong **đúng shell**.

### 1.2. “Phiên CMD” có những lớp trạng thái nào?

Một process CMD có:

- Environment của process, ví dụ `PATH`, `TEMP` và `APP_ENV`;
- Current working directory và current drive theo cơ chế Windows/CMD;
- Trạng thái command extensions và delayed expansion;
- Kết quả/exit status của các lệnh vừa chạy;
- Những thay đổi của `set`, `cd`, `pushd`, `setlocal` và batch scripts;
- Kết nối stdin/stdout/stderr với console, file, pipe hoặc parent.

Đóng process CMD làm mất các biến **chỉ thuộc process đó**. Nhưng những file đã ghi, chương trình khác đã được khởi chạy hoặc cấu hình persistent đã sửa **không tự rollback** chỉ vì cửa sổ CMD đóng.

## 2. Ba cách sử dụng phổ biến: phiên đang mở, `/C` và `/K`

Trong cửa sổ CMD tương tác, một lệnh đơn giản:

```bat
echo Hello CMD
```

được xử lý trong **phiên đang mở** và trả prompt khi hoàn tất.

Bạn cũng có thể tạo **một CMD con** từ CMD hiện tại:

```bat
cmd /C "echo Hello from a child"
```

hoặc:

```bat
cmd /K "echo Hello from a nested session"
```

| Cách gọi | Hành vi chính | Khi dùng |
| --- | --- | --- |
| `cmd` | Tạo một phiên CMD mới với input tương tác theo kết nối hiện có | Thử riêng thay đổi environment/command |
| `cmd /C command` | Thực thi command rồi **kết thúc process CMD con** | Automation, một lệnh hoặc chuỗi lệnh |
| `cmd /K command` | Thực thi command rồi **giữ phiên CMD mới hoạt động** | Gỡ lỗi hoặc tiếp tục gõ lệnh |
| `cmd /D /C command` | Bỏ AutoRun trong CMD mới, chạy command rồi thoát | Giảm phụ thuộc startup config |
| `cmd /D /K command` | Bỏ AutoRun, chạy command rồi giữ CMD | Phiên debug ít phụ thuộc AutoRun |

`/C` và `/K` là **tham số của executable `cmd.exe`**. Dùng chúng với Windows CMD; không áp dụng `/K` cho `pwsh` rồi kỳ vọng PowerShell có cùng cú pháp.

### 2.1. Quan sát với `/C`

```bat
echo BEFORE
cmd /D /C "echo INSIDE CHILD"
echo AFTER
```

Thông thường kết quả:

```text
BEFORE
INSIDE CHILD
AFTER
```

CMD con chạy lệnh rồi kết thúc; CMD cha tiếp tục dòng kế tiếp. `/D` trong ví dụ loại AutoRun ra khỏi CMD con để minh họa dễ tái hiện hơn. Một câu lệnh như `cmd /C "echo ..."` không đảm bảo mọi lệnh external được gọi bên trong có side effect bằng không; `echo` chỉ là ví dụ an toàn.

### 2.2. Quan sát với `/K`

```bat
cmd /D /K "echo NESTED CMD STARTED"
```

Sau khi in dòng chào, CMD mới **không tự thoát**; bạn tiếp tục gõ lệnh trong phiên con. Để quay về parent CMD:

```bat
exit
```

Nếu parent là PowerShell, `exit` của CMD con chỉ kết thúc **CMD con**, trả quyền điều khiển cho PowerShell cha. Đừng dùng `cmd /K` trong một job CI không có cơ chế cung cấp input/thoát rõ, vì job có thể **chờ vô hạn**.

### 2.3. `/K` không nhất thiết mở cửa sổ đồ họa mới

Nếu bạn chạy `cmd /K` từ terminal hiện tại, CMD con thường dùng **cùng kết nối console/terminal**. `/K` nói về vòng đời interpreter, **không phải lệnh bắt Windows mở window riêng**. Chức năng mở tab/window riêng thuộc launcher hoặc công cụ như `start` và Windows Terminal profile.

## 3. Process cha và child: thay environment ở đâu?

Giả sử cửa sổ CMD cha chạy:

```bat
set "DEMO_LEVEL=parent"
echo Parent=%DEMO_LEVEL%
cmd /D /C "set DEMO_LEVEL"
```

Child thường nhận `DEMO_LEVEL=parent` thông qua bản sao environment tại lúc tạo. Nhưng nếu child tự thay biến, parent không tự đổi:

```bat
set "DEMO_LEVEL=parent"
cmd /D /C "set DEMO_LEVEL=child & set DEMO_LEVEL"
echo Parent after child=%DEMO_LEVEL%
```

CMD con thường in `DEMO_LEVEL=child`, còn CMD cha in `parent`.

**Vì sao dùng `set DEMO_LEVEL` thay `echo %DEMO_LEVEL%` ở vế sau?** Khi CMD xử lý một dòng chứa nhiều command, `%VAR%` có thể được mở rộng **trước khi lệnh `set` trên cùng dòng chạy**. Dùng `set DEMO_LEVEL` để đọc trạng thái lúc thực thi giúp tránh diễn giải sai bài thử.

### 3.1. Biến Process không phải User/Machine persistent

- `set "DEMO_LEVEL=parent"`: đổi environment của **CMD hiện tại**, và thường child tạo sau kế thừa.
- `setx DEMO_LEVEL value`: ghi persistent environment theo cơ chế `setx`, **không** cập nhật ngay CMD hiện tại.
- Thay User/Machine environment trong Windows Settings/Registry: ảnh hưởng nguồn cấu hình cho các process/phiên thích hợp **về sau**, không biến mọi process cũ thành cùng giá trị.

Không dùng `setx PATH ...` để “sửa nhanh” một CMD con đang thiếu tool. Nó có thể ghi đè/truncate/nhân đôi PATH persistent và vẫn không cập nhật process hiện tại.

### 3.2. CMD con kế thừa trạng thái nào?

Child thông thường kế thừa environment (trừ khi launcher cung cấp block khác), nhưng **không phải mọi trạng thái của parent đều được truyền qua cùng một cơ chế**. Ví dụ các cấu hình console, current directory, drive mappings, code page và command processor options có thể phụ thuộc API tạo process, session, platform và launcher.

**Không giả định** mở tab mới của Windows Terminal từ cùng cửa sổ CMD A sẽ kế thừa những thay đổi `set` của A: tab có thể do **Windows Terminal app** làm parent, không phải CMD A.

## 4. `/C`: chạy lệnh rồi trả mã thoát cho caller

`cmd /C` thích hợp khi caller chỉ cần thực thi một command và biết kết quả. Trong CMD:

```bat
cmd /D /C "echo Task completed"
echo Last command status=%ERRORLEVEL%
```

Sau lệnh `echo` thành công, `%ERRORLEVEL%` thường biểu thị trạng thái được duy trì bởi command interpreter. Nếu cần demo mã khác 0 **xác định**, dùng builtin `exit /B` trong CMD con:

```bat
cmd /D /C "exit /B 7"
echo Child status=%ERRORLEVEL%
```

Với cú pháp trên, CMD con thường trả status `7` và CMD cha vẫn còn hoạt động. `/C` không có nghĩa status luôn `0`: kết quả có thể phản ánh việc command nội bộ hoặc chương trình được gọi thất bại.

### 4.1. Khi PowerShell gọi CMD

Trong PowerShell:

```powershell
cmd.exe /D /C 'exit /B 7'
$LASTEXITCODE
```

`$LASTEXITCODE` thường ghi mã hoàn tất của **native executable `cmd.exe`** mà PowerShell vừa gọi. Khác với `$?` của PowerShell (trạng thái Boolean thành công/thất bại gần nhất theo ngữ nghĩa PowerShell), không nên trộn hai biến hoặc đọc `$LASTEXITCODE` sau khi một command native khác đã chạy.

### 4.2. Đừng nhầm mã của shell wrapper với mã nghiệp vụ

Nếu command bên trong `cmd /C` tự nuốt lỗi, in “success” nhưng không trả status phù hợp, caller cũng không thể suy kết quả nghiệp vụ từ một dòng text. Thiết kế batch nên truyền mã lỗi theo hợp đồng:

```bat
@echo off
rem minh họa một file batch trả lỗi đầu vào
echo ERROR: invalid input 1>&2
exit /B 2
```

`exit /B` trong batch kết thúc batch hiện tại theo quy tắc CMD và trả mã cho caller. Khi dùng `exit` **không có `/B`**, bạn có thể kết thúc **toàn bộ phiên CMD**, kể cả khi batch được gọi từ cửa sổ cần giữ lại.

## 5. `/K`: giữ môi trường để gỡ lỗi sau khi thực thi

`cmd /K` hữu ích khi bạn cần chạy một bước khởi tạo rồi tự kiểm tra:

```bat
cmd /D /K "set DEMO_STAGE=debug & echo Debug CMD ready"
```

Trong phiên mới, thử:

```bat
echo DEMO_STAGE=%DEMO_STAGE%
cd
set DEMO_STAGE
```

Và sau đó `exit` để trở về parent.

### 5.1. Vì sao `/K` có thể gây sự cố automation?

- Process không tự thoát sau command.
- Worker có thể vẫn chờ input từ console/pipe.
- Một parent chờ child exit có thể chờ vô hạn.
- Các biến và working directory còn sống chỉ vì phiên chưa kết thúc.
- Nếu script gửi secret qua command line rồi giữ `/K`, cửa sổ có thể để lộ trạng thái không cần thiết.

**Quy tắc:** Dùng `/C` cho job **chạy xong là kết thúc**. Chỉ dùng `/K` trong quy trình **gỡ lỗi tương tác có người quản lý phiên** hoặc có hợp đồng thoát rõ ràng.

### 5.2. Khi đang ở nested CMD và muốn biết mình ở đâu

Một câu `cmd /K` lồng nhiều lần có thể làm người dùng nghĩ `exit` đã đóng terminal, trong khi thực ra nó chỉ quay về CMD cha. Hãy dùng chuỗi ghi chú/nhãn dễ nhận diện trong môi trường demo và thoát từng mức; đừng tự động `exit` nhiều lần trên terminal chứa công việc chưa lưu.

## 6. `/D`: bỏ cơ chế AutoRun của Command Processor

Trên Windows, CMD có thể tự thực thi **AutoRun commands** được cấu hình cho Command Processor trong Registry khi `cmd.exe` khởi động theo điều kiện áp dụng. Các lệnh này có thể:

- Đặt biến môi trường hoặc thay `PATH`;
- Đổi current directory;
- In banner hoặc thông báo vào stdout;
- Chạy plugin/script cá nhân;
- Gây trễ nếu kết nối network hoặc chờ input;
- Làm lệnh remote/CI nhận output ngoài dự kiến.

`cmd /D` yêu cầu **tắt xử lý AutoRun cho CMD instance mới**:

```bat
cmd /D /C "echo AutoRun disabled for this child"
```

Lưu ý: `/D` không có nghĩa environment hoàn toàn sạch. CMD vẫn có thể **kế thừa** biến mà parent đã sửa trước đó; nó chỉ bỏ một cơ chế khởi động của chính Command Processor.

### 6.1. So sánh có và không có `/D`

Ví dụ đọc-only trong CMD:

```bat
cmd /C "echo normal child"
cmd /D /C "echo child without AutoRun"
```

Nếu hai lần có banner, directory hoặc biến khác nhau, AutoRun là một giả thuyết đáng kiểm tra. Nhưng **chưa đủ** để kết luận nguyên nhân duy nhất: launcher, script được gọi hoặc môi trường từ parent cũng có thể thay kết quả.

### 6.2. Xem cấu hình AutoRun mà không sửa Registry

Nếu được phép đọc Windows Registry, những giá trị AutoRun liên quan thường nằm dưới:

```bat
reg query "HKCU\Software\Microsoft\Command Processor" /v AutoRun
reg query "HKLM\Software\Microsoft\Command Processor" /v AutoRun
```

Nếu key/value không tồn tại hoặc không có quyền, lệnh có thể trả lỗi; đó không tự chứng minh CMD hoạt động sai. **Không dùng `reg add` hoặc `reg delete`** trong bước chẩn đoán ban đầu.

### 6.3. Vì sao `/D` hữu ích cho script nhưng không phải sandbox?

`/D` giúp giảm tác động của AutoRun vào CMD con, đặc biệt khi muốn xử lý dữ liệu máy đọc mà không có banner. Nó **không**:

- Xóa `PATH` và các biến inherited;
- Vô hiệu hóa toàn bộ executable không tin cậy có trong PATH;
- Cấm command được chạy ghi file hoặc truy cập network;
- Tự tách quyền khỏi tài khoản Windows;
- Loại bỏ logic của file batch được `/C` gọi;
- Bảo vệ khỏi việc tool đã bị thay trên filesystem.

Hãy dùng `/D` như một **biện pháp giảm phụ thuộc startup**, không thay thế kiểm soát executable, quyền và input.

## 7. Các switch thường gặp của `cmd.exe`

Bạn có thể xem trợ giúp trên đúng phiên Windows:

```bat
cmd /?
```

Các option thông dụng:

| Switch | Tác dụng chính | Lưu ý |
| --- | --- | --- |
| `/C` | Chạy command rồi thoát | Thích hợp automation |
| `/K` | Chạy command rồi giữ phiên | Có thể khiến CI chờ |
| `/D` | Vô hiệu AutoRun cho CMD mới | Không xóa environment inherited |
| `/S` | Điều chỉnh quy tắc xử lý dấu quote quanh command string với `/C`/`/K` | Dễ nhầm khi có nested quoting |
| `/Q` | Tắt echo command trong phiên mới | Không tự ẩn stdout của chương trình |
| `/E:ON` / `/E:OFF` | Bật/tắt **command extensions** theo cơ chế CMD | Ảnh hưởng một số builtin |
| `/V:ON` / `/V:OFF` | Bật/tắt **delayed environment variable expansion** | `!VAR!`, chú ý dữ liệu chứa `!` |
| `/F:ON` / `/F:OFF` | Điều khiển completion tên file/thư mục trong console | Thường liên quan trải nghiệm nhập |
| `/A` / `/U` | Chọn dạng output lệnh nội bộ vào pipe/file theo cơ chế CMD | Có thể tác động encoding; không áp cho mọi external executable |

**Không phải option nào cũng liên quan chế độ “chạy một lệnh”.** Với bài này, `/C`, `/K` và `/D` là trục chính; những option khác giải thích vì sao parser/output/phiên có thể không giống nhau.

### 7.1. Command extensions: `/E:ON` không phải bật mọi tính năng PowerShell

```bat
cmd /D /E:ON /C "echo Command extensions enabled"
```

Command extensions ảnh hưởng hành vi của một số builtin như `IF`, `FOR`, `SET`, `CD`, theo tài liệu của phiên CMD đang dùng. Nó không biến CMD thành Bash, không tạo cmdlet PowerShell và không thêm `$env:VAR`.

Trong nhiều bản Windows hiện đại extensions mặc định bật, nhưng có thể bị thay bởi switch hoặc cấu hình. Nếu batch yêu cầu một tính năng extensions, hãy **chọn/kiểm chứng môi trường mục tiêu** thay vì chỉ kiểm thử trên máy người viết.

### 7.2. Delayed expansion: `/V:ON` và `!VAR!`

```bat
cmd /D /V:ON /C "set DEMO_FLAG=ready & echo !DEMO_FLAG!"
```

Nếu không có lớp parser khác làm biến đổi chuỗi, CMD con sẽ đọc `!DEMO_FLAG!` theo **delayed expansion** và thường in `ready`. Dùng dòng lệnh này trong **CMD**; khi gọi từ PowerShell, quoting/argument passing của PowerShell cũng là một lớp cần xét.

Bật `/V:ON` không phải phép “sửa mọi biến mở rộng sai”: nó làm các dấu `!` trong nội dung đầu vào có thể được xử lý đặc biệt. Với filename hoặc dữ liệu người dùng chứa `!`, phải chọn chiến lược an toàn theo ngữ cảnh.

### 7.3. `/Q` không tắt output ứng dụng

```bat
cmd /D /Q /C "echo Visible output"
```

`/Q` ảnh hưởng chế độ **command echo**, không biến lệnh `echo` của bạn thành im lặng. Output của command vẫn có thể hiện trên stdout; muốn không in dữ liệu, hãy thay logic chương trình hoặc redirect đúng luồng.

### 7.4. `/A`, `/U` và output encoding

```bat
rem Ví dụ minh họa, có thể tạo file nếu thực thi:
rem cmd /D /U /C "echo Hello" > output.txt
```

`/U` chọn dạng Unicode theo cơ chế output của **internal commands** khi được redirect sang pipe/file, thường được mô tả là UTF-16 little-endian trong hệ Windows; `/A` chọn dạng ANSI tương ứng. Các lệnh external và môi trường code page có thể vận hành khác.

Đừng cho rằng chỉ thêm `/U` sẽ khiến mọi executable con xuất UTF-8 hoặc tự sửa tất cả lỗi encoding của batch. Để dùng JSON/CSV hoặc protocol với encoding xác định, hãy kiểm tra encoding của **chương trình tạo dữ liệu** và downstream parser.

## 8. Quote của `cmd /C`: có ít nhất hai lần phân tích

Một chuỗi như:

```bat
cmd /D /C "echo one & echo two"
```

được shell **cha** đọc trước, sau đó CMD con nhận command string để phân tích. Cùng ký tự `"`, `&`, `^`, `%`, `!`, `|`, `<`, `>` và ngoặc đơn có thể mang ý nghĩa khác tùy **nó đang được parser nào xử lý**.

### 8.1. `&` và `&&` là hai cơ chế khác

```bat
cmd /D /C "echo first & echo second"
```

`&` nối hai command theo thứ tự mà không đòi command trước thành công.

```bat
cmd /D /C "echo first && echo second"
```

`&&` chỉ thực hiện phía sau nếu phía trước có status thành công theo quy tắc CMD.

Đối với thất bại:

```bat
cmd /D /C "exit /B 4"
echo Child exit code=%ERRORLEVEL%
```

Để nối lệnh **tùy mã thoát** trong CMD cha, đọc kỹ sự khác biệt giữa `&`, `&&`, `||` và `IF ERRORLEVEL`. Đừng tự đồng nhất với các operator trong PowerShell 5.1 vốn không có cùng tập cú pháp.

### 8.2. `/S` và nested quotes

CMD có những quy tắc đặc biệt khi xử lý dấu quote xung quanh command string đi sau `/C`/`/K`; `/S` ảnh hưởng quy tắc loại bỏ/giữ dấu quote ở lớp đó. Ví dụ thường gặp là **chạy executable có đường dẫn chứa dấu cách**:

```bat
rem CHỈ CÚ PHÁP MINH HỌA; file không nhất thiết tồn tại:
rem cmd /D /C ""C:\Program Files\Example\tool.exe" --version"
```

Lớp quote ngoài cho `cmd /C` và quote bảo vệ đường dẫn executable **không làm cùng một việc**. Trong tình huống nhiều cấp CMD → PowerShell → chương trình, quy tắc quote/escape có thể cần kiểm chứng trên shell thực và version.

**Không dùng `/S` như mẹo phổ quát thay quoting đúng.** Đọc `cmd /?` trên hệ đích và thử với đối số an toàn; khi có thể, hãy gọi executable bằng đường dẫn tường minh qua API process thay vì dựng chuỗi command từ input người dùng.

### 8.3. PowerShell truyền chuỗi lệnh cho CMD

Trong PowerShell:

```powershell
cmd.exe /D /C 'echo first & echo second'
```

Ở đây chuỗi nháy đơn là **token string của PowerShell**, rồi CMD con mới giải thích `&` bên trong. Nếu bỏ quote của PowerShell, `&` có thể được xử lý hoặc báo lỗi bởi parser của PowerShell trước khi CMD nhận chuỗi.

Với Windows PowerShell 5.1 và PowerShell 7, cách truyền **native argument** với embedded quotes có các khác biệt cần thử trong phiên bản thực. Đừng lấy một mẫu nested quoting phức tạp hoạt động ở PowerShell 7 làm bằng chứng nó hoạt động y hệt ở phiên bản cũ.

## 9. Meta-character trong CMD và mục tiêu tự động hóa an toàn

Các ký tự chính:

| Ký tự | Vai trò phổ biến trong CMD | Lưu ý |
| --- | --- | --- |
| `&` | Nối command không phụ thuộc thành công | Input chứa `&` có thể bị biến thành lệnh |
| `&&` | Chạy command tiếp nếu status trước thành công | Cần rõ mã lỗi |
| `||` | Chạy command tiếp nếu status trước thất bại | Không thay error handling có trạng thái rõ |
| `|` | Pipe stdout của command bên trái tới bên phải | Process/stage status cần theo quy tắc CMD |
| `>`, `>>` | Redirect stdout tới file | Có thể ghi đè hoặc nối thêm |
| `2>`, `2>&1` | Redirect stderr và ghép luồng | Thứ tự redirect quan trọng |
| `<` | Redirect stdin từ file | Không phải toán tử nhỏ hơn khi không escape |
| `^` | Escape nhiều ký tự đặc biệt hoặc nối dòng trong CMD | Qua nhiều lớp parser thường phải escape nhiều lần |
| `%NAME%` | Mở rộng environment variable theo quy tắc CMD | Thời điểm mở rộng có thể trước khi lệnh chạy |
| `!NAME!` | Delayed expansion khi bật | Cẩn thận ký tự `!` trong dữ liệu |
| `(`, `)` | Nhóm command và khối điều kiện | Thường tương tác với early expansion |
| `"` | Bao nhóm đối số/đường dẫn trong nhiều tình huống | CMD quoting không đồng nhất với POSIX sh |

### 9.1. Không ghép input chưa tin cậy thành command string

Ví dụ **không an toàn** nếu `userInput` đến từ người dùng:

```powershell
# KHÔNG thực thi mẫu này với input chưa kiểm chứng:
# cmd.exe /C "echo $userInput"
```

Nếu dữ liệu chứa meta-character CMD, nó có thể bị hiểu là cú pháp thay vì văn bản. Kể cả đặt dấu quote bao quanh chưa đủ xử lý mọi phép expansion (`%`, `!`) và các lớp escaping.

Ưu tiên:

- Dùng API tạo process với **executable cụ thể** và cấu trúc argument phù hợp, thay vì dựng lệnh qua `cmd /C`;
- Chỉ dùng CMD nếu thực sự cần builtin hoặc cú pháp batch;
- Phân biệt input dữ liệu với câu lệnh do chương trình tạo;
- Với shell command cần biến động, có phép validate chặt, quyền tối thiểu và kiểm thử ký tự đặc biệt;
- Không dùng `eval`/`Invoke-Expression` hoặc nối chuỗi lệnh tùy ý chỉ để tránh xử lý quoting.

### 9.2. Ví dụ escape literal ampersand

Khi trực tiếp dùng CMD:

```bat
echo A ^& B
```

thường in `A & B` vì `^&` được CMD hiểu là dấu ampersand literal. Nếu câu lệnh bị truyền qua **một CMD cha và một CMD con**, số lớp escape có thể tăng; đừng suy từ một dòng đơn giản sang trường hợp nested quotes mà không kiểm thử.

## 10. Khi nào cần `cmd /C` và khi nào gọi executable trực tiếp?

Nhiều chương trình có thể được khởi chạy **trực tiếp**, không cần lớp CMD:

```powershell
# Trong PowerShell, nếu executable đáng tin đã có trong PATH:
git --version
```

Nhưng một số thao tác là **lệnh nội bộ** của CMD:

```bat
dir
set
if
for
call
```

Những builtin này được CMD phân tích hoặc thực hiện; chúng **không nhất thiết có một `dir.exe` hay `set.exe` độc lập** để một process khác gọi qua API.

### 10.1. So sánh cách chạy

| Mục tiêu | Thường phù hợp | Lý do |
| --- | --- | --- |
| Chạy một chương trình `tool.exe` đáng tin | Gọi executable trực tiếp | Không cần thêm lớp parser CMD |
| Thực hiện `dir` hoặc `set` từ chương trình khác | `cmd.exe /D /C "... "` nếu thật cần CMD | Builtin thuộc CMD |
| Chạy batch script `build.cmd` | CMD hoặc cơ chế Windows liên quan batch | Interpreter phải hiểu batch grammar |
| Gõ thủ công và giữ ngữ cảnh để debug | CMD tương tác hoặc `/K` | Có người chủ động kết thúc |
| Chạy job CI rồi kết thúc | `/C`, dùng exit code | Không treo chờ prompt |
| Chạy hàng loạt chức năng hệ thống có parser riêng | Ưu tiên API của công cụ nếu có | Giảm lỗi escape/code injection |

### 10.2. Không giả định `cmd /C` làm lệnh chạy “giống terminal”

`cmd /C` chỉ tạo CMD con theo option được truyền. Nó có thể khác terminal cá nhân vì:

- AutoRun được bật hoặc tắt;
- Parent cung cấp environment khác;
- Current directory khác;
- User/Windows token khác;
- Không có console/TTY tương tác;
- Code page và encoding khác;
- Parser CMD khác parser PowerShell/Bash;
- PATH giải quyết executable khác.

Đối với automation, hãy đặt môi trường và đường dẫn **tường minh**, không lấy “tôi gõ trên terminal thì được” làm bằng chứng.

## 11. `PATH`, `PATHEXT` và cách CMD tìm chương trình

Khi bạn gõ tên chương trình không có đường dẫn tuyệt đối, CMD có cơ chế tìm command nội bộ hoặc executable dựa trên PATH, current directory và những quy tắc liên quan.

### 11.1. Các giá trị cần kiểm tra

```bat
echo PATH=%PATH%
echo PATHEXT=%PATHEXT%
where.exe git
where.exe python
```

`PATH` thường phân cách các thư mục bằng `;` trên Windows; `PATHEXT` là danh sách phần mở rộng dùng trong một số phép tìm executable khi gõ tên không có extension. `where.exe` là chương trình riêng, có thể trả nonzero nếu không tìm được file.

**Đừng công bố nguyên PATH trên log/ticket công khai** nếu có đường dẫn nội bộ hoặc tên người dùng nhạy cảm. Khi chẩn đoán lỗi thực, chỉ ghi lại các entry được phép.

### 11.2. Command nội bộ không nhất thiết là file trên PATH

```bat
dir
echo Hello
set DEMO_FLAG
```

`dir`, `echo` và `set` là các lệnh được CMD hỗ trợ trực tiếp. Không suy rằng `where.exe dir` phải trả kết quả thì `dir` mới chạy được.

Ngược lại, `git` hoặc `python` có thể nằm ở những directory khác nhau tùy PATH. Một thành công khi gõ tên trần **không chứng minh executable thuộc đúng phiên bản hoặc publisher**.

### 11.3. Current directory và vấn đề an toàn

CMD có quy tắc lookup có thể xét file ở current directory theo cách khác PowerShell. Nếu dự án đặt một executable cùng tên công cụ hệ thống ở thư mục hiện tại, việc gõ tên trần có thể chọn nhầm.

Với job quan trọng:

- Dùng đường dẫn executable cụ thể khi môi trường cho phép;
- Xác minh source/version/trạng thái quyền của chương trình;
- Không thêm thư mục writable bởi người khác vào đầu PATH;
- Không tự thêm dấu `.` vào PATH chỉ để “tiện gõ”;
- Tách quản lý toolchain khỏi profile cá nhân.

### 11.4. `setx` không phải lựa chọn đầu tiên để sửa PATH

```bat
rem KHÔNG chạy ví dụ sau như một cách chữa nhanh:
rem setx PATH "C:\Tools;%PATH%"
```

Lệnh có thể làm mất phần tử, thay thứ tự hoặc ghi giá trị không mong muốn vào persistent PATH. Nó cũng không cập nhật ngay environment của CMD hiện tại. Nếu job cần một tool trong một lần chạy, ưu tiên chỉnh **Process** hoặc cấu hình toolchain của job.

## 12. Directory và ổ đĩa trong phiên CMD

CMD làm việc với các đường dẫn Windows. Một số lệnh cơ bản:

```bat
cd
cd ..
dir
```

`cd` không đối số thường hiển thị current directory. `cd ..` đi lên một cấp theo semantics của CMD; `dir` liệt kê directory.

### 12.1. `cd` và `cd /D`

Trong CMD:

```bat
rem Chỉ minh họa khi thư mục đích có thật:
rem cd "D:\Work\Project"
rem cd /D "D:\Work\Project"
```

`cd` không có `/D` có thể thay current directory **của drive khác** nhưng không chuyển active drive, theo cơ chế CMD có các current directory riêng theo drive. `cd /D` đổi cả current directory và active drive.

Nếu script cần truy cập file ở directory khác, hãy cân nhắc **đường dẫn đầy đủ** thay vì phụ thuộc người dùng đang ở drive nào.

### 12.2. Dùng `pushd`/`popd` cho thao tác tạm thời

```bat
rem Dùng trong batch ở máy có thư mục demo thật:
rem pushd "C:\Work\Demo"
rem dir
rem popd
```

`pushd` đưa directory hiện tại lên stack rồi chuyển; `popd` khôi phục theo stack. Một số hành vi với UNC path còn phụ thuộc command extensions và mapping tạm thời. Batch cần xử lý lỗi của `pushd` và đảm bảo cleanup nếu có nhánh thất bại.

### 12.3. UNC path và thư mục làm việc

Path UNC có dạng:

```text
\\server\share\project
```

CMD có những giới hạn/đặc điểm với UNC làm **current directory**. Một giải pháp thường dùng ở nơi được phép là `pushd` trên UNC theo khả năng CMD, nhưng nó có thể tạo drive mapping tạm; không được phép tự tạo mapping hoặc truy cập share production chỉ để thử ví dụ.

Khi gọi ứng dụng với UNC path, hãy xác minh chương trình có hỗ trợ UNC, quyền truy cập, quoting và cơ chế credential phù hợp.

### 12.4. Directory trong child không kéo parent theo

```bat
echo Parent directory before=%CD%
cmd /D /C "cd"
echo Parent directory after=%CD%
```

Hai giá trị parent thường không đổi khi child chỉ quan sát directory. Nếu child tự `cd`, parent cũng **không tự đổi current directory**. Nhưng batch được thực thi trong **chính CMD process** có thể làm directory của phiên đó thay đổi nếu không tổ chức restoration đúng.

## 13. Batch file `.bat` và `.cmd`: lệnh chạy theo một interpreter

Một file batch là văn bản có command được CMD xử lý. Hai đuôi thường gặp là `.bat` và `.cmd`. Chúng đều dùng cú pháp CMD, nhưng có các khác biệt lịch sử/chi tiết error handling tùy môi trường; đối với mục tiêu cơ bản, cần xác định **interpreter, cách gọi và hợp đồng trả mã lỗi** hơn là chọn đuôi chỉ theo sở thích.

### 13.1. Một batch script tối thiểu

```bat
@echo off
echo Start example
echo Working directory=%CD%
echo End example
```

Nếu nội dung được lưu vào một file `hello.cmd`, trong CMD bạn có thể gọi theo path phù hợp:

```bat
rem Ví dụ khi file thật sự tồn tại:
rem call ".\hello.cmd"
```

`@echo off` thường tắt việc in nguyên dòng lệnh của batch trước khi thực thi; `@` ngăn in chính dòng `echo off`. Nó **không** làm lệnh `echo Start example` im lặng.

### 13.2. Tại sao batch cần `@echo off`?

Mặc định, tùy chế độ echo của CMD, batch có thể in **cả dòng lệnh trước khi chạy**, không chỉ output của nó. Với script xuất CSV/JSON cho chương trình khác, điều này gây nhiễu.

Tuy nhiên, `@echo off` không ngăn output của chương trình và cũng không ẩn secret lỡ in bởi `echo`/tool khác. Không dựa vào nó làm cơ chế bảo mật.

### 13.3. Batch arguments

Một file `report.cmd` có thể đọc positional arguments:

```bat
@echo off
setlocal

echo Script path=%~f0
echo First argument=%~1
echo All arguments=%*

endlocal
```

`%0` liên quan tên/cách gọi batch; `%1` là đối số đầu, `%*` đại diện chuỗi các đối số theo ngữ nghĩa batch. Các modifier như `%~f0` hoặc `%~dp0` là **mở rộng tham số batch**, không phải biến environment thông thường.

**Cảnh báo:** Nếu argument đến từ người dùng hoặc chứa ký tự `&`, `|`, `%`, `!`, ký tự điều khiển hoặc quote, đừng in/ghép chúng vào command string tùy ý. Việc bỏ dấu quote qua `%~1` không tự sanitize dữ liệu.

## 14. `%~dp0`: tìm thư mục chứa batch file

Một script thường được chạy từ directory khác nơi nó được lưu. Trong batch, `%~dp0` là modifier cho parameter `%0`, thường biểu diễn **drive và path của file batch đang chạy**.

```bat
@echo off
setlocal

set "SCRIPT_DIR=%~dp0"
echo Script directory=%SCRIPT_DIR%

rem Chỉ minh họa file đặt cạnh batch:
rem if exist "%SCRIPT_DIR%config\settings.ini" echo Config found

endlocal
```

`%~dp0` thường có dấu `\` cuối cùng khi thư mục được resolve. Nó không tự xác minh file config tồn tại, quyền truy cập hoặc giải quyết mọi trường hợp symlink/path đặc biệt.

### 14.1. `%CD%` không đồng nghĩa `%~dp0`

| Biểu thức | Ý nghĩa |
| --- | --- |
| `%CD%` | Current working directory của CMD theo cơ chế dynamic environment variable |
| `%0` | Đối số đại diện cách batch được gọi |
| `%~f0` | Dạng full path suy ra từ batch parameter `%0` |
| `%~dp0` | Phần drive và directory của batch parameter `%0` |
| `%1` | Argument đầu tiên của batch |
| `%~1` | Argument đầu tiên sau khi loại cặp quote bên ngoài theo modifier |

### 14.2. Tránh dùng `cd /D "%~dp0"` như phản xạ

Một số batch tự:

```bat
rem Có tác động lên directory của CMD:
rem cd /D "%~dp0"
```

Điều này có thể hữu ích khi công cụ bắt buộc chạy từ directory cụ thể, nhưng cũng có thể làm thay relative paths, output location hoặc context của caller. Nếu cần, nêu rõ tác động và dùng `pushd`/`popd` với xử lý lỗi; nhiều trường hợp chỉ cần **đường dẫn dữ liệu đầy đủ** từ `%~dp0`.

## 15. `CALL`: quay lại batch cha và gọi subroutine

Trong CMD, một file batch có thể gọi batch khác. Nhưng **gọi một batch từ batch mà không dùng `CALL`** có thể chuyển quyền điều khiển sang batch thứ hai mà **không trở về** dòng tiếp theo của batch thứ nhất.

### 15.1. Mô hình file mẹ và file con

Giả sử `parent.cmd`:

```bat
@echo off
echo Parent before

call ".\child.cmd"

echo Parent after
exit /B 0
```

và `child.cmd`:

```bat
@echo off
echo Child running
exit /B 0
```

Khi hai file thực sự nằm trong directory phù hợp, parent có thể in lần lượt:

```text
Parent before
Child running
Parent after
```

`CALL` làm điều quan trọng: sau khi `child.cmd` kết thúc, CMD tiếp tục xử lý batch cha. Nếu trong `parent.cmd` bạn viết đơn giản `".\child.cmd"` mà không `call`, hành vi batch chaining khác và `Parent after` có thể **không chạy**.

### 15.2. Khi đã gọi child bằng `cmd /C` thì sao?

```bat
@echo off
echo Parent before

cmd /D /C "call .\child.cmd"

echo Parent after
```

Ở đây parent chờ một **process CMD con** được tạo bởi `cmd /C`, rồi tiếp tục. Dùng một CMD con khác với `CALL` trong **cùng CMD process**:

| Cách gọi | Process và environment | Khả năng quay về parent |
| --- | --- | --- |
| `call ".\child.cmd"` | Thường chạy trong cùng CMD interpreter context | Trở về batch caller sau khi child batch hoàn tất |
| `".\child.cmd"` từ batch khác, không `call` | Chuyển xử lý batch theo quy tắc CMD | Không bảo đảm dòng tiếp theo của parent chạy |
| `cmd /D /C "call .\child.cmd"` | CMD process con, environment riêng | Process con thoát rồi parent tiếp tục |
| `start ...` | Launcher tạo process riêng theo option | Không mặc định đợi như `CALL` |

### 15.3. `CALL` còn được dùng với nhãn trong một file batch

Với command extensions phù hợp:

```bat
@echo off
setlocal EnableExtensions

echo Main begins
call :SayHello
echo Main resumes
exit /B 0

:SayHello
echo Hello from subroutine
exit /B 0
```

`CALL :SayHello` gọi một nhãn như subroutine trong **cùng batch**; `EXIT /B` trả về caller hoặc rời batch tùy ngữ cảnh. Nếu dùng `goto :eof` như điểm trở về, phải hiểu command extensions và ngữ nghĩa batch đang chạy.

### 15.4. Không dùng `CALL` để xử lý input chưa tin cậy

`CALL` có thể làm xảy ra **lượt mở rộng biến và phân tích bổ sung** trong một số trường hợp. Với argument chứa `%`, `^`, `!` hay các meta-character, việc “thêm `call` cho chạy được” có thể biến text thành command ngoài ý muốn. Dùng `CALL` cho **control flow batch có cấu trúc**, không làm công cụ tự động escape chuỗi người dùng.

## 16. `EXIT` và `EXIT /B`: hai cấp kết thúc khác nhau

Trong CMD:

```bat
exit
```

thường kết thúc **CMD process hiện tại**. Nếu người dùng gõ `exit` trong CMD do Windows Terminal quản lý, shell CMD kết thúc và tab có thể đóng hoặc hiển thị kết quả theo cài đặt Terminal.

Trong batch:

```bat
exit /B 5
```

thường kết thúc batch/subroutine hiện tại với mã `5` mà không nhất thiết đóng **toàn bộ CMD tương tác** đang gọi nó.

### 16.1. Phân biệt ba tình huống

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Người dùng gõ `exit` trong CMD tương tác | Kết thúc process CMD hiện tại |
| Batch chạy `exit /B N` | Rời batch hoặc subroutine, truyền mã N theo ngữ cảnh |
| `cmd /D /C "exit /B N"` | CMD con thoát với mã N, parent còn sống |
| `cmd /D /K "exit"` | CMD con có thể kết thúc ngay; `/K` không ngăn lệnh `exit` tự kết thúc phiên |
| Batch chạy `exit` không `/B` | Có thể kết thúc hẳn CMD interpreter, ảnh hưởng caller |

### 16.2. Mẫu trả status theo hợp đồng

```bat
@echo off
setlocal

if "%~1"=="" (
    echo ERROR: missing argument 1>&2
    exit /B 2
)

echo Argument was provided
exit /B 0
```

Giả sử được lưu trong `check.cmd`, khi caller dùng `cmd /D /C "call check.cmd"`, code trả về có thể được dùng để quyết định bước tiếp theo. Nếu `%~1` chứa dữ liệu đặc biệt, cần thêm thiết kế validate/quote an toàn; ví dụ chỉ minh họa **phân nhánh và mã thoát**.

### 16.3. `EXIT /B` không phải dừng Windows Service hay process bất kỳ

Nó là cơ chế **control flow của CMD/batch**, không phải yêu cầu gửi tín hiệu như `kill` trên Unix và không thay `Stop-Process` hoặc Service Control Manager. Đừng lấy cú pháp batch rồi áp vào PowerShell script và mong chúng cùng lifecycle.

## 17. `SETLOCAL`/`ENDLOCAL`: giới hạn thay đổi môi trường trong batch

Một batch có thể đặt những biến tạm cần thiết mà không muốn để lại chúng trong CMD caller:

```bat
@echo off
setlocal

set "DEMO_MODE=inside-batch"
echo Inside=%DEMO_MODE%

endlocal
```

`SETLOCAL` tạo một phạm vi cục bộ cho các thay đổi environment theo quy tắc CMD; `ENDLOCAL` kết thúc phạm vi đó. Mẫu giúp batch ít làm nhiễm environment của phiên gọi.

### 17.1. `SETLOCAL` không rollback mọi side effect

Nó không tự:

- Xóa file mà batch đã tạo;
- Hoàn tác lệnh mạng hoặc request API;
- Dừng process con đã được khởi chạy;
- Rollback Registry User/Machine đã bị thay bằng công cụ khác;
- Khôi phục mọi trạng thái UI/console của ứng dụng.

Vì vậy, `SETLOCAL` không phải sandbox. Đặt một thay đổi trong batch dưới `SETLOCAL` chỉ bảo vệ **một phần trạng thái môi trường**, không biến lệnh có tác động thành vô hại.

### 17.2. Bật extensions/delayed expansion trong phạm vi batch

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "DEMO_VALUE=safe"
echo Value=%DEMO_VALUE%

endlocal
```

`EnableExtensions` bật command extensions phù hợp; `DisableDelayedExpansion` có thể giúp tránh xử lý ký tự `!` trong dữ liệu khi không cần delayed expansion. Nếu cần `!VAR!` trong block, hãy bật delayed expansion theo **đoạn code thật sự cần**, đồng thời xác định cách dữ liệu có `!` được bảo toàn.

### 17.3. Scope của batch khác Process con

Hai mẫu có thể đều giúp không làm thay CMD cha, nhưng theo cơ chế khác:

- `SETLOCAL`: thay environment trong phạm vi batch của **CMD interpreter hiện tại** và khôi phục khi phạm vi kết thúc.
- `cmd /D /C batch.cmd`: tạo **process CMD mới**, có environment riêng từ đầu.

Chọn cơ chế theo mục tiêu: nếu script chỉ cần **quay về batch cha**, `CALL` và `SETLOCAL` thường phù hợp; nếu caller muốn cách ly hẳn process CMD và lấy exit code, `/C` thường rõ hơn.

## 18. `ERRORLEVEL`: mã trạng thái chứ không chỉ text trên màn hình

Trên CMD, nhiều command đặt một mã trạng thái được kiểm tra bằng `IF ERRORLEVEL` hoặc giá trị động `%ERRORLEVEL%` trong môi trường có command extensions.

Ví dụ an toàn:

```bat
cmd /D /C "exit /B 7"
echo Status=%ERRORLEVEL%
```

**Đọc ngay** sau command liên quan; chạy thêm một command có thể thay đổi trạng thái. Đừng coi dòng `echo ERROR` là báo lỗi thành công nếu batch vẫn trả `0` cho caller.

### 18.1. `IF ERRORLEVEL N` không phải so sánh bằng N

Một mẫu batch:

```bat
@echo off
where.exe git >nul 2>nul

if errorlevel 1 (
    echo ERROR: git not found 1>&2
    exit /B 127
)

echo git is available
exit /B 0
```

`IF ERRORLEVEL 1` kiểm tra **status lớn hơn hoặc bằng 1** theo semantics CMD, không phải bằng chính xác `1`. Trong ví dụ, mọi status dương thường được coi là không tìm được hoặc kiểm tra thất bại; code thật có thể cần phân loại lỗi chi tiết hơn.

### 18.2. Kiểm tra trạng thái đúng thời điểm trong batch block

```bat
@echo off
setlocal EnableDelayedExpansion

(
    cmd /D /C "exit /B 7"
    echo Status inside block=!ERRORLEVEL!
)

endlocal
```

Khi delayed expansion bật, `!ERRORLEVEL!` được đọc gần thời điểm chạy command hơn trong khối. Nếu dùng `%ERRORLEVEL%` trong **cả block có ngoặc**, nó có thể đã được mở rộng khi parse block trước khi lệnh `cmd /C` chạy.

### 18.3. Không định nghĩa environment variable tên `ERRORLEVEL` tùy tiện

Với command extensions, `%ERRORLEVEL%` thường là một **dynamic pseudo-variable** nếu không có environment variable thật cùng tên. Nếu bạn đặt `set ERRORLEVEL=...`, cơ chế expansion của `%ERRORLEVEL%` có thể bị che bởi biến environment ấy.

Không coi một chuỗi in ra bởi `echo %ERRORLEVEL%` là chứng cứ tuyệt đối khi environment đã bị thay không kiểm soát. Với batch cần kiểm soát lỗi, dùng `IF ERRORLEVEL` và thiết kế status truyền tới parent rõ ràng.

## 19. Nối lệnh theo status: `&`, `&&`, `||`

| Operator CMD | Khi nào command sau chạy? | Tình huống |
| --- | --- | --- |
| `&` | Theo thứ tự, bất kể command trước thành công | Hai thao tác độc lập |
| `&&` | Khi command trước có status thành công | Chỉ bước sau nếu bước trước xong |
| `||` | Khi command trước thất bại theo rule của CMD | Fallback hoặc thông báo lỗi |

Ví dụ:

```bat
cmd /D /C "echo first & echo second"
cmd /D /C "echo first && echo second"
```

Với lỗi chủ động:

```bat
cmd /D /C "exit /B 7"
if errorlevel 1 echo Child failed
```

Để xử lý lỗi trong **batch lớn**, không chỉ dựa vào một chuỗi `&&`/`||` phức tạp. Khi có nhiều bước, hãy lưu trạng thái và sử dụng `IF`, label hoặc subroutine rõ ràng để tránh nuốt lỗi.

### 19.1. Không áp cú pháp Bash hoặc PowerShell vào CMD

- Bash có `$?` và `set -o pipefail`.
- PowerShell có `$?` dạng Boolean, `$LASTEXITCODE` cho native commands.
- CMD có `ERRORLEVEL`, `IF ERRORLEVEL` và lệnh nối theo parser CMD.

Từ cùng một exit code gốc, cả ba shell có thể **diễn giải và truyền kết quả** khác nhau nếu bạn lồng nhiều cấp. Hãy chỉ định đúng interpreter và kiểm tra trên runtime thật.

## 20. Luồng I/O khi gọi `cmd /C`

Mỗi process CMD có stdin, stdout và stderr. Trong cửa sổ tương tác, chúng thường kết nối với console; khi CMD được gọi bởi CI, một chương trình khác hoặc qua pipe, các file descriptor có thể trỏ tới file/pipe thay vì màn hình.

### 20.1. Stdout và stderr không phải một luồng

```bat
cmd /D /C "echo stdout message & echo stderr message 1>&2"
```

`echo stdout message` thường ghi stdout, còn `1>&2` chuyển output stdout của lệnh `echo stderr message` sang stderr. Người dùng có thể nhìn cả hai dòng trên cùng màn hình, nhưng ở cấp process, caller có thể redirect chúng riêng.

### 20.2. Redirect từ caller sang file

```bat
rem Ví dụ có thể GHI ĐÈ hai file nếu chạy, chỉ dùng trong nơi thử:
rem cmd /D /C "echo OUT & echo ERR 1>&2" > output.txt 2> error.txt
```

`>` ghi/ghi đè stdout vào file; `2>` redirect stderr. `>>` nối thêm vào file hiện có. Chọn file thử trong thư mục có quyền phù hợp, không dùng tên file chứa dữ liệu quan trọng.

### 20.3. Thứ tự redirect quan trọng

```bat
rem Chỉ minh họa, không chạy nếu file có dữ liệu thật:
rem some.exe > output.log 2>&1
rem some.exe 2>&1 > output.log
```

Ở mẫu đầu, stdout đi vào file, stderr được chuyển tới **đích stdout hiện tại** (file). Ở mẫu sau, stderr được nối với stdout **trước khi stdout được đổi sang file**, nên có thể vẫn đi tới console/pipe cũ. Không xem hai dòng tương đương.

### 20.4. `NUL`: chỉ dùng khi thật sự muốn bỏ output

```bat
where.exe git >nul 2>nul
if errorlevel 1 echo Git unavailable or lookup failed
```

`NUL` là thiết bị đặc biệt dùng để loại bỏ dữ liệu output theo cơ chế Windows. Trong script, pattern này thích hợp khi chỉ quan tâm **mã lỗi** của phép tìm command.

**Đừng dùng `2>nul` để giấu lỗi khi đang chẩn đoán.** Khi điều tra, chạy lại lệnh với stderr hiển thị hoặc ghi vào log được phép.

## 21. Pipeline `|` trong CMD và giới hạn truyền mã lỗi

```bat
cmd /D /C "echo ready | findstr /C:ready"
```

Output của `echo ready` được truyền sang stdin của `findstr` qua pipeline. Hai phần có thể chạy ở các command processors/process khác nhau theo cơ chế của CMD, đặc biệt khi lệnh nội bộ xuất hiện trên các phía của pipe.

### 21.1. Đừng kỳ vọng `SET` trong pipeline đổi CMD cha

```bat
rem Ví dụ minh họa; không dùng pipeline để thay biến parent:
rem set DEMO_FLAG=one | findstr /C:one
```

Biến môi trường được thay trong process/pipeline stage không tự truyền ngược vào CMD cha. Nếu script cần lưu trạng thái để bước sau dùng, hãy dùng cú pháp batch thích hợp **ngoài pipeline**, hoặc thiết kế giao thức đầu ra/đầu vào rõ ràng.

### 21.2. CMD không có `pipefail` Bash theo mặc định

Khi một stage trong pipeline lỗi, mã hoàn tất quan sát được ở caller **không đương nhiên tổng hợp mọi lỗi của các stage**. Đừng lấy kết quả pipeline duy nhất làm bằng chứng mọi command đều thành công.

Nếu một quy trình quan trọng phải biết status từng stage, hãy dùng file/pipe trung gian hoặc thiết kế các bước riêng có **mã lỗi được thu và xác minh**. Không sao chép `set -o pipefail` của Bash vào CMD rồi kỳ vọng nó hoạt động.

### 21.3. `FINDSTR` có thể trả nonzero khi không có match

```bat
echo hello | findstr /C:world
echo Status=%ERRORLEVEL%
```

`findstr` thường trả nonzero khi không tìm thấy chuỗi theo quy tắc của công cụ. Điều này có thể là **“không có kết quả” bình thường**, không nhất thiết pipeline bị hỏng. Mục tiêu ứng dụng quyết định liệu “no match” có phải lỗi nghiệp vụ hay không.

## 22. `START` khác `cmd /C` và `cmd /K`

`START` là lệnh nội bộ của CMD dùng để khởi chạy chương trình/command trong môi trường console theo option. Nó thường được dùng khi người vận hành muốn mở **cửa sổ/tiến trình riêng**.

### 22.1. Cú pháp có title

```bat
rem Ví dụ có thể mở một CMD mới khi chạy trên desktop:
rem start "" cmd /D /K "echo New CMD window"
```

Chuỗi `""` là **window title rỗng**. Với `START`, đối số quote đầu tiên có thể được diễn giải như title, không phải executable; quên title placeholder khi program path có dấu cách là nguồn lỗi phổ biến.

### 22.2. `START /WAIT` chờ đối tượng nó khởi chạy

```bat
rem Chỉ minh họa, khởi chạy process thật nếu bỏ "rem":
rem start "" /WAIT cmd /D /C "echo task finished"
```

`/WAIT` yêu cầu `START` chờ chương trình mà nó khởi chạy theo semantics của công cụ và phiên Windows. Điều này khác với `cmd /K` vốn giữ phiên CMD mới, và khác với `CALL` trong cùng batch interpreter.

**Không xem `START /WAIT` là bằng chứng toàn bộ descendant hoặc tác vụ ngoài process đã hoàn tất.** Nếu cần mã lỗi/timeout xác định cho CI, kiểm thử cơ chế start/wait của runner hoặc dùng API process của môi trường.

### 22.3. Vì sao không dùng `START` tùy tiện trong CI?

`START` có thể làm thay process/window behavior và tạo tác vụ chạy nền ngoài vòng đời mong đợi. Nếu runner chỉ chờ batch cha kết thúc, process con còn chạy có thể bị bỏ sót hoặc làm job không ổn định.

Đối với một command tuần tự có exit status rõ, `cmd /D /C` hoặc gọi executable trực tiếp thường thích hợp hơn.

## 23. Gỡ lỗi phiên CMD và batch theo thứ tự

Một bài kiểm tra có thể đi từ môi trường tối thiểu đến command thật:

1. **Nhận diện shell:** CMD hay PowerShell, phiên bản, user?
2. **Xác định cách gọi:** trực tiếp, `/C`, `/K`, `START`, batch hay task runner?
3. **Kiểm tra AutoRun:** có sự khác biệt khi dùng `/D`?
4. **Kiểm tra env:** `PATH`, `PATHEXT` và biến ứng dụng theo đúng process?
5. **Kiểm tra PWD:** current drive và directory có đúng?
6. **Kiểm tra parser:** `%VAR%`, `!VAR!`, quote, caret, ngoặc, `&` có bị diễn giải quá sớm?
7. **Kiểm tra command lookup:** builtin, alias/shim/executable hoặc đường dẫn tuyệt đối?
8. **Kiểm tra I/O:** stdout/stderr đã redirect đúng? Có banner/echo lẫn vào dữ liệu?
9. **Kiểm tra status:** `ERRORLEVEL` có được đọc ngay sau command? `IF ERRORLEVEL N` đúng logic?
10. **Kiểm tra vòng đời:** CMD con đã thoát chưa, có đang giữ `/K` hoặc process nền?
11. **Kiểm tra runtime thật:** automation chạy bởi user/service/runner nào?
12. **Sửa đúng nguồn** rồi tái hiện và ghi bằng chứng.

### 23.1. Lấy trợ giúp từ phiên đích

```bat
cmd /?
help
help call
help setlocal
help exit
help if
```

Các lệnh này thường hiển thị trợ giúp trên Windows có CMD phù hợp. `help` và các trang trợ giúp có thể khác theo hệ và ngôn ngữ. Khi cú pháp switch khác kỳ vọng, kiểm tra tài liệu và `cmd /?` của **máy chạy thực**, không chỉ một ví dụ trên Internet.

### 23.2. Dùng `ECHO ON` có kiểm soát khi debug batch

```bat
@echo off
echo Starting demo
echo on
echo Visible command tracing for the next command
@echo off
echo Done
```

Khi echo bật, CMD có thể in các lệnh được xử lý, hữu ích cho debug. Nhưng chúng có thể chứa giá trị đã mở rộng từ environment và lộ secret/đường dẫn. **Không bật command echo dài hạn trong CI chứa credential**.

### 23.3. Không debug bằng cách bỏ toàn bộ quoting

Nếu script chỉ lỗi với path `C:\Program Files\...`, việc bỏ quote để “cho dễ nhìn” sẽ tạo thêm lỗi. Hãy giảm ví dụ còn một **executable cố định và argument an toàn**, phân biệt các lớp parser, kiểm tra trạng thái/đường dẫn ở đúng step.

## 24. CMD được gọi từ PowerShell, IDE hoặc một ứng dụng khác

Một command string có thể bị phân tích **hai lần**: trước bởi shell/launcher đang gọi, sau bởi CMD con. Điều này làm những ví dụ đơn giản dễ hoạt động, nhưng quoting nhiều tầng có thể rất khác nhau giữa phiên bản PowerShell và môi trường chạy.

### 24.1. PowerShell gọi một lệnh nội bộ của CMD

```powershell
cmd.exe /D /C 'echo hello from cmd'
$LASTEXITCODE
```

PowerShell truyền chuỗi `echo hello from cmd` đến native `cmd.exe`. CMD phân tích `echo` và thoát; `$LASTEXITCODE` thường cho biết exit code của `cmd.exe`.

Đừng sử dụng `$?` của PowerShell như số nguyên thay thế `%ERRORLEVEL%` của CMD; `$?` là Boolean thành công/thất bại của operation gần nhất theo semantics của PowerShell.

### 24.2. PowerShell không có builtin `dir` giống CMD

Trong PowerShell, `dir` thường là alias của `Get-ChildItem` chứ không phải lệnh nội bộ CMD. Hai lệnh trông giống nhau nhưng:

- Có output/pipe model khác (PowerShell object pipeline so với text streams của CMD);
- Có cách phân tích đối số/quote khác;
- Có cách xử lý lỗi khác;
- Có thể có formatting khác ngay cả khi cùng file list.

Để thực thi **chính builtin CMD**, dùng `cmd.exe /D /C 'dir'` hoặc cơ chế phù hợp; nhưng nếu đang viết script PowerShell, thường nên dùng **cmdlet PowerShell trực tiếp** thay vì mở thêm CMD.

### 24.3. Từ một API process, truyền executable và arguments có cấu trúc

Nếu bạn xây ứng dụng .NET hoặc dùng một job runner, ưu tiên truyền **executable cụ thể** và argument list theo API của runtime thay vì ghép một chuỗi phức tạp vào `cmd /C`. Lớp shell chỉ cần thiết nếu bạn thực sự muốn dùng operator `&`, pipe, redirect hoặc builtin CMD.

**Bảo mật:** Không ghép tên file/branch/đối số người dùng vào `cmd /C "..."` rồi tin một cặp double quotes là đủ ngăn command injection. Có nhiều cấp expansion của CMD và shell cha.

## 25. Dùng `cmd.exe` trong Task Scheduler, service và CI

Các hệ thống tự động hóa thường không có người ngồi chờ prompt. Vì vậy cách gọi phải có **điểm kết thúc xác định**, mã thoát hữu ích và môi trường rõ.

### 25.1. Task Scheduler: Program, Arguments, Start in là ba thông tin khác nhau

Một task minh họa:

```text
Program/script: C:\Windows\System32\cmd.exe
Add arguments:  /D /C ""C:\Tools\Scripts\report.cmd" daily"
Start in:       C:\Tools\Scripts
```

Đây là **cấu hình minh họa**, chưa xác nhận quoting cuối cùng trên mọi phiên Windows. Khi path có khoảng trắng và nhiều lớp quote, nên kiểm thử từ đúng Task Scheduler/launcher. Nếu task cho phép đặt trực tiếp đường dẫn batch và arguments, cũng cần xác định cơ chế launcher thực sự dùng.

Điều quan trọng:

- `Program/script` chỉ interpreter/executable.
- `Arguments` chứa các switch như `/D`, `/C` và command string.
- `Start in` xác định working directory theo cơ chế Task Scheduler; không tự dùng directory của file batch.
- Task chạy bằng account/credential đã cấu hình, không nhất thiết giống user đang mở terminal.
- `/K` có thể khiến task treo; `/C` thường phù hợp hơn với one-shot job.

### 25.2. CI: không cần prompt, cần hợp đồng output và status

Một runner có thể gọi:

```bat
cmd /D /C "call build.cmd"
```

Nếu `build.cmd` trả status khác 0, hệ thống CI nên thu mã đó và phân loại job là lỗi theo chính sách. Đừng thêm `exit /B 0` vào cuối mọi batch chỉ để log “xanh”; bạn có thể xóa bằng chứng công việc thực thất bại.

### 25.3. Không dùng profile người dùng để cung cấp dependency cho service

Một CMD được tạo bởi Windows Service/CI agent có thể dùng **environment block của service**, không phải PATH từ cửa sổ người dùng mới mở. Thay Environment Variables ở User scope hoặc mở CMD thủ công không nhất thiết cập nhật service đang chạy.

Hãy cấu hình executable, PATH, working directory và credential tại **service/runner**, rồi restart qua quy trình được phép và kiểm tra job thật. Không kill service chỉ để kiểm tra một giả thuyết PATH.

### 25.4. Hạn chế chương trình cần input tương tác

Một batch chứa:

```bat
pause
```

có thể thích hợp khi người học chạy thủ công. Nhưng trong CI hoặc Task Scheduler không có input thích hợp, nó có thể chờ hoặc báo lỗi. Với job tự động, thiết kế tham số CLI rõ ràng và kiểm tra thiếu input **trước khi chạy**, thay vì chờ người dùng gõ phím.

## 26. Bảng chẩn đoán nhanh các lỗi `cmd.exe`

| Hiện tượng | Khả năng cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `cmd /K` chạy xong lệnh nhưng CI không hoàn tất | CMD vẫn chờ nhập lệnh | Dùng `/C` cho job một lần |
| `cmd /C` in banner lạ trước JSON | AutoRun hoặc batch startup output | Thử `/D` và kiểm tra stdout |
| CMD con có PATH khác shell cha | Parent launcher/AutoRun/setlocal | Đo environment ngay trong child |
| PowerShell chạy được tên lệnh nhưng CMD báo lỗi | Alias/cmdlet/PATH khác | Gọi đúng executable/builtin |
| `where.exe` không thấy `dir` | `dir` là builtin CMD | Không tìm builtin như external file |
| `tool` giải quyết ra file khác | PATH/PATHEXT/current directory | Xác minh đường dẫn, version, source |
| Quên `/D` khiến hành vi phụ thuộc máy | AutoRun cá nhân | Chọn môi trường được kiểm soát |
| Thêm `/D` rồi vẫn thấy PATH cũ | PATH đã được inherited | Relaunch đúng parent/runner |
| `cmd /C` chứa nested quotes bị lỗi | Hai lớp parser/`/S`/đường dẫn có dấu cách | Giảm ví dụ, thử lệnh đích rõ |
| `echo %VAR%` ra giá trị cũ trong block | Early percent expansion | Delayed expansion hoặc đổi cách tổ chức |
| `!VAR!` làm hỏng tên file chứa `!` | Delayed expansion đang bật | Tắt ở đoạn xử lý dữ liệu hoặc thiết kế escape |
| `CALL` xong batch mẹ không chạy tiếp | Có thể thiếu `CALL` khi gọi batch từ batch | Dùng `CALL` đúng ngữ cảnh |
| Một lệnh `exit` đóng cả console | `exit` không có `/B` | Dùng `exit /B` trong batch cần trả caller |
| Batch đổi biến của người đang gõ CMD | Thiếu `SETLOCAL`, cùng process | Dùng scope batch hoặc CMD con |
| Batch chạy được từ directory này, lỗi nơi khác | Dùng relative path sai | Xem `%CD%`, `%~dp0` và Start in |
| Pipe có output đúng nhưng job thất bại | Stage lỗi hoặc mã pipeline bị che | Thu/check status từng bước |
| Output lẫn cả lệnh và log | Echo mode, banner, stream redirect | `@echo off`, phân tách stdout/stderr |
| Task Scheduler mã thoát không như CMD thủ công | Account/working dir/arguments khác | Tái hiện trên chính task context |
| `start` chạy xong nhưng công việc còn nền | Launcher không đợi descendant | Quản lý lifecycle theo job/process API |
| File batch có Unicode hiển thị sai | Code page/encoding và output mode | Xác nhận encoding từng nguồn và consumer |

### 26.1. Không khắc phục bằng cách tăng quyền bừa bãi

Nếu CMD báo “Access is denied”, đó có thể là ACL, UAC, controlled folder access, path/file được bảo vệ hoặc security policy. Không mặc định “Run as Administrator” là bước sửa chuẩn: quyền cao hơn có thể thay User PATH và credential, làm quá trình chẩn đoán khó hơn.

### 26.2. Không bật echo/đọc toàn environment trên log nhạy cảm

`set` không đối số có thể in toàn bộ biến environment, bao gồm token hoặc mật khẩu do runner cung cấp. Với log hỗ trợ, chỉ đọc **tên biến cụ thể** được phép và mask giá trị nhạy cảm.

### 26.3. Mã trạng thái không thay xác nhận nghiệp vụ

Batch trả `0` chứng minh chương trình theo quy tắc đã trả thành công, **không nhất thiết** chứng minh database commit, queue drain hoặc service restart đúng. Các hậu điều kiện nghiệp vụ phải được kiểm tra ở chính hệ thống liên quan.

## 27. Quy trình thực hành an toàn: từ interactive đến one-shot CMD

Một cách học không sửa persistent PATH, Registry hay service:

1. Mở CMD thử nghiệm dưới tài khoản thường.
2. Chạy `cmd /?` để xem các switch thực tế.
3. Chạy `echo` đơn giản trong CMD đang mở.
4. Chạy `cmd /D /C "echo child"` và quan sát parent còn sống.
5. Chạy `cmd /D /K "echo nested"`, sau đó gõ `exit` quay về parent.
6. Chọn biến demo `DEMO_SESSION`, dùng `set` trong parent và đọc ở child.
7. Thay `DEMO_SESSION` trong child, kiểm tra parent không đổi.
8. Gọi `cmd /D /C "exit /B 7"` rồi đọc `%ERRORLEVEL%` ngay.
9. Thử `&`, `&&` và `||` bằng các lệnh demo không ghi file.
10. So output `cmd /D /C "echo one"` khi được gọi từ PowerShell.
11. Nếu có file batch thử đáng tin, tập `CALL` và `EXIT /B`.
12. Ghi kết luận: **ai tạo CMD con, vì sao nó thoát/không thoát và status được truyền thế nào**.

**Không cần tạo Registry key, Task Scheduler job hay service** để hiểu bản chất các chế độ `cmd.exe`. Nếu muốn thử với file batch, chỉ tạo file demo ở nơi được phép và không nhắm dữ liệu production.

## 28. Bài thực hành có đáp án

**Quy tắc:** Dùng `echo`, `set` với tên `DEMO_*` và CMD con `/D`. Các trường hợp Registry, service hay Task Scheduler chỉ cần phân tích, không thực thi thao tác quản trị.

### Bài A — `/C` giữ phiên con?

```bat
cmd /D /C "echo hello"
```

**Đáp án:** In `hello` rồi CMD con kết thúc; parent tiếp tục.

### Bài B — `/K` khác ở đâu?

```bat
cmd /D /K "echo hello"
```

**Đáp án:** CMD con in `hello` rồi giữ phiên để nhập lệnh. Gõ `exit` trong child để về parent. Không dùng `/K` cho one-shot CI.

### Bài C — `/K` có mở window mới?

**Đáp án:** Không bắt buộc. `/K` chỉ quy định vòng đời CMD; tạo window/tab riêng thuộc launcher hoặc `START`.

### Bài D — `/D` dùng để làm gì?

```bat
cmd /D /C "echo AutoRun bypassed"
```

**Đáp án:** Bỏ AutoRun của Command Processor cho CMD con, **không** xóa environment inherited và không phải sandbox.

### Bài E — Hai tab Windows Terminal khác PATH?

**Đáp án:** Có thể do parent app còn snapshot cũ, profile/AutoRun hoặc account khác. Đọc Process PATH ở đúng CMD trước khi sửa persistent PATH.

### Bài F — Child nhận biến từ parent

```bat
set "DEMO_TEST=parent"
cmd /D /C "set DEMO_TEST"
```

**Đáp án:** CMD con thường in `DEMO_TEST=parent` nếu launcher không override. Dùng `set DEMO_TEST` để CMD **con tự đọc** environment của nó; `echo %DEMO_TEST%` trong command string có thể bị CMD cha mở rộng từ trước.

### Bài G — Child có đổi biến cha?

```bat
set "DEMO_TEST=parent"
cmd /D /C "set DEMO_TEST=child & set DEMO_TEST"
echo parent=%DEMO_TEST%
```

**Đáp án:** Parent thường giữ `parent`. Child chỉ sửa environment của riêng nó.

### Bài H — Vì sao `echo %VAR%` sau `set` cùng dòng có thể cũ?

**Đáp án:** CMD có thể mở rộng `%VAR%` khi parse dòng trước lúc lệnh `set` chạy. Dùng `set VAR` để quan sát hoặc delayed expansion đúng ngữ cảnh.

### Bài I — Child exit code 7

```bat
cmd /D /C "exit /B 7"
echo STATUS=%ERRORLEVEL%
```

**Đáp án:** CMD cha còn hoạt động, `STATUS` thường là `7` ngay sau CMD con.

### Bài J — PowerShell nhận exit code của CMD bằng gì?

```powershell
cmd.exe /D /C 'exit /B 7'
$LASTEXITCODE
```

**Đáp án:** `$LASTEXITCODE` chứa mã của native `cmd.exe` vừa chạy, không tương đương `$?` Boolean của PowerShell.

### Bài K — `/Q` có ẩn mọi output?

```bat
cmd /D /Q /C "echo visible"
```

**Đáp án:** Không. `/Q` tắt command echo, nhưng `echo visible` vẫn ghi stdout.

### Bài L — `/E:ON` có khiến CMD hiểu PowerShell cmdlet?

**Đáp án:** Không. Nó bật command extensions của CMD, không thay parser sang PowerShell.

### Bài M — `/V:ON` đọc `!VAR!`

```bat
cmd /D /V:ON /C "set DEMO_X=ready & echo !DEMO_X!"
```

**Đáp án:** Bật delayed expansion trong CMD con. Dữ liệu chứa dấu `!` cần xử lý cẩn thận.

### Bài N — `/S` thay được quoting đúng không?

**Đáp án:** Không. Nó tác động đến cách CMD xử lý quote quanh command string nhưng không giải quyết mọi lớp escaping của CMD và shell cha.

### Bài O — `&` chạy các lệnh nào?

```bat
cmd /D /C "echo one & echo two"
```

**Đáp án:** Cả hai `echo` theo thứ tự; `&` không yêu cầu vế trước thành công.

### Bài P — `&&` sau một command thất bại

Một command A trả nonzero rồi được nối `A && B`.

**Đáp án:** B không chạy do điều kiện thành công của `&&` không đạt.

### Bài Q — `||` dùng khi nào?

**Đáp án:** Thường dùng cho bước dự phòng khi lệnh trước lỗi. Với batch lớn, xử lý rõ bằng `IF` và status có thể dễ đọc hơn.

### Bài R — `where.exe dir` không tìm ra file

**Đáp án:** `dir` là builtin CMD, không phải executable bắt buộc có tên `dir.exe` trong PATH.

### Bài S — `PATHEXT` ảnh hưởng điều gì?

**Đáp án:** Nó tham gia xác định extension khi CMD tìm lệnh theo tên không có đuôi, ví dụ `.EXE` và `.CMD`.

### Bài T — `cd /D` hơn `cd` ở điểm nào?

**Đáp án:** `cd /D` chuyển cả active drive và current directory; `cd` không `/D` có thể chỉ đổi directory được ghi nhớ của drive khác.

### Bài U — `%CD%` khác `%~dp0` thế nào?

**Đáp án:** `%CD%` là current working directory, `%~dp0` thường là drive và directory của batch file đang thực thi. Chúng có thể khác nếu bạn gọi batch từ thư mục khác.

### Bài V — Gọi batch con không dùng `CALL`

Một `parent.cmd` gọi `child.cmd` như command thường rồi mong dòng tiếp theo chạy.

**Đáp án:** Batch chaining có thể chuyển control sang child mà không trở lại parent. Dùng `call "child.cmd"` nếu muốn resume đúng theo cơ chế batch.

### Bài W — Khi nào dùng `EXIT /B`?

**Đáp án:** Trong batch/subroutine cần kết thúc một đơn vị logic và trả mã cho caller mà không đóng toàn bộ CMD tương tác. `exit` không có `/B` có thể kết thúc cả interpreter.

### Bài X — `SETLOCAL` bảo vệ điều gì?

**Đáp án:** Nó giới hạn thay đổi environment và một số trạng thái theo quy tắc batch, không rollback file/Registry/network side effects.

### Bài Y — `IF ERRORLEVEL 2` là bằng 2?

**Đáp án:** Không. Đây là kiểm tra status **lớn hơn hoặc bằng 2** theo semantics CMD, không phải so sánh bằng chính xác 2.

### Bài Z — `%ERRORLEVEL%` bên trong block bị cũ?

```bat
setlocal EnableDelayedExpansion
(
  cmd /D /C "exit /B 7"
  echo !ERRORLEVEL!
)
endlocal
```

**Đáp án:** `!ERRORLEVEL!` với delayed expansion có thể đọc trạng thái sau command, tránh trường hợp `%ERRORLEVEL%` được mở rộng khi parse cả block. Không đặt biến môi trường thật trùng tên `ERRORLEVEL` một cách tùy tiện.

### Bài AA — `>nul 2>nul` có nên dùng khi debug?

**Đáp án:** Chỉ khi bạn cố tình bỏ output và dựa vào status. Khi chẩn đoán lỗi, ẩn stderr có thể làm mất thông tin quan trọng.

### Bài AB — Pipeline có `pipefail` như Bash không?

**Đáp án:** CMD không có cơ chế `set -o pipefail` Bash mặc định. Pipeline có thể không phản ánh mọi lỗi stage; tách bước và thu status nếu quan trọng.

### Bài AC — `START` có chờ job hoàn tất mặc định?

**Đáp án:** Không nên giả định. `START` có option `/WAIT`, nhưng phải hiểu process nào được đợi và liệu còn descendants không. Không dùng nó thay cơ chế quản lý job quan trọng.

### Bài AD — Dùng `/C` hay `/K` trong CI?

**Đáp án:** Thường dùng `/C` hoặc gọi executable trực tiếp để job có điểm kết thúc và exit code. `/K` giữ CMD sống và có thể làm CI treo chờ.

## 29. Câu hỏi tự kiểm tra

1. **`cmd.exe` là gì?** Command interpreter của Windows, có builtin và parser riêng.
2. **Windows Terminal có phải CMD không?** Không; nó là terminal emulator có thể chạy nhiều loại shell.
3. **Phiên CMD gồm những trạng thái nào?** Environment, current directory/drive, options, I/O, trạng thái command.
4. **`cmd /C` làm gì?** Chạy command rồi kết thúc CMD con.
5. **`cmd /K` làm gì?** Chạy command rồi giữ CMD con hoạt động.
6. **`/K` có tự mở window đồ họa khác không?** Không bắt buộc; điều đó thuộc launcher.
7. **`/D` tắt điều gì?** AutoRun của Command Processor trong CMD con.
8. **`/D` có xóa mọi environment inherited không?** Không.
9. **AutoRun có thể làm hỏng stdout không?** Có; ví dụ startup in banner vào luồng dữ liệu.
10. **Xem trợ giúp switch CMD bằng gì?** `cmd /?` trên hệ đích.
11. **`/Q` có chặn stdout của `echo` không?** Không; nó điều khiển command echo.
12. **`/E:ON` ảnh hưởng gì?** Command extensions của CMD.
13. **`/V:ON` dùng cơ chế nào?** Delayed environment variable expansion `!VAR!`.
14. **`/S` có dùng để giải quyết mọi nested quotes không?** Không.
15. **`/A` và `/U` liên quan điều gì?** Chế độ output của internal commands vào file/pipe theo cơ chế CMD.
16. **Lệnh nội bộ khác external executable thế nào?** Builtin do CMD xử lý, không cần file `.exe` riêng.
17. **`where.exe dir` có thể không thấy file mà `dir` chạy được?** Có, vì `dir` là builtin.
18. **`PATH` và `PATHEXT` dùng cho gì?** Tra cứu directory và extension khi phân giải command.
19. **Child CMD có nhận môi trường từ parent không?** Thường nhận snapshot trừ khi launcher override.
20. **Child `set` có đổi environment parent không?** Không.
21. **`setx` có cập nhật ngay process CMD hiện tại không?** Không nên kỳ vọng; thường ảnh hưởng persistent environment.
22. **`&` và `&&` khác gì?** `&` chạy theo thứ tự bất kể status; `&&` yêu cầu thành công trước.
23. **`||` thường dùng cho gì?** Nhánh chạy khi command trước thất bại.
24. **`^` dùng để làm gì?** Escape nhiều ký tự đặc biệt theo parser CMD.
25. **Vì sao quote cần xét hai lần khi dùng `cmd /C`?** Shell cha và CMD con đều có thể phân tích command string.
26. **`%VAR%` trong block có thể cũ không?** Có, do early expansion.
27. **Khi nào dùng `!VAR!`?** Khi delayed expansion bật và ngữ cảnh thật sự yêu cầu.
28. **Ký tự `!` trong dữ liệu có an toàn mặc định khi delayed expansion bật không?** Không.
29. **`%CD%` và `%~dp0` có giống nhau không?** Không; current directory so với directory chứa batch.
30. **`CD /D` có lợi khi đổi drive thế nào?** Chuyển active drive và directory cùng lúc.
31. **`CALL` để làm gì giữa hai batch?** Gọi child batch rồi quay về parent batch.
32. **`CALL :label` thuộc cơ chế nào?** Gọi subroutine của batch khi môi trường hỗ trợ command extensions.
33. **`EXIT /B` khác `EXIT` thế nào?** Rời batch/subroutine và trả mã thay vì kết thúc cả CMD process.
34. **`SETLOCAL` có rollback file đã ghi không?** Không.
35. **`IF ERRORLEVEL N` so sánh bằng N không?** Không; kiểm tra lớn hơn hoặc bằng N.
36. **Đọc status của child từ PowerShell bằng gì?** Thường `$LASTEXITCODE` ngay sau native process.
37. **CMD có `pipefail` giống Bash không?** Không có theo cơ chế Bash.
38. **`START /WAIT` có xác nhận toàn bộ descendant đã xong không?** Không.
39. **Task Scheduler có tự lấy working directory từ file batch không?** Không được giả định; phải kiểm tra “Start in” và runner.
40. **Nguyên tắc cho automation với CMD là gì?** Chọn interpreter/process đúng, ưu tiên `/C` khi chạy một lệnh, kiểm soát environment, quoting, output và exit status.

## 30. Checklist trước khi vận hành một lệnh hoặc batch qua CMD

### 30.1. Chọn đúng interpreter và chế độ chạy

- [ ] Đã xác định chương trình là **`cmd.exe`**, không phải PowerShell, WSL hay Git Bash?
- [ ] Đã phân biệt Windows Terminal/conhost với shell CMD chạy trong đó?
- [ ] Đã biết có cần **phiên tương tác** hay chỉ chạy xong rồi thoát?
- [ ] Nếu gọi one-shot, đã ưu tiên `cmd /C` hoặc executable trực tiếp thay vì `/K`?
- [ ] Nếu dùng `/K` để debug, đã có cách `exit` rõ ràng để không làm treo job?
- [ ] Đã cân nhắc `/D` khi muốn loại AutoRun không mong muốn của CMD con?
- [ ] Đã kiểm tra switch bằng `cmd /?` trên Windows runtime đích?
- [ ] Đã hiểu `/Q` chỉ điều khiển command echo, không ẩn output của command?
- [ ] Đã biết khi nào cần `/E:ON` hoặc `/V:ON` và các hệ quả?
- [ ] Đã phân biệt `/S` xử lý quotes với việc escape argument an toàn?

### 30.2. Command parsing và lookup

- [ ] Đã ghi rõ **shell cha** nào gọi CMD và có thêm lớp parser hay không?
- [ ] Đã phân biệt builtin CMD với executable thực trên filesystem?
- [ ] Đã xác minh PATH, PATHEXT và executable thực sự được chọn?
- [ ] Đã tránh thêm thư mục không tin cậy vào đầu PATH?
- [ ] Đã quote đường dẫn có khoảng trắng và kiểm thử các cấp parser?
- [ ] Đã hiểu `&`, `&&`, `||`, pipe và redirect thuộc CMD, không copy nguyên Bash/PowerShell?
- [ ] Đã xử lý dữ liệu chứa `&`, `|`, `>`, `<`, `^`, `%`, `!` và dấu quote?
- [ ] Không ghép input chưa tin cậy thành `cmd /C` string?
- [ ] Không dùng `CALL`/`EVAL` kiểu tự chế để lách việc escape dữ liệu?
- [ ] Đã kiểm tra early expansion của `%VAR%` trong block có ngoặc?
- [ ] Nếu bật delayed expansion, đã xem xét tác động với ký tự `!`?

### 30.3. Batch control flow, environment và đường dẫn

- [ ] File batch có `@echo off` khi cần stdout sạch?
- [ ] Nếu batch gọi batch khác rồi cần quay lại, đã dùng `CALL` đúng cách?
- [ ] Đã phân biệt `EXIT` với `EXIT /B`?
- [ ] Đã dùng `SETLOCAL` để giới hạn các thay đổi environment phù hợp?
- [ ] Đã hiểu `SETLOCAL` không rollback file hoặc network side effects?
- [ ] Đã xác định `%CD%`, current drive và working directory của runner?
- [ ] Đã dùng `%~dp0` hoặc path tường minh khi cần dữ liệu nằm cạnh batch?
- [ ] Không tự `cd`/`pushd` mà quên tác động tới caller/context?
- [ ] Đã xác định đúng User/Process environment và tránh dùng `setx PATH` như mẹo thử?
- [ ] Đã phân biệt environment kế thừa của CMD con với persistent User/Machine?

### 30.4. Kết quả, I/O và automation

- [ ] Stdout chứa đúng dữ liệu downstream cần; không lẫn command echo/banner?
- [ ] Stderr được xử lý riêng khi cần; không giấu lỗi bằng `2>nul` trong lúc debug?
- [ ] Các redirect `>`, `>>`, `2>`, `2>&1` đã được kiểm tra thứ tự?
- [ ] Đã hiểu pipeline CMD không tự có `pipefail` như Bash?
- [ ] Đã kiểm tra `ERRORLEVEL` ngay sau command liên quan?
- [ ] Đã nhớ `IF ERRORLEVEL N` là kiểm tra **lớn hơn hoặc bằng N**?
- [ ] Không tự đặt environment variable thật tên `ERRORLEVEL` làm che dynamic value?
- [ ] Batch trả mã nonzero rõ khi công việc thất bại, không luôn `EXIT /B 0`?
- [ ] Đã xác định trong PowerShell caller cần đọc `$LASTEXITCODE` của native CMD?
- [ ] Đã tránh `START` cho job cần đợi mã thoát nếu không có quản lý process rõ?
- [ ] Task Scheduler/CI có Program, Arguments, “Start in”, account và PATH đúng?
- [ ] Đã kiểm thử với môi trường non-interactive/runner thật thay vì chỉ trong terminal cá nhân?
- [ ] Đã quản lý encoding/code page theo format output thay vì kỳ vọng `/U` sửa mọi tool?
- [ ] Đã không in token, password hoặc toàn environment vào log chẩn đoán?
- [ ] Đã kiểm chứng hậu điều kiện công việc, không chỉ thấy một dòng “Success”?
- [ ] Đã có phương án khôi phục nếu thay cấu hình ảnh hưởng process khác?

**Ghi nhớ:** `cmd.exe` là một **command interpreter có vòng đời process riêng**. `/C` chạy lệnh rồi kết thúc; `/K` chạy lệnh rồi giữ phiên; `/D` loại bỏ AutoRun của CMD con nhưng **không xóa môi trường kế thừa**. Với batch, `CALL` quyết định có quay lại caller, `EXIT /B` trả trạng thái mà không nhất thiết đóng terminal, `SETLOCAL` giới hạn biến trong phạm vi batch, còn `ERRORLEVEL` giúp caller biết kết quả. Khi tự động hóa, hãy **chọn đúng shell, kiểm soát PATH và quoting, giữ stdout/stderr sạch, thu exit status đúng lúc và tránh process chờ tương tác**. Đó là nền tảng để phối hợp CMD, PowerShell và các runtime khác an toàn, dễ kiểm tra.
