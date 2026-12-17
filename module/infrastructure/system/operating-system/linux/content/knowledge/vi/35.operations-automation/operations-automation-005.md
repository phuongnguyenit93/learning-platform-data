# Tự động kiểm tra dung lượng, dịch vụ và thời hạn chứng chỉ

## Mục tiêu và phạm vi

Trong vận hành Linux, một lệnh kiểm tra đúng chưa đủ: nó phải chạy đều, phân biệt sự cố với lỗi thu thập và để lại kết quả có thể hành động. Bài này xây dựng một bộ kiểm tra nhỏ trên Ubuntu dùng systemd, chỉ đọc trạng thái cục bộ của máy bạn được phép quản trị.

Sau bài học, bạn có thể:

- Theo dõi dung lượng khối dữ liệu và inode của một filesystem.
- Kiểm tra một daemon theo trạng thái mong đợi, thay vì chỉ tìm tên tiến trình.
- Cảnh báo trước hạn `notAfter` của chứng chỉ X.509.
- Lập lịch, đọc nhật ký và nhận ra khi chính bộ kiểm tra ngừng chạy.

Ví dụ không tự xóa dữ liệu, khởi động lại dịch vụ, gia hạn chứng chỉ hay liên hệ hệ thống bên ngoài. Đây là ba phép đo trên một máy, không phải hệ thống giám sát đầy đủ. Máy Ubuntu phải đang chạy systemd làm PID 1; container tối giản hoặc WSL chưa bật systemd cần môi trường thực hành khác.

## 1. Xác định hợp đồng kiểm tra

Trước khi viết script, ghi rõ đối tượng, kỳ vọng và người xử lý. Ngưỡng dưới đây là lựa chọn cho bài thực hành, không phải mặc định bắt buộc của Linux.

| Đối tượng | OK | WARN | CRIT |
|---|---|---|---|
| Dung lượng dữ liệu | Dưới 85% đã dùng | Từ 85% đến dưới 95% | Từ 95% |
| Inode | Dưới 85% đã dùng | Từ 85% đến dưới 95% | Từ 95% |
| Daemon liên tục | `active/running` | Đang chuyển trạng thái | `inactive` hoặc `failed` |
| Chứng chỉ | Còn hơn 30 ngày | Còn hơn 7 ngày, không quá 30 ngày | Còn không quá 7 ngày, kể cả đã hết hạn |

Mỗi ngày trong phép tính chứng chỉ là 86.400 giây. Các mốc được so bằng giây trước khi làm tròn, tránh biến “còn 7 ngày 23 giờ” thành “còn 7 ngày”.

Bổ sung `UNKNOWN` khi không lấy được dữ liệu đáng tin cậy: thiếu công cụ, thiếu quyền, không đọc được chứng chỉ, sai định dạng hoặc lệnh bị timeout. Không được biến trường hợp này thành `OK`.

Quy ước mã thoát riêng của script:

| Mã | Nhãn | Ý nghĩa |
|---|---|---|
| 0 | OK | Các phép kiểm tra đều đạt |
| 1 | WARN | Có cảnh báo, chưa có CRIT hoặc UNKNOWN |
| 2 | CRIT | Có ít nhất một sự cố nghiêm trọng |
| 3 | UNKNOWN | Chưa có CRIT nhưng có phép đo không xác định |

Khi có nhiều kết quả, ưu tiên tổng hợp là `CRIT > UNKNOWN > WARN > OK`, không phải lấy mã số lớn nhất. Vẫn ghi từng dòng để một CRIT không che mất lỗi thu thập khác.

## 2. Hiểu ba tín hiệu trước khi tự động hóa

### 2.1. Dung lượng dữ liệu và inode

Xem thủ công:

```bash
df -h -- /
df -i -- /
df --output=pcent -- /
df --output=ipcent -- /
```

