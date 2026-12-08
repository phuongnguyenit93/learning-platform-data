# Nhận diện vòng lặp tầng hai, bão quảng bá và thay đổi spanning tree

Trong mạng LAN, người dùng có thể báo mất kết nối ngắt quãng, không nhận được địa chỉ DHCP, không truy cập được gateway hoặc ứng dụng chậm bất thường dù các interface vẫn hiển thị trạng thái **up**. Một nhóm sự cố đáng chú ý là **vòng lặp Ethernet tầng hai**, **bão quảng bá (broadcast storm)** và **thay đổi cấu trúc cây spanning tree (STP)**. Chúng có thể xuất hiện đồng thời, nhưng không đồng nghĩa với nhau. Nếu chỉ thấy lưu lượng quảng bá tăng rồi kết luận “STP lỗi” và thay đổi cấu hình ngay, kỹ sư có thể làm sự cố lan rộng.

Bài thuộc chương **Mạng cục bộ** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn quy trình xác định triệu chứng và phạm vi VLAN bị ảnh hưởng, kiểm tra thông tin MAC/port, trạng thái STP, counter interface, gói tin và log; sau đó hình thành, kiểm chứng và loại trừ giả thuyết trước khi xử lý. Kiến thức nền về DNS, IP, routing, TCP, TLS và HTTP vẫn hữu ích để phân biệt lỗi LAN với lỗi ở các tầng khác, nhưng trọng tâm ở đây là **ranh giới chuyển mạch tầng hai**.

## 1. Phân biệt ba hiện tượng

| Hiện tượng | Bản chất | Dấu hiệu có thể quan sát | Điều chưa thể kết luận |
| --- | --- | --- | --- |
| **Vòng lặp tầng hai (L2 loop)** | Có đường chuyển tiếp Ethernet khép kín đang hoạt động trong cùng miền chuyển mạch/VLAN, khiến frame có thể quay lại và tiếp tục được chuyển tiếp | Frame lặp, MAC của một host bị học qua nhiều port liên tiếp, lưu lượng flood tăng, thiết bị quá tải | Chỉ có MAC flapping hoặc packet loss chưa chứng minh vị trí vòng lặp |
| **Bão quảng bá (broadcast storm)** | Lượng frame broadcast lớn tới mức tiêu hao đáng kể băng thông, khả năng xử lý hoặc tài nguyên chuyển mạch | Broadcast packets/s cao, tăng trên nhiều port cùng VLAN, CPU/queue drop cao, DHCP/ARP chậm | Không phải bão nào cũng do vòng lặp; một thiết bị lỗi hoặc workload phát broadcast quá nhiều cũng có thể gây ra |
| **Thay đổi spanning tree (topology change)** | STP/RSTP/MSTP nhận biết sự kiện làm thay đổi topology chuyển tiếp hoặc tạo thông báo thay đổi topology | Bộ đếm topology change tăng, log port state/role thay đổi, một số MAC entry bị aging nhanh/flush | Một topology change có thể hoàn toàn bình thường khi dự phòng chuyển đường; không tự động chứng minh có loop |

Một vòng lặp có thể gây bão broadcast, multicast và **unknown unicast flooding**, kéo theo CPU tăng, MAC table bất ổn và gián đoạn dịch vụ. Ngược lại, một uplink bị chập chờn có thể tạo nhiều sự kiện topology change **mà không có vòng lặp**. Luôn tách **triệu chứng**, **nguyên nhân trực tiếp** và **nguyên nhân gốc**.

### Vì sao Ethernet loop đặc biệt nguy hiểm?

Ethernet frame tầng hai thông thường **không có trường TTL/hop limit** như gói IP. Switch sẽ flood frame broadcast, multicast cần flood hoặc unicast chưa biết MAC đích ra các port thích hợp trong cùng VLAN (trừ port nhận, theo quy tắc chuyển mạch). Nếu topology có chu trình chuyển tiếp và không có cơ chế chặn, bản sao frame có thể chạy vòng, bị nhân bản ở các nhánh, làm bảng MAC thay đổi liên tục và khiến băng thông đầy.

Ví dụ topology có hai đường vật lý giữa switch A và B:

~~~text
                Liên kết 1
            +----------------+
            |                |
        [Switch A]        [Switch B]
            |                |
            +----------------+
                Liên kết 2

Nếu cả hai đường đồng thời forwarding trong cùng VLAN
mà không được phối hợp bằng STP hoặc LAG hợp lệ:
=> có thể tồn tại vòng lặp tầng hai.
~~~

**Lưu ý:** Hai sợi cáp song song không đương nhiên gây loop. Với STP hoạt động đúng, một nhánh dự phòng sẽ không forwarding cho instance/VLAN liên quan; với LAG/LACP được cấu hình đồng bộ hai đầu, các member được coi là một liên kết logic. Rủi ro xuất hiện khi đường vật lý, VLAN, chế độ LAG hoặc miền STP không khớp với topology dự kiến.

## 2. STP phòng vòng lặp như thế nào?

**Spanning Tree Protocol (STP)** xây dựng topology chuyển tiếp không vòng lặp trong từng miền/instance áp dụng, bằng cách trao đổi **BPDU** và xác định port forwarding hay không forwarding. Tùy thiết bị có các biến thể như **STP 802.1D**, **RSTP 802.1w** và **MSTP 802.1s**; một số nền tảng hỗ trợ instance theo từng VLAN hoặc nhóm VLAN. Không giả định mọi hãng có cùng số instance, thời gian hội tụ hay tên lệnh.

Các khái niệm cần đọc trong output:

- **Root bridge:** switch được chọn làm gốc của instance spanning tree. Bridge ID gồm priority và thành phần định danh MAC; thiết bị có Bridge ID tốt hơn theo quy tắc bầu chọn sẽ thắng. Khi phân tích phải xem **root thực tế của đúng VLAN/instance**, không chỉ nhìn root của VLAN mặc định.
- **Root port:** cổng có đường tốt nhất về root trên một bridge không phải root.
- **Designated port:** cổng được chọn để chuyển tiếp cho một phân đoạn mạng.
- **Alternate/backup:** vai trò dự phòng trong RSTP, thường ở trạng thái không forwarding. Tên/khả năng hiển thị tùy biến thể và hãng.
- **Port state:** STP truyền thống có blocking, listening, learning, forwarding và disabled; RSTP thường mô tả discarding, learning, forwarding. **Role** và **state** là hai thuộc tính khác nhau.
- **Topology change:** báo hiệu thay đổi forwarding topology. Trong STP truyền thống có cơ chế TCN; RSTP/MSTP dùng thông tin topology change trong BPDU với cơ chế hội tụ khác. Đếm các thay đổi cần đối chiếu port và timestamp.

BPDU STP thông thường sử dụng địa chỉ MAC multicast link-local **01:80:c2:00:00:00**. Frame này thường được xử lý trong phạm vi một liên kết switch; không kỳ vọng thấy nó đi xuyên qua các bridge như broadcast ứng dụng. Việc **không thấy BPDU trên một bản capture** chưa chứng minh thiết bị không phát BPDU: SPAN/mirror, NIC và hệ điều hành có thể lọc hoặc không phản chiếu frame điều khiển.

### Thay đổi STP có thể làm gì với lưu lượng?

Khi đường dự phòng tiếp quản sau khi uplink chính lỗi, STP có thể đổi port role/state và cập nhật thông tin topology. Một số hệ thống sẽ aging nhanh hoặc flush entry MAC liên quan để học lại, dẫn đến **unknown-unicast flooding tạm thời**. Điều này có thể tạo đợt lưu lượng tăng trong lúc hội tụ nhưng **không đồng nghĩa** broadcast storm kéo dài.

Một topology change đơn lẻ khi bảo trì chuyển uplink có thể bình thường. Hàng chục thay đổi trong vài phút, đặc biệt cùng một port, lại gợi ý **link flap, mất ổn định BPDU, thiết bị đầu cuối đấu nối sai hoặc lỗi đường dự phòng**. Cần tìm chứng cứ thay vì chỉ xem tổng bộ đếm TC.

## 3. Nhìn triệu chứng theo phạm vi trước khi gán nguyên nhân

