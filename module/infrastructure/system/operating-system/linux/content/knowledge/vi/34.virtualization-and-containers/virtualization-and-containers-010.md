# Phân biệt tài nguyên, tường lửa và dữ liệu của host với guest

## Mục tiêu và phạm vi

Trong chương **Ảo hóa và container** của module **OPERATING_SYSTEM_LINUX**, bài này giúp bạn xác định đúng nơi cần quan sát và thay đổi khi quản trị Ubuntu:

- Tài nguyên nào thuộc máy chủ chạy ảo hóa, tài nguyên nào được trình bày cho máy ảo.
- Một kết nối đi đến host hay guest, và chính sách tường lửa nào có liên quan.
- Dữ liệu thực sự nằm ở đâu, ai có thể sửa và phải sao lưu những gì.
- Vì sao không thể áp dụng nguyên xi mô hình máy ảo cho container.

Môi trường chính là **Ubuntu host chạy KVM/QEMU qua libvirt và một Ubuntu guest**. Phần container dùng Docker Engine chạy trực tiếp trên Linux để đối chiếu. Đây không phải bài cấu hình công khai dịch vụ ra Internet, thay đổi mạng sản xuất hoặc vượt qua ranh giới cách ly.

> Quy tắc xuyên suốt: trước mỗi lệnh, hãy nói được **lệnh chạy ở đâu, quan sát đối tượng nào và thay đổi lớp nào**. Cùng là Ubuntu không có nghĩa là cùng một hệ thống.

## 1. Host và guest là hai vai trò, không phải hai tên máy cố định

**Host** là hệ thống vận hành trình ảo hóa và cung cấp tài nguyên nền. **Guest** là hệ điều hành chạy trong máy ảo với kernel, tiến trình, tài khoản, mạng và hệ thống tệp của nó.

Ví dụ:

```text
Máy vật lý hoặc lớp hạ tầng phía dưới
└── Ubuntu host
    ├── Kernel Linux + KVM
    ├── QEMU/libvirt quản lý VM
    ├── Ubuntu guest A
    │   ├── Kernel và dịch vụ của guest
    │   └── Có thể chạy Docker Engine và container riêng
    └── Ubuntu guest B
```

Nếu Docker chạy **bên trong guest A**, guest A đồng thời là **container host**. Khi tài liệu nói “host của container”, đó là guest A, không tự động là Ubuntu host phía ngoài.

Hai VM có thể cùng đặt hostname là `ubuntu`. Hai terminal có thể đều hiện `root@ubuntu`. Prompt vì thế không đủ để chứng minh bạn đang thao tác đúng máy.

### Bảng nhận diện ban đầu

| Nội dung | Ubuntu host | Ubuntu guest |
|---|---|---|
| Kernel đang điều hành hệ thống đó | Kernel của host | Kernel riêng của guest |
| `systemctl`, `journalctl` thông thường | Dịch vụ và nhật ký của host | Dịch vụ và nhật ký của guest |
| `apt install`, nâng cấp kernel/LTS | Thay đổi host | Thay đổi guest |
| `/etc/netplan/` | Cấu hình interface, bridge của host | Cấu hình interface ảo của guest |
| `/etc/ufw/`, `ufw status` | Cấu hình UFW của host | Cấu hình UFW của guest |
| `/home/learner/report.txt` | Tệp trong cây thư mục host | Một tệp khác trong cây thư mục guest, trừ khi có chia sẻ rõ ràng |
| Tắt hoặc khởi động lại | Ảnh hưởng nền chạy các VM | Thường chỉ ảnh hưởng VM đó và dịch vụ bên trong |

Nâng cấp guest không nâng cấp host. Cài gói bằng APT hoặc Snap trong guest cũng không làm gói đó xuất hiện ở host. Ngược lại, khởi động lại host có thể gián đoạn mọi guest đang chạy trên nó.

## 2. Tài nguyên: phân biệt năng lực nền, mức cấp phát và mức sử dụng

