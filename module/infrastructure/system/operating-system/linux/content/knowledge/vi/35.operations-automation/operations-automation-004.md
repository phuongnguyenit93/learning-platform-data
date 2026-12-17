# Thiết lập môi trường, khóa chống chạy trùng và log cho tác vụ định kỳ

## Mục tiêu và phạm vi

Một script chạy được trong terminal chưa chắc chạy đúng khi được gọi theo lịch. Trong chương **Tự động hóa vận hành** của module **OPERATING_SYSTEM_LINUX**, bài này tập trung vào ba điều kiện để một tác vụ vận hành có thể chạy không cần người ngồi trước máy:

- Môi trường thực thi được xác định rõ, không phụ thuộc phiên shell cá nhân.
- Hai lần kích hoạt không cùng sửa một tài nguyên.
- Có bằng chứng để biết lần chạy nào thành công, thất bại hoặc bị bỏ qua.

Môi trường thực hành là Ubuntu trên máy trạm hoặc máy chủ, dùng Bash, `flock` của util-linux và systemd. Ví dụ chỉ đọc phiên bản nhân Linux, thống kê dung lượng filesystem chứa thư mục nhà và ghi báo cáo vào thư mục riêng của người dùng. Không cần `sudo`, không cài hay nâng cấp gói, không đổi cấu hình mạng và không gửi dữ liệu ra ngoài.

Các lệnh bên dưới là hướng dẫn để người học thực hiện trên máy được phép quản trị, không phải kết quả đã chạy sẵn. Cần biết đường dẫn tuyệt đối, quyền tệp và mã thoát trước khi bắt đầu.

## 1. Xem tác vụ định kỳ như một hợp đồng thực thi

Một lịch chạy chỉ trả lời câu hỏi **khi nào kích hoạt**. Nó không tự bảo đảm công việc hoàn tất đúng.

~~~text
Bộ lập lịch
    |
    v
Chuẩn bị môi trường và quyền
    |
    v
Lấy khóa ---> Khóa đang bận ---> Ghi "bỏ qua" và thoát
    |
    v
Ghi bắt đầu ---> Thu thập dữ liệu ---> Công bố kết quả
    |                                      |
    +--------------> Ghi kết thúc <---------+
                        |
                        v
              Mã thoát + thời gian + log
~~~

Trước khi đặt lịch, hãy viết rõ:

| Câu hỏi | Quyết định trong ví dụ |
|---|---|
| Chạy dưới tài khoản nào? | Người dùng đang đăng nhập, không phải root |
| Đọc gì? | Phiên bản kernel và dung lượng filesystem chứa `HOME` |
| Ghi ở đâu? | `$HOME/.local/state/ops-report` |
| Lần trước chưa xong thì sao? | Bỏ qua lần mới, trả mã `75` và ghi lý do |
| Khi thu thập lỗi? | Giữ nguyên báo cáo cũ, trả mã khác `0` |
| Log ở đâu? | stdout/stderr; khi chạy bằng service thì vào journal |
| Bao lâu được coi là quá lâu? | Service có giới hạn thực thi `30s` |
| Kết quả có còn mới không? | Kiểm tra thời điểm trong `latest.txt`, không chỉ trạng thái service |

Khóa chống chạy đồng thời khác với tính **idempotent**. Khóa ngăn hai tiến trình làm cùng lúc; idempotent nghĩa là chạy lại sau lỗi không gây tác dụng phụ lặp. Ví dụ này thay báo cáo cũ bằng một bản hoàn chỉnh, thay vì nối mãi dữ liệu vào báo cáo.

## 2. Làm rõ môi trường trước khi làm rõ lịch

### 2.1. Những giả định thường bị ẩn trong terminal

Script có thể vô tình phụ thuộc vào alias, thư mục đang đứng, biến đã `export`, môi trường ảo hoặc chương trình cài trong thư mục cá nhân. Không lấy việc “chạy tay được” làm bằng chứng rằng bộ lập lịch sẽ tái tạo những điều kiện đó.

