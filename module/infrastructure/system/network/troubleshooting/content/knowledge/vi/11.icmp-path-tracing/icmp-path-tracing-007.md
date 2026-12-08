# Đọc kết quả traceroute hoặc mtr khi đường đi thay đổi

## Mục tiêu bài học

Trong chương **ICMP và đường đi** của mô-đun **NETWORK_TROUBLESHOOTING**, bài này hướng dẫn cách đọc kết quả `traceroute`, `tracert` và `mtr` khi cùng một đích có thể hiện những hop khác nhau theo thời điểm hoặc theo phép thử. Mục tiêu là **phân biệt thay đổi định tuyến thực, thay đổi đường do cân bằng tải, giới hạn phản hồi ICMP và lỗi ở các lớp khác**, rồi kết hợp gói tin, bảng route và log để khoanh vùng có bằng chứng.

Sau bài học, bạn có thể:

- Giải thích cơ chế traceroute dựa trên **TTL (IPv4)** hoặc **Hop Limit (IPv6)** và ICMP Time Exceeded.
- Đọc đúng các trường hop, RTT, dấu `*`, Loss%, Snt, Last, Avg, Best, Wrst và StDev trong các đầu ra thông dụng.
- Biết vì sao **một hop im lặng không chứng minh hop hỏng**, một hop RTT cao không chứng minh độ trễ truyền qua tăng và một đường traceroute thay đổi chưa đủ chứng minh router bị lỗi.
- Phân biệt **ECMP theo flow**, cân bằng tải theo gói, định tuyến bất đối xứng, thay đổi IP đích do DNS/CDN và chuyển tuyến khi có failover/hội tụ.
- So sánh các lần đo bằng cùng nguồn, IP đích, giao thức, cổng, thời điểm và bối cảnh VPN/route; đọc dữ liệu theo nhiều hop thay vì quy kết từ một dòng.
- Dùng `traceroute`, `mtr`, `ping`, `ip route get`, `tcpdump`, `curl`, `tracert` và log để xây dựng báo cáo sự cố mạng có thể tái hiện.

**Nguyên tắc quan trọng:** `traceroute` và `mtr` cho biết **các router nào đã trả lời loại probe được gửi tại thời điểm đo**. Chúng không phải bản đồ tuyệt đối của mọi gói ứng dụng đi qua mạng và cũng không trực tiếp đo sức khỏe HTTP/TLS của dịch vụ.

## 1. Vì sao cần truy vết đường đi?

Một ứng dụng HTTPS truy cập được ở văn phòng A nhưng timeout tại văn phòng B. Máy ở cả hai nơi có thể phân giải cùng địa chỉ IP và có default gateway hợp lệ. Trên đường đi đến máy chủ, gói IP còn có thể đi qua switch L3, router, firewall, NAT, VPN, nhiều nhà mạng và load balancer.

```text
Client A --- GW-A --- R1 --- R3 ----+
                                    +--- Server 203.0.113.80
Client B --- GW-B --- R2 --- R4 ----+

Đường A và B đi các hop khác nhau; lỗi ở B có thể liên quan:
  - đường đi B -> server
  - đường về server -> B
  - chính sách firewall/NAT/VPN của B
  - DNS/IP đích hoặc ứng dụng, TCP, TLS, HTTP
```

Traceroute giúp **đặt một chuỗi câu hỏi theo từng hop**: từ nguồn đang thử, router nào có thể trả lời một probe với TTL/Hop Limit là 1, 2, 3…; RTT phản hồi quan sát được bao nhiêu? Khi các bản đo trước/sau khác nhau, có thể có thay đổi định tuyến cần điều tra. Nhưng cách probe được tạo cũng ảnh hưởng đường quan sát; vì vậy cần biết công cụ đo thực sự gửi gì.

### 1.1. Phân biệt ba loại đường

| Loại đường | Ý nghĩa | Vì sao cần phân biệt? |
|---|---|---|
| **Đường đi của probe** | Đường mà UDP/ICMP/TCP probe từ traceroute/mtr thực sự đi theo chính sách và ECMP | Có thể khác đường TCP 443/UDP 443 của ứng dụng |
| **Đường đi của lưu lượng ứng dụng** | Kết nối với IP nguồn/đích, cổng, giao thức, DSCP, NAT/proxy và trạng thái thực | Muốn tìm lỗi dịch vụ phải đo được lớp kết nối ứng dụng |
| **Đường trả lời của ICMP** | Đường gói ICMP Time Exceeded/Echo Reply quay về nguồn đo | RTT và khả năng xuất hiện hop phụ thuộc cả đường về |

Một hop trả lời ICMP qua một đường vòng có thể có RTT cao dù dữ liệu đi **qua** router đó được chuyển tiếp nhanh. Một router có thể ưu tiên traffic chuyển tiếp nhưng giới hạn việc tạo ICMP dành cho traceroute.

## 2. Traceroute hoạt động thế nào?

### 2.1. TTL và Hop Limit tạo “cửa sổ” nhìn từng hop

Trên IPv4, trường **Time To Live (TTL)** được router giảm khi chuyển tiếp. Trên IPv6, cơ chế tương tự là **Hop Limit**. Khi trường này giảm đến mức không thể tiếp tục chuyển gói, router loại gói và thường có thể gửi thông báo **ICMP Time Exceeded** về nguồn, nếu chính sách cho phép.

Traceroute gửi các probe tăng dần giá trị TTL/Hop Limit:

```text
Nguồn C          Gateway G1       Router R2       Router R3       Đích D
  | TTL=1  -------->|   X          |               |               |
  |<-------- ICMP Time Exceeded   |               |               |
  |                               |               |               |
  | TTL=2  -------------> G1 ---->|   X           |               |
  |<------------------- ICMP Time Exceeded         |               |
  |                                               |               |
  | TTL=3  -------------> G1 ---> R2 ------------>| X             |
  |<-------------------------------- ICMP Time Exceeded           |
  |                                                               |
  | TTL=4  -------------> G1 ---> R2 ---> R3 --------------------> D
  |<------------- phản hồi tùy phương pháp probe và chính sách đích |
```

Mỗi dòng hop trên màn hình thường gồm một số phép thử (probe), không nhất thiết là một gói. Trên một số triển khai, traceroute mặc định gửi **UDP tới các cổng đích cao**; ở đích, ICMP Port Unreachable có thể báo đã tới nơi. Trên Windows, `tracert` thông thường dùng **ICMP Echo Request** và chờ Echo Reply. Linux có thể chuyển sang ICMP Echo hoặc TCP SYN bằng tùy chọn.

