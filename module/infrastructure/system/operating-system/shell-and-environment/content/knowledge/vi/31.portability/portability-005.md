# Tùy chọn lệnh, định dạng đầu ra và mặc định phụ thuộc nền tảng

Một script chạy đúng trên Ubuntu nhưng lỗi khi chuyển sang macOS vì `sed -i` yêu cầu tham số khác; lệnh `date -d` chạy được trên GNU/Linux nhưng không có trong `date` của BSD; một báo cáo dựa vào `ls -l` lại đổi cột khi tên người dùng hoặc locale khác; trong PowerShell, `ls` có thể là alias của `Get-ChildItem` chứ không phải chương trình Unix. Những sự cố ấy là vấn đề **tính di động của giao diện dòng lệnh**: cùng tên lệnh không nhất thiết có cùng bộ tùy chọn, cách diễn giải tham số, cấu trúc đầu ra hay giá trị mặc định.

Bài thuộc chương **Tính di động** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu module là làm chủ shell, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline, mã thoát và việc tự động hóa an toàn trên Bash lẫn PowerShell. Chủ đề trực tiếp ở đây là **tùy chọn lệnh, định dạng đầu ra và mặc định phụ thuộc nền tảng**: cách nhận biết một lệnh thuộc chuẩn hay extension, chọn cú pháp tương thích, xử lý đầu ra dưới dạng dữ liệu và kiểm chứng script trong đúng môi trường đích.

> **Nguyên tắc:** Tên lệnh giống nhau không tạo ra hợp đồng hành vi giống nhau. Muốn script chạy được nhiều nền tảng, hãy xác định rõ **shell nào phân tích cú pháp**, **implementation nào thực thi utility**, **tùy chọn nào được hỗ trợ**, **output được thiết kế cho người hay cho máy đọc**, và **mặc định nào có thể thay đổi**. Nếu không thể dùng một giao diện chung, hãy tách adapter cho từng nền tảng.

## 1. “Portable” là portable trong phạm vi nào?

Tính di động không phải nhãn tuyệt đối. Cần nêu tập môi trường mục tiêu và những hành vi được bảo đảm.

| Mục tiêu | Ví dụ phạm vi | Điều cần kiểm tra |
| --- | --- | --- |
| POSIX shell script | Các hệ có `/bin/sh` tương thích POSIX và utilities cần thiết | Cú pháp shell, utility options, locale |
| GNU/Linux | Linux với GNU coreutils, GNU sed, GNU grep | Phiên bản, distro, flags/format GNU |
| macOS/BSD | macOS dùng các BSD-flavored utilities | `date`, `sed`, `stat`, `readlink` khác GNU |
| BusyBox/Alpine | Image tối giản có nhiều utility applets | Applet nào được build và option nào có |
| Git Bash/MSYS2/Cygwin | POSIX-like tools trên Windows | Path conversion, executable ưu tiên, encoding |
| WSL | Linux userspace chạy trong môi trường WSL | Linux toolchain, mount Windows, CRLF/path |
| Windows CMD | `cmd.exe` và chương trình Windows | `%VAR%`, `PATHEXT`, code page, `ERRORLEVEL` |
| Windows PowerShell 5.1 | Pipeline đối tượng và native Windows tools | Cmdlet/alias, encoding mặc định, tham số |
| PowerShell 7+ | PowerShell đa nền tảng | Edition/version, native argv, filesystem |
| CI/container | Image/runner được chọn cho job | Shell mặc định, executable, locale, mount, PATH |

Một lời hứa như “script chạy trên Linux” còn thiếu: Linux container có thể chỉ có BusyBox `sh`, trong khi máy developer có Bash và GNU utilities đầy đủ. Tương tự, “PowerShell script” chưa nói đó là Windows PowerShell 5.1 hay PowerShell 7 trên Linux.

### 1.1. Chuẩn không đồng nghĩa mọi công cụ có mặt

POSIX xác định nhiều utility và một tập hành vi chung, nhưng không chuẩn hóa mọi option của GNU/BSD. Một hệ “Unix-like” cũng có thể thiếu utilities tùy chọn, thiếu locale nhất định hoặc có PATH khác. **Ghi rõ dependency của script** thay vì suy từ tên hệ điều hành.

### 1.2. Chạy được và cho kết quả đúng là hai tiêu chí

Một command có thể trả exit code `0` trên hai máy nhưng tạo dữ liệu **khác thứ tự, khác encoding, khác timezone hoặc khác dòng phân tách**. Kiểm thử portability phải so cả đầu ra có ý nghĩa nghiệp vụ, không chỉ “lệnh không báo lỗi”.

## 2. Những lớp quyết định hành vi của một command

```text
Command người dùng viết
          |
          v
Shell parser: quotes, expansions, redirection, pipeline
          |
          v
Command resolution: aliases/functions/builtins/PATH/shims
          |
          v
Executable / cmdlet thực sự được chọn
          |
          v
Option parser + defaults + config/environment
          |
          v
Filesystem, locale, timezone, OS APIs
          |
          v
stdout/stderr + exit status + side effects
```

Một sai khác ở bất kỳ lớp nào cũng có thể tạo ra “cùng câu lệnh, khác kết quả”.

### 2.1. Shell và utility là hai chương trình khác nhau

Bash có thể mở rộng `*.txt` thành danh sách tên file **trước khi** utility được chạy. PowerShell thường truyền wildcard cho cmdlet hoặc mở rộng theo cơ chế riêng, còn CMD có hành vi khác. Lệnh `grep` ở hai môi trường có thể giống executable nhưng nhận **argv khác**.

### 2.2. Alias không phải executable

Trong PowerShell, `ls` thường là alias của `Get-ChildItem`; trong Bash, `ls` thường giải quyết tới chương trình `ls` bên ngoài nếu không có alias/function khác. Một script gọi `ls -la` có thể hoạt động trong Bash nhưng không có ý nghĩa tương đương với alias `ls` trong PowerShell.

### 2.3. PATH làm thay đổi implementation

`/usr/bin/sed`, `/opt/homebrew/bin/gsed` và `/bin/busybox sed` có thể hỗ trợ các option khác nhau. Đừng dựa vào việc gõ `sed` trong terminal developer để đoán implementation mà cron/container/CI runner sẽ chọn.

## 3. Tùy chọn ngắn, tùy chọn dài và dấu `--`

Một số utility tuân theo convention phổ biến:

```text
program -a -b value operand
program --long-option=value operand
program -- operand-starting-with-dash
```

Nhưng đây không phải một grammar phổ quát cho tất cả chương trình.

### 3.1. Tùy chọn dài là extension chứ không phải bảo đảm POSIX

```sh
# GNU-style option ví dụ:
# ls --color=auto
```

Nhiều GNU utilities dùng `--long-option`. Một BSD utility hoặc BusyBox applet có thể không hỗ trợ option tương đương. POSIX thường chuẩn hóa các short options cụ thể và option syntax guidelines, không buộc mọi utility hiểu mọi GNU long flag.

### 3.2. `--` thường kết thúc option parsing, nhưng phải kiểm tra utility

```sh
# Trên utility có hỗ trợ --:
# rm -- '-strange-file'
```

Dấu `--` phổ biến để nói phần sau là operands, nhưng không phải mọi command/custom tool hiểu nó. Với tool POSIX hoặc portable hơn trong một tình huống cụ thể, **dùng path có tiền tố `./`** cũng giúp tên file bắt đầu bằng dấu trừ không bị hiểu là option:

```sh
# Minh họa path, KHÔNG thực thi nếu file thật không được phép xóa:
# rm ./-strange-file
```

**An toàn:** Không biến ví dụ về `rm` thành một lệnh xóa dữ liệu thật; luôn xác minh path, owner, dữ liệu đầu vào và yêu cầu nghiệp vụ trước khi thao tác phá hủy.

### 3.3. Thứ tự option và operand không giống nhau ở mọi chương trình

Một số GNU utilities hoán vị options và operands; một số BSD/POSIX utilities xử lý theo thứ tự chặt hơn hoặc dừng parse option khi gặp operand đầu tiên. Đặt options **trước** operands theo tài liệu của tool, tránh dựa vào tiện ích của GNU parser nếu muốn portability.

### 3.4. Option gộp và option nhận giá trị

```text
tool -abc
tool -o output.txt
tool -ooutput.txt
```

Không thể mặc định `-abc` là `-a -b -c` nếu một option nhận argument. Không thể mặc định `-ooutput.txt` hợp lệ trong mọi utility. Đọc contract của command thật thay vì suy từ cách viết của công cụ khác.

## 4. Đầu ra cho người đọc khác giao thức cho máy đọc

Các lệnh như `ls`, `df`, `ps`, `ipconfig` hay `Get-Process | Format-Table` được thiết kế để **hiển thị dễ đọc**, không nhất thiết cung cấp schema dữ liệu ổn định.

### 4.1. Những yếu tố làm output thay đổi

- Locale làm đổi text/định dạng số/ngày/thứ tự sort.
- Terminal width có thể làm wrap hoặc cắt cột.
- TTY detection có thể bật màu, dấu progress, layout nhiều cột.
- Option mặc định thay giữa các implementation/version.
- File names có khoảng trắng, tab, newline và ký tự điều khiển.
- Username/groupname có độ dài khác nhau.
- Timezone và daylight saving time.
- Thay đổi giữa stdout và stderr.
- Version mới thêm/bớt field hoặc warning.

### 4.2. Đừng parse giao diện hiển thị bằng số cột cố định

```sh
# Mong manh: không nên suy file size từ một cột của ls -l
# ls -l data.txt | awk '{print $5}'
```

Một vài implementation, locale, file type hoặc format option có thể làm output khác. Nếu cần size file, dùng API filesystem hoặc command được xác định đúng cho platform (`stat` GNU/BSD khác nhau), và phải xem symlinks/units.

### 4.3. Ưu tiên structured output và contract rõ

Nếu công cụ cung cấp JSON ổn định và có tài liệu schema, dùng JSON parser thay vì chia text theo khoảng trắng. Trong PowerShell, ưu tiên **object properties** của cmdlet trước khi gọi `Format-Table`; trong shell POSIX, dùng các format options được chỉ định rõ hoặc một ngôn ngữ/API phù hợp.

### 4.4. Exit code không thể thay việc kiểm tra output

Exit code `0` nghĩa lệnh hoàn thành theo contract của công cụ, nhưng dữ liệu có thể thiếu/khác kỳ vọng. Một báo cáo machine-readable cần kiểm tra cả **status, schema, encoding, range và hậu điều kiện**.

## 5. Khám phá tool đang chạy và đọc tài liệu đúng bản

Để điều tra portability, cần xác minh tên lệnh thực sự được giải quyết đến đâu và thuộc implementation nào.

### 5.1. Trong Bash/POSIX shell

```sh
command -v sed
command -v date
command -v grep
```

`command -v` thuộc nhóm shell facilities, có thể trả path hoặc tên builtin/function tùy command. Trên Bash, `type -a` thường cho thêm thông tin về alias/function/executable cùng tên:

```bash
type -a sed date grep
```

### 5.2. Trong PowerShell

```powershell
Get-Command ls -All
Get-Command grep -All -ErrorAction SilentlyContinue
Get-Command Get-ChildItem -Syntax
```

`Get-Command` phân biệt alias, function, cmdlet và application; đừng dùng `where` trong PowerShell rồi nghĩ chắc đó là Windows `where.exe`, vì `where` có thể là alias `Where-Object`.

### 5.3. Trong CMD

```bat
where.exe python
where.exe find
```

`where.exe` tìm files theo semantics Windows, không liệt kê mọi builtin/alias của shell. Lệnh `find` trong CMD có thể là tiện ích Windows `find.exe` để tìm chuỗi, **không phải** POSIX `find` để duyệt filesystem.

### 5.4. `--version` và `--help` không phổ quát

```sh
# Có thể hoạt động với GNU utility nhưng không chắc với BSD:
# sed --version
# stat --help
```

Nhiều tool BSD dùng `man sed`, `man stat` hoặc usage khi option sai; Windows CMD thường dùng `/?` để xem trợ giúp và PowerShell có `Get-Help`. Đừng viết logic production dùng `tool --version` rồi **mặc định** nó được hỗ trợ trên tất cả OS.

### 5.5. Phiên bản không phải bằng chứng duy nhất về feature

