# Phân biệt cấu hình tĩnh với cấu hình do hệ thống quản lý mạng tạo

Khi thấy máy có địa chỉ `10.30.5.24/24`, gateway `10.30.5.1` và DNS `10.30.0.53`, ta **chưa biết** ai đã tạo cấu hình đó. Kỹ thuật viên có thể nhập thủ công; DHCP có thể cấp thông số; NetworkManager hoặc systemd-networkd có thể áp dụng một profile; cloud-init có thể sinh profile vào lúc khởi tạo máy; một công cụ quản lý tập trung có thể ghi lại profile sau mỗi lần khởi động. Nếu chỉ nhìn `ip addr` rồi kết luận “IP này được đặt tĩnh”, việc sửa lỗi rất dễ sai nguồn và bị một tác nhân khác ghi đè.

Bài này thuộc chương **Cấu hình IP** của `NETWORK_TROUBLESHOOTING`. Ta học cách xác định **nguồn gốc địa chỉ, người quản lý cấu hình, cấu hình đang có hiệu lực và hành vi khi tái kết nối/khởi động**. Đây là một phần của quy trình chẩn đoán từ triệu chứng đến phạm vi ảnh hưởng, DNS, IP, routing, TCP, TLS, HTTP; mục tiêu là đối chiếu dữ liệu thực thay vì đổi địa chỉ, gateway hoặc DNS theo phỏng đoán.

Sau bài học, bạn có thể:

- Phân biệt IP cấu hình thủ công, DHCP/DHCP reservation, IPv6 SLAAC, DHCPv6 và địa chỉ link-local.
- Tách **cách nhận địa chỉ** khỏi **công cụ quản lý** và **nguồn sinh ra cấu hình**.
- Kiểm tra cấu hình hiệu lực và cấu hình có khả năng tồn tại sau reboot trên Linux, Windows, macOS.
- Tìm đúng profile, lease, route, DNS và tác nhân ghi đè mà không cần sửa cấu hình để “thử vận may”.
- Viết kết luận có bằng chứng, thiết kế phép thử phân biệt và xác minh sau khi thay đổi được phê duyệt.

> Mọi địa chỉ, hostname, tên giao diện và log bên dưới đều là ví dụ. Dải `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` dùng cho tài liệu; mạng `10.30.0.0/16` chỉ là mạng riêng giả định. Chỉ đọc dữ liệu và thử lưu lượng trong phạm vi bạn được phép vận hành.

## 1. Ba câu hỏi độc lập: địa chỉ được cấp thế nào, ai áp dụng, ai sở hữu?

### 1.1. Trục A — Phương thức cấp thông số mạng

**Cấu hình tĩnh theo nghĩa phương thức cấp địa chỉ**: địa chỉ/prefix (và có thể gateway, DNS) được khai báo rõ trong cấu hình của hệ thống. Đây có thể là thao tác của con người **hoặc tự động hóa**.

**Cấu hình động theo giao thức**: thiết bị nhận một hoặc nhiều thông số qua DHCPv4, DHCPv6 hoặc IPv6 Router Advertisement/SLAAC. Từng loại có phạm vi khác nhau. DHCP reservation có thể khiến một máy luôn nhận cùng IPv4 nhưng máy vẫn dùng **DHCP**, không phải địa chỉ gán thủ công trên máy.

**Tự động cục bộ**: máy có thể tự tạo IPv6 link-local `fe80::/10`; hệ thống có thể dùng IPv4 link-local `169.254.0.0/16` khi không có địa chỉ IPv4 thông thường. Các địa chỉ này không tự chứng minh đã nhận lease hợp lệ hoặc có đường tới Internet.

### 1.2. Trục B — Thành phần thực thi cấu hình

Cùng một phương thức `static` hoặc `DHCP` có thể được quản lý bởi:

- **Linux:** NetworkManager, systemd-networkd, cấu hình ifupdown/ifcfg tùy hệ, công cụ container/network namespace.
- **Windows:** TCP/IP stack cùng cấu hình adapter, PowerShell/netsh/GUI và tác nhân quản lý của tổ chức.
- **macOS:** network service của hệ điều hành, cấu hình hệ thống/MDM/VPN hoặc công cụ quản trị.
- **Môi trường ảo/cloud:** cloud-init, image provisioning, metadata network config, script khởi động, hypervisor hoặc bộ điều khiển mạng.
- **Tự động hóa:** công cụ quản lý cấu hình hoặc policy có thể tạo hay tái áp đặt các profile của các công cụ trên.

Điều quan trọng là tìm **manager của đúng giao diện**, không phải chỉ xem máy có cài NetworkManager hay không. Một host có thể chạy NetworkManager cho Wi-Fi, systemd-networkd cho NIC khác và CNI cho interface của container.

### 1.3. Trục C — Nguồn sự thật và vòng đời

Phải phân biệt ít nhất bốn lớp:

1. **Thiết kế mong muốn:** địa chỉ, prefix, gateway, resolver và chính sách đã được phê duyệt trong quản lý mạng/IPAM, cấu hình cloud hoặc hệ thống triển khai.
2. **Cấu hình khai báo:** profile, file hoặc chính sách mà công cụ quản lý đọc, có thể do người hoặc phần mềm sinh.
3. **Trạng thái hiệu lực:** IP, route, DNS, policy routing và socket mà kernel/OS **đang dùng**.
4. **Trạng thái cấp phát/sự kiện:** DHCP lease, RA, log áp cấu hình, sự kiện thay đổi, provisioning/MDM history.

Một địa chỉ tồn tại trong kernel chưa nói nó đến từ file nào, có còn hiệu lực ngày mai không hoặc có đúng với thiết kế không.

| Trường hợp | Phương thức nhận IP | Thành phần áp dụng | Nguồn tạo/duy trì cấu hình |
|---|---|---|---|
| Kỹ thuật viên nhập `192.0.2.20/24` trong profile NetworkManager | Static/manual | NetworkManager | Profile do kỹ thuật viên tạo |
| NetworkManager đặt `ipv4.method auto` và nhận `192.0.2.20` | DHCPv4 | NetworkManager + DHCP client tích hợp | Profile chọn DHCP; server cấp lease |
| DHCP server giữ reservation cho MAC/ID của laptop | DHCPv4, thường trả cùng địa chỉ | Client DHCP/OS | Reservation trên DHCP server |
| cloud-init sinh file khai báo địa chỉ cố định | Static về cách gán địa chỉ | networkd/NetworkManager hoặc renderer khác | Metadata/cloud-init; file trên máy có thể được sinh lại |
| Máy IPv6 nhận prefix từ RA và tự tạo global address | SLAAC | IPv6 stack/manager | Router Advertisement; policy của OS |
| Kỹ thuật viên chạy lệnh thêm địa chỉ vào kernel tạm thời | Static tức thời trong runtime | Công cụ lệnh và kernel | Lệnh tạm; có thể biến mất khi interface/manager khởi tạo lại |

**Kết luận học thuật:** “IP tĩnh hay động?” và “địa chỉ do hệ thống quản lý mạng tạo hay do người nhập?” là **hai câu hỏi khác nhau**. Một máy hoàn toàn có thể dùng **địa chỉ tĩnh do hệ thống quản lý tự tạo**, hoặc dùng **DHCP do người bật thủ công**.