| Quan sát từ người dùng/hệ thống | Liên hệ khả dĩ với L2 | Cần kiểm tra thêm |
| --- | --- | --- |
| Nhiều máy trong cùng VLAN không nhận DHCP, ARP chậm | Broadcast bị nghẽn, switch quá tải, DHCP frame bị ảnh hưởng | Capture DHCP/ARP, broadcast pps, DHCP server/snooping và đường L3 liên quan |
| Gateway cùng subnet ping mất gói, interface vẫn up | Congestion, MAC flapping, lỗi port hoặc host | ARP table, MAC table, interface errors, route và tải CPU |
| Nhiều MAC liên tục di chuyển giữa hai switchport | Có thể có loop, bridging ngoài ý muốn, hoặc thiết bị multihoming | MAC move logs, sơ đồ dây, EtherChannel/MLAG, VLAN, thiết bị ở hai port |
| Broadcast/multicast/unknown-unicast flood tăng mạnh | Có thể có vòng lặp hoặc nguồn lưu lượng bất thường | Counters theo VLAN và port, packet capture, nguồn phát, policy storm control |
| TCN/TC tăng đúng lúc lỗi | STP đang nhận biết thay đổi topology | Port nguồn TC, trạng thái link, root ID và cấu hình edge/guard |
| Một ứng dụng HTTP chậm nhưng LAN pps/CPU bình thường | Có thể lỗi DNS/TLS/HTTP, máy chủ, route L3 | DNS resolution, TCP connect, TLS handshake, HTTP timing và application log |

**Không đánh đồng số liệu:** broadcast theo packets/s (pps) khác với tỷ lệ sử dụng đường truyền theo bits/s. Một lượng lớn frame nhỏ có thể làm CPU/ASIC/queue căng thẳng ngay cả khi băng thông tính theo bit chưa đạt 100%. Cần xem cả broadcast packets, multicast, unknown unicast, discards, input/output rate và CPU.

## 4. Quy trình chẩn đoán dựa trên bằng chứng

### Bước 1 — Xác lập mốc thời gian và ranh giới ảnh hưởng

Ghi rõ: VLAN nào, switch nào, port nào, người dùng nào, từ mấy giờ, có mất kết nối liên tục hay theo đợt, các VLAN khác có bị ảnh hưởng không. Đồng bộ múi giờ các log, ghi thời điểm tốt gần nhất, thời điểm bắt đầu lỗi, thay đổi gần đây như cắm thêm switch nhỏ, thay uplink, nâng cấp firmware, đổi trunk, LAG hoặc triển khai máy ảo bridge.

Ví dụ phát biểu tốt:

> “Từ 10:12 đến 10:18 (UTC+7), 70% host VLAN 120 tại tầng 3 không ping được gateway liên tục; switch SW-Access-3 tăng broadcast ingress từ khoảng 400 lên 18.000 pps ở Gi1/0/12, log báo MAC move giữa Gi1/0/11 và Gi1/0/12. VLAN 130 trên cùng switch không có biểu hiện tương tự.”

Đây là **tập quan sát**, chưa phải kết luận vòng lặp nằm tại Gi1/0/12. Định danh switch, port, VLAN và mốc thời gian cho phép các phép thử tiếp theo có mục tiêu.

### Bước 2 — Kiểm tra sức khỏe switch và tốc độ tăng counter

Trên switch hỗ trợ CLI dạng Cisco-like, nhóm lệnh **ví dụ chỉ đọc** thường là:

~~~text
show interfaces status
show interfaces counters
show interfaces counters errors
show interfaces Gi1/0/12
show logging
~~~

Tên lệnh và kiểu counter khác giữa Cisco IOS/IOS-XE, NX-OS, Junos và các hãng khác; chọn lệnh tương đương theo thiết bị thật. Quan sát **broadcast ingress/egress**, errors, discards, utilization, CPU, thời điểm port up/down và tốc độ tăng số đếm. Không tự xóa counter vì sẽ mất baseline trước sự cố.

Nếu chỉ có **bộ đếm tích lũy**, lấy hai mẫu cách nhau một khoảng xác định để ước lượng:

\[
\text{broadcast pps}=\frac{C(t_2)-C(t_1)}{t_2-t_1}
\]

Ví dụ counter broadcast ở cùng port, cùng hướng tăng từ 1.200.000 lên 1.380.000 sau **10 giây** thì tốc độ trung bình là **18.000 pps**. Kiểm tra counter có bị reset hoặc wrap, log/timestamp có khớp hay không. Nếu tổng cả VLAN tăng, đừng cộng chồng ingress và egress của nhiều port rồi gọi đó là số frame nguồn phát duy nhất.

### Bước 3 — Đối chiếu bảng MAC và log MAC move

~~~text
show mac address-table dynamic vlan 120
show mac address-table address 00aa.bbcc.ddee
show logging | include MAC|MOVE|FLAP
~~~

Đây là cú pháp tham khảo theo họ thiết bị Cisco-like, không phải lệnh chuẩn trên mọi hãng. Trên cùng VLAN, nếu MAC của một host liên tục xuất hiện lần lượt ở Gi1/0/11 rồi Gi1/0/12 trong vài giây, phải kiểm tra topology nối với hai cổng ấy.

**MAC flapping là tín hiệu mạnh nhưng chưa đủ để xác nhận loop.** Di chuyển máy ảo, chuyển đổi thiết bị HA, NIC teaming, MLAG không đồng bộ hoặc MAC trùng cũng có thể làm switch học cùng một MAC qua nhiều port. Kết luận cần cả sơ đồ cáp, cấu hình LAG/port-channel, VLAN và timestamp. Nếu chỉ MAC của một máy dịch chuyển một lần trong bảo trì, đó không phải bằng chứng bão quảng bá.

### Bước 4 — Kiểm tra STP của đúng VLAN/instance

~~~text
show spanning-tree vlan 120
show spanning-tree vlan 120 detail
show spanning-tree interface Gi1/0/11 detail
show spanning-tree interface Gi1/0/12 detail
~~~

Khi đọc kết quả, tìm:

1. **Root bridge ID và root port:** có thay đổi so với topology mong muốn không? Root của instance có trùng ở các switch được kiểm tra không?
2. **Port role/state:** các nhánh dự phòng có thực sự không forwarding trong cùng VLAN/instance không? Có cả hai đường song song forwarding ngoài dự kiến không?
3. **Topology change count / last change:** tăng khi nào và port nào ghi nhận sự kiện? Có cùng thời điểm link flap hoặc MAC move không?
4. **Edge/PortFast, BPDU Guard/Filter, Root Guard, Loop Guard:** hiện đang bật/tắt ở đâu, phù hợp loại port không? Kiểm tra cấu hình thực tế, không tự thay đổi.
5. **Trunk allowed VLAN, native VLAN, MST region, LAG/MLAG:** cùng một liên kết có đang tham gia nhất quán vào instance hay không?

Trong STP chuẩn, switch có thể chặn đường dự phòng và bảo vệ topology. Nhưng nếu BPDU bị lọc, có đường kết nối không trao đổi BPDU hoặc các miền STP không khớp, vòng lặp vẫn có thể hình thành. **Không khuyến nghị tắt STP hoặc BPDU Guard để “cho mạng thông”**.

### Bước 5 — Thu gói tin tại điểm có giá trị nhất

Ưu tiên SPAN/mirror hoặc thiết bị capture đã được cấp phép. Trên Linux đặt tại port có thể quan sát lưu lượng liên quan:

~~~bash
sudo tcpdump -i eth0 -e -nn -c 200 \
  'ether broadcast or ether dst 01:80:c2:00:00:00'
~~~

Lệnh ví dụ chỉ lấy 200 frame để tránh thu thập không giới hạn. Nó **không bắt mọi multicast hay unknown unicast**, và có thể không thấy BPDU vì khả năng mirror/lọc của thiết bị. Nếu dùng Wireshark, một số display filter hữu ích:

~~~text
eth.dst == ff:ff:ff:ff:ff:ff
stp
arp
bootp
~~~

