# Vai trò của command, type, Get-Command và công cụ tra cứu tương ứng

Khi người dùng gõ `git`, `python`, `cd` hoặc `ls`, shell cần xác định tên đó đại diện cho **chương trình bên ngoài**, **lệnh nội bộ**, **hàm**, **alias** hay loại lệnh khác. Tên giống nhau không bảo đảm hai máy hoặc hai shell thực thi cùng một thứ. Trong các tác vụ tự động hóa, hiểu cách phân giải tên lệnh giúp tránh chạy nhầm phiên bản, chẩn đoán `PATH` chính xác và phát hiện phụ thuộc trước khi chạy script.

Trong chương **Thực thi lệnh** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học tập trung vào ba công cụ: **`command` và `type` của Bash**, cùng **`Get-Command` của PowerShell**. Ta cũng đối chiếu chúng với `which`, `where.exe`, `Get-Alias` và một số công cụ tra cứu khác.

## 1. Tại sao phải tra cứu lệnh trước khi thực thi?

Hãy xem hai dòng Bash:

```bash
git --version
printf 'Hello\n'
```

`git` thường là một executable được tìm trong `PATH`, nhưng `printf` là builtin của Bash và trên nhiều hệ điều hành còn có bản executable riêng. Nếu người dùng định nghĩa hàm hoặc alias cùng tên, cách shell xử lý có thể thay đổi.

Các câu hỏi quan trọng là:

- **Lệnh có được shell hiện tại nhận diện không?** Điều này khác với việc gói phần mềm có được cài trên máy hay không.
- **Lệnh thuộc loại gì?** Alias, function, builtin, keyword, cmdlet hay executable?
- **Đích nào được chọn trước?** Có thể có nhiều executable cùng tên trong các thư mục `PATH` khác nhau.
- **Tên được tìm thấy có chạy thành công không?** Phân giải tên chỉ là bước đầu; quyền, interpreter, thư viện và tham số vẫn có thể làm lệnh lỗi.

Sơ đồ khái quát:

```text
                 Người dùng / script
                         |
                         v
                    Nhập tên lệnh
                         |
                         v
               Shell phân tích cú pháp
                         |
             +-----------+-----------+
             |                       |
             v                       v
     Alias / keyword           Tên lệnh thông thường
     theo quy tắc shell               |
                                     v
                             Function / builtin
                                     |
                           nếu cần tìm bên ngoài
                                     |
                                     v
                              Tìm theo PATH
                                     |
                                     v
                              Chạy chương trình
```

Sơ đồ chỉ minh họa **các loại phân giải**, không phải thứ tự tuyệt đối cho mọi shell. Bash nhận diện keyword và mở rộng alias ở giai đoạn phân tích cú pháp; PowerShell có cmdlet và quy tắc khác. Lệnh chứa dấu `/` trên Unix hoặc đường dẫn rõ ràng trên Windows thường không cần tìm theo `PATH` như tên đơn.

## 2. `command` trong Bash: kiểm tra tên lệnh và bỏ qua hàm

`command` là tiện ích/builtin của shell. Ba cách dùng chính:

| Cú pháp | Tác dụng | Tình huống dùng |
| --- | --- | --- |
| `command -v ten` | In dạng ngắn cách shell nhận diện `ten` và trả mã thoát thành công nếu tìm thấy | Kiểm tra lệnh có sẵn trong script |
| `command -V ten` | Mô tả chi tiết hơn tên được phân giải thành gì | Chẩn đoán thủ công |
| `command ten tham_so` | Thực thi lệnh nhưng bỏ qua hàm shell trùng tên khi tìm đích | Tránh hàm che builtin hoặc chương trình |

Ví dụ:

```bash
command -v git
command -v printf
command -v cd
command -V git
command -V cd
```

Đầu ra phụ thuộc hệ thống. `command -v git` có thể in `/usr/bin/git`, còn `command -v cd` có thể chỉ in `cd` vì `cd` là builtin. `command -V` thường đưa mô tả rõ hơn, nhưng **không có định dạng văn bản ổn định để parse trong script**.

### 2.1. Dùng mã thoát của `command -v`

