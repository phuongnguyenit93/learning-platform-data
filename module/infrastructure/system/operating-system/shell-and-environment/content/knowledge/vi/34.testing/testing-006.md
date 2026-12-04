# Kiểm thử công cụ không tồn tại hoặc trả lỗi

Một script gọi `jq` để đọc JSON nhưng trên runner mới chưa cài `jq`. Một máy có `python3` trong `PATH`, nhưng executable không chạy vì thiếu quyền. Một pipeline kết thúc với exit code `0` dù công cụ ở giữa đã lỗi. Một PowerShell job bắt được thông báo đỏ nhưng vẫn báo thành công. Một batch file dùng `if errorlevel 1` sai chỗ và che mất lỗi thực sự. Những trường hợp này cần **kiểm thử đường thất bại (negative path)**, không chỉ chứng minh script chạy khi đủ mọi công cụ và mọi bước đều thành công.

Bài thuộc chương **Kiểm thử** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Phạm vi module là làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline và mã thoát; viết script, kiểm soát tiến trình, cấu hình `PATH` và phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra. Chủ đề trực tiếp là **“Kiểm thử công cụ không tồn tại hoặc trả lỗi”**: thiết kế phép thử cho các lệnh phụ thuộc không được tìm thấy, bị từ chối thực thi, chạy được nhưng trả mã lỗi, ghi thông báo trên stderr hoặc tạo kết quả không hợp lệ.

> **Nguyên tắc:** Một chương trình **được tìm thấy** không đồng nghĩa **có thể chạy**; **chạy được** không đồng nghĩa **thành công**; **exit 0** không nhất thiết nghĩa **kết quả hợp lệ**. Kiểm thử phải phân biệt **lookup → launch → execution → result**, xác minh cả mã thoát, luồng lỗi và hậu điều kiện.

Các ví dụ dùng dữ liệu giả, công cụ đọc-only hoặc stubs được xây trong môi trường thử. Không xóa/sửa file thật, thay `PATH` hệ thống, cài package production hoặc chủ động làm hỏng service để kiểm thử đường lỗi.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện các kiểu thất bại: thiếu command, command không executable, sai interpreter, lỗi runtime, kết quả rỗng và output sai schema.
2. Xác định chính xác **shell nào** tìm command và **executable nào** được chọn qua `PATH`, alias, function hoặc wrapper.
3. Sử dụng `command -v`/`type` trong POSIX/Bash, `Get-Command` trong PowerShell và `where.exe` trong Windows đúng phạm vi.
4. Hiểu ý nghĩa thường gặp của exit code `126` và `127` ở POSIX-like shells, đồng thời tránh suy diễn tuyệt đối.
5. Kiểm tra mã thoát ngay sau command và phân biệt stdout với stderr.
6. Không để `set -e`, `|| true`, pipeline hoặc command substitution che lỗi.
7. Thiết kế **dependency guard**, timeout, fail-fast hoặc fallback khi phù hợp.
8. Tiêm lỗi bằng fake commands/stubs mà không làm hỏng công cụ hệ thống.
9. Viết test cho cả Bash/POSIX shell, PowerShell và CMD.
10. Xây test matrix, tiêu chí pass/fail và checklist phù hợp với CI.

## 2. Một command có thể thất bại ở nhiều giai đoạn

```text
Script muốn chạy "tool --option input"
            |
            v
[1] Shell/parser: cú pháp, quotes, biến, expansion
            |
            v
[2] Command resolution: alias/function/builtin/PATH
            |
            v
[3] Launch: quyền execute, shebang, architecture, loader
            |
            v
[4] Execution: xử lý input, network, disk, subprocess
            |
            v
[5] Completion: exit status, signal/exception, timeout
            |
            v
[6] Contract: stdout/stderr, schema, side effects, data
```

Mỗi điểm lỗi đòi một cách kiểm tra riêng. Chẳng hạn `command -v jq` có thể thành công, nhưng khi chạy `jq` vẫn gặp lỗi parsing JSON. Một process có thể exit `0` sau khi in một dòng “success” nhưng file output chưa được tạo.

### 2.1. “Không tồn tại” cần định nghĩa

Trong bài, “công cụ không tồn tại” có thể là:

- Tên command không được shell hiện tại tìm thấy.
- Tool có trên máy nhưng không nằm trong `PATH` của job.
- Alias/function che mất executable.
- Một wrapper hoặc shim tồn tại nhưng target interpreter/package không có.
- File executable tồn tại nhưng bị xóa giữa lúc kiểm tra và chạy.
- File tồn tại nhưng không đúng OS/architecture hoặc thiếu loader.
- Một application gọi executable bằng tên khác với tên đã kiểm tra.

Không gom tất cả thành “chưa cài gói”.

### 2.2. “Trả lỗi” cũng có nhiều dạng

- Command không được launch và shell báo lỗi.
- Command chạy rồi trả nonzero theo contract.
- Command bị signal/timeout/OS cancellation.
- Command in diagnostic vào stderr nhưng exit code `0`.
- Command exit `0` và trả dữ liệu rỗng, sai encoding hoặc sai schema.
- Một pipeline báo success vì stage cuối thành công trong khi stage trước thất bại.
- PowerShell cmdlet phát sinh non-terminating error nhưng script tiếp tục.

**Bài test tốt phân biệt các trạng thái mà ứng dụng thực sự cần xử lý**, không chỉ tìm chuỗi “error” trong logs.

## 3. Ba câu hỏi trước khi kiểm thử

| Câu hỏi | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Script cần **loại command** nào? | Native executable, POSIX builtin, shell function, PowerShell cmdlet | Cách tìm và giả lập khác nhau |
| Script coi **thành công** là gì? | Exit `0` và JSON object có trường `items` | Cần kiểm cả status và dữ liệu |
| Nếu thiếu hoặc lỗi thì **chính sách** gì? | Fail-fast, fallback, skip có ghi lý do, retry giới hạn | Test phải xác minh hậu quả mong đợi |

### 3.1. Ví dụ chính sách khác nhau

Nếu thiếu `jq` trong job phát hành, một bước có nhiệm vụ xác minh cấu trúc JSON nên **thất bại có giải thích**; bỏ qua validation có thể làm phát hành dữ liệu sai. Trong khi đó, nếu thiếu công cụ tạo preview tùy chọn, job có thể **skip preview** nhưng vẫn trả về trạng thái thành công nếu yêu cầu nghiệp vụ cho phép.

### 3.2. Không định nghĩa “nonzero = lỗi” cho mọi command một cách máy móc

`grep` thường trả `0` khi có match, `1` khi không có match và một mã khác khi có lỗi. Nếu chương trình dùng `grep` để hỏi “có dòng nào thỏa không?”, code `1` có thể là kết quả nghiệp vụ bình thường, không phải sự cố hệ thống. Ngược lại, một lệnh được mong đợi luôn tạo báo cáo mà trả `1` thường cần dừng job.

## 4. Lookup: tìm được command không đồng nghĩa chạy đúng

### 4.1. POSIX/Bash: `command -v`

```sh
if command -v awk >/dev/null 2>&1; then
    printf 'awk is resolvable\n'
else
    printf 'awk is not resolvable\n' >&2
fi
```

`command -v` được POSIX shell hỗ trợ để hỏi cách command được giải quyết. Nó có thể trả tên builtin/function hoặc đường dẫn tùy đối tượng. Không đảm bảo file executable có thể chạy, dependencies sẵn có hay option bạn cần được hỗ trợ.

### 4.2. Bash: `type` và `type -a`

```bash
type awk
type -a python3
```

`type` có thể chỉ ra alias, function, shell builtin hoặc external executable. `type -a` là công cụ Bash hữu ích để xem nhiều candidates theo lookup; đây không phải option bắt buộc của mọi POSIX `sh`.

### 4.3. PowerShell: `Get-Command`

```powershell
Get-Command python -All -ErrorAction SilentlyContinue
Get-Command Get-ChildItem -All
```

`Get-Command` có thể tìm alias, function, cmdlet, script và application. Nếu yêu cầu là executable native, cần phân biệt `CommandType = Application` với alias hoặc function có cùng tên:

```powershell
$tool = Get-Command -Name 'python' -CommandType Application -ErrorAction SilentlyContinue
if ($null -eq $tool) {
    Write-Error 'Native python executable not found'
}
```

Lệnh `Get-Command` có thể còn bị ảnh hưởng command discovery, autoloading và phiên bản PowerShell; không coi `CommandType Application` là kiểm tra package/import dependencies.

### 4.4. CMD: `where.exe`

```bat
@echo off
where.exe python.exe >nul 2>nul
if errorlevel 1 (
    echo python.exe not found on lookup path 1>&2
) else (
    echo python.exe candidate found
)
```

`where.exe` tìm executable files theo cơ chế Windows/`PATH`/`PATHEXT` và các quy tắc của nó, không kiểm tra CMD builtins hay mọi alias của shell. Một candidate được tìm thấy không khẳng định interpreter chạy được.

### 4.5. Kiểm tra công cụ được chọn trong **process của job**

Developer thấy `jq` ở terminal, nhưng cron/CI chạy shell khác với PATH tối giản. Vì vậy, chạy `command -v` tại interactive terminal không chứng minh binary được job dùng. Đặt chẩn đoán trong môi trường của chính runner/job, chỉ với những giá trị không nhạy cảm.

## 5. `PATH` và các nguyên nhân “công cụ có cài nhưng không tìm thấy”

`PATH` liệt kê các directory để shell/launcher tìm executable khi gọi command bằng tên.

```sh
# Chỉ xem cách command được giải quyết:
command -v git
command -v sed
```

Lỗi có thể đến từ:

1. Executable chưa được cài trong môi trường chạy thực.
2. Executable có nhưng directory không thuộc PATH.
3. PATH bị shell profile, script, service hoặc container entrypoint ghi đè.
4. Executable có tên khác trên OS khác, ví dụ `python3` và `python`.
5. Một alias, function hoặc shim ưu tiên hơn executable mong đợi.
6. Windows có `PATHEXT`, executable suffix và đường dẫn khác Unix.
7. Tool chỉ có ở host, không nằm trong image/container.
8. Một CI step cài tool nhưng step/job khác chạy ở runner tách biệt.

### 5.1. Test trên PATH thực tế

Một dependency check tốt đo environment của process sẽ chạy command, sau khi mọi setup/activation đã hoàn tất và **trước khi thao tác có side effect**.

### 5.2. Không thêm current directory vào PATH để “chữa” mọi lỗi

Một directory writable bởi untrusted user đứng trước PATH có thể khiến command cùng tên được chạy ngoài ý định. Hãy dùng executable path rõ, version pinning và package source được quản lý.

### 5.3. Không sửa PATH toàn hệ để tạo negative test

Để thử thiếu công cụ, dùng isolated shell/container/test harness với PATH riêng **chỉ cho process thử**, không chỉnh `/etc/profile`, Windows Machine PATH hoặc registry. Một test thất bại không nên làm hỏng môi trường của các job khác.

## 6. Exit status và thông báo lỗi không phải một thứ

Trong POSIX-like shells, command thường trả numeric exit status; `0` thường là success, nonzero theo contract. Stderr là stream dành cho diagnostics nhưng không tự xác định status.

```sh
sh -c 'printf "diagnostic only\n" >&2; exit 0'
printf 'exit=%s\n' "$?"
```

Command trên in stderr nhưng trả `0`. Ngược lại:

```sh
sh -c 'exit 7'
status=$?
printf 'exit=%s\n' "$status"
```

Command thứ hai không cần in chữ “error” mà vẫn trả nonzero. **Không test fail chỉ bằng cách tìm text trên stderr**.

### 6.1. `$?` chỉ phản ánh command vừa hoàn thành

```sh
sh -c 'exit 7'
status=$?  # lưu ngay
printf 'status=%s\n' "$status"
```

Nếu chen `echo`, `printf` hoặc một command khác trước khi lưu `$?`, biến status có thể bị thay.

### 6.2. Exit code theo quy ước phổ biến của shell

Nhiều POSIX-like shells (ví dụ Bash) dùng:

| Code | Diễn giải thường gặp | Điều không được suy tuyệt đối |
| --- | --- | --- |
| `0` | Command báo thành công | Không bảo đảm output đúng schema |
| `1` | Lỗi chung hoặc trạng thái nghiệp vụ, tùy tool | Không phải mọi code 1 đều lỗi hệ thống |
| `2` | Một số tools dùng cho invalid usage | Không là chuẩn chung của mọi ứng dụng |
| `126` | Command được tìm thấy nhưng không thể invoke | Không nhất thiết chỉ là thiếu execute bit |
| `127` | Command không được tìm thấy hoặc không thể tìm interpreter | Có thể bị chính ứng dụng trả code 127 |
| `128 + N` | Một số shells biểu diễn kết thúc bởi signal N | Không nên giả định code giống mọi OS/runtime |
| `255` | Giá trị lỗi thường gặp trong SSH transport | Remote application cũng có thể exit 255 |