Phân tích địa chỉ nguồn, MAC đích, VLAN tag, loại frame, nhịp lặp, ARP request cùng nội dung xuất hiện nhiều lần, và đối chiếu trên các điểm capture khác. ARP lặp lại **có thể** do host không nhận trả lời trong điều kiện bình thường; không quy mọi ARP repeat thành vòng lặp. Nếu capture thấy bản sao frame giống nhau đi qua nhiều cổng theo vòng quay, đồng thời có MAC move và counter flood, giả thuyết L2 loop mạnh hơn.

**Bảo vệ chứng cứ:** SPAN có thể rơi gói khi nghẽn; một lần capture không thấy frame không chứng minh không có frame. Giới hạn thời gian/dung lượng capture, tránh lưu payload và thông tin nhạy cảm không cần thiết. Không tạo loop chủ động trong production để “xác nhận”.

### Bước 6 — Tách vòng lặp với các giả thuyết cạnh tranh

| Giả thuyết | Bằng chứng kỳ vọng | Phép thử phân biệt |
| --- | --- | --- |
| Vòng lặp do kết nối L2 thừa | Flood tăng cùng VLAN, MAC flapping giữa các port trong chu trình, nhiều frame lặp, STP không chặn đúng nhánh | Đối chiếu sơ đồ dây/trunk, STP role/state, MAC log và capture hai đầu |
| Uplink vật lý chập chờn | Port up/down, lỗi vật lý hoặc mất tín hiệu, TC tăng theo flap, không nhất thiết có storm | Log port, optical metrics, interface errors, TC timestamp; kiểm tra cáp/SFP theo quy trình |
| Một host phát broadcast bất thường | Tốc độ broadcast ingress tập trung từ một port, ít hoặc không có MAC flapping | SPAN port nguồn, phân tích loại frame, lưu lượng host, chương trình gây phát |
| STP root thay đổi ngoài kế hoạch | Root ID/root port đổi, BPDU hoặc log ghi event, đường truyền có thể hội tụ lại | So root dự kiến và root thực tế, kiểm tra switch mới/trunk và priority |
| LAG/MLAG không đồng bộ | Member port/port-channel trạng thái bất thường, MAC move hoặc traffic phân phối không đúng | So cấu hình cả hai đầu, LACP state, VLAN allow list, MLAG consistency |
| Lỗi ứng dụng/DNS/L3 độc lập | L2 counters, STP và MAC ổn định nhưng truy cập tên miền/API lỗi | Kiểm tra DNS, IP route, TCP, TLS, HTTP log theo cùng timestamp |

Chỉ thay một điều kiện kiểm tra tại một thời điểm; đừng vừa xóa MAC table, reset STP, đổi VLAN và shut nhiều port khiến không thể truy ra thay đổi nào đã làm tình trạng tốt lên.

## 5. Ba tình huống thực tế giả định

### Tình huống A — Cắm thêm switch không quản lý gây vòng lặp

**Bối cảnh:** VLAN 120 ở tầng 3 hoạt động ổn định. Một thiết bị switch nhỏ không quản lý được đấu vào hai cổng access cùng VLAN trên SW-Access-3. Giả sử hệ thống **không nhận/không xử lý BPDU hợp lệ qua đường này** (do BPDU bị lọc hoặc thiết bị không chuyển tiếp BPDU), nên không có nhánh nào được chặn để phá chu trình chuyển tiếp.

~~~text
SW-Access-3 Gi1/0/11 ----\
                          [Switch không quản lý]
SW-Access-3 Gi1/0/12 ----/
       (Hai cổng access cùng VLAN 120)
~~~

**Dòng thời gian minh họa:**

| Thời điểm | Dữ liệu quan sát |
| --- | --- |
| 10:11 | VLAN 120 hoạt động bình thường, ~400 broadcast pps trên uplink |
| 10:12 | Nhân viên cắm dây thứ hai vào switch nhỏ |
| 10:12–10:13 | Broadcast pps tăng lên >18.000; CPU và output drops tăng |
| 10:13 | Log MAC move cho nhiều MAC giữa Gi1/0/11 và Gi1/0/12 |
| 10:14 | Các máy VLAN 120 báo DHCP, ARP và gateway timeout; VLAN khác ít ảnh hưởng |
| 10:15 | Đối chiếu cáp xác nhận hai đường vào cùng switch nhỏ; không thấy port blocking cho VLAN 120 |