```bash
if command -v git >/dev/null 2>&1; then
  printf 'git da duoc nhan dien\n'
else
  printf 'ERROR: khong tim thay git\n' >&2
  exit 127
fi
```

`>/dev/null` ẩn đầu ra chuẩn và `2>&1` chuyển cả lỗi sang cùng đích. Câu lệnh `if` dùng **mã thoát**: thông thường `0` nghĩa là tên lệnh được phân giải; giá trị khác `0` báo không tìm được. Đây là mẫu thích hợp cho việc kiểm tra phụ thuộc.

**Giới hạn:** `command -v` có thể nhận diện một **alias, function hoặc builtin**. Vì vậy, nó **không bảo đảm** tên được tra cứu là một tệp executable thực tế, cũng không chứng minh lệnh sẽ chạy thành công.

### 2.2. `command ten` có ép chạy executable không?

Không. `command` bỏ qua **shell function trùng tên** trong quá trình phân giải lệnh thực thi, nhưng vẫn có thể gọi **builtin**. Thử trong subshell để không thay đổi môi trường làm việc:

```bash
(
  printf() {
    builtin printf 'FUNCTION: %s\n' "$*"
  }

  printf 'thu nghiem'
  command printf 'BUILTIN: %s\n' 'thu nghiem'
  type -a printf
)
```

Ở dòng đầu, `printf` gọi hàm vừa khai báo; `command printf` bỏ qua hàm và dùng builtin của Bash. `type -a` cho thấy các cách phân giải tên hiện diện trong subshell.

Alias là trường hợp riêng: Bash mở rộng alias khi đọc và phân tích dòng lệnh, trước bước gọi lệnh thông thường. Không nên dùng `command` như cơ chế đảm bảo chống mọi alias hoặc cấu hình shell lạ; cần hiểu chính xác môi trường chạy.

### 2.3. `command -p`

Một số shell hỗ trợ `command -p ten` để tìm các tiện ích chuẩn theo `PATH` mặc định mà hệ thống cung cấp theo quy tắc POSIX. Nó **không đồng nghĩa** với “chỉ chọn tệp bên ngoài và bỏ qua mọi builtin”. Để tìm đường dẫn executable trong **Bash**, xem `type -P` ở phần sau.

## 3. `type` của Bash: biết tên thuộc loại lệnh nào

`type` là builtin Bash, thường trả lời rõ ràng hơn câu hỏi “Bash đang gọi gì?”.

```bash
type git
type cd
type printf
type if
```

Kết quả có thể cho biết `git` là một tệp bên ngoài, `cd` hoặc `printf` là builtin, `if` là keyword. Các tùy chọn hữu ích:

| Lệnh | Vai trò |
| --- | --- |
| `type ten` | Mô tả cách Bash phân giải tên ưu tiên |
| `type -a ten` | Liệt kê các ứng viên và lớp định nghĩa cùng tên mà Bash nhìn thấy |
| `type -t ten` | In loại: `alias`, `keyword`, `function`, `builtin` hoặc `file` |
| `type -p ten` | In đường dẫn nếu cách tìm được là tệp ngoài theo quy tắc Bash |
| `type -P ten` | Buộc tra cứu tệp executable theo `PATH` dù tên có thể bị lớp khác che |

Ví dụ:

```bash
type -a ls
type -a printf
type -t cd
type -P git
```

`type -a ls` có thể trả cả alias và executable của `ls`. `type -P printf` có thể cho đường dẫn bản executable của `printf` nếu máy có tệp đó, dù `printf` thường được gọi như builtin.

Điểm khác biệt then chốt:

```bash
# Bất kỳ định nghĩa hợp lệ nào của printf?
command -v printf

# Có executable printf được tìm qua PATH không?
type -P printf
```

Lệnh thứ nhất thường trả tên builtin, trong khi lệnh thứ hai có thể trả đường dẫn như `/usr/bin/printf` hoặc thất bại nếu không tồn tại tệp ngoài.

**Phạm vi tương thích:** Các tùy chọn `-a`, `-t`, `-p`, `-P` mô tả ở đây là của **Bash**. Không áp dụng nguyên xi cho `sh`, Fish, Zsh hay PowerShell vì cú pháp hoặc ý nghĩa có thể khác.

## 4. Alias, function, builtin và executable có thể trùng tên

