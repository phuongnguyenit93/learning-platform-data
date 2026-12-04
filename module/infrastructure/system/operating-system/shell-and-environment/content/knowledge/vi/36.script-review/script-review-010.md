# Ghi nhận điều kiện hỗ trợ và bằng chứng kiểm thử

Một script chạy thành công trên máy của người viết chưa đủ để tuyên bố script được hỗ trợ trên mọi máy, mọi shell hoặc mọi môi trường CI. Nó có thể phụ thuộc vào một phiên bản Bash cụ thể, một option riêng của GNU `sed`, đường dẫn được khai báo trong profile, quyền truy cập file, encoding của terminal hoặc một executable chỉ có trên máy cá nhân. Khi bàn giao, người review cần biết **script được thiết kế để chạy ở đâu, đã kiểm tra trong điều kiện nào, bằng chứng nào xác nhận kết quả và giới hạn nào vẫn chưa được kiểm chứng**.

Bài này thuộc chương **Đánh giá script** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module hướng tới làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline và mã thoát; đồng thời thực hành viết script, kiểm soát tiến trình, cấu hình `PATH` và phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra. Chủ đề trực tiếp là **“Ghi nhận điều kiện hỗ trợ và bằng chứng kiểm thử”**.

> **Nguyên tắc review:** Một tuyên bố hỗ trợ phải gắn với điều kiện có thể nhận diện; một tuyên bố đã kiểm thử phải gắn với lần chạy có thể truy vết. Ghi rõ **đã thử gì, ở đâu, với phiên bản nào, bằng dữ liệu nào, kết quả ra sao và còn điều gì chưa thử**. Không biến “chưa thấy lỗi” thành “đã hỗ trợ”.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Viết support contract cho script: OS, shell, version, dependencies, permissions, encoding và cách khởi chạy.
2. Phân biệt **supported**, **tested**, **not tested**, **unsupported** và **best effort**.
3. Xây test matrix dựa trên môi trường và tính năng thực sự được cam kết.
4. Thu thập bằng chứng cho success path, failure path, boundary cases và portability.
5. Ghi nhận command invocation, exit status, stdout/stderr, artifacts và hậu điều kiện.
6. Chụp lại môi trường thực thi mà không làm lộ credentials hoặc dữ liệu nhạy cảm.
7. Dùng đúng cơ chế ghi nhận status trong Bash, PowerShell và CMD.
8. Phân biệt test chạy trên laptop, CI runner, container, SSH remote và service scheduler.
9. Đưa ra kết luận có giới hạn dựa trên bằng chứng, không suy rộng từ một lần chạy.
10. Tạo review record đủ để người khác tái hiện, đánh giá và duy trì script.

## 2. Bốn khái niệm phải tách riêng

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Supported | Môi trường nằm trong phạm vi script cam kết hoạt động | Bash 5.x trên Linux x86-64 với GNU coreutils |
| Tested | Có bằng chứng test trong môi trường cụ thể | CI runner Ubuntu với Bash 5.2 và GNU awk |
| Not tested | Chưa có lần kiểm chứng đủ tin cậy | macOS runner chưa được đưa vào matrix |
| Unsupported | Môi trường bị loại khỏi hợp đồng | Windows CMD trực tiếp nếu script yêu cầu Bash |
| Best effort | Có thể hoạt động nhưng không cam kết đầy đủ | Shell gần POSIX chưa có trong CI |

Một môi trường có thể **supported nhưng chưa tested trong phiên bản phát hành hiện tại** nếu hợp đồng cho phép và có căn cứ kỹ thuật; tuy nhiên phải ghi rõ khoảng trống đó. Một môi trường đã từng test nhưng dependency hoặc runner image đã thay đổi cũng không tự động còn bằng chứng hiện hành.

### 2.1. “Chạy được một lần” không đồng nghĩa “được hỗ trợ”

Người viết có thể chạy script thành công trong WSL Ubuntu với Bash 5.2. Điều đó chỉ là bằng chứng cho lần chạy ấy. Nó không chứng minh script chạy được trên Windows PowerShell 5.1, macOS default shell, Alpine BusyBox hoặc Bash 3.2.

### 2.2. “Test pass” cần biết chính xác test nào

Một log có dòng `PASS` nhưng không có test ID, input, runner và command không đủ để người khác biết điều gì đã được xác minh. Test pass chỉ có ý nghĩa trong phạm vi **assertions thực sự được chạy**.

### 2.3. “Không có lỗi” không phải bằng chứng đầy đủ

Một job có thể không báo lỗi vì chưa đi vào nhánh xử lý file có dấu cách, chưa gặp filename bắt đầu bằng `-`, chưa chạy với locale khác hoặc không kiểm status của stage đầu trong pipeline. Bằng chứng phải nói được test đã bao phủ điều gì và bỏ trống điều gì.

## 3. Xác định phạm vi hỗ trợ trước khi test

Đừng bắt đầu bằng việc liệt kê mọi hệ điều hành trên thế giới. Bắt đầu từ **người dùng và cách họ thực thi script**.

### 3.1. Xác định mục đích của script

Một script có thể thuộc một trong các nhóm:

- Developer tool chạy tương tác trong terminal.
- Build/test script chạy trong CI non-interactive.
- Job định kỳ chạy bằng cron hoặc Task Scheduler.
- Service helper được systemd hoặc service manager gọi.
- Remote automation chạy qua SSH.
- Container entrypoint hoặc init script.
- Script quản trị cần quyền đặc biệt.
- Script hỗ trợ nhiều hệ điều hành và nhiều shell.

Mỗi nhóm có điều kiện khác nhau. Một script cần prompt tương tác không thể mặc nhiên chạy trong CI không có TTY. Một script dùng PATH từ profile người dùng không thể giả định cron nhận cùng PATH.

### 3.2. Xác định ai sở hữu môi trường

| Thành phần | Người/nhóm thường quản lý | Bằng chứng cần ghi |
| --- | --- | --- |
| OS và architecture | IT/platform/runner provider | OS release, architecture, image |
| Shell/interpreter | Developer/platform | Executable path, version |
| System utilities | OS image/package manager | Implementation và version |
| Runtime/libraries | Application/platform | Runtime version, package lock |
| PATH và environment | Launcher/job configuration | Các giá trị cần thiết đã redact |
| Filesystem/permissions | OS/platform/security | Path class, access mode, identity |
| Network/proxy/DNS | Network/platform team | Endpoint category và connectivity result |
| Test fixtures | Project/test owner | Fixture ID, checksum/version |
| CI workflow | Repository/platform owner | Workflow/job/runner revision |

Nếu một thành phần do người dùng tự cài, support contract cần ghi rõ ai chịu trách nhiệm version và update. Đừng ghi “cần Python” khi thực tế script yêu cầu **Python 3.11 trở lên và một số package cụ thể**.

### 3.3. Phân biệt runtime host với nơi command thực sự chạy

Terminal local có thể gọi SSH, Docker, WSL, PowerShell child hoặc remote API. Khi ấy OS của terminal không phải OS của mọi process trong workflow. Ghi riêng:

- Client/host environment.
- Interpreter/launcher environment.
- Remote/container/service environment.
- Environment của từng child process nếu có khác biệt ảnh hưởng kết quả.

## 4. Viết support contract rõ ràng

Support contract là phần mô tả điều kiện để người dùng biết script được chạy như thế nào và project chịu trách nhiệm đến đâu.

### 4.1. Những mục tối thiểu

| Mục | Nội dung cần nêu |
| --- | --- |
| OS | Hệ điều hành và release family/version được hỗ trợ |
| Architecture | x86-64, ARM64 hoặc architecture khác |
| Shell | Bash, POSIX `sh`, PowerShell, CMD... |
| Shell version | Minimum và range đã kiểm |
| Runtime | Python/Node/.NET/Java nếu có |
| Dependencies | Tên tool, version hoặc feature cần có |
| Launch method | Command line, shebang, scheduler, CI |
| Permissions | Account, read/write/execute access |
| Filesystem | Loại path, symlink/UNC/network mount nếu liên quan |
| Encoding | Input/output encoding, BOM, newline |
| Locale/timezone | Các giả định có ảnh hưởng parse/sort/date |
| Network | Proxy, DNS, endpoint hoặc offline requirement |
| Limits | Input size, timeout, memory/disk, concurrency |
| Exclusions | Môi trường không cam kết hoặc chưa kiểm |

### 4.2. Ví dụ support statement tốt

```text
Supported:
- Linux x86-64 images based on the project's pinned runtime image.
- Bash >= 5.1.
- GNU awk and GNU coreutils versions provided by the pinned image.
- Non-interactive execution with a readable input file and a writable output directory.

Tested:
- CI image "example-linux-runner:2026.12" at digest <recorded digest>.
- Bash version <captured version>.
- GNU awk version <captured version>.
- Fixture suite revision <commit or artifact ID>.

Not currently claimed:
- macOS default Bash 3.2.
- Windows CMD direct execution.
- BusyBox-only containers.
- Network filesystems with concurrent writers.
```

Đây là **mẫu minh họa**; các placeholder phải được thay bằng bằng chứng thực trước khi phát hành. Không copy version ví dụ thành cam kết sản phẩm nếu chưa kiểm.

