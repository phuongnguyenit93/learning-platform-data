# Lập ma trận môi trường được hỗ trợ

## 1. “Chạy được trên máy tôi” chưa phải cam kết hỗ trợ

Một script triển khai hoạt động trong Bash trên laptop Linux, nhưng thất bại khi chạy từ cron bằng `/bin/sh`. Cùng script được đưa vào container Alpine, nơi `grep` là phiên bản BusyBox và không hỗ trợ một option từng dùng trên GNU grep. Người vận hành Windows mở PowerShell 7 và chạy thành công, trong khi CI dùng Windows PowerShell 5.1, gặp khác biệt về encoding, cú pháp và cách truyền đối số sang native executable.

Đây không hẳn là “script lỗi ngẫu nhiên”: sản phẩm **chưa xác định rõ những môi trường nào được cam kết chạy đúng**. Kiểm thử ngẫu hứng trên một máy không đủ để suy ra tính di động.

**Ma trận môi trường được hỗ trợ (supported-environment matrix)** là tài liệu và tập hợp kiểm thử chỉ rõ **tổ hợp nền tảng, runtime, shell, phiên bản, chế độ gọi và điều kiện vận hành** mà nhóm phát triển tuyên bố hỗ trợ, kèm bằng chứng, mức hỗ trợ, giới hạn và người chịu trách nhiệm.

Bài **“Lập ma trận môi trường được hỗ trợ”** thuộc chương **Tính di động** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Nội dung gắn với mục tiêu module: làm chủ shell và môi trường dòng lệnh thông qua PATH, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline, mã thoát, script, kiểm soát tiến trình và khác biệt Bash–PowerShell, để tự động hóa công việc an toàn, dễ kiểm tra.

**Sau bài học, bạn có thể:**

1. Định nghĩa rõ ý nghĩa của “supported”, “best effort”, “unsupported” và “untested”.
2. Chọn các chiều có ảnh hưởng đến hành vi shell: hệ điều hành, phiên bản, architecture, shell, phiên bản shell, chế độ interactive/non-interactive, filesystem, locale, tools và quyền.
3. Lập ma trận nhỏ nhưng **có giá trị kiểm thử cao**, thay vì liệt kê mọi tổ hợp rồi không chạy nổi CI.
4. Viết **test contract thống nhất** cho Bash, POSIX sh, PowerShell và CMD, có xử lý exit code, quoting, encoding, PATH, permissions và tín hiệu.
5. Tổ chức CI, kiểm thử thủ công và bằng chứng theo từng ô của ma trận.
6. Cập nhật ma trận khi thêm runtime mới, ngừng hỗ trợ phiên bản cũ hoặc phát hiện sai lệch giữa developer laptop, CI, container và máy chủ từ xa.

**Tư duy cốt lõi:** ma trận không phải danh sách hệ điều hành in trên README. Nó là **hợp đồng có thể kiểm chứng** giữa tác giả công cụ, người triển khai và người dùng.

## 2. Thế nào là một “môi trường” trong shell automation?

Một môi trường chạy script gồm nhiều lớp. Hai máy đều là “Linux” vẫn có thể khác shell, công cụ, quyền truy cập, encoding, cấu hình filesystem và cách job được khởi chạy.

```mermaid
flowchart TD
    S["Script + yêu cầu nghiệp vụ"] --> H["Host OS/kernel + kiến trúc"]
    H --> R["Runtime/container/WSL/remote session"]
    R --> P["Shell/interpreter và phiên bản"]
    P --> E["PATH, env, locale, timezone, cwd"]
    E --> F["Filesystem, permissions, mounts"]
    F --> T["Utilities và dependencies"]
    T --> M["I/O, terminal, exit/signal semantics"]
    M --> O["Hành vi cần xác minh"]
```

### 2.1. Các chiều cơ bản của một ô ma trận

| Chiều | Ví dụ | Vì sao ảnh hưởng kết quả? |
|---|---|---|
| Hệ điều hành | Linux, macOS, Windows | Kernel APIs, filesystem, process model |
| Phiên bản OS | Distribution release, Windows release, macOS release | Tool versions, chính sách bảo mật, APIs |
| CPU architecture | x86_64, arm64 | Binary compatibility, image/platform, native modules |
| Shell | `sh`, Bash, Zsh, `pwsh`, CMD | Parser, expansion, pipeline, builtins |
| Phiên bản shell | Bash 3.x/5.x; PowerShell 5.1/7.x | Tính năng và hành vi khác nhau |
| Runtime hình thức triển khai | Host, container, WSL, SSH, CI runner | Namespaces, mounts, login shell, PATH |
| Chế độ gọi | Interactive, batch, cron, systemd, Task Scheduler | Profile, TTY, stdin, quyền, cwd |
| Utilities | GNU, BSD, BusyBox, native Windows | Options, output, exit codes khác nhau |
| Encoding/locale/timezone | UTF-8, code pages, `LC_ALL`, `TZ` | So sánh/sắp xếp, parsing, tên file |
| Filesystem | ext4, APFS, NTFS, network share | Case sensitivity, symlink, ACL, atomic rename |
| Identity/quyền | User thường, service account, container UID | Quyền execute/read/write, elevation |
| Network/proxy | Direct, corporate proxy, offline | Dependency download, DNS, timeout |

Không phải tác vụ nào cũng cần thử mọi chiều. Ví dụ script chỉ in một string cố định có thể không cần test mạng; script điều chỉnh ACL trên Windows thì bắt buộc quan tâm token, share permissions và filesystem. Ma trận phải **bắt đầu từ contract thực tế của sản phẩm**.

### 2.2. Phân biệt “host”, “guest”, “shell” và “runner”

Một CI Windows runner có thể gọi `pwsh`, Bash của Git for Windows hoặc một Linux container. Khi chạy WSL, Windows là host nhưng shell và kernel interface ở phía Linux guest/distro; đường dẫn `C:\Work` không tự là `/mnt/c/Work` trong mọi cấu hình.

Vì vậy, ghi “Windows” trong một hàng là **chưa đủ**. Ít nhất phải xác định shell/interpreter đích và việc chạy **trên host Windows, WSL, hay container Linux**. Đừng suy kết quả PowerShell trên Linux giống mọi mặt PowerShell trên Windows chỉ vì tên `pwsh` giống nhau.

### 2.3. Không đồng nhất nền tảng với chính sách hỗ trợ

Một tổ hợp có thể chạy được tình cờ dù đội ngũ **không cam kết hỗ trợ**. Ngược lại, một môi trường đã cam kết nhưng hiện bị test đỏ là **hồi quy cần xử lý**, không thể xóa hàng khỏi bảng để báo xanh.

Do đó cần hai cột độc lập:

- **Support policy:** có cam kết hay không.
- **Evidence/result:** đã kiểm thử ra sao, phiên bản nào, kết quả gần nhất thế nào.

Không bao giờ biến `not tested` thành `passed` hoặc nhầm `not supported` với một kết quả kỹ thuật “không thể chạy”.

## 3. Định nghĩa các mức hỗ trợ trước khi lập bảng

Một cách phân loại dễ vận hành:

| Mức | Ý nghĩa | Quy tắc thực thi |
|---|---|---|
| **Supported** | Nhóm cam kết sản phẩm hoạt động theo contract | Phải có kiểm thử định kỳ và chính sách sửa lỗi |
| **Supported with constraints** | Có cam kết nhưng với điều kiện/tính năng giới hạn | Ghi rõ điều kiện và test giới hạn |
| **Best effort** | Có thể chạy, nhưng không có đầy đủ cam kết hoặc CI tự động | Không quảng bá như được bảo đảm; ưu tiên lỗi theo policy |
| **Unsupported** | Không thuộc phạm vi hỗ trợ | Fail-fast hoặc cảnh báo rõ, không tạo kỳ vọng |
| **Untested/unknown** | Chưa có đủ bằng chứng để phân loại | Không được tự suy thành supported |
| **Deprecated** | Đang được hỗ trợ có thời hạn và có kế hoạch loại bỏ | Công bố mốc chuyển đổi, hướng di trú |

**Lưu ý:** các tên mức là **quy ước đề xuất cho một dự án**, không phải tiêu chuẩn chung của Docker, POSIX hay Microsoft. Tổ chức cần chọn định nghĩa, kỳ vọng SLA và cách xử lý ngoại lệ nhất quán.

### 3.1. Điều kiện hỗ trợ phải đo lường được

Không nên ghi “Linux mới”; nên viết một điều kiện xác định, ví dụ:

> “Linux x86_64, Bash 5.x, locale UTF-8; chạy non-interactive dưới user không đặc quyền; GNU coreutils hiện diện; pipeline CI nightly và smoke test mỗi release.”

Nhưng ghi như vậy chỉ có giá trị khi **CI thật** kiểm thử cấu hình đó và release policy thật cho phép. Với PowerShell, nên ghi phiên bản tối thiểu/chính xác, OS và module dependencies.

### 3.2. “Không hỗ trợ” cũng cần nói cách xử lý

Một script có thể **kiểm tra phiên bản** và trả thông báo:

```text
Unsupported shell runtime: expected Bash >= 4, found Bash 3.2
Exit status: nonzero
Suggested action: use the POSIX fallback or a supported Bash package
```

Đó là ví dụ mô tả. Điều kiện thực phải dựa trên tính năng được dùng: nếu script chỉ cần POSIX sh, không nên ép người dùng nâng Bash 4 một cách tùy ý.

## 4. Bắt đầu từ contract của công cụ, không bắt đầu từ bảng hệ điều hành

Trước khi viết một ma trận hàng trăm ô, hãy mô tả một lần chạy hợp lệ:

```text
Input:
  --source  <đường dẫn file có quyền đọc>
  --output  <đường dẫn file kết quả được phép ghi>
  --mode    csv | json

Behavior:
  xử lý file mà không yêu cầu người dùng nhập tương tác
  không chạy command string được tạo từ dữ liệu đầu vào
  không ghi ra ngoài output path được cấp phép

Outputs:
  stdout  = JSON có schema khi thành công
  stderr  = diagnostics, không chứa bí mật
  exit 0  = thành công
  exit !=0 = lỗi hoặc tình huống nghiệp vụ được đặc tả

Environment:
  cwd có thể bất kỳ
  stdin có thể là EOF, không có TTY
  PATH/toolchain và locale được xác định
  có timeout, hủy/dọn child process theo policy
```

Nếu yêu cầu trên chưa rõ, một hàng “Linux x86_64: pass” **không thể giải thích pass điều gì**. Ma trận cần liên kết mỗi nền tảng với một tập test và postcondition giống nhau.

### 4.1. Quy trình lập ma trận 8 bước

1. **Khoanh vùng sản phẩm:** một script, CLI, thư viện shell hay toàn bộ workflow? Những tính năng nào cần hỗ trợ?
2. **Viết contract:** input, output, exit codes, side effects, timeout, quyền và dependencies.
3. **Liệt kê chiều môi trường:** OS, kiến trúc, shell, phiên bản, toolchain, filesystem, scheduler, locale...
4. **Xếp loại rủi ro:** những chiều nào trực tiếp thay semantics của contract?
5. **Chọn các ô đại diện:** baseline, boundaries, incompatibilities đã biết, phối hợp rủi ro cao.
6. **Gán support tier và owner:** không có owner/test mà vẫn hứa hỗ trợ là cam kết không kiểm chứng được.
7. **Chạy cùng test contract:** tự động ở nơi phù hợp, kiểm thử thủ công có bằng chứng nơi chưa có runner.
8. **Cập nhật theo release:** kiểm tra regression, hỗ trợ phiên bản mới, deprecation và các ngoại lệ.

### 4.2. Tập thông tin tối thiểu của một ô

| Trường | Ý nghĩa |
|---|---|
| ID | Khóa ổn định để liên kết test/report/release |
| OS / version / architecture | Hệ điều hành, phiên bản và CPU đích |
| Shell / version / mode | Interpreter, phiên bản, interactive/noninteractive |
| Runner context | Host, container, WSL, remote, scheduler |
| Utility profile | GNU/BSD/BusyBox/native Windows; versions quan trọng |
| Locale/encoding/filesystem | Giá trị hoặc ràng buộc có tác động |
| Support tier | Cam kết hiện tại |
| Required tests | Bộ smoke/contract/security tests |
| Last evidence | CI run hoặc biên bản test có phiên bản/time |
| Known issues | Hạn chế và workaround chính thức |
| Owner / review date | Người/team quản lý và lịch xem lại |

