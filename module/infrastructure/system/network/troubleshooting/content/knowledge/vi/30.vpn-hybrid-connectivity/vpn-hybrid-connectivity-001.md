# Phân biệt tunnel đang hoạt động với mạng đích thực sự truy cập được

## Mục tiêu học tập

Trong chương **VPN và kết nối lai** thuộc mô-đun **NETWORK_TROUBLESHOOTING**, một tình huống rất phổ biến là bảng điều khiển cloud báo **VPN tunnel UP**, thiết bị đầu on-premises báo IKE/IPsec đã kết nối, thậm chí BGP neighbor ở trạng thái `Established` — nhưng máy nhân viên hoặc ứng dụng trong trung tâm dữ liệu vẫn **không kết nối được** đến máy chủ ở mạng đám mây. Một cách xử lý kém hiệu quả là khởi động lại tunnel, sửa route hoặc mở firewall hàng loạt. Các thay đổi ấy có thể che nguyên nhân, ngắt những kết nối đang hoạt động và làm mất bằng chứng.

**Tunnel hoạt động** chỉ mô tả một hoặc vài thành phần của kênh kết nối đã đạt trạng thái theo tiêu chí của sản phẩm. **Mạng đích thực sự truy cập được** cần nhiều điều kiện đồng thời: traffic được đưa vào đúng đường tunnel, thuộc traffic selectors hoặc IP ranges hợp lệ, được chuyển tiếp qua mạng cloud/on-premises, được phép ở các lớp bảo mật, đến đúng IP/cổng của tiến trình đích, và **phản hồi quay về được nguồn**. Với ứng dụng, còn phải qua TCP, TLS, HTTP/gRPC hoặc giao thức khác.

Bài học giúp bạn tách các lớp đó thành phép kiểm cụ thể, thu logs, counters, route tables và packet captures có giới hạn để **khoanh vùng nguyên nhân bằng bằng chứng**, đúng mục tiêu của mô-đun NETWORK_TROUBLESHOOTING.

Sau khi hoàn thành, bạn có thể:

1. Phân biệt trạng thái **IKE_SA**, **IPsec/CHILD_SA**, **DPD/keepalive**, **BGP session**, **route được cài vào FIB** và **đường ứng dụng thực sự thành công**.
2. Vẽ đường **source → LAN/on-prem router → VPN gateway → encrypted transport → cloud gateway → VPC/VNet route → destination**, cùng **chiều trả lời**.
3. Phân tích route-based VPN/VTI/XFRM interfaces và policy-based VPN/traffic selectors mà không áp nhầm mô hình của sản phẩm khác.
4. Kiểm tra BGP advertised/received/accepted/best route, static routes, longest-prefix match, ECMP và tunnel failover.
5. Phát hiện CIDR chồng lấn, NAT/SNAT, route bất đối xứng, stateful security rules, stateless subnet ACL và guest firewall.
6. Phân biệt **ICMP ping thất bại** với TCP/443, TLS và HTTP thật; tránh coi traceroute bị ẩn là bằng chứng tunnel hỏng.
7. Đọc tunnel TX/RX counters, IKE logs, BGP logs, VPC/VNet flow logs và PCAP từ **đúng điểm đo**.
8. Nhận diện PMTU/MTU, IPsec overhead, DF, ICMP Packet Too Big và dấu hiệu handshake nhỏ thành công nhưng payload lớn bị treo.
9. Dùng các lệnh **chỉ đọc/ít tác động**, bảo vệ cấu hình, pre-shared keys, certificate/private keys, IP topology và dữ liệu người dùng.
10. Viết biên bản phân biệt **Observed (đã đo)**, **Configured (đã khai báo)** và **Hypothesis (cần xác minh)**, chỉ đề xuất thay đổi khi có baseline, approval và rollback.

> **Nguyên tắc chủ đạo:** `UP` là nhãn của **một thành phần**, không phải lời chứng nhận end-to-end. Một tunnel UP và BGP Established vẫn có thể đi kèm **không có route tới subnet đích**, prefix bị policy lọc, chỉ một chiều truyền được, NAT sai, TCP port bị chặn, hoặc ứng dụng chưa lắng nghe.

## 1. Hai câu hỏi khác nhau: kênh VPN có sống và dịch vụ có dùng được?

Hãy đặt hai câu hỏi độc lập:

**Câu hỏi A — Tunnel có hoạt động theo nghĩa gì?** IKE peers có trao đổi được không? IKE_SA còn hiệu lực? IPsec CHILD_SA đã cài? Data-plane encapsulation/decapsulation có counters? DPD/keepalive có phản hồi? Đường public Internet tới peer còn không? BGP TCP session có Established? Mỗi trả lời thuộc một lớp khác nhau.

**Câu hỏi B — Đúng traffic ứng dụng có đến đúng đích và nhận phản hồi không?** Source IP/port thật là gì? Destination IP/port sau DNS và NAT là gì? Route chọn tunnel nào? Traffic selector/policy nào bao phủ packet? Firewall/cloud SG/ACL có cho phép cả chiều phù hợp không? Server có listener? SYN-ACK/TLS/HTTP response có về đến client không?

### 1.1. Bảng bằng chứng không được đánh đồng

| Quan sát | Điều chứng minh ở phạm vi hẹp | Điều **không** chứng minh |
| --- | --- | --- |
| Cloud console `Tunnel UP` | Trạng thái health theo cloud VPN service tại thời điểm cập nhật | Route của ứng dụng được chọn và backend reachable |
| IKE_SA `ESTABLISHED` | Peers đã thương lượng IKE control channel | CHILD_SA, đúng traffic selector hoặc gói dữ liệu tới server |
| CHILD_SA `INSTALLED` | IPsec SA phục vụ một hướng/bộ selectors đã cài theo hệ thống | Traffic thật đang match, đúng route, chiều về hoạt động |
| DPD trả lời | VPN peer đáp ứng liveness probes | Một IP trong subnet ở phía sau gateway có thể truy cập |
| BGP `Established` | Phiên TCP/BGP và FSM hoạt động | Prefix đích được quảng bá, chấp nhận, chọn và đưa vào FIB |
| Tunnel encrypted TX tăng | Có lưu lượng qua bộ đếm outbound theo provider/thiết bị | Remote đã decapsulate và chuyển đến server |
| Tunnel RX tăng | Có traffic nhận ở bộ đếm inbound được xem | Đó là reply đúng flow hay app đã trả thành công |
| VPC/VNet flow log `ACCEPT` | Flow được log như được cho phép tại đúng scope | TCP/TLS/HTTP thành công ở mọi hop |
| Client thấy SYN-ACK | Có packet trả lời ở điểm capture client cho connection đó | TLS/HTTP/gRPC thành công |
| Client HTTP 200 đúng request | Một phép thử ứng dụng cụ thể thành công | Mọi prefix/port/endpoint hay thời điểm đều khỏe |

### 1.2. Từ “up” cần đọc kèm nguồn và thời điểm

Một gateway có thể hiển thị tunnel `UP` dựa trên IKE liveness, trạng thái BGP hoặc health của sản phẩm. Cùng lúc thiết bị phía kia có thể gọi phase 1 up nhưng CHILD_SA đang rekey hoặc đường dataplane bị lỗi. Luôn ghi **nhà cung cấp, loại VPN, tên tunnel, bản chất chỉ số health, mốc UTC và nơi đọc**; không lấy ảnh dashboard ở thời điểm T+10 phút thay trạng thái lúc T0.

## 2. Sơ đồ hybrid: nhìn đủ cả hai chiều

Ví dụ giả định: mạng văn phòng `10.20.0.0/16`, subnet ứng dụng cloud `10.80.0.0/16`, source server `10.20.1.10`, destination `10.80.2.20:443`.

~~~text
                  ON-PREMISES                               CLOUD
   +-------------------------+                    +-------------------------+
   | Client 10.20.1.10       |                    | App 10.80.2.20:443      |
   | DNS / TCP / TLS / HTTP  |                    | Listener + guest FW     |
   +------------+------------+                    +-------------^-----------+
                |                                               |
                v                                               |
   LAN ACL / host route / FW                        VPC/VNet route table
                |                                               ^
                v                                               |
   On-prem VPN gateway  == encrypted transit ==  Cloud VPN gateway
   (IKE/IPsec + BGP)        public Internet     (IKE/IPsec + BGP)
                |                                               |
         Public peer A                                    Public peer B

   REQUEST: 10.20.1.10:ephemeral -> 10.80.2.20:443
   REPLY:   10.80.2.20:443      -> 10.20.1.10:ephemeral
~~~

Đây là một sơ đồ **logic**. Cloud gateway có thể nằm ở một attachment/transit hub, VPN concentrator riêng, route-based endpoint hoặc NAT trước firewall. Trong môi trường thật phải vẽ **VPC/VNet/subnet route tables, transit attachments, on-prem VRF, policy routing, firewall zones và NAT** theo topology thực; không mặc định mọi cloud có đúng một gateway và một bảng route.

### 2.1. Chặng trước khi vào tunnel cũng có thể lỗi

Nếu server nguồn có host route tới default gateway sai, hoặc on-prem router không có route đến `10.80.0.0/16`, SYN có thể **chưa bao giờ tới VPN gateway**, dù tunnel đang UP. Tunnel counters không tăng cho flow ấy là dấu hiệu cần xem **đường từ nguồn tới gateway**, nhưng còn phải biết counter có phản ánh đúng selector/nhóm SA hay không.

### 2.2. Sau khi ra tunnel còn nhiều chặng

Cloud VPN gateway decapsulate traffic không đồng nghĩa NIC server đích nhận. Route propagation vào subnet route table có thể thiếu, transit route table có blackhole, security group chặn, network ACL deny, private load balancer chọn backend khác hoặc OS firewall chặn.

### 2.3. Chiều trả lời là một đường độc lập cần vẽ

Một SYN có thể tới destination nhưng SYN-ACK quay theo default route khác, bị ACL stateless chặn ephemeral port, NAT state không khớp hoặc cloud subnet không có route về `10.20.0.0/16`. Khi chỉ nhìn request direction rồi kết luận “tunnel khỏe”, bạn có thể bỏ sót nguyên nhân thực.

## 3. IPsec: IKE_SA, CHILD_SA, ESP và DPD không phải một trạng thái

Trong IPsec kiểu IKEv2 thông thường:

~~~text
IKEv2 negotiation
  IKE_SA_INIT / IKE_AUTH
        |
        v
  IKE_SA established   (control/security association)
        |
        +--- CHILD_SA installed (ESP transport for protected traffic)
                   |
                   +--- traffic selectors / algorithms / lifetimes
                   |
                   v
             Encapsulate -> encrypted transport -> decapsulate
~~~

Một triển khai có thể hiển thị `Phase 1`/`Phase 2` theo cách gọi quen thuộc, nhưng với IKEv2 cần phân biệt **IKE SA và CHILD SA**. IKEv1 có quy trình/terms khác; tránh đọc cả hai giống nhau.

### 3.1. IKE_SA Established chỉ là bước đầu

Nếu IKE_SA established nhưng **CHILD_SA không có** hoặc có selectors khác, chưa có đường dữ liệu IPsec phù hợp cho `10.20.1.10 → 10.80.2.20`. Triệu chứng có thể là timeout, zero encrypted bytes cho flow, lỗi traffic selector negotiation hoặc policy mismatch.

