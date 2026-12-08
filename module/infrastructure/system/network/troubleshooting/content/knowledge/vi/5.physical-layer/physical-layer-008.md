# Đổi cáp hoặc cổng có kiểm soát và so sánh bộ đếm trước sau

Một đường mạng chập chờn có thể khiến người dùng gặp timeout, truyền file chậm hoặc kết nối TCP thường xuyên truyền lại gói. Nhưng các triệu chứng này **không đủ để kết luận cáp hay cổng switch bị hỏng**: nguyên nhân cũng có thể là nghẽn hàng đợi, cấu hình VLAN, lỗi NIC, định tuyến, firewall hoặc ứng dụng. Một cách kiểm tra liên kết vật lý có giá trị là thu thập **bộ đếm (interface counters) trước thay đổi**, chỉ thay **một yếu tố** — cáp hoặc cổng — rồi so sánh tốc độ phát sinh lỗi trong điều kiện tương đương.

Bài thuộc chương **Liên kết vật lý** của học phần **NETWORK_TROUBLESHOOTING**. Phương pháp xuyên suốt là xác định triệu chứng, phạm vi ảnh hưởng và đường đi gói tin; quan sát DNS, IP, routing, TCP, TLS, HTTP nếu cần; phối hợp công cụ, log và số liệu cổng để **khoanh vùng nguyên nhân bằng bằng chứng**, không đổi cấu hình hoặc phần cứng theo phỏng đoán.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Mô tả link vật lý gồm những thành phần nào, từ NIC, dây nhảy, ổ cắm/patch panel đến transceiver và switch port.
2. Nhận biết các bộ đếm quan trọng: link flap, FCS/CRC, symbol/code errors, alignment, input/output errors, discards, collisions, drops và thông số quang.
3. Thu thập snapshot có **timestamp, interface identity, đơn vị đo và cửa sổ quan sát**; tính chênh lệch và chuẩn hóa theo số gói/thời gian để tránh kết luận sai từ bộ đếm tích lũy.
4. Thiết kế phép đổi **một cáp** hoặc **một cổng** theo phương pháp có đối chứng, có điều kiện hoàn nguyên, ghi rõ các cấu hình phải tương đương.
5. Đọc kết quả trước/sau cùng các bộ đếm ở **hai đầu link**, phân biệt vấn đề tín hiệu với nghẽn hoặc lỗi tầng cao hơn.
6. Viết báo cáo sự cố có phép đo và xác minh phục hồi phù hợp với tải, thời gian và các nhóm người dùng từng bị ảnh hưởng.

## 2. Nhìn đúng phạm vi của một liên kết vật lý

### 2.1. “Sợi cáp” trong hệ thống thực có thể là cả một chuỗi

Với Ethernet đồng qua tòa nhà, đường kết nối có thể là:

~~~text
Host NIC
  |
Dây nhảy tại máy
  |
Ổ cắm / keystone
  |
Cáp âm tường / bó cáp
  |
Patch panel
  |
Dây nhảy tại tủ mạng
  |
Switch port
~~~

Với quang:

~~~text
Switch A -- Transceiver A -- Jumper/quang phân phối -- Transceiver B -- Switch B
~~~

Do đó:

- Thay **dây nhảy ở đầu tủ** chỉ kiểm tra một đoạn. Nếu lỗi ở cáp âm tường, patch panel, đầu nối hoặc NIC thì có thể vẫn còn lỗi.
- “Đổi cổng” có thể đồng thời thay **PHY/ASIC, module quang, cấu hình port, tuyến cáp hoặc điểm nối** nếu không kiểm soát. Càng thay nhiều yếu tố cùng lúc, kết quả càng khó quy nguyên nhân.
- Bộ đếm của một cổng switch nhìn thấy **một đoạn liên kết gần nó**. Nếu hai thiết bị cách nhau qua nhiều switch, cần tách từng link; counters ở cổng cuối không xác định mọi chặng trung gian.
- Một ứng dụng đi qua nhiều link; điều tra link vật lý chỉ là một phần của quy trình từ tầng vật lý đến DNS/IP/routing/TCP/TLS/HTTP.

### 2.2. Chọn đúng liên kết để đo

Giả sử máy `client-01` cắm vào switch `SW-A`, interface `Gi1/0/12`, còn server nằm ở mạng khác. Nếu chỉ client-01 lỗi và switch ghi nhận FCS tăng tại `Gi1/0/12`, ta có **đầu mối** để kiểm tra link client–SW-A. Nếu nhiều máy trên các port khác nhau cùng lỗi và FCS không tăng, cần nghĩ đến uplink, congestion, nguồn điện, route hoặc dịch vụ chung.

Tạo một bản đồ nhỏ trước khi can thiệp:

| Trường | Giá trị minh họa | Cần xác minh từ đâu |
| --- | --- | --- |
| Host / NIC | `client-01 / eno1` | Host inventory, `ip link`, LLDP nếu có |
| Switch / port | `SW-A / Gi1/0/12` | LLDP/CDP, MAC table, cáp/nhãn tủ |
| Hai đầu link | NIC đồng ↔ switch đồng | Thiết bị, nhãn dây, sơ đồ patch |
| Speed/duplex | 1 Gbit/s, full-duplex, auto-negotiation | Status ở cả hai đầu |
| VLAN và policy | Access VLAN 120, 802.1X | Running configuration / quyền quản trị |
| Mức tải bình thường | 20–80 Mbit/s | Telemetry interface |
| Dấu hiệu lỗi | FCS nhận tăng và link flap | Counter, syslog/kernel log |
| Thời điểm | `2026-12-08T02:00:00Z` | Đồng hồ đã đồng bộ |

`Gi1/0/12` là ví dụ tên cổng thường gặp trên một số dòng switch, không phải tên chuẩn của mọi thiết bị. Cần xác nhận **đúng port vật lý** bằng LLDP, MAC table và nhãn thực địa; đổi nhầm port của hệ thống khác có thể gây sự cố mới.

## 3. Hiểu bộ đếm trước khi đọc số

Bộ đếm trên NIC/switch thường là giá trị **tích lũy từ lần reset hoặc khởi động của bộ đếm**, không phải lỗi của phút hiện tại. Tên, định nghĩa và điểm ghi nhận thay đổi theo hệ điều hành, NIC driver, dòng switch và nhà sản xuất. Luôn kiểm tra tài liệu thiết bị khi gán ý nghĩa cho chỉ số cụ thể.