## 2. Những thứ phải quan sát trước khi kết luận

Một giao diện cần được mô tả bằng **tập thông số**, không chỉ địa chỉ IP:

| Hạng mục | Câu hỏi kiểm tra | Tác động khi sai |
|---|---|---|
| Interface/namespace | Đây có đúng NIC, VLAN, Wi-Fi, VPN, container namespace đang dùng? | Đọc nhầm cấu hình của giao diện khác |
| IP, prefix | Địa chỉ nào, IPv4/IPv6, prefix dài bao nhiêu? Có nhiều địa chỉ? | Khác mạng, trùng IP, chọn sai source address |
| Default gateway | Có route mặc định nào và qua interface nào? Metric/policy nào chọn nó? | Không tới được mạng khác dù LAN cùng subnet vẫn hoạt động |
| Routes cụ thể | Có route ưu tiên hơn default cho mạng dịch vụ/VPN? | Lỗi chỉ một subnet hoặc luồng đi sai tunnel |
| DNS resolver | Danh sách resolver hiệu lực đến từ đâu, split DNS áp thế nào? | IP connect được nhưng tên miền lỗi hoặc trả IP sai |
| Lease/RA | Có DHCP lease còn hiệu lực, server ID, RA prefix/router và lifetime không? | IP thay khi renew, route/DNS thay sau reconnect |
| Profile/manager | Công cụ nào quản lý giao diện và profile nào đang active? | Chỉnh file không phải nguồn điều khiển thực tế |
| Provisioning/policy | Có cloud-init, MDM, NetworkManager dispatcher, cấu hình tập trung ghi đè? | Đổi xong lại mất sau reboot hoặc policy sync |

**Đừng suy ra nguồn gốc chỉ từ trạng thái runtime.** Ví dụ Linux `ip addr` có thể hiển thị cờ `dynamic` và thời gian lease, nhưng ý nghĩa các cờ/lifetime phụ thuộc cách kernel và chương trình quản lý đặt địa chỉ. `valid_lft forever` cũng không tự chứng minh con người đã cấu hình tĩnh. Muốn chốt, phải xem manager, profile và lease/RA/log có liên quan.

## 3. IPv4: static, DHCP, reservation và fallback

### 3.1. Static IPv4

Một cấu hình địa chỉ thủ công có thể chứa:

```text
Address:  192.0.2.20
Prefix:   /24  (= subnet mask 255.255.255.0)
Gateway:  192.0.2.1
DNS:      192.0.2.53
```

Ý nghĩa: địa chỉ/prefix xác định mạng trực tiếp; gateway dùng để đến mạng không khớp route cụ thể khác; DNS phục vụ phân giải tên. **Không phải mọi địa chỉ tĩnh đều cần default gateway hoặc DNS**: interface storage/management cô lập có thể chỉ dùng route trực tiếp. Không tự thêm gateway mới vì thấy một interface không có gateway.

Với `192.0.2.20/24`, mạng trực tiếp là `192.0.2.0/24`. Muốn đến `203.0.113.10`, hệ thống cần route phù hợp, thường qua gateway. Nhưng nếu có route riêng hoặc VPN, default gateway chưa chắc được sử dụng.

### 3.2. DHCPv4

DHCPv4 có thể cấp address, subnet mask, default gateway (Option 3), DNS (Option 6), lease duration và nhiều tùy chọn khác. Các bước trao đổi thường được tóm tắt:

```text
Client                 DHCP server / relay
  |---- DISCOVER ------------>|
  |<------------ OFFER -------|
  |---- REQUEST ------------->|
  |<------------ ACK ---------|
  |         lease hiện hành   |
  |---- REQUEST (renew) ----->|  (tùy đường truyền và trạng thái)
  |<------------ ACK ---------|
```

Đây là sơ đồ điển hình, **không phải mọi lượt DHCP đều có đủ bốn bước**. Gia hạn lease hoặc reboot có thể đi theo các trạng thái và luồng khác, DHCP relay có thể nằm giữa client với server. Chỉ riêng việc OS “có DHCP Enabled” chưa chứng minh đã nhận ACK trong thời điểm sự cố.

**DHCP reservation:** server có chính sách cấp cùng một địa chỉ cho client dựa trên thông tin nhận dạng. Client vẫn sử dụng DHCP, thường có lease và quá trình renew. Nếu server đổi reservation hoặc thông tin nhận dạng client thay đổi, địa chỉ nhận được có thể khác.

### 3.3. DHCP không cấp được và địa chỉ link-local

Khi không nhận được cấu hình IPv4 phù hợp, một số OS có thể tự gán `169.254.x.x/16` (APIPA/IPv4 link-local). Giá trị đó cho biết máy có địa chỉ dùng cho giao tiếp local-link, **không có nghĩa** đã có route đến dịch vụ công cộng. Phải kiểm tra DHCP exchange, VLAN, relay, firewall, mạng Wi-Fi và lease; không chỉ “đặt một IP tĩnh” để che lỗi DHCP vì có thể tạo địa chỉ trùng hoặc sai mạng.

Ví dụ cần phân biệt:

- **Máy A:** `192.0.2.20/24` do profile thủ công, không có lease.
- **Máy B:** `192.0.2.20/24` do DHCP có reservation, lease 12 giờ.
- **Máy C:** `169.254.24.30/16` sau khi DHCP thất bại.

Cả ba đều có IP ở bảng runtime. **Chỉ nhìn giá trị địa chỉ không đủ** để hiểu nguồn và khả năng truy cập.

## 4. IPv6: SLAAC, Router Advertisement, DHCPv6 và địa chỉ thủ công

IPv6 có nhiều nguồn cấu hình đồng thời. Một interface thường có IPv6 link-local `fe80::/10`; ngoài ra có thể có địa chỉ global/ULA, địa chỉ temporary/privacy và các địa chỉ do quản trị viên hoặc DHCPv6 cấp.

### 4.1. RA và SLAAC

Router gửi **Router Advertisement (RA)** chứa một số thông tin như prefix/on-link, Router Lifetime, các flag. Khi prefix cho phép autonomous address configuration, client có thể dùng **SLAAC** để tạo địa chỉ từ prefix và định danh interface theo chính sách OS.

RA cũng thường là nguồn thông tin **default router**. Trong kiến trúc IPv6 thông thường, DHCPv6 **không cung cấp default gateway** theo cách Option 3 của DHCPv4; default router chủ yếu được học từ RA hoặc cấu hình tĩnh. Có thể bật DHCPv6 và SLAAC đồng thời tùy chính sách M/O flags, client và mạng.

### 4.2. DHCPv6

DHCPv6 có thể cấp địa chỉ hoặc thông tin cấu hình như DNS tùy chế độ và khả năng của client. Không phải mọi hệ điều hành/client đều triển khai DHCPv6 stateful giống nhau. Trên cùng interface, một địa chỉ có thể do SLAAC, một địa chỉ do DHCPv6, còn DNS có thể lấy từ RA RDNSS, DHCPv6 hoặc cấu hình cục bộ.

### 4.3. IPv6 static không đồng nghĩa bỏ RA

