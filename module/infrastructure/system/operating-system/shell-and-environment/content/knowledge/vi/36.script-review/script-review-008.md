# Kiểm tra bí mật, đặc quyền và nguồn cấu hình

Một script backup có thể cho kết quả đúng trong terminal nhưng vẫn không đạt yêu cầu review: nó bật `set -x` khiến token xuất hiện trong log; lấy tên executable từ `PATH` do một thư mục workspace chưa tin cậy kiểm soát; `source` tệp `.env` do người gửi pull request chỉnh sửa; và cuối cùng dùng `sudo -E` để chạy toàn bộ logic với quyền root. Đầu ra backup thành công **không chứng minh cách xử lý bí mật, quyền hạn và cấu hình là an toàn**.

Bài **Đánh giá script** thuộc module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**: áp dụng hiểu biết về shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát, quản lý tiến trình, PATH và sự khác biệt Bash–PowerShell để thực hiện một cuộc review có bằng chứng. Mục tiêu không phải gắn nhãn mọi script dùng environment là nguy hiểm, cũng không phải cấm tất cả thao tác đặc quyền. Mục tiêu là **biết bí mật có thể đi qua những biên nào, quyền nào thực sự cần thiết và dữ liệu cấu hình nào được phép ảnh hưởng quyết định nhạy cảm**.

Tài liệu hướng dẫn cách dựng mô hình tin cậy, đọc mã, phát hiện lỗi, phân loại mức độ, đề xuất bản sửa nhỏ nhất, kiểm tra hồi quy và báo cáo rủi ro còn lại. Các ví dụ về mã chưa an toàn được dán nhãn **KHÔNG CHẠY**; không có credential thật, không thao tác tài khoản, không sửa dịch vụ sản xuất.

> **Nguyên tắc thực hành:** chỉ xem dữ liệu và script thuộc phạm vi bạn được phép review. Không dump toàn bộ `env`, shell history, process arguments, CI logs hay kho secrets vào tài liệu. Nếu nghi một credential đã bị lộ, thực hiện quy trình sự cố/thu hồi/xoay credential được tổ chức phê duyệt; không tái sử dụng credential để "kiểm tra thử". Mọi ví dụ mã hóa dữ liệu trong bài chỉ là fixtures giả.

## 1. Ba câu hỏi bắt buộc trước khi duyệt script

Một reviewer nên trả lời đồng thời:

1. **Bí mật:** secret đi vào script theo kênh nào, có xuất hiện ở argv, environment, stdout/stderr, log, file tạm, artifact, process con hoặc crash dump không?
2. **Đặc quyền:** process chạy dưới tài khoản/token nào, có quyền root/admin không, quyền đó được nâng ở dòng nào, được giữ trong bao lâu và child nào được thừa kế?
3. **Nguồn cấu hình:** file, environment, command line, profile, CI variable hay remote secret provider nào quyết định đường chạy; ai có thể thay từng nguồn, và nguồn đó có được phép bật chế độ nhạy cảm không?

Ba trục không độc lập. **Một biến môi trường do nguồn không tin cậy đặt có thể đổi executable được chạy với quyền cao; một process privileged có thể truyền secret cho child do attacker kiểm soát.**

### 1.1. Review không chỉ kiểm tra syntax

`bash -n` có thể xác minh một phần cú pháp Bash; một script vẫn có thể chứa `eval "$input"` hoặc `set -x` trước khi gọi API. Tương tự, PowerShell parser hoặc PSScriptAnalyzer có thể phát hiện một số pattern, nhưng không chứng minh nguồn config có đáng tin hay tài khoản CI có cấp quyền quá rộng.

### 1.2. Outcome cần được ghi rõ

Review tốt kết thúc bằng **bằng chứng cụ thể**, ví dụ: “biến `DEPLOY_TOKEN` được cấp ở bước build PR và helper nhận toàn bộ environment dù không cần token”, thay vì “script không an toàn” chung chung.

## 2. Xác định phạm vi tin cậy trước khi đọc từng lệnh

```mermaid
flowchart TD
    A["Repo / PR / user input / .env"] -->|"có thể không tin cậy"| B["Parser và hợp đồng cấu hình"]
    C["CI runner / scheduler"] -->|"cấp user, PATH, environment"| B
    D["Secret manager"] -->|"truy cập được cấp quyền"| E["Process cần secret"]
    B --> F["Command selection / path resolution"]
    F --> G["Child process / native tool"]
    E --> G
    G --> H["stdout, stderr, logs, artifacts, network"]
    I["sudo / UAC / service account"] -->|"thay quyền"| G
```

**Trust boundary** là chỗ dữ liệu hoặc quyền từ một miền tin cậy chuyển sang miền khác, ví dụ:

- User nhập `OUTPUT_DIR` rồi script privileged ghi vào đường dẫn đó.
- Pull request sửa config YAML được CI đọc trong job có secret deploy.
- Một shell noninteractive nạp `BASH_ENV` từ workspace không tin cậy.
- `sudo` làm executable chạy dưới user khác.
- `ssh` biến command string local thành lệnh do remote shell phân tích.
- Build step gọi tool qua `PATH` có directory repo đứng đầu.

Khi review, đánh dấu **nguồn**, **cạnh chuyển tiếp**, **parser**, **quyền tại thời điểm thực thi** và **đích/sink**.

## 3. Phân loại input theo mức kiểm soát

| Nguồn | Người có thể ảnh hưởng | Rủi ro cần xét |
| --- | --- | --- |
| Literal trong script đã review | Người có quyền sửa source/release. | Token bị hardcode, logic cũ, review thiếu. |
| CLI arguments | Caller hoặc user. | Lệnh nối chuỗi, option injection, path traversal. |
| Process environment | Parent, CI, scheduler, launcher. | Secret inheritance, PATH/BASH_ENV/PSModulePath injection. |
| `.env`/config bên cạnh repo | Người có quyền sửa file hoặc branch. | Không phải mặc định nguồn đáng tin; `source` là thực thi mã. |
| System config/root-owned file | Administrator và những actor có quyền tương đương. | Quyền cha directory, symlink, race, stale config. |
| Secret manager | Principal được policy cho phép. | Quá rộng quyền truy cập, audit/rotation, lộ qua logs. |
| Network response/API | Remote service và transport/policy. | Tính xác thực, schema, dữ liệu bị đưa vào parser. |
| SSH remote environment | SSH server/account policy. | Không kế thừa tất cả local env; remote shell khác. |
| CI pull request | Có thể là người đóng góp chưa tin cậy. | PR code thực thi trong job privileged/secrets. |

Độ tin cậy **không chỉ phụ thuộc tên file**. Một file `/etc/app.conf` có thể bị sửa nếu thư mục cha writable; một config trong repo có thể đã được review và pin commit, nhưng vẫn không nên được tự cấp quyền truy cập deploy secret.

## 4. Tạo bản đồ luồng dữ liệu nhạy cảm

Một bảng review đơn giản:

| Data item | Nguồn | Được dùng bởi | Các điểm có thể lộ | Quy tắc |
| --- | --- | --- | --- | --- |
| `DEPLOY_TOKEN` | Secret manager/CI | Bước deploy. | `set -x`, argv, child env, logs, artifacts. | Chỉ cấp cho deploy trong job tin cậy. |
| `APP_MODE` | Config file/env | Validator. | Log, fallback sai, bật chế độ prod. | Enum rõ; reject typo. |
| `OUTPUT_DIR` | CLI/env | File writer. | Path injection, symlink, privileged write. | Validate path/ownership và writable scope. |
| `TOOL_PATH` | Provisioned config | Launcher. | PATH hijack, replace executable. | Dùng executable trusted, pin version khi cần. |
| `DEBUG` | Env | Trace/logging. | Thông tin nhạy cảm xuất ra log. | Không cho nguồn thấp quyền bật secret logging. |

Đừng chỉ tìm `TOKEN=` trong source. Secret có thể được truyền từ:

- File descriptor/pipe.
- Credential helper.
- Mounted file.
- Cloud instance identity.
- Environment do CI hoặc container runtime tạo.
- PowerShell credential objects.
- Remote provider/library.

Với mỗi secret, hỏi **nó tồn tại ở giai đoạn nào và ai có thể đọc được vào thời điểm đó**.

## 5. Secret, cấu hình nhạy cảm và dữ liệu công khai

**Secret** không chỉ là chuỗi có tên `PASSWORD`. Có thể gồm API token, private key, signing key, access cookie, database credential, recovery code, connection string có mật khẩu và một số bearer URLs.

**Cấu hình nhạy cảm** có thể không tự là secret nhưng vẫn giúp kẻ tấn công: tên máy nội bộ, account IDs, đường dẫn tới kho secrets, URL quản trị, mode triển khai, vị trí artifacts.

**Public config** như `APP_COLOR=blue` thường có rủi ro thấp hơn, nhưng nếu được dùng làm **đường dẫn shell command**, nó vẫn có thể thành nguồn injection.

### 5.1. Đừng coi mọi giá trị “trông ngẫu nhiên” là secret thật

Secret scanning có false positives: checksums, UUIDs, fixtures, sample keys. Reviewer cần xác minh nguồn/scope mà không phát tán giá trị nghi ngờ. Khi chưa biết một credential còn hiệu lực hay không, **xử lý theo quy trình an toàn**, không thử đăng nhập bằng nó.

### 5.2. Những giá trị không nên in

- Toàn bộ token/password/private key.
- Hash/digest của secret nếu policy cấm hoặc độ entropy thấp.
- Độ dài token chi tiết nếu có thể làm lộ loại credential.
- Command line có `--password ...`.
- Environment dump chứa secret.
- Nội dung file `.env` production.

Một message như `SECRET_STATUS=present` cũng cần xét bối cảnh; nó thường ít nhạy cảm hơn value nhưng vẫn có thể lộ trạng thái hệ thống.

## 6. Bí mật được đưa vào script bằng cách nào?

| Cơ chế | Ưu điểm | Rủi ro |
| --- | --- | --- |
| CLI argument | Dễ truyền, interface tường minh. | Có thể lộ trong process command line, history/log, crash report. |
| Environment | Tiện cho CI/process spawn. | Child inheritance, dump env, debugger, runner logs. |
| File có quyền hạn chặt | Có thể tách dữ liệu khỏi command line. | File permissions, symlink, backup/artifacts, xóa tệp không đủ. |
| stdin/pipe | Không phải argv; có thể truyền đúng thời điểm. | Producer/consumer logging, FD inheritance, newline/encoding. |
| Secret manager/runtime identity | Policy, audit, rotation, cấp theo principal. | Misconfigured permissions; vẫn có thể lộ trong process sau khi đọc. |
| Interactive credential prompt | Tránh nhập secret trong command line. | Không phù hợp CI; history/transcript/terminal capture vẫn cần xem. |

