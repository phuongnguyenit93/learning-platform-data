# Đối chiếu trạng thái link với khả năng truyền dữ liệu thực tế

Một máy tính hiển thị **Connected**, cổng switch có đèn xanh và card mạng báo **1 Gbps** nhưng người dùng vẫn không vào được máy chủ. Tình huống này thường bị chẩn đoán vội thành “mạng tốt vì đã có link” hoặc “cáp hỏng vì ứng dụng timeout”. Cả hai đều thiếu bằng chứng: trạng thái liên kết vật lý chỉ cho biết **một số điều kiện kết nối ở tầng thấp đang thỏa mãn**; khả năng chuyển frame, nhận địa chỉ IP, định tuyến và sử dụng dịch vụ còn phụ thuộc nhiều điều kiện khác.

Bài học thuộc chương **Liên kết vật lý** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là đối chiếu tín hiệu link, bộ đếm cổng và trạng thái Wi-Fi với lưu lượng mạng thực đo, từ đó xác định triệu chứng, phạm vi, giả thuyết rồi kiểm tra DNS, IP, routing, TCP, TLS, HTTP khi thích hợp. Quy trình ưu tiên **quan sát, đo đạc, so sánh hai đầu liên kết và phân tích log/gói tin**, tránh thay cấu hình theo phỏng đoán.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt trạng thái **administratively up**, **carrier/link up**, **được phép chuyển frame** và **kết nối ứng dụng thành công**.
2. Đọc đúng các dấu hiệu speed/duplex, autonegotiation, CRC/FCS, drop, retry, link flap và các chỉ báo Wi-Fi.
3. Dùng Linux, Windows và số liệu từ switch/access point để kiểm tra giả thuyết mà không mặc định đèn link chứng minh chất lượng đường truyền.
4. Thiết kế phép đo đối chứng: cùng thiết bị trên cổng khác, cùng cổng với thiết bị khác, cùng đích qua đường khác, thời điểm trước/sau thay đổi.
5. Khoanh vùng lỗi cáp, đầu nối, transceiver, port, Wi-Fi, VLAN/NAC, ARP/NDP, MTU hoặc dịch vụ; ghi rõ giới hạn bằng chứng của từng phép thử.

## 2. “Link up” thực sự xác nhận điều gì?

### 2.1. Bốn mức trạng thái không được đánh đồng

| Mức | Câu hỏi cần xác nhận | Dấu hiệu ví dụ | Chưa chứng minh được |
|---|---|---|---|
| **Quản trị (administrative)** | Giao diện có được bật trong cấu hình? | Linux có cờ `UP`; switch port `no shutdown` | Thiết bị đã phát hiện tín hiệu ở phía bên kia |
| **Liên kết (operational/carrier)** | Thiết bị/driver nhận thấy kết nối tầng liên kết? | Linux `LOWER_UP`, `ethtool: Link detected: yes`; switch báo `up` | Frame tới đúng VLAN, không lỗi, IP hoạt động |
| **Truyền dữ liệu liên kết** | Frame có được gửi/nhận đúng trên đường cần đi? | RX/TX tăng, ARP/NDP có phản hồi, bộ đếm lỗi hợp lý | Có route liên mạng, TCP/443 hoặc ứng dụng đáp ứng |
| **End-to-end** | Dịch vụ đích có hoạt động từ đúng máy nguồn? | TCP handshake, TLS hợp lệ, HTTP trả nội dung mong đợi | Không bảo đảm mọi người dùng/đường đi khác cũng tốt |

**Administrative UP** nghĩa là giao diện được bật về mặt cấu hình. **LOWER_UP/carrier** thường báo driver nhìn thấy tín hiệu link. Trong Ethernet, hai đầu có thể thương lượng tốc độ/duplex và duy trì carrier dù switch đang chặn forwarding theo STP, port bị hạn chế truy cập, VLAN sai hoặc các frame có lỗi. Với Wi-Fi, kết nối tới một SSID/BSSID không chứng minh đường tới gateway hoặc Internet hoạt động.

Một phép suy luận nên luôn đi kèm giới hạn: **“Port up ở 1 Gbps”** cho phép tạm loại bỏ giả thuyết *mất hoàn toàn tín hiệu vật lý tại thời điểm đo*, nhưng chưa loại trừ link flap, lỗi từng frame, phân đoạn mạng sai hay lỗi lớp cao.

### 2.2. Vai trò của OSI/TCP-IP khi suy luận

Lỗi cáp/sóng vô tuyến thuộc nhóm **OSI lớp 1**; Ethernet framing, MAC, VLAN, ARP/NDP neighborhood và hành vi bridge phần lớn được khảo sát ở **lớp 2**, trong khi IP/gateway là **lớp 3**. Trong mô hình TCP/IP, lớp truy cập mạng gộp các chức năng liên kết cục bộ. **DHCP** là giao thức ứng dụng hỗ trợ cấp cấu hình IP, dù triệu chứng của nó thường xuất hiện khi vừa kết nối cáp/Wi-Fi.

Quy trình khoanh vùng không nhất thiết chạy tuần tự qua bảy lớp. Nếu **adapter không có carrier**, kiểm tra dây/cổng/đầu nối trước. Nếu **HTTP trả 502**, yêu cầu đã đi tới một thành phần HTTP: hãy điều tra proxy/upstream; việc cắm lại cáp mà không có bằng chứng chỉ làm mất dấu vết của lỗi thật.

### 2.3. Một luồng dữ liệu qua Ethernet

```text
Ứng dụng → TCP/UDP → IP → Ethernet frame
                               |
                        NIC máy khách
                           |  (cáp/PHY)
                           v
                  Cổng switch truy cập
                           |
                   VLAN / bridge / STP
                           |
                    gateway / route
                           |
                       máy đích
```

NIC có thể báo link khi hai bộ thu phát đồng bộ được tín hiệu. Nhưng để một gói IP tới máy đích, frame vẫn phải đi qua VLAN phù hợp, chính sách switch, các hop liên mạng và đường phản hồi. Đôi khi có **hai liên kết** khác nhau: máy khách → switch access đang tốt nhưng switch access → switch distribution bị lỗi; đèn link máy khách không nói gì về uplink đó.

## 3. Bằng chứng tối thiểu trước khi thao tác

