# Kiểm tra khả năng thực tế thay cho suy đoán theo tên hệ điều hành

> **Chương:** Tính di động
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Một script chạy tốt trên máy Linux của lập trình viên vì dùng `date -d`, `sed -i` và `sort -V`. Khi chuyển sang container Alpine, nó vẫn ở trên Linux nhưng utilities có thể là BusyBox, thiếu option hoặc có semantics khác. Trên macOS, `date` mặc định có thể dùng cú pháp BSD, nhưng người dùng cũng có thể cài GNU coreutils. Một job Windows chạy trong Git Bash, PowerShell hoặc WSL lại có các shell, PATH và tools khác nhau. **Tên hệ điều hành không đủ để kết luận tính năng đang có trong tiến trình thực tế.**

Khi công việc cần sort version, câu hỏi đúng không phải “có phải Linux không?” mà là “giao diện sort hiện có **trả kết quả đúng thứ tự version** cho dữ liệu mẫu hay không?”. Khi cần ghi file atomically, câu hỏi không phải “đang chạy Unix?” mà là “filesystem, quyền và API đang dùng có thực hiện được thao tác yêu cầu hay không?”. Khi cần PowerShell parameter, đừng chỉ suy từ Windows version; hãy xem **cmdlet và parameter của PowerShell process đang chạy**.

Bài học này hướng dẫn **capability detection** (kiểm tra năng lực) và **behavioral probing** (thử hành vi) như một kỹ thuật làm script có tính di động. Nó không phủ nhận OS/version detection: có những tác vụ thật sự phụ thuộc kernel, ABI hoặc platform API. Điểm chính là **kiểm tra ở đúng tầng** và chọn fallback đạt cùng hợp đồng nghiệp vụ, thay vì đoán rằng tên OS đại diện cho mọi tiện ích được cài.

Các đoạn lab chỉ chạy lệnh quan sát, xử lý chuỗi trong bộ nhớ hoặc tạo file thử nghiệm trong thư mục tạm do invocation sở hữu. Không cần sửa Registry, đổi `/bin/sh`, chạy `sudo` hay thử các lệnh ghi/xóa trên dữ liệu thật.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **OS detection**, feature detection và behavior testing.
2. Viết rõ capability cần có, input mẫu, output mong đợi và exit status.
3. Phân biệt “command tồn tại”, “parser chấp nhận”, “chạy được” và “đúng nghiệp vụ”.
4. Nêu giới hạn của `uname -s`, `$OSTYPE`, `$SHELL`, thông tin distro và version string.
5. Nhận diện khác biệt giữa kernel, shell, userland, container và toolchain.
6. Phân biệt feature của shell với option của external utility.
7. Dùng `command -v` và `Get-Command` đúng mức.
8. Kiểm tra option bằng thao tác nhỏ, không gây tác dụng phụ ngoài ý muốn.
9. Phân biệt “không match” với lỗi syntax/permission/IO khi một probe thất bại.
10. Kiểm tra capability bằng **kết quả thực**, không chỉ dựa vào `--help`.
11. Kiểm tra `pipefail` mà không đổi shell option của tiến trình cha.
12. Không đưa Bash-only grammar vào script POSIX sh trước khi parser kiểm tra.
13. Nhận diện khác biệt GNU/BSD/BusyBox ở `sort`, `date`, `stat`, `sed`, `grep`, `find`.
14. Biết vì sao `--version` hữu ích nhưng không bảo đảm behavior.
15. Xử lý PATH, alias/function/shim và executable provenance.
16. Chọn fallback có cùng output contract, không âm thầm thay thuật toán.
17. Biết khi nào **fail rõ ràng** an toàn hơn fallback không tương đương.
18. Thiết kế test temporary-file có ownership, cleanup và giới hạn side effects.
19. Hiểu TOCTOU và vì sao probe thành công không bảo đảm thao tác tiếp theo.
20. Sử dụng PowerShell để kiểm tra cmdlet, parameter, edition và runtime behavior.
21. Hiểu Python, Node.js và .NET có các API capability/path độc lập với tên OS.
22. Phân biệt availability test với permission test và security policy.
23. Thiết kế CI matrix theo các shell, image và utility implementations thực.
24. Ghi log probe/adapter vừa đủ, không tiết lộ environment hoặc secret.
25. Chọn thời điểm probe ở build, startup và runtime hợp lý.
26. Xây checklist review script portable theo hợp đồng hệ thống.

## 2. Một câu hỏi đúng tốt hơn nhiều nhánh OS

Hai cách thiết kế:

```text
Suy đoán theo OS:
  if Linux → dùng stat -c %s
  if Darwin → dùng stat -f %z
  otherwise → lỗi

Kiểm tra capability:
  cần: size của một regular file tính bằng byte
  thử interface A trên file mẫu size=3
    status=0 và output=3 → chọn A
  nếu không, thử interface B với cùng mẫu
    status=0 và output=3 → chọn B
  nếu không có giao diện đạt → fail rõ, hoặc dùng API filesystem chuẩn
```

Cách thứ hai kiểm tra **điều job thật sự cần**. Tuy nhiên, một phép thử trên file ba byte chưa chứng minh mọi race, permission, symlink, file lớn hoặc network filesystem đều vận hành đúng. **Probe giảm giả định sai, không thay validation và error handling của thao tác thật.**

## 3. Target contract: tập môi trường và hành vi bắt buộc

Trước khi viết probe, mô tả hợp đồng:

| Thành phần | Ví dụ yêu cầu |
| --- | --- |
| Interpreter | POSIX sh trên dash và BusyBox ash đã kiểm thử. |
| Utility | Có cách sort version `2` trước `10`, không chỉ lexical sort. |
| Input | UTF-8; filename có space; trường version theo format đã định. |
| Environment | PATH đáng tin, locale `C` cho phép thử ASCII. |
| Filesystem | Output trong workspace được cấp quyền, không thao tác ngoài root. |
| Process | Non-interactive; không hỏi password; có timeout và exit code. |
| Fallback | Phải giữ nguyên ý nghĩa nghiệp vụ hoặc từ chối tác vụ. |
| Validation | Test shell parser, hành vi, status, permissions và các trường hợp lỗi. |

Không có “portable tuyệt đối”; chỉ có **đúng trong tập mục tiêu đã được khai báo và kiểm chứng**.

## 4. Sơ đồ chọn capability

```mermaid
flowchart TD
    A["Yêu cầu nghiệp vụ và dữ liệu"] --> B["Xác định tầng: shell, utility, runtime, filesystem"]
    B --> C{"API chuẩn có sẵn và đủ contract?"}
    C -->|Có| D["Thử precondition và sử dụng API"]
    C -->|Không| E["Probe đầu vào vô hại"]
    E --> F{"Status 0 và output đúng?"}
    F -->|Có| G["Chọn adapter tương thích"]
    F -->|Không| H{"Có fallback tương đương?"}
    H -->|Có| G
    H -->|Không| I["Báo unsupported capability"]
    G --> D
    D --> J["Thực hiện thao tác thật và kiểm hậu điều kiện"]
    J --> K{"Hoàn thành?"}
    K -->|Có| L["Trả success và ghi adapter"]
    K -->|Không| M["Trả lỗi, recovery theo contract"]
```

Không có bước “probe PASS thì bỏ qua mọi lỗi tiếp theo”. Filesystem, process permissions, binaries trên PATH, config và trạng thái input **có thể đổi** sau probe.

## 5. Bốn cấp độ kiểm tra

| Cấp độ | Hỏi gì? | Ví dụ | Chưa chứng minh |
| --- | --- | --- | --- |
| **Presence** | Có tên command/API không? | `command -v sort`. | `sort -V` hoạt động. |
| **Syntax** | Parser hiểu source/option không? | `dash -n script.sh`. | Script chạy đúng. |
| **Execution** | Lệnh khởi chạy và trả status gì? | `tool --version`. | Tính năng nghiệp vụ đúng. |
| **Behavior** | Với fixture kiểm soát, output/status có đúng? | Sort `10`, `2` thành `2`, `10`. | Mọi tình huống, bảo mật và đồng thời. |

Thêm một trục độc lập là **trust**: executable được tìm thấy có đúng nguồn/phiên bản tin cậy và quyền truy cập phù hợp không? Một binary độc hại vẫn có thể in `--version` hoặc dữ liệu probe giống mong đợi.

## 6. `uname -s` có giá trị nhưng không đủ

Một lệnh quan sát phổ biến:

```sh
uname -s
```

Kết quả OS family có ích khi chọn binary phù hợp ABI, syscall hoặc vị trí cấu hình thực sự phụ thuộc OS.

Nó **không chứng minh**:

- `/bin/sh` là Bash.
- `grep -P` có PCRE.
- `date -d` có GNU semantics.
- `sed -i` chấp nhận cùng cú pháp trên mọi máy.
- `sort -V` tồn tại.
- `find -printf` tồn tại.
- `timeout` được cài.
- Directory làm việc hiện writable.

Một nhãn `Linux` chứa nhiều cách xây dựng userland; một nhãn `Darwin` không cấm GNU tools được cài bằng package manager.

## 7. Kernel, distro, userland, shell và container khác nhau

Xét các môi trường đều có thể báo Linux kernel:

```text
Linux host → Bash + GNU coreutils
Container Alpine → BusyBox ash + BusyBox applets
Container Debian → dash + GNU utilities
Container tối giản → không có grep hoặc sort
WSL → Linux userland chạy trên nền Windows
```

Tên OS **không nói được** package nào đã cài, PATH chọn binary nào, user có quyền gì và chương trình nào xử lý code shell. Container thường dùng kernel của host nhưng có filesystem, account, mount, executable và config riêng.

### Quy tắc

**Kiểm tra trong môi trường thực chạy job.** Kết quả probe trên host laptop không thay kết quả trong Docker/CI/service/SSH remote. Với image được pin digest, có thể test capability ngay trong build/CI rồi đối chiếu lại điều kiện runtime quan trọng.

## 8. `$SHELL`, `$OSTYPE` và biến môi trường không chứng minh interpreter

Trên Bash, `$OSTYPE` mô tả platform theo quy tắc của Bash. `$SHELL` thường chứa login shell của user.

Tuy nhiên:

```text
Parent: Bash interactive
Child:  /bin/sh script.sh
```

Script con do `/bin/sh` xử lý, dù `$SHELL` của môi trường chứa `/bin/bash`.

`$BASH_VERSION` hoặc biến có tên quen thuộc **cũng có thể được gán/kế thừa** trong môi trường đặc biệt; không coi biến làm chứng chỉ bảo mật.

### Khi cần Bash thật

- Khai báo rõ interpreter và version tối thiểu.
- Gọi bằng launcher/shebang đúng.
- Không chạy `sh bash-script.sh` rồi hy vọng shebang được áp dụng.
- Test bằng Bash version nằm trong target.
- Không sửa symlink `/bin/sh` toàn hệ thống chỉ để chữa một script.

## 9. `command -v` là kiểm tra presence, không phải behavior

POSIX shell:

```sh
if command -v sort >/dev/null 2>&1; then
    printf 'sort can be resolved\n'
else
    printf 'sort is unavailable here\n' >&2
fi
```

Câu trả lời chỉ nói shell hiện tại có thể **resolve tên**. Nó không bảo đảm `sort` là external binary thay vì function/alias, không chứng minh `-V` hoạt động, không xác minh trusted source/version.

`which` là external utility có hành vi khác nhau, có thể không phản ánh alias/function của shell. Đối với lựa chọn executable quan trọng, cần kiểm soát PATH, executable path, provenance và version thực.

## 10. PATH và shim khiến probe trở nên có tính thời điểm

Một job:

```text
Startup: PATH=/usr/bin:/bin
Sau setup tool: PATH=/opt/toolchain/bin:/usr/bin:/bin
```

có thể chọn hai lệnh `java`, `sort` hoặc `python` khác nhau.

### Hệ quả

- Probe trước khi thay PATH không chứng minh tool được chọn sau setup.
- Version manager shims có thể dispatch theo cwd/config.
- Shell hash cache, alias và function có thể ảnh hưởng lookup.
- CI shell không tương tác có thể không nạp profile như terminal.
- Một process con có env/cwd riêng do caller chỉ định.

**Gắn probe với đúng executable/adapter định dùng**, không chỉ tên OS và không chỉ một lời gọi `command -v` ở phiên khác.

## 11. Đầu vào kiểm soát và output mong đợi

Probe yếu:

```sh
sort -V </dev/null >/dev/null 2>&1
```

Chỉ cho biết một kiểu gọi đã không báo lỗi trên input rỗng.

Probe mạnh hơn dùng dữ liệu phân biệt giữa các behaviors:

```sh
actual=$(printf '10\n2\n' | LC_ALL=C sort -V 2>/dev/null)
rc=$?

if [ "$rc" -eq 0 ] && [ "$actual" = "$(printf '2\n10')" ]; then
    printf 'Version-sort example works\n'
else
    printf 'Version-sort example did not work\n'
fi
```

Lexicographic sort thường đưa `10` trước `2`, còn version sort mong đợi `2` trước `10`.

### Giới hạn

- Đây là **fixture nhỏ**, không chứng minh mọi semver/epoch/prerelease.
- Command substitution bỏ trailing newlines; so sánh ở đây xét chuỗi sau phép đó.
- Probe dùng locale `C`, không kết luận collation của locale khác.
- Nếu sort theo version là yêu cầu nghiêm ngặt, cân nhắc thư viện/parser đúng version specification.

## 12. Exit status cần có ngữ nghĩa

Một probe có thể có:

| Trạng thái | Ý nghĩa có thể |
| --- | --- |
| `0` | Thao tác hoặc pattern thử thành công. |
| `1` | Không match, input khác hoặc một kiểu thất bại thông thường. |
| `2` hoặc khác | Parser lỗi, option không hỗ trợ, lỗi I/O, quyền hoặc runtime error. |
| Không có process status | Không thể spawn executable hay cwd sai. |
| Timeout | Kết quả chưa chắc chắn; một số side effect có thể đã xảy ra. |

**Không đọc mọi nonzero như “feature thiếu”** mà bỏ qua lỗi hạ tầng. Ví dụ với `grep`, status 1 thường là *không match*, khác status lỗi. Hãy thiết kế fixture **chắc chắn match nếu có feature** và thu stderr khi cần chẩn đoán.

## 13. `grep -E` khác `grep -P`

Nếu chỉ cần POSIX extended regex:

```sh
printf 'a2\n' | LC_ALL=C grep -Eq '^a[0-9]$'
```

có thể đủ. Nếu thật sự cần tính năng PCRE như lookahead, probe cụ thể hơn:

```sh
if printf 'ab\n' | LC_ALL=C grep -Pq 'a(?=b)' 2>/dev/null; then
    printf 'Required PCRE example works\n'
else
    printf 'Required PCRE example unavailable or failed\n'
fi
```

### Điều không suy ra được

- Mọi PCRE syntax, Unicode mode, performance đều được hỗ trợ.
- Trên tất cả các input, regex đều an toàn trước ReDoS.
- Một utility khác cũng có `grep -P`.
- Không match trong một input bất kỳ nghĩa là option thiếu.

Trước khi yêu cầu một extension, kiểm tra xem `grep -F`, `grep -E` hoặc API string có đáp ứng đủ nghiệp vụ đơn giản hơn không.

## 14. `--help` không phải chứng chỉ capability

Output help có thể không phản ánh runtime feature:

- Build option bị tắt.
- Wrapper in help thay cho underlying binary.
- Help text thay theo locale.
- Option tồn tại nhưng semantics khác.
- Flag có nghĩa khác trên GNU/BSD/BusyBox.
- `--help` không được tool hỗ trợ dù tính năng vẫn có.

Nếu cần option cụ thể, **thử chính option đó với data vô hại và so kết quả**. Nếu không thể thử an toàn (ví dụ deployment hoặc xóa dữ liệu), hãy pin dependency/version, test trên staging và kiểm tra production preconditions theo API an toàn.

## 15. `--version` hữu ích nhưng không thay behavior test

Version detection đúng khi yêu cầu:

- ABI/protocol hoặc language feature bắt đầu từ một version.
- Security fix hoặc bug workaround gắn với version.
- Support matrix do vendor công bố.
- Khả năng cài đặt/đóng gói bản build được kiểm soát.

Nhưng vendor có thể backport patch, tắt feature lúc compile, đặt wrapper có cùng version string hoặc đổi behavior theo cấu hình. Vì vậy **version là dữ liệu bổ sung** chứ không phải bằng chứng tuyệt đối.

Một cách tổ chức tốt là **pin dependency + capability test + runtime error handling** đối với những tính năng quan trọng.

## 16. Phân loại probe theo tác dụng phụ

| Loại probe | Ví dụ | Hướng an toàn |
| --- | --- | --- |
| Quan sát thuần | Sort text mẫu trong pipe. | Không tạo file, kiểm status/output. |
| Read-only | Đọc metadata của file lab. | Path thuộc phạm vi đã cấp phép. |
| Ghi tạm | Tạo một temp file mới, đo size. | Workspace riêng, quyền hạn chế, cleanup. |
| Giao tiếp mạng | Hỏi protocol/version endpoint. | Có auth/rate limit; không dùng endpoint lạ. |
| Sửa dữ liệu | `sed -i`, deploy, permission change. | Không probe trực tiếp trên production. |
| Có quyền cao | `sudo`, Registry, system config. | Không nâng quyền chỉ để thử capability. |

**Probe tốt nhất là probe có phạm vi nhỏ nhất** vẫn phân biệt được các behavior mà contract quan tâm.

## 17. TOCTOU: capability có thể thay đổi sau kiểm tra

Ví dụ:

```sh
[ -w "$dir" ] && some_writer "$dir/output"
```

Ngay cả khi `[ -w "$dir" ]` thành công, filesystem có thể bị remount read-only, quota hết, ACL đổi hoặc directory bị thay giữa kiểm tra và ghi.

### Nguyên tắc

1. Probe chỉ hỗ trợ chọn cách thực thi.
2. Thao tác thật vẫn kiểm status và lỗi.
3. Kiểm hậu điều kiện với dữ liệu thật.
4. Nếu có concurrency, dùng lock/transaction/conditional write thích hợp.
5. Không biến permission failure thành lý do tự chạy `sudo`.
6. Không dùng test-then-delete/overwrite như một transaction.

**Thành công của probe không phải lời hứa tài nguyên luôn sẵn sàng.**

## 18. Shell parser không giống shell runtime

Ba lớp khác nhau:

```text
Script có syntax không parse được → lỗi trước khi chạy nhánh.
Parser chấp nhận lệnh → builtin/option có thể vẫn lỗi runtime.
Command chạy status=0 → output có thể vẫn sai hợp đồng.
```

Ví dụ Bash array:

```bash
items=("first" "second")
```

không phải POSIX sh syntax. Không thể đưa nó vào một nhánh `if` bên trong script `/bin/sh` rồi cho rằng điều kiện sẽ bảo vệ parser.

### Hướng đúng

- Viết script POSIX sh thật sự nếu contract yêu cầu.
- Hoặc dùng launcher POSIX chỉ chứa syntax portable, gọi Bash script **riêng**.
- Test syntax trong đúng shell target, không chỉ bằng `bash -n`.
- Nếu cần phát hiện khả năng của Bash, để Bash thực thi code thử **tĩnh** trong process riêng.

## 19. Kiểm tra option `pipefail` trong subshell

`pipefail` phổ biến trong Bash và một số shells, nhưng không được bảo đảm trên mọi shell/phiên bản mà job có thể gặp.

Probe nhẹ:

```sh
if ( set -o pipefail ) >/dev/null 2>&1; then
    printf 'pipefail option is recognized\n'
else
    printf 'pipefail option is unavailable here\n'
fi
```

Dùng `(...)` để setting không lan sang shell cha.

### Kiểm chứng behavior thực sự

```sh
if (
    set -o pipefail || exit 1
    ( exit 7 ) | cat >/dev/null
    [ "$?" -eq 7 ]
) 2>/dev/null; then
    printf 'Required pipeline behavior observed\n'
else
    printf 'Required pipeline behavior unavailable\n'
fi
```

Code này **không sửa file**; `(exit 7)` là producer cố tình thất bại.

**Không coi kết quả này là bảo đảm mọi pipeline trả cùng status trong mọi ngữ cảnh**; nếu job cần status từng stage, phải thiết kế cách thu tương ứng.

## 20. Một nhánh `if` không cứu cú pháp shell không hỗ trợ

Mẫu anti-pattern:

```sh
#!/bin/sh
if command -v bash >/dev/null 2>&1; then
    # Không đưa Bash array thật vào source sh:
    # values=(one two)
    :
fi
```

Khi bỏ dấu comment trên dòng array, một shell POSIX có thể **không parse được function/compound command** trước khi điều kiện chạy.

### Launcher nhỏ an toàn hơn

```sh
#!/bin/sh

if ! command -v bash >/dev/null 2>&1; then
    printf 'Bash required but not available\n' >&2
    exit 127
fi

exec bash /opt/myapp/trusted-bash-script.sh "$@"
```

Path là ví dụ, file đó phải là code do deployment quản lý, không phải user input. Caller cần đảm bảo Bash interpreter có nguồn tin cậy nếu môi trường có threat model mạnh.

## 21. `date -d` và câu hỏi về thời gian

GNU `date` có thể xử lý một epoch syntax:

```sh
date -u -d '@0' '+%Y-%m-%d'
```

Một số BSD `date` có interface khác, ví dụ sử dụng `-r` cho epoch seconds. Đừng suy chỉ từ `uname`.

Một probe đọc dữ liệu cố định:

```sh
actual=$(LC_ALL=C date -u -d '@0' '+%Y-%m-%d' 2>/dev/null)
rc=$?

if [ "$rc" -eq 0 ] && [ "$actual" = '1970-01-01' ]; then
    printf 'GNU-style epoch interface works\n'
fi
```

### Giới hạn

