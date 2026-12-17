# Tạo cấu hình chuẩn và danh sách kiểm tra bàn giao máy mới

Cài Ubuntu xong và đăng nhập được mới chứng minh một phần hệ thống hoạt động. Để bàn giao, người nhận còn cần biết máy dùng vào việc gì, cấu hình nào được kỳ vọng, cách truy cập, ai chịu trách nhiệm cập nhật và làm thế nào phục hồi nếu có lỗi.

Bài học thuộc chương Cài đặt Ubuntu. Mục tiêu là tạo một **cấu hình chuẩn theo vai trò**, kiểm tra cấu hình thật bằng bằng chứng và lập hồ sơ bàn giao có thể dùng được. Ubuntu Desktop và Server cùng dùng các nguyên tắc này, nhưng không cần cùng một tập gói hoặc cùng mọi dịch vụ. Bài áp dụng cho máy trạm và máy chủ mới cài; các thao tác thay đổi phải được thực hiện trên môi trường lab hoặc máy đã được giao chuẩn bị.

## 1. Cấu hình chuẩn là trạng thái mong muốn có thể kiểm tra

Một cấu hình chuẩn — baseline — mô tả hệ thống phải đạt trạng thái nào cho một vai trò, kèm cách xác minh và người chịu trách nhiệm. Nó không chỉ là danh sách lệnh đã chạy.

So sánh hai cách ghi:

```text
Chưa đủ: Đã cài SSH, đã cập nhật, mạng tốt.

Có thể kiểm tra:
- Server dùng Ubuntu LTS và kiến trúc nằm trong danh sách đã chọn.
- Tài khoản vận hành đăng nhập SSH được từ mạng quản trị.
- Endpoint và fingerprint host key được ghi trong hồ sơ.
- Cập nhật APT hoàn tất lúc được ghi nhận, không còn giao dịch dang dở.
- Chính sách cập nhật, reboot và người theo dõi đã được xác định.
```

Cách thứ hai có trạng thái, điều kiện và bằng chứng. Nó giúp người nhận tự kiểm tra thay vì phải tin một câu “đã cấu hình xong”.

### Bốn phần của mỗi mục chuẩn

| Phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Giá trị mong muốn | Máy phải ở trạng thái nào? | Hostname `ubuntu-lab-01` |
| Cách kiểm tra | Quan sát hoặc tác vụ nào chứng minh? | `hostnamectl --static` |
| Bằng chứng | Kết quả được giữ lại cùng thời điểm nào? | Đầu ra và ngày kiểm tra |
| Trách nhiệm | Ai xử lý khi lệch chuẩn hoặc sau bàn giao? | Người vận hành lab |

Một lệnh không có đầu ra chưa chắc là PASS. Một lệnh có mã thoát thành công cũng chưa chắc chứng minh yêu cầu nghiệp vụ: service active không đồng nghĩa endpoint trả dữ liệu đúng.

## 2. Chia cấu hình theo phần chung và vai trò

### 2.1. Phần chung cho máy Ubuntu mới

- Danh tính, phiên bản phát hành, kiến trúc và nguồn ảnh cài đặt.
- CPU/RAM/lưu trữ cùng sơ đồ boot/filesystem phù hợp.
- Tài khoản sử dụng, quyền quản trị và phương thức truy cập.
- Mạng, DNS và đồng bộ thời gian theo môi trường.
- Nguồn phần mềm, cập nhật và lịch bảo trì.
- Dịch vụ/cổng được phép cho vai trò.
- Log, theo dõi, sao lưu và khả năng phục hồi theo nhu cầu.
- Hồ sơ cấu hình, ngoại lệ và người tiếp nhận.

Đây là nhóm thông tin chung, không yêu cầu cài một công cụ cho mọi máy. Ví dụ, Desktop cá nhân không cần mở SSH chỉ vì baseline Server có mục đó.

### 2.2. Phần riêng cho Desktop

Cần kiểm tra công việc người dùng thật: bộ gõ, font, ứng dụng, âm thanh, camera, Wi-Fi, màn hình ngoài, sleep/resume và kết nối tới tài nguyên cần thiết. Với thiết bị không tồn tại trên máy, đánh dấu không áp dụng và ghi lý do.

