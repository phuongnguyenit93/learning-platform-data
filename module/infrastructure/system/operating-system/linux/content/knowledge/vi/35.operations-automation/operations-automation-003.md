# Tạo systemd timer và theo dõi lần thực thi gần nhất

## Mục tiêu và phạm vi

Trong chương **Tự động hóa vận hành** của module `OPERATING_SYSTEM_LINUX`, bài này dùng Ubuntu để tạo một công việc định kỳ chỉ đọc thông tin dung lượng, rồi thu thập bằng chứng về lần chạy gần nhất. Đây là thao tác quản trị trên máy thuộc quyền quản lý của bạn, không phải cơ chế chạy lệnh trên máy của người khác.

Sau bài học, bạn cần làm được bốn việc:

- Tách cấu hình **việc cần làm** khỏi **thời điểm thực hiện**.
- Cài đặt, kiểm tra, bật và dừng một timer cấp hệ thống.
- Phân biệt lần timer kích hoạt với lần chương trình thực thi thành công.
- Đối chiếu trạng thái, dấu thời gian và journal trước khi kết luận.

Thực hành trên Ubuntu có systemd làm trình quản lý hệ thống, tốt nhất là máy ảo thử nghiệm. Các lệnh có `sudo` chỉ dùng khi bạn được phép quản trị máy. Không sửa timer của APT, Snap hoặc dịch vụ đang vận hành để làm bài tập.

## 1. Ba thành phần cần quan sát

```text
learn-disk-report.timer
       | đến hạn
       v
learn-disk-report.service
       | chạy df, thu mã thoát
       v
journal: đầu ra và thông báo vòng đời của dịch vụ
```

Timer quản lý lịch; service mô tả chương trình. Nếu không đặt `Unit=`, timer gọi service cùng tên gốc. Timer không tạo thêm bản chạy song song khi service đích vẫn active. Với tác vụ lặp, tránh `RemainAfterExit=yes`: service có thể giữ active sau khi chương trình kết thúc, cản lần kích hoạt tiếp theo. [Tài liệu systemd.timer](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html).

Với `Type=oneshot`, systemd chờ lệnh kết thúc. Nếu không giữ trạng thái bằng `RemainAfterExit`, service chạy xong có thể trở về `inactive (dead)`; đây không tự động là lỗi. [Tài liệu systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html).

Vì vậy, một báo cáo vận hành cần trả lời riêng:

| Câu hỏi | Bằng chứng cần tìm |
|---|---|
| Lịch còn hoạt động không? | Trạng thái timer và lần đến hạn tiếp theo |
| Timer kích hoạt gần nhất lúc nào? | Cột `LAST` hoặc `LastTriggerUSec` |
| Chương trình có thực sự chạy không? | Dấu thời gian tiến trình và journal của service |
| Lần đó thành công không? | Kết quả service, cách tiến trình kết thúc và đầu ra |
| Kết quả có đáp ứng mục đích không? | Nội dung báo cáo, không chỉ mã thoát |

Ví dụ, `df` trả về thành công không có nghĩa phân vùng còn nhiều chỗ trống. Nó chỉ chứng tỏ thao tác truy vấn hoàn tất; tỷ lệ sử dụng cao vẫn cần được người vận hành đánh giá.

## 2. Chọn kiểu lịch

Hai lựa chọn thường gặp:

- `OnCalendar=hourly`: theo giờ lịch, không phải một giờ sau lúc bật timer.
- `OnBootSec=5min` kết hợp `OnUnitActiveSec=1h`: mốc đầu sau khởi động, các mốc sau tương đối với lần service được kích hoạt.

Muốn tính khoảng nghỉ từ lúc service kết thúc, xem `OnUnitInactiveSec=` thay vì nhầm với `OnUnitActiveSec=`. Nhiều biểu thức trong một timer là các điều kiện kích hoạt thay thế nhau, không phải điều kiện phải đồng thời đúng.

Với lịch calendar, `Persistent=true` cho phép kích hoạt bù khi timer hoạt động lại sau khoảng bỏ lỡ; không chạy lại từng mốc đã mất. `RandomizedDelaySec=` thêm độ trễ ngẫu nhiên; `AccuracySec=` cho phép gom lần đánh thức trong một cửa sổ thời gian. [Ý nghĩa các tùy chọn timer](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html).

