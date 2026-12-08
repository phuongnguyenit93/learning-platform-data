# Đọc bảng ARP và nhận diện trạng thái láng giềng không phân giải được

## Mục tiêu bài học

Trong chương **Mạng cục bộ** của mô-đun **NETWORK_TROUBLESHOOTING**, bài học này hướng dẫn cách dùng bảng ARP/bảng láng giềng (neighbor table) làm bằng chứng khi chẩn đoán sự cố kết nối IPv4 trong LAN. Sau khi học, bạn có thể:

- Giải thích **tại sao thiết bị cần phân giải IPv4 thành địa chỉ MAC** trước khi gửi frame Ethernet tới một nút kế tiếp trên cùng liên kết.
- Phân biệt **ARP cache**, **neighbor table**, **bảng định tuyến IP** và **bảng MAC/FDB của switch**; xác định thiết bị cần được phân giải là **đích trực tiếp hay default gateway**.
- Đọc các trạng thái Linux như `REACHABLE`, `STALE`, `DELAY`, `PROBE`, `INCOMPLETE`, `FAILED`, `PERMANENT`; nhận ra trạng thái nào là bình thường, trạng thái nào cần đối chứng thêm.
- Dùng `ip neigh`, `arp`, `Get-NetNeighbor`, `tcpdump`, `arping` và kiểm tra route/interface để phân biệt lỗi địa chỉ, kết nối lớp 2, VLAN, chính sách bảo mật hay thiết bị đích.
- Viết kết luận dựa trên **vị trí đo, gói ARP quan sát, trạng thái neighbor và đối chứng**, tránh suy đoán rồi thay đổi cấu hình hàng loạt.

Trong chẩn đoán mạng, bảng neighbor là một mảnh ghép của đường đi **IP → routing → ARP/lớp liên kết → TCP/TLS/HTTP**. Việc bảng ARP không có bản ghi hợp lệ có thể giải thích vì sao các bước sau thất bại, nhưng một bản ghi ARP tốt cũng **không chứng minh** ứng dụng ở tầng cao đang hoạt động.

## 1. ARP giải quyết vấn đề gì?

Trong mạng Ethernet IPv4, máy gửi thường biết **địa chỉ IP của nút kế tiếp** từ bảng định tuyến. Tuy nhiên, để gửi một Ethernet frame trên liên kết cục bộ, nó còn phải biết **địa chỉ MAC tương ứng**. **Address Resolution Protocol (ARP)** giúp hỏi địa chỉ MAC cho một địa chỉ IPv4 thuộc cùng miền liên kết.

Ví dụ: máy A có IPv4 `192.0.2.10/24`, gateway `192.0.2.1`, MAC `02:00:00:00:00:10`. Máy A cần giao tiếp với `192.0.2.20` cùng subnet:

```text
Máy A: 192.0.2.10/24                         Máy B: 192.0.2.20/24
MAC 02:00:00:00:00:10                         MAC 02:00:00:00:00:20
           |                                              |
           +--------------- Ethernet/VLAN ----------------+
                            |
A chưa biết MAC của 192.0.2.20:
    ARP Request (broadcast): "Who has 192.0.2.20? Tell 192.0.2.10"
B trả lời:
    ARP Reply:              "192.0.2.20 is at 02:00:00:00:00:20"
A ghi IP -> MAC vào neighbor table và có thể gửi frame tới MAC của B.
```

Ví dụ sử dụng dải địa chỉ tài liệu `192.0.2.0/24` và MAC giả định, không đại diện cho mạng đang vận hành. ARP Request thường được gửi dưới dạng **Ethernet broadcast** `ff:ff:ff:ff:ff:ff` trong broadcast domain; ARP Reply thông thường trả unicast về máy hỏi. Có các biến thể hợp lệ như unsolicited/gratuitous ARP hoặc proxy ARP.

**Quan trọng:** ARP không hoạt động như cơ chế tìm MAC của một đích IPv4 ở Internet từ máy người dùng. Nếu máy A truy cập `198.51.100.30` ngoài subnet, nó thường ARP cho **gateway `192.0.2.1`**, rồi đóng gói IP có đích `198.51.100.30` trong Ethernet frame gửi tới **MAC của gateway**:

```text
Truy cập 192.0.2.20 (cùng subnet):
  IP destination: 192.0.2.20
  Ethernet destination: MAC của 192.0.2.20

Truy cập 198.51.100.30 (ngoài subnet):
  IP destination: 198.51.100.30
  Ethernet destination: MAC của gateway 192.0.2.1
```

Do đó, khi Internet hoặc DNS ngoài LAN lỗi mà dòng neighbor của `192.0.2.1` là `FAILED`, cần điều tra **gateway hoặc liên kết tới gateway**, không tìm ARP entry cho IP máy chủ trên Internet. Quy tắc thực tế dựa vào **route được chọn** (bao gồm static route, policy routing, VPN, VRF), không dựa vào việc nhìn hai địa chỉ có vẻ “cùng dải” bằng mắt.

### 1.1. ARP, route và bảng MAC/FDB khác nhau thế nào?

