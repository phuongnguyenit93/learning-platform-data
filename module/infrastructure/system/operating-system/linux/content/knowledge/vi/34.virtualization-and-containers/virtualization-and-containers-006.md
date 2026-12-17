# Giới thiệu LXD hoặc Incus cho system container

## Mục tiêu và phạm vi

Trong chương **Ảo hóa và container** của module Linux, system container là cách tạo một môi trường Linux gần giống máy chủ riêng để học quản trị mà không khởi động thêm một kernel. Bài này giúp bạn:

- Phân biệt system container, application container và máy ảo.
- Nhận diện vai trò của LXD, Incus, image, profile, storage pool và mạng bridge.
- Tạo một container Ubuntu không đặc quyền, giới hạn tài nguyên, cài gói bằng APT và thử phục hồi snapshot.
- Biết thao tác nào thuộc host, thao tác nào thuộc container và vì sao container không thay thế phòng lab về kernel.

Bài chọn **LXD trên Ubuntu 24.04 LTS** cho một quy trình thực hành xuyên suốt. Incus được giới thiệu để bạn nhận diện lựa chọn khác, không yêu cầu cài đồng thời hai hệ thống.

## 1. System container là gì?

System container có không gian người dùng riêng: cây thư mục gốc, thư viện, trình quản lý gói, tài khoản và các tiến trình dịch vụ. Nó có thể chạy một hệ thống init như systemd và nhiều dịch vụ cùng lúc. Tuy nhiên, các tiến trình ấy vẫn sử dụng **kernel của host**. Namespaces tạo các góc nhìn tách biệt về tài nguyên; cgroups phục vụ quản lý, giới hạn tài nguyên. Không có một kernel mới được khởi động cho từng system container.

| Tiêu chí | System container | Application container | Máy ảo |
|---|---|---|---|
| Đơn vị thường quản lý | Một môi trường Linux gồm nhiều tiến trình, dịch vụ | Một ứng dụng hoặc thành phần ứng dụng | Một máy khách với hệ điều hành riêng |
| Kernel | Dùng kernel host | Thông thường dùng kernel host trên Linux | Có kernel khách |
| Cách sử dụng điển hình | Lab APT, systemd, người dùng, dịch vụ | Đóng gói, triển khai ứng dụng | Lab boot, kernel, hệ điều hành khác |
| Giới hạn quan trọng | Không tự chọn kernel độc lập với host | Không đồng nhất với một máy chủ Linux đầy đủ | Cần thêm tài nguyên cho hệ điều hành khách |

