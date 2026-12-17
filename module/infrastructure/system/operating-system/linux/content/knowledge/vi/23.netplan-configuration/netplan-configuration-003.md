# Nhận diện tên interface và đối chiếu với địa chỉ MAC

Một máy Ubuntu có hai cổng mạng có thể hiển thị `enp1s0` và `enp7s0`, trong khi tài liệu triển khai chỉ ghi “NIC quản trị” và “NIC dữ liệu”. Nếu chọn interface chỉ từ thứ tự tên hoặc cổng đang có địa chỉ IP, cấu hình Netplan có thể bị gắn vào nhầm thiết bị.

Cách làm đáng tin cậy là xây dựng một bảng đối chiếu: tên hiện tại, MAC đang dùng, MAC permanent nếu có, đường dẫn thiết bị và vai trò được hồ sơ mạng xác nhận. Sau đó mới quyết định chọn interface theo tên hay thuộc tính trong Netplan.

Bài học thuộc chương **Cấu hình Netplan**, phục vụ quản trị Ubuntu trên máy trạm và máy chủ. Mục tiêu là nhận diện đúng đối tượng trước khi chỉnh DHCP, địa chỉ tĩnh, route hoặc tên interface.

## Mục tiêu và phạm vi thực hành

Sau bài này, bạn có thể:

- Liệt kê interface trong đúng ngữ cảnh host hoặc namespace.
- Phân biệt tên interface, ifindex, địa chỉ IP, MAC hiện tại và MAC permanent.
- Đọc tên dạng `eno...`, `ens...`, `enp...`, `enx...` ở mức định hướng, không suy vai trò mạng từ tên.
- Đối chiếu kết quả `ip link`, sysfs, udev và ethtool.
- Phân biệt NIC/vNIC với bridge, bond, VLAN, veth và loopback.
- Kết nối bằng chứng từ Linux với hồ sơ hypervisor/cổng vật lý và vai trò mạng.
- Đọc đúng Netplan definition ID, `match.macaddress`, `set-name` và thuộc tính đặt MAC.
- Nhận biết các điều kiện cần dừng trước khi áp cấu hình vì còn mơ hồ hoặc có nguy cơ nhắm nhầm interface.

Phần thực hành chính **chỉ đọc**. Không đổi tên, đổi MAC, đưa interface xuống, ngắt cáp hoặc áp Netplan để “xem đó có phải cổng đang dùng không”.

Một mục tùy chọn về đèn nhận diện cổng chỉ dành cho phần cứng được phép và người quan sát tại chỗ. Các ví dụ YAML là dữ liệu để phân tích, không phải yêu cầu chép đè cấu hình máy hiện tại.

Tên interface, MAC và IP trong bài là giả định. Khi làm thật, dùng dữ liệu của đúng máy được cấp quyền; không đưa MAC minh họa vào cấu hình vận hành.

## 1. Một interface có nhiều định danh

| Dữ kiện | Ví dụ | Nó giúp trả lời điều gì? |
|---|---|---|
| Tên hiện tại | `enp1s0` | Gọi đối tượng nào bằng công cụ Linux lúc này? |
| Ifindex | `2` | Định danh runtime trong network namespace hiện tại |
| MAC hiện tại | `52:54:00:12:34:56` | Địa chỉ tầng liên kết đang được interface sử dụng |
| MAC permanent | Giá trị driver/nền tảng báo | Định danh ổn định của thiết bị nếu được hỗ trợ |
| Đường dẫn thiết bị | PCI/USB path | Thiết bị ở vị trí/topology nào? |
| Driver | `virtio_net`, `igc` hoặc driver thật | Kernel đang dùng driver nào? |
| IP/prefix | `192.0.2.10/24` | Địa chỉ mạng đang gán cho đối tượng nào? |
| Vai trò | Quản trị, dữ liệu, storage | Theo thiết kế, interface phục vụ mục đích gì? |

Không một trường đơn lẻ nào thay thế toàn bộ bảng. Tên có thể đổi khi topology/chính sách đổi; MAC có thể bị thay đổi bởi cấu hình; ifindex là dữ kiện runtime; IP thuộc cấu hình mạng và có thể thay đổi.

Vai trò “quản trị” không tự được mã hóa trong tên `enp1s0`. Muốn xác nhận vai trò phải đối chiếu với thiết kế, đường đi và hồ sơ cổng/vNIC.

### Phân biệt định danh và trạng thái

Các nhãn `UP`, `DOWN`, carrier và địa chỉ IP là trạng thái. Chúng hữu ích để biết interface đang hoạt động thế nào, nhưng không xác định duy nhất cổng vật lý hoặc mục đích thiết kế.

Ví dụ một NIC storage chưa cắm mạng có thể DOWN nhưng vẫn là đúng NIC được cấp. Một cổng quản trị có thể chưa có IP vì cấu hình lỗi, không vì vậy đổi vai trò sang cổng khác đang có IP.

### Ifindex không phải tên bền vững để viết vào hồ sơ

Nếu thấy:

```text
2: enp1s0: ...
5: enp7s0: ...
```

Số đầu là ifindex. Không đặt quy tắc “interface số 2 luôn là quản trị”. Khi thiết bị xuất hiện lại hoặc môi trường thay đổi, số có thể khác.

Ifindex còn có phạm vi namespace. Hai namespace có cùng ifindex không tự chỉ cùng một interface của host.

## 2. Tên interface được tạo thế nào?

Ubuntu thường sử dụng cơ chế đặt tên dựa trên thông tin thiết bị và chính sách của hệ thống. Các thuộc tính như vị trí onboard, slot, đường dẫn phần cứng hoặc MAC có thể tham gia việc tạo tên.

