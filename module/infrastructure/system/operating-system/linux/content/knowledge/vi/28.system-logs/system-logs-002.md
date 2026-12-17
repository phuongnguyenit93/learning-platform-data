# Tra cứu journalctl theo unit, thời gian, mức độ và lần khởi động

## Mục tiêu và môi trường

Khi một dịch vụ gặp sự cố, câu hỏi hữu ích không phải là “máy có lỗi gì?” mà là: **dịch vụ nào, trong khoảng nào, ở lần khởi động nào, và cần xem mức độ nào?**

Sau bài này, bạn có thể ghép bốn điều kiện ấy thành một truy vấn, đọc lại ngữ cảnh quanh lỗi và phân biệt “không có bản ghi phù hợp” với “hệ thống không có sự cố”.

Thực hành trên máy Ubuntu hoặc máy ảo Ubuntu mà bạn được phép quản trị, có systemd chạy làm PID 1 và tài khoản có quyền `sudo`. Container tối giản hoặc môi trường không chạy systemd không phù hợp với phần tạo log mẫu. Kiểm tra:

```bash
ps -p 1 -o comm=
journalctl --version
timedatectl status
```

Lệnh đầu cần cho thấy `systemd`. Ghi nhớ múi giờ máy đang dùng. Các truy vấn trong bài chỉ đọc dữ liệu; riêng phòng thực hành tạo một dịch vụ tạm chỉ in thông báo rồi kết thúc, không sửa dịch vụ đang vận hành.

## 1. Tư duy truy vấn: thu hẹp có chủ đích

