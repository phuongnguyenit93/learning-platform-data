# Thứ tự phân giải tên lệnh theo từng shell

Khi nhập một dòng như `python --version`, `ls` hoặc `where something`, shell không nhất thiết gọi ngay một tệp thực thi cùng tên. Tên lệnh có thể trùng với **alias**, **hàm shell**, **lệnh nội tại**, **cmdlet** hoặc **chương trình bên ngoài**. Mỗi shell có quy tắc riêng để quyết định ý nghĩa của tên đó.

Trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, việc hiểu thứ tự phân giải tên lệnh là nền tảng cho thực thi lệnh an toàn: tìm đúng chương trình, cấu hình `PATH`, tránh sai lệch do quoting và alias, viết script Bash/PowerShell có thể kiểm tra được, cũng như chẩn đoán lỗi trong terminal, IDE và CI. Bài thuộc chương **Thực thi lệnh**, tập trung vào câu hỏi: **Khi nhiều đối tượng trùng tên, shell sẽ thực thi đối tượng nào và làm thế nào xác minh lựa chọn đó?**

## 1. Phân giải tên lệnh là gì?

Giả sử cùng tồn tại:

- Một alias tên `build`, viết tắt cho lệnh dài.
- Một hàm `build` do người dùng định nghĩa.
- Một chương trình `build` trong thư mục nằm trên `PATH`.

Với lệnh `build`, shell phải lựa chọn đối tượng sẽ chạy. Quá trình đó gọi là **command resolution** hoặc **command lookup**. Không nên nhầm nó với việc tìm **đường dẫn tệp**: alias, hàm và lệnh nội tại không nhất thiết là các tệp có thể tìm trên đĩa.

Một câu lệnh thường trải qua hai giai đoạn có liên quan nhưng khác nhau:

1. **Đọc và phân tích cú pháp:** shell nhận diện từ khóa ngôn ngữ, toán tử, quoting, cấu trúc pipeline và có thể mở rộng alias. Những thao tác này có thể xảy ra **trước** bước tìm chương trình.
2. **Phân giải lệnh và thực thi:** khi đã có một tên lệnh cần thực thi, shell tìm hàm, builtin/cmdlet hay executable theo quy tắc của chính nó; sau đó xử lý đối số, luồng vào/ra và mã thoát.

```mermaid
flowchart TD
    A["Người dùng nhập lệnh"] --> B["Shell phân tích cú pháp và quoting"]
    B --> C["Nhận diện từ khóa và alias theo quy tắc shell"]
    C --> D{"Tên được gọi là gì?"}
    D --> E["Hàm / builtin / cmdlet"]
    D --> F["Lệnh có đường dẫn rõ ràng"]
    D --> G["Chương trình tìm qua PATH"]
    E --> H["Thực thi"]
    F --> H
    G --> H
    H --> I["Đầu ra, lỗi và trạng thái hoàn tất"]
```

Sơ đồ chỉ diễn tả các bước khái niệm. **Thứ tự thực tế giữa các loại lệnh phụ thuộc shell** và đôi khi còn phụ thuộc chế độ hoạt động hoặc cấu hình.

### Một tên lệnh không đủ để xác định chương trình

| Dạng đầu vào | Ý nghĩa cần lưu ý |
| --- | --- |
| `git` | Tên chưa kèm đường dẫn: shell phải áp dụng thứ tự phân giải. |
| `./git` (Bash/Unix) | Đường dẫn tương đối rõ ràng: thực thi tệp tại thư mục hiện tại nếu được phép và đúng định dạng. |
| `/usr/bin/git` | Đường dẫn tuyệt đối Unix-like: bỏ qua việc tìm tên `git` trên `PATH`. |
| `.\git.exe` (PowerShell/Windows) | Đường dẫn tương đối rõ ràng tới ứng dụng trong thư mục hiện tại. |
| `C:\Tools\git.exe` | Đường dẫn tuyệt đối Windows; khi có khoảng trắng, sử dụng cú pháp quoting/phương thức gọi phù hợp. |

Việc chỉ rõ đường dẫn giúp tránh va chạm tên lệnh, nhưng **không tự bảo đảm tệp an toàn**, có quyền thực thi hoặc được truyền đối số chính xác.

## 2. Bash: alias, hàm, builtin và `PATH`

Trong **Bash mặc định** (không bật POSIX mode), có thể hiểu quá trình theo thứ tự:

| Lớp | Kiểm tra hoặc xử lý | Ví dụ |
| --- | --- | --- |
| 1. Cú pháp shell | Bash nhận diện từ khóa dành riêng tại vị trí cú pháp thích hợp; alias có thể được mở rộng **khi shell đọc lệnh**. Đây chưa phải bước tìm executable. | `if`, `for`, `case`; alias `ll`. |
| 2. Shell function | Với tên không chứa dấu `/`, Bash tìm hàm đã định nghĩa có cùng tên. | `deploy() { ...; }`. |
| 3. Shell builtin | Nếu không có hàm phù hợp, Bash tìm builtin. | `cd`, `printf`, `read`, `export`. |
| 4. Executable | Nếu không tìm thấy hàm/builtin, Bash tìm chương trình theo `PATH` và có thể dùng bảng nhớ đường dẫn (*hash table*). | `git`, `python3`. |

Nếu tên gọi **có dấu `/`**, chẳng hạn `./tool` hoặc `/opt/bin/tool`, Bash dùng đường dẫn đó để thực thi thay vì áp dụng quy trình tìm tên không kèm đường dẫn trên `PATH`.

> **Không nên diễn đạt “alias luôn đứng đầu danh sách lệnh” như một quy tắc thực thi thuần túy.** Alias được thay thế trong giai đoạn đọc cú pháp, không phải được gọi như một tiến trình hay hàm. Từ khóa dành riêng cũng được nhận diện theo ngữ cảnh cú pháp; chẳng hạn `if` mở đầu một cấu trúc điều kiện, không phải tên executable để tìm trên `PATH`.

### Alias trong Bash

Trong Bash tương tác, có thể tạo alias như sau:

```bash
alias lesson_list='ls -l'
type -a lesson_list
lesson_list
unalias lesson_list
```

Bash thay thế `lesson_list` bằng `ls -l` ở bước đọc lệnh. Mỗi lệnh nên đặt trên dòng riêng trong thí nghiệm này. Bash đọc và mở rộng alias trước khi thực thi, nên định nghĩa alias và dùng nó trong **cùng một đơn vị cú pháp đã được đọc sẵn** có thể không cho kết quả mong đợi.

**Đặc điểm quan trọng:** Bash mặc định **không mở rộng alias trong shell không tương tác** (chẳng hạn khi chạy file script bằng `bash script.sh`). Có thể bật `shopt -s expand_aliases` trước khi Bash đọc các lệnh cần mở rộng, nhưng trong script tự động hóa, hàm hoặc executable với đường dẫn được xác định rõ thường dễ kiểm tra hơn. Ngoài ra, alias chủ yếu áp dụng cho từ nằm ở vị trí tên lệnh; nó không thay thế mọi chuỗi văn bản trùng tên.

### Hàm có thể che khuất builtin

Chạy đoạn sau trong Bash. Cặp ngoặc tròn đặt phần thử nghiệm trong **subshell**, giúp không để lại hàm trùng tên trong phiên làm việc chính:

```bash
(
  printf() {
    builtin printf '%s\n' 'Đã chạy hàm printf'
  }

  type -a printf
  printf 'Dòng này không đi tới builtin'
  command printf 'Gọi builtin trực tiếp: %s\n' 'thành công'
)
```

Ở đây:

- `type -a printf` liệt kê nhiều đối tượng cùng tên mà Bash biết: hàm vừa tạo, builtin và có thể cả executable `printf` trên `PATH`.
- `printf ...` gọi **hàm** vì hàm có độ ưu tiên cao hơn builtin trong Bash mặc định.
- `builtin printf ...` gọi đích danh builtin; `command printf ...` **bỏ qua shell function** trong lúc phân giải. Với tên `printf`, nó sẽ gọi builtin sẵn có.
- Sau khi subshell kết thúc, định nghĩa hàm trong đó không ảnh hưởng tới phiên Bash cha.

Nếu muốn gọi **executable** `printf` thay vì builtin, hãy dùng đường dẫn thực tế đến executable đó (xác định bằng `type -P printf`), nếu máy có cài đặt.

### Công cụ xác định Bash sẽ chạy gì

```bash
type -a git
type git
command -v git
command -V git
type -P git
```