**Phân loại:**

- **Triệu chứng:** host VLAN 120 mất kết nối, DHCP/ARP timeout, CPU switch và broadcast tăng.
- **Nguyên nhân trực tiếp:** topology forwarding của VLAN 120 có chu trình hoạt động, làm frame bị flood/lặp, MAC table thay đổi liên tục và tài nguyên chuyển mạch bị chiếm dụng.
- **Nguyên nhân gốc có thể kiểm chứng:** quy trình đấu nối cho phép tạo đường L2 thừa qua switch không quản lý; cơ chế bảo vệ STP/BPDU ở vị trí này không hoạt động như thiết kế. Cần xác nhận sơ đồ vật lý, cấu hình port và lịch sử thay đổi trước khi kết luận phần quy trình.

**Cô lập và phục hồi:** theo quy trình xử lý sự cố, sau khi xác minh hai cáp cùng tạo vòng và đánh giá ảnh hưởng, phối hợp người có quyền tháo **một** kết nối thừa hoặc cô lập đúng port gây vòng; giữ một đường còn hợp lệ. Ghi counter/log trước và sau, xác minh port/STP state, MAC table ổn định, broadcast giảm và người dùng VLAN 120 truy cập gateway/DHCP/HTTP bình thường. Nếu thiết bị không quản lý không hề tạo vòng theo sơ đồ thực, phải quay lại giả thuyết nguồn broadcast bất thường.

### Tình huống B — Nhiều topology change nhưng không có loop

**Bối cảnh:** uplink quang trên SW-Access-5 mất tín hiệu ngắn từng đợt do module/cáp lỗi. STP chuyển từ nhánh chính sang nhánh dự phòng rồi quay lại. Người dùng thấy rớt mạng vài giây; bảng log có nhiều topology change.

| Bằng chứng minh họa | Ý nghĩa |
| --- | --- |
| Log uplink Gi1/0/48 up/down đúng lúc TC tăng | Link flap là giả thuyết mạnh |
| Root bridge ID giữ nguyên; root port đôi lúc đổi | STP đang tái hội tụ theo tình trạng đường |
| Broadcast pps và MAC move không tăng kéo dài | Chưa có dấu hiệu điển hình của bão do loop |
| Optical Rx power dao động ngoài ngưỡng cho phép | Cần điều tra sợi quang/SFP/đầu nối |

**Kết luận phù hợp:** “Thay đổi STP tương quan với uplink flap, gây gián đoạn chuyển đường”; chưa có đủ bằng chứng L2 loop. Phương án tiếp theo là kiểm tra vật lý/optics và thay thế theo quy trình, sau đó theo dõi port flap, TC và kết nối thực. Không chỉ chỉnh STP timer để che mất tín hiệu đường vật lý.

### Tình huống C — Broadcast cao do một nguồn, không phải vòng lặp

**Bối cảnh:** một thiết bị IoT lỗi phần mềm phát ARP request với tốc độ bất thường. Counter ingress broadcast tập trung ở cổng Gi1/0/24; các cổng khác chủ yếu nhận flood, MAC table ổn định, STP không ghi topology change.

Các phép thử: mirror Gi1/0/24 trong thời gian ngắn, nhận diện MAC nguồn và chu kỳ ARP; xem CPU/counter của endpoint; đối chiếu tốc độ ingress với uplink và mức tăng trên các cổng trong VLAN. Khi có đủ bằng chứng và được phê duyệt, cô lập thiết bị phát hoặc xử lý ứng dụng/firmware của nó. **Nguyên nhân trực tiếp** có thể là ARP flood từ host; **nguyên nhân gốc** là logic phát gói lỗi hoặc cấu hình của thiết bị sau khi đã xác minh. Không được kết luận STP hỏng chỉ vì bão broadcast xảy ra trong cùng VLAN.

## 6. Ứng phó an toàn và xác minh sau khắc phục

