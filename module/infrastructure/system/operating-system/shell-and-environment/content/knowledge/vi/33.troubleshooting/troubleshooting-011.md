# Thu nhỏ môi trường và tạo tình huống tái hiện tối thiểu

## 1. Vì sao “chỉ lỗi trên máy CI” chưa phải mô tả đủ để sửa?

Một script chạy đúng khi người viết mở terminal, nhưng thất bại trong cron, systemd, PowerShell Task Scheduler, SSH, container hoặc CI. Người viết thử sửa <code>PATH</code>, thêm <code>sudo</code>, in cả environment vào log; kết quả vừa khó đoán vừa có thể làm lộ thông tin nhạy cảm.

Cùng một lệnh có thể chịu ảnh hưởng của **shell đang chạy, môi trường được kế thừa, working directory, stdin/TTY, quyền truy cập, encoding, phiên bản executable và thứ tự công việc**. Khi nhiều yếu tố thay đổi cùng lúc, “thử một mẹo” có thể che lỗi mà không chỉ ra nguyên nhân.

Một cách chẩn đoán hiệu quả hơn là **thu nhỏ môi trường** (*environment minimization*) và tạo **tình huống tái hiện tối thiểu** (*minimal reproducible example*, MRE): giữ đúng những điều kiện cần để lỗi xuất hiện, bỏ các yếu tố không liên quan và ghi rõ kết quả mong đợi so với thực tế.

Bài **“Thu nhỏ môi trường và tạo tình huống tái hiện tối thiểu”** thuộc chương **Chẩn đoán** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Theo mục tiêu module, người học cần làm chủ shell, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline, mã thoát, script, tiến trình, PATH và khác biệt Bash–PowerShell để tự động hóa an toàn, dễ kiểm tra. Bài này dùng các kiến thức ấy để **chuyển một sự cố mơ hồ thành bằng chứng có thể thử lại**.

**Mục tiêu học tập:**

1. Viết rõ điều kiện xảy ra lỗi và tiêu chí “đã tái hiện được”.
2. Phân biệt **giảm số thành phần chương trình** với **giảm số biến môi trường**.
3. Lập danh sách có kiểm soát về shell/OS/version, PATH, cwd, HOME, locale, TTY, stdin và permissions.
4. Tái hiện interactive/noninteractive mà không thay cấu hình hệ thống.
5. Dùng <code>env -i</code>, child process, <code>-NoProfile</code> và <code>-NonInteractive</code> đúng mục đích.
6. Giữ nguyên thông tin về stdout, stderr, exit code, bytes và các điều kiện thời gian.
7. Thay **một yếu tố mỗi lần**, chia đôi tập yếu tố khi có thể, ghi nhận các giả thuyết đã bị bác bỏ.
8. Thiết kế fixture nhỏ, không chứa dữ liệu thật, không kích hoạt side effects ngoài dự kiến.
9. Chuyển MRE thành regression test hoặc báo cáo đủ thông tin cho người bảo trì.
10. Hiểu giới hạn của MRE với race, secrets và production-specific dependencies.

**Phạm vi an toàn:** chỉ thực hành trong workspace và với dữ liệu giả do mình sở hữu, quyền thường. Không tái hiện sự cố bằng cách xóa dữ liệu thật, in secrets, sửa ACL/firewall/scheduler production, hoặc chạy file không tin cậy với quyền cao. MRE tốt phải **lặp lại được mà không làm tổn hại hệ thống**.

## 2. MRE, thu nhỏ môi trường và thử nghiệm có đối chứng

Ba khái niệm gần nhau nhưng không đồng nhất:

| Khái niệm | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **MRE** (*minimal reproducible example*) | Bộ code/input/điều kiện nhỏ nhất còn làm lỗi xuất hiện? | Script tám dòng và CSV hai dòng |
| **Environment minimization** | Có thể loại yếu tố môi trường nào mà lỗi vẫn xảy ra? | Chỉ giữ PATH/HOME cần thiết trong child |
| **Controlled experiment** | Thay đúng một yếu tố có khiến kết quả đổi không? | Cùng script, đổi cwd từ project sang thư mục khác |

“Mẫu tối thiểu” không cần đạt số dòng ít nhất về toán học. Nó phải **đủ nhỏ để người khác hiểu, chạy lại và kiểm chứng kết luận**, trong khi giữ điều kiện gây lỗi.

### 2.1. Bốn thuộc tính của MRE tốt

- **Minimal:** chỉ giữ code, input, toolchain, config liên quan.
- **Reproducible:** đủ hướng dẫn, trạng thái ban đầu và phiên bản để lặp.
- **Observable:** status, stdout, stderr, artifact, dấu hiệu lỗi rõ.
- **Safe:** không cần secret hoặc side effect nhạy cảm để chứng minh.

Nếu rút 200 dòng còn 5 dòng mà lỗi biến mất, mẫu mới **không phải MRE của lỗi ban đầu**. Nếu vẫn cần database production để lỗi xuất hiện, hãy tìm fixture hoặc mô hình cô lập trước khi thử và chia sẻ.

### 2.2. Reproducible không có nghĩa deterministic tuyệt đối

Lỗi race, timeout, network hoặc scheduler có thể không xuất hiện ở mọi lần. Ghi tỷ lệ tái hiện, chẳng hạn 3/20 lần dưới cùng điều kiện, cùng concurrency, input size, timing, process count. Không tuyên bố “đã sửa” khi chạy lại một lần và thấy không lỗi.

## 3. Định nghĩa hợp đồng thành công và thất bại trước khi rút gọn

Một mô tả “Không chạy” thiếu dữ liệu. Hãy viết tình huống cụ thể:

> **Khi** chạy bằng Bash noninteractive trong runner có cwd khác thư mục source và không nạp profile, **tôi mong** command ghi đúng một JSON object ra stdout và trả 0; **thực tế** command trả 127 với thông báo không tìm thấy executable.

Một mô tả đầy đủ cần:

1. **Điều kiện khởi chạy:** OS, runtime/shell, command, account và nguồn input.
2. **Mong đợi:** output/schema/side effect/status đúng hợp đồng.
3. **Thực tế:** status, error category, đoạn log được loại secrets.
4. **Cách lặp lại:** thao tác tối thiểu không phụ thuộc state terminal riêng.

### 3.1. Có chữ “error” không đồng nghĩa status thất bại

Native tool có thể in warning ra stderr nhưng trả 0. PowerShell cmdlet có thể phát non-terminating error và script tiếp tục. Bash pipeline có thể trả mã của stage cuối, che lỗi stage đầu. Do vậy MRE phải giữ **status và streams riêng**, không chỉ ảnh chụp terminal.

### 3.2. File “không thấy” cần chỉ rõ máy nào và path nào

Các nguyên nhân có thể là cwd khác, redirection do local shell xử lý nhưng người dùng nghĩ ở remote, output nằm trong container, file bị cleanup, account thiếu quyền, hoặc tên/path khác chữ hoa–thường. Ghi **absolute path dự kiến và nơi đã kiểm tra**, sanitize khi chia sẻ.

## 4. Chẩn đoán theo tầng trước khi đặt giả thuyết

~~~mermaid
flowchart TD
    A["Launcher: terminal, cron, CI, service, SSH"] --> B["Identity, cwd, environment"]
    B --> C["Shell parser + startup files + options"]
    C --> D["Command resolution: function/alias/PATH"]
    D --> E["Native program/cmdlet/script"]
    E --> F["Filesystem/network/credentials/input"]
    F --> G["stdout/stderr/status/artifact"]
    G --> H["Consumer/scheduler đánh giá kết quả"]
~~~

| Tầng | Dấu hiệu | Phép đo cần ưu tiên |
| --- | --- | --- |
| Launcher | Chỉ lỗi qua cron/CI/Task Scheduler | Program, arguments, account, cwd |
| Shell startup | Chỉ chạy khi mở terminal | Interactive/login mode, profiles |
| Parser | Unexpected token, syntax khác | Shell/version/quoting |
| Command lookup | Command not found/sai version | PATH, alias/function, executable path |
| File/input | Không tìm thấy, parse sai | cwd, resolved path, bytes, permissions |
| Streams | JSON lỗi hoặc tool treo | TTY, stdin EOF, stdout/stderr |
| Process | Chạy nền không kết thúc | PID tree, signals, open handles |
| Scheduler | Log success nhưng job báo đỏ | Exit-status propagation, artifact validation |

Mục tiêu là **phép đo hẹp ở đúng tầng**, không phải đổ cả log và environment lên ticket.

## 5. Hai hướng giảm: giản lược chương trình và tách yếu tố môi trường

Hãy nhìn lỗi như kết quả của một tập biến:

\[
\text{Kết quả} = f(\text{code},\text{input},\text{runtime},\text{environment},\text{external state},\text{timing})
\]

Với mỗi giả thuyết, chỉ thay **một yếu tố có ý nghĩa tại một thời điểm**, giữ các yếu tố còn lại theo baseline và so status/output.

| Giả thuyết | Thí nghiệm có đối chứng | Kết quả giúp định hướng |
| --- | --- | --- |
| PATH thiếu tool | Giữ shell/cwd/input; gọi tool bằng absolute path | Nghi lookup/phiên bản tool |
| Cwd sai | Giữ mọi thứ; đổi input thành absolute path | Nghi relative path |
| Profile tạo alias | So process no-profile với bình thường | Nghi startup dependency |
| Không có TTY | Redirect stdin/stdout trong child | Nghi interactive assumption |
| Locale khác | So với locale cố định được hệ hỗ trợ | Nghi collation/format/parser |
| Thiếu quyền | Đọc metadata theo identity của job | Nghi account/ACL, không tự nâng quyền |
| Encoding khác | So bytes và parser trên cùng file | Nghi BOM/EOL/code page |
| Race/timing | Giữ fixture; thử tuần tự và đồng thời có giới hạn | Nghi concurrency/shared state |

**Lưu ý:** một phép đổi có thể tác động nhiều thứ. Gọi absolute path có thể tránh PATH, command hashing và aliases cùng lúc. Cần thêm phép đo để biết nguyên nhân thực.

### 5.1. Hai quy trình giảm có quan hệ qua lại

**Rút gọn code:** bỏ bước không liên quan, thay dịch vụ thật bằng fixture, thay pipeline dài bằng hai chặng, dùng cùng input schema. Nếu lỗi còn, giữ thay đổi; nếu lỗi mất, khôi phục thành phần vừa bỏ hoặc kiểm tra tương tác giữa thành phần.

**Rút gọn môi trường:** chạy child với PATH/locale/home đã chọn, không nạp profile, không dựa interactive terminal và không có network/credentials nếu không cần. Nếu lỗi biến mất khi bỏ yếu tố nào, đặt giả thuyết về nó.

Đừng đồng thời đổi interpreter, path, config và input rồi kết luận lỗi do một thành phần nào đó.

## 6. Baseline: ghi những dữ kiện đủ để so sánh, không dump secrets

Trước khi rút gọn, ghi **hai snapshot cùng schema**:

- **W (working):** nơi script hiện chạy đúng.
- **F (failing):** nơi script xuất hiện lỗi.

| Nhóm | Cần ghi | Không nên thu vô tội vạ |
| --- | --- | --- |
| Platform | OS family, CPU architecture, shell/version | Hostname/IP nội bộ ngoài nhu cầu |
| Launcher | Terminal, cron, CI, service, SSH; cwd | Token trong command line |
| Identity | Account class, permission category | Full credential/secret |
| Program | Executable path, version và checksum nếu cần | PATH chứa dữ liệu nhạy cảm khi chia sẻ |
| Input | Fixture schema, bytes và hash nếu phù hợp | Dữ liệu khách hàng thật |
| Streams | Exit status, stdout/stderr đã redact | Password, environment dump |
| Filesystem | Path tồn tại, mode/ACL tối thiểu, EOL/BOM | Toàn bộ cây thư mục cá nhân |
| Timing | Timestamp, duration, số lần retry | Identifiers nhạy cảm không cần thiết |

### 6.1. Bash: baseline chỉ đọc

~~~bash
printf 'Shell flags: %s\n' "$-"
printf 'Working dir: %s\n' "$PWD"
printf 'Bash version: %s\n' "${BASH_VERSION:-not-bash}"

if [ -t 0 ]; then printf 'stdin is TTY\n'; else printf 'stdin is not TTY\n'; fi
if [ -t 1 ]; then printf 'stdout is TTY\n'; else printf 'stdout is not TTY\n'; fi

printf 'sh lookup: '
command -v sh || printf 'not found\n'
~~~

<code>$-</code> có chữ <code>i</code> khi Bash interactive. <code>[[ -t 0 ]]</code> và <code>[ -t 0 ]</code> hỏi xem stdin có gắn TTY, **không** hỏi đang có người dùng trực tuyến. Những paths in ra có thể là metadata nội bộ; sanitize trước khi chia sẻ.

### 6.2. PowerShell: baseline nhẹ

~~~powershell
[pscustomobject]@{
    Version     = $PSVersionTable.PSVersion.ToString()
    Edition     = $PSVersionTable.PSEdition
    WorkingDir  = (Get-Location).Path
    HostName    = $Host.Name
    ToolPresent = [bool](Get-Command git -ErrorAction SilentlyContinue)
}
~~~

<code>$Host.Name</code> là tên host PowerShell, **không phải phép kiểm tra TTY Boolean**. Đối với stdin/terminal, phải dùng API và trường hợp kiểm thử đúng host/version. Không giả định PowerShell 5.1, PowerShell 7 hay PowerShell chạy qua SSH có cùng host capabilities.

### 6.3. Ghi lại version riêng của native program

Một lệnh tên <code>python</code>, <code>grep</code>, <code>sort</code> hoặc <code>curl</code> có thể trỏ đến bản khác. Nếu có flag version chỉ đọc do tool cung cấp, chụp output được sanitize và path thực. Một số native executables không có <code>--version</code>, nên không gọi option đó mù quáng trong môi trường quan trọng.

## 7. Environment minimization: giảm biến chứ không xóa mọi điều kiện

