# Phân biệt lỗi NIC, driver, firmware và cổng switch

## 1. Vấn đề: “mất mạng” chưa cho biết thành phần nào hỏng

Một máy tính đang sử dụng mạng nội bộ bỗng mất kết nối, liên tục đứt rồi nối lại, hoặc chỉ truyền được vài Mbit/s dù đường Ethernet được thiết kế cho 1 Gbit/s. Những triệu chứng này có thể liên quan đến **NIC** (card giao tiếp mạng), **driver** (trình điều khiển trong hệ điều hành), **firmware** của NIC, **cổng switch**, hoặc thành phần vật lý đi kèm như dây đồng, đầu nối, module quang và patch panel.

Chúng rất dễ bị nhầm với nhau vì thường tạo ra thông báo giống nhau ở tầng ứng dụng: DNS timeout, TCP retransmission, VPN mất kết nối, HTTP không tải được. Trong module **NETWORK_TROUBLESHOOTING**, việc cần làm là xác định **phạm vi và cơ chế lỗi có bằng chứng**, sau đó đối chiếu số đo, log và các phép thử có kiểm soát, thay vì đoán rằng “card mạng lỗi” rồi cập nhật driver, thay cáp và cấu hình switch cùng một lúc.

**Mục tiêu học tập:** sau bài này, bạn có thể:

1. Phân biệt chức năng và ranh giới của NIC, driver, firmware, cổng switch và đường truyền vật lý.
2. Đọc đúng trạng thái link, tốc độ/duplex, bộ đếm lỗi, thông báo hệ điều hành và log switch.
3. Chọn phép thử đối chứng nhằm tách lỗi phần cứng NIC khỏi lỗi phần mềm driver/firmware và lỗi cổng switch.
4. Ghi kết luận theo mức độ chắc chắn, hạn chế thay đổi cấu hình khi chưa xác minh nguyên nhân.

Các lệnh trong bài chủ yếu để **quan sát**. Không chạy cập nhật firmware, rollback driver, shutdown/no shutdown cổng, đổi speed/duplex, reset NIC hoặc chuyển dây trên kết nối sản xuất nếu chưa được cho phép và chưa có kế hoạch kiểm soát tác động.

## 2. Hiểu ranh giới trách nhiệm của từng thành phần

~~~mermaid
flowchart LR
    A["Ứng dụng / TCP/IP stack"] --> B["Driver NIC trong hệ điều hành"]
    B --> C["NIC: MAC, PHY, bộ đệm, DMA"]
    C --> D["Cáp / đầu nối / module quang"]
    D --> E["Cổng switch: PHY, MAC, ASIC"]
    E --> F["Switch OS / firmware / chính sách cổng"]
    G["Firmware NIC"] -. "Điều khiển chức năng NIC" .-> C
~~~

| Thành phần | Vai trò | Các dạng lỗi thường gặp | Dấu hiệu cần quan sát |
| --- | --- | --- | --- |
| **NIC (phần cứng)** | Giao tiếp với bus hệ thống, truyền/nhận frame, thực hiện MAC/PHY và các cơ chế offload tùy dòng | PHY hỏng, bộ đệm/đường DMA lỗi, đầu nối lỗi, quá nhiệt, card mất kết nối với bus | Không được hệ điều hành phát hiện ổn định, lỗi thiết bị, link mất trên nhiều dây/cổng tốt, lỗi phần cứng lặp lại |
| **Driver NIC** | Kết nối hệ điều hành với thiết bị: khởi tạo, hàng đợi, interrupt, DMA, offload, báo link và bộ đếm | Không tương thích phiên bản OS, bug reset/hang, lỗi offload, xử lý interrupt sai, crash | Log kernel/driver, reset adapter, TX timeout, lỗi xuất hiện sau update driver, khác biệt theo OS/driver |
| **Firmware NIC** | Phần mềm chạy trên vi điều khiển/logic bên trong một số NIC, quản lý các chức năng do nhà sản xuất định nghĩa | Lỗi phiên bản, tương thích driver/firmware, reset khi tải lớn, lỗi link negotiation hoặc offload | Firmware-version, release notes, log quản lý/driver, sự cố lặp lại với phiên bản kết hợp cụ thể |
| **Cổng switch** | Kết thúc liên kết ở đầu bên kia, chuyển tiếp frame, áp chính sách port/VLAN/QoS/bảo mật | Cổng bị shutdown/err-disable, PHY hỏng, cấu hình speed/duplex/FEC khác kỳ vọng, lỗi forwarding, drop do policy | Trạng thái admin/oper, flap, counters, log cổng, cấu hình, kết quả khi đổi sang port đối chứng |
| **Môi trường truyền dẫn** | Cáp đồng, đầu RJ45, patch panel, SFP/optics, sợi quang và các kết nối giữa hai đầu | Cáp gập/đứt lõi, đầu bấm lỏng, nhiễu điện từ, optics không tương thích, suy hao quang, lệch cặp | CRC/FCS/symbol errors, link flap, lỗi phụ thuộc dây/module/tuyến, số đo quang nếu được hỗ trợ |

**Quan trọng:** lỗi “CRC trên switch” không đồng nghĩa với “switch hỏng”. Bộ đếm CRC/FCS thường tăng tại **phía nhận frame bị sai**, còn nguồn gây biến dạng có thể nằm ở đầu truyền, dây/cáp quang, module quang hoặc bộ thu của chính phía nhận. Tương tự, dòng log “driver reset” có thể do bug driver **hoặc** driver phải phục hồi sau lỗi phần cứng/firmware.

### 2.1. Phân biệt driver và firmware

Driver chạy dưới quyền quản lý của hệ điều hành (ví dụ trình điều khiển Windows hoặc module kernel Linux). Firmware thường chạy trong thiết bị; một số NIC lưu firmware bất biến, một số nạp firmware khi khởi tạo, một số có bộ nhớ cập nhật được. Driver và firmware phối hợp với nhau, nên **phiên bản tương thích** quan trọng hơn việc chỉ nhìn mỗi phiên bản mới hay cũ.

Ví dụ:

- Nếu driver mới xuất hiện lỗi trên cùng NIC, cùng firmware và cùng switch port, có **tương quan với thay đổi driver**, nhưng còn phải xem thay đổi cấu hình offload, chính sách hệ điều hành hoặc tải có xảy ra cùng lúc không.
- Nếu nhiều host dùng cùng model NIC/firmware gặp TX timeout ở tải lớn, còn bản firmware khác không tái hiện trong điều kiện tương đương, đây là **bằng chứng để điều tra firmware**. Chưa thể khẳng định nguyên nhân gốc nếu chưa kiểm tra release notes và xác minh có kiểm soát.
- Nếu switch cổng vật lý bị vô hiệu vì chính sách port-security, NIC và driver vẫn có thể hoàn toàn hoạt động đúng. “Link down” trong trường hợp này có thể là kết quả của chính sách switch, không phải lỗi điện tử.

### 2.2. Ranh giới vật lý không trùng hoàn toàn với tầng OSI

Một sự cố mang biểu hiện vật lý có thể phát sinh từ quyết định tầng trên: switch thực hiện bảo mật cổng, VLAN sai, QoS drop hoặc cấu hình STP. Ngược lại, lỗi vật lý khiến TCP retransmit, DNS timeout và TLS handshake thất bại. Hãy kiểm tra **sự kiện gốc gần thời điểm lỗi** và mối liên hệ giữa các tầng; không dùng sơ đồ tầng như một quy tắc tuyệt đối rằng lỗi chỉ nằm ở một lớp.

## 3. Bắt đầu bằng cách xác định phạm vi và mốc thời gian

Trước khi quan sát thiết bị, ghi lại:

- **Nguồn/đích và tác động:** máy nào, NIC nào, switch/cổng nào, kết nối tới dịch vụ nào; mất toàn bộ kết nối hay chỉ một ứng dụng?
- **Kiểu lỗi:** link luôn down, link chập chờn, link up nhưng không có frame, tốc độ thấp hơn kỳ vọng, lỗi xuất hiện chỉ khi tải hoặc sau khi sleep/wake?
- **Phạm vi:** một host, mọi host trên một switch, một module quang, một VLAN hay chỉ một tuyến cáp?
- **Thời điểm:** bắt đầu/kết thúc kèm múi giờ, chu kỳ flap, log sự kiện liên quan, bản cập nhật driver/firmware, thay switch hoặc bảo trì cáp gần nhất.
- **Đối chứng:** host tốt ở cổng kế bên, dây đã xác nhận hoạt động, bản driver/firmware đang chạy ổn định trên host tương đương.
- **Mức rủi ro:** liên kết có phục vụ máy chủ, uplink, lưu lượng dự phòng hoặc mạng sản xuất không? Các phép thử rút cáp/chuyển port có thể làm gián đoạn dịch vụ.

Ví dụ báo cáo ban đầu có giá trị:

> 09:12–09:27 (UTC+7), máy WS-17 dùng Ethernet liên tục mất link khoảng 2–4 lần/phút; switch SW-Access-02 cổng Gi1/0/12 ghi cùng số lần link down/up. Cùng thời điểm chỉ WS-17 bị mất kết nối; các máy khác trên switch ổn định. Chưa kết luận lỗi NIC hay switch port; đang thu thập counters và kiểm tra đường cáp.

Tránh ghi “driver hỏng” chỉ vì người dùng thấy biểu tượng mạng dấu chấm than. Biểu tượng đó có thể đại diện cho khả năng Internet, cấp IP hoặc truy cập dịch vụ; không trực tiếp định danh phần cứng lỗi.

## 4. Xác định triệu chứng thuộc nhóm nào

| Dấu hiệu | Nhóm cần ưu tiên | Điều chưa được chứng minh |
| --- | --- | --- |
| Hệ điều hành hoàn toàn không thấy NIC; thiết bị mất khỏi bus hoặc có lỗi PnP/PCIe | NIC/bus/nguồn, driver khởi tạo, firmware | Chưa thể nói card vật lý chết nếu driver chưa cài đúng hoặc thiết bị bị vô hiệu |
| NIC có mặt nhưng `operstate=DOWN` / “Media disconnected”; switch cũng báo link down | Đường vật lý, PHY hai đầu, port admin state, autoneg, power | Chưa xác định đầu nào hỏng |
| Link lên/xuống nhiều lần trên cả host và switch | Cáp/đầu nối, NIC PHY, switch PHY, optics, autoneg, EEE/power | Link flap là triệu chứng; không tự chỉ ra lỗi firmware |
| Link luôn up nhưng có CRC/FCS, symbol errors tại phía nhận | Chất lượng truyền vật lý, optics/cáp, transmitter/receiver, tốc độ/FEC/duplex | Không thể chỉ dựa counters của switch để quy lỗi switch |
| Link up, không có lỗi vật lý, nhưng host không nhận IP | DHCP/VLAN/port security/ACL/driver/hệ điều hành | Không mặc định là lỗi NIC |
| Sau cập nhật driver xuất hiện adapter reset/TX timeout | Driver, tương thích firmware, offload, NIC, workload | Mốc update tạo giả thuyết, không tự chứng minh quan hệ nhân quả |
| Port bị err-disable/bảo mật hoặc administratively down | Cấu hình/chính sách switch | Không có bằng chứng NIC hỏng nếu chưa kiểm thử phần còn lại |
| Tốc độ negotiated chỉ 100 Mbit/s thay vì 1 Gbit/s | Chất lượng cáp/cặp dây, khả năng hai đầu, cấu hình auto-negotiation | Không thể tự kết luận lỗi cáp nếu port bị giới hạn ở 100 Mbit/s |
| Tốc độ link đúng nhưng throughput kém khi tải | Counter discards, pause, CPU/interrupt, queue, congestion, offload, ứng dụng | Tốc độ link 1 Gbit/s không cam kết goodput 1 Gbit/s |

**Đọc “link up” đúng nghĩa:** PHY hai đầu đã thiết lập liên kết theo cơ chế của loại media đó. Nó **không chứng minh** frame đi qua đúng VLAN, DHCP hoạt động, DNS phân giải được hay TCP/443 kết nối thành công.

## 5. Thu số liệu phía máy chủ: Windows

> Các ví dụ dùng tên adapter `Ethernet` theo máy minh họa. Trên máy thật, trước tiên xác định tên và `InterfaceDescription` tương ứng; có thể có nhiều NIC vật lý, VLAN interface, bridge, NIC team hoặc adapter ảo.

