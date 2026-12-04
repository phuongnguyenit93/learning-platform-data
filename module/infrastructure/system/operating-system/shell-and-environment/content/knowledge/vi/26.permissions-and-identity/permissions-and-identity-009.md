# Phân biệt thiếu quyền, sai đường dẫn và không có chương trình

Khi chạy một lệnh trong terminal và nhận thông báo lỗi, ba tình huống rất khác nhau có thể trông gần giống nhau:

- Shell **không tìm được tên chương trình** vì lệnh không tồn tại hoặc không nằm trong `PATH`.
- Shell/chương trình đã nhận một **đường dẫn sai**, không truy cập được file hoặc một thành phần đường dẫn không phải thư mục.
- File và tên lệnh có thể tồn tại, nhưng **danh tính và quyền hiệu lực** của tiến trình không cho phép tìm, mở hoặc thực thi nó.

Ngoài ba nguyên nhân chính, còn những lớp lỗi dễ bị nhầm: script có interpreter trong shebang không tồn tại, file sử dụng CRLF khiến đường dẫn interpreter chứa ký tự `\r`, ổ đĩa được gắn `noexec`, cơ chế kiểm soát ứng dụng của Windows, hoặc process con chạy bằng một tài khoản khác tài khoản đang mở terminal.

Bài **“Phân biệt thiếu quyền, sai đường dẫn và không có chương trình”** thuộc chương **Quyền và danh tính** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Nội dung kết nối shell, đường dẫn, quoting, biến môi trường, PATH, luồng vào ra, pipeline, mã thoát, tiến trình và sự khác biệt giữa Bash, PowerShell, CMD. Mục tiêu không phải học thuộc một câu thông báo lỗi, mà biết **tìm bằng chứng đúng ở tầng nào** để khắc phục an toàn và có thể tái hiện.

> **Nguyên tắc:** Không tự kết luận “thiếu quyền” chỉ vì lệnh thất bại, cũng không chạy `sudo` hoặc PowerShell Administrator như phép thử mặc định. Hãy xác định **lệnh nào được tìm thấy**, **đường dẫn được giải ra đâu**, **process chạy với danh tính nào** và **thao tác cụ thể bị từ chối hay không tìm thấy tài nguyên**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt lỗi **command-not-found**, **path-not-found** và **permission-denied** theo tiến trình xử lý lệnh.
- Dùng các công cụ Bash như `command -v`, `type -a`, `printf '%s\n' "$PATH"`, `pwd`, `ls -ld`, `namei -l` và `id` đúng mục đích.
- Phân biệt **shell lookup** với việc OS mở executable theo **đường dẫn được chỉ định trực tiếp**.
- Giải thích vì sao một file **tồn tại** nhưng vẫn không thể đọc/thực thi.
- Hiểu bit `r`, `w`, `x` của file và thư mục trên POSIX, đặc biệt **search/traverse permission của thư mục**.
- Giải thích effective identity, supplementary groups, ACL và các cơ chế kiểm soát truy cập bổ sung.
- Nhận biết shebang, line ending CRLF, interpreter thiếu, loader hoặc kiến trúc executable không phù hợp.
- Diễn giải giới hạn của mã thoát shell `126` và `127` mà không coi chúng là kết luận tuyệt đối.
- Phân biệt PowerShell `CommandNotFoundException`, `ItemNotFoundException` và `UnauthorizedAccessException` khi chúng xuất hiện.
- Kiểm tra PATH, PATHEXT, aliases/functions, absolute path và file associations trên Windows.
- Hiểu khác biệt giữa NTFS ACL, UAC elevation, PowerShell ExecutionPolicy, Mark of the Web và application control.
- Xử lý trường hợp service, scheduled task, IDE và WSL sử dụng account, environment hoặc working directory khác.
- Thiết kế một quy trình chẩn đoán chỉ đọc trước khi thay quyền hoặc sửa biến môi trường.
- Biết giới hạn của kiểm tra trước khi sử dụng file (TOCTOU), quyền hiệu lực và ngoại lệ của từng OS/runtime.
- Thực hiện các bài tập và tình huống thực tế mà không cần nâng quyền hoặc thay cấu hình hệ thống.

## 2. Một lệnh đi qua những tầng nào?

~~~mermaid
flowchart TD
    A["Người dùng nhập command + arguments"] --> B["Shell parse quoting/expansion"]
    B --> C{"Tên lệnh có slash/path rõ?"}
    C -->|Không| D["Tra alias / function / built-in / PATH"]
    C -->|Có| E["Giải đường dẫn từ cwd hoặc root"]
    D --> E
    E --> F{"File/path có thể được tìm và truy cập?"}
    F -->|Không| G["Not found / sai path / không có search permission"]
    F -->|Có| H{"File, interpreter, loader và policy hợp lệ?"}
    H -->|Không| I["Denied / bad format / missing interpreter"]
    H -->|Có| J["Tạo process và chạy chương trình"]
    J --> K{"Chương trình mở input/output được?"}
    K -->|Không| L["File not found / access denied do chương trình báo"]
    K -->|Có| M["Kết quả + exit status"]
~~~

Có **hai địa điểm lỗi** khác nhau:

1. Shell/OS **không khởi chạy được chương trình**.
2. Chương trình **đã chạy**, nhưng chính nó không đọc được input, ghi được output hoặc gọi được dependency.

Ví dụ:

~~~bash
report-tool /data/missing.csv
~~~

Nếu `report-tool` có thật và chạy được, thông báo “file not found” có thể do **đối số `/data/missing.csv`**, không phải shell không tìm thấy `report-tool`. Phân biệt error provenance là bước đầu tiên của mọi chẩn đoán.

## 3. Ba nhóm lỗi và bằng chứng đầu tiên

| Nhóm | Dấu hiệu thường gặp | Bằng chứng nên thu thập |
| --- | --- | --- |
| **Không có chương trình / không tìm được lệnh** | `command not found`, `not recognized` | `command -v`, `type -a`, `Get-Command -All`, PATH |
| **Sai đường dẫn hoặc tài nguyên không tồn tại** | `No such file or directory`, `cannot find path` | CWD, path tuyệt đối, thành phần path, symlink, file input |
| **Thiếu quyền / policy từ chối** | `Permission denied`, `Access is denied` | identity/token, mode bits/ACL, traverse, mount/security policy |

### Bảng không phải bộ suy luận chắc chắn

Một lỗi “No such file or directory” vẫn có thể xuất hiện khi **interpreter của script không tồn tại** dù script tồn tại. Một đường dẫn không thể truy vấn vì không có **search permission** trên thư mục cha đôi khi bị tool trình bày như “không tìm thấy”. Và một app có thể tự in chuỗi “Access denied” khi lỗi nội bộ không hề là ACL OS.

**Đừng dùng một câu thông báo tiếng Anh như bằng chứng duy nhất.** Cần ghép với thành phần gây lỗi, cách gọi, mã lỗi native/exception category và quyền của process.

## 4. Tên command trần và đường dẫn executable là hai việc

Trong Bash:

~~~bash
git --version
~~~

Shell có thể tìm `git` qua các cơ chế như aliases, functions, built-ins và PATH. Nhưng:

~~~bash
/usr/bin/git --version
~~~

đưa **đường dẫn executable cụ thể** cho shell/OS; không còn cùng bước tìm tên `git` trong PATH.

Tương tự, các lệnh:

~~~bash
./my-script.sh
bash ./my-script.sh
~~~

**khác nhau về cơ chế thực thi**. Dạng đầu yêu cầu mở `./my-script.sh` như executable theo quy tắc shell/OS, cần execute permission và interpreter phù hợp. Dạng thứ hai chạy executable `bash` rồi yêu cầu **Bash đọc file script làm input**, thường cần read permission đối với script thay vì execute bit của script.

### Không hiểu nhầm thành “dùng bash là sửa được permission”

`bash ./my-script.sh` có thể vượt nhu cầu execute bit **của file script** theo hợp đồng interpreter, nhưng không tự vượt read permission, quyền traverse của directory, SELinux/AppArmor hoặc các chính sách khác. Và nó có thể đổi ý nghĩa script nếu shebang vốn yêu cầu một interpreter khác.

## 5. `command -v` và `type -a`: shell đang tìm thấy gì?

Trong Bash:

~~~bash
command -v git
type -a git
~~~

`command -v` hỏi shell cách nhận diện một command name. `type -a` có thể liệt kê nhiều cách resolve, kể cả aliases, functions, built-ins và executables.

### Kết quả không nhất thiết là file path

~~~bash
command -v cd
command -v echo
~~~

`cd` thường là shell built-in; `echo` có thể là built-in dù hệ thống cũng có `/bin/echo`. Vì thế kết quả `command -v` không đồng nghĩa “luôn trả absolute executable path”.

### `which` có giới hạn

~~~bash
which git
~~~

`which` thường là chương trình ngoài hoặc shell function/alias tùy môi trường. Nó có thể không mô tả cùng command precedence với shell hiện tại và không thấy alias/function như mong muốn. Khi chẩn đoán **Bash shell resolution**, ưu tiên `type -a` hoặc `command -v`, rồi dùng đường dẫn cụ thể nếu cần.

### Không gọi một tên không đáng tin chỉ vì nó nằm trong PATH

Một chương trình cùng tên đặt ở thư mục không đáng tin có thể đứng trước executable chuẩn. Việc tìm thấy command **không bảo đảm provenance**, binary được ký tin cậy hay đúng phiên bản.

## 6. `PATH`: lý do “không có chương trình” trên một shell nhưng có ở shell khác

`PATH` là danh sách thư mục được shell sử dụng khi tìm executable theo tên không chứa path separator, theo quy tắc của hệ.

~~~bash
printf '%s\n' "$PATH"
~~~

Trên POSIX-like hệ thống, các thư mục thường ngăn cách bằng dấu `:`.

### Khi một chương trình chỉ chạy bằng full path

~~~bash
command -v mytool
/opt/mytools/bin/mytool --version
~~~

Nếu `command -v mytool` không tìm thấy nhưng absolute path chạy được, khả năng cao **thư mục chứa executable không nằm trong lookup PATH** hoặc có quy tắc shell lookup khác.

Không cần sửa `/etc/profile` ngay. Đầu tiên:

1. Xác định absolute path và provenance của tool.
2. Kiểm tra thư mục chứa tool có trong PATH hiện tại không.
3. Xác định shell là login/interactive/non-interactive, còn PATH do profile, CI hay service thiết lập.
4. Trong automation, cân nhắc dùng executable path rõ thay vì dựa vào global PATH.
5. Nếu cần sửa PATH, chọn phạm vi process/user phù hợp, tránh thêm thư mục không tin cậy vào đầu danh sách.

### Cảnh báo về mục PATH rỗng hoặc thư mục `.`

Trong một số shell/utility, path entry rỗng hay `.` có thể khiến **current working directory** được tìm như nơi chứa executable. Đây là bề mặt rủi ro vì thư mục hiện tại có thể không tin cậy. Không thêm `.` vào PATH để chữa một script không chạy.

## 7. Bộ nhớ đệm command location và alias/function shadowing

Bash có thể giữ cache vị trí executable đã tìm qua PATH. Khi cài tool mới hoặc thay PATH:

~~~bash
type -a mytool
hash -t mytool
~~~

`hash -t` có thể báo không có entry, điều này không tự chứng minh chương trình không tồn tại.

Khi đã xác nhận PATH đúng nhưng shell dùng đường dẫn cũ, Bash có:

~~~bash
hash -r
~~~

Lệnh xóa command path hash của Bash hiện tại; không cài đặt tool, không sửa permissions.

### Trường hợp bị tên khác che khuất

~~~bash
type -a python
type -a ls
~~~

Một function hoặc alias tên `python`, `ls` có thể được ưu tiên trước executable trong PATH. Nếu người dùng nói “program không tồn tại”, thực tế có thể là **command name đang trỏ tới một implementation khác**.

### Không chạy ngay `unalias` hoặc xóa shell function