**Hệ quả:** Một mạng chặn UDP cổng cao có thể khiến traceroute mặc định bị `*`, nhưng ứng dụng TCP 443 vẫn kết nối bình thường. Một phép thử TCP 443 có thể cho đường khác UDP traceroute do ACL/firewall/ECMP.

### 2.2. Ba gói trong một hop có thể khác nhau

Ví dụ đầu ra (giả định):

```text
traceroute to 203.0.113.80, 30 hops max
 1  192.0.2.1       1.1 ms   0.9 ms   1.0 ms
 2  198.51.100.1    5.2 ms   5.1 ms   6.0 ms
 3  *               *        *
 4  198.51.100.65  15.7 ms  14.8 ms  16.1 ms
 5  203.0.113.80   19.0 ms  18.6 ms  19.4 ms
```

Cách đọc:

- **Hop 1**: địa chỉ router/thiết bị đã trả lời probe hết TTL/Hop Limit đầu tiên, RTT quan sát gần 1 ms.
- **Hop 2**: một hop trung gian trả lời, RTT quanh 5–6 ms.
- **Hop 3**: cả ba probe không tạo được phản hồi được traceroute chấp nhận trong thời gian chờ.
- **Hop 4 và 5**: các hop sau vẫn trả lời; do đó **không thể kết luận hop 3 làm mất mọi gói đi qua**.
- **Đích ở hop 5**: phép đo đã tới một endpoint trả lời theo cơ chế của traceroute, nhưng chưa chứng minh dịch vụ HTTPS đã hoạt động.

Dấu `*` nghĩa là **không có phản hồi phù hợp trong thời gian chờ**, không tương đương “router chết”. Có thể do firewall, ICMP rate limiting, đường ICMP chiều về, router không tạo ICMP, probe bị thả, hoặc probe/flow đi đường khác.

### 2.3. RTT của hop không phải thời gian chuyển tiếp qua riêng hop đó

RTT (round-trip time) ở một dòng là thời gian từ nguồn gửi probe đến khi nhận phản hồi, đi cả **chiều đi tới router** lẫn **chiều phản hồi của ICMP**. Nó có thể gồm hàng đợi khi router tạo ICMP và chính sách ưu tiên CPU/control plane.

Vì thế, nếu hop 4 trả 120 ms còn hop 5 trả 25 ms thì **không thể nói đoạn 4→5 có độ trễ âm**, cũng không nên kết luận hop 4 đang làm chậm lưu lượng ứng dụng. Bộ định tuyến có thể tạo ICMP chậm nhưng forward gói bình thường.

## 3. Đọc mtr: nhiều lần đo, nhiều số liệu, cũng nhiều giới hạn

**MTR** (My Traceroute) kết hợp ý tưởng ping và traceroute: gửi probe lặp lại tới các hop và trình bày thống kê trong một khoảng thời gian. Nó hữu ích khi lỗi chập chờn hoặc nghi mất gói/độ trễ, nhưng những số liệu của **hop trung gian** phải được diễn giải cẩn thận.

Một bản báo cáo giả định:

```text
Host                    Loss%   Snt   Last   Avg   Best   Wrst   StDev
1. 192.0.2.1              0.0%   100    1.0   1.2    0.8    3.2     0.3
2. 198.51.100.1          58.0%   100    4.9   5.1    3.9    8.0     0.7
3. 198.51.100.65          0.0%   100    9.0  10.0    8.5   13.0     1.2
4. 203.0.113.80           0.0%   100   17.3  18.2   16.4   22.1     1.5
```

| Cột thường gặp | Cách hiểu | Giới hạn |
|---|---|---|
| **Host** | IP hoặc tên của router/đích đã phản hồi ở mức TTL tương ứng | Có thể thay đổi theo ECMP, NAT, interface gửi ICMP và cấu hình DNS ngược |
| **Loss%** | Tỷ lệ probe tới **hop đó** không nhận phản hồi đúng hạn | Với hop trung gian thường bị giới hạn ICMP; không đồng nghĩa mất dữ liệu transit |
| **Snt** | Số probe gửi tới hop trong khoảng quan sát | Mẫu nhỏ làm tỷ lệ biến động mạnh |
| **Last** | RTT của phản hồi gần nhất | Có thể dao động do CPU/control plane |
| **Avg** | RTT trung bình của các probe nhận phản hồi | Bị ảnh hưởng bởi đường ICMP về và mẫu phản hồi |
| **Best/Wrst** | RTT nhỏ nhất/lớn nhất trong mẫu nhận được | Một giá trị lớn đơn lẻ không đủ chứng minh vấn đề liên tục |
| **StDev** | Độ lệch chuẩn của RTT trong mẫu | Phải xét số mẫu và loss, không coi là jitter ứng dụng |

**Đọc mẫu trên:** hop 2 mất 58% **phản hồi ICMP dành cho chính nó**, trong khi hop 3 và đích mất 0% với các probe được gửi tới chúng. Điều này **phù hợp với ICMP rate limiting hoặc khác biệt xử lý phản hồi ở hop 2**, không đủ chứng minh hop 2 làm rơi 58% dữ liệu chuyển tiếp.

### 3.1. Khi mất gói tại đích cũng tăng

Ví dụ khác (giả định):

```text
Host                    Loss%   Snt   Last   Avg   Best   Wrst   StDev
1. 192.0.2.1              0.0%   100    1.2   1.1    0.8    2.0     0.2
2. 198.51.100.1           0.0%   100    4.7   5.0    4.1    7.4     0.6
3. 198.51.100.65         14.0%   100   21.0  22.0   15.0   42.0     8.0
4. 203.0.113.80          16.0%   100   22.0  24.1   16.8   50.0     9.0
```

Mất phản hồi tiếp tục xuất hiện ở **đích**, đồng thời RTT biến động tăng từ sau hop 2. Đây là **tín hiệu đáng điều tra** về phần đường sau hop 2 hoặc điều kiện xử lý ở đích. Tuy nhiên chưa thể khẳng định lỗi nằm chính xác **giữa hop 2 và hop 3**, vì mỗi hop có thể đi theo đường khác, xử lý ICMP khác, hoặc đích hạn chế phản hồi. Hãy thử thêm TCP tới cổng ứng dụng, capture ở hai đầu, so sánh nhiều thời điểm và xem log.

