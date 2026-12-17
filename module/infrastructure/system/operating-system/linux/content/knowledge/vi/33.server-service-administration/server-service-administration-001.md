# Chuẩn bị Ubuntu Server, tài khoản vận hành và cấu hình nền

## Mục tiêu và phạm vi

Một máy chủ khởi động được chưa phải là một máy chủ sẵn sàng vận hành. Trước khi cài dịch vụ web, cơ sở dữ liệu hay chia sẻ tệp, cần trả lời được: ai được quản trị, truy cập bằng cách nào, địa chỉ nào ổn định, cập nhật ra sao và khôi phục thế nào khi cấu hình sai.

Sau bài này, người học có thể:

- Chuẩn bị bản cài Ubuntu Server và phương án cứu hộ trước khi thay đổi.
- Phân biệt tài khoản người vận hành, quyền quản trị và tài khoản chạy dịch vụ.
- Thiết lập một nền tối thiểu gồm định danh máy, đồng bộ giờ, cập nhật, SSH và tường lửa.
- Nghiệm thu bằng kết quả quan sát được, không chỉ bằng việc lệnh kết thúc mà không báo lỗi.

Bài dùng **Ubuntu Server 24.04 LTS** làm mốc thực hành, không hàm ý đây là bản mới nhất. Chỉ thực hiện trên máy được phép quản trị. Với ảnh cloud, máy đã triển khai hoặc bản Ubuntu khác, phải kiểm tra cơ chế cấp tài khoản, cấu hình mạng và dịch vụ thời gian thực tế trước khi áp dụng.

## 1. Quyết định trước khi cài

### 1.1. Chọn nền theo vòng đời vận hành

Ubuntu Server cung cấp nền cho các dịch vụ máy chủ; giao diện đồ họa không phải điều kiện để vận hành dịch vụ. Trong phòng lab, dùng máy ảo giúp mở console và quay lại trạng thái trước thay đổi. Trên máy vật lý, cần biết cách vào console trực tiếp hoặc bảng quản trị ngoài băng.

Không chọn bản phân phối chỉ vì quen một lệnh cài gói. Cần xét thời hạn hỗ trợ, khả năng khôi phục, nguồn gói, kinh nghiệm đội vận hành và yêu cầu của ứng dụng. Bài này giữ nguyên Ubuntu để tập trung vào quy trình nền, không thay kernel, thêm kho gói bên ngoài hay nâng cấp sang bản LTS khác trong cùng lượt chuẩn bị.

### 1.2. Hồ sơ đầu vào

| Hạng mục | Cần xác định trước | Rủi ro nếu bỏ qua |
|---|---|---|
| Quyền sở hữu | Người chịu trách nhiệm, mục đích, môi trường lab hay production | Không biết ai được phê duyệt thay đổi |
| Bộ cài | Kiến trúc CPU, phiên bản, nguồn ISO, kết quả xác minh | Cài nhầm kiến trúc hoặc dùng ảnh không đáng tin |
| Lưu trữ | Đĩa đích, dữ liệu cần giữ, dung lượng cho hệ điều hành và log | Xóa nhầm dữ liệu hoặc nhanh hết chỗ |
| Mạng quản trị | IP/prefix, gateway, DNS, nguồn truy cập SSH | Máy chạy nhưng người vận hành không tới được |
| Danh tính | Hostname, tài khoản cá nhân, chủ sở hữu khóa SSH | Dùng chung tài khoản, khó quy trách nhiệm |
| Cứu hộ | Console, bản sao cấu hình, bản sao dữ liệu độc lập | Một lỗi SSH khiến mất toàn bộ đường vào |
| Bảo trì | Cửa sổ cập nhật, kế hoạch khởi động lại, người nghiệm thu | Gián đoạn dịch vụ ngoài dự kiến |

