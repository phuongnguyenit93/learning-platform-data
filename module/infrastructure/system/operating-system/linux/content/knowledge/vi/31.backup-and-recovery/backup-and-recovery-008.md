# Lập lịch sao lưu, kiểm tra mã thoát và thông báo thất bại

## Mục tiêu và phạm vi

Một lịch sao lưu chỉ có ý nghĩa khi người quản trị trả lời được ba câu hỏi: lần chạy nào đã được kích hoạt, lần nào tạo ra bản sao dùng được, và ai biết khi điều đó không xảy ra?

Sau bài học, bạn có thể:

- Tách bộ lập lịch, chương trình sao lưu và đường thông báo lỗi.
- Giữ nguyên mã lỗi qua script thay vì vô tình báo thành công.
- Dùng systemd timer trên Ubuntu, kiểm tra lịch tiếp theo và kết quả lần chạy.
- Diễn tập lỗi trên dữ liệu giả, đồng thời nhận ra trường hợp tác vụ không chạy nên không có lỗi để báo.

Bài thực hành dùng Ubuntu có systemd, Bash, GNU tar, diff và flock. Chỉ sao chép hai tệp văn bản tự tạo trong tài khoản hiện tại, không dùng sudo, không đọc dữ liệu sản xuất và không gửi thư hay webhook. Đây là bài về vận hành lịch sao lưu trong chương **Sao lưu và phục hồi**, không phải quy trình sao lưu toàn bộ hệ điều hành.

## 1. Thành công phải là một hợp đồng rõ ràng

Xét một công việc sao lưu hằng ngày. Hợp đồng của bài lab là:

1. Nguồn dữ liệu giả phải tồn tại.
2. Không có hai bản script cùng làm việc.
3. Tạo archive trong vùng chưa hoàn tất.
4. Giải nén archive vào thư mục mới rồi đối chiếu nội dung.
5. Chỉ công bố bản sao sau khi các bước trên thành công.
6. Chỉ sau đó cập nhật dấu mốc thành công gần nhất và trả mã 0.

Đó là quy ước thiết kế của bài lab, không phải bảo đảm mặc định của tar hay systemd. Archive nằm cùng ổ với nguồn chỉ phục vụ học tập, không bảo vệ khỏi hỏng ổ đĩa. Cơ sở dữ liệu đang hoạt động cần bản xuất hoặc cơ chế sao lưu nhất quán của chính hệ quản trị; không thay đường dẫn nguồn trong ví dụ thành thư mục dữ liệu database rồi xem là đủ.

~~~text
timer → service → script → archive tạm → phục hồi thử → công bố
                     │
                     └─ mã khác 0 → service failed → bộ xử lý cảnh báo

giám sát độc lập → kiểm tra tuổi của lần thành công gần nhất
~~~

Phải theo dõi cả **thất bại có quan sát được** và **sự im lặng bất thường**. Máy tắt, timer bị vô hiệu hóa hoặc tài khoản không còn phiên quản lý có thể khiến không có tiến trình sao lưu nào được tạo ra.

## 2. Mã thoát: đừng để dòng cuối che mất lỗi

### 2.1. Lưu mã ngay sau lệnh cần kiểm tra

Trong Bash, mã 0 biểu thị thành công; mã khác 0 biểu thị trạng thái không thành công theo quy ước của lệnh. Biến $? chứa kết quả gần nhất. Một lệnh ghi log chạy sau đó có thể thay kết quả bạn định đọc.

~~~bash
# Sai: mã được in có thể là của printf, không còn là của tar.
tar -cf /duong-dan-khong-ton-tai/example.tar example.txt
printf 'Da chay lenh tar\n'
printf 'rc=%s\n' "$?"

# Mẫu kiểm tra rõ ràng, giữ mã của chương trình:
if tar -cf example.tar example.txt; then
    printf 'Tao archive thanh cong\n'
else
    rc=$?
    printf 'Tao archive that bai, rc=%s\n' "$rc" >&2
    exit "$rc"
fi
~~~

Trong nhánh else, lấy $? trước mọi lệnh khác. Không viết “if ! command; then rc=$?” để giữ mã gốc: dấu ! đã đảo trạng thái. Quy tắc mã thoát được mô tả trong [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/html_node/Exit-Status.html).

