# Kiểm thử nhiều phiên bản shell và hệ điều hành

> **Chương:** Kiểm thử  
> **Mô-đun:** OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT — làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát; thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

## 1. Mục tiêu và phạm vi

Sau bài học, bạn có thể:

1. Xác lập **hợp đồng tương thích** thay vì phát biểu mơ hồ “script chạy trên mọi hệ điều hành”.
2. Phân biệt shell grammar, shell implementation/version, tiện ích ngoài shell, OS, architecture, filesystem, locale, launcher và quyền process.
3. Thiết kế **ma trận kiểm thử hữu hạn** cho POSIX `sh`, Bash, các Unix-like shell khác và PowerShell.
4. Kiểm tra cú pháp, hành vi, exit status, stdout/stderr, đường dẫn, biến môi trường, input biên và tác động lên dữ liệu.
5. Phát hiện script chỉ “tình cờ chạy được” vì `/bin/sh` thực chất là Bash hoặc runner mặc định chọn shell khác dự kiến.
6. Viết shell test harness tối thiểu, assert được hành vi mà không phụ thuộc output của một máy duy nhất.
7. Thiết lập kiểm thử nhiều OS/phiên bản trong CI bằng runners, containers hoặc virtual machines **đã được phép sử dụng**.
8. Nhận diện các khác biệt Bash 3/4/5, dash, BusyBox ash và PowerShell 5.1/7 mà không tự giả định tính năng.
9. Quản lý test fixtures, cleanup, process timeout, log đã lọc và phân biệt lỗi sản phẩm với lỗi hạ tầng test.
10. Tổng hợp bằng chứng về tính di động, công bố giới hạn và thiết kế regression tests cho mỗi lỗi được sửa.

**Phạm vi an toàn:** Bài kiểm thử thao tác trên dữ liệu giả, thư mục tạm do test sở hữu và child processes do test tạo. Không chạy `rm -rf` với path tùy ý, không đổi quyền system, không cài phần mềm lên host production, không gửi log chứa credentials. Các đoạn cấu hình CI/container có thể cần điều chỉnh theo phiên bản runner hoặc image mà dự án đã duyệt.

## 2. “Chạy được trên nhiều hệ” có nhiều cấp độ

### 2.1. Năm mức chất lượng khác nhau

| Mức | Bằng chứng | Chưa chứng minh được |
|---|---|---|
| **1 — Parse** | `sh -n script.sh` hoặc `bash -n` thành công | Logic hoặc các công cụ ngoài tồn tại. |
| **2 — Launch** | Interpreter/executable được tìm thấy, process khởi chạy | Kết quả đúng hoặc xử lý lỗi đúng. |
| **3 — Behavior** | Test cases xác nhận status, stdout/stderr, file output | Mọi platform hoặc mọi tình huống biên. |
| **4 — Compatibility matrix** | Cùng behavioral contract đạt trên từng target đã công bố | Những OS/versions không nằm trong matrix. |
| **5 — Operational readiness** | Có timeout, cleanup, permissions, log và triển khai tái hiện được | Không phải bảo đảm “không bao giờ lỗi”. |

Một script qua được `bash -n` mới chỉ **không lỗi parse theo Bash đang gọi**. Ngay cả khi chạy đúng trên Bash 5 ở Linux, bạn chưa chứng minh được nó chạy trên Bash 3, dash, Alpine ash hay Windows PowerShell.

### 2.2. Bốn lớp khác biệt phải xác định độc lập

~~~text
                      Script / Automation
                              |
               +--------------+--------------+
               |              |              |
             Parser       External tools   Runtime context
        sh / bash / pwsh   grep / sed / awk  PATH / cwd / env / locale
               |              |              |
               +--------------+--------------+
                              |
                    OS, filesystem, process model
                      Linux / macOS / Windows
                              |
                       Behavioral assertions
~~~

Hai phép thử cùng shell version nhưng khác OS vẫn có thể lỗi vì `sed -i`, `date -d`, executable permissions hoặc path separators. Hai OS giống nhau nhưng runner khác CWD/PATH cũng có thể có kết quả khác.

### 2.3. Phân biệt compatibility và correctness

*Compatibility* nghĩa là môi trường có thể thực hiện **hành vi đã quy định**. *Correctness* nghĩa là output, exit status và side effects khớp yêu cầu nghiệp vụ. Một script chạy được trên nhiều hệ nhưng in sai định dạng vẫn không đúng; script đúng ở Linux nhưng fail vì thiếu Bash trên image target vẫn không đạt hợp đồng di động.

### 2.4. Không lấy sự vắng mặt của lỗi làm điều kiện PASS

~~~sh
# Mẫu test quá yếu:
sh report.sh
printf 'done\n'
~~~

Lệnh `printf` ở cuối có thể trả `0` dù `report.sh` đã fail; nếu CI chỉ nhìn exit code cuối, test báo PASS giả. Test tốt phải kiểm tra **status của command cần kiểm tra**, output đúng và không có side effects ngoài dự kiến.

## 3. Định nghĩa hợp đồng trước khi chọn matrix

### 3.1. Mẫu hợp đồng cho script POSIX sh

~~~text
Name: scripts/normalize-report.sh
Supported OS: Debian Linux, Alpine Linux, macOS versions in CI
Interpreter: POSIX-style /bin/sh, no Bash-only constructs
External commands: POSIX printf, test, grep -E, sort, wc
Input: UTF-8 text files, names may contain spaces
Output: UTF-8 records; no stdout diagnostics mixed with data
Exit: 0 success; 2 invalid arguments; nonzero on I/O errors
Relative paths: resolved against the supplied working directory
Locale used for deterministic sorting: LC_ALL=C when acceptable
Security: run as unprivileged account; no network or privileged writes
Evidence: syntax + behavior tests on named images/runners
~~~

“POSIX shell” là **mức cú pháp và hành vi**; không có nghĩa Windows native được cung cấp `/bin/sh`. Dòng về locale phải phù hợp với nghiệp vụ: `LC_ALL=C` có thể làm thứ tự sắp xếp ổn định theo byte/ASCII, nhưng không thay thế xử lý Unicode tiếng Việt.

### 3.2. Mẫu hợp đồng cho script Bash

~~~text
Name: scripts/build-bundle.bash
Interpreter: Bash >= 4.0
Required extensions: indexed arrays, associative arrays, [[ ]]
OS target: supported Linux/macOS runners with compatible Bash installed
Tools: explicitly documented executable versions and flags
CI launcher: bash (not sh)
Unsupported: Bash 3, dash/ash alone, Windows CMD/PowerShell native
Tests: Bash minimum-version job + current supported-version jobs
~~~

Không đổi `#!/usr/bin/env bash` thành `#!/bin/sh` nếu nội dung vẫn dùng arrays, `[[ ... ]]`, `declare -A` hoặc `pipefail`. **Chọn shell phù hợp với tính năng**, rồi thực hiện test trên targets thật.

### 3.3. Mẫu hợp đồng cho PowerShell

~~~text
Name: scripts/package.ps1
Interpreter: PowerShell 7+ (pwsh)
OS targets: Windows, Linux, macOS versions supported by project
Native tools: git and a declared packaging CLI with pinned contract
Input: typed parameters / validated strings; no Invoke-Expression
Output: structured objects for cmdlets; explicit files/encoding for native CLI
Exit: script explicitly returns intended process exit code
Unsupported: Windows PowerShell 5.1 unless tested separately
Tests: Pester + direct invocation on each supported OS
~~~

Windows PowerShell **5.1** và PowerShell **7+** không mặc nhiên thay thế nhau. Kiểm tra behavior của đường dẫn, encoding, native argv, error handling và installed modules theo versions được chọn.

### 3.4. Phần “không hỗ trợ” cũng là hợp đồng

Một hợp đồng rõ ràng có thể nói “chỉ Bash 5.x trên Linux” hoặc “Windows PowerShell 5.1 trên Windows”, miễn là phù hợp sản phẩm. **Tính di động không phải chỉ số càng rộng càng tốt**: mở rộng target có chi phí kiểm thử, bảo trì và nguy cơ phụ thuộc ngoài ý muốn.
## 4. Lập danh mục các target thực sự cần hỗ trợ

### 4.1. Phân loại theo OS, shell implementation và version

| Nền tảng | Shell mục tiêu | Điểm cần chứng minh |
|---|---|---|
| Debian/Ubuntu Linux | `/bin/sh` thường là dash; Bash cài riêng | POSIX syntax, GNU utilities, quyền file, locale. |
| Alpine Linux | BusyBox ash qua `/bin/sh` phổ biến | Không có Bash mặc định trong nhiều images; tiện ích BusyBox có flags riêng. |
| Các Linux khác | Bash, dash, ash hoặc implementation được công bố | OS image, toolchain, shell version và architecture. |
| macOS | `/bin/sh`, Bash phiên bản hệ thống hoặc Bash cài riêng | BSD utilities, Bash version thực, filesystem/locale. |
| Windows native | PowerShell 5.1, PowerShell 7+, CMD nếu cần | Object pipeline, native arg parsing, ACL, CRLF/path. |
| WSL | Linux distro `sh`/Bash chạy trên Windows | Linux process/filesystem semantics, Windows interoperability. |
| Git Bash/MSYS2 | Runtime shell và Unix utilities được đóng gói | Path conversion, native Windows applications, permissions. |

Bảng chỉ mô tả **khả năng thường gặp**; không thay việc kiểm tra ảnh/container/host cụ thể. Không suy mọi macOS có Bash 4+, mọi Linux có dash, hoặc mọi Windows có `pwsh`.

### 4.2. Phiên bản shell là một trục kiểm thử riêng

Nếu script yêu cầu Bash >= 4, đừng chỉ kiểm tra `bash --version` trên máy phát triển. Cần tối thiểu **bản thấp nhất được hỗ trợ**, cùng một hoặc nhiều bản đang dùng trong production. Features có thể tồn tại trong nhiều shells nhưng khác option defaults và semantics.

Ví dụ:
- Bash 3.x: không có Bash associative arrays `declare -A`.
- Bash 4+: có associative arrays nhưng một số tính năng mới hơn vẫn không có trong mọi version.
- Bash 5.x: có thêm behaviors/features nhưng không làm GNU tools tự thành portable.
- Dash/ash: thường phù hợp POSIX sh với tập extensions riêng; không nên dùng Bash arrays.
- ksh/zsh/fish: ngữ pháp và compatibility modes khác nhau; không gộp vào một nhóm “Unix shell” không phân biệt.

### 4.3. Đừng bùng nổ số tổ hợp vô ích

Nếu có 6 OS × 5 shells × 4 versions × 3 locales = 360 jobs, chi phí rất lớn. Chọn matrix theo:
1. **Required:** tổ hợp thực sự triển khai hoặc cam kết hỗ trợ.
2. **Boundary:** bản thấp nhất/bản mới nhất của phiên bản support window.
3. **Representative:** một số shell POSIX độc lập và filesystem/locale quan trọng.
4. **Nightly/periodic:** mở rộng cho tổ hợp nhiều nhưng ít thay đổi, nếu chi phí cho phép.
5. **Negative target:** đảm bảo rõ ràng lỗi hoặc từ chối khi thiếu dependency, không báo PASS giả.

Trọng tâm là coverage của **các rủi ro khác nhau**; không chỉ tăng số lượng jobs.

### 4.4. Lưu provenance của môi trường

Ghi OS release/image digest hoặc version, architecture, executable path, shell version, command versions, locale, working directory và mode của runner. Không log toàn bộ environment vì có thể chứa secrets. Một kết quả `PASS` vô nghĩa nếu không biết bản nào đã chạy.

## 5. Nhận diện shell nào thật sự thực thi script

### 5.1. Shebang so với lệnh gọi

| Cách gọi | Ai chọn interpreter? |
|---|---|
| `./script.sh` | Hệ hỗ trợ shebang, quyền execute và launcher. |
| `sh script.sh` | Command `sh` do caller chọn, thường bỏ qua lựa chọn shebang. |
| `bash script.sh` | Bash được caller chọn, không chứng minh POSIX compatibility. |
| `pwsh -File script.ps1` | PowerShell 7+ nếu `pwsh` hiện diện và được resolve đúng. |
| CI inline `run` | Shell do CI runner/config step chọn, có thể không dùng shebang. |
| `sh -c 'literal'` | Một shell mới parse string literal đó; không phải nội dung file script. |

Một file có shebang `#!/usr/bin/env bash` không an toàn để gọi bằng `sh script.sh` nếu chứa Bashisms. Ngược lại, Bash parse thành công một script `#!/bin/sh` không đủ chứng minh POSIX correctness.

### 5.2. Shell hiện tại khác login shell preference

`$SHELL` thường mô tả login shell/configured shell của user, **không nhất thiết là interpreter đang chạy file**. `$0` cũng có thể phản ánh invocation name hoặc script path; `$BASH_VERSION` là một biến đặc thù Bash nhưng chỉ hữu ích khi code được Bash diễn giải.

**Bằng chứng tốt hơn:** Ghi rõ command dùng để launch, đường dẫn interpreter trong runner, test cú pháp dưới shell target và behavioral assertions.

### 5.3. Kiểm tra lệnh có tồn tại mà không thay đổi hệ thống

~~~sh
command -v sh
command -v bash || :
command -v dash || :
command -v pwsh || :
~~~

`command -v` là công cụ lookup trong shell, nhưng một số tên có thể là function/alias; khi cần exact executable, kiểm tra path resolution theo nền tảng. Không tự cài tool vào CI/production chỉ để “làm matrix đủ hàng” nếu không nằm trong kế hoạch môi trường test.

### 5.4. Đừng dùng lệnh dò shell không portable làm điều kiện duy nhất