Trong bài, chọn lịch hàng giờ vì báo cáo dung lượng không cần độ chính xác thời gian thực. Trước khi cài đặt, xem cách systemd diễn giải lịch:

```bash
systemd-analyze calendar --iterations=3 'hourly'
```

Có thể dùng biểu thức tường minh như `*-*-* 09:00:00` cho 09:00 mỗi ngày theo múi giờ máy, hoặc thêm `UTC` nếu yêu cầu lịch theo UTC. Kiểm tra múi giờ thay vì mặc định máy chủ đang dùng giờ Việt Nam:

```bash
timedatectl status
systemd-analyze calendar --iterations=3 '*-*-* 09:00:00 UTC'
```

Cú pháp thời gian được mô tả trong [systemd.time](https://www.freedesktop.org/software/systemd/man/latest/systemd.time.html). `systemd-analyze calendar` giúp xem các mốc của biểu thức; nó không mô phỏng toàn bộ tải máy, thời gian thực thi hay độ trễ ngẫu nhiên của unit. [Tài liệu systemd-analyze](https://www.freedesktop.org/software/systemd/man/latest/systemd-analyze.html).

## 3. Bài thực hành: báo cáo dung lượng phân vùng gốc

### 3.1. Yêu cầu và kiểm tra đầu vào

Yêu cầu của bài:

- Mỗi giờ truy vấn dung lượng hệ thống tệp chứa `/`.
- Đưa kết quả vào journal, không tạo tệp báo cáo tùy ý.
- Không chạy chương trình báo cáo bằng quyền root.
- Có thể chạy thử thủ công, xem kết quả, dừng lịch và gỡ bỏ sau bài học.

Kiểm tra môi trường:

```bash
ps -p 1 -o comm=
systemctl --version
command -v df
test -x /usr/bin/df && echo 'df is executable'
```

PID 1 cần là `systemd`. Nếu đang ở container hoặc WSL không bật systemd, chuyển sang môi trường thực hành phù hợp; không cố dùng `systemctl` với một trình quản lý không tồn tại.

Kiểm tra tên dự kiến chưa được dùng:

```bash
systemctl cat learn-disk-report.service
systemctl cat learn-disk-report.timer
```

Thông báo không tìm thấy unit là điều có thể mong đợi ở bước này. Nếu đã có cấu hình hoặc drop-in cùng tên, dừng và chọn tên riêng cho bài lab; không ghi đè cấu hình của người khác. Trong các bước bên dưới, dùng thống nhất tên `learn-disk-report` khi tên đó còn trống.

### 3.2. Tạo service

Mở tệp mới:

```bash
sudoedit /etc/systemd/system/learn-disk-report.service
```

Nội dung:

```ini
[Unit]
Description=Learning lab - root filesystem space report

[Service]
Type=oneshot
DynamicUser=yes
ExecStart=/usr/bin/df -h /
TimeoutStartSec=30s
StandardOutput=journal
StandardError=journal
SyslogIdentifier=learn-disk-report
```

Thiết kế này không có script tải từ mạng, không xóa dữ liệu và không sửa cấu hình lưu trữ. `df -h /` chỉ đọc thống kê dung lượng của hệ thống tệp chứa `/`; nó không duyệt dung lượng từng thư mục.

`DynamicUser=yes` cấp danh tính tạm thời cho lần chạy thay vì dùng root, trừ khi tên tài khoản tương ứng đã tồn tại sẵn thì systemd dùng tài khoản đó. Không thiết kế dữ liệu bền vững dựa vào UID tạm thời. `StandardOutput` và `StandardError` định tuyến đầu ra đến journal. [Môi trường thực thi và DynamicUser](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html).

`TimeoutStartSec=30s` là giới hạn có chủ đích cho tác vụ nhỏ này, không phải giá trị mặc định phù hợp với mọi công việc. Không sao chép giới hạn đó nguyên xi cho một tác vụ sao lưu kéo dài. Không cần phần `[Install]` cho service ở đây: bài sẽ bật lịch timer, không cấu hình service chạy riêng lúc khởi động.

### 3.3. Tạo timer

```bash
sudoedit /etc/systemd/system/learn-disk-report.timer
```

Nội dung:

```ini
[Unit]
Description=Learning lab - hourly disk report schedule

[Timer]
OnCalendar=hourly
Persistent=true
RandomizedDelaySec=30s
AccuracySec=1s
Unit=learn-disk-report.service

[Install]
WantedBy=timers.target
```

Đây là cấu hình mẫu do bài học lựa chọn, không phải yêu cầu chung cho mọi máy chủ. Lịch danh nghĩa ở đầu mỗi giờ được thêm tối đa 30 giây trễ ngẫu nhiên, rồi chịu cửa sổ chính xác một giây; tải hệ thống vẫn có thể khiến công việc bắt đầu muộn hơn. Đừng dùng nó cho yêu cầu bắt buộc đúng một giây cụ thể.

`Unit=` được viết tường minh để người đọc nhìn thấy liên kết, dù hai unit đã cùng tên gốc. Không thêm `OnBootSec=` vào ví dụ này nếu không có nhu cầu chạy thêm sau khởi động.

### 3.4. Kiểm tra và chạy thử service trước

Kiểm tra cú pháp và các tham chiếu trước khi bật lịch:

```bash
sudo systemd-analyze verify \
  /etc/systemd/system/learn-disk-report.service \
  /etc/systemd/system/learn-disk-report.timer
```

Đọc hết thông báo. `verify` giúp phát hiện một số lỗi cấu hình hoặc lệnh không tồn tại, nhưng không chứng minh tác vụ đáp ứng yêu cầu nghiệp vụ. [Khả năng của verify](https://www.freedesktop.org/software/systemd/man/latest/systemd-analyze.html#systemd-analyze%20verify%20FILE%E2%80%A6).

Nạp lại định nghĩa và chạy service một lần:

```bash
sudo systemctl daemon-reload
sudo systemctl start learn-disk-report.service
sudo systemctl status learn-disk-report.service --no-pager
sudo journalctl -u learn-disk-report.service -b -n 30 --no-pager
```

Kết quả cần tìm là bảng dung lượng của `/`, cùng thông báo kết thúc bình thường. Các giá trị dung lượng phụ thuộc máy, không có một con số chuẩn để chép theo. Nếu service báo lỗi, sửa trước khi bật timer.

Lưu ý: `systemctl status` có thể trả mã khác 0 khi oneshot đã về inactive. Không dùng riêng mã thoát của lệnh kiểm tra trạng thái để kết luận chương trình `df` thất bại.

### 3.5. Bật lịch

```bash
sudo systemctl enable --now learn-disk-report.timer
systemctl is-enabled learn-disk-report.timer
systemctl is-active learn-disk-report.timer
systemctl list-timers --all learn-disk-report.timer
```

`enable` cấu hình việc kích hoạt trong những lần khởi động sau; `--now` đồng thời khởi động timer hiện tại. `start` riêng không thay thế `enable`. Chạy `start` trên service là chạy công việc thủ công, không phải bật lịch. [Các thao tác systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Timer thường có trạng thái `active (waiting)` khi đang chờ. Nếu chưa bỏ lỡ mốc nào, bật timer hàng giờ không nhất thiết chạy ngay. Ngược lại, khả năng chạy bù phải được cân nhắc khi bật lại timer có `Persistent=true`.

## 4. Theo dõi lần thực thi gần nhất đúng cách

### 4.1. Lớp một: thời điểm của timer

```bash
systemctl list-timers --all learn-disk-report.timer
systemctl show learn-disk-report.timer \
  -p ActiveState -p SubState \
  -p LastTriggerUSec -p NextElapseUSecRealtime
```

Trong bảng timer, `NEXT` là mốc tiếp theo, `LEFT` là thời gian còn lại, `LAST` là lần timer đã kích hoạt và `PASSED` là khoảng thời gian từ mốc đó. `ACTIVATES` phải trỏ đúng service của bài. Những cột này không phải chứng nhận công việc thành công. [Mô tả list-timers](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html#list-timers%20%5BPATTERN%E2%80%A6%5D).

Lần `systemctl start learn-disk-report.service` ở bước chạy thử không chứng minh timer đã hoạt động. Khi báo cáo, hãy ghi rõ đó là lần chạy thủ công hay lần theo lịch.

### 4.2. Lớp hai: thông tin tiến trình và kết quả service

```bash
systemctl show learn-disk-report.service \
  -p ActiveState -p SubState -p Result \
  -p ExecMainStartTimestamp -p ExecMainExitTimestamp \
  -p ExecMainCode -p ExecMainStatus
```

Đọc theo thứ tự:

1. `ExecMainStartTimestamp`: tiến trình chính được tạo khi nào?
2. `ExecMainExitTimestamp`: systemd nhận biết tiến trình kết thúc khi nào?
3. `Result`: service được ghi nhận với kết quả gì?
4. `ExecMainCode` và `ExecMainStatus`: tiến trình kết thúc theo cách nào và với trạng thái nào?

Trong ví dụ đơn lệnh này, sau khi chạy xong bình thường, mong đợi `Result=success` và `ExecMainStatus=0`. Nếu tiến trình bị tín hiệu kết thúc, đừng diễn giải `ExecMainStatus` như mã thoát thông thường. Các trường phản ánh lần chạy hiện tại hoặc gần nhất còn được manager biết; không phải kho lịch sử vĩnh viễn. [Các thuộc tính service của systemd](https://www.freedesktop.org/software/systemd/man/latest/org.freedesktop.systemd1.html#Properties).

Không suy ra thời gian bắt đầu chương trình từ `ActiveEnterTimestamp`: với oneshot, chuyển trạng thái active không đồng nghĩa thời điểm tiến trình bắt đầu. Tác vụ chưa từng chạy cũng có thể có các giá trị mặc định trông bình thường. Chỉ kết luận khi có dấu thời gian và nhật ký phù hợp.

### 4.3. Lớp ba: nhật ký của đúng service

```bash
sudo journalctl -u learn-disk-report.service \
  -b -n 50 -o short-iso --no-pager
```

Để theo dõi lần đến hạn sắp tới trong một terminal:

```bash
sudo journalctl -u learn-disk-report.service -f -o short-iso
```

Nhấn `Ctrl+C` để dừng xem log; thao tác này không dừng timer. Muốn xem thông báo riêng của timer, thay tên unit bằng `learn-disk-report.timer`, nhưng đầu ra `df` vẫn cần tìm ở service.

`-u` lọc theo unit, `-b` giới hạn boot hiện tại, `-n` giới hạn số dòng, `--since` và `--until` giới hạn thời gian. Ví dụ sau yêu cầu bạn thay khoảng thời gian bằng mốc thực tế của mình:

```bash
sudo journalctl -u learn-disk-report.service \
  --since '2026-01-15 09:00:00' \
  --until '2026-01-15 09:05:00' \
  -o short-iso --no-pager
```

Không coi 50 dòng cuối là đúng một lần chạy: chúng có thể chứa nhiều lần hoặc thiếu phần đầu. Dùng mốc bắt đầu/kết thúc ở trên để chọn khoảng, rồi đọc thông báo vòng đời và bảng dung lượng cùng nhau. [Bộ lọc và cách hiển thị journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

Nếu khoảng cần xem thuộc boot trước, không giữ `-b` mặc định hiện tại; xem `journalctl --list-boots` để biết các boot còn lưu. Không có log không chứng minh chưa chạy: log có thể bị xoay vòng, hết thời gian lưu hoặc chưa lưu bền qua khởi động.

`Persistent=true` của timer lưu thông tin phục vụ chạy bù, không bật lưu journal bền vững. Chính sách journal phụ thuộc `Storage=` và giới hạn lưu trữ riêng. [Cấu hình journald](https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html). Không đổi chính sách log toàn máy chỉ để hoàn thành bài lab nếu chưa được phép.

### 4.4. Mẫu ghi nhận kết quả

Sau một lần theo lịch, ghi lại bằng chứng theo mẫu, thay phần trong ngoặc bằng dữ liệu quan sát:

```text
Timer: learn-disk-report.timer
Trạng thái lịch: [active/waiting hoặc trạng thái thực tế]
Lần timer kích hoạt gần nhất: [LAST / LastTriggerUSec]
Service bắt đầu: [ExecMainStartTimestamp]
Service kết thúc: [ExecMainExitTimestamp]
Kết quả: [Result, ExecMainCode, ExecMainStatus]
Đầu ra: [hệ thống tệp, Use%, mount point]
Nguồn kiểm tra: [boot và khoảng thời gian journal]
Lần dự kiến tiếp theo: [NEXT]
```

Nếu chưa có đủ bằng chứng, ghi rõ “chưa xác minh lần chạy theo lịch”, không thay bằng “timer xanh nên chắc đã chạy”.

## 5. Rút ngắn thời gian chờ trong máy lab

Không cần chờ cả giờ để quan sát một lần timer kích hoạt. Chỉ trên máy lab, sửa ba dòng trong phần `[Timer]` của chính tệp đã tạo thành:

```ini
OnCalendar=*-*-* *:*:00
RandomizedDelaySec=0
AccuracySec=1s
```

Giữ nguyên các dòng khác và chỉ giữ **một** dòng `OnCalendar=` trong ví dụ. Sau đó:

```bash
sudo systemd-analyze verify \
  /etc/systemd/system/learn-disk-report.service \
  /etc/systemd/system/learn-disk-report.timer
sudo systemctl daemon-reload
sudo systemctl restart learn-disk-report.timer
systemctl list-timers --all learn-disk-report.timer
```

Quan sát `NEXT`, chờ qua mốc đó rồi thu thập ba lớp bằng chứng ở mục 4. Không tự chạy service trong thời gian quan sát, để không trộn một lần thủ công vào kết quả cần giải thích.

Sau khi thu được bằng chứng, khôi phục đúng cấu hình hàng giờ ở mục 3.3, kiểm tra lại, `daemon-reload` và restart timer. `daemon-reload` nạp định nghĩa; việc restart timer ở đây giúp áp dụng lại lịch một cách tường minh. Không cần khởi động lại toàn bộ máy.

Không chỉnh lùi/tiến đồng hồ hệ thống để ép lịch chạy. Việc đó có thể ảnh hưởng nhật ký, chứng chỉ, cơ sở dữ liệu và các dịch vụ khác.

## 6. Chẩn đoán theo triệu chứng

Bảng này là trình tự điều tra cho chính ví dụ, không phải lý do để nới quyền toàn bộ hệ thống:

| Triệu chứng | Kiểm tra tiếp theo | Hướng xử lý |
|---|---|---|
| Không thấy timer trong danh sách | `systemctl status` và `systemctl cat` đúng tên | Xem đúng manager, đường dẫn và việc nạp unit |
| Đã enabled nhưng hiện inactive | Trạng thái hiện tại và lần khởi động timer | Nếu được phép, dùng `start` hoặc `enable --now` |
| Timer chờ nhưng chưa có `LAST` | `NEXT` và lịch đang cấu hình | Có thể chưa tới lần đầu; không vội chạy lại |
| Có `LAST`, service failed | `Result` và journal service | Sửa nguyên nhân thực thi, không chỉ restart timer |
| Service inactive sau khi đã chạy | Mốc tiến trình, kết quả và bảng `df` | Có thể là oneshot thành công bình thường |
| Báo không tìm thấy chương trình | `ExecStart`, `command -v df` | Dùng đường dẫn thực có, kiểm tra lỗi gõ |
| Lỗi quyền hoặc sandbox | Journal, danh tính và đường dẫn bị truy cập | Cấp đúng quyền cần thiết; không đổi sang root hay `chmod 777` cho tiện |
| Không có log mong đợi | Unit, boot, khoảng thời gian và quyền đọc log | Dùng bộ lọc đúng; kiểm tra chính sách lưu |
| Chạy lệch đầu giờ | Múi giờ, jitter, accuracy, tải máy | So với yêu cầu đã chọn, không mặc định đó là lỗi |
| Đã sửa tệp mà hành vi chưa đổi | Nội dung unit/drop-in và lần reload | Verify, nạp lại, rồi restart đúng timer |

Nếu service lỗi liên tiếp, tạm dừng **timer của bài lab** để tránh tạo thêm lần chạy trong lúc điều tra:

```bash
sudo systemctl stop learn-disk-report.timer
```

Sau khi sửa và xác minh chạy thử thành công, mới khởi động lại lịch. `reset-failed` có thể xóa trạng thái failed được lưu, nhưng không sửa lỗi và không tự tạo một lần chạy thành công. Đừng xóa dấu vết lỗi trước khi đọc journal.

## 7. Dừng và gỡ bài thực hành

Tắt cả lịch hiện tại lẫn việc tự bật trong các boot sau:

```bash
sudo systemctl disable --now learn-disk-report.timer
```

Dừng timer không có nghĩa hủy một service đã được kích hoạt. Kiểm tra service trước; riêng tác vụ đọc dung lượng của bài thường đã kết thúc rất nhanh. Nếu nó còn đang chạy và bạn thực sự muốn hủy lần lab đó:

```bash
sudo systemctl stop learn-disk-report.service
```

Khi quyết định gỡ hẳn hai unit do bài tạo, và đã xác minh đúng đường dẫn:

```bash
sudo systemctl clean --what=state learn-disk-report.timer
sudo rm -- /etc/systemd/system/learn-disk-report.timer
sudo rm -- /etc/systemd/system/learn-disk-report.service
sudo systemctl daemon-reload
```

Lệnh `clean` trên timer đã dừng dọn trạng thái lưu cho việc chạy bù. Hai lệnh `rm` chỉ nêu đích danh tệp lab, không dùng wildcard và không xóa tệp của dịch vụ khác. Chúng không xóa journal lịch sử. Nếu có trạng thái failed của unit lab còn hiển thị, có thể dùng `systemctl reset-failed` với đúng tên unit đó. [Thao tác clean và quản lý unit](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

## 8. Tự thực hành và đối chiếu

### Đề bài

1. Tạo hai unit báo cáo dung lượng như trên và chạy thử service trước khi bật timer.
2. Tạm dùng lịch mỗi phút, thu được ít nhất một lần kích hoạt tự động, sau đó khôi phục lịch hàng giờ.
3. Nộp mẫu ghi nhận ở mục 4.4 bằng dữ liệu thật. Giải thích vì sao `inactive (dead)` không đủ để kết luận lỗi.
4. Giải thích hai tình huống: timer có `LAST` nhưng `df` thất bại; service đã có log nhưng timer chưa có `LAST`.
5. Tắt lịch lab, xác minh không còn chờ kích hoạt. Gỡ unit nếu không tiếp tục sử dụng.

### Tự đối chiếu

- Tên timer và service khớp; `ACTIVATES` đúng đích.
- `verify` không còn lỗi liên quan unit lab; đầu ra chạy thử có bảng dung lượng `/`.
- Có dấu thời gian thực thi, kết quả tiến trình và journal cùng khoảng thời gian, không chỉ ảnh chụp timer active.
- `LAST` chỉ chứng minh timer đã kích hoạt; lỗi chương trình cần đọc ở service.
- Log service có thể đến từ lần chạy thủ công; nó không tự chứng minh lịch đã hoạt động.
- Sau bài tập, lịch đã trở về hàng giờ hoặc được tắt theo quyết định của bạn; không để lịch mỗi phút tồn tại ngoài ý muốn.

## Kết luận

Quy trình đáng tin cậy là **viết service → viết timer → kiểm tra → chạy thử → bật lịch → đối chiếu lần kích hoạt, tiến trình và journal**. Tách ba loại bằng chứng này giúp tránh hai nhầm lẫn phổ biến: coi timer đang chờ là công việc đã thành công, hoặc coi oneshot đã về inactive là thất bại.

Các liên kết trong bài trỏ tới tài liệu chính thức upstream. Khi thực hành trên một bản Ubuntu cụ thể, kiểm tra thêm `man systemd.timer`, `man systemd.service`, `man systemctl` và `man journalctl` được cài cùng phiên bản systemd trên máy; không mặc định mọi tùy chọn mới trong trang `latest` đều có sẵn trên bản LTS đang dùng.
