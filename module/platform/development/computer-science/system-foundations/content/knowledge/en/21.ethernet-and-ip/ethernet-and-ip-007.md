# Chuyển tiếp gói và định tuyến: phân biệt mặt phẳng dữ liệu, điều khiển

Trong một mạng IP, hai công việc thường diễn ra đồng thời nhưng có mục đích khác nhau. **Định tuyến (routing)** tìm đường đi đến các mạng đích và quyết định tuyến nào nên được sử dụng. **Chuyển tiếp gói (forwarding)** xử lý từng packet đến, tra cứu thông tin đã được cài đặt và gửi packet ra giao diện hoặc next hop phù hợp. Hai công việc này tương ứng chủ yếu với **control plane (mặt phẳng điều khiển)** và **data plane (mặt phẳng dữ liệu)**.

Control plane học topology, trao đổi thông tin định tuyến, tính toán đường đi và xây dựng trạng thái forwarding. Data plane dùng trạng thái đó để xử lý packet với tốc độ cao. Một router có thể vẫn chuyển tiếp packet bằng các tuyến đã cài dù tiến trình định tuyến tạm thời gặp sự cố; ngược lại, control plane có thể hoạt động nhưng packet vẫn không đi được nếu data plane, giao diện, hàng đợi hoặc đường truyền bị lỗi.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt routing và forwarding, control plane và data plane.
- Giải thích vai trò của management plane và cách nó cấu hình hai mặt phẳng còn lại.
- Mô tả cách control plane học tuyến, chọn đường và tạo RIB/FIB.
- Theo dõi pipeline xử lý packet từ ingress đến egress.
- Giải thích longest-prefix match, next-hop resolution và adjacency.
- Phân biệt packet được chuyển tiếp với packet dành cho chính router.
- Mô tả cách CPU, ASIC, TCAM, switching fabric và hàng đợi tham gia forwarding.
- Giải thích ECMP, ACL, QoS và các hành động forwarding phổ biến.
- Phân tích tác động khi control plane hoặc data plane gặp lỗi.
- Giải thích cách SDN tách logic điều khiển khỏi thiết bị chuyển tiếp.
- Dùng công cụ Linux để quan sát route, neighbor, interface, queue và packet.

## 1. Routing và forwarding giải quyết hai câu hỏi khác nhau

Giả sử Host A gửi packet đến Server B qua hai router. Mạng cần biết đường đến prefix chứa Server B; sau đó mỗi router cần xử lý từng packet và gửi nó sang hop kế tiếp.

- **Routing:** “Có những đường nào đến mạng đích, và đường nào được chọn?”
- **Forwarding:** “Với packet đang đến có địa chỉ đích này, phải gửi ra đâu ngay bây giờ?”

Ở lớp Ethernet, switch cũng có data plane: nó tra bảng MAC/FDB theo VLAN và địa chỉ MAC đích để chuyển frame trong miền lớp 2. Router lớp 3 tra FIB theo địa chỉ IP đích để chuyển packet giữa các mạng. Một thiết bị switch lớp 3 có thể thực hiện cả hai loại lookup; cần xác định packet đang được bridge hay route.

```mermaid
flowchart LR
    A[Host A] --> R1[Router R1]
    R1 --> R2[Router R2]
    R2 --> B[Server B]
    CP[Control plane<br/>học tuyến, chọn đường] --> R1
    CP --> R2
    DP[Data plane<br/>tra FIB và chuyển packet] -.-> R1
    DP -.-> R2
```

Sơ đồ cho thấy control plane tạo và cập nhật trạng thái mà data plane sử dụng. Trong một thiết bị router truyền thống, control plane thường chạy trên CPU của router còn data plane có thể chạy trên ASIC hoặc phần cứng forwarding chuyên dụng. Trong hệ SDN, logic điều khiển có thể nằm ở controller riêng và lập trình các switch/router qua giao diện điều khiển.

### Ví dụ đơn giản

Router R1 có tuyến đến `10.40.0.0/16` qua next hop `192.0.2.2` trên `eth1`. Control plane đã học tuyến này và cài kết quả vào FIB. Khi packet có địa chỉ đích `10.40.2.15` đến, data plane tra FIB, chọn `eth1` và adjacency tương ứng, đóng frame mới rồi gửi packet đi.

Data plane không cần chạy lại OSPF hoặc BGP cho từng packet. Các giao thức định tuyến cập nhật trạng thái khi topology hoặc chính sách thay đổi; forwarding dùng trạng thái đã được chuẩn bị để xử lý từng packet.

## 2. Ba mặt phẳng: data, control và management

Mô hình thường gặp phân chia chức năng thành ba mặt phẳng:

| Mặt phẳng | Nhiệm vụ | Ví dụ hoạt động |
|---|---|---|
| Data plane | Xử lý và chuyển tiếp packet/frame | Tra FIB, rewrite header lớp 2, áp ACL, xếp hàng egress |
| Control plane | Tính toán trạng thái mạng và quyết định tuyến | Chạy OSPF/BGP, chọn best path, cập nhật RIB/FIB |
| Management plane | Cho quản trị viên cấu hình, giám sát và vận hành thiết bị | CLI, SSH, NETCONF, REST API, telemetry, SNMP |

Management plane cung cấp giao diện để con người hoặc hệ thống tự động thay đổi cấu hình, xem trạng thái và thu thập số liệu. Control plane dùng cấu hình và thông tin nhận được để tính trạng thái mạng. Data plane thực thi hành động trên packet.

Ví dụ: quản trị viên thêm một static route qua CLI (management plane); hệ điều hành/router cài route vào bảng định tuyến và FIB (control plane hoặc cơ chế cấu hình tương ứng); packet đến prefix đó được chuyển qua giao diện đã chọn (data plane).

Các mặt phẳng là cách phân loại chức năng. Chúng không nhất thiết tương ứng với ba thiết bị vật lý riêng. Một router có thể chạy cả ba trên cùng thiết bị nhưng dùng CPU, ASIC, bộ nhớ và giao diện quản trị khác nhau.

## 3. Control plane: học tuyến và xây dựng trạng thái định tuyến

Control plane thu thập thông tin về các mạng có thể đến được. Nguồn thông tin có thể là:

- **Connected routes:** sinh ra từ địa chỉ và trạng thái của interface.
- **Static routes:** do quản trị viên hoặc hệ thống quản lý cấu hình khai báo.
- **Dynamic routing protocols:** OSPF, IS-IS, BGP, RIP và các giao thức khác.
- **Policy:** route preference, route maps, prefix filters, VRF và các điều kiện chọn đường.

### Routing protocol làm gì?

Giao thức định tuyến trao đổi thông tin để router xây dựng hiểu biết về topology và khả năng đến các prefix.

- **OSPF/IS-IS:** giao thức IGP thường dùng trong một autonomous system; router trao đổi thông tin topology hoặc trạng thái liên kết và tính đường theo thuật toán tương ứng.
- **BGP:** giao thức định tuyến dùng để trao đổi route giữa các autonomous system qua eBGP và phân phối route bên trong một AS qua iBGP; lựa chọn đường dựa trên thuộc tính và chính sách như AS_PATH, LOCAL_PREF, MED và các quy tắc khác.
- **RIP:** giao thức vector khoảng cách dùng hop count làm metric trong mô hình cơ bản.

Giao thức định tuyến không chuyển packet ứng dụng thay cho data plane. Nó trao đổi thông tin control protocol để control plane có thể tính và cập nhật tuyến.

### Best path và chính sách

Một prefix có thể được học từ nhiều nguồn hoặc qua nhiều next hop. Control plane áp dụng quy tắc ưu tiên của nền tảng và giao thức để chọn tuyến phù hợp. Kết quả còn phụ thuộc cấu hình, metric, administrative distance/route preference và policy.

Lưu ý: best-path selection trong control plane và longest-prefix match trong forwarding là hai bước khác nhau. Best-path selection chọn tuyến ứng viên cho một prefix; forwarding chọn prefix khớp cụ thể nhất với địa chỉ đích trong bảng tra cứu được áp dụng.

### Hội tụ và cập nhật FIB

Khi một link down hoặc một route mới được học, control plane cần phát hiện thay đổi, trao đổi thông tin với router liên quan, tính lại đường đi và cập nhật RIB. Sau đó kết quả được cài vào FIB/kernel hoặc phần cứng forwarding. Khoảng thời gian từ lúc topology thay đổi đến khi các thiết bị dùng được đường mới gọi là **convergence time**.

Trong thời gian hội tụ, một số router có thể đã cập nhật FIB trong khi router khác vẫn dùng đường cũ. Packet có thể bị drop tạm thời, đi vòng hoặc gặp đường không đối xứng. Cơ chế như fast reroute, BFD, graceful restart và tối ưu timer có thể giảm thời gian gián đoạn, nhưng hiệu quả phụ thuộc giao thức, topology và thiết bị.

## 4. RIB và FIB

Hai cấu trúc quan trọng nối control plane với data plane là RIB và FIB.

### RIB — Routing Information Base

RIB là cơ sở dữ liệu logic về các tuyến mà router biết. Nó có thể chứa nhiều tuyến ứng viên cho cùng một prefix, kèm thông tin như:

- Prefix đích và prefix length.
- Next hop và giao diện dự kiến.
- Nguồn tuyến: connected, static, OSPF, BGP...
- Metric, route preference và thuộc tính của giao thức.
- Trạng thái hợp lệ và thông tin phục vụ lựa chọn best path.

RIB chủ yếu phục vụ control plane tính toán và quản lý tuyến. Một tuyến có trong cơ sở dữ liệu ứng viên không nhất thiết được sử dụng để chuyển packet.

### FIB — Forwarding Information Base

