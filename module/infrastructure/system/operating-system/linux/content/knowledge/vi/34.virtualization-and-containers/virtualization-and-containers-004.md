# Quản lý mạng, storage pool và đĩa ảo trong libvirt

## 1. Mục tiêu và phạm vi

Trong chương **Ảo hóa và container**, bài này tập trung vào tài nguyên của máy ảo QEMU/KVM do libvirt quản lý trên Ubuntu. Container dùng chung nhân với máy chủ và không được quản trị bằng mô hình đĩa máy ảo trong bài này.

Sau bài học, bạn có thể:

- Chọn kiểu mạng phù hợp, đọc XML mạng và phân biệt mạng đã khai báo với mạng đang hoạt động.
- Giải thích quan hệ giữa storage pool, volume, đĩa của máy ảo và filesystem bên trong máy ảo.
- Tạo một mạng nội bộ, một pool dạng thư mục và một đĩa phụ qcow2; gắn chúng vào máy ảo thử nghiệm.
- Tăng dung lượng đĩa khi máy ảo đã tắt, kiểm tra ở cả host và guest.
- Chẩn đoán theo từng tầng và thu hồi đúng tài nguyên mà không nhầm tháo đĩa với xóa dữ liệu.

**Host** là Ubuntu chạy libvirt; **guest** là Ubuntu bên trong máy ảo; **domain** là đối tượng máy ảo trong libvirt. Mọi lệnh thực hành đều được ghi rõ nơi chạy. Không dùng các lệnh thay đổi tài nguyên trên máy sản xuất hoặc tài nguyên không thuộc quyền quản trị của bạn.

## 2. Nhìn đúng các lớp tài nguyên

Sơ đồ sau dùng tên của bài thực hành:

~~~text
Mạng:
NIC trong guest (virtio, MAC 52:54:00:34:04:10)
    ↕ thiết bị tap trên host
Bridge virbr88 ← mạng libvirt labnet004
    ↕
Host 192.168.188.1/24
Không có forward ra LAN/Internet

Lưu trữ:
Filesystem của host
    └── /var/lib/libvirt/images/labpool004/  ← pool labpool004, kiểu dir
         └── data004.qcow2                  ← volume
              ↕ domain XML
           target vdb, bus virtio
              ↕
           /dev/vdb trong guest
              └── partition/LVM/filesystem nếu người quản trị tạo
~~~

Một volume tồn tại chưa làm guest có thêm đĩa. Cần thêm thiết bị disk tham chiếu đến volume trong cấu hình domain. Ngược lại, tháo disk khỏi domain không tự xóa volume.

Một mạng tồn tại cũng chưa làm guest có kết nối. Cần NIC của domain nối vào đúng mạng, driver hoạt động và guest có cấu hình IP phù hợp. Vì vậy, khi gặp lỗi, hãy xác định lỗi nằm ở **đối tượng libvirt**, **thiết bị nối vào domain**, hay **hệ điều hành guest**.

