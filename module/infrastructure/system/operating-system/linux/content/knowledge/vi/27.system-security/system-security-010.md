# Theo dõi sự kiện bảo mật và giới thiệu auditd

Trong quản trị Linux, biết cấu hình hiện tại chưa đủ: khi quyền truy cập hoặc một tệp quan trọng thay đổi, người quản trị còn cần biết hành động nào đã xảy ra và trong ngữ cảnh nào. Bài học thuộc phần **Bảo mật hệ thống**, dùng Ubuntu làm môi trường thực hành cho việc quan sát, truy vấn và chẩn đoán sự kiện trên máy trạm hoặc máy chủ.

> Chỉ thực hành trên máy do bạn sở hữu hoặc được phép quản trị. Dùng máy ảo Ubuntu 24.04 LTS 64-bit, tài khoản có `sudo` và snapshot trước khi thay đổi. Các lệnh dưới đây là hướng dẫn để người học chạy, không phải kết quả kiểm thử sẵn trên một máy cụ thể. Không thực hành trên máy đang có sự cố cần bảo toàn chứng cứ.

## 1. Mục tiêu và câu hỏi điều tra

Sau bài học, bạn có thể:

- Chọn nguồn log phù hợp với câu hỏi đang cần trả lời.
- Giải thích vai trò của kernel audit, `auditd`, `auditctl`, `ausearch` và `aureport`.
- Thêm một rule giới hạn trong thư mục lab, tạo sự kiện vô hại và tìm lại sự kiện.
- Phân biệt tài khoản đăng nhập ban đầu với danh tính của tiến trình khi dùng `sudo`.
- Kiểm tra việc thu thập có đáng tin cậy hay đang thiếu dữ liệu.

Giả sử một tệp cấu hình vừa đổi quyền. Hãy tách vấn đề thành những câu hỏi nhỏ:

| Câu hỏi | Thông tin cần đối chiếu |
|---|---|
| Thay đổi diễn ra ở máy nào, lúc nào? | Tên máy, timestamp, múi giờ, phiên khởi động |
| Tác động lên đối tượng nào? | Đường dẫn, inode nếu có, loại thao tác |
| Tiến trình nào thực hiện? | PID, chương trình thực thi, syscall |
| Liên quan tới phiên đăng nhập nào? | Login UID và session |
| Hành động thành công không? | Trường kết quả và ngữ cảnh ứng dụng |
| Có được phép không? | Phiếu thay đổi, lịch bảo trì, xác nhận của người phụ trách |

Một sự kiện chỉ cho thấy hoạt động đã được ghi nhận. Để kết luận vi phạm, phải đối chiếu với chính sách và bối cảnh vận hành. Audit hỗ trợ phát hiện, điều tra; kiểm soát truy cập vẫn cần những cơ chế như quyền tệp và AppArmor. [Red Hat: Linux Audit](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/security_hardening/auditing-the-system_security-hardening)

## 2. Bắt đầu từ nguồn log đúng

### Journal: quan sát dịch vụ và hệ thống

`journalctl` đọc journal do systemd thu thập. Ví dụ:

```bash
# Thông báo của auditd trong lần boot hiện tại
sudo journalctl -u auditd.service -b --no-pager

# Log SSH nếu máy có OpenSSH server và unit ssh.service
sudo journalctl -u ssh.service --since '1 hour ago' --no-pager

# Thông báo kernel trong lần boot hiện tại
sudo journalctl -k -b --no-pager
```

`-u` lọc unit, `-b` giới hạn lần boot, `--since` chọn thời gian bắt đầu, `-k` chọn thông báo kernel. Không chỉ lọc mức `warning` trở lên khi điều tra: những hoạt động thành công cần đối chiếu có thể nằm ở mức khác. [systemd: journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html)

### Audit log: truy vết sự kiện có cấu trúc