`df` báo filesystem chứa đường dẫn được chỉ định. `pcent` là phần trăm khối đã dùng; `ipcent` là phần trăm inode đã dùng. Khi dùng `--output`, không kết hợp với `-i`, `-P` hoặc `-T`. Script nên chọn cột rõ ràng thay vì phân tích bảng `df -h` dành cho người đọc. [GNU Coreutils: hướng dẫn df](https://www.gnu.org/software/coreutils/manual/html_node/df-invocation.html).

Một filesystem có thể còn nhiều GB nhưng hết inode do quá nhiều tệp nhỏ. Ngược lại, một số filesystem không cung cấp số liệu inode theo mô hình này; dấu `-` phải được xử lý là không đo được, không ép thành số 0.

Đường dẫn tồn tại không chứng minh volume mong đợi đã mount. Nếu `/srv/data` mất mount, `df /srv/data` có thể báo filesystem cha, tạo cảm giác an toàn giả. Dùng `findmnt --mountpoint` khi đối tượng phải là mountpoint chính xác; `--target` tìm filesystem chứa một đường dẫn. [Tài liệu findmnt của util-linux](https://github.com/util-linux/util-linux/blob/master/misc-utils/findmnt.8.adoc).

Ở ví dụ, chỉ kiểm tra mountpoint `/`. Muốn giám sát `/var` riêng, trước hết xác nhận nó thật sự là mountpoint; không tự xem mọi thư mục là một phân vùng độc lập. Với volume quan trọng, cần đối chiếu thêm nguồn hoặc UUID mong đợi, vì “có mount” chưa chứng minh “đúng volume”.

### 2.2. Dịch vụ phải có trạng thái mong đợi

```bash
systemctl show cron.service \
  --property=LoadState,ActiveState,SubState
systemctl is-enabled cron.service
```

`enabled` nói về cấu hình kích hoạt, không chứng minh dịch vụ đang chạy. `systemctl status` phù hợp cho người đọc; `systemctl show` cung cấp thuộc tính để script xử lý. Phân biệt `LoadState`, `ActiveState` và `SubState` để không coi unit không tồn tại là daemon đã dừng. [systemctl: truy vấn trạng thái và thuộc tính](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Ví dụ chọn `cron.service` với giả định đã cài và phải chạy liên tục. Nếu máy không dùng cron, thay bằng một daemon thực sự cần giám sát, không cài hoặc bật cron chỉ để làm kết quả xanh.

Không áp dụng nguyên chính sách này cho:

- `Type=oneshot`: chạy xong rồi `inactive` có thể hoàn toàn đúng.
- Dịch vụ socket-activated: socket chờ kết nối có thể là đối tượng phù hợp hơn.
- Dịch vụ được chủ động dừng trong bảo trì.

Ngay cả `active/running` cũng chỉ chứng minh trạng thái tiến trình, chưa chứng minh ứng dụng đáp ứng đúng. Kiểm tra nghiệp vụ là lớp riêng, cần điểm kiểm tra và quyền truy cập phù hợp.

### 2.3. Thời hạn chứng chỉ không đồng nghĩa TLS hợp lệ

Với tệp chứng chỉ công khai của dịch vụ do bạn quản trị:

```bash
openssl x509 -in /etc/opscheck/site.pem -noout -dates
openssl x509 -in /etc/opscheck/site.pem -noout \
  -checkend $((30 * 86400))
printf 'openssl_exit=%s\n' "$?"
```

`-checkend` dùng đơn vị giây và trả mã khác 0 nếu chứng chỉ sẽ hết hạn trong khoảng đó. Tuy nhiên lỗi đọc hoặc phân tích cũng là thất bại; không thể gọi mọi mã khác 0 là “sắp hết hạn”. `-enddate` in `notAfter`. [OpenSSL x509: thời gian và kiểm tra hạn](https://docs.openssl.org/3.0/man1/openssl-x509/).

Script bên dưới lấy `notAfter`, chuyển thành Unix timestamp rồi tính:

```text
remaining_seconds = expiry_timestamp - current_timestamp
```

Các giới hạn cần nhớ:

- Đồng hồ máy sai làm kết quả sai. Kiểm tra `timedatectl status` và dịch vụ đồng bộ thời gian đang dùng.
- Kiểm tra tệp cục bộ không chứng minh endpoint đang phục vụ đúng tệp đó. Ứng dụng có thể vẫn giữ chứng chỉ cũ trong bộ nhớ.
- Đây không phải xác minh chuỗi CA, hostname, thu hồi hay `notBefore`.
- Tệp chứa nhiều chứng chỉ không được kiểm tra toàn bộ bởi ví dụ này. Chọn đúng chứng chỉ leaf; theo dõi các chứng chỉ trung gian riêng nếu cần.
- Chỉ cần chứng chỉ công khai, không cần đọc private key. Không nới quyền toàn bộ thư mục khóa để script chạy được.

## 3. Một script tập trung, chỉ đọc

Giả định thực hành:

- Ubuntu có Bash, GNU Coreutils, awk, util-linux, systemctl và OpenSSL.
- `/` là mountpoint cần theo dõi.
- `cron.service` là daemon liên tục đã được chọn.
- `/etc/opscheck/site.pem` là tệp PEM công khai, một chứng chỉ, đọc được bởi tài khoản chạy bộ kiểm tra.

Lưu phần sau thành `ops-healthcheck` bằng UTF-8 với xuống dòng LF. Ba hằng số đầu là cấu hình cần rà soát trước khi cài.

```bash
#!/bin/bash
set -u
set -o pipefail
export LC_ALL=C
export PATH=/usr/sbin:/usr/bin:/sbin:/bin

MOUNT='/'
UNIT='cron.service'
CERT='/etc/opscheck/site.pem'
overall=0
labels=(OK WARN CRIT UNKNOWN)

emit() {
    local code=$1 check=$2 message=$3
    printf '%s level=%s check=%s %s\n' \
        "$(date -u +%FT%TZ)" "${labels[$code]}" "$check" "$message"
    if (( code == 2 || overall == 2 )); then
        overall=2
    elif (( code == 3 || overall == 3 )); then
        overall=3
    elif (( code == 1 || overall == 1 )); then
        overall=1
    fi
}

# Không phụ thuộc PATH hoặc alias của phiên đăng nhập.
for tool in date df awk timeout findmnt systemctl openssl; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        printf 'level=UNKNOWN check=dependency missing=%s\n' "$tool"
        exit 3
    fi
done

check_percent() {
    local field=$1 name=$2 raw value
    if ! raw=$(timeout -k 1s 5s df --output="$field" \
        -- "$MOUNT" 2>/dev/null); then
        emit 3 "$name" "cannot_read mount=$MOUNT"
        return
    fi
    value=$(printf '%s\n' "$raw" |
        awk 'NR==2 {gsub(/[[:space:]%]/, ""); print}')
    if [[ ! $value =~ ^[0-9]{1,3}$ ]]; then
        emit 3 "$name" "invalid_percent mount=$MOUNT"
        return
    fi
    value=$((10#$value))
    if (( value >= 95 )); then
        emit 2 "$name" "mount=$MOUNT used_pct=$value"
    elif (( value >= 85 )); then
        emit 1 "$name" "mount=$MOUNT used_pct=$value"
    else
        emit 0 "$name" "mount=$MOUNT used_pct=$value"
    fi
}

if timeout -k 1s 5s findmnt --noheadings --raw \
    --output TARGET --mountpoint "$MOUNT" >/dev/null 2>&1; then
    check_percent pcent disk
    check_percent ipcent inode
else
    # findmnt thất bại chưa đủ để phân biệt mất mount với lỗi truy vấn.
    emit 3 mount "cannot_confirm_expected_mount=$MOUNT"
fi

if props=$(timeout -k 1s 5s systemctl show "$UNIT" \
    --property=LoadState,ActiveState,SubState 2>/dev/null); then
    load='' active='' sub=''
    while IFS='=' read -r key value; do
        case "$key" in
            LoadState) load=$value ;;
            ActiveState) active=$value ;;
            SubState) sub=$value ;;
        esac
    done <<< "$props"
    case "$load:$active:$sub" in
        loaded:active:running)
            emit 0 service "unit=$UNIT state=$active/$sub" ;;
        loaded:inactive:*|loaded:failed:*)
            emit 2 service "unit=$UNIT state=$active/$sub" ;;
        loaded:activating:*|loaded:deactivating:*|loaded:reloading:*)
            emit 1 service "unit=$UNIT state=$active/$sub" ;;
        *)
            emit 3 service "unit=$UNIT load=$load state=$active/$sub" ;;
    esac
else
    emit 3 service "cannot_query unit=$UNIT"
fi

if [[ ! -f "$CERT" || ! -r "$CERT" ]]; then
    emit 3 certificate "not_readable_regular_file=$CERT"
elif endline=$(timeout -k 1s 5s openssl x509 -in "$CERT" \
    -noout -enddate 2>/dev/null) &&
    expires=$(date -u -d "${endline#notAfter=}" +%s 2>/dev/null); then
    now=$(date -u +%s)
    remaining=$((expires - now))
    if (( remaining <= 0 )); then
        emit 2 certificate "expired file=$CERT remaining_s=$remaining"
    elif (( remaining <= 7 * 86400 )); then
        emit 2 certificate "renew_urgent file=$CERT remaining_s=$remaining"
    elif (( remaining <= 30 * 86400 )); then
        emit 1 certificate "renew_plan file=$CERT remaining_s=$remaining"
    else
        emit 0 certificate "file=$CERT remaining_s=$remaining"
    fi
else
    emit 3 certificate "cannot_parse_expiry file=$CERT"
fi

printf '%s level=%s check=summary exit=%s\n' \
    "$(date -u +%FT%TZ)" "${labels[$overall]}" "$overall"
exit "$overall"
```

Điểm thiết kế cần hiểu:

1. Không dùng `set -e` để dừng ngay khi một phép đo thất bại. Nhánh lỗi được xử lý tường minh, các đối tượng còn lại vẫn được kiểm tra.
2. Chỉ chuyển phần trăm thành số sau khi xác thực. Giá trị trống hoặc `-` không biến thành 0%.
3. Mọi dữ liệu thu từ lệnh là dữ liệu, không dùng `eval` để chạy nó.
4. Giới hạn thời gian từng truy vấn; `timeout -k 1s 5s` gửi tín hiệu kết thúc khi hết 5 giây và có bước cưỡng chế sau đó. Mã thất bại thu thập được xếp UNKNOWN. [GNU Coreutils: timeout](https://github.com/coreutils/coreutils/blob/master/src/timeout.c).
5. Log có thời gian UTC, nhãn, đối tượng và số đo. Không chứa khóa riêng hoặc thông tin xác thực.

Ví dụ đầu ra minh họa, không phải kết quả đo một máy thật:

```text
2026-01-10T09:00:00Z level=OK check=disk mount=/ used_pct=42
2026-01-10T09:00:00Z level=OK check=inode mount=/ used_pct=8
2026-01-10T09:00:00Z level=OK check=service unit=cron.service state=active/running
2026-01-10T09:00:00Z level=WARN check=certificate renew_plan file=/etc/opscheck/site.pem remaining_s=1728000
2026-01-10T09:00:00Z level=WARN check=summary exit=1
```

## 4. Cài và chạy dưới systemd

### 4.1. Chuẩn bị tệp có quyền tối thiểu

Chỉ làm phần cài đặt trên máy được phép quản trị, sau khi kiểm tra các đường dẫn đích chưa chứa cấu hình khác cần giữ.

```bash
bash -n ./ops-healthcheck
sudo install -o root -g root -m 0755 \
  ./ops-healthcheck /usr/local/sbin/ops-healthcheck
sudo install -d -o root -g root -m 0755 /etc/opscheck
```

Đặt đúng **chứng chỉ công khai** vào `/etc/opscheck/site.pem`, chủ sở hữu root, mode `0644`. Không đặt private key vào tệp này. Nếu nguồn là thư mục quản lý chứng chỉ bị giới hạn quyền, dùng một bản xuất công khai được cập nhật cùng quy trình gia hạn; bản sao bỏ quên sẽ cảnh báo sai.

Chạy script bằng tài khoản thường có quyền đọc chứng chỉ:

```bash
/usr/local/sbin/ops-healthcheck
rc=$?
printf 'healthcheck_exit=%s\n' "$rc"
```

Không chạy mọi thứ bằng root chỉ vì một lần gặp lỗi quyền. Script và cấu hình phải do quản trị viên sở hữu, không cho tài khoản chạy kiểm tra sửa chúng.

### 4.2. Unit thực thi một lần

Tạo `/etc/systemd/system/ops-healthcheck.service`:

```ini
[Unit]
Description=Local disk service and certificate checks

[Service]
Type=oneshot
ExecStart=/usr/local/sbin/ops-healthcheck
DynamicUser=yes
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
RestrictAddressFamilies=AF_UNIX
TimeoutStartSec=45s
SuccessExitStatus=1
StandardOutput=journal
StandardError=journal
```

`DynamicUser` cấp danh tính không đặc quyền khi chạy. Các giới hạn chỉ đọc, bảo vệ thư mục home và hạn chế họ địa chỉ giảm quyền của bộ kiểm tra; phải thử lại trong đúng môi trường này, không chỉ trong shell quản trị viên. [systemd.exec: môi trường và giới hạn thực thi](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html).

`Type=oneshot` phù hợp với công việc chạy xong rồi thoát. `SuccessExitStatus=1` chủ động coi WARN là kết thúc thành công đối với systemd; CRIT và UNKNOWN vẫn làm unit thất bại. Nhãn trong log giữ nguyên. Không thêm `SuccessExitStatus=2 3` để che lỗi. [systemd.service: Type và SuccessExitStatus](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html).

Không đặt `Restart=on-failure` ở đây: lần đo bất thường không nên tạo vòng lặp chạy lại liên tục. Cũng không đặt `RemainAfterExit=yes` cho công việc cần được timer gọi lại.

### 4.3. Timer mỗi năm phút

Tạo `/etc/systemd/system/ops-healthcheck.timer`:

```ini
[Unit]
Description=Run local health checks every five minutes

[Timer]
OnCalendar=*-*-* *:0/5:00 UTC
Persistent=true
RandomizedDelaySec=20s
AccuracySec=10s

[Install]
WantedBy=timers.target
```

Timer gọi service cùng tên. `Persistent=true` giúp chạy bù khi bật lại timer sau thời gian bỏ lỡ, không phát lại từng lần đã lỡ. Độ trễ ngẫu nhiên và độ chính xác cho phép khiến đây không phải lịch chính xác đến từng giây. Khi service còn chạy, timer không tạo một bản chạy chồng mới. [systemd.timer: kích hoạt và lịch chạy](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html).

Kiểm tra trước khi bật:

```bash
systemd-analyze calendar '*-*-* *:0/5:00 UTC'
sudo systemd-analyze verify \
  /etc/systemd/system/ops-healthcheck.service \
  /etc/systemd/system/ops-healthcheck.timer
sudo systemctl daemon-reload
sudo systemctl start ops-healthcheck.service
sudo systemctl show ops-healthcheck.service \
  --property=Result,ExecMainStatus
sudo journalctl -u ops-healthcheck.service -n 30 --no-pager
sudo systemctl enable --now ops-healthcheck.timer
systemctl list-timers --all ops-healthcheck.timer
```

Nếu lệnh chạy thử service báo thất bại, đọc `ExecMainStatus` và log: đó có thể là CRIT/UNKNOWN của phép kiểm tra, không nhất thiết lỗi cấu hình unit. Chỉ bật timer sau khi đã hiểu kết quả.

Để dừng lịch mà không ảnh hưởng daemon được giám sát:

```bash
sudo systemctl disable --now ops-healthcheck.timer
```

## 5. Log chưa phải cảnh báo đã đến người trực

Ví dụ dừng ở việc ghi journal. Nó **chưa gửi email, webhook hay tin nhắn**. Một máy chủ có thể ghi hàng nghìn dòng CRIT mà không ai biết nếu không có nơi tiếp nhận.

Khi tích hợp với hệ thống giám sát đã được tổ chức phê duyệt:

- Gắn người chịu trách nhiệm và hướng xử lý cho từng đối tượng.
- Dùng khóa chống trùng như `host + check + target`; gửi khi đổi trạng thái và khi phục hồi, không gửi mỗi năm phút một bản giống nhau.
- Với daemon, có thể yêu cầu hai lần liên tiếp mới thông báo để giảm nhiễu khi khởi động; vẫn lưu mọi lần bất thường.
- Đừng dùng chính sách chờ nhiều lần quá dài cho chứng chỉ sắp hết hạn hoặc filesystem tăng nhanh.
- Theo dõi lần chạy thành công gần nhất từ một nơi độc lập. Mất log hơn hai hoặc ba chu kỳ cộng thời gian cho phép phải là sự cố giám sát.
- Nếu dùng `OnFailure` để nối vào cơ chế báo lỗi, nhớ rằng WARN mã 1 đã được xem là thành công trong unit mẫu. Muốn báo WARN phải đọc kết quả kiểm tra, không chỉ chờ unit failed.

Bộ kiểm tra chạy trên máy không thể tự báo khi máy mất điện, mạng mất hoặc systemd không chạy. Vì vậy kiểm tra từ bên ngoài và tín hiệu “còn sống” là phần bổ sung cần thiết trong vận hành thật.

Ngưỡng phần trăm cũng cần đi cùng xu hướng và dung lượng còn trống: volume 10 TB dùng 90% không có cùng độ khẩn cấp với volume 10 GB dùng 90%. Không tự sửa ngưỡng để làm mất cảnh báo khi chưa hiểu tốc độ tăng.

## 6. Kiểm chứng mà không gây sự cố thật

Không làm đầy phân vùng gốc, dừng SSH từ xa hay đổi đồng hồ hệ thống để thử cảnh báo. Dùng bản sao script trong thư mục thực hành hoặc VM dùng riêng.

| Phép thử | Cách an toàn | Kết quả cần thấy |
|---|---|---|
| Script hợp lệ | `bash -n` | Không có lỗi cú pháp |
| Chứng chỉ thiếu | Đổi `CERT` trong bản sao sang đường dẫn không tồn tại | Dòng certificate UNKNOWN |
| PEM sai | Trỏ bản sao đến tệp văn bản thường trong thư mục lab | UNKNOWN, không ghi “đã hết hạn” |
| Unit không có | Đổi `UNIT` trong bản sao sang tên lab không tồn tại | UNKNOWN |
| Ngưỡng dung lượng | Trong bản sao, giảm các ngưỡng về mức thấp hơn số đo hiện tại | WARN/CRIT mà không ghi thêm dữ liệu |
| Quyền thực thi | Chạy unit thật với các giới hạn đã cấu hình | Đọc được tệp công khai, không cần root |
| Lịch chạy | Xem timer và hai đợt log liên tiếp | Có lần chạy mới, không chỉ thấy timer enabled |
| Tổng hợp | Tạo đồng thời một CRIT và một UNKNOWN trong bản sao | Hai dòng chi tiết còn đủ, summary mã 2 |

Các phép thử chứng chỉ ngắn hạn nên dùng chứng chỉ thử nghiệm riêng, không thay tệp chứng chỉ đang phục vụ. Việc kiểm tra biên thời gian có thể thực hiện như bài toán dữ liệu, không cần chỉnh giờ máy.

### Bài tự luyện

Giả sử bộ kiểm tra đo được:

- Dữ liệu đã dùng 84%, inode đã dùng 96%.
- Daemon đã chọn là `active/running`.
- Chứng chỉ còn đúng 10 ngày.
- Tất cả truy vấn thành công.

Hãy xác định nhãn từng phép kiểm tra, mã thoát tổng hợp và việc nào cần xử lý trước. Sau đó giả sử không đọc được chứng chỉ: summary có đổi không, và thông tin nào vẫn phải xuất hiện trong log?

### Tự đối chiếu

- Dữ liệu OK, inode CRIT, dịch vụ OK, chứng chỉ WARN.
- Summary là CRIT, mã 2. Cần điều tra inode trước thay vì chỉ nhìn số GB trống; lên kế hoạch gia hạn chứng chỉ.
- Khi không đọc được chứng chỉ, dòng certificate thành UNKNOWN. Summary vẫn mã 2 do inode đang CRIT, nhưng UNKNOWN không được biến mất khỏi log.
- Không tự xóa tệp để giải phóng inode. Xác định nguồn sinh tệp, chính sách lưu giữ và phương án được duyệt trước khi xử lý.

## 7. Danh sách kiểm tra trước khi đưa vào vận hành

- [ ] Đúng mountpoint, đúng daemon liên tục, đúng chứng chỉ công khai.
- [ ] Có cả phép đo dung lượng dữ liệu và inode.
- [ ] Có UNKNOWN và giới hạn thời gian thu thập.
- [ ] Kiểm tra trong môi trường unit thực tế, không chỉ chạy tay bằng root.
- [ ] Đã thử kết quả bất thường và các biên ngưỡng mà không gây hại hệ thống.
- [ ] Có nơi nhận cảnh báo và xác minh được việc tiếp nhận.
- [ ] Có cảnh báo khi bộ kiểm tra không còn chạy.
- [ ] Có người chịu trách nhiệm, lịch bảo trì và điều kiện phục hồi.
- [ ] Không trộn phát hiện sự cố với tự động sửa chưa được phê duyệt.

Cốt lõi của tự động kiểm tra là giữ đúng ý nghĩa của tín hiệu: **không đo được không phải khỏe, tiến trình chạy không phải ứng dụng tốt, chứng chỉ trên đĩa còn hạn không chứng minh TLS bên ngoài hợp lệ**.
