# Đọc bộ đếm lỗi CRC, lỗi nhận, lỗi gửi và gói bị bỏ

## Mục tiêu học tập

Trong quá trình xử lý sự cố mạng, một cổng switch có thể vẫn báo **link up, 1 Gbit/s**, nhưng người dùng thấy truyền dữ liệu chậm, kết nối chập chờn hoặc phiên TCP bị retransmission. Bộ đếm lỗi trên NIC và cổng switch giúp phát hiện hiện tượng mất hoặc hỏng frame mà trạng thái link đơn thuần không phản ánh.

Bài học thuộc chương **Liên kết vật lý** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là đọc bằng chứng trên giao diện mạng để khoanh vùng điểm lỗi, nối kết quan sát với các bước chẩn đoán IP, routing, DNS, TCP, TLS và HTTP, thay vì thay cáp, tắt card mạng hoặc chỉnh cấu hình dựa trên phỏng đoán.

Sau bài, bạn có thể:

- Phân biệt ý nghĩa của **CRC/FCS**, **RX errors**, **TX errors**, **RX drops** và **TX drops**, kể cả khi thiết bị dùng thuật ngữ khác nhau.
- Hiểu **chiều nhận/gửi** của bộ đếm theo đúng thiết bị đang quan sát và không cộng các bộ đếm chồng lấp.
- Tính **mức tăng theo khoảng thời gian**, đặt nó trong ngữ cảnh lưu lượng và triệu chứng, xác định bộ đếm còn tăng hay chỉ là lỗi cũ.
- Đối chiếu hai đầu đường truyền, thông số link, NIC/driver, module quang, FEC, switch và hệ điều hành.
- Chọn phép kiểm tra tiếp theo và viết kết luận có giới hạn, không đồng nhất mọi packet drop với lỗi cáp vật lý.

> **Nguyên tắc:** Bộ đếm là bằng chứng về điều kiện mà một thiết bị đã quan sát tại một thời điểm. Nó **không tự chỉ tên nguyên nhân gốc** và **không thay thế** phép thử tái hiện đúng dịch vụ đang gặp sự cố.

## 1. Đặt đúng chiều của từng bộ đếm

Giả sử máy chủ **H** nối tới cổng **S** trên switch:

~~~text
       H (NIC)                          S (cổng switch)
     ┌──────────┐                    ┌─────────────┐
     │  TX  ────┼──── frame H → S ───►│ RX          │
     │  RX  ◄───┼──── frame S → H ─────┤ TX          │
     └──────────┘      cáp/quang     └─────────────┘
~~~

**RX và TX luôn được hiểu từ thiết bị có bộ đếm:**

- **RX trên switch S** đo frame/gói mà **cổng switch nhận** từ H. CRC/FCS ở RX của S gợi ý vấn đề trên hướng **H → S** hoặc trong quá trình H phát, cáp/quang, module thu của S.
- **RX trên host H** đo frame/gói mà NIC H nhận từ S, tức hướng **S → H**.
- **TX errors/drops trên H** liên quan quá trình gửi **từ H**. Chúng không đồng nghĩa switch S đã đếm cùng số lỗi ở RX.
- Khi qua các thiết bị trung gian, phải biết bộ đếm đang ở **cổng vật lý**, **interface logic**, **VLAN**, **bond/LAG**, **tunnel** hay **hàng đợi phần mềm**. Mỗi nơi đo một phạm vi khác nhau.

Không viết “cáp phía switch lỗi” chỉ vì cổng switch có CRC cao: nơi **phát** frame, đường truyền, đầu nối và nơi **nhận** đều có thể góp phần gây ra frame sai.

## 2. Định nghĩa và giới hạn từng nhóm bộ đếm

Tên chính xác phụ thuộc hệ điều hành, driver, ASIC và hãng switch. Bảng dưới đây mô tả ý nghĩa thường gặp, **không** bảo đảm mọi hệ thống dùng cùng tiêu chuẩn cộng dồn.

