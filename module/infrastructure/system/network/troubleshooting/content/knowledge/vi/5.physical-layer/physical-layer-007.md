# Đánh giá bonding hoặc teaming khi một liên kết thành viên gặp sự cố

Một máy chủ có hai cổng mạng ghép thành một giao diện logic vẫn có thể mất kết nối khi một cáp hoặc một cổng switch gặp lỗi. Ngược lại, sự cố cũng có thể **không làm mất hoàn toàn mạng**: chỉ một nhóm kết nối bị timeout, lưu lượng giảm thông lượng, hoặc dịch vụ vẫn hoạt động nhưng độ trễ tăng mạnh. Kết quả phụ thuộc chế độ bonding/teaming, trạng thái của từng thành viên, chính sách switch và cách phân phối luồng.

Bài này thuộc chương **Liên kết vật lý** của module `NETWORK_TROUBLESHOOTING`. Ta sử dụng số liệu từ hệ điều hành, switch, bộ đếm NIC, gói tin và log để xác định **thành viên nào lỗi, lỗi được phát hiện ở lớp nào, nhóm liên kết đã xử lý ra sao và tác động đến ứng dụng**. Mục tiêu là có bằng chứng trước khi thay cáp, đổi cấu hình LACP hoặc khởi động lại mạng.

Sau khi hoàn thành, bạn có thể:

- Phân biệt hỏng liên kết vật lý, lỗi chuyển tiếp trong khi link vẫn up và trạng thái suy giảm năng lực của nhóm.
- Đọc trạng thái Linux bonding, Linux team và Windows NIC teaming/SET trên hệ thống có hỗ trợ.
- Diễn giải hoạt động của active-backup, static aggregation và IEEE 802.3ad/LACP khi mất một member.
- Đối chiếu trạng thái local với LACP partner, port-channel, counters, log và phép thử ở tầng TCP/HTTP.
- Thiết kế bài thử failover có kiểm soát, đo mất gói và thời gian khôi phục, rồi bàn giao kết luận theo bằng chứng.

> **Quy ước:** `bond0`, `enp1s0`, `enp2s0`, `team0`, các cổng switch và địa chỉ IP trong bài đều là ví dụ. Chỉ chạy lệnh trên hệ thống được phép quản trị; các thao tác đưa port xuống hoặc thay cấu hình chỉ thực hiện trong bài thử bảo trì đã được phê duyệt.

## 1. Bonding/teaming giải quyết việc gì và không giải quyết việc gì?

**Bonding** (thường gọi trên Linux) hoặc **NIC teaming** (thường gọi trên Windows) kết hợp nhiều NIC vật lý thành một giao diện logic để cung cấp dự phòng, phân phối lưu lượng hoặc cả hai tùy chế độ. Switch có thể nhận các đường vật lý là thành viên của một nhóm logic (*LAG*, *port-channel*) hoặc là những cổng độc lập tùy thiết kế.

Sơ đồ minh họa một máy chủ dùng hai NIC:

```text
                        SERVER                         SWITCH
                +--------------------+          +----------------------+
Ứng dụng ------> | bond0  10.20.0.15  |          |       LAG 20         | ---> mạng
                |   /            \   |          |     /        \       |
                | enp1s0      enp2s0 |---cáp 1--| Eth1/1    Eth1/2    |
                |                    |---cáp 2--|          (cùng nhóm) |
                +--------------------+          +----------------------+
```

Trong **active-backup**, chỉ một thành viên được dùng để chuyển dữ liệu chủ động tại một thời điểm; thành viên kia dự phòng. Switch thường không cần cấu hình LACP cho chế độ này. Trong **802.3ad/LACP**, nhiều thành viên có thể đồng thời truyền lưu lượng, với điều kiện cả hai phía đồng ý cùng một aggregator và các port đủ điều kiện.

Một nhóm có hai liên kết **không tự động** bảo vệ trước mọi lỗi:

- Hai cáp cùng đi qua một patch panel hoặc cùng một switch vẫn có thể có điểm lỗi chung.
- Lỗi VLAN, ACL, routing, DNS, TLS hoặc ứng dụng phía sau LAG không biến mất nhờ có hai NIC.
- Một cổng vẫn báo `UP` nhưng mất một chiều gói tin hoặc cấu hình sai có thể không bị bộ giám sát carrier phát hiện.
- Một thành viên hỏng có thể gây ảnh hưởng một phần, phụ thuộc hash của các luồng, hướng truyền và cách switch chọn cổng.
- Chính sách như `min_links` có thể chủ động đưa trạng thái logical carrier xuống khi số thành viên hoạt động thấp hơn ngưỡng.

**Luôn kiểm tra cách hệ thống thực sự ghép NIC trước khi dự đoán phản ứng khi một member hỏng.**

## 2. Bốn lớp trạng thái cần quan sát

| Lớp quan sát | Câu hỏi | Bằng chứng thực tế |
|---|---|---|
| **Liên kết vật lý (L1)** | NIC có nhận carrier? Tốc độ/duplex có thương lượng được? Có lỗi quang/cáp/CRC? | `ethtool`, `ip link`, counters NIC và switch, cảnh báo transceiver/LOS nếu thiết bị hỗ trợ |
| **Thành viên và nhóm (L2)** | Member được chọn hay bị loại khỏi bond/LAG? Actor và partner có synchronized, collecting, distributing? | `/proc/net/bonding/bond0`, trạng thái LACP ở hai đầu, log team/port-channel |
| **Kết nối IP/TCP (L3/L4)** | Luồng thật đi qua đường nào? Có SYN retransmission, kết nối reset hoặc route thay đổi? | `ip route get`, thử TCP đúng đích/cổng, `ss`, packet capture tại điểm phù hợp |
| **Dịch vụ (L7)** | Sau sự cố, DNS/TLS/HTTP và giao dịch nghiệp vụ còn đáp ứng với độ trễ dự kiến? | `curl`, request ID, tỷ lệ 5xx/timeout, giám sát ứng dụng và gateway |

Điểm khó là phân biệt hai tình huống:

1. **Link-down rõ ràng:** cáp rút, transceiver mất tín hiệu, switch port xuống. Kernel có thể thấy `NO-CARRIER`; bonding chuyển hoặc loại member tùy mode.
2. **Link-up nhưng không chuyển tiếp đúng:** một chiều bị drop, switch port sai VLAN/port-channel, lỗi hashing, ACL, lỗi upstream phía switch, hoặc đối tác LACP chưa đồng bộ. NIC có thể vẫn báo `LOWER_UP`; khi đó cần nhìn LACP, counters và lưu lượng thật.

Một lần `ping` thành công không chứng minh cả hai thành viên khỏe: gói thử có thể luôn đi trên một member còn hoạt động, còn những luồng khác bị hash vào đường lỗi.

## 3. Các chế độ bonding ảnh hưởng thế nào khi mất một thành viên?

Trên Linux, `/proc/net/bonding/<tên-bond>` thường cho biết `Bonding Mode`; tên thông dụng và hành vi quan trọng:

| Mode Linux | Cách chuyển tiếp phổ biến | Khi một member bị phát hiện hỏng | Lưu ý với switch |
|---|---|---|---|
| `mode=1` — **active-backup** | Một slave active, thành viên khác standby | Chuyển sang member đủ điều kiện còn lại; có thể mất một số gói trong thời gian phát hiện/chuyển đổi | Thông thường không cần LAG/LACP; phụ thuộc thiết kế MAC/VLAN |
| `mode=4` — **802.3ad (LACP)** | Các member đủ điều kiện cùng aggregator; phân phối theo hash/selection | Member lỗi rời nhóm; luồng có thể được ánh xạ lại sang member còn lại nếu aggregator vẫn đủ điều kiện | Hai đầu phải cấu hình LACP tương thích; kiểm tra actor/partner, speed và key |
| `mode=2` — **balance-xor** | Chọn cổng theo hash | Có thể chuyển luồng sang member khác khi phát hiện member lỗi | Thường cần nhóm tĩnh tương ứng trên switch; **không** dùng LACP nếu thiết kế là static |
| `mode=0` — **balance-rr** | Phân phối các gói liên tiếp qua nhiều member | Những member còn hoạt động vẫn truyền; có thể xuất hiện đảo thứ tự gói | Cần thiết kế switching tương thích, không tự coi tương đương LACP |
| `mode=3` — **broadcast** | Gửi bản sao mỗi frame lên các member | Có thể còn đường truyền qua member khác | Cần hiểu cơ chế xử lý bản sao và thiết kế đặc thù |
| `mode=5` — **balance-tlb** | Cân tải truyền ra, nhận chủ yếu qua một member | Bộ điều khiển có thể phân bố lại traffic truyền và đổi member nhận | Không cần switch LAG theo mô hình thông thường; chịu ràng buộc của driver/tính năng |
| `mode=6` — **balance-alb** | TLB cộng phân bố nhận cho IPv4 bằng cơ chế liên quan ARP | Có thể điều chỉnh member dùng để truyền/nhận | Cần lưu ý ARP, neighbor cache và các hạn chế theo giao thức |

Hai triển khai khác nhau có thể đều được gọi “teaming”, nhưng chế độ, thuật toán phân phối và cách khắc phục rất khác nhau. Các tùy chọn Linux như `miimon`, `arp_interval`, `updelay`, `downdelay`, `primary_reselect` hoặc `min_links` thay đổi cách giám sát hoặc quyết định trạng thái; phải ghi **giá trị đang vận hành**, không suy từ mode.

### 3.1. Active-backup: ưu tiên khả năng chuyển đổi

Ví dụ `enp1s0` active, `enp2s0` standby. Nếu `enp1s0` mất carrier và bộ giám sát phát hiện, bond có thể chọn `enp2s0` làm active. Độ gián đoạn phụ thuộc khoảng giám sát, độ trễ chọn cổng, cập nhật neighbor/MAC trên switch, route/ARP và yêu cầu ứng dụng.

**Không mặc định** rằng cổng primary luôn được chọn lại khi hồi phục: chính sách `primary` và `primary_reselect` có thể giữ cổng đang hoạt động để tránh dao động.

### 3.2. 802.3ad/LACP: ưu tiên nhóm link hoạt động đúng

LACP trao đổi thông tin về khả năng ghép cổng giữa hai phía. Một member **có carrier** nhưng không được selected/synchronized hoặc không ở trạng thái forwarding phù hợp vẫn có thể **không mang traffic**. Các nhãn thường gặp gồm actor/partner, aggregator ID, partner key, `collecting` và `distributing`; diễn giải phải dựa trên thiết bị/kernel cụ thể.

Với hai port 10 Gb/s được ghép:

- Khi cả hai hoạt động, lưu lượng tổng của **nhiều flow** có thể tận dụng hai port nếu thuật toán hash phân bố phù hợp.
- **Một TCP flow** theo hash LAG thông thường vẫn được ánh xạ vào một member; không kỳ vọng một flow đạt 20 Gb/s.
- Khi một member rời nhóm nhưng còn một member đủ điều kiện, năng lực tổng thường giảm từ mức có thể tận dụng hai đường xuống một đường. Lưu lượng cao có thể gây queue, drop và tăng latency.
- Nếu `min_links=2`, việc mất một member có thể khiến bond đánh dấu logical link down **theo chính sách dự kiến**, dù một cổng vật lý vẫn còn up.

Khả năng forward còn tùy switch/LAG và cấu hình redundancy. Không lấy tổng “2 × tốc độ NIC” làm bằng chứng thông lượng ứng dụng khi chưa đo theo nhiều luồng, cả hai hướng và xét overhead.

### 3.3. Static LAG hoặc teaming không dùng LACP

Một số cấu hình sử dụng nhóm tĩnh hoặc các thuật toán độc lập không đòi hỏi switch thương lượng LACP. Nếu switch cấu hình LACP nhưng host chạy mode không tương thích, member có thể bị suspended/individual hoặc lưu lượng bị phân bố sai. **Không bật LACP trên một phía chỉ vì thấy có hai dây cắm vào switch**; cần xác nhận thiết kế hai đầu.

## 4. Quy trình chẩn đoán: từ triệu chứng tới member lỗi

Quy trình sau ưu tiên thao tác đọc và có thể lặp lại.

### Bước 1 — Mô tả sự cố, phạm vi và mốc bình thường

Ghi cụ thể:

- Thời điểm bắt đầu, thay đổi gần nhất (cáp, SFP, switch firmware, driver, NIC, bonding mode, MLAG).
- Ảnh hưởng: mất mạng toàn bộ, timeout 30% request, throughput giảm, một subnet/VLAN lỗi hay tất cả.
- Khách hàng/ứng dụng nào bị lỗi; nguồn và đích IP, protocol/port, IPv4/IPv6, số lần thử.
- Trạng thái bình thường: cả hai member up? bond active trên cổng nào? LAG có bao nhiêu member distributing?

Ví dụ: “Sau 09:05 ICT, 18/60 request HTTPS từ một nhóm client tới dịch vụ nội bộ timeout; `bond0` vẫn `UP` nhưng counters trên `enp2s0` tăng lỗi RX. Hai thành viên vốn đều forwarding ở LACP”. Đây mới là triệu chứng cộng dấu vết ban đầu, **chưa** chứng minh cổng 2 là nguyên nhân.

### Bước 2 — Xác nhận kiến trúc liên kết và ranh giới sở hữu

Phác họa server NIC ↔ cáp/SFP ↔ switch port ↔ port-channel ↔ mạng upstream. Kiểm tra:

- Hai cổng có nối cùng switch, stack/MLAG hay hai switch độc lập không?
- Host dùng active-backup, LACP, static LAG, teamd, Windows LBFO hay Switch Embedded Teaming (SET)?
- Cả hai member có cùng VLAN/MTU, speed/duplex và uplink/path đúng thiết kế không?
- Có lưu lượng qua thiết bị trung gian (firewall, proxy, gateway) tạo triệu chứng giống lỗi mạng vật lý không?

