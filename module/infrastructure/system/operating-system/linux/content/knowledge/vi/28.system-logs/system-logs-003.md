# Thiết lập journald lưu bền, giới hạn dung lượng và thời gian giữ log

## Mục tiêu và phạm vi

Sau bài này, bạn có thể cấu hình journal còn đọc được sau khi khởi động lại, đặt ngân sách lưu trữ và kiểm chứng chính sách bằng một bản ghi thử.

Thực hành trên máy ảo Ubuntu 24.04 LTS dùng systemd, có quyền `sudo` và được phép khởi động lại. Bài dùng journal mặc định, không cấu hình journal namespace riêng. Kiểm tra phiên bản tại máy bằng `systemd --version`; dùng `man journald.conf` để đối chiếu tùy chọn với phiên bản đã cài, thay vì mặc định mọi bản phân phối giống Ubuntu.

> Chính sách giữ log có thể khiến journal cũ tự bị loại bỏ. Chỉ dùng cấu hình mẫu trên VM thực hành không chứa dữ liệu cần bảo toàn. Với máy thật, thống nhất thời hạn lưu, sao lưu và yêu cầu điều tra trước khi giảm giới hạn. Không thực hiện dọn log trong lúc cần giữ chứng cứ. Bài không yêu cầu xóa tệp journal hoặc chạy lệnh vacuum.

## 1. Lưu bền khác với lưu trong bộ nhớ

`systemd-journald` thu nhận thông điệp hệ thống vào journal có cấu trúc. Hai nơi lưu cần phân biệt:

| Đường dẫn | Vai trò |
|---|---|
| `/run/log/journal/` | Lưu tạm; dữ liệu không sống qua reboot |
| `/var/log/journal/` | Lưu trên đĩa, theo thư mục định danh máy |