### 4.3. Ví dụ statement quá mơ hồ

```text
Works on Linux and Windows.
Requires common command-line tools.
Tested successfully.
```

Statement này không nói Linux distro nào, Windows shell nào, tool implementation nào, version nào hoặc test nào đã chạy. Nó dễ tạo kỳ vọng sai.

### 4.4. Ghi rõ giới hạn thay vì dùng từ “portable” chung chung

Một script có thể portable **trong nhóm Bash 5.x trên Linux** nhưng không portable sang POSIX `sh`. Một script PowerShell có thể chạy trên Windows và Linux nhưng vẫn phụ thuộc native executable chỉ có trên Windows. Mô tả portability theo **từng phần và từng điều kiện**, không gắn nhãn chung nếu chưa có bằng chứng.

## 5. Ma trận môi trường: test ở đâu và ghi gì?

Test matrix giúp review nhìn ra khoảng trống giữa môi trường được hỗ trợ và môi trường đã xác minh.

### 5.1. Ví dụ matrix cho script Bash

| ID | Environment | Shell | Dependency | Trạng thái bằng chứng |
| --- | --- | --- | --- | --- |
| M01 | Pinned Linux CI image | Bash 5.x | GNU awk/coreutils | Tested nếu có artifact run |
| M02 | Debian/Ubuntu host | Bash version trong support range | GNU utilities | Chỉ Tested nếu có run record |
| M03 | Alpine container | BusyBox ash | BusyBox applets | Chưa test thì ghi Not tested |
| M04 | macOS | Default Bash/zsh | BSD utilities | Cần test riêng nếu tuyên bố hỗ trợ |
| M05 | Windows PowerShell | PowerShell 7+ | Native tools | Chỉ supported nếu có implementation phù hợp |
| M06 | Windows CMD | cmd.exe | Batch builtins | Unsupported nếu script yêu cầu Bash |
| M07 | WSL | Linux Bash trong WSL distro | Linux utilities | Là môi trường riêng, cần test |
| M08 | SSH remote | Remote shell trên host đích | Remote utilities | Ghi rõ test tại remote host |

Matrix trên là **cách tổ chức thông tin**, không phải kết quả test của project. Chỉ đổi một ô sang Tested sau khi có evidence cụ thể.

### 5.2. Không test mọi tổ hợp nếu không cần

Có thể giảm số tổ hợp bằng cách chọn các environment đại diện cho rủi ro khác nhau:

- Minimum supported version.
- Current pinned production image.
- Latest version được cam kết.
- Implementation khác (GNU/BSD/BusyBox) nếu có hỗ trợ.
- Platform khác (Windows/macOS/Linux).
- Interactive và non-interactive nếu behavior khác nhau.

Đây là equivalence partitioning có chủ đích. Ghi lý do vì sao các môi trường được xem là tương đương; đừng bỏ matrix chỉ vì chi phí CI.

### 5.3. Test tối thiểu và test đầy đủ

Smoke test có thể xác nhận interpreter khởi động, dependency lookup và một success case. Nó không thay integration suite cho quoting, error handling, permission và side effects. Trong matrix, ghi loại test đã chạy, không chỉ một dấu xanh.

### 5.4. Trạng thái từng hàng

Các nhãn gợi ý:

- `PASS`: tất cả assertions bắt buộc của hàng đã đạt.
- `FAIL`: có assertion không đạt.
- `BLOCKED`: test chưa thể chạy vì điều kiện ngoài phạm vi harness.
- `NOT_RUN`: chưa được thực hiện.
- `SKIP_APPROVED`: bỏ qua theo policy đã ghi lý do.
- `FLAKY`: kết quả không ổn định, cần điều tra.
- `UNSUPPORTED`: môi trường bị loại khỏi support contract.

Không dùng `PASS` cho test bị skip. Không đổi `BLOCKED` thành `PASS` vì một môi trường gần giống đã thành công.

## 6. Phiên bản shell và cách khởi chạy

### 6.1. Ghi executable path và version

Một dòng `bash --version` là hữu ích nhưng chưa đủ nếu script được chạy bằng `/bin/sh` hoặc một Bash khác trong PATH.

```bash
printf 'shell=%s\n' "${BASH_VERSION:-not-bash}"
printf 'shell_path=%s\n' "$(command -v bash 2>/dev/null || true)"
bash --version | sed -n '1p'
```

Mẫu này để thu thông tin trong test environment; nếu `command -v` thất bại, đừng coi `true` đã chứng minh Bash tồn tại. Trong evidence record phải ghi rõ **command nào thực sự khởi chạy script**, chẳng hạn `bash script.sh`, `./script.sh` theo shebang hoặc `sh script.sh`.

### 6.2. Shebang và explicit interpreter có thể khác nhau

```sh
#!/usr/bin/env bash
```

`/usr/bin/env bash` tìm Bash qua PATH của process launch. Còn:

```sh
/bin/bash ./script.sh
```

gọi một path cụ thể. Hai cách có thể chọn phiên bản khác. Test nên bao gồm launch mode production và ghi resolved interpreter.

### 6.3. Bash 3.x và Bash 5.x không có cùng mọi feature

Nếu script dùng associative arrays, nameref, `mapfile`, `globstar`, `wait -n` hoặc syntax mới, cần xác định minimum version theo feature thực. Không ghi “Bash 4+” theo thói quen nếu có tính năng yêu cầu version cao hơn; hãy kiểm đúng option/syntax và test ở minimum.

### 6.4. POSIX `sh` là hợp đồng khác

Một script có đuôi `.sh` không tự động là POSIX. Các dấu hiệu Bash-specific thường gặp:

- `[[ ... ]]` và `(( ... ))`.
- Arrays và `PIPESTATUS`.
- `source` thay cho POSIX dot command `. file`.
- Process substitution `<(...)`.
- `shopt`, `mapfile`, `local` (không thuộc POSIX chuẩn).
- `set -o pipefail` không được POSIX `sh` bảo đảm.

Nếu support contract nói POSIX `sh`, hãy lint/test trên shell targets như `dash` hoặc implementation thực được cam kết; không chỉ chạy Bash ở POSIX mode rồi suy rộng.

### 6.5. PowerShell edition/version

Ghi rõ Windows PowerShell 5.1 hay PowerShell 7.x. Cmdlet parameters, encoding defaults, native argument passing và native-command error handling có thể khác. Dùng `$PSVersionTable` để thu edition/version, nhưng đừng log toàn bộ environment chỉ để lấy một trường.

### 6.6. CMD và PowerShell không phải hai cách viết tương đương

Nếu script được cung cấp dạng `.bat`/`.cmd`, test bằng `cmd.exe`. Nếu gọi `pwsh.exe` từ CMD, ghi cả version của CMD/Windows và PowerShell child. Không ghi “Windows tested” khi chỉ kiểm một batch wrapper gọi PowerShell.

## 7. Ghi nhận dependencies và feature assumptions

### 7.1. Danh sách dependency có thể tái hiện

| Dependency | Vai trò | Điều kiện hỗ trợ | Cách xác minh |
| --- | --- | --- | --- |
| `awk` | Parse/filter TSV | GNU/BSD/implementation cụ thể | Version/feature probe |
| `sort` | Sắp xếp records | Locale/option contract | Version + fixture output |
| `mktemp` | Staging file | Template syntax của implementation | Test tạo unique file |
| `python3` | Helper runtime | Minimum version và modules | Version + import smoke |
| `pwsh` | PowerShell host | Edition/version cụ thể | `$PSVersionTable` |
| `git` | Revision/metadata | Minimum version nếu dùng option mới | `git --version` |

Đây là ví dụ minh họa, không phải dependency list của sản phẩm thực tế. Dependency record nên phân biệt **tool name**, **implementation**, **minimum version**, **optional feature**, **provisioning owner**.

### 7.2. Kiểm command lookup trong đúng process

POSIX/Bash:

```bash
for name in awk sort mktemp; do
  if command -v "$name" >/dev/null 2>&1; then
    printf 'FOUND %s\n' "$name"
  else
    printf 'MISSING %s\n' "$name" >&2
    exit 20
  fi
done
```

PowerShell:

```powershell
foreach ($name in 'git', 'python') {
    $command = Get-Command -Name $name -CommandType Application -ErrorAction SilentlyContinue
    if ($null -eq $command) {
        throw "Required application not found: $name"
    }
    Write-Output "FOUND $name"
}
```

CMD:

```bat
@echo off
where.exe git.exe >nul 2>nul
if errorlevel 1 (
    echo MISSING git.exe 1>&2
    exit /B 20
)
echo FOUND git.exe
```

Lookup chỉ là preflight. Một executable có thể được tìm thấy nhưng không chạy được, thiếu shared library, không đủ quyền hoặc không hỗ trợ option mà script cần.

## 8. Ghi nhận exit status và output theo từng shell

### 13.1. Bash/POSIX-like shell

Lưu status ngay sau command:

```bash
if bash ./run-check.sh; then
    script_status=0
else
    script_status=$?
fi
printf 'script_exit=%s\n' "$script_status"
```