Một địa chỉ IPv6 gán thủ công như `2001:db8:10::20/64` có thể đi kèm default route nhận từ RA, và DNS từ DHCPv6/RA. Vì thế khi điều tra, phải ghi **nguồn từng thành phần** (address, route, DNS), không gộp toàn interface thành “static” hoặc “auto”.

Các dấu hiệu hữu ích:

- Có `fe80::...` nhưng không có global/ULA address: xác minh thiết kế và RA/DHCPv6; không khẳng định IPv6 Internet phải hoạt động.
- Có nhiều global IPv6, một số có lifetime hữu hạn: có thể là SLAAC, DHCPv6 hoặc privacy extensions; đối chiếu log/manager.
- IPv4 truy cập được, IPv6 timeout: kiểm tra lựa chọn địa chỉ, IPv6 route/RA, firewall và DNS AAAA trước khi thay IPv4.

## 5. Chuỗi tạo cấu hình trên Linux

### 5.1. Phân biệt declarative profile và cấu hình hiệu lực

Một đường cấu hình phổ biến:

```text
Thiết kế / IPAM / Cloud metadata / Automation
                         |
                 File hoặc profile nguồn
                         |
             cloud-init / netplan (nếu có)
                         |
         renderer: NetworkManager / systemd-networkd
                         |
          DHCP client / RA / địa chỉ thủ công
                         |
              Kernel IP, routing table
                         |
            DNS resolver / ứng dụng / VPN
```

Không phải Linux nào cũng dùng toàn bộ các tầng trên; sơ đồ là các khả năng. `netplan` thường là lớp khai báo và sinh cấu hình cho renderer, không có nghĩa netplan luôn trực tiếp giữ lease. `cloud-init` có thể tạo file lúc khởi tạo máy; một công cụ quản lý cấu hình có thể ghi lại file đó về sau.

**Ba mức phải kiểm tra độc lập:**

1. Kernel có IP/route hiện hành nào?
2. Service nào quản lý interface, profile nào đang active và profile khai báo điều gì?
3. File/profile xuất phát từ ai và có khả năng bị sinh lại khi boot, renew hoặc triển khai không?

### 5.2. Thu trạng thái runtime trước, không sửa gì

Thay `enp1s0` bằng interface thật:

```bash
# Tổng quan địa chỉ và interface
ip -br link
ip -br addr

# Chi tiết IPv4 và IPv6, bao gồm scope/lifetime khi kernel công bố
ip -4 addr show dev enp1s0
ip -6 addr show dev enp1s0

# Route và chính sách chọn đường
ip -4 route show
ip -6 route show
ip rule show
ip -4 route get 203.0.113.10

# DNS hiện hành nếu máy dùng systemd-resolved
resolvectl status
```

Ví dụ đầu ra giả định của `ip -4 addr show`:

```text
2: enp1s0: <BROADCAST,MULTICAST,UP,LOWER_UP> ...
    inet 10.30.5.24/24 brd 10.30.5.255 scope global dynamic enp1s0
       valid_lft 42317sec preferred_lft 42317sec
```

Thông tin này **gợi ý** địa chỉ có lifetime và được cập nhật tự động. Để khẳng định là lease DHCP, phải có thêm trạng thái của manager và bằng chứng cấp phát. Một địa chỉ cấp thủ công cũng có thể được công cụ đặt lifetime theo cách riêng; ngược lại địa chỉ có `valid_lft forever` không chứng minh không có tác nhân tự động hóa.

### 5.3. NetworkManager: interface, active profile và phương thức

Nếu NetworkManager quản lý giao diện:

```bash
# Danh sách thiết bị và active connections
nmcli device status
nmcli connection show --active

# Trạng thái hiện hành của một thiết bị
nmcli -f GENERAL,IP4,IP6 device show enp1s0

# Tên profile đang gắn với thiết bị (nếu được NetworkManager quản lý)
nmcli -g GENERAL.CONNECTION device show enp1s0
```

Khi đã xác định tên connection, ví dụ `Office-LAN`, đọc **profile khai báo**:

```bash
nmcli -f ipv4.method,ipv4.addresses,ipv4.gateway,ipv4.dns,ipv4.ignore-auto-dns \
  connection show "Office-LAN"

nmcli -f ipv6.method,ipv6.addresses,ipv6.gateway,ipv6.dns,ipv6.ignore-auto-dns \
  connection show "Office-LAN"
```

Cách đọc phổ biến:

| Trường profile | Giá trị | Diễn giải |
|---|---|---|
| `ipv4.method` | `manual` | Profile khai báo địa chỉ IPv4 thủ công |
| `ipv4.method` | `auto` | Profile cho phép lấy IPv4 bằng DHCP |
| `ipv4.addresses` | Có địa chỉ cụ thể | Có địa chỉ bổ sung/khai báo; đối chiếu method và runtime |
| `ipv4.ignore-auto-dns` | `yes` | Có thể nhận địa chỉ DHCP nhưng bỏ DNS tự cấp để dùng nguồn khác |
| `ipv6.method` | `auto` | Cho phép IPv6 tự cấu hình theo cơ chế thích hợp, thường qua RA và có thể DHCPv6 |
| `ipv6.method` | `manual` | Profile khai báo địa chỉ IPv6 thủ công |

**Điểm bẫy:** `ipv4.method auto` không đồng nghĩa DNS chắc chắn do DHCP điều khiển; `ignore-auto-dns`, DNS tĩnh trong profile, VPN/split DNS hoặc DNS service khác có thể quyết định resolver thực. Ngược lại `ipv4.method manual` không chứng minh profile do người ngồi máy tự nhập; có thể do cloud-init hoặc automation tạo.

Một thiết bị ở trạng thái `unmanaged` trong `nmcli device status` thường không do NetworkManager quản lý; phải tìm công cụ chủ sở hữu khác. Chỉ thấy service NetworkManager đang chạy **không đủ** để khẳng định nó quản lý tất cả NIC.

### 5.4. systemd-networkd: xem link, file đã match và lease

Nếu interface do systemd-networkd quản lý:

```bash
# Liệt kê link, xem trạng thái và thông tin Network File của interface
networkctl list
networkctl status enp1s0

# Trạng thái networkd, log liên quan thời điểm sự cố
systemctl is-active systemd-networkd
journalctl -u systemd-networkd \
  --since '2026-12-08 09:00:00' \
  --until '2026-12-08 09:30:00' --no-pager
```

Các thời điểm chỉ là ví dụ. Trong các file `.network`, các khái niệm thường gặp:

```ini
# Ví dụ minh họa cấu hình tĩnh; không phải file cần áp dụng trong bài
[Match]
Name=enp1s0

[Network]
Address=192.0.2.20/24
Gateway=192.0.2.1
DNS=192.0.2.53
```

So với profile dùng DHCP:

```ini
[Match]
Name=enp1s0

[Network]
DHCP=ipv4
```

Các file quản lý thực có thể nằm tại `/etc/systemd/network/`, `/run/systemd/network/` hoặc thư mục khác theo mức ưu tiên của systemd. Đừng mặc định file bạn vừa đọc là file **được match hoặc có ưu tiên hiệu lực**. Ưu tiên trường `Network File` trong `networkctl status` khi phiên bản hỗ trợ, đối chiếu log của networkd và trạng thái kernel.

### 5.5. netplan, cloud-init và cấu hình sinh tự động

