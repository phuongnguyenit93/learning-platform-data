# Truyền đối số tới chương trình native trên Windows

## 1. Mục tiêu và tình huống thực tế

Trong Windows, việc gọi chương trình từ PowerShell có thể trông rất đơn giản:

```powershell
git.exe status
```

Nhưng khi đối số chứa **dấu cách, dấu nháy kép, ký tự đặc biệt, chuỗi rỗng hoặc dấu gạch chéo ngược ở cuối**, kết quả chương trình nhận có thể khác chuỗi chúng ta nhìn thấy. Vấn đề đặc biệt dễ gặp khi chuyển một lệnh từ CMD sang PowerShell, gọi ứng dụng `.exe` từ script hoặc nâng cấp từ Windows PowerShell 5.1 lên PowerShell 7.

Bài học thuộc chương **Tham số và đối số** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Nó kết nối trực tiếp các kỹ năng shell, đường dẫn, quoting, biến môi trường, pipeline, mã thoát và tự động hóa dễ kiểm tra. Nội dung tập trung vào **truyền đối số tới chương trình native trên Windows**, với các ví dụ PowerShell, CMD và Win32.

Sau bài học, bạn có thể:

1. Phân biệt **cmdlet PowerShell**, **chương trình native** và **lệnh nội bộ CMD**.
2. Giải thích vì sao Windows API nhận chuỗi dòng lệnh còn chương trình thường tự tạo danh sách `argv`.
3. Truyền một đối số chứa dấu cách hoặc dấu nháy, giữ đối số rỗng trên các phiên bản PowerShell hỗ trợ.
4. Sử dụng toán tử gọi `&`, mảng đối số, splatting và kiểm tra `$LASTEXITCODE`.
5. Nhận diện khác biệt PowerShell 5.1/7.3+, `$PSNativeCommandArgumentPassing`, `--%` và lệnh qua `cmd.exe`.
6. Biết lúc nào dùng `Start-Process` hoặc `ProcessStartInfo.ArgumentList`, và khi nào cần truyền dữ liệu qua tệp/stdin thay cho dòng lệnh quá dài.

## 2. Xác định đúng chương trình đang gọi

PowerShell hỗ trợ nhiều loại lệnh khác nhau. Chúng có bề ngoài giống nhau nhưng quy tắc truyền tham số khác nhau:

| Loại | Ví dụ | Cách nhận tham số |
|---|---|---|
| **Cmdlet** | `Get-ChildItem`, `Select-String`, `Get-Content` | PowerShell parameter binder: tên tham số, giá trị .NET, kiểu dữ liệu, pipeline đối tượng |
| **Function/script PowerShell** | `function Invoke-Test { ... }`, tệp `.ps1` | PowerShell binder và cú pháp của chính script |
| **Ứng dụng native** | `git.exe`, `python.exe`, `robocopy.exe`, `where.exe` | PowerShell chuẩn bị đối số rồi hệ điều hành khởi chạy; ứng dụng/runtime đích tự phân tích dòng lệnh |
| **Lệnh nội bộ CMD** | `dir`, `copy`, `set`, `for` | Bộ phân tích `cmd.exe`; nếu ở PowerShell muốn dùng đúng cú pháp CMD, phải chủ động gọi CMD |
| **Batch file** | `build.cmd`, `legacy.bat` | Được xử lý qua `cmd.exe`, với các quy tắc `%VAR%`, `^`, `&`, ký hiệu pipeline và chuyển hướng |

Kiểm tra lệnh hiện tại trước khi dùng:

```powershell
# Loại lệnh, đường dẫn và nguồn
Get-Command git -All
Get-Command where -All
Get-Command where.exe -CommandType Application

# Phiên bản PowerShell đang chạy
$PSVersionTable.PSVersion
```

Ví dụ `where` trong PowerShell thường là alias của `Where-Object`, trong khi `where.exe` là chương trình Windows. `dir` trong CMD và `dir` trong PowerShell cũng có thể khác bản chất: PowerShell thường ánh xạ `dir` tới `Get-ChildItem`.

**Quy tắc:** hãy nêu rõ phần mở rộng `.exe` khi tên trùng alias/cmdlet, và xác định shell đang chạy trước khi sao chép câu lệnh.

## 3. Mô hình thực thi: PowerShell → Win32 → chương trình native

Trên Unix, các chương trình thường khởi chạy qua `execve` với một mảng chuỗi `argv`. Trên Windows, API `CreateProcessW` nhận **chuỗi dòng lệnh** (`lpCommandLine`), cùng thông tin chương trình cần chạy. Nó **không cung cấp một mảng `argv` hệ điều hành đã phân chia sẵn**. Runtime C/C++, .NET hoặc một bộ phân tích do chương trình tự viết sẽ quyết định cách chuyển chuỗi này thành các đối số.