**Không có kênh nào tự làm mọi script an toàn.** Một process nhận secret vẫn có thể gửi nó ra network hoặc in log. Giải pháp chính là **thu hẹp những process được cấp secret và thời gian sử dụng**, rồi giảm bề mặt lộ dữ liệu.

## 7. Tìm đường lộ secret trong source review

Bắt đầu bằng những sink có thể quan sát:

- Stdout: `echo`, `printf`, `Write-Output`, `Write-Host`, `set`, `env`.
- Stderr/error handlers: dump exception, arguments, stack trace kèm dữ liệu.
- Tracing: `set -x`, `bash -x`, `PSDebug`, `Trace-Command`, verbose logs.
- Process list: command-line arguments và parent-child process metadata.
- Files: logs, debug artifacts, temporary config, copied `.env`, shell history.
- CI: step logs, annotations, artifacts, cache, test snapshots.
- Network: URL query, HTTP headers, telemetry, bug reports.
- Child environment: các bước build/hook/plugin không cần secret vẫn có thể nhận được.

Hỏi **“dữ liệu này có thể xuất hiện ở đâu khi lệnh lỗi?”**. Đường lỗi thường in nhiều diagnostics hơn happy path.

### 7.1. Thực nghiệm không cần token thật

Dùng fixture `demo-only-NOT-A-SECRET` và kiểm tra nó **không xuất hiện** trong stdout/stderr/artifacts. Đây là kiểm tra khả năng log lộ giá trị, không chứng minh các kênh ẩn như memory, debugger và network đều an toàn.

## 8. `set -x` và `bash -x` có thể lộ hơn bạn nghĩ

Mẫu cần chặn trong review:

```bash
# KHÔNG CHẠY với credential thật:
# set -x
# TOKEN=$DEPLOY_TOKEN
# some-tool --token "$TOKEN"
```

Bash xtrace có thể in lệnh sau expansion lên stderr. Đặt `set +x` **sau khi** một lệnh chứa secret đã chạy không thu hồi được log trước đó.

### 8.1. Vì sao `PS4` cũng cần xem?

`PS4` là prompt xtrace trong Bash và có thể bị môi trường cấu hình; khi tracing được bật, giá trị của nó hoặc expressions trong cấu hình liên quan có thể tạo thông tin bổ sung. Không dùng `PS4` để nhúng secrets/timestamps nhạy cảm mà không kiểm soát nơi log được lưu.

### 8.2. Không chỉ tìm dòng `set -x`

Tracing có thể được bật bởi:

- `bash -x script.sh`.
- Script wrapper gọi Bash với flag xtrace.
- CI runner/action bật debug.
- Startup file/flags do launcher đưa vào.
- Debug helper chạy riêng trước/sau script.

Khi review phải xem **invocation thật**, không chỉ file script.

### 8.3. Hành động sửa

Tắt command tracing ở **vùng xử lý credential** theo thiết kế, hạn chế log, dùng log có cấu trúc cho trạng thái không nhạy cảm. Không giữ bí mật trên command line chỉ vì đã tắt xtrace: process arguments vẫn là rủi ro riêng.

## 9. Secret trong argv, URL và process inspection

Một mẫu dễ bị hiểu nhầm là an toàn:

```text
trusted-tool --api-token VERY-SENSITIVE-TOKEN
```

Nếu token đi qua argv:

- Có thể xuất hiện trong process listings hoặc telemetry theo OS/permissions.
- Có thể nằm trong command history nếu được gõ tay.
- Có thể xuất hiện trong logs do launcher/CI lưu command invocation.
- Có thể được framework đưa vào error report.

Đưa credential vào **URL query string** còn có nguy cơ lộ trong proxy/access logs, analytics, redirect và traces.

### 9.1. Thay bằng giao diện được tool hỗ trợ

Ưu tiên cơ chế chính thức của tool như credential helper, secret file/FD, stdin, managed identity hoặc API authenticated client phù hợp. **Không khẳng định** mọi tool hỗ trợ `--token-stdin` hoặc `--password-file`; cần xem tài liệu target CLI.

### 9.2. `ps`, `Get-CimInstance` và `Get-Process`

Các lệnh process inspection cũng có thể lộ command lines. Không dump toàn bộ tiến trình vào log công khai để “xác minh token có truyền”; chỉ ghi process ID/binary identity/flags không nhạy cảm trong kênh điều tra được bảo vệ.

## 10. Environment là tài sản của process, không phải kho bí mật riêng

Trên Unix-like, khi shell export một biến, child thường nhận nó trong environment lúc spawn; trên Windows, launcher có thể kế thừa hoặc cung cấp environment block. Vì vậy:

```text
CI job (DEPLOY_TOKEN available)
      |
      +-- build process
             |
             +-- helper/plugin child
```

Nếu helper nhận cùng environment, nó có thể đọc secret theo quyền của process. Nguy cơ này **không biến mất khi token không xuất hiện trong CLI arguments**.

### 10.1. Kế thừa không đồng nghĩa đồng bộ ngược

Child sửa hoặc unset một variable không tự cập nhật environment của parent. Vì vậy thao tác `unset DEPLOY_TOKEN` trong child sau khi chạy không thu hồi credential mà các process anh em hoặc logging đã được cấp.

### 10.2. Cấp theo nhu cầu

Thiết kế hai loại subprocess:

- Tool **không cần secret**: tạo environment allowlist không có token.
- Tool **cần secret**: cấp ở bước gần thời điểm sử dụng nhất, với account/network scope tối thiểu.

Một environment allowlist không làm child thành sandbox: nếu child có quyền đọc file secrets khác thì vẫn có thể lộ dữ liệu.

## 11. Không in toàn bộ environment trong CI

Các lệnh hay bị thêm khi debug:

```sh
# KHÔNG CHẠY trên runner mang secrets:
# env
# printenv
# set
# export -p
```

Trong PowerShell:

```powershell
# KHÔNG CHẠY trên runner mang secrets:
# Get-ChildItem Env:
# Get-Variable
```

Trong CMD:

```bat
rem KHÔNG CHẠY trên runner mang secrets:
rem set
```

Các lệnh có thể tiết lộ secrets, path nội bộ và cấu hình host. Ngoài ra, PowerShell `Get-Variable` còn có thể cho thấy các biến thường trong runspace không nằm ở environment.

### 11.1. Thay bằng fingerprint có chọn lọc

Ví dụ Bash chỉ ghi trạng thái của **một biến demo**:

```bash
if [[ ${LAB_CONFIG+x} ]]; then
    printf '%s\n' 'LAB_CONFIG=present' >&2
else
    printf '%s\n' 'LAB_CONFIG=absent' >&2
fi
```

Không đưa secret value vào log. Với biến nhạy cảm, ngay cả trạng thái present/absent cũng phải cân nhắc quyền xem logs.

### 11.2. Không tin tuyệt đối vào masking của CI

Nhiều CI providers có cơ chế masking secret patterns, nhưng không đảm bảo che mọi dạng secret đã được encode, cắt chuỗi, format thành nhiều phần hoặc lộ qua artifacts. **Masking là lớp phòng thủ bổ sung, không phải lý do để in token.**

## 12. Log injection, escape sequences và lỗi thông báo

Dữ liệu không tin cậy có thể chứa newline, carriage return, ANSI control sequences và Unicode control characters. Nếu script ghi:

```bash
# Ví dụ mô tả, không in secret:
printf 'Failed for input: %s\n' "$input" >&2
```

input chứa newline có thể tạo những dòng log giả như một event khác.

### 12.1. Review log format

- Nếu cần ghi giá trị không tin cậy, serialize/escape theo format log.
- Dùng identifiers và fields riêng hơn là nối một chuỗi free-form.
- Giới hạn độ dài field.
- Không đặt input vào message chứa credentials.
- Kiểm tra logs trên terminal/CI UI mà không chạy control sequence nguy hiểm.

### 12.2. Error should not reveal all context

Một thông báo `Permission denied` nên cung cấp đủ để sửa quyền mà không cần in toàn bộ secret path/token/remote URL chứa credential.

## 13. Shell history và interactive debug

Gõ một token trực tiếp vào terminal:

```text
tool --password ...
```

có thể đưa token vào shell history hoặc terminal/remote session recorder, tùy cấu hình. Thêm khoảng trắng ở đầu lệnh không phải biện pháp bảo mật portable; history-control settings khác giữa Bash, zsh, PowerShell, CMD và host.

### 13.1. Vì sao không “xóa history” như cách xử lý đầy đủ?

History chỉ là **một nơi** secret có thể tồn tại. Nó có thể đã vào command logs, process telemetry, clipboard, session recorders hoặc CI. Khi nghi lộ, dùng incident response/rotation, không chỉ xóa dấu vết.

### 13.2. Prompt và tương tác

Bash `read -s` là tiện ích Bash-specific để nhập không echo trong một số terminals; PowerShell `Read-Host -AsSecureString` có semantics riêng. Chúng không phù hợp các job CI không có người nhập và không thay việc hạn chế rights/logging.

## 14. File tạm và artifacts: đừng giả định “xóa là hết”

Script có thể ghi credential thành:

```text
/tmp/config.txt
./debug.env
./deploy-credentials.json
artifacts/build.env
```

Rủi ro bao gồm:

- Quyền đọc file/directory quá rộng.
- File nằm trên shared runner hoặc workspace mà job khác dùng.
- Symlink/race dẫn tới ghi ra vị trí khác.
- Artifact/cache vô tình upload.
- Backup/snapshot/history còn giữ bản sao.
- Process vẫn mở file descriptor dù path đã bị xóa.

### 14.1. Kiểm tra file ownership, mode và parent directories

Trên POSIX-like systems, một file `0600` không tự an toàn nếu nội dung bị copy sang artifact public; ngược lại một file ít quyền nhưng đường dẫn thư mục cha writable có thể gặp nguy cơ thay link hoặc race.

### 14.2. Quy tắc tạo file tạm

- Tạo trong directory thuộc quyền phù hợp.
- Dùng API tạo file độc nhất và exclusive khi có thể.
- Áp permission trước khi ghi secret.
- Cleanup ngay sau sử dụng; có trap/finally cho nhánh lỗi.
- Không tái dùng tên cố định dễ bị symlink precreation.
- Đảm bảo tool đích không chuyển secret sang logs hoặc crash dumps.

