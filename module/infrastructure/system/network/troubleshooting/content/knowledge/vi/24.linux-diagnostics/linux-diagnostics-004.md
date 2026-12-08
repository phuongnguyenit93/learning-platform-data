# Kiểm tra bảng láng giềng và lỗi phân giải địa chỉ tầng hai

Một máy chủ Linux phân giải DNS được, có default route và cổng mạng báo **UP**, nhưng mọi kết nối TCP tới hệ thống bên ngoài đều timeout. Lệnh kiểm tra bảng láng giềng cho thấy địa chỉ gateway ở trạng thái **FAILED**. Trên một máy khác, gateway lại hiện **STALE** dù ứng dụng vẫn hoạt động. Nếu chỉ thấy chữ “không REACHABLE” rồi xóa cache hoặc khởi động lại giao diện mạng, người vận hành có thể làm mất bằng chứng và gián đoạn những kết nối đang tốt.

Bài thuộc chương **Chẩn đoán Linux** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là xác định đúng địa chỉ IP mà Linux cần phân giải sang địa chỉ liên kết lớp hai, đọc bảng neighbor cho IPv4/IPv6, kiểm tra ARP hoặc Neighbor Discovery (ND), đối chiếu route, interface, VLAN, bridge, namespace, packet capture và log để khoanh vùng nguyên nhân. Các kiểm tra tầng hai là một phần của quy trình rộng hơn từ DNS, IP, routing đến TCP, TLS và HTTP; chúng **không thay thế** bằng chứng ở những tầng còn lại.

Các tên giao diện **eth0**, **ens192**, **br0**, **vlan120**, các MAC và địa chỉ IP dưới đây đều là **minh họa**. Dải **192.0.2.0/24**, **198.51.100.0/24**, **203.0.113.0/24** và **2001:db8::/32** dành cho tài liệu. Chỉ chạy lệnh đo hoặc bắt gói trên máy, VLAN và mạng được cấp quyền. Những thao tác thay đổi cấu hình được tách riêng khỏi quy trình đọc hiện trạng.

## 1. Kết quả học tập và giới hạn chẩn đoán

Sau bài này, người học có thể:

1. Phân biệt một địa chỉ đích **on-link** với đích **off-link** và xác định next hop mà kernel cần tìm MAC.
2. Diễn giải IPv4 **ARP Request/Reply** và IPv6 **Neighbor Solicitation/Advertisement** từ PCAP.
3. Đọc đúng NUD states: **INCOMPLETE, REACHABLE, STALE, DELAY, PROBE, FAILED**, cùng **PERMANENT** và **NOARP** trong trường hợp đặc thù.
4. Biết khi nào bảng neighbor bị thiếu entry là bình thường, khi nào FAILED có ý nghĩa và khi nào một entry MAC không đúng gây blackhole.
5. Sử dụng lệnh **ip route get**, **ip neigh**, **ip -s link**, **tcpdump**, **ip monitor**, **bridge** và các phép thử giới hạn.
6. Khoanh vùng lỗi do gateway, VLAN/trunk, switch port, bridge, ARP/ND filtering, duplicate IP, proxy ARP/NDP, namespace, VPN hoặc routing.
7. Phân biệt việc phân giải tầng hai thành công với truy cập Internet/TCP/TLS/HTTP thành công.
8. Viết nhận định dựa trên bằng chứng thay vì xóa cache hàng loạt hay sửa bảng route theo suy đoán.

**Phạm vi:** bài tập trung vào Linux Ethernet/VLAN/bridge và IPv6 ND trên mạng local link. Wi-Fi, bonding, EVPN/VXLAN, container/CNI, hypervisor và các NIC đặc thù có thể thay đổi điểm quan sát; khi đó phải xác định đúng topology và quyền đo.

## 2. Vì sao biết địa chỉ IP vẫn chưa gửi được frame Ethernet?

Ở IPv4/IPv6 qua một liên kết Ethernet, kernel trước hết dùng bảng route để chọn **giao diện gửi và next hop IP**. Để đưa packet vào frame Ethernet, host cần **địa chỉ MAC của next hop trên cùng link**.

~~~mermaid
flowchart TD
    A["Ứng dụng gửi tới IP đích"] --> B["Kernel tra bảng route / policy"]
    B --> C{"Đích on-link?"}
    C -->|Có| D["Neighbor target = IP đích"]
    C -->|Không| E["Neighbor target = IP gateway"]
    D --> F["IPv4 ARP / IPv6 NS-NA"]
    E --> F
    F --> G{"Có địa chỉ MAC hợp lệ?"}
    G -->|Có| H["Đóng frame L2 và chuyển trên link"]
    G -->|Chưa| I["INCOMPLETE / probe / FAILED theo trạng thái"]
    H --> J["Router hoặc host nhận packet, tiếp tục IP/TCP/TLS/HTTP"]
~~~

**Chìa khóa:** Với đích ở ngoài subnet, host **không ARP tới IP máy chủ Internet**. Host ARP tới **IPv4 gateway**, hoặc dùng ND để tìm MAC của **IPv6 next hop**, thường mang địa chỉ link-local **fe80::...**.

Ví dụ:

~~~text
Client:   192.0.2.10/24 dev eth0
Gateway:  192.0.2.1 dev eth0
Server:   203.0.113.80:443

Destination IP trong packet: 203.0.113.80
ARP target trên link:       192.0.2.1
Ethernet destination MAC:   MAC của gateway, không phải MAC của server
~~~

Nếu đích là **192.0.2.20/24** trên cùng link, host có thể ARP trực tiếp **192.0.2.20**. Đó là lý do **route lookup phải có trước việc tìm neighbor entry**; xem sai địa chỉ sẽ dẫn tới chẩn đoán sai.

## 3. IPv4 ARP: hỏi ai có địa chỉ IP của next hop?

IPv4 ARP ánh xạ một IPv4 address trên link sang MAC. Trên Ethernet, ARP Request thường là **broadcast FF:FF:FF:FF:FF:FF** trong cùng broadcast domain/VLAN; ARP Reply thường unicast tới người hỏi, nhưng còn có gratuitous ARP và hành vi khác theo triển khai.

~~~mermaid
sequenceDiagram
    participant A as Linux A 192.0.2.10
    participant S as Switch/VLAN120
    participant R as Gateway R 192.0.2.1
    A->>S: ARP Request: Who has 192.0.2.1? Tell 192.0.2.10
    S->>R: Broadcast trong VLAN tương ứng
    R-->>A: ARP Reply: 192.0.2.1 is at 02:00:5e:00:53:01
    Note over A: Cache neighbor 192.0.2.1 → MAC gateway
    A->>R: Ethernet frame có IP destination 203.0.113.80
~~~

Những thông tin nên ghi khi phân tích ARP:

| Trường ARP/Ethernet | Ý nghĩa | Cạm bẫy |
| --- | --- | --- |
| Opcode 1 / 2 | Request / Reply | Không phải tất cả ARP packets đều thuộc request đang đo |
| Sender Protocol Address (SPA) | IPv4 bên phát tuyên bố | Một packet có thể mang thông tin spoofed |
| Sender Hardware Address (SHA) | MAC bên phát tuyên bố | Kiểm tra tính nhất quán với Ethernet source |
| Target Protocol Address (TPA) | IP đang cần tìm | Phải là IP next hop/on-link được tra route |
| Ethernet dst broadcast | Request đến broadcast domain | Broadcast không vượt router L3 thông thường |
| VLAN tag / ingress port | Link thực của packet | Trunk/native VLAN sai có thể làm Request không tới gateway |
| Gratuitous ARP | Thông báo/kiểm tra địa chỉ không chờ query | Dùng xem đổi MAC/IP conflict, không tự kết luận spoofing |

**Có ARP Reply không tự chứng minh Internet route phía sau gateway hoạt động.** Một router có thể trả ARP thành công nhưng thiếu WAN route hoặc bị firewall chặn TCP/443.

## 4. IPv6 Neighbor Discovery thay ARP

IPv6 không dùng ARP. **Neighbor Discovery** dùng ICMPv6:

| Thông điệp | ICMPv6 Type | Chức năng liên quan |
| --- | ---: | --- |
| Router Solicitation (RS) | 133 | Host yêu cầu router quảng bá RA |
| Router Advertisement (RA) | 134 | Thông tin prefix, default router, cấu hình link |
| Neighbor Solicitation (NS) | 135 | Phân giải link-layer address, reachability probe và DAD |
| Neighbor Advertisement (NA) | 136 | Trả lời/điều chỉnh thông tin neighbor |
| Redirect | 137 | Router có thể chỉ next hop phù hợp hơn trên cùng link |

Khi host cần MAC của **fe80::1** trên eth0, nó thường gửi NS đến **solicited-node multicast** tương ứng với địa chỉ đích. Neighbor có thể phản hồi bằng NA cùng tùy chọn link-layer address.