### 5.1. Trạng thái, tốc độ và thông tin adapter

~~~powershell
# Các NIC vật lý mà Windows nhận diện
Get-NetAdapter -Physical |
    Format-Table Name, InterfaceDescription, Status, LinkSpeed -AutoSize

# Xem thông tin một adapter
Get-NetAdapter -Name "Ethernet" |
    Format-List Name, InterfaceDescription, Status, LinkSpeed, DriverInformation

# Xem cấu hình IP (để phân biệt link với lỗi cấp địa chỉ)
Get-NetIPConfiguration -InterfaceAlias "Ethernet"
~~~

`Status` và `LinkSpeed` giúp biết Windows nhận diện trạng thái đường truyền ra sao, còn `DriverInformation` (nếu driver cung cấp) có thể hiển thị thông tin phiên bản. LinkSpeed do hệ điều hành báo là **tốc độ liên kết danh nghĩa**, không phải tốc độ truyền dữ liệu thực tế.

Khi adapter không có trong `Get-NetAdapter`, không nên dừng ở “NIC bị cháy”. Kiểm tra thiết bị hệ thống/PnP, cài đặt firmware/BIOS/UEFI liên quan đến phần cứng và log nhận diện (theo phạm vi quyền truy cập).

### 5.2. Bộ đếm và nhật ký

~~~powershell
# Bộ đếm nhận/gửi, errors/discards nếu adapter hỗ trợ
Get-NetAdapterStatistics -Name "Ethernet" | Format-List *

# Thuộc tính trình điều khiển được công bố
Get-NetAdapterAdvancedProperty -Name "Ethernet" |
    Select-Object DisplayName, DisplayValue

# Liệt kê thiết bị mạng, trạng thái PnP
Get-PnpDevice -Class Net |
    Select-Object Status, FriendlyName, InstanceId

# Thông tin driver có thể kiểm tra độc lập qua WMI/CIM
Get-CimInstance Win32_PnPSignedDriver |
    Where-Object { $_.DeviceClass -eq 'NET' } |
    Select-Object DeviceName, DriverVersion, DriverDate, Manufacturer, InfName
~~~

Các counter có tên khác nhau tùy driver, NIC và phiên bản Windows. Không được hiểu trường không xuất hiện hoặc giá trị 0 là chắc chắn không có lỗi; có driver không công bố hoặc không hỗ trợ đủ bộ đếm.

Xem log **cùng cửa sổ thời gian lỗi**:

~~~powershell
# Xem sự kiện hệ thống trong 2 giờ gần nhất; lọc thủ công theo adapter/driver
Get-WinEvent -FilterHashtable @{
    LogName = 'System'
    StartTime = (Get-Date).AddHours(-2)
} | Select-Object TimeCreated, ProviderName, Id, LevelDisplayName, Message
~~~

Log hệ thống có thể khá dài, vì vậy khi vận hành nên lọc tiếp theo **ProviderName**, `Id` hoặc đoạn `Message` liên quan driver đã xác định. Ví dụ dòng “network link is disconnected”, “adapter reset”, “device could not start” cần đối chiếu với thời điểm trên switch và trạng thái phần cứng. Lỗi PnP (chẳng hạn thiết bị không khởi tạo) khác tình huống NIC nhận bình thường nhưng không nhận được DHCP.

**Không chạy vô điều kiện** `Disable-NetAdapter`, `Restart-NetAdapter` hoặc cài lại driver trong giai đoạn đo ban đầu: các thao tác này làm mất kết nối và có thể xóa dấu vết tạm thời.

## 6. Thu số liệu phía máy chủ: Linux

### 6.1. Xác định NIC vật lý và trạng thái

~~~bash
# Danh sách interface, trạng thái và địa chỉ
ip -br link
ip -br addr

# Xem trạng thái chi tiết của interface ví dụ
ip -d link show dev enp3s0

# Driver, phiên bản, firmware (nếu hỗ trợ) và bus-info
sudo ethtool -i enp3s0

# Tốc độ, duplex, autoneg và trạng thái link
sudo ethtool enp3s0
~~~

Ví dụ đầu ra **giả định**:

~~~text
Settings for enp3s0:
    Supported link modes:  100baseT/Full 1000baseT/Full
    Advertised link modes: 100baseT/Full 1000baseT/Full
    Speed: 1000Mb/s
    Duplex: Full
    Auto-negotiation: on
    Link detected: yes

driver: igb
version: ...
firmware-version: ...
bus-info: 0000:03:00.0
~~~

Ở một số NIC/driver, các trường `firmware-version`, `Speed` hoặc `Duplex` có thể trống, không hỗ trợ hoặc hiển thị giá trị chưa xác định. **Không coi giá trị trống là bằng chứng firmware lỗi**. Driver version phụ thuộc kernel và bản dựng hệ điều hành; để đánh giá tương thích cần đối chiếu với chính model, OS và tài liệu nhà sản xuất.

`ip link` có thể hiện `state UP` (trạng thái vận hành giao diện) và flag `LOWER_UP` (có tín hiệu tầng thấp) khác nhau; `UP` trong danh sách flag cũng có thể chỉ interface đang được bật về mặt quản trị. Phải xem đủ các trường và trạng thái link từ NIC/switch, tránh đồng nhất “admin up” với “cáp đang có tín hiệu”.

### 6.2. Counter lỗi và log driver/kernel

~~~bash
# Counter tổng hợp RX/TX; dùng cả mức chi tiết hơn nếu hệ điều hành hỗ trợ
ip -s -s link show dev enp3s0

# Counter riêng theo NIC/driver, tên trường phụ thuộc thiết bị
sudo ethtool -S enp3s0

# Log kernel gần đây liên quan interface/driver
journalctl -k --since "2 hours ago" |
    grep -Ei 'enp3s0|igb|link.*(down|up)|reset|timeout|firmware|pci'

# Kiểm tra phần cứng PCIe và driver gắn vào thiết bị
lspci -nnk
~~~

Ví dụ: `rx_crc_errors` tăng 120 đơn vị trong 5 phút và link flap đúng khoảng thời gian ứng dụng lỗi. Điều này làm **đường truyền vật lý** trở thành giả thuyết mạnh, nhưng vẫn phải so phía switch, kiểm tra cáp/optics và tốc độ negotiation để xác định điểm gây lỗi.

