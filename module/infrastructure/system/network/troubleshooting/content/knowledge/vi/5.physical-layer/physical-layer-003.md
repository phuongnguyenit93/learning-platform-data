# Kiểm tra tốc độ liên kết, duplex và thương lượng tự động

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **tốc độ liên kết vật lý (link speed)** với **thông lượng thực tế (throughput)** và hiểu vì sao link báo `up` vẫn có thể truyền kém.
- Đọc đúng ba trạng thái **speed**, **duplex**, **auto-negotiation** ở card mạng và cổng switch; so sánh hai đầu cùng một liên kết.
- Nhận biết dấu hiệu liên kết thương lượng xuống tốc độ thấp, **duplex mismatch**, link flap, lỗi tín hiệu/cáp/đầu nối và giới hạn của các bộ đếm.
- Thu thập dữ liệu trên Linux, Windows và switch, đối chiếu log với thời điểm lỗi, đo chênh lệch counter rồi kiểm chứng giả thuyết theo từng thay đổi.
- Lập báo cáo có thể bàn giao cho đội quản trị mạng hoặc phần cứng, tránh thay speed/duplex theo phỏng đoán.

Đây là bài thuộc chương **Liên kết vật lý** của mô-đun **NETWORK_TROUBLESHOOTING**. Trong quy trình tìm nguyên nhân từ triệu chứng tới DNS, IP, routing, TCP, TLS và HTTP, kiểm tra liên kết vật lý thường là bước sớm nếu thấy mất link, tốc độ giảm bất thường, lỗi truyền hoặc kết nối chập chờn. Một DNS timeout hay TCP retransmission có thể chỉ là *hệ quả* của link kém; nhưng không phải mọi TCP timeout đều do vật lý. Cần chứng cứ trước khi gán nguyên nhân.

## 1. Hiểu đúng những gì card mạng đang báo

Một kết nối Ethernet điểm-điểm thông thường có hai đầu:

```text
Máy chủ / máy trạm                          Switch
NIC (PHY và MAC)       <---- cáp ---->       Port (PHY và MAC)
Speed  : 1000 Mb/s                          Speed  : 1000 Mb/s
Duplex : Full                               Duplex : Full
Autoneg: On                                 Autoneg: On
Carrier: Up                                 Link   : Up
```

Khi chẩn đoán, đừng chỉ đọc một dòng `Link detected: yes`. Cần xác định **cổng vật lý nào nối với cổng nào**, cấu hình tại *cả hai đầu*, phương tiện truyền là đồng hay quang, và các bộ đếm lỗi có tăng trong khoảng xảy ra sự cố hay không.

### 1.1. Link speed là gì?

**Link speed** là tốc độ danh nghĩa được PHY thiết lập trên một liên kết, ví dụ 100 Mb/s, 1 Gb/s, 2,5 Gb/s, 10 Gb/s. Đây không phải tốc độ tải file chắc chắn đạt được. Thông lượng ứng dụng thấp hơn do overhead Ethernet/IP/TCP/TLS, đặc tính gói tin, tài nguyên CPU, nghẽn ở tầng khác và giới hạn phía xa.

Ví dụ:

| Dữ kiện | Diễn giải đúng |
| --- | --- |
| NIC báo `Speed: 1000Mb/s`. | Liên kết vật lý đang được báo ở 1 Gb/s; chưa biết băng thông tới Internet. |
| Chép file chỉ đạt khoảng 90 Mb/s và cả hai đầu báo link 100 Mb/s. | Link 100 Mb/s là ứng viên cần kiểm tra; phép đo chưa loại trừ các giới hạn khác. |
| NIC báo 1 Gb/s nhưng `curl` vẫn timeout. | Phải tiếp tục kiểm tra loss/error, routing, firewall, TCP/TLS/HTTP. |
| NIC 10 Gb/s, switch port 1 Gb/s. | Không thể có tốc độ 10 Gb/s trên đúng kết nối đó; tốc độ thực phụ thuộc chế độ hỗ trợ chung và cấu hình. |
| Interface VM báo 10 Gb/s. | Có thể chỉ là giá trị liên kết *ảo*, không phản ánh đường vật lý của hypervisor. |

Tốc độ hiển thị trên công cụ có thể là `Unknown!` hoặc không được driver hỗ trợ báo cáo. Khi đó chưa được suy ra link hỏng; hãy kiểm tra driver, cổng vật lý, telemetry của hypervisor/switch và phép đo thực tế.

### 1.2. Duplex: Half và Full

**Full duplex** cho phép gửi và nhận đồng thời trên kết nối điểm-điểm hiện đại, không sử dụng cơ chế phát hiện va chạm CSMA/CD như Ethernet half duplex truyền thống. **Half duplex** là chế độ cũ, chỉ cho truyền theo một hướng tại một thời điểm trên môi trường chia sẻ và có thể có collision.