~~~mermaid
sequenceDiagram
    participant A as Linux A 2001:db8:20:1::10
    participant S as Switch/VLAN120
    participant R as Router R fe80::1
    A->>S: NS: Who has fe80::1?
    S->>R: IPv6 solicited-node multicast trên link
    R-->>A: NA: fe80::1 is at 02:00:5e:00:53:01
    Note over A: Neighbor entry fe80::1 → MAC router trên eth0
    A->>R: Frame hướng 2001:db8:100::80 qua MAC router
~~~

**IPv6 Hop Limit 255** là kiểm tra quan trọng cho các thông điệp ND hợp lệ trên link; gói ND nhận với Hop Limit không phù hợp có thể bị loại. Địa chỉ next hop **fe80::1 dev eth0** là bình thường và phải gắn **interface/zone**. Trên hai interface khác nhau có thể thấy cùng một chuỗi fe80::1 mà thực ra là hai láng giềng khác nhau.

### DAD không đồng nghĩa phân giải next hop

**Duplicate Address Detection (DAD)** thường dùng NS với IPv6 source **::** để kiểm tra một địa chỉ host dự định sử dụng có bị trùng không. Khi DAD thất bại, địa chỉ có thể bị đánh dấu **dadfailed**. Đây là vấn đề **địa chỉ của chính host**, khác với **NUD FAILED** của entry gateway. Không dùng cùng một cách sửa cho hai loại.

## 5. Bảng neighbor của Linux là bảng dùng chung cho IPv4 và IPv6

Lệnh **ip neigh** (cũng viết **ip neighbor**) thao tác với neighbor table do kernel quản lý. Đây là tập trạng thái của từng neighbor đối với **giao diện** và **network namespace** cụ thể.

Ví dụ output:

~~~text
192.0.2.1 dev eth0 lladdr 02:00:5e:00:53:01 REACHABLE
192.0.2.20 dev eth0 lladdr 02:00:5e:00:53:20 STALE
192.0.2.55 dev eth0 INCOMPLETE
192.0.2.56 dev eth0 FAILED
fe80::1 dev eth0 lladdr 02:00:5e:00:53:01 router REACHABLE
2001:db8:20:1::20 dev eth0 lladdr 02:00:5e:00:53:20 STALE
~~~

Các dòng là **minh họa**, không bắt buộc một lệnh luôn in cùng thứ tự. Thông tin **dev** quan trọng như địa chỉ IP: entry cho eth0 không đại diện cho cùng địa chỉ trên vlan120 hoặc namespace khác.

### Những lệnh chỉ đọc cơ bản

~~~bash
date -Is
ip -br link
ip -br address
ip -4 route show
ip -6 route show
ip -4 neigh show
ip -6 neigh show
ip neigh show dev eth0
~~~

Để xem entry cụ thể:

~~~bash
ip -4 neigh show to 192.0.2.1 dev eth0
ip -6 neigh show to fe80::1 dev eth0
ip neigh show nud failed
ip neigh show nud incomplete
~~~

Một entry không có trong bảng **không mặc nhiên là lỗi**: neighbor chưa từng được dùng, entry cũ đã bị garbage collection hoặc kernel chưa cần gửi packet tới đó. Cần tra route và phát một phép thử **được phép** rồi quan sát entry/ARP/ND thay đổi.

## 6. Neighbor Unreachability Detection (NUD) và các trạng thái

| Trạng thái | Mô tả gần đúng | Cần hành động ngay? |
| --- | --- | --- |
| **NONE** | Chưa có thông tin/trạng thái xác định | Không tự đồng nghĩa lỗi |
| **INCOMPLETE** | Đang cố phân giải địa chỉ link-layer | Quan sát NS/ARP và timer |
| **REACHABLE** | Có xác nhận neighbor gần đây theo cơ chế stack | Tốt cho L2, chưa xác minh upstream Internet |
| **STALE** | Có địa chỉ MAC nhưng thiếu xác nhận gần đây | **Không phải lỗi**; thường dùng được |
| **DELAY** | Đã sử dụng entry stale, chờ trước khi probe | Có thể là chuyển trạng thái bình thường |
| **PROBE** | Đang gửi probes để kiểm tra reachability | Chờ kết quả; nếu không có phản hồi mới nghi lỗi |
| **FAILED** | Kernel không xác minh/phân giải được neighbor sau các nỗ lực | Đáng điều tra theo đúng interface/flow |
| **NOARP** | Entry/thiết bị dùng cách xử lý đặc thù không theo NUD động | Không áp diễn giải chung cho Ethernet bình thường |
| **PERMANENT** | Entry tĩnh không bị aging theo NUD động | Không bảo đảm MAC luôn đúng hoặc thiết bị còn sống |

~~~mermaid
flowchart LR
    A["Không có entry"] --> B["INCOMPLETE"]
    B -->|"Nhận ARP Reply / NA"| C["REACHABLE"]
    B -->|"Hết nỗ lực"| F["FAILED"]
    C -->|"Hết thời gian xác nhận"| D["STALE"]
    D -->|"Dùng lại entry"| E["DELAY"]
    E -->|"Chưa có xác nhận"| P["PROBE"]
    P -->|"Nhận xác nhận phù hợp"| C
    P -->|"Thăm dò thất bại"| F
    F -->|"Lưu lượng mới và thử lại"| B
~~~

Sơ đồ rút gọn cơ chế NUD; **ARP IPv4 và ND IPv6 có các chi tiết timer/confirmation khác nhau** theo Linux kernel/driver. Một neighbor có thể được xác nhận theo các tín hiệu tầng trên theo chính sách kernel, nên không nhất thiết luôn quan sát được mỗi lần chuyển REACHABLE bằng một NA/ARP Reply mới.

**STALE khác FAILED.** Entry STALE còn MAC cache và có thể gửi frame; nếu có data/ACK xác nhận, kernel có thể coi neighbor reachable mà không cần broadcast ngay. Entry FAILED là bằng chứng kernel không giải/kiểm được neighbor trong chuỗi thử gần đó, nhưng **chưa cho biết switch/router nào gây ra**.

## 7. Route trước, neighbor sau: bắt đầu từ đích thực

Chọn **đúng đích IP của ứng dụng**, đúng source/namespace/VRF/policy. Trên host:

~~~bash
ip -4 route get 203.0.113.80
ip -6 route get 2001:db8:100::80
~~~

Ví dụ IPv4 off-link:

~~~text
203.0.113.80 via 192.0.2.1 dev eth0 src 192.0.2.10
~~~

→ Neighbor cần xem là **192.0.2.1 dev eth0**.

Ví dụ IPv4 on-link:

~~~text
192.0.2.20 dev eth0 src 192.0.2.10
~~~

→ Neighbor cần xem là **192.0.2.20 dev eth0**.

Ví dụ IPv6 off-link:

~~~text
2001:db8:100::80 via fe80::1 dev eth0 src 2001:db8:20:1::10
~~~

→ Neighbor cần xem là **fe80::1 dev eth0**, không phải 2001:db8:100::80.

Một route có thể **onlink** theo cấu hình hoặc policy dù địa chỉ không thuộc prefix mà bạn suy từ netmask; đó là lý do dùng **route lookup thực** thay vì đoán bằng địa chỉ. Nếu ứng dụng bind source address, dùng mark, VRF hay namespace khác, route get ở môi trường default **có thể không phản ánh** flow thật.

## 8. Đọc trạng thái interface trước khi truy ARP/ND

Các lệnh đọc phổ biến:

~~~bash
ip -br link show
ip -d link show dev eth0
ip -s link show dev eth0
ip -4 addr show dev eth0
ip -6 addr show dev eth0
ip -4 route show dev eth0
ip -6 route show dev eth0
~~~

Phân biệt:

- **UP** trong flags thường nói interface được bật về mặt quản trị; **LOWER_UP** gợi ý carrier/lower layer sẵn sàng, không bảo đảm switch VLAN đúng.
- **NO-CARRIER** hoặc RX/TX errors/drops có thể liên quan link, transceiver, duplex hoặc driver.
- IP/prefix length sai làm kernel phân loại on-link/off-link sai; sau đó ARP target có thể khác gateway mong muốn.
- Interface thực có thể là **vlan120**, bond, bridge, tap, veth, tunnel hoặc interface trong namespace; bắt gói ở eth0 sai chỗ sẽ bỏ sót flow.
- Interface counters thường là **tổng hợp**, không tự chứng minh đúng gói của sự cố vừa bị drop.

Chỉ vì interface có RX bytes và link UP **không loại trừ** việc broadcast ARP hoặc solicited-node multicast đang bị lọc ở L2.

## 9. Xem neighbor thay đổi theo thời gian mà không xóa cache

Giữa hai snapshot ngắn:

~~~bash
date -Is
ip -s neigh show dev eth0
ip neigh show nud failed
~~~

Theo dõi sự kiện neighbor trên Linux:

~~~bash
ip monitor neigh dev eth0
~~~

Lệnh **ip monitor** là chế độ xem sự kiện liên tục; chỉ chạy trong cửa sổ điều tra được phép, **Ctrl+C để dừng**. Trên một số bản iproute2, cú pháp filter monitor theo dev có thể khác; nếu không hỗ trợ, dùng **ip monitor neigh** rồi lọc output theo interface bằng cách thủ công.