Systemd-udev có thể xuất các tên ứng viên trong thuộc tính `ID_NET_NAME_*`; chính sách link/udev quyết định tên nào được dùng. Scheme và metadata có thể thay đổi giữa môi trường hoặc phiên bản. [Tài liệu cơ chế đặt tên interface](https://www.freedesktop.org/software/systemd/man/latest/systemd.net-naming-scheme.html).

### Một số dạng tên quen thuộc

| Dạng ví dụ | Hướng hiểu ban đầu |
|---|---|
| `eno1` | Tên theo thông tin onboard trong scheme phù hợp |
| `ens3` | Tên liên quan slot theo scheme phù hợp |
| `enp1s0` | Tên liên quan đường dẫn/topology thiết bị |
| `enx...` | Tên có thể được tạo từ MAC theo chính sách phù hợp |
| `wlp2s0` | Dạng thường gặp của WLAN theo đường dẫn |
| `eth0` | Tên có thể còn được dùng theo kernel/chính sách của môi trường |
| `lo` | Interface loopback |
| `br0`, `bond0`, `veth...` | Có thể là đối tượng phần mềm được tạo theo cấu hình |

Bảng giúp định hướng công cụ cần đọc, không phải một bộ giải mã toàn bộ tên trên mọi máy. Một tên tùy chỉnh có thể không tuân theo những dạng này.

Không suy từ `enp1s0` nhỏ hơn `enp7s0` rằng cổng thứ nhất là uplink. Không suy từ `eno1` rằng nó luôn là cổng có nhãn “1” ở mặt sau mọi chassis.

### Predictable không có nghĩa bất biến trong mọi thay đổi

Cơ chế đặt tên nhằm tận dụng thuộc tính ổn định, nhưng:

- Di chuyển NIC/USB adapter có thể đổi topology.
- Thay NIC ở cùng vị trí có thể giữ tên nhưng đổi MAC.
- Thay firmware, hypervisor hoặc scheme có thể làm tên thay đổi.
- Cấu hình udev/link hoặc Netplan có thể chủ động đặt tên.
- Image cloud hoặc container có chính sách riêng.

Vì vậy, tài liệu triển khai nên giữ nhiều thuộc tính và vai trò, không chỉ một tên được chép từ máy mẫu.

### Tên ứng viên udev khác tên runtime

Một thuộc tính như:

```text
ID_NET_NAME_PATH=enp1s0
```

không tự chứng minh interface hiện mang tên ấy. Một chính sách khác hoặc `set-name` có thể đã đặt tên chính là `mgmt0`.

Đọc tên runtime từ `ip link`, rồi dùng thuộc tính udev để hiểu nguồn gốc/định danh bổ sung. Không dùng giá trị candidate để gọi công cụ mà chưa xác nhận tên thật.

## 3. Liệt kê interface trước khi đi sâu

Trong đúng host/namespace được phép quan sát:

```bash
date --iso-8601=seconds
hostname
ip -br link
ip -br addr
```

Một đầu ra giả định:

```text
lo        UNKNOWN  00:00:00:00:00:00 <LOOPBACK,UP,LOWER_UP>
enp1s0    UP       52:54:00:12:34:56 <BROADCAST,MULTICAST,UP,LOWER_UP>
enp7s0    DOWN     52:54:00:65:43:21 <BROADCAST,MULTICAST>
br-data   UP       02:00:00:00:10:01 <BROADCAST,MULTICAST,UP,LOWER_UP>
```

Đây chỉ là minh họa định dạng. Không giả định số interface, tên hoặc trạng thái của máy bạn phải giống.

Đọc địa chỉ riêng giúp tránh nhầm MAC với IP:

```bash
ip -4 addr show
ip -6 addr show
```

`ip link` là công cụ xem/cấu hình thiết bị mạng; phần này chỉ dùng nhóm `show`. [Tài liệu ip link](https://man7.org/linux/man-pages/man8/ip-link.8.html).

### Tên có phần @ không được chép máy móc

Trong một số đầu ra, có thể thấy dạng:

```text
veth-lab@if8
```

Phần `@...` biểu diễn quan hệ link/peer theo cách công cụ hiển thị, không nhất thiết là một phần của tên interface cần đưa vào `dev`.

Lấy tên đối tượng thực từ đầu ra/công cụ có cấu trúc nếu cần, không tự tạo đường dẫn sysfs chứa nguyên mọi ký tự trang trí của bảng.

### Alternative name và alias

Một interface có thể có alternative name được hiển thị thêm. Alias cũng có thể là mô tả quản trị.

Không coi hai tên hiển thị trên cùng đối tượng là hai NIC độc lập. Cũng không mặc định mọi mô tả alias đều được kiểm chứng hoặc còn đúng sau một lần thay phần cứng.

Trong bảng đối chiếu, ghi tên chính hiện tại và tên bổ sung ở cột riêng.

## 4. MAC hiện tại và MAC permanent

### MAC hiện tại là giá trị đang được gán

Với Ethernet, MAC thường được hiển thị dạng sáu byte hex, ví dụ `52:54:00:12:34:56`.

Đọc chi tiết một interface đã có trong inventory:

```bash
ip -d link show dev enp1s0
cat /sys/class/net/enp1s0/address
```

File sysfs `address` phản ánh địa chỉ tầng liên kết hiện gán cho interface. Nó không tự là lời khẳng định giá trị được ghi sẵn vĩnh viễn trong phần cứng. [Giao diện sysfs cho thiết bị mạng](https://www.kernel.org/doc/Documentation/ABI/testing/sysfs-class-net).

Nếu hai lệnh được đọc trong cùng trạng thái, bạn thường có thể đối chiếu MAC hiện tại giữa chúng. Nếu khác, xác định thời điểm, ngữ cảnh và nguồn thay đổi; không ghi đè một giá trị để ép hai nguồn khớp.

### MAC permanent là dữ kiện khác

Khi driver/thiết bị hỗ trợ, có thể hỏi:

```bash
ethtool --show-permaddr enp1s0
```

Hoặc dạng ngắn tương đương:

```bash
ethtool -P enp1s0
```

Công cụ truy vấn permanent hardware address theo khả năng thiết bị/driver. Nếu cần quyền đọc cao hơn trong môi trường, dùng quyền được cấp; nếu không hỗ trợ, ghi “chưa có dữ kiện permanent”, không tự gán bằng 0. [Tài liệu ethtool](https://man7.org/linux/man-pages/man8/ethtool.8.html).

Trên máy ảo, “permanent” nhìn từ guest có thể là định danh vNIC mà hypervisor cung cấp, không phải một MAC vật lý được khắc trên NIC của host.

Địa chỉ toàn byte 0, kết quả không hỗ trợ hoặc giá trị không rõ nguồn không đủ để làm khóa chọn thiết bị duy nhất.

### Vì sao hai MAC có thể khác?

Một profile kết nối có thể đặt hoặc tạo MAC dùng cho phiên/kết nối. Interface phần mềm cũng có quy tắc địa chỉ riêng; bond có thể ảnh hưởng địa chỉ các thành phần theo cấu hình.

Với NetworkManager, thuộc tính chọn thiết bị theo permanent MAC khác thuộc tính cloned/assigned MAC dùng để thay địa chỉ hoạt động. [Thuộc tính Ethernet của NetworkManager](https://networkmanager.dev/docs/api/latest/settings-802-3-ethernet.html).

Ví dụ giả định:

| Dữ kiện | Giá trị |
|---|---|
| Interface hiện tại | `enp1s0` |
| MAC hiện tại | `02:00:00:00:00:11` |
| MAC permanent được báo hợp lệ | `52:54:00:12:34:56` |
| Profile hiện tại | Có chính sách đặt MAC khác |

Bảng này không tự là dấu hiệu lỗi. Nhưng nếu người quản trị lấy MAC hiện tại đưa vào một cơ chế matching permanent mà không đối chiếu, cấu hình có thể không chọn được thiết bị mong muốn.

### Chữ hoa/chữ thường và cách chép

Khi ghi hồ sơ, nên chuẩn hóa cách viết sáu cặp hex phân tách bằng dấu hai chấm. `52:54:00:AA:BB:CC` và `52:54:00:aa:bb:cc` biểu diễn cùng dãy byte, nhưng cần dùng cú pháp mà công cụ yêu cầu.

Không bỏ cặp byte 0 ở đầu, không trộn dấu gạch ngang/dấu chấm từ một bảng khác mà chưa đổi định dạng đúng, và không chép nhầm broadcast address.

Trong YAML minh họa, đặt MAC trong dấu nháy để giữ rõ nó là một chuỗi.

### MAC không phải chứng thực danh tính

MAC hỗ trợ đối chiếu trong thiết kế mạng. Nó có thể được đặt lại, clone hoặc cấu hình sai. Đúng MAC chưa chứng minh đúng cáp/VLAN, đúng quyền sở hữu thiết bị hoặc kết nối end-to-end.

Nếu hai interface đang báo cùng MAC, xem loại thiết bị và quan hệ bridge/bond trước khi gọi là xung đột. Nếu hai vNIC độc lập cùng định danh ngoài thiết kế, cần đối chiếu nền tảng tạo máy.

## 5. Bổ sung dữ kiện từ sysfs và udev

### Đọc từng thuộc tính có mục tiêu

Với interface thật, có thể xem:

```bash
cat /sys/class/net/enp1s0/ifindex
cat /sys/class/net/enp1s0/address
cat /sys/class/net/enp1s0/addr_assign_type
cat /sys/class/net/enp1s0/name_assign_type
readlink -f /sys/class/net/enp1s0
```

Các file `addr_assign_type` và `name_assign_type` mô tả loại gán địa chỉ/tên theo giao diện kernel. Khi dùng, đọc đúng tài liệu của phiên bản và không dùng một con số như bằng chứng duy nhất về toàn bộ lịch sử.

Nếu một file không có hoặc đọc lỗi, giữ thông báo và loại thiết bị đang xét. Không tự tạo file hoặc ghi một giá trị để “bật” dữ kiện nhận diện.

### Xem đường liên kết tới thiết bị bên dưới

Khi interface có liên kết thiết bị phù hợp:

```bash
readlink -f /sys/class/net/enp1s0/device
```

Đường dẫn có thể giúp liên hệ tới PCI/USB hoặc nền tảng tương ứng. Một số đối tượng phần mềm không có cùng kiểu liên kết ấy.

Không dùng duy nhất việc có/không có `device` để phân loại mọi loại interface. Kết hợp `ip -d link`, driver và hồ sơ nền tảng.

### Truy vấn cơ sở dữ liệu udev

```bash
udevadm info --query=property --path=/sys/class/net/enp1s0
```

Nhóm `udevadm info` truy vấn thông tin thiết bị. Nó khác với nhóm trigger/control/test có thể tạo sự kiện hoặc tham gia xử lý quy tắc. [Tài liệu udevadm](https://www.freedesktop.org/software/systemd/man/latest/udevadm.html).

Những trường có thể hữu ích nếu môi trường cung cấp:

| Thuộc tính | Cách dùng |
|---|---|
| `INTERFACE` | Đối chiếu tên trong dữ liệu thiết bị |
| `ID_PATH` | Bổ sung vị trí/topology |
| `ID_NET_DRIVER` hoặc thuộc tính driver liên quan được cung cấp | Đối chiếu driver với thiết bị |
| `ID_NET_NAME_ONBOARD` | Tên ứng viên theo onboard |
| `ID_NET_NAME_SLOT` | Tên ứng viên theo slot |
| `ID_NET_NAME_PATH` | Tên ứng viên theo đường dẫn |
| `ID_NET_NAME_MAC` | Tên ứng viên liên quan MAC nếu có |

Không yêu cầu mọi trường xuất hiện trên mọi máy. Driver có thể được nhìn qua nguồn khác như ethtool; tên thuộc tính và độ đầy đủ phụ thuộc dữ kiện/phiên bản.

Nếu cần đọc thuộc tính của chuỗi thiết bị cha, có thể dùng `udevadm info --attribute-walk` theo đúng interface, nhưng chỉ thu phần liên quan. Không cần xuất toàn bộ database udev của máy để nhận diện một NIC.

### Tên được tạo và chính sách chọn tên

Udev có thể tính nhiều candidate nhưng một chính sách link chọn tên thực tế. Cấu hình `.link` cũng có cơ chế matching và NamePolicy/Name theo tài liệu tương ứng. [Tài liệu systemd.link](https://www.freedesktop.org/software/systemd/man/latest/systemd.link.html).

Trong bài, chỉ ghi nhận nguồn quyết định tên. Không tạo thêm quy tắc udev/.link song song khi mục tiêu mới là nhận diện trước khi viết Netplan.

Nếu cùng thiết bị có tên khác kỳ vọng, xác định ai đang đặt tên trước: Netplan, policy link, image/nền tảng hay một cấu hình quản trị khác.

## 6. Đọc driver và liên hệ tới NIC/vNIC

Với Ethernet có hỗ trợ:

```bash
ethtool --driver enp1s0
```

Dữ liệu có thể có driver, phiên bản và bus-info. Đối chiếu các trường có thật với đường sysfs và hồ sơ phần cứng/hypervisor.

Hai NIC cùng driver không có nghĩa cùng vai trò. Ví dụ cả hai vNIC đều dùng virtio_net nhưng một kết nối mạng quản trị, một kết nối mạng storage.

### Máy ảo: lấy MAC từ đúng phía

Một bảng hypervisor có thể ghi:

| vNIC | MAC được nền tảng cấp | Mạng/port group |
|---|---|---|
| Adapter 1 | `52:54:00:12:34:56` | Management |
| Adapter 2 | `52:54:00:65:43:21` | Data |

Trong guest, hãy tìm interface có dữ kiện MAC tương ứng, rồi đối chiếu driver/path và mạng được cấp. Không mặc định Adapter 1 luôn là `eth0` hoặc interface đứng dòng thứ hai sau lo.

Nếu guest đang dùng MAC được override, cần phân biệt giá trị nền tảng, permanent báo trong guest và current. Đừng sửa MAC chỉ để làm bảng khớp trong khi chưa xác định chính sách.

### VNIC máy ảo và interface phần mềm của Linux

Một vNIC được hypervisor đưa vào guest có thể xuất hiện như thiết bị Ethernet với driver/bus phù hợp. Nó khác một bridge/bond/veth được tạo bên trong Linux.

Từ “ảo” ở hai bối cảnh không làm chúng có cùng quy tắc nhận diện hay cùng vai trò trong Netplan.

### MAC thay sau khi clone hoặc thay adapter

Khi clone, nền tảng có thể cấp MAC mới hoặc giữ theo một lựa chọn cụ thể. Một cấu hình match theo MAC cũ có thể không còn chọn vNIC.

Nếu thay adapter ở cùng slot, tên theo vị trí có thể giữ nhưng MAC mới. Nếu chuyển adapter sang slot khác, MAC có thể giữ còn tên đổi.

Đây là hai hướng biến đổi cần đưa vào tài liệu bảo trì: cái gì được kỳ vọng ổn định, cái gì cần cập nhật và ai sở hữu thay đổi.

## 7. Đặt interface vào đúng cấu trúc mạng

Một dòng trong `ip -br link` không luôn tương ứng với một cổng Ethernet độc lập. Trước khi chọn NIC cho Netplan, cần xác định interface đang là thiết bị đầu cuối, cổng thành viên hay lớp logic phía trên.

### Cổng vật lý có thể là thành viên của bridge hoặc bond

Xem chi tiết của đối tượng:

```bash
ip -d link show dev enp1s0
ip -d link show dev br-data
```

Một quan hệ minh họa:

```text
enp1s0 ── cổng thành viên ── br-data ── địa chỉ IP của host
```

Trong trường hợp này, `enp1s0` không có IP vẫn có thể đang chuyển lưu lượng quan trọng. Địa chỉ của host được gán lên `br-data` là cách bố trí bình thường của một bridge.

Với bond, có thể có nhiều cổng vật lý làm thành viên của một interface tổng hợp. VLAN lại biểu diễn một lớp gắn với link bên dưới. Vì vậy, các câu sau không đủ để kết luận:

- “Cổng không có IP chắc là cổng trống.”
- “Interface có IP chắc chắn là NIC vật lý.”
- “Interface có MAC giống cổng bên dưới là cùng một đối tượng.”
- “Mỗi dòng có MAC tương ứng với một adapter trong hypervisor.”

Đọc trường loại thiết bị và quan hệ `master`/link trong đầu ra chi tiết, rồi vẽ lại cấu trúc tối thiểu. Không tháo thành viên khỏi bridge/bond để thử nhận diện.

### MAC của interface phần mềm cần cách giải thích riêng

Bridge, bond, VLAN hoặc veth có thể có MAC được tạo, được gán hoặc có quan hệ với địa chỉ của lớp bên dưới. Sự trùng nhau trong cùng cấu trúc có thể là hệ quả của thiết kế, không tự động chứng minh lỗi cấu hình.

Bảng đối chiếu nên ghi rõ **loại đối tượng**:

| Đối tượng minh họa | Điều cần ghi | Kết luận chưa được phép rút ra |
|---|---|---|
| `enp1s0` | Ethernet, đường thiết bị, driver, các dạng MAC | Vai trò chỉ từ tên |
| `br-data` | Bridge, các cổng thành viên, địa chỉ host | Một adapter riêng trong hypervisor |
| `bond0` | Bond, các thành viên, chính sách đang có | Một cổng vật lý duy nhất |
| `vlan120` | VLAN ID và link bên dưới | MAC riêng là định danh phần cứng độc lập |
| `veth-lab` | Veth và quan hệ peer/namespace | NIC gắn trực tiếp với switch vật lý |

Đừng lấy MAC của bridge hoặc veth rồi đi tìm một cổng vật lý có “permanent MAC” giống hệt. Trước hết phải xác định hai dữ kiện có cùng loại đối tượng hay không.

### Wi-Fi: MAC của máy khách khác BSSID

Một máy trạm Ubuntu có Wi-Fi cần thêm sự phân biệt:

- Interface Wi-Fi của máy có định danh và chính sách địa chỉ của nó.
- MAC đang hoạt động có thể phụ thuộc chính sách riêng tư hoặc profile kết nối.
- BSSID là dữ kiện về điểm truy cập trong một kết nối Wi-Fi, không phải địa chỉ permanent của card Wi-Fi trên máy.

NetworkManager có các thuộc tính tách việc chọn thiết bị theo MAC khỏi việc gán MAC khi kết nối. Vì vậy, không chép BSSID hoặc một địa chỉ ngẫu nhiên đang quan sát vào hồ sơ NIC như thể đó là định danh bền vững. [Tài liệu thiết lập Wi-Fi của NetworkManager](https://networkmanager.dev/docs/api/latest/settings-802-11-wireless.html).

Bài thực hành Ethernet bên dưới không yêu cầu thay đổi bất kỳ chính sách Wi-Fi nào.

## 8. Xác nhận vai trò bằng bằng chứng ngoài tên và MAC

Tên và MAC giúp trả lời “đây là đối tượng nào”. Vai trò như Management, Data, Storage hoặc Backup cần thêm bằng chứng về nơi đối tượng kết nối.

### Theo dõi đường đến một đích quản trị đã biết

Nếu đã có địa chỉ của máy quản trị hoặc đầu kia phiên làm việc, có thể truy vấn quyết định định tuyến tới địa chỉ đó:

```bash
ip route get 192.0.2.20
```

`192.0.2.20` chỉ là địa chỉ minh họa. Hãy thay bằng địa chỉ đích thực sự được phép kiểm tra trong môi trường của bạn.

Một đầu ra giả định có:

```text
192.0.2.20 via 192.0.2.1 dev br-mgmt src 192.0.2.10
```

Điều này cho thấy lựa chọn route của host đối với đích cụ thể ở thời điểm quan sát. Nó không nói `br-mgmt` là cổng phần cứng nào. Cần lần tiếp từ bridge xuống cổng thành viên.

Nếu kết quả là một interface VPN/tunnel, quan hệ còn có thêm lớp. Cũng không suy ra rằng đường đến một đích luôn giống đường đến mọi đích khác, nhất là khi có nhiều bảng route hoặc chính sách.

Trong bài nhận diện, không thêm route, đổi metric hay ngắt phiên SSH để thử. Đích của phép đọc là biết cấu trúc đang dùng. [Tài liệu ip route](https://man7.org/linux/man-pages/man8/ip-route.8.html).

### Đối chiếu với hồ sơ nền tảng hoặc cáp

Nguồn xác nhận vai trò có thể gồm:

| Môi trường | Dữ kiện cần đối chiếu |
|---|---|
| Máy ảo | Đúng VM, đúng adapter, MAC được cấp, mạng/port group, trạng thái kết nối |
| Máy vật lý | Serial/tên host, slot/cổng, MAC trong hồ sơ, nhãn dây, cổng switch |
| Máy cloud | Đúng instance, attachment/NIC, mạng con và thông tin nền tảng cho phép xem |
| Lab cá nhân | Cấu hình adapter đã tạo, sơ đồ mạng và ghi chú lúc lắp đặt |

Phải đối chiếu đúng máy. Hai VM có tên hiển thị gần giống nhau hoặc hai máy cùng image không phải là cùng đối tượng.

Một kết luận có thể kiểm tra được nên viết theo chuỗi:

> Trong VM lab-a, Adapter 1 có MAC được nền tảng cấp là `52:54:00:12:34:56` và nối port group Management. Trong guest, `enp7s0` báo permanent MAC tương ứng, có driver và đường thiết bị phù hợp. Vì vậy bảng kiểm kê gán vai trò Management cho `enp7s0` tại thời điểm ghi nhận.

Câu này mạnh hơn “`enp7s0` trông giống cổng quản trị”, vì nó nêu nguồn, liên kết và phạm vi thời điểm.

### Nháy đèn nhận diện là thao tác có tác động lên thiết bị

Trên phần cứng hỗ trợ, `ethtool` có chức năng yêu cầu adapter nhận diện, thường thông qua đèn. Chỉ dùng khi phần cứng/quy trình cho phép và có người quan sát đúng máy:

```bash
sudo ethtool --identify enp1s0 5
```

Đây là bước tùy chọn, có tương tác với thiết bị; không thuộc phần bắt buộc chỉ đọc. Hành vi cụ thể phụ thuộc adapter/driver. Máy ảo thường không có một đèn cổng riêng để quan sát theo cách này.

Phân biệt rất rõ:

| Tùy chọn | Ý nghĩa |
|---|---|
| `-P`, chữ hoa | Hỏi permanent address |
| `-p`, chữ thường | Yêu cầu adapter nhận diện |
| `--show-permaddr` | Dạng dài dễ đọc khi truy vấn địa chỉ |
| `--identify` | Dạng dài dễ đọc khi yêu cầu nhận diện |

Không rút cáp, tắt link, chạy self-test hay khởi động lại thương lượng tốc độ để đoán cổng. Các thao tác đó không cần thiết cho bài học này. [Tài liệu ethtool](https://man7.org/linux/man-pages/man8/ethtool.8.html).

## 9. Chuyển kết quả nhận diện thành cách đọc Netplan

Sau khi biết thiết bị nào là đích, cần đọc đúng ba thành phần: **ID của định nghĩa**, **điều kiện match**, và **yêu cầu đổi tên**. Ba thành phần có mục đích khác nhau.

### Không có match: ID thường chính là tên interface

Ví dụ độc lập, chỉ để đọc cấu trúc:

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: true
```

Ở đây `enp1s0` được dùng trực tiếp làm tên thiết bị cần cấu hình. Nếu máy chỉ có `enp7s0`, không được mặc định cấu hình sẽ tự tìm “cổng tương đương”.

Trước khi tái sử dụng một file từ máy mẫu, phải kiểm tra tên thực trên máy đích.

### Có match: ID có thể là tên logic của cấu hình

Một ví dụ khác, không ghép với ví dụ trên:

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    management-nic:
      match:
        macaddress: "52:54:00:12:34:56"
      dhcp4: true
```

`management-nic` là ID mô tả mục đích cấu hình. Chỉ riêng ID này không yêu cầu Linux đổi tên interface thành `management-nic`.

Đối với Ethernet được hỗ trợ, tài liệu Netplan mô tả `match.macaddress` là phép chọn theo MAC permanent. Hãy dùng kết quả nhận diện đã xác minh và đối chiếu khả năng của Netplan/renderer trên máy. Không lấy MAC của veth, bridge, bond hoặc VLAN để áp dụng như phép chọn phần cứng. [Tham chiếu Netplan YAML](https://netplan.readthedocs.io/en/stable/netplan-yaml/).

Trong tình huống đã biết MAC của Adapter 1, ý định của ví dụ là gắn cấu hình DHCP với thiết bị tương ứng. Tên runtime vẫn có thể là `enp7s0`. Việc đạt mục tiêu nhận diện không bắt buộc phải đổi tên.

### set-name yêu cầu đổi tên rõ ràng

Ví dụ độc lập thứ ba:

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    management-nic:
      match:
        macaddress: "52:54:00:12:34:56"
      set-name: mgmt0
      dhcp4: true
```

`set-name: mgmt0` mới là yêu cầu đổi tên. Trước khi có một thay đổi thực tế như vậy, phải biết match chọn đúng một thiết bị, tên đích chưa bị chiếm và các cấu hình phụ thuộc tên đã được xem xét.

Ví dụ, hồ sơ firewall, monitoring, cấu hình bridge hoặc profile khác có thể tham chiếu tên cũ. Một tên mới dễ nhớ chỉ có ích khi các quan hệ đó vẫn đúng.

Đây là ví dụ giải thích, không phải chỉ dẫn sửa và áp dụng trên máy đang học. [Hướng dẫn Netplan chọn interface bằng MAC](https://netplan.readthedocs.io/en/stable/matching-interface-by-mac-address/).

### Nhiều điều kiện match có thể làm loại mất thiết bị đích

Ví dụ để phân tích, không sử dụng nguyên mẫu:

```yaml
match:
  name: enp1s0
  macaddress: "52:54:00:12:34:56"
```

Các điều kiện được chỉ định phải cùng thỏa mãn. Nếu MAC đúng thuộc thiết bị hiện mang tên `enp7s0`, điều kiện tên cũ có thể làm match không chọn nó.

Không thêm nhiều điều kiện chỉ vì “càng nhiều càng chắc”. Chọn thuộc tính dựa trên điều gì cần ổn định và bằng chứng nào đang có.

Một điều kiện theo driver hoặc mẫu tên rộng cũng có thể chọn nhiều thiết bị. Nó không phù hợp để đổi tất cả về cùng một tên đích. [Tham chiếu điều kiện match của Netplan](https://netplan.readthedocs.io/en/stable/netplan-yaml/).

### macaddress ở ngoài match có ý nghĩa khác

Hai dòng cùng tên khóa có thể xuất hiện ở hai vị trí:

```yaml
ethernets:
  example-nic:
    match:
      macaddress: "52:54:00:12:34:56"
    macaddress: "02:00:00:00:00:11"
```

Trong ví dụ phân tích này:

- Dòng bên trong `match` nói thiết bị nào cần được chọn.
- Dòng cùng cấp với `match` nói địa chỉ MAC cần cấu hình cho thiết bị được chọn.

Không thêm dòng thứ hai chỉ để “đối chiếu MAC”. Nó diễn đạt một thay đổi khác và có thể ảnh hưởng các hệ thống dựa vào địa chỉ đang hoạt động. [Tham chiếu thuộc tính macaddress của Netplan](https://netplan.readthedocs.io/en/stable/netplan-yaml/).

Tách hai câu hỏi trong bản thiết kế: “chọn NIC nào?” và “có chủ đích đổi địa chỉ hoạt động của NIC ấy không?”. Bài này chỉ cần giải quyết câu hỏi thứ nhất.

## 10. Đối chiếu cấu hình đang có mà không làm thay đổi hệ thống

Nhận diện là bước quan sát. Có thể đọc thêm lớp quản lý đang chạy để xem tên interface được dùng ở đâu, nhưng mỗi công cụ trả lời một câu hỏi khác nhau.

### netplan get là cấu hình khai báo đã hợp nhất

```bash
sudo netplan get
```

Lệnh này giúp đọc cấu hình Netplan đã hợp nhất từ các nguồn cấu hình mà Netplan xem xét. Nó không phải ảnh chụp chắc chắn của trạng thái kernel tại đúng thời điểm gọi lệnh, cũng không tự chứng minh một định nghĩa đã chọn đúng NIC. [Tài liệu netplan get](https://netplan.readthedocs.io/en/stable/netplan-get/).

Khi đối chiếu, ghi riêng:

| Câu hỏi | Nguồn phù hợp |
|---|---|
| Netplan đang khai báo gì? | `netplan get` và file nguồn được phép đọc |
| Kernel đang có interface nào? | `ip -br link`, `ip -d link show` |
| networkd đang quản lý ra sao? | `networkctl --no-pager status <iface>` |
| NetworkManager đang quản lý ra sao? | `nmcli device status`, `nmcli device show <iface>` |
| Profile nào đang hoạt động? | `nmcli connection show --active` |

Nếu hệ thống dùng NetworkManager, ID profile hoặc tên kết nối là nhãn do người dùng đặt. Nó có thể khác tên interface. Một profile tên `Management` không tự chứng minh interface được gắn vào port group Management. [Thuộc tính connection của NetworkManager](https://networkmanager.dev/docs/api/latest/settings-connection.html).

Các lệnh NetworkManager đọc trạng thái dưới đây lấy từ nhóm lệnh hiển thị thiết bị và kết nối. [Tài liệu nmcli](https://networkmanager.dev/docs/api/latest/nmcli.html):

```bash
nmcli device status
nmcli device show enp1s0
nmcli connection show --active
```

Với networkd, đọc trạng thái link theo góc nhìn của systemd-networkd. [Tài liệu networkctl](https://www.freedesktop.org/software/systemd/man/latest/networkctl.html):

```bash
networkctl --no-pager status enp1s0
```

Thay `enp1s0` bằng tên runtime đã kiểm tra. Nếu backend không tồn tại hoặc không quản lý interface đó, lỗi của lệnh cũng là dữ kiện cần ghi lại, không phải lý do để tự đổi renderer.

### generate không phải bằng chứng nhận diện

Lệnh sau chỉ được nêu để phân biệt chức năng, không nằm trong phần thực hành nhận diện:

```bash
sudo netplan generate
```

`netplan generate` tạo cấu hình cho backend từ khai báo Netplan. Nó không cần thiết cho việc đọc tên và MAC, và việc chạy thành công không chứng minh cấu hình đã match đúng thiết bị hay vai trò. [Tài liệu netplan generate](https://netplan.readthedocs.io/en/stable/netplan-generate/).

Bài này không chạy generate, apply, try hoặc reload trên hệ thống đang dùng. Lỗi cú pháp có thể ngăn một bước triển khai sau, nhưng “không có lỗi cú pháp” chưa phải kết luận rằng NIC đã được chọn đúng.

### Chuỗi bằng chứng nên được ghi thành từng lớp

Có thể dùng mô hình sau khi lập biên bản:

```text
runtime Linux
  -> sysfs/udev và driver
  -> backend đang quản lý
  -> khai báo Netplan và nguồn cấu hình
  -> inventory nền tảng hoặc hồ sơ cáp/switch
  -> vai trò dịch vụ đã được xác nhận
```

Mỗi mũi tên là một bước đối chiếu, không phải một giả định. Nếu thiếu mắt xích nào, ghi rõ “chưa xác nhận” thay vì điền theo tên dễ đoán.

## 11. Quy trình kiểm kê chỉ đọc

Quy trình dưới đây không đổi tên, MAC, route hay trạng thái link.

### Bước 1: Chốt phạm vi quan sát

Ghi thời điểm, hostname và môi trường:

```bash
date --iso-8601=seconds
hostname
ip netns list
```

`ip netns list` liệt kê các network namespace được đặt tên theo cơ chế quản lý của công cụ; kết quả rỗng không chứng minh hệ thống không có namespace khác. Nếu đang ở container hoặc namespace riêng, interface nhìn thấy có thể không phải toàn bộ của host.

Không gán dữ kiện trong namespace con cho cổng của host nếu chưa xác nhận biên quan sát. Chỉ kiểm kê trong môi trường mà bạn được phép truy cập. [Tài liệu ip netns](https://man7.org/linux/man-pages/man8/ip-netns.8.html).

### Bước 2: Lập danh sách đối tượng và loại thiết bị

```bash
ip -br link
ip -d link show
ip -br addr
```

Đánh dấu từng dòng là loopback, Ethernet/vNIC, bridge, bond, VLAN, veth, tunnel hay loại khác. Chỉ các đối tượng phù hợp mới được đưa vào danh sách ứng viên NIC phần cứng hoặc vNIC nền tảng.

### Bước 3: Thu thập các MAC có ý nghĩa

Với từng ứng viên Ethernet:

```bash
cat /sys/class/net/enp1s0/address
ethtool --show-permaddr enp1s0
cat /sys/class/net/enp1s0/addr_assign_type
```

Nếu truy vấn permanent không được hỗ trợ, ghi `unsupported` hoặc lỗi chính xác. Địa chỉ hiện tại vẫn hữu ích để nối các bảng ở thời điểm chụp, nhưng không thay thế cho bằng chứng permanent khi tài liệu Netplan yêu cầu loại dữ kiện đó.

Không biến địa chỉ all-zero, giá trị rỗng hoặc thông tin thiếu thành một MAC hợp lệ. Nếu hai ứng viên chỉ có dữ kiện không đủ phân biệt, kết quả là mơ hồ.

### Bước 4: Nối với đường thiết bị và driver

```bash
readlink -f /sys/class/net/enp1s0
readlink -f /sys/class/net/enp1s0/device
udevadm info --query=property --path=/sys/class/net/enp1s0
ethtool --driver enp1s0
```

Đối với vNIC, đường dẫn và bus-info có thể chỉ phản ánh thiết bị ảo; vẫn cần đối chiếu bảng VM hoặc cloud. Đối với NIC vật lý, slot/path và hồ sơ cáp có thể giúp phân biệt hai cổng cùng driver.

### Bước 5: Xác định lớp quản lý và vai trò

Đọc trạng thái backend, route tới một đích quản trị đã biết và quan hệ master/member. Sau đó đối chiếu tài liệu nền tảng hoặc người sở hữu mạng.

Không xem `UP`, `LOWER_UP`, có DHCP lease hoặc có default route là bằng chứng duy nhất cho vai trò. Một mạng dữ liệu cũng có thể cấp địa chỉ; một cổng quản trị có thể nằm dưới bridge và không mang IP trực tiếp.

### Bước 6: Ghi kết luận có điều kiện

Mỗi kết luận nên nêu:

- Đối tượng và tên runtime tại thời điểm đo.
- MAC hiện tại và permanent, nguồn của từng giá trị.
- Loại đối tượng và lớp bên dưới/trên.
- Bằng chứng vai trò.
- Thời điểm và phạm vi quan sát.
- Điều kiện có thể làm kết luận thay đổi, như thay vNIC, clone VM, đổi chính sách MAC hoặc đổi slot.

Định dạng này giúp người vận hành biết dữ liệu nào phải cập nhật khi phần cứng hoặc nền tảng thay đổi.

## 12. Những giới hạn cần nói rõ

### Tên hoặc MAC ổn định không phải cơ chế xác thực

Một MAC có thể bị thay đổi, sao chép hoặc cấp lại. Tên interface có thể được đặt lại bởi chính sách. Chúng phù hợp để chọn thiết bị trong phạm vi cấu hình, không phải bằng chứng mật mã rằng thiết bị đáng tin.

Không dùng phép match MAC thay cho kiểm soát truy cập hoặc xác thực. Bài này chỉ giải quyết nhận diện để quản trị cấu hình.

### Ping không chứng minh ánh xạ interface

Ping thành công tới gateway cho biết có đường liên lạc ở thời điểm đó. Nó không chứng minh interface nào bên dưới bridge đã mang frame, không chứng minh MAC đang dùng là permanent và không chứng minh vai trò đã được gán đúng.

Route và hồ sơ mạng có thể bổ sung bằng chứng, nhưng mỗi nguồn vẫn cần được diễn giải theo loại dữ liệu của nó. Không dùng một phép thử kết nối thành công để bỏ qua bước kiểm kê.

### Thứ tự hiển thị và số hiệu thấp không có ý nghĩa vai trò

`enp1s0`, `enp2s0` hoặc Adapter 1 không mặc định là Management. Số thứ tự phản ánh một cách đặt tên hoặc thứ tự nền tảng, không phải mức ưu tiên nghiệp vụ.

Nếu chưa có MAC/path hoặc hồ sơ mạng để phân biệt, kết luận đúng là “chưa đủ dữ kiện”.

### Khi permanent MAC không có sẵn

Một số driver, thiết bị ảo hoặc lớp phần mềm không cung cấp permanent MAC theo cách công cụ mong đợi. Khi đó:

1. Giữ lại MAC hiện tại, ifindex, path, driver và loại đối tượng.
2. Ghi rõ permanent là `unsupported` hoặc không xác định.
3. Tìm nguồn nền tảng/hồ sơ quản lý có thẩm quyền.
4. Nếu vẫn có nhiều ứng viên, dừng ở trạng thái mơ hồ.
5. Không tự bịa một giá trị để làm match.

Netplan có hành vi phụ thuộc renderer và phiên bản. Trước khi dùng thuộc tính match trong triển khai thật, đọc tài liệu cục bộ và kiểm tra đúng backend thay vì suy ra từ một máy khác.

## 13. Thực hành kiểm kê trên máy Ubuntu

### Mục tiêu và điều kiện

Tạo một bảng ánh xạ từ interface Linux tới NIC/vNIC và vai trò, đủ rõ để người khác kiểm tra lại. Không cần thay đổi mạng để hoàn thành bài.

Nếu chỉ có một NIC, vẫn thực hiện đầy đủ: một ứng viên không tự động có nghĩa mọi dữ kiện đã được xác minh.

Cần một máy Ubuntu hoặc VM lab được phép quan sát, quyền đọc thông tin mạng và hồ sơ VM hoặc cổng vật lý tương ứng. Không mở một phiên thay đổi Netplan đồng thời với phiên kiểm kê.

Nếu công cụ thiếu, ghi rõ thay vì cài gói ngay trong quy trình chỉ đọc. Có thể hoàn thành một phần bảng từ công cụ sẵn có và chỉ ra dữ kiện còn thiếu.

### Công việc cần làm

1. Ghi host, thời điểm và việc đang quan sát host, guest hay container.
2. Liệt kê interface, IP và cấu trúc link.
3. Chọn ít nhất một đối tượng Ethernet/vNIC cần nhận diện.
4. Lấy tên runtime, ifindex, current MAC, permanent MAC nếu hỗ trợ, path và driver.
5. Tìm quan hệ bridge/bond/VLAN nếu có.
6. Đối chiếu với một nguồn xác nhận vai trò.
7. Đọc cấu hình Netplan đã hợp nhất và backend liên quan nếu có quyền.
8. Nêu cách ID/match/set-name đang được dùng, nhưng không sửa file.
9. Kết luận đã nhận diện duy nhất hay vẫn mơ hồ.

Không cần chạy hàng loạt mọi lệnh với mọi interface. Dùng thông tin tổng quan để chọn đối tượng, rồi truy vấn có mục tiêu.

### Mẫu bảng thu thập

| Trường | Giá trị thực tế |
|---|---|
| Host/VM và phạm vi namespace | |
| Thời điểm | |
| Tên runtime chính | |
| Alternative name/alias nếu có | |
| Ifindex ở thời điểm ghi nhận | |
| Loại đối tượng | |
| MAC hiện tại và nguồn | |
| MAC permanent và nguồn, hoặc lý do không có | |
| Path/bus-info và driver | |
| Master/link bên dưới hoặc thành viên | |
| IP thuộc interface nào | |
| Backend/profile đang quản lý | |
| Nguồn inventory và vai trò xác nhận | |
| Netplan ID, match và set-name nếu có | |
| Điểm còn chưa xác minh | |
| Kết luận và điều kiện cần kiểm kê lại | |

Các ô chưa biết cần ghi rõ `chưa xác định`, `không áp dụng` hoặc thông báo lỗi phù hợp. Để trống hoàn toàn làm người đọc không biết bạn đã kiểm tra hay chưa.

### Tiêu chí hoàn thành

Bài thực hành đạt mục tiêu khi người khác có thể lần theo nguồn để hiểu vì sao bạn chọn một interface cụ thể. Báo cáo cần phân biệt dữ kiện quan sát trực tiếp, dữ kiện từ inventory và kết luận của người thực hiện.

Nếu hai NIC chưa phân biệt được, một báo cáo chỉ ra đúng sự mơ hồ vẫn là kết quả kỹ thuật có giá trị. Tự chọn một NIC để làm bảng trông đầy đủ là kết luận sai.

## 14. Bài tập tình huống

Các ca dưới đây độc lập. Không cộng dồn dữ kiện giữa các ca và không thực thi thay đổi từ các đoạn YAML.

### Ca A: Cổng quản trị không có số thấp nhất

Inventory của VM `lab-a`:

| Adapter | MAC do nền tảng cấp | Mạng |
|---|---|---|
| Adapter 1 | `52:54:00:12:34:56` | Management |
| Adapter 2 | `52:54:00:65:43:21` | Data |

Guest có dữ kiện đã xác minh:

| Interface | Current MAC | Permanent MAC |
|---|---|---|
| `enp1s0` | `52:54:00:65:43:21` | `52:54:00:65:43:21` |
| `enp7s0` | `52:54:00:12:34:56` | `52:54:00:12:34:56` |

Cả hai dùng cùng driver. Bạn đã xác nhận đúng VM và đúng hai vNIC.

**Yêu cầu:** Chọn interface tương ứng Management. Nêu bằng chứng và một giả định sai cần tránh.

### Ca B: MAC đang hoạt động đã được gán khác

Một Ethernet có:

```text
Tên runtime:       enp1s0
Current MAC:       02:00:00:00:00:11
Permanent MAC:     52:54:00:12:34:56
Inventory adapter: 52:54:00:12:34:56
```

Không có dữ kiện về lý do thay đổi current MAC.

**Yêu cầu:** Nêu hai loại địa chỉ cần ghi vào bảng. Trong phép chọn permanent MAC đã được tài liệu Netplan/renderer của môi trường xác nhận, giá trị nào là ứng viên? Có được tự khôi phục current MAC để làm hai giá trị giống nhau không?

### Ca C: ID có nghĩa nghiệp vụ

Đọc riêng đoạn cấu hình:

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    management-nic:
      match:
        macaddress: "52:54:00:12:34:56"
      dhcp4: true
```

Thiết bị được chọn hiện tên là `enp7s0`.

**Yêu cầu:** Có được kết luận tên runtime sẽ là `management-nic` không? Chỉ rõ thuộc tính diễn đạt chủ đích đổi tên thành `mgmt0` và những điều phải kiểm tra trước thay đổi đó.

### Ca D: MAC đúng nhưng điều kiện tên đã cũ

Đoạn match:

```yaml
match:
  name: enp1s0
  macaddress: "52:54:00:12:34:56"
```

Thiết bị đích hiện tên `enp7s0` và báo permanent MAC đúng như trên. Không có thiết bị tên `enp1s0`.

**Yêu cầu:** Giải thích vì sao không nên nói “MAC đúng thì điều kiện tên không quan trọng”. Chưa cần đề xuất sửa file đang chạy.

### Ca E: Thay NIC ở cùng vị trí

Hồ sơ cũ:

```text
Tên: enp1s0
Permanent MAC: 52:54:00:12:34:56
Vai trò: Management
```

Sau một lần thay vNIC tại cùng vị trí, Linux vẫn có tên `enp1s0` nhưng permanent MAC là `52:54:00:ab:cd:ef`. Hồ sơ nền tảng xác nhận adapter mới nối mạng Management.

**Yêu cầu:** Nêu điều gì có thể giữ nguyên và điều gì đã đổi. Một match chỉ chứa MAC cũ còn chứng minh chọn adapter mới không? Cần đối chiếu những hồ sơ nào trước thay đổi cấu hình tiếp theo?

### Ca F: IP nằm trên bridge

Dữ kiện:

```text
enp1s0: Ethernet, master br-mgmt, không có địa chỉ IP của host
br-mgmt: bridge, có địa chỉ 192.0.2.10/24
ip route get 192.0.2.20: ... dev br-mgmt src 192.0.2.10
```

**Yêu cầu:** Có đủ căn cứ gọi `enp1s0` là “cổng chưa sử dụng” không? Khi muốn tìm adapter của đường quản trị, cần theo dõi quan hệ nào?

### Ca G: Match chưa duy nhất

Hai vNIC của một VM được báo có cùng permanent MAC trong bảng thu thập. Hồ sơ nền tảng chưa được đối chiếu; bạn chưa biết có lỗi ghi chép, lỗi clone hay cấu hình trùng.

**Yêu cầu:** Có thể dùng một match theo MAC đó kèm `set-name: mgmt0` và coi kết quả chắc chắn không? Hành động phù hợp ở bước nhận diện là gì?

### Ca H: Tên đích đã có người dùng

NIC đích đã được xác định duy nhất. Một interface khác hiện đang mang tên `mgmt0`. Đề xuất mới muốn đặt NIC đích thành `mgmt0`.

**Yêu cầu:** Vì sao chứng minh MAC duy nhất vẫn chưa đủ để triển khai yêu cầu đổi tên? Nêu dữ kiện cần giải quyết trước, không dùng lệnh đổi tên thử.

### Ca I: Profile không phải tên thiết bị

NetworkManager cho thấy:

```text
Profile ID:      Management
Active device:   enp7s0
Current MAC:     02:00:00:00:00:11
Permanent MAC:   52:54:00:12:34:56
```

**Yêu cầu:** Phân biệt tên profile và tên runtime. Có thể dùng chỉ chữ Management làm bằng chứng về cổng switch hoặc port group không?

## 15. Tự đối chiếu lời giải

### Lời giải ca A

Interface tương ứng Management là `enp7s0`. Permanent MAC của nó khớp Adapter 1 trong đúng VM và mạng của adapter đã được xác nhận.

Tên có số thấp nhất không quyết định vai trò. Cùng driver cũng không phân biệt được Management và Data trong ca này.

### Lời giải ca B

Bảng cần ghi current MAC `02:00:00:00:00:11` và permanent MAC `52:54:00:12:34:56` ở hai cột, kèm nguồn.

Với phép chọn permanent MAC đã được xác nhận trong môi trường, ứng viên là `52:54:00:12:34:56`. Không tự thay current MAC: sự khác biệt có thể có chủ đích và đề bài chưa cho chính sách của hệ thống.

### Lời giải ca C

Không. `management-nic` là ID cấu hình; không có `set-name` trong ví dụ. Để diễn đạt yêu cầu đổi tên thành `mgmt0`, thuộc tính tương ứng là:

```yaml
set-name: mgmt0
```

Dòng này phải nằm đúng cấp trong định nghĩa thiết bị, không nằm trong `match`. Trước thay đổi thực tế cần xác nhận match duy nhất, tên đích khả dụng, hỗ trợ của môi trường và các tham chiếu tới tên cũ.

### Lời giải ca D

Các điều kiện match được chỉ định phải cùng đúng. MAC phù hợp không làm điều kiện `name: enp1s0` biến mất. Thiết bị hiện là `enp7s0` nên bộ điều kiện như đề bài không thỏa.

Kết luận nhận diện và hành vi của bộ điều kiện cần được ghi riêng: ta có thể biết đúng NIC nhưng cấu hình vẫn không chọn nó.

### Lời giải ca E

Tên theo vị trí có thể giữ trong khi định danh adapter thay đổi. Match MAC cũ không có cơ sở để chọn permanent MAC mới.

Cần đối chiếu biên bản thay adapter, inventory mới, vai trò mạng và các khai báo đang tham chiếu MAC/tên cũ. Việc cập nhật cấu hình được chuẩn bị sau bước nhận diện, không phải lý do để bỏ qua sự khác biệt.

### Lời giải ca F

Không có căn cứ gọi cổng chưa sử dụng. `enp1s0` đang là thành viên `br-mgmt`; IP và route ở bridge không loại bỏ vai trò của cổng bên dưới.

Cần lần từ route qua bridge tới cổng thành viên và đối chiếu cổng đó với NIC/vNIC nền tảng. Không gán MAC phần mềm của bridge làm permanent MAC của adapter chỉ vì hai giá trị trông giống nhau.

### Lời giải ca G

Không thể coi match đã duy nhất. Cần kiểm tra lại nguồn, đúng VM, từng adapter, dữ kiện permanent và khả năng trùng địa chỉ. Có thể dùng path/slot và hồ sơ nền tảng để phân biệt trong quá trình điều tra.

Không cố đổi nhiều interface về cùng một tên hoặc chọn ứng viên theo thứ tự xuất hiện. Trạng thái báo cáo là mơ hồ cho tới khi có đủ bằng chứng.

### Lời giải ca H

Một match duy nhất không giải quyết việc tên đích đã thuộc đối tượng khác trong cùng network namespace.

Cần xác định đối tượng đang mang `mgmt0`, các phụ thuộc của nó và chủ đích đặt tên toàn hệ thống. Giải quyết xung đột trong kế hoạch thay đổi trước khi triển khai, không thử đổi tên qua phiên quản trị để xem điều gì xảy ra.

### Lời giải ca I

`Management` là tên profile; `enp7s0` là tên runtime. Hai dạng MAC cũng phải tiếp tục được ghi riêng.

Chỉ chữ Management không chứng minh kết nối nền tảng. Cần inventory, port group hoặc hồ sơ cổng/cáp tương ứng. Profile là một nguồn đối chiếu cấu hình, không thay thế nguồn xác nhận đường kết nối.

## 16. Mẫu kết luận sau kiểm kê

Có thể điền mẫu sau bằng dữ kiện thực tế, không cần sao chép cả đầu ra lệnh nếu đã lưu nguồn theo quy trình của nhóm:

```text
Host/VM:
Phạm vi quan sát:
Thời điểm:

Tên runtime / loại đối tượng:
Ifindex tại thời điểm đo:
Current MAC / nguồn:
Permanent MAC / nguồn hoặc lý do không xác định:
Path/bus-info / driver:
Master, thành viên hoặc link bên dưới:

Nguồn inventory:
Vai trò được xác nhận:
Căn cứ nối inventory với interface:

Backend/profile liên quan:
Netplan ID:
Điều kiện match:
Có yêu cầu set-name hay không:

Kết luận: nhận diện duy nhất / còn mơ hồ
Dữ kiện còn thiếu:
Sự kiện cần kiểm kê lại:
```

Một kết luận ngắn nhưng có nguồn đầy đủ hữu ích hơn danh sách MAC không giải thích được chúng thuộc lớp nào. Trước khi viết hoặc thay đổi Netplan, người vận hành cần biết chính xác đối tượng, vai trò và giới hạn của phép đối chiếu đang sử dụng.
