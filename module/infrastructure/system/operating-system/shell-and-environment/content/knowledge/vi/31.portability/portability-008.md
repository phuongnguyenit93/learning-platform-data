# Đường dẫn, ký tự phân cách và quy tắc hoa thường

Một script chạy tốt trên Linux:

~~~bash
cat "./Data/report.csv"
~~~

có thể thất bại trên máy đồng nghiệp, dù repository chứa tệp mang tên trông giống hệt. Một người khác dùng `C:\Work\project\data\report.csv` trong Bash và gặp lỗi. Một CI job Linux không tìm thấy `config.json` vì file thực sự tên `Config.json`, trong khi cùng project chạy bình thường trên Windows. Những biểu hiện này không thể giải thích bằng một quy tắc “Windows dùng dấu gạch chéo ngược, Linux dùng dấu gạch chéo xuôi”: còn có **cú pháp đường dẫn, current working directory, filesystem case sensitivity, Unicode, shell parsing, API xử lý path và môi trường thực thi**.

Bài **“Đường dẫn, ký tự phân cách và quy tắc hoa thường”** thuộc chương **Tính di động** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Module giúp làm chủ shell, đường dẫn, quoting, biến môi trường, PATH, luồng vào ra, pipeline, mã thoát, script và khác biệt Bash–PowerShell. Ở đây, mục tiêu là thiết kế lệnh/script xử lý đường dẫn **đúng đối tượng, đúng OS, đúng shell, đúng filesystem** thay vì may mắn chạy được trên máy phát triển.

> **Nguyên tắc:** Một chuỗi path không tự mang đủ ý nghĩa nếu thiếu **hệ điều hành, filesystem/mount, current directory, API và shell** đang sử dụng nó. Không sửa sai bằng cách thay mọi `\` thành `/` hoặc chuyển mọi tên file sang chữ thường. Xác định từng lớp rồi dùng API/path contract tương ứng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt đường dẫn tuyệt đối, tương đối, rooted, drive-relative và UNC.
- Hiểu directory separator (`/` hay `\`) khác PATH-list separator (`:` hay `;`).
- Phân biệt path của filesystem với URL, URI, command name và application resource name.
- Hiểu vai trò current working directory, script directory, home directory và project root.
- Biết Bash, PowerShell, CMD diễn giải quote/backslash/tilde/wildcard khác nhau.
- Giải thích vì sao tên `Readme.md` và `README.md` có thể cùng hoặc khác file tùy filesystem.
- Phân biệt khả năng **lưu nguyên chữ hoa–thường** và **so sánh tên không phân biệt hoa–thường**.
- Nhận diện sự khác biệt phổ biến giữa ext4/Linux, NTFS/Windows, APFS/macOS và WSL.
- Tránh giả định case sensitivity cố định chỉ vì OS đang dùng là Windows/macOS/Linux.
- Biết vấn đề Unicode normalization, case folding, locale và byte sequence trong path.
- Hiểu filename restrictions của Windows, tên thiết bị đặc biệt, dấu chấm/khoảng trắng cuối.
- Dùng `pathlib` của Python và `path` của Node.js đúng môi trường/đích xử lý.
- Xử lý path có khoảng trắng, dấu `#`, `$`, `[`, `*`, Unicode và newline an toàn.
- Phân biệt glob, regex, expansion, shell quoting và path literal.
- Hiểu symlink/junction, canonicalization và giới hạn của `realpath`/`resolve`.
- Xác định PATH command lookup khác input file path lookup.
- Chẩn đoán lỗi case-only rename và file collisions trong Git/CI.
- Thiết kế cấu trúc repository, build/test và file access portable.
- Nhận diện rủi ro path traversal, TOCTOU, canonicalization và việc xử lý path không tin cậy.
- Tự kiểm tra đường dẫn qua các công cụ chỉ đọc và viết bài tập có đáp án.

## 2. Ba lớp cần tách trước khi xử lý đường dẫn

~~~mermaid
flowchart LR
    A["Chuỗi trong code / script / config"] --> B["Shell hoặc language parser"]
    B --> C["Path library / OS API"]
    C --> D["Filesystem / mount / volume"]
    D --> E["Tệp hoặc thư mục thực"]
~~~

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Shell/language syntax** | Dấu quote, backslash, `$`, wildcard được diễn giải thế nào? | Bash `"$path"`, PowerShell `-LiteralPath` |
| **OS/path API** | Cách phân tích drive, root, separators, relative components? | `pathlib.Path`, `path.win32` |
| **Filesystem** | Tên file có phân biệt case, Unicode normalization, symlink không? | ext4, NTFS, APFS, SMB share |

Một đường dẫn có thể **hợp lệ với cú pháp API** nhưng **không tồn tại trong filesystem**. Ngược lại, một file có thật có thể không được tìm ra vì **shell đã biến đổi chuỗi argument** trước khi OS nhận nó.

### Ba câu hỏi chẩn đoán đầu tiên

1. Chuỗi path ban đầu chính xác là gì (không chỉ cách editor hiển thị)?
2. Shell/runtime nào đang đọc hoặc truyền chuỗi đó?
3. Tệp nằm trên filesystem/mount nào, truy cập qua OS/API nào?

Ba câu hỏi này thường có giá trị hơn việc lập tức thêm `sudo`, thay `PATH` hoặc đổi mọi chữ thành lowercase.

## 3. Ký tự phân cách thư mục và ký tự phân cách danh sách PATH

Đây là **hai ý nghĩa độc lập**.

| Ý nghĩa | Unix-like thường gặp | Windows thường gặp |
| --- | --- | --- |
| Phân cách **thành phần path** | `/` | `\` theo quy ước Win32 |
| Phân cách **nhiều thư mục trong PATH** | `:` | `;` |
| Ví dụ đường dẫn file | `/opt/tools/bin/tool` | `C:\Tools\bin\tool.exe` |
| Ví dụ một chuỗi PATH | `/usr/local/bin:/usr/bin` | `C:\Tools\bin;C:\Windows\System32` |

### Lỗi trộn hai loại delimiter

~~~bash
# Ví dụ trên Unix-like:
export PATH="/opt/tools/bin:$PATH"
~~~

Trong PowerShell trên Windows:

~~~powershell
$env:PATH = 'C:\Tools\bin;' + $env:PATH
~~~

Nếu lấy dấu `:` để nối Windows PATH entries chỉ vì đang viết Bash-like syntax, command lookup có thể bị hỏng. Nhưng dấu `:` còn xuất hiện **trong drive prefix `C:`**: đó là lý do không thể split Windows PATH như Unix PATH.

### PATH không phải file path

Một giá trị `PATH` là **danh sách search directories** cho command lookup theo môi trường cụ thể. Một `./data/input.csv` là **path argument** cho application. Sửa PATH thường không chữa được một lỗi mở file tương đối bị sai working directory.

## 4. Đường dẫn tuyệt đối và đường dẫn tương đối

Trên Unix-like:

~~~text
/etc/hosts                  absolute path
/home/dev/project/data.csv  absolute path
data.csv                    relative path
./data.csv                  relative path
../data.csv                 relative path
~~~

Một relative path thường được diễn giải dựa trên **current working directory** (cwd) của process thực hiện thao tác, không tự dựa vào chỗ đặt script.

### Ví dụ

~~~bash
pwd
cat ./config/settings.json
~~~

Kết quả phụ thuộc cwd. Nếu bạn chạy script từ `/tmp`, `./config/settings.json` sẽ được giải trong `/tmp`, trừ khi script tự thay cwd hoặc xây path khác.

### Câu hỏi “tuyệt đối” cũng phụ thuộc platform

`/opt/app` là POSIX absolute path. `C:\App` là Windows absolute path theo drive-root convention; cùng chuỗi đó nếu được đưa vào Linux filesystem API có thể bị xem là tên file chứa backslash/colon hoặc một relative path tùy context. Không dùng quy tắc string prefix chung để nhận diện path tuyệt đối trên mọi OS.

## 5. CWD, script directory và home directory là ba vị trí khác nhau

Một script ở `/srv/app/scripts/run.sh` có thể được gọi từ `/tmp`:

~~~bash
cd /tmp
bash /srv/app/scripts/run.sh
~~~

Khi script gọi `cat ./config.json`, relative path thông thường lấy `/tmp`, **không tự lấy `/srv/app/scripts`**.

### Một số biến hay bị hiểu sai

- `PWD`: cwd logic của shell (có thể lưu logical symlink view).
- `pwd`: command/built-in quan sát cwd theo option/implementation.
- `HOME`: home directory convention của user, không phải project root.
- `~`: shell expansion theo cú pháp và context, không phải ký tự OS tự hiểu trong mọi API.
- `__file__` (Python): path liên quan module, cần xét cách gọi/resolve.
- `__dirname` (Node CommonJS): thư mục module, khác `process.cwd()`.

### Thiết kế

Chọn **một base path có tài liệu**: cwd do CLI yêu cầu, project root xác định hoặc directory của script/module. Sau đó xây paths bằng API phù hợp; đừng âm thầm đoán cwd và trông chờ mọi launcher/CI/container đều giống terminal cá nhân.

## 6. Windows path có drive, root và hai loại relative

Windows path syntax thường có thêm khái niệm **drive** và **root**. Bốn chuỗi dễ nhầm:

~~~text
C:\Work\app\config.json    absolute: drive C và root \
C:Work\app\config.json     drive-relative, không phải C:\Work\...
\Work\app\config.json      rooted tại current drive, không chỉ rõ drive
Work\app\config.json       relative theo cwd
~~~

### `C:foo` không đồng nghĩa `C:\foo`

`C:foo` là một path **relative theo working directory liên quan drive C** trong Win32 path semantics. Các API/command có thể quản lý current directory riêng cho từng drive. Vì vậy nối một dấu `\` còn thiếu không phải lỗi “chỉ hình thức”: có thể đổi đối tượng được truy cập.

### `\foo` cũng chưa chọn drive

Trong các Win32 APIs hỗ trợ, `\foo` là path rooted trên **current drive** chứ không nhất thiết là root của C:. Nếu process đang ở D:, kết quả có thể khác.

### Đừng parse Windows absolute path bằng regex đơn giản

`^[A-Za-z]:` chỉ chứng minh có drive-like prefix, không chứng minh đó là **absolute path**: `C:foo` là ví dụ phản chứng. Dùng API như Python `ntpath.isabs`/`PureWindowsPath` theo semantics phiên runtime, và tự xác minh root/drive nếu cần.

## 7. UNC path và network shares

Một UNC path Windows thường có dạng:

~~~text
\\fileserver\share\reports\2026.csv
~~~

Trong đó `fileserver` là server, `share` là share name. Đây không chỉ là “đường dẫn local với thêm backslashes”.

### Những điều cần nhớ

- File trên share có thể được truy cập qua SMB với ACL/share permissions, network latency và connectivity riêng.
- Case-sensitivity thực tế có thể phụ thuộc **filesystem phía server, SMB server behavior và client API**.
- Mapped drive `Z:\reports\file.csv` có thể trỏ đến cùng share nhưng mapping thường gắn với **logon session/user context**.
- Scheduled task/service chạy với identity khác có thể không có mapped drive như user terminal.
- `\\server\share` là UNC share root; chỉ `\\server` thường không đủ để xác định một file root hoàn chỉnh.
- Một file server path không nên được tách bằng việc split mọi dấu `\` rồi tự bỏ empty components mà không hiểu UNC prefix.

### Khi script cần network file

Dùng UNC path hoặc cấu hình resource path rõ ràng nếu môi trường quản trị cho phép; xác thực remote share và kiểm tra quyền. Không coi lỗi “file missing” do **mất mạng, mapping, share access** là lỗi case ngay lập tức.

## 8. Extended-length/device-style Windows paths

Bạn có thể gặp:

~~~text
\\?\C:\Long\Path\file.txt
\\?\UNC\fileserver\share\file.txt
\\.\PhysicalDrive0
~~~

Các prefix này thuộc nhóm **Windows namespaced/device paths**; chúng có semantics riêng, không đơn thuần là các đường dẫn cho chương trình thông thường.

### Không tùy tiện thêm `\\?\` để sửa mọi lỗi

Extended-length path syntax có thể thay cách normalization được thực hiện, có điều kiện hỗ trợ ở API/OS/application, và không phải mọi công cụ CLI đều chấp nhận. Một path bị lỗi vì permission/invalid filename không tự thành hợp lệ khi thêm prefix.

### Path length giới hạn khác nhau

Windows có lịch sử giới hạn `MAX_PATH` ở nhiều Win32 APIs/applications; long-path support phụ thuộc phiên Windows, policy/manifest và API. POSIX systems cũng có giới hạn theo path/component và filesystem. Không hard-code một độ dài tuyệt đối “portable” cho mọi môi trường.

**Thực hành:** Tách path components hợp lý, hạn chế nesting không cần thiết, dùng APIs hỗ trợ platform và kiểm thử trên đích deployment thay vì cố tạo path vượt giới hạn để thử.

## 9. Dấu `/` trên Windows không phải lúc nào cũng sai — nhưng không phổ quát

Nhiều Win32 file APIs chấp nhận `/` như một directory separator thay thế trong một số ngữ cảnh:

~~~text
C:/Work/app/config.json
~~~

Nhưng:

- CMD và nhiều native utilities có thể dùng `/` để mở đầu option như `/S`.
- Một số APIs, paths dạng extended namespace và ứng dụng xử lý `/` khác.
- Chuỗi trong URL luôn có rules của URL, không phải Win32 file path.
- Dùng `/` trong Windows PATH list không thay dấu phân cách entries là `;`.
- Một executable/tool tự viết parser có thể đòi exact syntax.

### Hướng portable

Khi truyền filesystem path cho một **library API**, để library xây separator phù hợp. Khi gọi **command-line tool**, đọc interface của tool: nó có thể nhận `/` hay `\`, option parsing thế nào, và có cho `--` để kết thúc options hay không.

## 10. Windows UNC không phải POSIX network path

POSIX path:

~~~text
/server/share/file
~~~

chỉ là path bắt đầu tại root của filesystem namespace hiện tại. Nó **không tự** mang ý nghĩa server/share theo SMB; nếu network share được mount tại đó, đó là cấu hình mount, không phải cú pháp UNC.

Ngược lại:

~~~text
\\server\share\file
~~~

được Win32 APIs hiểu theo UNC semantics khi được truyền đúng. Trên Linux, dấu `\` thường là ký tự hợp lệ trong tên file, nên chuỗi đó có thể trở thành **một filename** thay vì network path.

### Cách chuyển qua nền tảng

Đừng chỉ thay `\` thành `/` và mong truy cập share. Cần xác định:

- File được host ở đâu?
- Mount/network client đã được cấu hình chưa?
- Trong runtime đích, path resource nằm ở directory nào?
- Quyền, network identity và encoding có tương thích không?
- Mục tiêu là filesystem path hay URL như `file://`?