Environment variables thường **được child process kế thừa** và có thể tác động đến interpreter, executable lookup, locale, proxy, TLS certificate path, HOME, temp directory và module search paths.

Trong Bash trên Linux/Unix, lệnh <code>env -i</code> tạo một môi trường gần như rỗng cho child. Nhưng ngay cả khi environment rỗng, child vẫn có:

- OS/kernel, filesystem và mounts.
- User/group credentials và permissions.
- Executable/linked libraries, process limits và current directory.
- stdin/stdout/stderr được kế thừa hoặc redirect.
- Network topology, hostname và thời gian.
- Default behavior của shell/tool được gọi.

Vì vậy, **env -i không phải container, sandbox hoặc trạng thái “không có môi trường”**.

### 7.1. Thử Bash/POSIX sh với môi trường chọn lọc

~~~bash
# Chỉ chạy subprocess; không thay environment của shell cha.
env -i \
    PATH=/usr/bin:/bin \
    HOME=/tmp \
    LANG=C \
    /bin/sh -c '
        printf "PATH=%s\n" "$PATH"
        printf "HOME=%s\n" "$HOME"
        printf "PWD=%s\n" "$PWD"
        printf "LANG=%s\n" "$LANG"
    '
~~~

Giả định <code>/bin/sh</code> tồn tại và <code>env</code> hỗ trợ <code>-i</code>. Cách bố trí đường dẫn khác nhau giữa distributions, container và macOS; điều chỉnh theo runtime đã biết, không sửa <code>/bin</code> hay các thư mục hệ thống.

**Kết quả kỳ vọng:** child nhìn thấy các biến được chỉ định; sau khi child thoát, environment của shell cha không đổi. Không đặt password/secret vào ví dụ vì output cố tình in một số biến.

### 7.2. Vì sao không xóa trắng PATH tùy tiện?

Với <code>env -i</code>, nếu không cấp PATH, một script dùng <code>grep</code>, <code>sort</code> hoặc <code>python</code> có thể thất bại **chỉ vì không tìm thấy executable**. Đó có thể là thông tin chẩn đoán hữu ích, nhưng không chứng minh command logic sai.

Hãy bắt đầu với PATH nhỏ **đã xác minh chứa dependencies thiết yếu**. Tách thí nghiệm “không có PATH” khỏi “có PATH nhưng phiên bản tool khác”.

### 7.3. Không copy environment giữa W và F một cách mù quáng

Lấy toàn bộ env của developer rồi gắn vào CI có thể đưa vào token, proxy password, credential helper, agent socket hoặc PATH chứa công cụ chưa được quản trị. Đó là **che giấu phụ thuộc** và rủi ro bảo mật. Mục tiêu là **xác định biến thực sự cần** và khai báo nó trong job contract.

## 8. Kiểm tra PATH và command resolution: một tên lệnh có thể trỏ tới nhiều thứ

Bash, POSIX sh, PowerShell và CMD có quy tắc tìm command khác nhau. Trong Bash có thể tồn tại alias, function, builtin, hashed path hoặc external executable.

~~~bash
# Chỉ đọc thông tin lookup trong shell hiện tại.
type -a python 2>/dev/null || :
command -v python || :
printf 'PATH entries: %s\n' "$PATH"
~~~

Cần xem **path chứa executable thật và danh sách thư mục ưu tiên**, không chỉ biết <code>python</code> có chạy hay không. Việc in toàn PATH trong môi trường nhạy cảm có thể lộ cấu trúc hệ thống; chỉ chia sẻ phần có liên quan và đã sanitize.

### 8.1. Một thử nghiệm có đối chứng

- Lần A: script gọi <code>python</code> qua PATH.
- Lần B: cùng script/inputs, thay command bằng absolute path của executable đúng version.
- Lần C: gọi qua PATH nhỏ với executable đó.
- Lần D: kiểm tra alias/function hoặc command cache khi cần.

Nếu lần A lỗi nhưng B chạy, có căn cứ nghi **command resolution**, chưa đủ kết luận chính xác do PATH order, alias hay version.

### 8.2. Không sửa PATH toàn máy để “thử”

Không chỉnh System/User PATH hoặc copy executable vào <code>/usr/bin</code>, <code>System32</code> hay một folder được ưu tiên để làm MRE. Thử trong **subprocess** với PATH local, hoặc gọi full path. Điều này tránh tác động ứng dụng khác và tránh làm mất điều kiện lỗi ban đầu.

### 8.3. PATH không phải một danh sách file đảm bảo tồn tại

Một directory trên PATH có thể không tồn tại, không có execute/search permission hoặc chứa tool khác version. Empty entries và relative directories còn ảnh hưởng bởi cwd trên nhiều shells. Vì vậy, debug PATH đồng thời cần xem file permissions và trust boundary của các thư mục.

## 9. Cwd, script directory và path resolution là những biến độc lập

Một shell đang ở <code>/home/user/project</code> có thể chạy script nằm ở <code>/opt/tools/check.sh</code>. Relative path <code>./data.txt</code> được resolve theo **working directory của process**, không tự theo thư mục chứa script.

### 9.1. Minh họa bằng subshell, không làm đổi cwd caller

~~~bash
printf 'Before: %s\n' "$PWD"

(
    cd /tmp || exit 2
    printf 'Inside: %s\n' "$PWD"
)

printf 'After: %s\n' "$PWD"
~~~

**Kỳ vọng:** câu lệnh <code>cd</code> trong subshell không đổi working directory của shell cha. Với scheduler, cwd thường do launcher đặt khác terminal; đừng giả định nó luôn là project root.

### 9.2. Tái hiện lỗi path với hai thư mục

Tạo fixture không nhạy cảm trong thư mục riêng, rồi gọi **cùng script** với hai cwd khác nhau. Nếu relative path chỉ chạy đúng khi đứng tại project root, đó là bằng chứng về dependency vào cwd.

Giải pháp có thể là input absolute path, explicit working directory theo job config hoặc tìm resource tương đối với script root. Với Bash, lấy script directory từ <code>BASH_SOURCE</code> cũng có edge cases symlinks/source mode; không dùng phép nối path đơn giản làm security boundary tuyệt đối.

### 9.3. PowerShell PSScriptRoot khác Get-Location

Trong file <code>.ps1</code>:

~~~powershell
Write-Output "Working directory: $((Get-Location).Path)"
Write-Output "Script directory: $PSScriptRoot"
~~~

<code>$PSScriptRoot</code> xác định thư mục chứa script trong ngữ cảnh script; <code>Get-Location</code> trả current location của PowerShell. Trong interactive prompt, <code>$PSScriptRoot</code> có thể không có ý nghĩa như khi chạy file. So sánh hai biến, không lấy chúng làm một.
## 10. Startup files, login/interactive mode và sự khác nhau giữa shell con

Một command có thể chạy dưới những chế độ khác nhau:

- Interactive login shell: có thể đọc những login profiles và interactive settings.
- Interactive non-login shell: có thể đọc rc file khác.
- Noninteractive shell: có startup behavior khác, tùy loại shell và invocation.
- Shell child được gọi rõ qua <code>bash</code>, <code>sh</code>, <code>zsh</code>, PowerShell hoặc CMD.

Đừng giả định **“shell là Bash”** đồng nghĩa **mọi cách khởi chạy đều đọc cùng file**.

### 10.1. Thí nghiệm tách Bash profile khỏi process con

~~~bash
# Chỉ cần Bash được cài tại /bin/bash:
env -i \
    PATH=/usr/bin:/bin \
    HOME=/tmp \
    LANG=C \
    /bin/bash --noprofile --norc -c '
        case $- in
            *i*) printf "Interactive\n" ;;
            *)   printf "Noninteractive\n" ;;
        esac
        printf "Shell=%s\n" "$BASH_VERSION"
        command -v printf
    '
~~~

Mẫu trên:

1. Chạy trong **child process**, không thay shell cha.
2. Không truyền <code>BASH_ENV</code> từ environment cũ vì dùng <code>env -i</code>.
3. Gọi Bash với lựa chọn không đọc profile/rc theo các cơ chế tương ứng.
4. Dùng <code>-c</code> nên chạy một command string rồi thoát.

**Không tuyên bố đây là sandbox:** child vẫn có quyền của user, cùng filesystem và khả năng gọi các executable khác. Nếu hệ không có <code>/bin/bash</code>, dùng path đã xác minh.

### 10.2. BASH_ENV là một biến riêng cần kiểm tra

Bash noninteractive có thể đọc startup file qua <code>BASH_ENV</code> theo những quy tắc cụ thể; privileged invocations/flags có ngoại lệ. Nếu công việc chỉ lỗi trong CI, cần kiểm tra **BASH_ENV có được truyền tới process không** mà không vô tình chạy nội dung file chưa tin.

Không in toàn environment để debug; với biến liên quan security, ghi trạng thái có/không và provenance khi cần.

### 10.3. Tách “profile tạo tool” với “tool cần profile”

Nếu <code>example-tool</code> chỉ có trong interactive PATH vì profile thêm version manager, thì MRE có thể:

1. Chạy child no-profile và xác nhận tool không tìm thấy.
2. Dùng executable full path đã xác minh.
3. Cấp PATH tường minh cho child.
4. So version và exit code.

Giải pháp dài hạn cho job automation là khai báo toolchain, không buộc CI giả làm login shell của developer.

## 11. Quoting và expansion: MRE phải giữ đúng shell parser đang gây lỗi

Một lệnh nhìn giống nhau khi copy từ Bash sang PowerShell hoặc CMD có thể mang nghĩa khác. Trong Bash, single quotes, double quotes, command substitution, globbing và word splitting ảnh hưởng **argument boundaries**.

### 11.1. Ví dụ quan sát argument có khoảng trắng (không làm thay file)

~~~bash
show_args() {
    printf 'Argument count: %s\n' "$#"
    i=0
    for arg in "$@"; do
        i=$((i + 1))
        printf 'arg[%s]=<%s>\n' "$i" "$arg"
    done
}

file_name='two words.txt'

show_args "$file_name"
show_args $file_name
~~~

**Kỳ vọng:** lần đầu có một argument chứa khoảng trắng; lần sau thông thường bị word splitting thành hai arguments khi biến không được quote. Đây là ví dụ giáo dục trong Bash có <code>IFS</code> mặc định; nếu IFS khác hoặc filename chứa glob metacharacters, kết quả còn có thể thay.

### 11.2. Lỗi cần giữ trong MRE không phải lúc nào cũng nằm ở source line

Nếu production script xây command qua:

~~~bash
# KHÔNG khuyến nghị với input không tin cậy:
# eval "$command_text"
~~~

thì việc thay bằng một function call trực tiếp sẽ loại bỏ cả **tầng parser thứ hai**. MRE khi đó cần giữ đúng điểm biến data thành code để chỉ ra nguyên nhân, nhưng không dùng payload nguy hiểm: dùng fixture là chuỗi vô hại và đảm bảo không có external side effects.

### 11.3. MRE cho SSH cần xét hai shell

~~~bash
# Chỉ minh họa host được cấp quyền.
# ssh host 'printf "%s\n" "$HOME"'
~~~

Single quotes bảo vệ local Bash; remote shell có thể mở rộng <code>$HOME</code>. Khi local gọi bằng double quotes, local expansion có thể xảy ra trước. Một MRE lỗi SSH quoting cần ghi **local shell/version và remote shell/version**, không chỉ remote command string.

### 11.4. Phân biệt lỗi quoting và lỗi permission

Nếu file path có spaces, dấu ngoặc hoặc dấu chấm phẩy, lỗi có thể đến từ parser. Để kiểm tra, dùng fixture chứa khoảng trắng trước, không cần copy dữ liệu thật. Nếu absolute path đã được quote vẫn bị <code>Permission denied</code>, kiểm tra identity/ACL thay vì thêm tầng quotes vô hạn.

## 12. Interactive shell và TTY: stdin/stdout khác nhau có thể đổi behavior

**Interactive** là trạng thái/mode của shell hoặc ứng dụng. **TTY** là terminal interface gắn với một file descriptor. Một shell noninteractive vẫn có thể có PTY; một shell interactive có thể redirect stdout sang pipe.

### 12.1. Phép thử TTY riêng từng stream

~~~bash
if [ -t 0 ]; then printf 'stdin=tty\n'; else printf 'stdin=not-tty\n'; fi
if [ -t 1 ]; then printf 'stdout=tty\n'; else printf 'stdout=not-tty\n'; fi
if [ -t 2 ]; then printf 'stderr=tty\n'; else printf 'stderr=not-tty\n'; fi
~~~

Khi chạy từ terminal, từ CI, với stdout pipe hoặc stdin redirect từ file, bộ ba giá trị có thể khác nhau. Không dùng nhãn “headless” làm bằng chứng kỹ thuật rằng cả ba descriptors đều không phải TTY.

### 12.2. EOF khác một pipe còn mở nhưng chưa có dữ liệu

~~~bash
# Có dữ liệu:
printf 'alpha\n' | /bin/sh -c 'IFS= read -r line; printf "line=%s\n" "$line"'

# Ngay lập tức EOF:
 /bin/sh -c 'if IFS= read -r line; then printf "got data\n"; else printf "EOF\n"; fi' </dev/null
~~~

**Kỳ vọng:** trường hợp một đọc được <code>alpha</code>, trường hợp hai thấy EOF. Nhưng nếu stdin là pipe mà producer chưa ghi/đóng, reader có thể **chờ**, không phải nhìn thấy EOF. Khi command “treo”, xác định nguồn đang mở descriptor hay một prompt từ công cụ đích.

### 12.3. Tắt TTY có thể làm output khác

Nhiều command tự phát hiện stdout là TTY để bật màu, progress bar, pager, terminal width, buffering. Khi stdout được pipe/file, output có thể sạch hơn cho parser nhưng xuất hiện trễ do buffering.

MRE cần ghi rõ có dùng <code>ssh -t</code>/<code>-T</code>, <code>docker -t</code>, terminal emulator, hoặc redirect <code>2>&1</code> không. Không ép PTY chỉ để làm CI tool thôi báo lỗi nếu contract thực sự là noninteractive.

