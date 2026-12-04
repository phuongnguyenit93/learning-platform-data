# Chẩn đoán công cụ chạy khác phiên bản giữa hai terminal

Bạn mở hai terminal trên cùng máy. Terminal A chạy `python --version` và báo Python 3.12, terminal B lại báo Python 3.11. Một đồng nghiệp kết luận “máy cài hỏng Python” và đề nghị sửa PATH toàn hệ thống. Nhưng nguyên nhân cũng có thể là virtual environment chỉ được kích hoạt ở một terminal, shell function trùng tên, cache tra cứu lệnh, công cụ quản lý phiên bản, cấu hình startup, IDE truyền environment khác, hoặc hai terminal thực ra đang kết nối **hai hệ điều hành/container khác nhau**.

Bài thực hành **“Chẩn đoán công cụ chạy khác phiên bản giữa hai terminal”** thuộc chương **Thực hành** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module nhằm làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline và mã thoát; biết viết script, quản lý tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra. Ở đây, bạn sẽ thực hành **chẩn đoán bằng chứng trước, sửa đúng phạm vi sau**.

**Mục tiêu sau bài:**

- Thu thập một bộ chứng cứ tương đương từ **terminal A** và **terminal B** mà không cài/gỡ/chỉnh tool.
- Phân biệt shell aliases/functions/builtins với executable được tìm trên PATH.
- Xác định khác biệt do PATH order, shell command cache, working directory, startup profile, environment inheritance hay version-manager shim.
- Đọc đúng kết quả của Bash `type`/`command -v`, PowerShell `Get-Command` và Windows `where.exe`/`PATHEXT`.
- Xác minh interpreter thực dùng trong Python, Node.js, Java và quan hệ với `pip`/npm/build tools.
- Phân biệt terminal local, WSL, SSH, container, CI và terminal tích hợp IDE.
- Dựng giả thuyết có thể bác bỏ bằng một phép thử chỉ đọc, thay vì đưa ra một danh sách lệnh sửa cấu hình.
- Xác định giải pháp ở đúng scope (process, shell, project, service, container hoặc CI) và kiểm chứng bằng cùng một phép đo.
- Tạo biên bản có thông tin an toàn, không rò rỉ secrets hoặc vô tình thực thi binary không đáng tin.

**Quy ước an toàn:** Các lệnh chẩn đoán ưu tiên **chỉ đọc**. Lệnh dạng `tool --version` thực sự chạy executable; chỉ dùng khi tool được phép và đã xác minh đáng tin. Những ví dụ `hash -r`, sửa PATH, kích hoạt venv hoặc đổi profile được trình bày như **bước tùy chọn có kiểm soát**, không phải bước đầu. Không cần quyền root/Administrator, không tải phần mềm và không sửa file production để hoàn thành bài.

## 1. Đề bài tình huống xuyên suốt

Bạn tiếp nhận một yêu cầu hỗ trợ:

> “Trong terminal A, công cụ `python` báo phiên bản mới. Tôi mở terminal B trong IDE thì vẫn ra phiên bản cũ. Hai cửa sổ ở cùng laptop; làm sao biết cái nào thực sự đang chạy?”

### 1.1. Dữ kiện ban đầu

| Thuộc tính | Terminal A | Terminal B |
| --- | --- | --- |
| Lệnh được nhập | `python --version` | `python --version` |
| Kết quả **giả định** | `Python 3.12.4` | `Python 3.11.9` |
| Nơi mở | Terminal độc lập | Terminal tích hợp IDE |
| OS thực | Chưa xác minh | Chưa xác minh |
| Shell/process | Chưa xác minh | Chưa xác minh |
| `PATH` process | Chưa xác minh | Chưa xác minh |
| Command definition | Chưa xác minh | Chưa xác minh |
| Interpreter path | Chưa xác minh | Chưa xác minh |

Tất cả đường dẫn và phiên bản dùng trong tình huống là **dữ liệu minh họa**. Không suy rằng máy học viên có cài các phiên bản này.

### 1.2. Kết luận nào còn quá sớm?

- “PATH hệ thống hỏng” — chưa biết PATH process của hai terminal.
- “Python cũ chưa gỡ” — nhiều phiên bản cùng tồn tại có thể là chủ đích.
- “IDE cần cài lại” — IDE có thể chỉ kế thừa environment lúc được mở.
- “`which` cho đường dẫn nào thì chắc chắn process chạy đúng file ấy” — alias/function/shim có thể can thiệp.
- “`python --version` chỉ đọc nên không có rủi ro” — bất kỳ executable nào cũng có thể thực thi logic tùy ý.

### 1.3. Quy tắc điều tra

Mỗi quyết định phải kèm ba thông tin: **quan sát**, **giả thuyết**, **phép kiểm tra có thể bác bỏ**.

~~~text
Hiện tượng khác phiên bản
       |
       v
Hai terminal có cùng OS/shell/process context?
       |
       +--- KHÔNG ---> So sánh đúng môi trường, không đổ lỗi PATH toàn máy
       |
       +--- CÓ -----> Command name có cùng định nghĩa?
                            |
                            +--- KHÔNG ---> Alias/function/builtin/module?
                            |
                            +--- CÓ -----> PATH/cached path và launcher có giống?
                                             |
                                             +--- KHÔNG ---> Kiểm tra nguồn cấu hình
                                             |
                                             +--- CÓ -----> Shim/venv/toolchain/runtime?
                                                              |
                                                              v
                                                  Xác minh process thực chạy
~~~

### 1.4. Điều kiện hoàn thành bài

Bạn phải giải thích được **vì sao** A và B khác nhau, chỉ ra evidence từ cả hai, xác định scope sửa và cách rollback. Không bắt buộc hai terminal sau đó phải báo cùng phiên bản: project A có thể cần Python 3.11 và project B cần Python 3.12.

## 2. Phân biệt sáu lớp khi gõ một command

Một chuỗi `python` có thể đi qua nhiều lớp:

~~~text
Text: "python"
       |
       v
Shell command discovery
(alias / function / builtin / cmdlet / executable)
       |
       v
PATH search (nếu cần) + cache + extension rules
       |
       v
File được chọn (binary / symlink / wrapper / shim)
       |
       v
Runtime hoặc process được tạo
       |
       v
Ứng dụng và dependencies thực sự được dùng
~~~

### 2.1. Tên lệnh không phải đường dẫn thực thi

`python` là tên người gọi yêu cầu shell tìm. `/home/dev/.venv/bin/python` hoặc `C:\Tools\Python\python.exe` mới là path candidate cụ thể. Một alias hoặc function có thể chọn chương trình khác.

### 2.2. File được tìm thấy chưa chắc là runtime cuối

Một shim của pyenv/asdf, npm `.cmd` shim, shell wrapper hoặc symlink có thể gọi một interpreter khác. Một câu trả lời `command -v python` hoặc `where.exe python` chưa chứng minh interpreter cuối.

### 2.3. Command version khác dependency version

`python --version` có thể đúng nhưng app được IDE chạy qua interpreter khác. `java -version` có thể đúng nhưng Gradle daemon đang dùng JDK khác. `node --version` có thể đúng nhưng npm script dùng path từ version manager hoặc package-local binaries.

### 2.4. Environment thuộc process, không thuộc một “terminal toàn máy”

Một process nhận environment từ parent lúc được tạo và có thể sửa riêng. Thay `PATH` ở terminal A không tự thay `PATH` của B, service đang chạy, CI runner hoặc IDE đã mở.

### 2.5. File trên PATH và process đang chạy là hai thời điểm

PATH lookup xảy ra khi command được gọi trong context tương ứng. Một service đã khởi động trước khi đổi PATH vẫn có thể dùng process image cũ. Cần kiểm tra process đang chạy thay vì chỉ tra lookup trong terminal mới.

### 2.6. Mục tiêu cuối cùng là contract của dự án

Đừng mặc định “bản mới hơn luôn đúng”. Có thể dự án pin Python 3.11, Node 20 hoặc JDK 17. Thành công là **terminal/app dùng đúng phiên bản mà project và policy yêu cầu**, không chỉ thống nhất con số.

## 3. Bài thực hành bước 1 — ghi mẫu chứng cứ A/B

Trước khi thử sửa gì, hãy mở đúng **hai terminal có vấn đề** và ghi thông tin trong bảng. Tốt nhất không mở thêm terminal để thay thế một trong hai, vì việc mở mới có thể nhận environment và startup profile khác.

### 3.1. Mẫu phiếu ghi nhận

| Mục | Terminal A | Terminal B |
| --- | --- | --- |
| Ngày/giờ quan sát | ... | ... |
| Cửa sổ/host | ... | ... |
| Shell và phiên bản | ... | ... |
| OS và kiến trúc | ... | ... |
| User/identity | ... | ... |
| Working directory | ... | ... |
| Tên lệnh chính xác | ... | ... |
| Command type | ... | ... |
| Đường dẫn hoặc định nghĩa | ... | ... |
| Các ứng viên khác | ... | ... |
| PATH có ưu tiên nào khác? | ... | ... |
| Shim/symlink/function | ... | ... |
| Runtime thực thi | ... | ... |
| Version in ra | ... | ... |
| Exit status | ... | ... |
| Giả thuyết hiện tại | ... | ... |

Dấu ba chấm là trường cần đo, **không phải thông số đã xác minh**.

### 3.2. Quy tắc thu thập có thể so sánh

Chạy **cùng một phép đo ở cùng thời điểm tương đối**, trên đúng shell/context và dùng tên lệnh giống nhau. Nếu A là Bash còn B là PowerShell, dùng công cụ chẩn đoán tương đương về ý nghĩa, không ép cùng syntax.

### 3.3. Không đưa toàn bộ environment vào ticket

`PATH` có thể tiết lộ tên người dùng, đường dẫn project, server mount; các biến khác có thể chứa tokens. Khi cần chia sẻ, lấy những PATH entries liên quan đã redacted và nêu **thứ tự tương đối**, không dán nguyên `env` hoặc mọi biến từ `Get-ChildItem Env:` lên hệ thống công khai.

### 3.4. Xác minh shell trước công cụ

Tên terminal app (Windows Terminal, iTerm, GNOME Terminal, VS Code) không đủ xác định shell chạy bên trong. Một tab có thể chạy Bash, tab khác chạy PowerShell, WSL hay SSH.

### 3.5. Thu thập không đồng nghĩa thực thi binary lạ

Nếu đường dẫn command xuất hiện trong shared writable directory hoặc nguồn không tin cậy, dừng ở bước metadata và báo security owner theo policy. Đừng chạy `--version` của file nghi vấn chỉ để thêm một dòng chứng cứ.

### 3.6. Kết quả tối thiểu của bước 1

Phải có **hai bản chụp độc lập** cho A/B, thông tin nào chưa biết ghi “chưa xác minh”, không tự điền bằng giả định như “cùng máy nên cùng PATH”.

## 4. Bài thực hành bước 2 — định danh shell và thư mục làm việc

### 4.1. Bash

~~~bash
# Chỉ đọc trạng thái shell hiện tại.
printf 'Bash version: %s\n' "$BASH_VERSION"
printf 'Shell PID: %s\n' "$$"
printf 'Working directory: %s\n' "$PWD"
printf 'PATH: %s\n' "$PATH"
~~~

`$BASH_VERSION` cho Bash version của shell này. `$$` là PID của shell trong nhiều Bash contexts (có sắc thái riêng trong subshell); không dùng một PID alone để chứng minh toàn bộ launcher chain. `$PWD` có thể là logical path; `pwd -P` có thể giúp xem physical directory khi cần.

### 4.2. POSIX sh

~~~sh
# Không dùng BASH_VERSION hay Bash array trong script /bin/sh.
printf 'Shell argv0: %s\n' "$0"
pwd
printf 'PATH=%s\n' "$PATH"
~~~

`$0` không chứng minh tuyệt đối implementation nào chạy `sh`; với hệ có nhiều shells, xem process command executable hoặc documented launcher nếu cần.

### 4.3. PowerShell

~~~powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
Get-Location
[System.Environment]::ProcessId
$env:PATH
~~~

`[System.Environment]::ProcessId` có trong .NET hiện đại, **không bảo đảm** trên Windows PowerShell 5.1/.NET Framework; trên hệ cũ có thể dùng `$PID` là process ID của PowerShell. Thay thế trong bài lab:

~~~powershell
$PID
~~~

### 4.4. CMD

~~~bat
@echo off
ver
cd
echo PATH=%PATH%
echo PATHEXT=%PATHEXT%
~~~

