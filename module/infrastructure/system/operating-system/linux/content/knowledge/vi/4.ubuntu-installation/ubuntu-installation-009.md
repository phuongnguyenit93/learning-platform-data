# Thiết lập mạng và OpenSSH trong trình cài Ubuntu Server

Hai lựa chọn trong trình cài Ubuntu Server quyết định phần lớn khả năng quản trị từ xa ở lần boot đầu: **cấu hình mạng của hệ đích** và **cài OpenSSH server cùng phương thức xác thực**. Máy có IP chưa chắc truy cập kho gói được; chọn cài SSH cũng chưa bảo đảm máy trạm có đường đi tới cổng SSH.

Bài học thuộc chương Cài đặt Ubuntu, tập trung các màn hình Network, Proxy, Mirror, Identity và SSH của Subiquity. Môi trường thực hành là một Server VM hoặc máy lab có console, đĩa cài riêng và kế hoạch địa chỉ đã được xác định. Phần phân vùng đã được chuẩn bị theo quy trình riêng; bài này không yêu cầu thay đổi storage để sửa lỗi mạng.

## 1. Tách ba mục tiêu ngay từ đầu

| Mục tiêu | Điều kiện | Bằng chứng cần có |
| --- | --- | --- |
| Installer truy cập nguồn cài/cập nhật | Link, địa chỉ, tuyến, DNS và proxy nếu có | Kiểm tra mirror và log truy cập kho |
| Ubuntu đã cài có cấu hình mạng đúng | Cấu hình được ghi cho hệ đích và áp dụng sau boot | IP, route, DNS thực tế sau cài |
| Máy trạm quản trị được bằng SSH | Đường mạng tới guest, listener SSH, danh tính và xác thực đúng | Đăng nhập đúng tài khoản vào đúng server |

Ba mục tiêu liên quan nhưng không đồng nhất. Installer có Internet qua NAT không có nghĩa máy khác trong LAN truy cập trực tiếp guest được. SSH từ host có thể hoạt động trong mạng host-only ngay cả khi guest không có Internet.

Cũng cần phân biệt **SSH để điều khiển installer đang chạy** với **SSH của Ubuntu sau cài đặt**. Chúng có tài khoản, thông tin xác thực và host key thuộc hai môi trường khác nhau.

## 2. Chuẩn bị phiếu mạng và truy cập

Trước khi khởi động installer, ghi:

```text
Tên máy / VM:
Bản Ubuntu và kiến trúc:
NIC dùng để quản trị, MAC hoặc tên trong cấu hình VM:
Mô hình mạng: NAT / host-only / bridged / mạng vật lý khác:
Cách cấp địa chỉ: DHCP / reservation / static:
Nếu static: subnet CIDR, IP, gateway, DNS, search domain:
Proxy và mirror nếu tổ chức yêu cầu:
Máy trạm sẽ kết nối qua IP guest hay cổng forwarding của host:
Tài khoản quản trị sẽ tạo:
Phương thức SSH: public key / mật khẩu lab ban đầu:
Cách mở console khi không có SSH:
```

Nếu dùng DHCP, vẫn phải biết DHCP thuộc mạng nào và cách tìm IP sau boot. Nếu dùng static, phải có địa chỉ được phép sử dụng, tránh trùng thiết bị khác và vùng cấp động không được dành riêng.

Không chọn một IP nhìn có vẻ “cùng dải” rồi tự nhận nó còn trống. Không thấy phản hồi ping không chứng minh địa chỉ chưa được sử dụng; quản lý địa chỉ cần dựa vào cấu hình lab hoặc thông tin của người quản trị mạng.

## 3. Nhận diện interface trên màn hình Network

Installer liệt kê các interface với tên, trạng thái và thông tin địa chỉ tùy môi trường. Tên như `enp0s3`, `ens33` hoặc `enp1s0` không cố định cho mọi máy.

Đối chiếu:

1. Số adapter đã gắn trong hypervisor hoặc máy thật.
2. MAC address của adapter quản trị.
3. Trạng thái link/cáp ảo.
4. Địa chỉ hiện có và cách cấp.
5. Vai trò dự kiến của từng interface.

