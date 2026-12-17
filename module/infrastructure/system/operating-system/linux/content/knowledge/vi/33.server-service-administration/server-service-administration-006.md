# Sao lưu dữ liệu ứng dụng và phối hợp dừng, khởi động dịch vụ

## Mục tiêu và phạm vi

Một tệp sao lưu chỉ có ích khi chứa trạng thái dữ liệu nhất quán và có thể phục hồi. Với dịch vụ máy chủ Linux, còn phải bảo đảm ứng dụng được đưa trở lại hoạt động đúng cách sau khoảng bảo trì, kể cả khi sao lưu thất bại.

Bài học thực hành trên Ubuntu dùng systemd, trong phạm vi quản trị các máy và dịch vụ được phép. Nội dung phù hợp khi chuẩn bị nâng cấp ứng dụng, nâng cấp bản LTS, di chuyển máy chủ hoặc xây dựng quy trình bảo vệ dữ liệu định kỳ. Các lệnh thay đổi trạng thái dịch vụ chỉ thực hiện trên máy lab hoặc trong cửa sổ bảo trì đã được duyệt.

Sau bài học, bạn có thể:

- Xác định dữ liệu, cấu hình và thành phần cần có để phục hồi một ứng dụng.
- Chọn sao lưu khi dừng dịch vụ hay công cụ sao lưu trực tuyến phù hợp.
- Dừng các nguồn ghi theo thứ tự, kiểm tra kết quả, rồi khởi động lại có kiểm soát.
- Tạo bản sao lưu có kiểm tra lỗi và diễn tập phục hồi vào vị trí riêng.

## 1. Xác định thế nào là sao lưu thành công

Cần phân biệt ba kết quả:

1. **Chụp dữ liệu thành công:** các thành phần cần thiết đã được lưu ở cùng một trạng thái hợp lệ.
2. **Kết thúc bảo trì thành công:** dịch vụ trở lại hoạt động, kiểm tra chức năng đạt yêu cầu.
3. **Phục hồi thành công:** từ bản sao lưu, một môi trường độc lập đọc và xử lý được dữ liệu.

Một trong ba kết quả không thay thế hai kết quả còn lại. Ví dụ, ứng dụng có thể khởi động lại bình thường dù kho sao lưu đã hết chỗ từ trước.

Hai chỉ tiêu giúp thiết kế lịch sao lưu:

| Chỉ tiêu | Câu hỏi cần trả lời | Ví dụ yêu cầu |
|---|---|---|
| RPO, mức mất dữ liệu chấp nhận được theo thời gian | Nếu mất máy lúc này, được phép mất bao nhiêu dữ liệu gần nhất? | Không quá 1 giờ dữ liệu |
| RTO, thời gian phục hồi mục tiêu | Từ khi xảy ra sự cố, cần đưa chức năng trở lại trong bao lâu? | Trong 30 phút |

Đây là yêu cầu nghiệp vụ, không phải thuộc tính tự có của công cụ. Sao lưu mỗi ngày không đáp ứng RPO một giờ chỉ vì tệp nén được kiểm tra checksum. RTO phải tính cả tìm bản sao lưu, lấy khóa giải mã, chuẩn bị máy, phục hồi và kiểm tra.

## 2. Lập bản đồ dữ liệu trước khi chọn lệnh

Không bắt đầu bằng việc nén toàn bộ thư mục cài đặt. Trước hết hãy lập danh mục phục hồi:

| Thành phần | Ví dụ trên Ubuntu | Điều cần ghi lại |
|---|---|---|
| Dữ liệu bền vững | Tệp tải lên, tài liệu, thư mục trạng thái dưới `/var/lib/` | Chủ sở hữu, quyền, mount, dung lượng, ai đang ghi |
| Cơ sở dữ liệu | PostgreSQL, MySQL, SQLite | Công cụ sao lưu, phiên bản, tài khoản phục hồi, cách kiểm tra |
| Cấu hình | Thư mục ứng dụng trong `/etc/` | Đường dẫn, tham số môi trường, cấu hình phụ thuộc |
| Mô tả dịch vụ | Unit tự viết, drop-in systemd | Tài khoản chạy, lệnh khởi động, thứ tự phụ thuộc |
| Chương trình và môi trường chạy | Phiên bản gói, mã ứng dụng, plugin | Cách cài lại đúng phiên bản tương thích |
| Bí mật cần thiết | Khóa mã hóa, chứng thư, thông tin kết nối | Kho lưu riêng, người được đọc, cách lấy khi mất máy |
| Trạng thái ngoài máy | Object storage, hàng đợi, DB dùng chung | Cách phối hợp và ranh giới nhất quán |

