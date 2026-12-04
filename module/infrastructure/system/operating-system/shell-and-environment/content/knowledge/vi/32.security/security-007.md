# Bí mật trong đối số, môi trường, lịch sử và log

Một lệnh chạy thành công chưa chắc đã chạy an toàn. Token API, mật khẩu, private key, cookie hoặc chuỗi kết nối cơ sở dữ liệu có thể vô tình xuất hiện trong **đối số tiến trình**, **biến môi trường**, **lịch sử shell**, **log debug**, bản ghi CI hoặc file tạm. Khi secret đã đi vào những nơi này, xóa dòng lệnh khỏi terminal không đồng nghĩa mọi bản sao đã biến mất.

Trong chương **Bảo mật** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này tập trung vào vòng đời của bí mật khi làm việc với shell, script và chương trình con. Mục tiêu là hiểu dữ liệu được truyền qua đâu, ai có thể quan sát, cách giới hạn phạm vi và cách xử lý khi một secret đã bị lộ.

> **Nguyên tắc thực hành:** mọi tên như `DEMO_TOKEN`, `API_SECRET` và giá trị trong ví dụ đều là placeholder, không phải thông tin xác thực thật. Không nhập secret thật vào command line, ví dụ, chat, source code hoặc log để thử. Nếu nghi ngờ credential đã lộ, hãy thu hồi/rotate theo quy trình của hệ thống sở hữu credential.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện các bề mặt làm lộ secret trong **argv, process inspection, environment, shell history, terminal transcript, tracing, logs và crash dumps**.
- Giải thích vì sao quoting và escaping chỉ bảo vệ ranh giới cú pháp, **không làm secret trở nên bí mật**.
- Phân biệt biến shell, process environment, đối số chương trình, stdin, file descriptor và file cấu hình.
- Hiểu process con có thể kế thừa environment và tại sao việc đặt secret vào environment không phải một secret store.
- Nhận diện cách Bash, Zsh, Fish, CMD và PowerShell lưu lịch sử hoặc ghi transcript.
- Tắt/giới hạn các chế độ debug có thể in giá trị đã mở rộng, đặc biệt `set -x`, PowerShell tracing và CI shell tracing.
- Thiết kế logging có cấu trúc, redaction theo trường dữ liệu và retention phù hợp.
- Cấp secrets bằng secret manager, OS credential store, CI secret integration hoặc workload identity theo phạm vi tối thiểu.
- Chọn phương thức truyền dữ liệu nhạy cảm ít lộ hơn cho một process hoặc job cụ thể.
- Biết giới hạn của stdin, pipe, file tạm, `chmod 600` và `SecureString`.
- Phản ứng khi secret đã xuất hiện trong history/log/artifact: thu hồi, thay mới, kiểm tra sử dụng và xử lý bản sao.

## 2. Secret là gì và vì sao cần bảo vệ?

**Secret** là dữ liệu mà người không được phép biết hoặc sử dụng có thể gây thiệt hại nếu lấy được. Ví dụ:

| Loại | Ví dụ | Rủi ro khi bị lộ |
| --- | --- | --- |
| Mật khẩu | Mật khẩu tài khoản/service | Đăng nhập trái phép |
| API token | Token gọi dịch vụ | Sử dụng API hoặc tiêu thụ quota trái phép |
| Private key | SSH/TLS/signing key | Giả mạo danh tính hoặc giải mã/ký theo quyền của key |
| Session cookie | Cookie phiên đăng nhập | Chiếm phiên còn hiệu lực |
| Database credential | Username/password/connection string | Đọc, sửa hoặc xóa dữ liệu |
| Cloud credential | Access key, refresh token | Truy cập tài nguyên cloud |
| Signing secret | HMAC/JWT signing key | Giả mạo thông điệp hoặc token |
| Recovery code | Mã khôi phục | Vượt qua một số bước xác minh |

Không phải mọi giá trị cấu hình đều là secret. Hostname, port, tên môi trường hoặc đường dẫn có thể không cho phép xác thực, nhưng vẫn có thể là **thông tin nội bộ**. Phân loại dữ liệu theo chính sách của tổ chức; không coi một giá trị “không phải password” là luôn được phép công khai.

### 2.1. Ba thuộc tính quan trọng

- **Confidentiality (bí mật):** chỉ chủ thể được phép mới đọc được.
- **Integrity (toàn vẹn):** secret không bị thay thế hoặc sửa trái phép.
- **Availability (khả dụng):** người/ứng dụng được phép có thể lấy và sử dụng secret khi cần.

Một biện pháp bảo vệ chỉ giữ bí mật nhưng làm ứng dụng không thể lấy credential khi chạy cũng chưa giải quyết đầy đủ bài toán vận hành. Cần cân bằng bảo vệ, khả năng cấp phát, luân chuyển và thu hồi.

### 2.2. Secret có vòng đời

```text
Tạo/cấp phát
    |
    v
Lưu trong secret manager / OS store
    |
    v
Cấp quyền cho đúng user / job / process
    |
    v
Ứng dụng sử dụng trong thời gian ngắn
    |
    v
Thu hồi / rotate / hết hạn
    |
    v
Xử lý bản sao, logs và artifacts theo policy
```

Secret cần được bảo vệ từ lúc tạo đến khi hết hạn và cả các bản sao đã phát sinh. Chỉ xóa biến khỏi shell không xóa credential trong log, history, file cấu hình, backup hoặc artifact.

## 3. Các bề mặt làm lộ secret

Một secret có thể đi qua nhiều tầng:

```text
Người dùng / secret manager
          |
          v
Shell command line  ------> Shell history
          |
          v
Executable argv    ------> Process inspection / audit
          |
          +----> Environment ------> Child process inheritance
          |
          +----> stdin / pipe ------> Receiver / debug capture
          |
          +----> File descriptor / temp file
          |
          v
Application / build tool
          |
          +----> Debug tracing / transcript
          +----> Application logs
          +----> CI logs / artifacts / crash dump
```

Mỗi mũi tên là một cơ hội để dữ liệu bị sao chép, ghi lại, kế thừa hoặc truy cập bởi chủ thể khác. **Không có một cách truyền duy nhất tự động an toàn trong mọi threat model.**

### 3.1. Command line và arguments

Ví dụ **không nên làm**:

```bash
# PHẢN DIỆN: không đặt secret thật trong argument.
some-client --token "DEMO_TOKEN_VALUE"
```

Secret có thể xuất hiện trong:

- Danh sách process/command line như `ps`, công cụ quản trị process hoặc giao diện Task Manager.
- Audit records, process accounting, telemetry, endpoint security hoặc công cụ giám sát.
- Shell tracing, CI command echo, exception messages hoặc log của wrapper.
- Process launch records và crash diagnostics.

Khả năng người khác đọc được command line phụ thuộc OS, quyền, namespace, cấu hình và công cụ quan sát. Trên một số hệ, người dùng cùng tài khoản hoặc chủ thể có quyền cao có thể đọc được; trên hệ khác có cơ chế hạn chế. **Không dựa vào việc “máy của tôi không hiện ở ps” để kết luận an toàn.**

### 3.2. Quoting không che giấu arguments

```bash
# Dấu nháy giữ token thành một argument, nhưng không che nó khỏi process inspection.
some-client --token "$DEMO_TOKEN"
```

Quote giúp shell giữ đúng ranh giới đối số và tránh word splitting/globbing. Sau khi gọi executable, chương trình vẫn nhận giá trị trong **argv**. Secret có thể bị quan sát qua command line hoặc ghi log bởi tool.

### 3.3. Environment variables

```bash
export DEMO_TOKEN='placeholder-only'
some-client
```

Biến môi trường không tự xuất hiện trong command line, nhưng process con thường **kế thừa environment được truyền khi khởi chạy**. Secret có thể đi vào:

- Child process không thực sự cần credential.
- Diagnostic output, process inspection hoặc crash dump.
- Build/test scripts, plugins, hooks và subprocesses.
- Container metadata, job configuration hoặc công cụ `inspect`.

