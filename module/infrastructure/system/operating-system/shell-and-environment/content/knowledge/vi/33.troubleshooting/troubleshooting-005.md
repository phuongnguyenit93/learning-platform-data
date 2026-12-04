# Tìm nguồn cấu hình đã gán hoặc ghi đè một giá trị

Một script chạy đúng khi bạn mở Bash trong terminal, nhưng khi CI chạy thì lệnh `python` lại trỏ tới trình thông dịch khác. Trong PowerShell, bạn vừa đặt `$env:APP_MODE='test'`, vậy mà ứng dụng vẫn dùng `production`. Bạn sửa file `~/.bashrc` nhưng tác vụ qua `cron` không đổi; hoặc đổi biến môi trường trong Windows Settings nhưng một IDE đã mở từ trước vẫn nhận giá trị cũ. Những biểu hiện này thường có chung một câu hỏi chẩn đoán: **giá trị mà tiến trình thật sự dùng đến từ đâu, được gán vào lúc nào, và bị lớp nào ghi đè?**

Trong chương **Chẩn đoán** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này xây dựng một phương pháp truy vết **nguồn gốc cấu hình** (*configuration provenance*) ở shell, ứng dụng, runner CI, dịch vụ và hệ thống Windows/Linux. Đây là kỹ năng quan trọng khi làm chủ đường dẫn, quoting, biến môi trường, `PATH`, luồng vào/ra, pipeline, mã thoát và tự động hóa bằng Bash hoặc PowerShell.

**Sau bài học, bạn có thể:**

- Phân biệt **giá trị mặc định**, **file cấu hình**, **environment**, **command-line option**, **profile**, **runtime override** và **cấu hình được cache**.
- Đặt câu hỏi đúng về **process ID, shell, user, working directory, thời điểm khởi chạy** và thứ tự nạp cấu hình.
- Truy vết **ai gán một biến** và **ai ghi đè nó**, kể cả khi có nhiều file startup hoặc process con.
- Sử dụng Bash, PowerShell và những công cụ chẩn đoán đọc-only để khoanh vùng nguồn.
- Phân biệt Windows **Process/User/Machine** environment và Linux/WSL process environment.
- Chẩn đoán cấu hình khác nhau giữa terminal, SSH, `sudo`, `cron`, `systemd`, IDE, CI và container.
- Tạo *provenance report* không làm lộ secret và đề xuất cách sửa ở **đúng lớp**, không vá sai chỗ.

> **An toàn:** Các ví dụ dùng biến và tên giá trị giả như `DEMO_MODE=testing`. Không in toàn bộ environment, API token, connection string hoặc raw command arguments trong logs công khai. Khi cần xem một giá trị nhạy cảm, kiểm **nguồn, phạm vi và sự hiện diện** thay vì ghi raw value ra stdout/stderr.

## 1. Đầu tiên: cấu hình không phải một biến toàn cục duy nhất

Một “cấu hình” có thể tồn tại ở nhiều nơi:

| Nơi lưu | Ví dụ | Ai đọc và lúc nào? |
| --- | --- | --- |
| Mặc định trong code | `timeout=10` | Khi ứng dụng khởi tạo |
| File chung hệ thống | `/etc/...` hoặc file trong `ProgramData` | Theo quy tắc của ứng dụng |
| File theo người dùng | `~/.config/...` hoặc profile | Khi tool/shell nạp |
| File theo project | `.env`, `config.json`, config repo | Khi launcher/app quyết định đọc |
| Environment của process | `APP_MODE=testing` | Khi process tạo hoặc đọc biến |
| CLI flags | `--mode staging` | Khi parser đọc argv |
| Runtime/API override | App gọi hàm `set_option` | Trong vòng đời process |
| Remote/managed config | Secret manager, feature flag service | Khi client fetch/cache/refresh |

Không tồn tại một thứ tự ưu tiên phổ quát kiểu “**CLI luôn thắng env, env luôn thắng file**”. Mỗi ứng dụng có thể đặt precedence khác nhau, thậm chí đổi theo version hoặc theo **subcommand**.

**Việc đầu tiên là tìm hợp đồng cấu hình của đúng ứng dụng**, sau đó đối chiếu nó với những lớp thực tế hiện diện trong phiên chạy bị lỗi.

## 2. Mô hình truy vết: giá trị, nguồn, phạm vi, thời điểm

Một dòng kết quả chẩn đoán nên trả lời bốn câu:

```text
key       : APP_MODE
value     : testing                    # Chỉ là dữ liệu giả không nhạy cảm
source    : process environment
scope     : child process PID 1234
loaded_at : lúc child được tạo
```

Nếu chỉ ghi `APP_MODE=testing` mà không có **source/scope/time**, bạn chưa biết:

- Có phải biến của terminal hiện tại không?
- Process con có được tạo **trước khi** bạn thay biến không?
- Một option CLI có ghi đè giá trị ấy không?
- App đã **cache** cấu hình từ lúc startup chưa?
- Log đang lấy giá trị **sau** bước override khác hay trước?

Vì vậy provenance cần ít nhất: tên key, nguồn, thứ tự ưu tiên, thời điểm áp dụng, process/scope, và **mức độ tin cậy của bằng chứng**.

## 3. Phân biệt “giá trị được đặt” và “giá trị có hiệu lực”

Ví dụ một ứng dụng:

```text
defaults:      APP_MODE=production
config file:   APP_MODE=development
environment:   APP_MODE=testing
CLI argument:  --mode staging
effective:     APP_MODE=staging  (nếu ứng dụng định nghĩa CLI thắng)
```

Việc đọc `printenv APP_MODE` chỉ chứng minh **environment của process đọc được giá trị**, không chứng minh app sử dụng giá trị đó làm cấu hình cuối. App có thể:

- Ưu tiên CLI flag.
- Lấy giá trị từ một config khác.
- Từ chối giá trị không hợp lệ rồi fallback.
- Đọc environment **một lần khi startup**.
- Cho phép cấu hình runtime thay đổi sau khi nạp.

**“Được đặt ở đâu?”** và **“Cái nào thực sự thắng?”** là hai phép điều tra khác nhau.

## 4. Sơ đồ các tầng có thể ghi đè

```mermaid
flowchart TD
    A["Default trong ứng dụng"] --> F["Resolver / precedence của app"]
    B["Config hệ thống"] --> F
    C["Config user / project"] --> F
    D["Environment process"] --> F
    E["CLI flags / API override"] --> F
    F --> G["Giá trị hiệu lực"]
    G --> H["Cache / đối tượng runtime"]
    H --> I["Hành vi thực tế"]
    J["Shell startup / launcher / CI"] --> D
```

Các mũi tên **không nói mỗi lớp luôn thắng lớp trước**. Thứ tự thực tế do ứng dụng thiết kế. Đừng suy ra precedence từ thứ tự tên gọi trong sơ đồ.

Trường hợp đặc biệt: một biến có thể được gán nhiều lần **ngay trong cùng một lớp**. Ví dụ `PATH` được gán trong `/etc/profile`, nối thêm trong `~/.profile`, rồi thay lại trong `~/.bashrc` và cuối cùng bị launcher/IDE override.

## 5. Xác nhận đúng tiến trình đang gặp lỗi

Trước khi mở file cấu hình, ghi một bản chụp thông tin **không nhạy cảm** của process:

| Trường | Mục đích |
| --- | --- |
| Runtime/OS | Bash, PowerShell, Windows executable, Linux/WSL |
| Process ID | Phân biệt nhiều phiên đang sống |
| Parent/launcher | Terminal, IDE, SSH, service manager, CI runner |
| User/identity | Windows token hoặc Unix UID/GID |
| CWD | Một config relative path có thể chọn file khác |
| Executable path/version | Có đang dùng đúng runtime/tool không? |
| Effective config source | Được resolver của ứng dụng báo lại nếu hỗ trợ |
| Startup time | Có trước hay sau thay đổi cấu hình? |

Đừng đối chiếu config ở **terminal A** rồi mặc định nó đại diện cho **service B**. Cùng một user account cũng có thể tạo nhiều process với environment và cwd khác nhau.

## 6. Bước tối thiểu: dựng chuỗi thời gian của một giá trị

Một phương pháp thực tế:

1. Xác định **triệu chứng cụ thể**: kết quả sai, lệnh không tìm thấy, endpoint khác, timeout khác.
2. Xác định **process quan sát triệu chứng** và phiên bản tool.
3. Chọn **một key** cần truy vết; tránh dump toàn bộ environment.
4. Liệt kê **mọi nguồn hợp lệ** mà ứng dụng thật có thể đọc.
5. Xác định **precedence** và thời điểm nạp của đúng version.
6. Kiểm nguồn từ **ít tác dụng phụ nhất** (read-only, dùng dữ liệu giả).
7. Khoanh vùng **lần gán/override cuối có hiệu lực**.
8. Sửa tại nguồn sở hữu, restart/reload đúng process nếu cần.
9. Xác minh hành vi sau sửa và lưu **provenance, không lưu secret**.

Không sửa nhiều file startup cùng lúc: cách đó làm tăng số biến và khiến bạn khó chứng minh **thay đổi nào đã giải quyết nguyên nhân**.

## 7. Không dùng “giá trị hiện tại” làm bằng chứng lịch sử

Ví dụ:

```bash
APP_MODE=alpha
export APP_MODE
APP_MODE=beta
printf '%s\n' "$APP_MODE"
```

Output chỉ cho thấy `beta` **tại thời điểm đọc**. Nó không cho biết alpha đã từng tồn tại, ai gán alpha và liệu child được tạo ở giữa hai lần gán có nhận alpha không.

Các công cụ như `printenv`, `Get-ChildItem Env:` hoặc `Get-Variable` thường cho **snapshot hiện tại**, không phải *assignment history*.