Ghi lại các thông tin sau, kể cả khi sự cố chỉ diễn ra vài giây:

| Nhóm | Cần thu thập | Ví dụ |
|---|---|---|
| Phạm vi và thời điểm | Người dùng bị ảnh hưởng, bắt đầu lúc nào, liên tục hay từng đợt | 3 máy cùng phòng họp; 09:10–09:20, mỗi lần lỗi 15 giây |
| Đường nối | Máy/adapter, cổng switch/AP, VLAN/SSID, cáp hay Wi-Fi | PC-07, `Ethernet0` → SW-A `Gi1/0/7`, VLAN 20 |
| Trạng thái link | Admin, operational, speed/duplex, thời điểm up/down | `LOWER_UP` nhưng có link flap lúc 09:13 |
| Bộ đếm | RX/TX, CRC/FCS, input/output errors, drops, retries theo khoảng đo | `CRC` tăng 0 → 57 trong 5 phút |
| Cấu hình IP | IP, subnet, gateway, DNS, IPv4/IPv6, route | `10.10.20.25/24`; gateway `10.10.20.1` |
| Bằng chứng dịch vụ | Ping gateway, ARP/NDP, TCP đúng cổng, HTTP, log | Ping gateway chập chờn, TCP SYN retransmission |
| Đối chứng | Máy/cổng/VLAN/đường khác vẫn hoạt động? | Máy cùng VLAN trên cổng `Gi1/0/8` hoạt động |

Đồng bộ **timestamp và múi giờ** giữa máy khách, switch và server. Bộ đếm dạng **cumulative** là số tích lũy từ lần reset/khởi động; một giá trị lớn chưa nói lỗi đang diễn ra. Phải có ít nhất **hai mẫu theo thời gian** để biết lỗi còn tăng trong lúc triệu chứng xảy ra.

**Nguyên tắc an toàn vận hành:** ưu tiên quan sát và lệnh đọc trước. Rút cáp, tắt/bật port, chỉnh speed/duplex, thay VLAN, clear counters hay tắt NAC đều làm thay đổi hệ thống và có thể gây gián đoạn hoặc mất bằng chứng; chỉ thực hiện theo quyền hạn và quy trình thay đổi phù hợp.

## 4. Kiểm tra link và bộ đếm trên Linux

Các lệnh dưới đây giả định interface tên `enp3s0`; hãy thay bằng interface thực tế mà bạn có quyền kiểm tra.

### 4.1. Admin state, operstate, carrier, IP và route

```bash
ip -br link show
ip -br addr show
ip -details link show dev enp3s0
cat /sys/class/net/enp3s0/operstate
cat /sys/class/net/enp3s0/carrier
ip route get 10.10.20.1
```

- `ip -br link` in tên và trạng thái ngắn. Giao diện có cờ `UP` nhưng **không có `LOWER_UP`** có thể được bật về cấu hình nhưng chưa có carrier; diễn giải cụ thể tùy loại interface/driver.
- `operstate` có thể là `up`, `down`, `dormant`, `unknown` và các trạng thái khác. Giao diện ảo, bridge, bond, tun/tap hoặc Wi-Fi có cách báo khác Ethernet vật lý.
- `carrier` trên nhiều NIC vật lý thường là `1` khi có carrier, `0` khi không; một số loại interface hoặc quyền truy cập có thể không hỗ trợ đọc.
- `ip route get` cho thấy Linux **dự định** chọn route, IP nguồn và giao diện để tới đích; điều này chưa chứng minh frame thật sự đi qua được.

Không dùng tên adapter `eth0` theo thói quen nếu máy thật đang dùng `enp3s0`, bond hoặc VLAN interface. Với bond/team, cần xem **từng thành viên** và trạng thái chuyển tiếp, không chỉ interface logic bên trên.

### 4.2. Speed, duplex, autonegotiation và bộ đếm

```bash
# Cần cài ethtool trên hệ thống
ethtool enp3s0

# Thống kê tổng theo netdevice
ip -s link show dev enp3s0

# Counter riêng của NIC/driver, tên phụ thuộc nhà sản xuất
ethtool -S enp3s0
```

Một phần kết quả `ethtool` giả lập:

```text
Settings for enp3s0:
    Supported link modes: 100baseT/Full 1000baseT/Full
    Advertised auto-negotiation: Yes
    Speed: 1000Mb/s
    Duplex: Full
    Auto-negotiation: on
    Link detected: yes
```

Đây là ảnh chụp trạng thái **tại thời điểm chạy lệnh**. Nó không đảm bảo các frame không bị lỗi. Một số NIC hoặc interface ảo có thể báo `Speed: Unknown`, không có duplex, hoặc `ethtool` không hỗ trợ; không vội suy ra thiết bị hỏng.

Một số counter thường gặp:

| Counter / dấu hiệu | Ý nghĩa có thể có | Lưu ý khi diễn giải |
|---|---|---|
| `rx_packets`, `tx_packets` | Có số gói nhận/gửi theo định nghĩa của driver | Tăng không chứng minh đúng ứng dụng đích đã nhận |
| `rx_errors`, `tx_errors` | Lỗi liên quan nhận/gửi | Phải xem counter chi tiết và tài liệu NIC |
| `rx_crc_errors`, `fcs_errors` | Frame nhận bị lỗi kiểm tra CRC/FCS, nếu thiết bị cung cấp | Nghi cáp/đầu nối, quang, nhiễu, cổng, NIC; so cả hai đầu |
| `rx_dropped`, `tx_dropped` | Bị drop ở driver/stack/queue hoặc vị trí khác | **Không mặc định** là lỗi dây vật lý; ý nghĩa tùy driver |
| `collisions`, `late_collisions` | Va chạm Ethernet, thường liên quan môi trường half-duplex/lỗi duplex khi giá trị có ý nghĩa | Trên Ethernet switched full-duplex hiện đại thường không mong đợi |
| `carrier_changes` hoặc log `link up/down` | Số lần trạng thái carrier thay đổi | Nhiều lần trong thời gian lỗi là đầu mối đáng điều tra |
| `rx_missed_errors`, `rx_no_buffer_count` | NIC/driver không theo kịp lưu lượng hoặc hết buffer, tùy implementation | Có thể do tải/driver/CPU, không quy ngay về cáp |