Không cần lặp mọi thông tin cố định trên từng hàng nếu có **baseline profile** chung và các overrides được mô tả rõ. Nhưng tài liệu phải cho phép người khác tái dựng **một ô đầy đủ**, không phải đoán giả định ngầm.

## 5. Chọn chiều kiểm thử theo rủi ro thay vì tích Descartes vô hạn

Giả sử có 3 OS × 3 CPU architectures × 4 shells × 3 shell versions × 2 execution modes × 3 locale profiles × 3 filesystem profiles, tức:

\[
3 \times 3 \times 4 \times 3 \times 2 \times 3 \times 3 = 648\ \text{tổ hợp}.
\]

Trong thực tế, **nhiều ô không hợp lệ** (CMD không chạy nguyên bản trên Linux; `/bin/sh` không phải Windows shell mặc định). Những ô còn lại cũng không cần mọi test giống nhau.

### 5.1. Phân loại các chiều

- **Bắt buộc khác nhau:** shell/parser (POSIX sh, Bash, PowerShell, CMD), Windows vs POSIX path/process, local vs remote identity.
- **Có thể gom profile:** Linux distros cùng libc/toolchain, nhưng phải tách khi dùng GNU vs BusyBox utilities hoặc libc khác có ảnh hưởng.
- **Boundary cases:** bản shell thấp nhất được hỗ trợ, OS release cũ nhất, CPU ARM khi có native binary.
- **Cross-cutting:** Unicode/whitespace, stdin đóng, stderr lớn, paths không có quyền, timezone, exit codes; nên chạy theo test suite ở nhiều đại diện.
- **Tùy phạm vi:** WSL, macOS, PowerShell trên Linux, Windows Server Core, Alpine container; chỉ đưa vào khi sản phẩm thật sự cam kết hoặc cần kiểm tra rủi ro cụ thể.

### 5.2. Pairwise là kỹ thuật chọn mẫu, không phải chứng minh đúng

**Pairwise testing** cố gắng bảo đảm những cặp giá trị được đưa vào một hoặc nhiều ca thử hợp lệ. Cách này giảm số lượng tổ hợp, nhưng **không** đủ khi lỗi phụ thuộc cùng lúc ba điều kiện (ví dụ Windows + CMD + tên file có `!` khi delayed expansion bật), hoặc một platform có hành vi riêng.

Vì vậy cần bổ sung:

1. Một **baseline đầy đủ** cho mỗi họ shell được hỗ trợ.
2. Các cặp/tổ hợp rủi ro cao.
3. Các trường hợp đã từng gây regression.
4. Kiểm thử security/permission đối với privileged hoặc networked workflows.
5. Thử nghiệm end-to-end trên đúng deployment platform trước release.

### 5.3. Cách phân tầng chi phí kiểm thử

| Tầng | Khi nào chạy | Phạm vi |
|---|---|---|
| **Fast lint/static** | Mỗi commit | ShellCheck cho shell phù hợp, parser/syntax, schema, style |
| **Unit/contract** | Mỗi PR | Input/quote/error mappings, mock external dependencies |
| **Representative matrix** | Mỗi PR/merge | Các platform baseline được hỗ trợ |
| **Extended matrix** | Nightly/định kỳ | OS/versions/architectures ít phổ biến, locale/filesystem variants |
| **Release qualification** | Trước release | Những ô thuộc cam kết chính thức và integration tests bắt buộc |
| **Manual/hardware** | Theo lịch hoặc thay đổi đặc thù | Môi trường không có runner tự động, quyền/service/driver |

Nếu một ô **Supported** chỉ được test thủ công, ghi rõ cadence, evidence và owner. Không được tô “passed” khi lần chạy gần nhất đã cũ hoặc không kiểm tra phiên bản hiện tại.

## 6. Một ma trận mẫu có thể quản trị

Giả sử sản phẩm là một CLI xử lý log có hai implementation: `job.sh` viết theo POSIX sh và `job.ps1` cho PowerShell. Bộ test contract như nhau, nhưng cú pháp script khác nhau và kết quả có thể phải normalize.

| ID | OS / architecture | Runtime shell | Cách chạy | Tier | Test kỳ vọng |
|---|---|---|---|---|---|
| LNX-SH-A | Linux x86_64 | `/bin/sh` POSIX-compatible | CI noninteractive | Supported | Contract + error + UTF-8 |
| LNX-SH-B | Linux arm64 | POSIX sh | Container noninteractive | Supported with constraints | Contract + native dependency check |
| LNX-BASH | Linux x86_64 | Bash 5.x | cron/service | Supported | Contract + signal/timeout |
| MAC-SH | macOS arm64 | `/bin/sh` | Local batch | Best effort | Smoke + BSD utility variance |
| WIN-PS7 | Windows x64 | PowerShell 7.x | CI / Scheduled Task | Supported | Contract + Unicode + native args |
| WIN-PS51 | Windows x64 | Windows PowerShell 5.1 | Scheduled Task | Supported with constraints | Encoding/quote compatibility |
| WIN-CMD | Windows x64 | CMD batch wrapper | Batch | Unsupported | Đường gọi tương ứng báo lỗi/được tài liệu hóa |
| WSL-BASH | WSL2 Linux x86_64 trên Windows | Bash | Noninteractive | Best effort | Mount/path/interoperability |
| ALPINE-SH | Linux container | BusyBox ash (`/bin/sh`) | Container | Untested | Cần test utility flags trước khi nâng tier |

**Đây hoàn toàn là ma trận ví dụ**, không phải tuyên bố sản phẩm hay tổ chức đang thật sự hỗ trợ các ô này. Nhóm cần thay OS release, shell version và evidence bằng dữ liệu đo thực tế. Ví dụ “POSIX-compatible” phải được kiểm chứng đối với tập tính năng script sử dụng; chỉ đọc tên `sh` chưa đủ.

### 6.1. Phân biệt “ứng dụng chạy” và “script viết bằng shell nào”

Nếu ứng dụng host gọi một executable trực tiếp, host shell có thể không liên quan đến argv parsing; nhưng vẫn ảnh hưởng khi CI step được viết bằng `run: |` dưới Bash/PowerShell. Nếu pipeline dùng `curl | sh`, shell *lại* trở thành thành phần quan trọng.

Hãy định nghĩa ma trận theo **entrypoint thực của sản phẩm**, không theo terminal của developer đang mở khi thử nghiệm.

### 6.2. Ô được hỗ trợ có điều kiện phải có điều kiện cụ thể

Không ghi “Windows PowerShell 5.1: limited” chung chung. Ví dụ rõ hơn:

> “Hỗ trợ thao tác file text UTF-8 trong thư mục NTFS được cấp quyền; không hỗ trợ native argument chứa empty string khi đi qua wrapper legacy X; CI có fixture test path Unicode và quote, wrapper khác phải chọn PowerShell 7.”

Một hạn chế cần có **đầu vào làm tái hiện**, cách phát hiện, workaround hoặc thông báo fail rõ và kế hoạch chuyển đổi nếu cần.

## 7. Thu thập thông tin môi trường bằng công cụ chỉ đọc

Trước khi nâng một ô lên trạng thái `Supported`, thu bằng chứng trên **runner thực tế**, không chỉ thông số dự kiến của image hoặc tài liệu máy chủ.

### 7.1. Trong POSIX-like shell trên Unix

```sh
printf 'OS/kernel: '; uname -s
printf 'Kernel release: '; uname -r
printf 'Architecture: '; uname -m
printf 'Current directory: '; pwd
printf 'PATH: %s\n' "$PATH"
printf 'Locale: %s\n' "${LC_ALL-${LANG-}}"

if command -v grep >/dev/null 2>&1; then
    printf 'grep is resolvable\n'
else
    printf 'grep is missing\n' >&2
fi
```

Ví dụ này giả định có `uname`, `printf` và `grep` nếu bước kiểm tra tìm thấy. Một container tối giản có thể thiếu `uname`, và `uname -m` cho kiến trúc mà kernel/process view công bố, **không phải luôn là kiến trúc artifact đã chọn** khi chạy emulation hoặc multi-arch builds.

`/etc/os-release` là nguồn thông tin distro phổ biến trên Linux, nhưng không bắt buộc có trên mọi Unix/macOS/container. Nếu đọc file đó, **parse theo đặc tả an toàn** thay vì `eval` nội dung không tin cậy.

### 7.2. Bash: ghi phiên bản và trạng thái interactive

```bash
if [[ -z ${BASH_VERSION-} ]]; then
    printf 'This script requires Bash\n' >&2
    exit 64
fi

printf 'Bash version: %s\n' "$BASH_VERSION"
printf 'Bash major/minor: %s.%s\n' "${BASH_VERSINFO[0]}" "${BASH_VERSINFO[1]}"

case $- in
  *i*) printf 'interactive=yes\n' ;;
  *)   printf 'interactive=no\n' ;;
esac

if [ -t 0 ]; then
    printf 'stdin_tty=yes\n'
else
    printf 'stdin_tty=no\n'
fi
```

Đoạn trên **chỉ dành cho Bash**; `[[ ... ]]` và `BASH_VERSINFO` không phải POSIX sh. Khi xác định shell trong một script `#!/bin/sh`, không được lén dùng những tính năng đó.

### 7.3. PowerShell: phiên bản và nền tảng .NET

```powershell
$PSVersionTable | Format-List PSVersion, PSEdition, Platform, OS

[System.Runtime.InteropServices.RuntimeInformation]::OSDescription
[System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture
[System.Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture

Get-Location
Get-Command -Name git -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source
```

`OSDescription/OSArchitecture/ProcessArchitecture` là các thuộc tính .NET; mức chi tiết và tính sẵn có có thể khác giữa Windows PowerShell 5.1/.NET Framework và PowerShell 7/.NET mới. Một số thuộc tính của `$PSVersionTable` có thể trống trên phiên bản/platform nhất định; ghi lại **giá trị thực** thay vì suy từ field thiếu.

`Get-Command -All` có thể liệt kê alias/function trước application; muốn biết native executable, lọc `-CommandType Application` và kiểm tra path/owner/version. **Không dump toàn bộ `Env:` vào log CI**, vì biến môi trường có thể chứa credentials.

### 7.4. CMD: kiểm tra tối thiểu trên Windows

```bat
@echo off
ver
echo PROCESSOR_ARCHITECTURE=%PROCESSOR_ARCHITECTURE%
echo CD=%CD%
where.exe powershell.exe
```

`PROCESSOR_ARCHITECTURE` có thể mô tả kiến trúc **process context** và bị ảnh hưởng bởi WoW64; không dùng duy nhất biến này để kết luận host OS 32/64-bit hoặc khả năng binary tương thích. `where.exe` và `ver` cho bằng chứng về hệ thống hiện hành nhưng không tự chứng nhận quyền truy cập, tool version hoặc chính sách hỗ trợ.

### 7.5. Không dùng output quan sát như phép xác thực bảo mật

Một process không tin cậy có thể thay `PATH`, `LANG`, `SHELL` hoặc các biến mà script in ra. Lệnh `command -v` cũng có thể trỏ tới executable dưới directory user-writable. Inventory là **dữ liệu điều tra**, không thay thế kiểm tra executable integrity, authorization hay execution sandbox.

### 7.6. Nên lưu inventory ở đâu?

Một report CI có thể chứa:

```text
matrix_cell: WIN-PS7
runner_image: <định danh image/runner đã pin>
os_release: <kết quả thu thực tế>
process_arch: <giá trị thực>
shell_version: <giá trị thực>
tools: {git: <version>, python: <version>}
locale_encoding: <cấu hình và phép thử>
test_suite_revision: <commit>
result: PASS | FAIL | SKIP
artifacts: <log/test report có quyền phù hợp>
```

Đây là schema minh họa. Không lưu token, mật khẩu hay toàn bộ environment trong artifact công khai. Nếu một trường không thu được, ghi `unknown` kèm lý do, không tự điền bằng phỏng đoán.

## 8. POSIX sh không phải Bash thu nhỏ

