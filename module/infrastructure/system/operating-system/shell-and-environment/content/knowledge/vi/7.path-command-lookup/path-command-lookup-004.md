# Thư mục hiện tại và khác biệt trong cơ chế tìm lệnh

Bạn đang đứng trong một thư mục có tệp thực thi tên `build-tool`. Gõ `build-tool` trong Bash nhưng nhận lỗi `command not found`; thêm `./` thành `./build-tool` thì chạy được. Trên Windows, Command Prompt có thể chạy một tệp `build-tool.cmd` trong thư mục hiện tại bằng tên trần, trong khi PowerShell lại cần `.\build-tool.cmd`. Đây không phải sự mâu thuẫn: **mỗi shell có cơ chế tìm và phân giải lệnh riêng**.

Trong chương **PATH và tìm lệnh** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này giúp bạn phân biệt **thư mục làm việc hiện tại (CWD)**, biến môi trường `PATH`, tên chương trình và đường dẫn tương đối. Hiểu rõ khác biệt giữa Bash, PowerShell và Command Prompt giúp bạn sử dụng shell, quoting, biến môi trường, pipeline, mã thoát và script một cách an toàn, dễ kiểm tra, đặc biệt khi làm việc qua IDE, WSL, container hoặc hệ thống CI/CD.

Sau bài học, bạn có thể:

- Giải thích vì sao `tool`, `./tool`, `.\tool.exe` và đường dẫn tuyệt đối không tương đương.
- So sánh cách Bash, PowerShell và `cmd.exe` tìm chương trình trong thư mục hiện tại.
- Sử dụng `type -a`, `command -v`, `Get-Command -All` và `where.exe` để truy vết lệnh được chọn.
- Phân biệt lỗi không tìm thấy chương trình với lỗi quyền thực thi, shell script hoặc thư mục làm việc.
- Tránh tình huống chạy nhầm chương trình do tên trùng hoặc cấu hình `PATH` không an toàn.

## 1. Ba khái niệm: CWD, PATH và đường dẫn tệp thực thi

**Current working directory (CWD)** là thư mục làm việc của một tiến trình. Nhiều đường dẫn tương đối được diễn giải bắt đầu từ CWD. Trong Bash, kiểm tra bằng `pwd`; trong PowerShell, dùng `Get-Location`; trong `cmd.exe`, dùng `cd` hoặc `echo %CD%`.

**`PATH`** là biến môi trường thường chứa danh sách thư mục để tra cứu chương trình khi người dùng gõ tên lệnh không kèm đường dẫn. Trên Linux/macOS, các mục thường ngăn cách bằng dấu hai chấm (`:`); trên Windows, chúng thường ngăn bằng dấu chấm phẩy (`;`).

**Đường dẫn tệp thực thi** là cách chỉ rõ nơi có chương trình, có thể tương đối hoặc tuyệt đối:

| Cách chỉ định | Bash trên Unix | PowerShell trên Windows | Ý nghĩa |
| --- | --- | --- | --- |
| Tên trần | `tool` | `tool.exe` | Để shell tự phân giải theo quy tắc tìm lệnh |
| Đường dẫn tương đối từ CWD | `./tool` | `.\tool.exe` | Chỉ đúng tệp tại thư mục hiện tại |
| Đường dẫn trong thư mục con | `./bin/tool` | `.\bin\tool.exe` | Chỉ tệp ở thư mục con |
| Đường dẫn tuyệt đối | `/usr/local/bin/tool` | `C:\Tools\tool.exe` | Chỉ vị trí rõ ràng, không cần tìm tên trần |

**CWD không tự đồng nghĩa với một phần tử của `PATH`.** Sự khác biệt này là nguyên nhân chính khiến một tệp có thể tồn tại ngay trong thư mục hiện tại nhưng lệnh chỉ gọi bằng tên lại không được tìm thấy.

## 2. Shell xử lý tên trần và đường dẫn rõ ràng ra sao?