Không coi cache có thể tái tạo và dữ liệu duy nhất là một loại. Log phục vụ điều tra có thể cần chính sách riêng thay vì nhập tất cả vào mỗi bản sao lưu ứng dụng.

Kiểm tra cả symlink và volume gắn ngoài. Một thư mục có vẻ nằm trong cây ứng dụng có thể trỏ sang nơi khác; lưu symlink không có nghĩa đã lưu nội dung ở đích. Đừng bật tùy chọn đi theo mọi symlink một cách mù quáng, vì có thể kéo theo dữ liệu không thuộc phạm vi hoặc tạo vòng lặp.

## 3. Chọn phương pháp tạo trạng thái nhất quán

| Phương pháp | Phù hợp khi | Giới hạn cần xử lý |
|---|---|---|
| Sao lưu lạnh: dừng mọi nguồn ghi rồi chép | Ứng dụng nhỏ, dữ liệu dạng tệp, chấp nhận gián đoạn | Thời gian ngừng tăng theo lượng dữ liệu và bước kiểm tra |
| Sao lưu logic bằng công cụ DB | Cần xuất dữ liệu khi DB đang chạy | Phạm vi nhất quán và đối tượng đi kèm phụ thuộc công cụ |
| Sao lưu vật lý trực tuyến được DB hỗ trợ | DB lớn, cần cơ chế phục hồi chuyên dụng | Phải giữ đủ log, metadata và tuân thủ quy trình của DB |
| Snapshot có phối hợp ứng dụng | Hạ tầng hỗ trợ chụp nhanh | Phải bao phủ đúng các volume và trạng thái ứng dụng liên quan |

