# Kiểm tra policy routing, bảng tuyến riêng và đánh dấu gói

Một máy chủ có hai đường ra Internet vẫn có thể gửi lưu lượng của một ứng dụng theo đường không mong muốn, dù bảng định tuyến chính trông hoàn toàn hợp lệ. Một gói tin đi qua VPN có thể thành công nhưng gói phản hồi lại đi qua uplink khác và bị firewall loại bỏ. Có trường hợp ứng dụng A kết nối bình thường, ứng dụng B thất bại, dù cả hai gọi cùng địa chỉ đích. Khi đó, câu hỏi không chỉ là “default gateway nằm ở đâu?” mà là **gói thuộc chính sách nào, quy tắc nào được xét trước, bảng định tuyến nào được tra và gói có thực sự mang dấu (mark) dự kiến không?**

Bài học thuộc chương **Định tuyến** trong module **NETWORK_TROUBLESHOOTING**. Người học sẽ điều tra policy-based routing (PBR), nhiều bảng tuyến và đánh dấu gói chủ yếu trên Linux: bắt đầu từ triệu chứng, phạm vi ảnh hưởng và route lookup; tiếp tục kiểm tra rule priority, địa chỉ nguồn, ingress interface, fwmark, cấu hình nftables/iptables, gói tin và log; cuối cùng kiểm chứng đường đi, đường về, TCP, TLS và HTTP. Tư duy xuyên suốt là **đo, đối chiếu và bác bỏ giả thuyết** trước khi thay đổi cấu hình.

## 1. Định tuyến theo đích và định tuyến theo chính sách khác nhau ở đâu?

Định tuyến IP thông thường tìm tuyến phù hợp nhất với **địa chỉ đích** trong bảng đã chọn. Với nhiều route cùng áp dụng, nguyên tắc nền tảng là **longest-prefix match**: prefix cụ thể hơn được ưu tiên. PBR bổ sung lớp **chọn bảng hoặc hành động định tuyến** dựa trên tiêu chí khác, chẳng hạn địa chỉ nguồn, giao diện nhận, giá trị mark, trường TOS/DSCP hoặc quy tắc gắn với ứng dụng.

Trên Linux, **Routing Policy Database (RPDB)** là tập các quy tắc do lệnh **ip rule** hiển thị. Một rule có thể tra bảng số 100/200, tra bảng main, hoặc đưa ra một hành động kết thúc như unreachable. **Routing table** là nơi chứa các route; **rule** quyết định khi nào dùng bảng đó. Đây là hai thành phần riêng.

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Default route | Gói đi đâu khi bảng hiện tại không có route cụ thể hơn? | 0.0.0.0/0 via 10.10.10.1 |
| Bảng tuyến riêng | Bảng được chọn cung cấp những tuyến nào? | table 200 có default via 10.20.20.1 |
| Rule ưu tiên | Điều kiện nào chọn bảng và được xét ở thứ tự nào? | priority 100 fwmark 0x20/0xff lookup 200 |
| Dấu gói, fwmark | Gói đã được gắn nhãn nội bộ nào để rule nhận diện? | mark 0x20 |
| Connection mark | Nhãn được lưu trên trạng thái kết nối để hỗ trợ các packet tiếp theo | ct mark 0x20 |
| Đường phản hồi | Đầu nhận có trả gói theo tuyến/NAT/state tương thích không? | SYN đi eth1 nhưng SYN-ACK trở lại eth0 |

**Mark là metadata trong hệ thống**, không phải trường được truyền nguyên vẹn trong header IPv4/IPv6 trên dây. Thấy một gói trong tcpdump **không cho biết trực tiếp** fwmark của nó. Muốn chứng minh rule đánh dấu đã khớp, cần đọc rule, counter, trace phù hợp hoặc trạng thái kernel, rồi đối chiếu interface gói thực sự đi ra.

## 2. Thứ tự chọn rule và bảng tuyến trên Linux

Một hệ thống Linux đơn giản có thể hiển thị:

~~~text
$ ip -4 rule show
0:       from all lookup local
100:     from all fwmark 0x20/0xff lookup 200
32766:   from all lookup main
32767:   from all lookup default
~~~

**Số priority nhỏ được kiểm tra trước.** Bảng **local** thường xử lý địa chỉ cục bộ và broadcast, bảng **main** chứa connected/static/default routes thông dụng; bảng tên **default** là một bảng riêng, thường rỗng, và không đồng nghĩa với default route 0.0.0.0/0. Các tên và ID mặc định phổ biến gồm local = 255, main = 254, default = 253. Hệ thống thực có thể có nhiều rule do VPN, VRF, container, NetworkManager hoặc phần mềm mạng cài thêm.

Quá trình tra cứu khái quát:

~~~mermaid
flowchart TD
    A["Packet / route lookup context"] --> B["RPDB: xét rule theo priority tăng dần"]
    B --> C{"Rule có khớp source,<br/>iif, mark, TOS...? "}
    C -->|Không| D["Xét rule tiếp theo"]
    C -->|Có| E["Tra bảng được chỉ định"]
    E --> F{"Bảng có route sử dụng được?"}
    F -->|Có| G["Longest-prefix match trong bảng"]
    G --> H["Next hop, source, egress; kiểm tra forwarding"]
    F -->|Không| D
    D --> I{"Còn rule?"}
    I -->|Có| B
    I -->|Không| J["Không tìm được route / báo lỗi"]
