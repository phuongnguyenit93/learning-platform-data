# Khai báo rõ thư mục làm việc, công cụ và cấu hình bắt buộc

## 1. Vì sao một script chạy tốt trên laptop lại lỗi trong CI?

Giả sử bạn mở terminal tại thư mục dự án, đã cài `git`, `python3` và có file `.env` riêng. Một script chỉ gồm:

```bash
python3 scripts/build.py
cp output/report.json reports/
```

có thể chạy được trong phiên của bạn nhưng thất bại khi được gọi từ `cron`, service, container hoặc CI. Các giả định ngầm gồm:

- **Thư mục làm việc hiện hành** đúng là thư mục gốc dự án.
- Shell tìm được **đúng phiên bản** `python3` theo `PATH`.
- `scripts/build.py` và `output/report.json` được giải quyết tương đối với nơi bạn nghĩ.
- Công cụ đã có cấu hình, quyền filesystem, locale và biến môi trường cần thiết.
- Thư mục `reports/` tồn tại, có quyền ghi và không thuộc volume tạm sắp bị xóa.
- Nếu lệnh đầu lỗi, lệnh sau có thể vẫn chạy rồi xuất một kết quả cũ.

Mục tiêu của **bài “Khai báo rõ thư mục làm việc, công cụ và cấu hình bắt buộc”** là biến những giả định ấy thành **hợp đồng chạy được kiểm tra**.

Bài thuộc chương **Tự động hóa** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`: làm chủ shell, quoting, đường dẫn, biến môi trường, streams/pipelines, mã thoát, kiểm soát tiến trình và cách chạy an toàn, dễ kiểm tra trên Bash, PowerShell và hệ điều hành khác nhau. Các ví dụ trong bài chỉ minh họa nguyên tắc; không tự yêu cầu thay quyền máy, cài công cụ hoặc sửa cấu hình hệ thống.

Sau bài học, bạn có thể xác định đầu vào bắt buộc của một job, xây bước preflight có lỗi rõ ràng, gọi đúng tool bằng đường dẫn tin cậy, chọn đúng working directory, vận chuyển config/secret theo policy và tái hiện job dưới môi trường tối giản.

## 2. Hợp đồng chạy của một automation gồm những gì?

| Thành phần | Cần khai báo rõ | Lỗi nếu để ngầm |
|---|---|---|
| **Working directory (cwd)** | Một path tuyệt đối hợp lệ, có quyền truy cập | Relative path đọc/ghi nhầm nơi |
| **Executable/tool** | Tên, vị trí, phiên bản hoặc range tương thích | PATH trỏ nhầm binary, máy thiếu tool |
| **Arguments** | Các đối số riêng biệt, cú pháp và input hợp lệ | Shell splitting/injection |
| **Configuration** | File config, biến bắt buộc, định dạng, giá trị hợp lệ | Dùng nhầm default hoặc config người khác |
| **Environment** | PATH, locale, timezone, home/temp, runtime-specific vars | Chạy khác theo user/host |
| **Identity/permissions** | Tài khoản, groups/ACL, volume được phép đọc/ghi | Permission denied, lộ dữ liệu |
| **Input/output** | Input source, output folder, stdout/stderr, exit status | Output bị ghi đè, lỗi bị che |
| **Lifecycle** | Timeout, retry, cleanup, idempotency, artifact retention | Job treo, chạy lại sai, mất kết quả |
| **Observability** | Job ID, version, config source, lỗi đã lọc | Không thể truy vết nguyên nhân |

**Khai báo rõ** không nhất thiết là hardcode mọi giá trị. Có thể chấp nhận một **tham số được truyền vào**, nhưng phải nêu kiểu dữ liệu, default có chủ đích, điều kiện hợp lệ và cách báo lỗi khi thiếu.

## 3. Ba nơi dễ bị nhầm: cwd, thư mục chứa script và home

Một process có thể được chạy tại:

```text
Executable/script: /opt/example/jobs/build.sh
Working directory: /srv/workspaces/project-a
User home:         /home/job-runner
Config:            /etc/example/build.toml
Output:            /var/lib/example/reports
```

Đây là **năm vai trò độc lập**:

- **cwd**: nơi giải quyết một số relative paths.
- **Script directory**: nơi mã nguồn/script được lưu; không mặc định writable.
- **User home**: gắn với account hoặc môi trường launcher; không mặc định là cwd.
- **Config location**: có thể do operator cấp, quản lý version/secret riêng.
- **Output location**: phải có quyền ghi và vòng đời phù hợp.

Trong Bash, `pwd -P` kiểm tra cwd vật lý; trong PowerShell, `Get-Location` kiểm tra PowerShell location hiện tại. Cả hai không tự nói script đang nằm ở đâu.

## 4. Relative paths được giải quyết ở đâu?

Các lệnh thường xét một đường dẫn relative từ cwd của process:

```bash
# Nếu cwd=/srv/project-a:
python3 scripts/build.py
# Thường tìm /srv/project-a/scripts/build.py
```

Khi caller chạy từ `/tmp`, cùng cú pháp có thể tìm `/tmp/scripts/build.py`, dù script wrapper nằm trong `/opt/jobs`.

Một số chương trình **có quy tắc riêng**: config được resolve theo file cha, theo repository root, theo home hoặc theo current directory. Đừng thay thế tài liệu công cụ bằng suy đoán rằng “mọi path relative luôn theo cwd”.

Phân biệt:

1. Path relative do **shell/runtime OS** mở.
2. Path relative do **chương trình đích** tự diễn giải.
3. Path relative bên trong **file config**, có thể theo thư mục chứa config.
4. Path relative của **artifact/CI**, thường theo workspace được runner cung cấp.

## 5. Vì sao cwd không ổn định giữa các cách khởi chạy?

| Launcher | cwd có thể đến từ | Không nên giả định |
|---|---|---|
| Terminal Bash/PowerShell | Thư mục người dùng đang đứng | Mọi lần gọi đều từ project root |
| `cron` | Môi trường job/user/scheduler | Tự đổi vào directory chứa script |
| `systemd` | `WorkingDirectory=` hoặc default unit manager | Mặc định bằng home user |
| Windows Task Scheduler | “Start in (optional)”/launcher default | Tự dùng thư mục của `.ps1` |
| Container runtime | `WORKDIR` của image hoặc runtime override | Giống cwd của host |
| CI | Workspace/step config của runner | Giống cwd laptop |
| Python `subprocess` | Cwd của parent hoặc tham số `cwd=` | Tự theo đường dẫn executable |
| .NET `ProcessStartInfo` | Policy/`WorkingDirectory`/OS launch mode | Cùng một semantics trong mọi mode |

Không thể xác minh môi trường của service bằng cách chỉ chạy `pwd` trong terminal cá nhân: phải kiểm tra **ở chính process/job** hoặc từ cấu hình launcher của nó.

## 6. Chọn một trong ba chiến lược thư mục làm việc

**Chiến lược A — cwd explicit trong launcher.** Dùng tham số như `cwd=`, `WorkingDirectory=`, `working-directory:` hoặc “Start in” khi launcher hỗ trợ. Phù hợp khi chương trình gọi nhiều relative paths được thiết kế theo một workspace.

**Chiến lược B — xác định mọi path quan trọng thành absolute paths.** Thường bền hơn cho dữ liệu, config và artifact; có thể dùng `Join-Path`/`os.path`/`Path.Combine`. Không nhất thiết phải đổi cwd global.

**Chiến lược C — thay cwd trong scope hẹp.** Khi một executable bắt buộc đọc file theo cwd, hãy đổi cwd **chỉ cho child** hoặc trong subshell/`try/finally` để không làm thay đổi các công đoạn khác.

Không có lựa chọn duy nhất cho mọi app; mục tiêu là **một lựa chọn được tài liệu hóa, nhất quán và dễ kiểm thử**.

## 7. Sơ đồ chạy có preflight trước tác dụng phụ

```mermaid
flowchart TD
    A["Nhận job + config"] --> B["Kiểm tra biến bắt buộc"]
    B --> C["Xác thực paths, quyền và định dạng"]
    C --> D["Xác định executable/version"]
    D --> E["Chọn cwd và environment của child"]
    E --> F{"Preflight đạt?"}
    F -->|"Không"| G["Lỗi rõ ràng, exit khác 0"]
    F -->|"Có"| H["Chạy command với args tách biệt"]
    H --> I["Thu stdout/stderr và exit status"]
    I --> J{"Thành công theo hợp đồng?"}
    J -->|"Không"| K["Không publish output, cleanup"]
    J -->|"Có"| L["Kiểm tra output, publish atomically nếu cần"]
