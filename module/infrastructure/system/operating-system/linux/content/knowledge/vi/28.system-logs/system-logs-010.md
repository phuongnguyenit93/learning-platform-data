# Bảo vệ log khỏi lộ bí mật và thiết lập thời gian lưu phù hợp

## Mục tiêu và phạm vi

Log giúp quản trị viên trả lời ai đã làm gì, dịch vụ lỗi ở đâu và sự cố bắt đầu khi nào. Nhưng một dòng debug có mật khẩu cũng biến hệ thống log thành nơi chứa thông tin xác thực. Giữ mọi log mãi mãi làm tăng phạm vi rò rỉ; xóa quá sớm lại làm mất dữ kiện chẩn đoán.

Trong chương **Nhật ký hệ thống** của module **OPERATING_SYSTEM_LINUX**, bài này tập trung vào hai quyết định gắn với nhau:

- Thu thập đủ thông tin để vận hành, nhưng tránh ghi và phát tán bí mật.
- Chọn thời gian lưu theo mục đích, dung lượng và trách nhiệm quản lý.

Môi trường thực hành là máy ảo Ubuntu có systemd, chẳng hạn Ubuntu 24.04 LTS. Cần biết dùng `sudo`, đọc quyền tệp và truy vấn `journalctl`. Lệnh thay đổi cấu hình chỉ dành cho máy thực hành không có dữ liệu cần bảo toàn. Không áp dụng chính sách lưu ngắn lên máy chủ thật nếu chưa được chủ hệ thống phê duyệt.

Sau bài học, bạn có thể nhận diện đường đi của log, rà soát quyền đọc, thiết kế chính sách lưu có giới hạn và kiểm chứng một cấu hình journald.

## 1. Bí mật có thể đi qua những đâu?

Một sơ đồ kiểm kê đơn giản:

```text
Ứng dụng / dịch vụ
  ├─ stdout, stderr → journal → trình thu thập tập trung
  ├─ syslog → rsyslog → tệp văn bản → tệp xoay vòng
  └─ tệp debug riêng

Mỗi nhánh còn có thể được:
  sao lưu → đưa vào gói chẩn đoán → đính kèm ticket → tải về máy cá nhân
```

Đây là các nhánh cần kiểm tra, không phải khẳng định mọi máy Ubuntu đều bật đủ chúng. Hãy xác định nhánh thực sự tồn tại trên máy đang quản trị.

Ví dụ, dịch vụ đã ngừng ghi token vào stdout chưa có nghĩa bản token trong tệp debug cũ hoặc bản sao lưu cũng biến mất. Tương tự, giới hạn dung lượng journal không tự quản lý dung lượng tệp do ứng dụng ghi riêng.

Khi kiểm kê, mỗi nguồn log nên có một dòng trong sổ quản trị:

| Câu hỏi | Thông tin cần ghi |
|---|---|
| Nguồn nào tạo log? | Tên dịch vụ, người chịu trách nhiệm |
| Log đi đâu? | Journal, tệp, collector, kho lưu trữ |
| Có thể chứa gì nhạy cảm? | Thông tin tài khoản, IP, URL, dữ liệu nghiệp vụ |
| Ai đọc được? | Người dùng, nhóm, vai trò trên hệ thống tập trung |
| Lưu bao lâu? | Thời gian tại từng nơi, kể cả bản sao |
| Hết hạn bằng cách nào? | Cơ chế tự động, người kiểm tra, ngoại lệ |

Sổ này ghi tên trường và vị trí, không chép bí mật làm “ví dụ minh họa”.

## 2. Ngăn bí mật xuất hiện ngay tại nguồn

### 2.1. Thiết kế bản ghi theo danh sách trường cho phép