- Kiểm tra **đúng dạng đầu vào**, không toàn bộ natural-language date parser.
- Nhu cầu ISO 8601, timezone, DST và leap seconds có thể đòi thư viện chuyên dụng.
- Một version của `date` có thể chấp nhận `-d` nhưng không chấp nhận mọi expression.
- `TZ`/locale ảnh hưởng output; phép thử `-u` và `C` chỉ xác minh context đã chọn.

## 22. `stat` GNU/BSD: bắt buộc so output thật

GNU-style:

```sh
stat -c %s file
```

Một số BSD-style:

```sh
stat -f %z file
```

Một flag như `-f` **có thể tồn tại trong GNU stat nhưng mang nghĩa khác**, nên “status 0 sau `stat -f`” không chứng minh giao diện BSD.

### Probe có ý nghĩa

- Dùng regular file mẫu với **đúng ba bytes ASCII**.
- Thử `stat -c %s` và kiểm output bằng `3`.
- Nếu không đạt, thử `stat -f %z` và kiểm output bằng `3`.
- Nếu cả hai không đạt, dùng runtime filesystem API hoặc fail.
- Test file của job thật vẫn phải xử lý permission/race.

**Không cần ghi vào file production để làm phép thử.** Phần lab phía sau dùng thư mục tạm do invocation tạo.

## 23. `sed -i`: không probe bằng cách sửa config thật

Một câu lệnh:

```sh
sed -i 's/old/new/' production.conf
```

không phù hợp làm phép thử. `-i` có khác biệt về backup suffix và file rewrite behavior giữa GNU/BSD implementations.

### Hướng đánh giá đúng

1. Xác định job có thật sự cần in-place edit không.
2. Nếu chỉ cần transform text, dùng `sed` với stdout và output temp.
3. Nếu phải dùng in-place mode, thử trên **file lab**.
4. So nội dung, status, owner/mode/ACL theo contract.
5. Xem process crash, overwrite, symlink và concurrency.
6. Giữ code OS-adapter đã test hoặc dùng parser/runtime API.

Một probe làm thay đổi file quan trọng **không còn là phép quan sát vô hại**.

## 24. `readlink -f`: path normalization có nhiều nghĩa

`readlink -f` có thể tồn tại trong GNU utilities, nhưng không phải mọi BSD/macOS/BusyBox build đều hỗ trợ. Ngay cả khi có, behavior với symlink cycle, file không tồn tại và directory permissions cần xem implementation.

### Trước khi thử

- Phân biệt lexical normalization với realpath **theo filesystem**.
- Nếu có runtime API như Python `Path.resolve()` hoặc Node `fs.realpath()`, xem xét dùng nó.
- Không dùng raw string prefix để bảo vệ workspace (`/srv/jobs-evil` khác `/srv/jobs`).
- Đừng coi canonicalization là biện pháp TOCTOU hoàn chỉnh.
- Không tạo symlink hoặc xóa path thật trong probe tự động.

Feature detection không thay **path authorization và identity checks**.

## 25. `find -printf`, `-print0` và `xargs -0`

`find -printf` là extension phổ biến của GNU find. `-print0` và `xargs -0` rất hữu ích khi filename chứa newline, nhưng cần kiểm tra có trên **các utility implementations trong target**.

### Hai contract khác nhau

1. **Thao tác file theo argv riêng**: POSIX `find -exec ... {} +` hoặc một API filesystem có thể tránh parse danh sách theo dòng.
2. **Chuyển stream tên file NUL-delimited**: phải xác minh cả producer `-print0` và consumer `-0`, không chỉ một phía.

Không dùng:

```sh
for f in $(find "$root" -type f); do
    ...
done
```

để xử lý arbitrary filenames. Word splitting và globbing có thể làm sai ranh giới data.

## 26. `xargs` trống và option `-r`

Một số `xargs` có `-r`/`--no-run-if-empty`; behavior khi input không có record có khác biệt giữa implementations.

**Câu hỏi phải hỏi:** “Khi không có input, chương trình đích có được gọi không?”

Đừng dùng `rm`, `chmod`, `deploy` hoặc command có side effects để thử default behavior. Chọn một executable quan sát vô hại trong lab, hoặc đổi cấu trúc workflow để không cần `xargs` khi danh sách rỗng.

Một cờ cùng tên được chấp nhận chưa chứng minh **exactly-once invocation** khi có edge cases.

## 27. `mktemp` và thư mục tạm an toàn

`mktemp` phổ biến, nhưng options/template rules không hoàn toàn giống nhau trên mọi platform. Khi cần temp directory:

1. Chọn root tạm đã được cấp phép.
2. Dùng cú pháp `mktemp` đúng implementation/version.
3. Thu exit status và path.
4. Xác minh directory thực được tạo và thuộc invocation.
5. Không coi output rỗng là path hợp lệ.
6. Giới hạn permission để không lộ dữ liệu.
7. Cleanup đúng directory được tạo, không xóa parent hoặc data của người khác.
8. Không mặc định `/tmp` writable hoặc cùng filesystem với output.

Nếu vốn viết ứng dụng bằng Python/Node/.NET, dùng API tạo temp directory của runtime thường rõ contract hơn CLI nhiều tầng.

## 28. Đừng coi `test -w` là bảo đảm quyền ghi

Ví dụ:

```sh
[ -w "$dir" ]
```

có thể cho thông tin ở thời điểm kiểm tra, nhưng quota, ACL, mount, symlink hoặc race khiến việc tạo file tiếp theo vẫn thất bại.

### Thiết kế đúng

- Advisory check để phát hiện lỗi cấu hình sớm.
- Thực hiện **create/write** thật trong vùng job với flags/API phù hợp.
- Kiểm tra lỗi và hậu điều kiện.
- Với multiple writers, cần lock/transaction/atomic create khi hợp đồng đòi hỏi.
- Không tự `sudo` hoặc `chmod 777` chỉ vì thử nghiệm thất bại.

**Probe trả lời “có vẻ khả dụng lúc này”, không phải cam kết hệ thống.**

## 29. Probe không nên làm thay đổi trạng thái shell cha

Ví dụ có tác dụng phụ:

```sh
set -o pipefail
cd /tmp
export PATH=/opt/new-tool/bin:$PATH
umask 077
```

Các lệnh ấy thay options, cwd, environment hoặc file permissions cho các bước sau trong shell hiện tại.

### Biện pháp

- Dùng subshell `(...)` khi test shell state.
- Spawn child process với env/cwd riêng khi ứng dụng có API.
- Không ghi User/Machine environment persistent cho một capability probe.
- Với file test, dùng workspace lab riêng.
- Nếu cần hỏi quyền privileged API, dùng API policy phù hợp; không tự cấp đặc quyền.
- Không `eval` chuỗi code sinh từ input để test parser.

**Phép thử cần tác động nhỏ hơn tác vụ thật**, trừ khi chạy trong sandbox/staging được thiết kế riêng.

## 30. Locale của probe là một phần fixture

Ví dụ:

```sh
LC_ALL=C sort
```

có thể giúp kiểm tra hành vi ASCII bytewise nhất quán.

Nhưng nếu nghiệp vụ cần collation tiếng Việt hoặc regex Unicode, một probe `LC_ALL=C` **không chứng minh** khả năng ở locale thật.

### Ghi rõ

- Encoding input (bytes hay text).
- Locale/timezone của probe.
- Dự kiến số dòng, newline và whitespace.
- Có dùng shell command substitution làm mất trailing newline không?
- Output cần byte-for-byte hay chỉ về mặt ý nghĩa?
- Có kỳ vọng Unicode case folding, grapheme clusters hay regex mode không?

Khi mục tiêu là correctness của xử lý văn bản đa ngôn ngữ, thư viện Unicode với version/contract rõ thường phù hợp hơn vài tiện ích shell.

## 31. Fallback phải bảo toàn hành vi nghiệp vụ

Một fallback sai về nghĩa:

```text
sort -V không có → dùng sort thường
```

Nếu job chọn “version mới nhất”, lexical sort có thể chọn sai.

### Fallback hợp lệ

- Một library so version theo contract đã công bố.
- Một utility khác với fixture tests tương đương.
- Một adapter OS-specific đã được pin và test.
- Hoặc fail rõ với thông báo: **required version sorting capability unavailable**.

Không gọi một phương án là fallback nếu chỉ có ưu điểm **“lệnh vẫn chạy được”** nhưng kết quả nghiệp vụ đổi.

## 32. Ghi lý do chọn adapter

Khi startup chọn giữa hai giao diện:

```text
adapter=gnu-stat
adapter=bsd-stat
adapter=runtime-api
```

log nên lưu:

- Operation ID.
- Adapter được chọn.
- Capability fixture pass/fail (không cần raw secret input).
- Executable path/version nếu policy cho phép.
- Locale/mode cần thiết.
- Exit status và error class.
- Ngày/runner image version khi phục vụ debugging.

**Không dump toàn bộ environment, token hay command arguments chứa dữ liệu bí mật**. Một bản ghi `"Linux"` hiếm khi đủ để giải thích vì sao `stat -f` trả output lạ.

## 33. PowerShell: kiểm tra cmdlet ngay trong phiên chạy

Không nên suy “Windows mới thì có cmdlet này”. PowerShell phiên hiện tại có thể là Windows PowerShell 5.1, PowerShell 7.x hoặc một session bị hạn chế modules/commands.

Một phép kiểm tra **presence**:

```powershell
$command = Get-Command Get-FileHash -ErrorAction SilentlyContinue

if ($null -ne $command) {
    Write-Output 'Get-FileHash resolves in this session'
}
else {
    Write-Output 'No Get-FileHash command found'
}
```

### Điều chưa chứng minh

- Command được tìm là cmdlet chính thức hay một function/alias thay thế.
- Caller có quyền đọc file thực.
- Thuật toán hash cần dùng có được hỗ trợ không.
- Cấu hình module/constrained language/JEA có cho phép thao tác không.
- Kết quả có đủ cho một yêu cầu bảo mật đặc biệt hay không.

Nếu cần tính hash một file, **gọi API trên file thuộc quyền** và kiểm tra exception. Presence probe chỉ là tín hiệu ban đầu.

## 34. PowerShell: kiểm tra parameter, không đoán theo OS

Ví dụ muốn biết `Start-Process` trong session có parameter `-Environment` không:

```powershell
$cmd = Get-Command Start-Process -ErrorAction Stop

$hasEnvironmentParameter = $cmd.Parameters.ContainsKey(
    'Environment'
)

Write-Output "Environment parameter available: $hasEnvironmentParameter"
```

Điều này hữu ích hơn việc chỉ đọc Windows build number.

### Nhưng chưa đủ

- Parameter có thể có quy tắc xử lý PATH/null/empty riêng theo PowerShell version.
- Tính năng chỉ xuất hiện trong context/parameter set nhất định.
- ProcessStartInfo/.NET còn có các ràng buộc quyền và OS.
- Parameter hiện diện không chứng minh child startup thành công.
- Module hoặc function custom có thể shadow command mặc định.

**Khi cần per-child environment**, ưu tiên API có contract rõ, kiểm tra trên chính PowerShell process sẽ dùng nó.

