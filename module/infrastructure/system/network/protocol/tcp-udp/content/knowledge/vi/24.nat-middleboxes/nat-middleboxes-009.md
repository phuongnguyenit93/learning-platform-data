# Bất đối xứng tuyến đường và ảnh hưởng tới thiết bị có trạng thái

Trong mạng IP, packet đi từ A đến B không bắt buộc phải quay về theo đúng tuyến đường ngược lại. Khi đường đi và đường về khác nhau, ta có **asymmetric routing** (định tuyến bất đối xứng). Bản thân TCP và UDP có thể hoạt động qua hai tuyến khác nhau, nhưng firewall stateful, NAT và một số load balancer cần quan sát hoặc duy trì trạng thái của cả hai chiều. Nếu packet chiều về đi qua một thiết bị không có state tương ứng, thiết bị đó có thể drop packet, không áp dụng được NAT ngược hoặc ghi nhận flow sai trạng thái.

Vì vậy, khi chẩn đoán kết nối TCP/UDP bị timeout dù route một chiều có vẻ thông suốt, cần kiểm tra đường đi hai chiều và vị trí của các middlebox. Cần phân biệt lỗi do endpoint/transport với lỗi do thiết bị trung gian chỉ nhìn thấy một nửa flow.

## 1. Asymmetric routing là gì?

Định tuyến bất đối xứng xảy ra khi packet từ A đến B đi qua một tập router/interface khác với packet từ B quay về A.

```text
Đường đi:
Client A ---- Router R1 ---- Firewall F1 ---- Server B

Đường về:
Client A <--- Router R2 <--- Firewall F2 <--- Server B
```

Trong sơ đồ, packet chiều đi qua `F1`, còn packet chiều về qua `F2`. Điều này có thể xuất hiện do:

- Hai phía dùng default gateway hoặc routing policy khác nhau.
- BGP chọn đường đi và đường về theo chính sách hoặc thuộc tính khác nhau.
- ECMP phân phối hai chiều qua các next hop khác nhau.
- Multi-homing, nhiều ISP hoặc nhiều uplink.
- Policy-based routing (PBR) chọn route dựa trên source, destination, mark hoặc interface.
- Failover chuyển một chiều traffic sang router/firewall dự phòng.
- Load balancer hoặc kiến trúc Direct Server Return (DSR) cố ý tạo đường về khác đường đi.

Asymmetry không nhất thiết là lỗi. Router IP chuyển tiếp packet độc lập và không cần lưu trạng thái TCP để định tuyến. Vấn đề xuất hiện khi một thiết bị trung gian áp dụng policy dựa trên trạng thái flow nhưng không nhìn thấy đủ packet để xây dựng hoặc tra cứu trạng thái đó.

## 2. Stateful middlebox cần biết trạng thái của flow

Firewall stateful theo dõi flow để quyết định packet có thuộc kết nối được phép hay không. Với TCP, thiết bị thường quan sát SYN, SYN-ACK, ACK, FIN, RST và các packet dữ liệu để xây dựng trạng thái kết nối. Với UDP, dù giao thức không có handshake, conntrack/firewall vẫn có thể tạo một entry dựa trên tuple và timeout.

Một stateful device thường lưu một phần thông tin như:

- Protocol: TCP, UDP hoặc giao thức khác.
- Source/destination IP và port.
- Hướng packet và trạng thái flow.
- Timeout hoặc thời điểm hoạt động gần nhất.
- NAT mapping nếu thiết bị thực hiện dịch địa chỉ/cổng.
- Zone, interface hoặc policy đã cho phép flow.

Nếu packet chiều đi tạo state trên `F1` nhưng packet chiều về đến `F2`, `F2` có thể không có entry tương ứng. Tùy policy, nó có thể coi packet là `NEW`, `INVALID` hoặc packet không thuộc kết nối hợp lệ và drop.

```mermaid
sequenceDiagram
    participant C as Client
    participant F1 as Stateful firewall F1
    participant S as Server
    participant F2 as Stateful firewall F2
    C->>F1: TCP SYN
    F1->>S: SYN (F1 tạo state)
    S->>F2: SYN-ACK
    Note over F2: Không có state của SYN
    F2--xC: Có thể drop SYN-ACK
    Note over C: SYN được retransmit rồi timeout
```