Trước khi thay shell state, cần kiểm tra user/project đang dùng alias/function có chủ đích không. Chỉ làm điều chỉnh trong shell thử hoặc context được quản lý; một kết quả `type -a` là thông tin chẩn đoán, không phải lệnh cho phép vô hiệu hóa cấu hình của người dùng.

## 8. Relative path và current working directory

Khi script gọi:

~~~bash
./tools/report.sh
~~~

dấu `.` là **current working directory của process**, không mặc định là thư mục chứa script gọi.

~~~bash
pwd -P
printf 'PWD variable=%s\n' "$PWD"
~~~

`pwd -P` cố trình bày physical directory theo quy tắc shell/utility; `$PWD` thường là logical cwd do shell quản lý. Với symlinks, hai biểu diễn có thể khác.

### Một ví dụ

~~~text
Script: /home/user/project/scripts/run.sh
Caller cwd: /tmp
Command: ./tools/report.sh
~~~

Command tìm `/tmp/tools/report.sh`, không phải `/home/user/project/tools/report.sh`.

### Cách khắc phục

- Nếu đường dẫn là **input của caller**, xác định path tương đối dựa vào cwd được công bố.
- Nếu đường dẫn là **resource đi kèm script**, xây path từ script directory theo cơ chế shell phù hợp.
- Nếu một service/scheduler chạy script, chỉ định working directory hoặc dùng absolute paths.
- Không tự dùng `cd` toàn cục rồi làm thay ý nghĩa các relative paths khác trong workflow.

## 9. Quoting và expansion có thể biến một path thành nhiều arguments

Ví dụ Bash:

~~~bash
path='/tmp/My Reports/output.txt'
cat $path
~~~

Vì unquoted expansion, Bash có thể thực hiện **word splitting và pathname expansion**, khiến `cat` nhận nhiều arguments không đúng.

Đúng:

~~~bash
cat -- "$path"
~~~

Dấu `--` là quy ước kết thúc options được nhiều Unix utilities hỗ trợ, giúp tránh tên file bắt đầu bằng `-` bị hiểu thành option; nhưng **không phải mọi chương trình đều hỗ trợ `--`**. Với API hoặc tool khác, xem hợp đồng cụ thể.

### Những lỗi không phải permission

- Một path chứa dấu cách bị tách làm nhiều arguments.
- Asterisk `*` mở rộng thành danh sách files khi không quote.
- Biến rỗng khiến command nhận thiếu argument.
- Shell parse dấu `&`/`|` như control operators khi nằm ngoài quote.
- Path có newline hoặc byte đặc biệt làm log khó đọc.

**Sửa quoting trước khi thay quyền.** Nếu command được gọi với path sai, `chmod` hoặc `sudo` không sửa logic arguments.

## 10. Tồn tại, đọc, ghi và thực thi là những quyền khác nhau

Trên POSIX filesystem thông dụng, một file có thể:

- Tồn tại nhưng user không được đọc.
- Đọc được nhưng không được thực thi.
- Được phép thực thi nhưng interpreter không đọc được script.
- Được đọc/thực thi, nhưng chương trình không được ghi output directory.
- Truy cập được qua một đường dẫn nhưng không qua path khác do quyền thư mục cha.

### Một số phép quan sát

~~~bash
ls -ld -- /path/to/file
test -e /path/to/file
test -r /path/to/file
test -x /path/to/file
~~~

Kết quả `test` là **một phép kiểm tra tại thời điểm đó**, không chứng minh mọi syscall sắp tới sẽ thành công. Quyền thực tế phụ thuộc identity, ACL, mount, policy, state của process và có thể thay đổi giữa check và use.

### Đừng nhầm file execute bit với shell command availability

Một file có execute bit nhưng directory không nằm trong PATH vẫn có thể không gọi được bằng **tên trần**. Một command có trong PATH nhưng bị chặn bởi quyền directory hoặc mount vẫn có thể không chạy được. Hai vấn đề thuộc hai lớp.

## 11. Quyền trên thư mục: `x` là traverse/search

POSIX mode bits có ý nghĩa khác trên file và directory.

| Bit | Với file thông thường | Với directory |
| --- | --- | --- |
| `r` | Đọc nội dung file | Liệt kê các tên entry theo cơ chế filesystem |
| `w` | Sửa nội dung file khi được phép mở ghi | Thêm/xóa/đổi tên directory entries, thường cần cả `x` |
| `x` | Cho phép yêu cầu thực thi executable | **Search/traverse** qua directory để truy cập entry theo tên |

Ví dụ một file:

~~~text
/home/demo/private/reports/data.csv
~~~

Ngay cả khi `data.csv` là `-rw-r--r--`, user vẫn có thể không đọc được qua path nếu thiếu `x` trên `/home/demo/private`.

### Bài học về “file tồn tại nhưng báo not found”

Việc không thể traverse thư mục cha có thể làm các thao tác lookup/thăm dò file thất bại hoặc bị che giấu thông tin. Một lệnh `ls` trên chính file và một lệnh `ls -l` trên thư mục có các yêu cầu truy cập khác nhau.

Khi nghi ngờ, xem **từng thành phần của path** và identity thực tế, thay vì chỉ xem mode bits của file cuối.

## 12. `ls -ld` và `namei -l` giúp xem từng tầng path

Để xem mode bits/owner/group của một directory entry mà **không liệt kê nội dung thư mục**:

~~~bash
ls -ld -- /path/to/directory
ls -ld -- /path/to/file
~~~

Trên nhiều Linux systems có util-linux, `namei -l` phân rã đường dẫn:

~~~bash
namei -l -- /path/to/file
~~~

Kết quả giúp nhìn:

- Quyền trên các directory cha.
- Owner và group của từng thành phần.
- Symlink trong đường đi.
- Thành phần không tồn tại hoặc không truy cập được.

### Giới hạn tính khả dụng

`namei` không bắt buộc có trên macOS/BSD hay image tối giản. Không coi `namei -l` là một POSIX command phổ quát. Khi thiếu tool, duyệt từng path component bằng phương pháp an toàn có sẵn hoặc dùng filesystem API phù hợp.

### Đừng tự thay quyền cả cây thư mục

Một đường dẫn `/srv/team/private` có mode chặn truy cập có thể **cố ý** bảo vệ dữ liệu. Không chạy `chmod -R 777` hoặc sửa ownership chỉ vì một script báo “Permission denied”.

## 13. Danh tính thực thi: `id`, UID, GID và nhóm bổ sung

Trên POSIX/Linux, quyền truy cập không chỉ phụ thuộc chuỗi username hiển thị trên terminal, mà còn phụ thuộc **UID, GID, supplementary groups** và quyền hiệu lực của process.

~~~bash
id
id -u
id -g
id -G
~~~

Một kết quả `id` có thể cho biết user thuộc những groups nào. Nhưng đừng suy rằng những group memberships vừa được admin thay đổi **đã có trong mọi process đang chạy**: các process và login sessions có thể giữ credential/group list được gán khi khởi động.

### Một số nhầm lẫn thường gặp

- User có trong group `developers` ở database, nhưng session hiện tại chưa nhận group đó.
- Script được chạy bằng service account không thuộc group user tương tác.
- Một process được khởi chạy qua `sudo`/`su`/container có identity khác.
- File được tạo bằng owner khác do deployment pipeline.
- Một lệnh trong script thay effective identity hoặc dùng capability, khác với thông tin shell ban đầu.

### Effective UID và real UID

Một số công cụ/kiểm tra phụ thuộc **effective identity**; thực thi setuid/setgid, capabilities hoặc cơ chế privilege khác có thể khiến quyền process không đơn giản bằng user đăng nhập. `id` trong shell mô tả shell process đang chạy, **không chứng minh** identity của mọi process con sau các lần thay quyền.

Khi điều tra service hoặc task, lấy thông tin **đúng process** đang truy cập tài nguyên, không chỉ tài khoản người mở terminal.

## 14. Mode bits: owner, group và others

Một dòng minh họa:

~~~text
-rwxr-x--- 1 deploy operators 4096 ... run.sh
~~~

Dạng `rwxr-x---` mô tả:

- Owner có `rwx`.
- Group có `r-x`.
- Others không có `rwx`.

Tuy nhiên kernel còn phải xét owner/group match và những cơ chế như ACL, filesystem, capabilities và policy khác. Không thể chỉ thấy “group có x” rồi kết luận một user cụ thể chạy được khi group membership chưa đúng.

### Một quyền trên file không đủ

Để chạy `/srv/app/bin/run.sh`, process thường cần đi qua các thư mục `/srv`, `/srv/app` và `/srv/app/bin` với search permission phù hợp. Trên Linux còn cần không bị mount option hoặc security policy từ chối.

### Không dùng “chmod 777” làm cách sửa mặc định

~~~bash
# Không thực thi như bước debug:
# chmod -R 777 /srv/app
~~~

Lệnh này mở rộng quyền đọc/ghi/thực thi không cần thiết, có thể ảnh hưởng bí mật, integrity và ứng dụng khác. Nếu cần thay quyền thật, hãy xác định **user, group, path và thao tác mong muốn**, rồi dùng least privilege trong quy trình thay đổi có kiểm soát.

## 15. ACL bổ sung cho POSIX mode bits

Trên Linux có POSIX ACL support, `getfacl` có thể giúp xem các mục cấp quyền cụ thể:

~~~bash
getfacl -- /path/to/file
getfacl -- /path/to/directory
~~~

Ví dụ một file có mode bits trông cho group quyền đọc nhưng **ACL mask** có thể giới hạn effective permissions cho named users/groups.

### Các câu hỏi cần kiểm tra

- File có POSIX ACL entries ngoài owner/group/others không?
- Một user có named ACL entry không?
- ACL mask có hạn chế effective permissions không?
- Parent directory có ACL/traverse permissions không?
- Filesystem có hỗ trợ ACL theo cách bạn nghĩ không?

`getfacl` có thể không được cài hoặc không hỗ trợ tất cả filesystem/platform. Trên macOS/BSD, các công cụ và mô hình ACL khác; trên Windows là NTFS ACL/security descriptor, không nên dùng trực tiếp POSIX mode bits làm lời giải thích đầy đủ.

### “Có quyền” trong một lớp chưa chắc thao tác thành công

Một ACL cho phép đọc không vượt được một policy mandatory access control từ chối. Ngược lại, một kết quả `ls -l` không cho thấy đầy đủ ACL hay security contexts. Cần xét nhiều lớp quyền trước khi đổi file mode.

## 16. SELinux, AppArmor và kiểm soát bổ sung trên Linux

Một process có quyền DAC (owner/group/ACL) đúng vẫn có thể bị từ chối bởi **SELinux**, **AppArmor** hoặc policy bảo mật khác.

### Phép quan sát không thay policy

Trên máy Linux có SELinux tools:

~~~bash
getenforce
ls -Z -- /path/to/file
~~~

`getenforce` có thể trả `Enforcing`, `Permissive` hoặc `Disabled` tùy tình trạng. `ls -Z` xem security context khi filesystem/tool hỗ trợ.

Trên môi trường có AppArmor, tool như `aa-status` có thể cho biết profile trạng thái, nhưng thường đòi quyền phù hợp và không phải distro nào cũng có.

### Không chữa bằng cách tắt policy

Không chạy:

~~~bash
# Ví dụ KHÔNG nên làm để thử:
# setenforce 0
~~~

Khi log/policy cho thấy một denial, hãy xác định process domain/profile, file label, action và chính sách hợp lệ. Việc chỉnh label/profile cần người quản trị bảo mật review; **disable security controls để “xác minh lỗi” có thể tạo rủi ro lớn hơn lỗi gốc**.

### Lưu ý access denied không luôn đồng nghĩa SELinux/AppArmor

Nếu `getenforce` báo Enforcing, điều đó không chứng minh chính sách này đang chặn operation cụ thể. Cần audit evidence hoặc công cụ chẩn đoán policy phù hợp để gắn denial với PID/action/path.

## 17. Filesystem mount option `noexec`

Một file có `-rwxr-xr-x` vẫn có thể không chạy được nếu filesystem chứa file được mount với `noexec`.

Quan sát mount table trên Linux:

~~~bash
findmnt -T /path/to/file
~~~

Trên hệ khác có thể dùng `mount` và các công cụ riêng; `findmnt` không phổ quát.

### Vì sao `chmod +x` không sửa được?

Execute permission bit và **mount execution policy** là hai lớp. Nếu kernel từ chối thực thi từ filesystem noexec, thêm execute bit vào file không giải quyết.

### Chạy interpreter trực tiếp có thay đổi bài toán

~~~bash
bash /path/to/script.sh
~~~

Bash có thể **đọc script dưới dạng dữ liệu** thay vì OS thực thi script file; vì thế kết quả có thể khác với `/path/to/script.sh`. Nhưng không nên dùng cách này để vòng qua chính sách bảo mật của hệ thống: nó vẫn bị các quyền đọc/traverse và chính sách khác ràng buộc. Trong môi trường doanh nghiệp, tuân thủ mount/security policy và xin điều chỉnh qua đúng quy trình nếu thật sự cần.

## 18. Những mã lỗi hệ thống hay bị gộp thành “không chạy được”

Trên hệ Unix-like, những nguyên nhân kernel/API phổ biến bao gồm:

| Mã lỗi thường gặp | Ý nghĩa khái quát | Ví dụ |
| --- | --- | --- |
| `ENOENT` | File hoặc một thành phần cần thiết không tồn tại | Executable path sai, interpreter/loader path thiếu |
| `ENOTDIR` | Một thành phần cần là directory nhưng lại không phải | `/tmp/file.txt/child` |
| `EACCES` | Permission check không cho phép thao tác | Thiếu execute/search/read, noexec trong một số trường hợp |
| `EPERM` | Operation không được phép theo policy/privilege | Security policy/capability/restriction |
| `ENOEXEC` | File không có định dạng executable mà OS nhận | Binary/script không hợp lệ cho đường execute |
| `ELOOP` | Quá nhiều symlink levels hoặc vòng lặp symlink | Path trỏ qua chu trình |
| `ETXTBSY` | Executable đang bận/không thể ghi hoặc thực thi theo trạng thái | Phụ thuộc filesystem/kernel |
| `E2BIG` | Argument list/environment quá lớn | Process launch với lượng dữ liệu vượt giới hạn |

Mã lỗi thực tế phụ thuộc syscall/kernel/filesystem. Không phải mọi thông báo từ shell đều in **tên errno**. Cùng một errno có thể được shell diễn đạt khác nhau, và một số chương trình tự in lỗi riêng.

### Cần biết syscall/thao tác nào thất bại

`EACCES` từ `open` khi đọc input khác với `EACCES` từ `execve` khi chạy executable. Cả hai đều có thể tạo dòng “Permission denied”, nhưng cách khắc phục khác nhau.

Không dùng một bảng errno như một bộ xác định nguyên nhân tự động; cần context về **process, operation, path và identity**.

## 19. Script tồn tại nhưng interpreter trong shebang không tồn tại

Ví dụ một script:

~~~bash
#!/missing/interpreter
printf 'hello\n'
~~~

Nếu file có execute bit và shell yêu cầu OS thực thi nó, kernel có thể trả lỗi liên quan **interpreter không tồn tại**, mặc dù chính file script hiện hữu.

### Tín hiệu chẩn đoán

- `ls -l ./script.sh` cho thấy file tồn tại.
- `test -x ./script.sh` có thể trả thành công.
- Chạy `./script.sh` lại báo “bad interpreter” hoặc “No such file or directory”.
- Dòng đầu sau `#!` chứa một path không hợp lệ cho môi trường thực tế.

### Một ví dụ shebang hợp lý

~~~bash
#!/usr/bin/env bash
~~~

Dạng này yêu cầu executable `/usr/bin/env` tồn tại và `env` tìm được `bash` theo PATH được cung cấp. Không tự nghĩ `#!/usr/bin/env bash` bảo đảm môi trường có Bash: container tối giản hoặc sandbox có thể không có interpreter đó.

### Không tùy tiện thay shebang để “sửa lỗi”

Nếu script được viết cho Python, Node hoặc một interpreter cụ thể, thay thành `#!/bin/sh` có thể biến logic thành sai cú pháp hoặc thay semantics. Xác nhận runtime/phiên bản mà dự án yêu cầu trước khi chỉnh.

## 20. CRLF trong script có thể tạo lỗi interpreter “không tồn tại”

Một script được chỉnh sửa trên Windows có thể dùng line ending CRLF (`\r\n`). Với shebang ở một số Unix-like môi trường, ký tự `\r` cuối dòng có thể bị hiểu là **một phần đường dẫn interpreter hoặc argument**, tạo lỗi như:

~~~text
bad interpreter: No such file or directory
~~~

hoặc một dạng thông báo có chứa `^M`.

### Phân biệt theo byte, không theo ảnh màn hình

Trên một **file test bạn được phép đọc**, có thể quan sát ký tự control:

~~~bash
sed -n '1l' ./script.sh
~~~

hoặc hex bytes:

~~~bash
od -An -tx1 -N80 ./script.sh
~~~

Nếu line ending đầu là `0d 0a` (CRLF), đó là một tín hiệu nên kiểm tra compatibility. Nhưng không tự kết luận chỉ từ việc file có CRLF: nhiều interpreter có thể xử lý line endings khác nhau, và lỗi có thể nằm chỗ khác.

### Cách xử lý

Sửa source file trong workflow dự án bằng editor/formatter phù hợp và review diff. Không chạy chuyển đổi hàng loạt `dos2unix` trên các file chưa được phép thay đổi; có thể gây thay đổi dữ liệu/binary ngoài ý định.

## 21. Executable có thể tồn tại nhưng loader/dependency thiếu

Trên Linux, một binary ELF động có thể chỉ định **dynamic program interpreter** (loader), ví dụ một path `/lib64/ld-linux-...`. Nếu interpreter path không tồn tại trong container hoặc environment, yêu cầu thực thi có thể thất bại tương tự “No such file or directory”, ngay cả khi executable file tồn tại.

### Quan sát metadata nếu có công cụ

~~~bash
file -- /path/to/binary
readelf -l -- /path/to/binary
~~~

`file` phỏng đoán định dạng từ bytes; `readelf` xem ELF metadata trên hệ hỗ trợ. Đây là các lệnh quan sát, **không thực thi binary đích**.

### Phân biệt loader thiếu và shared library thiếu

- **Loader path thiếu** có thể làm `execve` thất bại trước khi process chạy thực sự.
- **Shared library thiếu** có thể khiến loader chạy rồi báo không load được thư viện trước khi ứng dụng chính bắt đầu.
- Binary target sai kiến trúc/ABI có thể tạo lỗi khác, ví dụ exec format error hoặc loader/runtime mismatch.

### Cảnh báo về `ldd`

Không chạy `ldd` trên binary không đáng tin chỉ để kiểm tra dependencies: một số implementation/cấu hình của công cụ kiểu này có rủi ro **thực thi mã** hoặc phụ thuộc cơ chế loader. Khi cần quan sát một file ngoài nguồn tin cậy, ưu tiên công cụ metadata tĩnh và quy trình kiểm tra an toàn của tổ chức.

## 22. Sai định dạng executable và thiếu chương trình là hai lỗi khác nhau

Một file có tên `tool` và bit `x` không có nghĩa OS có thể chạy nó. Nó có thể là:

- File văn bản không có shebang phù hợp.
- Binary Windows PE được mang sang Linux.
- Binary cho CPU architecture khác.
- File bị hỏng hoặc tải chưa đủ.
- Script dùng interpreter không có trong environment.
- File data bị đặt nhầm tên với executable.

### Cơ chế fallback của shell

Một số shell có thể thử diễn giải một file `ENOEXEC` như shell script trong những tình huống nhất định. Nhưng **hành vi này phụ thuộc shell và cách gọi**, không nên dựa vào fallback để chạy script production.

### Kỹ thuật phân biệt

1. Xác định file có tồn tại và quyền traverse/execute.
2. Xem file format bằng công cụ metadata.
3. Xem shebang hoặc ELF interpreter metadata khi thích hợp.
4. Kiểm tra architecture/runtime/platform của process.
5. Đọc stderr và exit status, không cố “chmod +x” mọi file.
6. Không chạy binary nguồn không tin cậy chỉ để xem nó báo lỗi gì.

## 23. Shell exit status `126` và `127`: manh mối, không phải phán quyết

Trong nhiều POSIX-like shell:

- `127` thường liên quan trường hợp **command không được tìm thấy**.
- `126` thường liên quan trường hợp **command được tìm thấy nhưng không thể thực thi**.

Ví dụ:

~~~bash
command-that-does-not-exist
printf 'status=%s\n' "$?"
~~~

Thường in status 127 trong Bash nếu không có command tương ứng. Nhưng nếu command thực sự chạy được và **tự trả exit code 127**, giá trị `127` từ `$?` vẫn là 127. Chỉ nhìn con số **không thể phân biệt nguồn của status**.

### Pipeline còn làm phức tạp hơn

~~~bash
missing-command | cat
printf 'pipeline status=%s\n' "$?"
~~~

Trong Bash/POSIX shell theo cách mặc định, status của pipeline thường là status của **lệnh cuối**, không phải command đầu. Vì vậy pipeline có thể in 0 dù một bước trước bị lỗi.

Trong Bash, có `set -o pipefail` và `PIPESTATUS` để quan sát lỗi các thành phần; cách sử dụng cần hiểu thời điểm capture để không ghi đè status:

~~~bash
missing-command | cat
statuses=( "${PIPESTATUS[@]}" )
printf 'stage exit codes: %s\n' "${statuses[*]}"
~~~

Đây là Bash-specific, không portable POSIX `sh`. Hãy ghi cả **stderr** và stage status khi điều tra, không đoán nguyên nhân từ status tổng.

## 24. Kiểm tra quyền trước không thay cho xử lý lỗi khi thực hiện

Một script:

~~~bash
if [[ -r $file ]]; then
    cat -- "$file"
fi
~~~

có thể gặp trạng thái thay đổi giữa `[[ -r ]]` và `cat`, chẳng hạn file bị thay, permission/ACL đổi hoặc symlink bị chuyển hướng. Đây là **time-of-check/time-of-use (TOCTOU)**.

### Quy tắc áp dụng

- Kiểm tra tồn tại/quyền giúp **thông báo lỗi sớm và dễ hiểu**.
- **Thao tác thực tế** (open/read/write/exec) mới quyết định có thành công không.
- Với file nhạy cảm hoặc đường dẫn không tin cậy, nên dùng API mở handle an toàn, hạn chế symlink traversal, xác minh file identity theo policy.
- Đừng tạo lệnh “nếu test -w thì chmod 777 rồi tiếp tục”.
- Đừng làm việc trong directory chung world-writable mà không xem xét race/security.

### Mã thoát có thể bị ghi đè

Nếu script cần thông báo lỗi chính xác, capture status ngay sau command, trước một lệnh khác:

~~~bash
cat -- "$file"
rc=$?
printf 'cat status=%s\n' "$rc"
~~~

Đoạn trên là minh họa, không nên in tên file bí mật vào log công khai. Trong ứng dụng thực, dùng cấu trúc `if cat ...; then ... else ... fi` hoặc kiểm soát `set -e` nếu có để tránh dừng không mong muốn trước bước capture.

## 25. Phân loại lỗi trước khi chọn hành động sửa

