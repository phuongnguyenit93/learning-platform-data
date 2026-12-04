# Khác biệt giữa chạy tay và chạy không tương tác

## 1. Vì sao “chạy được trên máy tôi” vẫn có thể thất bại trong tự động hóa?

Một kỹ sư mở terminal, chuyển đến thư mục dự án, kích hoạt công cụ cần thiết rồi chạy:

~~~bash
cd ~/projects/example
source .venv/bin/activate
./scripts/check.sh
~~~

Khi chương trình hỏi <code>Continue? [y/N]</code>, người đó nhập <code>y</code>. Mọi thứ hoàn tất và terminal in “Success”. Nhưng khi chuyển **cùng logic nghiệp vụ** sang CI, cron hoặc một service, job có thể thất bại hoặc đứng mãi:

- Không có người nhập câu trả lời cho prompt.
- <code>PATH</code> không chứa chương trình đã được shell profile thêm vào.
- Thư mục làm việc không phải project root, nên đường dẫn tương đối sai.
- Job chạy dưới tài khoản khác, không có quyền file hoặc credentials tương ứng.
- Output được ghi vào log thay vì terminal, khiến màu sắc, buffering và format thay đổi.
- Một chương trình in lỗi nhưng trả exit code 0; scheduler tưởng job thành công.
- Tác vụ chờ một chương trình đọc từ terminal, hoặc thử mở editor/trình duyệt.
- Hai lần job chạy chồng lên nhau gây xung đột file và dữ liệu.

Những hiện tượng này không nhất thiết do Bash, PowerShell hay cron “chạy sai lệnh”. Chúng thường đến từ **hợp đồng thực thi ngầm**: khi chạy tay, con người và phiên terminal vô tình cung cấp thông tin mà job không tương tác không có.

Bài **“Khác biệt giữa chạy tay và chạy không tương tác”** thuộc chương **Tự động hóa** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Theo mục tiêu module, người học cần làm chủ shell, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline, mã thoát, tiến trình và cấu hình PATH; phân biệt Bash với PowerShell để viết script **an toàn, dễ kiểm tra, có thể tái lập**. Vì vậy trọng tâm bài không phải chỉ là “thêm cờ không hỏi”, mà là hiểu toàn bộ **ngữ cảnh thực thi và hợp đồng của một job tự động**.

**Mục tiêu học tập:**

1. Phân biệt interactive shell, noninteractive shell, terminal/TTY và tác vụ chạy trong scheduler.
2. Hiểu vì sao **không có terminal** không hoàn toàn đồng nghĩa với **shell không tương tác**.
3. Tách dữ liệu đầu vào/arguments/configuration khỏi các prompt hướng tới con người.
4. Xác định các giá trị ẩn: user identity, <code>PATH</code>, cwd, profile, locale, timezone, encoding, quyền file.
5. Trả mã thoát chính xác, phân biệt stdout và stderr, bảo toàn trạng thái lỗi trong pipeline.
6. Dùng timeout, retry, lock, cleanup và idempotency theo mục đích thay vì để job treo hoặc chạy lặp gây hại.
7. Viết Bash, PowerShell và CMD batch phù hợp với chế độ không tương tác.
8. Kiểm tra job ở môi trường tối giản, bằng dữ liệu thử nghiệm và các tình huống lỗi có chủ đích.

**Phạm vi:** bài tập sử dụng file/thư mục tạm hoặc lệnh chỉ đọc. Những ví dụ cấu hình cron, systemd, Windows Task Scheduler và CI minh họa cách suy nghĩ, **không yêu cầu** tạo job thật, chỉnh service, gửi thông tin bảo mật hoặc thay cấu hình hệ thống khi chưa được cấp phép.

## 2. Ba khái niệm hay bị trộn lẫn: shell tương tác, TTY và automation

### 2.1. Interactive shell là chế độ của shell

Một **interactive shell** thường nhận lệnh trực tiếp từ người dùng và hỗ trợ nhiều tính năng hướng tới terminal: prompt, lịch sử, hoàn thành lệnh, job control, shell startup dành cho interactive mode. Một **noninteractive shell** thường đọc lệnh từ script/file hoặc command string.

Trong Bash:

~~~bash
case $- in
    *i*) printf 'This Bash shell is interactive\n' ;;
    *)   printf 'This Bash shell is noninteractive\n' ;;
esac
~~~

Ký tự <code>i</code> trong <code>$-</code> cho biết **cờ interactive của Bash** ở ngữ cảnh đó. Nhưng đây là **trạng thái shell**, không phải phép thử tổng quát xem user có đang nhìn màn hình hay không.

### 2.2. Terminal/TTY là đặc tính của luồng và thiết bị

Một process có thể kiểm tra stdin/stdout/stderr có gắn terminal hay không. Trong Bash trên Unix:

~~~bash
if [[ -t 0 ]]; then
    printf 'stdin is a terminal\n'
else
    printf 'stdin is not a terminal\n'
fi

if [[ -t 1 ]]; then
    printf 'stdout is a terminal\n'
fi
~~~

<code>-t 0</code> kiểm tra file descriptor **stdin**; <code>-t 1</code> kiểm tra **stdout**; <code>-t 2</code> kiểm tra **stderr**. Kết quả có thể khác nhau trong cùng một process.

Ví dụ <code>command | cat</code> có thể khiến stdout của command là **pipe** nhưng stdin của command vẫn là terminal. Trên Linux, một process không interactive vẫn có thể được cấp **pseudo-terminal** (PTY) bởi SSH, container exec hoặc test harness. Do đó:

- **Bash interactive** không phải đồng nghĩa **mọi stream là TTY**.
- **Không interactive** không phải đồng nghĩa **không có TTY**.
- **Có TTY** không có nghĩa luôn có người sẵn sàng trả lời câu hỏi.

### 2.3. Automation là cách vận hành, không phải chỉ một loại shell

Job tự động có thể được kích hoạt bởi lịch, commit, webhook, event, API hoặc một chương trình khác. Nó có thể dùng Bash, PowerShell, CMD, Python hoặc executable native, có hoặc không có TTY.

Với job thực tế, đòi hỏi quan trọng thường là **không phụ thuộc vào phản hồi đồng bộ của con người**, có input/config rõ, có giới hạn thời gian và trả trạng thái thành công/thất bại xác định.

| Thuộc tính | Chạy tay từ terminal | Chạy không tương tác |
| --- | --- | --- |
| Nguồn lệnh | Người dùng nhập hoặc gọi script | Scheduler, CI, service, launcher, API |
| Người trả lời prompt | Có thể có | Thường không có |
| TTY | Thường có, nhưng không bắt buộc | Thường không có, có ngoại lệ |
| Shell startup/profile | Có thể nạp profile tương tác | Thường khác hoặc ít hơn |
| Cwd | Thường do người dùng <code>cd</code> trước | Do launcher quyết định |
| PATH/environment | Theo terminal/profile | Theo runner/service/job |
| Credential | Session đăng nhập và tool cache | Service identity/secret store |
| Output | Để người đọc trực tiếp | Log, artifact, structured output |
| Success | Người dùng đánh giá thêm bằng mắt | Exit code, signal, status và checks |
| Failure | Có thể hỏi người dùng rồi thử lại | Phải fail rõ hoặc retry theo policy |

**Đừng dùng bảng như lời hứa tuyệt đối:** tất cả các cột có ngoại lệ. Cách đúng là xác định điều kiện thực tế của **đúng launcher và phiên bản công cụ**.

## 3. Bản đồ thực thi của một job

~~~mermaid
flowchart TD
    A["Trigger: người dùng, lịch, CI, service"] --> B["Launcher chọn identity và working directory"]
    B --> C["Environment: PATH, HOME, locale, credentials"]
    C --> D["Shell/parser và startup mode"]
    D --> E["Executable nhận args + stdin"]
    E --> F{"Có cần phản hồi con người?"}
    F -->|Có| G["Bị treo / EOF / lỗi nếu không có input"]
    F -->|Không| H["Thực thi theo hợp đồng dữ liệu"]
    H --> I["stdout + stderr + exit status"]
    I --> J["Orchestrator: retry, report, cleanup, tiếp tục hoặc dừng"]
~~~

Để một tác vụ chạy được không tương tác, cần kiểm soát **từng tầng quan trọng**, không chỉ copy dòng command từ terminal sang một ô cấu hình của scheduler.

### 3.1. Một job nên nhận ba nhóm input tách bạch

- **Arguments**: tham số cụ thể của invocation, chẳng hạn <code>--input</code>, <code>--output</code>, <code>--mode</code>.
- **Configuration**: giá trị cho môi trường chạy, như endpoint, timeout, tool version, locale; có thể đến từ config file/CI variables đã được quản trị.
- **Data stream**: stdin hoặc file dữ liệu mà chương trình thực sự cần đọc; đừng nhầm nó với câu trả lời cho prompt.

Tác vụ càng phụ thuộc các giá trị được nhập tay hoặc phát hiện từ terminal mà không khai báo, càng khó tái lập.

### 3.2. Sự khác nhau giữa “chạy lệnh” và “hoàn thành công việc”

Một command có thể trả exit code 0 nhưng không tạo output mong muốn, hoặc in thông báo “đang làm” rồi vẫn chưa hoàn tất vì nó khởi chạy job nền. Ngược lại, một script có thể xử lý đầy đủ dữ liệu rồi báo lỗi khi ghi artifact cuối.

**Định nghĩa thành công** cần chứa: trạng thái process, kiểm tra artifact/output, dữ liệu hợp lệ và những side effects đã được xác minh theo hợp đồng.

## 4. stdin, stdout, stderr: khi không có người ngồi ở bàn phím

Một chương trình thông thường có ba luồng chuẩn:

| Luồng | Descriptor trên Unix | Thông tin mang theo |
| --- | --- | --- |
| stdin | 0 | Dữ liệu hoặc câu trả lời đầu vào |
| stdout | 1 | Kết quả thông thường, có thể cho máy đọc |
| stderr | 2 | Chẩn đoán, cảnh báo, tiến trình hoặc lỗi |

Một shell interactive thường gắn những luồng này vào terminal. Nhưng launcher không tương tác có thể nối stdin với file, pipe, **đóng stdin** hoặc cho nó đọc từ một nguồn rỗng. stdout/stderr có thể đi vào log, file hoặc job collector.

### 4.1. Chờ input không phải một sự kiện vô hại

~~~bash
printf 'Enter a name: '
IFS= read -r name
printf 'Hello %s\n' "$name"
~~~

Trong terminal, một người có thể nhập tên. Khi stdin bị đóng, <code>read</code> gặp EOF và trả status khác 0. Khi stdin là một pipe có producer chưa kết thúc nhưng không phát dữ liệu, lệnh có thể **đợi vô thời hạn** nếu không có timeout ở tầng thích hợp.

Vì vậy, **không có TTY không bảo đảm read lập tức fail**. Cách stdin được nối quyết định hành vi.

### 4.2. Không chuyển mọi lệnh hỏi đáp thành đồng ý tự động

Một số công cụ có option <code>--yes</code>, <code>--assume-yes</code>, <code>-y</code>, <code>--force</code>, <code>--non-interactive</code> hoặc tương tự. **Không có option thống nhất cho mọi tool**, và các tên đó có thể mang ý nghĩa rất khác.

- <code>--yes</code> có thể xác nhận một số prompt, nhưng không giải quyết xác thực hoặc câu hỏi bắt buộc khác.
- <code>--force</code> có thể bỏ qua kiểm tra an toàn hoặc ghi đè dữ liệu, không phải “tắt hỏi” trung tính.
- <code>--non-interactive</code> có thể làm command **trả lỗi** nếu thiếu giá trị, chứ không tự cung cấp câu trả lời.

Với thao tác hủy dữ liệu, thay đổi quyền hoặc triển khai production, không bật cờ xác nhận mù quáng. Hãy quyết định chính xác action, target, authorization, rollback và điều kiện tiền kiểm tra trước.

### 4.3. stdin có thể phải dùng cho dữ liệu thay vì prompt

Nếu chương trình xử lý một file qua pipe:

~~~bash
cat input.txt | some-filter
~~~

thì stdin của <code>some-filter</code> là **dữ liệu cần xử lý**. Nếu chính chương trình lại đọc một prompt từ stdin, nó có thể vô tình **ăn mất dữ liệu của stream** và tạo kết quả sai.