`ps -p $$ -o comm=` có thể hữu ích trên vài Unix, nhưng không phải giao diện xác định shell chính xác trong mọi invocation (wrapper, subshell, command name có thể khác). Dùng **hợp đồng launcher + runtime observation** và test chức năng, không một phép đo heuristic.

## 6. Test cú pháp trên nhiều shell nhưng hiểu giới hạn

### 6.1. Các lệnh kiểm tra parse phổ biến

~~~sh
sh -n ./script.sh

# Chỉ khi executable tồn tại:
bash -n ./script.sh
dash -n ./script.sh
~~~

`-n` yêu cầu shell đọc/parse mà không thực thi commands thông thường, nhưng không bảo đảm kiểm tra mọi semantic runtime hoặc mọi lỗi chỉ xuất hiện lúc expansion/evaluation. Trong interactive mode, một số shells còn có khác biệt xử lý `-n`. Dùng noninteractive file trong CI.

### 6.2. Lệnh test syntax phải khớp target

Nếu script Bash có:
~~~bash
declare -A mapping=([ok]=pass)
[[ -n "${mapping[ok]}" ]]
~~~
thì `bash -n` thành công là mong đợi; `sh -n` trong một số shell có thể fail hoặc, nếu `sh` trỏ tới Bash, lại tình cờ pass. Điều đó không thay contract **Bash 4+**.

### 6.3. Phân tích cú pháp không phải chạy logic

~~~sh
#!/bin/sh
missing_command --mode test
~~~

Một shell có thể parse thành công dù `missing_command` không được cài. Để xác minh behavior, chạy trong **fixture an toàn**, kiểm tra exit status và stderr. Đừng ghi shell test là PASSED chỉ vì parser không phản đối.

### 6.4. Lint có ích nhưng không thay matrix runtime

ShellCheck phát hiện nhiều lỗi quoting, unset variables và Bashisms nếu cấu hình đúng target shell (`sh`/`bash`). Tuy nhiên linter không chứng minh `grep`, `date` hoặc `sed` của OS target có các flags đúng, cũng không chứng minh filesystem permissions.

### 6.5. Kiểm tra phiên bản trước khi test behavior yêu cầu feature mới

Trong Bash:
~~~bash
if (( BASH_VERSINFO[0] < 4 )); then
    printf 'Bash 4+ required\n' >&2
    exit 2
fi
~~~

Đoạn này **không phải POSIX shell script**. Nếu test được gán nhãn Bash 3 negative-target, phải mong đợi việc từ chối rõ ràng chứ không đánh dấu cả job thất bại do cú pháp không tương thích ngoài ý muốn.
## 7. Khác biệt ngôn ngữ: kiểm tra Bashisms và POSIX contract

### 7.1. Các construct cần test hoặc loại khỏi POSIX script

| Construct | POSIX sh | Bash và điều kiện |
|---|---|---|
| `[ "$x" = y ]` | Có, qua `test` | Có. |
| `[[ $x == y ]]` | Không yêu cầu | Bash-specific/ksh-like, không POSIX. |
| `$((a+1))` | Có, arithmetic expansion | Có. |
| `((a++))` như một lệnh | Không yêu cầu | Bash arithmetic command. |
| `a=(red blue)` | Không có arrays | Bash indexed arrays. |
| `declare -A a` | Không | Bash 4+ associative array. |
| `source ./file` | Không | Bash cung cấp; POSIX dùng `. ./file`. |
| `<<< "$text"` | Không | Bash here-string. |
| `<(cmd)` | Không | Bash process substitution. |
| `set -o pipefail` | Không trong POSIX shell cơ sở cũ | Bash và vài shell hỗ trợ; cần khai báo version/standard edition. |
| `local name` | Không bảo đảm | Bash/ash/dash có thể có variant, không dùng làm POSIX contract. |
| `printf '%s\n' "$x"` | Có | Có; tiện hơn `echo -e` cho output ổn định. |

**Lưu ý về chuẩn:** Các ấn bản POSIX và shells hiện hành có thể thay đổi tập được chuẩn hóa. Hãy ghi POSIX edition/phiên bản shell mà dự án thật sự hỗ trợ; đừng suy “mọi sh từ trước tới nay” nhận cùng options.

### 7.2. Unit test chống word splitting

~~~sh
#!/bin/sh
value='Bao cao; *.txt'
actual=$(printf '<%s>' "$value")
expected='<Bao cao; *.txt>'
[ "$actual" = "$expected" ] || exit 1
~~~

Truyền `value` dưới quote giữ một argument. Test với `$value` không quote có thể khác tùy `IFS` và files đang có trong CWD, chính là lỗi cần phòng ngừa. Fixtures nên có filename chứa spaces và metacharacters để lỗi lộ rõ.

### 7.3. Shell command substitution bỏ newline cuối

~~~sh
value=$(printf 'line\n\n')
[ "$value" = line ] || exit 1
~~~

Đây là behavior thường được POSIX quy định: các newline ở cuối output của command substitution bị loại. Nếu test yêu cầu giữ nguyên bytes, đừng đưa binary/multiline exact data qua shell variables; dùng file/stdin/byte-level tool.

### 7.4. read -r và IFS thay đổi cách xử lý dữ liệu

~~~sh
#!/bin/sh
printf ' first\\path \n' |
while IFS= read -r line; do
    printf 'line=[%s]\n' "$line"
done
~~~

`IFS=` giúp tránh trim whitespace đầu/cuối, `-r` giữ backslashes. Kết quả nên được assert theo text protocol, không dựa vào biến `line` vẫn tồn tại ở parent shell sau pipeline (subshell semantics khác nhau giữa implementations).

### 7.5. Không tin source file là chỉ đọc dữ liệu

`. ./file` có thể đổi CWD, PATH, shell options và thực thi commands trong shell hiện tại. Nếu test config parser, dùng **fixture dữ liệu** được parse theo format cụ thể; không source một file đến từ PR/user input chỉ để “test cho nhanh”.

## 8. Tiện ích ngoài shell: test GNU, BSD, BusyBox riêng

### 8.1. Shell parser và utility version là hai trục độc lập

Ví dụ:
~~~sh
#!/bin/sh
date -d 'yesterday'
~~~

Script hợp lệ về cú pháp shell nhưng `date -d` là GNU-style option, không có trên mọi BSD/macOS `date`. `#!/bin/sh` không khiến external tools thành POSIX-compatible.

### 8.2. Các khác biệt thường gây fail

| Utility | Option/behavior cần xem | Ý nghĩa đối với matrix |
|---|---|---|
| `sed` | `-i` GNU vs BSD cách nhận suffix | Không test in-place trên file gốc; dùng fixture riêng. |
| `grep` | `-P` có/không, ERE và locale | Chọn regex flavor và encoding đã công bố. |
| `find` | `-maxdepth`, `-printf` | Không xem mọi flags là POSIX. |
| `date` | `-d`, timezone parsing | Dùng runtime time API nếu cần đa OS. |
| `stat` | GNU `-c`, BSD `-f` | Có nhánh OS riêng hoặc abstraction. |
| `readlink` | `-f` không nhất quán | Không dựa duy nhất vào canonicalization flag. |
| `sort` | Collation tùy locale, `-V` extension | Cần test input có chữ hoa, dấu và digits. |
| `xargs` | `-0`, `-r` theo implementation | Test empty input, filenames có spaces. |
| `awk` | POSIX awk vs gawk-specific functions | Ghi dependency/feature set, không dựa basename. |
| `mktemp` | Hiện diện và flags khác nhau | Dùng platform API hoặc test helper đã xác minh. |

Đây không phải khẳng định mọi BSD/BusyBox đều thiếu mọi option; **tính khả dụng phải đo theo version**. Nếu sản phẩm yêu cầu GNU utilities, hãy công bố rõ và pin toolchain/image thay vì tạo matrix không đúng hợp đồng.

### 8.3. Test output là contract, không phải screenshot của terminal

Ví dụ `sort` có thể cho thứ tự khác do locale; nếu product yêu cầu bytewise order, test đặt locale `C` có chủ đích. Nếu product yêu cầu thứ tự theo tiếng Việt, cần specification riêng về collation và library locale, không thể mặc định `LC_ALL=C` là đúng.

### 8.4. Không kiểm tra destructive behavior trên dữ liệu thật

Test `sed -i` phải tạo file tạm:
~~~sh
# Pseudocode trên fixture test do bạn sở hữu:
# create temp/owned.txt
# invoke selected sed implementation on temp/owned.txt
# assert resulting bytes and cleanup only temp dir
~~~
Không dùng `sed -i` lên config dùng chung hay file trong home của người khác.

## 9. Đường dẫn, cwd, quyền và filesystem semantics

### 9.1. CWD của runner không bằng directory chứa script

~~~text
Script:  /work/project/scripts/run.sh
CWD:     /work/project/build
Input:   ./fixtures/input.txt
Resolve: /work/project/build/fixtures/input.txt
~~~

Khi script được gọi từ CI, cron, IDE hoặc container, CWD có thể được launcher chọn khác terminal. Test nên chạy script từ **ít nhất hai CWD** nếu hợp đồng cho phép nhiều địa điểm; hoặc cố định CWD đúng bằng runner configuration.

### 9.2. Linux và Windows dùng path khác, nhưng còn nhiều biến

Windows native dùng drive paths, UNC, ACLs và file associations; Unix-like dùng slash và permission bits. WSL/Git Bash có interop rules riêng. Không giả định:
- Filename case-sensitivity giống nhau trên mọi filesystem.
- `chmod +x` trên Unix tương đương execution policy của PowerShell.
- Symbolic links hoặc mount behavior giống nhau giữa host/container.
- Windows service có same mapped drives như user desktop.
- `/tmp` tồn tại trong mọi Windows native environment.

### 9.3. Fixture phải test ký tự dữ liệu “khó”

Bộ test đường dẫn có thể gồm:
~~~text
plain.txt
ten file co khoang trang.txt
-dau-gach-ngang.txt
unicode-tiếng-Việt.txt
duong-dan/thu-muc-con/input.csv
~~~

Không phải filesystem nào cũng chấp nhận mọi filename/Unicode normalization; tạo fixture theo target và **skip có lý do** trường hợp không thể biểu diễn, không gán PASS. Unix filenames còn có thể chứa newline; nếu ứng dụng cam kết hỗ trợ mọi tên file thì cần test byte-safe traversal, không chỉ split theo dòng.

### 9.4. Chạy test dưới identity dự kiến

CI job dùng admin/root có thể che lỗi quyền mà production account gặp. Chạy test bằng **tài khoản không đặc quyền** giống target khi phù hợp; không nâng quyền host để mô phỏng production. Nếu cần test denied cases, tạo fixtures có permission riêng trong isolated container/test VM hoặc mock filesystem policy, không thay ACL ngoài phạm vi lab.

### 9.5. Test path phải assert đúng file được đọc

Một test chỉ kiểm tra command exit 0 có thể PASS vì đọc nhầm file cùng tên ở CWD khác. Fixture nên chứa **marker độc nhất**, output assert marker chính xác, và kiểm tra không sinh files ngoài test root.

## 10. Locale, encoding, newline và biến môi trường

### 10.1. Matrix locale kiểm tra behavior có ý nghĩa

| Biến | Ảnh hưởng ví dụ |
|---|---|
| `LC_ALL` | Override các locale categories; có thể giúp deterministic tests. |
| `LANG` | Locale fallback nếu category khác không đặt. |
| `LC_COLLATE` | Thứ tự `sort` hoặc phạm vi so khớp pattern. |
| `LC_CTYPE` | Phân loại ký tự, xử lý text trong utilities. |
| `TZ` | Cách hiển thị/diễn giải múi giờ của một số tools. |

Chỉ test locales **được cài thực tế**; `C.UTF-8` không tồn tại mọi image. Nếu test nhiều locale, quyết định xem output khác nhau là **đúng theo specification** hay là bug.

### 10.2. CRLF, BOM và shebang

Shell script Unix lưu CRLF có thể khiến shebang interpreter path bị coi có carriage return; BOM trước `#!` có thể ngăn loader nhận shebang. Có thể có sự khác biệt giữa `sh script.sh` và `./script.sh`. Trong CI, kiểm tra line endings và encoding của file fixtures mà không tự động rewrite toàn repository.

### 10.3. Tiếng Việt không bằng ASCII-only assumptions

UTF-8 là encoding, không phải đơn vị độ dài. `wc -c` đếm bytes, `wc -m` trên utilities hỗ trợ đếm characters theo locale; cả hai không nhất thiết là số grapheme hiển thị. Test phải nói rõ **đang mong đợi byte length, code point count hay visual character count**.

### 10.4. Environment nên thiết kế theo allowlist

Các test có thể bị ảnh hưởng bởi `PATH`, `HOME`, `TMPDIR`, `BASH_ENV`, `CDPATH`, `IFS` hoặc PowerShell profile. Tạo environment tối thiểu và ghi **tên biến** cần thiết; không dump raw `env` trong CI công khai vì có thể lộ secrets.

### 10.5. Không chỉ test với dữ liệu “đẹp”

Input edge cases gồm: empty value, absent argument, whitespace, tabs, newline cuối thiếu, dấu `'`/`"`, `*`, `?`, `;`, `$()` như **text**, filename đầu dấu `-` và dữ liệu encoding lỗi khi contract yêu cầu. Dùng literal quoting/argv arrays để bảo đảm fixture data không bị shell thực thi.
## 11. Exit status và failure semantics phải được assert tường minh

### 11.1. Ba luồng kết quả độc lập

Một CLI có thể:
- **stdout:** dữ liệu thành công dành cho consumer.
- **stderr:** thông báo lỗi/chẩn đoán, không nhất thiết luôn là failure.
- **exit code:** status numeric cho process/runner.