Environment variables hữu ích cho cấu hình runtime, nhưng không phải **kho bí mật chuyên dụng**. Hãy giới hạn tập biến truyền cho child và dùng secret manager/credential provider khi hệ thống hỗ trợ.

### 3.4. Shell history

Shell có thể lưu command đã nhập để dùng lại. Nếu người dùng gõ secret literal vào dòng lệnh, nó có thể nằm trong history file, đồng bộ dotfiles, backup hoặc hệ thống quản lý cấu hình.

### 3.5. Logs và tracing

Ngay cả khi secret không nằm trong argv/history, một wrapper có thể in:

- Toàn bộ environment.
- Arguments trước khi gọi tool.
- HTTP headers hoặc connection strings.
- Request/response body.
- Lệnh đã được mở rộng khi shell debug.
- Exception chứa URL hoặc thông tin xác thực.

Log có thể được chuyển đến log aggregator, SIEM, hệ thống hỗ trợ, ticket, dashboard hoặc retention archive. **Redact sau khi log đã được phát tán không đảm bảo thu hồi được mọi bản sao.**

## 4. Arguments: cách lộ và cách thiết kế thay thế

Một executable nhận arguments dưới dạng chuỗi/đối số do runtime cung cấp. Nếu secret được truyền bằng option như `--password`, nó trở thành dữ liệu của **command invocation**.

### 4.1. Không truyền mật khẩu/token trực tiếp

Tránh:

```text
client --password ACTUAL_PASSWORD
client --api-key ACTUAL_API_KEY
```

Không dùng các biến thể như:

```text
client --password="$PASSWORD"
client --api-key %API_KEY%
```

Việc đặt giá trị trong quotes hoặc tham chiếu biến không thay đổi thực tế rằng **tool nhận secret trong arguments**.

### 4.2. Ưu tiên credential provider hoặc file descriptor được hỗ trợ

Thứ tự ưu tiên phụ thuộc tool, nhưng có thể cân nhắc:

1. API tích hợp **OS credential store/secret manager** hoặc workload identity.
2. Cơ chế credential helper/agent chính thức của tool.
3. Giao diện đọc secret từ **stdin hoặc file descriptor** nếu tool hỗ trợ và không ghi lại nội dung.
4. File cấu hình/credential file với ACL và permissions đúng, nếu tool yêu cầu file.
5. Environment variable có scope hẹp, nếu tool chỉ hỗ trợ cách này và rủi ro được chấp nhận.

Không phải mọi công cụ đều hỗ trợ stdin/FD; không tự bịa option `--password-stdin` cho một tool không có nó. Đọc contract/version của chương trình thực tế.

### 4.3. Secret prompt an toàn hơn nhập trên command line

Một chương trình có thể tự hiển thị prompt ẩn ký tự, lấy credential qua API phù hợp hoặc dùng OS credential provider. Prompt giúp secret không xuất hiện trong command text/history, nhưng vẫn cần xem xét **terminal recording, screen sharing, clipboard manager, keylogger và memory**.

Không nhập password vào prompt giả mạo của script chưa được review. Xác minh chương trình và endpoint trước khi nhập.

### 4.4. URL chứa credentials đặc biệt dễ bị log

Tránh:

```text
https://username:password@example.invalid/path
https://service.invalid/path?access_token=SECRET
```

URL có thể được ghi trong browser history, proxy logs, server access logs, referrer, exception, telemetry và command line. **Không đặt password/token trong URL query hoặc user-info** nếu giao thức/tool có phương án header hoặc credential provider an toàn hơn.

## 5. Environment variables: tiện cho cấu hình, không phải secret vault

Environment được truyền cho process khi khởi chạy. Trên Unix-like systems, shell đánh dấu biến export để child nhận; trên Windows, process nhận environment block theo API/launcher. Sau khi tạo, process có environment riêng và việc thay biến trong parent không tự cập nhật các process đã chạy.

### 5.1. Biến export được kế thừa

```bash
# Bash/Zsh: chỉ minh họa với giá trị giả.
DEMO_MODE='test'
export DEMO_MODE
some-command
```

Nếu `some-command` tạo thêm child process, các process con đó có thể tiếp tục kế thừa `DEMO_MODE` tùy cách launcher truyền environment. Nếu `some-command` không cần biến này, nó vẫn có thể nhận dữ liệu thừa.

### 5.2. Chỉ truyền allowlist cho child

Nếu công cụ hỗ trợ, hãy xây một environment tối thiểu cho đúng child thay vì sao chép toàn bộ secrets từ shell:

```bash
# Minh họa trên Unix; chỉ truyền biến được chọn.
env -i PATH='/usr/bin:/bin' DEMO_MODE='test' some-command
```

`env -i` khởi chạy command với environment được làm sạch rồi thêm các biến được nêu. Điều này có thể làm mất `HOME`, locale, temp directory, certificate settings hoặc biến cần thiết khác; phải **xác định allowlist theo runtime**, không copy máy móc. `DEMO_MODE` là giá trị giả, không phải credential.

Trong ứng dụng Python/Node.js, API spawn có thể nhận mapping environment riêng. Thiết kế này giúp tránh thay đổi process-wide environment và tránh truyền tất cả biến của parent sang mọi child.

### 5.3. PowerShell Process/User/Machine scope

Trên Windows, cần phân biệt:

```powershell
# Chỉ đọc một biến giả trong process hiện tại:
[Environment]::GetEnvironmentVariable('DEMO_MODE', 'Process')
[Environment]::GetEnvironmentVariable('DEMO_MODE', 'User')
[Environment]::GetEnvironmentVariable('DEMO_MODE', 'Machine')
```

`Process` là môi trường của process hiện tại; `User`/`Machine` là các nguồn cấu hình bền vững theo OS. Ghi secret vào `User` hoặc `Machine` có thể làm credential tồn tại lâu, được process khác nạp trong tương lai hoặc được công cụ quản trị đọc. Không dùng persistent environment làm secret store.

### 5.4. `setx` không phải secret manager

`setx` ghi biến môi trường bền vững cho các phiên sau; nó không làm biến mất secret khỏi command history, command line hoặc các log đã tạo. Ngoài ra, đặt giá trị nhạy cảm qua command argument cho `setx` vẫn có thể làm lộ nó trong process command line/telemetry.

Không ghi password/token thật vào `setx`, Registry, `.bashrc`, `.zshrc`, `config.fish`, PowerShell profile hoặc file khởi động tương tự để “tự động đăng nhập”.

### 5.5. Container environment cũng có thể bị inspect

Biến environment cấu hình khi tạo container có thể xuất hiện trong metadata/config inspect, orchestration API hoặc diagnostics tùy nền tảng và quyền. Tránh đặt secrets dài hạn trong image `ENV`, Dockerfile, build arguments hoặc manifests được chia sẻ rộng rãi. Dùng secrets integration/mount hoặc workload identity do runtime hỗ trợ.

### 5.6. Environment vẫn có thể lộ qua dump hoặc diagnostics

Process environment có thể được thu vào crash dump, support bundle, memory snapshot hoặc log debug. Hạn chế ai có quyền đọc dump/artifacts; đặt retention phù hợp và không tải chúng lên nơi chia sẻ nếu chưa đánh giá nội dung nhạy cảm.

## 6. Shell history: đừng gõ secret vào command

Shell history được thiết kế để ghi nhớ lệnh. Các cơ chế lọc history chỉ là **tiện ích**, không phải kiểm soát bảo mật đáng tin cậy.

### 6.1. Bash history

Bash có thể lưu commands trong biến `HISTFILE` khi shell kết thúc hoặc theo cơ chế append/configuration. Các options như `HISTCONTROL=ignorespace`, `ignoredups`, `HISTIGNORE` có thể thay đổi command được ghi, nhưng:

- Không bảo vệ khỏi terminal recording, shell tracing, audit hoặc log của chương trình.
- Một số command có thể đã được ghi/đồng bộ ở nơi khác trước khi bạn xóa history.
- Nhiều phiên shell có thể append history theo thời điểm và gây khác biệt.
- Người dùng có thể quên dấu space hoặc shell không bật option tương ứng.

**Không đặt secret vào command rồi trông chờ leading space để tránh history.**

### 6.2. Zsh history

Zsh có thể dùng `HISTFILE`, `SAVEHIST`, `HISTSIZE` và extended history với timestamp/duration tùy cấu hình. Tắt hoặc xóa một mục trong history không thu hồi log ở terminal emulator, sync service, backup hay process audit.

### 6.3. Fish history

Fish có cơ chế lưu lịch sử riêng, thường ở thư mục cấu hình của user. Không giả định biến Bash `HISTFILE` hoặc `HISTCONTROL` điều khiển Fish. Fish history cũng không phải nơi lưu secrets.

### 6.4. PowerShell và PSReadLine

PowerShell trên nhiều cấu hình dùng **PSReadLine** để lưu history tương tác. File lịch sử có thể nằm trong profile người dùng và được giữ lại giữa các phiên. `Clear-History` không nhất thiết xóa file PSReadLine history; đây là hai lớp khác nhau.

Không gõ:

```powershell
# PHẢN DIỆN: giá trị thật có thể được lưu trong command history.
some-command -Token 'ACTUAL_SECRET'
```

Nếu command cần credential, ưu tiên credential provider hoặc prompt/secret store tích hợp của tool.

### 6.5. CMD và các terminal emulator

CMD có lịch sử tương tác theo phiên (ví dụ `doskey /history` khi được dùng), nhưng terminal emulator, IDE, remote console hoặc công cụ ghi phiên có thể lưu input/output theo cách riêng. Không thể suy rằng “CMD không có file history mặc định” nghĩa là secret đã an toàn.

### 6.6. Xóa history sau khi lỡ nhập không đủ

Nếu secret đã bị nhập vào prompt, hãy coi nó có thể đã bị sao chép. **Rotate/revoke credential trước**, rồi xử lý các nơi lưu history/log theo chính sách. Không chỉ xóa file history và kết luận sự cố đã được khắc phục.

## 7. Shell tracing, verbose mode và transcript

Các chế độ debug hữu ích khi tìm lỗi nhưng có thể in **lệnh sau expansion** hoặc nội dung nhạy cảm.

### 7.1. Bash/Zsh `set -x`

```bash
# Ví dụ không chứa secret: bật tracing sẽ in command trước khi thực thi.
set -x
printf 'diagnostic\n'
set +x
```

Khi một lệnh tham chiếu biến nhạy cảm, trace có thể hiển thị giá trị đã mở rộng. Bash có `BASH_XTRACEFD` và `PS4` để điều khiển nơi/format trace, nhưng redirect trace sang file khác **không làm nó an toàn tự động**. Zsh có các options/xtrace settings riêng.

Không chạy `bash -x`, `zsh -x` hoặc `set -x` trong job có secrets nếu chưa có kế hoạch redact và kiểm soát log.

### 7.2. PowerShell tracing và verbose output

PowerShell có `Set-PSDebug -Trace` và nhiều cmdlet/module có `-Verbose`, `-Debug`, `Start-Transcript`. Những công cụ này có thể ghi câu lệnh, tham số, output và dữ liệu môi trường. `Start-Transcript` hữu ích cho audit, nhưng phải áp dụng chính sách về **secret redaction, nơi lưu, ACL và retention**.

Không bật transcript toàn phiên một cách mặc định nếu người dùng có thể nhập password/token hoặc xử lý dữ liệu nhạy cảm.

### 7.3. CI shell tracing

CI pipeline có thể bật tracing qua runner configuration hoặc tùy chọn shell. Ví dụ một số runner hỗ trợ `set -x` hoặc chế độ debug variables. Khi debug:

- Tắt trace trước khi xử lý secrets nếu hệ thống cho phép.
- Tránh echo biến hoặc in command string đã được nội suy.
- Không giả định secret masking bắt được mọi biến thể/encoding/substring.
- Dùng protected logs, retention ngắn và access controls.
- Tạo job thử với **dummy secret** để xác minh behavior trước khi áp dụng.

### 7.4. Verbose không đồng nghĩa redacted

Một tool có thể che trường `Authorization` trong log thông thường nhưng in raw request ở debug mode. Đọc tài liệu về logging/redaction của đúng tool/version; nếu không chắc, dùng **giá trị giả** để thử và không bật debug trên credential thật.

## 8. Logs, telemetry và artifacts

Log thường được sao chép ra khỏi máy chạy ứng dụng: agent thu thập, log aggregator, SIEM, dashboard, ticket, email cảnh báo, object storage và backup. Khi secret xuất hiện trong một log đã phát hành, **không thể coi xóa bản gốc là thu hồi toàn bộ bản sao**.

### 8.1. Không log toàn bộ environment

Tránh:

```bash
# PHẢN DIỆN: có thể in toàn bộ environment, bao gồm credentials.
env
printenv
```

```powershell
# PHẢN DIỆN: có thể hiển thị các biến nhạy cảm.
Get-ChildItem Env:
```

Khi chẩn đoán, kiểm tra **một tên biến cụ thể** hoặc chỉ báo có/không có, không in value:

```bash
# Chỉ báo biến có được đặt, không in giá trị.
if printenv DEMO_TOKEN >/dev/null 2>&1; then
    printf 'DEMO_TOKEN is present\n'
else
    printf 'DEMO_TOKEN is absent\n'
fi
```

```powershell
# Chỉ kiểm tra sự tồn tại trong Process scope.
$present = $null -ne [Environment]::GetEnvironmentVariable(
    'DEMO_TOKEN', 'Process'
)
Write-Output "DEMO_TOKEN present: $present"
```

Ngay cả tên biến cũng có thể tiết lộ thông tin nội bộ trong một số tổ chức. Hãy kiểm tra chính sách trước khi đưa kết quả vào ticket/log.

### 8.2. Log có cấu trúc và allowlist fields

Thiết kế event log chỉ ghi trường cần thiết:

```json
{
  "event": "api_request_failed",
  "service": "demo-worker",
  "environment": "test",
  "request_id": "example-id",
  "status_code": 503,
  "credential_source": "workload_identity"
}
```

Ví dụ **không chứa token, password hoặc Authorization header**. Một allowlist trường có cấu trúc thường an toàn hơn việc ghi raw request/response rồi cố regex redact sau đó.

### 8.3. Redaction phải hiểu dữ liệu

Regex như thay mọi chuỗi trông giống `token=...` có thể bỏ sót:

- Header authorization ở nhiều dạng/viết hoa-thường.
- JSON fields lồng nhau.
- URL user-info/query parameters.
- Base64/URL-encoded values.
- Secrets chia qua nhiều dòng hoặc được cắt/truncate.
- Giá trị có dấu nháy/escape/Unicode.

Redaction nên thực hiện **trước khi log được ghi/phát tán**, theo schema và loại dữ liệu. Dùng tests với dummy secrets để kiểm tra log formatter. Không coi regex đơn lẻ hoặc chức năng masking của CI là bảo đảm tuyệt đối.

### 8.4. Sanitize dữ liệu do người dùng cung cấp

Input có thể chứa CR/LF, ANSI escape hoặc control characters làm giả dòng log, gây log injection hoặc làm hỏng parser. Trước khi ghi input vào log, sanitize/encode đúng định dạng, giới hạn chiều dài và loại bỏ/escape ký tự điều khiển theo policy.

### 8.5. Logs, artifacts và crash dumps có cùng mức nhạy cảm

Các file như:

- Test report, coverage, build artifact.
- Core dump, memory dump, crash report.
- Support bundle, diagnostic archive.
- Shell transcript, terminal recording.
- Package cache, temporary build directory.