Muốn biết lịch sử, phải tái hiện **đường chạy khởi tạo**, xem source files, logs/traces an toàn hoặc instrument điểm gán (trong code bạn sở hữu). Đừng khẳng định một giá trị “chưa bao giờ được đặt” chỉ vì nó không có trong snapshot lúc này.

## 8. Linux process environment: child nhận bản sao khi được tạo

Trên Linux/POSIX, parent có thể tạo child và truyền tập biến environment. Trong Bash:

```bash
export DEMO_MODE=first
env DEMO_MODE=second sh -c 'printf "child mode=%s\n" "$DEMO_MODE"'
printf 'parent mode=%s\n' "$DEMO_MODE"
```

Kết quả dự kiến:

```text
child mode=second
parent mode=first
```

`env DEMO_MODE=second` chỉ override **môi trường cho lệnh con**; nó không thay giá trị của shell cha.

Một process con đã khởi chạy không tự nhận thay đổi về sau ở parent. Tương tự, child sửa environment của chính nó không tự cập nhật parent đã tạo ra nó. Đây là nguyên nhân **cùng tài khoản nhưng các tiến trình có giá trị khác nhau**.

## 9. Bash: biến shell và environment variable không giống nhau

Trong Bash:

```bash
DEMO_ONLY_SHELL=alpha
printf 'current shell=%s\n' "$DEMO_ONLY_SHELL"
sh -c 'printf "child=<%s>\n" "${DEMO_ONLY_SHELL-unset}"'

export DEMO_ONLY_SHELL
sh -c 'printf "exported child=<%s>\n" "${DEMO_ONLY_SHELL-unset}"'
```

Phần gán đầu tạo một **shell variable**; không có `export` thì child mới thường **không thấy nó trong environment**. Sau `export`, shell đưa biến vào environment của những external commands được tạo tiếp.

**Lưu ý:** `sh` có thể do một shell khác cung cấp, nhưng cú pháp `${VAR-unset}` thuộc parameter expansion POSIX phổ biến. Đây là demo dùng giá trị giả; không in credentials thật.

Một giá trị có thể đang tồn tại trong shell nhưng **không nằm trong môi trường của process con**. Hãy kiểm cả trạng thái **được gán hay không** và **có export hay không**.

## 10. Bash: `local`, global và shadowing trong function

Một biến trong function có thể **che khuất** giá trị bên ngoài:

```bash
#!/usr/bin/env bash
DEMO_MODE=global

show_mode() {
    local DEMO_MODE=local
    printf 'inside=%s\n' "$DEMO_MODE"
}

show_mode
printf 'outside=%s\n' "$DEMO_MODE"
```

Kết quả:

```text
inside=local
outside=global
```

Với Bash, `local` thuộc scope của function; một lời gán không dùng `local` trong function có thể chạm đến biến ở scope ngoài đang được nhìn thấy. Vì vậy **tìm trong file “DEMO_MODE=” chưa đủ**: phải xem function nào chạy, scope nào được dùng, và dòng gán được thực thi theo nhánh nào.

Trong Bash có `declare`, `readonly`, `export` và dynamic scoping của một số local variables. Khi debug lỗi khó, kiểm cả **attribute của biến**, không chỉ tên và giá trị.

## 11. Bash: phân biệt unset, chuỗi rỗng và giá trị mặc định

```bash
unset DEMO_COLOR
printf 'unset fallback=<%s>\n' "${DEMO_COLOR-default}"

DEMO_COLOR=''
printf 'empty fallback with - =<%s>\n' "${DEMO_COLOR-default}"
printf 'empty fallback with :- =<%s>\n' "${DEMO_COLOR:-default}"
```

Kết quả:

```text
unset fallback=<default>
empty fallback with - =<>
empty fallback with :- =<default>
```

`${VAR-default}` chỉ dùng default khi biến **unset**, còn `${VAR:-default}` dùng default khi biến unset **hoặc rỗng**. Điều này giải thích một cấu hình “đã gán nhưng vẫn lấy mặc định”.

Thêm khác biệt: `${VAR:=default}` có thể **gán lại biến** khi tham chiếu, còn `${VAR:-default}` chỉ tạo kết quả expansion. **Đừng đổi `:-` sang `:=` trong quá trình chẩn đoán** nếu không chủ đích thay trạng thái shell.

## 12. Lệnh gán tạm thời đứng trước executable

Trong shell POSIX/Bash, một lệnh:

```bash
DEMO_MODE=temporary sh -c 'printf "%s\n" "$DEMO_MODE"'
```

có thể đưa biến `DEMO_MODE=temporary` vào environment của **lần gọi này**, không có nghĩa file `~/.bashrc` hoặc environment bền vững đã bị sửa.

Với Bash:

```bash
export DEMO_MODE=parent
DEMO_MODE=temporary sh -c 'printf "child=%s\n" "$DEMO_MODE"'
printf 'parent=%s\n' "$DEMO_MODE"
```

đầu ra có thể là `temporary` rồi `parent`. Điều đó tạo một **nguồn override ngay tại dòng command invocation**, thường bị bỏ sót khi chỉ tìm trong các file cấu hình.

Khi trace CI/shell scripts, kiểm các dạng `VAR=value command`, `env VAR=value command`, và các wrapper đặt environment trước khi spawn.

## 13. `source` khác với chạy file như process mới

Giả sử một file thử `demo-config.sh` chỉ có:

```bash
DEMO_MODE=from_file
export DEMO_MODE
```

Trong Bash:

```bash
# Nếu file thử tồn tại và được tin cậy:
# source ./demo-config.sh
# printf '%s\n' "$DEMO_MODE"
```

`source` (hoặc dấu `.` trong shell hỗ trợ) **thực thi nội dung file trong shell hiện tại**, nên việc gán biến có thể tồn tại sau khi lệnh kết thúc.

Ngược lại:

```bash
# Nếu file là script thực thi:
# bash ./demo-config.sh
```

tạo một shell child; việc gán trong child **không quay ngược về shell cha**. Nếu script con cần truyền kết quả cho parent, hãy dùng **stdout có cấu trúc, file hoặc IPC**, không kỳ vọng environment của parent bị sửa.

**Cảnh báo:** `source` thực thi **code**, không chỉ đọc cặp `KEY=VALUE`. Không source file không tin cậy hay file do input người dùng điều khiển để lấy cấu hình.

## 14. Bash startup: login, interactive và non-interactive

Những file có thể được đọc khác nhau tùy **chế độ khởi động Bash**:

| Ngữ cảnh thông dụng | Nguồn cấu hình thường liên quan |
| --- | --- |
| Bash login shell | `/etc/profile` và file profile user phù hợp |
| Bash interactive non-login | `~/.bashrc` và các file mà nó chủ động source |
| Bash non-interactive thường | Không tự đọc `~/.bashrc`; có thể dùng `BASH_ENV` theo quy tắc Bash |
| Bash được gọi tên `sh` | Cơ chế khởi động tương thích `sh` có khác biệt |

Với login shell, Bash thường tìm **file đầu tiên tồn tại và đọc được** trong chuỗi `~/.bash_profile`, `~/.bash_login`, `~/.profile`, không có nghĩa tự đọc **tất cả ba file**.

Nhiều máy có `~/.bash_profile` tự source `~/.bashrc`; đó là **quy ước cấu hình của máy**, không phải mọi Bash login shell bắt buộc làm vậy.

Đừng sửa file profile tùy ý khi chưa biết **lệnh gây lỗi được tạo từ shell ở chế độ nào**.

## 15. Xác định kiểu Bash đang chạy thay vì đoán theo terminal

Trong Bash:

```bash
case $- in
    *i*) printf '%s\n' 'interactive=yes' ;;
    *)   printf '%s\n' 'interactive=no' ;;
esac

if shopt -q login_shell; then
    printf '%s\n' 'login=yes'
else
    printf '%s\n' 'login=no'
fi
```

`$-` chứa các option flags của shell; `i` cho biết interactive mode. `shopt -q login_shell` là kiểm tra **Bash-specific**.

Một terminal mới không tự đồng nghĩa login shell; `ssh host command` không nhất thiết là interactive shell; `bash -c` là một chế độ khác với `bash -l` hoặc `bash -i`. Nếu script CI chạy non-interactive, việc đổi `~/.bashrc` có thể **không tác động** như kỳ vọng.

**Quy tắc truy vết:** ghi rõ lệnh launcher đã thực sự gọi (ví dụ `bash -lc`, `bash -c`, SSH command) rồi xác nhận startup files tương ứng.

## 16. Không phải chỉ có Bash: Zsh và các shell khác có startup riêng

Trên macOS, shell tương tác có thể là **Zsh**; trên các hệ Unix khác có thể là dash, fish hoặc một shell khác. Quy tắc startup **không được chuyển nguyên từ Bash**.

Ví dụ Zsh thường liên quan:

| Tệp Zsh | Ngữ cảnh chính (có ngoại lệ/cấu hình) |
| --- | --- |
| `~/.zshenv` | Hầu hết lời khởi chạy Zsh |
| `~/.zprofile` | Login shell |
| `~/.zshrc` | Interactive shell |
| `~/.zlogin` | Sau các bước login startup khác |

File hệ thống tương ứng và `ZDOTDIR` có thể thay nơi Zsh tìm user startup files. **Không đưa logic có output hoặc side effects vào `~/.zshenv` bừa bãi**, vì nó có thể được đọc trong nhiều trường hợp non-interactive.

Để điều tra, trước hết xem executable shell đang dùng, mode khởi động và file thực sự được nạp. Đừng sửa `~/.bashrc` khi command đang chạy trong Zsh rồi kết luận “cấu hình không có hiệu lực”.

## 17. Tìm những lần gán có thể xảy ra mà không lộ secret

Đối với một key không nhạy cảm như `DEMO_MODE`, một bước **chỉ đọc** có thể tìm trong **các file khởi động bạn biết và có quyền đọc**:

```bash
# Chỉ trên những file chính xác, không quét toàn bộ home/system.
grep -n 'DEMO_MODE' "$HOME/.profile" "$HOME/.bashrc" 2>/dev/null
```

**Giới hạn:** hai file có thể không tồn tại; output sẽ in cả dòng gán, có thể chứa secret nếu dùng key nhạy cảm. Trong production, tốt hơn kiểm **tên file và số dòng** bằng công cụ hoặc editor an toàn, và không paste nội dung nhạy cảm ra terminal được ghi log.

Các vị trí khả dĩ khác: `/etc/profile`, `/etc/profile.d/*`, `~/.bash_profile`, files được `source`, script launcher, IDE configs, CI variables. Không quét cả `/etc`, home và repository một cách vô giới hạn chỉ để tìm một key.

Một match trong file là **ứng viên nguồn**, chưa chứng minh file ấy đã chạy hoặc câu gán nằm trong nhánh được thực thi.

## 18. Tìm source chain: file khởi động có thể gọi file khác

Ví dụ cấu hình:

```bash
# ~/.bash_profile — ví dụ có thể xảy ra:
if [ -f "$HOME/.bashrc" ]; then
    . "$HOME/.bashrc"
fi
```

và `~/.bashrc` lại có:

```bash
# Ví dụ, không khuyến nghị source file chưa tin cậy:
if [ -r "$HOME/.config/shell/project-env.sh" ]; then
    . "$HOME/.config/shell/project-env.sh"
fi
```

Trong trường hợp này, **nguồn gốc thực của DEMO_MODE** có thể nằm ở file thứ ba, dù chỉ nhìn profile đầu tiên chưa thấy dòng gán.

Để chẩn đoán, mô tả **đường nạp**:

```text
login Bash
  -> ~/.bash_profile
      -> ~/.bashrc
          -> ~/.config/shell/project-env.sh
              -> DEMO_MODE=...
```

Quy tắc quan trọng là **thứ tự thực thi**, không chỉ số lượng file chứa cùng key. Một file nằm sau trong đường chạy có thể ghi đè; một file chưa được source thì không có tác động.

## 19. Bash `BASH_ENV` có thể thay môi trường của script non-interactive

Bash non-interactive có thể đọc file do `BASH_ENV` chỉ định theo quy tắc của Bash. Ví dụ một shell được launcher cấp `BASH_ENV=/trusted/path/ci-env.sh` có thể nhận các gán bổ sung, dù `~/.bashrc` không được đọc.

**Để điều tra an toàn**:

```bash
if [[ ${BASH_ENV+x} == x ]]; then
    printf '%s\n' 'BASH_ENV is set'
else
    printf '%s\n' 'BASH_ENV is unset'
fi
```

`${BASH_ENV+x}` giúp kiểm biến đã được gán hay chưa mà không in giá trị, kể cả khi giá trị là chuỗi rỗng. `[[ ... ]]` là **Bash syntax**, không phải POSIX `sh`. Với một số phiên Bash mới còn có `[[ -v BASH_ENV ]]`. Không in raw giá trị của `BASH_ENV` nếu path nội bộ được xem là nhạy cảm.

**Bảo mật:** `BASH_ENV` có thể khiến Bash chạy code khi khởi động. Không cho phép input không tin cậy chỉ định file `BASH_ENV` cho process privileged.

## 20. Sử dụng log chèn có mục đích thay vì bật xtrace toàn cục

Khi bạn **sở hữu source script** và cần tìm vị trí gán cuối, có thể bổ sung log trạng thái **tên nguồn** ngay sau điểm gán:

```bash
#!/usr/bin/env bash
DEMO_MODE=from_default
printf 'source=default set=yes\n' >&2

if [[ -v APP_CONFIG_MODE ]]; then
    DEMO_MODE=$APP_CONFIG_MODE
    printf 'source=APP_CONFIG_MODE set=yes\n' >&2
fi
```

Trong ví dụ, chỉ ghi **source**, không ghi giá trị có thể nhạy cảm. Với điều tra thật, log cần giúp xác định **nhánh thực thi, PID/trace ID, key và bước precedence**; dùng data giả khi thử.

`set -x`/`bash -x` có thể in **command sau expansion**, làm lộ passwords, token hoặc tên file nhạy cảm. Vì vậy không bật tracing toàn cục trên production/CI để tìm nguồn secret; chỉ instrument những điểm an toàn, hoặc dùng môi trường thử với dummy config.

## 21. `PATH` là ví dụ cấu hình dễ bị nhiều lớp thay

`PATH` có thể được:

- Hệ đăng nhập/shell thiết lập.
- File profile của hệ thống nối thêm.
- User startup file ghi đè.
- Virtual environment, SDK manager hoặc IDE terminal thêm thư mục trước.
- Wrapper của CI rút gọn/đổi.
- Lệnh dạng `PATH=/tmp/tool/bin command` đặt riêng cho child.

Vì `PATH` ảnh hưởng **chương trình được chạy**, chẩn đoán cần kiểm cả **giá trị và kết quả tra cứu**.

Trong Bash, kiểm lệnh thử:

```bash
type -a python3
command -v python3
```

Trong PowerShell:

```powershell
Get-Command python -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source
```

Đừng in cả `PATH` vào log công khai nếu path chứa dữ liệu nội bộ. Nếu cần so sánh, ghi **số lượng entry, vị trí tương đối của các thư mục đã cho phép** hoặc checksum HMAC theo chính sách, không tự coi hash path là dữ liệu công khai.

## 22. `PATH` thay đổi và shell command hash/cache

Một số shell, trong đó có Bash, có cơ chế nhớ đường dẫn executable đã tìm. Trong Bash:

```bash
hash
type -a python3
```

`hash` (không có argument) có thể liệt kê những lệnh đã được cache. `hash -r` xóa bảng nhớ tra cứu trong shell hiện tại, nhưng **là thay đổi trạng thái shell**, chỉ dùng khi chủ đích thử/khắc phục sau khi đã xác định nguyên nhân.

Ngoài cache của shell, một ứng dụng hoặc IDE có thể **giữ executable path từ lúc khởi động**. Đổi `PATH` sau đó không tự cập nhật mapping trong những process đã tồn tại.

Không kết luận có PATH hijack chỉ vì `type -a` cho nhiều kết quả. Cần biết **tool nào thực sự được chọn tại thời điểm job chạy**, và quyền sửa từng thư mục trong chuỗi lookup.

## 23. Kiểm nơi ứng dụng đọc file cấu hình dựa trên CWD

Nhiều tool đọc `.env`, `config.yaml` hoặc `settings.json` từ **working directory** hoặc tìm ngược lên các parent directories.

Trong Bash:

```bash
pwd -P
printf 'PWD variable set: %s\n' "${PWD+yes}"
```

Trong PowerShell:

```powershell
(Get-Location).ProviderPath
```

**Chú ý:** biến `PWD` có thể không đồng nghĩa một kiểm chứng filesystem sau khi thư mục hoặc symlink bị thay; `pwd -P` cung cấp đường dẫn thực theo ngữ nghĩa shell, nhưng không tự chứng minh một config được load.

Một file `./config.json` trong terminal A và `./config.json` trong IDE B có thể là **hai file khác nhau**, dù cùng tên. Hãy xác định absolute path mà ứng dụng thực sự mở, không chỉ tên file trong command.

## 24. Dùng config-provenance API của chính ứng dụng khi có

Nếu tool cung cấp lệnh giải thích nguồn cấu hình, hãy ưu tiên nó. Ví dụ Git:

```bash
# Chỉ hỏi một key không nhạy cảm; có thể không được đặt.
git config --show-origin --show-scope --get core.autocrlf
```

Kết quả có thể chỉ ra **scope** và file/source Git dùng cho key này. Khi nhiều giá trị tồn tại, `--get-all` hoặc những option phù hợp giúp thấy các giá trị ứng viên; không phải mọi option của `git config` được hỗ trợ ở mọi version cũ.

**Không chạy `git config --list --show-origin` lên log công khai** nếu repository/user config có credentials hoặc thông tin nội bộ. Git còn có environment và command-line overrides; một dòng file source không tự chứng minh toàn bộ quyết định trong mọi invocation.

Nguyên tắc tổng quát: công cụ có `explain`, `config get --origin`, `show effective config` hoặc debug mode có lọc sẽ giúp tốt hơn grep hàng trăm files. Nhưng chỉ dùng **lệnh và option được tài liệu phiên bản đó hỗ trợ**.

## 25. PowerShell: environment khác với PowerShell variables

Trong PowerShell:

```powershell
$DemoMode = 'powershell-variable'
$env:DEMO_MODE = 'process-environment'

Write-Output ("PS variable: {0}" -f $DemoMode)
Write-Output ("Environment: {0}" -f $env:DEMO_MODE)
```

`$DemoMode` là biến PowerShell theo rules của scope PowerShell; `$env:DEMO_MODE` là environment entry của **PowerShell process**, có thể truyền cho native child.

Đừng nghĩ `$DemoMode='x'` tự tạo environment key `DEMO_MODE`. Ngược lại, một biến environment không tự có PowerShell variable cùng tên.

Khi chẩn đoán **một native CLI**, ưu tiên kiểm môi trường mà native process thực sự nhận; khi chẩn đoán **PowerShell function/script**, còn phải xem PowerShell variable scopes, parameters và preference variables.

## 26. PowerShell scope: local, script, global và private

PowerShell có scope system; một biến có thể mang tên giống nhau ở nhiều scope:

```powershell
$script:DemoMode = 'script-level'

function Show-DemoMode {
    $local:DemoMode = 'function-local'
    Write-Output ("inside={0}" -f $DemoMode)
}

Show-DemoMode
Write-Output ("outside={0}" -f $script:DemoMode)
```

Đây là **ví dụ scope trong file script thử**, không khuyến nghị tạo `$global:DemoMode` ở một session dùng chung chỉ để debug.