Đối với pipeline Bash, lưu `PIPESTATUS` ngay:

```bash
set -o pipefail
producer | filter | sort
stage_codes=( "${PIPESTATUS[@]}" )
printf 'producer=%s filter=%s sort=%s\n' "${stage_codes[0]}" "${stage_codes[1]}" "${stage_codes[2]}"
```

Đây là Bash-specific. Nếu chạy POSIX `sh`, đừng ghi rằng đã thu được mọi stage status từ `$?` của pipeline; hãy tách stages hoặc dùng harness có hỗ trợ.

### 13.2. PowerShell cmdlets

PowerShell có error stream/records và terminating/non-terminating errors. Đối với bước bắt buộc, dùng `-ErrorAction Stop` khi phù hợp và ghi exception/error category đã redact. `$?` là Boolean success indicator theo semantics PowerShell; nó không thay numeric exit code của native process.

### 13.3. PowerShell native executable

Lưu `$LASTEXITCODE` ngay sau native command:

```powershell
& git --version
$nativeExit = $LASTEXITCODE
Write-Output "native_exit=$nativeExit"
```

Ví dụ này giả định `git` là native application đã được resolve. Trong review, ghi executable path/version thực; không dùng output version thay cho exit status.

### 13.4. Windows CMD

Capture `%ERRORLEVEL%` ngay sau command:

```bat
@echo off
tool.exe --check
set "tool_exit=%ERRORLEVEL%"
echo tool_exit=%tool_exit%
exit /B %tool_exit%
```

Trong parenthesized block, `%ERRORLEVEL%` có thể expand trước khi lệnh chạy. `if errorlevel N` thường là so sánh ngưỡng “N trở lên”, không phải equality. Evidence phải ghi đúng shell/command structure.

### 13.5. Ghi stdout/stderr tách biệt khi cần

Nếu tool tạo machine output trên stdout và diagnostics trên stderr, capture riêng. Không gộp `2>&1` trước khi parse JSON/TSV. Nếu cần chia sẻ logs, redact tokens, user data và internal hostnames theo policy.

## 9. Test coverage: có test nào và không có test nào?

Test matrix nên ánh xạ tới behavior và risks.

| Nhóm test | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Smoke | Interpreter và entrypoint khởi động? | `--help`, minimal fixture |
| Positive | Dữ liệu hợp lệ cho output đúng? | Input chuẩn, expected artifact |
| Negative | Lỗi được phát hiện và propagate? | Missing tool, permission denied |
| Boundary | Giới hạn được xử lý đúng? | Empty file, max size, zero records |
| Portability | Shell/OS implementation khác có hoạt động? | GNU/BSD utility |
| Integration | Child/FS/network thực hoạt động? | Temp files, SSH sandbox |
| Security | Không chạy input thành code, không lộ secrets? | Untrusted filename/path |
| Performance | Đạt giới hạn resource/time? | Dataset đại diện |
| Recovery | Cleanup/rollback đúng khi fail? | Stage lỗi giữa pipeline |
| Regression | Bug cũ có tái diễn? | Test ID gắn issue |

### 14.1. Test case cần có precondition và oracle

Một test tốt nêu:

- Given: trạng thái ban đầu/fixture.
- When: command hoặc workflow chính xác.
- Then: status, streams, artifacts và side effects mong đợi.

Không chỉ ghi “script chạy tốt”. Ví dụ: “Với TSV hợp lệ có 8 dòng data, command trả 0, tạo report 4 dòng data + header, sort tăng theo ID và byte output bằng expected fixture”.

### 14.2. Negative tests phải kiểm hậu điều kiện

Nếu validator lỗi, không đủ assert exit nonzero; cần kiểm output cũ không bị thay, temp cleanup, không publish partial result và không gửi thông báo success. Bằng chứng status một mình không chứng minh các side effects đã được kiểm.

### 14.3. Test skip/blocked phải được ghi rõ

Nếu không có macOS runner, ghi `NOT_RUN` hoặc `BLOCKED` kèm lý do. Không gộp nó vào số lượng pass và không tuyên bố portability đã được chứng minh.

### 14.4. Test flaky phải giữ lịch sử

Không xóa lần fail rồi chỉ lưu lần pass cuối. Ghi các lần retry, pattern failure, runner IDs và nguyên nhân nếu xác định được. Nếu test chỉ pass sau retry, ghi `FLAKY` hoặc status phù hợp theo policy.

## 10. Ghi nhận bằng chứng cho các điều kiện shell thường bị bỏ sót

### 15.1. Quoting và argument boundaries

Test filename có spaces, Unicode, quote, wildcard và leading dash. Evidence nên ghi fixture name và assertion số arguments/giá trị được nhận; không chỉ ghi command text đã nhìn bằng mắt.

### 15.2. Environment variables

Ghi tên biến cần thiết, scope, source và trạng thái presence/value đã redact. Kiểm trong child process được launch thực tế nếu script phụ thuộc inheritance. Không ghi toàn bộ environment.

### 15.3. PATH resolution

Ghi resolved executable path và version, hoặc feature probe. Nếu có aliases/functions/shims, ghi loại command được resolve. Một command cùng tên nhưng đến từ directory khác có thể đổi behavior.

### 15.4. Streams và pipelines

Test empty input, large output, broken pipe, stage failure, `pipefail` behavior và stdout/stderr separation. Lưu status từng stage nếu shell hỗ trợ; ghi rõ giới hạn nếu không.

### 15.5. Exit codes

Ghi expected vs actual status, nơi status được capture và wrapper exit. Tránh đọc `$?` sau lệnh logging, `$LASTEXITCODE` sau native command khác hoặc `%ERRORLEVEL%` đã bị expansion sớm.

### 15.6. Processes/signals/cleanup

Nếu script khởi chạy background processes, test completion, wait/reaping, cancellation, timeout và cleanup. Evidence cần xác nhận không còn child process/resource sau test khi contract yêu cầu.

### 15.7. Startup configuration

Ghi invocation login/non-login, interactive/non-interactive, profile loaded hay `-NoProfile`, service manager hoặc scheduler. Không lấy PATH của interactive terminal làm bằng chứng cho cron/systemd/Task Scheduler.

## 11. Tính tái lập: từ command line đến môi trường

### 16.1. Ghi command đã chạy, không chỉ lệnh dự kiến

Có thể ghi invocation với placeholder cho secrets:

```text
bash ./scripts/check.sh --input <fixture-path> --output <artifact-path>
PowerShell: pwsh -NoProfile -File ./scripts/check.ps1 -InputPath <fixture> -OutputPath <artifact>
CMD: cmd.exe /D /C run-check.cmd <fixture> <artifact>
```

Đây là ví dụ định dạng. Evidence thực tế phải lưu command/arguments đã được redact theo policy và đúng launcher.

### 16.2. Ghi working directory

Relative paths phụ thuộc current working directory. Ghi cwd tương đối với workspace hoặc project root, không chỉ ghi `./input.tsv`. Nếu cwd chứa username/internal path, redact phần không cần thiết nhưng vẫn giữ đủ thông tin để tái hiện.

### 16.3. Ghi environment bằng allowlist

Một cách an toàn là chỉ thu biến liên quan:

```bash
for name in LANG LC_ALL TZ CI; do
  if printenv "$name" >/dev/null 2>&1; then
    printf '%s=present\n' "$name"
  else
    printf '%s=unset\n' "$name"
  fi
done
```

Ví dụ chỉ ghi presence, không ghi values. Nếu cần ghi locale/timezone thực, dùng allowlist cho các biến không nhạy cảm. Không mở rộng sang `env` toàn bộ.

### 16.4. Ghi identity theo mức tối thiểu

Permission tests phải biết process chạy dưới identity nào, nhưng không nhất thiết ghi username/email đầy đủ vào artifact công khai. Có thể ghi role/service account class, UID/GID ở môi trường được phép hoặc Windows token context đã được redact.

### 16.5. Ghi version và provenance

Version output nên đi kèm resolved executable path hoặc image digest khi có nhiều bản cùng tên. Ví dụ `python --version` không chứng minh đó là Python mà service thực sự dùng nếu service có interpreter path riêng.

## 12. CI evidence và artifacts

### 17.1. Một CI run record nên gồm

- Repository/revision/commit.
- Workflow, job, step và run ID.
- Runner OS/image label và image digest nếu có.
- Shell executable/version.
- Dependencies/version/feature probes.
- Test IDs và pass/fail/skip counts.
- Start/end time, timezone và duration.
- Exit status của test harness.
- Artifact references, checksums hoặc report IDs.
- Retry/flaky annotations.
- Redaction/retention policy.

### 17.2. Logs và artifacts phục vụ mục đích khác nhau

Logs giải thích diễn biến; artifacts lưu output/test reports cần review hoặc tái sử dụng. Không upload toàn workspace mặc định. Chỉ lưu những files cần thiết, loại bỏ secrets, temporary files, raw customer data và debug dumps không cần thiết.

### 17.3. Retention và access control

Ghi thời hạn giữ artifact, ai được đọc, link có hết hạn không và cách xóa theo policy. Một test report có thể chứa paths, usernames hoặc snippets nhạy cảm; không mặc định mọi CI artifact đều public.