**Nếu chỉ một hop giữa đường có Loss% cao nhưng các hop sau và đích 0%**, không nên tự động gắn nhãn hop đó là nguồn mất gói.

## 4. Vì sao đường đi thay đổi dù “không ai sửa route”?

Có nhiều nguyên nhân độc lập khiến bản đồ hop khác nhau giữa hai lần traceroute hoặc giữa từng probe trong một lần chạy.

| Nguyên nhân | Biểu hiện có thể thấy | Phép kiểm tra phân biệt |
|---|---|---|
| **ECMP / cân bằng tải theo flow** | Các probe có địa chỉ hop khác nhau; flow TCP/UDP có thể đi các nhánh | Giữ ổn định IP, giao thức, cổng/5-tuple; thử probe kiểu TCP 443 |
| **Cân bằng tải theo gói** | Thậm chí các gói cùng flow có thể đi nhánh khác | Capture/mạng thiết bị xác minh chính sách; kiểm tra reordering/latency |
| **Hội tụ định tuyến, failover link** | Tại một thời điểm đường qua ISP A, sau sự kiện chuyển ISP B | Ghi timestamp, router/BGP/OSPF/link log, route update |
| **Policy routing / VRF / firewall** | ICMP, UDP và TCP có đường khác dù cùng IP đích | Xem route theo nguồn, DSCP, protocol, port, VPN, bảng/rule |
| **Định tuyến bất đối xứng** | RTT và ICMP khác nhau tùy tuyến trả lời; capture chiều đi/chiều về khác | Capture hai đầu, route từ đích về nguồn sau NAT, firewall state |
| **DNS / CDN / load balancing đích** | Traceroute qua các nhà mạng khác nhau vì **IP đích khác** | Cố định IP đích, ghi A/AAAA, hostname và điểm đo |
| **VPN / proxy / overlay** | Số hop nhìn thấy ít hơn hoặc khác hoàn toàn, xuất hiện địa chỉ riêng | Xem tunnel, route/VRF/NAT, điểm kết thúc, log VPN/proxy |
| **Phản hồi ICMP bị hạn chế** | Hop lúc hiện lúc mất, nhiều dấu `*`, RTT từng hop tăng mạnh | Các hop sau và đích vẫn trả lời; đối chiếu TCP và log |
| **Thời điểm đo khác** | Giờ cao điểm, bảo trì, thay thế route hoặc CDN thay IP | Đo lặp có timestamp, đối chiếu sự kiện hệ thống |

Một đường “khác” chưa chắc là đường “xấu”. ECMP có thể chủ động phân phối lưu lượng để tăng năng lực. Một tuyến backup xuất hiện trong vài phút có thể là cơ chế failover bình thường. Chẩn đoán phải đo **trạng thái dịch vụ, tuyến ứng dụng và dấu hiệu mất gói/latency thực**.

### 4.1. ECMP theo flow khiến traceroute trông như thay đổi mỗi lần

**Equal-Cost Multi-Path (ECMP)** thường dùng hash từ các trường flow như source/destination IP, source/destination port và protocol để chọn nhánh. Các triển khai có thể khác nhau; một số còn dùng trường khác hoặc cơ chế per-packet.

Ví dụ traceroute kiểu UDP tăng destination port theo từng probe. Vì cổng thay đổi, hash có thể đưa probe qua các nhánh khác nhau:

```text
                +--> R2a --> R3a --+
Client --> R1 --|                  +--> Server
                +--> R2b --> R3b --+

Probe 1 (UDP port P1) -> nhánh a
Probe 2 (UDP port P2) -> nhánh b
Probe 3 (UDP port P3) -> nhánh a
```

Khi thấy hop 2 và 3 trộn các địa chỉ của hai nhánh, **không thể tự sắp những địa chỉ ở hai dòng thành một đường nối vật lý duy nhất**. Mỗi probe có thể trải nghiệm một nhánh khác.

Phép đo tốt hơn:

1. Ghi IP nguồn/đích, giao thức, port và loại probe.
2. Thử cùng đích bằng TCP tới đúng cổng ứng dụng nếu công cụ hỗ trợ.
3. Với hạ tầng có ECMP, ưu tiên công cụ/hình thức probe có thể **giữ ổn định flow identifier** (ví dụ Paris traceroute nếu môi trường đã có và được cho phép), đồng thời hiểu nó vẫn có giới hạn.
4. Đối chiếu cấu hình ECMP/router, flow logs hoặc bản bắt gói tại các nhánh trước khi nói tuyến “flap”.

### 4.2. Hội tụ và failover mới có thể làm đường thực đổi

Khác ECMP trong cùng thời điểm, thay đổi do link/route có thể diễn ra theo **mốc thời gian**: một WAN down, VPN reconnect, BGP rút/nhận prefix, OSPF hội tụ, firewall active/standby chuyển vai trò.

Dấu hiệu cần ghép:

- Traceroute trước: `R1 → R2a → R3a → đích`; sau 09:07: `R1 → R2b → R3b → đích`.
- Router log có interface down/up, BGP neighbor reset, OSPF adjacency change hoặc thay đổi next hop cùng thời điểm.
- Trên client, route tới IP đích hoặc gateway có thể **không đổi** (ví dụ vẫn qua default gateway), vì thay đổi xảy ra **ở router giữa đường**.
- Độ trễ và tỷ lệ lỗi của TCP/TLS/HTTP có tăng trong thời gian chuyển tuyến không?

Nếu chỉ có hai bản traceroute khác nhau mà không có log sự kiện, vẫn phải coi đây là **giả thuyết** thay đổi đường, chưa xác định được nguyên nhân.

## 5. Chuẩn hóa phép đo để so sánh hai đường

Một so sánh có giá trị cần giữ các điều kiện cùng nhau. Bảng dưới là checklist kỹ thuật, áp dụng cho mỗi lần traceroute/mtr:

| Thuộc tính | Phải ghi gì? | Vì sao? |
|---|---|---|
| Nguồn | Máy, site, VLAN, IP nguồn, network namespace/VRF | Các nguồn khác nhau có route/ACL/NAT khác |
| Đích | **IP cố định** và hostname ban đầu | CDN/DNS có thể trả nhiều IP ở hai thời điểm |
| IP family | IPv4 hay IPv6 | Route, ICMP/Hop Limit, policy khác nhau |
| Probe | ICMP, UDP hay TCP; destination port | Firewall/ECMP có thể khác theo giao thức và cổng |
| Thời gian | Mốc giờ có múi giờ, số lượt, chu kỳ và timeout | Phải ghép với route changes và log |
| Đường hiện có | VPN/proxy bật/tắt, interface, route lookup, next hop | Client có thể chọn đường khác trước khi ra mạng |
| Phép đo dịch vụ | TCP 443, TLS, HTTP status, latency và error rate | Đường đổi có thực sự ảnh hưởng mục tiêu người dùng? |
| Bằng chứng bổ sung | Firewall/NAT log, router log, packet capture | Giúp phân biệt ICMP policing và lỗi forwarding |

**Luôn thử đúng IP** khi so sánh. Nếu trong lần đầu `api.example.com` trỏ tới `203.0.113.80` nhưng lần sau trỏ tới `203.0.113.81`, hai traceroute khác nhau là điều dễ hiểu và **không nói lên sự cố tuyến tới cùng một endpoint**.

### 5.1. Định tuyến từ máy nguồn chỉ cho biết hop đầu

Trên Linux:

```bash
# Xác định route, interface và IP nguồn dự kiến đến cùng IP.
ip -4 route get 203.0.113.80

# Xem IP/interface và các rule có thể chọn bảng route khác.
ip -br -4 address
ip -4 rule show
ip -4 route show table all
```

`ip route get` kiểm tra quyết định dự kiến của kernel trong ngữ cảnh lệnh, **không chứng minh** gói đã đi hết đường. Nếu lỗi chỉ xảy ra trong container, pod, VM hoặc VRF, hãy chạy phép tra route **tại nơi ứng dụng chạy**. Nếu ứng dụng dùng proxy, router nhìn thấy đích proxy thay vì endpoint cuối; cần xác định đường kết nối thực.

## 6. Linux: các lệnh traceroute và mtr dùng khi đường thay đổi

Các địa chỉ ví dụ `203.0.113.80` thuộc dải dành cho tài liệu. Hãy dùng đích có quyền đo. Một số phương pháp probe cần quyền raw socket/CAP_NET_RAW; tùy chọn có thể khác giữa bản cài công cụ.

### 6.1. Traceroute theo các phương pháp probe

```bash
# UDP kiểu truyền thống; không cần phân giải reverse DNS.
traceroute -n -q 3 -w 1 203.0.113.80

# Dùng ICMP Echo probe (nếu traceroute hỗ trợ -I).
traceroute -n -I -q 3 203.0.113.80

# Dùng TCP SYN tới đúng cổng 443 (bản traceroute Linux hỗ trợ -T).
traceroute -n -T -p 443 -q 3 203.0.113.80

# Nếu IPv6 là đường ứng dụng dùng, đo riêng IPv6.
traceroute -6 -n 2001:db8:30::80
```

Lựa chọn phép thử:

- **UDP traceroute** giúp thấy đường của probe UDP mà công cụ gửi; mạng có thể chặn UDP cổng cao.
- **ICMP traceroute** có thể gần cách kiểm tra `ping` nhưng ICMP cũng có chính sách xử lý riêng.
- **TCP traceroute port 443** có ích khi mục tiêu là HTTPS; tuy vậy những trường flow của probe không nhất thiết hoàn toàn giống socket ứng dụng, và TCP traceroute **không xác nhận TLS/HTTP thành công**.
- **IPv6 traceroute** cần được thử riêng nếu client chọn AAAA/IPv6; đừng lấy đường IPv4 để giải thích một lỗi chỉ xảy ra trên IPv6.

Khi kết quả thay đổi, chạy **cùng một loại probe** nhiều lần trong điều kiện tương đồng trước khi so với loại probe khác.

### 6.2. mtr: dùng báo cáo cố định số mẫu

```bash
# MTR theo phương thức mặc định của bản cài, 100 vòng báo cáo.
mtr -n -r -c 100 203.0.113.80

# MTR dùng TCP tới port 443 (nếu phiên bản hỗ trợ).
mtr -n -T -P 443 -r -c 100 203.0.113.80

# Có thể dùng -4 / -6 để cố định IP family khi công cụ hỗ trợ.
mtr -4 -n -r -c 50 203.0.113.80
```

`-n` giúp bỏ reverse DNS, tránh việc chậm truy vấn PTR làm nhiễu quá trình đọc. `-r` xuất báo cáo thay vì màn hình tương tác; `-c 100` xác định số chu kỳ/đợt mẫu. `-T` và `-P 443` gửi TCP probe phù hợp kiểm tra policy cổng 443 hơn phương thức mặc định (tùy phiên bản). Ghi rõ số mẫu và phương thức trong ticket để so sánh.

**Không dùng mtr quá lâu hoặc tần suất quá cao trên thiết bị nhạy cảm** nếu chính sách tổ chức có giới hạn đo. Khi MTR báo packet loss, hãy xác minh tổng số probe, cấu hình timeout và có xảy ra loss ở **đích** với phương thức probe được dùng hay không.

### 6.3. Đo dịch vụ thật để liên hệ với thay đổi hop

```bash
# Phép thử kết nối TCP đúng IP và cổng, nếu có netcat.
nc -vz -w 3 203.0.113.80 443

# Giữ hostname TLS/HTTP nhưng buộc kết nối tới IP cần so sánh.
curl -v --connect-timeout 3 --max-time 10 \
  --resolve api.example.com:443:203.0.113.80 \
  https://api.example.com/

# Xem thời gian DNS, TCP, TLS, first byte và total.
curl -sS -o /dev/null --connect-timeout 3 --max-time 15 \
  -w 'dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.com/
```

Các trường thời gian của `curl -w` là **mốc tích lũy**, không phải các số có thể cộng trực tiếp. Nếu dùng proxy, TCP từ client có thể hướng tới IP **proxy**; nếu dùng HTTP/3, lưu lượng có thể đi qua QUIC/UDP 443 thay vì TCP 443. Đọc thông tin protocol/đích thực và log để xác định công cụ đo có tương ứng ứng dụng không.

## 7. Windows và macOS: không so sánh phép thử khác loại một cách máy móc

### 7.1. Windows