Một trục quan trọng nhất của ma trận là **ngôn ngữ shell thực sự được chạy**, không phải hệ điều hành.

### 8.1. Cùng cú pháp trông quen, hợp đồng khác nhau

| Tính năng | POSIX sh | Bash |
|---|---|---|
| `case`, `test`, `while` | Có | Có |
| `[ ... ]` | Có qua `test` | Có |
| `[[ ... ]]` | **Không thuộc POSIX** | Có |
| Arrays indexed/associative kiểu Bash | **Không** | Có, với giới hạn phiên bản |
| `(( expression ))` là shell arithmetic command | Không thuộc POSIX command grammar | Có |
| Arithmetic expansion `$((...))` | Có | Có |
| Process substitution `<(...)` | Không | Có |
| `source file` | Không chuẩn; dùng `. file` | `source` và `.` |
| `set -o pipefail` | Không bảo đảm trên mọi sh/phiên bản POSIX môi trường đích | Có trong Bash |
| `mapfile`, `readarray` | Không | Bash (tùy version) |
| `BASH_SOURCE`, `BASH_VERSINFO` | Không | Có |

Một script `#!/bin/sh` dùng `[[ ... ]]` có thể chạy trên máy tình cờ liên kết `/bin/sh` với Bash, nhưng lỗi trên Debian/Ubuntu nơi `/bin/sh` thường là dash hoặc Alpine nơi nó thường là BusyBox ash.

### 8.2. Chọn shebang theo ngôn ngữ thực

```sh
#!/bin/sh
set -eu
if [ "$#" -ne 1 ]; then
    printf 'Usage: %s FILE\n' "$0" >&2
    exit 64
fi
printf 'Input: %s\n' "$1"
```

Đây là ví dụ theo **POSIX sh cơ bản**; `exit 64` là quy ước do script chọn, không bắt buộc bởi POSIX cho usage error.

Nếu script thật sự cần Bash:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail
values=(red blue)
printf '%s\n' "${values[@]}"
```

`/usr/bin/env bash` giúp tìm Bash theo PATH, phù hợp một số môi trường, nhưng lại phụ thuộc PATH và sự hiện diện của `env`. Với yêu cầu bảo mật hoặc deploy pin interpreter, chỉ định interpreter path đã được provision. Không chạy một script Bash bằng `sh script.sh`: cách gọi này thường **bỏ qua shebang** và chạy nó theo shell được gọi.

### 8.3. Bash version không thể chỉ định bằng “Bash có sẵn”

Một tính năng có thể có từ Bash 4 nhưng không có ở Bash 3.2 thường thấy trên các bản macOS mặc định cũ. Associative arrays (`declare -A`) không phù hợp nếu nhóm cam kết hỗ trợ Bash 3.2.

**Quy trình:** lập danh sách Bash-specific features đang dùng; xác định version tối thiểu cho từng feature bằng tài liệu và test; đưa baseline version thấp nhất vào CI. Không chỉ chạy test trên bản Bash mới nhất rồi tuyên bố hỗ trợ mọi Bash.

## 9. GNU, BSD và BusyBox: cùng tên tiện ích, khác options

Một script có thể viết theo POSIX sh nhưng vẫn **không portable** vì gọi tiện ích ngoài với extension riêng. Ví dụ GNU coreutils, BSD userland trên macOS và BusyBox trong Alpine có cùng một số tên chương trình nhưng options và output có thể khác.

### 9.1. Ma trận các nguồn sai khác phổ biến

| Tiện ích | Điều thường gây sai khác | Hướng thiết kế |
|---|---|---|
| `sed` | `-i` và cách truyền suffix backup | Dùng file tạm + move có kiểm soát, hoặc phân nhánh theo implementation |
| `date` | `-d` của GNU vs BSD `-j -f` và format | Dùng API thời gian của host hoặc chuẩn hóa input/output |
| `stat` | Format flags `-c` của GNU vs `-f` trên BSD | Dùng API filesystem hoặc adapter được test |
| `readlink` | `-f` không portable tới mọi BSD/macOS | Dùng thuật toán/API phù hợp khi thực sự cần canonical path |
| `grep` | GNU extensions như `-P`, binary/locale behavior | Dùng subset đã định nghĩa hoặc pin GNU grep |
| `find` | Predicates/options/action variants | Chỉ dùng POSIX subset hoặc test implementation |
| `xargs` | Empty-input behavior, `-r`, delimiter flags | Xử lý zero-input rõ, test tên file có dấu cách/newline |
| `sort` | Locale collation, GNU-specific flags | Chọn locale/format và test kết quả |
| `tar` | GNU/BSD/BusyBox options, metadata | Pin tool, dùng test archive round-trip |
| `ps` | Danh sách columns, flags, output | Dùng process API hoặc platform-specific adapter |

**Chú ý:** bảng mô tả nguồn rủi ro, **không khẳng định mỗi phiên bản của BSD/GNU/BusyBox đều thiếu mọi option**. Các tiện ích thay đổi theo release và distribution build flags; kết luận support phải dựa trên **tool phiên bản cụ thể**.

### 9.2. Thí dụ không portable: chỉnh file tại chỗ bằng sed

```sh
# GNU sed phổ biến có thể cho phép:
# sed -i 's/old/new/g' config.txt

# Cú pháp BSD sed phổ biến dùng tham số hậu tố backup:
# sed -i '' 's/old/new/g' config.txt
```

Không copy một trong hai dòng trên vào script cross-platform và coi là tương đương tuyệt đối. Với file cấu hình quan trọng, cần cả chính sách **atomic write/no-overwrite, symlink, permissions và backup**, không chỉ khác biệt syntax `-i`.

### 9.3. Kiểm tra dependency theo hành vi, không chỉ có tên

Thay vì chỉ:

```sh
command -v sed >/dev/null 2>&1
```

có thể có **feature test** không phá dữ liệu:

```sh
# Chỉ thao tác trên stdin demo, không sửa file.
actual=$(printf 'a\n' | sed 's/a/b/') || exit $?
if [ "$actual" != b ]; then
    printf 'sed does not satisfy the required contract\n' >&2
    exit 69
fi
```

Feature test cho biết **hành vi cần thiết** của tool đang được gọi, nhưng không thay thế việc pin executable/owner hay kiểm tra tất cả options khác. Trong privileged workflows, xác định binary từ location tin cậy thay vì tin bất kỳ `sed` nào xuất hiện trên PATH.

### 9.4. Locale có thể làm bài test text bị lệch

```sh
# Ví dụ so thứ tự phụ thuộc vào locale:
printf '%s\n' b A a | sort

# Cách buộc thứ tự theo locale C cho trường hợp phù hợp:
printf '%s\n' b A a | LC_ALL=C sort
```

`LC_ALL=C` phù hợp khi muốn hành vi byte-oriented trong một số test, nhưng không tự bảo đảm cách xử lý Unicode của người dùng. Một sản phẩm xử lý tiếng Việt cần test normalization, collation, encoding và việc dữ liệu có thật sự UTF-8; không dùng một flag locale để “chữa” mọi khác biệt văn bản.

## 10. PowerShell: Windows PowerShell 5.1 và PowerShell 7+ là hai môi trường cần phân biệt

PowerShell có thể chạy trên Windows, Linux và macOS, nhưng **cùng cú pháp `Get-ChildItem` không đồng nghĩa mọi lệnh, module, đường dẫn và native process hoạt động như nhau**.

### 10.1. Khác biệt có ảnh hưởng đến support matrix

| Chủ đề | Windows PowerShell 5.1 | PowerShell 7+ |
|---|---|---|
| Runtime nền | .NET Framework trên Windows | .NET đa nền tảng |
| Executable phổ biến | `powershell.exe` | `pwsh` hoặc `pwsh.exe` |
| Nền tảng | Windows | Windows/Linux/macOS (theo release hỗ trợ) |
| Native argument passing | Legacy behavior | Có cơ chế mới ở các phiên bản hiện đại, cần test theo mode |
| Text encoding mặc định | Nhiều cmdlet/redirect legacy behavior | Khác với 5.1; thường hướng tới UTF-8 hơn |
| Module availability | Module Windows-specific có thể hiện diện | Không mặc định mọi Windows-only module đều chạy |
| Platform APIs | Windows Registry, WMI, COM có thể dùng | Phụ thuộc OS/module; không portable nguyên |

Ma trận không nên chỉ ghi `powershell: true`. Cần version, OS, native toolchain và test riêng cho các ca quote, empty arguments, encoding và filesystem.

### 10.2. Native arguments là điểm cần thử end-to-end

```powershell
$argsForTool = @(
    '--name', 'two words',
    '--empty', '',
    '--quoted', 'a"b',
    '--unicode', 'Tiếng Việt'
)

# Giả sử $exe là một executable đáng tin cậy in argv:
# & $exe @argsForTool
```

PowerShell 7.3+ hỗ trợ biến `$PSNativeCommandArgumentPassing` với các mode phù hợp, trong khi Windows PowerShell 5.1 có legacy quoting. Cần test **argv sau khi native executable parse**, không chỉ hiển thị mảng ở PowerShell parent. `.cmd` có thêm tầng CMD parsing ngay cả khi được gọi từ PowerShell.

### 10.3. Cách kiểm tra version PowerShell trong code

```powershell
$minimum = [version]'7.2'
if ($PSVersionTable.PSVersion -lt $minimum) {
    [Console]::Error.WriteLine(
        "Requires PowerShell $minimum or later"
    )
    exit 64
}
```

**Không tự chọn mốc 7.2 cho mọi dự án**: đây là ví dụ guard. Mốc tối thiểu phải được quyết định từ API/tính năng sản phẩm thật dùng và policy deprecation. Guard chạy ở đầu script trước khi gọi tính năng chưa được runtime cũ hỗ trợ, nhưng không giúp xử lý **syntax parse-time** mà bản runtime cũ không hiểu; tránh đặt syntax không parse được trước guard nếu cần thông báo tương thích.

### 10.4. Cmdlet names và aliases không là contract portable

PowerShell trên Windows có thể có aliases `ls`, `cat` hoặc `where`, nhưng chúng không phải `/bin/ls`, `/bin/cat` hay `where.exe`. Dùng tên cmdlet đầy đủ cho script PowerShell hoặc absolute/verified native executable path cho chương trình ngoài.

PowerShell chạy trong `-NoProfile -NonInteractive` không mặc định nạp aliases/functions từ profile cá nhân. Test automation trong mode này thay vì chỉ chạy tại terminal của tác giả.

### 10.5. Streams và exit status trong PowerShell

Trong PowerShell, pipeline giữa cmdlets truyền **objects**, còn native executable thường trao đổi bytes/text qua stdout/stderr. `$?` và `$LASTEXITCODE` là hai cơ chế khác nhau; native exit code phải được kiểm tra ngay sau lệnh cần xét.

```powershell
# Ví dụ Windows có cmd.exe qua ComSpec:
& $env:ComSpec /d /c "exit /b 7"
$code = $LASTEXITCODE
if ($code -ne 0) {
    [Console]::Error.WriteLine("Native command failed: $code")
    exit $code
}
```

Lệnh này chỉ minh họa cách thu mã thất bại, **không phải test portable trên PowerShell chạy Linux**. Một ô `pwsh on Linux` cần executable/fixture khác.

## 11. CMD batch không phải PowerShell và không phải POSIX sh

Một script `.cmd` có ngữ nghĩa CMD riêng: biến `%NAME%`, delayed expansion `!NAME!`, metacharacters `&`, `|`, `>`, escaping bằng caret và cách parse command groups. Nó không thể được coi như một implementation khác của Bash hay PowerShell.

### 11.1. Cùng ý định, syntax khác nhau

| Mục tiêu | POSIX sh | PowerShell | CMD batch |
|---|---|---|---|
| Đọc biến environment | `$NAME` | `$env:NAME` | `%NAME%` |
| Kiểm tra file tồn tại | `[ -f "$p" ]` | `Test-Path -LiteralPath $p` | `if exist "path"...` |
| Chuyển diagnostic sang stderr | `printf ... >&2` | `[Console]::Error.WriteLine(...)` | `1>&2 echo ...` |
| Lưu native exit code | `rc=$?` | `$code=$LASTEXITCODE` | `set "rc=%ERRORLEVEL%"` |
| Tham số script thứ nhất | `$1` | `param(...).` | `%1` |
| Ngăn thay đổi environment vượt batch | Scope shell process | Scope/script/function | `setlocal/endlocal` |

Đây là **so sánh ý tưởng**, không phải các snippets hoàn chỉnh để copy vào mọi context. Quy tắc quote/path/error handling của từng shell cần test riêng. Đặc biệt, `%ERRORLEVEL%` được mở rộng khi CMD parse command group; không đặt mã đọc status trong một block làm nó phản ánh giá trị cũ.

### 11.2. Test CMD khi input chứa metacharacters

Các tên dữ liệu cần test gồm:

```text
my report.txt
data&stats.txt
cost^plan.txt
important!file.txt
name%2026.txt
Tiếng Việt.txt
```

Trong một số chế độ delayed expansion, ký tự `!` có thể bị xử lý dù bạn đã quote đường dẫn bằng dấu nháy kép. Tên chứa `%` lại chịu rủi ro tại các tầng expansion khác, nhất là khi dựng command string và gọi `cmd /c`. Vì vậy ma trận CMD phải có **tests thực nhận input**, không chỉ ghi “quoted paths supported”.

### 11.3. Một batch tối giản để kiểm tra noninteractive status

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

if "%~1"=="" (
    1>&2 echo Usage: job.cmd INPUT_PATH
    endlocal & exit /b 64
)

if not exist "%~1" (
    1>&2 echo Input not found
    endlocal & exit /b 66
)

echo Input found
endlocal & exit /b 0
```