Ghi thời điểm entry đi từ **INCOMPLETE → FAILED** hoặc **STALE → DELAY → PROBE → REACHABLE/FAILED**. Những state transitions có ích hơn một ảnh chụp duy nhất lúc bình thường. Không chạy **ip neigh flush** chỉ để nhìn trạng thái quay về rỗng: thao tác ấy xóa bằng chứng và kích hoạt một lượng ARP/NS mới khi traffic tiếp tục.

## 10. Bắt ARP bằng tcpdump để thấy câu hỏi và câu trả lời

Trên đúng interface thuộc cùng VLAN/link, với quyền được cấp:

~~~bash
sudo tcpdump -i eth0 -e -nn -tttt -vv -c 60 'arp'
~~~

**-e** hiển thị header Ethernet, hữu ích khi muốn so source/destination MAC; **-nn** không thực hiện phân giải tên; **-tttt** hiển thị timestamp dạng ngày giờ theo môi trường công cụ; **-c 60** giới hạn số packet. Một output minh họa:

~~~text
10:02:01 ARP, Request who-has 192.0.2.1 tell 192.0.2.10
10:02:01 ARP, Reply 192.0.2.1 is-at 02:00:5e:00:53:01
~~~

Nếu cần PCAP để đối chiếu:

~~~bash
sudo tcpdump -i eth0 -e -nn -s 128 -c 100 \
  -w /secure/incident/arp-client.pcap 'arp'
~~~

Đường dẫn chỉ minh họa, phải chuẩn bị thư mục có quyền phù hợp trước. **-s 128** thường đủ cho ARP Ethernet đơn giản nhưng không bảo đảm mọi encapsulation, VLAN tags xếp chồng hay thông tin khác luôn được giữ; ghi giới hạn capture.

| Quan sát | Diễn giải có cơ sở | Chưa thể kết luận |
| --- | --- | --- |
| Host phát ARP Request lặp lại | Kernel đang tìm MAC của target | Gateway chắc đã nhận request |
| Có ARP Reply đúng IP/MAC tại host | Neighbor resolution đã có phản hồi trên link | Internet phía sau gateway hoạt động |
| Không có ARP Request trong capture | Có thể cache đã đủ, filter sai hoặc interface sai | Kernel không hề muốn gửi packet |
| Có Request tại host, vắng tại gateway | Nghi vấn giữa hai điểm đo/L2 | Switch cụ thể đang drop nếu chưa có thêm bằng chứng |
| Gateway phát Reply, host không thấy | Nghi chiều về/filter/port security | Gateway chưa gửi |
| Hai MAC khác nhau Reply cho cùng IP | Có thể duplicate IP, proxy ARP hoặc HA/gratuitous ARP | Chắc chắn có attacker |

**Không ép traffic ARP tới một IP ngoài link**. Chọn đúng next hop từ route lookup. Khi cần quan sát trong cửa sổ sự cố, ghép với một TCP connect hợp lệ tới dịch vụ thật hoặc ping giới hạn theo chính sách; ARP packets có thể không xuất hiện nếu cache còn hợp lệ.

## 11. Phép thử IPv4 bằng arping có giới hạn

Nếu máy có lệnh **arping** tương thích iputils và mục tiêu là IPv4 neighbor **trực tiếp trên cùng link**:

~~~bash
arping -I eth0 -c 3 192.0.2.1
~~~

Tùy bản arping, cú pháp và các cờ có thể khác; cần kiểm tra help của bản được cài. Probe này gửi ARP ở tầng liên kết, không thay TCP connect. Không sử dụng lên địa chỉ Internet off-link hoặc phát hàng loạt qua dải IP khi chưa được phép.

Các trường hợp:

- **ARP reply thành công nhưng ping IP thất bại:** ICMP Echo có thể bị firewall/rate-limit, route tầng trên sai hoặc gateway không cho ping; ARP vẫn chứng minh trả lời L2.
- **ARP reply không đến và IP neighbor FAILED:** cần quan sát Request/Reply ở host, switch, gateway, interface counters và VLAN.
- **Có nhiều ARP replies từ MAC khác nhau:** kiểm tra proxy ARP, virtual IP/VRRP, HA hoặc IP conflict; không tự suy spoofing.
- **arping thành công nhưng TCP/443 timeout:** khoanh tầng sau ARP như route, NAT/firewall, TCP listener, TLS hoặc app.

**Ping IPv4 đến gateway cũng không đồng nghĩa “kiểm tra ARP” độc lập:** ping còn phụ thuộc ICMP policy và host kernel; khi giải thích kết quả phải tách từng tầng.

## 12. Bắt IPv6 NS/NA và thông điệp RA liên quan

Đối với IPv6, capture ICMPv6 trên interface thực:

~~~bash
sudo tcpdump -i eth0 -e -nn -vv -s 0 -c 100 'icmp6'
~~~

Nếu muốn lọc hiển thị trong **Wireshark**:

~~~text
icmpv6.type == 133
icmpv6.type == 134
icmpv6.type == 135
icmpv6.type == 136
icmpv6.type == 2
ipv6.hlim == 255
~~~

Type 135 là **NS**; Type 136 là **NA**; Type 133/134 là **RS/RA**, liên quan học router/default route nhưng không đồng nhất neighbor address resolution; Type 2 là **Packet Too Big**, cần cho PMTUD, không phải ND resolution.

Đọc một NS/NA:

| Trường | Câu hỏi |
| --- | --- |
| IPv6 source/destination | NS từ host nào, multicast/unicast tới đâu? |
| Target Address | Host đang tìm MAC/kiểm tra địa chỉ IPv6 nào? |
| SLLAO/TLLAO | Có tùy chọn MAC nguồn/đích và giá trị gì? |
| IPv6 Hop Limit | Có phù hợp quy tắc ND trên link không? |
| Ethernet source/destination | Packet có đi qua đúng VLAN/interface? |
| NA Solicited/Override flags | Đầu nhận được thông báo theo kiểu gì? |
| Timing | Có NA trả lời NS trước khi NUD thành FAILED không? |

Ví dụ route IPv6:

~~~bash
ip -6 route get 2001:db8:100::80
ip -6 neigh show to fe80::1 dev eth0
ping -6 -n -c 3 -I eth0 fe80::1
~~~

Phép ping là **chủ động** và có thể được lọc bởi router; chỉ dùng khi được cấp quyền. Các bản ping có thể yêu cầu zone ID cú pháp **fe80::1%eth0** hoặc chọn interface bằng **-I eth0**. Một IPv6 address link-local không kèm interface có thể mơ hồ; kiểm tra phiên bản công cụ.

**Đừng chặn toàn bộ ICMPv6** để thử: điều đó có thể phá ND, RA và PMTUD. Firewall IPv6 phải được đánh giá theo loại/code/threat model, không mở rộng hoặc đóng toàn bộ tùy tiện.

## 13. Route sai có thể làm ARP đúng cú pháp nhưng sai mục tiêu

Ví dụ một Linux host có IP **192.0.2.10/24**, gateway đúng **192.0.2.1**, nhưng có route tĩnh ngoài ý muốn:

~~~text
203.0.113.80 dev eth0 scope link
~~~

Lúc ấy kernel có thể xem **203.0.113.80 là on-link** và cố ARP trực tiếp địa chỉ này trên eth0, dù thực tế server ở xa. Kết quả:

~~~text
ip -4 route get 203.0.113.80
→ 203.0.113.80 dev eth0 src 192.0.2.10

ip -4 neigh show
→ 203.0.113.80 dev eth0 INCOMPLETE hoặc FAILED
~~~

**Không kết luận gateway 192.0.2.1 bị lỗi**, vì route hiện tại không dùng gateway ấy. Cần kiểm tra static route, prefix length, policy routing và nguồn cấu hình. Sửa route chỉ sau khi xác minh intended design và có rollback.

Ngược lại, một host có đúng route nhưng router trả ARP rồi thiếu WAN route: neighbor **REACHABLE** và TCP connection vẫn timeout. Neighbor success chỉ xác minh bước phân giải gần nhất.

## 14. Network namespace, container và VRF: cùng địa chỉ nhưng khác bảng

Trên Linux, network namespace có **interfaces, routes và neighbor tables riêng**. Một container/pod dùng veth có thể đi qua bridge, CNI và NAT trước khi tới eth0 của host. Lệnh trên namespace host không nhất thiết quan sát đúng địa chỉ neighbor mà ứng dụng đang dùng.

~~~text
Container namespace
  veth0 (IP trong pod)  →  host veth peer
                             |
                         Linux bridge / CNI
                             |
                         node uplink / VLAN
                             |
                          gateway L2
~~~

Kiểm tra tổng quan **chỉ đọc** trên host được phép:

~~~bash
ip netns list
ip -d link show
ip -4 route show
ip -6 route show
ip neigh show
~~~

Với namespace được biết và được phép truy cập, cú pháp điển hình:

~~~bash
sudo ip netns exec labns ip -4 route get 203.0.113.80
sudo ip netns exec labns ip neigh show
~~~