| Bộ đếm thường thấy | Nó phản ánh điều gì? | Nhóm giả thuyết ưu tiên | Giới hạn diễn giải |
| --- | --- | --- | --- |
| **CRC/FCS errors**; `rx_crc_errors` | Frame Ethernet nhận được có kiểm tra chuỗi FCS/CRC sai, nếu phần cứng báo thống kê này | Nhiễu/đường đồng kém, đầu nối, module quang, lỗi phát/thu, tương thích PHY, vấn đề tín hiệu | Không chỉ rõ điểm hỏng; nhiều NIC không chuyển frame FCS sai lên capture của OS |
| **RX errors**; `rx_errors` | Bộ đếm lỗi tổng hợp trên đường nhận theo cách hệ thống định nghĩa | CRC, frame/length errors, overrun, driver/NIC | Thường **bao gồm** một phần các lỗi con; không cộng trực tiếp CRC + RX errors |
| **TX errors**; `tx_errors` | Lỗi trong quá trình giao diện phát frame hoặc xử lý gửi | Carrier, aborted/timeout, phần cứng/driver, lỗi link; môi trường half duplex có thể có collision | Không đồng nghĩa phía nhận thấy CRC; cần bộ đếm con và log |
| **RX dropped/discards**; `rx_dropped` | Gói/frame bị bỏ trong đường nhận vì một lý do nào đó, tùy vị trí đo | Tài nguyên/buffer/ring thiếu, chính sách lọc, loại gói không hỗ trợ, quá tải | **Drop không nhất thiết là FCS/CRC**; cũng có thể là chính sách bình thường |
| **TX dropped/discards**; `tx_dropped` | Gói bị bỏ trong đường truyền ra tại hàng đợi, driver, NIC hoặc thiết bị | Queue full, nghẽn cục bộ, QoS/policer, tốc độ lệch, tài nguyên TX | Có thể xảy ra trên đường gửi trước khi frame được đưa ra dây |
| **RX overrun/missed/no buffer** | Không nhận/xử lý kịp khi frame đến hoặc hết tài nguyên nhận | RX ring/buffer, CPU/interrupt, driver, lưu lượng burst | Không bắt buộc do suy hao dây; ý nghĩa con phụ thuộc phần cứng |
| **Frame/alignment/length errors** | Frame có định dạng/độ dài bất thường, sai alignment hoặc ngoài giới hạn cho phép | PHY/duplex ở hệ thống cũ, cấu hình MTU/giới hạn frame, phần cứng | Phân biệt oversized frame hợp lệ (jumbo) với frame bị lỗi thực tế |
| **Carrier, late collisions** | Vấn đề tín hiệu carrier hoặc collision ở hệ Ethernet phù hợp | Half duplex/mismatch, PHY, thiết bị cũ | Mạng Ethernet full duplex hiện đại thông thường không dùng collision như cơ chế gửi |
| **FEC corrected/uncorrected** | Lỗi bit ở lớp mã sửa lỗi đã sửa được hoặc không sửa được, trên các liên kết hỗ trợ FEC | Chất lượng tín hiệu quang/PHY, FEC mode/mismatch | Corrected tăng **không đồng nghĩa packet loss**; uncorrected cần đối chiếu CRC, symbol lỗi, link flap |

### Tại sao các con số có thể không “khớp”?

Một frame nhận bị CRC sai có thể làm tăng **cả** `rx_crc_errors` và `rx_errors`. Một gói bị bỏ trước khi vào stack có thể làm tăng discard nhưng không tăng CRC. Driver có thể ghi nhận bộ đếm ở **PHY**, **MAC**, **hàng đợi NIC** hoặc **stack hệ điều hành**, với quy tắc khác nhau về frame lỗi có nằm trong `rx_packets` hay không.

Vì vậy:

1. Không tính “tổng lỗi = RX errors + CRC + drops” nếu chưa biết chúng độc lập.
2. Không so trực tiếp hai bộ đếm khác tầng mà không biết định nghĩa và vị trí đo.
3. Khi cùng chỉ số có tên khác nhau ở hai thiết bị, kiểm tra mô tả của driver/hãng trước khi diễn giải.
4. Bộ đếm bằng 0 **chưa chứng minh** đường truyền hoàn toàn sạch: phần cứng hoặc driver có thể không cung cấp thống kê chi tiết, và lỗi có thể ở interface khác.

## 3. Đọc bộ đếm trên Linux, Windows và switch

### 3.1. Linux: bắt đầu từ interface đang vận chuyển lưu lượng

Lệnh ví dụ dưới đây đọc trạng thái, không sửa cấu hình. Thay `enp1s0` bằng đúng tên card, interface vật lý hay thành viên LAG cần điều tra.

~~~bash
# Trạng thái liên kết và địa chỉ
ip -br link show dev enp1s0

# Thống kê RX/TX cơ bản; -s -s có thể hiển thị các lỗi con
ip -s -s link show dev enp1s0

# Trạng thái PHY/link được driver thông báo: speed, duplex, auto-negotiation
ethtool enp1s0

# Bộ đếm chuyên biệt theo NIC/driver, tên có thể khác nhau
ethtool -S enp1s0

# Xem riêng các dòng nhiều khả năng liên quan
ethtool -S enp1s0 | grep -Ei 'crc|fcs|error|drop|discard|miss|over|fifo|carrier|fec'

# Thống kê chuẩn của nhân Linux (khi hệ thống có sysfs này)
cat /sys/class/net/enp1s0/statistics/rx_errors
cat /sys/class/net/enp1s0/statistics/tx_errors
cat /sys/class/net/enp1s0/statistics/rx_dropped
cat /sys/class/net/enp1s0/statistics/tx_dropped
cat /sys/class/net/enp1s0/statistics/rx_crc_errors
~~~

Các thống kê chuẩn `/sys/class/net/.../statistics/` không nhất thiết được driver phần cứng cập nhật đầy đủ ở mức chi tiết. `ethtool -S` có thể cho các bộ đếm theo từng hàng đợi RX/TX, port-level, PHY hoặc driver; cách đặt tên hoàn toàn phụ thuộc thiết bị. Đọc bằng chứng từ **cổng vật lý đang mang luồng thực** nếu máy dùng bond, bridge, VLAN, SR-IOV hoặc card ảo.