Không ghi trực tiếp mật khẩu, token truy cập, cookie phiên, khóa riêng hoặc chuỗi kết nối có thông tin xác thực. Dữ liệu đầu vào cần được chuẩn hóa theo định dạng log, tránh ký tự xuống dòng làm giả thêm bản ghi. Đây là các điểm quan trọng trong [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

Thay vì ghi toàn bộ đối tượng request khi có lỗi, hãy chọn các trường phục vụ điều tra. Ví dụ sau là dữ liệu giả do bài học thiết kế:

```json
{
  "event": "login_failed",
  "request_id": "lab-001",
  "account_ref": "acct-demo-17",
  "result": "denied",
  "reason_code": "invalid_credentials"
}
```

Bản ghi cho biết loại sự kiện, mã liên kết và kết quả mà không cần chứa giá trị mật khẩu. `account_ref` vẫn có thể liên kết đến một người, nên không mặc nhiên coi đây là dữ liệu vô danh.

Một quy ước trường cho dịch vụ đăng nhập có thể là:

| Nhu cầu chẩn đoán | Cách ghi đề xuất trong ví dụ | Không cần ghi |
|---|---|---|
| Liên kết nhiều bước xử lý | `request_id` do hệ thống tạo | Toàn bộ cookie |
| Biết lỗi thuộc loại nào | `reason_code` đã định nghĩa | Nội dung request đăng nhập |
| Biết thành phần phát sinh lỗi | Tên dịch vụ, phiên bản | Toàn bộ biến môi trường |
| Theo dõi tài khoản liên quan | Mã tham chiếu được cấp quyền tra cứu | Email đầy đủ nếu không cần |
| Phân biệt API | Tên route, chẳng hạn `/users/:id` | URL chứa token hoặc query nhạy cảm |

Danh sách cho phép dễ kiểm soát hơn việc ghi mọi thứ rồi cố xóa vài tên trường nguy hiểm. Dù vậy, ngay trường được cho phép cũng phải kiểm tra giá trị: một thông báo lỗi từ thư viện có thể vô tình ghép chuỗi kết nối vào nội dung.

### 2.2. Che bí mật phải xảy ra trước khi gửi log

Nếu chỉ che trên giao diện tìm kiếm, bản gốc ở collector, hàng đợi hoặc kho lưu trữ vẫn có thể chứa bí mật. Trong thiết kế của dịch vụ, hãy kiểm tra lần lượt:

1. Hàm tạo bản ghi có chỉ nhận các trường đã chọn không?
2. Nhánh xử lý ngoại lệ có ghi đối tượng request hoặc cấu hình nguyên vẹn không?
3. Chế độ debug có tự hết hạn và có người chịu trách nhiệm tắt không?
4. Bộ kiểm thử có dùng giá trị giả để phát hiện trường bị ghi ngoài dự kiến không?

Không đưa token thật vào lệnh kiểm thử hoặc câu lệnh tìm kiếm. Chính lịch sử shell, công cụ ghi phiên làm việc hay hệ thống giám sát lệnh có thể tạo thêm bản sao.

Che bằng biểu thức chính quy là lớp bổ sung, không phải bằng chứng rằng mọi bí mật đã được loại bỏ. Tên trường khác nhau, cấu trúc lồng nhau và thông báo nhiều dòng đều cần được xét trong kiểm thử.

## 3. Giới hạn người đọc và người nhận log

### 3.1. Quyền đọc journal thường rộng hơn một dịch vụ

`root` và thành viên các nhóm đặc quyền như `systemd-journal`, `adm` có thể đọc journal hệ thống theo quyền được cấp. Lọc bằng `journalctl -u` chỉ giới hạn kết quả truy vấn, không tạo ranh giới phân quyền. Vì vậy, không cấp nhóm đọc journal toàn máy chỉ để một người xem log của một ứng dụng. Xem [journalctl: quyền truy cập](https://www.freedesktop.org/software/systemd/man/255/journalctl.html).

Kiểm tra tại máy của bạn, không đăng nguyên kết quả lên nơi công khai:

```bash
id
getent group adm systemd-journal
sudo ls -ld /var/log/journal /run/log/journal
```

Một trong hai thư mục có thể chưa tồn tại. Đó là dữ kiện về bố trí lưu trữ cần tìm hiểu, không phải lý do để tự tạo hoặc đổi quyền hàng loạt.

Nếu cần phân quyền theo ứng dụng, hãy thiết kế luồng log hoặc vai trò trên collector phù hợp. Không dùng một bộ lọc giao diện để thay cho kiểm soát truy cập ở phía lưu trữ.

### 3.2. Quyền tệp hiện tại và quyền khi tạo mới đều quan trọng

Với một tệp log ứng dụng mà bạn đã xác định, kiểm tra:

```bash
# Thay đường dẫn bằng tệp thực sự thuộc phạm vi quản trị.
sudo stat -c '%a %U:%G %n' /var/log/myapp/app.log
sudo getfacl -p /var/log/myapp /var/log/myapp/app.log
```

`getfacl` hiển thị cả ACL, kể cả quyền truy cập mặc định trên thư mục nếu có; chỉ nhìn cột quyền cơ bản có thể bỏ sót người được cấp quyền riêng. Nếu lệnh chưa được cài, ghi nhận thiếu công cụ thay vì kết luận không có ACL. Tham khảo [Ubuntu: getfacl](https://manpages.ubuntu.com/manpages/noble/man1/getfacl.1.html).

Một mô hình quyền **minh họa**, cần đối chiếu tài khoản ghi log thực tế:

- Thư mục ứng dụng: `0750`, chủ sở hữu là tài khoản được thiết kế để quản lý thư mục.
- Tệp: `0640`, chủ sở hữu ghi được; nhóm vận hành được đọc; người khác không được đọc.
- Tài khoản dịch vụ không được sửa các tệp cấu hình chính sách log do quản trị viên kiểm soát.

Không chạy `chmod -R` hay `chown -R` lên toàn bộ `/var/log`. Các dịch vụ, journal và tệp kiểm toán có yêu cầu khác nhau.

Sửa quyền một lần chưa đủ: sau xoay vòng, tệp mới có thể được tạo với quyền khác. Nếu rsyslog là thành phần tạo tệp, kiểm tra `fileCreateMode` cùng umask của tiến trình; đây là thiết lập cho tệp mới, không tự sửa quyền mọi tệp cũ. Xem [rsyslog: fileCreateMode](https://docs.rsyslog.com/doc/reference/parameters/omfile-filecreatemode.html).

### 3.3. Bản xuất log cũng là dữ liệu cần bảo vệ

Khi hỗ trợ một sự cố, chỉ lấy đúng dịch vụ và khoảng thời gian cần thiết. Trước khi gửi, xem lại bản sao đã làm sạch, xác định người nhận và đặt thời hạn cho bản chia sẻ. Đừng coi tệp nén là tệp đã mã hóa.

Trong kiến trúc tập trung, kiểm tra riêng kết nối truyền, danh tính collector, quyền truy vấn và quyền tải dữ liệu. Mã hóa đường truyền không thay thế việc phân quyền đọc tại đích.

## 4. Chọn thời gian lưu theo mục đích

### 4.1. Tách ba yêu cầu khác nhau

Một chính sách rõ ràng cần phân biệt:

- **Giữ tối thiểu:** cần có đủ lịch sử để xử lý nghiệp vụ hoặc điều tra.
- **Không giữ quá lâu:** giới hạn việc tích lũy dữ liệu không còn cần thiết.
- **Không dùng quá nhiều dung lượng:** bảo vệ khả năng vận hành của máy.

Giới hạn dung lượng có thể khiến lịch sử biến mất trước mục tiêu thời gian. Ngược lại, chỉ giới hạn tuổi log không bảo vệ được đĩa khi lượng log tăng đột biến.

Quản lý lưu trữ phải bao quát cả việc bảo vệ dữ liệu và hủy dữ liệu hết nhu cầu theo chính sách của tổ chức. [NIST SP 800-92](https://csrc.nist.gov/pubs/sp/800/92/final) cung cấp khung quản lý log ở cấp tổ chức; không nên lấy một số ngày từ ví dụ kỹ thuật làm yêu cầu chung cho mọi hệ thống.

### 4.2. Mẫu chính sách tự xây dựng

Bảng sau là **ví dụ học tập**, không phải thời hạn bắt buộc cho Ubuntu hay một ngành nghề:

| Nhóm log | Mục đích | Mục tiêu lưu trong ví dụ | Điều kiện cần kiểm chứng |
|---|---|---|---|
| Debug tạm thời của ứng dụng | Chẩn đoán một lỗi xác định | Tắt debug sau 2 giờ; bản debug giữ tối đa 24 giờ | Có lịch tắt và người xác nhận |
| Log vận hành thường ngày | Xử lý sự cố gần đây | Khoảng 7 ngày tại máy | Đủ dung lượng ở tải dự kiến |
| Sự kiện an ninh đã chọn | Điều tra có kiểm soát | 30 ngày tại kho tập trung | Có người phê duyệt nội dung, quyền và thời hạn |
| Log được giữ cho một sự cố | Bảo toàn dữ kiện của sự cố đó | Theo hồ sơ sự cố được duyệt | Có chủ sở hữu và ngày xem xét lại |

Mỗi nơi lưu cần chính sách riêng. Chẳng hạn, 7 ngày tại máy và 30 ngày tại kho tập trung không có nghĩa mọi bản backup tự hết hạn sau 30 ngày.

Nếu có yêu cầu bảo toàn dữ liệu cho điều tra, cần ghi ngoại lệ cụ thể: phạm vi log, lý do, người phê duyệt và thời điểm xem xét lại. Không biến ngoại lệ thành việc giữ toàn bộ log vô thời hạn.

### 4.3. Ước lượng ngân sách trước khi cấu hình

Một phép tính để lập kế hoạch:

```text
Dung lượng dự kiến
  = lượng log thực tế mỗi ngày × số ngày × hệ số dự phòng
```

Phải dùng số đo cùng loại với kho định cấu hình. Không lấy kích thước JSON trước nén để khẳng định chính xác dung lượng journal sau lưu. Đo trong giai đoạn chưa có xóa cũ hoặc kết hợp số liệu đầu vào của collector; mức sử dụng đĩa không tăng có thể là do log cũ đang bị loại bỏ.

Theo dõi cả số ngày còn tra cứu được, dung lượng và tình trạng mất bản ghi. Một biểu đồ dung lượng “ổn định” chưa chứng minh hệ thống thu thập đầy đủ.

## 5. Thực hành tập trung: chính sách journald cho một máy ảo

### 5.1. Bài toán và điều kiện an toàn

Máy ảo Ubuntu thực hành có dữ kiện giả định:

- Không có yêu cầu giữ log cũ để điều tra.
- Muốn tra cứu khoảng 7 ngày gần nhất ở tải thông thường.
- Lượng journal đo được khi chưa xoay bỏ dữ liệu là khoảng **80 MiB/ngày**.
- Dành khoảng **1 GiB** cho journal bền vững.
- Khi bắt đầu, hệ thống tệp chứa `/var/log` còn hơn **5 GiB** trống.

Tính dự phòng 25%:

```text
80 MiB/ngày × 7 ngày = 560 MiB
560 MiB × 1,25 = 700 MiB
1 GiB = 1024 MiB, lớn hơn 700 MiB
```

Ngân sách có vẻ đủ cho tải giả định. Đây là ước lượng, không phải cam kết giữ đủ 7 ngày trong mọi tình huống.

**Cảnh báo:** cấu hình bên dưới áp dụng cho journal mặc định của toàn máy, không chỉ một ứng dụng. Hạ giới hạn có thể làm log cũ bị loại bỏ. Nếu máy có dữ liệu cần bảo toàn hoặc đang có người khác quản lý chính sách journald, dừng phần thay đổi và thống nhất trước.

### 5.2. Ghi nhận trạng thái ban đầu

```bash
ps -p 1 -o comm=
journalctl --version
df -h /var/log /run
sudo journalctl --disk-usage
sudo systemd-analyze cat-config systemd/journald.conf
```

PID 1 cần là systemd để thực hành theo cách này. Một số container hoặc môi trường chưa khởi động systemd không phù hợp với các bước dưới.

`cat-config` in cấu hình chính và các drop-in theo quy tắc tìm kiếm của systemd. Dùng nó để nhận diện cấu hình chồng lấn; nó không chứng minh daemon đã đọc thành công các giá trị sau lần sửa. Tham khảo [systemd-analyze: cat-config](https://www.freedesktop.org/software/systemd/man/255/systemd-analyze.html#systemd-analyze%20cat-config%20NAME%7CPATH...).

Ghi lại các giá trị đang có và dung lượng ban đầu. Nếu chưa thấy các thiết lập, đừng suy ra rằng giới hạn đang bằng 0: daemon còn có giá trị mặc định.

### 5.3. Tạo một drop-in dành riêng cho bài thực hành

```bash
sudo install -d -o root -g root -m 0755 /etc/systemd/journald.conf.d
sudo test ! -e /etc/systemd/journald.conf.d/60-retention-lab.conf
```

Lệnh `test` không in thông báo khi thành công. Kiểm tra mã thoát bằng `echo $?`: chỉ tiếp tục nếu là `0`. Nếu tệp đã tồn tại, không ghi đè; xác minh người sở hữu cấu hình trước.

Mở tệp mới:

```bash
sudoedit /etc/systemd/journald.conf.d/60-retention-lab.conf
```

Lưu đúng nội dung:

```ini
[Journal]
Storage=persistent
SystemMaxUse=1G
SystemKeepFree=2G
RuntimeMaxUse=64M
MaxRetentionSec=7day
MaxFileSec=1day
```

Ý nghĩa các lựa chọn:

| Thiết lập | Vai trò |
|---|---|
| `Storage=persistent` | Ưu tiên lưu tại `/var/log/journal` |
| `SystemMaxUse=1G` | Giới hạn dung lượng journal bền vững |
| `SystemKeepFree=2G` | Phần trống journald cần chừa cho việc khác |
| `RuntimeMaxUse=64M` | Giới hạn journal tạm trong `/run` |
| `MaxRetentionSec=7day` | Giới hạn tuổi lưu, không phải giữ tối thiểu |
| `MaxFileSec=1day` | Giới hạn thời gian ghi vào một tệp trước xoay vòng |

Drop-in quản trị được ưu tiên hơn tệp chính; kiểm tra thứ tự khi có nhiều drop-in. `persistent` vẫn có thể tạm dùng `/run` khi đĩa chưa sẵn sàng. Xóa theo các tệp journal nên không phải cơ chế xóa chính xác từng bản ghi vào đúng giây hết hạn. Nguồn: [journald.conf](https://www.freedesktop.org/software/systemd/man/255/journald.conf.html).

`SystemKeepFree` không đặt chỗ đĩa cho bạn và không ngăn ứng dụng khác ghi đầy hệ thống tệp. Vẫn cần giám sát đĩa toàn máy.

### 5.4. Áp dụng và xác minh đường ghi

Sau khi xem lại tệp và bảo đảm không có drop-in phía sau ghi đè chính sách:

```bash
sudo systemd-analyze cat-config systemd/journald.conf
sudo systemctl restart systemd-journald.service
sudo journalctl --flush
systemctl is-active systemd-journald.service
sudo journalctl -u systemd-journald.service --since '5 minutes ago' --no-pager
```

Dùng một lệnh `restart`, không tách thành `stop` rồi `start`: các luồng stdout/stderr đang nối journal được bảo toàn qua cách khởi động lại này. `--flush` chuyển dữ liệu tạm sang nơi lưu bền vững khi điều kiện cho phép. Tham khảo [systemd-journald.service](https://www.freedesktop.org/software/systemd/man/255/systemd-journald.service.html).

Nếu dịch vụ không hoạt động hoặc xuất hiện cảnh báo khóa cấu hình không nhận diện, chưa coi là thành công. Đối chiếu `man journald.conf` của chính máy, sửa lại tệp rồi kiểm tra tiếp.

Ghi một sự kiện giả, tuyệt đối không thử bằng mật khẩu hoặc token thật:

```bash
printf 'event=retention_lab_check outcome=ok request_id=lab-001\n' \
  | systemd-cat -t retention-lab -p info

sudo journalctl -t retention-lab --since '5 minutes ago' --no-pager
sudo journalctl --directory=/var/log/journal -t retention-lab \
  --since '5 minutes ago' --no-pager
sudo journalctl --disk-usage
```

`systemd-cat` đưa đầu vào vào journal; `-t` đặt nhãn và `-p` đặt mức ưu tiên. Xem [systemd-cat](https://www.freedesktop.org/software/systemd/man/255/systemd-cat.html).

Truy vấn với `--directory=/var/log/journal` giúp kiểm tra sự kiện đã xuất hiện trong kho bền vững. Nếu chưa thấy, kiểm tra lỗi ghi, quyền và bố trí lưu trữ thay vì tự xóa thư mục journal để thử lại.

### 5.5. Điều gì được coi là đạt?

| Quan sát | Kết luận có thể rút ra |
|---|---|
| Dịch vụ báo `active`, không có cảnh báo cấu hình liên quan | Bước áp dụng có tín hiệu tốt |
| Có sự kiện `lab-001` ở kho bền vững | Đường ghi thử hoạt động |
| Dung lượng được báo cáo | Có số đo để theo dõi tiếp |
| Vừa đặt giới hạn 7 ngày | Chưa chứng minh đã giữ đủ lịch sử 7 ngày |

Sau khi vận hành đủ lâu, kiểm tra một sự kiện đã biết từ các ngày trước và so sánh khoảng thời gian còn tra cứu được với mục tiêu. Nếu cần chứng minh tồn tại qua khởi động lại, thực hiện trong lịch thử nghiệm của máy ảo, không tự khởi động lại máy chủ sản xuất.

`--disk-usage` tính cả tệp đang ghi lẫn tệp lưu trữ. Vacuum chỉ xử lý tệp lưu trữ; ghép với `--rotate` làm phạm vi dữ liệu có thể xóa rộng hơn. Đây là thao tác xóa, không phải phép thử an toàn để chứng minh retention. Bài này không yêu cầu vacuum hoặc xóa thủ công. Nguồn: [journalctl: quản lý dung lượng](https://www.freedesktop.org/software/systemd/man/255/journalctl.html#--vacuum-size=).

### 5.6. Hoàn nguyên cấu hình

Vì tệp `60-retention-lab.conf` được tạo mới cho bài này, mở lại bằng `sudoedit` và bỏ các dòng thiết lập của bài, chỉ để lại `[Journal]` nếu muốn giữ vỏ tệp. Sau đó chạy lại `restart`, `--flush` và các bước kiểm tra ở trên.

Kiểm tra `cat-config` để biết những thiết lập cũ nào trở lại có hiệu lực. Hoàn nguyên cấu hình không khôi phục bản ghi đã bị loại bỏ. Không dùng việc đổi lại giới hạn như một phương án backup.

## 6. Đối với log văn bản: kiểm tra thêm logrotate

Ví dụ thực hành vừa rồi chỉ quản lý journal. Nếu một dịch vụ còn ghi `/var/log/myapp/app.log`, cần kiểm tra chính sách cho nhánh đó, không đưa tệp nhị phân journal vào logrotate.

Những điểm cần đọc trong cấu hình logrotate:

| Mục | Cần hiểu đúng |
|---|---|
| `daily`, `rotate 7` | Lịch và số bản xoay vòng, không bảo đảm đúng 7 ngày |
| `maxage` | Tuổi bản cũ chỉ được xét khi log đến lúc xoay |
| `create` | Quyền và chủ sở hữu của tệp mới |
| `compress` | Tiết kiệm chỗ, không bảo mật nội dung |
| `copytruncate` | Có khoảng đua sao chép/cắt tệp, có thể mất log |

Kiểm tra thử mà chưa xoay thật:

```bash
sudo logrotate --debug /etc/logrotate.conf
systemctl list-timers --all logrotate.timer
```

Chế độ `--debug` không sửa log hay cập nhật state file. Nếu không thấy timer, kiểm tra cách máy thực sự chạy logrotate; không mặc nhiên kết luận tác vụ đang chạy. Đối chiếu [tài liệu chính thức logrotate](https://github.com/logrotate/logrotate/blob/main/logrotate.8.in) và `man logrotate` tại máy.

Không thêm tùy tiện lệnh `kill` hoặc `postrotate` sao chép từ dịch vụ khác. Cách yêu cầu tiến trình mở lại tệp log phụ thuộc ứng dụng. Sau một lần xoay thật đã được phép, cần xác nhận cả khả năng ghi tiếp lẫn quyền đọc của tệp mới.

## 7. Nếu phát hiện bí mật đã lọt vào log

Ưu tiên ngăn tiếp tục phát sinh và hạn chế sử dụng bí mật bị lộ, không vội xóa mọi dấu vết:

1. Thông báo người chịu trách nhiệm xử lý sự cố qua kênh được phép; không gửi kèm giá trị bí mật.
2. Sửa nhánh ghi log hoặc giảm phạm vi debug gây lộ, vẫn giữ các sự kiện cần thiết.
3. Thu hồi hoặc thay thông tin xác thực bị ảnh hưởng theo quy trình của dịch vụ.
4. Rà soát người có thể đọc và những nơi đã nhận bản sao.
5. Bảo toàn dữ kiện cần điều tra trong phạm vi được duyệt; tạo bản đã làm sạch nếu cần chia sẻ.
6. Xử lý các bản chứa bí mật theo quyết định có ghi nhận, bao gồm collector, bản xuất và backup.

Việc bỏ một trường khỏi giao diện hoặc xóa tệp trên máy nguồn không thu hồi được bản sao người khác đã tải. Bản ghi sự cố nên dùng mã tham chiếu của bí mật và thời gian liên quan, không lặp lại chính bí mật đó.

## 8. Tự kiểm tra

### Câu hỏi

1. Vì sao cấp quyền chạy một truy vấn `journalctl -u myapp.service` không tự tạo phân quyền riêng cho dịch vụ?
2. Nếu tải trong bài thực hành tăng thành **200 MiB/ngày**, ngân sách 1 GiB có còn phù hợp với mục tiêu 7 ngày và dự phòng 25% không?
3. Đặt `MaxRetentionSec=7day` có bảo đảm mọi bản ghi đều tồn tại ít nhất 7 ngày không?
4. Sau khi xoay vòng, tệp mới trở thành đọc được bởi mọi người. Cần kiểm tra chỗ nào ngoài quyền tệp hiện tại?
5. Một token đã bị xóa khỏi log tại máy, nhưng trước đó đã gửi lên ticket hỗ trợ. Sự cố đã kết thúc chưa?

### Gợi ý đối chiếu

1. Bộ lọc truy vấn chọn kết quả, không thay quyền trên kho dữ liệu. Cần kiểm soát người đọc ở lớp lưu trữ hoặc dịch vụ truy cập log.
2. `200 × 7 × 1,25 = 1750 MiB`, vượt `1024 MiB` khoảng `726 MiB`. Cần điều chỉnh ngân sách hoặc kiến trúc lưu; không hứa giữ đủ 7 ngày với cấu hình hiện tại.
3. Không. Giới hạn dung lượng và điều kiện vận hành có thể làm lịch sử ngắn hơn; đây không phải cam kết lưu tối thiểu.
4. Kiểm tra cơ chế tạo tệp: ứng dụng, rsyslog, logrotate, umask và ACL mặc định liên quan.
5. Chưa. Cần xử lý hiệu lực token, người đã truy cập và các bản sao, đồng thời bảo toàn dữ kiện theo quy trình sự cố.

## Checklist trước khi đưa chính sách vào vận hành

- [ ] Mỗi nguồn log có người chịu trách nhiệm và mục đích sử dụng.
- [ ] Không cần ghi giá trị bí mật để chẩn đoán các sự kiện thông thường.
- [ ] Quyền đọc được rà soát tại máy, collector và bản chia sẻ.
- [ ] Tệp mới sau xoay vòng giữ đúng quyền thiết kế.
- [ ] Phân biệt rõ thời gian tối thiểu, tuổi tối đa và ngân sách đĩa.
- [ ] Có phép tính theo tải thực tế và kiểm tra khi tải tăng.
- [ ] Chính sách bao quát bản sao, backup và ngoại lệ bảo toàn.
- [ ] Kiểm tra đường ghi và lịch sử thực tế, không chỉ đọc cấu hình.
- [ ] Có cách hoàn nguyên cấu hình và hiểu rằng log đã xóa không tự trở lại.

Điểm cốt lõi: giảm dữ liệu nhạy cảm ngay tại nguồn, giới hạn người đọc ở mọi nơi lưu và kiểm chứng retention bằng lịch sử thực tế. Một con số trong tệp cấu hình chỉ là một phần của chính sách bảo vệ log.
