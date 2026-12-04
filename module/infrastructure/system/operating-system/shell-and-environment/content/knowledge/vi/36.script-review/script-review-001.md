# Kiểm tra shell, phiên bản và nền tảng mục tiêu

> **Chương:** Đánh giá script  
> **Mô-đun:** OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT — làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát; thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

## 1. Vị trí của bài trong quy trình đánh giá script

Khi nhận một script trong pull request, câu hỏi đầu tiên không phải chỉ là “nó có chạy trên máy tác giả không?”, mà là **“ngôn ngữ shell nào sẽ thực thi script này, với phiên bản nào, trên hệ điều hành và bộ công cụ nào?”**. Nếu chưa trả lời, reviewer rất khó đánh giá đúng cú pháp, quoting, options, các lời gọi bên ngoài và phương thức báo lỗi.

Ví dụ, đoạn `[[ -f "$path" ]]` có thể hợp lệ trong Bash nhưng không phải cú pháp POSIX `test`; `sed -i` có biến thể GNU/BSD; `$LASTEXITCODE` là biến của PowerShell chứ không phải Bash. Cùng một tệp có thể chạy được khi gọi `bash file.sh` nhưng thất bại khi CI gọi `sh file.sh`.

Sau bài học, bạn sẽ:

1. Đọc được **contract thực thi**: shell, interpreter executable, phiên bản tối thiểu, OS và toolchain.
2. Kiểm tra shebang, tên extension, launcher, môi trường CI và quyền execute mà không nhầm chúng với nhau.
3. Phân biệt **POSIX sh**, Bash/dash/ash/ksh/zsh và PowerShell; hiểu giới hạn của câu “portable”.
4. Phát hiện phiên bản tối thiểu cần thiết từ construct thực tế thay vì đoán theo đuôi file.
5. Tách lỗi **cú pháp shell** khỏi lỗi utility GNU/BSD/BusyBox, đường dẫn, locale, encoding, quyền và process model.
6. Đề xuất sửa đổi đủ nhỏ, có lý do, hoặc yêu cầu tác giả ghi rõ nền tảng không hỗ trợ.
7. Đòi hỏi bằng chứng gồm syntax check, behavior tests và môi trường thử đúng target trước khi approve.
8. Ghi review comment dễ hành động: **finding → impact → target → đề xuất → bằng chứng cần thêm**.

**Phạm vi:** Đây là hướng dẫn *đánh giá script*, không phải giấy chứng nhận mọi phiên bản shell/OS đều tương thích. Những ví dụ có dạng minh họa cần được chạy trong **môi trường kiểm thử được phép** với dữ liệu giả, không dùng credentials hay tập tin production.

## 2. Bản đồ ranh giới: script không chạy trong chân không

~~~text
Tệp source + cách gọi
        |
        v
Launcher: terminal / cron / CI / systemd / Task Scheduler / application
        |
        +--> Interpreter thực sự: sh / bash / pwsh / powershell.exe / ...
        |          |
        |          +--> phiên bản + options + startup/profile mode
        |
        +--> CWD, PATH, environment, locale, identity, arguments
        |
        v
Shell parse source, expansions, redirections
        |
        v
Utilities/native executables: grep/sed/find/git/python/...
        |
        v
OS + filesystem + process/permission model
        |
        v
Exit status + stdout/stderr + file/network side effects
~~~

Reviewer phải biết lỗi ở **lớp nào**. Không gắn nhãn “script không portable” chung chung khi bản chất là `grep -P` chưa được cài, hay CWD trong service không giống máy developer.

| Trường | Câu hỏi review | Ví dụ bằng chứng |
|---|---|---|
| Interpreter | Ai thực sự parse tệp? | Lệnh chạy trong CI và resolved executable path. |
| Version | Các tính năng cần từ phiên bản nào? | Bash associative arrays cần Bash 4+. |
| OS | Host là Linux, macOS, Windows native hay WSL? | Required target matrix và runner. |
| Utilities | Tool nào được gọi, flags có thuộc POSIX không? | `sed` GNU/BSD, `find`/`date` options. |
| Runtime | CWD/PATH/locale/home/permissions được cấp ra sao? | Runner config và log đã lọc. |
| Behavior | Kết quả đúng như giao thức không? | Assertions cho mã thoát, streams và effects. |

## 3. Viết ra phạm vi hỗ trợ trước khi đọc từng dòng code

### 3.1. Một tuyên bố tương thích có thể kiểm chứng

~~~text
Executable: scripts/export-report.sh
Interpreter: POSIX /bin/sh
Target OS: Debian Linux + Alpine Linux + macOS runner đã công bố
External tools: POSIX printf, test, sed, grep, sort
Input: UTF-8 text, file names may contain spaces
CWD: project root do caller chỉ định
Exit: 0 success, 2 usage error, nonzero on I/O failure
Unsupported: Windows native without a POSIX shell environment
Evidence: syntax + contract tests under each required target
~~~

Một contract khác cũng có thể hợp lệ:

~~~text
Executable: scripts/build.bash
Interpreter: Bash >= 4.0
Target OS: Linux x86_64/arm64 images đã pin có Bash 4+
External tools: GNU coreutils theo version đã duyệt
Unsupported: macOS system Bash 3.x, /bin/sh (dash/ash), PowerShell
Evidence: Bash minimum-version CI job + production image tests
~~~

Và một ví dụ cho PowerShell:

~~~text
Executable: scripts/publish.ps1
Interpreter: PowerShell 7+
Target OS: Windows Server và Linux runner đã xác minh
External tools: git + CLI triển khai được pin version
Execution: pwsh -NoProfile -File scripts/publish.ps1
Unsupported: Windows PowerShell 5.1 nếu chưa có job test riêng
Evidence: Pester + native process/exit contract tests
~~~

Không có nghĩa Bash “kém portable” hơn POSIX ở mọi tình huống. Nếu dự án đã quản lý Bash 5.x trên mọi runner, sử dụng Bash arrays có thể **rõ ràng và an toàn hơn** ép một tập arguments vào chuỗi shell tự ghép. Review phải dựa trên contract thực tế.

### 3.2. Đừng tự điền các giả định còn thiếu

Nếu PR chỉ ghi “works on Linux/macOS”, hãy hỏi **OS phiên bản nào, shell gọi từ đâu, shell version nào, external utility nào**. Nếu repo/CI chưa nêu target, người review nên ghi **contract chưa được xác lập**, không tự suy Linux luôn có Bash hay macOS có GNU sed.

### 3.3. Phân loại phạm vi bắt buộc và tùy chọn

- **Required target:** release phải có bằng chứng PASS, thiếu job không được xem là đã kiểm chứng.
- **Supported but optional environment:** có thể thử theo lịch, nhưng phải nói rõ loại bảo đảm.
- **Unsupported target:** lỗi có thể là hành vi từ chối được mong đợi; cần tài liệu hóa.
- **Unknown/unverified:** không gán PASS hoặc khẳng định hỗ trợ chỉ vì tác giả chưa gặp lỗi.

### 3.4. Mục tiêu của reviewer không phải tăng vô hạn matrix

Hãy ưu tiên bản thấp nhất được hỗ trợ, implementation khác nhau gây rủi ro thực, runtime production và một số biến thể có ảnh hưởng như locale/path. Ma trận lớn nhưng không test output/status/permissions chỉ tạo cảm giác yên tâm giả.

## 4. Kiểm tra cách script được gọi trước khi kiểm tra shebang

### 4.1. Cùng một file có thể có nhiều interpreter

Giả sử file `scripts/check.sh` bắt đầu:

~~~bash
#!/usr/bin/env bash
items=(one two)
printf '%s\n' "${items[@]}"
~~~

| Cách gọi | Ai parse source? | Kết luận reviewer |
|---|---|---|
| `./scripts/check.sh` | Interpreter do shebang yêu cầu nếu OS/launcher hỗ trợ | Có thể là Bash, nhưng còn quyền execute/PATH. |
| `bash scripts/check.sh` | Bash do caller chọn | Có thể bỏ qua shebang để chọn Bash. |
| `sh scripts/check.sh` | `sh` do caller chọn | Bash arrays không portable sang dash/ash. |
| `. scripts/check.sh` | Chính shell hiện tại source nội dung | Có thể làm thay đổi biến/CWD/options của caller. |
| CI `run: ...` inline | Interpreter do CI config quy định | Đừng suy từ extension hay shebang của file khác. |

**Đánh giá:** nếu job viết `sh scripts/check.sh`, sửa comment hoặc đuôi `.bash` không khắc phục parser; phải sửa launcher thành `bash` **hoặc** viết lại source theo POSIX sh, có test tương ứng.

### 4.2. Extension là quy ước đặt tên, không phải bằng chứng

`.sh` thường là shell script nhưng không bảo đảm POSIX; `.bash` thường báo Bash-specific; `.ps1` là PowerShell source. Unix kernel thường dựa execute interface/shebang khi chạy file trực tiếp, không dựa đuôi file để chọn Bash. Windows file association, PowerShell script execution và policies có cơ chế khác.

### 4.3. Phân biệt một chương trình với shell wrapper

Một service có thể gọi `/usr/bin/python3`, rồi Python dùng `subprocess.run(["/bin/sh", "job.sh"])`. Reviewer phải xem **đường launcher thực tế**, không chỉ file source cuối. Tương tự `cmd.exe /c`, `powershell.exe -Command` hoặc `bash -c` thêm một lớp parse mới có thể làm quoting/argv khác.

### 4.4. Bằng chứng nên yêu cầu trong PR

Reviewer nên thấy **lệnh gọi chính xác** của CI/task scheduler/service, phương thức truyền arguments và working directory. Nếu không có, để review comment:

> Vui lòng chỉ rõ script được khởi chạy bằng `sh`, `bash` hay `pwsh` trong CI/production. File hiện sử dụng tính năng gắn với một interpreter cụ thể; chỉ kiểm tra shebang chưa đủ nếu launcher gọi interpreter khác.

### 4.5. Cẩn trọng với interactive/login shells