## 11. Một dấu gạch chéo ngược có thể là path separator hoặc escape

Trong Bash, `\` thường dùng để **escape ký tự tiếp theo** trong unquoted shell source.

~~~bash
# Bash: backslash trước ký tự đặc biệt/space thay đổi parsing.
printf '%s\n' C:\Work\demo
~~~

Dòng trên **không phải cách an toàn để truyền Windows path**: một số backslashes có thể bị shell tiêu thụ trong quá trình quote removal.

### Cách xử lý trong Bash khi chuỗi là dữ liệu

~~~bash
windows_path='C:\Work\demo'
printf '%s\n' "$windows_path"
~~~

Single quotes giữ literal backslashes trong Bash, trừ trường hợp chuỗi cần chứa chính dấu single quote. Nhưng giữ nguyên chuỗi **không khiến Linux filesystem API hiểu nó thành Windows path**. Bạn vẫn phải chuyển nó cho đúng consumer, ví dụ công cụ Windows/WSL mapping hoặc API được thiết kế để xử lý Windows paths.

### Trong PowerShell

Ký tự backtick (Unicode U+0060) là escape character của PowerShell trong nhiều string contexts; **backslash không phải escape chung** của PowerShell string literal theo cách Bash hoặc JSON làm.

~~~powershell
$path = 'C:\Work\demo'
Write-Output $path
~~~

PowerShell native commands có thêm rules truyền arguments khác giữa Windows PowerShell 5.1 và PowerShell 7, nhất là quote/backslash khi gọi executable ngoài. Đừng đồng nhất “PowerShell đọc string đúng” với “mọi native CLI nhận argv y hệt”.

## 12. PowerShell: `-Path`, `-LiteralPath` và wildcard

PowerShell filesystem provider thường cho `-Path` nhận wildcard patterns. Một path thật chứa dấu `[`, `]`, `*` hoặc `?` có thể bị diễn giải như pattern thay vì tên literal.

### Ví dụ

Giả sử file có tên:

~~~text
C:\Data\report[final].txt
~~~

Kiểm tra path literal:

~~~powershell
Test-Path -LiteralPath 'C:\Data\report[final].txt'
Get-Item -LiteralPath 'C:\Data\report[final].txt'
Get-Content -LiteralPath 'C:\Data\report[final].txt'
~~~

`-LiteralPath` nói rõ ký tự đặc biệt thuộc **tên file**, không phải wildcard. Nó không bảo đảm file tồn tại, có quyền đọc hoặc không bị thay đổi giữa phép kiểm tra và thao tác.

### `Join-Path`

~~~powershell
$base = 'C:\Data'
$child = 'reports\summary.txt'
$full = Join-Path -Path $base -ChildPath $child
~~~

`Join-Path` dùng rules provider/PowerShell để nối path. Không tự nghĩ một chuỗi bất kỳ có dấu `:` là Windows filesystem path: PowerShell còn có providers như `Env:` và `HKLM:`, vốn không phải directory trên ổ đĩa thông thường.

## 13. CMD: quote đường dẫn và expansion trong batch

Trong CMD, đường dẫn có khoảng trắng cần quoting:

~~~bat
type "C:\My Reports\monthly.txt"
~~~

Với biến:

~~~bat
set "REPORT_DIR=C:\My Reports"
type "%REPORT_DIR%\monthly.txt"
~~~

### Tại sao dùng `set "NAME=value"`?

Cú pháp này tránh vô tình đưa dấu cách cuối dòng vào value. Dấu quote **bọc toàn bộ assignment statement**, không phải một phần của value.

### Lưu ý với `%` và `!`

Trong batch/CMD, `%VAR%` expansion có thể diễn ra khi parse block `(...)`, gây hiện tượng giá trị cũ trong loop. `!VAR!` dùng delayed expansion khi bật, nhưng dữ liệu thực có dấu `!` cũng cần được xử lý cẩn thận.

### Không dùng Bash quote/escape trong CMD

Bash single quotes không nhất thiết tạo quoting theo CMD, và `\` không phải dấu escape phổ quát của CMD. Khi gọi executable native, phải kiểm tra cmd.exe parsing cộng thêm parser của command.

## 14. POSIX shell: quote path và xử lý glob

Một path nằm trong biến nên được quote:

~~~bash
file='./Data/Quarter 1 [draft].csv'
cat -- "$file"
~~~

Double quotes ngăn field splitting và pathname expansion trên nội dung biến trong shell POSIX-like. `--` có thể ngăn utility hiểu path bắt đầu `-` thành option **nếu utility đó hỗ trợ**.

### Khi truyền tên file bắt đầu bằng dấu trừ

~~~bash
cat -- ./-report.txt
~~~

Dùng `./` giúp đường dẫn không bắt đầu bằng `-`. Với utility không hỗ trợ `--`, cách prefix path thường hữu ích; còn với absolute path thì không bắt đầu `-`.

### Glob khác literal path

~~~bash
printf '%s\n' *.txt
~~~

`*.txt` là **shell glob pattern**. Nhưng:

~~~bash
pattern='*.txt'
printf '%s\n' "$pattern"
~~~

in chuỗi literal `*.txt`, không mở rộng thành danh sách file. Điều này quan trọng khi input của người dùng có ký tự `*` hoặc `?`.

### Đừng dùng `for f in $(ls ...)`

Command substitution cùng word splitting phá tên file chứa dấu cách/newline và có thể xử lý sai glob. Với Bash, loop theo glob hoặc dùng `find ... -print0`/`read -d ''` khi cần hỗ trợ tên file tùy ý và các tools tương thích.

## 15. Tên file có khoảng trắng, tab và newline

Trên nhiều Unix-like filesystems, tên file có thể chứa gần như mọi byte trừ NUL và `/`. Vì vậy filename có thể chứa khoảng trắng đầu/cuối, tab, quote, newline, backslash và colon.

### Hậu quả khi xử lý output dạng từng dòng

~~~bash
find . -type f | while IFS= read -r file; do
    printf 'file=%s\n' "$file"
done
~~~

Mẫu này **không an toàn cho mọi filename** nếu có newline: một dòng output của `find` không nhất thiết tương ứng một filename.

### Với GNU/Bash khi `find -print0` được hỗ trợ

~~~bash
while IFS= read -r -d '' file; do
    printf 'file=%q\n' "$file"
done < <(find . -type f -print0)
~~~

`-print0` phân tách entries bằng NUL và Bash `read -d ''` đọc đến NUL. `%q` là Bash `printf` extension hiển thị một representation đã shell-escape; không phải JSON/URL encoding.

### Giới hạn

Mẫu này dùng **Bash và utility hỗ trợ `-print0`**, không phải script `sh` POSIX portable hoàn toàn. Trong application, ưu tiên filesystem APIs trả structured filename values thay vì parse output `ls`/`find`.

## 16. Tên file trên Windows có những ràng buộc riêng

Trong Win32 path thông thường, những ký tự sau thường bị hạn chế trong tên file component:

~~~text
< > : " / \ | ? *
~~~

Có thêm restrictions đối với control characters, dấu cách/dấu chấm cuối trong nhiều Windows APIs, và reserved device names như:

~~~text
CON
PRN
AUX
NUL
COM1
LPT1
CON.txt
NUL.log
~~~

### Không đơn giản hóa quá mức

- NTFS có khả năng lưu vài tên mà Win32 normal path APIs xử lý khác trực giác.
- Colon có ý nghĩa trong drive prefix và NTFS alternate data streams.
- Windows path namespace và extended prefixes có normalization rules riêng.
- Network shares có thể có server-side constraints khác local NTFS.
- Tên case-only khác nhau có thể hợp lệ ở một số thư mục cấu hình đặc biệt nhưng lỗi trên máy khác.

**Thiết kế an toàn:** Với tên resources trong repository cross-platform, tránh reserved device names, trailing spaces/dots, các ký tự cấm và tên chỉ khác nhau về case.

## 17. Một quy ước tên file portable

Cho code/config assets của module, có thể định nghĩa:

~~~text
src/
  config/
    app-settings.json
  scripts/
    run-tests.sh
  data/
    sample-input.csv
~~~

Quy ước dự án:

- Chọn lowercase ASCII cho **tên kỹ thuật**, nhất quán khi tham chiếu.
- Dùng `-` hoặc `_` thay khoảng trắng nếu phù hợp.
- Không tạo `Report.csv` và `report.csv` trong cùng project.
- Không dựa vào trailing dot/space.
- Không dùng tên thiết bị Windows.
- Hạn chế path nesting quá sâu không cần thiết.
- Dùng path-building APIs thay vì nối chuỗi tùy tiện.
- Giữ **display names của người dùng** nguyên theo nghiệp vụ; không âm thầm lowercase/rename dữ liệu người dùng.

Các quy ước này giảm lỗi khi chuyển Linux ↔ Windows/macOS nhưng **không thay kiểm thử** trên filesystem đích.

## 18. “Giữ nguyên chữ hoa–thường” khác “phân biệt hoa–thường”

Có hai thuộc tính không được đánh đồng:

- **Case-preserving:** filesystem lưu tên file theo hình thức người dùng đặt, ví dụ hiển thị `Report.csv`.
- **Case-sensitive lookup:** khi mở `report.csv`, hệ thống có coi đó là tên **khác** `Report.csv` không?

Một filesystem có thể **case-preserving nhưng case-insensitive** trong tìm kiếm.

### Ví dụ

Nếu thư mục chứa `Report.csv`:

| Thao tác | Filesystem case-sensitive | Filesystem case-insensitive |
| --- | --- | --- |
| Mở `Report.csv` | Tìm đúng file | Tìm đúng file |
| Mở `report.csv` | Có thể không tìm thấy | Có thể tìm cùng file |
| Tạo thêm `report.csv` | Có thể tạo file thứ hai | Thường đụng tên file cũ |
| Liệt kê directory | Giữ tên thực tế | Thường vẫn hiện tên đã lưu |

Không suy khả năng case-insensitive từ việc Explorer/Finder hiển thị đúng chữ đã đặt: **case preservation** không chứng minh **case sensitivity**.

## 19. Các hệ điều hành và filesystem phổ biến

| Môi trường điển hình | Khuynh hướng thường gặp | Không nên coi là luật tuyệt đối |
| --- | --- | --- |
| Linux trên ext4 | Case-sensitive theo mặc định trong nhiều cấu hình | ext4 có những tính năng/cấu hình casefold; mount khác có rules khác |
| macOS trên APFS mặc định thường gặp | Case-preserving, case-insensitive | Có APFS case-sensitive volumes |
| Windows trên NTFS thông thường | Case-preserving, case-insensitive theo Win32 conventions | Windows/NTFS có hỗ trợ case-sensitive directories/lookup flags |
| WSL distro filesystem (ext4/VHDX) | Linux case-sensitive thông thường | Distro, mount và filesystem config có thể khác |
| WSL truy cập Windows drive qua `/mnt/c` | Thường chịu behavior của Windows/DrvFs | Per-directory case sensitivity và mount options ảnh hưởng |
| SMB/NFS/network share | Phụ thuộc server, filesystem và protocol/client | Không thể suy từ OS của client |
| Container volume/bind mount | Phụ thuộc filesystem phía dưới và mount | Container Linux không bảo đảm bind mount case-sensitive |

### Mô hình đúng

**Case sensitivity là thuộc tính của thao tác tra cứu trong filesystem/mount/API context**, không đơn giản là một Boolean gắn cố định với “Windows” hoặc “Linux”.

### Ví dụ bug trong CI

Repository có file `src/Config.json` nhưng code mở `src/config.json`. Trên nhiều Windows/macOS default volumes, nó có thể chạy; trên Linux ext4 CI, nó thường lỗi `ENOENT`. Sửa **tên tham chiếu đúng** thay vì thêm fallback lowercase/uppercase ngầm.

## 20. Git và lỗi tên chỉ khác case

Một repository được tạo trên filesystem phân biệt case có thể chứa:

~~~text
src/Config.ts
src/config.ts
~~~

Trên filesystem case-insensitive thông thường, hai path có thể **collision**, khiến checkout/build thất bại hoặc một file bị che.

### Vấn đề case-only rename

Một developer đổi `readme.md` thành `README.md` trong IDE nhưng Git trên máy case-insensitive có thể không nhận thay đổi tên như kỳ vọng, tùy index state và `core.ignorecase`.

### Cách xử lý an toàn

- Chuẩn hóa naming convention cho code/config assets.
- Không để repository đồng thời có names chỉ khác case.
- Kiểm tra case-only rename bằng Git status/diff trên máy được phép, có review.
- Nếu cần rename, dùng thao tác Git `git mv` theo quy trình, đôi khi đi qua tên trung gian để tránh filesystem/IDE caching.
- Không tự đổi `core.ignorecase` nhằm ép filesystem hỗ trợ điều không thể.
- Chạy build/test trên filesystem case-sensitive trong CI để phát hiện sai reference.

### `core.ignorecase` không thay hệ thống tệp

Git configuration này ảnh hưởng cách Git suy đoán/tracking tên file, **không biến một NTFS volume case-insensitive thành case-sensitive**, cũng không tự sửa imports sai chữ.

## 21. Import/module lookup có thể có rules case riêng

Không chỉ `open()` và `cat`: language runtimes và build tools cũng thường resolve paths khi import source files.

Ví dụ một import:

~~~javascript
import { settings } from "./Config.js";
~~~

Nếu file thật tên `config.js`, build trên Linux case-sensitive có thể lỗi dù máy Windows từng chạy.

### Một số lớp cần phân biệt

- Filesystem lookup.
- Module resolver của language/toolchain.
- Package manager và package registry naming.
- Path aliases/virtual filesystems.
- Cache của editor, bundler hoặc compiler.
- Build generated files với naming conventions riêng.

### Quy tắc

Nhập **chính xác chữ hoa/thường** của filename thực sự; dùng một convention nhất quán. Đừng để import resolution phụ thuộc vào việc local volume cho phép case-insensitive match.

## 22. Case-insensitive không đồng nghĩa “lowercase hai bên rồi so sánh”

Trong Unicode, case conversion có thể phức tạp:

- Một số ký tự có nhiều cách mapping.
- Lowercase/uppercase có thể thay số ký tự theo ngôn ngữ hoặc quy tắc Unicode.
- Locale ảnh hưởng một số cách chuyển case.
- Unicode normalization và case folding là **hai vấn đề khác nhau**.
- Filesystem lookup có thể dùng thuật toán riêng, không giống `string.toLowerCase()` trong runtime.

### Ví dụ

So sánh filenames bằng:

~~~python
left.lower() == right.lower()
~~~

không bảo đảm trả đúng **identity của hai filesystem entries** trên NTFS, APFS, ext4 hoặc SMB. Nếu mục tiêu là biết hai paths trỏ cùng file, cần OS filesystem identity/handle metadata sau khi mở path, với quyền và race conditions được xét.

### Không tự tạo bảo mật dựa trên lowercase

Một allowlist kiểu “lowercase user path rồi kiểm tra prefix string” dễ bị bypass bằng separator, `..`, symlink, Unicode hoặc filesystem-specific behavior. Sẽ có phần riêng về kiểm tra containment và path traversal.

## 23. Unicode normalization: cùng hiển thị nhưng khác mã ký tự

Một tên file chứa dấu có thể được biểu diễn bằng Unicode code points khác nhau. Ví dụ chữ `é` có thể biểu diễn bằng:

- **Precomposed:** U+00E9 (LATIN SMALL LETTER E WITH ACUTE).
- **Decomposed:** U+0065 (e) + U+0301 (COMBINING ACUTE ACCENT).

Hai chuỗi có thể **hiển thị gần như giống hệt** nhưng khác bytes/code points.

### Vì sao path không tìm thấy?

- Editor, archive tool hoặc source-control workflow có thể tạo/đọc filename theo normalization khác.
- Một filesystem/API có thể normalize trong lookup/storage; nơi khác có thể giữ khác biệt.
- macOS filesystems và các APIs đã có quy tắc riêng về Unicode normalization theo loại filesystem/version.
- Linux filenames thường được xử lý ở mức bytes với nhiều filesystems, nên hai chuỗi mã hóa khác nhau có thể là hai tên khác nhau.
- Windows APIs thường nhận UTF-16 strings; behavior lookup phụ thuộc filesystem, casefold và normalization rules.

### Quan sát qua Python (không đổi file)

~~~python
import unicodedata

precomposed = "\u00E9"
decomposed = "e\u0301"

print(precomposed == decomposed)  # False
print(unicodedata.normalize("NFC", decomposed) == precomposed)  # True
~~~

Đây là **so sánh chuỗi**, không chứng minh filesystem của máy lưu tên theo NFC. Phân biệt “đổi dạng Unicode cho dữ liệu text” với “rename file trên disk”.

### Quy tắc

Không đổi Unicode normalization của **mọi user filename** một cách lặng lẽ. Nếu cần một hệ thống canonical naming, thiết kế policy khi tạo entry, phát hiện collision và test trên filesystems đích.

## 24. Locale và case-insensitive matching trong shell

Bash globbing/pattern matching có thể chịu ảnh hưởng locale và shell options, trong khi filesystem lookup vẫn có rules riêng.

~~~bash
printf '%s\n' *.TXT
~~~

Trên một case-sensitive filesystem, pattern `*.TXT` thường không match `report.txt` chỉ vì chữ khác case, dù vẫn cần xem glob options như `nocaseglob` và locale behavior.

### Bash `nocaseglob` là gì?

Trong Bash, bật `shopt -s nocaseglob` có thể khiến shell glob match filenames không phân biệt case theo quy tắc shell. Nhưng:

- Không làm filesystem đổi semantics.
- Không buộc mọi external program mở tên file không phân biệt case.
- Có thể làm match nhiều files hơn dự kiến.
- Là một setting của Bash shell, không phải POSIX `sh` feature.
- Có thể gây tác dụng phụ nếu bật toàn script rồi không restore.

### Không nhầm string comparison với file lookup

~~~bash
[[ "Config" == "config" ]]
~~~

đây là so sánh chuỗi Bash, không mở file. PowerShell `-eq` mặc định có thể so sánh strings theo cách không phân biệt case, còn `-ceq` là case-sensitive comparison; điều này **không thay cách Windows filesystem tìm file**.

## 25. Symlink, junction và logical/physical path

Hai đường dẫn khác nhau có thể trỏ cùng một đối tượng:

~~~text
/project/current/config.json
/releases/v3/config.json
~~~

Nếu `/project/current` là symbolic link tới `/releases/v3`, cả hai có thể giải đến cùng file. Trên Windows, ngoài symbolic links còn có **junctions**, mount points và reparse points với semantics riêng.

### Logical vs physical cwd

Trong Bash:

~~~bash
pwd -L
pwd -P
~~~

- `-L` thường hiện logical path theo cách shell quản lý `PWD`, có thể giữ symlink components.
- `-P` yêu cầu physical path resolution của cwd theo OS/shell semantics.

Không coi output `pwd -P` là absolute canonical path an toàn cho **mọi file** khác mà bạn sẽ dùng.

### Các rủi ro

- Symlink có thể đổi target trong thời gian chương trình chạy.
- Symlink có thể vượt ra khỏi một directory được phép.
- Junction có thể trỏ tới volume/path khác.
- Một path string trông nằm trong directory tin cậy nhưng filesystem traversal thực lại đi nơi khác.
- Permission cần kiểm tra trên cả path components và target.

**Đừng dùng text prefix check** để suy file thật nằm trong parent directory, đặc biệt khi có symlink/junction hoặc untrusted path.

## 26. Lexical normalization khác filesystem resolution

Một path:

~~~text
/app/data/../config/settings.json
~~~

có thể được **lexically normalized** thành:

~~~text
/app/config/settings.json
~~~

Nhưng lexical simplification không phải lúc nào cũng tương đương việc OS đi qua các components nếu có symlinks.

### Một ví dụ khái niệm

Nếu `/app/data` là symlink tới `/mnt/shared`, thao tác đi vào `data/..` trên filesystem có thể không giống phép xóa text `data/..` theo từng library API hoặc khi path được resolve ở các bước khác nhau.

### Hai họ thao tác

- **Normalize/join text:** Dùng các quy tắc lexical, có thể không gọi filesystem.
- **Resolve/canonicalize:** Có thể truy vấn filesystem để theo symlink, absolute path và target tồn tại tùy API/flags.

### Đừng giả định `realpath`/`Path.resolve()` luôn có cùng behavior

Một số implementation cho phép đường dẫn chưa tồn tại; một số `strict` modes yêu cầu tồn tại; symlink loops, permission errors và race conditions ảnh hưởng kết quả. Hãy xác định API/version và mục đích.

## 27. Hai path strings khác nhau không chứng minh hai files khác nhau

Trên Unix-like, file hard links có thể chia sẻ inode trong cùng filesystem. Symlinks hoặc bind mounts có thể dẫn tới cùng dữ liệu qua paths khác. Trên Windows, hard links và reparse points cũng có thể làm nhiều names hướng đến một file.

### Khi cần biết hai path có cùng file không

Trong Python:

~~~python
from pathlib import Path

a = Path("data/report.csv")
b = Path("archive/latest.csv")

try:
    same = a.samefile(b)
    print("same file:", same)
except (OSError, FileNotFoundError) as exc:
    print("Could not compare file identities:", type(exc).__name__)
~~~

`samefile` dựa trên filesystem identity theo API phù hợp, chứ không so sánh lowercase path strings. Nó vẫn chịu file access errors và **TOCTOU**: object/links có thể bị thay sau khi kiểm tra.

### Vì sao case normalization không đủ?

Trên case-sensitive filesystem có thể tồn tại hai files `A.txt` và `a.txt`; ép lowercase sẽ coi chúng như nhau sai. Trên case-insensitive filesystem, một path có thể trỏ cùng file dù case khác. Và với symlinks/hard links, hai paths không giống nhau về chữ vẫn có thể cùng object.

## 28. Path traversal: `..` là dữ liệu có ý nghĩa, không chỉ text

Giả sử ứng dụng chỉ được đọc tệp trong:

~~~text
/srv/app/public/
~~~

nhưng nhận input `../secrets.txt` rồi nối vào base:

~~~text
/srv/app/public/../secrets.txt
~~~

Nếu ứng dụng không kiểm soát, filesystem có thể resolve path ngoài directory được phép.

### Những biến thể có thể gây khó

- `../` trong POSIX path.
- `..\` trong Windows path.
- Mixed separators và encoding qua URL layer.
- Absolute paths ghi đè base path.
- Symlinks/junctions nằm trong directory được cho phép.
- Double decoding URL percent-encoding trong nhiều tầng.
- Unicode, case-insensitive matching và path normalization không nhất quán.
- TOCTOU giữa validate rồi open.

### Không dùng giải pháp sai

~~~python
# Không dùng phép kiểm tra này làm security boundary:
if user_path.startswith("/srv/app/public/"):
    open(user_path)
~~~

`startswith` là so sánh ký tự, có thể bị lừa bởi `/srv/app/public-other`, `..`, symlinks và normalization.

### Một phần bài toán containment

Có thể làm path resolution và kiểm tra relative-to theo library, nhưng khi đối mặt với **untrusted input trên filesystem có thể bị thay đổi đồng thời**, cần OS APIs như directory handles/openat-family, flags chống symlink theo policy, sandbox/chroot/container phù hợp và phép mở file tại ranh giới tin cậy. `resolve()` rồi `open()` là hai bước nên vẫn có race.

**Mục tiêu:** Chọn resource bằng định danh/application API khi có thể, không cho dữ liệu không tin cậy tự do chỉ định filesystem path tuyệt đối.

## 29. Absolute-path override khi dùng path join

Một số path libraries có semantics: nếu component sau **là absolute path**, nó có thể thay thế những components trước.

Trong Python POSIX:

~~~python
from pathlib import Path

base = Path("/srv/app/uploads")
print(base / "photo.png")       # /srv/app/uploads/photo.png
print(base / "/etc/passwd")     # /etc/passwd
~~~

Trong Windows-style path parsing, drive/root components còn làm việc này phức tạp hơn.

### Vì sao liên quan bảo mật?

Nếu `filename` do user cung cấp có thể bắt đầu bằng `/` hoặc một Windows drive/UNC prefix, lời gọi join **không tự bảo đảm** kết quả nằm trong `base`.

### Hợp đồng đúng cho uploads

- Dùng một server-generated filename/identifier thay vì tin tên đường dẫn người dùng gửi.
- Nếu nhận filename của user, chỉ chấp nhận basename theo naming policy.
- Validate ký tự/length và các collisions theo target filesystem.
- Chặn separators/path components như `..`, absolute/drive/UNC forms.
- Xác minh containment ở OS boundary và quản lý symlink races nếu có attacker viết trong directory.
- Không suy security chỉ từ việc filename được lowercase/URL-decode.

## 30. `..` và symlink có thể thay đổi ý nghĩa một cách tinh vi

Về mặt lexical, `/a/link/../x` có vẻ rút gọn thành `/a/x`. Nhưng nếu `link` là symlink tới `/b/c`, việc kernel phân giải components và thao tác lexical có thể khác trong những ngữ cảnh nhất định.

### Quy tắc làm việc

- Dùng một API có semantics được tài liệu hóa: lexical normalize hay filesystem resolve?
- Không tự xóa chuỗi `../` bằng regex rồi coi path an toàn.
- Không dùng split path components rồi join mà không xử lý root/drive/UNC.
- Với security, dùng directory handles/capability-based access hoặc sandbox phù hợp.
- Với code không xử lý untrusted paths, vẫn phải test symlink behavior để tránh đọc nhầm config/data.

### Đối chiếu “thư mục dự án” và “path trên đĩa”

Một script có thể hiển thị cwd logical qua symlink, nhưng file open được resolve theo filesystem. Đừng build authorization chỉ từ shell `PWD` vì nó là một environment/shell value có thể không phản ánh resource identity cần bảo vệ.

## 31. Path separators trong URLs, JSON và regular expressions

Một chuỗi path có thể đi qua nhiều grammar:

~~~text
Windows path: C:\Work\data\file.txt
JSON string:  "C:\\Work\\data\\file.txt"
Regex source:  needs regex-specific escaping
URL path:     /files/report.txt
~~~

### JSON escaping không phải filesystem escaping

Trong JSON, `\` là escape character, do đó phải mã hóa nó thành `\\` khi muốn literal backslash. Khi JSON parser đọc xong, application string nhận lại `\`. Không thêm extra backslashes lần thứ hai nếu bạn đang dùng JSON serializer chuẩn.

### URL path không phải filesystem path

`https://example.invalid/a/b` có slash với ngữ nghĩa URL. `file://` URI có percent-encoding, authority và platform-specific mapping; không lấy URL path rồi truyền thẳng vào filesystem open mà không decode/validate theo hợp đồng và security policy.