Ví dụ một test contract:
~~~text
Given: invalid mode
Expected stdout: empty
Expected stderr: contains "invalid mode"
Expected status: 2
Expected files changed: none
~~~

Nếu chỉ nhìn `stderr` rỗng, có thể bỏ sót silent failure. Nếu chỉ nhìn exit 0, có thể bỏ sót output sai. Hãy assert **đúng các kênh mà sản phẩm cam kết**.

### 11.2. Luôn lấy status ngay sau command đích

~~~sh
if sh ./safe-tool.sh invalid; then
    printf 'unexpected success\n' >&2
    exit 1
else
    status=$?
    printf 'observed-error-status=%s\n' "$status"
fi
~~~

Trong `else`, `$?` là status của command được kiểm tra (do nhánh `if`), trước khi bị câu `printf` làm thay đổi. Với `! command`, status được đảo; nếu muốn **mã gốc**, tránh bọc `!` rồi đọc `$?` mà không hiểu semantics.

### 11.3. Pipeline có thể che lỗi command đầu

~~~sh
false | true
printf 'pipeline=%s\n' "$?"
~~~

Theo POSIX shell cơ sở, không đảo với `!`, pipeline status thường là command cuối; ví dụ này thường in 0. Bash có `pipefail`, một số shells khác có extension tương tự. Test **riêng theo hợp đồng**: script POSIX cần kiểm tra statuses theo cách không phụ thuộc `pipefail` nếu target cũ không hỗ trợ; script Bash có thể bật `set -o pipefail` và test hiệu lực của nó.

### 11.4. set -e không phải error handler toàn diện

`set -e` có nhiều ngoại lệ trong `if`, `&&`/`||`, pipeline, functions và command substitutions; một số chi tiết khác giữa shells/modes. Test failure paths bằng explicit guards:
~~~sh
if run_step; then
    printf 'step passed\n'
else
    code=$?
    printf 'step failed: %s\n' "$code" >&2
    exit "$code"
fi
~~~
Đây là ví dụ logic: `run_step` phải là function/executable thật trong chương trình, không phải lệnh giả có sẵn trên host.

### 11.5. 126 và 127 là manh mối, không phải toàn bộ error contract

Ở POSIX shell, `127` thường biểu thị command không tìm thấy, `126` biểu thị có lệnh nhưng không thể thực thi theo yêu cầu. Tuy nhiên caller/wrapper có thể biến đổi status, và các lệnh tự trả numeric codes của mình. Không coi một status trần đủ để khẳng định root cause: cần stderr, executable path, permission context.

### 11.6. Process kết thúc vì signal

Trên Unix, status process bị terminate bởi signal được phản ánh theo interface OS/shell, nhưng không dựa công thức `128+signal` như giao thức hoàn toàn portable giữa mọi shell. Khi test `SIGTERM`, chỉ dùng child thuộc test và có cleanup/timeout; không dùng `kill -9` với PID đọc từ log cũ. Windows process termination semantics khác Unix signals.

## 12. Streams, redirection, pipeline và file descriptors

### 12.1. Kiểm tra stdout và stderr riêng

~~~sh
# Ví dụ lệnh tạo hai streams, không ghi file:
sh -c 'printf "OUT\n"; printf "ERR\n" >&2'
~~~

Một test harness phải capture **độc lập**:
~~~text
stdout == "OUT\n"
stderr == "ERR\n"
status == 0
~~~
Không gộp `2>&1` nếu contract đòi phân biệt channel, vì output ordering trên pipelines/terminal có thể khó xác định.

### 12.2. Redirection order có ý nghĩa

~~~sh
# Mẫu cú pháp minh họa (không chạy trên log thật):
# command >out.txt 2>&1
# command 2>&1 >out.txt
~~~

Hai biểu thức **không tương đương**. Việc gộp stdout/stderr theo thứ tự từ trái sang phải phải được test bằng fixtures khi script xử lý logs. Bash shorthand `&>` không phải POSIX shell grammar portable nói chung.

### 12.3. Quy tắc newline trong output

Một test so sánh stdout exact bytes cần phân biệt:
- `printf 'ok'` xuất không newline.
- `printf 'ok\n'` xuất thêm một newline.
- Command substitution `$(cmd)` có thể loại bỏ trailing newline, gây false PASS.

Muốn byte-exact assertions hãy capture output vào **file tạm** rồi so với expected file, hoặc dùng API đọc bytes của Python/Node/test runner.

### 12.4. stderr không phải lúc nào cũng có nghĩa failed

Một số tools dùng stderr cho progress hoặc warnings dù exit code bằng 0. Spec phải nói có cho phép warnings không; đừng viết global rule “stderr nonempty = FAIL” nếu chưa được sản phẩm yêu cầu.

### 12.5. Buffer và deadlock trong CI

Nếu app launcher redirect cả stdout và stderr thành pipes, cần đọc hai streams cùng lúc; parent chỉ `waitFor()` mà không drain có thể khiến child block vì pipe đầy. Đặt timeout, giới hạn output và cleanup theo API, đừng chờ vô hạn rồi coi đó là “test shell bị treo”.

## 13. Jobs, background tasks và tín hiệu

### 13.1. Background job tạo nhiều điều cần chờ

~~~sh
(
    sleep 0.1 &
    job_pid=$!
    wait "$job_pid"
    printf 'child-complete\n'
)
~~~

`$!` là PID của asynchronous list gần nhất trong shell context; `wait` chờ child thuộc shell. Đây là lab chỉ dùng child do test tạo, không cần điều khiển process khác.

### 13.2. Test không được báo PASS trước khi child hoàn tất

Một script launch background process rồi `exit 0` ngay có thể tạo race: job CI kết thúc trước khi output file sẵn sàng. Test phải kiểm tra `wait`/process handles, statuses của từng child và timeout. Không dùng `sleep 10` như “bằng chứng” hoàn thành một việc; tốt hơn chờ điều kiện xác định có deadline.

### 13.3. Traps và cleanup có giới hạn

~~~sh
cleanup() {
    printf 'cleanup triggered\n' >&2
}
trap cleanup 0
~~~

`trap ... 0` thường chạy khi shell exit bình thường, nhưng `SIGKILL` không thể trap; abrupt CI cancellation, host crash hoặc container termination có thể để lại resources. Cleanup thiết kế chỉ tác động **files/processes test sở hữu**, không dựa vào glob toàn thư mục.

### 13.4. macOS/Windows không có cùng process signal model

PowerShell `Stop-Process`, Windows Job Objects và Unix `kill` không phải các API tương đương về mọi hành vi. Nếu bài test cần graceful shutdown, định nghĩa hợp đồng riêng cho OS target, dùng process handles và xác minh final state.

### 13.5. Test timeout phải phân biệt application failure với infrastructure timeout

- Application tự trả nonzero khi không hoàn thành.
- Test harness chủ động hủy vì deadline vượt.
- CI runner bị global job timeout.
- Host mất kết nối hoặc container bị killed.

Đây là bốn outcome khác nhau. Báo cáo cần giữ rõ loại timeout; không đưa mọi trường hợp vào một nhóm “command exit 1”.

## 14. Thiết kế bộ test: unit, integration, portability và smoke

### 14.1. Các lớp kiểm thử

| Lớp | Mục đích | Thực thi |
|---|---|---|
| **Static checks** | Parse + lint theo target shell | Chạy nhanh mỗi commit. |
| **Unit** | Functions/formatting thuần, edge cases | Fixtures nhỏ, cô lập. |
| **Contract** | Arguments, stdout, stderr, status, side effects | Gọi executable/script qua đúng launcher. |
| **Integration** | PATH, real utilities, permissions, filesystem | Image/VM thực của target. |
| **Compatibility matrix** | Thực hiện cùng contract trên nhiều platform/versions | CI multi jobs và logs có metadata. |
| **Smoke** | Kiểm tra tối thiểu sau package/deploy | Tại environment đích với quyền hạn chế. |

Không nhất thiết mọi test chạy trên mọi target. **Contract tests cốt lõi** nên chạy đủ matrix bắt buộc; static checks chỉ chạy một vài jobs có thể đủ nếu đã phân tích rõ.

### 14.2. Chọn test có giá trị cao

Bắt đầu với: arguments rỗng, chuỗi có spaces, newline cuối thiếu, filename đầu dấu `-`, command không tìm thấy, file không có, không có quyền đọc, tool trả nonzero, stdout/stderr đồng thời, CWD khác, PATH tối thiểu, timeout và line endings.

Mỗi test phải có **preconditions, action, assertions và cleanup**. Nếu một precondition không được đáp ứng (chẳng hạn không có locale yêu cầu), kết quả là **SKIP có lý do**, không phải PASS.

### 14.3. Determinism trước số lượng

Test lặp lại nhiều lần trên cùng một môi trường cần cho cùng output khi input và contract như nhau. Cố định locale, timezone, test root, random seed (nếu có), hiện diện của external tools; tránh phụ thuộc clock/network khi không cần.

### 14.4. Negative tests phải thất bại đúng cách

Test “Bash 3 không hỗ trợ associative arrays” có thể xác minh tool **từ chối rõ và có thông báo phù hợp**, không nên mong đợi thành công. Trong matrix, một **expected rejection** được assert đúng là PASS của test, không phải chạy lỗi rồi gắn nhãn “skip” vô điều kiện.

### 14.5. Isolation và cleanup

Tạo một **test root riêng cho mỗi job**, sử dụng APIs tạm an toàn. Đừng xóa recursive thư mục được dựng từ input không kiểm soát. Khi artifacts cần giữ để debug, chỉ upload logs/fixtures đã rà secrets, gắn retention và giới hạn quyền.
## 15. Xây test harness POSIX sh không phụ thuộc framework

### 15.1. Thiết kế một contract nhỏ

Giả sử `subject.sh` nhận `show TEXT`, in `TEXT` với một newline và exit 0; sai arguments thì stderr chứa `usage` và exit 2. Ta muốn test ranh giới arguments, không dùng `eval` hoặc một command string.

Script dưới đây là **minh họa** cho fixture test, không phải công cụ production:

~~~sh
#!/bin/sh
if [ "$#" -ne 2 ] || [ "$1" != show ]; then
    printf 'usage: subject.sh show TEXT\n' >&2
    exit 2
fi
printf '%s\n' "$2"
~~~

### 15.2. Harness xác nhận file output và status

Lưu nội dung này thành `test-subject.sh` trong một **workspace thử nghiệm mới** do bạn sở hữu; bảo đảm `subject.sh` ở cùng directory đã được kiểm tra. Test tạo tệp chỉ trong temp root mới:

~~~sh
#!/bin/sh
set -u

fail() {
    printf 'FAIL: %s\n' "$1" >&2
    exit 1
}

scratch=$(mktemp -d) || fail 'cannot create safe temp directory'
cleanup() {
    rm -f "$scratch/stdout" "$scratch/stderr" "$scratch/expected"
    rmdir "$scratch"
}
trap cleanup 0

sh ./subject.sh show 'A B; *.txt' \
    > "$scratch/stdout" 2> "$scratch/stderr"
status=$?

[ "$status" -eq 0 ] || fail "unexpected exit: $status"
printf '%s\n' 'A B; *.txt' > "$scratch/expected"
cmp "$scratch/expected" "$scratch/stdout" >/dev/null 2>&1 ||
    fail 'stdout bytes differed'
[ ! -s "$scratch/stderr" ] || fail 'unexpected stderr'

printf '%s\n' 'PASS: argv and output'
~~~

**Giới hạn đã công bố:** `mktemp -d` cần được toolchain test hỗ trợ, `cmp` là external dependency, thư mục test cần writable. Harness không dùng `set -e` để giữ quyền kiểm tra status sau command thất bại; mọi cleanup chỉ đụng tới các path cố định dưới `scratch`. Nếu `subject.sh` viết thêm file trong scratch, `rmdir` có thể báo directory not empty — đây là dấu hiệu cần điều tra chứ không phải lý do xóa cả thư mục không kiểm chứng.

### 15.3. Vì sao không dùng $(command) để so exact stdout?

`$(...)` loại bỏ trailing newlines, dẫn tới hai outputs `ok` và `ok\n` có thể trông giống nhau sau capture. Ghi vào file rồi dùng `cmp` giúp so **bytes chính xác**. Trên Windows native PowerShell nên dùng API file/byte arrays tương đương, không copy POSIX syntax.

### 15.4. Negative test riêng với status 2

~~~sh
sh ./subject.sh invalid x \
    > "$scratch/stdout" 2> "$scratch/stderr"
status=$?

[ "$status" -eq 2 ] || fail "expected exit 2, got $status"
[ ! -s "$scratch/stdout" ] || fail 'stdout should be empty'
grep -F 'usage:' "$scratch/stderr" >/dev/null 2>&1 ||
    fail 'missing usage diagnostic'
~~~

Đoạn mở rộng này nằm **trong cùng harness**, trước khi trap cleanup chạy. `grep -F` là fixed-string grep; không dựa PCRE. Nếu muốn assert stderr exact bytes, tạo thêm expected-stderr fixture và dùng `cmp`.

## 16. Dùng framework mà không phụ thuộc framework hoàn toàn

### 16.1. ShellCheck: static analysis

ShellCheck hữu ích với quoting, `SC2086` (word splitting), `SC2046` (unquoted substitution) và nhiều vấn đề khác. Nhưng warning codes/scope phụ thuộc phiên bản/target; không tắt mọi cảnh báo chỉ để job xanh.

~~~sh
# Chỉ khi tool đã cài và được pin trong test image:
shellcheck -s sh ./subject.sh
shellcheck -s bash ./bash-only.sh
~~~

Nếu script dùng Bash, chỉ định `-s bash`; không bảo rằng script POSIX chỉ vì ShellCheck không báo gì. Tool version phải được ghi trong CI metadata.