Terminal có thể đọc `.bashrc`, `.profile` hoặc PowerShell profile theo mode; CI thường là non-interactive. Alias, functions, `PATH` và startup options có thể tồn tại ở developer mà không có ở runner. Review không nên yêu cầu “source profile của tôi” để hợp thức hóa một dependency chưa được khai báo.

## 5. Đánh giá shebang và executable resolution

### 5.1. Shebang là yêu cầu với launcher, không phải dependency installer

~~~sh
#!/bin/sh
~~~

thường chọn hệ POSIX-style sh ở Unix có `/bin/sh`. Còn:

~~~bash
#!/usr/bin/env bash
~~~

yêu cầu hệ có `env` ở đường dẫn đã ghi, và executable `bash` được tìm qua `PATH` của process gọi. Nó tiện khi interpreter ở các vị trí khác nhau, nhưng không tự bảo đảm đúng version và có rủi ro **PATH shadowing** nếu path chứa directory không tin cậy.

### 5.2. Một số trường hợp shebang không hoạt động như kỳ vọng

- File không có executable bit trên Unix khi được gọi trực tiếp.
- Interpreter path không tồn tại hoặc thiếu quyền execute.
- File dùng CRLF: ký tự CR có thể đi vào phần interpreter/argument; BOM trước `#!` cũng gây lỗi.
- Shebang quá dài hoặc nhiều arguments: giới hạn/cách xử lý khác giữa OS; `/usr/bin/env -S` không có trong mọi phiên bản `env`.
- CI gọi trực tiếp `sh file` nên không dùng shebang chọn Bash.
- Windows native không có POSIX shebang mechanism chung như Unix, dù WSL/MSYS2 có môi trường riêng.

### 5.3. Reviewer phải xác minh đường executable đúng thời điểm

Trong test runner đã được phép, quan sát:

~~~sh
command -v sh
command -v bash
command -v env
~~~

`command -v` giúp tra cứu shell command name nhưng có thể cho alias/function theo shell. Nếu cần chứng minh binary chính xác, kiểm tra resolved executable và version bằng OS/runtime API hoặc công cụ đã xác minh. Không log toàn bộ `PATH` nếu chứa đường dẫn nhạy cảm.

### 5.4. Error 126/127 cần ngữ cảnh

Trên POSIX shell, exit 127 thường gợi ý **command not found**, 126 thường là **found but cannot execute**. Nhưng thiếu interpreter/shebang hoặc dynamic loader có thể xuất hiện dưới thông điệp `No such file or directory` dù file script có thật. Không kết luận CWD sai chỉ từ một dòng lỗi.

### 5.5. Mẫu finding có thể hành động

> **Blocker — interpreter chưa được pin:** file có Bash arrays, nhưng CI gọi bằng `sh`. Trên dash/ash, script có thể fail trước khi chạy logic. Đề xuất chuyển launcher sang Bash phiên bản hỗ trợ arrays, nêu minimum version trong tài liệu và thêm behavioral test trên image target; hoặc đổi source sang POSIX sh và kiểm thử trên ít nhất hai implementations.

## 6. POSIX sh là hợp đồng cú pháp và hành vi, không phải tên shell duy nhất

### 6.1. Hai cách review phổ biến

**Nếu contract là POSIX sh:** rà code tránh Bash-only constructs và external flags không portable. Chạy syntax/behavior trên implementation độc lập (chẳng hạn dash và BusyBox ash) trong các images được duyệt.

**Nếu contract là Bash:** đừng yêu cầu bỏ mọi `[[...]]`/arrays vô điều kiện; hãy kiểm tra minimum Bash version và launcher đúng, đồng thời giữ quoting/argument boundaries an toàn.

### 6.2. Bảng nhận diện nhanh

| Construct | Có thể kỳ vọng trong POSIX sh cơ sở? | Reviewer nên làm gì? |
|---|---|---|
| `case "$x" in ... esac` | Có | Kiểm tra patterns/default branch. |
| `[ "$x" = foo ]` | Có | Quote variables, test empty input. |
| `printf '%s\n' "$x"` | Có | Ưu tiên cho output tường minh. |
| `$((x+1))` | Có | Kiểm tra dữ liệu số và range. |
| `. ./config.sh` | Có | Source chỉ code đáng tin; nó thực thi trong caller. |
| `[[ $x == foo ]]` | Không | Bash/ksh-style; cần contract phù hợp. |
| `function name { ... }` | Không phải dạng định nghĩa POSIX chung | POSIX dùng `name() { ...; }`. |
| `a=(one two)` | Không | Bash arrays hoặc ngôn ngữ khác. |
| `<<< "$input"` | Không | Bash here-string. |
| `<(command)` | Không | Process substitution. |
| `source file` | Không | POSIX dùng `. file` (nguồn phải tin cậy). |
| `local x` | Không được POSIX cơ sở bảo đảm | Mở rộng shell-specific. |
| `set -o pipefail` | Không trong nhiều targets/editions POSIX cũ | Kiểm tra edition/version đã công bố. |

### 6.3. Parse thành công không bảo đảm có command

Với một số shells, `[[ "$x" = foo ]]` có thể parse như simple command nhưng đến runtime lại báo không tìm thấy tên `[[`. Do đó `sh -n` chỉ là static parse check, không chứng minh tính di động của toàn bộ behavior.

### 6.4. Những khác biệt không thể khắc phục bằng quoting

Quoting `"$value"` giúp giữ argument chứa spaces nhưng **không tạo ra** Bash arrays trong dash hoặc `grep -P` trong BSD grep. Reviewer phải phân loại lỗi grammar, semantics và external tool capability trước khi đề xuất fix.

## 7. Rà tính năng Bash theo phiên bản tối thiểu

### 7.1. Shebang Bash không bảo đảm mọi cú pháp ở mọi version

Bash có nhiều nhánh phiên bản tồn tại trên các máy khác nhau. Một PR thêm `declare -A` cần được đánh giá theo **minimum supported version**, không chỉ kết quả trên máy tác giả.

| Tính năng Bash | Điều kiện/giới hạn đáng chú ý |
|---|---|
| Indexed arrays `a=(x y)` | Có trong Bash lâu đời; vẫn không phải POSIX sh. |
| Associative arrays `declare -A map` | Bash 4.0 trở lên. |
| `mapfile`/`readarray` | Bash 4+ trong phạm vi phổ biến; không thuộc POSIX sh. |
| `globstar` qua `shopt -s globstar` | Có từ Bash 4; cần bật option và test globs. |
| `nameref` qua `declare -n` | Bash 4.3+; thận trọng với tên biến động. |
| `wait -n` | Có từ Bash 4.3+ trong các bản phổ biến; options tiếp tục phát triển. |
| `${var@Q}` và các parameter transforms | Tính năng riêng Bash với mốc version cụ thể cần xác minh. |
| `[[ ... =~ ... ]]` | Bash regex matching; quoting/locale thay đổi nghĩa. |

Mốc là gợi ý review; khi hỗ trợ bản cụ thể phải **đối chiếu manual của đúng bản**, chạy behavioral test và tránh gộp “Bash 4” thành một build duy nhất.

### 7.2. Guard version cần chạy trước logic yêu cầu version

~~~bash
#!/usr/bin/env bash
if (( BASH_VERSINFO[0] < 4 )); then
    printf 'This script requires Bash 4 or newer\n' >&2
    exit 2
fi

declare -A formats=([json]=enabled [csv]=enabled)
printf 'json=%s\n' "${formats[json]}"
~~~

Đây là Bash source, không portable sang POSIX sh nhờ có guard. Một số constructs mới có thể làm parser phiên bản cũ lỗi **trước khi guard có cơ hội chạy**, vì shell cần parse toàn bộ cấu trúc liên quan trước khi thực thi. Với chức năng không parse được ở bản cũ, cần test launcher phát hiện version từ bên ngoài hoặc tách code sang tệp riêng.

### 7.3. Version number chưa đủ

`BASH_VERSINFO`, `BASH_VERSION` cho version đang chạy. Nhưng còn build options, OS libraries, shell options như `extglob`/`nullglob`, environment startup, `bash --posix` và cách gọi dưới tên `sh`. Một bản Bash mới không tự sửa thiếu quote, sai PATH hoặc bug `set -e`.

### 7.4. Reviewer checklist với PR thêm declare -A

1. Contract đã ghi Bash ≥4 chưa?
2. CI/production gọi `bash` hay `sh`?
3. Target macOS có bản Bash đủ mới được cung cấp riêng không?
4. Keys/values chứa spaces, empty strings và Unicode có được test không?
5. Có behavioral test trên bản Bash thấp nhất cam kết không?
6. Sai phiên bản có bị từ chối rõ thay vì tạo kết quả sai âm thầm không?

## 8. PowerShell: edition, OS và native arguments

### 8.1. Windows PowerShell 5.1 khác PowerShell 7+

Windows PowerShell 5.1 chạy trên Windows và dùng .NET Framework; PowerShell 7+ (`pwsh`) chạy đa nền tảng với .NET hiện đại. Có khác biệt về installed modules, encoding mặc định, native arguments, một số operators, process/OS APIs. Không kết luận mọi `.ps1` dùng được trên mọi edition.

### 8.2. Các câu hỏi reviewer nên hỏi

| Mục | Bằng chứng cần có |
|---|---|
| Entry point | `powershell.exe` hay `pwsh`? |
| Version | Minimum `PSVersion`, features phụ thuộc version? |
| OS | Có dùng Windows Registry, UNC, ACL, GUI APIs? |
| Native args | Gọi external executable với khoảng trắng/quotes ra sao? |
| Exit | Trả exit code process khi script fail chưa? |
| Errors | Cmdlet non-terminating errors được xử lý thế nào? |
| Encoding | Chọn file encoding và newline phù hợp consumer? |
| Profiles | Có phụ thuộc interactive profile để nạp module không? |

### 8.3. $LASTEXITCODE khác $?

~~~powershell
# $trustedExe phải chỉ executable được duyệt trước khi chạy.
& $trustedExe --version
$nativeExit = $LASTEXITCODE
if ($nativeExit -ne 0) {
    throw "Native tool failed: $nativeExit"
}
~~~