Trong Bash, có thể định nghĩa:

```bash
alias ll='ls -alF'

show_project() {
  git status --short
}
```

`ll` là alias và `show_project` là function. Quan sát:

```bash
type -a ll
type -a show_project
command -V show_project
```

Nếu một tên vừa là function vừa là builtin hoặc executable, **function có thể che tên lệnh thông thường**. Với Bash, alias được mở rộng trong giai đoạn phân tích cú pháp (nếu chế độ mở rộng alias có hiệu lực), rồi shell mới chọn cách thực thi tên lệnh.

Thử ví dụ độc lập:

```bash
(
  pwd() {
    builtin printf 'Ham pwd duoc goi\n'
  }

  pwd
  command pwd
  builtin pwd
  type -a pwd
)
```

`pwd` đầu tiên chạy hàm; `command pwd` và `builtin pwd` dùng builtin in thư mục hiện hành. Dấu ngoặc tròn tạo subshell để hàm mới không tồn tại sau khi thử nghiệm.

**Lưu ý:** `builtin` là builtin của Bash để gọi lệnh nội bộ. Nó không dùng được với tên executable bất kỳ và không nên giả định mọi shell POSIX đều có tiện ích `builtin`.

## 5. `PATH`: danh sách thư mục tìm executable

Khi Bash cần tìm tệp thực thi bên ngoài cho một tên không chứa dấu `/`, nó dùng các thư mục trong `PATH`. Trên Unix, các thư mục thường được ngăn cách bởi dấu hai chấm (`:`).

```bash
printf '%s\n' "$PATH"
type -a python
type -P python
```

Ví dụ:

```text
PATH=/opt/tools/bin:/usr/local/bin:/usr/bin

/opt/tools/bin/python
/usr/bin/python
```

Nếu hai executable mang cùng tên tồn tại và đủ điều kiện thực thi, việc tìm theo `PATH` có thể chọn bản ở thư mục đứng trước. Đây là một nguyên nhân phổ biến khiến bản Python, Node hoặc Git chạy khác nhau giữa terminal và CI.

Đường dẫn có dấu `/` được xử lý khác:

```bash
./scripts/check.sh
/usr/bin/env
```

Vì tên đã có đường dẫn, Bash không cần tra cứu tên theo `PATH`. Điều này không bỏ qua kiểm tra quyền, file interpreter của script hay lỗi phụ thuộc. Nếu script ở thư mục hiện tại, dùng `./script.sh` thay vì mặc nhiên thêm `.` vào `PATH` vì cách đó có thể khiến shell vô tình gọi tệp không tin cậy.

### 5.1. Lưu ý cache và môi trường

Bash có thể **ghi nhớ đường dẫn lệnh** đã tìm qua cơ chế hash. Trong những tình huống sửa nơi cài executable, có thể kiểm tra:

```bash
hash
hash -r
type -a tool
```

`hash -r` xóa cache đường dẫn lệnh của Bash hiện tại; chỉ dùng khi thực sự đang chẩn đoán cache. Những shell khác có cơ chế khác nhau. Thay đổi `PATH`, profile, phiên SSH, container hoặc tài khoản người dùng cũng có thể đổi kết quả tìm lệnh, vì vậy phải kiểm tra **ngay trong môi trường gặp lỗi**.

## 6. `Get-Command` của PowerShell trả về thông tin dưới dạng đối tượng

PowerShell có các loại lệnh như **Alias, Function, Cmdlet, Application, ExternalScript**. `Get-Command` là cmdlet tra cứu chúng và trả về các đối tượng mang thông tin, thay vì chỉ chuỗi đường dẫn.

```powershell
Get-Command git
Get-Command Get-ChildItem
Get-Command cd
```

Trên máy có cài Git, `git` thường là một `Application`. `Get-ChildItem` là `Cmdlet`; `cd` thường là `Alias` dẫn đến `Set-Location`.

Các thuộc tính đáng xem:

```powershell
Get-Command git |
    Select-Object Name, CommandType, Source, Definition
```

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `Name` | Tên lệnh |
| `CommandType` | Loại lệnh: `Alias`, `Function`, `Cmdlet`, `Application`, v.v. |
| `Source` | Nguồn, module hoặc đường dẫn tùy loại |
| `Definition` | Nội dung định nghĩa/đích gọi tùy loại |
| `Path` | Đường dẫn thực tế trên loại đối tượng phù hợp, chẳng hạn `ApplicationInfo`; không dùng chung cho mọi lệnh |

Để tìm **tất cả ứng viên** cùng tên thay vì chỉ ứng viên được ưu tiên:

```powershell
Get-Command git -All |
    Format-Table CommandType, Name, Source, Definition -AutoSize
```

Kết quả phụ thuộc phiên PowerShell, đường dẫn tìm kiếm và module có sẵn. Chẩn đoán thực tế nên dựa vào chính phiên đang chạy.

### 6.1. Lọc theo loại lệnh

```powershell
# Chỉ tra cứu executable bên ngoài
Get-Command -Name git -CommandType Application

# Tìm cmdlet quản lý tiến trình
Get-Command -Name '*Process*' -CommandType Cmdlet

# Tra cứu cú pháp cmdlet
Get-Command -Name Get-Process -Syntax
```

Để gọi đúng executable đã tìm, dùng **call operator** `&`:

```powershell
$gitExe = Get-Command -Name git -CommandType Application -ErrorAction SilentlyContinue

if ($null -eq $gitExe) {
    throw 'Git executable was not found'
}

& $gitExe.Path --version
```

`&` thực thi chương trình tại đường dẫn lấy từ đối tượng executable. Cách này tránh dựa hoàn toàn vào một tên ngắn có thể trùng alias, function hoặc chương trình khác. Trường hợp lấy tên/đường dẫn từ đầu vào không tin cậy vẫn cần kiểm tra.

### 6.2. Thứ tự ưu tiên lệnh trong PowerShell

Với tên lệnh không ghi đường dẫn rõ ràng, quy tắc ưu tiên phổ biến trong PowerShell là:

1. **Alias**
2. **Function**
3. **Cmdlet**
4. **Lệnh bên ngoài** như executable hay script

Ví dụ, `ls` trong PowerShell thường là alias cho `Get-ChildItem`; `ls` trong Bash/Linux thường là executable hoặc alias người dùng thiết lập. Kiểm chứng bằng:

```powershell
Get-Command ls -All
Get-Alias ls -ErrorAction SilentlyContinue
```

Việc nhập module tự động, đường dẫn rõ ràng và các loại lệnh khác có thể ảnh hưởng chi tiết; `Get-Command -All` giúp thấy những ứng viên mà PowerShell phát hiện.

PowerShell thường **không tự chạy tệp nằm trong thư mục hiện tại bằng tên đơn**. Hãy chỉ định:

```powershell
.\tool.exe
.\build.ps1
```

Script `.ps1` còn có thể chịu ràng buộc chính sách thực thi và cấu hình môi trường. Đây là vấn đề **thực thi**, khác với việc tìm được tên lệnh.

## 7. `type` và `where` trong PowerShell không giống Bash

Trong Bash, `type` là builtin để mô tả lệnh:

```bash
type ls
command -v ls
```

Trong PowerShell, `type` thường là **alias cho `Get-Content`** để đọc nội dung tệp; `where` thường là **alias cho `Where-Object`** để lọc đối tượng pipeline. Vì vậy:

```powershell
Get-Command type
Get-Command where
Get-Command ls -All
```

Trên Windows, nếu muốn dùng công cụ tìm executable **`where.exe`**, phải ghi tên đầy đủ khi ở trong PowerShell:

```powershell
where.exe git
where.exe python
```

`where.exe` tìm tệp theo quy tắc Windows, `PATH`, phần mở rộng/`PATHEXT` và vùng tìm kiếm của tiện ích. Nó **không biết alias, function hay cmdlet PowerShell**. Vì thế `Get-Command dir` có thể nhận diện alias `dir` nhưng `where.exe dir` không tìm ra executable `dir`.

Trong Command Prompt (`cmd.exe`), `where` thường gọi tiện ích Windows, vì không tồn tại alias `Where-Object` của PowerShell:

```bat
where git
where python
echo %PATH%
```

Đừng gõ `where.exe` trên Linux/macOS rồi mặc định nó có sẵn; đó là công cụ của Windows.