### 12.4. No TTY không thay được noninteractive input contract

Chuyển stdin sang <code>/dev/null</code> giúp chương trình nhận EOF; nhưng một số chương trình cố mở <code>/dev/tty</code> hoặc GUI để hỏi người dùng. Lỗi đúng cần được xử lý bằng **tham số/config noninteractive chính thức**, service identity và quyền phù hợp, không đơn thuần dùng <code>echo yes | ...</code> cho thao tác nguy hiểm.

## 13. stdout, stderr và exit code: ba kênh đo độc lập

Một chương trình có thể:

- Trả 0 và in warning ra stderr.
- Trả nonzero nhưng vẫn ghi một phần JSON ra stdout.
- Trả 0 nhưng artifact thiếu nội dung.
- Không kết thúc vì child process còn giữ stdout/stderr mở.
- Bị launcher timeout trước khi trả status.

Do đó, một MRE nên ghi **stdout, stderr và status cùng nhau**, nhưng giữ riêng khi không có lý do gộp.

### 13.1. Bash: lấy status ngay sau command

~~~bash
if some_command; then
    printf 'Command succeeded\n'
else
    rc=$?
    printf 'Command failed with code %s\n' "$rc" >&2
fi
~~~

Đây là mẫu cấu trúc; <code>some_command</code> là placeholder cho một executable đã được review/cho phép, không phải lệnh hệ thống thực. Status thu được trong nhánh <code>else</code> là status của command trong điều kiện <code>if</code> khi nó không thành công.

### 13.2. Lưu riêng streams trong workspace thử nghiệm

~~~bash
# Chỉ chạy trong thư mục lab, dùng command vô hại:
(
    printf 'result=ok\n'
    printf 'warning=demo\n' >&2
    exit 7
) > ./lab-out.txt 2> ./lab-err.txt

rc=$?
printf 'status=%s\n' "$rc"
~~~

**Kỳ vọng:** stdout chứa một dòng, stderr chứa warning, status là 7. Không suy “có stdout” đồng nghĩa command thành công.

### 13.3. Command substitution không phù hợp mọi dạng output

~~~bash
output=$(printf 'alpha\n\n')
printf 'Captured=<%s>\n' "$output"
~~~

Bash command substitution **bỏ các newline ở cuối**. Nó cũng không chứa NUL bytes theo cách string binary-safe. Vì vậy MRE phân tích lỗi EOL/binary stream không nên thay file/pipe bytes bằng command substitution rồi so hash như thể không đổi.

## 14. Pipeline và short-circuit: một chặng lỗi có thể bị che

Trong Bash, exit status của pipeline mặc định thường là status của command cuối, trừ khi kích hoạt <code>pipefail</code>. POSIX sh không yêu cầu hỗ trợ <code>pipefail</code>.

### 14.1. Minh họa khác biệt bằng subshell

~~~bash
(
    set +e
    false | cat
    printf 'Default pipeline status: %s\n' "$?"
)

(
    set +e
    set -o pipefail
    false | cat
    printf 'With pipefail status: %s\n' "$?"
)
~~~

**Kỳ vọng trên Bash:** lần đầu thường là 0 vì <code>cat</code> thành công; lần hai là nonzero vì <code>false</code> lỗi. Dùng subshell để không đổi options phiên terminal của người học.

### 14.2. Thu status từng stage phải làm ngay

~~~bash
# Chỉ Bash, không phải POSIX sh; dùng subshell cô lập shell options:
(
    set +e
    set +o pipefail
    false | cat
    codes=( "${PIPESTATUS[@]}" )
    printf 'First=%s Second=%s\n' "${codes[0]}" "${codes[1]}"
)
~~~

Trong ví dụ, Bash array expansion của <code>PIPESTATUS</code> được chụp ngay vào <code>codes</code>; các giá trị được in từ bản chụp đó. **Đừng chạy một lệnh khác trước khi capture** vì <code>PIPESTATUS</code> có thể được cập nhật bởi những lệnh tiếp theo.

### 14.3. set -e không phải trình dò lỗi toàn năng

<code>set -e</code> có những ngoại lệ và ngữ cảnh đặc biệt (conditionals, AND/OR lists, pipelines, functions và command substitutions). Một lỗi biến mất khi chuyển command từ body sang <code>if command</code> có thể là do **ngữ cảnh erresxit khác**, không phải fix.

MRE về <code>set -e</code> cần giữ đúng vị trí command trong control flow và các shell options. Đừng thay script bằng một one-liner rồi bỏ đi ngữ cảnh khiến lỗi xảy ra.

## 15. Native tools, shell builtins và aliases: “cùng lệnh” chưa chắc cùng executable

Trong Bash, <code>printf</code> có thể là shell builtin; <code>/usr/bin/printf</code> là external program. Trong PowerShell, <code>where</code> có thể là alias của <code>Where-Object</code> thay vì <code>where.exe</code> trên Windows; <code>curl</code> có thể là alias/cmdlet trong một phiên bản và native executable trong phiên khác.

### 15.1. Khi tạo MRE, hãy ghi đúng đối tượng đã chạy

~~~bash
type -a printf
type -a sort
command -v sort
~~~

~~~powershell
Get-Command where -All -ErrorAction SilentlyContinue
Get-Command curl -All -ErrorAction SilentlyContinue
Get-Command python -All -ErrorAction SilentlyContinue
~~~

Không chỉ ghi lại output mong đợi; hãy xác định **executable path, function/alias, version và flags** khi chúng liên quan đến lỗi.

### 15.2. Không “sửa” bằng cách cài gói mới vào runner production

Nếu thiếu command, phải xác định liệu workflow có cố ý yêu cầu tool này hay không. Trong MRE, dùng runner/container thử nghiệm được cấp quyền hoặc tạm thay bằng executable đã có. Việc tự cài tool trong production làm baseline thay đổi và có thể tạo phụ thuộc không được version-pin.
## 16. Encoding, BOM, CRLF và bytes: cần giữ đúng dữ liệu gây lỗi

Một file text có thể nhìn giống nhau trong editor nhưng có các byte sequences khác nhau:

- UTF-8 không BOM.
- UTF-8 với BOM.
- UTF-16LE với BOM.
- CRLF thay cho LF.
- Thiếu newline cuối file.
- Dữ liệu dùng encoding legacy/code page khác.

Khi tạo MRE cho lỗi parsing, hãy giữ **một fixture nhỏ có byte sequence gây lỗi**, không chỉ gõ lại text bằng editor vì editor có thể tự chuẩn hóa encoding.

### 16.1. So byte-level content, không chỉ bản in ra

~~~bash
# Chạy trên file lab do bạn tạo, với tool sẵn có:
# od -An -tx1 ./fixture.txt
# wc -c < ./fixture.txt
~~~

Nếu cần chứng minh hai fixtures giống nhau, dùng hash qua tool có sẵn và đã biết behavior, nhưng **cùng hash không thể thay thế việc xác minh provenance** trong trường hợp bảo mật.

### 16.2. Tạo file có CRLF trong thư mục thử nghiệm

~~~bash
# Chỉ trong workspace lab không có file trùng tên:
printf 'a,b\r\n1,2\r\n' > ./crlf-fixture.csv
printf 'a,b\n1,2\n'   > ./lf-fixture.csv
~~~

Cùng nội dung logic hai dòng nhưng khác bytes. Một Bash <code>read</code> thường bỏ newline LF; với CRLF, biến còn có thể chứa ký tự CR ở cuối. Không “sửa” bằng cách xóa CR trong toàn file trước khi biết liệu parser thật có phụ thuộc vào nó.

### 16.3. Một MRE phải bảo toàn trường hợp rỗng và newline cuối

~~~bash
# Trong workspace lab:
printf '' > ./empty.txt
printf 'alpha' > ./no-final-lf.txt
printf 'alpha\n' > ./with-final-lf.txt
~~~

Một vòng lặp <code>while read</code> có thể bỏ sót dòng cuối nếu file thiếu newline và script không xử lý <code>|| [[ -n $line ]]</code> phù hợp trong Bash. Sự khác nhau này thường biến mất khi người điều tra tự soạn lại fixture.

### 16.4. PowerShell và BOM khác theo edition

Windows PowerShell 5.1 và PowerShell 7.x có default encoding khác khi đọc/ghi file text, nhất là <code>Out-File</code>, redirection, <code>Set-Content</code> và <code>Export-Csv</code>. Đừng kết luận “cả hai đều UTF-8” nếu chưa xét BOM.

Khi cần tạo MRE portable, có thể sử dụng .NET API chỉ định encoding tường minh:

~~~powershell
# Dùng filename riêng trong workspace thử nghiệm, không ghi đè file thật.
$encoding = New-Object System.Text.UTF8Encoding($false)
[IO.File]::WriteAllText($path, 'Tiếng Việt', $encoding)
~~~

Đoạn này giả định <code>$path</code> đã trỏ tới file thử nghiệm do người học sở hữu. Lưu ý **source .ps1 chứa Unicode literal** trong Windows PowerShell 5.1 có thể cần BOM để interpreter đọc đúng ngay từ đầu, dù output data cần no-BOM.

## 17. Locale, timezone và thứ tự sort: cùng dữ liệu, khác kết quả

Locale có thể ảnh hưởng đến text collation, sorting, case conversion, regex character classes và format số/ngày. Timezone ảnh hưởng timestamp và scheduling. Đừng ép <code>LANG=C</code> cho toàn server để “chữa” lỗi.

### 17.1. Một experiment Bash trên shell con

~~~bash
# Thử so khi môi trường hỗ trợ hai locale tương ứng.
printf 'a\nZ\nz\n' | LC_ALL=C sort
~~~

<code>LC_ALL=C</code> chỉ áp cho một command trong ví dụ; nó giúp xác định liệu sorting dưới locale cố định có khác so với baseline hay không. Nếu một locale khác không được cài, không dùng lỗi “locale not found” làm bằng chứng lỗi nghiệp vụ.

### 17.2. Đừng so timestamp dạng local text

~~~powershell
# Chỉ đọc, không đổi timezone:
[pscustomobject]@{
    Culture = (Get-Culture).Name
    Zone    = [TimeZoneInfo]::Local.Id
    UtcNow  = [DateTimeOffset]::UtcNow.ToString('o')
}
~~~

Khi fixture cần timestamp, dùng giá trị UTC hoặc timestamp với offset và ghi định dạng theo schema. Nếu thay cùng lúc timezone và locale, bạn chưa biết yếu tố nào làm parser thay đổi.

### 17.3. Environment variables cho locale cũng có thứ bậc

Trên Unix, <code>LC_ALL</code>, các biến <code>LC_*</code> và <code>LANG</code> có thứ tự ưu tiên. MRE cần ghi biến nào thực sự được áp dụng ở process chứ không chỉ in một <code>LANG</code> được export từ shell cha.

## 18. Identity, permission và filesystem semantics

Một task chạy dưới root, service account, user thường, container UID hoặc Windows scheduled-task token có thể truy cập tài nguyên khác nhau. **Tài khoản hiện tại của người điều tra không nhất thiết là tài khoản của job lỗi.**

### 18.1. Đọc danh tính và quyền trong phạm vi cho phép

~~~bash
id
pwd -P
# Chỉ với path được phép xem:
# ls -ld -- ./fixtures
# ls -l -- ./fixtures/input.txt
~~~

~~~powershell
[pscustomobject]@{
    WorkingDirectory = (Get-Location).Path
    IdentityName     = [Environment]::UserName
    InputExists      = Test-Path -LiteralPath './fixtures/input.txt'
}
~~~

Windows <code>[Environment]::UserName</code> là một nguồn thông tin tên account, không đủ để xác định toàn bộ token privileges, UAC elevation, domain groups hoặc ACL effective access. Trên Linux, <code>id</code> trong container có thể khác host account.

### 18.2. Không tự “nâng quyền để thử”

Nếu chạy <code>sudo</code> hoặc mở PowerShell as Administrator làm lỗi biến mất, đó là dấu hiệu quyền có thể liên quan nhưng **không chứng minh root/admin là cách sửa đúng**. Hãy kiểm tra path được phép, owner/ACL, working directory và cần quyền gì. Thử trong sandbox/fixture với identity được cấp.

### 18.3. Phân biệt permission và file existence

Một lỗi <code>No such file or directory</code> cũng có thể đến từ missing interpreter trong shebang, dynamic loader, thư mục cha không truy cập được hoặc path chứa ký tự CR. Đừng chỉ tạo một file rỗng cùng tên rồi tuyên bố fix.

### 18.4. Filesystem case sensitivity và symlink

Windows, Linux, macOS có semantics về case, symlink/reparse points, permissions và mount khác nhau. Một script truy cập <code>Data.JSON</code> trên máy có filesystem không phân biệt case có thể lỗi trên runner Linux khi file là <code>data.json</code>. MRE cần giữ tên file với case thật.

Symlink có thể làm relative path hoặc ownership khác. Đừng chỉ xem file leaf; nếu có liên quan bảo mật, kiểm tra cả path chain và trust boundaries.

## 19. Process tree, signals, exit status và cleanup

Khi script tạo child processes, MRE chỉ giữ lệnh cuối có thể loại bỏ chính vấn đề:

- Parent kết thúc nhưng child giữ pipe stdout mở.
- Job scheduler cancel parent nhưng descendants còn sống.
- Foreground/background process nhận signals khác nhau vì có hoặc không có TTY.
- Một trap cleanup chạy ở một code path nhưng không chạy khi SIGKILL/crash.
- Logging hoặc cleanup command chạy sau lệnh chính làm che mã thoát.
- Một process giữ file handle khiến output không thể rename/xóa trên Windows.

### 19.1. Quan sát process chỉ trong phạm vi cho phép

~~~bash
# Đọc thông tin process của shell hiện tại:
printf 'PID=%s PPID=%s\n' "$$" "$PPID"
# Khi ps có sẵn:
# ps -o pid,ppid,pgid,sid,stat,command -p "$$"
~~~