### 14.3. `umask 077` không phải giải pháp cho mọi file

Trên Unix, `umask 077` giúp thu hẹp quyền mặc định cho file/directory tạo mới theo API áp dụng, nhưng không thay permission file đã tồn tại và không sửa rủi ro artifact upload. Mỗi process con có thể nhận umask theo process semantics, cần xác minh hành vi cụ thể.

## 15. Nguồn cấu hình là dữ liệu hay code?

Một khác biệt lớn:

```bash
# KHÔNG DÙNG với file .env/config do người không tin cậy có thể sửa:
# source "./app.env"
```

Trong Bash/POSIX shell, `source` hoặc dot command `.` có thể **thực thi shell code trong phiên hiện tại**. Nếu file chứa command substitution, function hay lệnh ghi/xóa file, những thao tác đó có thể chạy ngay.

### 15.1. `source .env` không tương đương parse key/value an toàn

Ngay cả khi một file trông như:

```text
APP_MODE=prod
OUTPUT_DIR=./out
```

`source` có semantics shell, không phải parser “chỉ đọc text”. Một dotenv parser cũng có nhiều dialect khác nhau; không nên mặc định mọi `.env` an toàn hoặc có cùng quoting rules.

### 15.2. Với config chưa tin cậy

Dùng parser **data-only** có schema, từ chối keys lạ khi phù hợp và validate values trước khi biến chúng thành paths/flags. Không chạy `eval`, `Invoke-Expression` hay dynamic script text để “parse config”.

## 16. Thứ tự ưu tiên nguồn cấu hình phải được ghi thành hợp đồng

Một hệ có thể có thứ tự:

```text
CLI arguments > process environment > config file > built-in default
```

Một hệ khác đặt secret manager hoặc managed identity làm authority cao hơn. **Không có thứ tự phổ quát**; chính sách phải do hệ thống định nghĩa và test.

### 16.1. Cần xét cả “ai được phép ghi” mỗi nguồn

Một file config trong pull request có thể được parser ưu tiên cao hơn default, nhưng **không nên có quyền quyết định job có được nâng đặc quyền hoặc xuất deploy token hay không**.

Precedence chỉ cho biết **giá trị nào thắng khi có nhiều giá trị**; authorization trả lời **nguồn đó có được phép quyết định hành động này hay không**. Đừng gộp hai thứ.

### 16.2. Mỗi field có thể có quyền override khác

| Field | Có thể cho PR/caller override? | Quy tắc review |
| --- | --- | --- |
| `REPORT_FORMAT` | Có thể. | Validate enum/schema. |
| `OUTPUT_DIR` | Có thể trong workspace riêng. | Restrict destination; tránh traversal/symlink khi privileged. |
| `DEPLOY_ENV` | Thường không cho PR tự chọn production. | Dựa branch/tag/protected approvals. |
| `ENABLE_DEBUG` | Có điều kiện. | Không bật secret tracing. |
| `SERVICE_ACCOUNT` | Không cho input tùy ý tự chọn. | Controlled deployment policy. |
| `SECRET_REF` | Cẩn trọng. | Đừng cho untrusted config yêu cầu secret ngoài scope. |
| `SKIP_VERIFY_TLS` | Không cho nguồn thấp quyền tùy ý bật. | Reject hoặc gate bởi policy. |

## 17. Missing, empty, blank và invalid không đồng nghĩa

Một biến như `APP_MODE` có các trạng thái:

```text
Unset                 không có key trong environment
APP_MODE=             có key nhưng value rỗng (theo OS/launcher)
APP_MODE="   "        chỉ có whitespace
APP_MODE=prd          typo/sai enum
APP_MODE=prod         valid theo policy
```

### 17.1. POSIX shell

| Expansion | Unset | Present-empty |
| --- | --- | --- |
| `${VAR-default}` | `default` | empty |
| `${VAR:-default}` | `default` | `default` |
| `${VAR+x}` | empty | `x` |
| `${VAR:+x}` | empty | empty |

Với một field nhạy cảm, việc dùng `:-` có thể **che dấu cấu hình empty** bằng default. Test phải phản ánh quyết định: missing có được default không? Empty có là lệnh “disable” hợp lệ không?

### 17.2. PowerShell và CMD

PowerShell `$env:NAME` có behavior về empty/null thay đổi theo version, đặc biệt các bản cũ so với PowerShell 7.5; Windows PowerShell 5.1 không nên giả định giống PS7.5. CMD `set "NAME="` thường xóa biến. Review cần xác định **effective process environment** trên runtime thật, không suy từ một cú pháp dùng trên OS khác.

### 17.3. Validation ở nơi dễ kiểm thử

Parse vào **object/config snapshot đã xác thực**, thay vì mỗi function lại đọc environment để tự diễn giải `false`, `0`, empty hoặc paths theo luật khác nhau.

## 18. Từ cấu hình đến command execution: tìm điểm dữ liệu biến thành code

Các API/idiom cần xem kỹ:

```bash
# KHÔNG CHẠY với command text chưa tin cậy:
# eval "$CONFIG_TASK"
# sh -c "$CONFIG_TASK"
# bash -c "$CONFIG_TASK"
```

```powershell
# KHÔNG CHẠY với command text chưa tin cậy:
# Invoke-Expression $ConfigTask
# pwsh -Command $ConfigTask
```

```bat
rem KHÔNG CHẠY khi value từ user bị ghép vào command string:
rem cmd.exe /C <dynamic command>
```

**Quoting không tự giải quyết việc đưa input vào một parser lần thứ hai**. Khi data được ghép vào command text, nó có thể thành shell metacharacters, variable expansion hoặc command substitution.

### 18.1. Nguyên tắc sửa

- Chọn executable trusted và cố định theo policy.
- Truyền arguments **dưới dạng phần tử riêng**, không nối command string.
- Validate allowed operations qua enum/dispatch table, không nhận shell code tùy ý.
- Áp least privilege ở process boundary.
- Kiểm tra CLI option injection ngay cả khi dùng argument array.

## 19. Bash quoting, arrays và giới hạn bảo vệ

Một pattern an toàn hơn:

```bash
args=(--input "$input_file" --mode "$mode")
# "/trusted/bin/report-tool" "${args[@]}"
```

Mỗi array element của Bash tương ứng argument khi mở rộng `"${args[@]}"`, bảo toàn spaces, chuỗi rỗng và một số ký tự đặc biệt ở shell parsing boundary.

### 19.1. Không biến array thành một string để chạy lại

Sai:

```bash
# KHÔNG CHẠY:
# command_text="/trusted/bin/report-tool --input $input_file"
# eval "$command_text"
```

Điều đó đưa dữ liệu về command parser; cả quoted filename và biến chứa dấu nháy đều có thể bị hiểu khác.

### 19.2. Option injection vẫn còn

Tên file `--help` hoặc `-output` có thể bị native tool hiểu là option. Nếu CLI hỗ trợ `--`, dùng kết thúc options trước operands; nếu không, truyền path được biểu diễn an toàn theo contract của tool. **Đừng mặc định mọi CLI hỗ trợ `--`**.

### 19.3. Không dùng một helper không tin cậy dù args đã quote

Đường dẫn executable vẫn quan trọng. `"$program" "${args[@]}"` không an toàn nếu `$program` do PR cấu hình được tự do chọn và script có đặc quyền cao.

## 20. Bash PATH, working directory và executable identity

Khi script privileged gọi:

```sh
tool-name
```

shell có thể tìm executable trong PATH; nếu PATH có directory workspace không tin cậy đứng trước binary đúng, script có thể chạy một executable khác cùng tên.

### 20.1. Câu hỏi review

1. PATH của **process đang chạy** đến từ đâu?
2. Có `.`/entry rỗng hoặc relative directory trong PATH không?
3. Những directory đứng trước có writable bởi account thấp quyền không?
4. Shell alias/function hoặc command hash có thay command lookup không?
5. Executable nào thực sự được chạy ở CI/scheduler?
6. Directory cha, symlink, file owner và permissions có đáng tin?
7. Có dùng PATH riêng cho privileged helper không?

### 20.2. `command -v` và `Get-Command` là quan sát

Chúng giúp chẩn đoán command lookup trong phiên, nhưng không tự chứng minh binary không bị thay sau thời điểm kiểm tra. Với privileged operations cần deployment/provisioning và trusted file/directory controls, không chỉ in `command -v` rồi tin vào tên.

### 20.3. Current directory cũng là nguồn dữ liệu

Một relative input path có thể trỏ đến file khác khi scheduler/CI chạy từ CWD khác. Nếu process privileged dùng `./config.sh` hoặc `./tool`, quyền kiểm soát CWD trở thành một **trust boundary**.

## 21. Những biến môi trường có thể tác động việc nạp code

Ngoài `PATH`, reviewer cần biết các nhóm biến có thể ảnh hưởng module/script/library loading:

| Môi trường | Ví dụ | Vì sao cần review |
| --- | --- | --- |
| Bash | `BASH_ENV`, `ENV` ở những mode/shell áp dụng. | Có thể nạp startup code khi shell được gọi. |
| PowerShell | `PSModulePath` và profile paths. | Có thể ảnh hưởng module được tìm/import. |
| Python | `PYTHONPATH`, startup/import paths. | Có thể shadow modules. |
| Node.js | `NODE_OPTIONS` và cơ chế module loading. | Có options ảnh hưởng runtime startup. |
| Native Linux | `LD_PRELOAD`, `LD_LIBRARY_PATH`. | Có thể ảnh hưởng dynamic loader trong contexts cho phép. |
| macOS | Các biến `DYLD_*` tùy SIP/secure execution. | Bị hạn chế theo system policy; không suy luôn hiệu lực. |
| Windows | PATH và DLL search mechanics. | Có nguy cơ DLL/executable hijacking. |

**Không suy mọi biến đều có hiệu lực trong privileged execution:** `sudo`, setuid, macOS SIP, loader secure mode và shell privilege rules có thể lọc/đổi behavior. Nhưng cũng không được **dựa vào việc hệ thống chắc chắn sẽ lọc** mà bỏ review environment đầu vào.

## 22. Startup profile và workflow không tương tác

Bash startup files phụ thuộc login/interactive mode và cách được gọi như `sh`. Một noninteractive Bash có thể xét `BASH_ENV` theo điều kiện thích hợp. PowerShell có `$PROFILE` tùy host và flag `-NoProfile`. CMD có AutoRun registry và option `/D`.

### 22.1. Không `source ~/.bashrc` cho CI chỉ để có PATH