| Nguồn dữ liệu | Ánh xạ chính | Tồn tại ở đâu | Trả lời câu hỏi |
|---|---|---|---|
| **Bảng route** | IP prefix → next hop / interface | Host, router, firewall | “Muốn tới IP này, gửi qua đâu?” |
| **ARP/IPv4 neighbor table** | IPv4 next hop → MAC trên interface/link | Host, router và các hệ điều hành có IP stack | “Trên liên kết này, MAC nào nhận frame cho IPv4 của next hop?” |
| **MAC address table/FDB** | MAC → switch port/VLAN | Switch hoặc bridge | “Frame tới MAC này sẽ được chuyển ra port nào trong VLAN?” |
| **DNS cache** | Tên miền → địa chỉ IP (và dữ liệu DNS khác) | Resolver, ứng dụng, OS | “Tên này được phân giải thành địa chỉ nào?” |

Bảng ARP có thể đúng trong khi switch forwarding sai, hoặc route chọn nhầm interface. Vì vậy, phải kiểm tra **route trước khi diễn giải neighbor**, rồi mới xem tầng Ethernet và chính sách bảo mật. Một host có nhiều interface/VLAN có thể có **nhiều neighbor entry cho cùng IPv4 trên các interface khác nhau**; thiếu interface trong báo cáo dễ gây kết luận sai.

### 1.2. IPv6 dùng Neighbor Discovery, không dùng ARP

Với IPv6, vai trò phân giải địa chỉ liên kết được thực hiện bằng **Neighbor Discovery Protocol (NDP)** dựa trên ICMPv6 Neighbor Solicitation/Advertisement, không phải ARP broadcast. Lệnh `ip -6 neigh` cũng cho thấy trạng thái láng giềng, nhưng khi bắt gói phải quan sát **ICMPv6**, không lọc `arp` rồi kết luận IPv6 không phân giải được. Bài này tập trung vào **ARP cho IPv4** và sẽ nhắc đến NDP khi cần phân biệt triệu chứng hai giao thức.

## 2. Cách hệ điều hành xây dựng và sử dụng bảng neighbor

Khi có một gói IPv4 cần gửi:

1. Host chọn **route** tới IP đích, qua interface và next hop cụ thể.
2. Nếu cần gửi frame Ethernet trên interface đó, host tìm neighbor entry cho **IPv4 của next hop**.
3. Nếu entry còn dùng được, host có thể gửi ngay. Nếu chưa có địa chỉ MAC, host gửi ARP Request và tạm chờ phân giải.
4. Khi nhận được ARP Reply hợp lệ theo cách xử lý của hệ điều hành, host có thể cập nhật ánh xạ IP → MAC và gửi những gói đang chờ.
5. Theo thời gian, ánh xạ được kiểm tra hoặc dùng lại, chuyển trạng thái, hết hiệu lực hoặc bị đánh dấu lỗi khi không thể xác nhận láng giềng.

Những quyết định cụ thể về timer, số lần thử, cache và cơ chế xác minh khác nhau theo hệ điều hành/cấu hình; **không giả định mọi máy chờ đúng một số giây cố định**. Linux thường mô tả quá trình này bằng **Neighbor Unreachability Detection (NUD)**, áp dụng cho cả IPv4 neighbor và IPv6 neighbor theo cơ chế tương ứng.

### 2.1. Các trạng thái Linux cần đọc chính xác

| Trạng thái hiển thị bởi `ip neigh` | Ý nghĩa trong thực tế | Hành động chẩn đoán |
|---|---|---|
| `REACHABLE` | OS vừa có bằng chứng tương đối gần đây rằng neighbor có thể tiếp cận theo cơ chế NUD | Phù hợp để gửi frame; vẫn cần kiểm tra IP/TCP/dịch vụ |
| `STALE` | Đã có MAC, nhưng thông tin reachability không còn mới | **Bình thường** với neighbor ít giao tiếp; không xem như sự cố |
| `DELAY` | Đã dùng entry cũ, hệ thống chờ ngắn trước khi probe nếu chưa nhận bằng chứng reachability | Quan sát chuyển tiếp; không kết luận hỏng chỉ từ trạng thái tức thời |
| `PROBE` | Hệ thống đang gửi probe để xác minh neighbor | Nếu tiếp tục không có phản hồi, có thể chuyển thành `FAILED`; bắt gói/so sánh |
| `INCOMPLETE` | Đang tìm MAC, chưa hoàn tất phân giải | Quan sát ARP Request/Reply và thời gian; nếu kéo dài, cần điều tra |
| `FAILED` | Phân giải/kiểm tra neighbor gần đây thất bại | Tìm nguyên nhân từ link/VLAN/route/thiết bị đích/chính sách; đây là triệu chứng, chưa chỉ ra thủ phạm |
| `PERMANENT` | Bản ghi tĩnh/được ghim, không tự tuổi hóa như entry động thông thường | Kiểm tra MAC có còn đúng; entry này không bảo đảm đích đang sống |
| `NOARP` | Trạng thái đặc biệt không dùng ARP resolution động cho entry đó | Diễn giải theo loại interface và cấu hình, tránh coi mặc định là lỗi |

Ví dụ đầu ra Linux (giả định):