| Bằng chứng | Phản ứng đúng lớp | Phản ứng cần tránh |
| --- | --- | --- |
| `command -v` không tìm thấy tên tool | Kiểm tra cài đặt, PATH, shell lookup | `sudo chmod 777` một file bất kỳ |
| Absolute executable path chạy nhưng tên trần không chạy | Cấu hình PATH/process launcher rõ | Nâng quyền toàn shell |
| File input path không tồn tại | Sửa cwd, path, quoting, mount/volume | Mở rộng ACL để chữa “file not found” |
| Parent dir thiếu `x` | Xác minh đúng user/group, cần quyền traverse cụ thể | `chmod -R 777` |
| File thiếu execute bit và policy cho phép thực thi | Review thiết kế và cấp execute bit tối thiểu | Chạy mọi file data như executable |
| POSIX ACL mask hạn chế effective permission | Review ACL/mask với owner | Chỉ nhìn `ls -l` rồi kết luận |
| SELinux/AppArmor denial được xác nhận | Xem policy/log và điều chỉnh có phê duyệt | Tắt MAC toàn máy |
| Filesystem `noexec` | Xem deployment/mount policy | Tùy tiện remount thành exec |
| Shebang interpreter thiếu | Cài/đổi interpreter đúng hợp đồng | Đổi script thành `/bin/sh` tùy tiện |
| CRLF gây sai shebang | Chuẩn hóa line ending của đúng script | Chuyển đổi toàn bộ repository vô điều kiện |
| ELF loader/dependency thiếu | Sửa runtime/container/base image tương thích | `chmod +x` lặp lại |
| Process là service account khác | Chỉnh launch identity, working directory, ACL phù hợp | Chạy service làm root không xét rủi ro |

**Thao tác sửa cấu hình/permissions thuộc quy trình thay đổi riêng.** Các bảng trên là bản đồ suy luận, không phải hướng dẫn mở khóa bảo mật hoặc cấp quyền không hạn chế.

## 26. Windows CMD: “is not recognized” chưa đủ để nói chương trình chưa cài

Trong Command Prompt, khi gõ tên `mytool` mà CMD không tìm được một command hợp lệ, bạn có thể thấy dạng:

~~~text
'mytool' is not recognized as an internal or external command,
operable program or batch file.
~~~

Đây là dấu hiệu **CMD command resolution thất bại**, không chứng minh chương trình chưa được cài ở bất kỳ đâu trên máy.

### Những khả năng

- Executable không tồn tại.
- Executable tồn tại, nhưng thư mục chưa nằm trong process `PATH`.
- Cần phần mở rộng `.exe`, `.cmd` hoặc `.bat` phù hợp với `PATHEXT`/cách gọi.
- User đang ở working directory khác.
- Tên command bị gõ sai.
- CMD process đang giữ environment cũ.
- Launcher/shortcut tìm được app bằng một cơ chế khác CMD PATH.
- Một path bị tách sai vì thiếu dấu quote.

### Phép chẩn đoán cơ bản

~~~bat
where.exe mytool
echo %PATH%
echo %PATHEXT%
cd
~~~

`where.exe` không có nghĩa mọi loại command CMD đều được tìm giống nhau; ví dụ built-ins và những cơ chế launcher khác có quy tắc riêng. `where.exe` tìm file theo implementation của nó và có thể sử dụng PATHEXT/current directory.

**Không khẳng định** “where không tìm thấy nghĩa app không cài”. Hãy xem thông tin cài đặt, shortcut target và absolute executable path khi được phép.

## 27. PATH, PATHEXT, App Paths và file association trên Windows

Windows có **nhiều cơ chế tìm/mở chương trình**, không chỉ PATH:

| Cơ chế | Tình huống |
| --- | --- |
| CMD internal commands | `cd`, `dir`, `set` và các built-ins |
| CMD PATH/PATHEXT search | Gõ `tool` và tìm tệp command/executable |
| PowerShell command precedence | Alias, function, cmdlet, script, application |
| File association/ShellExecute | Double-click một document hoặc shortcut |
| App Paths/registered apps | Shell launcher có thể tìm app theo đăng ký |
| App Execution Alias | Tên lệnh từ Windows app/launcher đặc thù |
| Absolute executable path | Gọi cụ thể một executable đã xác định |

### Chạy app từ Start menu nhưng không chạy trong CMD

Có thể app mở bằng **shortcut với absolute target**, ShellExecute/App Paths hoặc một app launcher. CMD khi gõ tên trần không tìm app vì không có PATH entry tương ứng.

Giải pháp phù hợp cho automation thường là **executable path rõ ràng** hoặc cấu hình qua installer/toolchain có hợp đồng, chứ không thêm mọi thư mục ứng dụng vào PATH toàn máy.

### `PATHEXT` không phải ACL

`PATHEXT` hướng dẫn một số command lookup về extensions có thể chạy như command. Nó không cấp quyền mở file, không thay NTFS ACL và không biến tệp data thành binary hợp lệ.

## 28. CMD: sai đường dẫn, thiếu quyền và đường dẫn chứa khoảng trắng

Ví dụ sai thường gặp:

~~~bat
C:\Program Files\Example App\tool.exe --help
~~~

CMD có thể diễn giải không đúng executable path vì dấu cách. Đúng hơn khi file có thật:

~~~bat
"C:\Program Files\Example App\tool.exe" --help
~~~

### Với một file input

~~~bat
"C:\Tools\report.exe" "C:\Work Files\input.csv"
~~~

Nếu thông báo `input.csv not found` xuất hiện sau khi `report.exe` chạy, phải xác định **application đang mở file nào**; một lỗi input không phải lỗi command lookup.

### “Access is denied” trong CMD có thể nằm ở đâu?

- Executable path không cho phép thực thi theo access control.
- User không có quyền traverse directory.
- Command đang cố mở một directory như file thực thi.
- Chương trình đã chạy nhưng không được đọc input/ghi output.
- Process bị app control/security policy từ chối.
- Chương trình tự thông báo lỗi với câu chữ giống OS.

Hãy kiểm tra từng thao tác, không chỉ đổi sang CMD Administrator.

## 29. PowerShell: `Get-Command` và `CommandNotFoundException`

PowerShell có command resolution riêng:

~~~powershell
Get-Command mytool -All -ErrorAction SilentlyContinue
Get-Command mytool.exe -CommandType Application -ErrorAction SilentlyContinue
~~~

Nếu gọi một command mà PowerShell không nhận diện, thường gặp một lỗi nhóm `CommandNotFoundException`. Nhưng nguyên nhân có thể là tên sai, PATH khác, module chưa nạp, hoặc command không tồn tại trong session đó.

### PowerShell thường không chạy executable ở current directory bằng tên trần

Nếu có `mytool.exe` trong thư mục hiện tại, PowerShell thường yêu cầu:

~~~powershell
.\mytool.exe
~~~

hoặc full path, thay vì gõ `mytool` như cách CMD có thể ưu tiên current directory.

### Đường dẫn chứa khoảng trắng cần call operator

~~~powershell
$exe = 'C:\Program Files\Example App\tool.exe'
& $exe --help
~~~

Đây là ví dụ cú pháp; chỉ chạy khi tệp thật tồn tại và đáng tin. `&` thực thi giá trị đường dẫn được chỉ định; **không dùng `Invoke-Expression` để ghép command string** từ input không tin cậy.

### `Get-Command` có thể trả alias hoặc function

~~~powershell
Get-Command ls -All
Get-Command where -All
~~~

`ls` thường là alias của `Get-ChildItem`, `where` thường là alias của `Where-Object`; nếu cần công cụ Windows `where.exe`, gọi đúng `where.exe`.

## 30. PowerShell: `Test-Path -LiteralPath`, `Get-Item` và `Resolve-Path`

Để kiểm tra file input hoặc executable path ở phạm vi **chỉ đọc**:

~~~powershell
$path = 'C:\Work Files\input.csv'

Test-Path -LiteralPath $path
Get-Item -LiteralPath $path -ErrorAction SilentlyContinue
Resolve-Path -LiteralPath $path -ErrorAction SilentlyContinue
~~~

Ba lệnh không có cùng hợp đồng:

- `Test-Path` hỏi một path có tồn tại theo provider/predicate được dùng hay không.
- `Get-Item` lấy object đại diện file/directory khi có thể.
- `Resolve-Path` giải một path đã tồn tại theo provider, trừ các khả năng tùy phiên như tham số cho unresolved path.
- `-LiteralPath` tránh wildcard expansion, thích hợp cho tên có dấu `[` hoặc `*`.

### `Test-Path -eq $false` không chứng minh nguyên nhân duy nhất là thiếu file

Provider, permission, đường dẫn không hợp lệ, environment, remoting và cách xử lý lỗi có thể làm một phép thăm dò thất bại. Không dùng Boolean ấy để đưa ra kết luận “file đã bị xóa” mà chưa xét thông tin lỗi.

### Phân biệt file và directory

~~~powershell
Test-Path -LiteralPath $path -PathType Leaf
Test-Path -LiteralPath $path -PathType Container
~~~

`Leaf` và `Container` giúp mô tả loại item trong provider tương ứng, nhưng không thay tất cả filesystem APIs hoặc ACL checks.

## 31. PowerShell exception categories: xem lỗi gốc trước khi sửa

Một số lỗi PowerShell thường gặp:

| Loại / Error category | Tình huống |
| --- | --- |
| `CommandNotFoundException` | Command name không được PowerShell resolve |
| `ItemNotFoundException` | Provider không tìm được item theo path |
| `UnauthorizedAccessException` | Một thao tác bị từ chối theo permission/context |
| `PathNotFound` (error ID/category message tùy cmdlet) | Không tìm thấy một phần path hoặc path đích |
| `SecurityException` hoặc policy exception | Một lớp policy chặn một thao tác |
| Native command stderr + exit code | Chương trình ngoài tự báo lỗi |

### Bắt lỗi terminating của cmdlet cho phép

~~~powershell
$path = 'C:\Work Files\input.csv'

try {
    $item = Get-Item -LiteralPath $path -ErrorAction Stop
    [pscustomobject]@{
        Found = $true
        Type = $item.GetType().Name
        FullName = $item.FullName
    }
}
catch {
    [pscustomobject]@{
        Found = $false
        ExceptionType = $_.Exception.GetType().FullName
        Category = $_.CategoryInfo.Category.ToString()
        ErrorId = $_.FullyQualifiedErrorId
    }
}
~~~

Đây là ví dụ chẩn đoán **không ghi file**. Kết quả exception type/error ID tùy PowerShell provider, phiên bản và tình huống thực tế.

### `-ErrorAction Stop` không điều khiển mọi native executable

Với cmdlets, `-ErrorAction Stop` thường khiến non-terminating errors thành terminating để `catch` xử lý. Native CLI thường báo lỗi qua **stderr và exit code**; cần xem `$LASTEXITCODE` theo hợp đồng của native command. Một số phiên PowerShell mới có cơ chế hỗ trợ riêng cho native error handling, không mặc định giống Windows PowerShell 5.1.

## 32. Kiểm tra identity Windows: `whoami` và process token

Trên Windows:

~~~powershell
whoami.exe
whoami.exe /user
whoami.exe /groups
whoami.exe /priv
~~~

Các lệnh này giúp xem user SID, group SIDs/attributes và privileges liên quan token hiện hành theo cách Windows hiển thị.

### Identity khác quyền thực tế trên file

Một process có thể chạy dưới account thuộc Administrators group nhưng đang dùng **filtered/unelevated token** theo UAC. Account membership không tự chứng minh process có tất cả quyền elevated.

### Hệ quả khi truy cập folder

- Process interactive có thể khác scheduled task dù cùng username hiển thị.
- Service có thể dùng LocalSystem/NetworkService hoặc service account riêng.
- Process elevated có thể thấy resources/quyền khác process bình thường.
- Mapped network drives có thể khác theo logon session/token.
- Một file trên SMB share còn phải xét **share permissions và NTFS permissions** ở máy chủ.

Đừng chia sẻ toàn bộ output `whoami /priv` hoặc đường dẫn nội bộ ra nơi công khai khi không cần; ưu tiên thông tin tối thiểu đủ chẩn đoán.

## 33. NTFS ACL và `icacls`

Windows dùng security descriptors/ACL để kiểm soát truy cập tài nguyên. Với path được phép kiểm tra:

~~~powershell
icacls.exe 'C:\Work Files\input.csv'
icacls.exe 'C:\Work Files'
~~~

`icacls` ở dạng không có thao tác thay đổi là cách xem ACL/ACE của file/directory. Nhưng output vẫn có thể phức tạp vì inheritance, allow/deny ACEs, group memberships và special identities.

### Tại sao “tôi là Administrator” không đủ?