Khi storm đang làm mạng mất ổn định, ưu tiên **khoanh vùng đúng VLAN/port** và bảo vệ khả năng quản trị thiết bị. Một thao tác shut nhầm uplink, root port hoặc port-channel có thể mở rộng phạm vi mất dịch vụ. Trước thay đổi cần bảo toàn log, snapshot cấu hình, counters và sơ đồ hiện hành; đánh giá đường dự phòng cùng người chịu trách nhiệm mạng.

| Giai đoạn | Việc nên làm | Tiêu chí hoàn tất |
| --- | --- | --- |
| Thu thập ban đầu | Ghi timestamp, impacted VLAN/ports, MAC move, STP role/state, ingress/egress counters, CPU | Có baseline và chứng cứ kết nối giữa hiện tượng và vị trí |
| Khoanh vùng | Dùng topology, số đo theo port và log để tìm nguồn/chu trình; kiểm tra nguồn broadcast độc lập | Có ít nhất một phép đối chứng giúp loại trừ giả thuyết khác |
| Giảm tác động | Theo quy trình đã phê duyệt, cô lập chính xác đường L2 dư hoặc thiết bị phát bất thường | Không phá đường hoạt động hợp lệ; có kế hoạch hoàn nguyên |
| Kiểm tra hồi phục | Đo lại counter pps, drops, MAC stability, STP state/TC và thao tác của người dùng | Sự cố giảm/hết trong toàn bộ phạm vi bị ảnh hưởng |
| Chống tái diễn | Điều chỉnh thiết kế và kiểm soát: edge/PortFast kèm BPDU Guard ở cổng endpoint phù hợp; Root Guard/Loop Guard, UDLD, storm control, quản lý thay đổi, sơ đồ cáp | Có chủ sở hữu, chỉ số cảnh báo và phép thử xác minh chính sách |

**PortFast/edge** phù hợp khi port nối thiết bị cuối và không tạo đường transit; cấu hình sai trên đường nối switch có thể tạo rủi ro. **BPDU Guard** thường dùng để đưa edge port về trạng thái bảo vệ khi nhận BPDU, nhưng không phát hiện mọi vòng lặp từ thiết bị không gửi BPDU. **Loop Guard**, **Root Guard** và **UDLD** giải quyết các tình huống khác nhau; cần chọn theo topology và hỗ trợ của nền tảng. **Storm control** hạn chế loại flood theo chính sách và ngưỡng thiết bị, giúp giảm tác động nhưng **không sửa chu trình L2**; cài ngưỡng tùy tiện có thể chặn lưu lượng hợp lệ.

Không thực hành tạo vòng lặp trên mạng đang phục vụ người dùng. Nếu học lab, dùng mô phỏng hoặc switch/VLAN cách ly hoàn toàn, có người giám sát và kế hoạch dừng nhanh, tránh kết nối ngược vào mạng sản xuất.

## 7. Mẫu báo cáo ngắn gọn để phối hợp xử lý

~~~text
Mã sự cố / thời gian và múi giờ:
Triệu chứng, thời điểm bắt đầu, số lượng host ảnh hưởng:
Switch / VLAN / instance STP / port liên quan:
Sơ đồ topology dự kiến và topology thực tế:
Root Bridge ID, root port, port role/state:
Topology change count, thời điểm thay đổi gần nhất và port liên quan:
MAC move log (MAC, VLAN, hai port, timestamp):
Broadcast/multicast/unknown-unicast pps, interface drops, CPU:
Packet capture (vị trí, thời lượng, filter, kết quả):
Các giả thuyết và phép thử đối chứng:
Nguyên nhân trực tiếp đã xác minh, bằng chứng:
Nguyên nhân gốc hoặc điều kiện góp phần (nếu đã xác minh):
Thao tác giảm tác động / rollback / người chịu trách nhiệm:
Chỉ số trước–sau và kiểm tra dịch vụ DHCP/ARP/gateway/ứng dụng:
Phòng ngừa, cảnh báo, người theo dõi, thời hạn:
~~~