**labns** chỉ là tên minh họa. Container runtime/Kubernetes không nhất thiết tạo netns có tên trong danh sách ip netns; không suy không có namespace chỉ vì lệnh này trống. Khi cần xem namespace của process, phải theo quy trình quyền của container/orchestrator; không tự vào namespace của workload không được phép.

**VRF/policy routing** cũng làm route và neighbor lookup khác. Một process bind VRF hoặc packet có fwmark có thể không đi route mà lệnh mặc định trả về. Kiểm tra route lookup trong đúng ngữ cảnh flow, đúng source address và rule, rồi mới xác định neighbor target.

## 15. VLAN, bridge và bonding: điểm L2 nằm ở đâu?

Khi host dùng VLAN interface hoặc Linux bridge, **giao diện mang địa chỉ IP** có thể là vlan120/br0 chứ không phải NIC eth0 vật lý:

~~~bash
ip -d link show
bridge link show
bridge vlan show
bridge fdb show
ip -s link show
~~~

| Thành phần | Tác dụng | Dấu hiệu cần kiểm tra |
| --- | --- | --- |
| 802.1Q VLAN interface | Phân tách broadcast domain bằng VLAN ID | VID đúng, trunk allowed VLAN, native VLAN |
| Linux bridge | Chuyển frame trong bridge domain | Port thuộc bridge nào, VLAN filtering, state |
| Bridge forwarding database (FDB) | Học MAC → bridge port | MAC gateway ở port nào, learning/aging |
| Bond/team | Kết hợp hoặc dự phòng NIC | Active slave, LACP/port channel và switch mapping |
| veth/tap | Kết nối namespace/VM | Peer đúng, bridge port, overlay policy |
| Switch port security/DAI | Có thể lọc ARP/MAC bất hợp lệ | Drop counters, binding và trust policy |
| VXLAN/EVPN overlay | L2 qua underlay IP | VNI, VTEP, MAC learning/ARP suppression |

**Bảng neighbor khác FDB**:

- **Neighbor table** trên host ánh xạ **next-hop IP → MAC** theo interface.
- **Bridge FDB** ánh xạ **MAC → bridge port** để chuyển frame.
- FDB có thể học MAC gateway đúng nhưng một IP neighbor vẫn FAILED nếu ARP/ND reply bị lọc trước khi tới host.
- Neighbor có MAC đúng nhưng frame gửi nhầm VLAN/port hoặc MAC aging/overlay issue vẫn có thể khiến TCP fail.

Không chẩn đoán dựa trên một bảng duy nhất. Nếu host phát ARP Request nhưng gateway không nhận, cần xác định broadcast domain và điểm chuyển frame. Nếu gateway nhận và phát Reply nhưng host không thấy, cần phân tích chiều Reply và switch MAC table/port security tương ứng.

## 16. Proxy ARP và Proxy NDP: người trả lời có thể không phải đích thật

**Proxy ARP** cho phép một router/thiết bị trả ARP cho IP của thực thể khác theo policy, khiến host gửi frame qua proxy. **Proxy NDP/NA** tương tự trong một số thiết kế IPv6, nhưng có cơ chế và điều kiện cấu hình riêng.

Ví dụ:

~~~text
Host A hỏi ARP: Who has 192.0.2.20?
Gateway R trả: 192.0.2.20 is-at MAC-R
Host A gửi frame cho MAC-R
R định tuyến packet tới nơi khác nếu policy/route đúng
~~~

Nếu capture thấy ARP Reply từ MAC gateway thay vì MAC của host 192.0.2.20, **chưa chắc là duplicate IP**. Có thể cấu hình proxy ARP theo thiết kế, VPN, router HA hoặc một thiết bị security ở L2. Cần đối chiếu route, owner IP, ARP policy và traffic thực.

Mặt khác, **proxy ARP bị bật sai** có thể làm host tưởng IP ở xa là on-link, khiến traffic đi sai điểm hoặc tạo đường bất đối xứng. Không tắt proxy ARP/NDP ngay khi phát hiện, vì có thể là phần thiết kế hợp lệ.

## 17. Duplicate IP, gratuitous ARP và MAC thay đổi

Khi hai thiết bị cùng dùng một địa chỉ IPv4 trên một broadcast domain, host có thể nhận ARP Replies từ **hai MAC** hoặc neighbor entry thay đổi qua lại. Các dấu hiệu:

~~~text
10:00:01 ARP Reply 192.0.2.20 is-at 02:00:5e:00:53:20
10:00:03 ARP Reply 192.0.2.20 is-at 02:00:5e:00:53:21
Neighbor cache cho 192.0.2.20 đổi MAC trong cửa sổ lỗi
Một số TCP sessions đi tới MAC khác và thất bại
~~~

Tuy nhiên có các ngoại lệ hợp lệ: **VRRP/HSRP-like virtual IP**, failover gateway, MAC move giữa các port, proxy ARP hoặc load-balancer hoạt động theo thiết kế. Cần xác minh inventory, MAC/vendor, switch port, HA event logs và change history.

Trong IPv6, **DAD failure** và **unsolicited NA** có thể liên quan thay đổi chủ sở hữu địa chỉ; còn NUD FAILED của gateway là một câu hỏi khác. Không xóa neighbor cache để “che” duplicate IP; xóa cache chỉ làm Linux học lại một MAC, có thể vô tình chọn bên đang trả lời trước và khiến lỗi chập chờn hơn.

## 18. ARP flux trên host đa giao diện và source address

Một Linux host có hai NIC cùng nối vào các subnet trùng hoặc chồng nhau có thể xuất hiện hành vi **ARP flux**: interface này trả lời ARP cho IP được cấu hình trên interface khác tùy chính sách kernel và topology. Điều này làm switch học MAC hoặc host neighbor cache theo hướng không mong đợi.

Các tham số **chỉ đọc** hỗ trợ điều tra IPv4 ARP behavior:

~~~bash
sysctl net.ipv4.conf.all.arp_ignore
sysctl net.ipv4.conf.all.arp_announce
sysctl net.ipv4.conf.eth0.arp_ignore
sysctl net.ipv4.conf.eth0.arp_announce
sysctl net.ipv4.conf.all.rp_filter
~~~

Các giá trị áp dụng phụ thuộc Linux version, scope all/default/interface và cách kernel kết hợp; không tự suy một sysctl là nguyên nhân gốc. **rp_filter** liên quan reverse path filtering của IP, không phải cơ chế ARP Resolution; có thể làm packet IP bị loại sau khi ARP đã đúng. Khi thấy ARP Reply tới host nhưng TCP vẫn fail, kiểm tra route/source address, reverse path filtering, asymmetric path và firewall.

**Không dùng sysctl -w** để đổi arp_ignore/arp_announce/rp_filter khi chưa hiểu thiết kế multi-homing, HA/anycast, VRF và chính sách thay đổi của hệ thống.

## 19. Khi nào STALE không đáng lo và khi nào FAILED đáng điều tra?

Một lỗi thường gặp là đọc **STALE** như “máy bên kia đã chết”. Thực chất STALE thường là neighbor **có MAC đã học từ trước**, nhưng kernel chưa có xác nhận reachability gần đây. Khi host gửi thêm data, kernel vẫn có thể dùng MAC cache rồi chuyển sang DELAY/PROBE nếu chưa có phản hồi xác nhận.

Ví dụ:

~~~text
T0: 192.0.2.1 dev eth0 lladdr 02:00:5e:00:53:01 REACHABLE
T1: 192.0.2.1 dev eth0 lladdr 02:00:5e:00:53:01 STALE
T2: Host gửi TCP SYN tới 203.0.113.80 qua gateway
T3: 192.0.2.1 dev eth0 lladdr 02:00:5e:00:53:01 DELAY
T4: Host nhận xác nhận theo cơ chế NUD → REACHABLE
T5: TCP connection thành công
~~~

Đó có thể là chuỗi bình thường. Đừng tạo alert chỉ vì tỷ lệ STALE cao. Ngược lại:

~~~text
T0: Neighbor gateway 192.0.2.1 INCOMPLETE
T1: Host phát ARP Request nhiều lần, không nhận Reply
T2: Neighbor 192.0.2.1 FAILED
T3: Các TCP SYN off-link không ra dây dưới dạng frame tới MAC gateway
~~~

Chuỗi này đáng điều tra **khả năng phân giải next hop**, nhưng vẫn chưa cho biết nguyên nhân nằm tại host, VLAN, gateway, switch, ACL hay capture.

**PERMANENT không có nghĩa tốt hơn REACHABLE**: entry tĩnh có thể chứa MAC cũ sau failover và gây lỗi kéo dài. **FAILED không có nghĩa vĩnh viễn**: entry có thể được thử lại ở lần sử dụng sau, tùy kernel/timer và traffic.

## 20. ARP/ND filtering, first-hop security và những bẫy bảo mật

Các công nghệ kiểm soát tầng hai có thể bảo vệ mạng nhưng cũng vô tình làm mất ARP hoặc ND:

| Cơ chế | Có thể ảnh hưởng | Bằng chứng nên thu |
| --- | --- | --- |
| Dynamic ARP Inspection (DAI) | ARP sender IP/MAC không khớp binding; reply bị drop | DAI violation counters, DHCP snooping binding, port trust |
| Port security / MAC limit | Frame từ MAC mới bị loại | Switch violation, interface state, learned MAC |
| VLAN filtering / trunk | ARP broadcast hoặc IPv6 multicast không đến đúng link | Port VLAN membership, trunk allow list, captures hai cổng |
| RA Guard | Router Advertisement bị chặn | Router Lifetime, RA source, RA Guard drop counters |
| ND inspection / IPv6 ACL | NS/NA hoặc các ICMPv6 thiết yếu bị chặn | ICMPv6 Type 135/136, ingress/egress policy |
| Multicast snooping/MLD handling | Solicited-node multicast không đến neighbor | Switch bridge/MLD state, capture tại router và client |
| Host nftables/iptables/ebtables | Frame hoặc packet bị xử lý theo hook/netfilter policy | Rule counters/logs, hook point, device/namespace |
| Overlay ARP suppression | ARP có thể được proxy trong EVPN/VXLAN fabric | EVPN route/MAC-IP binding, VTEP/VRF state |

Nếu thiết bị sử dụng offload/hardware switching, host capture có thể không nhìn thấy mọi frame dù switch counters thể hiện forwarding. Cần biết vị trí sensor. Không lấy một log **DROP ARP/ND** chưa ghép VLAN/port/IP/MAC/time để quy cho flow người dùng.

**Không tắt DAI, RA Guard, firewall hoặc IPv6 ND filtering toàn cục** để “kiểm tra nhanh”. Cần xem cấu hình có chủ ý, rule match và ngoại lệ tối thiểu được phê duyệt; giữ rollback và kết quả đối chứng. Một thay đổi bảo mật có thể ảnh hưởng tất cả máy cùng VLAN.

## 21. Đọc counters để phân biệt link lỗi với neighbor resolution lỗi

Ở Linux host, các lệnh chỉ đọc:

~~~bash
ip -s link show dev eth0
ethtool eth0
ethtool -S eth0
ip neigh show dev eth0
~~~

**ethtool** có thể không được cài và tên/ý nghĩa counters phụ thuộc driver/NIC. Cần snapshot **trước và sau** cửa sổ lỗi, tính delta, đối chiếu với thời điểm app thất bại:

- RX/TX errors hoặc drops tăng có thể gợi vấn đề NIC/driver/queue, nhưng là **counters tổng hợp**, chưa định danh ARP Request nào mất.
- **Carrier down** hoặc interface flapping gợi lỗi link; không mặc định do routing/DNS.
- Broadcast/multicast drops trên switch/bridge có thể giải thích ARP/NS không đến neighbor.
- Host nhận ARP Reply nhưng vẫn FAILED có thể do reply bị drop trong stack, MAC/target mismatch hoặc capture timing; so rule counters/packet fields.
- Nếu ARP/NS/NA ở cả hai phía bình thường và neighbor REACHABLE, ưu tiên điều tra **IP forwarding, firewall, route, TCP và ứng dụng**.

**Không dùng một counter tăng trong cả ngày để định vị lỗi trong 10 giây.** Ghi delta trong thời gian có test và so control case ở một host cùng VLAN hoặc một đích khác.

## 22. Đối chiếu gói ở hai đầu trước khi kết luận vị trí mất

~~~text
Linux client (C1: eth0)
    |
    v
Switch access/trunk hoặc Linux bridge
    |
    v
Gateway/router (C2: VLAN interface)

C1: có phát ARP Request / IPv6 NS đúng target không?
C2: có nhận được Request / NS đó không?
C2: có phát ARP Reply / IPv6 NA không?
C1: có nhận Reply / NA không?
Neighbor table: trạng thái có đổi đúng thời điểm không?
~~~

| C1 client | C2 gateway | Hướng điều tra |
| --- | --- | --- |
| Không thấy Request/NS | Không thấy | Route/cache/filter/source/interface của C1; capture point có phù hợp? |
| Có Request/NS | Không thấy Request/NS | VLAN, bridge, switch port, L2 forwarding, capture miss |
| Có Request/NS | Nhận Request/NS, không phát Reply/NA | Gateway IP/interface, ARP/ND policy, address ownership |
| Có Request/NS | Phát Reply/NA, client không thấy | L2 return path, DAI/port-security/ACL, capture quality |
| Có Request và Reply/NA hai phía | Neighbor REACHABLE | Chuyển sang route, firewall, TCP/TLS/HTTP |

Các kết luận chỉ mạnh khi **filter đúng, điểm capture đúng, không có capture drops đáng kể, thời gian phù hợp và không có proxy/overlay làm đổi góc nhìn**. Không nhất thiết đồng bộ clock tới microsecond để xác định một ARP Request có đến gateway không, nhưng khi so delay một chiều phải biết **clock offset và uncertainty**.

### Cửa sổ thử nghiệm tối thiểu có thể đối chứng

1. Ghi timestamp ISO 8601 có timezone ở client và gateway.
2. Ghi **route lookup** tới IP đích thật, xác định target ARP/ND.
3. Ghi snapshot **ip neigh** trước phép thử.
4. Bắt ARP/ICMPv6 có giới hạn ở hai phía theo quyền truy cập.
5. Phát **một** tác vụ ứng dụng/ICMP probe nhỏ được cấp quyền.
6. Ghi snapshot neighbor sau phép thử, capture packet counts/drops và log policy tương ứng.
7. Đối chứng với một flow thành công trên cùng link hoặc gateway khác.

**Đừng bắt gói theo filter chỉ có host IP server off-link rồi bỏ qua ARP:** ARP target chính là **gateway**, không phải server. Tương tự IPv6 NS target là **fe80:: next hop** trên local link.

## 23. Tình huống A — Mất ARP Reply của default gateway

**Bối cảnh minh họa:** Linux C có 192.0.2.10/24, default via 192.0.2.1 dev eth0, DNS resolver hoạt động từ cache nhưng TCP tới 203.0.113.80 timeout.

~~~text
ip -4 route get 203.0.113.80:
  203.0.113.80 via 192.0.2.1 dev eth0 src 192.0.2.10

ip -4 neigh show to 192.0.2.1 dev eth0:
  192.0.2.1 dev eth0 FAILED

Client PCAP:
  ARP who-has 192.0.2.1 tell 192.0.2.10, nhiều lần
  Không thấy ARP Reply trong thời gian đo
~~~

**Cơ chế trực tiếp hiện quan sát:** client không phân giải được MAC của next hop để gửi frame Ethernet; đây là lỗi **trước TCP handshake**, không phải lỗi TLS chứng thư.

**Cần làm tiếp:** capture gateway xem có nhận request và phát reply không, so VLAN/trunk, switch DAI/port-security, gateway interface và packet capture drops. Không đủ căn cứ nói “switch làm mất ARP” khi chỉ có PCAP client. Nếu gateway không có IP 192.0.2.1 ở VLAN này, xem route/gateway configuration.

## 24. Tình huống B — Sai VLAN trên một cổng switch

**Bối cảnh:** hai laptop cùng cấu hình 192.0.2.0/24. H1 hoạt động; H2 có link UP, route đúng nhưng neighbor gateway FAILED. Capture tại H2 thấy ARP Request liên tục, gateway không thấy Request từ H2.

**Bằng chứng bổ sung:** switch port H2 vào VLAN 121 trong khi gateway 192.0.2.1 ở VLAN 120, hoặc trunk uplink không cho phép VLAN 120. Broadcast ARP bị giới hạn trong broadcast domain nên không tới router.

**Khắc phục có điều kiện:** sau khi inventory và VLAN/trunk policy xác nhận, điều chỉnh đúng cổng hoặc trunk được phê duyệt; đo lại ARP Reply, neighbor state, route và TCP tới ứng dụng. Không ép static neighbor MAC để bỏ qua VLAN sai.

## 25. Tình huống C — IPv6 có RA và global address nhưng gateway ND FAILED

**Bối cảnh:** host có 2001:db8:20:1::10/64 và ::/0 via fe80::1 dev eth0. Nó nhận được RA Type 134 và có DNS AAAA, nhưng không truy cập đích IPv6 off-link.

~~~text
ip -6 route get 2001:db8:100::80:
  2001:db8:100::80 via fe80::1 dev eth0

ip -6 neigh show to fe80::1 dev eth0:
  fe80::1 dev eth0 FAILED

Client capture:
  ICMPv6 NS target fe80::1, không thấy NA phù hợp
~~~

**Cơ chế:** học default router từ RA **khác** với giải địa chỉ link-layer của router qua NS/NA. Host có địa chỉ toàn cục và default route chưa đủ nếu không tìm được MAC của fe80::1. Đối chiếu NS/NA tại router, IPv6 multicast handling, ICMPv6 filter và interface/zone. Không xóa AAAA hoặc thay gateway bằng global IPv6 theo phỏng đoán.

## 26. Tình huống D — Route đánh dấu server ngoài mạng là on-link

**Bối cảnh:** administrator thêm route host 203.0.113.80 dev eth0 scope link, dù server thực nằm ngoài LAN. Linux lập neighbor entry **203.0.113.80 FAILED** thay vì **192.0.2.1**.