có thể chứa environment, arguments, source snippets, file paths, credentials hoặc dữ liệu người dùng. Phân loại, hạn chế ACL, retention và chia sẻ tương tự log.

### 8.6. Tránh log secrets qua exception

Không xây lỗi kiểu:

```text
Authentication failed for URL https://user:password@host/...
```

hoặc:

```text
Request failed; headers={Authorization: Bearer ...}
```

Thay bằng message an toàn như:

```text
Authentication failed for configured credential source; request_id=example-id
```

Giữ thông tin đủ để chẩn đoán (service, error category, request ID) mà không ghi credential hoặc URL có secret.

## 9. stdin, pipe và file descriptor: giảm lộ ở argv nhưng vẫn phải kiểm soát

Truyền secret qua stdin/pipe có thể tránh để nó xuất hiện trong command line, nhưng **không biến dữ liệu thành vô hình**. Process nhận vẫn đọc được nội dung; debug/logging ở receiver có thể ghi lại.

### 9.1. stdin không phải command argument

```bash
# Minh họa với dữ liệu giả, không dùng credential thật.
printf '%s\n' 'dummy-input' | some-command-that-reads-stdin
```

Giá trị đi qua **pipe/stdin** thay vì `argv`. Điều này giảm một loại rò rỉ qua process command line, nhưng vẫn cần kiểm tra:

- Chương trình nhận có echo hoặc log stdin không?
- Wrapper có capture và in input khi lỗi không?
- Pipe có đi qua process khác hoặc CI log collector không?
- Process con có chuyển tiếp dữ liệu không?
- Buffer có được lưu vào file tạm hoặc dump không?

### 9.2. Không nhúng secret literal vào here-document

```bash
# PHẢN DIỆN: secret literal trong script vẫn nằm trong source/history.
some-command <<'END_SECRET'
ACTUAL_SECRET_VALUE
END_SECRET
```

Here-document có thể hữu ích cho input không nhạy cảm, nhưng đặt credential literal vào đó chỉ chuyển nơi lộ từ argv sang **script text, terminal input hoặc file source**. Không đưa secret vào heredoc chỉ để tránh nhìn thấy nó ở process list.

### 9.3. File descriptor riêng

Một số công cụ hỗ trợ nhận dữ liệu qua file descriptor hoặc handle đã mở. Thiết kế này có thể giảm việc ghi secret vào argv và filesystem, nhưng cần:

- Giới hạn process nào được kế thừa descriptor/handle.
- Đóng descriptor ở process không cần.
- Không để descriptor tồn tại lâu hơn cần thiết.
- Xác minh tool thực sự đọc từ descriptor đó, không log giá trị.
- Kiểm soát quyền truy cập và lifecycle của IPC/pipe.

Không giả định mọi tool có `--password-fd`, `--token-fd` hoặc một option tương tự. Chỉ dùng cơ chế được **tài liệu chính thức** hỗ trợ.

### 9.4. PowerShell pipeline và object streams

PowerShell pipeline thường truyền objects giữa cmdlets; khi một object chứa secret, downstream cmdlet có thể serialize, format hoặc log property. Tránh:

```powershell
# PHẢN DIỆN: có thể đưa secret vào formatted output/log.
$credential | Format-List *
```

Chỉ chọn các property không nhạy cảm, và không gọi `ConvertTo-Json`/`Out-String` toàn bộ credential object để debug.

### 9.5. stdin cũng có thể bị tiêu thụ nhầm

Nếu một script vừa đọc stdin vừa gọi child process, child có thể tiêu thụ phần dữ liệu còn lại. Nếu dữ liệu là secret, điều này có thể làm sai protocol hoặc đưa secret đến **nhầm chương trình**. Định nghĩa rõ reader, framing, length limits và process được phép nhận input.

## 10. File tạm và file cấu hình credential

Một số tool chỉ hỗ trợ credential qua file. Khi buộc phải dùng file, cần bảo vệ cả **tạo file, quyền truy cập, đọc, cleanup và backup**.

### 10.1. Không dùng tên file tạm dự đoán được

Tránh:

```bash
# PHẢN DIỆN: tên cố định có thể bị chiếm trước hoặc đọc/ghi nhầm.
secret_file=/tmp/my-secret.txt
```

Tên cố định trong thư mục chia sẻ có thể tạo race condition, symlink attack hoặc vô tình ghi đè dữ liệu khác. Dùng API/tiện ích tạo temporary file an toàn, tạo trong directory được kiểm soát và không dựa vào việc tự ghép PID vào tên file là đủ an toàn.

### 10.2. Permissions và ACL

Trên Unix-like systems, `umask 077` có thể giới hạn quyền mặc định cho file/directory mới trong process:

```bash
# Chỉ áp dụng trong shell/process thử.
umask 077
```

Nếu tool tạo file credential, xác minh **mode thực tế, owner, group, parent directory permissions và ACL**. `chmod 600` có thể là một bước hữu ích trên file do bạn sở hữu, nhưng không phải giải pháp toàn diện: root, cùng user, backup, filesystem snapshot hoặc process có quyền vẫn có thể truy cập.

Trên Windows, dùng ACL theo identity/service account, tránh cấp `Everyone`/broad group và kiểm tra inheritance từ thư mục cha.

### 10.3. Cleanup không đồng nghĩa secure erase

Xóa file tạm sau khi dùng giúp giảm thời gian tồn tại, nhưng không đảm bảo dữ liệu biến mất khỏi SSD, journaling filesystem, snapshots, backup hoặc storage replication. Dùng encryption-at-rest, retention và secret lifecycle phù hợp; không quảng cáo `shred`/overwrite là bảo đảm trên mọi storage.

### 10.4. Nếu phải dùng file credential

Checklist tối thiểu:

1. File được tạo từ secret store hoặc provider đáng tin, không có literal trong repository.
2. Đường dẫn nằm trong directory riêng có quyền hạn chế.
3. Tạo file bằng API an toàn, tránh race/symlink.
4. File permissions/ACL đúng trước khi ghi dữ liệu.
5. Tool được cấu hình đọc đúng file và không echo nội dung.
6. Không đưa file vào artifact, backup ngoài policy hoặc diagnostic bundle.
7. Cleanup khi hoàn tất; nếu credential có nguy cơ lộ, **rotate** thay vì chỉ xóa file.

## 11. Secret manager, credential helper và workload identity

Giải pháp ưu tiên là **không tự lưu secret lâu dài trong shell profile hoặc source code**. Dùng dịch vụ quản lý credential/identity do nền tảng hỗ trợ.

### 11.1. Secret manager

Secret manager thường cung cấp:

- Lưu trữ mã hóa và kiểm soát truy cập.
- Audit ai/ứng dụng nào đã đọc secret.
- Versioning, rotation và expiration.
- Policy theo project/environment/service identity.
- Tích hợp runtime/SDK để lấy secret khi cần.

Ứng dụng vẫn cần tránh in secret sau khi lấy. Secret manager không thể ngăn một chương trình có quyền đọc secret cố tình log nó.

### 11.2. OS credential store/keychain

Windows Credential Manager, macOS Keychain và các credential stores tương ứng có thể giữ thông tin xác thực dưới quyền user/OS. Ưu tiên API/CLI chính thức để truy xuất thay vì tự ghi password vào profile. Cần hiểu user context, unlock/session behavior, access ACL và backup policy.

### 11.3. Credential helper

Một số công cụ như Git có credential helper để tích hợp store/manager. Helper có thể giảm việc nhập password trong từng lệnh, nhưng cần kiểm tra **helper executable, config precedence, scope và nơi lưu**. Không dùng helper không rõ nguồn hoặc helper ghi credential plaintext vào file chia sẻ.

### 11.4. Workload identity và short-lived credentials

Trong CI/cloud, workload identity hoặc token ngắn hạn có thể tránh lưu access key lâu dài. Cấp quyền theo service/job identity, giới hạn audience/scope, thời hạn và resource cần truy cập. Token ngắn hạn vẫn là **secret trong thời gian hiệu lực**: không log, không đưa vào argv và không truyền sang child không cần thiết.

