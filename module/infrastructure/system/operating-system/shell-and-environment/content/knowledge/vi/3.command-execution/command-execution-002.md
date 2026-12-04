# Phân biệt từ khóa, alias, hàm, lệnh tích hợp và chương trình ngoài

Khi gõ `cd`, `ls`, `if`, `git` hay `Get-ChildItem`, bạn đều nhìn thấy kết quả trong terminal. Tuy nhiên, **không phải mọi tên vừa gõ đều là một chương trình độc lập**. Có tên là thành phần cú pháp của shell; có tên được thay thế bằng alias; có tên gọi hàm, lệnh tích hợp hoặc một tệp thực thi nằm trên đĩa. Hiểu đúng loại lệnh giúp bạn biết **ai diễn giải lệnh, lệnh được tìm ở đâu, có tạo tiến trình mới không và vì sao cùng một tên có thể chạy khác nhau**.

Trong chương **Thực thi lệnh** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này tập trung vào cách nhận diện và phân biệt năm nhóm thường gặp trong Bash và PowerShell; đồng thời đối chiếu với CMD. Kiến thức này là cơ sở để dùng đúng đường dẫn, quoting, biến môi trường, pipeline, mã thoát và viết script tự động hóa dễ kiểm tra.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích sự khác biệt giữa **từ khóa**, **alias**, **hàm**, **lệnh tích hợp** và **chương trình ngoài**.
- Xác định một tên lệnh hiện được shell giải quyết thành loại nào, kể cả khi nhiều loại trùng tên.
- Dùng `type`, `command -v` trong Bash và `Get-Command` trong PowerShell để kiểm tra trước khi chạy.
- Hiểu khi nào việc thực thi tạo tiến trình ngoài và khi nào lệnh có thể thay đổi chính phiên shell.
- Chẩn đoán các trường hợp lệnh chạy trong terminal nhưng không chạy trong script, hoặc có hành vi khác nhau giữa Bash, PowerShell và CMD.

## 2. Năm nhóm tên thường gặp khi gõ lệnh

| Nhóm | Bản chất | Ví dụ trong Bash | Ví dụ trong PowerShell |
| --- | --- | --- | --- |
| **Từ khóa (keyword)** | Từ thuộc ngữ pháp shell, dùng tạo cấu trúc điều khiển hay khai báo | `if`, `then`, `for`, `do`, `done`, `function` | `if`, `else`, `foreach`, `function`, `try` |
| **Alias** | Tên rút gọn ánh xạ tới nội dung hoặc lệnh khác | `alias ll='ls -l'` | `Set-Alias -Name list -Value Get-ChildItem` |
| **Hàm (function)** | Đoạn lệnh do người dùng hoặc môi trường định nghĩa và gọi theo tên | `greet() { printf 'Xin chào\n'; }` | `function Greet { 'Xin chào' }` |
| **Lệnh tích hợp (builtin/cmdlet)** | Chức năng do môi trường shell cung cấp, không cần gọi một chương trình hệ điều hành theo tên đó | `cd`, `export`, `read`, `printf` | `Set-Location`, `Get-ChildItem`, `Get-Command` (cmdlet) |
| **Chương trình ngoài** | Tệp chương trình hoặc script được shell tìm và khởi chạy | `git`, `python3`, `/usr/bin/grep` | `git.exe`, `python.exe`, `pwsh`, các script `.ps1` |

**Lưu ý thuật ngữ:** Trong Bash, *builtin* là một lệnh được triển khai ngay trong shell. PowerShell có **cmdlet** là lệnh do engine PowerShell thực thi, thường được viết bằng .NET; cmdlet không hoàn toàn đồng nghĩa với Bash builtin nhưng có vai trò tương tự trong việc cung cấp lệnh nội tại cho môi trường PowerShell. PowerShell còn có hàm, filter, script và các loại lệnh khác. Vì vậy, khi dùng tên gọi chung “lệnh tích hợp”, ta cần giữ đúng thuật ngữ riêng của từng shell.