Một Desktop vào được màn hình đăng nhập nhưng chưa kiểm tra ứng dụng bắt buộc vẫn chưa đủ bằng chứng bàn giao cho công việc đó.

### 2.3. Phần riêng cho Server

Cần thêm vai trò ứng dụng, cấu hình service, endpoint quản trị, cơ chế khởi động, dữ liệu, log, giám sát và quy trình phục hồi. Cần biết workload hoạt động sau reboot mà không phụ thuộc phiên đăng nhập của người cài.

Một server nền mới cài chưa có ứng dụng cũng có thể bàn giao ở **phạm vi nền hệ điều hành**. Hồ sơ phải nói rõ phạm vi đó, không đánh dấu kiểm thử API/database đã đạt khi chưa triển khai workload.

### 2.4. Có phiên bản cho baseline

Đặt một mã và phiên bản, chẳng hạn `ubuntu-server-lab/v1`. Ghi ngày hiệu lực, phạm vi Ubuntu hỗ trợ và lý do thay đổi giữa các phiên bản.

Baseline có thể thay khi bản Ubuntu, kernel, chính sách gói hoặc workload thay. Không cố giữ một danh sách package cũ vô thời hạn chỉ để trông “giống máy chuẩn”. Trạng thái cần tái tạo là trạng thái còn được duy trì và đã được kiểm chứng cho công việc.

## 3. Mẫu cấu hình chuẩn cho một Server lab

Mẫu sau là **dữ liệu minh họa để người học điền**, không phải tệp autoinstall, playbook hay cấu hình để chạy trực tiếp. Không chứa mật khẩu hoặc private key.

```yaml
baseline_id: ubuntu-server-lab/v1
scope: operating-system-base
machine_name: ubuntu-lab-01
role: learning-server
os:
  distribution: Ubuntu Server
  release: 'dien-phien-ban-da-chon'
  architecture: amd64
access:
  administrator: labadmin
  method: ssh-public-key
  endpoint: 'dien-dia-chi-va-cong-thuc'
  recovery: hypervisor-console
network:
  address_source: dhcp-reservation
  expected_dns: 'dien-DNS-cua-moi-truong'
time:
  timezone: UTC
  synchronization: required
software:
  apt_sources: ubuntu-release-and-approved-sources
  snap_policy: only-required-snaps
  release_upgrade: planned-separately
operations:
  update_owner: 'dien-nguoi-phu-trach'
  reboot_window: 'dien-khoang-bao-tri'
  backup_scope: 'dien-du-lieu-can-giu'
  restore_evidence: 'dien-ma-hoac-ngay-thu-khoi-phuc'
```

`amd64`, UTC hay SSH key trong mẫu không phải chuẩn bắt buộc cho mọi máy. Nếu dùng ARM64, múi giờ khác hoặc một mô hình mạng khác, chọn giá trị thật và nêu lý do. Không sao chép endpoint NAT của một VM sang server vật lý.

Mẫu tập trung các quyết định cần biết. Những chi tiết như danh sách gói và cấu hình hiệu lực nằm trong phần bằng chứng hoặc hệ quản lý cấu hình, tránh chép bí mật vào một hồ sơ bàn giao chung.

## 4. Hoàn thiện cấu hình trước khi chụp bằng chứng

Một quy trình hợp lý là:

1. Chốt vai trò và giá trị mong muốn.
2. Áp cấu hình bằng phương thức phù hợp, giữ nguồn cấu hình có thể xem lại.
3. Hoàn tất các cập nhật theo chính sách, xử lý giao dịch gói dang dở nếu có.
4. Reboot có chủ đích khi cần và kiểm tra lại trạng thái sau boot.
5. Thực hiện các kiểm thử chức năng đại diện.
6. Ghi bằng chứng, ngoại lệ và thông tin vận hành.
7. Để người nhận thực hiện các bước truy cập/kiểm tra thuộc trách nhiệm của họ.

Nếu còn thay đổi cấu hình sau khi đã thu bằng chứng, chạy lại các kiểm tra bị ảnh hưởng. Không giữ kết quả cũ của mạng hoặc SSH rồi bàn giao sau khi đã đổi endpoint.

### Quản lý thay đổi có thể giải thích được

Ghi lại thay đổi cục bộ so với bản cài ban đầu: gói thêm, nguồn kho, tệp cấu hình và mục đích. Có thể lưu cấu hình không có bí mật trong công cụ quản lý phiên bản hoặc hệ tự động hóa phù hợp.