FIB là cấu trúc được tối ưu cho tra cứu forwarding. Nó chứa kết quả cần thiết để data plane quyết định hành động cho packet, thường gồm:

- Prefix hoặc cấu trúc tra cứu tương đương.
- Next hop đã được phân giải hoặc thông tin để chọn adjacency.
- Giao diện ra.
- Hành động như forward, drop, punt hoặc chuyển đến một xử lý đặc biệt.

FIB thường được cài vào phần cứng forwarding hoặc cấu trúc tra cứu nhanh trong kernel. Không phải mọi route trong RIB đều có mặt trong FIB: route có thể không được chọn, next hop chưa reachable hoặc tài nguyên phần cứng không đủ.

```mermaid
flowchart TD
    C[Connected routes] --> RIB[RIB]
    S[Static routes] --> RIB
    O[OSPF / IS-IS] --> RIB
    B[BGP] --> RIB
    RIB --> BEST[Best path và policy]
    BEST --> RESOLVE[Phân giải next hop]
    RESOLVE --> FIB[FIB]
    PACKET[Packet đến] --> LOOKUP[Data plane tra FIB]
    FIB --> LOOKUP
    LOOKUP --> ACTION[Forward / drop / punt]
```

### FIB không chỉ là bản sao nguyên trạng của RIB

RIB giữ thông tin phục vụ lựa chọn và quản trị tuyến. FIB được tổ chức theo cách phù hợp với đường xử lý packet, có thể gộp, nén hoặc ánh xạ sang bảng phần cứng. Một số thiết bị duy trì thêm adjacency table, neighbor table hoặc next-hop group riêng để hoàn tất hành động forwarding.

## 5. Data plane: pipeline xử lý một packet

Một packet đi qua router thường trải qua một chuỗi thao tác. Chi tiết cụ thể phụ thuộc kiến trúc thiết bị và tính năng được bật, nhưng pipeline khái quát gồm:

1. **Ingress:** frame đến cổng vào; MAC/PHY nhận tín hiệu và chuyển dữ liệu vào thiết bị.
2. **Parse:** phân tích header Ethernet, VLAN, IP, transport hoặc tunnel cần thiết.
3. **Ingress processing:** kiểm tra lỗi, ACL, phân loại, policing hoặc metadata.
4. **Lookup:** tra FIB theo địa chỉ đích và các trường/policy liên quan.
5. **Resolve action:** chọn next hop, adjacency, interface ra và hành động rewrite.
6. **Switching fabric:** chuyển packet/buffer đến cổng ra hoặc pipeline tương ứng.
7. **Egress processing:** áp QoS, shaping, queue scheduling, ACL hoặc encapsulation cần thiết.
8. **Transmit:** NIC/port gửi frame ra đường truyền.

```mermaid
flowchart TD
    IN[Ingress port nhận frame] --> PARSE[Parse header và phân loại]
    PARSE --> ACL[Ingress ACL / policing]
    ACL --> LOOKUP[Tra FIB: LPM và policy]
    LOOKUP --> DECIDE{Hành động}
    DECIDE -->|Forward| ADJ[Chọn next hop và adjacency]
    DECIDE -->|Drop| DROP[Loại packet và đếm counter]
    DECIDE -->|Punt| CPU[Chuyển CPU/control plane xử lý]
    ADJ --> FABRIC[Switching fabric]
    FABRIC --> QUEUE[Egress queue và QoS]
    QUEUE --> OUT[Transmit qua cổng ra]
```

Không phải packet nào cũng đi qua toàn bộ pipeline theo cùng cách. Packet dành cho chính router có thể được đưa đến local input/control plane; packet cần xử lý đặc biệt có thể được punt lên CPU; packet bị ACL chặn sẽ bị drop trước khi đến cổng ra.

## 6. Longest-prefix match trong data plane

Khi tra FIB IPv4/IPv6 theo địa chỉ đích, router thường chọn tuyến có prefix khớp dài nhất (**Longest Prefix Match — LPM**). Prefix dài hơn mô tả mạng cụ thể hơn.

Ví dụ FIB có:

| Prefix | Next hop |
|---|---|
| `10.0.0.0/8` | R1 |
| `10.20.0.0/16` | R2 |
| `10.20.30.0/24` | R3 |
| `0.0.0.0/0` | R4 |

Packet đến `10.20.30.45` khớp `/8`, `/16` và `/24`; data plane chọn `/24` qua R3. Packet đến `10.20.40.10` khớp `/8` và `/16`; chọn `/16` qua R2. Packet đến `8.8.8.8` chỉ khớp default route `/0`.

LPM là quyết định forwarding trên FIB. Nó khác với việc control plane chọn best path giữa nhiều tuyến cùng prefix. Nếu có nhiều next hop tương đương cho cùng prefix, data plane có thể dùng ECMP để chọn một next hop theo flow hash.

## 7. Next-hop resolution và adjacency