| Nhóm số liệu | Dấu hiệu | Có thể gợi ý | Điều không nên suy diễn |
| --- | --- | --- | --- |
| **Link state / flaps** | `up/down`, link transitions, carrier lost | Đứt quãng vật lý, nguồn, transceiver, autoneg, thiết bị restart | Không tự chỉ ra cáp hay port nào lỗi |
| **FCS/CRC errors** | Frame nhận với frame check sequence không hợp lệ | Lỗi tín hiệu vật lý, đầu nối, PHY, nhiễu, duplex (trong bối cảnh phù hợp) | Không kết luận ngay “cáp hỏng” chỉ vì CRC tăng |
| **Symbol/code/PCS errors** | Mã đường truyền hoặc symbol không hợp lệ | Chất lượng liên kết, quang, PHY/transceiver | Ý nghĩa và khả năng hiển thị tùy tốc độ/driver |
| **Alignment / frame errors** | Frame không đúng quy cách ở một số mode | Lỗi tín hiệu/duplex ở công nghệ cũ, format bất thường | Không mặc định mọi NIC full-duplex đều có counter này |
| **Input errors / rx_errors** | Tổng hợp lỗi nhận theo định nghĩa thiết bị | Có vấn đề ở đường nhận/adapter | Có thể bao gồm nhiều nhóm lỗi; tránh cộng chồng với CRC |
| **Output errors / tx_errors** | Lỗi truyền từ phía cổng | NIC/PHY/driver, truyền frame thất bại | Không đồng nghĩa lỗi CRC ở phía nhận |
| **Discards / drops** | Frame bị bỏ mà không nhất thiết sai bit | Nghẽn queue, thiếu buffer, policer, storm control, policy | Không mặc định là do cáp |
| **Collisions / late collisions** | Va chạm (môi trường half-duplex cũ) | Mismatch duplex hoặc mạng dùng half-duplex | Với Ethernet switched full-duplex hiện đại, collision không phải cơ chế bình thường |
| **Overrun / missed packets** | Phía nhận không xử lý kịp tốc độ đến | Driver, queue/ring, CPU hoặc NIC saturation | Không tự chứng minh dây dẫn suy hao |
| **Optical DOM** | Rx/Tx power, temperature, voltage, bias current | Biên độ công suất quang, transceiver hoặc sợi/đầu nối | Không có một ngưỡng dBm dùng chung cho mọi optic |

**FCS/CRC lỗi ở bên nhận:** một frame bị hỏng thường được phát hiện tại **receiver**. Vì vậy nếu `SW-A` có `input CRC` tăng, hãy kiểm tra tín hiệu truyền **từ đầu bên kia sang SW-A**, gồm transmitter, đường cáp/đầu nối và receiver của SW-A. Không khẳng định đầu phát hỏng; cả hai phía và môi trường truyền đều có thể tạo ra lỗi.

**Discards khác errors:** có thể có `ifInDiscards` tăng khi buffer không đủ hoặc chính sách loại frame, trong khi `ifInErrors` không tăng. Với tình huống ấy, đổi cáp thường không phải giả thuyết ưu tiên. Ngược lại, FCS tăng cùng link flap ở mức tải thấp là dấu hiệu phù hợp hơn với vấn đề tín hiệu/link.

**Một counter có thể thuộc nhóm tổng hợp:** `rx_errors`, `input errors` và `CRC` có thể chồng lấn theo cách nhà sản xuất báo cáo. Không cộng tất cả thành “tổng lỗi” rồi tuyên bố tăng gấp ba; dùng cùng một chỉ số nhất quán trước/sau.

## 4. Xây dựng phép đo trước/sau đúng cách

### 4.1. Thu thập một “snapshot” đủ bối cảnh

Mỗi snapshot nên có:

- Timestamp có múi giờ, ví dụ UTC ISO 8601; đồng bộ đồng hồ giữa host, switch, NMS và log.
- Thiết bị, tên interface, VLAN/LAG membership, speed, duplex, autoneg, trạng thái link và uptime interface.
- Bộ đếm **RX/TX packets**, RX/TX bytes, CRC/FCS, input/output errors, discards và flaps ở **hai đầu**.
- Băng thông, packets/s, queue drops, CPU nếu có; thêm optical Rx/Tx power cho cổng quang.
- Phiên bản driver/firmware, module quang, thay đổi cấu hình, syslog và sự kiện PoE/LACP/STP nếu chúng liên quan.
- Lỗi người dùng quan sát được: packet loss đầu-cuối, retransmission TCP, thời gian thực hiện thao tác, các mã lỗi của ứng dụng.

Không so sánh trực tiếp một **snapshot trước** với một **snapshot sau** rồi nói “lỗi giảm” chỉ vì bộ đếm sau thấp hơn: có thể port mới có counter chưa tích lũy hoặc port vừa reset.

### 4.2. Đo chênh lệch trong từng cửa sổ

Với cùng một counter tăng đơn điệu giữa hai lần đọc không bị reset:

`delta_errors = errors(t1) - errors(t0)`

`delta_packets = rx_packets(t1) - rx_packets(t0)`

`error_rate_ppm = delta_errors / delta_packets × 1.000.000`

`errors_per_minute = delta_errors / số_phút_đo`

Trong đó `ppm` là số frame lỗi trên một triệu frame **nhận**; đảm bảo tử số và mẫu số cùng hướng và tương thích về định nghĩa (ví dụ RX FCS với RX frames). Khi traffic thấp, mẫu nhỏ có thể tạo tỉ lệ biến động rất lớn; kèm số lượng thô để người đọc đánh giá.

Ví dụ giả định về **cùng một link** với hai cửa sổ 15 phút, traffic tương đương:

| Chỉ số | Trước thay đổi (15 phút) | Sau thay đổi (15 phút) |
| --- | ---: | ---: |
| RX frames trong cửa sổ | 1.200.000 | 1.300.000 |
| FCS errors phát sinh | 960 | 4 |
| FCS trên triệu RX frames | 800 ppm | khoảng 3,08 ppm |
| FCS errors/phút | 64 | khoảng 0,27 |
| Link flaps trong cửa sổ | 3 | 0 |
| Tải nhận trung bình | khoảng 45 Mbit/s | khoảng 48 Mbit/s |

Tính toán:

~~~text
Trước: 960 / 1.200.000 × 1.000.000 = 800 ppm
Sau:      4 / 1.300.000 × 1.000.000 ≈ 3,08 ppm
Mức giảm tương đối ≈ (800 - 3,08) / 800 × 100% ≈ 99,62%
~~~

**Diễn giải đúng:** trong mẫu giả định, lỗi FCS giảm rất mạnh dưới lưu lượng gần tương đương. Điều này **ủng hộ** giả thuyết thành phần vừa thay có liên quan. Để xác nhận khắc phục, cần lặp quan sát đủ dài, kiểm tra link flap, các chỉ số khác và trải nghiệm người dùng. Nếu lỗi vốn xảy ra hai lần một ngày, 15 phút không đủ chứng minh lỗi đã hết.

### 4.3. Các bẫy số liệu thường gặp

