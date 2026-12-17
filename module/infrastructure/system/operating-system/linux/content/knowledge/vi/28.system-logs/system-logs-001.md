# Phân loại nhật ký kernel, hệ thống, xác thực và ứng dụng

## Mục tiêu và phạm vi

Nhật ký (log) là các bản ghi về hoạt động đã được phần mềm quan sát và ghi lại. Khi một máy Ubuntu mất mạng, đăng nhập thất bại hoặc một dịch vụ dừng, việc đầu tiên cần xác định là **thành phần nào phát ra bản ghi**, rồi mới chọn nơi đọc.

Sau bài này, bạn có thể:

- Phân biệt nhật ký kernel, hệ thống, xác thực và ứng dụng theo nội dung và nguồn phát.
- Chọn điểm bắt đầu phù hợp trên Ubuntu dùng systemd.
- Đọc một bản ghi mà không nhầm tên tệp, mức nghiêm trọng và nguyên nhân sự cố.
- Ghép các nguồn thành một dòng thời gian, đồng thời nêu rõ giới hạn của bằng chứng.

Bài thuộc phần **Nhật ký hệ thống** trong nội dung quản trị và chẩn đoán Linux. Môi trường minh họa là Ubuntu có systemd, với cú pháp phổ biến trên Ubuntu 24.04 LTS. Máy cài tối giản, máy trạm và máy chủ có thể có các gói, dịch vụ và cách lưu log khác nhau. Không cần cài thêm phần mềm, khởi động lại dịch vụ hay gây lỗi để thực hành.

## 1. Phân loại theo nguồn, không chỉ theo tệp

Hãy dùng bốn câu hỏi sau để định hướng:

| Nhóm | Câu hỏi chính | Ví dụ nội dung | Điểm bắt đầu |
|---|---|---|---|
| Kernel | Nhân hệ điều hành quan sát điều gì? | Nhận diện thiết bị, lỗi I/O, thay đổi liên kết mạng, tình trạng bộ nhớ | Nhật ký kernel trong journal; bộ đệm kernel qua `dmesg` |
| Hệ thống | Hệ điều hành và dịch vụ nền đang ở trạng thái nào? | Unit bắt đầu/dừng/thất bại, gắn hệ thống tệp, đồng bộ giờ, cấu hình mạng | Journal của boot hoặc unit liên quan |
| Xác thực | Ai đang cố xác thực, mở phiên hoặc dùng quyền cao hơn? | SSH thành công/thất bại, PAM, hoạt động `sudo` được ghi nhận | Nguồn SSH/PAM/sudo; tệp auth nếu được cấu hình |
| Ứng dụng | Phần mềm phục vụ công việc đang xử lý điều gì? | Yêu cầu HTTP, lỗi truy vấn, ngoại lệ, tác vụ nền | Journal của ứng dụng hoặc log riêng của nó |

Đây là **khung phân loại phục vụ điều tra**, không phải bốn kho dữ liệu bắt buộc tách biệt. Một thông báo của SSH vừa thuộc dịch vụ hệ thống, vừa mang nội dung xác thực. Một lỗi ghi dữ liệu có thể xuất hiện ở cả kernel và ứng dụng.

Ví dụ: “trang web báo lỗi” là triệu chứng phía người dùng. Nó chưa cho biết phải đọc duy nhất log ứng dụng. Nếu cùng lúc kernel báo lỗi I/O, dịch vụ cơ sở dữ liệu dừng và web trả lỗi, cần nối cả ba lớp.

### Bốn trục không nên trộn lẫn

| Trục | Nó mô tả điều gì? | Ví dụ |
|---|---|---|
| Nguồn/chủ đề | Ai phát bản ghi, bản ghi nói về việc gì? | Kernel; SSH; ứng dụng đặt lịch |
| Kênh thu nhận | Bản ghi đến bộ thu bằng cách nào? | Kênh kernel, syslog, stdout/stderr |
| Kho/định dạng | Dữ liệu được lưu ở đâu và dưới dạng nào? | Journal có cấu trúc; tệp văn bản; hệ thống thu gom từ xa |
| Mức nghiêm trọng | Nguồn phát đánh giá sự kiện nghiêm trọng đến đâu? | `info`, `warning`, `err` |