Một member ở switch A và member kia ở switch B **chỉ** tham gia một LAG nếu kiến trúc switch hỗ trợ đa chassis aggregation phù hợp. Với hai switch độc lập, ép cùng một LACP group có thể dẫn đến hành vi sai.

### Bước 3 — Đọc trạng thái logical bond và từng member

Ghi cùng timestamp cả **bond master** và **slave**; đối chiếu với baseline và switch. Trong mode active-backup, nhìn active slave. Với LACP, nhìn aggregator, actor/partner và member state. Đừng dừng ở “bond0 UP”.

### Bước 4 — Đối chiếu đầu switch và bộ đếm vật lý

Đọc:

- Admin state / operational link state, tốc độ, duplex, transceiver status và tín hiệu quang nếu có.
- Port membership trong LAG, LACP actor/partner, collecting/distributing; log member flap.
- CRC/FCS, symbol/alignment, input/output errors, drops, pause frames, link flap counters.
- VLAN trunk/access, MTU, port-channel/MLAG state và security policy nếu link vẫn up nhưng mất lưu lượng.

**Cần so sánh delta counters** trong một khoảng đo có lưu lượng, không kết luận từ giá trị lỗi tích lũy tồn tại từ tháng trước.

### Bước 5 — Thử lưu lượng thật, khoanh vùng một/nhóm flow

Gửi phép thử theo đúng nguồn/đích bị lỗi: DNS nếu cần, TCP connect đúng port, TLS/HTTP hoặc nghiệp vụ. Với LACP, một flow có thể chỉ đi một member, nên cần quan sát **nhiều flow hợp lệ** và kết quả trên từng link (counters/capture). Không phát tải lớn trên production chỉ để “ép” hash.

### Bước 6 — Đối chiếu sự kiện và kết luận

Một kết luận tốt có chuỗi: **member X có lỗi vật lý hoặc LACP → bond/switch quan sát trạng thái Y → luồng Z bị ảnh hưởng trong khoảng T → sau xử lý trạng thái và tỷ lệ lỗi trở về baseline**. Nếu thiếu khâu nào, ghi rõ câu hỏi còn mở.

## 5. Linux: quan sát bonding và trạng thái member

### 5.1. Xem bond master, các member và đường đi IP

Trên Linux có hỗ trợ bonding:

```bash
# Thông tin bond do kernel cung cấp (nếu có bond0)
cat /proc/net/bonding/bond0

# Xem trạng thái/chi tiết các giao diện
ip -d link show bond0
ip -d link show enp1s0
ip -d link show enp2s0

# Liệt kê quan hệ master/slave bằng địa chỉ và trạng thái
ip -br link
ip -s link show dev bond0
ip -s link show dev enp1s0
ip -s link show dev enp2s0

# Xem kernel chọn đường tới đích ra sao
ip route get 198.51.100.25
```

Ví dụ rút gọn **giả định** từ `/proc/net/bonding/bond0` ở active-backup:

```text
Ethernet Channel Bonding Driver: vX.Y.Z
Bonding Mode: fault-tolerance (active-backup)
Primary Slave: enp1s0
Currently Active Slave: enp2s0
MII Status: up
MII Polling Interval (ms): 100
Up Delay (ms): 0
Down Delay (ms): 200

Slave Interface: enp1s0
MII Status: down
Speed: Unknown
Duplex: Unknown
Link Failure Count: 3

Slave Interface: enp2s0
MII Status: up
Speed: 10000 Mbps
Duplex: full
Link Failure Count: 0
```

**Diễn giải:** tại thời điểm chụp, bond vẫn báo có carrier và đang dùng `enp2s0`; `enp1s0` được nhận diện down. `Link Failure Count: 3` là bộ đếm lịch sử, **không** có nghĩa vừa mất link ba lần trong lần sự cố này; cần mốc trước/sau và log thời gian.

Một số hệ thống dùng NetworkManager, systemd-networkd hoặc công cụ khác để khai báo bonding. File `/proc/net/bonding/bond0` phản ánh trạng thái kernel đang chạy; cấu hình quản lý có thể khác nếu chưa được áp dụng. Không thay đổi file/sysfs hoặc NetworkManager profile chỉ để kiểm tra.

### 5.2. Đọc 802.3ad/LACP từ phía Linux

Ví dụ rút gọn **giả định** khi dùng mode 4:

```text
Bonding Mode: IEEE 802.3ad Dynamic link aggregation
MII Status: up
MII Polling Interval (ms): 100
802.3ad info
LACP rate: fast
Min links: 1
Aggregator selection policy (ad_select): stable
Active Aggregator Info:
    Aggregator ID: 1
    Number of ports: 1
    Actor Key: 17
    Partner Key: 17
    Partner Mac Address: aa:bb:cc:dd:ee:ff

Slave Interface: enp1s0
MII Status: up
Aggregator ID: 1

Slave Interface: enp2s0
MII Status: down
Aggregator ID: 2
```

Bản thực tế có thể hiển thị thêm `Actor Churn State`, `Partner Churn State`, `Actor/Partner State` và địa chỉ khác nhau tùy kernel/driver. Không chỉ đọc `MII Status: up` ở bond rồi kết luận đủ hai member đang forwarding. Phải kiểm tra **active aggregator, số port, từng member, partner trên switch và trạng thái collecting/distributing**.

Một nhóm có `Number of ports: 1` sau khi thành viên hỏng có thể hoàn toàn đúng thiết kế khi `Min links: 1`, nhưng năng lực bị suy giảm. Nếu `Min links: 2`, có thể logical carrier down khi chỉ còn một member. Ghi chính sách này khi giải thích mất mạng toàn phần sau một sự cố single member.

### 5.3. Xác minh NIC/carrier và bộ đếm từ driver

```bash
# Đọc link negotiation: speed, duplex, auto-negotiation, link detected
sudo ethtool enp1s0
sudo ethtool enp2s0

# Bộ đếm do driver/NIC cung cấp (tên counter tùy NIC)
sudo ethtool -S enp1s0
sudo ethtool -S enp2s0

# Thống kê giao diện từ kernel
ip -s link show dev enp1s0
ip -s link show dev enp2s0
```

Các mục cần chú ý tùy driver: `rx_crc_errors`, `rx_errors`, `tx_errors`, `rx_dropped`, `tx_timeout`, `carrier_changes`, `link_down_events`, lỗi PHY/FEC, lỗi optics nếu hỗ trợ. Tên và ngữ nghĩa counter không được chuẩn hóa hoàn toàn giữa mọi NIC; một số counter chỉ phản ánh drop do hàng đợi, bộ lọc hoặc áp lực tài nguyên chứ không phải hỏng cáp.

Giả sử counter `rx_crc_errors` của `enp2s0` tăng từ 200 lên 960 trong 60 giây có lưu lượng, còn `enp1s0` giữ nguyên. Đây là **bằng chứng lỗi frame ở đường nhận của enp2s0 tại lớp liên kết**, làm tăng ưu tiên kiểm tra cáp, module quang, connector, switch port, speed/FEC và nhiễu, nhưng chưa chỉ đích danh đầu nào gây ra lỗi. Đối chiếu counter phía switch và, nếu có, DOM optics.

### 5.4. Nhật ký thay đổi link và bonding

