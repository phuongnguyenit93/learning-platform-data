# Phát hiện link chập chờn, module quang lỗi và nguồn điện không ổn định

Trong mô-đun **NETWORK_TROUBLESHOOTING**, một sự cố như “mạng mất ngẫu nhiên vài giây” rất dễ bị quy nhầm cho DNS, routing hoặc dịch vụ ứng dụng. Thực tế, nguyên nhân có thể bắt đầu ngay ở **liên kết vật lý**: dây/cổng tiếp xúc kém, đường quang suy hao, module SFP quá nhiệt, thiết bị mất nguồn chốc lát hoặc PoE cấp điện không đủ. Bài học thuộc chương **Liên kết vật lý** này hướng dẫn thu thập dấu vết, kiểm tra hai đầu của đường truyền và kiểm chứng giả thuyết có hệ thống, thay vì thay dây, đổi module, tắt cổng hoặc sửa cấu hình theo phỏng đoán.

Điểm mấu chốt: **link up/down, lỗi frame, cảnh báo quang và sự kiện nguồn là những loại bằng chứng khác nhau**. Chúng có thể đồng thời xuất hiện nhưng không nhất thiết cùng một nguyên nhân. Cần ghép chúng theo thời gian, theo đúng cổng và đúng chiều truyền trước khi quyết định hành động.

## 1. Mục tiêu học tập và phạm vi

Sau bài này, bạn có thể:

1. Nhận biết sự khác nhau giữa **link flap** (trạng thái liên kết lên/xuống lặp lại), **liên kết vẫn up nhưng có lỗi truyền dẫn**, lỗi chuyển mạch/tuyến và dịch vụ ở tầng cao.
2. Xác định cặp cổng kết nối thật sự, thu thập trạng thái **administrative/operational**, thời gian thay đổi, bộ đếm lỗi, log thiết bị và nguồn điện ở **cả hai đầu**.
3. Đọc các thông số module quang **DOM/DDM** như Rx/Tx optical power, nhiệt độ, điện áp cấp và bias current; so với ngưỡng của **đúng module**, không áp dụng một mức dBm chung.
4. Phân biệt dấu hiệu suy hao quang, lỗi cáp/đầu nối, không tương thích module/speed/FEC và tình huống mất nguồn/PoE.
5. Lập giả thuyết, thực hiện một thay đổi cô lập trong cửa sổ bảo trì được phép và đo lại bằng cùng bộ chỉ số.
6. Viết biên bản có timeline, bằng chứng, mức chắc chắn và giới hạn chẩn đoán để phối hợp với người phụ trách thiết bị.

Phạm vi trọng tâm là **Ethernet đồng và quang** trong mạng doanh nghiệp/trung tâm dữ liệu, cùng thiết bị dùng **PoE**. Nhiều khái niệm cũng dùng được với các công nghệ liên kết khác, nhưng lệnh và ngưỡng cụ thể phụ thuộc nhà sản xuất, mẫu thiết bị, firmware và chuẩn kết nối.

## 2. Hình dung chuỗi vật lý trước khi tìm lỗi

Một kết nối nhìn đơn giản trên sơ đồ logic thực tế có thể đi qua nhiều thành phần:

```mermaid
flowchart LR
    A[Thiết bị A / NIC / switch port] --> B[Transceiver hoặc cổng đồng A]
    B --> C[Patch cord / DAC / AOC]
    C --> D[ODF / patch panel / đường cáp]
    D --> E[Patch cord / đầu nối]
    E --> F[Transceiver hoặc cổng đồng B]
    F --> G[Thiết bị B / switch port]
    P1[Nguồn / PSU / UPS A] -. cấp điện .-> A
    P2[Nguồn / PSU / UPS B] -. cấp điện .-> G
```

Với quang hai sợi, mỗi chiều có đường **Tx của một đầu đến Rx đầu kia**. Với BiDi một sợi, hai chiều dùng bước sóng phù hợp và module phải được ghép đúng cặp. Với DAC (cáp đồng gắn trực tiếp), AOC (cáp quang chủ động) hoặc Ethernet đồng RJ45, cách kiểm tra module và suy hao quang sẽ khác nhau.

**Phân biệt lớp quan sát:**

| Lớp/điểm quan sát | Câu hỏi | Bằng chứng nên tìm |
| --- | --- | --- |
| Nguồn và phần cứng | Thiết bị/cổng có đủ điện và ổn định không? | PSU/UPS, PoE, nhiệt độ, log khởi động lại, reset cổng/ASIC |
| PHY và medium | Có tín hiệu/link, tốc độ, duplex/FEC phù hợp không? | Carrier/LOS, negotiated speed, autoneg, PCS/FEC, link transitions |
| Ethernet frame | Có frame lỗi hoặc bị loại bỏ không? | CRC/FCS, symbol/alignment, errored frames, drop/discard với ngữ cảnh |
| Switching/VLAN/LACP | Link vật lý up nhưng luồng dữ liệu có được chuyển tiếp không? | STP, LACP, VLAN, MAC learning, policy, log |
| IP đến HTTP | Có route và phản hồi từ dịch vụ không? | Route, TCP handshake, TLS, HTTP, log ứng dụng |

**Link vật lý up không chứng minh toàn bộ đường truyền khỏe.** Ngược lại, HTTP timeout không chứng minh link đã down. Một trạm có thể mất route hoặc DNS trong khi carrier liên tục up; một đường cáp lỗi có thể tạo retransmission TCP và timeout ứng dụng dù hệ điều hành không ghi nhận link down.

## 3. Nhận diện triệu chứng đúng trước khi chạm vào cáp

### 3.1. Link flap thực sự là gì?

Link flap là **operational state** (trạng thái hoạt động vật lý) chuyển từ up sang down rồi lên lại, có thể lặp nhiều lần. Dấu hiệu điển hình:

- Log cổng hiển thị `link down` rồi `link up` hoặc `carrier lost`/`carrier acquired`.
- Bộ đếm `link transitions` tăng theo thời gian, hoặc `last link change`/`last flapped` cập nhật.
- Cổng mất kết nối vài giây; các tầng trên đồng thời tái lập phiên LACP, STP, routing adjacency hoặc kết nối ứng dụng.
- Bản ghi down/up có ở một hoặc cả hai đầu; khác biệt là manh mối, không tự xác định đầu hỏng.

**Không nhầm với:**

- `administratively down`: cổng bị tắt bởi cấu hình hoặc thao tác quản trị; cần xem audit/config change.
- `err-disabled`/shutdown do cơ chế bảo vệ: có thể do lỗi quang, BPDU guard, port security hoặc nhiều lý do khác; log “reason” mới chỉ ra nguồn kích hoạt.
- `line protocol down` hoặc LACP member detached trong khi PHY vẫn up: nghi tầng liên kết/chính sách, chưa phải chắc chắn mất tín hiệu.
- Link up ổn định nhưng **CRC/FCS/FEC uncorrectable** tăng: chất lượng đường có vấn đề ngay cả khi không flap.
- Ping/traceroute “mất gói”: ICMP có thể bị hạn chế/từ chối, nên cần so log/counter vật lý và phép thử dịch vụ thực.