Profile cá nhân có thể chứa aliases, functions, prompt code, PATH tùy máy, command substitution và secrets. CI nên cấu hình **toolchain và environment tường minh**, không tự chạy toàn bộ shell startup code của một account dùng chung.

### 22.2. `--noprofile --norc` không là sandbox

Chúng bỏ một số startup files theo Bash options nhưng **không** làm sạch mọi inherited variables hoặc bảo đảm không có `BASH_ENV` trong mọi mode. `pwsh -NoProfile` cũng không xóa `$env:...` hoặc module mà script tự nạp.

### 22.3. CMD `/D` chỉ áp dụng cho CMD AutoRun

Nó không hủy inherited PATH, không vô hiệu mọi autorun ở OS và không bảo vệ một `.cmd` script do nguồn không tin cậy sửa.

## 23. Review `sudo`: cần đặc quyền ở chính thao tác nào?

Một mẫu cần hỏi lại:

```sh
# KHÔNG CHẠY; quá rộng nếu chỉ một bước thực sự cần root:
# sudo bash ./whole-workflow.sh
```

Nếu workflow gồm parse config, chạy tests, build package, đọc secret và ghi một file hệ thống, **không cần mặc định tất cả đều phải root**.

### 23.1. Thiết kế tách trách nhiệm

```mermaid
flowchart TD
    A["Unprivileged: đọc input và validate"] --> B["Unprivileged: build / test"]
    B --> C["Tạo artifact đã xác minh"]
    C --> D{"Approval và policy"}
    D -->|"Cho phép"| E["Privileged helper nhỏ, giao diện hạn chế"]
    D -->|"Không"| F["Dừng, trả status nonzero"]
    E --> G["Chỉ hành động cần quyền cao"]
```

### 23.2. Không nâng quyền cho một command string

Thiết kế tốt có thể gọi một helper root-owned với tập thao tác đã định, không nhận arbitrary shell code hoặc đường dẫn tự do do attacker kiểm soát. `sudo -- /trusted/path/helper ...` chỉ có ích nếu binary/owner/arguments/authorization thực sự được kiểm soát; **cú pháp `--` không tự tạo least privilege**.

### 23.3. Sudoers phải xem theo chính sách thật

`sudo` có rules về `secure_path`, `env_reset`, `SETENV`, allowed commands và user/group tùy cấu hình. Reviewer không được khẳng định `sudo` luôn giữ hay luôn xóa một biến. Xác định **effective environment** và danh sách lệnh được phép với quyền đọc cấu hình phù hợp.

## 24. Vì sao `sudo -E` cần xem xét kỹ?

`sudo -E` yêu cầu giữ environment theo policy/permissions cho phép, nhưng có thể làm privileged process nhận những biến từ context thấp quyền.

Các trường hợp cần review:

- PATH do user hoặc workspace kiểm soát.
- Biến tác động loader/module/startup.
- HOME và đường config mà tool privileged đọc.
- Proxy variables có thể điều hướng traffic.
- Locale hoặc tool flags làm thay đổi parser behavior.
- Credentials/secret keys truyền xuống subprocess.

### 24.1. Không phải mọi biến đều phải bị xóa

Một privileged helper có thể cần locale, đường config hoặc một file descriptor cụ thể. Đúng cách là **allowlist tối thiểu đã kiểm chứng**, không đơn giản `sudo -E` tất cả hoặc xóa toàn bộ không xét phụ thuộc.

### 24.2. `sudo -H`, `sudo -u` cũng là các policy choices

Chúng liên quan HOME/target user theo sudo rules, không chứng minh root-owned config được đọc an toàn. Phải xem executable identity, file ownership, relative paths và logic của helper.

## 25. Quyền tài khoản, ACL và capabilities

Không chỉ tìm chuỗi `"sudo"`:

- Script chạy dưới root/admin ngay từ CI runner hoặc system service.
- Container chạy với root user hoặc capabilities mở rộng.
- Windows service account có quyền truy cập dữ liệu rộng.
- File có setuid/setgid hoặc ACL đặc biệt.
- Cloud service principal có IAM privileges cao dù OS process không phải root.
- Kubernetes service account có RBAC rộng.
- Scheduled Task chạy “highest privileges”.
- Remote host gọi một privileged helper theo SSH forced command.

**Đặc quyền gồm cả OS rights, filesystem, network và remote API quyền**, không gói gọn trong UID 0.

### 25.1. Quy tắc least privilege

Cho mỗi process biết:

1. Nó cần những file/path nào?
2. Có cần ghi hay chỉ đọc?
3. Có cần tạo child không?
4. Cần truy cập network endpoints nào?
5. Cần secret nào, trong bao lâu?
6. Có cần elevated OS identity không?
7. Ai có thể sửa code và environment của nó?

## 26. Quyền file script và thư mục cha

Một script có mode `0700` vẫn có nguy cơ bị thay nếu account khác có quyền ghi **directory cha**, hoặc executable path đi qua symlink tới nơi không tin cậy.

### 26.1. Trên Unix-like

Quan sát bằng các công cụ chỉ đọc có quyền:

```sh
# Ví dụ đối với file thử bạn sở hữu.
ls -ld ./review-lab
ls -l ./review-lab/example.sh
```

`ls` mode không hiện đầy đủ ACL, mount options và namespaces. Không biến output `ls -l` thành kết luận tuyệt đối.

### 26.2. Trên Windows

NTFS ACL/reparse points, owner và inherited permissions có thể ảnh hưởng trust của script, profile, module paths và output directories. `ReadOnly` file attribute không đồng nghĩa không ai có quyền replace file trong parent directory.

### 26.3. Race giữa validate và use

Kiểm tra path rồi dùng lại sau đó có thể gặp **TOCTOU** nếu attacker có thể thay tệp/link. Với privileged file operations, cần trusted directory ownership và OS APIs phù hợp, không chỉ `Test-Path` hoặc `[ -f ]`.

## 27. PowerShell: secrets trong strings và environment

Một script PowerShell có thể dùng:

```powershell
$env:APP_TOKEN
$token
$credential
```

Chúng không đồng nghĩa:

- `$env:APP_TOKEN` nằm trong process environment nếu được cung cấp.
- `$token` là biến PowerShell trong runspace/scope.
- `$credential` có thể là `PSCredential` object hoặc object khác, tùy code.

**Chuyển secret từ environment vào `$token` không tự làm nó biến mất khỏi environment**. Khi script tạo child, environment entry vẫn có thể được truyền.

### 27.1. Không in `Get-ChildItem Env:` hay `Get-Variable` vô điều kiện

Các lệnh này có thể in values nhạy cảm. Trong debugging, chọn trường dữ liệu không bí mật và kiểm soát log retention.

### 27.2. Secret không an toàn chỉ vì dùng `SecureString`

`SecureString`/`PSCredential` giúp hỗ trợ một số APIs/flows, nhưng **không bảo đảm bảo mật đầu-cuối**, không thay account permissions hoặc bảo vệ khỏi code đang chạy có cùng quyền. Trên non-Windows platforms, bảo vệ `SecureString` có giới hạn thực thi cụ thể; đừng khẳng định nó luôn được encrypt-at-rest hay tránh memory disclosure.

### 27.3. `[Convert]` và plaintext conversion

Một code path chuyển SecureString/credential ra plaintext để gọi tool có thể tạo secret string trong memory/log/argv. Review phải theo dõi **bước chuyển đổi thực sự** và thời gian sống, không chỉ loại object ở đầu pipeline.

## 28. PowerShell logging, transcript và error records

Những nơi cần xem:

- `Start-Transcript` hoặc session transcript policy.
- `Write-Verbose`, `Write-Debug`, `Write-Information`, `Write-Host`.
- Error records và exception formatting.
- PowerShell history/module logging/script block logging theo policy.
- CI/task scheduler stdout/stderr capture.
- `Trace-Command`, `Set-PSDebug`.
- Native subprocess command lines.

### 28.1. Không dùng `$ErrorActionPreference = 'SilentlyContinue'` để che lỗi bảo mật

Che exception có thể khiến job báo thành công mặc dù secret provider thất bại, validation không chạy hoặc privileged step không hoàn thành. Fail có kiểm soát, code rõ và message không lộ secret.

### 28.2. `-NoProfile` không tắt mọi audit

PowerShell profile loading là một cơ chế riêng; OS logging, transcript/group policy và SIEM có thể vẫn thu events. Không hướng dẫn tắt audit để tránh secret lộ; hãy sửa script **không đặt secret vào vùng bị log**.

## 29. PowerShell `Invoke-Expression` và dynamic commands

Mẫu review nguy hiểm:

```powershell
# KHÔNG CHẠY:
# $command = "trusted-tool --output $env:OUTPUT_DIR"
# Invoke-Expression $command
```

`$env:OUTPUT_DIR` có thể chứa ký tự được parser xem là cú pháp khi expression được phân tích lại. Sử dụng **command discovery có kiểm soát và argument values tách riêng**, không ghép thành một PowerShell statement.

### 29.1. Call operator và array

```powershell
# Mẫu minh họa, không thực thi native tool:
$arguments = @('--output', './lab output', '--mode', 'test')
$arguments.Count
```

Khi tool/path đã đáng tin và được cung cấp:

```powershell
# & $trustedExecutable @arguments
```

PowerShell 7.3+ có cải thiện native argument passing nhưng Windows `.cmd`/`.bat` có parser khác `.exe`; một argument array **không chứng minh** tuyệt đối child nhận đúng nếu vượt qua nhiều runtime parsers. Test bằng argv inspector ở môi trường đích.

## 30. PowerShell profile, module resolution và code provenance

Một PowerShell job có thể load modules từ `PSModulePath`, profile hoặc `Import-Module` theo path/name. Review cần hỏi:

- Module có được pin version/hash và từ nguồn tin cậy không?
- Path chứa module có writable bởi actor thấp quyền không?
- Profile có được nạp theo host (`pwsh`, VS Code, remoting) không?
- Job dùng Windows PowerShell 5.1 hay PowerShell 7+?
- Script có `#requires` phù hợp không?
- Có dùng `-NoProfile` vì deterministic startup không?
- Có cho untrusted config tự chỉ định module path không?

### 30.1. PSScriptAnalyzer là công cụ hỗ trợ

PSScriptAnalyzer có thể tìm vấn đề trong mã PowerShell, nhưng package/tool phải được cài từ nguồn trusted và version được xác minh. Kết quả lint không thay review **các chính sách deploy permission và nguồn cấu hình**.

### 30.2. Execution policy không là security boundary hoàn chỉnh