Một command muốn hỏi người dùng qua terminal đôi khi cố đọc <code>/dev/tty</code> thay vì stdin; cách này cũng có thể thất bại khi job không có controlling terminal. Không nên làm giả một terminal chỉ để thoát khỏi yêu cầu input chưa được định nghĩa.

## 5. Environment: phiên shell cá nhân có nhiều cấu hình ngầm

Khi chạy tay, những giá trị sau thường đã được chuẩn bị bởi login, shell profile, version manager hoặc các lệnh người dùng chạy trước đó:

- <code>PATH</code>, <code>HOME</code>, <code>SHELL</code>, <code>USER</code>, <code>LOGNAME</code>.
- <code>LANG</code>, <code>LC_*</code>, timezone và encoding.
- <code>VIRTUAL_ENV</code>, <code>CONDA_PREFIX</code>, Java/Node/SDK-specific variables.
- Cloud contexts, proxy configuration, certificate paths.
- Shell aliases/functions, <code>umask</code>, <code>ulimit</code> và startup hooks.

Một cron job hoặc CI runner không tự có cùng state.

### 5.1. Shell profile có thể không được đọc

Trong Bash, interactive login, interactive non-login và noninteractive shells có **quy tắc đọc startup files khác nhau**. Một lệnh đặt trong <code>~/.bashrc</code> không nhất thiết được áp dụng khi cron gọi:

~~~bash
/bin/bash /path/to/job.sh
~~~

Thêm <code>source ~/.bashrc</code> vào mọi script không phải giải pháp tốt mặc định: file profile có thể chứa lệnh interactive, <code>exit</code>, prompt, output thừa hoặc các lệnh phụ thuộc TTY.

Trong automation, tốt hơn **khai báo trực tiếp những biến và phiên bản tool cần dùng** trong launcher/script hoặc file cấu hình được quản lý.

### 5.2. PATH là một hợp đồng chọn chương trình

~~~bash
command -v python
command -v git
~~~

Hai lệnh giúp quan sát cách shell hiện tại tìm executable, nhưng **không chứng minh** scheduler khác dùng cùng PATH. Và một tên như <code>python</code> có thể chỉ tới một executable khác do version manager hoặc symlink.

Đối với job quan trọng, pin tool version, kiểm tra executable path/provenance và tránh thư mục writable không tin cậy ở vị trí ưu tiên trong PATH. Khi cần shell gọi external command, hãy dùng path xác định hoặc cấu hình PATH có phạm vi nhỏ nhất.

### 5.3. Không in toàn bộ environment để debug

Lệnh <code>env</code> hoặc <code>printenv</code> có thể tiết lộ API keys, access tokens và secrets. Trong job logs, ưu tiên kiểm tra **biến có tồn tại hay không**, version/cwd/identity không nhạy cảm và những thông tin đã được phép.

**Đừng** ghi cả PATH, endpoint hoặc HOME chứa thông tin nội bộ lên log công khai nếu không thật sự cần.

## 6. Cwd và đường dẫn tương đối khác giữa terminal với scheduler

Khi chạy tay, bạn có thể tự <code>cd</code> tới project trước:

~~~bash
cd "$HOME/projects/example"
./scripts/check.sh
~~~

Cron, CI runner và service có thể khởi chạy cùng script từ **working directory khác**. Một đường dẫn như <code>config/settings.json</code> được hiểu **tương đối với cwd hiện tại**, không mặc định tương đối với thư mục chứa script.

### 6.1. Một mẫu Bash xác định thư mục script

~~~bash
#!/usr/bin/env bash
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P) || exit 2
config_file="$script_dir/../config/settings.json"

if [[ ! -r $config_file ]]; then
    printf 'Cannot read application configuration\n' >&2
    exit 2
fi
~~~

Mẫu này phù hợp với Bash script được gọi qua đường dẫn file thông thường. Nếu script được gọi qua symbolic link phức tạp, <code>BASH_SOURCE[0]</code> có thể là path symlink thay vì target; project phải có quy tắc riêng nếu cần resolve symlinks.

### 6.2. Cwd và script directory là hai thuộc tính

- Cwd thuộc về **process** và được dùng khi resolve relative paths.
- Script directory là vị trí script file; shell không tự đổi cwd về đó khi chạy script.
- Việc gán <code>PWD=...</code> không thay cho lệnh <code>cd</code>.
- Nếu script dùng <code>cd</code> trong cùng shell qua <code>source</code>, cwd caller có thể bị đổi; nên dùng subshell khi cần cô lập.

Trong Bash, quote paths có khoảng trắng:

~~~bash
report_path="/tmp/example workspace/report.txt"
printf 'Output path: %s\n' "$report_path"
~~~

Đừng dựng command line từ path chưa tin rồi dùng <code>eval</code>; quote giúp giữ một argument đúng nhưng không thay input validation.

## 7. Danh tính, quyền truy cập và home directory

Cron của một user, service account của systemd, CI runner và người dùng interactive có thể có **UID/GID, groups, HOME và filesystem permissions** khác nhau.

Trên Unix/Linux:

~~~bash
id -u
id -un
id -g
pwd -P
~~~

Khi một script lỗi <code>Permission denied</code>, đừng vội thêm <code>sudo</code>. Cần xem file ownership, ACL, directory permissions, user identity và đường dẫn mà process thật đang dùng. Biến <code>USER=root</code> hoặc <code>HOME=/root</code> không phải bằng chứng process có quyền root.

Một command chạy qua <code>sudo</code> còn có thể chịu môi trường đã bị lọc và <code>secure_path</code> thay PATH; <code>sudo -E</code> không tự bảo đảm giữ mọi biến. Với automation, ưu tiên account **ít quyền nhất** đủ để thực thi tác vụ.

### 7.1. File tạm và output cũng cần quyền chính xác

Một job có thể chạy từ thư mục không ghi được hoặc có <code>TMPDIR</code> khác với terminal của developer. Không hard-code một tên file tạm chung cho mọi lần chạy. Dùng API tạo temporary directory/file riêng của runtime, kiểm soát ownership và có cleanup theo lifecycle.

Lệnh <code>umask</code> và quyền của parent directory cũng tác động file mới. Nếu job đã chạy trước đó để lại file root-owned, lần kế tiếp với user thường có thể lỗi dù code không thay đổi.

## 8. Inputs phải tường minh, không dựa vào câu hỏi

Một tool phù hợp cho tự động hóa cần **giao diện noninteractive** rõ ràng. Ví dụ thay vì hỏi lần lượt “file nguồn là gì?” rồi “file đích là gì?”:

~~~text
report-tool --input ./input.csv --output ./report.json --format json
~~~

Arguments, configuration và stdin data là ba nhóm đầu vào khác nhau:

| Loại input | Ví dụ | Điều cần kiểm soát |
| --- | --- | --- |
| Arguments | <code>--input</code>, <code>--timeout</code> | Bắt buộc, loại dữ liệu, validation |
| Configuration | Endpoint, tool version, locale | Nguồn tin cậy, default xác định |
| stdin | CSV, JSONL, raw text | Format và EOF, không đọc nhầm thành prompt |
| Secret | Token, key, credential | Secret store, quyền truy cập và masking |

Không có TTY **không có nghĩa** chương trình có quyền tự chấp nhận mọi thay đổi nguy hiểm. Nếu một thao tác cần xác nhận có chủ đích mà config thiếu, nên **fail closed** hoặc yêu cầu một flag được policy cho phép.

### 8.1. Không có một cờ “không hỏi” chung cho mọi công cụ

Tên <code>--yes</code>, <code>-y</code>, <code>--force</code>, <code>--non-interactive</code> có nghĩa khác theo ứng dụng. <code>--force</code> có thể vượt qua bảo vệ ghi đè, không phải chỉ “tắt prompt”. Với thao tác có thể xóa dữ liệu, cần validate target, authorization và khả năng rollback trước khi bật cờ.

### 8.2. Cần xử lý EOF thay vì im lặng

~~~bash
if ! IFS= read -r value; then
    printf 'Missing required stdin data\n' >&2
    exit 2
fi
if [[ -z $value ]]; then
    printf 'Input must not be empty\n' >&2
    exit 2
fi
~~~

Mẫu này minh họa một input bắt buộc là **dòng text có terminator**. Nếu file cuối không có newline, <code>read</code> có thể trả nonzero dù đã nhận một phần text; cần parser phù hợp với format thật. Không áp ví dụ này vào dữ liệu nhị phân hoặc CSV nhiều dòng.

## 9. Các nguồn gây treo và cách xử lý

| Chạy tay | Không tương tác có thể xảy ra | Hướng thiết kế |
| --- | --- | --- |
| <code>read</code> chờ nhập | EOF hoặc chờ mãi nếu stdin pipe chưa đóng | Arguments/config, timeout |
| Tool hỏi ghi đè | Không có người quyết định | Chính sách ghi đè rõ hoặc trả lỗi |
| Password qua TTY | Không có terminal/credential provider | Secret store hoặc cơ chế identity chính thức |
| Editor mở để nhập nội dung | Không có giao diện | File/flag input không tương tác |
| Browser-based login | Headless runner không đăng nhập | Noninteractive auth flow được hỗ trợ |
| Bash <code>select</code> | Không có menu interaction | Chọn option qua arguments |
| SSH hỏi xác nhận host key | Không có người trả lời | Quản lý known_hosts tin cậy trước |
| Tool in progress bar có CR | Log xuất hiện control chars | Plain/JSON log mode nếu hỗ trợ |
| Tool hỏi “Retry?” | Không có người quyết định | Retry hữu hạn, có điều kiện |
| Tool gọi pager | Pager chờ thao tác trên TTY | Chế độ no-pager của tool nếu có |

Không đưa mật khẩu hoặc những câu trả lời nguy hiểm qua <code>echo password | command</code> rồi coi là interface ổn định. Cách này dễ rò secret và dễ sai khi thứ tự prompts thay đổi.

### 9.1. Vì sao không có TTY vẫn có thể bị treo?

Một process có stdin là pipe đang mở nhưng producer chưa gửi dữ liệu có thể block khi đọc, ngay cả khi nó không có controlling terminal. Do đó, kiểm tra <code>isatty</code> hoặc <code>[[ -t 0 ]]</code> chỉ giúp nhận diện luồng, không thay thế **timeout và hợp đồng input**.

## 10. Exit status là giao diện cho scheduler

Một automation runner thường cần biết **thành công hay thất bại qua exit status**, không qua màu dòng chữ hoặc prompt.

Trên POSIX-like systems, status 0 thường chỉ thành công; khác 0 là trạng thái đặc biệt hoặc thất bại theo hợp đồng chương trình. Một số lệnh dùng nonzero cho “không có kết quả” — cần phân loại theo tài liệu của tool.

### 10.1. Logging không được che mã lỗi

~~~bash
some-command
rc=$?
printf 'Command exited with status %s\n' "$rc"
exit "$rc"
~~~

<code>$?</code> phải được chụp **ngay sau command cần kiểm tra**. Nếu bạn <code>printf</code> trước khi chụp, status có thể là của <code>printf</code> thay vì <code>some-command</code>.

### 10.2. Output đẹp không có nghĩa job đã thành công

~~~bash
printf 'Success\n'
exit 1
~~~

Process này in “Success” nhưng trả lỗi. Ngược lại, một script có thể trả 0 nhưng output file thiếu hoặc không hợp lệ. Do đó, tiêu chí thành công phải gồm **exit status và những điều kiện hậu kiểm đã định nghĩa**.

### 10.3. AND/OR list có thể đổi status cuối

~~~bash
do_first && do_second
do_first || log_failure
~~~

Nếu <code>log_failure</code> chỉ in một dòng rồi trả 0, toàn bộ OR list có thể kết thúc status 0. Muốn preserving failure, capture code và return/exit rõ; không để lệnh logging cuối quyết định kết quả nghiệp vụ.

## 11. Bash: set -euo pipefail là công cụ hỗ trợ, không phải contract hoàn chỉnh

Một Bash script có thể dùng:

~~~bash
set -euo pipefail
~~~

- <code>-e</code> (<code>errexit</code>) yêu cầu shell dừng ở một số lỗi, **nhưng có ngoại lệ cú pháp và ngữ cảnh**.
- <code>-u</code> (<code>nounset</code>) phát hiện một số phép tham chiếu biến chưa được đặt.
- <code>pipefail</code> thay cách tính exit status của một pipeline.