FIB có thể cho biết packet phải đi qua next-hop IP nào. Để gửi frame trên Ethernet, router cần địa chỉ MAC của next hop trên link ra.

- IPv4 dùng **ARP** để tìm MAC tương ứng với IPv4 next hop.
- IPv6 dùng **Neighbor Discovery (NDP)** qua ICMPv6 để tìm địa chỉ lớp liên kết.
- **Adjacency** là thông tin chuyển tiếp lớp liên kết đã được chuẩn bị, chẳng hạn MAC đích, MAC nguồn, VLAN/encapsulation và cổng ra.

Ví dụ tuyến đến `10.40.0.0/16` qua `192.0.2.2` trên `eth1`. Router cần biết cách đến `192.0.2.2`, rồi phân giải MAC của next hop đó trên `eth1`. Router không ARP địa chỉ MAC của server nằm ở mạng xa.

Nếu neighbor chưa được phân giải, packet có thể được giữ tạm, kích hoạt ARP/NDP hoặc bị drop sau khi hết thời gian chờ. Việc phân giải neighbor có thể tạo packet control cần CPU hoặc phần cứng hỗ trợ; không phải mỗi packet dữ liệu đều phải gửi ARP/NDP.

## 8. Router thay đổi gì khi forwarding?

Với forwarding IP thông thường không có NAT:

- Địa chỉ IP nguồn và đích thường được giữ nguyên qua các router.
- Header Ethernet của frame nhận vào được tháo bỏ; frame mới được tạo cho link ra.
- MAC nguồn/đích thay đổi theo từng hop.
- IPv4 TTL giảm ít nhất một đơn vị và header checksum được cập nhật.
- IPv6 Hop Limit giảm; IPv6 không có header checksum.

```text
Host A -> Router R1:
  Ethernet: MAC_A -> MAC_R1_LAN
  IP:       IP_A  -> IP_B

Router R1 -> Router R2:
  Ethernet: MAC_R1_OUT -> MAC_R2_IN
  IP:       IP_A       -> IP_B

Router R2 -> Host B:
  Ethernet: MAC_R2_LAN -> MAC_B
  IP:       IP_A       -> IP_B
```

NAT có thể thay đổi địa chỉ hoặc port; tunnel thêm/bỏ header đóng gói; proxy có thể kết thúc một kết nối rồi tạo kết nối khác; firewall có thể lọc packet và trong một số cấu hình kết hợp NAT. Những thao tác đó là chức năng bổ sung, không phải hành vi bắt buộc của forwarding IP cơ bản.

### MTU và packet quá lớn

Nếu packet lớn hơn MTU của link ra, cách xử lý phụ thuộc phiên bản IP và cờ liên quan:

- IPv4 có thể fragment tại router nếu DF không được đặt; nếu không thể fragment, router có thể gửi ICMP Destination Unreachable — Fragmentation Needed.
- IPv6 router không fragment packet transit. Nếu packet quá lớn, router loại packet và gửi ICMPv6 Packet Too Big để nguồn điều chỉnh kích thước.

Đây là một ví dụ cho thấy data plane không chỉ chọn cổng ra; nó còn thực thi các quy tắc forwarding và xử lý ngoại lệ của giao thức.

## 9. CPU, ASIC, TCAM và switching fabric

Trong router tốc độ cao, xử lý từng packet bằng CPU đa dụng có thể không đáp ứng throughput yêu cầu. Thiết bị thường dùng phần cứng chuyên dụng để xử lý fast path.

### CPU/control processor

CPU thường chạy hệ điều hành mạng, giao thức định tuyến, quản lý cấu hình và các tác vụ điều khiển. Nó cũng có thể xử lý packet đặc biệt được punt lên, ví dụ một số control protocol, packet dành cho chính router hoặc lỗi cần phần mềm xử lý.

### ASIC/NPU

ASIC hoặc Network Processing Unit (NPU) có thể thực hiện các thao tác packet ở tốc độ cao, chẳng hạn parse header, tra bảng, rewrite, ACL, QoS và chuyển qua switching fabric. Cách phân chia chính xác phụ thuộc thiết kế thiết bị.

### TCAM và bảng tra cứu

TCAM (*Ternary Content-Addressable Memory*) hỗ trợ tra cứu theo mẫu bit có thể gồm 0, 1 hoặc “don't care”, hữu ích cho một số loại ACL, policy và prefix lookup. Không phải mọi router đều dùng TCAM cho toàn bộ FIB; có thiết bị dùng SRAM, hash table, trie hoặc kết hợp nhiều cấu trúc.

FIB có giới hạn dung lượng phần cứng. Khi số route, ACL hoặc adjacency vượt khả năng tài nguyên, một số mục có thể không được cài vào fast path, phải dùng xử lý chậm hơn hoặc không được hỗ trợ. Vì vậy dung lượng FIB là một đặc tính vận hành quan trọng.

### Switching fabric