~~~powershell
# Chỉ quan sát process hiện tại:
Get-Process -Id $PID |
    Select-Object Id, ProcessName, StartTime
~~~

PID là dữ kiện tạm thời, có thể được OS tái sử dụng. Không dùng tên process chung để kill tiến trình ngoài fixture.

### 19.2. Timeout có thể chỉ dừng caller chứ không dừng remote task

Nếu CI dùng timeout để dừng local <code>ssh</code>, remote process có thể đã tạo side effects hoặc tiếp tục chạy tùy server/shell/PTY/lifecycle. MRE về timeout cần ghi **cả trạng thái remote**, dùng job ID và cancellation policy hợp lệ nếu task có quyền quan trọng.

### 19.3. Cleanup cần được quan sát như một bước riêng

Một <code>trap EXIT</code> trong Bash hoặc <code>finally</code> trong PowerShell giúp cleanup ở một số đường kết thúc, nhưng **không chạy trong mọi tình huống** như SIGKILL, host crash hoặc forced termination. Không làm MRE phá tài nguyên thật để kiểm tra; sử dụng temp files do chính lab tạo.

## 20. Timing, concurrency và race: đôi khi “thu nhỏ” làm lỗi biến mất

Một race có thể cần:

- Hai jobs cùng ghi một output path.
- Một producer ghi trong khi consumer đọc.
- Multiple workers cùng tạo temp file có tên cố định.
- File/lock trạng thái từ lần chạy trước.
- Network latency hoặc slow storage.
- Process scheduling làm thứ tự thao tác bị xen kẽ.

Nếu rút còn một process và một record làm lỗi biến mất, có thể bạn đã bỏ mất **điều kiện cạnh tranh**, không chứng minh lỗi gốc không tồn tại.

### 20.1. Giảm concurrency theo nấc

Thay vì chạy 100 jobs ngay, thử 1, 2, 4, 8 (trong giới hạn an toàn) và giữ cùng fixture/schema. Ghi số lần thử, timeout, failures và IDs của từng run.

Một thay đổi về tỷ lệ lỗi khi tăng concurrency chỉ là **tín hiệu**, chưa đủ xác định shared resource cụ thể. Phải kiểm tra ownership, atomicity, file naming, locking, transaction semantics và retries.

### 20.2. Không dùng sleep như phương án đồng bộ hóa chính

Thêm <code>sleep 2</code> có thể làm lỗi xuất hiện ít hơn nhưng không tạo mutual exclusion. Nếu race do nhiều processes cùng kiểm tra file tồn tại rồi ghi, cần atomic operation, lock, version precondition hoặc queue/idempotency phù hợp.

### 20.3. Giữ một trạng thái đầu vào lặp lại được

Fixture race nên có workspace riêng theo run, reset state có kiểm soát giữa các lần, và không dùng directories hệ thống chia sẻ cho tests. Nếu cần chạy nhiều processes chạm cùng một file, file đó phải thuộc workspace lab do người học sở hữu và có cleanup phù hợp.

## 21. External services và network: nên mô phỏng gì, giữ thật gì?

Một request đến API production có thể thất bại do DNS, proxy, TLS trust, auth, rate limits, response schema hoặc timeouts. Một MRE tốt cố **tách lỗi application logic khỏi lỗi môi trường remote**, nhưng không phải lúc nào cũng thay được server thật bằng mock.

### 21.1. Ba mức tái hiện

| Mức | Cách làm | Kết luận có thể rút |
| --- | --- | --- |
| Pure local fixture | JSON file/response mẫu, không network | Parser/logic độc lập network |
| Local fake service | Server giả trong sandbox có contract cố định | Client protocol, timeout và response handling cơ bản |
| Approved staging endpoint | Service gần production nhưng dữ liệu/credentials riêng | Tương tác thật với môi trường đã được kiểm soát |

Nếu lỗi chỉ xuất hiện với certificate chain hoặc proxy thật, một fake HTTP server không tự chứng minh nguyên nhân. Khi đó, giữ **đúng thuộc tính gây lỗi** trong staging được cấp quyền, không thu thập token thật.

### 21.2. Không bỏ qua host identity để “loại network”

Nếu SSH/TLS chứng thực thất bại, không vô hiệu hóa certificate/host-key verification để làm MRE “chạy được”. Điều đó thay một thuộc tính bảo mật cốt lõi, có thể biến bài test thành một đường đi nguy hiểm. Dùng certificate/host-key thử nghiệm hợp lệ trong môi trường được cấp.

### 21.3. Bỏ secrets khỏi MRE

Một API token thật không cần thiết cho nhiều lỗi quoting, JSON parsing hay PATH. Dùng fake token với cùng format/length nếu chỉ cần kiểm tra parser; nếu cần xác thực thật, dùng account/credential scope thử nghiệm và không ghi giá trị ra logs.

## 22. PowerShell: tái hiện trong child engine và tránh nhiễu từ profile

PowerShell 5.1 (<code>powershell.exe</code>) và PowerShell 7+ (<code>pwsh</code>/<code>pwsh.exe</code>) có thể chạy song song trên Windows nhưng khác .NET runtime, profile locations, modules, encoding defaults và native argument passing.

### 22.1. Kiểm tra engine thật bằng subprocess

~~~powershell
# Chỉ khi engine tương ứng đã cài:
# powershell.exe -NoProfile -NonInteractive -Command '$PSVersionTable.PSVersion.ToString()'
# pwsh.exe       -NoProfile -NonInteractive -Command '$PSVersionTable.PSVersion.ToString()'
~~~

<code>-NoProfile</code> bỏ PowerShell profile startup; <code>-NonInteractive</code> từ chối một số thao tác hỏi tương tác. Chúng **không tạo môi trường trống**, không thay quyền process và không đảm bảo script được gọi không còn phụ thuộc DLL, module hoặc cwd.

**Quy trình MRE:**

1. Ghi PowerShell edition và version đang lỗi.
2. Gọi đúng executable đã được cài, không chỉ mở tab mới trong Windows Terminal.
3. Dùng <code>-NoProfile -NonInteractive</code> cho cả W/F nếu muốn tách profile.
4. Ghi <code>PSModulePath</code> và modules thực sự được dùng.
5. Thử lại với input/cwd identical.
6. Nếu kết quả đổi, đưa từng dependency profile/module vào lại với test riêng.

### 22.2. Chỉ lấy environment variables cần chẩn đoán

~~~powershell
[pscustomobject]@{
    Edition        = $PSVersionTable.PSEdition
    Version        = $PSVersionTable.PSVersion.ToString()
    WorkingDir     = (Get-Location).Path
    HomePresent    = -not [string]::IsNullOrEmpty($env:HOME)
    ProgramPresent = [bool](Get-Command git -ErrorAction SilentlyContinue)
}
~~~

Trên Windows, <code>USERPROFILE</code> và những biến khác có vai trò tương tự <code>HOME</code> theo tool đang dùng; không cố biến mọi hệ thành cùng một môi trường bằng cách gán lại <code>HOME</code> trong session thật.

### 22.3. Process environment riêng trong PowerShell

Một subprocess có environment được xây từ launcher. Trong .NET có <code>System.Diagnostics.ProcessStartInfo</code> cho phép cấu hình child process environment khi <code>UseShellExecute</code> là false theo API/version.

**Nhưng** xóa toàn bộ environment rồi chạy native Windows program có thể làm mất <code>SystemRoot</code>, <code>TEMP</code>, certificate/user paths hoặc các biến cần cho runtime. Cần hiểu đúng dependency và chỉ giảm environment trong một test sandbox, không làm trên privileged process của production.

Một phương pháp đơn giản và ít nguy cơ là **khởi chạy đúng script file trong child pwsh**, pin input paths và version, rồi kiểm soát environment ở cấp CI/container/job runner. Nếu cần thu nhỏ đến từng biến, dùng launcher hỗ trợ explicit environment map và fixture được review thay vì sửa <code>$env:</code> của session cá nhân.

### 22.4. Native executable failure trong PowerShell

~~~powershell
# Windows-only demo: cmd.exe được dùng để trả một code cố định.
# Trong session PowerShell dành cho lab:
& cmd.exe /d /c exit /b 7
$rc = $LASTEXITCODE
Write-Output "Native exit code: $rc"
~~~

<code>$LASTEXITCODE</code> là numeric exit code của native executable gần nhất liên quan; <code>$?</code> là Boolean success của statement/pipeline PowerShell. Với cmdlets, lỗi không kết thúc còn liên quan <code>-ErrorAction</code>/<code>$ErrorActionPreference</code>.

Một MRE chỉ giữ text error và không giữ numeric status có thể bỏ lỡ đúng nguyên nhân CI báo success/failure sai.

## 23. CMD/batch trên Windows: /d, setlocal, percent expansion và ERRORLEVEL

CMD là command interpreter khác PowerShell. Một batch file có thể hoạt động khi chạy tay nhưng khác trong Task Scheduler vì cwd, account, PATH, delayed expansion, file encoding hoặc AutoRun.

### 23.1. /d giúp tách một nguồn startup

~~~bat
rem Chỉ minh họa trong CMD trên Windows:
cmd.exe /d /c "echo Child CMD started"
~~~

Với CMD, <code>/d</code> bỏ xử lý AutoRun commands theo cơ chế CMD, nhưng **không loại inherited environment, native search path hay quyền user**.

### 23.2. setlocal không phải env -i

~~~bat
@echo off
setlocal
set "LESSON_MODE=check"
echo Mode=%LESSON_MODE%
endlocal
~~~

<code>setlocal</code> tạo scope environment trong batch để những thay đổi có thể được khôi phục khi kết thúc scope. Nó **không xóa toàn bộ các biến đã kế thừa** như một child process thật sự được tạo với environment tối giản.

### 23.3. Percent expansion sớm trong parenthesized blocks

~~~bat
@echo off
setlocal
set "RESULT=old"
(
    set "RESULT=new"
    echo Inside block percent expansion: %RESULT%
)
endlocal
~~~

Tùy cách CMD parse parenthesized block, <code>%RESULT%</code> có thể được mở rộng ở thời điểm cả block được parse, làm kết quả nhìn như “đổi biến không có tác dụng”. Delayed expansion <code>!RESULT!</code> có rules khác, nhưng nó cũng tương tác với dấu chấm than trong dữ liệu.

MRE CMD phải giữ **đúng block structure và expansion mode**, không chuyển mọi dòng thành các lệnh rời rồi mất nguyên nhân.

### 23.4. Capture ERRORLEVEL đúng thời điểm

~~~bat
@echo off
setlocal
cmd.exe /d /c exit /b 7
set "RC=%ERRORLEVEL%"
echo Native exit code: %RC%
endlocal & exit /b %RC%
~~~

Đây là cấu trúc cho batch top-level được chạy riêng; <code>RC</code> cần được capture ở vị trí ngay sau command, không bị một lệnh khác ghi đè. Khi đưa vào block ngoặc, percent expansion lại cần xét riêng. Tránh dùng <code>IF ERRORLEVEL 7</code> như phép so **bằng đúng 7**: nó kiểm tra ngưỡng <code>≥7</code> theo behavior CMD.

## 24. SSH: MRE phải ghi rõ local shell, remote shell, PTY và environment

Với SSH, một lỗi có thể xảy ra ở nhiều tầng:

~~~text
Local Bash/PowerShell/CMD
    -> SSH client, host-key verification, user authentication
    -> SSH server, remote shell/exec mode
    -> remote PATH/cwd/permissions/stdin
    -> SSH channel/stdout/stderr/exit
~~~

### 24.1. Shell tương tác và remote command không cùng startup contract

~~~bash
# Chỉ minh họa với host được cấp quyền, không chạy trên host chưa xác minh.
# ssh student@example-host
# ssh -n -T student@example-host 'command -v example-tool'
~~~

Phiên đầu thường tạo shell tương tác; phiên thứ hai thực hiện exec request, không cần PTY và có startup/PATH khác. Nếu tool chỉ có khi login interactive, dùng MRE so remote command với full path và explicit environment, không chỉ thêm <code>-t</code> rồi coi là sửa.

### 24.2. -n chỉ phù hợp khi remote không cần stdin

Trong Bash:

~~~bash
# Với remote command không cần input, -n tránh SSH tiêu thụ stdin loop.
# while IFS= read -r host; do
#     ssh -n -T "$host" '/usr/bin/true'
# done < hosts.txt
~~~

Nếu remote program đọc data từ local pipe, <code>-n</code> sẽ chặn data. Trong MRE phải giữ contract stdin chính xác.

### 24.3. Không bỏ host-key verification cho MRE

Nếu remote command thất bại vì host key chưa được xác minh, không dùng <code>StrictHostKeyChecking=no</code> và cũng không sửa known_hosts bừa bãi. Chẩn đoán với host thử nghiệm đã được cấp quyền và trust được provisioned; nếu bất thường ở production, báo chủ sở hữu.

### 24.4. Exit code 255 chưa đủ phân loại

OpenSSH thường trả 255 cho client/transport/authentication errors, nhưng remote application cũng có thể trả 255. Một MRE cần phân biệt remote command đã bắt đầu chưa, output được tạo ra ở đâu và logs cấp phép cho thấy gì. Không chỉ dựa trên code duy nhất để kết luận network failure.

## 25. CI, cron, systemd, Task Scheduler: giữ nguyên launcher context

Một MRE chạy trong terminal có thể không tái hiện được lỗi của CI vì thiếu:

- Service account hoặc runner identity.
- Startup shell/noninteractive mode.
- Checkout workspace/cwd.
- PATH/module paths/tool versions.
- Secrets provider và permissions.
- stdin/TTY/headless behavior.
- Environment do launcher hoặc workflow config đặt.
- Timeout/cancellation/retry/overlap policy.

### 25.1. Hai chiến lược tái hiện

**Trong runner thử nghiệm:** dùng cùng image/toolchain, workflow step và account role nhưng fixture giả, credential test và permission tối thiểu. Ưu điểm: sát production; nhược điểm: cần cấu hình môi trường.