Đối với PostgreSQL, chép trực tiếp cây dữ liệu bằng `tar` khi máy chủ DB vẫn chạy không phải quy trình sao lưu lạnh hợp lệ. Tài liệu chính thức yêu cầu dừng máy chủ cho cách sao chép thông thường; chỉ chặn kết nối mới là chưa đủ. Sao lưu mức hệ thống tệp phải bao phủ toàn bộ cluster và các thành phần cần thiết. Snapshot nhất quán hoặc cơ chế sao lưu trực tuyến được hỗ trợ là những quy trình khác, có điều kiện riêng. [PostgreSQL: File System Level Backup](https://www.postgresql.org/docs/current/backup-file.html)

Với SQLite đang hoạt động, có thể dùng Online Backup API thay vì coi việc chép một tệp đang mở là phương án mặc định. API tạo bản sao thông qua cơ chế của SQLite; vẫn phải phối hợp với tệp đính kèm và dữ liệu ngoài DB nếu ứng dụng có dùng chúng. [SQLite Backup API](https://www.sqlite.org/backup.html)

**Nhất quán của DB chưa chắc là nhất quán của cả ứng dụng.** Nếu DB chứa một bản ghi trỏ đến ảnh chưa được sao chép, từng phần có thể đọc được nhưng ứng dụng vẫn thiếu dữ liệu. Cần quy định một mốc chung, tạm ngừng ghi hoặc dùng cơ chế ứng dụng hỗ trợ.

## 4. Phối hợp các dịch vụ và nguồn ghi

Một ứng dụng có thể có nhiều nguồn ghi: API, worker xử lý hàng đợi, timer, cron, tác vụ nhập dữ liệu và một máy khác dùng chung volume. Dừng mỗi tiến trình web chưa đủ.

Quy trình điển hình:

```text
Chặn yêu cầu ghi mới, tạm ngừng lịch sinh công việc
                      |
Chờ yêu cầu đang chạy và công việc cần hoàn tất
                      |
Dừng API / worker / tác vụ ghi thuộc phạm vi
                      |
Nếu sao lưu lạnh DB: dừng đúng DB đã được phê duyệt
                      |
Xác minh ngừng ghi -> sao lưu -> kiểm tra bản sao
                      |
Khởi động DB nếu đã dừng -> chờ sẵn sàng
                      |
Khởi động ứng dụng / worker -> kiểm tra chức năng
                      |
Khôi phục lịch chạy và lưu lượng -> theo dõi
```

Thứ tự chi tiết phụ thuộc ứng dụng. Ví dụ, cần ngừng bên tạo việc trước khi chờ worker xử lý hết hàng đợi. Không đợi hàng đợi về không trong khi bộ lập lịch vẫn liên tục thêm việc. Với DB dùng chung, không được tự dừng toàn bộ DB chỉ để sao lưu một ứng dụng.

Ghi lại trạng thái ban đầu để khôi phục đúng: unit nào đang chạy, timer nào đang bật, hệ thống có đang bảo trì từ trước hay không. Không khởi động tất cả dịch vụ tìm thấy một cách máy móc.

### Những điểm cần biết về systemd

- `stop` rồi `start` tạo khoảng dừng cần thiết cho sao lưu lạnh; `restart` không cho bạn một khoảng trống để chép dữ liệu.
- `disable` thay đổi việc kích hoạt qua cơ chế enable, không thay cho kiểm tra và dừng dịch vụ đang chạy.
- Socket, timer hoặc path unit có thể kích hoạt lại dịch vụ; phải xem các nguồn kích hoạt liên quan.
- Không dùng `--no-block` khi bước tiếp theo cần chắc chắn tác vụ dừng đã hoàn tất. [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html)

Một số lệnh khảo sát, với tên unit thực tế đã được xác nhận:

```bash
systemctl cat ten-ung-dung.service
systemctl show ten-ung-dung.service \
  -p ActiveState -p SubState -p MainPID -p Result \
  -p TriggeredBy -p Requires -p Wants -p After
systemctl list-dependencies --reverse ten-ung-dung.service
systemctl list-timers --all
systemctl list-sockets --all
```

Các kết quả này là đầu mối, không phải bản đồ đầy đủ của ứng dụng. Cron, tiến trình ngoài systemd hoặc một máy khác có thể không xuất hiện. Không đọc hoặc chia sẻ các giá trị cấu hình chứa bí mật khi không cần thiết.

Nếu dừng bị quá thời hạn, systemd có thể phải kết thúc tiến trình bằng tín hiệu mạnh hơn. Vì vậy cần xem `Result` và log, không chỉ thấy PID biến mất rồi kết luận ứng dụng đã đóng sạch. Tương tự, thành công của `start` không phải kiểm tra chức năng; cơ chế báo khởi động hoàn tất phụ thuộc `Type=` và thiết kế dịch vụ. [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html)

## 5. Thực hành: sao lưu lạnh một dịch vụ ghi tệp trên Ubuntu

### 5.1. Tình huống và giới hạn

Lab tạo một dịch vụ tên **notes-backup-lab.service**, cứ hai giây ghi một dòng thời gian vào tệp. Dịch vụ không mở cổng mạng, không có DB, timer, socket hay máy khác ghi cùng dữ liệu. Chỉ một người vận hành lab, không có công cụ khác đồng thời thay đổi cấu hình.

Các đường dẫn dành riêng cho lab:

| Đường dẫn | Vai trò |
|---|---|
| `/var/lib/notes-backup-lab/` | Dữ liệu bền vững |
| `/etc/notes-backup-lab/interval` | Cấu hình chu kỳ ghi |
| `/usr/local/libexec/notes-backup-lab.sh` | Chương trình nhỏ để thực hành |
| `/etc/systemd/system/notes-backup-lab.service` | Unit dịch vụ |
| `/var/backups/notes-backup-lab/` | Bản sao lưu cục bộ, ngoài cây dữ liệu nguồn |

Dùng máy ảo Ubuntu có systemd, Bash, GNU tar, coreutils và `flock` thuộc util-linux. Có quyền sudo. Thực hiện phần chuẩn bị trong shell của **người dùng thường**, không phải shell root. Kiểm tra các tên trên chưa thuộc ứng dụng khác; nếu đã tồn tại từ lần thực hành trước, xác minh trước khi tiếp tục, không ghi đè tùy tiện.

Lab dùng tài khoản đăng nhập để giảm bước thiết lập; dịch vụ thực tế nên dùng tài khoản chuyên biệt với quyền tối thiểu. Bản sao trên cùng máy chỉ phục vụ bài tập, chưa bảo vệ trước mất ổ đĩa hoặc mất máy.

### 5.2. Chuẩn bị dịch vụ mô phỏng

Lưu tên tài khoản trong cùng shell để dùng ở các bước sau:

```bash
LAB_USER="$(id -un)"
LAB_GROUP="$(id -gn)"
test "$(id -u)" -ne 0
```

Nếu lệnh cuối thất bại, quay lại tài khoản thường trước khi làm tiếp.

```bash
sudo install -d -o "$LAB_USER" -g "$LAB_GROUP" -m 0750 \
  /var/lib/notes-backup-lab
sudo install -d -o root -g root -m 0755 \
  /etc/notes-backup-lab /usr/local/libexec

printf '2\n' | sudo tee /etc/notes-backup-lab/interval >/dev/null

sudo tee /usr/local/libexec/notes-backup-lab.sh >/dev/null <<'SH'
#!/bin/sh
set -eu

data_dir=${NOTES_DATA_DIR:-/var/lib/notes-backup-lab}
interval_file=${NOTES_INTERVAL_FILE:-/etc/notes-backup-lab/interval}
interval=$(cat "$interval_file")
case "$interval" in
    ''|*[!0-9]*) exit 2 ;;
esac
[ "$interval" -ge 1 ] || exit 2

write_event() {
    date -Is >> "$data_dir/events.log"
}

if [ "${1:-}" = "--once" ]; then
    write_event
    exit 0
fi

while :; do
    write_event
    sleep "$interval"
done
SH

sudo chmod 0755 /usr/local/libexec/notes-backup-lab.sh
sudo chmod 0644 /etc/notes-backup-lab/interval
```

Tạo unit. Heredoc dưới đây **có chủ ý cho phép shell thay** `LAB_USER` và `LAB_GROUP`:

```bash
sudo tee /etc/systemd/system/notes-backup-lab.service >/dev/null <<UNIT
[Unit]
Description=File writer for backup coordination lab

[Service]
Type=exec
User=$LAB_USER
Group=$LAB_GROUP
ExecStart=/usr/local/libexec/notes-backup-lab.sh
Restart=on-failure
TimeoutStopSec=15s
KillMode=control-group
UMask=0027
NoNewPrivileges=yes
UNIT

sudo chmod 0644 /etc/systemd/system/notes-backup-lab.service
sudo systemctl daemon-reload
sudo systemctl start notes-backup-lab.service
sleep 5
systemctl is-active notes-backup-lab.service
tail /var/lib/notes-backup-lab/events.log
```

Kỳ vọng unit ở trạng thái `active` và tệp có nhiều dòng thời gian. Dịch vụ này không được enable để tự chạy khi khởi động máy. `daemon-reload` ở đây dùng sau khi tạo unit, không phải thao tác bắt buộc cho mỗi lần sao lưu.

### 5.3. Kiểm tra trước cửa sổ dừng

```bash
sudo systemctl show notes-backup-lab.service \
  -p ActiveState -p SubState -p Result -p TriggeredBy
sudo journalctl -u notes-backup-lab.service -n 20 --no-pager
sudo du -sh /var/lib/notes-backup-lab /etc/notes-backup-lab
df -h /var/backups
df -i /var/backups
```

Cần đủ cả dung lượng và inode ở nơi lưu. Với ứng dụng thật, còn kiểm tra mount dự kiến đã được gắn; nếu kho sao lưu ở ổ ngoài bị mất mount, không được âm thầm ghi vào phân vùng hệ thống.

### 5.4. Tạo script sao lưu có đường lui khi lỗi

Script dưới đây chỉ dành cho fixture của lab. Nó yêu cầu dịch vụ đang chạy từ trước, chặn hai lượt sao lưu đồng thời, dừng dịch vụ rồi kiểm tra kết quả trước khi chép. Nếu lỗi xảy ra sau khi đã bắt đầu dừng, bộ xử lý thoát sẽ cố đưa dịch vụ chạy lại và báo rõ nếu không làm được.

Không áp dụng cơ chế tự khởi động lại này vào quy trình **phục hồi đang ghi đè dữ liệu**. Trong phục hồi, dữ liệu lỗi hoặc mới chép một phần là lý do phải giữ dịch vụ dừng.

```bash
sudo tee /root/notes-backup-lab-backup.sh >/dev/null <<'BASH'
#!/usr/bin/env bash
set -euo pipefail
umask 077

svc=notes-backup-lab.service
base=/var/backups/notes-backup-lab
need_start=0
run=""

[[ $EUID -eq 0 ]] || {
    echo "Chay script bang sudo." >&2
    exit 1
}

exec 9>/run/lock/notes-backup-lab-backup.lock
flock -n 9 || {
    echo "Da co mot luot sao luu dang chay." >&2
    exit 1
}

systemctl is-active --quiet "$svc" || {
    echo "Dich vu khong active tu truoc; dung de kiem tra." >&2
    exit 1
}

for path in /var/lib/notes-backup-lab \
            /etc/notes-backup-lab \
            /usr/local/libexec/notes-backup-lab.sh \
            /etc/systemd/system/notes-backup-lab.service; do
    [[ -e "$path" ]] || {
        echo "Thieu thanh phan: $path" >&2
        exit 1
    }
done

install -d -o root -g root -m 0700 "$base"
run=$(mktemp -d "$base/run-XXXXXXXX")

finish() {
    rc=$?
    trap - EXIT
    if (( need_start )); then
        if ! systemctl start "$svc"; then
            echo "CAN XU LY: khong khoi dong lai duoc $svc." >&2
            rc=1
        fi
    fi
    if (( rc != 0 )); then
        echo "THAT BAI: khong cong nhan ban sao trong $run." >&2
        echo "Kiem tra trang thai dich vu va journal." >&2
    fi
    exit "$rc"
}

trap finish EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# Bat duong lui truoc khi gui yeu cau dung.
need_start=1
systemctl stop "$svc"

[[ "$(systemctl show "$svc" -p ActiveState --value)" == inactive ]]
[[ "$(systemctl show "$svc" -p Result --value)" == success ]]

tar --create --file="$run/backup.tar.part" \
    --format=pax --acls --xattrs --numeric-owner \
    --directory=/ -- \
    var/lib/notes-backup-lab \
    etc/notes-backup-lab \
    usr/local/libexec/notes-backup-lab.sh \
    etc/systemd/system/notes-backup-lab.service

# Nguon van dung: so sanh noi dung va metadata co ban voi archive.
tar --compare --file="$run/backup.tar.part" --directory=/
mv "$run/backup.tar.part" "$run/backup.tar"
(
    cd "$run"
    sha256sum backup.tar > backup.tar.sha256
    sha256sum --check backup.tar.sha256
)
date -u +%FT%TZ > "$run/captured-at.txt"

systemctl start "$svc"
systemctl is-active --quiet "$svc"
need_start=0

printf 'capture-and-restart-ok\n' > "$run/CAPTURE_OK"
printf 'Archive: %s/backup.tar\n' "$run"
BASH

sudo chmod 0700 /root/notes-backup-lab-backup.sh
sudo /root/notes-backup-lab-backup.sh
```

Các điểm cần hiểu:

- Archive dùng tên đường dẫn tương đối nhờ `--directory=/`, không cần tùy chọn giữ đường dẫn tuyệt đối.
- `--acls` và `--xattrs` yêu cầu lưu ACL và thuộc tính mở rộng; UID/GID dạng số cần được đối chiếu khi phục hồi sang máy khác.
- `tar --compare` so sánh các thành viên đã lưu với nguồn; nó không chứng minh rằng danh mục sao lưu đã chọn đủ mọi dữ liệu. [GNU tar Manual](https://www.gnu.org/software/tar/manual/tar.pdf)
- `.part` và việc thiếu `CAPTURE_OK` giúp nhận biết lượt chưa hoàn tất. Dấu này chỉ xác nhận các bước trong script đạt, chưa xác nhận phục hồi nghiệp vụ.
- `sha256sum --check` kiểm tra tệp khớp checksum. Nó không chứng minh dữ liệu ứng dụng nhất quán hoặc chống được người sửa cả archive lẫn checksum. [GNU Coreutils Manual](https://www.gnu.org/software/coreutils/manual/coreutils.pdf)
- `trap` không chạy được khi mất điện hoặc bị SIGKILL; vẫn cần quy trình giám sát và khôi phục thủ công.

Nếu script báo lỗi, không chạy lại ngay để che mất dấu vết. Kiểm tra trạng thái dịch vụ, dung lượng kho và log trước. Khóa `flock` chỉ chặn các lượt dùng cùng khóa, không tự ngăn người khác sửa dữ liệu hay khởi động dịch vụ.

### 5.5. Kiểm tra sau khởi động lại

```bash
systemctl is-active notes-backup-lab.service
sudo journalctl -u notes-backup-lab.service -n 30 --no-pager

before=$(wc -l < /var/lib/notes-backup-lab/events.log)
sleep 5
after=$(wc -l < /var/lib/notes-backup-lab/events.log)
printf 'before=%s after=%s\n' "$before" "$after"
test "$after" -gt "$before"
```

Việc số dòng tăng là kiểm tra chức năng của lab. Với ứng dụng thật, thay bằng kiểm tra cấu hình, health check có xác thực phù hợp, một thao tác đọc và nếu được phép thì một giao dịch ghi thử có kiểm soát. Không mở lại toàn bộ lưu lượng chỉ dựa vào chữ `active`.

### 5.6. Phục hồi vào thư mục mới, không chạm dữ liệu đang chạy

Dùng chính đường dẫn `run-...` mà script đã in, không chọn tệp dựa trên phỏng đoán. Ví dụ dưới đây yêu cầu sửa giá trị `RUN` trước khi thực hiện:

```bash
RUN=/var/backups/notes-backup-lab/run-THAY_BANG_MA_THUC_TE

sudo test -f "$RUN/CAPTURE_OK"
sudo bash -c 'cd "$1" && sha256sum --check backup.tar.sha256' _ "$RUN"
sudo tar --list --file="$RUN/backup.tar"
```

Nếu thiếu dấu hoàn tất hoặc checksum không đạt, dừng tại đây. Danh sách phải chỉ có bốn cây/tệp đã đưa vào archive, với tên tương đối. Chỉ giải nén archive do bạn tạo và kiểm soát; không giải nén tệp không tin cậy bằng root.

Sau khi các kiểm tra trên đạt:

```bash
RESTORE_DIR=$(sudo mktemp -d /var/tmp/notes-backup-restore.XXXXXXXX)

sudo tar --extract --file="$RUN/backup.tar" \
  --directory="$RESTORE_DIR" \
  --numeric-owner --same-owner --same-permissions \
  --acls --xattrs --xattrs-include='*' --keep-old-files

# Thu muc cha chi mo cho tai khoan lab; giu nguyen owner cac tep ben trong.
sudo chown "$LAB_USER:$LAB_GROUP" "$RESTORE_DIR"

stat -c '%u:%g %a %n' \
  "$RESTORE_DIR/var/lib/notes-backup-lab/events.log"
tail "$RESTORE_DIR/var/lib/notes-backup-lab/events.log"
```

Không chép đè lên `/var/lib/notes-backup-lab` và không cài unit vừa phục hồi vào hệ thống đang chạy. Kiểm tra UID/GID được giữ đúng với tài khoản lab trên máy này. Trên máy mới, cùng một UID có thể thuộc người khác; cần ánh xạ danh tính trước khi sử dụng dữ liệu.

Chạy chương trình phục hồi một lần với **đường dẫn staging được chỉ định rõ**:

```bash
before=$(wc -l < "$RESTORE_DIR/var/lib/notes-backup-lab/events.log")

sudo -u "$LAB_USER" env \
  NOTES_DATA_DIR="$RESTORE_DIR/var/lib/notes-backup-lab" \
  NOTES_INTERVAL_FILE="$RESTORE_DIR/etc/notes-backup-lab/interval" \
  "$RESTORE_DIR/usr/local/libexec/notes-backup-lab.sh" --once

after=$(wc -l < "$RESTORE_DIR/var/lib/notes-backup-lab/events.log")
test "$after" -eq "$((before + 1))"
printf 'restored-before=%s restored-after=%s\n' "$before" "$after"
```

Kỳ vọng chương trình đọc được cấu hình phục hồi, ghi thêm đúng một dòng vào bản staging với tài khoản chạy dịch vụ. Đây là kiểm tra chức năng phục hồi của fixture; nó không chứng minh quy trình khôi phục toàn bộ một máy Ubuntu.

Sau khi thực hành, có thể dừng `notes-backup-lab.service` để kết thúc tiến trình mô phỏng. Giữ bản sao và thư mục phục hồi đến khi hoàn tất đối chiếu; chỉ dọn các đường dẫn của lab sau khi kiểm tra rõ phạm vi.

## 6. Khi cần phục hồi thật

Phục hồi thật có rủi ro khác sao lưu. Không sử dụng nguyên script sao lưu rồi thêm lệnh giải nén vào giữa.

1. Chọn bản phù hợp với thời điểm cần phục hồi; kiểm tra checksum, khả năng giải mã, tính tương thích phiên bản.
2. Dựng môi trường cô lập, không kết nối tới dịch vụ ngoài có thể gửi mail, thu tiền hay xử lý lại công việc.
3. Khôi phục và kiểm tra tại đó trước, kể cả DB, tệp đính kèm và quyền truy cập.
4. Với hệ thống đích, chặn nguồn ghi; giữ một bản trạng thái hiện tại trước khi thay thế để có đường quay lại.
5. Phục hồi theo quy trình ứng dụng, không trộn cây cũ và cây mới một cách tùy tiện. Nếu thất bại giữa chừng, giữ dịch vụ dừng.
6. Khởi động theo phụ thuộc, kiểm tra chức năng rồi mới mở lưu lượng và lịch chạy.
7. Ghi nhận dữ liệu có thể bị mất giữa thời điểm sao lưu và sự cố, thời gian phục hồi thực tế, người xác nhận kết quả.

Không mặc định dữ liệu phục hồi sẽ chạy được trên mọi phiên bản mới hơn. Nâng cấp schema, phiên bản DB và thay đổi quyền là các bước riêng cần tài liệu tương ứng.

## 7. Chẩn đoán các lỗi thường gặp

| Hiện tượng | Kiểm tra | Hướng xử lý |
|---|---|---|
| `tar` báo tệp thay đổi khi đang đọc | Có worker, timer hoặc máy khác còn ghi không? | Không công nhận bản sao lạnh; tìm nguồn ghi còn sót rồi làm lại |
| Archive vẫn được tạo nhưng script thất bại | Mã thoát, tệp `.part`, dấu hoàn tất, log | Giữ lượt lỗi để chẩn đoán; không coi có tệp là thành công |
| Dừng dịch vụ bị timeout | `Result`, journal, tác vụ chưa hoàn tất | Xác định dừng có sạch không; không lấy ép dừng làm quy trình mặc định |
| Dịch vụ tự xuất hiện lại lúc sao lưu | Nguồn kích hoạt và công cụ giám sát bên ngoài | Tạm ngừng đúng cơ chế theo kế hoạch bảo trì |
| Khởi động lại bị từ chối quyền | Owner, mode, ACL, thư mục cha | Sửa đúng danh tính; không dùng `chmod -R 777` |
| Unit active nhưng ứng dụng không hoạt động | Log và kiểm tra chức năng | Giữ bảo trì, xử lý lỗi thay vì mở lưu lượng |
| Tệp giải nén đọc được nhưng ứng dụng thiếu dữ liệu | Tính nhất quán DB với tệp, đường dẫn ngoài cây nguồn | Điều chỉnh phạm vi và mốc sao lưu |
| Lỗi thiếu chỗ hoặc inode | `df -h`, `df -i`, mount và chính sách giữ bản | Khôi phục dịch vụ an toàn, xử lý kho rồi sao lưu lại |

Dùng `journalctl -u TEN.service` để đọc log đúng unit. Trước khi chia sẻ log, loại bỏ bí mật và dữ liệu người dùng không liên quan.

## 8. Đưa quy trình vào vận hành

Một quy trình dùng được lâu dài cần nhiều hơn script:

- **Lưu ngoài máy:** chuyển bản đã hoàn tất sang kho độc lập, có mã hóa và phân quyền. Nén không phải mã hóa.
- **Khôi phục khóa:** bảo đảm khi mất máy vẫn lấy được khóa giải mã; thử điều này trong diễn tập.
- **Giữ nhiều thế hệ:** có thời gian giữ phù hợp để phục hồi trước lỗi dữ liệu được phát hiện muộn. Không xóa bản tốt cuối cùng chỉ vì lịch xóa đã đến.
- **Cảnh báo:** theo dõi lượt lỗi, lượt bị bỏ lỡ, tuổi bản sao lưu tốt gần nhất và dịch vụ không trở lại hoạt động.
- **Đo thời gian:** ghi thời điểm bắt đầu, khoảng ngừng ghi, lúc phục vụ trở lại và thời gian phục hồi thử.
- **Thử định kỳ:** phục hồi vào môi trường cô lập; cập nhật quy trình sau khi đổi phiên bản ứng dụng, DB hoặc sơ đồ lưu trữ.

Nếu không chấp nhận khoảng dừng do sao chép toàn bộ dữ liệu, chuyển sang phương pháp trực tuyến hoặc snapshot có phối hợp được ứng dụng hỗ trợ. Đừng giải quyết bằng cách bỏ qua lỗi khi sao chép dữ liệu đang thay đổi.

## 9. Tự kiểm tra

### Câu hỏi

1. Vì sao dừng API nhưng để worker chạy chưa tạo được bản sao lạnh?
2. Checksum hợp lệ có chứng minh DB và tệp tải lên thuộc cùng một thời điểm không?
3. Nếu script gặp lỗi ngay sau `systemctl stop`, điều gì cần được xử lý?
4. Vì sao thử giải nén trực tiếp vào thư mục sản xuất là một bài kiểm tra nguy hiểm?
5. Với lab, cần bằng chứng nào trước khi ghi nhận hoàn thành?

### Tự đối chiếu

1. Worker vẫn có thể ghi; còn phải kiểm kê lịch chạy và các nguồn ghi khác.
2. Không. Checksum chỉ đối chiếu byte với giá trị đã ghi, không biết quan hệ nghiệp vụ giữa các tệp.
3. Không công nhận lượt sao lưu lỗi; kiểm tra và đưa dịch vụ trở lại trạng thái phù hợp. Với script lab, trap cố khởi động lại nhưng vẫn cần xác minh.
4. Có thể ghi đè hoặc trộn dữ liệu hiện tại, trong khi chưa biết bản sao có dùng được không. Nên thử ở vị trí mới hoặc máy cô lập.
5. Script không lỗi, archive được kiểm tra, dịch vụ tiếp tục ghi, checksum phục hồi đạt và bản staging chạy được phép ghi thử bằng tài khoản lab.

## Tài liệu chính thức để tra cứu

- [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html): thao tác và khảo sát unit.
- [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html): cơ chế khởi động, dừng và thời hạn.
- [GNU tar Manual](https://www.gnu.org/software/tar/manual/tar.pdf): tạo, so sánh và giải nén archive.
- [GNU Coreutils Manual](https://www.gnu.org/software/coreutils/manual/coreutils.pdf): checksum và công cụ tệp.
- [PostgreSQL: File System Level Backup](https://www.postgresql.org/docs/current/backup-file.html).
- [SQLite Backup API](https://www.sqlite.org/backup.html).

Tài liệu trực tuyến có thể mô tả phiên bản mới hơn máy thực hành. Đối chiếu thêm `man systemctl`, `man systemd.service`, `man tar` và phiên bản công cụ trên chính máy Ubuntu trước khi áp dụng vào vận hành.