Trên các hệ Linux dùng netplan, có thể quan sát cấu hình khai báo:

```bash
# Chỉ đọc: cấu hình đã được netplan tổng hợp nếu công cụ hỗ trợ
netplan get

# Xác định file netplan và nguồn sinh trước khi sửa
# Thư mục thường gặp: /etc/netplan/
```

Ví dụ YAML địa chỉ tĩnh:

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: false
      addresses:
        - 192.0.2.20/24
      routes:
        - to: default
          via: 192.0.2.1
      nameservers:
        addresses:
          - 192.0.2.53
```

Ví dụ khai báo DHCP:

```yaml
network:
  version: 2
  renderer: NetworkManager
  ethernets:
    enp1s0:
      dhcp4: true
```

Hai đoạn chỉ là ví dụ về **nội dung tĩnh trong file** và phương thức cấp địa chỉ. Trong trường hợp đầu, IP được khai báo manual nhưng file có thể do **cloud-init** hoặc pipeline IaC tạo. Trong trường hợp sau, file có thể do người tạo nhưng máy **nhận IP bằng DHCP**.

Một file có cảnh báo “generated by cloud-init” hoặc timestamp trùng lúc provisioning là dấu hiệu về **nguồn file**; cần xác nhận bằng cấu hình của máy ảo/cloud và lịch sử triển khai nếu có. Đừng sửa trực tiếp file được sinh từ nguồn khác để khắc phục lâu dài: lần boot hoặc lần triển khai kế tiếp có thể ghi đè. Mặt khác, **không** tự kết luận mọi file dưới `/etc/netplan/` đều do cloud-init quản lý.

### 5.6. Bảng phân biệt bốn lớp trên Linux

| Quan sát | Cho biết điều gì | Không cho biết điều gì |
|---|---|---|
| `ip addr` | IP, prefix, scope, flags/lifetime ở kernel | File/profile nào là nguồn sự thật |
| `ip route`, `ip rule` | Route và rule có trong kernel | Route đó do DHCP, RA, VPN hay người tạo nếu không có thêm dấu vết |
| `nmcli device show` | Runtime NetworkManager thấy trên device | Toàn bộ nguyên nhân thay đổi hoặc nguồn automation |
| `nmcli connection show` | Profile đã lưu/được manager nắm giữ | Profile ấy chắc chắn không bị provisioning ghi lại |
| `networkctl status` | Link/network file/địa chỉ theo networkd | Công cụ khác có cùng lúc tác động hay không |
| `netplan get` | Cấu hình netplan khai báo | Toàn bộ trạng thái runtime nếu renderer chưa áp hoặc bị ghi đè |
| DHCP lease/log | Bằng chứng có thể đối chiếu về cấp phát, renew | Mọi DNS/route cuối cùng mà resolver/OS sử dụng |
| Cloud/automation metadata | Nguồn mong muốn, tác nhân tạo profile | Kết nối hiện tại chắc chắn đã áp đúng cấu hình |

## 6. Windows: phân biệt manual và DHCP bằng nhiều nguồn

Windows cung cấp dữ liệu cấu hình IP qua PowerShell và các công cụ tích hợp. Dùng đúng adapter đang lỗi; adapter vật lý, Hyper-V virtual adapter và VPN có thể có tên gần giống nhau.

### 6.1. Thu trạng thái runtime và dấu vết DHCP

Trong PowerShell:

```powershell
# Tên adapter, IP, gateway và DNS đang hiệu lực
Get-NetIPConfiguration

# IPv4 address với thông tin nguồn (nếu OS công bố)
Get-NetIPAddress -AddressFamily IPv4 |
  Select-Object InterfaceAlias,IPAddress,PrefixLength,PrefixOrigin,SuffixOrigin,AddressState

# Cờ DHCP trên từng IP interface
Get-NetIPInterface -AddressFamily IPv4 |
  Select-Object InterfaceAlias,InterfaceIndex,Dhcp,ConnectionState

# DNS server theo adapter và route IPv4
Get-DnsClientServerAddress -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4

# Thông tin DHCP Enabled, server và lease trên adapter
ipconfig /all
```

Đọc kết hợp:

- `PrefixOrigin` có thể mang giá trị như `Manual` hoặc `Dhcp` trên các địa chỉ phù hợp, giúp xác định nguồn địa chỉ theo OS.
- `Get-NetIPInterface ... Dhcp` phản ánh trạng thái cấu hình DHCP của interface, **không chứng minh** DHCP lease vừa thành công.
- `ipconfig /all` có thể hiển thị `DHCP Enabled`, `DHCP Server`, `Lease Obtained` và `Lease Expires`; tùy adapter/stack mà trường có thể vắng.
- Nhiều địa chỉ trên một interface cần được đánh giá từng địa chỉ; có thể tồn tại cấu hình hỗn hợp hoặc địa chỉ phụ.

Ví dụ **giả định**:

```text
Ethernet:
  DHCP Enabled: Yes
  IPv4 Address: 10.30.5.24
  Subnet Mask: 255.255.255.0
  Default Gateway: 10.30.5.1
  DHCP Server: 10.30.0.10
  Lease Obtained: [thời điểm thực tế]
  Lease Expires:  [thời điểm thực tế]
```

Các trường này ủng hộ mạnh rằng `10.30.5.24` đang đến từ DHCP. Nếu địa chỉ giữ nguyên nhiều tháng, vẫn không được đổi nhãn thành “cấu hình tĩnh” khi có lease/reservation.

### 6.2. Cấu hình do tổ chức hoặc dịch vụ quản lý

Một địa chỉ `PrefixOrigin=Manual` không chứng minh người dùng máy tự đặt. Nó có thể được áp bởi script triển khai, hệ thống quản lý endpoint, thiết lập vSwitch, VPN hoặc chính sách tổ chức. Tìm nguồn có thẩm quyền và nhật ký thay đổi.

Cẩn thận với `PersistentStore` và `ActiveStore` (khi công cụ hỗ trợ): một giá trị được lưu để tồn tại lâu dài và giá trị hiện hành có thể khác nhau. Nếu IP hoặc route “tự quay lại” sau reboot, kiểm tra cơ chế quản lý trước khi cố xóa/đặt lại nhiều lần.

Các thao tác như `New-NetIPAddress`, `Set-NetIPInterface`, `Set-DnsClientServerAddress` hoặc `netsh interface ip set address` **là lệnh thay đổi cấu hình**, không thuộc phép kiểm tra đọc của bài này. Chúng có thể làm rớt phiên quản trị từ xa hoặc tạo default route cạnh tranh; chỉ thực hiện khi có kế hoạch và quyền thay đổi.

### 6.3. Phép thử tách IP với DNS và tầng ứng dụng

```powershell
# Kiểm tra route và khả năng TCP tới đúng đích
Test-NetConnection 203.0.113.10 -Port 443 -InformationLevel Detailed

# Kiểm tra DNS từ máy đang lỗi
Resolve-DnsName api.example.net -Type A