**Tên và định nghĩa counter của `ethtool -S` khác nhau giữa driver**. Hãy đọc tên thực tế và mô tả của nhà cung cấp, đối chiếu với switch đối diện. Một số lỗi FCS đã bị phần cứng loại bỏ trước khi đi vào Linux nên bộ đếm `ip -s link` có thể không phản ánh đầy đủ mọi lỗi trên dây.

### 4.3. Đo độ tăng bộ đếm đúng cách

Ví dụ giả lập khi chạy `ethtool -S enp3s0` hai lần, cách nhau 5 phút ngay trong cửa sổ lỗi:

| Counter | 09:10 | 09:15 | Chênh lệch |
|---|---:|---:|---:|
| `rx_packets` | 1.200.000 | 1.275.000 | +75.000 |
| `rx_crc_errors` | 0 | 63 | **+63** |
| `rx_dropped` | 250 | 250 | 0 |
| `carrier_changes` | 2 | 5 | **+3** |

Ở đây có **lỗi CRC tăng đồng thời với ba lần thay đổi carrier**, phù hợp giả thuyết liên kết vật lý không ổn định. Tuy nhiên chưa chỉ ra **cáp, đầu nối, transceiver, switch port hay NIC** là nguyên nhân. Cần so counter ở đầu switch, log sự kiện cùng thời điểm, và thử đối chứng có kiểm soát.

Nếu muốn định lượng lỗi, dùng chênh lệch trên cùng loại counter và cùng khoảng thời gian. **Không mặc định** mọi counter có cùng mẫu số hoặc giá trị `CRC / rx_packets` là “tỷ lệ mất dữ liệu ứng dụng”; nhiều frame lỗi bị bỏ trước khi được tính vào `rx_packets`.

### 4.4. Kiểm tra ARP/NDP và lưu lượng qua interface

```bash
ip neigh show dev enp3s0

# Đối chiếu trạng thái gateway lớp 3, lưu ý ICMP có thể bị lọc
ping -n -c 4 -W 2 10.10.20.1

# Chỉ quan sát lưu lượng ở interface đã được phép
sudo tcpdump -ni enp3s0 'arp or icmp or icmp6'
```

Với IPv4 trong cùng subnet, máy có thể gửi **ARP Request** để tìm MAC của gateway rồi nhận **ARP Reply**. Nếu capture thấy ARP Request liên tục nhưng không có Reply, cần kiểm tra VLAN, forwarding, ACL lớp 2, trạng thái gateway và cổng switch; **không thể chỉ từ capture máy nguồn kết luận chính xác hop đã bỏ frame**.

Với IPv6, neighbor discovery sử dụng **ICMPv6 Neighbor Solicitation/Advertisement**, không dùng ARP. Interface layer 3 có thể có IP đúng mà neighbor state vẫn `INCOMPLETE`/`FAILED`. Một trạng thái `STALE` đơn lẻ không có nghĩa hỏng: đó có thể là một neighbor chưa được xác minh gần đây.

**Quan trọng:** `tcpdump` thường không thấy frame bị lỗi FCS vì NIC đã loại bỏ chúng trước khi chuyển vào stack. Do đó **capture không có gói lỗi không chứng minh dây không có lỗi**; phải xem counter vật lý tại NIC và switch.

## 5. Kiểm tra tương ứng trên Windows

Chạy các lệnh đọc trong PowerShell trên đúng máy gặp sự cố:

```powershell
Get-NetAdapter | Format-Table Name, InterfaceDescription, Status, LinkSpeed
Get-NetAdapterStatistics -Name "Ethernet"
Get-NetIPConfiguration -InterfaceAlias "Ethernet"
Get-NetNeighbor -InterfaceAlias "Ethernet"
Get-NetRoute -InterfaceAlias "Ethernet"
```

`Status = Up` cùng `LinkSpeed = 1 Gbps` cho biết Windows/driver nhận thấy liên kết tại thời điểm đo; nó **không xác nhận** cổng switch đang chuyển dữ liệu vào đúng VLAN hoặc TCP có thể thiết lập kết nối.

`Get-NetAdapterStatistics` có các trường liên quan thống kê được driver cung cấp. Số lượng, tên và độ sâu của thống kê lỗi khác nhau theo phiên bản Windows/driver; một số thống kê vật lý chi tiết chỉ có trên công cụ của hãng NIC hoặc switch. Không nên so trực tiếp tên counter Linux và Windows rồi kết luận chúng cùng ý nghĩa.

Nếu cần đối chiếu thông tin IP và tình trạng đường đi:

```powershell
ipconfig /all
Test-Connection -ComputerName 10.10.20.1 -Count 4
Test-NetConnection -ComputerName 10.20.8.15 -Port 443 -InformationLevel Detailed
```

- `Test-Connection` đo ICMP Echo, phụ thuộc chính sách cho phép ICMP.
- `Test-NetConnection` kiểm tra TCP tới đúng **địa chỉ/cổng**; nếu `TcpTestSucceeded = True`, bắt tay TCP đã thành công tới endpoint trả lời, chưa chứng minh TLS/HTTP đúng.
- Gặp APIPA dạng `169.254.x.x` trên máy được cấu hình DHCP là manh mối quá trình cấp IP không hoàn tất, nhưng **chưa đủ** để kết luận cáp hỏng. Có thể DHCP server, relay, VLAN hoặc NAC mới là nguyên nhân.

Khi cần thông tin phát sinh theo thời gian, đối chiếu Windows Event Viewer và log adapter/switch. Đừng thao tác disable/enable adapter ngay sau khi thấy một cảnh báo: động tác này có thể xóa trạng thái lỗi nhất thời và làm mất mốc phân tích.

## 6. Nếu là Wi-Fi: “Connected” khác với truyền dữ liệu ổn định

Với Wi-Fi, trạng thái kết nối/association với AP cũng **không** tương đương với chất lượng truyền của mọi frame hoặc khả năng ra gateway. Tốc độ hiển thị là **PHY/link rate**, thay đổi theo signal, MCS, số spatial streams, channel width và điều kiện vô tuyến; throughput ứng dụng thường thấp hơn đáng kể và biến thiên.

### 6.1. Công cụ quan sát

**Linux** (khi có công cụ phù hợp):

```bash
iw dev
iw dev wlan0 link
ip -s link show dev wlan0
ip neigh show dev wlan0
```

**Windows:**