`126`/`127` là những quy ước quan trọng khi shell không thể thực thi command, nhưng **một chương trình chạy được hoàn toàn có thể chủ động exit 126 hoặc 127**. Chỉ dựa vào con số sẽ không phân biệt được lỗi launch với exit do ứng dụng tự trả.

### 6.3. Signal termination khác command-returned status

Nếu process bị kill hoặc timeout, shell có thể tạo code theo quy ước riêng, kèm stderr/signal data. Không gộp mọi nonzero vào “tool thiếu”. Với automation, kết quả có thể cần được phân loại thành lookup failure, launch failure, runtime failure, timeout và output validation failure.

### 6.4. Không nhầm “tool có mặt” với “option hợp lệ”

Một BSD `sed` có thể tồn tại và chạy, nhưng từ chối cú pháp `sed -i` của GNU. Một phiên bản `grep` có thể không hỗ trợ `-P`. Dependency guard nên kiểm tra **feature cần dùng** hoặc khai báo version/implementation rõ khi yêu cầu.

## 7. Phân loại “không tìm thấy” và “không thể chạy”

Xét ba tình huống:

| Tình huống | Shell tìm thấy command? | Điều cần kiểm thử |
| --- | --- | --- |
| Tên không nằm trong lookup path | Thường không | Missing dependency và thông báo fail-fast |
| File có nhưng không có quyền/không phải executable phù hợp | Có thể có path candidate | Launch failure, diagnostic, status |
| Wrapper chạy nhưng interpreter/runtime bên trong thiếu | Wrapper có thể có | Dependency của dependency, interpreter path |

### 7.1. Khi thiếu command thật

```sh
# Tên sentinel để thử, không phải tên công cụ thực:
if command -v __missing_tool_for_lesson_7f4a__ >/dev/null 2>&1; then
    printf 'sentinel unexpectedly exists; choose another name\n' >&2
else
    printf 'missing-command branch reached\n'
fi
```

Dùng tên ít khả năng trùng **chưa đủ tạo môi trường biệt lập tuyệt đối**; test nên xác minh tên không tồn tại rồi mới kỳ vọng nhánh thiếu. Cách nghiêm ngặt hơn là kiểm soát lookup environment trong test harness.

### 7.2. File tồn tại nhưng bị từ chối thực thi

Các nguyên nhân thường gặp: thiếu execute permission trên Unix, executable không phù hợp kiến trúc, denied ACL trên Windows, filesystem `noexec`, shebang interpreter không có, dynamic loader không tìm được, policy/App Control từ chối hoặc bị block bởi security product.

**Không** dùng `chmod -x` trên một executable hệ thống để test. Hãy tạo fixture riêng trong thư mục tạm của test, thay permission chỉ trên fixture đó, xác minh child trả error và dọn sạch theo cơ chế test runner.

### 7.3. Shebang interpreter thiếu có thể trông như file script không tồn tại

Ví dụ `#!/missing/interpreter` trong một file script có thể khiến OS không launch script do đường dẫn interpreter không tồn tại. Người xem thấy file script vẫn có, nhưng shell báo “not found” hoặc lỗi liên quan. Vì vậy không kết luận ngay script chưa cài; cần kiểm tra **shebang bytes, line endings (LF/CRLF), interpreter path và quyền**.

### 7.4. Trường hợp shared libraries/DLLs

Một executable có thể tồn tại, có quyền chạy và đúng architecture nhưng thất bại khi dynamic linker không tìm thấy thư viện. Đây là **launch/runtime dependency failure**, không đơn thuần là lỗi command lookup. Cần chẩn đoán bằng tools phù hợp và quyền được phép; không chạy thử binary không đáng tin với quyền cao chỉ để xem `ldd`/logs.

### 7.5. Race condition giữa check và invoke

`command -v tool` thành công tại thời điểm T1, nhưng T2 executable có thể bị xóa hoặc thay. Kiểm tra trước **giúp fail sớm** chứ không thay việc kiểm tra status của invocation thật. Với job nhạy cảm, path/toolchain nên thuộc directory có quyền quản lý rõ.

## 8. Một dependency guard cho POSIX shell

Mẫu này chỉ kiểm tra khả năng shell giải quyết tên command:

```sh
require_command() {
    if [ "$#" -ne 1 ]; then
        printf 'require_command: expected one name\n' >&2
        return 2
    fi
    if command -v "$1" >/dev/null 2>&1; then
        return 0
    fi
    printf 'Required command not found: %s\n' "$1" >&2
    return 127
}

if ! require_command awk; then
    printf 'Cannot continue: awk is required\n' >&2
    exit 1
fi
```

Mẫu có ý nghĩa khi command là **dependency bắt buộc**. Trong test, chọn tên sentinel để kiểm tra nhánh lỗi và sử dụng `if` để bắt status mà không phụ thuộc vào `set -e`.

### 8.1. Hàm có thể nhận alias/function, không chỉ binary

`command -v` có thể trả thành công cho shell builtin hoặc function. Nếu ứng dụng yêu cầu **một external executable cụ thể** và không chấp nhận function, cần xác minh resolved command type bằng cơ chế shell đích và triển khai binary path được quản lý. Không dùng `command -v` làm bằng chứng tuyệt đối về provenance.

### 8.2. Không chỉ check name, check feature

Nếu ứng dụng cần GNU `date -d` hoặc `grep -P`, `command -v date` và `command -v grep` không chứng minh options được hỗ trợ. Dùng **version/feature contract** đã pin, hoặc feature probe an toàn trên input giả, với expected output và exit code.

### 8.3. Thông báo lỗi có hướng dẫn hành động

```text
ERROR: required tool 'jq' is unavailable in this job environment.
Check runner image, PATH, or provision dependencies during managed setup.
No deployment action was started.
```

Không tự cài package bằng quyền admin khi script chạy production; dependency provisioning thuộc image/setup được quản lý.

### 8.4. Guard chạy trước side effects

Nếu báo cáo cần `jq` để validate JSON, tốt hơn phát hiện thiếu tool trước khi upload/deploy, thay vì tạo dữ liệu dở rồi mới gặp `jq: command not found`. Vẫn phải kiểm tra invocation thực vì lỗi có thể xuất hiện **sau** guard.

## 9. Khi nào chọn fail-fast, fallback, skip hay retry?

| Tình huống | Phương án thường phù hợp | Điều cần kiểm thử |
| --- | --- | --- |
| Thiếu validator bắt buộc | Fail-fast | Không có publish/side effect |
| Thiếu formatter chỉ để preview | Skip có giải thích | Output chính vẫn đúng |
| Tool A thiếu, tool B cùng contract | Fallback được kiểm chứng | Output/schema đồng nhất |
| Lỗi mạng tạm thời | Retry giới hạn | Không nhân đôi side effect |
| Syntax/permission denied | Fail-fast, sửa cấu hình | Không retry vô hạn |
| Tool trả dữ liệu rỗng hợp lệ | Chấp nhận theo nghiệp vụ | Empty không bị coi là crash |
| Runtime báo parse error | Fail có diagnostic | Không im lặng bỏ dữ liệu sai |

### 9.1. Fallback phải tương đương về nghĩa

`curl` và `wget` có flags/status/cert handling khác. `sed` GNU và BSD có `-i` khác. `python3` và `python` có thể chọn versions/dependencies khác. Không tự fallback chỉ dựa trên tên command thay thế.

### 9.2. Retry không chữa được dependency bị thiếu

Chạy lại `jq` mười lần trên runner không có `jq` không giúp. Với lỗi launch, syntax hay permission, cần sửa environment trước. Chỉ retry failure modes **transient** với số lần/deadline có giới hạn.

### 9.3. Retry có thể nhân đôi side effects

Nếu tool đã ghi dữ liệu ở remote rồi mất kết nối trước khi trả status, retry có thể gửi lại operation. Khi có tác động nghiệp vụ, dùng idempotency key, checkpoint, query state hoặc transaction policy.

## 10. Kiểm thử status thực mà không tạo lỗi hệ thống

Dùng fake command được thực thi như một `sh -c` child:

```sh
sh -c 'exit 0'
printf 'success exit=%s\n' "$?"

sh -c 'exit 9'
printf 'failure exit=%s\n' "$?"
```

Không có thao tác xóa/sửa file. Chúng cho phép test khi child trả status đã biết, nhưng **không giả lập đầy đủ** missing interpreter, signal, permission denied hoặc timeout.

### 10.1. Một lệnh với stdout/stderr riêng

```sh
sh -c 'printf "data\n"; printf "diagnostic\n" >&2; exit 7'
status=$?
printf 'exit=%s\n' "$status"
```

Trong harness, capture stdout và stderr **riêng** để kiểm contract. Nếu gộp streams qua `2>&1`, thông tin nguồn mỗi dòng bị mất, parser có thể đọc diagnostic như data.

### 10.2. Không đọc status sau lệnh khác

```sh
sh -c 'exit 7'
printf 'some log\n'
status=$?   # status của printf, không phải exit 7
```

Đây là lỗi thường khiến test không phát hiện child fail.

### 10.3. App có thể cố ý trả 126/127

```sh
sh -c 'exit 127'
status=$?
```

`127` ở ví dụ được child **cố ý trả**, không phải shell không tìm thấy command. Nếu cần phân biệt nguyên nhân chi tiết, phải có structured diagnostics hoặc phân loại tại launcher, không chỉ numeric status.

## 11. Assertion rõ ràng trong POSIX shell

Mẫu kiểm một command được kỳ vọng thất bại:

```sh
if sh -c 'exit 7'; then
    printf 'FAIL: expected nonzero exit\n' >&2
    exit 1
else
    status=$?
    if [ "$status" -eq 7 ]; then
        printf 'PASS: expected exit=7\n'
    else
        printf 'FAIL: expected 7, got %s\n' "$status" >&2
        exit 1
    fi
fi
```

Trong `else`, `$?` là status của **condition command vừa thất bại**. Pattern này giúp test đường lỗi mà không phụ thuộc `set -e`.

### 11.1. Kiểm “một lỗi bất kỳ” hay “đúng lỗi dự kiến”?

Nếu chỉ assert `status != 0`, test có thể PASS khi harness sai cú pháp thay vì dependency thực sự thiếu. Tốt hơn:

- Xác nhận precondition: tên tool thực sự không tồn tại trong test environment.
- Xác nhận diagnostic/error identifier được thiết kế cho missing dependency.
- Xác nhận không có output/publish sai.
- Xác nhận script không tự retry hoặc fallback trái contract.

### 11.2. Không phụ thuộc text lỗi tiếng Anh tuyệt đối

`command not found`, `No such file`, `Permission denied` thay đổi theo shell, locale, OS/version. Nếu ứng dụng do bạn kiểm soát, đặt **error identifier** ổn định rồi assert; nếu là chương trình bên ngoài, kết hợp exit/side effects và diagnostic matching đã kiểm chứng trong target runtime.

### 11.3. “Expected failure” vẫn làm test PASS

Child được cố ý cho exit `7`; test harness **phải exit 0** nếu hành vi khớp kỳ vọng, nonzero khi bất ngờ thành công hoặc trả loại lỗi khác. Không nhầm **exit của system under test** với **exit của bài test**.

## 12. `set -e` không thay assertion đường lỗi

Trong nhiều shell scripts có:

```sh
set -e
```

Ý định là dừng khi một số commands thất bại, nhưng behavior phụ thuộc ngữ cảnh: `if`, `while`/`until`, các nhánh `&&`/`||`, pipelines, subshells, functions và command substitutions.

### 12.1. Test expected failure bằng `if`

```sh
set -e
if sh -c 'exit 8'; then
    printf 'unexpected success\n' >&2
    exit 1
else
    status=$?
    printf 'expected failure, code=%s\n' "$status"
fi
```

Command thất bại trong `if` condition thường không khiến `set -e` thoát theo các quy tắc thông dụng. Đây là pattern phù hợp hơn gọi lệnh trần rồi hy vọng harness còn chạy để assert.

### 12.2. `if ! tool` có thể làm mất status gốc

```sh
if ! sh -c 'exit 7'; then
    printf 'inverted status=%s\n' "$?"
fi
```