## 8. `which`, `whereis`, `whence` và công cụ hỗ trợ khác

Nhiều hướng dẫn Unix dùng `which` để trả lời “lệnh nằm ở đâu”. Tuy vậy, **`which` không có hành vi hoàn toàn thống nhất giữa các nền tảng** và thường tập trung tra `PATH` của executable. Nó có thể không phản ánh chính xác alias, function và builtin của Bash hiện hành.

| Công cụ | Môi trường | Điểm mạnh và giới hạn |
| --- | --- | --- |
| `command -v` | POSIX shell/Bash | Cách shell nhận diện tên; có thể là alias, function hoặc builtin |
| `command -V` | POSIX shell/Bash | Mô tả tên lệnh dễ đọc, hữu ích khi chẩn đoán |
| `type -a` | Bash | Liệt kê ứng viên, nhận diện lớp tên lệnh |
| `type -P` | Bash | Tìm executable ngoài theo `PATH` |
| `which` | Nhiều hệ Unix | Thường tra đường dẫn executable; cách xử lý alias/function không nhất quán |
| `whereis` | Một số hệ Unix/Linux | Tìm binary/source/manual theo quy tắc riêng, không đồng nhất với lệnh sẽ chạy |
| `whence` | Zsh và một số shell khác | Tra cứu tên theo cú pháp shell tương ứng, không mặc nhiên giống Bash |
| `Get-Command` | PowerShell | Trả thông tin alias/function/cmdlet/application/script dưới dạng đối tượng |
| `Get-Alias` | PowerShell | Kiểm tra alias và đích của alias |
| `where.exe` | Windows | Tra tệp theo cơ chế tìm kiếm Windows, không biết cmdlet/alias |
| `Get-Help` | PowerShell | Tra cứu tham số, cú pháp và ví dụ cmdlet |
| `help` / `man` | Bash/Unix | Tài liệu về builtin hoặc chương trình; không thay thế kiểm tra đích thực thi |

Khi mục tiêu là **“Bash hiện đang hiểu tên này như thế nào?”**, dùng:

```bash
type -a git
command -V git
```

Khi mục tiêu là **“Script POSIX có thể phân giải tên này không?”**, dùng:

```sh
if command -v git >/dev/null 2>&1; then
  printf '%s\n' 'available'
fi
```

Khi mục tiêu là **“PowerShell đang nhìn thấy những loại lệnh nào cùng tên?”**, dùng:

```powershell
Get-Command -Name git -All
```

## 9. Bảng đối chiếu nhanh Bash – PowerShell – Command Prompt

| Câu hỏi | Bash | PowerShell | Command Prompt |
| --- | --- | --- | --- |
| Lệnh có được nhận diện? | `command -v git` | `Get-Command git` | `where git` đối với executable |
| Tên thuộc loại gì? | `type git` | `Get-Command git \| Format-List *` | `where git` chủ yếu cho đường dẫn |
| Xem các ứng viên trùng tên? | `type -a git` | `Get-Command git -All` | `where git` |
| Chỉ tìm executable ngoài? | `type -P git` | `Get-Command git -CommandType Application` | `where git` |
| Xem `PATH`? | `printf '%s\n' "$PATH"` | `$env:Path` | `echo %PATH%` |
| Xem alias? | `alias` hoặc `type -a ten` | `Get-Alias` | Không có alias shell cùng loại |
| Xem trợ giúp? | `help command` hoặc `man` | `Get-Help Get-Command -Examples` | `help` cho lệnh phù hợp |

Đây là **các lựa chọn theo từng shell**, không phải bảng khẳng định mọi ô có chức năng giống hệt nhau.

## 10. Chẩn đoán sự cố phân giải lệnh

### 10.1. Chạy được ở terminal nhưng CI báo `command not found`

Nguyên nhân thường là `PATH`, user, cấu hình startup hoặc môi trường runner khác nhau. Kiểm tra tại **chính môi trường đang báo lỗi**:

```bash
printf 'PATH=%s\n' "$PATH"
command -v git || true
type -a git || true
```

Tương ứng trong PowerShell:

```powershell
$env:Path
Get-Command git -All -ErrorAction SilentlyContinue
```