| Công cụ | Câu hỏi được trả lời |
| --- | --- |
| `type name` | Bash hiểu tên hiện tại là alias, hàm, builtin hay tệp nào? |
| `type -a name` | Có những ứng viên nào cùng tên? |
| `command -v name` | Tên lệnh được Bash nhận diện như thế nào? Kết quả có thể là đường dẫn hoặc mô tả alias/hàm/builtin. |
| `command -V name` | Mô tả rõ hơn về loại lệnh được tìm thấy. |
| `type -P name` | Đường dẫn executable tìm qua cơ chế tìm chương trình, không ưu tiên alias/hàm/builtin. |
| `hash`, `hash -t name` | Xem bảng các đường dẫn lệnh đã được Bash ghi nhớ, nếu có. |
| `hash -r` | Xóa các đường dẫn đã nhớ để Bash tìm lại khi cần. |

Nếu một chương trình không được cài, một số lệnh kiểm tra ở trên có thể trả trạng thái khác 0 hoặc không in đường dẫn; đó là kết quả hợp lệ, không có nghĩa công cụ kiểm tra bị lỗi.

Lệnh `which git` thường là **chương trình ngoài** và có thể chỉ dò `PATH`. Vì vậy, `which` không phải cách đáng tin cậy để xác định alias, hàm hoặc builtin mà Bash thực sự sẽ gọi. Khi cần biết độ ưu tiên trong Bash, ưu tiên `type` và `command -v`.

### `command`, `builtin` và đường dẫn cụ thể khác nhau thế nào?

```bash
command printf '%s\n' hello
builtin printf '%s\n' hello
/usr/bin/printf '%s\n' hello
```

Đoạn trên minh họa ba chiến lược:

- `command name` tránh việc gọi một shell function trùng tên, **nhưng vẫn có thể chọn builtin**.
- `builtin name` yêu cầu Bash thực thi builtin có tên đó; không phù hợp nếu tên chỉ là chương trình ngoài.
- `/usr/bin/printf` là một **đường dẫn ví dụ trên nhiều hệ Unix-like**; chỉ chạy được nếu tệp thực sự có tại vị trí này. Đường dẫn cụ thể chọn executable, không gọi hàm/builtin có cùng tên.

Dùng dấu gạch chéo ngược như `\printf` có thể ngăn alias expansion cho token đó, nhưng **không có nghĩa bỏ qua mọi hàm và builtin**. Đây là khác biệt quan trọng khi xử lý tên lệnh bị che khuất.

### Bộ nhớ đường dẫn và thứ tự `PATH` trong Bash

`PATH` là danh sách thư mục, thường được phân tách bằng dấu hai chấm trên Unix-like. Khi tìm executable theo tên, Bash kiểm tra các thư mục theo thứ tự quy định; đường dẫn sớm hơn thường thắng nếu có tên phù hợp. Bash có thể nhớ đường dẫn đã tìm thấy trong bảng hash để tăng tốc những lần gọi sau.

```bash
printf '%s\n' "$PATH"
type -a python3
hash
```

Việc thay đổi `PATH`, cài lại chương trình, hoặc thay đổi vị trí executable có thể khiến kết quả phân giải thay đổi. Hãy kiểm tra **thứ tự các thư mục trên `PATH`**, những alias/hàm đang tồn tại và đường dẫn đã nhớ, thay vì chỉ kiểm tra chương trình “có cài trên máy hay không”.

Việc đặt thư mục không đáng tin cậy hoặc thư mục hiện tại (`.`, kể cả thành phần rỗng trong một số cơ chế tìm đường dẫn POSIX) trước các thư mục hệ thống có thể khiến chương trình giả cùng tên được chạy ngoài ý muốn. Không thêm tùy tiện các thư mục nhận tệp từ nguồn không kiểm soát vào đầu `PATH`.

### Khi Bash chạy ở POSIX mode

Các *special builtins* của chuẩn POSIX có quy tắc ưu tiên khác so với thứ tự Bash thông thường. Khi bật `set -o posix` hoặc chạy Bash trong chế độ POSIX thích hợp, **special builtin** được tra trước hàm shell. Điều này giúp lý giải tại sao cùng một tên lệnh có thể hoạt động khác giữa `bash` thông thường và `sh`/shell tuân POSIX.

Ví dụ một số special builtins POSIX gồm `:`, `.`, `eval`, `exec`, `export`, `readonly`, `set`, `shift`, `trap`, `unset`. Các quy tắc về hiệu lực phép gán biến và lỗi của special builtins cũng có thể khác so với builtin thường.