Công cụ được đóng gói lại, build với feature flags khác hoặc có alias/wrapper cùng tên. Capability test cho **option cần dùng** thường hữu ích hơn chỉ kiểm tra `uname -s` hoặc con số version, miễn phép thử là an toàn và không làm thay đổi dữ liệu người dùng.

## 6. GNU, BSD/macOS và BusyBox: cùng tên không cùng option

Bảng sau nêu các **khác biệt thường gặp**, không coi đó là tập hợp quy tắc bất biến cho mọi version/build.

| Utility / tác vụ | GNU/Linux thường gặp | BSD/macOS thường gặp | BusyBox / môi trường tối giản |
| --- | --- | --- | --- |
| Sửa file với `sed` | `sed -i 's/a/b/' file` | Thường `sed -i '' 's/a/b/' file` cho không backup | Tùy applet/build; không suy giống GNU |
| Parse thời gian bằng `date` | `date -d '...'` | Có thể dùng `date -j -f FORMAT INPUT` hoặc `-v` | Có tập options riêng, thường hạn chế |
| Metadata bằng `stat` | `stat -c '%s' file` | `stat -f '%z' file` | Có thể hỗ trợ tập khác hoặc không có |
| Canonical path bằng `readlink` | `readlink -f` thường có | `-f` không luôn có trên các bản macOS cũ | Phụ thuộc phiên bản/build |
| Định dạng của `find` | `-printf` thường có với GNU find | Thường không có GNU `-printf` | Tùy applet |
| Depth của `find` | GNU `-maxdepth` | Các BSD variants có thể hỗ trợ nhưng không POSIX | Tùy implementation |
| `xargs` khi input rỗng | GNU `-r`/`--no-run-if-empty` | Một số BSD có behavior/flag khác | Phụ thuộc build |
| `grep -P` | GNU grep có thể có PCRE tùy build | Không mặc định có trên BSD grep | Không nên kỳ vọng |
| Version sort | GNU `sort -V` | Không phải POSIX; tùy utility | Không chắc hỗ trợ |
| File colors | GNU `ls --color=...` | macOS/BSD thường có `ls -G` | Tùy applet |
| Disk usage | GNU `du -b`/`--bytes` | `-b` không cùng nghĩa hoặc không có | Tùy build |
| Extract text as objects | Không phải Unix pipeline chuẩn | Không phải Unix pipeline chuẩn | PowerShell cmdlets là hệ riêng |

**Không nên** đọc bảng rồi viết logic: “Nếu Linux dùng `-c`, nếu macOS dùng `-f` là xong.” Các lớp như `PATH`, GNU tools cài thêm trên macOS, Homebrew coreutils prefix `g*` hoặc BusyBox applets có thể khiến kết quả khác tên OS.

### 6.1. GNU tools trên macOS và BSD tools trên Linux

Trên macOS, `gsed`/`gdate`/`gstat` có thể hiện diện khi người dùng cài GNU utilities, nhưng không mặc định có. Trên Linux cũng có thể chạy BusyBox hoặc BSD utilities. **Dò executable/feature thực tế** thay vì dự đoán từ system name.

### 6.2. Chú ý `coreutils` không bao phủ mọi lệnh

GNU coreutils có `date`, `stat`, `ls`, `sort`, `du`..., nhưng `sed`, `grep` và `find` thuộc những dự án GNU khác. “Đã cài coreutils” không tự chứng minh có GNU `sed`/`grep`/`find`.

### 6.3. Gắn chặt dependency đôi khi tốt hơn giả vờ portable

Nếu một công việc thực sự cần GNU `date -d` và GNU `find -printf`, có thể **yêu cầu GNU tools như dependency** trong container/CI image thay vì tạo wrapper phức tạp cho mọi UNIX. Tính di động khi ấy nằm ở việc xây cùng môi trường, không phải viết một chuỗi lệnh “phổ quát”.

## 7. Ví dụ thực tế: `sed -i` khác nhau

`sed` là stream editor dùng để biến đổi văn bản. Tuy nhiều thao tác cơ bản khá portable, option **sửa file tại chỗ** `-i` là extension có cú pháp khác nhau.

### 7.1. GNU sed

```sh
# Minh họa thao tác CÓ THỂ THAY ĐỔI file, KHÔNG chạy với file quan trọng:
# sed -i 's/old/new/g' sample.txt
```

GNU `sed -i` có thể nhận suffix backup tùy cách viết; khi không chỉ định suffix, nó thường không tạo backup. Cú pháp suffix và cách ghép option cần xem tài liệu GNU sed version đích.

### 7.2. BSD/macOS sed

```sh
# Minh họa thao tác CÓ THỂ THAY ĐỔI file:
# sed -i '' 's/old/new/g' sample.txt
```

Trong nhiều macOS/BSD sed versions, `-i` yêu cầu argument suffix; chuỗi rỗng nghĩa là không tạo backup. Không chỉ nhìn việc lệnh GNU trả `0` mà kết luận hai cú pháp có thể thay thế nhau.

### 7.3. Giải pháp portable hơn: stdout trước, publish sau

Đối với thao tác quan trọng, tránh yêu cầu `-i` bằng cách dùng `sed` **chỉ đọc input và xuất kết quả**:

```sh
sed 's/old/new/g' source.txt
```

Nếu cần cập nhật file, bước lưu kết quả nên dùng **temporary file được tạo an toàn**, kiểm tra lỗi, preserve metadata khi cần và replace theo lifecycle của ứng dụng. Ví dụ khái niệm:

```text
source.txt
   |
   v
sed / transform -> temp file riêng, được tạo an toàn
   |
   v
validate output + ownership/ACL/mode
   |
   v
publish / replace khi đã thỏa hợp đồng
```

Không dùng `sed ... > source.txt` cho cùng file vì shell có thể truncate nguồn trước khi `sed` đọc. Đừng dùng một tên tạm cố định như `/tmp/file.$$` trong thư mục dùng chung nếu không có cơ chế tạo nguyên tử.

### 7.4. Regex và escape trong `sed`

Ngay cả khi bỏ `-i`, regular expressions và replacement syntax còn có sự khác biệt. POSIX `sed` cơ bản dùng BRE; `-E` cho ERE có trên nhiều hệ hiện đại, nhưng phải xác định phạm vi chuẩn/implementation khi nhắm tới runtime rất cũ. Không xem GNU `\t` trong mọi ngữ cảnh là biểu thức portable nhất; có thể dùng ký tự tab literal khi thiết kế yêu cầu cụ thể.

### 7.5. File endings và binary data

`sed` là công cụ xử lý text theo contract. Trên file CRLF, chuỗi `\r` có thể còn trước newline, khiến pattern `$`/replacement tạo kết quả khác. Đừng coi `sed -i` là API an toàn để xử lý JSON, binary hoặc dữ liệu không đúng encoding.

## 8. `date`: một cặp option khác nhau hoàn toàn

GNU `date` hỗ trợ những cách parse/format tiện lợi như:

```sh
# GNU-style:
# date -d '2027-01-03 12:00 UTC' '+%Y-%m-%dT%H:%M:%S%z'
```

BSD/macOS `date` thường có grammar khác, chẳng hạn:

```sh
# BSD/macOS-style (minh họa ý tưởng parse theo format):
# date -j -f '%Y-%m-%d' '2027-01-03' '+%Y%m%d'
```

**Không** dịch máy móc `-d` thành `-j`; mỗi option có nghĩa riêng và còn phụ thuộc timezone, format, parsing rules.

### 8.1. Phân biệt format với parse

```sh
date '+%Y-%m-%d'
```

Một số format specifiers trong `strftime` phổ biến giữa GNU/BSD, nhưng mức hỗ trợ và behavior cũng phụ thuộc libc/locale. Việc format **thời gian hiện tại** thường dễ portable hơn parse một chuỗi ngôn ngữ tự nhiên như “next Friday”.

### 8.2. Dùng UTC cho dữ liệu giao tiếp giữa hệ thống

```sh
# Thường phổ biến trên Unix-like có date hỗ trợ -u:
date -u '+%Y-%m-%dT%H:%M:%SZ'
```

Lệnh chỉ format current time, không tự bảo đảm đồng hồ đúng, không đổi timezone của scheduler và không chứng minh file data đang dùng UTC. Nếu ngày giờ là dữ liệu nghiệp vụ, cần chỉ rõ timezone và xử lý DST/leap seconds theo hợp đồng.

### 8.3. Một phép parse ngày nên thuộc về runtime biết timezone

Nếu workflow cần cộng 30 ngày, parse timezone offset, calendar calculations hoặc “ngày cuối tháng”, một thư viện datetime của Python/JavaScript/.NET có kiểm soát phiên bản và timezone database thường đáng tin hơn ghép nhiều variant `date` qua shell.

### 8.4. Dấu `%` còn có thể bị scheduler diễn giải

Trong một số cron implementations, một `%` chưa escape trong crontab command field có ý nghĩa riêng. Điều này **khác** `date` format parser: khi câu lệnh đi qua cron rồi shell rồi `date`, cần xét cả ba parser. Đưa phần format vào script có shebang rõ giúp giảm lỗi.

## 9. `stat`: cùng metadata, option format khác

Muốn kích thước file tính bằng byte:

```sh
# GNU stat:
# stat -c '%s' data.bin

# BSD/macOS stat:
# stat -f '%z' data.bin
```

Hai cách cùng hướng tới size, nhưng `-c` ở GNU là format string còn `-f` ở BSD/macOS thường dùng format string. Trong GNU `stat`, `-f` lại có ý nghĩa **filesystem status**, không tương đương BSD `-f FORMAT`.

### 9.1. Metadata phụ thuộc đối tượng và option dereference

Symlink, directory và regular file không cùng cách diễn giải size. Các flags `-L`/`-h`/`-F`/`-f` (nếu có) có semantics khác giữa implementations. Trước khi xây parser, xác định bạn cần metadata của **link hay target**, byte size hay block usage.

### 9.2. Output `stat` mặc định dành cho người

```sh
stat data.bin
```

Định dạng mặc định chứa tên file, timestamps, mode, ownership... không ổn định giữa GNU/BSD. Nếu có thể, dùng **format specifier cụ thể** được tool thực hỗ trợ hoặc API filesystem ở ngôn ngữ ứng dụng.

### 9.3. Không lấy kích thước từ `ls -l`

Những field trong `ls -l` có thể thay layout theo ACL indicators, owner/group names, file type hoặc phiên bản. Dùng `stat` hoặc API file metadata tương ứng rõ hơn, miễn đã chọn implementation đúng.

## 10. `grep`: basic, extended và PCRE không thể trộn tùy ý

`grep` thường hỗ trợ POSIX BRE mặc định và `-E` cho extended regular expressions; GNU `grep -P` là extension theo PCRE availability.

| Cú pháp/mục tiêu | Ý nghĩa | Khả năng portable |
| --- | --- | --- |
| `grep 'abc' file` | Basic regular expression | Rộng trên Unix-like |
| `grep -F 'a.b' file` | Tìm fixed string | POSIX; tránh regex metacharacters |
| `grep -E 'a|b' file` | Extended regex | POSIX ERE |
| `grep -P '\d+' file` | PCRE-like regex | Không portable; phụ thuộc GNU build |
| `grep -r pattern dir` | Recursive search | Phổ biến nhưng không nằm trong POSIX grep chuẩn |
| `grep -o pattern file` | Chỉ in matching portion | Phổ biến nhưng không chuẩn POSIX grep mọi phiên |
| `grep --color=auto` | Highlight match | GNU-style, không portable |

### 10.1. Nếu mục tiêu là literal text, dùng `-F`

```sh
printf '%s\n' 'a.b' 'acb' | grep -F 'a.b'
```

Không cần escape `.` bằng regex khi chỉ tìm chuỗi literal. Đây là một cách giảm lỗi giữa các regex engines.

### 10.2. Pattern bắt đầu bằng `-`

```sh
printf '%s\n' '-warning' 'ok' | grep -F -e '-warning'
```

`-e` cho phép chỉ định pattern, kể cả bắt đầu bằng `-`, theo POSIX grep. Đây là ví dụ an toàn và không phụ thuộc GNU `--`.

### 10.3. Dữ liệu tìm kiếm có thể không phải text “dòng”