`ver` báo hệ Windows từ CMD, `cd` in current directory, không cho biết chính xác CMD executable path hoặc mọi environment của parent. Những câu lệnh này không sửa cấu hình.

### 4.5. Terminal có đang ở máy khác không?

Dấu hiệu context khác: prompt chứa hostname khác; terminal được mở qua SSH; IDE sử dụng remote extension; tab dùng WSL; container shell hoặc Kubernetes exec. Nếu có, ghi rõ remote OS/container image thay vì giả định cả A và B là process cùng filesystem.

### 4.6. Đọc PATH mà không làm mất thứ tự

Đừng tự sort PATH entries khi so sánh: **vị trí của một thư mục** là thông tin quan trọng. Với PATH quá dài, có thể chuẩn hóa chỉ cho mục đích so sánh, giữ thứ tự và đánh dấu các entries trùng/relative.

## 5. Bài thực hành bước 3 — truy vấn Bash command resolution

Nếu A/B chạy Bash, trước tiên hỏi **Bash sẽ chọn tên lệnh như loại nào**.

### 5.1. Dùng type trước which

~~~bash
type python
type -a python
command -v python
command -V python
~~~

- `type` biết aliases, functions, builtins và file commands của **Bash hiện tại**.
- `type -a` liệt kê nhiều meanings/candidates nếu có.
- `command -v` xác định command theo quy tắc shell, **không nhất thiết trả absolute file path**.
- `command -V` cung cấp mô tả kiểu command được tìm.

### 5.2. Ví dụ A và B có thể khác do function

~~~text
Terminal A (giả định):
python is /home/dev/.venv/bin/python

Terminal B (giả định):
python is a function
python ()
{
    /usr/bin/python3 "$@"
}
~~~

Khi B là function, so sánh duy nhất PATH files là chưa đủ. Bạn cần xác định function được khai báo ở đâu và nó thực sự gọi binary nào.

### 5.3. Xem alias và function không gọi chương trình

~~~bash
# Có thể trả nonzero nếu tên không có alias/function.
alias python
declare -f python
type -t python
~~~

Chỉ đọc định nghĩa shell ở session hiện tại. Một function có nhiều nhánh conditional cần được hiểu theo arguments và environment của lời gọi.

### 5.4. External which trả lời câu hỏi khác

~~~bash
# Chỉ khi which có trong môi trường:
which python
~~~

Một external `which` thường tìm file trên PATH mà không biết function/alias trong Bash cha. Không coi `which` là ground truth duy nhất. Nếu shell cung cấp `which` như alias/function thì lại phải xem `type which`.

### 5.5. Xem cached path khi nghi cũ

~~~bash
hash
hash -t python 2>/dev/null || :
~~~

Hash table của Bash có thể nhớ path đã tìm. `hash -t` nonzero nếu chưa nhớ entry **không** có nghĩa file chưa cài. Lưu evidence trước khi dùng `hash -r` (thao tác đổi lookup state của session).

### 5.6. Cách kết luận bước 3

Chỉ chốt rằng A và B “chọn khác file” khi có bằng chứng xác định **tầng name resolution**. Nếu cùng file shim/symlink, đừng vội chốt chúng chạy cùng runtime cuối.

## 6. Bài thực hành bước 4 — so thứ tự PATH, không chỉ “có PATH hay không”

PATH là danh sách thư mục được nhiều command lookup implementations tra theo thứ tự. Để chẩn đoán version mismatch, phải biết executable directory nào đứng **trước** cái nào ở **mỗi process**.

### 6.1. Bash: đọc PATH không tự sửa

~~~bash
printf '%s\n' "$PATH"
~~~

Ví dụ giả định:

~~~text
Terminal A: /home/dev/project/.venv/bin:/usr/local/bin:/usr/bin
Terminal B: /usr/local/bin:/usr/bin
~~~

Nếu `python` có trong `.venv/bin` và `/usr/bin`, thứ tự này là một giả thuyết hợp lý vì sao A chọn bản của venv. Nhưng phải kiểm chứng aliases/functions/shims trước.

### 6.2. In từng entry giữ đúng thứ tự (Bash)

~~~bash
# Chỉ là diagnostic Bash. Mỗi entry trên một dòng; path chứa
# newline có thể làm format này mơ hồ, dùng JSON nếu cần tuyệt đối.
IFS=: read -r -a path_entries <<< "$PATH"
printf 'entry: <%s>\n' "${path_entries[@]}"
~~~

Lệnh chỉ đọc biến, không kiểm tra thư mục tồn tại và không sửa PATH. `IFS=:` dùng để split theo POSIX PATH delimiter; với entry rỗng ở đầu/cuối, nên dùng parser chuyên dụng nếu cần preserve every empty entry.

### 6.3. Đường dẫn tương đối hoặc rỗng

`PATH=.:/usr/bin` hoặc `PATH=./bin:/usr/bin` làm command search phụ thuộc cwd; một số cách search POSIX coi empty entries như cwd. Đây là rủi ro nếu cwd writable bởi nguồn ngoài. Không tự thêm `.` để “sửa không tìm thấy command”.

### 6.4. Trùng entry không nhất thiết là nguyên nhân khác version

PATH có cùng thư mục xuất hiện hai lần là cấu hình có thể tối ưu, nhưng nếu các thư mục đứng trước một command đã chứa phiên bản khác thì chỉ xóa entry trùng **không chắc thay lựa chọn**. Phải so “đường dẫn executable được chọn”, không chỉ số PATH entries.

### 6.5. Gắn source của từng entry với launcher

Một directory có thể do venv activation, package manager, shell profile, IDE, terminal app, version manager hoặc CI setup action thêm. Khi tìm thấy entry khác nhau, truy nguồn **nơi đã thêm nó**, không sửa đồng loạt nhiều profile rồi mất khả năng xác định root cause.

### 6.6. So sánh PATH trong cùng platform

Windows thường dùng dấu `;`, POSIX dùng `:`. Không split PATH của PowerShell Windows bằng `:` vì sẽ bẻ các drive paths `C:\...`; dùng `[IO.Path]::PathSeparator` hoặc parser theo platform.

## 7. Bài thực hành bước 5 — kiểm tra Bash hash cache có phải nguyên nhân?

Hash command lookup có thể làm một shell tiếp tục dùng path đã nhớ trong khi shell khác tra lookup mới. Nhưng **không phải mọi sai version đều do cache**.

### 7.1. Quan sát hash state trước khi can thiệp

~~~bash
type python
type -a python
hash -t python 2>/dev/null || :
~~~

Nếu cached path khác candidate dự kiến, có cơ sở kiểm tra tiếp. Nếu `python` là function/alias, clear hash không giải quyết phần định nghĩa này.

### 7.2. Kiểm tra điều gì có thể làm hash thay đổi

Bash thường reset nhớ path khi `PATH` được gán lại, và mỗi Bash process có hash table riêng. Một terminal mới có thể không có entry cũ. Đừng dạy quy tắc sai rằng “Bash luôn giữ stale hash sau mọi lần sửa PATH”.

### 7.3. Thử reset **chỉ khi được phép và đã lưu evidence**

~~~bash
# Tùy chọn chẩn đoán trong Bash session thử nghiệm:
# hash -r
# type -a python
~~~

`hash -r` xóa các entry cache tra cứu Bash **của session hiện tại**, không xóa binary. Nó có thể làm lần gọi sau chọn path khác; vì vậy phải lưu kết quả trước/sau.

### 7.4. Khi reset không đổi điều gì

Nếu `type -a python` và runtime vẫn giống trước khi reset, hãy chuyển sang venv shim, function/alias, symlink target, parent environment và app-specific interpreter selection. Không lặp lại `hash -r` nhiều lần như phương pháp sửa tổng quát.

### 7.5. Dùng path tường minh để khoanh vùng

Nếu biết `/usr/bin/python3` là binary được phép, lời gọi path tường minh có thể được dùng để so runtime với `python`, nhưng đây vẫn là thực thi chương trình. Chỉ thực hiện trên binary đã được xác minh; test đầu tiên có thể dừng ở `type -a` và file metadata.

### 7.6. Phân biệt cache đường dẫn với cache runtime khác

Version manager shim có thể tự cache version/config; IDE có thể cache interpreter settings; OS có thể có process đã chạy từ trước. `hash -r` chỉ tác động **Bash command hash**, không làm mới các cơ chế đó.

## 8. Bài thực hành bước 6 — startup profile và terminal đã mở từ trước

Một khác biệt phổ biến: terminal A mở **sau** khi thay PATH, còn terminal B được IDE mở **trước** lúc cài tool, hoặc được tạo với profile khác.

### 8.1. Login vs non-login Bash

Bash startup files phụ thuộc login/non-login, interactive/non-interactive và cách khởi chạy. Một terminal có thể đọc `~/.bash_profile`, cái khác đọc `~/.bashrc`; shell script thường không đọc giống interactive terminal.

### 8.2. Một profile không được gọi trong mọi môi trường

Đừng giả định việc thêm `export PATH=...` vào `.bashrc` đủ cho cron, CI, systemd service, SSH remote command hoặc shell của IDE. Hãy xác định entrypoint và startup behavior của **đúng process**.

### 8.3. Parent process environment

Một app GUI mở từ desktop có thể nhận PATH từ session manager; terminal mở từ Bash có thể nhận PATH đã chỉnh bởi profile. IDE mở từ launcher trước khi version manager cấu hình có thể sinh terminal con với environment cũ.

### 8.4. Shell tồn tại trước thay đổi không tự nhận

`export PATH=...` trong tab A chỉ sửa environment của A và các child sau đó, không cập nhật tab B hay IDE process đã chạy. Mở tab mới từ IDE **cũng có thể** tiếp tục thừa hưởng environment của IDE parent, không phải từ terminal A.

### 8.5. Không “source” profile lạ để thử bừa

`source .bashrc` thực thi nội dung file trong shell hiện tại, có thể đổi state hoặc chạy side effects. Thu thập bằng chứng qua thông tin shell/launcher và review cấu hình được phép; chỉ reload profile khi đã biết nguồn tin cậy và phạm vi tác động.

### 8.6. Kết luận bước 6

Nếu A và B có PATH khác ngay từ khi được khởi chạy, ghi nguồn chênh lệch: profile loại nào, parent GUI/IDE, process creation time hoặc activation script nào. Sửa ở nơi **cung cấp environment**, không gọi tình trạng “shell bị lỗi ngẫu nhiên”.

## 9. Bài thực hành PowerShell — Get-Command thay vì which

PowerShell không chỉ tìm native executables: tên command còn có thể trỏ tới alias, function, cmdlet hoặc script của module.

### 9.1. Xem command được nhận diện theo loại nào

~~~powershell
Get-Command python
Get-Command python -All
~~~

`Get-Command -All` hữu ích để liệt kê candidates có cùng tên. Không tự kết luận candidate đầu tiên là process image cuối cùng nếu đó là alias/function/shim.

### 9.2. Chỉ lấy thuộc tính phù hợp

~~~powershell
Get-Command python -All |
    Select-Object Name, CommandType, Definition, Path, Source
~~~

`CommandType` phân biệt alias/function/cmdlet/application. `Path` thường có ý nghĩa cho application/script command info, không phải mọi đối tượng; `Definition` có thể mô tả alias target hay function body; `Source` không đồng nghĩa absolute executable path trên mọi CommandType.

### 9.3. Ví dụ hai PowerShell khác nhau

~~~text
A (giả định): CommandType=Application
              Path=C:\Dev\Python312\python.exe

B (giả định): CommandType=Application
              Path=C:\Dev\Python311\python.exe
~~~

Khi kết quả khác đường dẫn, hỏi process PATH và parent launcher trước. Nếu A/B cùng path nhưng in khác version, kiểm tra file bị thay, launcher, runtime/version manager hoặc phép đo đang ở hai thời điểm khác nhau.

### 9.4. Chỉ lọc native applications

~~~powershell
Get-Command python -All -CommandType Application |
    Select-Object Name, Path
~~~

Kết quả này phục vụ câu hỏi “PowerShell tìm được những executable candidates nào”, **không phải** “lời gọi tên trần có bỏ qua alias/function không”. Giữ cả kết quả `Get-Command python -All`.

### 9.5. `where` là từ dễ gây nhầm

~~~powershell
Get-Command where
Get-Command where.exe -ErrorAction SilentlyContinue
~~~