### 3.2. IPsec có hai hướng SA và bộ đếm tương ứng

Trong nhiều cách hiển thị, inbound/outbound SAs, SPIs, bytes/packets, replay/drop counters khác nhau. **Encrypted TX tăng mà RX không tăng** có thể gợi ý thiếu return traffic hoặc peer không gửi, nhưng không tự chứng minh drop trong Internet. Cần phân biệt bộ đếm **trên tunnel nào, SA nào, direction nào**, có traffic nền/keepalive hay không, trước và sau một probe được kiểm soát.

### 3.3. DPD/keepalive chứng minh peer liveness, không chứng minh subnet liveness

DPD (Dead Peer Detection) xác nhận sự sống của **VPN peer**, không ping từng server trong mạng phía sau. NAT keepalive giúp giữ một mapping UDP/NAT-T, cũng không chứng minh Service/TCP reachable. Tunnel có thể lên và báo peer alive trong khi route tới subnet bị rút hoặc backend chết.

### 3.4. IKE, ESP và NAT Traversal nhìn thấy ở lớp ngoài

Các transport thường gặp:

| Chức năng | Dạng thường gặp | Lưu ý |
| --- | --- | --- |
| IKE | UDP/500 | Có thể đổi sang UDP/4500 khi NAT-T |
| NAT Traversal | UDP/4500 | Có thể mang IKE và ESP-in-UDP |
| ESP native | IP protocol 50 | **Không phải TCP/UDP port 50** |
| AH | IP protocol 51, ít dùng trong triển khai VPN phổ biến | Không suy hỗ trợ mặc định |
| Inner application | TCP/443, ICMP, UDP/53... | Bị mã hóa trên IPsec outer transit |

Một packet capture **trên public WAN trước/sau IPsec encapsulation** thường thấy outer peer addresses và ESP/UDP4500, **không đọc được inner TCP destination/HTTP payload**. Capture **ở LAN/private interface sau decapsulation** có thể thấy inner IP tuple nếu được phép.

### 3.5. Rekey và SA lifetimes gây lỗi ngắt quãng

IKE_SA/CHILD_SA có thời hạn, được rekey và thay SPIs. Nếu lỗi chỉ xuất hiện tại các chu kỳ đều đặn hoặc sau failover, cần xem **rekey overlap, lifetimes, proposed algorithms, NAT state, DPD, clock, replay counters và peer logs**. Không coi một lần `UP` giữa hai lần rekey là chứng minh tunnel không từng gián đoạn.

## 4. Route-based VPN và policy-based VPN: chỗ nào chọn gói được bảo vệ?

### 4.1. Route-based VPN

Route-based VPN thường dùng **virtual tunnel interface (VTI), XFRM interface hoặc cơ chế route association** để đưa packets vào tunnel dựa trên routing/policy routing. IPsec traffic selectors trong một số thiết kế có thể rộng (ví dụ `0.0.0.0/0`), còn **route tables** quyết định những traffic nào đi vào interface. Nhưng cách triển khai tùy thiết bị/cloud.

~~~text
Source 10.20.1.10
     |
     v
Route lookup: 10.80.2.20 -> tunnel interface vti0
     |
     v
IPsec SA/selectors match -> encrypted outer peer
     |
     v
Cloud gateway -> subnet route -> 10.80.2.20
~~~

Một tunnel interface `UP` không chứng minh route `10.80.0.0/16` đã trỏ tới đó. Nếu route dài hơn `10.80.2.0/24` trỏ nơi khác, **longest-prefix match** có thể kéo traffic ra ngoài tunnel.

### 4.2. Policy-based VPN

Policy-based VPN chọn traffic bằng **encryption domain/traffic selectors** theo bộ source/destination prefixes/protocol có thể kèm ports tùy implementation. Nếu kết nối thử từ `10.20.1.10` tới `10.80.2.20` không thuộc selector pair thực, một CHILD_SA tồn tại cho prefixes khác **không giúp flow ấy chạy được**.

Ví dụ chỉ để đọc logic:

~~~text
CHILD_SA selectors hợp lệ:
  local  10.20.0.0/16
  remote 10.80.0.0/16

Flow A: 10.20.1.10 -> 10.80.2.20    match
Flow B: 10.30.1.10 -> 10.80.2.20    no match
~~~

Không tự thay selectors hoặc mở `0.0.0.0/0` khi thiếu quyền; thay đổi có thể kéo lưu lượng không mong muốn vào tunnel, gây bất đối xứng và ảnh hưởng bảo mật.

### 4.3. Phân biệt selectors với firewall rules

Một packet có thể **match IPsec selector** nhưng bị LAN firewall deny trước khi vào gateway hoặc cloud security group deny sau decapsulation. Ngược lại, firewall allow vẫn không giúp packet **không match selector** được mã hóa. Hai nhóm kiểm tra hoàn toàn khác nhau.

### 4.4. Đừng trộn route-based IPsec với WireGuard AllowedIPs

Với WireGuard, cấu hình `AllowedIPs` thường tham gia **cryptokey routing** — quyết định peer phù hợp và source IP acceptance, khác ngữ nghĩa với IKE/CHILD_SA traffic selectors. WireGuard handshake gần đây và `latest handshake` cũng **không chứng minh ứng dụng sau peer reachable**. Phải đọc theo đúng loại tunnel đã được triển khai, không áp toàn bộ IKEv2 commands vào WireGuard/OpenVPN/TLS VPN.

## 5. BGP Established vẫn có thể không có route đến subnet đích

BGP chạy trên TCP giữa các peers để trao đổi reachability information. **BGP neighbor Established** mới nói phiên đã thiết lập; còn cần kiểm tra **prefix được quảng bá, nhận, chấp nhận, chọn best, cài vào routing/FIB, truyền/propagate qua các bảng cloud và thực sự được sử dụng bởi source subnet**.

~~~text
On-prem routing policy                     Cloud routing policy
  local 10.20.0.0/16                            cloud 10.80.0.0/16
          |                                               |
          v                                               v
     BGP advertised ---> tunnel session ---> BGP received
          |                                               |
     Filter/prefix-list                              Import policy
          |                                               |
     Best-path selection                           Best-path selection
          |                                               |
     FIB/VRF/routing table                        Cloud route propagation
          |                                               |
          +------------ actual IP dataplane ---------------+
~~~

### 5.1. Ba bảng route không nên gộp làm một

1. **BGP Adj-RIB-In/Out hoặc received/advertised route view:** peer đã gửi/nhận gì, trước/sau filter tùy CLI.
2. **Local RIB/best route:** router đã chọn đường nào sau policies, preference/metric/local-pref/AS path?
3. **FIB và cloud subnet/transit route table:** packet từ **đúng source/interface/VRF/subnet** sẽ được forward đi đâu?

BGP nhận `10.80.0.0/16` không có nghĩa kernel/router đã dùng nó nếu có route tốt hơn, filter, invalid next hop hoặc cloud route propagation chưa bật.

### 5.2. Static VPN và BGP VPN có hành vi khác nhau

Với **static routes**, không có BGP session để kiểm tra; cần xem static prefix ở hai bên, return route và priority. Với **dynamic BGP**, prefixes có thể bị withdraw hoặc đường best thay đổi trong lúc tunnels vẫn up. Không cố chẩn đoán BGP khi sản phẩm/VPN đang dùng static routing.

### 5.3. Route dài hơn và đường đen (blackhole)

Nếu `10.80.0.0/16` đi qua VPN nhưng `10.80.2.0/24` trỏ tới transit attachment sai hoặc route blackhole, host `10.80.2.20` có thể unreachable. Longest-prefix match chọn **prefix dài nhất**, trước khi so metric trong nhiều hệ thống. Phải đọc đúng routing domain/subnet/VRF, không chỉ tìm xem route /16 có tồn tại.

### 5.4. BGP health khác reachability per-port

Ngay cả khi route về `10.80.2.0/24` có trong FIB, TCP/443 còn phụ thuộc cloud SG, guest firewall, app bind và reply. BGP ping/keepalive có thể dùng địa chỉ tunnel/link-local, nên không chứng minh IP private của server đích reachable.

## 6. Đường trả lời, route bất đối xứng và NAT

Một flow TCP cần cả hai chiều:

~~~text
Source socket:
  10.20.1.10:52018 --> 10.80.2.20:443     SYN
                         via Tunnel A
Backend socket:
  10.80.2.20:443 --> 10.20.1.10:52018     SYN-ACK
                         must reach source through valid return path
~~~

Nếu cloud subnet route chỉ biết local VPC CIDR và không có route `10.20.0.0/16` tới VPN/transit gateway, SYN có thể **tới server**, nhưng SYN-ACK đi default Internet route/sai attachment hoặc bị drop. Tunnel A UP không tự bảo đảm chiều về.

### 6.1. Asymmetric routing không luôn bị lỗi, nhưng cần state phù hợp

Một số topology dùng hai tunnels hoặc ECMP để chia tải. Gói SYN đi Tunnel A, reply đi Tunnel B **có thể vẫn hợp lệ** nếu routing/cryptographic policies và stateful devices cho phép, nhưng có thể bị firewall/NAT state drop nếu chỉ thấy một chiều. Không khẳng định mọi asymmetric path đều lỗi; xác minh actual statefulness và policies.

### 6.2. NAT có thể thay đổi cả selectors và firewall match

Ví dụ source on-prem `10.20.1.10` bị SNAT thành `172.20.10.10` trước IPsec:

~~~text
App view:
  10.20.1.10:52018 -> 10.80.2.20:443

VPN/cloud view:
  172.20.10.10:some-port -> 10.80.2.20:443
~~~

Traffic selectors, BGP return prefix, security rules và flow-log filters có thể cần sử dụng **translated IP/prefix** theo vị trí. Đừng chỉ lọc `10.20.1.10` ở cloud logs và kết luận flow không đến.

### 6.3. Overlapping CIDR trong hybrid

Nếu on-prem và cloud đều có `10.0.0.0/16`, router/client có thể ưu tiên local/on-link route cho cloud destination hoặc route advertisements bị chặn vì overlap. VPN tunnel vẫn UP. Những phương án thiết kế như **renumbering, non-overlapping prefixes hoặc controlled NAT** cần xét đầy đủ các tác động; không sửa cloud CIDR/route bừa bãi giữa incident.

### 6.4. Giới hạn TTL/hop và policy routing

Host có thể có routing tables/VRFs khác nhau, policy routing theo source/marks hoặc process-bound interface. Một phép `ip route get` đơn giản không luôn giống đường của ứng dụng có source bind/VRF/container namespace. Ghi **đúng source IP, netns và policy routing context**.

## 7. Traffic selectors, SG/NACL, guest firewall và app listener

Để ứng dụng `10.20.1.10 → 10.80.2.20:443` thực sự thành công, các điều kiện sau có thể đều phải đúng:

| Lớp | Điều kiện cần kiểm tra | Ví dụ lỗi dù tunnel UP |
| --- | --- | --- |
| Source OS/app | Actual destination, source IP, route, proxy | Client dùng IPv6/HTTP proxy ngoài tunnel |
| On-prem LAN | Internal ACL, VRF, firewall zones | Chặn subnet cloud từ user VLAN |
| VPN gateway | Traffic selector, SA, route/interface | CHILD_SA chỉ bao phủ subnet khác |
| BGP/static | Prefix advertisement, accepted/best/FIB | Cloud route chưa propagate vào subnet |
| Underlay | IKE/ESP/NAT-T transport, fragmentation | ESP blocked hoặc UDP4500 bị lọc |
| Cloud gateway/transit | Attachment, route table, association | Cloud VPN UP nhưng transit route blackhole |
| Cloud subnet | Route chiều đi/về | Subnet đích không có route về on-prem |
| Cloud SG/NSG | Ingress TCP/443 từ actual translated source | SG chỉ cho CIDR cũ |
| Subnet ACL | Both directions, ephemeral ports nếu stateless | Reply port 52018 bị deny |
| Guest OS firewall | Local rule/process/interface | TCP SYN tới VM nhưng OS drop |
| Application | Bind IP:port, protocol, TLS, HTTP | Process chỉ listen 127.0.0.1 hoặc TLS cert sai |

### 7.1. Stateful và stateless phải phân biệt theo sản phẩm

Một stateful security group thường cho phép return traffic theo state của connection, nhưng subnet ACL kiểu stateless có thể cần rule riêng cho cả hai chiều. Cloud providers có **semantics và rule evaluation khác nhau**; không áp câu “một SG accept là mọi chặng accept” hay áp máy móc quy tắc AWS cho Azure/GCP.

### 7.2. ICMP không đại diện mọi ứng dụng

`ping` có thể fail vì ICMP bị chặn dù TCP/443 vẫn chạy. Ngược lại, ping thành công tới server đích **không chứng minh port 443 đang listen**, certificate hợp lệ hoặc HTTP service khỏe. Mỗi phép thử phải có **protocol và port** tương ứng với triệu chứng gốc.

### 7.3. Không phải mọi tunnel mang toàn bộ traffic

Một tunnel VPN site-to-site có thể chỉ route các private prefixes; `curl` tới public hostname của service cloud có thể đi **qua Internet trực tiếp**, thành công mà không sử dụng tunnel. Để thử VPN, phải biết hostname đã resolve đến **private IP thực cần đi qua tunnel** và capture/route chứng minh đường đi phù hợp.

## 8. DNS, nguồn phép thử và đích thật: đừng kiểm tra nhầm đường

Một ứng dụng có thể gọi `api.internal.example.test`, không phải trực tiếp một IP. **Đường VPN chỉ tham gia nếu địa chỉ mà ứng dụng thật dùng được route qua VPN**. Nếu split-horizon DNS trả địa chỉ public thay vì private, client có thể đi Internet; kết quả `curl` tốt không chứng minh tunnel mang được traffic.

### 8.1. Kiểm tra theo thứ tự tên → IP → route → TCP

~~~text
App URL: https://api.internal.example.test:443
        |
        v
DNS record thực tại máy nguồn
  A 10.80.2.20
  AAAA? Có hay không?
        |
        v
Source socket: 10.20.1.10:52018 -> 10.80.2.20:443
        |
        v
Local routing/VRF: next hop tới on-prem VPN gateway?
        |
        v
Gateway SA + tunnel routing + cloud subnet route
        |
        v
Backend TCP/443 -> TLS -> HTTP response
~~~

Cần ghi **DNS answers tại nơi thực thi ứng dụng**, không chỉ từ laptop quản trị hoặc debug host ở subnet khác. Resolver cache, split DNS, hosts override, HTTP proxy và IPv4/IPv6 selection có thể làm ứng dụng dùng IP khác phép `nslookup`.

### 8.2. DNS OK chưa chứng minh VPN OK

Nếu DNS trả `10.80.2.20` đúng, bước kế là route/connect. Một record A hợp lệ không bảo đảm cloud subnet route biết mạng on-prem hay security group cho phép TCP/443.

### 8.3. DNS fail cũng có thể do tunnel

Nếu DNS resolver nằm **ở phía bên kia VPN**, chính DNS UDP/TCP 53 cần route/selectors/policy hai chiều. Một NXDOMAIN từ DNS không giống timeout do không tới resolver. Phân biệt:

| Dấu hiệu | Hướng điều tra |
| --- | --- |
| `NXDOMAIN` | Tên/zone/split-horizon/search suffix |
| `SERVFAIL` | Resolver/upstream/authoritative failure |
| DNS timeout | Reachability tới resolver, UDP/TCP 53, VPN route/policy |
| A trả private IP nhưng TCP timeout | VPN data path, cloud route, security, application |
| A trả public IP ngoài VPN | DNS split view, proxy/destination selection |
| A OK, AAAA timeout | Dual-stack routing/selectors/IPv6 policy |

Không sửa BGP vì DNS trả NXDOMAIN có câu trả lời hợp lệ, cũng không restart DNS vì TCP/443 timeout sau khi đã resolve đúng.

### 8.4. Phải bắt đầu từ đúng mạng nguồn

Một probe từ **VPN gateway** có thể dùng source IP của gateway (ví dụ `169.254.x.x` link-local/BGP address hoặc WAN/loopback), không giống source server `10.20.1.10`. Cloud firewall/traffic selector có thể cho gateway nhưng không cho server. Ngược lại probe từ một cloud bastion đến backend hoàn toàn nội bộ VPC, **không đi qua VPN**.

Trong biên bản cần nêu **source device/netns, source IP thực, subnet/VRF, interface, NAT policy và test target**. Không dùng câu “gateway ping được nên người dùng chắc phải vào được”.

## 9. Hai tunnel VPN, HA, BGP failover và ECMP

Nhiều kết nối hybrid có **hai hoặc nhiều tunnels/peers** để dự phòng hoặc chia tải. Cả hai đều báo UP nhưng không nhất thiết cùng được chọn cho mọi flow.

~~~text
       On-prem source 10.20.1.10
                    |
            On-prem routing
                /       \
           Tunnel A   Tunnel B
           (UP)       (UP)
             \         /
              Cloud gateway/transit hub
                       |
                  Cloud subnet
                       |
                Backend 10.80.2.20
~~~

### 9.1. Tunnel UP không chứng minh tunnel được dùng

Thiết bị có thể chọn Tunnel A làm best route, Tunnel B làm backup. TX/RX counters trên B không tăng với application flow là hợp lý. Khi A lỗi, BGP/route convergence có thể mất thời gian; application TCP connections cũ có thể timeout dù đường mới đã sẵn sàng.

### 9.2. ECMP có thể làm các flows khác nhau đi đường khác nhau

Trong cấu hình hỗ trợ ECMP, routing hash theo tuple hoặc kết hợp headers có thể chọn tunnel khác giữa các connections. Một `ping` hoặc một TCP test thành công chỉ kiểm tra **flow được hash vào một nhánh**, không bảo đảm nhánh còn lại khỏe. Đồng thời, việc gateway dùng hai tunnels không có nghĩa packets **một TCP flow** bị chia ngẫu nhiên từng packet; behavior phụ thuộc implementation.

### 9.3. Chiều đi A, chiều về B

Asymmetric route có thể hoạt động nếu cloud/on-prem policies và state của thiết bị hỗ trợ, nhưng với một số firewall stateful hoặc NAT per-tunnel, reply qua B có thể drop dù A UP. Ghép traffic theo **source/dest 5-tuple, selected tunnel, ingress/egress counters và NAT state** từng phía.

### 9.4. Failover test là thay đổi vận hành, không phải phép kiểm mặc định

Cố tình shutdown Tunnel A, withdraw BGP prefix hoặc đổi preference trên production là **change** có thể gián đoạn traffic. Không làm như bước chẩn đoán đầu tiên; nên đọc route/health/events và dùng thiết lập lab/canary được phê duyệt nếu thật sự phải xác minh failover.

### 9.5. BGP Established trên hai tunnels vẫn có thể thiếu prefix

Một BGP neighbor có TCP session hoạt động nhưng **received routes bằng 0**, route-map filter prefix hoặc next hop không reachable. Lấy bằng chứng theo mỗi neighbor: advertised/received/accepted/best, RIB/FIB, cloud route propagation/association. Không suy từ hai chấm xanh dashboard rằng ứng dụng có hai đường tốt.

## 10. MTU và PMTUD: tunnel UP, TCP nhỏ được nhưng payload lớn treo

IPsec encapsulation, NAT-T, GRE/VXLAN và các lớp overlay khác tăng overhead, làm **effective path MTU cho inner packet nhỏ hơn link MTU của underlay**. Vì vậy một đường VPN có thể cho phép DNS/ping nhỏ và TCP SYN, nhưng **TLS certificate flight, HTTP POST lớn hoặc truyền file** gặp retransmission/timeout.

### 10.1. Phân biệt các kích thước quan trọng

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| Link MTU | Kích thước IP packet tối đa theo interface cụ thể |
| Inner IP MTU | Kích thước IP packet trước khi tunnel encapsulate |
| Outer packet size | Inner + ESP/UDP/NAT-T/outer IP và overhead khác |
| Path MTU/PMTU | Kích thước packet lớn nhất đi xuyên end-to-end path |
| TCP MSS | Payload TCP segment tối đa được quảng bá/thương lượng, phụ thuộc IP/TCP headers |
| ICMP Echo payload | Kích thước data của ping, **khác tổng IP packet size** |

**Không có một con số overhead IPsec cố định cho mọi VPN**: khác theo IPv4/IPv6 outer headers, ESP transform/algorithms/padding, NAT-T UDP, tunnel mode và thiết bị. Không tự lấy `1500 - 60` thành tunnel MTU chuẩn cho mọi cluster.

### 10.2. Phép thử size-specific cần tính header đúng

Với IPv4 thông thường **không IP options** và ICMP Echo, tổng IP size bằng payload + IPv4 header 20 + ICMP header 8. Do đó MTU 1500 trên **đường không thêm overhead** có thể tương ứng Echo payload 1472. Nhưng trên tunnel path effective PMTU thấp hơn; kết quả phải đo chứ không đoán.

Trên Linux iputils thường dùng:

~~~bash
# Chỉ với đích được cho phép và ICMP được phép; giới hạn 3 gói.
# -M do đặt DF theo cách thử PMTU trên IPv4.
ping -4 -M do -s 1300 -c 3 -W 2 10.80.2.20

# Tăng/giảm kích thước trong phạm vi thử nghiệm được duyệt.
# timeout không tự chứng minh MTU; ICMP có thể bị firewall chặn.
~~~

**Không chạy `ping -f` trên Linux để thử DF**: trên Linux nó có nghĩa flood ping; `-f` trên Windows mới thường dùng cho IPv4 Don't Fragment, khác cú pháp.

### 10.3. IPv6 có ICMPv6 Packet Too Big

IPv6 routers không phân mảnh transit packets; nguồn cần PMTUD/PLPMTUD phù hợp và ICMPv6 Packet Too Big khi có. Nếu chỉ IPv6 qua hybrid tunnel lỗi ở payload lớn, kiểm tra **IPv6 routes, selectors, firewalls và ICMPv6 PTB**, không coi tunnel IPv4 UP là bằng chứng VPN IPv6 hoạt động.

### 10.4. MTU black hole khác thiếu route hoàn toàn

- **Thiếu route/selector:** ngay cả TCP SYN nhỏ có thể không qua.
- **PMTU black hole:** SYN/TCP handshake có thể thành công; payload lớn hoặc TLS handshake nhiều bytes bị treo.
- **Application read timeout:** TCP/TLS đã chạy, backend chậm; không nhất thiết MTU.