Các tên như `$script:Name`, `$global:Name`, `$local:Name` và `$private:Name` có semantics riêng. Một function có thể tìm giá trị ở parent scope hoặc có một local variable che khuất.

Với key không nhạy cảm:

```powershell
Get-Variable -Name DemoMode -ErrorAction SilentlyContinue |
    Select-Object Name, Visibility
```

**Lưu ý:** đối tượng `PSVariable` không có thuộc tính `Scope` đại diện trực tiếp cho nơi khai báo. Trong điều tra thực tế, dùng `Get-Variable -Scope Local/Script/Global` **tường minh** để biết scope đang truy vấn; đừng tin một view chung có thể chứng minh scope gốc.

## 27. PowerShell: truy vết biến theo scope với lệnh chỉ đọc

Ví dụ cho biến giả trong script thử:

```powershell
Get-Variable -Name DemoMode -Scope Local  -ErrorAction SilentlyContinue
Get-Variable -Name DemoMode -Scope Script -ErrorAction SilentlyContinue
Get-Variable -Name DemoMode -Scope Global -ErrorAction SilentlyContinue
```

Trong session PowerShell hiện tại, kết quả có thể thay theo **scope mà lệnh được gọi**. Khi gọi từ function, `Local` là function scope; từ top-level của file script, `Script` có nghĩa riêng.

**Không log trường `Value` của biến nhạy cảm**. Với chẩn đoán secret, chỉ báo `present=true` và scope đã kiểm, hoặc dùng API đọc thuộc tính không chứa value.

PowerShell modules có **module session state** của riêng chúng; một biến trong module không nhất thiết truy cập được bằng đúng một truy vấn scope từ caller. Khi lỗi phát sinh trong module, cần kiểm module implementation và tham số của exported command, không chỉ global variables.

## 28. PowerShell profiles có nhiều đường dẫn và phạm vi áp dụng

PowerShell hỗ trợ các profile cho những combination của **All Users/Current User** và **All Hosts/Current Host**. Trong PowerShell:

```powershell
$PROFILE | Format-List *

$PROFILE.CurrentUserAllHosts
$PROFILE.CurrentUserCurrentHost
$PROFILE.AllUsersAllHosts
$PROFILE.AllUsersCurrentHost
```

Không phải mọi phiên đều có profile file; các paths thay đổi theo Windows PowerShell vs PowerShell 7+, host và hệ điều hành.

Quan trọng: `pwsh -NoProfile` hoặc `powershell.exe -NoProfile` có thể **bỏ qua profile loading**, nên giá trị đặt trong profile không có mặt. Một integrated terminal của IDE có thể dùng host/profile khác với PowerShell console.

**Đừng source mọi profile chỉ để “cho biến xuất hiện”**: profile có thể chạy code, thay `PATH` hoặc có side effects. Phải tìm **host, edition và mode launch** đang chịu trách nhiệm.

## 29. PowerShell: gán biến cho một child không đổi process cha

Một ví dụ an toàn dùng PowerShell mới (khi `pwsh` có sẵn):

```powershell
$env:DEMO_MODE = 'parent'

# Chỉ minh họa cho child khởi chạy mới:
# & 'C:\Program Files\PowerShell\7\pwsh.exe' -NoProfile -Command '$env:DEMO_MODE'

Write-Output ("parent={0}" -f $env:DEMO_MODE)
```

Với environment child, cơ chế kế thừa diễn ra **khi tạo process**. Child mới có thể đọc snapshot, nhưng khi parent thay đổi biến về sau, child đang sống không tự đồng bộ.

Để chỉ truyền một tập environment trong chương trình .NET, có thể dùng `System.Diagnostics.ProcessStartInfo.Environment` ở runtime hỗ trợ. **Không đặt secret vào command string PowerShell `-Command`** chỉ để truyền qua child; chọn biến/IPC/secret channel có policy rõ.

Nếu cần thay environment **chỉ trong một khối tác vụ của session hiện tại**, lưu giá trị trước và khôi phục trong `try/finally`, đặc biệt khi có thể có command lỗi/timeout. Tránh đổi `PATH` hoặc biến dùng chung trong môi trường nhiều task đồng thời mà không có isolation.

## 30. Windows: Process, User và Machine environment là ba nguồn khác nhau

Windows có các target environment được API .NET expose:

| Target | Ý nghĩa |
| --- | --- |
| `Process` | Giá trị hiện diện trong process hiện tại |
| `User` | Cấu hình environment bền vững của user theo cơ chế Windows |
| `Machine` | Cấu hình environment mức máy theo cơ chế Windows |

Trong PowerShell Windows:

```powershell
$key = 'DEMO_MODE'
foreach ($scope in @('Process','User','Machine')) {
    $value = [Environment]::GetEnvironmentVariable($key, $scope)
    [pscustomobject]@{
        Scope = $scope
        Present = $null -ne $value
    }
}
```

Chỉ in **sự hiện diện**; không log raw value. Đoạn này không sửa registry hoặc biến máy.

**Process không phải một live view tự động hợp nhất User/Machine** mỗi lần đọc. Environment process được tạo khi launcher khởi chạy nó và có thể đã bị parent, script hoặc ứng dụng thay đổi.

Khi User và Machine cùng khai báo một key, cần xét cách Windows/launcher **khởi tạo environment block** theo phiên bản/ngữ cảnh, không tự suy đoán “User luôn thắng Machine” với mọi biến (đặc biệt `Path` có cơ chế ghép).

## 31. Windows Settings thay đổi nhưng terminal cũ vẫn dùng giá trị cũ

**Tình huống:** quản trị viên thay User/Machine environment thông qua Settings hoặc công cụ quản lý, nhưng một IDE đã mở trước đó không đổi `PATH`.

Nguyên nhân phổ biến: IDE/terminal đã có **environment block riêng** từ lúc khởi động. Một process mới do IDE tạo có thể **kế thừa environment của IDE cũ**, không tự đọc lại mọi cấu hình user/machine.

**Hướng kiểm:**

1. Đọc `Process` environment trong terminal của IDE.
2. Đọc `User/Machine` target chỉ để xác nhận config bền vững.
3. So sánh **sự hiện diện/đường dẫn của một entry đã được phép**, không dump secrets.
4. Khởi động một process/shell mới từ launcher thích hợp, nếu cần.
5. Chỉ restart IDE theo yêu cầu khi đã lưu công việc; không dùng restart hệ thống như bước đầu mặc định.

Đổi biến thông qua một API trong session A **không bảo đảm** ứng dụng B đang chạy nhận sự thay đổi ngay lập tức.

## 32. CMD: `set` là environment hiện tại, không phải persistence

Trong CMD:

```bat
set "DEMO_MODE=cmd-session"
echo DEMO_MODE was set
```

`set "NAME=value"` sửa environment của **phiên CMD đang chạy**, không tự sửa biến User/Machine bền vững.

`setlocal` tạo phạm vi thay đổi environment trong batch:

```bat
@echo off
set "DEMO_MODE=outside"
setlocal
set "DEMO_MODE=inside"
echo Value is configured inside local scope
endlocal
echo Value is configured after local scope
```

Với môi trường thử không chứa secrets, có thể in chính xác biến để quan sát `outside` vs `inside`. Nhưng trong logs production, tốt hơn chỉ ghi **scope/source** thay vì in raw value.

Đừng nhầm `setx` với `set`: `setx` thay đổi biến bền vững cho **các process tạo sau**, không sửa environment của CMD đang chạy; nó còn có thể có những giới hạn/đặc điểm khi xử lý chuỗi và không nên dùng để ghi đè `PATH` chỉ để thử.

## 33. Đọc config file không chứng minh app đang sử dụng file đó

Giả sử trong một project có:

```text
./config.json
./.env
~/.config/myapp/config.json
/etc/myapp/config.json
```

Bạn mở `./config.json` thấy `mode=testing` nhưng app vẫn chạy production. Có thể:

- App chạy với **CWD khác** nên `./config.json` là file khác.
- CLI flag `--config` đã chỉ định file khác.
- App nạp user/system config theo thứ tự khác.
- File `.env` thực tế **không được tool tự load** (không phải shell hoặc OS nào cũng tự nạp `.env`).
- Config đã được nạp từ trước và **cache trong bộ nhớ**.
- Có một runtime/remote config override sau startup.

Nếu tool có `--show-config-source`, `--print-effective-config` hoặc tùy chọn tương đương, dùng theo **tài liệu thật** và tránh để secrets bị in. Nếu không có, instrument **đường dẫn file đã mở, thời điểm load, field nguồn** trong code mình sở hữu.

Không dùng lệnh `cat` trên config thật chứa credentials rồi dán toàn bộ output vào ticket công khai.

## 34. `.env` là định dạng/quy ước của tool, không phải tính năng tự động của OS

Một file:

```dotenv
DEMO_MODE=testing
DEMO_REGION=lab
```

không tự tác động vào mọi process chỉ vì nó có tên `.env`. Cần có **launcher, shell script, thư viện dotenv hoặc framework** thực sự đọc nó.

Ngoài ra, parser của từng thư viện có thể khác nhau về:

- Quoting, escaping, comment và newline.
- Expansion dạng `$VAR` hoặc `${VAR}`.
- Ghi đè một environment key đã có hay không.
- Việc file trùng tên ở nhiều thư mục được chọn ra sao.
- Quy tắc empty/unset và encoding.

**Không `source .env` một cách vô điều kiện**: shell sẽ chạy nội dung file như code. Khi file không được tin cậy hoặc chứa format khác shell, điều này vừa sai ngữ nghĩa vừa có rủi ro bảo mật.

Một thư viện dotenv có `override=False` có thể giữ environment hiện có; một thư viện khác hoặc cờ override khác có thể thay giá trị. Hãy đọc contract **phiên bản thư viện** đang dùng và ghi rõ quyết định.

## 35. Python: ví dụ resolver ghi nhận nguồn theo từng override