```mermaid
flowchart TD
    A["Lệnh trong PowerShell"] --> B["PowerShell phân tích cú pháp, biến, mảng"]
    B --> C["Native argument passing của phiên bản đang chạy"]
    C --> D["Win32 CreateProcessW: chuỗi dòng lệnh"]
    D --> E["Runtime / bộ phân tích của ứng dụng"]
    E --> F["argv hay cấu trúc đối số ứng dụng thực nhận"]
    F --> G["Ứng dụng thực thi và trả mã thoát"]
```

Ví dụ người dùng muốn một đối số có giá trị `C:\Program Files\Demo\data.txt`. Trên lớp PowerShell, cần tạo **một giá trị chuỗi**. Sau đó PowerShell/runtime phải chuyển giá trị thành dòng lệnh có quoting phù hợp cho tiến trình đích. Chương trình con lại đọc chuỗi dòng lệnh này theo quy tắc riêng. Vì thế có thể có **hai lớp phân tích cú pháp**; thêm `cmd.exe /c` còn tạo một lớp nữa.

| Lớp | Câu hỏi kiểm tra | Dấu hiệu lỗi |
|---|---|---|
| PowerShell parser | Dấu `$`, `'`, `"`, `&` hoặc ký hiệu pipeline có đang mang nghĩa PowerShell? | Biến không được mở rộng, pipeline chạy sai |
| Native argument passing | Mỗi phần tử có giữ đúng ranh giới, dấu nháy và chuỗi rỗng không? | Mất `""`, bị gộp/tách đối số |
| Win32 | Chuỗi dòng lệnh có hợp lệ và trong giới hạn kích thước không? | Không tạo được tiến trình |
| Chương trình đích | Bộ phân tích của nó hiểu chuỗi thành những tham số nào? | Chương trình thấy sai `argv` hoặc từ chối option |

### Giới hạn kích thước đáng nhớ

`CreateProcessW` có giới hạn chuỗi `lpCommandLine` **32.767 đơn vị ký tự UTF-16**, bao gồm ký tự NUL kết thúc. `cmd.exe` có giới hạn dòng lệnh khoảng **8.191 ký tự** theo tài liệu Microsoft. Đây là hai mức giới hạn khác nhau; khi gọi qua CMD, bạn có thể gặp mức thấp hơn trước. Ứng dụng đích còn có thể đặt giới hạn riêng.

## 4. Cách gọi ứng dụng native từ PowerShell

### 4.1. Truyền từng đối số như một giá trị

Trong PowerShell, đặt đường dẫn chứa dấu cách trong chuỗi:

```powershell
# Chạy ứng dụng theo tên nếu đã có trong PATH
git.exe -C 'C:\Work Projects\Demo' status

# Tìm chương trình theo tên bằng ứng dụng Windows where.exe
where.exe 'notepad.exe'
```

Đối số trong dấu nháy đơn `'...'` không mở rộng biến PowerShell. Dấu nháy kép `"..."` có thể mở rộng biến, ví dụ:

```powershell
$projectDir = 'C:\Work Projects\Demo'
git.exe -C $projectDir status
git.exe -C "$projectDir" status
```

Với biến chuỗi chứa dấu cách, cả hai lệnh trên đều nhằm truyền một giá trị cho `-C` trong chế độ native argument passing hiện đại. Khác với POSIX sh/Bash, PowerShell **không tự tách biến chuỗi thành nhiều từ theo IFS**. Dấu nháy vẫn hữu ích để thể hiện ý định và kiểm soát biểu thức phức tạp. Ví dụ chỉ mang tính minh họa: thư mục phải tồn tại và Git phải được cài.

### 4.2. Toán tử gọi `&` cho đường dẫn ứng dụng

Khi đường dẫn ứng dụng nằm trong một chuỗi hoặc biến, dùng **call operator** `&`:

```powershell
$tool = 'C:\Program Files\Example Tool\tool.exe'
$inputFile = 'D:\Bao cao\quarter 4.txt'

# Chạy ứng dụng và truyền riêng từng đối số
& $tool '--input' $inputFile
```

`&` chỉ thực thi **đường dẫn/tên lệnh**, không tự tách một chuỗi đã ghép thành tên chương trình + tham số. Ví dụ sai:

```powershell
$commandText = 'C:\Program Files\Example Tool\tool.exe --input D:\Bao cao\quarter 4.txt'
& $commandText   # tìm chương trình có tên bằng toàn bộ chuỗi; thường thất bại
```

Tránh chuyển sang `Invoke-Expression` hoặc `iex` để “sửa” lệnh ghép từ dữ liệu. Chúng **phân tích lại nội dung như mã PowerShell**, nguy hiểm nếu đường dẫn/đối số đến từ nguồn không tin cậy. Tách **đường dẫn chương trình** và **từng đối số** thành các giá trị riêng.

