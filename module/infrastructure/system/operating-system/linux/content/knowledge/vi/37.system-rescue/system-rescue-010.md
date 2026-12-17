# Phục hồi mạng hoặc SSH khi cấu hình từ xa làm mất kết nối

## 1. Mục tiêu và phạm vi

Trong quản trị Linux, một thay đổi Netplan, tường lửa hoặc OpenSSH có thể cắt chính đường quản trị đang dùng. Bài này thuộc phần **Cứu hộ hệ thống** của mô-đun **OPERATING_SYSTEM_LINUX**: chẩn đoán theo lớp, đưa Ubuntu trở lại cấu hình đã hoạt động và chứng minh rằng kết nối mới thực sự sử dụng được.

Sau bài học, người học có thể:

- Phân biệt lỗi tên miền, đường mạng, cổng lắng nghe và xác thực SSH.
- Cứu hộ qua console đã được cấp quyền khi SSH không còn dùng được.
- Khôi phục đúng cấu hình Netplan/OpenSSH, kiểm tra trước khi áp dụng.
- Dùng thử thay đổi có giới hạn thời gian và có đường hoàn tác độc lập.
- Kiểm tra cả trạng thái đang chạy lẫn cấu hình sẽ được dùng sau khởi động.

**Giới hạn an toàn:** chỉ thực hành trên máy thuộc quyền quản trị của mình. Phần gây lỗi chỉ dành cho VM dùng một lần, mạng cô lập, đã có snapshot và console hoạt động. Console là cửa sổ màn hình/serial do hypervisor hoặc nhà cung cấp cấp quyền, không phải cách vượt qua đăng nhập. Nếu không có thông tin đăng nhập hợp lệ, dùng quy trình hỗ trợ của đơn vị quản lý; không đặt lại mật khẩu, sửa cơ chế xác thực hay vượt kiểm soát truy cập theo bài này.

Ví dụ lấy Ubuntu Server 24.04 LTS làm nền. Máy nâng cấp từ LTS cũ, Ubuntu Desktop và ảnh cloud có thể khác về renderer, socket SSH và công cụ sinh cấu hình. Luôn đọc phiên bản và trạng thái thực tế, không đoán chỉ từ tên bản phân phối.

## 2. Mô hình chẩn đoán: khôi phục lớp nào?

Một lần đăng nhập cần nhiều điều kiện nối tiếp:

```text
Máy quản trị
  → phân giải đúng tên/IP
  → có đường đi và đường về
  → firewall/ACL cho phép TCP
  → đúng IP:cổng đang lắng nghe
  → bắt tay SSH và xác minh host key
  → tài khoản, khóa và chính sách xác thực hợp lệ
  → tạo được phiên làm việc
```

| Dấu hiệu ở SSH client | Hướng kiểm tra đầu tiên | Chưa đủ để kết luận |
|---|---|---|
| `Could not resolve hostname` | Tên đã gõ, DNS, cấu hình SSH phía client | Máy chủ có thể vẫn truy cập được bằng IP |
| `Connection timed out` | IP đích, route hai chiều, firewall, VM NIC | Không chứng minh chắc chắn dịch vụ SSH đã dừng |
| `Connection refused` | Đúng cổng không, listener có tồn tại không | Firewall kiểu reject cũng có thể gây dấu hiệu tương tự |
| `No route to host` | Route, neighbor, gateway và thông báo reject | Không phải lúc nào cũng chỉ thiếu một route |
| `Permission denied` | User, khóa được gửi, chính sách và log máy chủ | Đã đi xa hơn lỗi mất đường mạng thông thường |
| `REMOTE HOST IDENTIFICATION HAS CHANGED` | Đúng máy không, fingerprint có thay đổi được giải thích không | Không được bỏ qua kiểm tra danh tính máy chủ |

Bảng là cây định hướng, không phải bằng chứng duy nhất. Ping thất bại có thể do ICMP bị chặn; ping thành công cũng không chứng minh TCP/SSH hoạt động.

**Hai trạng thái phải phân biệt:**

- **Trên đĩa:** YAML Netplan, snippet SSH, cấu hình unit và rule firewall.
- **Đang chạy:** IP/route trong kernel, cổng đang nghe, chính sách đã được daemon nạp.

Sửa file chưa chắc đã sửa hệ thống đang chạy. Ngược lại, thêm IP tạm thời có thể cứu phiên hiện tại nhưng không tồn tại sau reboot.