1. **Counter reset hoặc wraparound.** Thay port, reboot switch, restart driver hay clear counters có thể làm số giảm; lúc này `errors(t1) - errors(t0)` âm là **dữ liệu không cùng epoch**, không phải “số lỗi âm”. Ghi uptime, `ifCounterDiscontinuityTime` nếu có, thiết lập baseline mới sau reset.
2. **Hai cửa sổ khác tải.** Trước đo lúc link đầy 90%, sau đo lúc gần như không có traffic thì giảm errors tuyệt đối không thuyết phục. So cả packets/s, Mbps, loại traffic và ppm; nếu lỗi phụ thuộc tải, tái kiểm tra ở mức tải từng gây lỗi trong điều kiện được phép.
3. **Counter có độ phân giải/cập nhật khác nhau.** NMS poll mỗi 5 phút và CLI đọc tức thời có thể lệch timestamp; chọn cửa sổ đủ dài và dùng cùng nguồn metric hoặc ghi sai lệch.
4. **Port khác không cùng lịch sử.** Khi chuyển từ port A sang port B, đừng lấy số FCS tích lũy của A trừ cho số của B. Với từng port, đo `delta` trong từng khoảng riêng trước/sau; lưu danh tính port.
5. **Error counter nằm bên nhận.** Có lỗi chỉ ghi ở switch, không ở NIC đầu bên kia; so RX ở cả hai đầu và liên hệ chiều truyền có thể hỏng.
6. **Không cộng counter trùng nghĩa.** `ifInErrors` và CRC cụ thể có thể bao gồm nhau; đừng cộng chúng làm mẫu số hay tổng lỗi không có căn cứ.
7. **Không đánh đồng mọi counter với vật lý.** Drops do congestion và policy vẫn cần điều tra queue/buffer, không giải quyết bằng thay cáp.

Nếu không có lượng RX frames đáng tin cậy, ít nhất so **lỗi/phút cùng tải**, ghi hạn chế. Không làm phép chia cho 0 packet; khi không có traffic đủ lớn, dữ liệu chưa đủ để kiểm định.

## 5. Công cụ đo thực tế ở host và switch

Lệnh chỉ mang tính minh họa; dùng trên thiết bị được phép và tra cú pháp theo OS, driver, firmware. Các lệnh đọc/giám sát không được coi là hành động thay đổi cấu hình. Trước can thiệp vật lý cần xác định chính xác interface để tránh làm rớt link khác.

### 5.1. Linux: trạng thái, tốc độ, counter, log

~~~bash
# Xem interface và địa chỉ, xác nhận tên thực tế.
ip -br link

# Bộ đếm RX/TX tổng quát của interface (ví dụ eno1).
ip -s link show dev eno1

# Thông tin link, speed, duplex và autoneg nếu driver hỗ trợ.
ethtool eno1

# Bộ đếm chi tiết, tên trường phụ thuộc NIC/driver.
ethtool -S eno1

# Log kernel trong khung giờ cần tra (tùy hệ thống và quyền).
journalctl -k --since '2026-12-08 08:00:00' \
  --until '2026-12-08 09:00:00'
~~~

Các mục hay gặp trong `ethtool -S`: `rx_crc_errors`, `rx_errors`, `rx_dropped`, `tx_errors`, `rx_missed_errors`, `link_down_events`. Không có một bộ tên thống nhất trên mọi driver; có NIC thống kê theo queue hoặc counter aggregate riêng. Khi không thấy một trường, **không kết luận số lỗi bằng 0**.

`ip -s link` hữu ích để lấy RX/TX bytes, packets, errors, dropped. `ethtool eno1` kiểm tra link detected, supported/advertised modes, speed, duplex. Nếu 1 Gbit/s full duplex bị thương lượng xuống 100 Mbit/s, hãy ghi lại điều kiện cáp/port, autoneg và log; không thay `speed`/`duplex` bằng tay như một bước điều tra mặc định vì có thể gây mismatch và làm sự cố nặng hơn.

Nếu nghi cổng quang và driver hỗ trợ đọc EEPROM/DOM:

~~~bash
ethtool -m enp2s0
~~~

Đọc công suất quang trong bối cảnh thông số transceiver cụ thể (bước sóng, loại sợi, khoảng cách, ngưỡng cảnh báo). Không lấy một ngưỡng `-10 dBm` làm chuẩn chung. Cáp quang multimode, singlemode và optics khác nhau có link budget khác nhau.

### 5.2. Switch: tìm đúng port và các counters liên quan

Ví dụ cú pháp **kiểu Cisco IOS**, cần điều chỉnh theo thiết bị thật:

~~~text
show interfaces status
show interfaces GigabitEthernet1/0/12
show interfaces GigabitEthernet1/0/12 counters errors
show logging
show interfaces description
show lldp neighbors detail
~~~

Trên một số nền tảng, các lệnh hoặc counter tương tự có tên khác; khi thiết bị có lệnh transceiver diagnostics, đọc Rx/Tx optical power và mức alarm của đúng module. Cần đối chiếu port LAG, VLAN, LLDP neighbor và thay đổi trạng thái liên kết trong syslog.

Quan sát đặc biệt:

- `CRC/input errors` tăng trên switch ở **hướng RX từ host**.
- `output drops` tăng trong khi FCS ổn định: có thể queue congestion hoặc QoS, cần số liệu queue/utilization trước khi quy cáp.
- `interface resets/carrier transitions` tăng: tra thời điểm xảy ra và log hai đầu.
- `late collisions` trên công nghệ half-duplex cũ: kiểm tra autoneg/duplex mismatch. Full-duplex bình thường không dùng cơ chế collision.
- `link down` đồng thời với sự kiện PoE power cycling hoặc thiết bị restart: nguồn điện và thiết bị đầu xa cũng cần điều tra.

**Tránh tự ý chạy lệnh xóa bộ đếm** (ví dụ `clear counters`) chỉ để đo “cho dễ”: có thể phá dữ liệu NMS/các nhóm đang điều tra. Ưu tiên lưu snapshot t0/t1 và tính delta. Nếu quy trình cho phép reset counter, ghi rõ thời điểm và tác động trước khi thực hiện.

### 5.3. NMS/SNMP và giám sát dài hạn

Một NMS có thể thu thập:

- `ifOperStatus` và lần chuyển trạng thái, tốc độ interface;
- `ifInErrors`, `ifOutErrors`, `ifInDiscards`, `ifOutDiscards`;
- `ifHCInOctets`, `ifHCOutOctets`, packet counters phù hợp để chuẩn hóa lưu lượng;
- Các Ethernet-specific counters như FCS/physical coding errors nếu thiết bị xuất được qua MIB/telemetry.

Ưu tiên high-capacity (64-bit) counters cho lưu lượng lớn và giám sát **counter discontinuity**. Polling chậm có thể làm mất burst ngắn; đối chiếu syslog/event và số liệu có độ phân giải cao khi cần.