`$LASTEXITCODE` thường chứa numeric native executable exit code gần nhất; `$?` là Boolean success status của statement trong PowerShell. Reviewer phải kiểm tra script lấy đúng giá trị để báo lỗi, nhất là pipeline trộn cmdlets và native tools.

### 8.4. Location và current directory không phải khái niệm đồng nhất

~~~powershell
Write-Output ('provider=' + (Get-Location).Path)
Write-Output ('filesystem-cwd=' + [Environment]::CurrentDirectory)
Write-Output ('pid=' + $PID)
~~~

`Get-Location` có thể là filesystem hay provider khác như Registry; native executable dùng filesystem CWD. Nếu script tạo đường dẫn `./config.json`, cần test đúng host/provider/launcher.

### 8.5. Không biến dữ liệu thành PowerShell source

~~~powershell
$label = 'Bao cao; Write-Output NOT_EXECUTED'
Write-Output $label
# Không: Invoke-Expression "Write-Output $label"
~~~

Với dữ liệu đến từ CI/event/user, dùng typed parameters và argument list. `Invoke-Expression` hay `[scriptblock]::Create($text)` là ranh giới code execution, không phải data parser.

### 8.6. Encoding và modules phải theo target

Windows PowerShell 5.1 và PowerShell 7 có mặc định file encoding khác trong một số APIs/cmdlets. Khi tạo JSON/CSV, chọn encoding consumer mong đợi và test bytes. Đừng mặc định module cài trên Windows có trên Linux; `Get-Module -ListAvailable` chỉ quan sát host hiện tại.

### 8.7. Mẫu review comment

> **Compatibility risk — PowerShell version:** workflow công bố hỗ trợ Windows PowerShell 5.1 nhưng đoạn mới dùng cú pháp/API chưa được kiểm chứng trên bản đó. Vui lòng test dưới 5.1 hoặc nâng contract lên PowerShell 7+, đồng bộ runner, tài liệu và kiểm thử process-level.

## 9. External utilities: shell đúng vẫn có thể sai nền tảng

### 9.1. Lời gọi một external command là một dependency

`grep`, `find`, `date`, `sed`, `stat` và `readlink` không phải tất cả đều do shell hiện tại triển khai. Cùng `#!/bin/sh` ở Linux với GNU tools và macOS với BSD utilities có thể dùng options khác.

| Dấu hiệu trong diff | Rủi ro | Reviewer nên yêu cầu |
|---|---|---|
| `sed -i` | GNU/BSD khác cách nhận backup suffix | Test trên fixture GNU/BSD, chọn cách gọi theo target. |
| `grep -P` | PCRE flag không có trên mọi grep | ERE nếu đủ, hoặc khai báo tool hỗ trợ PCRE. |
| `date -d` | GNU date-style parsing không phổ biến trên BSD date | Dùng runtime API hoặc phụ thuộc GNU date tường minh. |
| `find -maxdepth` | Extension so với một số POSIX environments | Test implementation theo matrix. |
| `stat -c` | GNU `stat` khác BSD `-f` | Branch OS riêng hoặc filesystem API. |
| `readlink -f` | Canonicalization flag khác nhau | Kiểm tra version/capability và semantics. |
| `sort -V` | GNU-style version sorting | Xác định thứ tự nghiệp vụ và support. |
| `xargs -r` | Empty-input behavior và options khác | Test input rỗng, path chứa spaces. |

Không tuyên bố “mọi BSD thiếu option” nếu chưa biết phiên bản. Đặt câu hỏi cụ thể: **executable nào, phiên bản nào, chạy ở đâu, nhận input và output gì?**

### 9.2. PATH có thể chọn nhầm binary

`command -v python3` trong terminal developer chưa chắc cùng Python mà systemd/cron/CI gọi. Có thể có venv, Java/Node nhiều phiên bản, shell functions, aliases và package-manager shims. Khi script có quyền cao hoặc chạy deployment, PATH chứa directory writable bởi người không tin cậy còn là rủi ro security.

**Đề xuất:** pin tool version trong image/runtime, xác minh executable được gọi tại job thực, kiểm soát PATH và log phiên bản đã lọc. Đừng hardcode đường dẫn máy cá nhân vào script dùng chung.

### 9.3. Review semantic output chứ không chỉ flag tồn tại

Kể cả hai implementations đều có flag `-E`, quy tắc regex, locale/collation và encoding có thể tạo output khác. Test với input chứa spaces, backslashes, empty lines, filename bắt đầu `-` và tiếng Việt nếu nghiệp vụ có.

### 9.4. Tránh “sửa” bằng cách cài toàn bộ GNU tools không được phê duyệt

Nếu dự án chỉ chạy Linux image đã pin GNU utilities, đó là **phạm vi hợp lệ**. Nếu tuyên bố macOS/BSD support, yêu cầu toolchain thích hợp hoặc nhánh xử lý riêng; cập nhật contract và CI cùng với code.

## 10. Nền tảng hệ điều hành không chỉ là một biến OS_NAME

### 10.1. Những khác biệt phải xét

| Trục | Ví dụ rủi ro | Cách review |
|---|---|---|
| Filesystem paths | Windows drive/UNC vs Unix absolute paths | Xác định path API và launcher. |
| Case sensitivity | `Readme.md` khác `README.md` tùy FS | Dùng case-consistent fixtures. |
| Symlinks/mounts | Cùng text path trỏ object khác | Đối chiếu filesystem view của process. |
| Line endings | CRLF/BOM hỏng Unix shebang | Test bytes và cách gọi trực tiếp. |
| File execute | Unix executable permission vs Windows execution mechanisms | Test launch behavior, không chỉ parse. |
| Identity | UID/EUID/GID vs Windows access token/UAC | Test trên account dịch vụ dự kiến. |
| Process model | POSIX signals vs Windows termination/console events | Không giả định `kill` tương đương `Stop-Process`. |
| Locale/encoding | `sort` collation, stdout encoding | Assert bytes/semantic text theo contract. |
| Architecture | x86_64/arm64 native tools | Pin binary architecture và test target. |

### 10.2. WSL, Git Bash và Windows native khác nhau

WSL chạy Linux userland với Linux kernel interface; Git Bash/MSYS2 có runtime Unix-like trên Windows với path conversion khi gọi native executables; PowerShell Windows dùng parser và API khác. Một PASS trong WSL **không đủ** kết luận CMD/PowerShell native hoặc Git Bash cũng PASS.

### 10.3. Containers có namespace riêng

`WORKDIR` trong Dockerfile, `docker run -w` hoặc Kubernetes `workingDir` có thể xác định CWD. User namespace/rootless mode và bind mount permissions ảnh hưởng quyền dù container in `uid=0`. Một shell debug tạo bởi `docker exec` là **process khác**; `pwd` của nó không nhất thiết là CWD của ứng dụng chính đã gọi `chdir`.

### 10.4. Service/CI có thể không có profile, HOME, network mapping

Cron, systemd, CI, Task Scheduler và Windows Services có working directory, PATH, environment và security identity riêng. Mỗi reviewer nên hỏi: **CWD do ai cấp, relative paths trỏ về đâu, token/account nào mở file, có profile startup không?**

### 10.5. Không thay global cwd để chữa mọi lỗi

Trong một service có xử lý đồng thời, gọi `cd`/`process.chdir()` có thể làm request khác đọc nhầm file. Ưu tiên absolute paths từ base đã quy định hoặc working directory riêng khi tạo child process; test với hai CWD để làm rõ contract.

## 11. Quoting, arguments, dữ liệu và shell có quan hệ mật thiết

### 11.1. Review các chỗ expansion không quote

~~~sh
# Rủi ro: glob và word splitting nếu path là dữ liệu tùy ý.
# tool --input $input_file

# Hướng an toàn thông thường trong POSIX sh:
# tool --input "$input_file"
~~~

Quoting giữ input có spaces thành một argument. Tuy nhiên tool vẫn có thể coi giá trị bắt đầu `-` là option; nhiều utilities hỗ trợ `--` để kết thúc options, nhưng không phải mọi tool đều như vậy. Hãy xem contract của executable đích.

### 11.2. Truyền một danh sách arguments

Trong POSIX sh:

~~~sh
(
    label='Tên báo cáo có khoảng trắng'
    set -- --label "$label" --format csv
    for arg do
        printf 'arg=[%s]\n' "$arg"
    done
)
~~~

`"$@"` khi cần gọi executable giữ nguyên ranh giới arguments. Trong Bash:

~~~bash
args=(--label "$label" --format csv)
# approved_tool "${args[@]}"
~~~

Không ghép command string rồi `eval` để “lấy lại” spaces.

### 11.3. Tránh parse lại dữ liệu không tin cậy

Các mẫu cần review đặc biệt: `eval "$input"`, `sh -c "$input"`, `Invoke-Expression $input`, Python `subprocess(..., shell=True)`, Node `exec(command)`. Khi có user/event data, ưu tiên **trusted executable + argv/data channel**. Nếu thật sự thực thi source code động, phải có review/permissions/isolation riêng — không dựa vào blacklist ký tự.

### 11.4. Đừng nhầm text interpolation với code execution

Một `;` bên trong `printf '%s\n' "$payload"` là dữ liệu; khi đưa `payload` vào `eval` nó có thể được parser xem như command separator ở lượt parse sau. Không cần chạy exploit trong review để chứng minh mô hình: chỉ ra rõ đường input → source parse là đủ để yêu cầu thiết kế khác.

## 12. Environment, locale, encoding và shell startup

### 12.1. Checklist những biến có thể thay đổi hành vi

| Biến hoặc trạng thái | Điều cần kiểm tra |
|---|---|
| `PATH` | Executable resolution, virtual env, directory không tin cậy. |
| `PWD` và OS CWD | Relative input/output paths, symlink logical/physical. |
| `HOME` | Config lookup và startup files, không tự đồng nghĩa CWD. |
| `IFS` | Word splitting trong POSIX/Bash, ảnh hưởng biến không quote. |
| `CDPATH` | Hành vi `cd` tương đối trong shell, có thể in thêm output. |
| `BASH_ENV` | Bash noninteractive startup code khi được thiết lập. |
| `LANG` / `LC_ALL` | Locale, text classification, sort, encoding. |
| `TZ` | Phân tích/hiển thị thời gian và dates. |
| PowerShell profile | Functions, aliases, modules và biến môi trường theo host. |