Không diễn giải <code>set -e</code> là “mọi command trả nonzero sẽ lập tức dừng”, vì có các ngoại lệ trong <code>if</code>, <code>while</code>, AND/OR lists, pipelines, functions và command substitutions theo version/settings.

### 11.1. Pipeline có thể che lỗi upstream

~~~bash
false | cat
~~~

Ở Bash mặc định, status pipeline thường là status của lệnh cuối, tức <code>cat</code>, nên lỗi của <code>false</code> có thể bị che.

~~~bash
set -o pipefail
false | cat
rc=$?
printf 'Pipeline exit: %s\n' "$rc"
~~~

Với <code>pipefail</code>, pipeline có thể trả status lỗi từ một chặng; nếu nhiều chặng lỗi, quy tắc Bash chọn status lỗi của chặng ngoài cùng bên phải. Khi cần biết lỗi **của từng chặng**, xem <code>PIPESTATUS</code> ngay sau pipeline và xử lý nó trước khi chạy lệnh khác.

### 11.2. Một command “không tìm thấy” không phải luôn là lỗi hệ thống

Một số chương trình như <code>grep</code> dùng code 0 khi match, 1 khi không match, và lớn hơn 1 khi có lỗi (trong các triển khai thông dụng). Nếu “không match” là kết quả nghiệp vụ bình thường, đừng để <code>set -e</code> xử lý nó như lỗi gây dừng ngoài ý muốn.

~~~bash
grep -q 'READY' input.txt
rc=$?

case $rc in
    0) printf 'READY found\n' ;;
    1) printf 'READY not present\n' ;;
    *) printf 'grep failed: %s\n' "$rc" >&2; exit "$rc" ;;
esac
~~~

Nếu bật <code>set -e</code>, command mong đợi nonzero cần đặt trong **một conditional context** có chủ đích, ví dụ <code>if grep ...; then ... else ... fi</code>, rồi phân biệt status theo contract. Không lẫn lỗi I/O với kết quả “không có record”.
## 12. Mẫu Bash không tương tác với argument bắt buộc

Ví dụ dưới đây nhận **đúng một path**, đếm số byte LF trong file và in kết quả dưới dạng key-value. Script chỉ đọc file, không hỏi người dùng, không đòi quyền cao hoặc thay PATH:

~~~bash
#!/usr/bin/env bash
set -u
set -o pipefail

usage() {
    printf 'Usage: %s INPUT_FILE\n' "${0##*/}" >&2
}

if (( $# != 1 )); then
    usage
    exit 2
fi

input_file=$1

if [[ ! -f $input_file || ! -r $input_file ]]; then
    printf 'Input must be a readable regular file\n' >&2
    exit 2
fi

if ! line_count=$(wc -l < "$input_file"); then
    printf 'Cannot read input file\n' >&2
    exit 1
fi

printf 'lf_count=%s\n' "$line_count"
exit 0
~~~

**Điểm thiết kế:**

- Thiếu/thừa argument **trả lỗi** chứ không gọi <code>read</code>.
- Dùng <code>"$input_file"</code> để truyền một path có khoảng trắng.
- Chỉ đọc file, không mở editor, không tạo temp artifacts.
- stdout mang kết quả máy đọc được; stderr dành cho chẩn đoán.
- Kết quả thành công và thất bại có status xác định.
- Không giả định cwd là project root nếu caller truyền absolute path.
- Không chuyển giá trị input thành shell code bằng <code>eval</code>.

**Giới hạn của <code>wc -l</code>:** nó thường đếm LF, không phải số dòng logic của editor. File kết thúc bằng một đoạn text không có LF sẽ có kết quả khác bộ đọc dòng của .NET/Python. Đừng dùng mẫu này cho binary hoặc format không có hợp đồng LF.

### 12.1. Kiểm tra đường thất bại trước khi dùng trong CI

Nếu script được lưu dưới tên <code>count-lf.sh</code>, một phép thử không có argument:

~~~bash
# Chạy từ thư mục thử nghiệm:
# ./count-lf.sh </dev/null
# printf 'Exit status: %s\n' "$?"
~~~

Nó phải báo usage và trả status nonzero **ngay**, không chờ bàn phím. Với input path không tồn tại, script cũng phải thất bại rõ ràng; với file hợp lệ, stdout phải đúng schema.

### 12.2. Mặc định ngầm có thể tạo lỗi khác nhau theo cwd

~~~bash
input_file=${1:-input.txt}
~~~

Mẫu default này hợp lý chỉ khi hợp đồng job cho phép <code>input.txt</code> và cwd được quản lý. Nếu scheduler chạy ở thư mục khác, script có thể đọc nhầm file cùng tên hoặc báo không tìm thấy. Với tác vụ quan trọng, yêu cầu path explicit thường dễ kiểm tra hơn.

## 13. Điều chỉnh terminal behavior mà không thay logic nghiệp vụ

### 13.1. TTY chỉ nên điều khiển presentation

~~~bash
if [[ -t 1 ]]; then
    output_style=human
else
    output_style=plain
fi
~~~

Có stdout TTY có thể giúp quyết định có hiển thị màu/progress bar. Nhưng TTY không phải bằng chứng có người sẵn sàng xác nhận lệnh xóa, cũng không phải cơ chế authorization.

### 13.2. Nếu không cần stdin, cung cấp EOF rõ

~~~bash
# Chỉ với công cụ không cần dữ liệu stdin:
# some-tool --input-file input.dat </dev/null
~~~

Khi đó một thao tác đọc stdin sẽ gặp EOF thay vì chờ bên gửi. Nhưng chương trình có thể cố đọc <code>/dev/tty</code>, mở GUI hoặc dùng một protocol riêng. Cách này không thay thế interface noninteractive chính thức hoặc timeout.

### 13.3. Màu sắc, progress và buffering thay đổi

Một native tool có thể bật ANSI colors khi stdout là TTY, ghi progress bằng CR lên stderr, và buffer dữ liệu nhiều hơn khi ghi vào pipe/file. Từ terminal sang log collector, thứ tự/thời điểm output có thể khác, thậm chí job đã làm việc lâu mà log không có dòng mới.

Dùng tùy chọn <code>--no-color</code>, <code>--no-progress</code>, <code>--format json</code> hoặc plain logging **nếu chính tool hỗ trợ**. Không suy rằng mọi tool hiểu cùng tên flags. Nếu cần theo dõi thời gian sống, dùng health checks/timeouts thay vì dựa vào một progress bar.

### 13.4. Không nhất thiết phải có shell để gọi tool

Một số CI runners/process APIs nhận **executable path và argv dạng danh sách** trực tiếp. Khi không cần pipe, globbing hoặc shell language, cách gọi trực tiếp giúp giảm việc parse lại arguments và phụ thuộc shell profile. Nếu launcher nhận command string, cần biết **shell nào sẽ parse nó** trước khi thêm quote theo cú pháp Bash/PowerShell/CMD.

## 14. PowerShell: -NonInteractive và -NoProfile giải quyết hai vấn đề khác nhau

Trong môi trường có PowerShell 7+, một invocation điển hình:

~~~powershell
pwsh -NoProfile -NonInteractive -File ./job.ps1 -InputPath ./input.txt
~~~

Trên Windows PowerShell 5.1, executable thường là <code>powershell.exe</code>. Hãy pin runtime và kiểm thử invocation trong đúng môi trường thực tế.

| Tùy chọn | Điều nó chủ yếu kiểm soát | Không tự giải quyết |
| --- | --- | --- |
| <code>-NoProfile</code> | Không chạy PowerShell profile scripts theo quy tắc startup | OS environment vẫn kế thừa |
| <code>-NonInteractive</code> | Không cho host prompts hướng tới người dùng | Native program có thể tự đọc stdin/TTY |
| <code>-File</code> | Chạy script từ file được chỉ định | Không tự validate parameters |
| <code>-Command</code> | Chạy command text theo parser | Không bảo đảm quoting qua nhiều launcher |
| <code>-EncodedCommand</code> | Truyền command text qua dạng mã hóa | Không phải sanitizer hoặc bảo mật |

### 14.1. Read-Host không phù hợp khi không có input

~~~powershell
# Không dùng nếu job đòi noninteractive operation:
$name = Read-Host 'Enter name'
~~~

Với <code>-NonInteractive</code>, nhiều tương tác host sẽ thất bại thay vì prompt. Đây là dấu hiệu cần chuyển sang <code>param()</code>, file input hoặc config, không phải lý do tắt cờ trong runner rồi hy vọng có người trả lời.

### 14.2. -WhatIf và -Confirm không phải flags của mọi chương trình

Những cmdlets hỗ trợ <code>ShouldProcess</code> có thể nhận <code>-WhatIf</code> và <code>-Confirm</code>, nhưng các flags này **không** áp dụng cho mọi native tool. Cũng đừng đặt confirmation preferences để bỏ qua kiểm tra an toàn một cách mù quáng. Hãy chọn action và scope rõ ràng trước khi đưa nó vào CI.
## 15. PowerShell: error records, exceptions và native exit code

PowerShell không chỉ có stdout/stderr dạng text; pipeline giữa cmdlets còn truyền objects và những luồng như error, warning, verbose, debug, information. Một cmdlet có thể phát **non-terminating error** rồi script vẫn chạy tiếp.

### 15.1. Đưa lỗi quan trọng thành terminating error

~~~powershell
Get-Item -LiteralPath './input.txt' -ErrorAction Stop
~~~

<code>-ErrorAction Stop</code> thường cho phép <code>try/catch</code> bắt lỗi của cmdlet phù hợp. <code>$ErrorActionPreference = 'Stop'</code> có thể được đặt **trong script/job cần nó**, nhưng cần hiểu ảnh hưởng lên những cmdlets khác. Không gán một preference global ở terminal của user chỉ để phục vụ một lệnh.

### 15.2. Native command phải kiểm tra mã thoát của native

~~~powershell
# Minh họa nếu native-tool.exe có sẵn và được phép chạy:
# & 'C:\Tools\native-tool.exe' '--check'
# $rc = $LASTEXITCODE
# if ($rc -ne 0) { exit $rc }
~~~

<code>$LASTEXITCODE</code> thường chứa code của native executable vừa chạy, còn <code>$?</code> là một cờ Boolean liên quan thành công của statement/pipeline PowerShell, **không phải mã lỗi số của native**.

Một số phiên bản PowerShell có cơ chế native command error handling khác nhau, chẳng hạn tùy chọn đặc biệt liên quan <code>$PSNativeCommandUseErrorActionPreference</code>. Không nên copy mẫu xử lý lỗi dựa vào phiên bản mà chưa kiểm thử trên runtime thực; khi cần, capture <code>$LASTEXITCODE</code> ngay sau native command và kiểm tra rõ.

### 15.3. Đối tượng không phải là text được format trên terminal

~~~powershell
[pscustomobject]@{
    Status = 'ok'
    Processed = 4
} | ConvertTo-Json -Compress
~~~

Với output máy đọc, dùng JSON/CSV hoặc schema cụ thể. <code>Format-Table</code> dành cho presentation, không phải giao thức dữ liệu ổn định; việc parse spacing của bảng text trong CI dễ vỡ khi độ rộng terminal và host thay đổi.

### 15.4. Encoding và line endings cần chỉ định

Windows PowerShell 5.1 thường dùng các default encoding khác PowerShell 7+, ví dụ với <code>Out-File</code>. Nếu JSON/report được ký số, kiểm tra hash hoặc đọc bởi Unix tool, chỉ định encoding ở điểm ghi phù hợp và xác minh raw bytes, BOM, CRLF/LF. Đừng coi hai file trông giống nhau trong console là byte-identical.

## 16. PowerShell: script mẫu có input và kết quả rõ ràng

Một script kiểm tra file text mà không hỏi người dùng:

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string] $InputPath
)

$ErrorActionPreference = 'Stop'

try {
    $resolved = Resolve-Path -LiteralPath $InputPath -ErrorAction Stop
    $fullPath = $resolved.ProviderPath

    if (-not [IO.File]::Exists($fullPath)) {
        throw 'Input must be a regular file'
    }

    $lineCount = 0
    foreach ($line in [IO.File]::ReadLines($fullPath)) {
        $lineCount++
    }

    [pscustomobject]@{
        Status = 'ok'
        LineCount = $lineCount
    } | ConvertTo-Json -Compress

    exit 0
}
catch {
    [Console]::Error.WriteLine('Job failed to read the input')
    exit 1
}
~~~