### 11.5. CI secret integration

CI provider có thể cấp secret dưới dạng masked variables, protected variables, mounted file hoặc identity federation. Ưu tiên cơ chế chính thức và:

- Chỉ cấp secret cho job/branch/environment được phép.
- Hạn chế fork/PR không tin cậy tiếp cận secret.
- Tránh in value, kể cả để debug.
- Không lưu secret vào cache/artifact.
- Dùng environment/file scope ngắn, dọn sau job.
- Không dựa vào masking làm lớp bảo vệ duy nhất.

### 11.6. Secret rotation

Khi nghi ngờ lộ:

1. Thu hồi token/key cũ hoặc giảm quyền ngay theo incident policy.
2. Tạo credential mới qua nguồn tin cậy.
3. Cập nhật consumer và kiểm tra hoạt động.
4. Xác minh credential cũ không còn được chấp nhận.
5. Rà soát log/artifacts/history và các bản sao theo quy trình lưu trữ.
6. Điều tra nguồn lộ và sửa đường truyền để tránh lặp lại.




## 12. Nhập secret tương tác mà không đưa vào command history

Khi không có credential provider, một chương trình có thể yêu cầu người dùng nhập secret qua prompt ẩn ký tự. Điều này giảm nguy cơ secret nằm trong command text/history, nhưng **không giải quyết mọi kênh quan sát**.

### 12.1. Bash

```bash
# Ví dụ chỉ đọc input; không in hoặc export giá trị.
IFS= read -r -s -p 'Enter demo secret: ' demo_secret
printf '\n'
```

`read -s` không echo ký tự nhập trên terminal. Giá trị vẫn nằm trong **shell memory** và có thể bị lộ nếu script trace/print biến, core dump hoặc process có quyền phù hợp quan sát memory. Không đưa biến này vào log, argv hoặc export cho child không cần.

### 12.2. Zsh

Zsh có `read -s` cho input không echo trong các phiên bản phù hợp:

```zsh
# Ví dụ chỉ đọc input; không in hoặc export giá trị.
read -rs 'demo_secret?Enter demo secret: '
print
```

Cú pháp prompt của `read` trong Zsh khác Bash. Không giả định copy nguyên `read -p` Bash sang Zsh luôn có cùng semantics.

### 12.3. Fish

Fish có `read --silent` để không echo:

```fish
# Ví dụ chỉ đọc input; không in hoặc export giá trị.
read --silent --prompt-str 'Enter demo secret: ' demo_secret
echo
```

Kiểm tra `help read` của phiên bản Fish thực tế; prompt option và cách dùng có thể khác ở phiên bản cũ. Biến `demo_secret` vẫn tồn tại trong scope của Fish và không nên được in/đưa vào history.

### 12.4. PowerShell

PowerShell có prompt:

```powershell
# Trả về SecureString; không in nội dung.
$secureValue = Read-Host 'Enter demo secret' -AsSecureString
```

`SecureString` không phải giải pháp thần kỳ cho mọi runtime/platform. Khi chuyển nó sang plaintext để gọi native tool, lợi ích có thể mất; tránh tự chuyển đổi nếu API của consumer hỗ trợ secure credential/secret provider. Cần tuân theo hướng dẫn của ứng dụng và hệ điều hành.

### 12.5. Không phải prompt nào cũng an toàn

Trước khi nhập:

- Xác minh đúng executable, publisher và endpoint.
- Kiểm tra prompt thuộc ứng dụng đáng tin, không phải một script giả mạo.
- Xem terminal/session có đang được ghi hình, chia sẻ màn hình hoặc transcript không.
- Không dán secret qua clipboard nếu clipboard manager/sync chưa được đánh giá.
- Xóa biến khỏi scope sau khi dùng nếu không còn cần, nhưng vẫn coi memory/process dump là một rủi ro riêng.

Nếu tool hỗ trợ **OS credential store hoặc browser/device authorization**, ưu tiên phương thức đó hơn việc tự đọc password trong shell.

## 13. Shell variable, process memory và thời gian tồn tại

Đặt secret trong biến shell giúp tránh một số dạng lộ qua command line, nhưng giá trị vẫn nằm trong **memory của shell process**. Một script có thể vô tình:

- `printf`/`echo` biến.
- Bật xtrace sau khi đã đặt biến.
- Truyền biến qua environment cho mọi child.
- Lưu vào command substitution output.
- Đưa vào exception hoặc debug message.
- Tạo core dump hoặc memory snapshot chứa giá trị.

### 13.1. Unset giúp giảm thời gian giữ, không thu hồi secret

```bash
# Chỉ xóa biến giả trong shell hiện tại.
unset demo_secret
```

```fish
# Fish: xóa biến trong scope phù hợp.
set -e demo_secret
```

```powershell
# Gỡ biến trong process PowerShell hiện tại.
Remove-Item Env:DEMO_SECRET -ErrorAction SilentlyContinue
```

`unset`/`set -e`/`Remove-Item Env:` không xóa bản sao đã được child nhận, log đã ghi, file đã tạo, hoặc credential server vẫn chấp nhận. **Thu hồi/rotate ở hệ thống phát hành secret** mới làm credential cũ hết hiệu lực.

### 13.2. Không chia sẻ environment rộng hơn cần thiết

Nếu shell đã chứa nhiều credentials, một command gọi child có thể truyền tất cả biến export theo mặc định. Dùng environment mapping/allowlist riêng cho child và tránh truyền tất cả biến của parent sang mọi child.

### 13.3. Same-user access và quyền cao

Trên nhiều OS, chủ thể cùng user hoặc có quyền admin/root có thể quan sát process, file, memory hoặc diagnostics ở những mức khác nhau. ACL và isolation giảm bề mặt nhưng không thay thế việc tin cậy identity chạy code. Không chạy untrusted plugins/scripts dưới cùng identity đang giữ secrets có quyền cao.

### 13.4. Core dumps và crash reporting

Crash dump có thể chứa dữ liệu từ memory, gồm tokens, decrypted config và buffers. Cấu hình core dump/diagnostic collection theo policy; giới hạn ai tải/xem, mã hóa và retention. Không upload dump lên dịch vụ hỗ trợ công khai khi chưa kiểm tra dữ liệu nhạy cảm.

## 14. Quoting, injection và bí mật trong shell command

Quoting đúng giúp command được parse như dự kiến; nó **không che secret**. Ngược lại, khi ghép dữ liệu không tin cậy vào command string, lỗi quoting có thể biến thành command injection.

### 14.1. Phân biệt dữ liệu với cú pháp

```bash
# Ví dụ dữ liệu không nhạy cảm:
file_name='report final.txt'
printf 'File: %s\n' "$file_name"
```

Quote giữ filename thành một argument. Nếu thay `file_name` bằng token thật, quote không ngăn chương trình nhận token và cũng không ngăn log/argv inspection nhìn thấy nó.

### 14.2. Không dùng `eval` cho dữ liệu

```bash
# PHẢN DIỆN: không eval dữ liệu nhận từ người dùng/network.
eval "$untrusted_text"
```

`eval` biến string thành shell code trong quyền của process hiện tại. Nếu dữ liệu chứa metacharacters, command substitution hoặc redirection, nó có thể thực thi lệnh ngoài dự kiến. Secret trong biến còn có thể bị lộ bởi trace hoặc command được tạo ra.

Ưu tiên **arguments dạng array/list**, API không qua shell, hoặc định dạng dữ liệu có schema. Khi buộc phải gọi remote shell, phải xử lý từng lớp quoting và validate input theo allowlist.

### 14.3. PowerShell string interpolation

PowerShell double-quoted strings có thể mở rộng `$variable`; single-quoted strings giữ literal. Tuy nhiên, khi gọi native executable, còn có quy tắc chuyển arguments sang command line theo phiên bản. Đừng xây một chuỗi lệnh native bằng nối string có chứa secret hoặc user input.