**Phân biệt mức chắc chắn:** “MAC move và broadcast pps tăng, nghi loop tại hai port” là **giả thuyết**; “Hai cổng access cùng VLAN nối qua switch nhỏ, không có port bị chặn và sau cô lập đường dư MAC move/flood chấm dứt” là chuỗi bằng chứng mạnh hơn. Cần xác nhận lại thiết kế và cấu hình trước khi gọi lỗ hổng quản lý đấu nối là nguyên nhân gốc.

## 8. Câu hỏi thực hành có hướng dẫn trả lời

**Bài 1 — Phân biệt TCN với vòng lặp.** Trong 30 phút, TC count của VLAN 20 tăng 60 lần, root bridge ID không đổi, uplink Gi1/0/49 up/down 60 lần, broadcast pps gần baseline, không có MAC flapping. Kết luận nào phù hợp?

*Gợi ý:* Dữ liệu ủng hộ uplink flap gây tái hội tụ STP; chưa có bằng chứng vòng lặp hay bão broadcast. Kiểm tra optics/SFP/cáp, interface errors và log thời gian. Không nên tắt STP để giảm TC count.

**Bài 2 — Tính broadcast pps.** Counter ingress broadcast của Gi1/0/12 tăng từ 880.000 lên 1.080.000 trong 8 giây; counter không reset. Tính tốc độ trung bình.

*Đáp án:* (1.080.000 − 880.000)/8 = **25.000 pps**. Chỉ số này có ích khi so với baseline cùng port/hướng và tải nền; không quy trực tiếp thành Mbps nếu không biết kích thước frame.

**Bài 3 — MAC flapping có chứng minh loop không?** Log cho thấy một MAC máy ảo di chuyển một lần từ switch A sang B đúng lúc hệ thống HA failover. Không có TC, storm hay duplicate frame. Có nên kết luận loop?

*Đáp án:* Chưa. MAC move một lần phù hợp failover/migration; kiểm tra log HA, topology và thời điểm. Loop thường cần tập hợp thêm bằng chứng như move liên tục giữa các port, flood bất thường và đường chuyển tiếp khép kín.

**Bài 4 — Hai đường dự phòng forwarding.** Hai switch có hai link song song. Trên VLAN 120, cả hai port thể hiện forwarding và liên tục học lẫn MAC; lưu lượng ARP flood tăng rất nhanh. Bạn sẽ kiểm tra gì trước thao tác thay đổi?

*Gợi ý:* Xác minh link là member LAG hợp lệ hay hai trunk độc lập; kiểm tra STP instance và root, role/state, allowed VLAN, BPDU, BPDU Filter, MLAG consistency và log MAC move. Xác nhận topology thực tế, ảnh hưởng của việc cô lập một link và phương án hoàn nguyên. Không tự shut cả hai đường hoặc tắt STP.

**Bài 5 — Broadcast storm từ một máy.** Một port access nhận 15.000 ARP broadcast pps từ một MAC, trong khi STP ổn định, MAC table không nhảy và những port khác chỉ tăng flood chiều egress. Phân biệt triệu chứng, nguyên nhân trực tiếp và nguyên nhân gốc.

*Gợi ý:* Triệu chứng là DHCP/ARP/gateway chậm và broadcast cao. Nguyên nhân trực tiếp được gợi ý là host ở port access phát ARP quá mức. Cần capture/counter tại port xác minh nguồn; sau đó kiểm tra firmware, cấu hình hoặc vòng lặp nội bộ của thiết bị để xác định nguyên nhân gốc. Không gán lỗi cho STP khi chưa có bằng chứng.

## Ghi nhớ

**Vòng lặp tầng hai** là topology chuyển tiếp có chu trình; **bão quảng bá** là sự gia tăng lưu lượng broadcast gây quá tải; **thay đổi spanning tree** là sự kiện hội tụ hoặc biến động topology có thể bình thường hoặc bất thường. Chúng có thể gây ra nhau nhưng không phải một khái niệm. Phân tích đáng tin cậy luôn có **VLAN/instance và port chính xác, thời gian, tốc độ counter, MAC move, root/port state, log và phép đối chứng**. Khi đã khoanh vùng, giảm tác động đúng chỗ và đo lại sau khắc phục; tránh sửa cấu hình mạng theo phỏng đoán.