Trên nhiều PowerShell sessions, `where` là alias tới `Where-Object` chứ không phải Windows locator. Trên Windows, khi muốn gọi tiện ích tìm file, dùng tên rõ `where.exe`. Trên Linux/macOS PowerShell có thể không tồn tại file đó.

### 9.6. Xác minh context host/edition

~~~powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$PID
Get-Location
~~~

Windows PowerShell 5.1 và PowerShell 7+ có profile paths, native argument passing và command discovery behaviors cần kiểm tra theo runtime đích. Đừng so hai terminal mà bỏ qua khác biệt version shell.

## 10. PowerShell — so PATH của process với User/Machine environment

### 10.1. PATH của PowerShell đang chạy

~~~powershell
$env:PATH
~~~

`$env:PATH` là giá trị **process-local**; có thể đã được parent launcher hoặc profile thay đổi sau khi shell tạo. Không tự dùng giá trị registry User/Machine để thay cho PATH actual.

### 10.2. Tách entries đúng platform

~~~powershell
$separator = [Regex]::Escape([IO.Path]::PathSeparator)
$env:PATH -split $separator
~~~

Windows thường dùng `;`, Unix-like `:`. Nếu PATH entries có các đoạn rỗng, phải giữ/chú thích chúng khi phân tích vì có thể ảnh hưởng lookup.

### 10.3. So các scope trên Windows

~~~powershell
[Environment]::GetEnvironmentVariable('Path', 'Process')
[Environment]::GetEnvironmentVariable('Path', 'User')
[Environment]::GetEnvironmentVariable('Path', 'Machine')
~~~

Trên Windows, User/Machine thường là các giá trị lưu bền vững, Process là giá trị của tiến trình hiện tại. Chúng không nhất thiết trùng nhau; nếu cài tool sau lúc IDE mở, một terminal mới **bên trong IDE cũ** vẫn có thể kế thừa env cũ.

### 10.4. Hai PowerShell chạy từ hai parent khác

Một terminal mở từ Start Menu và một terminal nằm trong VS Code có thể có cùng PowerShell version nhưng PATH khác do parent process. Khi xác định nguồn, xem terminal host settings, integrated terminal configuration, cách IDE khởi chạy và thời điểm process được tạo.

### 10.5. Profiles là code, không phải chỉ metadata

`$PROFILE` có thể cho path profile theo một số scope/host; không phải mọi PowerShell session tự chạy tất cả profiles. Không `. $PROFILE` từ nguồn chưa xác minh chỉ để thử: dot-source **thực thi code trong session**. Ưu tiên đọc cấu hình được phép, ghi sự khác biệt, sau đó mới quyết định reload.

### 10.6. Sửa process PATH không sửa service đang chạy

~~~powershell
# Minh họa thay đổi state, không thực thi trong lab:
# $env:PATH = 'C:\ApprovedTools;' + $env:PATH
~~~

Khi sửa trong PowerShell hiện tại, chỉ session đó và các child được tạo **sau** có thể nhận giá trị mới; không cập nhật process đã chạy, service cũ hoặc terminal độc lập khác.

## 11. Windows CMD — where.exe, PATHEXT và current directory

### 11.1. Thu thập context trong CMD

~~~bat
@echo off
ver
cd
echo PATH=%PATH%
echo PATHEXT=%PATHEXT%
where.exe python
~~~

Các lệnh chủ yếu đọc trạng thái. `where.exe` tìm file candidates theo quy tắc của nó, không trả lời câu hỏi PowerShell alias/function sẽ chọn gì.

### 11.2. PATHEXT có thể thay file được chọn

~~~text
C:\Tools\report.exe
C:\Tools\report.cmd
C:\Tools\report.bat
~~~

Lời gọi không ghi extension có thể chọn khác nhau tùy shell, PATHEXT và cơ chế launcher. Một `.cmd` được CMD diễn giải và có thể gọi tool thực ở path khác, khác native `.exe`.

### 11.3. Current directory cũng cần ghi

Một số command search paths Windows/CMD xét current directory. Nếu A mở ở workspace có `tool.cmd`, B mở từ nơi khác, kết quả có thể khác ngay cả khi PATH environment trông giống. Với automation quan trọng, không dựa vào executable cùng tên ở directory không tin cậy.

### 11.4. WindowsApp alias có thể che interpreter

`python.exe` dưới một WindowsApps directory đôi khi là App Execution Alias/launcher liên quan Microsoft Store, không phải Python interpreter mong muốn. Nếu `where.exe python` báo đường dẫn này, kiểm tra alias settings và những installations thật được phê duyệt trước khi chốt nguyên nhân.

### 11.5. CMD internal commands không thể tìm bằng where như files

`cd`, `dir`, `set` là builtins của CMD, không bắt buộc có executable cùng tên. `where.exe dir` không chứng minh `dir` có hoặc không tồn tại trong CMD.

### 11.6. Command Prompt không nhất thiết dùng cùng environment với PowerShell

Hai cửa sổ Windows được mở ở thời điểm/parent khác nhau có thể nhận PATH và PATHEXT khác. Một GUI launcher còn có App Paths/file associations riêng; đừng dùng `where.exe` để suy mọi cách mở chương trình trên Windows.

## 12. Bài thực hành Python — xác minh interpreter thực chạy

Khi đã xác nhận executable path là đáng tin và được phép thực thi, Python có một cách tốt để tự báo identity của interpreter **bên trong process**.

### 12.1. Đối chiếu lookup trước khi chạy

Bash:

~~~bash
type -a python python3
command -v python
~~~

PowerShell:

~~~powershell
Get-Command python, python3 -All |
    Select-Object Name, CommandType, Path, Definition
~~~

Chỉ sau khi kiểm tra source của executable, mới thực thi interpreter để hỏi runtime.

### 12.2. Hỏi Python báo đường dẫn nào

~~~bash
# Chỉ chạy Python đã được xác minh:
python -c 'import sys; print(sys.executable)'
~~~

`sys.executable` báo executable của interpreter theo runtime Python đang chạy. Nó hữu ích hơn chỉ nhìn `python --version`, nhưng không tự xác minh chữ ký hoặc nơi symlink cuối trỏ đến.

### 12.3. Hỏi thêm phiên bản và virtual environment

~~~bash
python -c 'import sys; print(sys.version); print(sys.prefix); print(sys.base_prefix)'
~~~

`sys.prefix` và `sys.base_prefix` thường khác nhau với Python `venv` tiêu chuẩn. Điều này gợi ý process đang trong virtual environment, không thay thế kiểm tra những environment managers khác.

### 12.4. Ví dụ A và B giả định

~~~text
A:
sys.executable = /home/dev/project/.venv/bin/python
sys.prefix     = /home/dev/project/.venv
sys.base_prefix= /usr

B:
sys.executable = /usr/bin/python3
sys.prefix     = /usr
sys.base_prefix= /usr
~~~

Kết luận hợp lý: A đang dùng interpreter venv, B dùng base interpreter. Giả thuyết tiếp theo là A có activation hoặc được IDE cấu hình interpreter của project; chưa cần cài Python mới.

### 12.5. So shell lookup với runtime

Nếu `type -a python` trỏ một shim nhưng `sys.executable` trỏ interpreter khác, đây có thể là thiết kế bình thường của version manager. Đừng đánh dấu là lỗi chỉ vì hai chuỗi path không trùng.

### 12.6. Python Windows launcher

Trên Windows, một số hệ cài Python launcher `py`; cách liệt kê interpreters và syntax phụ thuộc launcher/version. Không dùng `py` như tên đồng nghĩa với `python`. Trước tiên `Get-Command py -All` hoặc `where.exe py`; sau đó đọc tài liệu launcher đã được cài nếu cần.

## 13. Python pip mismatch — cài vào một môi trường, chạy môi trường khác

Một biểu hiện thường đi cùng khác version: terminal A `pip install` báo success, nhưng terminal B `python` không import được package.

### 13.1. Tại sao pip path có thể khác Python path

`pip` thường là wrapper/launcher nằm trên PATH. `pip --version` có thể thuộc interpreter A, trong khi `python` được shell chọn thuộc interpreter B; các aliases, functions và venvs khiến sự khác biệt thường gặp.

### 13.2. Dùng đúng interpreter gọi pip module

~~~bash
# Chỉ dùng với interpreter đã xác minh:
python -m pip --version
~~~

`python -m pip` gắn pip module với interpreter `python` vừa được chọn, thay vì để shell chọn executable `pip` độc lập. Nếu pip module chưa cài trong interpreter đó, lỗi là bằng chứng cần ghi, không tự sửa bằng system-wide install.

### 13.3. Python package import path cũng là một lớp

~~~bash
# Chỉ với Python đã được xác minh và được phép:
python -c 'import sys; print(*sys.path, sep="\n")'
~~~

`sys.path` bị ảnh hưởng bởi interpreter, environment, cwd, startup hooks và package configuration. Một module có thể được import sai từ project local hoặc `PYTHONPATH`, dù `sys.executable` là đúng.

### 13.4. Không cài global package để che nguyên nhân

Tránh `sudo pip install` hoặc sửa Python OS package directories chỉ vì IDE không thấy package. Xác định interpreter của project/test runner, lockfile, environment manager và quyền trước.

### 13.5. Venv activation không phải phép biến đổi toàn hệ

Bash activation thường chỉnh PATH của shell hiện tại. PowerShell/CMD activation dùng scripts riêng, có thể bị profile/policy ảnh hưởng. Một terminal B đang mở sẽ không tự đổi interpreter sau khi A activate.

### 13.6. Cách đóng kết luận

Nếu A và B có `sys.executable` khác, ghi path và môi trường dự kiến của từng project. Sửa IDE interpreter selector, virtual environment activation hoặc script runner đúng scope; không yêu cầu mọi terminal trên máy cùng một Python.

## 14. Shim, version manager và symlink — cùng đường dẫn vẫn có thể ra bản khác

Thỉnh thoảng `type -a node` hoặc `Get-Command python` ở cả A/B trả **cùng path**, nhưng phiên bản runtime khác. Đó không phải nghịch lý nếu file được chọn là **wrapper/shim**.

### 14.1. Shim là một lớp lựa chọn runtime

Version managers như pyenv, asdf, rbenv, nvm, fnm, volta hoặc công cụ doanh nghiệp có thể dùng shell functions/shims/config files để chọn version theo directory, environment hoặc project file.

### 14.2. Cùng shim, khác working directory

~~~text
Terminal A:
cwd=/workspace/project-a
shim=/home/dev/.tool-manager/shims/python
project target=3.12

Terminal B:
cwd=/workspace/project-b
shim=/home/dev/.tool-manager/shims/python
project target=3.11
~~~

Kết quả là **giả định**. Hai session cùng thấy shim, nhưng shim có thể chọn interpreter theo project config. Kiểm tra runtime bằng `sys.executable` và source manager/config được phép xem.

### 14.3. Symlink chain có thể đổi sau install/update

Trên Linux, một path như `/usr/local/bin/tool` có thể link tới `/opt/tool/current/bin/tool`, và `current` trỏ version khác theo thời gian. `type -P` báo path lookup, không mô tả toàn chain.

### 14.4. Dùng metadata/link resolver chỉ đọc

~~~bash
# Thay bằng absolute path thực đã xác minh, chỉ metadata.
# ls -l -- /usr/local/bin/tool
# readlink -- /usr/local/bin/tool
~~~

`readlink` và `stat` options khác GNU/BSD/macOS; `readlink -f` không portable mọi OS. Nếu cần identity, chọn công cụ OS phù hợp và báo hệ đã dùng.

### 14.5. Source của shim có thể thuộc file project

Không đổi file config của version manager để thử nếu project của đồng nghiệp đang dùng nó. Chỉ đối chiếu version pin của project với runtime; mọi thay đổi cần review/scope/rollback.

### 14.6. “Cùng command path” không đủ kết luận

Khi tool chỉ định lại child/runtime, cần biết cả **file launcher**, **interpreter đích**, **working directory**, **environment**, **config** và **version thực tế**. Ghi hai tầng path khác nhau vào biên bản.

## 15. Node.js/npm — vì sao hai terminal chạy khác version?

Node.js đặc biệt dễ có nhiều phiên bản vì project/toolchain pin version, version managers đổi PATH theo shell, và npm scripts có môi trường riêng.

### 15.1. Đầu tiên hỏi shell chọn lệnh nào

Bash:

~~~bash
type -a node npm
command -v node
~~~

PowerShell:

~~~powershell
Get-Command node, npm -All |
    Select-Object Name, CommandType, Path, Definition
~~~