### 4.3. Dùng mảng đối số và splatting

Mảng giúp tạo lệnh có số tham số thay đổi mà không cần nối chuỗi:

```powershell
$tool = (Get-Command git.exe -CommandType Application).Source
$arguments = @(
    '-C'
    'C:\Work Projects\Demo'
    'status'
    '--short'
)

& $tool @arguments
if ($LASTEXITCODE -ne 0) {
    throw "Git thất bại; exit code: $LASTEXITCODE"
}
```

`@arguments` là **array splatting**: PowerShell chuyển từng phần tử mảng làm một đối số ở lời gọi, có ích khi đường dẫn chứa dấu cách hoặc số tùy chọn thay đổi. Đừng ghép thành `"$arguments"` rồi truyền một chuỗi: kết quả có thể mất ranh giới.

Splatting **không tự chữa được** mọi vấn đề tương thích phiên bản: Windows PowerShell 5.1 vẫn có hành vi native argument passing kiểu cũ đối với dấu nháy nhúng và đối số rỗng.

## 5. Dấu nháy và ký tự đặc biệt có hai tầng ý nghĩa

### 5.1. Quy tắc quoting của PowerShell

```powershell
$name = 'Lan'

'Xin chào $name'    # chuỗi literal, không mở rộng
"Xin chào $name"    # chuỗi expandable: Xin chào Lan
'Đường dẫn C:\new\file.txt'  # backslash là ký tự bình thường
```

PowerShell dùng **backtick (ký tự ASCII 0x60)** làm ký tự escape trong nhiều ngữ cảnh của chính PowerShell; dấu backslash `\` không phải ký tự escape thông thường của PowerShell. Để ghi dấu nháy kép **bên trong** chuỗi PowerShell có thể dùng hai dấu nháy kép trong chuỗi double-quoted, ký tự backtick escape, hoặc dùng chuỗi single-quoted:

```powershell
$one = 'a"b'
$two = "a`"b"
$three = "a""b"
$one -eq $two -and $two -eq $three  # True
```

Đoạn trên nói về **giá trị chuỗi bên trong PowerShell**. Việc chương trình native nhận chuỗi đó như thế nào phụ thuộc chế độ argument passing và bộ phân tích của chương trình.

### 5.2. Quy tắc MSVC C runtime đối với dòng lệnh Windows

Nhiều ứng dụng native viết bằng C/C++ sử dụng quy tắc chuyển chuỗi command line thành `argv` của Microsoft C runtime:

- Space và tab phân cách đối số **ngoài** các vùng được bao bằng dấu `"`.
- Dấu nháy kép thường nhóm các ký tự có khoảng trắng thành một đối số.
- Backslash là ký tự literal trong phần lớn trường hợp, nhưng **được xử lý đặc biệt khi đứng ngay trước dấu nháy kép**.
- Với `2n` dấu backslash đứng ngay trước `"`, runtime tạo `n` dấu backslash rồi xem dấu `"` là ký tự điều khiển quoting; với `2n+1` dấu backslash, runtime tạo `n` backslash và một dấu `"` literal.
- Một đường dẫn kết thúc bằng backslash và được bao `"..."` phải được escape phù hợp ở **lớp dựng dòng lệnh**, nếu không backslash cuối có thể tác động đến dấu nháy đóng.

Đây là quy tắc của **runtime C Microsoft**, không phải luật chung bắt buộc cho mọi chương trình Windows. Một ứng dụng có thể dùng `CommandLineToArgvW` hoặc bộ phân tích riêng, với những khác biệt cần thử nghiệm.

**Không cố tự ghép chuỗi dòng lệnh Win32** từ các giá trị chưa kiểm soát. PowerShell 7.3+ hoặc `ProcessStartInfo.ArgumentList` thường giúp thực hiện escaping theo cơ chế được hỗ trợ; còn khi buộc đi qua `cmd.exe`, cú pháp CMD lại tạo thêm một lớp cần xem xét.

## 6. Khác biệt Windows PowerShell 5.1 và PowerShell 7.3+

Trước PowerShell 7.3, khi gọi native, PowerShell sử dụng cơ chế lịch sử (*Legacy*) chuyển các đối số thành **một chuỗi** rồi chuyển cho tiến trình. Trong một số tình huống, các dấu nháy nhúng bị bỏ hoặc đối số rỗng `''` bị mất khi đến ứng dụng đích.

Từ **PowerShell 7.3**, cơ chế native argument passing mới hỗ trợ bảo toàn tốt hơn **đối số rỗng** và **dấu nháy literal**. Tùy chọn điều khiển:

```powershell
$PSVersionTable.PSVersion
$PSNativeCommandArgumentPassing
```

Biến `$PSNativeCommandArgumentPassing` là tính năng của PowerShell **7.3 trở lên**; đừng giả định nó tồn tại hay được hỗ trợ ở Windows PowerShell 5.1.

| Chế độ | Hành vi cần nhớ |
|---|---|
| `Legacy` | Hành vi cũ; các thủ thuật escaping từng dùng cho 5.1 có thể cần thiết |
| `Standard` | Chuyển các đối số theo chế độ mới, bảo toàn dấu nháy nhúng và chuỗi rỗng tốt hơn |
| `Windows` | Mặc định của PowerShell 7.3+ **trên Windows**; tương tự Standard nhưng tự dùng cách truyền Legacy cho một số dạng lệnh cần tương thích |

Trong chế độ `Windows`, tài liệu Microsoft nêu các ngoại lệ có thể chuyển sang Legacy như `cmd.exe`, `cscript.exe`, `wscript.exe` và tệp `.bat`, `.cmd`, `.js`, `.vbs`, `.wsf`. Danh sách các ứng dụng đặc biệt khác có thể phụ thuộc phiên bản; kiểm tra tài liệu của phiên PowerShell đang dùng, nhất là `find.exe` hoặc `sqlcmd.exe`. Nếu chọn `Standard` hoặc `Legacy` thì PowerShell không thực hiện lựa chọn ngoại lệ tự động theo chế độ `Windows`.

Trên PowerShell 7.3+, có thể chuyển chế độ **trong phạm vi script hoặc phiên** khi thật sự cần tương thích:

```powershell
# PowerShell 7.3+; lưu cấu hình ban đầu
$originalMode = $PSNativeCommandArgumentPassing
try {
    $PSNativeCommandArgumentPassing = 'Standard'
    # Gọi và kiểm tra một chương trình đã biết rõ
    & 'C:\Tools\myapp.exe' 'text with spaces'
    if ($LASTEXITCODE -ne 0) {
        throw "myapp.exe trả mã $LASTEXITCODE"
    }
}
finally {
    $PSNativeCommandArgumentPassing = $originalMode
}
```

Đây là ví dụ về **quản lý cấu hình**; đường dẫn ứng dụng là minh họa. Đừng thiết lập `Legacy` toàn cục chỉ để né một lỗi mà chưa kiểm tra chương trình thực nhận gì. Các script đã tự escape nhiều tầng cho PowerShell 5.1 cần được kiểm tra lại sau nâng cấp vì cùng một chuỗi có thể được hiểu khác đi.

## 7. Cách kiểm tra chính xác ranh giới đối số

Không thể biết một câu lệnh đã truyền đúng chỉ bằng cách in lại chuỗi trước khi chạy. Cần một chương trình đích **in ra từng phần tử argv** và độ dài mỗi phần tử. Nếu máy có `python.exe` và chạy PowerShell 7.3+ ở chế độ Standard/Windows với ứng dụng này không bị chuyển sang Legacy, ví dụ:

```powershell
python.exe -c 'import sys; print(repr(sys.argv[1:]))' 'bao cao.txt' '' 'a"b'
```

Kỳ vọng phần sau tên script/đoạn mã gồm **ba phần tử**:

```text
['bao cao.txt', '', 'a"b']
```

Không nên mặc định máy có Python; chỉ chạy ví dụ khi `Get-Command python.exe -CommandType Application` tìm thấy đúng chương trình, và phân biệt bản cài thực tế với shortcut/alias. Kết quả ở Windows PowerShell 5.1 có thể khác đối với đối số rỗng hoặc dấu nháy nhúng.

Một ví dụ khác có thể quan sát mảng splatting:

```powershell
$arguments = @(
    '-c'
    'import sys; print(repr(sys.argv[1:]))'
    'ho so 2026.txt'
    ''
    'a"b'
    'C:\Data\'
)

& python.exe @arguments
$nativeExitCode = $LASTEXITCODE
if ($nativeExitCode -ne 0) {
    throw "python.exe trả mã $nativeExitCode"
}
```

Ở chế độ mới, mảng trên có sáu phần tử, trong đó `-c` và mã Python là hai tham số điều khiển; bên trong `sys.argv[1:]` có **bốn** dữ liệu của người dùng: tên có space, chuỗi rỗng, chuỗi có quote và đường dẫn kết thúc bằng backslash. Thử nghiệm giúp xác nhận chúng không bị ghép/tách sai.

## 8. Khi lệnh phải đi qua CMD hoặc batch

Gọi một file `.cmd` không giống gọi thẳng `.exe`. CMD có cú pháp riêng: `&` nối lệnh, `|` tạo pipeline, `>` chuyển hướng, `^` là ký tự escape trong nhiều ngữ cảnh và `%NAME%` mở rộng biến. Các ký tự `(`, `)`, `!` và `"` còn có quy tắc tùy theo batch/delayed expansion.