Muốn kết luận PMTU cần packet sizes, DF/ICMP PTB, retransmission pattern và capture ở các điểm được phép. **MSS clamping, giảm MTU, mở ICMP** là đề xuất thay đổi cần owner và validation, không tự thực hiện trên production.

## 11. Công cụ Linux: đọc route, socket, tunnel và IPsec

Các lệnh dưới phù hợp **Linux on-prem host hoặc VPN gateway** khi được cấp quyền. Không có một lệnh áp cho mọi gateway appliance; nếu sử dụng firewall/router thương mại, dùng câu lệnh read-only tương đương trong tài liệu của thiết bị.

### 11.1. Xác định source, route và policy routing

~~~bash
# Quan sát cấu hình local, không sửa.
ip -br address
ip route show
ip rule show

# Kết quả từ đúng máy nguồn, đúng network namespace.
ip route get 10.80.2.20

# Khi 10.20.1.10 thật sự là địa chỉ local được phép:
ip route get 10.80.2.20 from 10.20.1.10

# Nếu có policy table/VRF, cần kiểm tra table/VRF tương ứng.
~~~

Nhìn **dev, via, src và table/rule** (nếu có) để biết route decision tại source. `ip route get` không chứng minh packet đã được IPsec encrypt hoặc cloud backend nhận; kernel routing còn có thể khác actual app flow khi dùng policy routing, marks, netns, proxy hay source bind.

### 11.2. Đọc trạng thái IPsec theo implementation

Ví dụ với strongSwan và quyền phù hợp:

~~~bash
# Chỉ là truy vấn status, không sửa SA/config.
sudo swanctl --list-sas

# Một số môi trường dùng ipsec statusall thay cho swanctl.
sudo ipsec statusall
~~~

Quan sát IKE_SA/CHILD_SA, traffic selectors, SPIs, lifetimes/rekey, bytes/packets và trạng thái DPD nếu tool thể hiện. **Không chạy** các lệnh dump secrets/private keys; output có thể lộ peer identifiers, IP topology, cert metadata hoặc đường hầm nội bộ, cần che thông tin trong báo cáo.

Ở Linux, `ip xfrm policy` có thể giúp quan sát selectors khi có quyền, nhưng **không tùy tiện dump `ip xfrm state`**, vì tùy môi trường nó có thể hiển thị thông tin mật mã/key material; ưu tiên công cụ status đã được phê duyệt.

### 11.3. Counter interface tunnel chỉ là một manh mối

~~~bash
# Nếu thiết bị thật dùng VTI/interface tên vti0.
ip -s link show dev vti0

# Cần ghi baseline, thực hiện một probe an toàn, rồi đọc lại.
# Nếu interface không tồn tại, xác minh tunnel type trước khi kết luận.
~~~

Một số route-based VPN dùng XFRM interfaces, một số gateways không expose Linux interfaces cho operator. Không thấy `vti0` **không** chứng minh tunnel hỏng.

### 11.4. Socket và listener trên đúng đầu cuối

~~~bash
# Trên source host:
ss -tn

# Trên backend khi được phép và có Linux shell:
ss -lnt
~~~

Socket `ESTAB` có thể chứng minh một kết nối TCP tồn tại nhưng không chứng minh TLS/HTTP request thành công. Không thấy port 443 LISTEN có thể do listener ở container/netns khác, proxy/backend IP khác hoặc process thật không listen; cần xác minh điểm quan sát trước.

## 12. Công cụ Windows: route decision và TCP, không nhầm ping flag

Trong Windows PowerShell, trên **máy nguồn đúng subnet**:

~~~powershell
# Chỉ đọc IP và route.
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4

# Tìm route được Windows chọn tới đích nếu cmdlet có sẵn.
Find-NetRoute -RemoteIPAddress 10.80.2.20

# DNS theo góc nhìn Windows client.
Resolve-DnsName -Name api.internal.example.test -Type A

# Kiểm tra đúng TCP port có giới hạn mặc định của cmdlet.
Test-NetConnection -ComputerName 10.80.2.20 -Port 443 -InformationLevel Detailed

# Xem socket nếu cần.
Get-NetTCPConnection -RemoteAddress 10.80.2.20 -ErrorAction SilentlyContinue
~~~

### 12.1. Test-NetConnection trả gì?

`TcpTestSucceeded: True` cho biết phép kiểm connect TCP từ máy chạy lệnh tới IP:port đã thành công theo điều kiện test. Nó **không** chứng minh HTTP/TLS certificate hợp lệ, hay app khác (chạy qua proxy/credential khác) thành công.

### 12.2. Cú pháp DF của Windows khác Linux

~~~powershell
# -f: đặt DF cho IPv4 ping trên Windows.
# -l: ICMP Echo data size (bytes).
# -n 3: số Echo probes.
ping -4 -f -l 1300 -n 3 10.80.2.20
~~~

Giới hạn ICMP và firewall có thể khiến timeout; **không lấy ping fail làm bằng chứng tunnel xuống**. `tracert -d 10.80.2.20` có thể cho một số hops, nhưng routers/VPNS có thể không phát Time Exceeded; dấu * không tự là packet loss của ứng dụng.

### 12.3. Windows VPN client khác site-to-site gateway

Nếu nguồn là Windows user laptop dùng remote-access VPN, routes/DNS/split-tunnel policy có thể được áp vào **từng client**, khác site-to-site tunnels trên gateway. Đừng dùng lệnh gateway/BGP để chẩn đoán một client không có BGP session. Kiểm tra profile VPN, routes và effective source IP trong phạm vi cho phép.

## 13. Truy vấn cloud control-plane chỉ đọc (ví dụ mẫu)

Những ví dụ sau minh họa **cách thu trạng thái**, không phải lệnh bắt buộc cho mọi provider. Dùng đúng cloud account/project/subscription, region, IDs và quyền IAM tối thiểu. Lệnh đọc metadata **không chứng minh data path đã thành công**; console health cũng không thay thế packet/flow evidence.

### 13.1. AWS: VPN telemetry và route tables

~~~bash
# Chỉ đọc; thay IDs giả định bằng IDs thật khi có quyền.
aws ec2 describe-vpn-connections \
  --vpn-connection-ids vpn-0123456789abcdef0 \
  --region ap-southeast-1

aws ec2 describe-route-tables \
  --route-table-ids rtb-0123456789abcdef0 \
  --region ap-southeast-1

# Nếu dùng transit gateway, xem attachment/route table phù hợp.
aws ec2 describe-transit-gateway-route-tables \
  --transit-gateway-route-table-ids tgw-rtb-0123456789abcdef0 \
  --region ap-southeast-1
~~~

Trong AWS, VPN connection có thể có nhiều tunnels; trạng thái của một tunnel khác trạng thái BGP routes/attachment. VPC subnet route table khác Transit Gateway route table. **Một TGW route table được mô tả không tự liệt kê đầy đủ effective routes**; nếu cần routes phải dùng cơ chế tìm/đọc route thực thích hợp. Không kết luận VPC subnet đã nhận route chỉ từ VPN telemetry.

### 13.2. Azure: connection, gateway và route table

~~~bash
# Các tên chỉ minh họa. Chạy trong subscription đã xác nhận.
az network vpn-connection show \
  --resource-group RG-HYBRID \
  --name conn-onprem

az network vnet-gateway show \
  --resource-group RG-HYBRID \
  --name gw-hybrid

az network route-table route list \
  --resource-group RG-HYBRID \
  --route-table-name rt-app-subnet
~~~

Route table resources và **effective routes của NIC/subnet** có thể khác khi có system/BGP/UDR routes; lệnh liệt kê routes được cấu hình trong bảng chưa tự đủ để biết đường được chọn. Azure Virtual WAN, VPN Gateway, private endpoints và NVA firewalls có topology khác nhau, phải vẽ đúng thực tế.

### 13.3. Google Cloud: tunnel và Cloud Router status

~~~bash
# Chỉ đọc thông tin trong project và region được phép.
gcloud compute vpn-tunnels describe vpn-tunnel-a \
  --region=asia-southeast1 \
  --project=example-project

gcloud compute routers get-status cloud-router-a \
  --region=asia-southeast1 \
  --project=example-project
~~~

HA VPN tunnel health, BGP peers/advertised/learned routes và VPC effective routes là các lớp riêng. Không suy từ một tunnel status rằng Cloud Router đã inject đúng prefix tới mọi workload route domain. Các region/project names là ví dụ.

### 13.4. Bảo mật dữ liệu route/VPN

Cloud CLI có thể trả peer public IPs, BGP ASN, route CIDRs, certificate references và identifiers nhạy cảm. Chỉ xuất **trường cần thiết** vào incident report và che thông tin theo chính sách; tuyệt đối không chia sẻ PSK, private keys, full gateway configs hoặc access credentials.

## 14. Packet capture: dưới và trên IPsec là hai thế giới khác nhau

Một packet đi qua IPsec có **inner** IP packet (ứng dụng), **outer** IPsec transport (tunnel peer addresses) và có thể NAT-T UDP encapsulation.

~~~text
On-prem LAN:                  Underlay WAN:                Cloud subnet:
  10.20.1.10 -> 10.80.2.20     peer-A -> peer-B             10.20.1.10 -> 10.80.2.20
  TCP SYN / TLS / HTTP         ESP or UDP/4500              TCP SYN / TLS / HTTP
        |                           |                              |
  Capture point L              Capture point W             Capture point C
        |                           |                              |
  See inner headers       Usually encrypted inner          See decapsulated inner
~~~

### 14.1. WAN capture chỉ chứng minh outer packets ở điểm đo

~~~bash
# Chạy trên đúng WAN interface đã được phép, chỉ packet headers,
# tối đa 10 giây / 120 packets. BPF cho IPv4 ESP hoặc UDP IKE/NAT-T.
sudo timeout -s INT 10 tcpdump -ni wan0 -c 120 -s 96 \
  'udp port 500 or udp port 4500 or ip proto 50'
~~~

Lệnh này **không** hiển thị rõ destination `10.80.2.20:443` khi inner packet đã được mã hóa, cũng không giải mã ESP. `ip proto 50` chỉ áp cho IPv4 outer; với IPv6/native ESP cần filter phù hợp theo công cụ/provider. Tên interface `wan0` là placeholder, không mặc định tồn tại.

### 14.2. LAN/private-side capture để thấy inner TCP

~~~bash
# Ở đúng LAN/private interface trước encrypt hoặc sau decrypt;
# tối đa 12 giây / 150 packets, không thu full payload.
sudo timeout -s INT 12 tcpdump -ni lan0 -c 150 -s 128 \
  'host 10.20.1.10 and host 10.80.2.20 and (tcp port 443 or icmp)'
~~~

Nếu NAT diễn ra trước/giữa capture points, filter phải dùng **pre-NAT hoặc post-NAT IP tuple** tương ứng. Nếu destination qua L7 LB, backend port/connection khác; đừng chỉ dùng cùng filter từ client ở backend rồi nói không thấy traffic.

### 14.3. Phân biệt mất dữ liệu thu thập với mất packet mạng

`tcpdump` có thể báo `packets dropped by kernel`. NIC/driver/SPAN/copy/mirror collector cũng có thể bỏ bản sao trước khi tcpdump đếm. Một PCAP không có SYN-ACK khi capture bị drop **không chứng minh** packet bị rơi trong VPN. Ghi interface, filter, snaplen, UTC, capture health và counters.