Trong thân `then`, `$?` thường là `0` vì `!` đã đảo result. Muốn status thực, dùng `if tool; then ... else status=$?; ... fi` hoặc capture trực tiếp trong context được kiểm soát.

### 12.3. `|| true` có thể che lỗi

```sh
# Anti-pattern nếu validation là bắt buộc:
# validator input.json || true
```

Sau `|| true`, compound list có thể báo success dù validator fail. Có các tình huống intentionally ignore error là đúng, nhưng phải nêu rõ **loại lỗi được bỏ qua**, ghi diagnostic và không bỏ qua lỗi quan trọng.

### 12.4. `set -e` và shell function có sắc thái

Khi function được dùng như condition của `if func; then ...`, behavior `errexit` **bên trong** function có thể khác so với gọi function độc lập. Không coi “một dòng set -e ở đầu script” là cách bắt mọi failure; với các bước quan trọng hãy propagate status tường minh.

### 12.5. `set -u` không phát hiện biến chưa export

`set -u` có thể báo khi expand biến unset trong một số ngữ cảnh. Nhưng biến shell đã set mà **chưa export** vẫn đọc được ở parent. Muốn kiểm inheritance, phải dùng child thực tế.

## 13. Pipelines: stage lỗi, pipeline lại báo thành công

```sh
sh -c 'exit 7' | cat
printf 'pipeline exit=%s\n' "$?"
```

Trong POSIX shell truyền thống, exit của pipeline mặc định thường là status **command cuối**; `cat` trả `0` dù stage đầu thất bại.

### 13.1. Bash `pipefail`

```bash
set -o pipefail
sh -c 'exit 7' | cat
status=$?
printf 'pipeline with pipefail=%s\n' "$status"
```

Trong Bash, `pipefail` làm status pipeline là status của command thất bại **ở bên phải cuối cùng** hoặc `0` nếu không có command nào thất bại. Nó không tự mô tả lỗi xảy ra ở stage nào.

### 13.2. `pipefail` không phải hợp đồng chung mọi POSIX sh

Các shells có mức hỗ trợ và semantics khác nhau. Nếu script yêu cầu Bash-specific `pipefail`, dùng shebang/interpreter Bash rõ và test với phiên bản hỗ trợ; đừng chuyển sang `/bin/sh` chỉ vì file có đuôi `.sh`.

### 13.3. `PIPESTATUS` của Bash phải được lưu ngay

```bash
false | true
codes=("${PIPESTATUS[@]}")
printf 'left=%s right=%s\n' "${codes[0]}" "${codes[1]}"
```

`PIPESTATUS` ghi trạng thái từng command trong pipeline gần nhất. Assignment copy array phải diễn ra ngay sau pipeline trước các lệnh khác có thể thay thông tin. Mẫu này là Bash-specific và không portable sang POSIX `sh` hoặc PowerShell.

### 13.4. Pipeline ẩn lỗi trong command substitution

```bash
# Không nhìn mỗi output và suy pipeline thành công:
# data=$(producer | parser)
```

Cần xem pipeline status, `pipefail` nếu shell hỗ trợ và validation của output. Behavior `errexit` trong substitution còn phụ thuộc Bash POSIX mode/`inherit_errexit` và shell version.

### 13.5. `grep` không match không nhất thiết là sự cố

```sh
printf '%s\n' alpha beta | grep -F gamma
status=$?
```

Với `grep`, code `1` thường nghĩa không có match. Nếu đó là kết quả nghiệp vụ hợp lệ, xử lý trong `if`/`case`, không để `set -e` biến nó thành fail không mong muốn.

## 14. Stderr, stdout và dữ liệu máy đọc

### 14.1. Không trộn diagnostics vào JSON/CSV

```sh
# Mẫu conceptual, tool là ứng dụng bạn kiểm soát:
# app --json > result.json 2> error.log
```

Khi phải lưu output, cần quan tâm thư mục đích, permissions, filenames và cleanup. Test cần xác minh **exit code + stdout schema + stderr contract**, không chỉ file tồn tại.

### 14.2. Stderr có nội dung không nhất thiết là failure

Một lệnh có thể in warning rồi exit `0`. Một số tools in progress trên stderr. Chỉ xem `[ -s error.log ]` để fail là không đủ nếu contract cho phép warnings.

### 14.3. Exit nonzero mà stderr rỗng vẫn là failure

Nếu child crash hoặc chỉ exit nonzero mà không in diagnostic, harness phải phát hiện từ status. Không viết test chỉ `grep -qi error error.log`.

### 14.4. ANSI color, locale và wrapping

Error text có thể có escape sequences, ngôn ngữ bản địa hóa, đường dẫn khác và wrapping theo TTY. Khi automation cần parse, dùng error identifiers/schema hoặc tách machine output; không dựa vào việc terminal in chữ đỏ.

### 14.5. Encoding cũng có thể là nguyên nhân giả

PowerShell native output, Windows console code page và file UTF-8/UTF-16/BOM có thể khiến diagnostic hiển thị sai ký tự. Đừng suy command “không tìm thấy” chỉ vì parser log đọc sai encoding; xem raw bytes khi được phép và xác định decoding contract.

## 15. Không làm mất error code khi logging

### 15.1. Bash/POSIX

```sh
if sh -c 'exit 11'; then
    printf 'step succeeded\n'
else
    status=$?
    printf 'step failed with status=%s\n' "$status" >&2
    exit "$status"
fi
```

Nếu đây là critical step và policy muốn propagate status, `exit "$status"` sau khi log bảo đảm caller nhận nonzero. Nếu có nhiều stages, nên quyết định status cuối theo business contract, không thay lỗi gốc bằng success của logger.

### 15.2. Tránh `exit 0` trong cleanup trap khi bước chính fail

```sh
# Anti-pattern:
# trap 'echo cleaning; exit 0' EXIT
```

Một cleanup/trap có thể vô tình ghi đè status thất bại. Khi viết trap, preserve status và cleanup failure một cách có chủ đích; tránh một `exit 0` unconditional.

### 15.3. Không dùng `echo ... | grep ...` như diagnostic thay status

Một program có thể in “success” rồi fail bước khác. Test nên dựa trên error code/schema/side effects từ đúng command và không thay bằng một grep trên text log của process khác.

## 16. Thiết kế fake command/stub để tiêm lỗi

**Stub** là công cụ giả do test kiểm soát, có thể trả exit code/stream/data theo từng scenario. Mục đích là test logic của wrapper mà không cần làm hỏng system utility thật.

### 16.1. Stub bằng shell function

```sh
fake_tool() {
    case "$1" in
        ok)
            printf 'id=42\n'
            return 0
            ;;
        fail)
            printf 'simulated failure\n' >&2
            return 9
            ;;
        empty)
            return 0
            ;;
        *)
            return 2
            ;;
    esac
}

if fake_tool fail; then
    printf 'FAIL: expected error\n' >&2
else
    status=$?
    [ "$status" -eq 9 ] || exit 1
    printf 'PASS: failure was handled\n'
fi
```

Đây là một **function trong cùng shell**, phù hợp để test logic phân nhánh nhưng không giả lập executable lookup, file permission hoặc native process behavior.

### 16.2. Stub không kiểm tra được mọi thứ

Một shell function có thể bỏ qua khác biệt giữa `execve`, loader, executable arguments và process environment. Với integration tests, dùng một executable/script stub trong sandbox, qua **cùng launcher** và filesystem permissions như production.

### 16.3. Không đặt tên stub trùng công cụ thật trên PATH toàn máy

Không tạo file `rm`/`git`/`sudo` giả trong thư mục chung, không prepend untrusted workspace vào global PATH. Chỉ inject bằng test-specific launcher hoặc private temporary directory được quản lý và cleanup chính xác.

### 16.4. Tiêm lỗi theo giai đoạn

| Scenario stub | Output/status | Điều muốn quan sát |
| --- | --- | --- |
| Missing tool | Không resolve command | Dependency guard fail-fast |
| Fail at startup | Không launch được | Diagnostic khác runtime failure |
| Exit 9, stderr có text | `9`, warning | Caller propagate nonzero |
| Exit 9, stderr rỗng | `9`, không text | Không phụ thuộc grep error text |
| Exit 0, output rỗng | `0`, empty | Empty-data policy |
| Exit 0, invalid schema | `0`, malformed | Data validation fail |
| Exit 0, warning stderr | `0`, warning | Không fail do stderr đơn thuần |
| Timeout | Quá deadline | Cleanup/cancel/report |
| Partial side effect rồi fail | Nonzero, output một phần | Rollback/idempotency |
| Exit 127 intentional | `127` do app tự trả | Không phân loại nhầm missing tool |

## 17. Fixture executable trong thư mục tạm riêng

Với integration test, cần một process thực có thể trả exit code đã chọn. Đoạn Bash/POSIX-like sau dùng `mktemp -d` phổ biến trên GNU/BSD, nhưng **không phải một bảo đảm POSIX cho mọi hệ**.

```sh
# Chỉ chạy trong sandbox test cho phép tạo/xóa fixture.
tmp=$(mktemp -d) || exit 1
case "$tmp" in
    ''|/|.) printf 'unsafe temporary path\n' >&2; exit 1 ;;
esac

cleanup_fixture() {
    # Chỉ xóa đúng tệp do test này tạo; không xóa đệ quy.
    [ ! -f "$tmp/mocktool" ] || rm -f "$tmp/mocktool"
    rmdir "$tmp" 2>/dev/null || :
}
trap 'cleanup_fixture' 0

printf '#!/bin/sh\nexit 23\n' > "$tmp/mocktool" || exit 1
chmod 700 "$tmp/mocktool" || exit 1

if "$tmp/mocktool"; then
    printf 'FAIL: unexpected success\n' >&2
    exit 1
else
    status=$?
    [ "$status" -eq 23 ] || exit 1
    printf 'PASS: stub returned 23\n'
fi
```

Các thao tác tạo, đổi mode và dọn file **chỉ** tác động vào thư mục mới do `mktemp` cung cấp. Nếu script chạy trong môi trường yêu cầu chính sách temporary directory riêng, hãy dùng fixture API của test framework. Đừng sao chép một ví dụ cleanup vào production mà chưa kiểm tra quyền và tính duy nhất của đường dẫn.

### 17.1. Đặt stub trên PATH của child, không sửa PATH toàn máy

Trong ví dụ trên, sau khi tạo `mocktool`:

```sh
# Chỉ mô tả phép thử, biến tmp phải đến từ fixture đã xác minh:
# PATH="$tmp" /bin/sh -c 'mocktool'
```

`PATH="$tmp"` trong invocation này áp cho **child shell**, không sửa PATH persistent của hệ. Việc child dùng executable trong directory riêng cho phép kiểm nhánh logic xử lý status 23 qua command lookup, nhưng `/bin/sh` phải tồn tại trên platform đích.

### 17.2. Test “không executable”

Bạn có thể dùng **một fixture khác** không có execute bit trên Unix, để xác nhận command không được chạy và caller báo lỗi. Nhưng không chỉ assert một status cố định trên mọi shell/FS/policy: command lookup có thể bỏ qua file không executable, trả permission denied hoặc behavior khác.

### 17.3. Khi test cleanup thất bại

Nếu fixture còn file khác, `rmdir` có thể thất bại; test không nên âm thầm xóa đệ quy thư mục không chắc thuộc mình. Dùng lifecycle/teardown của test framework, chỉ dọn những paths đã được tạo và ghi nhận cleanup errors khi ảnh hưởng tính độc lập của test sau.

### 17.4. Tests phải có teardown ngay cả khi assertion fail

`trap ... 0` chạy khi shell kết thúc theo ngữ cảnh thích hợp. Nhưng nếu process bị kill cứng, máy crash hoặc job bị hủy cưỡng bức, cleanup có thể không chạy. Runner nên có cơ chế dọn sandbox workspace riêng; không coi `trap` là bảo đảm tuyệt đối.

## 18. Tách unit tests, integration tests và end-to-end tests

| Cấp độ | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Unit test | Logic phân loại failure/status | Function stub trả 0, 7, 23 |
| Integration | Launcher và external executable thật | Fixture trên PATH riêng, test permission |
| Contract test | Output/exit schema của dependency thật | Tool `--version`/flags, JSON parser trên input giả |
| End-to-end | Hành vi job thật nhưng dữ liệu sandbox | Thiếu dependency làm dừng publish |
| Regression | Ngăn lỗi từng xảy ra tái phát | Missing tool trên runner BusyBox |
| Security negative | Chặn fallback/path không tin cậy | Đường PATH chứa writable untrusted directory bị từ chối |

### 18.1. Unit test có thể bỏ sót launch errors

