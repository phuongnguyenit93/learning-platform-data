# Phát hiện tuyến thiếu, tuyến sai, tuyến vòng và vùng mạng chồng lấn

## Mục tiêu bài học

Bài học thuộc chương **Định tuyến** của mô-đun **NETWORK_TROUBLESHOOTING**. Trọng tâm là xác định **gói tin thực sự được định tuyến theo đường nào**, phát hiện tuyến thiếu, tuyến chọn sai next hop/interface, vòng lặp định tuyến và các prefix chồng lấn. Người học sử dụng bảng route, phép đo từ hai đầu, traceroute, packet capture và log để thu hẹp nguyên nhân **trước khi sửa cấu hình**.

Sau khi hoàn thành, bạn có thể:

- Giải thích được tuyến mạng là gì, các trường destination prefix, next hop, interface, metric, source và routing table; hiểu nguyên tắc **longest prefix match**.
- Phân biệt **thiếu tuyến**, **tuyến sai**, **vòng lặp định tuyến**, **mạng/prefix chồng lấn** và **đường về không đối xứng** dựa trên bằng chứng.
- Kiểm tra tuyến được chọn cho **một đích cụ thể, từ một nguồn cụ thể**, kể cả khi máy có nhiều NIC, VPN, VLAN, network namespace hoặc VRF.
- Dùng công cụ Linux, Windows, macOS và lệnh quan sát trên router để kiểm tra giả thuyết; đọc dấu hiệu TTL/hop limit, ICMP, TCP timeout và ARP/neighbor đúng mức.
- Lập báo cáo sự cố có phạm vi, tuyến dự kiến, tuyến thực đo, bằng chứng từ các điểm đo và phép thử sau khi xử lý.

> **Tư duy chính:** “Không truy cập được máy đích” không đồng nghĩa “thiếu route”. Có thể route của client đúng nhưng router trung gian thiếu tuyến, route chiều về sai, firewall chặn, DNS phân giải IP khác, TCP/TLS lỗi hoặc ứng dụng chưa sẵn sàng. Chẩn đoán là quá trình loại trừ bằng phép đo.

## 1. Bảng định tuyến quyết định điều gì?

Bảng định tuyến (routing table) ghi các quy tắc để hệ thống chuyển một gói IP tới **đích IP**. Trên host, một route thường xác định đích phù hợp, giao diện ra và, nếu cần, **next hop**. Trên router, cùng quá trình quyết định đường chuyển tiếp qua các interface và thiết bị tiếp theo.

Ví dụ một host Linux có IP `192.0.2.10/24`, gateway `192.0.2.1` và VPN `tun0`:

```text
Mạng đích             Next hop         Interface     Ghi chú
192.0.2.0/24          on-link          eth0          LAN trực tiếp
10.50.0.0/16          10.40.0.1        tun0          Dải nội bộ qua VPN
0.0.0.0/0             192.0.2.1        eth0          Default route

Client 192.0.2.10
   | eth0 -> 192.0.2.1 -> Internet
   |
   + tun0 -> 10.40.0.1 -> 10.50.0.0/16
```

Các địa chỉ `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` trong bài là dải dành cho tài liệu; các dải `10.x.x.x` là mạng riêng minh họa. Thay bằng địa chỉ được phép kiểm tra trong môi trường của bạn.

### 1.1. Các trường cần đọc

| Trường | Chức năng | Câu hỏi kiểm tra |
|---|---|---|
| **Destination prefix** | Phạm vi IP đích mà tuyến áp dụng, ví dụ `10.50.0.0/16` | Địa chỉ đích có khớp tuyến này không? Có tuyến nào cụ thể hơn? |
| **Next hop / gateway** | Router hoặc nút kế tiếp nhận gói khi không phải route on-link | Next hop có thể đến được trên interface tương ứng không? |
| **Outgoing interface** | Giao diện chọn để chuyển tiếp | Đây có phải NIC/VLAN/VPN mà lưu lượng thực tế phải đi qua? |
| **Metric / preference** | Một trong các yếu tố lựa chọn giữa những tuyến phù hợp theo cơ chế hệ điều hành/router | Tuyến nào được ưu tiên nếu có nhiều ứng viên? |
| **Route source / protocol** | Connected, static, DHCP, VPN, OSPF, BGP… tùy nền tảng | Tuyến được học ở đâu, có thể bị rút hoặc ghi đè khi nào? |
| **Source IP / preferred source** | Địa chỉ nguồn host thường chọn khi phát gói qua tuyến | Chính sách bên đích có cho phép IP nguồn này không? |
| **Routing table / VRF** | Miền các tuyến được xét theo rule/VRF/namespace | Có đang đọc đúng bảng của phiên kết nối không? |

**On-link** nghĩa là route chỉ đích nằm trên liên kết trực tiếp theo cách hệ điều hành định tuyến; với IPv4 Ethernet host thường ARP cho IP next hop/đích đó. Tuyến có `via <gateway>` thường ARP cho **gateway**, không phải IP máy chủ ở mạng xa.

### 1.2. Longest prefix match: tuyến cụ thể nhất thắng

Khi nhiều route khớp địa chỉ đích, một nguyên tắc cơ bản là chọn tuyến có **prefix dài nhất** trong tập ứng viên đủ điều kiện của bảng/chính sách hiện hành. Ví dụ:

```text
10.50.0.0/16       via 10.40.0.1   dev tun0   metric 50
10.50.8.0/24       via 192.0.2.1  dev eth0   metric 200
0.0.0.0/0          via 192.0.2.1  dev eth0   metric 100
```

Đích `10.50.8.25` khớp cả ba nhưng **`10.50.8.0/24`** cụ thể hơn `/16` và `/0`, nên thông thường gói đi `eth0` theo route `/24` dù metric của route đó lớn hơn. Metric chỉ có ý nghĩa trong phạm vi cơ chế lựa chọn của hệ thống sau khi xét các yếu tố như bảng/chính sách và prefix.

Tuy nhiên, **đừng suy từ một bản in route duy nhất rằng gói chắc chắn đi như vậy**. Linux policy routing có thể chọn bảng khác qua `ip rule`, router có VRF riêng, có tuyến cân bằng tải ECMP, và ứng dụng có thể bind IP nguồn/interface. Phép tra **route hiệu lực tới đúng đích** sẽ đáng tin cậy hơn so với đọc một dòng mặc định.

### 1.3. Route đang có không bảo đảm đường truyền dùng được

Một tuyến có thể tồn tại trong control plane nhưng forwarding thực tế thất bại do neighbor không phân giải được, link hỏng, ACL/firewall, next hop chết, tunnel mất kết nối, NAT hoặc thiết bị sau gateway không có đường về. Phân biệt:

- **RIB / route được học hoặc cấu hình:** thông tin định tuyến của hệ thống/router.
- **FIB / forwarding decision:** dữ liệu và hành vi chuyển tiếp đã được cài đặt để xử lý gói.
- **Đường thực đo:** kết quả gói từ nguồn tới đích, bao gồm chiều về và các chính sách trung gian.

Không phải mọi nền tảng hiển thị RIB/FIB theo cách giống nhau; khi router báo đã học route nhưng traffic vẫn lỗi, nên kiểm tra cả forwarding, neighbor và policy của chính thiết bị đó.

## 2. Bốn nhóm vấn đề cần phân biệt

| Nhóm | Định nghĩa thực tế | Dấu hiệu ban đầu | Cần kiểm tra để kết luận |
|---|---|---|---|
| **Tuyến thiếu** | Không có route hợp lệ để đưa gói tới một mạng/next hop cần thiết tại một điểm trong đường đi | Host báo network unreachable; router gửi ICMP unreachable; một mạng không tới được | Route hiệu lực trên từng hop và chiều về; liệu default route có bao phủ không |
| **Tuyến sai** | Có route nhưng chọn next hop/interface/nguồn không đúng thiết kế hoặc không vận hành được | Traffic đi Ethernet thay vì VPN; route tới next hop không tồn tại; một nhóm IP/cổng lỗi | `route get`, policy/metric, interface, ARP/NDP, packet capture và log |
| **Tuyến vòng** | Các router/thiết bị chuyển tiếp đẩy gói qua các hop tạo thành chu trình thay vì tiến tới đích | TTL/Hop Limit giảm tới 0; ICMP Time Exceeded; traceroute lặp hop (có điều kiện) | Route của các router liên quan, capture cùng flow và đích; loại trừ artefact traceroute/ECMP |
| **Vùng mạng chồng lấn** | Hai hoặc nhiều prefix/IP dùng phạm vi giao nhau ở các đường kết nối hoặc miền quản trị | Một IP bị coi là LAN thay vì VPN; hai bên VPN dùng cùng dải; route cụ thể che route tổng | Phạm vi IP của mỗi bên, route/policy, VRF/NAT, thiết kế phân đoạn và đối chứng |

**Cảnh báo quan trọng:** Prefix chồng lấn **không tự động là lỗi**. Tuyến `10.0.0.0/8` cùng tồn tại với `10.20.0.0/16` là bình thường khi chủ đích phân cấp định tuyến; vấn đề xuất hiện khi **phạm vi địa chỉ được dùng/được quảng bá chồng nhau nhưng đường được chọn không phục vụ đúng đích**. Hai VRF cô lập hoặc thiết kế NAT cũng có thể cố ý dùng các dải giống nhau mà không xung đột.

## 3. Tuyến thiếu: tìm đúng hop đang thiếu thông tin

### 3.1. Tuyến thiếu ở máy nguồn

Ví dụ máy A chỉ có địa chỉ `192.0.2.10/24` và route mạng trực tiếp:

```text
192.0.2.0/24 dev eth0 scope link src 192.0.2.10
```

Không có default route `0.0.0.0/0`, cũng không có route riêng tới `203.0.113.50`. Khi gửi IP tới `203.0.113.50`, Linux thường không tìm được tuyến phù hợp và báo lỗi dạng **Network is unreachable**. Tuy nhiên, nếu máy có default route hợp lệ thì **không nhất thiết** cần một route riêng cho `203.0.113.0/24`: default route đã là tuyến ứng viên.

Phép thử có mục tiêu:

```bash
ip -4 address show dev eth0
ip -4 route show
ip -4 route get 203.0.113.50
```

Nếu `ip route get` báo không có route, đây là bằng chứng thiếu tuyến tại **ngữ cảnh tra cứu của host này**. Nếu nó trả `via 192.0.2.1 dev eth0`, host có tuyến ra; cần tiếp tục theo next hop và thiết bị trung gian trước khi kết luận.

### 3.2. Tuyến thiếu trên router trung gian

Sơ đồ:

```text
Client A           Router R1             Router R2             Server B
192.0.2.10/24 --> 192.0.2.1 ---------> (mạng trung chuyển) --> 203.0.113.50
                   ^ có route tới B?       ^ có route tới B?
```

Host có default route tới R1 không chứng minh R1 hoặc R2 có route tới mạng B. Nếu R1 không biết đường tới `203.0.113.0/24`, R1 có thể loại bỏ gói hoặc gửi ICMP Destination Unreachable tùy hệ thống và chính sách. Nếu router có default route về một chặng khác, gói có thể tiếp tục rồi thất bại ở nơi xa hơn.

Đọc bảng định tuyến trên thiết bị **đang chuyển tiếp**, không chỉ trên laptop. Trên router dùng Linux/FRRouting, ví dụ tham khảo:

```bash
# Lệnh Linux tại điểm chuyển tiếp có quyền truy cập:
ip -4 route get 203.0.113.50
ip -4 route show

# Nếu thiết bị dùng FRRouting và CLI vtysh:
# show ip route 203.0.113.50
```

Câu lệnh, cách hiển thị tuyến được chọn và thông tin FIB có thể khác theo vendor. Chọn lệnh **read-only** tương ứng với thiết bị đang vận hành; không suy rằng `ip route` trên một router Linux khác đại diện cho R1.

### 3.3. Chiều về cũng cần tuyến

Giả sử gói SYN đi từ A tới B thành công nhưng B không có route trở lại mạng `192.0.2.0/24`, hoặc đường trả về bị chính sách chặn. Tại A có thể chỉ quan sát thấy SYN lặp lại, giống triệu chứng firewall/drop. Vì vậy, hãy kiểm tra:

1. Route của A **tới B**.
2. Route của B **tới địa chỉ nguồn mà B thực sự thấy** (sau NAT nếu có).
3. Các router, firewall, VPN/VRF ở hai chiều, nhất là khi mạng có stateful firewall.

Không gọi đây là “thiếu route tại A” nếu A đã gửi gói ra đúng next hop nhưng **đường về** sai hoặc không có.

## 4. Tuyến sai: có route nhưng đưa gói nhầm đường

Một route sai có thể là:

- Gateway/next hop là địa chỉ cũ sau khi đổi mạng, chuyển site hoặc failover.
- Interface `eth0` được dùng cho mạng đáng lẽ đi `tun0` hoặc VLAN khác.
- Tuyến cụ thể hơn được thêm bởi DHCP, VPN hoặc script, vô tình “che” tuyến đúng.
- Nhiều default route và metric/priority làm traffic ra interface không mong muốn.
- Policy route chọn bảng khác theo nguồn, mark, UID/VRF hoặc một route vừa được cài bởi controller.
- Next hop nằm trên segment không thể phân giải ARP/NDP; hoặc tunnel có route nhưng tunnel thực tế lỗi.
- Static route còn tồn tại sau thay đổi topology; route động bị rút nhưng có route tĩnh fallback không đúng.

Ví dụ:

```text
Mục tiêu: 10.50.8.25 phải tới qua VPN

10.50.0.0/16 via 10.40.0.1 dev tun0  metric 50
10.50.8.0/24 via 192.0.2.1 dev eth0 metric 200
default      via 192.0.2.1 dev eth0
```

Dù VPN có route, gói tới `10.50.8.25` vẫn có thể đi `eth0`. Bằng chứng quan trọng là **route lookup tới đúng IP** cùng thời điểm lỗi; nếu chỉ đọc default route sẽ bỏ qua lỗi.

### 4.1. Phân biệt route sai với next hop không trả lời

Giả sử `ip route get 203.0.113.50` hiển thị:

```text
203.0.113.50 via 192.0.2.1 dev eth0 src 192.0.2.10
```

Nhưng `ip neigh show 192.0.2.1 dev eth0` hiển thị `FAILED`:

- **Route lookup đã chọn next hop:** có tuyến trong bảng.
- **Neighbor không phân giải thành công:** host chưa có bằng chứng có thể gửi frame qua Ethernet tới gateway trong đợt kiểm tra.
- **Chưa đủ căn cứ biết sai ở đâu:** gateway offline, sai VLAN, link, ACL tầng 2, địa chỉ gateway sai, ARP suppression hoặc cache/điểm đo.

Hãy bắt ARP Request/Reply trên interface được chọn và so sánh với thiết bị đối chứng cùng VLAN; không sửa route chỉ vì `FAILED`. Nếu ARP tốt nhưng TCP 443 timeout, chuyển sang kiểm tra firewall, NAT, đường về, server và lớp giao vận.

### 4.2. Tuyến đúng nhưng IP nguồn không đúng

Một host có hai NIC, mỗi NIC có IP riêng. Route có thể chọn interface hợp lý nhưng một ứng dụng bind IP nguồn khác, hoặc NAT làm phía đích nhìn thấy IP không được cho phép. Trong mạng nội bộ phân quyền theo nguồn, đây có thể là nguyên nhân chỉ một nhóm ứng dụng lỗi.

Bằng chứng cần có: `src` từ route lookup, IP nguồn trên packet capture hoặc log firewall, chính sách đích và quy tắc NAT/proxy. Đừng đồng nhất **source IP dự kiến từ route lookup** với **source IP cuối cùng server nhận được**.

## 5. Tuyến vòng: gói bị chuyển giữa các router mà không tới đích

Vòng lặp định tuyến (routing loop) xảy ra khi quyết định chuyển tiếp của các thiết bị tạo thành chu trình. Ví dụ R1 và R2 cùng coi nhau là next hop cho mạng `203.0.113.0/24`:

```text
                 tuyến trên R1 tới 203.0.113.0/24 -> R2
                +---------------------------------------+
                |                                       |
Client --> R1 --+--------> R2 --------------------------+
           ^               |
           |               |
           +---------------+
          tuyến trên R2 tới 203.0.113.0/24 -> R1

Gói: R1 -> R2 -> R1 -> R2 -> ...
```

Trong IP, router giảm **TTL** (IPv4) hoặc **Hop Limit** (IPv6) khi chuyển tiếp. Gói đi vòng không vô hạn: khi giá trị hết, router loại gói và có thể gửi ICMP **Time Exceeded** về nguồn (tùy chính sách và rate limiting). Người dùng có thể thấy timeout, còn traceroute có thể hiển thị các địa chỉ hop lặp lại.

### 5.1. Dấu hiệu gợi ý và giới hạn

| Quan sát | Gợi ý | Chưa chứng minh |
|---|---|---|
| Traceroute hiển thị `R1, R2, R1, R2` nhiều lần | Có thể có vòng lặp chuyển tiếp | Chưa loại trừ ICMP phản hồi từ nhiều interface, NAT/overlay, ECMP hoặc artefact traceroute |
| Có nhiều ICMP Time Exceeded | Gói đã hết TTL/Hop Limit trên một đường | Chưa biết ngay thiết bị nào cấu hình route sai |
| Gói cùng flow xuất hiện lặp trên các điểm bắt R1/R2 với TTL giảm | Bằng chứng mạnh về gói quay lại chặng cũ | Cần khớp flow, timestamp, định danh gói và chính sách tunnel |
| Route tới đích trên R1 trỏ R2, trên R2 trỏ R1 | Cấu hình có khả năng tạo vòng | Cần xác nhận route đó đang hiệu lực trong đúng bảng/VRF và cùng lưu lượng |

Một traceroute có `*` ở một hop **không phải** bằng chứng vòng lặp hoặc hop hỏng; thiết bị có thể không trả lời probe ICMP hoặc giới hạn tốc độ phản hồi.

### 5.2. Phép đo khi nghi vòng lặp

```bash
# Linux: traceroute theo IP, hạn chế tra DNS ngược.
traceroute -n 203.0.113.50

# Thử phương thức TCP nếu phiên bản traceroute hỗ trợ.
# Thích hợp để so sánh đường tới cổng dịch vụ cụ thể.
traceroute -n -T -p 443 203.0.113.50

# Theo dõi ICMP Time Exceeded tại interface liên quan (quyền capture).
sudo tcpdump -ni eth0 'icmp'
```

Traceroute dùng probe có TTL tăng dần, quan sát router trả lời khi TTL hết. Vì ICMP reply, ACL, load balancing ECMP hoặc NAT có thể khác theo probe, cần thử **cùng đích, cùng giao thức/cổng và nhiều lần**, rồi đối chiếu bảng route trên hop đáng nghi. Trong mạng có ECMP theo flow, các probe có thể đi các nhánh khác nhau nếu 5-tuple thay đổi; nếu công cụ hỗ trợ và có quyền, thử phương án probe ổn định flow.

Dấu hiệu từ capture:

- Ghi **IP source/destination, protocol, flow, IP ID khi hữu ích, TTL, thời điểm** và interface bắt.
- Nếu có capture ở R1 và R2, ghép các gói thuộc cùng flow và xem TTL giảm qua các chặng.
- Nếu nghi vòng sau NAT/tunnel, đối chiếu mapping IP/port hoặc outer/inner headers theo cấu trúc hệ thống.