Mẫu chỉ minh họa basic batch flow, không đủ để bảo vệ mọi tên file không tin cậy chứa `%`, `!`, quote và path đặc biệt. `if exist` là kiểm tra tồn tại, không phải authorization check hoặc bảo đảm file không thay giữa kiểm tra và dùng. Với một tool xử lý input phức tạp, cân nhắc native executable hoặc PowerShell API `-LiteralPath`.

### 11.4. DOSKEY macros và CMD AutoRun không là dependency được hỗ trợ

Macro `doskey ll=...` thường phục vụ console tương tác; batch không nên phụ thuộc macro từ một phiên trước. `cmd /d /c` có thể giảm ảnh hưởng AutoRun cho CMD instance mới, nhưng không biến môi trường thành sạch hoàn toàn. Ma trận nên ghi rõ **run from fresh process, no interactive profile**.

## 12. Windows, WSL, Git Bash, MSYS2, Cygwin và containers là những profile khác nhau

Tất cả có thể xuất hiện trên cùng một laptop Windows, nhưng process/environment/filesystem semantics khác nhau. Từ “Bash trên Windows” có thể chỉ:

- Bash chạy trong một **Linux distro của WSL**, sử dụng Linux APIs và có quy tắc path interoperability riêng.
- Bash của **Git for Windows**, dựa trên MSYS2 runtime và hỗ trợ tích hợp một số Windows executables.
- Bash của **MSYS2/Cygwin**, cung cấp lớp môi trường POSIX trên Windows với các quy tắc chuyển path/argv riêng.
- Bash trong **Linux container** chạy qua container backend phù hợp.
- Một phiên SSH tới **Linux host** từ máy Windows, nơi code thực chạy trên host từ xa.

**Không gộp các profile này thành một hàng “Windows Bash”.** Cần ghi shell executable, runtime, filesystem mount và mục tiêu native commands.

### 12.1. Path translation và newline

```text
Windows path: C:\Users\Example\file.txt
WSL path:     /mnt/c/Users/Example/file.txt  (phổ biến, không bắt buộc)
POSIX path:   /home/example/file.txt
```

Không dùng phép replace `\` thành `/` để coi mọi Windows path đã thành Linux path hợp lệ. Drive mapping, UNC shares, symbolic links và mount points không có ánh xạ đơn giản cho mọi trường hợp. Khi cần WSL path conversion, dùng tiện ích/interface được WSL cung cấp trong môi trường thực và kiểm thử path Unicode/space/network.

### 12.2. Process architecture và binary format

Một Linux ELF binary không trực tiếp trở thành Windows PE executable chỉ vì chạy một shell tên Bash. Tương tự, `pwsh` đa nền tảng không làm một Windows-only native module chạy trên Linux. Nếu application phụ thuộc binary, matrix cần ghi **đúng OS ABI, architecture và runtime dependencies** của executable, không chỉ shell.

### 12.3. Filesystem permission không portable từng bit

Một `chmod 700` có ngữ nghĩa Unix/POSIX-like, trong khi Windows NTFS DACL và UAC access token có mô hình khác. Trong WSL với DrvFs mount, POSIX mode hiển thị còn phụ thuộc mount options/metadata và Windows ACL thực tế. Không quyết định authorization chỉ bằng output `ls -l` nếu path thuộc Windows mount hoặc network share.

### 12.4. Remote session không bảo đảm login/profile như terminal

`ssh server command` có thể thực thi command trong shell/session không tương tác, với PATH/profile khác khi đăng nhập SSH interactive. `ssh -T` tắt pseudo-terminal allocation; stdout/stderr/exit codes cần được thu đúng, và host key phải được xác minh theo policy. Ma trận nên có ít nhất một ca chạy **từ xa/headless** nếu đó là đường triển khai chính thức.

## 13. Test contract xuyên nền tảng: một mục tiêu, nhiều implementation

Một ma trận hữu ích không chỉ hỏi “script exit 0 không?”, mà dùng **bộ yêu cầu chung** để đánh giá Bash/PowerShell/CMD có thực hiện đúng cùng nghiệp vụ hay không.

### 13.1. Ví dụ contract của công cụ lọc báo cáo

Giả định CLI tên `report-filter`:

```text
Inputs:
  input path, literal search pattern, output format json/csv

Positive case:
  input có hai dòng khớp -> trả số dòng khớp = 2

Expected behavior:
  hỗ trợ path có khoảng trắng và tiếng Việt theo encoding đã công bố
  không hỏi prompt
  không in log vào stdout nếu stdout phải là JSON
  không tìm command bằng alias của phiên trước
  không ghi ngoài output directory được phép

Negative cases:
  input không tồn tại -> nonzero + diagnostic
  permission denied -> nonzero, không tự sudo/elevate
  thiếu dependency -> fail-fast, có thông báo
  stdin EOF -> không treo
  SIGTERM/cancel -> không để process con chạy vô hạn
```

Mỗi implementation phải tạo kết quả phù hợp **schema và semantics**. Nếu một nền tảng không thể bảo đảm Unicode filename hoặc atomic rename, đánh dấu giới hạn cụ thể, không làm ngơ test.

### 13.2. Một nhóm tests có thể tái sử dụng

| Test ID | Input/điều kiện | Điều cần xác minh |
|---|---|---|
| ARG-001 | Argument thông thường | Số lượng và giá trị args đúng |
| ARG-002 | Path có space, tab nếu hỗ trợ | Không bị tách argument ngoài ý muốn |
| ARG-003 | Argument rỗng | Đúng semantics theo CLI target |
| ARG-004 | Quote/dấu nháy bên trong | Không bị parser thêm/xóa ngoài hợp đồng |
| ARG-005 | Dữ liệu bắt đầu `-` | Không bị coi là option trái phép |
| ARG-006 | Shell metacharacters | Không biến thành command injection |
| FS-001 | Path Unicode | Đọc/ghi đúng file theo encoding/OS |
| FS-002 | File thiếu | Nonzero, thông báo rõ |
| FS-003 | File không có quyền | Nonzero, không tự mở ACL |
| FS-004 | Symlink/mount | Không vượt scope authorization |
| TXT-001 | CRLF/LF | Chuẩn hóa theo hợp đồng hoặc báo unsupported |
| TXT-002 | UTF-8/BOM | Không tạo ký tự lỗi trong output |
| ENV-001 | PATH tối thiểu | Dependency tìm đúng hoặc fail rõ |
| ENV-002 | Locale khác nhau | Output machine-readable vẫn ổn định |
| PROC-001 | stdin EOF, không TTY | Không chờ prompt |
| PROC-002 | Native command nonzero | Không báo pass giả |
| PROC-003 | Pipeline producer fail | Lỗi không bị stage cuối che |
| PROC-004 | stderr output lớn | Không deadlock |
| PROC-005 | Timeout/cancel | Process và descendants được dọn theo policy |
| SEC-001 | User thường | Không cần quyền cao ngoài contract |
| SEC-002 | Input không tin cậy | Không eval/chạy executable do user tùy chọn |

### 13.3. Chuẩn hóa test input, không chuẩn hóa mất lỗi

Một test có thể normalize **newline output** nếu contract cho phép LF/CRLF khác nhau. Nhưng không được strip mọi whitespace rồi bỏ qua chuyện argument bị tách sai. Có thể normalize separators khi so path logic, nhưng không che việc code truy cập **file khác**. Chọn normalization theo yêu cầu nghiệp vụ, không theo cách dễ làm test xanh.

## 14. Quoting và ranh giới arguments: phép thử quan trọng nhất

Portability bug thường xuất hiện ở lúc **shell parser chuyển command text thành arguments**. Các hệ POSIX, PowerShell, CMD và Windows native executables có luật riêng.

### 14.1. Tách data khỏi code khi gọi trực tiếp

Trong Python:

```python
import subprocess

# Dành cho môi trường Unix đã có executable ở path tin cậy.
subprocess.run(
    ["/usr/bin/grep", "-F", "--", "a b", "/data/my report.txt"],
    check=False,
    timeout=10,
)
```

Mảng argument giữ `a b` và `/data/my report.txt` là hai giá trị riêng, không gửi chúng qua shell. Tuy vậy, `grep` cần hỗ trợ options đã dùng và filepath phải được authorized.

### 14.2. Đừng dùng `eval` để “chữa” quoting

```sh
# Không dùng với input từ request/file chưa tin cậy:
# cmd="grep -F $pattern $filename"
# eval "$cmd"
```

`eval`, PowerShell `Invoke-Expression` và `cmd /c` với command text ghép từ input đều có thể biến **dữ liệu thành mã**. Ma trận an toàn phải kiểm tra các ký tự như `;`, `&`, `|`, `$()`, quote, newline theo từng parser.

### 14.3. Kiểm tra native argv thực nhận trên Windows

Trên Windows, process creation API thường nhận command-line string và **program đích** tách lại args theo runtime/parser của nó. Thế nên một argument list ở .NET/Python/PowerShell parent không tự chứng minh child nhận đúng empty argument hay embedded quote.

Fixture in argv nên cho kết quả dạng:

```json
{
  "argc": 5,
  "args": ["", "two words", "a\"b", "Tiếng Việt", "-optionlike"]
}
```

**Đây là mẫu output**, không phải kết quả test đã chạy. Đối chiếu số phần tử, từng byte/code point theo contract, dưới phiên bản PowerShell và target executable thật. Batch `.cmd` phải có một hàng test riêng vì có thêm CMD parsing.

### 14.4. Option injection không biến mất khi bỏ shell

Một tên file `--output=/unsafe/path` được truyền **nguyên một argument** nhưng có thể bị chương trình đích coi là option. Với tool hỗ trợ `--`, dùng nó để tách options và operands; nếu không, thiết kế input validation/argument placement theo chính tool. **Mảng argv không tự là sandbox.**

### 14.5. Tiêu chí pass phải đụng dữ liệu thật

Một test chỉ chạy `echo "hello world"` không chứng minh script xử lý path có space đúng, vì echo có thể là builtin và parser nhận string khác. Test cần file demo có tên khó, hash/nội dung kỳ vọng và hậu kiểm rằng **đúng file** đã được xử lý, không thêm file khác.

## 15. Encoding, newline, locale và timezone

Tính di động không chỉ là “chạy được lệnh”; cùng dữ liệu có thể bị diễn giải khác do encoding và locale.

### 15.1. File text LF, CRLF, BOM và encoding

| Ca kiểm thử | Vấn đề thường gặp | Kỳ vọng cần định nghĩa |
|---|---|---|
| Shell script có CRLF | Unix shebang có thể chứa `\r` làm interpreter path sai | Repo kiểm soát line ending cho script |
| Text input CRLF/LF | Regex, split line, hash khác | Chuẩn hóa hay bảo toàn, theo contract |
| UTF-8 có BOM | Tool có thể coi BOM là một phần dữ liệu | Được hỗ trợ/loại bỏ theo quy tắc |
| UTF-16LE text | Cmdlet/utility đọc sai nếu giả UTF-8 | Chọn encoding tường minh hoặc fail rõ |
| Legacy code page | Tên file và stdout trên Windows có thể méo | Test end-to-end theo toolchain thực |
| Unicode normalization | Hai chuỗi hiển thị giống có code points khác | Hợp đồng so khớp/chuẩn hóa rõ |

Trong Linux shebang, byte carriage return `\r` ở cuối dòng `#!/bin/bash\r` có thể khiến kernel/interpreter tìm sai path, dẫn tới “bad interpreter” hoặc lỗi tương tự. Không kết luận mọi file CRLF đều lỗi; với interpreter được gọi bằng `bash script.sh` behavior khác shebang execution và vẫn có ảnh hưởng ký tự CR trong code.