### 17.4. Evidence phải gắn với đúng revision

Một lần CI pass trên commit A không chứng minh commit B đã pass. Gắn commit SHA hoặc immutable revision vào review record; nếu source/test/runner image thay đổi, xác định evidence cũ còn hiệu lực hay cần chạy lại.

### 17.5. Không dùng badge xanh làm toàn bộ evidence

Status badge chỉ tóm tắt trạng thái job gần nhất theo cấu hình. Reviewer cần link run, revision, test matrix và artifacts để biết chính xác cái gì đã được chạy.

## 13. Phân loại kết quả review

| Kết quả | Khi dùng | Ví dụ ghi nhận |
| --- | --- | --- |
| PASS | Assertions bắt buộc đạt | T01–T12 pass trên runner pin |
| FAIL | Một assertion không đạt | T07 output order sai |
| BLOCKED | Không thể chạy vì prerequisite ngoài test | Runner ARM64 không được cấp |
| NOT_RUN | Chưa thực hiện | macOS matrix chưa chạy |
| SKIP_APPROVED | Được skip theo policy | Network integration bị disable trong fork |
| FLAKY | Kết quả không ổn định | T09 pass 2/3 lần |
| WAIVED | Rủi ro được người có thẩm quyền chấp nhận | Legacy shell được miễn đến ngày cụ thể |
| UNSUPPORTED | Môi trường nằm ngoài contract | Native CMD không được hỗ trợ |

Không gộp `WAIVED`, `SKIP_APPROVED` hoặc `NOT_RUN` vào PASS. Nếu một môi trường unsupported, ghi rõ ngoài phạm vi; không giả làm blocked.

### 18.1. PASS phải có scope

Nên ghi “PASS: T01–T12 trên Linux CI image digest X” thay vì “Script passed”. Một test pass không mở rộng support scope ngoài environment và behavior đã xác minh.

### 18.2. FAIL cần chỉ rõ assertion

Ghi test ID, expected, actual, runner/revision, status/diagnostic và impact. Tránh chỉ ghi “CI red” hoặc dán hàng nghìn dòng log không có điểm bắt đầu.

### 18.3. BLOCKED không phải FAIL nhưng cũng không phải PASS

Nếu test không thể chạy vì runner unavailable, ghi blocker, owner và next action. Nếu test bị chặn do script không thỏa prerequisite mà script phải tự cung cấp, đó có thể là product failure, không phải môi trường miễn trừ.

### 7.3. Version string không luôn đủ

Một tool có vendor patches hoặc feature flags khác nhau dù cùng version label. Khi cần feature cụ thể, ghi **feature probe** trên fixture không nhạy cảm và expected behavior. Đừng chỉ assert version string rồi giả định mọi build có cùng capabilities.

### 7.4. Lock dependencies khi cần độ tái lập

CI image digest, package lockfile, toolchain file hoặc container tag đã pin có thể giúp tái hiện môi trường. Tag `latest` thường thay đổi theo thời gian; nếu dùng, evidence cần ghi digest/version thực tại lần chạy.

## 14. PATH, environment variables và shell startup

### 8.1. Ghi những biến ảnh hưởng trực tiếp đến hành vi

Ví dụ:

- `PATH`: executable resolution.
- `HOME`/`USERPROFILE`: vị trí config/cache.
- `TMPDIR`/`TEMP`: temporary files.
- `LANG`/`LC_ALL`: parsing, sorting và message locale.
- `TZ`: timestamp/date handling.
- `CI`: detection của non-interactive/CI behavior.
- App-specific variables: feature flags, config location, output mode.

Không cần ghi toàn bộ environment. Chỉ ghi **tên biến liên quan, trạng thái presence, value đã redact hoặc normalized value** theo policy.

### 8.2. Không ghi secret values vào review record

Một số biến có thể chứa tokens, passwords, proxy credentials, cloud keys hoặc internal endpoints. Bằng chứng tốt có thể ghi:

```text
APP_TOKEN: present (value redacted)
PROXY_URL: configured (credentials redacted)
PATH: required tool directories present; full path omitted by policy
LANG: C.UTF-8
TZ: UTC
```

Không dump `env`/`printenv`/PowerShell `Get-ChildItem Env:` toàn bộ vào ticket/CI artifact nếu environment có secrets.

### 8.3. Login shell, interactive shell và non-interactive shell

Startup files có thể đặt PATH, aliases, functions và variables. CI, cron, systemd, SSH remote command hoặc scheduler thường không đọc cùng bộ profile như terminal tương tác. Ghi rõ invocation mode và kiểm trong chính process của job.

### 8.4. Environment của parent và child

Một process thường kế thừa environment snapshot khi được tạo. Thay biến ở terminal khác không cập nhật process đã chạy. Nếu script tạo subprocess, evidence nên kiểm biến cần thiết trong child thật, không chỉ ở terminal developer.

### 8.5. PATH cache và aliases

Một interactive Bash có thể có command hashing, aliases hoặc functions. PowerShell có aliases/functions; CMD có AutoRun và PATH/PATHEXT. Review cần phân biệt **tên được shell resolve** với **executable path được job chạy**.

## 15. Filesystem, paths và permissions là điều kiện hỗ trợ

Một script có thể hoạt động trên local ext4 nhưng gặp vấn đề ở SMB share, NFS, NTFS, case-insensitive volume hoặc path chứa Unicode.

### 9.1. Những path conditions cần ghi

- Absolute/relative paths và working directory.
- Paths có spaces, Unicode, quotes, wildcard hoặc ký tự đặc biệt.
- Filename bắt đầu bằng dấu `-`.
- Symlinks, junctions, reparse points và hardlinks nếu script dùng.
- UNC/network paths trên Windows.
- Case sensitivity/case preservation.
- Maximum path/component length nếu liên quan.
- Temporary directory và cùng filesystem khi rename.
- File locks, concurrent writers và atomic replacement expectations.

### 9.2. Quyền truy cập phải gắn với identity

Ghi account/service identity ở mức cần thiết (ví dụ `appworker`, CI service account), cùng quyền đọc input, execute script/dependencies, tạo temp file và ghi output. Không chỉ nói “đã chạy bằng admin” nếu production chạy user thường.

### 9.3. Read-only và writable directories

Nếu script chỉ cần đọc source và ghi output directory, support contract không nên yêu cầu quyền write toàn workspace. Test bằng user phù hợp và thư mục fixture; không dùng root/Admin làm đại diện cho mọi permission model.

### 9.4. Symlink và path traversal

Nếu input path đến từ user hoặc job parameter, test symlink, `..`, absolute path và race conditions theo threat model. Ghi rõ script từ chối hay chấp nhận. Không khẳng định đã an toàn chỉ vì một lần test `-f`.

### 9.5. Temp file và rename

Nếu script staging output rồi rename, ghi điều kiện filesystem: temp có nằm cùng filesystem với destination không, overwrite behavior có được kiểm không, nhiều writer có thể xung đột không. Atomic rename và crash durability là hai đảm bảo khác nhau.

## 16. Encoding, locale và timezone

### 10.1. Encoding input/output

Ghi rõ:

- Input encoding được chấp nhận: UTF-8, UTF-8 BOM, UTF-16 hay encoding cụ thể khác.
- Output encoding và BOM policy.
- Line endings: LF, CRLF hoặc chấp nhận cả hai.
- Unicode normalization/case folding nếu ảnh hưởng so sánh.
- NUL và control characters được phép hay từ chối.
- Cách đọc/ghi PowerShell 5.1 và 7+ nếu cả hai được hỗ trợ.

### 10.2. Locale ảnh hưởng kết quả

`sort` có thể sắp xếp khác theo locale; date/number parsing có thể hiểu dấu phẩy/chấm khác. Nếu yêu cầu deterministic machine output, ghi locale và cách script đặt locale (ví dụ `LC_ALL=C` trong scope phù hợp). Không dùng locale của developer làm giả định ngầm.

### 10.3. Timezone và clock

Script tạo timestamp, tính ngày hết hạn hoặc đặt tên file theo ngày cần ghi timezone. CI runner và laptop có thể khác timezone; DST/time drift cũng có thể ảnh hưởng test. Dùng UTC nếu hợp đồng yêu cầu và ghi clock source/precision khi cần.

### 10.4. Terminal encoding không đồng nghĩa file encoding

Terminal có thể hiển thị sai nhưng bytes file vẫn đúng; ngược lại terminal hiển thị đúng không chứng minh output file đúng encoding. Evidence nên kiểm file bytes hoặc decode strict theo contract.

## 17. Network, proxy và remote execution

Ghi network dependencies khi script gọi APIs, package registries, SSH hosts, SMB/NFS shares hoặc proxy.

| Điều kiện | Bằng chứng phù hợp |
| --- | --- |
| DNS resolution | Hostname category + lookup result, không cần dump nội bộ nếu nhạy cảm |
| TLS/certificate | Handshake/validation result, trust store context |
| Proxy | Configured/present, credential redacted |
| SSH | Client/server version, auth method category, remote OS/shell |
| Network share | Protocol, mount type, permissions và failure behavior |
| Offline mode | Test trong network-restricted runner |
| Retry | Attempts, backoff, deadline và idempotency evidence |