Stub bằng shell function không tạo process mới, nên không kiểm tra được shebang, executable permissions, ABI, missing loader hoặc Windows DLL resolution. Muốn kiểm những lỗi ấy cần integration fixtures trên platform tương ứng.

### 18.2. Integration test có thể bỏ sót kết quả nghiệp vụ

Một stub `mocktool` trả đúng `23` chỉ chứng minh script bắt status, không chứng minh workflow rollback file upload, release artifacts hoặc không gửi thông báo thành công. End-to-end test nên kiểm **hậu điều kiện** tại sandbox.

### 18.3. Đừng dùng production service để “test missing dependency”

Không uninstall `git` hoặc `jq` trên runner chung, không đổi system PATH và không chmod executable hệ thống. Dùng disposable container/VM/test runner hoặc một test-specific process environment.

### 18.4. Tests độc lập với máy developer

Một unit test mong `__missing_tool_for_lesson...` không tồn tại có thể bị trùng tên bất ngờ. Một integration test mong `python` có thể phụ thuộc PATH của workstation. Làm cho preconditions explicit, fail/skips có lý do khi môi trường không đáp ứng.

## 19. Kiểm “không có side effect” khi dependency thiếu

Một bước thất bại có thể vẫn tạo file, xóa trạng thái cũ hoặc upload một phần. Nếu chính sách yêu cầu **fail trước mọi thay đổi**, cần kiểm cả những kết quả phụ.

### 19.1. Cấu trúc một test nghiệp vụ

```text
GIVEN:
  - Job trong sandbox sạch
  - Validator bắt buộc được giả lập là missing
  - Destination/output workspace tách biệt

WHEN:
  - Chạy wrapper/pipeline theo đúng launcher

THEN:
  - Wrapper trả nonzero và một error identifier rõ
  - Không có artifact mới được publish
  - Không có network mutation trái phép
  - Log không chứa secret
  - Cleanup chỉ tác động fixture do test sở hữu
```

### 19.2. Missing optional tool có thể vẫn thành công

Nếu thiếu preview formatter, business contract có thể yêu cầu return `0` nhưng ghi log `PREVIEW_SKIPPED` và không tạo preview file. Test phải kiểm **sự hiện diện của output chính** và **sự vắng mặt hợp lệ của preview**, không bắt mọi missing tool thành fatal.

### 19.3. Partial files cần phân biệt temp và published output

Nếu bước transform ghi ra temporary file rồi fail, test nên xác định file tạm đã được cleanup hay giữ cho debugging theo policy. Quan trọng nhất: output cuối không được publish dưới tên “success” nếu validation chưa hoàn tất.

### 19.4. Không dùng timestamp đơn lẻ làm bằng chứng

File có thể tồn tại trước test hoặc cùng mtime granularity; test robust hơn bằng unique sandbox, hash/schema/content và trạng thái được ghi nhận trước/sau. Không dựa vào `test -f output` nếu file đó có thể là artifact cũ.

## 20. Kiểm tính hợp lệ của output khi process exit `0`

Một command thành công theo exit code nhưng đưa output sai có thể gây hỏng pipeline tiếp theo.

### 20.1. Rỗng hợp lệ hay thiếu dữ liệu?

```sh
sh -c 'exit 0'
```

Đối với một lệnh “kiểm tra điều kiện không match”, empty output có thể là hợp lệ. Đối với “xuất cấu hình bắt buộc”, empty output là failure nghiệp vụ. **Định nghĩa trước** để test không tùy tiện.

### 20.2. JSON parser phải xác thực schema, không chỉ syntax

Một output `{}` là JSON hợp lệ nhưng thiếu trường `items` nếu hợp đồng yêu cầu. Validation nên kiểm property/type/range và các constraints, không chỉ parse được JSON. Nếu cần `jq`, test cả trường hợp `jq` thiếu, trả lỗi parsing và nhận JSON thiếu field.

### 20.3. STDERR không được làm ô nhiễm machine output

```sh
sh -c 'printf "42\n"; printf "warning\n" >&2; exit 0'
```

Nếu downstream chỉ đọc stdout như số, test nên coi stdout `42` là dữ liệu, stderr warning là diagnostic theo chính sách. Nếu các streams bị gộp trước parser, workflow có thể parse sai dù command trả success.

### 20.4. Exit code không thay data integrity

Một network download tool có thể báo thành công theo contract của nó nhưng file bị thiếu checksum mong đợi, hoặc một chuyển đổi file bị mất encoding. Khi có yêu cầu độ tin cậy cao, test thêm checksum/length/schema/semantics theo application contract.

## 21. PowerShell: command discovery và lỗi cmdlet

Trong PowerShell, command có thể là alias/function/cmdlet/script/native executable. Cách kiểm tra “tool có hay không” phải xác định **loại command được mong đợi**.

### 21.1. Kiểm native executable cụ thể

```powershell
$toolName = 'git'
$found = Get-Command -Name $toolName -CommandType Application -ErrorAction SilentlyContinue

if ($null -eq $found) {
    Write-Error "Required native executable '$toolName' not found"
    exit 2
}
```

Đây là **presence check**, không chứng minh `git` chạy được hoặc đúng version. Khi cần chọn một binary đáng tin cậy, xác minh `$found.Source`/path/version/provenance và directory permissions theo policy.

### 21.2. Kiểm cmdlet và alias khác native tool

```powershell
Get-Command -Name ls -All -ErrorAction SilentlyContinue
Get-Command -Name Get-ChildItem -CommandType Cmdlet
```

`ls` có thể là alias của `Get-ChildItem`; không chạy `ls --color=auto` rồi mong hành vi GNU. Với cross-platform scripts, viết tên command đầy đủ và pin platform/dependency khi cần.

### 21.3. Cmdlet có terminating và non-terminating errors

```powershell
try {
    Get-Item -LiteralPath './file-not-in-fixture' -ErrorAction Stop | Out-Null
    throw 'Expected failure did not occur'
}
catch [System.Management.Automation.ItemNotFoundException] {
    Write-Output 'PASS: missing item produced the expected exception type'
}
```

Loại exception thực có thể khác theo cmdlet/provider/phiên bản; test cần pin target runtime và xử lý không match type. `-ErrorAction Stop` chuyển **non-terminating errors** thành terminating error để catch xử lý, không bảo đảm mọi exception sẽ đúng một loại. Đừng để `catch` chung ghi “PASS” cho mọi lỗi bất kể nguyên nhân.

### 21.4. Không suy mọi stderr có nghĩa cmdlet failure

PowerShell có nhiều streams (success, error, warning, verbose, debug, information), khác model hai stream điển hình của chương trình native. Khi test, chọn đúng stream/error handling và làm rõ output là objects hay text.

## 22. PowerShell: native executable exit code

PowerShell cung cấp:

- `$LASTEXITCODE`: mã thoát của native executable gần nhất theo những quy tắc áp dụng.
- `$?`: Boolean success indicator của lệnh/pipeline gần nhất theo PowerShell semantics.
- `$ErrorActionPreference` và preference variables khác: ảnh hưởng cách errors của PowerShell được xử lý.
- Một số tính năng PowerShell 7+ liên quan native command error handling; chúng thay đổi theo version/settings.

### 22.1. Kiểm native exit ngay sau invocation

```powershell
# Minh họa trên host có sẵn native executable được tin cậy:
& $env:ComSpec /D /C "exit /B 7"
$code = $LASTEXITCODE

if ($code -ne 7) {
    throw "FAIL: expected native exit=7, got $code"
}
Write-Output 'PASS: native process returned 7'
```

`ComSpec` là biến thường có trên Windows và thường trỏ tới `cmd.exe`. Ví dụ này **chỉ dành cho Windows**, không cho PowerShell trên Linux/macOS; trước khi thử cần xác minh `$env:ComSpec`/executable được tin cậy.

### 22.2. `$LASTEXITCODE` có thể đã cũ

Một cmdlet chạy sau native executable không nhất thiết đặt lại `$LASTEXITCODE` như một native invocation mới. Đừng đọc `$LASTEXITCODE` rất lâu sau lệnh cần kiểm, hoặc giả định biến luôn có giá trị trong mọi phiên PowerShell.

### 22.3. `$?` không thay numeric status

```powershell
# Sau native invocation, lưu exit code ngay:
# & 'C:\Tools\report.exe' '--check'
# $code = $LASTEXITCODE
```

Dùng numeric status khi application contract quy định mã lỗi cụ thể. Boolean `$?` chỉ cho biết thành công/thất bại theo semantics PowerShell, không phân biệt lỗi `7`, `23` hay `127`.

### 22.4. Preference khác nhau theo phiên bản PowerShell

Trên một số PowerShell 7.x versions/settings, `$PSNativeCommandUseErrorActionPreference` ảnh hưởng cách native nonzero exit được báo như errors; Windows PowerShell 5.1 có behavior khác. Không viết test dựa vào việc một native exit `7` **luôn** phát sinh catchable exception; phải kiểm đúng runtime/preference và lưu `$LASTEXITCODE`.

## 23. Test PowerShell cho lỗi không tìm thấy

### 23.1. Phát hiện thiếu tool bằng precondition rõ

```powershell
$name = '__missing_tool_for_lesson_7f4a__'
$existing = Get-Command -Name $name -ErrorAction SilentlyContinue
if ($null -ne $existing) {
    throw "Test precondition failed: $name already exists"
}
Write-Output 'PASS: missing-tool precondition is satisfied'
```

Tên sentinel giả không đảm bảo vĩnh viễn không trùng; phép kiểm trước giúp test không đưa ra kết luận sai.

### 23.2. Dùng error classification thay vì chuỗi localized

Nếu test gọi trực tiếp một tên command không tồn tại, PowerShell có thể tạo `CommandNotFoundException`; thông điệp đầy đủ thay đổi theo locale/host. Khi code production do bạn kiểm soát, thường tốt hơn dùng `Get-Command` với `-ErrorAction Stop`/exception handling phù hợp rồi đưa ra error ID ổn định của ứng dụng.

### 23.3. Dùng mock trong Pester khi có framework

Pester là framework kiểm thử PowerShell hỗ trợ mocking/expectations theo phiên bản. Khi dự án đã pin Pester, có thể mock function gọi external utility rồi kiểm error path; nhưng test stub **không thay integration test** cho process/argv/PATH và native status.

### 23.4. Không import module chưa được review để test lỗi

PowerShell `Import-Module` có thể chạy code của module. Nếu tình huống là “module không tồn tại”, dùng discovery/fixture/module path test đã quản lý; không tải/import module lạ từ Internet chỉ để tạo testcase.

## 24. Windows CMD: `where.exe`, `ERRORLEVEL` và `exit /B`

CMD có builtins, external executables và batch scripts với cơ chế lỗi khác Unix shell.

### 24.1. Kiểm thiếu một Windows executable

```bat
@echo off
setlocal
where.exe __missing_tool_for_lesson_7f4a__.exe >nul 2>nul
if errorlevel 1 (
    echo PASS: lookup did not find the sentinel
) else (
    echo FAIL: sentinel unexpectedly exists 1>&2
    exit /B 1
)
exit /B 0
```

Đây là precondition check cho tên giả. `where.exe` tìm filesystem candidates, không chứng minh application có thể chạy hoặc batch builtin được hỗ trợ. Không cần cài hay xóa executable thật.

### 24.2. `if errorlevel N` có nghĩa “ít nhất N”

Trong CMD, `if errorlevel 1` thường đúng khi exit status gần nhất **lớn hơn hoặc bằng 1**, không có nghĩa chính xác bằng 1. Nếu cần kiểm một code chính xác, lưu `%ERRORLEVEL%` ngay rồi so sánh phù hợp.

### 24.3. Kiểm native child exit

```bat
@echo off
setlocal
cmd.exe /D /C "exit /B 7"
set "child_code=%ERRORLEVEL%"

if not "%child_code%"=="7" (
    echo FAIL: expected exit 7, got %child_code% 1>&2
    exit /B 1
)
echo PASS: expected exit 7
exit /B 0
```

`/D` giảm ảnh hưởng AutoRun registry commands trong child `cmd.exe`, và `/C` chạy command rồi kết thúc. Mẫu dùng `exit /B` để không đóng session gọi khi đang chạy trong batch thích hợp; không test `exit` không có `/B` trong CMD terminal còn đang sử dụng.

### 24.4. Percent expansion trong block

```bat
@echo off
set "child_code=old"
(
    set "child_code=new"
    echo %child_code%
)
```

`%child_code%` có thể được expand **lúc CMD parse cả block**, nên in `old`. Đây là vấn đề thời điểm expansion, không phải child không trả status. Với delayed expansion `!child_code!`, cần hiểu rủi ro ký tự `!` trong input.