Lưu ý `ifInErrors` là packet lỗi theo định nghĩa giao diện, còn `ifHCInOctets` là byte: không lấy “errors/bytes” rồi gọi là “errors per million frames”. Cần frame/packet counter cùng hướng hoặc ghi đơn vị rõ ràng.

## 6. Thiết kế thay cáp có kiểm soát

Thay cáp là phép thử hợp lý khi có bằng chứng hướng về chất lượng link như CRC/FCS, symbol errors hoặc link flap. Mục tiêu là kiểm định **cáp/đầu nối trong đoạn thay** mà vẫn giữ cấu hình và endpoints tương đương.

### 6.1. Pre-change: chuẩn bị và tạo baseline

1. **Xác nhận đối tượng.** Dùng nhãn, LLDP, MAC/port map và ảnh/sơ đồ thực tế để xác định đúng patch cord. Không chỉ dựa vào màu hoặc vị trí dây.
2. **Mô tả tác động.** Mất link có thể ngắt phiên TCP, VoIP, PoE, storage, LAG hoặc hệ thống quan trọng; chọn cửa sổ được phép, thông báo các bên liên quan và chuẩn bị rollback.
3. **Kiểm tra cáp thay thế.** Dùng loại chuẩn đúng ứng dụng: Category/chiều dài tương thích với tốc độ Ethernet đồng; quang phải đúng loại sợi, connector, đầu nối, khoảng cách và yêu cầu module. Cáp “mới” không tự đồng nghĩa “đã tốt”; nên dùng dây đã test/chứng nhận thích hợp.
4. **Ghi hiện trạng.** Port ID hai đầu; speed, duplex, autoneg, optical levels (nếu quang), VLAN/LACP/PoE status, counters và log; đánh dấu thời gian bắt đầu/kết thúc baseline.
5. **Lấy ít nhất hai snapshot.** Đo `t0` và `t1` đủ xa để bắt được lỗi dưới cùng loại traffic. Tính delta errors, RX packets, flaps, packet loss và trải nghiệm ứng dụng.
6. **Đặt tiêu chí dừng/rollback.** Ví dụ link không up sau khoảng tối đa cho phép, LACP/STP không hội tụ, VLAN/802.1X/PoE lỗi, phát sinh packet loss ngoài dự kiến hoặc không đạt health check.

### 6.2. Thực hiện: chỉ thay đoạn cáp định kiểm tra

- Giữ nguyên **host/NIC, hai cổng, SFP/transceiver và cấu hình**; chỉ rút dây cũ và cắm dây đã xác nhận tương thích, nếu cấu trúc cho phép.
- Không đồng thời thay dây, chuyển switch port và đổi VLAN; nếu làm vậy, kết quả không phân biệt được biến nào có tác dụng.
- Với quang, sử dụng quy trình vệ sinh connector, kiểm tra đúng polarity và loại optic theo quy định. **Không nhìn trực tiếp vào đầu sợi hoặc transceiver quang đang hoạt động**; xử lý ESD/đầu bịt và bán kính uốn phù hợp.
- Với cáp đồng có PoE, lưu ý tháo cắm có thể làm thiết bị đầu cuối khởi động lại. Link up chưa đủ: kiểm tra thiết bị nhận nguồn và dịch vụ khởi chạy.
- Ghi thời điểm rút/cắm, liên kết down/up, thời gian hội tụ và bất kỳ cảnh báo nào. Nếu sai đối tượng hoặc health check không đạt, hoàn nguyên theo kế hoạch.

### 6.3. Post-change: đo lại cửa sổ tương đương

Sau khi link ổn định:

1. Chụp snapshot mới `t2` — **baseline của giai đoạn sau**. Nếu counter reset lúc link down/up, ghi lại epoch thay đổi.
2. Quan sát tới `t3` với thời gian và mức traffic càng tương đồng với baseline càng tốt.
3. Tính `FCS_delta_after`, `RX_frames_delta_after`, `FCS_ppm_after` và `flaps_after`.
4. So log, ping/TCP retransmission, thông lượng và giao dịch ứng dụng từ **nguồn từng gặp lỗi**.
5. Nếu lỗi chỉ xuất hiện dưới tải, quan sát ở khoảng tải phù hợp trong điều kiện an toàn/được phép. Tránh chủ động bơm traffic lớn vào production không có kế hoạch.
6. Theo dõi thêm trong khoảng đủ dài nếu lỗi có chu kỳ hoặc gián đoạn.

**Kết luận có thể báo:** “FCS RX tại port X giảm từ 800 ppm xuống 3 ppm, không còn flap trong cửa sổ quan sát 15 phút với lưu lượng tương đương sau khi thay patch cord giữa hai port giữ nguyên.” Đây là bằng chứng **cải thiện sau thay cáp**; muốn tuyên bố xác nhận nguyên nhân gốc cần xem xét các thành phần khác trong đường, thời gian theo dõi và kết quả kiểm thử bổ sung.

## 7. Thiết kế chuyển cổng có kiểm soát

Đổi sang cổng dự phòng giúp thử giả thuyết lỗi ở **port/PHY hoặc cấu hình gắn với port**, nhưng dễ tạo thêm biến nhiễu. Thay port cần xử lý nhiều điều kiện tương đương hơn thay patch cord.

### 7.1. Kiểm tra tính tương đương trước khi chuyển

| Thuộc tính | Port cũ | Port đích cần đối chiếu |
| --- | --- | --- |
| Media/PHY/speed | Copper/quang, 1G/10G/25G... | Cùng công nghệ và khả năng đã xác minh |
| Speed/duplex/autoneg | Giá trị đang hoạt động | Chính sách tương đương; không áp cấu hình ép tùy tiện |
| VLAN/trunk | Access VLAN hoặc allowed VLAN list | Đúng VLAN và tag/native VLAN, không “mở rộng cho tiện” |
| LAG/MLAG | Có/không, LACP actor/port key | Thiết kế LAG tương ứng, hội tụ an toàn |
| STP/edge | PortFast, BPDU Guard, policy liên quan | Kiểm tra vì chuyển port có thể làm block/errdisable |
| NAC/security | 802.1X, MAB, port-security, DHCP snooping | Quyền và identity tương ứng; không tắt bảo vệ để qua kiểm tra |
| QoS/storm control | Trust, shaping, policing, threshold | Chính sách tương đương |
| PoE | Class/budget/power role | Đủ nguồn và policy phù hợp |
| MTU | MTU/L2 profile | Tương đương; kiểm tra jumbo frames nếu có |
| Counters/history | Lưu baseline port cũ | Lưu trạng thái lịch sử và baseline **port mới** |