`npm` có thể là script wrapper hoặc shim chứ không phải Node binary. Không suy cùng đường dẫn `npm` có nghĩa cùng Node interpreter.

### 15.2. Runtime Node có thể tự báo process executable

~~~bash
# Chỉ sau khi xác minh node đã được phép chạy:
node -p 'process.execPath'
node -p 'process.version'
~~~

`process.execPath` giúp định danh Node executable của process. Kết hợp với shell lookup để tìm shim/manager và khác biệt theo cwd.

### 15.3. Npm scripts có PATH riêng

Khi chạy `npm run build`, npm thường thêm local `node_modules/.bin` vào PATH của script. Do đó `tsc`, `eslint` hoặc một CLI plugin trong npm script có thể đến từ dependency của project, còn gõ tên đó ngoài terminal lại gọi global version hoặc báo not found.

### 15.4. Đừng dùng npx như phép chẩn đoán vô hại

Một số package executors như `npx`/`npm exec` có thể tải/cài/chạy package tùy version/flags khi local dependency không tồn tại. Với bài chỉ đọc, hãy kiểm tra `Get-Command`/`type` và package metadata trước; chỉ dùng công cụ thực thi khi đã được phê duyệt.

### 15.5. Version manager có thể là shell function

Một manager như nvm thường tác động đến shell startup và PATH, có thể không hiện như binary độc lập theo `which`. Nếu một terminal không nạp initialization script, `node` có thể còn trỏ system installation. Đừng tự copy toàn bộ profile từ A sang B.

### 15.6. Kết luận theo scope

Nếu A chạy Node 22 cho project mới còn B chạy Node 20 cho project cũ, cả hai có thể đúng. Cần so phiên bản pin của từng project, version manager effective selection và lệnh thực thi trong workflow, không chỉ bắt tất cả terminal cùng version.

## 16. Java/JDK — terminal version khác build process

Java có ít nhất ba lớp thường bị nhầm: `java` trên PATH, biến `JAVA_HOME` và runtime/toolchain thực dùng bởi IDE hoặc build daemon.

### 16.1. Bash so Java executable và JAVA_HOME

~~~bash
type -a java
printf 'JAVA_HOME=%s\n' "${JAVA_HOME-}"
printf 'PATH=%s\n' "$PATH"
~~~

Một `JAVA_HOME` đúng không đảm bảo `java` trên PATH chọn binary trong đó. Ngược lại, `java -version` đúng không chứng minh Gradle/Maven/IDE chọn cùng JDK.

### 16.2. PowerShell so tương ứng

~~~powershell
Get-Command java -All |
    Select-Object Name, CommandType, Path
$env:JAVA_HOME
~~~

Bước này chỉ đọc environment và command discovery; không bắt buộc thực thi Java.

### 16.3. Build daemon có vòng đời riêng

Gradle daemon hoặc IDE language server có thể được tạo trước khi PATH/JAVA_HOME đổi; process đó có JVM riêng. Chẩn đoán yêu cầu runtime information từ build process/settings hoặc process metadata được phép, không chỉ terminal mới.

### 16.4. Wrapper script có thể chọn JDK

`./gradlew` hoặc `mvnw` là path cụ thể tới wrapper trong project. Wrapper có thể đọc environment/config rồi chọn Java. Nó không tự bảo đảm binary Java giống `command -v java` của terminal.

### 16.5. Không sửa JAVA_HOME toàn hệ thống theo phản xạ

Thay đổi `JAVA_HOME` cho mọi app có thể làm hỏng project khác. Xác định project toolchain settings, service environment và yêu cầu JDK compatibility trước khi lên phương án.

### 16.6. Bằng chứng chốt

Ghi `java` command candidate, `JAVA_HOME`, build tool/daemon JDK identity và version pin. Phải biết **job nào chạy runtime nào**.

## 17. IDE và terminal tích hợp — cùng laptop chưa chắc cùng environment

Một terminal trong VS Code, JetBrains IDE hoặc remote development workspace có thể là child của một process đã mở từ trước và có startup behavior khác terminal standalone.

### 17.1. Chuỗi parent → child

~~~text
Desktop / login manager
    +--> IDE process (mở lúc 09:00, PATH cũ)
    |       +--> integrated terminal B (mở lúc 11:00, thừa hưởng IDE env)
    |
    +--> standalone terminal A (mở lúc 11:00, PATH mới)
~~~

Sơ đồ minh họa; một số IDE có logic sửa environment của terminal theo cấu hình riêng. Không khẳng định mọi IDE luôn thừa hưởng nguyên PATH mà không can thiệp.

### 17.2. “Mở tab mới” không luôn bằng “process parent mới”

Nếu IDE process chưa restart, một terminal mới trong IDE có thể nhận environment được IDE lưu/tạo từ lúc trước. Cần kiểm tra IDE version/config, integrated terminal settings và cơ chế refresh environment được hỗ trợ.

### 17.3. Selected interpreter khác terminal command

IDE có thể cấu hình Python interpreter tuyệt đối cho debugger/linter/test runner nhưng terminal tích hợp vẫn `python` từ PATH khác. Phải kiểm tra **lời gọi gây sự cố**: terminal command, Run button, debugger hay test runner.

### 17.4. Mở IDE từ shell có thể đổi kết quả

IDE được mở từ terminal đã activate venv/version manager có thể nhận environment khác IDE mở từ GUI. Đây là một giả thuyết cần đo, không phải lời khuyên chạy IDE với quyền cao hoặc sửa profile hệ thống.

### 17.5. Remote development

IDE có thể kết nối WSL, SSH, dev container hoặc remote workspace; terminal tích hợp chạy **trên remote OS/container** trong khi terminal standalone chạy local. Khi đó “hai terminal trên cùng laptop” chỉ mô tả giao diện, không mô tả nơi process chạy.

### 17.6. Cách kiểm tra không phá trạng thái

Trong cả hai terminal, ghi shell/OS/cwd và command discovery. Với IDE app-runner, xem interpreter/executable config được phép và application diagnostics. Không đổi project settings ngay cho đến khi xác minh source of truth.

## 18. WSL, SSH và remote shell — khác phiên bản vì khác máy

Trước khi so PATH, phải chắc **A và B đang chạy trên cùng OS instance**. Hai giao diện terminal có thể nằm trên laptop nhưng một kết nối tới Linux VM, WSL distribution hoặc SSH server.

### 18.1. WSL và Windows là hai command contexts

Windows PowerShell có thể chọn `C:\...\python.exe`, trong khi Bash trong WSL chọn `/usr/bin/python3`. File paths, PATH separator, package managers và executable lookup khác nhau. Một bản Python ở Windows **không tự cài Python vào WSL**.

### 18.2. WSL có thể interop với Windows executable

Một số cấu hình WSL cho phép gọi Windows executables từ Linux shell và thêm Windows PATH entries, nhưng behavior tùy distribution/config. Nếu thấy `python.exe` trong WSL PATH, xác minh nó là Linux interpreter hay Windows executable; không suy mọi distro/CI đều giống.

### 18.3. SSH remote command

~~~bash
# Chỉ minh họa với host được phép truy cập:
# ssh approved-host 'command -v python3; printf "%s\n" "$PATH"'
~~~

Lệnh trong single quotes được chuyển thành remote command; remote server/shell có thể xử lý nó theo cấu hình. Kết quả phản ánh **remote command context**, không phải local terminal và không nhất thiết giống interactive login shell trên remote.

### 18.4. Chạy SSH không tương tác có thể có startup behavior khác

SSH interactive login, SSH remote command, SSH forced command và remote IDE session có thể nạp các startup files khác. Nếu cùng server nhưng khác version, ghi **cách session được tạo** trước khi quy nguyên nhân cho package installation.

### 18.5. Dùng hostname/OS chỉ là một phần chứng cứ

Hostname có thể trùng/được đổi trong containers; prompt có thể tùy chỉnh. Kết hợp context từ launcher, remote connection settings, OS/platform và filesystem mounts khi được phép. Không tự tin chỉ vì prompt “giống nhau”.

### 18.6. Kết luận bài thực hành

Nếu A là Windows PowerShell và B là WSL Bash, không cần bắt chúng dùng cùng binary path. Xác định dự án muốn chạy trên môi trường nào rồi cấu hình toolchain **trong đúng môi trường đó**.

## 19. Container, Kubernetes và CI runner — terminal mới không là app process

Một ứng dụng trong Docker/Kubernetes/CI có environment và filesystem độc lập với host shell. Để chẩn đoán version thực thi, cần xem đúng **image/container/step và process**.

### 19.1. Host và container có PATH khác nhau

Một host có Node 22 không đảm bảo container image có Node 22. Image có thể chỉ chứa runtime Node 20 hoặc binary không có shell. Khi nhìn kết quả A/B, ghi rõ A chạy trên host hay container.

### 19.2. Docker exec tạo process mới

~~~bash
# Mẫu cú pháp, chỉ áp dụng container được phép:
# docker exec APPROVED_CONTAINER /bin/sh -c 'command -v node'
~~~

Nếu image có `/bin/sh`, câu lệnh này đo PATH của **shell exec mới**. Nó **không tự đo** executable image hoặc environment mà application PID cũ sử dụng.

### 19.3. Dev container và terminal tích hợp IDE

IDE có thể attach vào dev container với Node/Python đã pin trong image, trong khi standalone terminal local dùng bản khác. Đây có thể là thiết kế mong muốn để đảm bảo reproducibility. Kiểm tra devcontainer/image config thay vì sửa PATH host.

### 19.4. Kubectl exec có namespace/container cụ thể

~~~bash
# Mẫu cú pháp; không chạy trên production trong bài:
# kubectl exec -n team-namespace POD -c app -- /bin/sh -c 'command -v java'
~~~

Pod có thể gồm nhiều containers/sidecars với runtime khác nhau. Cần ghi Kubernetes context, namespace, Pod, container và image. Pod image minimal có thể thiếu shell; không vì vậy mà app runtime vắng mặt.

### 19.5. CI job/step có PATH thay đổi theo thời gian

Một setup action có thể thêm toolchain directory vào PATH cho các step sau; script chạy trước action có thể chọn version cũ. Một step chạy trong container còn dùng image riêng. Ghi **step nào gọi executable**, shell/OS/runner version và effective PATH tại đúng step đó.

### 19.6. CI environment có thể bị reset giữa steps

Một lệnh `export PATH=...` trong shell process step A không nhất thiết tồn tại ở step B trừ khi CI provider cung cấp cơ chế truyền environment bền vững theo job. Không suy “đã export ở trên thì mọi bước đều thấy”.

### 19.7. Quy trình sửa của CI/container

Nếu root cause thuộc image/CI config, sửa manifest/Dockerfile/setup action đã review, rebuild/rollout theo pipeline và kiểm tra runtime thực. Không chỉnh PATH thủ công trong một container tạm rồi coi đã sửa production.

## 20. Bảo mật — tránh PATH hijacking khi đang chẩn đoán

Version mismatch đôi khi chỉ là cấu hình thiếu nhất quán, nhưng cũng có thể là dấu hiệu một executable không tin cậy đứng trước bản approved.

### 20.1. Dấu hiệu đáng chú ý

~~~text
PATH=/home/shared/writeable-bin:/usr/bin:/bin
tool candidate #1 = /home/shared/writeable-bin/tool
tool candidate #2 = /usr/bin/tool
~~~

Đây là ví dụ giả định. Nếu thư mục đầu bị bên không tin cậy ghi và tool được chạy với quyền cao, có nguy cơ **PATH hijacking**. Không chạy candidate đáng ngờ để hỏi `--version`.

### 20.2. Chỉ định path tường minh là một lớp phòng vệ

Automation quan trọng nên dùng approved absolute executable paths hoặc operation-to-binary mapping, kèm kiểm tra provenance và quyền directory. Absolute path vẫn có thể trỏ symlink bị thay hoặc nạp shared library ngoài ý muốn.

### 20.3. Kiểm tra metadata trước khi thực thi

Với file lạ, lấy owner/permissions/size/package origin/chữ ký số hoặc digest theo OS/policy bằng công cụ metadata được phép. Không suy file an toàn từ `--version` hoặc việc nó nằm trong directory có tên “trusted”.

### 20.4. Không đổi quyền hoặc xóa ứng viên tùy ý

Nếu phát hiện file nghi vấn, ghi evidence và báo người quản trị/security owner. Đừng `chmod 777`, `sudo mv`, xóa file của người khác hoặc chỉnh PATH service có đặc quyền chỉ vì muốn một terminal có version giống terminal kia.

### 20.5. Không tiết lộ secrets qua diagnostics