| Chế độ | Đặc tính | Trong thực tế |
| --- | --- | --- |
| `Full` | Gửi và nhận đồng thời; không có collision Ethernet hợp lệ trong hoạt động full duplex thông thường. | Chế độ phổ biến của mạng Ethernet hiện đại. |
| `Half` | Phải tránh/giải quyết tranh chấp môi trường; có thể ghi nhận collisions. | Hệ thống Ethernet cũ ở tốc độ thấp; không phải chế độ mong muốn cho uplink hiện đại. |
| `Unknown` | Driver/API không cung cấp thông tin. | Cần kiểm tra từ điểm quan sát khác, chưa tự xem là half duplex. |

**Duplex mismatch** xảy ra khi hai đầu cùng một kết nối có trạng thái duplex không tương thích, ví dụ một đầu cưỡng ép `100/full`, đầu kia auto-negotiate và xác định `100/half`. Link đôi khi vẫn báo `up`, nhưng có thể xuất hiện mất gói, chậm dưới tải hai chiều, retransmission, lỗi FCS, late collisions ở phía half-duplex hoặc lỗi nhận ở phía còn lại. Những counter này **chỉ là dấu hiệu**, không độc lập chứng minh duplex mismatch.

> Một liên kết full duplex hoạt động đúng không có Ethernet collisions theo cơ chế half duplex. Nếu thấy số đếm collision trên cổng được cho là full duplex, cần xác minh ý nghĩa counter cụ thể, driver và trạng thái link thực tế; một số thiết bị giữ lại số liệu lịch sử hoặc báo counter khác chuẩn.

### 1.3. Auto-negotiation là gì?

**Auto-negotiation** (thương lượng tự động) giúp các đầu PHY truyền thông khả năng và chọn chế độ tương thích theo cơ chế của chuẩn đường truyền. Trên Ethernet đồng xoắn đôi, các thông số như tốc độ, duplex và một số khả năng PHY có thể được trao đổi tùy chuẩn. Từ khả năng chung, thiết bị chọn chế độ hoạt động, thường ưu tiên tốc độ và full duplex phù hợp.

Phân biệt ba loại dữ liệu:

- **Supported modes**: các chế độ phần cứng/driver hỗ trợ.
- **Advertised modes**: các chế độ phía này chủ động quảng bá cho đối tác thương lượng.
- **Link partner advertised modes**: các khả năng phía đối diện báo, nếu thiết bị/driver cung cấp được.
- **Active speed/duplex**: kết quả đang hoạt động. Danh sách quảng bá **không phải** kết quả đã thương lượng.

Ví dụ hai đầu có thể cùng hỗ trợ 1 Gb/s nhưng chỉ thương lượng 100 Mb/s khi một đầu giới hạn quảng bá, cáp không đáp ứng, cổng switch chỉ hỗ trợ 100 Mb/s hoặc thiết bị/PHY gặp lỗi. Không thể kết luận “cáp hỏng” chỉ từ mức speed.

Ở **1000BASE-T**, auto-negotiation còn được dùng để giải quyết vai trò master/slave cho PHY. Vì thế, trên kết nối đồng 1 Gb/s, thông thường phải để hai đầu thương lượng đúng chuẩn; ý tưởng “tắt autoneg để ép 1 Gb/s” có thể không được hỗ trợ hoặc làm link không lên. Các công nghệ quang, backplane, 10 Gb/s trở lên, Multi-Gig và mô-đun SFP/SFP+ có cách trao đổi/thiết lập khả năng khác nhau: đừng áp quy tắc dành cho 10/100BASE-T lên mọi loại cổng.

**Khuyến nghị thực hành:** duy trì auto-negotiation phù hợp khuyến nghị của nhà sản xuất ở cả hai đầu, đặc biệt trên Ethernet đồng phổ biến. Chỉ dùng chế độ cố định khi có yêu cầu rõ và cả hai thiết bị hỗ trợ tương thích, kèm kế hoạch kiểm chứng và khôi phục.

## 2. Dấu hiệu nào gợi ý lỗi ở liên kết?