Một mẫu nhỏ minh họa **precedence được ứng dụng chủ động định nghĩa**: default → config dictionary → environment → CLI. Nó không tự đọc file hệ thống:

```python
import argparse
import os

DEFAULT = "production"
allowed = {"production", "staging", "testing"}

parser = argparse.ArgumentParser()
parser.add_argument("--mode", choices=sorted(allowed), default=None)
args = parser.parse_args()

config = {"mode": "staging"}  # Dữ liệu giả đã qua validation.
mode, source = DEFAULT, "default"

if "mode" in config:
    candidate = config["mode"]
    if candidate not in allowed:
        raise ValueError("Invalid mode in config")
    mode, source = candidate, "config_dictionary"

if "DEMO_MODE" in os.environ:
    candidate = os.environ["DEMO_MODE"]
    if candidate not in allowed:
        raise ValueError("Invalid DEMO_MODE in environment")
    mode, source = candidate, "environment"

if args.mode is not None:
    mode, source = args.mode, "command_line"

print({"effective_mode": mode, "source": source})
```

Đây là **một thiết kế precedence minh họa**, không phải thứ tự của mọi Python app. Nếu chạy `DEMO_MODE=testing python demo.py --mode staging` trong môi trường hỗ trợ cú pháp shell tương ứng, CLI thắng vì code đặt nhánh CLI cuối.

Chỉ log `source` với key nhạy cảm; `effective_mode` ở ví dụ thuộc enum giả an toàn, nhưng với token/password thì **không in giá trị hiệu lực**.

## 36. Kiểm type conversion và fallback trước khi kết luận nguồn sai

Tình huống:

```dotenv
RETRY_COUNT=0
DEBUG=false
```

Environment variables là **strings**; nếu ứng dụng dùng:

```python
# Ví dụ sai:
# debug = bool(os.environ.get("DEBUG"))
```

thì `bool("false")` là `True`. Triệu chứng giống bị override, nhưng vấn đề thật là **parser giá trị**.

Một parser rõ:

```python
raw = os.environ.get("DEBUG", "false").strip().lower()
if raw not in {"true", "false"}:
    raise ValueError("DEBUG must be true or false")
debug = raw == "true"
```

Với số nguyên, kiểm số âm, giới hạn và lỗi parse. Với đường dẫn, kiểm OS path semantics. Một ứng dụng có thể âm thầm rơi về default khi config invalid; khi đó cần log **mã lỗi validation + source**, không in raw secret hoặc input nhạy cảm.

## 37. systemd service: unit và service manager là nguồn cấu hình riêng

Trên Linux có `systemd`, service process có thể nhận environment từ:

- `Environment=` trong unit.
- `EnvironmentFile=` theo contract của systemd.
- Các cơ chế manager/default environment được hỗ trợ.
- Drop-in overrides.
- Wrapper hoặc chính executable khi khởi chạy.

**Không giả định environment của terminal tương tác được truyền vào system service.** Một service có thể chạy dưới user khác, CWD khác và không nạp `~/.bashrc`.

Các truy vấn read-only phổ biến trên hệ do bạn quản lý:

```bash
# Chỉ khi được phép đọc unit và biết đúng tên service:
# systemctl cat myapp.service
# systemctl show myapp.service -p User -p WorkingDirectory
```

**Cẩn thận:** `systemctl cat` hoặc `systemctl show ... -p Environment` có thể in secrets nếu đơn vị cấu hình chứa credentials. Chỉ chọn những properties an toàn cho logs và không sao chép raw unit chứa bí mật sang kênh rộng quyền.

Sau khi sửa unit/drop-in, service có thể cần manager reload và restart để nhận thay đổi theo hướng dẫn vận hành; **đó là tác vụ có thể gián đoạn dịch vụ**, không thực hiện như bước chẩn đoán đầu tiên trên production.

## 38. `cron`: một job không phải phiên terminal đang mở

Một cron job chạy với môi trường được scheduler cung cấp; nó **không mặc nhiên nạp startup files của Bash tương tác**.

Ví dụ crontab minh họa:

```text
SHELL=/bin/sh
PATH=/usr/bin:/bin
0 2 * * * /opt/approved/bin/job
```

`PATH`, `SHELL`, CWD, timezone và environment của cron có thể khác terminal. Crontab có thể định nghĩa biến riêng hoặc lệnh có assignment trong phần chạy.

Khi điều tra, kiểm **crontab thực sự sở hữu job**, user, scheduler, executable path, biến môi trường được cấp và logs an toàn. Tránh sửa crontab nhiều lần khi chưa tái hiện được lỗi trong một environment tối thiểu.

Đối với script quan trọng, đặt đường dẫn executable/cấu hình tường minh và không phụ thuộc `~/.bashrc` của user.

## 39. SSH: remote command và interactive login có thể khác

Một SSH session tương tác và một lời gọi:

```bash
# Chỉ minh họa cú pháp, không kết nối host chưa được phép:
# ssh approved-host 'command -v python3'
```

có thể tạo những shell contexts khác nhau. `ssh host command` thường là non-interactive remote command và có quy tắc xử lý command string riêng; không nhất thiết đọc đúng startup files như login terminal bạn mở bằng SSH.

**Ranh giới quan trọng:**

- Shell **local** có thể parse/expand trước khi gửi command string.
- SSH server chọn account/shell/remote execution context.
- Shell **remote** có thể parse command string thêm lần nữa.
- Environment forwarding (ví dụ `SendEnv`/`AcceptEnv`) phụ thuộc cả client và server policy.

Không ghép raw input vào SSH remote command string. Khi cần tham số hóa, dùng giao thức có argument/transfer riêng hoặc script remote được quản lý, và kiểm quoting ở cả hai phía.

## 40. `sudo`, `su` và chuyển identity có thể reset environment

Một lệnh chạy qua `sudo` hoặc `su` có thể có environment khác parent:

```bash
# Chỉ minh họa; không chạy quyền cao chỉ để debug:
# sudo /opt/approved/bin/tool
# sudo -i
# su - username
```

`sudo` có những chính sách như `env_reset`, `secure_path` hoặc allowlist environment tùy cấu hình. `su -` tạo login environment khác `su` thường.

Vì vậy nếu `PATH` hoặc một biến mất khi chạy `sudo`, không sửa `~/.bashrc` của user hiện tại ngay: phải tìm **policy của lệnh chuyển identity**, user đích và profile được nạp.

**Bảo mật:** không khuyến nghị `sudo -E` hoặc cho phép truyền toàn bộ environment như giải pháp mặc định. Giữ lại PATH/plugin/loader variables chưa tin cậy trong process đặc quyền có thể tạo rủi ro nghiêm trọng. Chỉ cấp những biến thực sự cần theo policy.

## 41. IDE: integrated terminal và nút Run có thể có nguồn khác nhau

Trong một IDE, ít nhất hai workflow có thể được chạy:

```text
IDE process
    +-- Integrated terminal -> interactive shell -> manual command
    +-- Run/Debug launcher -> native process hoặc debug adapter -> application
```

Integrated terminal có thể nạp `~/.bashrc` hoặc PowerShell profile; Run configuration có thể truyền environment trực tiếp cho process mà **không đi qua shell tương tác**. IDE còn có các project settings như executable path, virtual environment, working directory, runtime arguments và file `.env` riêng.

**Tình huống:** terminal của IDE chạy `python3 -V` đúng nhưng nút Run dùng interpreter khác. Cần kiểm:

1. Executable path do Run configuration chọn.
2. CWD của debuggee.
3. Environment variables trong Run configuration.
4. Interpreter/SDK/venv của project.
5. Thời điểm IDE được mở so với lúc thay User/Machine environment.
6. Terminal profile so với Run/Debug launcher.

Đừng chỉnh `PATH` toàn máy khi lỗi chỉ nằm trong Run configuration của một project.

## 42. CI: repository variables, secrets và per-step overrides

Một runner CI có thể ghép cấu hình từ:

- Organization/project/repository variables.
- Job/workflow-level variables.
- Step-level environment.
- Secret store và credential injection.
- Config file trong repository.
- Container image hoặc runner default environment.
- CLI flags do script gọi tool.

**Thứ tự override phụ thuộc hệ CI, runner và cách job được viết.** Một biến ở step có thể ghi đè job-level, nhưng có các tên dự trữ hoặc biến bảo vệ được xử lý riêng. Không lấy quy tắc một nhà cung cấp rồi suy ra tương đương ở CI khác.

Khi điều tra, so sánh **scope và nguồn đã cấu hình trong CI UI/yaml được phép đọc**, không in tất cả variables vào build log. Nếu một key là secret, kiểm xem step **có được cấp key hay không**, không in raw value.

Với workflow từ pull request không tin cậy, càng cần giữ **secret scope và quyền runner** tối thiểu; không thêm một job debug in environment để “xem mọi thứ”.

## 43. Docker/container: image ENV, runtime ENV và app config

Một container có thể nhận cấu hình từ Dockerfile `ENV`, flags/runtime settings như `-e` hoặc `--env-file`, Compose service environment, orchestration layer, và app config.

```text
Docker image defaults (ENV)
       + runtime/Compose/Kubernetes environment injection
       + entrypoint/wrapper shell assignments
       + application config + command-line flags
       -> effective value according to the app
```

Điểm cần kiểm:

- Container image/tag/digest nào đang chạy?
- Environment được inject **khi container tạo** hay ứng dụng lấy remote config động?
- Entrypoint script có thay biến hoặc `PATH`?
- Có nhiều containers/pods có phiên bản cấu hình khác nhau không?
- Cấu hình đang nằm ở image, service definition hay secret manager?

Đừng cho rằng sửa `Dockerfile ENV` sẽ thay biến trong **container đã chạy**; cần build/deploy theo quy trình. Cũng đừng giả định mọi orchestration layer có cùng precedence, vì app vẫn có thể ghi đè bằng CLI.

