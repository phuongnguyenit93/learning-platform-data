# Giảm dò mật khẩu với giới hạn truy cập và công cụ như Fail2ban

## Mục tiêu và phạm vi

Bài học thuộc chương **Bảo mật hệ thống** của module Linux, sử dụng Ubuntu làm môi trường thực hành. Sau bài này, bạn có thể chọn lớp giới hạn phù hợp cho SSH, cấu hình một jail Fail2ban, kiểm tra nguồn nhật ký và xử lý chặn nhầm mà không tự khóa đường quản trị.

Chỉ thực hành trên máy bạn sở hữu hoặc được phép quản trị. Dùng máy ảo có console hoặc snapshot trước khi thay đổi SSH và tường lửa. Bài không yêu cầu tạo hàng loạt lần đăng nhập sai, dùng danh sách mật khẩu hay thử dò mật khẩu vào bất kỳ dịch vụ nào.

## 1. Giảm bề mặt truy cập trước, tự động chặn sau

Một dịch vụ SSH công khai có thể nhận nhiều yêu cầu xác thực không mong muốn. Mục tiêu không chỉ là làm nhật ký bớt ồn, mà còn là bảo vệ tài khoản và giữ đường quản trị hoạt động.

Thứ tự thiết kế nên là:

1. Không công khai dịch vụ nếu chỉ cần truy cập qua mạng quản trị hoặc VPN.
2. Dùng xác thực mạnh, cập nhật hệ thống và thu hồi khóa/tài khoản không còn sử dụng.
3. Giới hạn nguồn truy cập và tài nguyên trước xác thực.
4. Thêm phát hiện từ nhật ký và chặn tạm thời.
5. Theo dõi lỗi, chặn nhầm và khả năng khôi phục.

| Lớp bảo vệ | Quyết định dựa trên | Không thay thế được |
| --- | --- | --- |
| Danh sách nguồn được phép ở firewall | Địa chỉ nguồn, giao thức, cổng | Xác thực người dùng |
| Giới hạn kết nối, chẳng hạn UFW `limit` | Tốc độ mở kết nối | Đếm chính xác mật khẩu sai |
| Giới hạn trong OpenSSH | Thử xác thực/kết nối chưa xác thực | Chính sách chặn IP theo lịch sử |
| Fail2ban | Sự kiện khớp bộ lọc trong nhật ký | Bản vá, khóa SSH, MFA, firewall nền |