**Điểm tốt:** <code>param()</code> cung cấp input rõ; <code>Resolve-Path -LiteralPath</code> tránh glob; <code>ReadLines</code> đọc theo iterator thay vì nạp toàn file; JSON đi stdout; lỗi ở stderr; success/failure status được khai báo.

**Các giới hạn cần ghi nhớ:**

- <code>[Parameter(Mandatory=$true)]</code> có thể gây prompt khi thiếu value nếu host interactive; launcher cần truyền tham số đầy đủ hoặc chạy noninteractive để trường hợp thiếu input **fail** thay vì hỏi.
- Parameter binding có thể thất bại **trước khi body script chạy**; việc mapping lỗi đó thành exit code phụ thuộc cách launcher gọi PowerShell và cần kiểm thử.
- Bộ đọc <code>ReadLines</code> đếm **dòng logic**; khác với <code>wc -l</code> đếm byte LF nếu file không có newline cuối.
- Việc đọc file lớn, encoding đặc biệt hoặc file được thay đồng thời có thể cần logic/limits riêng; đây là demo, không phải parser tổng quát cho dữ liệu bất kỳ.
- JSON output có thể cần schema version khi tích hợp nhiều producers/consumers.

## 17. CMD batch: tránh pause, choice và set /p trong job tự động

Batch có thể chạy bình thường khi mở console nhưng lỗi với Windows Task Scheduler nếu chờ input từ <code>pause</code>, <code>choice</code> hoặc <code>set /p</code>. Nếu đó là một command xử lý file, hãy dùng argument:

~~~bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

if "%~1"=="" (
    echo Usage: job.cmd INPUT_FILE 1>&2
    endlocal
    exit /b 2
)

if not exist "%~1" (
    echo Input does not exist 1>&2
    endlocal
    exit /b 2
)

type "%~1"
set "task_rc=%ERRORLEVEL%"
endlocal & exit /b %task_rc%
~~~

Đây là file <code>.cmd</code> được chạy trong CMD, không phải lệnh copy nguyên từng dòng vào PowerShell. <code>%~1</code> lấy batch parameter thứ nhất đã bỏ cặp quote bao ngoài; <code>type</code> đọc/hiển thị file theo hành vi CMD và code page. Không dùng mẫu này như trình xử lý file nhị phân hoặc input path chưa tin cậy có mọi metacharacter; CMD parser có nhiều pha mở rộng và quoting phức tạp.

### 17.1. setlocal/endlocal là cơ chế khôi phục environment tạm

~~~bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "LESSON_MODE=check"

rem Do only the intended task.

endlocal
~~~

<code>setlocal/endlocal</code> giới hạn thay đổi biến môi trường trong batch, nhưng **không tự khôi phục cwd** sau <code>cd</code>; dùng <code>pushd/popd</code> nếu cần. Không tự hoàn tác file, registry hoặc service được tạo/đổi bởi command.

### 17.2. Giữ ERRORLEVEL trước cleanup

Trong CMD, một số lệnh như <code>setlocal</code>, <code>popd</code> hoặc logging có thể thay status. Capture <code>%ERRORLEVEL%</code> đúng lúc ngoài compound block, rồi trả số code đã lưu có chủ đích.

Nếu đọc status trong một khối <code>( ... )</code>, <code>%ERRORLEVEL%</code> có thể đã được expand **trước** khi command chạy; delayed expansion <code>!ERRORLEVEL!</code> khi bật có thể phản ánh status mới hơn. Không tạo biến environment thật tên ERRORLEVEL, và nhớ <code>IF ERRORLEVEL N</code> là kiểm tra **>=N**, không phải bằng N.

## 18. Chạy bằng SSH và remote shell: một lớp ngữ cảnh bổ sung

Một lệnh chạy tay khi SSH vào máy chủ có thể khác hẳn lệnh được thực thi qua automation:

~~~bash
# Minh họa, không tự kết nối hệ thống ngoài:
# ssh server 'some-command --check'
~~~

Trong phiên SSH tương tác, bạn có thể nhận login shell, PTY, terminal width, agent forwarding hoặc profile. Trong remote command không tương tác, shell có thể **không phải login interactive shell**, HOME/PATH khác và không có terminal.

### 18.1. Không ép cấp PTY chỉ để command chạy

SSH có các tùy chọn cấp hoặc không cấp pseudo-terminal tùy nhu cầu. Việc cấp PTY có thể đổi buffering, line endings, signal/job control và cách chương trình format output. Nó **không tự sửa** lỗi command cần input hoặc credentials chưa được chuẩn bị.

Nếu một tool đòi TTY để đăng nhập, hãy xem nó có noninteractive authentication method được hỗ trợ không; đừng xây dựng automation dựa vào việc giả lập bấm phím với secrets.

### 18.2. Đừng dùng SSH agent hay known_hosts theo kiểu bỏ xác minh

Một workflow unattended cần biết **server identity** và cách lấy credentials. Không tự tắt host-key checking hoặc đưa private keys vào logs. Quản lý host keys qua nguồn tin cậy, dùng account quyền tối thiểu và credential lifetime được giới hạn.

### 18.3. Exit status của remote command có thể khác kết quả hệ thống đích

Nếu SSH connection thất bại, shell command ở remote có thể **chưa chạy**. Mã lỗi của lệnh SSH lúc đó thuộc tầng kết nối/launcher, không phải lỗi nghiệp vụ của <code>some-command</code>.

Nếu remote command khởi chạy background task rồi SSH kết thúc, status 0 của SSH không tự chứng minh task nền đã hoàn tất. Cần giao thức chờ, kiểm tra process/job hoặc artifact xác định.
## 19. Cron: ít environment hơn và không có phiên terminal của developer

Trong Unix/Linux, cron có thể chạy một command theo lịch từ crontab với **environment do cron thiết lập**, không phải bản sao interactive terminal hiện tại.

Ví dụ một dòng cron để đọc/hiểu:

~~~crontab
# MINH HỌA; không tự thêm vào crontab của máy thật.
# Mỗi ngày lúc 02:30 theo timezone của cron:
30 2 * * * /usr/bin/env bash /opt/example/jobs/check.sh
~~~

Năm trường thời gian thông dụng là **phút, giờ, ngày trong tháng, tháng, thứ trong tuần**. Cron dialect/triển khai có khác nhau; đặc biệt <code>%</code> trong command field của một số cron implementations có ý nghĩa đặc biệt (được dịch thành newline/stdin) nên không thể tùy tiện chép mọi command shell vào crontab.

### 19.1. Những khác biệt cần xem

| Yếu tố | Terminal cá nhân | Cron job |
| --- | --- | --- |
| PATH | Có thể do Bash profile/version manager thêm | Thường tối giản theo cron/config |
| Cwd | Đã được người dùng <code>cd</code> | Tùy crontab/implementation, thường khác project |
| TTY/stdin | Có thể có bàn phím | Thường không có TTY |
| Shell | Theo login shell hiện tại | Crontab có thể dùng <code>SHELL</code> hoặc shell mặc định riêng |
| HOME/identity | Theo session | Theo account/job configuration |
| Output | Hiển thị terminal | Mail/log hoặc collector tùy thiết lập |
| Timezone | Theo phiên/máy | Cron daemon và biến TZ/CRON_TZ tùy triển khai |

**Không mặc định** cron luôn chạy Bash hay nạp <code>~/.bashrc</code>. Nếu script cần Bash, có shebang phù hợp và cách gọi interpreter được xác định; test tại môi trường scheduler thật.

### 19.2. Đường dẫn tuyệt đối và environment gọn

Trong một job, hãy định nghĩa rõ input/output locations và toolchain. Nếu app cần một thư mục làm việc, đổi cwd bên trong script với xử lý lỗi hoặc dùng wrapper được quản lý; không dựa vào việc cron được gọi từ project root.

Nếu cần credentials, dùng secret provider phù hợp với account và job policy. Đừng nhúng token hoặc password trực tiếp vào crontab khi file và output có thể bị sao chép/backup theo quy trình khác.

### 19.3. “Chạy thủ công cùng command” chưa chắc tái hiện cron

Bạn nhập <code>/opt/example/jobs/check.sh</code> trong terminal nhưng đang có PATH, locale, HOME, network session và quyền khác cron. Một bước kiểm thử tốt là tạo **process có environment chọn lọc** dưới đúng identity, trong workspace thử nghiệm, và so kết quả với job thực.

Không tự dùng <code>env -i</code> để xóa mọi biến rồi coi đó chính xác là cron: cron có thể cung cấp những biến riêng, shell riêng và security context riêng.

## 20. systemd service/timer: process identity và lifecycle do service manager quản lý

Trên nhiều Linux systems, systemd có thể chạy service theo lịch thông qua timer. Service được cấu hình bằng unit, trong đó có thể có:

- <code>ExecStart=</code> với executable/arguments.
- <code>WorkingDirectory=</code> nếu cần cwd.
- <code>User=</code>/<code>Group=</code> cho identity.
- <code>Environment=</code> hoặc cơ chế environment file và credential support phù hợp.
- Cơ chế <code>Restart=</code>, timeout, sandboxing và dependencies theo service.

### 20.1. Ví dụ cấu trúc khái niệm, không phải hướng dẫn cài service

~~~ini
# MINH HỌA cấu hình service, chỉ đọc/đánh giá:
[Service]
Type=oneshot
User=app-worker
WorkingDirectory=/opt/example
ExecStart=/opt/example/bin/checker --config /opt/example/config/check.json
~~~

Cấu trúc trên giúp chỉ định **đường dẫn và identity rõ**. Trên systemd, <code>ExecStart</code> thông thường **không phải command line được một shell tự động diễn giải**. Những cú pháp như <code>|</code>, <code>&&</code>, redirection, globbing hoặc variable expansion theo Bash không tự hoạt động như khi nhập trong Bash; cần dùng API/argument syntax theo systemd, hoặc một script được kiểm soát khi thật sự cần shell.

### 20.2. Timer không bảo đảm một job trước đã hoàn tất

Nếu task mất nhiều thời gian hơn chu kỳ hoặc có thêm trigger khác, phải hiểu systemd service lifecycle và các cơ chế tránh đồng thời. Không chỉ giả định có timer nên mọi tác vụ đều tự tuần tự/không chồng lấn trong mọi topology.

Khi dùng service manager, xác định cách timeout, cancellation, retries/restart, logs và exit status được ghi nhận. Không tự thêm <code>Restart=always</code> cho một công việc không idempotent mà chưa kiểm soát lặp.

### 20.3. Không sửa unit production chỉ để thử script

Bài học không yêu cầu <code>systemctl enable</code>, <code>daemon-reload</code> hoặc restart services. Các thao tác đó có thể thay vận hành hệ thống và cần quyền/quy trình phê duyệt. Thử hành vi script trước trong một process không đặc quyền, dùng dữ liệu test và environment mô phỏng.

## 21. CI/CD runner: mỗi step có một lifecycle riêng

Một YAML workflow có thể trông như vài lệnh liên tiếp, nhưng launcher quyết định chúng chạy trong cùng shell, process mới, container mới hay machine khác. Vì vậy phải đọc **contract của provider** thay vì suy rằng các bước chia sẻ state như terminal:

~~~yaml
# PSEUDOCODE: không phải cú pháp của một CI provider cụ thể.
jobs:
  verify:
    steps:
      - run: ./scripts/check.sh --input fixtures/sample.txt
      - run: ./scripts/report.sh --source results/check.json
~~~

### 21.1. Những giả định sai thường gặp

- “Bước trước export PATH nên bước sau chắc dùng được.” Không có bảo đảm nếu mỗi step tạo process/environment riêng.
- “File tôi tạo trong step 1 chắc có ở step 2.” Nó phụ thuộc workspace, container, artifact passing và isolation.
- “CI runner được đăng nhập cloud vì máy developer đã login.” Credentials/session không tự chuyển.
- “Khi một step in error, workflow tự fail.” Tùy shell/error policy và exit code.
- “Dòng command được parse bởi Bash.” Provider có thể dùng <code>sh</code>, Bash, PowerShell hoặc CMD theo OS/config.
- “Dùng secret trong một biến env là an toàn vì runner là CI.” Secrets vẫn có thể lộ qua output, command tracing, process arguments hoặc artifacts.