PowerShell execution policy giúp giảm nguy cơ chạy script ngoài ý muốn trong những context nhất định, nhưng không phải cơ chế phân quyền truy cập dữ liệu hoặc sandbox chống script malicious đã được chạy. `Set-ExecutionPolicy Bypass` không nên được đề xuất như phản xạ để chạy automation.

## 31. PowerShell privilege: UAC, `RunAs` và task identity

Trên Windows:

- `Start-Process -Verb RunAs` có thể yêu cầu nâng quyền theo UAC trong context hỗ trợ.
- Task Scheduler có các lựa chọn account/elevated execution.
- Windows service accounts có security tokens và ACL riêng.
- PowerShell remoting có endpoint/identity policy.
- `runas`/credential flows và process token khác với PowerShell language scope.

### 31.1. Không tự động nâng quyền chỉ vì một cmdlet báo Access Denied

Nếu chỉ cần viết vào một thư mục thử, sửa đường dẫn/permissions theo nguyên tắc least privilege có thể phù hợp hơn admin. Nếu cần sửa cấu hình hệ thống, tạo privileged step **nhỏ và có approval**, không đặt toàn bộ script ở elevated context.

### 31.2. Không đòi interactive UAC từ CI

Một noninteractive job thường không thể chờ người dùng click UAC. Dùng service account/approval pipeline/agent capabilities được cấp đúng scope thay vì prompt bị treo hoặc cố bypass policy.

## 32. CMD và batch: echo, delayed expansion, `%` và `!`

Trong CMD:

```bat
rem KHÔNG in secrets:
rem echo %APP_TOKEN%
rem set
```

`%NAME%` expansion và delayed expansion `!NAME!` có thể ảnh hưởng strings; `&`, `|`, `<`, `>`, `^` và `"` có parsing rules riêng. Một value do user cung cấp không được ghép tùy tiện vào `cmd /c` command string.

### 32.1. `@echo off` không xóa dữ liệu đã lộ

Nó điều khiển command echo trong batch context, không xóa command line arguments khỏi OS process listings, CI wrapper logging hoặc stderr do tool phát.

### 32.2. `setlocal` không tách quyền

`setlocal` giúp giới hạn thay đổi environment trong batch, nhưng child được tạo khi biến tồn tại vẫn có thể kế thừa nó. `endlocal` không thu hồi secret mà child đã nhận.

### 32.3. Không ép secret qua `%VAR%` trong một string tùy ý

Ký tự `%`/`!`/quotes trong secret có thể bị biến đổi khi batch parser mở rộng lệnh. Ưu tiên credential APIs/transport được target tool hỗ trợ hơn là xây một bộ escape thủ công cho CMD.

## 33. CI/CD: phân biệt build không tin cậy với deploy có quyền

Một pipeline gồm:

```text
PR code -> build/test -> artifact -> approval -> deploy
```

Không nên cấp **production deployment token** cho bước build có thể chạy code từ PR chưa tin cậy. Kẻ tấn công không cần tìm token trong source nếu đã có thể chạy code dưới job nhận token.

### 33.1. Cách chia giai đoạn

- **Build/test**: runner không có deploy secret, minimal read permissions, hạn chế network nếu phù hợp.
- **Artifact**: kiểm tra integrity/provenance theo workflow.
- **Approval**: protected environment/branch/tag và người có quyền.
- **Deploy**: runner/service identity có scope hẹp, chỉ sau approval; lấy secret gần thời điểm cần.
- **Cleanup/revocation**: credentials ngắn hạn/rotation theo policy.

### 33.2. `pull_request_target` và workflows tương đương

Một số CI providers có event chạy workflow trong context được tin cậy hơn PR branch. Việc checkout và thực thi PR code **trong context có token quyền cao** là trust boundary quan trọng. Review chính sách cụ thể của provider, không chỉ tên workflow file.

### 33.3. Reusable actions và toolchain

Version tags không nhất thiết là immutable content. Với action/runner dependencies nhạy cảm, xem pinning và provenance theo supply-chain policy tổ chức.

## 34. Container và Kubernetes: env, mount secrets và service accounts

Một container có thể nhận secret qua env vars, files/volumes, runtime identity hoặc provider integration. Nếu process container sinh child/plugin, secrets có thể được kế thừa hoặc truy cập qua filesystem/identity.

### 34.1. Dockerfile `ENV` không phải nơi hardcode secrets

Image layers và build cache có thể giữ metadata/value, khiến secret tồn tại ngoài runtime. Không đưa production credential vào `Dockerfile ENV`, build args hoặc layers mà không hiểu cơ chế build secrets chuyên dụng và artifact retention.

### 34.2. Secret mounts cũng cần permissions

Mounted secret file không tự giải quyết:

- Container chạy root và đọc quá nhiều secrets.
- Directory mount/shared volume có permissions rộng.
- Plugin được phép đọc file.
- Ứng dụng copy nội dung vào logs.
- Secret rotation/reload behavior không rõ.

### 34.3. Service account và RBAC

Một process không có token env nhưng có workload identity/RBAC rộng vẫn có thể gọi cloud/Kubernetes API với quyền mạnh. Review **identity**, không chỉ kiểm tra `.env`.

## 35. SSH, remote command và ranh giới đặc quyền

Một launcher:

```text
local shell -> ssh client -> remote shell -> sudo -> remote tool
```

có thể qua nhiều parser và identity changes.

### 35.1. Không coi SSH là cách tự động truyền toàn bộ env

SSH có cấu hình `SendEnv`/`AcceptEnv` và server policy; local `export` không bảo đảm remote nhận biến. Nếu secret được đưa vào command string để “chắc chắn tới nơi”, có nguy cơ lộ ở argv/log và injection.

### 35.2. Không ghép dữ liệu thành remote shell code

Nếu remote cần xử lý một path do user cung cấp, ưu tiên truyền qua transport/protocol có hợp đồng, script remote cố định và arguments được encode/validate phù hợp. SSH remote commands không tự là argv protocol an toàn cho mọi shell.

### 35.3. Đặc quyền ở phía remote là một review khác

Remote account, sudoers, file owner, PATH và secret manager của host đích cần được xác minh. Local code review không chứng minh lệnh remote chỉ chạy quyền tối thiểu nếu chưa xem cấu hình server.

## 36. Git history, repository artifacts và secrets đã commit

Một secret xuất hiện trong một commit, sau đó bị xóa ở HEAD, **có thể vẫn tồn tại trong lịch sử**, forks, caches hoặc artifacts.

### 36.1. Cách phản ứng hợp lệ

1. Không paste secret vào issue/public chat.
2. Thông báo theo incident process.
3. Đánh giá và revoke/rotate credential theo loại/scope.
4. Kiểm tra mức độ phát tán qua Git history, logs, artifacts, caches.
5. Làm sạch lịch sử khi cần và theo quy trình phối hợp; đó **không** là thay thế rotation.
6. Bổ sung preventive scanning/gating cho lần sau.

### 36.2. Secret scanner không hoàn hảo

Regex/entropy scanners có false positives/false negatives; có tokens custom không match pattern và fixtures trông giống key thật. Review phải biết scope và có cơ chế triage, nhưng không dùng “scanner PASS” để tuyên bố source không hề chứa secret.

### 36.3. Không tự sửa lịch sử Git trong bài review

Rewrite history, force-push hoặc xóa artifacts có thể ảnh hưởng nhiều nhóm. Bài này chỉ tập trung **đọc, đánh giá, đề xuất**; hành động cleanup thực tế cần người có quyền và kế hoạch khôi phục.

## 37. Ví dụ code Bash cần review: đọc từ nguồn không tin cậy

Đoạn sau là **mã giả cố tình có lỗi**; **KHÔNG CHẠY**.

```bash
#!/usr/bin/env bash
# BAD EXAMPLE -- DO NOT RUN

set -x
source "./deploy.env"

TOKEN=$1
OUTPUT_DIR=${OUTPUT_DIR:-/srv/reports}

sudo -E bash -c "report-tool --out $OUTPUT_DIR --token $TOKEN"
echo "done token=$TOKEN"
```

### 37.1. Các vấn đề có thể xác định mà không chạy

| Dòng/nhóm | Vấn đề | Hệ quả |
| --- | --- | --- |
| `set -x` | Log command/expanded arguments. | Lộ token/paths qua stderr CI. |
| `source "./deploy.env"` | Chạy shell code từ CWD. | Config file được nâng thành executable code. |
| `TOKEN=$1` | Token nhận từ argv. | Có thể nằm trong process list/history. |
| `${OUTPUT_DIR:-...}` | Empty được coi như missing. | Có thể che explicit empty sai. |
| `sudo -E` | Nâng quyền rộng, giữ environment tùy policy. | Privileged process nhận PATH/loading config quá rộng. |
| `bash -c "..."` | Dữ liệu thành shell command text. | Injection/word splitting/remote parser concerns. |
| `echo "done token=..."` | In token lên stdout. | Leak trực tiếp qua log/artifact. |

**Không cần thử một payload độc hại để chứng minh kiến trúc sai.** Chỉ riêng đường secret vào argv và câu echo đã là căn cứ yêu cầu sửa.

### 37.2. Chưa đủ bằng chứng để khẳng định điều gì?

Chỉ đọc snippet chưa cho biết token thật đã bị lộ, sudo có chấp nhận `-E` không, hoặc `report-tool` nào đã được chạy. Review nên ghi **rủi ro có điều kiện và bằng chứng cần thu thập**: CI invocation, sudoers policy, effective PATH, file ownership và log retention.

## 38. Đề xuất thiết kế sửa Bash: validate trước, không tự chạy privileged action

Mẫu sau chỉ kiểm tra **config không nhạy cảm + trạng thái token**, rồi in kết quả demo. Nó **không phải công cụ deploy hoàn chỉnh**.

```bash
#!/usr/bin/env bash
set -u

fail_config() {
    printf 'CONFIG_ERROR[%s]: %s\n' "$1" "$2" >&2
    exit 64
}

# Chỉ sử dụng input environment với hợp đồng đã xác định.
# APP_MODE: missing => dev, empty/invalid => lỗi.
mode=${APP_MODE-dev}
case "$mode" in
    dev|test|prod) ;;
    *) fail_config invalid 'APP_MODE must be dev, test, or prod' ;;
esac

# APP_TOKEN: required, không in nội dung.
if [[ ${APP_TOKEN+x} != x ]]; then
    fail_config missing 'APP_TOKEN is required'
fi

if [[ -z $APP_TOKEN ]]; then
    fail_config invalid 'APP_TOKEN must not be empty'
fi

# Chỉ in dữ liệu không nhạy cảm; không bật xtrace.
printf 'CONFIG_OK mode=%s token_present=yes\n' "$mode"
exit 0
```