`env`, full PATH, command-line arguments, process listings và tool logs có thể chứa internal paths, URLs hoặc credentials. Chỉ thu thập thông tin cần thiết, redact khi gửi ticket; tránh chạy lệnh in toàn bộ environment từ service production.

### 20.6. Mục tiêu là đúng quyền và đúng phiên bản

Một bản tool “đúng” nhưng được khởi chạy bởi shell function không được review hoặc process có quyền quá rộng vẫn cần điều tra. Chốt incident phải gồm **binary provenance, process context và authorization**, không chỉ version string.

## 21. Lab 1 — hai Bash terminals với PATH order khác nhau

Đây là bài **đọc và suy luận từ kết quả mô phỏng**. Bạn không cần cài hai bản Python hoặc sửa PATH thật. Nếu máy có sẵn hai terminal Bash, có thể chạy các lệnh **chỉ đọc** tương ứng rồi thay số liệu mẫu bằng kết quả thực.

### 21.1. Chứng cứ giả định từ terminal A

~~~text
$ type python
python is /home/dev/project/.venv/bin/python

$ type -a python
python is /home/dev/project/.venv/bin/python
python is /usr/bin/python

$ printf '%s\n' "$PATH"
/home/dev/project/.venv/bin:/usr/local/bin:/usr/bin

$ python -c 'import sys; print(sys.executable)'
/home/dev/project/.venv/bin/python

$ python --version
Python 3.12.4
~~~

Đây là output giả định của tool tin cậy. Các lệnh `python -c` và `python --version` thực thi interpreter và chỉ nên chạy sau xác minh file được phép.

### 21.2. Chứng cứ giả định từ terminal B

~~~text
$ type python
python is /usr/bin/python

$ type -a python
python is /usr/bin/python

$ printf '%s\n' "$PATH"
/usr/local/bin:/usr/bin

$ python -c 'import sys; print(sys.executable)'
/usr/bin/python

$ python --version
Python 3.11.9
~~~

### 21.3. Nhiệm vụ của học viên

1. Chỉ ra **điểm khác đầu tiên** giữa A và B.
2. Giải thích vì sao thêm `.venv/bin` ở đầu PATH có thể thay interpreter.
3. Xác định có cần dùng `hash -r` trước khi kiểm tra venv không.
4. Đề xuất một phép thử chỉ đọc để xem A có đang ở venv chuẩn hay không.
5. Nêu có bắt buộc sửa B thành 3.12 hay phải xác minh project requirement trước.
6. Đề xuất cách sửa riêng cho terminal B nếu nó cần chạy app của cùng project.

### 21.4. Đáp án phân tích

**Nguyên nhân có cơ sở:** A có `/home/dev/project/.venv/bin` đứng trước và thực thi Python từ đó; B không có entry đó và dùng `/usr/bin/python`. Đây là **mismatch do process PATH/venv**, không có chứng cứ installer bị hỏng.

**Phép đo thêm:** `python -c 'import sys; print(sys.prefix); print(sys.base_prefix)'` trong đúng A và B, chỉ sau khi interpreter tin cậy. Có thể hỏi IDE chọn interpreter path nào và shell startup/venv activation được thực hiện ở đâu.

**Cách sửa có scope:** Cấu hình project runner/IDE hoặc sử dụng interpreter của venv bằng absolute path. Không sửa global Python, không chạy `sudo pip install` và không ép mọi terminal trên máy báo một version nếu chúng phục vụ project khác nhau.

### 21.5. Điểm cần phản biện

Nếu `type -a` cho thấy function `python`, thì chỉ nhìn PATH trong bảng giả định là chưa đủ. Bài yêu cầu đọc đủ evidence mới nêu root cause.

## 22. Lab 2 — command shadowing không nhất thiết do PATH

Một terminal có thể chọn **shell function** trùng tên command trước executable. Lab sau dùng một tên tự tạo `demo_tool_for_shell_lab` để tránh va chạm chương trình thật.

### 22.1. Thử với Bash đang được phép sử dụng

~~~bash
# Lệnh minh họa chỉ định nghĩa function trong một Bash child mới.
# Không ghi file, không đổi PATH của shell mẹ.
bash --noprofile --norc -c '
demo_tool_for_shell_lab() {
    printf "%s\n" "function version"
}
type demo_tool_for_shell_lab
demo_tool_for_shell_lab
'
~~~

Kỳ vọng: Bash child thấy function và in `function version`. Bash parent không được thay PATH hay function. Đây là **mô phỏng command resolution**, không nói rằng Python thật đã bị shadow.

### 22.2. Thử với PowerShell trong scriptblock scope

~~~powershell
# Chạy chỉ với PowerShell được phép; function ở scope con.
& {
    function demo_tool_for_shell_lab { 'function version' }
    Get-Command demo_tool_for_shell_lab |
        Select-Object Name, CommandType, Definition
    demo_tool_for_shell_lab
}
~~~

Kỳ vọng: `CommandType` là Function trong scope block; function được tạo ở child scope, không phải file trên PATH. Không dùng tên `python` hay `git` để tránh can thiệp tool thật.

### 22.3. Câu hỏi

- Tại sao thay PATH không ảnh hưởng tới function đang được shell ưu tiên?
- Tại sao external `which` có thể không biết function trong Bash cha?
- Vì sao `Get-Command -CommandType Application` có thể cho danh sách file mà không phản ánh function cùng tên?
- Lab này đã chứng minh interpreter của một real application chưa?

### 22.4. Đáp án

Function được định nghĩa trong shell namespace. Tìm file trên PATH chỉ áp dụng khi cơ chế command resolution cần external executable. `type`/`Get-Command -All` cho thông tin về các lớp tên lệnh; `which` ngoại trú thường không biết shell function/alias. Lab **chưa** kiểm tra runtime của application ngoài.

### 22.5. Dấu hiệu cần tìm trong incident thật

Khi `type python` báo function, dùng `declare -f python` chỉ đọc; PowerShell dùng `Get-Command python -All` và xem `Definition`. Sau đó kiểm tra function/wrapper chuyển tiếp tới đâu và nó được nạp từ profile/module đáng tin nào.

## 23. Lab 3 — PowerShell và CMD nhìn cùng tên nhưng khác kết quả

Bài lab mô phỏng hai terminal trên Windows: một PowerShell, một CMD. Không cần có Python trên máy học viên để giải thích chứng cứ.

### 23.1. Chứng cứ A: PowerShell

~~~text
PS> Get-Command python -All | Select Name,CommandType,Path

Name    CommandType  Path
----    -----------  ----
python  Alias
python  Application  C:\Tools\Python312\python.exe
python  Application  C:\Tools\Python311\python.exe
~~~

Chứng cứ giả định: PowerShell có **alias** tên `python`, nên file search results một mình không mô tả đầy đủ lời gọi tên trần.

### 23.2. Chứng cứ B: CMD

~~~text
C:\> where.exe python
C:\Tools\Python312\python.exe
C:\Tools\Python311\python.exe
~~~

CMD `where.exe` không liệt kê alias của PowerShell. Hai output này không mâu thuẫn: chúng đến từ **hai command-discovery mechanisms**.

### 23.3. Nhiệm vụ

1. Bản ghi nào chứng minh PowerShell có alias?
2. `where.exe` có biết alias PowerShell không?
3. Cần truy vấn thuộc tính nào để biết alias trỏ tới đâu?
4. Có thể kết luận file 3.12 đã là executable thực chạy trong PowerShell chưa?
5. Làm gì nếu `python` trong PowerShell đưa ra Microsoft Store thay vì interpreter?

### 23.4. Đáp án

`CommandType=Alias` là bằng chứng cần phân tích thêm. Dùng `Get-Command python -All | Select Name,CommandType,Definition,Path`. `where.exe` chỉ định vị files, không phản ánh aliases/functions PowerShell. Cần xem alias target và runtime thực tế mới kết luận. Nếu có WindowsApps App Execution Alias, kiểm tra settings và executable installations theo chính sách.

### 23.5. Bài học

**Công cụ chẩn đoán trả lời đúng một câu hỏi cụ thể**. Đừng gọi “cả hai báo khác nhau nên một bên sai” trước khi hiểu shell, process environment và precedence.

## 24. Lab 4 — cùng shim path, khác version theo thư mục dự án

Bài này luyện phân biệt **path của launcher** với **interpreter mà launcher chọn**. Không yêu cầu cài pyenv/asdf/nvm, chỉ đọc dữ liệu mô phỏng.

### 24.1. Chứng cứ từ terminal A

~~~text
$ pwd
/workspace/project-a
$ type -a python
python is /home/dev/.manager/shims/python
$ python -c 'import sys; print(sys.executable)'
/opt/python/3.12/bin/python
$ python --version
Python 3.12.4
~~~

### 24.2. Chứng cứ từ terminal B

~~~text
$ pwd
/workspace/project-b
$ type -a python
python is /home/dev/.manager/shims/python
$ python -c 'import sys; print(sys.executable)'
/opt/python/3.11/bin/python
$ python --version
Python 3.11.9
~~~

### 24.3. Câu hỏi điều tra

1. PATH lookup có thật sự khác nhau không?
2. Vì sao `type -a` bằng nhau mà `sys.executable` khác?
3. Có bằng chứng nào cho thấy package manager cài hỏng không?
4. Kiểm tra tiếp ở vị trí nào: shim, project version config, cwd hay hệ thống?
5. Nếu hai project yêu cầu version khác nhau, sự khác biệt có phải bug?

### 24.4. Đáp án

**Lookup file candidate giống nhau:** cả hai chọn shim path. **Runtime khác nhau:** `sys.executable` cho hai interpreters. Giả thuyết khả dĩ là shim lựa chọn theo cwd/config, nhưng chưa khẳng định manager cụ thể khi chưa thấy source. Kiểm tra config pin của từng project, manager commands đã được phê duyệt và cwd. Nếu requirements khác nhau, đây có thể là behavior **đúng thiết kế**.

### 24.5. Phép thử có thể bác bỏ giả thuyết

Trong đúng terminal A, không cần sửa file: ghi output của manager configured/current version (nếu tài liệu manager và policy cho phép) cùng path project; so với B. Nếu việc chọn runtime **không** theo cwd/config, xem environment variables, symlink target và wrapper logic.

### 24.6. Tránh một “cách sửa” sai

Không ép global PATH trực tiếp vào một Python interpreter chỉ để cả hai hiển thị như nhau, vì như vậy có thể vô hiệu hóa project-local version selection và làm hỏng reproducibility.

## 25. Lab 5 — IDE terminal, service và CI chạy ba bối cảnh khác

Một script báo đúng version trong terminal nhưng tool chạy từ IDE Run button hoặc CI lại là bản khác. Để giải, tách **lời gọi nào** khỏi **cửa sổ đang nhìn**.

### 25.1. Mẫu bảng so ba cơ chế thực thi

| Phép đo | Terminal standalone | IDE Run/Debug | CI job |
| --- | --- | --- | --- |
| Executable được gọi | Theo command discovery | Theo IDE interpreter config | Theo runner/job config |
| PATH của caller | Terminal process | IDE/app child | CI step/process |
| CWD | Terminal hiện tại | Workspace/runtime settings | Job workspace |
| Toolchain setup | Shell profile/venv | IDE settings/plugins | Setup action/container image |
| Runtime evidence | `sys.executable`/`process.execPath` | App diagnostics/log | Log trong đúng job step |

Bảng này là khung đo, không phải khẳng định các kết quả giống/khác nhau.

### 25.2. Bài thực hành với dữ liệu giả

~~~text
Stand-alone Bash: node 22, cwd=/workspace/app
IDE Run button:  node 20, configured runtime=/opt/node20/bin/node
CI step:         node 18, container image=node:18
~~~

Điểm chung là giao diện cùng project; điểm khác là **launcher contract**. Không thể sửa CI image bằng cách đổi PATH trong Bash terminal local.

### 25.3. Câu hỏi

- Chỗ nào quyết định runtime của IDE Run button?
- Chỗ nào quyết định runtime CI step?
- PATH của terminal độc lập có thay app/container process đã khởi động không?
- Nếu project pin Node 20, môi trường nào có thể đang đúng?
- Phép đo nào cần thu trong đúng process để tránh nhầm?

### 25.4. Đáp án

IDE runtime settings và CI image/setup action là những nguồn cấu hình cần kiểm tra đầu tiên; PATH của terminal standalone không quyết định trực tiếp. Nếu project pin Node 20, IDE có thể đang đúng còn terminal/CI lệch. Đo `process.execPath`/`process.version` từ chính process hoặc application diagnostics được phép.