### 21.2. Một giao diện step tốt

Mỗi step nên xác định:

1. **Inputs**: paths, arguments, config, secrets qua provider đúng chức năng.
2. **Toolchain**: executable version và nguồn package tin cậy.
3. **Working directory**: explicit hoặc tính từ workspace variable chính thức.
4. **Output**: artifact/schema và vị trí được quản lý.
5. **Success criteria**: exit status cùng những kiểm tra hậu điều kiện quan trọng.
6. **Cleanup**: tài nguyên tạm, process, lock.
7. **Timeout và retry policy**: có giới hạn, không vô hạn.
8. **Permissions**: service account và quyền repo/cloud tối thiểu.

### 21.3. Build chạy trong cùng shell khác mỗi step tách process

Một shell step có thể chứa:

~~~bash
export LESSON_MODE=build
./build.sh
./test.sh
~~~

Tại đây <code>test.sh</code> chạy từ shell đang giữ <code>LESSON_MODE=build</code>, trừ khi launcher hoặc script chủ động cách ly. Nếu provider tạo process mới cho mỗi <code>run</code> step, biến export trong step trước thường **không tự chuyển** sang step sau.

Muốn chuyển dữ liệu thực giữa steps, dùng cơ chế environment/output/artifact chính thức của CI provider, tránh dựa vào việc process state còn sống.

## 22. Windows Task Scheduler: “Run whether user is logged on” không giống terminal

Trên Windows, Task Scheduler có thể chạy ứng dụng theo user account, logon type và trigger khác với cách bạn mở PowerShell/CMD tương tác.

### 22.1. Những điểm cần quy định

- **Program/script:** executable thực, ví dụ đường dẫn đầy đủ tới <code>powershell.exe</code>, <code>pwsh.exe</code> hoặc binary.
- **Arguments:** đường dẫn script và parameters được quote theo launcher phù hợp.
- **Start in (working directory):** nơi app sử dụng đường dẫn tương đối khi cấu hình hỗ trợ.
- **User/security options:** account, quyền, profile/desktop interaction.
- **Timeout/overlap policy:** xử lý job chạy lâu hoặc trigger thêm.
- **Logging:** file hoặc Event Log/collector, không dựa vào console window.
- **Credentials:** cơ chế được Windows và tổ chức hỗ trợ, không ghi password literal trong script.

Ví dụ dạng ý tưởng của arguments:

~~~text
-NoProfile -NonInteractive -File "C:\Jobs\Check.ps1" -InputPath "C:\Jobs\input.txt"
~~~

Đây là chuỗi **arguments dành cho PowerShell executable**, không phải lệnh phải chép trực tiếp vào ô Program/script. Một lỗi phổ biến là điền nguyên executable và arguments vào sai field, dẫn đến executable không được tìm thấy.

### 22.2. Cửa sổ console không xuất hiện không có nghĩa job không chạy

Khi job chạy không có desktop tương tác, một <code>Read-Host</code>, MessageBox hoặc app GUI có thể không có người sử dụng. Task vẫn có thể đang chạy/treo, bị từ chối hoặc hoàn tất với code lỗi mà không có cửa sổ hiện ra.

Đọc lịch sử/kết quả job từ Task Scheduler, event logs và output được thiết kế có chủ đích. Không coi “Last Run Result = 0” là bằng chứng nghiệp vụ đã tạo artifact đúng; kiểm tra output theo hợp đồng.

### 22.3. Quyền drive mapping và network shares có thể khác

Mapped drive letters như <code>Z:</code> trong interactive user session có thể không tồn tại trong task chạy với logon/session token khác. Dùng path/network access theo cơ chế được policy cho phép, xác minh quyền share và credentials mà task thật sử dụng. Không tự nâng task lên administrator chỉ để chữa lỗi drive mapping.
## 23. Logging: stdout, stderr và dữ liệu cho máy đọc

Một người chạy tay có thể dựa vào màu terminal, tiến trình trên một dòng, cursor movement hoặc text được căn bảng. Scheduler thường chỉ thấy các **byte streams được ghi nhận vào log**.

### 23.1. Đừng trộn kết quả có cấu trúc với dòng debug

Một command xuất JSON để bước kế tiếp đọc:

~~~bash
printf '{"status":"ok","count":3}\n'
~~~

Nếu trước đó script in:

~~~bash
printf 'Starting...\n'
~~~

trên cùng stdout, consumer kỳ vọng một JSON document có thể parse thất bại.

Quy tắc thực hành:

- **stdout:** kết quả được công bố theo contract; nếu là JSONL, mỗi dòng phải là JSON value hợp lệ theo schema.
- **stderr:** chẩn đoán, warnings và progress dành cho log.
- **exit status:** điều kiện thành công/thất bại được orchestration đọc.
- **artifacts:** dữ liệu dài hạn có đường dẫn, encoding, ownership và schema rõ.

Không dùng lời “stderr luôn là lỗi nghiêm trọng”: một tool có thể ghi progress vào stderr nhưng trả 0. Cần dựa vào status và contract riêng của tool.

### 23.2. Chuyển hướng có thể thay semantics

Trong Bash:

~~~bash
some-command > job.stdout.log 2> job.stderr.log
~~~

hai streams được lưu riêng. Một cách khác:

~~~bash
some-command > combined.log 2>&1
~~~

trộn stderr vào cùng vị trí stdout. Thứ tự do buffering và cách process ghi có thể khiến các dòng **không giống thứ tự xuất hiện trên terminal**. Nếu một chương trình ghi binary data ra stdout, không ghép stderr vào cùng stream rồi đưa cho parser dữ liệu.

**Chỉ dùng các lệnh này trong workspace có quyền ghi và tên file log được kiểm soát.** Nếu file tồn tại, <code>></code> thường sẽ ghi đè nó; với logs production cần rotation, append policy, permissions và concurrency.

### 23.3. Log timestamp và timezone phải có quy ước

Thời gian <code>2026-01-01 08:00</code> mơ hồ nếu không biết timezone. Trong automation, nên ghi ISO 8601 với offset hoặc UTC, và có correlation/job ID để gom events.

Không đổi toàn bộ locale/timezone của máy để sửa một script; thiết lập output format ở cấp job/app và xác minh hệ đích hỗ trợ. Nếu sử dụng <code>date</code>, chú ý GNU/BSD flags không hoàn toàn giống nhau.

### 23.4. Không log secrets bằng debug tracing

~~~bash
# Không bật tracing toàn cục nếu command có secret trong args/env:
# set -x
# some-tool --token "$API_TOKEN"
~~~

<code>set -x</code> có thể in các command sau expansion; secret có thể lộ trong logs. Những cách như in toàn bộ <code>env</code>, <code>$PSBoundParameters</code> hoặc argument list cũng có nguy cơ lộ dữ liệu.

Khi cần debug, ghi **tên biến**, trạng thái set/unset, sanitized path, version và mã lỗi; dùng secret masking của provider nhưng không xem masking là bảo vệ tuyệt đối cho mọi biểu diễn của credential.

## 24. Timeout: không thể phụ thuộc người dùng bấm Ctrl+C

Khi chạy tay, người vận hành thấy lệnh chờ lâu và có thể bấm Ctrl+C. Một job không tương tác phải có **thời hạn thực thi hoặc policy xử lý job treo**.

### 24.1. Có nhiều loại timeout

| Timeout | Bảo vệ điều gì? | Ví dụ |
| --- | --- | --- |
| Connect timeout | Kết nối tới service/host | Không chờ DNS/socket vô hạn |
| Read/request timeout | Nhận response | Backend không trả dữ liệu |
| Operation timeout | Một bước nghiệp vụ | Compiler/test stage chậm bất thường |
| Job deadline | Toàn bộ workflow | Scheduler/CI dừng quá thời lượng |
| Lock acquisition timeout | Chờ tài nguyên đang dùng | Hai jobs tranh output |
| Graceful shutdown period | Thời gian để cleanup sau tín hiệu | Gửi TERM trước KILL nếu platform hỗ trợ |

Một timeout ở tầng command **không tự cấu hình tất cả network/library calls**, và một HTTP timeout **không tự bảo đảm job tổng dừng**. Chọn timeout theo đặc tính công việc, dữ liệu và SLO của hệ thống.

### 24.2. Ví dụ GNU timeout trên Linux

~~~bash
# Minh họa cho một lệnh đọc, không cần sửa hệ thống:
timeout 10s /usr/bin/true
rc=$?
printf 'Exit status: %s\n' "$rc"
~~~

Với GNU coreutils <code>timeout</code>, code 124 thường biểu thị timeout theo mặc định; những code khác còn phụ thuộc command, signals và options. macOS/BSD hoặc Windows không nhất thiết có cùng <code>timeout</code> CLI/semantics. Đừng gọi <code>timeout 10s</code> là POSIX universal.

Nếu công việc khởi chạy **background descendants**, phải xem policy process group/job object của launcher; kill parent không luôn dừng được mọi children. Tài nguyên ngoài process còn cần reconciliation.

### 24.3. Timeout cũng cần cleanup và status rõ

Nếu job bị dừng, xác định:

- Có ghi file dở hoặc transaction chưa commit không?
- Có process/server con còn sống không?
- Có cần xóa file temp/lock hoặc đánh dấu job là interrupted?
- Orchestrator sẽ retry hay báo lỗi cho người vận hành?
- Timeout có phải expected result hay incident?

Không giả định <code>trap</code>/<code>finally</code> luôn chạy khi OS kill mạnh hoặc máy mất điện. Workflow quan trọng có thể cần cơ chế **lease, TTL hoặc dọn tồn đọng độc lập**.

## 25. Retry: khác hoàn toàn với nhấn Enter chạy lại

Khi chạy tay, người dùng có thể quan sát lỗi rồi quyết định thử lại. Automation cần định nghĩa **lỗi nào có thể retry**, **bao nhiêu lần**, **đợi bao lâu** và **có nhân đôi tác động hay không**.

### 25.1. Phân loại lỗi trước khi retry

| Loại tình huống | Retry tự động? | Lý do |
| --- | --- | --- |
| Network timeout tạm thời | Có thể, hữu hạn | Một lần sau có thể thành công |
| HTTP 429 kèm Retry-After | Theo contract/rate limit | Tránh tăng tải |
| File input không tồn tại | Thường không | Retry không tự tạo input |
| Thiếu argument | Không | Lỗi cấu hình |
| Access denied do policy | Không mặc định | Retry không cấp quyền |
| Dữ liệu/schema không hợp lệ | Thường không | Input phải được sửa |
| Lệnh gửi tiền/tạo giao dịch | Chỉ khi idempotency đã được thiết kế | Tránh nhân đôi giao dịch |
| Một command đã commit thành công nhưng response mất | Không retry mù quáng | Không biết trạng thái thực |

### 25.2. Backoff có giới hạn

Một retry policy có thể có:

- **Maximum attempts** cố định.
- **Exponential backoff** hoặc một delay phù hợp.
- **Jitter** để tránh nhiều workers retry đồng loạt.
- **Overall deadline** tính cả các lần thử.
- **Retryable-status classification** dựa trên contract tool/protocol.
- **Idempotency key** hoặc bước kiểm tra trạng thái khi có side effects.

Không dùng vòng <code>while true; do ...; done</code> để retry vô hạn mà không có điều kiện dừng và giám sát.

### 25.3. Ví dụ Bash chỉ minh họa trạng thái lệnh

~~~bash
#!/usr/bin/env bash

max_attempts=3
attempt=1

while (( attempt <= max_attempts )); do
    if /usr/bin/true; then
        printf 'Attempt %s succeeded\n' "$attempt"
        exit 0
    fi

    printf 'Attempt %s failed\n' "$attempt" >&2
    (( attempt++ ))

    if (( attempt <= max_attempts )); then
        sleep 1
    fi
done

printf 'All attempts failed\n' >&2
exit 1
~~~

Ví dụ dùng <code>/usr/bin/true</code> để tránh thao tác nguy hiểm; nó **không mô tả retry classification thực tế**. Trong job thật, không nên retry mọi loại nonzero. Đặc biệt, nếu dùng <code>set -e</code> thì command dự kiến có thể thất bại nên được chạy trong conditional context như <code>if ...; then ... fi</code> thay vì để script kết thúc giữa chừng.