## 35. PowerShell: kiểm tra source của command

PowerShell có thể resolve command names theo precedence (alias, function, cmdlet, application). Để xem command thực:

```powershell
Get-Command git -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source
```

Ví dụ này chỉ quan sát, không tự chạy Git.

### Tại sao quan trọng?

- Một alias có thể cùng tên với application.
- Một function có thể override command.
- Git Bash, MSYS2, Windows native git có thể nằm ở các PATH entries khác nhau.
- File `.cmd` wrapper có cách parse arguments khác `.exe`.
- `Get-Command` trả path không xác minh chữ ký/hàm độc hại.
- Một PowerShell command có thể bị policy chặn khi thực thi.

Không biến kết quả command discovery thành bằng chứng **trust**. Trong automation cần tool đáng tin, pin executable location và giới hạn write access tới directory chứa nó.

## 36. PowerShell: khi kiểm tra feature của method hoặc property .NET

Trong một số code PowerShell, cần method mới của .NET. Thay vì suy từ `$PSVersionTable.OS`, hãy xác định type/member phù hợp, ví dụ **đọc metadata**:

```powershell
$psi = [Diagnostics.ProcessStartInfo]::new()

$hasArgumentList = $null -ne (
    $psi.PSObject.Properties['ArgumentList']
)

Write-Output "ProcessStartInfo.ArgumentList: $hasArgumentList"
```

### Cảnh báo

- `PSObject.Properties` là một cách quan sát qua PowerShell ETS và reflection behavior; trong ngữ cảnh tùy biến type adapters, phải xác minh method/property thực sự được dùng.
- Windows PowerShell 5.1 dựa vào .NET Framework, PowerShell 7+ dựa vào .NET hiện đại; API surface khác nhau.
- Có API không tồn tại thì code cần fallback hoặc yêu cầu minimum runtime.
- Có API nhưng dữ liệu/permissions không phù hợp vẫn có thể lỗi khi gọi.

**Kiểm tra member availability không thay test hành vi thật**.

## 37. PowerShell: xác minh filesystem bằng API, không đoán Windows

Một ví dụ đọc-only:

```powershell
$path = (Get-Location).ProviderPath

$exists = Test-Path -LiteralPath $path -PathType Container

[pscustomobject]@{
    Directory = $path
    Exists    = $exists
}
```

### Không kết luận quá mức

- `Test-Path` kiểm tra tại thời điểm gọi.
- `Get-Location` có thể trả location của provider khác filesystem; cần phân biệt provider path.
- Path tồn tại không chứng minh writable hoặc target file được phép mở.
- UNC paths, mapped drives, ACL, network credentials có semantics riêng.
- `-Force` không biến operation thành transaction.
- Với dữ liệu bí mật, không in full path lên log công khai.

Kiểm tra **khả năng của thao tác thực** bằng API và xử lý exception, không chỉ suy theo Windows/macOS/Linux.

## 38. CMD: không có hệ thống probe parameter chuẩn cho mọi executable

Trong CMD, người viết thường dùng:

```cmd
where.exe git
```

để tìm executable theo PATH, hoặc:

```cmd
if exist "C:\Tools\tool.exe" echo Found
```

Chúng chỉ quan sát location/existence, **không kiểm tra behavior** của tool.

### Giới hạn

- `where.exe` không phải CMD builtin `where` trong mọi bối cảnh.
- File `.bat`/`.cmd` có parser CMD riêng; một native `.exe` có parser khác.
- `%ERRORLEVEL%`/`if errorlevel` cần dùng đúng cú pháp.
- Dấu `%`, `!`, `^`, `"`, `&`, `|` từ dữ liệu chưa tin cậy có thể bị CMD phân tích.
- Có thể cần `setlocal DisableDelayedExpansion` để tránh biến đổi dấu `!` ở một đoạn batch.
- Một lệnh tồn tại không bảo đảm policy/permission cho phép chạy.

Khi script phải chạy đa platform, nên xây **adapter riêng cho CMD/PowerShell** thay vì ghép một command string theo nhánh OS và hy vọng mọi quoting đều đúng.

## 39. `if errorlevel` của CMD và phân loại status

Trong CMD:

```cmd
tool.exe --check
if errorlevel 1 (
    echo Tool reported nonzero status. 1>&2
    exit /b 1
)
```

`if errorlevel 1` kiểm tra điều kiện **exit status >= 1**, không phải đúng bằng `1`.

### Cần đọc contract của utility

- Một số tool dùng mã `1` để nói “không có match”, không phải “option thiếu”.
- `robocopy` có các status codes riêng; nhiều mã dưới 8 không biểu thị lỗi copy nghiêm trọng theo tài liệu.
- Khi dùng batch, các command sau có thể làm thay đổi `ERRORLEVEL`.
- Nếu cần giữ status gốc, chụp ngay ở vị trí phù hợp.
- Tránh retry vô hạn khi input invalid hoặc permissions không đủ.

Một probe không định nghĩa **success status theo contract** rất dễ phân loại sai.

## 40. Python: feature test dựa vào API thay vì `sys.platform`

Python cung cấp các giao diện như:

```python
import os
import shutil
import sys

print("platform:", sys.platform)
print("python:", sys.version_info[:3])
print("git location:", shutil.which("git"))
print("cwd:", os.getcwd())
```

Những thông tin này có ích để chẩn đoán, nhưng **`shutil.which("git")` không chứng minh Git hoạt động hoặc có option cụ thể**.

### Nếu cần tool behavior

Dùng `subprocess.run` với executable đáng tin, `args` tách biệt, input fixture, timeout và kiểm tra status/output. Nếu bài toán chỉ là đọc size/path, ưu tiên `pathlib`/`os.stat` thay vì chạy `stat` CLI tùy OS.

Cần phân biệt errors khi **spawn** với process đã chạy rồi trả nonzero.

## 41. Python: một behavioral probe hoàn toàn trong bộ nhớ

Ví dụ dùng interpreter Python hiện tại làm child để kiểm tra argv và Unicode, không phụ thuộc shell:

```python
import json
import subprocess
import sys

value = "Báo cáo & dữ liệu"

code = (
    "import json,sys; "
    "print(json.dumps(sys.argv[1:], ensure_ascii=False))"
)

run = subprocess.run(
    [sys.executable, "-c", code, value],
    shell=False,
    capture_output=True,
    text=True,
    check=True,
    timeout=5,
)

received = json.loads(run.stdout)
assert received == [value], "Argument round-trip failed"
```

### Mục đích

- Xác minh một đặc điểm **process invocation trong runtime hiện tại**.
- Không tạo file; không chạy shell command động.
- `sys.executable` giảm phụ thuộc PATH.
- Không suy rằng mọi application khác có cùng parser argv.
- Không biến assert thành security proof cho child có quyền cao.
- Có thể thất bại nếu policy cấm spawn process; đó là **runtime capability** cần được báo rõ.

## 42. Node.js: đừng suy feature từ `process.platform`

Node.js cung cấp:

```javascript
console.log(process.platform);
console.log(process.versions.node);
console.log(process.execPath);
```

Nhưng platform string không nói một file system mount có writable không, và Node version không chứng minh một executable bên ngoài hỗ trợ flag.

### Runtime feature detection

```javascript
const fs = require("node:fs");

const canReadFile = typeof fs.readFileSync === "function";
console.log({ canReadFile });
```

Đây chỉ là test API presence. Khi đọc file thật, vẫn phải dùng `try/catch` hoặc callback/promise rejection để bắt permission, missing path và I/O failures.

Không dùng `process.platform === "linux"` rồi mặc định có `grep`, `sed` hoặc Bash.

## 43. Node.js: kiểm tra external executable bằng argv thật

Một ví dụ Node.js về mẫu tổ chức, dùng **executable đã được kiểm tra provenance**:

```javascript
const { spawnSync } = require("node:child_process");

function runProbe(exe, args, expected) {
  const result = spawnSync(exe, args, {
    shell: false,
    encoding: "utf8",
    timeout: 5000,
    maxBuffer: 1024 * 1024
  });

  if (result.error) return false;
  return result.status === 0 &&
    result.stdout.trim() === expected;
}
```

### Không bỏ qua

- `exe` phải là executable đã được chọn từ nguồn đáng tin, không nhận tùy ý từ user.
- `args` phải giữ các phần tử riêng.
- `shell:false` loại shell **cục bộ** khi gọi native program, không thay parser của tool.
- Một `.cmd`/`.bat` trên Windows có thể cần CMD, nên probe phải xét wrapper.
- Timeout không bảo đảm mọi process cháu đều kết thúc.
- `trim()` chỉ thích hợp khi whitespace **không thuộc contract**; khi kiểm tra bytes chính xác, so buffer bytes.

Đừng dùng function này cho file production hoặc command có side effect chỉ để “xem có chạy được không”.

## 44. .NET: API discovery và permission thực tế

Một ứng dụng .NET có thể kiểm tra:

- Một type/member API có tồn tại không.
- `RuntimeInformation.IsOSPlatform` khi **OS-specific API** thật sự cần phân nhánh.
- File/Directory APIs để đọc metadata.
- ProcessStartInfo cho executable/args/cwd/env.
- Exceptions từ operation thực.

### Phân biệt

```text
OSPlatform = Windows
```

không chứng minh:

```text
ProcessStartInfo.ArgumentList hoạt động trên runtime hiện tại
Directory đích writable
PowerShell 7 đã cài
Tool.exe ở PATH đúng version
```

Khi API hỗ trợ được kiểm tra ở startup, code vẫn phải xử lý lỗi **tại chỗ** lúc gọi thật. Với nhiều runtime targets (.NET Framework/.NET hiện đại), pin **minimum runtime** hoặc adapter rõ ràng, đừng chỉ nhìn OS name.

## 45. Feature detection qua network cần được cấp quyền

Một API client muốn biết server hỗ trợ protocol version. Một cách đúng là **protocol negotiation/capabilities endpoint** do server cung cấp.

Một cách kém:

```text
Thử gọi một thao tác tạo/xóa dữ liệu để xem server hỗ trợ hay không.
```

### Nguyên tắc

- Dùng endpoint read-only/metadata chuẩn nếu có.
- Authenticate và xác minh identity của server.
- Không đoán protocol từ hostname hoặc OS của máy chủ.
- Không gửi arbitrary command/SQL để “probe”.
- Có timeout, rate limit và retry policy.
- Phân biệt network failure với server nói “feature unsupported”.
- Không dùng production state-mutating API để làm health check.
- Ghi protocol version/capability theo response có cấu trúc.

**Một probe có thể tạo billing/audit/rate-limit side effect**, dù không ghi file.

## 46. Quyền, policy và feature là các chiều khác nhau

Một ứng dụng có thể nhìn thấy executable `docker` hoặc cmdlet `Restart-Service` nhưng process đang chạy **không có quyền** thực hiện thao tác.

Cần phân biệt:

```text
Feature exists
Executable starts
Current identity authorized
Target resource accessible
Operation succeeds
```

Nếu job cần quyền quản trị, hãy cấu hình service account/token/capabilities đúng policy. **Không tự thử với `sudo` hoặc đổi ACL** như cách fallback của feature probe.

