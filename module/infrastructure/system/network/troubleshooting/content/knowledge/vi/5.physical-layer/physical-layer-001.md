# Nhận diện mất tín hiệu, cáp lỗi, đầu nối hỏng và cổng chưa hoạt động

## Mục tiêu học tập

Trong chương **Liên kết vật lý** của mô-đun **NETWORK_TROUBLESHOOTING**, chẩn đoán tốt bắt đầu từ việc xác nhận thiết bị có thực sự thiết lập được **liên kết vật lý (physical link)** hay chưa. Nếu cổng không có tín hiệu, việc đổi DNS, sửa route hoặc tăng HTTP timeout không giải quyết được nguyên nhân. Ngược lại, nếu liên kết vật lý vẫn hoạt động, không nên kết luận “cáp hỏng” chỉ vì ứng dụng không truy cập được.

Sau bài học, bạn có thể:

- Phân biệt **mất tín hiệu**, **cổng bị tắt bằng cấu hình**, **cổng bị thiết bị bảo vệ vô hiệu hóa**, **liên kết chập chờn** và **liên kết lên nhưng có lỗi truyền**.
- Kiểm tra có hệ thống cáp đồng, đầu RJ45/8P8C, patch panel, cáp quang, đầu nối quang, module SFP/SFP+/QSFP và cổng thiết bị.
- Sử dụng trạng thái interface, log đổi trạng thái, speed/duplex, bộ đếm lỗi, thông số quang và phép thử đối chứng để thu hẹp nguyên nhân.
- Chọn cách kiểm tra ít ảnh hưởng, lưu bằng chứng trước khi rút cáp, đổi cổng, thay module hoặc thay đổi cấu hình.
- Viết kết luận có phạm vi rõ ràng, phân biệt điều **đã đo được** với giả thuyết chưa chứng minh.

> **Nguyên tắc vận hành:** xác định đúng hai đầu liên kết, đọc trạng thái và log ở cả hai phía trước, sau đó mới thử thay một thành phần có kiểm soát. Một lần “cắm lại thì lên” chỉ chứng minh trạng thái đã đổi, chưa xác nhận chắc chắn cáp hay đầu nối là nguyên nhân gốc.

## 1. Liên kết vật lý nằm ở đâu trong quá trình xử lý lỗi mạng?

Hình minh họa cho một kết nối Ethernet có dây:

~~~text
Máy trạm / máy chủ                    Switch A
+----------------+                   +----------------+
| NIC / Ethernet |--- patch cord ----| Port Gi1/0/12  |
+----------------+       |           +----------------+
                         |
                  [ổ mạng / patch panel]
                         |
                  [cáp âm tường / dây trục]
                         |
                 Các đoạn phải phù hợp
                 về loại cáp, chiều dài,
                 đầu nối và tiêu chuẩn
~~~

Trong mạng cáp quang, phần dây đồng và RJ45 được thay bằng module quang cùng sợi quang và đầu nối tương thích. Phía thiết bị gửi phải được nối tới phía nhận phù hợp với công nghệ module; một số chuẩn quang song công yêu cầu đúng cặp TX/RX, còn công nghệ BiDi dùng bước sóng ghép cặp chuyên dụng.

**Physical link up** thường nghĩa là các PHY hai phía đã nhận đủ điều kiện để thiết lập tín hiệu liên kết theo công nghệ đang dùng. Nó **không bảo đảm**:

- Địa chỉ IP, gateway, DNS hoặc route đúng.
- VLAN, STP, LACP, ACL, chính sách bảo mật hay lớp 2/3 đã cho phép lưu lượng.
- TCP/TLS/HTTP thành công hoặc dịch vụ ứng dụng đang khỏe.
- Không có mất gói hoặc lỗi truyền dù trạng thái link đang `UP`.

Ngược lại, khi cổng không có carrier, phải phân biệt **nguyên nhân vật lý** với **trạng thái quản trị hoặc bảo vệ cổng**. Cùng một nhãn “down” có thể đến từ nhiều cơ chế.

### 1.1. Những trạng thái hay bị nhầm

| Trạng thái quan sát | Cách hiểu phù hợp | Bước kiểm tra cần thiết |
| --- | --- | --- |
| **Administratively down / disabled** | Cổng bị tắt bằng cấu hình hoặc quản trị. | Xem cấu hình và lý do; không tự chạy `no shutdown` hay Enable khi chưa được phép. |
| **Down / no carrier / notconnect** | Đang không có liên kết hoạt động mà thiết bị nhận biết. | Kiểm tra đầu xa, dây, đầu nối, tốc độ/module và log. |
| **Err-disabled / disabled by protection** | Thiết bị chủ động vô hiệu cổng theo cơ chế bảo vệ; nguyên nhân tùy nền tảng. | Đọc log và reason (ví dụ BPDU Guard, port security, link-flap, UDLD). |
| **Up / connected** | PHY hoặc đường link hiện hoạt động tại thời điểm đo. | Nếu lưu lượng lỗi, xem error counters, VLAN/STP, IP/TCP/TLS/HTTP. |
| **Up nhưng liên tục up/down (link flap)** | Đường kết nối không ổn định hoặc một đầu liên tục khởi tạo lại. | Đọc mốc thời gian hai đầu, nguồn điện, cáp, module, thiết bị và log. |
| **Link up, line protocol down** | Trạng thái tùy hệ điều hành, nền tảng và giao thức lớp 2. | Xem cấu hình và giao thức tương ứng; không quy ngay thành cáp hỏng. |