### 25.4. Retry error không đồng nghĩa cleanup failure

Nếu một attempt tạo file tạm rồi thất bại, trước khi thử lại phải biết file đó có thể reuse/xóa hay không. Không xóa files của worker khác chỉ vì tên giống. Tránh retry khi chưa rõ attempt trước đã commit/ghi output hay chưa.

## 26. Idempotency: chạy lại cùng job có an toàn không?

**Idempotent** nghĩa là cùng một thao tác được áp dụng lặp trong những điều kiện xác định không gây thêm thay đổi ngoài trạng thái mong muốn. Trong automation, tính lặp an toàn thường quan trọng hơn trải nghiệm prompt của người dùng.

Ví dụ:

- Tạo directory bằng operation chỉ đảm bảo nó tồn tại thường dễ idempotent hơn “mỗi lần tạo một directory mới”.
- Ghi cùng nội dung vào file được quản lý thông qua replace có kiểm soát thường dễ idempotent hơn append một record mới mỗi lần.
- Tạo một resource ở cloud mà không kiểm tra resource đã tồn tại có thể tạo nhiều bản.
- Gửi email/trigger deployment lặp lại cần de-duplication hoặc idempotency key nếu hệ thống hỗ trợ.

### 26.1. At-least-once trigger và trạng thái không chắc chắn

Scheduler/queue có thể kích hoạt job lại sau khi mất kết nối, dù attempt trước **đã thực hiện phần side effect** rồi. Nếu runner chỉ biết “timeout” thì nó không nhất thiết biết command đã hoàn tất ở hệ ngoài hay chưa.

Do đó, một job production cần xem xét:

1. Mỗi invocation có **job ID hoặc idempotency key** ổn định không?
2. Có kiểm tra trạng thái trước khi tạo resource không?
3. Có thể commit theo transaction/atomic rename không?
4. Nếu crash giữa chừng, có phân biệt partial với completed không?
5. Có cơ chế reconcile khi trạng thái remote không chắc chắn không?

### 26.2. Không tự dùng --force làm idempotency

Một command “ghi đè mọi thứ không hỏi” có thể chạy lặp được về mặt cơ học nhưng vẫn phá thay đổi của người khác. Idempotency phải gắn với **ownership, expected version/state và điều kiện ghi**, không phải cứ sử dụng <code>--force</code> là an toàn.

### 26.3. Chạy tay có thể giám sát bằng mắt; máy cần invariants

Ví dụ một thao tác ghi report nên bảo đảm:

- File report có schema hợp lệ.
- Tên output thuộc thư mục job được sở hữu.
- Không overwrite artifact ngoài job scope.
- Nếu output đã tồn tại, có policy versioning/compare/checksum.
- Mã lỗi phản ánh cả ghi file và validate sau ghi.

**“Không có prompt” chỉ là điều kiện cần, không đủ** cho một automation có thể chạy lặp an toàn.
## 27. Chạy đồng thời: hai job có thể tranh cùng dữ liệu

Trong terminal, người dùng thường chạy một lần và nhìn kết quả trước khi chạy lại. Nhưng scheduler, webhook hoặc CI có thể kích hoạt **nhiều instances đồng thời**. Khi hai jobs cùng ghi một output path hoặc sửa một resource, kết quả có thể không dự đoán được dù từng job riêng lẻ chạy đúng.

### 27.1. Những race conditions thường gặp

- Cả hai jobs kiểm tra “file chưa tồn tại”, rồi cùng tạo; bước kiểm tra và bước tạo **không atomic**.
- Job A ghi artifact trong khi Job B đang đọc nó.
- Job B xóa temp directory của Job A vì dùng cùng tên.
- Hai workers cùng append log mà không có format/locking phù hợp.
- Cùng một cloud resource bị tạo hai lần sau retry.
- Task A bắt đầu cleanup trong lúc Task B vẫn dùng process hoặc file của A.
- Một PowerShell runspace thay <code>$env:MODE</code> rồi runspace khác thay lại trước khi A đọc.

### 27.2. Chiến lược tránh xung đột

| Chiến lược | Phù hợp | Giới hạn |
| --- | --- | --- |
| Serial execution do scheduler quản lý | Chỉ cho phép một instance một lúc | Phải xác định behavior khi trigger mới đến |
| File lock | Nhiều processes cùng host/shared filesystem phù hợp | Lock semantics khác theo OS/filesystem |
| Database transaction / row lock | Ghi trạng thái trong database | Phải thiết kế isolation level và timeout |
| Object/version precondition | Ghi cloud/resource có version | Cần conflict handling |
| Unique temp directory | Dữ liệu tạm của từng run | Không ngăn ghi đè final output chung |
| Idempotency key | Tác vụ nhận event lặp | Cần nơi lưu key/trạng thái bền vững |
| Queue với consumer được quản lý | Điều phối tải và retry | Delivery có thể lặp; vẫn cần idempotency |

Không chọn “thêm sleep vài giây” như cơ chế đồng bộ chính. Sleep chỉ thay xác suất race, không tạo mutual exclusion.

### 27.3. Ý tưởng flock trên Linux

Trên Linux có công cụ <code>flock</code>, một pattern thường gặp là mở một lock file trong **directory được quản trị và tin cậy**, rồi giữ lock trong suốt công việc:

~~~bash
# MINH HỌA CẤU TRÚC, KHÔNG CHẠY TRÊN PATH KHÔNG THUỘC BẠN:
# lock_path=/path/owned-by-job/job.lock
# exec 9>"$lock_path" || exit 2
# flock -n 9 || { printf 'Job already running\n' >&2; exit 75; }
# ... run work while fd 9 is open ...
~~~

Cần xác minh quyền file, chống symlink/path substitution, cleanup và behavior của filesystem. <code>flock</code> không có trên mọi platform; lock file tồn tại không đồng nghĩa lock đang giữ. Exit code 75 chỉ là một **convention do job chọn**, không phải mã bắt buộc của hệ thống.

### 27.4. Đừng sử dụng một biến environment làm global lock

Environment thông thường thuộc process và được kế thừa khi child khởi chạy; nó **không phải shared atomic state giữa jobs độc lập**. Đặt <code>JOB_RUNNING=1</code> trong shell không ngăn một cron job ở process khác bắt đầu.

## 28. Cleanup, cancellation và signal khi không có người giám sát

Không tương tác không có nghĩa không bao giờ bị ngắt. Orchestrator có thể cancel job khi timeout, deploy/restart service, hoặc machine có thể mất kết nối.

### 28.1. Bẫy “cleanup cuối script là đủ”

~~~bash
#!/usr/bin/env bash

tmp_dir=$(mktemp -d) || exit 2
printf 'work\n' > "$tmp_dir/result.txt"

# Giả sử command ở giữa thất bại và script exit sớm:
# cleanup ở cuối có thể không chạy.
~~~

Nếu chỉ viết cleanup ở những dòng cuối, <code>exit</code> sớm hoặc error path có thể bỏ qua. Trong Bash, một **EXIT trap** ở đúng process/script scope thường giúp chạy cleanup khi shell kết thúc theo đường mà trap được thực thi.

### 28.2. Mẫu cleanup có ownership rõ

~~~bash
#!/usr/bin/env bash

tmp_dir=$(mktemp -d) || exit 2

cleanup() {
    # Chỉ xóa file đã biết do script này tạo.
    if [[ -f $tmp_dir/result.txt ]]; then
        rm -f -- "$tmp_dir/result.txt" ||
            printf 'Warning: failed to remove temp result\n' >&2
    fi

    rmdir -- "$tmp_dir" 2>/dev/null ||
        printf 'Warning: temp directory still exists\n' >&2
}

trap cleanup EXIT

printf 'ok\n' > "$tmp_dir/result.txt"

# ... work ...
~~~

Không sử dụng <code>rm -rf "$tmp_dir"</code> vô điều kiện khi path có thể rỗng, sai hoặc chứa tài nguyên của process khác. Nếu cleanup thất bại, giữ thông tin cảnh báo để điều tra, không công bố job “đã dọn sạch” chỉ vì task chính trả status 0.

### 28.3. Trap/finally không chạy trong mọi tình huống

- POSIX signals như <code>SIGKILL</code> không thể được trap để chạy cleanup.
- Mất điện/host crash khiến process không còn cơ hội thực thi.
- Một số job có thể bị kill cùng process group/container cứng.
- Children được detach có thể sống sau khi parent exit.
- Cleanup tự nó có thể bị lỗi I/O hoặc quyền truy cập.

Với resource quan trọng, dùng **lease, TTL, job ownership, reconciliation** hoặc service manager có chính sách thu hồi. Đây là một cơ chế quản lý trạng thái khác với đơn thuần dùng <code>trap EXIT</code>.

### 28.4. Không tách background job rồi báo “hoàn thành”

~~~bash
some-long-task &
printf 'Started task\n'
~~~

Dòng cuối thường không đợi task nền hoàn tất. Với automation cần kết quả của task, phải quản lý PID/handle, dùng <code>wait</code> hoặc API orchestrator phù hợp, phân biệt trạng thái **started** và **completed**.

~~~bash
# MINH HỌA Ý TƯỞNG:
# some-long-task &
# child_pid=$!
# wait "$child_pid"
# rc=$?
# exit "$rc"
~~~

Trong script có <code>set -e</code>, một <code>wait</code> trả nonzero có thể khiến script thoát theo ngữ cảnh; đặt nó trong conditional/error-handling đúng để cleanup và báo status được kiểm soát.

## 29. Bảng chẩn đoán: triệu chứng chỉ xảy ra khi chạy không tương tác

| Triệu chứng | Nguyên nhân thường gặp | Bước điều tra |
| --- | --- | --- |
| Job treo khi chạy trong CI | Tool đang đợi stdin, TTY hoặc network | Kiểm tra stdin/timeout, không chỉ xem log |
| Cron không tìm thấy command | PATH/shell startup khác | Kiểm tra executable path trong job context |
| File config “biến mất” | Cwd/HOME khác terminal | Kiểm tra cwd và path resolution |
| Script chạy tay đúng nhưng báo quyền lỗi trong scheduler | Account/ACL/umask khác | Kiểm tra identity và quyền file |
| Job mở editor/browser | Công cụ dùng interactive workflow | Dùng noninteractive interface chính thức |
| SSH remote chạy khác sau khi login | Login/non-login shell và PTY | Xem shell mode/env của remote command |
| Task Scheduler không có cửa sổ | Job không có interactive desktop | Kiểm tra scheduler status/logs |
| Script chờ nhập password | Authentication flow yêu cầu người dùng | Secret provider hoặc service identity |
| Lệnh dùng sudo được ở terminal nhưng CI không | Auth cache/TTY/policy khác | Xem quyền cấp, không ép prompt |
| Lệnh tạo report xong nhưng CI báo thành công sai | Exit code bị logging/cleanup che | Capture status ở đúng điểm |
| Pipeline có output nhưng upstream lỗi | Status mặc định lấy stage cuối | Kiểm tra pipefail/individual stage codes |
| PowerShell in lỗi nhưng return status 0 | Non-terminating error | Dùng error handling có chủ đích |
| Native tool lỗi nhưng script PowerShell vẫn đi tiếp | Không kiểm tra LASTEXITCODE | Capture ngay sau native call |
| Batch trong CMD in 0 dù tool lỗi | ERRORLEVEL đã bị đổi | Capture sớm, không đọc stale trong block |
| File output có ANSI/CR | Tool chọn human progress/color | Chọn plain/JSON mode |
| JSON parser lỗi do log “Starting” | Debug trộn vào stdout | Dữ liệu stdout, diagnostics stderr |
| Output bị chậm, log xuất hiện theo khối | Buffering khác khi không TTY | Biết producer flush/stream behavior |
| File hash khác giữa Windows/Linux | Encoding, BOM, newline mặc định | Xem raw bytes và writer version |
| Cùng job chạy hai lần tạo duplicate | Không có idempotency | Job ID/key, check state/transaction |
| Hai runs ghi đè artifact | Cùng output path, thiếu coordination | Job-specific paths/locks |
| Job không kết thúc sau timeout | Child detach/process group không được quản lý | Xem tree và orchestrator shutdown |
| Retry không bao giờ dừng | Loop vô hạn, không deadline | Max attempts và overall timeout |
| Task chỉ lỗi lúc DST chuyển giờ | Scheduler timezone/DST | Dùng timezone contract và kiểm thử lịch |
| Service chạy config cũ | Long-running process chưa reload | Lifecycle/restart policy chính thức |
| Cron email chứa secrets | Dump env hoặc command tracing | Bỏ secret khỏi logs và xử lý sự cố |
| Job chỉ chạy được khi user mở terminal | Phụ thuộc profile, mapped drive hoặc GUI | Tách explicit config/identity |
| File tạm còn lại sau crash | Cleanup handler không được chạy | Lease/TTL/reconcile |
| Worker A thay env của Worker B | Shared process env trong threads/runspaces | Process isolation/immutable args |
| “Last Run Result” là 0 nhưng artifact sai | Chỉ kiểm tra process status | Hậu kiểm output/schema và target |