NUL bytes, invalid UTF-8, CRLF, dòng rất dài hoặc binary files có thể làm GNU/BSD grep xử lý khác (như báo “binary file matches”). Nếu dữ liệu máy cần parse chắc chắn, quy định encoding/framing và dùng parser phù hợp thay vì trông chờ grep heuristics.

## 11. `find`: portable expressions khác GNU extensions

`find` duyệt cây thư mục và áp biểu thức cho các path tìm được. Nhiều test cơ bản và `-exec` có trong POSIX, nhưng không thể coi tất cả option GNU find là chuẩn chung.

### 11.1. `-maxdepth` không phải option POSIX

```sh
# Extension GNU và một số implementations:
# find . -maxdepth 1 -type f
```

Một số BSD variants có hỗ trợ nhưng không bắt buộc; trên BusyBox tùy build. Nếu cần giới hạn depth một cách ổn định giữa nền tảng, dùng API filesystem hoặc adapter riêng cho từng implementation đã kiểm chứng.

### 11.2. GNU `find -printf` khác shell `printf`

```sh
# GNU find extension:
# find . -type f -printf '%p\t%s\n'
```

Nhiều BSD `find` không có `-printf` dù shell vẫn có `printf`. Đây là **hai chương trình với hai grammar**. Nếu cần metadata dạng schema, dùng API ứng dụng hoặc adapter đã chọn đúng công cụ.

### 11.3. `-exec` tránh parse tên file từ danh sách text

```sh
# Chỉ đọc, hiển thị path:
find . -type f -exec printf 'file=%s\n' '{}' ';'
```

POSIX `find -exec command '{}' ';'` truyền pathname dưới dạng argument, tránh tách theo whitespace như `find | xargs` thông thường. Với tool có side effect, vẫn kiểm tra operand bắt đầu bằng dấu `-` và cách command xử lý path.

### 11.4. `-exec ... {} +` có thể gộp arguments

```sh
find . -type f -exec printf '%s\n' '{}' +
```

Trong POSIX hiện đại, dạng `+` có thể ghép nhiều pathname vào một lần gọi; command phải hỗ trợ **nhiều operands**. Đừng dùng nó để chạy tool chỉ nhận một file rồi kỳ vọng semantics như `;`.

### 11.5. File names có thể chứa newline

POSIX filename có thể chứa tab/newline, còn NUL và slash đóng vai trò phân cách. `find -print` dùng newline nên output **không có framing an toàn** cho mọi pathname. Khi cần truyền danh sách file qua pipe, chọn NUL-delimited format nếu cả hai tool hỗ trợ, hoặc API truyền argument/iterator trực tiếp.

## 12. `xargs`: khác biệt khi input rỗng và khi tên file phức tạp

`xargs` ghép input thành command arguments. Khi input không có operands, GNU `xargs` mặc định có thể vẫn gọi command, trong khi một số BSD implementations có behavior khác.

### 12.1. `xargs -r` không phải option POSIX chuẩn

```sh
# GNU-style; không thực thi command nguy hiểm:
# printf '' | xargs -r printf 'example\n'
```

`-r`/`--no-run-if-empty` trên GNU thường ngăn gọi command khi không có input. BSD/macOS có thể có tùy chọn/behavior khác. Với command xóa, publish hay gửi request, **không dựa vào mặc định** của `xargs`.

### 12.2. `-print0`/`-0` dùng NUL-delimited records

```sh
# Chỉ minh họa, yêu cầu hai utility cùng hỗ trợ option:
# find . -type f -print0 | xargs -0 tool
```

NUL framing xử lý whitespace/newline trong pathname tốt hơn định dạng mỗi dòng, nhưng các flag này không phải contract chung của những utility rất cũ. `-0` ở consumer không giúp gì nếu producer vẫn xuất newline.

### 12.3. Batching thay đổi số lần gọi

`xargs` có thể gộp nhiều path theo giới hạn argv. Nếu ứng dụng cần một process cho **mỗi** file, nên dùng `find -exec tool '{}' ';'` hoặc API iterator. Nếu tool chấp nhận nhiều paths, `-exec ... {} +` có thể tiện hơn pipeline qua text.

### 12.4. Không thể “quote lại” dữ liệu đã mất framing

```sh
# Mong manh: khoảng trắng/newline trong pathname phá danh sách:
# find . -type f | xargs tool
```

Nếu producer đã mất ranh giới records, thêm quotes ở command sau không khôi phục được danh sách gốc.

## 13. `ls`: bố cục, màu, thời gian và case sensitivity

`ls` phục vụ con người đọc terminal; output mặc định có thể khác khi TTY, locale, OS hoặc option khác.

### 13.1. `--color` và `-G`

```sh
# GNU ls:
# ls --color=auto

# BSD/macOS ls thường gặp:
# ls -G
```

Cùng mục tiêu hiển thị màu nhưng grammar khác. GNU có `LS_COLORS`, BSD/macOS thường dùng `CLICOLOR`/`LSCOLORS` theo implementation. Không parse escape sequences như dữ liệu.

### 13.2. `ls -1` vẫn không phải filename protocol an toàn

```sh
ls -1
```

Một entry trên mỗi dòng thuận mắt, nhưng filename có newline khiến không thể phân biệt biên records đáng tin. Dùng API filesystem hoặc định dạng NUL-delimited trong tool đã kiểm chứng.

### 13.3. `ls -l` không tạo schema cột cố định

Timestamp có thể hiển thị năm thay vì giờ; ACL/xattrs indicators và tên user/group khác. Các script kiểu `ls -l | awk '{print $5}'` dễ sai. Đối với file size dùng metadata API hoặc `stat` đã chọn đúng GNU/BSD variant.

### 13.4. Case sensitivity tùy filesystem và directory

Linux filesystems thường phân biệt hoa/thường; macOS volumes và Windows configurations có thể có behavior khác. Đừng mặc định `Config.toml` và `config.toml` luôn là hai file khác nhau hoặc luôn là một.

## 14. `readlink`, `realpath` và canonical path

GNU `readlink -f` thường resolve symlinks và chuẩn hóa pathname theo rule cụ thể; trên macOS/BSD phiên bản cũ `-f` có thể vắng mặt. `realpath` cũng không có cùng option và availability trên mọi Unix/Windows.

### 14.1. Chuẩn hóa path khác xử lý chuỗi

`.`/`..`, symlink, permission, path component không tồn tại và working directory đều tác động đến kết quả. Chỉ xóa `..` bằng string replacement không thay OS path resolution.

### 14.2. Path đã canonicalize vẫn có thể bị thay

Nếu directory do attacker kiểm soát, symlink hoặc pathname có thể bị thay giữa `realpath` và lần mở file sau. Với thao tác nhạy cảm, dùng file descriptor/handle và policy phù hợp, không coi một chuỗi absolute path là bằng chứng an toàn.

### 14.3. Chọn API khi cần portable paths

Trong ứng dụng chạy đa OS, một API path/filesystem của Python/.NET/JavaScript có thể dễ kiểm thử hơn nhiều biến thể `readlink`/`realpath`. Nhưng API ấy vẫn có semantics về việc follow symlinks, path không tồn tại và permissions, nên phải nêu rõ hợp đồng.

## 15. `du`, `df` và kích thước: đơn vị khác, metric khác

### 15.1. Human-readable output không nên dùng làm số byte chính xác

```sh
du -h .
df -h .
```

Các suffix K/M/G, rounding, block size và locale có thể khác implementation. Không dùng `du -h | awk ...` để tính quota hoặc billing nếu yêu cầu số byte chính xác.

### 15.2. `BLOCKSIZE` và block count có thể khác

`BLOCKSIZE`, `BLOCK_SIZE`, `DU_BLOCK_SIZE` hoặc option như `-k` có thể làm thay units trên GNU/BSD theo rules khác nhau. Chỉ biết con số `1042` từ `du` chưa đủ xác định đó là KiB, filesystem blocks hay metric khác.

### 15.3. Apparent size khác disk usage

Một sparse file có apparent length lớn nhưng dùng ít allocated blocks. `stat` file size, `du` allocated blocks và `df` free space **không đo cùng đại lượng**. Nếu viết cross-platform reporting, định nghĩa đơn vị và metric ngay trong output schema.

### 15.4. Cần bytes chính xác thì dùng metadata API

Một ứng dụng có thể dùng filesystem API của runtime thay vì parse default output của `du` hoặc `ls`; vẫn phải quy định có follow symlink không, file có thể thay khi đo không và permission errors được xử lý ra sao.

## 16. `cp`, `mv`, `rm` và `tar`: metadata cũng là tính đúng

Những command này có **side effect** nên portability liên quan ownership, ACL, symlinks, timestamps và atomicity, không chỉ option spelling.

### 16.1. `cp -a` không phải POSIX portable mode

`cp -a` ở GNU thường mang ý nghĩa archive/preserve. BSD/macOS có các option như `-p` và `-R`, nhưng không thể coi `cp -a` và `cp -pR` là tương đương cho mọi metadata, resource fork, xattrs hoặc ACL.

### 16.2. `mv` không phải atomic publish trên mọi filesystem

Một rename trong cùng filesystem thường có tính nguyên tử ở mức directory entry theo điều kiện OS. Di chuyển qua filesystem boundary có thể thành copy rồi delete, không giữ cùng tính atomicity/metadata. Không hứa deploy transaction chỉ dựa vào một lệnh `mv` mà không biết storage.

### 16.3. `rm -rf` là lựa chọn nguy hiểm để “test tính tương thích”

`rm -r`/`rm -f` có mặt rộng, nhưng behavior với symlink, directory permissions, mount points, option `--preserve-root` và protected files có thể khác. **Không test flags bằng cách xóa thật**. Với thao tác phá hủy, dùng fixture sandbox riêng, kiểm tra target, scope và rollback.

### 16.4. `tar`: GNU tar, bsdtar và BusyBox tar

```sh
# Minh họa, không tự tạo/giải nén archive chưa được kiểm duyệt:
# tar -cf backup.tar file1 file2
# tar -xf backup.tar
```

Mức tương thích còn phụ thuộc archive format (ustar/pax/GNU extensions), symlink traversal, xattrs, ACL, ownership, compression options và path security. Một archive từ nguồn chưa tin cậy có thể chứa entry `..` hoặc absolute paths; cần chính sách giải nén chống path traversal và overwrite.

### 16.5. Bảo toàn dữ liệu không đủ nếu quyền file bị thay

Copy script từ Unix qua Windows có thể làm mất executable bit hoặc khác line endings; copy config nhạy cảm có thể mất ACL. Kiểm tra những metadata cần thiết trên **nền tảng đích**, không chỉ check file tồn tại.

## 17. `echo` và `printf`: output tưởng đơn giản nhưng có sai khác

`echo` là công cụ thường có dưới dạng shell builtin hoặc executable. Hành vi với option `-n` và backslash escapes có những khác biệt lịch sử giữa shells/implementations.

### 17.1. Không dùng `echo` để in dữ liệu tùy ý

```sh
# Output có thể khác nếu DATA bắt đầu bằng -n hoặc có backslash:
# echo "$DATA"
```

Theo POSIX, behavior của `echo` trở nên implementation-defined trong một số trường hợp như operand đầu `-n` hoặc chuỗi chứa backslash. Với dữ liệu động, dùng `printf` có format tường minh hơn.

### 17.2. Dùng `printf '%s\n'`

```sh
value='-n \t literal'
printf '%s\n' "$value"
```

`%s` in chuỗi, `\n` nằm trong **format string** tạo newline. Giá trị `value` không bị hiểu là format string. Đây là pattern an toàn hơn `printf "$value"` khi input do user cung cấp.

### 17.3. `printf` format không đồng nhất hoàn toàn

`%q` (shell escaping) là feature của Bash và một số implementations, **không phải POSIX printf format portable**. `%b` có trong POSIX printf với semantics backslash escapes cụ thể nhưng không phù hợp để in raw untrusted data khi muốn giữ nguyên byte.

### 17.4. NUL bytes không thể chứa trong biến POSIX shell thông thường

Một shell variable không thể lưu NUL như chuỗi dữ liệu bình thường. Nếu cần truyền binary record hoặc filename protocol NUL-delimited, dùng pipe/file descriptors và công cụ hỗ trợ `-0`/API, không đọc NUL vào một shell variable rồi kỳ vọng giữ nguyên.

## 18. `awk` và xử lý text: chỉ dựa vào subset cần thiết