Trong CMD:

```bat
rem Chạy một ứng dụng với đường dẫn chứa dấu cách
"C:\Tools\report.exe" "D:\Bao cao\thang 12.txt"

rem Lệnh nội bộ của CMD
dir "C:\Program Files"
```

Trong PowerShell, nếu cần dùng `dir` **của CMD**:

```powershell
cmd.exe /d /c dir "C:\Program Files"
```

Phần sau `cmd.exe /c` còn chịu **quy tắc phân tích của CMD**. Dữ liệu do người dùng đưa vào có thể mang ký tự có ý nghĩa cú pháp mới đối với CMD:

```powershell
# Ví dụ KHÔNG nên làm với đầu vào không tin cậy
$userInput = 'report.txt & echo SECOND_COMMAND'
$command = "type $userInput"
cmd.exe /c $command
```

Chuỗi trên có thể làm CMD thực hiện thêm một câu lệnh vì ký tự `&`. Nếu mục tiêu chỉ là đọc tệp, dùng cmdlet có `-LiteralPath`:

```powershell
Get-Content -LiteralPath $userInput
```

Ví dụ này chỉ đọc được khi tồn tại tệp đúng tên, nhưng không phân tích lại giá trị đường dẫn thành cú pháp CMD. Tương tự, **batch vẫn bị CMD phân tích lại** kể cả khi lời gọi ban đầu đến từ PowerShell mới. Chỉ dùng `cmd.exe /c` khi thực sự cần tính năng của CMD; với `.exe`, ưu tiên gọi trực tiếp.

## 9. Stop-parsing token `--%`: dùng đúng phạm vi

Trên Windows, PowerShell có token `--%` dành cho lời gọi native. Nó khiến phần sau của câu lệnh được chuyển phần lớn như **văn bản literal** để PowerShell không diễn giải các ký tự đặc biệt:

```powershell
# Giữ ký tự | bên trong tham số của CMD
cmd.exe /c --% echo "a|b"
```

Phần sau `--%` vẫn có các giới hạn quan trọng:

- **Chỉ dùng cho native trên Windows**, không cần thiết cho cmdlet.
- PowerShell **không mở rộng biểu thức và biến PowerShell** như `$file` theo cách thông thường; chỉ mở rộng tham chiếu biến môi trường dạng `%NAME%` theo quy tắc đặc biệt của token.
- Token chỉ có hiệu lực tới **newline hoặc ký tự pipeline** tiếp theo. Không dùng ký tự nối dòng để kéo dài hiệu lực.
- Các phép chuyển hướng như `>output.txt` sau token có thể được truyền **nguyên văn tới chương trình**, không trở thành phép chuyển hướng PowerShell.
- Lớp CMD hoặc parser ứng dụng đích **vẫn có thể hiểu các ký tự literal là cú pháp của chính nó**.
- Token không loại bỏ giới hạn kích thước dòng lệnh của CMD hoặc Win32.

Vì vậy `--%` phù hợp với **tham số tĩnh, được kiểm soát**, không phải cách truyền dữ liệu động an toàn nói chung. Với giá trị đến từ người dùng, ưu tiên lời gọi trực tiếp `.exe` với từng chuỗi đối số.

### Đừng nhầm `--` và `--%`

| Token | Ý nghĩa |
|---|---|
| `--` | Với **cmdlet PowerShell**, có thể kết thúc phần tham số có tên. Với **native app**, bản thân chuỗi `--` được truyền đến ứng dụng, ứng dụng tự quyết định xử lý. |
| `--%` | Token **stop-parsing** chỉ trong lời gọi native trên Windows, thay đổi cách PowerShell đọc phần còn lại. |

Ví dụ Git:

```powershell
git.exe diff -- 'path with spaces.txt'
```

Dấu `--` được Git hiểu theo cú pháp pathspec của Git; nó không phải token stop-parsing của PowerShell.

## 10. `Start-Process -ArgumentList`: mảng không giữ ranh giới tự động

`Start-Process` hữu ích khi cần quản lý tiến trình, điều khiển cửa sổ, đợi hoặc chuyển hướng đầu ra. Nhưng `-ArgumentList` nhận một chuỗi hoặc **mảng chuỗi rồi nối các phần tử mảng bằng dấu cách** thành một chuỗi dòng lệnh.

```powershell
# Mảng có hai phần tử nhưng Start-Process sẽ nối bằng dấu cách
$parts = @('--input', 'C:\Work Files\report.txt')
Start-Process -FilePath 'C:\Tools\report.exe' -ArgumentList $parts -Wait
```