### 14.4. Không thay đổi thiết bị để capture cho dễ

Không tự xóa SA, tắt encrypt, bật promiscuous mode diện rộng, tắt checksum offload, đặt firewall `accept any` hoặc gửi lưu lượng tải lớn chỉ để tạo capture. Nếu quyền mạng hạn chế, dùng logs/counters/flow telemetry hiện có và báo rõ giới hạn.

## 15. Counters, logs và correlation: đọc đúng thứ tự

Một incident thường cần ba lớp bằng chứng:

1. **Control plane:** tunnel/IKE/CHILD_SA/BGP status, route policy, cloud tables.
2. **Dataplane network:** encrypted TX/RX, ESP/NAT-T traffic, LAN/private-side SYN/SYN-ACK, firewall/cloud flow logs.
3. **Application:** TCP connect result, TLS handshake, HTTP/gRPC status, server listener/logs.

### 15.1. Counter delta, không chỉ đọc giá trị tích lũy

Nếu gateway TX bytes hiển thị 200 GB, điều đó có thể là traffic từ nhiều workloads suốt nhiều ngày. Hãy ghi baseline **t0**, thực hiện một probe an toàn được phép, ghi **t1** và so delta theo **đúng tunnel/SA/direction**. Tuy nhiên delta vẫn có thể gồm traffic nền, DPD/NAT-T hoặc SA rekey tùy counter semantics; nó là manh mối, không phải proof ứng dụng đến đích.

### 15.2. Mẫu bảng đo giữa hai gateways

| Điểm | Trước probe | Sau probe | Phát biểu an toàn |
| --- | --- | --- | --- |
| Client SYN counter | 0 | 1 | Client đã phát SYN theo công cụ |
| On-prem LAN capture | chưa đo | SYN thấy | Packet tới capture point L |
| VPN outbound encrypted packets | 1000 | 1001 | Có outbound traffic trên SA/counter được đo |
| Cloud inbound decap counter | 500 | 501 | Một packet đã được decap theo counter ấy |
| Backend guest capture | chưa đo | không thấy | **Chưa quan sát** tại capture point, cần kiểm tra health |
| Backend application log | 0 | 0 | Không thấy request được app log; chưa biết TCP/TLS stage |
| Cloud return route | thiếu route tới 10.20/16 | chưa đổi | Giả thuyết reply path chưa đủ |

Đừng lấy những ví dụ giả định trong bảng làm “bằng chứng thật”. Ở hệ thống thực cần đồng hồ/counters, metadata, timestamps và xác định traffic độc lập.

### 15.3. Khi encrypted TX tăng nhưng RX bằng 0

Các giả thuyết gồm: peer chưa nhận outer ESP/UDP4500, selector/SA decrypt issue, remote không gửi reply, downstream firewall/route drop, hoặc counter view khác. Test **inner SYN có được cloud gateway decap và tới NIC backend hay không**; không chỉ restart tunnel.

### 15.4. Khi RX tăng nhưng app fail

Có thể cloud gateway đã nhận traffic nhưng app server không có listener, SG/ACL/guest firewall chặn, NAT sai hoặc TLS/HTTP lỗi. Thứ tự điều tra chuyển từ outer tunnel sang **private route → backend socket → application protocol**.

### 15.5. Không lộ secrets khi đọc IPsec logs

IKE logs có thể in peer identity, proposals, certificates, traffic selectors, public IPs và đôi khi cấu hình nhạy cảm. Không paste toàn bộ logs chứa credentials; không dump PSK/private key, không gửi `ip xfrm state` hoặc profile VPN nguyên văn lên kênh không bảo mật.

## 16. Ma trận triệu chứng để chọn phép kiểm tiếp theo

| Triệu chứng người dùng | Điều **chưa được chứng minh** | Điểm kiểm tra ưu tiên |
| --- | --- | --- |
| Tunnel UP nhưng tất cả private IPs đều timeout | Route/source/SA/selectors đã đúng | Source route, gateway route, selectors, cloud prefixes |
| IKE UP, không có CHILD_SA | Có dataplane IPsec | IKE negotiation/Phase 2/CHILD_SA logs |
| CHILD_SA UP, outbound encrypted TX=0 khi probe | Traffic đến VPN và match SA | Source route/VRF, selector, gateway LAN |
| Encrypted TX tăng, cloud RX không tăng | Outer ESP/NAT-T tới peer và decrypt | Underlay, peer IP, UDP4500/ESP, SA/replay/log |
| Cloud RX tăng, backend không thấy SYN | Cloud route/NAT/SG/ACL tới backend | VPC/VNet effective route, backend NIC flow/capture |
| Backend thấy SYN và gửi SYN-ACK, client timeout | Reply đã về nguồn | Return route, cloud/on-prem ACL, NAT state, capture nguồn |
| TCP/443 connect được, TLS fail | VPN ở các tầng ứng dụng đã hoàn chỉnh | SNI, trust, mTLS, cipher, backend logs |
| Ping fail nhưng HTTPS OK | Tunnel hỏng | Không cần sửa ICMP; ghi policy khác giao thức |
| Ping nhỏ OK, TLS payload lớn treo | MTU phù hợp | TCP size/DF/PMTU, ICMP PTB, tunnel overhead |
| Chỉ một subnet on-prem lỗi | Toàn VPN hỏng | Source-specific route, NAT, selectors, SG/ACL |
| Chỉ một backend cloud lỗi | VPN tunnel hỏng | Destination subnet route, SG, listener/host firewall |
| Tunnel B UP, counter 0 | B đã được chọn | Best-route/ECMP/standby policy |
| BGP Established nhưng không có private routes | Prefix đã được quảng bá/nhận/cài | BGP advertised/accepted/best/FIB, route propagation |
| Chỉ IPv6 lỗi | IPv4 tunnel status đại diện IPv6 | AAAA, source IPv6, IPv6 selectors/BGP/ACL |
| Tunnel rekey gây drop mỗi khoảng cố định | Vấn đề ứng dụng | SA lifetime/rekey/DPD/NAT state logs |
| Client gọi public IP OK, private IP fail | VPN đã được thử nghiệm | Split DNS, private route, SG, direct private-IP TCP |

### 16.1. Một thử nghiệm thành công chỉ áp dụng cho flow tương đương

Ví dụ `ping` từ gateway tới cloud VM thành công nhưng `curl https://api.internal.example.test` từ server nguồn thất bại. Hai phép thử có thể khác **source address, selectors, FIB, destination IP, transport protocol, port và firewall policy**. Không gọi đó là “mâu thuẫn”; hãy lập bảng khác biệt trước.

### 16.2. Không đánh đồng lỗi route với DNS hoặc listener

Nếu client báo `No route to host`, có thể là local route, ICMP error do router/firewall, hoặc hệ điều hành diễn giải lỗi mạng theo cách riêng. Nếu TCP `Connection refused`, có thể có RST từ server hoặc thiết bị trung gian. Nếu `Operation timed out`, không thể suy ra chính xác drop hop. Đọc **packet/route/host logs** thay vì giải mã toàn bộ network path từ một error string.

## 17. Quy trình chẩn đoán VPN lai theo mười bước

### Bước 1 — Định nghĩa đúng flow, phạm vi và mốc thời gian

Ghi nguồn ứng dụng/hostname, source IP:ephemeral port nếu có, destination hostname/IP:port, protocol TCP/UDP, mã lỗi gốc, RTT/timeout thực, thời gian UTC, subnet/node/zone bị ảnh hưởng. Nếu một hostname có nhiều A/AAAA, phải lấy **actual remote IP** mà app kết nối.

### Bước 2 — Xác định topology và loại tunnel thật

Ghi site-to-site IPsec IKEv1/IKEv2, route-based/policy-based, static/BGP, số tunnels, NAT-T hay ESP native, transit gateway/VNet gateway/Cloud Router, VRF/VPC/VNet/subnet routes, firewall/NAT/LB/proxy. Nếu là WireGuard/OpenVPN/remote access, chọn mô hình phù hợp thay vì ép vào IKEv2.

### Bước 3 — Ghi baseline control-plane, đừng vội sửa

Đọc tunnel health/peer liveness, IKE_SA, CHILD_SA/selectors, BGP neighbor/session, advertised/accepted routes, selected route, cloud route propagation. Chỉ khi thấy route đã đúng mới đi sâu vào packet filters/app; nếu BGP Established mà không có prefix đích, quay về route policy.

### Bước 4 — Đọc route **từ máy nguồn thực**

Trên chính client host/subnet/VRF/netns, kiểm tra DNS result, `ip route get`/`Find-NetRoute`, source IP được chọn và default gateway. Nếu route đi Internet/sai interface, tunnel UP không liên quan đến flow này. Không lấy phép ping từ VPN gateway làm thay cho nguồn thật.

### Bước 5 — Đọc chính sách encrypt và dấu vết ra gateway

Với IPsec, đối chiếu source/destination prefixes sau NAT với CHILD_SA traffic selectors hoặc VTI/XFRM routing. Thu encrypted TX baseline, gửi **một probe có timeout giới hạn** từ nguồn, đo counter delta; nếu cần, capture ngắn ở LAN trước encrypt. Không kết luận từ “tunnel TX bytes lớn” không kèm window/probe.

### Bước 6 — Theo dõi outer tunnel và điểm cloud decapsulation

Nếu inner packet đã tới gateway mà cloud không có decap evidence, điều tra IKE/ESP/NAT-T/underlay/SA/replay/peer routing. Chỉ lọc ESP/UDP4500 trên WAN; không mong PCAP thấy inner TCP/443 rõ ở outer interface.

### Bước 7 — Kiểm tra cloud route và bảo mật tới đích

Đọc effective route từ cloud gateway/transit attachment tới destination subnet/NIC, route về on-prem prefix, SG/NSG, stateless subnet ACL/firewall/NVA và NAT translations. Nếu traffic tới load balancer, xem target health và port mapping. Tránh lấy `ACCEPT` source-side cloud flow log làm chứng nhận end-to-end.

### Bước 8 — Kiểm tra TCP listener và tầng ứng dụng

Nếu backend NIC thấy SYN, xem có SYN-ACK/RST/timeout và backend `ss -lnt` hoặc Windows listener. Nếu TCP established, chuyển sang TLS SNI/cert/ALPN và HTTP/gRPC; **không restart VPN khi certificate verify failed**.

### Bước 9 — Kiểm tra chiều reply và path-specific differences

Nếu server trả SYN-ACK nhưng client không nhận, tra cloud return route, selectors ngược, NAT state, asymmetric tunnel, ACL ephemeral ports và source capture. Nếu chỉ một endpoint hoặc một flow trong ECMP fail, xác định tunnel path được chọn từng chiều. Nếu chỉ payload lớn lỗi, kiểm tra PMTU/ICMP.

### Bước 10 — Báo cáo chính xác và chọn hành động ít rủi ro

Tập hợp bằng chứng theo UTC, gắn O/C/H, viết từng chặng đã xác nhận, chặng còn thiếu và phép kiểm phân biệt tiếp theo. Nếu cần thay route/SG/NACL/NAT/MSS/policy, phải có owner, phê duyệt, baseline, canary, thời điểm maintenance và rollback. Không shutdown tunnel, reset SA hoặc rút BGP route để thử tùy tiện.