| Triệu chứng | Dữ liệu cần kiểm tra | Giả thuyết cần phân biệt |
| --- | --- | --- |
| Interface `DOWN`, `NO-CARRIER`, switch `notconnect`. | Admin state, carrier, dây/cổng, transceiver, điện, loại media, log link up/down. | Cáp/đầu cắm, port bị tắt, PHY, SFP, nguồn thiết bị, mismatch về chế độ quang. |
| Tốc độ đang 100 Mb/s trong khi kỳ vọng 1 Gb/s. | Supported/advertised, peer advertised, cấu hình switch, cable pairs, speed hai đầu. | Cổng chỉ 100 Mb/s, dây/đôi dây hỏng, quảng bá giới hạn, PHY không tương thích. |
| Link 100 Mb/s, một đầu `Full`, đầu kia `Half`. | Duplex thực trên cả hai đầu, trạng thái autoneg, CRC/collision tăng dưới tải. | Duplex mismatch; cần xác minh cấu hình thay vì đổi tùy ý. |
| Link lên/xuống liên tục (flapping). | Số lần carrier change, sự kiện syslog, switch port log, nguồn, nhiệt, cáp/SFP. | Tiếp xúc kém, tín hiệu chập chờn, module quang, nguồn/PHY, EEE/driver hoặc port. |
| CRC/FCS errors tăng ở đầu nhận. | Deltas counter qua cùng khoảng thời gian, số byte/gói, trạng thái hai đầu, môi trường. | Lỗi tín hiệu/cáp/transceiver, nhiễu hoặc cấu hình PHY; không xác định điểm hỏng chỉ bằng một counter. |
| `RX dropped` hoặc `TX dropped` tăng, không có CRC. | Loại counter, queue/driver/buffer, congestion, policy, offload, switch drops. | Nghẽn/bộ đệm/driver hoặc chính sách; **không tự động** là lỗi vật lý. |
| Băng thông thấp nhưng speed/duplex đúng và counters sạch. | TCP retransmission, CPU, disk, RTT, congestion, MTU, ứng dụng, test hai chiều. | Giới hạn có thể ở IP/TCP/ứng dụng hoặc phần cứng phía khác. |

Tập trung vào **counter tăng trong lúc tái hiện**. Một switch đã chạy nhiều tháng có thể có vài lỗi FCS tồn tại từ sự kiện cũ. Một giá trị cộng dồn lớn mà không biết thời gian tăng và tổng lưu lượng chưa đủ để xác định lỗi hiện tại.

## 3. Quy trình đo đạc từ tổng quát đến cụ thể

### Bước 1 — Ghi ngữ cảnh và xác định đúng cặp cổng

Ghi máy khách/host, interface, IP, switch hostname/port, đường cáp/tủ mạng (nếu biết), VLAN/port mode, dịch vụ bị ảnh hưởng, thời điểm lỗi và múi giờ. Nếu có LLDP hoặc sơ đồ mạng đáng tin cậy, dùng để đối chiếu peer; kiểm tra nhãn vật lý nếu cần.

Một server có nhiều NIC/bond/LACP có thể đi qua interface khác với interface bạn đang kiểm tra. Với VM, container hoặc overlay network, cần lần ngược từ interface ảo ra uplink vật lý. Kết quả `eth0` bên trong container có thể không đại diện link của switch.

Trước khi rút dây hay đổi module, lưu cấu hình và bằng chứng ban đầu. Việc tháo/cắm sẽ làm gián đoạn kết nối và có thể phá mất trạng thái lỗi ngắt quãng đang cần quan sát.

### Bước 2 — Xem link và thông số thương lượng ở đầu máy

**Linux**, thay `enp3s0` bằng interface thực tế:

```bash
date --iso-8601=seconds
ip -br link show dev enp3s0
sudo ethtool enp3s0
```

Một ví dụ rút gọn của `ethtool`:

```text
Settings for enp3s0:
    Supported link modes:   10baseT/Half 10baseT/Full
                            100baseT/Half 100baseT/Full
                            1000baseT/Full
    Advertised link modes:  10baseT/Full 100baseT/Full
                            1000baseT/Full
    Link partner advertised link modes: 100baseT/Full 1000baseT/Full
    Speed: 1000Mb/s
    Duplex: Full
    Auto-negotiation: on
    Link detected: yes
```

Ý nghĩa: tại thời điểm chạy, driver báo link `up` ở 1 Gb/s full duplex và auto-negotiation bật. Không thể từ ví dụ này kết luận không có lỗi cáp hoặc lỗi gói khi tải cao. Một vài driver có thể không xuất `Link partner advertised` hoặc thiếu một số trường.

Cách đọc theo thứ tự:

1. `Link detected` và interface `UP/LOWER_UP`: link/cổng có carrier tại thời điểm đo không?
2. `Speed` và `Duplex`: kết quả hiện tại có khớp kỳ vọng và peer không?
3. `Auto-negotiation`: bật/tắt; thiết bị có giới hạn advertised modes không?
4. `Supported/Advertised/Link partner advertised`: tại sao không chọn mode kỳ vọng?
5. Đối chiếu **đầu switch** và log liên kết trong cùng khoảng thời gian.

Linux cũng có thể xem tốc độ và duplex qua sysfs trong một số driver, nhưng `ethtool` thường cung cấp bức tranh đầy đủ hơn. Giá trị `Unknown!` hoặc trường không hỗ trợ cần được ghi rõ.

**Windows PowerShell**:

```powershell
Get-Date -Format o
Get-NetAdapter | Format-Table Name, Status, LinkSpeed, InterfaceDescription -AutoSize
Get-NetAdapter -Name "Ethernet" | Format-List Name, Status, LinkSpeed, MediaConnectionState
Get-NetAdapterAdvancedProperty -Name "Ethernet"
```

`Get-NetAdapter` hiển thị link speed và trạng thái theo driver. `Get-NetAdapterAdvancedProperty` liệt kê thuộc tính cấu hình nâng cao mà driver công bố; tên như “Speed & Duplex” hoặc “Auto Negotiation” **tùy hãng**, có thể không tồn tại hoặc không phản ánh trạng thái đang thương lượng. Vì vậy cần kết hợp công cụ NIC của hãng và trạng thái switch khi cần xác minh.

Trên switch, cú pháp phụ thuộc Cisco/Arista/Juniper/HPE/MikroTik hoặc thiết bị khác. Các câu hỏi cần trả lời bằng lệnh tương đương `show interface status` / `show interface detail` là:

- Port có ở trạng thái **administratively down** hay operational down/up?
- Media là copper, fiber hay DAC; supported/configured/operational speed, duplex và autoneg là gì?
- Port thực nối với NIC nào; có ghi nhận link transitions/flaps không?
- Input/output counters: FCS/CRC, alignment errors, collisions, late collisions, drops, pause frames, lỗi PHY/FEC (nếu có) thay đổi ra sao?
- Có policy port, lỗi transceiver, bảo vệ cổng, power/PoE hoặc thay đổi cấu hình gần đây không?

Không sao chép một mẫu cấu hình của hãng này sang hãng khác: lệnh và ý nghĩa counter có thể khác.

### Bước 3 — Đo counter lỗi tại cả hai đầu theo thời gian

**Linux**:

```bash
date --iso-8601=seconds
ip -s link show dev enp3s0
sudo ethtool -S enp3s0
```

Đợi tới khi có lưu lượng hợp lệ hoặc tái hiện lỗi có kiểm soát rồi chạy lại **cùng lệnh** với timestamp. `ethtool -S` là thống kê do driver/NIC cung cấp, tên counter không chuẩn hóa; đừng mặc định mọi máy đều có `rx_crc_errors`, `rx_fcs_errors`, `link_down_events` hoặc `tx_late_collisions`. Nếu thiết bị không cung cấp counter, ghi nhận hạn chế và quan sát ở switch.

**Windows PowerShell**:

```powershell
Get-Date -Format o
Get-NetAdapterStatistics -Name "Ethernet"
```

Thống kê Windows cũng phụ thuộc driver và có thể chỉ có packet/error tổng hợp. Để đối chiếu nguyên nhân PHY, ưu tiên counter port switch và công cụ chẩn đoán của hãng NIC.

Ví dụ hai lần chụp số đếm trên cổng switch trong 5 phút:

| Counter | 10:00:00 | 10:05:00 | Chênh lệch |
| --- | ---: | ---: | ---: |
| RX packets | 1.200.000 | 1.650.000 | +450.000 |
| RX FCS/CRC errors | 120 | 870 | +750 |
| Link transitions | 4 | 6 | +2 |
| RX dropped | 11 | 11 | 0 |

Ở đây CRC tăng **750 lỗi trong 450.000 gói nhận** (~0,167% nếu định nghĩa bộ đếm tương thích), đồng thời có hai lần đổi trạng thái link. Cần kiểm tra cáp, đầu nối, module, PHY, log và cổng đối diện đúng cửa sổ 10:00–10:05. Chưa thể biết lỗi nằm tại sợi cáp hay port nào chỉ bằng các số này.

**Công thức tham khảo**:

```text
delta_errors = errors_t2 - errors_t1
delta_rx_packets = packets_t2 - packets_t1
observed_error_ratio = delta_errors / delta_rx_packets
```

Chỉ tính khi hai counter không bị reset/wrap và cùng định nghĩa, khoảng đo có lưu lượng. Các thiết bị khác nhau có thể tính số frame lỗi khác với tổng RX packet; tỉ lệ chỉ có tính định hướng. Ghi thêm uptime và sự kiện reset counter để tránh phép trừ âm hoặc so sai chu kỳ.

### Bước 4 — Kiểm tra nguyên nhân phần cứng/môi trường theo phương tiện

**Với cáp đồng xoắn đôi (10/100/1000BASE-T và các biến thể phù hợp):**