```powershell
# tracert mặc định sử dụng ICMP Echo probe, -d bỏ tra DNS ngược.
tracert -d -h 20 -w 1000 203.0.113.80

# Có thể dùng Test-NetConnection để xem tuyến và kết nối, tùy Windows.
Test-NetConnection -ComputerName 203.0.113.80 -TraceRoute -InformationLevel Detailed

# Kiểm tra TCP cổng dịch vụ riêng.
Test-NetConnection -ComputerName 203.0.113.80 -Port 443 -InformationLevel Detailed

# Xem route tới đích trong Windows, nếu cmdlet có sẵn.
Find-NetRoute -RemoteIPAddress 203.0.113.80
```

Windows `tracert` mặc định dùng ICMP Echo probe, trong khi `traceroute` Linux mặc định ở nhiều bản dùng UDP. Vì vậy, **hai bản từ hai hệ điều hành có thể khác nhau dù cùng IP đích**. Cần ghi cách tạo probe. `pathping` có thể cung cấp thống kê thêm nhưng cũng dựa vào phản hồi ICMP của các hop, không tự động xác định mất gói transit.

### 7.2. macOS

```bash
# Xem đường tới cùng IPv4 đích.
traceroute -n 203.0.113.80

# Xem route/interface của đích tại máy macOS.
route -n get 203.0.113.80

# Nếu hostname có AAAA, kiểm tra riêng IPv6 bằng công cụ phù hợp.
traceroute -6 -n 2001:db8:30::80
```

Tùy chọn cụ thể có thể khác theo phiên bản; nên đọc help của công cụ đã có nếu cần thay đổi phương pháp probe. Khi máy có Wi-Fi, Ethernet và VPN đồng thời, dùng route lookup và tên interface thực sự được chọn; không chỉ dựa vào biểu tượng kết nối.

## 8. Trường hợp traceroute có dấu *, IP khác nhau hoặc RTT bất thường

### 8.1. Một hop toàn dấu * nhưng các hop sau hoạt động

```text
1  192.0.2.1       1 ms    1 ms    1 ms
2  *               *       *
3  198.51.100.65  14 ms   15 ms   13 ms
4  203.0.113.80   20 ms   18 ms   19 ms
```

**Cách đọc:** hop 2 không tạo phản hồi được nhận, nhưng các probe TTL lớn hơn đã nhận phản hồi từ hop sau và đích. Trong điều kiện probe tương ứng, lưu lượng **có thể đi qua một chặng không phản hồi**. Nguyên nhân hop 2 im lặng chưa rõ; nó có thể không tạo ICMP, bị lọc ICMP về hoặc đi trên nhánh ECMP khác.

Hướng kiểm tra là **đích có loss/latency bất thường hay không**, TCP/TLS/HTTP có lỗi hay không. Nếu ứng dụng vẫn khỏe, thường chưa đủ căn cứ yêu cầu thay đổi router vì một dòng `*`.

### 8.2. RTT ở một hop cao nhưng hop sau thấp

```text
1  192.0.2.1         1 ms    1 ms    1 ms
2  198.51.100.1    140 ms  160 ms  151 ms
3  198.51.100.65    11 ms   12 ms   10 ms
4  203.0.113.80     20 ms   21 ms   19 ms
```

**Cách đọc:** RTT cao ở phản hồi **từ router hop 2**, không đủ để chứng minh độ trễ lưu lượng chuyển tiếp qua hop 2 cao. Có thể ICMP dành cho control plane bị xếp hàng/giới hạn ưu tiên, còn gói được forward nhanh. So sánh RTT ở đích, tỷ lệ lỗi ứng dụng và capture/log trước khi quy lỗi.

### 8.3. Các probe cùng một hop trả IP khác nhau

```text
1  192.0.2.1         1 ms     1 ms     1 ms
2  198.51.100.10    4 ms   198.51.100.20  5 ms   198.51.100.10  4 ms
3  198.51.100.50    9 ms   198.51.100.60 11 ms   198.51.100.50 10 ms
4  203.0.113.80    18 ms   19 ms   17 ms
```

**Cách đọc:** có thể đang quan sát **nhiều nhánh ECMP** hoặc các thiết bị phản hồi ICMP từ những interface khác nhau. Không nối máy móc một IP ở hop 2 với một IP ở hop 3 để mô tả một tuyến duy nhất. Thử giữ 5-tuple ổn định, đối chiếu route/ECMP từ thiết bị và ứng dụng thực.

### 8.4. Traceroute không tới đích, nhưng TCP 443 hoạt động

Có thể probe UDP cổng cao bị chặn nhưng TCP 443 được phép; hoặc đích chặn ICMP Echo/Port Unreachable. Khi `curl` hoàn tất TLS và nhận HTTP status, kết luận “không có route” từ traceroute UDP thất bại là **mâu thuẫn với bằng chứng kết nối TCP/TLS**. Hãy chọn công cụ và giao thức theo triệu chứng và đường dự kiến.

### 8.5. Đường IPv4 khác đường IPv6

Một hostname có thể trả bản ghi **A** và **AAAA**. Khi ứng dụng tự chọn IPv6 nhưng kỹ thuật viên chỉ chạy traceroute IPv4, họ đang đo sai đường. Tách phép thử theo `-4` và `-6` nếu công cụ hỗ trợ; kiểm tra route, địa chỉ nguồn, ICMPv6 và IPv6 Neighbor Discovery tương ứng.

## 9. Kiểm tra đường đổi thật bằng nhiều nguồn bằng chứng

### 9.1. Traceroute chỉ quan sát được các hop trả lời probe

Khi cần xác nhận router hoặc chặng nào thay đổi, bổ sung:

- **Route lookup trên client:** địa chỉ nguồn, gateway và interface trước/sau.
- **Router/VRF FIB hoặc route table:** next hop được cài đặt cho prefix đích, policy và trạng thái adjacency.
- **Sự kiện routing:** BGP, OSPF, link state, VRRP, VPN peer, ECMP member thay đổi tại timestamp nào.
- **Firewall/NAT logs:** phiên đến/đi qua interface nào, có bị deny/drop, NAT mapping khác hay không.
- **Capture ở nguồn và đích:** có thấy SYN, SYN-ACK hoặc UDP flow không; TTL/Hop Limit có thay đổi, có ICMP Time Exceeded/Unreachable không.
- **Log ứng dụng và SLI:** thời gian TCP connect, TLS handshake, HTTP 5xx, error rate và response latency.

Không phải mọi thành phần đều có log hoặc hỗ trợ capture. Nếu chỉ có kết quả từ máy client, ghi rõ **giới hạn điểm đo** và yêu cầu chủ sở hữu router kiểm tra hop khi cần.

### 9.2. Packet capture: thấy đúng probe và thông điệp ICMP