POSIX `awk` cung cấp xử lý records/fields hữu ích, nhưng GNU awk (`gawk`), `mawk`, nawk và BusyBox awk có extensions khác.

### 18.1. Record/field separators cần hợp đồng

```sh
printf 'alpha,beta\n' | awk -F ',' '{ print $1 }'
```

Đây là ví dụ dạng input đơn giản. Với CSV có giá trị được quote, dấu phẩy trong field và multiline records, `awk -F ','` không phải CSV parser đầy đủ. Dùng parser CSV đúng specification khi xử lý dữ liệu thật.

### 18.2. GNU awk extensions

`gensub()`, `asorti()`, `FPAT`, `PROCINFO` hoặc chế độ regex nhất định có thể không tồn tại trong awk tối giản. Script ghi `#!/usr/bin/awk -f` không tự chuyển sang gawk. Nếu cần feature riêng, khai báo dependency gawk và executable path.

### 18.3. Locale có thể ảnh hưởng số và sort

Trong một số awk versions, locale có thể ảnh hưởng collation, numeric conversion hoặc output formatting. Không parse decimal numbers theo heuristic nếu pipeline được dùng đa vùng; chọn format dữ liệu máy và locale có kiểm soát.

### 18.4. Sed/awk là text tools, không phải parser mọi định dạng

YAML, JSON, XML, CSV, logs có escaped delimiters hoặc nested structures không nên bị “parse” chỉ bằng regexp split mà không xét grammar. Một script có thể chạy giống nhau trên mọi OS nhưng **đều tạo sai dữ liệu**, nên portable syntax không thay schema validation.

## 19. Shell syntax: POSIX `sh` không phải Bash, PowerShell hay CMD

Ngay cả khi external utility giống nhau, **shell parser** khác có thể tạo kết quả khác.

| Nhu cầu | POSIX sh/Bash | PowerShell | CMD |
| --- | --- | --- | --- |
| Environment value | `$HOME` | `$env:USERPROFILE` / `$env:HOME` tùy platform | `%USERPROFILE%` |
| Gán env cho child | `NAME=value command` | `$env:NAME = 'value'` rồi gọi command | `set "NAME=value"` |
| In text | `printf '%s\n' "$x"` | `Write-Output $x` | `echo %X%` |
| Nối command | `;`, `&&`/`||` trong shell tương ứng | `;`, `&&`/`||` chỉ một số versions | `&`, `&&`, `||` |
| Redirect stderr | `2>` | `2>` với stream semantics khác | `2>` |
| Wildcards | Shell pathname expansion | Provider/cmdlet/native command behavior | Tool/Windows API tùy command |
| Exit status | `$?` | `$LASTEXITCODE` và `$?` | `%ERRORLEVEL%` |
| Path separator | `/` | `\` hoặc `/` tùy provider/OS | `\` thường gặp |

Đây là bảng **định hướng**, không phải cú pháp thay thế 1:1. Ví dụ, PowerShell 5.1 không hỗ trợ `&&`/`||` dạng pipeline chain operators như PowerShell 7; `Write-Output` xuất **objects** vào pipeline, không chỉ raw bytes như `printf`.

### 19.1. Bash `[[...]]`, arrays và `pipefail` không thuộc POSIX sh

```bash
#!/usr/bin/env bash
set -o pipefail

if [[ -n "${HOME-}" ]]; then
  printf 'HOME is set\n'
fi
```

Script trên yêu cầu Bash, không được chạy bằng `sh script.sh` trên máy có `/bin/sh` là dash hoặc ash rồi kỳ vọng cùng semantics. Muốn POSIX sh, dùng `[ ... ]` hoặc `test` và tránh Bash-only constructs.

### 19.2. `source` và `.`

```sh
# POSIX shell dot command:
. ./settings.sh
```

`source` là builtin phổ biến của Bash, nhưng `.` là POSIX spelling cho thực thi file trong current shell. **Cả hai đều thực thi code**, không phải parser data an toàn; không dot-source file chưa tin cậy.

### 19.3. Dấu quote khác nhau, nhất là khi có nhiều parser

Trong POSIX shell, single quotes giữ phần lớn ký tự literal; trong PowerShell, single-quoted strings cũng là literal strings theo syntax riêng nhưng gọi external command có behavior argv khác; CMD dùng nhiều quy tắc của dấu `"`, `%` và delayed expansion `!`.

Đừng copy một câu có nested quotes giữa Bash, PowerShell và CMD rồi chỉ đổi path separator.

### 19.4. Dòng `#!/usr/bin/env bash` cần executable ở đúng nơi

Shebang hoạt động theo OS và cách invocation; `/usr/bin/env`/`bash` có thể vắng trong BusyBox image. Windows CMD không xử lý Unix shebang như kernel Unix. Document chính xác interpreter và test bằng đúng shell target.

## 20. PowerShell pipeline: đối tượng khác dòng text

PowerShell cmdlets thường đưa **objects** qua pipeline, còn Unix native tools thường truyền **byte streams**. Đây là khác biệt cơ bản của đầu ra.

### 20.1. `Get-ChildItem` không phải GNU `ls`

```powershell
Get-ChildItem -LiteralPath .
Get-ChildItem -LiteralPath . -File |
    Select-Object Name, Length
```

`Get-ChildItem` trả đối tượng file/directory với properties (theo provider), có thể được formatter hiển thị thành cột trên màn hình. Các cột nhìn thấy **không phải** toàn bộ object. `Select-Object` lựa chọn property cho pipeline.

### 20.2. Alias `ls` không bảo đảm flags của Unix

```powershell
Get-Command ls -All
Get-Alias ls -ErrorAction SilentlyContinue
```

Nếu `ls` là alias của `Get-ChildItem`, các option `--color=auto` và `-la` của GNU không có contract giống Unix. Trong PowerShell, nên dùng **tên cmdlet đầy đủ** trong script chia sẻ để tránh xung đột alias/externals.

### 20.3. Format-Table dùng để hiển thị, không để export schema

```powershell
# Dành cho người xem:
Get-Process | Format-Table ProcessName, Id

# Chọn object properties cho xử lý tiếp:
Get-Process | Select-Object ProcessName, Id
```

Khi `Format-Table` đã tạo format records, các lệnh tiếp theo không còn nhìn cùng business objects theo cách ban đầu. Không đặt `Format-Table` ở giữa pipeline rồi cố đọc property như `Length`/`Id`.

### 20.4. JSON export cần chọn properties và xử lý single-item case

```powershell
Get-ChildItem -LiteralPath . -File |
    Select-Object Name, Length |
    ConvertTo-Json -Depth 4
```

JSON output phụ thuộc shape của input pipeline, version và options; trường hợp một object có thể có shape khác khi triển khai/đầu vào khác. Nếu downstream yêu cầu một array ngay cả với một item, phải thiết kế output contract rõ và test zero/one/multiple items.

### 20.5. Native command output quay về string/byte handling

```powershell
& 'C:\Windows\System32\where.exe' 'python'
```

Khi PowerShell gọi native executable, cách truyền arguments, giải mã stdout/stderr, encoding và exit status khác cmdlet pipeline. Ở PowerShell 7, hành vi native argument passing được cải tiến qua các phiên bản; không áp dụng một workaround quoting cho mọi PowerShell version.

### 20.6. PowerShell errors khác exit status Unix

Một cmdlet có thể tạo **non-terminating error** nhưng pipeline tiếp tục; native executable có `$LASTEXITCODE`. Cần phân biệt `$?` (thông báo thành công/thất bại Boolean theo PowerShell), `$LASTEXITCODE` và exception handling. Không chỉ dùng thông báo màu đỏ làm tiêu chí thành công khi chạy automation.

## 21. Windows CMD và những tên lệnh dễ gây nhầm

CMD có builtins và Windows executables có tên trùng với Unix utilities.

| Tên/ý tưởng | CMD/Windows | Unix/POSIX-like |
| --- | --- | --- |
| `dir` | Builtin CMD liệt kê directory | Không phải utility POSIX chuẩn |
| `find` | Windows `find.exe` tìm dòng chứa chuỗi | Unix `find` duyệt filesystem |
| `sort` | Windows `sort.exe` với option conventions riêng | POSIX/GNU/BSD `sort` |
| `where` | Windows `where.exe` tìm executable/path matches | Unix `which` thường gặp, khác contract |
| `type` | CMD builtin in nội dung file | Bash `type` cho command lookup |
| `copy` | CMD builtin copy file | Unix `cp` |
| `del` | CMD builtin xóa | Unix `rm` |
| `set` | CMD environment command | POSIX shell `set` điều chỉnh variables/options |
| `for` | CMD loop grammar | POSIX shell `for` grammar khác |

### 21.1. Không ghép script CMD và Bash bằng search/replace

```bat
@echo off
set "APP_ENV=dev"
echo %APP_ENV%
```

```sh
APP_ENV=dev
export APP_ENV
printf '%s\n' "$APP_ENV"
```

Cùng mục tiêu nhưng khác parser, quoting, expansion và scope. Trong CMD batch, `%VAR%` expansion theo block và delayed expansion `!VAR!` có thể làm biến được đánh giá khác thời điểm; không thể chỉ đổi `%` thành `$`.

### 21.2. Windows `find.exe` không phải filesystem traversal

```bat
rem Windows find.exe tìm chuỗi trong text:
echo hello | find.exe "ell"
```

Không dịch lệnh `find . -type f` của Unix thành `find.exe . -type f`: Windows `find.exe` không có mục đích ấy. Trong PowerShell, `Get-ChildItem -Recurse -File` thường gần mục tiêu duyệt file hơn, nhưng vẫn có provider/permission differences.

### 21.3. `where.exe` không chứng minh tên command trong PowerShell

```powershell
Get-Command python -All -ErrorAction SilentlyContinue
where.exe python
```

`Get-Command` xem cả alias/function/cmdlet/application; `where.exe` tìm filesystem executables theo Windows rules. Hai kết quả có thể khác và đều cần được hiểu đúng tầng.

### 21.4. `PATHEXT` và command lookup

CMD/Windows có cơ chế chọn extension executables như `.EXE`, `.CMD`, `.BAT` theo environment và API. `tool` có thể chọn `tool.cmd` trong khi POSIX shell tìm `tool` không extension. Kiểm tra executable thực và bảo vệ directory PATH khỏi ghi bởi user chưa tin cậy.

### 21.5. Paths trên Windows khác shell conventions của Unix