Switching fabric kết nối các cổng vào và ra bên trong thiết bị. Có thể triển khai bằng bus, crossbar hoặc fabric nhiều tầng. Khi nhiều ingress cùng gửi đến một egress, tranh chấp và buffering có thể xảy ra.

## 10. Hàng đợi, QoS và congestion

Ngay cả khi FIB chọn đúng cổng ra, packet vẫn có thể phải chờ trong egress queue. Nếu tốc độ tổng của ingress vượt tốc độ cổng ra, buffer tích lũy và có thể đầy.

- **Queueing:** lưu packet tạm thời trước khi truyền.
- **Scheduling:** quyết định queue nào được phục vụ tiếp theo, ví dụ strict priority hoặc weighted fair queuing.
- **Shaping:** điều tiết tốc độ phát theo profile.
- **Policing:** đo và xử lý traffic vượt ngưỡng, có thể drop hoặc remark.
- **QoS classification/marking:** phân loại traffic và gắn mức ưu tiên.

Forwarding đúng tuyến không bảo đảm packet luôn được chuyển ngay. Queue congestion có thể làm tăng latency, jitter hoặc packet loss. Khi chẩn đoán, cần phân biệt lỗi route với nghẽn cổng ra.

## 11. Control packet, transit packet và punt to CPU

Không phải mọi packet đến router đều là packet cần chuyển tiếp đến mạng khác.

- **Transit packet:** packet có đích nằm phía sau router; data plane tra FIB để forward.
- **Local-destination packet:** packet có địa chỉ đích thuộc chính router; được xử lý ở local stack/control plane tùy loại dịch vụ.
- **Routing/control packet:** ví dụ OSPF Hello hoặc BGP TCP session hướng đến router; thường được đưa đến control plane thay vì forward như traffic transit.
- **Exception packet:** packet cần xử lý đặc biệt, ví dụ TTL/Hop Limit hết hoặc neighbor resolution; có thể được punt lên CPU.

Punt không có nghĩa toàn bộ traffic đi qua CPU. Nếu quá nhiều packet bị punt, CPU có thể quá tải và làm chậm giao thức định tuyến hoặc management. Thiết bị thường có cơ chế rate limit/control-plane policing để bảo vệ CPU.

### Control-plane policing (CoPP)

CoPP giới hạn hoặc phân loại traffic gửi đến control plane. Ví dụ, router có thể giới hạn tốc độ packet ICMP hoặc routing protocol được xử lý bởi CPU. Cấu hình quá chặt có thể làm hỏng giao thức điều khiển; cấu hình quá lỏng có thể để CPU chịu tải lớn khi bị flood.

## 12. ECMP và next-hop group

Nếu control plane cài nhiều đường có cost tương đương đến cùng prefix, FIB có thể chứa nhóm next hop (**ECMP — Equal-Cost Multi-Path**).

Data plane thường dùng hash trên tuple flow, chẳng hạn địa chỉ IP nguồn/đích, port nguồn/đích và protocol, để chọn next hop. Hash per-flow giúp packet của cùng flow thường đi cùng một đường và giảm nguy cơ đảo thứ tự. Thuật toán hash và các trường được dùng tùy thiết bị.

ECMP có thể tăng tổng băng thông và cung cấp đường thay thế. Tuy nhiên, các flow có thể phân bố không đều do hash collision hoặc lưu lượng flow lớn; ECMP không bảo đảm chia tải chính xác từng byte.

## 13. SDN: tách logic điều khiển khỏi thiết bị forwarding

**Software-Defined Networking (SDN)** tổ chức control plane và data plane theo cách tách biệt rõ hơn. Một controller có thể duy trì topology và chính sách ở góc nhìn toàn mạng, rồi cài flow rule hoặc forwarding entry vào switch.

```mermaid
flowchart TD
    APP[Network applications / policy] --> CTRL[SDN Controller]
    CTRL <-->|Northbound API| APP
    CTRL -->|Southbound protocol / API| SW1[Switch 1 data plane]
    CTRL -->|Southbound protocol / API| SW2[Switch 2 data plane]
    SW1 <-->|Data traffic| SW2
```

Trong một số kiến trúc, OpenFlow là giao thức southbound cho phép controller cài flow entry vào switch. Các kiến trúc khác dùng P4Runtime, NETCONF, gNMI hoặc API riêng. “Control plane tập trung” thường là tập trung về logic/chính sách; controller có thể được triển khai thành cụm phân tán để tăng độ sẵn sàng.

### Lợi ích và đánh đổi

- Chính sách có thể được điều phối nhất quán trên nhiều thiết bị.
- Controller có góc nhìn toàn mạng để tối ưu đường đi.
- Data plane có thể đơn giản hơn và tập trung vào thực thi rule.
- Controller hoặc kênh southbound trở thành thành phần cần bảo vệ và dự phòng.
- Khi mất kết nối controller, switch có thể tiếp tục dùng flow/FIB đã cài hoặc hành xử theo chính sách fallback; điều này phụ thuộc nền tảng.