~~~

Sơ đồ mô tả hướng xử lý phổ biến, không thể hiện toàn bộ hành động rule. Một rule có action **unreachable/prohibit/blackhole** hoặc một route kiểu **unreachable/blackhole** có thể kết thúc tra cứu bằng lỗi/drop. Khi lookup vào một bảng không có route phù hợp, hệ thống thường xét rule tiếp theo; nhưng **không mặc định cứ không có default route trong bảng riêng là toàn bộ gói bị drop**. Phải đọc các rule và loại route thực tế.

### Những selector thường gặp

| Selector của ip rule | Nó phân biệt điều gì? | Điểm kiểm tra thực tế |
| --- | --- | --- |
| **from** | Địa chỉ/prefix nguồn | Nguồn ứng dụng dùng có đúng IP mong muốn không? |
| **to** | Địa chỉ/prefix đích | Có rule áp dụng riêng cho dải dịch vụ không? |
| **iif** | Giao diện nhận (với gói đi qua host/router) | Gói đi vào đúng VLAN/tunnel/interface không? |
| **oif** | Giao diện ra trong ngữ cảnh có thể chỉ định, thường gói phát cục bộ/bind thiết bị | Ứng dụng có bind interface hay không? |
| **fwmark/mask** | Dấu gói nội bộ và phần bit được so khớp | Mark được đặt lúc nào, có đúng giá trị/mask không? |
| **tos/dsfield** | Trường Type of Service/DS | QoS/DSCP có được đặt hoặc đổi trên đường không? |
| **uidrange** | UID của tiến trình phát gói trong một số ngữ cảnh local | Gói do tiến trình nào phát? Có chạy dưới UID dự kiến không? |

Các selector và cách hoạt động còn phụ thuộc phiên bản kernel/iproute2. Ở hệ thống có **VRF**, rule loại l3mdev cũng có thể chuyển lookup sang bảng của VRF. Không suy toàn bộ hướng đi chỉ từ bảng main khi đang có VPN, namespace hoặc VRF.

### Priority và prefix là hai loại ưu tiên khác nhau

Giả sử có:

~~~text
100:     from 10.20.20.0/24 lookup 200
120:     from all fwmark 0x20/0xff lookup 300
32766:   from all lookup main
~~~

Nếu một gói có source **10.20.20.10** và fwmark **0x20**, rule priority **100** sẽ được xét trước. Nếu bảng 200 có route phù hợp, việc tra cứu kết thúc ở bảng 200; rule fwmark priority 120 không được dùng, bất kể bảng 300 có route đích cụ thể hơn. **Longest-prefix match xảy ra trong bảng đã được chọn**, không phải so tất cả prefix ở mọi bảng trước rồi chọn route dài nhất.

Nếu bảng 200 không có route phù hợp và lookup trả kết quả “không có tuyến”, rule tiếp theo có thể được xét, trừ trường hợp gặp một hành động kết thúc. Đây là điểm rất quan trọng khi phân tích kết quả route lookup tưởng như “không tuân theo rule”.

## 3. Topology lab: hai đường uplink, một bảng riêng

Giả định một máy Linux hai NIC ở môi trường lab được phép:

~~~text
                           Internet / mạng đích
                             /          \
                         Gateway A    Gateway B
                        10.10.10.1    10.20.20.1
                             |            |
                       eth0  |            |  eth1
                        10.10.10.10    10.20.20.10
                              \          /
                                Linux Host

Mục tiêu:
- Gói bình thường đi theo uplink A (eth0).
- Gói có fwmark 0x20 đi theo uplink B (eth1).
- Khi cần, lưu lượng có địa chỉ nguồn 10.20.20.10 cũng chọn B.
~~~

Bảng **main** giả định:

~~~text
10.10.10.0/24 dev eth0 proto kernel scope link src 10.10.10.10
10.20.20.0/24 dev eth1 proto kernel scope link src 10.20.20.10
default via 10.10.10.1 dev eth0
~~~

Bảng riêng **200**:

~~~text
10.20.20.0/24 dev eth1 scope link src 10.20.20.10
default via 10.20.20.1 dev eth1 src 10.20.20.10
~~~

Các rule giả định:

~~~text
0:       from all lookup local
100:     from all fwmark 0x20/0xff lookup 200
110:     from 10.20.20.10 lookup 200
32766:   from all lookup main
32767:   from all lookup default
~~~

Kỳ vọng: gói không mark, không chọn source đặc biệt đến một đích xa sẽ tra bảng main và chọn gateway A; gói có mark 0x20 tra bảng 200 và chọn gateway B. Gói nguồn 10.20.20.10 cũng có thể tra bảng 200 nếu rule 100 không áp dụng và rule 110 khớp. **Đừng tự tạo default qua B chỉ vì interface B up**: cần xác nhận router B biết đường đi, đường về, NAT và chính sách bảo mật.