**Ngoài runner:** mô phỏng từng đặc tính bằng child process và explicit env/cwd/streams. Ưu điểm: nhanh, ít tác động; nhược điểm: không thể chứng minh mọi khác biệt của scheduler/sandbox/credential provider.

### 25.2. Không lấy screenshot của một terminal thay thế job logs

Terminal màu, prompt, current directory và shell aliases có thể không tồn tại trong CI. MRE nên cung cấp command line thực, sanitized environment facts, stdout/stderr/exit status, artifact/schema, phiên bản runtime và job launcher. Những yếu tố này dùng được dù không có GUI.

### 25.3. Scheduler có thể đổi cwd và account

- Cron có môi trường tối giản và startup khác interactive shell.
- systemd service có <code>WorkingDirectory</code>, <code>Environment</code>, <code>EnvironmentFile</code> và user policy riêng.
- Windows Task Scheduler có <code>Program/script</code>, <code>Arguments</code>, <code>Start in</code> và logon type/token.
- CI có workflow-specific working directory, image/toolchain, secret injection và job isolation.

Nếu MRE về cwd, hãy **giữ job launcher tương đương hoặc xác định rõ đang mô phỏng nó**. Không thay service system files để “rút gọn môi trường” nếu không có thẩm quyền.

## 26. Container và sandbox: môi trường nhỏ chưa chắc gần production

Container giúp pin image, tool versions và filesystem layout, nhưng có thể thêm khác biệt:

- User/UID/GID và filesystem mount ownership.
- Default cwd, entrypoint, environment và shell availability.
- Network namespace/proxy/DNS.
- Volumes/bind mounts, read-only root filesystem và tmpfs.
- Platform architecture, libc, CPU limits hoặc signal handling.
- TTY flag, stdin attachment và resource limits.

### 26.1. Dùng image đã pin, không chỉ nhãn latest

Một MRE container dùng tag <code>latest</code> có thể thay đổi khi image được cập nhật. Nếu cần tái hiện một behavior đã xác nhận, record **image digest/version, toolchain và run options**. Không tự tải untrusted image rồi chạy với host mounts/privileged flags để thử.

### 26.2. Một sơ đồ môi trường cô lập

~~~mermaid
flowchart TD
    A["Fixture nhỏ, không secrets"] --> B["Runner/container thử nghiệm"]
    B --> C["Image + OS/runtime pinned"]
    B --> D["Working directory + mounts được chỉ định"]
    B --> E["Environment allowlist"]
    B --> F["stdin/stdout/stderr + no TTY nếu cần"]
    C --> G["Run same command"]
    D --> G
    E --> G
    F --> G
    G --> H["Status + sanitized artifacts + hash/schema"]
~~~

### 26.3. Container cũng không phải bằng chứng đã loại mọi biến

Một container được tạo lại có thể vẫn phụ thuộc host kernel, CPU architecture, mounts, Docker/Podman implementation, network service và thời gian. Nếu lỗi chỉ thấy trên production kernel hoặc filesystem, MRE container khác môi trường có thể không tái hiện. Ghi **giới hạn của mô hình** để người bảo trì không suy quá mức.

## 27. Điều tra có hệ thống: một biến một lần, bisection và delta debugging

Có một tập yếu tố <code>E</code> gồm code steps, environment variables, startup files và tool flags. Mục tiêu là tìm một tập con nhỏ <code>E'</code> còn làm lỗi xuất hiện.

### 27.1. Quy trình giảm từng bước

1. Chạy baseline F và xác nhận failure condition.
2. Loại đúng một thành phần hoặc thay một biến bằng giá trị đối chứng.
3. Chạy lại với fixture/state tương đương.
4. Nếu lỗi vẫn xảy ra, giữ rút gọn; nếu lỗi mất, phục hồi thành phần và đánh dấu nó là ứng viên nguyên nhân.
5. Ghi lại kết quả, version, status và số lần thử.
6. Lặp tới khi các thành phần còn lại đều cần để tái hiện hoặc chi phí giảm tiếp không đáng.
7. Thử bản tối thiểu trên môi trường thứ hai cùng contract khi khả thi.

### 27.2. Chia đôi khi có nhiều yếu tố

Nếu script gồm 32 bước độc lập, bỏ từng bước một có thể rất tốn. Bạn có thể thử loại nửa tập, xem lỗi còn không rồi tiếp tục chia. Đây là ý tưởng của **delta debugging**. Nhưng chỉ dùng khi các bước có thể được tách mà vẫn giữ preconditions: bỏ bước tạo fixture rồi bước đọc fixture lỗi vì lý do mới **không phải** lỗi bạn đang truy tìm.

### 27.3. Ghi failure signature để không lẫn lỗi mới

Ví dụ sau khi bỏ một bước, script vẫn trả nonzero nhưng nay do <code>file not found</code> thay vì <code>unexpected token</code>. Kết luận “vẫn tái hiện” là sai nếu failure mode đã đổi.

Mỗi phép thử phải so **signature**: loại lỗi, code, message đã normalize, thời điểm, artifact và preconditions. Không chỉ kiểm tra <code>exit != 0</code> với mọi bài toán.

### 27.4. Khi lỗi xác suất, bisection cần nhiều phép thử

Nếu lỗi có xác suất 10%, một lần chạy không lỗi không phải bằng chứng một biến vô can. Cần số lần thử được chọn có chủ đích, giới hạn tổng chi phí và ghi tỷ lệ. Nếu không có khả năng thử đủ, hãy báo bất định và giữ điều kiện production trong mô hình.

### 27.5. MRE không cần bỏ hết mọi thành phần

Một MRE tốt vẫn có thể cần hai processes, một fixture Unicode và một environment variable. Đừng ưu tiên giảm số dòng bằng mọi giá nếu làm biến mất tương tác thực. **Đủ nhỏ để giải thích** quan trọng hơn “cực ngắn nhưng không còn đúng”.
## 28. Ghi nhật ký thí nghiệm và viết báo cáo MRE có thể chuyển giao

Một MRE không chỉ là code block. Nó là **gói thông tin** đủ để người khác tái hiện mà không đoán những dependencies ẩn.

### 28.1. Nhật ký thí nghiệm ngắn, có cấu trúc

| Run | Chỉ thay yếu tố nào? | Điều kiện còn giữ | Kết quả | Kết luận tạm thời |
| --- | --- | --- | --- | --- |
| B0 | Baseline | W: interactive terminal | PASS | Có môi trường làm đúng |
| F0 | Launcher | CI noninteractive | FAIL: 127 | Có khác biệt môi trường |
| F1 | Tool path | CI, absolute executable | PASS | Nghi command resolution |
| F2 | PATH entry | CI, PATH thêm đúng directory | PASS | Có thể pin toolchain |
| F3 | Profile disabled | Local child, same input | FAIL: 127 | Profile/PATH là ứng viên |

Những dòng trên chỉ là **dữ liệu minh họa**, không phải kết quả đã đo trên một máy thật. Cần ghi exact version/tool path đã được sanitize và lưu những thử nghiệm đã bác bỏ giả thuyết.

### 28.2. Mẫu báo cáo người khác có thể dùng ngay

~~~text
Title:
  Bash noninteractive fails to locate sample-tool when launched from CI.

Expected:
  Exit code 0; stdout is one JSON object.

Actual:
  Exit code 127; stderr says command not found.

Scope:
  Reproduced with harmless input fixture, no credentials/network.

Environment:
  OS: Linux (distribution/version, architecture if relevant)
  Shell: /bin/bash (version)
  Launcher: CI noninteractive job
  Working directory: /workspace/demo (sanitized)
  PATH fact: sample-tool directory absent
  stdin TTY: no; stdout TTY: no
  Toolchain: version pinned in working environment

Minimal steps:
  1. Prepare sample fixture in isolated workspace.
  2. Invoke child process with specified PATH/cwd.
  3. Run exactly the shown command.
  4. Capture status/stdout/stderr independently.

Evidence:
  Baseline vs reduced experiment table
  Expected/actual files, sizes and hashes when needed

Suspected cause:
  Tool path not provisioned for CI launcher.

Not yet established:
  Whether another tool version would behave identically.
~~~

Nếu không xác định được yếu tố nào, ghi **“chưa biết”** thay vì tự suy đoán. Báo cáo tốt phân biệt **quan sát**, **giả thuyết** và **kết luận đã được xác minh**.

### 28.3. Không xuất bản secrets cùng MRE

Không đính kèm:

- Raw environment dump chứa tokens/passwords.
- SSH private keys, cloud credentials, cookies, API keys.
- Full logs chứa PII hoặc nội dung file khách hàng.
- Hostnames, IPs, repository URLs hoặc đường dẫn nội bộ khi chúng không cần chứng minh lỗi.
- Crash dumps/core dumps chưa được đánh giá quyền truy cập.

Khi thay secrets bằng placeholder, đảm bảo **giữ thuộc tính cần tái hiện** (ví dụ độ dài, escaping, có khoảng trắng hay dấu nháy). Nếu không thể công bố dữ liệu mà lỗi chỉ xảy ra với dữ liệu đó, hãy mô tả bước giảm/redaction và báo phần không thể chia sẻ.

### 28.4. Biến MRE thành regression test

Một regression test nên:

1. Khởi tạo fixture/state trong workspace riêng.
2. Gọi đúng interpreter/executable version theo contract.
3. Kiểm tra exit code, stdout/stderr và artifact/schema.
4. Dọn tài nguyên do test tạo, kể cả error paths.
5. Không phụ thuộc internet, timezone, terminal hoặc current user trừ khi đó là điều kiện có chủ ý.
6. Chạy lại sau khi fix và trong CI target.
7. Ghi rõ điều kiện lỗi cũ để phòng regression.

Lưu một MRE không tự tạo test tự động. Cần **assertions** để test phân biệt lỗi thực với một lỗi mới, ví dụ parser lỗi vì thiếu fixture.

## 29. Case study A — Script tìm được tool khi chạy tay nhưng không tìm thấy trong cron/CI

### 29.1. Tình huống ban đầu

Một Bash script được dùng như sau:

~~~bash
#!/usr/bin/env bash

report-tool --format json > ./output.json
~~~

Trong terminal của developer, script chạy đúng. Trong CI, stderr báo <code>report-tool: command not found</code> và exit code thường liên quan command lookup failure (trong Bash, 127 là mã thông dụng khi command không tìm được).

### 29.2. Đặt giả thuyết có đối chứng

- H1: PATH của CI không có thư mục chứa <code>report-tool</code>.
- H2: CI dùng shell khác Bash và không hiểu script.
- H3: Cwd khác nên output path không như dự kiến.
- H4: Binary có trong CI nhưng sai architecture/interpreter hoặc thiếu permissions.

Không sửa cả bốn cùng lúc. Dùng phép đo read-only và fixture trước.

### 29.3. Rút gọn lần một: chỉ giữ command resolution

~~~bash
#!/usr/bin/env bash

if command -v report-tool >/dev/null 2>&1; then
    printf 'Tool resolved\n'
else
    printf 'Tool not found in PATH\n' >&2
    exit 127
fi
~~~

Nếu MRE trên CI vẫn báo không tìm thấy, lỗi thuộc tầng lookup/config ít nhất ở mức quan sát hiện tại. **Nó không test tool thực chạy được**, vì <code>command -v</code> chỉ kiểm tra resolution.

### 29.4. Rút gọn lần hai: gọi bằng full path đã được phê duyệt

Thử version/path đúng từ toolchain được quản lý:

~~~bash
# MINH HỌA: chỉ khi executable đã được provisioned.
# /opt/approved/bin/report-tool --version
~~~

Nếu full path hoạt động nhưng bare name không, có bằng chứng mạnh về PATH/resolution. Nếu full path vẫn fail với lỗi interpreter missing, shared library, permission hoặc binary architecture, cần đổi giả thuyết theo message thực tế.

### 29.5. Kiểm tra cwd như yếu tố độc lập

Sau khi tool chạy được, file <code>./output.json</code> vẫn có thể được tạo ở cwd khác giữa CI và terminal. Dùng output path trong workspace được CI chỉ định, không tự ghi vào filesystem system. Khi xử lý path, kiểm tra luôn file tồn tại và JSON schema, không chỉ exit 0.

### 29.6. Sửa đúng contract

- Pin runtime và tool version.
- Khai báo PATH có chủ đích trong job hoặc dùng absolute executable path tin cậy.
- Khai báo working directory/output path.
- Không dựa vào interactive profile hoặc alias.
- Test noninteractive execution và parser output.
- Không thêm <code>sudo</code> hoặc cấp quyền ghi vào system PATH để “sửa” command lookup.

**Bài học:** MRE 5–10 dòng đủ chứng minh **tác động của launcher PATH**, nhưng regression test cuối vẫn phải chạy cả tool thật với fixture an toàn để chứng minh business output.

## 30. Case study B — Cùng file CSV nhưng pipeline khác kết quả trên Linux/Windows

### 30.1. Quan sát

Developer dùng Windows editor tạo CSV hai dòng. Trong Bash trên Linux, parser ở CI đọc field cuối có ký tự bất thường, hoặc một phép so sánh string thất bại:

~~~text
name,mode
alpha,check
~~~

Nhìn như text bình thường nhưng file thật có thể dùng **CRLF**. Một số Windows PowerShell workflows còn tạo BOM hoặc UTF-16LE cho output tùy cmdlet/version.

### 30.2. Thu nhỏ theo chiều input

Thay một file 20 MB bằng hai fixtures 2 dòng trong workspace:

~~~bash
printf 'name,mode\r\nalpha,check\r\n' > ./case-crlf.csv
printf 'name,mode\nalpha,check\n' > ./case-lf.csv
~~~

Giữ parser, shell, cwd và locale. Chỉ thay một file input. Nếu lỗi xảy ra với CRLF nhưng không với LF, đã có tín hiệu liên quan newline.

### 30.3. Chứng minh byte difference

~~~bash
# Chỉ với file fixture đã tạo:
od -An -tx1 ./case-crlf.csv
od -An -tx1 ./case-lf.csv
~~~