### 24.5. CMD command-not-found không có một code portable kiểu POSIX

CMD thường trả một mã như `9009` trong nhiều trường hợp không tìm thấy command, nhưng không coi `9009` là chuẩn chung cho mọi launcher, batch/PowerShell/Windows API hoặc mọi môi trường. Quan sát error category qua lookup đã kiểm tra và app-level contract thay vì khẳng định mọi missing command có numeric code cố định.

### 24.6. `%ERRORLEVEL%` có thể bị shadow bằng environment variable

Trong CMD, `ERRORLEVEL` là một tên đặc biệt gắn với command status khi không bị shadow bởi một environment variable cùng tên theo những điều kiện cụ thể. Một test harness không nên tự `set ERRORLEVEL=...` rồi kỳ vọng `%ERRORLEVEL%` luôn phản ánh internal status. Khi cần kiểm, dùng batch environment sạch và `if errorlevel` theo ngữ cảnh.

## 25. Lỗi do quoting, globbing và argument passing

Không phải mọi lần “tool failed” đều là công cụ lỗi. Có thể shell đã truyền **arguments khác** với kỳ vọng.

### 25.1. Quote một đường dẫn chứa dấu cách

```sh
# Minh họa:
# report_tool --input "$file_path"
```

Nếu thiếu quotes, `$file_path` có thể bị word splitting/pathname expansion trong POSIX shell, làm tool nhận nhiều operands và báo usage error. Trước khi kết luận tool không hỗ trợ option, xác minh argv boundaries trong test an toàn.

### 25.2. File bắt đầu bằng dấu `-`

Một filename `-report.json` có thể bị tool hiểu là option. Nếu tool hỗ trợ `--`, dùng dấu kết thúc options; hoặc dùng path có tiền tố `./` theo hợp đồng. Không test bằng cách xóa/sửa file thật.

### 25.3. PowerShell native argument passing khác cmdlet binding

PowerShell truyền objects/strings và có quy tắc native argument serialization thay đổi giữa các versions; PowerShell 7.3+ có cải tiến native argument handling so với Windows PowerShell 5.1. Một command thất bại do quoting/argv khác không nhất thiết là “thiếu binary”. Với tool nhạy cảm, test các arguments chứa spaces, quotes, Unicode và empty strings trên runtime đích.

### 25.4. CMD special characters

`&`, `|`, `<`, `>`, `%`, `!` và dấu ngoặc có ý nghĩa với CMD parser. Nếu data được ghép thành `cmd /C ...` không đúng quoting, có thể tạo lỗi cú pháp hoặc injection. Tránh dựng shell command strings từ input chưa tin cậy; dùng API/process invocation truyền argv rõ khi có thể.

### 25.5. Globbing không match

`tool *.json` trong nhiều POSIX shells có thể truyền literal `*.json` khi không có match, trong khi Bash `nullglob`/`failglob` hoặc PowerShell/provider behavior khác. Test path không có match riêng với case tool không tồn tại. Một parser không tìm thấy file không phải lỗi thiếu executable.

### 25.6. Tách parser failure và runtime failure

Nếu tool có error exit, log redacted argv count/command ID, không log secret values. Test đảm bảo quoting đúng ở launcher; sau đó mới đo hành vi runtime. Không dùng `eval`/`Invoke-Expression` để “sửa quoting” với input chưa tin cậy.

## 26. Timeout, hang và process bị dừng khác exit nonzero

Một child không trả kết quả trong deadline không giống một child đã exit với code `7`.

### 26.1. Hợp đồng timeout nên rõ

- Connection timeout: không thể kết nối dependency/remote.
- Execution deadline: chương trình chạy quá thời gian cho phép.
- Idle timeout: không có progress/heartbeat trong khoảng thời gian cụ thể.
- Cancellation: caller yêu cầu dừng.
- Forced termination: process bị kill khi không hoàn tất graceful stop.

### 26.2. Không dùng `ConnectTimeout` để thay toàn bộ runtime deadline

Ví dụ với SSH, `ConnectTimeout` chủ yếu liên quan thiết lập kết nối; nó không bảo đảm remote command kết thúc trong một thời lượng tổng thể. Job scheduler/test runner cần deadline và cancellation riêng.

### 26.3. Chứng minh child đã dừng

Gửi signal hoặc gọi `Stop-Process` không tự chứng minh process và mọi descendants đã thoát. Khi test timeout, xác minh completion/reaping/wait theo runtime, cleanup resources và không còn work chạy dở ngoài sandbox.

### 26.4. Tránh test treo vô hạn

Không đưa một command `sleep` không có giới hạn vào CI test suite mà không có timeout của runner. Nếu cần stub “hang”, tạo deadline ngắn trong harness có cleanup và đảm bảo không còn background process sau test.

### 26.5. Timeout exit status không chung mọi tool

GNU `timeout` có conventions như code `124` trong một số trường hợp, nhưng không tồn tại trên mọi platform và có options ảnh hưởng status. PowerShell `WaitForExit`/jobs và Windows `taskkill` có semantics riêng. Không khẳng định “mọi timeout đều là 124”; quy định status theo test harness đang dùng.

## 27. Test việc propagate status qua wrapper và script

Một shell wrapper có thể gọi external tool nhưng vô tình trả status của lệnh log cuối.

### 27.1. Wrapper sai

```sh
# Anti-pattern minh họa:
# tool --check
# printf 'check finished\n'
# exit 0
```

Bước `tool` có thể fail nhưng wrapper vẫn luôn exit 0.

### 27.2. Wrapper có phân loại rõ

```sh
run_step() {
    if sh -c 'exit 13'; then
        printf 'step succeeded\n'
        return 0
    else
        status=$?
        printf 'step failed: %s\n' "$status" >&2
        return "$status"
    fi
}

if run_step; then
    printf 'FAIL: expected failure\n' >&2
    exit 1
else
    status=$?
    [ "$status" -eq 13 ] || exit 1
    printf 'PASS: wrapper preserved status=13\n'
fi
```

Ở đây `sh -c 'exit 13'` là stub tạo failure có kiểm soát. Test xác minh **wrapper** đã giữ numeric status, không chỉ xem log.

### 27.3. Case khi cleanup cũng fail

Nếu bước chính fail code `13` và cleanup fail code `5`, script phải có chính sách: giữ lỗi chính, báo kèm cleanup failure, hoặc chuyển thành một error code riêng cho job. Không im lặng ghi đè status của bước chính bằng success của `printf`.

### 27.4. Case bị signal/kill

Nếu wrapper không nhận được status bình thường vì process bị kill hoặc job timeout, test nên ghi failure category tương ứng; không biến nó thành `0` chỉ vì cleanup script/notification thành công.

### 27.5. Case pipeline stage khác nhau

Nếu wrapper chạy `producer | validator | publisher`, test từng stage fail: producer fail thì không được publish; validator fail thì không publish; publisher fail phải báo và xử lý partial state. `pipefail` có thể hỗ trợ nhưng không đủ nếu pipeline cho phép side effect đồng thời.

## 28. Kiểm tra shell syntax trước khi chạy nhưng đừng dừng ở đó

Trong Bash:

```bash
# Chỉ ví dụ trên script nằm trong sandbox và đã được review:
# bash -n ./script.sh
```

`bash -n` chủ yếu kiểm tra **cú pháp Bash**, không chạy logic script và không chứng minh external tools có sẵn hoặc flags hợp lệ. POSIX-like shells thường có `sh -n` nhưng không thống nhất mọi grammar/extensions. `shellcheck` (khi đã cài và phù hợp) hỗ trợ phát hiện nhiều anti-pattern shell, song static analysis không thay runtime negative tests.

### 28.1. Test dưới đúng interpreter

Một script dùng `[[ ... ]]`, Bash arrays hay `process substitution` có thể pass `bash -n` nhưng fail khi CI gọi `sh script.sh`, vì shebang bị bỏ qua. Đưa **command thực tế dùng trong CI** vào test contract.

### 28.2. File encoding và shebang cũng quan trọng

CRLF có thể khiến Unix shebang chứa ký tự `\r`; UTF-8 BOM đứng trước `#!` có thể làm kernel không nhận interpreter. Khi command báo not found dù file script tồn tại, kiểm bytes/line endings và interpreter path trước khi quy về thiếu package.

### 28.3. Syntax check không bảo đảm option support

`bash -n` sẽ không xác thực GNU `date -d` có ở macOS hoặc `sed -i` có tương thích với BSD. Cần integration test với utility implementation mà job sẽ chạy.

## 29. Một wrapper có dependency bắt buộc và exit policy rõ

Đây là **mẫu minh họa** cho một ứng dụng cần một lệnh xác minh JSON đã được cài từ nguồn quản lý.

```sh
#!/bin/sh

check_dependency() {
    if ! command -v jq >/dev/null 2>&1; then
        printf 'E_DEPENDENCY_MISSING: jq not found\n' >&2
        return 20
    fi
    return 0
}

validate_config() {
    if [ "$#" -ne 1 ]; then
        printf 'E_USAGE: expected input file\n' >&2
        return 21
    fi

    if ! check_dependency; then
        return 20
    fi

    # Chỉ minh họa dữ liệu/tệp do ứng dụng quản lý:
    if jq -e 'type == "object" and has("name")' "$1" >/dev/null; then
        return 0
    else
        status=$?
        printf 'E_VALIDATION_FAILED: jq status=%s\n' "$status" >&2
        return 22
    fi
}

# Integration test/launcher sẽ gọi validate_config trên fixture phù hợp.
```

### 29.1. Vì sao wrapper không tự cài `jq`?

Application có thể chạy không có quyền package management; cài ở runtime có thể làm thay image/dependencies, cần network và gây drift. Khi thiếu mandatory dependency, trả **error identifier ổn định** và hướng dẫn setup đúng.

### 29.2. Không thể chỉ test `command -v jq`

Nếu `jq` hiện diện nhưng không hỗ trợ feature/không đọc được input, nhánh `E_VALIDATION_FAILED` cần được kiểm riêng. Trong contract thực, có thể phân biệt syntax parse error, schema violation và I/O failure nếu nghiệp vụ cần.

### 29.3. Không coi wrapper này production-ready cho mọi filename/OS

`jq` có CLI grammar và option conventions riêng; file bắt đầu bằng dấu `-` có thể cần path rõ; input có thể là symlink, file khổng lồ, không có quyền đọc hoặc bị thay giữa các bước. Ví dụ để giải thích **test seams**, không phải thư viện bảo mật mọi edge case.

### 29.4. Test cases chủ chốt của wrapper

| Test case | Given | Then |
| --- | --- | --- |
| Dependency absent | `jq` không resolve qua child launcher | `E_DEPENDENCY_MISSING`, code 20 |
| Tool itself fails | Fake `jq` exit 7 | `E_VALIDATION_FAILED`, code 22 |
| Schema invalid | JSON thiếu `name` | `E_VALIDATION_FAILED` |
| Input invalid JSON | Parser báo lỗi | Failure có diagnostic |
| Input valid | JSON object có `name` | Success, không error identifier |
| No input arg | Không truyền file | `E_USAGE`, code 21 |
| Tool returns 0 but wrong semantics | Stub `jq` trả 0 bất chấp file | Contract test phát hiện fixture không đủ đáng tin |

## 30. Test matrix cho nhiều platform và môi trường

| Môi trường | Những tình huống nên thử |
| --- | --- |
| Ubuntu + GNU utilities + Bash | Missing dependency, exit 126/127, pipefail, permission |
| Debian shell `dash` | POSIX `sh` grammar, không dựa Bash-only flags |
| Alpine/BusyBox | Option hỗ trợ thiếu, applet không được build |
| macOS/BSD utilities | GNU options như `-i`/`-d`/`-printf` khác |
| Windows PowerShell 5.1 | Native vs cmdlet errors, `$LASTEXITCODE` |
| PowerShell 7.x trên Windows/Linux | Native argv/error preferences và cross-platform executable lookup |
| Windows CMD | `where.exe`, `ERRORLEVEL`, block expansion |
| Container image tối giản | Missing shell, tool hoặc dynamic loader |
| CI runner non-interactive | PATH, HOME, user account, TTY, command output |
| Remote SSH/service | Missing tool ở **máy đích**, không phải máy local |

### 30.1. Thiết kế matrix theo những nền tảng thực được hỗ trợ

Không cần chạy tất cả nếu product chỉ target Linux pinned image. Nhưng nếu script được quảng bá chạy trên macOS và Windows, phải có ít nhất smoke/integration tests cho đúng shells và binary implementations ở đó.

### 30.2. Test môi trường sạch