Ngoài ra phải xác minh **cổng đích không đang phục vụ thiết bị khác**, không thuộc hệ quản trị/HA quan trọng, và có quyền thay đổi tương ứng. Cổng “trống” trên panel chưa chắc trống trong cấu hình.

### 7.2. Thay đúng một biến mỗi lượt

Phép thử tốt nhất về mặt lập luận:

- Giữ nguyên cùng host/NIC, loại optic và đoạn cáp nếu khả thi; chuyển kết nối từ **switch port A** sang **switch port B** đã chuẩn hóa cấu hình.
- Nếu bắt buộc thay cả dây nhảy vì vị trí vật lý, phải ghi đây là **thử kết hợp port + patch cord**; không gán tác dụng riêng cho port nếu lỗi hết.
- Nếu đổi từ port A với transceiver A sang port B với transceiver B, đây là **thử cụm port + optic**. Muốn phân biệt, cần kế hoạch đổi chéo thành phần trên môi trường được phép.
- Cùng một cổng nhưng đổi VLAN/MTU/duplex có thể làm lỗi hết mà **không có bằng chứng cổng vật lý hỏng**. Ghi rõ đây là thay đổi cấu hình, không phải chỉ đổi port.

Một trình tự phù hợp là:

~~~mermaid
flowchart TD
    A["Xác định đúng link, thu baseline port cũ"] --> B{"Port mới sẵn sàng và cấu hình tương đương?"}
    B -- "Chưa" --> C["Chuẩn hóa cấu hình theo change plan; kiểm tra lại"]
    C --> B
    B -- "Có" --> D["Ghi t0/t1 và mức lỗi trước thay đổi"]
    D --> E["Chuyển dây/optic theo biến đã định, ghi thời gian"]
    E --> F{"Link, VLAN/LAG, PoE và dịch vụ đạt health check?"}
    F -- "Không" --> G["Hoàn nguyên và thu log điều kiện lỗi"]
    F -- "Có" --> H["Lấy baseline mới và quan sát cửa sổ tương đương"]
    H --> I["So delta FCS, drop, flaps, RX frames và ứng dụng"]
    I --> J["Đánh giá giả thuyết, tiếp tục giám sát"]
~~~

**Vận hành:** mỗi chuyển cổng thực tế có thể làm link flap và gián đoạn dịch vụ; điều này là **sự kiện do phép thử tạo ra**, không được tính nhầm thành link flap tự phát trong cửa sổ “sau thay đổi”. Cần tách giai đoạn hội tụ ban đầu khỏi cửa sổ quan sát ổn định, và vẫn ghi nhận tác động thực tế của downtime.

### 7.3. Đổi port chỉ có ý nghĩa nếu so đúng số liệu

Giả sử port A đang có 12.500 FCS tích lũy, port B chỉ có 20 FCS tích lũy trước khi chuyển. Không thể kết luận B tốt hơn từ hai con số này. Cần:

- Với A: snapshot `A_t0` và `A_t1` khi port A còn gánh luồng đang lỗi.
- Sau chuyển/hội tụ: snapshot `B_t2` và `B_t3` khi B gánh **luồng tương đương**.
- So `delta_FCS_A / delta_RX_A` và `delta_FCS_B / delta_RX_B` với cùng đơn vị.
- Kiểm tra port A có thực sự không còn traffic và port B có thật sự nhận đúng luồng (MAC/LLDP và telemetry).
- Đối chiếu cấu hình và môi trường: cổng B có nằm trên ASIC khác, dùng đường cáp khác hoặc xử lý QoS khác không? Nếu có, nêu giới hạn kết luận.

Nếu cả port A và B vẫn có lỗi tương tự trong điều kiện tương đương, giả thuyết riêng port A yếu đi; nên xem NIC đầu xa, patch cord, patch panel, hệ thống nguồn/nhiễu và những thành phần **chung** của cả hai thử nghiệm.

## 8. Ma trận diễn giải sau từng phép đổi

| Trước thay đổi | Thay một yếu tố | Sau thay đổi | Diễn giải thận trọng và bước kế |
| --- | --- | --- | --- |
| CRC/FCS tăng, flaps | Thay patch cord, giữ port | FCS giảm mạnh, không flap dưới tải tương đương | Đoạn patch cord/đầu nối vừa thay là nghi vấn ưu tiên; theo dõi đủ lâu, kiểm tra chất lượng dây cũ |
| CRC/FCS tăng | Thay patch cord, giữ port | FCS không giảm | Patch cord không phải nguyên nhân duy nhất; kiểm tra patch panel, permanent link, NIC/PHY, cổng |
| CRC/FCS tăng | Chuyển port, giữ cáp/host và cấu hình tương đương | FCS giảm mạnh | Port A/PHY hoặc điều kiện gắn với A có thể liên quan; kiểm tra lịch sử, logs, diagnostics A |
| CRC/FCS tăng | Chuyển port | FCS không giảm | Khả năng lỗi riêng port A giảm; kiểm tra các thành phần chung và hướng truyền |
| FCS bằng 0; output discards tăng | Thay cáp | Drops vẫn tăng khi tải cao | Ưu tiên queue/congestion/QoS/buffer; thay cáp không chứng minh gì về nghẽn |
| Link flap; error thấp | Thay patch cord | Flaps vẫn trùng PoE cycling | Xem nguồn/PoE budget, thiết bị đầu cuối khởi động lại và log |
| Chỉ một chiều có RX CRC | Đổi dây/port có kiểm soát | Lỗi chuyển điểm ghi nhận hoặc biến mất | So receiver ở hai đầu, PHY và cách mapping counter; không mặc định “đầu phát sai” |
| Sau đổi port, ứng dụng không truy cập được | Port B có chính sách khác | Link vẫn up | Điều tra VLAN, 802.1X, STP, ACL, DHCP snooping/LAG; link up không đồng nghĩa thông mạng |
| Trước lỗi xảy ra mỗi vài giờ | Thử 5 phút sau đổi | Không thấy lỗi | **Chưa đủ bằng chứng**; kéo dài theo dõi đủ chu kỳ, không đóng sự cố vội |

**Thử “đổi chéo” có giới hạn:** trong môi trường lab hoặc maintenance được phép, có thể kiểm tra chéo cáp A/B và port A/B để xem lỗi **đi theo thành phần nào**. Tuy nhiên, đổi chéo giữa thiết bị production có thể làm gián đoạn nhiều hệ thống. Chỉ thực hiện khi được phép, xác định rõ thứ tự, rollback và nguy cơ gây lỗi mới; không coi đây là bước bắt buộc ở hiện trường.

## 9. Tín hiệu cáp đồng và cáp quang: những dấu hiệu cần đặc biệt chú ý

### 9.1. Ethernet đồng

Các nguyên nhân có thể ảnh hưởng link:

- Đầu RJ45/keystone tiếp xúc kém, cáp gập gãy, connector không đạt yêu cầu.
- Cáp không đúng loại hoặc vượt chiều dài/đặc tính cho chuẩn Ethernet đang dùng.
- Nhiễu điện từ, đi dây sát nguồn điện/thiết bị gây nhiễu, tiếp đất/shielding không phù hợp với thiết kế.
- Hỏng một cặp dây hoặc sai pinout, gây thương lượng xuống tốc độ thấp hay lỗi dưới tải.
- NIC hoặc PHY ở một đầu lỗi, autoneg không tương thích hoặc cấu hình ép speed/duplex không phù hợp.

Các chuẩn Ethernet khác nhau có yêu cầu khác nhau. Con số “100 mét” hay “Cat6 hỗ trợ 10 Gbit/s” không thể áp dụng không điều kiện cho mọi loại cáp, tần số và môi trường lắp đặt. Cần tra giới hạn theo chuẩn triển khai và phép chứng nhận cáp cụ thể.

Với liên kết đồng có vấn đề, có thể dùng cable diagnostic/TDR nếu switch/NIC hỗ trợ và **được phép**. TDR thường báo ước lượng vị trí đứt/chập theo cặp dây; độ chính xác phụ thuộc cáp và thiết bị, một số loại phép đo yêu cầu link down. Không nên thực hiện lệnh test gây ngắt kết nối khi chưa biết tác động.

### 9.2. Ethernet quang

Ngoài FCS/symbol errors và link flaps, kiểm tra:

- **Rx optical power** ở **mỗi đầu**, đo hướng ánh sáng đến; **Tx power** ở đầu phát.
- Nhiệt độ module, dòng laser bias, voltage; alarm/warning theo ngưỡng của transceiver.
- Cùng loại sợi (single-mode/multimode), bước sóng, tốc độ, khoảng cách, connector, polarity và loại transceiver được nhà sản xuất hỗ trợ.
- Patch cord/ODF bị bẩn, đầu nối trầy, sợi gập vượt giới hạn bán kính uốn; mất mát trên tuyến theo ngân sách quang.
- Khi sử dụng breakout hoặc nhiều lane, lỗi có thể chỉ nằm ở một lane; đọc telemetry tương ứng.

Không kết luận `Rx = -12 dBm` là đạt hay không đạt nếu chưa biết optic cụ thể. Một module có ngưỡng thu khác module khác; cần đối chiếu datasheet/DOM alarm và thiết kế link budget. Công suất thu gần biên độ thấp có thể phù hợp với suy hao cao, nhưng lỗi CRC vẫn phải đối chiếu counter và log.

**An toàn:** chỉ người được đào tạo xử lý cáp quang/optic; không nhìn vào đầu sợi đang hoạt động, bảo vệ khỏi bẩn và ESD, tránh bẻ gập sợi. Việc vệ sinh connector hoặc chuyển port cần theo quy trình bảo trì.

### 9.3. PoE: trường hợp thiết bị rớt link do nguồn

Một camera Wi-Fi AP/điện thoại IP vừa truyền dữ liệu vừa nhận điện qua cáp. Nếu PoE budget thiếu, nguồn dao động hoặc thiết bị khởi động lại, link có thể down/up nhiều lần dù FCS không cao.

Trước khi thay cáp, xem `PoE delivered power`, class, fault/overload, log power deny và thời điểm reboot thiết bị đầu xa. Thay dây có thể làm tiếp xúc nguồn tốt hơn, nhưng chỉ kết luận nguyên nhân khi chứng minh bằng số liệu điện/PoE và tái hiện được.

## 10. Phân biệt lỗi liên kết với vấn đề tầng cao

Một số phép đo bổ sung giúp tránh sửa nhầm lớp:

| Triệu chứng người dùng | Đo vật lý nên xem | Đối chiếu tầng cao |
| --- | --- | --- |
| Web timeout chập chờn | CRC/FCS, flaps, link speed, RX drops | DNS resolver, TCP SYN/retransmission, TLS handshake, HTTP timeout |
| Ping rớt gói | Carrier, errors, congestion drops | ICMP rate limiting; probe TCP/HTTP tới dịch vụ thật |
| File truyền chậm | FCS, link speed/duplex, utilization | TCP RTT/retransmission, server disk, shaping, congestion |
| Truy cập fail sau chuyển port | Link state, errors, LLDP | VLAN/trunk, STP, 802.1X/NAC, routing, DHCP |
| 502/503/504 | Lỗi vật lý trên các link có traffic liên quan | Gateway/upstream logs, trace, backend saturation |
| Link up nhưng ứng dụng lỗi | Link counters có ổn định? | IP/gateway, ARP/ND, ACL, TCP, TLS/HTTP |
| Chỉ lỗi dưới tải | CRC/ppm theo tải, queue drops, optical | PPS/RPS/concurrency, buffer, CPU, retransmission |

Lưu ý: `ping` thành công không chứng minh HTTP/HTTPS hoạt động, `ping` timeout có thể do ICMP bị chặn. Tương tự, một interface “UP” chỉ nói link được báo hoạt động ở mức liên kết, **không bảo đảm** VLAN, IP, routing, ACL hay ứng dụng đúng.

Có thể dùng các lệnh quan sát ở mức host:

~~~bash
# Xem counter mạng và lỗi liên quan trong bối cảnh.
ip -s link show dev eno1

# Xác định đường IP mà host dự kiến đi tới đích thật.
ip route get 198.51.100.25

# Kiểm tra TCP/TLS và thời gian thực hiện HTTPS.
curl --retry 0 -sS --connect-timeout 3 --max-time 10 \
  -o /dev/null \
  -w 'http=%{http_code} remote=%{remote_ip} tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  https://app.example.com/health
~~~

Các IP `198.51.100.0/24` là dải tài liệu, không được dùng làm đích production. Trên hệ thống thật, chọn đích được phép và đánh giá cả HTTP status, thời gian và nội dung nghiệp vụ. Thời gian `time_connect`, `time_appconnect` của cURL là các mốc tích lũy, không được cộng lại với nhau.

Nếu có TCP retransmission tăng đồng thời với FCS ở một link, hai dấu hiệu **phù hợp** với packet loss có ảnh hưởng tới TCP, nhưng cần kiểm tra gói thực tế và phân tách đường đi/đường về. TCP retransmission còn có thể do congestion, thiết bị trung gian, quá tải server hoặc đường về mất gói.

## 11. Ba tình huống thực hành

### Tình huống A — Dây nhảy hỏng làm CRC tăng

**Bối cảnh giả định:** máy vận hành `ops-01` nối với `SW-A Gi1/0/12`. Người dùng báo kết nối SSH rớt ngẫu nhiên, TCP retransmission tăng. Các máy khác ở cùng VLAN ít bị ảnh hưởng.