Khi sửa, phải khắc phục cấu hình hoặc nguồn route gây chu trình (ví dụ static route lỗi, thiếu route cụ thể, hội tụ định tuyến chưa ổn định). Không “xử lý” bằng cách tăng TTL, vì việc đó chỉ cho phép gói đi lâu hơn trước khi bị loại.

## 6. Vùng mạng chồng lấn: khi một IP có hai ý nghĩa

**Overlapping network** thường gặp khi hai bên thiết kế độc lập cùng dùng địa chỉ riêng RFC 1918, ví dụ văn phòng và đối tác đều dùng `10.20.30.0/24`. Khi ghép mạng qua VPN hoặc định tuyến liên vùng, cùng một IP có thể đại diện cho **hai thiết bị khác nhau**.

Ví dụ:

```text
Văn phòng:
  LAN trực tiếp: 10.20.30.0/24 trên eth0
  Laptop:        10.20.30.40/24

Mạng đối tác qua VPN:
  Phạm vi lớn:   10.20.0.0/16 qua tun0
  Máy cần truy cập: 10.20.30.90

Route trên laptop:
  10.20.30.0/24 dev eth0
  10.20.0.0/16  dev tun0
```

Đích `10.20.30.90` khớp cả hai nhưng `/24` cụ thể hơn `/16`; host thường cố ARP trên **LAN văn phòng**, dù người dùng muốn tới máy `10.20.30.90` ở đối tác. Trong trường hợp có thiết bị LAN cùng IP, kết nối thậm chí có thể tới **nhầm thiết bị**, nguy hiểm hơn timeout đơn thuần.

### 6.1. Dấu hiệu chồng lấn cần điều tra

- VPN báo connected, một số subnet phía đối tác truy cập được nhưng **một prefix** lại timeout hoặc đi LAN.
- `ip route get`/ `Find-NetRoute` chọn interface khác mong đợi vì route on-link cụ thể hơn.
- Hai site công bố trùng `10.x.x.x` hoặc phạm vi NAT/overlay trùng nhau, nhất là sau sáp nhập/hợp tác.
- Route advertisement nhận được và connected prefix cùng khớp một đích.
- Địa chỉ BGP/OSPF được quảng bá có tổng hợp rộng, trong khi một subnet cụ thể đang tồn tại nội bộ theo đường khác.
- Một số IP trùng nhau trong các VRF/tunnel riêng và chỉ lỗi sau khi route-leaking hoặc NAT được thay đổi.

### 6.2. Prefix chồng lấn có thể hoàn toàn hợp lệ

Ví dụ một router quảng bá `10.0.0.0/8` lên core và học các prefix `10.20.0.0/16`, `10.20.30.0/24` chi tiết là **phân cấp routing thông thường**. Vấn đề xuất hiện khi route được chọn không phục vụ đích mong muốn hoặc hai miền địa chỉ dùng **trùng cùng IP** mà không có cơ chế cô lập.

Các giải pháp kiến trúc tùy hệ thống có thể là quy hoạch lại địa chỉ, NAT hai chiều có kiểm soát, VRF riêng, dịch địa chỉ qua VPN, proxy/L7 gateway hoặc định tuyến theo chính sách được thiết kế. Đây là thay đổi hệ thống cần phối hợp chủ sở hữu mạng, bảo mật và ứng dụng; bài chẩn đoán yêu cầu **xác minh trước**, không đề xuất xóa route hay đổi IP ngay.

### 6.3. Kiểm tra ở cả hai chiều và sau NAT

Có thể client gửi IP tới đúng NAT gateway nhưng backend nhận source/destination đã dịch. Khi chẩn đoán, ghi lại:

1. IP đích **ứng dụng yêu cầu** và hostname đã phân giải.
2. IP đích/source **trước NAT** tại client/VPN.
3. IP đích/source **sau NAT** mà firewall/server thấy.
4. Route cho từng địa chỉ ở mỗi routing domain/VRF.
5. Các subnet local và remote được phép quảng bá, tránh suy luận từ một bảng route.

Nếu IP nguồn và đích được dịch, route chiều về phải phù hợp với **địa chỉ sau dịch mà endpoint hoặc gateway đang nhìn thấy**; chỉ kiểm tra route ngược về IP ban đầu có thể đưa ra kết luận sai.

## 7. Kiểm tra tuyến hiệu lực trên Linux

Thực hiện phép kiểm tra tại **máy và network namespace của ứng dụng đang gặp lỗi**. Thay các IP/interface ví dụ bằng dữ liệu thật. Lệnh dưới đây chỉ đọc trạng thái (trừ khi môi trường có công cụ hoặc wrapper tùy biến).

### 7.1. Thu thập interface, IP, route và rule

```bash
# Địa chỉ và trạng thái interface; xem cả VLAN/VPN/bridge nếu có.
ip -br link
ip -br -4 address

# Bảng main thường thấy và default route.
ip -4 route show table main
ip -4 route show default

# Các policy rule lựa chọn bảng định tuyến.
ip -4 rule show

# Liệt kê route trong mọi bảng có thể đọc được.
ip -4 route show table all

# Xem IPv6 nếu dịch vụ có địa chỉ AAAA.
ip -6 route show
ip -6 rule show
```

Không nên chỉ nhìn `ip route show` mà bỏ qua `ip rule`: ứng dụng có thể vào **bảng khác** do source, mark, VRF hoặc chính sách. Nhiều interface có thể có default route; đừng tự kết luận metric thấp nhất luôn là route được dùng cho mọi đích.

### 7.2. Hỏi kernel tuyến dùng cho đúng đích

```bash
# Tra route tới đúng địa chỉ đích tại thời điểm thử.
ip -4 route get 203.0.113.50

# Nếu cần xem trường hợp gói có địa chỉ nguồn cụ thể:
ip -4 route get 203.0.113.50 from 192.0.2.10

# Ví dụ địa chỉ IPv6.
ip -6 route get 2001:db8:30::50

# Neighbor/ARP khi đi qua Ethernet IPv4.
ip -4 neigh show

# Theo dõi thay đổi route nếu nghi VPN/DHCP/controller vừa thêm hoặc rút tuyến.
ip monitor route
```

Ví dụ kết quả giả định:

```text
$ ip -4 route get 203.0.113.50
203.0.113.50 via 192.0.2.1 dev eth0 src 192.0.2.10
```

