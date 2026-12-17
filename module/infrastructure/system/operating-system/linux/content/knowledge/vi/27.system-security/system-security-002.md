# Kiểm kê tài khoản, dịch vụ, cổng mở và phần mềm không cần thiết

## 1. Mục tiêu và phạm vi

Một máy Linux có thể hoạt động ổn định nhưng vẫn chứa tài khoản không rõ chủ sở hữu, dịch vụ thử nghiệm chạy từ lâu hoặc phần mềm đã hết mục đích sử dụng. Trước khi tăng cường bảo mật, cần biết **máy đang có gì, thành phần đó phục vụ ai và vì sao phải tồn tại**.

Sau bài này, bạn có thể:

- Lập danh sách tài khoản và nhận diện các trường hợp cần rà soát quyền.
- Phân biệt dịch vụ đang chạy với dịch vụ được cấu hình để khởi động.
- Đọc socket TCP/UDP trên chính máy, nối chúng với tiến trình và dịch vụ.
- Đối chiếu phần mềm do APT/dpkg và Snap quản lý với nhu cầu vận hành.
- Viết đề xuất giữ lại, cần xác minh hoặc loại bỏ, kèm bằng chứng và cách kiểm tra sau thay đổi.

Môi trường thực hành là máy trạm hoặc máy chủ Ubuntu dùng systemd, chẳng hạn máy ảo Ubuntu 22.04/24.04 LTS do bạn quản trị. Ghi lại phiên bản thực tế; tên unit, công cụ sẵn có và kết quả có thể khác giữa các bản cài. Không áp nguyên trạng ví dụ này lên container tối giản, WSL không bật systemd hoặc bản phân phối khác.

**Bài học tập trung kiểm kê phòng thủ trên máy của bạn.** Không quét máy khác, không thử mật khẩu và không tự động tắt dịch vụ hay gỡ phần mềm hàng loạt. Cần quyền sudo để đọc một số thông tin, không cần đăng nhập trực tiếp bằng root.

## 2. Kiểm kê không đồng nghĩa với dọn sạch

### 2.1. Bốn tập dữ liệu phải nối với nhau

| Tập dữ liệu | Câu hỏi chính | Ví dụ bằng chứng |
|---|---|---|
| Tài khoản và quyền | Ai hoặc thành phần nào được phép làm gì? | UID, nhóm, sudo, chủ sở hữu nghiệp vụ |
| Tiến trình và dịch vụ | Chức năng nào đang chạy hoặc có thể được kích hoạt? | PID, unit, trạng thái, socket/timer |
| Socket mạng | Chương trình đang nhận lưu lượng ở đâu? | Giao thức, địa chỉ bind, cổng, PID |
| Phần mềm | Mã thực thi đến từ đâu, có còn cần không? | Gói, phiên bản, nguồn quản lý, phụ thuộc |

Một chuỗi bằng chứng thường có dạng:

```text
Nhu cầu vận hành
  -> dịch vụ/unit
     -> tiến trình + danh tính chạy
        -> socket TCP/UDP
     -> gói hoặc cơ chế triển khai
```

Quan hệ này không nhất thiết một-một. Một gói có nhiều unit; một dịch vụ có nhiều tiến trình; một socket có thể do systemd giữ; phần mềm chép vào /opt có thể không thuộc gói dpkg nào.

### 2.2. “Không thấy dùng” chưa phải “không cần”

Không có phiên đăng nhập gần đây không chứng minh tài khoản đã bỏ. Một tài khoản sao lưu có thể chỉ chạy theo lịch. Một dịch vụ inactive có thể chạy định kỳ rồi thoát. Một thư viện không có cổng mạng vẫn có thể là phụ thuộc cần thiết.

Dùng ba nhãn:

- **Giữ lại:** có mục đích, người chịu trách nhiệm và phạm vi quyền phù hợp.
- **Cần xác minh:** thiếu chủ sở hữu, chưa rõ phụ thuộc hoặc bằng chứng chưa đầy đủ.
- **Đề xuất loại bỏ/thu hẹp:** đã xác nhận không cần, biết tác động và có kế hoạch hoàn tác.

Không biến nhãn “cần xác minh” thành lệnh xóa. Điểm kiểm soát quan trọng là quyết định có căn cứ, không phải đạt số tài khoản hay số gói thấp nhất.

## 3. Chuẩn bị một lần kiểm kê có thể đối chiếu

### 3.1. Ghi bối cảnh trước khi lấy dữ liệu