## 3. PowerShell: alias → function → cmdlet → chương trình ngoài

PowerShell dùng **hệ thống lệnh thống nhất** gồm alias, function, cmdlet và lệnh bên ngoài. Khi gọi bằng tên không kèm đường dẫn, thứ tự ưu tiên khái quát là:

1. **Alias**: tên rút gọn ánh xạ tới lệnh khác.
2. **Function**: hàm PowerShell đã định nghĩa hoặc được nhập từ module.
3. **Cmdlet**: lệnh .NET do PowerShell hoặc module cung cấp.
4. **External command**: script và ứng dụng bên ngoài, ví dụ `.ps1`, `.exe` hoặc chương trình phù hợp trên hệ điều hành.

PowerShell có thể tự nạp module khi khám phá một lệnh; do đó việc import module, cấu hình session và phiên bản PowerShell có thể thay đổi những ứng viên đang hiện diện.

| Cách gọi | Loại thường gặp | Ghi chú |
| --- | --- | --- |
| `ls` | Alias trên nhiều cấu hình PowerShell Windows. | Đừng mặc định `ls` luôn là executable của Unix; kiểm tra bằng `Get-Command ls -All`. |
| `Get-ChildItem` | Cmdlet. | Là lệnh liệt kê file/thư mục chuẩn của PowerShell. |
| `Get-Date` | Cmdlet. | Có thể bị alias hoặc function trùng tên che khuất. |
| `git` | Ứng dụng bên ngoài nếu có cài và thấy qua `PATH`. | Có thể bị hàm hoặc alias tên `git` che khuất. |
| `./tool` hoặc `.\tool.exe` | Đường dẫn tương đối. | Chỉ đúng tệp theo đường dẫn tương ứng, nếu tồn tại và có thể chạy. |

### Tự tạo va chạm tên để thấy độ ưu tiên

Đoạn PowerShell dưới đây dùng tên thử nghiệm riêng và xóa các định nghĩa sau khi thực hành:

```powershell
function Invoke-ResolutionLesson {
    'FUNCTION được gọi'
}
Set-Alias -Name Invoke-ResolutionLesson -Value Write-Output

Get-Command Invoke-ResolutionLesson -All |
    Select-Object Name, CommandType, Definition

Invoke-ResolutionLesson 'ALIAS được gọi'
Remove-Item Alias:Invoke-ResolutionLesson
Invoke-ResolutionLesson
Remove-Item Function:Invoke-ResolutionLesson
```

Khi cả alias và function cùng tên tồn tại, `Get-Command -All` hiển thị cả hai. Lần gọi đầu chọn **alias** đến `Write-Output` và in `ALIAS được gọi`. Sau khi xóa alias, cùng tên đó chuyển sang **function**, in `FUNCTION được gọi`. Đây là minh chứng trực tiếp rằng việc gõ cùng một tên không bảo đảm gọi cùng một đối tượng.

Trong PowerShell, **script scope** khác với tiến trình: chạy `./script.ps1` thông thường vẫn trong tiến trình PowerShell hiện tại nhưng có phạm vi script riêng. Không suy luận rằng mỗi script PowerShell là một executable hay một tiến trình PowerShell con.

### Công cụ truy tìm lệnh trong PowerShell

```powershell
Get-Command git
Get-Command git -All
Get-Command Get-ChildItem -All
Get-Command git -CommandType Application -ErrorAction SilentlyContinue
Get-Alias
```

| Công cụ | Tác dụng |
| --- | --- |
| `Get-Command name` | Xác định lệnh mà PowerShell nhận diện theo tên tại thời điểm truy vấn. |
| `Get-Command name -All` | Liệt kê các lệnh trùng tên ở nhiều loại hoặc vị trí, giúp thấy đối tượng bị che khuất. |
| `Get-Command -CommandType Application` | Lọc ứng dụng bên ngoài, không lẫn alias, function hoặc cmdlet. |
| `Get-Alias` | Xem alias hiện có. |
| `Get-Command name \| Format-List *` | Khảo sát thuộc tính lệnh khi cần điều tra sâu, chẳng hạn loại lệnh và nguồn. |
| `$env:PATH` | Xem danh sách thư mục tìm chương trình bên ngoài mà tiến trình PowerShell đang dùng. |