Đây là **quyết định dự kiến của kernel** trong ngữ cảnh tra cứu. Nó cho biết gateway `192.0.2.1`, interface `eth0`, source IP dự kiến `192.0.2.10`; **không chứng minh** gói đã tới B. Một flow dùng socket đã bind source/interface, policy mark hay namespace khác có thể chọn đường khác kết quả tra cứu mặc định.

Nếu câu lệnh báo lỗi không có route, ghi nguyên văn error, timestamp và IP đích. Nếu trả gateway hợp lệ nhưng kết nối vẫn lỗi, tiếp tục kiểm tra ARP/NDP, packet capture, firewall và chặng tiếp theo.

### 7.3. Kiểm tra từ đúng namespace hoặc VRF

Docker/container/Kubernetes có route và source IP riêng. Khi ứng dụng chạy trong container, kiểm tra bằng công cụ có sẵn trong **container/namespace thực**, kết hợp host/node và thiết bị mạng. Không tự lấy kết quả `ip route get` của host làm đại diện cho pod.

Trong môi trường VRF, cần dùng công cụ/nền tảng theo VRF thực sự chứa traffic. Chỉ đọc main routing table có thể sai hoàn toàn. Khi không có quyền đọc bảng route ở thành phần trung gian, báo cáo rõ **điểm đang thiếu bằng chứng**, rồi chuyển việc kiểm tra cho chủ sở hữu thiết bị.

## 8. Windows và macOS: thu dữ liệu tương đương

### 8.1. Windows PowerShell

```powershell
# Interface, IP và gateway.
Get-NetIPConfiguration

# Tất cả route IPv4; nhận diện DestinationPrefix, NextHop, RouteMetric.
Get-NetRoute -AddressFamily IPv4

# Default route có thể xuất hiện ở nhiều interface.
Get-NetRoute -AddressFamily IPv4 -DestinationPrefix '0.0.0.0/0'

# Metric interface, kết hợp với route metric khi phân tích ưu tiên.
Get-NetIPInterface -AddressFamily IPv4 |
  Format-Table InterfaceAlias, InterfaceIndex, InterfaceMetric -AutoSize

# Phép tra route tốt nhất tới đích theo Windows.
Find-NetRoute -RemoteIPAddress 203.0.113.50

# Xem bảng định tuyến theo tiện ích truyền thống.
route print -4

# Chẩn đoán tuyến và kết nối cổng dịch vụ.
tracert -d 203.0.113.50
Test-NetConnection 203.0.113.50 -Port 443 -InformationLevel Detailed
```

`Find-NetRoute` giúp nhìn route/source được chọn cho đích trong ngữ cảnh phù hợp. Windows có thể có route trong VPN, Hyper-V và nhiều adapter; ghi **InterfaceIndex, InterfaceAlias, NextHop và metric**. Kết quả `Test-NetConnection` TCP 443 thành công chỉ chứng minh kết nối TCP tại thời điểm thử, chưa xác minh TLS/HTTP.

### 8.2. macOS

```bash
# Xem interface và IPv4.
ifconfig

# Bảng route IPv4.
netstat -rn -f inet

# Route hiệu lực tới IP đích.
route -n get 203.0.113.50

# Traceroute và ARP/neighbor IPv4 khi phù hợp.
traceroute -n 203.0.113.50
arp -an
```

Trong macOS, tên như `en0`, `en1` và `utunX` thường xuất hiện; VPN có thể đổi route theo phiên. Cú pháp route và tên trường khác nhau giữa các phiên bản, nên lưu nguyên output có timestamp. Nếu ứng dụng có proxy, lưu ý đường đi của `curl` và trình duyệt có thể khác nhau, dù trên cùng máy.

## 9. Chọn công cụ đo và diễn giải giới hạn

| Công cụ / nguồn | Giúp trả lời | Chưa được kết luận |
|---|---|---|
| `ip route get`, `Find-NetRoute`, `route -n get` | Host dự kiến chọn route/next hop/interface nào? | Router trung gian có chuyển được, hoặc server đã nhận gói? |
| Bảng route trên router/VRF | Thiết bị đã học/cài route ra sao? | Gói qua ACL, neighbor, FIB và đường về có thành công không? |
| `ip neigh`, `Get-NetNeighbor` | Next hop IPv4/IPv6 có neighbor entry trạng thái nào? | TCP/TLS/HTTP tới endpoint khỏe không? |
| `ping` | Có ICMP Echo Reply, RTT và tỷ lệ phản hồi nào? | Nếu không trả lời thì route chắc chắn sai, hoặc HTTPS chắc chắn lỗi? |
| `traceroute`/`tracert` | Các hop nào trả lời probe TTL/Hop Limit theo đường quan sát? | Hop `*` hỏng; kết quả probe đồng nhất với mọi TCP flow? |
| `mtr` | Thống kê probe trên từng hop trong một thời gian | Packet loss ở hop trung gian chắc chắn là loss truyền qua; router có thể giới hạn ICMP |
| `tcpdump`/Wireshark/`tshark` | Gói thực sự xuất hiện tại interface nào, TTL/ports, ICMP lỗi nào? | Một capture duy nhất chỉ ra chặng làm rơi gói không được quan sát |
| Firewall/VPN/route-controller log | Accept/deny, NAT, route update, tunnel/peer trạng thái ra sao? | Toàn bộ đường đi nếu thiếu log từ bên còn lại |
| `curl -v`, ứng dụng/log backend | Có DNS/TCP/TLS/HTTP outcome và latency nào? | Mọi lỗi HTTP 5xx là lỗi định tuyến |

### 9.1. Kiểm tra bằng phép thử đúng giao thức

```bash
# Linux: thử TCP tới IP/port dự kiến.
nc -vz -w 3 203.0.113.50 443

# Kiểm tra HTTPS theo hostname, có kết nối và TLS/HTTP chi tiết.
curl -v --connect-timeout 3 --max-time 10 https://api.example.com/

# Cố định IP đích nhưng giữ HTTP Host và TLS SNI của hostname khi cần đối chứng.
curl -v --resolve api.example.com:443:203.0.113.50 \
  https://api.example.com/
```

Nếu HTTPS đi qua proxy, `curl` có thể kết nối tới **proxy** thay vì IP của origin; cần đọc biến môi trường proxy, cấu hình ứng dụng và log trước khi diễn giải route tới origin. Nếu DNS trả nhiều A/AAAA, mỗi lượt có thể chọn IP khác; khi so sánh route, cố định IP trong phép thử một cách có kiểm soát.

### 9.2. Bắt gói ở hai đầu khi nghi route sai hoặc mất chiều về