Chạy trong terminal Bash trên chính máy thực hành:

```bash
date -Is
hostnamectl
cat /etc/os-release
uname -r
id
ip -brief address
ip route show
```

Ghi tối thiểu: thời điểm và múi giờ, tên máy hoặc mã tài sản, phiên bản Ubuntu, kernel đang chạy, vai trò máy, người thực hiện và phạm vi được phép xem. Ví dụ vai trò: “máy chủ ứng dụng nội bộ, cần SSH quản trị và dịch vụ web; không phục vụ in ấn”.

Địa chỉ IP chỉ mô tả bối cảnh mạng lúc thu thập. Máy có thể có nhiều giao diện, VPN hoặc địa chỉ IPv6; không mặc định giao diện đầu tiên là giao diện phục vụ ứng dụng.

### 3.2. Lưu bằng chứng vừa đủ, không thu gom bí mật

Có thể tạo thư mục báo cáo riêng với quyền hạn chế:

```bash
umask 077
REPORT="$HOME/linux-inventory-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$REPORT"
printf '%s\n' "$REPORT"
```

Các phần sau mặc định chỉ in ra màn hình. Nếu muốn lưu, thêm chuyển hướng vào tệp trong thư mục báo cáo, chẳng hạn:

```bash
getent passwd | cut -d: -f1,3,4,6,7 > "$REPORT/accounts.txt"
```

Không chép /etc/shadow, khóa SSH riêng, token hoặc toàn bộ biến môi trường vào báo cáo. Log, tham số khởi chạy và nội dung unit có thể chứa dữ liệu nhạy cảm; chỉ lưu phần cần giải thích phát hiện, che thông tin trước khi chia sẻ.

Bản kiểm kê là **ảnh chụp tại một thời điểm**, không phải chứng nhận an toàn. Ghi rõ các phần chưa kiểm tra hoặc công cụ không có sẵn.

## 4. Kiểm kê tài khoản và quyền

### 4.1. Lấy danh tính theo cơ chế hệ thống thực sự sử dụng

```bash
getent passwd | cut -d: -f1,3,4,6,7
getent group sudo
getent passwd | awk -F: '$3 == 0 {print $1 ":" $3 ":" $7}'
```

Dòng đầu giữ lại tên tài khoản, UID, GID chính, thư mục home và shell. Dòng cuối tìm tài khoản có UID 0; không chỉ tìm tên root.