Trong topology thật, nên xét thêm route tới mạng nội bộ/dịch vụ riêng. Nếu bảng 200 chỉ có default route qua B, một gói đã mark tới server ngay trong LAN A có thể bị chuyển sai sang B vì rule 100 thắng trước main. Cần thiết kế ngoại lệ hoặc route cụ thể trong bảng riêng theo yêu cầu nghiệp vụ; đó là lý do phải biết chính xác *những đích nào được đánh dấu*.

## 4. Bộ lệnh khảo sát read-only trước khi sửa

Trên Linux, thực hiện trong **đúng network namespace/VRF của tiến trình đang lỗi**. Các lệnh sau dùng iproute2 và chỉ đọc trạng thái:

~~~bash
date -Is
ip -br link
ip -4 address show
ip -4 rule show
ip -4 route show table main
ip -4 route show table 200
ip -4 route show table all
ip -4 neigh show
~~~

Khi bảng riêng hiển thị rỗng, kiểm tra nó đã được tạo/cài hay tên/số bảng đang dùng khác. Danh sách tên ánh xạ tới số bảng có thể được cấu hình trong thư mục iproute2, chẳng hạn **/etc/iproute2/rt_tables** hoặc tệp cấu hình tương ứng của bản phân phối. Không cần sửa tên bảng để chẩn đoán.

Đối chiếu cả IPv6 nếu ứng dụng sử dụng dual-stack:

~~~bash
ip -6 rule show
ip -6 route show table all
~~~

Không giả định ip -4 rule và ip -6 rule giống nhau: chúng thuộc hai họ địa chỉ và có thể có các selector, bảng, default gateway khác. Riêng IPv6, next hop **fe80::/10** qua interface là bình thường.

### Truy vấn đường đi được chọn bằng ip route get

Với địa chỉ đích thử nghiệm **198.51.100.80** (prefix dành cho tài liệu), so sánh trong cùng ngữ cảnh:

~~~bash
ip -4 route get 198.51.100.80
ip -4 route get 198.51.100.80 mark 0x20
ip -4 route get 198.51.100.80 from 10.20.20.10
ip -4 route get 198.51.100.80 from 10.20.20.10 mark 0x20
~~~

Nếu hệ thống hỗ trợ, có thể mô phỏng thêm selector ingress cho gói được forward:

~~~bash
ip -4 route get 198.51.100.80 from 10.30.30.15 iif eth2
~~~

Lưu ý: **route get chỉ mô phỏng quyết định tra cứu với các tham số cung cấp**. Nó không tự chạy qua nftables/iptables để đánh dấu packet như lưu lượng ứng dụng thực. Nếu thiếu đối số mark, source, iif, UID, VRF hoặc namespace cần thiết, kết quả route get có thể khác đường đi thật. Dòng kết quả có **via, dev, src** giúp đặt giả thuyết, còn packet capture/counters sẽ kiểm tra gói đã đi ra đâu.

Đo thêm next hop và trạng thái interface:

~~~bash
ip -s link show dev eth0
ip -s link show dev eth1
ip -4 neigh show to 10.10.10.1 dev eth0
ip -4 neigh show to 10.20.20.1 dev eth1
~~~

Không có neighbour mapping dùng được trên Ethernet có thể khiến gói không rời thiết bị dù PBR đã chọn đúng bảng. Phân biệt **lỗi chọn route** với **lỗi ARP/lớp hai hoặc gateway không có route tiếp**.

## 5. Dấu gói được tạo ở đâu? Phân biệt packet mark và connection mark

fwmark (thường gọi là **packet mark**, skb mark) là giá trị do kernel hoặc thành phần như nftables/iptables, socket option, traffic control hay phần mềm mạng gắn lên gói trong hệ điều hành. Rule **fwmark 0x20/0xff** so phần bit theo mask 0xff, nghĩa là mark có byte thấp **0x20** sẽ khớp; mark 0x120 cũng có byte thấp đó và có thể khớp. Nếu muốn so chính xác toàn bộ giá trị, cần kiểm tra mask/rule phù hợp.

**Connection mark (ct mark)** là thuộc tính trên trạng thái theo dõi kết nối (conntrack), **khác** skb packet mark. Chỉ ghi ct mark không đảm bảo ip rule fwmark sẽ khớp; có thể cần quy tắc **khôi phục/copy từ ct mark sang meta mark** ở hook thích hợp. Ngược lại, đặt packet mark cho một packet chưa chắc tự động lưu mark vào conntrack cho các packet sau.

| Loại dấu | Lưu ở đâu? | Dùng để làm gì? | Lỗi thường gặp |
| --- | --- | --- | --- |
| Packet fwmark | Metadata trên packet trong kernel | Chọn policy rule, QoS, filter theo mark | Mark đặt **sau** quyết định route, hoặc bị rule khác ghi đè |
| Connection mark | Conntrack entry | Giữ phân loại nhất quán cho packet thuộc kết nối | Có ct mark nhưng quên copy/restore sang packet mark |
| DSCP/TOS | Trường trong IP header | Phân loại QoS, một số policy routing selector | Nhầm DSCP trên dây với fwmark nội bộ |
| Mark tại socket | Thuộc tính socket/ứng dụng, nếu hỗ trợ | Gán chính sách cho kết nối của ứng dụng | Tiến trình không có quyền/không bind đúng socket hoặc dùng namespace khác |