### 3.2. Mẫu triệu chứng và giả thuyết ban đầu

| Quan sát | Khả năng cần ưu tiên | Bằng chứng phân biệt |
| --- | --- | --- |
| Hai đầu cùng thấy down/up lặp lại | Cáp/module/cổng, thay đổi PHY, mất điện một đầu | Timestamp hai bên, DOM, PSU/PoE, log module reset |
| Chỉ một đầu ghi link down, đầu kia không đổi | Khác cách ghi log, một chiều lỗi, PHY/driver/port | Kiểm tra counter và trạng thái cả hai đầu; đồng bộ giờ |
| Link up ổn định, CRC/FCS tăng | Nhiễu hoặc lỗi tín hiệu/medium, module/cổng, duplex không phù hợp ở môi trường liên quan | Lỗi nào tăng, chiều nhận, negotiated speed/duplex, DOM/PCS/FEC |
| Rx optical power thấp/sát ngưỡng ở một đầu | Suy hao trên chiều quang đi tới đầu đó, connector bẩn, gãy gập, phát yếu | Tx của đầu đối diện, Rx của đầu này, đo quang và kiểm tra tuyến |
| Nhiệt độ module tăng, rồi xuất hiện lỗi | Quá nhiệt, thông gió kém, module suy giảm | DOM trend, sensor nhiệt cổng/chassis, alarm và lưu lượng |
| Nhiều cổng cùng flap vào một thời điểm | PSU, PDU/UPS, PoE budget, reboot line card, lỗi chung | Log nguồn/chassis, reset reason, đồng bộ timestamp từng cổng |
| Chỉ thiết bị PoE chập chờn, switch vẫn chạy | PoE cấp không đủ, cable pair/đầu nối, PD khởi động lại | PoE power draw/budget, event PD disconnect, uptime PD, port counter |
| Lỗi xuất hiện sau thay module/speed | Không tương thích optics, autoneg, FEC, cấu hình link, cáp không phù hợp | Part number, tốc độ, wavelength, media, firmware, alarm |

Một chỉ số bất thường đơn lẻ thường chỉ đủ **nêu giả thuyết**. Ví dụ, counter `input errors` có thể gộp nhiều loại lỗi tùy nền tảng; cần đọc tài liệu diễn giải riêng của thiết bị hoặc bộ đếm thành phần.

## 4. Quy trình khoanh vùng có thứ tự

### Bước 0 — Chốt triệu chứng, phạm vi và thời gian

Ghi chính xác: cổng nguồn và cổng đối diện; thiết bị và số serial/asset khi phù hợp; sự cố xảy ra từ khi nào; có thay module, di chuyển dây, firmware, lịch bảo trì, sự kiện nguồn hay thay đổi tải không; người dùng thấy gì ở TCP/TLS/HTTP. Lưu thời điểm **có múi giờ**, ví dụ `2026-12-08T09:27:14+07:00`, và đối chiếu NTP giữa các thiết bị.

Nếu có nhiều cổng cùng mất, hãy lập danh sách **cùng switch, line card, PSU, UPS, PDU hoặc PoE domain** trước khi xử lý từng cổng riêng. Nếu chỉ một nhánh lỗi, ưu tiên cặp cổng/cáp của nhánh đó.

### Bước 1 — Xác nhận đường nối và hai endpoint

Đọc inventory/port description/LLDP và đối chiếu với đường cáp được cấp phép kiểm tra. LLDP là **dữ kiện nhận dạng**, không phải bằng chứng duy nhất: LLDP có thể tắt, qua patch-panel không hiện rõ hoặc không cập nhật sau chuyển cáp. Kiểm tra chính xác chiều cổng `switch-A Ethernet1/17 ↔ switch-B Ethernet1/5` và đường patch panel, không lấy tên service logic thay cho cổng vật lý.

### Bước 2 — Lấy ảnh chụp trạng thái **trước mọi thay đổi**

Tại cả hai đầu, thu:

1. Administrative state và operational/carrier state; thời điểm `last change` và số link transitions.
2. Speed/duplex/autoneg, FEC/PCS status và lane nếu thiết bị có.
3. Bộ đếm CRC/FCS, symbol errors, input/output errors, discards và FEC corrected/uncorrectable; **ghi counter cùng timestamp và uptime**.
4. Loại media/transceiver, part number, serial, loại sợi, bước sóng, phạm vi hỗ trợ và thông số DOM/DDM nếu có.
5. Log cổng, module reset, nhiệt độ, power/PSU/UPS, PoE budget, reboot reason; log ở thời điểm trước/sau sự cố.

Nếu các bộ đếm chỉ có tổng tích lũy từ khi thiết bị khởi động, không được gọi `CRC = 1000` là “lỗi vừa xảy ra”. Phải đo **delta trong cùng khoảng thời gian**, sau khi xác nhận counter không reset/wrap.

### Bước 3 — Đối chiếu theo thời gian và phần tử chung

Ghép bảng theo mốc thời gian như sau (giả định):

| Thời điểm ICT | Switch A / port 17 | Switch B / port 5 | Điểm chung / ghi chú |
| --- | --- | --- | --- |
| 09:10:02 | Rx optical alarm low | Rx bình thường | Xem chiều truyền **B → A** |
| 09:10:03 | Link down | Link down | Hai đầu mất carrier |
| 09:10:05 | Link up | Link up | Đường khôi phục |
| 09:10:06 | CRC tăng trên A | Không tăng trên B | Lỗi có thể xuất hiện tại chiều A nhận |
| 09:10:06 | App bắt đầu timeout | — | Hậu quả ở tầng cao, chưa phải nguyên nhân |

Nếu thiết bị A và B lệch NTP vài giây, thứ tự log thô có thể đánh lừa; phải chỉnh theo offset xác minh được hoặc ghi mức sai số. Cũng cần phân biệt **thời điểm event xảy ra** với **thời điểm hệ thống thu thập log**.

### Bước 4 — Chọn phép kiểm chứng rẻ và ít tác động nhất

Kiểm tra liệu DOM Rx/Tx có sát ngưỡng, cáp/đầu nối có thay đổi gần đây, PSU/UPS có báo sự kiện, PoE có quá budget hoặc thiết bị có reboot. Khi cần cô lập nguyên nhân bằng thay thế, lập giả thuyết và thay **một yếu tố tại một thời điểm** trong phạm vi được phê duyệt, đo trước và sau.

### Bước 5 — Xác nhận bằng nhiều lớp

Khi PHY và nguồn đã ổn định, kiểm tra tiếp LACP/STP, VLAN, MAC, route, DNS, TCP, TLS và HTTP của dịch vụ bị ảnh hưởng. Việc log link đã hết flap chưa đủ khẳng định ứng dụng đã phục hồi; cần chạy lại phép thử dịch vụ với timeout/hostname/path/điểm đo tương đương.