Trên Linux, trạng thái cấu hình `UP` của interface và cờ carrier `LOWER_UP` là hai tín hiệu khác nhau. Trên thiết bị mạng, “interface up” và “line protocol up” cũng có thể là hai dòng riêng. Đọc đúng ý nghĩa do **nền tảng và driver** cung cấp.

## 2. Nhận diện dấu hiệu vật lý trước khi thao tác

Hãy ghi trạng thái **tại thời điểm lỗi**, tránh rút cáp hoặc restart thiết bị trước khi quan sát:

| Dấu hiệu | Các khả năng cần kiểm tra | Vì sao chưa thể kết luận ngay |
| --- | --- | --- |
| LED Link trên cổng tắt | Cổng bị shutdown, đầu xa tắt nguồn, cáp/đầu nối hỏng, module lỗi hoặc không tương thích | LED có thể bị tắt theo thiết kế, cơ chế tiết kiệm năng lượng hoặc một số lỗi phần cứng |
| LED nhấp nháy | Có thể báo lưu lượng hoặc trạng thái theo thiết kế của thiết bị | Ý nghĩa màu/nhấp nháy phụ thuộc model; không suy ra tốc độ hay chất lượng bằng mắt |
| Link chập chờn khi di chuyển cáp | Cáp gãy ngầm, đầu RJ45 lỏng, ổ/patch panel tiếp xúc kém | Cũng có thể port/module hỏng; cần đối chứng và log |
| Link hoạt động ở 100 Mb/s thay vì 1 Gb/s | Auto-negotiation, khả năng NIC/switch, cáp/đấu dây, cấu hình giới hạn tốc độ | Không mặc định đứt đôi dây; có thể do thiết bị đầu kia chỉ hỗ trợ 100 Mb/s |
| Link up nhưng `CRC/FCS errors` tăng | Tín hiệu nhiễu, cáp/connector, module, PHY hoặc lỗi ở một đoạn | Các loại counter khác nhau theo thiết bị; cần xem tốc độ tăng và đầu nhận |
| Cổng quang không có Rx power hợp lệ | Chưa nhận ánh sáng, sai sợi/polarity/bước sóng, hỏng transceiver hoặc module không đọc được DOM | `N/A` có thể do nền tảng không hỗ trợ đo; giá trị thấp chưa chỉ rõ thành phần hỏng |
| Cổng cấp nguồn PoE không cấp cho thiết bị | Nguồn PoE, budget switch, phân loại công suất, cáp/đầu nối, thiết bị nhận | PoE và Ethernet data link có thể có triệu chứng khác nhau; cần đọc PoE status |

**Kiểm tra vật lý không đồng nghĩa với chạm vào dây ngay.** Trước tiên xác định đúng port và hai đầu dây qua sơ đồ, nhãn, MAC/LLDP (nếu có), cấu hình switch và người quản trị. LLDP/CDP có thể bị tắt hoặc kết quả đã cũ; nhãn trên patch panel cũng có thể sai. Chỉ thao tác khi đã xác minh đường ảnh hưởng và quyền thực hiện.

### 2.1. Cáp đồng và RJ45

Các điểm quan sát bằng mắt **không cần rút cáp**:

- Dây bị kéo căng, xoắn gập quá mức, ép dưới vật nặng, sát nguồn nhiễu điện hoặc có dấu ẩm, hỏng lớp vỏ.
- Đầu RJ45/8P8C bị vỡ lẫy, cắm không sát, nhựa nứt, chốt giữ không chắc; ổ cắm và patch panel bị lỏng.
- Đầu nối và hệ thống đấu nối có đúng loại cáp, lõi, tiêu chuẩn và chất lượng thi công hay không.
- Cáp, keystone/ổ cắm, patch cord, đoạn dây cố định và patch panel có cùng được tính trong đường truyền đang lỗi hay không.

**Không thể xác nhận đủ các đôi dây chỉ bằng nhìn từ ngoài.** Một số liên kết 100BASE-TX sử dụng hai cặp dây, còn 1000BASE-T sử dụng bốn cặp; lỗi một cặp có thể làm mất Gigabit hoặc gây thương lượng/hoạt động bất thường, tùy phần cứng. Nhưng việc tự hạ xuống 100 Mb/s không luôn xảy ra. Dùng cable tester/chứng nhận cáp hoặc chẩn đoán TDR phù hợp để kiểm tra điện, đấu dây, chiều dài và vị trí lỗi.

Với Ethernet xoắn đôi điển hình như 1000BASE-T, giới hạn kênh đồng thông dụng là **100 m** theo cấu hình phù hợp tiêu chuẩn. Không áp dụng con số này tùy tiện cho mọi loại cáp và tốc độ: đường 10GBASE-T hoặc PoE công suất cao cần đối chiếu loại cáp, nhiệt độ, bó cáp, thiết kế và tiêu chuẩn cụ thể.

### 2.2. Cáp quang, module và đầu nối

Các điểm phải đối chiếu:

- Loại module và chuẩn truyền: ví dụ **SR** với sợi multimode, **LR** với single-mode trong những cấu hình 10GbE tương ứng. Không ghép module chỉ vì đầu cắm giống nhau.
- Bước sóng, tốc độ, connector, loại fiber, khoảng cách, DOM/DDM và danh sách module tương thích thiết bị.
- Sơ đồ sợi TX/RX, cặp sợi trên patch panel, đường qua ODF và các adapter.
- Cổng/module có được hệ thống chấp nhận, bật và hoạt động hay bị cảnh báo unsupported/transceiver fault.
- Giá trị công suất phát **Tx** và nhận **Rx** đo bằng dBm, so với **ngưỡng đúng loại module**.

Đầu quang bẩn, hở hoặc bị xước làm tăng suy hao, nhưng **Rx power thấp không tự chứng minh đầu nối bẩn**: có thể lỗi tuyến, đầu xa không phát, sai bước sóng, đầu TX/RX cắm nhầm hoặc hỏng module. Nếu không có chỉ số DOM, cần dùng máy đo công suất quang hoặc OTDR do người được đào tạo thao tác theo quy trình phù hợp.

**An toàn quang học:** không nhìn trực tiếp vào đầu sợi hoặc cổng phát quang, kể cả không thấy ánh sáng; một số nguồn phát hồng ngoại không nhìn thấy. Không tự ý dùng dụng cụ soi đầu sợi khi chưa cô lập nguồn và chưa tuân thủ quy trình an toàn. Việc tháo, làm sạch và kết nối đầu quang thực hiện bởi người đủ điều kiện với dụng cụ phù hợp.

## 3. Đọc trạng thái cổng ở cả hai đầu mà chưa đổi cấu hình

Các lệnh sau dùng để **đọc trạng thái**. Tên interface chỉ là ví dụ; thay bằng tên thật sau khi xác nhận sơ đồ. Một số lệnh phụ thuộc hệ điều hành, phiên bản và thiết bị.

### 3.1. Linux: NIC, carrier, negotiated speed và log

~~~bash
# Ví dụ interface enp3s0; lệnh đọc, không tự bật/tắt interface
ip -br link show dev enp3s0
ip -s link show dev enp3s0

# ethtool có thể cần cài đặt và quyền phù hợp
ethtool enp3s0
ethtool -S enp3s0

# Xem thông báo kernel gần thời điểm lỗi; tránh xuất cả log nhạy cảm
journalctl -k --since "2026-12-08 02:00:00 UTC" --until "2026-12-08 02:30:00 UTC"
~~~

Điểm cần đọc: `LOWER_UP` hay `NO-CARRIER` (nếu được driver cung cấp), `Link detected`, speed/duplex/auto-negotiation, số lần thay đổi carrier, RX/TX errors, CRC/FCS và các message như link down/up. `ip -s link` hiển thị counter tổng quát; `ethtool -S` có tên counter tùy driver, nên phải kiểm tra ý nghĩa trước khi suy luận.

Không tự chạy `ip link set ... up`, `ethtool -s` hoặc thay speed/duplex trong khi đang thu bằng chứng: các lệnh đó thay đổi trạng thái và có thể làm mất triệu chứng.

### 3.2. Windows: trạng thái adapter và số liệu NIC

~~~powershell
# Đọc adapter, trạng thái và tốc độ báo cáo
Get-NetAdapter | Select-Object Name, InterfaceDescription, Status, LinkSpeed

# Đọc một adapter cụ thể và bộ đếm mạng
Get-NetAdapter -Name "Ethernet" | Format-List Name, Status, LinkSpeed, MediaConnectionState
Get-NetAdapterStatistics -Name "Ethernet"

# Ghi thời điểm UTC tương ứng với kết quả
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")
~~~

`Disconnected` khác `Disabled`: trạng thái thứ nhất thường chỉ thiếu kết nối, trạng thái thứ hai là adapter bị vô hiệu hóa. Tên trường hoặc bộ đếm phần cứng có thể khác theo driver. Nếu cần xem sự kiện đổi trạng thái, đọc Windows Event Viewer ở nhóm System/driver NIC theo thời gian, không bật/tắt adapter khi chưa có phương án kiểm soát.

### 3.3. Switch quản lý: trạng thái, log, bộ đếm và module

Ví dụ **cú pháp kiểu Cisco IOS**; tên lệnh, đầu ra và khả năng hỗ trợ tùy model/hệ điều hành:

~~~text
show interfaces status
show interfaces gigabitEthernet1/0/12
show interfaces gigabitEthernet1/0/12 counters errors
show running-config interface gigabitEthernet1/0/12
show logging
~~~

Với giao diện quang trên một số nền tảng Cisco, lệnh đọc DOM có thể là:

~~~text
show interfaces transceiver detail
~~~

Một số model cần tên giao diện hoặc cú pháp khác; tra đúng tài liệu thiết bị trước khi chạy. Mục tiêu là ghi:

- **Administrative state**, **operational state**, trạng thái err-disabled và nguyên nhân nếu có.
- Tốc độ/duplex đàm phán; trạng thái auto-negotiation; media/transceiver type.
- Thời điểm link đổi trạng thái, lần reboot gần nhất của hai đầu, bộ đếm có tăng không.
- Những counter như CRC, FCS, alignment, symbol, input errors, discards/drops, carrier changes, tùy nền tảng.
- Cấu hình interface hiện tại và log policy liên quan; giữ nguyên trước khi thay đổi.

Không kết luận “cáp hỏng” chỉ từ `input errors`: trường này có thể gom nhiều loại lỗi. `discards` có thể do nghẽn/hàng đợi chứ không chỉ tín hiệu. Lấy **hai ảnh chụp counter cách nhau một khoảng ngắn** phù hợp tình huống để xác định lỗi đang tăng, và nhớ counter có thể reset khi thiết bị reboot, interface reset hoặc driver khởi tạo lại.

## 4. Sơ đồ quyết định: xác định đang thiếu gì

~~~text
Ứng dụng mất kết nối / cổng báo lỗi
               |
               v
Đã xác định đúng hai đầu cáp và thời điểm?
     | Chưa -> Xác minh nhãn, topology, thiết bị/port, log
     | Rồi
     v
Đầu gần bị shutdown/disabled/err-disabled?
     | Có -> Đọc lý do từ config/log, xử lý theo quy trình;
     |        chưa coi là đứt cáp
     | Không
     v
Đầu gần và đầu xa có physical link?
     | Cả hai down -> Kiểm tra nguồn, cổng, dây, connector,
     |                 module, chuẩn và tín hiệu
     | Trạng thái khác nhau -> Kiểm tra thời điểm, driver,
     |                         liên kết một chiều, thiết bị trung gian
     | Cả hai up
     v
Có flap, tốc độ bất thường hoặc counter PHY/CRC tăng?
     | Có -> Khoanh vùng chất lượng vật lý theo hai đầu
     | Không
     v
Chuyển kiểm tra VLAN/STP/LACP, IP/route, DNS, TCP/TLS/HTTP;
không thay cáp khi chưa có bằng chứng
~~~

Một số đường mạng qua media converter, patch panel hoặc thiết bị trung gian có thể khiến hai đầu hiển thị trạng thái khác nhau. Với cáp quang, một chiều truyền bị suy giảm có thể tạo kết nối không đối xứng hoặc lỗi một chiều; đọc optical Rx ở **cả hai phía** và log của thiết bị liên quan.

### 4.1. Cổng bị tắt do cấu hình hay mất tín hiệu?

Giả sử switch báo:

~~~text
Gi1/0/12  administratively down
~~~

**Quan sát:** cổng đang bị vô hiệu hóa bằng cấu hình/quản trị. **Không kết luận:** dây của cổng bị đứt. Kiểm tra cấu hình, lịch thay đổi, mục đích cô lập bảo mật và chủ sở hữu cổng. Chỉ bật cổng khi đã xác nhận đó là hành động hợp lệ; việc bật nhầm cổng bị cô lập có thể tạo loop, vi phạm phân đoạn mạng hoặc đưa thiết bị lỗi trở lại.

Nếu switch báo `err-disabled`, cần xem **reason**. Một cơ chế bảo vệ có thể yêu cầu khắc phục nguyên nhân trước khi enable; bật lại liên tục chỉ lặp sự cố.

### 4.2. Cổng không bị shutdown nhưng không có link

Ví dụ Linux:

~~~text
enp3s0  DOWN  ... NO-CARRIER
ethtool enp3s0:
  Link detected: no
~~~

Đây là **ví dụ minh họa**, đầu ra thực tế khác giữa công cụ và driver. Giả thuyết có thể gồm: dây/đầu nối hỏng, đầu xa mất nguồn/tắt cổng, module không tương thích, lỗi vật lý cổng NIC/switch hoặc dây đang cắm nhầm chỗ.

Bước ít tác động: xác định hai đầu; kiểm tra switch port tương ứng, lịch sử log và nguồn thiết bị; chỉ sau đó mới quyết định phép thử cáp/cổng.

### 4.3. Liên kết up nhưng truy cập dịch vụ vẫn thất bại

Nếu link hai đầu `UP`, tốc độ đúng và không có lỗi vật lý tăng đáng kể, tiếp tục kiểm tra VLAN, STP blocking, port security, LACP, IP address/subnet/gateway, ARP/ND, DNS, firewall, TCP, TLS và HTTP theo triệu chứng.

**STP blocking** có thể giữ link vật lý up nhưng chặn forwarding; cũng có thể có LACP không chọn cổng vào nhóm hoặc VLAN sai. Đổi cáp thường không xử lý được những cơ chế này.

## 5. Quy trình tìm lỗi cáp đồng và đầu nối mà vẫn giữ bằng chứng

### Bước 1 — Chụp trạng thái ban đầu

Ghi ảnh LED nếu hữu ích; quan trọng hơn là log/counter/oper state từ **cả hai đầu** và timestamp UTC. Ghi tốc độ khi up, số lần flap, `CRC/FCS`, địa chỉ/port, VLAN, port security và cáp đi qua patch panel nào.

### Bước 2 — Quan sát đường dây và nguồn

Nhìn cáp và đầu nối xem có gãy gập, căng dây, lẫy gãy, đầu cắm lệch hoặc cổng bị tác động cơ học. Xác nhận thiết bị đầu xa có nguồn, NIC/port được enable, có link LED theo hướng dẫn model. **Không rút cáp để xem khi chưa biết lưu lượng ảnh hưởng.**