```powershell
netsh wlan show interfaces
Get-NetAdapter | Format-Table Name, Status, LinkSpeed
Get-NetIPConfiguration
```

Chú ý **SSID, BSSID/AP hiện tại, tần số/kênh, tín hiệu (RSSI/signal), tốc độ truyền/nhận, retry và sự kiện roaming/disassociation** nếu nền tảng cung cấp. Một mức RSSI “đẹp” không đảm bảo không bị nhiễu, congestion hoặc vấn đề uplink của AP.

### 6.2. Cách suy luận từ Wi-Fi

| Hiện tượng | Giả thuyết đáng kiểm tra | Đối chứng có ích |
|---|---|---|
| Association thành công nhưng không nhận IP DHCP | VLAN/SSID mapping, NAC, DHCP relay/server, AP uplink | Máy khác cùng SSID/AP; capture DHCP |
| Signal tốt nhưng throughput thấp | Channel congestion, airtime usage, retries, giới hạn AP, tải server | Đo cùng AP và AP khác trong cùng thời điểm |
| Roaming liên tục, packet loss tăng | Vùng phủ chồng, RF, band steering, power-save/driver, roaming policy | Log roaming, BSSID theo thời gian, packet loss khi di chuyển |
| Nhiều máy cùng AP mất mạng, AP còn phát SSID | AP uplink, switch port, PoE, controller hoặc routing phía sau | Log AP/switch; máy nối dây tại cùng uplink |
| Chỉ một máy lỗi | Driver, antenna, cấu hình supplicant, chứng chỉ 802.1X, adapter riêng | Cùng máy trên SSID khác; máy khác trên cùng AP |

**Không lấy tín hiệu mạnh làm bằng chứng ứng dụng tốt**; với Wi-Fi, cần đồng thời kiểm tra retransmission/airtime và trạng thái đường từ AP tới mạng có dây. Nếu có lỗi khi kết nối 802.1X, phân biệt **association, authentication, authorization**: một thiết bị có thể bắt được sóng nhưng chưa được cấp quyền truyền dữ liệu vào mạng đích.

## 7. Quan sát cổng switch, transceiver và đường uplink

Khi có quyền quản trị switch, hãy đối chiếu **cả hai đầu** thay vì chỉ nhìn máy khách. Tên lệnh phụ thuộc nhà cung cấp/hệ điều hành switch; ví dụ dưới đây là **dạng Cisco IOS thường gặp**, không phải cú pháp dùng chung mọi thiết bị:

```text
show interfaces GigabitEthernet1/0/7
show interfaces GigabitEthernet1/0/7 status
show interfaces GigabitEthernet1/0/7 counters errors
show interfaces GigabitEthernet1/0/7 switchport
show logging
```

Quan sát theo thứ tự:

1. **Admin/oper state:** `administratively down`, `down`, `up`; các lần chuyển `up/down` gần thời gian lỗi.
2. **Speed/duplex và autonegotiation:** hai đầu có nhận cùng mode hợp lệ không? Trên Ethernet có hỗ trợ autonegotiation, cấu hình cưỡng bức một đầu và auto đầu còn lại có thể gây vấn đề tùy chuẩn và thiết bị. Với 1000BASE-T, cần kiểm tra đúng yêu cầu autonegotiation theo phần cứng. Không tự force speed/duplex nếu chưa biết thiết kế và tác động.
3. **Physical errors:** CRC/FCS, alignment, symbol errors, input errors, link flap; so đầu đối diện. Quang học có thể cần xem optic diagnostics (Tx/Rx power, alarms) nếu transceiver hỗ trợ.
4. **Forwarding và chính sách lớp 2:** VLAN access/trunk, native VLAN/tagging, STP forwarding/blocking, LACP, port-security, 802.1X/NAC, err-disable, storm-control hoặc port isolation.
5. **Uplink và downstream:** cổng máy khách up nhưng uplink switch hoặc trunk có lỗi; AP phát sóng ổn nhưng uplink/PoE đang bất thường.

Các công cụ kiểm tra cáp như **TDR** trên switch/cable tester chuyên dụng có thể hỗ trợ tìm sự cố dây đồng, nhưng một số phép đo có thể làm gián đoạn link hoặc cho kết quả khó diễn giải khi cổng đang hoạt động. Dùng theo hướng dẫn nhà cung cấp và khung bảo trì thích hợp.

### 7.1. Link 100 Mbps thay vì 1 Gbps: kết luận thế nào?

Giả sử một kết nối dự kiến 1 Gbps nhưng chỉ thương lượng được 100 Mbps. Đây là **dấu hiệu thay đổi link**; có thể liên quan chất lượng một số đôi dây, cáp hoặc đầu nối, port, NIC, cấu hình speed hoặc khả năng phần cứng. Nhưng cũng có thể **thiết kế ban đầu chỉ hỗ trợ 100 Mbps** (thiết bị, adapter, switch cũ).

Trước khi thay cáp, kiểm tra: thông số hai đầu, lịch sử port, chiều dài/cấp cáp, tình trạng connector, autonegotiation, kết quả khi hoán đổi phần tử với đối chứng (nếu được phép). Không thể kết luận “hỏng một đôi dây” chỉ từ hiển thị `100 Mbps`.

### 7.2. Link flap: vừa có link vừa mất link theo thời gian

Một giao diện có thể ở trạng thái `up` đúng lúc bạn chạy lệnh, nhưng sự cố xuất hiện trong lần `down/up` ngắn trước đó. Để kiểm chứng:

- So thời điểm người dùng báo lỗi với **link state changes** trong NIC event log và syslog switch.
- Quan sát counter **carrier changes/link transitions** trước và sau khoảng xảy ra lỗi.
- Kiểm tra xem **cả hai đầu link** đều thấy mất carrier hay chỉ một đầu.
- Xem yếu tố nguồn điện, PoE, SFP/optic diagnostics, cáp bị di chuyển, driver hoặc tiết kiệm điện.

Nếu log switch báo link flap trên nhiều cổng cùng lúc, nghi vấn có thể nằm ở **switch, nguồn hoặc uplink**, không phải toàn bộ dây của từng PC đồng loạt hỏng.

## 8. Xác nhận có trao đổi dữ liệu ở từng chặng

### 8.1. Thử từ gần tới xa và so sánh đúng đối tượng