### Hook xử lý ảnh hưởng đến route lookup

Với gói **được forward**, mark dùng để chọn route thường phải được thiết lập ở giai đoạn **PREROUTING trước quyết định định tuyến**. Với gói **phát tại chính host**, nftables có chain kiểu **route hook output** được thiết kế để cho phép kernel đánh giá lại route khi các trường liên quan, bao gồm mark, thay đổi. Dùng filter chain quá muộn có thể khiến rule mark tồn tại nhưng không ảnh hưởng đường đi như mong muốn.

~~~mermaid
flowchart LR
    A["Forwarded packet<br/>vào interface"] --> B["PREROUTING<br/>phân loại / gắn mark"]
    B --> C["Routing policy lookup"]
    C --> D["FORWARD / POSTROUTING"]
    E["Local process tạo packet"] --> F["Output processing<br/>mark trước/để kích hoạt route reevaluation"]
    F --> G["Route cuối cùng / egress"]
    G --> D
~~~

Đây là sơ đồ khái quát; thứ tự chính xác giữa các thành phần Netfilter, TC, conntrack và route phụ thuộc loại hook, priority, version kernel và ứng dụng. **Không suy chỉ từ tên chain rằng packet đã được mark trước khi lookup**; xác minh bằng counter/trace và route thực tế.

## 6. Đọc cấu hình nftables, iptables và counters

Những lệnh sau chỉ đọc, cần quyền phù hợp và có thể tạo output dài:

~~~bash
sudo nft -a list ruleset
sudo iptables -t mangle -S
sudo iptables -t mangle -L -n -v
sudo ip6tables -t mangle -S
~~~

Hệ thống mới thường dùng **nftables** hoặc lớp tương thích iptables-nft. Không giả định nftables và iptables-legacy dùng chung toàn bộ rule; kiểm tra cơ chế đang hoạt động trước khi kết luận thiếu rule.

Khi đọc, hỏi:

1. **Rule nào đặt mark?** Match theo source subnet, IP đích, protocol/port, UID, interface hay trạng thái conntrack nào?
2. **Rule chạy tại hook nào và priority nào?** Packet local output khác forwarded traffic.
3. **Có rule ghi đè hoặc xóa mark sau đó không?** Hai rule cùng chỉnh meta mark có thể tạo kết quả phụ thuộc thứ tự.
4. **Counter có tăng khi tái hiện lỗi không?** Nếu không tăng, có thể traffic không đi qua chain, không khớp selector, nằm trong namespace khác hoặc dùng cơ chế offload.
5. **Có sử dụng ct mark không?** Xác minh rule lưu/khôi phục mark và chiều kết nối.
6. **Rule ip nhận mark dùng mask nào?** Mark 0x20 và 0x2000 khác nhau; sai mask có thể đẩy nhiều traffic qua bảng không mong muốn.

Nếu dùng TC để phân loại:

~~~bash
tc -s qdisc show dev eth1
tc -s filter show dev eth1 ingress
~~~

Không phải mọi hệ thống có TC ingress filter; output rỗng không có nghĩa hoàn toàn không có eBPF, socket mark, XDP, nftables hoặc policy khác. Đọc toàn bộ đường xử lý tương ứng với hệ thống.

### Tại sao tcpdump không hiển thị fwmark?

tcpdump bắt gói theo interface và hiển thị Ethernet/IP/TCP/UDP headers; fwmark là metadata trong kernel nên **không xuất hiện như một trường trên wire**. Capture vẫn có ích để chứng minh:

- SYN có ra **eth0 hay eth1** không;
- địa chỉ nguồn sau khi chọn tuyến/NAT là gì;
- gói trả lời về interface nào;
- có retransmissions, ICMP unreachable hoặc TCP RST không.

Ví dụ capture có giới hạn ở mỗi uplink:

~~~bash
sudo tcpdump -i eth0 -nn -c 100 \
  'host 198.51.100.80 and (tcp port 443 or icmp)'
sudo tcpdump -i eth1 -nn -c 100 \
  'host 198.51.100.80 and (tcp port 443 or icmp)'
~~~

Nếu cần xem quá trình match rule của nftables, tính năng **nft monitor trace** có thể hỗ trợ, nhưng chỉ khi traffic đã được bật **nftrace** bằng rule phù hợp. Việc bật trace trên đường production có thể tạo lượng log lớn, nên phải giới hạn packet/đích và thời gian. Đối chiếu thêm counter tăng khi tái hiện và các log flow/conntrack nếu môi trường cho phép.

## 7. Thử nghiệm cấu hình trong lab cách ly

Phần này minh họa **cách kết nối các thành phần**, chỉ thực hiện trên máy lab do bạn quản lý, có console và kế hoạch hoàn nguyên. Không chạy nguyên xi trên máy production hoặc phiên SSH từ xa: đổi route/rule có thể làm mất kết nối đang dùng.

Điều kiện lab giả định: eth0 = 10.10.10.10/24, eth1 = 10.20.20.10/24; gateway A = 10.10.10.1, gateway B = 10.20.20.1; main đã có default via A. **Xác minh hai gateway và routing/NAT của lab trước khi tiếp tục**.