**Bảo mật:** lệnh inspection như `docker inspect` có thể hiển thị environment chứa secrets. Không paste raw output vào ticket, chat hoặc logs công khai.

## 44. WSL: Windows environment không tự đồng nhất với Linux environment

Trên Windows có thể đặt `DEMO_MODE=windows`; trong Bash của distro WSL có `DEMO_MODE=linux`. Đây là **hai process contexts** và hai bộ startup/config.

WSL có cơ chế như `WSLENV` để truyền một số biến có chủ đích qua ranh giới Windows–Linux, cùng quy tắc chuyển đổi path theo flags. Nhưng:

- Không phải mọi Windows user/machine variable tự truyền qua mọi WSL process.
- Đổi environment trong PowerShell hiện tại không cập nhật Bash process đã chạy.
- Bash startup files của WSL không phải PowerShell profiles.
- `PATH` Linux có thể chứa thư mục Windows đã chuyển đổi nếu cấu hình interop cho phép.
- IDE Run trong Windows và shell WSL có thể chọn hai interpreter khác nhau.

Để kiểm, dùng **một biến giả** theo chiều Windows → WSL hoặc WSL → Windows qua cơ chế được tài liệu WSL hỗ trợ. Không dùng API token thật để thử forwarding.

**Đừng sửa `/etc/wsl.conf` hay `.wslconfig` bừa bãi**; các thay đổi đó có thể ảnh hưởng toàn distro/instance và cần restart để nhận.

## 45. Cấu hình từ network: thay file local có thể chưa đủ

Nhiều ứng dụng đọc cấu hình từ API, service discovery, feature-flag service hoặc secret manager. Một key có thể:

```text
local default -> env -> remote config -> in-memory cache
```

và cache có TTL, watch channel hoặc manual refresh. Nếu người vận hành đã sửa remote value, **tất cả replicas không nhất thiết cập nhật cùng lúc**.

Truy vết:

1. Endpoint/service và account được phép truy vấn.
2. Key/namespace/environment/version (metadata không nhạy cảm).
3. Last fetch/refresh timestamp.
4. Cache TTL hoặc event kích hoạt reload.
5. Replica/process nào đang sử dụng snapshot nào.
6. Fallback nếu network lỗi.

Không làm lộ nội dung secret khi đo source. Nếu giá trị bị quản lý bởi cơ chế rollout, còn phải kiểm **user cohort/region/feature-flag targeting** trước khi kết luận một process ghi đè sai.

## 46. Một giá trị có thể thay do logic trong ứng dụng, không chỉ startup

Ví dụ ứng dụng dùng:

```text
if request.is_admin:
    timeout = 60
else:
    timeout = 10
```

Không file nào gán `TIMEOUT` trong environment, nhưng **effective timeout** vẫn thay theo request. Đây là **runtime override**.

Các nguồn khác:

- API setter được gọi sau startup.
- Feature flag quyết định theo tenant/user.
- Retry policy sửa timeout khi còn ngân sách.
- Per-request options tạm thời.
- Một thư viện/SDK đọc environment rồi chuyển thành object config tại import time.
- Live reload thay config object sau khi file đổi.

Khi so sánh, phải ghi **request/job ID, thời điểm, config version và process instance**. Đừng chỉ tìm `TIMEOUT=` trong file shell rồi bỏ qua logic đã được compile.

## 47. Ghi provenance an toàn: ưu tiên nguồn và mã trạng thái

Một sự kiện chẩn đoán có cấu trúc:

```json
{
  "event": "config_resolved",
  "key": "APP_MODE",
  "source": "command_line",
  "scope": "process_startup",
  "config_version": "demo-v3",
  "value_logged": false,
  "fallback_used": false
}
```

Các trường như **source, scope, has_value, accepted, fallback_used và config_version** thường đủ điều tra mà không ghi raw secret.

Với key nhạy cảm, không nên log `hash(value)` trực tiếp rồi cho rằng đã ẩn danh: các giá trị đoán được có thể bị tấn công dictionary, và một digest ổn định có thể thành identifier theo dõi. Nếu cần so sánh bí mật có đổi hay không, dùng **giải pháp được đội bảo mật phê duyệt** với HMAC/rotation, scope và retention rõ.

Khi app không có cơ chế provenance, hãy thiết kế **hàm resolver duy nhất** để tránh mỗi module đọc config theo quy tắc riêng và làm mất dấu nguồn.

## 48. Ma trận “ở đâu có giá trị này?” theo lớp

| Lớp cần kiểm | Phép quan sát phù hợp | Không kết luận vội |
| --- | --- | --- |
| Shell hiện tại | Biến shell/export, scope, startup mode | Child đã có cùng snapshot |
| Environment child | API/process instrumentation của child | App chắc chắn dùng key đó |
| PowerShell variables | `Get-Variable -Scope` | Native command đọc PS variable |
| Windows User/Machine | `GetEnvironmentVariable` theo target | Terminal đang sống đã nhận thay đổi |
| App config files | File path đã thực sự được load | File tồn tại là file hiệu lực |
| CLI flags | Argument vector nhận được | Flag luôn thắng mọi source |
| systemd/cron/SSH | Unit/job/server launcher context | Tương đương interactive session |
| IDE/CI | Run config, step scope, runner image | Tương đương terminal cá nhân |
| Docker/WSL | Image/runtime/distro/interop config | Host và container/distro đồng bộ |
| Remote config | Version, fetch/cache metadata | Mọi replica đã refresh |

Đây là **bản đồ điều tra**, không phải danh sách file bắt buộc phải đọc. Đi từ process bị lỗi đến những nguồn **có khả năng được nạp**; như vậy nhanh hơn việc quét toàn hệ thống.

## 49. Case study: `PATH` đúng trong terminal nhưng sai ở cron

**Triệu chứng:** developer chạy `python3 script.py` thành công; cron job báo không tìm được `python3` hoặc dùng interpreter khác.

**Giả thuyết kiểm:**

- Cron dùng `SHELL=/bin/sh`, `PATH` ngắn và không nạp `~/.bashrc`.
- Interactive terminal đã kích hoạt virtualenv hoặc thêm một thư mục SDK vào PATH.
- Cron job chạy với CWD/user khác; file config tương đối có thể đổi.

**Quy trình:**

1. Xem crontab đã cấu hình cho **đúng user và job**.
2. Ghi **tool path/version** an toàn từ job thử được phép, không in environment đầy đủ.
3. So sánh `command -v python3` trong shell tương tác với context cron bằng một job giả lập.
4. Đặt **absolute executable path** và CWD có chủ đích trong cron job.
5. Không dùng `source ~/.bashrc` như cách vá mặc định; profile có thể chứa tương tác hoặc side effects.

Kết luận có giá trị phải nói rõ: **nguồn nào đã đặt PATH và process nào nhận nó**, không chỉ “cron thiếu biến”.

## 50. Case study: sửa `~/.bashrc` nhưng lệnh SSH remote không đổi

**Triệu chứng:** lệnh chạy khi bạn SSH tương tác vào server dùng `APP_MODE=staging`, nhưng `ssh host 'myapp --status'` vẫn dùng `production`.

**Nguyên nhân khả dĩ:** hai lời gọi tạo các shell contexts khác nhau; remote command có thể non-interactive và có startup path khác. Hoặc environment forwarding của SSH không bao gồm key, hay wrapper `myapp` ghi đè giá trị.

**Phương pháp:**

1. Ghi tên remote shell/command launcher và mode, không dựa vào prompt.
2. Xem nguồn startup files **đúng mode**.
3. Xác nhận key tồn tại trong remote child khi được phép, không chuyển secret thử.
4. Kiểm flags và config resolver của `myapp`.
5. Cấp environment/cấu hình chính thức cho job remote, tránh phụ thuộc profile chỉ dành cho người dùng tương tác.

Không ghép input người dùng vào `ssh host "..."` để debug: remote command text có thể bị parse thêm một lần và dẫn đến injection.

## 51. Case study: Windows Settings đã cập nhật nhưng IDE vẫn chọn SDK cũ

**Triệu chứng:** người dùng thay Windows User `Path`, mở một PowerShell mới thấy tool version mới, còn IDE tích hợp vẫn dùng version cũ.

**Đường truy vết:**

```text
Windows User/Machine environment
       |
       +-- New terminal process -> new environment
       |
       +-- IDE opened earlier -> old environment snapshot
                +-- Integrated terminal / Run process
```

**Hướng khắc phục:** kiểm IDE process start time, terminal profile, Run configuration và tool path thực; sau đó tạo process mới từ launcher phù hợp. Nếu cần restart IDE, lưu công việc và theo policy.

**Không sửa registry hoặc đặt Machine Path lặp lại** khi nguyên nhân chỉ là process cũ; thêm các bản PATH trùng có thể làm kết quả lookup khó dự đoán hơn.

## 52. Case study: PowerShell profile ghi đè một environment key

**Triệu chứng:** `DEMO_MODE` xuất hiện đúng trong Windows User environment, nhưng sau khi mở PowerShell nó trở thành giá trị khác.

**Nguồn cần kiểm:** một hoặc nhiều `$PROFILE.*` files, script được profile import, PowerShell module hoặc đoạn code trong terminal host. Thử so sánh một **PowerShell process mới có `-NoProfile`** với process bình thường (trên máy thử có quyền dùng) giúp khoanh vùng.

Nếu `-NoProfile` giữ giá trị giống User environment còn phiên profile đổi giá trị, có bằng chứng rằng **startup/profile chain** đáng kiểm tiếp. Nhưng một khác biệt **không tự chỉ ra dòng nào** ghi đè; vẫn phải kiểm các file thực sự được source, scopes và process launch.

Đừng sửa mọi PowerShell profiles hoặc xóa toàn bộ config khi chưa biết đúng file và đúng host. Không in raw profile content có thể chứa secrets.

## 53. Case study: container đã sửa `ENV` trong Dockerfile nhưng value không đổi