**Cơ chế:** route quyết định target ARP sai; router/gateway vẫn có thể trả lời ARP bình thường nếu được hỏi đúng IP nhưng flow này không dùng gateway. Sửa route/prefix **theo intended topology** sau khi xác minh policy; kiểm tra route get và ARP target trước/sau.

Không kết luận “server 203.0.113.80 không trả ARP nên server chết”: một server ngoài link **không có nghĩa vụ** trả lời ARP broadcast từ mạng client.

## 27. Tình huống E — Duplicate IP khiến neighbor MAC thay đổi liên tục

**Bối cảnh:** hai thiết bị cùng nhận 192.0.2.20 trong VLAN. ARP Reply từ hai MAC xuất hiện xen kẽ; Linux cache đổi MAC khi nhận thông tin mới, TCP chập chờn.

**Khoanh vùng:** ghi ARP sender MAC/IP, Ethernet source, switch learned port, DHCP/static inventory và HA/virtual MAC policy. Nếu thiết bị thứ hai thực là proxy ARP hoặc cặp HA được quản trị, hiện tượng hai MAC có thể hợp lệ; cần xác minh cấu hình rồi mới gọi duplicate IP.

**Không khắc phục** bằng permanent ARP entry trên mọi client khi chưa xử lý chủ sở hữu IP: điều đó che xung đột và có thể phá failover hợp lệ.

## 28. Tình huống F — Proxy ARP làm gateway trả lời cho IP ở xa

**Bối cảnh:** một host có route on-link không giống thiết kế ban đầu; ARP Request cho 192.0.2.20 được gateway trả bằng MAC router, không phải MAC thực của máy sở hữu IP ấy.

**Hai giả thuyết:** đây là **proxy ARP hợp lệ** để chuyển tiếp sang nhánh khác, hoặc proxy ARP bị cấu hình sai khiến traffic đi nhầm router.

**Kiểm chứng:** lấy source MAC và interface của Reply, route/ARP policy tại router, inventory IP và kết quả packet forward sau khi host gửi frame. ARP Reply thành công mà TCP vẫn lỗi có thể do route phía sau proxy hoặc return path. Không tắt proxy ARP khi chưa hiểu nhiệm vụ của nó.

## 29. Tình huống G — Container nhìn thấy neighbor khác host

**Bối cảnh:** ứng dụng trong container Linux timeout khi nối backend, nhưng host chạy cùng request thành công. Host eth0 thấy neighbor gateway REACHABLE.

**Điều tra:** container có thể sử dụng veth, CNI overlay và địa chỉ next hop khác:

~~~text
Container namespace: default via 10.244.2.1 dev eth0
Container neighbor: 10.244.2.1 FAILED
Node namespace: default via 192.0.2.1 dev ens192
Node neighbor: 192.0.2.1 REACHABLE
~~~

**Nhận định:** neighbor host REACHABLE **không chứng minh** veth/bridge/virtual gateway của container hoạt động. Cần đo trong namespace của process, xác định peer veth/bridge, CNI policy/ARP suppression, rồi đối chiếu capture từng ranh giới. Container có thể đi qua SNAT; bộ lọc capture server phải tính đến translated tuple.

Không xóa CNI rules hoặc restart toàn bộ node để thử khi chưa chứng minh vùng lỗi.

## 30. Tình huống H — Neighbor STALE nhưng HTTPS bình thường

**Bối cảnh:** Linux C có route default đúng, neighbor gateway ở trạng thái STALE. Người dùng truy cập HTTPS bình thường.

~~~text
192.0.2.1 dev eth0 lladdr 02:00:5e:00:53:01 STALE
curl tới api.example.test trả HTTP 200
Kernel chuyển entry sang DELAY/REACHABLE theo traffic
~~~

**Kết luận:** STALE chỉ nói chưa có xác nhận reachability gần đây; nó **không tự là incident**. Không flush ARP/neighbor cache để biến entry thành REACHABLE. Quan sát actual TCP connectivity và state progression mới quan trọng.

## 31. Tình huống I — MAC tĩnh cũ sau gateway failover

**Bối cảnh:** gateway active chuyển sang thiết bị mới và MAC đã thay, nhưng Linux host vẫn có neighbor entry **PERMANENT** trỏ về MAC cũ. Interface UP, route đúng, TCP tới Internet timeout.

**Cơ chế trực tiếp ứng viên:** host gửi frame cho MAC không còn phục vụ gateway. Cần kiểm tra:

- Entry có được cấu hình tĩnh có chủ ý không?
- Router dùng virtual MAC cố định theo HA/VRRP hay MAC mới?
- Switch FDB còn học MAC cũ ở port nào?
- Gateway mới phát gratuitous ARP/unsolicited NA và host có nhận không?
- Có security policy cản MAC move không?

Nếu xác minh entry tĩnh lỗi, sửa **đúng entry và owner cấu hình** theo change procedure; không flush toàn bộ bảng neighbor hoặc tắt HA.

## 32. Tình huống J — ARP phân giải được, nhưng TCP bị firewall chặn

**Bối cảnh:** host Linux có next hop 192.0.2.1 REACHABLE, ARP Request/Reply đúng MAC, TCP SYN tới 203.0.113.80:443 được phát. Firewall ghi DROP theo policy cho cùng tuple/time.

**Kết luận:** lỗi hiện nằm **sau giai đoạn L2 resolution**, ở firewall/routing/policy theo bằng chứng; không phải lỗi ARP chỉ vì ứng dụng timeout. Nếu firewall phản hồi RST, cần phân biệt REJECT và DROP; nếu RST mang source IP server, không mặc định do server tạo.

**Thao tác đúng:** xác minh intended policy, change history, packet counters, NAT/state và ứng dụng đích; đề xuất rule correction theo phê duyệt. Việc tăng ARP retries, thay gateway MAC hay sửa DNS không giải quyết firewall drop.

## 33. Tình huống K — IPv6 ND tốt nhưng thiếu Router Advertisement mặc định

**Bối cảnh:** một Linux host ping được địa chỉ link-local của router fe80::1; neighbor fe80::1 REACHABLE, nhưng không có route ::/0. Host có địa chỉ global từ cấu hình tĩnh hoặc thông tin prefix cũ.

**Nhận định:** ND **giải MAC/neighbor** có thể vẫn hoạt động khi **không có default router được học từ RA**. Kiểm tra Router Lifetime, chính sách accept_ra, forwarding, RA Guard và các route/policy khác:

~~~bash
ip -6 route show default
ip -6 route show proto ra
sysctl net.ipv6.conf.eth0.accept_ra
sysctl net.ipv6.conf.eth0.forwarding
~~~

Trên Linux, nếu forwarding bật, accept_ra theo mặc định có thể không còn xử lý như ở host. Giá trị accept_ra=2 có ý nghĩa đặc thù khi cần chấp nhận RA dù forwarding được bật, **nhưng thay đổi này chỉ phù hợp khi thiết kế và bảo mật cho phép**. Không thêm static default route chỉ để làm mất triệu chứng mà chưa biết nguyên nhân thiếu RA.

## 34. Phân biệt lỗi tầng hai với DNS, TCP, TLS, HTTP và gRPC

| Triệu chứng | Kiểm tra nhanh | Hướng chính sau khi có bằng chứng |
| --- | --- | --- |
| DNS trả IP đúng nhưng off-link TCP timeout | Route get và neighbor gateway | ARP/ND nếu FAILED; firewall/route nếu REACHABLE |
| Ping cùng subnet thành công, Internet không vào | Neighbor target của default gateway, ::/0 | Gateway route/NAT/policy hoặc ND gateway |
| ARP Reply đúng, server TCP 443 không phản hồi | SYN/ACK ở hai đầu, firewall/conntrack | TCP path và service |
| TCP handshake thành công, TLS certificate error | SNI/SAN/CA/TLS logs | TLS trust/policy, không quy ARP |
| TCP/TLS tốt, HTTP 503/429 | Proxy/backend logs, request ID | App capacity/ACL hoặc upstream |
| HTTP download lớn treo, request nhỏ tốt | TCP SEQ/ACK, rwnd, PMTU ICMP | MTU, receiver backpressure, congestion |
| gRPC deadline nhưng HTTP/2 kết nối sống | Stream/deadline logs, upstream tracing | App/gRPC flow control và backend |
| Chỉ IPv6 lỗi, IPv4 tốt | RA/ND/::/0, IPv6 route/ACL/PTB | IPv6 first hop, route, PMTU |

**Không suy “DNS lỗi” vì IP ngoài Internet không đến được** nếu name resolution đã trả kết quả và route/neighbor mới là vùng lỗi. Ngược lại, ARP REACHABLE cũng không đảm bảo DNS resolver, TCP listener hoặc TLS chain hợp lệ.

### Triệu chứng “Network is unreachable” và “Host is unreachable”