Ứng dụng đích có thể nhận sai số lượng đối số, vì `C:\Work Files\report.txt` chứa khoảng trắng. Khi buộc dùng Start-Process, phải **tự chuẩn bị quoting đúng** theo ứng dụng đích:

```powershell
# Chỉ minh họa trường hợp đường dẫn có space thông thường
# Chưa xử lý mọi chuỗi chứa quote/backslash đặc biệt
$argumentText = '--input "C:\Work Files\report.txt"'
$process = Start-Process -FilePath 'C:\Tools\report.exe' -ArgumentList $argumentText -Wait -PassThru
if ($process.ExitCode -ne 0) {
    throw "report.exe trả mã $($process.ExitCode)"
}
```

Tệp `report.exe` là đường dẫn minh họa. Với lời gọi native đơn giản, **`& $exe @arguments`** thường rõ ràng hơn. Không giả định việc truyền `-ArgumentList @('a b', 'c')` sẽ giữ nguyên hai phần tử ở mọi chương trình native.

## 11. `ProcessStartInfo.ArgumentList` trên .NET hiện đại

PowerShell 7 chạy trên .NET hiện đại có `System.Diagnostics.ProcessStartInfo.ArgumentList`. Thuộc tính này nhận **từng chuỗi đối số độc lập**, để .NET xử lý escaping của lớp tạo command line.

```powershell
# Ví dụ chạy trên Windows có PowerShell 7 và where.exe
$exe = (Get-Command where.exe -CommandType Application).Source
$psi = [System.Diagnostics.ProcessStartInfo]::new()
$psi.FileName = $exe
$psi.UseShellExecute = $false
$psi.ArgumentList.Add('notepad.exe')

$process = [System.Diagnostics.Process]::Start($psi)
$process.WaitForExit()
$code = $process.ExitCode
$process.Dispose()
if ($code -ne 0) {
    throw "where.exe trả mã $code"
}
```

Ứng dụng `where.exe` có sẵn trên nhiều bản Windows; mã khác 0 có thể chỉ là không tìm thấy tên cần tra. Nếu thay bằng công cụ riêng có trên máy, có thể thêm từng phần tử:

```powershell
$psi = [System.Diagnostics.ProcessStartInfo]::new()
$psi.FileName = 'C:\Tools\myapp.exe'     # Ví dụ, cần thay đường dẫn
$psi.UseShellExecute = $false
$psi.ArgumentList.Add('--name')
$psi.ArgumentList.Add('Lan Nguyen')
$psi.ArgumentList.Add('')
$psi.ArgumentList.Add('a"b')
$psi.ArgumentList.Add('C:\Data\')
```

`ArgumentList` xử lý quoting ở lớp tạo lời gọi Windows, nhưng **parser của ứng dụng đích vẫn có thể có quy tắc riêng**. Đây không phải công cụ vô hiệu hóa các option nguy hiểm của ứng dụng. `ProcessStartInfo.Arguments` (một chuỗi) và `ProcessStartInfo.ArgumentList` (danh sách giá trị) là hai thuộc tính khác nhau, không nên dùng đồng thời. Windows PowerShell 5.1 chạy trên .NET Framework, nơi không có API `ArgumentList` này.

## 12. Đầu ra, lỗi và mã thoát của native tool

Chương trình native thường có stdin/stdout/stderr và trả **mã thoát dạng số**. Điều này khác với cơ chế ErrorRecord của cmdlet PowerShell:

```powershell
# Máy cần cài Git
git.exe --version
$code = $LASTEXITCODE
if ($code -ne 0) {
    throw "Git thất bại, mã: $code"
}
```

`$LASTEXITCODE` là mã thoát của **chương trình native gần nhất** (hoặc một số trường hợp script dùng `exit`). Một cmdlet chạy sau đó không nhất thiết cập nhật `$LASTEXITCODE`. `$?` là Boolean cho thao tác PowerShell gần nhất, dễ bị thay đổi. Vì thế hãy **lưu `$LASTEXITCODE` ngay sau chương trình native**.

Theo mặc định, chương trình trả mã khác 0 **không tự ném exception** để `try/catch` bắt. PowerShell 7.4+ có tùy chọn `$PSNativeCommandUseErrorActionPreference` để thay đổi hành vi này, nhưng không mặc định mọi phiên đều bật nó.

```powershell
# Chuyển hướng stdout/stderr trên PowerShell
& 'C:\Tools\report.exe' '--input' 'D:\Bao cao\report.txt' 1> output.txt 2> errors.txt
$code = $LASTEXITCODE
if ($code -ne 0) {
    throw "report.exe thất bại: $code; xem errors.txt"
}
```