### 25.5. Bài nâng cao: phiên hiện tại khác process đang chạy

Nếu IDE debugger process đã khởi động lúc 09:00 còn terminal mới mở lúc 10:00, việc `Get-Command node` ở 10:00 không chứng minh debugger đang dùng binary mới. Cần process start time, image/runtime identity và quyền xem metadata phù hợp.

### 25.6. Không dùng console screenshot làm bằng chứng duy nhất

Một screenshot có thể thiếu cwd, shell, launcher, PATH, PID hoặc chỉ cho output một công cụ không phải app đang lỗi. Ghi dữ liệu có cấu trúc, phiên bản và thời điểm từ **đúng nơi lệnh thực chạy**.

## 26. Chọn cách sửa đúng phạm vi và có rollback

Khi đã xác minh root cause, **biện pháp sửa nhỏ nhất** thường hiệu quả hơn việc sửa PATH toàn hệ thống hoặc cài lại mọi chương trình.

### 26.1. Nếu khác biệt do PATH của shell process

Giải pháp có thể là sửa cấu hình shell/terminal launcher **của project hoặc account liên quan**, hoặc dùng absolute executable path ở script cần sự ổn định. Cần hiểu PATH hiện đến từ đâu, vị trí entry mới và side effects tới lệnh khác.

### 26.2. Nếu khác biệt do Bash hash

Sau khi lưu evidence, có thể thử `hash -r` ở **đúng Bash session** để làm mới cache. Không áp cho PowerShell/CMD như một lệnh chung. Nếu không đổi kết quả, giả thuyết cache bị bác bỏ.

### 26.3. Nếu khác biệt do alias/function

Kiểm tra nguồn định nghĩa trong startup profile/module, quyền sở hữu và lý do tồn tại. Chỉ chỉnh định nghĩa bằng thay đổi được review; không tự xóa function/alias khỏi global profile của người khác để ép tool chọn binary.

### 26.4. Nếu khác biệt do Python venv

Cấu hình IDE/test runner dùng `/path/to/project/.venv/bin/python` hoặc đường dẫn interpreter tương ứng trên Windows, hoặc activate venv cho riêng project. Điều quan trọng là **project job chọn interpreter đúng**; không cần global Python đổi.

### 26.5. Nếu khác biệt do version-manager shim

Sửa project version pin/config/manager initialization khi có quyền và biết requirements. Không bypass shim bằng global PATH override nếu các dự án cần versions khác nhau.

### 26.6. Nếu khác biệt do IDE parent environment

Xác định cách IDE tạo terminal/debugger process và cách refresh env được hỗ trợ. Khởi động lại IDE theo quy trình có thể làm nó nhận PATH mới, nhưng không thay config source-of-truth của một project runner. Đừng đóng các công việc chưa lưu chỉ để thử.

### 26.7. Nếu khác biệt do CI runner/container/service

Sửa job config/setup action/image build/service unit hoặc manifest, rồi triển khai theo quy trình đã phê duyệt. Một `export PATH` ở laptop không đổi runtime của CI hoặc service đã chạy.

### 26.8. Nếu file tồn tại nhưng không đáng tin

Đây là vấn đề integrity/security; **không thực thi file**, không chmod rộng hơn, không xóa dữ liệu tùy ý. Báo chủ sở hữu hệ thống, xác minh artifact/package provenance và kiểm tra directory permissions.

### 26.9. Kế hoạch rollback tối thiểu

~~~text
Cause: <evidence-backed source>
Intended scope: <project/shell/IDE/CI/service>
Change owner: <approved owner>
Before: <resolved command type/path/runtime/version>
Change: <one reviewed configuration update>
Expected after: <same invocation, correct runtime>
Rollback: <restore previous config/version image>
Verification: <same shell/cwd/launcher + business test>
~~~

Không ghi những trường chưa được xác minh là sự thật. Với production, xác nhận ảnh hưởng ngoài ý muốn và cửa sổ triển khai trước khi thay đổi.

### 26.10. Đo lại trong **đúng context**

Nếu lỗi trong IDE Run button, không chỉ chạy lại `python --version` trong terminal A. Nếu lỗi trong CI, cần xem đúng step; nếu lỗi trong service, cần kiểm tra process runtime sau rollout/restart theo quyền và quy trình. So **cùng loại bằng chứng** trước/sau.

### 26.11. Không đồng nhất “cùng phiên bản” với “đúng phiên bản”

Một project có thể cố ý yêu cầu Python 3.11, trong khi system Python 3.12. Kết quả sửa đúng là application dùng bản phù hợp và tests pass, không nhất thiết mọi shell cùng một version.

### 26.12. Duy trì tái lập

Ưu tiên project-local pin/toolchain, lockfile, container image digest, trusted absolute tool paths trong automation, và document cách tạo environment. Việc “thêm một PATH entry vào cuối .bashrc” mà không ghi lý do thường tái tạo sự cố khi người khác mở terminal khác.

## 27. Runbook 30 bước chẩn đoán hai terminal khác version

Runbook sau là **một chuỗi ra quyết định**, không phải 30 lệnh phải chạy. Mục đích là thu thập evidence ít rủi ro, phân loại nguyên nhân, sửa có kiểm soát và chứng minh kết quả.

### 27.1. Giai đoạn A — mô tả sự cố

1. Ghi tên command và arguments chính xác ở A/B, không chỉ ảnh chụp thông báo lỗi.
2. Ghi phiên bản mà mỗi terminal in và thời điểm quan sát.
3. Ghi phiên bản **mà dự án yêu cầu**, theo nguồn được review.
4. Xác minh hai lệnh có chạy **trên cùng OS/máy/container** hay không.
5. Xác minh terminal application, shell executable/version và user/identity.
6. Ghi cwd của đúng process/shell có sự cố.
7. Không sửa PATH, profile, venv hoặc package installation trước khi có chứng cứ.
8. Nếu candidate executable không đáng tin, dừng việc thực thi và chuyển theo quy trình bảo mật.

### 27.2. Giai đoạn B — command resolution

9. Với Bash, chạy `type -a NAME` và `command -v NAME` trong A/B.
10. Nếu Bash báo function/alias, xem định nghĩa bằng `declare -f`/`alias`.
11. Nếu nghi Bash cache, ghi `hash -t NAME` trước khi làm mới.
12. Với PowerShell, xem `Get-Command NAME -All` và `CommandType`/`Definition`/`Path`.
13. Với CMD, xem `where.exe NAME`, current directory, PATH và PATHEXT.
14. Phân biệt command lookup results với process image/launcher.
15. Nếu không tìm thấy, kiểm tra path directory, execute permission/ACL và tên command trước khi cài thêm tool.

### 27.3. Giai đoạn C — PATH và nguồn tạo môi trường

16. Chụp PATH của đúng process A/B, giữ thứ tự entries; redact khi chia sẻ.
17. Đối chiếu directories ưu tiên nơi có executable cùng tên.
18. Ghi parent launcher: GUI/IDE, terminal độc lập, SSH, WSL, container, CI, service.
19. Xác định login/interactive/non-interactive startup và profile scope.
20. Xác minh venv/version manager activation, project cwd và config pin khi phù hợp.
21. Nếu cùng path candidate, kiểm tra symlink/shim/wrapper chain và source đáng tin.
22. Không dùng cache reset/reload profile làm phương pháp đo trước, vì có thể xóa mất chứng cứ.

### 27.4. Giai đoạn D — runtime/process thực chạy

23. Khi executable đã được xác minh và được phép, hỏi Python `sys.executable`, Node `process.execPath` hoặc app-specific runtime identity.
24. Nếu có process đã chạy, kiểm tra PID/start time/image path bằng API được phép, không suy từ shell mới.
25. So toolchain runtime của debugger/build daemon/CI job với terminal command.
26. Đối chiếu dependency/version từ đúng runtime, ví dụ `python -m pip` thay vì `pip` độc lập.

### 27.5. Giai đoạn E — kết luận và sửa

27. Viết root cause với ít nhất hai chứng cứ đối chiếu A/B và một phép thử loại trừ giả thuyết khác.
28. Chọn nơi sửa nhỏ nhất và được quản lý: project, shell profile, IDE, CI, image hay service.
29. Chuẩn bị rollback, áp dụng qua quy trình được phê duyệt, rồi kiểm tra lại trong cùng context.
30. Ghi kết quả before/after gồm command type/path, actual runtime/version, exit status và test nghiệp vụ; báo giới hạn/điều chưa xác minh.

### 27.6. Một báo cáo chốt cần gì?

~~~text
STATUS: <resolved / unresolved / blocked>
INCIDENT: <identifier>
EXPECTED_RUNTIME: <project requirement>
A: <shell, cwd, PATH precedence, resolved type/path, runtime/version>
B: <shell, cwd, PATH precedence, resolved type/path, runtime/version>
DIFFERENCE_LAYER: <name lookup / PATH / cache / shim / launcher / process>
ROOT_CAUSE: <evidence, not intuition>
CONFIDENCE_AND_GAPS: <what is not yet verified>
FIX_SCOPE: <reviewed config location>
ROLLBACK: <approved plan>
RETEST: <same invocation/runner, observed output and exit code>
SECURITY: <redacted paths; executable provenance checked if necessary>
~~~

Kết luận “đã sửa” chỉ nên ghi sau khi **đúng workflow bị lỗi** được kiểm tra thành công, không chỉ có một terminal bất kỳ báo version mong muốn.

## 28. Ma trận triệu chứng: đừng nhầm tầng gây sai version

| Hiện tượng | Giả thuyết chính | Bằng chứng cần xem | Không nên làm ngay |
| --- | --- | --- | --- |
| Bash `type` báo function | Function che executable | `declare -f NAME`, `type -a` | Cài lại tool |
| Bash `which` khác `type` | Alias/function/builtin | `type NAME`, `command -V` | Coi which là nguồn duy nhất |
| Bash `hash -t` cho path cũ | Cached lookup | Hash vs candidates/PATH | Xóa file ngoài |
| PATH A có venv/bin đầu, B không | Venv/activation scope | `type -a`, `sys.executable` | Sửa Python toàn hệ |
| PATH giống nhưng runtime khác | Shim/config/parent/alias | Shim chain, cwd, runtime | Sửa PATH vô điều kiện |
| Cùng shim, khác project cwd | Project-specific version pin | Manager config + effective runtime | Bỏ manager |
| IDE terminal khác terminal standalone | Parent env/profile | IDE launch/time/settings | Cài lại IDE |
| IDE Run button khác terminal IDE | Interpreter selector/debugger | App-runner executable path | Chỉ đổi terminal PATH |
| CMD `where.exe` khác PowerShell | Different command discovery | `Get-Command -All` vs where | Gọi một tool sai |
| PowerShell `where` không tìm file | Alias tới Where-Object | `Get-Command where` | Gỡ Windows tool |
| Python Windows mở Store | App Execution Alias | WindowsApps candidate/alias | Tự xóa file WindowsApps |
| PowerShell 5.1 vs 7 khác output | Host/profile/native binding | `$PSVersionTable`, command lookup | Copy profile mù quáng |
| CMD thấy .cmd trước .exe | PATHEXT/suffix/wrapper | `where.exe`, target extension | Sửa PATHEXT toàn máy |
| `pip` cài rồi app không import | Pip/interpreter mismatch | `python -m pip`, `sys.executable` | `sudo pip install` |
| `node` trong npm script khác ngoài | Local node_modules/.bin | Script PATH/config | Global install tùy ý |
| `java -version` đúng, Gradle sai | Daemon/JAVA_HOME/toolchain | Build runtime settings | Sửa global JDK |
| SSH session khác local | Remote OS/login config | Connection/remote shell/PATH | Sửa laptop PATH |
| WSL Bash khác Windows PS | Khác OS instance | WSL distro and exe paths | Đồng nhất directories |
| Docker shell khác host | Image/filesystem/PATH riêng | Image, container, process | Cài vào host |
| Kubectl exec khác app runtime | Exec process khác PID app | Container/image/app logs | Kết luận app từ exec env |
| CI step B khác step A | Scope của setup action | Job/step environment | Export trong local |
| Mở terminal mới không đổi | Parent IDE env/config | IDE process lifetime | Lặp tab mới |
| Bản đúng path nhưng `--version` sai | Wrapper/symlink/runtime | File chain + process | Chốt từ path alone |
| Binary file tồn tại nhưng không chạy | Permission/format/ABI | File metadata, OS errors | Thêm PATH |
| File nghi vấn đứng trước PATH | Shadowing/security | Directory ACL/provenance | Chạy `--version` file lạ |
| PATH mới nhưng service cũ | Process đã khởi động | PID/start/image identity | Chỉ chỉnh profile |
| Version đúng nhưng app test lỗi | Dependencies/runner/args | Actual workflow diagnostics | Kết luận resolved |
| Truy vấn thông tin thiếu quyền | OS privacy/security policy | Approved diagnostic channel | Nâng quyền không phép |