### 29.1. Quy trình chẩn đoán theo tầng

1. **Launcher:** ai khởi chạy, khi nào, với account nào?
2. **Shell/runtime:** Bash, POSIX sh, PowerShell 5.1/7+, CMD hay native direct?
3. **TTY/stdin:** có terminal không, stdin đóng hay pipe đang mở?
4. **Cwd/PATH:** đường dẫn nào được resolve thực tế?
5. **Environment/locale:** những biến thực sự bắt buộc có đủ không?
6. **Secrets/identity:** credential provider có sẵn trong chính job context không?
7. **Arguments:** thiếu flag nào, có prompt/confirmation ẩn không?
8. **Streams:** stdout, stderr, log buffering/format có thay đổi không?
9. **Exit/status:** lệnh chính đã chạy chưa, status có bị mask không?
10. **Side effects:** output, locks, temporary data, background children?
11. **Orchestration:** timeout, retry, overlap policy, cancellation?
12. **Reproduction:** chạy thử có kiểm soát với user/env/cwd/input tương đương, rồi sửa một yếu tố mỗi lần.

Không kết luận từ một câu “No such file or directory” rằng file luôn thiếu; có thể executable interpreter, cwd, PATH hoặc một argument chứa ký tự lạ. Khi nghi ngờ, kiểm tra đường đi của command **và** dữ liệu ở đúng process.
## 30. Thí nghiệm thực hành an toàn: tự tạo môi trường “không có người nhập”

Các thí nghiệm dưới đây ưu tiên shell/process tạm, không cần root, không sửa cron/systemd/Task Scheduler, không chỉnh PATH User/Machine, không đọc dữ liệu nhạy cảm. Chạy ở **workspace thử nghiệm** và thay path tùy OS. Chúng chủ yếu giúp quan sát *sự khác biệt*, không khẳng định mô phỏng đầy đủ quyền hay policy của một production runner.

### 30.1. Thí nghiệm A — Bash interactive flag và TTY là hai câu hỏi riêng

~~~bash
printf 'Shell flags: %s\n' "$-"

case $- in
    *i*) printf 'Interactive Bash\n' ;;
    *)   printf 'Noninteractive Bash\n' ;;
esac

if [[ -t 0 ]]; then
    printf 'stdin: terminal\n'
else
    printf 'stdin: not terminal\n'
fi

if [[ -t 1 ]]; then
    printf 'stdout: terminal\n'
else
    printf 'stdout: not terminal\n'
fi
~~~

**Câu hỏi:** trong terminal, <code>$-</code> có <code>i</code> và stdin/stdout có TTY. Nếu cho stdout qua pipe, kết quả có thể đổi ở đâu?

**Gợi ý:** stdout có thể không còn là terminal, trong khi shell interactive flag và stdin vẫn giữ tính chất khác. Không suy mọi yếu tố đi cùng nhau.

### 30.2. Thí nghiệm B — stdin EOF khác stdin có dữ liệu

~~~bash
printf 'Alice\n' | (
    if IFS= read -r name; then
        printf 'Received: %s\n' "$name"
    else
        printf 'EOF before input\n' >&2
    fi
)
~~~

Và:

~~~bash
(
    if IFS= read -r name; then
        printf 'Received: %s\n' "$name"
    else
        printf 'EOF before input\n' >&2
    fi
) </dev/null
~~~

**Kỳ vọng:** ví dụ đầu đọc được <code>Alice</code>; ví dụ sau gặp EOF. Không có thí nghiệm nào đòi bấm phím. Nhưng một pipe có producer chưa đóng và chưa gửi dữ liệu có thể làm reader chờ — cần timeout khi vận hành thật.

### 30.3. Thí nghiệm C — môi trường tối giản không làm đổi parent

~~~bash
export LESSON_MODE=caller

env -i \
    PATH=/usr/bin:/bin \
    HOME=/tmp \
    LESSON_MODE=job \
    /bin/sh -c '
        printf "Child mode=%s\n" "$LESSON_MODE"
        printf "Child HOME=%s\n" "$HOME"
    '

printf 'Caller mode=%s\n' "$LESSON_MODE"
unset LESSON_MODE
~~~

**Kỳ vọng:** child nhận <code>LESSON_MODE=job</code>; parent vẫn là <code>caller</code> cho tới lúc dọn biến. Đây là thí nghiệm **lọc environment**, không phải mô phỏng đầy đủ sudo/cron/CI. Nếu <code>LESSON_MODE</code> đã tồn tại trước đó, hãy khôi phục giá trị cũ thay vì chỉ unset.

### 30.4. Thí nghiệm D — cwd do launcher quyết định

~~~bash
(
    cd /tmp || exit 2
    printf 'Inside cwd=%s\n' "$PWD"
)

printf 'Outside cwd=%s\n' "$PWD"
~~~

**Kỳ vọng:** cwd của subshell khác caller; sau khi thoát, caller vẫn ở vị trí cũ. Nếu thay <code>( ... )</code> bằng <code>{ ...; }</code> ở Bash, cwd caller có thể đổi. Thí nghiệm không tạo hoặc xóa file.

### 30.5. Thí nghiệm E — pipeline failure mà stdout vẫn xuất được

~~~bash
(
    set +e
    false | cat
    rc=$?
    printf 'Default pipeline code=%s\n' "$rc"
)
~~~

So với:

~~~bash
(
    set +e
    set -o pipefail
    false | cat
    rc=$?
    printf 'With pipefail code=%s\n' "$rc"
)
~~~

**Kỳ vọng trên Bash:** lệnh đầu thường trả pipeline status 0 từ <code>cat</code>; lệnh sau phản ánh lỗi của <code>false</code>. Việc dùng subshell giúp không thay options của phiên Bash đang học.

### 30.6. Thí nghiệm F — exit status khác nội dung log

~~~bash
(
    printf 'Success message\n'
    exit 7
)
rc=$?
printf 'Actual exit code=%s\n' "$rc"
~~~

**Kỳ vọng:** log hiển thị “Success message” nhưng <code>rc=7</code>. Đây là lý do không dùng nội dung text thay cho exit status.

### 30.7. Thí nghiệm G — một script không cần bàn phím

Nếu bạn có script đã thiết kế để nhận đúng file input, gọi từ Bash với stdin rỗng:

~~~bash
# Minh họa cho script đã được tạo theo mục 12:
# ./count-lf.sh /absolute/path/to/sample.txt </dev/null
~~~

**Kỳ vọng:** khi có input hợp lệ, script chạy mà không cần prompt. Khi thiếu argument, script báo usage/status 2. Nếu script lại chờ nhập, nó chưa đúng hợp đồng noninteractive.

### 30.8. Thí nghiệm H — PowerShell -NonInteractive phát hiện prompt

Trên máy có PowerShell 7+:

~~~powershell
# Chỉ minh họa. Dự kiến thất bại khi cần Read-Host:
pwsh -NoProfile -NonInteractive -Command 'Read-Host "Enter name"'
~~~

**Kỳ vọng:** phiên không có giao diện tương tác phải báo lỗi host prompt theo behavior của PowerShell, không phải đọc một tên từ bàn phím. Hành vi/exit code chính xác phụ thuộc phiên bản và cách host gọi; đọc message đã được sanitize khi kiểm thử.

### 30.9. Thí nghiệm I — native exit code trong PowerShell trên Windows

~~~powershell
cmd.exe /d /c exit /b 7
$rc = $LASTEXITCODE
Write-Output "Native exit code: $rc"
~~~

**Kỳ vọng:** <code>$rc=7</code>. Nếu bạn chạy một native tool khác trước khi chụp, <code>$LASTEXITCODE</code> có thể đổi. Trên Linux/macOS không có <code>cmd.exe</code>; dùng một native executable tương đương cho nền tảng đó.

### 30.10. Thí nghiệm J — CMD batch không dùng pause

Trong file batch thử nghiệm:

~~~bat
@echo off
setlocal
if "%~1"=="" (
    echo Missing argument 1>&2
    endlocal
    exit /b 2
)
echo Received argument
endlocal
exit /b 0
~~~

**Kỳ vọng:** gọi file không có argument trả status 2 ngay; có argument trả 0 và không chờ phím. Đây là mẫu rất đơn giản, không phải bộ xử lý input CMD với mọi ký tự đặc biệt.

### 30.11. Thí nghiệm K — timeout có mã lỗi khác task

Trên hệ có GNU coreutils:

~~~bash
timeout 1s sleep 5
rc=$?
printf 'Timed command status: %s\n' "$rc"
~~~

**Kỳ vọng:** với GNU <code>timeout</code> mặc định, thường trả 124 sau khi hết thời gian. Không suy rằng code đó do <code>sleep</code> tự phát; timeout là một lớp launcher. Không áp mã 124 cho mọi tool timeout trên mọi OS.

### 30.12. Thí nghiệm L — input schema rõ giúp job chạy lại

Thay vì một chương trình hỏi “dùng file nào?”, hãy tạo một fixture nhỏ trong thư mục do bạn sở hữu rồi gọi script bằng **absolute path**. Sau đó:

1. Gọi script hai lần với cùng fixture.
2. So stdout, exit code và files được tạo.
3. Kiểm tra có prompt nào xuất hiện không.
4. Gọi một lần với input không tồn tại để thấy đường lỗi.
5. Gọi từ cwd khác để xác minh script không phụ thuộc thư mục terminal.
6. Chạy với stdin <code>/dev/null</code> nếu script không cần stdin.

**Đáp án định hướng:** một job có input/output được định nghĩa rõ, không phụ thuộc cwd, và trả error nonzero khi input sai sẽ dễ được scheduler điều phối hơn một script phải hỏi người dùng. Nếu có side effects, vẫn cần kiểm tra idempotency và resource ownership.

### 30.13. Thí nghiệm M — phân biệt stderr và stdout

~~~bash
(
    printf 'result=ok\n'
    printf 'warning: demo\n' >&2
) > /dev/null
~~~

**Kỳ vọng:** stdout bị bỏ, nhưng stderr có thể vẫn hiện trên terminal. Nếu chạy dưới scheduler, stderr có thể đi vào log riêng. Không đẩy lỗi vào stdout chỉ vì muốn người dùng nhìn thấy nó khi chạy tay.

### 30.14. Thí nghiệm N — một lần chạy không chứng minh không có race

**Câu hỏi:** hai jobs cùng kiểm tra output chưa tồn tại, sau đó cùng ghi file. Tại sao chạy tuần tự 100 lần đều đúng vẫn không chứng minh chạy đồng thời an toàn?

**Đáp án:** kiểm tra “file chưa có” và ghi file là hai bước có thể bị xen kẽ. Cần atomic operation, lock hoặc version precondition phù hợp. Không tạo resource/cloud production để cố tái hiện; có thể mô phỏng logic với dữ liệu thử ở môi trường được kiểm soát.

## 31. Bài tập tự kiểm tra và đáp án

### Bài 1. Không có terminal có đồng nghĩa shell noninteractive?

**Đáp án:** không hoàn toàn. Chế độ interactive là thuộc tính shell, TTY là đặc tính của file descriptor/terminal. Một Bash noninteractive có thể được cấp PTY; một shell interactive có stdout redirect sang pipe.

### Bài 2. Shell interactive có chắc stdin/stdout/stderr đều là TTY?

**Đáp án:** không. Người dùng có thể redirect hoặc pipe một stream mà giữ những stream khác nối terminal.