- Token đang unelevated theo UAC.
- Một explicit deny ACE hoặc inherited ACE có thể ảnh hưởng access check.
- File có owner khác và ACL không cấp quyền mong muốn.
- Folder parent có access restrictions.
- SMB share permissions và NTFS permissions kết hợp.
- App còn bị application control hoặc security policy từ chối.

### Không chạy `icacls /grant Everyone:F` để sửa lỗi

~~~powershell
# KHÔNG chạy như một thao tác chẩn đoán:
# icacls.exe 'C:\Private' /grant 'Everyone:(F)' /T
~~~

Lệnh dạng này có thể mở rộng quyền quá mức trên cả cây dữ liệu. Khi quyền thật sự sai, cần xác định **account/SID, operation, file/path, inheritance và minimum ACE** rồi thực hiện thay đổi qua quy trình phê duyệt.

## 34. UAC elevation là thay token, không phải tìm lại file

Một app được chạy bằng **Run as administrator** có thể hoạt động vì token có quyền khác. Nhưng kết quả đó **không chứng minh** nguyên nhân duy nhất là ACL:

- App có thể mở file từ working directory khác.
- App có thể dùng registry location/profile khác.
- Nếu elevation yêu cầu credential của account khác, user profile/PATH có thể khác.
- App có thể được ShellExecute hoặc broker khởi chạy theo cơ chế khác.
- Một app cũ có logic sai khi ghi vào Program Files.

### Từng lớp cần hỏi

1. Executable có được tìm thấy với token thường không?
2. Absolute path có đúng không?
3. Một resource cụ thể bị từ chối khi đọc/ghi không?
4. Process token/identity nào đang truy cập?
5. Có ACL hoặc policy cần thiết không?
6. Có thể sửa path/config/output directory thay vì yêu cầu admin không?

**Least privilege:** Không nâng toàn script lên admin chỉ để che lỗi của một thao tác ghi file vào directory được thiết kế chỉ đọc.

## 35. PowerShell ExecutionPolicy không giống NTFS execute permission

Một script `.ps1` có thể tồn tại và user đọc được, nhưng PowerShell báo không thể tải do **Execution Policy**. Đây là cơ chế quản lý việc PowerShell chạy scripts trong một số bối cảnh, **không phải ACL**, và **không phải boundary bảo mật đủ mạnh** để thay access controls.

Quan sát:

~~~powershell
Get-ExecutionPolicy
Get-ExecutionPolicy -List
~~~

Các scopes như MachinePolicy, UserPolicy, Process, CurrentUser, LocalMachine có thứ tự ưu tiên/hợp đồng theo platform/version. Group Policy có thể override thay đổi local.

### Không tự đổi policy toàn máy

~~~powershell
# KHÔNG khuyến nghị làm mặc định:
# Set-ExecutionPolicy Unrestricted -Scope LocalMachine
~~~

Nếu script bị chặn, xem policy, nguồn gốc file, chữ ký và quy định tổ chức; yêu cầu quyền admin hoặc tắt policy vô điều kiện không phải bước sửa đúng.

### Các cách gọi khác nhau cũng khác quyền

- Gọi script bằng `.\script.ps1`: PowerShell kiểm tra rules thực thi script theo context.
- Gọi `powershell.exe -File script.ps1`: chạy dưới phiên Windows PowerShell với policy/context tương ứng.
- Gọi `pwsh -File script.ps1`: dùng PowerShell 7 theo platform/runtime khác.
- Gọi executable trực tiếp `& $exe`: không biến executable thành PowerShell script.

Phân biệt **PowerShell script execution policy**, **Windows app control** và **quyền NTFS** trước khi can thiệp.

## 36. Mark of the Web, SmartScreen, AppLocker và WDAC

Một file tải từ Internet có thể mang **Mark of the Web** (zone metadata) và chịu quy tắc xử lý khác file tạo nội bộ. Windows còn có các hệ thống như SmartScreen, AppLocker hoặc Windows Defender Application Control (WDAC) tùy cấu hình.

### Triệu chứng có thể khác nhau

- PowerShell báo script không được phép chạy theo policy/chữ ký.
- Windows hiện cảnh báo về file từ nguồn chưa tin cậy.
- Executable bị block bởi application control policy.
- File có read permission nhưng vẫn không thể khởi chạy.
- Một user khác hoặc một máy khác có policy khác.

### Đừng gộp thành “ACL sai”

| Cơ chế | Câu hỏi cần trả lời |
| --- | --- |
| NTFS ACL | Token có quyền cần thiết với object không? |
| ExecutionPolicy | Phiên PowerShell cho phép kiểu script/source này không? |
| Mark of the Web | Nguồn gốc/tên zone của file được ghi thế nào? |
| SmartScreen | Có cảnh báo/quy tắc reputational protection không? |
| AppLocker/WDAC | Chính sách ứng dụng có cho phép thực thi file không? |
| UAC | Token hiện tại có elevated privileges cần thiết không? |

Với policy do tổ chức quản lý, thu thập error code/log thích hợp và làm việc với người quản trị. **Không đưa hướng dẫn bypass bảo vệ** làm cách sửa tổng quát cho lỗi “program không chạy”.

## 37. PowerShell `Get-Item` có thể thấy file nhưng `&` vẫn thất bại

Ví dụ:

~~~powershell
$exe = 'C:\Tools\Example\tool.exe'
$item = Get-Item -LiteralPath $exe -ErrorAction Stop

$item.FullName
# Chỉ chạy executable sau khi đã xác minh nguồn tin cậy:
# & $exe --version
~~~

Nhìn thấy `FileInfo` chứng minh một số thao tác truy vấn metadata thành công, **không chứng minh executable có thể chạy**.

Những lớp khác cần xét:

- NTFS read/execute/traverse permissions.
- File có phải PE executable hợp lệ cho Windows/architecture không?
- Required DLL/runtime có mặt không?
- Windows app control/policy có chặn không?
- Executable có đang bị file lock hoặc bị antivirus/quarantine không?
- Process có start thành công nhưng application tự thoát với exit code lỗi không?
- Caller truyền arguments đúng và dùng working directory phù hợp không?

Tương tự, `Test-Path -LiteralPath $exe` trả `True` không tự xác thực chữ ký hoặc “file an toàn”. Không chạy binary không tin cậy để lấy version.

## 38. Scheduled Task, service và IDE: danh tính/cwd/PATH khác terminal

Khi chạy bằng Task Scheduler, service hoặc IDE, cùng script có thể gặp lỗi vì:

- **Run as user/token** khác terminal.
- Task được cấu hình chạy khi user không đăng nhập; không có interactive desktop.
- **Start in**/working directory để trống hoặc khác.
- PATH/process environment không giống shell được người dùng cấu hình.
- Network share/mapped drive không có cùng credentials.
- File output được tạo dưới owner/ACL khác.
- PowerShell profile không được nạp.
- Tool đã có từ terminal chỉ vì alias/function hoặc virtual environment hiện hành.

### Trình tự kiểm tra đúng

1. Program/script path là absolute hay relative?
2. Arguments có dấu quote và special chars không?
3. Working directory là gì?
4. Task/service process chạy dưới identity nào?
5. Executable dependency có được tìm từ PATH của **đúng process** không?
6. Input/output path có thực và có quyền truy cập không?
7. Có log/exit status và error category nào?

**Không chỉnh PATH của tài khoản cá nhân rồi mặc định service sẽ nhận ngay.** Các process đã chạy có environment riêng và có thể không khởi tạo lại sau khi bạn sửa User/Machine settings.

## 39. WSL: Windows path và Linux path/permissions không tương đương

Một file Windows:

~~~text
C:\Work\run.sh
~~~

có thể xuất hiện trong WSL qua một mapping như:

~~~text
/mnt/c/Work/run.sh
~~~

khi distro và mount config hỗ trợ. Nhưng:

- WSL Bash dùng Linux PATH và process credentials của distro.
- Windows PowerShell/CMD dùng Windows path syntax và token/ACL.
- Windows filesystem trong WSL có semantics permissions phụ thuộc DrvFs/mount metadata/config.
- Symlink, case sensitivity và newline có thể khác.
- Script CRLF từ Windows có thể gây lỗi shebang trong WSL.
- `chmod +x` trong WSL không tự chứng minh Windows app/ACL hoặc policy đã đổi theo cùng cách.

### Lỗi “permission denied” có thể thuộc OS nào?

Xác định **process nào** gọi thao tác: Bash Linux process trong WSL, Windows executable được gọi qua interop, hay PowerShell process Windows. Hai lớp OS/runtime có thể cùng tham gia; không lấy `whoami.exe` của Windows thay thế cho `id` của Linux khi quyết định Linux permission.

## 40. Quy trình chẩn đoán theo tầng, không theo suy đoán

Khi gặp lỗi, phân tích theo thứ tự:

~~~mermaid
flowchart TD
    A["Command thất bại"] --> B{"Đã xác định shell và cách gọi?"}
    B -->|Chưa| C["Bash / sh / CMD / PowerShell / WSL / service?"]
    B -->|Rồi| D{"Shell resolve được command?"}
    C --> D
    D -->|Không| E["Kiểm tra typo, alias/function, PATH, PATHEXT và installation"]
    D -->|Có| F{"Lỗi xảy ra ở bước start process?"}
    F -->|Có| G["Kiểm tra exact executable path, traverse, x/ACL, policy, interpreter, loader"]
    F -->|Không| H["Program đã chạy; input/output/dependency path nào thất bại?"]
    G --> I{"Có bằng chứng access denial?"}
    H --> J["CWD, quoting, path, owner, provider, file format"]
    I -->|Có| K["Identity + quyền hiệu lực + policy tại operation"]
    I -->|Không| L["ENOENT/ENOTDIR/ENOEXEC/arch/loader"]
    E --> M["Sửa đúng phạm vi nhỏ nhất"]
    J --> M
    K --> M
    L --> M
    M --> N["Chạy lại trong cùng context; verify result và exit status"]
~~~

### Năm câu hỏi phải trả lời được

1. **Ai chạy?** User/process token, group, session, service account.
2. **Chạy cái gì?** Tên command được resolve tới đâu hay exact path executable.
3. **Ở đâu?** Working directory, PATH, environment, mount/share, symlink.
4. **Thao tác gì thất bại?** Command lookup, exec, open input, write output, load dependency.
5. **Bằng chứng nào?** Error category/errno, stderr, exit status, ACL/mode/mount/policy, logs.

Việc thu thập thông tin này thường giải quyết phần lớn ca lỗi mà không cần thay quyền. Nếu một điều chưa biết, đánh dấu là **chưa biết**, không lấp bằng giả định.

## 41. Mẫu Bash chẩn đoán chỉ đọc một command hoặc path

Lưu nội dung dưới đây vào file `inspect-command.sh` **trong thư mục học tập riêng**. Script **không chạy command được cung cấp**, không chỉnh PATH và không thay permissions.

~~~bash
#!/usr/bin/env bash

# Read-only diagnostics for one command name or path.
# Usage: bash inspect-command.sh COMMAND_OR_PATH

set -u