### Bước 1: tạo bảng 200 cho đường B

~~~bash
sudo ip route add 10.20.20.0/24 dev eth1 \
  src 10.20.20.10 table 200
sudo ip route add default via 10.20.20.1 dev eth1 \
  src 10.20.20.10 table 200
ip -4 route show table 200
~~~

### Bước 2: thêm rule fwmark với priority xác định

~~~bash
sudo ip rule add pref 100 fwmark 0x20/0xff lookup 200
ip -4 rule show
ip -4 route get 198.51.100.80
ip -4 route get 198.51.100.80 mark 0x20
~~~

**Chưa gắn mark vào ứng dụng thật:** lệnh route get có đối số mark chỉ mô phỏng tra cứu. Nó phải cho thấy sự khác nhau giữa bảng main và bảng 200 nếu các route phù hợp tồn tại, nhưng chưa chứng minh hook nào sẽ đặt mark.

### Bước 3: gắn mark cho một đích lab cụ thể ở local output

Ví dụ nftables trên bản Linux hỗ trợ chain **type route hook output**:

~~~bash
sudo nft add table inet pbr_lab
sudo nft 'add chain inet pbr_lab output { type route hook output priority mangle; policy accept; }'
sudo nft add rule inet pbr_lab output \
  ip daddr 198.51.100.80 meta mark set 0x20
sudo nft -a list table inet pbr_lab
~~~

Rule chỉ nhắm một IP mẫu, không đánh dấu toàn bộ Internet. Thay 198.51.100.80 bằng **địa chỉ lab được phép** nếu muốn gửi packet thật. Kết quả phụ thuộc policy khác đang tồn tại; đừng cho rằng rule trong ví dụ có thể tùy ý thêm vào firewall sản xuất.

Một kiểm tra TCP/capture trong lab tới đích thật được cấp phép:

~~~bash
ip -4 route get 198.51.100.80 mark 0x20
sudo tcpdump -i eth1 -nn -c 50 'host 198.51.100.80'
~~~

Đặt capture rồi tạo lưu lượng thử theo quy định lab, kiểm tra packet thực có ra eth1 và có quay về không. Trường hợp gói đi eth1 nhưng vẫn giữ **source 10.10.10.10** do ứng dụng bind trước khi mark, đường về có thể sai; phải kiểm tra source selection, SNAT và route trên gateway B. **Một kết quả route get hiển thị src 10.20.20.10 không bảo đảm mọi socket đã bind khác đều đổi source.**

### Bước 4: hoàn nguyên phần vừa tạo

Chỉ trên lab nơi bạn vừa tạo đúng các mục trên và đã xác minh không có phần mềm khác sử dụng chúng:

~~~bash
sudo nft delete table inet pbr_lab
sudo ip rule del pref 100
sudo ip route flush table 200
~~~

Không dùng lệnh flush trên bảng chia sẻ hoặc có route do hệ thống khác quản lý. Trong môi trường thực, cần lưu bản chụp trạng thái trước khi đổi và dùng trình quản lý cấu hình để hoàn nguyên đúng phần mình sở hữu. Việc xóa một rule theo priority giả định có thể xóa rule khác nếu trạng thái đã thay đổi.

## 8. Quy trình chẩn đoán khi PBR không đi đúng đường

| Bước | Câu hỏi | Bằng chứng có thể thu | Không được kết luận vội |
| --- | --- | --- | --- |
| 1. Xác định phạm vi | Chỉ ứng dụng/UID, subnet, VLAN hay IP đích nào lỗi? | Timestamp, source/destination, port, interface, namespace/VRF | “ISP B hỏng” khi chỉ app A lỗi |
| 2. Kiểm tra rule | Có rule from/iif/fwmark đúng? Priority và mask thế nào? | ip -4/-6 rule show, VRF, ip rule detail nếu hỗ trợ | “Có rule là chắc chắn được áp dụng” |
| 3. Kiểm tra bảng | Bảng riêng có connected, default, exception phù hợp? | ip route show table N, route types | “Bảng riêng không có route là tất cả gói bị drop” |
| 4. Mô phỏng lookup | Gói có source/mark/iif nào? | ip route get ... from/mark/iif | “Route get bình thường chính là route của app” |
| 5. Xác minh mark | Rule mark khớp và đặt trước route chưa? | nft/iptables counters, hook/priority, ct mark, trace có giới hạn | “tcpdump không thấy mark nghĩa là chưa đánh dấu” |
| 6. Xác minh data path | Gói ra interface nào, IP nguồn nào, next hop có reachable? | Capture uplink, ip neigh, counters, flow log, NAT | “Đúng route tức là TCP thành công” |
| 7. Kiểm tra đường về | SYN-ACK/ICMP reply quay về đúng state/route? | Capture hai đầu, conntrack, reverse-path filtering, ACL | “Không có reply ở client là lỗi chiều đi” |
| 8. Xác nhận ứng dụng | DNS/TCP/TLS/HTTP hoạt động sau xử lý? | curl -v, request ID, server log, đo lại trong điều kiện cũ | “Ping là đã giải quyết sự cố” |

### Một số yếu tố hệ thống dễ bị bỏ sót