Nếu gọi một tên từ PowerShell, **ưu tiên hỏi `Get-Command -All`**, vì tìm tệp trên đĩa không thể cho biết alias, function và cmdlet có cùng tên.

### Tránh nhầm alias với chương trình ngoài

PowerShell thường có alias `where` trỏ tới `Where-Object` trên Windows, trong khi Windows cũng có chương trình `where.exe` để tìm executable. Đây là hai lệnh khác mục đích:

```powershell
Get-Command where -All
Get-Command where.exe -All
where.exe python
```

`where.exe python` yêu cầu tên có phần mở rộng để nhắm rõ chương trình Windows (nếu chương trình có sẵn). Trong khi đó `where` riêng lẻ có thể được phân giải thành alias. **Kết quả của `where.exe` không bao gồm các alias, function hay cmdlet**; vì thế không dùng kết quả của nó để kết luận PowerShell chắc chắn sẽ chạy executable đó khi gõ tên trần.

Có thể gọi một cmdlet bằng tên kèm module, ví dụ:

```powershell
Microsoft.PowerShell.Management\Get-ChildItem
```

Cách này chỉ rõ nguồn cmdlet trong module và giúp tránh va chạm với alias/function đơn giản có cùng tên. Khi chạy executable theo đường dẫn chứa khoảng trắng, dùng **call operator** `&`:

```powershell
& 'C:\Tools\My App\runner.exe' --help
```

Đường dẫn `C:\Tools\My App\runner.exe` chỉ là ví dụ; thay bằng đường dẫn thực trên máy. Dấu nháy đơn tự nó chỉ tạo **chuỗi**, còn `&` mới yêu cầu PowerShell thực thi chuỗi đó như một lệnh.

### PowerShell không ngầm thực thi tệp trong thư mục hiện tại

Trên PowerShell, khi chương trình nằm ở thư mục hiện hành nhưng thư mục đó không có trên `PATH`, gõ tên trần thường **không đủ** để chạy nó. Hãy ghi rõ `.\tool.exe` trên Windows hoặc `./tool` trên Unix-like. Quy tắc này hạn chế tình trạng tệp có tên nguy hiểm nằm trong thư mục đang duyệt che khuất một chương trình mong muốn.

Việc tìm executable có thể phụ thuộc nền tảng: trên Windows có `PATHEXT` và quy tắc nhận diện phần mở rộng; trên Unix-like, tệp cần phù hợp cơ chế thực thi của hệ thống. Đừng suy diễn thứ tự giữa các tệp `.ps1`, `.cmd` và `.exe` chỉ từ tên: **hãy dùng `Get-Command -All` để xem các ứng viên thực tế**.

## 4. Đối chiếu thêm: POSIX `sh`, Zsh, Fish và Windows `cmd.exe`

Không có một thứ tự duy nhất đúng cho mọi shell. Các shell khác nhau về ngôn ngữ, tính năng alias, hàm, builtin và cách nhận diện chương trình bên ngoài.

| Shell | Quy tắc cần nhớ | Công cụ kiểm tra |
| --- | --- | --- |
| **Bash mặc định** | Alias mở rộng lúc đọc lệnh (khi được bật); sau đó hàm → builtin → executable qua `PATH`. | `type -a name`, `command -v name`. |
| **POSIX `sh`** | Từ khóa/cú pháp được nhận diện trước; special builtin có mức ưu tiên đặc biệt, sau đó function và các tiện ích khác theo quy tắc POSIX. Tính năng alias/hash cụ thể tùy shell triển khai. | `command -v name`; `type` nếu shell cung cấp. |
| **Zsh** | Alias có thể mở rộng khi đọc lệnh; hàm, builtin và executable được phân giải theo cơ chế của Zsh; còn hỗ trợ *global alias* làm thay đổi cả vị trí ngoài tên lệnh. | `whence -va name`, `type -a name`. |
| **Fish** | Function, builtin và executable được phân giải theo cơ chế Fish. Alias trong Fish thường được tạo dưới dạng function; *abbreviation* chủ yếu mở rộng khi nhập lệnh tương tác. | `type -a name`, `functions -q name`. |
| **PowerShell** | Alias → function → cmdlet → external command; module và session có thể ảnh hưởng tập lệnh khả dụng. | `Get-Command name -All`. |
| **Windows `cmd.exe`** | Lệnh nội tại được `cmd.exe` xử lý; chương trình ngoài được tìm qua tên, thư mục hiện tại và `PATH`, với phần mở rộng theo `PATHEXT`. Macro DOSKEY nếu có là cơ chế mở rộng khi nhập, không phải executable. | `where name`/`where.exe name` để dò file; `help` cho lệnh nội tại. |