Khi nghi ngờ sự kiện link flap, driver reset hay firmware:

~~~bash
# Tìm thông điệp kernel gần thời điểm người dùng báo lỗi
journalctl -k --since '2026-12-08 09:00:00' | grep -Ei 'link|carrier|reset|firmware|watchdog|timeout'

# Nhận diện driver và firmware (đọc thông tin)
ethtool -i enp1s0
~~~

Giờ trong ví dụ là mốc minh họa; dùng thời gian và múi giờ phù hợp với sự cố. Các lệnh đòi quyền xem NIC/journal tùy môi trường; nếu `ethtool` chưa cài, sử dụng công cụ hệ điều hành sẵn có và nguồn monitoring.

### 3.2. Windows: đối chiếu thống kê và trạng thái adapter

~~~powershell
# Tìm đúng adapter và tốc độ link được hệ điều hành báo
Get-NetAdapter | Format-Table Name, Status, LinkSpeed, InterfaceDescription

# Tìm bộ đếm packet/byte, error và discard
Get-NetAdapterStatistics -Name "Ethernet" | Format-List *

# Thông tin card, driver và trạng thái kết nối
Get-NetAdapter -Name "Ethernet" | Format-List *
~~~

Tên adapter có thể là `Ethernet 2`, tên Wi-Fi hoặc tên đã đổi; dùng kết quả `Get-NetAdapter` để chọn đúng interface. Các thuộc tính thường gặp gồm `ReceivedPacketErrors`, `OutboundPacketErrors`, `ReceivedDiscardedPackets` và `OutboundDiscardedPackets`. Tùy NIC/driver, PowerShell không cung cấp bộ đếm CRC riêng; cần công cụ của hãng card, giám sát switch/AP hoặc telemetry phù hợp.

Khi adapter đang chạy trên máy ảo, bộ đếm của **vNIC** có thể chỉ phản ánh đường ảo; lỗi cáp, module quang hoặc port switch nằm ở **pNIC của hypervisor** hoặc switch vật lý. Không lấy thống kê vNIC sạch để phủ nhận lỗi trên uplink vật lý.

### 3.3. Switch: đọc port nào, câu hỏi nào?

Ví dụ trên một số thiết bị Cisco IOS/IOS XE có thể dùng:

~~~text
show interfaces GigabitEthernet1/0/24
show interfaces counters errors
~~~

Lệnh, tên cổng và hiển thị thay đổi theo nền tảng. Trên nền tảng khác, dùng lệnh tương ứng để xem **port status, speed/duplex, CRC/FCS, input errors, output errors, input/output drops, discards, link flap, optical diagnostics**. Nên ghi tên thiết bị, slot/port và tên interface đúng từ sơ đồ kết nối hoặc giám sát.

**Điểm cần đối chiếu ở switch:** Cùng một cửa sổ thời gian, hãy so RX trên cổng switch với TX phía máy nối vào cổng đó, rồi TX của switch với RX của máy. Nếu có LAG/port-channel, kiểm tra **từng member**; thống kê trên interface tổng hợp có thể che một nhánh lỗi.

### 3.4. Quang và tốc độ cao

Đối với liên kết quang hoặc Ethernet tốc độ cao, có thể cần quan sát **DOM/DDM** (công suất quang RX/TX, nhiệt độ, điện áp nếu module hỗ trợ), lỗi PHY/PCS, **FEC corrected/uncorrected**, trạng thái mất tín hiệu và tương thích module. Trên Linux:

~~~bash
# Chỉ khi NIC, driver và module hỗ trợ đọc EEPROM/DOM
ethtool -m enp1s0
~~~

Không có thông số quang do driver không hỗ trợ **không tự chứng minh** module tốt hoặc xấu. Giá trị công suất chỉ có ý nghĩa khi so với đặc tính module, suy hao đường truyền và ngưỡng do nhà sản xuất công bố. Đừng tự đổi FEC mode hoặc tốc độ trong giờ vận hành chỉ vì corrected counter đang tăng.

## 4. Quan trọng hơn tổng số: tốc độ tăng trong cùng cửa sổ thời gian

Bộ đếm thường tăng dần trong thời gian interface hoặc thiết bị chạy. Nếu thấy `CRC=2.400`, bạn **chưa biết** đây là 2.400 lỗi vừa xảy ra trong một phút hay lỗi tích lũy nhiều tháng.

Hãy ghi hai ảnh chụp cách nhau một khoảng cố định, chẳng hạn **5 phút**, ở cả hai đầu liên kết và so cùng mốc thời gian:

| Bộ đếm cổng switch S (chiều RX từ host H) | 10:00 | 10:05 | Mức tăng trong 5 phút |
| --- | ---: | ---: | ---: |
| RX packets | 1.000.000 | 1.400.000 | +400.000 |
| RX errors (tổng) | 150 | 245 | +95 |
| RX CRC/FCS errors (một thành phần của RX errors) | 120 | 200 | +80 |
| RX dropped | 20 | 20 | +0 |
| TX packets | 900.000 | 1.230.000 | +330.000 |
| TX dropped | 100 | 640 | +540 |