### 14.4. Bash command substitution và xtrace

```bash
# Ví dụ chỉ tạo output giả:
demo_value=$(printf 'placeholder')
```

Command substitution lưu output trong biến. Nếu bật `set -x` hoặc script in biến để debug, giá trị có thể xuất hiện trong log. Không dùng `set -x` quanh đoạn lấy secret.

### 14.5. SQL, URL và shell là ba lớp khác nhau

Quote shell không thay thế parameterized queries trong SQL; URL encoding không thay thế xác thực/authorization; shell escaping không làm dữ liệu an toàn trong JSON/log. Mỗi parser có **ngữ cảnh và quy tắc riêng**. Dùng API/parameter binding của consumer thay vì nối chuỗi.

## 15. CI/CD: secret masking không phải bảo đảm tuyệt đối

CI runner có thể che một số secret values trong log, nhưng masking thường dựa trên những giá trị/format mà hệ thống biết. Nó có thể không nhận ra:

- Giá trị đã bị encode, chia nhỏ, cắt hoặc biến đổi.
- Secret xuất hiện trong JSON/XML/URL hoặc stack trace.
- Dữ liệu được ghi bởi một subprocess không đi qua log filter.
- Secret trong artifact, cache, test report hoặc core dump.
- Giá trị được tạo động nhưng chưa đăng ký để masking.

### 15.1. Cấp secret theo job/environment

Ưu tiên secret scope giới hạn theo repository/project, environment, branch/protected context và service identity. Job từ fork hoặc PR không tin cậy không nên nhận production secrets.

### 15.2. Không echo biến để xác nhận

Tránh:

```bash
# PHẢN DIỆN:
echo "$DEMO_TOKEN"
```

Nếu cần kiểm tra integration, chỉ xác nhận **đã được cấp hay chưa** hoặc gọi một endpoint health/check không trả secret. Không in prefix/suffix token nếu policy không cho phép; một phần token vẫn có thể giúp nhận diện credential.

### 15.3. Không lưu secret vào artifact/cache

Kiểm tra những thư mục dễ được upload tự động:

- `.env`, config đã render, credential files.
- Build output, package metadata, test reports.
- Debug logs, screenshots, terminal recordings.
- Workspace cache, dependency cache, Docker build context.

Exclude file nhạy cảm khỏi artifact/cache bằng cơ chế chính thức và kiểm thử với **dummy marker**. Đừng dựa vào `.gitignore` như lớp bảo vệ duy nhất; nó không ngăn CI upload file.

### 15.4. Masking không thay rotate

Nếu token đã được in, hãy coi là **đã lộ** ngay cả khi giao diện log hiển thị `***`. Masking chỉ thay cách hiển thị một số bản ghi, không chứng minh giá trị chưa được gửi tới log backend hoặc bên thứ ba. Rotate/revoke credential theo incident procedure.

## 16. Container, Docker và Kubernetes

Container giúp đóng gói process/filesystem/network namespace nhưng **không tự làm environment secret an toàn**.

### 16.1. Dockerfile `ENV` và build arguments

Không hardcode secret trong:

```dockerfile
# PHẢN DIỆN:
ENV API_TOKEN=ACTUAL_SECRET
ARG BUILD_PASSWORD=ACTUAL_SECRET
```

Image/layer metadata, build logs, cache và registry có thể giữ dữ liệu. Docker build secrets/SSH mounts hoặc credential provider được thiết kế để cấp dữ liệu tạm cho build step; hãy dùng cơ chế chính thức và kiểm tra nó không bị copy vào layer/output.

### 16.2. Container environment có thể bị inspect

Biến environment cấu hình khi tạo container có thể xuất hiện trong metadata/config inspect, orchestration API hoặc diagnostics tùy nền tảng và quyền. Tránh đặt secrets dài hạn trong image `ENV`, Dockerfile, build arguments hoặc manifests được chia sẻ rộng rãi. Dùng secrets integration/mount hoặc workload identity do runtime hỗ trợ.

### 16.3. Kubernetes Secret và RBAC

Kubernetes Secret là resource có thể được mount hoặc expose cho container theo cách cấu hình. Cần:

- Hạn chế RBAC ai có thể `get`, `list`, `watch` secrets.
- Bật encryption at rest phù hợp cluster và quản lý key.
- Chỉ mount secret vào container cần nó.
- Tránh đưa giá trị vào Pod spec, annotations, labels, command args hoặc logs.
- Kiểm tra volume mount permissions và service account.
- Dùng external secret manager/workload identity khi phù hợp.

Base64 encoding trong manifest không phải encryption.

### 16.4. Truyền secret vào child trong container

Một process trong container có thể spawn child và truyền environment. Child có thể tiếp tục kế thừa secrets không cần thiết. Hạn chế process tree, dùng user non-root và truyền tối thiểu biến cho từng child.
## 17. Khi secret đã bị lộ: xử lý theo vòng đời credential

Nếu token/password xuất hiện trong history, command line, log, screenshot, artifact hoặc ticket, hãy coi là **có khả năng đã bị lộ**. Việc giá trị bị mask trong giao diện hoặc file nguồn đã được xóa không đủ chứng minh không ai từng truy cập.

### 17.1. Phản ứng ban đầu

1. **Xác định loại credential, chủ sở hữu và quyền của nó.** Không sao chép giá trị secret vào ticket để hỏi hỗ trợ.
2. **Thu hồi hoặc rotate** credential theo quy trình của hệ thống phát hành. Nếu có khả năng truy cập đang diễn ra, ưu tiên chặn/giảm quyền nhanh.
3. Tạo credential mới qua nguồn tin cậy, cấp scope tối thiểu và cập nhật consumer.
4. Xác minh credential cũ không còn dùng được và các ứng dụng hợp lệ đã chuyển sang credential mới.
5. Bảo toàn bằng chứng phù hợp mà không nhân bản secret; giới hạn người xử lý incident.
6. Điều tra đường lộ và sửa nguyên nhân (argv, env, history, tracing, log, artifact hoặc file).

### 17.2. Xử lý history và logs

- Xác định **tất cả bản sao** có thể tồn tại: history files, transcript, terminal recording, CI log, log aggregator, backup, ticket, email, cache, artifact và support bundle.
- Hạn chế quyền truy cập/retention hoặc yêu cầu xóa theo quy trình tổ chức và yêu cầu pháp lý.
- Không sửa/xóa audit records theo cách phá hủy bằng chứng hoặc vi phạm policy.
- Nếu log backend đã ingest dữ liệu, cần làm việc với owner của hệ thống log để xử lý index, replica, archive và retention.
- Không yêu cầu người khác gửi lại secret để xác nhận bản ghi; dùng request ID/timestamp và dummy marker khi kiểm tra pipeline.

### 17.3. Kiểm tra việc sử dụng credential

Nếu hệ thống hỗ trợ audit, xem:

- Thời điểm credential được đọc/đăng nhập/sử dụng.
- Identity, source IP, client/service, resource và scope được truy cập.
- Có thay đổi quyền, tạo key/token mới hoặc hành vi bất thường không.
- Credential cũ còn hiệu lực ở môi trường nào.

Không giả định mọi credential provider đều có audit đầy đủ. Nếu không có log, ghi nhận khoảng trống quan sát và tăng kiểm soát cho lần cấp tiếp theo.

### 17.4. Secret đã vào Git repository

Nếu credential đã commit:

1. **Rotate/revoke trước**; rewrite Git history không làm credential cũ hết hiệu lực.
2. Xóa secret khỏi file hiện tại và thay bằng cơ chế secret injection.
3. Theo quy trình repository, xử lý commit/history, tags, forks, clones, caches và CI artifacts.
4. Thông báo cho maintainers/consumers cần re-clone hoặc cập nhật.
5. Thêm secret scanning/pre-commit/CI checks phù hợp, nhưng không coi scanner thay thế quản lý credential.