Nếu cả hai chiều đi qua cùng một firewall hoặc các node firewall chia sẻ state chính xác, flow có thể hoạt động bình thường. Tuy nhiên, state synchronization cần cập nhật kịp thời và nhất quán; chỉ có cùng policy cấu hình không có nghĩa hai node có cùng conntrack state.

## 3. TCP có tự yêu cầu đường về phải đối xứng không?

Không. TCP endpoint có thể gửi dữ liệu và nhận ACK qua các tuyến IP khác nhau. TCP dựa trên sequence number, acknowledgment number và trạng thái connection ở hai đầu, không yêu cầu router phải chọn cùng một đường cho cả hai chiều.

Tuy nhiên, asymmetry có thể ảnh hưởng hiệu năng hoặc khả năng kết nối:

- SYN đi qua firewall A nhưng SYN-ACK về qua firewall B không có state.
- Đường về có độ trễ, loss hoặc MTU khác, làm RTT và retransmission thay đổi.
- ACK đi qua tuyến khác với data; packet capture ở một interface chỉ thấy một chiều.
- Một thiết bị lọc packet có thể drop segment vì không thấy handshake ban đầu.
- Path MTU Discovery có thể hỏng nếu ICMP báo lỗi đi về qua tuyến hoặc thiết bị không được cho phép.

Do đó, không nên kết luận “TCP cần symmetric routing”. TCP cần hai endpoint nhận được packet hợp lệ; yêu cầu đối xứng thường đến từ middlebox có state hoặc policy mạng, không phải quy tắc của TCP.

## 4. NAT làm asymmetry trở nên nhạy cảm hơn

NAT thay đổi địa chỉ IP và có thể thay đổi port. Để packet chiều về được dịch ngược, thiết bị NAT cần mapping tương ứng với flow đã tạo.

Ví dụ client private truy cập server qua firewall/NAT `F1`:

```text
Chiều đi:
Client 10.0.0.10:51000
    -> NAT F1: 203.0.113.5:62001
    -> Server 198.51.100.20:443

Chiều về đúng thiết bị:
Server 198.51.100.20:443
    -> NAT F1: 203.0.113.5:62001
    -> Client 10.0.0.10:51000
```

`F1` biết mapping `203.0.113.5:62001` tương ứng với `10.0.0.10:51000`, nên có thể dịch packet trả về. Nếu chiều về đi qua `F2` không có mapping, `F2` không biết phải dịch destination public về địa chỉ private nào. Packet có thể bị drop hoặc đến sai nơi.

Các giải pháp thường gặp:

- Đảm bảo cả hai chiều của flow đi qua cùng NAT instance.
- Dùng NAT/firewall cluster có state replication phù hợp.
- Điều chỉnh route, PBR hoặc next-hop để giữ đường về qua node sở hữu mapping.
- Thiết kế lại địa chỉ và NAT boundary để tránh hai node độc lập cùng xử lý hai chiều của một flow.

Không thể giải quyết NAT asymmetry chỉ bằng cách cho phép port trên firewall thứ hai. Thiết bị cần mapping chính xác hoặc packet phải quay về node đang sở hữu mapping.

## 5. UDP cũng bị ảnh hưởng bởi stateful firewall và NAT

UDP không có handshake hay trạng thái kết nối ở tầng transport giống TCP, nhưng NAT/firewall vẫn thường theo dõi UDP flow bằng tuple địa chỉ/cổng và timeout. Packet outbound có thể tạo mapping; packet inbound phải khớp mapping hoặc policy cho phép.

Nếu request UDP đi qua NAT `F1` nhưng response quay về `F2` không có mapping, response có thể bị drop hoặc không được dịch đúng. Vì UDP không có ACK/retransmission ở tầng vận chuyển, ứng dụng thường chỉ thấy timeout.

UDP mapping cũng có thể hết hạn khi không có traffic trong một khoảng thời gian. Vì vậy, một ứng dụng UDP chạy lâu qua NAT cần hiểu timeout của thiết bị, keepalive phù hợp nếu cần và cơ chế xử lý response mất. Keepalive không khắc phục được việc hai chiều đi qua hai NAT độc lập không chia sẻ state.