Từ ví dụ này:

- **CRC tăng 80 frame/5 phút**, tương ứng trung bình `80 / 300 = 0,267` frame lỗi/giây.
- Nếu dùng chênh lệch RX packets làm mẫu số tham khảo, mức lỗi CRC xấp xỉ `80 / 400.000 × 100% = 0,02%`. Đây là **tỷ lệ tham khảo**, bởi một số NIC đếm packet nhận tốt và packet lỗi theo cách khác nhau; mẫu số thực của mọi frame nhận có thể không trùng `RX packets`.
- **TX dropped tăng 540 gói/5 phút**, cùng thời gian có 330.000 TX packets tăng thêm; tỷ lệ tham khảo xấp xỉ `0,16%`, nhưng phải xác định vị trí drop và cách đếm trước khi so sánh trực tiếp.
- Không cộng `+95 RX errors` với `+80 CRC` để ra `175` lỗi: CRC có thể đã **nằm trong** 95 RX errors.
- Sự xuất hiện đồng thời CRC và TX drops **không chứng minh** một nguyên nhân chung. Cần tìm quan hệ thời gian, chiều lưu lượng và log.

### Công thức và cách dùng

Với một bộ đếm lũy kế `C`:

~~~text
ΔC = C(t2) − C(t1)
Tốc độ lỗi (lỗi/giây) = ΔC / (t2 − t1 tính bằng giây)
Tỷ lệ tham khảo (%) ≈ Δ lỗi / Δ tổng frame hoặc packet phù hợp × 100
~~~

**Chú ý cách chọn mẫu số:** Với lỗi nhận, nếu hệ thống báo `rx_packets` chỉ đếm frame nhận hợp lệ thì dùng `Δrx_packets + Δframe_lỗi` (nếu biết hai đại lượng không đếm trùng) có thể sát tổng frame nhận hơn. Nếu chưa rõ tài liệu driver/ASIC, ghi “tỷ lệ tham khảo” và ưu tiên **mức tăng tuyệt đối + lưu lượng + mức ảnh hưởng nghiệp vụ**.

Để tránh kết luận sai, cần xét thêm:

1. **Chỉ số chưa tăng**: số cũ lớn không nhất thiết gây sự cố hiện tại.
2. **Lưu lượng khác nhau**: 100 lỗi ở 100.000 frame và ở 100 triệu frame có ý nghĩa vận hành rất khác.
3. **Chênh lệch thời gian**: đừng so cổng A đo 5 phút với cổng B đo 1 giờ.
4. **Reset hoặc wrap**: số giảm có thể do reboot, driver reload, port reset, clear counters hoặc bộ đếm giới hạn bit; khi đó không lấy chênh lệch âm làm tốc độ lỗi.
5. **Bursts**: trung bình 5 phút có thể che một burst 2 giây gây timeout. Nếu có monitoring, dùng chu kỳ ngắn hơn và kiểm tra cực đại/timestamp, nhưng tránh làm quá tải hệ thống thu thập.
6. **Thay đổi topology**: nếu cable/module/port vừa được thay hoặc LAG failover, phải tách chuỗi quan sát trước và sau thay đổi.

Không cần xóa bộ đếm để có số liệu mới. Chụp lại `t1` và `t2` là đủ để tính delta mà vẫn giữ được dấu vết điều tra.

## 5. Diễn giải theo nhóm dấu hiệu

### 5.1. CRC/FCS tăng: ưu tiên kiểm tra tín hiệu trên chiều nhận

Ở Ethernet, frame dùng **Frame Check Sequence (FCS)** giúp bên nhận phát hiện lỗi bit trong frame. Nếu CRC/FCS của một port tăng liên tục khi có lưu lượng, đó là bằng chứng frame tới **port nhận** đã bị sai ở mức liên kết.

Các nhóm cần xét:

- Cáp đồng hỏng, đầu bấm kém, tiếp xúc chập chờn, vượt thông số chiều dài/chất lượng hoặc nhiễu điện từ.
- Module quang, connector bẩn/kém, suy hao cao, công suất quang nhận ngoài dải khuyến nghị, dây quang lỗi hoặc thiết bị quang/PHY gặp trục trặc.
- PHY/NIC ở đầu phát hoặc đầu nhận, driver/firmware liên quan, tốc độ/duplex không tương thích ở môi trường có nguy cơ mismatch.
- Trạng thái link flap, retrain hoặc FEC uncorrected nếu sử dụng công nghệ liên quan.

**Vị trí quan sát quyết định hướng điều tra:** Nếu CRC trên **RX của switch** tăng còn RX trên host không tăng, ưu tiên chiều **host TX → switch RX**. Tuy nhiên, ngay cả khi host TX errors bằng 0, frame vẫn có thể bị hỏng sau khi rời host; không thể dùng “host TX sạch” để bác bỏ vấn đề trên chiều đó.