- Xác minh đúng loại cable/connector theo tiêu chuẩn của tốc độ và chiều dài đoạn cáp, đầu RJ45 không lỏng, dây không gập hoặc bị ép, patch panel/ổ cắm đúng pair.
- 1000BASE-T sử dụng cả bốn cặp dây để hoạt động đúng; một số lỗi cặp dây có thể khiến liên kết chỉ lên ở 100 Mb/s hoặc mất link. **Đây là giả thuyết**, không phải bằng chứng trực tiếp từ speed 100 Mb/s.
- Dùng cable tester hoặc TDR nếu thiết bị hỗ trợ và người vận hành có quyền. Kết quả TDR phụ thuộc thiết bị, trạng thái cổng, chiều dài và loại cáp; cần đọc hướng dẫn hãng.
- Nếu có phép thay thế an toàn, đổi **một sợi patch cord đã kiểm chứng** trước khi đổi nhiều thành phần khác. Ghi kết quả trước/sau, kiểm tra cả đầu switch.

**Với cáp quang, SFP/SFP+/QSFP hoặc DAC:**

- Kiểm tra hai đầu có tương thích loại module, bước sóng, khoảng cách, loại sợi, đầu connector, encoding/FEC và yêu cầu speed hay không. Không xem mọi loại cổng quang là cùng cơ chế autoneg như Ethernet đồng.
- Dùng DOM/DDM của transceiver nếu hỗ trợ để xem **RX optical power**, TX power, nhiệt độ, điện áp và cảnh báo; so với ngưỡng của chính module/thiết bị. Không áp một ngưỡng dBm cho tất cả module.
- Quan sát lỗi FEC corrected/uncorrected, PCS, block errors hoặc link flap trên link tốc độ cao khi có hỗ trợ. Lỗi corrected tăng có thể phản ánh chất lượng tín hiệu cần theo dõi; uncorrectable errors tăng là dấu hiệu nghiêm trọng hơn, nhưng ý nghĩa tùy PHY/FEC.
- Kiểm tra đầu nối quang theo quy trình an toàn. **Không nhìn trực tiếp vào đầu sợi quang hoặc cổng quang**; chỉ người được huấn luyện mới vệ sinh và xử lý module, với dụng cụ phù hợp.

**Với thiết bị dùng PoE:** thiếu nguồn hoặc power budget có thể làm access point/camera restart khiến link flap. Kiểm tra log PoE và nguồn tại switch, thay vì chỉ xem speed/duplex. Phân biệt trạng thái mất điện của thiết bị đích với lỗi đàm phán PHY.

### Bước 5 — So sánh bằng thử nghiệm một biến

Ví dụ kiểm tra nghi ngờ cáp lỗi:

1. Ghi baseline ở hai đầu: `100Mb/s Full, autoneg on`, danh sách advertised, CRC delta, link transition và thời gian.
2. Xác nhận switch port hỗ trợ 1 Gb/s và NIC quảng bá 1 Gb/s. Nếu switch chỉ hỗ trợ 100 Mb/s, không có lý do đổ lỗi cho cáp.
3. Trong cửa sổ thay thế được phép, **chỉ đổi sợi patch cord** bằng cáp đã kiểm chứng, giữ nguyên NIC, port switch, driver và cấu hình.
4. Đọc lại speed/duplex/autoneg ở cả hai đầu; đo CRC delta trong khoảng có tải tương đương.
5. Nếu link lên 1 Gb/s và lỗi giảm đáng kể, cáp/đầu nối cũ là ứng viên mạnh. Để khẳng định, cần kiểm tra cáp bằng tester hoặc đối chứng bổ sung; việc tháo/cắm cũng có thể khắc phục tiếp xúc tạm thời.
6. Nếu không thay đổi, quay lại trạng thái được chấp thuận và tiếp tục kiểm tra port, module, đầu nối, quảng bá, cáp âm tường hoặc PHY. Không tự thử đổi nhiều thành phần cùng lúc.

**Không nên** lần lượt tắt autoneg, ép 100/full, đổi driver và thay switch trong một lần đo. Nếu kết quả cải thiện, sẽ không biết thay đổi nào tạo khác biệt; đồng thời ép duplex có thể tạo mismatch mới.

## 4. Phân tích trường hợp: tự động thương lượng xuống 100 Mb/s

### 4.1. Triệu chứng

Một máy làm việc có NIC 1 Gb/s truy cập ứng dụng nội bộ bình thường nhưng sao chép file lớn chỉ khoảng 80–95 Mb/s. Người dùng nghĩ “mạng WAN nghẽn”. Trạng thái đo được:

```text
Client NIC:
  Supported   : 10/100/1000 Mb/s
  Advertised  : 10/100/1000 Mb/s
  Link        : Up
  Active      : 100 Mb/s Full
  Autoneg     : On

Switch port:
  Hardware    : 10/100/1000 Mb/s
  Admin       : Auto
  Operational : 100 Mb/s Full
```

Dữ liệu này cho biết **link vật lý hiện chạy ở 100 Mb/s** dù hai đầu có khả năng tới 1 Gb/s. Nó không cho biết lý do đã chọn 100 Mb/s.

### 4.2. Điều tra hợp lý