Không thể xác định nhóm chỉ bằng cách nhìn tên. Chẳng hạn `echo` thường là builtin trong Bash, nhưng cũng có thể tồn tại tệp chương trình `echo` ngoài; `ls` thường là chương trình ngoài trong Unix nhưng lại có thể là alias tới `Get-ChildItem` trong PowerShell.

## 3. Từ khóa: một phần của ngữ pháp, không phải lệnh để tìm trong `PATH`

Từ khóa được shell nhận diện khi **phân tích cú pháp**. Chúng điều khiển cách shell hiểu các phần còn lại của câu lệnh:

```bash
# Bash: if, then, else, fi là từ khóa trong cấu trúc điều khiển
if [ -f "settings.conf" ]; then
  printf 'Có tệp cấu hình\n'
else
  printf 'Chưa có tệp cấu hình\n'
fi
```

Trong ví dụ này, `if`, `then`, `else`, `fi` là các từ khóa. Ngược lại, `[` **là một lệnh** (`test`), thường được Bash cung cấp dưới dạng builtin, dù cũng có thể tồn tại phiên bản ngoài. Bash còn có cấu trúc `[[ ... ]]` là từ khóa/ngữ pháp riêng, không tương đương hoàn toàn với `[ ... ]`.

PowerShell cũng nhận diện các từ khóa trước khi quyết định gọi lệnh:

```powershell
if (Test-Path -LiteralPath './settings.conf') {
    'Có tệp cấu hình'
} else {
    'Chưa có tệp cấu hình'
}
```

`if` và `else` là cú pháp PowerShell; `Test-Path` là cmdlet. **Không dùng `which if` hoặc tìm `if` trong `PATH`** để giải thích cấu trúc trên. Việc một chuỗi chữ là từ khóa cũng phụ thuộc vào vị trí cú pháp và shell đang dùng.

## 4. Alias: tên thay thế, nhưng Bash và PowerShell xử lý khác nhau

### 4.1. Alias trong Bash là phép mở rộng văn bản lúc đọc lệnh

Trong phiên Bash tương tác:

```bash
alias ll='ls -lh'

# Xem định nghĩa alias
alias ll

# Dùng alias (nếu môi trường có lệnh ls)
ll

# Xóa alias sau khi thực hành
unalias ll
```

Bash xem tên ở **vị trí lệnh** và có thể thay alias bằng nội dung đã định nghĩa *trước khi* thực thi. Vì vậy, `ll` không phải một tệp tên `ll` trên đĩa và không tạo thêm tiến trình chỉ để mở rộng alias; tuy nhiên, **lệnh được alias mở rộng tới** vẫn có thể gọi chương trình ngoài (ở ví dụ là `ls`).

Alias của Bash có một số giới hạn quan trọng:

- Chúng thường được bật trong **shell tương tác**; trong script Bash không tương tác, việc mở rộng alias mặc định bị tắt. Có thể bật qua `shopt -s expand_aliases`, nhưng viết hàm hoặc script thường rõ ràng hơn cho tự động hóa.
- Alias được mở rộng khi Bash **đọc và phân tích dòng lệnh**, không phải khi một chương trình ngoài đang chạy. Định nghĩa alias và dùng ngay trong cùng một cấu trúc đã được phân tích trước (ví dụ trong function hoặc một nhóm lệnh) có thể không cho kết quả mong đợi.
- Alias thay thế phần lệnh được nhận diện; nó **không phải hàm nhận tham số theo cú pháp riêng**. Khi cần tham số, điều kiện và xử lý lỗi, hãy định nghĩa hàm.
- Tên lệnh được quoting/escape (ví dụ `\ll`) không được mở rộng alias theo cách thông thường.

### 4.2. Alias trong PowerShell ánh xạ tên tới một command

```powershell
# Tạo alias cho cmdlet có sẵn
Set-Alias -Name list-demo -Value Get-ChildItem

# Xem alias trỏ tới đâu
Get-Alias list-demo

# Gọi command thông qua alias
list-demo

# Thu dọn alias vừa tạo
Remove-Item -LiteralPath Alias:list-demo
```