```mermaid
flowchart TD
    A[Người dùng nhập lệnh] --> B{Đã chỉ rõ đường dẫn?}
    B -->|Có: ./tool hoặc đường dẫn tuyệt đối| C[Giải thích đường dẫn được chỉ định]
    B -->|Không: tool| D[Shell phân giải tên theo quy tắc riêng]
    D --> E[Alias, function, builtin, cmdlet hoặc chương trình ngoài]
    E --> F[Tìm theo PATH hoặc cơ chế riêng của nền tảng]
    C --> G[Thử thực thi đối tượng được chọn]
    F --> G
    G --> H[Thành công hoặc trả lỗi]
```

Sơ đồ mang tính khái quát: thứ tự và loại lệnh thực sự tùy shell. Một builtin có thể được shell thực hiện mà không tạo tiến trình bên ngoài; trong khi gọi một ứng dụng từ `PATH` thường dẫn đến một tiến trình riêng. API khởi chạy chương trình của hệ điều hành cũng có thể áp dụng cơ chế khác với shell đang dùng.

Chúng ta cần phân biệt ba câu hỏi: **tệp có tồn tại không**, **shell có tìm đúng chương trình không**, và **chương trình đó có được phép chạy không**. Một câu trả lời “có” không bảo đảm hai câu còn lại.

## 3. Bash: vì sao cần `./tool`?

Trong Bash trên Linux và macOS, tên lệnh **không chứa dấu `/`** có thể được shell nhận diện thành alias, function, builtin hoặc chương trình ngoài tìm được qua `PATH`. Với tên chứa dấu `/` như `./tool`, `../tools/tool` hoặc `/opt/tools/tool`, shell đã có một đường dẫn tường minh để thử thực thi.

Ví dụ:

```bash
# Chỉ rõ chương trình ở CWD:
./build-tool

# Chỉ rõ chương trình ở thư mục con:
./tools/build-tool

# Chỉ rõ chương trình ở thư mục cha:
../build-tool

# Chỉ rõ chương trình theo đường dẫn tuyệt đối:
/opt/build-tools/build-tool
```

Trong Bash được cấu hình thông thường, **thư mục hiện tại không tự nằm trong đường tìm lệnh**. Vì vậy, `build-tool` có thể dẫn đến:

```text
bash: build-tool: command not found
```

ngay cả khi `./build-tool` tồn tại. Chỉ khi thư mục chứa nó thuộc `PATH` hoặc tên đó được định nghĩa qua một cơ chế khác thì lệnh tên trần mới có thể được phân giải.

## 4. Thực hành Bash: kiểm tra sự khác nhau bằng tệp thử

Hãy sử dụng thư mục tạm riêng trên Linux hoặc macOS có `mktemp`, `chmod` và Bash:

```bash
demo_dir=$(mktemp -d)
printf '%s\n' '#!/bin/sh' 'printf "LOCAL_DEMO_OK\n"' > "$demo_dir/lookup-demo-004"
chmod +x "$demo_dir/lookup-demo-004"

old_dir=$PWD
cd "$demo_dir"

# Thường không tìm được từ tên trần:
lookup-demo-004

# Gọi đúng tệp ở CWD:
./lookup-demo-004

cd "$old_dir"
```

Đầu ra điển hình của hai lời gọi:

```text
bash: lookup-demo-004: command not found
LOCAL_DEMO_OK
```

Nếu đã có một chương trình cùng tên trong `PATH`, lời gọi tên trần có thể chạy chương trình khác thay vì báo lỗi. Vì vậy, cần kiểm tra bằng `type -a lookup-demo-004` khi kết quả không như mong đợi.

Tệp mẫu có dòng **shebang** `#!/bin/sh` và được cấp quyền thực thi bằng `chmod +x`. Nếu thiếu quyền, `./lookup-demo-004` có thể báo `Permission denied`. Khi chạy xong, thư mục tạm còn trên đĩa để bạn kiểm tra; chỉ xóa khi đã xác định chính xác đó là thư mục được tạo cho bài thực hành.

## 5. Vì sao không nên thêm dấu `.` vào đầu PATH trên Unix?

Một cách ép Bash tìm CWD là thêm `.` vào `PATH`:

```bash
# Minh họa hành vi; KHÔNG khuyến nghị làm cấu hình mặc định
PATH=".:$PATH"
```

Khi đó, một tệp tên `git`, `python` hoặc `ls` tại thư mục đang mở có thể được chọn trước chương trình cùng tên ở thư mục hệ thống. Nếu bạn mở một thư mục tải về không đáng tin cậy và gọi lệnh quen thuộc, nguy cơ **chạy nhầm chương trình** tăng đáng kể.

Trên nhiều hệ Unix, một **thành phần rỗng** trong chuỗi `PATH` (chẳng hạn do dấu `:` ở đầu, cuối hoặc hai dấu `:` liên tiếp) cũng có thể được diễn giải là CWD. Khi kiểm tra, đừng chỉ tìm đúng dấu `.`; hãy lưu ý cả những mục rỗng.

**Cách an toàn hơn** là chỉ đưa các thư mục chương trình đáng tin cậy vào `PATH` và chủ động gọi `./tool` khi muốn chạy một tệp tại CWD. Tuy nhiên, `./` không bảo đảm tệp đáng tin cậy; hãy xem nguồn gốc và nội dung script trước khi chạy.

## 6. PowerShell: mặc định không tự chạy tệp trong CWD bằng tên trần

PowerShell trên Windows cũng thường yêu cầu **đường dẫn tường minh** đối với tệp chỉ có trong thư mục hiện tại. Ví dụ:

```powershell
Get-Location

# Chạy chương trình ngoài ở CWD:
.\helper.exe

# Chạy script trong CWD:
.\build.ps1
```