## 6. ECMP và đường đi hai chiều

Equal-Cost Multi-Path (ECMP) cho phép router sử dụng nhiều next hop có cùng cost. Thiết bị thường hash các trường của flow như địa chỉ IP và port để chọn next hop.

Một số điểm cần lưu ý:

- Hash theo flow giúp các packet cùng một chiều của flow thường đi cùng next hop, giữ thứ tự tốt hơn so với phân phối từng packet.
- Hash chiều ngược có thể cho kết quả khác vì source/destination bị đảo; hai chiều không nhất thiết chọn cùng next hop.
- Per-packet load balancing có thể làm packet cùng một flow đi qua các tuyến có độ trễ khác nhau và đến sai thứ tự.
- Thay đổi ECMP member hoặc hash policy có thể làm flow mới hoặc flow đang hoạt động chuyển tuyến.

Nếu middlebox stateful nằm trên một số next hop, ECMP cần được thiết kế để flow hai chiều đến cùng state owner hoặc các node có cơ chế đồng bộ state. Symmetric hashing có thể giúp chọn cùng đường theo cặp chiều, nhưng khả năng và cấu hình phụ thuộc thiết bị; không nên giả định mọi ECMP implementation đều làm điều đó.

## 7. Policy-based routing và multi-homing

PBR có thể chọn route theo source address, destination, firewall mark, incoming interface hoặc các selector khác. Đây là công cụ hữu ích khi server có nhiều uplink hoặc cần tách traffic theo tenant/service.

Lỗi thường gặp là chỉ định route cho chiều đi mà quên chiều về. Ví dụ:

- Server nhận request trên `eth0` từ ISP A.
- Default route lại gửi response qua `eth1` đến ISP B.
- ISP B hoặc firewall upstream không có state, không chấp nhận source address hoặc không có route phù hợp.

Kết quả có thể là packet response rời server nhưng không đến client. Một số mạng dùng strict source validation hoặc anti-spoofing cũng có thể drop packet có source address không phù hợp với interface/route.

Khi dùng PBR, cần kiểm tra cả route lookup theo source và destination, routing table, rule priority và policy trên router/firewall hai đầu. Chỉ nhìn `ip route` của main table có thể bỏ sót rule chọn table khác.

## 8. Reverse path filtering trên Linux

Linux IPv4 có Reverse Path Filtering (`rp_filter`) để kiểm tra source address của packet đến có phù hợp với route ngược hay không. Cơ chế này giúp chống một số dạng source address spoofing, nhưng chế độ strict có thể loại packet hợp lệ trong mạng định tuyến bất đối xứng hoặc multi-homed.

Các giá trị thường gặp:

| Giá trị | Chế độ | Ý nghĩa khái quát |
| ---: | --- | --- |
| `0` | Disabled | Không thực hiện kiểm tra reverse path bằng `rp_filter` |
| `1` | Strict | Route tốt nhất về source phải khớp interface nhận packet |
| `2` | Loose | Source phải reachable qua một interface nào đó; không yêu cầu cùng interface nhận |

Kiểm tra cấu hình:

```bash
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.default.rp_filter
sysctl net.ipv4.conf.eth0.rp_filter
sysctl net.ipv4.conf.eth1.rp_filter
```

Trên Linux, giá trị hiệu lực chịu ảnh hưởng bởi cấu hình `all` và từng interface theo quy tắc kernel; hãy kiểm tra cả hai thay vì chỉ đọc một sysctl. Interface được tạo sau này có thể nhận giá trị từ `default`.

Nếu xác nhận `rp_filter` strict đang drop traffic hợp lệ do thiết kế bất đối xứng, có thể cân nhắc loose mode (`2`) trên interface liên quan và duy trì các biện pháp anti-spoofing phù hợp ở firewall/router. Không nên tắt kiểm tra (`0`) trên toàn máy như một cách thử tùy tiện; cần đánh giá threat model và policy mạng trước khi thay đổi.

## 9. Load balancer, persistence và Direct Server Return

Load balancer stateful có thể lưu mapping giữa client và backend. Nếu request đến node load balancer A nhưng response quay qua node B không có session/persistence state, client có thể không nhận được response hoặc node B xử lý sai flow.