# Kiểm tra HTTPS trên Windows, dùng curl.exe để tránh alias ở vài phiên bản
curl.exe -v --connect-timeout 3 --max-time 10 https://api.example.net/health
```

Nếu máy có IP hợp lệ, TCP tới địa chỉ đích thành công nhưng phân giải tên thất bại, ưu tiên điều tra DNS/resolver/VPN; đừng tự kết luận IP tĩnh sai. Ngược lại, DNS trả IP đúng nhưng TCP timeout có thể do route, ACL, firewall, máy đích hoặc chặng trung gian.

## 7. macOS: phân biệt network service và trạng thái interface

macOS quản lý cấu hình theo network service, trong khi BSD interface có thể là `en0`, `en1` hoặc tên khác. Phải khớp **service được người dùng dùng** với interface thực tế trước khi chẩn đoán.

```bash
# Liệt kê network services để chọn đúng dịch vụ
networksetup -listallnetworkservices

# Ví dụ đọc thông tin service Wi-Fi
networksetup -getinfo "Wi-Fi"
networksetup -getdnsservers "Wi-Fi"

# Dữ liệu runtime và đường đi
ifconfig en0
route -n get default
scutil --dns

# Nếu en0 đang dùng DHCPv4 và có packet/lease tương ứng
ipconfig getpacket en0
```

Kết quả `networksetup -getinfo` giúp nhìn cấu hình service, nhưng DNS hiệu lực có thể bị VPN và resolver theo domain trong `scutil --dns` thay đổi. `ipconfig getpacket` có thể không có dữ liệu khi interface không sử dụng DHCP hoặc chưa có lease; **không có output tự nó chưa chứng minh static**.

MDM, profile tổ chức, VPN và phần mềm bảo mật có thể áp thêm hoặc khôi phục cấu hình. Khi thay đổi không tồn tại sau reconnect, cần truy tìm policy/manager có trách nhiệm thay vì nhập lại trong GUI nhiều lần.

## 8. Cloud, VM, container và VPN: “tĩnh” ở đâu?

### 8.1. Địa chỉ tĩnh ở tầng cloud nhưng DHCP ở guest

Một cloud provider có thể gán **private IP cố định** cho một vNIC trong metadata/network control plane, nhưng guest OS vẫn nhận địa chỉ đó qua DHCP. Ở guest, nguồn địa chỉ là DHCP; ở tầng cloud, allocation có thể cố định. Hai mô tả **không mâu thuẫn** vì nói về hai tầng quản lý khác nhau.

Nếu guest hiển thị `dhcp4: true` nhưng console cloud ghi “static private IP”, hãy xác nhận ý nghĩa của từng thuật ngữ và kiểm tra lease, metadata, DHCP server và profile. Đừng đổi guest sang IP manual chỉ vì thấy từ “static” trong cloud console.

### 8.2. Cloud-init sinh profile manual

Ngược lại, cloud-init có thể đọc metadata rồi **ghi file netplan/networkd chứa địa chỉ cụ thể**. Kernel nhận địa chỉ theo cách thủ công do renderer áp; nguồn khai báo cuối cùng vẫn từ cloud. Sửa file trực tiếp có thể bị ghi đè bởi provisioning, image reset hoặc cấu hình quản trị.

### 8.3. Container/pod

Trong container, `ip addr` chỉ mô tả **network namespace của container**. IP có thể được cấp bởi CNI hoặc runtime, không phải bằng DHCP thông thường bên trong container. Thay cấu hình interface từ trong container thường không bền vững và có thể vi phạm cơ chế quản lý mạng của orchestrator.

Ví dụ minh họa (khi có quyền và công cụ bên trong container):

```bash
# Chạy từ trong container/pod hoặc đúng network namespace được phép
ip -br addr
ip route
cat /etc/resolv.conf
```

`/etc/resolv.conf` có thể được runtime/container platform tạo để phục vụ DNS; đọc nội dung chưa cho biết chính sách toàn bộ cluster. Với Kubernetes, IP pod thường thay đổi khi pod được tạo lại; xác định điểm quản lý CNI/Service/cluster DNS thay vì “đặt tĩnh IP pod” không theo thiết kế.

### 8.4. VPN và nhiều nguồn DNS/route

Một laptop có thể nhận:

- IPv4 của Wi-Fi qua DHCP.
- IPv6 SLAAC từ router ở LAN.
- Địa chỉ tunnel/VPN do VPN client hoặc server cấp.
- Route tới mạng nội bộ và DNS resolver theo domain từ VPN.
- Một IP phụ được đặt thủ công cho lab/test.

Như vậy gọi **toàn máy “IP tĩnh” hay “IP động”** là quá giản lược. Mỗi interface, địa chỉ, route và tên miền có thể có nguồn khác nhau. Đối với lỗi chỉ xảy ra khi bật VPN, phải so route và resolver **trước/sau VPN** cùng với sự thay đổi IP nguồn, thay vì chỉ nhìn default gateway.

## 9. Quy trình chẩn đoán tám bước, ưu tiên chỉ đọc

### Bước 1 — Viết triệu chứng có thể kiểm lại

Ví dụ: “Máy `ops-17` sau reboot lúc 09:10 không gọi được `https://api.example.net/health`; trước reboot chạy tốt. Có thể ping `10.30.5.1` nhưng TCP tới `203.0.113.10:443` timeout. Trong nhật ký triển khai có cập nhật network profile tối qua”.

Ghi nguồn, đích, port, thời gian, số lượt, hệ điều hành, interface/VLAN/VPN và máy đối chứng. **Không gọi đây là lỗi IP tĩnh** khi chưa đo cách OS chọn route.

### Bước 2 — Xác định giao diện và network namespace của phiên lỗi

Xác định đúng interface qua route đến IP đích, không chỉ xem NIC đầu tiên trong danh sách. Nếu là container/pod, phải chạy phép thử trong namespace của workload; nếu qua proxy, đường kết nối từ client có thể kết thúc ở proxy.

### Bước 3 — Chụp trạng thái hiệu lực

Thu IP/prefix, gateway/route, DNS resolver, source IP được kernel chọn, route policy/metric và thời điểm. Ví dụ Linux:

```bash
ip -br addr
ip route get 203.0.113.10
ip -6 route
ip rule
resolvectl status
```

Nếu `resolvectl` không có hoặc systemd-resolved không hoạt động, xem resolver thực sự của hệ thống/app đang dùng, chẳng hạn file `/etc/resolv.conf` cùng cơ chế NSS, stub resolver, VPN hoặc DNS proxy. File có nameserver không nhất thiết chứng minh mọi ứng dụng dùng resolver đó.

### Bước 4 — Xác định manager đang quản lý giao diện

Trên Linux, kiểm tra NetworkManager hoặc networkd đối với **đúng interface**. Trên Windows, đọc DHCP state và nguồn địa chỉ; trên macOS, xác định network service. Với cloud/container, kiểm tra tầng quản trị tương ứng.

### Bước 5 — So profile khai báo với runtime

Bảng đối chiếu ngắn:

| Hạng mục | Profile/desired state | Runtime | Kết luận cần kiểm tra |
|---|---|---|---|
| IPv4 address | `10.30.5.24/24` manual | `10.30.5.24/24` | Khớp địa chỉ; nguồn file và route/DNS vẫn cần xác minh |
| Default route | `10.30.5.1` | `10.30.5.254` metric thấp hơn | Có route khác đang thắng; tìm VPN/DHCP/manager thêm route |
| DNS | `10.30.0.53` | Resolver active `10.30.0.54` | Có cơ chế khác cấp/ưu tiên DNS, cần truy nguồn |
| DHCP method | `auto` | Không có lease và IP `169.254.x.x` | Nghi DHCP không cấp được hoặc sai interface/VLAN |
| IPv6 | `auto` | Có `fe80::` nhưng thiếu default route | Kiểm tra RA/default router và thiết kế IPv6 |