### 12.2. Locale có thể làm test khác nhau

`LC_ALL=C` thường hữu ích khi contract muốn thứ tự theo byte và output ổn định; nhưng có thể làm xử lý Unicode tiếng Việt khác kỳ vọng. Review phải nêu rõ “sort theo byte” hay “sort theo quy tắc ngôn ngữ” và kiểm tra target locale có được cài thật.

### 12.3. Newline/encoding là một phần contract

`printf 'ok'` khác `printf 'ok\n'` ở byte cuối. Shell command substitution `$(...)` loại trailing newlines, nên **không dùng kết quả substitution để assert byte-exact stdout**. Dùng file fixtures và `cmp` hoặc byte API trong Python/Node/PowerShell. Khi ghi file ở PowerShell, chọn encoding explicit vì defaults khác giữa Windows PowerShell 5.1 và PowerShell 7.

### 12.4. Không đòi in hết environment để review

`env`, `set`, `ps -ef` hay process argument logs có thể chứa tokens. Đề xuất log allowlist: OS/shell version, executable path đã lọc, CWD, locale và status; không log raw secrets hoặc toàn bộ environment.

## 13. Quy trình review 7 bước: từ contract đến quyết định

### Bước 1 — Xác minh scope và nguồn của script

Đọc mô tả PR, đầu vào/đầu ra dự kiến, tác động hệ thống và nơi script chạy. Có sử dụng trong production/deploy không? Script là công cụ dev tùy chọn hay API ổn định cho nhiều nhóm? Mức độ bảo đảm phải tỷ lệ với **rủi ro và phạm vi hỗ trợ thực**.

### Bước 2 — Lần theo invocation chain

Không chỉ đọc file mới. Xác định lệnh gọi **trong phạm vi PR đã được cung cấp**, CI/build job hoặc launcher contract; nếu không có, yêu cầu tác giả cung cấp. Ghi interpreter, flags, working directory, arguments, environment và account của process. Một tệp source được gọi từ CI `sh file.sh` cần review như `sh` dù nội dung ghi shebang Bash.

### Bước 3 — Tìm điểm yêu cầu shell/version riêng

Đọc diff và liệt kê constructs: `[[ ]]`, arrays, `declare -A`, here-string, process substitution, `source`, `local`, `pipefail`, Bash-specific regex; PowerShell typed features, module dependencies và native argument behavior. Không kết luận từ extension hoặc một `bash -n` PASS.

### Bước 4 — Liệt kê external commands và options

Tìm mọi call tới `sed`, `grep`, `find`, `date`, `stat`, package manager và app-specific CLI. Xem chúng được resolve ra sao, có min version chưa, flags có thật trên OS target không. Kiểm tra các utility được gọi gián tiếp trong functions/child scripts do PR thay đổi.

### Bước 5 — Chứng minh filesystem/process context

Đối chiếu CWD, resource paths, quoting, permission, locale, line endings và cách báo exit code. Với input user/CI, đặc biệt chú ý việc xây command source động, secret logging và PATH shadowing.

### Bước 6 — Yêu cầu evidence đúng target

| Bằng chứng | Chứng minh gì? | Không chứng minh gì? |
|---|---|---|
| `sh -n script.sh` | Shell target parse file mà không gặp một số lỗi cú pháp | Commands tồn tại, output đúng. |
| `bash -n` | Bash đang gọi parse file | POSIX portability, Bash cũ chạy được. |
| ShellCheck/PSScriptAnalyzer | Rà tĩnh các mẫu lỗi có thể nhận diện | Toàn bộ utility/version/OS behavior. |
| Bats/Pester/unit tests | Logic và outputs theo cases | Shebang, process wrapper, quyền deployment nếu bỏ qua caller. |
| CI contract test | Behavior trên target runner cụ thể | Targets không nằm trong matrix. |
| Integration test qua launcher thật | CWD/PATH/argv/status của runtime thực | Mọi permission/production race trên thế giới. |

### Bước 7 — Kết luận kèm mức độ rủi ro và việc cần làm

Khi không có bằng chứng, ghi **chưa kiểm chứng**, không gán lỗi giả hoặc PASS giả. Nếu incompatibility trong required target có thể làm sai dữ liệu/deploy, yêu cầu sửa và test trước khi approve. Nếu target ngoài scope, yêu cầu tài liệu hóa giới hạn; không bắt tác giả hỗ trợ hệ không được yêu cầu.

## 14. Phân loại finding và chuẩn nhận xét review

### 14.1. Mức ưu tiên đề xuất

| Mức | Khi nào dùng | Đầu ra cần có |
|---|---|---|
| **Blocker** | Fail trên required target, thực thi nhầm shell, sai permission/secret hoặc output có thể gây hại | Fix/guard + tests trước merge. |
| **Major** | Tính di động cam kết không có bằng chứng, version min chưa rõ, xử lý lỗi không đầy đủ | Contract rõ + evidence/điều chỉnh scope. |
| **Minor** | Naming, comment, debug ergonomics, cải thiện portability không thuộc required target | Gợi ý cụ thể, có thể để follow-up nếu không gây rủi ro. |
| **Question** | Thiếu ngữ cảnh để kết luận | Một câu hỏi xác nhận môi trường và launcher. |

Các nhãn là mẫu hướng dẫn, **không áp đặt** lên policy của đội. Từng nhận xét phải gắn với khả năng tái hiện hoặc lý do kỹ thuật, tránh gọi blocker chỉ vì không thích dùng Bash.

### 14.2. Template nhận xét có thể copy vào PR

> **Finding:** Đoạn mới dùng `declare -A`, yêu cầu Bash 4+.  
> **Impact:** Target macOS có thể dùng bản Bash hệ thống không đáp ứng min version.  
> **Evidence:** Hợp đồng hiện chưa pin Bash hoặc có matrix job cho bản thấp nhất.  
> **Action:** Xin ghi rõ Bash ≥4, chạy đúng Bash executable trong launcher, thêm test trên target tối thiểu; hoặc sửa theo contract POSIX nếu bắt buộc.  
> **Decision:** Chưa approve cho tới khi required target có bằng chứng PASS hoặc phạm vi hỗ trợ được quyết định lại.

### 14.3. Tránh ba kiểu review gây lãng phí

1. **Lệnh chung chung:** “Chạy shellcheck đi” nhưng không cho biết target shell hoặc lỗi nào cần xử lý.
2. **Nhầm sở thích thành yêu cầu:** Bắt mọi script đổi về POSIX sh khi dự án chủ động dùng Bash 5.
3. **Đề xuất chưa kiểm tra:** “Chỉ cần thêm sudo” hoặc “cài GNU tools” không nêu tác động quyền, dependency, CI và regression test.

### 14.4. Kết quả có điều kiện rõ

Nếu người viết phản hồi “target chỉ là Linux với Bash 5 trong container đã pin”, reviewer có thể đổi finding từ **Bashism blocker** thành **documented dependency**. Việc này cần được ghi lại trong contract, test và release configuration; không chỉ trả lời miệng trong comment.

## 15. Lựa chọn ma trận chứng cứ: tối thiểu nhưng trúng đích

### 15.1. Target matrix mẫu cho POSIX sh

| Job | Interpreter | Utility profile | Mục tiêu |
|---|---|---|---|
| Linux Debian-based | `/bin/sh` thường là dash | GNU tools | Bắt Bashisms, Linux GNU behavior. |
| Linux Alpine-based | BusyBox ash | BusyBox tools | Bắt extensions/flags khác. |
| macOS | POSIX-style sh theo host | BSD tools | Bắt platform/utility assumptions. |
| Windows native | Không thuộc POSIX scope mặc định | Windows APIs | Ghi unsupported hoặc test riêng qua WSL/MSYS2 nếu có hợp đồng. |

Tên job chỉ là **ví dụ thiết kế**. Một distro có thể thay implementation hoặc version; job phải xác minh interpreter thực, không lấy tên image làm bằng chứng duy nhất.

### 15.2. Target matrix cho Bash

Nếu contract là Bash ≥4, ít nhất một job phải chạy **Bash gần mốc 4.x thấp nhất được hỗ trợ** và job khác chạy bản production. Nếu OS target là macOS với Bash nâng cấp, CI phải cài/đóng gói Bash version đã duyệt; đừng mặc định `/bin/bash` trên macOS thỏa mãn.

### 15.3. Target matrix cho PowerShell

Nếu support Windows PowerShell 5.1 **và** PowerShell 7+, cần hai nhóm jobs; nếu PowerShell 7 đa OS, có Windows/Linux/macOS runners được phê duyệt. Pin module/plugin dependencies và test đường dẫn, encoding, native argv, exit behavior trên từng nhóm.

### 15.4. Chọn đầu vào biên có giá trị lớn

Một test suite cần có ít nhất: argument rỗng, chuỗi có spaces, dấu `'` và `"`, ký tự `;`/`|` như text, filename đầu `-`, Unicode tiếng Việt, missing input, exit nonzero của child, CWD khác, locale có ảnh hưởng và output có/không newline cuối.

### 15.5. Phân biệt PASS, FAIL, SKIP, INFRA ERROR

- **PASS:** các assertions trên target đã thực sự chạy và đạt.
- **FAIL:** behavior không đạt contract.
- **SKIP:** trường hợp optional không được chạy vì precondition, có lý do rõ.
- **INFRA ERROR:** runner/image/network gặp lỗi trước khi đo được behavior.

Một **required target** bị skip/chưa chạy không được tính là PASS để approve release. Chỉ nói “compatible” trong phạm vi matrix đã đo và artifact provenance lưu được.

## 16. Case review A — Bash array trong file mang tên .sh

### 16.1. Pull request minh họa

~~~bash
#!/bin/sh
files=("first report.csv" "second report.csv")
for file in "${files[@]}"; do
    printf 'Processing %s\n' "$file"
done
~~~

Ở đây `#!/bin/sh` tuyên bố `sh`, nhưng array assignment và expansion là Bash syntax. Trên dash/ash có thể xuất hiện lỗi cú pháp hoặc sai behavior, tùy implementation. **Không nên khắc phục bằng cách quote thêm chuỗi array**.