Trong CRLF, mỗi record kết thúc bằng hex bytes <code>0d 0a</code>; trong LF kết thúc bằng <code>0a</code>. Nếu parser dùng Bash <code>read</code>, ký tự CR có thể còn trong biến.

### 30.4. Giữ encoding như yếu tố riêng

Tiếp theo tạo một fixture UTF-8 có BOM bằng API phù hợp, rồi so với no BOM. Không đổi đồng thời CRLF thành LF và UTF-16 thành UTF-8. Đối với PowerShell 5.1/7, so behavior của <code>Out-File</code>/<code>Set-Content</code> trên đúng version, không chỉ nhìn file trong Notepad.

### 30.5. Kết luận và fix

Nếu sự cố thực do CRLF, fix theo contract input parser: normalize trong ingestion theo một quy tắc được duyệt, hoặc cho parser hỗ trợ CRLF đúng cách. Nếu do BOM/encoding, chỉ định decoder/writer rõ. Sau fix, regression test cần giữ fixture gây lỗi cũ, không chỉ test fixture LF sạch.

**Bài học:** “cùng dòng chữ” không đồng nghĩa “cùng bytes”. Một MRE bảo toàn raw bytes giúp tránh nhầm lỗi shell quoting với lỗi encoding.

## 31. Case study C — PowerShell đọc config thành công nhưng CI trả sai status

### 31.1. Tình huống

Một PowerShell script gọi native tool để kiểm tra file:

~~~powershell
# Chỉ là mẫu minh họa về cấu trúc:
# & some-native-validator.exe --input './fixture.json'
# Write-Output 'Completed'
~~~

Trong Windows PowerShell terminal, người dùng thấy một dòng lỗi của tool. Nhưng CI chỉ nhận chữ <code>Completed</code> và báo success, dù native validator đã trả code khác 0.

### 31.2. Rút gọn tới cơ chế status

Trong PowerShell trên Windows:

~~~powershell
& cmd.exe /d /c exit /b 7
$nativeCode = $LASTEXITCODE

[pscustomobject]@{
    NativeExitCode = $nativeCode
    IsSuccess      = ($nativeCode -eq 0)
}
~~~

**Kỳ vọng:** native exit code là 7. Nếu script cần CI báo thất bại, phải **trả status lỗi ra process exit** hoặc ném terminating error theo launcher contract; in chữ “Completed” không phải completion signal.

### 31.3. Kiểm tra các bẫy khác

- <code>$LASTEXITCODE</code> có thể stale nếu không gọi native tool vừa rồi.
- <code>$?</code> chỉ là Boolean success trong PowerShell.
- Non-terminating cmdlet errors có behavior khác native exit.
- Native argument passing khác giữa Windows PowerShell 5.1 và PowerShell 7.3+.
- Output encoding và BOM có thể đổi artifact.
- CI shell có thể dùng <code>pwsh</code> thay <code>powershell.exe</code>.

### 31.4. Tách status khỏi nội dung business result

Một MRE tốt cần cho thấy: (a) native process trả 7; (b) wrapper bắt 7; (c) job process phải trả nonzero theo contract. Sau đó mới đưa validator thật vào lại, với fixture nhỏ và tool version được pin.

**Bài học:** Khi lỗi bị che bởi wrapper, rút gọn đến một native command trả status cố định có thể chỉ ra vấn đề trong **lớp truyền mã lỗi** mà không cần chạy toàn bộ business workflow.

## 32. Case study D — Lỗi chỉ xảy ra khi hai jobs chạy gần nhau

### 32.1. Tình huống

Một script tạo <code>./tmp/result.txt</code> rồi di chuyển thành <code>./report.txt</code>. Hai jobs cùng được scheduler kích hoạt, cùng dùng shared working directory. Từng job chạy riêng thì đúng; đồng thời có lúc output sai hoặc một job thất bại.

### 32.2. Rút gọn giữ đúng điều kiện cạnh tranh

Không loại bỏ job thứ hai khi tạo MRE, vì đó có thể là điều kiện gây lỗi. Thay:

- Input thật bằng hai fixtures nhỏ.
- Shared workspace production bằng lab directory có owner rõ.
- Bước xử lý lớn bằng một thao tác ghi file vô hại.
- Scheduler thật bằng hai child processes trong sandbox.
- Output name bằng file riêng trong lab.

### 32.3. Phép thử theo từng biến

1. Chạy tuần tự hai lần với cùng fixture: ghi status/artifact.
2. Chạy đồng thời **hai** instances trong phạm vi lab.
3. Giữ concurrency, đổi mỗi run thành private temp directory.
4. Giữ temp dir riêng, xem final artifact path còn shared không.
5. Thử serialization/lock được app hỗ trợ, không dùng <code>sleep</code> làm lock.
6. Chạy đủ số lần để quan sát tỷ lệ và ghi điều kiện.

### 32.4. Khi chỉ một thành phần gây lỗi

Nếu bỏ shared temp path khiến lỗi biến mất nhưng giữ cùng final output path vẫn còn lỗi, cần phân tích **hai vùng chia sẻ** độc lập. Một test case có thể cần cả writer và reader để giữ failure signature.

### 32.5. Khắc phục theo nguyên tắc

Job-specific workspace, atomic publication, locks/version preconditions và idempotency là những hướng tùy yêu cầu. Không cho rằng đổi tên temp file là đủ nếu hai jobs vẫn cập nhật chung resource cuối mà không điều phối.

**Bài học:** MRE của race có thể dài hơn MRE của parser error vì phải giữ tối thiểu **hai tác nhân và shared state**.
## 33. Bảng chẩn đoán nhanh: triệu chứng → phép rút gọn đầu tiên

| Triệu chứng | Phép rút gọn nên thử | Đừng vội làm |
| --- | --- | --- |
| Chạy tay được, cron không | So PATH, cwd và shell mode | Source mọi profile cá nhân |
| Script chỉ lỗi trên CI Linux | Pin interpreter/tool version, thu input fixture | Cài tool bằng sudo trên runner chung |
| PowerShell 5.1 chạy được, 7 lỗi | So edition, native args, modules, BOM | Thay toàn bộ syntax cùng lúc |
| <code>command not found</code> | Thử full path đã xác minh | Chỉnh system PATH bừa bãi |
| File không thấy | So cwd, script root và absolute path | Tạo file giả trong system dir |
| <code>Permission denied</code> | So identity/ACL/mode/file owner | Chạy admin/root để “fix” |
| <code>bad interpreter</code> | Xem shebang bytes, CRLF và interpreter path | Chmod 777 |
| Script có prompt trong CI | Thử stdin EOF/no TTY trong child | Pipe <code>yes</code> vào thao tác nguy hiểm |
| Job treo | Phân biệt auth, stdin, network, child process | Thêm sleep vô hạn |
| JSON parser fail | Giữ stdout/stderr riêng, so schema/bytes | Gộp <code>2>&1</code> vào JSON |
| Data khác khi redirect | So TTY, buffering, ANSI/progress | Ép PTY để “giống terminal” |
| Chỉ lỗi khi pipe | Test từng stage, capture pipe status | Chỉ xem exit code stage cuối |
| Output file có ký tự lạ | Xem BOM/CRLF/encoding/locale | Thay file bằng copy editor mới |
| File text giống nhưng hash khác | So raw bytes/EOL | Quy cho corruption khi chưa đo |
| Một case chỉ lỗi có dấu cách | Giữ đúng argument boundaries | Dùng eval/Invoke-Expression |
| Lệnh cho output sai trên Windows | So alias/native executable/CMD parsing | Chuyển nguyên lệnh Bash sang CMD |
| Job báo success nhưng không có artifact | Kiểm tra status và artifact schema | Tin mỗi dòng “Completed” |
| Chỉ lỗi khi gọi từ SSH | Tách local/remote shell, PTY/stdin/PATH | Tắt host-key verification |
| Container đúng, host sai | So filesystem mounts/UID/runtime | Chạy container privileged để thử |
| Test riêng chạy đúng, test suite lỗi | So shared state, environment, run order | Bỏ test “thỉnh thoảng fail” |
| Lỗi 1/20 lần | Lặp có giới hạn, đo rate/concurrency | Kết luận khỏi cần fix sau một lần pass |
| Dùng profile thì chạy đúng | Xác định biến/module nào được profile cung cấp | Đưa cả profile vào production |
| Native stderr có text nhưng status 0 | Kiểm tra tool contract và code | Coi mọi stderr là thất bại |
| Native tool nonzero bị wrapper che | Capture LASTEXITCODE hoặc $? đúng lúc | Chỉ parse thông báo tiếng Anh |
| Hai jobs ghi đè nhau | So tuần tự/đồng thời, private tmp paths | Dùng sleep làm lock |
| Retry làm duplicate | Tạo fixture có idempotency key/state | Retry mù quáng trên production |
| Thay PATH sửa lỗi nhưng còn không ổn định | Pin tool path/version + kiểm tra trust | Dùng directory user-writable cho privileged job |
| Không tái hiện được sau khi “đơn giản hóa” | Khôi phục last removed precondition | Công bố mẫu không còn biểu hiện lỗi |

### 33.1. Nhận diện lỗi mới phát sinh trong quá trình rút gọn

Nếu lỗi ban đầu là <code>invalid UTF-8</code> nhưng khi bỏ một bước, script chuyển sang <code>command not found</code>, đó là **một lỗi mới**, không phải chứng minh lỗi ban đầu vẫn còn. MRE đúng phải duy trì **failure signature**.

### 33.2. Tính an toàn là một tiêu chí của phép rút gọn

Thí nghiệm loại bỏ một credential hoặc quyền admin đôi khi khiến việc tái hiện bất khả thi; giải pháp là tạo environment test với **quyền thử tương đương về mặt chức năng**, không sao chép secrets production. Khi không thể tái hiện an toàn, ghi rõ giới hạn và sử dụng quan sát/telemetry theo quy trình được cấp.

## 34. Thí nghiệm thực hành: giảm môi trường có kiểm soát

Các bài sau ưu tiên **lệnh chỉ đọc hoặc dữ liệu tự tạo**, không đòi network, root hoặc quyền hệ thống. Chỉ làm bài tương thích OS/shell hiện có. Mỗi thí nghiệm đều có mục tiêu, cách thực hiện và kết quả định hướng.

### 34.1. Thí nghiệm A — phân biệt shell mode và TTY

~~~bash
printf 'flags=%s\n' "$-"
if [ -t 0 ]; then printf 'stdin=tty\n'; else printf 'stdin=not-tty\n'; fi
if [ -t 1 ]; then printf 'stdout=tty\n'; else printf 'stdout=not-tty\n'; fi
~~~

**Quan sát:** chạy trong terminal, rồi chạy cùng đoạn trong một file Bash từ terminal và khi redirect stdout. **Đáp án định hướng:** interactive flag và TTY của từng stream có thể khác nhau; không xem chúng là một khái niệm.

### 34.2. Thí nghiệm B — child environment sạch có PATH có chủ đích

~~~bash
env -i PATH=/usr/bin:/bin HOME=/tmp LANG=C /bin/sh -c '
    printf "Child PATH=%s\n" "$PATH"
    printf "Child HOME=%s\n" "$HOME"
'
~~~

**Kỳ vọng:** child chỉ nhận những biến được đặt/tự tạo thêm theo runtime; shell cha không bị thay. Đây là env minimization, không phải process isolation tuyệt đối.

### 34.3. Thí nghiệm C — so command resolution

~~~bash
type -a printf
command -v printf
~~~

**Câu hỏi:** <code>printf</code> là builtin, alias/function hay external executable? **Đáp án:** tùy shell và môi trường; để đối chiếu phải xem command resolution thực thay vì đoán từ tên.

### 34.4. Thí nghiệm D — cwd trong subshell

~~~bash
printf 'Before: %s\n' "$PWD"
(
    cd /tmp || exit 2
    printf 'Inside: %s\n' "$PWD"
)
printf 'After: %s\n' "$PWD"
~~~

**Kỳ vọng:** cwd caller không đổi. Nếu một script giả định <code>./config.json</code> nằm cạnh script, cần thử cwd khác và so với script-root path.

### 34.5. Thí nghiệm E — bash --noprofile --norc và -c

~~~bash
# Nếu /bin/bash tồn tại:
env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -c '
    case $- in *i*) echo interactive ;; *) echo noninteractive ;; esac
'
~~~

**Kỳ vọng:** noninteractive child không được thiết kế để đọc interactive profile; vẫn có OS filesystem/user identity của caller. Không gọi nó là sandbox hay bảo đảm mọi startup behavior đều bị loại ở mọi shell/version.

### 34.6. Thí nghiệm F — một argument hay hai?

~~~bash
f() {
    printf 'count=%s\n' "$#"
    printf 'arg=<%s>\n' "$@"
}
value='two words'
f "$value"
f $value
~~~

**Kỳ vọng với Bash IFS mặc định:** lần đầu một argument, lần hai hai. Nếu biến chứa glob metacharacters hoặc IFS bị đổi, behavior có thể phức tạp hơn.

### 34.7. Thí nghiệm G — stdin có data khác EOF

~~~bash
printf 'demo\n' | /bin/sh -c 'IFS= read -r x; printf "got=%s\n" "$x"'
/bin/sh -c 'if IFS= read -r x; then echo data; else echo EOF; fi' </dev/null
~~~

**Kỳ vọng:** đầu tiên đọc được data; thứ hai gặp EOF. Một pipe chưa đóng có thể chờ thay vì gặp EOF.

### 34.8. Thí nghiệm H — stdout/stderr/status độc lập

~~~bash
(
    printf 'DATA\n'
    printf 'DIAG\n' >&2
    exit 7
) > ./lab-result.txt 2> ./lab-diagnostics.txt
rc=$?
printf 'Status=%s\n' "$rc"
~~~

**Kỳ vọng:** stdout và stderr đi vào hai files riêng, status 7. Chỉ thực hiện trong lab directory nơi hai filenames chưa tồn tại; lệnh redirection có thể ghi đè.

### 34.9. Thí nghiệm I — Bash pipeline và pipefail