Nếu gõ `helper.exe` hoặc `build.ps1` mà không có `.\`, PowerShell có thể báo không tìm thấy lệnh dù tệp tồn tại ngay tại CWD. Trong một số trường hợp, PowerShell có thể gợi ý cách dùng `.\`.

Một điều cần phân biệt: nếu `.\build.ps1` được tìm thấy nhưng PowerShell báo **execution policy** hoặc lỗi về quyền, đó là vấn đề **cho phép chạy**, không còn là vấn đề **phân giải đường dẫn**. Không nên tắt chính sách chạy script toàn máy chỉ để sửa thông báo `command not found`.

Trong PowerShell, đường dẫn chứa khoảng trắng có thể được thực thi bằng toán tử `&`:

```powershell
$tool = 'C:\My Tools\build-tool.exe'
$inputFile = 'C:\Project Files\source.txt'
& $tool $inputFile
```

Nếu chương trình trong CWD tên là `My Tool.exe`, có thể gọi:

```powershell
& '.\My Tool.exe' 'input file.txt'
```

Chỉ ghi một chuỗi đường dẫn có nháy không tự biến chuỗi đó thành lời gọi chương trình. `&` cho biết cần **thực thi** đường dẫn hoặc lệnh đang được biểu diễn bằng một giá trị.

## 7. Command Prompt: thường tra cứu tệp trong CWD

**Command Prompt (`cmd.exe`) trên Windows thường tìm chương trình ngoài trong thư mục hiện tại khi gọi bằng tên trần.** Ví dụ trong CWD có tệp `build-tool.cmd`:

```bat
cd
build-tool
.\build-tool.cmd
```

Ở một phiên `cmd.exe` điển hình, cả hai cách gọi sau `cd` có thể thực thi cùng tệp. Lệnh `build-tool` phụ thuộc vào quy tắc tìm và phần mở rộng được chấp nhận; lệnh `.\build-tool.cmd` chỉ định tệp tương đối một cách rõ ràng.

So sánh:

| Tình huống | Bash trên Linux/macOS | PowerShell trên Windows | `cmd.exe` trên Windows |
| --- | --- | --- | --- |
| Gõ tên trần trong CWD | Thường không tìm CWD nếu không có trong `PATH` | Thường không chạy tệp chỉ có tại CWD | Thường có thể tìm tệp ngoài tại CWD |
| Chạy tệp ở CWD bằng đường dẫn | `./tool` | `.\tool.exe` hoặc `.\build.ps1` | `.\tool.exe` hoặc `.\build.cmd` |
| Chạy đường dẫn có khoảng trắng | `"./My Tool"` | `& '.\My Tool.exe'` | `".\My Tool.exe"` |
| Kiểm tra CWD | `pwd` | `Get-Location` | `cd` |

Đây là hành vi phổ biến của các **shell** trên, không phải một quy tắc chung cho mọi API tạo tiến trình Windows. Đặc biệt, không được suy luận “chạy trên Windows thì PowerShell tự tìm CWD” chỉ vì `cmd.exe` làm được.

## 8. PATHEXT: vì sao cmd.exe có thể bỏ phần mở rộng?

`cmd.exe` sử dụng biến môi trường `PATHEXT` cùng các quy tắc của nó để nhận diện một số phần mở rộng chương trình khi người dùng gọi tên không kèm đuôi tệp.

Trong Command Prompt:

```bat
echo %PATH%
echo %PATHEXT%
```

Giá trị thông thường có thể chứa:

```text
.COM;.EXE;.BAT;.CMD
```

Danh sách thực tế còn phụ thuộc cấu hình và có thể có thêm phần mở rộng. Nếu `.CMD` nằm trong danh sách được hỗ trợ, gọi `build-tool` có thể chạy `build-tool.cmd`. Nếu nhiều tệp có cùng tên gốc với các phần mở rộng khác nhau, thứ tự tra cứu có thể ảnh hưởng kết quả.

PowerShell trên Windows cũng có cơ chế nhận diện chương trình ngoài phù hợp nền tảng, nhưng còn có alias, function, cmdlet và thứ tự ưu tiên riêng. `PATHEXT` không làm PowerShell tự động thực thi mọi tệp trong CWD chỉ bằng tên trần.

Đừng áp dụng `PATHEXT` cho Bash trên Linux: một tệp có quyền và định dạng thực thi phù hợp có thể chạy mà không cần phần mở rộng `.exe` hay `.sh`.

## 9. Alias, function, builtin và cmdlet có thể che chương trình ngoài

Khi gõ `echo`, `cd`, `ls` hoặc `git`, không được mặc định đó là tên của tệp thực thi được tìm qua `PATH`.

Bash có **alias**, **function** và **builtin**. Kiểm tra:

```bash
type -a echo
type -a cd
type -a git
```

`echo` và `cd` thường có phiên bản builtin. `git` thường là chương trình ngoài, nhưng một alias hoặc function cùng tên có thể thay đổi cách lệnh được thực hiện.

PowerShell có alias, function, cmdlet, script và chương trình ngoài:

```powershell
Get-Command echo -All
Get-Command cd -All
Get-Command git -All
```

`echo` thường là alias của `Write-Output`, `cd` thường là alias của `Set-Location`. Những tên ấy không cần có `echo.exe` hay `cd.exe` trong `PATH`.

Command Prompt có các lệnh nội bộ như `cd` và `dir`. Cùng một tên có thể mang ý nghĩa khác giữa các shell, nên cách chẩn đoán phải bắt đầu từ việc xác định shell và **loại lệnh**.

## 10. Truy vết lệnh trong Bash: type, command -v, which

Một số công cụ thường dùng:

```bash
# Cho biết các cách Bash nhận diện tên lệnh
type -a python3

# Cách phân giải có ý nghĩa từ góc nhìn shell
command -v python3