if (( $# != 1 )); then
    printf 'Usage: bash inspect-command.sh COMMAND_OR_PATH\n' >&2
    exit 2
fi

target=$1

printf 'Shell PID: %s\n' "$$"
printf 'Working directory: %s\n' "$PWD"
printf 'UID: %s\n' "$(id -u)"
printf 'GID: %s\n' "$(id -g)"
printf 'Target: [%s]\n' "$target"

if [[ $target == */* ]]; then
    printf '%s\n' 'Mode: explicit path'

    if [[ -L $target ]]; then
        printf '%s\n' 'The path is a symbolic link.'
    fi

    if [[ -e $target ]]; then
        printf '%s\n' 'The path resolves to an existing item.'
    else
        printf '%s\n' 'The path does not resolve to an existing item.'
        printf '%s\n' 'Possible reasons: missing component, broken link, access restriction.'
    fi

    if [[ -d $target ]]; then
        printf '%s\n' 'Item type: directory'
    elif [[ -f $target ]]; then
        printf '%s\n' 'Item type: regular file'
    else
        printf '%s\n' 'Item type: other, missing, or inaccessible'
    fi

    [[ -r $target ]] && printf '%s\n' 'Read test: yes' ||
        printf '%s\n' 'Read test: no or unknown'

    [[ -x $target ]] && printf '%s\n' 'Execute/search test: yes' ||
        printf '%s\n' 'Execute/search test: no or unknown'

    if [[ -e $target || -L $target ]]; then
        ls -ld -- "$target"
    fi
else
    printf '%s\n' 'Mode: shell command name'

    if command -v "$target" >/dev/null 2>&1; then
        printf '%s\n' 'Shell resolves the name:'
        command -v "$target"
        type -a "$target"
    else
        printf '%s\n' 'Shell cannot resolve this name in the current context.'
    fi
fi

printf '%s\n' 'No target command was executed.'
exit 0
~~~

### Cách thử với dữ liệu an toàn

~~~bash
bash ./inspect-command.sh bash
bash ./inspect-command.sh ./inspect-command.sh
bash ./inspect-command.sh /path/that/does/not/exist
~~~

Đây chỉ là ví dụ. Kết quả phụ thuộc working directory và tool đang cài. Script không tự sửa file hoặc chạy đối tượng `target`.

### Giới hạn cần hiểu

- Lệnh `id`/`ls`/`type` có thể không khả dụng hoặc báo lỗi trong image tối giản.
- Các phép `-r`/`-x` là **pre-checks**, không dự báo hoàn toàn hành vi `execve`/`open` tương lai.
- `test -e` có thể không thấy broken symlink; `-L` giúp ghi nhận thêm tín hiệu.
- Script không kiểm tra SELinux/AppArmor/ACL/mount hoặc loader đầy đủ.
- `type -a` và `command -v` trả output theo Bash session đang chạy script; không đại diện cho login shell hoặc service khác.
- Input không tin cậy có thể chứa newline/control characters và làm log khó đọc; không dùng mẫu này làm security scanner.
- Exit status 0 nghĩa **chẩn đoán đã chạy hết**, không phải target executable an toàn hoặc chạy được.

**Mục tiêu của mẫu là phân loại**, không phải phán quyết cuối cùng. Nếu phát hiện nguyên nhân thực, hãy xác nhận tại thao tác bị lỗi dưới đúng process context.

## 42. Mẫu PowerShell chẩn đoán chỉ đọc

Lưu thành `Inspect-CommandOrPath.ps1` trên Windows nếu tổ chức cho phép script chẩn đoán. Nội dung **không gọi executable đích** và không thay ACL/ExecutionPolicy.

~~~powershell
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$Target
)

Write-Verbose 'Collecting read-only command/path evidence'

[pscustomobject]@{
    Kind = 'Context'
    PowerShellVersion = $PSVersionTable.PSVersion.ToString()
    ProcessId = $PID
    WorkingDirectory = (Get-Location).Path
    User = [Security.Principal.WindowsIdentity]::GetCurrent().Name
}

# Command lookup. Alias/function/cmdlet entries may be returned.
$commands = @(
    Get-Command -Name $Target -All -ErrorAction SilentlyContinue
)

foreach ($command in $commands) {
    [pscustomobject]@{
        Kind = 'Command'
        Name = $command.Name
        CommandType = $command.CommandType.ToString()
        Source = $command.Source
    }
}

# Literal filesystem path lookup; catches provider/path failures.
try {
    $item = Get-Item -LiteralPath $Target -ErrorAction Stop

    [pscustomobject]@{
        Kind = 'Path'
        ExistsAsItem = $true
        FullName = $item.FullName
        ItemType = $item.GetType().Name
        IsDirectory = $item.PSIsContainer
    }
}
catch {
    [pscustomobject]@{
        Kind = 'Path'
        ExistsAsItem = $false
        ErrorCategory = $_.CategoryInfo.Category.ToString()
        ExceptionType = $_.Exception.GetType().FullName
        ErrorId = $_.FullyQualifiedErrorId
    }
}
~~~

### Cách sử dụng

~~~powershell
# Nếu đang ở thư mục chứa script và được phép chạy .ps1:
.\Inspect-CommandOrPath.ps1 -Target 'git'

# Hoặc:
.\Inspect-CommandOrPath.ps1 -Target 'C:\Tools\Example\tool.exe'
~~~

### Tại sao không dùng `try { & $Target }`?

Vì việc chạy một executable có thể có side effects: mở GUI, sửa file, kết nối mạng, yêu cầu admin hoặc thực hiện mã không tin cậy. Chẩn đoán đầu tiên nên dừng ở **lookup + metadata + lỗi provider**.

### Lưu ý về PowerShell đa nền tảng

Mẫu dùng `WindowsIdentity`, dành cho **PowerShell trên Windows**. Khi chạy `pwsh` trên Linux/macOS, phải thay phần identity bằng API/công cụ tương ứng. `Get-Item` và `Get-Command` vẫn có ý nghĩa, nhưng filesystem/provider/permission semantics khác.

### Kết quả phải được diễn giải cẩn thận

`ExistsAsItem = $false` trong object chẩn đoán chỉ có nghĩa `Get-Item` ném lỗi; nó không khẳng định file vật lý hoàn toàn không có. Đọc thêm `ExceptionType`/`ErrorCategory`, rồi xem ACL và process token nếu cần.

## 43. Tình huống A: tool chạy bằng absolute path nhưng báo “command not found”

### Bối cảnh

Trong một Bash shell, người dùng:

~~~bash
mytool --version
~~~

nhận `command not found`, nhưng:

~~~bash
/opt/team/bin/mytool --version
~~~

chạy được.

### Suy luận

Bằng chứng thứ hai cho thấy **file executable tại absolute path có thể chạy trong context ấy**, nhưng tên trần không được resolve như mong muốn. Đây là một ca rất có khả năng liên quan **PATH hoặc command lookup**, không phải quyền đọc tệp input.

### Bước chẩn đoán

~~~bash
command -v mytool
type -a mytool
printf 'PATH=%s\n' "$PATH"
ls -ld -- /opt/team/bin
~~~

Nếu thư mục `/opt/team/bin` không có trong PATH, đó là một lời giải thích rõ cho lệnh trần không được tìm thấy.

### Cách sửa có kiểm soát

- Với CI/script: dùng absolute executable path hoặc thiết lập PATH ở phạm vi job/process.
- Với terminal cá nhân: thêm directory đã được quản lý đúng vào PATH theo hướng dẫn tool.
- Không dùng `sudo` để chữa trường hợp command lookup.
- Không đưa directory world-writable vào PATH để “có thể tìm được”.
- Không sửa profile toàn hệ thống khi chỉ một job cần tool.

### Kiểm tra sau sửa

Chạy lại với **cùng shell/job environment**, so executable path và version. Không chỉ dựa vào một terminal mới có PATH khác.

## 44. Tình huống B: file hiện hữu, user vẫn nhận “Permission denied”

### Bối cảnh

Một pipeline muốn đọc:

~~~text
/srv/team/private/reports/input.csv
~~~

File có mode read cho group, nhưng process chạy dưới account ngoài group; hoặc thư mục `private` không cho account đó traverse.

### Những lớp cần tách

1. File cuối có mode/ACL gì?
2. Mỗi parent directory có search permission không?
3. Identity và group list của **process thật** là gì?
4. Filesystem có SELinux/AppArmor/mount policy khác không?
5. App đang đọc file nào? Có lỡ truy cập một file khác do cwd/quote không?

### Đọc-only evidence

~~~bash
id
ls -ld -- /srv /srv/team /srv/team/private
namei -l -- /srv/team/private/reports/input.csv
~~~

`namei` chỉ chạy trên host có tool và trong phạm vi quyền được phép. Nếu policy hạn chế tiết lộ đường dẫn nội bộ, không xuất toàn bộ cấu trúc vào báo cáo công khai.

### Tránh sửa sai

Một developer có thể thử `chmod 777 input.csv`, nhưng nếu directory cha thiếu `x`, việc đó không giải quyết traverse và còn mở rộng dữ liệu. Sửa đúng phải xét **cấp quyền tối thiểu ở thành phần path đúng**, account/group và policy của tổ chức.

## 45. Tình huống C: script tồn tại nhưng báo “No such file or directory”

### Bối cảnh

Một file `./deploy.sh` có mặt và trông như executable:

~~~bash
ls -l ./deploy.sh
~~~

Nhưng:

~~~bash
./deploy.sh
~~~

báo lỗi “No such file or directory” hoặc “bad interpreter”.

### Quy trình suy luận

- Kiểm tra `pwd -P` và `./deploy.sh` có thật trong cwd không.
- Kiểm tra symlink có đứt không.
- Kiểm tra dòng shebang, ví dụ `#!/usr/bin/env bash` hay path interpreter khác.
- Kiểm tra line ending bằng tool chỉ đọc như `sed -n '1l'`/`od`.
- Kiểm tra interpreter đã được cài và resolve trong **environment của process** chưa.
- Nếu binary ELF, xem program interpreter/architecture bằng metadata tool an toàn.
- Kiểm tra permission/mount policy chỉ khi dấu hiệu liên quan.

### Không suy luận sai

File script hiện hữu **không đồng nghĩa interpreter tồn tại**. Với một script có CRLF trong shebang, lỗi không phải do PATH tới script. Và nếu đường dẫn thật sự nằm dưới filesystem không được execute, có thể là mount policy/permission thay vì “chưa cài Bash”.

## 46. Tình huống D: PowerShell thấy file, nhưng chạy bị chặn

### Bối cảnh

~~~powershell
Test-Path -LiteralPath 'C:\Scripts\report.ps1'
~~~

trả `True`, nhưng:

~~~powershell
.\report.ps1
~~~

bị từ chối.

### Những nguyên nhân khác nhau

- ExecutionPolicy không cho phép loại script này.
- File có Mark of the Web hoặc yêu cầu chữ ký.
- User/token không đủ access permission.
- Application control policy chặn.
- Script được gọi từ cwd khác hoặc tên path khác.
- Script khởi chạy rồi lỗi trong phần xử lý input/output.
- Module/runtime/dependency chưa có.

### Quan sát trước khi thay đổi

~~~powershell
Get-ExecutionPolicy -List
Get-Item -LiteralPath 'C:\Scripts\report.ps1' -ErrorAction Stop
whoami.exe /user
~~~

Tùy bối cảnh, xem error record từ lần chạy đã xảy ra, policy và Event Logs có quyền truy cập. Không mặc định `Set-ExecutionPolicy Unrestricted` hoặc `RunAs Administrator` là giải pháp.

### Điểm phân biệt

Nếu Powershell báo “cannot be loaded because running scripts is disabled”, evidence hướng tới policy; nếu `Get-Item` bị `UnauthorizedAccessException`, cần xem ACL/token; nếu lỗi `module not found` xảy ra **bên trong script**, launcher có thể đã chạy script thành công.

## 47. Tình huống E: Task Scheduler không chạy được tool nhưng terminal chạy tốt

Một scheduled task có thể chạy:

~~~text
Program: mytool.exe
Arguments: --input .\data.csv
Start in: (empty)
Run as: svc-reports
~~~

Còn developer chạy thành công bằng user và shell riêng.

### Những khả năng được phân loại

| Bằng chứng | Lớp nguyên nhân |
| --- | --- |
| Task không resolve `mytool.exe` | PATH/policy command lookup của task |
| Task resolve tool nhưng không thấy `.\data.csv` | Working directory / relative path |
| Task thấy input nhưng Access denied | Identity/ACL/share permissions |
| Task gọi PowerShell script và bị ExecutionPolicy | Script policy/session |
| Task gọi GUI nhưng không hiển thị dialog | Non-interactive desktop/session |
| Task trả exit code không mong muốn | App error; cần application log/contract |

### Thiết kế bền hơn

- Program/script dùng absolute executable path được quản lý.
- Input/output dùng absolute path hoặc **Start in** tường minh.
- Account/token có quyền tối thiểu với đúng resources.
- Ghi log và mã thoát đủ xác định lỗi.
- Không phụ thuộc mapped drives hoặc interactive profile.
- Không yêu cầu chạy toàn task với quyền admin nếu chỉ cần đọc một file share.

### Kiểm chứng

Chạy trong môi trường staging/test với **cùng task account và cấu hình** khi được phép; không coi success của terminal developer là chứng cứ production task sẽ thành công.

## 48. Bảng tra cứu lỗi và cách tìm bằng chứng

| Thông báo/triệu chứng | Có thể là | Phép chẩn đoán phù hợp |
| --- | --- | --- |
| Bash: `command not found` | Tên sai, PATH, alias/function, tool thiếu | `type -a`, `command -v`, inspect PATH |
| Bash: `No such file or directory` lúc exec | Path sai, broken link, interpreter/loader thiếu | CWD, `ls -ld`, shebang, `readelf` |
| Bash: `Permission denied` lúc exec | Execute/search permission, noexec, policy | `id`, mode/ACL, mount, security logs |
| Bash: `Exec format error` | Sai format/architecture/shebang | Metadata file/arch/interpreter |
| Bash: `bad interpreter ... ^M` | CRLF trong shebang | Inspect first-line bytes |
| Binary tồn tại nhưng shared lib lỗi | Runtime/loader/library mismatch | Static metadata + loader logs |
| `126` | Found but not executable trong shell conventions, hoặc app trả 126 | Context + stderr |
| `127` | Command not found trong shell conventions, hoặc app trả 127 | Context + stderr |
| `test -e` trả false với symlink | Broken symlink, missing or inaccessible target | `-L` và kiểm tra components |
| `test -x` true nhưng exec thất bại | Interpreter, mount, architecture, policy | Phân biệt execute permission với khả năng chạy |
| File mode cho group read nhưng app denied | Group chưa hiệu lực, parent traverse, ACL/MAC | `id`, `namei`, `getfacl`, policy |
| CMD: `not recognized` | CMD lookup/PATH/PATHEXT | `where.exe`, PATH, absolute path |
| CMD: `Access is denied` | ACL/token/policy, directory-vs-file | `whoami`, `icacls`, command context |
| PowerShell: command not found | Alias/function/cmdlet/application missing | `Get-Command -All` |
| PowerShell: path cannot be found | Wrong LiteralPath/cwd/provider, access | `Get-Item -LiteralPath -ErrorAction Stop` |
| PowerShell: unauthorized access | NTFS ACL, token, policy | Exception category, `whoami`, `icacls` |
| PowerShell script loading disabled | ExecutionPolicy/chữ ký/source | `Get-ExecutionPolicy -List` |
| `Get-Command` thấy app, `&` không chạy | Binary format, policy, ACL, deps, wrong args | Metadata + error record/exit status |
| App mở nhưng không thấy input | CWD, argument quoting, permissions | Absolute input path + app logs |
| Service lỗi chỉ trên production | Identity, PATH, session, ACL, MAC | Inspect exact process account/context |
| Task lỗi `.\data.csv` | Start in/working directory | Task action + absolute path |
| WSL denied nhưng Windows mở được | Hai runtime/security semantics | Xác định Windows vs Linux process/path |
| Đổi sang Administrator thì chạy | Token/quyền hoặc context khác | So path, account, ACL, cwd, policy |
| Permission đổi nhưng lỗi vẫn còn | Sai nguyên nhân hoặc cache/policy/race | Lặp lại evidence theo đúng tầng |
| Pipeline status 0 nhưng bước giữa lỗi | Last-stage status che lỗi | Bash `PIPESTATUS`/`pipefail` hoặc inspect stages |

### Cách đọc bảng

Mỗi dòng nêu **giả thuyết và phép kiểm tra**, không phải quan hệ một-một. Dùng thông báo, mã lỗi và thao tác bị lỗi để ưu tiên bước kiểm tra; nếu thấy bằng chứng khác, đổi giả thuyết thay vì ép hệ thống vào câu chuyện đã nghĩ trước.

## 49. Bài tập có đáp án

Các ví dụ dùng file/đường dẫn minh họa. Chỉ chạy lệnh đọc trên tài nguyên bạn được phép kiểm tra. Không thay quyền, ACL, mount, execution policy hoặc chạy executable lạ để làm bài tập.
### Bài 1 — Ba loại lỗi

**Câu hỏi:** Một command trần không được shell nhận diện, một file input không tồn tại và một file bị ACL chặn có phải cùng loại lỗi không?

**Đáp án:** Không. Chúng lần lượt liên quan **command lookup**, **resource path** và **permission/identity**. Phải xác định thao tác nào bị lỗi trước khi chữa.

### Bài 2 — `command -v`

**Yêu cầu:** Trong Bash, kiểm tra shell hiện tại có resolve được `git` không.

**Đáp án:**

~~~bash
command -v git
type -a git
~~~

Kết quả có thể là alias, function, built-in hoặc executable; không chỉ là một file path.

### Bài 3 — PATH không chứa tool

**Tình huống:** `mytool` báo command not found, nhưng `/opt/tools/mytool` chạy được. Giả thuyết ưu tiên?

**Đáp án:** Shell không tìm thấy tên trần qua PATH hoặc command lookup. Kiểm tra PATH rồi dùng absolute executable path trong automation. Không ưu tiên sudo/chmod.

### Bài 4 — `which` và `type`

**Câu hỏi:** Vì sao `which mytool` không đủ để biết mọi cách Bash resolve command?

**Đáp án:** `which` là công cụ/alias tùy môi trường, có thể không nhận đầy đủ alias/function/built-in của shell. `type -a` phù hợp hơn để mô tả Bash resolution.

### Bài 5 — Path có khoảng trắng

**Yêu cầu:** Trong Bash, đọc `$path` có thể chứa dấu cách mà không word-split.

**Đáp án:**

~~~bash
cat -- "$path"
~~~

`--` chỉ dùng được khi utility hỗ trợ; quote toàn bộ string path là điểm quan trọng.

### Bài 6 — Working directory

**Tình huống:** Script nằm ở `/opt/app/scripts/run.sh`, nhưng caller đang ở `/tmp`. `./config.json` trỏ đâu?

**Đáp án:** Về phía `/tmp/config.json` theo cwd hiện tại, không tự trỏ cạnh script. Dùng script-directory path hoặc absolute config path nếu cần resource đi kèm.

### Bài 7 — Quyền đọc và thực thi

**Câu hỏi:** File `-rw-r--r--` có thể chạy trực tiếp bằng `./script.sh` không?

**Đáp án:** Thông thường thiếu execute permission nên không chạy trực tiếp theo cách đó; `bash ./script.sh` có thể đọc file script nếu được đọc/traverse và nội dung đúng Bash, nhưng không vượt mọi security policy.

### Bài 8 — `x` của directory

**Câu hỏi:** Vì sao `data.csv` có `-rw-r--r--` mà process vẫn không đọc được qua một path?

**Đáp án:** Có thể directory cha thiếu search/traverse `x` cho identity hiện hành, hoặc ACL/MAC khác từ chối. Kiểm tra từng component của path và user/groups.

### Bài 9 — Quan sát identity

**Yêu cầu:** In UID, GID và supplementary groups của Bash process hiện tại.

**Đáp án:**

~~~bash
id
id -u
id -g
id -G
~~~

Không dùng output shell cá nhân thay thông tin identity của service process khác.

### Bài 10 — `namei -l`

**Câu hỏi:** Khi nào `namei -l /path/to/file` hữu ích?

**Đáp án:** Trên Linux có util phù hợp, nó giúp xem từng thành phần, symlink và permission/owner để phát hiện directory cha đang chặn traverse. Nó không có sẵn trên mọi POSIX host.
### Bài 11 — Owner/group và ACL

**Câu hỏi:** Nếu `ls -l` hiển thị group có quyền đọc, có chắc một account thuộc tên group ghi trên màn hình được đọc không?

**Đáp án:** Chưa chắc. Phải xem effective groups trong process, ACL mask, parent traverse, filesystem và security policy. Group changes có thể chưa cập nhật session đang chạy.

### Bài 12 — SELinux

**Tình huống:** Mode bits và ACL cho phép, nhưng Linux process vẫn bị chặn. Có thể do đâu?

**Đáp án:** SELinux/AppArmor hoặc một policy bổ sung; kiểm tra security logs/context đúng thao tác. Không tự disable policy để “thử”.

### Bài 13 — `noexec`

**Câu hỏi:** Vì sao `chmod +x` không đủ khi file nằm trên mount `noexec`?

**Đáp án:** Mount policy và file execute bit là hai lớp khác nhau. Cần review deployment/mount policy, không tùy tiện remount.

### Bài 14 — Interpreter thiếu

**Tình huống:** `./run.sh` tồn tại và executable nhưng báo “No such file or directory”. Có thể kiểm tra gì?

**Đáp án:** Shebang interpreter path, broken symlink, cwd, CRLF trong shebang, ELF loader nếu là binary, bên cạnh permission/path.

### Bài 15 — CRLF

**Yêu cầu:** Quan sát byte đầu file script để kiểm tra shebang chứa CRLF mà không sửa file.

**Đáp án:**

~~~bash
od -An -tx1 -N80 ./run.sh
~~~

Nếu thấy `0d 0a` ở cuối dòng đầu, cần xét khả năng carriage return ảnh hưởng interpreter path. Không chuyển đổi hàng loạt khi chưa có quyền.

### Bài 16 — Binary không đúng format

**Tình huống:** Tệp có execute bit nhưng báo exec format error. Thêm quyền có phải sửa đúng không?

**Đáp án:** Thường không. Xác định binary format, architecture, ABI, shebang hoặc file corruption; xem metadata bằng công cụ tĩnh thích hợp.

### Bài 17 — Mã 126

**Câu hỏi:** `$?=126` có luôn chứng minh shell tìm được file nhưng permission denied không?

**Đáp án:** Không. Trong nhiều shell 126 thường liên quan command được tìm nhưng không execute được, **nhưng application có thể tự trả 126** và nguyên nhân có thể là format/policy, không chỉ quyền.

### Bài 18 — Mã 127

**Câu hỏi:** `$?=127` có luôn chứng minh PATH sai không?

**Đáp án:** Không. Thường là command not found trong shell conventions, nhưng program cũng có thể tự return 127. Phải xem stderr, command resolution và context.

### Bài 19 — Pipeline status

**Tình huống:** `missing-command | cat` có overall exit code 0. Vì sao?

**Đáp án:** Một số shell lấy status của stage cuối khi chưa bật pipefail. Với Bash, cần xem `PIPESTATUS` ngay sau pipeline hoặc cấu hình `pipefail` phù hợp.

### Bài 20 — TOCTOU

**Câu hỏi:** `[[ -r $file ]]` trả true có bảo đảm `cat "$file"` ngay sau đó thành công không?

**Đáp án:** Không. File, ACL, symlink hoặc mount có thể thay đổi; operation thật phải kiểm tra lỗi, đặc biệt với tài nguyên quan trọng.
### Bài 21 — CMD không nhận diện command

**Yêu cầu:** Trong CMD, xác định xem `mytool` có được tìm theo lookup của `where.exe` không.

**Đáp án:**

~~~bat
where.exe mytool
echo %PATH%
echo %PATHEXT%
~~~

`where.exe` không bao phủ mọi cơ chế như ShellExecute/App Paths hoặc PowerShell functions.

### Bài 22 — CMD có path chứa khoảng trắng

**Tình huống:** `C:\Program Files\My App\tool.exe` không chạy do dấu cách.

**Đáp án:** Quote executable path:

~~~bat
"C:\Program Files\My App\tool.exe" --help
~~~

Chỉ chạy nếu executable thật tồn tại và đáng tin.

### Bài 23 — PowerShell không tự tìm executable trong cwd

**Tình huống:** Có `tool.exe` trong current directory nhưng PowerShell không nhận `tool`. Cách gọi rõ ràng?

**Đáp án:**

~~~powershell
.\tool.exe
~~~

Hoặc dùng absolute path. Không cần thêm current directory `.` vào PATH.

### Bài 24 — `Get-Command`

**Yêu cầu:** Quan sát command resolution trong PowerShell.

**Đáp án:**

~~~powershell
Get-Command git -All -ErrorAction SilentlyContinue
Get-Command git.exe -CommandType Application -ErrorAction SilentlyContinue
~~~

Kết quả có thể khác Windows `where.exe` và không xác thực độ tin cậy của binary.

### Bài 25 — `Test-Path -LiteralPath`

**Yêu cầu:** Kiểm tra một path có dấu `[` mà không diễn giải nó như wildcard.

**Đáp án:**

~~~powershell
Test-Path -LiteralPath 'C:\Data\report[1].csv'
~~~

Một giá trị false không đủ phân biệt missing file với provider/permission issue.

### Bài 26 — Provider errors

**Câu hỏi:** Tại sao nên dùng `Get-Item -ErrorAction Stop` trong `try/catch` khi cần phân loại PowerShell errors?

**Đáp án:** Một số cmdlets phát non-terminating errors; `-ErrorAction Stop` giúp catch error record/exception để xem category và type. Native CLIs cần xử lý riêng qua stderr và exit code.

### Bài 27 — Windows token

**Yêu cầu:** Xem account SID, group memberships và privileges hiện hành trên Windows.

**Đáp án:**

~~~powershell
whoami.exe /user
whoami.exe /groups
whoami.exe /priv
~~~

Không coi membership trong Administrators group là bằng chứng token đang elevated.

### Bài 28 — NTFS ACL

**Yêu cầu:** Xem ACL của một file Windows mà không sửa ACL.

**Đáp án:**

~~~powershell
icacls.exe 'C:\Data\report.csv'
~~~

Chỉ khi có quyền kiểm tra. Cần xem cả identity, inheritance và share permissions khi file nằm trên mạng.

### Bài 29 — ExecutionPolicy

**Tình huống:** `report.ps1` tồn tại nhưng báo scripts disabled. Lớp nào cần xét?

**Đáp án:** PowerShell ExecutionPolicy/source/chữ ký; kiểm tra:

~~~powershell
Get-ExecutionPolicy -List
~~~

Đây không đồng nhất với NTFS ACL. Không tự chỉnh policy toàn máy để “chữa”.

### Bài 30 — Mark of the Web và application control

**Câu hỏi:** Một executable đọc được vẫn không chạy vì lý do gì ngoài NTFS ACL?

**Đáp án:** SmartScreen, Mark of the Web liên quan nguồn file, AppLocker/WDAC, binary format, DLL/runtime thiếu, antivirus/quarantine, architecture hoặc file state. Cần evidence đúng policy/layer.

### Bài 31 — UAC

**Tình huống:** Chương trình chạy khi Run as administrator nhưng lỗi ở phiên thường. Có chắc chỉ thiếu quyền ACL không?

**Đáp án:** Không. Token, account, working directory, config và environment có thể thay đổi; cần xác định thao tác bị từ chối và resource trước khi nâng toàn script.

### Bài 32 — Scheduled Task

**Tình huống:** Task Scheduler chạy `.\input.csv` không thấy, trong terminal developer thì thấy.

**Đáp án:** Kiểm tra Program/script, Arguments, Start in, run-as user, account permissions và absolute input path. Không mặc định cwd của task giống terminal.

### Bài 33 — Service account

**Tình huống:** Service không đọc được một share mà user tương tác đọc được.

**Đáp án:** Service có identity/token/credentials và network access khác. Xác minh share/NTFS ACL, account và policy, không dùng kết quả của user terminal làm bằng chứng service có quyền.

### Bài 34 — WSL

**Câu hỏi:** `id` trong WSL có thể thay cho `whoami.exe` trong Windows khi giải thích NTFS/UAC không?

**Đáp án:** Không. Linux credentials và Windows token/ACL là hai lớp; xác định process/runtimes đang thực hiện I/O.

### Bài 35 — Chọn cách sửa đúng

**Tình huống:** `git` chạy bằng `/usr/bin/git` nhưng `git` báo command not found. Có nên chạy `sudo chmod -R 777 /usr/bin` không?

**Đáp án:** Không. Kiểm tra Bash lookup/PATH/function/cache và use-case. Sửa command resolution ở phạm vi cần, không mở rộng quyền filesystem.

### Bài 36 — Bằng chứng tối thiểu

**Yêu cầu:** Nêu ít nhất bốn dữ kiện trước khi chẩn đoán một lệnh báo “Access denied”.

**Đáp án:** Nên có **shell/launcher**, **exact command và path**, **current identity/token**, **working directory**, **operation bị lỗi**, **error category/errno và exit status**, rồi bổ sung mode/ACL/mount/security policy theo dấu hiệu. Không suy từ thông báo đơn lẻ.
## 50. Checklist phân biệt thiếu quyền, sai đường dẫn và không có chương trình

- [ ] Tôi biết **shell/launcher** đang thực thi: Bash, POSIX sh, CMD, PowerShell, WSL, IDE, service hay task.
- [ ] Tôi xác định lệnh thất bại là **command lookup**, **process launch** hay **I/O bên trong chương trình**.
- [ ] Tôi ghi nhận exact executable path và arguments, không chỉ tên ngắn.
- [ ] Tôi không xem “command not found” là bằng chứng duy nhất cho việc chưa cài.
- [ ] Tôi dùng `command -v`/`type -a` để quan sát Bash command resolution.
- [ ] Tôi nhớ `which` không luôn biểu diễn toàn bộ aliases/functions/built-ins.
- [ ] Tôi kiểm tra `PATH` của **đúng process**, không dựa vào terminal khác.
- [ ] Tôi không thêm `.` hoặc thư mục không tin cậy vào đầu PATH.
- [ ] Tôi kiểm tra Bash command hash nếu PATH đã thay và shell dùng path cũ.
- [ ] Tôi phân biệt command name với `./relative` và `/absolute/executable`.
- [ ] Tôi dùng quote cho path chứa dấu cách và special characters.
- [ ] Tôi không dùng `eval`/`Invoke-Expression` để ghép command từ dữ liệu không tin cậy.
- [ ] Tôi biết `PWD`/working directory của caller không tự bằng script directory.
- [ ] Tôi kiểm tra từng thành phần của path khi nghi thiếu traverse permission.
- [ ] Tôi phân biệt bit `r`/`w`/`x` trên file và directory.
- [ ] Tôi không coi file tồn tại là file đọc/thực thi được.
- [ ] Tôi không coi `test -r`/`test -x` là lời đảm bảo cho thao tác sau đó.
- [ ] Tôi xác định user, effective UID/GID và supplementary groups cần thiết.
- [ ] Tôi không lấy identity của shell developer thay cho service/task account.
- [ ] Tôi kiểm tra ACL/ACL mask khi mode bits không giải thích đủ.
- [ ] Tôi nhớ SELinux/AppArmor có thể chặn dù DAC cho phép.
- [ ] Tôi xem mount options như `noexec` khi execute bit đã đúng.
- [ ] Tôi không dùng `chmod -R 777` để chữa một lỗi chưa rõ.
- [ ] Tôi kiểm tra shebang interpreter khi script có thật nhưng báo ENOENT.
- [ ] Tôi xem CRLF/`^M` ở shebang nếu file được chuyển từ Windows sang Linux.
- [ ] Tôi phân biệt loader path thiếu và shared library/runtime thiếu.
- [ ] Tôi không chạy `ldd` trên binary không tin cậy làm phép kiểm tra đầu tiên.
- [ ] Tôi xem file format/architecture thay vì tự thêm execute bit.
- [ ] Tôi biết 126/127 là manh mối shell, không phải chứng minh nguyên nhân duy nhất.
- [ ] Tôi capture pipeline stage exit statuses khi lỗi ở lệnh không phải stage cuối.
- [ ] Tôi kiểm tra error stderr/log của **thao tác cụ thể**.
- [ ] Tôi hiểu TOCTOU và không coi existence/permission precheck là atomic.
- [ ] Tôi dùng `where.exe`, PATH/PATHEXT đúng khi chẩn đoán CMD.
- [ ] Tôi không đồng nhất CMD command lookup với ShellExecute/file association/App Paths.
- [ ] Tôi dùng `Get-Command -All` để xem PowerShell alias/function/cmdlet/application.
- [ ] Tôi dùng `-LiteralPath` khi tên file chứa wildcard characters.
- [ ] Tôi phân biệt `CommandNotFoundException`, path/provider errors và access errors.
- [ ] Tôi không coi `Test-Path=$false` là chứng cứ duy nhất của missing file.
- [ ] Tôi kiểm tra native exit code qua `$LASTEXITCODE` khi chạy chương trình ngoài.
- [ ] Tôi xem Windows token, SID, groups và NTFS ACL khi nghi thiếu quyền.
- [ ] Tôi không mặc định thành viên Administrators có elevated token hiện tại.
- [ ] Tôi không dùng `icacls /grant Everyone:F` làm bước thử.
- [ ] Tôi phân biệt UAC, ExecutionPolicy, Mark of the Web, SmartScreen và AppLocker/WDAC.
- [ ] Tôi không tự tắt application control/policy để chạy được một binary.
- [ ] Tôi kiểm tra account, Start in, PATH và quyền share của Task Scheduler/service.
- [ ] Tôi không coi Windows PATH/permissions đồng nhất với WSL Linux PATH/permissions.
- [ ] Tôi chỉ quan sát resources mà mình được phép và hạn chế log thông tin nhạy cảm.
- [ ] Tôi đề xuất **sửa đúng lớp và phạm vi nhỏ nhất**, có cách kiểm chứng sau sửa.
- [ ] Tôi có thể chỉ ra một bằng chứng cụ thể cho nguyên nhân, không chỉ đoán từ thông báo lỗi.

## 51. Ghi nhớ

**Ba loại lỗi cần phân biệt là khác nhau về bản chất.** Không tìm thấy một **command name** thường hướng tới shell lookup/PATH/PATHEXT, không chứng minh binary chưa được cài. Một **path không tồn tại hoặc sai working directory** khiến shell/chương trình không truy cập được tài nguyên. Một **permission/policy denial** là việc OS hoặc chương trình từ chối thao tác với một đối tượng trong danh tính và context cụ thể. Cùng câu chữ “not found” hay “access denied” có thể được phát ra từ các tầng khác nhau, nên phải xác định **thao tác gây lỗi**.

**Trên Linux/POSIX, quyền của file chỉ là một phần.** Muốn đi tới một file cần search/traverse permission trên directory cha; muốn chạy script trực tiếp còn cần execute permission, interpreter và policy phù hợp. `id`, `ls -ld`, `namei -l`, ACL, SELinux/AppArmor và `noexec` giúp giải thích “file có thật nhưng không chạy”. Shebang interpreter/ELF loader thiếu có thể gây `ENOENT` dù file đích hiện hữu; CRLF có thể làm sai shebang. Mã `126` và `127` là manh mối hữu ích nhưng không thay error context hoặc actual return status của chương trình.

**Trên Windows, command resolution và access control cũng có nhiều lớp.** CMD dùng PATH/PATHEXT với quy tắc của nó; PowerShell có alias/function/cmdlet/application và `Get-Command -All`. `Get-Item -LiteralPath` xem file, nhưng không tự chứng minh executable chạy được. NTFS ACL, Windows token/UAC, PowerShell ExecutionPolicy, Mark of the Web và application control là các cơ chế khác nhau. Một scheduled task/service còn có identity, PATH, cwd và network permissions khác terminal đang mở.

**Cách sửa an toàn bắt đầu từ bằng chứng.** Xác định launcher, exact executable, arguments, cwd, effective identity, path component, error type và operation. Kiểm tra chỉ đọc trước; không tự chạy binary không tin cậy, không nâng toàn shell lên admin, không mở permission đại trà, không tắt bảo vệ. Sau khi biết nguyên nhân, sửa **đúng một lớp ở phạm vi tối thiểu**, rồi xác minh lại trong cùng process/service context với exit status và kết quả nghiệp vụ thực tế. Đây là nền tảng để viết shell automation có thể tin cậy và kiểm tra được.