`C:\Work\Report.txt`, `\\server\share\folder` và `D:relative\file` có semantics riêng. `D:relative\file` không nhất thiết là absolute path tới root ổ D. Khi cần path portable, dùng path library thay vì nối chuỗi `\` hoặc `/` tùy tiện.

## 22. Locale: cùng command, khác thứ tự và định dạng

Locale có thể ảnh hưởng phân loại ký tự, collation, ngày giờ, message language và biểu diễn số. Một script không chủ động đặt locale có thể nhận mặc định từ môi trường tương tác, SSH, cron hoặc container.

### 22.1. Một ví dụ `sort`

```sh
printf '%s\n' 'a' 'B' 'á' | sort
```

Thứ tự có thể khác giữa locale `C` và các locale ngôn ngữ khác. Không dùng “chữ cái nào đứng trước” theo cảm giác làm contract cross-platform.

### 22.2. Chọn locale cho thao tác yêu cầu thứ tự ổn định

```sh
printf '%s\n' 'a' 'B' 'á' | LC_ALL=C sort
```

Trong POSIX-like shell, gán `LC_ALL=C` ngay trước command áp locale cho process ấy. Đây là cách hữu ích khi muốn byte-oriented collation trên các hệ POSIX hỗ trợ; nhưng **không có nghĩa UTF-8 text sorting theo ngôn ngữ tự nhiên** và không tự giải quyết cách encode file.

### 22.3. Mức ưu tiên locale cần được hiểu

Với các locale categories POSIX, `LC_ALL` không rỗng thường override biến `LC_*` tương ứng và `LANG`. Nếu bạn đặt `LC_COLLATE=C` nhưng `LC_ALL` của process đang là giá trị khác, kết quả sort có thể không theo ý muốn.

### 22.4. `C` portable hơn `C.UTF-8` về availability

`C`/`POSIX` có nền tảng chuẩn rộng. `C.UTF-8` phổ biến nhưng không bắt buộc có trên mọi OS/container. Nếu app cần UTF-8 và collation cụ thể, phải xác minh locale availability cùng encoding contract.

### 22.5. Text thông báo lỗi không phải API

Ví dụ `grep`, `date` hoặc `ls` có thể in messages được bản địa hóa. Không parse text “No such file”, “Permission denied” bằng substring cố định trên mọi locale. Dùng exit status/error code và API structured data khi có thể.

### 22.6. Decimal punctuation và format date

Một utility có thể in số theo dấu thập phân của locale, hoặc `date` in tên tháng khác. Đối với machine-to-machine format, dùng số ở định dạng bất biến (invariant culture) hoặc JSON encoder chuẩn, timestamps kèm timezone/offset.

## 23. Timezone và giờ hệ thống: định dạng không phải sự kiện

### 23.1. Local time và UTC

```sh
date '+%Y-%m-%d %H:%M:%S %z'
date -u '+%Y-%m-%dT%H:%M:%SZ'
```

Các format trên phổ biến với Unix date implementations, nhưng output vẫn phản ánh đồng hồ hệ thống và parsing utilities. `-u` chọn UTC cho `date`, không thay timezone của process khác hoặc scheduler.

### 23.2. `TZ` có thể không ảnh hưởng mọi công cụ theo cùng cách

Một số runtimes, libc hoặc platform APIs sử dụng timezone configuration khác nhau. `TZ=UTC0` là convention POSIX-like, không có nghĩa Windows PowerShell và mọi ứng dụng .NET tự dùng cùng rule. Cần xác minh time-zone API của runtime.

### 23.3. DST làm sai so sánh bằng chuỗi local timestamp

Một giờ local có thể bị bỏ qua hoặc lặp vào thời điểm đổi giờ theo mùa. Với log/join dữ liệu, lưu UTC/offset và xác định business timezone; tránh coi `2027-11-07 01:30` là định danh tuyệt đối nếu timezone có DST.

### 23.4. Đầu ra `date` khác cron scheduling

Một cron implementation có thể parse `%` trong command field trước khi shell và `date` đọc format. Không lấy kết quả `date` trong terminal làm bằng chứng biểu thức cron sẽ chạy đúng thời gian/mọi DST policy.

## 24. Encoding, BOM và line endings thay đổi giữa môi trường

Sự khác biệt không chỉ ở text hiển thị: byte representation cũng quan trọng.

### 24.1. Unix LF và Windows CRLF

```text
LF:    0A
CRLF:  0D 0A
```

Một file có CRLF chạy bằng Bash trên Linux có thể làm shebang nhận interpreter path chứa `\r` hoặc làm so sánh chuỗi sai. Một file script CMD được viết theo conventions Windows cũng có thể được xử lý khác nếu newline/encoding không tương thích.

### 24.2. UTF-8 BOM có thể phá shebang

Một file bắt đầu bằng UTF-8 BOM (`EF BB BF`) có byte đầu không phải `#` trong `#!`; trên Unix, kernel không nhận shebang ở byte đầu. Một số shell/interpreter có cách xử lý riêng, nhưng **không dựa** vào việc tự bỏ BOM cho script executable.

### 24.3. PowerShell 5.1 và 7 có mặc định encoding khác

Windows PowerShell 5.1 thường dùng UTF-16LE với BOM cho `Out-File`/`>` và các mặc định encoding khác theo cmdlet; PowerShell 7+ thường ưu tiên UTF-8 không BOM. Không giả định một file được tạo bằng `>` trong hai versions có cùng bytes.

### 24.4. Chỉ định encoding khi cần contract

```powershell
# Ví dụ ghi một file test; có side effect tạo/ghi đè file:
# 'example' | Set-Content -LiteralPath './output.txt' -Encoding UTF8
```

Cần biết `-Encoding UTF8` trong Windows PowerShell 5.1 có thể ghi BOM, còn PowerShell 7 thường dùng UTF-8 không BOM. Để yêu cầu **UTF-8 không BOM nhất quán**, dùng API/option hỗ trợ rõ trong phiên bản đích và kiểm chứng bytes thực.

### 24.5. Native output và console encoding

Một native executable Windows có thể xuất theo code page, UTF-8 hoặc encoding riêng; PowerShell/terminal giải mã theo thiết lập riêng. Thay font terminal không sửa byte encoding của file; thay `LANG` không tự chuyển dữ liệu vốn không phải UTF-8.

### 24.6. Không parse binary như text lines

Nếu file chứa NUL, invalid text, multi-byte sequences bị cắt hoặc protobuf/zip data, các tool `grep`/`sed`/`awk` có thể báo binary/mang behavior khác nhau. Định nghĩa file type và chọn parser xử lý đúng bytes.

## 25. Tên file, dấu cách, tab, newline và NUL: thiết kế record framing

Một file path không nhất thiết là “một từ không có khoảng trắng”. Trên POSIX, các tên file có thể chứa nhiều ký tự phức tạp, kể cả newline; trên Windows có bộ quy tắc tên, reserved characters và prefix namespace khác.

### 25.1. Quote là để giữ một argument

```sh
file='./Quarterly report 2027.txt'
printf 'name=%s\n' "$file"
```

`"$file"` giúp shell POSIX truyền value thành **một argument**. Nhưng quote không khiến path đáng tin, không giải quyết file có tồn tại, permission hoặc injection nếu giá trị được đưa vào một ngôn ngữ khác như SQL/regex/remote shell code.

### 25.2. Dạng “mỗi tên một dòng” không xử lý mọi POSIX path

```sh
# Không nên coi output này là danh sách filename an toàn tuyệt đối:
# find . -type f -print
```

Một filename có newline tạo nhiều dòng. Nếu downstream cần danh sách path toàn diện, dùng API listdir/iterator, hoặc NUL-delimited format khi cả hai tools hỗ trợ.

### 25.3. Tránh `for f in $(ls)`

```sh
# Anti-pattern (không dùng):
# for file in $(ls); do
#   printf '%s\n' "$file"
# done
```

Command substitution làm mất framing, sau đó còn word splitting và pathname expansion. Quote command substitution không khôi phục danh sách file ban đầu.

### 25.4. Globbing có behavior khác khi không match

Trong POSIX-like shells, một wildcard không match có thể giữ nguyên literal pattern; Bash `nullglob`/`failglob` thay behavior nếu được bật. PowerShell, CMD và application argument expansion khác. Không tự coi `*.log` luôn cho danh sách rỗng nếu không có file.

### 25.5. ASCII text được nhìn thấy không phải toàn bộ path

Một filename có leading/trailing whitespace, control characters hoặc Unicode normalization differences có thể nhìn giống nhau trên terminal nhưng khác byte/code points. Dùng API và logging được escape/quoted; không dùng output màu/cột của `ls` làm identifier chuẩn.

## 26. Path separators, drive roots và working directory

### 26.1. Relative path phụ thuộc cwd

```sh
pwd
printf 'target=%s\n' './config/settings.ini'
```

Trong CI, cron, SSH và service, cwd có thể khác interactive shell. Một script nằm trong `/opt/app/bin` không tự có cwd là `/opt/app/bin`; chọn absolute paths hoặc resolve theo script/project root phù hợp.

### 26.2. Windows drive-relative path không phải absolute path

```text
C:\Reports\2027\out.txt    # absolute theo drive C
C:Reports\out.txt          # drive-relative theo Windows semantics
\\server\share\report.txt  # UNC path
```

Nối `C:` vào một relative path không tương đương thêm `C:\`. Với PowerShell, provider paths còn có dạng `HKLM:\`, `Env:\`, không phải tất cả đều filesystem paths.

### 26.3. Case folding và Unicode normalization

Case sensitivity và Unicode normalization phụ thuộc filesystem/configuration. Không dựa vào việc Windows thường case-insensitive để tự đổi toàn bộ path sang lowercase; với Linux điều đó có thể trỏ sang file khác.

### 26.4. Separator `:` và `;` trong PATH

Trên nhiều POSIX systems, PATH entries phân tách bởi `:`; Windows dùng `;`. Gửi PATH từ Windows sang Linux qua SSH không tạo toolchain tương đương. PATH có thể chứa directory không tin cậy; lookup phải được kiểm chứng theo runtime đích.

### 26.5. Tilde và environment expansion không giống nhau

`~` được POSIX-like shell expand trong một số ngữ cảnh, nhưng không phải path API của mọi tool. PowerShell có tilde expansion theo provider/path semantics riêng; CMD không dùng `~` để chỉ home theo cùng cách. Nếu API nhận một string path, đừng suy shell expansion tự xảy ra.

## 27. Exit status, stderr và pipeline semantics cũng là một phần portability

### 27.1. `$?` trong sh/Bash là exit status gần nhất

```sh
# Chỉ đọc, minh họa status:
printf 'ok\n'
status=$?
printf 'status=%s\n' "$status"
```

Trong POSIX shell, `0` thường chỉ success, nonzero tùy utility. Không hardcode rằng `grep` code 1 luôn là “system error”: với grep, code 1 thường chỉ **không tìm thấy match**, còn error có code khác theo implementation.

### 27.2. `pipefail` không có trong POSIX sh truyền thống

```bash
#!/usr/bin/env bash
set -o pipefail

# Mẫu minh họa:
false | cat
printf 'pipeline status=%s\n' "$?"
```

Trên Bash, `pipefail` đổi cách tính status pipeline để nhận biết stage lỗi. POSIX sh không bảo đảm có `pipefail` trên mọi hệ; không chạy script Bash bằng `/bin/sh` rồi tự mong option ấy tồn tại.

### 27.3. Redirection có thứ tự

```sh
# Chỉ minh họa:
# command > output.log 2>&1
# command 2>&1 > output.log
```

Hai chuỗi redirection không tương đương vì file descriptors được sao chép theo thứ tự. Hành vi tương tự ở các shell POSIX-like, nhưng PowerShell có stream model và encoding riêng; không suy mọi redirection từ Bash tương đương byte-for-byte trong PowerShell.

### 27.4. PowerShell `$?` khác `$LASTEXITCODE`

```powershell
# Mẫu với native executable thật trong môi trường thử:
# & 'C:\Tools\report.exe'
# $code = $LASTEXITCODE
```

`$?` là Boolean success indicator của PowerShell; `$LASTEXITCODE` ghi numeric native exit code theo các điều kiện tương ứng. PowerShell cmdlets còn có terminating và non-terminating errors; thiết kế try/catch/`-ErrorAction Stop` khi cần.

### 27.5. CMD có expansion-time pitfalls

```bat
@echo off
echo hello
echo %ERRORLEVEL%
```

Trong batch blocks, `%ERRORLEVEL%` có thể bị expand lúc parser đọc block trước khi từng command chạy; delayed expansion có rules riêng và có thể làm mất dấu `!` trong data. Với logic exit robust, tránh giả định CMD và Bash có cùng thời điểm evaluation.

### 27.6. Status của tool không thay schema validation

Một native executable có thể trả `0` nhưng output chứa warning hoặc field rỗng; một command như grep có thể trả `1` như kết quả nghiệp vụ hợp lệ. Định nghĩa rõ **success/failure/empty result** của từng tool và validate output trước khi dùng downstream.

## 28. Phát hiện khả năng (feature detection) thay vì đoán bằng OS name

Một script có thể phân nhánh dựa trên `uname -s`, nhưng cùng tên OS không nói utility thực tế nào được chọn qua PATH.

### 28.1. Kiểm tra sự hiện diện

```sh
if command -v sed >/dev/null 2>&1; then
    printf 'sed is available\n'
else
    printf 'sed missing\n' >&2