Khác Bash, alias PowerShell **tham chiếu tên lệnh khác**, chứ không thay thế một chuỗi cú pháp tùy ý. Vì vậy, không viết `Set-Alias -Name ll -Value 'Get-ChildItem -Force'` rồi mong nó tự gắn tham số `-Force`; nếu cần cố định tham số hoặc xây dựng luồng xử lý, hãy dùng **hàm**.

Ví dụ thông dụng trong nhiều phiên PowerShell là `cd` ánh xạ tới `Set-Location`, còn `ls` thường ánh xạ tới `Get-ChildItem`. Không giả định mọi alias luôn tồn tại: profile và phiên bản PowerShell có thể thay đổi chúng. Hãy hỏi chính phiên đang chạy bằng `Get-Alias` hoặc `Get-Command`.

## 5. Hàm: đặt tên cho chuỗi thao tác có thể tái sử dụng

Hàm được định nghĩa bên trong môi trường shell và được gọi như một lệnh. Hàm phù hợp khi bạn muốn gom logic, nhận tham số và thao tác trạng thái phiên hiện tại.

**Bash:**

```bash
greet_demo() {
  local person="${1:-bạn}"
  printf 'Xin chào, %s!\n' "$person"
}

greet_demo "Minh"
type -t greet_demo   # function
unset -f greet_demo  # Xóa hàm vừa tạo
```

**PowerShell:**

```powershell
function Greet-Demo {
    param([string]$Person = 'bạn')
    "Xin chào, $Person!"
}

Greet-Demo -Person 'Minh'
Get-Command Greet-Demo | Select-Object Name, CommandType
Remove-Item -LiteralPath Function:Greet-Demo
```

Điểm cần phân biệt:

- Trong Bash, **hàm chạy trong ngữ cảnh shell** (một số cấu trúc như pipeline có thể đặt đoạn thực thi vào subshell). Vì vậy, một hàm có thể đổi thư mục của phiên hiện tại bằng `cd`, đặt biến shell và dùng `return` để trả mã trạng thái.
- Trong PowerShell, **hàm** có thể gọi cmdlet, chạy chương trình ngoài và xuất đối tượng vào pipeline. Hàm có phạm vi biến (scope) riêng theo quy tắc PowerShell; muốn thay đổi trạng thái phiên bên ngoài cần hiểu rõ scope.
- Hàm thường chỉ có hiệu lực trong phiên đã định nghĩa hoặc nơi đã nạp script/profile chứa hàm. Không giả định một chương trình ngoài hoặc phiên mới tự nhìn thấy hàm hiện tại.

Lệnh ngoài có thể được gọi *từ bên trong* hàm; vì thế một tên là function **không đồng nghĩa** với việc toàn bộ hoạt động của hàm đều chạy mà không tạo tiến trình mới.

## 6. Lệnh tích hợp: do shell hoặc engine cung cấp

Một **builtin Bash** như `cd`, `read`, `export` hay `printf` được Bash triển khai trực tiếp. `cd` cần thay đổi thư mục hiện tại của chính shell; `export` thay đổi cách các biến môi trường được truyền cho tiến trình con. Một chương trình ngoài bình thường không thể tự đổi thư mục hiện tại hoặc môi trường của **shell cha** chỉ bằng cách thay đổi trạng thái tiến trình của chính nó.

```bash
# Kiểm tra Bash nhận diện các lệnh này như thế nào
type -t cd
type -t export
type -t printf

# Yêu cầu rõ lệnh tích hợp của Bash
builtin printf 'Dùng builtin: %s\n' 'thành công'
```

Một số tên vừa có builtin vừa có chương trình ngoài (chẳng hạn `printf`, `pwd`, `test`). Hai triển khai có thể khác tùy chọn hoặc hành vi. Khi cần đường dẫn tệp thực thi, dùng công cụ tra cứu riêng thay vì cho rằng mọi lệnh có cùng tên đều tương đương.

Trong **PowerShell**, các lệnh có sẵn ở dạng cmdlet thường mang tên `ĐộngTừ-DanhTừ`:

```powershell
Get-Command Set-Location | Select-Object Name, CommandType, Source
Get-Command Get-ChildItem | Select-Object Name, CommandType, Source
```

Kết quả `CommandType` của chúng thường là `Cmdlet`. Đối chiếu với `cd` hoặc `ls` bằng `Get-Command -All` sẽ cho thấy alias và cmdlet là **hai tầng tên gọi** khác nhau, dù cuối cùng có thể chạy cùng một chức năng.

## 7. Chương trình ngoài: tra đường dẫn rồi khởi chạy

**Chương trình ngoài** có tệp nằm trên hệ thống tệp. Với Bash, khi không tìm thấy định nghĩa được ưu tiên hơn, shell có thể tra các thư mục trong `PATH` để tìm tệp có thể thực thi. Ví dụ:

```bash
# Chỉ dùng khi máy đã cài git
type -a git
command -v git
git --version
```

Nếu Bash gọi tệp chương trình `git` từ `PATH`, hệ điều hành thường khởi chạy **tiến trình con** để chạy nó. Bash đợi hoặc quản lý tiến trình tùy cách gọi (foreground/background), rồi nhận trạng thái hoàn thành; mã thoát của lệnh gần nhất thường được xem qua `$?`.

```bash
git --version
printf 'Mã thoát gần nhất: %s\n' "$?"
```

Trong ví dụ trên, hãy hiểu rằng `printf` cũng là một lệnh: nếu bạn chạy lệnh khác trước khi đọc `$?`, trạng thái có thể đã đổi. Lệnh `git --version` chỉ là ví dụ kiểm tra ít tác động; giá trị mã thoát phụ thuộc kết quả thực thi thực tế.

**PowerShell** cũng có thể tìm chương trình ngoài trong `PATH`, nhưng sử dụng cơ chế gọi lệnh riêng:

```powershell
Get-Command git -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source

# Nếu có git, chạy chương trình và đọc trạng thái
git --version
$commandSucceeded = $?          # Ghi lại ngay cờ thành công của git
$nativeExitCode = $LASTEXITCODE  # Ghi lại mã thoát của git
"Thành công: $commandSucceeded; mã thoát: $nativeExitCode"
```

`$LASTEXITCODE` là mã thoát kiểu số của chương trình native gần nhất; `$?` là cờ thành công kiểu Boolean cho thao tác PowerShell, **không phải cùng kiểu dữ liệu với `$?` trong Bash**. Phải lưu `$?` ngay sau lệnh cần kiểm tra vì thực thi thêm một biểu thức/lệnh khác có thể làm nó thay đổi. Khi viết script kết hợp lệnh PowerShell và native command, cần chọn biến phù hợp với điều muốn kiểm tra.

Nếu bạn phải gọi **đúng một tệp cụ thể**, hãy chỉ ra đường dẫn rõ ràng:

```bash
# Bash: ví dụ dùng tệp local đã tồn tại và có quyền thực thi
./tool --help
```

```powershell
# PowerShell: gọi một chương trình trong thư mục hiện tại (nếu có tệp)
./tool.exe --help

# Với đường dẫn chứa khoảng trắng, dùng toán tử gọi &
& 'C:\Program Files\Example\tool.exe' --help
```

Những đường dẫn trên **chỉ là minh họa**, không mặc định tồn tại trên máy. Trong nhiều shell, gõ mỗi `tool` không bảo đảm chạy tệp `./tool`: cơ chế `PATH`, alias và lệnh trùng tên có thể quyết định kết quả. Ở PowerShell, cần chỉ rõ `./` hoặc `.\` để chạy tệp trong thư mục hiện tại khi thư mục này không có trong `PATH`.

## 8. Shell thực tế chọn lệnh theo thứ tự nào?

Khi nhận một dòng lệnh, shell phải phân tích cú pháp trước; sau đó mới giải quyết tên command. Một mô hình giản lược giúp hình dung:

```text
Nội dung người dùng nhập
        │
        ▼
