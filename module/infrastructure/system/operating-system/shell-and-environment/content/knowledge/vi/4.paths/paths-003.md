# Thư mục người dùng và ý nghĩa của ký hiệu dấu ngã

Khi thao tác trong terminal, ta thường gặp các đường dẫn như `~/Documents`, `~/.ssh` hay lệnh `cd ~`. Dấu ngã **`~`** trong những ví dụ này thường liên quan đến **thư mục home (thư mục cá nhân) của người dùng**. Tuy nhiên, `~` không phải là ký hiệu đường dẫn mà mọi chương trình đều tự hiểu: việc chuyển nó thành đường dẫn thật thường do **shell hoặc thành phần xử lý đường dẫn** thực hiện theo những quy tắc cụ thể.

Bài thuộc chương **Đường dẫn** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là nắm chắc home directory, xác định đường dẫn trên Linux/macOS/Windows, hiểu tilde expansion trong Bash và khác biệt với PowerShell, `cmd.exe`; sau đó áp dụng đúng khi viết script, cấu hình biến môi trường, `PATH` và chạy lệnh trong CI, SSH, container.

## 1. Home directory là gì?

**Home directory** là thư mục được hệ thống hoặc quản trị viên gắn với tài khoản người dùng để lưu dữ liệu cá nhân, thiết lập và nhiều tệp cấu hình. Người dùng thường có quyền tạo, đọc, thay đổi các tệp trong home của chính mình, nhưng quyền cụ thể do hệ điều hành và chính sách bảo mật quyết định.

Các vị trí thường gặp:

| Môi trường | Đường dẫn minh họa | Ghi chú |
| --- | --- | --- |
| Linux | `/home/linh` | Nhiều bản phân phối Linux dùng `/home/<username>` cho người dùng thông thường. |
| macOS | `/Users/linh` | Thông thường là vị trí thư mục home của tài khoản. |
| Linux với tài khoản quản trị | `/root` | Home của `root` thường khác `/home/<username>`. |
| Windows | `C:\Users\Linh` | Thư mục hồ sơ người dùng (*user profile*) thường nằm ở đây. |
| Container/CI | Ví dụ `/root`, `/home/runner` hoặc đường dẫn được cấu hình riêng | Phụ thuộc image, user và cách khởi chạy tác vụ. |

Các đường dẫn trong bảng chỉ là **mẫu phổ biến**, không phải quy tắc bắt buộc. Home có thể nằm trên ổ đĩa khác, đường dẫn mạng, cấu hình quản lý tập trung, hoặc do quản trị viên đặt tại nơi khác. Vì vậy, trong script hãy **lấy home từ môi trường hoặc cơ chế hệ thống phù hợp** thay vì tự ghép `/home/` với tên người dùng.

### Phân biệt home với các thư mục dễ nhầm

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Home directory** | Vị trí cá nhân gắn với tài khoản của tiến trình. | `/home/linh`. |
| **Current working directory (CWD)** | Thư mục mà tiến trình hiện dùng làm điểm bắt đầu để giải quyết đường dẫn tương đối. | `/home/linh/projects/api`. |
| **Filesystem root** | Gốc hệ thống tệp hoặc gốc của một filesystem/provider. | `/` trên Unix-like, `C:\` của ổ C: trên Windows. |
| **Project root** | Thư mục gốc do dự án quy ước, thường chứa mã nguồn và cấu hình dự án. | `/home/linh/projects/api`. |
| **Script directory** | Thư mục chứa tệp script, có thể khác CWD và home. | `/opt/tools/scripts`. |

Không có quy tắc rằng khi mở terminal ta **luôn** đứng trong home: terminal, IDE, SSH, dịch vụ hoặc CI có thể chọn thư mục bắt đầu khác. Hãy kiểm tra CWD bằng `pwd` trong Bash hoặc `Get-Location` trong PowerShell.

Ví dụ, giả sử:

```text
/
└── home
    └── linh                 ← home
        ├── Documents
        ├── .ssh
        └── projects
            └── api          ← CWD nếu bạn đã cd vào đây