### Regex cũng có metacharacters

Một path có `.`, `[`, `\` hoặc `?` khi được nhúng vào regular expression phải được regex-escape theo đúng runtime. Nhưng **đừng dùng regex chỉ để nối/so sánh filesystem paths** khi path libraries cung cấp APIs phù hợp.

## 32. Case collision trong archive và giải nén cross-platform

Một ZIP/TAR có thể chứa cả:

~~~text
docs/Guide.md
docs/guide.md
~~~

Trên case-sensitive filesystem, chúng có thể trở thành hai files. Trên case-insensitive target, chúng có thể collision hoặc một file ghi đè file kia tùy extractor/options.

### Những rủi ro khác

- Path traversal entries như `../../outside.txt`.
- Absolute path entries.
- Symlinks trỏ ngoài extract root.
- Filename encoding/normalization khác.
- Device files hoặc đặc tính metadata mà target OS không hỗ trợ.
- Tên reserved của Windows.
- Duplicate entries dù không khác case.

### Không tự extract nội dung chưa tin cậy bằng path join thô

Chọn thư viện extractor có hardening, kiểm tra entry names và containment theo target filesystem, hạn chế symlink/absolute entries. Nếu dùng cho backup/restore, cần một policy cụ thể cho collisions và tên không hợp lệ.

### Ý nghĩa với bài tính di động

Tính di động không chỉ là “script chạy được”; **dữ liệu tạo ra bởi script** cũng phải có filename/layout hợp lệ trên máy khác.

## 33. Python `pathlib`: dùng path object thay vì tự nối separator

Python `pathlib` cung cấp `Path` và các class path theo platform:

~~~python
from pathlib import Path

project = Path.cwd()
config = project / "config" / "app-settings.json"

print(config)
print(config.is_absolute())
print(config.parent)
print(config.name)
print(config.suffix)
~~~

Toán tử `/` ở đây là **path composition operator của Python**, không có nghĩa bạn đang truyền một slash cố định cho mọi OS. `Path` dùng concrete path flavor của platform đang chạy.

### Với Windows path được phân tích trên Linux

~~~python
from pathlib import PureWindowsPath, PurePosixPath

win = PureWindowsPath(r"C:\Work\app\config.json")
posix = PurePosixPath("/srv/app/config.json")

print(win.drive, win.root, win.name)
print(posix.parent)
~~~

`PureWindowsPath` và `PurePosixPath` giúp **parse và thao tác lexical** trên syntax của platform tương ứng, kể cả trên OS khác. Chúng **không tự mở được file Windows C: trên Linux**.

### Khi nào dùng `Path` hay `PureWindowsPath`?

- `Path`: làm việc với filesystem **hiện tại**, gọi `exists`, `open`, `resolve` khi có quyền.
- `PureWindowsPath`: phân tích/biến đổi đường dẫn Windows dưới dạng **dữ liệu**.
- `PurePosixPath`: phân tích/biến đổi POSIX paths dưới dạng dữ liệu.
- Không dùng `Path("C:\\...")` trên Linux rồi mong API truy cập một NTFS drive.

## 34. Python: xây path ổn định theo file/module

Nếu `src/main.py` cần đọc `config/app.json` ở project root:

~~~python
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "config" / "app.json"

with CONFIG_PATH.open("r", encoding="utf-8") as fh:
    content = fh.read()
~~~

Ví dụ giả định cấu trúc project chính xác như mô tả, file tồn tại và caller có quyền đọc.

### Vì sao không dùng `Path.cwd()`?

`cwd` phụ thuộc người gọi/IDE/CI/process launcher. `__file__` liên quan module code. Chọn base theo **hợp đồng ứng dụng**; một command-line tool chuyên làm việc với user workspace có thể cố ý dùng cwd thay vì project root.

### `resolve()` và quyền

`resolve()` có thể theo symlinks và tạo absolute path theo quy tắc/runtime; nếu filesystem thay đổi đồng thời, kết quả có thể không còn đúng khi dùng sau. Không coi `resolve()` là authorization check đủ cho untrusted file access.

## 35. Python: case sensitivity không nằm trong `Path` tự thân

~~~python
from pathlib import Path

target = Path("data/Report.csv")
print(target.exists())
~~~

Kết quả của `exists()` phụ thuộc **filesystem thực sự và quyền truy cập**, không chỉ Python class. `Path` không biến mọi filesystem thành case-insensitive.

### Cần phân biệt

- `str(target)`: chuỗi hiển thị path.
- `target.name`: lexical final component.
- `target.exists()`: kiểm tra resource qua filesystem (có thể chịu errors/races).
- `target.samefile(other)`: so filesystem identity nếu có thể.
- `target.resolve()`: xử lý absolute/symlink theo API, không chứng minh path an toàn.

### Check-then-use race

~~~python
if target.exists():
    with target.open("rb") as fh:
        data = fh.read()
~~~

Giữa `exists` và `open`, file có thể bị xóa/đổi. Trong nhiều trường hợp tốt hơn là **thử mở trực tiếp** và xử lý exception đúng như `FileNotFoundError`, `PermissionError` hoặc `OSError`, đặc biệt khi cần correctness dưới concurrent modifications.

## 36. Node.js `node:path` dùng flavor của OS đang chạy

Node.js có module `node:path`:

~~~javascript
const path = require("node:path");

const base = process.cwd();
const config = path.join(base, "config", "app.json");

console.log(config);
console.log(path.isAbsolute(config));
console.log(path.basename(config));
~~~

`path.join` nối/normalize theo platform của Node runtime. Đây là lựa chọn phù hợp khi app đang mở file trong filesystem **trên chính OS đó**.

### Phân tích Windows paths trên Linux

~~~javascript
const path = require("node:path");

const win = path.win32.parse("C:\\Work\\app\\config.json");
const posix = path.posix.parse("/srv/app/config.json");

console.log(win.root, win.base);
console.log(posix.dir, posix.base);
~~~

`path.win32` và `path.posix` có thể phân tích các syntax khác nhau như dữ liệu, không tự mount một filesystem remote.

### `path.sep` khác `path.delimiter`

~~~javascript
console.log(path.sep);       // directory separator theo platform
console.log(path.delimiter); // PATH list delimiter theo platform
~~~

Trên Windows thông thường `path.sep` là `\` và `path.delimiter` là `;`; trên POSIX là `/` và `:`. Hai thuộc tính này tương ứng đúng với phân biệt ở mục 3.

## 37. Node: `resolve`, `join` và file URL

Trong Node:

~~~javascript
const path = require("node:path");

const p1 = path.join("/srv/app", "config", "app.json");
const p2 = path.resolve("/srv/app", "config", "app.json");

console.log(p1, p2);
~~~

Hai API không đồng nhất: `resolve` thường tạo absolute path dựa vào process cwd khi cần và xử lý path segments từ phải sang trái theo platform rules; `join` kết hợp path segments/normalize theo semantics của nó.

### Đừng dùng URL `.pathname` trực tiếp như filesystem path

Trong ESM, module location là `import.meta.url` (file URL), có percent-encoding/URL semantics. Node có `fileURLToPath` để chuyển file URL thành filesystem path đúng platform:

~~~javascript
import { fileURLToPath } from "node:url";
import { dirname } from "node:path";

const filePath = fileURLToPath(import.meta.url);
const moduleDir = dirname(filePath);
~~~

Trên Windows, `fileURLToPath` xử lý drive/UNC và percent-encoded characters phù hợp hơn việc tự lấy `new URL(import.meta.url).pathname`.

### Ghi nhớ

- `process.cwd()` là working directory của process.
- `__dirname` tồn tại trong CommonJS modules, không tự có trong Node ESM.
- `path.join`/`path.resolve` không bảo đảm file tồn tại.
- `path.win32` parse Windows paths nhưng không biến Linux process thành Windows process.
- File URL phải được chuyển bằng API URL-to-path, không tự cắt prefix hoặc decode thủ công.

## 38. Bash: `realpath`, `readlink` và mức portable

Nhiều Linux systems có `realpath` và `readlink -f` để resolve paths, nhưng **flags/availability không đồng nhất** trên GNU, macOS và BSD.

~~~bash
realpath -- ./config/app.json
readlink -f -- ./config/app.json
~~~

Đây là minh họa cho implementations hỗ trợ options đó. Không mặc định mọi `realpath` đều chấp nhận `--` hoặc xử lý nonexistent targets giống nhau.

### Khi viết shell script dùng trên nhiều OS

- Xác định cụ thể target OS và shell: POSIX `sh`, Bash phiên nào, GNU/Linux hay macOS?
- Nếu phải resolve symlink chính xác, dùng thư viện xử lý path được tài liệu hóa thay vì tự ghép `cd`/`pwd`/`readlink` tùy tiện.
- Nếu chỉ cần lexical path, không cần truy cập filesystem để “canonicalize” vô điều kiện.
- `pwd -P` giúp quan sát physical cwd, nhưng không resolve mọi input file path khác.
- Không coi `realpath` là authorization check đủ khi có untrusted paths và TOCTOU.

## 39. PATH command lookup khác input file path lookup

~~~bash
mytool --version       # shell thường tìm name qua PATH/resolution
./mytool --version     # command có slash: dùng path chỉ định
~~~

### Những tầng độc lập

- Command name có thể trùng Bash alias/function/built-in.
- `PATH` là danh sách search directories; trên Windows CMD còn có `PATHEXT` theo rules riêng.
- POSIX execute bit, shebang interpreter hoặc mount `noexec` có thể ngăn chạy dù file hiện hữu.
- File input `./config.json` do application resolve dựa cwd; không được tìm qua PATH.
- Script chạy local nhờ tool trong profile không chứng minh CI/service cũng có cùng environment.

### Kiểm tra chỉ đọc

~~~bash
command -v mytool
type -a mytool
~~~

Trong PowerShell:

~~~powershell
Get-Command mytool -All -ErrorAction SilentlyContinue
~~~

Không dùng `which` như bằng chứng đầy đủ cho mọi shell aliases/functions.

## 40. PowerShell string case khác filesystem case

~~~powershell
'Report' -eq 'report'   # thường True: default case-insensitive
'Report' -ceq 'report'  # False: explicitly case-sensitive
~~~

Đây là **string comparisons**. Kết quả không chứng minh `Report.txt` và `report.txt` là cùng file trên filesystem đang truy cập.

PowerShell `Get-Item -LiteralPath` dùng provider context; `Env:`, registry providers và filesystem có những lookup rules khác nhau. Tính chất của một chuỗi string không tự cho biết identity của resource.

## 41. WSL: hai hệ thống đường dẫn trong một workflow

Trong WSL Linux shell thường gặp:

~~~text
/home/dev/project/config.json       Linux filesystem path
/mnt/c/Users/dev/project/file.txt  Windows drive mount
C:\Users\dev\project\file.txt     Windows syntax, không tự là Linux path
~~~

`/home/dev` thường trên Linux filesystem case-sensitive; `/mnt/c` có thể dựa trên NTFS/DrvFs và cấu hình case-sensitivity của Windows directory/mount. Cùng một Bash process có thể gặp **hai quy tắc lookup khác nhau**.

### Công cụ chuyển đổi

WSL có `wslpath` ở các setup hỗ trợ:

~~~bash
wslpath -w /home/dev/project
wslpath -u 'C:\Users\dev'
~~~

Các paths là minh họa. Không tự thay `C:\` bằng `/mnt/c/` trong mọi WSL installation: custom mounts, UNC và volume mappings có thể khác.

### Boundary của application

Khi Bash/WSL gọi một Windows executable, API và path mapping có thể đổi ở boundary WSL ↔ Win32. Hãy xác định **process thực tế thực hiện file I/O** trước khi chọn path syntax.

## 42. Container bind mount: host path khác container path

Host Windows có repository:

~~~text
C:\Users\dev\project
~~~

nhưng Linux container mount nó ở:

~~~text
/workspace
~~~

Application **trong container** có thể đọc `/workspace/config/app.json`, không tự đọc `C:\Users\dev\project\config\app.json`.

~~~mermaid
flowchart LR
    A["Host path C:\\Users\\dev\\project"] -->|"Bind mount mapping"| B["Container path /workspace"]
    B --> C["Linux app opens /workspace/config/app.json"]
~~~

### Các lỗi phổ biến

- Host path đúng nhưng target mount path sai.
- Build context/`WORKDIR` khác runtime cwd.
- Windows/macOS bind mount có case semantics phụ thuộc filesystem host.
- Container Linux image có files chỉ khác case mà host checkout không hỗ trợ.
- Host path có spaces nhưng shell quoting volume arguments sai.
- User/container permissions không cho đọc mount.

**Chẩn đoán:** Xác định hai endpoints của mount và process nào mở file. Không đưa host path vào application chỉ hiểu container namespace; không chạy privileged để chữa một lỗi path mapping.

## 43. CI matrix kiểm tra cross-platform paths

Một workflow GitHub Actions minh họa:

~~~yaml
name: Portable path checks
on: [push, pull_request]

jobs:
  paths:
    strategy:
      matrix:
        os: [ubuntu-latest, macos-latest, windows-latest]
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@v4
      - name: Check example path
        shell: pwsh
        run: |
          python -c 'import os; from pathlib import Path; print("separator:", os.sep); print("file exists:", Path("config/app-settings.json").exists())'
~~~

Khi áp dụng, xác nhận availability của Python/shell trên runner, pin actions/runtime theo security policy và kiểm tra đúng repo file layout.

### Vì sao matrix chưa chứng minh mọi filesystem?

- Windows directories có thể bật case-sensitive lookup.
- macOS volume có thể case-sensitive.
- WSL/containers/network shares có thể khác host runner.
- Checkout có thể thất bại vì repository chứa hai names khác case.
- Một path tồn tại ở runner không bảo đảm container app có cùng namespace.

## 44. Test path-building thay vì so sánh text đơn thuần

| Test | Input | Điều cần chứng minh |
| --- | --- | --- |
| Normal | `config/app.json` | Resolve đúng base |
| Dot components | `./config/app.json` | Normalize có chủ đích |
| Parent traversal | `../secret.txt` | Reject nếu untrusted |
| Absolute override | `/etc/passwd` hoặc `C:\Temp\x` | Không vượt base |
| Spaces | `Quarter 1.csv` | Không bị shell split |
| Wildcard literal | `report[final].txt` | Không bị glob expansion |
| Unicode | NFC/NFD variants | Quy tắc/behavior đích |
| Case mismatch | `Config.json` vs `config.json` | Fail/match theo filesystem được test |
| Windows reserved | `CON.txt` | Không vi phạm naming policy |
| Symlink | `data/link/other` | Containment theo OS boundary |
| UNC | `\\server\share\file` | Parse đúng Windows flavor |

Nếu kiểm tra path trên OS hiện tại, hãy thử thao tác filesystem thật và xử lý errors; nếu chỉ kiểm tra **Windows path data trên Linux**, dùng pure parser thay vì tưởng mình đã truy cập NTFS.

## 45. Tình huống A: import sai chữ hoa–thường trên Linux CI

Local Windows chạy được:

~~~javascript
import { settings } from "./Components/Config.js";
~~~

nhưng file tracked là:

~~~text
components/config.js
~~~

Linux CI báo module not found.

**Nguyên nhân ưu tiên:** Filesystem case-sensitive và module resolver không tìm được path đã viết. Sửa reference đúng tên file thay vì thay PATH hoặc bật global case-insensitive lookup.

**Bài học:** Build trên case-sensitive runner là phép thử quan trọng; khi repository có case-only duplicates, checkout trên case-insensitive host có thể lỗi trước khi chạy test.

## 46. Tình huống B: Git không nhận case-only rename

Developer đổi `readme.md` thành `README.md` nhưng `git status` không phản ánh đúng thay đổi trên một máy case-insensitive.

**Kiểm tra:** Xem Git index/worktree tên thật, các changes staged và rename detection. Có thể dùng `git mv` qua một **tên trung gian** đã review rồi rename đích để index nhận đúng. Xác minh commit cuối cùng bằng CI case-sensitive.

**Không làm:** Thay `core.ignorecase` rồi suy rằng filesystem sẽ lưu được hai files chỉ khác case hoặc mọi collaborator checkout thành công.

## 47. Tình huống C: path có spaces và wildcard

Bash script:

~~~bash
file="./reports/Quarter 1 [draft].csv"
cat $file
~~~

có thể chia `$file` thành nhiều arguments và glob-expand bracket expression.

**Sửa:**

~~~bash
cat -- "$file"
~~~

Trong PowerShell, khi tên chứa `[`/`]` và cmdlet có tham số phù hợp, dùng `-LiteralPath`. Đừng đổi tên user files chỉ để né lỗi quoting.

## 48. Tình huống D: Windows drive-relative path

Config ghi:

~~~text
C:reports\out.csv
~~~

người viết nghĩ nó là:

~~~text
C:\reports\out.csv
~~~

Nhưng path thứ nhất là **drive-relative** theo current directory trên drive C ở những Win32 contexts. Kết quả có thể đổi theo process/launcher.

**Sửa:** Nếu cần absolute path, dùng drive + root rõ ràng hoặc xây từ một base đã định nghĩa. Không kiểm tra absolute path bằng regex chỉ tìm `C:`.

## 49. Tình huống E: WSL đọc file qua mount

Một script Bash trong WSL mở:

~~~text
/mnt/c/Repo/Data/report.csv
~~~

nhưng file thật trên Windows được hiển thị là `Report.csv`. Tại một mount case-insensitive nó có thể hoạt động; tại một WSL Linux ext4 path khác nó có thể lỗi.

**Không suy “Bash luôn phân biệt chữ hoa” hay “Windows luôn không phân biệt”.** Xác định filesystem/DrvFs mount và per-directory case-sensitivity; sửa code tham chiếu đúng case.

## 50. Tình huống F: cùng path string nhưng app chạy trong container

CI truyền config host:

~~~text
C:\Users\dev\repo\config.json
~~~

cho Linux process trong container, vốn chỉ có mount `/workspace/config.json`.

**Nguyên nhân:** Path namespace khác. Không phải lỗi thiếu quyền chỉ vì file host tồn tại.

**Sửa:** Truyền path **bên trong container**, xác nhận mount mapping và cwd của process. Nếu path đến từ app config, đặt config theo environment đích thay vì hard-code laptop path.

## 51. Bài tập thực hành có đáp án

Các bài sau là bài phân tích hoặc thao tác **chỉ đọc** trên dữ liệu mẫu, không yêu cầu đổi quyền filesystem, rename hàng loạt, thay Git config hoặc chạy lệnh trên host ngoài phạm vi được phép. Cần chọn shell/OS đúng với mỗi ví dụ; không lấy kết quả trên một volume để suy quy tắc của mọi volume.

### Bài 1 — Hai loại separator

**Câu hỏi:** `/` và `:` trong Unix `PATH=/usr/local/bin:/usr/bin` cùng mang ý nghĩa gì?

**Đáp án:** `/` phân tách **thành phần của một directory path**; `:` phân tách **các entries trong PATH**. Không được dùng lẫn.

### Bài 2 — Windows PATH

**Câu hỏi:** Tại sao Windows `PATH=C:\Tools;C:\Windows` không split bằng dấu `:`?

**Đáp án:** `;` là delimiter giữa PATH entries trên Windows thông thường, còn `:` thuộc drive prefix như `C:`.

### Bài 3 — Path tuyệt đối POSIX

**Câu hỏi:** `/srv/app/config.json` và `./config.json` khác thế nào?

**Đáp án:** Dạng đầu absolute từ POSIX root; dạng sau relative theo cwd process.

### Bài 4 — `C:foo`

**Câu hỏi:** Trên Windows `C:foo` có đồng nghĩa `C:\foo` không?

**Đáp án:** Không. `C:foo` drive-relative; `C:\foo` drive-root absolute.

### Bài 5 — Root mà không có drive

**Câu hỏi:** `\reports\file.txt` trong một Win32 context có nghĩa gì?

**Đáp án:** Rooted path theo **current drive** ở những API hỗ trợ; chưa chỉ định drive C hay D.

### Bài 6 — UNC

**Yêu cầu:** Cho một ví dụ UNC có server, share, filename.

**Đáp án:** `\\fileserver\reports\annual.csv`. Nó khác POSIX path `/fileserver/reports/annual.csv` nếu không có mount network tương ứng.

### Bài 7 — Windows slash

**Câu hỏi:** Có phải `C:/Data/file.txt` luôn sai trên Windows?

**Đáp án:** Không. Nhiều Win32 APIs chấp nhận forward slash trong một số context, nhưng không portable cho mọi native tools/extended paths; CMD có `/` option syntax.

### Bài 8 — Backslash trong Bash

**Tình huống:** `C:\Work\demo` được gõ unquoted trong Bash. Có bảo toàn backslash như Windows path không?

**Đáp án:** Không bảo đảm. Bash có backslash escaping. Đặt thành literal dữ liệu bằng single quotes `'C:\Work\demo'`; consumer vẫn phải hiểu Windows syntax.

### Bài 9 — PowerShell literal path

**Yêu cầu:** Kiểm tra file có tên `report[final].txt` theo đúng ký tự trong PowerShell.

**Đáp án:**

~~~powershell
Test-Path -LiteralPath '.\report[final].txt'
~~~

`-LiteralPath` tránh wildcard interpretation do cmdlet provider.

### Bài 10 — Bash path có spaces

**Yêu cầu:** Đọc `$file` có giá trị `./Quarter 1.csv` mà không tách arguments.

**Đáp án:**

~~~bash
cat -- "$file"
~~~

`--` chỉ có tác dụng với utilities hỗ trợ; double quotes mới là điểm giữ một argument.

### Bài 11 — CMD path có spaces

**Yêu cầu:** Đọc file `C:\My Reports\monthly.txt` trong CMD.

**Đáp án:**

~~~bat
type "C:\My Reports\monthly.txt"
~~~

### Bài 12 — Glob và literal

**Câu hỏi:** `printf '%s\n' *.txt` khác gì `pattern='*.txt'; printf '%s\n' "$pattern"`?

**Đáp án:** Trường hợp đầu có thể glob-expand vào matching filenames; trường hợp sau in string literal `*.txt`.

### Bài 13 — Filename có newline

**Câu hỏi:** `find . -type f | while read line` có xử lý đúng mọi POSIX filename không?

**Đáp án:** Không. Filename có newline phá line-based protocol. Dùng filesystem API hoặc NUL-delimited `find -print0` và reader tương thích.

### Bài 14 — Case-preserving

**Câu hỏi:** Filesystem hiển thị tên `Report.csv` đúng chữ đã đặt có chứng minh nó phân biệt chữ hoa–thường không?

**Đáp án:** Không. Nó có thể case-preserving nhưng case-insensitive trong lookup.

### Bài 15 — ext4 và APFS

**Câu hỏi:** Tại sao `config.json` có thể được mở bằng tên `Config.json` trên máy này mà không được trên máy kia?

**Đáp án:** Filesystem/mount lookup có case-sensitivity khác. ext4/Linux thường case-sensitive; APFS/macOS default nhiều nơi case-insensitive nhưng có thể cấu hình case-sensitive.

### Bài 16 — NTFS case

**Câu hỏi:** Có thể nói “Windows NTFS luôn không phân biệt hoa–thường” không?

**Đáp án:** Không. Windows/NTFS thường case-insensitive theo mặc định trong nhiều Win32 contexts, nhưng hỗ trợ case-sensitive directories/lookup tùy cấu hình.

### Bài 17 — Git case collision

**Tình huống:** Repo có `Config.ts` và `config.ts`. Rủi ro cross-platform?

**Đáp án:** Checkout/build trên case-insensitive volume có thể collide. Sửa naming convention/repository structure; không dựa vào `core.ignorecase` để biến filesystem thành case-sensitive.

### Bài 18 — Git case-only rename

**Câu hỏi:** `readme.md` → `README.md` không được Git nhận đúng ở một máy. Nên làm gì?

**Đáp án:** Kiểm tra index/worktree/`git status`, dùng rename workflow được review (có thể qua tên trung gian), rồi xác minh commit và checkout trên CI case-sensitive.

### Bài 19 — Import case mismatch

**Tình huống:** File `components/button.js`, code import `Components/Button.js`, Linux CI lỗi.

**Đáp án:** Sửa import path **khớp exact case của filename tracked**. Không tự bật glob case-insensitive để che module resolution bug.

### Bài 20 — String comparison

**Câu hỏi:** Trong PowerShell, `'A' -eq 'a'` có thể true; kết luận hai file `A` và `a` là một được không?

**Đáp án:** Không. String operator case-insensitive mặc định không chứng minh filesystem identity; `-ceq` chỉ đổi cách so sánh chuỗi.

### Bài 21 — Unicode trông giống nhau

**Câu hỏi:** `é` mã U+00E9 và `e` + U+0301 có cùng chuỗi code points không?

**Đáp án:** Không. Chúng có thể hiển thị giống nhau nhưng khác representation. Normalization có thể làm text tương đương; không suy filesystem storage behavior từ riêng phép normalize string.

### Bài 22 — Normalize không đồng nghĩa rename

**Câu hỏi:** `unicodedata.normalize("NFC", path)` có tự đổi tên file trên disk không?

**Đáp án:** Không. Đó là phép biến đổi string. Rename và giải quyết collision là thao tác filesystem khác.

### Bài 23 — Bash `nocaseglob`

**Câu hỏi:** Bật `nocaseglob` có biến ext4 thành case-insensitive không?

**Đáp án:** Không. Nó thay Bash glob matching, không thay filesystem lookup của external programs.

### Bài 24 — Symlink

**Tình huống:** `/app/current` symlink tới `/releases/v2`. Hai đường dẫn khác chữ có thể cùng file không?

**Đáp án:** Có. Symlink/hard links/bind mounts có thể tạo nhiều paths đến một object; string comparison không chứng minh identity.

### Bài 25 — Logical/physical cwd

**Yêu cầu:** Trong Bash, xem logical và physical cwd.

**Đáp án:**

~~~bash
pwd -L
pwd -P
~~~

Đừng dùng chúng làm authorization cho mọi file khác.

### Bài 26 — Python `Path.samefile`

**Yêu cầu:** Kiểm tra hai paths có thể trỏ tới cùng file bằng Python.

**Đáp án:**

~~~python
from pathlib import Path
print(Path("a.txt").samefile(Path("b.txt")))
~~~

Có thể ném `OSError` khi không truy cập được và kết quả không chống TOCTOU.

### Bài 27 — Traversal

**Tình huống:** App nối `base=/srv/app/public` với user input `../secret.txt`. Có đủ an toàn không?

**Đáp án:** Không. Cần giới hạn resource, validation và OS-level containment khi xử lý untrusted paths.

### Bài 28 — Absolute override

**Câu hỏi:** `Path("/srv/app") / "/etc/passwd"` của Python POSIX có ở dưới `/srv/app` không?

**Đáp án:** Không. Absolute right-side segment có thể thay base.

### Bài 29 — Prefix security

**Câu hỏi:** `user_path.startswith("/srv/app/public")` đủ để chặn path traversal chưa?

**Đáp án:** Không. `/srv/app/public-other`, `..`, symlink/junction và races có thể bypass.

### Bài 30 — Archive collision

**Tình huống:** ZIP có `Guide.md` và `guide.md`. Vì sao giải nén trên Windows/macOS có thể lỗi?

**Đáp án:** Case-insensitive target có thể collide; extractor còn phải chặn absolute/traversal/symlink entries và xử lý reserved names.

### Bài 31 — Python `PureWindowsPath`

**Yêu cầu:** Parse Windows path trên Linux mà không mở filesystem.

**Đáp án:**

~~~python
from pathlib import PureWindowsPath
p = PureWindowsPath(r"C:\Work\demo\file.txt")
print(p.drive, p.root, p.name)
~~~

Đây là lexical parsing; Linux không tự có drive C:.

### Bài 32 — Python `Path`

**Yêu cầu:** Xây path config từ cwd theo OS hiện tại.

**Đáp án:**

~~~python
from pathlib import Path
config = Path.cwd() / "config" / "app.json"
~~~

CWD phải là base được ứng dụng tài liệu hóa, không mặc định nơi chứa script.

### Bài 33 — Python `__file__`

**Câu hỏi:** Vì sao đọc `./config.json` trong Python script từ IDE/CI có thể sai?

**Đáp án:** `./` giải theo cwd, không luôn theo script directory. Dùng `Path(__file__).resolve().parent` nếu resource được định nghĩa cạnh file code; xử lý symlink/version semantics.

### Bài 34 — Node `path.sep`

**Câu hỏi:** `path.sep` khác `path.delimiter` gì?

**Đáp án:** `sep` là directory separator theo OS; `delimiter` là PATH-list separator. Trên Windows thường `\`/`;`, POSIX `/`/`:`.

### Bài 35 — Node Windows parsing

**Yêu cầu:** Parse `C:\Work\app.json` trong Node chạy Linux.

**Đáp án:**

~~~javascript
const path = require("node:path");
console.log(path.win32.parse("C:\\Work\\app.json"));
~~~

Không có nghĩa Node Linux process đọc được path Windows trên host.

### Bài 36 — File URL

**Câu hỏi:** Vì sao Node ESM không nên lấy trực tiếp `new URL(import.meta.url).pathname` làm Windows filesystem path?

**Đáp án:** File URL có percent-encoding/drive/UNC semantics. Dùng `fileURLToPath(import.meta.url)` để chuyển đúng.

### Bài 37 — WSL mounts

**Câu hỏi:** Bash trong WSL đọc `/home/dev/A.txt` và `/mnt/c/Repo/A.txt` có chắc cùng case rules không?

**Đáp án:** Không. Filesystem Linux và DrvFs/NTFS mount có cấu hình khác, kể cả per-directory case-sensitivity.

### Bài 38 — Container path

**Tình huống:** Host Windows path `C:\Repo\config.json` được truyền vào Linux container, nhưng file được mount thành `/workspace/config.json`.

**Đáp án:** App container phải dùng `/workspace/config.json`. Cần xác minh mount mapping và cwd; không trộn host/guest namespace.

### Bài 39 — Command vs input path

**Câu hỏi:** `mytool` command not found và `mytool --config ./missing.json` báo file missing có cùng hướng sửa PATH không?

**Đáp án:** Không. Trường hợp đầu liên quan command lookup; thứ hai liên quan đường dẫn input do application resolve.

### Bài 40 — Chẩn đoán tối thiểu

**Yêu cầu:** Nêu ít nhất sáu dữ kiện trước khi kết luận lỗi “file not found” do case.

**Đáp án:** Cần biết OS, shell, exact path string/encoding, cwd, absolute base, filesystem/mount case rules, symlinks/permissions, launcher/container namespace, file tồn tại/đã checkout hay chưa và error/exit status. Không suy từ thông báo đơn lẻ.

## 52. Checklist thiết kế đường dẫn portable

- [ ] Tôi phân biệt filesystem path, URL, shell command name và resource identifier.
- [ ] Tôi biết shell parser, path API và filesystem là ba lớp khác nhau.
- [ ] Tôi biết dấu `/` hoặc `\` phân tách path components, khác PATH-list delimiter.
- [ ] Tôi dùng `:` nối PATH trên POSIX và `;` trên Windows khi phù hợp.
- [ ] Tôi phân biệt absolute/relative/rooted/drive-relative path.
- [ ] Tôi không coi `C:foo` tương đương `C:\foo`.
- [ ] Tôi biết `\foo` trong Windows có thể rooted theo current drive.
- [ ] Tôi nhận diện UNC `\\server\share\path` và không tự biến nó thành POSIX mount.
- [ ] Tôi không thêm `\\?\` để chữa tùy tiện mọi lỗi path.
- [ ] Tôi không mặc định `C:/...` được mọi Windows CLI/API xử lý giống nhau.
- [ ] Tôi biết cwd của process không tự bằng script directory.
- [ ] Tôi phân biệt home directory, project root và current working directory.
- [ ] Tôi đặt base path rõ cho application và kiểm thử từ cwd khác.
- [ ] Tôi quote `"$path"` trong Bash khi path là một argument.
- [ ] Tôi phân biệt Bash backslash escaping và Windows backslash separator.
- [ ] Tôi không dùng CMD `%VAR%` quoting syntax trong Bash/PowerShell.
- [ ] Tôi dùng `-LiteralPath` của PowerShell khi filename chứa wildcard characters.
- [ ] Tôi phân biệt literal filename với glob/regex patterns.
- [ ] Tôi không parse output `ls`/`find` bằng dòng khi filename có thể có newline.
- [ ] Tôi dùng filename APIs hoặc NUL-delimited protocol khi cần.
- [ ] Tôi biết Windows Win32 hạn chế một số ký tự và device names.
- [ ] Tôi tránh `CON`, `NUL`, `AUX`, `COM1` và tên reserved khác trong assets.
- [ ] Tôi không tạo paths cross-platform có trailing spaces/dots.
- [ ] Tôi hiểu case-preserving khác case-sensitive lookup.
- [ ] Tôi không đồng nhất case sensitivity với tên OS.
- [ ] Tôi biết ext4, NTFS, APFS, WSL/DrvFs và network shares có thể khác.
- [ ] Tôi giữ exact case của imports/file references trong repository.
- [ ] Tôi tránh hai filenames chỉ khác case trong cùng portable project.
- [ ] Tôi kiểm tra Git index/worktree khi thực hiện case-only rename.
- [ ] Tôi không dùng `core.ignorecase` để thay đổi filesystem semantics.
- [ ] Tôi phân biệt Unicode normalization và case folding.
- [ ] Tôi không tự lowercase mọi user file path khi chưa có naming policy.
- [ ] Tôi biết symlink/junction/hard link có thể làm hai paths cùng file.
- [ ] Tôi phân biệt lexical normalization với filesystem resolution.
- [ ] Tôi không dùng lowercase string comparison để suy filesystem identity.
- [ ] Tôi dùng `Path.samefile`/file identity API khi cần so cùng object.
- [ ] Tôi hiểu TOCTOU giữa validate/resolve và open.
- [ ] Tôi không dùng `startswith(base)` làm security boundary cho untrusted path.
- [ ] Tôi nhận diện `..`, absolute override, symlink và archive traversal.
- [ ] Tôi thiết kế file access với directory/handle containment phù hợp policy.
- [ ] Tôi chọn Python `Path` cho current OS filesystem và `PureWindowsPath` khi parse Windows syntax dạng data.
- [ ] Tôi không dùng Python `Path("C:\\...")` trên Linux rồi mong mở Windows drive.
- [ ] Tôi hiểu Python `resolve()` không tự cấp quyền hay bảo đảm containment.
- [ ] Tôi phân biệt Node `path.sep` và `path.delimiter`.
- [ ] Tôi biết `path.win32`/`path.posix` phân tích grammar chứ không mount file.
- [ ] Tôi chuyển Node ESM file URL bằng `fileURLToPath` khi cần file path.
- [ ] Tôi kiểm tra `realpath`/`readlink` flags trước khi dùng trên GNU/macOS/BSD.
- [ ] Tôi phân biệt command name PATH lookup với input file resolution.
- [ ] Tôi không dùng `which` như kiểm tra đầy đủ alias/function/built-in.
- [ ] Tôi hiểu WSL Linux filesystem và Windows mount có thể có case rules khác.
- [ ] Tôi không tự đổi mọi `C:\...` thành `/mnt/c/...` không xét mount.
- [ ] Tôi phân biệt host path và container mount target path.
- [ ] Tôi không dùng container/CI PATH để chữa lỗi resource path sai.
- [ ] Tôi kiểm tra Git checkout và imports trên case-sensitive CI runner.
- [ ] Tôi có matrix Linux/macOS/Windows khi dự án yêu cầu đa OS.
- [ ] Tôi biết một runner OS không đại diện mọi filesystems/mounts.
- [ ] Tôi test spaces, wildcard, Unicode, case, reserved names và UNC.
- [ ] Tôi xác định exact path, cwd, filesystem và lỗi thao tác trước khi sửa.
- [ ] Tôi không sửa permission, rename dữ liệu hoặc thay Git config theo suy đoán.
- [ ] Tôi có thể giải thích vì sao cùng một path string có thể nghĩa khác giữa hai OS.

## 53. Ghi nhớ

**Đường dẫn không chỉ là một chuỗi có dấu gạch chéo.** Cần phân biệt cú pháp của shell, semantics của path API và quy tắc lookup của filesystem. Unix-like thường dùng `/` cho directory separator và `:` cho PATH list; Windows thường dùng `\` cho path components, `;` cho PATH entries, có drive prefixes, drive-relative paths, UNC và các namespace đặc biệt. Dấu `/` đôi khi hợp lệ trong Windows APIs nhưng không phải một phép đổi chung cho mọi command hay path type. CWD, script directory, home và project root là các base khác nhau.

**Quy tắc hoa–thường thuộc filesystem/mount/API context.** ext4/Linux thường case-sensitive; NTFS/Windows thường case-preserving nhưng case-insensitive trong nhiều Win32 contexts; APFS/macOS hay được format case-insensitive nhưng cũng có case-sensitive volumes; WSL, SMB, bind mounts và Windows per-directory settings có thể khác. Hai tên chỉ khác chữ hoa có thể là hai files hoặc collision tùy nơi. Đừng dùng lowercasing như một phép xác định cùng file hoặc như giải pháp cho Git import mismatch.

**Ký tự đặc biệt là vấn đề của cả shell lẫn filesystem.** Bash backslash và quoting, PowerShell `-LiteralPath`, CMD percent expansion, globbing, dấu cách, newline và Unicode normalization đều có thể làm dữ liệu bị đọc sai trước cả khi hệ điều hành mở file. Nên truyền path như một argument đã được quote hoặc dùng API structured; không parse filenames từ output `ls` theo dòng khi cần hỗ trợ tên bất kỳ. Không tự làm mất tên nguyên gốc của người dùng để chữa bug trong chương trình.

**Path composition và path identity là hai việc khác nhau.** `pathlib.Path`, `PureWindowsPath`, Node `path.join`, `path.win32`, `fileURLToPath` giúp diễn giải đúng loại path và platform. Lexical normalization khác filesystem resolution; symlink/junction/hard link có thể tạo nhiều paths cho cùng object. Với input không tin cậy, path traversal, absolute override và TOCTOU khiến so sánh string prefix không đủ để bảo vệ directory root; cần chính sách resource access và OS-level containment thích hợp.

**Cách làm portable là thiết kế hợp đồng rõ và kiểm thử trên đích thực.** Chọn một base path có chủ đích, dùng path-building APIs, nhất quán chữ hoa/thường trong repository, tránh Windows reserved filenames và case-only duplicates, xác định host/container/WSL path namespaces, và kiểm tra trên Linux/macOS/Windows khi dự án yêu cầu. Khi báo “file not found”, hãy tìm **exact path bytes/Unicode, cwd, OS/shell, mount/filesystem, symlink, permissions và command/file lookup type** trước khi sửa. Đó là nền tảng cho shell automation dễ kiểm tra và không phụ thuộc ngẫu nhiên vào máy phát triển.





