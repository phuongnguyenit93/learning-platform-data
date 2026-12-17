# Quản lý anacron, at và tác vụ không chạy đúng lịch

## Mục tiêu và phạm vi

Trong chương **Tự động hóa vận hành** của module **OPERATING_SYSTEM_LINUX**, bài này tập trung vào ba việc:

- Chọn `anacron` cho công việc định kỳ trên máy không bật liên tục.
- Dùng `at` để xếp một công việc chạy một lần.
- Điều tra tác vụ bị trễ, bị bỏ qua hoặc đã khởi chạy nhưng không tạo kết quả.

Môi trường thực hành là Ubuntu 24.04 LTS với systemd. Máy dùng bản LTS khác cần đối chiếu `man` và cấu hình gói đang cài, đặc biệt sau nâng cấp. Bài chỉ dùng tác vụ tạo báo cáo dung lượng trên máy được phép quản trị; không tự động khởi động lại dịch vụ, nâng cấp gói hay xóa dữ liệu.

## 1. Phân biệt lịch chạy với kết quả công việc

Một tác vụ có ít nhất bốn mốc cần quan sát:

~~~text
Khai báo lịch → Được bộ lập lịch xét → Tiến trình bắt đầu → Kết quả được xác minh
~~~

Ví dụ, việc hàng đợi không còn một job chỉ cho thấy job không còn ở trạng thái chờ. Muốn kết luận báo cáo đã tạo thành công, cần xem log và chính tệp báo cáo.

| Nhu cầu | Công cụ phù hợp | Điểm cần kiểm tra |
|---|---|---|
| Công việc hằng ngày trên laptop thường tắt ban đêm | `anacron` | Máy có được kích hoạt để xét việc đến hạn không? |
| Chạy một báo cáo sau vài phút, không lặp lại | `at` | Job thuộc ai, thời điểm nào, `atd` có chạy không? |
| Lịch lặp theo giờ/phút trên máy luôn hoạt động | `cron` | Không nên mặc định có cơ chế chạy bù |
| Lịch có quản lý service và trạng thái bằng systemd | systemd timer | Kiểm tra cả timer lẫn service được kích hoạt |