Với máy ở mạng `10.10.20.0/24`, gateway `10.10.20.1`, server `10.20.8.15`: 

```text
[Máy khách 10.10.20.25]
        |
  Ethernet/Wi-Fi link
        |
[Switch / AP / VLAN 20] ----> [Gateway 10.10.20.1]
                                        |
                                [Router / Firewall]
                                        |
                                 [Server 10.20.8.15:443]
```

Một chuỗi phép thử có giá trị:

| Câu hỏi | Phép thử | Nếu thành công | Nếu thất bại |
|---|---|---|---|
| Có carrier/association? | NIC/switch/AP status | Chuyển sang quan sát frame | Kiểm cáp, PHY, sóng, transceiver, cổng, quyền truy cập |
| Có IP/mạng nguồn hợp lệ? | `ip addr` / `ipconfig /all` | Kiểm route/neighbor | Kiểm DHCP/VLAN/NAC/tĩnh IP; chưa kết luận vật lý |
| Tìm được MAC gateway trong cùng subnet? | ARP/NDP, capture | Có đối thoại lớp 2 tới một neighbor | Kiểm subnet, VLAN, switch, NAC, gateway; đối chiếu hai đầu |
| Gateway phản hồi ICMP? | Ping gateway | ICMP đi-về hoạt động lúc thử | ICMP có thể bị chặn; cần tiếp tục với ARP/route/port |
| Tới dịch vụ đúng IP/cổng? | TCP connect/`curl` | Đã kiểm tra được sâu hơn link | Đối chiếu DNS, route, ACL, TCP, TLS, HTTP |
| Chất lượng trong tải thực? | Counter, RTT, loss, throughput có kiểm soát | Đặt baseline và so theo thời điểm | Tách lỗi buffer/congestion với physical errors |

Một số cổng switch có thể cho đi gói **EAPOL (802.1X)** trước khi thiết bị được authorize; lúc đó link up nhưng dữ liệu IP bình thường bị hạn chế. Quan sát gói EAPOL là một bằng chứng quan trọng khi nghi NAC, song chỉ capture gói trong phạm vi bạn được phép.

### 8.2. ARP/NDP là cầu nối giữa “có link” và “trao đổi được frame”

**Linux:**

```bash
ip neigh show
# Gateway phải nằm trong cùng subnet của interface đã chọn
ping -c 2 10.10.20.1
sudo tcpdump -ni enp3s0 'arp or icmp6'
```

**Windows:**

```powershell
arp -a
Get-NetNeighbor
```

Khi hai thiết bị cùng VLAN/subnet:

- **ARP Request** được máy khách gửi đi nhưng máy gateway không thấy: có thể bị dừng ở switch/VLAN/port/policy hoặc sai interface.
- Gateway thấy ARP Request, đã phát ARP Reply, máy khách không nhận: xem đường về, switch egress, filter, NIC và khả năng capture sai.
- ARP Reply tới máy khách và neighbor entry hợp lệ: đã có tương tác lớp 2 đủ để trao đổi ARP tại thời điểm đó; chưa chứng minh IP/TCP ứng dụng hoạt động.

Không lẫn ARP cho **next hop** với ARP cho IP server **khác subnet**. Khi server ở mạng khác, máy khách thường ARP MAC **gateway**, không ARP trực tiếp MAC server.

### 8.3. TCP, TLS và HTTP là tiêu chí gần hơn với nhu cầu người dùng

Khi link và neighbor trông bình thường nhưng dịch vụ lỗi, tiếp tục kiểm tra ở lớp cần thiết:

```bash
# Linux với curl có sẵn
curl -v --connect-timeout 5 --max-time 15 \
  https://app.internal.test/health
```

```powershell
# Windows PowerShell
Test-NetConnection -ComputerName app.internal.test -Port 443
curl.exe -v --connect-timeout 5 --max-time 15 https://app.internal.test/health
```

- **DNS** trả IP sai hoặc không trả được: xem resolver, search suffix, hosts, VPN/split DNS.
- **TCP SYN không được đáp**: xem routing, firewall, NAT, route chiều về hoặc endpoint chưa mở cổng.
- **TCP thành công, TLS lỗi**: xem SNI, chứng chỉ, CA, thời gian, cipher/protocol.
- **HTTP 401/403/502/503/504**: đã nhận phản hồi từ thành phần HTTP; xem xác thực, policy, proxy, upstream và log ứng dụng.

Kết luận “cáp tốt” không tự động xuất phát từ một HTTP 200, nhưng HTTP hoạt động ổn định trong cùng khoảng lỗi làm giả thuyết **mất hoàn toàn link ở thời điểm đó** kém phù hợp hơn. Tránh suy rộng kết quả từ một URL/máy nguồn sang toàn mạng.

## 9. Phân biệt packet loss vật lý, drop do quá tải và lỗi ứng dụng

Một thống kê “mất gói 10%” chưa nêu rõ **gói nào** và **được đo tại đâu**. Có ít nhất bốn nguồn khác nhau:

| Vị trí | Dấu hiệu | Hướng kiểm tra |
|---|---|---|
| **Lỗi trên media/PHY** | CRC/FCS, symbol/alignment errors, link flaps | Cáp/đầu nối/quang/nhiễu/cổng/NIC; counter hai đầu |
| **Drop trong NIC/host** | RX no-buffer, queue drop, CPU quá tải, driver issue | Counter host, CPU/IRQ/buffer, driver và tải |
| **Drop ở switch/router** | Output discards, queue overflow, congestion, policer | Queue/counter, mức tải, QoS, uplink |
| **Không nhận ICMP Echo Reply** | `ping` timeout hoặc loss cao | ICMP rate limit/filter, route, host, loss thực: cần đối chứng |

Một số switch tăng **output discards** khi hàng đợi egress đầy dù cáp và FCS hoàn toàn bình thường. Ngược lại, CRC/FCS tăng cho thấy có frame bị nhận lỗi trên link nhưng vẫn chưa nói ứng dụng đã mất bao nhiêu TCP byte nhờ cơ chế retransmission. Đừng lấy một chỉ số làm kết luận thay cho toàn bộ đường dữ liệu.

### 9.1. Dùng throughput có kiểm soát để kiểm chứng