Một snapshot hoặc ảnh đĩa giúp khôi phục một trạng thái nhưng không thay tài liệu giải thích nó. Ngược lại, danh sách gói chưa đủ khôi phục mọi cấu hình, secret và dữ liệu của máy.

Không đưa một script “chuẩn hóa” lên máy rồi đánh dấu đạt chỉ vì script kết thúc. Phải kiểm tra trạng thái hiệu lực và hành vi cần bàn giao.

## 5. Kiểm tra danh tính, phiên bản và boot

Trên máy đích:

```bash
hostnamectl
cat /etc/os-release
uname -r
uname -m
```

Ghi phiên bản Ubuntu, kiến trúc và kernel đang chạy. Danh sách kernel đã cài có thể khác kernel đang chạy; nếu vừa cập nhật kernel mà chưa reboot, phải ghi trạng thái đó thay vì coi phiên bản trên đĩa là phiên bản đang dùng.

Danh tính hồ sơ cần có thêm mã tài sản hoặc VM ID nếu môi trường sử dụng. Hostname dễ đọc chưa chắc duy nhất trong cả tổ chức, và hostname cũng không tự tạo DNS record.

### Kiểm tra lưu trữ

```bash
lsblk -o NAME,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS
findmnt --target /
df -hT
swapon --show
```

Đối chiếu filesystem và dung lượng với mục tiêu. Nếu có UEFI và ESP, kiểm tra mount `/boot/efi` theo bố cục thật. Nếu dùng LVM, ghi các lớp và dung lượng chưa cấp phát; không đánh dấu “mất đĩa” chỉ vì filesystem `/` nhỏ hơn toàn bộ thiết bị.

Không đặt một ngưỡng trống cố định cho mọi vai trò. Ví dụ một lab cần đủ chỗ để cập nhật và giữ kết quả; server có database phải tính theo tăng trưởng dữ liệu. Hồ sơ cần ghi ngưỡng theo dõi và người xử lý khi tới ngưỡng.

### Kiểm tra lần reboot cuối của nghiệm thu

Lưu công việc và chỉ reboot trong phạm vi được phép của máy mới chuẩn bị. Sau reboot, xác nhận boot từ đĩa đích, các filesystem cần thiết mount được, quản trị từ xa và workload hoạt động.

Nếu boot cần nhập passphrase, người nhận phải biết đường console và nơi giữ vật liệu phục hồi theo chính sách. Không ghi passphrase vào báo cáo thông thường chỉ để “đủ thông tin”.

## 6. Kiểm tra tài khoản và quyền quản trị

Dùng tài khoản sẽ được bàn giao, không chỉ tài khoản của người cài:

```bash
whoami
id
sudo -l
```