## 3. Trước khi thay đổi từ xa: dựng đường quay lại

### 3.1. Chuẩn bị tối thiểu

1. Mở và đăng nhập thử console bằng tài khoản hợp lệ có quyền `sudo`.
2. Xác nhận đúng máy, đúng VM, đúng NIC và địa chỉ quản trị.
3. Ghi cấu hình tốt hiện tại; giữ snapshot VM hoặc bản sao cấu hình đã kiểm chứng.
4. Giữ phiên SSH A; dùng phiên B để thử đăng nhập mới. Hai tab chia sẻ cùng một kết nối SSH không phải hai phép thử độc lập.
5. Chỉ đổi một nhóm cấu hình mỗi lần: mạng, firewall hoặc SSH.
6. Với máy có người dùng khác, thống nhất thời gian bảo trì và phạm vi gián đoạn trước.

`tmux` giúp tiến trình tiếp tục khi terminal mất kết nối, nhưng không tạo đường vào máy nếu IP/route đã sai.

### 3.2. Ghi baseline và sao lưu

Các lệnh sau chạy trên **máy Ubuntu cần quản trị**, trước khi sửa. Chỉ tiếp tục từng bước nếu lệnh trước thành công:

```bash
date -Is
hostnamectl
ip -br link
ip -br address
ip -4 route
ip -6 route
systemctl status ssh.service ssh.socket --no-pager
sudo ss -ltnp
```