Trong môi trường thử nghiệm được phép, `iperf3` đo hiệu năng giữa **hai endpoint**. Nó hữu ích để so sánh kết nối trên một đoạn mạng, nhưng tốc độ đo còn phụ thuộc CPU, TCP window, định tuyến, buffer và cấu hình hai đầu.

**Máy nhận phép thử (được phép mở cổng TCP 5201):**

```bash
iperf3 -s
```

**Máy nguồn:**

```bash
# Một luồng TCP, thử trong 10 giây
iperf3 -c 10.10.20.50 -t 10 -P 1

# Đảo chiều truyền, giữ nguyên cặp máy để quan sát khác biệt
iperf3 -c 10.10.20.50 -t 10 -P 1 -R
```

Chỉ chạy khi cả hai máy thuộc phạm vi kiểm tra và lưu lượng đo **không gây ảnh hưởng dịch vụ khác**. Thử nghiệm có thể tạo tải lớn; nên dùng đoạn lab hoặc khung được chấp thuận. Nếu không được phép mở server `iperf3` hay gây tải, ưu tiên counter và lưu lượng ứng dụng hiện hữu.

Nếu một chiều thấp hơn chiều kia, so counter RX/TX ở từng đầu, queue drop, QoS, duplex, năng lực xử lý của server/client và đường bất đối xứng. Tốc độ link 1 Gbps không đồng nghĩa một luồng TCP luôn đạt 1 Gbps; cũng không nên gọi kết quả `iperf3` là “băng thông vật lý” chính xác.

### 9.2. Vì sao frame lớn có thể lỗi khi frame nhỏ hoạt động?

MTU/PMTU có thể bị ảnh hưởng bởi VLAN tagging, tunnel, VPN hoặc các giới hạn giữa các hop. Một đường có thể ping gói nhỏ tốt nhưng truyền payload lớn chập chờn nếu cơ chế Path MTU Discovery bị cản trở. Tuy nhiên trường hợp đó **chưa nhất thiết là hỏng cáp**.

Thu thập PMTU, MSS, ICMP “Fragmentation Needed” (IPv4) hoặc “Packet Too Big” (IPv6), retransmission và log tunnel trước khi đề xuất chỉnh MTU. Đối với Ethernet tiêu chuẩn, MTU IP phổ biến là 1500 byte nhưng không áp đặt cho mọi mạng hoặc tunnel.

## 10. Tình huống thực hành A: link up nhưng không có dữ liệu IP

**Bối cảnh giả lập:** Máy `PC-07` cắm vào switch `SW-A Gi1/0/7`. Windows báo `Status Up, 1 Gbps`, nhưng nhân viên không mở được web nội bộ. IP máy là `169.254.21.8` thay vì `10.10.20.x/24` như kỳ vọng.

**Bước 1 — Mô tả có thể kiểm chứng**

```text
Nguồn: PC-07 / Ethernet / SW-A Gi1/0/7
Triệu chứng: Không nhận IPv4 qua DHCP, có địa chỉ APIPA 169.254.21.8
Thời điểm: 09:10 GMT+7, kéo dài khoảng 10 phút
Đối chứng: PC-08 trên SW-A Gi1/0/8, cùng VLAN dự kiến, nhận IP hợp lệ
```

**Bước 2 — Xác nhận link và IP từ máy khách**

```powershell
Get-NetAdapter | Format-Table Name, Status, LinkSpeed
Get-NetIPConfiguration -InterfaceAlias "Ethernet"
Get-NetAdapterStatistics -Name "Ethernet"
```

Ví dụ kết quả rút gọn:

```text
Name      Status   LinkSpeed
Ethernet  Up       1 Gbps

IPv4 Address: 169.254.21.8
IPv4 Default Gateway: (none)
```

**Quan sát:** liên kết được driver báo up, máy không có cấu hình IPv4 từ DHCP. **Chưa đủ** để suy luận dây vật lý hỏng hay DHCP server hỏng.

**Bước 3 — So thiết lập và forwarding tại switch**

Theo log switch được quản trị viên cung cấp: `Gi1/0/7` ở VLAN 30 trong khi máy cần VLAN 20; `Gi1/0/8` ở VLAN 20. Sau khi xác nhận sơ đồ mạng và cấu hình DHCP/VLAN dự kiến, **đây là bằng chứng hợp lý** rằng máy đang vào phân đoạn sai.

Không chỉnh lại VLAN theo suy đoán từ `169.254.x.x`: trạng thái tương tự có thể do DHCP relay, NAC chặn hoặc server không cấp lease. Chỉ khi cấu hình được xác nhận là sai, chủ quản trị mới đổi đúng port/VLAN theo quy trình.

**Bước 4 — Xác minh sau thay đổi**

Sau thay đổi đã được duyệt, máy nhận địa chỉ `10.10.20.25/24` và gateway `10.10.20.1`. Kiểm tra ARP gateway, route, TCP/443 và HTTP thực tế của ứng dụng. Nếu vẫn lỗi TLS/HTTP, tiếp tục phân tích ở lớp trên; **không đóng ca chỉ vì đã có IP**.

**Bài học:** link up và 1 Gbps đều đúng, nhưng **forwarding vào sai VLAN** khiến máy không giao tiếp được với dịch vụ mong đợi.

## 11. Tình huống thực hành B: link up, CRC tăng và kết nối chập chờn

**Bối cảnh giả lập:** Máy Linux `PC-12` có `enp3s0` báo `Link detected: yes`, `Speed: 1000Mb/s`, `Duplex: Full`. Người dùng thấy tải file mất nhiều thời gian; kiểm tra lại sau 5 phút thấy RX CRC tăng và syslog ghi vài sự kiện link down/up.

**Bước 1 — Đo và đồng bộ hai đầu**

```bash
ethtool enp3s0
ethtool -S enp3s0
ip -s link show dev enp3s0
```

Cùng lúc, quản trị viên switch ghi `show interfaces ...`, lỗi input/FCS, speed/duplex và link transitions. Mọi giá trị được lưu với thời điểm; tránh xóa counter trước khi có baseline.

**Bước 2 — Tách giả thuyết**