```mermaid
flowchart TD
    A[Ứng dụng gián đoạn / nghi mất link] --> B[Ghi cổng, thời điểm, phạm vi]
    B --> C{PHY carrier có down/up?}
    C -->|Có| D[So log hai đầu + nguồn / PSU / PoE]
    C -->|Không| E[So delta CRC/FCS, PCS/FEC, discard]
    D --> F{Nhiều cổng cùng bị?}
    F -->|Có| G[Ưu tiên nguyên nhân chung: nguồn, line card, thermal]
    F -->|Không| H[Ưu tiên cáp, connector, optic, port từng đường]
    E --> I{Counter tín hiệu tăng?}
    I -->|Có| H
    I -->|Không| J[Kiểm tra L2, IP, DNS, TCP/TLS/HTTP]
    G --> K[Kiểm chứng thay một biến + đo lại]
    H --> K
    J --> K
```

Sơ đồ là hướng ưu tiên kiểm tra, **không thay thế bằng chứng**. Một lỗi nguồn có thể chỉ tác động một cổng, và lỗi quang có thể làm nhiều cổng cùng cảnh báo khi cùng dùng patch-panel bị tác động.

## 5. Lệnh kiểm tra từ máy chủ Linux/Windows

Các lệnh dưới đây là **đọc trạng thái** hoặc theo dõi, cần quyền truy cập phù hợp. Tên giao diện `ens3f0` và kết quả chỉ là ví dụ; không chạy lệnh thay cấu hình lên cổng sản xuất để tái hiện lỗi.

### 5.1. Linux: link, negotiation, counters, logs

```bash
# Trạng thái và địa chỉ giao diện; thay ens3f0 bằng NIC thực
ip -details link show dev ens3f0
ip -s link show dev ens3f0

# Driver, link detected, speed, duplex, autoneg (tùy driver)
ethtool ens3f0
ethtool -i ens3f0

# Thống kê chi tiết do driver cung cấp: CRC, PHY, resets, FEC...
ethtool -S ens3f0

# Theo dõi thay đổi link từ netlink trong khi tái hiện
ip monitor link

# Log kernel liên quan NIC trong khung thời gian kiểm tra
journalctl -k --since "2026-12-08 09:00:00" --until "2026-12-08 10:00:00"
```

`ip monitor link` chạy liên tục cho đến khi người dùng dừng bằng Ctrl+C. Nó quan sát thông báo netlink, không bảo đảm nhận được mọi sự kiện ở PHY nếu driver không công bố. `ethtool -S` có các bộ đếm **khác tên và khác ý nghĩa theo driver**; cần đối chiếu tài liệu NIC để không nhầm `rx_errors` với riêng `rx_crc_errors`. Các bản phân phối không dùng systemd có thể không có `journalctl`; dùng nguồn log tương đương.

Nếu NIC dùng module SFP/QSFP và driver hỗ trợ:

```bash
# Đọc EEPROM/DOM; chỉ khả dụng nếu NIC và module công bố
ethtool -m ens3f0

# FEC status nếu hỗ trợ: nhận diện cấu hình và lỗi từ PHY/NIC
ethtool --show-fec ens3f0
```

Không thấy DOM qua `ethtool -m` **không chứng minh module không có DOM**: có thể driver/NIC không hỗ trợ truy xuất. Một số NIC báo thông tin FEC qua `ethtool -S` thay vì `--show-fec`.

### 5.2. Windows PowerShell: trạng thái, counter, sự kiện

```powershell
# Xác nhận tên giao diện và trạng thái
Get-NetAdapter | Format-Table Name, InterfaceDescription, Status, LinkSpeed

# Thống kê khái quát; không phải card nào cũng có mọi counter PHY
Get-NetAdapterStatistics -Name "Ethernet"

# Driver và thiết bị; thông tin chi tiết tùy NIC
Get-NetAdapter -Name "Ethernet" | Format-List *

# Lọc log System theo khung thời gian; cần xem message/source của driver NIC
$start = Get-Date "2026-12-08 09:00:00"
$end = Get-Date "2026-12-08 10:00:00"
Get-WinEvent -FilterHashtable @{
    LogName = "System"
    StartTime = $start
    EndTime = $end
} | Where-Object {
    $_.ProviderName -match "network|ethernet|ndis" -or
    $_.Message -match "link|disconnect|adapter"
} | Select-Object TimeCreated, ProviderName, Id, Message
```

`Get-NetAdapterStatistics` là tổng quan counters do Windows/driver trình bày; không bảo đảm có chi tiết optical DOM/FEC. `Get-WinEvent` lọc theo văn bản có thể bỏ sót event của vendor đặt tên khác: nếu tìm không thấy, xem đúng source theo driver và event ID thay vì tuyên bố không có link flap.

### 5.3. Mạng switch/router: mẫu lệnh theo nhà sản xuất

Các thiết bị mạng có CLI khác nhau. Dưới đây là **tên nhóm lệnh mang tính định hướng**; phải tra cứu cú pháp tương ứng trên đúng nền tảng được quản lý:

```text
show interfaces <port>                       # state, speed, duplex, last change
show interfaces <port> counters errors       # CRC/FCS, symbol/error, discards
show interfaces <port> transceiver details   # DOM/DDM Tx/Rx, alarms nếu có
show logging                                 # link flap, LOS, module, PSU, reboot
show environment                             # PSU, temperature, fans, line card
show power inline <port>                     # PoE budget, power draw, fault
show lldp neighbors detail                   # xác định đầu kia, kiểm tra cẩn trọng
```

Tên lệnh thực tế có thể khác hoàn toàn (`show interfaces transceiver`, `show interfaces diagnostics optics`, API/SNMP/telemetry, v.v.). Đừng sao chép nguyên mẫu vào thiết bị khi chưa xác nhận syntax. Mục đích là thu cùng **loại bằng chứng ở hai đầu**, không phụ thuộc một hệ điều hành mạng cụ thể.

## 6. Đọc và diễn giải bộ đếm để nhận diện lỗi vật lý

| Chỉ số/đặc trưng | Khi tăng có thể gợi ý | Điều cần thận trọng |
| --- | --- | --- |
| `link transitions` / `carrier_changes` | PHY mất/khôi phục carrier | Counter có thể reset khi driver hoặc thiết bị reboot |
| `CRC/FCS errors` | Frame Ethernet nhận vào có FCS không hợp lệ | Thường đo ở phía **nhận**; tìm chiều/cặp sợi/port liên quan |
| `symbol/alignment/PCS errors` | Tín hiệu ở PHY/encoding không ổn định | Ý nghĩa theo tốc độ/PHY, cần biết loại cổng |
| `FEC corrected` | PHY đang sửa một số lỗi truyền dẫn | Corrected tăng chưa chắc link hỏng; xem baseline, tốc độ, ngưỡng |
| `FEC uncorrectable` | FEC không sửa được một số khối lỗi | Có thể biểu hiện mất frame/giảm chất lượng trước khi link down |
| `rx_errors` / `input errors` | Lỗi nhận theo định nghĩa vendor/driver | Có thể là tổng gộp nhiều bộ đếm |
| `drops/discards` | Gói/frame bị loại; có thể do queue/policy/congestion | Không tự quy cho cáp vì drop có thể do thiếu buffer |
| `tx_errors` | Phía truyền gặp lỗi theo định nghĩa driver | Phân biệt driver queue, DMA và PHY trước khi kết luận |
| `interface resets` / module resets | Cổng hoặc phần mềm/ASIC đã reset | Tìm nguyên nhân reset từ log; không mặc định là cáp |