### 11.1. Local success không chứng minh remote success

Nếu script dùng `ssh host command`, ghi cả local client và remote environment. Một tool có mặt trên local host không có nghĩa remote host có cùng version hoặc PATH.

### 11.2. Không lưu private keys/tokens vào artifact

Ghi “authentication succeeded using managed key identity” hoặc loại credential đã dùng theo policy, không đính kèm private key, access token hay full connection string.

### 11.3. Network failure phải được phân loại

DNS, timeout, TLS validation, authentication, authorization và remote command exit là failure categories khác nhau. Test evidence nên phân biệt để quyết định retry hay dừng.

## 18. Test evidence: bằng chứng nào cần có?

Một review record tốt gắn từng tuyên bố với bằng chứng tương ứng.

| Tuyên bố | Evidence tối thiểu |
| --- | --- |
| Script khởi chạy trên shell X | Interpreter path/version + exact invocation |
| Dependency Y sẵn có | Resolved path/version hoặc feature probe |
| Input hợp lệ được xử lý đúng | Fixture ID + expected/actual result |
| Lỗi được propagate | Child exit + wrapper exit + assertion |
| Stdout/stderr đúng | Captured streams đã redact |
| Output đúng | Artifact path/ID + size/hash/schema |
| Không tạo side effect khi fail | Before/after state assertions |
| Chạy được trong CI | Workflow/job/run ID + runner/image identity |
| Portable qua OS | Test record riêng cho từng OS/shell target |
| Performance đạt ngưỡng | Input size, duration, resource measurement và threshold |

### 12.1. Evidence phải trả lời “ai, cái gì, ở đâu, khi nào”

Thông tin hữu ích thường gồm:

- Test ID/name và mục đích.
- Commit/revision của script và test suite.
- Ngày/giờ chạy, timezone.
- Runner/host/container identity ở mức không nhạy cảm.
- OS, architecture, shell và version.
- Dependencies và version/feature.
- Exact command invocation (đã redact arguments nhạy cảm).
- Fixture/input ID và checksum nếu phù hợp.
- Exit status, assertion result, diagnostics.
- Output artifact ID/path, size, checksum/schema.
- Người hoặc hệ thống thực hiện, link/run ID đến nguồn evidence.
- Known limitations và trạng thái chưa test.

### 12.2. Bằng chứng phải có nguồn

Không tự tạo run ID, version, checksum hay log minh họa rồi ghi như dữ liệu thực. Nếu tài liệu đang dạy cách ghi evidence, đánh dấu dữ liệu là **example/mock**. Trong review thực, link đến CI run, artifact hoặc test report có thể truy cập.

### 12.3. Bằng chứng cần đủ để tái hiện

Một lệnh `bash script.sh` không đủ nếu thiếu cwd, arguments, environment variables, shell version và fixture. Ghi invocation đã chuẩn hóa, ví dụ:

```text
Working directory: <workspace>/tests
Interpreter: /usr/bin/bash (version captured in environment record)
Invocation: bash ./run-check.sh fixtures/orders.tsv artifacts/report.tsv
Mode: non-interactive CI process
Input fixture: orders-good.tsv (fixture revision recorded)
Expected: exit 0; report matches expected TSV
```

Placeholder trong ví dụ phải được thay bằng dữ liệu thật khi ghi report.

### 12.4. Evidence là một tập hợp, không phải screenshot đơn lẻ

Screenshot terminal có thể hữu ích để minh họa, nhưng không thay exact exit code, machine-readable test report, artifact hash hoặc CI run record. Nếu screenshot chứa path nội bộ/secrets, phải redact trước khi chia sẻ.

## 19. Tạo review record có cấu trúc

Một bản review record có thể theo mẫu:

```text
SCRIPT REVIEW RECORD

Script:
Revision:
Review date/time (UTC):
Reviewer / CI run:

Support contract:
- OS / architecture:
- Shell / version:
- Runtime:
- Dependencies:
- Launch mode:
- Identity / permissions:
- PATH / environment assumptions:
- Encoding / locale / timezone:
- Filesystem / network:
- Input / size / concurrency limits:

Test evidence:
- Test matrix reference:
- Test IDs executed:
- Passed:
- Failed:
- Blocked:
- Not run / skipped:
- Expected vs actual exit codes:
- stdout/stderr evidence:
- Output artifact references:
- Side-effect / cleanup assertions:

Conclusion:
- Supported environments:
- Tested environments:
- Unsupported / not tested:
- Known limitations:
- Risks accepted / waiver:
- Follow-up owner and due date:
```

### 19.1. Tách dữ kiện khỏi nhận định

- Dữ kiện: “Bash 5.2.26, exit 0, 12/12 assertions pass.”
- Nhận định: “Script phù hợp cho pinned Linux runner trong support contract.”
- Giới hạn: “Chưa test trên BusyBox ash và macOS default Bash.”

Không viết nhận định như thể nó là log máy. Reviewer cần phân biệt điều gì quan sát được và điều gì suy ra từ quan sát.

### 19.2. Ghi link đến evidence nguồn

Dùng CI run URL, artifact ID, immutable test report hoặc commit reference. Nếu link nội bộ không thể chia sẻ cho mọi người, ghi reference ID và owner có quyền truy cập. Không chỉ lưu screenshot cắt rời khỏi revision/run.

### 19.3. Ghi reviewer decision

Nếu script cần waiver cho một môi trường chưa test, ghi người có thẩm quyền, lý do, phạm vi, ngày hết hạn và điều kiện đóng waiver. Author không tự gán `WAIVED` chỉ để hoàn tất review.

## 20. Ví dụ một review record đã điền (dữ liệu giả)

```text
SCRIPT REVIEW RECORD — EXAMPLE ONLY

Script: scripts/filter-orders.sh
Revision: <example-commit>
Review run: <example-ci-run-id>
Date: <example-UTC-timestamp>

Support contract:
- OS: pinned Linux x86-64 CI image
- Shell: Bash 5.x (exact version captured in CI artifact)
- Utilities: GNU awk/coreutils from pinned image
- Mode: non-interactive
- Permissions: read fixture; write isolated artifact directory
- Input: UTF-8 without BOM, LF, tab-delimited schema
- Locale: LC_ALL=C for deterministic sort
- Limits: fixture dataset only; production scale not claimed

Evidence:
- T01 success: PASS, expected report matches actual
- T02 no-match: PASS, header-only output
- T03 invalid header: PASS, expected nonzero, previous output preserved
- T04 invalid row: PASS, no partial publish
- T05 missing utility: PASS, child-scoped PATH, no global PATH mutation
- T06 sort failure: PASS, private stub, output unchanged
- Output: <artifact-reference>, checksum <recorded-checksum>
- Harness: PASS

Conclusion:
- Supported: pinned Linux/Bash environment described above
- Tested: only the exact environment/run recorded here
- Not tested: macOS, Windows CMD, BusyBox ash, network filesystem
- Limitations: concurrency and crash durability require separate review
- Follow-up: add ARM64 runner before claiming ARM64 support

This record is illustrative. None of its run IDs, hashes, versions or results are claims about a real repository run.
```

### 20.1. Không sao chép kết luận mẫu vào review thực

Nếu bạn chỉ chạy một smoke test, không được giữ các dòng “T01–T06 PASS”. Thay bằng chính kết quả đã quan sát; bỏ test chưa chạy khỏi pass count và liệt kê ở `Not run`.

## 21. Review khi support matrix thay đổi

Support contract có vòng đời; một thay đổi nhỏ ở dependencies có thể làm evidence cũ hết hiệu lực.

### 21.1. Khi nâng minimum shell version

Nếu script thêm syntax Bash 5.1, các môi trường Bash 3.2 hoặc 4.x có thể không còn được hỗ trợ. Cần:

1. Xác định feature mới và version đầu tiên hỗ trợ.
2. Cập nhật minimum version và installation/setup guidance.
3. Chạy test ở minimum version mới.
4. Thêm negative test hoặc clear version guard cho runtime thấp hơn.
5. Cập nhật support matrix, review record và release notes.

### 21.2. Khi đổi runner image hoặc dependency

Một CI image tag có thể trỏ đến package versions khác theo thời gian. Ghi digest/revision của image và dependency provenance; nếu thay đổi ảnh hưởng behavior, chạy lại các tests liên quan.

### 21.3. Khi thêm platform mới

Không copy một PASS từ Linux sang Windows/macOS. Bổ sung row riêng, test đúng shell/launcher/encoding/filesystem và ghi exclusions còn lại. Nếu chỉ support qua WSL, nói rõ WSL/Linux userland là điều kiện, không gọi là native Windows CMD support.

### 21.4. Khi đổi test suite

Nếu assertion bị xóa, renamed hoặc đổi expected behavior, số pass không thể so trực tiếp với run cũ. Gắn version/revision của test suite trong evidence record.

### 21.5. Khi có security patch hoặc OS update