Lấy ISO từ nguồn Ubuntu chính thức. Kiểm tra SHA-256 giúp phát hiện nội dung không khớp; xác minh chữ ký của danh sách checksum với khóa Ubuntu đã kiểm tra mới bổ sung bằng chứng về nguồn gốc. Không lấy một checksum không rõ nguồn rồi coi đó là xác minh tính xác thực. Xem [hướng dẫn xác minh bộ cài của Ubuntu](https://ubuntu.com/tutorials/how-to-verify-ubuntu).

### 1.3. Các điểm dừng trong trình cài

Quy trình tổng quát là chọn ngôn ngữ/bàn phím, thiết lập mạng và mirror, bố trí lưu trữ, tạo danh tính máy/người quản trị, chọn SSH và hoàn tất cài đặt. Trước khi xác nhận ghi lên đĩa, đối chiếu lại đĩa đích. Lựa chọn dùng toàn bộ đĩa chỉ phù hợp khi chắc chắn dữ liệu trên đĩa đó có thể bị xóa. Tham khảo [quy trình cài cơ bản chính thức](https://ubuntu.com/server/docs/tutorial/basic-installation/).

Đối với mã hóa đĩa, đừng chỉ hỏi “có bật không”. Cần biết ai giữ vật liệu khôi phục và máy sẽ được mở khóa thế nào sau khi mất điện. Đối với LVM, đừng nhầm dung lượng đĩa với dung lượng filesystem đã được cấp. Snapshot máy ảo thuận tiện cho lab nhưng không thay thế bản sao lưu độc lập khi máy chủ chứa dữ liệu cần giữ.

## 2. Thiết kế tài khoản vận hành

### 2.1. Ba vai trò khác nhau

| Vai trò | Mục đích | Quy tắc đề xuất |
|---|---|---|
| Người vận hành | Đăng nhập, xem trạng thái, thực hiện công việc được giao | Mỗi người một tài khoản và khóa riêng |
| Quản trị viên | Thay cấu hình hệ thống, cài gói, quản lý dịch vụ | Nâng quyền qua `sudo` khi cần |
| Tài khoản dịch vụ | Chạy tiến trình và sở hữu dữ liệu của ứng dụng | Không dùng để đăng nhập quản trị; không cấp `sudo` mặc định |

Trên Ubuntu, tài khoản tạo ban đầu qua trình cài thường thuộc nhóm `sudo`; mật khẩu đăng nhập trực tiếp của `root` bị vô hiệu hóa mặc định. Nhóm `sudo` thường mang quyền quản trị toàn hệ thống, không phải quyền “chỉ vận hành một dịch vụ”. Tạo người dùng bằng `adduser`, rồi chỉ cấp nhóm quản trị nếu công việc cần. Tham khảo [quản lý người dùng Ubuntu](https://ubuntu.com/server/docs/how-to/security/user-management/).

Không bật mật khẩu root chỉ để tiện đăng nhập. Không thêm `NOPASSWD: ALL` cho mọi người. Khi cần giới hạn lệnh sudo, phải thiết kế chính sách riêng và sửa bằng `visudo`, không sửa mù cú pháp sudoers.

Tài khoản dịch vụ nên do gói phần mềm tạo nếu gói đã có cơ chế đó. Không tự tạo trước một tên có thể xung đột với gói. Khóa mật khẩu người dùng cũng không tự động thu hồi mọi khóa SSH, phiên đang mở hay thông tin xác thực khác; quy trình thu hồi quyền cần xét từng đường truy cập.

### 2.2. SSH có hai loại danh tính

- **Khóa của người dùng:** chứng minh người đăng nhập có khóa riêng tương ứng với khóa công khai đã cho phép.
- **Host key của máy chủ:** giúp máy trạm nhận ra máy chủ đang kết nối.

Khóa riêng của người dùng ở máy trạm; chỉ khóa công khai được đưa vào `authorized_keys` trên máy chủ. Không sao chép khóa riêng sang máy chủ. Khi kết nối lần đầu, đối chiếu fingerprint host key qua console hoặc kênh tin cậy. Cảnh báo host key thay đổi cần được điều tra, không giải quyết bằng cách tắt kiểm tra danh tính máy chủ. Xem [tài liệu SSH client của OpenSSH](https://man.openbsd.org/ssh).

## 3. Cấu hình nền cần có bằng chứng

| Miền kiểm tra | Điều cần biết | Bằng chứng thường dùng |
|---|---|---|
| Hệ điều hành | Đúng bản cài, đúng kiến trúc và kernel đang chạy | `cat /etc/os-release`, `uname -r`, `uname -m` |
| Định danh | Tên máy ổn định, khớp hồ sơ | `hostnamectl`, kiểm tra phân giải tên |
| Lưu trữ | Root filesystem đủ chỗ, mount đúng | `lsblk -f`, `findmnt /`, `df -h`, `df -i` |
| Mạng | IP, đường đi, DNS hoạt động riêng rẽ | `ip -br address`, `ip route`, `resolvectl status` |
| Thời gian | Múi giờ có chủ ý, đồng hồ đã đồng bộ | `timedatectl status`, trạng thái dịch vụ NTP |
| Quyền truy cập | Người đúng đăng nhập và nâng quyền được | Phiên SSH mới, `id`, `sudo -l` |
| Phạm vi mở mạng | Chỉ mở đường truy cập cần thiết | `ss -lntup`, trạng thái firewall, thử kết nối mới |
| Bảo trì | Cập nhật có lịch và có theo dõi lỗi | Cấu hình APT, timer, log cập nhật |

### Mạng cấu hình không đồng nghĩa với mạng thực tế

`netplan get` cho góc nhìn YAML đã hợp nhất; `ip` và công cụ resolver cho trạng thái đang hoạt động. Một file YAML nhìn đúng không chứng minh gateway hay DNS có thể tới được. Không sửa trực tiếp cấu hình sinh trong `/run`; cũng không giả định mọi máy đều có cùng tên card hoặc cùng file `/etc/netplan/*.yaml`. Xem [tham chiếu netplan get](https://netplan.readthedocs.io/en/stable/netplan-get/).

Với máy cloud, cần xác định cloud-init hoặc nền tảng quản lý có đang sở hữu cấu hình mạng không. Với máy mới, có thể dùng DHCP reservation để IP ổn định mà không đổi card sang IP tĩnh. Nếu thực sự phải sửa Netplan, sao lưu và dùng `netplan generate` để phát hiện lỗi cấu hình trước, rồi `netplan try` với console sẵn sàng. Hết thời gian thử không thay cho việc kiểm tra lại cấu hình đã phục hồi. Xem [cơ chế thử và hoàn tác của Netplan](https://netplan.readthedocs.io/en/stable/netplan-try/).

### Múi giờ không phải đồng bộ giờ

Múi giờ chỉ quyết định cách hiển thị thời gian. NTP điều chỉnh đồng hồ. Chọn UTC giúp đối chiếu log nhiều máy dễ hơn; có thể chọn múi giờ địa phương nếu đội vận hành thống nhất. Cần kiểm tra dịch vụ thực tế: Ubuntu 24.04 thường dùng `systemd-timesyncd`, nhưng ảnh tùy biến có thể dùng `chrony`. Không cố chạy hai bộ đồng bộ song song. Xem [hướng dẫn thời gian của Ubuntu](https://ubuntu.com/server/docs/how-to/networking/timedatectl-and-timesyncd/).

## 4. Ví dụ xuyên suốt: chuẩn bị srv-lab-01

### 4.1. Đề bài và giả định

Chuẩn bị một VM mới trước khi triển khai dịch vụ ở bài sau. Đây là **một ca thực hành duy nhất**; các bước dưới đây nối tiếp nhau.

| Thuộc tính | Giá trị trong lab |
|---|---|
| Hệ điều hành | Ubuntu Server 24.04 LTS, cài mới từ ISO |
| Tài nguyên | 2 vCPU, RAM 4 GiB, đĩa ảo trống 40 GiB; đây là lựa chọn lab, không phải mức tối thiểu chính thức |
| Tên máy | `srv-lab-01` |
| Quản trị viên ban đầu | `minh`, tạo trong trình cài và có sudo |
| Người vận hành cần bổ sung | `lan`, được phép quản trị toàn máy trong bài lab |
| LAN lab | `192.168.56.0/24`, gateway/DNS `192.168.56.1` |
| Máy chủ | `192.168.56.20`, DHCP reservation đã được thiết lập theo MAC |
| Máy trạm quản trị | Ubuntu, `192.168.56.10`, IP ổn định, có OpenSSH client |
| Kết nối | Hai máy cùng LAN, không NAT giữa chúng; gateway có đường ra kho Ubuntu và nguồn NTP |
| Đường cứu hộ | Console VM đã thử đăng nhập được bằng tài khoản `minh` |
| Trạng thái đầu | Chưa có dịch vụ ứng dụng; UFW chưa bật và không có rule tùy chỉnh |

Địa chỉ trên chỉ là dữ kiện lab. Không sao chép chúng sang mạng thật. Nếu địa chỉ, nguồn truy cập hoặc trạng thái firewall không khớp, dừng trước bước bật UFW và xác định lại dữ kiện.

Trong trình cài, đặt hostname và tài khoản như bảng, để mạng nhận DHCP, chọn đúng đĩa ảo trống, cài OpenSSH Server và không chọn thêm ứng dụng máy chủ chưa cần thiết. Sau khi khởi động lại, tháo ISO. Các lệnh phía máy chủ ban đầu chạy trong console bằng `minh`; lệnh có nhãn máy trạm chạy trên máy trạm, không chạy nhầm trên server.

### 4.2. Bước 1: kiểm kê trước thay đổi

**Trên console máy chủ:**

```bash
cat /etc/os-release
uname -r
uname -m
hostnamectl
lsblk -f
findmnt /
df -h /
df -i /
ip -br address
ip route
resolvectl status
sudo netplan get
systemctl --failed --no-pager
```

Đối chiếu IP `192.168.56.20/24`, default route qua `192.168.56.1` và DNS do router lab cung cấp. Tên card phụ thuộc hypervisor, không phải điều kiện phải giống một tên mẫu.

Kiểm tra phân giải tên trước khi đổ lỗi cho APT:

```bash
getent ahosts archive.ubuntu.com
```

Nếu tổ chức dùng mirror riêng, kiểm tra chính tên mirror đó. Có IP không chứng minh DNS hoạt động; phân giải được tên cũng chưa chứng minh truy cập tới kho gói thành công. Mọi unit failed cần được giải thích, không chỉ xóa trạng thái lỗi để danh sách trống.

### 4.3. Bước 2: cập nhật gói và tạo bản sao cấu hình

```bash
sudo apt update
apt list --upgradable
sudo apt upgrade
sudo apt install openssh-server ufw unattended-upgrades
```

Đọc danh sách thay đổi và câu hỏi về cấu hình trước khi chấp nhận. `apt update` lấy chỉ mục; `apt upgrade` cập nhật gói, không chuyển sang bản Ubuntu kế tiếp. Không xóa lock APT khi một tác vụ cập nhật khác đang chạy. Xem [quản lý gói chính thức](https://ubuntu.com/server/docs/how-to/software/package-management/).

Sau khi các lệnh thành công, lưu trạng thái trước các chỉnh sửa nền:

```bash
BACKUP="/root/baseline-before-$(date +%Y%m%d-%H%M%S)"
sudo install -d -m 0700 "$BACKUP"
sudo cp -a /etc/ssh /etc/ufw /etc/apt/apt.conf.d "$BACKUP/"
printf '%s\n' "$BACKUP"
```

Ghi lại đường dẫn được in ra. Biến shell không tự chuyển sang phiên SSH khác. Thư mục này chứa cả dữ liệu nhạy cảm như SSH host private key, nên phải giữ riêng tư; không đính kèm toàn bộ khi nhờ hỗ trợ.

Nếu có `/var/run/reboot-required`, ghi nhận cần khởi động lại trong cửa sổ bảo trì. Không coi cập nhật kernel trên đĩa là đã đổi kernel đang chạy.

### 4.4. Bước 3: xác nhận hostname và thời gian

Nếu hostname đã đúng từ trình cài thì không cần đổi. Nếu chưa đúng:

```bash
sudo hostnamectl set-hostname srv-lab-01
sudoedit /etc/hosts
```

Trong `/etc/hosts`, giữ các dòng localhost/IPv6 có sẵn; nếu có mục `127.0.1.1` mang tên máy cũ thì thay phần tên đó thành `srv-lab-01`. Không ghi đè cả file bằng một dòng. `hostnamectl` đổi định danh trên máy nhưng không tự tạo bản ghi DNS cho máy khác. Xem [tham chiếu hostnamectl](https://www.freedesktop.org/software/systemd/man/latest/hostnamectl.html).

Lab chọn UTC. Sau khi xác nhận máy này dùng timesyncd:

```bash
sudo timedatectl set-timezone Etc/UTC
sudo timedatectl set-ntp true
timedatectl status
systemctl status systemd-timesyncd --no-pager
```

Chờ và kiểm tra đồng hồ đã đồng bộ. Nếu dịch vụ đang dùng là chrony, kiểm tra chrony thay vì cài timesyncd để “sửa” trạng thái không giống ví dụ.

### 4.5. Bước 4: tạo tài khoản Lan và chứng minh quyền

```bash
sudo adduser lan
sudo adduser lan sudo
id lan
getent passwd lan
```

Đặt mật khẩu riêng cho Lan, không ghi vào tài liệu lab. Trong ca này, Lan được cấp sudo toàn máy một cách có chủ ý. Quyền này không phù hợp với mọi nhân sự vận hành.

Việc `id lan` liệt kê nhóm `sudo` chưa đủ để nghiệm thu. Cần một phiên đăng nhập mới dưới danh tính Lan và thử nâng quyền tại bước tiếp theo. Không xóa hay khóa tài khoản Minh lúc chưa chứng minh được đường truy cập thay thế.

### 4.6. Bước 5: cài khóa công khai và thử SSH trước khi siết xác thực

**Trên máy trạm Ubuntu**, kiểm tra tên file chưa tồn tại trước khi tạo; không đồng ý ghi đè một khóa đang dùng:

```bash
mkdir -p ~/.ssh
chmod 700 ~/.ssh
ssh-keygen -t ed25519 -f ~/.ssh/srv-lab-01-lan -C "lan@srv-lab-01"
cat ~/.ssh/srv-lab-01-lan.pub
```

Đặt passphrase để bảo vệ khóa riêng. Sao chép **toàn bộ một dòng của file .pub**, không lấy file không có đuôi `.pub`.

**Trên console máy chủ**, tạo nơi lưu khóa công khai:

```bash
sudo install -d -m 0700 -o lan -g lan /home/lan/.ssh
sudoedit /home/lan/.ssh/authorized_keys
```

Dán dòng khóa công khai vừa tạo vào file. Nếu file đã có khóa hợp lệ, giữ chúng và thêm dòng mới, không xóa tùy tiện. Sau khi lưu:

```bash
sudo chown lan:lan /home/lan/.ssh/authorized_keys
sudo chmod 0600 /home/lan/.ssh/authorized_keys
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
sudo systemctl start ssh.service
```

Lưu fingerprint host key hiển thị trên console để đối chiếu. Việc cài OpenSSH, dùng khóa và kiểm tra quyền file được mô tả trong [hướng dẫn OpenSSH của Ubuntu](https://ubuntu.com/server/docs/how-to/security/openssh-server/).

**Từ máy trạm**, mở một terminal mới và kết nối bằng khóa vừa tạo:

```bash
ssh -o PreferredAuthentications=publickey -o IdentitiesOnly=yes -o ControlMaster=no -o ControlPath=none -i ~/.ssh/srv-lab-01-lan lan@192.168.56.20
```

Chỉ chấp nhận host key khi fingerprint khớp console. Các tùy chọn trên buộc thử xác thực bằng khóa và tránh dùng lại kết nối SSH chia sẻ cũ.

**Trong phiên SSH của Lan:**

```bash
whoami
id
sudo -k
sudo -l
sudo whoami
printf '%s\n' "$SSH_CONNECTION"
```

Kỳ vọng `whoami` là `lan`, lệnh cuối nâng quyền in `root`; sudo yêu cầu mật khẩu của Lan theo chính sách thông thường. `SSH_CONNECTION` phải cho thấy nguồn `192.168.56.10` và đích `192.168.56.20`, cổng đích 22. Hỏi passphrase khóa riêng ở máy trạm không phải hỏi mật khẩu tài khoản máy chủ.

### 4.7. Bước 6: chỉ sau khi khóa hoạt động mới tắt SSH bằng mật khẩu

Giữ console và phiên SSH đang hoạt động. Trong lab cài mới, kiểm tra các cấu hình SSH hiện có trước khi tạo file riêng:

```bash
sudo ls -l /etc/ssh/sshd_config.d/
sudoedit /etc/ssh/sshd_config.d/00-local-baseline.conf
```

Nội dung file mới:

```text
PermitRootLogin no
PubkeyAuthentication yes
PasswordAuthentication no
KbdInteractiveAuthentication no
```

Các tùy chọn này chặn đăng nhập SSH trực tiếp bằng root và hai cơ chế xác thực mật khẩu tương ứng; chúng không xóa mật khẩu dùng cho sudo hoặc console. Không áp dụng nguyên mẫu nếu hệ thống cần keyboard-interactive cho MFA. Ý nghĩa tùy chọn được định nghĩa trong [sshd_config của OpenSSH](https://man.openbsd.org/sshd_config).

Kiểm tra cú pháp và cấu hình hiệu lực cho kết nối của Lan:

```bash
sudo sshd -t
sudo sshd -T -C user=lan,host=192.168.56.10,addr=192.168.56.10 | grep -E '^(permitrootlogin|pubkeyauthentication|passwordauthentication|kbdinteractiveauthentication) '
```

Chỉ tiếp tục khi lần lượt thấy `no`, `yes`, `no`, `no` cho đúng tên tùy chọn. Đa số tùy chọn SSH lấy giá trị gặp đầu tiên, nên thêm file có tên “cuối cùng” không bảo đảm ghi đè; các khối `Match` cũng có thể làm kết quả khác theo kết nối. Không restart nếu kiểm tra lỗi.

```bash
sudo systemctl restart ssh.service
```

Mở **một phiên SSH mới** bằng đúng lệnh bước 5 và thử lại sudo. Phiên cũ còn dùng được không chứng minh cấu hình mới cho phép đăng nhập.

### 4.8. Bước 7: giới hạn đường quản trị bằng UFW

Chỉ thực hiện khi IP nguồn đã xác nhận là `192.168.56.10`. Kiểm tra trạng thái đầu:

```bash
sudo ufw status verbose
sudo ufw show added
```

Nếu có rule hoặc chính sách ngoài giả định lab, không reset để chạy tiếp. Cần xem xét chúng trước. Với VM mới đúng giả định:

```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow proto tcp from 192.168.56.10 to any port 22
sudo ufw enable
sudo ufw status verbose
```

Thêm rule cho SSH **trước khi bật** firewall. Thử lại một kết nối SSH hoàn toàn mới từ máy trạm. Không dùng việc phiên cũ chưa rớt làm bằng chứng. UFW quản lý firewall trên host; firewall của nhà cung cấp hoặc router vẫn có thể chặn trước đó. Xem [hướng dẫn UFW của Ubuntu](https://ubuntu.com/server/docs/how-to/security/firewalls/).

Không mở HTTP hay database khi chưa cài dịch vụ tương ứng. Khi triển khai trên môi trường có IPv6, kiểm tra cả chính sách IPv6; một rule IPv4 không đồng nghĩa đã thiết kế xong đường quản trị IPv6.

### 4.9. Bước 8: đặt chính sách cập nhật có kiểm chứng

Trong ca này: kiểm tra cập nhật hằng ngày, giữ nguồn cập nhật chuẩn của Ubuntu và **không tự khởi động lại**. Tạo drop-in mới, sau khi xác nhận file tên này chưa có:

```bash
sudoedit /etc/apt/apt.conf.d/52local-baseline
```

```text
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
Unattended-Upgrade::Automatic-Reboot "false";
```

Kiểm tra cấu hình hợp nhất, lịch thực thi và chạy thử:

```bash
apt-config dump | grep -E 'APT::Periodic::(Update-Package-Lists|Unattended-Upgrade)|Unattended-Upgrade::Automatic-Reboot'
systemctl list-timers 'apt-daily*' --all --no-pager
sudo unattended-upgrade --dry-run --debug
```

Không đổi Allowed-Origins để nhận mọi kho bên ngoài. Xem nguồn đang được cho phép trong đầu ra chạy thử và cấu hình hiện hữu. Kết quả “không có gói cần cập nhật” khác với lỗi truy cập kho. Timer có lịch cũng chưa chứng minh lần cài gần nhất đã thành công; cần theo dõi log ở `/var/log/unattended-upgrades/`. Xem [cập nhật tự động của Ubuntu](https://ubuntu.com/server/docs/how-to/software/automatic-updates/).

Chính sách trên không quản lý toàn bộ phần mềm cài thủ công hoặc vòng cập nhật của Snap. Nếu sau này cài dịch vụ bằng Snap, phải ghi riêng lịch refresh và tác động tới dịch vụ. Không biến bước chuẩn bị nền thành việc cài thêm nhiều hệ sinh thái gói không cần thiết.

### 4.10. Bước 9: nghiệm thu và khởi động lại có kiểm soát

**Trên máy chủ:**

```bash
hostnamectl
timedatectl status
df -h /
df -i /
sudo ss -lntup
systemctl status ssh.socket ssh.service --no-pager
systemctl --failed --no-pager
sudo journalctl -u ssh.service -b -n 30 --no-pager
sudo ufw status verbose
```

Đọc địa chỉ bind và tiến trình, không chỉ đếm cổng. Một listener chỉ trên loopback khác listener trên mọi địa chỉ. Với SSH dùng socket activation, cần đọc cả `ssh.socket` lẫn `ssh.service`; việc một service chưa chạy liên tục không tự động nghĩa là đường truy cập hỏng. `systemctl status` thể hiện trạng thái runtime, còn việc được bật cho lúc khởi động là một thuộc tính khác. Xem [tham chiếu systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Khi đã lưu công việc và xác nhận console sẵn sàng, trong lab thực hiện một lần khởi động lại để kiểm tra tính bền vững:

```bash
sudo reboot
```

Sau khi máy lên, mở kết nối SSH mới từ `192.168.56.10`, thử sudo, rồi kiểm tra lại IP, thời gian, UFW và unit failed. Nếu vừa cập nhật kernel, dùng `uname -r` đối chiếu kernel đang chạy. Trên production, việc reboot phải theo cửa sổ bảo trì đã thống nhất, không làm chỉ vì đang theo bài học.

## 5. Tự đối chiếu kết quả ví dụ

Không có một chuỗi phiên bản gói hay kernel cố định để chép vào đáp án. Các tiêu chí dưới đây mới là điều cần chứng minh:

| Tiêu chí đạt | Bằng chứng |
|---|---|
| Đúng máy, đúng nền | Hồ sơ ghi Ubuntu 24.04 LTS, `srv-lab-01`, kiến trúc và kernel thực tế |
| Mạng ổn định sau reboot | Nhận lại `192.168.56.20`, đúng route và DNS |
| Lan quản trị được | Phiên SSH mới bằng khóa thành công, `sudo whoami` in `root` |
| Không dùng mật khẩu cho SSH trong ca này | Cấu hình hiệu lực đúng; không đánh đồng với việc vô hiệu mật khẩu sudo |
| SSH chỉ mở cho máy quản trị theo chính sách lab | UFW active, rule nguồn `192.168.56.10`, không có rule allow rộng ngoài dự kiến |
| Thời gian tin cậy | UTC được chọn và đồng hồ đã đồng bộ, không chỉ NTP “active” |
| Cập nhật có kiểm soát | Cấu hình APT hiệu lực, timer và dry-run không có lỗi chưa xử lý |
| Có đường phục hồi | Console đã thử và đường dẫn bản sao cấu hình được lưu |
| Sẵn sàng cho dịch vụ kế tiếp | Không còn lỗi nền chưa giải thích; chưa mở thêm cổng ứng dụng |

Hồ sơ bàn giao nên ghi ngày thực hiện, người thực hiện, IP/MAC, nguồn cấp IP, phiên bản, tài khoản được cấp quyền, fingerprint host key, thay đổi cấu hình, kết quả kiểm tra, nơi giữ bản sao và lịch bảo trì. Không ghi mật khẩu, khóa riêng hay token vào biên bản.

## 6. Chẩn đoán và phục hồi khi chưa đạt

| Triệu chứng | Kiểm tra đầu tiên | Hướng xử lý |
|---|---|---|
| SSH timeout sau bật UFW | Console: rule UFW; IP nguồn thật; đường đi qua router | Sửa rule về đúng nguồn đã xác minh, không mở toàn Internet để thử |
| SSH báo connection refused | Listener cổng 22, `ssh.socket`, `ssh.service`, journal | Sửa lỗi cấu hình/dịch vụ; firewall allow không tự tạo listener |
| Public key bị từ chối | Đúng tên người dùng/khóa, owner và quyền của home/.ssh/file; log SSH | Sửa đúng vị trí khóa công khai, không nới quyền thành 777 |
| Lan không sudo được | Nhóm, phiên mới, `sudo -l` | Dùng Minh qua console kiểm tra cấp quyền, không sửa sudoers để bỏ mọi kiểm tra |
| APT không tới kho | IP, route, DNS, tên mirror và đồng hồ | Sửa nguyên nhân, không tắt kiểm tra chữ ký/TLS |
| Đồng hồ chưa đồng bộ | Dịch vụ đang sở hữu NTP, nguồn thời gian, log, mạng ra ngoài | Khôi phục nguồn NTP được phép, không chỉnh giờ thủ công để che lỗi |
| Reboot xong mất IP mong đợi | MAC/reservation, cấu hình mạng và bên sở hữu cấu hình | Sửa đúng nguồn cấu hình, không tạo nhiều file Netplan chồng chéo |

Nếu cấu hình SSH mới gây lỗi, dùng console và đưa **file drop-in mới của bài** ra ngoài thư mục được Include, kiểm tra `sshd -t`, rồi restart lại SSH. Chỉ hoàn tác phần mình vừa thay đổi; không thay cả thư mục SSH nếu chưa hiểu tác động tới host key và cấu hình có sẵn.

Nếu sai rule UFW, ưu tiên sửa rule đúng từ console. Chỉ tạm vô hiệu firewall để phục hồi khi đã kiểm soát được phạm vi mạng và có kế hoạch bật lại; không coi đó là trạng thái kết thúc.

Nếu cập nhật yêu cầu khởi động lại, đó là việc cần lên lịch và nghiệm thu, không phải lý do tắt cập nhật vô thời hạn. Một bản sao cấu hình không chứa trạng thái ứng dụng, cơ sở dữ liệu hoặc tất cả gói đã thay đổi, nên không được gọi là phương án phục hồi đầy đủ.

## 7. Điều cần nhớ

Chuẩn bị nền tốt là tạo ra **truy cập có trách nhiệm, trạng thái có thể kiểm chứng và thay đổi có thể phục hồi**. Giữ console, kiểm tra khóa và sudo bằng phiên mới trước khi siết SSH; mở đúng đường quản trị trước khi bật firewall; kiểm tra lại sau reboot. Chỉ khi nền đạt tiêu chí này mới bắt đầu triển khai dịch vụ máy chủ.