```

Ở đây, `~` có thể chỉ `/home/linh`, trong khi `.` chỉ `/home/linh/projects/api` và `..` chỉ `/home/linh/projects`. Ba ký hiệu này không đồng nghĩa.

## 2. Dấu `~` có nghĩa gì trong Bash?

Trong Bash, **tilde expansion** là bước mở rộng một **tiền tố dấu ngã không được quote** tại vị trí hợp lệ, thường là đầu một từ trong lệnh. Kết quả có thể là đường dẫn home của người dùng hiện tại, home của một tài khoản được chỉ định, hoặc một đường dẫn đặc biệt tương ứng với cú pháp tilde được hỗ trợ.

Ví dụ Bash, Linux hoặc macOS:

```bash
printf 'Tilde: %s\n' ~
printf 'HOME : %s\n' "$HOME"
pwd
cd ~
pwd
```

Trong một phiên Bash thông thường, cả `~` và `$HOME` thường cho ra đường dẫn home hiện tại; `cd ~` chuyển thư mục làm việc về đó. Tuy nhiên, **`~` là cú pháp do Bash mở rộng**, còn `HOME` là **biến môi trường/shell**. Chúng có các quy tắc xử lý khác nhau trong trường hợp quoting, gán biến và cấu hình đặc biệt.

### Những dạng tilde thường gặp trong Bash

| Cú pháp | Ý nghĩa trong Bash | Ví dụ |
| --- | --- | --- |
| `~` | Home hiện tại theo cơ chế tilde expansion của shell. | `printf '%s\n' ~` |
| `~/notes` | Tệp/thư mục `notes` bên dưới home. | `cd ~/notes` |
| `~username` | Home của tài khoản có tên `username` nếu hệ thống tra cứu được. | `printf '%s\n' ~root` |
| `~+` | Giá trị thư mục làm việc hiện tại qua `PWD`. | `printf '%s\n' ~+` |
| `~-` | Thư mục trước đó qua `OLDPWD`, nếu có. | `printf '%s\n' ~-` |

Các dạng `~+` và `~-` là tính năng của Bash và một số shell khác, không nên giả định dùng được trong PowerShell hoặc `cmd.exe`.

**Cẩn thận với `~username`:** phần `username` là tên tài khoản thật (ví dụ `root`), **không phải biến shell**. Bash tra cứu home qua cơ sở dữ liệu người dùng của hệ thống. Nếu tên không tồn tại hoặc không thể tra cứu, biểu thức có thể không được mở rộng như mong đợi; dùng lệnh kiểm tra trước khi chuyển thư mục. Điều này cũng có nghĩa `~alice` khác `~/alice`: dạng đầu là home của người dùng `alice`, dạng sau là thư mục tên `alice` bên trong home hiện tại.

### Dấu ngã không tự mở rộng ở mọi vị trí

Trong Bash, `~` chỉ được mở rộng khi xuất hiện tại vị trí thích hợp và không bị quote hoặc escape:

```bash
printf 'A: %s\n' ~
printf 'B: %s\n' '~/Documents'
printf 'C: %s\n' "~/Documents"
printf 'D: %s\n' "$HOME/Documents"
printf 'E: %s\n' ./~
```

Ý nghĩa của các dòng:

1. **A:** `~` đứng riêng, không quote: Bash mở rộng thành đường dẫn home.
2. **B:** `'~/Documents'` có dấu nháy đơn: in ra **chuỗi có ký tự dấu ngã**.
3. **C:** `"~/Documents"` có dấu nháy kép bao quanh `~`: cũng là chuỗi dấu ngã nguyên văn.
4. **D:** `"$HOME/Documents"`: biến `HOME` được mở rộng trong dấu nháy kép; đường dẫn có dấu cách vẫn là **một đối số**.
5. **E:** `./~`: dấu ngã không còn là tiền tố bắt đầu từ hợp lệ, nên thường là tên tệp/thư mục `~` tương đối với CWD.

**Điểm mấu chốt:** `cd "~/Documents"` thường thất bại nếu không thật sự có một thư mục tên `~` trong CWD. Hãy dùng `cd ~/Documents` hoặc **`cd "$HOME/Documents"`**.

Nếu tên thư mục có dấu cách, hai cách sau đều phù hợp trong Bash khi đường dẫn tồn tại:

```bash
cd ~/"My Projects"
cd "$HOME/My Projects"
```

Trong cách thứ nhất, phần `~` vẫn không được quote và có thể được Bash mở rộng; phần `"My Projects"` giữ dấu cách trong **cùng một đối số**. Trong cách thứ hai, dấu nháy kép bảo vệ toàn bộ đường dẫn sau khi mở rộng biến. Chỉ nên chạy các lệnh `cd` này nếu thư mục minh họa thực sự tồn tại trên máy.

### Gán biến: `~` và `$HOME` không giống nhau

Bash còn hỗ trợ tilde expansion tại vị trí hợp lệ trong một số phép gán biến:

```bash
data_dir=~/data
printf 'Gán không quote: %s\n' "$data_dir"