### 16.2. Hai phương án sửa theo contract

**A — Dự án chủ động dùng Bash:** chuyển thành `#!/usr/bin/env bash`, sửa CI launcher gọi Bash, kiểm tra Bash min version, thêm tests trên target runtime thực.

**B — Yêu cầu POSIX sh:** không dùng array của Bash. Nếu chỉ có danh sách literal arguments, dùng positional parameters:

~~~sh
#!/bin/sh
set -- "first report.csv" "second report.csv"
for file do
    printf 'Processing %s\n' "$file"
done
~~~

`"$@"` có thể truyền trọn các arguments sang một executable khác. Đây không phải general-purpose array replacement cho mọi use case phức tạp: khi script cần cấu trúc dữ liệu động, reviewer có thể chấp nhận Bash/Python/PowerShell nếu support contract phù hợp.

### 16.3. Reviewer không chỉ nhìn syntax

Script mới còn phải xử lý filename có newline, dấu `-`, missing file, quyền đọc, exit status của process và output path. Nếu `printf` chỉ báo `Processing` mà không thực hiện thao tác, **PASS** không chứng minh dữ liệu đã được xử lý. Kiểm tra behavior ở nơi được chạy thật.

### 16.4. Nhận xét mẫu

> **Blocker — shell mismatch:** file khai báo `/bin/sh` nhưng dùng Bash arrays. Vui lòng xác nhận target: nếu Bash là bắt buộc, sửa shebang *và* CI invocation, ghi minimum Bash version; nếu cần POSIX sh, thay construct và bổ sung behavioral test trên dash/ash.

## 17. Case review B — Tool extension trên macOS

### 17.1. Diff giả định

~~~sh
#!/bin/sh
date -d 'yesterday' '+%Y-%m-%d'
~~~

Linux GNU date hỗ trợ `-d`; BSD date trên macOS không cung cấp cùng contract. Script có thể parse hợp lệ bằng POSIX shell ở cả hai OS, nhưng command bên ngoài không portable.

### 17.2. Chọn hướng xử lý có cơ sở

1. **Nếu macOS là required:** dùng API thời gian của runtime đa OS được dự án hỗ trợ, định nghĩa timezone/calendar semantics và test các mốc cuối tháng/DST nếu cần.
2. **Nếu GNU date là dependency được kiểm soát:** công bố và pin executable/toolchain trên macOS, không gọi nhầm BSD `date`.
3. **Nếu macOS không hỗ trợ:** cập nhật contract và CI expected target, không gắn nhãn script là macOS-compatible.

### 17.3. Bằng chứng cần trong PR

| Mục | Chỉ ra |
|---|---|
| Executable | Path và version của `date` trong từng job. |
| Invocation | Exact command/arguments được chạy. |
| Inputs | Timezone, locale, ngày giả lập. |
| Expected | Output ISO date hoặc format đã công bố. |
| Errors | Exit code và stderr của target fail. |
| Regression | Tests thực trên Linux + macOS được support. |

Không đẩy cho reviewer trách nhiệm “tự chạy thử trên laptop macOS” nếu pipeline cam kết hỗ trợ macOS nhưng thiếu job. Tác giả cần cung cấp evidence của target.

## 18. Case review C — PowerShell wrapper gọi native CLI

### 18.1. Mẫu có rủi ro

~~~powershell
param([string]$Name)
$command = "tool --name $Name"
Invoke-Expression $command
Write-Output 'done'
~~~

Có ba nhóm cần review: input bị đưa vào PowerShell **source**, shell-native quoting không rõ và script có thể in `done` dù tool đã fail. Ngoài ra `tool` được tìm theo PATH; PowerShell 5.1/7+ có khác biệt native argv behavior.

### 18.2. Thiết kế thay thế

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$Name
)

$exe = 'tool'  # Thay bằng executable được duyệt.
& $exe --name $Name
$code = $LASTEXITCODE
if ($code -ne 0) {
    throw "Tool failed with exit code $code"
}
Write-Output 'done'
~~~

Từng argument là dữ liệu; `$Name` không được parse thành PowerShell source mới. **Chưa thể gọi code này production-ready** nếu `tool` là tên minh họa; phải xác minh binary identity, options `--name`, exit contract và quyền. Trên Windows PowerShell 5.1, khi gọi native executables với empty strings/quotes, test thực các phiên bản thay vì cho rằng splatting/argv behavior luôn giống PowerShell 7+.

### 18.3. Nhận xét PR mẫu

> **Blocker — data-as-code + error propagation:** `Invoke-Expression` biến `Name` thành một phần source PowerShell, trong khi status native CLI không được kiểm tra. Vui lòng gọi executable được duyệt bằng separate arguments, kiểm tra `$LASTEXITCODE` và thêm test input chứa spaces/semicolon, failure exit, cùng jobs cho các PowerShell versions được support.

## 19. Lab review 1 — Tự phân loại construct mà không thay file production

**Mục tiêu:** Đọc hai snippet và xác định contract đúng; không yêu cầu chạy executable bên ngoài.

### 19.1. Snippet A

~~~sh
#!/bin/sh
name=$1
if [ -z "$name" ]; then
    printf 'missing name\n' >&2
    exit 2
fi
printf 'name=[%s]\n' "$name"
~~~

Những điều reviewer nên xác nhận: cú pháp POSIX, kiểm tra missing argument, quote variable, output `stdout`/`stderr` tách rõ, error status 2. Để đánh giá đầy đủ còn phải kiểm tra input rỗng vs không tồn tại, extra args và launcher/cwd target. `$1` thường expansion rỗng nếu không có positional argument và không bật `set -u`; ở script bật nounset có thể phải dùng dạng default expansion.

### 19.2. Snippet B

~~~bash
#!/usr/bin/env bash
set -u
args=(--name "$1" --mode test)
printf 'argc=%s\n' "${#args[@]}"
~~~

Lưu ý: đây là Bash-specific indexed array; `$1` khi không có argument và `set -u` có thể gây unbound variable. Reviewer nên đề nghị kiểm tra arity trước khi đọc `$1`, tránh `set -u` vô tình thay thế usage validation.

### 19.3. Bảng kết luận

| Snippet | Shell target đúng | Review disposition |
|---|---|---|
| A | POSIX sh theo scope | Có thể approve sau runtime tests và contract về arguments. |
| B | Bash, với parser phù hợp | Yêu cầu validation `$#`, tests edge cases; không gọi bằng `sh`. |

### 19.4. Bài tập

Viết một review comment tối đa bốn câu chỉ ra: target shell, điểm fail khi thiếu argument, fix nhỏ nhất và test cần bổ sung. Tập trung vào **behavior có thể quan sát**, không chỉ “đổi code style”.

## 20. Lab review 2 — Phân biệt parse pass và behavior pass

**Mục tiêu:** Thiết kế phép thử an toàn cho một script POSIX sh dùng trên nhiều implementation. Mọi file thử nằm trong thư mục do người học sở hữu, không cần quyền admin.

### 20.1. Script subject minh họa

Tạo `review-subject.sh` trong workspace thử nghiệm mới:

~~~sh
#!/bin/sh
if [ "$#" -ne 2 ] || [ "$1" != show ]; then
    printf 'usage: show TEXT\n' >&2
    exit 2
fi
printf 'value=[%s]\n' "$2"
~~~

Contract:

| Input | stdout | stderr | Exit |
|---|---|---|---|
| `show hello` | `value=[hello]` + LF | Rỗng | 0 |
| `show "a b"` | `value=[a b]` + LF | Rỗng | 0 |
| `show "a; $(printf X)"` được truyền **như text literal** | In đúng text, không chạy `printf X` | Rỗng | 0 |
| Thiếu/sai operation | Rỗng | Thông báo usage + LF | 2 |

### 20.2. Syntax tests tối thiểu

~~~sh
# Chỉ chạy trên máy/CI được phép và shell đã cài:
sh -n ./review-subject.sh
bash -n ./review-subject.sh
dash -n ./review-subject.sh
~~~

Hàng dash chỉ chạy nếu `dash` có trong test environment; với target bắt buộc mà interpreter không có thì **chưa được tính PASS**. Syntax test không chứng minh case thứ ba thực thi đúng.

### 20.3. Behavioral test giữ nguyên dữ liệu

~~~sh
#!/bin/sh
(
    set -u
    scratch=$(mktemp -d) || exit 1
    cleanup() {
        rm -f "$scratch/out" "$scratch/err" "$scratch/expected"
        rmdir "$scratch"
    }
    trap cleanup 0

    sh ./review-subject.sh show 'a; $(printf X)' \
        >"$scratch/out" 2>"$scratch/err"
    code=$?

    printf 'value=[a; $(printf X)]\n' >"$scratch/expected"
    [ "$code" -eq 0 ] || exit 1
    cmp "$scratch/expected" "$scratch/out" >/dev/null 2>&1 || exit 1
    [ ! -s "$scratch/err" ] || exit 1
    printf 'PASS\n'
)
~~~

`mktemp -d`, `cmp` là các dependencies test cần có; không được POSIX shell tự cung cấp. Cleanup chỉ xóa ba file fixture và directory test mới tạo, không dùng wildcard xóa chung. Nếu fixture bị thêm file ngoài ý muốn, `rmdir` không xóa được và cần điều tra.

### 20.4. Nhận xét reviewer khi chỉ có bash -n

> Static parse dưới Bash chưa xác minh script chạy trên POSIX sh và chưa kiểm tra ranh giới arguments, output hay exit code. Vui lòng bổ sung behavioral test trên target `sh` thực tế, dùng fixture có spaces và metacharacters, so sánh stdout/stderr và status; nếu contract bao gồm Alpine/macOS, thêm runners tương ứng.

## 21. Lab review 3 — Cây quyết định cho PowerShell

**Mục tiêu:** Đối chiếu code PowerShell an toàn với contract version/OS mà không cần gọi external tool.

### 21.1. Script mẫu có typed parameter

~~~powershell
param([Parameter(Mandatory = $true)][string]$Label)

Write-Output ('label=[' + $Label + ']')
~~~