# Tìm đường dẫn chương trình ngoài trong Bash
type -P python3
```

`command -v` có thể trả về tên builtin, alias, function hoặc đường dẫn tùy trường hợp. Do đó, **không phải mọi kết quả `command -v` đều là đường dẫn tệp thực thi**.

Công cụ `which` thường chỉ tìm theo `PATH`:

```bash
which python3
```

Nếu `which` là chương trình ngoài, nó có thể không biết alias hoặc function của phiên Bash hiện tại. Vì vậy, `which` có thể cho biết một tệp trong `PATH` nhưng không phản ánh toàn bộ cơ chế Bash đang sử dụng. Khi cần kết luận lệnh nào được chạy trong Bash, hãy ưu tiên `type -a`.

Bash còn có thể ghi nhớ vị trí chương trình đã tra cứu trong **bảng băm lệnh**:

```bash
hash
```

Khi có lý do nghi vị trí đã nhớ không còn phù hợp, có thể xóa cache lệnh:

```bash
hash -r
```

Việc cập nhật `PATH` thường cũng làm Bash bỏ các mục được ghi nhớ theo cơ chế của nó. `hash -r` không thể sửa lỗi nếu chương trình không được cài đặt hoặc thiếu quyền thực thi.

## 11. Truy vết lệnh trong PowerShell: Get-Command và where.exe

Trong PowerShell:

```powershell
Get-Command git -All

Get-Command git -All |
    Select-Object Name, CommandType, Source, Definition

Get-Command git -CommandType Application -All
```

`Get-Command` giúp phân biệt alias, function, cmdlet và chương trình ngoài, đồng thời thấy nhiều lựa chọn cùng tên khi dùng `-All`.

Trên Windows còn có tiện ích `where.exe`:

```powershell
where.exe git
where.exe build-tool
```

**Không xem kết quả `where.exe` là đáp án hoàn toàn tương đương với `Get-Command`.** `where.exe` thường tra cứu CWD và các thư mục tìm kiếm theo quy tắc của tiện ích Windows. Một tệp được `where.exe` tìm thấy trong CWD **chưa chắc** được PowerShell thực thi khi bạn chỉ gõ tên trần.

Trong PowerShell, từ `where` thường là alias của `Where-Object`. Khi muốn gọi tiện ích Windows, hãy viết chính xác `where.exe`. Đây là ví dụ rõ ràng cho việc hai tên trông giống nhau có thể trỏ đến **hai loại lệnh khác nhau**.

## 12. CWD không nhất thiết là thư mục chứa script

Giả sử trong Bash bạn đang ở `/home/user` và chạy script bằng:

```bash
./projects/demo/build.sh
```

Nếu script không tự thay đổi CWD, nhiều đường dẫn tương đối bên trong nó vẫn được phân giải từ `/home/user`, **không phải** `/home/user/projects/demo`. Vì vậy, lệnh trong script như `cat ./config.json` có thể đọc nhầm `/home/user/config.json` hoặc báo không tìm thấy tệp.

Một cách thường dùng trong Bash cho script chạy trực tiếp là xác định thư mục chứa tệp script:

```bash
script_dir=$(cd -- "$(dirname -- "$0")" && pwd)
printf 'Thư mục script: %s\n' "$script_dir"
```

Ví dụ tối giản này có giới hạn nếu script được `source`, được gọi qua symlink hoặc thông qua những cơ chế đặc biệt. Với chương trình cần hỗ trợ các trường hợp đó, hãy thiết kế cách lấy vị trí thực của script rõ ràng thay vì coi `$0` luôn là đường dẫn tuyệt đối.

Trong PowerShell, bên trong tệp `.ps1`, biến `$PSScriptRoot` thường chứa thư mục của script:

```powershell
Write-Output "CWD: $PWD"
Write-Output "Script directory: $PSScriptRoot"

$config = Join-Path -Path $PSScriptRoot -ChildPath 'config.json'
```

**`$PSScriptRoot` khác `$PWD`.** Nhờ phân biệt hai giá trị này, script có thể đọc tệp cấu hình đặt cạnh nó mà không phụ thuộc người dùng mở terminal từ thư mục nào.

## 13. Terminal, IDE và Run/Debug có thể có CWD khác nhau

Các chế độ thực thi trong IDE có thể dùng các nhánh tiến trình khác nhau:

```mermaid
flowchart TD
    A[IDE] --> B[Terminal tích hợp]
    A --> C[Run / Debug]
    A --> D[Build task]
    B --> E[Shell và lệnh thủ công]
    C --> F[Tiến trình ứng dụng]
    D --> G[Tiến trình build]