**Đo delta theo thời gian.** Giả sử ở cổng A, `rx_crc_errors` là 1.200 lúc 09:00 và 1.245 lúc 09:10. Trong mười phút có **45 lỗi mới**, nếu counter không bị reset/wrap. Con số 1.245 tích lũy một mình không cho biết lỗi còn đang xảy ra hay đã xảy ra nhiều tháng trước.

Có thể ước lượng tỷ lệ lỗi theo số frame nhận nếu cùng khoảng đo và số liệu đáng tin cậy. Ví dụ 45 lỗi trên 10 triệu frame quan sát ≈ 4,5 phần triệu frame; chỉ số này không thay thế BER quang hay ngưỡng SLA. Không trộn bộ đếm byte, frame, bit và FEC block như cùng một mẫu số.

Với lỗi chập chờn, nên thu hai hoặc nhiều snapshot **có timestamp và uptime**, cùng log sự kiện. Không xóa counters để “làm sạch” trước khi lưu bằng chứng. Nếu phải clear counters theo quy trình vận hành, cần sao lưu baseline, ghi người thực hiện và giờ thực hiện vì thao tác này làm thay đổi ngữ cảnh đo.

## 7. Module quang: DOM/DDM, Tx/Rx power và ngưỡng

Phần này đặc biệt hữu ích khi link không ổn định trên kết nối fiber. Module SFP/SFP+/QSFP thường có chẩn đoán kỹ thuật số (**DOM/DDM**) tùy mẫu và nền tảng hỗ trợ. Các thông số phổ biến:

| Thông số | Ý nghĩa thực hành | Dấu hiệu cần xác minh |
| --- | --- | --- |
| **Tx optical power** (dBm) | Công suất phát quang từ module đang xem | Thấp/cao hơn ngưỡng của module; đối chiếu Rx đầu kia |
| **Rx optical power** (dBm) | Công suất quang module đang **nhận** | Tiệm cận hoặc vượt ngưỡng low/high warning/alarm |
| **Temperature** (°C) | Nhiệt độ module | Nóng theo thời gian, vượt ngưỡng, đi cùng lỗi/thermal alarm |
| **Supply voltage** (V) | Điện áp cấp cho module tại vị trí đo | Bất thường, dao động cùng log nguồn hoặc module reset |
| **Tx bias current** (mA) | Dòng bias của bộ phát quang | Lệch ngưỡng, tăng bất thường theo nhiệt/lão hóa; cần xét cùng Tx |
| **Alarm/warning flags** | Cảnh báo do module/nền tảng báo | Phân biệt mức cảnh báo và điều kiện trigger của đúng part number |

### 7.1. Đọc dBm đúng cách

- **dBm** đo công suất tuyệt đối theo tham chiếu 1 mW; **dB** là tỷ số/chênh lệch. `0 dBm` tương đương 1 mW; giá trị âm là công suất nhỏ hơn 1 mW.
- `-8 dBm` **mạnh hơn** `-13 dBm`, vì `-8` lớn hơn `-13` trên thang log. Chênh **5 dB** là chênh tỷ số công suất, không phải “5 dBm độ dài cáp”.
- Trị số tốt/xấu phụ thuộc **chuẩn quang, bước sóng, tốc độ, loại sợi, độ nhạy bộ nhận và ngưỡng của module**. Không có một khoảng Rx dBm áp dụng cho mọi thiết bị.
- **Low warning** báo sát ngưỡng có thể cần kiểm tra, **low alarm** là tình trạng vượt ngưỡng cảnh báo nghiêm trọng hơn theo module. Xem cả high threshold vì công suất nhận **quá mạnh** có thể làm quá tải receiver.

**Ví dụ giả định, không dùng làm ngưỡng chuẩn:** một module ghi Rx low warning `-11 dBm` và low alarm `-13 dBm`. Nếu Rx đo `-12,6 dBm`, nó đang yếu hơn mức warning nhưng chưa vượt low alarm; cần xem xu hướng, link errors và ngưỡng vendor. Nếu Rx `-13,5 dBm` thì thấp hơn cả ngưỡng alarm trong ví dụ, có cơ sở mạnh để kiểm tra đường nhận. Nếu module khác có ngưỡng `-18 dBm`, không được tự áp ngưỡng `-13 dBm` sang module đó.

### 7.2. So **đúng chiều** giữa hai đầu

Đối với đường quang hai sợi chạy trực tiếp:

```text
Hướng A -> B: module A Tx  ===fiber/patch===  module B Rx
Hướng B -> A: module B Tx  ===fiber/patch===  module A Rx
```

Một phép đối chiếu cơ bản là:

```text
Suy hao biểu kiến hướng A -> B (dB) ~= Tx_A (dBm) - Rx_B (dBm)
Suy hao biểu kiến hướng B -> A (dB) ~= Tx_B (dBm) - Rx_A (dBm)
```

Ví dụ **minh họa**: `Tx_A = -2 dBm` và `Rx_B = -8 dBm` → suy hao biểu kiến A→B ≈ **6 dB**. Kết quả chỉ phù hợp nếu đo đúng cùng một đường quang, bước sóng/điều kiện, và module báo số đo đáng tin. Với splitter, amplifier, DWDM, BiDi, thiết bị quang trung gian hoặc transceiver nhiều lane, phép trừ đơn giản có thể **không còn đại diện cho suy hao của một tuyến thụ động**.

**Sai lầm dễ gặp:** so `Tx_A` với `Rx_A` như hai đầu của cùng một hướng. Hai số đó thuộc **hai chiều khác nhau** trên đường duplex, nên không trực tiếp cho suy hao một hướng.

### 7.3. Dấu hiệu cảnh báo cần đối chiếu

- **Rx thấp tại A, Tx của B vẫn bình thường:** ưu tiên chiều B→A: connector, sợi quang, patch-panel, gãy gập, suy hao, đấu nhầm hoặc receiver A. Không loại trừ sai số DOM.
- **Tx thấp tại B, Rx thấp tại A:** module phát B có thể yếu hoặc nguồn/nhiệt làm suy giảm, nhưng vẫn kiểm tra cáp và đầu nối.
- **Rx dao động theo thời gian rồi xuất hiện LOS/link down:** so timestamp với thao tác cơ khí, nhiệt, rung, cáp bị kéo, sự kiện nguồn và log tương ứng.
- **Cả hai chiều Rx thấp:** có thể vấn đề đường đi chung, đầu nối, không tương thích optics/wavelength/media hoặc hao hụt phân bố nhiều điểm; không quy ngay cho một module.
- **Rx bình thường nhưng FEC uncorrectable/PCS errors tăng:** có thể lỗi BER, FEC/config, cáp hoặc module; cần kiểm tra quy cách vật lý và counters chứ không kết luận “quang chắc khỏe”.
- **Không có DOM data:** có thể thiết bị, driver hoặc module không hỗ trợ/không công bố; sử dụng thông tin log, counters và thiết bị đo chuyên dụng phù hợp.

