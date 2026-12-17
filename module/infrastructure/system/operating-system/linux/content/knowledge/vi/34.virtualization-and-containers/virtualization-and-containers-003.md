# Tạo, quản lý và truy cập máy ảo bằng virsh hoặc virt-manager

## Mục tiêu và phạm vi

Trong chương **Ảo hóa và container** của module **OPERATING_SYSTEM_LINUX**, bài này hướng dẫn một vòng đời máy ảo Ubuntu: chuẩn bị máy chủ, tạo máy ảo, cài hệ điều hành, truy cập và tắt máy đúng cách. Đây là nền thực hành để thử gói phần mềm, cấu hình mạng hoặc kiểm tra một thay đổi trước khi áp dụng lên máy thật.

Sau bài học, bạn có thể:

- Chọn đúng kết nối libvirt và phân biệt host với guest.
- Tạo một máy ảo bằng giao diện virt-manager.
- Dùng virsh để kiểm tra, khởi động và tắt chính máy ảo đó.
- Chọn giữa màn hình đồ họa, console nối tiếp và SSH.
- Phân biệt tắt máy, bỏ định nghĩa và xóa dữ liệu.

Môi trường minh họa là **Ubuntu 24.04 LTS amd64 trên máy trạm có giao diện đồ họa**, sử dụng KVM/QEMU và libvirt. Máy chủ không có giao diện vẫn có thể được quản trị từ một máy trạm qua SSH; không cần cài cả desktop lên máy chủ chỉ để chạy virt-manager. Tên nút có thể khác nhẹ giữa các phiên bản. [Hướng dẫn virt-manager của Ubuntu](https://ubuntu.com/server/docs/how-to/virtualisation/virtual-machine-manager/)

## 1. Những thành phần cần phân biệt

| Thành phần | Vai trò trong bài |
| --- | --- |
| Host | Máy Ubuntu thật cung cấp CPU, RAM, lưu trữ và kết nối mạng |
| Guest hoặc VM | Máy ảo có hệ điều hành riêng, đĩa ảo và card mạng ảo |
| KVM | Khả năng ảo hóa tăng tốc bằng phần cứng trong nhân Linux |
| QEMU | Cung cấp môi trường máy ảo và các thiết bị ảo |
| libvirt | Lớp quản lý máy ảo, mạng và lưu trữ |
| virsh | Giao diện dòng lệnh của libvirt |
| virt-manager | Giao diện đồ họa quản lý máy ảo qua libvirt |

Một VM thường được gọi là **domain** trong tài liệu libvirt. Định nghĩa domain mô tả tài nguyên và thiết bị; tệp đĩa chứa dữ liệu của guest là đối tượng khác. Biết tên máy ảo chưa đủ để biết toàn bộ dữ liệu của nó nằm ở đâu.

virt-manager có trình hướng dẫn tạo VM và cửa sổ màn hình guest. Nếu cần tạo bằng dòng lệnh, công cụ thường dùng là **virt-install**; virsh quản lý định nghĩa và vòng đời. Không nên hiểu lệnh `virsh create` là trình cài Ubuntu từ ISO. [Dự án virt-manager và các công cụ đi kèm](https://virt-manager.org/)

## 2. Chọn đúng kết nối trước khi thao tác

libvirt dùng URI để xác định nơi quản lý máy ảo:

| URI | Phạm vi |
| --- | --- |
| `qemu:///system` | Các VM do libvirt cấp hệ thống quản lý trên host hiện tại |
| `qemu:///session` | Các VM thuộc phiên quản lý của tài khoản hiện tại |
| `qemu+ssh://tai-khoan@may-chu/system` | Quản lý libvirt trên máy chủ từ xa qua SSH |

Hai URI đầu có danh sách máy ảo riêng. VM thấy trong virt-manager nhưng không thấy trong terminal thường là dấu hiệu đang dùng khác URI, khác tài khoản hoặc khác host, chưa phải bằng chứng VM đã bị xóa. Bài này chỉ dùng **qemu:///system**. [URI kết nối libvirt](https://libvirt.org/uri.html)

Các lệnh virsh trong bài có `sudo` và URI tường minh để nhất quán. Chạy ứng dụng virt-manager bằng tài khoản desktop bình thường, không chạy cả giao diện bằng `sudo`. Nếu cần, dùng cơ chế xác thực của hệ thống hoặc cấp quyền libvirt cho tài khoản quản trị đáng tin cậy. Quyền quản trị libvirt rất mạnh, không cấp cho tài khoản dùng chung hoặc không tin cậy. [Mô hình quyền của QEMU driver](https://libvirt.org/drvqemu.html)

## 3. Một ví dụ xuyên suốt: máy ảo ubuntu-lab-01

### 3.1. Đề bài và giới hạn an toàn

Tạo đúng một máy ảo có cấu hình:

| Thuộc tính | Giá trị của bài thực hành |
| --- | --- |
| Tên domain | `ubuntu-lab-01` |
| Hệ điều hành guest | Ubuntu Server 24.04 LTS amd64 |
| CPU | 2 vCPU |
| Bộ nhớ | 3072 MiB |
| Đĩa | Một đĩa qcow2 mới, dung lượng logic 25 GiB |
| Mạng | Mạng NAT libvirt tên `default` |
| Tài khoản guest | `labuser`, mật khẩu riêng do bạn tự đặt |
| Truy cập | Màn hình virt-manager; sau đó SSH từ host |

Đây là mức tài nguyên lựa chọn cho bài, không phải mức tối thiểu áp dụng cho mọi triển khai. Nên có host ít nhất 8 GiB RAM và đủ dung lượng trống cho ISO, đĩa guest và hệ điều hành host. Đĩa qcow2 có thể tăng dung lượng sử dụng theo dữ liệu được ghi; không xem dung lượng logic là chỗ trống đã được dành chắc chắn.

Chỉ thực hành trên host bạn được phép quản trị. Không dùng đĩa vật lý chứa dữ liệu thật làm đĩa guest, không gắn thư mục chứa bí mật của host và không cấu hình chuyển tiếp cổng ra Internet trong bài này.

### 3.2. Chuẩn bị host và phương tiện cài đặt

**Các lệnh sau chạy trên host Ubuntu**, không chạy trong guest:

```bash
sudo apt update
sudo apt install qemu-kvm libvirt-daemon-system libvirt-clients virt-manager
sudo virt-host-validate qemu
sudo virsh -c qemu:///system list --all
```

`virt-host-validate qemu` kiểm tra điều kiện chạy QEMU/libvirt. Đọc từng dòng FAIL hoặc WARN thay vì chỉ tìm một dòng PASS. Nếu không truy cập được KVM, kiểm tra hỗ trợ CPU và thiết lập ảo hóa trong firmware; nếu host bản thân là VM, còn phụ thuộc khả năng nested virtualization mà môi trường cung cấp. Không chuyển sang mô phỏng phần mềm rồi coi đó là kết quả KVM đạt yêu cầu. [Tài liệu virt-host-validate](https://libvirt.org/manpages/virt-host-validate.html)

Để tài khoản desktop được quản trị libvirt mà không phải xác thực lặp lại, quản trị viên có thể thêm tài khoản đó vào nhóm `libvirt`. Trên máy thực hành cá nhân, khi tài khoản hiện tại chính là tài khoản được cấp quyền:

```bash
sudo adduser "$USER" libvirt
```

Đăng xuất và đăng nhập lại để nhóm có hiệu lực. Không cần thực hiện bước này nếu chính sách quyền hiện tại đã cho phép. Cài đặt gói và cách cấp nhóm được Ubuntu mô tả trong [hướng dẫn libvirt](https://ubuntu.com/server/docs/how-to/virtualisation/libvirt/).

Tải ISO **Ubuntu Server 24.04 LTS amd64** từ [trang phát hành Ubuntu](https://releases.ubuntu.com/24.04/) và đối chiếu SHA256 với bản công bố. Chọn tệp `live-server-amd64.iso` có thật trong trang, không giả định số bản cập nhật nhỏ. ISO là phương tiện cài đặt; cloud image là đĩa đã có hệ điều hành và có cách khởi tạo khác.

Đặt ISO ở vị trí trên host mà QEMU được phép đọc. Với kết nối system, thư mục lưu trữ libvirt như `/var/lib/libvirt/images` thường thuận tiện hơn một thư mục home bị hạn chế truy cập. Nếu có lỗi quyền, kiểm tra đường dẫn và chính sách truy cập; không chữa bằng `chmod -R 777` hoặc tắt AppArmor.

### 3.3. Kiểm tra mạng trước khi tạo VM

Trên host:

```bash
sudo virsh -c qemu:///system net-list --all
sudo virsh -c qemu:///system net-dumpxml default
```

Xác nhận mạng `default` tồn tại, dùng NAT và dải địa chỉ không xung đột LAN/VPN. Nếu mạng tồn tại nhưng đang inactive, mới chạy:

```bash
sudo virsh -c qemu:///system net-start default
```

Nếu muốn mạng này tự khởi động cùng dịch vụ libvirt:

```bash
sudo virsh -c qemu:///system net-autostart default
```

Nếu không có mạng `default`, chưa tiếp tục bước tạo VM. Trong chi tiết kết nối của virt-manager, vào phần **Virtual Networks**, tạo mạng tên đó với chế độ NAT và dải riêng không trùng mạng đang dùng, rồi kiểm tra lại. Không sửa bridge hoặc Netplan của card mạng thật chỉ để vượt qua bước này.

NAT phù hợp bài thực hành vì không cần đưa guest trực tiếp vào LAN. Nó vẫn cho phép kết nối ra ngoài theo cấu hình host và có thể cho phép giao tiếp với host hoặc VM cùng mạng; **NAT không đồng nghĩa với cách ly hoàn toàn**. Máy khác trên LAN không tự nhiên truy cập được dịch vụ trong guest chỉ vì guest đã có IP riêng. [Định dạng và các chế độ mạng libvirt](https://libvirt.org/formatnetwork.html)

### 3.4. Tạo và cài máy ảo bằng virt-manager

Mở ứng dụng trên desktop host:

```bash
virt-manager --connect qemu:///system
```

Thực hiện theo trình hướng dẫn, kiểm tra các giá trị trước khi bấm hoàn tất:

1. Chọn kết nối **QEMU/KVM system**, rồi chọn **Create a new virtual machine**.
2. Chọn **Local install media**, duyệt tới ISO đã chuẩn bị trên host. Nếu không tự nhận diện đúng, chọn Ubuntu 24.04 trong danh sách hệ điều hành.
3. Đặt bộ nhớ **3072 MiB** và **2 CPU**.
4. Tạo **đĩa ảo mới 25 GiB** trong storage pool phù hợp. Dùng qcow2, đặt tên tệp chưa tồn tại; không chọn một volume đang thuộc VM khác.
5. Đặt tên **ubuntu-lab-01**, chọn **Customize configuration before install** nếu có để kiểm tra thiết bị.
6. Kiểm tra NIC nối vào **Virtual network default: NAT**. Giữ cấu hình console đồ họa mặc định phục vụ cài đặt; không cho VNC/SPICE lắng nghe công khai trên mọi địa chỉ.
7. Bắt đầu cài, mở màn hình guest. Chọn đĩa ảo 25 GiB vừa tạo làm đích cài đặt, tạo `labuser` và chọn cài **OpenSSH server**.
8. Khi cài xong, tháo ISO khỏi CD-ROM ảo nếu trình cài yêu cầu. Khởi động từ đĩa ảo; nếu VM tắt sau cài đặt, dùng nút **Run** để bật lại.

Tên domain và hostname trong hệ điều hành guest là hai giá trị riêng; nên đặt gần giống nhau để dễ đối chiếu nhưng không mặc định chúng luôn đồng bộ.

Trong cửa sổ guest, **Show graphical console** là màn hình ảo, còn **Show virtual hardware details** là trang cấu hình thiết bị. Đóng cửa sổ console thường chỉ ngắt trình xem, không phải thao tác shutdown guest. [Quản lý guest bằng virt-manager](https://ubuntu.com/server/docs/how-to/virtualisation/virtual-machine-manager/)

### 3.5. Xác nhận bằng virsh và truy cập guest

Trên host:

```bash
sudo virsh -c qemu:///system list --all
sudo virsh -c qemu:///system dominfo ubuntu-lab-01
sudo virsh -c qemu:///system domiflist ubuntu-lab-01
sudo virsh -c qemu:///system domifaddr ubuntu-lab-01 --source lease
```

Ghi lại trạng thái, tính persistent và MAC của NIC. Lấy địa chỉ IPv4 từ DHCP lease, đối chiếu MAC để tránh SSH nhầm VM. Nếu kết quả địa chỉ rỗng, vào console guest kiểm tra địa chỉ thực tế; kết quả rỗng không tự chứng minh guest mất mạng. Nguồn `lease` phụ thuộc DHCP của mạng libvirt; nguồn `agent` chỉ dùng được khi guest agent và kênh giao tiếp tương ứng đã sẵn sàng. [Tra cứu địa chỉ với virsh](https://www.libvirt.org/manpages/virsh.html#domifaddr)

**Các lệnh sau chạy trong guest**, qua màn hình virt-manager:

```bash
hostnamectl
ip -br address
systemctl status ssh --no-pager
```

Nếu chưa chọn OpenSSH khi cài, cài gói `openssh-server` bên trong guest trước. Khi có IP và dịch vụ sẵn sàng, mở terminal **trên host**, thay `DIA_CHI_IP_GUEST` bằng IP thực tế:

```bash
ssh labuser@DIA_CHI_IP_GUEST
```

Lần đầu kết nối, đối chiếu dấu vân tay khóa máy chủ SSH với khóa hiển thị trực tiếp qua console guest, chẳng hạn:

```bash
# Chạy trong guest để xem dấu vân tay khóa Ed25519
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

Không bỏ qua cảnh báo host key thay đổi chỉ để đăng nhập nhanh. Tài khoản quản trị libvirt trên host không tự trở thành tài khoản đăng nhập của guest. Nếu guest có firewall đang hoạt động, phải cho phép SSH từ nguồn quản trị phù hợp; không tắt toàn bộ firewall làm giải pháp mặc định. [OpenSSH server trên Ubuntu](https://ubuntu.com/server/docs/how-to/security/openssh-server/)

### 3.6. Tắt và khởi động lại đúng cách

Thoát phiên SSH bằng `exit`. Trên host, gửi yêu cầu tắt:

```bash
sudo virsh -c qemu:///system shutdown ubuntu-lab-01
sudo virsh -c qemu:///system domstate ubuntu-lab-01
```

Lệnh shutdown trả về không có nghĩa guest đã tắt xong. Kiểm tra lại sau khi hệ điều hành xử lý; chỉ khi trạng thái là **shut off** mới tiếp tục khởi động lại:

```bash
sudo virsh -c qemu:///system start ubuntu-lab-01
sudo virsh -c qemu:///system domstate ubuntu-lab-01
```

Mong đợi trạng thái **running** và guest khởi động từ đĩa đã cài. Không dùng lệnh bật máy khi guest vẫn đang chạy hoặc đang tắt. Cơ chế shutdown cần guest đáp ứng; nếu không đáp ứng, xem console và dịch vụ trong guest trước khi cân nhắc cưỡng bức. [Ngữ nghĩa shutdown của virsh](https://www.libvirt.org/manpages/virsh.html#shutdown)

## 4. Chọn cách truy cập theo tình trạng máy ảo

| Cách truy cập | Khi nên dùng | Điều kiện |
| --- | --- | --- |
| Console đồ họa của virt-manager | Cài hệ điều hành, xem lỗi boot, sửa mạng guest | Thiết bị đồ họa của VM và quyền libvirt |
| Console nối tiếp của virsh | Quản trị dạng văn bản, môi trường không có GUI | Serial/console device cùng cấu hình console/getty trong guest |
| SSH vào guest | Công việc quản trị hằng ngày | Guest đã boot, có IP, dịch vụ SSH và tài khoản hợp lệ |

`virsh console ubuntu-lab-01` nối tới **console nối tiếp**, không phải màn hình đồ họa và không phải SSH. Bài thực hành trên không cấu hình serial login nên không yêu cầu lệnh này phải hiện dấu nhắc đăng nhập. Màn hình trống có thể chỉ do thiếu cấu hình serial trong guest. Phím thoát mặc định của virsh là **Ctrl+]**. [Lệnh console của libvirt](https://www.libvirt.org/manpages/virsh.html#console)

Kết nối libvirt qua SSH tới **host từ xa** và SSH vào **guest** là hai đường quản trị khác nhau. Với host từ xa, ISO và đĩa cần nằm ở nơi host đó đọc được, không phải tự động lấy đường dẫn trên laptop. Ưu tiên đường hầm SSH có xác thực thay vì mở dịch vụ quản lý hoặc console đồ họa ra Internet. [Quản trị từ xa bằng virt-manager](https://ubuntu.com/server/docs/how-to/virtualisation/virtual-machine-manager/)

## 5. Những thao tác dễ gây nhầm hoặc mất dữ liệu

### Định nghĩa máy ảo không phải dữ liệu đĩa

- `virsh define tep.xml` đăng ký hoặc cập nhật định nghĩa persistent từ XML; bản thân nó không cài hệ điều hành.
- `virsh start TEN_VM` bật domain đã được định nghĩa.
- `virsh create tep.xml` khởi chạy theo XML, thường tạo domain transient nếu chưa có định nghĩa persistent tương ứng.
- `virsh dumpxml` xuất cấu hình; **không sao chép nội dung đĩa**.

Không dùng một XML tham chiếu đĩa đang được VM khác ghi để tạo thêm VM chạy song song. Khi sao lưu, phải tính cả đĩa và các tệp trạng thái liên quan; có một bản XML không có nghĩa đã có bản sao lưu phục hồi đầy đủ. [Lệnh define và create](https://www.libvirt.org/manpages/virsh.html#define)

### Tắt máy, cưỡng bức dừng và bỏ định nghĩa

| Thao tác | Ý nghĩa và điểm cần nhớ |
| --- | --- |
| Shutdown | Yêu cầu guest tắt có trật tự; là lựa chọn thường dùng |
| Destroy hoặc Force Off | Cưỡng bức dừng, tương tự mất điện; có thể hỏng dữ liệu chưa ghi |
| Undefine | Bỏ định nghĩa persistent; nếu VM đang chạy thì có thể chuyển thành transient, không tự tắt nó |
| Xóa volume đĩa | Xóa dữ liệu lưu trữ, cần kiểm tra sở hữu và bản sao lưu riêng |

Không thực hành `destroy` hoặc tùy chọn `--remove-all-storage` chỉ để “dọn cho sạch”. Khi bỏ VM thật sự, tắt và xác nhận trạng thái trước, kiểm kê đĩa, snapshot, NVRAM và dữ liệu cần giữ. VM dùng UEFI có thể yêu cầu lựa chọn giữ hoặc bỏ NVRAM; không thêm cờ xóa hàng loạt để vượt qua lỗi. [Lệnh undefine](https://www.libvirt.org/manpages/virsh.html#undefine)

### Sửa phần cứng: đang chạy và lần khởi động sau

Với bài nhập môn, nên shutdown guest trước khi chỉnh CPU, RAM hoặc thiết bị trong virt-manager, rồi khởi động và kiểm tra lại trong guest. Thay đổi cấu hình persistent không nhất thiết đổi tài nguyên đang dùng ngay lập tức; thay đổi live cũng không nhất thiết tồn tại sau lần boot tiếp theo. Không hứa hẹn hotplug hoạt động giống nhau trên mọi guest.

Chỉ bật autostart VM nếu thực sự muốn nó tự chạy khi host khởi động. Với máy thực hành, để tắt autostart giúp tránh chiếm RAM ngoài ý muốn. Snapshot và trạng thái tạm dừng không thay thế bản sao lưu độc lập.

## 6. Chẩn đoán theo lớp, không sửa ngẫu nhiên

| Triệu chứng | Kiểm tra trước | Tránh làm |
| --- | --- | --- |
| Không kết nối được libvirt | URI, quyền tài khoản, dịch vụ/socket libvirt theo phiên bản cài | Mở socket quản trị cho mọi người |
| VM có trong GUI nhưng không có trong CLI | Cùng host, `qemu:///system`, tài khoản và `list --all` | Tạo lại một VM cùng tên ngay |
| ISO hoặc đĩa báo Permission denied | Đường dẫn trên host, quyền thư mục cha, AppArmor, storage pool | Cấp 777 hoặc tắt bảo vệ toàn host |
| KVM không khả dụng | Kết quả host validation, firmware, nested virtualization nếu có | Mặc định lỗi do guest |
| Guest không có IP | NIC đúng mạng, mạng active, DHCP và cấu hình mạng bên trong guest | Sửa Netplan card mạng thật không liên quan |
| SSH bị từ chối hoặc timeout | Đúng IP/MAC, dịch vụ SSH, firewall và đường mạng | Xóa known_hosts hoặc tắt firewall hàng loạt |
| Console virsh trống | Có serial device và dịch vụ đăng nhập serial trong guest chưa | Kết luận VM chết chỉ từ màn hình trống |
| Shutdown chưa hoàn tất | Console guest, tiến trình đang tắt, kiểm tra lại domstate | Lập tức Force Off |

Khi xem log, xác định máy đang dùng dịch vụ libvirt truyền thống hay các daemon tách nhỏ. Không coi một tên dịch vụ không tồn tại là bằng chứng phải cài lại toàn bộ. Ghi lại thông báo lỗi nguyên văn và thao tác vừa thực hiện để thu hẹp nguyên nhân.

## 7. Tự đối chiếu sau thực hành

Đạt yêu cầu khi bạn có đủ các bằng chứng sau:

- `ubuntu-lab-01` xuất hiện trong đúng kết nối system và là persistent.
- Guest boot từ đĩa sau khi tháo ISO, đăng nhập được qua console.
- Địa chỉ guest được đối chiếu bằng NIC/MAC; host SSH vào đúng guest.
- Một chu kỳ shutdown → xác nhận shut off → start → running đã hoàn tất.
- Bạn biết tệp đĩa thuộc VM nào, không xóa dữ liệu khi chỉ muốn tắt máy.
- Bạn giải thích được vì sao đóng cửa sổ console, tắt VM và xóa VM là ba việc khác nhau.

**Câu hỏi tự kiểm tra**

1. Vì sao một danh sách virsh rỗng chưa đủ kết luận không có VM?
2. Guest chạy nhưng chưa có mạng thì dùng cách truy cập nào?
3. Vì sao `domifaddr --source lease` có thể rỗng dù guest đã đặt IP tĩnh?
4. Cần xác minh gì trước khi xóa một volume?
5. Một tệp XML có đủ để khôi phục dữ liệu ứng dụng trong guest không?

**Gợi ý đối chiếu:** kiểm tra URI và phạm vi tài khoản; dùng console thích hợp; nguồn lease không phải bảng mọi IP tĩnh; xác minh sở hữu, phụ thuộc và khả năng phục hồi dữ liệu; XML chỉ mô tả cấu hình.

Giữ lại VM ở trạng thái tắt nếu chưa cần dùng tiếp. Kết quả quan trọng của bài không chỉ là tạo được máy ảo, mà là luôn biết đang thao tác trên host hay guest, qua kết nối nào và hành động đó ảnh hưởng đến cấu hình hay dữ liệu.