Ví dụ chỉ minh họa cú pháp. Cần kiểm tra mã hóa khi chuyển hướng dữ liệu native: cách PowerShell ghi byte và chuyển mã có khác biệt giữa Windows PowerShell 5.1 và PowerShell 7, đặc biệt với dữ liệu nhị phân.

Không phải mã khác 0 nào cũng có nghĩa lỗi nghiêm trọng: `where.exe` có thể trả 1 khi không tìm thấy; `robocopy.exe` sử dụng bit trạng thái, với các mã từ 0 đến 7 thường mang ý nghĩa thành công hoặc cảnh báo, còn **từ 8 trở lên** thường báo có lỗi. Luôn đọc tài liệu mã thoát của ứng dụng đích.

## 13. PATH, option và dữ liệu không tin cậy

Đối với đường dẫn có dấu cách:

```powershell
$exe = 'C:\Program Files\Demo App\demo.exe'
$file = 'D:\Shared Files\report.csv'
& $exe '--input' $file
```

Đây là **một tên chương trình** và **hai đối số**. Không nhúng cặp dấu nháy kép vào **giá trị của biến** để “bảo vệ” tên tệp. Nếu công cụ không ở PATH, dùng đường dẫn đầy đủ; trong PowerShell, ứng dụng ở thư mục hiện tại thường gọi bằng `.\tool.exe`.

PATH trên Windows thường ngăn các thư mục bằng dấu chấm phẩy:

```powershell
$env:PATH -split ';'
Get-Command git.exe -CommandType Application

# Chỉ thay đổi PATH trong tiến trình PowerShell hiện tại
$env:PATH = "C:\Tools;$env:PATH"
```

Tên tệp bắt đầu bằng dấu `-` có thể bị chương trình đích hiểu là option, dù đã được quote. Với công cụ hỗ trợ `--` để kết thúc phần option, có thể dùng:

```powershell
git.exe -C 'C:\Work Projects\Demo' diff -- '-ten-tep.txt'
```

Đó là quy tắc pathspec của **Git**, không bảo đảm mọi công cụ native hiểu `--` giống nhau. `-LiteralPath` là một tham số của **nhiều cmdlet**, không phải quy tắc chung cho `.exe`.

Quoting PowerShell giữ dữ liệu ở lớp PowerShell. Nhưng **nếu đưa chuỗi vào CMD, parser khác hoặc cơ chế thực thi mã của chương trình đích**, các ký tự như `&` và `|` có thể lại trở thành cú pháp. Tránh `Invoke-Expression`, chuỗi `cmd.exe /c` tự ghép và các lời gọi có thể tái phân tích dữ liệu chưa kiểm soát.

## 14. Chẩn đoán sự cố truyền đối số

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `The term 'C:\Program ...' is not recognized` | Gộp đường dẫn app và đối số vào một biến rồi dùng `&` | Tách `$exe` và từng tham số |
| Ứng dụng nhận nhiều đối số thay vì một tên file | Quoting sai ở lớp native/CMD | Dùng helper in `argv`, thử mảng splatting |
| Đối số `''` mất | Chế độ Legacy trên PowerShell cũ | Kiểm tra phiên bản; thử chế độ mới 7.3+ |
| Dấu nháy kép bị mất hoặc tăng | Khác quy tắc escape giữa PowerShell/runtime/CMD | Kiểm tra chế độ `$PSNativeCommandArgumentPassing` |
| `$variable` không mở rộng sau `--%` | Token stop-parsing | Gọi `.exe` trực tiếp bằng biến |
| `.cmd` xử lý khác `.exe` | CMD phân tích lại `&`, `%`, `^`, quote | Kiểm tra cú pháp CMD hoặc tránh CMD |
| `Start-Process -ArgumentList` với mảng hoạt động sai | Các phần tử được nối bằng khoảng trắng | Dùng `&` hoặc `ProcessStartInfo.ArgumentList` |
| `catch` không chạy dù ứng dụng lỗi | Exit code khác 0 không tự là exception | Đọc `$LASTEXITCODE` ngay sau lệnh |
| Không thể tạo tiến trình với đối số quá dài | Giới hạn API/CMD hoặc ứng dụng | Chia lô, đọc tệp danh sách hoặc stdin |
| `where` gọi sai chương trình | Alias `Where-Object` | Dùng `where.exe` |

Trình tự tìm lỗi hiệu quả: (1) xem `$PSVersionTable.PSVersion`; (2) dùng `Get-Command name -All`; (3) đếm số phần tử dự định truyền và các trường hợp chuỗi rỗng/quote; (4) kiểm tra chế độ native argument passing; (5) dùng chương trình đích in `argv` để xác nhận; (6) kiểm tra `$LASTEXITCODE`, stderr và ý nghĩa mã theo tài liệu ứng dụng.

## 15. Thực hành có đáp án