Đừng kết luận module quang “hỏng” chỉ vì nó bị báo **unsupported transceiver**. Trạng thái unsupported có thể liên quan whitelist/vendor policy, tương thích firmware, coding EEPROM, loại media hoặc khả năng hoạt động thực tế; xác minh theo quy cách thiết bị và quyền vận hành.

### 7.4. Loại module, sợi và độ tương thích

Khi thay hoặc đánh giá optics, ghi rõ: part number, tốc độ, dạng SFP/SFP+/QSFP, số lane, bước sóng, chuẩn Ethernet, loại sợi **single-mode/multimode**, đầu nối, khoảng cách thiết kế, FEC/autoneg và yêu cầu cặp BiDi. Ví dụ, 10GBASE-SR thường dùng multimode và bước sóng khoảng 850 nm; 10GBASE-LR thường dùng single-mode và khoảng 1310 nm. Khả năng đạt khoảng cách cụ thể còn phụ thuộc chuẩn, loại sợi và triển khai.

Không coi hai module “cùng cổng LC” là thay thế trực tiếp được. **Nhầm SR/LR, single-mode/multimode, hai bước sóng BiDi cùng chiều, optic nhiều lane, FEC không khớp** đều có thể làm link không lên hoặc kém ổn định. Dùng đúng danh mục tương thích của thiết bị và tiêu chuẩn quang.

### 7.5. Kiểm tra đường quang an toàn

Chỉ nhân sự được phép và đã huấn luyện mới thao tác với đường quang đang khai thác. **Không nhìn trực tiếp vào đầu sợi hoặc cổng phát quang**, vì ánh sáng quang có thể không nhìn thấy được. Tránh chạm vào mặt ferrule; dùng dụng cụ vệ sinh/quy trình kiểm tra connector được phê duyệt. Nếu cần đo:

1. Ghi baseline Tx/Rx và alarm từ hai đầu.
2. Xác nhận topology, đúng sợi/chiều và kế hoạch bảo trì nếu phải tháo kết nối.
3. Dùng inspection scope phù hợp quy trình an toàn, vật tư vệ sinh chuẩn; làm sạch và đo lại thay vì chỉ cắm rút nhiều lần.
4. Khi cần định lượng, kỹ thuật viên có thể dùng optical power meter/light source hoặc OTDR thích hợp; **OTDR** giúp định vị suy hao/phản xạ trên tuyến nhưng cần chọn wavelength, pulse, launch/receive fiber và diễn giải đúng.
5. Đối chiếu sau thao tác: DOM, counters delta, link transitions và dịch vụ tầng cao.

Đừng dùng suy đoán “quang sáng bằng mắt” như phép kiểm tra. Không rút/cắm liên tục trên link sản xuất khi chưa có quyền và cửa sổ thay đổi.

## 8. Nguồn không ổn định: PSU, UPS, PoE và nhiệt độ

Sự cố nguồn có thể tạo ra **nhiều link flap cùng thời điểm**, thiết bị khởi động lại, module quang mất nguồn hoặc endpoint PoE mất điện. Điều quan trọng là phân biệt nguồn của **thiết bị mạng** với nguồn cấp cho **thiết bị được PoE nuôi**.

### 8.1. PSU/PDU/UPS và reboot

Các dấu hiệu đáng quan tâm:

- Log `power supply failed`, PSU input lost/restored, `brownout`, UPS transfer/on battery, PDU outlet event hoặc alarm nguồn dự phòng.
- Nhiều port hoặc cả line card mất link cùng timestamp; uptime thiết bị **ngắn hơn** thời điểm sự cố.
- Log có khoảng trống rồi xuất hiện boot sequence; nguyên nhân restart có thể do nguồn, firmware, crash hoặc thao tác quản trị.
- Nhiệt độ chassis/module vượt ngưỡng, quạt lỗi; cổng bị reset khi thiết bị bảo vệ nhiệt.
- PSU A/B redundant mất một nguồn nhưng thiết bị vẫn hoạt động: đây là rủi ro cần xử lý, chưa chứng minh outage nếu tải vẫn được cấp đủ.

**Kiểm chứng:** so log sự kiện và telemetry từ switch, chassis, PSU, UPS, PDU cùng thời gian. Nếu cả hai nguồn đầu vào đi chung một PDU, “dual PSU” không tự bảo đảm dự phòng nguồn độc lập.

Không mở PSU, chạm đầu nối điện lực hay thay dây nguồn trên hệ thống đang chạy nếu không có quyền và quy trình an toàn điện. Vấn đề điện áp/chất lượng nguồn cần đội điện/thiết bị chuyên trách đo bằng công cụ phù hợp.

### 8.2. PoE: nguồn từ switch đến thiết bị đầu cuối

PoE cấp điện qua cáp Ethernet cho AP, camera, điện thoại IP và nhiều thiết bị IoT. Cần xem:

| Thành phần | Dữ liệu nên lấy | Câu hỏi |
| --- | --- | --- |
| PSE (switch cấp điện) | PoE state theo port, budget tổng, power allocated/actual, overload/denied/fault | Port có cấp đủ mức công suất đúng chuẩn được thương lượng không? |
| PD (thiết bị nhận điện) | Uptime, log reboot/brownout, mức tiêu thụ ở tải cao | PD có tự restart vì thiếu điện hoặc lỗi nội bộ không? |
| Cáp đồng/đầu RJ45 | Pair integrity, chiều dài, chuẩn cáp, đầu nối, nhiệt bất thường nếu có | Liệu tổn thất/cặp dây lỗi làm PD mất điện hoặc giảm chất lượng data? |
| Thiết bị trung gian | PoE injector, splitter, patch-panel hoặc bộ chuyển đổi | Có thành phần nào làm mất khả năng cấp điện/đàm phán không? |

Khả năng cấp điện phụ thuộc chuẩn PoE (ví dụ IEEE 802.3af/at/bt), ngân sách nguồn thực, cáp và chế độ hoạt động. **Không lấy công suất danh định của switch làm bằng chứng PD đang nhận đủ**, vì còn power allocation, hao hụt trên dây và giới hạn tổng budget. Ví dụ: AP hoạt động ổn khi nhàn rỗi nhưng reboot lúc radio phát mạnh; đồng thời PoE log báo power denied/overload tại port → có cơ sở kiểm tra budget, class và cáp.

Không nhất thiết switch uplink down khi **PD mất nguồn PoE**: cổng đồng kết nối PD có thể xuống, nhưng các uplink và switch chassis vẫn bình thường. Do đó cần xem **phạm vi cổng** và log bên nhận.

### 8.3. Cùng một sự kiện có thể có nhiều cách biểu hiện

Ví dụ giả định:

```text
09:00:00  UPS cảnh báo chuyển nguồn
09:00:01  Switch ghi PSU input lost
09:00:02  Một số cổng báo link down
09:00:08  Switch/line card hoàn tất phục hồi, các cổng link up
09:00:10  LACP và route hội tụ lại; ứng dụng hết timeout
```

Chuỗi này hỗ trợ giả thuyết nguồn là **nguyên nhân khởi phát**, còn mất adjacency/TCP timeout là **hậu quả**. Nếu không thấy log từ UPS hoặc không có cách xác nhận thứ tự, nên ghi “tương quan thời gian với sự kiện PSU” thay vì “chắc chắn UPS hỏng”.

## 9. Phân biệt link vật lý với lỗi tầng cao

Trước khi thay module, kiểm tra xem dữ kiện cho phép bỏ qua giả thuyết vật lý hay chưa.

| Dấu hiệu | Cần ưu tiên | Phép kiểm tiếp theo |
| --- | --- | --- |
| Carrier down/up cùng thời gian mất dịch vụ | PHY, cáp, optic, PSU/PoE | Log hai đầu, DOM, counters, power event |
| Carrier up, CRC/FEC uncorrectable tăng khi lỗi | PHY/chất lượng tín hiệu | Delta counter, Rx/Tx, kiểm tra dây và FEC config |
| Carrier up, counters vật lý ổn, LACP member flap | LACP/đồng nhất cấu hình/peer, đôi khi liên quan PHY | LACP state, actor/partner, speed/MTU, peer logs |
| Carrier up, STP blocking/chuyển topology | L2/STP | Root bridge, topology changes, BPDU logs |
| L2 ổn nhưng route/BFD flaps | IP routing, keepalive/timer, CPU, path/packet loss | Adjacency logs, route, metrics, pcap ở điểm thích hợp |
| DNS lỗi nhưng link up và TCP tới IP khác thành công | DNS/resolver, policy | Resolver, split DNS, timeout DNS và proxy |
| TCP tới IP thành công, TLS thất bại | TLS, chứng chỉ, SNI, middlebox | `curl -v`, TLS logs/cert validation |
| HTTP `5xx` có response rõ ràng | Proxy/gateway/backend, phụ thuộc ứng dụng | Request ID, upstream log, timing |

**Lưu ý với pcap:** NIC/ASIC có thể loại bỏ frame sai FCS trước khi chuyển cho tcpdump/Wireshark, nên bản bắt trên host **không thấy CRC lỗi** không đủ phủ định counter CRC tại switch. TCP retransmission cũng có nhiều nguyên nhân (tắc nghẽn, mất gói, endpoint chậm); không được dùng riêng retransmission để gán lỗi sợi quang.

Một phép thử từ đầu cuối có thể ghi kết quả qua:

```bash
# Chỉ là ví dụ trên endpoint được phép; tên miền minh họa không hoạt động thực
curl -sS -o /dev/null --connect-timeout 3 --max-time 10 \
  -w 'http=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  'https://api.demo.example/health'
```

Các mốc `curl -w` là **thời điểm tích lũy**, không phải thời lượng độc lập. So sánh phép thử trong lúc link flaps và sau khi ổn định sẽ hỗ trợ khẳng định tác động tới dịch vụ, nhưng bản thân `curl` không đo công suất quang hay chất lượng điện.

## 10. Tình huống thực hành: cùng triệu chứng, ba nguyên nhân khác nhau

### Tình huống A — Connector quang suy hao theo một chiều

**Mô tả giả định:** kết nối quang giữa switch A và B chập chờn mỗi khi khu vực patch-panel bị tác động. A ghi Rx low warning, rồi Rx low alarm và link down; B không có Rx alarm. Counter `rx_crc` ở A tăng 17 lần trong 15 phút, B gần như không tăng. Tx từ B nằm trong giới hạn module.

**Cách suy luận:** đường **B Tx → A Rx** cần điều tra, gồm module phát B, sợi/connector/patch-panel và module nhận A. Tương quan với thao tác cơ khí làm tăng nghi vấn đầu nối/cáp, nhưng chưa chứng minh. Việc B không cảnh báo Rx không có nghĩa B không thể là đầu phát yếu; phải xem **Tx_B**.

**Kiểm chứng theo quyền:** lưu DOM/counter/log hai đầu, xác định chiều sợi, kiểm tra tài liệu cáp và điều kiện vận hành. Trong cửa sổ bảo trì, kỹ thuật viên kiểm tra/vệ sinh connector và đo quang, sau đó chạy cùng phép thử với link transitions, DOM, CRC delta và traffic thực. Nếu sửa một connector xong lỗi biến mất trong đủ cửa sổ quan sát, kết luận “connector suy hao liên quan sự cố” có cơ sở mạnh hơn. Nếu vẫn lỗi, quay lại module/cổng/đường khác.

### Tình huống B — Module quang quá nhiệt hoặc lão hóa

**Mô tả giả định:** không có thao tác vật lý; nhiệt độ DOM của một transceiver tăng đến gần ngưỡng cảnh báo trong giờ tải cao. Bias current cũng thay đổi, Tx power có thời điểm giảm, sau đó hai đầu cùng log carrier lost. PSU/chassis không báo mất nguồn và các link khác cùng switch ổn.

**Cách suy luận:** nghi module tại cổng đó hoặc điều kiện nhiệt/làm mát gần nó. Không khẳng định chỉ từ temperature vì sensor nội bộ có sai số và module có thể bị ảnh hưởng bởi lỗi cổng host.

**Kiểm chứng:** đối chiếu thông số DOM theo thời gian, nhiệt chassis, tốc độ/FEC, quạt, airflow, nhãn và thông số module. Nếu được phê duyệt, thay **duy nhất module nghi lỗi** bằng module tương thích đã kiểm chứng, giữ cáp/cổng để so kết quả; cần có phương án rollback và đo lại sau khoảng đủ tái hiện sự cố. Nếu thay module mà nhiệt/cảnh báo biến mất, đó là bằng chứng hỗ trợ nhưng chưa loại trừ tương tác phần cứng.

### Tình huống C — Mất nguồn chung gây link flap hàng loạt

**Mô tả giả định:** lúc 09:30, sáu uplink trên cùng line card đồng loạt down, log switch ghi PSU input failure và nhiệt độ bình thường. UPS ghi sự kiện đầu vào cùng khung thời gian; sau vài giây uplink lên, routing adjacency khôi phục.

**Cách suy luận:** các link chia sẻ phần cứng/nguồn và có correlation rõ hơn giả thuyết “sáu sợi quang cùng hỏng”. Kiểm tra xem PSU thực sự mất cấp trong thời điểm đó, có sự kiện PDU, reboot line card hoặc firmware reset hay không.

**Kiểm chứng:** so timestamp, reboot reason, uptime, PSU A/B, telemetry UPS/PDU và phần tử mạng phụ thuộc. Người phụ trách điện/thiết bị xử lý nguồn có kiểm soát; xác nhận ổn định qua một khoảng theo dõi phù hợp, link transitions không tăng và lưu lượng ứng dụng đã bình thường.