Một update có thể đổi permission policy, TLS defaults, script execution policy hoặc command behavior. Xác định test subset cần chạy lại dựa trên dependency/risk map, không tuyên bố evidence cũ còn nguyên giá trị vô thời hạn.

## 22. Bằng chứng về portability và tính tương thích

### 22.1. Kiểm đúng implementation

GNU `sed`, BSD `sed`, BusyBox `sed` và PowerShell cmdlets không phải cùng một implementation. Nếu script phụ thuộc option, ghi implementation/version và test feature.

### 22.2. Kiểm shell syntax bằng shell target

`bash -n script.sh` kiểm grammar Bash; nó không chứng minh script chạy trong `dash` hoặc PowerShell. Nếu contract POSIX `sh`, kiểm với shells target; nếu contract Bash, gọi Bash explicit trong CI.

### 22.3. Kiểm path và quoting đa nền tảng

Test spaces, Unicode, slash/backslash, UNC paths, drive letters, leading dash, wildcard, empty argument và quotes theo đúng OS/parser. Ghi fixture và exact argv assertion, không chỉ nhìn command line.

### 22.4. Kiểm streams và newline

Windows console, PowerShell redirection và POSIX file descriptors có behavior khác. Ghi output file encoding/newlines, stdout/stderr contract và test parser ở consumer.

### 22.5. Không tuyên bố portability chỉ từ một container

Container có thể chạy Linux userland trên host Windows/macOS. Test container không chứng minh script native trên host OS. Ghi container image, runtime engine, host nếu ảnh hưởng mount/path/network và môi trường bên trong container.

## 23. Security và privacy khi lưu evidence

### 23.1. Evidence không được trở thành secret dump

Không đính kèm:

- Toàn bộ environment khi có credentials.
- Private keys, access tokens, session cookies.
- Raw command arguments chứa password.
- Process environment dump của service không thuộc quyền review.
- Input/output chứa customer data không được phép.
- Logs có internal hostnames/IP nếu policy cấm chia sẻ.

### 23.2. Redaction phải giữ giá trị chẩn đoán

Thay secret bằng `<redacted>` nhưng giữ tên biến và trạng thái presence. Đối với path, có thể thay root nhạy cảm bằng placeholder nhưng giữ cấu trúc tương đối cần để hiểu lỗi. Đừng redact luôn exit code, test ID hoặc version — đó là dữ kiện cốt lõi.

### 23.3. Evidence có thể chứa code độc hại

Log/script artifact từ untrusted branch có thể chứa terminal escape sequences, HTML/Markdown injection hoặc filenames độc hại. Render trong viewer an toàn, không tự chạy artifact để “xem thử”. Escape nội dung khi đưa vào review UI.

### 23.4. Không yêu cầu quyền cao để làm bằng chứng đẹp

Nếu test permission bị từ chối, ghi identity và permission failure. Không chạy toàn suite bằng root/Admin chỉ để biến test thành PASS; làm vậy có thể che bug quyền và thay đổi threat model.

### 23.5. Retention và integrity

Giữ evidence theo retention policy, giới hạn access và dùng immutable artifact/checksum khi cần integrity. Hash chứng minh file không đổi so với digest được ghi, nhưng không tự chứng minh nội dung file là đúng hoặc được tạo từ code tin cậy.

## 24. Những sai lầm review thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “Works on my machine” | Môi trường cá nhân không phải support contract | Ghi OS/shell/deps và CI evidence |
| “Tested on Linux” | Không nêu distro/image/shell/version | Ghi runner identity và toolchain |
| “Windows supported” nhưng chỉ chạy WSL | WSL không phải native CMD/PowerShell test | Nêu WSL riêng |
| Chỉ ghi `PASS` | Không biết test ID/assertions | Link report và run ID |
| Chỉ lưu screenshot | Thiếu machine-readable status/artifact | Lưu logs/report/run ID |
| Ghi toàn bộ `env` | Có thể lộ credentials | Allowlist và redact |
| Ghi version nhưng không path | Có thể đo nhầm binary | Record resolved executable |
| Không ghi cwd | Relative paths không tái hiện | Ghi workspace-relative cwd |
| Gộp stdout/stderr | Diagnostics có thể làm hỏng data parsing | Capture riêng |
| Chỉ kiểm exit 0 | Output có thể sai | Kiểm schema/content/side effects |
| Gộp skip vào pass | Thổi phồng coverage | Tách trạng thái |
| Không lưu lần flaky | Che instability | Ghi retry/history |
| Dùng `latest` không ghi digest | Môi trường trôi theo thời gian | Pin hoặc record digest |
| Test bằng root | Che permission bug | Test bằng identity thực |
| Không cập nhật evidence sau code change | Kết quả cũ không đại diện revision mới | Gắn commit/test suite version |

## 25. Playbook ghi nhận hỗ trợ và bằng chứng trong tám bước

**Bước 1 — Chốt đối tượng review.** Ghi script path/revision, mục đích, người dùng, launcher và process đích.

**Bước 2 — Viết support contract.** Liệt kê OS/architecture, shell/version, dependencies/features, permissions, filesystem, encoding/locale/timezone, network và limits.

**Bước 3 — Xây matrix.** Mỗi environment có ID, test scope, runner identity và status riêng. Chỉ đưa vào support claim những điều kiện đã được quyết định.

**Bước 4 — Chuẩn bị fixtures và expected outputs.** Dữ liệu giả, checksum/revision, negative cases và preconditions rõ ràng.

**Bước 5 — Chạy test theo đúng launcher.** Non-interactive/interactive, login/profile, CI/service/SSH/container theo contract. Ghi command và cwd.

**Bước 6 — Thu evidence.** Versions, resolved tool paths, status từng process/stage, stdout/stderr đã redact, artifacts, checksums và hậu điều kiện.

**Bước 7 — Đánh giá khoảng trống.** Tách PASS/FAIL/BLOCKED/NOT_RUN/SKIP/FLAKY. Không suy rộng một test sang OS/shell khác.

**Bước 8 — Kết luận và theo dõi.** Ghi supported/tested/not-tested/unsupported, limitations, waiver owner, follow-up và thời điểm review lại.

## 26. Bảng ánh xạ tuyên bố → bằng chứng → mức kết luận

| Tuyên bố muốn đưa ra | Bằng chứng cần có | Mức kết luận hợp lệ |
| --- | --- | --- |
| Script chạy trên Bash 5.1 | Test run với Bash 5.1 và expected assertions | Tested trên môi trường cụ thể |
| Script hỗ trợ Bash >=5.1 | Feature analysis + minimum-version test + matrix | Supported trong range được nêu |
| Script chạy trên Windows | Test native Windows launcher/shell được nêu | Chỉ kết luận cho shell đã test |
| Script portable POSIX | Syntax/behavior test trên shell implementations target | Portable trong phạm vi matrix |
| Không lộ secrets trong logs | Review logging + secret fixtures/scanning theo policy | Evidence cho paths/logs đã kiểm |
| Không publish partial output | Failure injection + before/after artifact assertion | Đã kiểm trong scenarios cụ thể |
| Performance dưới 10 giây | Dataset size, runner identity, repeated measurements | Chỉ trong input/resource conditions ghi rõ |
| Chịu được hai writers | Concurrency test, locking/publication evidence | Không kết luận từ single-run rename |
| Cleanup đúng sau cancel | Timeout/cancel test, process/resource observation | Chỉ trong cancellation scenarios đã chạy |

### 26.1. Dùng từ chính xác trong kết luận

- **Tested:** Có test evidence cho environment/revision cụ thể.
- **Supported:** Project cam kết support trong contract; cần có rationale và test strategy.
- **Verified:** Chỉ dùng khi nêu rõ assertion/property đã xác minh.
- **Compatible:** Có thể hoạt động, nhưng cần nói compatibility scope và evidence.
- **Untested:** Chưa có test evidence.
- **Unsupported:** Bị loại khỏi contract.
- **Unknown:** Chưa đủ dữ liệu để phân loại.

## 27. Bài thực hành: viết review record cho script giả định

Bạn được giao review `backup.sh`. Script dùng Bash, `tar`, `gzip` và ghi archive vào output directory. Người viết nói “đã chạy trên Linux và macOS”, nhưng chỉ gửi một screenshot terminal không có version hoặc exit code.

### 27.1. Việc cần làm

1. Viết câu hỏi cần hỏi author về OS release, shell/version, GNU/BSD utilities, launch method, permissions và filesystem.
2. Xây matrix gồm Linux pinned image, macOS target và một môi trường chưa hỗ trợ như Windows CMD trực tiếp.
3. Định nghĩa success/negative tests: input hợp lệ, input missing, permission denied, disk full giả lập, tool missing, interrupted process.
4. Chỉ rõ evidence cần capture: command/cwd, shell version, `tar`/`gzip` path/version, exit code, stderr, archive checksum/listing và cleanup.
5. Viết support conclusion với các trạng thái Tested/Not tested/Unsupported, không suy rộng screenshot.

### 27.2. Đáp án tham khảo