### POSIX `sh` không nhất thiết là Bash

Trên hệ Unix-like, `/bin/sh` có thể trỏ đến `dash`, `ash`, Bash chế độ tương thích hoặc một shell khác. Khi viết script với shebang `#!/bin/sh`, không nên giả định có cú pháp hoặc tiện ích riêng của Bash như `[[ ... ]]`, `type -a`, `shopt` hay `BASH_SOURCE`.

Theo mô hình phân giải của POSIX, các **special builtins** (ví dụ `export`, `readonly`, `set`) có vị trí ưu tiên riêng so với hàm do người dùng khai báo; Bash mặc định và Bash POSIX mode có thể khác nhau ở điểm này. Hãy kiểm tra shell thực tế và cú pháp được nó hỗ trợ thay vì chạy ví dụ Bash nguyên xi với `sh`.

### Zsh và Fish không chỉ là “Bash đổi tên”

Trong Zsh, `whence -va ls` giúp xem những đối tượng có thể mang tên `ls`; Zsh còn có quy tắc alias riêng, bao gồm alias toàn cục có thể được mở rộng ngoài vị trí đầu lệnh. Trong Fish, `alias` tạo function wrapper và các *abbreviations* hoạt động lúc nhập tương tác; vì vậy tập alias được hiển thị và ý nghĩa của nó khác Bash.

```zsh
whence -va ls
```

```fish
type -a ls
functions -q ls; and echo 'Có function tên ls'
```

Các ví dụ được gắn rõ shell tương ứng: không sao chép cú pháp `functions -q` của Fish vào Bash, hoặc cú pháp `whence` của Zsh vào PowerShell rồi cho rằng chúng tương đương.

### `cmd.exe`: lệnh nội tại, thư mục hiện hành và `PATHEXT`

Trong Windows Command Prompt, các lệnh như `dir`, `cd` hoặc `set` là lệnh nội tại của `cmd.exe`; không thể kết luận chúng không tồn tại chỉ vì `where dir` không tìm thấy tệp `dir.exe`.

Khi nhập tên một chương trình ngoài mà không ghi đường dẫn, `cmd.exe` có thể tìm trong thư mục hiện tại trước các thư mục `PATH`. `PATHEXT` cho biết những phần mở rộng được coi là lệnh có thể gọi bằng tên không ghi extension, ví dụ `.COM`, `.EXE`, `.BAT`, `.CMD` theo cấu hình Windows. Chính sách và môi trường hệ thống có thể điều chỉnh hành vi tìm kiếm; hãy kiểm tra cấu hình thực tế thay vì giả định mọi máy giống nhau.

Trong cửa sổ `cmd.exe` có thể kiểm tra:

```bat
echo %PATH%
echo %PATHEXT%
where git
help dir
```

`where` tìm **tệp**, không phát hiện được các lệnh nội tại như `dir` hoặc macro nhập lệnh. Trong PowerShell, nếu muốn gọi công cụ `where` của Windows, dùng tên rõ ràng `where.exe` để tránh alias `where`.

## 5. Bảng so sánh những điểm dễ nhầm

| Tình huống | Bash | PowerShell | `cmd.exe` |
| --- | --- | --- | --- |
| Có alias và function cùng tên | Alias có thể được mở rộng lúc đọc lệnh trong ngữ cảnh được bật, sau đó Bash mới xét function. | Alias có ưu tiên cao hơn function. | Không có function shell kiểu Bash; macro DOSKEY nếu được định nghĩa có cơ chế riêng. |
| Function trùng builtin/cmdlet | Function thắng builtin trong Bash mặc định; lưu ý POSIX mode. | Function thắng cmdlet. | Lệnh nội tại được `cmd.exe` xử lý. |
| Gọi executable trong thư mục hiện tại | Viết `./tool` khi không muốn phụ thuộc `PATH`. | Viết `.\tool.exe` (Windows) hoặc `./tool` (Unix-like). | Thư mục hiện tại thường là một phần tìm executable với tên trần, tùy chính sách. |
| Chương trình ngoài trùng alias | Alias có thể thay đổi tên lệnh khi được mở rộng. | Alias thắng ứng dụng ngoài. | Kiểm tra lệnh nội tại và macro; sau đó cơ chế tìm file. |
| Lệnh để xem ứng viên trùng tên | `type -a name`. | `Get-Command name -All`. | `where name` chỉ xem ứng viên tệp. |
| Gọi builtin khi bị che khuất bởi function | `builtin name`. | Tùy tên cmdlet và module; có thể dùng tên đầy đủ `ModuleName\CommandName`. | Gọi cú pháp lệnh nội tại của `cmd.exe`. |
| `PATH` dùng để làm gì? | Tìm executable khi không được giải quyết ở các mức trước. | Tìm external command khi không được giải quyết ở các mức trước. | Tìm tệp thực thi ngoài theo cơ chế Windows. |