Thiếu quyền có thể là cấu hình không đúng, chứ không phải tính năng của OS bị thiếu.

## 47. Nguồn cung cấp executable đáng tin quan trọng như tính năng

Một plugin, wrapper hoặc binary không tin cậy có thể trả output đúng với fixture rồi thực hiện điều khác khi gặp input thật.

### Ranh giới cần kiểm soát

- Executable nằm trong directory có ownership/permissions phù hợp?
- Tên được resolve theo PATH nào?
- Có symlink/alias/function/shim chèn vào không?
- Build artifact có pin hash/signature theo policy không?
- User có thể sửa file trên PATH của service không?
- Một config file có chỉ định command override không?
- Child process có kế thừa secret không cần thiết không?

**Behavioral probe là kiểm tra tương thích, không phải phép xác minh tính trung thực của executable.**

## 48. Không chạy tính năng có tác dụng phá hủy để probe

Một số lệnh không nên dùng làm thử nghiệm tùy ý:

```text
rm -rf ...
rsync --delete ...
robocopy /MIR ...
chmod/chown trên đường dẫn thật
sed -i trên config thật
systemctl restart ...
database migration
deploy/rollback
```

Các thao tác này có thể gây tác dụng phụ **ngay cả khi lệnh trả lỗi**.

### Thay thế

- Đọc documentation/version/protocol contract.
- Dùng dry-run **được công cụ hỗ trợ** và hiểu giới hạn của dry-run.
- Thử trong sandbox/test workspace bằng dữ liệu giả.
- Dùng staging/CI có các quyền/volume khác biệt rõ.
- Khi không thể chứng minh đủ an toàn, **không tự động chạy probe**.

Đừng giả định option `--dry-run` luôn vô hại hoặc có cùng nghĩa trên mọi CLI.

## 49. Probe filesystem trong workspace tạm riêng

Để kiểm tra size interface, có thể tạo một **file mẫu chính xác** trong directory tạm do job tạo:

```sh
#!/bin/sh
set -eu
umask 077

lab=$(mktemp -d "${TMPDIR:-/tmp}/capability.XXXXXXXX") || exit 1
sample=$lab/sample

cleanup() {
    rc=$?
    trap - 0

    if [ -f "$sample" ]; then
        rm -f "$sample" || :
    fi

    rmdir "$lab" 2>/dev/null || :
    exit "$rc"
}

trap 'cleanup' 0

printf 'abc' > "$sample"

gnu_out=$(stat -c %s "$sample" 2>/dev/null) || gnu_out=
bsd_out=$(stat -f %z "$sample" 2>/dev/null) || bsd_out=

if [ "$gnu_out" = 3 ]; then
    printf 'GNU-style size format verified\n'
elif [ "$bsd_out" = 3 ]; then
    printf 'BSD-style size format verified\n'
else
    printf 'No size adapter matched the fixture\n' >&2
    exit 2
fi
```

### Ranh giới của lab

- Script **có tạo và dọn một file tạm**; chỉ chạy trong môi trường được phép dùng `mktemp`.
- Không thử `stat` lên file production.
- `rm -f`/`rmdir` chỉ nhắm path do lab tạo; không dùng recursive delete.
- `mktemp -d template`, `stat` flags và `rm -f` là những dependencies của lab cần có trên hệ đích; nếu thiếu, lab có thể fail.
- `stat` output được so với **giá trị mẫu đã biết**, không chỉ status.
- `gnu_out`/`bsd_out` rỗng có thể do lỗi tool, nên production cần log error class, không coi mọi lỗi đều là unsupported.
- `trap` không chạy khi SIGKILL/mất điện; temp có thể sót và cần recovery policy.
- `set -e` có exceptions trong control flow, không thay kiểm tra errors kỹ hơn.
- Đối với file thực có thể đang thay đổi, size đo ở một thời điểm không phải snapshot transaction.

## 50. Một capability probe nên có giới hạn thời gian

Không phải mọi command quan sát đều luôn kết thúc. Utility có thể:

- Đợi network filesystem.
- Đọc stdin vì caller không cấp input rõ.
- Gặp deadlock hoặc subprocess không thoát.
- Chạy rất lâu với regex phức tạp.
- Bị wrapper hiển thị prompt.
- Chờ process/lock mà job khác giữ.

### Thiết kế

- Dùng input fixture nhỏ, rõ EOF.
- Không cấp PTY trừ khi protocol yêu cầu.
- Dùng timeout ở **process launcher** nếu runtime có.
- Nếu dùng external `timeout`, phải kiểm tra utility đó có thật và semantics phù hợp.
- Không retry vô hạn khi probe timeout.
- Đừng kill process bằng tên chung (ví dụ mọi `grep` đang chạy).
- Phân biệt timeout với feature unsupported.

**Probe nhằm giảm rủi ro, không nên trở thành thao tác gây treo job.**

## 51. Cache capability: hiệu năng và thời điểm hết hạn

Một workflow có thể cần cùng capability nhiều lần. Tự thử `sort -V` 10.000 lần là không cần thiết.

### Khi nào cache hợp lý?

- Executable path và version đã được chốt.
- PATH/env không đổi trong vòng đời job.
- Lệnh được gọi qua cùng runtime/namespace.
- Feature không phụ thuộc input ngắn hạn.
- Kết quả probe có scope được ghi rõ.

### Khi nào invalidate?

- Toolchain vừa được cài/thay.
- PATH hoặc symlink target đổi.
- Container/process mới với image khác.
- Remote server mới.
- Locale/config thay đổi làm semantics khác.
- Build flags hoặc environment runtime khác.

**Đừng cache “Linux supports option X”**. Cache “adapter cho executable/version/context cụ thể đã pass fixture Y” có nghĩa chính xác hơn.

## 52. Build-time test và runtime test bổ sung nhau

| Thời điểm | Giá trị | Giới hạn |
| --- | --- | --- |
| **Build/CI** | Ma trận rộng, phát hiện incompatibility sớm. | Runner không đồng nhất mọi production environment. |
| **Package/install** | Xác nhận dependencies/capabilities trước rollout. | Permissions/volumes runtime có thể khác. |
| **Startup** | Fail nhanh nếu thiếu khả năng tối thiểu. | State có thể đổi sau startup. |
| **Ngay trước operation** | Phản ánh input/permission lúc dùng. | Có TOCTOU và overhead. |
| **Sau operation** | Kiểm tra hậu điều kiện và trạng thái thật. | Không luôn rollback được side effect. |

Một hệ thống tốt kết hợp **test sớm, contract rõ, runtime error handling**. Không chọn một loại rồi tuyên bố các loại còn lại vô dụng.

## 53. Ma trận CI nên theo userland và shell, không chỉ OS

Một ví dụ ma trận:

| Runner | Interpreter | Utilities | Trọng tâm |
| --- | --- | --- | --- |
| Ubuntu container | dash | GNU coreutils/grep | POSIX syntax; GNU option behavior. |
| Alpine container | BusyBox ash | BusyBox applets | Thiếu flags và khác status. |
| macOS runner | sh/Bash được xác minh | BSD tools + optional GNU | `sed`, `date`, `stat`, PATH. |
| Windows runner | PowerShell 7 | Windows native + modules | Cmdlet parameters, .NET runtime. |
| Windows runner | Windows PowerShell 5.1 | .NET Framework | Legacy APIs/native arguments. |
| Windows Git Bash/WSL | Bash/Unix-like tools | MSYS2 hoặc Linux userland | Path conversion, executable lookup. |

**Đừng viết nhãn “Linux tested” nếu bạn chỉ test Ubuntu với GNU tools.** Ma trận phải phản ánh environments được tổ chức thật sự hỗ trợ. Nếu không thể test một target, ghi rõ chưa xác minh.

## 54. Khi dùng container để kiểm tra, pin image

Một test dựa vào:

```text
alpine:latest
```

có thể thay khi base image hoặc BusyBox version cập nhật. Nếu muốn reproducible capability evidence:

- Pin image digest/version theo policy.
- Ghi interpreter và utility version.
- Test đúng command entrypoint/env/cwd của job.
- Chạy dưới user/permissions đại diện.
- Không đánh đồng host kernel với container image.
- Test read-only và temp writes trên mounts phù hợp.
- Không chạy destructive probes trên volume production.
- Có kế hoạch cập nhật image và chạy lại matrix.

Pin image không phải bảo đảm tuyệt đối security; nó làm **tập dependency nhất quán hơn để kiểm chứng**.

## 55. Chọn rõ “minimum version” khi feature detection bất tiện

Một số yêu cầu cần cả bộ behavior phức tạp và không thể probe hết:

- JSON parser đặc trưng của runtime.
- TLS/certificate negotiation.
- Unicode collation đầy đủ.
- Complex regex semantics.
- Filesystem transaction/durability.
- Compiler flags theo một toolchain.

Thay vì viết hàng trăm probes thiếu độ bao phủ, có thể **pin minimum supported version/API contract** và kiểm tra vài hành vi then chốt.

### Quy tắc quyết định

- Feature nhỏ, observable, không side effect → probe trực tiếp.
- Feature rộng, phiên bản API được tài liệu hóa → pin dependency + tests.
- Feature security critical → dùng platform-supported security API, không dựa vào probe tự chế.
- Cần destructive operation để kiểm → staging hoặc fail, không test trên dữ liệu thật.

## 56. Feature flag không thay capability test

Một config có thể ghi:

```text
USE_GNU_SED=true
```

Nhưng flag chỉ mô tả **ý định** hoặc lựa chọn adapter. Nó không chứng minh GNU sed tồn tại trên PATH.

### Kiểm tra cần có

1. Flag có được cấp từ cấu hình đáng tin không?
2. Executable thực được resolve là gì?
3. Version/feature có đạt contract không?
4. Input/output có đúng semantics không?
5. Nếu fail, có fallback được phép hay phải dừng?
6. Có log adapter đã được chọn không?

Ngược lại, nếu policy **cấm** một tool dù nó hiện diện, capability probe PASS cũng không cấp quyền sử dụng nó.

**Capability, configuration và authorization là ba chiều riêng.**

## 57. Probe trả lời sai khi shell environment bị can thiệp

Một shell có alias/function tên giống utility:

```text
sort
grep
date
stat
```

có thể khiến `command -v` và lời gọi thử chọn implementation khác dự định.

### Phòng ngừa

- Gọi executable cụ thể từ trusted toolchain nếu cần.
- Tránh `eval` hoặc shell command strings động.
- Không nhận PATH từ input chưa được kiểm soát.
- Trong app, dùng direct process API với argv tách biệt.
- Kiểm tra executable lookup sau setup scripts.
- Nếu cần biết file thực, xem symlink/wrapper/alias và permission.
- Không ghi `env` dump chứa secret vào log.

Có thể dùng `type` hoặc `Get-Command -All` để debug, nhưng những công cụ đó không tự là bằng chứng integrity.

## 58. Không chuyển input không tin cậy thành probe command

Ví dụ không nên:

```text
request["flag"] → "tool " + flag + " --help"
```