Các lệnh có thể không có sẵn hoặc cần quyền đọc phù hợp; trên một số hệ thống không dùng systemd, thay `journalctl` bằng cơ chế syslog/kern.log tương ứng. Không suy diễn đồng loạt từ tên counter do mỗi driver có cách đặt và cập nhật bộ đếm khác nhau.

### 6.3. Những thông số chuyên sâu khi nghi phần cứng/firmware

~~~bash
# Kiểm tra các tính năng offload hiện tại (đọc trạng thái)
sudo ethtool -k enp3s0

# Kiểm tra pause/flow-control được NIC hỗ trợ
sudo ethtool -a enp3s0

# Kiểm tra EEE nếu NIC và driver hỗ trợ
sudo ethtool --show-eee enp3s0

# Với module quang hỗ trợ Digital Optical Monitoring
sudo ethtool -m enp3s0
~~~

Kết quả `ethtool -m` chỉ có ý nghĩa khi module/driver công bố dữ liệu và cần diễn giải theo ngưỡng của model optics, loại sợi, tốc độ và thiết kế quang. Giá trị Rx optical power thấp có thể do sợi bẩn, suy hao, đầu nối, optics phía truyền hoặc phía nhận; không chứng minh ngay port switch hỏng.

Offload, pause, EEE, interrupt moderation và RSS có thể ảnh hưởng hiệu năng hoặc hành vi link tùy dòng thiết bị. **Xem trạng thái trước khi thay đổi.** Tắt tính năng chỉ để “thử” trên máy chủ sản xuất có thể thay đổi tải CPU, thông lượng, khả năng truyền và ảnh hưởng các workload khác.

## 7. Thu số liệu phía switch

Cần tiếp cận **cổng vật lý đúng** của host hoặc uplink đang bị ảnh hưởng. Dùng sơ đồ đấu nối, thông tin patch panel, LLDP/CDP nếu có và địa chỉ MAC/port mapping để xác nhận. Không mặc định tên cổng cũ trong ticket là chính xác sau các lần chuyển dây.

### 7.1. Đọc các tín hiệu cổng

| Thông tin cần lấy | Mục đích | Cách diễn giải |
| --- | --- | --- |
| Administrative state / operational state | Phân biệt cổng bị tắt quản trị với mất tín hiệu vật lý | “admin down” là lựa chọn cấu hình; “oper down” có thể do mất tín hiệu hoặc chính sách |
| Negotiated speed/duplex, auto-negotiation, FEC | Kiểm tra khả năng và cơ chế thương lượng hai đầu | Không tự ép speed/duplex khi chưa xác minh đúng loại media và ma trận tương thích |
| `link up/down` events, flap count | So thời gian mất link ở switch và NIC | Trùng thời điểm làm mạnh giả thuyết ở đường liên kết, chưa xác định đầu lỗi |
| CRC/FCS, alignment, symbol/input errors | Phát hiện frame hỏng khi nhận hoặc tín hiệu chất lượng thấp | Phải xem phía nhận, số tăng trong cửa sổ lỗi và counter hai đầu |
| RX/TX drops, discards, queue/buffer drops | Tìm dấu hiệu drop do tắc nghẽn, policy hoặc nguồn khác | Không mọi discard đều do cáp/NIC; cần xem lý do theo nền tảng |
| Port security, BPDU guard, err-disable, ACL | Xem có hành động bảo vệ/chính sách | Lỗi chính sách có thể làm cổng ngừng chuyển tiếp dù PHY vẫn hoạt động |
| Optical DOM: Tx/Rx power, nhiệt độ, bias, alarm | Điều tra module quang và sợi | Đối chiếu ngưỡng hợp lệ theo loại transceiver và khoảng cách |
| Switch log và thời điểm cấu hình | Liên hệ cổng với sự kiện và thay đổi | Kiểm tra log có cùng thời gian chuẩn với máy khách không |

### 7.2. Ví dụ lệnh switch dạng Cisco IOS

Các lệnh dưới đây là **ví dụ cú pháp đọc trạng thái** trên nhiều thiết bị kiểu Cisco IOS; lệnh thực tế phụ thuộc dòng thiết bị, phiên bản phần mềm và quyền truy cập. Không xem chúng là cú pháp chuẩn chung cho mọi switch:

~~~text
show interfaces status
show interfaces GigabitEthernet1/0/12
show interfaces GigabitEthernet1/0/12 counters errors
show running-config interface GigabitEthernet1/0/12
show logging
show mac address-table interface GigabitEthernet1/0/12
show interfaces transceiver detail
~~~

Một số thiết bị không có lệnh `counters errors` hoặc `transceiver detail`; trên thiết bị khác, trạng thái err-disable, DOM, FEC và port security nằm ở nhóm lệnh riêng. Hãy tra cứu tài liệu model để lấy đúng dữ liệu.

**Không chạy** `clear counters` trước khi ghi số gốc: thao tác này làm mất căn cứ đối chiếu thời gian. Nếu cần reset counter trong một phép thử kiểm soát, phải ghi giá trị trước và sau, phạm vi port và thời điểm chính xác, được người quản trị cho phép.

## 8. Đọc counters theo thời gian: mẫu đo quan trọng hơn số tuyệt đối

Một giá trị `CRC errors = 500` có thể tích lũy từ nhiều tuần trước. Để biết nó có liên quan sự cố hiện tại hay không, cần đo **chênh lệch theo thời gian**:

\[
\Delta E = E(t_2)-E(t_1),\qquad
r_E=\frac{\Delta E}{t_2-t_1}
\]

Trong đó `E` là bộ đếm lỗi; `r_E` có đơn vị lỗi/giây khi thời gian tính theo giây. Khi bộ đếm bị reset, wrap hoặc thay thiết bị, phép trừ đơn giản có thể không hợp lệ; ghi lại uptime và sự kiện reset.

Ví dụ giả định:

| Điểm quan sát | 10:00 | 10:05 | Chênh lệch |
| --- | ---: | ---: | ---: |
| NIC host: RX CRC (nếu được báo) | 2 | 3 | +1 |
| Switch port: RX CRC/FCS | 15 | 195 | +180 |
| Switch port: input discards | 3 | 3 | 0 |
| Số lần link down/up ở switch | 0 | 6 | +6 |