- Xác nhận đúng cổng switch nối NIC, không nhầm port VoIP phone, docking station hoặc adapter USB ở giữa.
- Xem switch/NIC có thực sự quảng bá 1000BASE-T ở thời điểm đó không; một thiết bị trung gian có thể chỉ hỗ trợ 100 Mb/s.
- Xem CRC/FCS, link flap và log thương lượng; đối chiếu sự kiện sau khi cắm lại dây hoặc thiết bị được thay.
- Kiểm tra cable pair bằng tester/diagnostics có thẩm quyền, thay một patch cord đã biết tốt trong khoảng được phép; giữ nguyên phần còn lại.
- Nếu vẫn 100 Mb/s, kiểm tra patch panel/đường âm tường, port peer, driver/firmware và yêu cầu PHY. Đối chiếu ở hai đầu.

**Không kết luận vội:** “Cứ nhìn thấy speed 100 Mb/s là dây lỗi”. Một cổng 100 Mb/s, adapter USB chỉ hỗ trợ 100 Mb/s hoặc advertised modes bị giới hạn đều có thể cho kết quả tương tự.

## 5. Phân tích trường hợp: duplex mismatch và TCP chậm

### 5.1. Triệu chứng

Một liên kết cũ 100 Mb/s đi qua thiết bị legacy. Máy chủ được cấu hình cố định `100 Mb/s Full`, switch để `Auto`. Một số chế độ auto-negotiation 10/100 có thể nhận tốc độ từ tín hiệu nhưng không xác định duplex từ đầu kia đã tắt thương lượng, dẫn đến phía auto chọn **Half**. Kết quả giả định:

```text
Host NIC       : 100 Mb/s Full, autoneg off
Switch port    : 100 Mb/s Half, autoneg on
Observed       : Link up, throughput kém dưới tải hai chiều
Possible signs : late collisions ở đầu Half; FCS/receive errors hoặc retransmission
```

Ở đây đã thấy **duplex không khớp trực tiếp ở hai đầu**; cần giải quyết bằng cấu hình tương thích được phê duyệt, đồng thời đo counter sau khi sửa. Đừng chỉ tăng TCP receive buffer hoặc mở firewall để xử lý triệu chứng.

### 5.2. Cách chứng minh và khắc phục theo quy trình

1. Ghi cấu hình và trạng thái **thực tế** ở cả hai đầu, cả advertised modes nếu có.
2. Đo counter cùng khoảng tải: collision/late collision, CRC/FCS, dropped, TCP retransmission; lưu timestamp.
3. Xác minh loại PHY và chế độ tương thích được cả hai bên hỗ trợ. Với liên kết 10/100 phổ biến, ưu tiên hai đầu auto-negotiate khi tương thích; nếu buộc dùng chế độ cố định với thiết bị legacy, phải cấu hình *phù hợp ở cả hai đầu* theo tài liệu hãng.
4. Thực hiện thay đổi được duyệt trong khoảng bảo trì, ghi rollback. Sau đó kiểm tra lại **speed, duplex, autoneg và counter delta**, không chỉ nhìn “link up”.
5. Thử lưu lượng hai chiều trong phạm vi cho phép; so mức lỗi và độ trễ/TCP retransmission trước–sau.

**Lưu ý:** những ví dụ cấu hình ép 100/full không được sao chép trực tiếp sang link 1000BASE-T, Multi-Gig hay quang. Chuẩn PHY và khả năng của thiết bị quyết định cách cấu hình hợp lệ.

## 6. Phân tích trường hợp: link 1 Gb/s Full nhưng vẫn chập chờn

Một máy chủ báo `1000Mb/s Full`, nhưng ứng dụng thỉnh thoảng timeout, switch ghi `link down/up` nhiều lần vào 15:12–15:15 và CRC tăng nhanh. Điều này gợi ý **sự ổn định vật lý** là nhánh điều tra đáng ưu tiên, dù speed/duplex hiển thị đúng tại thời điểm đọc.

Thu thập:

- Cả hai phía có cùng thời điểm link flap không? Timestamp đã chuẩn hóa về UTC và có lệch đồng hồ không?
- Counter FCS/CRC, carrier, PCS/FEC và log PHY của cổng nào tăng? Có link reset ở peer?
- Media đồng/quang, nhiệt, nguồn, driver/firmware, EEE/Power Saving (nếu dùng), gần đây có rút dây/di chuyển cáp không?
- Lỗi chỉ xuất hiện khi tải cao hay cả lúc nhàn? Nếu tải cao, có pause frames/drops thay vì FCS không?
- Có failover LACP/bond không? Một đường thành viên có thể hỏng dù interface logic vẫn `up`.

Chỉ khi có dữ kiện tương quan mới tiến hành thay cáp/module hoặc chuyển port theo quy trình. Nếu chỉ có timeout HTTP nhưng cả hai đầu liên kết ổn định, counters không tăng lỗi, việc đào sâu DNS/IP/TCP/TLS/HTTP hợp lý hơn việc thay dây ngẫu nhiên.