```

**Preflight** nên xảy ra trước các thao tác ghi/xóa/đẩy dữ liệu. Không vì preflight đạt mà giả định tài nguyên **không bao giờ thay đổi**: path có thể bị đổi, volume đầy, token hết hạn hoặc network mất trong lúc chạy. Runtime errors vẫn phải được xử lý.

## 8. “Required” khác “optional with default”

Một cấu hình nên được phân loại rõ:

| Cấu hình | Loại | Cách xử lý thích hợp |
|---|---|---|
| `WORKSPACE_DIR` | Bắt buộc | Lỗi ngay nếu unset/rỗng/không là directory |
| `CONFIG_FILE` | Bắt buộc | Lỗi nếu path không hợp lệ hoặc không đọc được |
| `TOOL_EXECUTABLE` | Bắt buộc hoặc resolved từ allowlist | Lỗi nếu không tìm thấy/không là executable |
| `REPORT_DIR` | Bắt buộc nếu cần ghi artifact | Kiểm tra ownership, output policy |
| `LOG_LEVEL` | Tùy chọn | Default `INFO` và validate allowlist |
| `TZ`/`LC_ALL` | Quy tắc triển khai | Đặt khi format nhạy với locale/time zone |
| `API_TOKEN` | Bắt buộc khi dùng dịch vụ tương ứng | Validate presence; không log giá trị |

Một biến bắt buộc **không nên âm thầm mặc định về một directory production** chỉ vì câu lệnh cần chạy cho xong. “Không có cấu hình” có thể là tín hiệu job cần **thất bại sớm**, thay vì ghi dữ liệu sai.

## 9. Cấu hình nên được cung cấp bằng kênh nào?

Các kênh thường gặp:

1. **Arguments:** thích hợp đường dẫn và tham số không bí mật; log command line có thể lộ giá trị.
2. **Environment variables:** tiện cho process/CI; cần quản lý inheritance và secret exposure.
3. **Config file:** thích hợp cấu hình có cấu trúc/version; phải quy định path, format, quyền, merge.
4. **Secret manager/credential store:** phù hợp tokens/passwords; ứng dụng nhận secret theo kênh được cấp phép.
5. **Service/container/CI declarative config:** quản lý bằng IaC và deployment policy.
6. **Application API:** cho các công cụ chạy trực tiếp trong một process thay vì spawn.

Không có một thứ tự ưu tiên cấu hình bắt buộc cho mọi công cụ. Phải đọc hợp đồng của **đúng phiên bản executable**, bao gồm cách nó phối hợp flags, environment, project config, user config và system config.

## 10. Phân biệt biến môi trường với danh tính và cấu hình hệ điều hành

`HOME`, `USER`, `LOGNAME`, `PATH`, `TMPDIR` và `TZ` là dữ liệu environment hoặc shell state; chúng không tự cấp quyền truy cập filesystem. Đặt `USER=root` không làm process có EUID 0; đặt `HOME=/root` không làm file trong đó readable.

Một job cũng có thể dùng một account service không có home tương tác hoặc không có profile shell. **Không dùng shell profile cá nhân làm kho phụ thuộc bắt buộc của automation**.

Đối với file permissions, kiểm tra identity/token, nhóm/ACL, mount và chính directory đích; với config, kiểm tra source/priority; với tool lookup, kiểm tra `PATH` và executable. Đây là **các nguyên nhân khác nhau**, không nên sửa tất cả bằng tăng quyền.

## 11. Cấu hình theo phiên không tự ảnh hưởng process đã khởi chạy

Một biến được đặt trong terminal mới **không tự chảy ngược** vào service/CI job đã chạy trước đó. Tương tự, việc sửa User PATH/Machine PATH trên Windows không làm mọi process cũ lập tức lấy giá trị mới.

```bash
# Minh họa Bash: thay biến chỉ cho một lệnh con.
LOG_LEVEL=DEBUG /usr/bin/env | grep '^LOG_LEVEL='
```

Đây là ví dụ đọc, không nên in toàn bộ environment lên log công khai vì có thể có secrets. Trong production, ghi **tên biến, nguồn cấu hình và giá trị đã che** là đủ; không dump raw environment.

Nếu cần thay config của một service đang hoạt động, sử dụng cơ chế **reload/restart có kiểm soát** hoặc API runtime của chính ứng dụng. Đừng giả định `export` trong terminal cá nhân là thao tác cập nhật service.

## 12. Cách đọc `PATH`: thứ tự tìm công cụ ảnh hưởng kết quả

Trong Bash/Unix, `PATH` thường là danh sách thư mục phân cách bằng `:`; trong Windows CMD và PowerShell trên Windows, nó thường dùng `;`.

```bash
printf 'PATH=<%s>\n' "${PATH-}"
command -v python3 || :
command -v git || :
```

Một tên lệnh có thể resolve thành alias/function/builtin thay vì executable. `command -v` cho biết shell sẽ diễn giải tên như thế nào, **không phải bằng chứng absolute binary path tin cậy trong mọi trường hợp**.

Các script production có thể dùng tool path do cấu hình truyền vào và validate, hoặc pin toolchain bằng image/runtime được kiểm soát. **Không đặt directory do user không tin cậy ghi được ở đầu PATH của job đặc quyền.**

## 13. “Có công cụ” chưa đủ: phải có phiên bản và năng lực phù hợp

Hai môi trường đều có `python3` nhưng một nơi chạy Python 3.8, nơi khác Python 3.12. Tương tự:

- GNU `sed` và BSD `sed` có option khác nhau.
- `date -d` là cú pháp GNU, không là cú pháp portable BSD/macOS.
- `grep -P` không có ở mọi Unix.
- Windows PowerShell 5.1 khác PowerShell 7+ về native argument passing và một số cmdlets.
- GNU `bash` khác POSIX `/bin/sh`; `[[...]]` và arrays là Bash-specific.
- `node`/`npm`, `git`, `kubectl` hoặc `docker` có thay đổi CLI theo phiên bản.

Preflight tốt là kiểm tra **khả năng cần dùng**, không chỉ kiểm tra tool có tồn tại. Khi được phép, có thể đọc output version, kiểm tra minimum version, hoặc sử dụng container/toolchain được pin.

## 14. Đường dẫn executable có thể an toàn hơn chỉ dựa vào tên

Ví dụ cấu hình công cụ đích thành absolute path:

```text
TOOL_EXECUTABLE=/opt/toolchains/example-cli/bin/example-cli
WORKSPACE_DIR=/srv/projects/reporting
CONFIG_FILE=/etc/reporting/job.toml
```

Đây là path minh họa. Trong vận hành thật phải có binary ở vị trí đó; không copy các đường dẫn này vào system rồi hy vọng tự có.

Ưu điểm: đường dẫn absolute tránh việc một lệnh khác cùng tên đứng trước trong PATH. Tuy nhiên **absolute path không tự chứng minh binary đáng tin**; còn phải kiểm soát owner/permissions, signature/checksum, deployment source và quyền ghi vào thư mục cha.

Tốt nhất job xác định rõ nguồn công cụ: package manager, image, toolchain lock file hoặc một bản cài được quản lý.

## 15. Đừng gọi alias/function riêng của terminal làm tool bắt buộc

Ví dụ terminal developer có:

```bash
alias deploy='my-cli --profile personal'
```

Một script chạy qua `cron`, `/bin/sh`, container hoặc programmatic process API **không được bảo đảm có alias này**. Cũng đừng dựa vào shell function cá nhân trong `.bashrc`.

Thay vào đó, script phải gọi executable thực với args explicit, ví dụ `my-cli --profile ci` dưới identity/credentials của job. Nếu cần logic dùng chung, đóng gói thành thư viện script được quản lý, kiểm tra version và source có chủ đích.

## 16. Bash: thư mục script không nhất thiết là cwd

Trong **file Bash đang được chạy**, `BASH_SOURCE[0]` có thể dùng tìm directory chứa file:

```bash
#!/usr/bin/env bash
script_dir="$(
  cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &&
  pwd -P
)" || exit 1
printf 'script_dir=%s\n' "$script_dir"
printf 'current_directory=%s\n' "$PWD"
```

`$(...)` ở đây chạy trong subshell nên `cd` bên trong không đổi cwd của shell cha. Nhưng ví dụ **không tự resolve mọi symlink của chính file script**, không portable sang POSIX `sh` và có hạn chế khi được `source` từ đường dẫn đặc biệt. Nếu repository root khác script directory, cần cấu hình mối quan hệ đúng, không suy rằng mọi script đều nằm trong một vị trí cố định.

## 17. Bash: thay cwd trong phạm vi một subshell

```bash
workspace="/path/to/project"
if [ ! -d "$workspace" ]; then
  printf 'Workspace unavailable: %s\n' "$workspace" >&2
else
  (
    cd -- "$workspace" || exit 1
    printf 'Inside: %s\n' "$PWD"
    # Chỉ gọi công cụ đã xác minh khi có project thật.
  )
  printf 'Outside: %s\n' "$PWD"
fi
```

Đây là ví dụ quan sát; path `/path/to/project` chỉ minh họa. `cd` trong subshell không làm bẩn working directory của caller. Với một application gọi nhiều children, ưu tiên truyền **cwd cho child** qua process API nếu có, thay vì chỉnh cwd global.

## 18. Bash: báo lỗi khi biến cấu hình bắt buộc thiếu

Bash hỗ trợ parameter expansion để fail-fast:

```bash
: "${WORKSPACE_DIR:?WORKSPACE_DIR is required}"
: "${CONFIG_FILE:?CONFIG_FILE is required}"
: "${REPORT_DIR:?REPORT_DIR is required}"
```

Dạng `:?` lỗi khi biến unset **hoặc rỗng**. Nó không kiểm tra path tồn tại, file readable, ownership hoặc nội dung hợp lệ.

`set -u` chỉ phát hiện nhiều trường hợp tham chiếu biến chưa đặt, không chặn giá trị rỗng. Vì vậy cần **ba kiểm tra khác nhau**: presence, định dạng/kiểu và khả năng truy cập thật.

Không đặt default secret hoặc destination production chỉ để script không thất bại khi cấu hình vắng mặt.

## 19. Bash: kiểm tra thư mục, config và executable trước khi chạy

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${WORKSPACE_DIR:?}"
: "${CONFIG_FILE:?}"
: "${TOOL_EXECUTABLE:?}"

[[ "$WORKSPACE_DIR" = /* && -d "$WORKSPACE_DIR" &&
   -x "$WORKSPACE_DIR" ]] || {
  printf 'Invalid WORKSPACE_DIR\n' >&2
  exit 2
}

[[ "$CONFIG_FILE" = /* && -f "$CONFIG_FILE" &&
   -r "$CONFIG_FILE" ]] || {
  printf 'CONFIG_FILE must be a readable absolute file\n' >&2
  exit 2
}

[[ "$TOOL_EXECUTABLE" = /* && -f "$TOOL_EXECUTABLE" &&
   -x "$TOOL_EXECUTABLE" ]] || {
  printf 'TOOL_EXECUTABLE must be an executable absolute file\n' >&2
  exit 2
}

printf 'Basic preflight checks passed\n'
```

Mẫu này dành cho **Bash trên Unix**: absolute path bắt đầu bằng `/`; `-x` trên directory liên quan quyền traverse. `-f`/`-r` chỉ là kiểm tra tại thời điểm đó; mount, ACL, symlink, race hoặc thay đổi quyền vẫn có thể khiến thao tác thật thất bại.

**Một absolute executable path không tự chứng minh nguồn tin cậy**: còn phải kiểm tra owner/permissions, provenance, checksum/signature hoặc image provenance theo chính sách.

## 20. Bash: mẫu job entrypoint có hợp đồng rõ ràng

Ví dụ khung chạy file `scripts/build.py` giả định công cụ nhận `--config` và `--output`. Chỉ dùng những flags này nếu ứng dụng thật có hỗ trợ:

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077

: "${WORKSPACE_DIR:?Set WORKSPACE_DIR}"
: "${CONFIG_FILE:?Set CONFIG_FILE}"
: "${REPORT_DIR:?Set REPORT_DIR}"
: "${PYTHON_EXECUTABLE:?Set PYTHON_EXECUTABLE}"

fail() {
  printf 'job error: %s\n' "$1" >&2
  exit 2
}