### Bước 3 — So sánh với đường lành

Một cổng tương tự cùng model, tốc độ và đường đi nếu đang hoạt động tốt có thể giúp làm đối chứng. Nhưng một cổng “trống” trên switch có thể thuộc VLAN khác hoặc bị chính sách vô hiệu: cần biết **cấu hình tương đương** trước khi so.

### Bước 4 — Thử từng thành phần khi được phép

Nếu đã chuẩn bị cửa sổ thao tác và cách khôi phục:

1. Ghi cấu hình, port, MAC, counter và thời điểm trước thao tác.
2. Thay **một patch cord** bằng cáp tốt đã kiểm chứng đúng chuẩn/độ dài; giữ nguyên hai port, tốc độ và cấu hình.
3. Đo trạng thái link, tốc độ, lỗi theo một khoảng quan sát xác định; thử lưu lượng đọc an toàn.
4. Nếu cần, thử một **port tương đương** đã xác nhận chính sách/VLAN/PoE/config; không đổi dây, port và module cùng lúc.
5. Nếu vấn đề vẫn còn, dùng cable tester hoặc TDR của thiết bị phù hợp để xác định cặp dây, short/open, split pair hoặc khoảng cách tương đối tới vị trí lỗi. Kiểm tra xem công cụ TDR có thể làm gián đoạn link trên model đó hay không trước khi chạy.

**Cách suy luận:** nếu thay patch cord A bằng patch cord B làm link ổn định qua nhiều lần quan sát, giả thuyết patch cord A có vấn đề được củng cố. Muốn xác nhận mạnh hơn, kiểm tra A bằng công cụ đo phù hợp ngoài đường sản xuất; không nhất thiết cắm lại A vào một hệ thống quan trọng chỉ để tái hiện lỗi.

**Không nên:** ép speed/duplex để “lên link” khi chưa biết hai đầu hỗ trợ gì. Với Gigabit Ethernet cáp đồng, auto-negotiation và điều kiện các cặp dây có vai trò quan trọng; một cấu hình cưỡng bức sai có thể làm link down hoặc giảm chất lượng.

## 6. Quy trình tìm lỗi quang, SFP và đầu nối

### Bước 1 — Kiểm tra inventory và trạng thái module

Ghi module đang cắm ở hai phía, loại fiber, tốc độ, bước sóng, chuẩn SR/LR/BiDi/DAC/AOC nếu áp dụng, khoảng cách, firmware và tình trạng nhận module. Kiểm tra log `transceiver not supported`, lỗi port, admin state và trạng thái đầu xa.

### Bước 2 — Thu chỉ số quang ở hai đầu

Ví dụ chỉ số DOM **giả định**:

| Đầu đo | Tx Power | Rx Power | Điều cần chú ý |
| --- | ---: | ---: | --- |
| Switch A | −2,0 dBm | −18,5 dBm | Đối chiếu Rx với ngưỡng chính thức của module A; có thể gần/thấp dưới ngưỡng nếu chuẩn module không cho phép |
| Switch B | −2,3 dBm | −3,0 dBm | So với thông số module B và biến động theo thời gian |

Không có một ngưỡng dBm cố định áp dụng cho mọi transceiver. Một công suất Rx là **−18,5 dBm** có thể quá thấp ở một module, nhưng cách đánh giá phải dựa trên datasheet, tốc độ, chuẩn và ngưỡng cảnh báo được nhà sản xuất công bố. Chỉ số Tx của A không đo trực tiếp công suất **đến** B; suy hao qua tuyến cần tính bằng đo đạc và có thể chịu sai số.

**Cẩn trọng:** `N/A`, 0 hoặc giá trị đứng yên có thể do không hỗ trợ DOM, driver không có dữ liệu hoặc giá trị không hợp lệ; không dùng riêng số này để kết luận không có ánh sáng.

### Bước 3 — Đối chiếu đường quang và cơ chế sai hỏng

- **Không có Rx ở một phía:** kiểm tra đầu xa có phát, đúng sợi TX/RX, đúng đường qua patch panel, module khớp bước sóng/công nghệ.
- **Rx thấp / dao động:** xem suy hao, connector bẩn, mối hàn/adapter, cáp bị gập, chất lượng module. Không lau/rút sợi nếu chưa được phép.
- **Rx có nhưng link không lên:** kiểm tra chuẩn, tốc độ, FEC nếu công nghệ có yêu cầu, cấu hình port và báo lỗi module. Công suất quang đủ **không chứng minh** nội dung tín hiệu được giải mã đúng.
- **Link flap trùng rung động cơ học:** đặt giả thuyết đầu nối lỏng hoặc dây gập, nhưng cần đối chiếu log và phép thử ngoài giờ ảnh hưởng thấp.

Nếu phải dùng power meter hoặc OTDR, thực hiện bởi người có chuyên môn với tuyến được cô lập theo quy trình. OTDR có thể giúp xác định vị trí suy hao/phản xạ, nhưng kết quả cần biết loại sợi, bước sóng đo, chiều đo, dây launch/receive và tình trạng tuyến; không “bắn OTDR” vào tuyến sản xuất đang truyền tín hiệu nếu công cụ/quy trình không cho phép.