**Trước thay đổi (15 phút):**

| Điểm đo | RX packets | FCS errors mới phát sinh | Link flaps |
| --- | ---: | ---: | ---: |
| SW-A Gi1/0/12 | 1.200.000 | 960 | 3 |
| NIC ops-01 | 1.150.000 | 11 | 3 |

Nhận định: switch nhận nhiều frame lỗi từ chiều host→switch; đường truyền hoặc PHY liên quan là nghi vấn. Số liệu chưa xác định lỗi nằm chính xác ở dây, cổng hay NIC.

**Hành động:** xác minh đúng hai đầu link, giữ nguyên host, port và cấu hình; thay **duy nhất dây nhảy từ patch panel tới port switch** bằng dây cùng chuẩn đã kiểm tra. Ghi link down/up do thao tác, sau đó bắt đầu cửa sổ post-change khi link và dịch vụ đã ổn định.

**Sau thay đổi (15 phút cùng loại traffic):**

| Điểm đo | RX packets | FCS errors mới phát sinh | Link flaps tự phát |
| --- | ---: | ---: | ---: |
| SW-A Gi1/0/12 | 1.300.000 | 4 | 0 |
| NIC ops-01 | 1.250.000 | 2 | 0 |

Tỉ lệ tại SW-A giảm từ **800 ppm** xuống khoảng **3,08 ppm**. Hệ thống SSH và trao đổi TCP ổn định trong thời gian theo dõi. Điều này **ủng hộ mạnh** giả thuyết lỗi liên quan đoạn dây/đầu nối đã thay, nhưng nếu lỗi thường chỉ xuất hiện vào một số giờ, phải tiếp tục theo dõi ít nhất qua khoảng xảy ra lỗi trước đây.

**Cần lưu ý:** nếu chỉ thay dây nhảy phía switch trong khi permanent link chưa thay, kết luận nên ghi “đoạn patch cord vừa thay hoặc tiếp xúc đầu nối khi tháo/cắm là yếu tố liên quan”, thay vì khẳng định mọi cáp trên tuyến đều tốt.

### Tình huống B — Chuyển port nhưng lỗi vẫn còn

**Bối cảnh giả định:** uplink từ máy chủ tới switch báo `rx_crc_errors` tăng liên tục. Có một switch port dự phòng cùng tốc độ/thiết kế, đã đối chiếu VLAN, LACP, MTU, policy và optics.

**Phép thử:** kỹ sư lấy baseline port A và NIC máy chủ; chuyển dây sang B trong change window, giữ cùng NIC và media phù hợp; đo lại 20 phút sau khi LACP/STP ổn định. Không đổi speed/duplex, SFP hoặc dây theo cách thêm biến mới; nếu kỹ thuật buộc phải đổi, ghi rõ hạn chế.

**Kết quả giả định:** port A trước có 250 ppm; port B sau vẫn 245 ppm, ở tốc độ/gói gần như tương đương. NIC phía server ghi các log lỗi transmitter/trạng thái link tương ứng.

**Phân tích:** dữ liệu **không ủng hộ giả thuyết riêng port A là nguyên nhân**. Cần kiểm tra các thành phần chung: NIC host, dây/patch panel, module quang (nếu giữ nguyên), nguồn/nhiễu hoặc tuyến. Nếu B thực ra dùng cùng một ASIC/line card với A, vẫn chưa loại trừ lỗi phần cứng chung của switch.

**Bước kế:** kiểm tra NIC/driver/PHY và cáp có kiểm soát, dùng công cụ chẩn đoán phần cứng theo chính sách. Không tuyên bố khắc phục chỉ vì cổng mới đã “UP”.

### Tình huống C — Interface drops tăng nhưng không có CRC

**Bối cảnh giả định:** ứng dụng chậm mỗi đợt tải tăng. Switch uplink không thấy CRC/FCS hay link flap nhưng `output discards` tăng mạnh vào đúng lúc traffic chạm giới hạn egress.

**Dữ liệu:** tải egress đạt khoảng 95–100% năng lực cổng trong thời gian ngắn; output queue drops tăng; TCP retransmission tăng; sau đổi một patch cord, tốc độ và discards không thay đổi đáng kể.

**Phân tích:** không có bằng chứng hướng trực tiếp tới lỗi dây dẫn; phù hợp hơn với **nghẽn egress/queue/QoS**. Cần xem lưu lượng theo thời gian, queue, traffic burst, thiết kế uplink và chính sách ưu tiên. Thay dây thêm hoặc reset port nhiều lần sẽ làm gián đoạn dịch vụ mà chưa giải quyết nguyên nhân được quan sát.

**Xác minh hướng xử lý:** sau điều chỉnh hạ tầng/traffic policy có chứng cứ, kiểm tra drops giảm ở mức tải tương đương và giao dịch ứng dụng phục hồi; nếu FCS vẫn bằng 0 thì không gọi đây là sự cố CRC.

## 12. Mẫu phiếu thay cáp/cổng có thể bàn giao

~~~text
SỰ CỐ:
Mã ticket / người phụ trách:
Thời gian đo, timezone, đồng bộ NTP:
Triệu chứng từ người dùng / ứng dụng / tầng TCP:
Phạm vi ảnh hưởng (host, VLAN, subnet, địa điểm, đường uplink):

LINK:
Thiết bị đầu A, interface, địa chỉ/MAC:
Thiết bị đầu B, interface, địa chỉ/MAC:
Loại media (đồng/quang), tốc độ, duplex, autoneg:
VLAN/trunk, LAG, STP, NAC, PoE và chính sách liên quan:
Cấu trúc cáp: patch cord / patch panel / permanent link / optic:
Ảnh/nhãn và xác minh port vật lý:

PRE-CHANGE:
Cửa sổ đo t0..t1 và thời lượng:
RX packets delta A/B:
FCS/CRC delta A/B:
Input/output errors và discards delta A/B:
FCS ppm và errors/phút:
Link flap ngoài các thao tác chủ động:
Optical levels / power/temperature nếu có:
Link utilization, pps, queue drops, TCP retransmit:
Tình trạng dịch vụ ứng dụng:

KẾ HOẠCH:
Giả thuyết có thể kiểm chứng:
Biến duy nhất thay: cáp ... / port ...:
Vật tư / cổng dự phòng và kiểm tra tương thích:
Các cấu hình phải giữ tương đương:
Tác động, maintenance window, rollback và điểm dừng:
Thời gian can thiệp thực tế:

POST-CHANGE:
Cửa sổ ổn định t2..t3, thời lượng và mức tải:
RX packets delta trên đúng port/epoch:
FCS/CRC delta và ppm:
Discards/errors/flaps mới:
Ứng dụng và đường TCP/TLS/HTTP đã xác minh:
So sánh định lượng trước/sau:
Counter reset/discontinuity hoặc thay port có xảy ra?:
Những điều kiện chưa tương đương hoặc dữ liệu còn thiếu:

KẾT LUẬN:
Giả thuyết được ủng hộ/bác bỏ/chưa đủ dữ liệu:
Nguyên nhân gốc đã chứng minh hay chỉ mới khôi phục dịch vụ:
Thời gian tiếp tục giám sát và tiêu chí đóng sự cố:
Người xác nhận / link tới số liệu, log và change record:
~~~

## 13. Bài tập kiểm tra hiểu biết

### Bài 1 — Tính lỗi theo số frame

Trong 10 phút trước thay dây, switch nhận 500.000 frame và phát hiện 125 CRC. Trong 10 phút sau thay, switch nhận 750.000 frame và phát hiện 6 CRC. Hãy tính CRC/triệu frame mỗi giai đoạn và nhận xét.

**Đáp án gợi ý:**

~~~text
Trước: 125 / 500.000 × 1.000.000 = 250 ppm
Sau:     6 / 750.000 × 1.000.000 = 8 ppm
Giảm: (250 - 8) / 250 × 100% = 96,8%
~~~

Kết quả hỗ trợ việc tình trạng link cải thiện sau thay dây; vẫn phải kiểm tra tải, lỗi vốn có theo chu kỳ, link flap và các thành phần không đổi trước khi chốt root cause.

### Bài 2 — Counter tích lũy làm hiểu nhầm

Port A có `CRC=23.000` trước khi chuyển sang port B, còn port B có `CRC=12` sau chuyển. Có thể kết luận B tốt hơn 1.900 lần không?

**Đáp án gợi ý:** Không. Hai con số là tích lũy qua các thời gian/traffic khác nhau. Cần lấy delta của A trong cửa sổ trước và delta của B trong cửa sổ sau, chuẩn hóa theo RX frames và xem reset, cấu hình/traffic tương đương.

### Bài 3 — Chỉ số nào nghi vấn tầng vật lý hơn?

Hai liên kết có cùng thông lượng: link X có `CRC=0`, `output discards=8.000` khi egress đầy; link Y có `rx_crc_errors=900`, `link flaps=5` dù traffic thấp. Liên kết nào nên thử cáp/port trước?

**Đáp án gợi ý:** Y có bằng chứng phù hợp hơn với chất lượng link vật lý hoặc PHY. X ưu tiên xem congestion, queue, shaping/QoS và buffer; cả hai vẫn cần kiểm tra điểm đo và bộ đếm ở hai đầu.

### Bài 4 — Tại sao không thay cáp và chuyển port cùng lúc?

Nhóm kỹ thuật thay cáp cũ bằng cáp mới **và** chuyển sang switch port khác, lỗi biến mất. Có thể kết luận cái gì bị hỏng?

**Đáp án gợi ý:** Chỉ có thể nói kết nối cải thiện sau **thay đổi kết hợp**; chưa tách được tác dụng của cáp, đầu nối, port, optic hoặc cấu hình. Để phân biệt, cần phép thử bổ sung một biến mỗi lượt trong điều kiện được phép, không gây gián đoạn không cần thiết.

### Bài 5 — Link up nhưng người dùng mất mạng

Sau khi chuyển port, `ethtool` báo 1 Gbit/s full-duplex, FCS bằng 0, nhưng client không lấy được DHCP và truy cập API thất bại. Điều gì cần kiểm tra?

**Đáp án gợi ý:** So VLAN/access/trunk, 802.1X/MAB/NAC, port-security, DHCP snooping, STP, MAC table, LACP, gateway và địa chỉ IP. Link vật lý hoạt động không đảm bảo đường mạng logic hoặc chính sách tương đương.

### Bài 6 — Optical Rx power bất thường

Một module quang hiển thị `Rx=-14 dBm`. Người vận hành nói “dưới -10 dBm nên cáp hỏng”. Nhận xét?

**Đáp án gợi ý:** Ngưỡng không thể áp dụng chung. Cần datasheet và DOM warning/alarm của đúng optic, Tx ở đầu đối diện, đường kính/loại sợi, chiều dài, connector, suy hao dự kiến, lỗi FCS và flaps. Một mức Rx riêng lẻ chưa chứng minh nguyên nhân.

### Bài 7 — Kết luận sau thời gian theo dõi ngắn

Sự cố link chập chờn mỗi 2–3 giờ. Sau thay patch cord, kỹ thuật viên đo 3 phút không thấy CRC, tuyên bố xử lý xong. Thiếu gì?

**Đáp án gợi ý:** Cần quan sát đủ thời gian bao phủ chu kỳ đã gây lỗi, trong tải tương đương; ghi số frame, CRC ppm, link flap, log hai đầu và kết quả ứng dụng. Ba phút không lỗi có thể chỉ là khoảng bình thường tự nhiên.

## 14. Checklist nghiệm thu sau thay đổi

Trước khi đóng ticket, xác nhận đủ những điều sau:

- [ ] Đúng host, port và đoạn cáp đã được ghi nhận; thay đổi đúng một biến hoặc mô tả rõ các biến thay cùng lúc.
- [ ] Có baseline và số liệu sau thay đổi **theo cửa sổ**, có timestamp, cùng đơn vị, đúng hướng RX/TX và cùng mức tải đủ so sánh.
- [ ] Đã kiểm tra **counter reset/discontinuity** sau link down/up, reboot hoặc chuyển port; không so trực tiếp giá trị tích lũy ở hai port.
- [ ] Đã kiểm tra FCS/CRC, input/output errors, drops/discards, link flaps và, khi liên quan, optical/PoE diagnostics **ở cả hai đầu**.
- [ ] Đã xác minh speed/duplex/autoneg, VLAN/trunk/LAG/STP/NAC/PoE và tác động downtime/hội tụ sau thao tác.
- [ ] TCP/TLS/HTTP hoặc giao dịch ứng dụng thật của nhóm người dùng bị ảnh hưởng đã phục hồi; không chỉ kiểm tra link “UP”.
- [ ] Đã giám sát đủ thời gian để bắt lỗi gián đoạn/dưới tải trước đó; nếu chưa đủ, ghi rõ kết luận tạm thời và kế hoạch theo dõi.
- [ ] Có rollback, log/counter trước-sau và nguyên nhân đã/chưa được chứng minh trong ticket.

**Nguyên tắc cốt lõi:** thay cáp hoặc cổng là **một phép thử giả thuyết có kiểm soát**, không phải lời giải mặc định cho mọi hiện tượng packet loss. Cách kết luận đáng tin cậy là chỉ ra đúng liên kết, đúng hướng lỗi, biến đã thay, số lỗi phát sinh trên mỗi đơn vị traffic trước/sau và tác động thực tế lên dịch vụ.