**Reverse Path Filtering (rp_filter):** Trên Linux IPv4, kiểm tra các giá trị như **net.ipv4.conf.all.rp_filter** và **net.ipv4.conf.eth1.rp_filter**. Chế độ strict có thể từ chối packet có đường ngược về source không phù hợp interface nhận, nhất là khi PBR và hai uplink tạo bất đối xứng. Chế độ loose có cách kiểm tra ít nghiêm ngặt hơn. Không tắt rp_filter chỉ để thử vận may; cần xác minh interface nhận, reverse route, cấu hình hiệu lực và yêu cầu chống spoofing.

~~~bash
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.eth0.rp_filter
sysctl net.ipv4.conf.eth1.rp_filter
~~~

**Source address selection và SNAT:** Luồng phát từ địa chỉ của uplink A nhưng chọn đường B có thể bị ISP B từ chối địa chỉ nguồn hoặc khiến phản hồi quay về A. Khi có NAT, địa chỉ xuất hiện ở capture trước/sau NAT khác nhau; cần biết thứ tự hook và trạng thái conntrack, không suy route chỉ từ IP nhìn ở một điểm.

**Connection tracking:** Một firewall stateful có thể loại gói trả về qua interface khác; ct mark phải được lưu và khôi phục đúng chiều nếu thiết kế yêu cầu gắn chính sách theo connection. Cần phân biệt packet được forward với packet phát cục bộ khi chọn hook.

**VPN/VRF/namespace:** Tiến trình trong container, namespace, VRF hoặc tunnel có bảng tuyến và rule riêng. Lệnh chạy trên host mặc định có thể hoàn toàn khác chính tiến trình lỗi. Chỉ dùng các lệnh tra cứu trong đúng ngữ cảnh và tuân thủ quyền truy cập.

**Route cache và hội tụ:** Không mặc định một lần capture/lookup duy nhất đại diện cho cả thời gian sự cố. DHCP, NetworkManager, routing daemon, VPN reconnect hoặc rule do controller tạo có thể thay đổi chỉ trong vài giây. Ghi timestamp và lặp phép thử đúng lúc lỗi.

## 9. Tình huống thực hành A — Mark đúng giá trị nhưng sai mask

**Bối cảnh giả định:** Chính sách mong muốn gửi lưu lượng thanh toán qua uplink B. Quy tắc đang cấu hình:

~~~text
100: from all fwmark 0x20/0xff lookup 200
32766: from all lookup main
~~~

Phần mềm đánh dấu gói thanh toán là **0x200** thay vì **0x20**. Bảng main có default qua A, bảng 200 qua B.

**Bằng chứng minh họa:**

~~~text
ip route get 198.51.100.80 mark 0x200
=> via 10.10.10.1 dev eth0 ...

ip route get 198.51.100.80 mark 0x20
=> via 10.20.20.1 dev eth1 ...

nft counter của rule đặt mark cho ứng dụng tăng khi thử.
~~~

**Triệu chứng:** giao dịch thanh toán đi ra uplink A dù chính sách yêu cầu uplink B. **Nguyên nhân trực tiếp:** fwmark 0x200 không khớp rule 0x20/0xff (byte thấp của 0x200 là 0x00), nên lookup rơi xuống main. **Nguyên nhân gốc ứng viên:** một bản phát hành thay đổi quy ước bitmask giữa bộ phận đánh dấu và bảng routing, chưa có kiểm tra tích hợp. Cần đối chiếu commit/config và lịch sử để xác nhận gốc.

**Phép thử phân biệt:** so rule, mark thực từ counter/trace và route get cho từng giá trị; xác nhận egress bằng capture. Không sửa cả bảng routing khi vấn đề là mismatch của selector.

## 10. Tình huống thực hành B — Rule được xét nhưng bảng thiếu đường đi mong muốn

**Bối cảnh giả định:** bảng 200 có default qua B nhưng không chứa ngoại lệ tới subnet máy chủ nội bộ 172.16.40.0/24, trong khi main có route riêng cho mạng đó qua router nội bộ.

~~~text
Rule: 100 fwmark 0x20/0xff lookup 200

table 200:
default via 10.20.20.1 dev eth1

table main:
172.16.40.0/24 via 10.10.10.254 dev eth0
default via 10.10.10.1 dev eth0
~~~

**Triệu chứng:** một ứng dụng có mark 0x20 không gọi được API 172.16.40.10; ứng dụng không mark gọi được.

**Nguyên nhân trực tiếp:** lookup bảng 200 chọn **default qua B** cho API nội bộ, vì bảng này không có route 172.16.40.0/24 cụ thể; route /24 của main không được xem xét sau khi bảng 200 đã trả về tuyến hợp lệ. **Nguyên nhân gốc ứng viên:** thiết kế table 200 không có ngoại lệ mạng nội bộ hoặc đánh dấu quá rộng sau khi thêm ứng dụng. Quyết định sửa cần phụ thuộc chính sách: bổ sung route nội bộ đúng trong bảng, thiết kế rule ngoại lệ trước hoặc điều chỉnh phạm vi đánh dấu.

**Phép thử:** route get cùng đích với và không mark; capture egress; kiểm tra router B có route phù hợp không. Đây là ví dụ cho thấy *có default trong bảng riêng* vẫn có thể sai yêu cầu.