```bash
# Nhật ký kernel; lọc các sự kiện liên quan thay vì đọc toàn bộ không giới hạn
journalctl -k --since '2026-12-08 09:00:00' \
  --until '2026-12-08 09:30:00' --no-pager

# Trên máy phù hợp, xem log NetworkManager nếu cần đối chiếu
journalctl -u NetworkManager --since '2026-12-08 09:00:00' \
  --until '2026-12-08 09:30:00' --no-pager
```

Khoảng thời gian và tên dịch vụ chỉ là ví dụ. Trên bản Linux không dùng NetworkManager hoặc journal, nguồn log tương đương có thể khác. Đối chiếu giờ của host và switch trước khi sắp thứ tự các sự kiện; log mất carrier, LACP timeout và ứng dụng timeout có thể cách nhau vài giây.

### 5.5. Đọc cấu hình hiện hành, không tự thay đổi

Trên một số bản Linux, thông số bonding được đọc tại:

```bash
cat /sys/class/net/bond0/bonding/mode
cat /sys/class/net/bond0/bonding/slaves
cat /sys/class/net/bond0/bonding/miimon
cat /sys/class/net/bond0/bonding/arp_interval
cat /sys/class/net/bond0/bonding/min_links
cat /sys/class/net/bond0/bonding/active_slave
```

Đường dẫn và tham số có thể khác hoặc không tồn tại tùy mode, phiên bản kernel, module bonding. `miimon` thường là khoảng kiểm tra carrier (ms); `arp_interval` có thể phục vụ ARP-based monitoring trong những cấu hình/mode được hỗ trợ. ARP monitor và MII monitoring có cơ chế, giới hạn khác nhau; **không bật đồng thời hoặc đổi tùy tiện** khi chưa xác nhận mode và yêu cầu driver. `miimon` chỉ quan sát tín hiệu carrier, nên có thể bỏ sót trường hợp carrier up nhưng chuyển tiếp bên ngoài hỏng.

### 5.6. Linux teamd khác Linux bonding

Một số hệ thống dùng Linux `team` với daemon `teamd`, không có `/proc/net/bonding/team0`:

```bash
# Nếu teamdctl tồn tại và team0 là team được quản lý
teamdctl team0 state dump
ip -d link show team0
ip -s link show dev team0
```

State của team có thể cho biết runner (*activebackup*, *lacp*), ports, link watchers và trạng thái liên quan. Không áp dụng mặc định các trường `Bonding Mode`/`MII Status` từ Linux bonding cho teamd. Trên hệ thống dùng NetworkManager hoặc driver mới, phải xác minh cơ chế team thực sự và nguồn dữ liệu tương ứng.

## 6. Windows: LBFO, SET và công cụ quan sát

Trên Windows, cách teaming phụ thuộc **phiên bản hệ điều hành và loại team**. LBFO (Load Balancing/Failover) dùng các cmdlet `Get-NetLbfo...` trên những phiên bản Windows Server hỗ trợ; **Switch Embedded Teaming (SET)** gắn với Hyper-V virtual switch và không được quản lý như một LBFO team. Một số bản Windows client hoặc cấu hình không cung cấp cmdlet này.

### 6.1. Xem physical NIC, speed và counters

Trong PowerShell với quyền phù hợp:

```powershell
# Trạng thái các adapter
Get-NetAdapter |
  Select-Object Name,InterfaceDescription,Status,LinkSpeed,MacAddress

# Thống kê RX/TX/error được adapter và driver cung cấp
Get-NetAdapterStatistics -Name "Ethernet 1"
Get-NetAdapterStatistics -Name "Ethernet 2"

# Nếu cần đối chiếu route IP từ chính host
Get-NetRoute -AddressFamily IPv4
```

Ví dụ: `Ethernet 1` là `Disconnected`, `Ethernet 2` vẫn `Up`; điều này cho thấy trạng thái vật lý/driver trên host, **chưa** nói team đã chuyển đổi đúng hoặc ứng dụng còn hoạt động. Counters từ Windows và NIC driver có tên khác Linux; chụp hai thời điểm và xem chênh lệch.

### 6.2. Nếu hệ thống dùng LBFO

```powershell
# Chỉ chạy trên hệ thống có LBFO cmdlet
Get-NetLbfoTeam
Get-NetLbfoTeamMember

# Xem chi tiết team được đặt tên phù hợp
Get-NetLbfoTeam -Name "ProdTeam" | Format-List *
Get-NetLbfoTeamMember -Team "ProdTeam" | Format-List *
```

Những trường cần xác minh tùy phiên bản: mode teaming (switch-independent, LACP, static), load-balancing algorithm, member status, trạng thái active/standby và trạng thái team. Cùng tên “teaming” không có nghĩa switch phải bật LACP: mode switch-independent thông thường không dùng port-channel; mode LACP cần cấu hình khớp ở switch.

Nếu cmdlet báo không tồn tại, không suy ra “không có teaming” ngay: có thể là SET, driver vendor, phiên bản Windows khác hoặc module không cài.

### 6.3. Nếu hệ thống dùng Hyper-V SET

```powershell
# Liệt kê virtual switch và cấu hình teaming khi cmdlet Hyper-V khả dụng
Get-VMSwitch
Get-VMSwitchTeam
```

SET quản lý các NIC thành viên qua Hyper-V virtual switch và có hạn chế/chế độ riêng. Trong cấu hình SET thông dụng, traffic được phân phối theo cơ chế switch-independent; không áp dụng trực tiếp giả định LACP/static của LBFO. Đối chiếu tên virtual switch với adapter vật lý, trạng thái host/vNIC và phép thử từ đúng VM/host bị lỗi. Cú pháp và trường chi tiết tùy phiên bản Hyper-V; dùng `Get-Command Get-VMSwitchTeam` hoặc trợ giúp tích hợp để xác nhận.

### 6.4. Khi phần cứng dùng team do vendor quản lý

Có hệ thống sử dụng phần mềm NIC vendor, firmware hoặc driver riêng. Dù giao diện quản trị khác nhau, báo cáo vẫn cần các trường nhất quán: mode, member mapping, carrier/duplex, member state, event timestamp, switch port và kết quả traffic. Tránh chỉnh team bằng công cụ khác với trình quản lý chính thức khi chưa hiểu tương tác.

## 7. Switch: vì sao phải đối chiếu cả hai phía?

Linux bonding có thể báo một member `up` trong khi switch đưa port ra khỏi LAG do partner mismatch. Ngược lại, switch có thể báo port `connected` nhưng host NIC thấy mất carrier trong khoảng ngắn. Vì vậy cần ghi **cặp thông tin server port ↔ switch port** bằng LLDP, sơ đồ cáp đã xác minh hoặc hồ sơ đấu nối.

Bảng thu bằng chứng:

| Hạng mục trên switch | Điều cần ghi | Ý nghĩa |
|---|---|---|
| Port state | admin up/down; oper up/down; thời điểm flap | Phân biệt shutdown có chủ đích với mất carrier |
| Physical | speed/duplex, FEC, optics DOM nếu có, cable diagnostics | Kiểm tra độ tương thích và tín hiệu vật lý |
| Interface counters | CRC/FCS, input/output error, drop, discard, pause, link-flap | Nhìn delta và hướng lỗi cùng NIC phía host |
| LAG/port-channel | ID nhóm, member selected/suspended/individual, số member đang forwarding | Kiểm chứng lỗi chuyển tiếp ngay cả khi link vật lý up |
| LACP | system ID, port key, actor/partner state, sync, collecting, distributing, timeout | Kiểm chứng hai phía đồng ý cấu hình/aggregator |
| VLAN/MTU | trunk allowed VLAN, access VLAN, native VLAN, MTU, policy | Tìm member không tương đương gây mất traffic theo flow/VLAN |
| Topology | switch độc lập, stack, MLAG peer/uplink và event | Xác định lỗi chung hoặc state lệch giữa hai chassis |

Cú pháp lệnh switch phụ thuộc hãng và firmware. Ví dụ thiết bị Cisco có thể hỗ trợ `show etherchannel summary`, `show lacp neighbor`, `show interfaces counters errors`; trên Juniper thường có `show lacp interfaces` và `show interfaces extensive`. **Dùng lệnh đọc tương đương đã xác minh trên thiết bị đang vận hành**, không giả định mọi dòng máy có cùng cú pháp.

### 7.1. Hai đầu không đồng thuận LACP

Nếu host báo actor/partner key không khớp, switch báo member `individual` hoặc `suspended`, cần so sánh:

- Hai đầu cùng dùng LACP hay một bên static?
- Cùng aggregator/port-channel đúng không? Các member có cùng chính sách VLAN, MTU và speed phù hợp?
- System ID/partner ID có trỏ tới đúng switch hoặc đúng cụm MLAG không?
- Có member đang `collecting` nhưng chưa `distributing`, hoặc churning theo chu kỳ?
- Log LACP có timeout liên tục hay port bị chuyển aggregator không?

Một cổng vật lý up **không đồng nghĩa là cổng đó hợp lệ để phân phối flow** qua LAG. Nếu chỉ một flow bị lỗi, thu thêm thông tin hash trên switch và IP/port của flow bị lỗi; không đổi hash toàn nhóm chỉ để thử.

### 7.2. Lỗi chỉ một chiều hoặc lỗi theo VLAN

Khi chỉ một số VLAN/IP nguồn gặp lỗi, cần tìm cấu hình bất nhất giữa các member: allowed VLAN khác nhau, MTU không đồng nhất, ACL áp theo interface, hoặc lỗi forwarding trong một hướng. LACP không nhất thiết phát hiện tất cả các lỗi này nếu LACPDU còn đi qua được.

Nếu packet capture trên host chỉ thấy traffic gửi đi mà không có phản hồi, **chưa biết lỗi ở đâu**: phải xem counter/capture switch ingress, egress và chiều về. Với hash LAG, switch có thể chọn member khác nhau theo chiều gửi/nhận.

## 8. Quan sát traffic và tác động đến TCP/HTTP

### 8.1. Dùng phép thử phù hợp với kết quả cần chứng minh

Từ đúng máy bị ảnh hưởng:

```bash
# Xác minh route theo đích
ip route get 198.51.100.25

# TCP connect tới cổng dịch vụ (không kiểm tra TLS/HTTP)
nc -vz -w 3 198.51.100.25 443

# HTTP/TLS có timeout giới hạn và mốc thời gian tích lũy
curl -sS -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'ip=%{remote_ip} http=%{http_code} tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.net/health

# Socket TCP theo đích hiện hành
ss -nto '( dport = :443 )'
```

`time_connect`, `time_appconnect`, `time_starttransfer` là **mốc tích lũy tính từ đầu request**, không phải thời lượng riêng từng pha. `http=000` nghĩa là không nhận HTTP status hợp lệ, cần đọc stderr của `curl`. DNS có thể chọn IP khác nhau giữa các lượt, vì vậy phải ghi IP thực sự đã kết nối.

Một TCP connection `ESTAB` chưa chứng minh TLS/HTTP khỏe; một HTTP 200 ở `/health` cũng chưa đại diện mọi nghiệp vụ. Cần quan sát tỷ lệ lỗi, latency và request ID trong khoảng thời gian đủ dài để bắt gặp sự cố gián đoạn.

### 8.2. Packet capture đặt ở đâu?

Khi được phép bắt gói, có thể thu một mẫu nhỏ:

```bash
# Trên bond logic: nhìn luồng TCP/ICMP theo điểm quan sát ở host
sudo tcpdump -ni bond0 -tttt -c 50 'host 198.51.100.25'

# Trên từng physical slave: kiểm tra luồng nào đi qua member nào
sudo tcpdump -ni enp1s0 -tttt -c 50 'host 198.51.100.25'
sudo tcpdump -ni enp2s0 -tttt -c 50 'host 198.51.100.25'
```

Phải chạy capture trong **cùng khoảng thời gian có traffic tương ứng** và kiểm tra bộ lọc có phù hợp với IP thật, NAT, VLAN tag và mode không. Trên bond logical, gói có thể hiện trước/sau bước phân phối, nên capture bond không đủ chứng minh gói đã đi ra cáp nào. Offload của NIC (GRO/LRO/TSO) có thể làm kích thước gói hoặc cách hiển thị khác với wire; không suy lỗi MTU chỉ từ một bản capture.

Với LACP, luồng đầu ra và đầu vào có thể được hash bởi **hai đầu độc lập**. Một flow chỉ thấy trên `enp1s0` không có nghĩa `enp2s0` chết; để đánh giá cả nhóm, cần so kết quả các luồng hợp lệ, delta byte/packet counters của từng member và trạng thái switch. Việc thử nhiều TCP connections có thể vẫn cùng bucket hash nếu các trường dùng để hash không đổi.

### 8.3. Thông lượng suy giảm không đồng nghĩa link down

Giả sử hai member 10 Gb/s đang phân phối tốt cho nhiều flow. Khi còn một member 10 Gb/s, tổng lưu lượng tăng tải có thể làm interface queue và drop. Triệu chứng ứng dụng có thể là p95 HTTP tăng, TCP retransmission, 502/504 từ gateway. Đó là **tác động gián tiếp do thiếu capacity**; mã HTTP không thể chỉ ra link nào hỏng.

Nếu dùng `iperf3` trong môi trường test đã được phê duyệt:

```bash
# Ví dụ thử ngắn, một luồng, chỉ khi endpoint thử tải được phép
iperf3 -c 198.51.100.25 -t 5 -P 1
```

Một luồng `-P 1` không đo được tổng năng lực LAG. Muốn kiểm tra phân phối nhiều flow phải thiết kế phép thử phù hợp cả hai phía và giới hạn tải; không tự tạo hàng chục luồng lưu lượng trên production. Thay đổi tốc độ hoặc kết quả của một flow cũng chịu ảnh hưởng CPU, congestion control, receiver, disk và đường upstream, nên cần đối chiếu counters từng member.

## 9. Ma trận giả thuyết khi một liên kết thành viên gặp sự cố