Kiểm tra tài khoản thường dùng đúng quyền cần thiết. [Tài liệu quản lý người dùng Ubuntu](https://ubuntu.com/server/docs/security-users/) mô tả vai trò nhóm `sudo` và quản lý tài khoản.

Danh sách bàn giao cần phân biệt:

- Người sử dụng máy hoặc ứng dụng.
- Tài khoản vận hành có quyền quản trị.
- Tài khoản dịch vụ.
- Tài khoản khẩn cấp hoặc tài khoản tạm của người cài, nếu có.

Không yêu cầu mọi tài khoản đều thuộc nhóm sudo. Cũng không xóa tất cả tài khoản không nhận ra, vì nhiều tài khoản hệ thống phục vụ gói và service.

### Kiểm tra bằng người nhận

Với Server, người nhận cần thử một phiên SSH mới từ đúng mạng quản trị, đúng tài khoản và khóa của họ. Có thể giữ phiên hiện tại/console làm đường phục hồi đến khi thử xong.

Với Desktop, người nhận cần vào được phiên làm việc và truy cập dữ liệu/ứng dụng trong phạm vi bàn giao. Một lần đăng nhập của quản trị viên không xác nhận tài khoản người dùng cuối đã được chuẩn bị đúng.

Tài khoản tạm chỉ được thu hồi sau khi tài khoản chính và phương án phục hồi đã được kiểm chứng theo kế hoạch. Ghi việc thu hồi vào kết quả bàn giao; không để mật khẩu tạm trở thành thông tin truy cập cố định không có người chịu trách nhiệm.

## 7. Kiểm tra mạng, DNS và thời gian

```bash
ip -brief address
ip route
timedatectl status
```

Nếu máy dùng systemd-resolved và lệnh có sẵn:

```bash
resolvectl status
```

Chọn một tên thật mà máy phải phân giải được, rồi kiểm tra:

```bash
getent hosts TEN_CAN_PHAN_GIAI
```

`TEN_CAN_PHAN_GIAI` là placeholder cần thay; không coi việc phân giải một tên công khai bất kỳ là đủ cho DNS nội bộ mà workload dùng.

### Tiêu chí cần giữ riêng

| Thành phần | Kiểm tra phù hợp |
| --- | --- |
| Địa chỉ | Đúng interface, IP/prefix và phương thức DHCP/static |
| Route | Có đường tới các mạng cần dùng, default route theo thiết kế |
| DNS | Phân giải đúng các tên công việc cần |
| Endpoint quản trị | Máy trạm đúng phạm vi kết nối được tới IP/cổng dự kiến |
| Thời gian | Múi giờ theo quy ước, đồng bộ thời gian hoạt động theo dịch vụ được chọn |

Đặt timezone đúng không đồng nghĩa đồng hồ đã được đồng bộ. Nếu môi trường dùng Chrony hoặc cơ chế khác, đọc trạng thái của dịch vụ đó thay vì chỉ suy từ một trường của `timedatectl`.

Không sao chép IP, MAC hoặc cấu hình DNS của máy mẫu sang mọi máy. Baseline nên mô tả quy tắc cấp địa chỉ, còn hồ sơ từng máy lưu giá trị riêng. Với VM NAT, ghi cả cổng forwarding trên host; chỉ IP guest chưa đủ để người nhận tái hiện kết nối.

## 8. Kiểm tra nguồn phần mềm và chính sách cập nhật

### 8.1. APT và trạng thái gói

Có thể đọc trạng thái nhất quán của dpkg:

```bash
dpkg --audit
```

Không có đầu ra thường cho biết không phát hiện vấn đề thuộc phạm vi kiểm tra này, nhưng chưa chứng minh mọi ứng dụng chạy đúng. Nếu có gói unpacked/chưa cấu hình hoặc lỗi giao dịch, phải xử lý và kiểm tra lại trước khi kết luận nền phần mềm hoàn tất.

Sau khi đồng bộ metadata theo quy trình được phép:

```bash
sudo apt update
apt list --upgradable
```

`apt update` làm mới metadata, không tự cài bản cập nhật. Danh sách gói có thể thay đổi sau thời điểm kiểm tra, chịu ảnh hưởng phasing, hold và nguồn được cấu hình. Mục bàn giao nên ghi **thời điểm và kết quả cập nhật**, không hứa máy sẽ mãi không có gói chờ nâng.

Để quan sát kế hoạch giao dịch mà chưa thực hiện:

```bash
apt-get --simulate upgrade
apt-mark showhold
```

Mô phỏng không phải giao dịch thật và có thể không phản ánh đầy đủ mọi điều kiện khi chạy với quyền quản trị. Các gói bị giữ lại cần lý do và người theo dõi; không dùng hold không thời hạn như cách bỏ qua một lỗi nâng cấp.

### 8.2. Nguồn APT và gói bên ngoài

Ghi những nguồn được phê duyệt cùng mục đích và chủ sở hữu. Đường dẫn cấu hình có thể là `/etc/apt/sources.list` hoặc các tệp trong `/etc/apt/sources.list.d`, tùy bản phát hành/cách cài.

Không đưa nguyên URL có credential hoặc token vào báo cáo chia sẻ rộng. Nếu có kho nội bộ cần bí mật, bàn giao tham chiếu tới nơi quản lý bí mật và cách cấp quyền thay vì nội dung bí mật.

Không xóa hoặc đổi tên suite chỉ để làm cho kết quả giống baseline khác phiên bản. Nguồn gói phải khớp bản Ubuntu thực tế.

### 8.3. Snap và các kênh phần mềm khác

Nếu máy sử dụng Snap:

```bash
snap list
snap refresh --time
```

Ghi các snap cần thiết, kênh theo dõi và chính sách refresh. APT không cập nhật toàn bộ ứng dụng Snap. Flatpak, AppImage, container hoặc môi trường ngôn ngữ cũng có vòng đời riêng nếu được dùng.

Danh sách gói đã cài hỗ trợ kiểm kê; nó không thay cho thông tin nguồn và cách cập nhật. Cùng tên ứng dụng có thể tồn tại dưới nhiều cách đóng gói với dữ liệu/cấu hình riêng.

### 8.4. Cập nhật tự động và reboot

Ubuntu có cơ chế `unattended-upgrades` và các cấu hình liên quan. Phải đọc trạng thái hiệu lực của máy: nguồn nào được cập nhật, thời điểm nào, ai theo dõi lỗi và reboot được thực hiện ra sao. Không suy rằng cài gói `unattended-upgrades` là mọi nguồn bên thứ ba đều được cập nhật tự động. [Tài liệu Automatic updates](https://ubuntu.com/server/docs/how-to/software/automatic-updates/) mô tả các quyết định này.

Có thể xem thông báo reboot nếu môi trường tạo tệp đó:

```bash
if [ -e /run/reboot-required ]; then
    cat /run/reboot-required
else
    printf '%s\n' 'No reboot-required marker present'
fi
```

Không có marker không chứng minh không bao giờ cần reboot để đạt yêu cầu của một sản phẩm. Cần kết hợp lịch sử cập nhật, trạng thái kernel, dịch vụ và kiểm tra sau boot.

Lịch nâng cấp LTS phải được ghi riêng với cập nhật gói hằng ngày. Bàn giao một máy LTS không có nghĩa được bỏ qua ngày hết bảo trì; đối chiếu [vòng đời Ubuntu](https://ubuntu.com/about/release-cycle) và phạm vi hỗ trợ của các nguồn đang dùng.

## 9. Dịch vụ, cổng và log phải khớp vai trò

### 9.1. Đọc trạng thái thật

```bash
systemctl --failed --no-pager
systemctl list-unit-files --state=enabled --no-pager
sudo ss -lntup
```

Không yêu cầu người học xóa hoặc disable mọi unit chưa biết. Danh sách enabled chỉ là một góc nhìn: socket, timer, dependency và nhiều loại activation khác có thể làm thành phần hoạt động dù không hiện như một service enabled truyền thống.

Với mỗi cổng đang lắng nghe, cần giải thích chương trình, địa chỉ bind và vai trò. Cổng bind loopback có phạm vi khác cổng bind mọi interface. Chỉ đọc `ss` trên máy không chứng minh cổng truy cập được hay bị chặn từ mọi mạng khác.

Nếu sử dụng UFW:

```bash
sudo ufw status verbose
```

UFW inactive không tự chứng minh máy không có bất kỳ lớp lọc nào: có thể còn firewall nền tảng, nftables hoặc lớp mạng bên ngoài. Ngược lại, UFW active cũng chưa chứng minh mọi luồng ứng dụng/container đã được giới hạn đúng. Bàn giao phải mô tả **cơ chế thực tế được dùng**, không chỉ một nhãn “firewall bật”. [Hướng dẫn firewall Ubuntu](https://ubuntu.com/server/docs/security-firewall/) là tài liệu đối chiếu cơ bản.

### 9.2. Kiểm thử chức năng

Một service mẫu như `training-api.service` cần được thay bằng service thật:

```bash
systemctl status training-api.service --no-pager
journalctl -b -u training-api.service --no-pager -n 50
```

Sau đó kiểm tra một tác vụ đại diện từ đúng phía client. Với API, đó có thể là một request thử trên dữ liệu lab; với dịch vụ tệp, là đọc/ghi tệp mẫu theo quyền cần có. Không dùng dữ liệu nghiệp vụ thật để tạo một kiểm thử không có phương án dọn và khôi phục.

Kết quả active của systemd và một đoạn log không lỗi là bằng chứng hỗ trợ, chưa thay tác vụ chức năng. Ngược lại, một request thành công chưa chứng minh log, restart và backup đều đã sẵn sàng.

### 9.3. Log phải có đường tìm và thời gian giữ

Ghi log nằm ở journal, tệp cục bộ hay hệ thu tập trung; ai có quyền xem và thời gian lưu dự kiến. Nếu cần log qua reboot, kiểm tra môi trường thực sự giữ dữ liệu đó, không chỉ thấy `journalctl` đọc được trong boot hiện tại.

Không yêu cầu báo cáo bàn giao chứa toàn bộ log. Chọn kết quả liên quan và tham chiếu nơi giữ; log có thể chứa dữ liệu nhạy cảm, địa chỉ hoặc thông tin người dùng cần quản lý phạm vi truy cập.

## 10. Backup và kiểm tra phục hồi theo phạm vi dữ liệu

Máy mới có thể chưa có dữ liệu ứng dụng, nhưng vẫn cần biết những gì phải giữ sau khi sử dụng: tài liệu người dùng, cấu hình, dữ liệu database, secret và trạng thái dịch vụ.

Một mục backup có thể kiểm tra phải ghi:

| Nội dung | Câu hỏi cần có đáp án |
| --- | --- |
| Phạm vi | Những đường dẫn/dữ liệu nào được giữ, những gì bị loại trừ? |
| Điểm đến | Bản sao nằm ở đâu, có độc lập với thiết bị nguồn không? |
| Lịch chạy | Khi nào chạy và ai nhận biết lần chạy lỗi? |
| Quyền/mã hóa | Ai đọc được bản sao và cách quản lý vật liệu giải mã? |
| Phục hồi | Đã thử lấy lại dữ liệu hoặc dựng lại dịch vụ bằng cách nào? |
| Mục tiêu | Chấp nhận mất bao nhiêu dữ liệu và gián đoạn bao lâu? |

Không đặt các con số mục tiêu chung cho mọi máy. Một VM lab có thể dựng lại từ cấu hình, còn một máy trạm giữ tài liệu chưa đồng bộ hoặc server dữ liệu cần kế hoạch khác.

Kiểm tra phục hồi có thể dùng dữ liệu mẫu trong một thư mục hoặc VM riêng. Ghi cái đã được thử và giới hạn của phép thử; phục hồi một tệp chưa chứng minh khôi phục toàn bộ database nhất quán.

Snapshot/clone trên cùng ổ host không thay backup độc lập. Thư mục host được chia sẻ vào guest thường không thuộc snapshot đĩa guest; phải ghi rõ những tài nguyên nằm ngoài phạm vi khôi phục VM.

## 11. Danh sách kiểm tra bàn giao

Dùng bốn trạng thái: **PASS, FAIL, N/A, CHƯA KIỂM TRA**. N/A cần lý do; chưa kiểm tra không được xem như PASS. Đây là danh sách để điền theo vai trò, không phải kết quả của một máy có sẵn.

| Mã | Hạng mục | Điều kiện đạt | Bằng chứng cần ghi |
| --- | --- | --- | --- |
| H01 | Danh tính | Hostname, mã máy/VM và vai trò khớp hồ sơ | Giá trị thật, thời điểm kiểm tra |
| H02 | OS/ảnh cài | Đúng release, kiến trúc và nguồn artifact đã xác minh | Thông tin release, tham chiếu kiểm tra ISO |
| H03 | Boot | Boot từ đĩa đích và vào đúng hệ sau reboot | Lần reboot thử và kết quả |
| H04 | Lưu trữ | Filesystem, mount, dung lượng theo kế hoạch | `lsblk`, `findmnt`, ngưỡng theo dõi |
| H05 | Tài khoản | Người nhận truy cập được đúng quyền | Tài khoản đã thử, kết quả sudo nếu cần |
| H06 | Truy cập khôi phục | Console/phương án khẩn cấp được kiểm chứng | Đường truy cập và người giữ quyền |
| H07 | Mạng | IP, route, DNS và endpoint đúng vai trò | Giá trị thật và tác vụ thử |
| H08 | Thời gian | Timezone và cơ chế đồng bộ theo quy ước | Dịch vụ/trạng thái cùng thời điểm |
| H09 | Gói/nguồn | Giao dịch nhất quán, nguồn được quản lý | Lần cập nhật, hold và kho ngoài |
| H10 | Cập nhật dài hạn | Có chủ sở hữu, lịch và xử lý reboot | Chính sách hiệu lực và ngày xem lại |
| H11 | Service/cổng | Cổng và thành phần khớp phạm vi | Listener, bind, rule và kiểm thử từ client |
| H12 | Chức năng | Tác vụ đại diện đạt; chỉ kiểm những gì có trong phạm vi | Đầu vào mẫu và kết quả |
| H13 | Log/giám sát | Biết nơi xem, lưu và xử lý cảnh báo | Đường dẫn/hệ thống, người phụ trách |
| H14 | Backup/phục hồi | Phạm vi rõ, phép thử tương ứng đạt | Tham chiếu bản sao và kết quả thử |
| H15 | Desktop | Thiết bị và ứng dụng người dùng cần hoạt động | Bài thử phần cứng/ứng dụng; N/A cho Server |
| H16 | Hồ sơ/ngoại lệ | Người nhận có tài liệu và biết phần chưa đạt | Phiên bản hồ sơ, chủ sở hữu, thời hạn |

Không bắt buộc tất cả mục đều PASS cho mọi phạm vi, nhưng kết luận bàn giao phải phản ánh mục nào quan trọng và mục nào chưa đạt. Ví dụ máy Server nền chưa có ứng dụng có thể N/A cho workload chưa triển khai, kèm chủ sở hữu giai đoạn triển khai tiếp theo.

## 12. Gói hồ sơ bàn giao cần chứa gì?

### 12.1. Phần nhận diện và vận hành

```text
Mã máy / hostname / vai trò:
Baseline áp dụng và phiên bản:
Ngày giờ kiểm tra cuối, người thực hiện:
Ubuntu release / kiến trúc / kernel đang chạy:
CPU / RAM / lưu trữ / lớp mã hóa nếu có:
Endpoint truy cập và phạm vi mạng:
Tài khoản vận hành và phương thức xác thực:
Fingerprint host key hoặc nơi tra cứu có kiểm soát:
Service/ứng dụng trong phạm vi và cách kiểm tra nhanh:
Nguồn gói ngoài mặc định cùng người phụ trách:
Chính sách cập nhật/reboot và ngày xem lại vòng đời:
Nơi xem log/giám sát:
Backup/phục hồi và tham chiếu phép thử:
Console hoặc đường khôi phục:
Ngoại lệ còn lại:
Người bàn giao / người tiếp nhận / thời điểm tiếp nhận:
```

Thông tin đủ dùng không có nghĩa đưa mọi bí mật vào cùng tệp. Mật khẩu, private key, token subscription và recovery key cần kênh bàn giao riêng được môi trường chấp nhận. Hồ sơ thường chỉ chứa tham chiếu và người quản lý quyền truy cập.

### 12.2. Không coi bản dump toàn máy là tài liệu hoàn chỉnh

Danh sách package, `systemctl` output và cấu hình thô hữu ích làm bằng chứng, nhưng người nhận vẫn cần một chỉ dẫn ngắn: máy làm gì, kết nối thế nào, kiểm tra hoạt động ra sao và phục hồi bằng đường nào.

Ngược lại, một tài liệu mô tả đẹp nhưng không có kết quả kiểm tra thật cũng chưa đủ. Ghép phần chỉ dẫn vận hành với bằng chứng có thời điểm và lưu ở vị trí người nhận truy cập được.

## 13. Xử lý ngoại lệ và phần chưa hoàn thành

Một ngoại lệ phải cụ thể và có người xử lý:

```text
Mục baseline:
Trạng thái quan sát:
Lý do chưa đạt:
Ảnh hưởng tới phạm vi sử dụng:
Biện pháp tạm thời:
Người chịu trách nhiệm:
Thời hạn xử lý hoặc xem lại:
Bằng chứng cần có để đóng mục:
```

Ví dụ “DNS nội bộ chưa được cấp, tạm dùng IP để quản trị lab đến ngày X” rõ hơn “mạng thỉnh thoảng lỗi”. Biện pháp tạm phải đúng phạm vi; không gọi một IP tĩnh tự chọn là phương án được cấp nếu chưa có bằng chứng.

Mục FAIL ảnh hưởng chức năng bắt buộc hoặc mất đường phục hồi cần được giải quyết trước khi đánh dấu máy sẵn sàng cho phạm vi đó. Những phần trì hoãn có thể chấp nhận cần người tiếp nhận biết ảnh hưởng và lịch xử lý, không che dưới một ô PASS chung.

Không dùng trạng thái bàn giao để tuyên bố máy tuân thủ một chuẩn bảo mật hoặc quy định bên ngoài khi chưa có bài đánh giá tương ứng. Baseline của lab là cam kết kỹ thuật của phạm vi bài học.

## 14. Ca thực hành: bàn giao nền Ubuntu Server cho người học khác

### Đề bài

Ca giả định độc lập:

- VM Ubuntu Server thuộc bản LTS đã chọn, hostname `ubuntu-lab-01`.
- Vai trò: nền hệ điều hành để thực hành APT, Snap, kernel và Netplan; chưa có ứng dụng nghiệp vụ.
- Người nhận dùng tài khoản thường có sudo và SSH key riêng.
- Máy trạm kết nối qua NAT forwarding chỉ bind loopback của host; cổng được điền theo cấu hình thật.
- Cần giữ ghi chép lab; VM có thể dựng lại nếu hỏng, nhưng các ghi chép phải phục hồi được từ nơi khác.
- Người nhận cần tự kết nối, kiểm tra trạng thái và reboot VM lab một lần theo kế hoạch.

Yêu cầu:

1. Điền baseline với giá trị thật, bỏ placeholder.
2. Thu bằng chứng cho danh tính, lưu trữ, mạng, thời gian, gói, SSH và đường console.
3. Xác định cách giữ ghi chép cùng một phép thử lấy lại dữ liệu mẫu.
4. Điền checklist, dùng N/A có lý do cho ứng dụng chưa triển khai và Desktop.
5. Lập hồ sơ vận hành ngắn cùng ngoại lệ nếu có.
6. Để người nhận thử SSH mới, sudo và kết nối lại sau reboot.

### Tự đối chiếu

- Không cần cài một API chỉ để đánh dấu kiểm thử ứng dụng PASS; phạm vi chỉ là nền OS nên ghi rõ phần chưa triển khai.
- Tài khoản người nhận phải được thử trực tiếp; tài khoản của người cài hoạt động không đủ.
- Endpoint phải có host/cổng forwarding và giới hạn loopback; chỉ ghi IP guest làm người nhận khó kết nối đúng.
- Backup ghi chép nằm ngoài VM cần thử lấy lại một tệp mẫu; snapshot cùng ổ host không tự đáp ứng yêu cầu “nơi khác”.
- Nếu cập nhật kernel yêu cầu boot vào kernel mới theo kế hoạch, bằng chứng cuối phải được thu sau reboot đó.
- Ngoại lệ chưa đóng phải có ảnh hưởng, người xử lý và thời hạn; không ghi “tạm thời” mà không có mốc xem lại.

## 15. Tự kiểm tra kiến thức

1. **Baseline có phải tập lệnh chạy một lần rồi xong không?** Không; nó là trạng thái mong muốn có cách kiểm tra và trách nhiệm bảo trì.
2. **Máy SSH được bằng tài khoản người cài đã đủ bàn giao quyền truy cập chưa?** Chưa; cần người nhận dùng phương thức của họ và có đường phục hồi phù hợp.
3. **Service active có thay kiểm thử chức năng không?** Không; cần tác vụ đại diện từ đúng phía client.
4. **Không có gói chờ cập nhật hôm nay có bảo đảm máy không còn việc bảo trì không?** Không; kết quả có thời điểm, và còn chính sách cập nhật, reboot, nguồn khác cùng vòng đời release.
5. **Danh sách gói có khôi phục toàn bộ máy không?** Không; cần cấu hình, nguồn gói, dữ liệu, secret và quy trình dựng lại phù hợp.
6. **UFW inactive có nghĩa chắc chắn không có firewall không?** Không; cần mô tả các lớp lọc thực tế được dùng.
7. **Vì sao N/A và CHƯA KIỂM TRA khác nhau?** N/A là mục không thuộc phạm vi có lý do; chưa kiểm tra là thiếu bằng chứng, không được tính như đạt.
8. **Một ngoại lệ tốt cần gì ngoài lý do?** Ảnh hưởng, biện pháp tạm, người chịu trách nhiệm, thời hạn và điều kiện đóng mục.

Một máy được bàn giao tốt là máy mà người nhận biết cách sử dụng, kiểm tra và phục hồi trong phạm vi đã thống nhất. Cấu hình chuẩn, bằng chứng sau boot và hồ sơ vận hành giúp chuyển từ “đã cài Ubuntu” sang một hệ thống có thể tiếp tục quản trị và nâng cấp có kiểm soát.