### 38.1. Những gì bản sửa đã giảm

- Không sử dụng token từ command-line arguments.
- Không echo token.
- Không bật xtrace.
- Không nạp `.env` như shell code.
- Không `eval` hoặc `bash -c` với config string.
- Không thực thi root operations.
- Phân biệt `APP_MODE` unset với empty.

### 38.2. Những gì bản sửa **chưa** giải quyết

- `APP_TOKEN` ở environment vẫn có thể truyền xuống child sau này.
- Token có thể chứa whitespace/control chars cần validation theo credential format.
- Không xác minh secret source, TTL, rotation hay authorization.
- Không kiểm tra TLS, endpoint hoặc path ownership.
- Không có privileged helper implementation, vì điều đó phải được thiết kế riêng với policy/approval.

Đây là **một bước refactor có thể review**, không phải chứng chỉ “an toàn tuyệt đối”.

## 39. Mẫu PowerShell cần review và phản biện

**KHÔNG CHẠY** đoạn sau:

```powershell
# BAD EXAMPLE -- DO NOT RUN

$ErrorActionPreference = 'SilentlyContinue'
$token = $env:DEPLOY_TOKEN
$command = "deploy-tool --token $token --target $env:TARGET"
Write-Host "Running: $command"
Invoke-Expression $command
Write-Host "deploy finished"
```

Rủi ro:

- Secret bị ghép vào command string, rồi được log.
- `Invoke-Expression` parse lại dữ liệu thành code.
- `$ErrorActionPreference='SilentlyContinue'` có thể che lỗi PowerShell, không chứng minh native tool thành công.
- Không kiểm tra `$LASTEXITCODE`.
- `$env:TARGET` không được validate như enum/path.
- `deploy-tool` có thể được chọn qua PATH không tin cậy.
- Dòng “deploy finished” có thể được in dù thao tác không thành công.

### 39.1. Không chỉ đổi `Write-Host` thành `Write-Verbose`

Nếu verbose logging được bật ở CI, thông tin vẫn có thể lộ. Phải **loại secret ra khỏi message**, không chỉ đổi stream.

## 40. Thiết kế lại phần PowerShell bằng validation và trạng thái tối thiểu

Ví dụ **chỉ kiểm tra config**, không gọi native deploy tool, không cần token thật:

```powershell
#requires -Version 7.0
$ErrorActionPreference = 'Stop'

function Fail-Config {
    param([string]$Kind, [string]$Message)

    [Console]::Error.WriteLine(
        ('CONFIG_ERROR[{0}]: {1}' -f $Kind, $Message)
    )
    exit 64
}

$target = $env:TARGET
if ($target -cnotin @('dev', 'test', 'prod')) {
    Fail-Config 'invalid' 'TARGET must be dev, test, or prod'
}

if ([string]::IsNullOrEmpty($env:DEPLOY_TOKEN)) {
    Fail-Config 'missing' 'DEPLOY_TOKEN is required'
}

'CONFIG_OK target={0} token_present=yes' -f $target
exit 0
```

### 40.1. Các điểm vẫn cần giải quyết trong production

- Token đi vào script bằng environment, chưa được lọc khỏi children.
- Bản mẫu gộp missing và empty token thành cùng loại lỗi (theo policy demo).
- Chưa có secure credential transport tới target tool.
- Chưa có executor/trusted executable path.
- Chưa có deploy approval/identity, audit và rollback.
- Cần test native exit code/status trên OS và PowerShell version đích.

### 40.2. Vì sao không dùng `[bool]$env:ENABLE_PROD`?

Trong PowerShell, string `"false"` có thể được ép thành boolean `True` vì nonempty. Với flags nhạy cảm, parse exact values `true`/`false` theo contract; đừng dùng truthiness để quyết định production deployment.

## 41. Cấp quyền theo giai đoạn: build, package và deploy

Thiết kế review:

| Giai đoạn | Đầu vào | Danh tính/quyền | Secret |
| --- | --- | --- | --- |
| Parse/validate | PR code/config. | Unprivileged test identity. | Không cần deploy token. |
| Build/test | Sources đã checkout. | Runner ít quyền. | Chỉ những credentials tối thiểu không nhạy cảm nếu cần. |
| Package | Artifacts được sinh. | Build identity. | Không cần production deploy credential. |
| Review/approval | Build metadata, checksums. | Reviewer/approval policy. | Không in secrets. |
| Deploy | Artifact đã duyệt. | Scoped deploy identity. | Cấp secret/temporary identity ngay khi cần. |
| Post-deploy | Health/status. | Read-only monitoring identity khi đủ. | Không giữ deploy secret nếu không cần. |

**Một job màu xanh không nói quyền đang được phân phối đúng.** Review cần map từng giai đoạn với principal và resources thật.

## 42. Kiểm thử secret leakage với fixture giả

Một negative test không cần credential thật:

1. Chọn chuỗi giả có marker rõ, ví dụ `demo-only-NOT-A-SECRET`.
2. Cấp vào biến test trong **child process sandbox**.
3. Chạy validation logic không có external side effects.
4. Capture stdout và stderr riêng.
5. Assert cả hai **không chứa marker**.
6. Assert exit code theo lỗi/mode.
7. Kiểm tra không sinh artifact/log file ngoài dự kiến.
8. Không tự publish output test chứa marker nếu test thất bại.

### 42.1. Ca test cần có

| Ca | Input | Mong đợi |
| --- | --- | --- |
| S01 | Token unset | Báo missing, nonzero, không in token. |
| S02 | Token empty | Báo invalid/missing theo contract, không in token. |
| S03 | Token dummy hợp lệ | Success hoặc chuyển sang bước mock, không in value. |
| S04 | Token chứa spaces/quotes | Không đổi thành command syntax, không log value. |
| S05 | Launcher bật tracing | Test phải phát hiện leak hoặc policy từ chối. |
| S06 | Child không cần token | Child env không có token. |
| S07 | Error path/exception | Không dump args/env có token. |
| S08 | CI artifact collection | Không vô tình upload file chứa token dummy. |

Nếu S05 fail, **không sửa bằng cách che một dòng log cuối cùng**: tìm nơi token trở thành chuỗi được trace và thay cách truyền/khởi chạy.

## 43. Kiểm thử quyền tối thiểu mà không nâng quyền thật

Một review test có thể dùng các quyền **mô phỏng và read-only assertions**:

- Stub privileged helper đếm số lần được gọi.
- Với invalid config, stub **không** được gọi.
- Với valid config, stub nhận một enum/action có kiểm soát.
- Chạy build/test identity không có quyền ghi directory production.
- Kiểm tra launcher không yêu cầu admin/root trong happy path không cần thiết.
- Review policy xem deploy job chỉ chạy trên approved refs.
- Kiểm tra artifact không được deploy trước approval.

Không cần chạy `sudo`, `RunAs` hoặc sửa file hệ thống thật để chứng minh parser fail trước side effects.

### 43.1. Ma trận các ca permission

| Ca | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| P01 | Unprivileged build | Không cần quyền root. |
| P02 | Config invalid | Không gọi privileged helper. |
| P03 | PR chưa tin cậy | Không được cấp deploy secret. |
| P04 | Deploy chưa approval | Không có hành động privileged. |
| P05 | Deploy approved | Chỉ scoped helper được gọi. |
| P06 | PATH bị workspace kiểm soát | Từ chối executable chưa tin cậy. |
| P07 | Output path ra ngoài vùng cho phép | Từ chối trước khi ghi. |
| P08 | Trusted helper trả nonzero | CI báo fail và giữ diagnostics đã redacted. |

## 44. Kiểm thử nguồn cấu hình và precedence

Các ca quan trọng:

| Ca | Nguồn config | Kỳ vọng |
| --- | --- | --- |
| C01 | Thiếu optional mode | Dùng default đã ghi trong contract. |
| C02 | Empty mode | Default hoặc lỗi **theo policy**, không đoán. |
| C03 | Mode typo `prdo` | Reject invalid, không tự chuyển `dev`. |
| C04 | CLI override field thường | Theo precedence đã định. |
| C05 | PR config yêu cầu production deploy | Reject/gate bằng protected policy. |
| C06 | Config path từ workspace không tin cậy | Không `source`/eval. |
| C07 | Extra unknown key nhạy cảm | Từ chối nếu schema strict. |
| C08 | Config file bị thay giữa check và open | Xử lý race theo thiết kế. |
| C09 | Environment flag chứa `"false"` | Parse false, không dựa nonempty. |
| C10 | Secret reference ngoài scope | Không truy xuất chỉ vì config yêu cầu. |

### 44.1. Không dùng test với quyền rộng

Một script có thể pass C01–C04 dưới quyền root, nhưng điều đó **không xác minh quyền tối thiểu**. Tách tests về business config logic khỏi tests về launcher/identity/trust boundary.

## 45. Static review: đi theo luồng dữ liệu thay vì grep đơn lẻ

Một quy trình có thứ tự:

1. Đọc launcher/scheduler/CI context mà reviewer được phép truy cập.
2. Xác định entrypoint Bash/PowerShell/CMD, version và profile mode.
3. Phân loại config sources và ai có quyền sửa.
4. Đánh dấu secret sources và nơi chuyển đổi thành plaintext.
5. Theo flow đến stdout/stderr/log/argv/file/artifact/network.
6. Tìm `eval`, dynamic shell command và subprocess creation.
7. Xác định quyền khi mỗi sink được gọi.
8. Xem PATH/module/loader paths và file ownership.
9. Xem error handling, cleanup và exit status propagation.
10. Tạo ma trận ca kiểm thử, ưu tiên đường lỗi.
11. Đề xuất fix nhỏ nhất, ghi residual risk.
12. Chỉ chạy dynamic tests trong sandbox phù hợp.

### 45.1. Tìm theo pattern có chọn lọc

Trong source được phép review, có thể tìm những terms như:

```text
set -x
bash -x
eval
source
sudo
sudo -E
Invoke-Expression
Start-Process
-Verb RunAs
Write-Host
DEPLOY_TOKEN
BASH_ENV
PSModulePath
```

Đây là **danh sách gợi ý**, không phải bằng chứng một dòng chứa từ khóa tự là bug. Một comment `# do not use eval` cũng match scanner. Cần đọc ngữ cảnh và data flow.

### 45.2. Không hiển thị mọi kết quả lên chat/log mở

Nếu source có secret thật, tìm kiếm nên diễn ra trong môi trường được cấp quyền, kết quả redacted. Không sao chép cả file `.env` hoặc các dòng nhạy cảm lên kênh không được phê duyệt chỉ để lấy review feedback.