Khi chọn `Storage=persistent`, journald vẫn có thể dùng `/run` lúc khởi động sớm hoặc khi đĩa chưa ghi được. Dịch vụ `systemd-journal-flush.service` chuyển dữ liệu sang nơi lưu bền khi khởi động. Có thể yêu cầu bước này bằng `journalctl --flush`. Vì vậy, chỉ thấy thư mục `/var/log/journal` chưa đủ chứng minh bản ghi mới đang được lưu bền. [Tài liệu systemd-journald](https://www.freedesktop.org/software/systemd/man/latest/systemd-journald.service.html)

Lưu bền cũng không phải sao lưu: hỏng đĩa, mất máy hoặc chính sách lưu trữ vẫn có thể làm mất lịch sử. Với sự cố cần truy nguyên lâu dài, thiết kế kho log ngoài máy là một việc riêng.

## 2. Đọc chính sách theo từng lớp

Các tùy chọn nằm trong section `[Journal]`. Dùng drop-in của quản trị viên để tách cấu hình riêng khỏi tệp do gói phần mềm quản lý:

```text
/etc/systemd/journald.conf.d/60-local-retention.conf
```

Drop-in có ưu tiên hơn tệp chính; các drop-in được xét theo thứ tự tên. Nếu một tùy chọn đơn trị được khai báo nhiều lần, khai báo sau thắng. Do đó, một tệp `90-*.conf` có thể thay đổi kết quả bạn mong đợi. [Quy tắc cấu hình journald](https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html#Configuration%20Directories%20and%20Precedence)

### Ý nghĩa các giới hạn

| Tùy chọn | Công dụng |
|---|---|
| `Storage=persistent` | Yêu cầu lưu bền |
| `SystemMaxUse` | Ngân sách journal trên đĩa |
| `SystemKeepFree` | Mục tiêu chừa chỗ cho việc khác |
| `SystemMaxFileSize` | Kích thước mỗi tệp trước khi xoay vòng |
| `RuntimeMaxUse` | Ngân sách journal tạm trong `/run` |
| `MaxRetentionSec` | Giới hạn tuổi dữ liệu |
| `MaxFileSec` | Khoảng thời gian trước khi xoay tệp |

`M` và `G` dùng lũy thừa 1024. Xoay vòng đóng tệp đang ghi, mở tệp mới; không đồng nghĩa xóa ngay. Dọn dung lượng chủ yếu tác động đến tệp đã đóng. Các giới hạn phối hợp, không bảo đảm lưu đủ số ngày. `SystemKeepFree` cũng không đặt chỗ độc quyền trên đĩa cho journald. [Các tùy chọn journald](https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html#Options)

## 3. Ví dụ có lời giải: VM có ngân sách 512 MiB

### Đề bài

Một VM Ubuntu dùng để luyện quản trị có yêu cầu:

- Đọc lại được log của lần khởi động trước.
- Dành khoảng 512 MiB cho journal lưu bền.
- Hướng tới chừa 2 GiB trên filesystem chứa journal.
- Giới hạn tuổi log ở mức 14 ngày, không cam kết lưu đủ 14 ngày.
- Tránh một tệp journal quá lớn; đặt mức 32 MiB và xoay theo thời gian một ngày.
- Hạn chế journal tạm ở mức 64 MiB.

Số liệu giả định để tính dung lượng: journal tăng ròng khoảng **80 MiB/ngày**, đã tính theo dung lượng thực tế chiếm trên đĩa. VM mới, không có journal cũ cần giữ.

### Bước 1: Ghi nhận hiện trạng

```bash
systemd --version
systemctl is-active systemd-journald.service
sudo journalctl --disk-usage
sudo journalctl --list-boots
df -h /var/log /run
sudo systemd-analyze cat-config systemd/journald.conf
```

Dừng nếu filesystem gần đầy hoặc đang có lỗi ghi đĩa. Đừng giải quyết lỗi dung lượng bằng cách thu hẹp lịch sử trước khi biết dữ liệu nào cần giữ.

`cat-config` in tệp chính và các drop-in theo quy tắc đọc cấu hình. Đọc toàn bộ kết quả để tìm khai báo trùng. Nó không phải phép kiểm tra rằng tiến trình journald đang dùng đúng mọi giá trị vừa sửa, cũng không thay thế kiểm chứng hành vi. [Tài liệu systemd-analyze cat-config](https://www.freedesktop.org/software/systemd/man/latest/systemd-analyze.html#systemd-analyze%20cat-config%20NAME%7CPATH%E2%80%A6)

### Bước 2: Tạo cấu hình riêng

```bash
sudo install -d -m 0755 /etc/systemd/journald.conf.d
sudoedit /etc/systemd/journald.conf.d/60-local-retention.conf
```

Nếu tệp đã tồn tại, đọc và giữ lại nội dung cũ trước khi sửa; không ghi đè một cấu hình chưa rõ chủ sở hữu. Trên VM mới của đề bài, nhập:

```ini
[Journal]
Storage=persistent
SystemMaxUse=512M
SystemKeepFree=2G
SystemMaxFileSize=32M
RuntimeMaxUse=64M
MaxRetentionSec=14day
MaxFileSec=1day
```

Đây là lựa chọn cho **bài thực hành**, không phải bộ thông số chuẩn cho mọi máy chủ. Máy có nhiều tài khoản, nhiều dịch vụ hoặc tốc độ log cao phải được đo lại.

### Bước 3: Áp dụng và kiểm tra lỗi

```bash
sudo systemd-analyze cat-config systemd/journald.conf
sudo systemctl restart systemd-journald.service
sudo journalctl --flush
sudo systemctl status systemd-journald.service --no-pager
sudo journalctl -u systemd-journald.service -b --since "-5 min" --no-pager
```

Dùng `restart` trực tiếp, không tách thành `stop` rồi `start`: systemd bảo toàn các kết nối ghi log qua lần restart theo cơ chế của journald. [Hướng dẫn về stream logging](https://www.freedesktop.org/software/systemd/man/latest/systemd-journald.service.html#Stream%20logging)

Tìm cảnh báo không nhận diện khóa, lỗi phân tích giá trị hoặc lỗi quyền ghi. Trạng thái `active` chưa đủ nếu journald đã bỏ qua một dòng cấu hình sai. Sửa lỗi rồi lặp lại bước này.

Không cần `systemctl daemon-reload` chỉ vì sửa `journald.conf.d`: bài này không thay đổi định nghĩa unit. Không dùng `systemd-analyze verify` như trình kiểm tra cú pháp cho `journald.conf`; chức năng đó dành cho unit.

### Bước 4: Chứng minh bằng bản ghi trên đĩa

Tạo thông điệp có mã dễ nhận ra:

```bash
printf '%s\n' 'linux-journal-lab: persistent-check-A' \
  | systemd-cat -t linux-journal-lab -p info
```

`systemd-cat` đưa đầu vào vào journal; `-t` đặt định danh để lọc. Đợi đến khi đọc thấy bản ghi rồi mới đồng bộ:

```bash
sudo journalctl -t linux-journal-lab -b -n 5 --no-pager
sudo journalctl --sync
sudo journalctl --directory=/var/log/journal \
  -t linux-journal-lab -b --no-pager
```

Nếu lệnh đầu chưa thấy marker, chờ ngắn rồi đọc lại. Không kết luận thành công chỉ từ việc pipeline kết thúc. [Tài liệu systemd-cat](https://www.freedesktop.org/software/systemd/man/latest/systemd-cat.html)

Lệnh cuối buộc đọc từ nơi lưu bền. Bạn phải thấy `persistent-check-A` trong kết quả đó. `--sync` đợi đồng bộ dữ liệu đã nhận; nó khác `--flush`, vốn chuyển nơi lưu từ runtime sang persistent. `--disk-usage` tính cả tệp đang ghi và tệp đã xoay. [Tài liệu journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html)

### Bước 5: Kiểm tra sau một lần reboot được phép

Chỉ trên VM thực hành và sau khi lưu công việc:

```bash
sudo systemctl reboot
```

Đăng nhập lại rồi chạy:

```bash
sudo journalctl --list-boots
sudo journalctl -b -1 -t linux-journal-lab --no-pager
sudo journalctl --disk-usage
```

Kỳ vọng lần khởi động trước có marker `persistent-check-A`. Nếu đã reboot nhiều lần, lấy đúng boot ID từ `--list-boots`, rồi thay `-1` bằng ID đó. Việc không còn log trước ngày bật lưu bền là bình thường: cấu hình mới không khôi phục dữ liệu đã mất.

### Tự đối chiếu dung lượng

Với giả định 80 MiB/ngày:

```text
512 / 80 = 6,4 ngày
14 × 80 = 1.120 MiB
1.120 × 1,30 = 1.456 MiB, nếu dành biên dự phòng 30%
```

Kết luận của ví dụ:

- 512 MiB không đủ để hứa lưu trọn 14 ngày với tốc độ đã cho.
- 6,4 ngày chỉ là ước lượng sơ bộ; kích thước tệp, dữ liệu đang ghi và biến động tải làm lịch sử thực tế khác đi.
- Nếu cần tối thiểu 14 ngày, phải điều chỉnh ngân sách, đo lúc tải cao và có kho log ngoài máy. Không chỉ đổi `MaxRetentionSec`.
- Không kiểm chứng chính sách bằng cách sinh hàng loạt log cho đầy đĩa hoặc sửa đồng hồ hệ thống.

## 4. Theo dõi sau khi triển khai

Sau một vài chu kỳ vận hành, ghi nhận cùng một bộ số liệu:

```bash
sudo journalctl --disk-usage
sudo journalctl --list-boots
df -h /var/log/journal
sudo journalctl -u systemd-journald.service --since today --no-pager
```

So sánh ngân sách với khoảng lịch sử thực sự còn đọc được, không chỉ nhìn số MiB. Nếu có yêu cầu tối thiểu theo ngày, kiểm tra cả những ngày tải cao và thời điểm collector ngoài máy bị gián đoạn.

Đừng coi giới hạn tuổi là cam kết xóa từng bản ghi đúng thời điểm đến hạn. Journal được quản lý theo tệp và vòng đời xoay/dọn. Yêu cầu pháp lý về thời điểm xóa cần một quy trình lưu trữ được kiểm chứng riêng.

Giới hạn journald không bao trùm mọi thứ trong `/var/log`. Nếu có `/var/log/syslog`, log ứng dụng hoặc log container riêng, chúng cần chính sách tương ứng; bài này không cấu hình `logrotate` cho các tệp đó.

## 5. Chẩn đoán theo triệu chứng

| Triệu chứng | Kiểm tra trước | Hướng xử lý an toàn |
|---|---|---|
| Sau reboot chỉ thấy boot hiện tại | Marker có nằm trong persistent journal trước reboot không? | Đối chiếu cấu hình và lỗi ghi; không suy ra chỉ từ sự tồn tại của thư mục |
| Có thư mục nhưng không thấy marker | `--flush`, tình trạng mount và quyền thư mục | Xem lỗi journald; không dùng `chmod 777` |
| Sửa giá trị nhưng hành vi không đổi | Drop-in khai báo sau, section và tên khóa | Đọc `cat-config`, sửa đúng nguồn, restart và kiểm chứng lại |
| Dung lượng không giảm ngay | Tệp đang ghi, vòng đời xoay, nơi đo | Theo dõi và kiểm tra; không xóa thủ công để ép kết quả đẹp |
| Lịch sử ngắn hơn 14 ngày | Tốc độ tăng, ngân sách và chỗ trống | Tính lại dung lượng hoặc thu thập ngoài máy |
| Đĩa vẫn đầy dù journal nhỏ | Các thư mục và ứng dụng dùng cùng filesystem | Điều tra nguồn chiếm chỗ, không mặc định lỗi do journald |

Nếu cần quay lại cấu hình trước, khôi phục đúng nội dung đã ghi nhận, restart journald rồi kiểm tra marker mới. Hoàn tác cấu hình không phục hồi log đã bị loại bỏ. Không đổi sang lưu tạm chỉ để làm nhỏ báo cáo dung lượng.

## 6. Checklist hoàn thành

- [ ] Đã xác định phạm vi journal và phiên bản systemd tại máy.
- [ ] Đã đọc cấu hình chính cùng các drop-in, không có khóa ghi đè ngoài dự kiến.
- [ ] Không có cảnh báo cấu hình hoặc lỗi ghi sau khi áp dụng.
- [ ] Marker đọc được trực tiếp từ `/var/log/journal`.
- [ ] Marker của boot trước còn đọc được sau reboot trên VM.
- [ ] Đã phân biệt ngân sách dung lượng, thời hạn tối đa và số ngày tối thiểu cần giữ.
- [ ] Không xóa chứng cứ hoặc dùng thao tác dọn log để thay cho chẩn đoán.

Nguyên tắc vận hành: **chọn chính sách theo nhu cầu truy nguyên, kiểm chứng bằng dữ liệu thực, rồi theo dõi dung lượng theo tải**.