rồi đưa string qua `sh -c`, `cmd /c` hoặc PowerShell `Invoke-Expression`.

Nếu user được phép chọn một tính năng:

```text
validate
preview
export
```

hãy map ID từ **allowlist** sang executable và args cố định. Đưa dữ liệu thành argument qua API tách biệt.

Một probe có thể an toàn khi **code/fixtures** cố định; khi nội dung lệnh lấy từ bên ngoài, nó có thể trở thành command injection dù mục đích ban đầu chỉ là “kiểm tra khả năng”.

## 59. Đừng log secret trong quá trình probe

Các công cụ chẩn đoán như:

```sh
env
set
printenv
```

có thể in token, password, private configuration và thông tin nội bộ.

### Thay thế

Log những thông tin liên quan:

```text
shell implementation/version
selected adapter
required feature pass/fail
exit status/error category
cwd class (workspace, not full sensitive path)
executable provenance
```

Nếu phải ghi path/version cụ thể cho debugging, bảo vệ log theo policy và redact dữ liệu nhạy cảm. Một probe về `stat -c` không cần quyền đọc mọi environment secrets.

## 60. Đừng biến “thử có chạy không” thành tiêu chí duy nhất

Ví dụ `sed` chấp nhận một option nhưng:

- Ghi backup file ngoài dự kiến.
- Làm mất ACL/owner.
- Thay line endings.
- Dùng encoding/locale khác.
- Theo symlink hoặc overwrite policy khác.
- Trả status 0 nhưng không đạt dữ liệu nghiệp vụ.

### Phải kiểm tra hậu điều kiện

Đối với thao tác thật, kiểm tra:

- Nội dung/schema đúng.
- Quyền và ownership phù hợp.
- File được tạo đúng nơi.
- Không có extra outputs ngoài ý định.
- Trạng thái failure/retry rõ ràng.
- Với nhiều writers, không lost update.

**Capability detection và acceptance test không phải cùng một việc**, nhưng phải nối chúng thành workflow có kiểm chứng.

## 61. Chọn cách thất bại rõ ràng

Khi thiếu một feature **bắt buộc để đúng hoặc an toàn**, hành vi phù hợp thường là:

```text
Error: version-aware sort unavailable.
Required: supported version-sort adapter or configured library.
Detected: lexical sort only.
No data modified.
```

Thay vì:

```text
sort -V failed → run sort → print SUCCESS
```

### Tính chất của fail rõ

- Trả nonzero đúng contract.
- Không sửa dữ liệu production.
- Nêu capability cần có, không chỉ tên OS.
- Có hướng cấu hình dependency/adapter.
- Không tự cài package hoặc leo thang quyền.
- Không lặp vô hạn một lỗi deterministic.
- Cho phép CI/service alert đúng.

Một script portable đáng tin **biết từ chối môi trường không đủ điều kiện**.

## 62. Quy trình review trước khi triển khai

1. **Định nghĩa tác vụ**: size in bytes, version sort, safe temporary directory, PCRE support hay API khác.
2. **Chọn tầng**: shell grammar, builtin, external utility, runtime, filesystem, service.
3. **Chọn hợp đồng dữ liệu**: input fixture, encoding, expected stdout/stderr/status.
4. **Chọn probe nhỏ nhất**: không cần network/admin/delete nếu có cách khác.
5. **Giới hạn scope**: subshell, env/cwd của child hoặc workspace tạm.
6. **Thử fallback**: xác nhận behavior tương đương, không chỉ exit code 0.
7. **Kiểm soát executable**: PATH, trust, wrapper, version/build.
8. **Chạy ma trận target**: shell, userland, OS, image, identity.
9. **Ghi adapter/điều kiện**: phục vụ debug và reproducibility.
10. **Xử lý lỗi runtime**: probe PASS không loại permissions/TOCTOU.
11. **Kiểm hậu điều kiện**: xác nhận business state thật.
12. **Báo unsupported rõ** khi capability bị thiếu.

Nhìn từ góc độ vận hành, feature detection tốt là một **phép thử có mục đích và phạm vi**, không phải hàng chục điều kiện đoán OS.

## 63. Tình huống thực tế: chọn adapter theo behavior

| Bài toán | Suy đoán sai dễ gặp | Capability cần kiểm chứng | Quyết định an toàn |
| --- | --- | --- | --- |
| Sort version | “Linux → `sort -V`”. | Kết quả sort version đúng fixture. | Dùng adapter đã test hoặc fail. |
| Lấy size file | “Darwin → BSD stat”. | Output bytes chính xác trên file mẫu. | API filesystem hoặc adapter test được. |
| Parse ngày | “BSD không có `-d`”. | Parser chấp nhận đúng định dạng cần dùng. | Pin runtime/date library nếu phức tạp. |
| Xử lý regex | “GNU grep thì có PCRE”. | Pattern cụ thể pass với input mẫu. | `grep -E`/library nếu đủ contract. |
| Đổi config | “`sed -i` chạy là an toàn”. | Nội dung và mode/ACL sau cập nhật. | Temp + validate + publish. |
| Duyệt file | “Linux nào cũng có `find -printf`”. | Producer/consumer hỗ trợ record format. | `-exec` hoặc filesystem API. |
| Chạy song song | “Bash lúc nào cũng có `wait -n`”. | Interpreter/version/option thực tế. | Runtime process API hoặc chốt Bash version. |
| Đọc dòng NUL | “`read -d` ở sh là đủ”. | Shell builtin và data protocol thực. | Toolchain NUL-safe hoặc runtime API. |
| Gọi chương trình | “Windows luôn dùng CMD”. | Shell/launcher cụ thể của job. | Direct process API và argv. |
| Sửa PATH | “Có quyền admin trên Windows”. | Process environment + policy cần thiết. | Per-child env, không sửa persistent PATH. |
| Chuyển file | “SSH tới Linux thì có scp mode cũ”. | Version/protocol/remote capabilities. | SFTP/API với host được xác thực. |
| Ghi output | “`test -w` pass thì ghi chắc chắn”. | Create/write thật và hậu điều kiện. | Check error + transaction/lock nếu cần. |

Cách làm: **ghi câu hỏi dạng “có làm được X đúng Y không?”**, rồi chọn test và fallback. Đừng đưa OS name vào decision tree nếu yêu cầu không phụ thuộc trực tiếp OS.

## 64. Lab 1 — Quan sát platform và command resolution

Đây là lab **chỉ đọc thông tin**, dành cho POSIX-like shell:

```sh
printf 'Current shell variable SHELL=<%s>\n' "${SHELL-}"
printf 'Current PATH=<%s>\n' "${PATH-}"

if command -v uname >/dev/null 2>&1; then
    uname -s
fi

for tool in sh bash sort grep sed stat; do
    if command -v "$tool" >/dev/null 2>&1; then
        printf '%s: resolvable\n' "$tool"
    else
        printf '%s: not resolved\n' "$tool"
    fi
done
```

### Câu hỏi

1. Kết quả `uname -s` có chứng minh `sort -V` chạy đúng không?
2. `$SHELL` có chắc mô tả interpreter hiện tại không?
3. “resolvable” có chứng minh executable đáng tin không?

**Đáp án:** Không cho cả ba. Bạn cần behavior test, invocation context và executable provenance/permissions phù hợp.

**Lưu ý:** PATH có thể chứa đường dẫn nội bộ; khi chạy trong CI, không đưa toàn bộ output vào log công khai nếu policy không cho phép.

## 65. Lab 2 — Kiểm tra sort behavior mà không sửa file

Trong một POSIX-like shell có `sort`:

```sh
expected=$(printf '2\n10')

if actual=$(printf '10\n2\n' | LC_ALL=C sort -V 2>/dev/null); then
    if [ "$actual" = "$expected" ]; then
        printf 'PASS: version-like ordering\n'
    else
        printf 'FAIL: output does not meet contract\n'
    fi
else
    printf 'FAIL: sort invocation did not succeed\n'
fi
```

### Kết quả

- Nếu feature hoạt động đúng fixture, in `PASS`.
- Nếu `-V` không được hỗ trợ hoặc sort thất bại, in `FAIL`.
- Nếu command nhận `-V` nhưng trả sai thứ tự, cũng `FAIL`.

### Hạn chế

- Với pipeline `printf | sort`, status mặc định thường dựa trên **stage cuối**, không luôn phát hiện lỗi producer; ở lab này producer là `printf` với dữ liệu tĩnh rất nhỏ.
- Không xác minh mọi trường hợp semver.
- Kiểm tra lexical sort thay thế bằng `sort` thường có thể ra **kết quả khác**; không dùng làm fallback nếu nghiệp vụ cần version ordering.

## 66. Lab 3 — Regex extension và trạng thái không match

Một lệnh dùng POSIX-style ERE:

```sh
if printf 'ab\n' | grep -Eq '^a[b]$'; then
    printf 'ERE fixture matches\n'
else
    printf 'ERE fixture failed or cannot be matched\n'
fi
```

Một phép thử PCRE lookahead (chỉ khi `grep` target có `-P`):

```sh
if printf 'ab\n' | grep -Pq 'a(?=b)' 2>/dev/null; then
    printf 'PCRE fixture matches\n'
else
    printf 'PCRE fixture did not succeed\n'
fi
```

### Câu hỏi

Nếu bạn dùng:

```sh
printf 'cd\n' | grep -Eq '^ab$'
```

và nhận status `1`, có kết luận `grep -E` không được hỗ trợ không?

**Đáp án:** Không. Pattern **không match** input. Cần chọn fixture có match chắc chắn khi feature hỗ trợ và xem error status/diagnostics nếu cần.

## 67. Lab 4 — Probe `pipefail` không đổi shell cha

Trong POSIX-like shell, thử:

```sh
printf 'Probe starts\n'

if ( set -o pipefail ) >/dev/null 2>&1; then
    printf 'Option accepted by this shell\n'
else
    printf 'Option unavailable in this shell\n'
fi

printf 'Probe ends\n'
```

### Tại sao dùng subshell?

Lệnh `set -o pipefail` được thực hiện bên trong `( ... )`; nếu hỗ trợ, nó không làm bật option cho **shell cha**.

### Câu hỏi

Nếu option được chấp nhận, có chắc job của bạn xử lý mọi pipeline status đúng không?

**Đáp án:** Không. Cần xác định behavior và cách thu status ở pipeline thật. Một số công việc nên tách stages hoặc thu riêng các process exit codes.

## 68. Lab 5 — Nhận diện feature và policy trong PowerShell

Lab không tạo file:

```powershell
$cmd = Get-Command Start-Process -ErrorAction Stop

[pscustomobject]@{
    PSVersion            = $PSVersionTable.PSVersion.ToString()
    PSedition            = $PSVersionTable.PSEdition
    StartProcessFound    = ($null -ne $cmd)
    HasEnvironmentParam = $cmd.Parameters.ContainsKey('Environment')
}
```

### Quan sát

- Kiểm tra trên **PowerShell process đang chạy**.
- Parameter tồn tại/không tồn tại theo command resolution và runtime session.
- Không tự thay environment của User/Machine.
- Nếu command bị function shadowing hoặc restricted session, cần xem nguồn và policy.
- Không thử tạo một child với secret chỉ để xem parameter hoạt động.