Shell phân tích cú pháp, nhận diện từ khóa
        │
        ▼
Áp dụng cơ chế alias phù hợp với shell
        │
        ▼
Tra tên lệnh theo quy tắc ưu tiên của shell
        │
        ├── Hàm / cmdlet / builtin của shell
        │
        └── Tệp chương trình hoặc script
                    │
                    ▼
              Thực thi và nhận kết quả
```

### 8.1. Bash

Trong một phiên Bash thông thường, cách hiểu thực dụng là: **từ khóa và cấu trúc cú pháp** được xử lý lúc phân tích; **alias** (nếu được bật) được mở rộng khi đọc tên lệnh; sau đó việc tra cứu lệnh thường ưu tiên **function → builtin → tệp ngoài theo `PATH`**. Có ngoại lệ liên quan đến *POSIX mode*, *special builtin* và các cách gọi tường minh như `command`, `builtin` hoặc đường dẫn có `/`; đừng coi sơ đồ đơn giản là một quy tắc bất biến cho mọi chế độ Bash.

Các lệnh hữu ích:

```bash
# Xem tất cả cách Bash biết đến một tên
type -a printf
type -a ls

# Xem loại ưu tiên cho tên (alias/keyword/function/builtin/file)
type -t printf
type -t if

# Cách tra cứu di động trong shell POSIX; kết quả có thể là tên alias/hàm/builtin
command -v printf

# Chỉ tìm tệp thực thi theo PATH (lệnh riêng của Bash)
type -P printf
```

`command -v` **không bảo đảm kết quả là đường dẫn tuyệt đối**: một shell có thể trả lại tên builtin, alias hoặc function. `type -P` trong Bash chủ động tra tệp thực thi theo `PATH`; nếu có builtin trùng tên, nó vẫn có thể tìm ra bản chương trình ngoài.

Để quan sát việc trùng tên **mà không chỉnh lệnh hệ thống**, hãy thử trong Bash tương tác:

```bash
demo_order() { printf 'Đang gọi function\n'; }
alias demo_order='printf "Đang gọi alias\n"'

type -a demo_order
demo_order   # Alias được mở rộng trước khi tra function
\demo_order  # Dấu \ ngăn mở rộng alias; function được gọi

unalias demo_order
unset -f demo_order
```

Nếu chạy nguyên ví dụ trong một **script không tương tác**, alias có thể không được mở rộng; đó chính là lý do cần kiểm tra ngữ cảnh trước khi chọn alias làm thành phần của quy trình tự động.

Hai cách gọi chuyên biệt trong Bash:

```bash
# Bỏ qua shell function khi tra lệnh (vẫn có thể chọn builtin)
command printf '%s\n' 'ví dụ command'

# Yêu cầu một builtin Bash, không chạy function cùng tên
builtin printf '%s\n' 'ví dụ builtin'
```

`command` là builtin dùng trong tra cứu/thực thi lệnh; nó **không phải cơ chế vô hiệu hóa mọi alias ở mọi vị trí cú pháp**. Alias đã được mở rộng trong bước phân tích có thể tác động trước khi `command` được chạy. Khi cần xác minh chính xác, hãy xem `type -a` và dùng đường dẫn tường minh tới tệp ngoài nếu đó là mục tiêu.

### 8.2. PowerShell

Với các tên lệnh không chứa đường dẫn tường minh, PowerShell thường giải quyết theo thứ tự ưu tiên: **alias → function → cmdlet → external command** (script hoặc application theo các quy tắc tìm kiếm tương ứng). PowerShell không dùng phép mở rộng văn bản của alias như Bash.

```powershell
# Liệt kê mọi định nghĩa có cùng tên mà PowerShell tìm được
Get-Command -Name ls -All |
    Select-Object Name, CommandType, Definition, Source

# Phân biệt alias với cmdlet đích
Get-Alias -Name cd -ErrorAction SilentlyContinue
Get-Command -Name Set-Location