## 7. Bộ đếm lỗi: thấy điều gì và chưa thể kết luận điều gì?

Các bộ đếm interface hữu ích nhất khi xem **mức tăng theo thời gian** tại cùng tải và cùng điểm đo:

| Nhóm counter / sự kiện | Ý nghĩa thường gặp | Giới hạn diễn giải |
| --- | --- | --- |
| `CRC` / `FCS errors` | Frame nhận không qua kiểm tra FCS; có thể liên quan tín hiệu/nhiễu/PHY | Không chỉ ra chính xác dây, connector, transceiver hay thành phần đầu xa nào lỗi |
| `symbol/PCS errors` | Lỗi giải mã/symbol ở tầng vật lý hoặc lớp mã hóa tùy công nghệ | Tên và cách đếm đặc thù phần cứng; phải xem tài liệu của NIC/switch |
| `alignment errors` | Một loại lỗi frame/thu nhận được thiết bị ghi nhận | Không phải trên mọi tốc độ và mọi thiết bị đều có ý nghĩa giống nhau |
| `carrier transitions` / link flaps | Tần suất link đổi trạng thái | Có thể do restart đầu xa, power cycling, policy hoặc đường dây |
| `input errors` | Nhóm lỗi đầu vào tổng hợp tùy nền tảng | Chưa đủ quy lỗi vật lý; xem counter chi tiết |
| `drops/discards` | Frame/gói bị bỏ | Có thể do quá tải, buffer, policy, QoS; không đồng nhất với cáp lỗi |
| `late collisions` | Có thể là dấu hiệu bất thường trong Ethernet half-duplex cũ | Không dùng như thước đo tổng quát cho liên kết full-duplex hiện đại |

Ví dụ minh họa, đọc switch hai lần cách nhau 60 giây (khi việc đọc không gây tải đáng kể):

~~~text
Port Gi1/0/12, 1000 Mb/s, full-duplex, link UP
02:00:00 UTC — FCS errors: 1,250; RX packets: 3,000,000
02:01:00 UTC — FCS errors: 1,475; RX packets: 3,100,000
Delta: +225 FCS errors trên 100,000 gói RX tăng thêm
~~~

**Quan sát:** FCS error đang tăng trong khoảng một phút; không phải chỉ là lỗi tồn lưu từ tuần trước. **Giả thuyết:** tín hiệu trên đường nhận có vấn đề, ví dụ dây/connector/PHY hoặc phần truyền ở đầu xa. **Chưa kết luận:** chắc chắn patch cord A hỏng. Tiếp tục xem cùng quãng thời gian ở đầu đối diện, log link flap, speed/duplex và phép thử dây có kiểm soát.

Những counter tăng sau đợt reboot hoặc thay interface driver có thể mất tính liên tục; ghi rõ counter được reset hay không. Phần trăm lỗi được tính với mẫu phù hợp và cần xét khối lượng traffic, không chỉ nêu số lỗi tuyệt đối.

## 8. Tình huống thực tế và cách khoanh vùng

### Tình huống A — Máy trạm mất mạng, LED tối

**Triệu chứng:** nhân viên báo “mạng bị mất hoàn toàn” sau khi chuyển chỗ ngồi. Windows báo adapter `Disconnected`, switch ghi `notconnect`.

**Quan sát:** không có link hoạt động tại hai điểm đo trong thời gian kiểm tra. Chưa biết là dây cắm nhầm patch panel, patch cord bị gãy lẫy, port không hoạt động hay đầu xa chưa nối.

**Quy trình:**

1. Xác minh đúng ổ tường, port switch, sơ đồ patch panel và nguồn của máy trạm.
2. Ghi trạng thái cổng, log và cấu hình; không sửa VLAN/DNS trước khi có link.
3. Quan sát hai đầu dây, nhãn và đầu nối; nếu được phép, thay một patch cord tốt đã xác minh, giữ nguyên port.
4. Đo lại link/speed và làm một phép thử IP sau khi link lên; nếu không lên, xem dây cố định/patch panel bằng cable tester.

**Kết luận mẫu:** “Port Gi1/0/12 và NIC A chưa có carrier lúc 09:10. Sau khi thay patch cord bị gãy lẫy bằng cord đã kiểm tra, hai đầu lên 1 Gb/s và không ghi nhận flap trong 15 phút. Patch cord cũ cần được thử nghiệm ngoài tuyến để xác định lỗi vật lý.” Không suy rộng rằng mọi sự cố của mạng văn phòng đều do dây.

### Tình huống B — Link lên 100 Mb/s thay vì 1 Gb/s

**Bối cảnh:** hai đầu hỗ trợ 1000BASE-T, bình thường đạt 1 Gb/s; hôm nay liên kết chỉ báo 100 Mb/s.

**Giả thuyết cạnh tranh:** lỗi một hoặc nhiều cặp dây, thay patch cord không đạt chuẩn, cổng cấu hình giới hạn 100 Mb/s, thiết bị trung gian chỉ hỗ trợ 100 Mb/s hoặc auto-negotiation không tương thích.