Một shell tương tác có aliases, cached paths và profile riêng. Runner sạch có thể phát hiện dependency ngầm; tuy nhiên, môi trường quá sạch cũng có thể thiếu OS-required variables. Đừng dùng `env -i` trên Windows hay production service rồi ngạc nhiên khi runtime thất bại không liên quan.

### 30.3. Test missing dependency bằng **negative path** có kiểm soát

Ví dụ, trong container disposable, không cài `jq` ngay từ đầu để xác minh guard; trong integration harness, dùng toolpath private hoặc wrapper injection. Không gỡ `jq` từ runner chung.

### 30.4. Test “đúng tên nhưng sai executable”

Khi có nhiều versions/shims, test command resolution tới đúng path/source. Trong môi trường nhạy cảm, một executable giả trên untrusted PATH là security issue; fixture chỉ được inject vào private test process, không phải global environment.

### 30.5. Test status code và system signals

Các shell/OS khác nhau biểu diễn termination khác nhau. Nếu API của ứng dụng cần phân biệt timeout, kill và exit do child, hãy cung cấp **error category** từ launcher/test harness thay vì ép mọi platform vào một bảng numeric duy nhất.

## 31. CI: test negative paths mà pipeline vẫn đánh giá chính xác

### 31.1. Một test mong command thất bại phải ghi PASS khi nó thất bại đúng

Nếu chạy `missing_tool` trực tiếp trong CI step, step có thể đỏ đúng như kỳ vọng nhưng cả suite bị coi là lỗi. Phải viết **assertion harness** nhận nonzero mong đợi, so với expected và trả exit `0` khi PASS.

### 31.2. Không thêm `continue-on-error` để che mọi lỗi

Các CI platforms có cơ chế cho phép step thất bại có kiểm soát, nhưng nếu dùng quá rộng, một test thực sự fail có thể không làm pipeline đỏ. Dùng test harness rõ ràng và phân biệt *expected nonzero from child* với *unexpected failure in test*.

### 31.3. Exit code của lệnh chạy cuối có thể che test fail

```sh
# Anti-pattern:
# ./tests.sh
# echo "tests finished"
```

Trong shell không bật cơ chế fail-fast hoặc nếu job wrapper tự trả status của `echo`, CI có thể báo success dù `tests.sh` fail. Capture/propagate status thật.

### 31.4. Pipeline log không phải kết quả test

Một đoạn log chứa `FAIL` mà job vẫn success có thể đến từ status bị che; một đoạn log chứa `Error` nhưng test PASS có thể là negative testcase mong error. Job status phải đến từ **assertions**, không dựa hoàn toàn vào grep text log.

### 31.5. Các bước CI tách process

Một step set `PATH` hoặc export stub location có thể không tác động step kế tiếp. Để test behavior, truyền config theo cơ chế job/step env của platform hoặc thực hiện setup và assertion trong cùng process/job context được kiểm soát.

### 31.6. Không chạy untrusted code cùng publish secrets

Negative tests có thể cố tình chạy fake tools hoặc code từ pull request chưa review. Đặt chúng trong runner ít quyền, không có production secrets và hạn chế network/filesystem; publish/deploy thuộc trusted stage riêng.

## 32. Chẩn đoán theo error category thay vì đoán từ một dòng

Một mô hình phân loại hữu ích cho logs của ứng dụng:

```text
E_DEPENDENCY_MISSING  -> không tìm thấy tool cần thiết
E_DEPENDENCY_INVALID  -> tool có nhưng version/feature sai
E_LAUNCH_FAILED       -> executable không khởi chạy được
E_TIMEOUT             -> child không hoàn thành trước deadline
E_CHILD_FAILED        -> child chạy và báo nonzero
E_OUTPUT_INVALID      -> child trả output sai schema
E_OUTPUT_EMPTY        -> không có dữ liệu, nếu không được phép
E_PERMISSION          -> quyền truy cập bị từ chối
E_CANCELLED           -> job bị hủy có chủ đích
E_CLEANUP_FAILED      -> tài nguyên tạm không được dọn đúng
```

Đây là **bộ nhãn ví dụ do ứng dụng tự thiết kế**, không phải error codes chuẩn POSIX/PowerShell/CMD. Một lỗi thực tế có thể đi qua nhiều tầng: chẳng hạn interpreter không tồn tại khi script wrapper đã được lookup.

### 32.1. Error category phải gắn với quan sát

Một `E_DEPENDENCY_MISSING` có ý nghĩa khi launcher hoặc guard xác nhận không resolve tool trong target environment; không chỉ dựa vào status `127` do chính app có thể trả.

### 32.2. Ghi log có thông tin hành động được

Đưa vào log một mã lỗi ổn định, tên dependency không nhạy cảm, OS/runtime/version, tên job/step, exit code, và hướng xử lý phù hợp. Không cần dump `env`, secret arguments, tokens hoặc toàn filesystem paths nội bộ.

### 32.3. Phân loại có ích cho retry

`E_TIMEOUT` có thể retry khi operation idempotent và policy cho phép; `E_DEPENDENCY_MISSING` thường cần sửa setup. `E_OUTPUT_INVALID` có thể do dữ liệu hoặc version mismatch, không được tự retry vô hạn.

## 33. Playbook chẩn đoán tám bước

**Bước 1 — Xác định process bị lỗi:** OS, shell, job user, launcher, container/SSH/service context, thời điểm và command thực. Đừng lấy terminal developer làm đại diện cho CI.

**Bước 2 — Xác định lớp lỗi:** shell syntax, lookup, launch/permission, runtime exit, timeout, output validation hoặc side effects. Ghi bằng chứng cụ thể.

**Bước 3 — Kiểm tra lookup ngay trong target environment:** `command -v`/`type`, `Get-Command` hoặc `where.exe` theo shell, phân biệt alias/function/native executable.

**Bước 4 — Đối chiếu executable thực:** path, architecture, mode/ACL, interpreter shebang, runtime/version, shared libraries và PATH priority. Không chạy tool không tin cậy với quyền cao chỉ để thử.

**Bước 5 — Chạy một phép thử harmless:** Fake command hoặc fixture riêng với known exit/output; không uninstall/chmod system binary và không sửa PATH hệ thống.

**Bước 6 — Bắt exit và streams đúng lúc:** `$?`/`PIPESTATUS`/`$LASTEXITCODE`/`ERRORLEVEL` theo shell; tách stdout/stderr và kiểm output schema.

**Bước 7 — Kiểm hậu điều kiện:** Không publish artifact sai, không còn child treo, không lộ secret và cleanup đúng tài nguyên thuộc test.

**Bước 8 — Sửa đúng nguồn và chạy regression:** Update dependency/image, path/permission, parser/argv, error handling hoặc job config ở lớp có bằng chứng; chạy lại cả success path lẫn failure path.

## 34. Bảng chẩn đoán lỗi thường gặp

| Quan sát | Nguyên nhân khả dĩ | Phép thử / sửa ưu tiên |
| --- | --- | --- |
| `command not found` | PATH thiếu/công cụ chưa cài | Check resolution trong job |
| `command -v` có mà run fail | Permission, loader, option, race | Test launch/status riêng |
| `Permission denied` | Mode/ACL/noexec/identity | Kiểm tra quyền của fixture/target |
| Script tồn tại nhưng báo not found | Shebang interpreter/CRLF/BOM | Kiểm bytes/interpreter path |
| `Exec format error` | Sai architecture/format | OS/ABI compatibility |
| `jq` có nhưng `-e` fail | JSON sai/schema mismatch | Contract test với fixtures |
| `grep` exit 1 | Không match hợp lệ | Xử lý theo nghiệp vụ |
| Pipeline exit 0 dù stage fail | Status stage cuối | Bash pipefail/PIPESTATUS |
| `set -e` bỏ qua lỗi | Command ở conditional context | Explicit status checks |
| `if ! tool` rồi `$?` thành 0 | Inversion thay status | `else status=$?` pattern |
| Script in FAIL nhưng CI xanh | Wrapper log/`exit 0` che lỗi | Propagate harness exit |
| Stderr không rỗng, exit 0 | Warning/progress hợp lệ | Test stream contract |
| Exit nonzero, stderr rỗng | Child silent failure | Test status trực tiếp |
| Native PowerShell nonzero không vào catch | Version/preferences | Check `$LASTEXITCODE` |
| Cmdlet PowerShell log đỏ rồi tiếp tục | Non-terminating error | `-ErrorAction Stop` khi cần |
| CMD báo lỗi nhưng `%ERRORLEVEL%` sai | Expansion timing/shadow | Capture sau command ngoài block |
| CMD missing tool trả 9009 | CMD launcher convention | Không suy POSIX code 127 |
| CI thiếu tool nhưng local có | Runner image/PATH khác | Test job context |
| Docker host có tool nhưng image không | Tool không nằm trong image | Pin image/provision tool |
| Timeout job còn child chạy | Cleanup/cancel không đầy đủ | Process lifecycle test |
| Retry tạo hai báo cáo | Side effects không idempotent | Key/checkpoint/transaction |
| Test missing tool bỗng PASS sai | Sentinel name trùng hoặc stub còn sót | Verify preconditions/teardown |
| Fake stub làm hỏng command thật | PATH injection không giới hạn | Private child scope, không global |
| Tool trả success mà data sai | Schema/encoding/semantics | Validate output + hậu điều kiện |

## 35. Mười hai tình huống kiểm thử có kết luận

### 35.1. Case 1 — Thiếu `jq` trong runner mới

**Bối cảnh:** Bash script dùng `jq` để validate file trước khi publish. Laptop có `jq`, runner tối giản thì không.

**Given:** Runner test không có `jq` trong command lookup, artifact folder rỗng.

**When:** Wrapper chạy preflight dependency guard.

**Then:** Wrapper trả một mã lỗi ổn định cho missing dependency, ghi diagnostic có hướng dẫn setup, **không publish**; CI test harness PASS khi quan sát đúng. Không tự cài `jq` bằng quyền admin ở runtime.

### 35.2. Case 2 — `jq` có nhưng option không được hỗ trợ

**Bối cảnh:** Dependency guard `command -v jq` pass nhưng phiên bản/runtime khác từ chối một option.

**Phân loại:** Feature/version mismatch, không phải binary missing.

**Kiểm thử:** Dùng input giả và feature contract, xác minh exit/status và thông báo có thể kiểm được. Nếu feature là bắt buộc, fail-fast thay vì bỏ bước validation.

### 35.3. Case 3 — Script tồn tại nhưng không khởi động

**Bối cảnh:** Script `run-report` có execute bit và nằm trên PATH; job báo interpreter không tìm thấy.

**Khả năng:** Shebang trỏ tới interpreter không tồn tại; file CRLF khiến path có ký tự carriage return; có thể là architecture/loader.

**Kiểm thử:** Kiểm bytes/shebang và interpreter path ở sandbox theo quyền. Không kết luận “script chưa cài” khi file vẫn tồn tại; không đổi quyền binary hệ thống để thử.

### 35.4. Case 4 — `command -v` pass nhưng chạy bị “Permission denied”

**Bối cảnh:** Tool candidate tồn tại nhưng không có quyền execute trong environment của job.

**Kiểm thử:** Fixture file trong private temp directory có mode không executable, gọi qua cùng launcher, xác minh **launch failure** và không có output publish. Cần xử lý khác với tool vừa chạy và trả application exit `7`.

### 35.5. Case 5 — `grep` không có match

**Bối cảnh:** Script kiểm tra có dòng `ENABLED` trong config.

**Quan sát:** `grep -F ENABLED` trả `1`.

**Kết luận:** Đó có thể là trạng thái Boolean “không có match”, không phải lỗi hệ thống. Test nên phân biệt `0` match, `1` no-match và lỗi đọc file/parser theo contract.

### 35.6. Case 6 — Pipeline xanh dù producer đỏ

**Bối cảnh:** Script chạy `producer | parser`, producer exit nonzero, parser vẫn exit `0` trên input rỗng.

**Kiểm thử:** Bắt từng stage theo Bash `PIPESTATUS` hoặc cơ chế riêng; assert không tạo artifact “success”. Chỉ nhìn status pipeline mặc định có thể tạo false PASS.

### 35.7. Case 7 — `set -e` làm âm thầm bỏ qua lỗi trong function

**Bối cảnh:** Function chứa bước kiểm lỗi được gọi trong `if helper; then...`; một inner command fail nhưng function kết thúc bằng lệnh thành công.

**Kiểm thử:** Inject inner failure bằng stub, xem function có propagate failure không trong cả **direct invocation** và **conditional invocation**. Sửa bằng explicit return/status handling, không chỉ thêm `set -e` lần nữa.