### 15.2. Thử bằng file fixture đã xác định bytes

Nên lưu fixtures hoặc sinh chúng bằng test harness:

```text
ascii-lf.txt
ascii-crlf.txt
utf8-nfc.txt
utf8-nfd.txt
utf8-bom.txt
utf16le.txt
binary-data.bin
```

Mỗi fixture cần ghi encoding/byte checksum và kỳ vọng, không chỉ “file trông đẹp trên editor”. Đừng dùng PowerShell `Out-File` mặc định ở mọi phiên bản rồi đoán bytes giống nhau; Windows PowerShell 5.1 và PowerShell 7 có khác biệt encoding defaults.

### 15.3. Locale và sorting

`sort`, `grep`, pattern ranges, case conversion và chương trình format số/ngày có thể bị locale ảnh hưởng. Nếu output được máy parse, chọn một định dạng như JSON hoặc ISO 8601 kèm timezone và cấu hình rõ. Nếu nghiệp vụ là xử lý tiếng Việt, test Unicode thực thay vì ép `LC_ALL=C` cho mọi tác vụ.

### 15.4. Timezone và DST

Một job hẹn chạy lúc `02:30` local có thể gặp thời điểm bị lặp hoặc không tồn tại khi đổi DST ở một số vùng. Cron, Task Scheduler và CI provider còn có timezone semantics riêng. Support matrix cho scheduler phải có timezone policy, UTC timestamps, deadline và test ở ngày chuyển đổi DST nếu sản phẩm có chức năng liên quan.

### 15.5. Đừng dùng terminal display làm bằng chứng encoding

Terminal font, code page và rendering có thể hiển thị một chuỗi khác bytes thực của stdout/file. Test phải kiểm tra bytes/code points hoặc parsed data theo schema; một biểu tượng “Tiếng Việt” nhìn đúng trên màn hình chưa chứng minh path Unicode chạy đúng ở filesystem.

## 16. Filesystem: case sensitivity, symlink, ACL và mount semantics

Một script chạy tốt trên ext4 có thể gặp lỗi khi dùng NTFS, APFS hoặc network filesystem. Support matrix cần phản ánh **filesystem behavior được yêu cầu**, không chỉ tên OS.

### 16.1. Case sensitivity và case preservation

Một số volumes/filesystems phân biệt tên `Config.json` và `config.json`, một số không. macOS thường có filesystem cài đặt case-insensitive theo mặc định, nhưng vẫn có cấu hình case-sensitive; NTFS có semantics/config riêng. Không suy “macOS luôn insensitive” hoặc “Windows không hỗ trợ tên phân biệt hoa thường”.

Với app cần hai file cùng path chỉ khác case, đó là **giới hạn quan trọng**. Test trong volume thực sự được dùng, kể cả container bind mount từ host.

### 16.2. Permission bits vs ACL

Trên Unix, mode bits, ACL, owner/group, umask và mount options ảnh hưởng quyền. Trên Windows, NTFS DACL, token groups, integrity và share permissions ảnh hưởng effective access. WSL DrvFs có lớp ánh xạ riêng.

Một file `chmod +x` trên Linux có thể cần execute bit để chạy bằng `./script.sh`; nhưng gọi `sh script.sh` có semantics khác, và Windows PowerShell `.ps1` chịu execution policy/authorization/host rules khác. **Đừng coi chmod là phép thay tương đương cho Windows ACL hoặc execution policy.**

### 16.3. Symlinks, canonical paths và TOCTOU

`realpath` và `readlink -f` không có cùng mức phổ biến/flags trên mọi Unix. Windows có symlinks, junctions và reparse points. Nếu workflow dùng canonicalization để giới hạn đường dẫn input, phải test:

- Symlink trỏ ra ngoài allowed directory.
- Directory bị thay giữa validation và open.
- Path chứa `..`, Unicode, dấu cách và trailing separators.
- Network share/mount bị rút hoặc đổi quyền.
- Case normalization và path prefix checks.

**Kiểm tra string path không thay thế filesystem access check thật.** Với operation nhạy cảm, dùng API hỗ trợ thao tác qua file descriptors/handles và no-follow/no-overwrite policy phù hợp.

### 16.4. Atomic operations và filesystem boundaries

Rename/move có thể có bảo đảm atomicity **trong một filesystem** nhưng không tương đương khi chuyển cross-device hoặc qua network volume. `mv` có thể fallback copy/delete trong những tình huống, còn API Windows/NTFS có semantics riêng.

Khi contract yêu cầu “không tạo output dở dang”, ma trận phải thử **đúng loại storage** của deployment, nhất là NFS/SMB/mounted volumes. Đừng chỉ test trên filesystem local của CI runner rồi suy mọi remote share an toàn.

### 16.5. Path length, separator và tên hợp lệ

Windows có các quy tắc reserved names, path prefixes và giới hạn tùy API/config; Unix có byte NUL và `/` là separator. Ký tự `\` thường là separator/path syntax Windows nhưng có thể là ký tự tên file trên POSIX.

Ma trận nên chọn boundary tests cho path dài, tên có dấu cách/tab/Unicode, dấu `-` đầu filename và tên case-colliding khi nghiệp vụ cần. Không đòi người dùng đổi tên file hợp lệ chỉ để tránh quoting bug trong script.

## 17. Process, pipeline, tín hiệu và exit status trên nhiều OS

Một shell script có thể chạy đúng phần “happy path” nhưng thất bại khi cần cancel, xử lý pipe bị đóng, child treo hoặc diagnostic chứa nhiều dữ liệu.

### 17.1. Exit code của một command và pipeline

Trong POSIX sh và Bash mặc định, status pipeline thường phản ánh **lệnh cuối**, không tự tổng hợp mọi stage. Bash có `pipefail` và mảng `PIPESTATUS`; không nên giả định POSIX sh/CMD đều có tiện ích đó.

```bash
# Bash:
set -o pipefail
producer | consumer
rc=$?
printf 'Pipeline status: %s\n' "$rc"
```

Mẫu code giả định `producer`/`consumer` tồn tại; không phải lệnh chạy độc lập. Nếu producer trả 1 theo nghĩa “không thấy match”, `pipefail` có thể khiến pipeline nonzero dù consumer tạo output có vẻ đúng. Test contract phải **phân loại mã theo chương trình**, không chỉ áp `exit != 0` chung chung.

### 17.2. Native command trong PowerShell

`$LASTEXITCODE` có thể cho native exit code khi gọi external program, trong khi `$?` phản ánh success state của pipeline/command gần nhất. Với PowerShell 7 và settings như `$PSNativeCommandUseErrorActionPreference`, hành vi error reporting có thể khác giữa versions. Nên test fixture native trả lần lượt 0, 1 và 7, xem kết quả thực của wrapper.

### 17.3. Process groups/trees và cancellation

Trên POSIX, signal/process groups/sessions có semantics riêng; trên Windows, Job Objects, console control events và process creation flags phục vụ một số nhu cầu tương đương nhưng **không dùng cùng API**. Shell/job control khi có TTY cũng khác khi chạy headless.

Một tool được gọi qua `sh -c` có thể tạo shell process ngoài process ứng dụng. Nếu parent kill chỉ PID shell, descendants có thể còn chạy. Ma trận nên có ca “cancellation with grandchildren” trong OS/runtime có hỗ trợ và đo hậu điều kiện, không mặc định `kill(pid)` nghĩa dừng toàn job.

### 17.4. Stdout/stderr là luồng riêng

Nếu parent redirect hai kênh vào pipes rồi đọc stdout tới EOF trước khi đọc stderr, child có thể bị chặn khi stderr pipe đầy. Test `PROC-004` nên có fixture sinh dữ liệu vừa đủ để kiểm tra **drain đồng thời** và max buffer policy.

Đừng gộp stderr vào stdout nếu stdout là JSON/CSV machine-readable. Trong PowerShell, native pipeline/encoding behavior còn thay theo version; kiểm tra bytes/objects theo contract.

### 17.5. No TTY và input EOF

Một CLI có thể tự động hiển thị prompt, pager hoặc ANSI màu khi thấy terminal. Trong cron/CI, stdin có thể đóng và không có PTY. Test dưới runner **noninteractive** và xác minh chương trình fail rõ khi thiếu input, không treo chờ password hay người bấm Enter.

### 17.6. Return code không bằng postcondition

Một lệnh trả 0 không tự bảo đảm output đã được ghi bền vững hoặc remote service đạt readiness. Cần kiểm tra artifact, checksum, health endpoint hoặc transaction trạng thái thật. Ma trận release có thể gồm **postcondition tests** bên cạnh exit status.

## 18. Môi trường headless, profiles và dependencies ngầm

Nhiều khác biệt giữa “máy tôi” và runner đến từ trạng thái phiên, không phải OS.

### 18.1. Interactive Bash và cron không giống nhau

Bash interactive có thể nạp `~/.bashrc`, alias, functions và PATH từ version manager; cron không nhất thiết nạp các thứ đó. `BASH_ENV` có thể ảnh hưởng noninteractive Bash khi được đặt. Đừng giải quyết bằng `source ~/.bashrc` trong job có quyền cao: đó là code tùy chỉnh có thể gây side effects.

### 18.2. PowerShell profiles và Task Scheduler

`pwsh -NoProfile -NonInteractive -File job.ps1` giúp loại phụ thuộc profile và prompt không mong muốn, nhưng không tự đặt cwd, quyền, module versions hay environment. Trong Task Scheduler, trường `Start in` (working directory) và principal chạy task cần được ghi rõ ở ma trận.

### 18.3. CMD AutoRun và DOSKEY

`cmd /d /c` tắt AutoRun cho CMD invocation tương ứng; DOSKEY macros phục vụ console tương tác và không nên được dùng làm dependency của batch. Điều đó không xóa mọi environment variables, PATH, registry policy hay quyền process.

### 18.4. Remote SSH, Docker và Kubernetes

Một SSH command không tương tác, Docker container chạy từ image, và Kubernetes Pod đều có process context khác terminal host. Khi test, thu thông tin **phía thực chạy** chứ không chỉ từ máy gọi lệnh. Nếu CI sử dụng Linux container trên Windows host, matrix ID cần nêu rõ target OS/shell trong container.

### 18.5. Dependency preflight

Một script nên kiểm tra những **chương trình thực** cần chạy (version/capability/path) trước thao tác có side effects. Nhưng:

```sh
command -v git >/dev/null 2>&1
```

chỉ cho biết tên `git` được shell phân giải; không chứng minh executable có quyền hoặc đúng version. Nếu thao tác privileged, dùng allowlisted paths và kiểm tra ownership/permissions theo policy. Với binary version-sensitive, thực hiện một **feature/version test** có expected output, không chỉ tìm thấy tên lệnh.

## 19. Lưu ma trận thành dữ liệu có cấu trúc và có thể review

Markdown giúp người đọc hiểu cam kết, nhưng một tập dữ liệu có cấu trúc làm nguồn sự thật sẽ giúp CI và release automation thực thi/đối chiếu. Với hệ thống lớn, bạn có thể dùng YAML/JSON để khai báo matrix cell definitions và sinh bảng tài liệu từ cùng dữ liệu.

### 19.1. Một ví dụ YAML giả định

```yaml
schema_version: 1
product: "report-filter-cli"
contract_suite: "shell-contract-v3"
review_cycle: "per-release"