| Thành phần | Cách thiết lập đáng tin cậy |
|---|---|
| Interpreter | Dùng `#!/bin/bash` và gọi đúng Bash nếu script dùng cú pháp Bash |
| Đường dẫn chương trình | Dùng đường dẫn tuyệt đối cho lệnh quan trọng; thiết lập `PATH` hẹp |
| Thư mục làm việc | `cd` có kiểm tra lỗi hoặc khai báo `WorkingDirectory=` |
| Locale | Chọn `LC_ALL=C` khi muốn đầu ra ổn định cho máy đọc |
| Múi giờ | Ghi timestamp UTC; phân biệt múi giờ log và múi giờ lịch |
| Quyền tệp mới | Đặt `umask 077` để hạn chế quyền mặc định |
| Dữ liệu cấu hình | Khai báo tường minh, kiểm tra hợp lệ trước khi sử dụng |
| Input | Không chờ bàn phím, mật khẩu hoặc xác nhận tương tác |

Theo giao diện POSIX của `crontab`, môi trường của job không phải bản sao những biến đang có trong shell khi người dùng cài lịch. Vì vậy, việc `export` một biến ở terminal rồi chạy `crontab -e` không phải cách truyền cấu hình đáng tin cậy cho job. Xem [Ubuntu: crontab theo POSIX](https://manpages.ubuntu.com/manpages/noble/man1/crontab.1posix.html).

### 2.2. Cấu hình không phải là mã lệnh tùy ý

Nếu script đọc tệp cấu hình, chỉ cho tài khoản phù hợp quyền sửa. Lệnh `source config.env` thực thi nội dung tệp như mã shell, không chỉ đọc các cặp khóa–giá trị. Không `source` tệp lấy từ đầu vào không tin cậy.

Không đưa mật khẩu vào dòng lịch hoặc log. Cũng không bật `set -x` trong tác vụ có token, vì trace có thể ghi cả giá trị nhạy cảm. Ví dụ thực hành không sử dụng bí mật.

Với ứng dụng thực tế cần Python, Java hoặc công cụ cài qua Snap, hãy xác định đúng executable, phiên bản và quyền truy cập cần thiết. Không mở rộng `PATH` bằng một thư mục bất kỳ chỉ để hết lỗi “command not found”.

## 3. Chọn chính sách khóa, không chỉ chọn tên lockfile

`flock` hỗ trợ khóa độc quyền, chờ có giới hạn hoặc không chờ. Dạng `flock -n -E 75 9` yêu cầu khóa ngay trên file descriptor `9`; xung đột khóa trả `75`. Đây là quy ước của ví dụ, không phải mọi lỗi đều có mã `75`. Xem [tài liệu flock của dự án util-linux](https://github.com/util-linux/util-linux/blob/master/sys-utils/flock.1.adoc).

| Chính sách | Khi phù hợp | Điều cần tránh |
|---|---|---|
| Không chờ | Báo cáo định kỳ, lần sau có thể thay lần trước | Bỏ qua liên tục nhưng không phát hiện dữ liệu cũ |
| Chờ giới hạn | Một chút chồng lấn là bình thường | Thời gian chờ dài hơn nhịp lịch |
| Chờ vô hạn | Chỉ khi đã có kiểm soát hàng đợi rõ ràng | Tích tụ nhiều tiến trình đang chờ |

**Sự tồn tại của lockfile không có nghĩa là đang có khóa.** Không dùng “nếu tệp tồn tại thì thoát”, vì kiểm tra rồi tạo có thể bị tranh chấp. Cũng không xóa lockfile để “gỡ khóa”: tiến trình cũ có thể vẫn giữ khóa trên inode cũ trong khi tiến trình mới khóa một inode khác.

Khóa tự nhả khi các descriptor giữ nó được đóng. Tiến trình con có thể thừa kế descriptor; bởi vậy ví dụ không tạo tiến trình nền hoặc daemon trong vùng được khóa. Khóa này cần sự hợp tác của mọi đường chạy: không có tác dụng nếu một chương trình khác bỏ qua khóa và sửa thẳng báo cáo.

Bài thực hành giả định thư mục nhà ở filesystem cục bộ do chính người dùng sở hữu. Trên NFS/CIFS phải kiểm tra ngữ nghĩa khóa thực tế; một lockfile trong thư mục riêng trên từng máy không tạo thành khóa phân tán cho nhiều máy.

## 4. Ví dụ xuyên suốt: báo cáo Linux cục bộ

### 4.1. Chuẩn bị đúng vùng dữ liệu

Trong terminal của người dùng thường:

~~~bash
mkdir -p "$HOME/.local/bin" "$HOME/.local/state/ops-report"
chmod 700 "$HOME/.local/state/ops-report"
command -v bash flock date uname df mktemp mv
~~~

Kiểm tra các chương trình của Ubuntu có ở các đường dẫn dùng trong script bên dưới. Nếu khác, điều chỉnh đường dẫn sau khi xác định executable đúng; không chạy script dưới root để che lỗi quyền.

Tạo tệp `$HOME/.local/bin/ops-report` bằng trình soạn thảo. Lưu theo UTF-8, dùng xuống dòng LF. Nội dung đầy đủ:

~~~bash
#!/bin/bash
set -u

export PATH=/usr/bin:/bin
export LC_ALL=C
export TZ=UTC
umask 077

: "${HOME:?HOME must be set}"
case "$HOME" in
    /*) ;;
    *) printf '%s\n' 'ERROR: HOME must be an absolute path' >&2; exit 64 ;;
esac

state="$HOME/.local/state/ops-report"
if ! /usr/bin/mkdir -p -- "$state"; then
    printf '%s\n' 'ERROR: cannot create state directory' >&2
    exit 73
fi
cd "$state" || exit 73

start=$(/usr/bin/date +%s) || exit 70
run_id="$start-$$"

log() {
    local level=$1
    shift
    printf 'ts=%s job=ops-report run=%s pid=%s level=%s %s\n' \
        "$(/usr/bin/date -u +%Y-%m-%dT%H:%M:%SZ)" \
        "$run_id" "$$" "$level" "$*"
}

# Open the same local lock file for every invocation.
if ! exec 9<>"$state/job.lock"; then
    log ERROR 'event=lock_open_failed exit_rc=73' >&2
    exit 73
fi

if /usr/bin/flock -n -E 75 9; then
    :
else
    rc=$?
    if [ "$rc" -eq 75 ]; then
        log WARN 'event=skip reason=lock_busy exit_rc=75' >&2
    else
        log ERROR "event=lock_failed exit_rc=$rc" >&2
    fi
    exit "$rc"
fi

tmp=''

finish() {
    local rc=$?
    local end level
    trap - EXIT
    if [ -n "$tmp" ]; then
        /usr/bin/rm -f -- "$tmp"
    fi
    end=$(/usr/bin/date +%s) || end=$start
    level=INFO
    if [ "$rc" -ne 0 ]; then
        level=ERROR
    fi
    log "$level" "event=end rc=$rc elapsed_s=$((end - start))" >&2
    exit "$rc"
}

trap finish EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

log INFO 'event=start'

# Only 0 or 10 seconds are accepted; 10 is for the overlap exercise.
hold="${OPS_REPORT_HOLD_SECONDS:-0}"
case "$hold" in
    0|10) ;;
    *) log ERROR 'event=config_invalid allowed_hold=0_or_10' >&2; exit 64 ;;
esac

if ! /usr/bin/sleep "$hold"; then
    log ERROR 'event=hold_failed' >&2
    exit 1
fi

tmp=$(/usr/bin/mktemp "$state/.report.XXXXXX") || {
    log ERROR 'event=temp_create_failed' >&2
    exit 73
}

{
    printf 'generated_utc=%s\n' \
        "$(/usr/bin/date -u +%Y-%m-%dT%H:%M:%SZ)" &&
    printf 'kernel=' &&
    /usr/bin/uname -r &&
    /usr/bin/df -h -- "$HOME"
} > "$tmp"
rc=$?

if [ "$rc" -ne 0 ]; then
    log ERROR "event=collect_failed command_rc=$rc" >&2
    exit "$rc"
fi

if ! /usr/bin/mv -f -- "$tmp" "$state/latest.txt"; then
    log ERROR 'event=publish_failed' >&2
    exit 74
fi

tmp=''
log INFO 'event=published report=latest.txt'
exit 0
~~~

Đặt quyền và kiểm tra cú pháp:

~~~bash
chmod 700 "$HOME/.local/bin/ops-report"
/bin/bash -n "$HOME/.local/bin/ops-report"
~~~

`bash -n` chỉ kiểm tra cú pháp, chưa chứng minh quyền, khóa hoặc thu thập dữ liệu hoạt động.

### 4.2. Đọc những quyết định quan trọng trong script

- `PATH` và các đường dẫn lệnh được xác định trong script, không dựa vào alias của terminal.
- `HOME` phải có giá trị tuyệt đối. Cùng một tài khoản dùng cùng thư mục trạng thái và cùng khóa.
- Khóa được lấy **trước khi** tạo kết quả. Khi khóa bận, script ghi một bản ghi `event=skip` rồi trả `75`; nó không đi vào phần thu thập.
- `run_id` ghép thời điểm bắt đầu và PID để ghép các dòng của một lần chạy trong bài lab. Đây không phải định danh duy nhất toàn cầu.
- `finish` giữ mã thoát ngay khi bắt đầu xử lý kết thúc. Dọn tệp tạm hoặc ghi log không được làm mất mã lỗi ban đầu.
- Nhóm thu thập dùng `&&` để không tiếp tục sau một lệnh lỗi. Bài này kiểm tra mã thoát tường minh, không coi `set -e` là cơ chế xử lý lỗi hoàn chỉnh.
- Kết quả được tạo trong tệp tạm cùng thư mục rồi mới đổi tên thành `latest.txt`. Trên filesystem cục bộ thông thường, cách công bố này tránh để người đọc thấy một báo cáo đang ghi dở. Nó không thay thế giao dịch nhiều tệp hoặc bảo đảm dữ liệu đã bền vững sau mất điện.
- Báo cáo chỉ có bản mới nhất. Log là lịch sử thực thi; hai loại dữ liệu có mục đích khác nhau.

Bash cho phép `trap` xử lý khi shell thoát. Trap không chạy được khi tiến trình bị `SIGKILL` hoặc máy mất điện; khi ấy có thể còn tệp tạm, và có thể không có dòng `event=end`. Xem [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/bash.pdf).

### 4.3. Chạy thử khi chưa có lịch

Chạy ở môi trường rút gọn, không đọc cấu hình shell cá nhân:

~~~bash
/usr/bin/env -i HOME="$HOME" PATH=/usr/bin:/bin \
    /bin/bash --noprofile --norc "$HOME/.local/bin/ops-report"
rc=$?
printf 'exit_rc=%s\n' "$rc"
cat "$HOME/.local/state/ops-report/latest.txt"
~~~

Kỳ vọng: mã `0`; log có `event=start`, `event=published`, `event=end rc=0`; báo cáo có timestamp UTC, kernel và dung lượng filesystem. Con số dung lượng phụ thuộc máy thực hành. Lệnh `env -i` khởi đầu với môi trường rỗng, chỉ giữ các biến vừa khai báo; xem [GNU Coreutils: env](https://www.gnu.org/software/coreutils/manual/html_node/env-invocation.html).

Thử cấu hình không hợp lệ khi không có lần chạy nào khác:

~~~bash
OPS_REPORT_HOLD_SECONDS=invalid \
    /bin/bash "$HOME/.local/bin/ops-report"
rc=$?
printf 'exit_rc=%s\n' "$rc"
~~~

Kỳ vọng: `64`, có `event=config_invalid` và kết thúc với lỗi; báo cáo cũ không bị thay thế. Đừng chỉ nhìn việc `latest.txt` còn tồn tại để kết luận lần chạy mới thành công.

### 4.4. Chứng minh khóa bằng hai terminal

**Terminal A:**

~~~bash
OPS_REPORT_HOLD_SECONDS=10 \
    /bin/bash "$HOME/.local/bin/ops-report"
~~~

Sau khi A in `event=start` và còn đang chờ 10 giây, chạy tại **terminal B**:

~~~bash
/bin/bash "$HOME/.local/bin/ops-report"
rc=$?
printf 'exit_rc=%s\n' "$rc"
~~~

Kỳ vọng tại B: `event=skip reason=lock_busy exit_rc=75`, mã thoát `75` và không có `event=published` cho lần B. Khi A kết thúc, chạy lại B phải lấy được khóa.

Nếu cả hai đều thành công, trước tiên kiểm tra chúng có thực sự chồng thời gian, cùng tài khoản, cùng `HOME` và cùng đường dẫn khóa không. Không xóa `job.lock` giữa bài thử.

## 5. Đưa cùng script vào systemd user timer

Đây là cách lập lịch chính của bài thực hành. Dùng **user unit**, không phải system unit. Chỉ tạo các tên dưới đây nếu chúng chưa được dùng cho công việc khác.

~~~bash
mkdir -p "$HOME/.config/systemd/user"
~~~

### 5.1. Service xác định cách chạy

Tạo `$HOME/.config/systemd/user/ops-report.service`:

~~~ini
[Unit]
Description=Local Linux report learning lab

[Service]
Type=oneshot
WorkingDirectory=%h
ExecStart=/bin/bash "%h/.local/bin/ops-report"
Environment=PATH=/usr/bin:/bin
Environment=LC_ALL=C
Environment=TZ=UTC
UMask=0077
TimeoutStartSec=30s
SuccessExitStatus=75
StandardOutput=journal
StandardError=journal
~~~

`%h` là specifier của systemd cho thư mục nhà. `WorkingDirectory=`, `Environment=`, `UMask=` và đích stdout/stderr được mô tả trong [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html). `ExecStart=` không phải dòng shell: không tự thêm `>>`, `|` hoặc `&&` vào đây rồi kỳ vọng shell xử lý chúng.

Ví dụ coi `75` là một lần kết thúc được chấp nhận vì chính sách là bỏ qua khi bận. Điều đó **không** có nghĩa đã tạo báo cáo mới. `TimeoutStartSec=30s` giới hạn thời gian của oneshot khi chạy qua service; nó không áp dụng cho lần chạy trực tiếp bằng Bash. Xem [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html).

### 5.2. Timer xác định lúc kích hoạt

Tạo `$HOME/.config/systemd/user/ops-report.timer`:

~~~ini
[Unit]
Description=Run local Linux report periodically

[Timer]
OnActiveSec=1min
OnUnitInactiveSec=5min
Unit=ops-report.service

[Install]
WantedBy=timers.target
~~~

Lịch này đặt lần kích hoạt đầu sau khi timer được bật và các lần tiếp theo theo khoảng thời gian từ lúc service kết thúc. Đây không phải lịch “đúng các phút 00, 05, 10…”. Timer có độ dung sai thời gian, không phải công cụ thời gian thực.

systemd không tạo một bản service mới khi unit đích vẫn active. Khóa trong script vẫn hữu ích vì người vận hành còn có thể gọi script trực tiếp, ngoài service. Không đặt `RemainAfterExit=yes` cho oneshot cần lặp kiểu này. Tham khảo [systemd.timer](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html).

Nạp và chạy thủ công service trước:

~~~bash
systemctl --user daemon-reload
systemctl --user start ops-report.service
systemctl --user status ops-report.service --no-pager
journalctl --user -u ops-report.service -n 30 --no-pager
~~~

Với oneshot đã xong, `inactive (dead)` có thể là trạng thái bình thường. Hãy xem mã kết thúc và log, không suy luận từ chữ `inactive` đơn lẻ.

Sau khi kiểm tra thành công, bật lịch:

~~~bash
systemctl --user enable --now ops-report.timer
systemctl --user list-timers --all ops-report.timer
systemctl --user show ops-report.service \
    -p Result -p ExecMainCode -p ExecMainStatus
~~~

Để xem log trong khoảng thời gian gần đây:

~~~bash
journalctl --user -u ops-report.service --since "30 minutes ago" --no-pager
~~~

### 5.3. Vòng đời phiên người dùng

User timer phụ thuộc user service manager. Nếu manager dừng sau đăng xuất, không được giả định job tiếp tục chạy. Kiểm tra:

~~~bash
loginctl show-user "$USER" -p Linger
~~~

Lingering cho phép user manager tồn tại sau đăng xuất và được khởi động lúc boot. Không cần bật lingering để làm lab trong phiên đang đăng nhập. Với tác vụ máy chủ phải chạy khi không có người đăng nhập, người quản trị cần chọn system service dùng tài khoản chuyên dụng hoặc chủ động cấu hình lingering theo chính sách máy. Xem [loginctl](https://www.freedesktop.org/software/systemd/man/latest/loginctl.html).

Nếu gặp `Failed to connect to bus` trong container hoặc phiên tối giản, kiểm tra môi trường có user systemd manager hay không; thêm `sudo` trước `systemctl --user` không phải cách sửa đúng tài khoản.

## 6. Nếu dùng cron thay vì timer

Đây là **phương án thay thế**, không bật đồng thời hai lịch. Trước khi chuyển từ timer sang cron:

~~~bash
systemctl --user disable --now ops-report.timer
systemctl --user stop ops-report.service
~~~

Kiểm tra máy đã có dịch vụ cron phù hợp và tài khoản được phép dùng `crontab`. Không tự cài bộ lập lịch khác chỉ để làm theo ví dụ.

Tệp log phải có thư mục cha tồn tại trước khi cron mở redirect:

~~~bash
mkdir -p "$HOME/.local/state/ops-report"
chmod 700 "$HOME/.local/state/ops-report"
(umask 077; touch "$HOME/.local/state/ops-report/cron.log")
chmod 600 "$HOME/.local/state/ops-report/cron.log"
crontab -e
~~~

Thêm đúng một dòng vào crontab của người dùng, giữ nguyên các công việc đang có:

~~~cron
*/5 * * * * /bin/bash "$HOME/.local/bin/ops-report" >>"$HOME/.local/state/ops-report/cron.log" 2>&1
~~~

Dùng `crontab -l` để xác nhận đã lưu. Dạng user crontab có năm trường thời gian rồi đến lệnh, **không thêm cột username** như trong crontab hệ thống.

Dấu `%` có ý nghĩa đặc biệt trong nhiều triển khai cron, kể cả khi nằm trong chuỗi trông như đã được quote. Đặt lệnh `date` trong script như trên để tránh phải escape biểu thức ngày ở dòng lịch. Kiểm tra `man 5 crontab` trên đúng máy vì Ubuntu có thể dùng các gói triển khai cron khác nhau. Xem [Ubuntu: định dạng crontab](https://manpages.ubuntu.com/manpages/noble/man5/crontab.5.html).

Redirect `>>file 2>&1` nối stdout vào tệp rồi đưa stderr tới cùng đích. Đảo thứ tự thành `2>&1 >>file` có thể để stderr đi ra đích cũ. Shell mở redirect trước khi chạy script, nên lỗi không mở được log có thể khiến script chưa bắt đầu. Cú pháp redirect được mô tả trong [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/bash.pdf).

Lưu ý riêng với phương án cron:

- `TZ=UTC` bên trong script chuẩn hóa timestamp, không tự đổi múi giờ bộ lập lịch.
- Mã `75` vẫn có nghĩa “bỏ qua” theo quy ước script; cron không có `SuccessExitStatus=` như unit trên.
- Không có giới hạn `30s` từ service. Trước khi dùng cho công việc có thể treo, phải thiết kế timeout riêng và kiểm tra việc kết thúc tiến trình con.
- Không giả định email báo lỗi của cron hoạt động nếu chưa cấu hình và kiểm thử đường gửi.
- `cron.log` sẽ tăng kích thước. Chỉ để chạy lâu dài sau khi có cơ chế lưu giữ và xoay log.

## 7. Log có ích phải trả lời được câu hỏi vận hành

Ví dụ định dạng, không phải đầu ra đã chạy:

~~~text
ts=<UTC> job=ops-report run=<id> pid=<pid> level=INFO event=start
ts=<UTC> job=ops-report run=<id> pid=<pid> level=INFO event=published report=latest.txt
ts=<UTC> job=ops-report run=<id> pid=<pid> level=INFO event=end rc=0 elapsed_s=0
~~~

| Bằng chứng | Có thể kết luận gì? |
|---|---|
| Bộ lập lịch đã kích hoạt | Đã có yêu cầu chạy, chưa chắc công việc thành công |
| `event=start` | Đã qua bước khóa và bắt đầu phần công việc |
| `event=skip` | Lần này không tạo dữ liệu mới |
| `event=published` | Đã công bố báo cáo của lần chạy đó |
| `event=end rc=0` | Script kết thúc bình thường theo quy ước |
| Thiếu `event=end` | Cần kiểm tra timeout, tín hiệu, mất điện hoặc đích log |
| `latest.txt` có timestamp cũ | Kết quả không còn mới, dù timer vẫn enabled |

Timestamp trong log dùng UTC, thời lượng dùng chênh lệch giây theo đồng hồ hệ thống. Nếu đồng hồ được điều chỉnh, giá trị `elapsed_s` chỉ có tính chẩn đoán; đo hiệu năng nghiêm ngặt cần đồng hồ monotonic.

Chuỗi `level=ERROR` ở đây là trường văn bản của ứng dụng. Không coi nó tự động trở thành mức ưu tiên ERROR của journal.

### Giữ log mà không làm đầy đĩa

Với phương án systemd, journal đã có cơ chế quản lý dung lượng và xoay tệp. Tuy nhiên, journal có thể lưu tạm trong RAM hoặc lưu bền trên đĩa tùy cấu hình. `SystemMaxUse=`, `RuntimeMaxUse=` và `MaxRetentionSec=` thuộc chính sách journald, không phải hạn mức riêng của `ops-report`. Không thay đổi chúng trên máy dùng chung chỉ để phục vụ bài lab. Xem [journald.conf](https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html).

Với log tệp của cron, một chính sách vận hành cần có:

1. Tần suất kiểm tra/xoay log và giới hạn kích thước.
2. Số bản giữ lại, thời gian lưu và việc nén.
3. Chủ sở hữu, quyền của tệp mới sau xoay.
4. Cách ứng dụng tiếp tục ghi đúng đích sau xoay.
5. Cảnh báo khi gần đầy đĩa hoặc xoay log không thành công.

`logrotate` là công cụ phù hợp cho log tệp. Không coi `size` là cơ chế theo dõi liên tục: nó chỉ được xét lúc logrotate chạy. `copytruncate` có khoảng tranh chấp có thể mất một phần log, nên không chọn mặc định chỉ vì tiện. Trong ví dụ ngắn hạn, có thể quan sát kích thước bằng `du -h "$HOME/.local/state/ops-report/cron.log"`; trước khi vận hành lâu dài cần cấu hình rotation đúng tài khoản và kiểm thử. Tham khảo [Ubuntu: logrotate](https://manpages.ubuntu.com/manpages/noble/man8/logrotate.8.html).

Không dùng thao tác xóa toàn bộ journal hoặc truncate log dùng chung như cách “sửa” lỗi của một job.

## 8. Chẩn đoán theo thứ tự, tránh sửa mò

| Triệu chứng | Kiểm tra đầu tiên | Hướng xử lý |
|---|---|---|
| Chạy tay được, chạy lịch lỗi | Đúng UID, `HOME`, `PATH`, working directory | Tái hiện bằng môi trường rút gọn, dùng đường dẫn rõ ràng |
| `Permission denied` | Quyền thư mục cha, script, state và đích log | Sửa quyền trong phạm vi được phép, không `chmod 777` |
| Không có dòng bắt đầu | Timer/cron có kích hoạt chưa; redirect có mở được không | Tách lỗi bộ lập lịch khỏi lỗi ứng dụng |
| Khóa bận ở mọi lần chạy | Lần cũ còn chạy, con giữ descriptor, hai lịch cùng hoạt động | Xác minh tiến trình và đường chạy trước khi dừng |
| Service báo timeout | Log cuối cùng, giới hạn thời gian, bước đang chờ | Tìm nguyên nhân chậm; không chỉ tăng timeout vô hạn |
| Báo cáo cũ dù không thấy lỗi | Các lần `skip`, lịch bị dừng, log không còn được giữ | Theo dõi độ mới của kết quả |
| Không thấy log journal | Đúng `--user`, tên unit, khoảng thời gian, quyền đọc | Xác nhận đích log và phạm vi truy vấn |
| Thông báo có `^M` hoặc `bad interpreter` | File script có CRLF hay không | Lưu lại LF, kiểm tra shebang |
| Dung lượng tăng mãi | Log tệp, tệp tạm còn sót, rotation chưa chạy | Xử lý chính sách lưu giữ, không xóa khóa đang dùng |

Không xóa lockfile chỉ vì nó cũ. Tuổi của tệp khóa không phải tuổi của tiến trình đang giữ khóa.

## 9. Bài tự thực hành và tiêu chí đối chiếu

### Đề bài

Trên máy Ubuntu được phép thực hành:

1. Tạo script và chạy bằng môi trường rút gọn.
2. Thử hai lần chạy chồng nhau bằng biến giữ 10 giây.
3. Gây lỗi cấu hình bằng giá trị không hợp lệ.
4. Dùng systemd user service và timer để lập lịch cùng script.
5. Tìm log của lần thành công và lần thất bại; đọc timestamp trong báo cáo.
6. Dừng lịch sau khi hoàn thành để không để lại tác vụ nền ngoài ý muốn.

Không cần thay đổi quyền hệ thống, bật lingering, cài gói hoặc cố làm đầy filesystem.

### Tự đối chiếu

- Lần chạy bình thường trả `0` và tạo báo cáo mới.
- Lần thứ hai lúc khóa đang giữ trả `75`, không công bố báo cáo.
- Cấu hình không hợp lệ trả `64`, giữ nguyên báo cáo trước đó.
- Sau khi chủ khóa kết thúc, lần chạy tiếp theo hoạt động mà không cần xóa lockfile.
- Service oneshot chạy xong có thể inactive; log và mã kết thúc mới là bằng chứng.
- Có thể giải thích tại sao “timer enabled” và “dữ liệu còn mới” là hai điều khác nhau.
- Có thể chỉ ra nơi log được giữ, ai đọc được và cơ chế hạn chế tăng dung lượng.

Dừng phương án systemd sau lab:

~~~bash
systemctl --user disable --now ops-report.timer
systemctl --user stop ops-report.service
~~~

Nếu đã chọn cron, dùng `crontab -e` xóa **chỉ dòng ops-report của bài lab**, rồi kiểm tra `crontab -l`. Không dùng `crontab -r` vì có thể xóa các công việc khác.

## Kết luận

Một tác vụ định kỳ đáng tin cậy cần môi trường có thể tái tạo, chính sách xử lý chồng lấn rõ ràng và log liên kết được với kết quả. Đặt khóa ở đúng vùng cần bảo vệ, giữ mã thoát đúng nghĩa và theo dõi độ mới của đầu ra. Bộ lập lịch chỉ là điểm khởi đầu của chuỗi bảo đảm đó.