```text
$ ip -4 neigh show dev eth0
192.0.2.1   lladdr 02:00:00:00:00:01 REACHABLE
192.0.2.20  lladdr 02:00:00:00:00:20 STALE
192.0.2.30  INCOMPLETE
192.0.2.40  FAILED
192.0.2.50  lladdr 02:00:00:00:00:50 DELAY
192.0.2.60  lladdr 02:00:00:00:00:60 PROBE
192.0.2.254 lladdr 02:00:00:00:00:fe PERMANENT
```

Cách đọc:

- Cột đầu là **IPv4 neighbor**, sau `dev` là interface; `lladdr` là địa chỉ ở lớp liên kết nếu đã biết.
- Entry `STALE` vẫn có MAC và có thể dùng để thử gửi gói; không nên gắn nhãn “mất mạng” từ entry này.
- `INCOMPLETE` thường **chưa có MAC được phân giải**. `FAILED` thể hiện lần tìm/xác minh trước đó không thành công; cả hai cần so với **đúng thời điểm lỗi**, vì trạng thái thay đổi theo hoạt động mạng.
- Không có entry chưa chắc là lỗi: host chưa liên lạc với IP đó, entry đã bị loại khỏi cache, hoặc traffic tới IP đó qua gateway khác.
- `PERMANENT` có địa chỉ MAC không đồng nghĩa đã có phản hồi ARP thật tại thời điểm đang kiểm tra.

**Sai lầm phổ biến:** thấy `STALE` và xóa ARP cache ngay. Việc cache chuyển `REACHABLE` → `STALE` là hành vi quản lý trạng thái bình thường; xóa cache chỉ làm mất bằng chứng tạm thời và có thể tạo lưu lượng ARP mới.

## 3. Kiểm tra địa chỉ, link và route trước khi đọc ARP

Giả sử kỹ thuật viên nhận tin: “Không truy cập được server trong mạng cục bộ” hoặc “Tất cả ứng dụng ngoài LAN đều timeout”. Trước khi tìm entry `FAILED`, cần xác minh thiết bị đang gửi theo interface nào.

### 3.1. Trên Linux

```bash
# Liệt kê trạng thái link và IPv4 trên các interface.
ip -br link
ip -br -4 address

# Xem mạng gắn trực tiếp và default route.
ip -4 route show

# Hỏi kernel đường đi tới đích cùng LAN và đích ngoài LAN.
ip -4 route get 192.0.2.20
ip -4 route get 198.51.100.30

# Xem entry neighbor, gồm interface và trạng thái.
ip -4 neigh show
ip -4 neigh show dev eth0
ip -s -4 neigh show dev eth0

# Chỉ xem những entry đang không phân giải được.
ip -4 neigh show nud incomplete
ip -4 neigh show nud failed
```

`eth0` chỉ là tên mẫu; máy thật có thể là `enp0s3`, `ens160`, `bond0`, `br0` hoặc interface VLAN như `eth0.20`. Lệnh `ip route get` mô tả lựa chọn định tuyến của kernel trong điều kiện cụ thể; bản thân nó không đảm bảo ARP thành công hay gói có thể qua firewall.

Ví dụ host `192.0.2.10/24` có default route qua `192.0.2.1`:

```text
$ ip -4 route get 192.0.2.20
192.0.2.20 dev eth0 src 192.0.2.10

$ ip -4 route get 198.51.100.30
198.51.100.30 via 192.0.2.1 dev eth0 src 192.0.2.10
```

Đích thứ nhất cần phân giải MAC của `192.0.2.20`; đích thứ hai cần phân giải MAC **`192.0.2.1`**. Nếu route sai prefix hoặc đi qua interface khác, quan sát neighbor của `eth0` có thể không liên quan đến phiên kết nối thực tế.

Lệnh `ip -s -4 neigh` có thể hiển thị số liệu hoặc trạng thái bổ sung tùy hệ điều hành. Khi cần quan sát trạng thái thay đổi theo thời gian:

```bash
ip monitor neigh
```

Lệnh theo dõi thay đổi entry qua netlink cho tới khi dừng bằng Ctrl+C; chạy trước khi tái hiện lỗi để bắt được chuyển đổi như `INCOMPLETE` → `FAILED`. Nó không thay cho packet capture: “entry FAILED” chưa cho biết gói ARP Request có thực sự đi ra dây hay không.

### 3.2. Trên Windows (PowerShell)

```powershell
# Ghi nhận card mạng, IP, gateway, DNS.
Get-NetAdapter
Get-NetIPConfiguration

# Xem route IPv4, gồm lựa chọn default route.
Get-NetRoute -AddressFamily IPv4

# Xem neighbor/ARP cache IPv4 và trạng thái.
Get-NetNeighbor -AddressFamily IPv4

# Cách đọc ARP cache truyền thống và gắn interface.
arp -a

# Nếu có một IP cần kiểm tra, xem các entry tương ứng.
Get-NetNeighbor -AddressFamily IPv4 -IPAddress 192.0.2.1
```

Tên hiển thị trạng thái neighbor của Windows có thể khác một phần cách Linux trình bày và phụ thuộc phiên bản. `arp -a` có thể chỉ cho ánh xạ IP/MAC và loại dynamic/static, không cung cấp đầy đủ vòng đời NUD. Nếu có nhiều card, chú ý **InterfaceIndex/InterfaceAlias** để không lấy nhầm neighbor của Wi-Fi, Ethernet, VPN hoặc adapter ảo.

### 3.3. Trên macOS và hệ thống BSD