fi
```

Điều này kiểm tra command lookup của **shell hiện tại**, không chứng minh `sed -i`/`sed -E` có được hỗ trợ.

### 28.2. Tách kiểm tra utility và option

Một feature probe nên:

- Sử dụng **fixture nhỏ, không chứa dữ liệu thật**.
- Tránh gọi `rm`/`mv`/`sed -i` lên file của user.
- Kiểm tra cả exit code **và** output/hậu điều kiện.
- Có timeout nếu tool có thể treo.
- Không dựa vào câu thông báo lỗi đã được dịch.
- Chỉ áp dụng probe đã review khi environment cho phép execution.

### 28.3. Ví dụ probe đọc-only cho một format option

Trên môi trường POSIX có `stat`:

```sh
# Minh họa: hai variant không có cùng contract.
# GNU: stat -c '%s' ./sample.txt
# BSD: stat -f '%z' ./sample.txt
```

Có thể thử với file **fixture được tạo riêng**, rồi so output là số byte đã biết. Không chỉ thử xem command trả 0: một flag có thể có nghĩa khác mà vẫn thành công.

### 28.4. Khi không thể probe, khai báo dependency rõ

Nếu tool yêu cầu `GNU sed >= version X` hoặc PowerShell 7+, cách sạch nhất là **kiểm tra trước và fail rõ ràng**. Tránh cố bắt mọi platform bằng những lệnh fallback có side effect khác nhau nhưng âm thầm trả status 0.

### 28.5. Không dựa vào banner version như API ổn định

`date --version` thường giúp nhận GNU date; BSD date có thể không hỗ trợ. Version output còn có thể bị wrapper/custom build đổi. Feature detection tốt phải gắn với **hành vi cần dùng**, không chỉ chuỗi “GNU” xuất hiện trong stdout.

## 29. Mặc định còn phụ thuộc environment và startup configuration

Một command có thể nhận cấu hình từ:

- `PATH` và lookup precedence.
- `HOME`/`XDG_CONFIG_HOME`/`APPDATA` hoặc config paths riêng.
- Locale `LANG`/`LC_*`.
- Timezone `TZ` và OS time settings.
- `PAGER`/`EDITOR`/`VISUAL` cho interactive programs.
- `TERM`/TTY detection cho color, progress và layout.
- `BLOCKSIZE`/`BLOCK_SIZE` cho một số disk utilities.
- Aliases/functions/shell options và profile.
- User/system config files, flags từ wrapper scripts.
- Project-specific environment, version manager và package installation.

### 29.1. Cron và remote SSH không tự có profile của developer

Tự động hóa non-interactive có thể có PATH, HOME, locale và cwd khác terminal login. Lệnh `python` trong interactive shell có thể trỏ venv, còn cron gọi system Python. Một lệnh `date` in format khác qua SSH nếu server locale được chọn khác local.

### 29.2. TTY detection là một mặc định gây nhiễu

Nhiều tools bật color/progress hoặc bảng cột khi stdout là terminal. Cùng command được pipe vào file có thể xuất khác. Với machine-readable output, dùng flag no-color/no-progress nếu được công cụ hỗ trợ và không parse ANSI escapes.

### 29.3. “Không có output” không chứng minh không chạy

Một command có thể ghi stderr, syslog/journal, file hoặc log service; chương trình cũng có thể buffer stdout đến khi kết thúc. Hãy đọc exit status, I/O policy và hậu điều kiện để phân biệt execution failure với output routing.

### 29.4. Default là một dependency ngầm

Nếu script phụ thuộc “sort dùng locale của máy tôi”, “find hỗ trợ -printf”, “PowerShell redirect tạo UTF-8” hoặc “ls hiển thị một cột”, thì thực tế script phụ thuộc **vào một mặc định chưa được khai báo**. Hãy biến giả định thành option/contract/test rõ.

## 30. Thiết kế một hợp đồng CLI có thể tái tạo

Một project đa nền tảng nên viết ra **đúng phạm vi tương thích** và các đặc tính cần giữ ổn định.

### 30.1. Mẫu “environment contract”

```text
Project: example-report
Targets:
  - Ubuntu container (pinned image/digest)
  - macOS runner (documented version and utility set)
  - Windows PowerShell 7 on managed runner

Command contract:
  - Input: UTF-8 without BOM, LF line endings
  - Data format: JSON with documented schema
  - Timestamp: UTC ISO 8601 with explicit Z/offset
  - Paths: caller supplies absolute input/output paths
  - Exit: 0 success, nonzero documented failure
  - Output: stdout JSON only; diagnostics on stderr
  - No interactive prompts or ANSI color in machine output

Utilities:
  - Do not rely on GNU-only sed/date/find options
  - If a GNU-only feature is essential, pin the tool
  - Do not parse ls/df/ps human-readable column output
```

Đây là **ví dụ hợp đồng**, không phải chuẩn bắt buộc. Trong dự án thật, cần ghi cụ thể runtime versions, dependency sources, quyền, test fixtures và cách triển khai.

### 30.2. Tách command wrappers theo OS khi semantics không tương đương

Nếu tác vụ lấy file size cần chạy trên GNU, BSD và Windows, có thể xây ba adapters:

```text
common interface: get_size_bytes(path) -> integer or typed error

GNU adapter     -> GNU stat -c '%s' / file API
BSD adapter     -> BSD stat -f '%z' / file API
Windows adapter -> .NET FileInfo.Length / file API
```

Giao diện chung nêu rõ việc follow symlinks, file không tồn tại, integer overflow và access denied. Adapter có thể được kiểm thử riêng, tránh “đoán flag” giữa production.

### 30.3. Chỉ dùng tiện ích tương thích khi đủ cho requirement

Nếu cần in một dòng text, POSIX `printf '%s\n'` thường đơn giản. Nếu cần timezone arithmetic, JSON parsing hoặc ACL migration, đừng cố kết hợp vài `grep`/`sed` để giữ lại một shell script “pure POSIX” bằng mọi giá; chọn thư viện có contract và version pinning.

### 30.4. Tool version manager không tự khóa mọi thứ

Một Python venv hoặc Node version file không chuẩn hóa GNU/BSD `date`, locale, `tar` hoặc filesystem semantics. Một container pin image tốt hơn nhưng vẫn có nguồn package, host mounts, kernel và runtime settings cần kiểm chứng.

### 30.5. Không đo thành công chỉ bằng shell exit 0

Kịch bản test nên kiểm tra bytes/output schema, order, timestamps, permissions, status, stderr và side effects tương ứng. Một lệnh có thể exit 0 nhưng tạo file UTF-16LE thay UTF-8 hoặc sort theo locale khác.

## 31. Ma trận kiểm thử cross-platform cho CI

Không có một lệnh `shellcheck` hay một runner duy nhất chứng minh chương trình chạy đúng trên mọi nền tảng.

### 31.1. Những chiều nên đưa vào test matrix

| Chiều | Giá trị gợi ý | Lý do |
| --- | --- | --- |
| OS | Linux, macOS, Windows | Runtime/paths/permissions khác |
| Shell | POSIX sh, Bash, PowerShell | Parser và exit handling khác |
| Utility suite | GNU, BSD, BusyBox | Option/format availability khác |
| Encoding | UTF-8 no BOM, BOM, CRLF/LF | Parser/file bytes |
| Locale | C, UTF-8 locale khả dụng | Sorting/numeric/date |
| Timezone | UTC và một zone có DST khi liên quan | Calendar logic |
| Input names | Spaces, leading `-`, Unicode, newline nếu POSIX | Quoting/framing |
| Input cardinality | 0, 1, nhiều records | Empty behavior/JSON shape |
| Streams | TTY, redirected, piped | Color/format/buffering |
| Identity | Normal user, service account | File permissions |
| Working directory | Project root và directory khác | Relative path bugs |
| Environment | Minimal PATH và developer-like PATH | Hidden dependencies |

### 31.2. Test matrix phải bám use case

Không cần tạo tất cả tích Descartes của các chiều nếu chi phí lớn. Chọn các combinations **đã từng hỏng, có nguy cơ cao hoặc đại diện cho khác biệt implementation**. Ví dụ, nếu ứng dụng chỉ chạy Linux pinned container thì test macOS có thể không cần; nhưng BusyBox vs GNU có thể cực kỳ quan trọng.

### 31.3. Test “fresh environment” phát hiện dependency ngầm

Runner sạch, PATH tối giản và không có aliases/profile có thể phát hiện script dựa vào user local config. Một job thành công trên máy đã cài `gsed` có thể không chạy trên máy macOS mới không có `gsed`.

### 31.4. Không dùng actual production data để thử lệnh phá hủy

Với `sed -i`, `rm`, `tar -xf`, `cp` hay `mv`, tạo fixture riêng trong workspace thử có owner/quyền rõ. Không test feature bằng cách sửa/xóa file của user, HOME, /etc hoặc dữ liệu remote.

### 31.5. Golden files phải khai báo bytes và schema

Một expected-output text file có CRLF/BOM khác có thể làm test fail trên Windows dù logical records giống nhau. Quy định test nào so **exact bytes**, test nào parse JSON và so **logical values**, test nào so permissions hay timestamps. Không tự normalize hết rồi bỏ qua lỗi thật.

### 31.6. Test zero, one và many outputs

Một chương trình xử lý một filename có thể trả một object, nhưng với nhiều filename lại trả array. Trong PowerShell, serialization có thể thay shape theo số input; với `xargs`, input rỗng có thể chạy command khác. Test cả ba cardinalities và đường lỗi.

## 32. Playbook khi cùng command cho output khác

### Bước 1 — Xác định job thực thi ở đâu

Ghi OS, architecture, shell/process, interactive hay non-interactive, cwd, runtime và container/CI context. Không dùng terminal cá nhân làm bằng chứng nếu lỗi trên service.

### Bước 2 — Tìm đúng chương trình

Trong POSIX/Bash:

```sh
command -v date
command -v stat
command -v sed
```

Trong PowerShell:

```powershell
Get-Command date,stat,sed -All -ErrorAction SilentlyContinue
```

Trong CMD:

```bat
where.exe date
where.exe stat
```

Các lệnh chỉ quan sát command lookup. Một số tên có thể là builtin/alias không được liệt kê theo cùng cách; interpreter và PATH cần xác định riêng.

### Bước 3 — Đọc help/version tương ứng implementation

Nếu GNU `sed --version` có output hữu ích, điều đó không chứng minh BSD `sed` cũng hiểu nó. Dùng `man`, `Get-Help`, `/?` hoặc documentation của tool theo platform, tránh lấy example từ công cụ khác.

### Bước 4 — Chạy phép thử read-only với dữ liệu biết trước

Tạo input sentinel trong sandbox hoặc dùng pipeline `printf` không ghi file để xác định option/format. Kiểm tra status và **nội dung output**, không dựa chỉ error message.

### Bước 5 — So locale, timezone, encoding và TTY

Nếu output khác dấu thập phân, thứ tự sort, thời gian hoặc color, xem `LC_ALL`/`LANG`/`TZ`, encoding, console/PTY và tool defaults. Không luôn đổi machine locale; ưu tiên cấu hình **phạm vi command/job**.

### Bước 6 — So file/path semantics

Kiểm tra cwd, path separator, filename case, symbolic links, mounts, permissions và CRLF. Phân biệt file không tồn tại với không thể traverse directory.

### Bước 7 — Xác minh exit code và streams

Xem chương trình trả status nào, stdout/stderr đi đâu, pipeline có che lỗi và PowerShell native command có dùng `$LASTEXITCODE` đúng không.

### Bước 8 — Sửa theo một trong ba hướng

1. Dùng **common supported subset** của utility khi đủ.
2. Dùng adapter riêng cho implementation đã phát hiện.
3. Pin tool/runtime (container/runner) và khai báo dependency nếu cần feature chuyên biệt.

### Bước 9 — Kiểm tra lại trong chính môi trường lỗi

Chạy test trên target OS/shell/utility, so output contract và các failure modes. Ghi lại thay đổi nhỏ đã sửa nguyên nhân, không đưa một bộ flag mới chưa test vào production.

## 33. Tình huống ứng dụng

### 33.1. CI macOS lỗi `sed -i`

**Quan sát:** Script trên Ubuntu:

```sh
# sed -i 's/debug=false/debug=true/' config.ini
```

báo lỗi option khi chạy trên macOS.

**Nguyên nhân khả dĩ:** GNU/BSD `sed -i` khác grammar.

**Sửa:** Dùng adapter đúng utility, hoặc stream-to-temp rồi validate/publish theo lifecycle. Test chỉ trên fixture, kiểm tra backup/ACL và không truncate input.

### 33.2. Báo cáo timestamp đổi timezone

**Quan sát:** Developer chạy `date` thấy ngày hôm nay; cron runner UTC tạo tên file “hôm qua” theo business timezone.

**Nguyên nhân:** Scheduler timezone, process TZ, thời điểm DST hoặc format đầu ra khác.

**Sửa:** Chọn một business timezone/UTC contract và tính ngày nghiệp vụ bằng library phù hợp. Không chỉ ép `date -u` rồi giả định business day cũng là UTC day.

### 33.3. Sort khác trên Alpine và macOS

**Quan sát:** Một danh sách có chữ hoa/thường và dấu tiếng Việt được sort khác giữa jobs.

**Nguyên nhân:** Locale/collation và implementation.

**Sửa:** Nếu cần thứ tự byte-like, chỉ định `LC_ALL=C` trong bước đó. Nếu cần thứ tự tiếng Việt theo locale, dùng collation library có version/locale xác định, không thay bằng byte sort rồi gọi là tương đương.

### 33.4. Windows job tạo file log không đọc được bằng UTF-8 parser

**Quan sát:** Script Windows PowerShell 5.1 redirect output bằng `>`; Linux parser tưởng UTF-8 không BOM.

**Nguyên nhân:** Output file có thể mang UTF-16LE/BOM theo command/PowerShell version.

**Sửa:** Chỉ định encoding theo API/tool hỗ trợ, test exact bytes ở cả PowerShell 5.1 và 7 nếu mục tiêu yêu cầu, không chỉ xem màn hình “có chữ đúng”.

### 33.5. Container tối giản không có GNU `find -printf`

**Quan sát:** Docker image dùng BusyBox và lệnh `find ... -printf` thất bại.

**Nguyên nhân:** Tool suite khác, không phải vì Linux “không hỗ trợ find”.

**Sửa:** Dùng POSIX `-exec` + API metadata phù hợp, hoặc pin/install GNU findutils trong image được quản lý nếu requirement cần `-printf`. Không cài package runtime một cách bất ngờ trong production job.

### 33.6. `Get-ChildItem` trả object nhưng pipeline muốn `awk` text

**Quan sát:** PowerShell user pipe `ls` vào một Unix tool và cố parse cột như GNU `ls -l`.

**Nguyên nhân:** `ls` là alias cmdlet và pipeline truyền objects/formatting semantics khác.

**Sửa:** Chọn properties và serialize có schema rõ trước khi gọi native tool; hoặc giữ xử lý trong PowerShell bằng objects. Không coi alias `ls` là GNU CLI.

## 34. Bài thực hành tình huống có đáp án

**Hướng dẫn:** Các bài chủ yếu yêu cầu **dự đoán, phân loại và giải thích**. Không cần thay đổi PATH toàn máy, chạy `rm -rf`, ghi đè config hoặc cài package thật. Nếu muốn kiểm chứng, chỉ dùng dữ liệu giả trong workspace sandbox được cấp quyền.

### Bài A — Tên lệnh giống nhau có đủ?

Máy A và B đều chạy lệnh `date` nhưng output khác.

**Đáp án:** Không; cần biết utility implementation/version, option grammar, locale, timezone và process environment. Cùng command name không bảo đảm format hay semantic equivalence.

### Bài B — Script POSIX trên Ubuntu có chắc chạy macOS?

Script dùng `sed -i`, `date -d`, `find -printf`.

**Đáp án:** Không. Đây là những extension GNU hoặc option khác BSD/macOS; script không portable theo common POSIX subset chỉ vì dùng `#!/bin/sh`.