## 11. Tình huống thực hành C — Đường đi đúng, đường về bị loại

**Bối cảnh giả định:** gói SYN từ host Linux được mark và đi eth1 qua gateway B. Ở đích, server nhận SYN và gửi SYN-ACK. SYN-ACK về eth0 vì mạng phía server có route bất đối xứng; firewall host hoặc rp_filter có thể từ chối gói.

| Bằng chứng minh họa | Điều giải thích được |
| --- | --- |
| ip route get ... mark 0x20 chọn eth1 | PBR lookup theo mark chọn uplink B |
| tcpdump eth1 thấy SYN đi ra B | Data path thực có gửi SYN |
| capture phía server thấy SYN và phát SYN-ACK | Forward path tới server; server đã thử phản hồi |
| capture eth0 thấy SYN-ACK về, app vẫn timeout | Đường về khác đường đi; cần kiểm tra filter/state/socket |
| Log firewall/rp_filter drop đúng tuple và timestamp | Bằng chứng về cơ chế loại phản hồi |

**Triệu chứng:** TCP connect timeout dù route get chọn bảng mong muốn. **Nguyên nhân trực tiếp:** gói phản hồi bị loại ở host/firewall theo log đối chứng (hoặc chưa tới socket nếu không có bằng chứng drop). **Nguyên nhân gốc ứng viên:** thiết kế PBR hai uplink thiếu cơ chế đảm bảo source/NAT và đường phản hồi phù hợp; thay đổi policy upstream làm mất đối xứng. Cần kiểm tra log/config cả hai chiều trước khi thay đổi.

**Hướng xử lý:** xem liệu thiết kế cần route trả về, trạng thái firewall, SNAT hay connection mark nhất quán; sửa đúng thành phần sau khi xác minh. Chỉ tắt rp_filter mà không hiểu chính sách có thể làm tăng rủi ro spoofing và vẫn không giải quyết stateful firewall.

## 12. Tình huống thực hành D — Có mark trong conntrack nhưng không vào rule fwmark

**Bối cảnh:** một gateway Linux phân loại kết nối khi nhận packet và lưu **ct mark 0x20**. Rule RPDB dựa vào **packet fwmark 0x20**, nhưng chưa có bước khôi phục ct mark sang mark của packet trước route lookup.

~~~text
Conntrack entry: ct mark = 0x20
Packet tại lúc tra RPDB: meta mark = 0x0
ip rule: fwmark 0x20/0xff lookup 200
Kết quả: gói không khớp rule mark, tra bảng main.
~~~

**Triệu chứng:** kết nối thuộc nhóm được phân loại vẫn đi ra uplink mặc định. **Nguyên nhân trực tiếp:** packet mark và connection mark không được đồng bộ đúng giai đoạn. **Nguyên nhân gốc cần xác minh:** một rule restore mark bị bỏ khi chuyển từ iptables sang nftables hoặc chạy sai hook/priority; kiểm tra phiên bản cấu hình và trace/counter trước khi kết luận. Việc thấy **ct mark** trong log không đủ để chứng minh **fwmark** tại route lookup.

## 13. Lỗi thường gặp và cách tránh kết luận vội

| Nhận định dễ sai | Cách kiểm chứng |
| --- | --- |
| “Có default route đúng nên PBR chắc chắn đúng.” | Đọc ip rule, các bảng riêng và route get theo mark/source. |
| “Rule fwmark nằm trong ip rule nên mọi gói đều dùng bảng đó.” | Phải chứng minh packet được mark đúng giá trị/mask trước lookup. |
| “Bảng 200 không có route đích nên gói chắc chắn bị drop.” | Xem action route và rule kế tiếp; lookup thất bại có thể tiếp tục RPDB. |
| “Bảng main có route /24 dài hơn nên luôn thắng default ở bảng 200.” | Rule chọn bảng 200 trước, longest-prefix trong bảng đó; main không được tra nếu đã có route hợp lệ. |
| “tcpdump không thấy mark nghĩa là mark không tồn tại.” | fwmark là metadata kernel, đọc rule/counter/trace và dùng capture để xác minh interface. |
| “Gói ra đúng eth1 nên ứng dụng phải hoạt động.” | Kiểm tra source IP, next hop, NAT, return route, stateful firewall, TCP/TLS/HTTP. |
| “Chỉ một UID lỗi chứng tỏ ISP lỗi.” | Đọc uidrange/socket mark, namespace và route lookup trong đúng ngữ cảnh ứng dụng. |
| “Lỗi xuất hiện sau đổi VPN nên cứ reset mọi rule.” | Lưu trạng thái, đối chiếu thay đổi, xác định rule/table cụ thể trước khi sửa. |

## 14. Mẫu báo cáo PBR có thể tái hiện