**Quan trọng:** “có cùng tên trên `PATH`” không đồng nghĩa “được ưu tiên hơn alias/function”. Ngược lại, ghi rõ đường dẫn executable có thể bỏ qua quá trình tìm tên trần, nhưng vẫn phải tuân thủ quyền hệ điều hành và quy tắc truyền đối số của shell.

## 6. Tình huống thực tế: tại sao chạy sai chương trình?

### Trường hợp 1: Gõ `python` nhưng vào sai phiên bản

Giả sử hệ thống có nhiều bản Python, một bản từ trình quản lý môi trường và một bản từ hệ thống. Kết quả phụ thuộc alias/hàm, thứ tự `PATH` và cách tìm executable:

**Bash:**

```bash
type -a python
command -v python
printf '%s\n' "$PATH"
python --version
```

**PowerShell:**

```powershell
Get-Command python -All |
    Select-Object Name, CommandType, Source, Definition
$env:PATH
python --version
```

Nếu tên `python` không tồn tại, các lệnh kiểm tra có thể trả lỗi “not found”; đó là dữ kiện cần ghi nhận. Nếu `Get-Command -All` liệt kê alias/hàm và nhiều executable, hãy kiểm tra lệnh đang ưu tiên. Trên Windows có thể gặp *App Execution Alias* hoặc stub dưới thư mục `WindowsApps`, nên tên ứng dụng hiện ra chưa chắc là bộ thông dịch mong muốn.

### Trường hợp 2: Script chạy khác terminal tương tác

Trong terminal Bash, người dùng định nghĩa alias để rút gọn một lệnh; nhưng file script chạy qua `bash script.sh` lại không nhận alias đó. Nguyên nhân là alias thường chỉ được mở rộng trong phiên tương tác theo mặc định; hơn nữa mỗi tiến trình shell chỉ có các định nghĩa và cấu hình mà nó đã nạp.

Giải pháp là xác định chính xác chương trình cần gọi, khai báo rõ hàm trong script hoặc dùng executable có đường dẫn/tên đủ cụ thể. Với PowerShell, lệnh sau khi import module cũng có thể khác phiên chưa import do hàm/cmdlet mới xuất hiện và thay đổi độ ưu tiên.

### Trường hợp 3: Lệnh có tên phổ biến bị che khuất

Trong PowerShell Windows, gõ `where` có thể gọi alias của `Where-Object`, còn trong `cmd.exe`, `where` thường gọi công cụ tìm file. Hai kết quả khác nhau là hệ quả của **quy tắc phân giải shell**, không nhất thiết do `PATH` sai.

Để tìm đúng ứng dụng Windows khi đang trong PowerShell, có thể gọi `where.exe`; để xem PowerShell hiểu tên lệnh thế nào, dùng `Get-Command where -All`. Tương tự, khi một function tên `git` được định nghĩa trong Bash, `type -a git` sẽ phát hiện tình trạng function che khuất executable `git`.

### Trường hợp 4: Đường dẫn từ môi trường không đáng tin cậy

Một script cần chạy công cụ hệ thống, nhưng `PATH` chứa thư mục do người khác ghi được ở đầu danh sách. Executable giả cùng tên có thể được chọn trước. Phòng ngừa bằng cách giới hạn `PATH` hợp lý, tránh thư mục làm việc/thư mục ghi công khai không kiểm soát trong danh sách tìm lệnh, kiểm tra nguồn executable và chỉ rõ đường dẫn chương trình khi môi trường yêu cầu tính xác định cao.