```bash
# Chạy trước khi tái hiện lỗi, trên interface thực sự liên quan.
sudo tcpdump -ni eth0 -tttt \
  '(host 203.0.113.50 and tcp port 443) or icmp'

# Nếu cần ghi PCAP để đọc kỹ bằng Wireshark/tshark:
sudo tcpdump -ni eth0 -s 0 -w route-issue.pcap \
  '(host 203.0.113.50 and tcp port 443) or icmp'
```

Phần `icmp` được để rộng có chủ đích nhằm giữ cả thông báo **Time Exceeded/Unreachable từ router trung gian**, vốn mang IP nguồn khác IP server. Bắt ngắn và lọc tiếp khi đọc file; nếu kiểm tra IPv6 phải xét `icmp6`/ICMPv6 tương ứng. Nếu có NAT hoặc tunnel, bộ lọc tại phía bên kia có thể phải dùng **IP/port đã dịch hoặc outer tunnel** tương ứng. Tránh kết luận “gói bị chặn” chỉ vì không thấy gói ở điểm bắt có filter sai.

Nếu A thấy SYN đi, B thấy SYN đến và phát SYN-ACK nhưng A không thấy SYN-ACK, ưu tiên điều tra **chiều về** và các thiết bị trung gian. Nếu B không thấy SYN, cần chứng minh capture tại B đặt đúng interface, thời điểm, policy và địa chỉ sau NAT rồi mới xác định chặng nghi vấn.

**An toàn dữ liệu:** PCAP có thể chứa IP nội bộ, token hoặc dữ liệu ứng dụng chưa mã hóa; giới hạn thời gian, bộ lọc và quyền lưu trữ. Không chia sẻ capture thô rộng rãi nếu chưa loại bỏ thông tin nhạy cảm.

## 10. Quy trình điều tra theo từng bước

### Bước 1 — Xác định triệu chứng, phạm vi và điểm đo

Ghi ai lỗi (một máy, subnet, VLAN, site, VPN), IP/hostname nào, port/protocol, thời điểm, tần suất và đối chứng. Một mô tả tốt:

> Từ máy A trong VLAN 20, TCP tới `203.0.113.50:443` timeout 8/10 lần lúc 09:00–09:10; từ máy B ở VLAN 30 cùng đích/cổng thì thành công. DNS từ hai máy trả cùng IP. VPN trên A đang bật.

Đây vẫn chỉ là triệu chứng; chưa khẳng định lỗi router.

### Bước 2 — Tách DNS khỏi IP đích thực

Xác nhận IP đã phân giải và IP thực sự được client chọn. Cùng hostname có thể trả nhiều địa chỉ tùy thời điểm, vị trí, IPv4/IPv6, cache hoặc load balancing. Khi so sánh route, dùng **cùng IP đích** và ghi rõ giao thức/cổng.

### Bước 3 — Tra route tại máy nguồn

Ghi route hiệu lực, source IP, next hop, interface và routing table/VRF. Nếu thiếu route, kiểm tra default route hoặc rule tương ứng. Nếu chọn sai đường, so sánh các prefix khớp, route động/tĩnh và policy. Nếu route trông đúng, kiểm tra neighbor và gói rời interface.

### Bước 4 — Theo vết từng hop và cả chiều về

Dùng traceroute có nhận thức về giới hạn; phối hợp route/FIB của router ở các chặng, firewall/NAT/VPN log và capture ở ít nhất hai điểm nếu cần. Kiểm tra route từ server về địa chỉ nguồn **sau NAT**. Nếu xuất hiện hop lặp, đối chiếu hai router và TTL/Hop Limit để xác minh vòng lặp.

### Bước 5 — Kiểm tra prefix overlap và khác biệt giữa nguồn

Đối chiếu local subnet, remote subnet, các route cụ thể hơn, VRF, policy và NAT. Một lỗi chỉ xuất hiện khi bật VPN có thể là chồng lấn địa chỉ hoặc route thay đổi. Đừng coi mọi prefix chồng lấn là lỗi nếu thiết kế đang dùng phân cấp tuyến hợp lệ.

### Bước 6 — Ghi giả thuyết cùng mức tin cậy

Ví dụ “Tuyến `10.50.8.0/24` đang khiến A chọn Ethernet, khác đường VPN thiết kế. Đây là bằng chứng route lookup; chưa xác minh máy B và router trung gian có cùng kết quả”. Mỗi giả thuyết cần một phép thử để **xác nhận hoặc bác bỏ**.

### Bước 7 — Khắc phục có kiểm soát và đo lại

Sau khi chủ sở hữu hệ thống xác nhận đúng tuyến/cơ chế, chỉ sửa mục tiêu đã được xác minh. Ghi lại cấu hình trước/sau và đường quay lui, xác định tác động lên các nguồn/đích khác. Đo lại **cùng nguồn, cùng IP đích, giao thức/cổng và thời gian đủ dài**. Kiểm tra cả route lookup, TCP/TLS/HTTP và log để xác nhận sự cố thật sự biến mất.

## 11. Năm tình huống thực hành

### Tình huống A — Thiếu default route ở client

**Triệu chứng:** Máy Linux A có `192.0.2.10/24`. Ping máy cùng subnet được, nhưng không kết nối `203.0.113.50:443`.

**Dữ kiện giả định:**

```text
$ ip -4 route show
192.0.2.0/24 dev eth0 proto kernel scope link src 192.0.2.10

$ ip -4 route get 203.0.113.50
RTNETLINK answers: Network is unreachable
```

**Kết luận theo bằng chứng:** Trong bảng/ngữ cảnh đang xét, host thiếu route tới `203.0.113.50`; kết nối cùng subnet vẫn có thể hoạt động. Cần đối chiếu thiết kế gateway, DHCP lease, policy routing và nguồn cấp route. **Không kết luận** website hoặc firewall phía server đang hỏng.

**Sau khi xử lý:** Xác nhận route tới đích xuất hiện, next hop reachable, TCP tới 443 hoàn thành và dịch vụ trả phản hồi đúng mong đợi. Không tự thêm default gateway không được phê duyệt chỉ dựa vào phép thử này.

### Tình huống B — Tuyến cụ thể hơn đẩy traffic khỏi VPN

**Triệu chứng:** VPN đã connected; `10.50.8.25` không truy cập được nhưng `10.50.9.25` hoạt động.

**Bảng route giả định:**

```text
10.50.0.0/16  via 10.40.0.1 dev tun0  metric 50
10.50.8.0/24  via 192.0.2.1 dev eth0 metric 200
default       via 192.0.2.1 dev eth0 metric 100
```