### 28.1. Kết quả “không tìm thấy” không đồng nghĩa chưa cài

Shell không thể phân giải tên ở đúng context có thể do PATH, permissions, tên command, alias/module hoặc script environment. Binary vẫn có thể tồn tại ngoài PATH hoặc dưới tên khác. Đừng chạy installer trước khi xác minh.

### 28.2. Kết quả “permission denied” không phải vấn đề version

Một executable đúng path nhưng thiếu execute permission, bị OS policy chặn hoặc thiếu interpreter có thể báo lỗi. Thêm path directory không khắc phục permission/format. Nên đọc metadata và diagnostic phù hợp.

### 28.3. Hai terminal cùng version vẫn có thể khác executable

A và B đều báo Python 3.12 nhưng dùng interpreters khác paths hoặc venv khác. `--version` chỉ cho số phiên bản, không chứng minh dependencies/cwd hoặc file identity giống nhau.

### 28.4. Bash `type -a` có nhiều file không luôn là bất thường

Multiple candidates là bình thường khi hệ có nhiều package installations/versions. Điều quan trọng là ai đang chọn bản nào, theo config nào, với mục đích gì.

### 28.5. PowerShell `Get-Command` trả module function

Một module có thể expose command tên trùng native utility. Trước khi dùng `where.exe` để bác bỏ, nhớ rằng PowerShell lookup có command type precedence và module discovery riêng.

### 28.6. Mã thoát, stderr và business output

Một CLI có thể in version nhưng trả nonzero hoặc wrapper không thực hiện operation. Khi test fix, xác minh exit status và workflow chứ không chỉ đọc stdout. Bash `$?` phải chụp ngay; PowerShell native `$LASTEXITCODE` khác `$?` boolean.

### 28.7. Khi nào dừng điều tra để báo blocker?

Nếu executable path bị nghi tampering, quyền xem process metadata bị hạn chế, remote environment không truy cập được hoặc requirements không xác định, ghi **blocker cụ thể** và owner cần hỗ trợ. Không tự đoán hoặc mở rộng quyền.

### 28.8. Chất lượng chứng cứ và độ chắc chắn

Một root cause tốt có ít nhất: lệnh lookup ở A/B, source of selected file/shim, effective runtime hoặc process evidence, giải thích **tại sao** source làm khác version và một thử nghiệm có thể bác bỏ giả thuyết. Nếu thiếu mắt xích, ghi “giả thuyết” chứ không ghi “đã xác nhận”.

## 29. Bài tập A–Z kèm đáp án

Các bài tập đều dùng dữ liệu mô phỏng. Người học cần xác định **loại bằng chứng**, **nguyên nhân có khả năng** và **bước tiếp theo an toàn**. Không cần cài/gỡ package, sửa global PATH hay thực thi chương trình không được xác minh.

### Bài tập A — Hai phiên bản Python

**Dữ kiện:** A báo 3.12, B báo 3.11. Cả hai cùng laptop.

**Đáp án:** Chưa đủ kết luận. Xác định shell/OS/process PATH/cwd, command resolution và interpreter path từng bên. Cùng laptop không đảm bảo cùng environment.

### Bài tập B — PATH order

**Dữ kiện:** A có `/venv/bin:/usr/bin`, B có `/usr/bin`; cả hai có `python` ở những directory tương ứng.

**Đáp án:** Venv path ở A đứng trước là giả thuyết mạnh; xác minh `type -a` và `sys.executable` trước khi chốt. Không cần cài lại Python.

### Bài tập C — which khác type

**Dữ kiện:** Bash `which python` báo `/usr/bin/python` nhưng `type python` báo function.

**Đáp án:** External which chủ yếu tra file trên PATH và không nhất thiết biết function trong Bash cha. Xem `declare -f python`, không gọi which là nguồn sự thật duy nhất.

### Bài tập D — Không có hash entry

**Dữ kiện:** `hash -t tool` trả nonzero, nhưng `type -a tool` tìm thấy file.

**Đáp án:** Không có cached path không có nghĩa command không cài. Đây là hai trạng thái khác nhau; không cần reset hash chỉ vì bảng trống.

### Bài tập E — Cache đang nhớ path cũ

**Dữ kiện:** Bash hash table báo `/old/bin/tool` còn PATH nhìn thấy `/new/bin` đứng trước.

**Đáp án:** Ghi bằng chứng, xác minh shell/cached path và xem Bash có gán lại PATH chưa. Nếu được phép, thử `hash -r` trong **session thử nghiệm** rồi so lookup; không xóa file.

### Bài tập F — Tab mới vẫn báo version cũ

**Dữ kiện:** Mở thêm tab trong IDE nhưng version không đổi, standalone terminal đã mới.

**Đáp án:** IDE parent environment hoặc terminal settings có thể giữ PATH cũ. Điều tra launcher/IDE process/terminal config; không mặc định mỗi tab đọc environment mới từ hệ điều hành.

### Bài tập G — Python interpreter selector

**Dữ kiện:** IDE Run button dùng Python 3.11, terminal tích hợp dùng Python 3.12.

**Đáp án:** Run button có interpreter setting riêng, không nhất thiết dùng PATH của terminal. Kiểm tra cấu hình runner/debugger và app runtime `sys.executable`.

### Bài tập H — Venv activation

**Dữ kiện:** Terminal A đã activate venv, B chưa.

**Đáp án:** Activation thường sửa PATH của shell A; B không tự thừa hưởng. B có thể cần đúng interpreter project hoặc kích hoạt environment cho riêng session, không cần cài lại Python.

### Bài tập I — pip mismatch

**Dữ kiện:** `pip --version` của A thuộc một venv, nhưng app chạy bằng interpreter khác.

**Đáp án:** Dùng `/path/to/app/python -m pip --version` để xem pip module của đúng runtime. Cài package global thường không giải quyết sai interpreter.

### Bài tập J — JAVA_HOME

**Dữ kiện:** `java -version` trong terminal báo JDK 21, build tool vẫn dùng JDK 17.

**Đáp án:** Kiểm tra `JAVA_HOME`, Gradle/Maven/IDE toolchain settings, daemon/process runtime; PATH lookup của terminal không chứng minh JVM build đang chạy.

### Bài tập K — Cùng shim khác runtime

**Dữ kiện:** `command -v python` trong hai terminal cùng `~/.manager/shims/python`, nhưng `sys.executable` khác.

**Đáp án:** Shim có thể chọn interpreter theo cwd/project config hoặc environment. Kiểm tra manager settings, interpreter runtime và project requirements, không coi cùng shim là cùng binary cuối.

### Bài tập L — Node npm script

**Dữ kiện:** `eslint` trong `npm run lint` có version khác `eslint` ở terminal.

**Đáp án:** Npm scripts thường bổ sung `node_modules/.bin` vào PATH. Đối chiếu local dependency và script environment; không cài global ngay.

### Bài tập M — PowerShell where

**Dữ kiện:** Người học dùng `where python` trong PowerShell rồi kết luận không có Python.

**Đáp án:** `where` thường alias `Where-Object`. Dùng `Get-Command python -All`; nếu muốn Windows file locator, dùng `where.exe python` trên Windows.

### Bài tập N — PowerShell Get-Command -All

**Dữ kiện:** `Get-Command foo -All` báo function và application, trong khi `Get-Command foo -CommandType Application` chỉ báo executable.

**Đáp án:** Việc lọc Application loại function khỏi kết quả, không chứng minh function không ảnh hưởng lời gọi `foo`. Xem full command discovery và function `Definition`.

### Bài tập O — Windows PATHEXT

**Dữ kiện:** Directory chứa `tool.cmd` và `tool.exe`. CMD và một launcher khác chạy khác file.

**Đáp án:** Kiểm tra `PATHEXT`, explicit extension, shell/API command search rules và current directory. Không tự sửa PATHEXT toàn máy trước khi xác định contract.

### Bài tập P — Windows Store Python

**Dữ kiện:** Một terminal gõ `python` xuất hiện gợi ý cài từ Store; terminal kia có Python thật.

**Đáp án:** Có thể một Windows App Execution Alias/launcher được chọn. Dùng `Get-Command python -All`/`where.exe python`, xác minh WindowsApps candidate và interpreter installations theo quyền.

### Bài tập Q — Service cũ

**Dữ kiện:** PATH của terminal đã được cập nhật, nhưng service đang chạy vẫn dùng Java cũ.

**Đáp án:** Service process có thể khởi động trước khi đổi env và vẫn giữ JVM cũ. Kiểm tra process image/start time và service configuration; rollout/restart có kiểm soát nếu được phê duyệt.

### Bài tập R — SSH remote command

**Dữ kiện:** Local Bash thấy tool 2.0, SSH remote command thấy tool 1.0.

**Đáp án:** Khác host/process và có thể khác startup shell. Ghi remote PATH/shell/context; không sửa local PATH để giải quyết remote environment.

### Bài tập S — WSL

**Dữ kiện:** Windows PowerShell chạy Python 3.12, WSL Bash chạy Python 3.11.

**Đáp án:** Hai OS contexts với filesystem/package managers khác nhau. Xác minh dự án định chạy trên OS nào; không coi mismatch là lỗi cài đặt máy tính.

### Bài tập T — Docker exec

**Dữ kiện:** `docker exec ... which node` báo bản 22 nhưng app log báo bản 20.

**Đáp án:** Exec tạo process mới, chưa chắc cùng environment/path và executable của app process cũ. Cần biết container/image/entrypoint, app runtime/start time và liệu có nhiều containers.

### Bài tập U — CI setup action

**Dữ kiện:** CI step 1 có Node 18, step 3 có Node 22 sau setup action.

**Đáp án:** Setup action có thể đổi PATH/toolchain cho step sau; hai bước không nhất thiết cùng environment. Kiểm tra thứ tự job và nơi app thực sự chạy.

### Bài tập V — Binary có trong PATH nhưng không chạy được

**Dữ kiện:** `type -a tool` thấy file nhưng chạy báo permission denied.

**Đáp án:** Lookup và thực thi là hai điều kiện khác. Kiểm tra file/mount permissions, interpreter, OS loader/architecture và identity của user. Không thêm thư mục đó vào PATH lần nữa.

### Bài tập W — File lạ đứng trước

**Dữ kiện:** PATH của service quyền cao bắt đầu bằng shared writable directory có executable trùng tên.

**Đáp án:** Có nguy cơ PATH hijacking. Không thực thi candidate lạ; ghi evidence metadata, báo security owner, thay đổi PATH/permissions đúng quy trình.

### Bài tập X — Đúng version nhưng import lỗi

**Dữ kiện:** Hai terminal cùng Python 3.12 nhưng một bên không import được package.

**Đáp án:** Version string không chứng minh interpreter path, `sys.path`, venv hoặc dependencies giống nhau. So `sys.executable`, prefix và module path của đúng app process.

### Bài tập Y — Chọn phiên bản “mới nhất”

**Dữ kiện:** B dùng JDK 17 theo project toolchain; A có JDK 21. Có nên sửa B thành JDK 21 không?

**Đáp án:** Chưa. Cần xem requirements của project và build compatibility. Version mới nhất không luôn đúng; kiểm tra job thực tế rồi sửa nếu lệch contract.

### Bài tập Z — Khi nào được ghi “đã giải quyết”?

**Dữ kiện:** Terminal A/B giờ đều báo Node 22, nhưng CI build vẫn dùng Node 18.

**Đáp án:** Incident chưa giải quyết nếu CI là workflow bị lỗi. Cần sửa đúng runner/job/image, tái chạy build bằng approved pipeline và ghi process/runtime/exit status/artifact evidence.

### 29.1. Bảng Đúng/Sai củng cố