SDN không xóa bỏ nhu cầu forwarding trong switch. Nó thay đổi cách control logic được xây dựng và phân phối.

## 14. Điều gì xảy ra khi một mặt phẳng gặp lỗi?

Control plane và data plane có thể hỏng độc lập ở một mức độ nhất định.

| Tình huống | Ảnh hưởng có thể thấy | Cách điều tra |
|---|---|---|
| Routing daemon dừng, FIB cũ còn hoạt động | Packet vẫn đi theo route cũ; route mới không được học hoặc cập nhật | Kiểm tra process, neighbor adjacency, RIB và log protocol |
| FIB không được cài hoặc bị thiếu entry | RIB có route nhưng packet bị drop/punt hoặc đi sai đường | So sánh RIB với FIB, kiểm tra resource/counter phần cứng |
| Interface/cáp/optic lỗi | Route có thể bị rút khỏi FIB; link down hoặc packet loss | Kiểm tra link state, error counter, optic và neighbor |
| Egress queue đầy | Route đúng nhưng packet drop, latency tăng | Kiểm tra queue, QoS, congestion và interface counter |
| CPU bị flood bởi packet punt | Routing/management phản hồi chậm; data fast path có thể vẫn hoạt động | Kiểm tra CPU, CoPP, punt counter và loại packet |
| Controller SDN mất kết nối | Switch có thể tiếp tục flow cũ nhưng không nhận policy mới | Kiểm tra controller cluster, channel và flow table |

### Control plane failure không nhất thiết làm data plane dừng ngay

Nếu FIB đã được cài trong ASIC, ASIC có thể tiếp tục forward theo entry hiện tại khi routing process hoặc CPU bị lỗi. Nhưng hệ thống không còn cập nhật tuyến khi topology thay đổi. Khi một link hỏng, entry cũ có thể trở nên không hợp lệ hoặc không còn đường thay thế.

Ngược lại, control plane có thể tính được route tốt nhưng data plane không chuyển được packet vì FIB programming thất bại, adjacency chưa có, cổng lỗi hoặc hàng đợi bị nghẽn.

## 15. Ví dụ xuyên suốt: packet qua hai router

Topology minh họa:

```text
Host A                R1                    R2                Server B
192.168.10.20/24      192.168.10.1          10.0.12.2         10.40.2.15/24
                      10.0.12.1/30          10.0.12.2/30      10.40.2.1
```

Giả sử R1 học tuyến `10.40.2.0/24` qua R2 bằng OSPF. Các bước:

1. R1 nhận LSA từ OSPF và cập nhật topology database.
2. OSPF tính đường đến `10.40.2.0/24`; route được đưa vào RIB nếu thắng quy tắc lựa chọn.
3. Next hop `10.0.12.2` được phân giải qua interface transit.
4. Control plane cài prefix, next hop và adjacency vào FIB/forwarding hardware.
5. Host A gửi packet đến `10.40.2.15`; default gateway của host là `192.168.10.1`.
6. R1 tra FIB, chọn route `/24` và gửi packet qua `10.0.12.2`.
7. R2 tra FIB, thấy mạng `10.40.2.0/24` connected, phân giải MAC của Server B rồi gửi frame trên LAN.
8. Server B nhận packet với IP nguồn/đích ban đầu nếu không có NAT.

Trong suốt quá trình, OSPF không cần xử lý lại từng packet. OSPF duy trì thông tin control plane; FIB và phần cứng forwarding xử lý data plane.

## 16. Quan sát control plane và data plane trên Linux

Linux không nhất thiết có ASIC rời như router chuyên dụng; kernel networking stack thực hiện nhiều chức năng forwarding bằng software. Tuy vậy, cách phân biệt control và data plane vẫn hữu ích: route/protocol daemon cập nhật trạng thái định tuyến, kernel FIB tra route cho packet.

### Xem interface và địa chỉ

```bash
ip -br link
ip -br address
ip -s link show dev eth0
```

Kiểm tra interface có UP không, địa chỉ/prefix có đúng không và counter có lỗi/dropped tăng không.

### Xem RIB/kernel routes và policy rules

```bash
ip -4 route show table all
ip -6 route show table all
ip rule show
```

Các lệnh này hiển thị route trong các bảng kernel và rule chọn bảng. Trên máy chạy FRRouting hoặc daemon định tuyến khác, RIB của daemon có thể chứa route ứng viên chưa được cài vào kernel; cần dùng công cụ tương ứng của daemon để so sánh.

### Hỏi kernel về quyết định forwarding

```bash
ip route get 10.40.2.15
ip -6 route get 2001:db8:40::15
```

`ip route get` mô phỏng tra cứu route cho packet có đích chỉ định và cho biết giao diện, next hop hoặc source được chọn. Với policy routing, có thể bổ sung source, mark hoặc interface phù hợp để kiểm tra đúng ngữ cảnh.

### Xem neighbor/adjacency

```bash
ip neigh show
```