~~~text
Mã sự cố, thời điểm và múi giờ:
Triệu chứng cụ thể, tỷ lệ lỗi, phạm vi ảnh hưởng:
Nguồn, IP/prefix, interface, namespace, VRF, UID nếu liên quan:
Đích, giao thức/cổng, DNS result và IP đích thực:
Routing policy rules (priority, selector, action):
Các bảng tuyến liên quan (main, table ID, default/connected/special routes):
Kết quả ip route get với from/mark/iif đúng ngữ cảnh:
Packet mark, connection mark, mask và nơi thiết lập:
nftables/iptables/TC hook, counter, log/trace:
Interface egress, next hop, ARP/ND, route chiều về:
Capture SYN/SYN-ACK hoặc UDP/ICMP tại các điểm đo:
NAT, rp_filter, firewall state, VPN/VRF:
Giả thuyết cạnh tranh và bằng chứng loại trừ:
Nguyên nhân trực tiếp đã được xác minh:
Nguyên nhân gốc (nếu có đủ lịch sử thay đổi và bằng chứng):
Khắc phục, người thực hiện, cách rollback:
Phép thử đối chứng trước/sau và kết quả ứng dụng HTTP/TLS:
Biện pháp ngăn tái diễn, người phụ trách:
~~~

## 15. Bài tự luyện có gợi ý đáp án

**Bài 1 — Ưu tiên rule.** Có hai rule: priority 100 from 10.20.20.0/24 lookup 200; priority 120 fwmark 0x20/0xff lookup 300. Gói source 10.20.20.10 và mark 0x20; bảng 200 có default, bảng 300 có /32 đến đích. Chọn bảng nào?

*Gợi ý:* Bảng 200 nếu route hợp lệ vì rule priority 100 được xét trước. Prefix /32 trong bảng 300 không thắng khi RPDB đã kết thúc ở bảng 200. Nếu bảng 200 không có tuyến phù hợp và lookup tiếp tục thì rule 120 có thể được xét.

**Bài 2 — Sai mask.** Rule fwmark 0x20/0xff lookup 200, gói được đánh dấu 0x120. Rule có khớp không? Còn mark 0x200?

*Gợi ý:* 0x120 có byte thấp 0x20 nên khớp mask 0xff; 0x200 có byte thấp 0x00 nên không khớp. Đọc kỹ mark và mask theo hệ thập lục phân, không suy từ cách viết nhìn giống nhau.

**Bài 3 — Bảng riêng và mạng nội bộ.** Bảng 200 chỉ có default qua ISP B; bảng main có route 172.16.40.0/24 qua router LAN. Gói tới 172.16.40.10 được mark để lookup bảng 200. Nó có tự dùng route nội bộ của main không?

*Gợi ý:* Không, nếu bảng 200 trả về default hợp lệ thì lookup đã thành công và main không được xét. Cần xác nhận thiết kế và thêm route/exception thích hợp hoặc chỉnh phạm vi đánh dấu trong môi trường được phê duyệt.

**Bài 4 — Mark không vào RPDB.** Log conntrack báo ct mark 0x20; route get với mark 0x20 chọn ISP B, nhưng packet thật vẫn ra ISP A. Đặt hai giả thuyết và phép đo tiếp theo.

*Gợi ý:* (1) ct mark không được restore sang skb fwmark trước lookup; (2) rule mark chạy ở hook không phù hợp hoặc mark bị ghi đè. Kiểm tra nftables hook/priority/counters, trace giới hạn, quá trình restore và capture egress. Route get với mark 0x20 không chứng minh packet thật mang mark ấy.

**Bài 5 — Đường đi/đường về.** SYN đi eth1 và đến server, server gửi SYN-ACK nhưng client không có socket established. Có thể kết luận “PBR không hoạt động” không?

*Gợi ý:* Chưa. Data path chiều đi đã chọn eth1 và tới server. Phải kiểm tra SYN-ACK đi đâu, source/NAT, firewall state, reverse path, rp_filter và packet capture ở hai đầu. Nếu gói về bị drop theo log, xác định cơ chế trực tiếp đó rồi truy nguyên cấu hình gây bất đối xứng.

**Bài 6 — Kế hoạch đo an toàn.** Sau một đợt cập nhật VPN, chỉ một namespace container không truy cập API ngoài mạng. Bạn cần làm gì trước khi thử thay route?

*Gợi ý:* Ghi timestamp và namespace cụ thể; đọc IP/rules/routes **trong đúng namespace**, đối chiếu bảng main của host nhưng không suy từ nó, kiểm tra mark/counter liên quan đến container và route get theo source/mark của ứng dụng. Capture ở interface/veth/uplink với giới hạn để so gói thật và đường về. Lưu cấu hình hiện trạng, dùng môi trường lab để thử chỉnh và lập rollback khi được phê duyệt.

## Ghi nhớ

Để chẩn đoán PBR, cần phân biệt **rule chọn bảng**, **route nằm trong bảng**, **mark được tạo trên packet** và **gói thực sự đi trên đường nào**. Thứ tự priority của rule được xét trước phép chọn longest-prefix trong bảng; bảng main không phải lúc nào cũng tham gia lookup. Một kết quả ip route get đúng chỉ mô phỏng context đã nhập, chưa chứng minh rule đánh dấu đã chạy hay đường về hợp lệ. Hãy xác nhận bằng log/counter/capture, đọc trạng thái next hop và hai chiều traffic, sau đó kiểm tra TCP, TLS, HTTP của ứng dụng. Chỉ thay đổi policy khi có chuỗi bằng chứng đủ rõ và phương án hoàn nguyên cụ thể.