## 7. Những điểm dễ nhầm khi giải thích số liệu

### 7.1. Full duplex không bảo đảm không nghẽn

Một link `1000Mb/s Full` vẫn có thể bị quá tải, queue drops, microburst hoặc congestion ở switch/router khác. **Duplex đúng** chỉ loại bớt một kiểu bất tương thích; nó không chứng minh mọi gói đều được xử lý thành công.

### 7.2. CRC/FCS không phải lúc nào cũng do dây

FCS là cơ chế kiểm tra toàn vẹn khung. Lỗi FCS ở đầu nhận có thể liên quan tín hiệu, cáp, module hoặc phần cứng gửi/nhận; PHY/driver và thiết bị trung gian có cách thống kê khác nhau. Hãy so hai đầu, xem tốc độ tăng theo thời gian và tiến hành một phép thử phần cứng phù hợp trước khi kết luận.

### 7.3. Discard/drop không đồng nghĩa lỗi vật lý

Drops có thể do queue đầy, VLAN/policy, bộ đệm, driver, traffic shaping hoặc oversubscription. Nếu CRC sạch nhưng `RX dropped` tăng, cần xem nguyên nhân discard tại điểm đó và chuyển nhánh điều tra nếu phù hợp.

### 7.4. Collision là khái niệm của half-duplex Ethernet

Trong Ethernet switched full duplex hoạt động bình thường không có cơ chế collision CSMA/CD. Một bộ đếm `collisions` lịch sử hoặc thiết bị báo khác chuẩn cần được kiểm chứng. **Late collisions** trên link half-duplex hoặc không khớp duplex là tín hiệu quan trọng, nhưng vẫn phải xác minh trạng thái hai đầu.

### 7.5. Lỗi chỉ xuất hiện trên liên kết tốc độ cao

Với quang/DAC và 10/25/40/100 Gb/s, cấu hình/khả năng **FEC**, module, cáp, DOM và chuẩn port có thể quan trọng hơn cặp khái niệm half/full. Không phải mọi tốc độ đều có lựa chọn half duplex hoặc cùng thủ tục auto-negotiation; đọc khả năng PHY và log của hãng.

### 7.6. LACP/bond có nhiều liên kết vật lý

Bond `bond0` có thể vẫn hoạt động khi một thành viên bị down hoặc hạ tốc độ. Kiểm tra từng NIC member và switch peer, phân biệt tổng băng thông logic với speed từng port. Không dùng thông số của bond để kết luận mọi đường vật lý đều tốt.

## 8. Mẫu biên bản kiểm tra liên kết

Lưu thông tin ở dạng có thể đối chiếu log và nhờ nhóm khác kiểm tra. Ví dụ minh họa dưới đây **không phải kết quả đo thật**:

```yaml
incident_id: NET-20261208-023
symptom: "Sao chép file chậm và có lúc mất kết nối"
impact: "Một máy trạm ở tầng 3; đang xác minh các nguồn khác"
time_window:
  from: "2026-12-08T10:00:00+07:00"
  to: "2026-12-08T10:05:00+07:00"
  clock_sync: "chưa xác minh"
source:
  device: "client-lab-01"
  interface: "enp3s0"
  ip: "192.0.2.10"
  media: "1000BASE-T qua đường cáp đồng"
peer:
  device: "access-switch-03"
  port: "Gi1/0/12"
  identity_confirmed_by: "LLDP và nhãn cáp"
  administrative_state: "up"
client_link:
  carrier: "up"
  speed_mbps: 100
  duplex: "full"
  autoneg: "on"
  advertised: ["100baseT/Full", "1000baseT/Full"]
switch_link:
  operational_speed_mbps: 100
  operational_duplex: "full"
  autoneg: "on"
  supported_speed_mbps: [10, 100, 1000]
counter_window:
  rx_packets_delta: 450000
  rx_fcs_errors_delta: 750
  link_transitions_delta: 2
hypothesis: "Đường cáp/đầu nối hoặc PHY không ổn định; chưa xác định điểm hỏng"
tests_done:
  - "Đọc ethtool ở client và trạng thái switch trong cùng thời điểm"
  - "Đo chênh lệch counter 5 phút, chưa thay đổi cấu hình"
unknowns:
  - "Chưa kiểm tra cable pairs bằng tester"
  - "Chưa thử patch cord tốt đã xác minh"
next_action: "Đối chiếu port và kiểm tra cáp có kiểm soát trong cửa sổ bảo trì"
configuration_changes: "Không"
```

Địa chỉ `192.0.2.10` thuộc dải dành cho tài liệu. Trong sự cố thật, thêm đường dẫn bằng chứng có phân quyền, đầu ra công cụ đã che dữ liệu nhạy cảm, và **người chịu trách nhiệm** bước tiếp theo. Dữ liệu về link speed, lỗi FCS và địa chỉ đầu bên kia giúp nhóm phụ trách cáp/switch tiếp nhận mà không cần đoán.

