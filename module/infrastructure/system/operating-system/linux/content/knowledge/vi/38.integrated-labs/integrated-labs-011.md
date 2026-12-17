# Viết script kiểm tra sức khỏe và thiết lập lịch chạy có nhật ký

## 1. Mục tiêu và phạm vi

Bài thực hành tổng hợp này ghép Bash, thông tin tài nguyên Linux, systemd và nhật ký thành một tác vụ vận hành nhỏ trên Ubuntu. Kết quả cần có là một script kiểm tra được, một lịch chạy quan sát được và bằng chứng để phân biệt “máy vượt ngưỡng” với “bộ kiểm tra không chạy được”.

Sau bài này, bạn có thể:

- Đọc số liệu bộ nhớ và hệ thống tệp bằng công cụ sẵn có trên Ubuntu.
- Quy định ngưỡng, trạng thái, mã thoát và cách xử lý dữ liệu không hợp lệ.
- Tách phần đo khỏi phần lập lịch, dùng user service và user timer.
- Tra lại từng lượt chạy, kiểm tra lịch kế tiếp và dừng tác vụ khi không còn cần.

Chỉ thực hành trên máy Ubuntu của bạn hoặc máy lab được cấp quyền. Script chỉ đọc `/proc/meminfo` và thống kê hệ thống tệp chứa `/`; không quét mạng, gửi dữ liệu, tự sửa lỗi, xóa tệp, cài gói hoặc khởi động lại dịch vụ. Phần triển khai chỉ tạo script và hai unit trong thư mục cá nhân. Các kết quả số ở cuối bài là dữ liệu giả định để tự đối chiếu, không phải kết quả đo một máy thật.

## 2. Đề bài và điều kiện thực hành

### Yêu cầu đầu ra

Xây dựng một tác vụ tên `health-check`, lấy mẫu ba chỉ số:

| Tên trong nhật ký | Ý nghĩa | Nguồn |
|---|---|---|
| `memory_unavailable_pct` | Phần trăm RAM không nằm trong ước lượng `MemAvailable` | `/proc/meminfo` |
| `root_space_pct` | Phần trăm dung lượng đã dùng của hệ thống tệp chứa `/` | GNU `df --output=pcent -- /` |
| `root_inodes_pct` | Phần trăm inode đã dùng của hệ thống tệp chứa `/` | GNU `df --output=ipcent -- /` |

Áp dụng cùng một bộ ngưỡng học tập cho cả ba chỉ số:

| Điều kiện | Trạng thái | Mã thoát toàn lượt nếu đây là mức cao nhất |
|---|---|---|
| Giá trị dưới 80% | `OK` | `0` |
| Từ 80% đến dưới 90% | `WARN` | `1` |
| Từ 90% trở lên | `CRIT` | `2` |
| Không thu thập được hoặc dữ liệu không dùng được | `UNKNOWN` | `3` |

Nếu có bất kỳ phép đo `UNKNOWN`, tổng kết toàn lượt là `UNKNOWN`, nhưng vẫn phải ghi riêng các phép đo thành công. Đây là quy ước của bài, không phải thứ tự mức độ sự cố của Linux.

Tác vụ chạy vào phút `00`, `15`, `30` và `45` mỗi giờ theo giờ địa phương của máy. Mỗi lượt phải có mã nhận diện, thời điểm, ba dòng số liệu và một dòng tổng kết.

### Điều kiện môi trường

- Ubuntu có systemd, Bash, GNU Coreutils và `awk`; `/` nằm trên hệ thống tệp cục bộ.
- Đang đăng nhập bằng tài khoản thường có thư mục home cục bộ và user manager hoạt động. Không chạy các bước bằng `sudo`.
- Dùng các đường dẫn mặc định `~/.config/systemd/user`. Nếu môi trường đã tùy biến `XDG_CONFIG_HOME`, điều chỉnh đường dẫn theo chính sách của môi trường.
- Để dùng phần đọc user journal trong bài, máy phải có lưu journal bền vững và cho tài khoản đọc journal của chính mình. Nếu điều kiện này chưa có, chưa coi mục nhật ký là đạt.

Lệnh kiểm tra môi trường, không thay đổi cấu hình:

```bash
command -v bash awk df date systemctl journalctl systemd-analyze
systemctl --version
systemctl --user list-timers --all --no-pager
date --iso-8601=seconds
```