### Bài A — Đường dẫn chứa khoảng trắng

Chạy trong PowerShell trên Windows:

```powershell
$dir = Join-Path $env:TEMP 'shell args demo'
New-Item -ItemType Directory -Path $dir -Force | Out-Null
Set-Content -LiteralPath (Join-Path $dir 'bao cao.txt') -Value 'hello'
Get-ChildItem -LiteralPath $dir -File | Select-Object -ExpandProperty Name
```

**Kỳ vọng:** `bao cao.txt`. Ví dụ cmdlet giúp xác minh đường dẫn có space được giữ thành một giá trị trước khi truyền sang native tool.

### Bài B — Xem argv với Python (nếu có)

Điều kiện: PowerShell 7.3+ và chương trình `python.exe` thực đã cài. Kiểm tra `Get-Command python.exe -CommandType Application`.

```powershell
$toPass = @(
    '-c'
    'import sys; print(len(sys.argv)-1, repr(sys.argv[1:]))'
    'mot hai'
    ''
    'co"nhay'
    'C:\Folder\'
)
& python.exe @toPass
$code = $LASTEXITCODE
if ($code -ne 0) { throw "Python trả mã $code" }
```

**Kỳ vọng:** Python báo **4 đối số dữ liệu**: chuỗi chứa space, chuỗi rỗng, chuỗi có dấu nháy kép và đường dẫn kết thúc bằng backslash. Nếu không đúng, kiểm tra chế độ `$PSNativeCommandArgumentPassing` hoặc runtime/phiên bản đang chạy.

### Bài C — Chọn lời gọi chính xác

```powershell
$tool = 'C:\Program Files\Demo App\demo.exe'
$arguments = @('--input', 'D:\Bao cao\data.txt')
& $tool @arguments
```

**Hỏi:** Có bao nhiêu đối số được chủ ý truyền cho ứng dụng? Vì sao không dùng `& "$tool --input D:\Bao cao\data.txt"`? **Đáp án:** hai đối số, `--input` và đường dẫn dữ liệu; cách nối chuỗi khiến `&` coi **toàn bộ** văn bản là tên lệnh cần tìm.

### Bài D — Cách nào cho tình huống nào?

| Tình huống | Giải pháp hợp lý |
|---|---|
| Gọi `git.exe` với tên tệp chứa space | `& git.exe` và các chuỗi riêng, hoặc mảng splatting |
| Cần chờ tiến trình con và lấy `ExitCode` | `Start-Process -Wait -PassThru` với quoting được kiểm tra, hoặc `ProcessStartInfo` |
| Phải giữ đối số rỗng/quote khi chạy native | PowerShell 7.3+ chế độ mới hoặc `ProcessStartInfo.ArgumentList` |
| Chạy script `legacy.cmd` | Hiểu parser CMD, thử với dữ liệu có kiểm soát |
| Truyền hàng chục nghìn tên tệp | Chia lô, tệp danh sách, stdin hoặc chức năng duyệt thư mục của ứng dụng |

## 16. Nguyên tắc thực hành

Để truyền đối số đáng tin cậy trên Windows, hãy tách **tên chương trình** và **từng đối số** thành giá trị rõ ràng; ưu tiên `& $exe @arguments` với PowerShell hiện đại. Luôn nhớ các lớp **PowerShell → Win32 → runtime ứng dụng**, và thêm lớp CMD khi chạy `.cmd` hoặc `cmd.exe`. Kiểm tra phiên bản, đối số rỗng, nháy kép/backslash, dữ liệu không tin cậy và mã thoát bằng công cụ phù hợp.

Script tự động hóa cần được thử với đường dẫn chứa dấu cách, tên file bắt đầu bằng `-`, dấu nháy và những giá trị trống. Nếu bắt buộc dùng Windows PowerShell 5.1 hoặc batch cũ, ghi rõ interpreter và xác minh ranh giới argv thay vì sao chép quy tắc từ Bash hoặc PowerShell 7.

### Tài liệu kỹ thuật tham khảo

- [Microsoft Learn — about_Parsing và `--%`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing).
- [Microsoft Learn — `$PSNativeCommandArgumentPassing`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_preference_variables).
- [Microsoft Learn — `CreateProcessW`](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw).
- [Microsoft Learn — Parsing C command-line arguments](https://learn.microsoft.com/en-us/cpp/c-language/parsing-c-command-line-arguments).
- [Microsoft Learn — `Start-Process -ArgumentList`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process).
- [Microsoft Learn — .NET `ProcessStartInfo.ArgumentList`](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo.argumentlist).
- [Microsoft Learn — Giới hạn chuỗi dòng lệnh của CMD](https://learn.microsoft.com/en-us/troubleshoot/windows-client/shell-experience/command-line-string-limitation).