Test source:

~~~powershell
$inputs = @(
    'normal'
    'Hai tu'
    'A; Write-Output NOT_EXECUTED'
    '$(Write-Output NOT_EXECUTED)'
)

foreach ($item in $inputs) {
    $actual = & ./show-label.ps1 -Label $item
    if ($actual -cne ('label=[' + $item + ']')) {
        throw "Unexpected output"
    }
}
~~~

Tệp `show-label.ps1` phải do người học tạo từ script mẫu trong thư mục lab. Test cần được gọi trong PowerShell đã chọn, không chạy nguồn qua `Invoke-Expression`. Với PowerShell native Windows, execution policy/đường dẫn scripts có thể ảnh hưởng invocation; không thay policy toàn máy chỉ để bỏ qua lỗi môi trường.

### 21.2. Review theo các mục tiêu khác nhau

- **Windows PowerShell 5.1:** xác minh cú pháp và encoding/file behavior trên 5.1, module dependencies không yêu cầu PowerShell 7.
- **PowerShell 7 trên Linux:** kiểm tra `pwsh` thật, path case sensitivity và không dùng APIs Windows-specific.
- **PowerShell 7 trên Windows:** kiểm tra native CLI argument behavior, filesystem/ACL và line endings.

Một test inline trên PowerShell 7 Windows không tự chứng minh hai target còn lại.

### 21.3. Bài tập phân loại failure

| Quan sát | Khu vực cần kiểm tra trước |
|---|---|
| `pwsh` không tìm thấy | Launcher/PATH/runtime installation. |
| `HKLM:` không tồn tại trên Linux | OS/provider-specific feature. |
| `Access is denied` | Token/ACL/integrity/file lock, không chỉ parser. |
| Script dùng encoding khác expected | PowerShell version/encoding API/consumer contract. |
| Native CLI trả 7 nhưng script trả 0 | Error propagation và process exit code. |

## 22. Evidence package dành cho người review

### 22.1. Bộ bằng chứng nên đi cùng PR

~~~text
Revision: commit identifier
Scope: script file + launcher/CI change
Contract: interpreter + minimum version + required OS/arch
Dependencies: required external executables and options
Start mode: exact CI runner command / shebang usage
Environment: sanitized CWD, PATH strategy, locale, identity class
Static: syntax/lint status per shell
Behavior: stdout, stderr, exit, file side-effects
Negative cases: missing args, invalid input, missing tools/files
Compatibility: target results PASS/FAIL/SKIP/INFRA ERROR
Artifacts: sanitized logs and fixture definitions
Known limitations: unsupported targets and follow-up owner
~~~

Không cần upload toàn bộ process environment, file secrets hoặc user-specific home paths. Nếu đường dẫn quan trọng nhưng nhạy cảm, log alias/relative root được duyệt và exact target trong hệ thống có quyền truy cập phù hợp.

### 22.2. Script parse được nhưng CI không tồn tại thì sao?

Nếu CI chưa có required OS/target, phân biệt hai việc:

1. **Đã review source/contract:** reviewer có thể kết luận syntax có vẻ đúng theo tài liệu và chỉ ra risks.
2. **Đã chứng minh compatibility:** **chưa** nếu không có behavioral job/nguồn evidence hợp lệ ở target.

Một blocking finding về thiếu coverage là hợp lý khi release bắt buộc support target đó. Nếu chỉ cần hoàn thiện tài liệu cho optional tool, có thể ghi unverified và hẹn owner trong quy trình dự án; không ghi PASS giả.

### 22.3. Review không được biến thành thử nghiệm phá hệ thống

Không thử lỗi permission bằng `chmod 777` trên file dùng chung, không dùng `sudo` ngẫu nhiên, không source user-submitted shell file, không inject payload thực có side effects. Dùng test root mới, data markers vô hại và unprivileged account/containers/VM được phép.

### 22.4. Ghi nhận số liệu có thể tái hiện

Khi thấy `bash --version` hoặc `pwsh` version, ghi **cùng với resolved executable path, OS/arch và CI image revision**. Versions phát hiện trên laptop review không có giá trị thay cho CI/prod. Đặt outcome theo đúng job đã chạy, không suy toàn bộ các image khác.


## 23. Ba mươi tình huống review thường gặp

### 23.1. “Có .sh nên đương nhiên POSIX”

Đuôi file không quy định parser. **Đề nghị:** xác nhận invocation trong CI và cú pháp thật, sửa shebang/contract nếu cần.

### 23.2. “Shebang là Bash, nhưng job gọi sh file”

Caller đã chọn `sh`. **Đề nghị:** sửa job gọi Bash version phù hợp hoặc viết theo POSIX sh.

### 23.3. “/bin/sh trên máy developer là Bash”

Các OS có thể dùng dash/ash. **Đề nghị:** test implementation độc lập, không lấy alias máy dev làm contract.

### 23.4. “Bash -n PASS, reviewer đánh portable”

Parse-only không chứng minh semantic runtime. **Đề nghị:** behavior tests cho exact target, output, status và utilities.

### 23.5. “sh -n PASS nhưng [[...]] runtime báo lỗi”

Một số shells có thể parse thành simple command. **Đề nghị:** dùng `[ ... ]` nếu POSIX; hoặc Bash launcher/contract.

### 23.6. “Script dùng declare -A trên macOS”

System Bash có thể cũ; `declare -A` cần Bash 4+. **Đề nghị:** pin Bash 4+ ở macOS và test phiên bản thấp nhất.

### 23.7. “Thêm wait -n nhưng không cập nhật minimum Bash”

Feature/option có mốc phiên bản. **Đề nghị:** ghi minimum version, thêm boundary-version job.

### 23.8. “Thêm source để đọc config từ pull request”

`source` thực thi shell code, không phải data parser. **Đề nghị:** dùng parser theo schema, không source dữ liệu ngoài.

### 23.9. “Thêm eval để giữ spaces trong command”

`eval` parse lại source. **Đề nghị:** `set --` và `"$@"` hoặc Bash arrays, truyền argv riêng.

### 23.10. “Lệnh không tìm được khi chạy cron”

Cron không nhất thiết có PATH/profile như terminal. **Đề nghị:** pin executable/version, cấu hình PATH/CWD, test launcher.

### 23.11. “Chạy Python khác phiên bản trong venv”

`python` qua PATH có thể trỏ interpreter khác. **Đề nghị:** quản lý virtual environment và executable resolution trong job.

### 23.12. “Linux script lỗi trên macOS vì sed -i”

External utility mismatch. **Đề nghị:** dùng cách gọi thích hợp hoặc pin GNU sed rồi test trên macOS.

### 23.13. “date -d thất bại trên macOS”

GNU-specific date interface. **Đề nghị:** dùng runtime date API hoặc khai báo GNU date; không đổi shell vô nghĩa.

### 23.14. “grep -P thiếu trên BusyBox”

External grep implementation khác. **Đề nghị:** dùng ERE nếu đủ, hoặc bundle dependency đã duyệt.

### 23.15. “Tên file bắt đầu - bị hiểu thành option”

Đây là option injection. **Đề nghị:** dùng `--` nếu tool hỗ trợ hoặc safe pathname prefix, thêm edge test.

### 23.16. “Tên file có spaces bị tách”

Expansion không quote hoặc command string ghép động. **Đề nghị:** quote POSIX shell, Bash arrays, argv lists của caller.

### 23.17. “Biến PWD đúng nhưng file vẫn không thấy”

`$PWD` có thể logical/stale, process đã đổi CWD hoặc khác mount. **Đề nghị:** đo OS CWD và path ở process đích.

### 23.18. “Script chạy IDE nhưng không chạy CI”

Launcher CWD/PATH/env/identity khác. **Đề nghị:** instrument runtime, thay từng yếu tố có kiểm soát.

### 23.19. “Cần chmod 777 để job PASS”

Mở quyền quá rộng. **Đề nghị:** xác định effective identity, ACL, directory traversal/mount policy, cấp quyền tối thiểu.

### 23.20. “Container root nên permissions hẳn giống host”

Rootless/user namespace/capabilities khác host. **Đề nghị:** test đúng container identity và mount policy.

### 23.21. “Windows PowerShell 5.1 và pwsh 7 xem như một”

Edition/runtime/encoding/native args khác. **Đề nghị:** tách jobs hoặc thu hẹp support contract.

### 23.22. “PowerShell gọi Invoke-Expression với event text”

Input thành code. **Đề nghị:** typed args và executable allowlist, không parse lại dữ liệu.

### 23.23. “PowerShell Get-Location luôn là native CWD”

Provider location có thể không phải filesystem path. **Đề nghị:** xem `Environment.CurrentDirectory` và child working directory.

### 23.24. “PowerShell in done dù tool fail”

Không kiểm tra native exit. **Đề nghị:** lấy `$LASTEXITCODE` đúng thời điểm, propagate failure lên CI.

### 23.25. “Tiếng Việt sort khác giữa hai runners”

`LC_COLLATE`/locale data khác; `C` không tự đúng cho Unicode. **Đề nghị:** định nghĩa collation và test locale được cài.

### 23.26. “CRLF/BOM khiến bad interpreter”

Lỗi file bytes/shebang chứ không chỉ execute permission. **Đề nghị:** kiểm tra line endings, encoding và cách gọi trực tiếp.

### 23.27. “Test chỉ assert output mà không assert exit”

Script có thể in dữ liệu rồi fail. **Đề nghị:** kiểm tra status, stdout/stderr và side effects theo contract.

### 23.28. “Bash set -e bật nên mọi lỗi đều được bắt”

`set -e` có exceptions. **Đề nghị:** explicit guards cho bước quan trọng và negative tests.

### 23.29. “CI matrix skip target bắt buộc nhưng build xanh”

Chưa chứng minh support target ấy. **Đề nghị:** release gate yêu cầu coverage bắt buộc hoặc cập nhật contract.

### 23.30. “Muốn debug nên in toàn bộ env, ps và token”

Có thể lộ secrets/PII. **Đề nghị:** log allowlist metadata đã lọc, không publish raw snapshots.

## 24. Câu hỏi tự kiểm tra dành cho reviewer