### 35.8. Case 8 — PowerShell cmdlet error không dừng job

**Bối cảnh:** `Get-Item` báo file không tồn tại, nhưng script tiếp tục và cuối cùng báo xanh.

**Kiểm thử:** Chạy với `-ErrorAction Stop` tại cmdlet bắt buộc, catch đúng category và làm test fail nếu bất ngờ success. Không viết `catch { 'PASS' }` chung cho mọi lỗi vì nó che lỗi test harness.

### 35.9. Case 9 — PowerShell native exit code bị đọc sai

**Bối cảnh:** Native executable exit `9`. Script chạy thêm native command khác rồi mới đọc `$LASTEXITCODE`.

**Kiểm thử:** Capture status **ngay** sau target, assert expected code và giữ trạng thái trong biến riêng; dùng `$?` chỉ cho Boolean semantics khi phù hợp.

### 35.10. Case 10 — CMD dùng `if errorlevel 1` sai giả định

**Bối cảnh:** Một người hiểu `if errorlevel 1` nghĩa “chính xác 1”; native command trả `7` vẫn đi vào nhánh.

**Kiểm thử:** Thực thi child `cmd /D /C "exit /B 7"` trong batch sandbox; phân biệt threshold check với exact-code check. Ngoài ra, không dùng `%ERRORLEVEL%` trong cùng block khi có thể bị expand trước.

### 35.11. Case 11 — Timeout nhưng child còn chạy

**Bối cảnh:** CI job cancel khi hết deadline nhưng một child/subprocess tiếp tục ghi file tạm.

**Kiểm thử:** Với runner disposable và controlled deadline, xác minh cancellation, process exit/wait, cleanup và không có publish. Không chỉ assert “client nhận timeout code”, vì child/descendants có thể còn side effects.

### 35.12. Case 12 — Test stub làm thay đổi cả runner

**Bối cảnh:** Một test thêm thư mục fake `git` vào PATH user-level và quên restore, khiến các jobs khác chọn binary giả.

**Sai lầm:** Test injection không được giới hạn phạm vi.

**Sửa:** Dùng child process environment/private fixture directory; ghi nhận ownership/teardown. Không tạo stub trùng tên system utility trong directory shared hoặc PATH global.

## 36. Bài tập có đáp án

Các bài tập dưới đây phần lớn là **phân tích tình huống**, không yêu cầu cố ý làm hỏng máy, gỡ package, sửa PATH hệ thống hoặc chạy công cụ nguy hiểm. Các command được ghi để học cú pháp và nên chạy với biến/test fixture không nhạy cảm.

### Bài A — `command -v` pass có chứng minh command thành công?

**Đáp án:** Không. Nó chỉ quan sát command resolution của shell, không xác minh execution/feature/output.

### Bài B — Command không có nhưng exit code 0?

**Đáp án:** Nếu wrapper dùng `missing_tool || true` hoặc bắt lỗi rồi `exit 0`, job có thể báo 0 dù lookup thất bại. Cần test status propagation và side effects.

### Bài C — POSIX shell thường trả 127 khi nào?

**Đáp án:** Khi shell không tìm thấy command theo convention, nhưng application cũng có thể chủ động `exit 127`. Không suy nguyên nhân chỉ từ một số.

### Bài D — POSIX shell thường trả 126 khi nào?

**Đáp án:** Khi command được tìm thấy nhưng không thể invoke theo convention của shell; không chỉ là thiếu execute bit.

### Bài E — `grep` exit 1 có luôn là lỗi hệ thống?

**Đáp án:** Không. Thường nghĩa không có match, là một kết quả nghiệp vụ hợp lệ tùy workflow.

### Bài F — `date` có nhưng `date -d` fail trên macOS

**Đáp án:** Đây có thể là option incompatibility GNU/BSD, không phải tool missing. Test feature/version đúng implementation.

### Bài G — Tool nằm ở directory ngoài PATH

**Đáp án:** `command -v tool` không tìm thấy trong shell job; không nhất thiết tool chưa cài. Xem PATH/launcher và binary path có quản lý.

### Bài H — Alias che executable

**Đáp án:** `command -v` có thể resolve alias/function. Nếu cần native executable, xác minh command type và provenance theo shell/OS.

### Bài I — File script có nhưng interpreter không có

**Đáp án:** Launch failure do shebang interpreter; kiểm path, CRLF/BOM, quyền và runtime image thay vì xóa/reinstall script mù quáng.

### Bài J — Shell command in stderr nhưng exit 0

```sh
sh -c 'printf "warning\n" >&2; exit 0'
```

**Đáp án:** Theo status child báo success; stderr có thể là warning. Test cần dựa vào contract, không tự fail mọi stderr.

### Bài K — Child exit 9 nhưng không in gì

**Đáp án:** Status nonzero vẫn phải được nhận biết. Không dựa vào grep chữ “error” trong output.

### Bài L — `$?` sau `printf`

```sh
sh -c 'exit 9'
printf 'done\n'
status=$?
```

**Đáp án:** `status` thường là của `printf`, không phải của child. Capture ngay sau target.

### Bài M — Test mong child fail nhưng không chặn `set -e`

**Đáp án:** Dùng `if command; then ... else status=$?; ... fi` hoặc harness tương đương, không gọi command trần trong môi trường errexit rồi kỳ vọng assertion vẫn chạy.

### Bài N — `if ! tool` và status trong then

**Đáp án:** `$?` lúc ấy là status **đã đảo**, thường 0 khi tool fail. Muốn code gốc, dùng `else status=$?` của `if tool`.

### Bài O — `|| true` sau mandatory validator

**Đáp án:** Có thể che lỗi làm job xanh. Bỏ việc ignore vô điều kiện; phân loại những status được phép và fail cho những status khác.

### Bài P — `false | true` trong POSIX shell

**Đáp án:** Pipeline có thể báo `0` theo command cuối; test cần status của stage cần quan tâm.

### Bài Q — Bash `pipefail` giải quyết mọi output validation?

**Đáp án:** Không. Nó giúp nhận status nonzero của pipeline stages, nhưng không validate JSON/schema hoặc side effects.

### Bài R — Bash `PIPESTATUS` dùng sau một lệnh log

**Đáp án:** Lệnh log có thể thay PIPESTATUS; phải copy array ngay sau pipeline.

### Bài S — `set -u` có phát hiện missing external tool?

**Đáp án:** Không. Nounset liên quan expansion biến shell, không kiểm external command lookup.

### Bài T — Stub function có kiểm tra execute permission không?

**Đáp án:** Không. Function chạy trong shell, không dùng executable file/loader. Cần integration fixture nếu phải test launch.

### Bài U — Fixture private directory giải quyết gì?

**Đáp án:** Cho phép test executable/path riêng, tránh ảnh hưởng tool hệ thống; cần bảo đảm directory được tạo duy nhất, có quyền phù hợp và cleanup đúng phạm vi.

### Bài V — Fixture chỉ có output stdout, exit 0 nhưng JSON sai

**Đáp án:** Đây là output-contract failure nếu app yêu cầu JSON/schema. Test phải parse/validate dữ liệu, không chỉ đo exit.

### Bài W — Lỗi mạng có retry vô hạn được không?

**Đáp án:** Không. Retry phải có giới hạn và được phép theo idempotency/timeout policy; lỗi dependency missing/permission thường không có lợi khi retry.

### Bài X — Tool đã tạo file một phần rồi fail

**Đáp án:** Test cần xác minh published output không sai, temp artifacts được xử lý theo policy, và rollback/idempotency nếu nghiệp vụ cần.

### Bài Y — Bash wrapper trả status của `echo` cuối

**Đáp án:** Đây là lỗi propagation: lệnh cuối thành công che lỗi trước. Capture status ngay và return/exit theo contract.

### Bài Z — Child cố ý exit 127

**Đáp án:** Không khẳng định missing executable. Đây là application-returned code 127; cần thêm launcher diagnostics để phân loại.

### Bài AA — `Get-Command ls` trong PowerShell chứng minh có GNU `ls`?

**Đáp án:** Không; `ls` thường là alias của `Get-ChildItem`. Xác định command type và native executable được yêu cầu.

### Bài AB — `Get-Command python -CommandType Application` có đủ?

**Đáp án:** Chỉ kiểm một candidate native executable; không chứng minh Python khởi động/import đúng, đúng version/architecture.

### Bài AC — PowerShell cmdlet báo lỗi nhưng script vẫn tiếp tục

**Đáp án:** Có thể là non-terminating error. Với bước bắt buộc, dùng `-ErrorAction Stop` và catch đúng error category, hoặc explicit result validation.

### Bài AD — PowerShell `$?` và `$LASTEXITCODE` đồng nghĩa?

**Đáp án:** Không. `$?` là success Boolean theo PowerShell semantics; `$LASTEXITCODE` là numeric native exit status.

### Bài AE — `$LASTEXITCODE` sau native command khác

**Đáp án:** Có thể chứa status của native command gần nhất, không phải command đang test. Lưu nó ngay sau invocation đúng.

### Bài AF — Native nonzero tự thành catchable exception trong mọi PowerShell version?

**Đáp án:** Không. Behavior phụ thuộc edition/version/preferences; test trong runtime đích và dùng explicit native status khi cần.

### Bài AG — CMD `if errorlevel 1` có nghĩa đúng code 1?

**Đáp án:** Không; thường nghĩa status ≥1. Muốn so code chính xác, capture và so giá trị theo batch expansion rules.

### Bài AH — CMD missing tool có luôn exit 127 không?

**Đáp án:** Không; CMD có conventions khác, ví dụ 9009 trong nhiều trường hợp. Đừng copy logic Bash sang CMD.

### Bài AI — CMD in `%ERRORLEVEL%` trong block sau command

**Đáp án:** Percent expansion có thể xảy ra trước command; cần xử lý thời điểm evaluation, delayed expansion hoặc cấu trúc batch khác.

### Bài AJ — Test command missing bằng cách gỡ `git` trên runner chung

**Đáp án:** Không an toàn. Dùng disposable runner hoặc process-scoped PATH/private stubs; không phá dependency của công việc khác.

### Bài AK — Shell script syntax check đủ để biết `jq` có hoạt động không?

**Đáp án:** Không. `bash -n` không chạy external tools hay validate runtime options/JSON schema.

### Bài AL — Test thiếu validator vẫn tạo artifact published

**Đáp án:** Fail: negative-path contract cần ngăn side effect khi validator bắt buộc không có.

### Bài AM — Timeout tool báo 124 trong GNU `timeout`, có phổ quát không?

**Đáp án:** Không. Đó là convention theo tool/flags, không phải mọi OS, PowerShell hay test runner. Dùng error category/harness contract.

### Bài AN — Vì sao cần thử success path sau khi sửa error handling?

**Đáp án:** Một wrapper có thể “fail closed” quá mức, báo lỗi cả khi đủ dependencies hoặc output hợp lệ. Regression phải kiểm cả success lẫn những negative cases đã thiết kế.

## 37. Câu hỏi tự kiểm tra