Trường hợp profile đúng nhưng runtime sai có thể do profile chưa active, manager khác ghi đè, DHCP/RA thay đổi, lỗi khởi tạo, route metric hoặc chính sách VPN.

### Bước 6 — Đối chiếu lease, RA, log và mốc thay đổi

Tìm dấu vết khớp timestamp: DHCP ACK/NAK, renew, lease hết hạn, RA, profile applied, cloud-init/networkd/NetworkManager log, MDM/policy deployment, VPN up/down. Log chỉ chứng minh sự kiện tại điểm ghi; cần kiểm tra **cấu hình thật đã áp** và đường kết nối ứng dụng tương ứng.

### Bước 7 — Thử theo tầng để cô lập tác động

Kiểm tra điều kiện có chủ đích:

1. Địa chỉ/prefix/gateway và khả năng đến mạng local.
2. Route/source address đến **IP đích**, không chỉ `ping` gateway.
3. DNS của hostname thực, xét cả A/AAAA và resolver.
4. TCP connect tới port đích, rồi TLS và HTTP.
5. Kết quả từ máy khỏe/cùng mạng hoặc cùng máy trước/sau VPN.

Ví dụ:

```bash
# Linux: hỏi đường theo đúng đích
ip -4 route get 203.0.113.10

# TCP connect (chỉ xác nhận TCP, không xác nhận HTTPS)
nc -vz -w 3 203.0.113.10 443

# Đo HTTP/TLS có timeout giới hạn
curl -sS -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'ip=%{remote_ip} http=%{http_code} tcp=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  https://api.example.net/health
```

Các thời gian của `curl -w` là mốc tích lũy tính từ đầu yêu cầu. `http=000` thường nghĩa chưa nhận được HTTP status; xem lỗi stderr. Một lần TCP thành công không chứng minh chứng chỉ TLS hoặc HTTP ứng dụng hoạt động. Một phản hồi 200 cũng chỉ đại diện endpoint và điều kiện thử đó.

### Bước 8 — Kết luận đúng phạm vi, sửa tại nguồn có thẩm quyền

Khi đã xác định manager/profile/automation chịu trách nhiệm, đề xuất **thay đổi tối thiểu tại nguồn được sở hữu**, với kế hoạch giữ phiên truy cập và rollback. IP/gateway/DNS sai trên máy remote có thể làm bạn mất kết nối quản trị; không áp lệnh chỉnh trực tiếp lên giao diện đang dùng chỉ để thử. Sau thay đổi được duyệt, đo lại runtime, route/DNS, TCP/TLS/HTTP và kiểm tra qua reboot hoặc renew **nếu hành vi vòng đời chính là vấn đề cần xác nhận**.

## 10. Ca thực hành A: IP giữ nguyên nhiều tháng nhưng vẫn là DHCP

### 10.1. Bối cảnh

Laptop `lab-01` nhận `10.30.5.24/24` từ lâu. Người dùng nói “IP này tĩnh vì chưa bao giờ đổi”. Từ hôm nay máy không truy cập dịch vụ nội bộ qua DNS.

Bằng chứng giả định:

```text
Windows ipconfig /all:
  DHCP Enabled: Yes
  IPv4 Address: 10.30.5.24
  DHCP Server: 10.30.0.10
  Lease Obtained: 2026-12-08 08:00
  Lease Expires:  2026-12-09 08:00
  DNS Servers:   10.30.0.54

DHCP server record:
  Reservation for client identity -> 10.30.5.24
  DNS option recently changed from 10.30.0.53 to 10.30.0.54
```

**Phân tích:** cùng một địa chỉ do DHCP reservation và lease đang có. Máy dùng **DHCP**, địa chỉ được server giữ ổn định theo chính sách. Triệu chứng phân giải tên phù hợp với DNS option đổi, nhưng cần xác minh resolver mới có trả lời đúng không; không được sửa cục bộ sang IP manual để “khóa IP”.

Phép thử phân biệt:

- Thử `Resolve-DnsName` với DNS mặc định và, nếu được phép, chỉ định resolver cũ/mới để so câu trả lời.
- So DNS hiệu lực của máy khỏe và máy lỗi, kiểm tra cache/VPN/split DNS.
- Đọc log DHCP và log DNS tương ứng mốc 08:00, không suy rằng mọi request đã dùng DNS mới chỉ từ Option 6.
- Với cùng IP đích đã xác minh, thử TCP/TLS/HTTP để phân biệt lỗi chỉ nằm ở phân giải tên.

**Kết luận có giới hạn:** IP được cấp bởi DHCP với reservation; DNS cấu hình qua DHCP đã thay đổi và cần xác minh đó có phải nguồn lỗi. Không phải địa chỉ thủ công.

## 11. Ca thực hành B: sửa file netplan xong, reboot lại sai

### 11.1. Bối cảnh

VM Linux có địa chỉ `192.0.2.20/24`. Kỹ thuật viên thấy YAML netplan liệt kê địa chỉ cố định và sửa trực tiếp file để thay gateway. Sau reboot, gateway cũ xuất hiện lại.

Bằng chứng giả định:

```text
ip route:
  default via 192.0.2.1 dev enp1s0

netplan get:
  address: 192.0.2.20/24
  default route via 192.0.2.1

File comment:
  # This file is generated from information provided by the datasource.
Provisioning metadata:
  gateway: 192.0.2.1
```

**Phân tích:** IP có thể **static ở lớp kernel/renderer** nhưng cấu hình **được provisioning sinh từ nguồn cloud**. Việc gateway bị ghi lại sau reboot cho thấy cần xác định vòng đời và nguồn có thẩm quyền. Chú thích generated là dấu hiệu, còn log cloud-init, metadata và lịch sử provisioning mới giúp xác nhận.

Phép thử:

1. Đọc profile được renderer áp và route runtime ngay sau boot; ghi timestamp.
2. Đối chiếu file, metadata/desired state đã được chủ dịch vụ cho phép xem và sự kiện provisioning.
3. Xác minh không có route cạnh tranh từ DHCP/VPN hay file khác trước khi quy cho cloud-init.
4. Đưa đề xuất sửa gateway **tại nơi quản lý nguồn**; sau khi được duyệt áp cấu hình, so route runtime và kết nối đến đúng IP đích.

**Không làm:** thay hàng loạt file trong `/etc/netplan/` hoặc vô hiệu hóa cloud-init khi chưa xác nhận kiến trúc và quyền sở hữu.

## 12. Ca thực hành C: IP manual đúng nhưng default route từ nguồn khác

### 12.1. Bối cảnh

Một máy chủ Linux có profile NetworkManager:

```text
ipv4.method: manual
ipv4.addresses: 10.30.5.24/24
ipv4.gateway: 10.30.5.1
ipv4.dns:     10.30.0.53
```

Khi VPN quản trị bật, đường tới `203.0.113.10` chậm và timeout. Đầu ra giả định:

```text
ip route get 203.0.113.10:
  203.0.113.10 via 10.40.0.1 dev tun0 src 10.40.0.22
```

**Kết luận ban đầu:** địa chỉ của NIC chính được khai báo manual, nhưng **route tới đích hiện đi qua VPN**. Việc kết nối sai/chậm không đủ căn cứ để kết luận gateway `10.30.5.1` được nhập sai. Phải xem route do VPN tạo, policy routing và ngưỡng metric, rồi đo TCP từ mạng đối chứng.

Nếu tắt VPN trong môi trường test có phép mà route chuyển về NIC chính và kết nối phục hồi, điều đó ủng hộ giả thuyết VPN route/policy ảnh hưởng. Nhưng việc “tắt VPN” trên máy quản trị/production có thể phá đường quản lý hoặc chính sách tổ chức; ưu tiên dùng lệnh đọc route trước và chỉ thử thay đổi trong phiên được phép.

## 13. Ca thực hành D: máy IPv6 có địa chỉ nhưng không đi ra ngoài

### 13.1. Bối cảnh

Laptop có:

```text
IPv4: 10.30.5.24/24 (DHCP)
IPv6: fe80::abcd/64 (link-local)
IPv6 global: none
IPv6 default route: none
DNS AAAA query: returns 2001:db8:10::80
```

Người dùng cho rằng “IPv6 đã bật vì `ip -6 addr` có một địa chỉ”.

**Phân tích:** `fe80::/10` là link-local, không phải bằng chứng có IPv6 routing toàn mạng. Với hostname có AAAA record, ứng dụng có thể thử IPv6 theo chính sách lựa chọn địa chỉ/Happy Eyeballs, rồi fallback hoặc báo lỗi tùy client. Muốn chẩn đoán:

- Kiểm tra thiết kế có yêu cầu IPv6 trên VLAN này không.
- Nếu có, xác minh RA prefix/default router hoặc DHCPv6 theo thiết kế, log và firewall ICMPv6 (RA/ND rất quan trọng).
- So IPv4 và IPv6 TCP/HTTP của cùng dịch vụ với công cụ cho phép chọn family khi cần.
- Không mặc định DHCPv6 phải cấp default gateway; IPv6 thường dùng RA cho default router.

**Kết luận đúng:** hiện chỉ có địa chỉ IPv6 link-local và không có IPv6 default route trên interface đã quan sát. Chưa đủ để nói server DNS hoặc router IPv6 cụ thể đang hỏng.

## 14. Bằng chứng để tránh những kết luận sai

| Phát biểu sai hoặc thiếu căn cứ | Vì sao không đủ | Phép thử xác nhận |
|---|---|---|
| “Địa chỉ không đổi nên IP static” | DHCP reservation có thể cấp cùng địa chỉ | Xem DHCP enabled, lease, server reservation và profile |
| “`ip addr` có `dynamic` nên cloud không can thiệp” | Cloud có thể quy định allocation nhưng guest dùng DHCP | So metadata/cloud control plane với lease/manager |
| “File netplan có `addresses` nên người dùng đặt tay” | File có thể do cloud-init/automation sinh | Xem nguồn tạo file, renderer và lịch sử cấu hình |
| “NetworkManager đang chạy nên nó quản lý eth0” | Interface có thể bị `unmanaged` hoặc do networkd quản lý | `nmcli device status` và `networkctl status` đúng thiết bị |
| “IP đúng nghĩa là gateway cũng đúng” | Route có thể bị VPN, DHCP hoặc policy metric ghi đè | `ip route get <đích>`, `ip rule` hoặc lệnh tương đương |
| “Profile DNS là X nên ứng dụng luôn hỏi X” | VPN, split DNS, cache, stub resolver có thể đổi đường | Xem DNS hiệu lực và phép hỏi thực tế |
| “IPv6 link-local nghĩa là IPv6 Internet tốt” | Link-local chỉ hoạt động trong link/scope tương ứng | Đọc global IPv6, route mặc định, RA/ND và thử TCP thực |
| “`DHCP Enabled` chứng minh DHCP vừa cấp thành công” | Có thể bật DHCP nhưng không nhận ACK/lease hợp lệ | Xem lease, DHCP server/log và packet exchange |
| “Chỉnh `ip addr add` là sửa bền vững” | Kernel runtime có thể bị manager reset hoặc reboot xóa | Xác định profile nguồn, đổi tại hệ thống sở hữu |
| “Sau reboot lại sai là OS tự lỗi” | Provisioning hoặc policy có thể tái áp cấu hình đúng thiết kế | Đối chiếu timestamps, source-of-truth và event log |

## 15. Cách thu dấu vết DHCP/RA mà không làm thay đổi cấu hình

Khi cần chứng minh DHCPv4 hoặc IPv6 RA/DHCPv6 thật sự đi qua interface, có thể dùng **packet capture có giới hạn** và log ở hệ thống được phép:

```bash
# DHCPv4: các cổng UDP điển hình 67/68; chạy đúng interface
sudo tcpdump -ni enp1s0 -tttt -vv -c 30 'udp port 67 or udp port 68'

# IPv6 Router Advertisement / Router Solicitation có ICMPv6;
# và DHCPv6 dùng UDP 546/547. Ghi riêng nếu cần, tùy quyền/công cụ.
sudo tcpdump -ni enp1s0 -tttt -vv -c 30 'icmp6 or udp port 546 or udp port 547'
```

Giải thích kết quả một cách thận trọng:

- Có DHCP ACK đúng client và địa chỉ/option tương ứng: bằng chứng mạnh đã cấp lease/option, cần so OS có **áp** hay không.
- Không thấy DHCP trong capture ngắn: **không chứng minh** địa chỉ được gán static; client có thể chưa đến kỳ renew, đã có lease, capture sai interface hoặc không quan sát được traffic.
- Có RA: kiểm tra prefix, router lifetime và flag; không tự suy ra client đã cấu hình global address hoặc route đúng.
- Có DHCPv6 reply: kiểm tra nội dung, thời điểm và client, không mặc định DHCPv6 mang default gateway.

DHCP packet có thể chứa hostname, client identifier, địa chỉ MAC hoặc thông tin môi trường. Giữ capture tại hệ thống kiểm soát quyền, giới hạn thời gian và che dữ liệu nhạy cảm trước khi chia sẻ. Không ép DHCP renew/release trên máy quản trị từ xa chỉ để có gói tin, vì có thể làm mất kết nối hoặc thay đổi route/DNS đang hoạt động.

## 16. Mẫu biên bản chẩn đoán nguồn cấu hình

Lập biên bản giúp người phụ trách mạng, cloud và hệ điều hành có cùng một bức tranh:

```text
Incident: gateway resets after VM reboot
Time: 2026-12-08T09:25:00+07:00
Host/interface: vm-app-03 / enp1s0 (host namespace)
IPv4 runtime: 192.0.2.20/24
IPv4 route to service: via 192.0.2.1 dev enp1s0
DNS runtime: 192.0.2.53
Interface manager: systemd-networkd
Active network declaration: netplan profile rendered by networkd
Address method: manual/static in rendered profile
Configuration source: provisioning metadata / cloud-init (correlated logs)
Desired-state gateway: 192.0.2.1
Observed after reboot: 192.0.2.1
Hypothesis: local direct edit was overwritten from provisioning source
Evidence: runtime, network file, metadata, boot log timestamps
Not yet proven: which exact provisioning execution rewrote the file
Next: review controlled source change; validate route/TCP/HTTPS after apply
```