### Bài C — `sed -i` có giống GNU và BSD không?

```sh
# GNU-style:
# sed -i 's/a/b/' sample.txt
```

**Đáp án:** Không. Nhiều macOS/BSD sed yêu cầu suffix argument cho `-i` (thường `-i ''` khi không backup). Trên file quan trọng cần staging/validation và preservation policy.

### Bài D — Tại sao không dùng `sed ... > chính-file`?

**Đáp án:** Shell có thể mở/truncate output trước khi `sed` đọc input, làm mất dữ liệu. Dùng temp file riêng tạo an toàn rồi validate/publish.

### Bài E — `date -d` là option bắt buộc của POSIX date?

**Đáp án:** Không; GNU `date -d` phổ biến, BSD/macOS có cách parse khác như `-j`/`-f` theo version. Với calendar math phức tạp, dùng thư viện datetime có contract.

### Bài F — GNU `stat -c` và BSD `stat -f`

Lệnh GNU:

```sh
# stat -c '%s' data.bin
```

**Đáp án:** Không copy nguyên sang BSD. macOS/BSD thường dùng `stat -f '%z'` cho size; GNU `-f` lại có ý nghĩa khác. Cần adapter/test đúng utility.

### Bài G — Tên file bắt đầu bằng `-`

Bạn cần xử lý file tên `-report.txt`.

**Đáp án:** Không gõ tên trần sau option nếu parser có thể hiểu là flag. Dùng `./-report.txt`, hoặc `--` nếu utility hỗ trợ; vẫn validate path và quyền.

### Bài H — `--` có chuẩn cho mọi chương trình không?

**Đáp án:** Không. Đây là convention phổ biến nhưng một số tool/custom CLI không hỗ trợ; phải xem grammar của command đích.

### Bài I — `ls --color=auto` trên macOS

**Đáp án:** Không bảo đảm hợp lệ. BSD/macOS `ls -G` thường là cách bật màu, nhưng cũng không phải API portable cho machine-readable output.

### Bài J — Có nên parse size bằng `ls -l | awk '{print $5}'`?

**Đáp án:** Không an toàn về format, locale, file type và metadata. Dùng file metadata API hoặc `stat` adapter có contract.

### Bài K — `ls -1` có là danh sách path an toàn tuyệt đối?

**Đáp án:** Không. Filename POSIX có thể chứa newline, làm format mỗi file một dòng mơ hồ.

### Bài L — `find -maxdepth` là POSIX option?

**Đáp án:** Không. GNU và một số BSD/BusyBox có thể hỗ trợ, nhưng không được bảo đảm bởi POSIX find cơ bản.

### Bài M — `find -printf` có thể chạy trên BSD find?

**Đáp án:** Không mặc định. Đây là GNU find extension; dùng API hoặc adapter rõ.

### Bài N — Tại sao `find -print | xargs tool` mong manh?

**Đáp án:** Tên chứa khoảng trắng/tab/newline làm mất ranh giới argument. Dùng `-exec` hoặc NUL framing khi cả hai utilities hỗ trợ.

### Bài O — `xargs -r` có nghĩa gì trên GNU?

**Đáp án:** Thường ngăn chạy command nếu input rỗng; không portable cho mọi xargs. Với side effects cần explicit empty-input handling.

### Bài P — Một command nhận một file, dùng `-exec ... {} +` có ổn không?

**Đáp án:** Chưa chắc. Dạng `+` có thể truyền **nhiều path cùng lúc**; nếu tool chỉ nhận một path, dùng `;` để gọi từng file hoặc API iterator.

### Bài Q — `grep -P` trên BusyBox

**Đáp án:** Không mặc định có. Nếu đủ dùng ERE hoặc fixed string, dùng `grep -E`/`grep -F` theo requirement. Nếu bắt buộc PCRE, pin dependency.

### Bài R — Pattern tìm kiếm bắt đầu bằng `-`

```sh
printf '%s\n' '-warning' 'ok' | grep -F -e '-warning'
```

**Đáp án:** `-e` tách pattern khỏi option, tránh `-warning` bị parser xem là flags; `-F` tìm literal text.

### Bài S — `echo "$DATA"` có thể in khác trên hai shell?

**Đáp án:** Có, nhất là khi DATA bắt đầu `-n` hoặc chứa backslashes. Dùng `printf '%s\n' "$DATA"` để in value literal và newline rõ ràng.

### Bài T — `printf "$DATA"` có an toàn khi DATA do user cung cấp?

**Đáp án:** Không; value có thể bị hiểu là format string. Dùng format cố định `printf '%s\n' "$DATA"`.

### Bài U — `printf %q` có phải POSIX không?

**Đáp án:** Không; `%q` để escape shell là feature của Bash/một số implementations, không phải output format portable của POSIX printf.

### Bài V — `awk -F ','` có parse CSV đúng không?

**Đáp án:** Chỉ với dữ liệu đơn giản; CSV có quoted fields, dấu phẩy trong field và multiline records cần parser CSV phù hợp.

### Bài W — GNU awk `gensub()` có trên mọi awk?

**Đáp án:** Không. gawk extensions không được đảm bảo ở mawk/nawk/BusyBox awk. Nếu cần gawk, nêu dependency rõ.

### Bài X — Linux `sort` khác macOS vì sao?

Danh sách `a, B, á` sắp xếp khác.

**Đáp án:** Có thể do `LC_COLLATE`/`LC_ALL`, collating rules hoặc implementation khác. Với sort máy đọc theo byte, cân nhắc `LC_ALL=C` cho command tương ứng.

### Bài Y — `LC_ALL=C sort` có sắp xếp tiếng Việt theo ngôn ngữ học không?

**Đáp án:** Không. `C` giúp thứ tự kiểu byte trên POSIX, không thay thuật toán collation tiếng Việt.

### Bài Z — `C.UTF-8` có luôn được cài trong container không?

**Đáp án:** Không. `C`/`POSIX` portable hơn về sự hiện diện; môi trường cần UTF-8 phải kiểm tra locale/runtime thực.

### Bài AA — File `.sh` chạy trên Windows WSL nhưng lỗi ở Linux

File có CRLF và shebang `#!/bin/sh`.

**Đáp án:** Byte CR có thể làm interpreter path bị hiểu sai hoặc tác động parser. Chuẩn hóa newline theo script contract, kiểm tra encoding/BOM.

### Bài AB — PowerShell 5.1 ghi log và PowerShell 7 đọc khác

**Đáp án:** Mặc định encoding khác nhau ở một số cmdlets/redirection, như UTF-16LE/BOM so với UTF-8 no BOM. Chỉ định encoding và test bytes.

### Bài AC — UTF-8 BOM đứng trước `#!` có vấn đề gì?

**Đáp án:** Unix kernel yêu cầu shebang ở đầu file; BOM làm byte đầu không phải `#`. Không đặt BOM vào script executable khi cần shebang.

### Bài AD — `ls` trong PowerShell là lệnh gì?

**Đáp án:** Thường là alias `Get-ChildItem`, không chắc GNU/BSD `ls`; xác minh bằng `Get-Command ls -All`.

### Bài AE — Tại sao không dùng `Format-Table` rồi pipe vào parser object?

**Đáp án:** `Format-Table` tạo format records dành cho hiển thị, không giữ nguyên properties business objects. Dùng `Select-Object` hoặc property projection trước khi serialization.

### Bài AF — CMD `find.exe` khác Unix `find` thế nào?

**Đáp án:** Windows `find.exe` tìm chuỗi trong text; Unix `find` duyệt filesystem. Trùng tên không đồng nghĩa chức năng.

### Bài AG — `where` trong PowerShell chắc là `where.exe`?

**Đáp án:** Không; `where` có thể là alias của `Where-Object`. Dùng `where.exe` để chỉ rõ Windows executable, `Get-Command` để xem resolution.

### Bài AH — `set -o pipefail` chạy dưới POSIX sh?

**Đáp án:** Không được bảo đảm. Đây là Bash extension quen thuộc; cần xác định shell hoặc dùng xử lý status portable khác.

### Bài AI — CMD `%VAR%` và PowerShell `$env:VAR` có thay thế như text không?

**Đáp án:** Không. Expansion timing, scope, quoting và parser khác. Đặc biệt CMD batch blocks có thể expand sớm.

### Bài AJ — `Get-ChildItem` output và native `ls` output có giống không?

**Đáp án:** Không. Cmdlet trả objects, native `ls` trả text bytes. Dùng API/object properties hoặc output schema rõ.

### Bài AK — `mv` qua filesystem khác có còn atomic không?

**Đáp án:** Không thể hứa như rename trong cùng filesystem; có thể là copy rồi delete và ảnh hưởng metadata. Kiểm chứng storage semantics.

### Bài AL — Một file sparse có `stat` size lớn nhưng `du` nhỏ

**Đáp án:** `stat` thường phản ánh apparent length, `du` đo disk allocation theo cách utility/filesystem; chúng đo metric khác.

### Bài AM — CI job báo 0 nhưng output chứa BOM làm parser fail

**Đáp án:** Lệnh đã thành công theo process contract nhưng **byte format contract** sai. Cần test encoding và schema, không chỉ status.

### Bài AN — Cách quyết định giữa POSIX subset và pin GNU tools

**Đáp án:** Nếu subset đáp ứng yêu cầu và dễ kiểm thử, dùng subset. Nếu cần feature chuyên biệt với lợi ích rõ, pin implementation/version trong environment có quản lý và kiểm tra portability ở tầng runner/container.