| Dấu hiệu | Giả thuyết ưu tiên | Phép thử phân biệt | Điều chưa đủ căn cứ |
|---|---|---|---|
| Member A `NO-CARRIER`, active-backup chuyển B; client vẫn hoạt động | A mất link vật lý, B đã nhận vai trò active | So log host/switch, `Currently Active Slave`, thử TCP/HTTPS sau chuyển | A hỏng do cáp hay SFP khi chưa so optics/counters |
| Bond `UP`, LACP active aggregator từ 2 port còn 1 | Một member bị loại khỏi LAG; nhóm đang suy giảm | Xem member, partner state hai phía, `min_links`, delta traffic | Tất cả flow sẽ giảm thông lượng như nhau |
| Hai member carrier up; switch báo một port `suspended` | LACP/static mismatch hoặc port không đủ điều kiện | Kiểm tra system ID/key, mode, speed, VLAN, switch log | Chính xác cấu hình nào sai nếu chưa đối chiếu |
| Một số flow timeout, một số vẫn tốt; lỗi gắn với một switch member | Hash ánh xạ flow vào đường đang blackhole | Map flow hash, counters/capture host/switch cùng lúc | DNS/TLS chắc chắn là nguyên nhân |
| RX CRC tăng nhanh trên member B | Lỗi lớp liên kết trên phía nhận của B | Delta NIC/switch, cáp/optic/FEC, port change log | Chắc chắn do cáp B mà không kiểm tra hai đầu |
| Một member down, bond logical down với `min_links=2` | Logical carrier down theo ngưỡng tối thiểu | Đọc config và active aggregator port count | Bonding driver tự hỏng |
| Carrier up, LACP vẫn sync, chỉ VLAN 120 lỗi | Bất nhất forwarding VLAN/MTU/policy hoặc lỗi upstream | So VLAN/MTU/ACL hai member, traffic tagged theo đúng flow | LACP healthy chứng minh mọi VLAN chuyển đúng |
| Mất kết nối 1–2 giây khi active-backup đổi member | Thời gian phát hiện/chuyển đổi/MAC learning | Time-correlate link event, ARP/CAM log, client retransmission | Kết nối mất đủ lâu để quy lỗi ứng dụng |

Cách dùng bảng: không chọn một dòng rồi đi thẳng tới “thay cáp”. Mỗi giả thuyết cần **dự đoán có thể kiểm chứng** và một đối chứng; ví dụ member A báo down ở cả host và switch, trong khi B vẫn carrier up, LACP forward, và lưu lượng sau failover thành công.

## 10. Tình huống thực hành A: active-backup đổi cổng nhưng mạng vẫn gián đoạn

### 10.1. Bối cảnh giả định

Server chạy Linux có `bond0` ở `active-backup`:

- `enp1s0`: primary, kết nối đến switch A.
- `enp2s0`: backup, kết nối đến switch B.
- Bond có địa chỉ `10.20.0.15/24`, route qua `10.20.0.1`.
- Lúc 09:12, client báo HTTP timeout khoảng 3 giây, sau đó lại hoạt động.

Thông tin ban đầu:

```text
09:12:01 kernel: enp1s0 Link is Down
09:12:01 bonding: bond0: link status definitely down for enp1s0
09:12:02 bonding: bond0: making interface enp2s0 the new active one
09:12:03 gateway: first successful request to 10.20.0.15
```

Log là minh họa, nội dung thực tế tùy driver/bản Linux và timestamp.

### 10.2. Kiểm tra có hệ thống

1. Đọc `/proc/net/bonding/bond0`: xác nhận `Bonding Mode: active-backup`, `Currently Active Slave: enp2s0`, `MII Status: up` và trạng thái từng member.
2. So log link flap ở host với switch A: cổng nối `enp1s0` có mất carrier thật không? Lỗi CRC/optic có tăng trước đó không?
3. Kiểm tra B thật sự nhận/gửi được traffic qua VLAN tương ứng, không chỉ carrier up. So MAC learning/neighbor table của gateway/switch khi đổi active.
4. Dùng request ID hoặc các phép thử TCP/HTTPS có timestamp từ client trước, trong và sau sự kiện để đo thời gian gián đoạn.
5. Giữ trạng thái đã phục hồi; nếu sự cố không tái hiện và không cần test bảo trì, không chủ động rút cáp chỉ để chứng minh.

**Kết luận phù hợp nếu các dấu vết khớp:** A bị mất carrier, driver chuyển bond sang B, và lưu lượng tới host phục hồi sau thời gian hội tụ/chuyển đổi. Tuy nhiên, nếu 3 giây gián đoạn dài hơn baseline, cần phân tích thời gian phát hiện link, MAC/ARP learning, STP/port policy và độ trễ ở ứng dụng. Không kết luận việc cáp hỏng hay switch A hỏng khi chưa có kiểm chứng vật lý ở hai đầu.

### 10.3. Mở rộng: nếu B vẫn up nhưng không dùng được?

Khi `enp2s0` có carrier nhưng cổng switch B sai VLAN hoặc bị ACL chặn, bond có thể chuyển active thành công về mặt trạng thái mà lưu lượng **không chạy**. Đó là **link-up blackhole**; kiểm tra VLAN, gateway reachability, capture trên B và switch ingress/egress. MII monitoring có thể không phát hiện vì carrier vẫn up.

## 11. Tình huống thực hành B: LACP chỉ mất một member, một phần request timeout

### 11.1. Bối cảnh giả định

Hai cổng 10 Gb/s `enp1s0` và `enp2s0` nằm trong `bond0` mode 4, `min_links=1`, ghép với port-channel 20 trên switch. Sau thay module quang một phía, một số yêu cầu từ client timeout nhưng các yêu cầu khác vẫn thành công.

Bằng chứng giả định tại 09:20–09:25 ICT:

| Điểm đo | Dữ liệu | Cách hiểu |
|---|---|---|
| Host NIC | Cả `enp1s0` và `enp2s0` báo carrier up | Chỉ xác nhận link điện/quang tới thiết bị đầu gần |
| Bond | Active aggregator có 1 port; `enp2s0` không ở aggregator đang active | Nhóm đang thiếu một member đủ điều kiện |
| Switch | Port Eth1/2 `suspended` vì LACP partner/key không phù hợp | Có bằng chứng sai trạng thái LACP ở cổng này |
| Counters | Eth1/1 tăng byte/packet; Eth1/2 không tăng dữ liệu ứng dụng dù link up | Phù hợp với một member không được forwarding |
| Client | Một số flow tới dịch vụ lỗi ngay sau thay đổi optics, một số thành công | Cần xác định liệu lỗi do năng lực giảm, hash/route hay thành phần khác |

**Lưu ý quan trọng:** Nếu một member bị loại khỏi aggregator một cách đúng đắn và member còn lại healthy, LACP thường chuyển các flow sang member còn lại; **không được tự kết luận** 30% flow chắc chắn tiếp tục bị hash vào member suspended. Cần đo xem lỗi client bắt nguồn từ overload trên member còn lại, sự cố forwarding ngoài LAG, lỗi tạm thời trong hội tụ hay nguyên nhân độc lập.