```bash
# Xem các mục ARP mà hệ điều hành đang giữ.
arp -an

# Kiểm tra route tới một đích, nếu có lệnh route tương ứng.
route -n get 192.0.2.20
```

Cú pháp và nhãn trạng thái thay đổi theo nền tảng. Trước khi diễn giải một entry, kiểm tra interface và đường đi, đừng so sánh máy Windows/Linux/macOS chỉ qua tên trạng thái.

## 4. Khi nào một neighbor thực sự “không phân giải được”?

Cụm “neighbor không phân giải được” thường có hai tình huống cần phân biệt:

1. **Chưa hoàn tất tìm địa chỉ MAC:** entry ở `INCOMPLETE`, host đang tìm MAC cho một next hop.
2. **Lần phân giải/xác minh thất bại:** entry ở `FAILED`; hệ điều hành đã không nhận được đủ bằng chứng để dùng neighbor thành công trong đợt thử liên quan.

Nhưng một `FAILED` đơn lẻ **không chứng minh** thiết bị đích chết hoặc switch có lỗi. Phải kiểm tra những điều kiện sau:

| Khả năng | Dấu hiệu hỗ trợ | Bằng chứng bổ sung cần lấy |
|---|---|---|
| Sai subnet mask, IP hoặc route | Host ARP cho IP không phải next hop mong đợi; hoặc gửi qua interface sai | `ip address`, `ip route get`, bảng route Windows |
| Interface/link xuống, Wi-Fi mất liên kết | Không có link, adapter down hoặc không gắn vào SSID/VLAN đúng | `ip -br link`, `Get-NetAdapter`, switch port log |
| Sai VLAN / port isolation | Nhiều máy cùng segment gặp lỗi; broadcast không tới nơi | Switch VLAN mapping, MAC/FDB, SPAN/TAP đúng VLAN |
| Đích offline hoặc NIC không phản hồi | ARP Request tới phân đoạn, nhưng không thấy ARP Reply từ host đích | Capture tại đích, trạng thái NIC/OS đích |
| ACL, Dynamic ARP Inspection hoặc chính sách bảo mật chặn | Firewall/switch log có deny/drop khớp nguồn, VLAN, ARP packet | Log chính sách, cấu hình kiểm tra ARP/DHCP snooping |
| ARP suppression, proxy ARP, EVPN/VXLAN overlay | Reply đến từ một nút trung gian hoặc xử lý broadcast khác Ethernet thuần | Cấu hình overlay/proxy và control-plane log |
| Duplicate IP hoặc ARP bất thường | Cùng IP liên tục gắn MAC khác nhau, xuất hiện reply không mong đợi | Capture timestamp, DHCP lease, IPAM, switch MAC/FDB |
| Bản ghi MAC tĩnh sai | Entry `PERMANENT` giữ MAC cũ sau thay đổi phần cứng | Đối chiếu thiết bị thực, bản ghi tĩnh, xác minh quyền thay đổi |
| Lỗi chỉ trong một namespace/VRF | Ứng dụng trong container không dùng route/neighbor của host mặc định | Kiểm tra namespace, VRF, bridge, virtual switch đúng chỗ |

Đặc biệt, **IP duplicate** không đồng nghĩa có tấn công ARP spoofing. MAC có thể đổi hợp lệ trong failover, VRRP/HSRP, high availability hoặc di chuyển VM; cần đối chiếu trạng thái hệ thống và nhật ký thay đổi.

## 5. Dùng tcpdump đọc câu hỏi và câu trả lời ARP

Nếu bảng neighbor hiển thị `INCOMPLETE`/`FAILED`, bước tiếp theo là quan sát **có Request, có Reply, Reply đến từ đâu**, kết hợp vị trí thu.

### 5.1. Bắt đúng interface và đúng khoảng thời gian

```bash
# Trên interface đang được kernel chọn để gửi tới next hop.
# Cần quyền capture phù hợp; dừng Ctrl+C.
sudo tcpdump -ni eth0 -e -tttt arp

# Chỉ quan sát các ARP liên quan gateway mẫu.
sudo tcpdump -ni eth0 -e -tttt \
  'arp and (host 192.0.2.1 or host 192.0.2.10)'

# Ghi PCAP để xem lại; ưu tiên bắt đầu trước khi tái hiện sự cố.
sudo tcpdump -ni eth0 -e -s 0 -w lan-arp.pcap \
  'arp'
```

Ý nghĩa:

- `-i eth0`: interface bắt gói; phải khớp route và môi trường đang xét.
- `-n`: không đổi địa chỉ thành tên; giảm nhầm lẫn khi DNS có vấn đề.
- `-e`: in thông tin Ethernet, gồm MAC nguồn/đích khi định dạng capture có.
- `-tttt`: in timestamp dạng ngày giờ để đối chiếu log.
- `-w`: lưu dữ liệu vào file; khi dùng tùy chọn này, đọc file lại bằng `tcpdump -r` hoặc Wireshark.

Khi đã dùng `-w` để ghi, hãy đọc lại bằng `-r` mà không gắn với interface capture; **đọc file đã có không cần quyền sudo nếu quyền truy cập file cho phép**; ví dụ:

```bash
tcpdump -nne -tttt -r lan-arp.pcap
```