Trên Linux có quyền bắt gói:

```bash
# Thu các thông điệp ICMP IPv4/IPv6 ở interface thực dùng.
sudo tcpdump -ni eth0 -tttt -vv 'icmp or icmp6'

# Khi đo TCP 443 tới IP cụ thể, giữ cả ICMP từ router trung gian.
sudo tcpdump -ni eth0 -s 0 -w path-check.pcap \
  '(host 203.0.113.80 and tcp port 443) or icmp'
```

Lý do biểu thức giữ **ICMP rộng**: ICMP Time Exceeded/Unreachable có thể do **router trung gian** phát, nên IP nguồn của ICMP **khác IP đích** `203.0.113.80`. Nếu lọc `host 203.0.113.80 and icmp`, có thể bỏ lỡ phản hồi cần phân tích. Khi lưu file quá rộng, giới hạn thời gian capture, dùng display filter hoặc ghi nhận IP router sau khi xác định.

Trong Wireshark có thể lọc:

```text
icmp.type == 11
icmp.type == 3
icmpv6.type == 3
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.analysis.retransmission
```

Giải thích:

- **ICMPv4 type 11**: Time Exceeded (giá trị code cho biết tình huống cụ thể).
- **ICMPv4 type 3**: Destination Unreachable, gồm nhiều code như network/host/port unreachable hoặc fragmentation needed.
- **ICMPv6 type 3**: Time Exceeded cho IPv6; **ICMPv6 type 1** mới là Destination Unreachable.
- **TCP SYN/SYN-ACK:** dùng để xác minh bắt tay cổng ứng dụng, không thể suy từ ICMP traceroute.
- **Retransmission:** là dấu hiệu cần điều tra trong đúng flow, không tự khẳng định chặng nào mất gói; capture thiếu gói hay reordering cũng ảnh hưởng phân tích.

ICMP error thường mang **một phần header của gói ban đầu** khiến router phát lỗi. Nếu có đủ thông tin, dùng header đó ghép thông điệp lỗi với probe mà traceroute đã gửi. Khi qua NAT/tunnel, mapping làm IP/port trong capture ở các điểm đo khác nhau; cần xem cấu hình NAT hoặc đối chiếu session logs.

### 9.3. Đường về bất đối xứng làm RTT dễ gây hiểu nhầm

```text
                chiều đi
Client A --> R1 --> R2 --> Server B
   ^                        |
   |                        |
   +------ R4 <--- R3 <-----+
             chiều về
```

ICMP Time Exceeded từ R2 có thể trả về qua một tuyến khác với phản hồi ứng dụng từ B. Nếu B gửi SYN-ACK nhưng A không thấy, cần kiểm tra route từ B về **IP nguồn mà B thực sự thấy sau NAT** và các stateful firewall ở cả hai chiều. Traceroute từ A tới B **không hiển thị trực tiếp toàn bộ tuyến B→A**.

Nếu có quyền truy cập đầu B, đo ngược từ B về IP nguồn thực (kèm cân nhắc NAT, firewall và protocol). Hai chiều traceroute vẫn chỉ là phép đo riêng biệt, nhưng kết hợp logs/capture giúp khoanh vùng đường về.

## 10. Quy trình chẩn đoán khi đường đi dường như thay đổi

### Bước 1 — Mô tả đúng triệu chứng đầu cuối

Thay “MTR nhảy hop, mạng hỏng” bằng: “Từ host A tới `203.0.113.80:443`, timeout TCP tăng từ 0/20 lên 7/20 trong 09:05–09:10, cùng lúc traceroute xuất hiện nhánh R2b thay cho R2a. Host B cùng mạng không lỗi.” Ghi chính xác nguồn, đích, port, giao thức, timestamp và tác động.

### Bước 2 — Xác nhận đang so sánh cùng một endpoint

Ghi hostname, A/AAAA, IP đích thực tế, HTTP proxy/VPN, IP nguồn, interface. Nếu DNS/CDN trả IP khác, lập từng nhóm theo IP rồi mới so sánh đường.

### Bước 3 — Giữ cố định cách đo

Dùng cùng giao thức probe, cổng, số lượt, timeout, thời điểm, nguồn. Khi cần so sánh UDP với TCP, ghi mục đích so sánh **chính sách/lựa chọn flow**. Với nghi ECMP, cố định 5-tuple càng nhiều càng tốt hoặc dùng công cụ tương thích.

### Bước 4 — Đọc hop trung gian theo quan hệ với đích

Đừng quy lỗi từ một hop có Loss% hoặc RTT cao nếu các hop sau và đích vẫn tốt. Ưu tiên xem **mất phản hồi tại đích, kết quả TCP/TLS/HTTP và sự tăng bất thường có lan tới các hop sau không**.

### Bước 5 — Phân biệt ECMP và chuyển tuyến thực

Nếu trong một lần traceroute các probe luân phiên IP ở các hop nhưng route/FIB ổn định, ưu tiên giả thuyết ECMP. Nếu đường chuyển ở một timestamp và BGP/link log xác nhận thay next hop, ưu tiên failover/hội tụ. Chưa có log thì ghi “nghi thay đổi đường đi”, không tự khẳng định “router flap”.

### Bước 6 — Tìm bằng chứng tại điểm cuối và các hop có quyền truy cập

Đọc route table/VRF, trạng thái interface, firewall/NAT log và capture gần nguồn, đích. Chú ý đường về, NAT, MPLS/overlay hop ẩn và chính sách ICMP.

### Bước 7 — Kiểm tra nguyên nhân ngoài routing

DNS trả IP khác, TCP SYN bị chặn, TLS certificate lỗi, HTTP 5xx hoặc backend chậm có thể tạo triệu chứng giống đường đi không ổn định. Tách **DNS → IP/route → TCP/UDP → TLS → HTTP** trước khi chốt kết luận.

### Bước 8 — Khắc phục có kiểm soát và đo lại

Chỉ thay route, BGP/OSPF policy, VPN hoặc firewall khi chủ hệ thống đã xác nhận nguyên nhân. Lưu cấu hình trước/sau, rollback và mốc giờ. Đo lại **cùng nguồn, cùng IP, cùng protocol/port, cùng phương pháp và nhiều lượt**, đối chiếu cả đường của ứng dụng và kết quả dịch vụ.

## 11. Năm tình huống thực hành

### Tình huống A — MTR báo loss 70% tại một hop nhưng HTTPS vẫn tốt