“Một ứng dụng” là cách tổ chức phổ biến, không phải quy luật rằng application container chỉ được có đúng một tiến trình. Việc dùng kernel chung là khác biệt nền tảng, không phải số tiến trình. Tham khảo [giải thích containers và VMs của Incus](https://linuxcontainers.org/incus/docs/main/explanation/containers_and_vms/).

**Hệ quả cho việc học Linux:** có thể dùng container để thử cấu hình dịch vụ mà không cài dịch vụ đó lên host. Nhưng thử GRUB, nạp kernel module hoặc đánh giá một kernel Ubuntu mới cần máy ảo hay máy thật. Cài gói kernel bên trong container không làm nó chạy kernel ấy.

## 2. LXD, Incus và cái tên LXC

- **LXD** là hệ thống quản lý instance của Canonical, hỗ trợ container và máy ảo. Trong bài, chỉ dùng system container.
- **Incus** là lựa chọn do cộng đồng phát triển, cũng quản lý system container và máy ảo; các phiên bản hiện hành còn có khả năng quản lý application container. Không nên hiểu Incus chỉ là tên khác của một lệnh LXD.
- Với **LXD**, daemon quản lý tài nguyên ở host; CLI thường dùng là `lxc`. Tên này dễ bị nhầm với bộ lệnh LXC cấp thấp kiểu `lxc-start`. Không quản lý cùng một instance bằng hai hệ công cụ khác nhau.
- Với **Incus**, CLI là `incus`. Khái niệm khá gần LXD, nhưng cách cài, quyền truy cập, phiên bản API và nguồn image phải kiểm tra theo tài liệu Incus, không thay hàng loạt chữ `lxc` thành `incus`.

Có thể hình dung: **CLI → daemon/API → instance, storage và network**. Lệnh tạo container được gửi cho daemon; nó không chỉ tạo một thư mục trong tài khoản người gọi. Xem [tổng quan LXD](https://canonical.com/lxd/docs/latest/) và [giới thiệu Incus](https://linuxcontainers.org/incus/introduction/).

### Những đối tượng cần nhận diện

| Đối tượng | Ý nghĩa trong bài |
|---|---|
| Image | Mẫu hệ thống dùng để tạo container; không phải container đang chạy |
| Instance | Môi trường cụ thể, có tên, trạng thái và dữ liệu riêng |
| Storage pool | Nơi LXD lưu dữ liệu instance, image và snapshot |
| Root disk | Thiết bị đĩa gốc của instance, được đặt trong một pool |
| Profile | Bộ cấu hình và thiết bị dùng chung cho nhiều instance |
| Managed bridge | Mạng bridge được LXD quản lý cho các NIC của instance |

Profile không chỉ là bản mẫu được sao chép một lần: sửa profile có thể ảnh hưởng các instance đang sử dụng nó. Cấu hình trực tiếp trên instance được ưu tiên hơn cấu hình từ profile. `lxc config show --expanded` giúp nhìn cấu hình sau khi kết hợp các nguồn. Xem [quy tắc profile của LXD](https://canonical.com/lxd/docs/latest/profiles/).

## 3. Ranh giới an toàn trước khi thực hành

### Không đặc quyền không có nghĩa là không có root trong container

Container LXD mặc định là **unprivileged**. UID 0 trong container được ánh xạ thành UID không đặc quyền ở host. Vì vậy, `id` hiển thị `root` bên trong không có nghĩa tiến trình đang là root của host.

Điều này khác với quyền quản lý daemon. Tài khoản có toàn quyền truy cập socket LXD có thể thực hiện các thao tác quản trị rất mạnh. Không cấp quyền ấy cho người chỉ cần sử dụng một dịch vụ trong container. Bài dùng `sudo` ở host, không thêm tài khoản vào nhóm `lxd`. Xem [mô hình bảo mật container](https://canonical.com/lxd/docs/latest/explanation/security/) và [cảnh báo về quyền truy cập daemon](https://canonical.com/lxd/docs/latest/installing/#manage-access-to-lxd).

Các nguyên tắc của phòng lab:

- Không bật `security.privileged=true`, không tắt AppArmor hoặc seccomp để vượt lỗi.
- Không gắn thư mục nhạy cảm của host, socket Docker hay thiết bị vật lý vào container.
- Không bật nesting khi không có nhu cầu rõ ràng.
- Không mở API quản trị ra mạng, không tạo chuyển tiếp cổng từ Internet.
- Chỉ dùng image đáng tin cậy; cập nhật host và phần mềm bên trong container.

Đây là cấu hình lab hạn chế quyền, không phải môi trường đủ an toàn để chạy mã thù địch. Hai container dùng chung kernel vẫn chia sẻ một phần rủi ro. Các biện pháp bảo vệ bổ sung được trình bày trong [hướng dẫn hardening LXD](https://canonical.com/lxd/docs/latest/howto/security_harden/).

## 4. Ví dụ xuyên suốt: một máy Ubuntu thu nhỏ để thử APT và snapshot

### Bối cảnh, điều kiện và kết quả cần có

Bạn quản trị một **máy Ubuntu 24.04 LTS mới dành riêng cho lab**, có thể là VM chạy trên máy cá nhân. Giả định máy có 2 CPU, 4 GiB RAM, ít nhất 15 GiB đĩa trống và truy cập được Snap Store, máy chủ image Ubuntu, kho APT. Đây là ngân sách gợi ý cho bài, không phải yêu cầu tối thiểu của sản phẩm.

Host chưa được dùng để quản lý container quan trọng. Nếu đã có LXD hoặc Incus đang vận hành, **không chạy lại phần khởi tạo** trên đó; dùng một VM sạch để tránh đụng profile, pool và mạng hiện có. Không đặt host của bài bên trong một container khác.

Ta sẽ tạo duy nhất instance `linux-sys-lab`:

- Ubuntu 24.04, dùng chung kernel với host.
- RAM giới hạn 1 GiB; được dùng một CPU theo `limits.cpu`.
- Root disk đặt trong pool `default` dùng driver `dir`.
- NIC nối vào bridge riêng `lxdbr0`, có IPv4 NAT để tải gói.
- Không bind mount từ host; không công bố dịch vụ ra Internet.

Các lệnh dưới đây **được nhập tại terminal của host**, trừ nội dung được truyền qua `lxc exec`. Kết quả mô tả là tiêu chí đối chiếu, không phải log đã chạy trên máy của bạn. Chạy từng khối, kiểm tra thành công rồi mới tiếp tục.

### Bước 1: kiểm tra host và cài LXD

```bash
cat /etc/os-release
uname -r
free -h
df -h /
ip -4 address
ip -4 route show table all
command -v snap
```

Đọc địa chỉ và route, kể cả route VPN. Ví dụ dùng mạng `10.77.60.0/24`; chỉ dùng nếu dải này không chồng lấn mạng hiện có. Nếu bị trùng, chọn một dải riêng khác và thay địa chỉ bridge tương ứng ở bước sau. Không sửa Netplan của NIC vật lý để làm bài này.

Nếu thiếu `snap` trên host Ubuntu tối giản, cài `snapd` bằng APT trước:

```bash
sudo apt update
sudo apt install snapd
```

Trên host chưa cài LXD:

```bash
snap info lxd
sudo snap install lxd
snap list lxd
lxc --version
```

Lệnh cài không chỉ định channel đi theo lựa chọn mặc định của nhà phát hành. Ghi lại phiên bản và channel thực tế để tra đúng tài liệu; không giả định mọi thời điểm đều cài cùng một bản. Không tự đổi channel của bản đang vận hành để khớp bài. Cách cài và cơ chế cập nhật snap được mô tả trong [tài liệu cài LXD](https://canonical.com/lxd/docs/latest/installing/).

### Bước 2: khởi tạo có chủ đích, không chọn đĩa vật lý

```bash
sudo lxd init
```

Câu hỏi và thứ tự có thể thay đổi theo phiên bản. Chọn theo ý nghĩa sau:

| Nội dung câu hỏi | Lựa chọn cho lab sạch |
|---|---|
| Tạo hoặc gia nhập cluster | Không |
| Tạo storage pool | Có, tên `default` |
| Storage backend | `dir`; không chọn thiết bị đĩa hay phân vùng |
| Tích hợp dịch vụ hạ tầng ngoài nếu được hỏi | Không |
| Tạo local network bridge | Có, tên `lxdbr0` |
| IPv4 của bridge | `10.77.60.1/24`, sau khi kiểm tra không trùng |
| IPv4 NAT | Có |
| IPv6 | `none`, để giảm biến số trong bài |
| Truy cập LXD qua mạng | Không |
| Tự cập nhật image đã cache | Có thể giữ mặc định |
| In preseed nếu được hỏi | Không cần |

**Tác động lên host:** bridge được quản lý có thể bật IP forwarding ở phạm vi host. Vì vậy, chỉ làm trên VM lab đã chọn, không áp dụng nguyên xi cho máy gateway hoặc máy nhiều NIC đang vận hành. Không bấm Enter liên tục theo mọi mặc định, đặc biệt ở câu hỏi storage. Xem [hướng dẫn khởi tạo và cảnh báo forwarding](https://canonical.com/lxd/docs/latest/howto/initialize/).

Driver `dir` dùng cấu trúc thư mục, dễ bắt đầu mà không phân vùng đĩa. Đổi lại, thao tác sao chép và snapshot kém tối ưu hơn các backend chuyên dụng. Không coi 15 GiB đĩa trống là quota của container: bài chưa cấu hình quota, nên vẫn phải theo dõi dung lượng host. Khả năng quota của `dir` còn phụ thuộc filesystem và project quota. Xem [driver directory](https://canonical.com/lxd/docs/latest/reference/storage_dir/).

Kiểm tra kết quả khởi tạo:

```bash
sudo lxc storage list
sudo lxc network show lxdbr0
sudo lxc profile show default
```

Cần thấy pool `default` có driver `dir`; bridge có địa chỉ IPv4 đã chọn và NAT bật; profile có root disk trỏ vào pool và NIC trỏ vào bridge. Managed bridge cung cấp DHCP/DNS cho mạng container. NAT không đồng nghĩa cô lập hoàn toàn: container có thể liên lạc với host và các máy cùng bridge theo luật mạng đang áp dụng. Xem [bridge network](https://canonical.com/lxd/docs/latest/reference/network_bridge/).

### Bước 3: tạo instance và giới hạn tài nguyên trước khi chạy

```bash
sudo lxc list
sudo lxc init ubuntu:24.04 linux-sys-lab
sudo lxc config set linux-sys-lab limits.memory=1GiB
sudo lxc config set linux-sys-lab limits.cpu=1
sudo lxc config show linux-sys-lab --expanded
sudo lxc start linux-sys-lab
sudo lxc list
sudo lxc info linux-sys-lab
```

Dừng nếu tên `linux-sys-lab` đã tồn tại; không xóa instance lạ để nhường tên. `ubuntu:24.04` chỉ image Ubuntu 24.04 LTS chính thức. `init` tạo instance nhưng chưa chạy; `start` khởi động instance đã tạo. `launch` gộp hai việc đó, nhưng bài tách riêng để bạn xem cấu hình trước khi chạy. Không thêm `--vm`, vì ta đang tạo container. Xem [tạo instance LXD](https://canonical.com/lxd/docs/latest/howto/instances_create/).

Tiêu chí: trạng thái `RUNNING`, loại container, có IPv4 thuộc subnet của bridge sau khi DHCP hoàn tất. Trong cấu hình expanded phải thấy hai giới hạn vừa đặt.

`limits.cpu=1` giới hạn tập CPU container được dùng, không dành riêng một lõi vật lý và không bảo đảm hiệu năng độc quyền. Nó cũng không phải cú pháp giới hạn 1% CPU. Khi cần kiểm soát thời lượng CPU còn có `limits.cpu.allowance`; bài không cần thêm tùy chọn này. Xem [tham chiếu resource limits](https://canonical.com/lxd/docs/latest/reference/instance_options/#resource-limits).

### Bước 4: quan sát hệ thống và cài gói bên trong

```bash
uname -r
sudo lxc exec linux-sys-lab -- uname -r
sudo lxc exec linux-sys-lab -- cat /etc/os-release
sudo lxc exec linux-sys-lab -- ps -p 1 -o comm=
sudo lxc exec linux-sys-lab -- id
sudo lxc exec linux-sys-lab -- cat /proc/self/uid_map
sudo lxc exec linux-sys-lab -- apt-get update
sudo lxc exec linux-sys-lab -- apt-get install -y tree
sudo lxc exec linux-sys-lab -- tree --version
```

Đối chiếu các quan sát:

1. Hai lệnh `uname -r` trên cùng host tại thời điểm này cho cùng phiên bản kernel.
2. `/etc/os-release` bên trong mô tả Ubuntu 24.04 của image, không chứng minh có kernel riêng.
3. PID 1 của image Ubuntu system container thông thường là `systemd`.
4. `id` thường cho UID 0; `uid_map` giúp kiểm tra ánh xạ UID ra ngoài namespace. Không yêu cầu một số UID host cố định, vì nó tùy cấu hình.
5. Gói `tree` được cài trong root filesystem của container, không cài vào root filesystem host.

`lxc exec` không cần SSH hay IP để đi vào container. Mặc định, lệnh chạy dưới root **bên trong**. Dấu `--` ngăn phần lệnh khách bị hiểu là tùy chọn CLI. Với chuyển hướng hoặc toán tử shell, phải chủ động gọi shell khách như ở bước 5, nếu không shell host có thể xử lý chúng. Xem [chạy lệnh trong instance](https://canonical.com/lxd/docs/latest/instance-exec/).

Ở đây dùng APT để cài một gói userspace nhỏ. Cài phần mềm bên trong bằng APT không cập nhật LXD snap ở host. Ngược lại, cập nhật image cache không tự nâng cấp các container đã tạo từ image đó. Cũng không xem system container là phép thử đầy đủ cho nâng cấp LTS có liên quan boot và kernel.

### Bước 5: thử snapshot và phục hồi bằng một tệp vô hại

Đầu tiên ghi giá trị gốc, dừng container để snapshot ở trạng thái tĩnh:

```bash
sudo lxc exec linux-sys-lab -- sh -c 'printf "version-1\n" > /root/lab-marker.txt'
sudo lxc stop linux-sys-lab
sudo lxc snapshot linux-sys-lab baseline
sudo lxc info linux-sys-lab
sudo lxc start linux-sys-lab
```

Sau đó thay đổi dữ liệu rồi phục hồi:

```bash
sudo lxc exec linux-sys-lab -- sh -c 'printf "version-2\n" > /root/lab-marker.txt'
sudo lxc exec linux-sys-lab -- cat /root/lab-marker.txt
sudo lxc stop linux-sys-lab
sudo lxc restore linux-sys-lab baseline
sudo lxc start linux-sys-lab
sudo lxc exec linux-sys-lab -- cat /root/lab-marker.txt
```

Trước restore, cần đọc được `version-2`; sau restore, phải là `version-1`. Nếu đúng, bạn đã quan sát việc quay lại dữ liệu đã chụp, không chỉ thấy thông báo lệnh thành công. Restore loại bỏ những thay đổi sau snapshot trên dữ liệu được phục hồi, nên chỉ dùng với container lab này.

Snapshot ở cùng pool không bảo vệ khi mất đĩa host. Nó cũng không mặc nhiên chứa dữ liệu của custom volume hay thư mục host được gắn vào. Dữ liệu quan trọng cần backup độc lập và thử khôi phục; database còn cần phương án nhất quán ở tầng ứng dụng. Xem [snapshot và backup instance](https://canonical.com/lxd/docs/latest/howto/instances_backup/).

### Bước 6: kết thúc và dọn đúng đối tượng

Nếu muốn giữ lab, chỉ dừng `linux-sys-lab`. Nếu đã xác nhận không cần dữ liệu của nó và snapshot nữa:

```bash
sudo lxc info linux-sys-lab
sudo lxc stop linux-sys-lab
sudo lxc delete linux-sys-lab
sudo lxc list
```

Nếu container đã dừng thì bỏ qua lệnh `stop`. Lệnh `delete` xóa vĩnh viễn instance và snapshot của nó; không dùng wildcard, không thêm `--force`. Pool, bridge và image cache có thể vẫn còn, đó không phải bằng chứng xóa instance thất bại. Bài không gỡ toàn bộ LXD hoặc xóa hạ tầng dùng chung. Xem [quản lý vòng đời instance](https://canonical.com/lxd/docs/latest/howto/instances_manage/).

## 5. Chẩn đoán theo lớp, không mở rộng đặc quyền để sửa lỗi

| Hiện tượng | Kiểm tra trước | Cách hiểu và hướng xử lý |
|---|---|---|
| `lxc` không tìm thấy | `snap list lxd`, đường dẫn lệnh | Xác minh snap đã cài và terminal nhận đường dẫn; không cài ngẫu nhiên thêm một runtime khác |
| Không kết nối được daemon | `sudo lxc info`, `snap services lxd` | Phân biệt thiếu quyền với daemon chưa sẵn sàng; không nới quyền socket cho mọi người |
| Không tạo được root disk | `sudo lxc storage list`, `sudo lxc profile show default` | Kiểm tra pool, root device và dung lượng host; không chọn một đĩa có dữ liệu để thử |
| Container không khởi động | `sudo lxc info linux-sys-lab --show-log` | Đọc lỗi storage, kernel hoặc cấu hình; không bật privileged như cách chữa chung |
| Chưa thấy IPv4 | `sudo lxc network show lxdbr0`, `sudo lxc exec linux-sys-lab -- ip -4 address` | Kiểm tra NIC, DHCP và thời gian khởi tạo trước khi sửa route |
| APT báo lỗi tên miền | `sudo lxc exec linux-sys-lab -- getent hosts archive.ubuntu.com` | Tách lỗi DNS khỏi lỗi tải gói, NAT, firewall hoặc kho phần mềm |
| Máy host gần đầy | `df -h /`, số snapshot của instance | `dir` và snapshot tiêu tốn đĩa thật; chỉ xóa đúng dữ liệu lab đã xác nhận |

Các lệnh log trong bảng dựa trên [hướng dẫn chẩn đoán instance](https://canonical.com/lxd/docs/latest/howto/instances_troubleshoot/). Nếu không có mạng, ghi lại địa chỉ, route, DNS và luật firewall liên quan; không tắt toàn bộ firewall để “thử cho nhanh”. Trước khi chia sẻ log, bỏ thông tin riêng như tên máy nội bộ, địa chỉ và dữ liệu nhạy cảm.

## 6. Điều cần nhớ khi đưa vào công việc thật

Phòng lab trên tập trung vào một instance. Với hệ thống vận hành, cần thêm thiết kế storage, backup ngoài host, kiểm soát quyền quản trị, chính sách mạng, cập nhật có kế hoạch và giám sát tài nguyên. Đừng chọn backend chỉ vì nó dễ cài trong bài.

Ranh giới quan trọng nhất là **container có userspace riêng nhưng kernel chung**. Điều này làm nó phù hợp để học APT, systemd và dịch vụ Linux với chi phí thấp, nhưng không biến nó thành máy ảo hoàn chỉnh. LXD và Incus là công cụ quản lý môi trường; chúng không tự thay thế chính sách bảo mật, backup hay quy trình nâng cấp của người quản trị.