Đừng sửa shell profile trên máy cá nhân rồi mặc định nó áp dụng cho cron, SSH, container hoặc CI. Cần truyền cấu hình đầu vào và phiên bản công cụ trong môi trường thực thi thực tế.

### 10.2. Gõ `python` nhưng chạy nhầm phiên bản

```bash
type -a python
command -v python
python --version
```

Trong PowerShell trên Windows:

```powershell
Get-Command python -All
where.exe python
python --version
```

Có thể có nhiều bản Python, alias hoặc công cụ quản lý phiên bản. Đầu ra `where.exe` và `Get-Command` đôi khi khác nhau do cách tra cứu khác nhau. Hãy xác định rõ executable nào sẽ được chọn trước và kiểm chứng phiên bản của chính executable đó.

### 10.3. Tên `ls` hoạt động khác ở Bash và PowerShell

Trong Bash, `ls` thường là executable hoặc alias theo cấu hình. Trong PowerShell, `ls` có thể là alias cho `Get-ChildItem` và trả các đối tượng có thể được truyền qua pipeline.

```powershell
Get-Command ls -All
Get-Alias ls -ErrorAction SilentlyContinue
```

Thay đổi cú pháp và hành vi đầu ra xuất phát từ **shell/loại lệnh**, không nhất thiết do terminal emulator.

### 10.4. Tìm thấy executable nhưng chạy vẫn lỗi

Hãy phân biệt **lỗi tra cứu tên** và **lỗi khi thực thi**:

1. Kiểm tra đường dẫn: `./tool` trong Bash hay `.\tool.exe` trong PowerShell nếu ở thư mục hiện tại.
2. Kiểm tra các ứng viên trùng tên: `type -a` hoặc `Get-Command -All`.
3. Kiểm tra `PATH` và, trên Windows, quy tắc phần mở rộng executable/`PATHEXT`.
4. Kiểm tra quyền, kiến trúc chương trình, interpreter của script, thư viện phụ thuộc và tham số.
5. Đọc `stderr` và mã thoát trước khi quyết định nguyên nhân.

Nếu shell đã tìm đúng executable, tiếp tục thay `PATH` có thể khiến vấn đề phức tạp hơn mà không sửa được lỗi thật.

## 11. Kiểm tra phụ thuộc trước khi chạy script

### Bash: kiểm tra tên lệnh được nhận diện

```bash
#!/usr/bin/env bash

for name in git tar; do
  if ! command -v "$name" >/dev/null 2>&1; then
    printf 'ERROR: missing command: %s\n' "$name" >&2
    exit 127
  fi
done

printf 'Dependencies are available\n'
```

Mẫu này dễ kiểm tra và trả mã thoát khác `0` nếu thiếu công cụ. Nó chấp nhận một tên được Bash nhận diện, kể cả builtin/function nếu cùng tên. Nếu hệ thống cần **đúng executable ngoài**, phải xác minh đường dẫn hoặc dùng công cụ chuyên biệt của Bash như `type -P`.

### PowerShell: kiểm tra chương trình bên ngoài

```powershell
$requiredApps = @('git', 'tar')

foreach ($name in $requiredApps) {
    $app = Get-Command -Name $name -CommandType Application -ErrorAction SilentlyContinue

    if ($null -eq $app) {
        [Console]::Error.WriteLine("ERROR: missing executable: $name")
        exit 127
    }
}

Write-Output 'Dependencies are available'
```

Nếu cần kiểm soát đúng bản cài, lưu đường dẫn từ đối tượng `ApplicationInfo` rồi gọi rõ đường dẫn, đồng thời kiểm tra phiên bản. Một tệp xuất hiện trong `PATH` vẫn có thể không chạy được hoặc sai phiên bản.

**An toàn khi tự động hóa:** Không đưa thư mục không tin cậy vào đầu `PATH`; không ghép dữ liệu đầu vào rồi gọi `eval` (Bash) hay `Invoke-Expression` (PowerShell) để thực thi tùy ý; kiểm tra tên/đường dẫn và tham số trước khi gọi chương trình. Tránh để script âm thầm dùng một ứng viên cùng tên khác với bản mong muốn.

## 12. Thực hành quan sát trực tiếp