Trên Ubuntu, `systemd-journald` thu thập log; `journalctl` là công cụ đọc journal. Khả năng xem log phụ thuộc quyền của tài khoản. Bài dùng `sudo journalctl` khi đọc journal hệ thống bằng tài khoản quản trị đã được cấp quyền, không yêu cầu đổi nhóm hoặc mở rộng quyền đọc. Xem [hướng dẫn System logging của Ubuntu](https://ubuntu.com/os/docs/latest/how-to/system-management/system-services/system-logging/).

Hãy xây truy vấn theo khung:

```text
journalctl [lần khởi động] [unit] [khoảng thời gian] [mức độ] [cách hiển thị]
```

Ví dụ, giả sử máy đã có `cron.service`:

```bash
sudo journalctl -b 0 -u cron.service \
  --since "30 minutes ago" -p warning \
  -o short-iso --no-pager
```

Đọc thành một câu: “Trong boot hiện tại, lấy bản ghi liên quan đến cron trong 30 phút vừa qua, từ cảnh báo trở lên.”

Các nhóm điều kiện khác nhau thu hẹp theo **AND**. Nếu kết quả rỗng, hãy bỏ từng điều kiện để kiểm tra, thay vì lập tức kết luận dịch vụ không có lỗi. Cách kết hợp này được mô tả trong [tài liệu journalctl của systemd](https://www.freedesktop.org/software/systemd/man/255/journalctl.html).

## 2. Chọn đúng unit

```bash
# Ví dụ có sẵn trên hệ thống Ubuntu dùng systemd
sudo journalctl -u systemd-journald.service -n 30 --no-pager

# Xem hai unit trong cùng dòng thời gian
sudo journalctl -u cron.service -u systemd-journald.service \
  --since today -o short-iso --no-pager
```

Dùng tên đầy đủ, gồm hậu tố `.service`, giúp tránh nhầm dịch vụ giữa các bản phân phối. Hai `-u` chọn unit này **hoặc** unit kia; chúng không yêu cầu một bản ghi thuộc cả hai unit.

`-u` lấy cả thông báo của dịch vụ và thông báo quản lý liên quan. Vì vậy, dòng do `systemd[1]` phát ra vẫn có thể xuất hiện khi lọc một dịch vụ. Nó không hoàn toàn tương đương với chỉ khớp trường `_SYSTEMD_UNIT=`. Xem [quy tắc lọc unit của journalctl](https://www.freedesktop.org/software/systemd/man/255/journalctl.html#-u).

Đối với dịch vụ thuộc trình quản lý của người dùng, dùng phạm vi người dùng, chẳng hạn:

```bash
# Chỉ là ví dụ nếu tài khoản có my-job.service
journalctl --user -u my-job.service --since today --no-pager
```

Không thêm `sudo` một cách máy móc vào lệnh `--user`: bạn cần journal của đúng tài khoản sở hữu dịch vụ, không phải chuyển sang tài khoản root.

## 3. Chọn thời gian và làm rõ múi giờ

`--since` đặt mốc đầu; `--until` đặt mốc cuối. Hai biên đều được tính vào kết quả. Luôn đặt chuỗi thời gian có khoảng trắng trong dấu nháy:

```bash
# Ngày giờ minh họa: thay bằng thời điểm thực sự cần điều tra
sudo journalctl -u cron.service \
  --since "2026-04-20 09:00:00" \
  --until "2026-04-20 09:10:00" \
  -o short-iso --no-pager

# Từ đầu ngày hôm nay, không phải 24 giờ vừa qua
sudo journalctl -u cron.service --since today --no-pager

# Khoảng tương đối tính tại lúc chạy lệnh
sudo journalctl -u cron.service --since "15 minutes ago" --no-pager
```

Không ghi múi giờ thì dùng múi giờ hiện tại của máy. Khi đối chiếu nhiều máy, hãy ghi rõ UTC ở đầu vào và chọn hiển thị UTC:

```bash
sudo journalctl -u cron.service \
  --since "2026-04-20 02:00:00 UTC" \
  --until "2026-04-20 02:10:00 UTC" \
  --utc -o short-iso --no-pager
```

Đừng lấy giờ trên máy cá nhân rồi mặc nhiên coi đó là giờ máy chủ. Mốc tuyệt đối còn giúp người khác chạy lại truy vấn sau này; “15 minutes ago” sẽ trỏ đến một khoảng khác khi chạy lại. Cú pháp thời gian và quy tắc múi giờ được giải thích trong [systemd.time](https://www.freedesktop.org/software/systemd/man/latest/systemd.time.html); biên truy vấn được quy định trong [journalctl](https://www.freedesktop.org/software/systemd/man/255/journalctl.html#--since=).

## 4. Chọn mức độ: số nhỏ nghiêm trọng hơn

| Số | Tên | Ý nghĩa ngắn |
|---|---|---|
| 0 | `emerg` | Khẩn cấp |
| 1 | `alert` | Cần xử lý ngay |
| 2 | `crit` | Nghiêm trọng |
| 3 | `err` | Lỗi |
| 4 | `warning` | Cảnh báo |
| 5 | `notice` | Sự kiện đáng chú ý |
| 6 | `info` | Thông tin |
| 7 | `debug` | Gỡ lỗi |

Một mức đơn là **ngưỡng**, không phải phép bằng:

```bash
# err và các mức nghiêm trọng hơn: 0, 1, 2, 3
sudo journalctl -b 0 -p err --no-pager

# Chỉ warning: 4
sudo journalctl -b 0 -p warning..warning --no-pager

# err và warning: 3, 4
sudo journalctl -b 0 -p err..warning --no-pager
```

Bảng mức độ và dạng khoảng `FROM..TO` theo [tài liệu journalctl](https://www.freedesktop.org/software/systemd/man/255/journalctl.html#-p).

Không dùng `grep error` thay cho lọc mức độ. Đó là tìm chữ trong nội dung, không phải tra thuộc tính `PRIORITY`. Ngược lại, một ứng dụng có thể in chữ “ERROR” nhưng gửi bản ghi ở mức `info`; lọc `-p err` không tự hiểu và phân loại lại câu chữ ấy.

Khi đã thấy một lỗi, hãy chạy lại cùng khoảng thời gian **không có `-p`**. Bản tin thông tin ngay trước đó thường giúp hiểu lỗi xuất hiện trong thao tác nào.

## 5. Chọn lần khởi động, không nhầm với lần chạy dịch vụ

Trước tiên xem những boot còn có log:

```bash
sudo journalctl --list-boots --no-pager
```

Danh sách cho biết chỉ số, boot ID và thời gian bản ghi đầu/cuối của từng boot. Đây là phạm vi dữ liệu còn lưu, không bảo đảm mọi lần máy từng khởi động đều xuất hiện.

```bash
# Boot hiện tại
sudo journalctl -b 0 -u systemd-journald.service --no-pager

# Boot trước trong journal còn lưu
sudo journalctl -b -1 -u systemd-journald.service --no-pager

# Thay giá trị bên dưới bằng boot ID đã chép từ --list-boots
boot_id="0123456789abcdef0123456789abcdef"
sudo journalctl --boot="$boot_id" -p warning --no-pager
```

Giá trị boot ID trong ví dụ chỉ minh họa cú pháp. Khi lập biên bản sự cố, lưu boot ID thực thay vì chỉ ghi “`-1`”, vì chỉ số tương đối thay đổi sau các lần reboot. Việc restart dịch vụ không tạo boot mới. Xem [cách chọn boot và liệt kê boot](https://www.freedesktop.org/software/systemd/man/255/journalctl.html#--boot=).

Nếu chỉ còn boot hiện tại, không có nghĩa trước đó chưa từng khởi động. Log có thể chỉ được giữ ở bộ nhớ tạm, hoặc dữ liệu cũ đã hết thời hạn lưu. Chế độ `volatile` dùng `/run/log/journal`; chế độ `persistent` ưu tiên `/var/log/journal`. Không thể dùng bộ lọc để khôi phục bản ghi đã không còn. Xem [Storage trong journald.conf](https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html#Storage=).

## 6. Ví dụ thực hành có kết quả đối chiếu

### Tình huống

Bạn cần tìm một cảnh báo và một lỗi của một tác vụ trong boot hiện tại, nhưng vẫn giữ được chuỗi sự kiện trước và sau chúng. Thay vì gây lỗi cho dịch vụ thật, ta tạo bốn thông báo mô phỏng.

Dùng **cùng một cửa sổ Bash** cho toàn bộ phần này để giữ các biến `unit`, `start`, `finish`. Không reboot giữa các bước.

### Bước 1: tạo dữ liệu kiểm soát được

```bash
sudo -v

unit="journal-demo-$(date +%s).service"
start=$(date '+%Y-%m-%d %H:%M:%S')

sudo systemd-run --unit="$unit" --wait --collect \
  --uid="$(id -u)" \
  --property=Type=oneshot \
  --property=StandardOutput=journal \
  --property=StandardError=journal \
  --property=SyslogLevelPrefix=yes \
  /bin/sh -c 'printf "<6>DEMO begin\n"; sleep 1; printf "<4>DEMO retrying\n"; sleep 1; printf "<3>DEMO dependency unavailable\n"; printf "<6>DEMO end\n"'

finish=$(date -d '+1 second' '+%Y-%m-%d %H:%M:%S')
printf 'unit=%s\nstart=%s\nfinish=%s\n' "$unit" "$start" "$finish"
```

Dịch vụ chạy bằng UID của bạn, chỉ in bốn dòng và chờ tổng cộng khoảng hai giây. `--wait` đợi tác vụ kết thúc; `--collect` giải phóng unit tạm sau đó, không xóa log. Không có unit file lâu dài để dọn. Xem [systemd-run](https://www.freedesktop.org/software/systemd/man/latest/systemd-run.html).

`SyslogLevelPrefix=yes` cho journald nhận các tiền tố `<6>`, `<4>`, `<3>` thành mức độ tương ứng rồi bỏ tiền tố khỏi thông điệp. Đây là lý do bài tập tạo được mức độ xác định, thay vì chỉ in chữ “error”. Xem [SyslogLevelPrefix trong systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html#SyslogLevelPrefix=).

Mốc cuối được đặt dư một giây để không cắt mất phần lẻ giây của bản tin cuối. Thông báo “dependency unavailable” là dữ liệu mô phỏng; bài không kết nối hay làm hỏng phụ thuộc thật.

### Bước 2: xem toàn bộ ngữ cảnh của tác vụ

```bash
sudo journalctl -b 0 -u "$unit" \
  --since "$start" --until "$finish" \
  -o short-iso --no-pager
```

Tìm bốn thông điệp theo thứ tự:

```text
DEMO begin
DEMO retrying
DEMO dependency unavailable
DEMO end
```

Đầu ra thật có thời gian, tên máy, tiến trình và có thể thêm thông báo quản lý của systemd. Mẫu trên chỉ liệt kê phần nội dung ứng dụng cần đối chiếu.

### Bước 3: ghép đủ bốn chiều lọc

```bash
sudo journalctl -b 0 -u "$unit" \
  --since "$start" --until "$finish" \
  -p warning -o cat --no-pager
```

Các dòng `DEMO` cần còn lại:

```text
DEMO retrying
DEMO dependency unavailable
```

Giải thích: boot hiện tại **AND** unit vừa tạo **AND** khoảng đã chốt **AND** mức 0–4. Hai bản tin `info` có mức 6 nên bị loại.

`-o cat` chỉ được dùng ở đây để dễ so nội dung; khi điều tra thực tế, giữ `-o short-iso` để không mất mốc thời gian.

### Bước 4: kiểm chứng ngưỡng và mức chính xác

```bash
sudo journalctl -b 0 -u "$unit" \
  --since "$start" --until "$finish" \
  -p err -o cat --no-pager

sudo journalctl -b 0 -u "$unit" \
  --since "$start" --until "$finish" \
  -p warning..warning -o cat --no-pager
```

Trong các dòng `DEMO`, truy vấn đầu chỉ có `DEMO dependency unavailable`; truy vấn sau chỉ có `DEMO retrying`.

Tác vụ vẫn kết thúc thành công vì lệnh cuối là `printf` thành công. Một bản tin mức lỗi không tự biến mã thoát của chương trình thành lỗi. Khi viết kết luận vận hành, hãy phân biệt **mức độ bản ghi**, **trạng thái unit** và **kết quả nghiệp vụ**.

### Bước 5: kiểm chứng giới hạn boot

Nếu `--list-boots` cho thấy có boot `-1`, thử:

```bash
sudo journalctl -b -1 -u "$unit" --no-pager
```

Không kỳ vọng có bản tin của unit mới tạo, vì nó chỉ chạy ở boot hiện tại. Không cần reboot để làm bài. Nếu máy không lưu boot trước, ghi nhận điều đó thay vì đổi cấu hình lưu trữ chỉ để ép bài tập có kết quả.

## 7. Đọc tiếp, theo dõi và xử lý kết quả rỗng

Để đọc nhanh một dịch vụ thật mà không mở quá nhiều dữ liệu:

```bash
sudo journalctl -b 0 -u systemd-journald.service \
  -n 50 -o short-iso --no-pager

sudo journalctl -b 0 -u systemd-journald.service \
  -n 20 -f -o short-iso
```

`-n` giới hạn số bản ghi gần nhất; `-f` tiếp tục chờ bản ghi mới. Dùng `Ctrl+C` để dừng xem, không phải dừng dịch vụ. Không có dòng mới khi theo dõi không nhất thiết là công cụ bị treo. Các chế độ này được mô tả trong [journalctl](https://www.freedesktop.org/software/systemd/man/255/journalctl.html).

Khi gặp `-- No entries --`, kiểm tra theo thứ tự:

| Câu hỏi | Cách kiểm tra |
|---|---|
| Có đang nhìn đúng máy và đúng phạm vi không? | Kiểm tra máy đang đăng nhập; phân biệt unit hệ thống và unit `--user`. |
| Tên unit có đúng không? | Với dịch vụ còn tồn tại, kiểm tra bằng `systemctl status TEN.service --no-pager`; tên unit tạm đã được thu gom có thể không còn trong systemctl nhưng log vẫn còn. |
| Có đủ quyền đọc không? | Đọc thông báo quyền; dùng tài khoản quản trị được cấp phép, không đổi quyền file journal. |
| Thời gian có đúng không? | So lại `timedatectl status`, ngày và múi giờ; mở rộng khoảng trước/sau sự cố. |
| Có chọn nhầm boot không? | Đọc `--list-boots`, rồi chọn boot ID phù hợp. |
| Ngưỡng có quá chặt không? | Bỏ `-p` để xem cả bản tin thông tin và kiểm tra cách ứng dụng gán mức độ. |
| Ứng dụng có gửi log vào journal không? | Kiểm tra cấu hình log của chính ứng dụng; log chỉ ghi vào file riêng không tự xuất hiện ở đây. |

Có thể lần lượt bỏ `-p`, mở rộng thời gian rồi kiểm tra boot. Mỗi lần chỉ thay một yếu tố để biết điều gì làm kết quả thay đổi.

Không xóa journal, chạy vacuum hoặc restart dịch vụ sản xuất để “thử xem có log không” trong quá trình thu thập bằng chứng. Nếu cần chia sẻ kết quả, chỉ lấy phạm vi cần thiết và kiểm tra thông tin nhạy cảm như tên tài khoản, địa chỉ nội bộ, token hoặc dữ liệu người dùng trước khi gửi.

## 8. Tự luyện và tự đối chiếu

Dùng dữ liệu phòng thực hành, tự viết lệnh trước khi xem đáp án:

1. Chỉ lấy bản tin `info` của unit mẫu trong khoảng đã ghi.
2. Lấy cả lỗi và cảnh báo nhưng không lấy mức nghiêm trọng hơn `err`.
3. Xem lại đầy đủ chuỗi sự kiện khi đã tìm thấy lỗi.

**Đối chiếu:**

```bash
# 1. Chính xác info, không phải info và mọi mức nghiêm trọng hơn
sudo journalctl -b 0 -u "$unit" \
  --since "$start" --until "$finish" \
  -p info..info -o cat --no-pager

# 2. Khoảng mức 3–4
sudo journalctl -b 0 -u "$unit" \
  --since "$start" --until "$finish" \
  -p err..warning -o cat --no-pager

# 3. Giữ các điều kiện khác, bỏ bộ lọc mức độ
sudo journalctl -b 0 -u "$unit" \
  --since "$start" --until "$finish" \
  -o short-iso --no-pager
```

Bài 1 phải có hai dòng `DEMO begin` và `DEMO end`; có thể kèm bản tin `info` do systemd quản lý unit. Bài 2 có hai dòng `DEMO retrying` và `DEMO dependency unavailable`. Bài 3 khôi phục cả bốn thông điệp của tác vụ.

**Nguyên tắc ghi nhớ:** chọn đúng boot, đúng unit và đúng khoảng thời gian trước; dùng mức độ để định vị lỗi, rồi nới mức độ để hiểu ngữ cảnh. Không biến kết quả rỗng của một truy vấn hẹp thành kết luận “hệ thống bình thường”.