### 2.2. Pipeline có thể báo thành công giả

~~~bash
# Chỉ minh họa bằng lệnh vô hại:
bash -c 'false | cat; printf "pipeline=%s\n" "$?"'
bash -o pipefail -c 'false | cat; printf "pipeline=%s\n" "$?"'
~~~

Kết quả mong đợi lần lượt là pipeline=0 và pipeline=1. Mặc định trạng thái pipeline là trạng thái lệnh cuối; với pipefail, đó là mã khác 0 ở ngoài cùng bên phải, hoặc 0 nếu mọi lệnh thành công. Vì vậy đưa đầu ra sao lưu qua tee không tự bảo toàn lỗi của công cụ sao lưu. [GNU Bash: Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html).

Không coi “set -e” là hệ thống xử lý lỗi hoàn chỉnh. Ví dụ dưới dùng kiểm tra tường minh ở các bước có ảnh hưởng tới bản sao. Khi bổ sung pipeline, phải kiểm tra cả đường lỗi của pipeline.

### 2.3. Mã khác 0 phải được đọc theo từng công cụ

Với GNU tar, mã 1 khi tạo archive có thể cho biết tệp thay đổi trong lúc đọc; mã 2 là lỗi nghiêm trọng. Không nên chấp nhận bản sao là nhất quán chỉ vì archive đã xuất hiện. Bài lab coi mọi mã khác 0 của tar là không đạt. Xem [tài liệu tar do Ubuntu phân phối](https://manpages.ubuntu.com/manpages/jammy/man1/tar.1.html).

Các mã 42, 73, 74 và 75 trong script phía dưới là quy ước của ví dụ cho những nhánh tự kiểm tra. Không suy ra rằng mọi chương trình trên Linux dùng chúng theo cùng một nghĩa.

## 3. Chọn bộ lập lịch

### Cron

Một mục trong crontab cá nhân có năm trường thời gian rồi đến lệnh:

~~~text
# phút giờ ngày-trong-tháng tháng ngày-trong-tuần
0 2 * * * /home/TEN_TAI_KHOAN/.local/bin/backup-lab
~~~

Đây chỉ là minh họa cú pháp, **không cài dòng cron này khi đang dùng timer của bài lab**. Thay đường dẫn bằng đường dẫn tuyệt đối thật nếu chọn cron. Crontab cá nhân không có cột tên người dùng; /etc/crontab và tệp trong /etc/cron.d có cột đó.

Cron có môi trường khác terminal; đặt PATH, không phụ thuộc thư mục làm việc. MAILTO điều khiển nơi nhận đầu ra khi hệ thống có đường gửi thư hoạt động, không biến mã lỗi thành một cảnh báo chắc chắn tới hộp thư. Chuyển toàn bộ đầu ra vào tệp cũng làm mất nội dung để cron gửi. Giữ phép xử lý ngày tháng có ký tự % trong script thay vì nhét vào dòng cron. Tham khảo [crontab(5) của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man5/crontab.5.html).

Cron truyền thống không tự chạy bù mọi lịch đã bỏ lỡ khi máy tắt. Nếu chọn cách này, thiết kế riêng việc chạy bù, khóa chống trùng, log và giám sát độ mới của bản sao.

### systemd timer

Trong bài lab, timer chỉ quyết định lúc kích hoạt; service thực thi script. Timer cùng tên mặc định kích hoạt service tương ứng. Nếu service còn đang hoạt động, timer không tạo thêm một phiên chạy của chính service đó. Persistent=true cho timer theo lịch giúp kích hoạt bù khi timer hoạt động trở lại, không tái tạo riêng từng bản sao đã bỏ lỡ. RandomizedDelaySec phân tán thời điểm chạy, AccuracySec cho phép một cửa sổ độ chính xác. [systemd.timer](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html).

Ta chọn timer vì dễ xem lịch và trạng thái trong cùng hệ thống. Khóa trong script vẫn cần thiết nếu có người chạy script trực tiếp ngoài service.

## 4. Thực hành an toàn: một công việc có thể kiểm chứng

### 4.1. Tạo vùng dữ liệu giả

Thực hiện trong Bash của một tài khoản thực hành bình thường. Nếu các thư mục sau đã chứa dữ liệu từ việc khác, dừng và chọn tài khoản lab riêng. Không dùng tài khoản root.

~~~bash
mkdir -p "$HOME/.local/bin" "$HOME/.config/systemd/user"
mkdir -p "$HOME/.local/state/backup-lab/source"
chmod 700 "$HOME/.local/state/backup-lab"

printf 'invoice_id,amount\nLAB-001,120000\n' \
  > "$HOME/.local/state/backup-lab/source/invoices.csv"
printf 'Du lieu gia, khong dung cho san xuat.\n' \
  > "$HOME/.local/state/backup-lab/source/README.txt"

command -v bash tar diff flock mktemp
systemctl --user --version
~~~

Kiểm tra đủ lệnh và user manager trước khi tiếp tục. Không chạy các bước ghi tệp mẫu lần nữa nếu đã sửa nội dung để làm bài tập.

### 4.2. Script sao lưu

Lưu nội dung dưới đây thành **~/.local/bin/backup-lab**. Script chỉ xử lý vùng lab; không có bước xóa bản sao cũ.

~~~bash
#!/bin/bash
set -u
umask 077
PATH=/usr/bin:/bin
export PATH

base="$HOME/.local/state/backup-lab"
src="$base/source"
dest="$base/archives"
phase=init
stage=none
final=none
started=$SECONDS

finish() {
    local rc=$?
    trap - EXIT
    if (( rc == 0 )); then
        printf 'BACKUP_OK duration_s=%s archive=%s\n' \
          "$((SECONDS - started))" "$final"
    else
        printf 'BACKUP_FAIL phase=%s rc=%s partial=%s\n' \
          "$phase" "$rc" "$stage" >&2
    fi
    exit "$rc"
}
trap finish EXIT

run() {
    phase=$1
    shift
    "$@"
    local rc=$?
    if (( rc != 0 )); then
        exit "$rc"
    fi
}

run prepare mkdir -p "$dest"

phase=open-lock
exec 9>"$base/backup.lock" || exit 73
run acquire-lock flock -n -E 75 9

# Cong tac dien tap, khong pha du lieu nguon.
if [[ -e "$base/force-failure" ]]; then
    phase=forced-test
    exit 42
fi

run check-source test -d "$src"

phase=create-stage
stage=$(mktemp -d "$dest/.partial-XXXXXXXX")
rc=$?
if (( rc != 0 )); then
    exit "$rc"
fi

run create-archive tar -cf "$stage/data.tar" -C "$src" .
run prepare-restore mkdir "$stage/restored"
run restore-test tar -xf "$stage/data.tar" -C "$stage/restored"
run compare-content diff -qr "$src" "$stage/restored"

# Thu muc tam va thu muc cong bo cung filesystem.
phase=choose-final
stage_name=$(basename "$stage")
stamp=$(date -u +%Y%m%dT%H%M%SZ) || exit 74
final="$dest/run-$stamp-$stage_name"
if [[ -e "$final" ]]; then
    exit 73
fi
run publish mv -T -- "$stage" "$final"

# Dau moc chi doi sau khi archive da duoc phuc hoi va doi chieu.
phase=write-success-marker
epoch=$(date +%s) || exit 74
printf '%s\n%s\n' "$epoch" "$final" > "$base/last-success.tmp" || exit 74
run publish-marker mv -T -- "$base/last-success.tmp" "$base/last-success"
exit 0
~~~

Cấp quyền chỉ cho chủ tài khoản chạy:

~~~bash
chmod 700 "$HOME/.local/bin/backup-lab"
bash -n "$HOME/.local/bin/backup-lab"
~~~

Những điểm cần đọc được từ script:

- Hàm run chụp mã lệnh trước khi làm việc khác rồi trả lỗi ra ngoài bằng exit. Trap EXIT ghi kết quả và vẫn giữ mã đã nhận.
- Tệp đang có tên .partial-* chưa phải bản sao được công bố. Nếu lỗi, thư mục này được giữ để chẩn đoán; không dùng nó làm bản phục hồi chuẩn.
- Bản đã công bố còn chứa thư mục restored để quan sát bài lab. Đây là cách học dễ kiểm tra, không phải cách tiết kiệm dung lượng.
- last-success gồm hai dòng: thời điểm hoàn tất theo Unix epoch và đường dẫn bản sao. Chỉ có tệp archive mà không có kết quả kiểm tra chưa đạt hợp đồng.
- Nếu ghi dấu mốc thất bại sau khi công bố, service vẫn phải báo lỗi. Có thể đã có archive tốt nhưng hệ thống chưa ghi nhận hoàn tất.
- Không sửa nguồn trong lúc chạy. So sánh bằng diff ở đây kiểm tra nội dung cây tệp giả, không chứng minh ACL, xattr, quyền sở hữu hay tính nhất quán của ứng dụng thật.

flock -n không chờ nếu đang bị khóa; -E 75 chọn mã báo xung đột. Khóa gắn với mô tả tệp đang mở, không phải sự tồn tại của backup.lock. Không xóa tệp khóa để “mở khóa” một tiến trình còn chạy. Ví dụ yêu cầu filesystem cục bộ, vì một số cấu hình NFS/CIFS có giới hạn về khóa. [Tài liệu flock của dự án util-linux](https://github.com/util-linux/util-linux/blob/master/sys-utils/flock.1.adoc).

### 4.3. Đường báo lỗi cục bộ

Lưu thành **~/.local/bin/backup-lab-alert**:

~~~bash
#!/bin/bash
set -u
umask 077
base="$HOME/.local/state/backup-lab"
mkdir -p "$base" || exit 73
stamp=$(date -u +%FT%TZ) || exit 74
message="$stamp ALERT unit=backup-lab.service action=inspect-journal"
printf '%s\n' "$message" >> "$base/alerts.log" || exit 74
printf '%s\n' "$message" >&2
~~~

~~~bash
chmod 700 "$HOME/.local/bin/backup-lab-alert"
bash -n "$HOME/.local/bin/backup-lab-alert"
~~~

Handler này ghi một dòng cảnh báo cục bộ và vào journal của chính nó. **Nó không gửi thông báo đẩy tới con người.** Việc tách handler giúp diễn tập nối đường lỗi mà không gửi nhầm thư hoặc làm lộ dữ liệu.

Tạo **~/.config/systemd/user/backup-lab-alert.service**:

~~~ini
[Unit]
Description=Local failure record for backup lab

[Service]
Type=oneshot
ExecStart=%h/.local/bin/backup-lab-alert
TimeoutStartSec=20s
StandardOutput=journal
StandardError=journal
UMask=0077
~~~

### 4.4. Service thực thi

Tạo **~/.config/systemd/user/backup-lab.service**:

~~~ini
[Unit]
Description=Backup synthetic lab files and verify restoration
OnFailure=backup-lab-alert.service

[Service]
Type=oneshot
ExecStart=%h/.local/bin/backup-lab
TimeoutStartSec=5min
StandardOutput=journal
StandardError=journal
UMask=0077
~~~

Type=oneshot phù hợp một công việc chạy xong rồi thoát. Không đặt RemainAfterExit=yes: ta muốn service về trạng thái không hoạt động để các lần kích hoạt sau chạy lại. TimeoutStartSec giới hạn thời gian công việc; hết hạn cũng là một dạng thất bại, không chỉ có exit khác 0. Không dùng tiền tố “-” trước ExecStart hoặc thêm SuccessExitStatus để làm đẹp kết quả khi chưa hiểu mã lỗi. [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html).

OnFailure nằm trong phần Unit và kích hoạt handler khi service vào trạng thái failed. %h được thay bằng thư mục home của tài khoản quản lý user unit. [systemd.unit](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html). StandardOutput/StandardError=journal đưa đầu ra vào journal; đây vẫn là ghi log, không phải đường báo tin bên ngoài. [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html).

### 4.5. Timer hằng ngày

Tạo **~/.config/systemd/user/backup-lab.timer**:

~~~ini
[Unit]
Description=Daily schedule for synthetic backup lab

[Timer]
OnCalendar=*-*-* 02:00:00 Asia/Ho_Chi_Minh
Persistent=true
RandomizedDelaySec=5min
AccuracySec=1min

[Install]
WantedBy=timers.target
~~~

Biểu thức chỉ định 02:00 theo múi giờ Asia/Ho_Chi_Minh, không phụ thuộc múi giờ hiển thị của terminal. Kiểm tra cách hệ thống diễn giải trước khi bật:

~~~bash
systemd-analyze calendar '*-*-* 02:00:00 Asia/Ho_Chi_Minh'
~~~

Cú pháp calendar hỗ trợ tên múi giờ trong cơ sở dữ liệu IANA; đầu ra có thể được quy đổi sang múi giờ hệ thống. [systemd.time](https://www.freedesktop.org/software/systemd/man/latest/systemd.time.html). Độ trễ ngẫu nhiên và cửa sổ độ chính xác đã cấu hình nghĩa là không được coi 02:00:00 là hạn hoàn tất cứng.

User timer phụ thuộc vào user manager. Đừng giả định nó hoạt động suốt ngày sau khi đăng xuất hoặc tự khởi động từ lúc boot. Nếu cần sao lưu máy chủ không phụ thuộc phiên đăng nhập, triển khai system service dưới tài khoản chuyên dụng hoặc cấu hình vòng đời user manager theo chính sách của máy. Lab này không bật lingering hay đổi chính sách đăng nhập. Tham khảo [loginctl: enable-linger](https://www.freedesktop.org/software/systemd/man/latest/loginctl.html#enable-linger%20%5BUSER%E2%80%A6%5D).

## 5. Kiểm tra trước khi bật lịch

Nạp cấu hình rồi chạy một lần qua service, không chỉ chạy script từ terminal:

~~~bash
systemd-analyze --user verify \
  "$HOME/.config/systemd/user/backup-lab.service" \
  "$HOME/.config/systemd/user/backup-lab-alert.service" \
  "$HOME/.config/systemd/user/backup-lab.timer"

systemctl --user daemon-reload
systemctl --user start backup-lab.service
systemctl --user show backup-lab.service \
  -p Result -p ExecMainCode -p ExecMainStatus
cat "$HOME/.local/state/backup-lab/last-success"
~~~

Kết quả mong đợi của lần bình thường: Result=success, ExecMainStatus=0, dấu mốc có hai dòng và đường dẫn ở dòng hai tồn tại. Với oneshot không giữ active, trạng thái inactive (dead) sau khi chạy xong không tự nó có nghĩa là thất bại.

Sau khi kiểm tra thành công mới bật lịch:

~~~bash
systemctl --user enable --now backup-lab.timer
systemctl --user list-timers --all backup-lab.timer
systemctl --user status backup-lab.timer --no-pager
~~~

enable --now vừa cấu hình bật cho vòng đời quản lý tương ứng vừa khởi động timer hiện tại; không thay cho phép thử service. Với Persistent=true, lần bật timer có thể kích hoạt chạy bù. Kiểm tra cột NEXT và LAST, nhưng LAST chỉ chứng minh timer đã kích hoạt, chưa chứng minh sao lưu tốt. Các thao tác xem trạng thái, show, list-timers và daemon-reload được mô tả trong [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Đọc log của cả hai service:

~~~bash
journalctl --user -u backup-lab.service \
  -u backup-lab-alert.service --since today --no-pager
~~~

Tìm BACKUP_OK hoặc BACKUP_FAIL kèm phase và rc. Bộ lọc user unit và thời gian giúp tách đúng lần chạy khỏi log khác. Khả năng truy vấn journal người dùng còn phụ thuộc cấu hình lưu journal của máy; nếu không thấy log, đừng coi là không có lỗi. [journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

## 6. Diễn tập lỗi mà không phá bản sao hay nguồn

Thực hiện trong Bash, dùng tài khoản đã tạo lab. Để tránh timer chen vào phép thử, trước hết dừng nó:

~~~bash
systemctl --user stop backup-lab.timer
cp "$HOME/.local/state/backup-lab/last-success" \
   "$HOME/.local/state/backup-lab/last-success.before-test"

touch "$HOME/.local/state/backup-lab/force-failure"
systemctl --user start backup-lab.service

systemctl --user show backup-lab.service \
  -p Result -p ExecMainCode -p ExecMainStatus
systemctl --user status backup-lab-alert.service --no-pager
cat "$HOME/.local/state/backup-lab/alerts.log"
cmp "$HOME/.local/state/backup-lab/last-success.before-test" \
    "$HOME/.local/state/backup-lab/last-success"
~~~

Lệnh start dự kiến báo thất bại. Đó là kết quả đúng của phép thử, không phải yêu cầu sửa service để mã lỗi biến mất. Handler chạy bất đồng bộ; nếu chưa thấy dòng mới, chờ ngắn rồi xem journal và trạng thái handler.

Tiêu chí đạt:

| Quan sát | Kết quả mong đợi |
|---|---|
| Service sao lưu | Result=exit-code, ExecMainStatus=42 |
| Log sao lưu | BACKUP_FAIL với phase=forced-test |
| Handler | Chạy thành công, thêm dòng ALERT mới |
| Dấu mốc | cmp trả 0, nghĩa là không đổi sau lần thất bại |
| Bản sao cũ | Vẫn tồn tại, không bị script xóa |

Khôi phục hoạt động:

~~~bash
rm -- "$HOME/.local/state/backup-lab/force-failure"
systemctl --user reset-failed backup-lab.service
systemctl --user start backup-lab.service
systemctl --user show backup-lab.service -p Result -p ExecMainStatus
systemctl --user start backup-lab.timer
~~~

Chỉ rm đúng tệp công tắc vừa tạo, không xóa thư mục nguồn, archive hay tệp khóa. reset-failed chỉ xóa trạng thái lỗi đã ghi nhận, không sửa nguyên nhân.

Nếu muốn thử mã 75, mở terminal thứ nhất và giữ khóa bằng lệnh sau trong 30 giây; ở terminal thứ hai chạy service:

~~~bash
flock "$HOME/.local/state/backup-lab/backup.lock" sleep 30
~~~

Mong đợi phase=acquire-lock, rc=75 và không có dấu mốc thành công mới. Chính sách bài lab coi chạy trùng là lỗi cần điều tra; ở hệ thống khác có thể chọn bỏ qua có ghi nhận, nhưng không được âm thầm gọi đó là một bản sao mới thành công.

## 7. Từ ghi log tới thông báo thực sự

Trước khi áp dụng thực tế, thay handler lab bằng một đường thông báo **đã được người phụ trách phê duyệt**: hệ thống giám sát, email nội bộ hoặc dịch vụ trực sự cố. Kiểm thử bằng nhánh lỗi có kiểm soát và xác nhận tận nơi nhận. Không chỉ kiểm tra rằng chương trình gửi trả 0.

Thông báo hữu ích nên có: tên máy, tên công việc, thời điểm, bước lỗi, mã hoặc loại lỗi, tuổi của lần sao lưu tốt gần nhất và hướng dẫn xem log. Không gửi toàn bộ dữ liệu đã sao lưu, token hay mật khẩu vào nội dung cảnh báo.

Cần phân biệt:

- **Ghi nhận lỗi:** tiến trình hoặc service báo không thành công.
- **Gửi cảnh báo:** handler đã chuyển sự kiện ra kênh mong muốn.
- **Tiếp nhận:** người hoặc hệ thống trực thực sự nhận được sự kiện.
- **Xử lý:** có người chịu trách nhiệm, có thông báo phục hồi khi công việc tốt trở lại.

Handler cũng có thể lỗi do mất mạng, hết đĩa hoặc thông tin xác thực hết hạn. Theo dõi chính handler, đặt giới hạn thời gian, chống lặp và gom các cảnh báo cùng một sự cố. Không tạo chuỗi OnFailure gọi ngược vô hạn.

### Phát hiện “không chạy”

Một bộ kiểm tra độc lập nên báo động nếu dấu mốc thành công quá cũ hoặc chưa từng tồn tại. Không dùng thời gian sửa thư mục archive: thao tác thủ công hoặc tệp dở dang có thể làm nó trông mới.

Ví dụ chính sách cho máy được kỳ vọng luôn bật: lịch mỗi 24 giờ, cho phép trễ và thời gian xử lý, cảnh báo khi quá **26 giờ** chưa có lần tốt. Đây là ngưỡng minh họa, không phải khuyến nghị chung. Nó không đáp ứng yêu cầu mất dữ liệu tối đa chỉ một giờ; khi đó phải tăng tần suất và đánh giá lại toàn bộ chuỗi sao lưu.

Dấu mốc cục bộ không tự cảnh báo khi máy hỏng hoàn toàn. Trong vận hành thật, hệ thống khác cần biết cả tín hiệu thành công và thời điểm đáng lẽ phải nhận nó. Chạy bộ kiểm tra trên cùng máy chỉ giải quyết một phần vấn đề.

## 8. Chẩn đoán theo triệu chứng

| Triệu chứng | Kiểm tra trước |
|---|---|
| Có lịch nhưng không có lần chạy mới | User manager còn hoạt động không, timer đã bật chưa, NEXT là lúc nào, máy có tắt không |
| Chạy tay tốt nhưng service lỗi | HOME, PATH, quyền thực thi, quyền đọc nguồn/ghi đích, cú pháp unit |
| Archive xuất hiện nhưng service failed | phase trong log, lỗi phục hồi thử, diff, bước công bố hoặc ghi dấu mốc |
| rc=75 | Có tiến trình đang giữ khóa; không xóa khóa để ép chạy song song |
| failed nhưng không thấy ALERT | OnFailure đã nạp chưa, handler có chạy/lỗi không, journal và alerts.log có ghi mới không |
| Timer inactive sau chỉnh sửa | daemon-reload rồi kiểm tra lại trạng thái timer; sửa file không tự cập nhật mọi cấu hình đang nạp |
| Dấu mốc cũ mà không có failed | Có thể tác vụ chưa được kích hoạt; kiểm tra đường phát hiện không chạy |

Với đích là ổ gắn ngoài hoặc share mạng, phải kiểm tra đúng thiết bị đã được gắn trước khi ghi. Một thư mục tồn tại chưa chứng minh đó là ổ sao lưu mong muốn. Không để chương trình vô tình ghi vào thư mục trống trên ổ hệ điều hành khi ổ đích vắng mặt.

Bài lab không có chính sách lưu giữ nên dữ liệu sẽ tăng sau mỗi lần chạy. Khi kết thúc học, dừng lịch bằng:

~~~bash
systemctl --user disable --now backup-lab.timer
~~~

Lệnh này không xóa archive, marker hay script. Xem và quyết định riêng những tệp lab nào được bỏ; không mang lệnh xóa hàng loạt vào một lịch sao lưu chưa kiểm chứng.

## 9. Bài tập tự kiểm tra

### Đề bài

1. Sau khi chạy bình thường, nêu ba bằng chứng độc lập cho biết công việc đạt hợp đồng.
2. Nếu thêm “printf 'done'” sau lệnh sao lưu lỗi và không exit rõ ràng, bộ lập lịch có thể nhận mã nào?
3. Máy ngừng hoạt động ba ngày. Vì sao Persistent=true không tạo lại ba bản chụp lịch sử của ba ngày đó?
4. Một cảnh báo đã có trong journal nhưng người trực không nhận tin. Phần nào của hệ thống chưa được kiểm chứng?
5. Trong lab, dừng timer nhưng giữ nguyên script. Sau 26 giờ, cơ chế nào cần phát hiện tình huống này?

### Gợi ý đối chiếu

1. Kết quả service thành công, log BACKUP_OK, dấu mốc trỏ tới bản đã công bố và phục hồi thử thành công. Chỉ nhìn một tệp .tar là chưa đủ.
2. Có thể nhận 0 từ lệnh ghi thông báo cuối cùng. Phải lưu và truyền mã lỗi cần quan sát.
3. Chạy bù chỉ sao lưu trạng thái hiện có; dữ liệu lịch sử chưa từng được sao lưu không thể được tạo ngược bằng bộ lập lịch.
4. Đường truyền và tiếp nhận cảnh báo bên ngoài, không phải riêng quá trình ghi log.
5. Giám sát độ mới của lần thành công gần nhất, tốt nhất từ một hệ thống độc lập.

## Kết luận

Lịch sao lưu đáng tin cậy cần một vòng khép kín: **kích hoạt được, kiểm tra đúng, giữ mã lỗi, ghi nhận đủ, báo tới đúng nơi và phát hiện cả khi không chạy**. Hãy diễn tập đường thất bại trước khi tin vào lịch, và luôn giữ phục hồi thử là một phần của tiêu chí thành công.