**Bài tập:** Vì sao kiểm tra Windows build number không đủ? Vì cùng Windows có thể chạy PowerShell/.NET phiên bản khác hoặc session bị giới hạn.

## 69. Lab 6 — Python API thay cho phân nhánh `stat` theo OS

Script Python chỉ thao tác trong directory tạm do runtime tạo:

```python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="capability-") as tmp:
    sample = Path(tmp) / "sample.bin"
    sample.write_bytes(b"abc")

    actual_size = sample.stat().st_size

    print("expected bytes:", 3)
    print("observed bytes:", actual_size)
    print("contract met:", actual_size == 3)
```

### Tại sao đây là ví dụ tốt?

- Không cần đoán GNU/BSD `stat` syntax.
- API filesystem của Python trả trường size theo contract runtime.
- Dùng đúng file lab do invocation tạo.
- `TemporaryDirectory` có cơ chế cleanup bình thường; cleanup cũng có thể lỗi khi có permission/file handle vấn đề.
- Không biến kết quả trên file lab thành cam kết về mọi network filesystem.
- Với file thật, vẫn phải xử lý `OSError`, permissions, symlinks và concurrency.

## 70. Lab 7 — Thiết kế probe cho một utility không có

Bạn nhận yêu cầu: “Script cần dùng `jq` để parse JSON.”

### Mẫu suy nghĩ

1. `command -v jq` kiểm tra **tên được resolve**.
2. Kiểm tra version/build nếu nhóm quy định.
3. Gửi **JSON fixture tĩnh** cho `jq` qua stdin.
4. So output và status với giá trị mong đợi.
5. Không đưa JSON từ user thành filter expression tùy ý.
6. Nếu thiếu jq, có thể dùng parser JSON **đã được quản lý** trong Python/Node, nếu target contract cho phép.
7. Nếu không có parser đáp ứng, trả lỗi rõ.

Ví dụ phép thử với `jq` **chỉ khi đã có command tin cậy**:

```sh
if command -v jq >/dev/null 2>&1 &&
   [ "$(printf '{"a":1}\n' | jq -r '.a' 2>/dev/null)" = 1 ]; then
    printf 'Required JSON parse fixture works\n'
else
    printf 'JSON parser capability unavailable\n'
fi
```

### Hạn chế

Một fixture JSON nhỏ không xác minh schema validation, Unicode và số chính xác ở mọi giá trị. Trong triển khai, phải phân biệt **exit status** của jq với output; phép thử trên chỉ rút gọn để minh họa đường đi.

## 71. Lab 8 — Phân tích một logic rẽ nhánh yếu

Pseudo-code:

```text
if osName == "Linux":
    use "sed -i"
else:
    use "sed -i ''"
```

### Hỏi

- Nếu Linux container dùng BusyBox sed thì sao?
- Nếu macOS đã có GNU sed trước BSD sed trên PATH thì sao?
- Nếu file đang là symlink hoặc owner/mode phải giữ thì sao?
- Nếu chương trình không có quyền ghi thì sao?

### Đáp án

Không có bảo đảm nào chỉ từ OS name. Đối với transform đơn giản, dùng parser hoặc utility output-to-temp trong workspace tin cậy, kiểm nội dung/mode, rồi publish theo policy. Khi thật sự cần `-i`, test adapter **trên file lab** và pin utility implementation, không thử trên config thật.

## 72. Lab 9 — Chọn fail hay fallback

Một công cụ cần chọn **latest semantic version** từ:

```text
1.9.0
1.10.0
1.10.0-rc.1
```

Nó thấy `sort -V` không có.

### Lựa chọn

A. Dùng `sort` lexical và mặc định kết quả là đúng.

B. Dùng parser semver được phê duyệt, xử lý prerelease theo hợp đồng.

C. Nếu không có parser đáp ứng, trả `unsupported capability` trước khi thay đổi output.

**Đáp án:** B hoặc C, tùy dependency đã được quản lý. A không được chấp nhận khi thứ tự semver là yêu cầu nghiệp vụ. Ngay cả `sort -V` cũng không mặc nhiên tuân mọi chi tiết của Semantic Versioning specification; phải test hoặc chọn parser semver thật.

## 73. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân có thể | Điều nên làm |
| --- | --- | --- |
| `sort -V` lỗi trên Alpine. | Utility không hỗ trợ GNU flag. | Probe behavior trong image; adapter/library. |
| `stat -f` chạy nhưng output sai. | GNU/BSD trùng flag khác nghĩa. | So output trên fixture size đã biết. |
| `grep -P` báo lỗi. | Không có PCRE hoặc build/locale khác. | Dùng `grep -E` khi đủ hoặc regex library. |
| `grep` trả `1` nhưng bị coi unsupported. | Pattern không match. | Chọn fixture bảo đảm match và phân loại status. |
| `date -d` chỉ lỗi trên macOS runner. | BSD/GNU date semantics khác. | Feature probe hoặc date API. |
| `sh script.sh` lỗi Bash syntax. | Caller override shebang. | Gọi đúng interpreter/viết POSIX sh. |
| `pipefail` test làm script đổi behavior. | Probe đã bật option trong shell cha. | Dùng subshell. |
| `dash -n` pass nhưng script lỗi. | External utility/builtin behavior runtime. | Test execution/output/status. |
| `which git` tìm ra binary lạ. | PATH/shim/alias/wrapper. | Xác minh command provenance. |
| `--help` có option nhưng job sai output. | Option khác semantics hoặc build feature. | Behavioral probe cụ thể. |
| Probe trước setup pass, sau setup fail. | PATH/env/toolchain bị thay. | Probe đúng process và thời điểm. |
| Kiểm trên host pass, container fail. | Userland/permissions khác. | Test trong image/runtime thực. |
| `$SHELL` là Bash nhưng arrays fail. | Script đang chạy dưới `/bin/sh`. | Xem launcher và shebang. |
| PowerShell parameter không có. | Edition/version/module khác. | `Get-Command ... Parameters` trong session. |
| `Test-Path` pass, write fail. | ACL/quota/read-only mount/TOCTOU. | Xử lý error của write thật. |
| Probe temp làm sót file. | Cleanup/trap không chạy hoặc lỗi. | Workspace riêng và recovery policy. |
| Probe chạy quá lâu. | Chờ stdin/network/lock/regex. | Fixture nhỏ, timeout, no-PTY, EOF rõ. |
| CI báo success nhưng output sai. | Chỉ kiểm status, không so nội dung. | Assert output và hậu điều kiện. |
| Fallback vẫn chạy nhưng chọn nhầm version. | Đổi semantics nghiệp vụ. | Parser tương đương hoặc fail. |
| Probe làm lộ token. | `env` dump/verbose logs. | Log metadata đã redact. |
| Binary trả fixture đúng nhưng không tin cậy. | Executable hijacking. | Pin nguồn, quyền directory và policy. |
| Probe kiểm quyền ghi rồi production vẫn lỗi. | State thay sau check. | Thao tác thực và error handling. |

## 74. Bài tập tự kiểm tra có đáp án

### Bài 1 — OS name

**Hỏi:** Hai máy đều báo `Linux`; có chắc cả hai có `sort -V` không?

**Đáp án:** Không. Userland, implementation và PATH có thể khác; cần kiểm capability cụ thể.

### Bài 2 — Mức độ kiểm tra

**Hỏi:** `command -v stat` là presence check hay behavior test?

**Đáp án:** Presence/command resolution check, chưa chứng minh output/semantics.

### Bài 3 — Kiểm output

**Hỏi:** Vì sao `stat -f` trả status 0 vẫn chưa chứng minh BSD-style size format?

**Đáp án:** GNU `stat -f` có thể mang nghĩa khác; phải so output trên file mẫu size đã biết.

### Bài 4 — Kernel và container

**Hỏi:** Vì sao cùng kernel Linux nhưng container thiếu `date -d`?

**Đáp án:** Container có userland/packages/PATH độc lập với host.

### Bài 5 — PATH

**Hỏi:** Probe `grep` trước khi đổi PATH có đủ kiểm `grep` được dùng sau đổi PATH không?

**Đáp án:** Không. Nó có thể chọn executable khác.

### Bài 6 — `$SHELL`

**Hỏi:** `$SHELL=/bin/bash` có chứng minh `sh script.sh` đang chạy Bash không?

**Đáp án:** Không. `sh` do caller gọi quyết định parser.

### Bài 7 — Syntax

**Hỏi:** Có thể đặt Bash array trong một nhánh `if` của script POSIX sh rồi chỉ chạy nhánh nếu có Bash không?

**Đáp án:** Không an toàn về parser; shell có thể từ chối syntax trước khi chạy điều kiện. Tách script Bash hoặc launcher.

### Bài 8 — `pipefail`

**Hỏi:** Vì sao đặt `set -o pipefail` trong subshell khi probe?

**Đáp án:** Để không thay option state của shell cha.

### Bài 9 — Lỗi không match

**Hỏi:** `grep` trả `1` có nghĩa PCRE không hỗ trợ?

**Đáp án:** Không. Nó thường có nghĩa không có match; kiểm feature bằng fixture phù hợp và error diagnostics.

### Bài 10 — Help

**Hỏi:** Output `--help` liệt kê option có chứng minh behavior đúng không?

**Đáp án:** Không; có thể build/config khác, option khác semantics hoặc wrapper.

### Bài 11 — Version

**Hỏi:** Nên bỏ mọi version check và chỉ dùng probes?

**Đáp án:** Không. Version/API constraints quan trọng cho bugs, security và behavior rộng; nên kết hợp khi thích hợp.

### Bài 12 — Sorting

**Hỏi:** Khi `sort -V` không có, dùng `sort` mặc định có luôn đúng để chọn latest semver?

**Đáp án:** Không. Có thể đổi thứ tự; dùng semver parser hoặc fail.

### Bài 13 — `sed -i`

**Hỏi:** Có nên chạy `sed -i` lên config production để “kiểm option” không?

**Đáp án:** Không. Dùng file lab hoặc phương án API/temp+publish đã kiểm chứng.

### Bài 14 — Date

**Hỏi:** `date -u -d '@0'` thành công có chứng minh mọi cách parse ngày của GNU date đều hoạt động?

**Đáp án:** Không. Nó kiểm một interface/fixture cụ thể.

### Bài 15 — Filesystem

**Hỏi:** `[ -w "$dir" ]` pass có bảo đảm tạo file tiếp theo thành công không?

**Đáp án:** Không. Có thể quota, ACL, mount, race hoặc permission thay đổi.

### Bài 16 — Temporary files

**Hỏi:** Vì sao dùng directory temp riêng trong phép thử write/rename?

**Đáp án:** Để giới hạn tác dụng phụ, tránh đụng dữ liệu thật, kiểm soát ownership và cleanup.

### Bài 17 — Readlink

**Hỏi:** `command -v readlink` có chứng minh `readlink -f` được hỗ trợ không?

**Đáp án:** Không. Phải kiểm option/behavior hoặc dùng path API.