Dữ liệu trên cho thấy lỗi frame xuất hiện **ở phía switch nhận** và có link flap trong khoảng 5 phút. Nó gợi ý điều tra chiều **host → switch**, nhưng không xác định ngay cáp, module phát NIC, bộ thu switch hay cách NIC/driver thống kê. Cần kiểm chứng với dây/port đối chứng và log/counters.

Lưu ý bộ đếm từ host và switch **không nhất thiết cùng định nghĩa**: switch có thể đếm frame FCS sai tại PHY/MAC; NIC có thể bỏ frame hỏng trước khi driver thấy chúng; một số thiết bị gộp errors, drops, FEC corrections hoặc pause frame theo cách riêng. Không cộng các counter hai đầu như thể chúng cùng đo một sự kiện.

### 8.1. Các loại counter dễ bị hiểu nhầm

- **CRC/FCS errors:** frame nhận có kiểm tra lỗi không khớp; thường liên quan chất lượng tín hiệu/media/PHY hoặc transmitter, nhưng không đủ định danh thiết bị lỗi.
- **Symbol/PCS errors:** lỗi giải mã tín hiệu ở lớp vật lý hoặc mã hóa đường truyền, thường có giá trị khi kiểm tra media/FEC.
- **Discards/drops:** gói/frame bị loại bỏ có thể vì queue đầy, buffer, policy, oversubscription; không thể tự gán cho dây cáp.
- **Collisions / late collisions:** có ý nghĩa chủ yếu với Ethernet chia sẻ môi trường hoặc half-duplex cũ; trên mạng full-duplex hiện đại, không nên dùng riêng số này để kết luận “duplex mismatch” nếu chưa xác minh cấu hình và nền tảng.
- **TX timeout / reset:** thông điệp phía driver có thể chỉ đường truyền qua DMA/queue/firmware không tiến triển; cần so PCIe, kernel log, firmware, tải và counters.
- **FEC corrected/uncorrected:** tùy loại đường quang/tốc độ. Một số lỗi được FEC sửa **không tương đương** mất frame ở tầng MAC; tốc độ tăng và uncorrectable errors mới là dấu hiệu cần so với ngưỡng.

## 9. Quy trình phân biệt nguyên nhân bằng phép thử đối chứng

~~~mermaid
flowchart TD
    A["Ghi triệu chứng, thời gian, phạm vi và đường đấu nối"] --> B{"Hệ điều hành nhận diện NIC ổn định?"}
    B -->|Không| C["Kiểm tra PnP/PCIe, driver load, firmware, nguồn và phần cứng"]
    B -->|Có| D{"Host và switch cùng báo link up?"}
    D -->|Không hoặc flap| E["Đối chiếu admin/oper state, speed, dây/optics, PHY, log hai đầu"]
    D -->|Có| F["Đọc delta counters, IP/DHCP, VLAN, TCP và thử giao thức dịch vụ"]
    C --> G["Đổi một biến được phép, thử với thành phần đối chứng"]
    E --> G
    F --> G
    G --> H{"Triệu chứng di chuyển theo thành phần nào?"}
    H -->|Theo NIC/host| I["Điều tra NIC, driver/firmware và cấu hình host"]
    H -->|Theo port| J["Điều tra port, cấu hình switch, module/ASIC"]
    H -->|Theo dây/media| K["Điều tra cáp, đấu nối, optics"]
    H -->|Không rõ| L["Thu thêm log/capture/counters và đối chứng"]
    I --> M["Xác nhận giả thuyết, đo lại đúng phép thử"]
    J --> M
    K --> M
    L --> M
~~~

### Bước 1 — Đặt hai điểm quan sát cùng thời gian

Trên host thu trạng thái NIC, log driver và counter. Trên switch lấy **cùng cổng**: admin/oper, negotiated speed, flap, lỗi RX/TX, policy và log. Đồng bộ hoặc ghi độ lệch đồng hồ giữa hai hệ thống; nếu log host ở UTC và switch ở UTC+7 thì phải chuẩn hóa trước khi kết luận sự kiện xảy ra đồng thời.

Lưu số liệu trước và sau khoảng xảy ra lỗi. Nếu link down, dữ liệu ARP/DNS/HTTP chỉ phản ánh hậu quả tầng trên; ưu tiên phân tích chặng vật lý đang mất. Nếu link ổn định, tiếp tục xem VLAN, DHCP, IP/routing, TCP, TLS và HTTP để không quy nhầm về NIC.

### Bước 2 — Chọn phép thử chỉ thay một yếu tố

Khi được phép thao tác trên liên kết thử nghiệm hoặc trong khung bảo trì, sử dụng **đối chứng đã xác định hoạt động**:

| Phép thử | Giữ nguyên | Thay đổi một yếu tố | Quan sát giúp phân biệt |
| --- | --- | --- | --- |
| Thử cáp khác đạt chuẩn | NIC host, switch port, cấu hình | Dây/patch cord | Hết lỗi sau đổi dây củng cố giả thuyết dây/đầu nối; vẫn xem patch panel và độ ổn định |
| Chuyển sang switch port đối chứng cùng VLAN/policy | Host, NIC, cáp nếu cách đấu nối cho phép | Cổng switch | Lỗi bám cổng cũ gợi ý lỗi port/cấu hình/PHY; cần so policy, module và switch ASIC |
| Giữ cổng/dây nhưng dùng host/NIC khác có cấu hình tương đương | Switch port, đường cáp | NIC/host | Lỗi bám theo host gợi ý NIC/driver/firmware/OS; chưa tách riêng các thành phần đó |
| Cùng NIC, chạy môi trường OS/driver đã kiểm định | Cáp, switch port, hardware | Driver/OS theo thiết kế kiểm thử | Khác biệt gợi ý driver/OS/compatibility; lưu ý tải và offload phải tương đương |
| Cùng model NIC với bộ driver–firmware khác đã được hỗ trợ | Đường mạng, tải và phép thử | Bộ phiên bản trên máy thử tương đương | Nếu chỉ một tổ hợp lỗi, cần đối chiếu ma trận tương thích và release notes |
| Cắm module quang/cáp quang đã kiểm định đúng chuẩn | Thiết bị hai đầu và cấu hình | Một optics hoặc đoạn sợi cụ thể | Lỗi theo module/sợi giúp thu hẹp media; phải đảm bảo tương thích và an toàn thao tác |