Kernel có phân hệ audit; `auditd` nhận và ghi bản ghi xuống đĩa. Bộ công cụ phân tích gồm `ausearch` và `aureport`; rule được quản lý bằng `auditctl` hoặc tổng hợp qua `augenrules`. [Linux Audit: auditd(8)](https://raw.githubusercontent.com/linux-audit/audit-userspace/master/docs/auditd.8)

```text
Hoạt động trên máy
       |
       v
Kernel audit + sự kiện do chương trình gửi
       |
       v
     auditd ---> audit log ---> ausearch / aureport
       ^
       |
Rule đang hoạt động trong kernel <--- auditctl / augenrules
```

`journalctl -u auditd` chủ yếu giúp chẩn đoán **dịch vụ auditd**, không thay thế việc truy vấn toàn bộ audit log. Sự tồn tại của `/var/log/auth.log` còn tùy cấu hình ghi log của máy; đừng xem việc thiếu một tên tệp quen thuộc là bằng chứng không có đăng nhập. Hãy xác minh nguồn thu thập thực tế trước khi kết luận.

## 3. Cài đặt và kiểm tra ba lớp

Trên VM lab:

```bash
sudo apt update
sudo apt install auditd
sudo systemctl status auditd.service --no-pager
sudo auditctl -s
sudo auditctl -l
```

Gói Ubuntu khởi động dịch vụ sau khi cài. Ngay cả khi danh sách rule rỗng, vẫn có thể xuất hiện sự kiện đăng nhập, PAM hoặc thay đổi tài khoản. Vì vậy, **không có rule tùy chỉnh** không đồng nghĩa **không có sự kiện audit**. [Ubuntu: cài đặt auditd](https://ubuntu.com/server/docs/how-to/security/auditd/)

Đọc kết quả theo ba lớp độc lập:

| Lớp kiểm tra | Điều cần tìm |
|---|---|
| Dịch vụ | `systemctl status` cho biết daemon có hoạt động và có lỗi khởi động không |
| Kernel | `auditctl -s` cho biết trạng thái audit và hàng đợi |
| Chính sách | `auditctl -l` liệt kê rule thực sự đã nạp |

Trong `auditctl -s`, chú ý:

- `enabled`: `1` là bật; `2` là bật và khóa cấu hình; `0` là không bật.
- `pid`: PID của daemon; `0` cho biết daemon không chạy.
- `lost`: số bản ghi bị mất do hàng đợi kernel tràn.
- `backlog`: số bản ghi còn chờ daemon đọc; khác `backlog_limit`, là giới hạn hàng đợi.

Nếu `enabled=2`, không tìm cách vượt khóa: chuyển yêu cầu thay đổi cho quản trị viên. Chế độ này chỉ cho sửa cấu hình sau reboot theo quy trình được phê duyệt. [Linux Audit: trạng thái auditctl](https://raw.githubusercontent.com/linux-audit/audit-userspace/master/docs/auditctl.8)

## 4. Lab: theo dõi một thư mục riêng

### 4.1. Chuẩn bị đối tượng trước khi nạp rule

Lab sử dụng `/var/lib/linux-audit-lab`, không sửa tệp tài khoản hay cấu hình SSH. Nếu đường dẫn hoặc key `linux_audit_lab` đã thuộc bài thực hành khác, dừng lại để tránh chồng chính sách.

```bash
uname -m
getconf LONG_BIT
id
sudo install -d -o root -g root -m 0750 /var/lib/linux-audit-lab
printf 'mode=initial\n' | sudo tee /var/lib/linux-audit-lab/config.txt >/dev/null
sudo chmod 0600 /var/lib/linux-audit-lab/config.txt
```

Nhánh thực hành này giả định userland 64-bit với công cụ native. Nếu `getconf LONG_BIT` không trả về `64`, không chép nguyên rule `b64` bên dưới.

### 4.2. Thêm rule tạm thời

```bash
sudo auditctl -a always,exit -F arch=b64 -F dir=/var/lib/linux-audit-lab/ -F perm=wa -k linux_audit_lab
sudo auditctl -l
```

Ý nghĩa các thành phần:

| Thành phần | Ý nghĩa |
|---|---|
| `always,exit` | Ghi syscall phù hợp khi nó kết thúc; không phải lệnh kết thúc tiến trình |
| `arch=b64` | Chọn ABI syscall 64-bit |
| `dir=...` | Giới hạn cây thư mục cần quan sát |
| `perm=wa` | Nhóm thao tác ghi và thay đổi thuộc tính |
| `-k linux_audit_lab` | Nhãn để tìm sự kiện dễ hơn |

Rule thư mục không tự bao phủ filesystem được mount bên dưới. Trên máy hỗ trợ chương trình 32-bit, `b64` cũng không bao phủ ABI `b32`. Đây là phạm vi lab, không phải chính sách toàn máy. Cú pháp syscall có `arch` được ưu tiên hơn kiểu watch cũ `-w`. [Linux Audit: audit.rules(7)](https://raw.githubusercontent.com/linux-audit/audit-userspace/master/docs/audit.rules.7)

### 4.3. Tạo thay đổi có kiểm soát

```bash
printf 'mode=observed\n' | sudo tee -a /var/lib/linux-audit-lab/config.txt >/dev/null
sudo chmod 0640 /var/lib/linux-audit-lab/config.txt
sleep 2
sudo ausearch -k linux_audit_lab -ts recent -i
```

Bạn đang tạo hai loại hoạt động: mở tệp để ghi và đổi quyền. Đầu ra có thể chứa nhiều sự kiện hơn số lệnh gõ vì mỗi chương trình thực hiện nhiều syscall. Đừng kỳ vọng một số dòng cố định.

Kết quả đạt yêu cầu khi tìm được đối tượng lab, chương trình liên quan và kết quả thao tác. Việc một rule đã xuất hiện trong danh sách chưa đủ chứng minh đường thu thập hoạt động: luôn tạo sự kiện thử và tìm lại nó.

## 5. Đọc một sự kiện, không chỉ một dòng

Một event có thể chứa nhiều record chung `msg=audit(timestamp:serial)`. `ausearch` gom chúng theo sự kiện. Vì vậy, dùng `grep` lấy riêng dòng chứa tên tệp có thể bỏ mất các bản ghi giải thích ai thực hiện và kết quả ra sao. [Linux Audit: mô hình sự kiện trong ausearch(8)](https://raw.githubusercontent.com/linux-audit/audit-userspace/master/docs/ausearch.8)

Ví dụ **tự tạo để minh họa**, trích lược theo dạng raw trên x86-64; dấu `...` thay cho các trường đã bỏ, không phải log đầy đủ để nhập lại:

```text
type=SYSCALL msg=audit(1797048000.250:742): arch=c000003e syscall=257 success=yes exit=3 ... auid=1000 uid=0 euid=0 ... comm="tee" exe="/usr/bin/tee" key="linux_audit_lab"
type=CWD msg=audit(1797048000.250:742): cwd="/home/learner"
type=PATH msg=audit(1797048000.250:742): item=0 name="/var/lib/linux-audit-lab/config.txt" ... nametype=NORMAL
```

Cách đọc:

| Trường/bản ghi | Điều có thể rút ra |
|---|---|
| `:742` cùng timestamp | Các dòng thuộc cùng một sự kiện trên máy này |
| `SYSCALL` | Thao tác kernel; số syscall phải hiểu theo kiến trúc |
| `success=yes` | Syscall đó thành công, không xác nhận toàn bộ tác vụ ứng dụng thành công |
| `exit=3` | Giá trị trả về của syscall; ở `openat`, đây là file descriptor, không phải mã thoát shell |
| `exe`, `comm` | Đường dẫn chương trình và tên tiến trình |
| `CWD`, `PATH` | Thư mục làm việc và đối tượng liên quan |

Audit mô tả hoạt động và metadata, không lưu một bản diff đầy đủ của nội dung tệp. `PROCTITLE`, nếu có, hỗ trợ đọc dòng lệnh, có thể được mã hóa hex trong log raw. [Red Hat: cấu trúc audit log](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/epub/security_hardening/understanding-audit-log-files_auditing-the-system)

### Vì sao `auid` khác `uid`?

`uid` là real UID của tiến trình, `euid` là effective UID. `auid` là login UID để liên hệ với danh tính đăng nhập ban đầu. Ví dụ trên phù hợp với người có UID `1000` dùng `sudo` chạy `tee` dưới quyền root; đó là suy luận cần đối chiếu phiên đăng nhập, không phải bằng chứng người đó trực tiếp ngồi trước máy.

PAM đặt `loginuid` ở điểm đăng nhập như SSH hoặc console. Không nên cấu hình lại nó tại `sudo`/`su`, vì như vậy mất khả năng nối hoạt động về danh tính ban đầu. [Linux-PAM: pam_loginuid](https://raw.githubusercontent.com/linux-pam/linux-pam/master/modules/pam_loginuid/pam_loginuid.8.xml)

Giá trị `auid=4294967295`, thường được hiển thị thành `unset`, biểu thị login UID chưa được đặt; không được đọc nó như một UID người dùng thông thường. [Linux Audit: giá trị unset](https://raw.githubusercontent.com/linux-audit/audit-userspace/master/docs/audit.rules.7)

## 6. Tìm chi tiết rồi tổng hợp

```bash
# Lọc key trong ngày, giữ dạng raw để đối chiếu số UID
sudo ausearch -k linux_audit_lab -ts today --raw

# Thu hẹp vào tệp lab và diễn giải giá trị
sudo ausearch -f /var/lib/linux-audit-lab/config.txt -ts today -i

# Thay 742 bằng serial thật trong kết quả của bạn
sudo ausearch -a 742 -ts today -i
```

`-ts recent` là khoảng mười phút gần đây; `today` bắt đầu từ đầu ngày. Nhiều điều kiện tìm kiếm thường kết hợp theo AND. `-i` giúp đọc dễ hơn, nhưng khi tên tài khoản đã đổi hoặc phân tích log trên máy khác, cần giữ bản raw và kiểm tra cách phân giải danh tính. [Linux Audit: tùy chọn ausearch](https://raw.githubusercontent.com/linux-audit/audit-userspace/master/docs/ausearch.8)

Để xem bức tranh tổng thể:

```bash
sudo aureport -ts today
sudo aureport -au -ts today -i
sudo aureport -k -ts today -i
```

`-au` tổng hợp xác thực, `-k` tổng hợp theo key. Khi một báo cáo chỉ ra sự kiện đáng chú ý, quay lại `ausearch` bằng serial và khoảng thời gian thích hợp. Báo cáo thống kê hỗ trợ chọn chỗ cần đọc sâu, không thay thế log chi tiết. [Linux Audit: aureport(8)](https://raw.githubusercontent.com/linux-audit/audit-userspace/master/docs/aureport.8)

## 7. Rule tạm thời và rule bền vững

Rule nạp trực tiếp bằng `auditctl` thay đổi cấu hình đang chạy, không tự ghi chính sách khởi động. Nếu muốn giữ qua reboot, dùng nhánh persistent trên **VM lab**, không chép đè chính sách của máy chủ.

Nếu đã làm phần 4, trước hết gỡ đúng rule lab do bạn vừa thêm để tránh nạp trùng:

```bash
sudo auditctl -d always,exit -F arch=b64 -F dir=/var/lib/linux-audit-lab/ -F perm=wa -k linux_audit_lab
```

Lệnh gỡ phải khớp đúng rule đã thêm. Không xóa toàn bộ rule, không dừng thu thập và không xóa audit log để dọn bài thực hành. [Linux Audit: thao tác rule của auditctl](https://raw.githubusercontent.com/linux-audit/audit-userspace/master/docs/auditctl.8)

Dùng `sudoedit /etc/audit/rules.d/70-linux-audit-lab.rules` tạo tệp riêng, do root sở hữu và không cho người khác sửa. Nội dung một dòng, **không** có tiền tố `sudo auditctl`:

```text
-a always,exit -F arch=b64 -F dir=/var/lib/linux-audit-lab/ -F perm=wa -k linux_audit_lab
```

```bash
sudo augenrules --check
sudo augenrules --load
sudo auditctl -l
```

`augenrules` ghép các tệp đuôi `.rules` trong `/etc/audit/rules.d/` theo thứ tự tự nhiên vào `/etc/audit/audit.rules`. `--check` kiểm tra sự thay đổi cần tổng hợp, **không chứng minh toàn bộ rule hợp lệ**; `--load` nạp vào kernel. Không sửa trực tiếp tệp đầu ra được sinh. Lệnh nạp tác động tới bộ chính sách được tổng hợp, không chỉ tệp lab. [Linux Audit: augenrules(8)](https://raw.githubusercontent.com/linux-audit/audit-userspace/master/docs/augenrules.8)

Đọc lỗi nếu nạp thất bại; đừng chỉ dựa vào thông báo tệp không thay đổi. Sau đó tạo lại sự kiện thử. Nếu được phép reboot VM, kiểm tra lại cả danh sách rule và khả năng tìm sự kiện sau reboot. Thư mục được tham chiếu phải vẫn tồn tại.

## 8. Bảo đảm log còn dùng được

Đường dẫn log mặc định là `/var/log/audit/audit.log`, nhưng phải kiểm tra `log_file` trong `/etc/audit/auditd.conf`. Cấu hình daemon và nội dung rule là hai phần khác nhau. [Linux Audit: cấu hình daemon](https://raw.githubusercontent.com/linux-audit/audit-userspace/master/docs/auditd.8)

```bash
sudo auditctl -s
sudo journalctl -u auditd.service --since '1 hour ago' --no-pager
df -h /var/log/audit
sudo du -sh /var/log/audit
timedatectl status
```

Kiểm tra `lost` trước và sau lab. Số tăng lên báo hiệu khoảng quan sát có mất bản ghi; không kết luận rằng việc không tìm thấy sự kiện chứng minh hành động chưa xảy ra. `lost=0` cũng chưa chứng minh rule đúng hoặc bao phủ mọi hoạt động.

Các mục cần đọc trong `auditd.conf`:

| Mục | Mục đích |
|---|---|
| `log_file` | Vị trí ghi log |
| `max_log_file` | Kích thước kích hoạt xử lý, đơn vị MiB |
| `max_log_file_action`, `num_logs` | Hành vi xoay vòng và số tệp giữ khi dùng `rotate` |
| `space_left`, `space_left_action` | Ngưỡng dung lượng thấp và hành động tương ứng |
| `admin_space_left`, `admin_space_left_action` | Ngưỡng khẩn cấp thấp hơn |
| `disk_full_action`, `disk_error_action` | Xử lý khi hết chỗ hoặc lỗi ghi |

Không sao chép cấu hình có thể đưa hệ thống về chế độ hạn chế hoặc ngừng phục vụ nếu chưa đánh giá tác động. Chọn ngưỡng theo tốc độ sinh log và thời gian phản ứng của đội vận hành. [Linux Audit: auditd.conf(5)](https://raw.githubusercontent.com/linux-audit/audit-userspace/master/docs/auditd.conf.5)

Đề xuất vận hành:

1. Đặt người nhận cảnh báo và lịch kiểm tra dung lượng, không chỉ bật ghi rồi bỏ đó.
2. Ghi rõ múi giờ, trạng thái đồng bộ thời gian và khoảng thời gian truy vấn trong biên bản.
3. Giới hạn quyền đọc vì log có thể chứa tên người dùng, đường dẫn và tham số dòng lệnh. Không đưa mật khẩu hoặc token vào lệnh thử.
4. Nếu cần lưu dài hạn, thiết kế kho tập trung có kiểm soát truy cập, truyền bảo mật và thời hạn lưu phù hợp. Thử khả năng tìm lại dữ liệu đã xoay vòng.
5. Khi phát hiện bất thường, bảo toàn log gốc theo quy trình; chia sẻ bản trích đã che dữ liệu nhạy cảm. Không sửa log gốc để làm báo cáo đẹp hơn.

## 9. Chẩn đoán khi kết quả không như mong đợi

| Hiện tượng | Hướng kiểm tra an toàn |
|---|---|
| `Operation not permitted` | Kiểm tra quyền, VM hay container, và trạng thái khóa; không tự nâng đặc quyền container |
| Không nạp được rule | Xem lỗi cú pháp, đường dẫn tồn tại và ABI được hỗ trợ |
| Rule có nhưng tìm không thấy | Xác nhận thao tác thực sự thuộc `wa`, đúng thư mục, thời gian và key; đợi ngắn rồi truy vấn lại |
| Chỉ thiếu hoạt động của một chương trình | Xem ABI và ranh giới mount; nhờ người quản trị rà soát chính sách hiện hữu |
| `lost` tăng hoặc backlog duy trì cao | Kiểm tra tải và I/O, báo đội vận hành; đo lại sau thay đổi có kiểm soát |
| Log lớn nhanh | Bắt đầu từ báo cáo theo key, thu hẹp phạm vi theo dõi sau phê duyệt; không xóa log để giải quyết gốc vấn đề |

Cách thử nên theo vòng nhỏ: **một câu hỏi → một phạm vi → một sự kiện thử → đọc đủ event → đối chiếu**. Tránh bắt đầu bằng rule bao trùm mọi syscall hoặc toàn bộ filesystem.

## 10. Bài tập tự kiểm tra

### Đề bài

Trên VM được phép thực hành, dùng đúng thư mục và key của lab:

1. Ghi lại trạng thái daemon, `enabled`, `lost`, `backlog` trước khi thử.
2. Thêm rule tạm thời, chạy thao tác ghi và `chmod` ở phần 4.
3. Chọn một event thật, ghi serial, đối tượng, chương trình, `auid`, `uid`/`euid` nếu có và kết quả.
4. Chạy lệnh chỉ đọc `sudo cat /var/lib/linux-audit-lab/config.txt`. Dự đoán rule `wa` có bắt một lần đọc thuần túy không, rồi kiểm tra kết quả.
5. Viết nhận xét ba câu: điều đã quan sát được, điều chưa thể kết luận, bằng chứng cần đối chiếu thêm.

Không đưa log nguyên bản chứa dữ liệu cá nhân vào bài nộp. Có thể che định danh nhưng phải giữ quan hệ giữa những giá trị cần so sánh.

### Gợi ý tự đối chiếu

- Rule `wa` không yêu cầu audit đọc thuần túy; một sự kiện PAM/`sudo` xuất hiện cùng lúc cũng không chứng minh rule thư mục đã bắt việc đọc.
- Sau `sudo`, một tiến trình có thể chạy dưới root trong khi `auid` vẫn gắn với phiên đăng nhập ban đầu.
- Một syscall thành công không xác nhận thay đổi đã được phê duyệt. Cần đối chiếu mục đích, phiên đăng nhập và phiếu thay đổi.
- Nếu không tìm thấy event, phải xem lại phạm vi, thời gian và tình trạng thu thập trước khi kết luận.

## 11. Ghi nhớ

Audit có ích khi bạn biết **đang muốn chứng minh điều gì**, đã kiểm tra đường thu thập và đọc đủ ngữ cảnh của một event. Với Ubuntu, hãy bắt đầu từ một thư mục lab nhỏ, xác minh bằng sự kiện thật, rồi mới đề xuất rule cho máy chủ. Bộ rule càng rộng không tự động tạo ra bằng chứng tốt hơn.