```text
Review conclusion (example structure):
- Linux pinned image: Tested only if a CI run and artifact are linked.
- macOS: Claimed by author, but NOT VERIFIED until a reproducible run
  records macOS release, shell, BSD/GNU tool variants and archive checks.
- Windows CMD: Unsupported if backup.sh requires Bash and no Bash runtime
  is part of the contract.
- Evidence gap: screenshot alone lacks exit status, tool versions,
  exact command, fixture identity and archive integrity verification.
- Next action: add CI matrix rows and attach machine-readable test report.
```

Đáp án là cách diễn đạt. Kết quả thực tế phải thay bằng evidence đã thu; không đánh dấu macOS Tested chỉ vì author nói đã chạy.

### 27.3. Vì sao screenshot không đủ?

Screenshot có thể cho thấy một terminal output, nhưng không xác nhận file archive còn đọc được, checksum, shell version, exact command, input fixture hay failure behavior. Yêu cầu thêm CI run/test report và artifact có thể kiểm tra.

## 28. Bài tập có đáp án

### Bài A — Một lần chạy local có chứng minh support không?

**Đáp án:** Không. Nó chỉ chứng minh một lần chạy trong môi trường quan sát. Cần support contract và test evidence cho các điều kiện được cam kết.

### Bài B — “Tested on Linux” thiếu dữ liệu gì?

**Đáp án:** Distro/release hoặc image digest, architecture, shell/version, dependencies, launcher, test IDs và artifact/run reference.

### Bài C — Supported và Tested khác nhau thế nào?

**Đáp án:** Supported là phạm vi cam kết; Tested là môi trường cụ thể đã có test evidence. Một môi trường có thể được support nhưng chưa có lần test của revision hiện tại, và phải ghi khoảng trống đó.

### Bài D — Một matrix row bị skip có được tính PASS?

**Đáp án:** Không. Ghi SKIP_APPROVED hoặc NOT_RUN cùng lý do và owner.

### Bài E — Vì sao phải ghi minimum shell version?

**Đáp án:** Script có thể dùng syntax, builtins hoặc options chỉ xuất hiện ở version mới hơn. Người dùng cần biết ngưỡng tối thiểu.

### Bài F — Script có đuôi .sh có đảm bảo POSIX không?

**Đáp án:** Không. Phải kiểm syntax/features và chạy trên shell implementations được cam kết.

### Bài G — Vì sao ghi resolved executable path?

**Đáp án:** Nhiều binary cùng tên có thể nằm trên PATH. Version từ binary khác không chứng minh process thật dùng cùng executable.

### Bài H — command -v pass có chứng minh tool chạy được không?

**Đáp án:** Không. Còn quyền, loader, architecture, runtime dependencies và feature support.

### Bài I — Vì sao ghi working directory?

**Đáp án:** Relative paths và file lookup phụ thuộc cwd. Không có cwd thì command khó tái hiện.

### Bài J — Có nên đính kèm toàn bộ environment vào CI artifact?

**Đáp án:** Không khi có khả năng chứa tokens/passwords. Dùng allowlist và redaction.

### Bài K — Khi test environment variable, đo ở đâu?

**Đáp án:** Trong đúng process/child/launcher mà script phụ thuộc, không chỉ interactive terminal.

### Bài L — Locale có thể ảnh hưởng sort không?

**Đáp án:** Có. Ghi LANG/LC_ALL hoặc locale policy; dùng locale deterministic nếu contract yêu cầu.

### Bài M — Terminal hiển thị đúng có chứng minh file encoding đúng không?

**Đáp án:** Không. Kiểm file bytes hoặc decode strict theo contract.

### Bài N — Test trên WSL có chứng minh native Windows CMD support không?

**Đáp án:** Không. WSL dùng Linux userland; ghi WSL là môi trường riêng.

### Bài O — PowerShell 5.1 và 7+ có thể gộp một matrix row không?

**Đáp án:** Chỉ khi contract và evidence xác nhận behavior liên quan tương đương; nếu khác native argv/encoding/cmdlets, tách hàng.

### Bài P — Screenshot có thay được exit code không?

**Đáp án:** Không. Ghi numeric status từ process/test harness và link machine-readable report.

### Bài Q — Test exit 0 nhưng output sai schema có được PASS?

**Đáp án:** Không. Exit status chỉ là một assertion; cần validate artifact/schema/semantics.

### Bài R — Khi nào ghi BLOCKED?

**Đáp án:** Khi test chưa thể chạy do prerequisite ngoài harness, ví dụ runner unavailable; ghi owner/next action và không tính PASS.

### Bài S — Một test flaky đã pass lần cuối có ghi PASS?

**Đáp án:** Ghi flaky/retry history theo policy; không xóa các lần fail để tạo ấn tượng ổn định.

### Bài T — Commit mới có kế thừa CI PASS của commit trước?

**Đáp án:** Không tự động. Evidence phải gắn revision; code/test/dependency changes có thể làm kết quả cũ mất hiệu lực.

### Bài U — Hash artifact chứng minh gì?

**Đáp án:** Giúp xác nhận bytes giống digest đã ghi; không chứng minh nội dung đúng hoặc nguồn tạo đáng tin.

### Bài V — Vì sao ghi test suite revision?

**Đáp án:** Assertions và fixtures có thể thay đổi; không biết version test thì pass count không thể so chính xác.

### Bài W — Bash pipefail có thể ghi vào support contract không?

**Đáp án:** Có, nếu script yêu cầu shell hỗ trợ option đó; phải nêu interpreter và kiểm ở minimum version.

### Bài X — PowerShell $? có thay LASTEXITCODE không?

**Đáp án:** Không. Một bên là Boolean PowerShell success indicator, bên kia là numeric exit của native executable.

### Bài Y — CMD if errorlevel 1 có nghĩa chính xác exit 1?

**Đáp án:** Không; thường là status từ 1 trở lên. Ghi rõ logic capture/compare trong batch.

### Bài Z — Có thể kết luận “no secrets leaked” từ screenshot không thấy token?

**Đáp án:** Không. Cần review logs/artifacts và test redaction phù hợp; screenshot là evidence hạn chế.

### Bài AA — Vì sao ghi runner image digest?

**Đáp án:** Tag có thể thay đổi; digest giúp nhận diện image cụ thể đã tạo test result.

### Bài AB — Khi nào cần test network filesystem?

**Đáp án:** Khi support contract cho phép dùng nó hoặc script phụ thuộc locking/rename/permissions trên loại filesystem đó.

### Bài AC — Script timeout nhưng cleanup thành công, có thể ghi PASS?

**Đáp án:** Chỉ nếu timeout là expected scenario và assertions xác nhận process đã dừng, cleanup đúng, không có side effects. Nếu timeout xảy ra trong success case thì FAIL.

### Bài AD — Test bằng root có chứng minh service permissions đúng?

**Đáp án:** Không. Test dưới identity thực hoặc một identity đại diện có quyền tương đương.

### Bài AE — Chưa có ARM64 runner, ghi support ARM64 thế nào?

**Đáp án:** Ghi NOT_TESTED/UNKNOWN nếu chưa đủ căn cứ. Không tuyên bố Tested; support claim cần rationale và test plan rõ.

### Bài AF — Dependency update nhỏ có cần test lại?

**Đáp án:** Đánh giá theo feature/risk map. Nếu đổi implementation hoặc option behavior, chạy lại tests liên quan và ghi hiệu lực evidence cũ.

### Bài AG — Khi nào waiver hợp lệ?

**Đáp án:** Có approver, rationale, scope, expiry và follow-up. Author không tự gắn WAIVED để bỏ test.

### Bài AH — Điều gì cần có để tái hiện một test?

**Đáp án:** Revision, runner, shell/version, dependencies, cwd, command/arguments, fixtures, environment allowlist, expected output và status.

### Bài AI — Vì sao ghi exact command nhưng redact secrets?

**Đáp án:** Cần tái hiện argv/launcher nhưng không phát tán credentials. Giữ cấu trúc, thay giá trị nhạy cảm bằng placeholder.

### Bài AJ — Khi nào được nói “portable”?

**Đáp án:** Khi phạm vi portability được định nghĩa và test trên implementations/platforms đại diện cho contract; không suy từ một môi trường.

## 29. Câu hỏi tự kiểm tra