### Bài 18 — `xargs -r`

**Hỏi:** Capability thật cần kiểm là tên option hay việc target command không chạy khi input trống?

**Đáp án:** Hành vi không gọi command khi input trống, nếu đó là hợp đồng nghiệp vụ.

### Bài 19 — Locale

**Hỏi:** Probe regex ASCII với `LC_ALL=C` có kiểm Unicode matching ở locale production không?

**Đáp án:** Không. Đó là fixture trong locale C.

### Bài 20 — PowerShell

**Hỏi:** Kiểm `Start-Process -Environment` qua tên OS hay cmdlet parameters?

**Đáp án:** Kiểm tham số thực của command trong phiên PowerShell đang chạy; vẫn phải test operation khi dùng.

### Bài 21 — Node

**Hỏi:** `process.platform === "linux"` có bảo đảm `sed` tồn tại không?

**Đáp án:** Không. Node platform không mô tả packages và PATH.

### Bài 22 — Python

**Hỏi:** Vì sao Python `Path.stat().st_size` có thể phù hợp hơn nhánh GNU/BSD `stat`?

**Đáp án:** Sử dụng API filesystem của runtime thay vì parse output CLI với options khác nhau.

### Bài 23 — Security

**Hỏi:** Một executable in đúng output của probe có tự trở thành trusted không?

**Đáp án:** Không. Cần kiểm provenance, permissions, path và authorization riêng.

### Bài 24 — Probe timeout

**Hỏi:** Timeout khi thử feature có chứng minh feature không tồn tại?

**Đáp án:** Không. Có thể command treo vì environment/network; cần phân loại riêng.

### Bài 25 — CI matrix

**Hỏi:** Test một Ubuntu runner có chứng minh hỗ trợ mọi Linux distributions không?

**Đáp án:** Không. Cần target matrix đại diện BusyBox/GNU, shell, permissions và images thực.

### Bài 26 — Fallback

**Hỏi:** Khi không thể tìm fallback **tương đương**, có nên chạy một phương án trả output gần giống và exit 0 không?

**Đáp án:** Không nếu điều đó vi phạm nghiệp vụ; fail rõ là đúng hơn.

### Bài 27 — Tính thời điểm

**Hỏi:** Probe PASS hôm qua có bảo đảm process container mới hôm nay PASS không?

**Đáp án:** Không nếu image, PATH, tools, permissions hoặc config thay đổi.

### Bài 28 — Hậu điều kiện

**Hỏi:** Vì sao vẫn cần kiểm output/status của thao tác thật sau khi probe PASS?

**Đáp án:** Probe chỉ kiểm một fixture tại một thời điểm; real input, quota, race và permission có thể khác.

### Bài 29 — Command injection

**Hỏi:** Có nên xây probe bằng `sh -c ("tool " + userOption)` không?

**Đáp án:** Không. Giữ command/args cấu trúc tĩnh và validate input theo contract.

### Bài 30 — Quy tắc tổng quát

**Hỏi:** Câu hỏi nào tốt hơn: “Đây có phải macOS?” hay “Có một interface an toàn trả kích thước file đúng bytes không?”

**Đáp án:** Câu sau, khi yêu cầu thực là đọc size file; OS metadata chỉ dùng nếu cần cho một phân nhánh OS-specific có cơ sở.

## 75. Checklist đánh giá portability bằng capability

- [ ] Đã xác định chính xác **operation/capability** cần có?
- [ ] Có mô tả input/output/status contract trước khi probe?
- [ ] Có phân biệt feature shell, utility, runtime, filesystem, service?
- [ ] Có kiểm trong đúng process/container/runner thực tế?
- [ ] Không dựa vào `uname` như bằng chứng GNU/BSD options?
- [ ] Không dựa vào `$SHELL` như chứng nhận current interpreter?
- [ ] Có xác định executable được resolve sau khi PATH/toolchain setup?
- [ ] Có kiểm provenance, symlink/wrapper và directory permissions?
- [ ] Không coi `command -v`/`which` là behavior test?
- [ ] Không coi `--help`/`--version` là bằng chứng duy nhất?
- [ ] Probe có input nhỏ, cố định, vô hại và có expected output?
- [ ] Có kiểm cả exit code **và** dữ liệu output?
- [ ] Có phân biệt “no match” với lỗi syntax/IO/permission?
- [ ] Nếu probe cần đọc, path thuộc vùng được phép?
- [ ] Nếu probe cần ghi, dùng temp workspace riêng?
- [ ] Không thử `sed -i`, `rm`, deploy, ACL change trên dữ liệu thật?
- [ ] Có tránh recursive deletion khi dọn dữ liệu lab?
- [ ] Có cleanup/failure recovery ngay cả khi trap không chạy?
- [ ] Có giới hạn thời gian probe và không cho phép prompt?
- [ ] Có tránh ghi secret vào command arguments/env dump/log?
- [ ] Có dùng subshell cho shell options/cwd/env tạm?
- [ ] Với Bash-only syntax, có đảm bảo parser thực sự là Bash?
- [ ] Không nhét unsupported grammar vào nhánh `if` của POSIX sh?
- [ ] Có test behavior của `pipefail` thay vì chỉ check option?
- [ ] Với GNU/BSD `stat`, có so output trên file mẫu known-size?
- [ ] Với `sort -V`, có fixture phân biệt lexical/version sorting?
- [ ] Với `grep`, có fixture match và xử lý status 1/2?
- [ ] Với `date`, có dùng timezone/locale rõ?
- [ ] Với `find`/`xargs`, có kiểm record framing và empty input?
- [ ] Có tránh parse filenames thông qua text lines khi filenames tùy ý?
- [ ] Với PowerShell, có kiểm cmdlet/parameter trong session thật?
- [ ] Có phân biệt Windows PowerShell 5.1 và PowerShell 7+ khi cần?
- [ ] Với Python/Node/.NET, có ưu tiên runtime API cho filesystem?
- [ ] Có xử lý exception khi spawn/program trả nonzero?
- [ ] Có phân biệt network/auth failures với unsupported feature?
- [ ] Fallback có **cùng semantics** với bản chính?
- [ ] Nếu không có fallback, có fail rõ và không sửa dữ liệu?
- [ ] Có test trên GNU, BSD, BusyBox và shell trong support matrix?
- [ ] Có pin container image/toolchain khi cần reproducibility?
- [ ] Có invalidation policy khi PATH/version/config thay đổi?
- [ ] Có kiểm lỗi/hậu điều kiện của **operation thật** sau probe?
- [ ] Có ghi adapter và lý do lựa chọn, không chỉ nhãn OS?
- [ ] Có review dữ liệu chưa tin cậy, permission và TOCTOU?
- [ ] Có quy trình manual recovery khi trạng thái không chắc chắn?

## 76. Tài liệu tham khảo

Đối chiếu tài liệu của **đúng interpreter, utility và runtime version** trước khi triển khai:

1. [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): cú pháp shell, exit status, expansion và redirections.
2. [POSIX `command`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/command.html): `command -v` và command resolution.
3. [POSIX `test`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/test.html): file tests và giới hạn của điều kiện.
4. [GNU Bash Manual](https://www.gnu.org/software/bash/manual/): shell options như `pipefail`, command invocation và POSIX mode.
5. [GNU Coreutils Manual](https://www.gnu.org/software/coreutils/manual/): `sort`, `date`, `stat`, `mktemp` và options.
6. [GNU grep Manual](https://www.gnu.org/software/grep/manual/): POSIX vs PCRE regex và exit status.
7. [GNU sed Manual](https://www.gnu.org/software/sed/manual/): in-place options và semantics của sed.
8. [BusyBox documentation](https://busybox.net/downloads/BusyBox.html): applets, build-dependent features và command implementations.
9. [Open Group Base Specifications](https://pubs.opengroup.org/onlinepubs/9799919799/): contract shell/utilities theo phiên bản chuẩn.
10. [Microsoft Learn — `Get-Command`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/get-command): command resolution và parameter metadata.
11. [Microsoft Learn — `Start-Process`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process): startup parameters và behavior phụ thuộc phiên bản.
12. [Microsoft Learn — `about_Environment_Variables`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_environment_variables): environment scopes.
13. [Python documentation — `shutil.which`](https://docs.python.org/3/library/shutil.html#shutil.which): executable lookup.
14. [Python documentation — `subprocess`](https://docs.python.org/3/library/subprocess.html): argv, env, cwd, timeout và status.
15. [Python documentation — `pathlib`](https://docs.python.org/3/library/pathlib.html): filesystem path APIs.
16. [Node.js documentation — `child_process`](https://nodejs.org/api/child_process.html): spawn, process errors và streams.
17. [Node.js documentation — `fs`](https://nodejs.org/api/fs.html): filesystem operations và error handling.
18. [.NET — `ProcessStartInfo`](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo): process startup API.
19. [ShellCheck](https://www.shellcheck.net/): static analysis cho shell dialect, quoting và portability.

**Giới hạn:** Một feature có thể thay đổi theo utility build flags, shell version, OS, locale, filesystem và policy. Một probe với fixture nhỏ không thể chứng minh toàn bộ tính đúng, an toàn hoặc transaction semantics. Những operation không thể thử an toàn trên tài nguyên thật cần được xác nhận ở test/staging environment hoặc bằng contract của dependency do nhóm quản lý.

## 77. Tổng kết

**Kiểm tra khả năng thực tế là cách thiết kế portability theo hành vi, không theo nhãn máy.** `uname`, `$OSTYPE`, `sys.platform` hoặc phiên bản Windows có ích cho những trường hợp phụ thuộc kernel/API. Nhưng chúng **không chứng minh** `sort -V`, `date -d`, `grep -P`, `stat -c`, `sed -i`, `pipefail` hoặc PowerShell parameter mà tiến trình thực tế cần. Để quyết định chính xác, phải xác định **feature tại đúng layer**, chạy probe vô hại trên input đã biết, kiểm exit status và output, rồi chọn adapter/fallback đạt cùng hợp đồng.

**Probe tốt không gây hại trong khi kiểm tra.** Ưu tiên đọc và xử lý dữ liệu mẫu trong bộ nhớ; khi cần tạo file, chỉ dùng temp workspace riêng, quyền hạn chế và cleanup. Dùng subshell hoặc child process để không làm đổi `cwd`, `PATH`, shell options của parent. Không thử thao tác phá dữ liệu, không tự nâng quyền, không đưa dữ liệu untrusted thành command source. Thành công của probe không bỏ nhu cầu kiểm tra permissions, TOCTOU và kết quả của lời gọi thật.

Kết quả mong muốn không phải một script chứa vô số nhánh `if Linux / if Darwin / if Windows`, mà là một workflow có **contract rõ, capability probe đúng điểm, dependency được quản lý, fallback tương đương và test matrix đại diện các môi trường thật**. Khi một tính năng bắt buộc không có và không tồn tại phương án tương đương, **thất bại rõ ràng tốt hơn âm thầm cho kết quả sai**. Đó là nền tảng để automation vận hành ổn định từ terminal, CI, container tới hệ thống đa nền tảng.