Đây là cách phối hợp các lớp, không phải lựa chọn một công cụ duy nhất. Ubuntu mô tả firewall ở lớp mạng và xác thực dịch vụ ở lớp ứng dụng như những ranh giới bảo vệ riêng biệt. Xem [kiến trúc bảo mật Ubuntu](https://ubuntu.com/server/docs/reference/security-architecture/).

## 2. Chuẩn bị để không mất quyền truy cập

Trước mọi thay đổi:

- Có console máy ảo, console của nhà cung cấp hoặc đường quản trị dự phòng đã kiểm tra.
- Giữ phiên quản trị đang hoạt động và chuẩn bị một phiên mới để kiểm tra đăng nhập hợp lệ.
- Ghi lại cổng SSH thực tế, tài khoản quản trị, IP nguồn mà **máy chủ nhìn thấy**, các quy tắc firewall hiện có và đường VPN/NAT liên quan.
- Sao lưu tệp cấu hình sắp sửa, không ghi đè bản sao trước đó.
- Không thay firewall, cơ chế xác thực và Fail2ban cùng lúc. Hoàn thành kiểm tra từng lớp rồi mới chuyển bước.

Lệnh quan sát trên máy chủ Ubuntu:

```bash
sudo ss -lntp
sudo systemctl status ssh.service --no-pager
sudo journalctl -u ssh.service -n 50 --no-pager
sudo ufw status verbose
```

Nếu một lệnh không cung cấp đủ dữ liệu, hãy xác định dịch vụ và hệ thống ghi log thật sự. Không kết luận “không có sự kiện” chỉ vì một truy vấn nhật ký trả về rỗng.

### Gia cố SSH đúng nghĩa

Đăng nhập bằng khóa SSH đã được kiểm tra thường là nền tảng tốt hơn việc chỉ tăng thời gian cấm IP. Nếu chuyển sang chỉ dùng khóa, phải kiểm tra đăng nhập bằng khóa ở một phiên mới trước khi tắt phương thức cũ. `PasswordAuthentication` và `KbdInteractiveAuthentication` là hai cơ chế khác nhau; không tắt keyboard-interactive một cách máy móc nếu nó đang phục vụ MFA.

Ba giới hạn cần phân biệt:

- `MaxAuthTries`: số lần thử xác thực trong **một kết nối**.
- `MaxStartups`: số kết nối **chưa xác thực đồng thời**, không phải số mật khẩu sai của một IP.
- `LoginGraceTime`: thời gian cho phép hoàn tất đăng nhập.

Giảm các giới hạn quá mạnh có thể ảnh hưởng tự động hóa hoặc máy khách có nhiều khóa. `MaxSessions` không phải giới hạn tốc độ dò mật khẩu. Ý nghĩa các tùy chọn được định nghĩa trong [tài liệu OpenSSH về sshd_config](https://man.openbsd.org/sshd_config); phiên bản trên máy phải được đối chiếu bằng `man sshd_config`.

Sau khi chỉnh SSH, kiểm tra cú pháp trước khi áp dụng:

```bash
sudo sshd -t
```

Lệnh thành công thường không in nội dung. Với cấu hình có `Include` hoặc `Match`, còn phải kiểm tra cấu hình hiệu lực cho kết nối liên quan bằng `sshd -T` và tùy chọn `-C` theo `man sshd`. Không suy giá trị hiệu lực chỉ từ tệp vừa sửa. Quy trình kiểm tra trước khi khởi động lại được nêu trong [hướng dẫn OpenSSH của Ubuntu](https://ubuntu.com/server/docs/how-to/security/openssh-server/).

## 3. Chọn chính sách giới hạn truy cập ở lớp mạng

### 3.1. Trường hợp ưu tiên: chỉ mở cho nguồn quản trị

Nếu SSH chỉ dành cho nhóm vận hành qua VPN, hãy giới hạn cổng quản trị vào nguồn VPN hoặc mạng quản trị đã xác minh. Tường lửa của nhà cung cấp và firewall trên máy phải cùng thể hiện chính sách đó.

Ví dụ sau **chỉ xem trước** một quy tắc UFW:

```bash
sudo ufw --dry-run allow from 192.0.2.10 to any port 22 proto tcp
```

`192.0.2.10` là địa chỉ minh họa, không phải IP của bạn. Thay bằng nguồn thực đã xác minh trước khi triển khai. Một quy tắc cho phép nguồn hẹp **không tự thu hẹp** một quy tắc cho phép mọi nguồn đang tồn tại. Phải rà soát cả quy tắc rộng, chính sách mặc định và thứ tự xử lý.

Nếu máy có IPv6, đánh giá cả đường truy cập IPv6. Không coi việc giới hạn IPv4 là đã bảo vệ đầy đủ một dịch vụ nghe trên cả hai họ địa chỉ.

### 3.2. Khi buộc phải cho phép nhiều nguồn: giới hạn kết nối

Xem trước và kiểm tra danh sách quy tắc:

```bash
sudo ufw --dry-run limit 22/tcp
sudo ufw status numbered
```

Trong máy ảo đã có console và chính sách firewall phù hợp, có thể áp dụng quy tắc đã duyệt:

```bash
sudo ufw limit 22/tcp
```

`limit` giới hạn kết nối từ nguồn, không đọc kết quả xác thực SSH. Máy khách hợp lệ mở nhiều kết nối cũng có thể bị ảnh hưởng. Một quy tắc `allow` rộng khớp trước có thể làm quy tắc `limit` không được xét.

UFW phải đang hoạt động thì quy tắc mới được thực thi. Không chạy `ufw enable` từ xa một cách mù quáng: cần duyệt các dịch vụ thiết yếu và có console trước. Xem [manpage UFW của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man8/ufw.8.html) và [hướng dẫn firewall Ubuntu](https://ubuntu.com/server/docs/security-firewall/).

Hai cách trên là hai lựa chọn theo nhu cầu, không phải chuỗi lệnh phải chạy cả hai. Đổi cổng SSH có thể giảm nhiễu nhật ký nhưng không thay thế giới hạn nguồn và xác thực mạnh.

## 4. Fail2ban hoạt động như thế nào?

Một **jail** gắn nguồn nhật ký, bộ lọc, ngưỡng và hành động với nhau:

```text
sshd ghi sự kiện
      |
      v
backend đọc file hoặc journal
      |
      v
filter nhận diện sự kiện và IP nguồn
      |
      v
đếm sự kiện theo IP trong cửa sổ findtime
      |
      v
đạt maxretry -> action chặn -> hết bantime -> gỡ chặn
```

Ví dụ chính sách học tập:

| Tham số | Giá trị | Cách hiểu |
| --- | --- | --- |
| `findtime` | `600` | Xét cửa sổ 600 giây |
| `maxretry` | `5` | Đạt 5 sự kiện lỗi được bộ lọc tính trong cửa sổ |
| `bantime` | `900` | Chặn trong 900 giây |
| `ignoreip` | IP/CIDR được duyệt | Nguồn không bị jail chặn |
| `port` | Cổng dịch vụ thực tế | Phạm vi cổng của action có sử dụng tham số này |

Không đồng nhất “một sự kiện được tính” với “một kết nối” hay “một người dùng”. Kết quả phụ thuộc bộ lọc và định dạng nhật ký. Đặc biệt, IP dùng chung qua NAT có thể đại diện nhiều người.

Các tham số và giá trị thời gian được giải thích trong [cấu hình jail mẫu chính thức của Fail2ban](https://github.com/fail2ban/fail2ban/blob/master/config/jail.conf).

## 5. Cài đặt trên Ubuntu và chọn đúng nguồn nhật ký

Bài thực hành giả định Ubuntu dùng systemd, OpenSSH chạy trực tiếp trên máy chủ và SSH có sự kiện trong journal. Nếu dịch vụ nằm trong container hoặc nhật ký ở máy khác, không áp dụng nguyên trạng cấu hình dưới đây.

### 5.1. Cài từ kho phân phối

```bash
sudo apt update
sudo apt install fail2ban python3-systemd
fail2ban-client --version
apt-cache policy fail2ban
```

`python3-systemd` cung cấp thư viện đọc journal cho backend systemd. Không cần cài thêm một bản Fail2ban bằng pip lên trên gói APT. Thông tin gói và quan hệ phụ thuộc có thể kiểm tra tại [gói Fail2ban của Ubuntu](https://packages.ubuntu.com/en/noble-updates/fail2ban).

APT có thể đã khởi động dịch vụ sau khi cài. Đừng giả định mọi jail đều đang tắt hoặc đều đang bật; kiểm tra trạng thái thực tế sau khi cấu hình.

### 5.2. File log và journal là hai đường đọc khác nhau

- **Backend file:** đọc các tệp được khai báo trong `logpath`; phải có tệp thật, quyền đọc và quy trình xoay log phù hợp.
- **Backend systemd:** đọc journal; dùng `journalmatch` của bộ lọc/jail để chọn sự kiện, không dùng `logpath` làm nguồn.

Không tạo một `/var/log/auth.log` rỗng chỉ để làm biến mất thông báo lỗi. Nó không làm sshd bắt đầu ghi vào tệp đó.

Để quan sát journal, có thể dùng:

```bash
sudo journalctl -u ssh.service --since "1 hour ago" --no-pager
sudo journalctl _COMM=sshd --since "1 hour ago" --no-pager
```

Tên unit và trường journal phải phù hợp phiên bản OpenSSH trên máy. Bộ lọc sshd được đóng gói đã có quy tắc nhận diện riêng; chỉ tùy biến sau khi đã kiểm tra nhật ký thật. Tham khảo [bộ lọc sshd chính thức](https://github.com/fail2ban/fail2ban/blob/master/config/filter.d/sshd.conf).

## 6. Cấu hình một jail SSH tối thiểu

Không sửa trực tiếp `/etc/fail2ban/jail.conf`. Tạo hoặc cập nhật tệp riêng, chẳng hạn `/etc/fail2ban/jail.d/sshd.local`, sau khi sao lưu nếu tệp đã tồn tại:

```ini
[sshd]
enabled = true
filter = sshd
backend = systemd
port = 22
findtime = 600
maxretry = 5
bantime = 900
ignoreip = 127.0.0.1/8 ::1
```

Đây là giá trị minh họa, không phải chuẩn chung cho mọi máy chủ.

- Đổi `port` nếu dịch vụ thật sự dùng cổng khác. Tham số này **không đổi cổng lắng nghe của sshd**.
- Danh sách trên chỉ miễn trừ loopback. Nó không bảo vệ IP laptop quản trị khỏi bị chặn nhầm.
- Chỉ thêm địa chỉ quản trị vào `ignoreip` khi nguồn đó được xác minh, có lý do vận hành và được duyệt. Không miễn trừ toàn bộ Internet hoặc cả một mạng dùng chung chỉ vì tiện.
- Bài giữ action do gói phân phối cung cấp. Không ép `iptables`, `nftables` hay `ufw` nếu chưa biết công cụ nào quản lý firewall hiện tại.
- Không thêm `logpath` cho nhánh `backend = systemd` này.

Cấu hình được đọc theo thứ tự `jail.conf`, `jail.d/*.conf`, `jail.local`, rồi `jail.d/*.local`; tệp trong nhóm được sắp theo tên. Giá trị đọc sau ghi đè giá trị trước. Vì vậy một snippet khác có thể thay đổi kết quả bạn mong đợi. Cơ chế ghi đè và backend được quy định trong [manpage jail.conf của dự án](https://github.com/fail2ban/fail2ban/blob/master/man/jail.conf.5).

### Kiểm tra và áp dụng

```bash
sudo fail2ban-client -t
sudo fail2ban-client -d
```

`-t` kiểm tra cấu hình; `-d` xuất cấu hình đã tổng hợp để kiểm tra nguồn log, ngưỡng và action. Không chia sẻ toàn bộ bản xuất công khai nếu nó chứa thông tin mạng nội bộ.

Chỉ khi kiểm tra thành công mới áp dụng:

```bash
sudo fail2ban-client -t && sudo systemctl restart fail2ban
sudo systemctl enable fail2ban
sudo systemctl is-active fail2ban
sudo fail2ban-client ping
sudo fail2ban-client status
sudo fail2ban-client status sshd
sudo fail2ban-client get sshd actions
```

Nếu bước kiểm tra lỗi, dừng và sửa lỗi trước; không khởi động lại liên tục để thử vận may. `ping` thành công chỉ chứng minh tiến trình đang trả lời. Jail xuất hiện chỉ chứng minh jail được nạp, chưa chứng minh firewall đã chặn đúng gói tin. Các lệnh điều khiển được mô tả trong [manpage fail2ban-client](https://github.com/fail2ban/fail2ban/blob/master/man/fail2ban-client.1).

## 7. Kiểm tra phòng thủ mà không dò mật khẩu

Tách kiểm tra thành ba phần giúp xác định chính xác điều gì đã được chứng minh.

### 7.1. Kiểm tra bộ lọc bằng dữ liệu giả lập ngoại tuyến

Tạo tệp mẫu trên máy ảo thực hành. Đây chỉ là văn bản, không gửi yêu cầu xác thực tới SSH:

```bash
cat > /tmp/sshd-sample.log <<'EOF'
Jan  1 12:00:00 lab sshd[2001]: Failed password for invalid user demo from 192.0.2.123 port 50001 ssh2
Jan  1 12:01:00 lab sshd[2002]: Accepted publickey for ops from 192.0.2.10 port 50002 ssh2
EOF

fail2ban-regex /tmp/sshd-sample.log /etc/fail2ban/filter.d/sshd.conf
```

Kỳ vọng với bộ lọc sshd thông thường: dòng lỗi được nhận diện, dòng thành công không bị tính là thất bại. Nếu kết quả khác, xem bộ lọc của phiên bản đã cài, phần nhận diện thời gian và định dạng dòng.

`fail2ban-regex` không nạp tệp này vào jail đang chạy và không tự tạo ban. Mẫu hai dòng cũng không kiểm tra ngưỡng 5 lỗi. Không chèn log giả vào nhật ký dịch vụ sản xuất. Cú pháp và các loại đầu vào được mô tả trong [manpage fail2ban-regex](https://github.com/fail2ban/fail2ban/blob/master/man/fail2ban-regex.1).

### 7.2. Kiểm tra jail đang đọc nguồn thật

```bash
sudo fail2ban-client status sshd
sudo journalctl -u fail2ban.service -n 100 --no-pager
```

Đối chiếu sự kiện sẵn có trong journal với bộ lọc. Bộ đếm bằng 0 có thể đơn giản là chưa có lỗi phù hợp, không nhất thiết là hỏng. Ngược lại, nhật ký SSH có lỗi mà jail không nhận diện cần được kiểm tra về backend, lựa chọn journal, bộ lọc và thời gian.

Fail2ban có thể ghi hoạt động vào tệp riêng thay vì journal. Khi journal chỉ có thông báo khởi động dịch vụ, kiểm tra `sudo fail2ban-client get logtarget` rồi đọc đích log tương ứng.

### 7.3. Kiểm tra đường ban/unban bằng một IP minh họa

Chỉ trên máy ảo có console, xác nhận `192.0.2.123` không phải nguồn quản trị hay một tuyến đang dùng. Có thể kiểm tra thao tác thủ công:

```bash
sudo fail2ban-client set sshd banip 192.0.2.123
sudo fail2ban-client status sshd
sudo fail2ban-client set sshd unbanip 192.0.2.123
sudo fail2ban-client status sshd
```

Trong lúc IP đang bị cấm, xem bằng chứng action ở đích log và bộ quy tắc firewall tương ứng. Nếu action dùng nftables, có thể đọc bằng `sudo nft list ruleset`; nếu dùng iptables, dùng công cụ quan sát tương ứng như `sudo iptables-save`. Không chạy lệnh xóa toàn bộ ruleset hoặc tự thêm một hệ firewall thứ hai chỉ để kiểm tra.

Phân biệt kết luận:

| Kết quả | Chứng minh được | Chưa chứng minh được |
| --- | --- | --- |
| Regex khớp mẫu | Bộ lọc hiểu mẫu đã cho | Journal thật được đọc đúng |
| `status sshd` có jail | Jail đang được nạp | Ban có hiệu lực trên đường mạng |
| Ban thủ công và có rule/set tương ứng | Đường action tạo được cấu hình chặn | Phát hiện tự động đủ ngưỡng |
| Đăng nhập hợp lệ từ nguồn được phép | Đường quản trị đó còn hoạt động | Mọi nguồn khác đều bị chặn |

Không cần gây hàng loạt đăng nhập sai để hoàn thành bài. Khi nghiệm thu sản xuất, ghi rõ phần nào đã kiểm tra và phần nào còn cần xác minh trong quy trình được phê duyệt.

## 8. Vận hành, chặn nhầm và khôi phục

### Chọn ngưỡng từ nhu cầu thực tế

Các giá trị 5 lỗi/10 phút và cấm 15 phút là điểm xuất phát cho bài lab. Trước khi dùng thật, hãy xem:

- Người dùng có đi chung một IP NAT hay không?
- Tự động hóa có đang lặp lại khóa hoặc mật khẩu cũ?
- Người trực có đủ thời gian và quyền để gỡ chặn?
- Nhật ký có đáng tin cậy, có đủ dung lượng và dấu thời gian đúng?
- Cổng quản trị có thể chuyển hoàn toàn vào VPN hay không?

Không đánh giá hiệu quả chỉ bằng “Total banned càng lớn càng tốt”. Những số cần quan tâm hơn là truy cập hợp lệ có bị gián đoạn không, action có lỗi không và các sự kiện bất thường có được xử lý không.

### Gỡ chặn đúng nguồn

Khi nhận báo cáo mất truy cập, xác minh người yêu cầu và IP nguồn thực trước. Từ console hoặc đường quản trị còn hoạt động:

```bash
sudo fail2ban-client status sshd
sudo fail2ban-client set sshd unbanip 192.0.2.123
```

Thay địa chỉ mẫu bằng IP đã xác minh. Nếu cùng IP bị cấm bởi nhiều jail, cần kiểm tra các jail liên quan; gỡ một jail không đảm bảo khôi phục toàn bộ truy cập.

Gỡ chặn không sửa nguyên nhân. Một ứng dụng vẫn gửi thông tin xác thực cũ có thể bị chặn lại. Thay đổi tạm thời qua client cũng không thay cho việc cập nhật cấu hình bền vững và kiểm tra lại sau lần nạp cấu hình tiếp theo.

### Giới hạn cần nhớ

- Ban theo IP có nguy cơ ảnh hưởng cả nhóm dùng chung NAT.
- Đây là phản ứng sau sự kiện ghi log, không thay việc giảm dịch vụ công khai.
- Fail2ban không phải giải pháp hấp thụ tấn công làm cạn băng thông.
- Sau proxy, IP trong log và nơi thực thi ban phải phù hợp. Không tin tùy tiện các header do máy khách tự khai báo.
- IPv4 và IPv6 đều cần được kiểm tra ở nguồn log, action và firewall.
- Sau khi nâng cấp Ubuntu LTS, OpenSSH hoặc Fail2ban, kiểm tra lại định dạng log, cấu hình hiệu lực và action. Sau reload firewall cũng phải kiểm tra sự phối hợp với Fail2ban.

## 9. Chẩn đoán theo chuỗi xử lý

| Hiện tượng | Kiểm tra trước | Hướng xử lý an toàn |
| --- | --- | --- |
| Không kết nối được socket Fail2ban | Trạng thái service, journal, `fail2ban-client -t` | Sửa lỗi khởi động; không xóa socket mù quáng |
| Không có jail `sshd` | Danh sách jail, `enabled`, thứ tự snippet | Sửa đúng tệp local và kiểm tra cấu hình tổng hợp |
| Báo không có log file | Backend hiệu lực và nguồn log thật | Chọn đúng file hoặc systemd; không tạo file rỗng để lách lỗi |
| Journal có lỗi nhưng bộ đếm không tăng | Phạm vi journal, filter, timestamp, ignore list | Thử mẫu ngoại tuyến; đối chiếu định dạng thật |
| IP đã nằm trong danh sách cấm nhưng vẫn có truy cập mới | Lỗi action, cổng, họ địa chỉ, đường qua container/proxy | Kiểm tra rule/set và đường đi thật, không chỉ nhìn bộ đếm |
| Người dùng hợp lệ bị chặn | IP NAT, ứng dụng cũ, ngưỡng và log liên quan | Gỡ đúng IP, sửa nguyên nhân và đánh giá lại chính sách |
| Mất hiệu lực sau reload firewall | Action đang dùng và quy tắc sau reload | Khôi phục theo quy trình, kiểm tra lại cả hai công cụ |

Phiên đã được thiết lập có thể được xử lý khác kết nối mới tùy action và chính sách theo dõi kết nối. Không dùng một phiên SSH cũ còn hoạt động làm bằng chứng duy nhất rằng ban không có tác dụng.

## 10. Bài tập tự đối chiếu

### Đề bài

Máy ảo Ubuntu dùng SSH trên TCP/22, có console dự phòng. Một jail có `findtime = 600`, `maxretry = 5`, `bantime = 900`. Giả sử mỗi dòng sau tương ứng đúng một lỗi được tính, không có lỗi trước đó và IP không được miễn trừ:

| Thời điểm | IP | Sự kiện |
| --- | --- | --- |
| 08:00 | 192.0.2.123 | Lỗi thứ nhất |
| 08:02 | 192.0.2.123 | Lỗi thứ hai |
| 08:05 | 192.0.2.123 | Lỗi thứ ba |
| 08:08 | 192.0.2.123 | Lỗi thứ tư |
| 08:09 | 192.0.2.123 | Lỗi thứ năm |

1. Theo mô hình này, thời điểm nào đạt ngưỡng? Khi nào hết thời gian cấm nếu xử lý ngay và không có chính sách kéo dài ban?
2. Vì sao không nên kết luận đây là năm người dùng khác nhau?
3. Nếu regex khớp mẫu nhưng không có rule chặn, cần kiểm tra lớp nào?
4. Nếu chỉ nhóm vận hành qua VPN cần SSH, nên ưu tiên việc gì trước khi giảm `maxretry`?

### Tự đối chiếu

1. Đạt ngưỡng lúc 08:09 vì năm lỗi nằm trong 9 phút. Ban 900 giây tương ứng 15 phút, nên thời điểm hết cấm theo giả định là 08:24. Thực tế có độ trễ xử lý và chính sách khác, nên phải xem thời điểm ban được ghi nhận.
2. IP không đồng nghĩa danh tính; nhiều tài khoản hoặc thiết bị có thể chung NAT.
3. Kiểm tra jail thực tế có đọc nguồn log và đạt ngưỡng không, sau đó kiểm tra action, lỗi thực thi, cổng và firewall. Regex độc lập không tự tạo ban.
4. Giới hạn nguồn vào mạng VPN/quản trị, đồng thời bảo đảm xác thực mạnh và đường khôi phục.

## 11. Checklist hoàn thành

- [ ] Có console dự phòng và bản sao cấu hình trước thay đổi.
- [ ] Biết cổng, nguồn quản trị và các đường IPv4/IPv6 thực tế.
- [ ] Phân biệt giới hạn kết nối, giới hạn xác thực và chặn dựa trên log.
- [ ] Jail chọn đúng backend; không trộn `logpath` vào cấu hình systemd.
- [ ] Tệp local được lưu, kiểm tra cú pháp và đối chiếu cấu hình hiệu lực.
- [ ] Kiểm tra mẫu log ngoại tuyến, tình trạng jail và action riêng biệt.
- [ ] Không còn IP minh họa bị cấm sau bài lab.
- [ ] Đăng nhập hợp lệ từ nguồn được phép vẫn hoạt động.
- [ ] Có hướng dẫn gỡ chặn và biết nơi xem lỗi.

**Ghi nhớ:** Hãy thu hẹp ai có thể tới dịch vụ trước, xác thực họ chắc chắn, rồi dùng Fail2ban để bổ sung phản ứng tự động có thể quan sát và khôi phục.