**Nguyên tắc “một biến” có giới hạn:** chuyển một dây sang port khác có thể đồng thời thay VLAN, policy, speed, PoE, transceiver hoặc đường đi. Trước khi coi đây là phép thử phân biệt, kiểm tra hai port có cấu hình và điều kiện tương đương. Nếu không thể giữ điều kiện, ghi rõ những biến đã thay đổi.

### Bước 3 — Xác định lỗi “bám theo” đâu

- **Bám theo dây/tuyến:** lỗi xuất hiện khi dùng cùng cáp dù host và port thay đổi → ưu tiên điều tra media/đầu nối. Kiểm tra thêm patch panel, chiều dài, chuẩn cáp, module quang.
- **Bám theo cổng switch:** nhiều host/cáp tốt vẫn gặp lỗi trên cùng cổng; chuyển sang cổng đồng cấu hình thì hết → ưu tiên port PHY, cấu hình, ASIC, optics thuộc cổng đó.
- **Bám theo cùng NIC/host:** dùng nhiều cáp/port đã kiểm định mà lỗi vẫn tái hiện → kiểm tra NIC hardware, bus, driver, firmware, nguồn và OS.
- **Bám theo một phiên bản driver/firmware:** phần cứng và tải tương đương nhưng một bộ phiên bản gây lỗi → kiểm tra bug đã công bố, driver logs và ma trận tương thích trước khi sửa.

Kết quả “hết lỗi sau khi rút cắm lại” **không chứng minh** cáp đã hỏng: thao tác đó đồng thời khởi tạo lại PHY/autoneg, làm sạch trạng thái tạm, dịch chuyển đầu nối và thay đổi tải. Cần một phép thử độc lập để xác nhận.

## 10. Phân biệt NIC phần cứng với driver và firmware

Đây là phần khó nhất vì một triệu chứng như `TX queue timeout` có thể đến từ nhiều thành phần.

### 10.1. Khi nào nghi phần cứng NIC?

Các dấu hiệu làm giả thuyết phần cứng mạnh hơn:

- Hệ điều hành mất nhận diện card hoặc có lỗi bus/PCIe lặp lại dù driver hợp lệ.
- Card không thiết lập link với **nhiều cáp và port đã xác minh hoạt động**, trong khi một NIC khác dùng cùng đường thì bình thường.
- NIC tái hiện lỗi trong các môi trường OS/driver phù hợp khác nhau, cùng điều kiện thử, không có dấu hiệu cấu hình switch gây ra.
- Card quá nhiệt, có lỗi tự kiểm tra do nhà sản xuất cung cấp hoặc trạng thái thiết bị phần cứng không ổn định.

**Giới hạn:** khả năng hoạt động qua nhiều OS/driver là bằng chứng bổ sung, nhưng firmware chung vẫn có thể là yếu tố; nhiều card cùng model có thể cùng gặp bug. Hãy tránh gọi “NIC chết” nếu vẫn chưa loại trừ nguồn, cáp, bus và cấu hình.

### 10.2. Khi nào nghi driver?

- Lỗi xuất hiện ngay sau khi cập nhật driver, đặc biệt nếu log có dấu hiệu `driver reset`, `TX timeout` hoặc bugcheck liên quan driver.
- Máy dùng cùng model NIC và cùng firmware nhưng phiên bản driver khác có kết quả khác nhau trong điều kiện tương đương.
- Vấn đề gắn với một tính năng do driver quản lý (ví dụ offload hoặc interrupt handling), không xuất hiện khi chạy phép thử chuẩn hóa có thay đổi tính năng được cho phép.

Cần thu thập **phiên bản driver/OS**, model và revision NIC, log lỗi theo thời gian, tải, interrupt/CPU và cấu hình offload. Không dùng lời khuyên chung chung “cập nhật driver mới nhất”: bản mới có thể chưa được nhà sản xuất máy chủ/hypervisor phê duyệt cho firmware đang chạy.

### 10.3. Khi nào nghi firmware?

- Sự cố lặp lại trên model/firmware cụ thể, đặc biệt có log firmware hang/reset, lỗi queue hoặc known issue đã được nhà sản xuất ghi nhận.
- Tổ hợp driver–firmware nằm ngoài ma trận tương thích được hỗ trợ.
- Phép thử trên **thiết bị thử nghiệm tương đương** cho thấy tổ hợp phiên bản được hỗ trợ khác không tái hiện vấn đề dưới cùng tải/cấu hình.

Firmware NIC và firmware switch là hai thành phần khác nhau: cần xác định rõ **firmware của thiết bị nào**. Firmware switch có thể gây vấn đề trên một dòng port, uplink, FEC hoặc transceiver, còn firmware NIC điều khiển NIC của host. Cả hai cần xem release notes, bug ID nếu có và quy trình khôi phục.

**Đừng cập nhật firmware trực tiếp giữa một phiên điều tra đang đo:** cập nhật thường gián đoạn link và có thể không hoàn tác dễ dàng. Trước tiên thu bằng chứng và lập phương án thay đổi trên thiết bị hoặc cửa sổ bảo trì phù hợp.

## 11. Các tình huống thực tế và hướng suy luận

### Tình huống A — Link flap theo dây patch

**Triệu chứng:** một PC rớt mạng 5–10 lần mỗi giờ, cả Windows và switch ghi link down/up cùng thời điểm.

**Dữ liệu ví dụ:** switch port 1 ghi 12 lần link flap trong 30 phút; RX CRC tăng 60. Chạy với dây patch thay thế đã kiểm định, giữ nguyên PC và port trong một khoảng đo tương đương, không còn flap và CRC không tăng. Khi thử lại dây cũ trên kết nối thử nghiệm, lỗi tái hiện.

**Nhận định:** chứng cứ nghiêng về dây/đầu nối của đường kết nối. Cần kiểm tra độ dài, tình trạng đầu RJ45/patch panel và chất lượng cáp bằng thiết bị kiểm định nếu có. Chỉ một lần thay dây hết lỗi vẫn chưa đủ kết luận dứt khoát vì việc cắm lại cũng làm autoneg chạy lại.

### Tình huống B — Cổng switch bị vô hiệu bởi chính sách