### 16.2. Bats cho Bash-style test workflows

Bats (Bash Automated Testing System) có `@test` blocks và helpers kiểm tra output/status. Ví dụ minh họa:
~~~bash
@test "show preserves one argument with spaces" {
  run sh ./subject.sh show "hello world"
  [ "$status" -eq 0 ]
  [ "$output" = "hello world" ]
}
~~~

Bats phục vụ môi trường có Bash/Bats, **không làm script được test phụ thuộc Bash**. Tuy nhiên `$output` được capture như text nên có thể không phân biệt mọi trailing newline; dùng byte-level asserts khi cần. Test phải chạy trong cwd fixture đã quy định.

### 16.3. Pester cho PowerShell

Pester hỗ trợ tổ chức test, assertions và setup/teardown trên PowerShell:
~~~powershell
Describe 'Normalize-Label' {
    It 'preserves spaces in labels' {
        Normalize-Label -Label 'Hai tu' | Should -Be 'Hai tu'
    }
}
~~~

Đây là test structure minh họa; function `Normalize-Label` phải được định nghĩa/import từ code dự án. Pester versions có cú pháp và module dependencies riêng, phải pin version. Đừng chạy test PowerShell-only từ một `/bin/sh` runner rồi coi là portability test.

### 16.4. Framework không thay process-level test

Một unit test source function có thể bypass shebang, PATH, native argument passing hoặc startup profiles. Bên cạnh Bats/Pester/unit tests, vẫn cần **một số tests gọi file/script đúng như production launcher**.
## 17. CI matrix: thiết kế hợp đồng, không lạm dụng tên runner

### 17.1. Mẫu matrix độc lập nhà cung cấp

~~~yaml
# PSEUDOCONFIG — không phải YAML có thể paste trực tiếp cho mọi CI.
targets:
  - os: linux-debian
    shell: posix-sh
    interpreter: /bin/sh
  - os: linux-alpine
    shell: busybox-ash
    interpreter: /bin/sh
  - os: macos
    shell: bash
    minimum_bash: "4.0"
  - os: windows
    shell: powershell
    version_family: "7+"
steps:
  - checkout_source
  - install_or_select_approved_test_toolchain
  - collect_sanitized_environment_metadata
  - run_syntax_checks
  - run_contract_tests_with_owned_fixtures
  - publish_status_and_sanitized_logs
~~~

Ở CI cụ thể, `os`, `shell` và `steps` có schema riêng. Chỉ đặt platform thuộc hợp đồng; nếu runner không có Bash 4+, phải cài/bundle bản đã duyệt hoặc đánh dấu target chưa thể kiểm thử, **không giả định bản được tìm là đúng**.

### 17.2. CI job cần cung cấp bằng chứng tái hiện

Trong mỗi job, ghi metadata an toàn:
~~~text
CI job = os / shell / version class / architecture
Source revision = commit identifier
Test scenario = contract test name
Executable path / version = verified
Working directory = sanitized and non-secret
Locale = selected locale
Result = PASS / FAIL / SKIP + reason
~~~

Không đưa raw secret environment hoặc command argv chứa token vào artifacts. Nếu một target không chạy được vì runner mất kết nối, báo **INFRA ERROR** thay vì gộp vào FAIL của script.

### 17.3. Chọn hình thức chạy test theo mục tiêu

- **Runner native trên OS:** cần cho Windows-specific ACL, PowerShell và macOS/BSD utilities.
- **Containers trên Linux:** hữu ích cho Debian dash/Alpine ash/Bash variants, có thể cố định image digest; không thay thế macOS/Windows native.
- **VM/image riêng:** cần khi test quyền/locale/symlink hoặc OS versions mà container không mô phỏng.
- **Local development:** hữu ích cho vòng lặp ngắn, nhưng không thay matrix CI bắt buộc.

Một container Linux chạy trên máy Windows **không phải Windows native behavior test**.

### 17.4. Matrix phải thất bại khi assertion fail

CI wrapper phải preserve exit status của test command. Tránh:
~~~sh
# MẪU SAI nếu CI chỉ lấy status của command cuối:
sh ./test-subject.sh
printf 'tests done\n'
~~~
Dùng test trực tiếp hoặc:
~~~sh
if sh ./test-subject.sh; then
    printf 'tests passed\n'
else
    code=$?
    printf 'tests failed: %s\n' "$code" >&2
    exit "$code"
fi
~~~

### 17.5. Expected failures cần được kiểm tra chính xác

Test invalid arguments có thể đúng khi script trả 2, nhưng harness phải assert **đúng 2**, stderr cần thiết, stdout không có dữ liệu và không có side effects. Không dùng `|| true` toàn pipeline rồi tuyên bố mọi failure đều expected.

### 17.6. Chiến lược thay đổi về tần suất

- Mỗi commit: syntax/lint + contract tests trên những targets bắt buộc, chạy song song.
- Mỗi ngày/đêm: thêm ma trận OS/version/locale mà đội dự án thực sự cần.
- Trước release: kiểm tra OS/architecture và minimum supported version, ghi artifact reproducibility.
- Sau incident: thêm regression fixture mô phỏng **lỗi thật đã được xác nhận**.

Chọn cadence theo chi phí và rủi ro; không tự tạo periodic job nếu tổ chức chưa phê duyệt.

## 18. Container để kiểm tra POSIX sh trên Linux

### 18.1. Vì sao Debian dash và Alpine ash là cặp bổ sung tốt?

Chúng thường sử dụng hai implementations POSIX-oriented khác nhau và toolchain khác: Debian có GNU utilities, Alpine thường có BusyBox. Một script vô tình dùng Bashism hoặc GNU-only flag có cơ hội lộ lỗi trong ít nhất một môi trường.

### 18.2. Kiến trúc kiểm thử

~~~text
Host test controller
      |
      +-> Linux container A: /bin/sh = dash-like
      |       -> syntax + contract suite
      |
      +-> Linux container B: /bin/sh = BusyBox ash-like
      |       -> syntax + contract suite
      |
      +-> Linux container C: required Bash version
              -> Bash-specific suite
~~~

Cấu hình image phải được giữ theo **version/digest đã phê duyệt**, mount source read-only nếu chỉ đọc, và cấp writable temp riêng cho fixtures. Không mount thư mục chứa secrets tùy tiện; không chạy privileged containers chỉ để test quoting.

### 18.3. Một lệnh Docker minh họa trên Unix host

~~~sh
# MINH HỌA: image ref phải thay bằng image đã duyệt.
# docker run --rm --read-only --tmpfs /tmp \
#   --mount type=bind,src="$PWD",dst=/src,readonly \
#   --workdir /src APPROVED_IMAGE_REF \
#   /bin/sh -c 'sh -n ./subject.sh && sh ./test-subject.sh'
~~~

Lệnh được comment vì `APPROVED_IMAGE_REF` không phải image có sẵn; tùy Docker daemon/host, mounts và user ID phải điều chỉnh. `--read-only` cho root filesystem có thể cần writable temp mount; chỉ tạo resources test cần thiết, không bỏ mọi hạn chế để job pass.

### 18.4. Container tối giản có thể thiếu tools của harness

Một minimal image có thể không có `grep`/`cmp`, `mktemp` hoặc full `ps`. Phân biệt:
- **Product dependency failure:** script sản phẩm cần tool mà image không cung cấp.
- **Harness dependency failure:** chỉ test runner cần tool đó.
- **Unsupported target:** image không nằm trong hợp đồng.

Tương ứng, bundle test tools trong image test **đã duyệt**, hoặc dùng harness trên host nhưng chạy subject trong container. Đừng vô tình thêm production dependencies chỉ để harness chạy.

### 18.5. Containers không mô phỏng kernel khác

Linux container chia sẻ Linux kernel của host (trừ lớp VM của hệ container). Nếu phải kiểm tra macOS kernel, Windows ACL hoặc OS-specific process model, dùng native runner/VM phù hợp, không tuyên bố “đã test Windows” từ kết quả của Linux Docker image.

### 18.6. Đọc lại image provenance khi job PASS

Image tags có thể đổi nội dung; với yêu cầu reproducibility cao hãy khóa digest và ghi digest trong báo cáo. Tuy vậy digest cố định không loại trừ dependency từ network, time hoặc host mounts: test tốt nên kiểm soát các yếu tố đó hoặc công bố chúng.
## 19. PowerShell trên Windows, Linux và macOS

### 19.1. Kiểm tra đúng host và version

~~~powershell
$PSVersionTable | Format-List
Write-Output ('PowerShell process PID: ' + $PID)
Write-Output ('Provider location: ' + (Get-Location).Path)
Write-Output ('Filesystem CWD: ' + [Environment]::CurrentDirectory)
~~~

`$PSVersionTable` cho thấy phiên bản/edition của PowerShell. Trong PowerShell 7+, `$IsWindows`, `$IsLinux` và `$IsMacOS` hỗ trợ xác định OS; Windows PowerShell 5.1 không cung cấp mọi biến này theo cách tương tự. Kiểm tra `$PSVersionTable.PSEdition` và OS đúng phiên bản thay vì đoán.

### 19.2. Khác biệt lớn với POSIX pipeline

PowerShell cmdlets truyền **đối tượng** qua pipeline; POSIX shell thường truyền byte/text streams. Test `Get-Process | Where-Object` cần assert fields/data types, không so screenshot của console vì rendering width và formatting có thể thay đổi.

Ví dụ:
~~~powershell
$rows = @(
    [pscustomobject]@{ Name = 'alpha'; Count = 2 }
    [pscustomobject]@{ Name = 'beta'; Count = 3 }
)
$result = @($rows | Where-Object Count -ge 3)
if ($result.Count -ne 1 -or $result[0].Name -ne 'beta') {
    throw 'PowerShell object-pipeline contract failed'
}
~~~

### 19.3. PowerShell $?, $LASTEXITCODE và throw

`$?` là Boolean success status của statement trong PowerShell context. `$LASTEXITCODE` thường chứa numeric exit code của native executable gần nhất; nó không được cập nhật theo cùng cách bởi mọi cmdlet. Một số behaviors khác giữa PowerShell 5.1 và 7+.

~~~powershell
& $trustedNativeTool --version
$nativeStatus = $LASTEXITCODE
if ($nativeStatus -ne 0) {
    throw "Native tool failed: $nativeStatus"
}
~~~

`$trustedNativeTool` cần được khởi tạo bằng executable đáng tin trong test. Nếu muốn test script trả exit code đúng khi chạy bằng `pwsh -File`, dùng một process wrapper nhận `ExitCode`, không chỉ chạy inline trong test session rồi đọc `$?`.

### 19.4. Encoding và redirection theo version

Windows PowerShell 5.1 và PowerShell 7+ có khác biệt về mặc định encoding/text output và native pipeline behavior. Để test file bytes chính xác, dùng APIs tường minh:
~~~powershell
$bytes = [System.Text.Encoding]::UTF8.GetBytes("Việt Nam" + [Environment]::NewLine)
[System.IO.File]::WriteAllBytes($approvedTempFile, $bytes)
~~~

Đây là snippet ví dụ: `$approvedTempFile` phải là path **trong temp root do test sở hữu**, không dùng file thật. Nếu protocol yêu cầu LF ngay cả trên Windows, ghi `[char]10` thay vì `Environment.NewLine` và test byte-level.

### 19.5. Provider location khác filesystem CWD

`Get-Location` có thể nằm trong `HKCU:` (Registry provider) trên Windows; một native executable vẫn cần filesystem working directory. Test launcher dùng `-WorkingDirectory`/`ProcessStartInfo.WorkingDirectory` và in CWD **trong child**; không dựa chỉ vào `$PWD`.

### 19.6. Không dùng Invoke-Expression với dữ liệu test

Để truyền filename/argument có dấu `;`, khoảng trắng hoặc `$()` như text:
~~~powershell
$tool = 'git'
$argv = @('--version')
& $tool @argv
~~~
Nếu `$tool` đến từ user, vẫn cần executable allowlist. Không xây `$command = "$tool $value"` rồi `Invoke-Expression` chỉ để kiểm thử quoting.

## 20. Ứng dụng khác gọi script: shell=False và argv

### 20.1. Python subprocess tách executable và arguments

~~~python
import subprocess
import sys
import tempfile

program = "import os,sys; print('cwd=' + os.getcwd()); print('value=' + sys.argv[1])"
value = "A B; $(printf SHOULD_STAY_TEXT)"