Ba câu hỏi khác nhau thường bị gộp thành một:

1. **Host có gì?** CPU, RAM, ổ đĩa và băng thông thực tế của hệ thống nền.
2. **VM được cấp gì?** Số vCPU, bộ nhớ và thiết bị đĩa ảo trong cấu hình máy ảo.
3. **Ứng dụng đang dùng gì?** Tải CPU, bộ nhớ và I/O phát sinh trong một khoảng thời gian.

### 2.1 CPU: vCPU không phải lõi vật lý dành riêng

VM được cấp 2 vCPU sẽ có góc nhìn CPU tương ứng bên trong guest. Điều đó không tự động có nghĩa là hai lõi vật lý luôn được dành riêng cho nó. Các luồng thực thi của VM vẫn được host lập lịch cùng công việc khác, trừ khi đã có chính sách chuyên biệt.

Ví dụ học tập: host có 8 CPU logic, hai guest được cấp 4 vCPU mỗi guest. Tổng 8 vCPU **không chứng minh** rằng host hết khả năng tạo thêm VM, cũng không chứng minh hai VM sẽ đạt hiệu năng như hai máy riêng. Cần tính phần việc của host, mức đồng thời và độ trễ mà ứng dụng chấp nhận.

`top` báo 100% trong guest và số phần trăm ở host có thể dùng mẫu số khác nhau. Đừng so trực tiếp nếu chưa biết công cụ đang tính theo một CPU, toàn bộ CPU hay phạm vi tiến trình.

### 2.2 RAM: cấu hình VM khác số đo bên trong và bên ngoài

Nếu cấu hình VM ghi 4 GiB:

- Guest thường thấy dung lượng khả dụng thấp hơn đôi chút do phần dành cho kernel và thiết bị.
- Tiến trình QEMU phía host còn có chi phí vận hành ngoài bộ nhớ của ứng dụng guest.
- Cache, cơ chế ballooning và cách thống kê khiến `free -h` của guest không bằng số RSS của QEMU.
- `used` lớn không đủ để kết luận thiếu RAM; cần xem `available`, swap và dấu hiệu áp lực bộ nhớ.

Một cách lập ngân sách minh họa: host có 16 GiB, dự kiến dành 4 GiB cho hệ thống nền và phần dự phòng, hai VM mỗi VM 4 GiB. Phần chênh còn lại không phải lời bảo đảm hiệu năng, vì vẫn có overhead và tải biến động. Không lấy ví dụ này làm tỷ lệ cấp phát áp dụng cho mọi máy.