**Triệu chứng:** source Dockerfile được cập nhật `ENV DEMO_MODE=testing`, nhưng app trong container vẫn chạy `production`.

**Những khả năng độc lập:**

- Image mới chưa được build/deploy; container cũ vẫn chạy.
- Runner/deployment vẫn dùng image tag/digest cũ.
- Runtime/Compose/orchestrator override `DEMO_MODE`.
- Entrypoint script ghi lại giá trị.
- App CLI flag hoặc remote config thắng environment.
- App process đã cache config từ lần khởi động trước.

**Cách điều tra:** xác nhận **image digest/version, container creation time, runtime env provenance, entrypoint, ứng dụng resolver**. Không dump toàn bộ `docker inspect` nếu môi trường có secrets.

Mỗi sự kiện có thể cần cách sửa khác: build/deploy lại, sửa runtime source, sửa code precedence hoặc kích hoạt reload. **Không restart hàng loạt containers** như một bước test đơn giản nếu điều đó gián đoạn dịch vụ.

## 54. Case study: `DEBUG=false` lại bật debug logging

**Triệu chứng:** env và config đều ghi `DEBUG=false`, nhưng app phát rất nhiều debug logs.

**Không nhất thiết có override.** Nếu code dùng `bool(os.environ["DEBUG"])`, chuỗi `"false"` có truth value là `True`.

**Điều tra:** kiểm giá trị đã được parse sang **kiểu dữ liệu nào**, dùng default khi nào, biến có rỗng/unset không, có fallback khi invalid không.

**Sửa:** parse Boolean bằng enum rõ (ví dụ chỉ `true`/`false`), fail với input lạ và log source/validation status thay vì raw payload. Đừng sửa `.bashrc` hoặc CI env trước khi xem code parse.

## 55. Case study: Git config báo khác giữa hai repository

**Triệu chứng:** cùng user chạy Git trong project A và B nhưng `core.autocrlf`/`core.editor` hiệu lực khác.

**Giải thích:** Git có nhiều lớp config; local repo, global, system, command-line và các cơ chế include/conditional include có thể tác động. Một file `.git/config` trong repository có thể khác, và CWD quyết định **repo nào** đang được xét.

**Chẩn đoán chỉ với key vô hại:**

```bash
git config --show-origin --show-scope --get-all core.autocrlf
```

Nếu key không tồn tại, command có thể trả mã khác 0; đó là **kết quả config không được set**, chưa chắc hỏng Git. Kiểm version Git hỗ trợ flags.

Không dùng `git config --list` rồi post toàn bộ output lên diễn đàn công khai; một số keys có thể chứa URLs hoặc credentials. Xác định đúng **scope/source của key cụ thể**.

## 56. Case study: cùng một key ở shell và application object nhưng app vẫn dùng giá trị cũ

**Triệu chứng:** Bash đã đổi `APP_MODE=testing` và ứng dụng có khả năng đọc biến đó, nhưng app vẫn hoạt động theo `staging`.

**Timeline khả dĩ:**

```text
T0: APP_MODE=staging trong parent environment
T1: app process được tạo và đọc APP_MODE vào config object
T2: parent shell gán APP_MODE=testing
T3: app process tiếp tục dùng config đã cache = staging
```

Đây không phải app “bỏ qua” gán mới. Parent **không sửa được environment snapshot và object cache của process đang chạy** bằng cách gán biến trong shell.

**Khắc phục:** xác định cơ chế app hỗ trợ (config reload, restart có kiểm soát, API update hoặc per-request override). Nếu không có reload, cần **khởi động process mới** với environment đúng, theo chính sách availability. Không sửa giá trị trong file trước khi biết app có đọc file đó không.

## 57. Cây quyết định chẩn đoán theo triệu chứng

```mermaid
flowchart TD
    A["Giá trị hiệu lực không đúng"] --> B{"Đúng process, user, cwd, executable?"}
    B -->|Không| C["Xác định lại target và launcher"]
    B -->|Có| D{"App có báo config source không?"}
    D -->|Có| E["Đọc source/precedence cho đúng key"]
    D -->|Không| F["Khoanh file/env/CLI/runtime sources"]
    E --> G{"Đúng source nhưng value sai?"}
    F --> G
    G -->|Có| H["Kiểm parse, type, empty/unset, validation"]
    G -->|Không| I["Kiểm thứ tự override và startup chain"]
    H --> J{"Process được tạo trước thay đổi?"}
    I --> J
    J -->|Có| K["Kiểm cache/reload hoặc khởi tạo lại có kiểm soát"]
    J -->|Không| L["Sửa đúng nguồn sở hữu, test cùng context"]
    K --> M["Xác minh value/source hiệu lực"]
    L --> M
```

Đây là **sơ đồ điều tra**, không phải lệnh tự động. Các quyết định dựa trên evidence; một app có thể có nhiều nguồn cùng tham gia, ví dụ config file chọn endpoint và runtime API đổi timeout cho từng request.

Thứ tự kiểm giúp tránh những thao tác gây gián đoạn như restart service, sửa registry, thay permissions hoặc thay đổi runner secrets khi chưa có bằng chứng chúng liên quan.

## 58. Checklist xác định nguồn cấu hình đã gán/ghi đè

1. **Triệu chứng:** key nào, hành vi nào cho thấy giá trị hiệu lực không đúng?
2. **Process:** PID/job ID nào thực sự gặp lỗi?
3. **OS/runtime:** Windows, Linux, WSL, container, Bash, Zsh, PowerShell hay CMD?
4. **Identity:** user/UID/token của process là gì?
5. **Executable:** tool/interpreter path và version nào?
6. **Launcher:** terminal, SSH, IDE Run, cron, systemd, CI hay API call?
7. **CWD:** absolute working directory nào, có ảnh hưởng đường dẫn config tương đối?
8. **Timeline:** process có khởi chạy trước thay đổi cấu hình không?
9. **Key semantics:** unset, empty, invalid, default hay explicit value?
10. **Precedence:** app version nào quy định thứ tự defaults/config/env/CLI/runtime?
11. **Environment:** key được gán trong parent hay child, có `export`/forwarding không?
12. **Shell scope:** global/local/script/module scopes có che nhau không?
13. **Startup mode:** login/interactive/noninteractive, profile files nào thật sự được đọc?
14. **Source chain:** file startup nào source/import file khác?
15. **One-shot override:** có `VAR=value command`, `env VAR=value` hoặc launcher injection không?
16. **PATH lookup:** có venv, SDK manager, symlink, hash/cache hoặc tool trùng tên không?
17. **Windows scope:** Process/User/Machine có được phân biệt, IDE/service đã restart chưa?
18. **Config file:** đúng file được load, không chỉ file bạn đang mở?
19. **Dotenv:** thư viện có đọc file và có cho phép override process env không?
20. **Parser:** kiểu Boolean/number/path, lỗi validation và fallback có rõ không?
21. **Services:** systemd/cron/SSH/sudo có policy environment khác interactive không?
22. **CI/container:** runner/image/job/step/entrypoint nào đang gán key?
23. **Remote config:** cache TTL, version, namespace/region và refresh đã được kiểm?
24. **Security:** có in secret qua env dump, xtrace, transcript hoặc inspection command không?
25. **Evidence:** đã có nguồn, thời điểm, scope và log trạng thái được phép kiểm chứng?
26. **Minimal change:** có sửa đúng một nguồn sở hữu thay vì nhiều file cùng lúc?
27. **Regression:** đã test với target context thật và cả unset/empty/invalid values?
28. **Rollback:** có cách phục hồi config khi sửa gây lỗi không?

Một kết luận chẩn đoán tốt phải có dạng: **“Trong process P lúc T, key K được lấy từ source S, sau đó rule R đã ghi đè/chuẩn hóa thành effective value V (hoặc nguồn giá trị được giấu nếu nhạy cảm).”**

Không kết luận “máy bị cache” hoặc “profile sai” chỉ vì restart làm vấn đề biến mất. Cần xác định **cơ chế** để lỗi không tái diễn trong CI và production.

## 59. Bài tập thực hành

Mọi bài tập chỉ dùng **biến giả, file giả và process thử do bạn sở hữu**. Trên server/CI thật, không in toàn bộ environment, file config nhạy cảm, token hoặc process arguments. Nếu môi trường không có PowerShell/WSL/systemd/Docker, hãy mô tả kết quả kỳ vọng và phương án test thay vì tự ý cài hoặc thay đổi dịch vụ.

**Bài 1 — Nguồn và giá trị hiệu lực.** Một app có default `production`, file `staging`, env `testing` và CLI `--mode production`. Giải thích vì sao chưa thể kết luận lớp nào thắng nếu không biết precedence của ứng dụng.

**Bài 2 — Provenance record.** Thiết kế một record có `key`, `source`, `scope`, `loaded_at`, `config_version` và `value_logged=false`. Vì sao cần thêm process/job ID không nhạy cảm?

**Bài 3 — Lịch sử gán.** Một shell gán `DEMO_MODE=alpha` rồi `DEMO_MODE=beta`. `printenv`/`echo` hiện tại có chứng minh alpha chưa từng được gán không? Cần bằng chứng nào?

**Bài 4 — Parent/child.** Chạy thử `export DEMO_MODE=first` rồi `env DEMO_MODE=second sh -c ...` với biến giả. Giải thích tại sao parent vẫn có `first`.

**Bài 5 — Shell variable vs exported environment.** Gán `DEMO_ONLY_SHELL=alpha`, thử đọc từ child `sh -c` trước và sau `export DEMO_ONLY_SHELL`. Kết quả khác nhau thế nào?

**Bài 6 — Bash local shadowing.** Viết một function có `local DEMO_MODE=inside` trong khi global là `outside`. Chỉ ra source/scope thực sự được đọc trong và ngoài function.