**Triệu chứng:** nhân viên chuyển PC sang vị trí mới; hệ điều hành báo mất link và không vào được mọi ứng dụng.

**Dữ liệu ví dụ:** `Get-NetAdapter` thấy NIC hiện diện với driver hợp lệ. Switch ghi port `err-disabled` và sự kiện vi phạm port security; trên cổng thử nghiệm được cấp phép đúng cấu hình, cùng PC/NIC/cáp hoạt động.

**Nhận định:** bằng chứng hướng tới **chính sách hoặc cấu hình cổng switch**, chưa có dấu hiệu phần cứng NIC hỏng. Nhóm mạng cần xác nhận yêu cầu bảo mật và lý do vi phạm trước khi mở lại port theo quy trình; không tự bỏ port security để “thử”.

### Tình huống C — Lỗi xuất hiện sau cập nhật driver

**Triệu chứng:** máy chủ bắt đầu có TX timeout và các lần reset NIC khi chạy tải lớn sau bảo trì cuối tuần.

**Dữ liệu ví dụ:** trong cùng model/firmware, host A dùng driver phiên bản N có TX timeout và throughput giảm khi thử với tải chuẩn; host B với driver N−1 được nhà sản xuất hỗ trợ không tái hiện. Cổng switch hai host có tốc độ đúng, không có FCS lỗi; log kernel host A cho thấy driver reset trùng thời gian sự cố.

**Nhận định:** một **tương quan mạnh với tổ hợp driver N/firmware/workload** đã xuất hiện; cần kiểm tra lỗi đã biết và khác biệt cấu hình/offload. Trên hệ thống thử nghiệm, có thể kiểm định rollback theo kế hoạch được phép. Không đổi driver của máy chủ sản xuất trước khi có kiểm soát tác động và bằng chứng đủ mạnh.

### Tình huống D — Chỉ một cổng switch có lỗi receive

**Triệu chứng:** một host có kết nối 1 Gbit/s nhưng truyền lên switch chập chờn. Không có lỗi TCP tới mạng khác trên NIC dự phòng, nhưng cổng hiện tại tăng FCS lỗi.

**Dữ liệu ví dụ:** host và dây được kiểm định. Chuyển sang cổng đối chứng cùng VLAN/policy, lỗi biến mất. Đặt một host và dây khác đã xác minh vào cổng cũ, switch tiếp tục có FCS lỗi phía nhận. Thử nghiệm lặp lại trong thời gian tải tương đương.

**Nhận định:** giả thuyết lỗi tại **port/PHY, cấu hình liên quan hoặc thành phần optics của cổng switch** được củng cố. Cần kiểm tra log, nhiệt độ/DOM nếu là quang, cấu hình speed/FEC và thông tin phần cứng switch trước khi quyết định thay module hay chuyển cổng lâu dài.

### Tình huống E — Link up, không lỗi FCS, nhưng DNS/TCP thất bại

**Triệu chứng:** máy có link Ethernet 1 Gbit/s, không có flap/CRC, nhưng không mở được ứng dụng nội bộ.

**Dữ liệu ví dụ:** máy không nhận được IP qua DHCP; switch báo port ở VLAN guest thay vì VLAN doanh nghiệp. Khi kiểm tra chính sách, port được cấu hình sai cho nhu cầu truy cập.

**Nhận định:** **link vật lý bình thường trong phạm vi phép đo**; lỗi nằm ở chính sách/cấu hình mạng tầng trên. Không có cơ sở quy về NIC, driver hoặc firmware chỉ từ thông báo “mất mạng” của ứng dụng.

## 12. Bài thực hành: tự xây dựng phép thử để phân biệt nguyên nhân

### Bài tập 1 — Đọc số liệu hai đầu

Cho dữ liệu giả định trong 10 phút:

| Số đo | Máy host | Switch port |
| --- | --- | --- |
| Link flap | 8 lần | 8 lần |
| RX CRC/FCS | 0 | 240 |
| Link speed | 1000 Mbit/s | 1000 Mbit/s |
| Duplex | Full | Full |
| Driver log | Không có reset | Không áp dụng |

**Câu hỏi:** có được kết luận cổng switch hỏng không? Nên kiểm tra gì đầu tiên?

**Gợi ý:** chưa. Switch nhận frame lỗi có thể do dây, đầu nối, nguồn phát phía NIC, receiver của switch hoặc optics. Nên lấy baseline và delta counter, xác minh đúng port, kiểm tra đường dây/optics có kiểm soát, thử cáp tốt giữ nguyên host/port, rồi thử port tương đương. Xem log flap cùng thời điểm và khả năng lỗi do tiếp xúc.

### Bài tập 2 — Tách phần cứng khỏi phần mềm

Một máy Linux dùng NIC model X, firmware F, driver D1. Sau khi cập nhật kernel, TX timeout tăng khi chạy tải 40 Gbit/s. Trên host thử nghiệm cùng model, firmware F, driver D0 được hỗ trợ và không có lỗi. Hai kết nối không có CRC/FCS, link ổn định.

**Câu hỏi:** xác suất nghi vấn thiên về đâu? Cần bằng chứng gì trước khi thay đổi sản xuất?

**Gợi ý:** ưu tiên điều tra **tương thích driver/OS/firmware với workload và các tính năng offload**; chưa khẳng định NIC hardware tốt hay driver D1 lỗi tuyệt đối. Cần log kernel, bản driver/firmware, so cấu hình host, IRQ/CPU/queue, ma trận hỗ trợ; tái hiện cùng profile tải tại môi trường kiểm định. Nếu cần rollback/cập nhật, làm theo cửa sổ bảo trì được phê duyệt.

### Bài tập 3 — Chọn chiến lược khoanh vùng

Ba tình huống:

1. Chỉ một laptop không hiện adapter Ethernet trong hệ điều hành sau khi cập nhật bản dựng OS.
2. Hàng chục host cùng switch mất kết nối mỗi khi uplink quang flap.
3. Chỉ DNS nội bộ không phân giải được; Ethernet link ổn định, IP và gateway hợp lệ, TCP đến một số IP ngoài vẫn thành công.