| Giả thuyết | Bằng chứng hỗ trợ | Phép thử phân biệt |
|---|---|---|
| Cáp/đầu nối không ổn định | CRC/link flap tăng khi cáp bị di chuyển | Kiểm tra vật lý, thay cáp đã được kiểm định trong cửa sổ cho phép |
| NIC hoặc switch port lỗi | CRC/flap tiếp tục trên một phần tử sau khi đổi cáp | Đổi cổng/thiết bị trong lab, theo dõi counter |
| Transceiver/đường quang có vấn đề | Quang báo Rx power bất thường hoặc alarm | So optic diagnostics, connector, đầu đối diện |
| Nghẽn uplink | Output queue drops tăng, không có CRC trên link access | So lưu lượng/QoS/uplink và lưu lượng ứng dụng |
| Ứng dụng/server chậm | Link/counter ổn; HTTP time to first byte cao | Log ứng dụng, TCP RTT/retransmission phía server |

**Bước 3 — Thử đối chứng có kiểm soát**

Nếu thay cáp **được phê duyệt**, ghi thời điểm đổi và tiếp tục đo số lỗi phát sinh trong cùng loại lưu lượng. Nếu CRC không còn tăng và sự cố không tái hiện qua nhiều đợt tải, kết luận “cáp hoặc đầu nối cũ có thể là nguyên nhân” được hỗ trợ mạnh hơn. Nhưng cần xem thêm lịch sử: nếu đã thay cả cáp **và port cùng lúc**, không thể biết phần tử nào mới là thủ phạm.

**Bước 4 — Chứng thực ở tầng dịch vụ**

Dùng phép thử HTTP/TCP tương ứng, xem thời gian hoàn tất và retransmission, không chỉ nhìn counter. CRC tăng mà ứng dụng vẫn thành công cũng cần xử lý tùy mức độ nhưng phải phân biệt **triệu chứng truyền dữ liệu** và **nguy cơ chất lượng link**.

**Bài học:** thông tin link tại một thời điểm là ảnh chụp trạng thái; lỗi gián đoạn cần **chuỗi counter theo thời gian** và đối chiếu hai đầu liên kết.

## 12. Tình huống thực hành C: Wi-Fi báo kết nối nhưng họp trực tuyến bị giật

**Bối cảnh giả lập:** Laptop vẫn kết nối SSID nội bộ, IP và gateway hợp lệ, nhưng trong giờ họp người dùng thấy video giật và tiếng đứt quãng.

**Thu thập:** BSSID/AP hiện tại, signal RSSI, channel utilization, retry rate, roaming, thời điểm mất gói ở phiên realtime, log AP và switch uplink. So với một laptop khác cùng AP và với cùng laptop khi cắm mạng dây (nếu được phép).

Nếu chỉ Wi-Fi chậm, còn dây ổn, có cơ sở tập trung RF/AP. Nếu cả thiết bị Wi-Fi và dây phía sau cùng switch đều chập chờn, ưu tiên uplink, gateway, QoS hoặc đích chung. Nếu chỉ một laptop bị lỗi trên mọi AP, nghi adapter/driver/supplicant hoặc quá tải CPU.

**Không dùng mỗi RSSI để khẳng định chất lượng cuộc gọi:** độ trễ, jitter, mất gói/packet retry theo thời gian và ứng dụng realtime mới phản ánh mức ảnh hưởng. Việc chuyển Wi-Fi channel, tăng công suất AP hoặc thay band steering khi chưa có số liệu có thể làm gián đoạn toàn bộ khu vực.

## 13. Cách đọc log và packet capture để không kết luận nhầm

**Ví dụ capture có kiểm soát ở Linux:**

```bash
# Ghi nhận ARP, ICMP và TCP/443 tới đúng server ở interface liên quan
sudo tcpdump -ni enp3s0 \
  'arp or icmp or (host 10.20.8.15 and tcp port 443)'
```

Sắp xếp các nguồn bằng chứng theo cùng timeline:

```text
09:10:03  Client NIC: carrier UP, Speed 1 Gbps
09:10:04  Client: ARP who-has 10.10.20.1?
09:10:05  Switch: Port Gi1/0/7 forwarding, VLAN 20
09:10:05  Gateway: không thấy ARP Request từ PC-07
09:10:06  Client: ARP who-has 10.10.20.1? (retry)
09:10:07  Switch: RX CRC +12 trong khoảng đo
```

Ở ví dụ dựng này, capture client và gateway cho thấy **khác biệt giữa điểm gửi và điểm nhận**, còn switch báo CRC tăng. Có thể nghi đường access, nhưng vẫn phải xem chiều nào lỗi, counter gắn với port nào, liệu VLAN/ACL có chặn frame và capture đã đặt đúng interface hay chưa.

**Các bẫy quan trọng:**

- Packet capture ở host thường chỉ thấy gói **được NIC chuyển cho hệ điều hành**; frame FCS lỗi có thể đã bị bỏ.
- NIC offload (checksum/segmentation/receive aggregation) có thể làm packet capture nhìn khác lưu lượng thực trên dây; đừng kết luận lỗi checksum nếu chưa kiểm tra offload và vị trí capture.
- ARP Request không xuất hiện trong capture có thể vì **đã có neighbor cache** hoặc hệ thống dùng IPv6; không vội kết luận không có lưu lượng.
- Counter 0 có thể vì driver **không cung cấp** dữ liệu tương ứng; hãy kiểm tra switch đối diện.
- Gói SYN gửi mà không có SYN-ACK ở máy nguồn **không tự chứng minh** thiết bị đầu tiên sau máy nguồn chặn; đường đi và chiều về đều cần được kiểm chứng.

Nếu nghi lỗi trên dây, ưu tiên bộ đếm vật lý, thiết bị đo cáp/quang, switch log hoặc capture bằng thiết bị chuyên dụng có khả năng thu frame lỗi (nếu có). Không thu thập payload nhạy cảm vượt phạm vi được cấp phép.

## 14. Bảng phân biệt nhanh nguyên nhân theo dấu hiệu