### 11.2. Phép thử phân biệt

- Đối chiếu cấu hình LACP actor/partner và system/key ở **hai phía**; xác minh optics/cổng Eth1/2 thực sự nối đúng host NIC.
- So port-channel membership và counters trước/sau sự kiện; kiểm tra log thay đổi cấu hình, VLAN, MTU, speed/FEC.
- Thử những flow lỗi từ cùng nguồn, ghi đích IP/cổng và HTTP request ID; đồng thời quan sát delta counters per-member trên host/switch.
- Kiểm tra queue, drop và thông lượng của member còn lại để phân biệt *thiếu capacity* với *sai forwarding*.
- Nếu tìm thấy cấu hình bất nhất, ghi thay đổi chính xác, tác động kỳ vọng và đo lại trên cả hai port sau khi được phê duyệt xử lý.

**Kết luận có thể chốt:** LACP không đưa Eth1/2 vào forwarding vì trạng thái partner/key không phù hợp, làm nhóm chỉ còn một member. Việc timeout ở ứng dụng có liên quan trực tiếp hay không còn cần chứng cứ về overload, routing, gói rơi hoặc thời điểm hội tụ. Không gộp “nhóm suy giảm” với “đã xác nhận nguyên nhân mọi HTTP timeout”.

## 12. Thiết kế bài thử chuyển đổi dự phòng có kiểm soát

Một bài thử failover tốt cần kiểm tra **hành vi dịch vụ khi mất một member**, không chỉ quan sát dòng trạng thái “bond up”.

### 12.1. Điều kiện và baseline

Trước bài thử, thống nhất với người sở hữu dịch vụ và thiết bị mạng:

- Chế độ/team mode, danh tính hai member, switch ports và nhóm LAG tương ứng.
- Khoảng thời gian được phép, giới hạn tác động, phương án khôi phục nếu hệ thống không hồi phục.
- Kết quả baseline: link/LACP status, counters, throughput, độ trễ, lỗi TCP, HTTP success rate.
- Công cụ đo có timeout rõ ràng, lưu timestamp và request ID; nguồn thử giống với client thật.
- Ngưỡng chấp nhận: ví dụ “gián đoạn không quá N giây”, “tỷ lệ lỗi sau hội tụ dưới ngưỡng SLO”, “logical link vẫn up với min_links=1”; chọn từ yêu cầu hệ thống thực, không tự đặt làm chuẩn chung.

Chỉ trong môi trường/thời điểm đã được duyệt, người vận hành mới mô phỏng mất một thành viên bằng cơ chế phù hợp (chẳng hạn shutdown cổng switch theo quy trình hoặc rút cáp có kiểm soát). **Không dùng lệnh để tắt NIC trên máy production chỉ vì bài tập yêu cầu**.

### 12.2. Những đại lượng nên ghi

| Đại lượng | Đo tại đâu | Dấu hiệu cần xem |
|---|---|---|
| T0 — tác động lên member | Port event log, OS link log | Thời điểm link/port bị đưa xuống |
| T1 — bond/team phát hiện | Bond status, event log, LACP | Khoảng phát hiện lỗi và thay đổi active/aggregator |
| T2 — đường còn lại sẵn sàng | Switch LAG, member counters, gateway reachability | Traffic đã đi qua member dự phòng/còn lại |
| T3 — dịch vụ phục hồi | TCP/HTTPS logs và giám sát ứng dụng | Request thành công ổn định; latency/tỷ lệ lỗi về baseline |
| Sau phục hồi vật lý | Bond/LACP state, counters, traffic distribution | Member quay lại nhóm hay ở trạng thái chờ đúng chính sách |

Thời gian chuyển đổi đo từ các nguồn khác nhau chỉ có ý nghĩa khi đồng hồ đồng bộ hoặc đã ghi độ lệch. Nhiều phép thử HTTP có timeout 5 giây không thể tự suy ra failover mất đúng 5 giây: kết quả phụ thuộc thời điểm gửi request, retry, session reuse và hành vi ứng dụng.

### 12.3. Kiểm tra nhiều chiều

- **Active-backup:** mất active có chuyển sang standby không; mất standby có ảnh hưởng tới dịch vụ không; khi hồi phục, policy chọn cổng như dự kiến?
- **802.3ad:** số member distributing có giảm không; bond logical còn carrier theo `min_links` không; throughput và latency còn đáp ứng mức dịch vụ với một member không?
- **Cả hai:** kiểm tra IPv4/IPv6, VLAN quan trọng, chiều vào và ra, vài luồng hợp lệ và request ở ứng dụng. Không đánh giá chỉ bằng `ping`.
- **Phục hồi:** tránh tình huống member vừa trở lại liên tục flapping, gây nhiều lần chọn lại active/LAG churn.

Nếu bài thử gây lỗi vượt ngưỡng được duyệt, dừng theo quy trình và khôi phục trạng thái. Không tự chỉnh nhiều tham số cùng lúc vì sẽ mất khả năng gắn kết quả với nguyên nhân.

## 13. Những sai lầm thường gặp

| Nhận định vội | Vì sao sai | Hành động hợp lý |
|---|---|---|
| “Bond0 UP nghĩa là cả hai cáp tốt” | Master có thể up khi chỉ còn một member hoặc một member chỉ có carrier | Xem từng slave, aggregator/LACP, switch port và counters |
| “Hai NIC 10G thì một TCP flow chạy 20G” | Hash LAG thường giữ một flow trên một member | Đánh giá nhiều flow và năng lực tổng có giới hạn |
| “Link up nghĩa là forwarding đúng” | VLAN, ACL, MTU, LACP state hoặc đường một chiều có thể sai | Đối chiếu port-channel, counters và gói ở hai phía |
| “Mất một member phải luôn không gián đoạn” | Phát hiện lỗi và hội tụ cần thời gian; có thể drop gói/retry | Đo T0–T3, TCP/HTTP impact, SLO |
| “Một member down nhưng bond down là driver lỗi” | `min_links` hoặc chính sách health có thể chủ động hạ carrier | Đọc mode, min_links và state của aggregator |
| “Ping thành công chứng minh cả LAG khỏe” | Ping thường chỉ dùng một đường/hash và không đại diện ứng dụng | Thử đúng TCP/TLS/HTTP và nhiều flow nếu cần |
| “RX dropped tăng chứng minh hỏng cáp” | Drop có thể do queue, filtering hoặc tài nguyên | So counter định nghĩa theo driver, CRC/FCS/PHY và switch |
| “Có lỗi SSL sau failover nên bonding làm hỏng TLS” | Cũng có thể kết nối đến node khác, chứng chỉ/SNI khác | Ghi IP thực, điểm TLS termination, certificate, log |
| “LACP suspended thì 50% flow chắc chắn mất” | Switch/host thường loại member không đủ điều kiện khỏi hash | Kiểm tra phân phối thực tế và khả năng quá tải của member còn lại |
| “Đổi cả miimon, hash, LACP và VLAN để xem có hết lỗi” | Không thể biết thay đổi nào tác động, tăng rủi ro | Đặt giả thuyết và phép thử phân biệt trước mỗi thay đổi |