**Triệu chứng:** Hệ thống giám sát báo “ISP lỗi” vì hop 3 trong `mtr` có Loss% = 70; các hop 4–6 và đích đều 0%, `curl` tới dịch vụ trả 200 nhanh.

**Phân tích:** Tỷ lệ loss tại hop 3 phản ánh **gói probe không nhận được ICMP từ chính hop đó**, không phải 70% packet transit bị loại. Vì các hop sau và dịch vụ hoạt động, ưu tiên khả năng rate limiting hoặc control-plane de-prioritization.

**Bước tiếp:** Ghi mẫu, probe type, timestamp; đo TCP 443, RTT/loss tới đích, firewall/log nếu có. Không yêu cầu ISP thay router chỉ vì một dòng mtr.

### Tình huống B — Traceroute lúc hiện ISP A, lúc hiện ISP B

**Triệu chứng:** Cùng đích `203.0.113.80`, trước 09:07 qua R2a, sau 09:07 qua R2b; một số request mất kết nối lúc chuyển.

**Giả thuyết:** Failover WAN, thay đổi BGP/OSPF, ECMP hoặc route policy.

**Phép thử:** Cố định cùng IP và TCP port, chạy trace nhiều lần; ghi router logs BGP neighbor/interface, thời điểm hội tụ, route/FIB và TCP SYN/SYN-ACK/HTTP outcome. Nếu log chứng minh link A down và route chuyển sang B vào 09:07, có căn cứ xác nhận **chuyển tuyến thật**; vẫn cần đo ảnh hưởng của chính sách/NAT trên đường B và thời gian phục hồi.

**Không kết luận vội:** “Đường đổi nên lỗi chắc ở BGP” chỉ từ hai bản trace khác nhau mà không có log hoặc dịch vụ đối chứng.

### Tình huống C — Traceroute có hai IP ở cùng một hop

**Triệu chứng:** Mỗi lần UDP traceroute tới cùng IP lại hiện R2a hoặc R2b; TCP 443 ổn định, không có gián đoạn.

**Giải thích:** Nếu UDP probe thay destination port, ECMP hash có thể đưa các probe vào những nhánh khác nhau. Điều này không chứng minh router đổi route từng giây.

**Cách đo:** Thử probe TCP tới port 443, ghi 5-tuple khi có thể; đo lại với cùng công cụ/nguồn; xem ECMP policy trên router. Chỉ nếu có gói ứng dụng bị mất hoặc trạng thái routing thay đổi thì mới nâng mức điều tra. Một nhánh ECMP có thể có độ trễ khác nhánh kia mà ứng dụng vẫn đạt yêu cầu.

### Tình huống D — UDP traceroute toàn * nhưng API 443 kết nối bình thường

**Triệu chứng:** Traceroute Linux mặc định dừng ở hop 2 với hàng loạt `*`, trong khi `curl --resolve` tới đúng IP nhận TLS và HTTP 200.

**Giải thích:** Các UDP probe/câu trả lời ICMP có thể bị chặn hoặc giới hạn; gói TCP 443 của ứng dụng có thể theo chính sách khác.

**Cách xử lý:** Dùng TCP traceroute port 443 để so sánh, đối chiếu firewall rule/log, giữ cùng IP và thời điểm. Báo cáo “UDP traceroute không nhận phản hồi sau hop 2; TCP/TLS/HTTP tới đích hoạt động” thay vì “mất route tại hop 2”.

### Tình huống E — Đích bắt đầu mất gói sau thay đổi đường, chiều về bất đối xứng

**Triệu chứng:** Sau failover, mtr TCP tới `203.0.113.80` có loss ở đích; client thấy SYN lặp, server có lúc nhận SYN và gửi SYN-ACK.

**Phương pháp:**

1. Đo cùng IP/cổng với mtr và kết nối TCP thật tại client; ghi timestamp và tỷ lệ lỗi.
2. Bắt gói phía client và server (nếu được phép) để xác định SYN có tới B không, SYN-ACK có rời B không, có trả về A không.
3. Kiểm tra route từ B về **IP nguồn mà B thấy**, trạng thái NAT, policy stateful firewall trên đường mới.
4. Ghép log failover và router route/FIB; không chỉ dựa vào hop có Loss% cao.
5. Nếu SYN-ACK ra B nhưng không đến A, tiếp tục chia đường về thành đoạn có thể quan sát; nếu B không thấy SYN, tập trung chiều đi; nếu TLS/HTTP sau TCP lỗi, chuyển sang lớp cao hơn.

**Kết luận đúng mức:** “Có mất kết nối đầu cuối sau failover; đường về hoặc stateful firewall là giả thuyết cần xác minh” cho tới khi có log/drop hoặc capture chứng minh chặng lỗi cụ thể.

## 12. Những sai lầm cần tránh

- **Thấy `*` thì kết luận router chết.** ICMP có thể bị chặn hoặc giới hạn; hop sau vẫn trả lời thì kết luận này càng thiếu căn cứ.
- **Coi Loss% tại hop trung gian là packet loss transit.** MTR đo phản hồi probe tới từng hop; cần xem các hop sau và đích.
- **Coi RTT hop cao là thời gian forwarding cao.** Router có thể trả ICMP chậm dù chuyển tiếp gói nhanh.
- **Cho rằng hop xuất hiện ở hai phép thử phải là cùng đường dữ liệu.** ECMP và probe port khác có thể tạo các nhánh.
- **Nhầm route đổi với DNS đổi IP đích.** Cùng hostname không đảm bảo cùng IP, đặc biệt qua CDN hoặc dual-stack.
- **Quên IP nguồn, VPN, VRF hoặc container.** Một ứng dụng trong Pod có thể chọn đường khác lệnh chạy trên host.
- **Không kiểm tra chiều về.** TCP timeout có thể do SYN-ACK đi sai route hoặc bị firewall stateful loại.
- **Bỏ qua loại probe.** ICMP, UDP cổng cao, TCP 443 và QUIC UDP 443 có thể chịu chính sách khác nhau.
- **Quên IPv6.** Ứng dụng có thể dùng AAAA trong khi công cụ đo chỉ đo IPv4.
- **Cố tìm “hop bị lỗi” từ một bản trace.** Cần đối chứng cùng IP/cổng, nhiều mẫu, log/router capture, đặc biệt khi mất gói chập chờn.
- **Thay route/firewall khi chưa đo.** Một thao tác tạm thời có thể làm triệu chứng biến mất nhưng xóa dấu vết hoặc làm gián đoạn các flow khác.