**Phân tích:** `10.50.8.25` khớp tuyến `/24` và đi Ethernet; `10.50.9.25` không khớp `/24` nên đi VPN qua `/16`. Đối chiếu thời điểm route `/24` được cài (DHCP, VPN client, thao tác quản trị, script), xem nó có đúng thiết kế hay không.

**Phép thử xác nhận:** `ip -4 route get` cho hai IP, trạng thái interface, packet capture trên `eth0`/`tun0` và kết quả TCP. Kết luận “tuyến sai” chỉ khi đường Ethernet đó trái với route được thiết kế cho subnet `10.50.8.0/24`.

### Tình huống C — Vòng lặp giữa hai router

**Triệu chứng:** Một mạng mới `203.0.113.0/24` không tới được; traceroute cùng một đích lặp hai hop khi có phản hồi ICMP.

**Dữ liệu cấu hình giả định:**

```text
R1: 203.0.113.0/24 -> next hop R2
R2: 203.0.113.0/24 -> next hop R1
Không có tuyến cụ thể hơn hoặc connected route đang hoạt động tới đích.
```

**Phân tích:** Hai thiết bị có thể đang tạo vòng, gói quay lại router trước và TTL giảm. Muốn kết luận cần kiểm tra R1/R2 trong **đúng VRF/routing table**, xem route đã cài vào forwarding, rồi đối chiếu packet capture/ICMP Time Exceeded và traceroute theo thời gian. Traceroute thiếu vài hop hoặc một địa chỉ xuất hiện hai lần đơn lẻ chưa chắc là vòng.

**Sau xử lý:** Cấu hình/nguồn route được sửa theo thiết kế, traceroute không còn lặp, end-to-end TCP/TLS/HTTP hoạt động; theo dõi thêm hội tụ nếu đây là mạng dùng giao thức định tuyến động.

### Tình huống D — LAN và VPN có subnet chồng lấn

**Triệu chứng:** Máy A ở LAN `10.20.30.0/24` muốn truy cập server đối tác `10.20.30.90` qua VPN. VPN quảng bá `10.20.0.0/16`.

**Dữ liệu:**

```text
10.20.30.0/24 dev eth0
10.20.0.0/16  dev tun0
```

**Kết luận:** Đích `10.20.30.90` khớp local `/24` cụ thể hơn, vì thế route lookup có thể cho thấy máy thử gửi gói ra LAN và phát ARP cho IP đó, **không đi VPN**. Đây là bằng chứng va chạm không gian địa chỉ ở bài toán kết nối hai miền.

**Hướng xử lý kỹ thuật:** Ghi rõ hai bên có thiết bị sử dụng cùng IP hay chỉ có prefix trùng; làm việc với chủ mạng để thiết kế NAT, route/VRF hoặc quy hoạch địa chỉ phù hợp. Không xóa on-link route hoặc tự chuyển một IP trùng sang VPN vì có thể làm hỏng truy cập tài nguyên LAN.

### Tình huống E — Chiều đi đến nơi, chiều về sai hoặc bị chặn

**Triệu chứng:** A gửi TCP SYN tới B; packet capture tại B thấy SYN đến nhưng A timeout.

**Phép đo có mục tiêu:**

1. Capture ở A và B trong cùng khoảng thời gian, ghi IP/port trước và sau NAT.
2. Ở B, tìm SYN-ACK hoặc RST được tạo ra hay không.
3. Tra route trên B tới **địa chỉ nguồn mà B thực sự thấy**; kiểm tra gateway, firewall/ACL, VRF và NAT chiều về.
4. Nếu B gửi SYN-ACK nhưng A không nhận, chia đường thành các đoạn có thể đo và đối chiếu log tại firewall hoặc gateway.
5. Nếu B không tạo SYN-ACK, kiểm tra listener, kernel/firewall và ứng dụng của B trước khi quy lỗi route.

**Kết luận đúng mức:** Có bằng chứng kết nối không hoàn thành và cần kiểm tra đường trở về. **Không nói chắc thiếu route** nếu chưa thấy route lookup hoặc log drop tương ứng.

## 12. Bẫy phân tích thường gặp

### 12.1. Dựa vào ping và traceroute quá mức

ICMP Echo có thể bị chặn hoặc giới hạn tốc độ. Traceroute thường dùng UDP/ICMP/TCP probe, có thể khác gói ứng dụng về port, policy và ECMP. Hop `*` không tự chứng minh hop chết; tỷ lệ trả lời ICMP thấp ở router trung gian không chắc nghĩa lưu lượng **đi qua** router bị mất tương ứng.

Khi điều tra ứng dụng HTTPS, phải đo cả TCP 443, TLS và HTTP trên đúng hostname/IP; một số dịch vụ dùng HTTP/3/QUIC trên UDP 443 nên cần kiểm tra cả đường UDP khi liên quan.

### 12.2. Không tính đến chiều về, NAT và firewall stateful

Một route từ A tới B có thể đúng nhưng SYN-ACK đi qua firewall khác, thiếu NAT tương ứng hoặc bị stateful firewall loại. Cần xem cả hai chiều, conntrack/session log và source/destination mà từng thiết bị nhìn thấy. Đừng coi mọi TCP timeout là thiếu route hoặc vòng lặp.

### 12.3. Nhầm “route hiển thị” với “route đang dùng”

Một route trong bảng main có thể bị policy routing, VRF, application binding hoặc mạng container làm khác đi. Route được học bởi BGP/OSPF có thể chưa được cài forwarding như dự tính; ECMP có thể phân phối các flow khác nhau theo hash. Hãy tra đúng nguồn/đích, port/protocol khi các chính sách áp dụng ở lớp cao hơn.

### 12.4. Thấy prefix chồng lấn và xóa nhầm route hợp lệ

Trong mạng có tổng hợp tuyến, cùng lúc có `10.0.0.0/8`, `10.20.0.0/16` và `10.20.30.0/24` có thể là bình thường. Vấn đề là **đường được chọn cho IP cần truy cập**, không phải sự chồng nhau trên giấy.

### 12.5. Bỏ qua IPv6

Máy có IPv4 default route tốt nhưng IPv6 default route sai hoặc thiếu, khiến một số hostname có AAAA thất bại. IPv6 dùng **Hop Limit** thay TTL và Neighbor Discovery thay ARP; dùng `ip -6 route get`, `ip -6 neigh`, `traceroute -6` nếu công cụ hỗ trợ, rồi so sánh các phép thử IPv4/IPv6.

### 12.6. Không ghi bối cảnh thời gian

