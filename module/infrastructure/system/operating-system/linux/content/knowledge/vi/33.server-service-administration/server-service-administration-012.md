# Dựng cụm HA Ubuntu trong phòng lab với Pacemaker, Corosync, mạng liên lạc và đường quản trị tách biệt

## 1. Mục tiêu và giới hạn của bài thực hành

Trong chương Dịch vụ máy chủ của OPERATING_SYSTEM_LINUX, bài này xây một cụm ba nút Ubuntu Server 24.04 LTS để quan sát cách cụm phát hiện mất thành viên, giữ quyền sở hữu tài nguyên và chuyển tài nguyên sang nút khác. Công cụ quản trị là `pcs`; không trộn lệnh cấu hình `crmsh` vào cùng quy trình.

Sau bài học, người học cần:

- Phân biệt mạng phục vụ người dùng, mạng trao đổi thành viên và đường quản trị.
- Cấu hình địa chỉ Corosync độc lập với địa chỉ mà `pcsd` sử dụng.
- Giải thích được quorum, fencing và lý do không được bỏ qua chúng để tài nguyên “chạy cho được”.
- Thực hiện chuyển giao có kế hoạch, thử mất đường liên lạc trong lab và thu thập bằng chứng phục hồi.

Ví dụ chỉ dùng **một địa chỉ IP ảo và một tài nguyên Dummy**, không có cơ sở dữ liệu hoặc đĩa dùng chung. Dummy giúp quan sát trạng thái start/stop/monitor mà không xử lý dữ liệu nghiệp vụ. Kết quả bài này là nền cụm hoạt động, chưa phải một ứng dụng đã đạt HA.