1. **Công cụ được tìm thấy có nghĩa chạy được không?** Không; còn quyền, interpreter, loader và runtime.
2. **Chạy được có nghĩa trả kết quả đúng không?** Không; còn exit status/output contract.
3. **Negative-path test là gì?** Kiểm hành vi khi dependency thiếu, command lỗi hoặc output không hợp lệ.
4. **Thiếu executable và thiếu package có hoàn toàn đồng nghĩa không?** Không; PATH/launcher có thể khác.
5. **`command -v` kiểm tra điều gì?** Command resolution theo shell hiện tại.
6. **`command -v` có thể trả tên function/builtin không?** Có.
7. **Bash `type -a` giúp gì?** Xem nhiều khả năng resolve command.
8. **PowerShell `Get-Command` có thể tìm những loại command nào?** Alias, function, cmdlet, script, application và các loại hỗ trợ.
9. **`where.exe` của CMD có tìm mọi builtin không?** Không; chủ yếu tìm filesystem candidates theo Windows rules.
10. **`PATH` trong CI có chắc giống terminal developer không?** Không.
11. **Một alias `ls` trong PowerShell có chắc là GNU `ls`?** Không.
12. **Exit code `0` thường báo gì?** Command báo thành công theo contract của nó.
13. **Exit `0` có bảo đảm JSON schema hợp lệ không?** Không.
14. **Code `126` thường gắn với trường hợp nào?** Command được tìm thấy nhưng không thể invoke trong nhiều POSIX-like shells.
15. **Code `127` thường gắn với trường hợp nào?** Command không tìm thấy trong shell conventions, nhưng không tuyệt đối.
16. **Một program có thể tự trả 127 không?** Có.
17. **`grep` exit `1` thường nghĩa gì?** Không match, có thể hợp lệ.
18. **Stderr có nội dung nhưng status 0 có nhất thiết fail không?** Không, có thể là warning.
19. **Status nonzero nhưng stderr rỗng có cần xử lý không?** Có.
20. **`$?` trong POSIX shell chứa gì?** Exit status của command/pipeline gần nhất theo shell rules.
21. **Vì sao lưu `$?` ngay?** Lệnh tiếp theo có thể ghi đè status.
22. **`if ! tool` có giữ status gốc trong `then` không?** Không, status đã bị đảo.
23. **`set -e` có phải exception handler hoàn chỉnh không?** Không.
24. **`set -u` có kiểm missing executable không?** Không.
25. **`|| true` có thể tạo false success không?** Có.
26. **Pipeline POSIX thông thường báo status nào?** Thường status của command cuối.
27. **Bash `pipefail` thay điều gì?** Cách xác định pipeline exit khi một stage nonzero.
28. **`pipefail` có là POSIX sh option chung không?** Không.
29. **Bash `PIPESTATUS` có ý nghĩa gì?** Array status của các commands trong pipeline gần nhất.
30. **Khi nào nên capture `PIPESTATUS`?** Ngay sau pipeline.
31. **Stub function có kiểm executable permissions không?** Không.
32. **Integration fixture executable có kiểm launch behavior không?** Có thể, nếu dùng đúng launcher/platform.
33. **Vì sao fixture cần private temporary directory?** Tránh xung đột, tác động global PATH và cleanup sai phạm vi.
34. **Có nên chmod binary hệ thống để test permission denied không?** Không.
35. **Test expected failure nên trả code nào khi đúng kỳ vọng?** Thường exit 0 của test harness.
36. **Tại sao không chỉ assert `nonzero`?** Có thể pass do lỗi sai loại, ví dụ harness syntax error.
37. **Một tool trả status 0 nhưng output rỗng có luôn fail không?** Tùy contract nghiệp vụ.
38. **Có nên parse stdout lẫn stderr như một JSON stream không?** Không nếu diagnostics không thuộc JSON contract.
39. **Sửa wrapper xong cần test path nào?** Cả success và negative paths.
40. **PowerShell `$LASTEXITCODE` dùng cho gì?** Numeric exit của native executable theo PowerShell rules.
41. **PowerShell `$?` có đồng nghĩa `$LASTEXITCODE` không?** Không.
42. **Non-terminating error trong PowerShell có thể làm script tiếp tục không?** Có.
43. **`-ErrorAction Stop` giúp gì?** Chuyển nhiều non-terminating errors thành terminating để xử lý.
44. **Native nonzero có luôn thành exception ở mọi PowerShell không?** Không.
45. **CMD `if errorlevel 1` có nghĩa chính xác code 1 không?** Không, thường là ngưỡng ≥1.
46. **CMD có dùng POSIX exit 127 cho mọi command-not-found không?** Không.
47. **Vì sao `%ERRORLEVEL%` trong CMD block có thể sai?** Percent expansion trước khi commands chạy.
48. **Có nên xóa tool thật khỏi CI runner để thử thiếu dependency không?** Không, dùng runner disposable/isolated fixture.
49. **`bash -n` có kiểm command `jq` tồn tại không?** Không.
50. **Timeout có luôn trả code 124 không?** Không, tùy harness/tool/platform.
51. **Vì sao retry missing tool thường vô ích?** Dependency vẫn không có, lỗi không transient.
52. **Retry có thể gây side effect gì?** Lặp operation đã hoàn tất một phần.
53. **Missing validator bắt buộc nên làm gì?** Fail-fast, không publish output.
54. **Một mã lỗi có đủ phân biệt lookup, launch, runtime và timeout không?** Không phải luôn đủ.
55. **Thế nào là test đường lỗi đáng tin?** Kiểm đúng preconditions, status/error category, streams, cleanup, side effects và hậu điều kiện trên runtime đích.

## 38. Checklist kiểm thử công cụ thiếu hoặc trả lỗi

### 38.1. Định nghĩa test contract

- [ ] Đã nêu các command/dependencies bắt buộc của workflow?
- [ ] Đã phân biệt công cụ bắt buộc với công cụ chỉ phục vụ preview/tùy chọn?
- [ ] Đã biết shell/OS/runtime/CI runner target thực sự?
- [ ] Đã xác định command nào là builtin, function, alias, cmdlet hay native executable?
- [ ] Đã định nghĩa success bằng exit status **và** dữ liệu/hậu điều kiện?
- [ ] Đã quy định empty output là hợp lệ hay sai theo nghiệp vụ?
- [ ] Đã xác định lỗi nào nên fail-fast, skip, fallback hoặc retry?
- [ ] Đã xác định timeout/deadline và cancellation policy?
- [ ] Đã phân biệt error của tool với error của test harness?
- [ ] Đã thiết kế các error identifiers ổn định nếu ứng dụng tự kiểm soát?
- [ ] Đã định nghĩa output, stderr và diagnostic schema?
- [ ] Đã nêu chính xác những paths/artifacts nào không được tạo khi lỗi?

### 38.2. Command discovery và launch

- [ ] Đã kiểm tra resolution ngay trong shell/process của job?
- [ ] Với POSIX/Bash, đã sử dụng `command -v` và `type` đúng ngữ cảnh?
- [ ] Không coi `command -v` là kiểm tra runtime feature/permission đầy đủ?
- [ ] Với PowerShell, đã phân biệt application với alias/function/cmdlet?
- [ ] Với CMD, đã biết `where.exe` không kiểm mọi builtin?
- [ ] Đã so executable path/architecture/version từ nguồn quản lý?
- [ ] Đã kiểm tra PATH và priority không chứa đường dẫn không tin cậy?
- [ ] Đã xử lý tool có trên host nhưng vắng trong container/runner?
- [ ] Đã kiểm missing executable như một testcase riêng?
- [ ] Đã kiểm file tồn tại nhưng không launch được như testcase khác?
- [ ] Đã biết shebang, CRLF/BOM và loader có thể gây lỗi launch?
- [ ] Đã kiểm option/feature cần dùng, không chỉ tên command?
- [ ] Không thay quyền/xóa công cụ hệ thống để ép test failure?
- [ ] Đã hạn chế race giữa dependency check và invocation thật?

### 38.3. Exit status, pipelines và luồng I/O

- [ ] Đã lưu exit status của đúng command ngay sau invocation?
- [ ] Đã hiểu `126`/`127` là conventions, không phải bằng chứng duy nhất?
- [ ] Đã phân biệt application cố ý trả 127 với shell lookup failure?
- [ ] Đã xem `grep` exit 1 có thể là no-match hợp lệ?
- [ ] Không coi stderr có chữ là failure khi tool contract cho phép warning?
- [ ] Không coi stderr rỗng là success khi exit nonzero?
- [ ] Đã kiểm `set -e` với expected failure trong `if`?
- [ ] Đã tránh `if ! tool` nếu còn cần status gốc trong `then`?
- [ ] Đã không dùng `|| true` để bỏ qua validator bắt buộc?
- [ ] Đã kiểm pipeline không che exit của stage trước?
- [ ] Đã dùng `pipefail` chỉ trong shell thực hỗ trợ?
- [ ] Nếu dùng Bash `PIPESTATUS`, đã copy array ngay sau pipeline?
- [ ] Đã tách stdout machine data khỏi stderr diagnostics?
- [ ] Đã validate schema/encoding của output dù process exit 0?
- [ ] Đã kiểm wrapper trả failure status thay vì status của lệnh logging?

### 38.4. Stub, fixture và test isolation

- [ ] Đã phân biệt unit stub với integration executable fixture?
- [ ] Đã tạo private directory có ownership/permissions phù hợp?
- [ ] Không thêm fake command path vào PATH toàn máy/runner chung?
- [ ] Đã chỉ inject fake tools vào child process/test scope?
- [ ] Đã kiểm precondition sentinel name không trùng command thực?
- [ ] Đã có scenario tool absent?
- [ ] Đã có scenario launch permission denied?
- [ ] Đã có scenario child exit nonzero và stderr có text?
- [ ] Đã có scenario child exit nonzero nhưng stderr rỗng?
- [ ] Đã có scenario child exit 0 nhưng output rỗng/sai schema?
- [ ] Đã có scenario warning trên stderr nhưng success status?
- [ ] Đã có scenario timeout và cleanup của child processes?
- [ ] Đã có teardown chỉ xóa files do test sở hữu?
- [ ] Đã xác định test fixture vẫn bị cleanup khi assertion fail?
- [ ] Không dùng `rm -rf` trên đường dẫn tạm chưa xác minh?
- [ ] Đã bảo đảm test không động tới production service/data/credentials?

### 38.5. Bash, PowerShell và CMD

- [ ] Đã chạy Bash tests với đúng interpreter/version?
- [ ] Đã biết Bash-specific `pipefail`/`PIPESTATUS` không thuộc mọi POSIX sh?
- [ ] Đã kiểm `bash -n` chỉ là syntax check, không phải runtime test?
- [ ] Đã tránh command substitution/pipeline che status cần đo?
- [ ] Đã phân biệt PowerShell `$?` với `$LASTEXITCODE`?
- [ ] Đã lưu native `$LASTEXITCODE` ngay sau target invocation?
- [ ] Đã xử lý non-terminating cmdlet errors theo `-ErrorAction Stop` khi cần?
- [ ] Không giả định mọi native nonzero đều throw cùng loại exception trong PowerShell?
- [ ] Đã biết `Get-Command -CommandType Application` không chứng minh executable chạy được?
- [ ] Đã kiểm `pwsh`/`powershell.exe` và version-specific parameters?
- [ ] Đã hiểu CMD `if errorlevel N` là threshold comparison?
- [ ] Đã tránh đọc `%ERRORLEVEL%` ở grouped block khi expansion bị sớm?
- [ ] Đã kiểm `cmd /D /C` và `exit /B` trong batch harness phù hợp?
- [ ] Không áp code `126`/`127` của POSIX cho CMD một cách máy móc?

### 38.6. CI và hậu điều kiện

- [ ] Đã thử trên runner/container/image thật sự được support?
- [ ] Đã có một test runner sạch để phát hiện dependencies ngầm?
- [ ] Đã kiểm success path và negative paths sau khi sửa lỗi?
- [ ] Đã test missing dependency trước khi bắt đầu side effects?
- [ ] Đã xác minh không publish output sai khi validator fail?
- [ ] Đã kiểm partial outputs và temp artifacts theo cleanup policy?
- [ ] Đã có contract rõ cho retry/backoff và idempotency?
- [ ] Không retry vô hạn lỗi lookup/permission/syntax?
- [ ] Đã xác minh child process đã dừng sau timeout/cancel?
- [ ] Đã tách test harness exit 0 khi expected child error đã xảy ra?
- [ ] Không dùng `continue-on-error` để che toàn bộ test failures?
- [ ] Đã tránh output assertion chỉ dựa vào localized error text?
- [ ] Đã kiểm stdout/stderr riêng khi máy đọc dữ liệu?
- [ ] Đã ngăn untrusted PR code tiếp cận deploy secrets trong test?
- [ ] Đã hạn chế verbose logs làm lộ environment/credential?
- [ ] Đã ghi lại failure category, owner và cách tái hiện tối thiểu?
- [ ] Đã cập nhật regression test để lỗi cũ không tái diễn?
- [ ] Đã xác minh trạng thái cuối của job và artifact đúng hợp đồng?

**Ghi nhớ:** Test công cụ thiếu hay trả lỗi không chỉ là chạy một lệnh không tồn tại và xem terminal báo gì. Hãy tách **lookup**, **launch**, **execution**, **exit/timeout**, **stdout/stderr** và **hậu điều kiện**. Trong POSIX/Bash, `command -v` không thay invocation test; `126`/`127` chỉ là conventions; `set -e`, `|| true` và pipelines có thể che status. Trong PowerShell, `Get-Command`, cmdlet errors và `$LASTEXITCODE` thuộc các cơ chế khác nhau; trong CMD, `where.exe`, `if errorlevel` và expansion timing lại có luật riêng. Dùng **stubs/fixtures riêng trong sandbox**, không phá system tools; test cả expected failure lẫn success; xác minh error category, output schema, cleanup và không có side effects trái phép. Một bộ kiểm thử tốt thất bại đúng khi chương trình xử lý lỗi sai — và **PASS khi chương trình xử lý lỗi đúng như hợp đồng**.