## 18. Mười tám tình huống chẩn đoán có lời giải

### Tình huống A — IKE_SA Up, CHILD_SA chưa được cài

**Dữ kiện:** VPN dashboard báo peer connected; strongSwan có IKE_SA Established nhưng `swanctl --list-sas` không thấy CHILD_SA phù hợp. Máy `10.20.1.10` gọi cloud `10.80.2.20:443` timeout.

**Diễn giải:** control channel IKE có thể khỏe nhưng data-plane SA/selectors cho traffic chưa sẵn sàng. Đọc IKE/CHILD_SA negotiation, proposals, traffic selectors, rekey logs và quyền; không sửa app/backend hay SG trước khi hiểu vì sao không có SA.

### Tình huống B — Phase 2 có nhưng selectors không chứa subnet nguồn

**Dữ kiện:** CHILD_SA local `10.10.0.0/16`, remote `10.80.0.0/16`; source thật là `10.20.1.10`. Tunnel báo UP, encrypted TX không tăng khi probe.

**Diễn giải:** source không nằm trong traffic selector local nếu thiết bị policy-based dùng selectors ấy. Kiểm tra route/NAT/selector theo đúng mode, không tự mở rộng selector `0.0.0.0/0` trên production.

### Tình huống C — BGP Established nhưng cloud prefix không được nhận

**Dữ kiện:** BGP neighbor giữa gateways Established; on-prem received routes không có `10.80.0.0/16`, route tới `10.80.2.20` theo default Internet gateway.

**Diễn giải:** BGP session hoạt động nhưng prefix chưa được advertise/accept hoặc bị filter. Kiểm tra prefix-list/route-map/BGP advertisements, best path và kernel FIB; VPN tunnel health không bảo đảm flow route vào tunnel.

### Tình huống D — BGP nhận prefix nhưng FIB chọn route dài hơn sai

**Dữ kiện:** BGP learned `10.80.0.0/16` qua VPN, nhưng route `10.80.2.0/24` trỏ transit attachment không hoạt động.

**Diễn giải:** longest-prefix match ưu tiên /24 so với /16. Cần xem effective route của **đúng VRF/subnet** và thay đổi có phê duyệt; không tăng BGP keepalive để chữa lỗi FIB.

### Tình huống E — Source route và gateway route khác nhau

**Dữ kiện:** Gateway ping `10.80.2.20` thành công từ source gateway loopback. Server trong `10.20.1.0/24` connect timeout; route server đi tới firewall khác.

**Diễn giải:** phép gateway ping không đại diện server source/route/selector/ACL. Đọc `ip route get` trên server, source IP thực và LAN firewall, thay vì kết luận “server app hỏng”.

### Tình huống F — Tunnel TX tăng, cloud tunnel RX không tăng

**Dữ kiện:** Khi thử TCP, gateway on-prem ESP TX delta dương, cloud VPN receive/decap counters không thấy delta đáng tin cậy.

**Diễn giải:** có thể outer IPsec packets không đến cloud peer, NAT-T/ESP bị chặn, SA/replay/decrypt issue hoặc counters khác scope. Cần capture dưới IPsec ở WAN hai phía (nếu có quyền) và IKE/ESP logs; không quy rơi packet cho ISP chỉ từ counters một phía.

### Tình huống G — Cloud nhận/decrypt, guest backend không thấy SYN

**Dữ kiện:** Cloud tunnel RX tăng cùng thời điểm, backend VM PCAP không thấy SYN; cloud subnet có route, nhưng route table transit attachment hoặc SG/ACL chưa được xác minh.

**Diễn giải:** cloud gateway decap traffic không đồng nghĩa NIC backend nhận. Đọc effective route, attachment route propagation, SG/ACL/NVA, NAT và capture point quality. Không thay MTU khi còn chưa xác nhận forwarding đến backend.

### Tình huống H — SYN tới server, SYN-ACK quay đường khác

**Dữ kiện:** Backend guest capture thấy SYN, app listen TCP/443 và gửi SYN-ACK. Client chỉ thấy SYN retransmissions; cloud return route về `10.20.0.0/16` trỏ default/NAT Internet gateway.

**Diễn giải:** ủng hộ **return-route asymmetry/misconfiguration**. Đối chiếu cloud subnet route và on-prem source route; không mở toàn SG inbound khi SYN đã qua và backend đã gửi reply.

### Tình huống I — Security group cho IP gốc nhưng source đã SNAT

**Dữ kiện:** Cloud backend SG chỉ cho `10.20.0.0/16`. On-prem NAT chuyển flow sang `172.20.10.10` trước VPN, backend logs thấy source 172.20.10.10.

**Diễn giải:** SG/selector/return route phải so với **địa chỉ được thấy tại đúng điểm**, không chỉ source trong application. Cần NAT translation evidence và security review trước chỉnh rule.

### Tình huống J — Chồng lấn CIDR

**Dữ kiện:** On-prem và cloud đều có `10.0.0.0/16`; host muốn gọi cloud `10.0.2.20` nhưng local route/on-link match ngay ở LAN.

**Diễn giải:** tunnel có thể hoạt động nhưng route cho cloud IP không được chọn. Vấn đề là thiết kế **overlapping address space**; có thể cần renumber hoặc NAT design kiểm soát, không reset IKE.

### Tình huống K — ICMP ping fail, TCP/443 và HTTPS thành công

**Dữ kiện:** On-prem `ping` tới server cloud timeout; TCP `Test-NetConnection -Port 443` true và HTTPS health 200.

**Diễn giải:** ICMP có thể bị filter/disabled trong khi ứng dụng vẫn reachable. Không gọi VPN down vì ping fail; xác minh chính sách ICMP chỉ nếu nó là triệu chứng cần xử lý.

### Tình huống L — Ping nhỏ OK, TLS handshake treo

**Dữ kiện:** ICMP small payload và TCP handshake qua VPN hoạt động; TLS certificate flight hoặc HTTP POST lớn retransmit, không hoàn tất.

**Diễn giải:** nghi **PMTU black hole**, tunnel overhead hoặc ICMP PTB bị chặn; nhưng cũng có thể proxy/application timeout. Thu packet lengths, TCP retransmissions, DF/ICMP PTB và effective MTU, không giảm toàn VPC MTU theo suy đoán.

### Tình huống M — Hai tunnels UP nhưng chỉ một đường hoạt động

**Dữ kiện:** Tunnel A/B đều UP. Các connections của một nhóm sources timeout; route/ECMP hash chọn B, B không có return state qua firewall.

**Diễn giải:** tunnel liveness của B không chứng minh end-to-end flow trên nhánh B. Ghép source/destination tuples với selected route/tunnel và stateful firewall, không shutdown tunnel B trên production để “test”.

### Tình huống N — BGP failover đã thành công nhưng session cũ vẫn lỗi

**Dữ kiện:** Tunnel A ngắt, route hội tụ sang B, HTTP requests mới OK; một số TCP/gRPC connections dài hạn vẫn timeout.

**Diễn giải:** routing convergence không phục hồi **mọi TCP connection cũ**; stateful NAT/firewall, idle connection pool hoặc app retry semantics có thể giữ lỗi. Ghi thời điểm failover, TCP attempts mới/cũ, không gọi BGP vẫn hỏng khi new flows đã hoạt động.

### Tình huống O — WireGuard handshake gần đây nhưng subnet unreachable

**Dữ kiện:** `wg show` báo latest handshake vài giây; source truy cập subnet sau peer không được. AllowedIPs thiếu prefix cần route hoặc forwarding firewall chưa cho phép.

**Diễn giải:** handshake chứng minh peer cryptographic interaction, không bảo đảm cryptokey routing/AllowedIPs, system routes, IP forwarding và remote subnet policy hợp lệ. Không áp IKEv2 CHILD_SA chẩn đoán cho WireGuard.

### Tình huống P — Split DNS trả public IP thay vì private endpoint

**Dữ kiện:** Laptop trong LAN resolve `api.internal.example.test` sang public IP, curl thành công qua Internet; nội bộ yêu cầu kiểm tra hybrid VPN.

**Diễn giải:** test chưa chứng minh traffic sử dụng VPN. So DNS split-horizon, actual remote IP, route và private endpoint; không dùng kết quả public HTTPS để xác nhận tunnel private access.

### Tình huống Q — IPv4 VPN tunnel UP nhưng IPv6 traffic fail

**Dữ kiện:** IPv4 TCP kết nối tới cloud thành công; client chọn AAAA IPv6 và timeout. BGP IPv6 address family hoặc selectors/firewall IPv6 chưa được triển khai đúng.

**Diễn giải:** vẽ và kiểm tra **đường IPv6 riêng**: source IPv6, route, IPsec/peer capability, IPv6 prefix advertisement/acceptance, cloud IPv6 SG/ACL và reply. Không coi IPv4 tunnel UP đại diện mọi IPv6 traffic.

### Tình huống R — Guest OS firewall hoặc app listener lỗi

**Dữ kiện:** Cloud guest PCAP thấy SYN trên NIC, VPN/cloud SG đã cho qua, nhưng service chỉ listen `127.0.0.1:443` hoặc Windows Firewall chặn.

**Diễn giải:** lỗi ở **destination host/application boundary**, không phải tunnel. Kiểm tra listener bind address, guest firewall event, app logs; mọi thay đổi mở listener/cổng đều cần owner và security approval.

## 19. Phương pháp kiểm thử đối chứng: tăng độ tin cậy thay vì tăng số probe

Nếu bạn có hai nguồn `10.20.1.10` và `10.30.1.10`, một đích `10.80.2.20:443` và hai tunnels A/B, không nên gửi hàng nghìn SYN để “tìm xác suất”. Thiết kế **phép thử nhỏ, có điều kiện khác biệt rõ ràng**:

| Probe | Source (thật) | Destination | Câu hỏi |
| --- | --- | --- | --- |
| P1 | 10.20.1.10 | 10.80.2.20:443 | Flow đang lỗi có tái hiện không? |
| P2 | 10.30.1.10 | 10.80.2.20:443 | Có source-prefix-specific selector/route/policy không? |
| P3 | 10.20.1.10 | 10.80.2.21:443 | Có destination-specific SG/listener/route issue không? |
| P4 | 10.20.1.10 | 10.80.2.20 ICMP | ICMP policy/PMTU có dấu hiệu, không thay TCP proof? |
| P5 | Gateway IP nguồn | 10.80.2.20:443 | Peer/gateway source khác application source thế nào? |

**Giữ cố định protocol/port/hostname/SNI khi so connectivity nếu được.** Nếu P1 và P2 khác nhau, còn source prefixes và NAT/ACL khác nhau, nghi policy/route source-specific hơn là tunnel mất hẳn. Nếu P1 và P3 khác nhau, nghi destination subnet/host/SG/backend hơn tổng tuyến VPN. Tất cả probes phải **có quyền và có giới hạn**, không phải port scan.

## 20. Hai mươi bài tập tự đánh giá có đáp án

### Bài 1 — Tunnel UP nói chính xác điều gì?

Cloud VPN dashboard báo Tunnel A `UP`. Có thể suy ra ngay rằng TCP/443 từ server on-prem tới database cloud hoạt động không?

**Đáp án:** không. `UP` thuộc health metric của tunnel/peer; còn thiếu route nguồn/đích, CHILD_SA/selectors, cloud subnet/SG/ACL, guest listener và chiều reply. Cần test từ **đúng source IP tới đúng destination IP:port**.