with tempfile.TemporaryDirectory(prefix="shell-test-") as root:
    result = subprocess.run(
        [sys.executable, "-c", program, value],
        cwd=root,
        shell=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=5,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "value=" + value in result.stdout
~~~

Child tự in CWD do parent cấp, còn dấu `;` và `$(...)` trong `value` chỉ là dữ liệu argv. Source `-c` là literal do test viết; nếu nối input vào source, lại có **Python code injection** dù `shell=False`.

### 20.2. Node.js spawn và process.cwd

~~~javascript
const { spawnSync } = require("node:child_process");
const os = require("node:os");
const fs = require("node:fs");
const path = require("node:path");

const root = fs.mkdtempSync(path.join(os.tmpdir(), "shell-test-"));
try {
  const data = "A B; $(printf STILL_TEXT)";
  const source = "process.stdout.write(process.argv[1]);";
  const child = spawnSync(process.execPath, ["-e", source, data], {
    cwd: root,
    shell: false,
    encoding: "utf8",
    timeout: 5000
  });
  if (child.error || child.status !== 0 || child.stdout !== data) {
    throw new Error("argv contract failed");
  }
} finally {
  fs.rmdirSync(root);
}
~~~

Đây là fixture ngắn dùng `spawnSync` cho test runner, **không** là khuyến nghị cho web server đa request. Node versions cần được pin; kiểm tra cách `process.argv` hoạt động với `-e` và đường dẫn executable. Test cleanup chỉ xóa root test rỗng, không đụng directory của user.

### 20.3. Java ProcessBuilder với directory riêng

~~~java
ProcessBuilder pb = new ProcessBuilder(
    "/path/to/approved/executable", "--mode", "test"
);
pb.directory(new java.io.File("/path/to/owned/test-directory"));
pb.inheritIO();
Process child = pb.start();
int code = child.waitFor();
if (code != 0) {
    throw new IllegalStateException("child exit=" + code);
}
~~~

Đây là **mô tả API**, không chạy được nếu chưa thay các paths bằng executable/test directory có thật. Java `ProcessBuilder` với arguments riêng không tự gọi shell. Khi chủ động gọi `sh -c`, bạn đang tạo thêm một lớp parser và phải test nó riêng. Trong production cần timeout và stream draining, không chờ vô hạn như ví dụ API rút gọn.

### 20.4. Shell invocation differences phải có test riêng

| Cách gọi | Có shell parser không? | Test quan trọng |
|---|---|---|
| POSIX `sh script.sh` | Có, đọc file script | Shell selection, CWD, argv, stdout/status. |
| Python `subprocess.run([exe,*args],shell=False)` | Không thêm shell trung gian | Đúng executable, arg boundaries, timeout. |
| Node `spawn(exe,args,{shell:false})` | Không yêu cầu shell | Escaping không bị parse lại, process streams. |
| Java `ProcessBuilder(List)` | Không tự gọi shell | Working directory, args, env, exit. |
| PowerShell `& $exe @args` | PowerShell parse caller; native args theo runtime | Version-specific native argv behavior. |
| `sh -c "$untrusted"` hoặc `Invoke-Expression` | Có bước parse source mới | Đây là thiết kế rủi ro cần tránh, không “test cho an toàn” bằng input độc hại. |

### 20.5. Harness nên chạy từ caller giống production

Nếu production dùng Python subprocess để gọi shell script, test chỉ chạy script trong terminal sẽ bỏ sót Python-specific `cwd`, `env` hoặc timeout. Tạo ít nhất một integration test qua **đúng launcher chain**.

## 21. Các cặp đối chứng giúp tìm lỗi tương thích

### 21.1. A/B theo một thay đổi

| Cặp A/B | Giữ cố định | Thay đổi |
|---|---|---|
| Dash vs Bash | OS, source, data, CWD | Interpreter. |
| Bash 3 vs Bash 5 | OS/image tương đương nếu có thể | Minimum/version feature set. |
| GNU sed vs BSD sed | Input fixture và expected output | External utility. |
| Linux vs macOS | Shell contract và input | OS/filesystem/utility platform. |
| Windows PowerShell 5.1 vs PowerShell 7+ | Script interface và fixtures | Runtime/parser/version. |
| Default locale vs C | Tool/data và OS | Locale behavior. |
| Project-root vs temp CWD | Executable và input files | Working directory. |
| Valid vs invalid argument | Interpreter và environment | Input validation. |
| Path có spaces vs path đơn giản | Code và command | Filename encoding/quoting. |
| Root/admin vs unprivileged account | Fixture và operation | Permission context, chỉ trong test env được phép. |

### 21.2. Đừng thay mọi trục cùng lúc để “fix xanh”

Nếu job Alpine fail và Debian pass, khác biệt có thể do BusyBox tools, shell, filesystem layout hoặc package set. Chạy thử tối thiểu với **một giả thuyết** và ghi kết quả trước khi sửa; không cài hàng loạt GNU utilities rồi kết luận lỗi do ash.

### 21.3. Triaging theo layer

~~~text
Failure detected
      |
      v
Did interpreter launch? --No--> PATH/shebang/permission/loader
      |
     Yes
      |
      v
Did syntax parse? -------No--> Bashism/PowerShell grammar/version
      |
     Yes
      |
      v
Did required tool run? --No--> command lookup/tool flags/version
      |
     Yes
      |
      v
Were inputs resolved? --No--> cwd/paths/locale/encoding
      |
     Yes
      |
      v
Are outputs/status right? --No--> logic/streams/errors/permissions
      |
     Yes
      |
      v
PASS for this exact target + fixture
~~~

Đây là chuỗi quyết định, không phải khẳng định chỉ có một nguyên nhân. Một lỗi ở layer cao có thể che một lỗi khác, nên sau khi sửa cần chạy lại toàn suite.
## 22. Lab 1 — Test một script POSIX sh trên nhiều interpreter

**Mục tiêu:** Tạo hai file mới trong thư mục lab riêng, rồi thực hiện chính behavioral contract dưới những shells đã được cài: `/bin/sh`, Bash và dash/ash (nếu có). Không chạy command phá hoại, không sửa quyền hệ thống.

### 22.1. Script đối tượng được test

Tạo `portable-label.sh` trong thư mục lab do bạn sở hữu:
~~~sh
#!/bin/sh

if [ "$#" -ne 2 ] || [ "$1" != show ]; then
    printf 'usage: show TEXT\n' >&2
    exit 2
fi

printf 'label=[%s]\n' "$2"
~~~

Lệnh `printf` có format cố định; input là một string argument. Không dùng Bash `[[ ]]`, arrays hay `eval`.

### 22.2. Chạy từ một CWD khác với directory script

Giả sử file nằm trong `/approved/lab/portable-label.sh`. Khi gọi từ CWD khác:
~~~sh
# Thay path minh họa bằng absolute path thật của file lab:
# sh /approved/lab/portable-label.sh show 'A B'
~~~

Kết quả phải là:
~~~text
label=[A B]
~~~

Nếu script phụ thuộc không chủ ý vào `./` tương đối, test từ CWD khác sẽ phơi bày. Bài lab hiện tại không đọc path nào nên output phải không phụ thuộc CWD.

### 22.3. Matrix thủ công

| Shell có sẵn | Syntax test | Behavior test |
|---|---|---|
| `sh` | `sh -n portable-label.sh` | `sh portable-label.sh show 'A B'` |
| `bash` | `bash -n portable-label.sh` | `bash portable-label.sh show 'A B'` |
| `dash` | `dash -n portable-label.sh` | `dash portable-label.sh show 'A B'` |
| `ash` | Chỉ nếu executable ash có trên host | Chỉ nếu được hỗ trợ/cài hợp lệ |

**Không gán PASS cho hàng thiếu interpreter.** Ghi SKIP với lý do chưa có target trong test environment; nếu target là bắt buộc, đây là thiếu sót cần xử lý trước release.

### 22.4. Test input biên

~~~sh
sh ./portable-label.sh show ''
sh ./portable-label.sh show 'hai tu'
sh ./portable-label.sh show 'a; $(printf LITERAL)'
sh ./portable-label.sh bad anything
~~~

Trong lần thứ ba, `$(...)` nằm trong **single quotes** của caller, nên chỉ là text. Không có second command. Kỳ vọng:
~~~text
label=[]
label=[hai tu]
label=[a; $(printf LITERAL)]
usage: show TEXT
~~~

Lần invalid in stderr và exit 2. Để tự động hóa, assert từng channel/status theo mẫu ở mục 15 thay vì nhìn mắt.

### 22.5. Một phép thử negative an toàn

Thay trong **bản sao của fixture** lệnh so sánh bằng cú pháp Bash-only:
~~~bash
[[ "$1" == show ]]
~~~

Quan sát `bash -n` có thể chấp nhận, còn `dash -n` tùy cách parser coi `[[ ... ]]` là một tên command mà có thể *parse thành công* nhưng khi chạy báo không tìm thấy. Chính điều này chứng minh **parse-only không đủ phát hiện mọi Bashism**. Không sửa script POSIX gốc chỉ để tạo test; dùng file fixture riêng có tên rõ.

## 23. Lab 2 — Test exit status và hai output streams

**Mục tiêu:** Không để CI báo PASS giả vì một command `printf` ở cuối che failure của command trước. Test file fixture chỉ in markers, không đọc dữ liệu thật.

### 23.1. Script mẫu

Tạo file `report-status.sh`:
~~~sh
#!/bin/sh
case "${1-}" in
    ok)
        printf 'RESULT:OK\n'
        exit 0
        ;;
    invalid)
        printf 'ERROR:invalid mode\n' >&2
        exit 2
        ;;
    *)
        printf 'ERROR:missing or unknown\n' >&2
        exit 3
        ;;
esac
~~~

### 23.2. Shell harness tự kiểm tra

~~~sh
#!/bin/sh
set -u
scratch=$(mktemp -d) || exit 1

cleanup() {
    rm -f "$scratch/out" "$scratch/err"
    rmdir "$scratch"
}
trap cleanup 0

sh ./report-status.sh invalid >"$scratch/out" 2>"$scratch/err"
status=$?

if [ "$status" -ne 2 ]; then
    printf 'FAIL: expected 2, got %s\n' "$status" >&2
    exit 1
fi

if [ -s "$scratch/out" ]; then
    printf 'FAIL: stdout not empty\n' >&2
    exit 1
fi

if ! grep -F 'ERROR:invalid mode' "$scratch/err" >/dev/null 2>&1; then
    printf 'FAIL: missing stderr diagnostic\n' >&2
    exit 1
fi

printf 'PASS: invalid-mode contract\n'
~~~

Không bật `set -e` ở nơi cố ý chạy command trả 2 rồi ghi `$?`. Mọi file được harness tạo trong `scratch`; `mktemp -d` là một phụ thuộc test phải được xác nhận. Với toolchain có `grep -F`, assert thông báo theo nội dung; với exact stderr bytes, dùng `cmp`.

### 23.3. Các trường hợp thêm vào suite

| Action | stdout | stderr | Status |
|---|---|---|---|
| `ok` | `RESULT:OK` + LF | Empty | 0 |
| `invalid` | Empty | `ERROR:invalid mode` + LF | 2 |
| Không argument | Empty | `ERROR:missing or unknown` + LF | 3 |
| `other` | Empty | `ERROR:missing or unknown` + LF | 3 |

Không assert một “success keyword” khi command trả nonzero. Cũng không trộn stdout/stderr bằng `2>&1` trước khi test bởi sẽ mất khả năng kiểm tra từng stream.

### 23.4. Điều gì có thể khác qua shells?

Bài test này dùng `case` và `printf` POSIX nên expected output/states thường giống nhau trên targets tuân thủ contract. Nhưng sự hiện diện của `mktemp`, `grep`, file permissions hoặc `/bin/sh` path là điều kiện của môi trường test, không phải của source grammar.
## 24. Lab 3 — Kiểm tra PowerShell có cùng hành vi trên các OS

**Mục tiêu:** Thiết kế một test không dùng các tùy chọn native process chỉ tồn tại trên Windows, truyền string có spaces/semicolon làm dữ liệu và kiểm tra output tường minh. Chạy trong PowerShell 5.1/7 **nếu mục tiêu tương ứng được hỗ trợ và có sẵn**.

### 24.1. File Show-Label.ps1

Tạo file mới trong thư mục lab:
~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$Text
)
Write-Output ('label=[' + $Text + ']')
~~~

PowerShell dùng typed parameters; `;` trong chuỗi argument **không tự trở thành command** khi giá trị truyền vào script là data. Tránh `Invoke-Expression` hoặc biến input thành script block.

### 24.2. File test-show-label.ps1

~~~powershell
$ErrorActionPreference = 'Stop'
$scriptPath = Join-Path $PSScriptRoot 'Show-Label.ps1'

$inputs = @(
    'hello'
    'hai tu'
    'a; Write-Output NOT_EXECUTED'
    '$(Write-Output LITERAL)'
)

foreach ($value in $inputs) {
    $actual = & $scriptPath -Text $value
    $expected = 'label=[' + $value + ']'

    if ($actual -cne $expected) {
        throw ('Output mismatch: ' + $value)
    }
}

Write-Output ('PASS: PowerShell ' + $PSVersionTable.PSVersion)
~~~

`$PSScriptRoot` trỏ tới directory của **test script file**, giúp không phụ thuộc CWD khi chạy test. Khi chạy logic tương tác hoặc text được source/injected chứ không từ file, `$PSScriptRoot` có thể khác hoặc empty; đây là lý do phải test đúng invocation thực.

### 24.3. Chạy đúng phiên bản dự kiến

~~~powershell
# PowerShell 7+ khi pwsh được cài:
pwsh -NoProfile -File ./test-show-label.ps1

# Chỉ trên Windows với Windows PowerShell 5.1 nếu được hỗ trợ:
# powershell.exe -NoProfile -File .\test-show-label.ps1
~~~

Không giả định `powershell.exe` có trên Linux/macOS hoặc `pwsh` có trên mọi Windows. Một job PowerShell 5.1 và một job PowerShell 7 có thể dùng **cùng test file** nhưng vẫn là hai targets phải báo riêng.

### 24.4. CWD và execution policy vẫn là các yếu tố riêng

Nếu test fail do `ExecutionPolicy`, quyền file hoặc host configuration, phân loại theo security/launcher, không tự đổi policy toàn máy để pass. Nếu code dùng `Get-Location` hoặc `[Environment]::CurrentDirectory`, thêm test ở hai CWD và provider paths có ý nghĩa.

### 24.5. Test stdout của native CLI khác output cmdlet

Nếu `Show-Label.ps1` sau này gọi `git`, test command exit bằng `$LASTEXITCODE` ngay sau lời gọi, không chỉ đọc `$?` hoặc coi `Write-Output` là tương đương stdout bytes của native application.

## 25. Lab 4 — Python harness chạy script ở một CWD thử nghiệm

**Mục tiêu:** Kiểm tra behavior của cùng script POSIX dưới một interpreter được chỉ định và CWD ngẫu nhiên, đo status/streams/bytes bằng Python thay vì các phép command substitution shell.