`ss -ltnp` hiển thị các TCP socket đang lắng nghe, dùng số cổng và kèm tiến trình nếu đủ quyền. Đối chiếu đúng địa chỉ bind, không chỉ tìm chữ “22”. Xem [Ubuntu manual: ss(8)](https://manpages.ubuntu.com/manpages/noble/man8/ss.8.html).

Tạo thư mục sao lưu riêng, không ghi đè bản cũ:

```bash
RESCUE="/root/rescue-$(date +%Y%m%d-%H%M%S)"
sudo install -d -m 0700 "$RESCUE"
sudo cp -a /etc/netplan "$RESCUE/netplan"
sudo cp -a /etc/ssh "$RESCUE/ssh"
printf 'Ghi lai duong dan: %s\n' "$RESCUE"
```

Ghi lại giá trị thực của `RESCUE`; biến shell không tự xuất hiện khi mở một console mới. Bản sao `/etc/ssh` chứa host private key: giữ trong nơi chỉ root truy cập, không đính kèm lên ticket hoặc đưa vào kho mã nguồn.

Nếu sắp sửa override systemd hoặc UFW, sao lưu riêng đúng các file liên quan trước khi đổi. Bản sao Netplan/SSH ở trên **không** bao gồm chúng. Nếu sự cố đã xảy ra, bản sao vừa tạo chỉ lưu bằng chứng hiện tại, không được gọi là cấu hình tốt.

Không để file sao lưu mang đuôi `.yaml` trong thư mục Netplan đang được đọc, hoặc đuôi `.conf` trong thư mục `Include` của SSH.

## 4. Khi mất kết nối: thứ tự xử lý ngắn nhất

```text
Còn phiên SSH hợp lệ?
  Có → giữ phiên, ngừng sửa thêm, thu thập lỗi và hoàn tác thay đổi gần nhất.
  Không → vào console được cấp quyền.
            ↓
Đúng máy, NIC có link, IP và route về máy quản trị đúng?
  Không → phục hồi mạng trước.
  Có   → kiểm tra TCP listener, firewall và SSH.
            ↓
Cấu hình hợp lệ + listener đúng + đăng nhập mới thành công?
  Có → kiểm tra cấu hình trên đĩa, dọn thay đổi tạm, ghi nhận nguyên nhân.
  Không → giữ console, xem log; không reboot hoặc tắt bảo mật để thử vận may.
```

Nếu không có phiên còn sống và không có console độc lập, dừng thay đổi từ xa. Yêu cầu người vận hành có thẩm quyền cung cấp console hoặc thực hiện quy trình cứu hộ chính thức. Không có lệnh chạy trên máy client nào tự sửa được YAML trong một máy đã mất toàn bộ đường vào.

## 5. Phục hồi lớp mạng từ console

### 5.1. Thu thập trạng thái trước khi áp dụng lại

Trong ví dụ chẩn đoán này, máy quản trị là `192.168.56.1`; phải thay bằng IP nguồn thực tế mà máy chủ nhìn thấy nếu có NAT/VPN.

```bash
ip -br link
ip -br address
ip -4 route
ip -6 route
ip route get 192.168.56.1
sudo netplan get
systemctl is-active systemd-networkd NetworkManager
```

Kiểm tra:

- Interface thực tế có đúng tên trong YAML không? VM có bị đổi NIC/MAC không?
- NIC đã được nối vào đúng mạng ảo và có carrier chưa?
- IP/prefix có đúng subnet và không trùng địa chỉ khác không?
- `ip route get` chọn đúng interface và source IP để trả lời máy quản trị không?
- Máy quản trị ở cùng subnet hay cần gateway/VPN? Đừng thêm default route khi chỉ cần route cùng subnet.
- Renderer hiện có là `networkd` hay `NetworkManager`? Không khởi động lại cả hai để “thử”.

Nếu dùng `networkd`, xem:

```bash
networkctl status enp1s0
sudo journalctl -b -u systemd-networkd --no-pager -n 80
```

Nếu dùng NetworkManager, xem:

```bash
nmcli device status
nmcli connection show --active
sudo journalctl -b -u NetworkManager --no-pager -n 80
```

Các lệnh dùng `enp1s0` chỉ đúng khi interface đó tồn tại. Không chuyển renderer trong một ca cứu hộ chỉ vì máy khác dùng renderer khác.

### 5.2. Xác định cấu hình hiệu lực

Netplan đọc YAML từ `/lib/netplan`, `/etc/netplan` và `/run/netplan`. File cùng tên có mức ưu tiên theo thư mục; file khác tên được kết hợp theo thứ tự tên, vì vậy sửa một file không bảo đảm giá trị đó thắng. Dùng `sudo netplan get` để xem kết quả kết hợp. Xem [Netplan generate: xử lý nhiều file](https://netplan.readthedocs.io/en/stable/netplan-generate/#handling-multiple-files).

So sánh đúng file đã sửa với bản tốt, ví dụ khi bản sao thực sự chứa file này:

```bash
sudo diff -u "$RESCUE/netplan/01-lab.yaml" /etc/netplan/01-lab.yaml
```

Nếu cấu hình do cloud-init hoặc công cụ quản lý tập trung sinh ra, ghi nhận nguồn sở hữu và sửa tại nguồn phù hợp. Đừng vô hiệu hóa công cụ đó một cách tùy tiện. Không chỉnh trực tiếp file backend dưới `/run` như phương án sửa lâu dài vì chúng có thể được sinh lại.

Output cấu hình có thể chứa thông tin nhạy cảm, nhất là Wi-Fi. Chỉ chia sẻ phần cần thiết sau khi che dữ liệu riêng.

### 5.3. Hoàn tác đúng thay đổi gây lỗi

Ưu tiên phục hồi **file đã bị sửa** từ bản tốt. Ví dụ cho lab một file:

```bash
sudo cp -a "$RESCUE/netplan/01-lab.yaml" /etc/netplan/01-lab.yaml
sudo chown root:root /etc/netplan/01-lab.yaml
sudo chmod 0600 /etc/netplan/01-lab.yaml
sudo netplan generate
```

Chỉ chạy lệnh cuối tiếp theo nếu `generate` kết thúc thành công. Nếu có YAML mới được tạo trong lần sửa lỗi, đưa **đúng file mới đó** ra thư mục cách ly đã bảo vệ, thay vì xóa hàng loạt YAML. Khôi phục một file cũ nhưng giữ file override mới có thể làm cấu hình sai vẫn còn hiệu lực.

Trên máy đã boot bình thường, `netplan generate` chuyển YAML thành cấu hình backend nhưng không áp dụng mạng mới. Nó giúp phát hiện lỗi cú pháp/schema; không kiểm chứng gateway tồn tại hay đường SSH thông suốt. Xem [Netplan generate](https://netplan.readthedocs.io/en/stable/netplan-generate/).

Từ console đang mở, thử bản đã khôi phục:

```bash
sudo netplan try --timeout 120
```

Trong lúc lệnh đang chờ, kiểm tra từ máy quản trị rồi mới xác nhận. Nếu không xác nhận, công cụ sẽ cố hoàn tác sau thời hạn. Có lỗi đã biết liên quan việc hoàn tác và thiết bị mạng ảo, nên phải kiểm tra lại IP/route **và file trên đĩa** sau timeout hoặc hủy. Không reboot chỉ vì đã đợi đủ 120 giây. Xem [Netplan try và các giới hạn rollback](https://netplan.readthedocs.io/en/stable/netplan-try/).

Nếu `try` báo không hỗ trợ hoàn tác cấu trúc đang dùng, hoặc runtime không trở lại như mong muốn:

1. Giữ console, không xác nhận cấu hình chưa được kiểm tra.
2. Khôi phục lại tập file tốt trên đĩa.
3. Chạy `sudo netplan generate`.
4. Chỉ khi bước 3 thành công, chạy `sudo netplan apply` từ console.
5. Kiểm tra lại interface, IP, route và SSH từ máy quản trị.

`apply` áp dụng ngay, không có cùng cửa sổ xác nhận như `try`. Đây là thao tác cứu hộ có thể làm gián đoạn mạng; không dùng nó như lựa chọn đầu tiên trên đường SSH duy nhất.

### 5.4. Cấu hình tạm chỉ để nối lại đường quản trị

Nếu cần nối lại một NIC của lab trước khi sửa YAML, chỉ khi đã xác nhận IP còn trống và **chưa có trên NIC**, có thể thêm đúng IP cũ:

```bash
sudo ip link set dev enp1s0 up
sudo ip address add 192.168.56.10/24 dev enp1s0
ip route get 192.168.56.1
```

Đây là thay đổi runtime. DHCP hoặc renderer có thể thay đổi nó về sau. Không chạy `ip addr flush`, không xóa mọi route và không đặt một gateway phỏng đoán. Các lệnh IP tạm và cấu hình DNS qua `resolvectl` được giải thích trong [Ubuntu: Configuring networks](https://ubuntu.com/server/docs/explanation/networking/configuring-networks/).

Nếu cần hoàn tác địa chỉ tạm, chỉ xóa địa chỉ **do chính mình vừa thêm** bằng `ip address del 192.168.56.10/24 dev enp1s0`, từ console. Không xóa nếu đó đã trở thành IP quản trị chính được cấu hình hợp lệ.

Với mạng đi qua router, đối chiếu gateway, route cụ thể, policy routing và đường về với baseline trước khi sửa. Không sao chép địa chỉ/gateway của lab sang máy thật.

### 5.5. Tách DNS khỏi kết nối bằng IP

Nếu IP hoạt động nhưng tên máy không hoạt động:

```bash
resolvectl status
getent ahosts ten-may-chu-thuc-te
```

Lệnh thứ hai phải chạy ở phía đang gặp lỗi phân giải, thường là máy quản trị. Kiểm tra cả bản ghi A/AAAA vì client có thể chọn một họ địa chỉ khác với họ đang hoạt động. Nếu máy không dùng `systemd-resolved`, kiểm tra trình quản lý DNS thực tế thay vì ép dùng `resolvectl`.

Khôi phục DNS trong nguồn cấu hình thích hợp. Không ghi cứng `/etc/resolv.conf`, thay DNS nội bộ bằng DNS công cộng hoặc làm file immutable như một mẹo chữa chung. Kết nối SSH bằng IP chỉ giúp khoanh vùng lỗi, không thay thế việc sửa DNS cần thiết.

## 6. Phục hồi OpenSSH mà không nới lỏng xác thực

### 6.1. Phân biệt ba cấu hình

- `/etc/ssh/ssh_config` và `~/.ssh/config`: cấu hình **client**.
- `/etc/ssh/sshd_config` và các file được `Include`: cấu hình **server**.
- `ssh.service`, `ssh.socket` và drop-in systemd: cách server được khởi động và lắng nghe.

Sửa `ssh_config` không sửa được daemon. Thêm một dòng cuối `sshd_config` cũng chưa chắc ghi đè giá trị trong snippet. Nhiều tùy chọn dùng giá trị gặp đầu tiên; `Include` và `Match` làm kết quả phụ thuộc vị trí, user và nguồn kết nối. Phải xem cấu hình hiệu lực, không chỉ tìm một dòng bằng grep. Xem [OpenSSH: sshd_config(5)](https://man.openbsd.org/sshd_config).

### 6.2. Kiểm tra cú pháp và ngữ cảnh thật

Trên console:

```bash
sudo /usr/sbin/sshd -t
```

Không có output và mã thoát 0 là kiểm tra thành công. Nếu có lỗi, sửa đúng file/dòng được báo hoặc khôi phục bản tốt; **không reload/restart** khi bước này thất bại.

Kiểm tra chính sách với dữ kiện của một kết nối lab:

```bash
sudo /usr/sbin/sshd -T   -C user=labadmin,addr=192.168.56.1,host=admin-lab,laddr=192.168.56.10,lport=22
```

`addr` là địa chỉ nguồn client; `laddr/lport` là địa chỉ/cổng máy chủ; `host` là tên phía client dùng để xét điều kiện liên quan. Thay bằng dữ kiện thực khi có `Match`. `-T` giúp xem chính sách hiệu lực, còn `-t` kiểm tra cấu hình và tính hợp lệ cơ bản của khóa; chúng không chứng minh đăng nhập sẽ thành công. Xem [OpenSSH: sshd(8), các tùy chọn -t, -T và -C](https://man.openbsd.org/sshd).

Đọc log ngay sau một lần thử được kiểm soát:

```bash
sudo journalctl -b -u ssh.service -u ssh.socket --no-pager -n 100
```

Nếu Ubuntu có rsyslog ghi auth log, có thể đối chiếu thêm `/var/log/auth.log`. Không mặc định file này luôn tồn tại.

### 6.3. Khôi phục và nạp lại đúng thành phần

Nếu vừa sửa file chính, dùng bản tốt:

```bash
sudo cp -a "$RESCUE/ssh/sshd_config" /etc/ssh/sshd_config
sudo /usr/sbin/sshd -t
```

Nếu lỗi nằm trong snippet, khôi phục đúng snippet từ bản sao hoặc cách ly đúng file mới tạo. Chỉ phục hồi file chính trong khi để snippet lỗi lại thường không giải quyết được sự cố.

Nếu chỉ sửa chính sách xác thực và `ssh.service` đang hoạt động, sau khi kiểm tra thành công:

```bash
sudo systemctl reload ssh.service
sudo systemctl status ssh.service --no-pager
```

Nếu dịch vụ đã dừng, cần khởi động lại sau khi sửa và kiểm tra hợp lệ. Ubuntu khuyến nghị kiểm tra `sshd -t` trước khi restart để tránh tự khóa đường vào. Xem [Ubuntu: OpenSSH server](https://ubuntu.com/server/docs/how-to/security/openssh-server/).

**Không dùng các cách sau để cứu hộ:** bật đăng nhập root, tắt kiểm tra host key, bật mật khẩu cho mọi người, xóa `AllowUsers`/`Match` không xét phạm vi, hoặc chép private key vào máy chủ. Khôi phục chính sách được phê duyệt và khóa công khai hợp lệ của tài khoản quản trị.

Nếu log chỉ ra lỗi quyền file, kiểm tra đúng home, `.ssh`, `authorized_keys` và chủ sở hữu của tài khoản đó. Không chạy `chmod -R 777` hay `chown -R` trên toàn bộ `/home`.

### 6.4. Bẫy socket activation và thay đổi Port/ListenAddress

Trước khi kết luận daemon “không đọc cấu hình”, xem:

```bash
systemctl status ssh.socket ssh.service --no-pager
systemctl cat ssh.socket ssh.service
systemctl show ssh.socket -p Listen
sudo ss -ltnp
```

Ubuntu đã đưa socket activation vào OpenSSH từ 22.10; trên Ubuntu 24.04 LTS, generator có thể lấy Port/ListenAddress để sinh cấu hình socket. Vì vậy `sshd -T` và listener thực tế có thể không khớp nếu socket chưa được cập nhật hoặc còn override. Máy nâng cấp có thể giữ drop-in cũ. Xem [thông báo kỹ thuật của Ubuntu về SSH socket activation](https://discourse.ubuntu.com/t/sshd-now-uses-socket-based-activation-ubuntu-22-10-and-later/30189).

Nếu nguyên nhân là thay đổi cổng/địa chỉ bind:

1. Khôi phục Port/ListenAddress đã hoạt động và đúng drop-in do lần thay đổi đó tạo ra.
2. Không chỉnh file sinh tự động dưới `/run/systemd/generator*`.
3. Chạy `sshd -t`; đối chiếu unit/drop-in trước khi tác động.
4. Với mô hình socket activation đã xác nhận trên VM, từ console thực hiện:

```bash
sudo systemctl daemon-reload
sudo systemctl restart ssh.socket ssh.service
sudo ss -ltnp
```

Nếu máy dùng service truyền thống và không dùng `ssh.socket`, chỉ restart `ssh.service` sau kiểm tra. Không bật/tắt cả hai mô hình thử ngẫu nhiên. Lệnh restart có thể gián đoạn truy cập; console phải luôn mở.

`daemon-reload` nạp lại cấu hình systemd và chạy lại generator, không tương đương reload cấu hình ứng dụng. Xem [systemd: systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html). Phép kiểm tra cuối vẫn là IP:cổng thực trong `ss` và một đăng nhập mới, không phải trạng thái “active” riêng lẻ.

## 7. Firewall và lớp mạng bên ngoài máy chủ

Khi IP/route đúng và đã có listener, kiểm tra firewall mà không xóa chính sách:

```bash
sudo ufw status verbose
sudo ufw status numbered
```

UFW inactive không chứng minh toàn bộ đường mạng không có firewall. Có thể còn nftables, ACL của hypervisor, security group, VPN hoặc NAT/port forwarding. Chỉ kiểm tra các hệ thống thuộc phạm vi được giao.

Nếu UFW đang active và chính rule mới là nguyên nhân, khôi phục rule tốt trước. Với lab, một rule cứu hộ hẹp có thể là:

```bash
sudo ufw insert 1 allow proto tcp from 192.168.56.1 to any port 22 comment 'rescue-lab'
sudo ufw status numbered
```

Chỉ thêm khi đã kiểm tra chưa có rule tương đương và IP nguồn/cổng đúng. Nếu qua NAT, địa chỉ máy chủ thấy có thể khác địa chỉ trên laptop. `insert 1` đặt rule trước các user rule khác, nhưng không tự loại bỏ rule ở các lớp khác. Cú pháp và thứ tự rule được mô tả trong [Ubuntu manual: ufw(8)](https://manpages.ubuntu.com/manpages/noble/man8/ufw.8.html).

Sau khi khôi phục chính sách chính thức, kiểm tra lại danh sách rồi xóa **đúng rule cứu hộ mình vừa thêm** theo số hiện tại. Số thứ tự có thể đổi sau mỗi lần xóa. Giữ console và thử SSH mới lại sau khi dọn.

Không chạy `ufw reset`, `ufw disable` hay flush toàn bộ nftables/iptables như bước chẩn đoán mặc định. Mở đúng TCP port cho đúng nguồn thay vì mở mọi cổng. Xem [Ubuntu: Firewalls](https://ubuntu.com/server/docs/how-to/security/firewalls/).

## 8. Kiểm chứng từ đầu đến cuối

Một ca cứu hộ chưa hoàn tất chỉ vì cửa sổ SSH cũ vẫn nhận lệnh.

### 8.1. Từ máy quản trị

Ví dụ cho lab:

```bash
ssh -vv -S none -o ControlMaster=no -o ConnectTimeout=10   -p 22 labadmin@192.168.56.10
```

`-S none` tránh dùng lại kết nối multiplex sẵn có. Chọn khóa hợp lệ bằng `-i` nếu cần; không đưa private key lên server. `-vv` giúp xác định giai đoạn lỗi nhưng log có thể chứa tên người dùng, đường dẫn và địa chỉ cần che trước khi chia sẻ. Các tùy chọn client được mô tả trong [OpenSSH: ssh(1)](https://man.openbsd.org/ssh).

Giữ kiểm tra host key. Nếu fingerprint khác, xác minh qua console hoặc kênh tin cậy trước khi cập nhật bản ghi được quản lý; không xóa mọi `known_hosts` để bỏ cảnh báo.

Sau khi đăng nhập mới thành công:

```bash
hostname
id
printf '%s\n' "$SSH_CONNECTION"
sudo -v
```

Đối chiếu đúng máy, đúng user, đúng nguồn/đích và quyền quản trị dự kiến. Không thử quyền mà tài khoản không được cấp.

### 8.2. Trên console và trong cấu hình

- IP/prefix/route về máy quản trị đúng, không còn IP tạm ngoài kế hoạch.
- `ss` cho thấy listener tại địa chỉ/cổng dự kiến.
- Kiểm tra `sshd -t` thành công; log không có lỗi khởi động mới.
- Rule firewall lâu dài đúng; rule cứu hộ đã được dọn hoặc ghi rõ thời hạn.
- YAML/snippet trên đĩa là cấu hình tốt, không chỉ runtime đang hoạt động.
- Nếu cần kiểm tra DNS, dùng hostname thật từ chính phía client.
- Xác nhận chế độ service/socket cần thiết được cấu hình tồn tại sau reboot.

Trong VM dùng một lần, sau khi các bước trên đạt, có thể reboot có kiểm soát khi console và snapshot vẫn sẵn sàng rồi thử lại từ đầu. Trên máy thật, reboot cần theo kế hoạch vận hành, không phải phép thử đầu tiên.

## 9. Thực hành có kiểm soát trên VM dùng một lần

### 9.1. Dữ kiện bài thực hành

Đây là tình huống minh họa độc lập, không phải thông số mặc định của Ubuntu:

| Thành phần | Giá trị lab |
|---|---|
| VM | Ubuntu Server 24.04 LTS, có sẵn Netplan và OpenSSH server |
| NIC | `enp1s0`, một NIC trên mạng host-only cô lập |
| Host quản trị | `192.168.56.1/24`, có SSH client |
| VM bình thường | `192.168.56.10/24`, địa chỉ không bị dùng trùng |
| Tài khoản | `labadmin`, có sudo và public key đã được cấp quyền |
| Cấu hình mạng | Một file lab `/etc/netplan/01-lab.yaml`, không có override khác |
| Đường cứu hộ | Console của hypervisor đã đăng nhập thử |
| Bảo vệ | Snapshot trước từng ca; không NAT/forward SSH ra Internet |

Baseline mạng do người học chuẩn bị từ console:

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: false
      addresses:
        - 192.168.56.10/24
```

Mạng này không cần default route hoặc DNS để SSH trực tiếp cùng subnet. Không chép mẫu lên VM nhiều NIC, máy Desktop dùng NetworkManager hoặc máy thật. Chuẩn bị baseline, kiểm tra SSH mới thành công và thực hiện sao lưu ở mục 3 trước khi bắt đầu.

### 9.2. Ca A: địa chỉ mạng sai và rollback

**Nhiệm vụ:**

1. Giữ console mở. Ghi IP/route và đường dẫn bản sao tốt.
2. Chỉ trong YAML lab, đổi `192.168.56.10/24` thành `192.168.57.10/24`.
3. Chạy `sudo netplan generate`. Giải thích vì sao cấu hình có thể hợp lệ về cú pháp nhưng làm mất đường quản trị.
4. Từ console chạy `sudo netplan try --timeout 120`.
5. Từ host thử SSH mới vào IP cũ. Không xác nhận cấu hình thử.
6. Sau timeout, kiểm tra runtime **và** YAML. Khôi phục đúng file tốt, kiểm tra và áp dụng theo mục 5.
7. Thử SSH mới vào `192.168.56.10`; chỉ kết thúc khi thành công.

**Không** tự cấu hình thêm subnet trên host để làm địa chỉ sai “hoạt động”. Mục tiêu là quay lại baseline đã thống nhất.

### 9.3. Ca B: chính sách SSH từ chối tài khoản lab

Chỉ bắt đầu khi ca A đã kết thúc và có snapshot mới.

**Nhiệm vụ:**

1. Xác nhận `sshd_config` có `Include /etc/ssh/sshd_config.d/*.conf` ở phạm vi toàn cục.
2. Kiểm tra file `/etc/ssh/sshd_config.d/00-rescue-lab.conf` chưa tồn tại. Nếu có, không ghi đè; dùng snapshot sạch đã chuẩn bị.
3. Từ console, tạo file đó bằng `sudoedit`, chỉ có nội dung:

```text
DenyUsers labadmin
```

4. Chạy `sshd -t` và `sshd -T -C ...` với dữ kiện lab. Xác nhận kết quả hiệu lực chứa lệnh cấm `labadmin` trước khi tiếp tục.
5. Khi service đã active nhờ kết nối baseline, reload `ssh.service`.
6. Thử đăng nhập mới từ host. Ghi nhận lỗi và log; không suy ra “mất mạng” chỉ từ việc không đăng nhập được.
7. Từ console, chuyển **đúng snippet vừa tạo** vào thư mục `RESCUE` đã bảo vệ để nó không còn khớp `Include`. Không đổi khóa và không bật password/root login.
8. Chạy lại kiểm tra cấu hình, reload và thử SSH mới.

Nếu cấu trúc Include hoặc chính sách của VM không giống dữ kiện, dừng ca gây lỗi và chuẩn bị lại VM, không chỉnh rộng hệ thống để ép bài thực hành chạy.

### 9.4. Tự đối chiếu sau khi thực hiện

**Ca A:** YAML đúng định dạng vẫn có thể chứa IP không đúng mạng. Phép thử SSH độc lập mới phát hiện được lỗi chức năng. Timeout là hàng rào giảm rủi ro, không thay thế kiểm tra bản tốt trên đĩa.

**Ca B:** đường IP và TCP có thể bình thường trong khi tài khoản bị chính sách từ chối. Phục hồi đúng snippet làm chính sách trở về baseline, không cần nới lỏng xác thực.

**Bằng chứng nộp bài:** mô tả thay đổi gây lỗi, output đã che dữ liệu riêng trước/sau, kết quả kiểm tra cú pháp, một lần đăng nhập mới và cách hoàn tác. Không nộp host private key, private key người dùng hoặc toàn bộ bản sao `/etc/ssh`.

## 10. Những lỗi khiến cứu hộ kéo dài

| Thói quen sai | Vì sao gây khó | Cách thay thế |
|---|---|---|
| Đổi IP, cổng SSH và firewall cùng lúc | Không xác định được lớp gây lỗi | Đổi từng nhóm, thử kết nối mới sau mỗi lần |
| Tin `generate` hoặc `sshd -t` là đủ | Chỉ kiểm tra một phần, không thử đường đi thực | Kết hợp trạng thái runtime, log và đăng nhập mới |
| Đóng phiên SSH cũ ngay sau reload | Mất đường hoàn tác còn dùng được | Giữ A đến khi B đã đăng nhập và có quyền dự kiến |
| Reboot ngay khi không SSH được | Có thể nạp lại chính cấu hình sai | Kiểm tra và khôi phục file tốt trước |
| Thêm file override tùy ý | Có thể vẫn bị cấu hình khác ghi đè hoặc cộng dồn | Xem cấu hình hiệu lực, khôi phục đúng nguồn |
| Tắt firewall hoặc bỏ host key checking | Mở thêm rủi ro, che nguyên nhân | Sửa rule hẹp và xác minh danh tính đúng máy |
| Chỉ thử SSH từ localhost | Bỏ qua đường mạng, ACL và Match theo nguồn | Thử từ đúng máy quản trị, đúng cổng và tài khoản |
| Cài lại gói/nâng cấp LTS trong ca mất kết nối | Thêm biến số, có thể cần mạng đang hỏng | Hoàn tác cấu hình gần nhất trước |

## 11. Tiêu chí hoàn tất và ghi nhận

Chỉ kết thúc ca khi có đủ:

- [ ] Console cứu hộ vẫn truy cập được trong quá trình kiểm tra.
- [ ] Đã xác định và hoàn tác thay đổi gây lỗi, không chỉ tìm cách đi vòng.
- [ ] Cấu hình Netplan và OpenSSH hợp lệ.
- [ ] Runtime và cấu hình trên đĩa khớp mục tiêu.
- [ ] Một kết nối SSH mới từ nguồn thực tế thành công với đúng user/quyền.
- [ ] Host key đã được xác minh, không bỏ qua cảnh báo.
- [ ] Không còn rule/IP/snippet tạm ngoài kế hoạch.
- [ ] Đã ghi lại nguyên nhân, file sửa, kết quả và phương án quay lại.

Mẫu ghi nhận ngắn:

```text
Hiện tượng:
Thay đổi ngay trước sự cố:
Lớp gây lỗi và bằng chứng:
Console/đường cứu hộ đã dùng:
File hoặc rule đã phục hồi:
Kết quả kiểm tra cú pháp:
Kết quả đăng nhập SSH mới:
Trạng thái sau dọn thay đổi tạm:
Biện pháp ngăn lặp lại:
```

Thông điệp chính: **giữ một đường vào độc lập, phục hồi tối thiểu từ bản tốt và kiểm chứng bằng một kết nối mới trước khi coi hệ thống đã trở lại bình thường.**