### Bài 2 — IKE_SA và CHILD_SA

Thiết bị có IKE_SA Established nhưng không có CHILD_SA phù hợp. Tại sao traffic vẫn fail?

**Đáp án:** IKE_SA chỉ chứng minh control/security association cho IKE; IPsec ESP cần CHILD_SA/SA và traffic selectors phù hợp để bảo vệ flow. Cần đọc phase 2/CHILD_SA negotiation, không coi IKE UP là data-plane proof.

### Bài 3 — DPD có thay ping tới backend không?

VPN peer trả DPD đều đặn. Điều này có chứng minh máy `10.80.2.20` ở mạng sau peer reachable không?

**Đáp án:** không. DPD xác nhận peer liveness, không kiểm tra route/security policies/listener của server ở subnet đích.

### Bài 4 — ESP có port 50 không?

Firewall chỉ cho UDP/500 và “TCP/50”. Native ESP có chắc qua được không?

**Đáp án:** không. ESP là **IP protocol number 50**, không phải TCP/UDP port 50. NAT-T thường đóng gói ESP qua UDP/4500; cần đọc tunnel mode/policy, không mở port theo phỏng đoán.

### Bài 5 — BGP Established và route selection

BGP neighbor Established, nhận `10.80.0.0/16` nhưng source FIB chọn `10.80.2.0/24` qua route lỗi. Route nào thắng?

**Đáp án:** với routing theo longest-prefix match thông thường, `10.80.2.0/24` cụ thể hơn /16 nên được ưu tiên cho `10.80.2.20`. BGP Established không thay đổi quy tắc này.

### Bài 6 — BGP session không có prefix

BGP Established nhưng received/accepted routes cho cloud CIDR bằng 0. Nên tăng BGP keepalive để có kết nối?

**Đáp án:** không. Cần xem advertisements, prefix-list/route-map/import/export policy, next-hop và cloud route propagation; keepalive không tạo ra prefix còn thiếu.

### Bài 7 — Static VPN có cần BGP không?

Cloud VPN dùng static route, không có BGP peer. Có nên báo “BGP Down” là root cause?

**Đáp án:** không. Static setup không dựa vào BGP session; kiểm tra static route ở hai phía, gateway attachment, selectors và return path.

### Bài 8 — Route-based VPN có tự route mọi traffic?

Interface `vti0` UP và IPsec SA installed. App đi đến `10.80.2.20` có chắc qua VTI không?

**Đáp án:** chưa. Cần kiểm tra source host FIB/VRF, policy routing, static/BGP routes và selectors, cả khi interface operational.

### Bài 9 — Policy-based selector mismatch

CHILD_SA local subnet `10.10.0.0/16`, remote `10.80.0.0/16`, còn source ứng dụng `10.20.1.10`. Có thể traffic match policy đó không?

**Đáp án:** không nếu không có NAT/selector rule khác thay source. Phải xét actual source sau NAT và encryption domain của policy-based VPN.

### Bài 10 — Route chiều về bị thiếu

Backend thấy SYN từ `10.20.1.10` và gửi SYN-ACK, nhưng cloud subnet không có route về `10.20.0.0/16`. Có thể chỉ cần mở inbound SG?

**Đáp án:** không. SYN đã qua; thiếu return route phù hợp có thể làm reply không về nguồn. Kiểm tra outbound/reply path, subnet/transit route tables, NAT và policy; không sửa inbound vô căn cứ.

### Bài 11 — NAT IP có ảnh hưởng SG không?

On-prem server `10.20.1.10` bị SNAT thành `172.20.10.10` trước VPN; cloud SG chỉ cho `10.20.0.0/16`. Tại cloud, source thường là gì?

**Đáp án:** phụ thuộc nơi NAT/decap/capture, trong ví dụ cloud có thể thấy `172.20.10.10`. So policies và return routes với translated tuple đúng; cần NAT translation evidence.

### Bài 12 — CIDR overlap và tunnel UP

On-prem và cloud cùng có `10.0.0.0/16`. Vì sao tunnel UP mà máy gọi cloud `10.0.2.20` thất bại?

**Đáp án:** host/router có thể chọn local/on-link prefix hoặc route chồng lấn, không gửi traffic vào tunnel. Cần thiết kế non-overlap/controlled NAT hoặc route architecture đúng, không restart IKE.

### Bài 13 — Ping khác HTTPS

ICMP ping tới cloud VM timeout nhưng HTTPS đúng URL từ cùng client trả HTTP 200. Có thể gọi VPN Down không?

**Đáp án:** không. ICMP policy khác TCP/443. Thành công chỉ chứng minh flow HTTPS cụ thể tại thời điểm đo; các prefix/ports khác vẫn cần kiểm tra riêng.

### Bài 14 — Ping từ gateway thành công

Gateway VPN ping được backend, còn máy user trong LAN không kết nối được. Kết luận ứng dụng user bị lỗi có chắc không?

**Đáp án:** chưa. Source gateway khác IP/subnet/VRF/selector/policy so máy user. Test từ user host, đọc host route và LAN ACL/NAT.

### Bài 15 — Một tunnel UP nhưng không có TX delta

Tunnel B UP, SA bytes không tăng trong lúc một request thành công qua Tunnel A. Tunnel B có bị hỏng?

**Đáp án:** không đủ bằng chứng. Routing có thể đang dùng A theo active/standby/best path/ECMP hash. Muốn test B cần flow thật qua B hoặc test được phê duyệt, không shutdown A tùy tiện.

### Bài 16 — Asymmetric path có luôn thất bại?

SYN qua Tunnel A, reply qua Tunnel B. Chắc chắn TCP không thể chạy?

**Đáp án:** không. Nếu routing, IPsec policies và stateful devices hỗ trợ, asymmetric path có thể hợp lệ; nhưng có thể bị drop khi firewall/NAT chỉ thấy một chiều. Phải đo actual return state.

### Bài 17 — MTU và ping payload

IPv4 interface MTU 1500, không options. ICMP Echo payload 1472 có tổng IPv4 packet bao nhiêu?

**Đáp án:** `1472 + 20 IPv4 + 8 ICMP = 1500 bytes`. Qua VPN effective PMTU có thể thấp hơn, nên một phép thử DF kích thước ấy có thể fail; ICMP filter cũng có thể gây timeout.

### Bài 18 — TLS treo sau TCP connect

TCP handshake được, nhưng TLS certificate flight lớn bị retransmit và timeout. Có chắc backend thiếu chứng chỉ?

**Đáp án:** chưa. Nghi PMTU/ICMP PTB/path overhead, nhưng cũng cần TLS logs, backend CPU và timeout. Đo packet lengths/DF/PTB/capture hai phía trước khi sửa MTU.

### Bài 19 — WireGuard khác IKEv2

`wg show` có latest handshake gần đây, nhưng prefix cloud không trong `AllowedIPs`. Handshake có bảo đảm traffic được cryptokey-route tới peer không?

**Đáp án:** không. AllowedIPs liên quan peer selection/source acceptance; còn cần OS route, forwarding và return path. Không chẩn đoán bằng CHILD_SA khi đây là WireGuard.

### Bài 20 — Chọn phép kiểm ít tác động

Tunnel UP, BGP Established, ứng dụng timeout. Đồng nghiệp muốn rút BGP route, tắt IPsec rồi bật lại và mở mọi SG ports để xem kết quả. Bước tốt hơn?

**Đáp án:** thu source route/FIB, selectors/SA, BGP prefixes/cloud effective routes, delta tunnel counters, source/backend SYN/SYN-ACK, return route, firewall và listener logs trong thời gian UTC. Chỉ đề xuất thay đổi có owner, approval, baseline, canary và rollback.

## 21. Bài thực hành tổng hợp: tunnel UP nhưng backend không nhận được SYN

Giả sử doanh nghiệp có:

~~~text
Source:  10.20.1.10 (on-prem web service)
Target:  10.80.2.20:443 (cloud private API)
Cloud:   10.80.0.0/16
On-prem: 10.20.0.0/16
VPN:     IKEv2 IPsec, route-based, BGP
Peer A:  public underlay endpoint A
Peer B:  public underlay endpoint B
Symptoms:
  - Tunnel A displays UP at 02:10Z
  - BGP peer Established
  - web service connect timeout ~5s
  - on-prem gateway shows CHILD_SA installed
  - first observer has not checked source route, cloud subnet route
~~~

### 21.1. Bảng bằng chứng ban đầu

| ID | Loại | Giá trị giả định | Chứng minh | Chưa chứng minh |
| --- | --- | --- | --- | --- |
| O1 | Application | TCP connect timeout ~5 s | Client chưa hoàn thành connect trong budget | Packet bị drop ở chặng nào |
| O2 | Dashboard | Tunnel A UP | Peer/tunnel health theo chỉ số provider lúc đo | Inner flow được route qua tunnel |
| O3 | Gateway | IKE_SA/CHILD_SA hiện hữu | Có SAs với selectors nhất định | Flow web match selectors |
| O4 | BGP | Session Established | TCP/BGP peer đang up | Prefix cần thiết ở RIB/FIB |
| C1 | Desired config | On-prem 10.20/16, cloud 10.80/16 | Prefix thiết kế | Prefix advertised/accepted thực |
| H1 | Giả thuyết | Source route không đưa flow vào tunnel | Cần kiểm tra | Chưa đọc source FIB |
| H2 | Giả thuyết | Cloud return route thiếu | Cần kiểm tra | Chưa có backend SYN evidence |
| H3 | Giả thuyết | Guest listener/ACL chặn | Cần kiểm tra | Chưa đo tại backend |

### 21.2. Phép kiểm phân biệt theo từng lần

1. **Ở đúng source:** `ip route get 10.80.2.20 from 10.20.1.10`, ghi source IP, interface, next hop, route table.
2. **Ở VPN gateway:** đọc BGP best/FIB, selectors/CHILD_SA, encrypted TX baseline.
3. **Tạo một request nhỏ:** TCP connect/HTTPS health có timeout, ghi UTC. Không dùng một public endpoint thay cho private backend.
4. **Đọc TX delta và cloud RX evidence:** nếu TX không tăng, xem source route/selector; nếu cloud RX có, xem cloud route/ACL.
5. **Ở backend:** đọc `ss -lnt` và capture ngắn đúng NIC/port khi có quyền; nếu có SYN, xem RST hoặc SYN-ACK.
6. **Ở chiều về:** nếu backend SYN-ACK phát ra, kiểm tra cloud return route/SG/ACL/transit attachment và on-prem inbound filters.
7. **Chuyển sang TLS/HTTP:** chỉ khi TCP established, đọc certificate/SNI/app logs.

Không chạy tất cả probes liên tục. Mỗi phép kiểm trả lời **một giả thuyết phân biệt** và ghi giới hạn quan sát.

### 21.3. Hai kết luận đối lập với cùng tunnel UP

**Trường hợp X:** Source route không có `10.80.0.0/16` đi vào VPN, flow đi Internet; gateway CHILD_SA counters không tăng. Khi đó có cơ sở nói lỗi nằm **trước khi vào tunnel** (source routing), không phải cloud firewall.

**Trường hợp Y:** Source route đúng, gateway TX tăng, cloud decap RX tăng, backend thấy SYN và gửi SYN-ACK, nhưng source không nhận reply. Khi đó có cơ sở điều tra **return route, NAT, stateful firewall và chiều trả lời**, không phải IKE negotiation.