### Bài tập A — Builtin và executable

Trong Bash:

```bash
command -v printf
type printf
type -a printf
type -P printf
```

**Mong đợi:** `printf` thường được nhận diện là builtin. Nếu hệ thống có executable `printf` ngoài, `type -a` có thể liệt kê cả hai và `type -P` trả về đường dẫn executable. Không phải mọi môi trường đều có bản executable.

### Bài tập B — Hàm che builtin

```bash
(
  echo() {
    builtin printf 'CUSTOM: %s\n' "$*"
  }
  echo 'hello'
  command echo 'hello'
  type -a echo
)
```

**Mong đợi:** câu lệnh đầu gọi hàm, `command echo` bỏ qua hàm và dùng builtin; `type -a` giúp giải thích hai cách chọn. Dấu ngoặc tròn giữ thay đổi trong subshell.

### Bài tập C — Tên lệnh giống nhưng shell khác

Trong Bash:

```bash
type -a ls
```

Trong PowerShell:

```powershell
Get-Command ls -All
Get-Command type -All
```

**Mong đợi:** `ls`, `type` được phân giải theo cách khác giữa hai shell. Không dùng `type` của PowerShell để tra cứu tên lệnh theo cú pháp Bash.

### Bài tập D — Cmdlet/alias so với tệp thật trên Windows

```powershell
Get-Command dir -All
where.exe dir
Get-Command cmd.exe -All
where.exe cmd
```

**Mong đợi:** `dir` được PowerShell nhận diện là alias nhưng `where.exe` thường không tìm thấy executable cùng tên (trừ khi máy có tệp tương ứng). `cmd.exe` là executable nên hai công cụ có thể nhận diện đường dẫn theo quy tắc riêng.

### Bài tập E — Báo cáo phụ thuộc ngắn cho CI

```bash
for name in git python; do
  if target=$(command -v "$name" 2>/dev/null); then
    printf '%s -> %s\n' "$name" "$target"
  else
    printf 'MISSING: %s\n' "$name" >&2
  fi
done
```

**Mong đợi:** với tên có thể phân giải, đầu ra cho biết giá trị ngắn mà `command -v` trả về; đây có thể là tên builtin hoặc định nghĩa alias/function, không nhất thiết là đường dẫn.

## 13. Tự kiểm tra kiến thức

1. **`command -v git` thành công có chứng minh đó là executable ngoài không?** Không. Tên có thể là alias, function hoặc builtin.
2. **`command ten` có luôn ép chạy executable trong `PATH`?** Không. Nó có thể chọn builtin và chủ yếu bỏ qua function khi phân giải.
3. **Trong Bash, nên xem tất cả các ứng viên cùng tên bằng gì?** `type -a ten`.
4. **Trong Bash, muốn tìm đường dẫn executable ngoài dù tên bị hàm che thì dùng gì?** `type -P ten` (đặc tính Bash).
5. **Trong PowerShell, làm sao xem loại và nguồn lệnh?** `Get-Command ten` và các thuộc tính `CommandType`, `Source`, `Definition`.
6. **Vì sao `type file.txt` trong PowerShell có thể đọc nội dung tệp?** Vì `type` thường là alias của `Get-Content`.
7. **Đang ở PowerShell trên Windows, vì sao dùng `where.exe` thay cho `where`?** Để gọi tiện ích tìm tệp của Windows, không nhầm với alias `Where-Object`.
8. **Có đường dẫn trong `PATH` nhưng chương trình không chạy, cần làm gì?** Kiểm tra lỗi quyền, phụ thuộc, interpreter, tham số và mã thoát; tra cứu tên chỉ xác minh bước phân giải.

**Điểm cốt lõi:** `command -v` trả lời **“Bash có nhận diện tên này?”**; `type` trả lời **“Bash hiểu tên đó là loại lệnh nào, có những ứng viên nào?”**; `Get-Command` trả lời **“PowerShell thấy những đối tượng lệnh nào và thuộc loại gì?”**. Kết hợp chúng với kiểm tra `PATH`, quyền chạy và mã thoát giúp chọn đúng lệnh, tìm lỗi nhanh và xây dựng script Bash/PowerShell an toàn, dễ kiểm tra.