### Tình huống D — Camera PoE khởi động lại khi tiêu thụ tăng

**Mô tả giả định:** camera ban ngày hoạt động bình thường, ban đêm bật IR thì mất kết nối lặp lại; switch PoE ghi power overload/denied và camera uptime reset. Uplink của switch vẫn up.

**Cách suy luận:** vấn đề có thể liên quan budget, lớp PoE được thương lượng, injector/splitter, dây đồng hoặc lỗi PD ở tải cao; HTTP timeout của camera là hậu quả.

**Kiểm chứng:** xem power draw/allocated trên cổng, budget toàn switch, chuẩn PoE của camera, trạng thái cáp/đầu nối và log PD. Khi được phép, kiểm tra cổng PoE đủ công suất bằng thiết bị/cáp phù hợp, thay **một yếu tố**. Không cố “ép” PoE vượt khả năng hoặc bỏ qua giới hạn nguồn.

## 11. Thử nghiệm cô lập nguyên nhân mà không xóa bằng chứng

Với lỗi vật lý chập chờn, các thao tác có thể gây gián đoạn dịch vụ. Chỉ thực hiện trong lab hoặc theo quy trình thay đổi được ủy quyền ở môi trường thực:

| Giả thuyết | Phép thử có kiểm soát | Giữ nguyên | Điều mong đợi nếu giả thuyết đúng |
| --- | --- | --- | --- |
| Patch cord lỗi | Thay **một** patch cord tương thích trong bảo trì | Port, transceiver, cấu hình, endpoint | Link transitions/CRC giảm; DOM/độ suy hao cải thiện nếu liên quan |
| Transceiver lỗi | Thay **một** module đúng chuẩn, đã xác minh | Cáp, port, tốc độ/FEC, đầu đối diện | Alarm/CRC/flap biến mất sau khoảng quan sát |
| Port PHY lỗi | Chuyển sang port tương thích **được cho phép**, cùng policy/link config | Module/cáp theo kế hoạch, điểm dịch vụ | Lỗi biến mất hoặc bám theo port, tùy giả thuyết |
| Rx suy hao trên một chiều | Đo/vệ sinh đúng sợi/connector theo quy trình | Đầu phát/nhận và các cổng khác | Rx cải thiện, alarm hết, delta lỗi giảm |
| PoE budget không đủ | Kiểm chứng class/allocated/actual, thử nguồn cấp đủ chuẩn theo kế hoạch | PD, firmware, tải thử tương đương | PD không reset khi tải tăng |
| PSU/PDU/UPS bất ổn | Đối chiếu sự kiện và thử phục hồi theo kế hoạch điện | Cấu hình link và tải giám sát | Hết power alarm đồng thời hết link flap theo nhóm |

**Tại sao không đổi tất cả cùng lúc?** Nếu cùng thay cable, optic, port và PSU rồi link chạy lại, không thể biết yếu tố nào là nguyên nhân. Nhưng “đổi một biến” cũng cần xem xét khả thi: thay port có thể đòi hỏi cấu hình, và thay module có thể tự gây flap có chủ đích. Hãy ghi những thay đổi phụ bắt buộc do thao tác gây ra.

### Phân biệt lỗi đi theo linh kiện hay theo vị trí

Trong lab, khi được phép hoán đổi module **A với một module tương thích đang tốt**, hãy lập bảng trước/sau:

| Trạng thái | Cổng 1 | Cổng 2 | Điều cần quan sát |
| --- | --- | --- | --- |
| Trước thay đổi | Module X lỗi, cổng 1 có CRC | Module Y tốt, cổng 2 bình thường | Baseline hai cổng |
| Sau đổi **một cặp module**, giữ các yếu tố còn lại theo kế hoạch | Cổng 1 + Y | Cổng 2 + X | Lỗi đi theo X hay giữ tại cổng 1? |

Nếu lỗi đi theo X, nghi module X; nếu giữ tại cổng 1, nghi đường cáp/cổng hoặc môi trường của cổng 1. **Nhưng** đổi module có thể thay vị trí connector, nhiệt độ và mức tiếp xúc; chỉ xem đó là bằng chứng có điều kiện, đối chiếu DOM/counters và tránh mang module nghi lỗi sang kết nối quan trọng.

## 12. Quy trình giám sát khi sự cố hiếm, không thể tái hiện ngay

Lỗi link chập chờn có thể chỉ xảy ra vài lần mỗi ngày. Thay vì quan sát một lần rồi kết luận bình thường, hãy cấu hình **quan sát thụ động được phép**:

1. Thu sự kiện port up/down từ syslog/event stream với timestamp và device/port ID, không chỉ screenshot giao diện quản trị.
2. Lưu các mẫu DOM (Tx/Rx, temperature, voltage, bias) và alarm theo tần suất phù hợp; lưu **thời điểm đo và điểm đo**.
3. Lấy counters delta ở hai đầu: CRC/FCS, PCS/FEC, link transitions và uptime để phát hiện reset.
4. Theo dõi chassis PSU, PDU/UPS, PoE power draw/budget và thermal sensor cho phần tử liên quan.
5. Liên kết với chỉ số dịch vụ (latency, packet loss từ phép đo phù hợp, TCP failures, HTTP errors) để xác định người dùng bị ảnh hưởng ra sao.
6. Đặt cảnh báo theo **chuỗi điều kiện**: link flap lặp lại; Rx vượt ngưỡng của đúng module; CRC/uncorrectable tăng nhanh; nhiều cổng cùng down; PoE denied hoặc PSU failure.

**Không lấy giá trị ngưỡng mẫu của hệ khác áp vào thiết bị.** Với optical power, dùng warning/alarm của module và engineering budget của tuyến; với counters cần baseline theo tốc độ, tải, lịch sử; với nguồn dùng ngưỡng nhà sản xuất và chính sách vận hành.

Khi dùng SNMP/telemetry, các chỉ số như `ifAdminStatus`, `ifOperStatus`, `ifLastChange`, `ifInErrors`, `ifInDiscards` và các counter vendor có thể hữu ích. `ifOperStatus` thay đổi không đồng nghĩa chắc chắn cáp lỗi; cần các lớp bằng chứng khác. Nếu máy gửi log khởi động lại mất dữ liệu trước sự cố, cần log tập trung hoặc telemetry từ UPS/PDU để bổ sung.

## 13. Biên bản sự cố mẫu và checklist bàn giao

Dùng mẫu này để tránh báo cáo kiểu “đã thay SFP, hết lỗi” mà không có bằng chứng:

```text
Incident ID:
Phạm vi ảnh hưởng / dịch vụ:
Thời điểm và múi giờ:
Endpoint vật lý A: thiết bị / cổng / module PN-SN / medium:
Endpoint vật lý B: thiết bị / cổng / module PN-SN / medium:
Đường cáp / ODF / patch-panel liên quan:
Admin/oper state hai đầu trước/sau:
Speed / duplex / autoneg / FEC:
Log link down/up hai đầu + event time:
Counter baseline và delta trong khoảng đo:
  link transitions:
  rx CRC/FCS:
  PCS/FEC corrected/uncorrectable:
  input/output discards:
DOM hai đầu (nếu có):
  A: Tx, Rx, temp, voltage, bias, thresholds/alarms:
  B: Tx, Rx, temp, voltage, bias, thresholds/alarms:
Nguồn/PSU/UPS/PDU và PoE (nếu liên quan):
Thời điểm reboot/module/line-card reset:
Giả thuyết đã xét và dữ liệu bác bỏ/hỗ trợ:
Phép thử / thay đổi được cho phép (một biến) và rollback:
Kết quả PHY sau thay đổi, thời gian quan sát:
Kiểm tra L2/L3/DNS/TCP/TLS/HTTP sau khắc phục:
Giới hạn còn chưa xác minh:
Người phụ trách và bước theo dõi:
```

## 14. Bài thực hành và câu hỏi tự đánh giá

### Bài tập 1 — Phân biệt counter tích lũy và lỗi mới

Cổng A có `rx_crc_errors = 8.000` lúc 09:00, `8.012` lúc 09:10; cùng thời gian `rx_packets` tăng từ 3.000.000 lên 5.000.000. Cổng B không tăng CRC. Hãy:

1. Tính số CRC lỗi mới và tỷ lệ trên **frame nhận được trong khoảng đo** nếu counter dùng cùng kỳ và không reset.
2. Viết một giả thuyết về chiều truyền lỗi và một kiểm tra bổ sung.
3. Nêu ít nhất hai tình huống `rx_crc` không đủ để xác định linh kiện hỏng.

**Gợi ý đáp án:** CRC delta = **12**; frame delta = **2.000.000**; tỷ lệ tham chiếu ≈ **6 phần triệu frame** theo những counter được cho. A là **đầu nhận thấy lỗi**, nên kiểm tra đường hướng B→A và đầu A; không kết luận module B hỏng. Lỗi có thể do cáp/connector, module, PHY, nhiễu hoặc sai lệch cách đếm của nền tảng.

### Bài tập 2 — Đọc quang theo chiều

Giả sử hai đầu đường quang trực tiếp báo (đơn vị dBm, dữ liệu minh họa):

| Chỉ số | Đầu A | Đầu B |
| --- | ---: | ---: |
| Tx | -2,0 | -3,0 |
| Rx | -10,5 | -8,0 |
| Rx low warning của module tương ứng | -10,0 | -10,0 |
| Rx low alarm của module tương ứng | -12,0 | -12,0 |

Yêu cầu: xác định chiều có Rx dưới low warning và tính suy hao biểu kiến mỗi chiều.

**Gợi ý đáp án:** Rx A = `-10,5 dBm` thấp hơn low warning `-10,0 dBm`, chưa thấp hơn low alarm `-12,0 dBm`. Hướng **B→A** có suy hao biểu kiến `-3,0 - (-10,5) = 7,5 dB`. Hướng **A→B** là `-2,0 - (-8,0) = 6,0 dB`. Không kết luận tuyến đạt/không đạt tiêu chuẩn chỉ từ các số giả định: phải so optical budget, loại module/sợi, sai số đo và sự kiện lỗi.

### Bài tập 3 — Nhiều port cùng flap

Trong vòng 2 giây, 12 cổng của một switch down/up, cùng lúc thiết bị ghi PSU alarm và một vài camera PoE reboot. Bạn sẽ ưu tiên thu gì trước?

**Gợi ý:** log nguồn từ switch/UPS/PDU, reboot/line-card reset reason, uptime, phân bố các cổng theo PSU/PoE domain và timestamp đã đồng bộ. Giữ giả thuyết nguồn/chassis, nhưng chưa kết luận PSU hỏng nếu chưa xem log thực và chuỗi sự kiện.

### Bài tập 4 — Phân biệt mất link và HTTP timeout

Một API timeout trên laptop nhưng switch port và NIC không ghi nhận flap, CRC/FEC không tăng trong lúc lỗi. DNS resolver trên laptop trả `SERVFAIL`. Hãy nêu bước tiếp theo.

**Gợi ý:** ưu tiên resolver/DNS, VPN/split DNS và đường truy vấn DNS; **không vội thay cáp quang**. Vẫn ghi giới hạn đo counters nếu không chắc telemetry đủ chi tiết.

### Bài tập 5 — Tình huống PoE

AP bị reboot ngẫu nhiên khi phát sóng mạnh; `power denied` trên switch tăng nhưng link uplink của switch ổn. Hãy mô tả phép kiểm chứng có kiểm soát và hai điều cần tránh.

**Gợi ý:** đo power allocated/actual, budget tổng, chuẩn PoE hỗ trợ, log AP và chất lượng cáp; nếu có quyền, thử nguồn cấp đủ chuẩn theo cấu hình tương đương. Tránh ép PoE vượt giới hạn hoặc đổi cả AP, cáp, injector, port cùng một lúc.

## 15. Tiêu chí hoàn thành một ca chẩn đoán link chập chờn

Một ca điều tra đủ chất lượng phải trả lời được:

1. **Link vật lý có thực sự flap không?** Trạng thái nào, từ log/counter nào, ở thời điểm nào, cổng nào và đầu nào?
2. **Lỗi có hiện diện khi link vẫn up không?** Counter CRC/FCS/PCS/FEC nào tăng trong đúng khoảng thời gian và chiều nhận nào?
3. **Điều kiện quang có bất thường không?** Tx/Rx/temperature/voltage/bias của **cả hai đầu** so với ngưỡng đúng module và đường quang nào được suy luận?
4. **Nguồn có phải nguyên nhân chung không?** Có PSU/UPS/PoE/thermal event phù hợp chuỗi thời gian và phạm vi cổng không?
5. **Giả thuyết nào được kiểm chứng?** Đã thay đổi bao nhiêu biến, dữ liệu trước/sau, thời gian quan sát đủ để bắt lỗi gián đoạn và phương án rollback là gì?
6. **Người dùng đã phục hồi thật chưa?** Phép thử L2/IP/DNS/TCP/TLS/HTTP có cùng điểm đo và điều kiện đã thành công ổn định không?

Kết luận đúng có thể chỉ là **“cổng A ghi link flap, Rx optical alarm theo chiều B→A và CRC tăng; nguyên nhân cụ thể nằm ở đường quang hoặc phần cứng của chiều này, chưa tách được connector khỏi module”** nếu chưa có đo quang hoặc thử thay thế. Cách ghi như vậy tạo nền cho bước xử lý tiếp theo; việc gán tên một module “bị hỏng” khi thiếu bằng chứng có thể gây thay nhầm linh kiện và tái diễn sự cố.

Trong **NETWORK_TROUBLESHOOTING**, tư duy chẩn đoán được xây từ những bằng chứng này: **xác định phạm vi → ghi timeline hai đầu → kiểm tra PHY/DOM/counter/nguồn → kiểm chứng có kiểm soát → xác nhận lại dịch vụ**. Đó là cách biến một hiện tượng “link lúc lên lúc xuống” thành bài toán có thể đo, phân lập và xử lý an toàn.