Một số kiến trúc cố ý dùng **Direct Server Return (DSR)**: request đi qua load balancer đến server, nhưng response từ server quay thẳng về client, không đi ngược qua load balancer. Đây là asymmetry có chủ đích và cần thiết kế phù hợp, ví dụ virtual IP trên loopback, điều chỉnh ARP, route và cơ chế bảo toàn source/destination theo mô hình triển khai.

DSR không tương đương với việc vô tình bỏ qua một NAT stateful. Nó hoạt động khi load balancer chỉ cần xử lý chiều request và server có thể gửi response trực tiếp theo thiết kế. Nếu load balancer cần NAT ngược, kiểm tra payload hoặc theo dõi hai chiều, DSR có thể không phù hợp nếu không có cơ chế hỗ trợ.

## 10. State synchronization trong firewall cluster

Một cặp firewall HA có thể chia sẻ hoặc đồng bộ conntrack/session state. Khi flow được tạo trên node active, node standby hoặc node xử lý chiều còn lại cần có state tương ứng để chấp nhận packet.

Các điểm cần kiểm tra:

- State replication có bật cho đúng loại flow và policy không?
- State update có bị trễ hoặc mất trong lúc failover không?
- Hai node có cùng NAT pool, rule, zone và interface mapping không?
- Flow có được pin về cùng node hay có thể đi chéo giữa hai node?
- Khi node chuyển active, state cũ có được giữ đủ lâu không?
- UDP timeout và TCP state timeout có nhất quán giữa các node không?

State sync không tự đảm bảo mọi flow sống sót qua failover. Nếu packet chuyển node trước khi state được đồng bộ, một số kết nối có thể reset hoặc timeout. Cần kiểm thử failover dưới tải và đo tỷ lệ flow bị ảnh hưởng.

## 11. Dấu hiệu nhận biết asymmetric routing

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Client gửi SYN nhưng không nhận SYN-ACK | SYN-ACK đi tuyến khác và bị firewall/NAT không có state drop | Capture trên cả hai firewall và server; kiểm tra conntrack |
| Server thấy request nhưng client timeout | Response rời qua gateway/ISP khác hoặc bị drop ở middlebox | Capture trên server và từng uplink; kiểm tra route chiều về |
| Firewall báo `INVALID` hoặc `no session` | Thiết bị chỉ thấy một chiều hoặc state chưa đồng bộ | Kiểm tra flow tuple, state table, zone và state sync |
| NAT outbound hoạt động nhưng response không về | Reverse packet đến NAT node không có mapping | Kiểm tra NAT translation table và đường return |
| Kết nối lỗi chỉ khi chuyển uplink/failover | Route hoặc state ownership thay đổi giữa phiên | Kiểm tra PBR, ECMP, HA sync và timing failover |
| TCP retransmission tăng dù server đã gửi response | Response có thể mất ở tuyến về; ACK không quay lại | Capture hai đầu và đối chiếu sequence/ACK |
| UDP request thấy ở server nhưng response không đến client | UDP NAT mapping hoặc firewall state không khớp | Capture hai chiều, kiểm tra UDP conntrack timeout/mapping |
| Chỉ một số nguồn hoặc interface bị lỗi | `rp_filter`, anti-spoofing hoặc policy route | Kiểm tra interface ingress, reverse route và policy |

## 12. Quy trình chẩn đoán theo hai chiều

1. Ghi lại flow tuple đầy đủ: protocol, source IP/port và destination IP/port ở từng đoạn trước/sau NAT.
2. Xác định đường đi từ client đến server và đường về từ server đến client; không suy ra đường về chỉ bằng cách đảo sơ đồ logic.
3. Capture đồng thời ở client, server và hai phía của middlebox nếu có thể.
4. Kiểm tra firewall state/conntrack entry trên node nhận packet ở mỗi chiều.
5. Nếu có NAT, đối chiếu translation mapping và xác định node nào sở hữu mapping.
6. Kiểm tra route table, PBR, ECMP next hop, default gateway và policy source validation.
7. Trên Linux, kiểm tra `rp_filter` ở `all`, `default` và interface liên quan.
8. Kiểm tra failover/state synchronization và thời điểm state được tạo so với thời điểm packet đến.
9. Thử một flow mới sau khi điều chỉnh route/state; xác nhận cả TCP handshake hoặc request/response UDP đều đi qua đúng policy.

