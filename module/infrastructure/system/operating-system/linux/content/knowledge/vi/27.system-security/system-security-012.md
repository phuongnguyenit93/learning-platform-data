# Xây dựng cấu hình bảo mật cơ sở và quy trình phản ứng khi nghi xâm nhập

## 1. Mục tiêu và phạm vi

Bài học thuộc phần **Bảo mật hệ thống** của module Linux. Môi trường minh họa là Ubuntu 24.04 LTS dùng systemd, áp dụng cho máy trạm và máy chủ do bạn được phép quản trị.

Sau bài học, bạn có thể:

- Viết một cấu hình bảo mật cơ sở có tiêu chí kiểm tra, người chịu trách nhiệm và ngoại lệ rõ ràng.
- Áp dụng thay đổi trên máy khỏe mà vẫn giữ được đường quản trị và khả năng hoàn tác.
- Phân biệt sai lệch cấu hình, cảnh báo và sự cố cần phản ứng.
- Xử lý nghi vấn theo hướng hạn chế thiệt hại, giữ chứng cứ và khôi phục độ tin cậy.

**Hai luồng phải tách biệt:**

| Trạng thái | Mục tiêu | Việc nên làm trước |
|---|---|---|
| Máy mới hoặc đang hoạt động bình thường | Phòng ngừa và chuẩn hóa | Kiểm kê, sao lưu, thử thay đổi, nghiệm thu |
| Máy nghi bị xâm nhập | Kiểm soát thiệt hại và xác định phạm vi | Kích hoạt quy trình sự cố, cân nhắc cô lập, bảo toàn dữ liệu |

> Không dùng danh sách tăng cường bảo mật ở nửa đầu bài để “sửa nhanh” máy đang nghi bị xâm nhập. Cài thêm gói, nâng cấp hệ điều hành, khởi động lại hoặc xóa tệp có thể làm mất dấu vết cần điều tra.

Các lệnh dưới đây là ví dụ quản trị phòng thủ. Chỉ thực hành trên máy ảo của bạn, có console và bản sao lưu. Không thực hiện khai thác, thử xâm nhập hay chạy tệp đáng ngờ để quan sát hành vi.

## 2. Cấu hình bảo mật cơ sở là gì?