1. **Support contract mô tả điều gì?** Các môi trường và điều kiện script cam kết hỗ trợ.
2. **Test evidence mô tả điều gì?** Lần kiểm thử cụ thể, môi trường, assertions và kết quả quan sát.
3. **Supported có đồng nghĩa Tested không?** Không.
4. **Tested có tự mở rộng support contract không?** Không.
5. **Vì sao tách Not tested khỏi Unsupported?** Một bên chưa có bằng chứng; bên kia bị loại khỏi phạm vi.
6. **Một test skip có được tính PASS không?** Không.
7. **Một test blocked có được coi fail không?** Không nhất thiết; cần ghi nguyên nhân/owner và không tính PASS.
8. **Những thông tin OS nào cần ghi?** Release/distro, architecture, image/host identity theo phạm vi.
9. **Những thông tin shell nào cần ghi?** Shell executable/path, edition/version và invocation mode.
10. **Vì sao ghi runtime/dependencies?** Chúng ảnh hưởng syntax, features và output.
11. **Vì sao ghi exact launch method?** Shebang, explicit interpreter và profile có thể chọn môi trường khác.
12. **Tại sao cần ghi working directory?** Relative paths phụ thuộc cwd.
13. **PATH ảnh hưởng điều gì?** Command resolution và executable được chọn.
14. **command -v có kiểm execution không?** Không.
15. **Vì sao ghi locale?** Sort, parsing và diagnostics có thể khác.
16. **Timezone ảnh hưởng loại script nào?** Script date/time/expiry/timestamp.
17. **File encoding cần được kiểm bằng gì?** Bytes hoặc strict decoding theo contract.
18. **Terminal hiển thị đúng có chứng minh file bytes đúng không?** Không.
19. **Vì sao test trên WSL không chứng minh native Windows support?** Runtime bên trong là Linux userland.
20. **PowerShell edition nào cần phân biệt?** Windows PowerShell 5.1 và PowerShell 7.x.
21. **CMD if errorlevel N thường so sánh thế nào?** Status lớn hơn hoặc bằng N.
22. **Bash PIPESTATUS cần đọc khi nào?** Ngay sau pipeline.
23. **Vì sao tách stdout/stderr?** Giữ machine data khỏi diagnostics.
24. **Exit 0 có chứng minh artifact đúng?** Không.
25. **Bằng chứng artifact cần gì?** Reference/path, size/hash/schema và expected/actual.
26. **Hash chứng minh nội dung đúng không?** Không; chỉ đối chiếu bytes với digest.
27. **CI evidence cần revision nào?** Commit/revision chính xác của code/test.
28. **Runner image tag có luôn immutable không?** Không; digest giúp pin identity.
29. **Vì sao ghi test suite version?** Test assertions và fixtures có thể thay đổi.
30. **Flaky test nên ghi thế nào?** Giữ retry history và status flaky.
31. **Waiver cần gì?** Approver, rationale, scope, expiry và follow-up.
32. **Có nên log toàn bộ environment?** Không; allowlist và redact.
33. **Vì sao ghi child process environment?** Parent/terminal có thể khác launcher thực tế.
34. **Test root có chứng minh service permissions?** Không.
35. **Network failure cần phân loại những gì?** DNS, timeout, TLS, auth, authorization và remote exit.
36. **Portability test cần so sánh gì?** Shell implementation, utilities, path/encoding/streams và semantics.
37. **Một screenshot có đủ evidence không?** Không.
38. **Test negative path phải kiểm gì ngoài exit code?** Output, cleanup, side effects và diagnostics.
39. **Khi nào ghi Not run?** Test chưa được thực hiện.
40. **Khi nào ghi Blocked?** Không thể chạy do prerequisite/owner dependency.
41. **Supported nhưng chưa tested có thể xảy ra không?** Có, nhưng phải ghi rõ khoảng trống và rationale.
42. **Một code change nhỏ có tự giữ evidence cũ không?** Không; đánh giá ảnh hưởng và rerun tests cần thiết.
43. **Vì sao ghi dependency path?** Nhiều executable cùng tên có thể được chọn.
44. **Tại sao test interactive và CI riêng?** Profile/TTY/environment có thể khác.
45. **Bằng chứng performance cần những gì?** Input size, runner, duration, resource và threshold.
46. **Vì sao test concurrency riêng?** Single-run rename không chứng minh multi-writer safety.
47. **Lưu logs bao lâu?** Theo retention policy và access classification.
48. **Redaction tốt cần giữ gì?** Error IDs, test IDs, status, version và cấu trúc chẩn đoán.
49. **Tại sao không gộp skip vào pass count?** Làm sai coverage và support claim.
50. **Kết luận review tốt cần ba phần gì?** Supported/tested scope, evidence và limitations/follow-up.

## 30. Checklist review điều kiện hỗ trợ và bằng chứng kiểm thử

### 30.1. Support contract

- [ ] Đã ghi mục đích và nhóm người dùng của script?
- [ ] Đã xác định OS/release và architecture được hỗ trợ?
- [ ] Đã xác định shell/interpreter và minimum version?
- [ ] Đã nêu runtime và dependencies bắt buộc/tùy chọn?
- [ ] Đã ghi implementation/version hoặc feature assumptions?
- [ ] Đã xác định launch method và shebang?
- [ ] Đã phân biệt interactive/non-interactive, login/non-login?
- [ ] Đã xác định identity và permissions cần có?
- [ ] Đã ghi PATH và environment assumptions theo allowlist?
- [ ] Đã xác định filesystem/path/symlink/network mount assumptions?
- [ ] Đã nêu encoding, BOM, line endings và locale?
- [ ] Đã nêu timezone/network/proxy assumptions nếu liên quan?
- [ ] Đã đặt giới hạn input size, runtime, disk, memory và concurrency?
- [ ] Đã liệt kê unsupported/excluded environments?
- [ ] Không dùng từ “portable” hoặc “Windows/Linux supported” quá rộng?

### 30.2. Test matrix và coverage

- [ ] Mỗi environment có ID và mô tả runner?
- [ ] Đã test minimum supported shell/runtime version?
- [ ] Đã test pinned production/CI image?
- [ ] Đã test implementation utility khác nếu nằm trong support scope?
- [ ] Đã test interactive và non-interactive khi behavior khác?
- [ ] Đã có smoke, positive, negative và boundary tests?
- [ ] Đã có integration test cho child process/filesystem/network khi cần?
- [ ] Đã có portability/security/recovery tests theo rủi ro?
- [ ] Mỗi test có Given/When/Then và oracle rõ?
- [ ] Đã ghi status PASS/FAIL/BLOCKED/NOT_RUN/SKIP_APPROVED/FLAKY?
- [ ] Không tính skip/blocked/not-run thành PASS?
- [ ] Đã giữ lịch sử flaky/retry thay vì xóa lần fail?
- [ ] Đã ghi lý do chọn equivalence classes trong matrix?
- [ ] Đã xác định khoảng trống coverage còn lại?

### 30.3. Evidence và khả năng tái hiện

- [ ] Evidence gắn với script commit/revision?
- [ ] Evidence gắn với test suite/fixture revision?
- [ ] Đã ghi date/time và timezone?
- [ ] Đã ghi OS, architecture, shell path/version?
- [ ] Đã ghi dependency path/version/feature probe?
- [ ] Đã ghi exact invocation và working directory?
- [ ] Đã ghi arguments đã redact nhưng vẫn giữ cấu trúc?
- [ ] Đã ghi environment allowlist, không dump toàn bộ env?
- [ ] Đã ghi exit code của từng command/stage quan trọng?
- [ ] Đã ghi exit code của wrapper/test harness?
- [ ] Đã capture stdout/stderr đúng contract?
- [ ] Đã lưu artifact reference, size/hash/schema khi cần?
- [ ] Đã ghi before/after side-effect assertions?
- [ ] Đã có CI run ID/link hoặc report nguồn có thể truy cập?
- [ ] Đã phân biệt dữ kiện quan sát với nhận định của reviewer?
- [ ] Placeholder/example values đã được thay bằng evidence thực khi review?

### 30.4. Security và privacy

- [ ] Không có token/password/private key trong log/artifact?
- [ ] Đã redact internal paths/hostnames theo policy?
- [ ] Redaction vẫn giữ test ID, error ID, version và status?
- [ ] Không dump process environment hoặc raw customer data?
- [ ] Không chạy test bằng root/Admin chỉ để làm pass permission check?
- [ ] Không chạy artifact/code từ untrusted branch để “xem thử”?
- [ ] Artifact retention và access control đã rõ?
- [ ] Hash/checksum được hiểu đúng là integrity check, không phải correctness proof?
- [ ] Không đưa terminal escape/HTML injection chưa escape vào review UI?

### 30.5. Kết luận và follow-up

- [ ] Đã tách supported, tested, not tested và unsupported?
- [ ] Mỗi PASS có scope cụ thể?
- [ ] Mỗi FAIL có test ID, expected/actual và impact?
- [ ] Mỗi BLOCKED có owner và next action?
- [ ] Mỗi waiver có approver, rationale, scope và expiry?
- [ ] Đã nêu known limitations và residual risks?
- [ ] Đã chỉ rõ test cần chạy lại khi dependency/runner/code thay đổi?
- [ ] Đã có follow-up owner và due date?
- [ ] Đã xác nhận conclusion không vượt quá evidence hiện có?

**Ghi nhớ:** Review script không dừng ở câu “chạy được trên máy tôi”. Cần một **support contract có thể đọc được**, một **test matrix phản ánh môi trường thật**, và một **evidence record gắn với revision/test run cụ thể**. Ghi rõ shell, version, executable path, dependencies, PATH, permissions, filesystem, encoding, locale, timezone và launcher; thu exit status, streams, artifacts, side effects và CI references; redact secrets; phân biệt PASS với skip, blocked, flaky và waiver. Kết luận chỉ nên rộng bằng phạm vi đã cam kết và những gì bằng chứng thực sự xác nhận. Khi chưa test một môi trường, hãy ghi chưa test; khi không hỗ trợ, hãy ghi ngoài phạm vi; khi có lỗi, giữ nguyên bằng chứng để người khác tái hiện và sửa.