## 13. Mẫu báo cáo khi đường đi biến động

Ví dụ hoàn toàn giả định:

```text
Sự cố              : API HTTPS có 7/30 lần TCP connect timeout sau 09:07
Mốc thời gian      : 2026-12-08 09:05–09:15 ICT (UTC+07:00)
Nguồn              : Client A, site B, VLAN 20, IP nguồn ghi nội bộ trong ticket
Đích cố định       : 203.0.113.80:443 (hostname api.example.com)
Đường ban đầu      : GW-B -> R2a -> R3a -> đích
Đường sau 09:07    : GW-B -> R2b -> R3b -> đích (qua TCP traceroute)
Phương thức đo     : traceroute -n -T -p 443, 3 probes/hop; mtr TCP 443, 100 chu kỳ
Bằng chứng MTR     : Loss% đích 12/100, sample và RTT đính kèm
Bằng chứng TCP     : Có SYN lặp trong capture từ client tại một số lần lỗi
Log router         : Link R2a down 09:07; route/FIB đổi sang R2b
Đối chứng          : Site A cùng IP và cổng không lỗi trong khung giờ trên
Giả thuyết         : Chuyển tuyến trùng thời điểm sự cố; đường mới cần kiểm tra
Chưa xác nhận      : Gói bị rơi ở chiều đi, chiều về hay thiết bị firewall
Bước tiếp          : Đối chiếu capture phía đích, route về IP nguồn sau NAT,
                     firewall state/NAT log trên nhánh R2b
Sau thay đổi       : Lặp cùng phép thử từ A/B, đo TCP/TLS/HTTP và đường đi
```

Không ghi dữ liệu nhạy cảm như token, session cookie hoặc PCAP thô vào kênh chia sẻ rộng. Mẫu cần ghi **điều đã quan sát, điều đang suy luận và phép kiểm tra kế tiếp**. Một đoạn traceroute không đủ để quy lỗi thiết bị cụ thể nếu chưa có bằng chứng độc lập.

## 14. Câu hỏi và bài tập tự kiểm tra

### Bài tập 1 — Một hop loss cao, đích loss 0%

MTR hiển thị:

```text
Hop 1  Loss 0%    Snt 100
Hop 2  Loss 65%   Snt 100
Hop 3  Loss 0%    Snt 100
Đích   Loss 0%    Snt 100
```

**Hỏi:** Có thể kết luận hop 2 làm rơi 65% lưu lượng ứng dụng không?

**Đáp án:** Chưa. MTR chỉ chứng minh không nhận được 65% phản hồi probe **gửi tới hop 2**. Các hop sau và đích không mất phản hồi gợi ý router có thể giới hạn/deprioritize ICMP. Cần TCP/HTTP outcome và log/capture.

### Bài tập 2 — Khi hop xuất hiện khác nhau

Traceroute UDP cùng đích hiện R2a/R2b thay phiên; trace TCP port 443 ổn định và ứng dụng không lỗi.

**Hỏi:** Hai giả thuyết nào nên ưu tiên và cách phân biệt?

**Đáp án:** ECMP hash theo flow là giả thuyết nổi bật; cũng có thể router có chính sách khác theo protocol/port. So sánh với probe giữ flow identifier ổn định và đọc router ECMP/policy; chưa đủ căn cứ kết luận route flap.

### Bài tập 3 — Dấu * ở hop 3 nhưng hop 4 và đích trả lời

**Hỏi:** Hop 3 có chắc là nguyên nhân người dùng không mở được web không?

**Đáp án:** Không. Hop im lặng có thể do không trả ICMP hoặc trả qua đường không được quan sát. Nếu HTTPS lỗi, tiếp tục TCP/TLS/HTTP, đo loss tại đích, route và log; nếu HTTPS hoạt động thì dấu `*` riêng lẻ chưa phải sự cố.

### Bài tập 4 — Thay đổi đường thật hay DNS đổi IP?

Lúc 09:00 traceroute tới `api.example.com` qua ISP-A; lúc 10:00 qua ISP-B.

**Hỏi:** Cần ghi những thông tin gì trước khi kết luận BGP đổi route?

**Đáp án:** Ghi IP nguồn, **IP đích của từng lần**, A/AAAA DNS, loại probe/cổng, VPN/proxy, timestamp, route lookup, log BGP/link, các flow của ứng dụng. Nếu IP đích khác do DNS/CDN, hai phép thử chưa so sánh cùng một endpoint.

### Bài tập 5 — Mất chiều về

Capture phía B cho thấy TCP SYN từ A tới và B gửi SYN-ACK; phía A chỉ thấy SYN lặp.

**Hỏi:** Traceroute từ A tới B đã chứng minh được gì và bước kiểm tra tiếp theo là gì?

**Đáp án:** Traceroute chỉ cho thấy một số hop trả lời probe từ A; không chứng minh tuyến trả lời B→A. Cần route tại B tới IP nguồn sau NAT, firewall state/NAT log và capture dọc chiều về.

### Bài tập 6 — Viết kết luận có căn cứ

Bạn có:
- UDP traceroute thấy nhiều `*`;
- TCP traceroute port 443 nhận phản hồi gần đích;
- `curl` trả HTTP 200 và thời gian đáp ứng bình thường;
- không có packet loss tại đích trong mtr TCP trong 100 mẫu.

**Kết luận mẫu:** “Các probe UDP không nhận đủ phản hồi ICMP từ một số hop; phép thử TCP 443 và HTTP hiện thành công. Chưa có bằng chứng mất kết nối ứng dụng hay sai route; cần tiếp tục giám sát nếu triệu chứng tái hiện.” Không ghi “ISP mất mạng” chỉ từ các dấu `*`.

---

**Điểm cần ghi nhớ:** Khi `traceroute` hoặc `mtr` cho thấy đường đi thay đổi, câu hỏi đúng không phải “hop nào đỏ?”. Hãy hỏi **“Có đang đo cùng IP đích, cùng nguồn và cùng loại lưu lượng không? Những hop khác nhau là nhánh ECMP, thay đổi định tuyến thật hay chỉ khác cách ICMP phản hồi? TCP/TLS/HTTP và đường về có bị ảnh hưởng không?”**. Kết hợp route lookup, probe nhất quán, packet capture, log và phép thử đầu cuối là cách xác định nguyên nhân có thể kiểm chứng.