Số liệu trên là **minh họa**. Trong thực tế, ghi cả **trạng thái trước và sau sự cố**, đúng đối tượng thử, timezone, tên người quản trị/đội sở hữu khi thích hợp và request ID hoặc log tương ứng. Không sao chép mật khẩu, token, secret từ cloud metadata hoặc file cấu hình vào báo cáo.

## 17. Bài tập tự kiểm tra có đáp án

### Bài 1 — Địa chỉ giữ nguyên, nguồn nào?

Laptop có `DHCP Enabled: Yes`, `PrefixOrigin: Dhcp`, lease được gia hạn mỗi ngày, nhưng 90 ngày vẫn nhận `10.30.5.24`.

**Câu hỏi:** Đó có phải địa chỉ thủ công không? Cần đọc gì để giải thích tính ổn định?

**Đáp án:** Không có căn cứ gọi là manual. Đây là địa chỉ do DHCP cấp. DHCP reservation hoặc cơ chế server giữ lease cũ có thể khiến địa chỉ không đổi; kiểm tra server reservation, lease history và client identifier theo quyền truy cập.

### Bài 2 — Hai câu “static” có mâu thuẫn?

Cloud console ghi “Private IP allocation: static”. Guest Linux có `ipv4.method auto` và lease DHCP trùng IP cloud.

**Đáp án:** Không mâu thuẫn. Cloud dùng “static” để mô tả allocation trong control plane, guest dùng DHCP để nhận thông số. Phải mô tả đủ hai lớp thay vì đổi cấu hình guest theo tên gọi của console.

### Bài 3 — IP manual, DNS DHCP?

Profile NetworkManager khai báo `ipv4.method auto`, `ipv4.dns=10.30.0.53` và `ipv4.ignore-auto-dns=yes`. DHCP server gửi DNS `10.30.0.54`.

**Câu hỏi:** DNS nào nhất thiết được ứng dụng dùng?

**Đáp án:** Không thể khẳng định duy nhất từ hai nguồn này. Profile cho biết NetworkManager được hướng dẫn bỏ DNS tự động và dùng DNS khai báo, nhưng VPN/split DNS, stub resolver, cache và cơ chế khác có thể thay đổi kết quả hiệu lực. Kiểm tra `resolvectl status`/resolver đang dùng và phép phân giải tên thực tế.

### Bài 4 — “IP tĩnh” không còn sau reboot

Kỹ thuật viên thêm `ip addr add 192.0.2.21/24 dev enp1s0` ở Linux; ngay sau đó `ip addr` thấy địa chỉ. Sau reboot địa chỉ biến mất.

**Đáp án:** Lệnh đã thêm địa chỉ vào **kernel runtime**; không có bằng chứng profile quản lý bền vững được cập nhật. Phải xác định manager và nguồn khai báo có thẩm quyền rồi áp thay đổi được phê duyệt tại đó. Không lấy thành công của lệnh tức thời làm bằng chứng cấu hình đã persist.

### Bài 5 — Static IPv6 nhưng route do RA

Server có IPv6 `2001:db8:10::20/64` khai báo thủ công, trong khi default route IPv6 xuất hiện sau RA từ router.

**Câu hỏi:** Gọi interface “hoàn toàn static” chính xác không?

**Đáp án:** Không. **Địa chỉ IPv6** manual, nhưng **default router** được học động qua RA. DNS cũng có thể đến từ một nguồn thứ ba. Báo cáo cần nêu nguồn từng thông số.

### Bài 6 — Chọn bước tiếp theo, không sửa nhầm tầng

Máy dùng DHCPv4 nhận IP/prefix đúng và gateway ping thành công. Truy cập `https://api.example.net` báo lỗi certificate expired; `Test-NetConnection` tới 443 thành công.

**Đáp án:** TCP và địa chỉ IP trong lượt thử đã đi đủ xa để xuất hiện lỗi TLS. Ưu tiên kiểm tra hạn chứng chỉ, hostname, điểm TLS termination, thời gian hệ thống và CA; việc đổi từ DHCP sang static không giải quyết nguyên nhân đã quan sát.

### Bài 7 — Hai default routes

Máy có IP manual trên Ethernet và DHCP trên Wi-Fi. Ethernet default route có metric 200; Wi-Fi có metric 50. Kết nối tới dịch vụ ngoài đi qua Wi-Fi.

**Đáp án:** Hệ thống có thể ưu tiên route Wi-Fi do metric nhỏ hơn khi prefix cùng mức ưu tiên và không có rule khác; cần kiểm tra `ip route get <đích>`/`Get-NetRoute`, route prefix specificity, policy và source IP. Không nói Ethernet gateway sai chỉ vì ứng dụng không dùng nó.

## 18. Checklist phân biệt static, dynamic và cấu hình do manager sinh

- [ ] Ghi chính xác host, interface, namespace, OS, timestamp và luồng ứng dụng đang lỗi.
- [ ] Kiểm tra IP/prefix, nhiều địa chỉ, IPv4/IPv6, route/metric/policy và DNS **đang có hiệu lực**.
- [ ] Xác định phương thức của **từng địa chỉ**: manual, DHCPv4, SLAAC, DHCPv6, link-local hoặc nguồn khác.
- [ ] Phân biệt DHCP reservation với IP manual, và cloud static allocation với guest DHCP.
- [ ] Xác định manager sở hữu **đúng interface**, không chỉ dựa vào service đang chạy.
- [ ] Đối chiếu profile/file khai báo với runtime; tìm nguồn cloud-init, automation, policy hoặc cấu hình con người khi cần.
- [ ] Với DHCP/RA, có lease, log/capture hoặc thông tin router tương ứng; tránh suy từ một snapshot.
- [ ] Xác định **riêng** nguồn DNS và default route; kiểm tra VPN, split DNS, policy route và metric.
- [ ] Có phép thử đối chứng và đo thực qua DNS, TCP, TLS/HTTP để biết cấu hình ảnh hưởng thế nào đến dịch vụ.
- [ ] Không thay cấu hình runtime bừa bãi trên máy remote; sửa tại nguồn có thẩm quyền với kế hoạch kiểm chứng và hoàn tác.
- [ ] Sau thay đổi, so lại các thông số và nghiệp vụ; kiểm tra persistence qua vòng đời phù hợp (reconnect, renew, reboot) khi được phép.

Một địa chỉ xuất hiện trong OS là **kết quả**, không phải câu trả lời đầy đủ về **nguồn gốc và quyền sở hữu**. Khi tách rõ phương thức cấp địa chỉ, công cụ áp cấu hình, nguồn sinh profile và trạng thái hiệu lực, bạn sẽ chẩn đoán được vì sao IP, gateway hoặc DNS thay đổi, vì sao chỉnh sửa không bền vững và lỗi thực sự nằm ở tầng nào. Đó là cách khoanh vùng bằng phép thử và bằng chứng thay vì thay đổi cấu hình theo phỏng đoán.