**Ưu tiên kiểm tra:** ghi speed và auto-negotiation từ hai đầu; kiểm tra topology có switch/media converter nào ở giữa; đối chiếu cấu hình khi hệ thống còn hoạt động bình thường; kiểm tra cáp bằng cable tester/TDR nếu cần. Việc chỉ đạt 100 Mb/s **không xác nhận** cặp 4–5 hoặc 7–8 đã đứt; công cụ chứng nhận cáp mới có cơ sở đo cụ thể.

### Tình huống C — Quang một chiều có Rx thấp

**Bối cảnh:** switch A thấy Rx thấp ngoài ngưỡng cảnh báo của đúng module đang dùng, switch B thấy Rx bình thường; link chập chờn.

**Diễn giải có căn cứ:** đường **truyền từ B về A** hoặc phần nhận ở A cần được kiểm tra trước. Các khả năng là module phát B, suy hao sợi/connector trên chiều B→A, đầu nhận A hoặc vấn đề tương thích; không mặc định đầu nối ở A bẩn.

**Bằng chứng tiếp:** log link flap cùng timestamp, module ID/wavelength, DOM hai phía, sơ đồ pair và suy hao đo bởi kỹ thuật viên quang. Nếu cần thay module hoặc vệ sinh đầu quang, thực hiện trong cửa sổ đã thống nhất, ghi giá trị Rx trước/sau và chỉ thay một thành phần.

### Tình huống D — Link up nhưng ứng dụng HTTPS không mở được

**Bối cảnh:** switch báo link up 1 Gb/s, không có CRC/FCS tăng trong khoảng kiểm tra; máy không vào được `https://intra.example.test`.

**Giới hạn bằng chứng:** link vật lý đang hoạt động ở thời điểm đó; chưa đủ chứng minh toàn bộ đường mạng tốt, nhưng không có dấu hiệu ngay để ưu tiên thay dây. Tiếp tục với VLAN/STP, IP/gateway, ARP/ND, DNS, TCP/443, TLS, HTTP và log máy chủ. Một kết quả `curl: (6) Could not resolve host` cần được điều tra ở luồng phân giải tên, không phải nguyên nhân trực tiếp từ LED link.

### Tình huống E — Cổng err-disabled sau khi cắm thiết bị mới

**Bối cảnh:** người dùng thấy LED không hoạt động, switch báo cổng `err-disabled` và log ghi chính sách bảo vệ được kích hoạt.

**Giải thích:** cổng không cho truyền do cơ chế bảo vệ; một sợi dây vẫn có thể tốt về điện. Đọc lý do (ví dụ BPDU Guard hoặc port security) và xét thiết bị được cắm là gì; không tự bật lại bằng lệnh khôi phục nếu chưa xử lý hành vi kích hoạt bảo vệ. Đặc biệt, một switch nối nhầm vào access port có thể gây loop hoặc thay đổi topology khi bật lại.

## 9. Mẫu bằng chứng và quy trình bàn giao

Một biên bản nên giúp người khác nhận biết **cùng đường liên kết** đã được đo như thế nào:

~~~text
Incident ID:
Thời gian UTC / thời gian bắt đầu lỗi:
Dịch vụ và tác động (client, rack, tầng, VLAN):
Đầu A: thiết bị / interface / admin state / oper state / module:
Đầu B: thiết bị / interface / admin state / oper state / module:
Sơ đồ dây: patch cord / patch panel / dây trục / ODF / media converter:
Loại media: đồng (Cat..., chiều dài dự kiến) hoặc quang (fiber/module/wavelength):
LED / link state / negotiated speed / duplex / PoE state nếu có:
Log đổi trạng thái và mốc thời gian hai đầu:
Counter trước: CRC/FCS, symbol, link transitions, RX/TX...
Counter sau / delta / thời gian / tải lưu lượng:
Thông số quang Tx/Rx và ngưỡng theo đúng module (nếu có):
Thông báo lỗi nguyên văn, request ID của ứng dụng (nếu liên quan):
Quan sát E1/E2/E3 và nguồn:
Giả thuyết còn chờ xác minh:
Phép thử đã làm (tác động, ai thực hiện, thời gian):
Thành phần đã đổi: trước/sau, có rollback hay không:
Tiêu chí đánh giá / kết quả kiểm chứng:
Giới hạn bằng chứng và bước tiếp:
~~~

**Ví dụ kết luận hợp lệ:** “Ở 02:10 UTC, cổng Switch-A Gi1/0/12 có admin up, oper down, đầu xa NIC-B báo no carrier. Sau khi kiểm tra nguồn đầu xa và thay một patch cord trong cửa sổ cho phép, hai đầu lên link và duy trì ổn định; cần kiểm tra patch cord cũ bằng cable tester để kết luận vị trí lỗi.” Câu này cho biết mức chắc chắn; không nhầm “đã phục hồi” với “đã chứng minh nguyên nhân chính xác”.

## 10. Bài tập thực hành và đáp án

### Bài 1 — Link down có nhất thiết là cáp đứt?

Switch ghi `administratively down` còn người dùng yêu cầu thay dây mạng. Bạn sẽ làm gì đầu tiên?