### 25.1. Python 3 test driver

~~~python
import pathlib
import subprocess
import tempfile

# Chỉ dùng file script đã review, test driver ở cùng thư mục với script.
script = pathlib.Path(__file__).resolve().parent / "portable-label.sh"
assert script.is_file(), "Missing owned test fixture"

with tempfile.TemporaryDirectory(prefix="matrix-cwd-") as root:
    result = subprocess.run(
        ["/bin/sh", str(script), "show", "A B; *.txt"],
        cwd=root,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=5,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout == b"label=[A B; *.txt]\n"
    assert result.stderr == b""

print("PASS: CWD and exact output bytes")
~~~

Ở Windows native không có `/bin/sh` theo mặc định; test này **chỉ thuộc Unix-like target có `/bin/sh`**. Python `TemporaryDirectory` dọn thư mục do chính test tạo. `shell=False` giúp dữ liệu `A B; *.txt` là một argument, không qua shell parser trung gian.

### 25.2. Test phải biết mình đo gì

- `result.returncode`: numeric process status của child (với cách OS/runtime đại diện termination).
- `result.stdout`: bytes đúng, newline included.
- `result.stderr`: bytes diagnostics.
- `cwd=root`: process con bắt đầu từ root test, không làm đổi CWD Python parent.
- `script`: absolute path của file subject, không tự được tìm dựa vào child CWD.
- `timeout=5`: deadline cho process call, không chứng minh child chưa tạo side effects trước deadline.

### 25.3. Mở rộng matrix bằng parameterized interpreter

Khi CI kiểm soát được danh sách shell paths:
~~~python
interpreters = ["/bin/sh"]  # Bổ sung path đã được xác minh trong CI
for exe in interpreters:
    # Gọi subprocess.run([exe, str(script), "show", value], ...)
    # Assert byte-level contract và report exe/version/OS.
    pass
~~~

Đây là **pseudocode mở rộng**, không tự “discover” mọi shell ngẫu nhiên trong PATH rồi tuyên bố full coverage. Chỉ dùng interpreters thuộc hợp đồng và đã được cài với version đúng.

### 25.4. Bổ sung negative input

Chạy subject với `["bad", "x"]` phải trả 2, stdout rỗng và stderr đúng `usage`. Đừng gộp negative case vào success assertion; mỗi case phải có expected output/status riêng.

## 26. Case study — CI Linux xanh, macOS đỏ vì utility flag

### 26.1. Hiện tượng

Một script `#!/bin/sh` tạo report bằng command dạng:
~~~sh
date -d 'yesterday' '+%Y-%m-%d'
~~~
Linux GNU toolchain chạy thành công; macOS/BSD `date` có thể từ chối `-d`. Team cho rằng “Bash trên macOS bị lỗi” vì job macOS đang dùng Bash.

### 26.2. Phân loại đúng

Cú pháp shell ở đây hợp lệ cho POSIX-compatible parser. Lỗi nằm trong **external utility interface**, không phải Bash grammar. Đổi interpreter `bash` thành `sh` sẽ không tự thêm option GNU vào BSD `date`.

### 26.3. Điều tra có bằng chứng

| Trường | Linux job | macOS job |
|---|---|---|
| Shell grammar | `sh` | `sh` hoặc Bash theo runner |
| Command được gọi | `date` | `date` |
| Utility implementation | GNU-style | BSD-style |
| Input | Tương đương | Tương đương |
| Behavior | Hỗ trợ `-d` | Không bảo đảm hỗ trợ `-d` |
| Root cause | — | Phụ thuộc utility extension ngoài hợp đồng |

Đây là **mô hình minh họa**, không phải một bản đo từ CI thật. Bản điều tra phải ghi executable path/version và exact stderr/status trên runner.

### 26.4. Các hướng sửa có chủ đích

**Chọn một trong ba:**
1. Thay tác vụ tính ngày bằng API chuẩn của runtime đa nền tảng mà sản phẩm đã phụ thuộc (Python/Java/Node/PowerShell), với timezone/calendar contract rõ.
2. Dùng POSIX-compatible command behavior nếu đủ cho use case thực, tránh GNU-only date parsing.
3. Công bố yêu cầu GNU date và cài/bundle đúng utility đã duyệt trên mọi target, ghi rõ executable path.

Không đặt một alias `date` ngẫu nhiên vào CI để che lỗi mà không cập nhật contract.

### 26.5. Regression suite

Sau sửa cần test:
- Cùng input và timezone giả lập/cố định trên Linux + macOS.
- Mốc cuối tháng/năm, leap day và daylight-saving time nếu liên quan nghiệp vụ.
- Exit status khi thiếu timezone hoặc format sai.
- Chạy trong đúng runner/container identity và PATH.
- Đảm bảo output không phụ thuộc locale ngoài dự kiến.

**Bài học:** Khác biệt shell chỉ là một lớp; test matrix phải đo **toàn chuỗi thực thi** từ launcher đến utility, filesystem, locale và app.










## 27. Những lỗi thường gặp trong matrix và cách chẩn đoán

### 27.1. “Bash -n pass nên script portable”

`bash -n` chỉ parse theo Bash hiện tại. **Hành động:** Chạy parser và behavioral tests với `sh`/dash/ash và toolchain/OS đích; không suy POSIX từ Bash success.

### 27.2. “sh -n pass nhưng [[ ]] hỏng lúc chạy”

Một số shell có thể parse `[[ ... ]]` như simple-command word nhưng không có executable/builtin tên ấy. **Hành động:** Test runtime và lint target shell; dùng `[ ... ]` hoặc `case` trong POSIX script.

### 27.3. “/bin/sh trên máy tôi là Bash nên mọi hệ đều chạy”

`/bin/sh` có thể trỏ tới dash/ash/implementation khác. **Hành động:** Công bố POSIX contract hoặc đổi rõ Bash shebang, rồi test cả minimum supported version.

### 27.4. “Bash 3 và Bash 5 có cùng features”

Không; associative arrays có yêu cầu version, vài options/version semantics cũng khác. **Hành động:** Test features trên bản thấp nhất cam kết hỗ trợ, không chỉ bản mới nhất.

### 27.5. “macOS chạy Bash nhưng GNU sed -i vẫn fail”

Shell grammar và external utility flags là hai lớp khác. **Hành động:** Test sed variant/flags hoặc pin GNU utility, không chỉ đổi shebang.

### 27.6. “Alpine báo bash: not found”

Minimal Alpine images thường có ash nhưng chưa chắc có Bash. **Hành động:** Chọn POSIX shell nếu đủ, hoặc bundle Bash version đúng trong image đã duyệt.

### 27.7. “CI job chạy script qua sh dù shebang là Bash”

Runner/script invocation có thể override shebang. **Hành động:** Kiểm tra `shell` step, lệnh thực thi và interpreter path; đừng chỉ nhìn dòng đầu file.

### 27.8. “$SHELL=bash nên lệnh chắc do Bash parse”

`$SHELL` thường là login shell preference, không chứng minh interpreter của script. **Hành động:** Xem launcher và test bằng shell executable tường minh.

### 27.9. “PowerShell 5.1 pass, PowerShell 7 fail vì encoding”

Version defaults/native CLI handling có thể khác. **Hành động:** Chọn encoding explicit, so bytes trong fixture, ghi runtime version.

### 27.10. “PowerShell script có thể chạy từ CMD bằng cách đổi .sh thành .ps1”

PowerShell và POSIX là hai ngôn ngữ shell khác nhau. **Hành động:** Viết/test script PowerShell với typed parameters và APIs đúng phiên bản.

### 27.11. “Linux container test chứng minh Windows support”

Container Linux không mô phỏng Windows native ACL/path/process behavior. **Hành động:** Dùng Windows runner/VM cho Windows native tests.

### 27.12. “WSL test PASS nghĩa Git Bash PASS”

WSL, Git Bash/MSYS2 có path conversion, utilities và process interop khác nhau. **Hành động:** Tách các môi trường nếu hợp đồng cần cả hai.

### 27.13. “Script fail vì shell trên CI dùng CRLF”

CRLF/BOM có thể ảnh hưởng shebang/parse. **Hành động:** Kiểm tra bytes/line endings của file, không chỉ sửa chmod.

### 27.14. “Tên file có spaces làm test fail ngẫu nhiên”

Unquoted variables gây word splitting hoặc globbing. **Hành động:** Test data với spaces, quote `"$var"` và `"$@"` trong POSIX; arrays trong Bash.

### 27.15. “Tên file bắt đầu '-' bị coi là option”

Đây là option injection/utility interface issue, không phải shell parser bug. **Hành động:** Dùng `--` nếu tool hỗ trợ hoặc path prefix phù hợp; test exact executable.

### 27.16. “Unicode test pass với ASCII nhưng fail tiếng Việt”

Locale, encoding và byte/character distinction khác nhau. **Hành động:** Đặt encoding rõ, test Unicode thật và định nghĩa đơn vị độ dài mong đợi.

### 27.17. “sort output khác nhau ở Linux và macOS”

Collation/locale có thể khác. **Hành động:** Ghi `LC_COLLATE`/`LC_ALL`, kiểm tra locale có thật và specification của output.

### 27.18. “C.UTF-8 không có trong minimal image”

Locale không phải luôn được cài. **Hành động:** Chọn locale chung đã xác minh hoặc bundle locale data cần thiết, không tự xem missing locale là PASS.

### 27.19. “Script chạy từ terminal nhưng không tìm thấy config trong CI”

CWD khác. **Hành động:** Instrument CWD **trong child** và resolve file path; dùng explicit config path hoặc đặt working directory của runner.

### 27.20. “Có file nhưng test vẫn báo Permission denied”

Identity, directory search permission, ACL hoặc mount policy khác. **Hành động:** Chạy test dưới user dự kiến, quan sát error code thật và quyền theo toàn path, không `chmod 777`.

### 27.21. “Job PASS dù command đầu pipeline trả nonzero”

POSIX pipeline status thường phản ánh command cuối. **Hành động:** Test failure trong từng bước hoặc dùng Bash `pipefail` khi hợp đồng yêu cầu; không giả mọi shell có option này.

### 27.22. “set -e đã bật mà script không dừng”

`-e` có exceptions khi chạy trong conditional contexts, pipelines hoặc functions. **Hành động:** Assert các failure paths, dùng explicit status guards ở bước quan trọng.

### 27.23. “Harness assert output bằng command substitution bị hụt newline”

`$(cmd)` thường bỏ trailing newlines. **Hành động:** Capture vào file và dùng `cmp`/byte API khi contract yêu cầu exact bytes.

### 27.24. “stderr có warning nhưng exit 0, test đánh FAIL”

Không phải mọi stderr output là failure. **Hành động:** Xác định contract warning/failure rõ; assert exit status và nội dung diagnostics đúng.

### 27.25. “Một lệnh printf ở cuối biến test fail thành PASS”

Exit status của `printf` thành công che status của command trước. **Hành động:** Lưu `$?` ngay hoặc đặt test trong `if`, propagate failure status lên CI.

### 27.26. “Harness báo PASS nhưng vẫn có file ngoài test root”

Test chỉ kiểm tra stdout/status mà không assert side effects. **Hành động:** Kiểm tra file outputs đúng nơi, permission và absence of unexpected artifacts.

### 27.27. “Hai jobs song song ghi cùng /tmp/report.txt”

Fixtures có tên cố định tạo race/contamination. **Hành động:** Mỗi job có test root unique và cleanup scope, không dùng path cố định toàn host.

### 27.28. “Test chạy root nên không phát hiện permission bug”

Privileged test identity che EACCES của production. **Hành động:** Chạy bằng unprivileged account giống target trong môi trường test được phép.

### 27.29. “Pester unit test pass nhưng pwsh -File fail”

Unit test không đi qua launcher/shebang/process exit semantics. **Hành động:** Thêm integration test gọi script như production, kiểm tra `$LASTEXITCODE` hoặc process exit code.

### 27.30. “PowerShell native command khác PowerShell cmdlet”

Cmdlets xuất objects; native executables dùng streams/argv. **Hành động:** Tách assertions, kiểm tra behavior/version-specific argument passing.

### 27.31. “Node spawn shell:true được xem giống shell:false”

`shell:true` có thêm parser boundary. **Hành động:** Dùng `shell:false` + args riêng nếu không cần shell source, test dữ liệu metacharacters làm text.

### 27.32. “Java ProcessBuilder dùng sh -c nên quoting khác dự kiến”

Programmer đã tự gọi shell. **Hành động:** Khi chỉ cần executable, dùng `ProcessBuilder(List<String>)` và kiểm tra args; nếu cần shell, test nguồn script cố định.

### 27.33. “Test bị treo khi child xuất nhiều stderr”

Parent không drain pipe có thể gây deadlock. **Hành động:** Đọc cả streams, đặt timeout/output quota và xử lý cancellation/cleanup.

### 27.34. “CI báo timeout không rõ do script hay runner”

Có thể là test timeout, job timeout hoặc infrastructure loss. **Hành động:** Ghi failure category riêng, deadline, child status và runner log đã lọc.

### 27.35. “Kết quả test thay đổi khi chạy cùng giờ khác”

Locale, TZ, clock/network hoặc random state chưa được cố định. **Hành động:** Dùng deterministic fixtures, fake clock/UTC khi cần và phân biệt thử nghiệm theo timezone nghiệp vụ.

### 27.36. “Image :latest hôm qua PASS, hôm nay FAIL”

Image tag mutable làm toolchain thay đổi. **Hành động:** Pin digest/version, lưu environment provenance và theo dõi cập nhật có chủ đích.

### 27.37. “Test trên CI chỉ dùng Bash mới nhất”

Có thể bỏ sót minimum supported version. **Hành động:** Thêm boundary-version job bắt buộc; không dựa vào version của laptop dev.

### 27.38. “Một matrix entry SKIP nhưng dashboard vẫn xanh”

SKIP có thể che target support bắt buộc chưa được test. **Hành động:** Phân biệt optional skip và missing required target; release gate phải fail/incomplete khi thiếu target bắt buộc.

### 27.39. “Sau khi sửa sed, toàn bộ suite không chạy lại”

Fix toolchain có thể ảnh hưởng locale, output hoặc file updates. **Hành động:** Chạy lại contract suite cho mọi target bị ảnh hưởng, thêm regression fixture đúng lỗi đã gặp.

### 27.40. “CI log in mọi biến môi trường để tái hiện”

Raw environment có thể chứa credentials và PII. **Hành động:** Log allowlist metadata (OS, shell/tool versions, cwd đã lọc, locale, status), không dump secrets.

### 27.41. “Một test bị fail chỉ trên file có newline trong tên”

Shell text iteration dựa dòng không thể biểu diễn mọi Unix filenames an toàn. **Hành động:** Dùng filesystem APIs/byte-safe interface theo contract; nếu không hỗ trợ newline filenames, công bố giới hạn.

### 27.42. “Fixture xóa file người khác khi cleanup”

Cleanup path được tạo từ biến chưa kiểm chứng hoặc glob quá rộng. **Hành động:** Chỉ xóa file test sở hữu trong unique temp root đã xác minh, tránh `rm -rf` trên path ghép tùy ý.

### 27.43. “Windows Powershell 5.1 Test code dùng biến $IsWindows”

`$IsWindows` không có cùng hỗ trợ ở mọi phiên bản. **Hành động:** Test host detection theo runtime, không giả script chạy được trên 5.1 chỉ vì chạy được trên 7.

### 27.44. “Áp LC_ALL=C cho bài test xử lý tiếng Việt”

`C` locale có thể khiến Unicode behavior không đúng yêu cầu nghiệp vụ. **Hành động:** Tách byte-oriented tests khỏi Unicode-aware tests, dùng locale/thư viện đã công bố.

### 27.45. “Test chạy từ project root nhưng production chạy nơi khác”

Path relative được ngầm dựa root. **Hành động:** Test từ CWD khác hoặc cung cấp CWD tường minh theo production launcher.

### 27.46. “Script pass trên x86_64 nhưng không trên arm64”

Compiled tools và native dependencies có thể không hỗ trợ architecture; cả paths và tool resolution có thể khác. **Hành động:** Nếu hỗ trợ đa kiến trúc, thêm arch vào matrix, không chỉ OS/shell.

### 27.47. “File script chạy bằng sh file nhưng ./file báo bad interpreter”

Shebang bytes, path interpreter hoặc execute permission khác hai kiểu invocation. **Hành động:** Test launch path, LF/BOM và quyền execute riêng với syntax.

### 27.48. “Một job fail do runner không kết nối mạng nên bị quy là shell bug”

Lỗi hạ tầng không phản ánh product logic. **Hành động:** Ghi INFRA ERROR, xét rerun có kiểm soát; không tự đổi expected output để làm pass.

### 27.49. “Bật profile người dùng để test pass”

Profile có thể che dependency, thay PATH, alias/functions hoặc credentials. **Hành động:** Cấu hình environment tối thiểu; nếu profile là contract, test riêng và công bố phụ thuộc.

### 27.50. “Mọi output stderr đều được gộp vào stdout vì tiện log”

Mất khả năng xác nhận protocol streams, thứ tự và error contract. **Hành động:** Capture riêng khi test, chỉ gộp có chủ đích nếu specification cho phép.

## 28. Câu hỏi tự kiểm tra

1. Thế nào là hợp đồng tương thích của một shell script?
2. Vì sao không thể tuyên bố “chạy trên mọi máy” chỉ từ một CI PASS?
3. `bash -n` chứng minh điều gì và không chứng minh điều gì?
4. Một script `#!/bin/sh` được gọi bằng `bash script.sh` đang được parse bởi shell nào?
5. Vì sao shebang Bash không cứu được script khi caller gọi `sh file`?
6. `$SHELL` có xác định interpreter đang chạy script không?
7. Nên chọn những chiều nào trong compatibility matrix?
8. Vì sao phải kiểm thử minimum supported version?
9. Cần test những gì ngoài parser syntax?
10. POSIX `[ ... ]` và Bash `[[ ... ]]` có cùng hợp đồng không?
11. POSIX arithmetic expansion `$((...))` khác Bash `((...))` ra sao?
12. Bash associative arrays cần phiên bản nào trở lên?
13. `source` có thể dùng như cú pháp POSIX sh portable không?
14. Vì sao `set -o pipefail` không được giả định trên mọi `/bin/sh` cũ?
15. Có thể chạy Bash-specific features mà vẫn công bố portable không?
16. Vì sao `grep -P` và `sed -i` có thể làm script fail khi chuyển OS?
17. `date -d` thuộc parser shell hay external utility?
18. Trong test, tại sao `printf` thường thích hợp hơn `echo -e`?
19. Dòng lệnh `false | true` có status nào theo POSIX shell cơ sở?
20. Nếu bật `set -e`, có cần explicit test failure paths không?
21. Vì sao command substitution gây lỗi khi kiểm tra trailing newline?
22. Khi muốn so output byte-exact, nên dùng phương pháp nào?
23. stderr nonempty luôn đồng nghĩa command failed không?
24. Vì sao phải đo exit code ngay sau lệnh cần kiểm tra?
25. `sh script.sh` khác `./script.sh` về quyền và interpreter thế nào?
26. Vì sao script đọc `./input.csv` có thể fail chỉ vì CI CWD khác?
27. `$PWD` có phải bằng chứng authoritative OS CWD không?
28. Windows native và WSL có thể được coi là một target không?
29. Git Bash có giống Linux userland trong mọi vấn đề path không?
30. Linux Docker container có chứng minh macOS/Windows kernel behavior không?
31. Cần làm gì với tên file có spaces, dấu nháy, dấu `;` hoặc đầu dấu `-`?
32. Vì sao test trong root/admin account có thể che permission bug?
33. `LC_ALL=C` có luôn thích hợp với tiếng Việt Unicode không?
34. Locale nào ảnh hưởng đến `sort` và cách so sánh text?
35. Vì sao CRLF hoặc BOM có thể khiến shebang fail?
36. Hai phiên bản PowerShell 5.1 và 7 có cùng encoding/native process behavior không?
37. Pipeline PowerShell cmdlets khác POSIX text pipeline thế nào?
38. Trong PowerShell, `$LASTEXITCODE` khác `$?` ra sao?
39. Pester có thay thế được test gọi `pwsh -File` không?
40. Python `subprocess.run(...,shell=False)` + list argv giúp tránh lỗi gì?
41. Node `spawn(...,{shell:false})` khác `exec(command)` thế nào?
42. Java `ProcessBuilder(List<String>)` có tự tạo shell không?
43. Vì sao vẫn cần test caller API khi script đã được unit test?
44. Tại sao không nên giữ PID từ log cũ rồi kill để dọn test?
45. `mktemp -d` giúp gì, và có phải POSIX utility guaranteed trên mọi hệ không?
46. Tại sao stdout/stderr pipes phải được drain?
47. PASS, FAIL, SKIP và INFRA ERROR khác nhau thế nào?
48. Vì sao chạy tất cả targets mỗi commit có thể không cần thiết?
49. CI matrix nên lưu những thông tin provenance nào?
50. Một test Bash 3 từ chối feature Bash 4 đúng như thiết kế thì là PASS hay FAIL?
51. Một image tag `latest` có thích hợp để khẳng định reproducibility không?
52. Vì sao test output file còn phải kiểm tra side effects?
53. Tại sao cần thử CWD khác với script directory?
54. Thế nào là “negative test có expected status”?
55. Những yếu tố nào nên được giữ nguyên trong một phép A/B xác định nguyên nhân?
56. ShellCheck có thể chứng minh flags của GNU/BSD utility được hỗ trợ trên mọi OS không?
57. Vì sao CI output “test done” không chứng minh các tests trước đó thành công?
58. Khi target locale không tồn tại trong runner, có nên đánh PASS không?
59. Khi nào nên dùng Bash hay PowerShell thay vì ép code sang POSIX sh?
60. Để tuyên bố một script đã được kiểm thử di động, cần ghi báo cáo những gì?

## 29. Đáp án và giải thích ngắn

1. Tập OS, shell/interpreter version, utilities, input/output/status/permission/locale và những behavior được cam kết.
2. Một CI job chỉ đo một environment và tập cases hữu hạn; không thể chứng minh những targets chưa chạy.
3. Parse syntax bằng Bash phiên bản được gọi; không chạy logic, xác minh utility flags hay chứng minh POSIX behavior.
4. Bash. Caller đã chọn interpreter, shebang không chọn lại parser.
5. `sh` đã được caller gọi tường minh; nội dung có Bashisms có thể hỏng dưới dash/ash.
6. Không; thường là login shell preference, không nhất thiết interpreter của script/job.
7. OS, shell implementation/version, utility variants, architecture, locale, cwd, permissions và launcher.
8. Bản thấp nhất là nơi tính năng mới dễ vắng mặt; test bản mới không đủ chứng minh min-support.
9. Executable resolution, output/exit/status/streams, tool flags, file I/O, locale, permission, timing và side effects.
10. Không; `[[...]]` là Bash/ksh-style extension, không thuộc POSIX sh cơ sở.
11. `$((...))` là POSIX arithmetic expansion; `((...))` dùng như command là Bash/ksh-style extension.
12. Bash 4+ cho `declare -A` associative arrays.
13. Không; POSIX sh có dot special builtin `.`, còn `source` là extension.
14. Vì `pipefail` không luôn thuộc tập hỗ trợ của các POSIX sh implementations/standards cũ; phải chọn feature set rõ.
15. Có, **portable trong phạm vi targets có Bash/version yêu cầu**; không được đồng nghĩa portable POSIX.
16. Options có thể là GNU/implementation extensions; BSD/BusyBox variants không nhất thiết có cùng.
17. External utility `date`; parser shell chỉ chuyển command name/arguments.
18. `printf` có format/escape semantics rõ hơn, tránh khác biệt `echo` với `-n` và backslashes.
19. Thường 0 vì `true` là command cuối, trừ thay đổi semantics có chủ đích như `pipefail`.
20. Có. `set -e` có exceptions/behavior theo context, không thay explicit guards và regression tests.
21. Command substitution loại các trailing newline, có thể khiến output khác bytes bị coi giống nhau.
22. Capture raw stdout/stderr vào files hoặc byte arrays, dùng `cmp`/runtime byte-level equality.
23. Không; một số tools ghi progress/warnings vào stderr nhưng exit 0, tùy contract.
24. Bởi `$?` cập nhật sau mỗi command; chạy command khác trước sẽ làm mất status cần đo.
25. `sh file` dùng interpreter caller chỉ định và thường chỉ cần file readable; `./file` dùng OS shebang/cơ chế execute và execute permissions.
26. Relative paths được resolve từ CWD của process, không mặc định từ script directory.
27. Không; nó có thể logical, stale hoặc do environment bị ghi đè; cần đối chiếu OS CWD.
28. Không; WSL dùng Linux userland/process semantics, Windows native dùng Windows APIs/ACL/paths.
29. Không; Git Bash/MSYS2 có conversion/toolchain/runtime riêng, nhất là khi gọi Windows executables.
30. Không; Linux container không mô phỏng kernel/filesystem behavior riêng của Windows/macOS.
31. Chọn fixture theo target, quote và truyền argv riêng; option-leading paths cần xử lý theo contract command.
32. Quyền root/admin có thể mở file mà service unprivileged không được phép; false PASS.
33. Không; `C` locale thích hợp một số byte-oriented tests nhưng có thể không đúng Unicode requirements.
34. `LC_COLLATE`, và `LC_ALL` override categories; một số utilities còn dùng `LC_CTYPE`.
35. CR cuối shebang hoặc BOM trước `#!` có thể khiến OS không nhận đúng interpreter path.
36. Không bảo đảm; mặc định encoding, runtime .NET, xử lý native arguments và modules có thể khác.
37. PowerShell cmdlet pipeline mang objects/properties; POSIX pipeline thường mang byte/text streams.
38. `$LASTEXITCODE` là numeric native process code gần nhất; `$?` là Boolean success của statement theo PowerShell context.
39. Không; unit tests có thể bypass process-level invocation và native exit behavior.
40. Giữ executable và từng argument tách biệt, không cần shell parse dữ liệu; vẫn phải validate tool/options.
41. `spawn` với `shell:false` truyền argv trực tiếp; `exec` dùng command string qua shell, có output buffering.
42. Không; chỉ khi developer chỉ định shell executable như `sh -c` mới có shell parser.
43. Caller có CWD/PATH/env/args/timeout/process streams riêng, có thể là nguồn lỗi khác.
44. PID có thể tái sử dụng; chỉ quản lý child test qua process handles hiện còn hợp lệ.
45. Tạo unique temporary directory an toàn khi tool hỗ trợ; `mktemp -d` rất phổ biến nhưng không bảo đảm mọi POSIX environment cơ sở.
46. Pipe buffers hữu hạn; không đọc có thể khiến child block khi ghi và parent wait vô hạn.
47. PASS đạt contract; FAIL không đạt; SKIP có precondition/target thiếu hợp lệ; INFRA ERROR không chạy được do hạ tầng.
48. Chi phí lớn; chọn required matrix per commit, broad matrix theo lịch/risk, release gate theo hợp đồng.
49. OS/release/digest, architecture, shell path/version, utility versions, locale, CWD/identity đã lọc, source revision và test result.
50. PASS nếu **expected rejection** được assert rõ theo contract, không phải exception bị nuốt.
51. Không; mutable tags có thể trỏ tới image khác. Pin version/digest và ghi provenance.
52. Output đúng không bảo đảm script không ghi file nhầm, đổi permissions hoặc để lại background process.
53. Phát hiện giả định sai rằng CWD luôn là project root/script directory; kiểm tra hợp đồng relative path.
54. Input cố tình sai, nhưng expected status/stderr/absence of side effects được assert chính xác.
55. Giữ source, input, executable/OS hoặc các yếu tố khác ổn định; đổi một trục được kiểm soát.
56. Không; static shell analysis không kiểm tra đầy đủ toolchain flags/semantics của hệ đích.
57. Lệnh echo/printf cuối có thể trả 0 và che lỗi trước đó nếu CI chỉ nhìn status cuối.
58. Không. SKIP có lý do hoặc fail setup nếu target locale bắt buộc; không báo PASS không có phép đo.
59. Khi features phức tạp cần thiết và các targets đã cung cấp version phù hợp; code rõ hơn và dễ kiểm thử hơn.
60. Ghi supported/unsupported targets, interpreter/tool versions, launcher, environment/locale, fixtures, assertions, PASS/FAIL/SKIP/infra metadata và giới hạn kiểm chứng.

### 29.1. Cách dùng đáp án để tự đánh giá

Mỗi câu trả lời tốt cần chỉ ra **điều kiện để kết luận đúng**. Ví dụ “script portable vì đã dùng `#!/bin/sh`” là chưa đủ: còn phải chứng minh không có Bashisms, không phụ thuộc GNU-only flags, và đã chạy behavior tests trên targets cam kết. Tương tự, việc một test “PASS” mà không ghi OS/runtime/fixture/exit status không phải bằng chứng có thể tái hiện.

### 29.2. Bài tập nâng cao

Thiết kế thêm một ca test **không destructive** để tái hiện một lỗi đã thấy trong môi trường test của bạn. Viết:
- Giả thuyết về nguyên nhân.
- Target A và B, chỉ một trục thay đổi.
- Fixture độc lập, không chứa secrets.
- Assertions về exit/stdout/stderr và side effects.
- Test setup/cleanup, SKIP conditions.
- Expected behavior và cách xác minh theo version.

Không cần tạo một exploit hoặc chạy lệnh với quyền admin để chứng minh lỗi quoting/portable grammar.

## 30. Checklist và mẫu báo cáo trước release

### 30.1. Checklist quyết định có thể phát hành

| Câu hỏi | Tiêu chí hoàn thành |
|---|---|
| **Hợp đồng tương thích đã công bố?** | Có danh sách OS, shell versions, utility features, unsupported targets. |
| **Từng target có runner thực?** | Bản ghi image/VM/OS version, không lấy kết quả máy dev thay thế. |
| **Minimum version được test?** | Có job cho phiên bản thấp nhất bắt buộc. |
| **Shebang và caller thống nhất?** | CI invocation thực dùng đúng interpreter; không bị `sh file` override Bash. |
| **Có parser tests?** | `sh -n`/`bash -n`/PowerShell parse theo target, với limitations rõ. |
| **Có lint đúng target?** | ShellCheck/PSScriptAnalyzer nếu dùng được pin version; warnings có review. |
| **Có runtime behavior tests?** | Không chỉ parse; có status, stdout/stderr, filesystem effects. |
| **Có negative test?** | Invalid args, missing file, command failure, permission path, timeout. |
| **Có case dữ liệu có spaces?** | Quoting và argv boundaries được test. |
| **Có edge filename?** | Leading dash, dấu nháy, Unicode và newline filenames nếu contract yêu cầu. |
| **Có byte-exact output test?** | Khi cần exact protocol/newline, dùng file/byte arrays thay `$(...)`. |
| **Output streams có tách biệt?** | stdout/stderr được assert riêng theo contract. |
| **Pipeline failure có bị che?** | Kiểm tra status từng bước hoặc declared `pipefail` semantics. |
| **Có phụ thuộc GNU-only utility?** | Đã công bố/pin hoặc thay bằng khả năng portable. |
| **Tool versions có ghi lại?** | Không chỉ tên `sed`/`date` mà cả implementation/version/flags. |
| **CWD có đúng?** | Test từ CWD thật của runner và một CWD khác nếu API cho phép. |
| **PATH có kiểm soát?** | Executable resolution rõ, tránh user profile state không cần. |
| **Permissions đúng user?** | Test unprivileged identity theo deployment, không chỉ root/admin. |
| **OS filesystem khác có được test?** | Unix/Windows paths, case/symlink, mounts theo required targets. |
| **Locale và encoding rõ?** | UTF-8/byte protocol, LC_COLLATE/TZ theo nghiệp vụ; không giả locale sẵn có. |
| **Line endings/shebang hợp lệ?** | LF/CRLF/BOM được xem xét theo target/script launcher. |
| **PowerShell versions đúng?** | Windows PowerShell 5.1 vs PowerShell 7+ tách targets nếu cần. |
| **Có tests qua caller thật?** | Python/Node/Java/CI/cron/service launcher chain được bao phủ khi production dùng. |
| **Có process timeout?** | Không cho test treo vô hạn, phân loại timeout rõ ràng. |
| **Có drain stdout/stderr?** | Parent đọc/redirect đầy đủ và có output caps. |
| **Background jobs được chờ?** | Chờ/reap đúng child, không để job CI PASS sớm. |
| **Test root tách riêng?** | Unique fixture directory, cleanup chỉ đường dẫn sở hữu. |
| **Không đụng dữ liệu production?** | Không có destructive tests trên file/host thật, không nâng quyền bừa bãi. |
| **Secrets được bảo vệ?** | Không log raw environment/argv chứa token; hạn chế artifacts retention. |
| **Không nhầm SKIP và PASS?** | Required target thiếu thì release gate báo incomplete/fail. |
| **Có test rerun khi fix?** | Regression suite chạy lại các targets bị ảnh hưởng. |
| **Có provenance?** | Ghi revision, image digest, OS/arch/shell version, tool versions và fixture version. |
| **Có owner cho các known limitations?** | Tài liệu hóa rủi ro còn lại và người chịu trách nhiệm. |

### 30.2. Mẫu báo cáo matrix

~~~text
Module: shell-and-environment / testing
Commit: <revision đã kiểm tra>
Contract: POSIX sh + listed POSIX utilities
Required targets:
  linux-debian (dash)
  linux-alpine (BusyBox ash)
  macos (system POSIX sh)
Optional target:
  windows-native (not in POSIX scope)

Result matrix:
  [target] syntax   PASS / FAIL / NOT RUN
  [target] behavior PASS / FAIL / NOT RUN
  [target] utility  PASS / FAIL / NOT RUN
  [target] identity PASS / FAIL / NOT RUN

Common data cases:
  empty, whitespace, leading dash, Unicode, invalid input

Observability:
  interpreter path/version, toolchain, CWD, locale,
  status/stdout/stderr, sanitized source revision

Outstanding issues:
  <issue id, exact target, repro command, approved fixture>
Release decision:
  APPROVE only if required coverage and assertions all meet contract.
~~~

Không điền các ô bằng PASS tưởng tượng. Nếu một target chưa chạy, viết `NOT RUN` kèm lý do, đừng để cột trống khiến người đọc lầm tưởng thành công.

### 30.3. Mẫu issue tái hiện lỗi tương thích

~~~text
Title: [macOS][date] unsupported flag in report script
Environment:
  OS & version: actual test runner
  Shell: resolved executable and version
  Utility: resolved date implementation
  Locale/timezone: observed values, sanitized
Minimal fixture:
  input file/data produced only for this test
Expected:
  date from agreed business rule
Actual:
  exact exit status and stderr excerpt
Reproduction:
  approved test command with no secrets
Root-cause hypothesis:
  GNU-specific date option used outside declared toolchain
Remediation:
  eliminate extension or declare/pin utility
Regression:
  Linux and macOS exact behavior assertions
~~~

Một issue tốt phân biệt **quan sát được**, **giả thuyết** và **nguyên nhân đã chứng minh**. Không đưa token hoặc đầy đủ user environment vào issue công khai.

### 30.4. Mô hình quyết định chọn shell cuối cùng

~~~text
Bắt đầu từ business requirement
              |
              v
      Cần Bash/PowerShell features?
        /                \
      Không              Có
       |                 |
       v                 v
   POSIX sh +       Chọn interpreter
   utilities        + minimum version
       |                 |
       +--------+--------+
                |
                v
      Viết behavior contract
                |
                v
     Chọn required target matrix
                |
                v
     Static + runtime + integration
                |
                v
       PASS mọi required target?
          /                \
         No                Yes
         |                  |
         v                  v
   Fix/limit contract    Ghi provenance,
   rồi chạy lại tests    công bố support
~~~

## 31. Tài liệu chuẩn và tham khảo

Đây là những tài liệu nền tảng nên đọc theo **phiên bản cụ thể của toolchain**. Các liên kết giới thiệu API/chuẩn, không có nghĩa mọi runner trong tương lai luôn hỗ trợ cùng options.

- [The Open Group — POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html): quoting, expansion, pipeline, status và redirection.
- [The Open Group — sh](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/sh.html): cách gọi shell utility và semantics.
- [The Open Group — test](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/test.html): `test` và `[ ... ]`.
- [The Open Group — printf](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/printf.html): output formatting và escape rules.
- [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/): Bash grammar/features, options, POSIX mode, jobs, expansion.
- [ShellCheck](https://www.shellcheck.net/): lint Bash/sh với cảnh báo về quoting, portability và best practices.
- [Bats-core](https://bats-core.readthedocs.io/): test framework cho shell scripts, status/output assertions.
- [Microsoft Learn — PowerShell about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing): PowerShell parser và native argument mode.
- [Microsoft Learn — PowerShell about_Automatic_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_automatic_variables): `$?`, `$LASTEXITCODE`, `$PSVersionTable`.
- [Microsoft Learn — PowerShell about_Execution_Policies](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies): điều kiện chạy scripts và giới hạn security.
- [Pester documentation](https://pester.dev/docs/quick-start): test setup và assertions cho PowerShell theo version.
- [Python subprocess documentation](https://docs.python.org/3/library/subprocess.html): argv, `shell=False`, `cwd`, timeout, stdout/stderr.
- [Python tempfile documentation](https://docs.python.org/3/library/tempfile.html): tạo/cleanup fixture directories an toàn.
- [Node.js child_process](https://nodejs.org/api/child_process.html): `spawn`, `spawnSync`, `exec`, process lifecycle.
- [Java ProcessBuilder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ProcessBuilder.html): executable, arguments, working directory, environment và I/O.
- [GNU Coreutils manual](https://www.gnu.org/software/coreutils/manual/coreutils.html): GNU utility extensions, không thay POSIX/BSD/BusyBox docs.
- [Dockerfile WORKDIR](https://docs.docker.com/reference/dockerfile/#workdir): working directory trong image/build/runtime.
- [Docker run reference](https://docs.docker.com/reference/cli/docker/container/run/): mount, isolation, environment, working directory.
- [GitHub Actions workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax): ví dụ về runner, shell, matrix; provider khác có schema riêng.
- [OWASP OS Command Injection Defense](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html): tránh shell source từ dữ liệu ngoài, tách executable và arguments.

**Chú ý:** Hướng dẫn/tùy chọn của CI, image tags và software versions có thể thay đổi. Khi triển khai, hãy kiểm tra tài liệu của **bản đã pin**, không copy trực tiếp pseudoconfig ở bài này vào hệ thống thực tế mà không xác minh.

## 32. Tổng kết

Kiểm thử một shell script đa nền tảng không phải là chạy `sh -n` hoặc `bash script.sh` trên laptop rồi thấy exit code 0. Tính đúng đắn chỉ được khẳng định **trong một phạm vi cụ thể**: OS, shell implementation/version, utility variants, launcher, CWD, quyền, encoding/locale, dữ liệu đầu vào và expected behavior.

Một chiến lược đáng tin cậy thường có bốn lớp:

1. **Hợp đồng:** Tuyên bố rõ POSIX sh hay Bash/PowerShell phiên bản nào, external tools và phạm vi OS.
2. **Kiểm thử:** Syntax/lint + contract tests cho status, stdout/stderr và effects; case biên về quoting, arguments, path, locale và failures.
3. **Ma trận:** Chạy trên những targets thực, ưu tiên bản tối thiểu, các implementation khác nhau và native runners khi OS behavior là trọng tâm.
4. **Vận hành:** Fixtures cô lập, cleanup chỉ test-owned resources, timeout, logs đã lọc, phân biệt FAIL/SKIP/INFRA ERROR và lưu provenance.

~~~text
       Tính năng thực sự cần dùng
                  |
                  v
       POSIX sh hay shell cụ thể?
                  |
                  v
         Công bố phiên bản/OS
                  |
                  v
      Xác định behavior contract
                  |
          +-------+--------+
          |                |
          v                v
      Syntax/lint      Contract/runtime
          |                |
          +-------+--------+
                  |
                  v
       OS + shell + tool matrix
                  |
                  v
        Thu bằng chứng có kiểm soát
                  |
                  v
       PASS/FAIL/SKIP/INFRA ERROR
                  |
                  v
        Regression + release decision
~~~

**Ghi nhớ cuối bài:** **Chỉ nói một script “tương thích” khi bạn chỉ rõ nó tương thích với môi trường nào và có kiểm thử tái hiện được trên chính môi trường ấy.** Một thay đổi shell/OS/utility version không chỉ cần parse lại; nó cần được kiểm tra trên dữ liệu, mã thoát, luồng vào/ra và tác động thực tế, dưới điều kiện vận hành an toàn.