Ví dụ đầu ra rút gọn (đã giả lập):

```text
2026-12-08 09:05:01.100 ARP, Request who-has 192.0.2.1 tell 192.0.2.10
2026-12-08 09:05:01.101 ARP, Reply 192.0.2.1 is-at 02:00:00:00:00:01
```

**Diễn giải đúng mức:** máy quan sát được Request và Reply cho IP gateway trong khoảng thời gian trên; điều này là bằng chứng về trao đổi ARP tại điểm bắt. Cần so với trạng thái neighbor và thử kết nối để khẳng định hệ điều hành **đã chấp nhận/có sử dụng** ánh xạ, rồi mới chuyển sang các lớp tiếp theo.

### 5.2. Tạo lưu lượng để kiểm tra sau khi bật capture

```bash
# Từ host cùng subnet: ICMP tới gateway có thể làm OS cần dùng ARP.
ping -c 2 -W 1 192.0.2.1

# Lựa chọn có mục tiêu: gửi ARP probe trong mạng lab/được cho phép.
# Cú pháp theo phiên bản arping Linux thông dụng.
sudo arping -I eth0 -c 3 192.0.2.1

# Quan sát neighbor sau phép thử.
ip -4 neigh show dev eth0
```

Nếu đã có neighbor entry dùng được, `ping` **có thể không tạo ARP Request mới**. Việc ping không nhận ICMP Echo Reply cũng không đủ chứng minh ARP thất bại: thiết bị có thể trả ARP nhưng chặn ICMP. `arping` giúp kiểm tra trả lời ARP trên **cùng liên kết**; không dùng để thăm dò IP ở ngoài subnet như một công cụ định tuyến.

Khi một dòng ARP không xuất hiện trong capture, cần kiểm tra: có thực sự tạo lưu lượng tương ứng không, interface bắt có đúng không, cache đã có entry chưa, VLAN/namespace/NAT có làm thay đổi điểm quan sát không, và capture có bị mất gói không.

### 5.3. Phân biệt 4 mẫu packet capture

| Packet capture quan sát được ở client | Diễn giải hợp lý | Cần xác minh tiếp |
|---|---|---|
| Request → Reply đúng IP/MAC mong đợi | Phân giải ARP đã có đáp ứng tại điểm đo | Entry ở OS có được cập nhật không? IP/TCP phía sau có chạy không? |
| Nhiều Request, không thấy Reply | Client chưa quan sát thấy phản hồi cho ARP | Capture ở phía gateway/đích; kiểm tra link/VLAN/chính sách, tình trạng đích |
| Không thấy Request, entry `REACHABLE`/`STALE` | Host có thể đang dùng entry đã biết | Nếu cần kiểm tra mới, dùng phép thử có kiểm soát; tránh xóa cache ngay |
| Reply cho một IP với MAC không mong đợi hoặc MAC thay đổi | Có khả năng duplicate IP, proxy ARP, failover hoặc thông tin đã cũ | DHCP/IPAM, cấu hình HA/proxy, FDB, capture nhiều thời điểm |

ARP Request là broadcast trên Ethernet VLAN thông thường, nhưng môi trường ảo hóa, Wi-Fi hoặc overlay có thể proxy/suppress ARP. Vì vậy, **không nhìn thấy broadcast ở một port mirror** chưa chắc đồng nghĩa host không phát yêu cầu.

## 6. Sơ đồ quyết định khi gặp INCOMPLETE hoặc FAILED

```text
Triệu chứng: không kết nối được tới IPv4 đích
                    |
          Kiểm tra IP/link/route
                    |
            Next hop là IP nào?
                    |
         Xem neighbor của đúng IP + interface
                    |
     +--------------+----------------+
     |                               |
 REACHABLE/STALE                   INCOMPLETE/FAILED
     |                               |
Chưa coi ARP lỗi             Bắt gói tại nguồn trước khi thử lại
     |                               |
Thử ICMP/TCP thật          ARP Request có rời nguồn không?
     |                        |               |
Tìm DNS/TCP/TLS/HTTP         Không             Có
nếu kết nối vẫn lỗi            |               |
                       Xem route/cache,     Có ARP Reply trở lại
                       link, namespace,     điểm capture không?
                       bộ lọc capture         |          |
                                            Có          Không
                                            |            |
                                     Xem OS nhận     So sánh ở đích,
                                     mapping,       VLAN, switch,
                                     entry/driver   ACL, link, proxy
```

Sơ đồ chỉ giúp chọn **phép đo tiếp theo**. Trong mạng có nhiều interface, HA hoặc đường đi bất đối xứng, nên có thể cần quan sát nhiều vị trí. Nếu capture cho thấy ARP Reply đến client nhưng neighbor vẫn `FAILED`, cần kiểm tra trả lời có đúng địa chỉ, VLAN/interface, cấu trúc gói và chính sách kernel/driver hay không; không tự động quy lỗi cho switch.

## 7. Bốn tình huống thực hành

### Tình huống A — Máy tính không ra Internet, gateway neighbor FAILED

**Giả định:** Máy A có `192.0.2.10/24`, default gateway `192.0.2.1`. DNS trả địa chỉ IP cho một website công cộng nhưng kết nối HTTPS timeout. Máy A đọc được:

```text
$ ip -4 route get 198.51.100.30
198.51.100.30 via 192.0.2.1 dev eth0 src 192.0.2.10

$ ip -4 neigh show to 192.0.2.1 dev eth0
192.0.2.1 dev eth0 FAILED
```

**Quy trình:**

1. Xác minh `eth0` có link, IP/prefix/default route đúng với cấu hình mong đợi.
2. Bắt `tcpdump -ni eth0 -e arp` trước khi tạo phép thử tới gateway.
3. Gửi một phép thử có kiểm soát bằng `arping` hoặc thử kết nối cần gateway. Ghi lại số lần Request/Reply và timestamp.
4. Từ một máy B **cùng VLAN**, kiểm tra khả năng ARP tới gateway; ghi cả cấu hình IP, cổng switch và VLAN của hai máy.
5. Nếu A không nhận reply nhưng B nhận: ưu tiên kiểm tra cổng/VLAN/port isolation/NIC/chính sách ARP áp dụng riêng cho A. Nếu cả A/B không nhận: ưu tiên gateway, SVI, VLAN chung hoặc đường chuyển tiếp broadcast.
6. Nếu gói có Reply đúng nhưng Linux vẫn `FAILED`, kiểm tra interface thực nhận, tính hợp lệ của reply, host firewall/ARP settings, driver và log.

**Kết luận mẫu:** “Tại máy A, next hop cho lưu lượng ngoài LAN là `192.0.2.1`. Trạng thái neighbor ở `FAILED` và capture ghi nhận ARP Request không có Reply tại interface đo. Chưa đủ dữ liệu để kết luận gateway ngừng hoạt động; sẽ đối chiếu tại máy B và thiết bị mạng.” Đây là kết luận **có thể kiểm tra lại**, không suy đoán cấu hình phải sửa.

### Tình huống B — Một máy chủ cùng subnet không truy cập được, gateway vẫn tốt

**Giả định:** A `192.0.2.10/24` truy cập được gateway `192.0.2.1` và các máy khác, nhưng không truy cập được B `192.0.2.20` trong cùng subnet.

**Đừng chỉ nhìn ARP của gateway.** Vì route tới B là route on-link, A cần neighbor entry cho **`192.0.2.20`**.

```bash
ip -4 route get 192.0.2.20
ip -4 neigh show to 192.0.2.20 dev eth0
sudo tcpdump -ni eth0 -e 'arp and host 192.0.2.20'
```

Nếu thấy A liên tục hỏi `who-has 192.0.2.20` mà không có reply, bước tiếp theo là kiểm tra B có đang mở NIC, thuộc cùng VLAN/broadcast domain không, liệu ACL, private VLAN hoặc port security có cản trở không. Nếu bắt gói **ngay trên B** không thấy ARP Request đến, kiểm tra đường lớp 2 giữa A và B. Nếu B thấy Request và phát Reply nhưng A không nhận, đối chiếu chiều ngược lại, switch FDB và các chính sách chặn.

**Lưu ý:** Một server có thể cấu hình subnet mask khác hoặc route đặc biệt nên không trả lời theo kỳ vọng. Không lấy “cùng dải 192.0.2.x” làm bằng chứng chắc chắn là cùng subnet; phải xác minh prefix/route ở cả hai phía.

### Tình huống C — STALE không phải lỗi; ping thất bại không phải lỗi ARP

**Giả định:** Khi kiểm tra ứng dụng, entry `192.0.2.1 dev eth0 lladdr ... STALE` xuất hiện. Lệnh `ping 192.0.2.1` không có phản hồi ICMP; đồng thời `curl` tới một dịch vụ HTTPS ngoài LAN vẫn thành công.

**Phân tích:**

- `STALE` nghĩa là cần xác minh lại độ mới của reachability, **không có nghĩa MAC biến mất**.
- Thiết bị gateway có thể từ chối/giới hạn ICMP Echo Request nhưng vẫn định tuyến frame Ethernet bình thường.
- `curl` tới đích ngoài LAN thành công là bằng chứng hữu ích rằng host đang gửi qua một tuyến hoạt động; cần kiểm tra route của đúng phép thử để biết có thực sự qua gateway này.
- Nếu cần quan sát NUD, dùng `ip monitor neigh` cùng tcpdump; không xóa cache hay khởi động lại cổng switch chỉ để biến `STALE` thành `REACHABLE`.

**Kết luận:** Không có đủ dấu hiệu lỗi ARP. Chỉ chuyển sang điều tra ARP khi có triệu chứng thực tế và bằng chứng phù hợp.

### Tình huống D — Một IP luân phiên hai MAC

**Giả định:** Capture tại VLAN 20 cho thấy trả lời ARP cho `192.0.2.50` lần lượt gắn với hai MAC khác nhau; kết nối TCP gián đoạn, một số client tới được ứng dụng, số khác không.

**Giả thuyết cần phân biệt:** duplicate IPv4, failover HA có chủ đích, proxy ARP, di chuyển VM hoặc thông tin neighbor của client không đồng nhất.

**Cách kiểm chứng:**