VPN reconnect, DHCP renewal, giao thức định tuyến đang hội tụ, link failover và controller thay đổi route có thể làm sự cố xuất hiện ngắt quãng. Một bản route chụp sau khi lỗi biến mất không chứng minh route **lúc lỗi**. Hãy ghi timestamp/múi giờ và, khi cần, theo dõi route update/log để có bằng chứng tại thời điểm xảy ra.

## 13. Mẫu báo cáo định tuyến có thể tái hiện

Ví dụ giả định để chuyển cho nhóm mạng:

```text
Sự cố          : Máy A không truy cập được 10.50.8.25:443 khi VPN bật
Thời điểm      : 2026-12-08 09:00–09:10 ICT (UTC+07:00) [ví dụ]
Phạm vi        : Chỉ máy/nhóm có route cụ thể 10.50.8.0/24
Nguồn thử      : 192.0.2.10, host Linux, app chạy trên host
Đích           : 10.50.8.25:443 (IP xác nhận từ kết quả DNS)
Route dự kiến  : 10.50.0.0/16 qua tun0, next hop 10.40.0.1
Route quan sát : 10.50.8.0/24 qua eth0, next hop 192.0.2.1
Bằng chứng     : ip route get chọn eth0; TCP 443 timeout; ghi timestamp
Đối chứng      : 10.50.9.25 qua tun0 hoạt động; máy B route khác hoạt động
Giả thuyết     : Route cụ thể hơn làm traffic tới 10.50.8.25 đi sai đường
Chưa xác nhận  : Route /24 do ai/cơ chế nào tạo; đường về có vấn đề khác không
Bước tiếp      : Kiểm tra nguồn tạo route /24 và thiết kế VPN split tunnel
Sau khi sửa    : Đo route, TCP/TLS/HTTP lại từ A; đối chiếu log ở VPN/đích
```

Ghi rõ **điểm đo và mức độ chắc chắn**. Nếu không có quyền vào router R2 hay log firewall, báo cáo phần thiếu đó; không thay bằng phỏng đoán. Log và PCAP có thể chứa địa chỉ nội bộ hoặc thông tin nhạy cảm, cần lưu trong hệ thống được kiểm soát và chia sẻ theo phạm vi cần thiết.

## 14. Bài tập tự kiểm tra

### Bài tập 1 — Route nào được ưu tiên?

Cho bảng route (không có policy/VRF khác):

```text
10.60.0.0/16   via 10.40.0.1 dev tun0  metric 20
10.60.8.0/24   via 192.0.2.1 dev eth0 metric 100
0.0.0.0/0      via 192.0.2.1 dev eth0 metric 10
```

Hỏi: `10.60.8.22`, `10.60.9.22` và `203.0.113.22` sẽ dùng route nào?

**Đáp án:** `10.60.8.22` dùng `/24` qua eth0; `10.60.9.22` dùng `/16` qua tun0; `203.0.113.22` dùng default qua eth0. Metric không làm `/0` thắng một route cụ thể hơn trong giả định này.

### Bài tập 2 — Thiếu route ở đâu?

A có default route tới R1, R1 biết route tới mạng B, nhưng R2 tiếp theo không có route tới mạng B. A gọi TCP đến B bị timeout. Bạn cần thu dữ liệu nào để phân biệt thiếu route ở R2 với firewall chặn tại R2?

**Gợi ý:** Route/FIB trên R2 cho đúng VRF/destination, trạng thái next hop, log policy drop/ICMP và packet capture trước/sau R2; kiểm tra cả chiều về và gói thực sự tới R2 chưa.

### Bài tập 3 — Có chắc là vòng lặp không?

Traceroute tới một IP hiển thị hop 4 và hop 6 cùng một địa chỉ, các hop khác có dấu `*`. Hãy đưa ra ít nhất ba kiểm tra trước khi tuyên bố có routing loop.

**Gợi ý:** Chạy lại probe ổn định flow, so sánh ICMP/TCP probe, tra route trên hop nghi vấn trong đúng VRF, bắt gói/TTL ở nhiều điểm, xem ECMP/NAT/tunnel; một IP lặp một lần không đủ chứng minh.

### Bài tập 4 — Chồng lấn LAN và VPN

Máy A có route `10.20.30.0/24 dev eth0`, VPN quảng bá `10.20.0.0/16 dev tun0`. Bạn cần tới server phía đối tác `10.20.30.90`. Hãy giải thích nguyên nhân traffic có thể không đi VPN và nêu hai loại thông tin cần đối chiếu trước khi đề xuất giải pháp.

**Đáp án:** Route on-link `/24` cụ thể hơn `/16`, nên host ưu tiên eth0. Cần đối chiếu phạm vi địa chỉ thực ở hai bên, route/policy/VRF, NAT và thiết kế kết nối; có thể cần thay đổi quy hoạch/NAT/VRF do chủ sở hữu hệ thống quyết định.

### Bài tập 5 — Chiều đi tốt nhưng TCP vẫn timeout

Packet capture trên server B thấy SYN từ A đến, và B phát SYN-ACK; A không nhận. Route từ A tới B vẫn đúng. Hãy chọn những hướng kiểm tra ưu tiên.

**Gợi ý:** Route phía B tới địa chỉ nguồn mà B thấy, firewall stateful/NAT ở chiều về, asymmetric routing, capture gần hai phía gateway và chính sách ACL; không mặc định DNS hoặc route trên A là nguyên nhân.

### Bài tập 6 — So sánh IPv4 và IPv6

Một hostname có cả A/AAAA; ứng dụng lúc thành công lúc thất bại. Bạn cần ghi những phép đo nào để xác định do route IPv6, DNS, TCP/TLS hay load balancing?

**Gợi ý:** IP mà client chọn ở từng lượt, route lookup cho A và AAAA, source IP, giao thức và cổng, kết quả `curl -4`/`curl -6` (nếu công cụ hỗ trợ), DNS answer, thời điểm và log máy chủ. Giữ điều kiện thử nhất quán để so sánh.

---

**Điểm cần nhớ:** Muốn phát hiện tuyến thiếu, tuyến sai, tuyến vòng và vùng mạng chồng lấn, hãy luôn trả lời: **“Gói đi từ đâu, tới đúng IP nào, trong bảng/VRF nào, qua next hop và interface nào, có đến được các chặng trung gian và quay lại được không?”**. Bảng route là điểm khởi đầu, còn bằng chứng quyết định đến từ phép tra tuyến đúng ngữ cảnh, quan sát gói tin, log và kiểm tra hai chiều. Khi đã phân biệt được lỗi định tuyến với lỗi DNS, TCP, TLS và HTTP, việc khắc phục mới có cơ sở và có thể xác minh.