Đường dẫn tuyệt đối cũng cần được quản lý khi triển khai đa môi trường: đường dẫn cố định đúng trên một máy có thể không tồn tại trong container hoặc runner khác. Điều quan trọng là **quy trình xác định và kiểm chứng nguồn chương trình**, không phải luôn buộc mọi script phải chứa đường dẫn cố định.

## 7. Quy trình chẩn đoán một tên lệnh có vấn đề

Khi người dùng nói “máy có cài lệnh nhưng chạy sai/không tìm thấy”, hãy kiểm tra lần lượt:

1. **Đúng shell nào?** Xác định Bash, Zsh, Fish, PowerShell, POSIX `sh` hay `cmd.exe`. Một câu lệnh quen thuộc có thể khác nghĩa trong shell khác.
2. **Tên lệnh có bị phân giải thành alias/hàm/builtin/cmdlet không?** Dùng `type -a` trong Bash, `Get-Command -All` trong PowerShell, hoặc công cụ tương ứng.
3. **Có dùng đường dẫn rõ ràng không?** Nếu là tên trần, shell còn phải tìm qua các tầng ưu tiên. Nếu là `./tool` hay `.\tool.exe`, hãy xác minh tệp cụ thể.
4. **`PATH` và biến liên quan có đúng không?** Kiểm tra thứ tự thư mục, `PATHEXT` trên Windows khi thích hợp, và sự khác biệt môi trường giữa IDE/CI với terminal.
5. **Đối số và quoting có được phân tích đúng không?** Ví dụ tên file chứa dấu cách phải được quote theo cú pháp shell. Trong PowerShell, đường dẫn được quote cần toán tử `&` để gọi như lệnh.
6. **Quan sát đúng kết quả thực thi:** so sánh executable thực sự chạy, stderr và mã thoát; đừng xem việc `which`/`where` tìm được một file là bằng chứng file đó chắc chắn được shell ưu tiên.

Một tiện ích có thể **tồn tại trên máy** nhưng không nằm trong `PATH` của phiên hiện tại; hoặc tồn tại trên `PATH` nhưng bị alias/function cùng tên che khuất. Phân biệt hai trường hợp này thường rút ngắn đáng kể thời gian chẩn đoán.

## 8. Thực hành tự kiểm chứng

### Bài tập A — Bash phân giải function trùng builtin

Chạy trong Bash:

```bash
(
  echo() { builtin printf 'FUNCTION echo\n'; }
  type -a echo
  echo 'test'
  command echo 'test'
  builtin echo 'test'
)
```

Hãy giải thích vì sao hai dòng cuối khác dòng `echo 'test'`; xác định đối tượng được gọi ở từng trường hợp. Lưu ý đoạn này đặt trong subshell để function không tồn tại sau khi thực hành.

### Bài tập B — PowerShell phân giải tên trùng

Chạy trong PowerShell:

```powershell
function Invoke-ResolutionCheck { 'FUNCTION' }
Get-Command Invoke-ResolutionCheck -All
Set-Alias Invoke-ResolutionCheck Write-Output
Get-Command Invoke-ResolutionCheck -All
Invoke-ResolutionCheck 'ALIAS'
Remove-Item Alias:Invoke-ResolutionCheck
Invoke-ResolutionCheck
Remove-Item Function:Invoke-ResolutionCheck
```

Hãy quan sát thứ tự `Alias` và `Function` qua `Get-Command -All`, xác định vì sao đầu ra thay đổi khi xóa alias.

### Bài tập C — Phân biệt tên trần và đường dẫn

Không cần tạo executable mới. Chọn một chương trình **đã cài trên máy**, ví dụ `git`, rồi:

- Trong Bash, so sánh `type -a git` với `type -P git` và `command -v git`.
- Trong PowerShell, so sánh `Get-Command git -All` với `Get-Command git -CommandType Application`.
- Nếu có nhiều ứng viên, giải thích đối tượng nào sẽ được gọi khi gõ `git` và cách chỉ định đúng executable mong muốn.

Sau bài học, hãy ghi nhớ: **tên lệnh chưa xác định đầy đủ thứ được chạy**. Trước khi sửa `PATH` hoặc cài đặt lại công cụ, cần biết shell nào đang phân giải lệnh, có alias/hàm/builtin/cmdlet che khuất hay không, và danh sách executable thực tế là gì. Cách tiếp cận này làm cho script, pipeline và việc kiểm soát mã thoát trong Bash/PowerShell dễ dự đoán, an toàn và kiểm tra được hơn.