~~~bash
(
    set +e
    set +o pipefail
    false | cat
    printf 'Default=%s\n' "$?"
    set -o pipefail
    false | cat
    printf 'Pipefail=%s\n' "$?"
)
~~~

**Kỳ vọng:** 0 và nonzero. Nếu có wrapper <code>set -e</code> thì trong subshell đã tắt để thí nghiệm ghi được status.

### 34.10. Thí nghiệm J — CRLF vs LF, giữ nguyên bytes

~~~bash
# Chỉ chạy trong lab directory riêng.
printf 'x\r\n' > ./lab-crlf.txt
printf 'x\n'   > ./lab-lf.txt
od -An -tx1 ./lab-crlf.txt
od -An -tx1 ./lab-lf.txt
~~~

**Kỳ vọng:** có <code>0d 0a</code> so với <code>0a</code>. So màn hình của editor không đủ để kết luận bytes giống nhau.

### 34.11. Thí nghiệm K — không có newline cuối

~~~bash
printf 'alpha' > ./lab-no-lf.txt
printf 'alpha\n' > ./lab-with-lf.txt
wc -c < ./lab-no-lf.txt
wc -c < ./lab-with-lf.txt
~~~

**Kỳ vọng với ASCII/UTF-8:** 5 và 6 bytes. Khi dùng Bash <code>while read</code>, cần xử lý bản không có newline cuối theo contract.

### 34.12. Thí nghiệm L — locale ảnh hưởng sort

~~~bash
printf 'a\nZ\nz\n' | LC_ALL=C sort
~~~

**Câu hỏi:** kết quả có giống khi không đặt <code>LC_ALL=C</code> không? **Đáp án:** phụ thuộc locale mặc định và tool version. Nếu giống, không đủ khẳng định locale chưa từng ảnh hưởng lỗi khác.

### 34.13. Thí nghiệm M — JSON trên PowerShell, không format bảng

~~~powershell
[pscustomobject]@{
    Name = 'demo'
    Count = 2
} | ConvertTo-Json -Compress
~~~

**Kỳ vọng:** một JSON object. Không thêm <code>Write-Output 'Starting'</code> phía trước nếu contract stdout chỉ chứa JSON.

### 34.14. Thí nghiệm N — PowerShell process version

~~~powershell
[pscustomobject]@{
    PSVersion = $PSVersionTable.PSVersion.ToString()
    Edition   = $PSVersionTable.PSEdition
    PSHome    = $PSHOME
}
~~~

**Kỳ vọng:** phát hiện engine thực, không suy từ Windows Terminal icon. Khi gọi qua CI/Task Scheduler, executable path có thể chỉ tới engine khác.

### 34.15. Thí nghiệm O — native exit status của Windows PowerShell

~~~powershell
# Chỉ trên Windows có cmd.exe:
& cmd.exe /d /c exit /b 7
$rc = $LASTEXITCODE
Write-Output "Native exit code: $rc"
~~~

**Kỳ vọng:** 7. Trong Linux/macOS, không dùng <code>cmd.exe</code>; thay bằng process tương đương. Mục đích là đo numeric exit code, không nhìn text error.

### 34.16. Thí nghiệm P — phân biệt script root và cwd trong PowerShell

~~~powershell
# Đặt trong một file .ps1 thử nghiệm:
Write-Output "ScriptRoot=$PSScriptRoot"
Write-Output "WorkingDir=$((Get-Location).Path)"
~~~

**Kỳ vọng:** chúng có thể khác. Trong PowerShell interactive prompt, <code>$PSScriptRoot</code> không nhất thiết có giá trị như lúc chạy script file.

### 34.17. Thí nghiệm Q — Powershell no-profile không phải env sạch

~~~powershell
# Chỉ khi pwsh đã cài; chạy child với config không profile.
# pwsh -NoProfile -NonInteractive -Command '$PSVersionTable.PSVersion.ToString()'
~~~

**Câu hỏi:** child có kế thừa environment variables? **Đáp án:** có thể kế thừa từ launcher; no-profile không xóa environment và noninteractive không ngăn toàn bộ file/module loading.

### 34.18. Thí nghiệm R — rút gọn lỗi theo hai bước có đối chứng

Hãy giả lập một script xử lý ba việc: tìm tool, đọc CSV, xuất JSON. Một phiên CI lỗi “command not found”.

**Nhiệm vụ:** (1) rút script chỉ còn <code>command -v tool</code> và exit code rõ, (2) thử full executable path, (3) sau khi tool resolution ổn mới đưa input CSV vào.

**Đáp án:** tách lookup khỏi parser/input giúp tránh thay nhiều nguyên nhân cùng lúc. Phải ghi phiên bản/đường dẫn thật và không tự cài executable vào production.

### 34.19. Thí nghiệm S — giữ failure signature khi delta-debugging

Một script ban đầu lỗi “invalid UTF-8”. Bạn bỏ bước tạo file, script mới lỗi “file not found”.

**Đáp án:** đây là hai lỗi khác. Thử nghiệm rút gọn đó không giữ failure signature; cần khôi phục fixture creation hoặc thay bằng fixture độc lập có đúng bytes gây lỗi.

### 34.20. Thí nghiệm T — thiết kế MRE khi không thể dùng production secrets

Một app chỉ lỗi khi token chứa dấu <code>+</code>, <code>/</code> hoặc <code>=</code> và được đưa qua nhiều shell layers.

**Đáp án định hướng:** thay token bằng chuỗi giả có cùng ký tự đặc biệt/độ dài cần thiết, không dùng token thật; giữ đúng quoting/argument transport để kiểm tra parser. Nếu vấn đề liên quan xác thực server thật, dùng staging credential được cấp thay vì tự vô hiệu hóa TLS/SSH verification.

### 34.21. Thí nghiệm U — rút gọn một race

Một job chỉ lỗi khi hai instances cùng dùng <code>output.tmp</code>. Bạn thay bằng một process nên không còn lỗi.

**Đáp án:** giảm đã bỏ điều kiện race. Giữ hai process trong workspace riêng của lab, thay dữ liệu thật bằng file nhỏ, thử private temp files và locking theo hợp đồng. Không cần tái hiện bằng cách ghi đè file production.

### 34.22. Thí nghiệm V — viết một bug report đủ tốt

Viết tối đa một trang với: expected, actual, launcher, shell/version, cwd, tool path, stdin/TTY, input fixture, status/streams, ba lần thử có đối chứng và kết luận còn bất định.

**Đáp án định hướng:** người đọc phải có thể tái hiện lỗi mà không xin source code của toàn hệ thống, không cần secrets, không phải hỏi “ở cwd nào?” hoặc “exit code bao nhiêu?”.
## 35. Hai mươi câu hỏi tự kiểm tra có đáp án

### Câu 1. MRE có phải chỉ là một đoạn code thật ngắn?

**Đáp án:** không. MRE phải còn tái hiện đúng lỗi, có input, môi trường, hướng dẫn, expected/actual và status đủ để người khác thử lại. Một dòng code đã bỏ điều kiện gây lỗi không phải MRE.

### Câu 2. Vì sao nên tạo baseline W và F?

**Đáp án:** cần so môi trường đang hoạt động với môi trường thất bại theo cùng schema để xác định yếu tố khác nhau. Nếu chỉ có F, người điều tra khó biết thứ gì thay đổi từ trạng thái làm đúng.

### Câu 3. env -i có tạo sandbox không?

**Đáp án:** không. Nó giảm environment variables cho child nhưng vẫn dùng cùng filesystem, OS privileges, network, cwd và file descriptors theo process launch. Nó cũng có thể loại những biến tối thiểu cần cho native runtime.

### Câu 4. Nếu bỏ PATH rồi command không tìm thấy, có chứng minh script logic lỗi?

**Đáp án:** không. Có thể chỉ vì executable không được resolve. Thử PATH nhỏ có khai báo đúng tool hoặc full executable path; kiểm tra tool version và permissions trước khi kết luận.

### Câu 5. Cwd trong scheduler có tự bằng directory chứa script không?

**Đáp án:** không. Cwd do launcher/process quyết định; script directory là khái niệm khác. Dùng explicit paths hoặc working-directory setting có kiểm chứng và test từ cwd khác.

### Câu 6. Bash interactive có chắc stdin/stdout/stderr đều là TTY?

**Đáp án:** không. Một shell interactive có thể redirect một stream; một noninteractive command cũng có thể dùng PTY. Phải kiểm tra từng descriptor, không suy từ prompt.

### Câu 7. stdin EOF có giống pipe đang mở nhưng chưa có dữ liệu không?

**Đáp án:** không. EOF nghĩa không còn dữ liệu từ stream; một pipe có writer chưa đóng có thể khiến reader chờ. Trong CI, đó là hai tình huống treo rất khác nhau.

### Câu 8. Vì sao stderr có text chưa đủ kết luận lỗi?

**Đáp án:** tool có thể dùng stderr cho warning/progress và vẫn trả 0. Ngược lại, tool có thể trả nonzero dù stdout có data. Dùng exit status và tool contract, đồng thời kiểm tra artifact.

### Câu 9. Vì sao default Bash pipeline có thể che lỗi upstream?

**Đáp án:** theo Bash mặc định, pipeline status thường là status của stage cuối. <code>pipefail</code> đổi quy tắc; <code>PIPESTATUS</code> giúp lấy status từng stage nếu capture ngay. POSIX sh không bắt buộc hỗ trợ pipefail.

### Câu 10. set -e có tự phát hiện mọi lỗi shell không?

**Đáp án:** không. Errexit có những ngoại lệ theo control-flow context như conditionals, AND/OR lists và pipelines. MRE phải giữ ngữ cảnh lệnh ban đầu thay vì tách một dòng mà làm đổi behavior.

### Câu 11. Vì sao phải bảo toàn file CRLF/BOM trong MRE?

**Đáp án:** vì parser/command có thể phụ thuộc byte sequence. Nếu editor viết lại file thành LF/UTF-8 no BOM khi rút gọn, lỗi có thể mất. Hãy tạo fixture nhỏ với bytes được chỉ định và kiểm tra qua <code>od</code> hoặc API đọc bytes.

### Câu 12. Việc sửa lỗi bằng sudo có phải kết luận an toàn?

**Đáp án:** không. Nó chỉ gợi ý permission/identity có liên quan, nhưng tăng quyền có thể che sai path, ACL, service account hoặc dependency. Cần sửa policy/ownership/launcher đúng thay vì cấp quyền thừa.

### Câu 13. PowerShell -NoProfile có xóa environment variables không?

**Đáp án:** không. Nó bỏ PowerShell profiles theo startup behavior. Process vẫn có môi trường inherited, PATH, module paths và quyền hệ điều hành. Dùng child process với environment rõ nếu cần cô lập thêm.

### Câu 14. Tại sao cần phân biệt $LASTEXITCODE và $? trong PowerShell?

**Đáp án:** <code>$LASTEXITCODE</code> thường chứa numeric exit status từ native executable gần nhất liên quan; <code>$?</code> là Boolean success của statement/pipeline. Một CI wrapper chỉ in “Completed” có thể che native failure nếu không capture numeric code.

### Câu 15. Chạy CMD với /d có loại hết sự khác biệt môi trường không?

**Đáp án:** không. Nó loại CMD AutoRun theo behavior áp dụng, không bỏ inherited environment, cwd, PATH hoặc account permissions. <code>setlocal</code> giới hạn phạm vi thay đổi biến trong batch chứ không xóa toàn bộ environment.

### Câu 16. Vì sao việc bỏ một bước khiến script vẫn trả nonzero chưa đủ chứng minh lỗi còn?

**Đáp án:** nonzero mới có thể do missing fixture hoặc command not found thay vì lỗi ban đầu. Phải giữ **failure signature** gồm loại lỗi, status, message/category, output và preconditions.

### Câu 17. Race condition có thể có MRE chỉ một process không?

**Đáp án:** đôi khi race giữa asynchronous tasks trong một process vẫn có thể được tái hiện, nhưng nếu lỗi gốc do **hai processes dùng shared resource**, bỏ một process thường làm mất điều kiện gây lỗi. MRE cần giữ số tác nhân và shared state tối thiểu.

### Câu 18. Một lần chạy MRE không lỗi có chứng minh giả thuyết sai không?

**Đáp án:** không nếu lỗi nondeterministic. Cần nhiều lần thử có giới hạn, cùng điều kiện và ghi tỷ lệ lỗi. Nếu không đủ mẫu, báo bất định; không tuyên bố đã sửa sau một lần pass.

### Câu 19. Có nên bỏ SSL/SSH host verification để tái hiện lỗi network?

**Đáp án:** không. Việc đó đổi trust boundary quan trọng và gây nguy cơ kết nối sai endpoint. Dùng staging với certificate/host key hợp lệ hoặc kiểm tra lỗi bằng logs/metadata được cấp.

### Câu 20. Sau khi MRE tái hiện được, cần làm gì?

**Đáp án:** xác định nguyên nhân theo phép thử có đối chứng, đưa ra fix ở đúng tầng, biến MRE thành regression test có assertions, kiểm tra cả failure paths và môi trường mục tiêu, sau đó ghi giới hạn áp dụng/rollback. MRE giúp chứng minh lỗi, nhưng bản thân nó không phải bản sửa chữa.

## 36. Checklist: biến sự cố thành MRE an toàn và có thể bàn giao

### 36.1. Mô tả vấn đề trước khi thử

- **Có một câu Expected vs Actual** cụ thể, không chỉ “script lỗi”.
- **Biết failure signature**: error category, numeric status, stdout/stderr và artifact.
- **Ghi cách gọi thật**: executable, arguments, shell và launcher.
- **Ghi baseline W/F theo cùng schema** nếu có thể.
- **Giải thích điều kiện cần giữ** để lỗi còn xuất hiện.
- **Không sử dụng dữ liệu nhạy cảm** chỉ vì lỗi production cần nó.
- **Phân biệt quan sát và giả thuyết** trong báo cáo.

### 36.2. Runtime, shell và toolchain