## 46. Công cụ hỗ trợ và giới hạn của chúng

| Nhóm | Ví dụ | Điều không thể chứng minh một mình |
| --- | --- | --- |
| Bash syntax | `bash -n` | Không chứng minh secret không leak. |
| Shell static analysis | ShellCheck (nếu cài). | Không biết hết trust của config/CI. |
| PowerShell static analysis | PSScriptAnalyzer (nếu cài). | Không biết đầy đủ identity và remote permissions. |
| Secret scanning | Scanner pattern/entropy. | Không tìm được mọi credential; có false positives. |
| Dependency scanning | SBOM/vulnerability checks. | Không chứng minh PATH resolution/runtime state. |
| Unit tests | Parser/validator tests. | Không thay end-to-end privilege tests. |
| Integration tests | CI process/OS-specific tests. | Không chắc phản ánh production policy/permissions. |
| Runtime audit | Authorized process/file/network telemetry. | Có thể chứa dữ liệu nhạy cảm, cần bảo vệ. |

**Không cài tool mới trong production runner theo phản xạ.** Chọn version/source được tin cậy, tách privileges và ghi lại kết quả.

## 47. Mức độ phát hiện và cách ưu tiên sửa

Một rubric tham khảo:

| Mức | Ví dụ phát hiện | Hành động gợi ý |
| --- | --- | --- |
| **Critical** | PR không tin cậy có thể chạy code với production deployment secret và quyền ghi production. | Chặn merge/deploy, xử lý cấp quyền và đánh giá exposure. |
| **High** | Root script `source` config writable bởi user thấp quyền; token được in vào shared CI logs. | Sửa trước release, kiểm tra phạm vi lộ. |
| **Medium** | Tool được tìm bằng PATH không được pin trong job nhạy cảm, hoặc temp file permission không rõ. | Bổ sung controls và tests theo threat model. |
| **Low** | Message error không nhất quán, script có comment khó hiểu nhưng chưa ảnh hưởng bảo mật. | Cải thiện trong chu kỳ bảo trì. |
| **Info** | Khuyến nghị pin runtime/ghi tài liệu precedence. | Ghi để theo dõi. |

Đây là **khung đánh giá**, không phải hệ thống chấm mức độ cố định. Severity thực tế phụ thuộc actor có thể sửa nguồn, quyền của process, exposure path, compensating controls và impact.

### 47.1. Đừng biến mọi best practice thành Critical

Một script test local không có secrets/privileges khác với deploy job root có quyền production. Gắn mức độ có điều kiện và dẫn chứng.

## 48. Tình huống A: PR mở debug và lộ token CI

**Bối cảnh:** workflow test PR có token cấp quyền rộng và script nhận một config flag `DEBUG=true` từ PR để bật xtrace.

**Rủi ro:** PR author có thể làm job in credential hoặc tạo subprocess exfiltrate nếu code chạy với cùng quyền. Chỉ sửa `set -x` chưa đủ nếu toàn bộ PR code vẫn nhận token.

**Phương án xử lý:**

1. Tách build/test PR khỏi job deploy secrets.
2. Hạn chế permissions của token cho test context.
3. Chỉ cấp production credential trong protected deploy stage.
4. Không cho PR config tự bật secret tracing.
5. Dùng dummy token trong negative tests.
6. Nếu có dấu hiệu lộ thực, áp incident response/rotation theo policy.

## 49. Tình huống B: `sudo -E` + PATH trong workspace

**Bối cảnh:** một script gọi privileged tool bằng tên trần, runner PATH có thư mục chứa output build có thể được sửa trước.

**Rủi ro:** executable shadowing/hijacking nếu privileged process thực sự dùng PATH đó và sudo policy không loại đường dẫn nguy hiểm.

**Kiểm tra:**

- Effective sudoers environment handling.
- Executable path nào được gọi và owner/permissions.
- PATH directories và thứ tự.
- Caller có quyền sửa file/link được chọn không?
- Có `BASH_ENV`/module/loader variables liên quan không?

**Sửa:** helper root-owned ở trusted path, môi trường được lọc, input validation, hạn chế sudoers command list và tách stage privilege.

## 50. Tình huống C: `.env` trong repo được `source` dưới root

**Bối cảnh:** file `config/deploy.env` được lấy từ branch PR rồi `source` trong root shell. Reviewer nhìn thấy các dòng `NAME=value` nên nghĩ đây là dữ liệu.

**Rủi ro:** dot-source là shell code execution; input có thể đổi PATH, functions, traps hoặc chạy commands, tùy nội dung.

**Sửa:**

1. Không source config chưa tin cậy.
2. Parse schema data-only.
3. Kiểm tra ownership/immutability của policy config được privileged helper dùng.
4. Validate known keys và values.
5. Không để config bật shell eval hoặc arbitrary executor path.
6. Test malicious-looking strings dưới dạng data, không chạy làm code.

## 51. Tình huống D: PowerShell automation báo thành công giả

**Bối cảnh:** PowerShell script gọi native deploy tool, dùng `$ErrorActionPreference='SilentlyContinue'` và `Write-Host "complete"`, không kiểm tra `$LASTEXITCODE`.

**Rủi ro:** native tool có thể exit 1/3/5, nhưng log vẫn có dòng “complete”; CI nghĩ deploy đạt nếu wrapper không propagate status.

**Sửa:** kiểm tra code ngay sau invocation, map lỗi sang stderr identifiers không chứa secret, `exit` nonzero theo contract. Test helper stub trả các status khác nhau. Không bật log verbose chứa command line secrets.

## 52. Tình huống E: container mount secret và chạy plugin

**Bối cảnh:** app chính cần secret để gọi API, nhưng plugin được load từ workspace có thể đọc cùng environment hoặc mounted secrets directory.

**Rủi ro:** plugin/child nhận quyền rộng hơn chức năng cần. Việc chuyển token từ env sang file mount **không** cô lập được plugin nếu plugin vẫn có quyền đọc file.

**Sửa:** tách container/process identities, filesystem permissions, secret access policy và network restrictions; chỉ cấp secret cho component cần; review plugin code provenance và supply chain.

## 53. Tình huống F: cấu hình ưu tiên sai làm bật production

**Bối cảnh:** hệ có default `DEPLOY_ENV=dev`, nhưng một YAML repo tùy ý override thành `prod`, trong khi CI chỉ kiểm tra biến không rỗng.

**Rủi ro:** nguồn config thấp quyền điều khiển hành động privileged. `prod` là một giá trị hợp lệ về mặt enum nhưng **không được phép** từ nguồn ấy.

**Sửa:** tách validation “đúng giá trị” khỏi authorization “nguồn nào được quyền quyết định”. Dùng protected branch/tag/environment approvals hoặc policy token scope; reject override từ PR.

## 54. Mẫu báo cáo review cho mỗi phát hiện

Một phát hiện đủ để người khác hành động nên gồm:

| Trường | Mục cần ghi |
| --- | --- |
| ID và severity | Ví dụ `SR-008`, High theo rubric đã giải thích. |
| File/đoạn code | Đường dẫn và dòng được phép trích dẫn; redacted nếu chứa secret. |
| Hành vi hiện tại | Nêu cụ thể nguồn → biến đổi → sink. |
| Trust boundary | Ai có thể kiểm soát input, process chạy quyền gì. |
| Hệ quả | Secret leak, injection, privilege expansion, incorrect config. |
| Điều kiện | Launcher/CI/sudo policy nào cần đúng để khai thác. |
| Evidence | Static flow, test sandbox hoặc policy readback; không in token. |
| Proposed fix | Hành động nhỏ, đúng tầng, có owner. |
| Test hồi quy | Số ca/các assertions status, stderr, no side effects. |
| Residual risk | Những rủi ro nằm ngoài phạm vi bản sửa. |
| Trạng thái | Open, mitigated, accepted-with-approval, verified. |

### 54.1. Phân biệt suy đoán với quan sát

Viết “`sudo -E` **có thể** giữ PATH của caller nếu sudoers policy cho phép; cần xác minh effective environment” thay vì “`sudo -E` luôn giữ mọi biến và script chắc chắn bị hijack”.

Viết “`echo` có luồng log token trong source” thay vì khẳng định token đã xuất hiện trong production logs nếu chưa có chứng cứ đó.

## 55. Checklist review bí mật

- [ ] Đã liệt kê secret sources, không chỉ literal password trong source?
- [ ] Có credential nào nằm trong CLI arguments hoặc URL query?
- [ ] Script có in toàn bộ environment/process metadata?
- [ ] Có `set -x`, `bash -x`, PowerShell tracing/transcript debug không?
- [ ] Secret có thể vào stdout/stderr khi error không?
- [ ] Có log/error dump nguyên config/exception với secret?
- [ ] Có temporary files/backup/artifact/cache giữ secret?
- [ ] Có child/plugin nào nhận secret nhưng không cần?
- [ ] Có dùng token giả để test log leak và error paths?
- [ ] Có kiểm soát secret manager permissions, TTL/rotation?
- [ ] Có phân loại suspected real leak và incident response?
- [ ] Có tránh dán secret vào issue/chat khi review?

## 56. Checklist review đặc quyền

- [ ] Biết OS account, service identity và remote/cloud principal?
- [ ] Có root/admin token trước khi vào script không?
- [ ] Lệnh nào thực sự cần quyền cao?
- [ ] Có chạy cả workflow qua `sudo`/UAC không cần thiết?
- [ ] Có dùng `sudo -E` hoặc inherited env không kiểm soát?
- [ ] `sudoers`, CI permissions, IAM/RBAC được review đúng bối cảnh?
- [ ] Privileged helper path có thuộc nguồn tin cậy?
- [ ] PATH/module/loader paths có writable thấp quyền không?
- [ ] Input path/file permissions/symlink/race được xét?
- [ ] Invalid config có bị chặn trước privileged side effects?
- [ ] PR/untrusted code có tiếp cận deploy identity/secrets không?
- [ ] Có approval/rollback và artifact provenance khi deploy?

## 57. Checklist review nguồn cấu hình

- [ ] Đã biết mọi nguồn CLI/env/file/profile/CI/secret manager?
- [ ] Có ghi precedence tường minh?
- [ ] Có tách precedence khỏi authorization?
- [ ] Ai được sửa từng nguồn và nguồn nào đã pin/review?
- [ ] Có dùng `source`, dot-source, `eval`, `Invoke-Expression` cho config?
- [ ] Có schema data-only và known keys?
- [ ] Missing/empty/blank/invalid có policy riêng?
- [ ] Boolean `"false"` được parse thành False đúng?
- [ ] Giá trị sai enum có bị reject thay vì default mù quáng?
- [ ] Có field nhạy cảm cho phép nguồn thấp quyền override?
- [ ] Có path traversal/symlink/option injection ở config values?
- [ ] Có tạo config snapshot trước khi dùng không?
- [ ] Có test launcher effective environment trên CI/scheduler/SSH/container?
- [ ] Có ghi rõ version Bash/PowerShell/CMD và startup flags?