Ứng dụng/Linux có thể báo các lỗi như **ENETUNREACH**, **EHOSTUNREACH**, timeout hoặc immediate connect failure. Chúng hữu ích nhưng phụ thuộc route, neighbor state, socket timing, protocol và kernel. **Không dùng error string đơn lẻ làm bằng chứng** hop nào drop packet. So **route lookup**, neighbor states và PCAP trong đúng thời điểm:

- Không có route phù hợp: thường điều tra **routing** trước ARP/ND.
- Có route qua gateway nhưng FAILED neighbor: điều tra **first-hop resolution**.
- Có route và neighbor hợp lệ nhưng SYN retry: điều tra **L3/L4 path**, firewall hoặc server.
- TCP established, TLS báo lỗi: chuyển sang **TLS/application**.

## 35. Quy trình quyết định theo đúng lớp

~~~mermaid
flowchart TD
    A["Ứng dụng timeout/không kết nối"] --> B["Đọc DNS IP thật và route get theo source/namespace"]
    B --> C{"Có route hợp lệ?"}
    C -->|Không| D["Kiểm tra IP/prefix, policy route, gateway/VRF"]
    C -->|Có| E["Xác định on-link IP hoặc next-hop IP"]
    E --> F["Đọc ip neigh theo đúng dev/namespace"]
    F --> G{"Neighbor state và MAC hợp lý?"}
    G -->|"INCOMPLETE/FAILED"| H["Capture ARP/NS-NA client và gateway"]
    G -->|"REACHABLE/STALE"| I["Kiểm tra frame/forward path, TCP, firewall"]
    H --> J{"Request/NS và Reply/NA đi đến đâu?"}
    J --> K["Khoanh VLAN/bridge, policy, gateway, capture drop"]
    I --> L["So DNS/TCP/TLS/HTTP/gRPC và logs"]
    D --> M["Đối chứng host tốt và cấu hình mong muốn"]
    K --> M
    L --> M
    M --> N["Kết luận cơ chế, root cause nếu đủ chứng cứ"]
    N --> O["Thay đổi được duyệt, rollback và đo lại"]
~~~

**Checklist 12 bước vận hành:**

1. **Xác định phạm vi:** host, VLAN, interface, subnet, namespace, IPv4/IPv6, timestamp, app error và tần suất.
2. **Xác định IP thực:** DNS A/AAAA, URL/hostname, protocol/port, source IP, proxy/VPN.
3. **Đọc interface:** UP/LOWER_UP, carrier, MAC, IP/prefix, VLAN, counters RX/TX/error/drop.
4. **Tra route get:** target on-link hay next hop gateway; đúng interface/source/VRF/policy.
5. **Đọc ip neigh:** entry IP **đúng** trong **dev/namespace đúng**, MAC, flags, trạng thái NUD.
6. **Ghi state transitions:** INCOMPLETE/PROBE/FAILED hay STALE/DELAY/REACHABLE trong thời gian lỗi.
7. **Thu ARP hoặc NS/NA:** request target, reply MAC, VLAN, source/destination, thời điểm.
8. **Đối chiếu hai phía:** host↔gateway, có capture drops/offload/VLAN handling không?
9. **Đọc security/network counters:** DAI, RA Guard, bridge, VLAN/trunk, port security, host firewall.
10. **Loại trừ route/proxy IP conflicts:** prefix/route sai, proxy ARP, duplicate IP, HA MAC move, CNI namespace.
11. **Chuyển tầng sau L2:** TCP handshake/ACK, firewall, DNS resolver, TLS/HTTP/gRPC logs.
12. **Kết luận/khắc phục:** nêu bằng chứng trực tiếp, root cause nếu biết; thay đổi tối thiểu được duyệt và nghiệm thu.

## 36. Thay đổi an toàn và tiêu chí nghiệm thu

| Biện pháp có thể cần | Khi nào xem xét | Rủi ro khi sửa bừa |
| --- | --- | --- |
| Sửa prefix/route | Tra route get cho thấy next hop/on-link sai thiết kế | Mất toàn bộ traffic qua host/VRF |
| Sửa VLAN/trunk/bridge port | Capture/counters xác nhận frame bị lạc domain | Ảnh hưởng mọi endpoint trong VLAN |
| Sửa DAI/ND policy | ARP/NS/NA hợp lệ bị chặn theo rule đúng thời gian | Tăng rủi ro spoofing nếu mở quá rộng |
| Sửa ownership của IP duplicate | Hai thiết bị thực sự dùng cùng IP | Có thể phá HA/virtual IP nếu đoán sai |
| Sửa proxy ARP/NDP | Policy proxy không đúng intended topology | Mất reachability theo thiết kế |
| Sửa static neighbor entry | MAC tĩnh không còn là owner next hop | Mất failover hoặc định tuyến tĩnh dự kiến |
| Sửa CNI/namespace/VRF route | Flow container đi next hop sai | Tác động workload khác trên node |
| Cập nhật firmware/driver/physical link | Có lỗi vật lý/driver được xác minh | Ngắt kết nối, thay đổi behavior network stack |

**Tránh trước khi có chứng cứ:** ip neigh flush all, thay static MAC hàng loạt, tắt IPv6/ARP inspection, sửa default route trực tiếp, đặt interface down/up, restart networking, flush iptables/nftables, tăng số lần ARP probes hoặc restart container hàng loạt. Những cách này có thể làm người dùng đang kết nối bị ngắt và xóa trạng thái cần điều tra.

**Nghiệm thu không dừng ở REACHABLE**. Cần xác minh:

- Route get tới **đích thực** chọn đúng next hop, source và interface.
- ARP Reply hoặc IPv6 NA tới đúng host, neighbor MAC nhất quán và trạng thái không rơi FAILED dưới traffic hợp lệ.
- Có frame forward/return path đúng VLAN, bridge, NAT/VRF nếu thiết kế dùng.
- TCP handshake tới **ứng dụng từng lỗi** thành công; TLS/HTTP/gRPC cho status mong muốn.
- Nếu có HA hoặc nhiều gateway, kiểm tra failover, gratuitous ARP/NA và neighbor refresh theo quy trình.
- Sau sửa, các host cùng nhóm lỗi phục hồi; error rate, latency và logs/counters không tiếp tục xấu.

## 37. Mẫu báo cáo lỗi phân giải láng giềng

~~~text
Incident ID, người điều tra, timestamp ISO 8601 + timezone:
Triệu chứng người dùng, phạm vi host/VLAN/namespace:
Ứng dụng, hostname, A/AAAA, đích IP:port, protocol:
Source IP/MAC, interface/zone, IPv4/IPv6, OS/kernel:
IP/prefix, route get, gateway/next hop thực:
Namespace/VRF/VLAN/bridge/bond/tunnel topology:
Neighbor target IP, dev, lladdr, flags, NUD state:
State transition trước/trong/sau lỗi:
ARP Request/Reply hoặc ICMPv6 NS/NA type/target/MAC:
RA/Router Lifetime/DAD nếu là IPv6:
PCAP C1/C2 điểm bắt, filter, capture drops, time:
Switch port/VLAN/trunk/DAI/RA Guard/ND policy counters:
IP ownership, proxy ARP, HA virtual MAC, duplicate IP:
Link/interface errors, RX/TX, MAC/FDB learning:
TCP SYN/SYN-ACK/RST, TLS/HTTP/gRPC và request ID:
Đối chứng với host tốt và connection cùng subnet:
Giả thuyết, bằng chứng loại trừ, mức chắc chắn:
Cơ chế trực tiếp và root cause nếu đã xác minh:
Thay đổi được phê duyệt, rollback, kết quả nghiệm thu:
Người chịu trách nhiệm theo dõi và phòng ngừa:
~~~

**Mẫu kết luận thận trọng khi chỉ có PCAP client:**

> “Linux C có route mặc định qua 192.0.2.1 trên eth0. Neighbor của gateway chuyển INCOMPLETE→FAILED; capture C thấy ARP Requests tới 192.0.2.1 nhưng không thấy Reply. Đây là bằng chứng C chưa phân giải được MAC gateway. Chưa đủ cơ sở quy lỗi cho switch hoặc gateway; cần capture tại router, kiểm tra VLAN và policy/drop counters.”

**Mẫu kết luận khi đủ hai phía và policy log:**

> “Trong cửa sổ lỗi, C phát ARP Request đúng target qua VLAN 120; switch ingress ghi nhận request. DAI policy trên cổng uplink có violation counter tăng đúng sender IP/MAC, đồng thời router không nhận request. Sau khi kiểm tra capture fidelity, binding và port trust, cơ chế trực tiếp được khoanh ở DAI drop ARP. Nguyên nhân gốc của binding/trust mismatch cần đối chiếu cấu hình và change history.”

## 38. Bài tự luyện và gợi ý đáp án

### Bài 1 — ARP target của một server ở xa

Linux 192.0.2.10/24 có default via 192.0.2.1 dev eth0. Khi kết nối tới 203.0.113.80, máy nên ARP hỏi IP nào?

**Gợi ý:** hỏi **192.0.2.1** là IPv4 next hop trên cùng link. Destination IP trong packet vẫn là **203.0.113.80**.

### Bài 2 — Đích on-link