**Đáp án:** kiểm tra cấu hình và lý do cổng bị disable, lịch thay đổi và người chịu trách nhiệm. Đây là trạng thái quản trị, không tự chứng minh hỏng dây. Không bật cổng khi chưa được phép, vì có thể đang cách ly thiết bị có sự cố hoặc vi phạm chính sách an ninh.

### Bài 2 — Phân biệt mất link với lỗi DNS

Trên máy Linux, `ethtool enp3s0` báo `Link detected: yes`, speed 1000 Mb/s; `curl` báo “Could not resolve host”.

**Đáp án:** link vật lý của NIC đang lên trong thời điểm đo. Cần kiểm tra hostname, resolver đang dùng, cache, proxy, cách cURL phân giải tên và tính kết nối DNS. Kết quả này không đủ chỉ định thay dây; cũng chưa bảo đảm link không có lỗi FCS, nên chỉ mở rộng kiểm tra vật lý nếu có tín hiệu hỗ trợ như flap/counter tăng.

### Bài 3 — Counter lỗi tích lũy

Một switch có `CRC=8,000` sau nhiều tháng hoạt động. Bạn có thể khẳng định cáp đang lỗi ngay lúc này?

**Đáp án:** chưa. Đọc hai mốc counter trong khoảng thời gian có triệu chứng, ghi lượng frame nhận, reset counter và log link flap; xem lỗi có đang tăng hay không. Sau đó mới kiểm tra cáp/connector/module theo đường nhận.

### Bài 4 — Giá trị Rx −18 dBm

Switch quang ghi `Rx Power=-18 dBm`. Có đủ cơ sở khẳng định module hỏng không?

**Đáp án:** không. Phải biết chuẩn/module, ngưỡng cảnh báo và giá trị hoạt động bình thường; kiểm tra Tx ở đầu đối diện, sợi TX/RX, suy hao tuyến và khả năng dữ liệu DOM đáng tin cậy. Rx thấp có nhiều nguyên nhân, cần đo đối chứng và quyền thao tác quang phù hợp.

### Bài 5 — Chọn thứ tự tối ưu

Một cổng vừa mất link. Có bốn lựa chọn: (A) restart switch; (B) đổi speed/duplex và ép 100 Mb/s; (C) đọc admin/oper state, log, counter và đầu xa; (D) rút toàn bộ dây ở patch panel để cắm lại.

**Đáp án:** chọn **C**. Các bước A/B/D có thể gây gián đoạn, làm mất chứng cứ hoặc tạo thêm lỗi. Khi đã biết đường đi và có quyền thao tác, kiểm tra đối chứng từng thành phần với kế hoạch khôi phục.

### Bài 6 — Phân tích liên kết chập chờn

Cổng A ghi link down/up lúc 10:01, 10:05 và 10:08. Đầu B cùng lúc khởi động lại do nguồn điện chập chờn. Có nhất thiết lỗi cáp A–B không?

**Đáp án:** không. Hai sự kiện đồng thời **phù hợp** với giả thuyết đầu B mất nguồn làm link down. Cần xác nhận timestamp, log nguồn và chu kỳ reboot đầu B; theo dõi link sau khi nguồn ổn định. Chỉ kiểm tra dây sâu hơn nếu tiếp tục có flap hoặc counter lỗi khác, hoặc nếu có thêm bằng chứng vật lý.

## 11. Danh sách kiểm trước khi kết luận nguyên nhân vật lý

- [ ] Tôi xác định **đúng hai đầu** liên kết và những thành phần trung gian (patch panel/ODF/media converter).
- [ ] Tôi ghi thời điểm, port, admin state, oper state, link LED theo model và log đổi trạng thái.
- [ ] Tôi phân biệt `disabled/err-disabled` với mất carrier hoặc đứt cáp.
- [ ] Tôi xem speed/duplex, khả năng auto-negotiation, lỗi CRC/FCS, symbol, flap và **mức tăng** của counter.
- [ ] Với đồng, tôi kiểm tra đầu nối, đường dây và dùng tester/TDR đúng điều kiện nếu cần.
- [ ] Với quang, tôi kiểm tra module, bước sóng, fiber type, TX/RX, DOM và ngưỡng **đúng module**.
- [ ] Tôi không nhìn vào đầu sợi quang, không tháo/clean/test tuyến quang đang chạy ngoài quy trình an toàn.
- [ ] Tôi dùng phép kiểm tra ít tác động trước khi rút dây, thay module, bật cổng hoặc đổi cấu hình.
- [ ] Nếu thay đổi, tôi chỉ thay một yếu tố mỗi lần và ghi cách kiểm chứng/khôi phục.
- [ ] Nếu link up ổn định mà không có bằng chứng hỏng vật lý, tôi chuyển sang tầng 2/3/4/TLS/HTTP phù hợp triệu chứng.
- [ ] Tôi giữ riêng **quan sát**, **giả thuyết**, **kết luận đã kiểm chứng** và **hành động phục hồi**.

**Kết luận bài học:** mất mạng là một triệu chứng, không phải chẩn đoán. Khi biết cổng có link hay không, được enable hay bị bảo vệ, counter có tăng hay không và đường truyền đồng/quang được nối như thế nào, bạn có thể chọn phép thử tiếp theo đúng tầng, giữ bằng chứng và tránh thay cáp hoặc đổi cấu hình theo phỏng đoán.