- **Xác định shell loại gì**: POSIX sh, Bash, PowerShell 5.1/7, CMD.
- **Kiểm tra shell mode** interactive/login/noninteractive, startup files nếu liên quan.
- **Không mặc định PowerShell trong Windows Terminal là phiên bản 7**.
- **Pin executable path và version** khi command resolution là nghi vấn.
- **Phân biệt alias, function, builtin và external executable**.
- **Không chuyển nguyên quoting Bash sang PowerShell/CMD** rồi kết luận giống nhau.
- **Không dùng eval/Invoke-Expression từ dữ liệu chưa tin** để tạo bản tái hiện ngắn hơn.
- **Không tự cài công cụ/chỉnh hệ thống** để làm một test lặp lại.

### 36.3. Environment, cwd và identity

- **Liệt kê những environment variables liên quan**, không dump tất cả.
- **Dùng env -i trong child khi thích hợp**, không coi nó là sandbox.
- **Chỉ giữ PATH, HOME, LANG, TEMP và các variables thật sự cần** theo platform.
- **So cwd với script root**, dùng fixtures và path có chủ đích.
- **Kiểm tra account/service identity, mode/ACL** thay vì nâng quyền bừa bãi.
- **Không phụ thuộc profile interactive** cho CI/service automation.
- **Giữ nguyên file case, symlink/mount properties** nếu chúng gây lỗi.
- **Biết toolchain còn phụ thuộc OS/filesystem** dù environment đã tối giản.

### 36.4. Streams và dữ liệu

- **Kiểm tra TTY cho stdin, stdout, stderr riêng** nếu tool thay behavior theo terminal.
- **Phân biệt EOF với pipe còn mở**.
- **Không gộp diagnostics vào stdout của JSON/CSV consumer**.
- **Capture numeric exit code đúng thời điểm** trước logging/cleanup.
- **Với Bash pipeline, kiểm tra pipefail/stage statuses** khi cần.
- **Với PowerShell, phân biệt cmdlet errors và native LASTEXITCODE**.
- **Giữ raw bytes của fixture**: UTF-8/BOM, CRLF/LF, final newline, NUL.
- **Pin locale/timezone/culture nếu chúng ảnh hưởng test**.
- **Kiểm tra output schema/artifact** ngoài process exit 0.

### 36.5. Tình huống bất định và external dependencies

- **Giữ đủ process/concurrency** nếu đang điều tra race.
- **Dùng workspace riêng theo run** và cleanup tài nguyên do mình tạo.
- **Không dùng sleep như lock** hoặc retry mù quáng khi có side effects.
- **Dùng fake services/staging hợp lệ** trước khi đụng production.
- **Không vô hiệu hóa certificate/SSH trust checks** để “loại bỏ” lỗi.
- **Ghi rate và số lần thử** khi lỗi không xuất hiện mọi lần.
- **Giữ failure signature khi rút gọn**, không đánh đồng mọi nonzero.
- **Đặt limits/timeout cho test** để tránh treo runner/host.
- **Không chạy untrusted code với root/admin** vì muốn tái hiện lỗi quyền.

### 36.6. Trình tự bàn giao và regression

- **MRE có thể chạy lại từ workspace sạch** theo hướng dẫn.
- **Fixture nhỏ được sinh từ nguồn an toàn**, không chứa secret.
- **Có bảng các phép thử một-biến-một-lần** và kết quả.
- **Có chỉ dẫn phiên bản/OS tối thiểu**, không tuyên bố hỗ trợ mọi nền tảng.
- **Có expected/actual/status/schema** rõ và test cả negative case.
- **Báo điều chưa xác nhận** và những giới hạn của mô hình.
- **Sau khi fix, tạo regression test từ MRE** và chạy trên runner đích.
- **Không xóa dấu vết điều tra/fixtures cần cho review** ngoài quy trình.
- **Có owner và rollback plan** khi fix tác động scheduler, CI hoặc service.

### 36.7. Bảy câu hỏi tự rà soát

1. **Lỗi đúng là gì?** Có dấu hiệu khách quan và failure signature hay chỉ cảm giác?
2. **Điều kiện nào đang khác?** Launcher, shell, cwd, PATH, stdin/TTY, permissions, bytes hay thời gian?
3. **Mình đã thay đúng một yếu tố chưa?** Nếu thay nhiều, kết luận có đủ cơ sở không?
4. **MRE vẫn tạo cùng lỗi chứ?** Hay đang fail vì thiếu fixture sau khi rút gọn?
5. **Có thể lặp lại an toàn không?** Không cần credentials, quyền cao hay dữ liệu production?
6. **Người khác có thể chạy lại được không?** Có version, input, steps, output và status đủ rõ?
7. **Sau khi sửa, test nào ngăn lỗi quay lại?** Có regression test và môi trường kiểm chứng thật không?

**Mục tiêu cuối không phải một lệnh ngắn đến mức không còn hiểu nó; mục tiêu là một hệ thử nghiệm nhỏ có đủ bằng chứng để tìm nguyên nhân và không cần đoán.**
## 37. MRE hoàn chỉnh: chứng minh lỗi do cwd, không phải PATH hay quyền

Đây là một ví dụ **tự chứa, không cần network, không cần root, không sửa cấu hình hệ thống**. Nó tạo workspace riêng, file fixture đơn giản và hai script POSIX sh. Bạn có thể đọc và chạy thử trên hệ Unix-like có <code>mktemp</code>, <code>cat</code>, <code>wc</code>, <code>mkdir</code>, <code>rm</code> và <code>rmdir</code> theo cách thông dụng.

### 37.1. Giả thuyết

Một script dùng <code>./input.txt</code> nên chỉ hoạt động khi cwd là thư mục chứa file. Khi launcher ở cwd khác, nó trả lỗi “MISSING_INPUT”, dù script file và fixture đều còn nguyên.

### 37.2. Tạo fixture cô lập và hai cách gọi

~~~bash
(
    set -eu

    lab=$(mktemp -d) || exit 2

    cleanup() {
        # Chỉ dọn đúng file do bài lab vừa tạo.
        rm -f -- "$lab/input.txt" "$lab/check.sh" "$lab/check-fixed.sh"
        rmdir -- "$lab/other" "$lab" 2>/dev/null || :
    }
    trap cleanup EXIT

    mkdir -- "$lab/other"
    printf 'alpha\n' > "$lab/input.txt"

    # Phiên bản phụ thuộc cwd:
    cat > "$lab/check.sh" <<'SCRIPT'
#!/bin/sh
if [ ! -f './input.txt' ]; then
    printf 'MISSING_INPUT\n' >&2
    exit 2
fi
wc -c < './input.txt'
SCRIPT

    printf 'Case W: cwd contains fixture\n'
    ( cd "$lab" && /bin/sh './check.sh' )

    printf 'Case F: cwd is another directory\n'
    if ( cd "$lab/other" && /bin/sh "$lab/check.sh" ); then
        printf 'Unexpected success\n' >&2
        exit 1
    else
        code=$?
        printf 'Expected failure, code=%s\n' "$code"
    fi

    # Phiên bản mới: input là argument, không dùng ./input.txt.
    cat > "$lab/check-fixed.sh" <<'SCRIPT'
#!/bin/sh
if [ "$#" -ne 1 ]; then
    printf 'Usage: check-fixed.sh FILE\n' >&2
    exit 2
fi
if [ ! -f "$1" ]; then
    printf 'MISSING_INPUT\n' >&2
    exit 2
fi
wc -c < "$1"
SCRIPT

    printf 'Case FIX: explicit input path from another cwd\n'
    ( cd "$lab/other" && /bin/sh "$lab/check-fixed.sh" "$lab/input.txt" )
)
~~~

**Kết quả dự kiến:** Case W in số bytes của <code>alpha</code> cộng newline (6 bytes); Case F báo <code>MISSING_INPUT</code> và code 2; Case FIX in 6 bytes dù cwd ở <code>other</code>. Không có file production nào được đọc hay ghi; bài lab chỉ tạo và xóa các file có tên đã biết trong directory vừa được <code>mktemp -d</code> cấp.

### 37.3. Phân tích điều kiện được giữ và thay

| Case | Code | Input bytes | Cwd | Kết quả |
| --- | --- | --- | --- | --- |
| W | <code>check.sh</code> | <code>alpha</code> + LF | <code>lab</code> | PASS |
| F | Cùng <code>check.sh</code> | Không đổi | <code>lab/other</code> | FAIL: code 2 |
| FIX | <code>check-fixed.sh</code> | Không đổi | <code>lab/other</code> | PASS |

W và F **chỉ thay cwd** trong mô hình thí nghiệm, nên đủ cơ sở kết luận script cũ phụ thuộc relative input path. FIX là thay đổi code đã kiểm tra ở cwd khác.

**Giới hạn:** mô hình này chưa tự chứng minh mọi trường hợp symbolic link/permission/encoding của path; nó chỉ chứng minh một lỗi cwd cụ thể bằng fixture vô hại. Với script production, input path chưa tin vẫn cần validation và filesystem access controls.

### 37.4. Bước thử nâng cao: kiểm tra trong child environment nhỏ

Nếu có <code>env -i</code>, có thể thay lời gọi Case W bằng một child chỉ có vài biến:

~~~bash
# Chỉ minh họa với biến lab còn trong scope của bài thực hành.
# ( cd "$lab" &&
#   env -i PATH=/usr/bin:/bin HOME="$lab" /bin/sh './check.sh' )
~~~

Nếu command vẫn chạy đúng khi environment nhỏ, điều đó giúp bác bỏ **một số giả thuyết** về biến môi trường, nhưng không chứng minh mọi environment variable vô can trên mọi OS. Phải giữ cwd/input/toolchain giống trong so sánh.

### 37.5. Chuyển thành regression test

Sau khi sửa script, test nên luôn gọi nó **từ cwd khác** và truyền absolute input path, kiểm tra output 6 bytes và exit 0. Đồng thời có negative test thiếu argument phải trả code 2.

Lỗi được phát hiện và sửa theo cách **không cần thay system PATH, không dùng sudo và không nạp profile**. Đây chính là giá trị của MRE: giảm nhiễu, giữ điều kiện cần, tìm nguyên nhân ở đúng tầng.

## 38. Tài liệu nền và giới hạn khi vận dụng

Các nguồn sau hữu ích để đối chiếu syntax/behavior theo shell và OS cụ thể:

1. [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/) — shell invocation, startup files, quoting, expansion, variables, pipelines, <code>PIPESTATUS</code> và shell options.
2. [GNU Coreutils: env invocation](https://www.gnu.org/software/coreutils/manual/html_node/env-invocation.html) — môi trường của child process và cách thiết lập/loại bỏ các biến.
3. [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html) — cú pháp shell portable, redirection và exit semantics.
4. [Microsoft Learn: about_Pwsh](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pwsh) — cách gọi <code>pwsh</code>, options của PowerShell process.
5. [Microsoft Learn: about_Preference_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_preference_variables) — PowerShell preferences, error behavior và các khác biệt theo version.
6. [Microsoft Learn: about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing) — PowerShell parser và native argument passing.
7. [Microsoft Learn: about_Character_Encoding](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding) — encoding, BOM và các mặc định PowerShell 5.1/7.x.
8. [Microsoft Learn: Get-Command](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/get-command) — command resolution và command metadata.
9. [Linux man-pages: environ(7)](https://man7.org/linux/man-pages/man7/environ.7.html) — process environment trên Linux.
10. [Linux man-pages: execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html) — program execution, arguments, environment và interpreter behavior.

**Khi tra cứu:** chọn đúng phiên bản tài liệu phù hợp runtime hiện có. Những chi tiết <code>env</code>, <code>stat</code>, <code>readlink</code>, GNU/BSD utilities, PowerShell 5.1/7, Windows CMD và POSIX sh không phải luôn tương đương. Cũng cần phân biệt những lệnh **chỉ đọc metadata** với những lệnh tạo/xóa file trong ví dụ: mọi file tạo/xóa phải nằm trong workspace thử nghiệm thuộc người học.

### 38.1. Những kết luận không nên suy ra từ MRE

- MRE chạy đúng trong container không chứng minh production kernel, mounts và network cũng đúng.
- MRE không tái hiện được race trong 3 lần chạy không chứng minh race đã biến mất.
- Việc đổi absolute path sửa triệu chứng không tự xác định mọi nguyên nhân command resolution.
- <code>env -i</code> không tương đương sandbox/least-privilege container.
- Tắt profile không xác minh script/module source đáng tin.
- Exit 0 không tự chứng minh JSON/artifact đáp ứng business contract.
- Một fix làm test pass ở Bash không tự đúng trong PowerShell hoặc CMD.
- Hash file cho biết bytes tại thời điểm đo; không chứng minh source provenance nếu nguồn hash không đáng tin.
- Redact secrets có thể làm mất điều kiện lỗi nếu special characters/length có liên quan; cần dùng fixture tương đương về đặc tính.
- MRE đã giúp xác định bug vẫn cần regression tests, code review và triển khai theo chính sách.

---

**Ghi nhớ:** **Thu nhỏ môi trường** không có nghĩa xóa mọi biến rồi mong lỗi tự giải thích. Cần bắt đầu bằng **failure signature rõ, hai baseline W/F, một fixture an toàn**, sau đó thử **từng yếu tố một**: shell/launcher, cwd, PATH, startup profiles, stdin/TTY, stdout/stderr, exit code, locale, encoding, permissions, process lifecycle và timing. **MRE** phải giữ đủ điều kiện làm lỗi xuất hiện—kể cả hai workers nếu lỗi là race, hoặc đúng bytes CRLF/BOM nếu lỗi là parser. Dùng child process như <code>env -i</code> hay <code>pwsh -NoProfile</code> để giảm nhiễu, nhưng đừng nhầm chúng là sandbox hoặc cách thay thế kiểm tra quyền. Sau khi tìm nguyên nhân, hãy viết **fix ở đúng tầng**, tạo **regression test có assertions** và ghi rõ những gì MRE chưa chứng minh. Một tình huống nhỏ có thể tái hiện chính xác đáng giá hơn một bản log dài không ai biết phải kiểm tra từ đâu.