# Chỉ tìm chương trình ngoài, nếu có
Get-Command -Name git -CommandType Application -ErrorAction SilentlyContinue
```

`Get-Command -All` giúp thấy **các ứng viên trùng tên**, còn `Get-Command` thông thường biểu thị lệnh được ưu tiên theo quy tắc hiện hành. Với tệp cụ thể như `./tool.exe`, việc chỉ rõ đường dẫn có thể giúp tránh xung đột tên trong các alias và module.

**Ví dụ kinh điển:** Trong Windows PowerShell 5.1, `curl` thường là alias của `Invoke-WebRequest` nên cú pháp truyền tham số có thể khác `curl.exe`. Trong PowerShell hiện đại, alias này thường không còn mặc định. Hãy kiểm tra bằng `Get-Command curl -All`; trên Windows, có thể gọi `curl.exe` nếu cần chương trình native và máy có cài. **Không đoán theo tên `curl`**.

## 9. Cùng một từ, khác ý nghĩa giữa Bash, PowerShell và CMD

| Tên hoặc cú pháp | Bash | PowerShell | CMD |
| --- | --- | --- | --- |
| `cd` | Thường là builtin đổi thư mục | Thường là alias tới `Set-Location` | Lệnh nội bộ đổi thư mục |
| `ls` | Thường là chương trình ngoài; có thể có alias | Thường là alias tới `Get-ChildItem` | Không phải lệnh nội bộ chuẩn; có thể gọi chương trình ngoài nếu được cài |
| `type` | Builtin giúp xác định loại command | Thường là alias tới `Get-Content` | Lệnh nội bộ in nội dung tệp |
| `if` | Từ khóa điều khiển cú pháp | Từ khóa điều khiển cú pháp | Cấu trúc điều kiện do CMD diễn giải |
| `echo` | Thường là builtin; có thể có tệp ngoài | Thường là alias tới `Write-Output` | Lệnh nội bộ |
| `where` | Không phải công cụ tra command chuẩn của Bash | Thường là alias tới `Where-Object` | `where.exe` là chương trình tìm tệp thực thi trên Windows |

**CMD** có lệnh nội bộ như `dir`, `cd`, `echo`, `set` và cấu trúc điều khiển như `if`, `for`. CMD không có hệ thống hàm shell giống Bash hoặc PowerShell; trong batch có thể dùng subroutine `call :ten_nhan` nhưng cơ chế khác function. Tên rút gọn tạo bằng `doskey` là **macro dành cho dòng lệnh tương tác**, không vận hành giống alias Bash hay PowerShell trong mọi bối cảnh batch.

Trong CMD, `where.exe git` giúp tìm chương trình `git` có thể tìm thấy trên đường dẫn hiện tại/`PATH`; **nó không liệt kê các lệnh nội bộ** như `cd`. `help cd` là cách tham khảo cú pháp một builtin CMD. Trên Windows, `where.exe` có thể được gọi rõ tên từ PowerShell để tránh nhầm với alias `where`.

## 10. Khi nào lệnh tạo tiến trình mới và tác động tới phiên hiện tại?

Điều quan trọng không chỉ là tên lệnh, mà còn là **phạm vi thực thi**:

| Tình huống | Điều thường diễn ra | Hệ quả cần nhớ |
| --- | --- | --- |
| Bash thực thi `cd` builtin | Shell thay đổi thư mục hiện tại | Lệnh tiếp theo nhìn thấy thư mục mới |
| Bash gọi hàm chỉ chứa builtin | Thường chạy trong ngữ cảnh shell hiện tại | Hàm có thể đổi trạng thái shell; một số pipeline/subshell là ngoại lệ |
| Bash gọi `git` từ tệp thực thi | Hệ điều hành khởi chạy chương trình ngoài | Tiến trình ngoài không tự sửa môi trường shell cha |
| PowerShell gọi `Set-Location` | Cmdlet thao tác vị trí phiên PowerShell | Các lệnh tiếp theo dùng vị trí mới |
| PowerShell gọi ứng dụng native | Ứng dụng chạy như tiến trình ngoài | Theo dõi mã thoát bằng `$LASTEXITCODE` |
| Bash mở `bash` lồng nhau | Tạo phiên shell con | `cd` trong shell con không tự đổi thư mục shell cha sau khi `exit` |

Một số lệnh có thể tác động trạng thái của tiến trình cha **thông qua cơ chế riêng** (ví dụ shell chủ động nạp file với `source`/`.` trong Bash); điều này khác với việc một chương trình ngoài đơn thuần gán biến môi trường của chính nó.

Ví dụ thực hành với Bash:

```bash
# Chạy trong Bash tương tác; không cần tạo tệp nào
show_dir() { pwd; }