profiles:
  linux_posix:
    os_family: linux
    shell: /bin/sh
    launch: noninteractive
    locale_policy: utf8
    utilities: posix_subset
  windows_ps:
    os_family: windows
    shell: pwsh
    launch: noninteractive_no_profile
    encoding_policy: utf8

cells:
  - id: LNX-SH-A
    profile: linux_posix
    architecture: x86_64
    os_release: "Ubuntu 24.04 LTS"
    support: supported
    tests: [smoke, contract, negative]
    owner: runtime-team
  - id: WIN-PS7
    profile: windows_ps
    architecture: x64
    os_release: "Windows Server 2022"
    shell_version_range: ">=7.3,<8.0"
    support: supported
    tests: [smoke, contract, unicode_paths, native_argv]
    owner: runtime-team
  - id: ALPINE-SH
    profile: linux_posix
    architecture: x86_64
    userland: busybox
    support: untested
    tests: [smoke, utility_compatibility]
    owner: runtime-team
```

Đây là **schema minh họa**, không phải file cấu hình được CI system tự hiểu. Các tên release trong ví dụ **không có nghĩa dự án thực tế đang hỗ trợ chúng**; nhóm phải thay bằng release đúng với phạm vi và bằng chứng kiểm thử. Các version ranges và identifiers cần có schema/parser validation nếu dùng để điều khiển test.

### 19.2. Tách “tuyên bố hỗ trợ” và “kết quả test”

Không đưa `last_result: pass` vào YAML policy rồi quên cập nhật. Nên:

- File **policy** có support tiers, OS/runtime constraints, required tests, owner, rationale.
- **Test results** do CI tạo mỗi lần, chứa commit, build ID, environment fingerprint, timestamp, pass/fail/skip, artifacts.
- **Release report** đối chiếu policy với test results mới nhất theo đúng release candidate.

Một ô vẫn có `support: supported` khi test đỏ, nhưng trạng thái release phải **BLOCKED/FAILED**, không bí mật đổi support tier để release qua.

### 19.3. Cần validate schema và các giá trị hợp lệ

Kiểm tra ít nhất:

1. Không trùng `id`; mỗi ID map một môi trường xác định.
2. Không thiếu shell/OS/version khi tier là Supported.
3. Một ô Unsupported không vô tình được đánh dấu required release gate.
4. Mỗi required test phải có test implementation hoặc một ngoại lệ được phê duyệt.
5. Mỗi ô có owner và lịch review.
6. Các trường placeholder/unknown không được dùng như thông tin thật trong public support statement.
7. Hàng kết quả CI phải khớp ID của chính sách; không để CI báo pass cho một profile khác.

### 19.4. Không đặt secret vào support matrix

Ma trận có thể ghi `secret_provider: vault` hoặc `auth_mode: workload-identity`, nhưng không nên chứa token/mật khẩu, private URL có embedded credentials hoặc file contents nhạy cảm. CI artifacts và report phải che những field này, kể cả khi một lệnh `env` vô tình in chúng.

## 20. Từ ma trận sang CI: test đúng shell trong đúng môi trường

Một test matrix thật có hai mục tiêu: **đưa code đến đúng host/runner** và **gọi đúng interpreter/entrypoint**. Thay đổi một mục mà không thay đổi mục kia có thể khiến test xanh giả.

### 20.1. Ví dụ workflow CI có hai họ shell

```yaml
# Minh họa GitHub Actions. Những file tests/* phải có trong repo;
# runner labels và action versions cần được pin/review theo policy.
name: Shell portability contracts
on: [push, pull_request]

jobs:
  posix-shell:
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-24.04, macos-15]
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@v4
      - name: Test POSIX sh implementation
        shell: bash
        run: |
          sh ./tests/contract-posix.sh

  powershell:
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-24.04, windows-2022]
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@v4
      - name: Test PowerShell implementation
        shell: pwsh
        run: |
          & ./tests/contract-pwsh.ps1
```

**Giải thích quan trọng:**

- Đoạn trên chỉ là **ví dụ**, không có bằng chứng các runner labels/action versions vẫn được nhà cung cấp phục vụ ở thời điểm bạn dùng. Xác minh theo CI provider thực tế.
- `shell: bash` là shell chạy **CI step**, nhưng lệnh `sh ./tests/contract-posix.sh` chủ động chọn shell **đích cần kiểm thử**. Không nhầm hai lớp.
- PowerShell job dùng `shell: pwsh` để chạy PowerShell test, có thể cần setup `pwsh` nếu runner tự quản không cài.
- Cần thêm Windows PowerShell 5.1/ CMD/WSL/container jobs nếu chính sách thực sự cam kết; sample không tự kiểm thử chúng.
- Trong production có thể pin CI actions bằng **full commit SHA**, kiểm soát permissions/secrets của workflows và runner images; `actions/checkout@v4` chỉ mang tính minh họa dễ đọc.

### 20.2. Chạy Bash mới nhất không kiểm thử Bash cũ nhất

Nếu support policy có Bash 3.2 hoặc PowerShell 5.1, runner hiện đại mặc định dùng Bash 5.x/PowerShell 7.x **không đủ**. Cần cài/runtime pin version phù hợp, dùng runner/container test tương ứng hoặc một môi trường thủ công có evidence. Trường hợp không thể tự động hóa phải được đánh dấu `manual-required` với owner/cadence.

### 20.3. Cần so sánh environment fingerprint của CI

Trong mỗi cell, thu tối thiểu OS release, process architecture, interpreter version, relevant utility versions, locale/encoding, filesystem profile và test suite revision. Không hard-code “ubuntu-latest chắc là Ubuntu X” trong report. Tag/runner image có thể được cập nhật mà không thay workflow code.

### 20.4. Matrix expansion là test strategy, không phải support policy

Không lấy danh sách từ workflow CI làm nguồn duy nhất của “đã hỗ trợ”. CI có thể tạm skip một ô do runner outage; điều đó **không xóa cam kết sản phẩm**. Ngược lại CI có thể chạy exploratory profile chưa được hỗ trợ chính thức.

### 20.5. Gating và flaky tests

Với supported cells:

- Một failure thực thuộc required test phải **block release** hoặc có ngoại lệ được review, hết hạn.
- Runner/network outage là trạng thái **INCONCLUSIVE**, không phải PASS.
- Flaky test được điều tra và có kế hoạch sửa; không tự retry vô hạn rồi chỉ chọn lần xanh.
- Một skip phải có reason rõ, không tự biến skipped tests thành tổng kết “all passed”.
- Nếu một ô chỉ kiểm thử nightly, report release cần link tới evidence còn hiệu lực theo policy.

## 21. Viết test harness xác minh hành vi, không chỉ in phiên bản

Một bước CI `bash --version` chứng minh Bash hiện diện, nhưng không chứng minh script chạy đúng. Test harness phải tạo input có chủ đích, gọi script đích với environment và arguments xác định, thu stdout/stderr/status và kiểm tra **hậu điều kiện**.

### 21.1. Ví dụ harness POSIX sh

Giả định repository đã có `scripts/count-lines.sh` nhận `INPUT_FILE LITERAL_PATTERN`, in **số dòng khớp** lên stdout, trả 0 khi xử lý hợp lệ (kể cả không match); khi lỗi, trả nonzero và in diagnostic lên stderr.

```sh
#!/bin/sh
set -eu

# TEST_ROOT là workspace cô lập, ghi được do runner cung cấp.
: "${TEST_ROOT:?TEST_ROOT is required}"
: "${SCRIPT_PATH:?SCRIPT_PATH is required}"

input="$TEST_ROOT/my report.txt"
printf 'READY\nskip\nREADY\n' > "$input"

if result=$(sh "$SCRIPT_PATH" "$input" READY); then
    :
else
    rc=$?
    printf 'FAIL: count-lines exited %s\n' "$rc" >&2
    exit 1
fi

if [ "$result" != 2 ]; then
    printf 'FAIL: expected 2, got %s\n' "$result" >&2
    exit 1
fi

printf 'PASS: literal match with space in path\n'
```

**Điểm thiết kế:** harness nhận `TEST_ROOT` do runner quản lý, **không tự tạo hoặc xóa directory bất kỳ** theo input. Status được thu ngay trong nhánh `else`. Test này chưa chứng minh bytes Unicode/CRLF hoặc security; các mục đó cần fixtures riêng. Nếu file `count-lines.sh` là Bash-specific, không gọi nó bằng `sh` để làm test POSIX; ở đây giả định implementation thực là POSIX sh.

### 21.2. Thêm negative test không phá môi trường

```sh
#!/bin/sh
set -eu
: "${TEST_ROOT:?}"
: "${SCRIPT_PATH:?}"

missing="$TEST_ROOT/does-not-exist.txt"

if sh "$SCRIPT_PATH" "$missing" READY >/dev/null 2>&1; then
    printf 'FAIL: missing input incorrectly accepted\n' >&2
    exit 1
fi