Nếu chỉ một trong bốn thành viên LAG có CRC tăng, hãy xác định traffic hash tới thành viên đó và kiểm tra đường vật lý riêng của member trước khi đụng cấu hình bond toàn bộ.

### 5.2. RX errors tăng nhưng CRC không tăng

Đọc các bộ đếm chi tiết như `rx_length_errors`, `rx_frame_errors`, `rx_over_errors`, `rx_missed_errors` hoặc nhóm tương đương trên thiết bị. Ví dụ:

- **Length/frame**: dữ liệu không đúng định dạng/giới hạn frame ở điểm quan sát; cần đối chiếu MTU, cấu hình jumbo, lỗi frame thực và định nghĩa của ASIC.
- **Overrun/missed/no buffer**: NIC hoặc phần mềm không theo kịp nhịp nhận; kiểm tra RX ring, hàng đợi, CPU/interrupt, driver và lưu lượng burst.
- **Driver/PHY-specific error**: cần tài liệu bộ đếm của NIC, log reset hoặc lỗi firmware.

“RX errors tăng” **không tự xác nhận** dây cáp hỏng. Nếu CRC/FCS bằng 0 và số missed/no-buffer tăng theo tải cao, khả năng thiếu tài nguyên nhận có thể đáng điều tra hơn.

### 5.3. RX dropped tăng, không có CRC

Đây thường là dấu hiệu cần kiểm tra **vị trí drop** và **tài nguyên nhận**:

- NIC ring không đủ chỗ ở một thời điểm, interrupt/CPU xử lý chậm, backlog của kernel hoặc ứng dụng không đọc kịp.
- Lọc frame theo cấu hình phần cứng/phần mềm hoặc loại gói không được xử lý; một số discard có thể là hành vi dự kiến.
- Sai lệch giữa bộ đếm NIC, driver, kernel và interface logic: hệ thống có thể ghi “dropped” ở nhiều giai đoạn với cách tính khác nhau.

Tập trung vào **tăng khi nào**: tăng theo burst trong giờ cao điểm hay tăng đều lúc mạng rảnh. Đối chiếu load CPU, NIC queue-specific counters, log kernel và metric ứng dụng. Nếu bắt gói tại tầng kernel, frame bị NIC loại bỏ **trước** khi lên kernel có thể không xuất hiện trong file pcap.

### 5.4. TX errors và TX dropped tăng

**TX errors** có thể là carrier, aborted transmission, timeout, driver hoặc PHY tùy nền tảng. Xem counter con và log link/reset. **TX dropped** có thể phát sinh tại hàng đợi phần mềm, qdisc, NIC ring hoặc switch egress queue khi vượt khả năng gửi, đặc biệt trong **microburst**.

Trên Linux, nếu đang khảo sát drops tại hàng đợi phần mềm:

~~~bash
# Đọc số liệu qdisc trên interface
tc -s qdisc show dev enp1s0
~~~

Lệnh này không nhất thiết bao quát mọi drop ở ASIC switch hoặc phần cứng NIC. Trên switch, nên xem **egress queue drops/discards, QoS/policer, độ sử dụng cổng, tốc độ uplink/downlink** theo thời gian. Một cổng RX 10 Gbit/s truyền sang egress 1 Gbit/s có thể tạo drop do nghẽn dù CRC cả hai cổng bằng 0.

**Định hướng:** Nếu TX dropped tăng cùng thời điểm tải lên cao và CRC không tăng, kiểm tra congestion/queue trước. Nếu TX errors là carrier/timeout kèm link flap ở mức PHY, kiểm tra liên kết và driver trước.

### 5.5. FEC: corrected khác uncorrected

Trên các đường quang/tốc độ cao có **Forward Error Correction (FEC)**, bit lỗi có thể được sửa trước khi frame đi tới tầng MAC.

- **Corrected codewords tăng**: tầng PHY đã sửa được lỗi trong khả năng FEC. Nó là tín hiệu về chất lượng đường, **không tự bằng packet loss**.
- **Uncorrected codewords tăng**: FEC không sửa được một phần lỗi; cần đối chiếu với CRC/FCS, link flap, packet loss và ngưỡng cảnh báo của thiết bị.
- Không so số codeword với số packet theo tỷ lệ 1:1, vì codeword và Ethernet frame là hai đơn vị khác nhau.

Nếu corrected tăng nhanh hoặc tiến sát ngưỡng vendor khuyến cáo, cần theo dõi chất lượng tín hiệu ngay cả khi người dùng chưa báo lỗi. Không dùng một ngưỡng “CRC/FEC chấp nhận được” cho mọi chuẩn tốc độ, giao diện và yêu cầu dịch vụ.

## 6. Liên hệ với công cụ IP, TCP và HTTP: tránh gán nhầm nguyên nhân

Bộ đếm vật lý giúp đặt câu hỏi **có lỗi hay mất frame ở đâu và trong thời gian nào**. Các công cụ tầng cao cho biết **phiên hoặc thao tác nào chịu ảnh hưởng**:

| Quan sát đồng thời | Bước phân biệt hữu ích |
| --- | --- |
| CRC trên switch RX tăng theo lỗi truyền file; TCP retransmission tăng cùng lúc | So thời điểm/chiều luồng, capture tại hai đầu và xác định frame hỏng trên hướng truyền; kiểm tra vật lý có trọng tâm |
| CRC và error/drop không tăng; DNS báo SERVFAIL | Điều tra resolver/đường DNS; không mặc định hỏng cáp |
| RX missed/dropped tăng lúc CPU cao và traffic burst; không có CRC | Đọc NIC queue/driver/CPU, so tải và số lần drop; kiểm tra khả năng quá tải đường nhận |
| Switch egress dropped tăng lúc uplink đầy; CRC sạch | Kiểm tra queue, microburst, rate limit/QoS, lưu lượng và oversubscription |
| TCP probe thông, TLS chứng chỉ lỗi | Sang SNI, SAN, CA, certificate chain, thời gian hệ thống; không coi CRC bằng 0 là chứng cứ TLS tốt |
| HTTP 503 sau khi TCP/TLS hoàn tất; lỗi vật lý không tăng | Đối chiếu reverse proxy/backend và request ID; lỗi có thể nằm ở lớp ứng dụng |
| Link flap cùng thời gian nhiều luồng TCP rớt, CRC không tăng | Kiểm tra log carrier/PHY, power/module/port và thay đổi link; link down có thể xảy ra không kèm CRC |

**Ping không phải máy đo CRC.** Ping timeout có thể do ICMP bị chặn/rate limit; ping thành công không loại trừ lỗi frame gián đoạn. Tương tự, các phép thử throughput tăng tải trên mạng sản xuất có thể làm nặng sự cố; chỉ thực hiện theo kế hoạch được phép và với mức lưu lượng an toàn.

**Packet capture cũng có giới hạn:** NIC thường loại frame Ethernet có FCS sai trước khi đẩy lên hệ điều hành, do đó tcpdump/Wireshark trên host có thể **không nhìn thấy** frame CRC lỗi. Ngay cả khi nhìn thấy TCP retransmission, điều đó chưa chứng minh lỗi ở tầng vật lý: retransmission còn có thể do nghẽn, lọc, queue drop hoặc vấn đề đường về. Đối chiếu thống kê NIC, switch và capture tại các điểm quan sát độc lập.

## 7. Quy trình khoanh vùng bằng bộ đếm

Thay vì mở nhiều lệnh không có mục tiêu, thực hiện các bước sau:

1. **Xác định triệu chứng và phạm vi.** Ghi người dùng/ứng dụng, URL hoặc IP:port, vị trí, VLAN/đường mạng, thời điểm lỗi và nguồn đối chứng hoạt động tốt. Phân biệt lỗi ở một máy, một cổng, một nhánh hay nhiều điểm độc lập.
2. **Vẽ tối thiểu hướng luồng.** Chỉ ra máy nguồn, NIC, switch port, uplink/LAG, thiết bị trung gian và đích. Xác định **RX/TX của thiết bị nào** ứng với chiều luồng đang lỗi.
3. **Chụp baseline ban đầu.** Ghi interface thật, trạng thái link, speed/duplex/FEC (nếu có), rx_packets, tx_packets, CRC/FCS, RX/TX errors, RX/TX drops và log link flap. Dùng cùng múi giờ.
4. **Đo lần hai trong lúc tái hiện.** Sau một khoảng thời gian xác định, chụp lại các chỉ số tại **cả hai đầu**; tính delta và so với lượng frame/gói tăng thêm. Nếu thiết bị reset hoặc counter bị xóa, tạo baseline mới và ghi rõ khoảng bị gián đoạn.
5. **Phân loại dấu hiệu.** CRC/FCS → kiểm tra hướng vật lý; missed/overrun → tài nguyên nhận; TX drops → hàng đợi/egress; link flap → carrier/PHY; không tăng lỗi → kiểm tra lớp IP/DNS/TCP/TLS/HTTP và các interface khác.
6. **Xác minh bằng nguồn thứ hai.** Đối chiếu log switch, NIC/driver, quang/FEC, telemetry, packet capture phù hợp và điểm tốt đối chứng. Đừng dựa một bộ đếm đơn lẻ.
7. **Nêu giả thuyết kèm giới hạn.** Nói rõ thiết bị/cổng/chiều, lỗi tăng trong khoảng nào, liên quan triệu chứng ra sao và điều chưa được xác minh.
8. **Chỉ đề xuất thay đổi sau khi có bằng chứng.** Kiểm tra cáp, làm sạch connector quang, chuyển port, thay module, đổi cấu hình speed/FEC, cập nhật driver hoặc điều chỉnh queue đều có thể gián đoạn kết nối; áp dụng theo quy trình vận hành và kế hoạch giảm thiểu rủi ro.

### Sơ đồ chọn nhánh điều tra