show_dir
cd ..
show_dir

# Dọn dẹp hàm tự định nghĩa
unset -f show_dir
```

Vì `cd` là builtin và `show_dir` là function, kết quả `pwd` của lần thứ hai phản ánh thư mục shell hiện tại đã thay đổi. Khi làm trên thư mục đang có công việc, bạn có thể dùng `pwd` để ghi nhận đường dẫn cũ rồi quay lại sau khi thực hành.

## 11. Phương pháp chẩn đoán khi một lệnh chạy bất thường

### Trong Bash

```bash
# Bước 1: Có những định nghĩa nào cho tên lệnh?
type -a tên_lệnh

# Bước 2: Bash đang ưu tiên loại nào?
type -t tên_lệnh

# Bước 3: Có chương trình ngoài nào cùng tên trong PATH?
type -P tên_lệnh
```

`tên_lệnh` ở đây là **chỗ giữ chỗ**: thay bằng tên thực tế như `git`, `ls` hoặc `printf`. Đừng gõ một cách máy móc vào shell rồi xem kết quả `not found` là lỗi hệ thống.

Nếu bạn muốn biết `PATH` của Bash, dùng `printf '%s\n' "$PATH"`. Khi một công cụ được cài mà shell chưa tìm thấy, hãy kiểm tra vị trí tệp thực thi, thứ tự thư mục trong `PATH` và việc shell đã nạp lại cấu hình hay chưa. Bash có thể lưu kết quả tra cứu lệnh ngoài trong bảng hash; `hash -r` có thể làm mới bảng này khi đường dẫn vừa thay đổi, nhưng chỉ nên dùng sau khi hiểu nguyên nhân.

### Trong PowerShell

```powershell
# Xem trùng tên và thứ tự nhận diện
Get-Command -Name 'git' -All -ErrorAction SilentlyContinue |
    Format-Table CommandType, Name, Source

# Xem riêng alias nếu nghi tên đã bị chuyển hướng
Get-Alias -Name 'git' -ErrorAction SilentlyContinue