Từ “syslog” có thể chỉ giao thức/cơ chế ghi log, phần mềm xử lý log, hoặc tên tệp `/var/log/syslog`. Cần nói rõ nghĩa đang dùng.

## 2. Log được thu nhận và lưu trên Ubuntu như thế nào?

### 2.1. Journal và tệp văn bản có thể cùng tồn tại

`systemd-journald` thu nhận dữ liệu từ kernel, syslog, Journal API, stdout/stderr của các unit và hệ thống audit. Nó lưu các bản ghi có cấu trúc. `journalctl` là công cụ đọc journal; không dùng `cat` hoặc `grep` trực tiếp lên tệp `.journal` để diễn giải chúng. Journal có thể nằm dưới `/var/log/journal` hoặc `/run/log/journal`; loại lưu trong `/run` không tồn tại qua reboot. [Tài liệu systemd-journald](https://www.freedesktop.org/software/systemd/man/255/systemd-journald.service.html)

Sơ đồ khái niệm:

```text
Kernel -------------------------+
Syslog / Journal API -----------+--> systemd-journald --> journal
Stdout/stderr của unit ---------+                        |
                                                        +--> journalctl

Nguồn log --> rsyslog (nếu có và được cấu hình) --> tệp văn bản / đích khác

Ứng dụng --> tệp riêng hoặc bộ thu riêng (tùy ứng dụng)
```

Sơ đồ không khẳng định mọi máy đều chạy rsyslog, cũng không khẳng định mọi log ứng dụng đều đi qua journald. Hãy kiểm tra máy thực hành thay vì áp đặt sơ đồ lên nó.

Những đường dẫn truyền thống thường gặp gồm:

| Đường dẫn | Nội dung thường tìm | Điều kiện cần nhớ |
|---|---|---|
| `/var/log/syslog` | Thông báo tổng hợp từ hệ thống và dịch vụ | Không phải bản sao đầy đủ của mọi log |
| `/var/log/kern.log` | Thông báo kernel | Chỉ có nếu cơ chế ghi tệp được cấu hình |
| `/var/log/auth.log` | Xác thực, phiên đăng nhập, hoạt động sudo | Không chứa toàn bộ hành vi của người dùng |
| `/var/log/<ứng-dụng>/` | Log riêng của ứng dụng | Tên và định dạng tùy gói/cấu hình |

Ubuntu có tài liệu về các tệp log truyền thống, nhưng việc chúng tồn tại trên máy cụ thể còn phụ thuộc dịch vụ và cấu hình ghi log. Không thấy `auth.log` không đủ để kết luận máy không ghi sự kiện xác thực. [Hướng dẫn xem log của Ubuntu](https://ubuntu.com/tutorials/viewing-and-monitoring-log-files)

### 2.2. Kiểm kê trước khi tìm

Các lệnh dưới đây chỉ đọc thông tin, không thay cấu hình:

```bash
cat /etc/os-release
journalctl --version
systemctl status systemd-journald.service rsyslog.service --no-pager
ls -ld /var/log/journal /run/log/journal
ls -l /var/log/syslog* /var/log/kern.log* /var/log/auth.log*
```

Cách xử lý kết quả:

- `rsyslog.service` không tồn tại: ghi nhận máy không có unit đó; tiếp tục kiểm tra journal.
- Một đường dẫn không tồn tại: coi đó là dữ kiện về bố trí log, không phải yêu cầu tự tạo tệp.
- `Permission denied`: phân biệt thiếu quyền đọc với không có dữ liệu.
- Tệp có kích thước 0: không tự động kết luận nguồn phát không có hoạt động; cần xác minh tuyến ghi log.
- Có nhiều tệp cùng tên với hậu tố: có thể đang nhìn cả tệp hiện hành và tệp đã luân chuyển.

Chỉ dùng quyền đọc đã được cấp. Với log hệ thống, có thể cần `sudo` hoặc quyền nhóm phù hợp; không sửa quyền tệp hay tự thêm tài khoản vào nhóm để vượt qua giới hạn. Các lệnh chẩn đoán không chủ động sửa dữ liệu, nhưng việc dùng `sudo` có thể tự tạo thêm bản ghi xác thực. [Quyền truy cập journal](https://www.freedesktop.org/software/systemd/man/255/journalctl.html)

## 3. Nhận diện từng nhóm log

### 3.1. Nhật ký kernel

Kernel quản lý tài nguyên cốt lõi và tương tác với phần cứng. Thông báo kernel giúp định vị các vấn đề như thiết bị không được nhận diện, lỗi đọc/ghi hoặc thay đổi trạng thái driver.

Thông báo qua `printk` được đưa vào một **bộ đệm vòng** của kernel. `dmesg` đọc bộ đệm này. Vì dung lượng hữu hạn, không nên coi đây là kho lịch sử lâu dài. [Tài liệu ghi thông báo của nhân Linux](https://docs.kernel.org/core-api/printk-basics.html)

Điểm bắt đầu trên Ubuntu:

```bash
# Kernel trong journal của lần khởi động hiện tại
sudo journalctl -k -b -n 80 --no-pager

# Các boot còn có dữ liệu để đọc
sudo journalctl --list-boots

# Chỉ thực hiện nếu danh sách trên có boot trước
sudo journalctl -k -b -1 -n 80 --no-pager

# Một góc nhìn khác: bộ đệm kernel hiện tại
sudo dmesg | tail -n 80
```

Ubuntu hướng dẫn đọc kernel bằng `journalctl -k` và chọn boot bằng `-b`. Dữ liệu boot trước chỉ có nếu hệ thống đã lưu và còn giữ nó. [Hướng dẫn system logging của Ubuntu](https://ubuntu.com/os/docs/latest/how-to/system-management/system-services/system-logging/)

Ví dụ **giả lập, đã rút gọn**, không phải kết quả từ máy thực hành:

```text
2026-05-18T08:15:01+00:00 lab01 kernel: demo_disk: I/O error on read
2026-05-18T08:15:02+00:00 lab01 kernel: demo_net: link is down
```

Hai dòng này thuộc nhóm kernel theo nguồn phát. Dòng đầu là đầu mối kiểm tra lớp lưu trữ; dòng sau là đầu mối kiểm tra liên kết mạng. Chúng chưa tự chứng minh ổ đĩa hỏng vật lý hoặc cáp bị rút.

Không dùng bộ lọc chỉ tìm từ `error` để đại diện cho toàn bộ tình trạng kernel. Một sự kiện thay đổi trạng thái có thể rất liên quan dù không có từ đó. Cũng không dùng tên thiết bị sau reboot để khẳng định đó chính là thiết bị của lần trước nếu chưa đối chiếu định danh.

### 3.2. Nhật ký hệ thống

Trong bài này, “nhật ký hệ thống” theo nghĩa hẹp là bản ghi về vận hành hệ điều hành và các dịch vụ nền: quản lý unit, mạng, phân giải tên, gắn hệ thống tệp hoặc đồng bộ thời gian. Theo nghĩa rộng, người quản trị đôi khi dùng “system logs” để gọi toàn bộ log của máy, kể cả kernel và xác thực. Nêu rõ nghĩa sẽ tránh tranh luận không cần thiết.

Một thông báo `systemd[1]` về unit thất bại và một ngoại lệ do ứng dụng trong unit ấy phát ra có thể nằm cạnh nhau. Dòng thứ nhất mô tả vòng đời dịch vụ; dòng thứ hai có thể giải thích vì sao nó thất bại.

Lệnh minh họa, với unit cần được xác minh có trên máy:

```bash
# Tổng quan các unit đang ở trạng thái failed
systemctl --failed --no-pager

# Xác định trình quản lý mạng nào có trên máy
systemctl status NetworkManager.service systemd-networkd.service --no-pager

# Chỉ dùng tên tương ứng với dịch vụ thực tế cần điều tra
sudo journalctl -b -u systemd-networkd.service -n 80 --no-pager
```

Không coi `NetworkManager` và `systemd-networkd` là hai thành phần bắt buộc cùng quản lý mọi giao diện. Với Ubuntu dùng Netplan, cần tìm backend thực tế thay vì chỉ tìm tên “netplan” trong log.

Ví dụ giả lập:

```text
2026-05-18T08:16:00+00:00 lab01 systemd[1]: Starting demo-report.service...
2026-05-18T08:16:01+00:00 lab01 systemd[1]: demo-report.service: Failed with result 'exit-code'.
```

Kết luận hợp lệ: unit đã được khởi động rồi báo thất bại với kết quả nêu trên. Chưa đủ bằng chứng nói dịch vụ thiếu bộ nhớ, sai mật khẩu hay sai cú pháp cấu hình.

Trạng thái hiện tại và log lịch sử trả lời hai câu hỏi khác nhau. Một dịch vụ đang `active` vẫn có thể đã gián đoạn trước đó; một unit đang `failed` không cho biết toàn bộ chuỗi sự kiện nếu chỉ nhìn trạng thái.

### 3.3. Nhật ký xác thực và sử dụng quyền

Nhóm này hỗ trợ trả lời:

- Sự kiện liên quan tài khoản nào?
- Đó là thử xác thực, xác thực thành công, mở/đóng phiên hay dùng quyền?
- Nguồn truy cập và phương thức nào đã được ghi?
- Có sự kiện cùng thời điểm giúp phân biệt nhập sai với sự cố dịch vụ không?

Nguồn thường gặp là SSH, các thành phần PAM, trình đăng nhập và sudo. Thử xem theo tên nguồn đã xác minh:

```bash
sudo journalctl -b -t sshd -n 60 --no-pager
sudo journalctl -b -t sudo -n 60 --no-pager

# Bộ lọc bổ sung theo facility, không thay thế kiểm tra từng nguồn
sudo journalctl -b --facility=auth,authpriv -n 60 --no-pager
```

Trong syslog, **facility** là nhãn phân hệ như `kern`, `daemon`, `auth`, `authpriv`; nó khác mức nghiêm trọng. Tên `authpriv` không tự chứng minh toàn tuyến truyền và lưu log đã được mã hóa hoặc bảo vệ đúng. Việc chọn đích tệp còn tùy quy tắc của bộ xử lý syslog. [Bộ lọc của rsyslog](https://docs.rsyslog.com/doc/configuration/filters.html)

Nếu máy có OpenSSH server, kiểm tra unit rồi đọc log của nó:

```bash
systemctl status ssh.service --no-pager
sudo journalctl -b -u ssh.service -n 60 --no-pager
```

`ssh.service` là ví dụ trên Ubuntu, không phải tên bắt buộc trên mọi bản phân phối. Bộ lọc theo identifier và unit cũng không hoàn toàn tương đương.

Ví dụ giả lập:

```text
2026-05-18T08:20:00+00:00 lab01 sshd[2201]: Failed password for learner from 192.0.2.44 port 40000 ssh2
2026-05-18T08:20:07+00:00 lab01 sshd[2210]: Accepted publickey for learner from 192.0.2.44 port 40001 ssh2
```

Hai dòng cho biết một lần xác thực bằng mật khẩu thất bại và một lần xác thực bằng khóa công khai thành công được ghi nhận. Không đủ cơ sở khẳng định cùng một người thực hiện, hay lần thành công là trái phép.

OpenSSH có tùy chọn điều khiển độ chi tiết và facility ghi log. Tăng độ chi tiết có thể ảnh hưởng riêng tư; bài này không yêu cầu thay đổi chúng. [Tài liệu OpenSSH về LogLevel và SyslogFacility](https://man.openbsd.org/sshd_config)

Phân biệt thêm:

- **Xác thực** kiểm tra danh tính; **cấp quyền** quyết định được làm gì; **phiên** là ngữ cảnh hoạt động sau các bước liên quan.
- Log sudo không mặc nhiên là bản ghi đầy đủ mọi lệnh trong một shell đặc quyền.
- Không có dòng thất bại trong kết quả đã lọc không đồng nghĩa không từng có thất bại.
- Đăng nhập vào tài khoản của một ứng dụng web không nhất thiết xuất hiện trong `auth.log` của hệ điều hành.

### 3.4. Nhật ký ứng dụng

Log ứng dụng giải thích hành vi gần nghiệp vụ hơn: yêu cầu nào được xử lý, tác vụ nào thất bại, mã lỗi nào được trả về. Hai dạng dễ gặp là:

| Dạng | Mục đích thường gặp | Điều cần đọc |
|---|---|---|
| Access/request log | Ghi nhận yêu cầu được tiếp nhận/xử lý | Thời điểm, đường dẫn, trạng thái, mã yêu cầu |
| Error/diagnostic log | Ghi nhận lỗi hoặc tình trạng nội bộ | Thành phần, thông báo, ngoại lệ, liên kết tới yêu cầu |

Với NGINX, module HTTP log ghi request theo định dạng được cấu hình; `access_log` có thể đổi đường dẫn hoặc bị tắt. Không suy đường dẫn chỉ từ việc máy có cài NGINX. [Tài liệu NGINX access log](https://nginx.org/en/docs/http/ngx_http_log_module.html)

NGINX cũng có `error_log` riêng, với đích và mức ghi có thể cấu hình, bao gồm stderr hoặc syslog. Access log và error log không thay thế cho nhau. [Tài liệu NGINX error_log](https://nginx.org/en/docs/ngx_core_module.html#error_log)

Nếu máy đã có dịch vụ NGINX và các tệp dưới đây:

```bash
sudo journalctl -b -u nginx.service -n 60 --no-pager
sudo tail -n 40 /var/log/nginx/access.log
sudo tail -n 40 /var/log/nginx/error.log
```

Không cài NGINX chỉ để làm bài. Nếu không có, chọn một ứng dụng được phép quan sát hoặc dùng ví dụ giả lập ở phần thực hành.

Việc một ứng dụng chạy dưới systemd không bảo đảm log nghiệp vụ của nó đều vào journal. Cần kiểm tra cơ chế ứng dụng và cách unit nối stdout/stderr. Các thuộc tính `StandardOutput=`, `StandardError=` và `SyslogIdentifier=` ảnh hưởng đến cách log của tiến trình được chuyển và gắn nhãn. [Tài liệu môi trường thực thi systemd](https://www.freedesktop.org/software/systemd/man/255/systemd.exec.html)

Ví dụ giả lập:

```text
2026-05-18T08:25:00+00:00 lab01 demo-report[3100]: request_id=R17 report generation failed: storage unavailable
```

Đây là bằng chứng ứng dụng báo không dùng được lưu trữ cho yêu cầu R17. Muốn tìm nguyên nhân, cần đối chiếu các lớp dưới và các bản ghi cùng mã yêu cầu, không chỉ đọc lại thông báo này.

## 4. Đọc một bản ghi có phương pháp

### 4.1. Tách vỏ bản ghi và nội dung

Với dòng giả lập:

```text
2026-05-18T08:25:00+00:00 lab01 demo-report[3100]: request_id=R17 report generation failed
```

Hãy ghi riêng:

| Thành phần | Giá trị trong ví dụ | Câu hỏi kiểm chứng |
|---|---|---|
| Thời gian | `2026-05-18T08:25:00+00:00` | Có cùng múi giờ với nguồn khác không? |
| Máy | `lab01` | Đúng máy cần điều tra không? |
| Nhãn nguồn | `demo-report` | Đây là tên chương trình, identifier hay nhãn tùy đặt? |
| PID hiển thị | `3100` | Có đang đối chiếu đúng boot và đúng vòng đời tiến trình? |
| Nội dung | `request_id=R17 ... failed` | Ứng dụng quan sát được gì, còn thiếu gì? |

Một PID có thể được dùng lại. Một nhãn có thể không trùng tên unit. Một câu trong trường message có thể chứa dữ liệu do người dùng bên ngoài cung cấp. Không chạy lệnh, mở liên kết hay áp dụng “hướng dẫn sửa lỗi” chỉ vì chúng xuất hiện trong log.

### 4.2. Dùng metadata khi cần phân biệt nguồn

Journal có các trường như:

| Trường | Ý nghĩa sử dụng |
|---|---|
| `MESSAGE` | Nội dung thông báo |
| `PRIORITY` | Mức nghiêm trọng |
| `SYSLOG_IDENTIFIER` | Nhãn tương thích syslog |
| `_SYSTEMD_UNIT` | Unit liên quan đến tiến trình phát |
| `_PID`, `_UID` | Metadata tiến trình |
| `_BOOT_ID` | Định danh lần khởi động |
| `_TRANSPORT` | Kênh journal nhận bản ghi |

Ví dụ `_TRANSPORT=stdout` có thể là dữ liệu từ stdout **hoặc stderr** của dịch vụ, không tự có nghĩa “không lỗi”. `_TRANSPORT=kernel` xác định kênh kernel. Không phải bản ghi nào cũng có đầy đủ các trường trên. [Tài liệu các trường journal](https://www.freedesktop.org/software/systemd/man/255/systemd.journal-fields.html)

Để nhìn metadata của một bản ghi gần đây:

```bash
sudo journalctl -b -n 1 -o verbose --no-pager
```

Khi báo cáo, giữ tách biệt nhãn hiển thị trong message với metadata mà hệ thống thu nhận. Không suy tài khoản đang đăng nhập chỉ từ `_UID` của daemon phục vụ đăng nhập.

### 4.3. Mức nghiêm trọng là trục riêng

Các mức quen thuộc có thứ tự:

| Số | Tên | Cách hiểu ngắn |
|---|---|---|
| 0 | emerg | Tình trạng khẩn cấp nhất |
| 1 | alert | Cần xử lý ngay |
| 2 | crit | Nghiêm trọng |
| 3 | err | Lỗi |
| 4 | warning | Cảnh báo |
| 5 | notice | Sự kiện đáng chú ý |
| 6 | info | Thông tin hoạt động |
| 7 | debug | Thông tin gỡ lỗi |

Số nhỏ hơn tương ứng mức nghiêm trọng hơn. Đây không phải thang điểm chất lượng máy. Cũng không nên xem mọi dòng `warning` như nguyên nhân hoặc bỏ qua mọi dòng `info`.

Một số bộ lọc hữu ích:

```bash
# err và các mức nghiêm trọng hơn, tức 0..3
sudo journalctl -b -p err -n 60 --no-pager

# Chỉ mức warning, không phải toàn bộ 0..4
sudo journalctl -b -p warning..warning -n 60 --no-pager
```

Các tùy chọn lọc theo priority, identifier, facility và định dạng verbose được mô tả trong [journalctl](https://www.freedesktop.org/software/systemd/man/255/journalctl.html). Bộ lọc mức độ giúp ưu tiên đọc; khi đã khoanh vùng, cần xem cả ngữ cảnh quanh sự kiện.

## 5. Quy trình chọn log theo triệu chứng

Dùng quy trình **triệu chứng → lớp liên quan → thời gian → đối chiếu**:

1. **Mô tả triệu chứng cụ thể.** Ví dụ: “báo cáo R17 thất bại trên lab01”, không chỉ “máy lỗi”.
2. **Xác định khoảng thời gian và múi giờ.** Ghi cả năm, ngày và offset khi có thể.
3. **Xác định boot và dịch vụ.** Đặc biệt quan trọng nếu máy vừa reboot hoặc dịch vụ đã chạy lại.
4. **Đọc nguồn gần triệu chứng nhất.** Lỗi nghiệp vụ bắt đầu từ ứng dụng; đăng nhập thất bại bắt đầu từ nguồn xác thực.
5. **Đối chiếu lớp dưới hoặc lớp liên quan.** Tìm các sự kiện tương ứng ở hệ thống và kernel.
6. **Ghi kết luận có giới hạn.** Tách “đã thấy trong log” khỏi “giả thuyết cần kiểm tra”.

| Triệu chứng | Nguồn đầu tiên | Nguồn đối chiếu | Tránh kết luận vội |
|---|---|---|---|
| Không đăng nhập SSH được | SSH/PAM | Trạng thái dịch vụ, mạng | Mọi thất bại đều do sai mật khẩu |
| Mất mạng sau thay đổi cấu hình | Dịch vụ mạng thực tế | Kernel, phân giải tên | Mọi lỗi mạng đều do Netplan |
| Ứng dụng báo không ghi được dữ liệu | Log ứng dụng | Dịch vụ lưu trữ, kernel | Mọi lỗi ghi đều do ổ đĩa hỏng |
| Dịch vụ vừa dừng | Vòng đời unit | Log ứng dụng ngay trước đó | Dòng “failed” chính là nguyên nhân gốc |
| Máy trạm không nhận thiết bị | Kernel | Dịch vụ liên quan thiết bị | Chỉ cần tìm trong log desktop |

Khi cần một cửa sổ thời gian rõ ràng, thay ngày giờ bằng dữ kiện của bạn:

```bash
sudo journalctl -b \
  --since "2026-05-18 08:10:00 UTC" \
  --until "2026-05-18 08:30:00 UTC" \
  -o short-iso --no-pager
```

Không thêm `-b` hiện tại nếu sự kiện thuộc boot khác. Cửa sổ thời gian sai có thể làm một bộ lọc đúng trả về rỗng.

## 6. Không có log nghĩa là gì?

“Kết quả không có dòng nào” chỉ là kết quả của **truy vấn hiện tại đối với dữ liệu hiện có và quyền hiện có**.

Kiểm tra lần lượt:

- Có chọn sai máy, boot, unit, identifier hoặc khoảng thời gian không?
- Có chỉ đọc một phần journal do quyền truy cập không?
- Ứng dụng có ghi sang tệp hoặc bộ thu riêng không?
- Dữ liệu cần tìm đã bị loại khỏi thời hạn/dung lượng lưu giữ chưa?
- Tuyến ghi log có lọc mức, giới hạn tốc độ hoặc bỏ bớt bản ghi không?
- Tệp hiện tại có phải chỉ là phần mới nhất sau luân chuyển không?

Journald có các thiết lập lưu trữ, giới hạn dung lượng, thời hạn lưu giữ và giới hạn tốc độ. Vì vậy, log còn lại không nhất thiết là toàn bộ những gì từng xảy ra. Trong bài này chỉ nhận diện giới hạn, không chỉnh các thiết lập ấy. [Tài liệu journald.conf](https://www.freedesktop.org/software/systemd/man/255/journald.conf.html)

Với tệp văn bản, có thể kiểm tra phần lịch sử được phép đọc:

```bash
ls -l /var/log/auth.log*
sudo tail -n 40 /var/log/auth.log.1

# Chỉ nếu tệp này có thật và bạn được phép đọc
sudo zgrep -F 'sshd' /var/log/auth.log.2.gz | tail -n 40
```

Hậu tố `.1`, `.2.gz` chỉ là ví dụ thường gặp, không phải quy tắc đặt tên bắt buộc hay bằng chứng về số ngày lưu giữ. Dùng `tail` nghĩa là bạn đang xem một đoạn cuối, không phải toàn bộ lịch sử.

Không xóa, làm rỗng, ép luân chuyển log, khởi động lại dịch vụ hay bật debug chỉ để “xem có ghi log không”. Các thao tác đó có thể thay đổi hiện trạng và nằm ngoài phạm vi quan sát của bài.

## 7. Thực hành phân loại và đối chiếu

### 7.1. Bài tập trên dữ liệu giả lập

Toàn bộ bản ghi sau là dữ liệu học tập trên máy giả định `lab01`, cùng ngày, cùng múi giờ UTC và cùng boot. Ký hiệu K1–K5 là mã dòng cho bài tập, không phải một phần định dạng log.

```text
K1  2026-05-18T10:00:00+00:00 lab01 kernel: demo_disk: I/O error on write
K2  2026-05-18T10:00:01+00:00 lab01 demo-store[4100]: write failed: input/output error
K3  2026-05-18T10:00:02+00:00 lab01 systemd[1]: demo-store.service: Failed with result 'exit-code'.
K4  2026-05-18T10:00:03+00:00 lab01 demo-web[4200]: request_id=R42 storage request failed
K5  2026-05-18T10:02:00+00:00 lab01 sshd[4300]: Accepted publickey for maintainer from 192.0.2.60 port 41000 ssh2
```

Yêu cầu:

1. Chọn nhóm chính của mỗi dòng, giải thích bằng nguồn phát và nội dung.
2. Viết một giả thuyết cho chuỗi K1–K4 nhưng không coi giả thuyết là kết luận.
3. K5 có chứng minh người đăng nhập gây ra lỗi K1 không?
4. Nếu chỉ đọc K3, bạn biết điều gì và còn thiếu điều gì?
5. Nếu K1 xuất hiện ở cả journal và `kern.log`, có thể đếm ngay thành hai sự kiện độc lập không?

### 7.2. Tự đối chiếu

| Dòng | Nhóm chính | Lý do |
|---|---|---|
| K1 | Kernel | Nguồn kernel báo lỗi ghi I/O |
| K2 | Ứng dụng/dịch vụ lưu trữ | Tiến trình demo-store báo thao tác thất bại |
| K3 | Hệ thống | Trình quản lý dịch vụ báo kết quả vòng đời unit |
| K4 | Ứng dụng | Demo-web ghi thất bại gắn với yêu cầu R42 |
| K5 | Xác thực | SSH ghi nhận xác thực bằng khóa công khai thành công |

Một giả thuyết hợp lý là lỗi ở lớp lưu trữ liên quan đến thất bại của demo-store và ảnh hưởng đến R42. Tuy nhiên, cần thêm dữ liệu về thiết bị, cấu hình và yêu cầu trước khi kết luận nguyên nhân gốc.

K5 đến sau chuỗi lỗi trong bộ dữ kiện này và chỉ mô tả xác thực thành công. Nó không chứng minh người đăng nhập gây lỗi, cũng không chứng minh người ấy đã sửa xong lỗi.

K3 xác nhận unit báo thất bại, chưa giải thích đầy đủ tác nhân. Nếu một bản ghi được lưu vào hai kho, phải đối chiếu thời gian, nguồn và nội dung trước khi coi là hai sự kiện độc lập.

### 7.3. Thực hành chỉ đọc trên máy Ubuntu được phép quản trị

Không tạo tài khoản, thử sai mật khẩu, gửi yêu cầu giả hoặc khởi động lại dịch vụ để sinh log. Dùng những gì đã có:

1. Kiểm kê hệ điều hành, journald, rsyslog và các đường dẫn ở mục 2.
2. Chọn một boot còn được lưu; đọc một đoạn kernel của boot đó.
3. Chọn một dịch vụ có trên máy; đọc một đoạn log liên quan.
4. Nếu được cấp quyền, đọc một đoạn sự kiện xác thực.
5. Chọn một ứng dụng đã có; xác định nó ghi vào journal, tệp riêng hay nơi khác.
6. Ghi nhận ít nhất một bản ghi có thể xếp vào hơn một nhóm.

Dùng mẫu kết quả sau, không cần chép toàn bộ log:

| Nguồn đã đọc | Nhóm | Kho thực tế | Khoảng thời gian/boot | Điều quan sát được | Giới hạn |
|---|---|---|---|---|---|
| Ví dụ: kernel | Kernel | Journal | Boot hiện tại | Một thay đổi trạng thái thiết bị | Chỉ đọc 80 bản ghi cuối |
| ... | ... | ... | ... | ... | ... |

Đạt yêu cầu khi bạn chỉ ra được **vì sao chọn nguồn ấy**, không chỉ đưa ra một danh sách lệnh chạy thành công. Nếu không có dữ liệu, ghi rõ điều kiện truy vấn và các kiểm tra đã làm, không điền kết quả tưởng tượng.

## 8. Bảo vệ dữ liệu khi đọc và chia sẻ log

Log có thể chứa tên tài khoản, IP, URL, tham số truy vấn, đường dẫn nội bộ, token hoặc dữ liệu cá nhân. Trước khi gửi cho người khác:

- Chỉ lấy cửa sổ thời gian và nguồn cần thiết.
- Che bí mật và dữ liệu không cần cho việc chẩn đoán.
- Giữ nhãn thay thế nhất quán để vẫn đối chiếu được các dòng.
- Không đổi ý nghĩa trạng thái, thứ tự hoặc thời gian trong bản trích.
- Nêu rõ phần đã rút gọn, đã che và phạm vi chưa quan sát.
- Chỉ chia sẻ tới người và nơi được phép nhận.

Một báo cáo ngắn nên có: triệu chứng, máy/boot, cửa sổ thời gian và múi giờ, nguồn đã đọc, sự kiện quan sát được, giả thuyết và phần còn thiếu. Không cần công bố toàn bộ nhật ký xác thực để chứng minh bạn đã kiểm tra.

## 9. Ghi nhớ

- Phân loại theo **nguồn và nội dung** trước, chọn kho đọc sau.
- Kernel, hệ thống, xác thực và ứng dụng có thể chồng lấn; một sự kiện có thể có nhiều bản sao.
- Journal là kho có cấu trúc; `syslog`, `kern.log` và `auth.log` không phải những tệp luôn có trên mọi máy Ubuntu.
- Mức nghiêm trọng, facility, transport và tên tệp là những trục khác nhau.
- Log là bằng chứng quan sát có giới hạn. Ghép ngữ cảnh để hình thành giả thuyết, không biến sự trùng thời điểm thành kết luận nhân quả.