Kiểm tra ARP/NDP entry và trạng thái neighbor. Route đúng nhưng neighbor ở trạng thái `INCOMPLETE` hoặc `FAILED` có thể khiến packet không được gửi ra link.

### Xem queue và traffic control

```bash
tc -s qdisc show dev eth0
tc -s class show dev eth0
tc -s filter show dev eth0
```

Các lệnh này hiển thị qdisc, class, filter và counter do traffic control quản lý. Queue drop hoặc backlog có thể chỉ ra nghẽn ở egress/host path thay vì lỗi route.

### Xem firewall và packet

```bash
nft list ruleset
tcpdump -ni eth0
tcpdump -ni eth1
```

`nft list ruleset` đọc ruleset nftables hiện tại. `tcpdump` có thể so sánh packet ở ingress và egress để xác định packet có vào router, có ra interface dự kiến hay bị mất ở giữa. Quyền capture và tên interface phụ thuộc môi trường.

### Kiểm tra forwarding IPv4/IPv6

```bash
sysctl net.ipv4.ip_forward
sysctl net.ipv6.conf.all.forwarding
```

Các giá trị này cho biết kernel có bật forwarding theo họ địa chỉ tương ứng hay không. Đây là thông tin cấu hình, không phải bằng chứng duy nhất rằng toàn bộ data path đang hoạt động; vẫn cần kiểm tra route, firewall, neighbor và interface.

## 17. Quy trình chẩn đoán: route đúng nhưng packet không đến

1. **Xác nhận đường vào:** packet có xuất hiện ở ingress bằng `tcpdump` hoặc counter không?
2. **Kiểm tra trạng thái interface:** link, địa chỉ, MTU, error/drop counter.
3. **Kiểm tra control plane:** route có được học không, protocol neighbor có ổn định không, best path là gì?
4. **Kiểm tra RIB và FIB:** tuyến được chọn có được cài vào forwarding table không?
5. **Kiểm tra lookup:** `ip route get` hoặc công cụ thiết bị cho biết next hop/giao diện nào được chọn?
6. **Kiểm tra adjacency:** ARP/NDP có phân giải được MAC next hop không?
7. **Kiểm tra ACL/firewall:** packet có bị drop bởi policy ở ingress hoặc egress không?
8. **Kiểm tra queue/QoS:** có queue drop, shaping hoặc policing làm mất packet không?
9. **Xác nhận đường ra:** packet có xuất hiện ở egress với MAC/TTL/Hop Limit mong đợi không?
10. **Kiểm tra đường về:** route chiều ngược, NAT và stateful firewall có cho response quay lại không?

Đừng thay đổi route hoặc firewall trước khi xác định vị trí mất packet. Một thay đổi vội có thể làm mất kết nối quản trị hoặc che khuất nguyên nhân gốc.

## 18. Những nhầm lẫn thường gặp

**Coi routing và forwarding là một thao tác.** Routing tính đường; forwarding tra kết quả và xử lý packet.

**Cho rằng router chạy BGP/OSPF cho từng packet.** Giao thức định tuyến cập nhật trạng thái control plane; data plane dùng FIB đã cài.

**Cho rằng RIB và FIB luôn giống nhau.** RIB có thể chứa route ứng viên; FIB chứa kết quả forwarding đã cài và có thể bị giới hạn bởi khả năng phần cứng.

**Cho rằng control plane hỏng là packet lập tức dừng.** Fast path có thể tiếp tục dùng FIB cũ, nhưng không còn cập nhật theo thay đổi topology.

**Cho rằng FIB có route là packet chắc chắn đi được.** Interface, adjacency, ACL, MTU, queue, link và đường về đều có thể gây lỗi.

**Cho rằng mọi packet đến router đều được CPU xử lý.** Transit packet thường được xử lý trên fast path; chỉ local/control/exception traffic mới cần CPU hoặc slow path tùy thiết bị.

**Cho rằng TCAM chứa mọi route trên mọi router.** Thiết kế lookup có thể dùng TCAM, SRAM, trie, hash hoặc kết hợp.

**Cho rằng SDN loại bỏ data plane.** Switch vẫn cần data plane để thực thi flow/forwarding entry; SDN thay đổi cách control logic được tổ chức.

## 19. Bài tập áp dụng

Một router có các route trong RIB:

| Prefix | Nguồn | Next hop | Metric |
|---|---|---|---:|
| `10.0.0.0/8` | OSPF | `192.0.2.1` | 20 |
| `10.20.0.0/16` | OSPF | `192.0.2.2` | 30 |
| `10.20.30.0/24` | Static | `192.0.2.3` | 5 |
| `0.0.0.0/0` | Static | `192.0.2.254` | 1 |

Giả sử các tuyến đều hợp lệ, next hop reachable và được cài vào cùng bảng forwarding. Trả lời:

1. Packet đến `10.20.30.50` dùng prefix nào?
2. Packet đến `10.20.40.50` dùng prefix nào?
3. Vì sao metric 1 của default route không khiến nó thắng route `/24`?
4. Nếu static `/24` có trong RIB nhưng không cài được vào FIB, packet có thể dùng tuyến nào? Cần kiểm tra trạng thái FIB và chính sách của thiết bị để trả lời chính xác.
5. Nếu `ip route get` chọn đúng next hop nhưng neighbor ở trạng thái `FAILED`, cần điều tra mặt phẳng/chức năng nào tiếp theo?

### Gợi ý trả lời

- `10.20.30.50` chọn `10.20.30.0/24` theo LPM.
- `10.20.40.50` chọn `10.20.0.0/16`.
- Metric của các tuyến khác prefix không thay thế quy tắc LPM; default route chỉ là fallback.
- Nếu `/24` không có trong FIB, kết quả thực tế phụ thuộc entry đã cài và loại lỗi; cần đọc FIB/counter, không suy ra chỉ từ RIB.
- Neighbor resolution/adjacency ở data path cần được điều tra: kiểm tra ARP/NDP, VLAN, interface và kết nối lớp 2.

## 20. Checklist vận hành

- Xác định rõ lỗi nằm ở control plane, data plane hay management plane.
- So sánh route ứng viên trong RIB với entry thực tế trong FIB.
- Theo dõi trạng thái routing neighbor, route update và convergence time.
- Kiểm tra FIB/TCAM/adjacency utilization nếu thiết bị cung cấp.
- Theo dõi punt rate và CPU load để phát hiện control-plane overload.
- Theo dõi interface error, queue drop, congestion và QoS counter.
- Kiểm tra MTU, TTL/Hop Limit, ARP/NDP và firewall policy.
- Với SDN, theo dõi controller health, southbound session và flow-table programming.
- Kiểm thử failover để xác nhận data plane cập nhật khi tuyến hoặc link hỏng.
- Lưu cấu hình, trạng thái route và packet capture trước khi thay đổi để có thể đối chiếu.

## Câu hỏi tự kiểm tra

1. Routing khác forwarding ở câu hỏi mà mỗi chức năng giải quyết như thế nào?
2. Control plane và management plane khác nhau ra sao?
3. Vì sao router có thể tiếp tục forward một thời gian sau khi routing daemon dừng?
4. RIB và FIB khác nhau về mục đích và nội dung như thế nào?
5. Kể các bước chính trong pipeline xử lý packet từ ingress đến egress.
6. Longest-prefix match được thực hiện ở đâu và khác best-path selection ra sao?
7. Adjacency cung cấp thông tin gì sau khi FIB chọn next hop?
8. Router thay đổi những trường nào khi chuyển tiếp IPv4 và IPv6 thông thường?
9. Vì sao route đúng vẫn có thể đi kèm packet loss do egress queue?
10. Trong SDN, controller và switch data plane chịu trách nhiệm gì?

### Gợi ý trả lời

- Routing tìm/chọn đường; forwarding xử lý packet cụ thể dựa trên trạng thái đã cài.
- Management plane là giao diện cấu hình/giám sát; control plane tính trạng thái mạng và tuyến.
- ASIC/FIB có thể giữ entry cũ trong khi control process không hoạt động; tuyến cũ chỉ mất hiệu lực khi có thay đổi hoặc bị xóa.
- RIB giữ các tuyến mà control plane biết; FIB tối ưu để data plane tra cứu và chuyển packet.
- Ingress, parse, policy, lookup, next-hop/adjacency, switching fabric, egress queue và transmit.
- LPM chọn prefix khớp dài nhất trong forwarding; best-path chọn tuyến ứng viên cho một prefix trong control plane.
- Adjacency có thông tin lớp liên kết như MAC, VLAN/encapsulation và cổng ra.
- IPv4 giảm TTL và cập nhật header checksum; IPv6 giảm Hop Limit, không có header checksum.
- Queue có thể đầy khi tốc độ vào vượt tốc độ ra, làm packet drop dù route đúng.
- Controller tính/chỉ đạo chính sách; switch data plane thực thi flow và forwarding entry trên packet.

## Ghi nhớ

Routing và forwarding là hai chức năng bổ sung. Control plane học topology, chạy giao thức định tuyến, chọn tuyến và xây dựng RIB/FIB; data plane dùng FIB cùng adjacency để xử lý packet từ ingress đến egress. Management plane cung cấp cách cấu hình và giám sát thiết bị. Trong router tốc độ cao, ASIC/NPU và switching fabric thường xử lý fast path, trong khi CPU đảm nhiệm routing protocol, quản lý và một số packet ngoại lệ. Route đúng vẫn chưa đủ để bảo đảm chuyển tiếp thành công: neighbor, ACL, MTU, queue, link và đường về đều quan trọng. Khi chẩn đoán, hãy tách lỗi control plane khỏi lỗi data plane, so sánh RIB với FIB và theo dõi packet qua từng điểm ingress/egress.