Linux có 192.0.2.10/24 và muốn kết nối 192.0.2.20; route lookup trả dev eth0 không có via. Kernel cần neighbor entry cho IP nào?

**Gợi ý:** hỏi trực tiếp **192.0.2.20** vì route cho thấy đích on-link, trừ khi topology có proxy ARP theo thiết kế.

### Bài 3 — STALE có phải mất kết nối?

ip neigh trả gateway 192.0.2.1 STALE nhưng HTTPS vẫn thành công. Có cần flush neighbor cache?

**Gợi ý:** **không**. STALE là trạng thái thiếu xác nhận reachability gần đây, không đồng nghĩa FAILED. Quan sát data thật và state transitions.

### Bài 4 — NUD FAILED

Gateway neighbor chuyển INCOMPLETE→FAILED; client PCAP có ARP Request nhiều lần, không có Reply. Có thể nói router đã nhận mà không trả không?

**Gợi ý:** **chưa**. Cần capture hoặc counter ở gateway/switch để biết ARP Request có tới router không; đừng quy lỗi chỉ từ PCAP client.

### Bài 5 — Hai phía đều thấy Reply

Client và gateway đều thấy đúng ARP Reply, neighbor REACHABLE, nhưng TCP/443 tới server timeout. Lớp nào ưu tiên kiểm tra tiếp?

**Gợi ý:** route/IP forwarding, firewall/NAT, TCP SYN/SYN-ACK/return path và listener. ARP đã hoàn thành bước phân giải gần nhất.

### Bài 6 — Next hop IPv6 link-local

Output route IPv6: 2001:db8:100::80 via fe80::1 dev eth0. ND cần tìm MAC của địa chỉ nào và vì sao phải ghi interface?

**Gợi ý:** tìm MAC của **fe80::1 trên eth0**. Địa chỉ link-local chỉ có nghĩa trong phạm vi link, nên interface/zone là bắt buộc để định danh next hop đúng.

### Bài 7 — Type 135 và Type 136

Trong Wireshark, ICMPv6 Type 135 target fe80::1 xuất hiện từ host; router phát Type 136. Chúng có chức năng gì?

**Gợi ý:** **NS** hỏi neighbor có địa chỉ IPv6 được chỉ định; **NA** thông báo/trả lời thông tin neighbor. Không nhầm với RS/RA Type 133/134.

### Bài 8 — DAD khác NUD

Linux báo địa chỉ global của interface là dadfailed, trong khi gateway fe80::1 vẫn REACHABLE. Có thể gọi đây là NUD lỗi gateway không?

**Gợi ý:** không. **DAD** phát hiện địa chỉ IPv6 của chính host có thể trùng; **NUD** đánh giá reachability của neighbor. Kiểm tra IP ownership/DAD và source address riêng.

### Bài 9 — RA không tạo default route

Máy ping được fe80::1, neighbor gateway REACHABLE nhưng không có ::/0. Cơ chế nào còn cần xem?

**Gợi ý:** Router Advertisement/Router Lifetime, Linux accept_ra/forwarding, RA Guard hoặc static/policy route. NS/NA thành công chưa đảm bảo host đã học default router.

### Bài 10 — Route on-link sai

Ứng dụng muốn kết nối 203.0.113.80 nhưng ip route get cho 203.0.113.80 dev eth0 scope link, rồi neighbor 203.0.113.80 FAILED. Nên nghi điều gì trước?

**Gợi ý:** **route/prefix/policy sai hoặc được cấu hình onlink ngoài ý muốn**, vì Linux đang cố ARP trực tiếp server ở xa. Không quy gateway 192.0.2.1 chết khi flow không sử dụng gateway.

### Bài 11 — Sai VLAN

Client C có ARP Requests nhưng router R không thấy; switch log cho biết cổng C ở VLAN 121, gateway ở VLAN 120. Cần khắc phục theo hướng nào?

**Gợi ý:** xác minh intended port membership và trunk allow list, điều chỉnh đúng VLAN theo phê duyệt. Không đặt static MAC để vượt qua sự khác biệt broadcast domain.

### Bài 12 — Hai MAC trả lời cùng IP

ARP Reply cho 192.0.2.20 xuất hiện từ hai MAC; có thể khẳng định duplicate IP không?

**Gợi ý:** chưa. Cần phân biệt duplicate IP thật với **proxy ARP, VRRP/HA, virtual MAC hoặc failover**, dùng MAC ownership và switch port/change logs.

### Bài 13 — Entry PERMANENT

Gateway vừa failover đổi MAC, một máy Linux có neighbor entry PERMANENT cũ và không truy cập WAN. Tại sao PERMANENT không có nghĩa chính xác?

**Gợi ý:** entry tĩnh không tự aging/refresh theo NUD động; MAC có thể hết hiệu lực sau failover. Sửa đúng entry theo cấu hình mong muốn, không flush mọi host tùy tiện.

### Bài 14 — Container khác host

Host Linux truy cập backend tốt, neighbor eth0 REACHABLE; container trên host báo gateway trong namespace FAILED. Có mâu thuẫn không?

**Gợi ý:** không. Container có route, next hop, veth/bridge/CNI và neighbor table riêng. Đo đúng namespace của process rồi đối chiếu các ranh giới mạng.

### Bài 15 — Bảng neighbor và bridge FDB

Giải thích sự khác nhau giữa một dòng ip neigh và một dòng bridge fdb.

**Gợi ý:** ip neigh ánh xạ **next-hop IP → MAC** cho giao diện/namespace; bridge FDB ánh xạ **MAC → bridge port** để forward frame. Mỗi bảng có thể đúng trong khi tầng còn lại gặp lỗi.

### Bài 16 — IPv4 ARP so với IPv6 ND

ARP Request dùng broadcast trên Ethernet; IPv6 NS thông thường dùng gì để hỏi neighbor?

**Gợi ý:** **solicited-node IPv6 multicast** và ICMPv6 Type 135, với kiểm tra ND local-link tương ứng. Không dùng ARP cho IPv6.

### Bài 17 — Firewall chặn TCP sau khi neighbor thành công

ARP gateway đầy đủ, neighbor REACHABLE và TCP SYN đã ra tới firewall; firewall ghi DROP theo tuple. Có nên tăng ARP retries để sửa không?

**Gợi ý:** không. Cơ chế trực tiếp đã chuyển sang **policy/L3-L4**. Điều tra rule, conntrack/NAT, source/dest và path, không đổi ARP timers.

### Bài 18 — ARP flux ở máy hai NIC

Linux có hai NIC cùng subnet, ARP reply đôi khi mang MAC không như thiết kế. Bạn kiểm tra những gì trước khi đổi arp_ignore và arp_announce?

**Gợi ý:** IP/prefix và route/source selection, switch port/MAC, topology, ARP captures, effective sysctl all/interface, VRF/HA requirements. Đổi sysctl phải có phê duyệt vì có thể phá multi-homing.

### Bài 19 — Lỗi chỉ IPv6

IPv4 TCP hoạt động, IPv6 có default via fe80::1 nhưng TCP/443 thất bại. ip -6 neigh fe80::1 REACHABLE; ping gateway link-local thành công. Có đủ kết luận IPv6 first hop hỏng không?

**Gợi ý:** chưa. Neighbor first hop có bằng chứng hoạt động; điều tra upstream IPv6 routing/return path, ACL, ICMPv6 PTB, SNI/AAAA endpoint, TCP/TLS và proxy.

### Bài 20 — Đọc bằng chứng và viết kết luận

Bạn chỉ có PCAP client: ARP who-has gateway được gửi ba lần, không thấy Reply. Hãy viết một câu kết luận không quy tội thiết bị chưa đo.

**Gợi ý:** “Trong cửa sổ quan sát, client phát ARP Requests đúng địa chỉ next hop nhưng không nhận ARP Reply trong PCAP, neighbor chuyển FAILED. Cần xác minh Request/Reply tại gateway và switch, đồng thời loại trừ capture/filter error trước khi xác định điểm mất.”

## Ghi nhớ

**Trong Linux, muốn kiểm tra bảng láng giềng đúng, hãy tra route trước rồi xác định địa chỉ next hop trên link và interface/network namespace thực.** IPv4 dùng **ARP**, IPv6 dùng **NS/NA**; một default IPv6 gateway dạng **fe80::... dev eth0** là bình thường. **STALE không phải FAILED**, PERMANENT không tự bảo đảm MAC đúng, và một entry chưa tồn tại chưa chắc là lỗi. Khi neighbor INCOMPLETE/FAILED, so Request và Reply tại **hai điểm** qua VLAN/bridge/port security; khi neighbor REACHABLE nhưng ứng dụng vẫn lỗi, chuyển sang routing, firewall, NAT, TCP, TLS, HTTP/gRPC. Luôn ghi interface, IP/prefix, source/destination, route lookup, packet capture, neighbor state transitions và log/counters theo cùng thời gian. **Không xóa cache, chỉnh route, tắt first-hop security hay khởi động lại mạng theo phỏng đoán**; chỉ sửa đúng cơ chế đã được xác minh, có phê duyệt, rollback và phép nghiệm thu từ ứng dụng thật.