Nếu có nhiều NIC, không cấu hình ngẫu nhiên interface đầu tiên. Một interface có link có thể nối mạng riêng không có gateway, trong khi interface khác phục vụ Internet hoặc quản trị.

Subiquity dùng Netplan để mô tả cấu hình mạng mà nó hỗ trợ, gồm những trường hợp như DHCP, địa chỉ tĩnh, VLAN và bond. Tên màn hình có thể đổi theo phiên bản; đối chiếu [hướng dẫn từng màn hình Subiquity](https://canonical-subiquity.readthedocs-hosted.com/en/latest/tutorial/screen-by-screen.html) khi thao tác.

### Khi không thấy interface mong đợi

Trong VM, kiểm tra adapter được bật, đúng loại thiết bị ảo và cáp ảo được kết nối. Trên máy thật, cần kiểm tra thiết bị/driver và phần cứng. Đừng bắt đầu bằng nhập IP tĩnh khi kernel còn chưa nhận diện NIC.

Nếu cần mạng VLAN hoặc bond mà chưa có dữ kiện về port, tag hoặc cấu hình switch, dừng ở việc thu thập thông tin. Tạo một bond không làm hai đường mạng bất kỳ tự trở thành cùng một kết nối hợp lệ.

## 4. Nhánh DHCP: cách khởi đầu phù hợp nhiều lab

Trong cấu hình IPv4 của NIC đúng, chọn phương thức Automatic/DHCP theo giao diện. Đợi installer nhận địa chỉ và kiểm tra thông tin được hiển thị.

DHCP có thể cung cấp địa chỉ, subnet, gateway, DNS và các tham số khác. Có địa chỉ nhưng thiếu một tham số cần thiết vẫn có thể làm truy cập kho hoặc tên máy thất bại.

### Dữ kiện cần ghi

| Dữ kiện | Ý nghĩa |
| --- | --- |
| IPv4 và prefix | Địa chỉ của guest trên interface này |
| Default route | Đường dùng cho đích không có route cụ thể hơn |
| DNS | Máy phân giải tên được cấu hình cho link hoặc hệ thống |
| MAC | Giúp đối chiếu NIC và cấu hình reservation nếu dùng |
| Phạm vi DHCP | Mạng/hypervisor cung cấp địa chỉ, không chỉ tên “DHCP” |

Một lease DHCP có thể thay đổi. Nếu cần địa chỉ ổn định trong lab dài hạn, có thể dùng DHCP reservation ở đúng hệ quản lý hoặc thiết kế static. Không đổi sang static giữa quá trình cài chỉ vì chưa ghi lại IP.

### NAT và đường vào từ máy trạm

Trong một số mô hình NAT, guest ra Internet được nhưng host phải dùng forwarding để SSH vào. Ví dụ nếu đã cấu hình host `127.0.0.1:2222` → guest TCP `22`, máy trạm là chính host sẽ dùng:

```bash
ssh -p 2222 labadmin@127.0.0.1
```

Đây là endpoint ở host, không phải IP cần nhập vào màn hình IPv4 của guest. Không cấu hình guest có IP `127.0.0.1` để thay cho địa chỉ NIC.

Mô hình NAT phụ thuộc hypervisor. Nếu host có route trực tiếp tới IP guest theo công cụ đang dùng, có thể kết nối theo IP đó thay vì tạo forwarding. Phải chọn một mô hình rõ và giữ nhất quán với phiếu lab.

## 5. Nhánh static: nhập theo kế hoạch mạng

### 5.1. Hiểu từng trường

| Trường thường gặp | Nội dung | Lỗi dễ mắc |
| --- | --- | --- |
| Subnet | Địa chỉ mạng kèm prefix, ví dụ `192.168.50.0/24` | Nhập IP host vào ô subnet |
| Address | Địa chỉ host, ví dụ `192.168.50.20` | Dùng địa chỉ mạng hoặc broadcast |
| Gateway | Router phục vụ tuyến mặc định nếu cần | Điền IP host hoặc DNS vào đây |
| Name servers | IP máy phân giải DNS, có thể nhiều giá trị theo UI | Dùng tên miền hoặc IP tùy ý không truy cập được |
| Search domains | Hậu tố tìm kiếm tên ngắn nếu tổ chức dùng | Nhầm với danh sách DNS server |

Giao diện có thể yêu cầu địa chỉ ở dạng IP riêng hoặc IP/prefix tùy bản. Đọc nhãn và trợ giúp thật, không ép một định dạng theo ảnh chụp của bản cũ.

### 5.2. Ca minh họa cho một mạng lab có router

Ca này là **dữ kiện giả định để điền và giải thích màn hình**, không phải thông số để copy vào mọi VM:

- Mạng lab: `192.168.50.0/24`.
- Router và default gateway: `192.168.50.1`.
- DNS nội bộ: `192.168.50.53`.
- IP đã được dành riêng cho server: `192.168.50.20`.
- IP máy trạm: `192.168.50.10`.
- Hai máy có kết nối lớp mạng phù hợp; DNS và router đã được chuẩn bị bởi môi trường lab.
- Không yêu cầu proxy hoặc search domain.

Các giá trị nhập theo UI tương ứng:

```text
IPv4 method: Manual
Subnet: 192.168.50.0/24
Address: 192.168.50.20
Gateway: 192.168.50.1
Name servers: 192.168.50.53
Search domains: để trống
```

Với `/24` trong ca này, `.0` là địa chỉ mạng và `.255` là broadcast, không dùng làm địa chỉ host thông thường. `.20` chỉ hợp lệ vì đề đã xác nhận được dành riêng; không thể suy nó luôn còn trống trong một mạng khác.

Địa chỉ private chỉ quy định loại không gian địa chỉ, không tự tạo router hay DNS. Nếu lab thật không có `192.168.50.53`, điền giá trị đó sẽ không làm máy phân giải tên được.

### 5.3. Mạng host-only không có router

Nếu mạng chỉ phục vụ host ↔ guest và không có đường ra ngoài, có thể không cần gateway trên interface đó. Đừng điền IP của host làm gateway trừ khi host đã được cấu hình thực sự để định tuyến theo thiết kế.

Một cấu hình hai NIC có thể dùng NAT/DHCP để truy cập kho và host-only để quản trị. Khi đó không tự đặt thêm default gateway trên NIC host-only chỉ để lấp ô trống. Nhiều default route không có kế hoạch có thể làm đường đi khó dự đoán hoặc DNS không theo mong muốn.

### 5.4. IPv6 là phần cấu hình riêng

Nếu môi trường sử dụng IPv6, phải xem địa chỉ, route và DNS tương ứng. Không coi địa chỉ IPv6 link-local là bằng chứng đã có kết nối IPv6 toàn mạng.

Bài minh họa chỉ tập trung IPv4; điều đó không yêu cầu tắt IPv6 toàn hệ thống. Chỉ thay cấu hình giao thức khi có mục tiêu và kế hoạch rõ.

## 6. Proxy và mirror: không thay gateway hoặc DNS

### 6.1. Proxy

Màn hình Proxy dùng khi mạng yêu cầu một proxy để truy cập nguồn phần mềm theo cơ chế được hỗ trợ. Nếu không có yêu cầu đó, để trống.

Một proxy URL sai không sửa được NIC mất link hoặc địa chỉ sai subnet. Nếu proxy có thông tin xác thực, dùng phương án do môi trường cung cấp và quản lý bí mật phù hợp; không chép mật khẩu vào ảnh chụp hoặc ghi chép lab công khai.

### 6.2. Mirror

Mirror là nguồn kho phần mềm, không phải DNS server. Chọn mirror chính thức hoặc mirror nội bộ được môi trường chỉ định và kiểm tra kết quả của installer.

Lỗi truy cập mirror có thể do:

- DNS không phân giải tên.
- Không có route tới đích hoặc cổng bị lọc.
- Proxy sai hoặc chưa có xác thực cần thiết.
- URL mirror sai hoặc mirror chưa đồng bộ.
- Đồng hồ hệ thống sai ảnh hưởng kiểm tra có yếu tố thời gian.

Không đổi ngẫu nhiên qua nhiều mirror khi vấn đề thực sự là thiếu gateway. Không tắt xác minh metadata kho để bỏ qua lỗi chữ ký trong khi cài.

### 6.3. Kiểm tra nhiều lớp thay vì chỉ ping

Nếu vào shell của installer bằng cơ chế được công cụ hỗ trợ, có thể đọc:

```bash
ip -brief address
ip route
resolvectl status
getent hosts archive.ubuntu.com
```

`resolvectl` chỉ có ý nghĩa khi dịch vụ liên quan đang được môi trường sử dụng; nếu không có lệnh hoặc không có resolver đó, đọc cấu hình DNS theo cách của installer. `getent` kiểm tra đường phân giải tên mà môi trường hiện tại sử dụng.

Ping có thể hữu ích nhưng ICMP bị chặn không có nghĩa HTTP/HTTPS hoặc SSH chắc chắn thất bại. Ngược lại, ping một IP thành công không chứng minh DNS và kho gói hoạt động.

Những lệnh trong shell phản ánh **môi trường cài đang chạy**. Một chỉnh sửa tạm bằng lệnh mạng không được mặc định là đã ghi vào hệ đích; quay lại UI và quy trình được hỗ trợ để giữ cấu hình bền vững.

## 7. Identity: tài khoản đích và hostname

Màn hình Identity tạo danh tính cho Ubuntu được cài:

- Tên hiển thị của người dùng.
- Hostname của server.
- Username để đăng nhập.
- Mật khẩu tài khoản theo quy trình installer.

Trong ví dụ có thể dùng hostname `ubuntu-lab-01` và username `labadmin`. Đây là giá trị mẫu, phải giữ nhất quán với thông tin SSH sau cài.

Hostname không tự đăng ký một DNS record mà mọi máy trạm biết. Sau cài, việc dùng `ssh labadmin@ubuntu-lab-01` đòi hỏi DNS, cơ chế phân giải cục bộ hoặc SSH alias được cấu hình; nếu chưa có, dùng IP hoặc endpoint forwarding đã xác định.

Tài khoản ban đầu thường được chuẩn bị làm quản trị viên qua `sudo`. Dùng public key cho SSH không có nghĩa mật khẩu tài khoản không còn vai trò, vì sudo và đăng nhập console có chính sách riêng. Không dùng mật khẩu mặc định hoặc ghi một mật khẩu mẫu vào tài liệu vận hành.

## 8. SSH Setup: chọn server và phương thức xác thực có chủ đích

### 8.1. Đánh dấu cài OpenSSH server

Chọn **Install OpenSSH server** nếu mục tiêu là quản trị từ máy trạm sau cài. OpenSSH client và server là hai vai trò: máy trạm tạo kết nối dùng client, server nhận kết nối cần thành phần server.

Không mặc định ảnh Server sau cài luôn có SSH sẵn chỉ vì installer hiện tại có thể cho phép điều khiển từ xa. Cấu hình mục tiêu cần được chọn và kiểm tra riêng. [Tài liệu OpenSSH của Ubuntu](https://ubuntu.com/os/docs/latest/how-to/security/ssh/openssh-server/) mô tả cách quản lý server sau khi hệ thống hoạt động.

### 8.2. Hai hướng xác thực ban đầu

| Hướng | Khi phù hợp | Điều phải chuẩn bị |
| --- | --- | --- |
| Public key từ đầu | Đã có cặp khóa ở máy trạm và có cơ chế nhập được hỗ trợ | Public key đúng, giữ private key ở client, kiểm tra fingerprint |
| Mật khẩu cho lab ban đầu | Chưa chuẩn bị key, có console và phạm vi truy cập lab được kiểm soát | Mật khẩu riêng, đường vào rõ, kế hoạch thêm key về sau |

Không chọn key-only nếu chưa có private key tương ứng để đăng nhập. Cũng không bật xác thực mật khẩu trên một server được mở rộng phạm vi mạng chỉ vì một bài hướng dẫn dùng nó trong lab loopback.

Trong UI hiện có thể có lựa chọn **Allow password authentication over SSH**. Việc import khóa có thể làm giá trị mặc định đổi; người học phải đọc trạng thái cuối, không dựa vào một ảnh chụp cũ.

### 8.3. Chuẩn bị public key ở máy trạm

Nếu chưa có key dành cho lab, tạo bằng OpenSSH client ở máy trạm sau khi kiểm tra tên tệp đích chưa tồn tại. Ví dụ Bash:

```bash
mkdir -p "$HOME/.ssh"
ssh-keygen -t ed25519 -f "$HOME/.ssh/id_ed25519_ubuntu_lab" -C 'ubuntu-lab'
ssh-keygen -lf "$HOME/.ssh/id_ed25519_ubuntu_lab.pub"
```

Trên Windows PowerShell, có thể dùng đường dẫn dưới `$env:USERPROFILE\.ssh` với cùng lệnh `ssh-keygen`. Không ghi đè khóa đang dùng. Private key là tệp không có `.pub` và cần được bảo vệ, không tải lên trang import public key hoặc đưa vào installer.

Fingerprint ở bước này thuộc **khóa người dùng**, giúp đối chiếu public key sẽ được phép đăng nhập. Nó khác host key định danh server ở lần kết nối sau.

### 8.4. Import từ GitHub hoặc Launchpad

Nếu UI hỗ trợ, chọn đúng dịch vụ và username của tài khoản đã có public key mà người học kiểm soát. Installer lấy các public key liên quan và có thể hiển thị danh sách fingerprint để xác nhận.

Đối chiếu với fingerprint ở máy trạm. Không nhập username của người khác để lấy “khóa mẫu”: các private key của tài khoản đó sẽ có thể đáp ứng phương thức xác thực được cấp cho server.

Nếu nhiều khóa được import, kiểm tra tất cả khóa được chấp nhận theo chính sách của lab. Việc biết một fingerprint trong danh sách không đủ để bỏ qua những khóa còn lại không nhận diện được.

[Tài liệu import khóa của Launchpad](https://ubuntu.com/docs/launchpad/user/how-to/import-ssh-keys/) mô tả việc đưa public key vào tài khoản. Tài khoản trên dịch vụ và username trên Ubuntu guest không cần có cùng tên; installer đưa khóa vào người dùng hệ đích theo cấu hình cài đặt.

Không bắt buộc tạo tài khoản công khai hoặc đưa key lên dịch vụ chỉ để hoàn thành một lab. Nếu chưa có đường import phù hợp, dùng phương án mật khẩu tạm trong mạng lab rồi thêm public key sau boot qua console/SSH theo quy trình tương ứng.

### 8.5. Trạng thái cuối phải tự nhất quán

Trước khi chuyển màn hình, cần trả lời được:

- OpenSSH server có được chọn cài không?
- Username đích là gì?
- Những public key nào được đưa vào tài khoản đó?
- Mật khẩu SSH có cho phép hay không?
- Máy trạm giữ private key tương ứng và có đường truy cập tới server không?

Nếu tắt mật khẩu mà không có key dùng được, người học có thể chỉ còn console để sửa quyền truy cập. Đây là lý do cần giữ console trong lần thiết lập đầu tiên.

## 9. SSH vào installer khác SSH vào hệ đã cài

Subiquity có thể cho phép kết nối SSH tới môi trường cài để điều khiển giao diện, chẳng hạn từ console có giới hạn hiển thị. Thông tin có thể được xem qua **Help → Help on SSH Access** theo phiên bản.

Không tự đoán tài khoản/mật khẩu. Dùng thông tin do chính boot installer đó cung cấp và xác minh fingerprint theo đường console. Tài liệu [Subiquity security overview](https://canonical-subiquity.readthedocs-hosted.com/en/latest/explanation/security-overview.html) giải thích tài khoản installer có quyền rất cao và thông tin truy cập của môi trường cài.

| Nội dung | SSH của installer | SSH của hệ đích |
| --- | --- | --- |
| Môi trường | Hệ đang chạy từ ISO/live | Ubuntu đã cài trên đĩa |
| Tài khoản | Do môi trường installer cung cấp | Tài khoản ở màn hình Identity hoặc provisioning |
| Khóa host | Thuộc môi trường cài hiện tại | Thuộc hệ thống đã cài |
| Mục đích | Điều khiển quá trình cài | Quản trị server sau boot |
| Quyền | Có thể tác động mạnh đến đĩa đích | Theo tài khoản, sudo và cấu hình hệ đích |

Sau reboot, cùng IP hoặc cổng host có thể trỏ sang một SSH server với danh tính mới. Nếu client cảnh báo host key khác, cần đối chiếu qua console hệ đích trước khi cập nhật bản ghi tin cậy; không tắt kiểm tra host key để làm cho quá trình liền mạch.

Mật khẩu tạm của installer không phải mật khẩu của `labadmin` sau cài. Không ghi nó thành thông tin truy cập cố định của server.

## 10. Hoàn tất cài và kiểm tra từ console hệ đích

Chờ installer hoàn thành các tác vụ cùng cập nhật được cấu hình, xem log nếu có lỗi. Tháo ISO theo hướng dẫn và boot từ đĩa đã cài.

Đăng nhập ở console bằng tài khoản đích. Trước hết xác nhận đang ở hệ đã cài:

```bash
hostnamectl
cat /etc/os-release
whoami
```

### 10.1. Địa chỉ, route và DNS

```bash
ip -brief address
ip route
resolvectl status
getent hosts archive.ubuntu.com
```

Đối chiếu với phiếu mạng. Với DHCP, đọc giá trị mới sau boot; không mặc định lease của installer được giữ nguyên. Với static, kiểm tra IP, prefix, route và DNS khớp kế hoạch.

Nếu môi trường host-only cố ý không có Internet, việc không phân giải/truy cập được kho bên ngoài phải được ghi đúng giới hạn, không tự đổi gateway cho bằng một ví dụ có router.

Có thể xem các tệp Netplan mà hệ tạo:

```bash
sudo ls -l /etc/netplan
```

Chọn đúng tệp YAML được liệt kê và đọc nội dung khi cần. Tên tệp phụ thuộc phiên bản và nguồn cấu hình; không mặc định mọi máy có `00-installer-config.yaml`. Một số YAML có thể chứa bí mật như thông tin Wi-Fi, nên không đưa nguyên vào báo cáo công khai.

Bài này chỉ đọc cấu hình đã sinh. Việc sửa Netplan sau cài cần quy trình riêng với console và phương án quay lại, nhất là khi đang quản trị qua chính kết nối sẽ bị thay đổi.

### 10.2. Gói và listener SSH

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${Status}\n' openssh-server
systemctl status ssh.service ssh.socket --no-pager
sudo ss -lntp 'sport = :22'
```

Một số phiên bản/cấu hình dùng socket activation, nên không chỉ nhìn service có đang chạy thường trực không. Đối chiếu unit socket cùng cổng lắng nghe. Một unit không tồn tại có thể là trạng thái đúng của cách đóng gói; cần xem unit nào được cấu hình thực sự.

Nếu chưa cài server do lựa chọn ban đầu bị bỏ qua và mạng/kho đã sẵn sàng, có thể cài từ console:

```bash
sudo apt update
sudo apt install openssh-server
```

Ghi nhận đây là thao tác bổ sung sau cài, không phải bằng chứng lựa chọn ban đầu đã đúng. Đọc kế hoạch gói và trạng thái hoàn thành trước bước kết nối.

### 10.3. Firewall

```bash
sudo ufw status verbose
```

Nếu đã bật firewall, xác định rule cho SSH theo nguồn/interface của lab. Không tắt toàn bộ firewall để kiểm tra và không bật cấu hình chặn từ xa khi chưa có console.

Với forwarding host:2222 → guest:22, guest nhận cổng 22. Cổng host không phải cổng cần nhập vào rule guest chỉ vì client dùng `-p 2222`.

## 11. Kết nối đầu tiên từ máy trạm

### 11.1. Xác minh host key của hệ đích

Qua console Ubuntu sau boot, đọc fingerprint public host key, ví dụ Ed25519:

```bash
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

Khi client hiển thị khóa cùng thuật toán, so toàn bộ fingerprint. Không nhầm nó với fingerprint public key người dùng import từ GitHub/Launchpad.

Nếu client chọn thuật toán host key khác, cần đọc public key đúng loại trên console để đối chiếu. Không sao chép private host key ra ngoài VM.

### 11.2. Chọn đúng endpoint

Với ca static đã được chuẩn bị trong mạng lab minh họa:

```bash
ssh labadmin@192.168.50.20
```

Với NAT forwarding từ chính host đã cấu hình:

```bash
ssh -p 2222 labadmin@127.0.0.1
```

Hai dòng thuộc hai mô hình khác nhau, không chạy như hai cách mặc định trên mọi mạng. Nếu dùng khóa riêng trên máy trạm Linux/macOS:

```bash
ssh -i "$HOME/.ssh/id_ed25519_ubuntu_lab" labadmin@192.168.50.20
```

Thay endpoint nếu dùng NAT. Trên Windows dùng đường dẫn key thật dưới hồ sơ người dùng. Không chuyển private key vào guest để “giúp server tìm khóa”; server cần public key được phép, còn client giữ private key.

### 11.3. Xác nhận sau đăng nhập

```bash
hostname
whoami
printf '%s\n' "$SSH_CONNECTION"
sudo -v
```

Phải thấy đúng hostname/tài khoản. NAT có thể làm địa chỉ client mà server nhìn thấy khác IP vật lý của máy trạm; ghi theo mô hình thật thay vì coi đây là lỗi xác thực.

Nếu đã cấu hình key-only, thử bằng một phiên mới và có thể dùng tùy chọn client chỉ cho public key để xác nhận không rơi về mật khẩu. Giữ console cho đến khi kết nối đã được kiểm tra và dùng được sau reboot.

## 12. Chẩn đoán lỗi tại đúng màn hình/lớp

| Hiện tượng | Nhánh kiểm tra | Bằng chứng cần lấy |
| --- | --- | --- |
| Installer không thấy NIC | Thiết bị, driver hoặc adapter ảo | Cấu hình VM, MAC, trạng thái thiết bị |
| DHCP không cấp IP | Link, mạng DHCP, VLAN, cáp ảo | Trạng thái link và cấu hình nền tảng |
| Có IP nhưng mirror lỗi | Route, DNS, proxy, mirror | Kết quả phân giải và thông báo kiểm tra mirror |
| Import key thất bại | Mạng và tài khoản nguồn | Dịch vụ/username đúng, có public key chưa |
| Có SSH installer nhưng sau boot không vào được | Hệ đích khác, IP/key/user hoặc gói SSH | Console hệ đích và thông số được cài |
| SSH timeout | Đường đến endpoint, port forwarding, filter | Địa chỉ/cổng thật, adapter và listener |
| SSH refused | Đích có từ chối hoặc không có listener phù hợp | Unit SSH, socket và cổng guest/host |
| SSH permission denied | Xác thực, username, key hoặc chính sách mật khẩu | Client verbose, public key và log SSH |
| Host key thay đổi | Đích khác, reinstall hoặc chuyển từ installer sang target | Fingerprint qua console và hồ sơ triển khai |

Trên guest:

```bash
journalctl -b -u ssh.service -u ssh.socket --no-pager
sudo /usr/sbin/sshd -t
```

`sshd -t` kiểm tra cấu hình server, không kiểm tra đường mạng hoặc quyền đăng nhập của mọi người dùng. Trên client có thể dùng `ssh -v` để xác định giai đoạn lỗi; tránh công khai dữ liệu nhạy cảm khi chia sẻ đầu ra.

Không sửa cùng lúc IP, DNS, cổng SSH và phương thức xác thực. Chọn một giả thuyết có bằng chứng, thay đổi có mục tiêu rồi kiểm tra lại. Nếu điều tra từ SSH, nhớ rằng thay mạng hoặc restart thành phần có thể làm mất chính phiên đang dùng.

## 13. Bài thực hành và phần tự đối chiếu

### Đề bài

Trên Server VM lab có console, chọn **một** mô hình:

- DHCP theo mạng ảo đã được chuẩn bị, có endpoint quản trị xác định.
- Static theo một bộ subnet/IP/gateway/DNS do lab thật cấp; không tự dùng ca `192.168.50.0/24` nếu mạng đó chưa tồn tại.

Trong installer, cấu hình Network, Proxy/Mirror theo môi trường, tạo Identity, chọn cài OpenSSH server và một phương thức xác thực phù hợp. Sau boot, xác minh IP, route, DNS, listener và host key, rồi đăng nhập từ máy trạm.

Ghi lại các giá trị nhập ở installer và trạng thái sau boot. Không yêu cầu chúng giống byte-for-byte mọi tệp YAML của phiên bản khác; yêu cầu hành vi và cấu hình hiệu lực khớp kế hoạch.

### Mẫu nghiệm thu

| Nội dung | Kết quả cần ghi |
| --- | --- |
| Interface quản trị | Tên, MAC và mode mạng |
| Địa chỉ | DHCP hoặc static, IP/prefix thực tế sau boot |
| Route | Default gateway nếu thiết kế có; lý do không có nếu mạng riêng |
| DNS | Resolver thực dùng và kết quả phân giải cần thiết |
| Kho/proxy | Kết quả truy cập phù hợp môi trường |
| Identity | Hostname và username đích |
| SSH setup | Gói server, public key đã chấp nhận, chính sách mật khẩu |
| Endpoint | IP guest:22 hoặc host/cổng forwarding cụ thể |
| Danh tính server | Fingerprint host key được đối chiếu qua console |
| Kết nối | Đúng user, đúng hostname và sudo dùng được theo yêu cầu |
| Khôi phục | Console còn dùng được, biết cấu hình nào cần xem khi mất SSH |

### Câu hỏi tự kiểm tra

1. **DHCP thành công có chứng minh Internet và SSH từ mọi máy đều dùng được không?** Không. Cần route, DNS và đường truy cập vào guest phù hợp.
2. **IP máy trạm có nên tự được điền làm gateway trên host-only không?** Không, trừ khi nó thực sự được cấu hình định tuyến theo thiết kế.
3. **Import public key có đồng nghĩa tài khoản không cần mật khẩu sudo không?** Không. Xác thực SSH và chính sách sudo là các vấn đề khác nhau.
4. **Fingerprint ở màn hình import key và fingerprint SSH server có cùng đối tượng không?** Không. Một cái thuộc khóa người dùng, một cái định danh host.
5. **SSH vào installer được có bảo đảm OpenSSH server được cài trong hệ đích không?** Không. Cần chọn và xác minh riêng.
6. **Lỗi phân giải tên kho có nên sửa bằng bật xác thực mật khẩu SSH không?** Không. Hai vấn đề thuộc những lớp khác nhau.
7. **Nếu IP sau boot thay đổi trong DHCP, cần làm gì trước khi kết nối?** Xác định địa chỉ hiện tại qua console/hệ cấp địa chỉ và đối chiếu đúng danh tính server.

Một lần cài Server sẵn sàng quản trị từ xa cần cả mạng đúng, OpenSSH đúng và danh tính được kiểm chứng. Khi các giá trị được ghi và đối chiếu sau boot, người học có thể tiếp tục quản lý gói, Netplan và nâng cấp Ubuntu mà vẫn có đường khôi phục nếu kết nối gặp lỗi.