```

Terminal tích hợp có thể mở ở gốc workspace; cấu hình Run/Debug có thể đặt CWD tại thư mục con; build task có thể chỉ định đường dẫn làm việc riêng. Khi đó, `./tool` trong terminal và `./tool` trong task có thể là **hai tệp khác nhau**.

Để chẩn đoán, kiểm tra ngay tại **phiên đang lỗi**:

1. CWD: `pwd` trong Bash hoặc `Get-Location` trong PowerShell.
2. `PATH`: `printf '%s\n' "$PATH"` trong Bash hoặc `$env:PATH` trong PowerShell.
3. Tên và loại lệnh: `type -a tool` hoặc `Get-Command tool -All`.
4. Nếu chỉ Run/Debug hoặc build task lỗi, kiểm tra riêng cấu hình CWD, biến môi trường và đường dẫn chương trình của cách chạy đó.

Trong WSL, container hoặc SSH, shell có thể chạy trên hệ điều hành khác với giao diện IDE. Một đường dẫn Windows như `C:\Tools\...` không tự tương đương với đường dẫn Linux như `/usr/bin/...`.

## 14. Phân biệt lỗi tìm lệnh với lỗi thực thi

| Triệu chứng | Khả năng xảy ra | Cách kiểm tra |
| --- | --- | --- |
| Bash báo `command not found` với tên trần | Không phân giải được tên qua shell hoặc `PATH` | `type -a tool` và `printf '%s\n' "$PATH"` |
| `./tool` báo không tồn tại | Sai CWD hoặc tên/đường dẫn | `pwd`, `ls -l -- ./tool` |
| `./tool` báo `Permission denied` | Thiếu quyền thực thi, quyền thư mục hoặc bị giới hạn bởi hệ thống | `ls -l -- ./tool`, xem quyền và môi trường |
| Script có thật nhưng không chạy bằng `./script.sh` | Thiếu quyền thực thi hoặc shebang/trình thông dịch không phù hợp | Kiểm tra shebang, bit thực thi và cách chạy |
| `.\tool.exe` chạy nhưng tên trần không chạy trong PowerShell | PowerShell không tự tìm tệp chỉ có ở CWD | `Get-Command tool -All`, chỉ rõ `.\` |
| `.\build.ps1` được tìm nhưng báo policy | Script đã được tìm; có hạn chế khi thực thi | Đọc lỗi thực tế, kiểm tra chính sách |
| `cmd.exe` chạy tên trần còn PowerShell không | Hai shell có quy tắc tìm CWD khác nhau | Gọi tường minh `.\tool.cmd` trong PowerShell |
| Công cụ chạy phiên bản không mong muốn | Nhiều bản cài, alias/function hoặc thứ tự `PATH` | `type -a` / `Get-Command -All` |

Trên Unix, phần mở rộng `.sh` không tự cấp quyền thực thi. Nếu bạn dùng:

```bash
bash ./script.sh
```

thì chương trình được thực thi là **Bash**; `./script.sh` là tệp Bash đọc dưới dạng đối số. Tệp script cần đọc được nhưng không nhất thiết cần bit thực thi như khi chạy `./script.sh`. Hai cách chạy khác nhau về cơ chế, không nên xem cách thứ hai là phương thức bỏ qua mọi hạn chế an toàn.

## 15. Rủi ro an toàn: chạy nhầm chương trình cùng tên

Giả sử một thư mục dự án tải về có tệp `python.exe` hoặc `git.cmd` không rõ nguồn gốc. Trong một shell có cơ chế tìm CWD bằng tên trần, bạn có thể vô tình chạy tệp này khi gõ một lệnh quen thuộc.

Nguy cơ tương tự xuất hiện nếu trong Bash bạn thêm CWD hoặc một thư mục không đáng tin cậy vào **đầu `PATH`**. Khi có nhiều chương trình cùng tên, thứ tự tìm kiếm và loại lệnh được ưu tiên ảnh hưởng chương trình thực sự chạy.

Để giảm rủi ro:

- Không thêm `.` hoặc phần tử CWD rỗng vào đầu `PATH` như một thói quen.
- Chỉ dùng `./tool` hoặc `.\tool.exe` sau khi đã kiểm tra nguồn gốc và nội dung tệp thích hợp.
- Với công cụ hệ thống, kiểm tra đường dẫn thực tế bằng công cụ của shell trước khi thực thi nếu có nguy cơ tên trùng.
- Khi cần độ tin cậy cao, gọi đường dẫn tuyệt đối **đã được xác minh**, thay vì chỉ tin tên `git` hoặc `python`.
- Không coi `where.exe`, `which` hay việc một tệp có đúng tên là bằng chứng tệp an toàn.

Điều quan trọng: **đường dẫn tường minh thể hiện ý định chọn đúng tệp, không chứng minh tệp đó đáng tin cậy**.

## 16. Thực hành Windows: cùng một tệp trong PowerShell và cmd.exe

Trên **PowerShell chạy trực tiếp trên Windows**, có thể tạo một thư mục thử nghiệm với tên ngẫu nhiên. Các lệnh sau chỉ tạo tệp `.cmd` trong thư mục tạm, không sửa tệp dự án:

```powershell
$oldLocation = (Get-Location).Path
$demoDir = Join-Path $env:TEMP ('lookup-demo-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $demoDir | Out-Null

$demoFile = Join-Path $demoDir 'lookup-demo-004.cmd'
Set-Content -LiteralPath $demoFile -Value @('@echo off', 'echo LOCAL_DEMO_OK') -Encoding Ascii

Set-Location -LiteralPath $demoDir

# PowerShell thường không tìm chương trình chỉ có ở CWD bằng tên trần:
lookup-demo-004

# Gọi tường minh tệp ở CWD:
.\lookup-demo-004.cmd

# cmd.exe thường tìm tệp .cmd từ thư mục hiện tại:
cmd.exe /c lookup-demo-004

Set-Location -LiteralPath $oldLocation
```

Hai lời gọi cuối thường cùng in `LOCAL_DEMO_OK`. Lời gọi tên trần trong PowerShell thường báo không tìm thấy; nếu không, hãy kiểm tra alias, function hoặc tệp trùng tên trên `PATH`.

`cmd.exe` trong ví dụ nhận CWD phù hợp khi được PowerShell khởi chạy, nhưng **cơ chế tìm tên lệnh của nó khác PowerShell**. Thư mục thử nghiệm được giữ lại để bạn có thể kiểm tra; chỉ xóa sau khi xác nhận `$demoDir` đúng là thư mục vừa tạo.

## 17. Quy trình chẩn đoán một lệnh không chạy

Giả sử `tool` chạy ở terminal ngoài nhưng báo `command not found` hoặc `The term 'tool' is not recognized` trong terminal của IDE. Đừng sửa `PATH` ngay lập tức; hãy kiểm tra theo thứ tự:

1. **Xác định shell và môi trường đích:** Bash, PowerShell, Command Prompt, WSL, container hay SSH?
2. **Xác định CWD:** dùng `pwd` hoặc `Get-Location`; liệu tệp ở CWD hay thư mục khác?
3. **Xác định dạng lời gọi:** tên trần `tool` hay đường dẫn `./tool` / `.\tool.exe`?
4. **Kiểm tra loại lệnh:** alias, function, builtin, cmdlet hay chương trình ngoài? Dùng `type -a` hoặc `Get-Command -All`.
5. **Đối chiếu `PATH` và phần mở rộng:** kiểm tra danh sách thư mục, và `PATHEXT` nếu dùng cơ chế tìm lệnh Windows liên quan.
6. **Xem đường dẫn thực tế:** so sánh các kết quả tra cứu, lưu ý `where.exe` khác `Get-Command`.
7. **Đọc lỗi cụ thể:** phân biệt không tìm thấy, không có quyền thực thi, bị chặn bởi policy hoặc chương trình chạy rồi trả mã thoát lỗi.
8. **Kiểm tra nhánh khởi chạy:** nếu terminal chạy được nhưng Run/Debug không được, đối chiếu môi trường và CWD của chính tác vụ Run/Debug.

Khi cần lưu thông tin chẩn đoán, tránh in toàn bộ biến môi trường vì `PATH` hoặc các biến khác có thể chứa dữ liệu nội bộ. Không đưa token, mật khẩu hay giá trị bí mật vào log công khai.

## 18. Bài tập thực hành

**Bài 1 — CWD khác PATH.** Trong Bash, kiểm tra `pwd` và `PATH`. Vì sao tệp có thể tồn tại ở `./tool` nhưng gọi `tool` thất bại? Điều gì thay đổi nếu CWD nằm trong `PATH`?

**Bài 2 — Ba cách gọi.** Chọn một công cụ có sẵn và thử phân biệt tên trần, đường dẫn tương đối (khi thích hợp) và đường dẫn tuyệt đối. Cách nào phụ thuộc cơ chế tìm lệnh của shell?

**Bài 3 — Bash và PowerShell.** Nêu sự khác biệt giữa `./build-tool` và `.\build-tool.exe`, cả về dấu phân tách đường dẫn lẫn cách shell tìm chương trình.

**Bài 4 — PowerShell và cmd.exe.** Chạy ví dụ ở mục 16. Giải thích vì sao cùng `lookup-demo-004.cmd` có thể cần `.\` trong PowerShell nhưng tên trần lại chạy trong `cmd.exe`.

**Bài 5 — Lệnh nội bộ và chương trình ngoài.** So sánh kết quả `type -a echo` (Bash) hoặc `Get-Command echo -All` (PowerShell). Vì sao không thể xác định mọi lệnh chỉ bằng `PATH`?

**Bài 6 — Truy vết công cụ.** Trên Windows, so sánh `Get-Command` và `where.exe` khi có tệp cùng tên ở CWD. Công cụ nào diễn tả cơ chế phân giải của PowerShell?

**Bài 7 — Hai bản cài.** Khi hai thư mục `PATH` chứa các tệp thực thi trùng tên, hãy nêu cách kiểm tra bản nào được chạy và cách gọi chính xác bản đã được xác minh.

**Bài 8 — CWD của script.** Một script dùng `./config.json` nhưng bị chạy từ thư mục khác. Hãy giải thích lỗi và cách dùng đường dẫn xuất phát từ vị trí script thay vì CWD.

**Bài 9 — Tránh chạy nhầm.** Thư mục tải về chứa `python.exe` chưa kiểm chứng. Việc thêm CWD vào đầu `PATH` hoặc dùng shell tự tra CWD có rủi ro gì? Đề xuất cách kiểm tra nguồn chương trình trước khi chạy.

## 19. Ghi nhớ

- **Bash trên Unix thường không tự tìm CWD bằng tên trần**; muốn chạy tệp ở đây, dùng `./tool`.
- **PowerShell thường cần đường dẫn tường minh** như `.\tool.exe` hoặc `.\script.ps1` cho tệp chỉ nằm tại CWD.
- **Command Prompt thường có thể tìm ứng dụng ở CWD** và dùng `PATH` cùng những phần mở rộng trong `PATHEXT`; điều này không đồng nghĩa PowerShell có cùng cơ chế.
- **Tên trần có thể là alias, function, builtin hoặc cmdlet**, không nhất thiết là một tệp trong `PATH`.
- **CWD, thư mục chứa script và `PATH` là ba khái niệm khác nhau**; kiểm tra đúng tiến trình và shell khi gặp lỗi.
- **Đường dẫn tường minh không tự chứng minh tính an toàn**. Không đặt CWD hoặc thư mục không tin cậy lên đầu `PATH`.
- **Muốn biết chương trình nào được chọn, hãy dùng công cụ đúng shell**: Bash ưu tiên `type -a`, PowerShell dùng `Get-Command -All`, và hiểu giới hạn của `where.exe`/`which`.

Nắm vững quan hệ giữa **thư mục hiện tại** và **cơ chế tìm lệnh** sẽ giúp bạn chẩn đoán lỗi không tìm thấy chương trình, tránh chạy nhầm tệp và viết script có thể lặp lại trên Bash, PowerShell, Command Prompt cũng như trong IDE và hệ thống tự động hóa.