## 14. Bài luyện tập

### Bài 1 — Active-backup và logical carrier

Máy Linux có `bond0` mode 1, `enp1s0` primary xuống carrier, `enp2s0` up. `/proc/net/bonding/bond0` cho thấy `Currently Active Slave: enp2s0` và `MII Status: up`.

**Câu hỏi:** Có thể kết luận gì, cần kiểm tra gì để khẳng định ứng dụng không bị ảnh hưởng?

**Đáp án gợi ý:** Có bằng chứng bonding đã chọn cổng dự phòng và master còn carrier. Chưa chứng minh VLAN/route/TCP/TLS/HTTP hoạt động hoặc không mất gói trong chuyển đổi. Cần thử từ client thực, quan sát request ID, latency, lỗi, MAC/ARP/gateway và log/counters switch của B trong khoảng đổi cổng.

### Bài 2 — LACP và min_links

Hai member LACP, `min_links=2`. Một cáp đứt, switch và host chỉ còn một member đủ điều kiện; bond master báo link down.

**Câu hỏi:** Đây có nhất thiết là lỗi phần mềm bonding không?

**Đáp án gợi ý:** Không. Nếu mode 802.3ad và ngưỡng tối thiểu là 2, logical carrier down là phản ứng phù hợp chính sách khi còn một member. Phải xác minh cấu hình thực, mục tiêu availability/capacity và phương án thiết kế; không tự giảm `min_links` trước khi hiểu tại sao đặt ngưỡng.

### Bài 3 — Carrier up nhưng sai LACP

Hai NIC đều `Link detected: yes`. Linux bond chỉ có một port ở active aggregator, switch báo port còn lại `individual`/`suspended`.

**Câu hỏi:** Vì sao “link vật lý khỏe” chưa đủ? Phép thử nào tiếp theo?

**Đáp án gợi ý:** Carrier chỉ xác nhận tầng vật lý đầu gần, không xác nhận port được đồng bộ và forwarding trong LACP. Đối chiếu system ID/key, partner state, mode ở hai đầu, mapping cáp, switch logs, speed/duplex, VLAN và member counters. Xác định lỗi đồng bộ trước khi thay đổi cấu hình.

### Bài 4 — CRC tăng ở một phía

Trong 5 phút, `rx_crc_errors` tại `enp2s0` tăng từ 500 lên 2300, trong khi `enp1s0` giữ nguyên; switch port tương ứng cũng báo FCS errors tăng.

**Câu hỏi:** Bằng chứng nào đủ để chốt “cáp enp2s0 hỏng”?

**Đáp án gợi ý:** Counter tăng ở hai đầu hỗ trợ lỗi lớp liên kết trên đường này, nhưng chưa phân biệt cáp, đầu nối, module quang, NIC, switch port hoặc môi trường truyền. Cần kiểm tra DOM/PHY/FEC, sự kiện link flap, mapping chính xác; chỉ khi cô lập bằng thay thế/đo kiểm có kiểm soát mới kết luận bộ phận cụ thể gây lỗi.

### Bài 5 — Băng thông giảm nhưng HTTP vẫn 200

LAG 2 × 10Gb/s mất một member. Dịch vụ `/health` vẫn trả 200; lưu lượng tổng giờ còn khoảng 8 Gb/s, nhưng p99 request tăng và queue ở cổng còn lại lớn.

**Câu hỏi:** Có thể đóng sự cố chỉ vì HTTP 200 không?

**Đáp án gợi ý:** Không. Health endpoint thành công không chứng minh latency/SLO hoặc đủ capacity. Cần so tải, drop, retransmission, p95/p99, tỷ lệ lỗi và giới hạn năng lực sau khi còn một member; sau khắc phục phải xác minh nhóm trở lại đầy đủ và chất lượng phục vụ phục hồi.

## 15. Mẫu báo cáo chẩn đoán và checklist cuối

Ví dụ biên bản minh họa, có thể thay bằng dữ liệu thực:

```text
Incident: degraded server uplink
Time: 2026-12-08T09:20:30+07:00
Host: app-01 | logical interface: bond0 | mode: 802.3ad
Expected members: enp1s0 -> switch Eth1/1; enp2s0 -> Eth1/2
Observed: bond carrier UP; active aggregator 1 port; min_links=1
Member A: carrier UP; collecting/distributing per switch; counters increasing
Member B: carrier UP; switch LACP suspended; no user traffic increment
Client impact: 8/50 API requests timeout in same window
Evidence: host bond status, switch LACP/system-key mismatch log,
          per-port counters and client HTTP request IDs
Confirmed: LACP team reduced to one forwarding member
Not yet confirmed: reason for every API timeout
Next: reconcile LACP configuration, measure surviving port load/drop,
      collect gateway/app logs, validate changes after authorization
```

**Checklist khi đánh giá một member gặp sự cố:**

- [ ] Biết mode bonding/teaming, số member dự kiến, port mapping và switch topology.
- [ ] Ghi trạng thái master **và từng member**: carrier, active slave/aggregator, selected/collecting/distributing.
- [ ] Xem chính sách giám sát như `miimon`, ARP monitoring, LACP timers, `min_links` và lựa chọn primary nếu áp dụng.
- [ ] Có log cùng khoảng thời gian từ host và switch, đồng bộ hoặc chú thích độ lệch đồng hồ.
- [ ] So delta CRC/FCS, errors/drops, carrier/link-flap và mức sử dụng thực, tránh chỉ dựa trên bộ đếm tích lũy.
- [ ] Kiểm tra VLAN, MTU, speed/duplex, optics và LACP mode/key ở hai đầu khi carrier up nhưng forwarding sai.
- [ ] Đã thử lưu lượng thật từ đúng nguồn: route, TCP, TLS, HTTP và các luồng liên quan; ghi kết quả nhiều lượt.
- [ ] Không kết luận độ bền của cả LAG từ một luồng; biết hash và hướng lưu lượng nếu sự cố chỉ ảnh hưởng một nhóm flow.
- [ ] Có bằng chứng cho tác động ứng dụng, không nhầm “logical link up” với “dịch vụ đã khỏe”.
- [ ] Nếu thực hiện failover test hoặc sửa cấu hình, có phạm vi được phép, baseline, tiêu chí dừng và phép thử sau thay đổi.
- [ ] Kết luận phân biệt **member đã phát hiện lỗi**, **mức ảnh hưởng nhóm** và **nguyên nhân gốc đã/ chưa xác nhận**.

Bonding và teaming là cơ chế dự phòng hoặc phân phối lưu lượng, không phải một bảo đảm rằng bất kỳ liên kết đơn lẻ nào hỏng cũng vô hình với ứng dụng. Khi đối chiếu được **trạng thái NIC vật lý → thành viên bonding/LACP → switch forwarding → lưu lượng TCP/HTTP**, ta sẽ biết liệu vấn đề là mất carrier, mất điều kiện tham gia LAG, lỗi forwarding dù link up hay suy giảm năng lực sau khi còn một member. Đó là nền tảng để khắc phục đúng nguyên nhân và xác minh phục hồi bằng số liệu.