printf 'PASS: missing input rejected\n'
```

Mẫu trên chỉ xác nhận **nonzero**, chưa chứng minh mã lỗi/thông điệp cụ thể. Trong test thực, thu stderr và so theo schema có chuẩn hóa path, nhưng không strip mọi lỗi. Test quyền cần môi trường riêng và identity/ACL được provision trước, không làm `chmod 000` trên shared host rồi để lại file không đọc được.

### 21.3. Ví dụ harness PowerShell 7

```powershell
param(
    [string]$TestRoot,
    [string]$ScriptPath
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

if ([string]::IsNullOrWhiteSpace($TestRoot) -or
    [string]::IsNullOrWhiteSpace($ScriptPath)) {
    throw 'TestRoot and ScriptPath are required'
}

$inputPath = Join-Path -Path $TestRoot -ChildPath 'my report.txt'
[System.IO.File]::WriteAllText(
    $inputPath,
    ('READY' + [char]10 + 'other' + [char]10 + 'READY' + [char]10),
    ([System.Text.UTF8Encoding]::new($false))
)

# Gọi process PowerShell 7 mới để xác minh exit code end-to-end.
$output = & pwsh -NoProfile -NonInteractive -File $ScriptPath `
    -InputFile $inputPath -Pattern READY
$exitCode = $LASTEXITCODE

if ($exitCode -ne 0 -or [string]::Join('', $output) -ne '2') {
    throw "FAIL: exit=$exitCode output=$output"
}

Write-Output 'PASS: PowerShell count-lines contract'
```

Mẫu giả định runner có `pwsh` đúng phiên bản, script đích có CLI parameters tương thích và `TestRoot` là thư mục test đã tạo, có quyền ghi. Nó kiểm tra **một ca** và chưa thu bounded stderr, timeout hay cancellation. Để test Windows PowerShell 5.1, tạo job riêng dùng `powershell.exe` dưới Windows với bộ fixtures tương ứng, không tuyên bố code chạy PowerShell 7 là đủ.

### 21.4. Đừng để harness vô tình chạy sai shell đích

Tách ba tầng:

- **Orchestrator:** CI workflow và step shell (có thể là Bash hay PowerShell).
- **Target interpreter:** `sh`, Bash, `pwsh`, `powershell.exe`, CMD.
- **Workload under test:** script hoặc CLI thật của dự án.

Trong ví dụ GitHub Actions phía trên, `shell: bash` là shell chạy **CI step**, còn `sh ./tests/contract-posix.sh` chủ động chọn shell **đích đang được kiểm thử**. Không lấy lựa chọn của step shell làm bằng chứng cho interpreter của script đích.

### 21.5. Thu exit code của chương trình đích, không của lệnh log

```sh
# Anti-pattern nếu cần exit code thật của ./job.sh:
./job.sh | tee job.log
echo "finished"
```

Pipeline/lệnh cuối có thể che lỗi `job.sh`. Nếu cần POSIX sh portable, có thể redirect stdout/stderr vào file tạm **trong workspace test đã provision**, thu status `job.sh` trước khi in log, rồi kiểm tra postconditions. Nếu dùng Bash và pipeline, `pipefail` có ích khi phù hợp, nhưng không thay thế việc hiểu status của từng stage.

### 21.6. Test harness không được tự có side effects ngoài phạm vi

Hạn chế việc chạy test trên live data, production registry, shared workspace hoặc secrets thật. Trước khi dọn file/volume do test tạo, xác minh path thuộc đúng test root. Với các test phải thay ACL, stop service hoặc đo tín hiệu, sử dụng môi trường test cô lập và cleanup/rollback có kiểm soát.

## 22. Quản trị phiên bản, bằng chứng và vòng đời support matrix

Ma trận là **tài liệu sống**. Mỗi thay đổi lớn của script, base image, runner hoặc shell version đều có thể làm cam kết cũ không còn đúng.

### 22.1. Khi nào buộc review ma trận?

- Một release thêm Bash/PowerShell feature mới hoặc đổi cách quote native arguments.
- Runner CI đổi OS image/tool versions theo nhà cung cấp.
- Thêm Linux arm64, Windows ARM, WSL hoặc container profile mới.
- Dependency chuyển GNU sang BusyBox/BSD hoặc đổi cách decode stdout.
- Thay identity, working directory, mount, ACL hoặc execution policy.
- Một security fix giới hạn behavior mà platform cũ đang dùng.
- OS/shell version hết hỗ trợ upstream hoặc tổ chức muốn deprecate.
- Một lỗi từ khách hàng tái hiện trên profile đã cam kết.

### 22.2. Version range phải được xác minh ở biên

Nếu policy ghi `PowerShell >= 7.2`, phải có chiến lược test **phiên bản thấp nhất**; chỉ test một bản mới hơn không chứng minh 7.2 chạy được. Nếu hỗ trợ Bash 3.x–5.x, kiểm tra bản 3.x còn được hỗ trợ và các representative newer versions. Một range quá rộng nhưng thiếu evidence nên được thu hẹp hoặc hạ tier có thông báo, không giả vờ đã kiểm thử.

### 22.3. Khi một ô test thất bại

```mermaid
flowchart TD
    F["Test fail trên matrix cell"] --> G{"Lỗi runner/harness?"}
    G -->|"Có bằng chứng"| R["Phân loại infrastructure/inconclusive"]
    G -->|"Không"| H{"Cell đang được cam kết?"}
    H -->|"Có"| B["Block release / ngoại lệ có hạn"]
    H -->|"Không"| I["Ghi exploratory issue"]
    B --> Q["Fix + regression test + re-run"]
    R --> Q
    I --> Q
```

Không tự đổi Supported thành Unsupported sau mỗi failure để dashboard xanh. Nếu cần giảm phạm vi hỗ trợ, đó là **quyết định sản phẩm có thông báo và lộ trình**, không phải cách sửa CI.

### 22.4. Evidence phải thuộc đúng release candidate

Một kết quả pass từ commit cũ, image tag khác hoặc shell version khác **không trực tiếp chứng minh** release mới. Gắn evidence với:

```text
release candidate commit
image digest / package version
matrix cell ID
runner image + OS/shell/tool versions
test suite revision
timestamp + outcome + skip reason
link log/artifact có quyền phù hợp
```

Nếu đội ngũ dùng cả Linux container và Windows host, một CI matrix pass trên Linux container **không thay thế** test Windows PowerShell/CMD của các ô khác.

### 22.5. Chính sách deprecation và di trú

Khi ngừng hỗ trợ runtime cũ:

1. Xác định mức sử dụng và rủi ro.
2. Công bố ngày cảnh báo, thời hạn bảo trì và mốc loại bỏ.
3. Cung cấp cách nâng runtime, alternate implementation hoặc fallback chính thức.
4. Giữ regression tests trong giai đoạn chuyển đổi khi có thể.
5. Cập nhật ma trận, tài liệu, release notes và runtime guards cùng nhau.

Không để code silently dùng syntax mới rồi chỉ báo “hãy nâng shell” khi người dùng đã gặp lỗi.

### 22.6. Quy định release gate bằng dữ liệu

```text
Supported:
  required tests passed trên release candidate
  hoặc approved exception với owner + expiry + mitigation

Supported with constraints:
  tests passed trong phạm vi giới hạn công bố

Best effort:
  smoke test theo cadence; failure được xử lý theo policy

Untested:
  không xuất hiện trong tuyên bố hỗ trợ chính thức
```

Đây là **quy tắc nội bộ ví dụ**, không phải tiêu chuẩn bắt buộc của mọi dự án. Điều quan trọng là support tier, test outcome và quyết định release được ghi riêng, có owner.

## 23. Runbook: phát hiện một lỗi portability và sửa ma trận

Một báo cáo “script fail trên Alpine” chưa đủ thông tin để tìm nguyên nhân. Runbook nên truy vết **đường thực thi**, hợp đồng và evidence thay vì đoán.

### Bước 1 — Tái hiện trên đúng profile

Thu matrix cell ID, OS/release, architecture, shell/version/mode, runtime context (host/container/WSL/SSH), tool versions, cwd/PATH/locale và UID/ACL **không chứa secrets**. Nếu runner image dùng tag mutable, ghi lại digest/revision khi có.

Không bắt đầu bằng việc sửa mọi script thành `bash`; trước hết xem entrypoint thật đang gọi shell nào, và failure xảy ra ở parser, executable lookup hay logic.

### Bước 2 — Phân loại lớp lỗi

| Triệu chứng | Lớp đáng kiểm tra | Ví dụ đối chứng |
|---|---|---|
| `bad substitution` / unexpected token | Shell syntax/version | Có dùng array, `[[...]]`, substitution không hỗ trợ? |
| `command not found` | PATH/profile/dependency | External binary hay chỉ alias/function? |
| Unknown option | GNU/BSD/BusyBox | `sed -i`, `stat -c`, `date -d` |
| Path có space gây lỗi | Quoting/argv | Test argv fixture, input path thật |
| Unicode biến thành dấu hỏi | Encoding/code page | So bytes và API/file thực |
| `Permission denied` | Identity/ACL/mount | Chạy đúng service account? |
| Script có CRLF không start | Shebang/newline | Kiểm tra bytes của dòng đầu |
| CMD đọc giá trị cũ | Expansion timing | Có group parentheses và `%VAR%` không? |
| CI pass nhưng user fail | Matrix coverage gap | Shell/OS/version thực có nằm trong CI? |
| Lỗi chỉ khi cancel | Signals/process tree | PID1, child, TTY, process group? |
| Output khác thứ tự | Locale/sort semantics | Test `LC_ALL`/Unicode |
| Lỗi khi bind mount | Filesystem/storage | Quyền mount và file image bị che? |

### Bước 3 — Viết minimal reproduction không gây hại

Tạo một fixture nhỏ trong **test workspace** để cô lập vấn đề. Ví dụ lỗi sed `-i` thì bắt đầu bằng test trên file demo của runner, không chạy trên production config. Với lỗi shell parsing, dùng đoạn script 5–10 dòng và đúng interpreter version của ô lỗi.

### Bước 4 — Xác định cách sửa đúng cấp

- **Đổi cú pháp:** nếu muốn POSIX sh thật, loại Bashisms và dùng POSIX subset.
- **Phân nhánh platform:** khi OS APIs khác nhau, viết adapter/test riêng thay vì giả một command portable.
- **Pin dependency:** nếu cần GNU utility option, yêu cầu đúng implementation/version.
- **Thay process API:** tránh nhiều tầng shell parsing khi gọi native executable.
- **Công bố giới hạn:** nếu không thể hỗ trợ filesystem/architecture trong phạm vi cam kết, cập nhật tier và hướng dẫn chuyển đổi.

Tránh “fix” bằng `sudo`, `chmod 777`, tắt host-key verification, bỏ test hoặc chuyển mọi failure thành exit 0.

### Bước 5 — Thêm regression test và cập nhật dữ liệu

Một lỗi được coi là khắc phục khi:

1. Có fixture tái hiện trước sửa.
2. Bản sửa pass trên ô từng lỗi.
3. Representative matrix không bị regress.
4. Artifact/log chứa environment fingerprint của lần kiểm thử.
5. Support matrix và known issues được cập nhật cùng PR/release.

### Bước 6 — Phân biệt “không tái hiện” với “đã sửa”

Nếu không có runner phù hợp, ghi `inconclusive/needs hardware` và chủ thể phụ trách test thủ công. Đừng đóng issue là fixed chỉ vì chạy pass trên môi trường khác. Kết quả test không có timestamp/revision/version không đủ chứng minh cam kết.

## 24. Bài tập tình huống có đáp án

### Bài A — “Hỗ trợ Linux” đã là một cam kết đủ rõ?

**Tình huống:** README chỉ ghi “Supports Linux”. Script dùng `#!/bin/sh`, nhưng có `[[ -f "$p" ]]` và gọi `sed -i`.

**Đáp án:** Chưa đủ. Cú pháp `[[...]]` là Bash extension, không phải POSIX sh; `sed -i` có khác biệt GNU/BSD/BusyBox. Ma trận phải ghi shell thực (POSIX sh hay Bash và version), userland/tool version, distro/release và tests tương ứng. Nếu cam kết POSIX sh, sửa cú pháp và các tiện ích về subset phù hợp hoặc có adapter.

### Bài B — Cùng Bash trên Windows có phải cùng một ô?

**Tình huống:** Một người test trong WSL2 Bash, người khác chạy Git Bash của Git for Windows. Nhóm muốn ghi cả hai là `WIN-BASH`.

**Đáp án:** Không nên. WSL2 sử dụng Linux environment/ABI và path mapping; Git Bash/MSYS2 chạy trên Windows với cơ chế chuyển path/argv và native executable khác. Ghi ID riêng, runtime, filesystem/mount, shell version và native dependency behavior. Có thể dùng chung một test contract, nhưng evidence phải tách.

### Bài C — Test trên Bash 5 chứng minh Bash 3.2 được hỗ trợ?

**Đáp án:** Không. Ví dụ associative arrays cần Bash phiên bản mới hơn 3.2. Cần test trên **bản thấp nhất được cam kết**, xác định feature compatibility và chọn fallback/upgrade path. Chỉ có một bản Bash mới trong CI là coverage gap.

### Bài D — Có nên thêm 600 ô rồi đánh dấu tất cả Supported?

**Đáp án:** Không. Số tổ hợp có thể tăng theo tích số chiều, nhiều tổ hợp không hợp lệ hoặc không có runner. Bắt đầu từ yêu cầu người dùng và rủi ro, chọn baseline/boundary/pairwise có bổ sung các tương tác nguy hiểm, phân loại untested/best effort minh bạch và có owner/cadence cho mỗi supported cell.

### Bài E — Pairwise có chứng minh không còn lỗi portability?

**Đáp án:** Không. Pairwise chỉ giảm số tổ hợp để kiểm tra các cặp giá trị; lỗi có thể phụ thuộc ba chiều hoặc một behavior riêng. Cần các tests theo rủi ro như Windows + CMD + delayed expansion + filename chứa `!`, regression tests và end-to-end trên deployment thật.

### Bài F — Vì sao `which tool` chưa đủ?

**Đáp án:** `which` có implementations khác nhau và có thể không thấy shell function/alias như command resolution của shell. Ngay cả khi có path, nó không chứng minh binary đúng version/được bảo vệ quyền sửa. Cần đúng tool discovery, executable integrity khi có threat model, và feature/version tests.

### Bài G — `readlink -f` chạy trên Linux nhưng fail trên macOS

**Đáp án:** `-f` không phải portable contract cho mọi `readlink` BSD/macOS; phiên bản cụ thể có thể hỗ trợ khác nhau. Nếu canonical path là yêu cầu nghiệp vụ, dùng API phù hợp, pin GNU coreutils hoặc adapter có test, và kiểm tra symlink/TOCTOU. Thêm test cho ô macOS thay vì mặc định unsupported toàn bộ macOS.

### Bài H — Windows PowerShell 5.1 và PowerShell 7 có cùng encoding mặc định?

**Đáp án:** Không. Defaults của các cmdlets và native stream handling khác nhau theo version/platform. Với report JSON/text, khai báo encoding rõ, kiểm tra bytes/file BOM/Unicode fixtures trên từng runtime. Đừng chỉ xem output trên terminal.

### Bài I — POSIX sh chạy `set -o pipefail` có luôn được?

**Đáp án:** Không bảo đảm trên mọi implementation/version POSIX sh mà dự án có thể dùng. Bash có `pipefail`, nhưng script muốn portable rộng hơn phải dùng phương án thu status khác hoặc ghi giới hạn shell cụ thể. Một test cần tạo producer trả nonzero rồi consumer thành công và xem status cuối.

### Bài J — Trường hợp `Config.json` và `config.json`

**Tình huống:** Script tạo hai file chỉ khác chữ hoa/thường rồi đọc riêng từng file.

**Đáp án:** Behavior phụ thuộc case-sensitivity của filesystem/volume và cấu hình, không chỉ tên OS. Test trên filesystem deployment thực; nếu không có bảo đảm, sửa thiết kế naming hoặc công bố giới hạn rõ. Không suy macOS/Windows luôn một chế độ cố định.

### Bài K — File shell script dùng CRLF chạy trên Linux

**Tình huống:** File bắt đầu bằng shebang `#!/bin/sh` nhưng có CRLF; khi thực thi trực tiếp xuất hiện lỗi interpreter.

**Đáp án:** Byte `\r` có thể trở thành một phần interpreter path ở dòng shebang khi kernel xử lý. Kiểm tra bytes, chuẩn hóa line endings của **script source** theo policy và thêm test chạy trực tiếp, không chỉ gọi `sh script.sh` vì cách đó bỏ qua xử lý shebang.

### Bài L — CLI trả 0 nhưng CI vẫn không có artifact

**Đáp án:** Exit 0 là cần nhưng chưa đủ nếu contract đòi output file hoặc remote state. Cần hậu kiểm (đúng path, checksum, schema, readiness), xác định cwd và mount. Ma trận nên có postcondition tests; không xem prompt/lời in “Done” là bằng chứng thành công.

### Bài M — CI Linux xanh có chứng minh PowerShell chạy trên Windows?

**Đáp án:** Không. Một `pwsh` trên Ubuntu có OS APIs, filesystem, native tools và permissions khác Windows. Nếu Windows PowerShell/PowerShell on Windows là supported cell, cần Windows runner và phiên bản shell được khai báo.

### Bài N — Vì sao `shell: bash` trong CI chưa đủ để test POSIX sh?

**Đáp án:** Đây là **shell của CI step**; script đích vẫn có thể được gọi bằng Bash, `sh`, shebang hoặc process API. Muốn test POSIX script, gọi rõ `sh ./script.sh` trên runner với `sh` implementation mà policy hỗ trợ. Kiểm tra environment fingerprint để biết shell thực.

### Bài O — Lỗi option trên Alpine BusyBox

**Tình huống:** Script dùng GNU `date -d` trong Alpine container chỉ có BusyBox date, một vài input không được hỗ trợ.

**Đáp án:** Đây là utility capability gap. Có thể dùng API thời gian của ngôn ngữ host, pin/cài đúng GNU coreutils hoặc adapter riêng; đưa test date parsing thực vào matrix Alpine. Không đổi shebang sang Bash vì Bash **không làm BusyBox date trở thành GNU date**.

### Bài P — User thường không ghi được directory trong CI

**Đáp án:** Kiểm tra runner identity, path ownership/ACL, container UID, bind mount và output policy. Nếu sản phẩm cần user thường, đó là negative/permission test phải xử lý bằng provisioning đúng, không tăng toàn script thành root hoặc chmod 777 workspace.

### Bài Q — CI test bị skip trên macOS nhưng report ghi “all green”

**Đáp án:** Sai báo cáo nếu macOS là ô được cam kết mà required tests không chạy. **SKIP/INCONCLUSIVE** phải phân biệt PASS; release gate cần chặn hoặc có ngoại lệ được phê duyệt với owner, expiry và mitigation, và report liên kết evidence của đúng release candidate.

### Bài R — Thêm arm64 vào ma trận cần kiểm tra gì?

**Đáp án:** CPU architecture/binary ABI, native modules, image manifest/platform, architecture của process thực, runtime dependencies và test behavior theo contract. Nếu script chỉ dùng POSIX shell builtins, rủi ro architecture có thể ít hơn nhưng vẫn cần xem external executable và deployment path. Không chỉ đổi label từ x86_64 sang arm64.

### Bài S — Docker container chạy cùng image digest trên hai host có luôn giống nhau?

**Đáp án:** Không. Kernel/architecture variant, mounted volumes, UID/ACL, network, runtime env, locale, quotas và secrets có thể khác. Một image digest tăng reproducibility của artifact nhưng không chứng minh behavior runtime identical. Matrix phải ghi host/runtime context và hậu điều kiện.

### Bài T — Thiết kế một ma trận tối thiểu có trách nhiệm

**Yêu cầu:** Sản phẩm có `job.sh` (POSIX sh), `job.ps1` (PowerShell 7), được vận hành trên Linux x86_64, macOS arm64 và Windows x64. Hãy đề xuất ô, test và policy.

**Đáp án tham khảo:** Tạo ít nhất ba ô riêng `LNX-SH-X64`, `MAC-SH-ARM64`, `WIN-PS7-X64` với OS release, shell version và launch mode thật. Xác định supported tier theo **cam kết có thể kiểm thử**, không tự đánh dấu tất cả Supported. Mỗi ô chạy smoke + contract tests cho argv/path spaces, UTF-8, missing input, nonzero/status, no TTY, quyền và hậu kiểm. Thêm test BSD vs GNU utilities cho macOS; native argv/NTFS/encoding cho Windows; PATH/cwd/permissions trong Linux service/container nếu dùng. Lưu results theo commit, runner fingerprint, test revision và artifact; có owner, cadence, release gate và known limitations.

## 25. Checklist xuất bản và duy trì ma trận hỗ trợ

### 25.1. Trước khi công bố phạm vi

- [ ] Đã viết **contract hành vi** cho script/CLI: input, output, side effects, timeout, exit codes, hậu điều kiện.
- [ ] Đã xác định **entrypoint thật** (POSIX sh, Bash, PowerShell, CMD hay direct executable), không lấy terminal của người thử làm đại diện.
- [ ] Mỗi ô có ID, OS/release, architecture, shell/version, launch mode và runner context.
- [ ] Những chiều khác biệt quan trọng (GNU/BSD/BusyBox utilities, filesystem, locale, encoding, rights) được thể hiện qua profile hoặc overrides.
- [ ] Có định nghĩa và quy tắc nhất quán cho Supported, Supported with constraints, Best effort, Unsupported và Untested.
- [ ] Mỗi ô Supported có **test suite, owner, cadence và release gating** rõ.
- [ ] Không quảng bá platform chỉ vì “đã chạy một lần” hoặc chỉ vì có tên OS giống môi trường test.
- [ ] Hạn chế công khai phải cụ thể, có điều kiện tái hiện và workaround.

### 25.2. Khi thiết kế test cases

- [ ] Có fixtures cho khoảng trắng, quote, empty args, dữ liệu bắt đầu bằng `-` và shell metacharacters.
- [ ] Có test Unicode/path/CRLF/BOM/locale phù hợp contract sản phẩm.
- [ ] Test đúng executable, argv, cwd, PATH và tool versions.
- [ ] Có test missing input, permission denied và thiếu dependency.
- [ ] Có test noninteractive/không TTY, stdin EOF, không phụ thuộc alias/profile/history.
- [ ] Có test stdout/stderr tách biệt, output lớn, exit code và pipeline producer failure.
- [ ] Nếu workflow tạo process con, có test timeout/cancel và descendant cleanup.
- [ ] Nếu dùng network/mounted storage, test trên đúng mount/ACL/service identity theo policy.
- [ ] Có **postcondition checks**, không chỉ nhìn status 0.
- [ ] Không dùng normalization để che lỗi thực về argv, file/path hoặc output bytes.

### 25.3. Khi kết nối CI và release

- [ ] CI matrix gọi **đúng target interpreter**, không chỉ chạy step bằng một shell trùng tên.
- [ ] Runner image/versions được quản lý và fingerprint được ghi theo run.
- [ ] Version tối thiểu được cam kết có test; OS/architecture boundaries được kiểm tra.
- [ ] Tier Supported có required checks; skip/inconclusive không bị tính thành pass.
- [ ] Kết quả liên kết đúng commit, image digest/package version và test revision.
- [ ] Release exceptions có owner, lý do, thời hạn và mitigation.
- [ ] Có phân biệt regression với runner infrastructure outage.
- [ ] Test secrets/credentials được inject theo quyền tối thiểu, không xuất hiện trong public logs.
- [ ] Manual tests có người phụ trách và evidence, không thay bằng giả định.

### 25.4. Khi bảo trì lâu dài

- [ ] Ma trận được review khi thay shell feature, utility, runner, image, quyền hoặc môi trường triển khai.
- [ ] Known issues/limitations được cập nhật khi phát hiện lỗi và có regression test.
- [ ] Không tự hạ tier để che test đỏ; thay đổi support scope phải có quyết định và thông báo.
- [ ] Có kế hoạch deprecation/upgrade path cho các runtime cũ.
- [ ] Tài liệu, dữ liệu ma trận, CI và runtime guards không mâu thuẫn nhau.

### 25.5. Bốn điều quan trọng nhất

**1. Nêu rõ nơi bạn hỗ trợ:** “Linux” hoặc “PowerShell” là chưa đủ; hãy chỉ rõ bản OS, shell/version, architecture và cách chạy có ảnh hưởng.

**2. Nêu rõ bạn hỗ trợ điều gì:** contract, data encoding, permission, stdin/stdout/stderr, exit status và hậu điều kiện phải có thể đo.

**3. Dựa vào bằng chứng thật:** kết quả CI/test đúng môi trường, đúng code revision, đúng phiên bản; unknown và skipped không phải passed.

**4. Giữ ma trận sống cùng sản phẩm:** thay shell/toolchain/runner phải xem lại phạm vi, thêm regression test và cập nhật cam kết.

**Kết luận:** Lập ma trận môi trường được hỗ trợ không phải cố gắng bảo đảm một shell script chạy trên mọi nơi. Đó là quá trình **chọn phạm vi hỗ trợ có chủ đích, mô tả các ranh giới OS/shell/runtime, kiểm tra bằng test contract và duy trì bằng chứng theo release**. Một ma trận nhỏ nhưng đo lường được sẽ giúp Bash, POSIX sh, PowerShell và CMD được triển khai chính xác hơn, giảm các lỗi chỉ xuất hiện khi rời laptop của tác giả.

### Tài liệu tham khảo kỹ thuật

- [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html) — cú pháp, environment và exit status của shell POSIX.
- [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/) — Bash-specific features, startup, pipelines và variables.
- [GNU Bash — Bash Startup Files](https://www.gnu.org/software/bash/manual/html_node/Bash-Startup-Files.html) — interactive/login/noninteractive behavior.
- [ShellCheck](https://www.shellcheck.net/) — phân tích shell scripts và phát hiện một số lỗi portability.
- [GNU Coreutils Manual](https://www.gnu.org/software/coreutils/manual/) — GNU utility options; không mặc định giống BSD/BusyBox.
- [BusyBox](https://busybox.net/) — thông tin về tập tiện ích gọn thường xuất hiện trong containers.
- [Microsoft Learn — about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing) — PowerShell parsing/native arguments.
- [Microsoft Learn — about_Quoting_Rules](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_quoting_rules) — quote và expansion trong PowerShell.
- [Microsoft Learn — about_Automatic_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_automatic_variables) — `$LASTEXITCODE`, `$?` và các biến của PowerShell.
- [Microsoft Learn — about_Pwsh](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pwsh) — cách gọi PowerShell 7 từ process.
- [Microsoft Learn — cmd](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd) — CMD batch mode và `/c`/`/d`.
- [Microsoft Learn — Windows Subsystem for Linux Filesystems](https://learn.microsoft.com/en-us/windows/wsl/filesystems) — đường dẫn/mount giữa Windows và WSL.
- [Python — subprocess](https://docs.python.org/3/library/subprocess.html) — process creation, argument lists, I/O và timeout.
- [GitHub Actions — Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) — CI runners, job matrices và step shell.
- [Docker Docs — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/) — image architecture variants.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) — ảnh hưởng của mounts và host filesystem.
- [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — danh tính/quyền trong Pod.