1. Vì sao phải xác định contract trước khi đọc chi tiết từng dòng shell source?
2. Shebang, extension và lệnh gọi trực tiếp có vai trò khác nhau thế nào?
3. Nếu file ghi `#!/usr/bin/env bash` nhưng CI gọi `sh file.sh`, interpreter nào parse source?
4. `/bin/sh` có luôn là Bash không?
5. `$SHELL` có phải bằng chứng authoritative của interpreter không?
6. `bash -n` PASS chứng minh gì và chưa chứng minh gì?
7. Vì sao `sh -n` có thể bỏ sót vấn đề `[[ ... ]]`?
8. POSIX `. file` khác Bash `source file` ở khía cạnh portability nào?
9. Vì sao không nên `source` file cấu hình không tin cậy?
10. Bash arrays có thuộc POSIX sh không?
11. `declare -A` yêu cầu tối thiểu Bash major version nào?
12. Tại sao một guard Bash version đôi khi không chạy trước syntax error?
13. Ngoài version number, shell options hoặc startup mode có thể ảnh hưởng gì?
14. Khi script đã công bố Bash 5-only, reviewer có bắt buộc viết lại sang POSIX không?
15. `sed -i`/`date -d` là vấn đề shell grammar hay utility interface?
16. Vì sao `grep -P` có thể fail ở một image BusyBox?
17. Tại sao phải xác minh executable path và version thay vì chỉ tên lệnh?
18. Cùng path string trên host và container có chắc cùng filesystem object không?
19. WSL PASS có chứng minh Windows native PowerShell PASS không?
20. Windows PowerShell 5.1 và PowerShell 7 có cùng runtime/encoding behavior không?
21. `$LASTEXITCODE` và `$?` có phải cùng một kiểu status không?
22. `Get-Location` có luôn là filesystem CWD của native process không?
23. Vì sao `Invoke-Expression $text` từ input là blocker bảo mật?
24. Quoting `"$value"` trong POSIX shell bảo vệ điều gì, và không thể tạo thêm tính năng gì?
25. Vì sao tên file bắt đầu dấu `-` vẫn có thể bị hiểu là option dù đã quote?
26. PATH trong terminal của reviewer có chứng minh executable trong cron/CI không?
27. Vì sao nên chạy tests dưới user ít quyền hơn thay vì admin/root?
28. Có cần test input chứa spaces/Unicode/newline nếu contract hỗ trợ không?
29. Vì sao `LC_ALL=C` không tự đúng với mọi bài toán tiếng Việt?
30. Khi review output, vì sao phải tách stdout, stderr, exit status?
31. Lý do không dùng command substitution để so output exact bytes?
32. Vì sao parse checks không thay thế tests qua production launcher?
33. Required target bị SKIP có thể được coi đã PASS không?
34. Khi nào cần native Windows/macOS runner thay Linux Docker container?
35. Trong PR, một finding “Bash không portable” vì sử dụng arrays có đủ chính xác không?
36. Khi nào nên đặt blocker, major, minor hay question?
37. Tại sao không nên sửa nhiều yếu tố CWD/PATH/user/OS cùng lúc trong một phép đối chứng?
38. Một review comment có ích cần tối thiểu những thành phần nào?
39. Vì sao không nên dump raw environment/process command line để debug?
40. Báo cáo cuối review cần có thông tin gì để chứng minh phạm vi support?

## 25. Đáp án gợi ý và lý do

1. Contract xác định tiêu chuẩn PASS và target bắt buộc; nếu không biết phạm vi, không thể phân biệt incompatibility thật với môi trường ngoài scope.
2. Extension là quy ước, shebang là yêu cầu interpreter khi chạy trực tiếp trên OS hỗ trợ, còn caller có thể chọn interpreter khác.
3. `sh` do caller gọi tường minh, không phải Bash theo shebang.
4. Không. Nó có thể trỏ dash, ash, Bash hoặc implementation khác.
5. Không; nó thường cho shell mặc định/login preference, không bắt buộc interpreter của job.
6. Bash bản đang gọi parse source; chưa chứng minh commands, arguments, output, quyền hoặc POSIX portability.
7. Một số shells parse `[[...]]` thành simple command rồi fail khi runtime tìm command tên `[[`.
8. POSIX có dot special builtin `.`; `source` là extension của các shells như Bash.
9. Vì source thực thi file như shell code trong process, có thể làm side effects hoặc thay PATH/CWD/options.
10. Không; indexed và associative arrays là features của Bash và một số shells khác.
11. Bash 4 trở lên cho associative arrays.
12. Một số grammar constructs mới làm parser cũ lỗi trước khi guard runtime có thể chạy; cần launcher guard hoặc tách source.
13. Glob/regex/errexit/pipefail semantics và việc load profile có thể khác; phải test đúng mode.
14. Không, nếu Bash 5 thực sự là contract và có runner/version chứng minh; chỉ yêu cầu rõ và test phù hợp.
15. External utility interface; shell parser chỉ tách command và arguments.
16. Implementation của grep hoặc flags được cung cấp khác; không mặc định PCRE có ở mọi image.
17. PATH/shims/functions có thể chọn một tool/version khác dù tên command giống nhau.
18. Không; mount namespaces, volumes và container filesystem có thể map khác.
19. Không; WSL là Linux userland, Windows native PowerShell dùng API/parser khác.
20. Không; edition/version mặc định encoding, runtime và xử lý native args có thể khác.
21. Không; `$LASTEXITCODE` thường numeric native process code, còn `$?` là Boolean status statement.
22. Không; Get-Location trả provider location, có thể là Registry trên Windows.
23. Vì input bị parse thành PowerShell source, mở command/code injection.
24. Giữ dữ liệu expansion thành một argument và tránh splitting/globbing tại lượt parse hiện tại; không tạo Bash arrays hoặc utility flag còn thiếu.
25. Executable đích có thể parse token bắt đầu `-` như option; dùng `--` nếu hỗ trợ hoặc safe pathname.
26. Không; launcher có PATH/env, shell functions và executable selection riêng.
27. Root/admin có thể che lỗi permission trong production và làm tests gây side effects nguy hiểm hơn.
28. Có khi chúng nằm trong miền đầu vào cam kết; nếu không hỗ trợ phải công bố rõ, không chấp nhận silent corruption.
29. C locale thường byte-oriented, có thể không đáp ứng Unicode collation/normalization nghiệp vụ.
30. Chúng là ba kênh/loại thông tin khác nhau; chỉ một kênh có thể che lỗi hoặc PASS giả.
31. Command substitution loại trailing newlines; dùng file fixtures/byte arrays để so chính xác.
32. Unit/parse test có thể bỏ qua shebang, PATH, CWD, permission, native argv và caller error propagation.
33. Không; required target chưa đo là thiếu bằng chứng, cần run hoặc quyết định điều chỉnh scope.
34. Khi phải xác minh Windows ACL/process/native CLI, macOS BSD utilities, filesystem hay kernel-specific behavior.
35. Chưa đủ; phải nói rõ contract yêu cầu POSIX hay Bash. Arrays là vấn đề nếu target không cung cấp Bash phù hợp.
36. Blocker cho required target fail/security, major cho thiếu dependency/coverage đáng kể, minor cho cải thiện không làm sai contract, question khi cần thêm ngữ cảnh.
37. Không biết yếu tố nào gây khác biệt; A/B thay một trục giúp xác lập nguyên nhân.
38. Finding có vị trí/source, impact theo target, evidence, action cụ thể và cách xác minh trước approve.
39. Logs có thể lộ credentials, tokens và metadata nội bộ; dùng allowlist và redact theo quyền.
40. Supported/unsupported OS/shell/versions, launcher, external tools, fixtures, static/runtime results, trạng thái PASS/FAIL/SKIP/INFRA ERROR, limitations và provenance.

### 25.1. Cách chấm phần review

Không chỉ nhớ tên command. Một câu trả lời tốt phải nêu được **đối tượng đang kiểm tra**, **môi trường nào thực thi nó**, **kết quả có thể đo** và **giới hạn kết luận**. Chẳng hạn “Bash 5 đã chạy” chưa đủ nếu target sản phẩm bắt buộc Bash 4 hoặc macOS BSD tools.

### 25.2. Bài tập viết comment

Một diff thêm `grep -P` vào script được quảng cáo POSIX sh trên Linux và macOS. Hãy viết comment có:
- Finding: external grep option PCRE không được bảo đảm ở mọi target.
- Impact: macOS/BSD grep hoặc BusyBox có thể không hỗ trợ.
- Action: nếu regex đủ đơn giản, dùng ERE được hỗ trợ; nếu PCRE bắt buộc, pin grep và update contract.
- Evidence: shell parse test + runtime test regex trên cả target và expected stdout/status.

Không cần chạy một payload có tác động thật để chứng minh dependency mismatch.

## 26. Checklist đánh giá shell, phiên bản và nền tảng mục tiêu

Reviewer có thể dùng checklist sau theo một quy trình có bằng chứng. Những mục “không áp dụng” phải có lý do; không lấy một hàng chưa chạy làm PASS.