| Dấu hiệu đã kiểm chứng | Vùng nên ưu tiên kiểm tra | Bằng chứng tiếp theo |
|---|---|---|
| Admin UP nhưng không carrier, switch đối diện down | Media/NIC/switch port, quang/cáp | Đầu nối, nguồn, module, port, log chuyển trạng thái |
| Carrier UP, speed thấp hơn dự kiến | Phần cứng hai đầu, autonegotiation, dây | Capability, speed/duplex, tình trạng từng cặp dây, baseline |
| CRC/FCS tăng theo thời gian ở một port | Chất lượng frame trên link tiếp giáp | Counter đầu đối diện, optic/cable tester, cổng đối chứng |
| RX drops tăng nhưng CRC ổn | Buffer/driver/CPU/QoS | Queue, CPU, NIC ring, switch discards |
| Link up, không nhận DHCP | VLAN/802.1X/NAC, DHCP/relay | Port VLAN, auth state, DHCP Discover/Offer, server log |
| ARP Request ra khỏi host nhưng gateway không thấy | Đường lớp 2, VLAN, filter, capture location | SPAN/capture tại switch/uplink, MAC learning, policy |
| ARP gateway tốt, TCP/443 timeout | Route/firewall/NAT/TCP hoặc đích | `ip route get`, capture SYN/SYN-ACK, firewall log |
| TCP/443 thành công, HTTP 503 | Proxy/backend/ứng dụng | Request ID, upstream health, server logs |
| Wi-Fi association nhưng retry cao, throughput kém | RF contention/interference, AP capacity | BSSID/channel, retry/airtime, so dây |
| Link flap đồng thời trên nhiều cổng | Switch, nguồn/PoE, uplink/thiết bị chung | Timeline switch/syslog, nguồn, uplink counters |

Bảng là **gợi ý để chọn phép thử đầu tiên**, không phải quy tắc “một triệu chứng chắc chắn chỉ có một nguyên nhân”.

## 15. Bài luyện tập có đáp án

**Bài 1.** Máy Windows báo `Status Up, LinkSpeed 1 Gbps`, không nhận IP và có `169.254.31.5`. Cần thay cáp ngay không?

*Gợi ý:* Chưa. Kiểm tra DHCP, VLAN, port authorization/NAC, IP configuration, log server/relay và đối chứng một máy/cổng khác; kiểm tra carrier và counter hai đầu. Chỉ thay phần cứng khi có dấu hiệu phù hợp hoặc phép thử đối chứng đã được cho phép.

**Bài 2.** `ethtool -S` cho thấy `rx_crc_errors` là 5000. Có thể nói liên kết đang hỏng không?

*Gợi ý:* Không chỉ từ giá trị tích lũy. Lấy mốc đo trước và sau trong khoảng lỗi, so counters đầu switch và thời điểm link flap. Nếu 5000 đã tồn tại nhiều tháng và không tăng, đó chưa phải chứng cứ lỗi hiện thời.

**Bài 3.** Switch access hiển thị port PC đang forwarding đúng VLAN, ping gateway bị timeout, nhưng ARP gateway trả lời đầy đủ. Có thể kết luận lỗi lớp 2 không?

*Gợi ý:* Chưa. ARP thành công là bằng chứng có trao đổi lớp 2 với gateway. ICMP Echo có thể bị lọc; cần kiểm tra route, ACL, TCP đúng dịch vụ, gateway policy và log. Lỗi chỉ ICMP không đồng nghĩa data plane hoàn toàn hỏng.

**Bài 4.** Laptop có signal Wi-Fi tốt, association ổn, `retry` cao trong giờ đông người. Hướng kiểm tra nào hợp lý?

*Gợi ý:* Channel congestion/interference, airtime utilization, BSSID/AP, band, tải, roaming và uplink AP; so với máy khác cùng AP và mạng dây, đo jitter/loss thực tế. Không tự động tăng công suất phát hay đổi channel ngay.

**Bài 5.** Port hiện đang `Up`, nhưng log báo ba lần `Down/Up` trùng thời gian cuộc gọi rớt. Nên thu gì trước khi can thiệp?

*Gợi ý:* Timestamp hai đầu, carrier changes, CRC/FCS, speed/duplex, log switch/NIC, quang/PoE nếu có và đối chứng một port khác. Lập giả thuyết về dây/đầu nối/port/NIC/nguồn và xác minh từng yếu tố có kiểm soát.

**Bài 6.** TCP handshake và TLS thành công, HTTP trả `504 Gateway Timeout`; NIC và switch không ghi lỗi link. Có nên đổi cáp để khắc phục?

*Gợi ý:* Không có cơ sở từ những dữ kiện đó. Xem proxy/gateway và upstream backend, timeout, DNS upstream, TCP giữa proxy và server, request ID và log ứng dụng. HTTP 504 xuất hiện tại một chặng đã xử lý HTTP; trạng thái cáp máy khách ít có giá trị chẩn đoán hơn log của chặng bị timeout.

## 16. Checklist hoàn tất chẩn đoán một liên kết

- [ ] Xác định nguồn/đích, người dùng ảnh hưởng, thời gian, loại Ethernet/Wi-Fi và cổng/SSID/BSSID.
- [ ] Phân biệt **admin**, **carrier/association**, **forwarding** và **end-to-end**.
- [ ] Ghi speed/duplex/autonegotiation hoặc chỉ báo Wi-Fi tương ứng và giới hạn của chúng.
- [ ] Thu counter theo **ít nhất hai thời điểm**; chú ý CRC/FCS, drops, carrier changes, retries.
- [ ] Đối chiếu **hai đầu liên kết** và uplink, trạng thái VLAN/STP/LACP/NAC khi có quyền.
- [ ] Xác minh IP, gateway, ARP/NDP và route đúng interface.
- [ ] Khi cần, thử TCP/UDP, TLS, HTTP của **dịch vụ thật**, không suy từ đèn link hay ping.
- [ ] So đối chứng cổng, máy, đường truyền, thời điểm và lưu lượng; thay đổi từng yếu tố theo quy trình.
- [ ] Ghi nhận vị trí capture, timestamp, log nguồn và giới hạn của mỗi phép đo.
- [ ] Kết luận có **bằng chứng**, nêu rõ điều chưa biết và phép thử hoặc xác minh sau sửa.

**Điểm cần nhớ:** “link up” chỉ là **một mảnh bằng chứng**. Chẩn đoán tốt phải nối ba câu hỏi: *liên kết có hình thành không*, *frame/gói tin có thực sự đi tới chặng kế tiếp không*, và *dịch vụ người dùng cần có hoàn tất không*. Đối chiếu trạng thái, bộ đếm và lưu lượng qua thời gian giúp tìm đúng chặng lỗi trước khi thực hiện bất kỳ thay đổi cấu hình nào.