# Xem các thư mục PATH đang được khai báo trong phiên hiện tại
$env:PATH -split [IO.Path]::PathSeparator
```

Trong PowerShell, dùng `Get-Command` để tra lệnh; đừng dùng `type` theo thói quen Bash, bởi `type` thường là alias để đọc nội dung tệp (`Get-Content`). Nếu lệnh trỏ tới chương trình ngoài nhưng chạy không được, xác minh `Source`/đường dẫn tệp và quyền thực thi. Với script `.ps1` trên Windows, **execution policy** cũng có thể ảnh hưởng tới việc chạy script; đó là một vấn đề khác với thứ tự phân giải tên.

### Những lỗi dễ nhầm

| Hiện tượng | Nguyên nhân có thể | Cách xử lý đúng hướng |
| --- | --- | --- |
| `ll` chạy trong terminal Bash nhưng không chạy trong script | Alias chỉ được bật cho phiên tương tác | Dùng function hoặc lệnh đầy đủ trong script |
| `curl` nhận tham số khác dự kiến ở PowerShell | Trùng alias/cmdlet với chương trình native | `Get-Command curl -All`; gọi đúng `curl.exe` khi có |
| `which` chỉ ra một tệp nhưng lệnh thực tế chạy hàm | `which` có thể chỉ tìm tệp trong `PATH` | Dùng `type -a` trong Bash hoặc `Get-Command -All` trong PowerShell |
| `git` báo không tìm thấy nhưng tệp có trên máy | `PATH` không chứa thư mục phù hợp hoặc sai tên gọi | Xem đường dẫn thực, quyền chạy và `PATH` của phiên đang dùng |
| `cd` trong chương trình con không đổi thư mục terminal | Tiến trình con không sửa trực tiếp trạng thái của shell cha | Gọi builtin/cmdlet trong shell hiện tại hoặc chủ động nạp script phù hợp |
| Đặt hàm trùng tên lệnh phổ biến rồi gọi ra kết quả lạ | Hàm hoặc alias đang được ưu tiên | Liệt kê tất cả định nghĩa và gọi bằng cách tường minh nếu cần |

## 12. Bài tập và lời giải gợi ý

**Bài tập 1 — Phân loại tên lệnh trong Bash.** Dự đoán loại của `if`, `cd`, `printf` và `git`; sau đó chạy:

```bash
type -t if
type -a cd
type -a printf
type -a git
```

**Gợi ý:** `if` là keyword; `cd` thường là builtin; `printf` có thể là builtin và có bản ngoài; `git` thường là tệp ngoài nếu đã cài. Kết quả từ chính phiên của bạn là căn cứ cuối cùng. Nếu `git` không có, việc không tìm thấy chỉ cho biết nó không có trong đường tìm kiếm hiện tại, không chứng minh máy chưa cài ở mọi vị trí.

**Bài tập 2 — Nhìn ra alias PowerShell.** Trong PowerShell, chạy:

```powershell
Get-Command cd -All
Get-Command Set-Location
Get-Command type -All
```

**Câu hỏi:** `cd` và `Set-Location` có phải hai tệp thực thi riêng không? `type` có cùng nghĩa với Bash không?

**Gợi ý:** `cd` thường là alias đến cmdlet `Set-Location`; `type` trong PowerShell thường là alias `Get-Content`, khác builtin `type` của Bash dùng nhận diện loại command.

**Bài tập 3 — Phân biệt alias và function.** Một script Bash có đoạn:

```bash
alias sayhi='printf "Xin chào\n"'
sayhi
```

**Câu hỏi:** Vì sao script không tương tác có thể báo `sayhi: command not found` dù gõ hai dòng đó trực tiếp trong Bash tương tác thì được?

**Gợi ý:** Bash không mặc định mở rộng alias trong script không tương tác. Hãy dùng function thay thế:

```bash
sayhi() { printf 'Xin chào\n'; }
sayhi
```

**Bài tập 4 — Chọn đúng lệnh để truy vết.** Một đồng nghiệp gõ `where git` trong PowerShell, nhận kết quả không giống `where.exe git` trong CMD. Hãy giải thích.

**Gợi ý:** `where` trong PowerShell thường là alias cho `Where-Object` để lọc đối tượng pipeline. `where.exe` là chương trình tra đường dẫn trên Windows. Kiểm tra bằng `Get-Command where -All` và gọi tên có phần mở rộng khi muốn sử dụng chương trình ngoài.

## 13. Những điều cần ghi nhớ

- **Từ khóa** là thành phần ngữ pháp được shell phân tích, **alias** đổi cách gọi một lệnh, **function** gói logic, **builtin/cmdlet** do môi trường shell cung cấp, còn **chương trình ngoài** được gọi từ tệp thực thi hoặc script.
- Bash và PowerShell có **cơ chế alias khác nhau**: Bash mở rộng văn bản trong lúc phân tích, PowerShell ánh xạ tên đến command.
- Thứ tự ưu tiên tên lệnh và nội dung `PATH` quyết định chương trình nào thực sự chạy. Khi cần biết chính xác, hãy kiểm tra trong **phiên đang thực thi**, bằng `type -a`/`type -t` hoặc `Get-Command -All`.
- Viết script an toàn và dễ kiểm tra đòi hỏi bạn chọn đúng loại lệnh, chú ý quoting, phạm vi biến và tiến trình, đồng thời kiểm tra mã thoát bằng cú pháp phù hợp với shell.