Luôn xác định URI kết nối. Bài này dùng `qemu:///system`; `qemu:///session` là một không gian quản lý khác. Không thấy máy ảo hoặc pool có thể chỉ là đang kết nối sai URI. Ubuntu giải thích hai phạm vi này trong [hướng dẫn libvirt](https://documentation.ubuntu.com/server/how-to/virtualisation/libvirt/).

## 3. Quản lý mạng libvirt

### 3.1. Chọn kiểu kết nối

| Kiểu | Ý nghĩa vận hành | Tình huống phù hợp |
|---|---|---|
| Isolated | Không khai báo phần tử `forward`; các guest cùng mạng và host có thể trao đổi | Lab nội bộ không cần Internet |
| NAT | Host dịch địa chỉ cho lưu lượng guest đi ra; chiều vào cần thiết kế riêng | Guest cần tải gói nhưng không cần xuất hiện trực tiếp trên LAN |
| Routed | Không dịch địa chỉ; mạng phía ngoài cần đường về subnet của guest | Hạ tầng có người quản lý định tuyến |
| Existing bridge | Nối guest vào bridge có sẵn; IP/DHCP thường do LAN cung cấp | Guest cần tham gia trực tiếp mạng nội bộ đã được cấp phép |

Trong kiểu existing bridge, bridge của host phải được cấu hình trước, có thể bằng Netplan trên Ubuntu. Khai báo libvirt không tự thay thế toàn bộ cấu hình mạng của host. Đừng chuyển NIC quản trị của host vào bridge qua SSH khi chưa có phương án console và khôi phục.

Mạng isolated không phải hộp cách ly tuyệt đối: guest vẫn có thể gọi dịch vụ mà host mở trên mạng đó. Một guest có NIC thứ hai, một router hay một proxy cũng có thể tạo đường ra ngoài. Lab bên dưới chỉ dùng một NIC nội bộ và tắt dịch vụ DNS của mạng để không sử dụng host làm bộ chuyển tiếp DNS.

Cấu trúc XML và các chế độ kết nối được quy định trong [Network XML format của libvirt](https://libvirt.org/formatnetwork.html).

### 3.2. Ba trạng thái cần đọc riêng

- **Persistent**: đã lưu định nghĩa để còn tồn tại qua vòng đời daemon/host.
- **Active**: mạng đang được khởi động và có tài nguyên runtime.
- **Autostart**: libvirt sẽ tự khởi động mạng khi dịch vụ khởi động.

Ví dụ, một mạng có thể persistent nhưng inactive, hoặc active nhưng không autostart. `net-define` và `net-start` là hai bước khác nhau; `net-create` tạo mạng transient. Lab dùng định nghĩa persistent để dễ kiểm tra, nhưng không bật autostart nhằm tránh để lại mạng tự chạy sau buổi học.

Các lệnh đọc thường dùng:

~~~bash
sudo virsh --connect qemu:///system net-list --all
sudo virsh --connect qemu:///system net-info labnet004
sudo virsh --connect qemu:///system net-dumpxml labnet004
sudo virsh --connect qemu:///system net-dumpxml labnet004 --inactive
sudo virsh --connect qemu:///system net-dhcp-leases labnet004
~~~

`net-dhcp-leases` phản ánh lease do dịch vụ DHCP của mạng quản lý, không phải danh sách chắc chắn của mọi guest. Guest đặt IP tĩnh có thể không xuất hiện.

### 3.3. Thay đổi live và persistent

Đối với lệnh gắn thiết bị vào domain:

| Tùy chọn | Phạm vi thay đổi |
|---|---|
| `--config` | Cấu hình persistent cho lần khởi động tiếp theo |
| `--live` | Máy ảo đang chạy |
| `--live --config` | Cả hai, nếu thao tác và hypervisor hỗ trợ |
| `--current` | Phụ thuộc trạng thái hiện tại của domain |

Không mặc định rằng một thao tác hotplug đã được lưu lâu dài. Trong lab, guest luôn tắt trước khi gắn/tháo thiết bị, và dùng `--config` để giảm số trạng thái phải xử lý.

Chỉnh định nghĩa mạng bằng `net-edit` cũng không bảo đảm mọi thay đổi đã vào mạng đang chạy. Với mạng dùng chung, cần đánh giá tác động trước khi dừng/khởi động lại; một số phần tử có thể cập nhật bằng `net-update`, nhưng không phải mọi cấu trúc đều hỗ trợ.

Tra cú pháp của đúng phiên bản đang cài bằng `virsh help TEN_LENH`; các tùy chọn và vòng đời được mô tả trong [manual virsh](https://libvirt.org/manpages/virsh.html).

## 4. Storage pool, volume và đĩa guest

### 4.1. Pool là lớp quản lý, không phải một filesystem mới

Pool mô tả nơi hoặc backend chứa volume. Với pool kiểu `dir`, đó là thư mục đã tồn tại trên host. Việc khai báo pool không định dạng lại filesystem của host và không tự đặt quota riêng cho thư mục đó.

Một số backend thường gặp:

| Kiểu pool | Backend | Điều cần cân nhắc |
|---|---|---|
| `dir` | Thư mục trên filesystem của host | Dễ thực hành; phụ thuộc dung lượng và quyền truy cập của filesystem chứa thư mục |
| `fs` | Filesystem trên một thiết bị khối | Phải quản lý đúng thiết bị và mount |
| `netfs` | Chia sẻ mạng, chẳng hạn NFS | Cần theo dõi mạng, mount và quyền trên máy phục vụ |
| `logical` | LVM volume group | Thao tác tác động tới logical volume, không phải file thông thường |
| `rbd` | Ceph RBD | Cần hạ tầng, xác thực và vận hành Ceph phù hợp |

Không áp dụng lệnh dành cho pool thư mục sang pool đĩa vật lý hoặc LVM. Khả năng tạo/xóa volume khác nhau theo backend. Xem mô hình trong [Storage Management](https://libvirt.org/storage.html) và [định dạng XML pool/volume](https://libvirt.org/formatstorage.html).

### 4.2. Dung lượng nhìn từ host và guest khác nhau

- **Capacity**: dung lượng logic được cung cấp, ví dụ đĩa 2 GiB.
- **Allocation**: lượng lưu trữ đã được cấp phát theo cách backend báo cáo.
- **Available của pool**: không gian còn khả dụng ở backend, không phải tổng các capacity chưa dùng.
- **Dung lượng filesystem trong guest**: phụ thuộc partition, LVM và filesystem bên trong.

Đĩa qcow2 có thể tăng lượng dữ liệu chiếm trên host khi guest ghi. Đĩa raw cũng có thể sparse nếu cách tạo và filesystem hỗ trợ. Đuôi tên `.qcow2` không chứng minh định dạng thật; hãy khai báo định dạng rõ và kiểm tra bằng công cụ.

Ví dụ tính toán do bài học đặt ra: filesystem host có 20 GiB còn trống, tạo 10 đĩa sparse có capacity 5 GiB mỗi đĩa. Tổng capacity là 50 GiB, lớn hơn không gian đang trống 30 GiB. Tạo được file ban đầu không bảo đảm tất cả guest có thể ghi đầy đĩa. Cần giới hạn cấp phát và giám sát không gian thực tế.

Nếu tạo/copy file ngoài libvirt, metadata cache có thể chưa cập nhật. `pool-refresh` làm mới danh mục; nó không sửa filesystem hỏng và không tự giải quyết quyền truy cập.

### 4.3. Đọc ánh xạ disk trong domain XML

Đây là ví dụ một thiết bị, không phải toàn bộ domain XML:

~~~xml
<disk type='file' device='disk'>
  <driver name='qemu' type='qcow2'/>
  <source file='/var/lib/libvirt/images/labpool004/data004.qcow2'/>
  <target dev='vdb' bus='virtio'/>
</disk>
~~~

- `source file` là đường dẫn trên **host**.
- `target dev` và `bus` mô tả thiết bị cung cấp cho **guest**.
- Không được nhầm `/dev/vdb` của guest với thiết bị khối của host.
- Trong guest thực tế, xác nhận bằng `lsblk` và UUID filesystem. Không xây dựng quy trình phá hủy dựa trên suy đoán thứ tự tên đĩa.

Đĩa có backing file phụ thuộc vào cả chuỗi ảnh. Copy mỗi file ở đỉnh chuỗi không nhất thiết tạo bản sao độc lập. Lab chỉ tạo đĩa phụ mới, không backing file, không snapshot. Tham khảo cấu trúc disk trong [Domain XML format](https://libvirt.org/formatdomain.html).

### 4.4. Các động từ không thể dùng thay cho nhau

| Thao tác | Ý nghĩa cần nhớ |
|---|---|
| `detach-disk` | Bỏ thiết bị khỏi domain trong phạm vi đã chọn; không phải xóa volume |
| `vol-delete` | Xóa volume ở backend, có thể mất dữ liệu vĩnh viễn |
| `pool-destroy` | Dừng pool; không phải lệnh xóa dữ liệu của volume |
| `pool-undefine` | Bỏ định nghĩa pool persistent |
| `pool-delete` | Xóa tài nguyên của pool theo backend; không dùng để “tắt pool” |
| `net-destroy` | Dừng mạng ngay, có thể làm gián đoạn guest đang nối vào |
| `net-undefine` | Bỏ định nghĩa persistent; không tương đương dừng một mạng active |

Ngay cả khi `pool-destroy` không xóa dữ liệu, dừng backend đang được guest sử dụng vẫn có thể gây gián đoạn, ví dụ backend cần mount. Trước mọi thao tác xóa, phải kiểm tra cả domain đang chạy lẫn cấu hình domain đã tắt, backing chain, snapshot và các bên dùng chung.

## 5. Lab: một mạng nội bộ và một đĩa phụ có thể thu hồi

### 5.1. Điều kiện đầu vào

Lab được thiết kế cho **Ubuntu Server LTS trên host**, đã cài QEMU/KVM, libvirt và `virsh`; có `qemu-img` để xem thông tin ảnh đĩa. Không có lệnh trong bài nào đã được thực thi thay cho người học.

Chuẩn bị trước một máy ảo thử nghiệm tên `labubuntu`:

- Đã cài Ubuntu và đăng nhập được bằng console của trình quản lý máy ảo; không dùng SSH làm đường truy cập duy nhất.
- Là domain persistent trên `qemu:///system`, đang **shut off**.
- Chỉ có đĩa hệ điều hành riêng, không chứa dữ liệu quan trọng; target `vdb` đang trống.
- Chưa có interface mạng trong cấu hình domain. Không nối NAT, bridge vật lý, VPN, shared filesystem hay thiết bị passthrough.
- Guest có Netplan và systemd-networkd. Cấu hình hiện có không được có quy tắc match bắt mọi NIC hoặc match cùng MAC với lab.
- Không có guest khác hoặc chương trình khác dùng đĩa phụ sẽ tạo.

Nếu máy ảo hiện có không đáp ứng, chuẩn bị một máy ảo riêng trước khi tiếp tục. Không tháo NIC hoặc đĩa của máy đang phục vụ công việc để ép khớp ví dụ.

Các tên sau phải chưa được dùng: `labnet004`, `virbr88`, `labpool004`, `data004.qcow2`, MAC `52:54:00:34:04:10`. Subnet `192.168.188.0/24` phải không trùng mạng host, VPN hay mạng ảo khác. Host nên có ít nhất 4 GiB khả dụng cho phần thực hành, ngoài mức dự phòng vận hành của chính host.

### 5.2. Preflight trên host

Mở Bash trên host. Hàm sau chỉ giúp rút gọn lệnh, vẫn luôn chọn URI system:

~~~bash
vsh() { sudo env LC_ALL=C virsh --connect qemu:///system "$@"; }
VM=labubuntu

vsh uri
vsh version
vsh list --all
vsh dominfo "$VM"
vsh domstate "$VM"
vsh domiflist "$VM" --inactive
vsh domblklist "$VM" --inactive --details
vsh net-list --all
vsh pool-list --all
ip -br address
ip route show table all
df -h /var/lib/libvirt/images
~~~

Điều kiện qua bước này: URI đúng; domain persistent và `shut off`; danh sách NIC rỗng; target `vdb` chưa có. Đọc XML của các mạng đã liệt kê nếu cần kiểm tra subnet. Đồng thời kiểm tra tên bridge trong `ip link show`, MAC của các domain trong môi trường lab và đường dẫn pool.

Kiểm tra đường dẫn sẽ dùng:

~~~bash
sudo test -e /var/lib/libvirt/images/labpool004
printf 'Ma tra ve kiem tra duong dan: %s\n' "$?"
test -e "$HOME/libvirt-lab004"
printf 'Ma tra ve kiem tra thu muc lam viec: %s\n' "$?"
~~~

Với `test -e`, mã `0` nghĩa là đã có: dừng và xác minh chủ sở hữu, không ghi đè. Mã `1` nghĩa là chưa có. Lỗi quyền truy cập hoặc lỗi khác phải được giải quyết trước, không coi là “chưa có”.

Chỉ khi mọi điều kiện đạt:

~~~bash
mkdir "$HOME/libvirt-lab004"
cd "$HOME/libvirt-lab004"
umask 077
vsh dumpxml "$VM" --inactive > labubuntu-before.xml
~~~

Nếu một lệnh thất bại, dừng tại bước đó. Không dán toàn bộ bài thành một script chạy bất chấp lỗi. Bản XML lưu cấu hình, không sao lưu dữ liệu của đĩa hệ điều hành.

### 5.3. Tạo mạng isolated trên host

Tạo file trong thư mục làm việc vừa tạo:

~~~bash
cat > labnet004.xml <<'EOF'
<network>
  <name>labnet004</name>
  <bridge name='virbr88' stp='on' delay='0'/>
  <dns enable='no'/>
  <ip address='192.168.188.1' netmask='255.255.255.0'>
    <dhcp>
      <range start='192.168.188.100' end='192.168.188.150'/>
      <host mac='52:54:00:34:04:10' name='labubuntu' ip='192.168.188.10'/>
    </dhcp>
  </ip>
</network>
EOF

vsh net-define labnet004.xml
vsh net-info labnet004
vsh net-start labnet004
vsh net-info labnet004
vsh net-dumpxml labnet004
ip -br address show virbr88
~~~

Kết quả mong đợi:

- Sau `net-define`: persistent nhưng chưa active.
- Sau `net-start`: active; bridge có `192.168.188.1/24`.
- Không có phần tử `forward`; DNS của mạng bị tắt.
- Autostart chưa bật. Trạng thái carrier của bridge có thể thay đổi khi chưa có guest chạy; đừng kết luận lỗi chỉ vì chưa có cổng guest hoạt động.

Địa chỉ `.10` là reservation DHCP cho MAC của guest, nằm ngoài dải cấp động `.100–.150`. Reservation vẫn yêu cầu client gửi yêu cầu DHCP; nó không đẩy cấu hình IP trực tiếp vào hệ điều hành guest.

Trong vận hành dài hạn, có thể bật/tắt tự khởi động bằng `net-autostart labnet004` hoặc `net-autostart labnet004 --disable`. Đây là lựa chọn quản trị, **không cần chạy cho lab**.

### 5.4. Tạo pool thư mục và volume trên host

~~~bash
sudo mkdir /var/lib/libvirt/images/labpool004

vsh pool-define-as labpool004 dir \
  --target /var/lib/libvirt/images/labpool004
vsh pool-start labpool004
vsh pool-info labpool004
vsh pool-dumpxml labpool004

vsh vol-create-as labpool004 data004.qcow2 2GiB --format qcow2
vsh vol-list labpool004 --details
vsh vol-info data004.qcow2 --pool labpool004
vsh vol-path data004.qcow2 --pool labpool004
~~~

Đường dẫn phải đúng `/var/lib/libvirt/images/labpool004/data004.qcow2`. Trong khi guest vẫn tắt và volume chưa có bên khác dùng:

~~~bash
sudo qemu-img info \
  /var/lib/libvirt/images/labpool004/data004.qcow2
df -h /var/lib/libvirt/images/labpool004
sudo du -h /var/lib/libvirt/images/labpool004/data004.qcow2
~~~

Mong đợi định dạng qcow2, virtual size 2 GiB, không backing file. Lượng chiếm trên host có thể nhỏ hơn 2 GiB. Không dùng `ls -lh` một mình để kết luận mức tiêu thụ vật lý.

Pool được khai báo và khởi động nhưng không bật autostart. Với môi trường giữ lại lâu dài, `pool-autostart labpool004` là tùy chọn tương ứng. Không cần tạo filesystem hay gọi `pool-build` cho thư mục đã được chuẩn bị ở lab này.

QEMU cảnh báo không sửa ảnh bằng `qemu-img` khi ảnh đang được dùng; ngay cả truy vấn ảnh đang thay đổi cũng có thể cho thông tin không nhất quán. Bài chỉ gọi công cụ này lúc offline, không thêm tùy chọn ép bỏ khóa. Xem [QEMU disk image utility](https://www.qemu.org/docs/master/tools/qemu-img.html).

### 5.5. Gắn tài nguyên khi guest tắt

Kiểm tra lại, không dựa vào trạng thái cũ:

~~~bash
vsh domstate "$VM"
vsh domiflist "$VM" --inactive
vsh domblklist "$VM" --inactive --details
~~~

Chỉ tiếp tục khi guest `shut off`, chưa có NIC và `vdb` trống:

~~~bash
vsh attach-interface "$VM" network labnet004 \
  --model virtio --mac 52:54:00:34:04:10 --config

vsh attach-disk "$VM" \
  /var/lib/libvirt/images/labpool004/data004.qcow2 vdb \
  --targetbus virtio --driver qemu --subdriver qcow2 --config

vsh domiflist "$VM" --inactive
vsh domblklist "$VM" --inactive --details
vsh dumpxml "$VM" --inactive > labubuntu-with-lab.xml
vsh start "$VM"
~~~

Trước khi khởi động, phải thấy đúng source mạng, đúng MAC và đúng source disk. Không dùng một volume ghi chung cho nhiều guest thông thường.

### 5.6. Kiểm tra từ console guest

**Các lệnh trong mục này chạy bên trong guest, không chạy trên host.**

~~~bash
ip -br link
sudo netplan get
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
~~~

Xác định NIC có MAC `52:54:00:34:04:10`. Với guest đáp ứng điều kiện đầu vào, tạo **file mới** `/etc/netplan/90-lab004.yaml`; nếu file đã tồn tại hoặc cấu hình hiện có đã match NIC này thì dừng để hợp nhất cấu hình, không ghi đè:

~~~yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    lab004:
      match:
        macaddress: "52:54:00:34:04:10"
      dhcp4: true
      dhcp6: false
      accept-ra: false
      optional: true
      dhcp4-overrides:
        use-dns: false
        use-routes: false
~~~

Chỉnh file bằng `sudoedit /etc/netplan/90-lab004.yaml`, lưu YAML đúng thụt dòng, rồi chạy:

~~~bash
sudo chmod 600 /etc/netplan/90-lab004.yaml
sudo netplan generate
sudo netplan apply
ip -br address
ip route
ping -c 3 192.168.188.1
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
~~~

Tên `lab004` là ID cấu hình Netplan, không bảo đảm tên thiết bị trong `ip link` sẽ đổi thành `lab004`. Guest phải nhận `192.168.188.10/24`; không nhận default route từ DHCP và không có NIC ra ngoài. Nếu thấy default route bất ngờ, dừng để kiểm tra cấu hình guest thay vì thử truy cập Internet.

Theo cấu hình lab, `vdb` là đĩa khoảng 2 GiB, không partition, không filesystem, không mountpoint. **Không chạy mkfs, fdisk hoặc mount trong lab này**. Mục tiêu là xác minh ánh xạ và dung lượng thiết bị mà không ghi dữ liệu vào đĩa. Nếu thấy filesystem hoặc dữ liệu không mong đợi, dừng.

Netplan hỗ trợ match MAC cùng các tùy chọn DHCP ở [YAML configuration](https://netplan.readthedocs.io/en/stable/netplan-yaml/).

Trở lại **host**:

~~~bash
vsh domiflist "$VM"
vsh net-dhcp-leases labnet004
vsh domblklist "$VM" --details
vsh domblkinfo "$VM" vdb
~~~

Mong đợi lease gắn với MAC của lab và địa chỉ `.10`; disk có capacity tương ứng 2 GiB. Lease trống cần được chẩn đoán cùng trạng thái DHCP trong guest, không phải bằng cách xóa và tạo lại mạng.

### 5.7. Tăng đĩa phụ từ 2 GiB lên 3 GiB, offline

Bài cố ý không dùng hot-resize. Trước hết tắt guest theo cách bình thường:

~~~bash
# Host
vsh shutdown "$VM"
vsh domstate "$VM"
~~~

Shutdown là yêu cầu bất đồng bộ. Chờ và kiểm tra lại cho đến khi trạng thái là **shut off**; nếu guest không phản hồi, dùng console để tắt bình thường. Không thay `shutdown` bằng `destroy` chỉ để đi nhanh hơn.

Xác nhận file vẫn là volume phụ của lab, không được domain khác dùng, không có backing chain. Với đĩa chứa dữ liệu thật, cần bản sao lưu có thể phục hồi trước khi thay đổi. Đĩa phụ của bài đang trống.

~~~bash
# Host, chỉ sau khi đã xác nhận shut off
vsh vol-resize data004.qcow2 3GiB --pool labpool004
vsh pool-refresh labpool004
vsh vol-info data004.qcow2 --pool labpool004
sudo qemu-img info \
  /var/lib/libvirt/images/labpool004/data004.qcow2
vsh start "$VM"
~~~

`3GiB` là **dung lượng đích**, không phải cộng thêm 3 GiB; không dùng `--delta`. Sau khi đăng nhập lại guest:

~~~bash
# Guest
lsblk -b -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
~~~

Mong đợi size của đĩa phụ là `3221225472` byte, tức 3 × 1024³. Bước tăng hoàn tất ở lớp thiết bị. Vì đĩa vẫn trống, không có filesystem nào cần mở rộng.

Trong máy có dữ liệu, quy trình tổng quát là:

~~~text
Sao lưu và nhận diện đúng đĩa
→ tăng backend/ảnh đĩa
→ guest nhận kích thước mới
→ tăng partition nếu có
→ tăng các lớp LVM nếu có
→ tăng filesystem theo loại của nó
→ kiểm tra dung lượng và dữ liệu ứng dụng
~~~

Không bỏ qua các lớp ở giữa. Tăng ảnh đĩa không tự làm `df -h` trong guest tăng. Thu nhỏ cần quy trình khác và có thể gây mất dữ liệu; bài không thực hành shrink. Nếu cần đổi kích thước khi guest đang chạy, phải nghiên cứu `blockresize` và điều kiện của backend, không dùng `vol-resize` như trong quy trình offline.

## 6. Chẩn đoán theo bằng chứng

| Hiện tượng | Kiểm tra trước | Cách hiểu và hướng xử lý |
|---|---|---|
| Không thấy VM, network hoặc pool | `vsh uri`, `list/net-list/pool-list --all` | Kiểm tra URI và đối tượng inactive trước khi kết luận bị mất |
| Không khởi động được mạng | `net-info`, XML, `ip link`, route host | Tìm tên bridge/subnet bị trùng hoặc lỗi backend; không đổi mạng quản trị host để thử |
| Guest không nhận IP | `domiflist`, MAC, link guest, `netplan get`, lease | Phân biệt NIC nối sai mạng với guest chưa chạy DHCP |
| Có IP nhưng không ping host | ARP/neighbour, route guest, firewall host | Có thể host chặn ICMP; không tắt firewall toàn hệ thống để che lỗi |
| Không truy cập Internet trong lab | Không có `forward`, không có default route | Đây là mục tiêu thiết kế, không phải lỗi cần sửa bằng NAT |
| Pool active nhưng thiếu file mới copy | Đúng thư mục/backend, `pool-refresh` | Refresh danh mục rồi kiểm tra lại; không tự tạo volume trùng tên |
| QEMU báo permission denied | Source path, quyền các thư mục cha, log AppArmor | Kiểm tra quyền tối thiểu và chính sách; không dùng `chmod -R 777` |
| Guest không thấy đĩa mới | XML inactive/live, `domblklist`, `lsblk` | Có thể chỉ sửa `--config` nhưng chưa khởi động lại |
| Guest thấy đĩa lớn hơn nhưng filesystem chưa tăng | `lsblk`, `findmnt`, `df -h` | Kiểm tra partition/LVM/filesystem; không lặp lại resize ảnh tùy tiện |
| Host gần đầy dù guest còn trống | `df -h`, `df -i`, allocation, snapshot | Không gian host và guest khác nhau; không xóa trực tiếp ảnh đang dùng |

Các lệnh đọc log trên **host** có thể hỗ trợ:

~~~bash
sudo journalctl -b -u libvirtd -u virtqemud -u virtnetworkd -u virtstoraged
sudo journalctl -k -b
sudo namei -l /var/lib/libvirt/images/labpool004/data004.qcow2
~~~

Tùy bản Ubuntu và cách đóng gói, hệ thống dùng daemon đơn khối hoặc tách daemon; không nhất thiết có tất cả unit trong ví dụ. Tìm thông báo tại đúng thời điểm thao tác. Ubuntu dùng AppArmor để giới hạn guest system; giữ cơ chế này hoạt động và sửa nguyên nhân quyền truy cập thay vì vô hiệu hóa bảo vệ.

## 7. Thu hồi lab theo thứ tự phụ thuộc

Chỉ thu hồi tài nguyên do lab tạo. Các lệnh xóa dưới đây **không dùng được như mẫu dọn sạch mọi máy ảo**.

1. Trong **guest**, xóa file `/etc/netplan/90-lab004.yaml` chỉ khi chính bạn đã tạo riêng nó cho bài, rồi tắt guest bình thường. Nếu đã hợp nhất cấu hình vào file khác, chỉ bỏ phần lab đã thêm, không xóa cả file.
2. Trên **host**, xác nhận guest `shut off`. Xem lại XML/danh sách NIC và disk; phải khớp tên, MAC, target và source của lab.
3. Tháo đĩa và NIC khỏi cấu hình persistent:

~~~bash
# Host
vsh domstate "$VM"
vsh domblklist "$VM" --inactive --details
vsh domiflist "$VM" --inactive

vsh detach-disk "$VM" vdb --config
vsh detach-interface "$VM" network \
  --mac 52:54:00:34:04:10 --config

vsh domblklist "$VM" --inactive --details
vsh domiflist "$VM" --inactive
~~~

Đến đây volume vẫn còn. Xác minh không domain nào khác tham chiếu volume và mạng, kể cả domain đang tắt; nếu môi trường đã có thay đổi ngoài bài học, kiểm tra cấu hình từng domain liên quan trước khi tiếp tục. Không có lệnh “force xóa cho chắc”.

4. Nếu không còn dữ liệu cần giữ trong **đúng volume phụ này**, xóa volume, sau đó dừng/bỏ định nghĩa pool:

~~~bash
vsh vol-info data004.qcow2 --pool labpool004
vsh vol-path data004.qcow2 --pool labpool004
vsh vol-delete data004.qcow2 --pool labpool004
vsh vol-list labpool004
vsh pool-destroy labpool004
vsh pool-undefine labpool004
sudo rmdir /var/lib/libvirt/images/labpool004
~~~

`rmdir` chỉ xóa thư mục rỗng. Nếu thất bại vì còn nội dung, kiểm tra nội dung và chủ sở hữu; không thay bằng `rm -rf`. Không xóa đĩa hệ điều hành của `labubuntu`.

5. Sau khi không còn guest dùng mạng lab:

~~~bash
vsh net-destroy labnet004
vsh net-undefine labnet004
vsh net-list --all
vsh pool-list --all
vsh domblklist "$VM" --inactive --details
vsh domiflist "$VM" --inactive
~~~

Không còn `labnet004` và `labpool004`; `vdb` và NIC lab không còn trong cấu hình domain. File XML trong thư mục làm việc có thể giữ làm biên bản học tập. Không khôi phục đè toàn bộ XML cũ một cách máy móc nếu domain đã được thay đổi hợp lệ ở phần khác.

## 8. Bài tập và tự đối chiếu

### Đề bài

1. Sau `net-define` nhưng trước `net-start`, VM báo không tìm được mạng active. Cần kiểm tra trạng thái nào? Có cần tạo lại XML hay không?
2. Một volume qcow2 capacity 2 GiB chiếm ít hơn 2 GiB trên host. Điều đó có chứng minh file bị thiếu dữ liệu không?
3. Tăng đĩa có partition ext4 từ 20 GiB lên 30 GiB ở host nhưng `df -h` trong guest vẫn như cũ. Bạn sẽ kiểm tra các lớp nào trước khi thay đổi tiếp?
4. Bạn muốn gỡ đĩa phụ khỏi VM nhưng giữ dữ liệu để dùng lại. Chọn tháo thiết bị hay xóa volume? Cần chú ý phạm vi live/config như thế nào?
5. Sau khi thu hồi lab, dùng những bằng chứng nào để chứng minh không xóa nhầm đĩa hệ điều hành?

### Tự đối chiếu

1. Đọc `net-info`: persistent và active là hai thuộc tính riêng. Nếu định nghĩa đúng mà mạng inactive, khởi động đúng mạng; không cần tự tạo mạng trùng.
2. Không. Phải phân biệt capacity với allocation và kiểm tra định dạng; sparse là một khả năng bình thường. Trạng thái hợp lệ còn phụ thuộc ảnh có đang được dùng và có chuỗi phụ thuộc hay không.
3. Kiểm tra kích thước thiết bị guest, partition, LVM nếu có, rồi filesystem. Xác định đúng thiết bị, bản sao lưu và loại filesystem trước khi dùng lệnh mở rộng phù hợp.
4. Dùng tháo disk khỏi domain, không `vol-delete`. Với VM tắt trong bài, dùng `--config`; VM đang chạy cần quy trình riêng để tháo an toàn trong guest và đồng bộ cấu hình.
5. Đối chiếu `domblklist --inactive --details` trước/sau, xác nhận source của đĩa hệ điều hành không đổi, chỉ volume `data004.qcow2` của pool lab đã bị xóa.

## 9. Checklist vận hành

- [ ] Đúng host, URI, domain và phạm vi được phép thao tác.
- [ ] Không trùng subnet, bridge, MAC hoặc tên đối tượng.
- [ ] Có console và phương án phục hồi trước khi đổi cấu hình mạng.
- [ ] Phân biệt persistent, active và autostart.
- [ ] Biết volume nằm ở đâu, định dạng gì, có backing chain hay bên dùng chung không.
- [ ] Theo dõi cả capacity logic lẫn không gian thực trên host.
- [ ] Không sửa ảnh đang dùng; không bỏ khóa bằng cách ép buộc.
- [ ] Không nhầm tăng ảnh đĩa với tăng filesystem.
- [ ] Tháo tham chiếu trước, xóa dữ liệu có chủ đích sau, xác nhận lại cấu hình còn lại.

Bài học cốt lõi: quản lý tài nguyên ảo là quản lý **quan hệ phụ thuộc và trạng thái**, không chỉ là tạo thêm một file ảnh hoặc một bridge.