## 9. Checklist thực hành hiện trường

1. **Khoanh vùng:** xác định triệu chứng và phạm vi ảnh hưởng; không mặc định mọi lỗi DNS/TCP là do dây.
2. **Xác định peer:** đúng host NIC, switch port, patch panel, media; với VM/bond kiểm tra đường vật lý thực.
3. **Đọc ở hai đầu:** admin/oper state, speed, duplex, autoneg, supported/advertised, khi nào thay đổi.
4. **Đọc counters theo cửa sổ thời gian:** CRC/FCS, collisions, late collisions, link transitions, drops và PHY/FEC khi có; xem *delta*, không chỉ số lũy kế.
5. **Tìm thay đổi hoặc điều kiện môi trường:** cáp, module, thiết bị mới, nguồn/PoE, firmware, nhiệt, transceiver, bảo trì gần đây.
6. **Thử một yếu tố:** đổi patch cord/tín hiệu hoặc cấu hình phù hợp chỉ khi có quyền và có thể phục hồi; đo trước–sau, tránh thay hàng loạt.
7. **Kiểm chứng dịch vụ:** link `up` đúng speed/duplex và counters ổn định *chưa đủ*; xác nhận ứng dụng, TCP/TLS/HTTP từ nguồn bị ảnh hưởng hoạt động lại.
8. **Bàn giao hoặc kết thúc:** ghi bằng chứng, điểm chưa rõ, kết quả đối chứng, thông tin người nhận và hành động tiếp theo.

## 10. Bài tập tự kiểm tra

**Tình huống A.** NIC hỗ trợ 1 Gb/s, switch hỗ trợ 1 Gb/s, cả hai `Auto`, nhưng liên kết thực là `100Mb/s Full`. Hãy nêu ba khả năng cần kiểm tra, hai nguồn dữ liệu giúp phân biệt và một phép thử thay đổi một yếu tố.

**Gợi ý đáp án:** Kiểm tra advertised mode ở NIC/switch, cáp/đầu cắm/patch panel và PHY/adapter trung gian. Đọc `ethtool` cùng trạng thái port switch; nếu hai đầu thật sự quảng bá 1 Gb/s, thử thay duy nhất patch cord bằng cáp đã kiểm chứng trong cửa sổ được phép, rồi đo lại speed và counters. Không ép 1 Gb/s tự phát.

**Tình huống B.** Cổng host `100/full autoneg off`, switch `100/half autoneg on`. Lúc truyền dữ liệu hai chiều, switch tăng late collisions, ứng dụng chậm.

**Gợi ý đáp án:** Đây là bằng chứng trực tiếp về trạng thái duplex không tương thích; cần cấu hình tương thích tại hai đầu theo khả năng thiết bị và thay đổi có kiểm soát. Sau sửa, kiểm chứng duplex hai đầu, số lỗi tăng thêm và độ ổn định TCP. Không chỉ tăng timeout HTTP.

**Tình huống C.** Switch báo `10 Gb/s Full`, không có FCS error tăng, nhưng HTTP 503 xuất hiện trên một API duy nhất. Có nên thay SFP ngay?

**Gợi ý đáp án:** Chưa. Không có bằng chứng mới chỉ ra lỗi liên kết ở cùng thời điểm; phải đối chiếu HTTP status, request ID, gateway/backend, các nguồn khác, routing và TCP/TLS. Chỉ điều tra sâu quang/SFP khi có link flap, DOM/FEC bất thường, lỗi tại port hoặc bằng chứng mới phù hợp.

**Tình huống D.** Một counter FCS trên switch đã là 20.000 nhưng không đổi sau 15 phút có lưu lượng; có thể kết luận lỗi vật lý đang diễn ra không?

**Gợi ý đáp án:** Không. Counter có thể là lịch sử. Cần delta theo thời gian, lưu lượng và sự kiện cùng cửa sổ; kiểm tra log, carrier changes, peer counters và một thử nghiệm phù hợp trước khi quy nguyên nhân.

## Ghi nhớ

**Link up ≠ link khỏe; speed danh nghĩa ≠ thông lượng ứng dụng; một counter lỗi ≠ kết luận nguyên nhân.** Trong quy trình chẩn đoán, hãy xác nhận đúng hai đầu liên kết, đọc speed/duplex/autoneg và khả năng thương lượng, đo các lỗi thực sự đang tăng, rồi kiểm chứng từng giả thuyết bằng một thay đổi có kiểm soát. Khi lớp vật lý đã có đủ bằng chứng hoạt động ổn định, tiếp tục điều tra DNS, IP/routing, TCP, TLS hoặc HTTP thay vì thay phần cứng theo phỏng đoán.