Ubuntu khuyến nghị dùng `pcs` cho Pacemaker từ Ubuntu 23.04. Bài cố định môi trường ở 24.04 để tránh lấy cú pháp từ nhiều thế hệ phần mềm. Kiểm tra phiên bản thực tế trước khi làm theo. [Nguồn: hướng dẫn chuyển sang pcs của Ubuntu](https://ubuntu.com/server/docs/reference/high-availability/migrate-from-crmsh-to-pcs/).

> Chỉ thực hiện trên các VM mới, có quyền quản trị và được phép tắt cưỡng bức. Các phép thử fencing bên dưới có thể làm VM mất điện ngay, không qua shutdown của hệ điều hành. Không dùng tên, địa chỉ hoặc thông tin xác thực của hệ thống thật.

## 2. Kiến trúc lab

### 2.1. Máy và ba miền mạng

Chuẩn bị một máy chủ KVM/libvirt lab tên `hv1`, ba VM Ubuntu và một máy kiểm thử. Mỗi VM có khoảng 2 vCPU, 2 GiB RAM, đĩa hệ điều hành riêng; đây là mức khởi đầu cho ví dụ nhỏ, không phải cấu hình sizing cho sản xuất.

| Thành phần | Mạng quản trị, enp1s0 | Mạng Corosync, enp2s0 | Mạng dịch vụ, enp3s0 |
|---|---|---|---|
| ha1 | 10.50.0.11/24 | 10.60.0.11/24 | 10.70.0.11/24 |
| ha2 | 10.50.0.12/24 | 10.60.0.12/24 | 10.70.0.12/24 |
| ha3 | 10.50.0.13/24 | 10.60.0.13/24 | 10.70.0.13/24 |
| hv1 | 10.50.0.2/24 | Không cần IP trong mạng này | Không cần IP trong mạng này |
| Máy quản trị/kiểm thử | 10.50.0.10/24 | Không kết nối | 10.70.0.10/24 |
| VIP do Pacemaker quản lý | Không đặt ở đây | Không đặt ở đây | 10.70.0.100/24 |

Các tên miền VM trong libvirt lần lượt là `lab-ha1`, `lab-ha2`, `lab-ha3`. Tên miền VM không đồng nghĩa với hostname bên trong guest; phần fencing sẽ ánh xạ rõ hai loại tên.

Giả định thêm:

- Ba mạng nối vào ba bridge hoặc virtual switch riêng; mạng Corosync không có router ra Internet.
- Gateway/DNS lab `10.50.0.1` đã có và cho phép VM lấy gói APT, đồng bộ thời gian. Nếu dùng gateway khác, thay trước khi áp dụng Netplan.
- Mạng dịch vụ là cùng một miền lớp 2, cho phép địa chỉ IP/MAC chuyển giữa các VM và không chặn gratuitous ARP.
- `10.70.0.100` đã được dành riêng, không có trong DHCP và không thuộc máy nào khác.
- Có console của hypervisor ngay cả khi SSH vào guest bị mất.

```text
Máy quản trị
  |
  +-- 10.50.0.0/24: SSH, pcsd, SSH tới hv1 để fencing
  |        +-- hv1: libvirt quản lý lab-ha1, lab-ha2, lab-ha3
  |        +-- ha1 / ha2 / ha3
  |
Máy kiểm thử -- 10.70.0.0/24: VIP 10.70.0.100
                         |
                    ha1 / ha2 / ha3

ha1 <---------- 10.60.0.0/24 ----------> ha2 <----------> ha3
                  Corosync/Kronosnet
```

Mỗi VM có ba NIC nhưng vẫn nằm trên một hypervisor: lab **không chịu được hv1 hỏng**. Tách subnet cũng chưa chứng minh được tách miền lỗi vật lý nếu chúng dùng chung NIC, switch, nguồn điện hoặc uplink.

Đường quản trị và đường fencing cùng dùng mạng 10.50 trong ví dụ để giảm thiết bị. Do đó, mất toàn bộ mạng này sẽ làm fencing không khả dụng. Khi thiết kế hệ thống thật, cần đánh giá riêng đường quản trị ngoài băng, quyền điều khiển nguồn và các điểm lỗi chung.

### 2.2. Vai trò của từng thành phần

| Thành phần | Trách nhiệm | Điều không được suy ra |
|---|---|---|
| Corosync | Trao đổi thông điệp, xác định membership và cung cấp kết quả biểu quyết | Một nút im lặng chưa chắc đã tắt |
| Pacemaker | Quyết định vị trí tài nguyên, thực thi monitor và phục hồi theo chính sách | Không tự nhân bản dữ liệu ứng dụng |
| pcs/pcsd | Cấu hình và điều khiển cụm qua kênh quản trị | pcsd dừng không đồng nghĩa Corosync dừng |
| Resource agent | Cung cấp thao tác start, stop, monitor cho một loại tài nguyên | Monitor hời hợt không bảo đảm ứng dụng khỏe |
| Fence agent | Điều khiển cơ chế cô lập nút, ở đây là tắt/bật VM từ hv1 | SSH vào chính guest rồi gọi reboot không phải đường fencing đáng tin cậy |

Với ba nút, mỗi nút một phiếu và không dùng qdevice, đa số là hai phiếu. Nhánh hai nút có thể tiếp tục xử lý; nhánh một nút mất quorum phải tuân theo chính sách dừng tài nguyên. Quorum quyết định nhánh nào được hoạt động, còn fencing xác nhận nút không đáng tin đã bị cô lập. **Có quorum không thay thế được fencing.**

Cụm hai nút cần thiết kế biểu quyết riêng, thường phải xem xét cơ chế hai nút và thiết bị biểu quyết ngoài. Không áp dụng phép tính ba nút hoặc tùy tiện đổi expected votes cho cụm hai nút. [Nguồn: Pacemaker Explained, chính sách cụm](https://clusterlabs.org/projects/pacemaker/doc/2.1/Pacemaker_Explained/pdf/Pacemaker_Explained.pdf).

## 3. Chuẩn bị hệ điều hành và mạng

Các lệnh trong mục này chạy trên **từng VM**, trừ khi ghi rõ máy khác.

### 3.1. Nhận diện đúng máy trước khi sửa

Đặt hostname tương ứng `ha1`, `ha2`, `ha3`; ví dụ trên ha1:

```bash
sudo hostnamectl set-hostname ha1
hostnamectl
ip -br link
ip -br address
ip route
sudo netplan get
timedatectl status
```

Tạo snapshot hoặc bản sao lưu của từng VM trước khi cấu hình cụm. Không nhân bản một VM đã tham gia cụm thành nút mới vì có thể mang theo định danh và khóa của nút cũ.

Trong `/etc/hosts` trên cả ba VM, bổ sung các dòng sau bằng trình soạn thảo, giữ các mục localhost cần thiết và bỏ ánh xạ hostname trùng sang loopback nếu có:

```text
10.50.0.11 ha1
10.50.0.12 ha2
10.50.0.13 ha3
10.50.0.2  hv1
```

Xác minh:

```bash
hostname -s
getent hosts ha1 ha2 ha3 hv1
```

Tên nút phải duy nhất, ổn định và thống nhất trên cả cụm. Ở đây tên ha1/ha2/ha3 phân giải về mạng quản trị; địa chỉ Corosync sẽ được truyền riêng bằng `addr=`.

### 3.2. Cấu hình Netplan, không đụng vào VIP

Ví dụ cấu hình mạng đầy đủ của ha1:

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: false
      addresses: [10.50.0.11/24]
      routes:
        - to: default
          via: 10.50.0.1
      nameservers:
        addresses: [10.50.0.1]
    enp2s0:
      dhcp4: false
      addresses: [10.60.0.11/24]
    enp3s0:
      dhcp4: false
      addresses: [10.70.0.11/24]
```

Trên ha2 và ha3, đổi đuôi địa chỉ thành .12 và .13. Thay tên NIC theo kết quả `ip -br link`, không giả định mọi VM đều có cùng tên NIC.

Sửa cấu hình đang quản lý các NIC trong `/etc/netplan/`, hoặc hợp nhất thành một file lab sau khi đã sao lưu. Không thêm file chồng lên cấu hình DHCP/default route cũ mà chưa xem cấu hình hợp nhất. Nếu cloud-init đang sinh lại mạng, cần xử lý quyền sở hữu cấu hình trước, thay vì để lần khởi động sau ghi đè thay đổi.

**Không khai báo VIP 10.70.0.100 trong Netplan, DHCP hoặc script khởi động.** Chỉ Pacemaker được phép gắn/gỡ VIP.

Giả sử đã hợp nhất vào `/etc/netplan/60-ha-lab.yaml`:

```bash
sudo chmod 600 /etc/netplan/60-ha-lab.yaml
sudo netplan generate
sudo netplan try --timeout 120
```

Thực hiện từ console, kiểm tra SSH và tuyến đường trước khi xác nhận. Nếu `netplan try` hết hạn, kiểm tra cả mạng đang chạy lẫn file trên đĩa; không mặc định rằng mọi thay đổi đã được phục hồi đúng. [Nguồn: cấu hình địa chỉ tĩnh của Netplan](https://netplan.readthedocs.io/en/stable/examples/#how-to-configure-a-static-ip-address-on-an-interface), [netplan-try trên Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man8/netplan-try.8.html).

### 3.3. Kiểm tra đúng đường đi

Trên ha1:

```bash
ip route get 10.50.0.12
ip route get 10.60.0.12
ip route get 10.70.0.12
ping -c 3 -I enp2s0 10.60.0.12
ping -c 3 -I enp2s0 10.60.0.13
```

Kỳ vọng ba đích lần lượt đi qua enp1s0, enp2s0, enp3s0. Lặp lại kiểm tra từ ha2 và ha3. Ping thành công chỉ xác nhận một phần kết nối; chưa xác nhận UDP của Corosync đi qua firewall hoặc MTU hoạt động tốt.

Kiểm tra đồng bộ thời gian trên cả ba nút trước khi thử lỗi. Dòng thời gian log lệch nhau làm khó xác định nút nào phát hiện sự cố trước, dù bản thân đồng bộ giờ không thay cho cơ chế membership.

## 4. Cài gói và giới hạn truy cập

### 4.1. Cài bộ phần mềm cùng thế hệ

Trên cả ba VM:

```bash
sudo apt update
sudo apt install pacemaker corosync pcs resource-agents-base fence-agents-virsh
pcs --version
corosync -v
dpkg-query -W pacemaker corosync pcs resource-agents-base fence-agents-virsh
sudo systemctl enable --now pcsd
sudo passwd hacluster
```

Đặt một mật khẩu mạnh, riêng cho lab cho tài khoản `hacluster` trên các nút để phục vụ bước xác thực. Không đưa mật khẩu vào tham số `-p` hoặc chép vào tài liệu/log lệnh.

Gói `fence-agents-virsh` có trong Ubuntu 24.04; nếu APT không tìm thấy, kiểm tra nguồn gói và phiên bản Ubuntu, không tải agent ngẫu nhiên từ blog. [Nguồn: danh mục gói Ubuntu noble](https://packages.ubuntu.com/noble/fence-agents-virsh).

Nếu trình cài đặt đã khởi động Corosync/Pacemaker mặc định trên **VM mới chưa có cụm**, dừng chúng trước khi setup:

```bash
sudo systemctl stop pacemaker corosync
```

Nếu máy đã có cấu hình/tài nguyên cụm của người khác, dừng bài thực hành tại đây và dùng VM mới. Không dùng `--force` để chiếm hoặc ghi đè cụm đang tồn tại.

### 4.2. Ma trận firewall tối thiểu

| Kênh | Luồng cần cho lab |
|---|---|
| SSH vào guest | Máy quản trị 10.50.0.10 tới 22/TCP trên NIC quản trị |
| pcsd | Các nút tới nhau trên 2224/TCP qua mạng 10.50 |
| Corosync KNET/UDP, link 0 | Các nút tới nhau trên 5405/UDP qua mạng 10.60 |
| Fencing | Các nút tới 22/TCP của hv1 qua mạng 10.50 |
| Kiểm thử VIP | ICMP từ 10.70.0.10; chưa mở HTTP vì chưa có web server |

Bài này không dùng Pacemaker Remote hoặc DLM, nên không mở các cổng của chúng theo danh sách “mọi cổng HA”.

Nếu dùng UFW trên VM lab mới, thêm luật SSH trước khi bật mặc định chặn. Ví dụ áp dụng trên từng VM:

```bash
sudo ufw allow in on enp1s0 from 10.50.0.10 to any port 22 proto tcp

for peer in 10.50.0.11 10.50.0.12 10.50.0.13; do
  sudo ufw allow in on enp1s0 from "$peer" to any port 2224 proto tcp
done

for peer in 10.60.0.11 10.60.0.12 10.60.0.13; do
  sudo ufw allow in on enp2s0 from "$peer" to any port 5405 proto udp
done

sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw enable
sudo ufw status verbose
```

Các lệnh này không xóa luật mở rộng đã có. Rà soát cả luật IPv4/IPv6 và kiểm tra chính sách ICMP nếu ping bị chặn; không tắt firewall để che lỗi. Trên hv1, chỉ cho phép SSH quản trị và SSH fencing từ những địa chỉ đã nêu, không công khai tài khoản fencing ra Internet.

KNET được chọn rõ trong bước setup tiếp theo, với một link UDP cổng 5405. Không lấy yêu cầu cổng của chế độ multicast UDP cũ áp dụng máy móc vào KNET. [Nguồn: corosync.conf của Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man5/corosync.conf.5.html).

## 5. Tạo cụm, tách địa chỉ pcsd khỏi địa chỉ Corosync

Chạy từ **ha1**, với cả ba VM đang hoạt động.

### 5.1. Xác thực qua mạng quản trị

```bash
sudo pcs host auth \
  ha1 addr=10.50.0.11 \
  ha2 addr=10.50.0.12 \
  ha3 addr=10.50.0.13 \
  -u hacluster
```

Nhập mật khẩu khi được hỏi. Bước này phục vụ giao tiếp với pcsd. Nó không có nghĩa là phải dùng cùng các địa chỉ ấy cho lưu lượng membership.

### 5.2. Khai báo địa chỉ liên lạc của cụm

```bash
sudo pcs cluster setup lab-ha \
  ha1 addr=10.60.0.11 \
  ha2 addr=10.60.0.12 \
  ha3 addr=10.60.0.13 \
  transport knet \
  link linknumber=0 mcastport=5405 transport=udp
```

Nếu lệnh báo máy đã thuộc cụm hoặc có cấu hình cũ, **không thêm `--force` rồi chạy lại ngay**. Phải xác minh nguồn cấu hình. Chỉ với ba VM vừa tạo, chưa có tài nguyên và đã có snapshot, mới cân nhắc ghi đè cấu hình mặc định của gói sau khi đọc kỹ cảnh báo. Với bất kỳ cấu hình không rõ nguồn gốc nào, thay bằng VM lab sạch.

Khởi động và bật tự khởi động:

```bash
sudo pcs cluster start --all
sudo pcs cluster enable --all
sudo pcs status --full
sudo pcs cluster config
sudo corosync-cfgtool -s
sudo corosync-quorumtool -s
```

Cần nhìn thấy ba nút Online, quorum đạt và link 0 dùng các IP 10.60. Không ép kỳ vọng một nút cụ thể làm DC: DC là vai trò điều phối của Pacemaker, không phải “máy chủ chính” được đặt cố định.

`pcs` thực hiện việc tạo và phân phối cấu hình/khóa cho cụm. Không tự ghi ba file corosync.conf khác nhau, không chép authkey vào tài liệu. Cú pháp địa chỉ và tùy chọn link được mô tả trong [pcs(8) của Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man8/pcs.8.html).

### 5.3. Giữ hàng rào an toàn

```bash
sudo pcs property set stonith-enabled=true
sudo pcs property set no-quorum-policy=stop
```

Chưa tạo tài nguyên dịch vụ ở bước này. Cảnh báo chưa có thiết bị fencing là việc cần hoàn tất, không phải lý do để đặt `stonith-enabled=false`. Một cụm không có fencing không kiểm chứng được đầy đủ tình huống nút mất liên lạc nhưng vẫn chạy. [Nguồn: ClusterLabs, Configure Fencing](https://clusterlabs.org/projects/pacemaker/doc/2.1/Clusters_from_Scratch/html/fencing.html).

## 6. Fencing VM qua hypervisor lab

### 6.1. Vì sao điều khiển từ hv1?

Từ ha2, agent kết nối SSH vào **hv1**, rồi yêu cầu libvirt tắt/bật miền VM của ha1. Nó không cần hệ điều hành ha1 trả lời SSH. Vì vậy ha1 bị treo hoặc mất mạng Corosync vẫn có thể bị cô lập.

Trong bài này hv1 phải là hypervisor riêng cho ba VM dùng một lần. Tài khoản được cấp quyền virsh bên dưới có quyền quản trị ảo hóa rất mạnh, **không phải tài khoản chỉ đọc**. Không cấp kiểu quyền này trên hypervisor chứa máy sản xuất hoặc VM của người khác.

### 6.2. Chuẩn bị tài khoản và khóa

Trên hv1, xác nhận ba domain có tên đúng:

```bash
sudo virsh -c qemu:///system list --all
```

Tạo tài khoản riêng nếu chưa có:

```bash
sudo adduser --disabled-password --gecos "" ha-fence
sudo install -d -m 700 -o ha-fence -g ha-fence /home/ha-fence/.ssh
sudo visudo -f /etc/sudoers.d/ha-fence-lab
```

Nội dung sudoers cho **hypervisor lab chuyên dụng**:

```sudoers
ha-fence ALL=(root) NOPASSWD: /usr/bin/virsh
```

Kiểm tra cấu hình sudoers sau khi lưu:

```bash
sudo chmod 440 /etc/sudoers.d/ha-fence-lab
sudo visudo -cf /etc/sudoers.d/ha-fence-lab
```

Trên từng VM, tạo khóa riêng cho tự động hóa, không ghi đè khóa đã có:

```bash
sudo install -d -m 700 /root/.ssh
sudo ssh-keygen -t ed25519 -N '' -f /root/.ssh/ha-fence
sudo cat /root/.ssh/ha-fence.pub
```

Nếu đường dẫn đã tồn tại, dừng để xác minh thay vì chấp nhận overwrite. Khóa không có passphrase vì agent cần chạy không tương tác; bảo vệ private key bằng quyền root-only và không đưa vào Git.

Trên hv1, dùng `sudoedit /home/ha-fence/.ssh/authorized_keys` để đặt ba public key. Mỗi key trên một dòng, giới hạn theo IP nguồn tương ứng, ví dụ dòng cho ha1 có dạng:

```text
from="10.50.0.11",no-agent-forwarding,no-port-forwarding,no-X11-forwarding ssh-ed25519 PUBLIC_KEY_CUA_HA1
```

Thay toàn bộ phần public key mẫu bằng public key thực; làm tương tự cho .12 và .13. Không chặn PTY tùy tiện vì agent có thể dùng phiên shell tương tác. Sau khi lưu:

```bash
sudo chown ha-fence:ha-fence /home/ha-fence/.ssh/authorized_keys
sudo chmod 600 /home/ha-fence/.ssh/authorized_keys
```

Trên mỗi VM, kết nối dưới quyền root để lưu host key đúng nơi agent sẽ dùng:

```bash
sudo ssh -i /root/.ssh/ha-fence ha-fence@10.50.0.2 \
  'sudo -n /usr/bin/virsh -c qemu:///system list --all'
```

Đối chiếu fingerprint SSH của hv1 qua console đáng tin trước khi chấp nhận lần đầu. Không dùng `StrictHostKeyChecking=no`. Kiểm tra tài khoản không bị profile shell in ra nội dung làm hỏng phiên agent.

### 6.3. Kiểm tra agent không gây gián đoạn trước

Trên từng VM:

```bash
sudo pcs stonith describe fence_virsh
sudo fence_virsh --ip=10.50.0.2 --username=ha-fence \
  --identity-file=/root/.ssh/ha-fence --use-sudo \
  --plug=lab-ha1 --action=status
```

Lặp thao tác `status` cho lab-ha2 và lab-ha3. Đây mới là kiểm tra truy cập/trạng thái, chưa chứng minh quyền tắt VM thực sự có tác dụng.

Các tham số `ip`, `username`, `identity_file`, `plug`, `use_sudo` được agent cung cấp. Đường dẫn khóa giống nhau trên các VM, nhưng nội dung khóa có thể khác nhau. [Nguồn: fence_virsh(8) trên Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man8/fence_virsh.8.html).

### 6.4. Khai báo thiết bị và ánh xạ mục tiêu

Chạy một lần từ ha1:

```bash
sudo pcs stonith create fence-ha1 fence_virsh \
  ip=10.50.0.2 username=ha-fence \
  identity_file=/root/.ssh/ha-fence use_sudo=1 \
  pcmk_host_check=static-list pcmk_host_list=ha1 \
  pcmk_host_map="ha1:lab-ha1" pcmk_host_argument=plug \
  op monitor interval=60s

sudo pcs stonith create fence-ha2 fence_virsh \
  ip=10.50.0.2 username=ha-fence \
  identity_file=/root/.ssh/ha-fence use_sudo=1 \
  pcmk_host_check=static-list pcmk_host_list=ha2 \
  pcmk_host_map="ha2:lab-ha2" pcmk_host_argument=plug \
  op monitor interval=60s

sudo pcs stonith create fence-ha3 fence_virsh \
  ip=10.50.0.2 username=ha-fence \
  identity_file=/root/.ssh/ha-fence use_sudo=1 \
  pcmk_host_check=static-list pcmk_host_list=ha3 \
  pcmk_host_map="ha3:lab-ha3" pcmk_host_argument=plug \
  op monitor interval=60s

sudo pcs constraint location fence-ha1 avoids ha1=INFINITY
sudo pcs constraint location fence-ha2 avoids ha2=INFINITY
sudo pcs constraint location fence-ha3 avoids ha3=INFINITY
sudo pcs status --full
sudo pcs cluster verify --full
```

Ánh xạ nghĩa là yêu cầu fence nút ha1 sẽ nhắm domain lab-ha1. Ràng buộc tránh đặt thiết bị trên chính mục tiêu để việc theo dõi thiết bị không phụ thuộc vào nút cần cô lập. Ví dụ cấu hình virsh và ràng buộc vị trí được Ubuntu trình bày trong [Pacemaker fence agents](https://ubuntu.com/os/docs/latest/reference/high-availability/pacemaker-fence-agents/#fence-virsh).

### 6.5. Kiểm thử fencing thật, từng nút một

**Chưa có tài nguyên dịch vụ.** Mở console hv1 và xác minh lại tên domain. Từ ha2, thử ha1:

```bash
sudo pcs stonith fence ha1
sudo pcs stonith history
sudo pcs status --full
```

Quan sát trên hv1 rằng đúng lab-ha1 đã bị tắt/bật; chỉ dòng “success” trong CLI chưa đủ. Sau đó chờ ha1 Online trở lại, quorum đạt, không còn lỗi chưa xử lý. Nếu dịch vụ cụm chưa tự khởi động, kiểm tra console và dùng `sudo pcs cluster start ha1` từ nút còn hoạt động.

Tiếp tục thử ha2 từ ha3, rồi ha3 từ ha1, mỗi lần chờ cụm ổn định trước lần kế tiếp. Không thử đồng thời hai mục tiêu. Nếu một mục tiêu không fence được hoặc bị ánh xạ sai, dừng ở đây, sửa quyền/địa chỉ/ánh xạ, chưa được tạo VIP.

## 7. Ví dụ tập trung: nhóm VIP và Dummy

### 7.1. Xác minh agent và địa chỉ

Trên ha1:

```bash
sudo pcs resource describe ocf:heartbeat:IPaddr2
sudo pcs resource describe ocf:pacemaker:Dummy
```

Xác minh các agent có trên mọi nút. Kiểm tra bằng quản lý địa chỉ của lab và các VM rằng VIP chưa được dùng; “ping không trả lời” riêng lẻ không chứng minh địa chỉ rảnh.

Tạo hai tài nguyên ở trạng thái dừng, ghép nhóm rồi mới bật:

```bash
sudo pcs resource create lab-vip ocf:heartbeat:IPaddr2 \
  ip=10.70.0.100 cidr_netmask=24 nic=enp3s0 \
  op monitor interval=10s timeout=20s \
  meta target-role=Stopped

sudo pcs resource create lab-dummy ocf:pacemaker:Dummy \
  op monitor interval=10s timeout=20s \
  meta target-role=Stopped

sudo pcs resource group add lab-service lab-vip lab-dummy
sudo pcs resource enable lab-service --wait=60
sudo pcs status --full
```

Nhóm đặt hai tài nguyên trên cùng nút, khởi động theo thứ tự VIP rồi Dummy, dừng theo thứ tự ngược lại. Không clone nhóm này: mục tiêu là active-passive, đúng một nút sở hữu VIP. IPaddr2 là agent quản lý địa chỉ, không phải một dịch vụ HTTP. [Nguồn: ClusterLabs, Clusters from Scratch](https://clusterlabs.org/projects/pacemaker/doc/2.1/Clusters_from_Scratch/pdf/Clusters_from_Scratch.pdf).

### 7.2. Bằng chứng cần thu thập

Trên cả ba VM:

```bash
ip -4 address show dev enp3s0
```

Trên máy kiểm thử 10.70.0.10:

```bash
ping -c 5 10.70.0.100
ip neigh show 10.70.0.100
```

Kỳ vọng:

1. lab-service có VIP và Dummy cùng Started trên một nút.
2. Chỉ nút đó có 10.70.0.100 trên enp3s0.
3. Máy kiểm thử truy cập được VIP qua mạng dịch vụ.
4. Corosync vẫn dùng mạng 10.60, không dùng NIC mang VIP.
5. Không có lỗi fencing hoặc monitor chưa giải quyết.

Dummy không mở cổng mạng. Vì vậy không dùng `curl` để kết luận nó hỏng. Muốn HA cho ứng dụng thật phải bổ sung agent phù hợp, kiểm tra sức khỏe nghiệp vụ, dữ liệu, phụ thuộc và cơ chế client kết nối lại.

## 8. Thử chuyển giao và sự cố có kiểm soát

Lập bảng ghi thời điểm bắt đầu, nút sở hữu nhóm trước/sau, tình trạng quorum, sự kiện fencing và số lần kiểm tra VIP thất bại. Không cam kết một thời gian phục hồi cố định từ cấu hình mẫu: còn có timeout, thời gian fence, khởi động tài nguyên và cập nhật ARP.

### 8.1. Chuyển giao có kế hoạch bằng standby

Giả sử `pcs status` cho biết nhóm đang ở ha1:

```bash
sudo pcs node standby ha1 --wait=60
sudo pcs status --full
```

Nhóm cần chuyển sang ha2 hoặc ha3 và VIP vẫn chỉ xuất hiện một nơi. Sau khi quan sát:

```bash
sudo pcs node unstandby ha1
sudo pcs status --full
```

Unstandby cho phép ha1 nhận tài nguyên trở lại; không bắt buộc nhóm quay về ngay. Không coi lựa chọn ở lại nút hiện tại là lỗi. Standby là phép thử chuyển giao sạch, **không chứng minh fencing khi nút treo**.

### 8.2. Mất riêng đường Corosync của nút đang giữ nhóm

Chỉ thử sau khi cả ba mục tiêu đã vượt qua kiểm thử fencing thật, cụm có quorum và có console. Chọn đúng nút đang giữ nhóm. Ví dụ vẫn là ha1, chạy từ console ha1:

```bash
sudo ip link set enp2s0 down
```

Không hạ enp1s0 hoặc enp3s0. Theo thiết kế, SSH quản trị qua 10.50 vẫn có thể hoạt động trong lúc Corosync bị cô lập, cho thấy “SSH còn sống” không đồng nghĩa “nút vẫn là thành viên hợp lệ”.

Quan sát trên ha2/ha3 và hv1:

- Hai nút còn lại giữ được đa số.
- Nút bị cô lập được fencing trước khi cụm phục hồi quyền sở hữu tài nguyên chưa xác định.
- Nhóm chạy trên một nút còn lại, VIP không tồn tại đồng thời ở hai nơi.
- Sau reboot, ha1 khôi phục NIC theo Netplan và có thể gia nhập lại.

Mở lại console nếu cần:

```bash
sudo ip link set enp2s0 up
sudo corosync-cfgtool -s
sudo pcs status --full
```

Không chạy tay `ip address add` để “cứu VIP” và không sửa quorum trong khi hai nhánh chưa hợp nhất. Nếu thấy fencing lỗi hoặc hai nơi cùng giữ VIP, dừng phép thử và dùng console hypervisor cô lập nút nghi vấn trước khi tiếp tục.

### 8.3. Phân biệt các loại mất kết nối

| Hiện tượng | Cách hiểu và kiểm tra |
|---|---|
| pcsd ngừng nhưng Corosync vẫn thông | Kênh cấu hình từ xa bị ảnh hưởng; membership và tài nguyên có thể vẫn hoạt động |
| Mất NIC dịch vụ trên nút giữ VIP | Membership có thể còn đủ; phải xem agent phát hiện gì và client có truy cập được không |
| Mất mạng quản trị tới hv1 | Không thể bảo đảm fencing; không được tự nhận là nút mất liên lạc đã an toàn |
| Cụm ba nút chỉ còn một nút liên lạc | Mất đa số; chính sách stop ưu tiên an toàn hơn duy trì dịch vụ bằng mọi giá |
| Toàn bộ hv1 bị tắt | Tất cả VM mất cùng lúc; bài lab không có miền lỗi vật lý dự phòng |

Không cần tạo mọi loại lỗi trong một buổi. Sau mỗi phép thử, trả cụm về ba nút Online, quorum đạt và không còn trạng thái lỗi trước khi làm phép tiếp theo.

## 9. Chẩn đoán theo lớp

Trước khi cleanup, lưu trạng thái và log liên quan trên các nút:

```bash
sudo pcs status --full
sudo pcs cluster config
sudo corosync-cfgtool -s
sudo corosync-quorumtool -s
sudo pcs stonith history
sudo journalctl -u corosync -u pacemaker -u pcsd --since "-15 min"
```

| Dấu hiệu | Kiểm tra trước | Tránh làm |
|---|---|---|
| host auth thất bại | IP quản trị, 2224/TCP, pcsd, mật khẩu, đồng hồ | Đổi Corosync sang mạng quản trị chỉ để auth thành công |
| Nút không Online | Tên nút, IP 10.60, link/MTU, firewall, log Corosync | Hạ timeout liên tục hoặc mở mọi cổng |
| Tài nguyên không chạy | Quorum, STONITH, target-role, standby, lỗi operation | Tắt fencing hoặc dùng debug-start để ép chạy |
| Fence agent status tốt nhưng fence lỗi | Quyền virsh, đúng domain, SSH root context, log hv1 | Cho rằng đọc được trạng thái đồng nghĩa tắt được VM |
| VIP tồn tại nhưng client không truy cập được | NIC dịch vụ, lớp 2, IP trùng, ARP, chính sách anti-spoofing | Thêm VIP bằng tay vào nút thứ hai |

Chỉ sau khi đã sửa nguyên nhân mới cleanup tài nguyên bị lỗi, ví dụ:

```bash
sudo pcs resource cleanup lab-vip
sudo pcs status --full
```

Cleanup xóa thông tin lỗi và yêu cầu kiểm tra lại; nó không sửa mạng hay quyền truy cập. Việc lặp cleanup sẽ làm mất dấu vết cần chẩn đoán.

Muốn xác minh tách mạng bằng quan sát, có thể dùng bản bắt gói ngắn trong lab:

```bash
sudo tcpdump -ni enp2s0 udp port 5405 -c 20
```

Cài `tcpdump` bằng APT nếu cần. Không bắt gói không giới hạn hoặc thu lưu lượng ngoài phạm vi được phép; lưu lượng trên NIC đúng là bằng chứng bổ sung, vẫn phải đối chiếu cấu hình link và định tuyến.

## 10. Lưu cấu hình, kết thúc và tiêu chí đạt

Xuất CIB trước khi thay đổi lớn, bảo vệ vì nó có thể chứa thông tin cấu hình nhạy cảm:

```bash
sudo pcs cluster cib /root/lab-ha-cib.xml
sudo chmod 600 /root/lab-ha-cib.xml
```

CIB là cấu hình Pacemaker, không phải bản sao lưu toàn bộ Netplan, khóa Corosync, khóa SSH và thiết lập hypervisor. Ghi lại các phần ấy theo quy trình bảo mật riêng; không đưa private key vào báo cáo bài học.

Khi kết thúc lab, dừng nhóm trước rồi dừng cụm:

```bash
sudo pcs resource disable lab-service --wait=60
sudo pcs status --full
sudo pcs cluster stop --all
```

Xác minh VIP đã được gỡ. Nếu bỏ lab, thu hồi public key và quyền sudoers fencing trên hv1. Nếu khôi phục snapshot, dừng toàn bộ lab trước và khôi phục nhất quán các nút; không cho một ảnh cũ tự gia nhập vào cụm đang chạy để thử vận may.

### Checklist hoàn thành

- [ ] Hai kênh pcsd và Corosync sử dụng đúng hai subnet khác nhau.
- [ ] Gateway mặc định không được đặt lên mạng Corosync.
- [ ] Ba nút có tên duy nhất, thời gian đồng bộ, IP đúng bảng.
- [ ] Cụm đủ ba thành viên và đạt quorum.
- [ ] STONITH bật, no-quorum-policy là stop.
- [ ] Mỗi VM đã được fence thật từ một nút khác, đúng domain và khôi phục được.
- [ ] Nhóm VIP + Dummy hoạt động trên đúng một nút.
- [ ] Standby chuyển giao được; mất link Corosync được quan sát riêng.
- [ ] Có bằng chứng client, quorum, fencing và log, không chỉ ảnh “Online”.
- [ ] Nhận diện được giới hạn một hypervisor và chưa tuyên bố HA cho dữ liệu.

## 11. Bài tự kiểm tra

**Đề bài**

1. `pcs host auth` thành công nhưng Corosync chỉ thấy một nút. Nêu ba kiểm tra phân biệt hai kênh mạng.
2. ha1 vẫn SSH được sau khi mất mạng 10.60. Vì sao không được bỏ qua fencing?
3. Có ba nút nhưng cùng trên hv1. Thử nghiệm nào chứng minh failover tài nguyên, và lỗi nào lab vẫn không chịu được?
4. VIP ping được sau chuyển giao có đủ kết luận một cơ sở dữ liệu đạt HA không?

**Gợi ý đối chiếu**

1. Đối chiếu địa chỉ `addr=` khi setup; kiểm tra tuyến/NIC 10.60; kiểm tra UDP 5405 và trạng thái link trên các nút. Kênh pcsd 2224 thông không xác nhận kênh Corosync.
2. Hệ điều hành còn sống và có thể vẫn giữ tài nguyên. Quorum chọn nhánh hợp lệ, fencing mới cung cấp cơ chế cô lập nút không đáng tin.
3. Standby và mất link liên lạc kiểm tra hai loại chuyển giao khác nhau. Mất hv1 vẫn làm cả ba VM mất, không có HA ở lớp hypervisor.
4. Không. VIP chỉ kiểm tra lớp địa chỉ; cần đánh giá dữ liệu, trạng thái ứng dụng, giao dịch, monitor nghiệp vụ và client reconnect.

**Điểm cần nhớ:** tách đường quản trị giúp quan sát và xử lý sự cố khi mạng liên lạc bị hỏng; quorum và fencing giữ an toàn cho quyền sở hữu tài nguyên. Ba yếu tố này phải được kiểm thử cùng nhau, không thay thế cho nhau.