data_dir="~/data"
printf 'Gán có quote: %s\n' "$data_dir"

data_dir="$HOME/data"
printf 'Dùng HOME: %s\n' "$data_dir"
```

Với `data_dir=~/data`, Bash nhận diện tiền tố tilde trong phép gán và mở rộng. Với `data_dir="~/data"`, dấu ngã đã được quote nên thường giữ nguyên là ký tự `~`. Dùng `"$HOME/data"` cho một đường dẫn cần lưu thành biến rõ nghĩa và dễ kiểm soát.

Một số cú pháp gán có quy tắc tilde riêng, kể cả trong `PATH`, nhưng **không nên dựa vào cú pháp Bash trong các tệp cấu hình do ứng dụng khác tự đọc**.

## 3. `HOME`, `PWD` và vị trí hiện tại

Trong Bash:

- `HOME` thường chứa đường dẫn home dùng bởi shell và được truyền cho chương trình con nếu được export.
- `PWD` là đường dẫn thư mục làm việc hiện tại mà Bash ghi nhận.
- `OLDPWD` là thư mục làm việc trước đó, được cập nhật khi đổi thư mục theo những cơ chế thông thường.
- `cd` không có đối số thường chuyển về thư mục từ `HOME`; `cd -` trở lại thư mục trước đó.

Kiểm tra an toàn:

```bash
printf 'HOME   = %s\n' "$HOME"
printf 'PWD    = %s\n' "$PWD"
printf 'OLDPWD = %s\n' "$OLDPWD"
pwd
```

Giá trị `PWD` có thể chứa đường dẫn **logic** đi qua symbolic link, trong khi đường dẫn vật lý có thể khác. Trong Bash, `pwd -P` yêu cầu hiển thị đường dẫn vật lý; ví dụ `/home/linh/current` có thể là symlink đến một thư mục khác.

Không đồng nhất thông tin home gắn với **tài khoản hệ điều hành** và giá trị biến `HOME`: người gọi tiến trình có thể đặt lại `HOME`. Nếu biến đã bị thay đổi, `~` trong Bash thường dựa vào `HOME`; `~username` sử dụng thông tin tài khoản được tra cứu. Một script muốn biết “home mà shell đang sử dụng” và một công cụ quản trị muốn biết “home đã đăng ký của tài khoản” có thể cần hai cách xác định khác nhau.

## 4. Bash xử lý dấu ngã khi kết hợp với đường dẫn khác

### Đường dẫn tuyệt đối và tương đối

Giả sử home là `/home/linh` và CWD là `/home/linh/projects`:

| Biểu thức trong Bash | Kết quả mong đợi |
| --- | --- |
| `~` | `/home/linh` |
| `~/projects` | `/home/linh/projects` |
| `./notes.txt` | `/home/linh/projects/notes.txt` |
| `../notes.txt` | `/home/linh/notes.txt` |
| `/etc/hosts` | `/etc/hosts` (đường dẫn tuyệt đối) |
| `~/../linh` | `/home/linh/../linh` trước khi hệ thống chuẩn hóa đường dẫn |

Ký hiệu `~` giúp tìm điểm bắt đầu là home, còn `.`, `..` và dấu `/` quyết định các bước tiếp theo. Shell không nhất thiết chuẩn hóa toàn bộ đường dẫn ngay ở bước tilde expansion; việc theo symlink hay chuẩn hóa có thể tùy lệnh.

### Quoting, wildcard và tệp ẩn

```bash
printf 'Home = %s\n' ~
printf 'Home có quote = %s\n' "$HOME"
printf 'Một tệp cấu hình: %s\n' "$HOME/.bashrc"
```

Trong Bash, ký tự `*` và `?` có thể tạo **pathname expansion** (*globbing*) trong vị trí phù hợp. Ví dụ `~/Documents/*.txt` thường được Bash mở rộng tilde trước, sau đó tìm các tệp phù hợp với `*.txt`. Nếu không có tệp khớp, hành vi còn tùy cấu hình `nullglob`/`failglob` và shell đang dùng.

Dấu chấm ở đầu tên tệp, ví dụ `.bashrc` hoặc `.ssh`, thường khiến tên đó bị ẩn khỏi một số kiểu liệt kê mặc định trên Unix-like. **Dấu chấm mở đầu tệp ẩn và dấu ngã chỉ home là hai cơ chế khác nhau**: `~/.ssh` là thư mục `.ssh` nằm trong home, không phải cú pháp bảo mật đặc biệt.

Khi thao tác với đường dẫn có ký tự đặc biệt hoặc giá trị biến, quote đúng để tránh **word splitting** và glob ngoài ý muốn:

```bash
printf '%s\n' "$HOME/Documents"
test -d "$HOME/Documents" && printf 'Đã tồn tại thư mục Documents\n'
```

`test -d` chỉ kiểm tra thư mục, không tạo hay sửa dữ liệu. Trong ví dụ `~/Documents` không quote, tilde được mở rộng thành đường dẫn; nếu thành phần sau đó phức tạp hoặc có dấu cách, `"$HOME/..."` thường dễ đọc và đáng tin cậy hơn.

## 5. PowerShell: `~`, `$HOME` và user profile

PowerShell cũng hiểu `~` khi xử lý **đường dẫn home** trong ngữ cảnh hỗ trợ. Ví dụ:

```powershell
Get-Location
Resolve-Path ~
Set-Location ~
Get-Location
```

`Resolve-Path ~` cho biết vị trí home mà provider PowerShell có thể giải quyết; `Set-Location ~` chuyển vị trí làm việc tới home. Trên môi trường thông thường, home là thư mục tương ứng với **`$HOME`**, biến tự động chứa đường dẫn home của người dùng.

Điểm khác Bash là **không giả định PowerShell thực hiện tilde expansion như một bước mở rộng văn bản cho mọi đối số**. Quy tắc giải quyết `~` thuộc cách PowerShell xử lý path và provider; chương trình native nhận đối số chuỗi có thể không tự hiểu ký hiệu đó.

Để xây dựng một đường dẫn trong script PowerShell, thường ưu tiên biến `$HOME` và `Join-Path`:

```powershell
$HOME
Join-Path -Path $HOME -ChildPath 'Documents'
Join-Path -Path $HOME -ChildPath '.config'
```

`Join-Path` ghép các thành phần đường dẫn phù hợp theo provider, giúp tránh nối chuỗi đường dẫn thủ công khi viết mã đa nền tảng. Lưu ý: kết quả ghép **không bảo đảm thư mục đã tồn tại**.

### Trên Windows, `$HOME` và `$env:USERPROFILE`

Trong PowerShell trên Windows:

```powershell
"HOME automatic variable: $HOME"
"USERPROFILE environment: $env:USERPROFILE"
[Environment]::GetFolderPath('UserProfile')
Get-Location
```

Các giá trị này thường liên quan cùng một hồ sơ người dùng, nhưng không nên mặc định luôn giống nhau trong mọi phiên, môi trường dịch vụ hay cấu hình tài khoản. `$HOME` là biến tự động của PowerShell; `$env:USERPROFILE` là biến môi trường Windows; `[Environment]::GetFolderPath('UserProfile')` truy vấn vị trí hồ sơ người dùng qua API .NET/hệ điều hành.

Trong PowerShell chạy trên Linux/macOS, `$HOME` là đường dẫn home kiểu Unix-like. Cú pháp `$env:USERPROFILE` là của môi trường Windows và thường không phù hợp để lấy home trên Unix-like.

### Quoting trong PowerShell

```powershell
Write-Output '~'
Write-Output "~"
Write-Output "$HOME/Documents"
Join-Path $HOME 'My Projects'
```

Hai dòng đầu in **chuỗi ký tự dấu ngã**; chúng không yêu cầu PowerShell chuyển đến home hay ghép đường dẫn. Dòng ba nội suy biến `$HOME` trong chuỗi nháy kép. Dòng bốn ghép đường dẫn bằng cmdlet.

Ngay cả khi một cmdlet xử lý `~` như ký hiệu home, bạn cũng không nên viết một tham số chuỗi như `"~/file.txt"` và mặc định mọi API hoặc chương trình ngoài sẽ biến nó thành đường dẫn home. Khi có nghi ngờ, hãy giải quyết thành đường dẫn cụ thể trước khi truyền đối số:

```powershell
$configDir = Join-Path (Join-Path $HOME '.config') 'app'
$configPath = Join-Path $configDir 'settings.json'
Write-Output $configPath
```

Ví dụ này chỉ **in đường dẫn**, không tạo tệp. Ghép từng thành phần bằng `Join-Path` giúp mã hoạt động theo quy tắc đường dẫn của môi trường PowerShell đang chạy.

## 6. Windows Command Prompt: dấu `~` không phải home

Trong **`cmd.exe`**, gõ `~` không có ý nghĩa chung là home directory giống Bash. Để tham chiếu hồ sơ người dùng, môi trường Windows thường cung cấp `%USERPROFILE%`:

```bat
echo %USERPROFILE%
cd /d "%USERPROFILE%"
cd
echo ~
```

Lệnh `cd /d` có thể chuyển cả **ổ đĩa** lẫn thư mục, hữu ích khi home nằm trên ổ khác ổ hiện tại. Lệnh `echo ~` in ký tự `~`, không hiển thị home.

Trong batch, cú pháp có dấu ngã như `%~dp0` có vai trò **khác hoàn toàn**:

```bat
@echo off
echo Thu muc chua script: %~dp0
echo Ho so nguoi dung: %USERPROFILE%
```

Trong tệp batch, `%~dp0` sử dụng bộ sửa đổi tham số batch để lấy **ổ đĩa và đường dẫn của tham số `%0`**, vốn thường là đường dẫn tệp batch đang chạy. Nó **không phải** “thư mục home”. Kết quả có thể khác CWD, vì script có thể được gọi từ một thư mục khác.

Tương tự, vòng lặp `for` trong `cmd.exe` có các bộ sửa đổi `%%~fI` để lấy đường dẫn đầy đủ của một biến vòng lặp trong batch. Không áp dụng cách hiểu “dấu ngã = home” cho những cú pháp này.

## 7. So sánh nhanh Bash, PowerShell và `cmd.exe`

| Nhu cầu | Bash | PowerShell | `cmd.exe` |
| --- | --- | --- | --- |
| Về home | `printf '%s\n' ~` hoặc `printf '%s\n' "$HOME"` | `$HOME` hoặc `Resolve-Path ~` | `echo %USERPROFILE%` |
| Chuyển về home | `cd` hoặc `cd ~` | `Set-Location ~` | `cd /d "%USERPROFILE%"` |
| Tạo đường dẫn trong home | `"$HOME/Documents"` | `Join-Path $HOME 'Documents'` | `"%USERPROFILE%\Documents"` |
| Home người dùng khác | `~username` khi tra cứu được | Không dùng quy tắc `~username` của Bash làm mặc định | Không có quy tắc `~username` |
| Quote `~` | `"~"` và `'~'` ngăn tilde expansion | Chuỗi có `~` không tự biến thành home trong mọi ngữ cảnh | `~` chỉ là ký tự thông thường |
| Thư mục làm việc hiện tại | `pwd`, `$PWD` | `Get-Location` | `cd` |
| Thư mục chứa script | Cần xác định từ cách script được gọi, không đồng nhất `$PWD` | Có thể dùng `$PSScriptRoot` trong file script | `%~dp0` trong batch |

**Không sao chép nguyên biểu thức đường dẫn từ shell này sang shell khác.** Dù các shell đều có khái niệm home, cú pháp biến môi trường, quoting và quy tắc mở rộng đường dẫn khác nhau.

## 8. Khi `~` không được mở rộng: script, cấu hình và ứng dụng ngoài

Một lỗi phổ biến là ghi:

```text
~/data
```

vào tệp cấu hình JSON, YAML, `.env` hoặc tham số chương trình, rồi giả định mọi phần mềm sẽ hiểu đó là đường dẫn home.

**Tilde expansion không phải quy tắc của hệ thống tệp hay của JSON/YAML.** Nếu một ứng dụng có hỗ trợ `~`, đó là chức năng riêng của ứng dụng hoặc thư viện xử lý path mà nó sử dụng. Nếu không, chương trình có thể xem `~` là một ký tự trong tên đường dẫn.

Ví dụ với Bash:

```bash
printf '%s\n' ~/data
printf '%s\n' "~/data"
printf '%s\n' "$HOME/data"
```

Dòng đầu mở rộng tilde trước khi chạy `printf`. Dòng thứ hai truyền chuỗi `~/data` theo nghĩa đen. Dòng thứ ba truyền đường dẫn sau khi mở rộng `$HOME`. Cùng chuỗi hiển thị trong tài liệu, kết quả thực tế phụ thuộc **ai là thành phần phân tích**.

### Tại sao dấu ngã trong file cấu hình có thể gây lỗi?

Giả sử chương trình tự đọc một file có khóa `storage_path: "~/cache"`. Vì parser YAML không tự biết “home của người chạy” là gì, chương trình phải **chủ động** thực hiện tilde expansion. Nếu không, nó có thể cố truy cập thư mục tên `~` tương đối với thư mục làm việc.

Khi thiết kế ứng dụng hoặc tự động hóa, nên:

1. Tìm hiểu tài liệu của **chương trình nhận đường dẫn** để biết nó có hỗ trợ dấu ngã hay biến môi trường hay không.
2. Xác định home bằng cơ chế phù hợp trong ngôn ngữ/shell đang dùng.
3. Xây dựng đường dẫn thực tế trước khi truyền cho chương trình nếu công cụ đó không hỗ trợ tilde.
4. Kiểm tra đường dẫn cuối cùng bằng một lệnh chỉ đọc, rồi mới thực hiện thao tác ghi hoặc xóa.

### Dấu ngã với `sudo`, SSH và shell khác

Với Bash, phần không quote trong `sudo program ~/file` thường đã được **Bash của người gọi** mở rộng trước khi `sudo` chạy chương trình. Do đó `~/file` ở đây thường vẫn là tệp trong **home của người gọi**, ngay cả khi chương trình có quyền của người dùng khác.

Nếu một shell mới được khởi chạy bằng tài khoản khác, biểu thức `~` được xử lý **bên trong shell đó** có thể trỏ đến home khác. Giá trị `HOME`, cách `sudo` cấu hình môi trường và tài khoản thực thi đều ảnh hưởng kết quả. Không suy luận mục tiêu của `~` chỉ từ quyền mà chương trình đang có.

Qua SSH, cần phân biệt lệnh được xử lý ở máy **cục bộ** hay máy **từ xa**. Việc quote đúng quyết định shell nào nhìn thấy `~` và mở rộng nó; các công cụ truyền file như SCP/SFTP còn có quy tắc đường dẫn riêng theo phiên bản và chế độ hoạt động. Khi cần chính xác, kiểm tra đường dẫn ngay trên máy đích thay vì giả định mọi thành phần xử lý `~` giống nhau.

## 9. Home trong CI, container, WSL và dịch vụ hệ thống

Home directory là thuộc tính **theo người dùng và môi trường tiến trình**. Nó có thể khác rất xa giữa terminal cá nhân và hệ thống tự động hóa.

| Bối cảnh | Điều có thể xảy ra | Cách kiểm tra |
| --- | --- | --- |
| Terminal người dùng | Shell sử dụng `HOME` của người dùng đã đăng nhập. | Bash: `printf '%s\n' "$HOME"`. |
| Dịch vụ chạy dưới tài khoản riêng | Home của tài khoản dịch vụ có thể khác home cá nhân; có thể bị cấu hình đặc biệt. | Kiểm tra user đang chạy, biến môi trường và quyền trên đường dẫn. |
| Container | User có thể là `root` hoặc UID khác; `HOME` có thể do image/entrypoint đặt. | Kiểm tra `id`, `printf '%s\n' "$HOME"`, thư mục làm việc. |
| CI runner | Home thường thuộc tài khoản runner; mỗi job hoặc executor có thể chọn nơi khác. | In thông tin home và CWD không nhạy cảm trong job. |
| WSL | `~` trong Bash của WSL thường là **home Linux**, không phải `C:\Users\...`. | So sánh `echo "$HOME"` trong WSL và `$HOME` trong PowerShell Windows. |
| PowerShell trên Linux | `$HOME` mang đường dẫn Unix-like của tài khoản chạy PowerShell. | `$HOME` và `Get-Location`. |

Trong WSL, ổ đĩa Windows có thể được mount dưới đường dẫn như `/mnt/c` theo cấu hình phổ biến. Không được mặc định đường dẫn Windows và Linux là cùng một chuỗi: dấu phân cách, filesystem, quyền và ký tự hợp lệ có thể khác nhau.

Nếu CI báo “không tìm thấy file trong `~/cache`” mà script chạy tốt trên máy cá nhân, hãy kiểm tra **ai đang mở rộng dấu ngã**, **tài khoản nào đang chạy** và **home thực tế trong runner**. Tương tự, cấu hình `PATH=~/bin:...` trong một shell có thể không được mở rộng khi chuỗi đó được đọc trực tiếp từ hệ thống cấu hình khác.

## 10. An toàn khi dùng home trong script

Home thường chứa dữ liệu và cấu hình cá nhân. Các đường dẫn như `~/.ssh` có thể chứa khóa hoặc thông tin cấu hình nhạy cảm; `~/.config` có thể chứa token ứng dụng. Biết vị trí của chúng không đồng nghĩa nên liệt kê hoặc ghi toàn bộ nội dung ra log.

Khi script có thao tác nguy hiểm trên đường dẫn trong home, nên thực hiện các bước kiểm tra:

- **Không giả định biến home luôn hợp lệ:** trong môi trường thiếu cấu hình, `HOME` có thể rỗng hoặc trỏ tới nơi không tồn tại.
- **Quote đường dẫn chứa biến:** dùng `"$HOME/subdir"` trong Bash và cú pháp ghép đường dẫn phù hợp trong PowerShell.
- **Không tin chuỗi `~` đã được mở rộng:** chỉ shell hoặc thư viện có hỗ trợ mới xử lý nó.
- **Đừng chạy xóa dữ liệu khi chưa xác nhận đường dẫn:** kiểm tra và in ra đường dẫn đích một cách an toàn trước khi thực hiện thao tác không đảo ngược.
- **Không đưa home hay thư mục có thể ghi tùy ý vào `PATH` một cách thiếu kiểm soát:** executable trùng tên có thể được chọn ngoài dự tính.

Ví dụ kiểm tra home **chỉ đọc** trong Bash:

```bash
if [ -z "$HOME" ] || [ ! -d "$HOME" ]; then
  printf 'HOME không hợp lệ hoặc thư mục không tồn tại\n' >&2
else
  printf 'HOME đang dùng: %s\n' "$HOME"
fi
```

Trong PowerShell:

```powershell
if ([string]::IsNullOrWhiteSpace($HOME) -or
    -not (Test-Path -LiteralPath $HOME -PathType Container)) {
    Write-Error 'Không xác định được thư mục home hợp lệ.'
} else {
    "HOME đang dùng: $HOME"
}
```

Các ví dụ chỉ kiểm tra trạng thái; chúng không tạo, sửa hoặc xóa dữ liệu người dùng.

## 11. Bài thực hành kiểm chứng

### Bài 1 — Xác định `~` và `$HOME` trong Bash

Chạy từng lệnh trong Bash:

```bash
printf 'A=[%s]\n' ~
printf 'B=[%s]\n' "$HOME"
printf 'C=[%s]\n' "~/Documents"
printf 'D=[%s]\n' "$HOME/Documents"
printf 'E=[%s]\n' ./~
```

Trả lời: Dòng nào chứa đường dẫn tuyệt đối thực tế? Dòng nào giữ ký tự `~`? Tại sao quote trong C khác với quote trong D? Nếu home có dấu cách, dòng nào an toàn khi dùng như một đối số đường dẫn?

### Bài 2 — So sánh home, CWD và thư mục trước đó

Trong Bash, chạy:

```bash
printf 'HOME=%s\n' "$HOME"
printf 'PWD=%s\n' "$PWD"
printf 'OLDPWD=%s\n' "$OLDPWD"
printf 'Dấu ngã hiện tại: %s\n' ~
printf 'Tilde plus: %s\n' ~+
```

Nếu `OLDPWD` đã có giá trị, thử `printf '%s\n' ~-`. So sánh khi bạn đang ở home và khi đang ở một thư mục dự án. Giải thích vì sao `~` và `~+` có thể khác nhau.

### Bài 3 — So sánh các shell trên Windows

Trong **PowerShell**:

```powershell
"HOME = $HOME"
"USERPROFILE = $env:USERPROFILE"
"PWD = $(Get-Location)"
Resolve-Path ~
Join-Path $HOME 'Documents'
```

Trong **Command Prompt**:

```bat
echo USERPROFILE=%USERPROFILE%
echo Current directory=%CD%
echo Tilde=~
```

Đối chiếu: shell nào hiểu `~` như ký hiệu home trong ngữ cảnh đường dẫn? Shell nào chỉ in ra dấu ngã? Vì sao `HOME` và CWD có thể khác nhau?

### Bài 4 — Xử lý tình huống cấu hình

Một đồng nghiệp gửi đường dẫn `"~/reports/output.csv"` cho một ứng dụng đọc cấu hình JSON. Ứng dụng báo không tìm thấy file, dù trong terminal Bash lệnh `ls ~/reports/output.csv` có thể truy cập được. Hãy xác định:

1. Thành phần nào thực hiện tilde expansion ở lệnh Bash?
2. Vì sao chuỗi trong JSON chưa chắc được mở rộng?
3. Làm thế nào xác định đường dẫn tuyệt đối đúng theo tài khoản chạy ứng dụng?
4. Nếu ứng dụng chạy trong CI/container, phải kiểm tra thêm biến và người dùng nào?

**Kết quả cần đạt:** bạn xác định được home thực tế, phân biệt `~` với `HOME`/`$HOME`/`%USERPROFILE%`, biết khi nào quoting ngăn tilde expansion trong Bash, và không nhầm cú pháp của Bash với PowerShell hoặc `cmd.exe`. Khi viết script, hãy luôn xác định **ai xử lý đường dẫn, tiến trình chạy dưới tài khoản nào và đường dẫn cuối cùng trỏ tới đâu** trước khi thao tác với dữ liệu.