Không force-push hoặc rewrite history trong repository dùng chung khi chưa có approval và kế hoạch phối hợp.

## 18. Bảng chẩn đoán: secret có thể nằm ở đâu?

| Triệu chứng | Bề mặt có thể lộ | Hành động |
| --- | --- | --- |
| Token thấy trong `ps`/Task Manager | argv/process command line | Rotate, chuyển sang credential provider/stdin/FD được hỗ trợ |
| Secret thấy trong `.bash_history`/Zsh/Fish history | Shell history | Rotate, xử lý mọi bản sao history theo policy |
| PowerShell command lưu token | PSReadLine history | Rotate, xử lý history/transcript và logs |
| Secret xuất hiện trong CI console | Command echo, xtrace, masking không bắt được | Revoke, hạn chế log access, sửa tracing/step |
| Secret chỉ xuất hiện khi debug | xtrace, verbose, transcript, debug HTTP | Tắt debug trước secret flow, kiểm thử dummy values |
| Child process nhận nhiều credentials | Environment inheritance | Dùng child env allowlist hoặc identity riêng |
| Docker image chứa credential | Dockerfile `ENV`/`ARG`, layer/cache | Rotate, rebuild image và xử lý registry/cache |
| Container inspect thấy token | Runtime env/metadata | Rotate, dùng secret mount/provider, hạn chế inspect RBAC |
| Log request có URL user-info | URL chứa password | Rotate, chuyển sang credential provider/header phù hợp |
| Crash dump chứa secret | Process memory/core dump | Hạn chế artifact access/retention, rotate credential |
| File tạm chứa credential | Temp file/ACL/backup | Rotate nếu lộ, xử lý replicas, sửa secure file lifecycle |
| Secret trong screenshot/chat/ticket | Clipboard/screen/log copy | Rotate, hạn chế chia sẻ, xử lý bản sao theo policy |
| Secret bị lộ trong Git | Commit/history/forks/clones | Rotate trước, rồi xử lý repository history và clones |
| `set -x` in giá trị đã mở rộng | Shell tracing | Dừng trace, rotate nếu lộ, sửa logging |
| `Start-Transcript` ghi credential | PowerShell transcript | Rotate, bảo vệ/xử lý transcript và retention |
| Mask hiển thị `***` nhưng secret đã dùng | CI masking chỉ là presentation | Vẫn coi là có thể lộ, kiểm tra backend và rotate khi cần |

### 18.1. Checklist review một script

Trước khi đưa script vào CI hoặc production, kiểm tra:

- [ ] Không có password/token/private key literal trong source, arguments hoặc URL.
- [ ] Không echo toàn bộ environment hoặc credential object.
- [ ] Không bật `set -x`, `bash -x`, PowerShell tracing/transcript quanh secret flow nếu chưa kiểm soát.
- [ ] Chỉ cấp credential cho process/job cần thiết; child env có allowlist.
- [ ] Không dùng `eval`/shell command string cho dữ liệu không tin cậy.
- [ ] Credential file nếu bắt buộc có ACL/permissions, lifecycle và cleanup rõ.
- [ ] Logs/artifacts/cache không chứa secret; redaction được test bằng dummy marker.
- [ ] Secret có owner, scope, expiration/rotation và quy trình revoke.
- [ ] Debug/error messages dùng request ID/category, không in headers hoặc connection string.
- [ ] CI fork/PR và người dùng không tin cậy không nhận production secrets.

### 18.2. Checklist review một log pipeline

1. Liệt kê nguồn log: shell, tool, child process, CI runner, container runtime, application, reverse proxy và crash collector.
2. Xác định điểm **redaction trước khi ghi**.
3. Kiểm tra các trường nhạy cảm theo schema, không chỉ regex chung.
4. Test bằng dummy marker và nhiều dạng encoding/escaping.
5. Kiểm tra artifact, archive, replica và retention.
6. Giới hạn RBAC/ACL và audit truy cập log.
7. Có quy trình xóa/ẩn bản ghi nhạy cảm theo policy.

### 18.3. Đừng tự in giá trị để kiểm tra đã redact chưa

Sử dụng **dummy secret marker** chỉ trong môi trường thử nghiệm. Xác minh output không chứa marker ở tất cả sinks. Trong production, dùng metadata và request IDs để đối chiếu; không tạo thêm log mới chứa secret chỉ để chứng minh log cũ có secret.

## 19. Bài tập thực hành có lời giải

Các ví dụ dùng tên/giá trị giả. Không nhập credential thật và không chạy lệnh phản diện. Mục tiêu là xác định bề mặt lộ và chọn thiết kế phù hợp.

### Bài 1 — Secret trong argument có được che bởi quotes?

**Đề:** Một lệnh nhận `--token "$DEMO_TOKEN"`. Dấu nháy kép có ngăn người dùng cùng máy đọc token qua process command line không?

**Đáp án:** Không. Quotes giúp shell truyền giá trị thành một argument, nhưng executable vẫn nhận token trong **argv**. Tùy OS/quyền, process inspection/audit có thể đọc được. Dùng credential provider hoặc phương thức stdin/FD mà tool chính thức hỗ trợ.

### Bài 2 — Vì sao không nên gõ password trực tiếp?

**Đáp án:** Dòng lệnh có thể được lưu trong shell history, terminal recording, CI logs, process launch records hoặc telemetry. Dùng prompt/credential helper/secret manager; nếu đã nhập, coi credential có thể bị lộ và rotate theo policy.

### Bài 3 — Biến environment có an toàn hơn argv tuyệt đối không?

**Đáp án:** Không tuyệt đối. Environment tránh một số trường hợp command-line exposure nhưng thường được truyền cho child processes, có thể xuất hiện trong diagnostics, dumps, inspect API hoặc logs. Nó phù hợp cho cấu hình có scope hẹp, nhưng không thay secret manager.

### Bài 4 — Child process có nhận secret export không?

**Đáp án:** Có thể. Biến export thường nằm trong environment được truyền khi spawn child; child có thể tiếp tục truyền cho process con. Chỉ cấp biến cần thiết và dùng mapping/allowlist riêng cho child.

### Bài 5 — `unset` có thu hồi API token không?

**Đáp án:** Không. `unset` chỉ xóa biến khỏi shell hiện tại. Token có thể đã được copy vào child, file, logs, history hoặc vẫn còn hiệu lực ở dịch vụ. Phải **revoke/rotate tại nơi phát hành credential**.

### Bài 6 — `HISTCONTROL=ignorespace` có bảo vệ password không?

**Đáp án:** Không. Đây chỉ là một tùy chọn ảnh hưởng một số lệnh trong Bash history, phụ thuộc cấu hình/phiên; không ngăn process listing, tracing, transcript, CI logs, terminal recording hoặc các bản sao khác. Không gõ secret vào command line.

### Bài 7 — PowerShell `Clear-History` đã xóa file PSReadLine chưa?

**Đáp án:** Không nhất thiết. `Clear-History` và PSReadLine persistent history là hai cơ chế khác nhau; transcript/terminal recording còn là bề mặt khác. Nếu secret đã nhập, rotate trước rồi xử lý bản sao theo policy.

### Bài 8 — Vì sao `set -x` nguy hiểm?

**Đáp án:** Xtrace có thể in command sau khi shell mở rộng biến. Một dòng dùng `$DEMO_TOKEN` có thể làm giá trị xuất hiện trong log. Không bật tracing quanh secret flow; dùng dummy values để test logging.

### Bài 9 — `env`/`printenv` có nên dùng trong CI debug?

**Đáp án:** Không in toàn bộ environment vì có thể gồm credentials, proxy URLs, internal paths và metadata. Chỉ kiểm tra một tên biến cụ thể hoặc sự hiện diện của nó, không in value.

### Bài 10 — Secret trong URL query có rủi ro gì?

**Đáp án:** URL có thể xuất hiện trong browser history, proxy/server logs, referrer, telemetry, exception và command line. Không đặt password/token trong URL user-info/query khi có credential provider hoặc header mechanism an toàn hơn.