Nếu gặp `Failed to connect to bus` ở lệnh `--user`, dừng phần lập lịch và kiểm tra phiên đăng nhập. Container tối giản hoặc WSL chưa bật systemd không đáp ứng mặc nhiên điều kiện của bài. Không tự đặt `DBUS_SESSION_BUS_ADDRESS` tùy tiện để che lỗi.

## 3. Chọn phép đo và hợp đồng đầu ra

### Bộ nhớ: không đồng nhất cache với thiếu RAM

`MemAvailable` là ước lượng bộ nhớ có thể dành cho ứng dụng mới mà chưa phải swap. Vì vậy bài dùng chỉ số:

```text
memory_unavailable_pct
  = floor(100 × (MemTotal - MemAvailable) / MemTotal)
```

Đây là chỉ báo đơn giản cho lab, không phải phép đo đầy đủ áp lực bộ nhớ. Nó không bằng `100 - MemFree%` và không thay thế việc xem swap, OOM hoặc Pressure Stall Information khi chẩn đoán sâu. Ý nghĩa các trường được mô tả trong [tài liệu /proc của Linux kernel](https://docs.kernel.org/filesystems/proc.html).

### Dung lượng và inode là hai giới hạn khác nhau

Một hệ thống tệp có thể còn dung lượng nhưng không tạo được tệp mới vì thiếu inode. Bài đọc hai cột riêng của GNU `df`, bỏ ký hiệu `%` rồi phân loại. Không phân tích bảng `df -h` theo vị trí tên thiết bị hoặc mount point, và không ghép `--output` với `-P` hay `-i`. Các trường `pcent` và `ipcent` có trong [tài liệu GNU Coreutils, mục df](https://www.gnu.org/software/coreutils/manual/coreutils.pdf#page=158).

Chỉ đo hệ thống tệp chứa `/`. Nếu `/var` hoặc `/home` là phân vùng riêng, kết quả này không mô tả chúng. Ngưỡng 80/90 là quyết định cho bài học, cần hiệu chỉnh theo tải và dung lượng thực khi vận hành.

### Luồng thực hiện

```text
health-check.timer
       |
       v
health-check.service
       |
       v
health-check.sh
       +-- đọc bộ nhớ
       +-- đọc dung lượng /
       +-- đọc inode /
       +-- ghi từng kết quả và summary -> stdout/stderr -> journal
       +-- trả mã thoát 0, 1, 2 hoặc 3
```

Log dùng dạng văn bản `key=value`. Các khóa nằm trong nội dung dòng log, không tự trở thành trường journal như `PRIORITY`. Vì thế tìm `status=CRIT` trong nội dung, không giả định `journalctl -p crit` sẽ lọc được các dòng đó.

## 4. Viết script kiểm tra

Tạo thư mục bằng tài khoản thường:

```bash
umask 077
mkdir -p "$HOME/.local/bin" "$HOME/.config/systemd/user"
```

Lưu nội dung sau vào `~/.local/bin/health-check.sh`, dùng UTF-8 và xuống dòng LF. Nếu các tên tệp của bài đã tồn tại, kiểm tra và sao lưu trước, không ghi đè công việc khác.

```bash
#!/bin/bash
set -u
set -o pipefail

export PATH=/usr/bin:/bin
export LC_ALL=C

WARN_PCT=80
CRIT_PCT=90
overall=0
has_unknown=0

# Thiếu công cụ là lỗi của bộ kiểm tra, không phải máy đang khỏe.
for tool in awk df date; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        printf 'status=UNKNOWN reason=missing_command command=%s\n' "$tool" >&2
        exit 3
    fi
done

run_id="$(date -u +%Y%m%dT%H%M%SZ)-$$"

emit() {
    printf 'time=%s run=%s check=%s value=%s status=%s\n' \
        "$(date --iso-8601=seconds)" "$run_id" "$1" "$2" "$3"
}

unknown() {
    emit "$1" NA UNKNOWN
    has_unknown=1
}

record_pct() {
    local check="$1" raw="$2" value code label

    # Chặn chuỗi rỗng, dấu "-", số âm và đầu ra không phải số.
    if [[ ! "$raw" =~ ^[0-9]{1,3}$ ]]; then
        unknown "$check"
        return
    fi

    value=$((10#$raw))
    code=0
    label=OK
    if (( value >= CRIT_PCT )); then
        code=2
        label=CRIT
    elif (( value >= WARN_PCT )); then
        code=1
        label=WARN
    fi

    emit "$check" "$value" "$label"
    if (( code > overall )); then
        overall=$code
    fi
}

probe_df() {
    local check="$1" field="$2" value

    if value=$(
        df --output="$field" -- / |
        awk '
            NR == 2 {
                gsub(/[[:space:]%]/, "")
                print
                found = 1
            }
            END { if (!found) exit 1 }
        '
    ); then
        record_pct "$check" "$value"
    else
        unknown "$check"
    fi
}

if memory_pct=$(
    awk '
        $1 == "MemTotal:" {
            total = $2
            have_total = ($2 ~ /^[0-9]+$/)
        }
        $1 == "MemAvailable:" {
            available = $2
            have_available = ($2 ~ /^[0-9]+$/)
        }
        END {
            if (!have_total || !have_available || total <= 0 ||
                available < 0 || available > total) exit 1
            printf "%d\n", 100 * (total - available) / total
        }
    ' /proc/meminfo
); then
    record_pct memory_unavailable_pct "$memory_pct"
else
    unknown memory_unavailable_pct
fi

probe_df root_space_pct pcent
probe_df root_inodes_pct ipcent

if (( has_unknown )); then
    emit summary 3 UNKNOWN
    exit 3
fi

labels=(OK WARN CRIT)
emit summary "$overall" "${labels[$overall]}"
exit "$overall"
```

### Các điểm cần hiểu trong script

- `PATH` được đặt rõ, `LC_ALL=C` giúp đầu ra công cụ có định dạng ổn định.
- `pipefail` làm pipeline báo lỗi cả khi `df` lỗi nhưng `awk` vẫn kết thúc bình thường. Bài xử lý lỗi đo bằng `if` thay vì bật `set -e` rồi thoát ngay, để còn thu thập các chỉ số khác. Xem [Bash Reference Manual, phần Set Builtin](https://www.gnu.org/software/bash/manual/bash.pdf?from=20423#page=80).
- `10#` buộc Bash hiểu số theo cơ số 10; dữ liệu đã qua kiểm tra mẫu trước khi tính toán.
- Hàm cập nhật trạng thái chạy trong shell chính. Không đặt cả hàm `probe_df` vào command substitution vì thay đổi `overall` trong subshell sẽ không truyền về.
- Dấu `-` ở đầu ra inode của hệ thống tệp không hỗ trợ thống kê được ghi là `UNKNOWN`, không đổi thành số 0.
- Giá trị phần trăm dung lượng trên 100, nếu hệ thống tệp báo như vậy, vẫn vượt ngưỡng `CRIT`; mẫu nhận số nguyên tối đa ba chữ số.
- Script không giữ trạng thái giữa các lượt. `run` giúp gom các dòng cùng lượt, còn `summary.value` là mã kết quả, không phải phần trăm.

Cấp quyền và kiểm tra cú pháp trước khi chạy thử:

```bash
chmod 700 "$HOME/.local/bin/health-check.sh"
bash -n "$HOME/.local/bin/health-check.sh"
```

`bash -n` chỉ kiểm tra cú pháp. Nó không xác minh công thức, quyền đọc hoặc kết quả thực tế.

Chạy một lần trong terminal ở máy lab:

```bash
"$HOME/.local/bin/health-check.sh"
rc=$?
printf 'health_check_exit=%s\n' "$rc"
```

Phải giữ `$?` ngay sau script. Nếu chạy thêm `echo` hoặc `date` trước khi giữ lại, bạn sẽ lấy mã của lệnh khác. Chạy trực tiếp như trên chỉ in ra terminal; muốn kiểm tra đường đi vào journal, chạy qua service ở phần tiếp theo.

## 5. Tạo user service và timer

User unit nằm trong `~/.config/systemd/user`. Trong user manager, `%h` là home của tài khoản đang chạy manager. Không thay bằng `~` trong `ExecStart`. Cơ chế tìm unit và specifier được mô tả ở [systemd.unit](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html).

### Service: chạy một lượt rồi kết thúc

Lưu thành `~/.config/systemd/user/health-check.service`:

```ini
[Unit]
Description=Local read-only health sample

[Service]
Type=oneshot
ExecStart="%h/.local/bin/health-check.sh"
TimeoutStartSec=30s
SuccessExitStatus=1 2
StandardOutput=journal
StandardError=journal
SyslogIdentifier=health-check
```

`Type=oneshot` phù hợp với tác vụ kết thúc sau một lượt. `SuccessExitStatus=1 2` quy ước WARN/CRIT là kết thúc có chủ đích, còn `3` là lỗi thu thập. Do đó service thành công không có nghĩa mọi chỉ số đều OK. Không thêm `RemainAfterExit=yes` hoặc vòng tự khởi động lại. Xem [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html).

`StandardOutput` và `StandardError` đưa hai luồng vào journal; lỗi gốc từ `awk` hoặc `df` cũng được giữ lại. `TimeoutStartSec` giới hạn thời gian chạy của service, nhưng không áp dụng khi tự gọi script ngoài systemd. Xem [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html).

### Timer: lịch theo đồng hồ

Lưu thành `~/.config/systemd/user/health-check.timer`:

```ini
[Unit]
Description=Sample local health every quarter hour

[Timer]
OnCalendar=*-*-* *:00,15,30,45:00
Persistent=true
AccuracySec=30s
Unit=health-check.service

[Install]
WantedBy=timers.target
```

Biểu thức chọn bốn phút trong mỗi giờ, dùng múi giờ địa phương. Kiểm tra cách diễn giải bằng:

```bash
systemd-analyze calendar '*-*-* *:00,15,30,45:00'
```

Cú pháp danh sách và múi giờ nằm trong [systemd.time](https://www.freedesktop.org/software/systemd/man/latest/systemd.time.html).

`Persistent=true` cho phép chạy bù một lượt khi kích hoạt lại sau khi bỏ lỡ lịch; không phát lại từng mẫu đã mất. `AccuracySec` cho phép gom lịch trong cửa sổ 30 giây, không bảo đảm thời gian thực. Nếu cùng service đang chạy, timer không tạo thêm bản sao. Xem [systemd.timer](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html).

Không cần khóa tệp cho đường chạy duy nhất qua service này. Nếu về sau bổ sung cron hoặc gọi script trực tiếp đồng thời, đặc tính chống chạy chồng đó không còn bao phủ các đường chạy khác. Trong bài chỉ bật một bộ lập lịch.

### Giới hạn của user timer

User timer phụ thuộc vòng đời user manager. Không có lingering thì không được mặc định coi nó luôn chạy sau khi đăng xuất. `Persistent=true` không tự bật máy hoặc tự giữ user manager sống.

Có thể đọc trạng thái bằng:

```bash
loginctl show-user "$USER" -p Linger
```

Lingering cho phép user manager tồn tại ngoài phiên đăng nhập, nhưng thay đổi đó nằm ngoài lab này. Nhu cầu theo dõi máy chủ liên tục cần thống nhất với quản trị viên về user lingering hoặc system service dùng tài khoản chuyên dụng. Xem [loginctl](https://www.freedesktop.org/software/systemd/man/latest/loginctl.html).

## 6. Nạp cấu hình, chạy qua service và bật lịch

Kiểm tra hai unit trước, không bỏ qua cảnh báo liên quan đến các tệp vừa tạo:

```bash
systemd-analyze --user verify \
  "$HOME/.config/systemd/user/health-check.service" \
  "$HOME/.config/systemd/user/health-check.timer"
```

`verify` và `calendar` là công cụ kiểm tra cấu hình, không chứng minh các phép đo sẽ thành công. Xem [systemd-analyze](https://www.freedesktop.org/software/systemd/man/latest/systemd-analyze.html).

Sau đó nạp và chạy thử qua service:

```bash
systemctl --user daemon-reload
systemctl --user start health-check.service
systemctl --user show health-check.service \
  -p Result -p ExecMainCode -p ExecMainStatus
journalctl --user -u health-check.service -n 30 --no-pager -o short-iso
```

Chỉ bật lịch khi đã xem được các dòng đo và dòng `summary`:

```bash
systemctl --user enable --now health-check.timer
systemctl --user list-timers --all health-check.timer --no-pager
```

Đọc cột `NEXT`, `LAST` và `ACTIVATES`, rồi đối chiếu với giờ máy. `enable --now` vừa lưu việc kích hoạt vừa bắt đầu timer ngay; nó không thay thế việc kiểm tra kết quả service. Các lệnh quản lý này được mô tả trong [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Một oneshot hoàn tất thường trở lại `inactive (dead)`. Đừng dùng riêng `is-active health-check.service` làm tiêu chí đạt. Xem `ExecMainStatus` cùng dòng tổng kết; timer mới là unit cần ở trạng thái chờ lịch.

Khi đổi nội dung unit, chạy lại `daemon-reload`; nếu đổi timer đang hoạt động, khởi động lại đúng timer để áp dụng lịch:

```bash
systemctl --user daemon-reload
systemctl --user restart health-check.timer
systemctl --user list-timers --all health-check.timer --no-pager
```

Chỉ thay nội dung script thì lượt tiếp theo sẽ đọc phiên bản mới; vẫn cần kiểm tra cú pháp và chạy thử trước.

## 7. Đọc và giữ nhật ký

Lấy các lượt gần đây, bao gồm lỗi công cụ:

```bash
journalctl --user -u health-check.service \
  --since '1 hour ago' --no-pager -o cat
```

Lọc các dòng tổng kết:

```bash
journalctl --user -u health-check.service \
  --since '1 hour ago' --no-pager -o cat |
grep 'check=summary '
```

`journalctl --user` cần journal bền vững. Không có kết quả không đồng nghĩa không có cảnh báo; phải kiểm tra service có chạy và tài khoản có đọc được log hay không. Xem [journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

Chính sách `Storage` quyết định lưu tạm hay lưu bền vững. Giữ log qua reboot còn phụ thuộc cấu hình và hạn mức lưu trữ của máy; không có cam kết lưu mãi. Bài không thay cấu hình journald, không mở quyền toàn bộ journal và không vacuum log hệ thống. Nếu thiếu điều kiện, đề nghị quản trị viên xác nhận chính sách lưu và quyền đọc trước khi nghiệm thu. Xem [journald.conf](https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html).

Đối với bài này, một lượt bình thường có bốn dòng do script phát ra. Journal có thể có thêm dòng systemd thông báo bắt đầu/kết thúc. Một lượt lỗi trước khi đủ công cụ hoặc bị timeout có thể không có đủ bốn dòng; đó là bằng chứng cần điều tra, không phải lượt OK.

Không ghi token, mật khẩu hoặc nội dung tệp người dùng vào log. Trước khi chia sẻ log, kiểm tra tên tài khoản, hostname và đường dẫn do thông báo lỗi công cụ đưa vào.

## 8. Ví dụ xuyên suốt: tự tính rồi đối chiếu

### Đề tình huống

Máy Ubuntu lab có các dữ kiện giả định của một lượt lấy mẫu:

```text
MemTotal:       8000000 kB
MemAvailable:  1200000 kB

df pcent của /:  92%
df ipcent của /: 41%
```

Giả sử mọi phép đo đọc thành công, cùng dùng ngưỡng ở phần 2. Hãy xác định:

1. Giá trị `memory_unavailable_pct` và trạng thái của từng chỉ số.
2. Dòng tổng kết và mã thoát của script.
3. Cách diễn giải nếu service ghi `Result=success` và `ExecMainStatus=2`.
4. Bằng chứng cho thấy lịch tự chạy, thay vì chỉ có một lượt gọi thủ công.

Không tạo tệp lớn hay gây thiếu RAM để làm xuất hiện cảnh báo. Bài toán này giải bằng dữ liệu cho sẵn.

### Phần tự đối chiếu

Bộ nhớ:

```text
floor(100 × (8000000 - 1200000) / 8000000) = 85
```

Kết quả lần lượt là `WARN`, `CRIT` và `OK`; toàn lượt `CRIT`, mã thoát `2`.

Phần nội dung log minh họa có thể là:

```text
time=2026-01-15T09:00:04+07:00 run=20260115T020004Z-4242 check=memory_unavailable_pct value=85 status=WARN
time=2026-01-15T09:00:04+07:00 run=20260115T020004Z-4242 check=root_space_pct value=92 status=CRIT
time=2026-01-15T09:00:04+07:00 run=20260115T020004Z-4242 check=root_inodes_pct value=41 status=OK
time=2026-01-15T09:00:04+07:00 run=20260115T020004Z-4242 check=summary value=2 status=CRIT
```

Hai cách ghi thời gian trong `time` và `run` cùng chỉ một thời điểm: `time` có offset địa phương, phần thời gian của `run` dùng UTC. PID chỉ là phần phân biệt lượt trong ví dụ.

`Result=success` hợp lý vì service chấp nhận mã `2`. Nó nói script kết thúc theo hợp đồng, còn `status=CRIT` cho biết số liệu vượt ngưỡng. Không kết luận hệ thống khỏe từ riêng trạng thái unit.

Để chứng minh lịch, cần có cả `NEXT/LAST` của timer và ít nhất một lượt mới trong journal sau mốc lịch, không do bạn gọi `start`. Hai lượt có `run` khác nhau và thời gian phù hợp là bằng chứng tốt hơn ảnh chụp `enabled`.

Tự suy luận thêm trên cùng ca: nếu phép đọc inode không dùng được, dòng inode sẽ là `value=NA status=UNKNOWN` và summary đổi thành `value=3 status=UNKNOWN`. Dòng dung lượng `92 CRIT` vẫn còn để không mất dấu hiệu quan trọng.

## 9. Kiểm tra biên và chẩn đoán

Kiểm tra logic phân loại trên giấy, không thay dữ liệu hệ thống:

| Dữ liệu của một phép đo | Kết quả mong đợi |
|---|---|
| `79` | `OK` |
| `80`, `89` | `WARN` |
| `90`, `100` | `CRIT` |
| Chuỗi rỗng, `-`, `abc` | `UNKNOWN` |
| Một phép đo UNKNOWN, hai phép đo hợp lệ | Ghi đủ chi tiết đã có, summary UNKNOWN, thoát 3 |

Khi có lỗi, kiểm tra theo thứ tự: **phiên user manager → đường dẫn và quyền → cấu hình unit → mã kết thúc → log phép đo → lịch**.

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Chạy terminal được nhưng service lỗi | Shebang, quyền thực thi, LF thay vì CRLF, đường dẫn `ExecStart` và lỗi cụ thể trong journal |
| Dung lượng là UNKNOWN | Chạy lại đúng câu lệnh đọc của bài để xem stderr; không đổi dữ liệu thiếu thành 0 |
| Bộ nhớ là UNKNOWN | Có đủ `MemTotal`, `MemAvailable` và giá trị hợp lệ không; môi trường có đúng Ubuntu/kernel dự kiến không |
| Không thấy user journal | Điều kiện lưu bền vững, quyền đọc và thời gian truy vấn; chưa nghiệm thu chỉ vì script chạy được |
| Timer enabled nhưng không có lượt mới | Timer có đang active không, user manager còn sống không, giờ máy và NEXT là gì |
| Service vừa chạy xong đã inactive | Đọc summary và mã thoát; oneshot không cần ở trạng thái running liên tục |
| Có log bắt đầu nhưng thiếu summary | Timeout, tiến trình bị dừng hoặc lỗi script ngoài nhánh đã xử lý; không đánh dấu OK |

Trong container bị giới hạn RAM bằng cgroup, `/proc/meminfo` có thể không phản ánh giới hạn mà ứng dụng được phép dùng. Khi đó phải thiết kế phép đo theo phạm vi cgroup trước khi dùng vào vận hành. Bài này không nhằm theo dõi container hoặc sức khỏe ứng dụng, mạng, phần cứng và toàn bộ dịch vụ của máy.

## 10. Tiêu chí nghiệm thu và dừng lab

Chỉ coi hoàn thành khi có đủ:

- Script có quyền phù hợp, kiểm tra cú pháp đạt và không có hành động tự sửa hệ thống.
- Một lượt qua service có giá trị, trạng thái, mã `run`, summary và mã thoát khớp nhau.
- Trường hợp không thu thập được dữ liệu không bị biến thành OK.
- Timer có lịch kế tiếp đúng, cùng bằng chứng ít nhất một lượt tự chạy.
- Tài khoản đọc được journal cần thiết; đã hiểu giới hạn giữ log và vòng đời user manager.
- Không cài đồng thời cron cho cùng script và không nhầm trạng thái service với sức khỏe tài nguyên.

Dừng lịch và lượt đang chạy của riêng bài:

```bash
systemctl --user disable --now health-check.timer
systemctl --user stop health-check.service
systemctl --user list-timers --all health-check.timer --no-pager
```

Có thể giữ ba tệp để tham khảo. Nếu muốn gỡ, chỉ xóa đúng script và hai unit đã tạo sau khi chắc chắn không thuộc công việc khác, rồi chạy `systemctl --user daemon-reload`. Không xóa journal chung hoặc thư mục `~/.config/systemd/user`.

Điểm cốt lõi của bài là quan sát được cả tài nguyên và bộ kiểm tra. Một lịch đã bật nhưng không có mẫu mới, hoặc một script thoát thành công nhưng số liệu CRIT, đều cần được diễn giải đúng trước khi đưa tác vụ vào vận hành.