| Nhận định | Đúng/Sai | Giải thích |
| --- | --- | --- |
| Hai terminal cùng máy chắc có cùng PATH | Sai | Process environment khác |
| Mỗi tab terminal mới tự thấy PATH mới của toàn hệ | Sai | Phụ thuộc parent/launcher |
| Bash `type` có thể báo alias/function | Đúng | Shell-aware lookup |
| External `which` luôn biết Bash functions | Sai | Thường không có shell state |
| `command -v` luôn trả absolute executable path | Sai | Có thể builtin/function/alias |
| Bash hash table trống chứng minh tool chưa cài | Sai | Chỉ chưa cache |
| `hash -r` có thể làm mới Bash cached paths | Đúng | Chỉ trong shell session |
| `hash -r` sửa được mọi sai version | Sai | Không sửa venv/shim/IDE/service |
| PATH entry đứng trước có thể thay command được chọn | Đúng | Theo search rules |
| Thêm PATH vào shell A tự đổi terminal B | Sai | Process-local |
| IDE Run button luôn dùng Python của terminal tích hợp | Sai | Có interpreter settings riêng |
| Python `sys.executable` hữu ích xác minh interpreter | Đúng | Process runtime evidence |
| `pip` luôn thuộc đúng `python` trên PATH | Sai | Có thể khác installation |
| `python -m pip` gắn pip với interpreter được gọi | Đúng | Nếu pip module available |
| Cùng shim path luôn có cùng runtime version | Sai | Theo manager/project config |
| Npm scripts có thể thêm local `node_modules/.bin` | Đúng | Script PATH riêng |
| `JAVA_HOME` luôn quyết định `java` trên PATH | Sai | PATH và toolchain riêng |
| PowerShell `where` luôn gọi Windows locator | Sai | Thường là alias |
| `Get-Command -All` có thể cho nhiều CommandTypes | Đúng | Alias/function/cmdlet/app |
| CMD `where.exe` mô tả mọi PowerShell alias | Sai | Chỉ file discovery |
| Windows PATHEXT có thể ảnh hưởng command lookup | Đúng | Tùy shell/API |
| SSH remote command dùng PATH của laptop | Sai | Remote process environment |
| Docker exec luôn đo app process cũ | Sai | Tạo process khác |
| Version output đúng tự chứng minh binary trusted | Sai | Không phải provenance |
| Một service đã chạy có thể giữ runtime cũ | Đúng | Process lifetime |
| Project yêu cầu version cũ có thể là chủ đích | Đúng | Theo contract |
| Đã sửa xong khi terminal bất kỳ báo version mới | Sai | Retest đúng workflow |

## 30. Checklist hoàn thành thực hành và rút kinh nghiệm

Đánh dấu sau khi có **bằng chứng trong đúng hai terminal/workflows**, không đánh dấu chỉ vì đã đọc lệnh. Các mục không áp dụng được ghi `N/A` kèm lý do.

### 30.1. Bối cảnh và yêu cầu

- [ ] Tôi biết tên command/arguments chính xác ở terminal A và B.
- [ ] Tôi đã ghi version observed ở cả hai cùng thời điểm tương đối.
- [ ] Tôi đã xác định project requirement hoặc version pin được phê duyệt.
- [ ] Tôi phân biệt “hai cửa sổ trên cùng máy” với “hai process cùng OS/environment”.
- [ ] Tôi biết shell thực tế của từng terminal (Bash/POSIX sh/PowerShell/CMD).
- [ ] Tôi đã xác minh shell version và nơi terminal/app được khởi chạy.
- [ ] Tôi đã ghi user identity và working directory phù hợp.
- [ ] Tôi đã xác định remote SSH, WSL, container, IDE/CI/service nếu có.
- [ ] Tôi không phỏng đoán PATH của process khác từ terminal đang mở.
- [ ] Tôi không tự sửa profile/PATH hoặc cài lại tool khi chưa có evidence.

### 30.2. Command discovery

- [ ] Bash: tôi đã dùng `type NAME` và `type -a NAME` khi phù hợp.
- [ ] Tôi biết `command -v` không nhất thiết trả file path.
- [ ] Tôi không dùng external `which` làm bằng chứng duy nhất.
- [ ] Tôi đã phân biệt alias/function/builtin với file command.
- [ ] Tôi đã đọc function/alias definition nếu tên bị shadow.
- [ ] Tôi đã kiểm tra Bash `hash -t` nếu nghi command cache.
- [ ] Tôi không coi hash table trống là chứng cứ tool chưa cài.
- [ ] Tôi không chạy `hash -r` trước khi lưu trạng thái cần điều tra.
- [ ] Tôi biết Bash có thể làm mới hashed paths khi PATH được gán lại.
- [ ] Tôi đã so thứ tự PATH entries và candidates trùng tên.
- [ ] Tôi đã xét PATH entries tương đối, rỗng hoặc writable directories.
- [ ] Tôi không nhầm file path được shell tìm với final runtime process.
- [ ] Tôi đã xét symlink, wrapper, script shebang và version-manager shim.
- [ ] Tôi đã kiểm tra launcher/shim có chọn version theo cwd/config không.

### 30.3. PowerShell, CMD và Windows

- [ ] PowerShell: tôi đã xem `Get-Command NAME -All`.
- [ ] Tôi hiểu `CommandType`, `Definition`, `Source` và `Path` không đồng nghĩa nhau.
- [ ] Tôi biết `where` thường là PowerShell `Where-Object` alias.
- [ ] Tôi chỉ dùng `where.exe` cho Windows file location, không gọi nhầm alias.
- [ ] Tôi đã ghi `$PSVersionTable` và phân biệt Windows PowerShell với PowerShell 7.
- [ ] Tôi biết `$env:PATH` là giá trị Process, không mặc định bằng Machine/User.
- [ ] Tôi đã dùng PATH separator đúng OS khi chia entries.
- [ ] Với CMD, tôi đã xét `PATH`, `PATHEXT` và current directory.
- [ ] Tôi không coi `where.exe` là chứng cứ cho PowerShell alias/module.
- [ ] Tôi đã xét `.cmd`/`.bat` wrappers khác native `.exe`.
- [ ] Tôi biết WindowsApps App Execution Alias có thể chen vào tên `python`.
- [ ] Tôi không sửa PATHEXT hoặc registry toàn máy chỉ để thử.
- [ ] Tôi không coi GUI ShellExecute/App Paths behavior giống CMD lookup.

### 30.4. Runtime và ecosystem

- [ ] Tôi đã phân biệt `python`, `python3`, `py` và `pip`/`pip3`.
- [ ] Khi được phép chạy Python, tôi đã xem `sys.executable` ở đúng process.
- [ ] Tôi đã kiểm tra venv prefix/base prefix nếu phù hợp.
- [ ] Tôi đã dùng `python -m pip` để xác minh pip của đúng interpreter.
- [ ] Tôi không sửa global Python/packages khi lỗi thuộc venv/IDE.
- [ ] Với Node, tôi đã xem `process.execPath` và `process.version` nếu được phép.
- [ ] Tôi đã xét npm script PATH và `node_modules/.bin`.
- [ ] Tôi không dùng package executor có thể tải software như phép đo vô hại.
- [ ] Với Java, tôi đã phân biệt `JAVA_HOME`, `java` launcher và build tool JVM.
- [ ] Tôi đã xét daemon/test runner đã chạy trước khi PATH thay đổi.
- [ ] Tôi biết IDE Run/Debug có thể chọn interpreter khác terminal tích hợp.
- [ ] Tôi không suy container/app process từ một `docker exec` shell mới.
- [ ] Tôi đã xác minh CI step/image/runner đúng nơi lỗi xảy ra.
- [ ] Tôi đã xác định trusted executable và quyền trước khi chạy `--version`.

### 30.5. Kết luận, sửa, kiểm thử lại

- [ ] Tôi có bảng so A/B gồm shell, cwd, PATH precedence, command type/path.
- [ ] Tôi có evidence runtime/process identity nếu được phép thu thập.
- [ ] Tôi đã phân biệt observed facts với giả thuyết hoặc chỗ chưa xác minh.
- [ ] Tôi có ít nhất một phép thử có thể bác bỏ giả thuyết root cause.
- [ ] Tôi biết chính xác tầng khác biệt: alias, PATH, cache, shim, launcher hay process.
- [ ] Tôi đã xác định cách sửa **đúng scope** theo owner được phê duyệt.
- [ ] Tôi có kế hoạch rollback và không làm ảnh hưởng project khác.
- [ ] Tôi không nâng quyền/sửa hệ thống nếu chỉ cần cấu hình project.
- [ ] Tôi không chia sẻ secrets/full environment/raw arguments qua ticket công khai.
- [ ] Tôi đã kiểm tra lại cùng command, shell, cwd, launcher sau thay đổi.
- [ ] Tôi đã xác minh actual runtime/version và kết quả nghiệp vụ đúng yêu cầu.
- [ ] Tôi đã ghi rõ những môi trường không được test hoặc bị chặn vì permission.
- [ ] Tôi đã lưu tri thức chẩn đoán thành runbook để người khác tái hiện.

### 30.6. Câu hỏi tự đánh giá cuối bài

Một đồng nghiệp nói: “`where.exe python` trên Windows báo hai paths, trong khi IDE terminal báo phiên bản khác với Run button. Vậy chỉ cần đưa Python mới lên đầu PATH và restart máy đúng không?”

**Câu trả lời đạt yêu cầu:** Chưa. Cần xem Run button có dùng interpreter path cố định không; kiểm tra command discovery của đúng shell bằng `Get-Command -All` và `where.exe` (hai công cụ có phạm vi khác nhau), PATH của từng process, app execution aliases/venv/version manager, và `sys.executable` của process thực khi được phép. Chỉ sửa trong IDE/project hoặc parent environment nếu evidence xác nhận. Việc sửa global PATH và restart máy khi chưa biết nguyên nhân có thể làm các dự án khác mất khả năng tái hiện.

### 30.7. Bảng quyết định cô đọng

| Bằng chứng nổi bật | Kết luận tạm | Hướng kiểm tra tiếp |
| --- | --- | --- |
| A/B khác OS/remote/container | Không cùng execution context | Xem environment đúng nơi chạy |
| A/B khác alias/function | Command shadowing | Review definitions/startup source |
| A/B khác PATH order | Search precedence | Xác định owner đã thêm entry |
| A/B khác Bash hashed path | Có thể cache | Thu chứng cứ rồi reset trong session thử |
| Cùng shim nhưng runtime khác | Manager/project selection | Xem cwd/config/effective runtime |
| `sys.executable` khác | Python interpreter khác | Venv/runner/requirements |
| `Get-Command` khác `where.exe` | Shell discovery khác file locator | Xem CommandType/Definition |
| CLI đúng terminal, sai IDE Run | IDE-specific launcher | Runner/interpreter config |
| CLI local đúng, CI sai | CI job/image/setup khác | Đo tại step thực |
| File bất thường đứng đầu PATH | Nguy cơ executable integrity | Dừng thực thi, security review |
| Cùng version nhưng app sai | Dependency/cwd/process khác | Verify workflow và output |

### 30.8. Năm nguyên tắc nhớ nhanh

1. **Đo đúng process:** terminal app, tab, IDE runner, container và service không tự chia sẻ environment.
2. **Hỏi shell trước:** alias/function/builtin có thể che executable trên PATH.
3. **Hỏi runtime sau:** shim/symlink/launcher có thể dẫn tới interpreter khác file đã tra.
4. **Sửa đúng tầng:** profile, project pin, venv, IDE, CI hoặc service tùy evidence; không sửa PATH toàn hệ theo cảm giác.
5. **Retest đúng workflow:** điều kiện thành công không phải hai version strings giống nhau, mà là application dùng đúng toolchain và hoạt động theo hợp đồng.

**Kết luận:** **chẩn đoán công cụ chạy khác phiên bản giữa hai terminal** là một bài toán về **command resolution, môi trường process, nguồn cấu hình và runtime thực thi**. Bash cung cấp `type`, `command -v` và `hash`; PowerShell cung cấp `Get-Command -All`; CMD có `where.exe` và `PATHEXT`. Tuy nhiên các tiện ích tra cứu chỉ giải thích một lớp: cần kiểm tra cả alias/function, PATH order, symlink/shim, venv/version manager, IDE parent environment, CI/container/SSH context và process đã chạy. Hãy thu thập chứng cứ song song từ A/B, đưa ra giả thuyết có thể bác bỏ, kiểm tra đúng interpreter/file identity, sửa ở nơi quản lý cấu hình với rollback rõ ràng và xác minh lại đúng workflow. Hai phiên bản khác nhau có thể **là hành vi hợp lệ** nếu hai dự án yêu cầu runtime khác nhau; tiêu chí cuối cùng luôn là **đúng phiên bản, đúng process, đúng quyền và đúng kết quả**.