**Hướng giải:** (1) ưu tiên PnP/driver load, bus và firmware/NIC; (2) tập trung uplink, optics, switch logs/counters, ranh giới hai đầu; (3) chuyển sang quy trình DNS/VPN/resolver, tránh tiếp tục thay NIC và cáp chỉ vì ứng dụng báo lỗi.

### Bài tập 4 — Viết phiếu điều tra có thể bàn giao

Dùng mẫu dưới đây cho một ca kiểm tra có quyền truy cập:

~~~text
Mã sự cố, tác động và phạm vi:
Khoảng thời gian (múi giờ), tần suất:
Host / NIC model / interface / MAC được phép ghi:
OS / kernel hoặc Windows build / driver version / firmware version:
Switch / tên port / media / đường patch panel:
Link admin/oper, speed, duplex, autoneg, FEC:
Host logs và trạng thái thiết bị:
Counter host lúc t1, t2; chênh lệch:
Counter switch lúc t1, t2; chênh lệch:
Event link flap và thời điểm hai đầu:
Loại media, optics DOM (nếu có), điều kiện thử:
Đối chứng (thiết bị, dây, cổng, tải, thời gian):
Biến được thay và kết quả:
Số liệu IP/DNS/TCP/TLS/HTTP nếu cần:
Điều đã quan sát trực tiếp:
Giả thuyết NIC / driver / firmware / port / media:
Giả thuyết nào đã bị bác bỏ, vì sao:
Điều chưa xác minh và phép thử phân biệt tiếp theo:
Người phụ trách, phương án thay đổi được phép:
Kết quả đo lại sau sửa và thời gian giám sát:
~~~

**Tiêu chí đạt:** người nhận ca có thể biết link đang down hay up, counter nào tăng **trong lúc lỗi**, thông báo driver và switch có trùng thời điểm không, phép thử đổi một biến nào đã chạy và bằng chứng đó cho phép kết luận đến mức nào. Nêu rõ khi quyền truy cập chưa đủ để chứng minh nguyên nhân.

## 13. Những sai lầm cần tránh

| Kết luận vội | Vì sao chưa đủ bằng chứng | Cách diễn giải đúng |
| --- | --- | --- |
| “Switch báo CRC tức switch hỏng.” | Switch là phía phát hiện frame lỗi; nguồn có thể ở đường truyền hoặc NIC | Xem chiều RX/TX, counters hai đầu, thử media/port/NIC có đối chứng |
| “Card vẫn hiện trong Device Manager nên hardware chắc chắn tốt.” | Card có thể nhận diện được nhưng PHY hoặc DMA lỗi | Kết hợp link, counters, log, phép thử host/NIC đối chứng |
| “Driver mới hơn luôn sửa được lỗi.” | Phiên bản có thể chưa tương thích firmware/OS | Kiểm tra ma trận hỗ trợ, release notes và phép thử chuẩn hóa |
| “Firmware cũ chắc chắn là nguyên nhân.” | Phiên bản chỉ là thông tin cấu hình, chưa chứng minh cơ chế lỗi | Đối chiếu known issues, log, workload và tổ hợp hỗ trợ |
| “1000Mb/s full-duplex nghĩa là network khỏe.” | Link lên chỉ chứng minh thương lượng tín hiệu, chưa chứng minh VLAN/DNS/TCP | Kiểm tra lỗi frame, drops, IP và giao thức dịch vụ |
| “Một NIC bị reset thì NIC hỏng phần cứng.” | Driver có thể tự reset để khôi phục lỗi phần mềm/firmware | Xem nguyên nhân log, bus, driver, firmware và tái hiện |
| “Port down thì cứ bật lại.” | Có thể do bảo mật, STP/err-disable hoặc sự cố vật lý | Xem nguyên nhân bị disable và policy trước thao tác |
| “Số CRC lớn chứng minh sự cố đang diễn ra.” | Counter có thể là tích lũy lịch sử | Chụp hai mốc, tính delta và đối chiếu thời gian lỗi |
| “Đổi dây xong hết lỗi thì chắc chắn cáp hỏng.” | Rút/cắm lại cũng reset link/autoneg và thay cơ học đầu nối | Thử lặp với dây đối chứng và kiểm tra đường patch |
| “Chạy speed/duplex cố định để hết lỗi.” | Ép sai có thể tạo mismatch, down link hoặc mất tính năng | Xem negotiated capabilities và cấu hình hỗ trợ hai đầu trước |
| “Driver log không báo lỗi nên không thể lỗi phần cứng.” | Có hỏng hóc bị lọc trước khi tới driver hoặc không được thiết bị báo | So counters switch/PHY, thử media/host và quan sát độc lập |

## 14. Quy tắc đưa ra kết luận và xác minh sau sửa

Có thể dùng ba mức:

- **Quan sát được:** “Trong 5 phút, switch port tăng 180 RX FCS errors, đồng thời có 6 lần link flap.”
- **Giả thuyết hợp lý:** “Chất lượng đường từ host đến cổng switch có vấn đề; cần tách cáp, transmitter NIC và receiver switch.”
- **Đã xác minh:** “Trong môi trường thử nghiệm đồng cấu hình, lỗi tái hiện với dây cũ trên hai cổng và biến mất với hai dây đã kiểm định khác; phép kiểm tra cáp xác nhận lỗi cặp dây.”

Khi một giả thuyết đủ mạnh và thay đổi được phê duyệt, **đo lại bằng đúng phép thử đã ghi**: trạng thái link, tốc độ, khoảng thời gian giám sát, delta errors, thời điểm log, thông lượng và tác động đến ứng dụng. Chỉ số link ổn định trong một phút chưa chứng minh lỗi từng xuất hiện mỗi vài giờ đã được loại bỏ; thời gian kiểm chứng cần phù hợp với chu kỳ triệu chứng và mức tác động.

**Ghi nhớ:** phân biệt NIC, driver, firmware và cổng switch là bài toán **phân tách nguyên nhân**. NIC/driver/firmware cùng nằm ở phía host nhưng có dấu hiệu và phép thử khác nhau; switch port là một đầu của cùng liên kết; dây và optics nằm giữa hai phía và có thể tạo triệu chứng giống lỗi thiết bị. Cách làm đáng tin cậy là thu số đo hai đầu cùng thời điểm, so delta counter, kiểm tra log, thay một yếu tố có đối chứng và chỉ kết luận đến mức dữ liệu chứng minh.