## 58. Bài thực hành A–Z

### Bài A — Xây threat model

Vẽ luồng `PR config → CI runner → Bash → sudo → helper → logs`. Với mỗi cạnh, nêu principal và dữ liệu nào có thể đi qua, rồi đánh dấu ba trust boundaries quan trọng nhất.

### Bài B — Nhận diện secrets

Cho danh sách: signing key, SHA-256 checksum, access token, deployment hostname, credential URL, UUID test. Phân loại secret, sensitive config và public data; trường hợp nào cần xác minh thêm?

### Bài C — Đường lộ token

Một script nhận `TOKEN` qua argv, truyền cho tool rồi in `echo done`. Liệt kê ít nhất bốn nơi token có thể lộ dù `echo done` không in token.

### Bài D — `set -x`

Khi một script bật xtrace, vì sao tắt ở cuối không xóa log đã lộ? Thiết kế test với marker `demo-only-NOT-A-SECRET`.

### Bài E — Environment inheritance

CI job có secret, sau đó gọi build plugin không cần secret. Tại sao plugin có thể đọc token? Đề xuất child environment allowlist và một assertion kiểm tra.

### Bài F — Secret file

So sánh secret environment với file permission-restricted và secret manager. Mỗi cách có tradeoff nào về process access, artifacts, symlink và rotation?

### Bài G — Shell history

Vì sao thêm dấu cách đầu command không phải biện pháp bảo mật portable cho token? Nêu hành động cần làm nếu nghi token từng xuất hiện trong history/logs.

### Bài H — `.env` như dữ liệu hay code

Giải thích vì sao `source ./config.env` là code execution. Đề xuất data-only parser với schema và tách config thấp quyền khỏi chính sách deploy production.

### Bài I — Precedence

Ứng dụng đặt CLI > ENV > file > default. ENV có `OUTPUT_DIR=` và file có `OUTPUT_DIR=/tmp/demo`. Hai chính sách effective config có thể khác gì? Test thế nào?

### Bài J — Authorization khác validation

`DEPLOY_ENV=prod` là enum hợp lệ. Vì sao vẫn có thể bị từ chối khi do PR YAML yêu cầu? Chứng minh cần kiểm tra nguồn quyền, không chỉ giá trị.

### Bài K — Bash quoting

Một helper Bash có biến `$output_file` chứa spaces. So sánh `tool --out $output_file`, `tool --out "$output_file"` và mảng `args`. Quoting đã đủ bảo vệ option injection chưa?

### Bài L — `eval`

Đọc một đoạn script ghép config string vào `eval`; hãy đề xuất dispatch table các actions hợp lệ. Vì sao regex “lọc ký tự nguy hiểm” không thay được việc bỏ shell parser thứ hai?

### Bài M — PATH hijacking

Trong CI PATH có thư mục repo writable đứng trước binary trusted. Điều gì xảy ra nếu privileged step gọi tool bằng tên trần? Những thuộc tính path/owner cần xác minh?

### Bài N — `BASH_ENV` và `PSModulePath`

Một noninteractive Bash và một PowerShell job có thể nạp code thông qua những cơ chế nào? `--noprofile --norc`/`-NoProfile` đã là sandbox chưa?

### Bài O — `sudo -E`

Vì sao `sudo -E` không thể được coi là luôn giữ mọi biến hoặc luôn xóa mọi biến? Cần xem policy nào và thiết kế privileged helper ra sao?

### Bài P — Least privilege

Một workflow parse YAML, chạy tests, build artifacts và ghi một system-owned config file. Chỉ bước nào có thể cần elevated privilege? Thiết kế tách stage.

### Bài Q — Temp file

Một script privileged tạo `/tmp/credentials.txt` bằng tên cố định. Phân tích rủi ro permissions, symlink precreation, backup, cleanup và cải thiện bằng API temp file độc nhất.

### Bài R — PowerShell secret scope

Phân biệt `$env:API_TOKEN`, `$token` và `PSCredential`. Tại sao chuyển token từ environment sang `$token` không tự loại token khỏi child environment?

### Bài S — SecureString

Một review comment nói “dùng SecureString nên token chắc chắn đã được mã hóa và không thể lộ”. Hãy phản biện bằng các giới hạn theo platform và bước chuyển plaintext/argv.

### Bài T — PowerShell dynamic command

Một script ghép `$env:TARGET` vào `Invoke-Expression`. Viết phương án parse enum và truyền arguments cho executable trusted mà không biến user input thành PowerShell code.

### Bài U — CMD delayed expansion

Một batch đưa secret chứa `!` qua `cmd /c` và bật delayed expansion. Vì sao payload có thể bị biến đổi? Làm cách nào tránh phụ thuộc CMD string parsing?

### Bài V — CI PR workflow

Thiết kế pipeline tách test PR không có deploy secrets và deploy sau protected approval. Định nghĩa test đảm bảo PR code không nhận privileged token.

### Bài W — Container identity

Một container dùng secret mount nhưng plugin có cùng quyền đọc volume. Vì sao thay environment secret thành file mount chưa đủ? Đề xuất isolation.

### Bài X — Git history

Secret được commit rồi xóa ở HEAD. Vì sao vẫn phải đánh giá rotation và artifact exposure? Liệt kê việc không nên tự làm khi chưa có quyền xử lý incident.

### Bài Y — Phân loại severity

Với ba findings: `set -x` trong local test không secrets, `source` config writable thấp quyền dưới root, và default value `APP_COLOR=blue` không rõ precedence. Gắn severity có điều kiện và nêu bằng chứng cần bổ sung.

### Bài Z — Dự án review tổng hợp

Bạn được giao review một Bash deploy script và một PowerShell automation từ cùng hệ. Không có quyền thực hiện production deploy. Hãy lập kế hoạch:

1. Xác định launcher, shell/engine version, UID/Windows token và cloud identity.
2. Vẽ secret sources và sinks qua stdout/stderr/argv/env/file/network.
3. Kiểm tra tracing, debug logs, CI artifacts, transcript và history risks.
4. Ghi nguồn config và quyền sửa của mỗi nguồn.
5. Xác định precedence, missing/empty semantics và privileged-field authorization.
6. Tìm dynamic code execution (`source`, `eval`, `Invoke-Expression`, `sh -c`).
7. Kiểm tra PATH/module/loader paths và executable identity.
8. Kiểm tra sudoers, approval gates, CI token permissions và process inheritance.
9. Đề xuất refactor fail-before-side-effects.
10. Dùng marker secret giả, tạo negative tests không lộ token.
11. Kiểm tra stderr/exit status và không có privileged calls trên invalid config.
12. Dựng report có severity, điều kiện, bằng chứng đã redacted và residual risks.
13. Chỉ mark PASS ở runtime đã chạy; những quyền/policies chưa xác minh phải ghi cần kiểm chứng.
14. Không rewrite Git history hoặc rotate credential thật nếu chưa có quy trình/ủy quyền tương ứng.

**Tiêu chí PASS:** review nêu được **dòng dữ liệu từ nguồn tới sink, quyền thực tế khi dùng dữ liệu và authority của nguồn cấu hình**, không chỉ liệt kê từ khóa nguy hiểm. Mọi fix có thể được kiểm chứng bằng tests trong sandbox không secrets; mọi nghi ngờ exposure được phân loại và chuyển đúng người phụ trách.

## 59. Bản đồ ôn tập trước khi kết luận

| Tình huống | Câu hỏi quyết định | Hướng xử lý |
| --- | --- | --- |
| Token được in vào logs | Token đi qua stream/trace nào? | Không log value; xử lý exposure theo policy. |
| Script cần root | Lệnh nào thực sự cần elevated rights? | Tách helper scope nhỏ. |
| `.env` từ PR | Đây là dữ liệu hay shell code? | Parse data-only, giới hạn authority. |
| `sudo -E` | Env nào được giữ theo policy? | Allowlist, trusted executable. |
| PowerShell `Invoke-Expression` | Input nào thành code? | Bỏ dynamic shell parse. |
| PATH do workspace ảnh hưởng | Binary nào được chọn? | Trusted path/permissions. |
| Secret env ở CI | Child nào nhận được? | Split jobs, scope identity/secrets. |
| Invalid config | Có fail trước side effects không? | Validate all inputs trước khi nâng quyền. |
| Empty vs missing | Default có che lỗi không? | Contract rõ và negative tests. |
| Secret đã commit | Có còn ở history/artifacts không? | Incident response, rotation theo policy. |
| Job báo xanh dù lỗi | Exit status có bị che không? | Capture native/shell status đúng lúc. |

## 60. Kết luận

Review một script an toàn không dừng ở việc syntax đúng, quote đủ hay linter xanh. Người review phải **biết ai kiểm soát dữ liệu, dữ liệu có đi vào nơi thực thi hay log bí mật không, và process tại đó có quyền gì**. Từ đó mới quyết định xem code cần parse data thay vì `source`, bỏ dynamic shell strings, giới hạn inherited environment, tách build và deploy, hạ quyền process, bảo vệ secret files, sửa error handling hay thay authorization policy.

Bài đã đưa ra phương pháp review có cấu trúc, ví dụ Bash và PowerShell chưa an toàn cùng thiết kế sửa có giới hạn, ma trận kiểm thử secrets/permissions/config, các tình huống CI, sudo, container, SSH, temp files và Git history, cùng checklist và bài tập A–Z. Mục tiêu là tạo ra **một báo cáo có bằng chứng và phép thử tái lập được**, không phỏng đoán hoặc thay đổi hệ thống quá mức.

**Kết quả cần đạt:** người học kiểm tra được **bí mật, đặc quyền và nguồn cấu hình** trước khi duyệt script; theo dõi data flow từ nguồn đến log/argv/env/child/files/network, phân loại quyền root/admin/cloud identity, phân biệt precedence với authorization, xem xét `PATH`, `sudo -E`, `BASH_ENV`, PowerShell modules, CI secrets và config files, đề xuất least-privilege refactor, chạy test với dữ liệu giả và ghi nhận rủi ro còn lại theo bằng chứng, không làm lộ thông tin hoặc tự ý thao tác production.