**Cấu hình cơ sở**, hay baseline, là trạng thái cấu hình đã được xem xét và chấp thuận để làm mốc cho xây dựng, thay đổi và kiểm tra hệ thống. Cách tiếp cận này nằm trong quản lý cấu hình tập trung vào bảo mật của [NIST SP 800-128](https://csrc.nist.gov/pubs/sp/800/128/upd1/final).

Một baseline hữu ích phải trả lời được:

1. Máy phục vụ công việc gì, ai sở hữu và dữ liệu quan trọng nằm ở đâu?
2. Trạng thái mong muốn là gì?
3. Kiểm tra bằng bằng chứng nào?
4. Ai xử lý khi không đạt?
5. Ngoại lệ có lý do, người duyệt và ngày hết hạn nào?

Ví dụ “SSH an toàn” quá chung chung. Tiêu chí có thể nghiệm thu là: “Máy chủ chỉ nhận SSH từ mạng quản trị đã duyệt; tài khoản cá nhân đăng nhập bằng khóa; không đăng nhập SSH trực tiếp bằng root; đã thử một phiên đăng nhập mới thành công.”

**Sai lệch cấu hình** là khác biệt giữa trạng thái thực tế và baseline. Sai lệch có thể do thay đổi hợp lệ chưa cập nhật hồ sơ, lỗi vận hành hoặc sự cố bảo mật. Không tự kết luận rằng mọi khác biệt đều là xâm nhập.

### 2.1. Mẫu hồ sơ baseline

Đây là dữ liệu minh họa do bài học đề xuất, không phải yêu cầu chung cho mọi tổ chức:

```yaml
baseline_id: UBUNTU-SERVER-LAB
version: "1.0"
os_target: Ubuntu 24.04 LTS
role: Máy chủ thực hành chỉ cung cấp SSH
owner: Nhóm vận hành
admin_account: opsadmin
admin_source_ipv4: 10.20.30.10
server_ipv4: 10.20.30.20
ssh_port: 22
required_controls:
  - Tài khoản quản trị cá nhân, dùng sudo khi cần
  - SSH bằng khóa, không đăng nhập root trực tiếp
  - Chỉ mở luồng mạng cần cho vai trò máy
  - Chính sách cập nhật APT và Snap được kiểm tra riêng
  - AppArmor hoạt động và kiểm tra profile liên quan
  - Nhật ký, sao lưu và đường console được kiểm thử
exceptions: []
review_trigger: Thay đổi vai trò, nâng cấp LTS hoặc kết thúc sự cố
```

Địa chỉ trên chỉ dùng trong mạng lab riêng. Nếu máy nằm sau NAT hoặc VPN, phải dùng địa chỉ nguồn mà máy chủ thực sự nhìn thấy. Không chép nguyên địa chỉ lab vào máy đang vận hành.

### 2.2. Ma trận kiểm soát tối thiểu

| Nhóm | Trạng thái mong muốn | Bằng chứng nghiệm thu |
|---|---|---|
| Vòng đời | Bản Ubuntu và các thành phần có phương án nhận bản vá | Phiên bản, nguồn gói, phạm vi hỗ trợ đã xác minh |
| Đặc quyền | Quyền quản trị gắn với người cụ thể, không cấp đại trà | Thành viên nhóm và chính sách sudo được duyệt |
| Truy cập từ xa | Chỉ mở khi cần, xác thực theo chính sách | Cấu hình hiệu lực và lần đăng nhập mới hợp lệ |
| Dịch vụ | Mỗi dịch vụ đang chạy có mục đích và chủ sở hữu | Danh sách dịch vụ, cổng và vai trò tương ứng |
| Mạng | Chỉ cho phép những luồng đã xác định | Quy tắc trên máy và hạ tầng, kiểm tra đường kết nối |
| Tệp và bí mật | Dữ liệu nhạy cảm không bị đọc hoặc sửa ngoài ý muốn | Chủ sở hữu, quyền, ACL và nơi lưu bí mật |
| Giới hạn ứng dụng | Có lớp hạn chế phù hợp cho ứng dụng quan trọng | Trạng thái AppArmor, profile và nhật ký liên quan |
| Nhật ký | Có thể truy vết sự kiện và phát hiện mất luồng log | Truy vấn thử và bản ghi tại nơi nhận log |
| Sao lưu | Có bản sao được bảo vệ và đã phục hồi thử | Biên bản phục hồi, dữ liệu đối chiếu |
| Sẵn sàng phản ứng | Có người quyết định và đường quản trị khẩn cấp | Danh bạ, quyền cô lập, console đã thử |

Máy trạm cần chú ý thêm khóa màn hình, bảo vệ ổ đĩa khi thất lạc và dữ liệu người dùng. Máy chủ cần chú ý tính liên tục dịch vụ và tách luồng quản trị. Không tắt cùng một danh sách dịch vụ trên mọi loại máy.

## 3. Xây baseline trên máy khỏe

### 3.1. Chuẩn bị trước khi thay đổi

- Xác nhận đúng máy, đúng vai trò và cửa sổ bảo trì.
- Có bản sao cấu hình trước thay đổi, lưu trong vùng được bảo vệ. Không đưa khóa riêng, mật khẩu hay toàn bộ nội dung nhạy cảm của `/etc` lên kho mã công khai.
- Thử đường console của máy ảo hoặc hệ thống quản lý ngoài băng. Một phiên SSH đang mở không thay thế được đường cứu hộ.
- Chia thay đổi thành từng nhóm nhỏ: cập nhật, SSH, tường lửa, nhật ký. Kiểm tra sau từng nhóm.
- Ghi cách hoàn tác cho từng thay đổi. Với nâng cấp lớn, cần phương án phục hồi đã thử thay vì giả định có thể hạ mọi gói về phiên bản cũ.

Không nâng cấp LTS đồng thời với nhiều thay đổi bảo mật chưa kiểm chứng. Sau nâng cấp LTS, kiểm tra lại tên dịch vụ, cấu hình hiệu lực, nguồn gói và các ngoại lệ.

### 3.2. Ghi nhận trạng thái ban đầu

Chạy trên máy khỏe; lưu kết quả vào hồ sơ nội bộ phù hợp:

```bash
cat /etc/os-release
uname -r
hostnamectl
timedatectl status
ip -brief address
ip route
systemctl --failed --no-pager
systemctl list-unit-files --state=enabled --no-pager
sudo ss -lntup
getent group sudo
sudo -l
```

Cách đọc kết quả:

- `uname -r` cho biết nhân đang chạy, không phải toàn bộ các gói nhân đã cài.
- `enabled` nói về việc kích hoạt theo cấu hình, không đồng nghĩa dịch vụ đang chạy. Ngược lại, dịch vụ có thể được kích hoạt qua socket hoặc cơ chế khác.
- Với `ss`, đối chiếu địa chỉ lắng nghe, cổng và tiến trình với vai trò máy. Lắng nghe trên loopback khác với mọi giao diện mạng.
- `getent group sudo` chỉ là một góc nhìn. Quyền quản trị còn có thể đến từ quy tắc sudo khác hoặc hệ thống danh tính tập trung.
- `sudo -l` kiểm tra quyền sudo của tài khoản hiện tại, không tự chứng minh mọi tài khoản đều đúng chính sách.

Đừng lấy danh sách cổng làm toàn bộ bản đồ hệ thống. Cần đối chiếu thêm cấu hình mạng, cân bằng tải và quy tắc truy cập của hạ tầng.

### 3.3. Cập nhật APT và Snap

Trên máy khỏe, các kiểm tra APT thường dùng là:

```bash
sudo apt update
apt list --upgradable
apt-mark showhold
systemctl list-timers --all 'apt-daily*' --no-pager
sudo unattended-upgrade --dry-run --debug
```

`apt update` làm mới thông tin kho, chưa cài bản vá. Kiểm tra nguồn được phép, gói bị giữ và kết quả chạy thực tế, không chỉ nhìn timer. `unattended-upgrades` có chế độ mô phỏng để kiểm tra lựa chọn gói; chế độ này vẫn có thể tạo nhật ký. Xem [Ubuntu: Automatic updates](https://ubuntu.com/server/docs/how-to/software/automatic-updates/).

Chính sách cập nhật phải nêu người theo dõi lỗi, lịch bảo trì và cách xử lý dịch vụ hoặc nhân cần khởi động lại. Cài xong gói nhân không có nghĩa máy đã chạy nhân đó.

Nếu máy có Snap:

```bash
snap list
snap refresh --time
snap changes
```

Snap có cơ chế cập nhật riêng. Theo dõi kênh, phiên bản và việc tạm giữ cập nhật nếu có. Một lần chạy APT thành công không xác nhận mọi Snap đã được cập nhật. Tham khảo [tài liệu quản lý cập nhật Snap](https://snapcraft.io/docs/how-to-guides/manage-snaps/manage-updates/).

Không thêm kho bên thứ ba chỉ để làm cho báo cáo “hết lỗi”. Mỗi nguồn phần mềm phải có lý do, chủ sở hữu và phương án cập nhật. Khi nghi máy bị xâm nhập, dừng luồng bảo trì này và chuyển sang quy trình sự cố.

### 3.4. Đặc quyền và tệp nhạy cảm

Baseline nên yêu cầu tài khoản cá nhân cho người quản trị; dùng tài khoản thường cho công việc hằng ngày và nâng quyền khi cần. Tài khoản chạy dịch vụ chỉ được cấp quyền phù hợp với dịch vụ đó.

Kiểm tra quyền trên một đường dẫn cụ thể thay vì sửa hàng loạt:

```bash
stat -c '%U %G %a %n' /etc/ssh/sshd_config
sudo visudo -c
```

`visudo -c` kiểm tra cú pháp chính sách sudo; không đánh giá rằng các quyền đã cấp là hợp lý. Nếu cấp quyền qua nhóm hoặc nhà cung cấp danh tính, cần rà soát cả nguồn đó.

Không dùng `chmod -R` trên `/etc`, thư mục ứng dụng hay thư mục người dùng để “chuẩn hóa nhanh”. Quyền cần thiết phụ thuộc loại tệp, tài khoản dịch vụ và ACL. Việc thu hồi tài khoản cũng phải xét các phiên đang hoạt động, khóa và token, không chỉ mật khẩu.

### 3.5. SSH: kiểm tra trước khi nạp cấu hình

Ví dụ này chỉ dành cho VM dùng đăng nhập bằng khóa, **không dùng MFA thông qua keyboard-interactive**. Điều kiện trước khi áp dụng:

1. Tài khoản `opsadmin` đã tồn tại và có quyền sudo phù hợp.
2. Đăng nhập bằng khóa từ máy quản trị đã được thử thành công.
3. Có console hoạt động và bản sao cấu hình để hoàn tác.
4. Giữ phiên quản trị hiện tại trong khi kiểm tra phiên mới.

Ubuntu hỗ trợ các đoạn cấu hình trong `/etc/ssh/sshd_config.d/`. Với phần lớn chỉ thị, OpenSSH dùng giá trị gặp đầu tiên, nên không được suy luận “tệp có số lớn hơn chắc chắn thắng”. Phải kiểm tra kết quả hiệu lực. Xem [hướng dẫn OpenSSH của Ubuntu](https://ubuntu.com/server/docs/how-to/security/openssh-server/).

Ví dụ nội dung một đoạn cấu hình cục bộ đã kiểm tra thứ tự nạp:

```text
PermitRootLogin no
PubkeyAuthentication yes
PasswordAuthentication no
KbdInteractiveAuthentication no
```

Không chép `KbdInteractiveAuthentication no` vào hệ thống đang dùng cơ chế MFA phụ thuộc phương thức đó.

Kiểm tra cú pháp và giá trị hiệu lực cho kết nối lab:

```bash
sudo /usr/sbin/sshd -t
sudo /usr/sbin/sshd -T -C user=opsadmin,host=lab-admin,addr=10.20.30.10,laddr=10.20.30.20,lport=22
```

`-t` kiểm tra cấu hình; `-T` xuất cấu hình hiệu lực, còn `-C` đưa vào ngữ cảnh kết nối để xét các khối `Match`. Xem [sshd(8) của OpenSSH](https://man.openbsd.org/sshd).

Chỉ khi kết quả đạt yêu cầu mới nạp lại cấu hình theo cơ chế dịch vụ của máy. Với dịch vụ SSH thông thường trên Ubuntu:

```bash
sudo systemctl reload ssh.service
systemctl status ssh.service --no-pager
```

Từ máy quản trị, mở **phiên mới** tới `opsadmin@10.20.30.20`, kiểm tra quyền cần thiết rồi mới đóng phiên cũ. Nếu kiểm tra thất bại, dùng console để phục hồi phần cấu hình vừa thay đổi và kiểm tra lại. Không tiếp tục siết tường lửa khi SSH còn chưa đạt.

### 3.6. Tường lửa theo luồng cần thiết

Ví dụ sau dành riêng cho VM lab chỉ cung cấp SSH, chưa có bộ quy tắc cần giữ. Không áp dụng nguyên khối lên máy chủ có ứng dụng, container, VPN hoặc vai trò định tuyến.

Tại console, trước hết xem trạng thái:

```bash
sudo ufw status verbose
sudo ufw status numbered
sudo ufw --dry-run allow proto tcp from 10.20.30.10 to any port 22
```

Sau khi xác nhận đúng địa chỉ quản trị:

```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow proto tcp from 10.20.30.10 to any port 22
sudo ufw enable
sudo ufw status verbose
```

UFW hỗ trợ giới hạn theo nguồn và mô phỏng quy tắc trước khi áp dụng. Xem [Ubuntu: Firewall](https://ubuntu.com/server/docs/how-to/security/firewalls/).

Quy tắc cho phép rộng đã tồn tại có thể làm chính sách thực tế khác mục tiêu; `default deny` không tự xóa chúng. Đánh giá cả IPv4 và IPv6, không tắt IPv6 như một cách thay cho kiểm soát truy cập.

Nghiệm thu bằng kết nối được phép và một đường kiểm tra không được phép, chỉ trên hạ tầng lab bạn sở hữu. Tường lửa trên máy không thay thế quy tắc tại hạ tầng. Chính sách cho phép gửi ra ngoài trong ví dụ cũng không phải là biện pháp cô lập sự cố.

### 3.7. Giữ lớp giới hạn ứng dụng

```bash
sudo aa-status
```

AppArmor dùng profile để giới hạn quyền của chương trình. Chế độ enforce áp dụng giới hạn, còn complain ghi nhận các vi phạm chính sách thay vì cưỡng chế đầy đủ. Kiểm tra profile của ứng dụng quan trọng; chỉ thấy AppArmor được nạp chưa chứng minh mọi ứng dụng đã được bảo vệ. Tham khảo [Ubuntu: AppArmor](https://ubuntu.com/server/docs/how-to/security/apparmor/).

Khi ứng dụng gặp lỗi truy cập, kiểm tra chủ sở hữu tệp, quyền và nhật ký trước. Không vô hiệu hóa toàn bộ AppArmor để hết lỗi. Thay đổi profile cần kiểm thử chức năng và ghi nhận lý do.

### 3.8. Nhật ký và thời gian

Baseline phải nêu rõ nơi lưu log, ai đọc được, thời gian lưu mong muốn, giới hạn dung lượng và cách nhận biết khi luồng gửi log bị gián đoạn.

Ví dụ đoạn cấu hình `/etc/systemd/journald.conf.d/60-baseline.conf` cho **lab khỏe**:

```ini
[Journal]
Storage=persistent
SystemMaxUse=512M
MaxRetentionSec=14day
```

Đây là mức minh họa, không phải chuẩn bắt buộc. Giới hạn dung lượng có thể khiến log bị loại trước 14 ngày. `Storage=persistent` ưu tiên lưu trên đĩa; lúc khởi động sớm hoặc đĩa chưa ghi được vẫn có thể dùng vùng tạm. Xem [journald.conf của systemd 255](https://www.freedesktop.org/software/systemd/man/255/journald.conf.html).

Áp dụng trong cửa sổ bảo trì theo tài liệu của phiên bản đang dùng, rồi kiểm tra:

```bash
timedatectl status
sudo journalctl --disk-usage
sudo journalctl --list-boots
logger -t baseline-lab 'Kiem tra duong di nhat ky'
sudo journalctl -t baseline-lab -n 5 --utc --no-pager
```

Lệnh `logger` tạo bản ghi thử vô hại trên máy lab. Nếu có nơi nhận log tập trung, kiểm tra cả bản ghi tại đó. Khi nghiệm thu khả năng tồn tại qua khởi động lại, chỉ khởi động lại máy lab khỏe đã chuẩn bị.

Ubuntu có thể có `/var/log/auth.log` nếu đã cấu hình thành phần ghi log tương ứng; không giả định mọi bản cài đều có tệp đó. Ghi rõ múi giờ khi đối chiếu. Đồng hồ máy nghi vấn có thể sai, vì vậy cần mốc từ hệ thống độc lập.

## 4. Duy trì baseline thay vì kiểm tra một lần

Với mỗi kiểm soát, ghi một trong các trạng thái: **đạt**, **không đạt**, **chưa xác minh**, hoặc **ngoại lệ đã duyệt**.

| Tình huống | Cách xử lý đề xuất |
|---|---|
| Có thay đổi đã duyệt nhưng hồ sơ chưa cập nhật | Xác nhận phiếu thay đổi rồi cập nhật phiên bản baseline |
| Dịch vụ mới không có chủ sở hữu | Yêu cầu xác minh mục đích và ảnh hưởng trước khi xử lý |
| Kiểm tra không chạy được | Đánh dấu chưa xác minh, không tính là đạt |
| Ngoại lệ quá hạn | Đánh giá lại và yêu cầu người có thẩm quyền quyết định |
| Thay đổi không giải thích được kèm cảnh báo đáng tin cậy | Mở hồ sơ nghi sự cố |

Một lịch lab có thể gồm kiểm tra kết quả cập nhật và log hằng ngày, rà soát quyền quản trị định kỳ, thử phục hồi theo lịch riêng. Tần suất thật phải dựa vào mức quan trọng và khả năng vận hành, không lấy lịch ví dụ làm cam kết tuân thủ.

Sau thay đổi, giữ bằng chứng trước/sau, người phê duyệt, kết quả thử và cách hoàn tác. Baseline mới chỉ có hiệu lực khi đã nghiệm thu, không phải ngay khi tệp cấu hình được lưu.

## 5. Khi nghi có xâm nhập: quyết định trước, thao tác sau

NIST SP 800-61 Rev. 3 đặt phản ứng sự cố trong quản lý rủi ro theo CSF 2.0, gắn chuẩn bị với phát hiện, phản ứng và phục hồi. Quy trình dưới đây là **mẫu vận hành cho bài học**, không phải bản chép nguyên một quy trình NIST. Tham khảo [NIST SP 800-61r3](https://csrc.nist.gov/pubs/sp/800/61/r3/final).

### 5.1. Phân loại dấu hiệu

| Quan sát | Nhận định ban đầu | Hành động |
|---|---|---|
| Một vài đăng nhập thất bại, không có dấu hiệu khác | Sự kiện cần theo dõi | Đối chiếu nguồn, tài khoản và xu hướng |
| Đăng nhập thành công không được chủ tài khoản xác nhận | Nghi sự cố truy cập | Mở hồ sơ, kiểm tra log độc lập, báo người trực |
| Thay đổi quyền quản trị không giải thích được hoặc dữ liệu đang bị phá hoại | Mức khẩn cấp cao | Kích hoạt điều phối và biện pháp hạn chế thiệt hại |

Số lần đăng nhập thất bại, CPU cao hay một cảnh báo đơn lẻ không đủ để kết luận. Cần nêu riêng **điều đã quan sát**, **điều đang giả định** và **điều chưa biết**.

### 5.2. Phân công tối thiểu

- **Người điều phối:** quyết định ưu tiên và ghi nhận các lựa chọn có ảnh hưởng.
- **Quản trị viên:** thực hiện thao tác được phê duyệt, báo rõ kết quả.
- **Người giữ chứng cứ:** quản lý bản gốc, bản làm việc và lịch sử bàn giao.
- **Chủ dịch vụ:** xác nhận ảnh hưởng và nghiệm thu phục hồi.

Nhóm nhỏ có thể kiêm nhiệm nhưng vẫn cần ghi ai quyết định. Chuẩn bị trước kênh liên lạc tin cậy, không phụ thuộc riêng vào máy đang nghi vấn. Việc thông báo ra ngoài do người có thẩm quyền phụ trách.

## 6. Quy trình phản ứng đề xuất

### Bước 1. Mở hồ sơ và ghi mốc phát hiện

Ghi mã vụ việc, người phát hiện, tài sản, thời điểm kèm múi giờ, cảnh báo ban đầu và mức ảnh hưởng đang biết. Sao lưu bản cảnh báo tại nơi quản lý sự cố được phép.

Đừng vội viết “máy đã sạch” hoặc “đã bị chiếm quyền”. Câu phù hợp hơn là: “Có đăng nhập thành công chưa được xác nhận; đang kiểm tra phạm vi.”

### Bước 2. Đánh giá khẩn cấp và cân nhắc cô lập

Ưu tiên hạn chế thiệt hại nếu có dấu hiệu phá hoại đang tiếp diễn. Cô lập có thể được thực hiện qua hạ tầng mạng hoặc công cụ quản trị đã chuẩn bị, đồng thời giữ đường quản trị cần thiết cho đội phản ứng.

Không mặc định tắt nguồn hay khởi động lại: thao tác này làm mất dữ liệu dễ mất như trạng thái bộ nhớ. Hướng dẫn CISA về ransomware cũng nhấn mạnh cô lập và cân nhắc mất chứng cứ khi phải tắt máy. Đây là nguyên tắc đánh đổi, không phải yêu cầu giữ máy chạy bất kể thiệt hại. Xem [CISA #StopRansomware Guide](https://www.cisa.gov/sites/default/files/2023-10/StopRansomware-Guide-508C-v3_1.pdf).

Người điều phối ghi lý do chọn cô lập, dừng dịch vụ hay tắt máy. Không trì hoãn biện pháp khẩn cấp chỉ để thu thập đầy đủ mọi log.

### Bước 3. Bảo toàn thông tin cần thiết

Ưu tiên nguồn có thời gian lưu ngắn và dữ liệu có thể biến mất. Chọn phạm vi thu thập theo câu hỏi điều tra, không sao chép toàn bộ dữ liệu người dùng một cách mặc định.

Một hồ sơ chứng cứ nên có:

| Trường | Nội dung |
|---|---|
| Mã chứng cứ | Mã riêng trong vụ việc |
| Nguồn | Máy, dịch vụ, đường dẫn hoặc hệ thống log |
| Thời gian | Thời điểm thu thập, múi giờ và sai lệch đồng hồ đã biết |
| Người thực hiện | Người thu và công cụ/phiên bản đã dùng |
| Phạm vi | Khoảng thời gian, bộ lọc và dữ liệu bị thiếu |
| Tính toàn vẹn | Giá trị băm và cách kiểm tra bản sao |
| Bàn giao | Ai nhận, khi nào, mục đích gì |

Giữ bản gốc và phân tích trên bản làm việc. Giá trị băm giúp phát hiện thay đổi của bản sao sau mốc tính băm; không chứng minh dữ liệu trên máy chưa từng bị sửa trước đó. Điều tra số phải tuân theo thẩm quyền và yêu cầu bảo vệ dữ liệu. [NIST SP 800-86](https://csrc.nist.gov/pubs/sp/800/86/final) là tài liệu nền về tích hợp kỹ thuật pháp chứng vào phản ứng sự cố, không thay thế quy trình pháp lý hay chuyên gia.

### Bước 4. Thu thập tối thiểu khi được giao nhiệm vụ

Chỉ chạy kiểm tra trực tiếp khi đội phản ứng cho phép. Ngay cả lệnh đọc cũng có thể tạo dấu vết vận hành, làm phát sinh log hoặc thay đổi trạng thái hệ thống. Không cài thêm công cụ điều tra lên máy nghi vấn một cách tùy tiện.

Ví dụ dữ liệu trạng thái ban đầu:

```bash
date -u --iso-8601=seconds
uptime
who
ps -eo pid,ppid,user,lstart,args
sudo ss -ntup
systemctl --failed --no-pager
sudo journalctl --list-boots
```

Kết quả tiến trình có thể chứa bí mật trong tham số. Chỉ lưu vào nơi được bảo vệ và chia sẻ cho người cần biết.

Nếu nghi tài khoản root hoặc thành phần hệ thống bị can thiệp, đầu ra của lệnh và log cục bộ không đủ tin cậy để kết luận. Ưu tiên đối chiếu nguồn log tập trung, hệ thống danh tính, hạ tầng mạng và bản thu thập bằng phương tiện tin cậy do đội chuyên trách thực hiện.

Không chạy tệp nghi vấn, không tự thử lại cách xâm nhập và không dùng shell history như nguồn chứng cứ duy nhất.

### Bước 5. Phân tích phạm vi trên dữ liệu đã giữ

Lập dòng thời gian, gắn từng nhận định với nguồn:

- Tài sản và tài khoản nào liên quan?
- Thay đổi nào có phiếu bảo trì hợp lệ?
- Các nguồn độc lập có cùng xác nhận sự kiện không?
- Có khoảng mất log, lệch giờ hoặc dữ liệu không thu được không?
- Bí mật nào từng có thể được truy cập và dịch vụ nào phụ thuộc chúng?

Đầu ra là phạm vi đã xác minh, mức độ tin cậy và câu hỏi còn mở. Không có bản ghi không đồng nghĩa không có hoạt động.

### Bước 6. Khôi phục độ tin cậy

Nếu không còn tin cậy hệ điều hành, lập kế hoạch dựng lại từ bộ cài hoặc ảnh chuẩn đã xác minh thay vì chỉ xóa một tệp đáng ngờ. Giữ máy hoặc ảnh phục vụ điều tra theo chính sách trước khi thay thế.

Kế hoạch phục hồi cho lab gồm:

1. Dựng máy thay thế trong mạng tách biệt.
2. Cập nhật và áp dụng baseline đã duyệt.
3. Kiểm tra nguồn sao lưu và chọn dữ liệu cần phục hồi.
4. Rà soát trước khi đưa cấu hình, tác vụ tự động hay chương trình cũ trở lại.
5. Thay bí mật có khả năng bị lộ từ thiết bị sạch; xử lý cả khóa, token và phiên liên quan.
6. Đối chiếu dữ liệu, thử chức năng và luồng log.
7. Chỉ kết nối lại khi đạt tiêu chí của chủ dịch vụ và người điều phối.

Thay mật khẩu trên chính máy chưa tin cậy có thể làm lộ bí mật mới. Phục hồi ứng dụng chạy được cũng chưa chứng minh đã xử lý nguyên nhân và ảnh hưởng.

### Bước 7. Nghiệm thu và rút kinh nghiệm

Chỉ kết thúc khi có hồ sơ phạm vi, quyết định xử lý, dữ liệu đã phục hồi, tiêu chí kết nối lại và người chấp nhận phần rủi ro còn lại.

Ghi việc cần cải thiện thành đầu việc có người phụ trách và hạn hoàn thành: ví dụ thử lại console, bổ sung cảnh báo mất log hoặc sửa ngoại lệ tường lửa. Cập nhật baseline sau khi thay đổi đã được thử và duyệt.

## 7. Thực hành an toàn: lưu một lát cắt nhật ký lab

Phần này chỉ mô phỏng **ghi chép và kiểm tra tính toàn vẹn**, trên VM khỏe. Không tạo tài khoản trái phép, không tạo mã độc và không tái hiện xâm nhập.

### 7.1. Tạo sự kiện thử và xuất log

Chạy bằng tài khoản lab có quyền sudo. Thư mục đích phải chưa tồn tại để tránh ghi đè lần thực hành trước:

```bash
umask 077
mkdir -p "$HOME/ir-lab"
mkdir "$HOME/ir-lab/IR-LAB-001"
```

Nếu lệnh cuối báo thư mục đã tồn tại, dừng và chọn mã lần thực hành mới trước khi chạy tiếp.

```bash
logger -t baseline-lab 'Dien tap bao toan nhat ky, khong phai su co that'
sudo journalctl -t baseline-lab --since '10 minutes ago' --utc --output=short-iso-precise --no-pager > "$HOME/ir-lab/IR-LAB-001/lab-events.txt"
sha256sum "$HOME/ir-lab/IR-LAB-001/lab-events.txt" > "$HOME/ir-lab/IR-LAB-001/SHA256SUMS"
sha256sum -c "$HOME/ir-lab/IR-LAB-001/SHA256SUMS"
```

Kiểm tra tệp log có bản ghi thử trước khi chấp nhận kết quả. Một tệp rỗng vẫn có giá trị băm hợp lệ.

`journalctl` cho phép lọc thời gian và xuất thời gian UTC. Tệp văn bản trên là bản trích có bộ lọc, không phải bản sao đầy đủ journal gốc. Xem [journalctl của systemd 255](https://www.freedesktop.org/software/systemd/man/255/journalctl.html).

Trong thực tế, đích lưu, công cụ, phạm vi và quyền thu thập phải được duyệt trước. Không xem thư mục trong home của máy nghi vấn là kho chứng cứ độc lập hoặc bất biến.

### 7.2. Bài tập bàn giấy

Toàn bộ dữ kiện sau là giả định, độc lập với log vừa tạo:

- Máy `lab-app-01` có baseline chỉ cho SSH từ `10.20.30.10`.
- Ngày 20/05/2026, cửa sổ bảo trì được duyệt là 01:30–01:45 UTC, tương ứng 08:30–08:45 giờ Việt Nam.
- Lúc 01:40 UTC, log quản lý thay đổi ghi nhận một gói được cập nhật đúng phiếu bảo trì.
- Lúc 02:02 UTC, nơi nhận log tập trung ghi nhận một đăng nhập SSH thành công từ địa chỉ không thuộc nguồn quản trị đã duyệt.
- Chủ tài khoản không xác nhận lần đăng nhập đó.
- Lúc 02:05 UTC máy khởi động lại; người vận hành chưa tìm được log cục bộ của boot trước.
- Chưa có bằng chứng dữ liệu bị sửa hoặc bị lấy ra ngoài.

Yêu cầu:

1. Phân biệt dữ kiện, nghi vấn và điều chưa biết.
2. Chọn ba việc đầu tiên, nêu người có quyền quyết định cô lập.
3. Chỉ ra hai nguồn độc lập cần đối chiếu thêm.
4. Nêu điều kiện để quyết định dựng lại máy.
5. Viết tiêu chí cho phép máy quay lại phục vụ.

### 7.3. Gợi ý tự đối chiếu

- Cập nhật lúc 01:40 UTC có lời giải thích hợp lệ; không tự gộp với đăng nhập 02:02 UTC thành cùng một hoạt động.
- Đăng nhập chưa xác nhận và trái baseline đủ để mở hồ sơ nghi sự cố; chưa đủ để kết luận nguồn gây ra hay dữ liệu đã bị lộ.
- Ba việc đầu có thể là ghi hồ sơ và giữ cảnh báo, đánh giá ảnh hưởng để quyết định hạn chế truy cập, bảo toàn log tập trung trước khi hết thời gian lưu.
- Đối chiếu hệ thống danh tính, log VPN hoặc luồng mạng tại hạ tầng, cấu hình thực tế và phiếu thay đổi. Xem xét NAT trước khi diễn giải địa chỉ nguồn.
- Không tìm được log boot trước có thể do lưu tạm, thời gian lưu hoặc nguyên nhân khác. Không tự kết luận log bị cố ý xóa.
- Nếu không xác lập lại được độ tin cậy của hệ điều hành, ưu tiên máy thay thế từ nguồn sạch và giữ dữ liệu điều tra.
- Kết nối lại cần baseline đạt, bí mật liên quan được xử lý, dữ liệu và chức năng được xác nhận, log đến nơi nhận và có người phê duyệt.

## 8. Những sai lầm cần tránh

| Sai lầm | Hệ quả | Cách làm phù hợp hơn |
|---|---|---|
| Chép nguyên checklist cho mọi Linux | Dịch vụ hoặc truy cập bị hỏng | Gắn kiểm soát với vai trò và bản phân phối |
| Bật tường lửa trước khi xác nhận đường quản trị | Tự khóa truy cập | Có console, cho phép đúng nguồn, thử phiên mới |
| Chỉ nhìn nội dung tệp SSH | Bỏ sót thứ tự nạp và khối Match | Kiểm tra cấu hình hiệu lực |
| Có file sao lưu là coi như phục hồi được | Đến lúc cần mới phát hiện bản sao lỗi | Phục hồi thử và đối chiếu dữ liệu |
| Nâng cấp hoặc dọn máy ngay khi có nghi vấn | Thay đổi và mất dấu vết | Tách phản ứng sự cố khỏi bảo trì thường lệ |
| Một công cụ báo không phát hiện là kết luận sạch | Bỏ sót phạm vi và giới hạn kiểm tra | Đối chiếu nhiều nguồn và ghi độ tin cậy |
| Xóa log để giải phóng đĩa trong sự cố | Mất dữ liệu điều tra | Điều phối lưu giữ trước khi thay đổi |
| Chỉ đổi mật khẩu rồi kết thúc | Bỏ sót khóa, token, phiên và máy chưa tin cậy | Xử lý toàn bộ quan hệ tin cậy liên quan |

## 9. Tiêu chí hoàn thành

Bạn đã đạt mục tiêu bài học khi bàn giao được:

- Một baseline có phiên bản, tiêu chí đạt/không đạt và cách quản lý ngoại lệ.
- Bằng chứng SSH, tường lửa, cập nhật, AppArmor và nhật ký phù hợp với vai trò máy lab.
- Một phương án hoàn tác và biên bản thử phục hồi.
- Một hồ sơ diễn tập tách rõ dữ kiện, suy luận, quyết định và người chịu trách nhiệm.
- Bộ điều kiện phục hồi độ tin cậy trước khi cho máy trở lại mạng.

Cấu hình cơ sở tạo ra mốc để biết điều gì khác thường. Quy trình phản ứng giúp xử lý khác thường mà không biến việc khắc phục thành nguyên nhân gây mất dữ liệu hoặc mất chứng cứ.