Một tunnel health metric giống nhau có thể đi với **hai root causes ở hai chặng hoàn toàn khác nhau**.

### 21.4. Mẫu kết luận được phép khi chưa đủ dữ liệu

> Lúc 02:10–02:12 UTC, site-to-site VPN tunnel A được cloud báo UP; thiết bị on-prem cho thấy IKE_SA và CHILD_SA installed, BGP neighbor Established. Ứng dụng nguồn `10.20.1.10` vẫn báo TCP connect timeout tới private IP `10.80.2.20:443`. Chưa xác minh prefix đích đã vào FIB trên source, flow có match SA không và cloud subnet/return route có đúng không. **Các quan sát hiện tại không đủ kết luận VPN dataplane hoặc cloud firewall là nguyên nhân.** Bước tiếp theo là đối chiếu source route, BGP advertised/accepted routes, delta tunnel counters và một capture có giới hạn tại backend; chưa thực hiện thay đổi cấu hình.

## 22. Mẫu biên bản sự cố VPN và kết nối lai

~~~text
Incident ID / owner / người điều tra:
Thời gian UTC và độ lệch clock nếu biết:
Triệu chứng gốc, URL/hostname, protocol, timeout/status:
Phạm vi: người dùng/subnet/ports/regions nào bị ảnh hưởng:
Actual DNS A/AAAA, source IP:port và dest IP:port:
Source host/network namespace, on-prem subnet, VRF/route table:
Gateway on-prem, public peer IPs, cloud VPN gateway/attachment:
Loại tunnel IKEv1/IKEv2, IPsec, WireGuard/TLS VPN:
Route-based/policy-based, static/BGP, số tunnels:
Tunnel health status từ cả hai phía và timestamp:
IKE_SA/CHILD_SA/SPIs/selectors/DPD/rekey status:
Traffic selectors, post-NAT source/dest IP prefixes:
Encrypted TX/RX counters baseline và delta sau probe:
WAN underlay ESP/UDP500/UDP4500 capture/logs khi có:
BGP peer/session, received/advertised/accepted/best prefixes:
On-prem effective route/VRF/FIB tới dest:
Cloud effective route/transit/subnet route tới dest:
Cloud return route về source prefix:
NAT/SNAT/DNAT pre/post mappings, overlap CIDR:
Cloud SG/NSG, stateless ACL/firewall, guest firewall:
Backend listener, service port, proxy/LB target port/health:
Packet capture source LAN, gateway WAN, cloud subnet, backend:
Capture duration/filter/snaplen/loss counters và interface:
TCP SYN/SYN-ACK/RST/FIN, ICMP PTB/fragmentation:
TLS/HTTP/gRPC result, backend application logs:
Đường đi Tunnel A/B, ECMP/hash/active-standby, return path:
Observed O1/O2/O3 và nguồn/timestamp:
Configured C1/C2 và nguồn/timestamp:
Hypotheses H1/H2, evidence ủng hộ/bác bỏ:
Giới hạn telemetry: counters, sampling, capture drops:
Phép thử ít tác động tiếp theo và quyền cần có:
Nếu thay đổi: owner, phê duyệt, baseline, canary, rollback:
Kết luận đúng phạm vi, điều chưa biết, mức tự tin:
~~~

### 22.1. Khi không có packet capture, đừng bịa hop

Nếu chỉ có tunnel UP, BGP status và flow log ACCEPT, không thể mô tả chính xác SYN đã tới backend hay SYN-ACK bị mất ở hop nào. Ghi **“chưa có dataplane evidence tại backend”**. Nếu không có quyền capture, kết hợp cloud flow logs, on-prem firewall logs, backend listener/app logs và counters; giải thích rằng chứng cứ yếu hơn một trace được đối chiếu hai phía.

### 22.2. Dữ liệu nhạy cảm cần che trong báo cáo

Địa chỉ peer public/private, topology, BGP ASN, CIDR, workload identities và transaction metadata có thể nhạy cảm. Che phần không cần thiết; **không xuất pre-shared keys, private keys, full IPsec profiles, certificate secrets, access tokens**, và không đính kèm PCAP chứa payload ngoài kênh được phép.

## 23. An toàn vận hành: những thay đổi không nên dùng như phép thử đầu tiên

### 23.1. Không reset tunnel hoặc rút route để tạo sự cố

Những hành động sau có thể ảnh hưởng tất cả ứng dụng dùng kết nối lai:

- Clear IKE/IPsec SAs, restart gateway, reset BGP session.
- Withdraw prefix, đổi local preference/AS path/route priority.
- Disable một tunnel HA để xem failover.
- Thay đổi traffic selectors mở rộng hoặc gán route `0.0.0.0/0` qua VPN.
- Tắt stateful firewall, mở toàn security group/ACL.
- Tắt NAT-T, giảm toàn bộ MTU hoặc vô hiệu hóa PMTUD.
- Bật capture full packet payload, verbose IKE key logging hoặc packet replay tải lớn.

Đây là **changes**, không phải read-only diagnostics. Nếu có bằng chứng cần thay đổi, phải phân tích blast radius, maintenance, phê duyệt, canary/rollback và lưu bằng chứng trước.

### 23.2. Chỉ gửi traffic thử ở phạm vi được phép

Một `curl` hoặc TCP connect vẫn tạo network traffic; chọn health endpoint không có side effects, set timeout, giới hạn số lần và không scan CIDR/subnets. Nếu kiểm tra ICMP packet sizes, ghi rõ kích thước, source/destination và số lượng nhỏ; không dùng Linux flood ping.

### 23.3. Tránh ảnh hưởng đến VPN state khi thu thập

Một số thiết bị VPN appliance có CPU hạn chế; logging mức debug dài hoặc packet capture toàn WAN có thể ảnh hưởng crypto throughput/latency. Ưu tiên log metadata/counter snapshots và capture hẹp, có thời hạn, đúng interface. Sau sự cố phải tuân thủ quy trình giảm log level và retention, nhưng không tự chỉnh cấu hình nếu thiếu quyền.

### 23.4. Không nhầm recovery tạm thời với root-cause confirmation

Restart tunnel có thể khiến SA rekey, NAT state và BGP session được tạo lại; triệu chứng có thể biến mất **do state được làm mới**, không chứng minh sai ở thành phần nào. Một incident review tốt cần logs trước restart, SA lifecycle, route/path evidence và timeline.

## 24. Checklist cuối: đường VPN từ “UP” tới ứng dụng

- [ ] Tôi ghi đúng **IP/port/protocol/source host** của request đang lỗi.
- [ ] Tôi kiểm tra DNS/split-horizon và actual A/AAAA, không dùng public endpoint để thử private VPN.
- [ ] Tôi xác nhận đúng loại VPN: IPsec IKEv1/IKEv2, WireGuard/OpenVPN hoặc remote-access.
- [ ] Tôi không coi `Tunnel UP` là end-to-end reachability.
- [ ] Tôi phân biệt IKE_SA và CHILD_SA, cùng bộ selectors được cài.
- [ ] Tôi biết DPD/NAT keepalive chỉ phản ánh peer liveness/mapping.
- [ ] Tôi không nhầm ESP protocol 50 với TCP/UDP port 50.
- [ ] Tôi kiểm tra route-based VTI/XFRM hoặc policy-based selectors đúng mode.
- [ ] Tôi biết source IP sau NAT có thể khác IP của ứng dụng.
- [ ] Tôi đã kiểm tra source host route và đúng VRF/network namespace.
- [ ] Tôi kiểm tra on-prem gateway FIB, BGP advertised/received/accepted/best routes.
- [ ] Tôi không coi BGP Established là bằng chứng prefix đã được cài vào FIB.
- [ ] Tôi kiểm tra route dài hơn, blackhole, prefix filter và cloud route propagation.
- [ ] Tôi xác định cloud VPC/VNet/subnet/transit route table liên quan.
- [ ] Tôi vẽ **chiều trả lời** về on-prem, không chỉ đường SYN đi.
- [ ] Tôi đã xét asymmetric route, firewall/NAT state và split tunnels.
- [ ] Tôi đã xem SG/NSG/ACL/guest firewall theo đúng source sau NAT và backend port.
- [ ] Tôi phân biệt stateless ACL cần reply port với stateful connection policies.
- [ ] Tôi kiểm tra backend listener bind IP:port, không chỉ dashboard health.
- [ ] Tôi không lấy ping thất bại làm chứng cứ TCP/443 hỏng.
- [ ] Tôi không lấy ping gateway thành công làm đại diện source ứng dụng khác.
- [ ] Tôi kiểm tra counters đúng SA/tunnel/direction trước và sau một probe giới hạn.
- [ ] Tôi không suy TX tăng nghĩa remote server đã nhận request.
- [ ] Tôi hiểu WAN PCAP IPsec chỉ thấy outer ESP/UDP4500, không tự thấy inner HTTP.
- [ ] Tôi chọn đúng LAN/private capture point nếu cần xem inner SYN/SYN-ACK.
- [ ] Tôi ghi capture drops và không tuyên bố packet loss từ pcap thiếu dữ liệu.
- [ ] Tôi xét IPv4/IPv6 riêng và WireGuard AllowedIPs nếu phù hợp.
- [ ] Tôi không tự tắt một tunnel HA hoặc rút BGP route để thử failover.
- [ ] Tôi xem MTU/PMTU/DF/ICMP PTB nếu traffic nhỏ được nhưng payload lớn treo.
- [ ] Tôi không lộ pre-shared keys, private keys hoặc secret configs khi đọc trạng thái.
- [ ] Tôi tách **Observed / Configured / Hypothesis** và chỉ nêu nguyên nhân có bằng chứng.
- [ ] Nếu phải thay đổi, có owner, baseline, approval, canary, monitoring và rollback.

### 24.1. Năm câu hỏi cần trả lời trước khi kết luận

1. **Tunnel nào đang UP và “UP” dựa vào chỉ số gì?** IKE, CHILD_SA, DPD, BGP hay end-to-end probe?
2. **Flow ứng dụng thật có đi vào tunnel không?** Source IP, actual dest IP, route/selector/NAT và TX delta?
3. **Sau decrypt, packet tới đâu?** Cloud route/transit, SG/ACL, backend NIC và listener?
4. **Reply có về cùng source được không?** Return route, stateless/stateful policy, asymmetric tunnel và NAT state?
5. **Đang thất bại ở tầng nào?** DNS, IP routing, TCP, TLS, HTTP/gRPC hay dữ liệu lớn/PMTU?

Chỉ khi năm nhóm câu hỏi được phân biệt, bạn mới nên gọi một thành phần là root cause; nếu chưa có bằng chứng, nêu **một phép kiểm tiếp theo có khả năng bác bỏ giả thuyết hàng đầu**.

## Kết luận

**Kết luận bài học:** Tunnel UP là trạng thái của **một lớp kết nối**; truy cập mạng đích chỉ thành công khi **prefix, SA/selectors, route ở cả hai phía, forwarding, security policies, application socket và chiều trả lời** đều nhất quán. Đọc control-plane health, dataplane counters, route tables và packet traces ở các điểm cụ thể — không đánh đồng liveness với end-to-end reachability và không thay đổi VPN/firewall theo phỏng đoán.