~~~text
Link up nhưng ứng dụng chậm/mất gói?
       |
       +-- Có link flap / carrier down đúng thời gian lỗi?
       |       +-- Có → kiểm tra liên kết, module, port, nguồn, driver
       |
       +-- CRC/FCS đang tăng trên RX của port?
       |       +-- Có → xét chiều peer TX → port RX; cáp/quang/PHY/FEC
       |
       +-- RX errors tăng, CRC không tăng?
       |       +-- Có → đọc lỗi con: length/frame/overrun/missed/driver
       |
       +-- RX/TX drops tăng?
       |       +-- Có → xác định queue/buffer/policy/egress congestion
       |
       +-- Không thấy tăng lỗi ở port đang xét?
               +-- Kiểm tra port khác, LAG member, đường đi IP/DNS/TCP/
                   TLS/HTTP và log ứng dụng; không kết luận mạng hoàn hảo
~~~

## 8. Tình huống thực hành có lời giải

### Tình huống A: Một nhánh cáp có CRC tăng liên tục

**Bối cảnh giả định:** Máy quét mã vạch H kết nối qua Ethernet tới cổng S của switch kho. Người dùng báo đồng bộ dữ liệu đôi khi bị ngắt. Bộ phận trực ca có các số liệu:

| Quan sát từ 14:00 đến 14:05 | Giá trị |
| --- | --- |
| Switch S: link | Up 1 Gbit/s, full duplex |
| Switch S: RX CRC/FCS | 12 → 322 (**+310**) |
| Switch S: RX errors | 20 → 334 (**+314**) |
| Switch S: TX errors / TX drops | Không tăng |
| Host H: RX CRC | Không tăng |
| TCP trên H | Có retransmission tăng trong khoảng xảy ra triệu chứng |
| Cổng cùng loại ở máy bên cạnh | CRC không tăng trong cùng cửa sổ |

**Nhận định:** Có bằng chứng **lỗi frame theo hướng H TX → switch S RX**, phù hợp với triệu chứng gián đoạn. Vị trí vật lý nào gây lỗi **chưa xác định**: NIC phát trên H, đầu nối, cáp, port/module thu trên S hoặc yếu tố môi trường đều là ứng viên.

**Bước kiểm chứng:** Kiểm tra log link flap, bộ đếm lỗi con của host và switch, điều kiện cáp/đầu nối và sự kiện gần đây; nếu có phép thử thay cáp/port được phê duyệt, đo lại **cùng lưu lượng và cùng cửa sổ thời gian** trước/sau để tìm biến làm CRC ngừng tăng. Không tuyên bố “đã sửa” chỉ vì cổng còn link up hoặc sau một lần ping thành công.

### Tình huống B: RX dropped tăng mà CRC vẫn bằng 0

**Bối cảnh giả định:** Máy chủ xử lý sự kiện có NIC 10 Gbit/s. Trong giờ cao điểm, số nhận tăng nhiều và ứng dụng báo mất một phần bản tin UDP.

| Bộ đếm/quan sát | Trong 10 phút |
| --- | --- |
| RX CRC/FCS | +0 |
| RX missed/no buffer | +8.500 |
| RX dropped | +8.600 |
| CPU hoặc hàng đợi xử lý | Tăng đột biến trùng với thời điểm lỗi |
| Link flap | Không ghi nhận |

**Nhận định:** Dữ liệu hướng tới khả năng **không đủ tài nguyên xử lý nhận hoặc burst quá nhanh**, chưa có chứng cứ lỗi cáp. Tuy nhiên, cần xem tài liệu driver để biết `missed` có nằm trong `dropped` hay không.

**Bước kiểm chứng:** Đọc `ethtool -S` theo từng RX queue, xem CPU/interrupt/driver, socket receive buffer và log ứng dụng. Đo có kiểm soát để xác định queue nào quá tải; không tự tăng mọi buffer hay thay cáp chỉ vì thấy “packet loss”.

### Tình huống C: Egress queue drop trên cổng uplink

**Bối cảnh giả định:** Bốn máy gửi dữ liệu vào switch qua cổng 10 Gbit/s, nhưng uplink ra ngoài chỉ có 1 Gbit/s. Trên uplink, **TX dropped tăng nhanh khi có burst**, trong khi CRC/FCS và RX errors trên các cổng đều không tăng.

**Nhận định:** Nghẽn tại **hàng đợi gửi/egress** là giả thuyết ưu tiên; điều này không đòi hỏi frame vật lý bị CRC lỗi. Kiểm tra tốc độ uplink, byte/packet rate theo thời gian ngắn, QoS, policer và chính sách ứng dụng; xác định gói bị bỏ thuộc nhóm lưu lượng nào. Nếu xác nhận do oversubscription, hướng xử lý có thể gồm phân bổ băng thông hoặc điều tiết burst theo quy trình quản lý thay đổi.

### Tình huống D: Tất cả counter sạch nhưng HTTPS vẫn lỗi

**Bối cảnh giả định:** Card và switch không có sự tăng đáng kể CRC, RX/TX errors hay drops trong lúc người dùng truy cập `https://app.example.com`. Trình duyệt báo lỗi chứng chỉ TLS; cùng mạng và IP đích, `curl -v` xác nhận tên chứng chỉ không khớp hostname.