Libvirt biểu diễn bộ nhớ và vCPU trong cấu hình domain; một số giá trị hiện hành có thể khác cấu hình dành cho lần khởi động sau. Khi đối chiếu, phải xác định đang đọc cấu hình nào. Xem [Domain XML của libvirt](https://libvirt.org/formatdomain.html).

### 2.3 Đĩa: có ít nhất ba loại “dung lượng”

Giả sử một VM dùng đĩa ảo có dung lượng logic 40 GiB:

| Số đo | Ý nghĩa | Không thể suy ra ngay |
|---|---|---|
| Đĩa ảo 40 GiB | Không gian thiết bị mà guest có thể được trình bày | Host đã dành đủ 40 GiB trên ổ thật |
| Phân vùng và filesystem trong guest | Phần guest đã chia, định dạng và mount | Toàn bộ dung lượng đĩa ảo đã sử dụng được |
| Dung lượng image thực chiếm trên host | Block lưu trữ đã cấp phát cho image | Guest đang chứa đúng từng ấy dữ liệu ứng dụng |
| Chỗ trống filesystem host | Khả năng chứa thêm image, log, snapshot | Mỗi guest còn bao nhiêu chỗ trống |

Image dạng tăng trưởng như qcow2 có thể tăng khi guest ghi dữ liệu. Xóa tệp trong guest không bảo đảm host thu hồi dung lượng ngay; còn phụ thuộc discard, chuỗi snapshot và lớp lưu trữ. QEMU mô tả các định dạng và cơ chế này trong [Disk Images](https://www.qemu.org/docs/master/system/images.html).

Hai cảnh báo độc lập cần theo dõi:

- **Guest đầy:** ứng dụng trong guest có thể không ghi được dù host còn nhiều chỗ.
- **Host đầy:** image không thể tăng hoặc ghi tiếp dù `df` trong guest còn báo trống. Tình huống này có thể ảnh hưởng nhiều VM.

Không xóa image hoặc snapshot trên host để “dọn cache” nếu chưa biết chúng thuộc VM nào và có phụ thuộc gì.

### 2.4 Container không nhận một máy tính riêng như VM

Container Linux thông thường dùng chung kernel với container host. Namespaces thay đổi góc nhìn; cgroups kiểm soát tài nguyên. Mặc định Docker không đặt giới hạn CPU/RAM riêng cho mọi container. Việc ứng dụng chạy trong container không tự tạo ra ngân sách tài nguyên an toàn.

Khi Docker chạy trong VM, có hai lớp giới hạn: tài nguyên VM được cấp và giới hạn container trong VM. Container không thể biến mức cấp phát VM thành năng lực của toàn bộ máy vật lý. Xem [Resource constraints của Docker](https://docs.docker.com/engine/containers/resource_constraints/).

## 3. Mạng: cùng một địa chỉ localhost nhưng khác điểm đến

### 3.1 Địa chỉ thuộc về ngữ cảnh mạng

Trong VM thông thường:

- `127.0.0.1` trên host trỏ về host.
- `127.0.0.1` trong guest trỏ về guest.
- IPv6 loopback `::1` cũng có tính cục bộ tương tự.
- `0.0.0.0` trong cấu hình lắng nghe nghĩa là mọi địa chỉ IPv4 cục bộ của **ngữ cảnh đó**, không phải mọi máy trong hạ tầng.

Vì vậy, host và guest có thể đồng thời chạy dịch vụ tại `127.0.0.1:8000` mà không tranh cùng socket. Host truy cập `localhost:8000` sẽ không tự đi vào guest.

Đối với container, network namespace có thể riêng hoặc được chia sẻ theo cấu hình. Chế độ host networking khác mô hình bridge; không mặc định rằng mọi container đều có loopback riêng.

### 3.2 NAT, bridge và mạng cô lập không có cùng đường đi

| Kiểu kết nối VM | Cách hình dung | Hệ quả quản trị |
|---|---|---|
| Mạng NAT do libvirt quản lý | Guest dùng mạng riêng; lưu lượng ra ngoài thường qua host và được NAT IPv4 | Guest có Internet không có nghĩa LAN đã truy cập được dịch vụ guest |
| Bridge ra LAN | NIC ảo nối vào bridge liên kết với LAN | Guest có thể là một máy có địa chỉ riêng trên LAN; kiểm tra chính sách LAN và guest |
| Mạng isolated của libvirt | Không cấu hình chuyển tiếp ra mạng ngoài | Vẫn có thể có giao tiếp host–guest và giữa các guest; không đồng nghĩa mọi thành viên cách ly với nhau |

Đây là mô hình khái quát. Địa chỉ, DNS, IPv6, lọc bridge và các luật được cài đặt thực tế phải kiểm tra theo mạng đang dùng. Libvirt mô tả từng chế độ trong [Network XML](https://libvirt.org/formatnetwork.html).

Với libvirt system mode trên Ubuntu, có thể gặp mạng tên `default` và bridge `virbr0`. Không đoán chúng luôn tồn tại hoặc dùng đúng một dải IP. Cũng không lấy kết quả của `qemu:///session` để kết luận VM trong `qemu:///system` đã biến mất. Xem [hướng dẫn libvirt của Ubuntu](https://ubuntu.com/server/docs/how-to/virtualisation/libvirt/).

## 4. Tường lửa: xác định điểm cuối trước khi chọn nơi sửa luật

Một kết nối thành công cần nhiều điều kiện đồng thời:

```text
Máy khách
  → có đường đến đúng địa chỉ đích
  → đi qua các lớp lọc phù hợp
  → đến địa chỉ/cổng mà ứng dụng thực sự lắng nghe
  → ứng dụng chấp nhận yêu cầu
  → có đường phản hồi
```

Mở một cổng không làm ứng dụng tự chạy. Ứng dụng đã chạy không làm cổng tự truy cập được từ mọi nơi.

### 4.1 Tường lửa của host và guest là hai chính sách khác nhau

| Yêu cầu | Điểm cuối dịch vụ | Nơi cần kiểm tra |
|---|---|---|
| SSH đến địa chỉ host | SSH server của host | Socket và chính sách đầu vào host |
| Host truy cập HTTP đến IP guest | HTTP server của guest | Route của host, bind và tường lửa guest; các lớp lọc host có liên quan |
| Máy LAN truy cập IP guest qua mạng routed/NAT đã được cấu hình | Dịch vụ trong guest | Cấu hình chuyển tiếp/NAT, chính sách forwarding host, guest và thiết bị mạng |
| Máy LAN truy cập IP guest trên bridge | Dịch vụ trong guest | Đường LAN/bridge, lọc bridge nếu có, bind và tường lửa guest |
| Guest truy cập dịch vụ nằm trên host | Dịch vụ của host | Địa chỉ đích, bind và chính sách đầu vào host |

Với lưu lượng IP được host định tuyến qua mình, cần xem đường **forwarding**, không chỉ đường **input** dành cho dịch vụ của host. Lưu lượng bridge có thể còn chịu lọc tầng bridge hoặc tương tác với bridge netfilter. Không áp một sơ đồ chain cho mọi topology.

Ví dụ, cho phép TCP/22 trên host không đồng nghĩa SSH của guest đã được cho phép. Nếu hai máy cùng chạy SSH, chúng là hai điểm cuối khác nhau dù cùng dùng số cổng 22.

Ubuntu dùng UFW như công cụ quản lý tường lửa phổ biến; Linux bên dưới có cơ chế netfilter. Trạng thái UFW không phải bản kê đầy đủ mọi quy tắc do mọi thành phần tạo ra. Tham khảo [Firewalls của Ubuntu Server](https://ubuntu.com/server/docs/how-to/security/firewalls/).

### 4.2 Đừng lấy NAT làm cam kết bảo mật đầy đủ

NAT mô tả biến đổi địa chỉ, không thay thế chính sách truy cập:

- Cần biết có port forwarding hoặc proxy nào đang công khai dịch vụ hay không.
- Host và các guest cùng mạng vẫn có thể có đường đến nhau.
- Không suy luận chính sách IPv6 từ một sơ đồ NAT IPv4.
- Với bridge ra LAN, không coi địa chỉ riêng RFC 1918 là bằng chứng dịch vụ không ai khác truy cập được.

Hãy ghi rõ phạm vi mong muốn, ví dụ “chỉ host được truy cập dịch vụ thử nghiệm trong guest”, rồi kiểm chứng từ nguồn tương ứng. “Cổng đã mở” là mô tả quá thiếu ngữ cảnh.

### 4.3 Trường hợp container được publish cổng

Docker Engine trên Linux có thể tạo luật mạng và tường lửa cho bridge và port publishing. Docker cảnh báo lưu lượng publish cổng có thể đi qua đường không chịu các luật UFW theo cách người quản trị mong đợi.

Vì vậy, `ufw deny` trên host không đủ để kết luận cổng container đã bị chặn. Cần biết backend tường lửa, địa chỉ publish và tài liệu phù hợp với phiên bản. Không tắt cơ chế tạo luật của Docker để thử sửa nhanh vì có thể làm hỏng kết nối hoặc thay đổi mức phơi bày. Xem [Packet filtering and firewalls của Docker](https://docs.docker.com/engine/network/packet-filtering-firewalls/).

Đây là lý do phải phân biệt **dịch vụ trực tiếp trên host**, **dịch vụ trong VM** và **dịch vụ container được publish**, dù người dùng cuối đều nhìn thấy một URL.

## 5. Dữ liệu: tách vị trí logic khỏi vật mang dữ liệu

### 5.1 Tệp của guest thường nằm trong thiết bị đĩa ảo

Ví dụ minh họa:

```text
HOST:
  /kho-vm/lab-guest.qcow2      ← image đĩa, đường dẫn ví dụ

        được trình bày cho VM thành

GUEST:
  /dev/vda
    └── filesystem
        └── /home/learner/report.txt
```

Tệp `report.txt` không xuất hiện như một tệp cùng tên trong `/home/learner/` của host. Host lưu image; guest quản lý filesystem bên trong thiết bị ảo. Nguồn đĩa cũng có thể là logical volume hoặc lưu trữ mạng thay vì một file qcow2.

Không mount ghi filesystem guest từ host trong lúc guest đang dùng nó. Hai bên ghi không phối hợp có thể gây hỏng dữ liệu. Khi cần lấy dữ liệu, dùng cơ chế đã được quản trị cho phép, hoặc quy trình backup/restore nhất quán thay vì chỉnh trực tiếp image đang hoạt động.

### 5.2 Chia sẻ thư mục là một liên kết được cấu hình, không phải mặc định

Một thư mục có thể được chia sẻ qua virtiofs, dịch vụ mạng hoặc cơ chế khác. Khi đó cần ghi rõ:

- Đường dẫn nguồn ở máy nào, đường dẫn mount ở máy nào.
- Chỉ đọc hay đọc/ghi.
- UID/GID và ánh xạ quyền áp dụng.
- Dữ liệu đó có nằm trong snapshot đĩa VM hay ở bên ngoài.

Cùng tên tài khoản không bảo đảm cùng UID/GID. Tạo cùng một pathname trên hai máy cũng không tạo chia sẻ. Chia sẻ là một phần của cấu hình và phải được quản lý như một quyền truy cập.

### 5.3 Với container, có ba nơi thường dễ nhầm

| Nơi ghi | Ý nghĩa vận hành |
|---|---|
| Writable layer của container | Gắn với container đó; xóa container có thể làm mất dữ liệu trong lớp này |
| Named volume | Do Docker quản lý, có vòng đời tách khỏi container |
| Bind mount | Một đường dẫn cụ thể ở container host được đưa vào container |

Docker volume không tự biến thành một bản sao lưu ở máy khác. Phải xác định volume nào cần bảo vệ và có quy trình khôi phục. Xem [Volumes](https://docs.docker.com/engine/storage/volumes/).

Bind mount đọc/ghi có thể cho phép ứng dụng container thay đổi dữ liệu nguồn trên container host. Khi chỉ cần đọc, ưu tiên cấu hình chỉ đọc phù hợp. Nguồn bind mount thuộc máy chạy Docker daemon, không nhất thiết thuộc máy đang mở Docker CLI. Xem [Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/).

Không cấp mount thư mục gốc, socket quản trị hay quyền rộng chỉ để giải quyết lỗi đường dẫn. Hãy sửa ánh xạ đúng phạm vi dữ liệu ứng dụng cần.

### 5.4 Snapshot không thay thế kế hoạch sao lưu

Snapshot dùng để giữ một trạng thái trong hệ thống lưu trữ; backup phải có mục tiêu khôi phục rõ ràng, vị trí bảo vệ và kiểm tra phục hồi.

Trước khi bảo vệ một ứng dụng, lập danh sách:

1. Đĩa ảo và cấu hình VM cần khôi phục.
2. Thư mục chia sẻ, volume hoặc kho dữ liệu nằm ngoài đĩa VM.
3. Cách bảo đảm dữ liệu ứng dụng nhất quán, nhất là cơ sở dữ liệu.
4. Nơi giữ bản sao độc lập với host đang vận hành.
5. Bài kiểm tra khôi phục và người chịu trách nhiệm.

Copy một image đang được ghi không tự bảo đảm bản copy có trạng thái nhất quán. Snapshot của một đĩa cũng không tự bao gồm thư mục chia sẻ nằm ở nơi khác.

## 6. Thực hành an toàn: cùng cổng, cùng tên tệp, nhưng hai hệ thống khác nhau

### 6.1 Mục đích và điều kiện

Bài lab chỉ dùng **host và một VM do bạn quản lý**, không thử truy cập máy người khác và không kiểm tra vượt cách ly.

Chuẩn bị:

- Ubuntu host có quyền đọc thông tin VM bằng libvirt system mode.
- Một Ubuntu VM đang chạy; truy cập được console của nó.
- `python3` và `curl` đã có trên cả hai máy.
- Cổng TCP/8000 chưa có dịch vụ lắng nghe ở mỗi máy.
- Hai terminal cho host và hai terminal cho guest, đánh dấu rõ vai trò.
- Không dùng thư mục chia sẻ cho dữ liệu lab.

Lab không bật/tắt UFW, không sửa Netplan, không thêm NAT hoặc port forwarding. HTTP server chỉ bind vào IPv4 loopback và chỉ chứa dữ liệu giả. Không dùng Python HTTP server này làm dịch vụ sản xuất.

Nếu thiếu công cụ hoặc quyền, ghi nhận điều kiện chưa đạt; không thay cấu hình hệ thống chỉ để cố hoàn thành lab.

### 6.2 Bước 1: lập “thẻ căn cước” cho từng terminal

Chạy riêng trên host và guest:

```bash
hostname
id
systemd-detect-virt
uname -r
ip -br address
ip route
```

Ghi lại vai trò do bạn xác nhận từ console, hostname, kết quả phát hiện ảo hóa, địa chỉ IPv4 và default route.

`systemd-detect-virt` cung cấp dấu hiệu về môi trường ảo hóa. Kết quả `none` đi kèm mã thoát khác 0 có thể là trạng thái bình thường khi không phát hiện ảo hóa. Nó không phải bằng chứng duy nhất để phân quyền hoặc xác nhận an toàn; host của bài lab cũng có thể nằm trong một VM của lớp hạ tầng khác. Xem [manual của systemd](https://www.freedesktop.org/software/systemd/man/latest/systemd-detect-virt.html).

### 6.3 Bước 2: đối chiếu cấp phát với góc nhìn guest

**Trên host**, thay `lab-ubuntu` bằng tên đúng của VM được phép xem:

```bash
virsh -c qemu:///system list --all
VM='lab-ubuntu'
virsh -c qemu:///system dominfo "$VM"
virsh -c qemu:///system domblklist "$VM" --details
virsh -c qemu:///system domiflist "$VM"
```

Nếu bị từ chối quyền, dùng tài khoản quản trị đã được cấp sẵn; không tự mở rộng quyền quản lý libvirt.

**Trong guest**:

```bash
nproc
free -h
lsblk -o NAME,SIZE,TYPE,MOUNTPOINTS
df -h /
```

Ghi một ánh xạ từ nguồn đĩa host sang thiết bị và filesystem guest. Không yêu cầu dung lượng `df` bằng dung lượng thiết bị; khác biệt do phân vùng, định dạng hoặc phần chưa mở rộng có thể hợp lệ.

Các lệnh `dominfo`, `domblklist` và `domiflist` phục vụ quan sát cấu hình, không thay đổi cấp phát. Tham khảo [manual virsh](https://libvirt.org/manpages/virsh.html).

### 6.4 Bước 3: quan sát tường lửa tại đúng hai nơi

Chạy riêng trên host và guest nếu tài khoản có quyền:

```bash
sudo ufw status verbose
ss -ltn
```

Lập hai dòng ghi chép: “UFW trên host” và “UFW trong guest”. Nếu UFW không được cài, ghi đúng điều đó; nếu inactive, ghi inactive. Không suy ra rằng toàn bộ hệ thống không có lọc gói.

Kiểm tra danh sách socket: nếu cổng 8000 đã được dùng ở bất kỳ máy nào, dừng phần server của lab để tránh ảnh hưởng dịch vụ có sẵn. Không dừng dịch vụ đó hoặc đổi luật để giành cổng.

### 6.5 Bước 4: tạo hai server loopback với hai dấu nhận diện

**Terminal phục vụ trên host**:

```bash
LAB_DIR=$(mktemp -d)
printf '%s\n' 'HOST-LAB' > "$LAB_DIR/marker.txt"
printf 'Thu muc lab tren host: %s\n' "$LAB_DIR"
python3 -m http.server 8000 --bind 127.0.0.1 --directory "$LAB_DIR"
```

**Terminal phục vụ trong guest**:

```bash
LAB_DIR=$(mktemp -d)
printf '%s\n' 'GUEST-LAB' > "$LAB_DIR/marker.txt"
printf 'Thu muc lab trong guest: %s\n' "$LAB_DIR"
python3 -m http.server 8000 --bind 127.0.0.1 --directory "$LAB_DIR"
```

Mỗi lệnh server chạy foreground; giữ terminal đó mở. Thư mục tạm có tên ngẫu nhiên; tệp đều tên `marker.txt`, nhưng nội dung và máy lưu khác nhau. Không đưa tệp thật hay bí mật vào đây.

Python hỗ trợ chọn địa chỉ bind và thư mục phục vụ trong [tài liệu http.server](https://docs.python.org/3/library/http.server.html#command-line-interface).

### 6.6 Bước 5: kiểm chứng từ terminal thứ hai của từng máy

Chạy **trên host**, rồi chạy **trong guest**:

```bash
ss -ltn '( sport = :8000 )'
curl --noproxy '*' --max-time 3 http://127.0.0.1:8000/marker.txt
```

Kết quả mong đợi:

| Nơi chạy curl | Nội dung | Kết luận được phép rút ra |
|---|---|---|
| Host | `HOST-LAB` | Loopback host đi đến server host |
| Guest | `GUEST-LAB` | Loopback guest đi đến server guest |

Ở cả hai máy, socket phải chỉ lắng nghe trên `127.0.0.1:8000`, không phải `0.0.0.0:8000`. Nếu không khớp, dừng và xác minh lại terminal/lệnh server.

**Không được suy ra** từ kết quả này rằng tường lửa đã bảo vệ mọi interface, hoặc máy ngoài có thể truy cập guest. Lab kiểm chứng hai ngữ cảnh loopback, không phải thử nghiệm đường LAN–guest.

### 6.7 Bước 6: dọn đúng nơi và ghi kết luận

Trên mỗi terminal đang chạy server:

1. Nhấn `Ctrl+C` để dừng server của lab.
2. Kiểm tra biến vẫn là thư mục vừa tạo.
3. Xóa đúng tệp lab rồi xóa thư mục rỗng.

```bash
printf '%s\n' "$LAB_DIR"
rm -- "$LAB_DIR/marker.txt"
rmdir -- "$LAB_DIR"
```

Không dùng xóa đệ quy và không xóa pathname suy đoán. Nếu biến mất do mở terminal mới, dùng đường dẫn đã ghi ở bước 4 và xác minh trước khi dọn.

Tại terminal kiểm tra của từng máy, xác nhận server lab không còn lắng nghe:

```bash
ss -ltn '( sport = :8000 )'
```

Bản ghi hoàn thành cần có: nhận diện hai máy, cấp phát VM, thiết bị đĩa guest, hai trạng thái UFW, hai nội dung HTTP và xác nhận server đã dừng.

## 7. Chẩn đoán theo lớp thay vì sửa nhiều nơi cùng lúc

Khi một dịch vụ trong guest không truy cập được, ưu tiên thu thập bằng chứng chỉ đọc:

1. **Đúng máy:** xác nhận terminal và địa chỉ VM.
2. **Đúng ứng dụng:** kiểm tra trạng thái dịch vụ, log liên quan và cổng.
3. **Đúng bind:** `ss -ltn` trong guest; loopback không nhận kết nối đến IP NIC.
4. **Đúng đường:** route, kiểu mạng VM, interface và địa chỉ đích.
5. **Đúng chính sách:** guest firewall; forwarding/bridge/NAT ở host khi liên quan; thiết bị hoặc chính sách hạ tầng phía ngoài.
6. **Đúng phản hồi:** kiểm tra đường về và kết quả ứng dụng.

| Hiện tượng | Giả thuyết cần kiểm chứng | Không nên kết luận vội |
|---|---|---|
| Curl localhost trong guest thành công, từ host không vào được | Chỉ bind loopback; thiếu route; lọc gói | “Chắc chắn do UFW host” |
| Host truy cập guest được, máy LAN không được | NAT/chuyển tiếp hoặc chính sách LAN khác đường host–guest | “Guest hỏng mạng” |
| SSH vào host được nhưng không vào guest | Hai endpoint hoặc đường mạng khác nhau | “Cổng 22 đã mở nên guest phải vào được” |
| Guest báo còn đĩa trống nhưng VM lỗi ghi | Host/storage pool đầy; lỗi backend | “Guest không thể thiếu lưu trữ” |
| Dữ liệu mất sau khi thay container | Ghi vào writable layer, mount sai hoặc volume khác | “Docker đã sao lưu dữ liệu” |

`Connection refused` thường gợi ý không có listener hoặc bị chủ động từ chối. Timeout có thể do lọc, lỗi đường đi hoặc phản hồi. Một lỗi curl không xác định duy nhất nguyên nhân.

Không dùng `ufw disable`, xóa toàn bộ ruleset, đổi bridge hay mở rộng quyền thư mục làm bước chẩn đoán đầu tiên. Mỗi lần chỉ thay một yếu tố trong phạm vi được phép và có cách hoàn tác.

## 8. Tự kiểm tra

### Câu hỏi

1. Chạy `sudo apt upgrade` trong guest có cập nhật hypervisor trên host không?
2. Guest được cấp 4 GiB RAM. Vì sao không thể lấy số `free -h` trong guest so trực tiếp với RSS của QEMU?
3. Host và guest cùng có `/home/learner/report.txt`. Điều gì chứng minh chúng thực sự chia sẻ dữ liệu?
4. Host cho phép TCP/22. Điều đó bảo đảm SSH guest truy cập được không?
5. Vì sao container có named volume vẫn cần backup?
6. Lab nhận hai nội dung khác nhau từ cùng URL loopback đã chứng minh điều gì, và chưa chứng minh điều gì?

### Tự đối chiếu

1. Không. Lệnh tác động hệ thống gói của guest.
2. Hai số đo có phạm vi và cách hạch toán khác nhau, gồm cache và overhead.
3. Cấu hình chia sẻ/mount và nguồn dữ liệu thực tế; chỉ giống pathname không đủ.
4. Không. Cần đúng địa chỉ, đường đi, listener và các chính sách liên quan.
5. Volume tách vòng đời khỏi container nhưng vẫn có thể mất do xóa nhầm hoặc hỏng nơi lưu trữ.
6. Chứng minh loopback và dịch vụ của hai hệ thống tách biệt trong mô hình lab; không chứng minh chính sách truy cập từ LAN hay Internet.

## Kết luận

Khi quản trị Linux trong môi trường ảo hóa, hãy tách ba bản đồ: **tài nguyên được cấp từ đâu**, **gói tin đi đến đâu** và **dữ liệu thực sự nằm ở đâu**. Chỉ sau khi xác định đúng host, guest và lớp container nếu có, mới chọn lệnh quan sát hoặc thay đổi. Cách làm này tránh sửa nhầm máy, mở nhầm cổng và bỏ sót dữ liệu cần bảo vệ.