1. Ghi timestamp, MAC nguồn, ARP sender IP, interface/VLAN và cả những unsolicited/gratuitous ARP nếu có.
2. Xem lịch sử DHCP lease/IPAM và cấu hình HA/VRRP/cluster của địa chỉ.
3. Đối chiếu **switch MAC/FDB** để biết MAC tương ứng đi từ port nào; kiểm tra log port flapping, bảo mật hoặc chuyển trạng thái.
4. Quan sát neighbor của vài client vào cùng thời điểm và thử TCP tới dịch vụ với route tương đương.
5. Chỉ khi có bằng chứng hai host cùng khai báo một IP ngoài thiết kế HA, mới xác định duplicate IP và tiến hành phối hợp sửa cấp phát địa chỉ.

**Kết luận mẫu:** “IP `192.0.2.50` được quan sát có hai MAC tại những thời điểm khác nhau; chưa đủ để khẳng định ARP spoofing. Cần đối chiếu cơ chế failover, IPAM và port thực tế trước khi thay đổi.”

## 8. Các bẫy phân tích hay gặp

### 8.1. Nhầm gateway với IP đích

Khi IP đích nằm ngoài subnet theo route thực tế, máy chỉ cần phân giải **next hop cục bộ**. Trong trường hợp có static route trỏ tới gateway khác, hoặc VPN cài route cụ thể, đừng mặc định next hop là default gateway. Dùng `ip route get <IP>` hoặc công cụ định tuyến tương ứng để xác định.

### 8.2. Nhầm bảng neighbor trống với lỗi

Neighbor table là cache và có thể trống cho host chưa giao tiếp. Một số hệ điều hành không giữ entry lâu. Hãy tạo phép thử **sau khi bắt đầu quan sát** rồi xem phản hồi, thay vì suy đoán từ ảnh chụp cache tại một thời điểm ngẫu nhiên.

### 8.3. Nhầm ARP reachability với kết nối ứng dụng

Nhận ARP Reply chỉ chứng tỏ có một bên phản hồi ánh xạ địa chỉ ở liên kết đang quan sát. Nó **không xác minh** TCP port đang nghe, chứng chỉ TLS hợp lệ hay HTTP endpoint sẵn sàng. Khi neighbor tốt nhưng ứng dụng lỗi, tiếp tục điều tra route, firewall, DNS, TCP, TLS, HTTP và log tương ứng.

### 8.4. Bỏ qua VLAN, proxy ARP và overlay

Trong Ethernet đơn giản, ARP broadcast chỉ thuộc broadcast domain. Trên mạng có proxy ARP hoặc ARP suppression, một switch/router có thể trả lời thay cho host. Với EVPN/VXLAN, host cùng subnet logic không nhất thiết chia sẻ broadcast vật lý theo cách suy nghĩ về switch thường. Vì thế MAC nhận từ ARP có thể là MAC proxy hợp lệ, không nhất thiết là MAC NIC của server cuối.

### 8.5. Phán đoán tấn công quá sớm

Lưu lượng gratuitous ARP có thể xuất hiện khi một máy khởi động, đổi IP hoặc failover. Một MAC trả lời cho nhiều IP cũng có thể là hành vi hợp lệ của router/proxy. Chỉ xác định spoofing hoặc duplicate IP khi có đối chiếu với thiết kế, cấu hình và bằng chứng nhiều điểm quan sát.

### 8.6. Quên IPv6 hoặc IP stack riêng

Ứng dụng có thể chọn AAAA/IPv6, trong khi kỹ thuật viên chỉ xem ARP/IPv4. Hãy kiểm tra kết nối đang dùng IPv4 hay IPv6. Với IPv6, dùng `ip -6 neigh` và bắt Neighbor Discovery bằng `tcpdump`/Wireshark; xem cả ICMPv6, route và chính sách mạng. Tương tự, container, VM, namespace mạng và VRF có bảng route/neighbor riêng; kiểm tra ở đúng **network namespace** của ứng dụng, không chỉ trên host.

### 8.7. Bỏ qua lỗi capture hoặc NIC offload

Trong môi trường traffic lớn, công cụ bắt gói có thể bỏ sót packet; ở host, offloading hoặc driver cũng có thể thay đổi cách frame được hiển thị. Xem thống kê capture, chọn interface phù hợp và nếu cần so sánh bản bắt ở phía đối diện trước khi tuyên bố “Request đã đi nhưng Reply không tồn tại”. Không tùy tiện tắt offload trên hệ thống sản xuất khi chưa có cơ sở và kế hoạch phù hợp.

## 9. Mẫu báo cáo chẩn đoán neighbor không phân giải được

Báo cáo nên thể hiện **đâu là quan sát, đâu là giả thuyết**:

```text
Triệu chứng        : Máy A không truy cập các dịch vụ ngoài VLAN 20
Thời điểm          : 2026-12-08 09:05–09:10 ICT (UTC+07:00) [ví dụ giả định]
Nguồn              : 192.0.2.10/24, eth0, VLAN 20
Đích kiểm tra      : 198.51.100.30:443
Next hop theo route: 192.0.2.1 via eth0
Neighbor entry     : 192.0.2.1 dev eth0 FAILED
Capture ở nguồn    : ARP Request "who-has 192.0.2.1 tell 192.0.2.10"
                     lặp lại, không thấy ARP Reply tại eth0
Đối chứng          : Máy B cùng VLAN / máy C khác VLAN (ghi kết quả thực đo)
Giả thuyết         : ARP resolution tới next hop không hoàn tất từ máy A
Chưa khẳng định    : Gateway offline, ARP bị chặn hay sai VLAN/đường về
Bước kiểm tra tiếp : So sánh capture gateway và switch VLAN, kiểm tra link/ACL
Sau xử lý          : Kiểm tra lại ARP và kết nối tới 198.51.100.30:443,
                     đo nhiều lần, ghi tỷ lệ thành công và thời điểm
```