`anacron` xét chu kỳ theo ngày và lưu ngày thực thi; `atd` là dịch vụ xử lý các job của `at`. Đó là hai cơ chế riêng, không phải hai cách sửa cùng một crontab. Xem [anacron(8) của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man8/anacron.8.html) và [atd(8) của gói at](https://manpages.debian.org/bookworm/at/atd.8.en.html).

**Ví dụ suy luận:** một công việc hằng ngày bị bỏ lỡ trong ba ngày tắt máy thường chỉ cần tạo báo cáo trạng thái hiện tại một lần khi máy hoạt động lại. Nếu nghiệp vụ yêu cầu đủ ba báo cáo theo từng ngày, chương trình phải tự quản lý các ngày còn thiếu. Bộ lập lịch không tự tái tạo dữ liệu lịch sử.

## 2. Đọc và quản lý cấu hình anacron

### 2.1. Cấu trúc anacrontab

Dạng một dòng công việc:

~~~text
period_days delay_minutes job_identifier command
~~~

Ví dụ minh họa, chưa cần thêm vào hệ thống:

~~~text
1        10       local-disk-report      /usr/local/sbin/local-disk-report
7        20       local-weekly-report    /usr/local/sbin/local-weekly-report
@monthly 30       local-monthly-report   /usr/local/sbin/local-monthly-report
~~~

`1` và `7` là chu kỳ ngày; `10`, `20`, `30` là độ trễ phút sau khi anacron xét job đến hạn, không phải giờ trong ngày. `@monthly` diễn đạt chu kỳ tháng, không đồng nhất với 30 ngày. ID là duy nhất, không chứa khoảng trắng hoặc dấu `/`, đồng thời được dùng đặt tên tệp timestamp. Không thêm cột người dùng như trong `/etc/crontab`.

Cấu hình có thể chứa dòng môi trường:

~~~text
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
~~~

Đối chiếu cú pháp với [anacrontab(5) của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man5/anacrontab.5.html).

### 2.2. Ai gọi anacron?

Trên Ubuntu dựa trên systemd, kiểm tra unit thực tế trước khi thay đổi:

~~~bash
systemctl list-timers --all anacron.timer
systemctl status anacron.timer anacron.service --no-pager
systemctl cat anacron.timer anacron.service
~~~

Các lệnh này cho biết lịch kích hoạt, trạng thái và nội dung unit, kể cả phần ghi đè. Một lần chạy anacron kết thúc thì service có thể trở về `inactive`; riêng trạng thái đó chưa đủ kết luận có lỗi. Tham khảo ý nghĩa các lệnh ở [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Bản gói được tài liệu Ubuntu 24.04 mô tả có lịch kích hoạt theo giờ trong khoảng 07:30–23:30 giờ địa phương và có hạn chế khi dùng pin. Vì thế, “đã bật laptop” chưa đủ để suy ra “job phải chạy ngay”. Cần xem điều kiện nguồn điện và timer trên chính máy. Không chép tùy chọn của bản phân phối khác vào Ubuntu chỉ vì cùng tên anacron. [Tài liệu anacron của Ubuntu, phần cấu hình Debian](https://manpages.ubuntu.com/manpages/noble/man8/anacron.8.html).

### 2.3. Kiểm tra không đồng nghĩa thực thi

| Tùy chọn | Mục đích |
|---|---|
| `-T` | Kiểm tra cú pháp cấu hình, không chạy công việc |
| `-t FILE` | Dùng cấu hình riêng |
| `-S DIR` | Dùng thư mục timestamp riêng |
| `-d` | Giữ tiến trình ở foreground để quan sát |
| `-n` | Bỏ độ trễ, không tự bỏ kiểm tra timestamp |
| `-f` | Ép chạy dù timestamp chưa đến hạn |
| `-s` | Chạy tuần tự |
| `-u` | Chỉ cập nhật timestamp, không thực thi công việc |

`-n` đã bao hàm chạy tuần tự. Không dùng `-u` như cách “sửa lỗi chạy thiếu”: thao tác này có thể làm một job chưa thực sự chạy bị coi là đã được xét cho ngày hiện tại. Chỉ ép chạy sau khi đánh giá tác động. [Các tùy chọn anacron](https://manpages.ubuntu.com/manpages/noble/man8/anacron.8.html).

## 3. Dùng at để chạy một lần

`at` nhận câu lệnh từ đầu vào hoặc tệp. Các lệnh quản lý cơ bản:

~~~bash
atq                  # Các job đang chờ của tài khoản hiện tại
sudo atq             # Toàn bộ tài khoản, chỉ khi có quyền quản trị
~~~

Sau khi biết ID thực tế của job cần kiểm tra:

~~~text
at -c JOB_ID          # Xem nội dung đã lưu, không chạy job
atrm JOB_ID           # Hủy đúng job đang chờ đó
~~~

`JOB_ID` ở trên là chỗ cần thay, không phải chuỗi nhập nguyên văn. Đọc nội dung trước khi hủy; không hủy hàng loạt job của người khác.

Có thể hẹn bằng `now + 2 minutes`, hoặc dùng `-t` với dạng `[[CC]YY]MMDDhhmm[.ss]`. Dùng `-v` để xem thời điểm được hiểu. Công việc thực thi qua `/bin/sh`; thư mục làm việc, umask và nhiều biến môi trường được lưu khi nộp, nhưng không phải toàn bộ. Đừng dựa vào alias hay shell tương tác. Nội dung xem bằng `at -c` có thể chứa biến môi trường nhạy cảm, không gửi nguyên bản vào kênh hỗ trợ công khai. [Tài liệu at(1) của gói at](https://manpages.debian.org/bookworm/at/at.1.en.html).

### Quyền nộp job

Theo [at.allow(5) của Ubuntu](https://manpages.ubuntu.com/manpages/jammy/man5/at.allow.5.html):

- Có `/etc/at.allow`: chỉ các tài khoản được liệt kê được nộp job.
- Không có `at.allow`: xét `/etc/at.deny` và cho phép tài khoản không bị liệt kê.
- Cả hai không tồn tại: chỉ superuser được dùng.
- `at.deny` rỗng không phải cấm tất cả; đó là không chặn tài khoản nào theo tệp này.

Không xóa tệp kiểm soát truy cập để chữa lỗi “permission denied”. Trước hết xác nhận tài khoản nào được phép thực hiện công việc.

## 4. Ví dụ xuyên suốt: báo cáo dung lượng an toàn

### 4.1. Yêu cầu và điều kiện

Một laptop Ubuntu cần:

1. Tạo báo cáo dung lượng phân vùng gốc theo chu kỳ hằng ngày, kể cả khi máy không bật liên tục.
2. Tạo thêm một báo cáo một lần sau hai phút để thử quy trình.
3. Ghi bằng chứng bắt đầu, hoàn thành và vị trí kết quả.

Bài thực hành dùng Bash tương tác, tài khoản thường và một thư mục mới trong home. Không sửa `/etc/anacrontab` hay timestamp hệ thống. Các lệnh dưới đây dành cho người học thực hiện trên máy lab; chúng không phải kết quả đã được chạy sẵn.

Kiểm tra gói và dịch vụ:

~~~bash
command -v anacron at atq atrm
systemctl status atd.service --no-pager
~~~

Nếu thiếu gói, trên máy lab mà bạn được phép thay đổi:

~~~bash
sudo apt update
sudo apt install anacron at
sudo systemctl enable --now atd.service
~~~

Lệnh cuối có thể làm những job đang chờ đến hạn được xử lý. Trên máy dùng chung, kiểm tra `sudo atq` và kế hoạch vận hành trước khi bật dịch vụ. Gói `at` của Ubuntu 24.04 cung cấp cả các lệnh hàng đợi và `atd.service`. [Danh sách tệp gói at của Ubuntu](https://packages.ubuntu.com/noble/amd64/at/filelist).

### 4.2. Tạo chương trình báo cáo

Chạy các bước trong cùng một phiên Bash để giữ biến `LAB`:

~~~bash
LAB=$(mktemp -d "$HOME/ops-schedule.XXXXXX")
mkdir -p "$LAB/bin" "$LAB/out" "$LAB/spool"
printf 'Thu muc lab: %s\n' "$LAB"

cat > "$LAB/bin/report" <<'EOF'
#!/bin/sh
set -eu
umask 077

base=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
tag=${1:-manual}
case "$tag" in
    daily|once|manual) ;;
    *) printf 'Nhan bao cao khong hop le\n' >&2; exit 64 ;;
esac

printf 'START tag=%s time=%s\n' "$tag" "$(/usr/bin/date -Is)"
tmp=$(/usr/bin/mktemp "$base/out/.report.XXXXXX")
trap '/usr/bin/rm -f -- "$tmp"' 0
trap 'exit 1' HUP INT TERM

{
    printf 'generated_at=%s\n' "$(/usr/bin/date -Is)"
    /usr/bin/df -h /
} > "$tmp"

/usr/bin/mv -- "$tmp" "$base/out/$tag.txt"
printf 'END tag=%s rc=0 file=%s\n' "$tag" "$base/out/$tag.txt"
EOF

chmod 700 "$LAB/bin/report"
/bin/sh "$LAB/bin/report" manual >> "$LAB/run.log" 2>&1
cat "$LAB/run.log"
cat "$LAB/out/manual.txt"
~~~

Đây là mã minh họa tự xây dựng: tệp tạm nằm cùng thư mục đầu ra, chỉ được đổi tên sau khi tạo báo cáo xong. Nếu `df` thất bại, script không ghi dòng `END ... rc=0`. Kết quả mới thay thế báo cáo cùng nhãn, không nối vô hạn nội dung vào tệp dữ liệu.

Trong thực tế, vẫn cần kiểm tra dung lượng trống, quyền thư mục và thời điểm báo cáo. Một dòng `END` cũ không chứng minh lần hẹn mới đã thành công.

### 4.3. Kiểm tra anacron bằng cấu hình riêng

~~~bash
cat > "$LAB/anacrontab" <<EOF
PATH=/usr/bin:/bin
1 0 lab-daily /bin/sh "$LAB/bin/report" daily >> "$LAB/run.log" 2>&1
EOF

anacron -T -t "$LAB/anacrontab"
printf 'syntax_rc=%s\n' "$?"
~~~

Kỳ vọng `syntax_rc=0`. Nếu khác 0, sửa cú pháp trước, chưa chạy bước tiếp theo. Trong bản cấu hình được tạo, `$LAB` đã được Bash thay thành đường dẫn tuyệt đối.

Chạy job lab đến hạn mà không chờ:

~~~bash
anacron -d -n -t "$LAB/anacrontab" -S "$LAB/spool" lab-daily
cat "$LAB/spool/lab-daily"
cat "$LAB/out/daily.txt"
tail -n 10 "$LAB/run.log"
~~~

Vì spool mới chưa có timestamp, job đủ điều kiện chạy. Tệp timestamp thường hiển thị ngày theo dạng `YYYYMMDD`, không phải giờ hẹn.

Chạy lại nguyên lệnh anacron một lần nữa trong cùng ngày rồi đếm:

~~~bash
anacron -d -n -t "$LAB/anacrontab" -S "$LAB/spool" lab-daily
grep -c '^END tag=daily rc=0 ' "$LAB/run.log"
~~~

Nếu không có lần chạy nào khác, số đếm vẫn là `1`. Đó là điều kiện đến hạn đang hoạt động, không phải “anacron không chạy”. Muốn thử lại sau khi sửa script lab:

~~~bash
anacron -d -f -n -t "$LAB/anacrontab" -S "$LAB/spool" lab-daily
~~~

**Giới hạn quan trọng:** chỉ dùng `-f` ở đây với cấu hình riêng, spool riêng và đúng ID lab. Không bỏ các tham số rồi ép toàn bộ công việc hệ thống.

### 4.4. Hẹn một lần bằng at

~~~bash
printf '%s\n' "/bin/sh \"$LAB/bin/report\" once >> \"$LAB/run.log\" 2>&1" \
    | at -v now + 2 minutes
atq
~~~

Ghi lại ID và thời điểm mà `at` trả về. Dòng được nộp chứa đường dẫn tuyệt đối, không phụ thuộc việc biến `LAB` còn tồn tại khi job chạy.

Trước thời điểm hẹn, dùng `at -c JOB_ID` với ID vừa ghi để xác nhận đúng đường dẫn và nhãn `once`. Nếu nộp nhầm, hủy đúng ID bằng `atrm JOB_ID` rồi nộp lại; sửa tệp lệnh nguồn không tự sửa nội dung đã nằm trong hàng đợi.

Sau thời điểm hẹn, kiểm tra:

~~~bash
atq
tail -n 10 "$LAB/run.log"
cat "$LAB/out/once.txt"
~~~

Đối chiếu ba dấu hiệu: job không còn chờ, có `END tag=once rc=0` mới, báo cáo có `generated_at` phù hợp. Nếu chưa đủ bằng chứng, dùng quy trình chẩn đoán ở phần sau thay vì lập tức nộp thêm job.

### 4.5. Bàn giao hoặc kết thúc lab

Ghi lại đường dẫn `LAB`, ID đã nộp và kết quả quan sát. Nếu còn job lab đang chờ mà không muốn chạy, hủy đúng ID rồi xác minh lại `atq`. Giữ thư mục lab để đọc log; không cần dùng lệnh xóa đệ quy.

Cấu hình riêng này chỉ được thực thi khi bạn gọi anacron. Nó **chưa tự đăng ký lịch định kỳ**. Khi triển khai thật, phải chọn một nơi kích hoạt được quản lý, tài khoản tối thiểu cần thiết và cơ chế giám sát. Không đồng thời đăng ký cùng tác vụ ở anacron, cron và timer.

## 5. Chẩn đoán tác vụ không chạy đúng lịch

### 5.1. Ghi lại bằng chứng trước khi thay đổi

Lập một bản ghi ngắn:

~~~text
Tên/ID:
Tài khoản thực thi:
Bộ lập lịch và tệp khai báo:
Thời điểm kỳ vọng, kèm múi giờ:
Lần chạy thực tế gần nhất:
Log và kết quả đầu ra:
Thay đổi gần đây:
~~~

Dùng mốc thời gian nhất quán:

~~~bash
date -Is
timedatectl status
~~~

`timedatectl status` cho biết đồng hồ, múi giờ và trạng thái đồng bộ thời gian. Không đổi múi giờ hoặc chỉnh lùi đồng hồ chỉ để thử lịch trên máy đang phục vụ. [Tài liệu timedatectl](https://www.freedesktop.org/software/systemd/man/latest/timedatectl.html).

### 5.2. Kiểm tra theo lớp

Các hướng điều tra sau là cách suy luận từ bằng chứng, không phải cam kết rằng mọi hệ thống sẽ ghi cùng một thông báo:

| Hiện tượng | Kiểm tra đầu tiên | Hướng xử lý có kiểm soát |
|---|---|---|
| `at` từ chối nộp | Tài khoản hiện tại, `at.allow`/`at.deny` | Sửa chính sách chỉ khi đúng quyền được cấp |
| Job `at` đã quá giờ nhưng còn chờ | `atd.service`, giờ thực tế, loại queue | Khôi phục dịch vụ sau khi xem tác động đến hàng đợi |
| Anacron không có dấu hiệu được gọi | Timer, unit bị disable/mask, điều kiện nguồn điện | Khắc phục nguồn kích hoạt; chưa ép chạy tất cả job |
| Anacron nói job chưa đến hạn | Đúng ID, đúng spool, timestamp | So sánh ngày và chu kỳ trước khi dùng `-f` |
| Có bắt đầu nhưng không có kết quả mới | stderr, mã thoát, quyền ghi, dung lượng trống | Sửa chương trình hoặc tài nguyên phụ thuộc |
| Chạy tay được nhưng chạy lịch lỗi | Shell, đường dẫn, thư mục, môi trường, đầu vào tương tác | Khai báo môi trường rõ và bỏ phụ thuộc terminal |
| Công việc chạy hai lần | Các nơi cùng đăng ký, ID khác nhau, thao tác ép chạy | Chọn một nguồn lịch và ghi nhận lần thử thủ công |
| Script trong `cron.daily` bị bỏ qua | Quyền thực thi và quy tắc chọn tên của `run-parts` | Kiểm tra bằng chế độ chỉ liệt kê |

Không bắt đầu bằng `chmod 777`, xóa spool hoặc khởi động lại máy. Những thao tác đó có thể làm mất bằng chứng hoặc tạo thêm lần thực thi.

### 5.3. Đọc log đúng phạm vi

~~~bash
sudo journalctl -u atd.service --since "today" --no-pager
sudo journalctl -u anacron.service --since "today" --no-pager
sudo journalctl -t anacron --since "today" --no-pager
~~~

Bộ lọc `-u` chọn unit, `-t` chọn định danh syslog. Không có kết quả có thể do khoảng thời gian, quyền xem hoặc chính sách lưu log; chưa đủ để nói chưa từng chạy. Xem [journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

Dịch vụ lập lịch và chương trình con có thể ghi ở các nơi khác nhau. Trong lab, stdout/stderr của script đã chuyển vào `run.log`; cần đọc tệp này cùng journal. Trên máy dùng rsyslog, có thể cần đối chiếu log hệ thống theo cấu hình thực tế. Không mặc định email thông báo luôn hoạt động nếu chưa cấu hình gửi thư.

### 5.4. Những bẫy cần phân biệt

**Timestamp không phải biên nhận nghiệp vụ thành công.** Anacron ghi ngày sau khi câu lệnh kết thúc. Vì vậy, kiểm tra thêm mã thoát được ứng dụng ghi nhận và đầu ra hợp lệ. Khi job lỗi, đừng mặc định lần gọi anacron kế tiếp sẽ tự thử lại trong cùng ngày.

**Queue batch không phải hạn chót.** Công việc batch và queue chữ hoa chịu điều kiện tải; thời điểm đã đến nhưng tải chưa phù hợp có thể làm job tiếp tục chờ. Kiểm tra dòng lệnh cấu hình `atd` thay vì đoán ngưỡng tải. `atd` cũng không hỗ trợ spool nằm trên NFS. [atd(8)](https://manpages.debian.org/bookworm/at/atd.8.en.html), [quy tắc queue trong at(1)](https://manpages.debian.org/bookworm/at/at.1.en.html).

**run-parts có bộ lọc tên.** Khi cấu hình dùng `run-parts` mặc định, tên như `backup.sh` có dấu chấm có thể không được chọn. Kiểm tra không thực thi:

~~~bash
run-parts --test /etc/cron.daily
~~~

`--test` chỉ in danh sách script sẽ chạy; vẫn cần xem quyền thực thi và cú pháp script. Không đổi sang lệnh chạy cả thư mục chỉ để “xem có lỗi không”. [run-parts(8) của Debian](https://manpages.debian.org/bookworm/debianutils/run-parts.8.en.html).

**Chạy bù không đồng nghĩa tự đánh thức máy.** Với systemd, `Persistent=true` giúp một calendar timer xử lý lần kích hoạt bị lỡ khi timer không hoạt động; `WakeSystem=` là tùy chọn khác, phụ thuộc hỗ trợ phần cứng. Cũng cần xét độ chính xác và độ trễ ngẫu nhiên của timer khi so thời điểm kỳ vọng. [Tài liệu systemd.timer](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html).

## 6. Đưa tác vụ vào vận hành

Trước khi dùng với dữ liệu thật, cần thống nhất:

- **Một chủ sở hữu và một nguồn lịch:** ai sửa script, ai hủy job, ai nhận cảnh báo?
- **Quyền tối thiểu:** chương trình chỉ cần đọc dung lượng không nên mặc định chạy root.
- **Đầu vào không tương tác:** không đợi mật khẩu, xác nhận hoặc terminal.
- **Dấu vết kết quả:** ghi thời điểm, ID lần chạy, mã thoát và đầu ra có thể kiểm tra.
- **Chính sách chạy lại:** nếu thực thi hai lần, có tạo báo cáo trùng hoặc thay đổi dữ liệu không?
- **Phụ thuộc sẵn sàng:** sau khi boot, mạng hoặc ổ gắn ngoài có thể chưa dùng được.
- **Giới hạn thời gian và tài nguyên:** job treo phải có người hoặc cơ chế phát hiện.
- **Log có giới hạn lưu giữ:** không để lịch báo cáo làm đầy đĩa.

Nếu một chương trình có thể bị gọi từ nhiều nguồn, có thể dùng khóa chung:

~~~bash
flock -n /duong-dan-noi-bo/bao-cao.lock /duong-dan-tuyet-doi/bao-cao
~~~

Đây là dạng lệnh minh họa, cần thay đường dẫn và cấp quyền đúng trước khi triển khai. `-n` không chờ khóa; cần ghi nhận trường hợp không lấy được khóa thay vì coi đó là thành công. Mọi nguồn gọi phải dùng cùng khóa và filesystem phải hỗ trợ. [flock(1)](https://manpages.debian.org/bookworm/util-linux/flock.1.en.html).

Không dùng khóa như sự thay thế cho thiết kế chạy lại an toàn. Một tác vụ vẫn có thể đã thực hiện một phần trước khi lỗi.

## 7. Tự kiểm tra

1. Vì sao laptop bật lúc 09:00 chưa chắc chạy ngay job có độ trễ 10 phút?
2. `anacron -n` và `anacron -f` khác nhau ở đâu?
3. `atq` trống có đủ chứng minh báo cáo thành công không?
4. Vì sao đổi ID anacron phải được đánh giá như thay đổi trạng thái lịch?
5. Bạn kiểm tra gì trước khi chạy lại một job đã báo lỗi?

### Gợi ý đối chiếu

1. Cần chờ nguồn kích hoạt xét job, điều kiện nguồn điện và điều kiện đến hạn; độ trễ không mặc nhiên tính từ lúc bật máy.
2. `-n` bỏ chờ độ trễ; `-f` bỏ qua timestamp. Không nhầm kiểm tra cú pháp `-T` với thực thi.
3. Chưa đủ. Cần dấu hoàn thành mới và nội dung đầu ra hợp lệ.
4. ID gắn với tên timestamp; ID mới có thể không dùng trạng thái cũ và làm phát sinh lần chạy khác.
5. Xác nhận phần việc đã thực hiện, khả năng chạy lại an toàn, log lỗi và tài nguyên liên quan; sau đó mới chọn cách thử lại đúng phạm vi.

**Điểm cần nhớ:** sửa lịch chỉ giải quyết thời điểm được gọi. Vận hành đáng tin cậy còn cần xác minh công việc đã hoàn thành đúng, trong đúng tài khoản và không tạo tác dụng phụ khi chạy lại.