[[ "$WORKSPACE_DIR" = /* && -d "$WORKSPACE_DIR" ]] ||
  fail "WORKSPACE_DIR must be an absolute directory"
[[ "$CONFIG_FILE" = /* && -f "$CONFIG_FILE" && -r "$CONFIG_FILE" ]] ||
  fail "CONFIG_FILE must be a readable absolute file"
[[ "$REPORT_DIR" = /* && -d "$REPORT_DIR" && -w "$REPORT_DIR" ]] ||
  fail "REPORT_DIR must be a writable absolute directory"
[[ "$PYTHON_EXECUTABLE" = /* && -f "$PYTHON_EXECUTABLE" &&
   -x "$PYTHON_EXECUTABLE" ]] ||
  fail "PYTHON_EXECUTABLE must be an absolute executable file"

source_path="$WORKSPACE_DIR/scripts/build.py"
[[ -f "$source_path" && -r "$source_path" ]] ||
  fail "Required script missing in WORKSPACE_DIR"

(
  cd -- "$WORKSPACE_DIR" || exit 2
  printf 'workspace=%s\n' "$PWD" >&2

  if "$PYTHON_EXECUTABLE" "$source_path" \
    --config "$CONFIG_FILE" \
    --output "$REPORT_DIR/report.json"; then
    printf 'job succeeded\n' >&2
  else
    rc=$?
    printf 'tool failed with exit=%s\n' "$rc" >&2
    exit "$rc"
  fi
)
```

Đường dẫn và chương trình trong ví dụ là **hợp đồng minh họa**, không phải file sẵn có. Các đường dẫn được quote thành những arguments riêng; cwd chỉ đổi trong subshell; status native được chụp trong nhánh lỗi.

`-w` không đảm bảo ghi file sẽ thành công (quota, ACL, read-only filesystem, race). Mẫu này chưa có cơ chế atomic publish, version pinning, concurrent locking hoặc timeout: cần thêm khi ứng dụng thật yêu cầu.

## 21. Bash: `set -euo pipefail` không thay thế xử lý lỗi

| Tùy chọn | Tác dụng | Giới hạn |
|---|---|---|
| `set -e` | Thoát với nhiều lỗi command | Có ngoại lệ ở `if`, `while`, `&&`, pipelines, functions |
| `set -u` | Lỗi khi đọc biến chưa đặt trong nhiều trường hợp | Không kiểm tra chuỗi rỗng hoặc schema |
| `set -o pipefail` | Phản ánh lỗi từ stage sớm hơn của pipeline | Không portable trong mọi POSIX `sh` |
| `trap ... EXIT` | Cleanup ở những đường thoát bắt được | Không chạy sau `SIGKILL` hoặc power loss |

Không dùng `set -e` như bảo đảm mọi lỗi đều tự dừng: cần `if`/`case` cho các thao tác bắt buộc, phân biệt lỗi setup, lỗi config, lỗi tool và lỗi publish.

## 22. Bash: capture exit code đúng lúc

`$?` là exit status của lệnh/pipeline vừa hoàn thành:

```bash
if /path/to/trusted-tool --check; then
  printf 'Validation succeeded\n'
else
  code=$?
  printf 'Validation failed; exit=%s\n' "$code" >&2
  exit "$code"
fi
```

Tool path là minh họa, **không tự chạy khi chưa có executable được cấp phép**. Với pipeline, ý nghĩa `$?` tùy shell và `pipefail`.

Đừng viết `if ! tool; then code=$?` rồi tưởng `code` là lỗi gốc; `!` đảo truth value, khiến status sau đó thường không còn là mã lỗi của command ban đầu.

## 23. Config file là dữ liệu, không tự động là shell code

Bash `source config.env` hoặc `. config.env` **thực thi file như code shell**. Nếu file từ nguồn không tin cậy, việc “nạp cấu hình” bằng `source` có thể trở thành code execution.

Khi cần định dạng dữ liệu, nên:

1. Chọn parser phù hợp (JSON/TOML/YAML/dotenv theo thư viện có kiểm chứng).
2. Kiểm tra khóa được phép, type, default và required fields.
3. Ghi rõ một path config được cấp qua CLI/launcher.
4. Kiểm soát owner/permissions và nguồn triển khai config.
5. Tránh `eval` hoặc tự ghép nội dung file vào shell command text.
6. Báo rõ tên khóa lỗi mà không in secret value.

Có tổ chức cố ý dùng một file cấu hình **được quản trị như mã shell tin cậy**; trường hợp đó là ngoại lệ có kiểm soát, không chứng minh file có đuôi `.env` là an toàn để source.

## 24. Thứ tự ưu tiên cấu hình là hợp đồng từng ứng dụng

Một CLI có thể có các nguồn:

```text
--config /etc/example/job.toml
APP_CONFIG=/etc/example/job.toml
$HOME/.config/example/job.toml
./example.toml
built-in defaults
```

Thứ tự ưu tiên, cách merge và trường nào được override **khác nhau theo tool và phiên bản**. Không mặc định flag lúc nào cũng ưu tiên system policy, hoặc environment lúc nào cũng thay thế project config.

Để tái hiện job, chỉ rõ config path theo API của tool, tìm lệnh introspection nếu tool hỗ trợ và ghi lại **nguồn config thực tế**. Không copy nguyên thư mục `~/.config`/credential cá nhân sang runner.

## 25. Cấu hình secret bắt buộc: lỗi sớm, không tạo fallback nguy hiểm

Các ví dụ **không nên dùng**:

```bash
# KHONG dung cho production:
# API_TOKEN="${API_TOKEN:-default-password}"
# DATABASE_URL="${DATABASE_URL:-production-host}"
```

Một giá trị “default” vô tình trỏ production hoặc token dùng chung có thể gây hậu quả nặng. Thay vào đó:

```bash
if [[ -z "${API_TOKEN-}" ]]; then
  printf 'Missing required secret: API_TOKEN\n' >&2
  exit 2
fi
# Không in giá trị API_TOKEN hoặc bật Bash xtrace khi dùng secret.
```

Secret nên được cấp qua nền tảng đã được tổ chức phê duyệt: keyring, secret manager, runner-scoped masked secret, identity federation hoặc file descriptor/volume có quyền phù hợp. Một biến có giá trị khác rỗng **không tự chứng minh token còn hạn hay hợp lệ**.

## 26. Environment per-child khác `export` toàn phiên

Trên Bash, assignment-prefix giới hạn biến cho một invocation:

```bash
RUN_MODE=example /usr/bin/env | grep '^RUN_MODE='
```

Lệnh này có thể in `RUN_MODE=example` mà không lưu `RUN_MODE` cho toàn bộ terminal cha. Nhưng trong pipeline `/usr/bin/env` sẽ in rất nhiều biến: ở đây `grep` chỉ lọc output cần thiết; **không bật shell xtrace hoặc chuyển raw env tới log công khai**.

Với nhiều lệnh, dùng subshell:

```bash
(
  export RUN_MODE=example
  printf 'Subshell RUN_MODE=%s\n' "$RUN_MODE"
)
printf 'Parent RUN_MODE=<%s>\n' "${RUN_MODE-}"
```

Khi gọi process API từ ngôn ngữ khác, thường có tùy chọn truyền **environment dictionary riêng cho child**. Điều đó an toàn và dễ tái hiện hơn sửa environment toàn process đang phục vụ nhiều request.

## 27. `env -i` giúp phát hiện dependency ngầm

```bash
# Chỉ khởi chạy child in thông tin; không đổi danh tính hay sửa file:
env -i PATH=/usr/bin:/bin LANG=C /bin/sh -c '
  printf "cwd="
  pwd
  printf "PATH=<%s>\n" "${PATH-}"
  printf "HOME=<%s>\n" "${HOME-}"
'
```

Nếu một tool chỉ chạy khi kế thừa nhiều biến từ terminal developer, thử environment nhỏ **có thể phát hiện dependency chưa khai báo**. Tuy nhiên `env -i` không phải sandbox và có thể xóa cả các biến cần thiết như `HOME`, `TMPDIR`, proxy, chứng chỉ, locale.

Đừng áp dụng môi trường trống vào production mà không đánh giá: mục tiêu là **environment tối thiểu nhưng đủ cho hợp đồng**, không phải xóa càng nhiều biến càng tốt.

## 28. Locale, timezone và encoding cũng là cấu hình đầu vào

Cùng một ngày có thể được in khác tùy locale, `TZ` và formatter. Trong Bash/Unix có `date` phù hợp:

```bash
LC_ALL=C TZ=UTC0 date -u '+%Y-%m-%dT%H:%M:%SZ'
```

Đây là lựa chọn định dạng UTC cho một invocation, không phải thay đồng hồ hệ thống. Nhưng `LC_ALL=C` không tự đảm bảo ứng dụng xử lý UTF-8: cần chọn encoding policy riêng theo data source và runtime.

Với automation parse CSV, JSON, ngày giờ hoặc số thập phân, hãy khai báo delimiter, encoding, decimal/date format và time-zone semantics; không phụ thuộc default của terminal người chạy.

## 29. `umask` và thư mục tạm là một phần hợp đồng ghi file

`umask` là trạng thái process của Unix, không phải biến environment:

```bash
(
  umask 077
  printf 'Scoped umask: '
  umask
)
printf 'Parent umask: '
umask
```

Một job có thể sinh file world-readable nếu mode/umask không phù hợp. Một tool khác có thể tạo file root-owned trong user home khi chạy bằng sudo. Khi cần các file nhạy cảm, thiết kế quyền cụ thể, tránh shared temp paths cố định.

Vùng `TMPDIR` có thể thiếu dung lượng hoặc bị dọn; dùng `mktemp -d` hoặc API tạo private workspace phù hợp, có cleanup theo vòng đời. **Không dùng temp như nơi lưu bản duy nhất của artifact quan trọng.**

## 30. Khai báo đầu ra và retention, không chỉ đường dẫn đầu vào

Một job tạo `report.json` trong `/tmp` rồi in filename chưa có nghĩa report sẽ tồn tại sau khi container/CI job kết thúc.

Hợp đồng output nên có:

- Directory được phép ghi và vòng đời storage.
- Quy ước filename, overwrite/append/idempotency.
- Kiểm tra JSON/schema/checksum hoặc số lượng records.
- Quy tắc upload/publish ra artifact store hoặc volume bền.
- Cleanup các file tạm do chính job tạo.
- Cách báo lỗi khi ghi/upload thất bại.
- Phân biệt cache có thể tái tạo với dữ liệu nghiệp vụ cần backup.

**Thành công** không phải chỉ là “tool trả 0”: còn có thể cần output thực sự được validate và publish thành công theo hợp đồng.

## 31. PowerShell: `$PSScriptRoot`, `Get-Location` và `$HOME` khác nhau

Trong file `.ps1`:

```powershell
Write-Output "Script directory: $PSScriptRoot"
Write-Output "PowerShell location: $(Get-Location)"
Write-Output "User home: $HOME"
```

- `$PSScriptRoot` biểu thị thư mục script hiện tại trong các ngữ cảnh file/module phù hợp; **có thể rỗng tại prompt**.
- `Get-Location` là location hiện tại của PowerShell, có thể ở filesystem provider hoặc provider khác.
- `$HOME` là automatic variable phản ánh user home theo host/OS.

Đừng dùng `$PSScriptRoot` làm output directory nếu script được triển khai trong `Program Files` hoặc một image read-only. Đừng coi `$HOME` là project root.

## 32. PowerShell: thao tác path với `Join-Path` và `-LiteralPath`

```powershell
# Ví dụ chỉ đọc/tính path:
$projectRoot = 'C:\Work Area\Project A'
$configPath = Join-Path -Path $projectRoot -ChildPath 'config\job.json'
Write-Output "Candidate config file: $configPath"

if (Test-Path -LiteralPath $configPath -PathType Leaf) {
    Write-Output 'Config file exists'
}
```

`Join-Path` giúp ghép đường dẫn theo provider/OS; `-LiteralPath` tránh việc cmdlet diễn giải `[`, `]` hoặc `*` là wildcard. Đây chỉ là kiểm tra tồn tại, **không chứng minh file hợp lệ hoặc trusted**.

Trên Windows, một string `C:folder` không giống `C:\folder`: dạng đầu có thể relative theo current directory của ổ C. Với script cross-platform, dùng API path của runtime và xác định rõ **fully-qualified path**, không chỉ kiểm tra xem string có dấu `:`.

## 33. PowerShell: lấy executable đúng và tránh alias/function shadowing

`Get-Command` có thể trả alias, function, cmdlet, script hoặc application:

```powershell
Get-Command python -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source, Path
```

Nếu cần executable native, có thể dùng `Get-Command -CommandType Application` và xác minh `Source`/`Path` của lệnh được chọn, nhưng vẫn cần kiểm soát version và nguồn cài. Đừng coi tên đầu tiên trong `PATH` là trusted chỉ vì `Get-Command` trả một result.

Khi tool đã có absolute executable path từ cấu hình, gọi bằng toán tử `&`:

```powershell
# Ví dụ cấu trúc; chỉ chạy khi executable thực tồn tại và đã được xác minh:
# $tool = 'C:\Program Files\Example\tool.exe'
# & $tool --version
```

Không dùng `Invoke-Expression` để ghép executable, arguments và giá trị từ người dùng thành một command string.

## 34. PowerShell: kiểm tra tham số bắt buộc, loại path và quyền

Một script `.ps1` có thể dùng `param(...)` để nhận thông tin rõ ràng. Ví dụ preflight không chạy tool:

```powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$WorkspaceDir,

    [Parameter(Mandatory = $true)]
    [string]$ConfigFile,

    [Parameter(Mandatory = $true)]
    [string]$ToolExecutable
)

$ErrorActionPreference = 'Stop'

foreach ($pair in @(
    @{ Name = 'WorkspaceDir'; Value = $WorkspaceDir },
    @{ Name = 'ConfigFile'; Value = $ConfigFile },
    @{ Name = 'ToolExecutable'; Value = $ToolExecutable }
)) {
    if ([string]::IsNullOrWhiteSpace($pair.Value)) {
        throw "Missing required parameter: $($pair.Name)"
    }
}

if (-not (Test-Path -LiteralPath $WorkspaceDir -PathType Container)) {
    throw 'WorkspaceDir must name an existing directory.'
}
if (-not (Test-Path -LiteralPath $ConfigFile -PathType Leaf)) {
    throw 'ConfigFile must name an existing file.'
}
if (-not (Test-Path -LiteralPath $ToolExecutable -PathType Leaf)) {
    throw 'ToolExecutable must name an existing file.'
}

Write-Output 'Preflight OK (presence and path types only).'
```

`Parameter(Mandatory)` giúp yêu cầu đối số, nhưng **không tự bảo đảm path fully qualified, file readable, binary trusted hoặc config có schema hợp lệ**. Nếu ứng dụng cần những điều đó, kiểm tra thêm tại preflight và trong thao tác thật.

## 35. PowerShell: giới hạn thay đổi cwd bằng `Push-Location`

Khi một native tool bắt buộc giải quyết relative paths theo cwd:

```powershell
$workspace = 'C:\Work Area\Project A'

if (Test-Path -LiteralPath $workspace -PathType Container) {
    Push-Location -LiteralPath $workspace
    try {
        Write-Output "Within workspace: $(Get-Location)"
        # Chỉ gọi tool khi executable thật đã được xác minh.
    }
    finally {
        Pop-Location
    }
}
else {
    Write-Error 'Workspace does not exist.'
}
```

`finally` giúp khôi phục PowerShell location khi lỗi có thể bắt, nhưng không đảm bảo sau process kill hoặc mất điện. Với nhiều jobs cùng chạy trong một host process, **global working directory là shared state**: thường nên truyền cwd cho mỗi child qua process API riêng.

PowerShell providers không chỉ là filesystem. Khi gọi native executable, xác minh selected location là **filesystem path** có thể dùng làm working directory của process.

## 36. PowerShell: mẫu entrypoint với tham số bắt buộc và trả status native

Trong một file `run-report.ps1`, mẫu minh họa công cụ nhận `--config` và `--output`:

```powershell
param(
    [Parameter(Mandatory = $true)] [string]$WorkspaceDir,
    [Parameter(Mandatory = $true)] [string]$ConfigFile,
    [Parameter(Mandatory = $true)] [string]$ReportDir,
    [Parameter(Mandatory = $true)] [string]$ToolExecutable
)

$ErrorActionPreference = 'Stop'

if (-not (Test-Path -LiteralPath $WorkspaceDir -PathType Container)) {
    throw 'WorkspaceDir must be an existing directory.'
}
if (-not (Test-Path -LiteralPath $ConfigFile -PathType Leaf)) {
    throw 'ConfigFile must be an existing file.'
}
if (-not (Test-Path -LiteralPath $ReportDir -PathType Container)) {
    throw 'ReportDir must be an existing directory.'
}
if (-not (Test-Path -LiteralPath $ToolExecutable -PathType Leaf)) {
    throw 'ToolExecutable must be an existing executable path.'
}

$workspace = (Resolve-Path -LiteralPath $WorkspaceDir).ProviderPath
$config = (Resolve-Path -LiteralPath $ConfigFile).ProviderPath
$outDir = (Resolve-Path -LiteralPath $ReportDir).ProviderPath
$tool = (Resolve-Path -LiteralPath $ToolExecutable).ProviderPath
$outputFile = Join-Path $outDir 'report.json'

Push-Location -LiteralPath $workspace
try {
    & $tool '--config' $config '--output' $outputFile
    $nativeExitCode = $LASTEXITCODE
    if ($nativeExitCode -ne 0) {
        throw "Report tool exited with code $nativeExitCode"
    }
}
finally {
    Pop-Location
}
Write-Output 'Report job completed successfully.'
```

Mẫu minh họa cần tool thực tế chấp nhận những flags ấy. `Resolve-Path` tạo đường dẫn đầy đủ **sau khi giải quyết input theo location hiện có**; nếu caller truyền relative paths, kết quả vẫn phụ thuộc cwd ban đầu. Hợp đồng đúng nên **yêu cầu caller truyền fully qualified paths** và validate chúng theo API của OS ngay trước Resolve-Path. `Path.IsPathFullyQualified` không có trong mọi .NET Framework được Windows PowerShell 5.1 sử dụng, nên không sử dụng nó mù quáng.

Script mẫu kiểm tra presence/type, chưa xác minh binary trust, ACL, content/schema của config, output permission và atomic publishing. Với PowerShell 7+ có `$PSNativeCommandUseErrorActionPreference` và các hành vi native errors tùy phiên bản; một số trường hợp nonzero có thể phát sinh terminating error trước bước check, nhưng `finally` vẫn giúp phục hồi location.

## 37. PowerShell: `$LASTEXITCODE` không phải `$?`

Hai biến phục vụ mục đích khác:

- `$?`: Boolean status của thao tác trước theo PowerShell.
- `$LASTEXITCODE`: mã thoát numeric được cập nhật bởi native executable và một số script invocation.
- `$ErrorActionPreference` ảnh hưởng nhiều lỗi cmdlet nhưng không thay check exit status native trong mọi phiên bản.

```powershell
# Cấu trúc; chỉ gọi một executable đã xác minh:
# & $ToolExecutable '--validate' $ConfigFile
# $nativeExitCode = $LASTEXITCODE
# if ($nativeExitCode -ne 0) {
#     throw "Validation failed: $nativeExitCode"
# }
```

Chụp mã thoát ngay sau native call. `$LASTEXITCODE` có thể giữ giá trị cũ sau lệnh cmdlet thông thường, trong khi `$?` có thể bị thay bởi thao tác tiếp theo. **Không dùng status stale** ở cuối script để kết luận.

## 38. PowerShell: gọi native tool bằng toán tử `&` và args riêng

```powershell
$tool = 'C:\Program Files\Example Tool\report.exe'
$config = 'C:\Work Area\Project A\job config.json'

# Mẫu chỉ chạy khi tool thực tế đã được kiểm tra:
# & $tool '--config' $config '--mode' 'report'
```

`&` giúp gọi một path executable chứa khoảng trắng. Arguments được biểu diễn tách biệt trong PowerShell, nhưng native argument passing của Windows PowerShell 5.1 và PowerShell 7+ có khác biệt, nhất là với quote/empty strings/embedded backslashes. Cần kiểm tra argv thực tế của tool đích khi dùng giá trị phức tạp.

**Không dùng `Invoke-Expression` để ghép code từ executable path, config path hoặc input người dùng.**

## 39. PowerShell `Start-Process -WorkingDirectory` và API process

`Start-Process` có `-WorkingDirectory` để chọn cwd khi tạo child:

```powershell
# Cấu trúc minh họa trên Windows:
# $proc = Start-Process -FilePath 'C:\Tools\example.exe' -WorkingDirectory 'C:\Work Area\Project A' -ArgumentList '--check' -Wait -PassThru
# Write-Output "exit=$($proc.ExitCode)"
```

`-PassThru` trả process object; sau khi process kết thúc theo API, có thể đọc `ExitCode`. Tuy nhiên `-ArgumentList` có quy tắc ghép các phần tử/quoting của PowerShell và Windows process invocation; nó không phải lúc nào cũng bảo toàn mọi argv ranh giới khi có chuỗi phức tạp. Đối với ứng dụng yêu cầu args chính xác, dùng `System.Diagnostics.ProcessStartInfo` với API tương thích runtime và kiểm thử.

Cwd của child thường được xác định **khi spawn**, không tự thay khi parent đổi directory sau đó.

## 40. CMD/batch: `%CD%`, `%~dp0` và current directory

Trong batch file trên Windows:

```bat
@echo off
setlocal DisableDelayedExpansion

echo Current directory: %CD%
echo Batch script directory: %~dp0
echo User profile: %USERPROFILE%

endlocal
```

`%CD%` phản ánh current directory của CMD process, còn `%~dp0` là drive/path của batch file theo CMD. Chúng **không tự trùng nhau**.

Lưu ý `setlocal` tạo scope environment của batch chứ không tự khởi tạo project config, permissions hay version của tool. Với CMD, input chứa `%`, `!`, `^`, `&` và dấu nháy có thể đi qua nhiều vòng parse; không xây raw command line từ input chưa tin cậy.

## 41. CMD: `pushd`/`popd`, status và đúng executable

Một skeleton trên Windows, sử dụng paths **minh họa**:

```bat
@echo off
setlocal DisableDelayedExpansion

set "WORKSPACE_DIR=C:\Work Area\Project A"
set "TOOL_EXE=C:\Tools\Example\report.exe"

if not exist "%WORKSPACE_DIR%\" (
    echo Workspace missing 1>&2
    exit /b 2
)
if not exist "%TOOL_EXE%" (
    echo Tool missing 1>&2
    exit /b 2
)

pushd "%WORKSPACE_DIR%"
if errorlevel 1 exit /b 2

"%TOOL_EXE%" --check
set "tool_exit=%ERRORLEVEL%"

popd
endlocal & exit /b %tool_exit%
```

Mẫu này chỉ có ý nghĩa khi executable thật tồn tại và hỗ trợ `--check`; nó không được chạy tự động trong bài học. Nó thể hiện việc chuyển cwd có hoàn nguyên và chụp `ERRORLEVEL` ngay sau native tool.

Trong các khối ngoặc CMD, `%VAR%` có thể được expand **khi parser đọc toàn bộ khối**, nên không luôn phản ánh giá trị cập nhật trong cùng block; `!VAR!` có quy tắc delayed expansion khác. Khi làm batch automation với loops, cần thiết kế biến/trạng thái theo đúng thời điểm expansion, tránh làm hỏng path có dấu `!`.

## 42. Cron: khai báo shell, PATH, cwd trong command job

Trên Unix có một cron implementation phù hợp, ví dụ crontab (chỉ minh họa, **không thêm lịch**):

```text
SHELL=/bin/sh
PATH=/usr/bin:/bin

# Cấu trúc job, bỏ dấu # chỉ khi có deployment được phép:
# 0 2 * * * cd /srv/reporting && /usr/bin/python3 /srv/reporting/jobs/report.py
```

Cron thường dùng environment nhỏ và shell noninteractive, không tự đọc `~/.bashrc` của developer. Cần chỉ rõ executable version, config path, account chạy, log/output và timezone của scheduler nếu job nhạy với giờ.

Lưu ý ký tự `%` trong command field của nhiều cron implementations có **ngữ nghĩa đặc biệt**; nên dùng script file thay vì viết một chuỗi command quá phức tạp trong crontab. Không đặt secret thô vào command được hiển thị hoặc log.

## 43. Systemd: `WorkingDirectory=` và `ExecStart=` có hợp đồng riêng

Minh họa service unit, không triển khai:

```ini
[Unit]
Description=Example report job

[Service]
Type=oneshot
User=reportbot
WorkingDirectory=/srv/reporting
Environment=LANG=C
EnvironmentFile=/etc/reporting/report.env
ExecStart=/usr/bin/python3 /srv/reporting/jobs/report.py
```

Giải thích:

- `User=` quyết định identity, **không mở login shell/profile** theo mặc định.
- `WorkingDirectory=` là cwd của service.
- `Environment=`/`EnvironmentFile=` cấp environment theo syntax systemd, **không phải Bash `source`**.
- `ExecStart=` không mặc định được shell parse; nếu cần shell syntax, phải lựa chọn có chủ đích và kiểm soát input.
- Dữ liệu bền vững có thể dùng `StateDirectory=`/`CacheDirectory=`/`RuntimeDirectory=` theo phiên bản systemd và chính sách deployment.

Không đưa secret trực tiếp vào `Environment=` khi đã có cơ chế credentials phù hợp của nền tảng. Sự hiện diện của `EnvironmentFile` không chứng minh tất cả required keys đã có/đúng schema: app vẫn cần preflight.

## 44. Windows Task Scheduler: “Start in” khác path chương trình

Khi tạo task chạy PowerShell/CLI native, tách rõ:

1. **Program/script:** executable được launch.
2. **Arguments:** ví dụ `-NoProfile`, `-File` và path `.ps1`.
3. **Start in (optional):** working directory ban đầu của process.
4. **Security options:** tài khoản, elevated status và logon mode.
5. **Config path/secret location:** độc lập với desktop user profile và mapped drives.

Nếu bỏ “Start in”, một relative path `.\report.json` có thể được giải quyết ở default cwd của task, **không phải cạnh script**. Dùng `$PSScriptRoot` nếu cần tìm một file đi cùng script, nhưng không dùng script directory làm nơi lưu output nếu readonly.

`-NoProfile` làm giảm dependency vào PowerShell profile cá nhân; nếu tool trước đó chỉ chạy nhờ profile, hãy khai báo dependency một cách chính thức thay vì bật profile tùy tiện.

## 45. CI workflow: chọn working directory và version tool rõ

Ví dụ cú pháp **GitHub Actions** minh họa việc xác minh context, không phải một workflow đã triển khai:

```yaml
name: Example validation
on: workflow_dispatch

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Check tool and directory
        working-directory: .
        shell: bash
        run: |
          set -euo pipefail
          test -d scripts
          command -v python3
          python3 --version
          printf 'cwd=%s\n' "$PWD"
```

`working-directory` có scope theo step; job cần xác định đúng subdirectory nếu source nằm ở đó. `ubuntu-latest` là nhãn runner có thể được cập nhật, **không phải pin đầy đủ toolchain**. Với pipeline có yêu cầu tái lập, dùng setup action/tool cache/image được kiểm soát, version lock và dependency checksum.

Với secrets, dùng mechanism secrets/env của CI theo chính sách, không hardcode token trong YAML hoặc output `env` ra logs. Config file cũng cần được cung cấp tường minh hoặc checkout hợp lệ.

## 46. Container: `WORKDIR` không tạo mọi phụ thuộc runtime

Ví dụ Dockerfile **khái niệm**:

```dockerfile
FROM example-base-image:version-pinned
WORKDIR /app
COPY ./app /app
USER 10001:10001
CMD ["/app/bin/worker", "--config", "/app/config/job.toml"]
```

Các dòng minh họa không bảo đảm một image thực tồn tại; chỉ dùng để học cách đọc cấu hình:

- `WORKDIR` đặt cwd default cho lệnh sau và process trong image, có thể bị runtime override.
- `USER` chọn UID/GID mặc định, không tự tạo home hay entry passwd.
- `CMD` ở dạng exec tránh chèn thêm shell parser cho arguments.
- `COPY` đưa file vào image theo build context; file config có thể được mount khác lúc chạy.
- Data cần giữ phải dùng volume/storage bền, không chỉ dựa vào container writable layer.

Không đưa secret vào `Dockerfile` `ENV` hoặc build layers khi chính sách yêu cầu secret store. Một container có `WORKDIR=/app` không chứng minh `/app` writable bởi UID đã chọn.

## 47. Kubernetes: `workingDir`, `command`, `args` và config injection

Một container trong pod có thể cấu hình:

```yaml
# Trích đoạn container spec minh họa, không phải Pod manifest hoàn chỉnh:
name: report-worker
image: example/report-worker:pinned-version
workingDir: /work
command: ["/app/bin/worker"]
args: ["--config", "/etc/example/job.toml"]
env:
  - name: LOG_LEVEL
    value: "INFO"
```

`workingDir` và `command/args` phục vụ **hai loại input** khác nhau. Image contents, volume mounts, `securityContext` và môi trường runtime xác định file config/working directory có tồn tại và có quyền hay không.

Kubernetes ConfigMap/Secret mounts, `envFrom` và `valueFrom` có thể cung cấp config tùy use case, nhưng còn cần kiểm soát quyền, rotation, update semantics và tránh in secret. `runAsUser` không tự làm volume writable.

## 48. Python `subprocess.run`: truyền `cwd`, `env` và args rõ

Một ứng dụng Python có thể truyền riêng context cho child:

```python
import os
from pathlib import Path
import subprocess
import sys

workspace = Path("/srv/reporting")
script = workspace / "jobs" / "report.py"
config = Path("/etc/reporting/job.toml")

if not workspace.is_dir():
    raise RuntimeError("Workspace directory missing")
if not script.is_file():
    raise RuntimeError("Required job script missing")
if not config.is_file():
    raise RuntimeError("Config file missing")

# sys.executable đảm bảo gọi cùng Python runtime đang chạy.
# Có chủ đích copy environment: chỉ dùng với child được tin cậy.
child_env = os.environ.copy()
child_env["REPORT_CONFIG"] = str(config)

result = subprocess.run(
    [sys.executable, str(script), "--config", str(config)],
    cwd=str(workspace),
    env=child_env,
    stdin=subprocess.DEVNULL,
    capture_output=True,
    text=True,
    encoding="utf-8",
    check=False,
    timeout=60,
)

if result.returncode != 0:
    raise RuntimeError(f"Job exited {result.returncode}")
```

**Không có đường dẫn nào trong ví dụ bắt buộc tồn tại trên máy người học.** Trước khi chạy thật, phải cấp đúng paths, quyền và tool contract. Mẫu dùng `os.environ.copy()` vì child được giả định là code tin cậy; nếu child không tin cậy, việc sao chép toàn bộ environment có thể làm lộ secrets. Khi cần, tạo allowlist environment phù hợp OS/runtime, không xóa bừa các biến hệ thống thiết yếu.

`check=False` có nghĩa ứng dụng tự phân nhánh theo `returncode`; `check=True` sẽ phát `CalledProcessError` khi nonzero. `capture_output` buffer output trong memory: với output lớn cần streaming, quota và drain hai luồng.

## 49. .NET `ProcessStartInfo`: cùng một ứng dụng, context theo từng child

Một ứng dụng .NET có thể thiết lập `ProcessStartInfo.WorkingDirectory`, `FileName`, `ArgumentList` và `Environment`/**`EnvironmentVariables`** theo phiên bản runtime.

```csharp
using System.Diagnostics;

var info = new ProcessStartInfo
{
    FileName = "/usr/bin/python3",
    WorkingDirectory = "/srv/reporting",
    UseShellExecute = false,
    RedirectStandardOutput = true,
    RedirectStandardError = true
};
info.ArgumentList.Add("/srv/reporting/jobs/report.py");
info.ArgumentList.Add("--config");
info.ArgumentList.Add("/etc/reporting/job.toml");
info.Environment["LOG_LEVEL"] = "INFO";

// Đây mới là cấu hình ProcessStartInfo; không khởi chạy thật trong ví dụ.
```

Cú pháp `ArgumentList`/`Environment` phù hợp với các phiên .NET hiện đại, **không mặc định có y hệt trên .NET Framework cũ**. Khi redirect stdout/stderr, parent phải thu đồng thời nếu output có thể lớn; chỉ `WaitForExit` rồi đọc sau có thể deadlock.

Một child process **không tự đổi cwd** khi parent đổi location sau khi spawn. Không dùng `UseShellExecute=true` chỉ để shell “tự tìm config”, vì launch/redirect semantics sẽ khác.

## 50. Toolchain pinning: tên lệnh không phải phiên bản

Một job viết `python3`, `node` hoặc `git` **chưa khai báo đầy đủ toolchain**. Có ít nhất ba lớp:

| Lớp | Ví dụ | Điều cần khóa/kiểm tra |
|---|---|---|
| Executable | `/usr/bin/python3` | Đúng binary path và nguồn cài |
| Version/runtime | Python 3.x, Node.js LTS, PowerShell 7.x | Minimum/compatible range và feature set |
| Dependencies | Package files, libraries, plugins, CLI plugins | Lockfile, checksum, repository và cache policy |

Nếu chỉ kiểm tra `command -v python3`, vẫn có thể chạy bản không hỗ trợ cú pháp code của project. Nếu pin một absolute binary path nhưng package bị update, version vẫn có thể đổi.

**Tính tái lập đến từ cả đường dẫn executable, version lẫn dependencies**, không chỉ từ một câu lệnh tìm thấy tool.

## 51. Kiểm tra version thế nào để không tạo kết luận sai?

Một ví dụ read-only:

```bash
python3 --version
git --version
```

Những lệnh này chỉ có ý nghĩa khi tool đã được cài và path xác định; chúng có thể in version lên stdout hoặc stderr tùy chương trình/phiên bản. Không tự parse theo một regex chung cho mọi CLI.

Nếu automation cần một API cụ thể (ví dụ Python package hoặc PowerShell cmdlet), **kiểm tra feature availability** hoặc khai báo minimum version theo tài liệu tool. Không dùng so sánh string lexicographic `"3.9" > "3.10"`; version cần được parse thành các thành phần có ý nghĩa.

Trong CI/container, nên dùng lockfiles, image digests, reproducible setup và kiểm tra kết quả cài đặt; **latest** không là phiên bản được pin.

## 52. Config schema, path và quyền là ba bước khác nhau

Một path có thể hợp lệ nhưng file sai schema:

```text
CONFIG_FILE=/etc/reporting/job.toml

Validations:
  1) Path is absolute and readable
  2) TOML content parses successfully
  3) Required fields are present and correctly typed
  4) Endpoint/job mode is allowlisted
  5) Referenced files/credentials are available
```

Cấu hình “file tồn tại” chưa bảo đảm field `output_format` thuộc danh sách được hỗ trợ hoặc secret reference resolve được.

Khi schema validation thất bại, báo **tên file hoặc khóa** (nếu không nhạy cảm) và lỗi cụ thể; không in toàn bộ config. Với config có secret, chuẩn hóa/che giá trị trước khi log.

## 53. Lệnh chạy được không có nghĩa output thật sự đúng

Trình tự sau có thể sai:

```text
child returns exit_code=0
parent prints "SUCCESS"
old output/report.json remains unchanged
downstream publishes stale artifact
```

Cần xác định điều kiện thành công theo nghiệp vụ: file mới được tạo tại nơi dự kiến, schema đúng, thời gian/generation ID phù hợp, record count hợp lệ, checksum xác định và publish/upload thành công.

Với kết quả quan trọng, dùng **staging path do job sở hữu**, validate, rồi publish/rename **trong điều kiện filesystem và atomicity được bảo đảm theo OS/API**. Đừng mặc định rename qua hai filesystem là atomic hoặc mọi network filesystem có semantics như local POSIX.

## 54. Idempotency: chạy lại không được nhân đôi tác dụng phụ

Khi job bị timeout, caller có thể không biết child đã commit xong hay chưa. Retry mù có thể tạo hai báo cáo, gửi email hai lần hoặc cập nhật dữ liệu hai lần.

Một hợp đồng automation nên có:

- Job/run ID hoặc idempotency key.
- Chính sách “đã có output” (skip, overwrite atomically, versioned path).
- Phân biệt **lỗi tạm thời** và lỗi cấu hình vĩnh viễn.
- Giới hạn retry và backoff có kiểm soát.
- Tách khâu tính toán khỏi khâu publish/tác động bên ngoài nếu có thể.
- Cách kiểm tra một lần chạy trước đã hoàn thành hay chưa.

**Không retry tự động** sau lỗi `CONFIG_FILE missing` hoặc `unsupported tool version`: những lỗi ấy cần sửa đầu vào, không thể chữa bằng việc thử nhiều lần.

## 55. Timeout, cancellation và cleanup thuộc hợp đồng process

Không đủ để viết `tool --run` và hy vọng nó tự dừng:

1. Xác định thời gian chờ tối đa hoặc deadline.
2. Phân biệt timeout, kill, exit code nonzero và user cancellation.
3. Quản lý stdin/stdout/stderr nếu được redirect; drain các pipes tránh deadlock.
4. Bảo đảm child/grandchild không bị bỏ lại theo những API/platform cho phép.
5. Dọn file tạm do job tạo mà **không xóa dữ liệu của job khác**.
6. Ghi lại outcome cuối, không tuyên bố thành công chỉ vì parent đã stop chờ.

`SIGKILL`/power loss có thể làm `trap`/`finally` không chạy. Với các file tạm còn sót, cần retention/cleanup policy riêng, gắn với owner và tuổi dữ liệu.

## 56. Không để log làm lộ config và secret

Một script rất dễ bị lộ bí mật khi bật `set -x`, `$DebugPreference`, verbose native tool hoặc in `env`.

Chỉ nên ghi những metadata cần thiết:

```text
job_id=weekly-2026-01
workspace=/srv/reporting
tool=report-cli
tool_version=2.x
config_source=/etc/reporting/job.toml
secret_source=managed-credential
exit_code=0
```

Đây là log minh họa, không phải một kết quả chạy thật. Không ghi giá trị token, password, private key, cookie, raw arguments chứa credentials, hoặc toàn bộ config. Ngay cả đường dẫn home/project có thể có thông tin cá nhân; kiểm soát mức chi tiết trong log theo môi trường.

Với pipeline có stdout dùng để truyền JSON/CSV, gửi diagnostic tới stderr/log chuyên dụng để không làm hỏng dữ liệu downstream.

## 57. Path traversal, symlink và PATH hijacking ở ranh giới tin cậy

Một biến `WORKSPACE_DIR` hoặc `TOOL_EXECUTABLE` được người dùng cung cấp là input. Nếu job có quyền cao hoặc chạm dữ liệu nhạy cảm:

- Path có `..` có thể thoát thư mục dự định.
- Symlink/reparse point có thể chuyển nơi đọc/ghi sang resource khác.
- Directory có thể bị thay sau preflight (**TOCTOU**).
- Untrusted directory đứng đầu `PATH` có thể chứa executable cùng tên.
- Config file có thể tham chiếu plugin/hook tự chạy code.
- Relative output path có thể ghi vào nơi khác khi cwd thay đổi.

Chỉ “path bắt đầu bằng `/srv/app`” **không tự chứng minh** nó nằm bên dưới thư mục tin cậy sau khi resolve symlinks. Khi cần bảo đảm mạnh, dùng APIs an toàn dựa trên directory handles/canonicalization, owner/ACL checks, allowlist và privilege separation theo OS.

Không chạy toàn bộ automation dưới root/Administrator để vượt một lỗi permission mà chưa biết nguyên nhân.

## 58. Chạy theo user khác không tự mang home, PATH hay config của user ấy

`sudo -u target_user program`, `sudo -i`, `su -` và Windows `runas` có môi trường khác nhau theo launcher/policy. Tài khoản dịch vụ có thể không có shell login tương tác hoặc home writable.

Vì vậy hợp đồng nên chỉ rõ:

- Identity/token nào thực thi.
- Các directories nào user ấy có quyền đọc/ghi.
- Tool binary nằm ở vị trí nào và ai được quyền thay nó.
- Config file/secret store nào thuộc identity đó.
- Environment nào được khởi tạo bởi launcher thay vì profile cá nhân.

**Không dùng `sudo -E` theo phản xạ** để giữ toàn environment của developer: nó có thể mang secrets, loader variables và PATH không tin cậy sang security context khác.

## 59. Đổi môi trường mà không đổi chương trình: kiểm thử ma trận

Để phát hiện dependency ngầm, giữ source và input cố định nhưng thay **có chủ đích** từng tầng:

| Biến thử nghiệm | Câu hỏi |
|---|---|
| Cwd khác project | Script vẫn tìm đúng config/source không? |
| Home khác | Có đọc nhầm file user hoặc thiếu cache không? |
| PATH tối giản | Tool nào thực sự cần được khai báo? |
| Locale `C` so với UTF-8 | Parse, sorting và text output có ổn định không? |
| Timezone UTC so với local | Lịch/timestamp có được giải thích rõ không? |
| Tool version khác | Script có phát hiện incompatible version không? |
| Cấu hình thiếu | Có fail-fast trước khi ghi data không? |
| Config sai schema | Có lỗi rõ, không rò secret không? |
| Output dir read-only | Có dừng đúng và không publish success giả không? |
| Noninteractive stdin | Job có tự chờ prompt không? |
| Job chạy song song | Có ghi đè temp/artifact không? |
| Child trả nonzero | Status có được lan truyền tới scheduler/CI không? |

Không thay đổi system-wide locale/timezone/quyền máy để làm bài lab. Có thể thử những biến **chỉ trong child/subshell** hoặc phân tích mock fixtures.

## 60. Tối giản environment không đồng nghĩa tước quyền hoặc sandbox

Một child với `env -i` hoặc PowerShell process-level environment tùy chỉnh có thể có rất ít variables nhưng vẫn chạy với **cùng security identity** và cùng quyền tài nguyên của parent/launcher.

Tương tự, container có `WORKDIR` và `USER` không tự ngăn mọi truy cập host; sandboxing còn liên quan namespaces, capabilities, mount/ACL, SELinux/AppArmor, process isolation và policy khác.

Vì vậy phải tách:

- **Reproducibility:** inputs, cwd, tools, config, time, version.
- **Authorization:** user/token/groups/ACL.
- **Isolation:** container sandbox, security profiles, network policy.
- **Reliability:** timeout, retry, output validation, cleanup.
- **Auditability:** log metadata, secret redaction, trace.

Một thay đổi môi trường có thể giúp tái lập hành vi, nhưng **không thay thế** kiểm soát an ninh.

## 61. Thực hành A — phân biệt cwd, HOME và PATH trong Bash

Trên Bash/Unix, chạy:

```bash
printf 'Current working directory: '
pwd -P
printf 'HOME environment: <%s>\n' "${HOME-}"
printf 'PATH environment: <%s>\n' "${PATH-}"

if command -v python3 >/dev/null 2>&1; then
  printf 'python3 command found\n'
else
  printf 'python3 is not found in this shell\n'
fi
```

**Nhiệm vụ:** giải thích vì sao `HOME`, cwd và path của Python không cần nằm trong cùng một folder. Nếu mở terminal mới ở directory khác, những giá trị nào có thể thay? Nếu tool không tồn tại, **không cài nó trong bài**: mục tiêu là học cách fail/diagnose.

Không đưa toàn bộ `PATH` vào support ticket công khai nếu đường dẫn chứa tên tài khoản hay dữ liệu riêng tư.

## 62. Thực hành B — kiểm tra biến bắt buộc thiếu trong subshell

```bash
(
  unset WORKSPACE_DIR
  if [[ -z "${WORKSPACE_DIR-}" ]]; then
    printf 'Missing required config: WORKSPACE_DIR\n' >&2
  fi
)
printf 'Parent WORKSPACE_DIR=<%s>\n' "${WORKSPACE_DIR-}"
```

**Kỳ vọng:** thông báo thiếu biến từ subshell, còn biến `WORKSPACE_DIR` trong parent **không bị xóa** bởi `unset` bên trong. Đây là cách luyện preflight mà không chạm config thật.

Thử tự viết một nhánh tương tự cho `CONFIG_FILE`. Không cần cố đặt một directory production chỉ để vượt validation.

## 63. Thực hành C — xem resolution của một tool, không dùng alias làm chứng cứ

```bash
if command -v git >/dev/null 2>&1; then
  printf 'Resolution reported by shell:\n'
  type -a git
else
  printf 'git unavailable\n'
fi
```

`type -a` của Bash có thể liệt kê alias/function và các executable versions tìm được. Một pipeline/CI không tương tác không nhất thiết có các alias đó.

**Câu hỏi:** nếu một alias `git` trỏ sang function tùy chỉnh trong terminal cá nhân, thì script yêu cầu executable Git thật phải làm gì? Trả lời: dùng path được xác minh hoặc toolchain setup tường minh và kiểm tra version/behavior của binary đích.

## 64. Thực hành D — làm việc tạm an toàn theo phạm vi một invocation

Trên Bash/Unix có `mktemp`, `rm` và `rmdir`, lab tạo **một private directory** rồi tự dọn:

```bash
(
  set -e
  umask 077
  temp_base="${TMPDIR:-/tmp}"
  [[ -d "$temp_base" ]] || {
    printf 'No temporary directory available\n' >&2
    exit 2
  }

  job_tmp="$(mktemp -d "$temp_base/automation-lab.XXXXXXXX")"
  cleanup() {
    rm -f -- "$job_tmp/sample.txt"
    rmdir -- "$job_tmp"
  }
  trap cleanup EXIT

  printf 'temporary report\n' > "$job_tmp/sample.txt"
  printf 'Result from temporary workspace: '
  cat -- "$job_tmp/sample.txt"
)
```

**Kỳ vọng:** in dòng `temporary report`. Lab không xóa `$TMPDIR`, `$HOME` hay bất kỳ directory có sẵn. `rmdir` không xóa một thư mục vẫn có file khác bên trong; đây là giới hạn an toàn có chủ đích.

Trong production, trap không chạy sau `SIGKILL` hoặc mất điện; cần thêm cleanup retention policy và xử lý write/close errors theo storage contract.

## 65. Thực hành E — đổi cwd chỉ trong subshell

```bash
printf 'Before: '
pwd -P
if [[ -n "${HOME-}" && -d "$HOME" ]]; then
  (
    cd -- "$HOME" || exit 2
    printf 'Inside subshell: '
    pwd -P
  )
fi
printf 'After: '
pwd -P
```

**Quan sát:** directory ở `Before` và `After` phải giống nhau nếu caller không làm việc khác đồng thời, dù bên trong subshell có thể chuyển tới home. Không dùng mẫu `cd$HOME` không quote; spaces, Unicode và ký tự đặc biệt trong path cần được giữ như **một đối số**.

So sánh với ứng dụng gọi `subprocess.run(..., cwd=...)`: ở đó child được cấu hình cwd ngay khi spawn, không cần đổi cwd của parent.

## 66. Thực hành F — environment tối giản không thay identity

Trên Linux thông dụng có `env` và `/bin/sh`:

```bash
env -i PATH=/usr/bin:/bin LANG=C /bin/sh -c '
  printf "cwd="
  pwd
  printf "PATH=<%s>\n" "${PATH-}"
  printf "HOME=<%s>\n" "${HOME-}"
  id -u
'
```

Đây là một **child process** không có `HOME` do caller tự cung cấp, nhưng UID vẫn là UID của user được OS cấp theo chính sách hiện tại. Trên một số OS/minimal container, đường dẫn `/bin/sh` hoặc `id` có thể khác: xem bài như phép thử khái niệm nếu binary không có.

**Câu hỏi:** có nên coi môi trường trống là sandbox bảo mật? Không: environment và process identity/ACL là những lớp riêng.

## 67. Thực hành G — PowerShell quan sát ba loại directory

```powershell
Write-Output "PowerShell location: $(Get-Location)"
Write-Output "Script directory: <$PSScriptRoot>"
Write-Output "User home: $HOME"
Write-Output "Process PATH: $env:PATH"
```

`$PSScriptRoot` có thể rỗng tại interactive prompt, vì vậy bài lab không dùng nó làm path để ghi file. Nếu có `python` hoặc `git`, người học có thể xem `Get-Command -All`, nhưng không cần cài thêm gì.

**Nhiệm vụ:** giải thích vì sao cùng script có thể đọc config ở location khác khi chạy từ task scheduler nếu ứng dụng giải quyết relative path theo cwd.

## 68. Thực hành H — PowerShell preflight trong bộ nhớ

```powershell
$required = @{
    WorkspaceDir = 'C:\Example Workspace'
    ConfigFile = ''
    ToolExecutable = 'C:\Example Tools\tool.exe'
}

foreach ($name in @('WorkspaceDir', 'ConfigFile', 'ToolExecutable')) {
    if ([string]::IsNullOrWhiteSpace($required[$name])) {
        Write-Output "Missing required setting: $name"
    }
    else {
        Write-Output "Provided: $name"
    }
}
```

Bài không tạo/chỉnh file hay process. Kỳ vọng báo thiếu `ConfigFile`; hai giá trị khác chỉ là strings minh họa, **không chứng minh file tồn tại**.

Bổ sung tư duy: sau presence check, cần xác minh path type, fully qualified path, quyền, binary trust hoặc config schema. Không log raw secret value, chỉ log tên khóa hoặc source.

## 69. Thực hành I — PowerShell thay location có hoàn nguyên

```powershell
$before = Get-Location
Write-Output "Before: $before"

if (Test-Path -LiteralPath $HOME -PathType Container) {
    Push-Location -LiteralPath $HOME
    try {
        Write-Output "Within scoped location: $(Get-Location)"
    }
    finally {
        Pop-Location
    }
}

Write-Output "After: $(Get-Location)"
```

**Kỳ vọng:** location sau cuối giống trước khi chạy. Nếu `$HOME` không phải accessible directory trong host này, nhánh `if` bỏ qua việc đổi.

Đây là phép thử **scope của PowerShell**, không chỉnh machine PATH hoặc profile. Với chương trình native chạy song song, nên truyền `WorkingDirectory` per child thay vì dựa vào global cwd.

## 70. Thực hành J — so sánh hai bản mô tả job và tìm dependency ngầm

Xét **Job A**:

```text
command: python3 build.py
working_directory: implicit
configuration: implicit
output: ./report.json
tool_version: any
```

Và **Job B**:

```text
command: /opt/toolchains/python/bin/python3
arguments: [/srv/reporting/build.py, --config, /etc/reporting/job.toml]
working_directory: /srv/reporting
required_configuration: [/etc/reporting/job.toml, REPORT_DIR]
output: /var/lib/reporting/report.json
tool_version: checked against supported range
exit_status: propagated and verified
```

Nhiệm vụ:

1. Ở A, file `build.py` được giải quyết từ đâu? Không biết nếu thiếu cwd.
2. A có chắc chạy đúng Python không? Không, phụ thuộc PATH và môi trường.
3. B có tự hoàn toàn an toàn không? Không; còn phải xác minh binary provenance, ACL, config schema, secrets, output policy, version và runtime failures.
4. Nếu B chạy trong container với UID non-root, các paths đã đủ chưa? Chưa; phải kiểm tra mount/ownership/quyền.
5. Nếu output của B cần sống sau pod restart, phải làm gì? Dùng persistent storage/artifact store theo hợp đồng.

**Bài học:** một bản mô tả nhiều trường hơn không chỉ “dài hơn”; nó làm các giả định có thể kiểm tra và phản biện.

## 71. Ma trận chẩn đoán khi script automation chạy khác môi trường

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/khắc phục |
|---|---|---|
| Script chạy trong IDE nhưng không trong cron | Cwd/env/PATH khác nhau | In cwd, chọn PATH và executable rõ |
| `./config.json` không được tìm thấy | Relative path theo cwd khác | Chuyển path thành absolute, ghi rõ root |
| Tool báo “command not found” | PATH không chứa binary | Kiểm tra lookup trong **process đích** |
| Tool có tên đúng nhưng chạy khác | Binary/version khác | Xem full executable path và version |
| Alias làm việc trong terminal nhưng không ở CI | Alias không phải executable dependency | Gọi binary với args explicit |
| `/bin/sh` báo `[[: not found` | Script dùng syntax Bash dưới POSIX sh | Dùng Bash shebang và launcher tương ứng |
| `date -d` lỗi trên macOS | Dùng GNU-specific option trong BSD tool | Dùng API/runtime phù hợp hoặc kiểm tra platform |
| `WORKSPACE_DIR` có nhưng job vẫn lỗi | Biến rỗng/relative/path thiếu quyền | Kiểm tra type, absolute, existence, ACL |
| `CONFIG_FILE` path đúng mà app vẫn báo lỗi | Config content/schema/precedence sai | Parse/validate schema, kiểm tra source thật |
| Config bị ghi đè bởi file khác | Project/user/system config precedence | Kiểm tra override policy của tool |
| Service đọc config của admin | `HOME`/`USERPROFILE` khác identity | Cấp config path theo account service |
| Job không tìm thấy secret | Secret không được inject vào process | Kiểm tra source/permission, không in token |
| Job đọc nhầm secret môi trường khác | Default value/hardcoded fallback | Fail-fast, tách env và credentials |
| CMD gọi path có space thất bại | Thiếu quote/parse lồng | Giữ ranh giới args, dùng path tin cậy |
| PowerShell `Get-Command` trả function | Tên bị shadow bởi alias/function | Chọn `-CommandType Application`/path explicit |
| `$LASTEXITCODE` bằng lỗi của lệnh cũ | Biến native status stale | Capture ngay sau native invocation |
| `if ! tool` làm mất status gốc | `!` đảo exit status trong Bash | Dùng `if tool; then ... else rc=$?` |
| `set -e` không dừng ở một nhánh | Có ngoại lệ context shell | Kiểm tra lỗi tường minh |
| Cron job chạy ngoài múi giờ dự kiến | Scheduler timezone khác job timezone | Kiểm tra scheduler/cron implementation |
| `set -u` dừng vì biến chưa đặt | Required env chưa truyền | Validate biến trước invocation |
| `$PSScriptRoot` rỗng ở prompt | Không ở script/module file context | Dùng path explicit hoặc file script |
| Windows task ghi file không đúng chỗ | “Start in” không được cấu hình | Chỉ định cwd/output path rõ |
| Windows service không thấy mapped drive | Khác logon session/identity | Dùng path/network auth theo policy |
| Cùng binary chạy nhưng output tiếng Việt lỗi | Encoding/locale mismatch | Khai báo encoding, kiểm thử UTF-8 |
| Artifact khác ngày theo CI runner | Timezone/local date default khác | Dùng UTC hoặc business timezone explicit |
| Python script chạy nhưng thiếu thư viện | Interpreter/venv/dependencies khác | Gọi Python của toolchain đã khóa |
| Node CLI thất bại sau update | Toolchain/dependency version drift | Pin versions/lockfiles |
| `sudo -E` “sửa” lỗi nhưng rò secret | Kế thừa environment không tin cậy | Cấp biến cần thiết theo policy |
| Root-owned cache chặn user | Trước đó tool chạy với UID khác | Kiểm tra owner và sửa đúng scope có phép |
| `/tmp/report.json` biến mất | Temp/CI/container lifecycle | Publish vào artifact store/volume bền |
| Output file tồn tại nhưng là bản cũ | Chỉ kiểm tra exit code hoặc path | Kiểm tra freshness, schema, checksum |
| Upload thành công một phần | Không có commit/publish policy | Validate staging, retry idempotent |
| Retry tạo hai email/giao dịch | Thiếu idempotency key | Phân biệt retryable, dùng idempotency |
| Child không thoát khi CLI chạy trong CI | Kế thừa stdin/prompt hoặc output pipe đầy | Chọn DEVNULL/pipe và timeout, drain outputs |
| Timeout nhưng vẫn có child chạy | Chỉ cancel wait, chưa terminate | Reap/kill policy phù hợp |
| Tool trả nonzero nhưng CI báo success | Exit status bị ghi đè/bỏ qua | Capture/propagate status |
| Pipeline báo success khi stage trước lỗi | Shell lấy status stage cuối | Kiểm tra pipeline/`pipefail` theo shell |
| Container chạy với `USER` mới và mất quyền ghi | UID/GID không khớp volume | Kiểm tra mounts, ACL và security context |
| Job song song ghi đè output | Path cố định, thiếu locking/versioning | Per-run scratch và publish có kiểm soát |
| Config file tồn tại mà bị thay trong lúc chạy | Symlink/TOCTOU hoặc concurrent deployment | Kiểm soát path handles/ownership/reload |
| Environment được đổi nhưng service cũ không đổi | Process đã giữ snapshot environment | Reload/restart đúng cơ chế |
| Định danh executable bằng absolute path vẫn bị thay | Parent directory writable/nguồn không tin cậy | Quyền thư mục, checksum/signature/pinning |
| Logs lộ token | `set -x`/verbose/env dump/args | Redaction và logging policy |
| Không tái hiện được trên máy khác | Thiếu version/config/source details | Lưu manifest inputs và runtime metadata |

**Quy trình debug gợi ý:** xác định **process nào thật sự lỗi** → đọc **identity + cwd** → xác minh **executable path/version** → kiểm tra **required config/secret sources** → xác minh **input/output paths và quyền** → xem **stderr/exit status** → kiểm tra **timeout/retry/lifecycle**. Chỉ thay **một tầng nguyên nhân** mỗi lần để giữ khả năng tái lập.

## 72. Checklist vận hành cho job có môi trường tường minh

1. **Ghi tên/mục đích job** và điều kiện thành công theo nghiệp vụ.
2. **Xác định launcher**: terminal, cron, systemd, Task Scheduler, CI hay container.
3. **Chọn account/service identity rõ**; không mặc định root/Administrator.
4. **Chỉ ra cwd đầy đủ** hoặc nêu một root path để giải quyết mọi relative path.
5. **Không lẫn cwd với thư mục chứa script hoặc home**.
6. **Dùng đường dẫn absolute cho config/artifact quan trọng**.
7. **Kiểm tra các paths bắt buộc là fully qualified** theo OS, không chỉ tồn tại.
8. **Xác minh directory/file tồn tại đúng loại** tại preflight.
9. **Xác minh quyền đọc/ghi/traverse** theo identity thực, không chỉ theo environment.
10. **Chấp nhận runtime I/O failures** dù preflight đã đạt.
11. **Khai báo executable** và nguồn cài/toolchain có kiểm soát.
12. **Không dùng alias/function cá nhân** như dependency của job.
13. **Kiểm tra đúng tool version và features cần dùng**.
14. **Pin dependency/lockfile/image digest** khi cần reproducibility.
15. **Tránh đưa untrusted directories vào đầu PATH** của process đặc quyền.
16. **Truyền args tách biệt**, không dựng shell command text từ user input.
17. **Quote đường dẫn Bash** có spaces, Unicode, glob hoặc leading dash.
18. **Dùng `-LiteralPath` trong PowerShell** khi tên file phải được hiểu literal.
19. **Hiểu CMD parse-time expansion và delayed expansion**, không ghép raw input.
20. **Phân biệt Bash, POSIX sh, PowerShell và CMD** theo interpreter đang chạy.
21. **Khai báo tất cả required environment variables** và ý nghĩa của chúng.
22. **Tách required vars khỏi optional defaults** có chủ đích.
23. **Fail-fast khi required var unset/rỗng** trước tác dụng phụ.
24. **Không default secret hoặc endpoint production theo suy đoán**.
25. **Validate config schema/type/allowlist**, không chỉ file tồn tại.
26. **Xác định config precedence** theo tài liệu đúng phiên bản ứng dụng.
27. **Không `source`/`eval` config không tin cậy** như shell code.
28. **Không chuyển secret giá trị thô qua command line nếu có kênh an toàn phù hợp**.
29. **Không in toàn bộ environment, args hoặc config trong logs**.
30. **Chọn locale/time zone/encoding explicit** khi dữ liệu phụ thuộc chúng.
31. **Khởi tạo temp workspace theo mỗi run** bằng API tạo an toàn.
32. **Phân biệt cache, state, output artifact và temporary data**.
33. **Cấp quyền output/ACL phù hợp**; không dùng `chmod 777` để xử lý chung.
34. **Định nghĩa overwrite/versioning/retention** cho output.
35. **Validate output trước khi publish**, không chỉ nhìn exit code.
36. **Không dùng temp để giữ dữ liệu duy nhất** sau job/container restart.
37. **Giới hạn timeout và tài nguyên child process**, tránh job treo vô hạn.
38. **Draining stdout/stderr đúng cách** nếu dùng process APIs có redirect.
39. **Chụp exit status ngay sau tool**, không để cmdlet/log lấn mất status.
40. **Phân biệt config error, tool failure, timeout và cancel** khi báo lỗi.
41. **Quyết định retry theo loại lỗi**, không retry vô hạn.
42. **Dùng idempotency key** khi job có tác dụng phụ hoặc có thể bị retry.
43. **Cleanup chỉ tài nguyên mà job sở hữu**, không xóa workspace/volume mù.
44. **Kiểm thử từ cwd khác project** và với environment tối giản.
45. **Kiểm thử dưới đúng scheduler/CI/container** trước khi kết luận deploy thành công.
46. **Kiểm thử với path chứa spaces, Unicode và ký tự đặc biệt**.
47. **Thử config thiếu, sai schema và tool incompatible** để xác minh fail-fast.
48. **Ghi lại version, config source, job ID và exit status đã lọc secrets**.
49. **Có cơ chế cập nhật/reload config có kiểm soát** cho long-running services.
50. **Có rollback và giám sát sau triển khai** khi thay đổi tool, image, quyền hoặc data format.

## 73. Câu hỏi tự kiểm tra và gợi ý

1. Working directory và thư mục chứa script có mặc định giống nhau không?
2. Một relative path được resolve theo cwd của shell hay theo một quy tắc riêng của app?
3. Vì sao `cron` chạy một script có thể không tìm thấy `./config.toml`?
4. `WORKSPACE_DIR` được đặt có chứng minh directory tồn tại/writable không?
5. Tại sao project root và user home cần phân biệt?
6. Trong Bash, `BASH_SOURCE[0]` có portable sang `/bin/sh` không?
7. Vì sao `cd` trong subshell dễ kiểm soát hơn đổi cwd của shell được source?
8. Một process child có bị đổi cwd khi parent `cd` sau lúc spawn không?
9. `PATH` quyết định điều gì khi gọi tên executable không chứa slash?
10. `command -v` có luôn chứng minh executable binary path đáng tin không?
11. Tại sao alias/function cá nhân không nên là dependency CI?
12. Có tool trên PATH có chứng minh phiên bản tương thích không?
13. Vì sao version string không nên so lexicographic theo text?
14. Một absolute executable path có tự xác nhận binary trusted không?
15. Bash `${REQUIRED:?message}` bắt lỗi trong trường hợp nào?
16. `set -u` có chặn một required var được đặt bằng chuỗi rỗng không?
17. `[[ -f config ]]` có bảo đảm schema của config hợp lệ không?
18. Tại sao `source config.env` có thể là hành động thực thi code?
19. Có một thứ tự ưu tiên config chung cho tất cả CLI không?
20. Vì sao một default endpoint production có thể nguy hiểm?
21. Khi config chứa token, log nên ghi tên khóa hay giá trị thực?
22. Vì sao `sudo -E` không phải cách sửa lỗi environment an toàn chung?
23. `env -i` có thay user ID hoặc tạo sandbox không?
24. `LC_ALL`, `TZ` và encoding liên quan cùng một vấn đề hay ba vấn đề khác nhau?
25. `umask` là environment variable hay process state?
26. Khi tool ghi thành công vào `/tmp`, artifact có chắc sống qua CI job không?
27. Tại sao process trả exit code 0 chưa đủ chứng minh báo cáo mới đã publish?
28. Vì sao `if ! tool; then rc=$?` không giữ mã lỗi gốc trong Bash?
29. `set -e` có tự dừng trong mọi trường hợp command thất bại không?
30. PowerShell `$PSScriptRoot` có phải luôn là working directory không?
31. `$HOME`, `Get-Location` và `$PSScriptRoot` là ba khái niệm gì?
32. Vì sao `Join-Path` và `-LiteralPath` hữu ích với paths có spaces/wildcards?
33. Khi nào `Get-Command` có thể trả function thay vì native executable?
34. Trong PowerShell, `$LASTEXITCODE` và `$?` khác nhau thế nào?
35. `Resolve-Path` có thể làm một relative path độc lập với cwd ban đầu không?
36. Vì sao không nên dùng `Invoke-Expression` để ghép tool path và config path?
37. CMD `%CD%` và `%~dp0` khác nhau ở điều gì?
38. Vì sao delayed expansion trong CMD có thể làm path chứa `!` bị đổi?
39. `WorkingDirectory=` trong systemd thuộc hợp đồng nào?
40. `EnvironmentFile=` của systemd có mặc định là Bash source file không?
41. Windows Task Scheduler có thuộc tính “Start in” dùng để làm gì?
42. Tại sao `-NoProfile` của PowerShell đôi khi làm lộ dependency ngầm?
43. `working-directory:` trong CI có tự pin Python/Node version không?
44. `WORKDIR` trong Dockerfile có tự đảm bảo output directory writable không?
45. Kubernetes `workingDir` có tự mount config hoặc secrets không?
46. Trong Python `subprocess.run`, `cwd=` và `env=` ảnh hưởng những gì?
47. Dùng `os.environ.copy()` cho child không tin cậy có rủi ro nào?
48. Vì sao retry lại một job đã timeout có thể gây tác dụng phụ trùng lặp?
49. Test “job có output file” đã đủ để chứng minh artifact được cập nhật mới chưa?
50. Hãy mô tả thứ tự chẩn đoán job chỉ lỗi trong CI nhưng chạy tốt trong terminal.

**Gợi ý đáp án ngắn:** (1) không; (2) tùy tầng thực sự resolve; (3) cron cwd và environment khác; (4) không; (5) vai trò lưu trữ và source riêng; (6) không; (7) không đổi cwd caller; (8) không tự thay; (9) command lookup; (10) không vì alias/function và provenance; (11) không có trong noninteractive shell; (12) không; (13) `3.10` không được so như text `3.9`; (14) không, còn owner/provenance; (15) unset hoặc rỗng; (16) không; (17) không; (18) file chứa shell statements; (19) không; (20) có thể ghi vào production ngoài ý định; (21) tên khóa/source đã lọc; (22) kế thừa secret/PATH không tin cậy; (23) không; (24) locale, timezone và byte encoding riêng; (25) process state; (26) không; (27) có thể output cũ/chưa validate; (28) `!` đảo status; (29) không; (30) không; (31) script directory, user home và cwd; (32) giữ path và giảm wildcard interpretation; (33) shadowing; (34) Boolean vs numeric native exit; (35) không nếu input relative vẫn được resolve từ cwd; (36) shell/code injection; (37) cwd vs batch file directory; (38) CMD parse/expansion; (39) cwd của service; (40) không; (41) chọn cwd task; (42) profile đã che dependency; (43) không; (44) không; (45) không; (46) cwd và child environment; (47) truyền secrets/loader vars; (48) thiếu idempotency/commit detection; (49) chưa, phải kiểm tra freshness/schema/checksum; (50) process/identity → cwd → executable/version → config/secret → paths/permissions → exit/outputs/timeout.

## 74. Tổng kết

Tự động hóa bền vững bắt đầu từ **hợp đồng chạy có thể kiểm tra**: job phải biết nó đang chạy ở directory nào, gọi đúng executable/version nào, nhận cấu hình bắt buộc từ đâu, chạy dưới identity nào và sẽ đặt dữ liệu đầu ra ở đâu. **Không thể thay hợp đồng ấy bằng lời hứa “nó chạy trên máy tôi”.**

Với Bash, hãy kiểm tra biến required, paths, công cụ và mã lỗi trước khi ghi dữ liệu; giới hạn việc đổi cwd trong subshell khi phù hợp. Với PowerShell, phân biệt `$PSScriptRoot`, `$HOME`, `Get-Location`, gọi native tool qua đường dẫn đã xác minh và kiểm tra `$LASTEXITCODE`. Với CMD/batch, nắm rõ `%CD%`, `%~dp0` và thời điểm expansion. Với ứng dụng dùng Python/.NET, truyền `cwd`, `env` và argument list tường minh cho từng child. Với cron, systemd, Task Scheduler, container và CI, hãy đặt context ở **đúng tầng launcher** và không phụ thuộc vào shell profile cá nhân.

Khi job lỗi, **đừng vội cấp quyền cao hoặc sao chép toàn bộ environment**. Hãy kiểm tra identity, cwd, đường dẫn và phiên bản tool, config schema/secrets, output permissions, trạng thái thực thi và vòng đời artifacts. Đó là cách vận dụng các nguyên tắc của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` để xây pipeline và script dễ đọc, an toàn, tái lập và có thể kiểm chứng qua nhiều môi trường.