**Nhận định:** Tập trung ở **TLS/SNI/chứng chỉ**, không có bằng chứng trong phép thử này cho lỗi vật lý. Dù vậy, counter sạch không đủ để tuyên bố mọi nhánh mạng đều tốt; chỉ phát biểu đúng với interface và cửa sổ đã đo. Bước tiếp theo là đối chiếu hostname, chứng chỉ, reverse proxy/CDN và cấu hình virtual host.

## 9. Mẫu ghi chép khi bàn giao sự cố

~~~text
Thời điểm và múi giờ: ...
Triệu chứng người dùng + thao tác kiểm tra: ...
Phạm vi: một máy / cổng / VLAN / site / tuyến / nhiều điểm độc lập
Sơ đồ hướng lưu lượng: host NIC TX ↔ switch port RX, ...
Thiết bị, interface vật lý, speed/duplex, FEC: ...
Nguồn dữ liệu: ip/ethtool, PowerShell, switch, monitoring, log

Điểm t1: ...
Điểm t2: ...
Delta RX packets / TX packets: ...
Delta CRC/FCS: ...
Delta RX errors và các lỗi con: ...
Delta TX errors và các lỗi con: ...
Delta RX/TX dropped/discards: ...
Link flap / RX-TX quang / FEC: ...
Điểm tốt đối chứng: ...

Sự kiện cùng thời điểm (TCP retransmission, DNS, HTTP, ứng dụng): ...
Nhận định được bằng chứng hỗ trợ: ...
Giới hạn: bộ đếm nào không hỗ trợ, chiều nào chưa đo, log nào chưa có
Giả thuyết ưu tiên và phép thử phân biệt tiếp theo: ...
Đội sở hữu và mốc cập nhật: ...
~~~

Khi gửi báo cáo, tránh đính kèm thông tin khách hàng, token, cookie, mật khẩu hoặc packet capture chứa dữ liệu nhạy cảm. Giữ lại số liệu cần thiết, mốc thời gian, đơn vị đo và ngữ cảnh thiết bị. Nếu việc kiểm tra đòi thao tác trên port sản xuất, nên có kế hoạch thay đổi và cách đánh giá trước/sau rõ ràng.

## 10. Câu hỏi tự kiểm tra

**Câu 1.** Switch báo `CRC = 3.500`, nhưng số này không tăng trong 30 phút lỗi ứng dụng. Có thể khẳng định dây cáp đang hỏng?

**Gợi ý trả lời:** Chưa. Đây có thể là lỗi cũ; cần đối chiếu tốc độ tăng tại đúng cổng và khoảng thời gian, log link flap, hướng luồng và các nguồn khác. Nếu không có dấu hiệu lỗi liên kết hiện tại, tiếp tục kiểm tra những tầng phù hợp với triệu chứng.

**Câu 2.** RX errors tăng 120 và RX CRC tăng 100 trong cùng phút. Có thể báo “220 gói lỗi” không?

**Gợi ý trả lời:** Không. CRC có thể là một nhóm con của RX errors; phải biết định nghĩa trước khi cộng. Có thể ghi “RX errors +120, trong đó CRC +100 theo thống kê của thiết bị” nếu bộ đếm xác nhận quan hệ bao hàm.

**Câu 3.** RX CRC trên switch tăng, RX CRC của máy chủ không tăng. Bạn điều tra chiều nào trước?

**Gợi ý trả lời:** Chiều **máy chủ phát → switch nhận**, với các ứng viên gồm NIC đầu phát, cáp/module, đầu nối và cổng switch nhận. Đối chiếu log/metric hai đầu và đo lại sau phép kiểm chứng có kiểm soát.

**Câu 4.** TX dropped tăng ở uplink khi lưu lượng dồn vào, CRC/FCS bằng 0. Có cần thay cáp trước tiên?

**Gợi ý trả lời:** Không có bằng chứng ưu tiên thay cáp. Kiểm tra congestion, egress queue/QoS, port utilization, burst và tốc độ đầu vào/đầu ra.

**Câu 5.** FEC corrected tăng nhưng FEC uncorrected và CRC vẫn bằng 0. Có thể coi số corrected là số packet loss?

**Gợi ý trả lời:** Không. Corrected là số lỗi/codeword đã sửa theo khả năng FEC, không tương ứng 1:1 với packet bị mất. Theo dõi xu hướng và đối chiếu ngưỡng nhà sản xuất, uncorrected, CRC, chất lượng quang và triệu chứng thực.

**Bài thực hành cuối bài:** Chọn một liên kết được phép quan sát, xác định hai đầu và chiều lưu lượng; chụp các bộ đếm RX/TX/CRC/dropped của **đúng interface** hai lần trong cùng khoảng thời gian. Tính mức tăng, ghi điểm đối chứng, chọn ít nhất một giả thuyết có thể kiểm chứng và thiết kế **một phép thử phân biệt** mà không làm gián đoạn sản xuất. Kết luận phải nói rõ **bằng chứng quan sát được**, **điều chưa xác minh** và **lý do chọn bước tiếp theo**.