**Bài 7 — Unset/empty.** So sánh `${DEMO_MODE-default}` và `${DEMO_MODE:-default}` khi key unset, rỗng và có giá trị. Vì sao điều này giống “override thất bại” dù không phải lỗi startup?

**Bài 8 — One-shot override.** So sánh `DEMO_MODE=testing command`, `env DEMO_MODE=testing command` và `export DEMO_MODE=testing` trong Bash. Phạm vi nào bị thay?

**Bài 9 — `source` vs chạy child.** Tạo file thử chỉ gán `DEMO_MODE=from_file`; phân biệt `. ./demo-config.sh` với `bash ./demo-config.sh`. Vì sao file cần là nguồn code đáng tin?

**Bài 10 — Bash startup matrix.** Với `bash -c`, `bash -lc`, Bash interactive non-login và Bash login, liệt kê startup files hoặc cơ chế nạp tương ứng trên máy thử.

**Bài 11 — Trạng thái Bash.** Dùng `case $-` và `shopt -q login_shell` trong Bash. Vì sao kết quả của terminal IDE không thể áp nguyên cho cron job?

**Bài 12 — Zsh.** Mô tả vai trò khác nhau của `.zshenv`, `.zprofile` và `.zshrc`. Vì sao không sửa `.bashrc` nếu lệnh chạy bằng Zsh?

**Bài 13 — Source chain.** Một profile source `.bashrc`, rồi file ấy source `project-env.sh`. Hãy vẽ chuỗi nạp và đánh dấu điểm override cuối cùng theo thứ tự chạy.

**Bài 14 — `BASH_ENV`.** Một Bash script chạy non-interactive đọc config lạ dù `~/.bashrc` không đổi. Kiểm dấu hiệu `BASH_ENV` mà không in value và giải thích rủi ro an ninh.

**Bài 15 — Chẩn đoán an toàn.** Viết logger chỉ báo `source=...` và `present=yes/no` sau mỗi điểm resolver gán key, không in raw secret. Vì sao `set -x` không phải cách mặc định?

**Bài 16 — `PATH`.** So sánh `command -v python3`, `type -a python3` và kết quả từ một child chạy với `PATH` giả có chủ đích. Vì sao shell hash/cache có thể tạo khác biệt?

**Bài 17 — CWD.** Hai job đều mở `./config.json` nhưng một job chạy từ `/srv/app`, job kia từ `/tmp`. Bạn sẽ kiểm **absolute config path đã thực sự mở** như thế nào?

**Bài 18 — Git config.** Dùng `git config --show-origin --show-scope --get-all core.autocrlf` trong repo thử. Phân biệt không có key, key có nhiều nguồn và giá trị hiệu lực. Không dump toàn bộ config.

**Bài 19 — PowerShell variables.** Trong một script thử, tạo `$DemoMode` và `$env:DEMO_MODE` với hai giá trị giả khác nhau. Native child sẽ nhìn thấy biến nào khi không có launcher ghi đè thêm?

**Bài 20 — PowerShell scope.** Viết function có `$local:DemoMode` che `$script:DemoMode`. Kiểm bằng `Get-Variable -Scope` theo context phù hợp mà không in thông tin nhạy cảm.

**Bài 21 — PowerShell profiles.** Liệt kê các trường `$PROFILE.CurrentUserAllHosts`, `CurrentUserCurrentHost`, `AllUsersAllHosts` và `AllUsersCurrentHost`. Vì sao `-NoProfile` có thể tạo kết quả khác phiên thường?

**Bài 22 — Windows Process/User/Machine.** Với key giả, dùng `[Environment]::GetEnvironmentVariable` theo ba target để ghi **presence**. Tại sao không được suy ra terminal đã mở trước sẽ cập nhật ngay?

**Bài 23 — CMD.** Trong batch thử, dùng `setlocal`, `set "DEMO_MODE=inside"` và `endlocal`. Giải thích khác biệt của `set` với `setx` mà không ghi biến bền vững thật.

**Bài 24 — Dotenv.** Một file `.env` có `DEMO_MODE=testing` nhưng ứng dụng vẫn đọc environment `staging`. Liệt kê các khả năng: file chưa được load, CWD sai, loader không override, CLI hoặc runtime thắng.

**Bài 25 — Parser.** Environment chứa `DEBUG=false` nhưng logging vẫn bật. Viết parser Boolean chỉ cho phép `true`/`false` và báo lỗi với giá trị khác.

**Bài 26 — Resolver.** Mở rộng ví dụ Python có default → config → env → CLI để ghi provenance mỗi khi candidate được chấp nhận. Kiểm unset, empty, invalid, duplicate keys và CLI override.

**Bài 27 — systemd.** Một service không nhận biến được đặt ở `~/.bashrc`. Lập kế hoạch đọc-only để kiểm unit, `Environment=`, `EnvironmentFile=`, drop-in, user, CWD và phiên bản process.

**Bài 28 — cron.** Một cron job tìm `python` khác terminal. Nêu checklist kiểm `SHELL`, `PATH`, CWD, user, interpreter path và config, không gọi cron trong shell tương tác làm bằng chứng.

**Bài 29 — SSH.** Một lệnh trong SSH interactive nhận `APP_MODE=testing` nhưng `ssh host command` nhận giá trị khác. Phân biệt shell local/remote và `SendEnv/AcceptEnv`.

**Bài 30 — sudo.** Vì sao `sudo` có thể làm `PATH` hoặc biến mất? Vì sao `sudo -E` là lựa chọn nguy hiểm nếu biến chứa các runtime/loader paths không tin cậy?

**Bài 31 — IDE.** Một chương trình từ IDE Run lấy Python khác integrated terminal. Xây phương án kiểm interpreter path, Run config, CWD, environment và process startup time.

**Bài 32 — CI.** Một key được đặt tại repository, job và step scopes. Hãy tìm precedence của đúng nhà cung cấp CI, thiết kế report chỉ có source/scope, không log secret values.

**Bài 33 — Docker/WSL.** Một Docker image mới có `ENV DEMO_MODE=testing` nhưng container cũ vẫn dùng production; một WSL shell cũng có mode khác PowerShell. Giải thích hai loại process/environment boundaries riêng.

**Bài 34 — Remote/cache.** Một feature-flag config đã đổi nhưng chỉ một replica cập nhật. Hãy thiết kế report gồm config version, last refresh, cache TTL, instance ID, precedence và fallback_used.

**Bài 35 — Điều tra tổng hợp.** Thiết kế quy trình chẩn đoán `APP_MODE` không như dự kiến: xác định target PID, user, shell/executable, env presence, startup chain, file config thực sự mở, CLI flags, precedence, app parser, cache, thời điểm thay đổi và source cuối cùng. Đặt ít nhất năm negative tests (unset, empty, invalid, override, old process), log provenance không lộ secret và chỉ sửa **một nguồn sở hữu** sau khi có bằng chứng.

## 60. Ghi nhớ

- **Giá trị có trong một file hoặc environment chưa phải giá trị hiệu lực**. Ứng dụng quyết định precedence, parsing, fallback và cache.
- **Mỗi process có environment/scope riêng**. Gán trong parent không tự cập nhật child đã chạy; child thay biến không tự thay parent.
- **Shell variable khác environment variable**. Trong Bash, `export`, `local`, function scope và `VAR=value command` quyết định một lời gán tác động đến đâu.
- **Unset khác chuỗi rỗng**: `${VAR-default}` và `${VAR:-default}` có semantics khác; một fallback có thể che việc config đã được đặt rỗng.
- **`source` thay shell hiện tại, chạy script như child thì không**. Chỉ source code/config đáng tin.
- **Startup files phụ thuộc login/interactive mode và shell**. `~/.bashrc` không là nguồn chung bắt buộc cho cron, SSH remote command hoặc `bash -c`; `BASH_ENV` có thể ảnh hưởng Bash non-interactive.
- **PowerShell variables/scopes khác `Env:`**. `$PROFILE` có nhiều paths, còn `-NoProfile` làm thay đổi đường nạp.
- **Windows Process/User/Machine khác nhau**. Đổi User/Machine environment không cập nhật mọi terminal/IDE/service đang sống.
- **`PATH` và CWD thay đổi cả executable và config file được chọn**, đồng thời lookup/cache/venv/IDE có thể làm các phiên dùng kết quả khác.
- **systemd, cron, sudo, SSH, IDE, CI, container và WSL** có launcher/configuration boundaries riêng; không lấy interactive terminal làm đại diện.
- **`.env` không tự nạp**. Framework/library quyết định file path, parser, override policy và liệu nó có ảnh hưởng process environment hay app config.
- **Runtime config có thể thay sau startup hoặc được cache theo process/replica**. Muốn biết nguồn cần config version, refresh time và request/job context.
- **Đừng dump tất cả biến môi trường hoặc bật xtrace để tìm một secret**. Hãy ghi source, scope, presence, validation result và event IDs đã cho phép.
- **Ưu tiên config-provenance API của chính tool**, hoặc instrument một resolver tập trung; grep file chỉ tạo ra danh sách ứng viên, không chứng minh đường chạy thực.
- **Chẩn đoán tốt cần đúng target, đúng thời điểm, đúng thứ tự ghi đè, đúng bằng chứng và một thay đổi tối thiểu**. Sau đó test lại trên đúng process/runner/service mà sự cố đã xảy ra.

Tìm **nguồn cấu hình đã gán hoặc ghi đè một giá trị** là quá trình dựng lại đường đi của dữ liệu từ **nơi khai báo** qua **launcher và các scope**, tới **resolver của ứng dụng** và **hành vi hiệu lực**. Khi ghi rõ *giá trị nào, ở process nào, vào thời điểm nào, từ nguồn nào và quy tắc nào thắng*, bạn sẽ tránh sửa nhầm profile, registry, `PATH` hoặc CI secrets, đồng thời tạo được workflow Bash/PowerShell dễ chẩn đoán, an toàn và có thể kiểm chứng.