### Bài 11 — Pipe stdin có tự an toàn không?

**Đáp án:** Nó có thể tránh argv exposure, nhưng receiver và process trung gian vẫn đọc được dữ liệu; debug logs hoặc transcript có thể ghi lại. Phải xác minh tool hỗ trợ stdin, không echo/log input và không chuyển nhầm sang child khác.

### Bài 12 — File tạm có `chmod 600` là đủ không?

**Đáp án:** Không. Cần kiểm tra owner, parent directory, ACL, symlink/race, backup/snapshot, cùng user/root access và cleanup. `chmod 600` hữu ích nhưng không phải bảo đảm tuyệt đối; ưu tiên secret store hoặc file API an toàn.

### Bài 13 — CI masking hiển thị `***`, vậy token an toàn?

**Đáp án:** Không thể kết luận. Masking có thể bỏ sót encoding, substring, structured fields, subprocess output, artifacts hoặc log backend. Nếu token đã được in, coi là có khả năng lộ và rotate theo incident policy.

### Bài 14 — Vì sao không đưa secret vào Dockerfile `ARG`?

**Đáp án:** Build args/layers/logs/cache/metadata có thể lưu lại giá trị tùy cách build và công cụ. Dùng build secret mount/credential integration được hỗ trợ, bảo đảm secret không được copy vào image hoặc output.

### Bài 15 — Kubernetes Secret có phải Base64 encryption?

**Đáp án:** Không. Base64 là encoding. Cần RBAC, encryption at rest, key management, mount đúng container, service account phù hợp và external secret manager/workload identity khi cần.

### Bài 16 — PowerShell `SecureString` luôn an toàn?

**Đáp án:** Không. Hành vi phụ thuộc platform/runtime; khi chuyển sang plaintext để gọi native tool, lợi ích có thể mất. Ưu tiên API/credential provider hỗ trợ secret trực tiếp và không serialize/in giá trị.

### Bài 17 — Nếu token đã commit vào Git, xóa commit là đủ?

**Đáp án:** Không. Clones, forks, tags, CI artifacts, caches và backups có thể giữ bản cũ. **Rotate/revoke token trước**, rồi xử lý history và bản sao theo quy trình repository.

### Bài 18 — Một log lỗi cần ghi gì thay vì Authorization header?

**Đáp án:** Ghi request ID, service, error category/status code, timestamp và credential source/identity không nhạy cảm. Không ghi header, password, token, raw URL có secret hoặc toàn bộ request.

### Bài 19 — Script cần truyền credential cho đúng một child

**Đáp án:** Ưu tiên API spawn với environment mapping hoặc credential channel riêng cho child; không export biến vào shell lâu dài nếu không cần. Chỉ truyền đúng secret mà child cần, đóng FD/handle sau khi dùng và bảo đảm child không log/forward nó.

### Bài 20 — Xử lý khi secret xuất hiện trong CI log production

**Đáp án đề xuất:**

1. Xác định loại credential và owner mà không copy giá trị vào incident ticket.
2. Thu hồi/rotate ngay theo mức độ quyền và quy trình của hệ thống phát hành.
3. Cập nhật consumer bằng credential mới; xác minh credential cũ bị từ chối.
4. Hạn chế truy cập CI log/artifact, làm việc với owner để xử lý index/replica/archive/retention.
5. Rà soát audit usage từ lúc credential có thể bị lộ.
6. Tìm nguyên nhân: command args, `set -x`, env dump, transcript, subprocess hoặc masking gap.
7. Thay bằng secret integration/workload identity hoặc channel được tool hỗ trợ.
8. Thêm regression test dùng dummy marker để bảo đảm log formatter không in secret.
9. Không bật trace trên production để tái hiện; dùng environment thử với dữ liệu giả.
10. Ghi nhận phạm vi, thời gian, hành động thu hồi và biện pháp ngăn tái diễn theo incident policy.

**Tiêu chí đạt:** credential cũ không còn hiệu lực, consumer dùng credential mới, log/artifact được xử lý theo policy và nguồn lộ đã được khắc phục.

## 20. Ghi nhớ

- **Quoting không bảo vệ bí mật.** Nó kiểm soát parsing/arguments; nếu secret được truyền trong argv, tool vẫn nhận nó và process inspection/logs có thể quan sát.
- **Không gõ password/token trực tiếp vào command line.** Shell history, terminal recording, CI echo, audit và telemetry có thể lưu dòng lệnh.
- **Environment không phải secret vault.** Child processes có thể kế thừa; diagnostics, crash dumps, container inspect hoặc log có thể làm lộ.
- **stdin/pipe/FD giảm một số dạng lộ argv nhưng không tự an toàn.** Receiver, process trung gian, tracing và memory vẫn có thể thấy dữ liệu.
- **File credential cần ACL/permissions, directory an toàn, lifecycle và cleanup.** `chmod 600` hay xóa file không đảm bảo xóa mọi bản sao.
- **Bash/Zsh/Fish/PowerShell có history và tracing khác nhau.** `HIST*`, PSReadLine, `set -x`, `Set-PSDebug` và transcript đều cần được kiểm soát.
- **Không dump toàn bộ environment, arguments, headers hoặc credential objects vào logs.** Dùng allowlist fields và redact trước khi ghi.
- **CI secret masking không phải bảo đảm.** Không echo secret, không đưa vào artifacts/cache và không cấp cho job không tin cậy.
- **Docker/Kubernetes cần secret integration, RBAC và encryption at rest.** Base64 không phải encryption; environment metadata có thể inspect.
- **Ưu tiên secret manager, OS credential store, credential helper và workload identity.** Giới hạn scope, thời gian sống, audience và quyền.
- **Nếu secret đã lộ, rotate/revoke trước.** Xóa history/log/file không thu hồi credential; phải kiểm tra các bản sao và audit usage.
- **Thiết kế script theo nguyên tắc least privilege và data minimization.** Chỉ truyền secret đến đúng process cần nó, trong thời gian ngắn nhất có thể.

## Tài liệu tham khảo

Các nguồn chính thức sau giúp xác minh hành vi theo nền tảng và phiên bản:

- [GNU Bash Manual — Bash History Facilities](https://www.gnu.org/software/bash/manual/html_node/Bash-History-Facilities.html): history variables, history file và các options.
- [GNU Bash Manual — The Set Builtin](https://www.gnu.org/software/bash/manual/html_node/The-Set-Builtin.html): `-x`/xtrace và các shell options.
- [Zsh Manual — Options](https://zsh.sourceforge.io/Doc/Release/Options.html): history, xtrace và shell options.
- [Fish Documentation — Interactive use](https://fishshell.com/docs/current/interactive.html): Fish history và tương tác shell.
- [Microsoft Learn — PSReadLine](https://learn.microsoft.com/en-us/powershell/module/psreadline/): history và cấu hình tương tác PowerShell.
- [Microsoft Learn — Read-Host](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/read-host): nhập dữ liệu và `SecureString`.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): vòng đời, rotation, least privilege và secret storage.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): dữ liệu không nên ghi log, sanitization và kiểm soát log.
- [Docker Build secrets](https://docs.docker.com/build/building/secrets/): cấp secret tạm cho build.
- [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): sử dụng, quyền truy cập và bảo vệ Secret resources.
- [Git Credential Storage](https://git-scm.com/docs/gitcredentials): credential helpers và cách Git quản lý credentials.

**Kết luận:** Bảo vệ secret bằng cách kiểm soát **nó được nhập ở đâu, truyền qua kênh nào, process nào nhận, ai có thể quan sát và bản sao tồn tại bao lâu**. Tránh argv/history/log, giới hạn environment inheritance, dùng credential provider chuyên dụng và có quy trình rotate/revoke. Khi không chắc một tool có che hoặc redact dữ liệu hay không, hãy kiểm tra bằng giá trị giả trước khi đưa credential thật vào workflow.