Ưu tiên getent vì nó hỏi cơ chế NSS, có thể gồm nguồn cục bộ và thư mục danh tính. Liệt kê /etc/passwd riêng chỉ bao phủ tài khoản cục bộ. Một số nguồn không hỗ trợ hoặc không bật liệt kê toàn bộ; khi cần, tra cứu tài khoản cụ thể đã biết. Xem [getent(1)](https://manpages.debian.org/bookworm/manpages/getent.1.en.html).

Các dấu hiệu cần hiểu đúng:

| Quan sát | Có thể suy ra | Chưa được kết luận |
|---|---|---|
| UID 0 | Danh tính có đặc quyền root theo UID | Mọi tài khoản root đều có tên root |
| UID thường bắt đầu từ 1000 trên nhiều bản Ubuntu | Gợi ý cách cấp UID mặc định | Mọi UID lớn đều là người dùng, mọi UID nhỏ đều là tài khoản dịch vụ |
| Shell nologin hoặc false | Hạn chế dùng shell đó để đăng nhập tương tác | Tài khoản không thể chạy tiến trình hoặc không còn cần |
| Có thư mục home | Có nơi lưu cấu hình/dữ liệu cho tài khoản | Người dùng vẫn đang làm việc |
| Không thấy trong nhóm sudo | Không có bằng chứng từ nhóm này | Chắc chắn không có quyền sudo qua quy tắc khác |

Ngưỡng UID là quy ước cấp phát có thể tùy chỉnh, không phải ranh giới bảo mật. Tài khoản dịch vụ cần được nối với gói, unit và dữ liệu mà nó sở hữu.

### 4.2. Kiểm tra một tài khoản được chọn

Ví dụ thay alice bằng tên có thật thuộc phạm vi quản trị của bạn:

```bash
getent passwd alice
id alice
sudo -l -U alice
sudo passwd -S alice
sudo chage -l alice
```

- id cho biết nhóm chính và nhóm bổ sung của danh tính được tra cứu. Chỉ đọc danh sách thành viên trong một nhóm có thể bỏ sót người có nhóm đó làm GID chính.
- sudo -l -U cho biết quyền sudo áp dụng theo chính sách trên máy nếu người thực hiện được phép truy vấn. Không đủ quyền truy vấn thì ghi “chưa xác minh”, không ghi “không có quyền”.
- passwd -S cho trạng thái mật khẩu; các ký hiệu thường gặp là P có mật khẩu sử dụng được, L bị khóa, NP không có mật khẩu. L không có nghĩa đã thu hồi mọi đường truy cập, ví dụ xác thực bằng khóa SSH còn phụ thuộc cấu hình. Xem [passwd(1)](https://manpages.debian.org/bookworm/passwd/passwd.1.en.html).
- chage -l chỉ hiển thị thông tin tuổi mật khẩu/tài khoản trong shadow cục bộ, không thay thế chính sách của LDAP/AD hay mọi điều kiện đăng nhập. Không gọi chage thiếu -l trong lượt kiểm kê vì có thể chuyển sang chế độ sửa tương tác. Xem [chage(1)](https://manpages.debian.org/bookworm/passwd/chage.1.en.html).

Đối với tài khoản của chính bạn, có thể dùng id và sudo -l không kèm tên.

Nhóm có quyền quản trị, đọc log nhạy cảm hoặc điều khiển container cần được xem xét theo cấu hình thực tế. Quyền thành viên của một nhóm không chỉ là nhãn chức vụ. Không thử khai thác quyền nhóm để chứng minh rủi ro.

### 4.3. Phân biệt phiên làm việc và nhu cầu sử dụng

```bash
who
loginctl list-sessions
ps -eo pid,ppid,user,comm
```

Nếu máy có lệnh last và nhật ký tương ứng, có thể xem một đoạn lịch sử:

```bash
last -n 10
```

Không thấy dữ liệu có thể do log đã xoay vòng, chưa được ghi hoặc công cụ không có sẵn. Tiến trình chạy bằng tài khoản dịch vụ là bằng chứng sử dụng ở thời điểm quan sát, nhưng không thay cho xác nhận của chủ hệ thống.

Với tài khoản nghi đã nghỉ sử dụng, cần hỏi: còn công việc theo lịch không, có dữ liệu sở hữu cần chuyển giao không, còn khóa/phiên/tích hợp nào không? Bài này chỉ lập phát hiện; không khóa hoặc xóa tài khoản đang kiểm kê.

## 5. Kiểm kê dịch vụ và đường kích hoạt

### 5.1. Xem cả trạng thái chạy lẫn cấu hình khởi động

```bash
systemctl list-units --type=service --all --no-pager
systemctl list-unit-files --type=service --no-pager
systemctl --failed --type=service --no-pager
```

list-units phản ánh các unit systemd đang giữ trong bộ nhớ; --all thêm unit inactive trong tập đó, không biến nó thành danh mục mọi unit đã cài. list-unit-files bổ sung góc nhìn các tệp unit và trạng thái enablement. Hai kết quả cần đối chiếu, không thay thế nhau. Xem [systemctl](https://www.freedesktop.org/software/systemd/man/255/systemctl.html).

Phân biệt hai trục:

| Trục | Giá trị điển hình | Cách dùng khi kiểm kê |
|---|---|---|
| Trạng thái hiện tại | active, inactive, failed | Chức năng đang ở trạng thái nào tại thời điểm lấy mẫu? |
| Trạng thái unit file | enabled, disabled, static, masked | Unit được nối vào cơ chế kích hoạt như thế nào? |

enabled không bảo đảm dịch vụ đang chạy; disabled không ngăn mọi cách khởi động. static không đồng nghĩa vô dụng: unit có thể được thành phần khác gọi. Với dịch vụ oneshot, active (exited) có thể là trạng thái bình thường sau khi hoàn thành công việc.

### 5.2. Không bỏ sót socket, timer và dịch vụ người dùng

```bash
systemctl list-sockets --all --no-pager
systemctl list-timers --all --no-pager
systemctl --user list-units --type=service --all --no-pager
systemctl --user list-unit-files --type=service --no-pager
```

Socket có thể nhận kết nối rồi kích hoạt service. Timer có thể kích hoạt tác vụ mà lúc kiểm kê không có tiến trình thường trú. Hai danh sách đầu bổ sung bằng chứng về cách công việc được gọi, theo mô tả trong [systemctl: list-sockets và list-timers](https://www.freedesktop.org/software/systemd/man/255/systemctl.html#list-sockets%20%5BPATTERN%E2%80%A6%5D).

Lệnh --user chỉ hỏi trình quản lý của người dùng hiện tại. Không dùng sudo systemctl --user rồi mặc định đã xem mọi tài khoản. Nếu môi trường không có user bus, ghi giới hạn đó. Các tài khoản khác, cron, phần mềm phiên desktop và công cụ điều phối container cần phạm vi kiểm kê riêng nếu máy sử dụng chúng.

**Ví dụ:** khi SSH do socket kích hoạt, ssh.service inactive chưa đủ để kết luận máy không nhận SSH. Cần đối chiếu socket và ss trên máy thực tế. Không giả định mọi phiên bản/cấu hình Ubuntu đều dùng một cách kích hoạt SSH giống nhau.

### 5.3. Đi sâu vào một dịch vụ đã tìm thấy

Ví dụ với ssh.service nếu unit này có trên máy:

```bash
systemctl status ssh.service --no-pager --full
systemctl show ssh.service \
  -p FragmentPath -p ExecStart -p User -p MainPID \
  -p ActiveState -p SubState -p UnitFileState
systemctl cat ssh.service
systemctl list-dependencies --reverse ssh.service --no-pager
sudo journalctl -u ssh.service -n 30 --no-pager
```

Cần ghi: unit chính, drop-in nếu có, chương trình chạy, danh tính, PID, tác nhân kích hoạt và chức năng nghiệp vụ. Đầu ra unit/log có thể chứa bí mật; đọc có chọn lọc, không đăng nguyên bản lên kênh công khai.

Danh sách phụ thuộc systemd không thể chứng minh không có ứng dụng bên ngoài phụ thuộc dịch vụ. Ví dụ dịch vụ giám sát có thể được máy khác sử dụng nhưng không xuất hiện dưới dạng reverse dependency trên máy này.

Nếu cột User rỗng ở unit hệ thống, không tự ghi “chạy không đặc quyền”. Đối chiếu tiến trình thực tế và cấu hình liên quan. Một dịch vụ có thể khởi chạy với quyền cao rồi tạo worker ít quyền hơn.

## 6. Kiểm kê cổng và socket mạng trên chính máy

### 6.1. Thu thập bằng ss

```bash
sudo ss -lntup
sudo ss -4 -lntup
sudo ss -6 -lntup
```

Ý nghĩa các tùy chọn:

| Tùy chọn | Mục đích |
|---|---|
| -l | Chỉ hiển thị socket thuộc tập lắng nghe |
| -n | Giữ địa chỉ/cổng dạng số, không đổi thành tên dịch vụ |
| -t, -u | Chọn TCP và UDP |
| -p | Hiển thị tiến trình sử dụng socket nếu quyền cho phép |
| -4, -6 | Tách IPv4 và IPv6 |

Đây là truy vấn trạng thái cục bộ, không phải quét mạng. TCP thường có LISTEN; UDP thường thấy UNCONN vì không có trạng thái nghe/bắt tay giống TCP. Không đòi mọi dòng UDP phải ghi LISTEN mới tính vào kiểm kê. Tham khảo [ss(8)](https://manpages.debian.org/bookworm/iproute2/ss.8.en.html).

Đầu ra có thể gồm các cột Netid, State, Recv-Q, Send-Q, Local Address:Port, Peer Address:Port và Process. Hãy đọc địa chỉ ở cột **Local**, không nhầm địa chỉ đối tác thành địa chỉ bind.

### 6.2. Đọc phạm vi bind, không phán đoán chỉ từ số cổng

Ví dụ minh họa, không phải đầu ra bắt buộc của Ubuntu:

```text
Netid State   Local Address:Port     Process
tcp   LISTEN  127.0.0.1:5432          postgres
tcp   LISTEN  0.0.0.0:22             sshd
tcp   LISTEN  [::]:443               nginx
udp   UNCONN  127.0.0.53:53          systemd-resolve
```

| Địa chỉ bind | Diễn giải tại máy |
|---|---|
| 127.0.0.1 hoặc địa chỉ thuộc 127.0.0.0/8 | Loopback IPv4 |
| ::1 | Loopback IPv6 |
| Một địa chỉ cụ thể của máy | Gắn với địa chỉ đó, không tự suy ra toàn bộ giao diện |
| 0.0.0.0 | Wildcard IPv4 |
| [::] hoặc :: | Wildcard IPv6; khả năng nhận IPv4 còn phụ thuộc tùy chọn socket/cấu hình |

Tên chương trình trong ví dụ chỉ là minh họa. Số 5432 gợi ý PostgreSQL nhưng không chứng minh tiến trình thật sự là PostgreSQL. Cổng tùy chỉnh cũng không tự làm một dịch vụ an toàn hơn.

Loopback giảm khả năng nhận kết nối trực tiếp từ ngoài máy trong cách triển khai thông thường, nhưng ứng dụng khác, proxy hoặc đường chuyển tiếp có thể đưa lưu lượng đến nó. Wildcard không đồng nghĩa “chắc chắn mở ra Internet”.

### 6.3. Ba câu hỏi khác nhau

1. **Có socket cục bộ không?** Dùng ss.
2. **Lưu lượng có bị chặn tại máy không?** Xem tường lửa được máy sử dụng.
3. **Một nguồn cụ thể có đi đến dịch vụ được không?** Còn phụ thuộc định tuyến, VPN, NAT, tường lửa hạ tầng và đường đi thực tế.

Nếu máy dùng UFW:

```bash
sudo ufw status verbose
```

Nếu quản trị bằng nftables và công cụ sẵn có:

```bash
sudo nft list ruleset
```

Đây là các lệnh đọc. Không bật, tắt hay xóa luật trong lúc lập kiểm kê. UFW inactive không có nghĩa chắc chắn không còn quy tắc lọc khác. UFW là giao diện quản lý tường lửa trên Ubuntu, không đại diện toàn bộ đường đi mạng. Xem [Ubuntu Server: Firewall](https://ubuntu.com/server/docs/security-firewall/).

Trong báo cáo, viết “bind wildcard, chưa xác minh khả năng tiếp cận từ mạng ngoài” nếu mới có ss. Không viết “Internet truy cập được” khi chưa có bằng chứng.

### 6.4. Nối socket với tiến trình, unit và gói

Giả sử ss trên máy của bạn báo PID 1234. Dùng **PID thực tế vừa quan sát**, không sao chép số minh họa:

```bash
ps -p 1234 -o pid,ppid,user,comm
systemctl status 1234 --no-pager
sudo readlink -f /proc/1234/exe
```

Nếu tiến trình đã thoát, thu thập lại ss; PID có thể được tái sử dụng. systemctl status PID có thể giúp tìm unit chứa tiến trình, nhưng không bảo đảm đó là một service độc lập như bạn dự đoán.

Với đường dẫn executable vừa đọc, tra gói bằng cách thay đường dẫn ví dụ dưới đây:

```bash
dpkg-query -S /duong/dan/executable-thuc-te
```

Không tìm thấy có thể do khác đường dẫn qua symlink/merged-/usr, chương trình thuộc Snap/container, phần mềm cài riêng hoặc tệp không được dpkg quản lý. Không tìm thấy **không tự chứng minh mã độc**. Ngược lại, tìm thấy chủ sở hữu gói không chứng minh tệp chưa bị sửa.

Một số cổng công bố bởi container hoặc quy tắc NAT không nhất thiết hiện ra như tiến trình lắng nghe thông thường trong namespace mạng của host. Nếu máy chạy container, ghi phạm vi thiếu và đối chiếu cấu hình công bố cổng bằng công cụ quản lý đã được cho phép; không kết luận “không có dịch vụ” chỉ từ một lần ss trên host.

## 7. Kiểm kê phần mềm APT/dpkg và Snap

### 7.1. Danh sách gói, trạng thái và phiên bản

```bash
dpkg-query -W -f='${db:Status-Abbrev}\t${binary:Package}\t${Version}\n'
apt-mark showmanual
apt-mark showauto
apt-mark showhold
```

Với dpkg-query, chú ý trạng thái chứ không chỉ tên. ii thường biểu thị gói được chọn cài và đã cài; rc là gói đã gỡ nhưng còn cấu hình. Không tính mọi dòng trong cơ sở dữ liệu dpkg thành phần mềm đang cài. -S ở phần trước tra tệp theo cơ sở dữ liệu gói, không phải kiểm tra toàn vẹn. Xem [dpkg-query(1)](https://manpages.debian.org/bookworm/dpkg/dpkg-query.1.en.html).

Cờ manual/auto phản ánh cách APT quản lý nhu cầu phụ thuộc, không chứng minh người dùng trực tiếp sử dụng gói. showhold giúp thấy các gói bị giữ lại, cần xác minh lý do và trách nhiệm theo dõi cập nhật. Không tự bỏ hold trong bài kiểm kê. Xem [apt-mark(8)](https://manpages.debian.org/bookworm/apt/apt-mark.8.en.html).

Xem sâu một ứng viên, chẳng hạn nginx nếu có:

```bash
apt-cache policy nginx
apt-cache show nginx
apt-cache rdepends --installed nginx
dpkg-query -L nginx
```

Thông tin kho dựa vào metadata APT hiện có; ghi thời điểm nếu metadata cũ. Không cần chạy apt update chỉ để lấy danh sách gói đã cài. Reverse dependencies hỗ trợ đọc quan hệ gói, không bao phủ việc script tự viết hay ứng dụng cài ngoài dùng một thư viện.

Gói nhỏ hoặc Priority optional không đồng nghĩa có thể gỡ. Kernel, bootloader, metapackage hệ thống, mạng, DNS, logging và cập nhật cần được xem trong vai trò vận hành, không lọc xóa theo tên hay kích thước.

### 7.2. Phần mềm do Snap quản lý

Nếu máy có Snap:

```bash
snap list
snap list --all
snap services
```

snap list giúp ghi tên, phiên bản và revision. --all có thể cho thấy revision cũ với ghi chú disabled; đó không tự đồng nghĩa có thêm một dịch vụ hoạt động song song. Đối chiếu [Snap: Get started](https://snapcraft.io/docs/tutorials/get-started/).

snap services phân biệt Startup và Current của các dịch vụ do snap cung cấp, bổ sung góc nhìn mà danh sách gói APT không có. Ứng dụng không có daemon không nhất thiết xuất hiện ở đây. Tham khảo [Snap: Control services](https://snapcraft.io/docs/how-to-guides/manage-snaps/control-services/).

Với một snap cụ thể đã cài, thay TEN_SNAP bằng tên thật:

```bash
snap info TEN_SNAP
snap connections TEN_SNAP
```

Danh sách connections giúp xem các interface được kết nối. Đó là một phần ngữ cảnh quyền truy cập, không phải chứng nhận ứng dụng vô hại. Không ngắt interface trong giai đoạn thu thập. Xem [Snap: Connect interfaces](https://snapcraft.io/docs/how-to-guides/manage-snaps/connect-interfaces/).

### 7.3. Không bỏ quên nguồn triển khai ngoài hai hệ quản lý gói

Bổ sung vào bảng kiểm kê nếu máy có:

- Chương trình riêng trong /opt hoặc /usr/local.
- Ứng dụng AppImage/Flatpak trên máy trạm.
- Môi trường Python, Node.js hoặc công cụ ngôn ngữ được triển khai cho ứng dụng.
- Container, image và dịch vụ do công cụ điều phối quản lý.
- Agent sao lưu, giám sát hoặc công cụ quản trị do tổ chức triển khai.

Chỉ đọc vị trí triển khai đã biết hoặc đường dẫn từ unit/tiến trình. Không quét toàn bộ ổ đĩa, thư mục cá nhân hay môi trường bí mật để “tìm mọi thứ”. Nếu không có quyền hoặc không có danh mục triển khai, ghi rõ giới hạn và người có thể xác minh.

## 8. Từ phát hiện đến đề xuất giảm bề mặt tấn công

### 8.1. Tiêu chí đánh giá theo từng đối tượng

| Đối tượng | Dấu hiệu cần xem xét | Bằng chứng còn cần trước khi thay đổi |
|---|---|---|
| Tài khoản | Không rõ người sở hữu, quyền rộng, không có mục đích hiện tại | Lịch công việc, quyền hiệu lực, dữ liệu và cơ chế xác thực |
| Dịch vụ | Không khớp vai trò máy, cấu hình cũ | Người dùng dịch vụ, phụ thuộc, đường kích hoạt |
| Socket | Bind rộng hơn nhu cầu hoặc chưa rõ tiến trình | Địa chỉ cần thiết, luật lọc, kiến trúc ứng dụng |
| Gói/Snap | Ứng dụng thử nghiệm, bản triển khai bị bỏ quên | Mục đích, phụ thuộc, nguồn cập nhật, dữ liệu cần giữ |

Ưu tiên xác minh các trường hợp vừa có phạm vi tiếp cận rộng, vừa có quyền mạnh, lại không rõ người chịu trách nhiệm. Đó là cách xếp thứ tự công việc, không phải kết luận đã có sự cố.

Ubuntu khuyến cáo thận trọng khi tối giản bộ gói mặc định vì có thể mất chức năng ngoài dự kiến. Không dùng Priority làm tiêu chí gỡ duy nhất. Xem [Ubuntu Security: Unnecessary packages](https://documentation.ubuntu.com/security/common-mistakes/unnecessary-packages/).

### 8.2. Mô phỏng thay vì gỡ ngay

Chỉ với gói ứng viên đã xác định, thay TEN_GOI bằng đúng tên:

```bash
sudo apt-get --simulate remove TEN_GOI
sudo apt-get --simulate autoremove
```

--simulate không thực hiện giao dịch gỡ; đọc toàn bộ danh sách thay đổi được dự kiến. Mô phỏng vẫn không chứng minh ứng dụng nghiệp vụ sẽ hoạt động sau gỡ. Không bỏ tùy chọn này, không thêm -y và không biến danh sách đề xuất thành script thực thi. Xem [apt-get(8)](https://manpages.debian.org/bookworm/apt/apt-get.8.en.html).

Các khái niệm cần phân biệt:

- remove: gỡ gói, thường giữ cấu hình do hệ quản lý gói quản lý.
- purge: còn xử lý loại bỏ cấu hình gói, cần cân nhắc khả năng mất cấu hình.
- autoremove: xử lý các phụ thuộc tự động không còn được APT xem là cần; không phải bộ phát hiện mọi phần mềm “vô dụng”.
- Phần mềm ứng dụng có thể tạo dữ liệu ngoài cơ chế quản lý tệp gói. Không suy ra remove/purge là chính sách sao lưu hay xóa dữ liệu đầy đủ.

Không gỡ thư viện, kernel, bootloader hay metapackage chỉ vì có trong đầu ra mô phỏng. Nếu tác động chưa rõ, dừng ở đề xuất và kiểm tra trong máy thử có thể phục hồi.

### 8.3. Cửa kiểm soát trước thay đổi thật

Một đề xuất sẵn sàng để duyệt cần đủ:

1. Đối tượng chính xác: tài khoản, unit, socket, gói hoặc snap.
2. Lý do và người xác nhận nhu cầu.
3. Phạm vi ảnh hưởng, gồm đường quản trị từ xa.
4. Bản sao cấu hình/dữ liệu cần thiết và cách phục hồi đã biết.
5. Thời gian thực hiện phù hợp.
6. Kiểm tra sau thay đổi: ứng dụng chính, đăng nhập quản trị, log, dịch vụ và socket.
7. Người thực hiện, người duyệt và điều kiện hoàn tác.

Nếu đang quản trị qua SSH, không dừng đường truy cập duy nhất hoặc sửa mạng/tường lửa trong bài thực hành này. Không tùy tiện vô hiệu hóa cập nhật bảo mật, ghi log, đồng bộ thời gian hay cơ chế bảo vệ để làm bảng dịch vụ “gọn hơn”.

## 9. Bài thực hành: lập bản kiểm kê mà chưa sửa hệ thống

### 9.1. Đề bài

Dùng máy ảo Ubuntu của bạn. Không cài thêm dịch vụ chỉ để làm xuất hiện kết quả. Nếu máy không có Snap, ghi “không áp dụng”.

Trước khi chạy lệnh, tự ghi vai trò máy và các chức năng cần giữ. Sau đó:

1. Thu thập bối cảnh bằng các lệnh ở phần 3.
2. Liệt kê tài khoản; tìm UID 0 và chọn một tài khoản để kiểm tra nhóm/quyền/trạng thái.
3. Thu thập cả list-units và list-unit-files; xem socket/timer.
4. Liệt kê TCP/UDP IPv4 và IPv6 bằng ss.
5. Với một socket đang có, nối PID với tiến trình, unit nếu có và cơ chế triển khai.
6. Lấy danh sách gói và trạng thái quản lý APT; bổ sung Snap nếu có.
7. Lập tối thiểu một mục tài khoản, một mục dịch vụ và một mục phần mềm. Nếu không có socket mạng trong phạm vi quan sát, mô tả rõ thay vì bịa một dòng.
8. Đề xuất một mục cần xác minh hoặc thu hẹp, nhưng không áp dụng thay đổi.

Kết quả nộp gồm: bối cảnh, bảng kiểm kê, giới hạn thu thập, bằng chứng chọn lọc và một đề xuất có điều kiện.

### 9.2. Mẫu bảng ghi nhận

| ID | Loại/đối tượng | Bằng chứng hiện tại | Mục đích/chủ sở hữu | Quyết định | Việc cần làm tiếp |
|---|---|---|---|---|---|
| A01 | Tài khoản | UID, nhóm, trạng thái mật khẩu | Ai/chức năng nào? | Giữ/Xác minh/Đề xuất | Nguồn xác nhận |
| S01 | Dịch vụ | Unit, runtime, enablement, trigger | Chức năng nào? | ... | Kiểm tra phụ thuộc |
| N01 | Socket | TCP/UDP, IP, cổng, PID | Dịch vụ liên quan | ... | Xác minh phạm vi cần bind |
| P01 | Gói/Snap | Tên, phiên bản, cơ chế cài | Nhu cầu nào? | ... | Mô phỏng và kế hoạch phục hồi |

Ghi timestamp ở báo cáo chung hoặc ở từng lần lấy bằng chứng. PID và trạng thái có thể thay đổi ngay trong quá trình kiểm kê.

### 9.3. Tình huống tự phân tích

Dữ kiện giả định của một máy chủ ứng dụng nội bộ, không phải yêu cầu sửa máy thực hành:

- root là tài khoản UID 0 duy nhất; trạng thái mật khẩu L.
- backup có shell nologin và một timer sao lưu đã được người vận hành xác nhận.
- SSH bind 0.0.0.0:22; quản trị viên chỉ cần truy cập qua VPN. Chưa có dữ liệu tường lửa.
- Một ứng dụng demo có unit enabled nhưng inactive, không rõ chủ sở hữu; chưa kiểm tra socket/timer liên quan.
- Một gói thư viện được đánh dấu auto; chưa có kết quả mô phỏng gỡ.

Hãy trả lời trước khi đọc phần tự đối chiếu:

1. Có nên kết luận root không còn đường sử dụng đặc quyền không?
2. backup có phải tài khoản thừa không?
3. Đã đủ bằng chứng nói SSH mở trên Internet chưa?
4. Có thể bỏ qua ứng dụng demo vì inactive không?
5. Có nên gỡ thư viện chỉ vì auto không?

### 9.4. Tự đối chiếu

1. **Chưa đủ.** L nói về mật khẩu; quản trị qua sudo và các cơ chế khác cần xem theo cấu hình.
2. **Không.** Timer và mục đích sao lưu là bằng chứng cần giữ tài khoản; tiếp tục rà quyền tối thiểu.
3. **Chưa.** Chỉ biết bind wildcard IPv4. Cần xác minh luật lọc và kiến trúc VPN/định tuyến trước khi kết luận phạm vi tiếp cận.
4. **Không.** Cần xác minh nhu cầu, đường kích hoạt và tác động; inactive không đồng nghĩa không thể chạy.
5. **Không.** Cờ auto không đủ; cần đọc phụ thuộc, mô phỏng và xác minh ứng dụng dùng ngoài hệ gói.

Một phát hiện tốt có thể viết: “Ứng dụng demo chưa rõ chủ sở hữu, unit enabled nhưng inactive tại thời điểm kiểm kê. Đề nghị xác minh nhu cầu và các trigger trước khi đề xuất vô hiệu hóa hoặc gỡ gói”. Nó phân biệt rõ **điều đã thấy**, **điều chưa biết** và **hành động tiếp theo**.

## 10. Tiêu chí hoàn thành và duy trì

Bản kiểm kê đạt yêu cầu khi:

- Có phạm vi, thời điểm, vai trò máy và người chịu trách nhiệm.
- Bao phủ tài khoản, dịch vụ, socket và cơ chế cài phần mềm thực tế.
- Không đánh đồng UID với vai trò, khóa mật khẩu với thu hồi truy cập, enabled với running hay listening với Internet-reachable.
- Nối được ít nhất một chuỗi bằng chứng từ chức năng đến tiến trình/socket và gói hoặc nguồn triển khai.
- Các mục chưa rõ được ghi “cần xác minh”, không bị tự động loại bỏ.
- Mọi đề xuất thay đổi có điều kiện kiểm tra, tác động và cách hoàn tác.
- Không đưa bí mật vào báo cáo.

Lưu bản nền sau khi đã xác nhận, rồi so sánh khi thêm người dùng, cài ứng dụng, đổi vai trò máy hoặc nâng cấp Ubuntu LTS. So sánh cả mục đích và quyền, không chỉ số lượng dòng. Một dịch vụ mới có thể hoàn toàn hợp lệ; một tài khoản cũ được cấp thêm quyền rộng mới là thay đổi đáng chú ý.

**Nguyên tắc chốt:** kiểm kê để hiểu và chứng minh nhu cầu; chỉ giảm thành phần khi đã biết mình đang bỏ điều gì và sẽ kiểm tra kết quả ra sao.