## 13. Công cụ quan sát trên Linux

Xem route và policy routing:

```bash
# Routing table chính
ip route show

# Tất cả routing table
ip route show table all

# Policy rules
ip rule show

# Route lookup đến địa chỉ nguồn của packet đối tác
ip route get 198.51.100.20
```

Trong mạng có nhiều interface, có thể dùng `ip route get` với source/interface phù hợp để mô phỏng lookup; cú pháp chi tiết phụ thuộc iproute2. Hãy kiểm tra route theo cả hai hướng và đúng routing table được rule chọn.

Bắt packet trên từng interface:

```bash
# Capture trên interface nhận từ client
sudo tcpdump -nn -i eth0 'host 198.51.100.20 and (tcp or udp)'

# Capture trên uplink khác
sudo tcpdump -nn -i eth1 'host 198.51.100.20 and (tcp or udp)'
```

Xem conntrack:

```bash
# Tìm flow theo địa chỉ hoặc port khi có conntrack-tools
sudo conntrack -L

# Theo dõi event conntrack mới/thay đổi
sudo conntrack -E
```

Các lệnh `conntrack` có thể tạo output lớn trên gateway bận; nên lọc theo tuple cụ thể khi điều tra. Với nftables, `nft monitor trace` có thể hỗ trợ theo dõi đường đi qua rule khi đã bật tracing cho packet phù hợp.

## 14. Wireshark và packet capture

Filter hữu ích:

```text
# TCP handshake và kết nối reset
tcp.flags.syn == 1 || tcp.flags.reset == 1

# Retransmission TCP
tcp.analysis.retransmission

# Một flow theo IP
ip.addr == 198.51.100.20

# UDP flow đến cổng dịch vụ
udp.port == 9000

# ICMP errors liên quan đến PMTU hoặc unreachable
icmp.type == 3
```

Để chứng minh asymmetry, cần so sánh capture ở nhiều điểm. Ví dụ:

- Client capture thấy SYN rời máy.
- Server capture thấy SYN đến và gửi SYN-ACK.
- Capture phía ngoài firewall thấy SYN-ACK rời server nhưng capture phía trong firewall không thấy packet đến client.

Chuỗi quan sát này thu hẹp vị trí mất packet về tuyến return hoặc middlebox nằm giữa hai điểm capture. Một capture đơn lẻ thường không đủ để kết luận packet đã bị drop ở thiết bị nào.

Nếu có NAT, tuple ở hai phía middlebox sẽ khác nhau. Cần đối chiếu translation trước khi so sánh packet; không chỉ lọc theo cùng source/destination IP ở mọi interface.

## 15. Những điểm cần nhớ

- Asymmetric routing nghĩa là đường đi và đường về khác nhau; điều này tự thân không vi phạm TCP hoặc UDP.
- Stateful firewall cần state phù hợp cho flow; packet chiều về qua node khác không có state có thể bị drop.
- NAT cần mapping để dịch ngược; hai NAT độc lập không chia sẻ mapping có thể làm response thất lạc.
- UDP cũng chịu ảnh hưởng của stateful firewall/NAT dù UDP không có handshake transport.
- ECMP, PBR, multi-homing và failover có thể tạo đường đi hai chiều khác nhau.
- TCP có thể hoạt động qua hai tuyến khác nhau, nhưng RTT, loss, PMTU và policy middlebox vẫn có thể ảnh hưởng kết nối.
- Linux `rp_filter` strict có thể loại packet hợp lệ trong một số thiết kế bất đối xứng; chỉ điều chỉnh sau khi xác minh và giữ anti-spoofing phù hợp.
- Load balancer DSR là asymmetry có chủ đích, cần thiết kế route/ARP/backend tương ứng.
- Firewall HA cần state synchronization đúng loại flow và kịp thời; cùng policy không đồng nghĩa cùng state.
- Chẩn đoán bằng capture hai chiều, conntrack/NAT state, route lookup, policy rules và log của middlebox.