Địa chỉ và thời gian trong báo cáo chỉ là **ví dụ minh họa**. Khi sử dụng dữ liệu thật, lưu file PCAP và log ở nơi có kiểm soát, che địa chỉ hoặc dữ liệu nhạy cảm khi chia sẻ rộng rãi, đồng bộ đồng hồ các điểm đo và ghi lại người/đơn vị chịu trách nhiệm bước tiếp theo.

## 10. Bài tập thực hành có định hướng

### Bài 1 — Xác định đúng next hop

Host có `192.0.2.10/24`, gateway `192.0.2.1`. Hãy trả lời MAC của **IP nào** cần được phân giải khi gửi gói đến:

- `192.0.2.20`;
- `198.51.100.30`.

**Đáp án:** Với route on-link bình thường, lần lượt là MAC của `192.0.2.20` và MAC của `192.0.2.1`. Luôn xác minh lại bằng bảng route nếu có static/policy route.

### Bài 2 — Phân biệt STALE và FAILED

Một máy hiển thị:

```text
192.0.2.1 dev eth0 lladdr 02:00:00:00:00:01 STALE
192.0.2.20 dev eth0 FAILED
```

**Yêu cầu:** Dòng nào đáng điều tra hơn nếu ứng dụng không thể truy cập `192.0.2.20` cùng subnet? Bạn sẽ kiểm tra gì trước khi thay đổi mạng?

**Gợi ý:** `FAILED` của IP đích trực tiếp liên quan hơn; bắt ARP trên interface, kiểm tra route, trạng thái link/VLAN và khả năng phản hồi ở B. `STALE` của gateway chưa đủ coi là lỗi.

### Bài 3 — Ghép neighbor table và packet capture

Trên một lab được phép, bắt ARP trên máy A trước khi thử kết nối tới máy B cùng VLAN. Ghi:

1. IP và MAC nguồn/đích của Request và Reply (nếu có).
2. Trạng thái neighbor trước/sau.
3. Số lần Request; khoảng thời gian giữa các lần (nếu có).
4. Kết luận giới hạn theo bằng chứng ở **điểm A**, và phép đo cần làm ở **điểm B** để xác minh.

Nếu không thấy Request, phân biệt giữa **đã có cache**, **bộ lọc sai**, **route/interface sai**, **không tạo traffic** và **mạng dùng proxy/suppression**.

### Bài 4 — Một IP, hai MAC

Trong một capture, cùng `192.0.2.50` được gắn với hai địa chỉ MAC khác nhau. Hãy nêu ít nhất **ba nguyên nhân hợp lệ hoặc bất thường**, nguồn bằng chứng để phân biệt và lý do chưa nên kết luận ngay là tấn công. 

**Gợi ý:** HA/failover, VM migration, duplicate IP, proxy ARP; dùng IPAM/DHCP, cấu hình HA, switch MAC/FDB, timestamp từ capture để xác minh.

## 11. Câu hỏi tự đánh giá

1. Vì sao ARP `FAILED` ở default gateway có thể làm hỏng các kết nối ngoài subnet trong khi việc phân giải tên DNS đã thành công?
2. Khi `ping` không nhận ICMP nhưng ARP có reply, bạn đã chứng minh được và chưa chứng minh được điều gì?
3. Tại sao một entry `STALE` thường không phải là lỗi?
4. Vì sao `tcpdump` chỉ ở máy nguồn không thể luôn khẳng định nơi packet bị mất?
5. Linux `ip -4 neigh` và switch MAC/FDB khác nhau ở loại ánh xạ nào?
6. Nếu ứng dụng dùng IPv6, nên tìm giao thức gì thay cho ARP?

**Gợi ý trả lời:** (1) next hop không được phân giải MAC nên frame của IP đích ngoài LAN không được gửi theo tuyến thông thường; (2) đã có ánh xạ lớp liên kết trong phép thử, chưa xác minh ICMP/TCP/ứng dụng; (3) đó là trạng thái cache cần xác minh lại reachability theo thời gian; (4) điểm bắt chỉ thấy lưu lượng tại interface của nó, còn đường đi và đường về có thể khác; (5) IP→MAC theo interface so với MAC→switch port/VLAN; (6) ICMPv6 Neighbor Discovery.

---

**Điểm cần ghi nhớ:** Muốn đọc bảng ARP đúng, luôn bắt đầu bằng **“gói này đi qua route nào, next hop IPv4 là ai, interface nào sẽ gửi frame?”**. `INCOMPLETE` và `FAILED` là tín hiệu đáng điều tra, nhưng chỉ có ý nghĩa khi được đối chiếu với ARP Request/Reply, trạng thái link/VLAN, bảng route và kết quả từ điểm đo khác. Đây là cách khoanh vùng nguyên nhân có bằng chứng trước khi thay đổi cấu hình mạng.