### Bài 3. Cron có tự đọc ~/.bashrc của user?

**Đáp án:** không được mặc định như vậy. Hành vi startup phụ thuộc launcher/shell mode. Job cần tự khai báo những dependencies quan trọng.

### Bài 4. Vì sao relative path chạy tay được nhưng CI báo file không tồn tại?

**Đáp án:** cwd khác. Relative path được resolve theo cwd của process, không tự theo vị trí file script. Dùng đường dẫn được xác định hoặc thay cwd trong script có kiểm tra lỗi.

### Bài 5. Khi job thiếu input bắt buộc, nên làm gì?

**Đáp án:** báo lỗi nonzero nhanh, có thông điệp mô tả cách cung cấp input; không chờ prompt. Không tự lấy một file default không rõ nguồn khi có nguy cơ thao tác nhầm.

### Bài 6. Tool hỏi ghi đè, có nên dùng --force để tự động hóa?

**Đáp án:** không mặc định. Cần biết <code>--force</code> làm gì, target nào được phép ghi đè và có rollback hay không. Noninteractive không phải lý do bỏ qua kiểm tra an toàn.

### Bài 7. /dev/null bảo đảm mọi chương trình không thể hỏi người dùng?

**Đáp án:** không. Nó chỉ làm stdin đọc tới EOF; chương trình vẫn có thể mở <code>/dev/tty</code>, GUI hoặc cơ chế input khác.

### Bài 8. Tại sao một pipeline có thể trả 0 dù producer lỗi?

**Đáp án:** trên Bash mặc định, pipeline status thường lấy từ command cuối. <code>pipefail</code> thay quy tắc; nếu cần biết từng chặng thì phải thu statuses riêng.

### Bài 9. set -e bảo đảm bắt tất cả lỗi Bash?

**Đáp án:** không. Có ngoại lệ ngữ cảnh như <code>if</code>, AND/OR lists, pipelines, function calls và command substitution. Xử lý lỗi quan trọng phải có logic tường minh.

### Bài 10. PowerShell -NoProfile có tự tạo environment hoàn toàn mới?

**Đáp án:** không. Nó chỉ tránh profile startup theo quy tắc PowerShell. Process vẫn có thể nhận environment từ launcher; cần truyền/giới hạn các biến cần thiết theo job policy.

### Bài 11. PowerShell -NonInteractive có tự cung cấp câu trả lời cho Read-Host?

**Đáp án:** không. Host prompts không phù hợp có thể bị từ chối và gây lỗi, vì job thiếu input. Dùng parameters/configuration.

### Bài 12. PowerShell $LASTEXITCODE khác $? như thế nào?

**Đáp án:** <code>$LASTEXITCODE</code> thường là mã thoát số của native executable gần nhất liên quan; <code>$?</code> là cờ Boolean về thành công của statement/pipeline PowerShell. Không dùng chúng thay thế lẫn nhau.

### Bài 13. CMD IF ERRORLEVEL 2 có nghĩa đúng bằng 2?

**Đáp án:** không. Nó kiểm tra ERRORLEVEL ở ngưỡng **ít nhất 2**. Để so bằng, capture và so có chủ đích.

### Bài 14. Vì sao Task Scheduler không đọc mapped drive mà terminal đọc được?

**Đáp án:** mapped drive có thể thuộc một user/session khác; task dùng logon type/token khác. Cần dùng network access theo policy của target account.

### Bài 15. Một job trả 0 có chắc artifact đúng?

**Đáp án:** không. Cần hậu kiểm output tồn tại đúng nơi, schema/content hợp lệ và các điều kiện nghiệp vụ đã định. Status 0 là một tín hiệu, không phải toàn bộ bằng chứng thành công.

### Bài 16. Tool in progress bar vào stderr có phải luôn là lỗi?

**Đáp án:** không. Stderr là kênh chẩn đoán, nhưng tool có thể dùng cho progress hoặc warning và vẫn trả 0. Không parse nội dung stderr đơn lẻ như API status.

### Bài 17. Khi timeout, retry ngay có luôn an toàn?

**Đáp án:** không. Attempt trước có thể đã hoàn thành side effect nhưng response không tới. Cần idempotency key/check trạng thái và retry policy có giới hạn.

### Bài 18. Vì sao hai runs cùng tạo report có thể sai dù từng run riêng đúng?

**Đáp án:** race condition, shared paths và thiếu coordination. Cần lock/serialization, version preconditions hoặc output path riêng có ownership.

### Bài 19. Khi CI bị cancel, trap có chắc được chạy?

**Đáp án:** không. SIGKILL, crash hoặc forced termination có thể không cho cleanup chạy; dùng lifecycle/TTL/reconciliation cho resources quan trọng.

### Bài 20. Khi nào nên bỏ shell khỏi workflow?

**Đáp án:** nếu chỉ cần gọi một executable với arguments được định nghĩa rõ và API của launcher hỗ trợ, có thể chạy trực tiếp để giảm phụ thuộc quoting, profile, command substitution và shell injection. Khi cần shell orchestration, hãy kiểm soát parser và environment phù hợp.
## 32. Checklist đưa một lệnh chạy tay thành job không tương tác

### 32.1. Launcher và danh tính

- **Xác định launcher thực tế**: terminal, cron, systemd, CI, Task Scheduler, SSH hay API.
- **Xác định shell và phiên bản**: Bash, POSIX sh, PowerShell 5.1/7+, CMD hay direct executable.
- **Xác định account và quyền**: UID/GID, service account, file ACL, network permissions.
- **Không mặc định có desktop hoặc TTY**; kiểm tra stdin/stdout/stderr theo contract.
- **Không dựa vào login session** của developer để có sẵn credentials hay command aliases.
- **Không nâng quyền chỉ để làm job chạy được**; chọn quyền tối thiểu.
- **Có quy tắc rõ cho timezone, lịch DST và trường hợp trigger lặp**.

### 32.2. Inputs và cấu hình

- **Mọi input bắt buộc phải rõ**: arguments, config, data file hoặc stream.
- **Thiếu input phải fail nhanh**, không chờ prompt.
- **Không tự động xác nhận thao tác phá hủy** chỉ vì không có người dùng.
- **Biết chính xác các flags** <code>--yes</code>, <code>--force</code>, <code>--non-interactive</code> nếu dùng.
- **Phân biệt stdin data với câu trả lời prompt**; không ăn mất data stream.
- **Không nhét password/secret vào stdin, argv hoặc log tùy tiện**.
- **Cấu hình version/toolchain theo job**, tránh phụ thuộc profile cá nhân.
- **Không cho phép input chưa tin cậy trở thành shell code** thông qua <code>eval</code>, <code>sh -c</code> hoặc CMD reparsing.

### 32.3. Đường dẫn và environment

- **Biết cwd khi job chạy**, không suy nó là script directory.
- **Quote paths chứa whitespace** đúng syntax của shell đang dùng.
- **Không dùng đường dẫn tương đối ngoài hợp đồng**; ưu tiên path xác định khi liên quan artifact.
- **Xác minh executable path và version** thay vì chỉ biết tên command.
- **Không mặc định PATH, HOME, LANG, LC_* giống terminal**.
- **Coi môi trường của cron, service, CI, container và SSH là khác nhau**.
- **Không in toàn bộ environment vào logs** chỉ để debug.
- **Không chỉnh PATH User/Machine/profile** để sửa một job ngắn hạn nếu có cách cấu hình ở cấp process.

### 32.4. Output, lỗi và luồng

- **Dùng stdout cho dữ liệu có schema**, stderr cho chẩn đoán khi phù hợp với tool.
- **Không in progress text lên stdout của JSON/CSV consumer**.
- **Có exit status rõ** khi thiếu input, lỗi quyền, lỗi dữ liệu và lỗi ứng dụng.
- **Capture status ngay** trước khi logging/cleanup có thể che code lỗi.
- **Với Bash pipeline, xem xét pipefail và status từng chặng**.
- **Với PowerShell, phân biệt error records và native LASTEXITCODE**.
- **Với CMD, lưu ERRORLEVEL đúng giai đoạn expansion** và trả qua <code>exit /b</code>.
- **Kiểm tra output artifact ngoài process exit**: schema, nội dung, version và nơi ghi.
- **Chỉ định encoding/newline** khi output bytes có ý nghĩa đối với downstream.

### 32.5. Giới hạn và độ tin cậy

- **Có deadline/timeout** cho command và job, không phụ thuộc Ctrl+C của người dùng.
- **Retry hữu hạn**, chỉ với lỗi phù hợp và có backoff.
- **Có idempotency hoặc de-duplication** khi event/trigger có thể lặp.
- **Không cho jobs ghi đè tài nguyên chung** khi thiếu lock/version/serialization.
- **Không dùng một biến process env làm lock đồng thời giữa jobs**.
- **Có temp paths riêng** và resource ownership rõ ràng.
- **Cleanup trên mọi đường kết thúc có thể xử lý**, nhưng không giả định SIGKILL/crash vẫn chạy trap.
- **Ghi nhận trạng thái residual** nếu cleanup thất bại, có cơ chế reconcile/TTL khi cần.
- **Quản lý background children đúng lifecycle**, không in “done” ngay sau khi start.

### 32.6. Kiểm thử trước khi đưa vào scheduler

- **Thử input hợp lệ** và kiểm tra kết quả máy đọc được.
- **Thử thiếu/thừa argument** và chắc chắn fail nhanh.
- **Thử stdin là EOF**, không TTY và stdout redirect sang file.
- **Thử file có khoảng trắng**, cwd khác và PATH tối giản khi phù hợp.
- **Thử account có quyền nhỏ hơn**, không tự nới quyền khi gặp lỗi.
- **Thử không có network/credentials** để xác nhận failure handling.
- **Thử pipeline stage lỗi**, cmdlet error và native exit code.
- **Thử timeout/cancel theo điều kiện an toàn**, kiểm tra cleanup và status.
- **Thử trigger chạy hai lần hoặc đồng thời** với fixture riêng.
- **Thử output encoding, locale, timezone** nếu consumer phụ thuộc chúng.
- **Thử trên runtime/OS/version thực của runner**, không chỉ trên laptop.
- **Giữ secret masking và audit** trong mọi bài test.
- **Có rollback và tiêu chí thành công/ thất bại rõ** trước khi bật scheduling thật.

### 32.7. Bảy câu hỏi để tự rà soát

1. **Nếu không có ai ngồi trước máy**, có prompt, cửa sổ, browser hay input chưa khai báo nào làm command chờ không?
2. **Nếu khởi chạy từ thư mục khác và account khác**, mọi path và quyền còn đúng không?
3. **Nếu PATH/profile/locale khác terminal**, tool cần chạy vẫn được tìm và hiểu dữ liệu đúng không?
4. **Nếu command giữa pipeline lỗi**, scheduler sẽ nhận nonzero hay lỗi bị che?
5. **Nếu job bị timeout hoặc chạy hai lần**, dữ liệu còn nhất quán và resource có owner rõ không?
6. **Nếu log được gửi cho hệ tập trung**, có secret, ANSI control hoặc output không parse được không?
7. **Nếu không nhìn terminal**, người vận hành có đủ status, event ID, artifact validation và thông tin chẩn đoán để biết job đã làm gì không?

---

**Ghi nhớ:** **Chạy tay** thường dựa trên một phiên terminal đã có người, shell profile, cwd, PATH, credentials và phản hồi trực tiếp. **Chạy không tương tác** không đơn thuần là bỏ prompt: nó phải có **input và cấu hình tường minh, danh tính và đường dẫn rõ, không phụ thuộc TTY, status và output máy đọc được, timeout/retry có giới hạn, tính lặp an toàn, kiểm soát chạy đồng thời và cleanup**. Một Bash script chạy tốt sau <code>cd</code> và <code>source</code> không tự chạy đúng trong cron; một PowerShell script dùng <code>Read-Host</code> không tự trở nên unattended khi thêm <code>-NoProfile</code>; một batch in “Success” không chứng minh Task Scheduler nhận đúng <code>ERRORLEVEL</code>. Hãy coi **launcher + environment + arguments + streams + side effects + exit status** là một hợp đồng có thể kiểm thử. Thiết kế đúng hợp đồng này giúp tự động hóa an toàn, tái lập và dễ chẩn đoán thay vì chỉ “chạy được một lần trên máy tôi”.