| Câu hỏi trước khi approve | Bằng chứng/tiêu chí |
|---|---|
| **Scope đã ghi?** | Supported/unsupported OS, minimum shell version, utility dependencies. |
| **Ai thực sự gọi script?** | CI/service/task runner command, không chỉ filename. |
| **Shebang đúng?** | Interpreter path có thật, entry point tương ứng, line endings chuẩn. |
| **Không nhầm sh với Bash?** | Nếu POSIX, không có Bashisms; nếu Bash, launcher gọi Bash đúng. |
| **Version tối thiểu được xác minh?** | Features và docs khớp bản thấp nhất trong matrix. |
| **Có những options cần bật?** | `pipefail`, `extglob`, glob behavior/strict modes được cấu hình rõ. |
| **Đường command tra cứu rõ?** | PATH/executable/version không phụ thuộc profile cá nhân. |
| **External tools có contract?** | GNU/BSD/BusyBox differences đã kiểm tra hoặc pin. |
| **Có nhiều runtimes?** | Python/Node/Java/PowerShell version và launcher chain được kiểm tra. |
| **PowerShell edition/OS rõ?** | 5.1 vs 7+, Windows-only modules/Registry/native process behavior. |
| **CWD được xác định?** | Relative input/output dựa trên base đã công bố. |
| **Thư mục chứa script có bị nhầm CWD?** | Test từ ít nhất một CWD khác nếu hợp đồng cho phép. |
| **Arguments chứa spaces được giữ?** | Quoting/`"$@"`/Bash array hoặc argv API đúng. |
| **Input bắt đầu dấu - được xử lý?** | Có strategy theo executable contract, không giả mọi tool hỗ trợ `--`. |
| **Có dữ liệu bị parse thành code?** | Tránh `eval`, dynamic `sh -c`, `Invoke-Expression` từ input ngoài. |
| **Quyền tối thiểu đúng?** | Test dưới effective user/token theo môi trường thực. |
| **Có nâng quyền không cần thiết?** | Không thêm `sudo`/`chmod 777` để che lỗi. |
| **Container/mount/PID namespace rõ?** | Test filesystem view/user mapping thật của workload. |
| **Windows/Unix file behaviors được xem?** | Path, case, symlink, CRLF, BOM, execution policy có scope. |
| **Locale và encoding xác định?** | `LC_ALL`, `LANG`, `TZ` và text protocol được kiểm tra. |
| **Có static parse checks?** | Shell target phù hợp: `sh -n`, `bash -n`, PowerShell parser/lint. |
| **Có linter cấu hình đúng?** | ShellCheck target shell, PSScriptAnalyzer nếu thuộc toolchain được duyệt. |
| **Có contract tests?** | stdout/stderr/exit code/file outputs/side effects assert rõ. |
| **Có negative cases?** | Missing args, bad input, missing file/tool, nonzero child status. |
| **Có dữ liệu biên hợp đồng?** | Spaces, Unicode, empty, newline, leading dash, metacharacters as text. |
| **Có kiểm tra output exact bytes nếu cần?** | Dùng file/byte API; không mất trailing LF qua command substitution. |
| **Có timeouts/cleanup an toàn?** | Chỉ dọn files/child processes test sở hữu, không dùng path xóa rộng. |
| **Required matrix chạy thực?** | Không coi SKIP/INFRA ERROR là PASS. |
| **CI image/runtime có provenance?** | OS release/digest, architecture, shell path/version, external tool versions. |
| **Lỗi security/secret có được bảo vệ?** | Không log toàn bộ env/argv, không source untrusted configs. |
| **Known limitations có owner?** | Những target chưa hỗ trợ được nói rõ, có quyết định release. |
| **Sau khi sửa có regression không?** | Fixture cụ thể và assertions chạy trên các target bị ảnh hưởng. |

### 26.1. Mẫu biên bản quyết định PR

~~~text
Review scope:
  Script: <đường dẫn đã được giao>
  Caller/launcher: <lệnh thật, đã lọc thông tin bí mật>
  Required shell: <POSIX sh / Bash >= N / PowerShell >= N>
  Required platforms: <OS + version + architecture>
  External dependencies: <executable + version + required options>

Findings:
  BLOCKER: <vấn đề + target + bằng chứng + fix>
  MAJOR: <phạm vi thiếu chứng cứ + việc cần làm>
  MINOR: <khuyến nghị ngoài critical path>
  QUESTION: <điều kiện cần xác nhận>

Tests:
  Syntax/lint: <tool/version/status theo target>
  Contract: <input/output/error/side effect results>
  CI matrix: <PASS/FAIL/SKIP/INFRA ERROR theo target>

Decision:
  APPROVE / REQUEST CHANGES / NEED MORE EVIDENCE
  Reason: <liên hệ trực tiếp đến required contract>
  Owner and regression follow-up: <được chỉ định theo quy trình nhóm>
~~~

### 26.2. Định nghĩa “có bằng chứng đủ”

Không phải mọi mục trong checklist phải có một pipeline dài. Một script nội bộ chỉ chạy Bash 5 trên một container có thể chứng minh bằng image pin + Bash 5 runtime test + shellcheck và cases quan trọng. Một script cam kết macOS, Debian, Alpine và Windows native đòi những runners/cases khác hẳn. Kết luận phải tỷ lệ với **phạm vi được cam kết và hậu quả khi fail**.

### 26.3. Bản đồ quyết định review ngắn

~~~text
       Nhận PR có thay đổi script
                  |
                  v
        Contract đã rõ shell/OS?
          /                    \
        Chưa                   Có
         |                     |
         v                     v
    Yêu cầu công bố      Đọc invocation chain
         |                     |
         +----------+----------+
                    |
                    v
        Grammar phù hợp interpreter?
             /              \
           Không             Có
            |                |
            v                v
    Sửa source/launcher   Kiểm tool flags,
    hoặc đổi contract     CWD/PATH/identity
            |                |
            +--------+-------+
                     |
                     v
      Tests đạt mọi required target?
            /                  \
          Chưa                 Có
           |                    |
           v                    v
    REQUEST CHANGES /       APPROVE theo
    NEED MORE EVIDENCE      review policy
~~~

Điểm mấu chốt là **không tự kéo một target ngoài scope vào nhóm bắt buộc** và cũng **không tự bỏ target bắt buộc khi nó fail**. Thay đổi support contract phải là quyết định có chủ sở hữu, chứ không phải tác dụng phụ của một PR.

## 27. Tài liệu chính thức để đối chiếu trong review

Các tài liệu sau cung cấp ngữ pháp, API và ví dụ theo từng runtime. Hãy tra cứu **đúng phiên bản** mà dự án cam kết; không mặc định trang tài liệu hiện tại mô tả mọi shell/OS đời cũ.

- [The Open Group — POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html): shell grammar, tokenization, quoting, expansions, redirections, pipeline và exit status.
- [The Open Group — sh](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/sh.html): invocation semantics của POSIX shell utility.
- [The Open Group — test](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/test.html): `test` và `[ ... ]`.
- [The Open Group — printf](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/printf.html): portable output formatting.
- [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/): Bash-specific features, arrays, expansions, startup files và POSIX mode.
- [ShellCheck](https://www.shellcheck.net/): static analysis cho shell scripts; cần chọn target shell đúng.
- [Bats-core documentation](https://bats-core.readthedocs.io/): shell test structure và output/status assertions.
- [Microsoft Learn — PowerShell about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing): PowerShell parser và native argument passing.
- [Microsoft Learn — about_Automatic_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_automatic_variables): `$?`, `$LASTEXITCODE` và biến runtime.
- [Microsoft Learn — Get-Location](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/get-location): filesystem/provider locations.
- [Microsoft Learn — Start-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process): working directory, arguments và process launch.
- [Microsoft Learn — about_Execution_Policies](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies): script execution policies; đây không phải sandbox bảo mật.
- [Pester documentation](https://pester.dev/docs/quick-start): tổ chức bài test PowerShell và assertions.
- [GNU Coreutils manual](https://www.gnu.org/software/coreutils/manual/coreutils.html): các tiện ích GNU và features không mặc nhiên có ở BSD/BusyBox.
- [Python subprocess](https://docs.python.org/3/library/subprocess.html): `shell=False`, argv, `cwd`, exit code, timeout và streams.
- [Node.js child_process](https://nodejs.org/api/child_process.html): `spawn`, `exec`, `shell` và process management.
- [Java ProcessBuilder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ProcessBuilder.html): executable, arguments, environment, working directory và I/O.
- [Dockerfile reference — WORKDIR](https://docs.docker.com/reference/dockerfile/#workdir): image working directory contract.
- [OWASP OS Command Injection Defense](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html): tách executable, data và least privilege.

**Giới hạn tham khảo:** Tài liệu cung cấp quy tắc theo chuẩn hoặc phiên bản; nó không thay kiểm thử chính shell binary, utilities, CI image và OS trong môi trường thực tế. Một URL đúng không đồng nghĩa câu lệnh trong PR đã được chứng minh tương thích.

## 28. Tổng kết: “review tính di động” là kiểm tra hợp đồng thực thi

Kiểm tra shell, phiên bản và nền tảng mục tiêu phải bắt đầu từ **môi trường thực sự chạy script**. Reviewer cần phân biệt:

- **Source và invocation:** shebang hoặc extension không luôn quyết định interpreter, đặc biệt khi caller gọi `sh file`, `bash file` hoặc `pwsh -File`.
- **Shell grammar và version:** Bash arrays, `declare -A`, `[[ ]]`, POSIX `[ ]`, PowerShell objects/modules có hợp đồng khác nhau.
- **External tools:** `sed`, `grep`, `date` và các native CLI có implementation/options riêng.
- **OS và runtime context:** Windows native, WSL, Git Bash, Linux, macOS, container/runner có path, locale, CWD, permissions và process semantics khác nhau.
- **Tests và bằng chứng:** syntax pass không phải behavior pass; phải kiểm tra mã thoát, stdout/stderr, expected files, error branches và minimum supported version.
- **Review disposition:** blocker nếu required target thất bại hoặc có rủi ro bảo mật; yêu cầu chứng cứ nếu chưa test; cho phép dependency rõ ràng nếu nó thuộc phạm vi hỗ trợ đã được quyết định.

~~~text
             Script trong pull request
                        |
                        v
         Xác định contract shell + version + OS
                        |
                        v
            Xác định caller và interpreter
                        |
                        v
               Rà cú pháp shell/version
                        |
                        v
           Rà toolchain và runtime context
                        |
                        v
           Yêu cầu test đúng required targets
                        |
              +---------+---------+
              |                   |
           Chưa đạt             Đã đạt
              |                   |
              v                   v
        Fix / evidence /        Approve theo
        contract decision       review policy
~~~

**Ghi nhớ cuối bài:** **Một script không “portable” chỉ vì nó có đuôi .sh hoặc đã chạy được trên laptop.** Một đánh giá có giá trị phải chỉ ra **shell nào, phiên bản nào, OS nào, phụ thuộc nào**, chứng minh hành vi trên các target đã cam kết, và đưa ra nhận xét sửa được — không nhầm lỗi runtime với lỗi parser, cũng không yêu cầu tác giả hỗ trợ những nền tảng nằm ngoài contract.