## 35. Câu hỏi tự kiểm tra

1. **Tính di động cần xác định phạm vi gì?** Shell, OS, implementation/version utilities, locale, encoding, filesystem và runtime.
2. **Cùng tên command có chắc là cùng executable?** Không; PATH/alias/function có thể chọn thứ khác.
3. **POSIX có bắt buộc mọi GNU long option không?** Không.
4. **`--` có nghĩa phổ biến là gì?** Kết thúc option parsing ở công cụ hỗ trợ.
5. **Tên file bắt đầu bằng dấu `-` cần xử lý thế nào?** Dùng `./` prefix hoặc `--` nếu command hỗ trợ.
6. **`ls -l` là schema máy đọc ổn định không?** Không.
7. **TTY có thể tác động output gì?** Màu, cột, progress, buffering và control sequences.
8. **`sed -i` portable giữa GNU/BSD không?** Không; argument backup suffix có thể khác.
9. **Vì sao không redirect `sed` vào chính input?** Có nguy cơ truncate trước khi đọc.
10. **`date -d` có trên macOS BSD date mặc định không?** Không nên giả định.
11. **`stat -c '%s'` là GNU hay BSD style?** GNU.
12. **`stat -f '%z'` là GNU hay BSD style?** BSD/macOS thường gặp.
13. **`grep -F` thích hợp cho gì?** Literal fixed-string search.
14. **`grep -P` có portable không?** Không, phụ thuộc implementation/build.
15. **`find -maxdepth` thuộc POSIX chuẩn không?** Không.
16. **`find -printf` có trên BSD mặc định không?** Không.
17. **`find -exec ... {} ';'` giải quyết gì?** Truyền từng pathname làm argument, tránh whitespace splitting.
18. **`find -exec ... {} +` khác `;`?** Có thể gộp nhiều path trong một command.
19. **`xargs -r` có portable không?** Không hoàn toàn.
20. **`find -print0 | xargs -0` giúp gì?** NUL-delimited filename framing khi cả hai tool hỗ trợ.
21. **`ls -1` có xử lý filename chứa newline đầy đủ không?** Không.
22. **`readlink -f` có trên mọi BSD/macOS không?** Không được đảm bảo.
23. **`realpath` rồi open có tránh TOCTOU tuyệt đối không?** Không.
24. **`du -h` có nên parse thành bytes chính xác không?** Không.
25. **Apparent size và disk allocation có giống nhau?** Không.
26. **`cp -a` có phải option POSIX portable không?** Không.
27. **`mv` qua hai filesystems có luôn atomic không?** Không.
28. **`echo` có behavior khác với `-n`/backslashes không?** Có.
29. **Vì sao dùng `printf '%s\n' "$value"`?** Giữ format cố định, in value literal.
30. **`printf '%q'` có portable trong POSIX sh không?** Không.
31. **`awk -F ','` có parse CSV quoted fields đầy đủ không?** Không.
32. **Gawk extensions có trên BusyBox awk không?** Không nên giả định.
33. **`ls` trong PowerShell thường là gì?** Alias `Get-ChildItem`.
34. **PowerShell pipeline cmdlet truyền gì?** Objects; native commands có text/byte streams.
35. **`Format-Table` có nên dùng trước JSON serialization không?** Không nếu cần property data gốc.
36. **CMD `find.exe` làm gì?** Tìm text, không duyệt filesystem như Unix `find`.
37. **`where.exe` và `Get-Command` có cùng phạm vi không?** Không.
38. **`LANG`/`LC_ALL` ảnh hưởng output gì?** Collation, formatting, messages và character classification.
39. **`LC_ALL=C` có sort tiếng Việt tự nhiên không?** Không.
40. **`C.UTF-8` có bắt buộc được cài mọi nơi không?** Không.
41. **Unix LF và Windows CRLF khác bytes gì?** LF 0A, CRLF 0D 0A.
42. **BOM có thể phá shebang như thế nào?** Đẩy `#!` khỏi đầu file.
43. **PowerShell 5.1 và 7 có thể ghi khác encoding không?** Có.
44. **`PATH` POSIX và Windows phân tách bằng gì?** Thường `:` và `;`.
45. **`pipefail` là POSIX sh requirement không?** Không.
46. **`$LASTEXITCODE` và `$?` trong PowerShell giống nhau không?** Không.
47. **Command returns 0 có đảm bảo data bytes đúng không?** Không.
48. **OS name có đủ để suy `sed` version không?** Không, còn PATH/build/package.
49. **Vì sao test zero/one/multiple records?** Phát hiện input rỗng/shape/arity differences.
50. **Khi nào nên pin implementation/version?** Khi cần extension cụ thể và có thể quản lý môi trường/test phù hợp.

## 36. Checklist kiểm tra tính di động của CLI

### 36.1. Phạm vi và command resolution

- [ ] Đã mô tả các OS, shell và utility implementations được hỗ trợ?
- [ ] Đã xác định môi trường có GNU, BSD/macOS, BusyBox hay PowerShell?
- [ ] Đã phân biệt shell parser với external executable được gọi?
- [ ] Đã kiểm tra command resolution qua `command -v`, `type -a` hoặc `Get-Command` phù hợp?
- [ ] Đã xem `PATH` và thứ tự các shims/aliases/functions khi cần?
- [ ] Đã kiểm tra tên trùng như `find`, `sort`, `ls`, `type` trong Windows?
- [ ] Đã ghi rõ version và feature được yêu cầu cho công cụ bên ngoài?
- [ ] Không dựa vào tên OS để đoán toolchain có option cụ thể?
- [ ] Đã tránh phụ thuộc vào shell startup/profile người dùng khi chạy CI?
- [ ] Đã có thông báo lỗi rõ nếu implementation được yêu cầu không tồn tại?

### 36.2. Option syntax và data safety

- [ ] Đã xác nhận mọi `-x`/`--long-option` được tool đích hỗ trợ?
- [ ] Đã biết `--` có được utility hỗ trợ không trước khi dùng?
- [ ] Đã xử lý filename bắt đầu bằng `-` bằng path/option contract phù hợp?
- [ ] Đã không dựa vào GNU argument permutation nếu cần portable parsing?
- [ ] Đã phân biệt `sed -i` GNU/BSD và cách xử lý backup suffix?
- [ ] Đã không redirect output vào chính file nguồn theo cách truncate?
- [ ] Đã phân biệt GNU `date -d` và BSD/macOS date flags?
- [ ] Đã có adapter metadata nếu dùng `stat -c`/`stat -f`?
- [ ] Đã tránh GNU-only `find -printf`/`grep -P`/`sort -V` khi target không hỗ trợ?
- [ ] Đã test empty input trước khi dùng `xargs` cho thao tác side effect?
- [ ] Đã giữ filename argument boundaries thay vì `for f in $(ls)`?
- [ ] Với thao tác xóa/sửa file, đã thử trên fixture riêng và có rollback?
- [ ] Đã biết việc copy/move có thể đổi ACL, xattrs, mode hoặc atomicity?
- [ ] Không giải nén archive chưa tin cậy vào thư mục production nếu thiếu path policy?

### 36.3. Định dạng đầu ra và input records

- [ ] Không parse output bảng của `ls -l`/`df`/`ps` như schema cột bất biến?
- [ ] Nếu có structured output, đã chọn properties/schema được công cụ tài liệu hóa?
- [ ] Đã tách human-readable display khỏi machine-readable output?
- [ ] Đã tắt màu/progress/ANSI output khi chương trình downstream cần raw data?
- [ ] Đã xác định stdout và stderr theo command contract?
- [ ] Đã phân biệt NUL framing với newline framing cho path lists?
- [ ] Đã kiểm tra filenames chứa space, tab, leading `-` và Unicode?
- [ ] Đã kiểm tra record zero/one/many và array vs scalar output?
- [ ] Đã không dùng `awk -F ','` thay CSV parser khi có quoted fields?
- [ ] Đã không dùng `sed`/`grep` như parser JSON/YAML nested data?
- [ ] Đã định nghĩa units và metric rõ nếu báo cáo file size/disk usage?
- [ ] Đã kiểm tra exit status **và** output schema/hậu điều kiện?

### 36.4. Locale, thời gian, encoding và filesystem

- [ ] Đã xác định locale của process thực chứ không suy từ terminal local?
- [ ] Đã hiểu `LC_ALL` có thể thắng `LANG`/`LC_*`?
- [ ] Nếu cần byte-oriented sort, đã test `LC_ALL=C` đúng dữ liệu?
- [ ] Không nhầm C collation với thứ tự ngôn ngữ tiếng Việt?
- [ ] Đã kiểm tra `C.UTF-8`/locale UTF-8 thực có trên image đích?
- [ ] Đã xác định timezone business, timezone process và timestamp format?
- [ ] Đã xét DST khi tính ngày/giờ theo lịch?
- [ ] Đã thống nhất UTF-8, BOM và LF/CRLF theo file contract?
- [ ] Đã test encoding mặc định của Windows PowerShell 5.1 vs PowerShell 7 nếu có liên quan?
- [ ] Đã tránh UTF-8 BOM trước Unix shebang?
- [ ] Đã kiểm tra code page/console encoding nếu dùng native Windows tools?
- [ ] Đã biết case sensitivity của filesystem/volume đích?
- [ ] Đã phân biệt absolute path, drive-relative path và UNC paths?
- [ ] Đã xác định symlink behavior, working directory và mount boundaries?
- [ ] Đã không coi path canonicalization là cách loại bỏ mọi TOCTOU race?

### 36.5. Shell và process behavior

- [ ] Đã sử dụng shebang/interpreter phù hợp với Bash hay POSIX sh?
- [ ] Không dùng Bash `[[...]]`/array/`pipefail` rồi chạy bằng `sh` không hỗ trợ?
- [ ] Đã biết `source` và `.` thực thi shell code, không phải load data thụ động?
- [ ] Đã phân biệt PowerShell cmdlets/objects với native text commands?
- [ ] Đã tránh `Format-Table` trước data serialization khi cần properties?
- [ ] Đã biết `$LASTEXITCODE` khác `$?` trong PowerShell?
- [ ] Đã biết CMD `%VAR%`/delayed expansion có evaluation timing riêng?
- [ ] Đã xử lý exit status của pipeline và command chaining đúng shell?
- [ ] Đã kiểm tra non-interactive stdin/TTY khác terminal interactive?
- [ ] Đã định nghĩa lúc nào failures là business-empty vs system-error?

### 36.6. Test, triển khai và kiểm soát thay đổi

- [ ] Đã chạy test trên các OS/shell/utility versions thật sự được hỗ trợ?
- [ ] Đã kiểm tra runner sạch với PATH tối giản và không có user aliases?
- [ ] Đã dùng image/toolchain pinning nếu phụ thuộc extension riêng?
- [ ] Đã test xử lý các files có tên phức tạp ở POSIX và Windows theo khả năng OS?
- [ ] Đã test exact bytes khi encoding là requirement, không chỉ text hiển thị?
- [ ] Đã so expected stdout/stderr/exit code trên từng môi trường?
- [ ] Đã có capability probe an toàn, không viết/xóa dữ liệu user?
- [ ] Đã kiểm tra commands có side effects trên workspace test được xác minh scope?
- [ ] Đã có fallback rõ ràng hoặc fail-fast khi feature không được hỗ trợ?
- [ ] Đã ghi lại giới hạn portability thay vì nói “works everywhere”?
- [ ] Đã xem xét package/source trust và quyền thực thi của runtime?
- [ ] Đã xác nhận lệnh thành công **và** kết quả nghiệp vụ/metadata đúng contract?

**Ghi nhớ:** Sự khác biệt giữa GNU, BSD/macOS, BusyBox, POSIX `sh`, Bash, PowerShell và CMD không chỉ nằm ở tên option. Chúng còn khác **cách shell tạo arguments, command được tìm trong PATH, output có phải text hay object, locale/timezone, encoding/BOM/CRLF, cách xử lý filename và mã thoát**. Để tự động hóa đáng tin, hãy dùng **subset được hỗ trợ**, hoặc pin implementation và viết adapter rõ ràng; không parse output chỉ phục vụ hiển thị; không đoán default từ tên OS; luôn kiểm tra trên runtime đích với fixture an toàn và xác nhận **dữ liệu, metadata, streams và status** theo hợp đồng.
