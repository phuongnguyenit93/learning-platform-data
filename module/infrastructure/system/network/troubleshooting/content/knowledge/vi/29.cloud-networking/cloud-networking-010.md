# Đối chiếu công cụ phân tích đường đi của nhà cung cấp với lưu lượng thực

Một kỹ sư mạng chạy công cụ phân tích kết nối của nhà cung cấp cloud, thấy kết quả **reachable**, nhưng ứng dụng vẫn báo `Connection timed out`. Một người khác tìm được bản ghi flow log `ACCEPT` rồi kết luận “network hoàn toàn tốt”; đội ứng dụng lại nhìn thấy HTTP `503` từ load balancer. Ba kết quả này **không nhất thiết mâu thuẫn**: chúng mô tả các tầng quan sát khác nhau, ở những thời điểm, địa chỉ hoặc chặng kết nối có thể khác nhau.

Công cụ **phân tích đường đi dựa trên cấu hình** trả lời kiểu câu hỏi: “Với source, destination, giao thức và trạng thái cấu hình đã mô hình hóa, có đường route/policy hợp lệ hay không?” Flow log trả lời câu hỏi về **lưu lượng được quan sát và ghi nhận tại một điểm**; packet capture cho biết packet nào thực sự xuất hiện ở interface hoặc network namespace được thu; còn ứng dụng cho biết **TCP/TLS/HTTP/gRPC và nghiệp vụ** có hoàn tất hay không. Mỗi nguồn bằng chứng có phạm vi, độ trễ, sampling và giới hạn riêng.

Bài thuộc chương **Mạng đám mây** của mô-đun **NETWORK_TROUBLESHOOTING**, tập trung rèn quy trình từ triệu chứng và phạm vi ảnh hưởng tới DNS, IP/routing, TCP, TLS và HTTP; dùng công cụ đo, packet capture và log để khoanh vùng nguyên nhân, **không** đổi route, firewall hoặc gateway theo phỏng đoán.

## 1. Mục tiêu học tập

Hoàn thành bài, bạn có thể:

1. Phân biệt kết luận của **configuration/reachability analyzer**, route/policy inventory, **flow logs**, packet capture và application logs.
2. Biết cách đọc kết quả và giới hạn của **AWS VPC Reachability Analyzer**, **Azure Network Watcher** và **Google Cloud Network Intelligence Center Connectivity Tests**.
3. Giải thích tại sao trạng thái `reachable`, `allowed` hoặc `ACCEPT` **không tự chứng minh** kết nối TCP/TLS/HTTP thành công.
4. Xác định một flow đầy đủ theo source/destination IP, port, protocol, NIC, route domain, IPv4/IPv6, thời điểm và hướng.
5. Đối chiếu pre-NAT/post-NAT địa chỉ, load balancer/proxy client leg và backend leg, cũng như các đường qua Internet Gateway, NAT, private endpoint, peering, transit và VPN.
6. Chọn đúng điểm thu evidence để xác định SYN rời client, đến server và SYN-ACK quay về hay bị RST/timeout.
7. Hiểu sự khác nhau giữa **AWS VPC Flow Logs**, **Azure virtual network flow logs** và **Google Cloud VPC Flow Logs**, cùng các log của firewall, NAT, load balancer và ứng dụng.
8. Phân biệt kết quả phân tích **theo cấu hình** với **active connectivity tests / live data-plane analysis** ở những tính năng thực sự hỗ trợ; không gộp mọi công cụ thành “mô phỏng tĩnh”.
9. Lập quy trình điều tra có kiểm soát, ghi timeline, vùng quan sát, giả thuyết và thiếu hụt dữ liệu.
10. Đề xuất thay đổi hẹp, có chứng cứ, canary, rollback và negative controls thay vì thử bằng cách mở firewall diện rộng.

Các dải `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` và tên `api.example.com` là ví dụ tài liệu, không phải host thực để probe. Dải private `10.42.0.0/16` và những resource IDs trong bài là giả định; phải thay bằng dữ liệu **được cấp quyền** khi điều tra một incident. Cú pháp CLI, trường kết quả và khả năng phân tích có thể phụ thuộc phiên bản/region/service; luôn xem trợ giúp công cụ và cấu hình thực tại thời điểm dùng.

## 2. Hai bức tranh: đường đi theo cấu hình và đường đi thực

### 2.1. Đường đi dự kiến theo control plane

~~~mermaid
flowchart LR
  SRC["VM nguồn / virtual NIC"] --> ROUTE["Effective route / subnet"]
  ROUTE --> NEXT["Next hop: local, NAT, firewall, peering"]
  NEXT --> ACL["SG / NSG / NACL / firewall policy"]
  ACL --> DEST["VM / endpoint đích"]
  CP["Reachability / path analyzer"] -. "Mô hình topology + routes + policies được hỗ trợ" .-> ROUTE
~~~

Analyzer có thể chỉ ra route thiếu, một rule deny, next-hop sai, hoặc cấu hình nào khiến path **theo mô hình** không thể đi tới đích. Nhưng nó thường **không chạy application request thật**, không thể tự biết listener đang bind port nào, server quá tải hay certificate TLS sai. Nó cũng chỉ mô hình hóa **các loại tài nguyên và điều kiện mà công cụ hỗ trợ**, không thể mặc nhiên coi mọi proxy, hybrid network appliance, policy động hoặc traffic-inspection rule được bao phủ.

### 2.2. Đường đi thực khi có traffic

~~~mermaid
flowchart LR
  APP["Application socket"] --> VM["Guest route / source IP"]
  VM --> NIC["Virtual NIC"]
  NIC --> FW["Cloud dataplane / policy"]
  FW --> NAT["NAT / LB / NVA nếu có"]
  NAT --> WAN["Underlay / Internet / private link"]
  WAN --> PEER["Destination socket / proxy"]
  PEER -. "Reply path có thể khác" .-> NIC
  FLOW["Flow logs"] -. "Metadata tại nơi thu" .-> FW
  PCAP["PCAP"] -. "Gói xuất hiện tại interface được thu" .-> NIC
  LOG["App/TLS/HTTP logs"] -. "Protocol và business outcome" .-> PEER
~~~

Packet thật có thể khác đường giả định vì DNS chọn IP khác, source NIC khác, application dùng proxy, Service load balancing chọn endpoint khác, flow đi qua SNAT, routing thay đổi sau snapshot hoặc dataplane bị nghẽn. Một packet capture ở VM cũng **không nhìn thấy mọi hop** được thực thi bên trong cloud fabric.

### 2.3. Mối quan hệ đúng giữa các nguồn chứng cứ

| Nguồn | Có thể hỗ trợ kết luận | Không tự chứng minh |
| --- | --- | --- |
| Effective routes + analyzer | Cấu hình route/next-hop/policy của path được mô hình hóa, blocker có thể dự đoán | Packet thật đã được gửi; app listening; HTTP 200 |
| Cloud flow logs | Metadata của flows/packets được ghi ở điểm hỗ trợ, action/direction/timing tùy schema | Từng packet SYN/SYN-ACK, payload, TLS certificate |
| Packet capture ở guest | SYN, SYN-ACK, RST, retransmission và payload nhìn thấy trên interface | Mọi virtual hop đã xử lý gì; không có packet ở interface khác |
| NAT/firewall/LB metrics và logs | Translations, policy verdict, capacity, target selection, upstream error | Toàn bộ network khỏe ngoài những flows đã ghi |
| Active probe từ client | DNS/TCP/TLS/HTTP kết quả đối với đúng vantage, target, deadline | Mọi users/nodes/regions và giờ cao điểm đều pass |
| Application tracing | Actual destination, request ID, backend outcome, retries/timeouts | Cụ thể gateway/route nào drop khi không có packet evidence |

Không có một trạng thái đơn lẻ gọi là “network OK” cho mọi request. Luôn phát biểu đủ **chủ thể, đích, giao thức, thời điểm và mức chứng minh**.

## 3. Đặt đúng câu hỏi trước khi chạy bất cứ analyzer nào

### 3.1. Định nghĩa flow bằng 5-tuple và ngữ cảnh

Một kết nối TCP cụ thể có thể nhận dạng bằng:

~~~text
Timestamp UTC:       2026-12-08T09:00:00Z (ví dụ)
Source VM/NIC:       vm-app-a / nic-app-a
Source private IP:   10.42.10.25
Source TCP port:     51834
Destination IP:      203.0.113.80
Destination port:    443
Protocol:            TCP
Address family:      IPv4
Application URL:     https://api.example.com/health
Source subnet:       10.42.10.0/24
Expected next hop:   egress NAT / firewall theo topology
Actual selected DNS: 203.0.113.80
Proxy present?:      cần xác minh
~~~

Cấu hình path-analyzer có thể chỉ yêu cầu **source resource, destination resource/IP, protocol và destination port**, trong khi flow log/PCAP có source port nữa. **Không tự bịa một source port cho analyzer** nếu sản phẩm không nhận trường đó; nhưng khi ghép với traffic thực, source port là một phần quan trọng của tuple và NAT mapping.

### 3.2. Đích theo hostname chưa phải IP đích thực

`api.example.com` có thể trả A/AAAA, CNAME tới CDN/edge, split-horizon private IP hoặc nhiều backend. Nếu analyzer được cấu hình với `203.0.113.80:443` nhưng application thực tế gọi `203.0.113.81:443`, hai kết quả **không cùng flow**. DNS resolver, HTTP CONNECT proxy hoặc service mesh cũng có thể khiến **process khác** là bên thực hiện DNS và mở TCP.

Trước hết cần thu **actual remote IP** ở application log, socket/PCAP hoặc công cụ probe từ đúng nguồn. Với nhiều IP, so từng IP riêng và giữ hostname/SNI khi thử HTTPS.

### 3.3. Source resource không phải lúc nào cũng là source IP

Một VM có nhiều vNIC, secondary IP hoặc policy routing. Một Kubernetes Pod chạy trên EC2/GCE VM có PodIP nhưng cloud flow logs tại node có thể nhìn thấy NodeIP hoặc outer tunnel address. Một NAT gateway hay L7 proxy có thể thay source IP/port. Vì vậy analyzer từ một **VM NIC** và probe từ **Pod ở namespace khác** chưa chắc trùng path/identity.

### 3.4. Cùng thời gian, cùng phiên bản route và policy

Analyzer chạy lúc 10:00 kiểm **cấu hình đang có**; PCAP từ outage 09:10 kiểm traffic lúc đó. Nếu team sửa route 09:30, không thể nói “analyzer reachable 10:00 phủ định TCP timeout 09:10”. Cần config change history/route association revision, clock UTC, log ingestion delay và thời điểm phát packet.

## 4. Bốn tầng diễn giải kết quả

### 4.1. Tầng 0 — Có địa chỉ và cấu hình hợp lệ?

DNS và route lookup có địa chỉ đích, source NIC, subnet/VPC/VNet route domain, next hop và policy phù hợp không? Analyzer rất hữu ích để tìm **configuration blocker** ở tầng này.

### 4.2. Tầng 1 — Dataplane có thực sự chuyển packet?

Flow logs/PCAP/counters trả lời: SYN có rời client, gateway có nhận, firewall có reject, server có thấy SYN, return SYN-ACK có tới client? Một route được liệt kê là reachable nhưng gateway/switching data plane, NAT state, interface hoặc backend quá tải vẫn có thể làm packet không đi hết.

### 4.3. Tầng 2 — TCP/UDP/TLS có thành công?

Một TCP port connect thành công cần SYN/SYN-ACK/ACK hoặc cơ chế phù hợp; không được đo qua ICMP ping thay thế. UDP không có TCP handshake; phải dùng client/probe theo protocol (DNS UDP, QUIC UDP, ứng dụng custom). TLS còn kiểm chứng certificate, hostname/SNI, ALPN, mTLS/trust.

### 4.4. Tầng 3 — Ứng dụng trả kết quả đúng?

HTTP 200/2xx cùng body đúng, gRPC `grpc-status=0` và outcome nghiệp vụ khác với TCP connect pass. HTTP 401/403/404/429/502/503/504 đã là **response từ một L7 responder**; root cause có thể nằm tại auth, WAF, proxy, backend health, database, app hoặc network **ở một chặng downstream khác**.

~~~text
Route analyzer: reachable
   + Flow log: ACCEPT
   + TCP connect: True
   + TLS verified: True
   + HTTP 503: FAIL business

=> Không mâu thuẫn: client -> edge đi được,
   edge -> healthy backend hoặc app đang lỗi.
~~~

## 5. AWS VPC Reachability Analyzer: kiểm điều gì?

### 5.1. Bản chất phân tích

**AWS VPC Reachability Analyzer** phân tích đường đi dựa trên cấu hình mạng AWS được hỗ trợ để xác định path có vẻ reachable hay bị blocker nào theo source, destination, protocol và port. Nó hữu ích cho security groups, NACLs, route tables, gateways, peering/transit và những resources/path types trong phạm vi sản phẩm; khả năng cụ thể tùy tài nguyên/region/features và thời điểm. **Nó không chủ động gửi TCP SYN, không thay thế packet capture hoặc curl ứng dụng.**

Một kết quả reachable nên được diễn giải:

> “Trong mô hình cấu hình AWS được phân tích cho source/destination và giao thức/port đã chọn, chưa phát hiện điều kiện chặn path trong phạm vi được hỗ trợ.”

Không diễn giải thành “EC2 service chắc chắn listen port” hoặc “lưu lượng real-time đã đi qua tất cả hops”.

### 5.2. Đọc source, destination và intermediate components

Trong phiên phân tích cần xác nhận:

- Source **EC2 instance, ENI hoặc tài nguyên được hỗ trợ** có đúng NIC mà ứng dụng dùng không.
- Destination là IP/tài nguyên/VPC endpoint/LB nào, IPv4 hay IPv6, port/protocol gì.
- Phạm vi mạng có đúng account/VPC/peering/transit attachments và các rule hiệu lực không.
- Path được nêu có đi qua route target/SG/NACL nào; có thành phần unsupported hoặc bị bỏ qua không.
- Trạng thái phân tích là **reachable, unreachable, unknown/unsupported hoặc lỗi thực thi**, không tự gộp thành true/false khi không có dữ liệu.

Các path/analyzer APIs có thể trả dữ liệu chi tiết từng component, explanatory blockers và forward/return relevance theo mô hình; **không tự giả định mọi record đều biểu diễn một packet hop vật lý**.

### 5.3. Ví dụ lệnh AWS CLI chỉ đọc

~~~bash
# Chỉ đọc, thay region/account và path ID thuộc phạm vi được phép.
aws ec2 describe-network-insights-paths \
  --network-insights-path-ids nip-EXAMPLE \
  --region REGION

aws ec2 describe-network-insights-analyses \
  --filters "Name=network-insights-path-id,Values=nip-EXAMPLE" \
  --region REGION

# Đối chiếu cấu hình subnet/route/NIC ở cùng thời điểm.
aws ec2 describe-route-tables \
  --filters "Name=vpc-id,Values=vpc-EXAMPLE" \
  --region REGION

aws ec2 describe-network-interfaces \
  --network-interface-ids eni-EXAMPLE \
  --region REGION
~~~

`nip-EXAMPLE`, `vpc-EXAMPLE`, `eni-EXAMPLE` và `REGION` là placeholders, **không phải IDs hợp lệ**. Chỉ gọi APIs mà principal đã có quyền; không thực hiện create/start analyzer job trên production nếu chưa được phê duyệt vì có thể phát sinh chi phí/quy trình riêng. Các trường/filters có thể thay đổi theo CLI version; dùng trợ giúp hiện hành của chính installation nếu lệnh không chấp nhận.

### 5.4. Kết luận analyzer thường gặp

| Analyzer result | Kiểm chứng thực tế cần làm |
| --- | --- |
| Route missing/blackhole | Effective subnet route, target/attachment state, actual source subnet |
| SG/NACL deny theo mô hình | Matched rule, đúng source/destination port và return port, flow log action |
| Reachable | Bắt packet từ client; TCP server listener; NAT/LB health và TLS/HTTP |
| Không thể phân tích phần path | Công cụ khác hoặc telemetry ở thành phần unsupported/hybrid appliance |
| Path thay đổi sau khi chạy | Lấy config timeline, chạy lại đúng scope và đối chiếu UTC |

Nếu mô hình báo unreachable nhưng traffic thật vẫn thành công, hãy kiểm xem app có gọi **đích khác**, dùng **proxy/NAT/Internet path khác**, output thuộc thời điểm khác, hoặc analyzer mô hình hóa không đầy đủ một kiểu network mới. Không gọi tool sai chỉ từ một phép thử chưa bảo đảm trùng flow.

## 6. AWS VPC Flow Logs: quan sát traffic theo vùng log

### 6.1. Flow record không phải PCAP

VPC Flow Logs ghi **metadata traffic** ở các resources được hỗ trợ, có thể là VPC, subnet, ENI với trường src/dst IP, ports, protocol, action, timestamps và các optional fields tùy định dạng. Một record có thể gộp lưu lượng theo **aggregation interval**, không phải một TCP packet hay một connection hoàn chỉnh. Dữ liệu có delivery lag và có thể thiếu vì log status/collection constraints.

**Không có record** không tự chứng minh không có packet: có thể log chưa bật, đúng ENI chưa được chọn, aggregation chưa publish, sampling/collection limitation, traffic chưa thuộc loại ghi hoặc đường đi không qua điểm đang xem.

### 6.2. Những trường cần đối chiếu

| Trường/nhóm | Cách dùng |
| --- | --- |
| Interface/VPC/subnet identifier | Xác nhận đúng resource/vantage của VM nguồn, NAT/LB hoặc backend |
| Source/destination IP và ports | Ghép tuple, xét NAT/proxy trước và sau |
| Protocol number | TCP/UDP/ICMP khác nhau; không lấy TCP/443 để chứng minh UDP/443 |
| Start/end UTC và aggregation | So với app error window và config update |
| Action/acceptance | Policy verdict tại vị trí logging, **không phải application success** |
| Flow direction, packet source/destination (nếu bật/hỗ trợ) | Giúp nhận dạng flow có translated addresses |
| Bytes/packets | Chỉ ra có traffic đếm được, không cho thấy nội dung TLS/HTTP |
| Log status | Phát hiện thiếu/skip/no data ở collector khi schema hỗ trợ |

### 6.3. ACCEPT và REJECT nên diễn giải thế nào?

Một record `ACCEPT` cho thấy traffic được ghi nhận là được **cho phép tại điểm chính sách/observation tương ứng**, không chứng minh packet đi hết return path, NAT có state, đích có listener hay HTTP 200. `REJECT` cho một matching flow có thể giúp khoanh một điểm chặn, nhưng phải kiểm correct interface/direction/rule: không ghép một `REJECT` của source port khác với request đang lỗi.

### 6.4. Ví dụ flow path qua NAT và LB

~~~text
Guest VM capture:
  src=10.42.10.25:51834 -> dst=203.0.113.80:443

Managed NAT telemetry hoặc logs:
  pre-NAT source 10.42.10.25:51834
  translated source NAT_PUBLIC_IP:42019 (nếu có mapping log)

Remote load balancer frontend:
  src=NAT_PUBLIC_IP:42019 -> dst=203.0.113.80:443

LB -> backend là một flow khác nếu proxy terminate/re-originates TCP:
  src=LB_PRIVATE_IP:ephemeral -> dst=10.99.20.40:8080
~~~

**Không mặc định VPC Flow Logs luôn ghi toàn bộ translation mapping**, đặc biệt với managed NAT hoặc L7 proxy. Dùng NAT connection logs/metrics hoặc LB/backend traces hỗ trợ từng kiến trúc. Khi các source ports khác nhau vì NAT, **không** dùng string-search một tuple nguyên vẹn xuyên mọi hop.

### 6.5. Vì sao log đúng mà ứng dụng vẫn lỗi?

- SG/NACL cho phép TCP SYN nhưng destination service không listen → có thể nhận RST.
- Firewall cho outbound nhưng return path/NAT mapping fail.
- NAT port allocation/idle timeout/connection pressure chỉ ảnh hưởng những thời điểm/tải nhất định.
- Packet đến LB frontend nhưng health check không có backend healthy → HTTP 503.
- TCP/TLS pass nhưng application authorization trả HTTP 403.

VPC Flow Logs hỗ trợ khoanh **giai đoạn và policy**, không thay thế đọc `ss`/app logs/PCAP hoặc synthetic HTTP probe.



## 7. AWS: Traffic Mirroring, firewall logs và telemetry bổ sung

### 7.1. ENI Traffic Mirroring để quan sát packet thật

Khi cần xác nhận SYN/SYN-ACK/RST, DNS queries, retransmissions hoặc TLS records, có thể xem xét **VPC Traffic Mirroring** với nguồn ENI/target/filter được hỗ trợ. Nó sao chép traffic tại điểm capture và chuyển đến collector theo cơ chế cloud; **khác** VPC Reachability Analyzer không gửi packet và khác Flow Logs chỉ ghi metadata.

Điều kiện:

- Nguồn, loại instance/ENI, mirror target, filters và region phải được dịch vụ hỗ trợ.
- Mirror session có thể được lọc, giới hạn kích thước/sampling và chịu giới hạn băng thông/resource; kiểm chính xác trước khi tuyên bố mọi packet đã được thấy.
- Collector có thể nhìn thấy **inner hay outer traffic** phụ thuộc điểm thu và encapsulation; không tự có decoded backend flow nếu quan sát ở NIC khác.
- Tạo mirror session có thể phát sinh phí, tải mạng và rủi ro dữ liệu; phải có quyền, thời hạn, retention, policy bảo mật và approval.
- Một ENI không hỗ trợ mirror không có nghĩa không có cách quan sát khác: guest `tcpdump`, firewall/LB logs, host metrics hoặc synthetic test phù hợp.

**Sai lầm:** Một PCAP từ ENI nguồn không thấy return SYN-ACK nên quy gateway X drop. Nó chỉ cho biết return packet **không xuất hiện tại ENI ở cửa sổ và filter đó**, trừ khi còn evidence ở các hop trung gian.

### 7.2. Firewall, NAT Gateway và Load Balancer là những vantage khác

| AWS telemetry | Phần có thể xác minh | Giới hạn |
| --- | --- | --- |
| VPC Flow Logs | Flow metadata theo VPC/subnet/ENI được hỗ trợ | Không có HTTP body, không phải PCAP |
| AWS Network Firewall logs/metrics | Matching rule/actions, policy và inspection errors trong phạm vi firewall | Không bao phủ flow bypass firewall hoặc app behavior |
| NAT Gateway CloudWatch metrics và telemetry khả dụng | Connections, port allocation/packet drops/capacity theo metrics có sẵn | Không nhất thiết trả chính xác toàn NAT 5-tuple mapping |
| ALB/NLB access/connection/target health logs và metrics | Frontend/backend status, target, health, thời gian, theo loại LB | Tính năng/trường khác ALB và NLB; không phải mọi TCP packet |
| EC2 guest packet capture | Gói trên vNIC/namespace và OS TCP state | Không nhìn toàn AWS fabric |
| CloudTrail/config history | Ai thay network resources khi nào | Không xác minh traffic đã đi |

Đối chiếu **cùng request** bằng timestamps, destination target và trace/request ID khi có. Một Network Firewall DENY mà app vẫn trả HTTP 200 có thể là hai đường khác nhau, đúng protocol khác, route chưa steer qua firewall hoặc log thuộc request khác.

### 7.3. Phân tích path tới firewall appliance

Reachability Analyzer có thể phát hiện blocker thuộc **cấu hình AWS được hỗ trợ**, nhưng một firewall appliance tự quản lý chạy trong EC2 có rules/conntrack riêng, routes trong guest và khả năng phân tích khác. Kết quả “reachable tới ENI của NVA” **không tự đảm bảo** NVA bật IP forwarding, kiểm policy đúng hay chuyển packet tới destination. Cần capture/OS route/firewall verdict ở appliance, return path và NAT state.

### 7.4. AWS Reachability Analyzer không thay thế kiểm tra runtime

Các lỗi chỉ xuất hiện khi NAT port exhaustion, conntrack pressure, ENI packet drops, node CPU quá tải hoặc target service chưa listen thường không thể được loại trừ bằng một phép phân tích tĩnh. Gắn **realtime counters/app errors** với route/policy analysis. Nếu analyzer báo unreachable tại rule X còn application hiện hoạt động, so cùng 5-tuple/IPv4/IPv6, source NIC và thời điểm; không bật/tắt rule X chỉ vì hai tên tài nguyên giống nhau.

## 8. Azure Network Watcher: IP flow verify kiểm gì?

### 8.1. IP flow verify chủ yếu kiểm quy tắc NSG

Trong Azure, **Network Watcher IP flow verify** có thể đánh giá traffic inbound/outbound tới VM NIC theo local/remote IP, port và protocol để xác định **NSG rule** allow/deny trong phạm vi tính năng. Nó thường trả rule hoặc verdict tương ứng, hữu ích khi nhiều NSGs gắn ở subnet/NIC.

**Điều không chứng minh:** Route tới đích tồn tại; NVA forward đúng; service listen; Azure Firewall cho phép; return path đúng; TLS/HTTP thành công. Một kết quả `Access=Allow` chỉ thể hiện **NSG analysis cho flow mô tả**, không phải một TCP SYN đã được gửi.

### 8.2. Ví dụ CLI ở chế độ kiểm tra, không phải traffic application

~~~bash
# Mô tả mẫu; dùng VM/RG, nguồn/đích và subscription thật đã được phép.
az account show

az network watcher test-ip-flow \
  --resource-group RG \
  --vm VMNAME \
  --direction Outbound \
  --protocol TCP \
  --local 10.42.10.25:51834 \
  --remote 203.0.113.80:443
~~~

Tên lệnh, flags và yêu cầu resource state/RBAC có thể phụ thuộc phiên bản Azure CLI/Network Watcher; kiểm `az network watcher test-ip-flow -h` và effective NSG thực khi làm việc. Lệnh đánh giá rule, **không nên gọi là test TLS hoặc gửi HTTP request thật**.

### 8.3. Vì sao NSG Allow nhưng TCP timeout?

~~~text
IP flow verify:    Allow (NSG)
VM guest SYN:      10.42.10.25 -> 203.0.113.80:443
Effective route:   0.0.0.0/0 -> NVA 10.42.1.10
NVA firewall log:  DENY theo custom policy
Application:       TCP connect timeout
~~~

Không mâu thuẫn. NSG cho phép đúng flow tại các điểm NSG được phân tích; một **appliance/next hop độc lập** chặn gói tiếp theo. Nếu không có NVA verdict, chỉ có một giả thuyết; kiểm guest PCAP, effective route và NVA traffic logs.

### 8.4. Inbound return port dễ bị so sai

Một client gọi TCP/443 dùng source port tạm, ví dụ 51834. Nếu IP flow verify cấu hình sai local/remote port/direction, ta có thể phân tích **một flow khác** với phản hồi thật. NSG thường stateful, nhưng một NACL/appliance/firewall ở chặng khác có thể có semantics khác. Ghi source/destination **sau NAT** và actual direction trước khi so verdict.

## 9. Azure Network Watcher: Next hop và effective routes

### 9.1. Next hop là dự đoán route theo cấu hình

**Next hop** phân tích bước định tuyến được chọn từ một VM/source IP đến destination IP trong mô hình Azure. Nó giúp tìm next hop loại `VirtualNetwork`, `VirtualAppliance`, `Internet`, gateway hoặc tuyến khác theo tính năng, nhưng không tự xác nhận packet vượt qua NVA/firewall hay application.

Ví dụ với Azure CLI:

~~~bash
az network watcher show-next-hop \
  --resource-group RG \
  --vm VMNAME \
  --source-ip 10.42.10.25 \
  --dest-ip 203.0.113.80
~~~

Khi guest có nhiều NIC/IP, cần chọn **source IP đúng với app socket**. Next hop phân tích một destination cụ thể; nếu application dùng proxy hoặc AAAA, kết quả tới `203.0.113.80` không chứng minh path ứng dụng thực.

### 9.2. Đọc effective route table của NIC

~~~bash
# Chỉ đọc NIC thực và các effective routes/NSG theo RBAC.
az network nic show \
  --resource-group RG --name NICNAME

az network nic show-effective-route-table \
  --resource-group RG --name NICNAME

az network nic list-effective-nsg \
  --resource-group RG --name NICNAME

az network vnet subnet show \
  --resource-group RG --vnet-name VNET --name SUBNET
~~~

Azure có **system routes, user-defined routes (UDR)** và có thể có BGP routes. Route table UDR được tạo nhưng **không attach vào subnet nguồn** không nhất thiết ảnh hưởng VM. Một route effective có thể dẫn tới Virtual Appliance/NVA, nơi có chính sách guest OS và IP forwarding ngoài phạm vi Next hop.

### 9.3. Ví dụ Analyzer dự đoán hợp lý nhưng flow không đến đích

~~~text
NIC effective route:
  10.99.0.0/16 -> VirtualAppliance 10.42.1.10

Next hop:
  VirtualAppliance 10.42.1.10

Guest VM capture:
  TCP SYN ra NIC nguồn

NVA capture:
  SYN tới, nhưng không có egress SYN do IP forwarding/rule deny

Destination VM:
  Không nhận SYN
~~~

Next hop hoàn toàn có thể “đúng” mà packet dừng ở NVA. Chỉ thay subnet route khi có evidence route sai; nếu NVA không forward hoặc deny đúng policy, lỗi ở bước sau.

### 9.4. Azure NAT Gateway khác route target kiểu AWS

Azure NAT Gateway thường **được liên kết với subnet** để cung cấp outbound SNAT theo chính sách, chứ không luôn biểu diễn thành UDR `0.0.0.0/0 -> NAT Gateway ID` giống AWS. Next hop ra Internet và NAT association đều cần kiểm theo Azure networking semantics. Việc analyzer trả `Internet` **không loại trừ** SNAT qua Azure NAT Gateway, hoặc không chứng minh NAT public IP/ports đủ capacity.

## 10. Azure Connection Troubleshoot và Connection Monitor

### 10.1. Không phải mọi Network Watcher feature đều chỉ phân tích tĩnh

**Connection troubleshoot** có thể thực hiện **phép kiểm connectivity thực tế** giữa một source resource được hỗ trợ và destination IP/FQDN/port theo configuration, đồng thời cung cấp thông tin chẩn đoán đường kết nối. **Connection Monitor** có thể chạy probes/giám sát định kỳ từ endpoints được cấu hình và lưu kết quả theo thời gian.

Điểm quan trọng: Khi tính năng chủ động phát probe, nó cung cấp **bằng chứng traffic của chính probe**, chứ không thuần là static route analysis. Nhưng vẫn **chưa tương đương** với request từ process ứng dụng nếu source identity, TCP options, DNS resolver, TLS config, proxy, subnet, region hoặc thời gian khác nhau.

### 10.2. Giữ đúng source resource

~~~text
Production app source:
  VM app-a, NIC 10.42.10.25, proxy enabled
  Requests https://api.example.com/v1/order via HTTP CONNECT

Connection troubleshoot configured:
  VM jumpbox-b, NIC 10.42.50.20, direct TCP/443
  Destination 203.0.113.80

Result of probe:
  TCP success from jumpbox-b
~~~

Kết quả chỉ chứng minh probe **từ jumpbox-b tới đích** hoạt động; không chứng minh app-a qua proxy có quyền, DNS chọn cùng IP, hoặc application order API trả 200.

### 10.3. Các câu hỏi khi đọc probe result

- Probe phát **từ đâu**? VM/source agent/subscription và NIC nào?
- Probe nhắm hostname, IP, port, protocol nào? Resolve DNS ở đâu?
- Có firewall/NAT/proxy/Service Mesh interception khác app không?
- Probe kiểm TCP handshake, ICMP, HTTP hay tiêu chí nào? Có TLS certificate verification không?
- Timestamp và frequency đủ khớp outage không? Một lần pass buổi sáng không loại trừ lỗi giờ cao điểm.
- Hệ thống có packet loss/latency sampling? Thời gian kiểm và phép đo app có cùng timeout không?

### 10.4. Cách dùng hiệu quả

Kết hợp Connection Monitor với app traces: nếu synthetic probe từ app subnet báo loss cùng giờ với 5xx app, nghi common network path. Nếu probe luôn pass nhưng app fail, kiểm khác biệt **request type, source/identity, endpoint, cache, proxy, backend và tải** trước khi quy tool sai.

## 11. Azure virtual network flow logs và packet capture

### 11.1. VNet flow logs là metadata ở phạm vi được bật

Azure có các cơ chế ghi flow telemetry, bao gồm **virtual network flow logs** và một số cấu hình **NSG flow logs kế thừa** tùy môi trường/lifecycle. Không coi schema, khả năng tạo mới hay retention hai loại là giống nhau hoặc đoán tình trạng sản phẩm qua một hướng dẫn cũ. Phải xem logging resource, collector, storage, traffic analytics và trường thực đang có.

Flow records có thể mô tả source/destination, protocol/port, direction, policy decision/state và volume theo cách schema hỗ trợ; **không phải PCAP**. Nếu record thiếu, kiểm ingestion delay, collector coverage, aggregation, NSG/VNet scope và actual flow path.

### 11.2. Azure Firewall/NVA logs là vantage bổ sung

Nếu UDR hướng packet qua Azure Firewall hoặc NVA, lưu lượng có thể bị firewall policy **sau khi NSG allow**. Firewall logs về network/application rules, DNS proxy, DNAT/SNAT và session state sẽ giúp nối evidence. Một NSG Allow không thể phủ định matched firewall Deny thuộc cùng flow/timestamp.

### 11.3. Network Watcher packet capture

Network Watcher hỗ trợ các tính năng packet capture từ nguồn VM được hỗ trợ theo quyền và cấu hình. Capture có thể tạo artifacts, dùng storage/compute/network bandwidth và chứa dữ liệu nhạy cảm; **không tự bật capture rộng trên production**. Chọn source, duration, filter (IP/port/protocol) và quyền truy cập lưu trữ tối thiểu.

Nếu capture trên VM cho thấy SYN được gửi, điều đó **không chứng minh** packet tới next hop NVA hoặc destination. Để định vị drop, cần capture/flow logs ở **hai bên điểm nghi vấn** theo cùng timestamp và translated 5-tuple.

### 11.4. Những bằng chứng nên ghép cạnh nhau

| Nguồn Azure | Điều nói được | Phần thiếu |
| --- | --- | --- |
| IP flow verify | NSG verdict của flow mô hình hóa | Không biết route/NVA/listener |
| Next hop + effective routes | Hướng route theo Azure config | Không xác nhận packet delivered |
| Connection troubleshoot | Result của active connectivity probe theo source/target hỗ trợ | Không là toàn app transaction |
| Connection Monitor | Probe trends theo nơi được cấu hình | Không đại diện tất cả clients |
| Virtual network flow logs | Flow metadata được thu theo scope | Không có per-packet timeline |
| Azure Firewall/NVA logs | Decision khi flow đi qua firewall | Không bao phủ bypass/alternative path |
| Guest/Network Watcher PCAP | Packet ở VM/interface được thu | Không nhìn toàn fabric |
| App/LB logs | Service/HTTP/TLS result và selected upstream | Không tự chỉ route nào drop |




## 12. Google Cloud Connectivity Tests: cấu hình và live data plane

### 12.1. Không gộp toàn bộ Connectivity Tests thành static-only

**Google Cloud Network Intelligence Center Connectivity Tests** kiểm đường kết nối giữa các endpoints theo topology và cấu hình Google Cloud được hỗ trợ. Với một số trường hợp nguồn/đích và tính năng có hỗ trợ, sản phẩm có thể cung cấp thêm **live data-plane analysis** bằng phép đo chủ động. Vì vậy cần phân biệt rõ trong result:

- **Configuration analysis:** suy luận path dựa trên VPC routes, firewall rules/policies, forwarding/peering/VPN và service-specific behavior được mô hình hóa.
- **Live data-plane analysis (nếu có):** phản ánh phép kiểm thực tế do công cụ tiến hành trên đường hỗ trợ tại thời gian thử.
- **Không có live probe hoặc không supported:** kết quả chỉ là phân tích cấu hình trong phạm vi nó biết; không suy kết quả probe đã được chạy.
- **Live probe pass** vẫn chỉ thuộc probe/endpoint/port/protocol được chọn, không phải HTTP/gRPC business transaction từ mọi application instance.

Tính năng, endpoints và trường kết quả có thể thay đổi theo thời gian và loại network; đọc chi tiết trace/coverage của **test đã thực hiện** chứ không dựa tên sản phẩm.

### 12.2. Đọc source/destination và routes theo GCP model

Google Cloud VPC routes không có cùng mô hình “mỗi subnet gắn một route table” như AWS. Route applicability có thể phụ thuộc network, region, priority, instance tags/service accounts, policy-based routes, dynamic routing, route type và next hop. **Configuration analysis phải khớp với network interface/VPC cụ thể của VM source**, không chỉ một subnet có CIDR gần giống.

Một connectivity test tới VM destination có thể phân tích những components GCP quản lý; một firewall/NVA hoặc on-prem network ngoài coverage yêu cầu log/capture ngoài công cụ. Trạng thái `Drop` theo một firewall rule cụ thể là **dự đoán cấu hình** trừ khi có live evidence tương ứng.

### 12.3. CLI chỉ đọc để xem tests đã có

~~~bash
# Chỉ đọc đúng project có quyền. Test IDs là ví dụ.
gcloud config get-value project

gcloud network-management connectivity-tests list \
  --project PROJECT

gcloud network-management connectivity-tests describe TEST_NAME \
  --project PROJECT

gcloud compute instances describe VMNAME \
  --zone ZONE --project PROJECT \
  --format='json(networkInterfaces)'

gcloud compute routes list --project PROJECT
~~~

Tên options, version của `gcloud` và IAM permissions phải được xác minh trên môi trường thực; `PROJECT`, `TEST_NAME`, `ZONE`, `VMNAME` chỉ là placeholders. Việc tạo/chạy test mới có thể dùng APIs, quota/chi phí và resource-level permissions; chỉ thực hiện khi có authorization, không mặc định một lệnh read sẽ tự tạo probe.

### 12.4. Ví dụ configuration reachable nhưng không có app request

~~~text
Connectivity Test configuration analysis:
  Source = app-vm-a, destination = backend-vm-b, TCP/443
  Result = Reachable in modeled GCP path

Live data-plane analysis:
  Not performed / unsupported for this selected path (ví dụ)

Guest packet capture:
  SYN emitted, SYN-ACK returns, TCP established

App:
  TLS certificate for backend-vm-b does not match api.example.com
  HTTPS fails before HTTP
~~~

Route/firewall path và TCP đều hoạt động, nhưng TLS identity fail. Kết quả analyzer không phủ định một lỗi **cao hơn TCP**. Nếu live probe cũng pass ở một port khác hoặc source khác, lại càng phải tránh gộp thành cùng request.

### 12.5. Configuration unreachable nhưng app hoạt động?

Có thể người vận hành đã chọn **wrong VM NIC**, wrong destination IP, một internal FQDN được app resolve khác, test chưa cập nhật sau route change hoặc app đi qua **HTTP proxy** chứ không có kết nối trực tiếp tới origin. Cũng có thể một kiểu path/provider feature không được mô hình hóa đầy đủ. Kiểm từng giả thuyết bằng socket/PCAP/selected-IP và trace path; không tuyên bố config analysis sai chỉ vì ứng dụng “đang mở được”.

## 13. Google Cloud VPC Flow Logs và firewall rule logging

### 13.1. VPC Flow Logs là sampled/aggregated telemetry

Google Cloud **VPC Flow Logs** cung cấp flow metadata trong scope được bật, với sampling/aggregation và metadata enrichment theo cấu hình và tính năng. Một record không đồng nghĩa từng packet; tỷ lệ lấy mẫu, thời gian tổng hợp, tài nguyên được hỗ trợ và log filters có thể khiến một flow **không xuất hiện**.

Khi so với PCAP, ghi rõ:

- Nguồn logs bật ở VPC/subnet/interface/resource nào theo khả năng của hiện tại.
- Sampling/aggregation/reporting options và log delivery delay.
- Protocol, source/destination IP/port và flow direction.
- Tên VM, VPC, subnet, region/zone, instance ID và metadata enrichment (khi có).
- Traffic qua Cloud NAT, load balancer, VM hay GKE Pod được nhìn thấy **ở tầng nào**; PodIP có thể bị SNAT trước điểm logging.
- Query thời gian UTC có bao trùm cửa sổ outage và đã chờ ingestion đúng không.

**Kết luận “Flow Logs không thấy traffic ⇒ client không gửi gói” không hợp lệ** khi không có bằng chứng về logging coverage/sampling và vantage.

### 13.2. Firewall Rules Logging bổ sung policy verdict

VPC firewall rules/policies của Google Cloud có thể có logging về allow/deny matches tùy loại policy, rule và cấu hình logging. Một **matched deny log** cho đúng source/destination/port/time là bằng chứng khoanh policy; nhưng nếu packet bị route tới NVA hoặc dịch vụ khác ngoài phạm vi rule đó, một GCP firewall allow không bảo đảm backend nhận packet.

Khi đọc log, đừng chỉ nhìn tên rule; xác nhận priority, action, direction, network, target tags/serviceAccounts, source ranges, protocol/port, address family và **effective hierarchical policy** nếu áp dụng.

### 13.3. Cloud NAT logs và metrics

Đối với VM không có public external IP, **Cloud NAT** có thể phục vụ eligible outbound flows qua default internet gateway routing theo GCP semantics. Cloud NAT không phải một AWS-style route next hop `0.0.0.0/0 -> nat-id`. Khi config analysis cho rằng route ra Internet hợp lệ nhưng app vẫn timeout, kiểm:

- NAT configuration bao phủ đúng VPC/subnet/source IP ranges và region chưa.
- External address/port allocation và connection/dropped packet metrics.
- NAT logging có bật/ghi đúng loại sự kiện không; data source có pre/post-NAT tuple hay metadata đủ ghép không.
- Egress firewall đã allow đúng flow chưa.
- Destination server có allowlist public egress IP của NAT không.
- Có khác biệt theo destination IP/port/connection churn hoặc giờ cao điểm không.

Một active probe nhỏ pass không loại trừ NAT port exhaustion **chỉ xuất hiện dưới tải**. Cần metrics/error rate/time windows và controlled reproduction, không tăng all NAT public IPs theo suy đoán.

### 13.4. Logging một rule khác route proof

Nếu VPC firewall logging cho `ALLOW`, packet vẫn có thể không tới backend vì route/next hop/LB/NAT/return path hoặc service listener. Nếu Firewall Logging có `DENY` từ Pod NodeIP sau SNAT, phải ghép source Pod→Node/NAT mapping trước khi quy sai policy theo PodIP. Cloud audit/config logs và data-plane logs có mục đích khác, không hoán đổi.

## 14. Google Cloud Packet Mirroring và các vantage khác

### 14.1. Packet Mirroring để xem lưu lượng tại nguồn được hỗ trợ

Google Cloud **Packet Mirroring** có thể sao chép traffic từ nguồn VM/NIC được hỗ trợ tới collectors theo mirror policies, filters và hạ tầng đích. Nó phục vụ quan sát gói thật, không phải tool cấu hình route. Một số traffic/kiểu interface/managed service không thể giả định đều mirror được; cần xác minh coverage, limit, region và permissions.

**Bảo mật:** packet copies có thể chứa IP/hostnames, TLS metadata, HTTP cleartext hoặc credentials nếu app không mã hóa. Không tạo collector/scope ghi tất cả traffic toàn VPC khi chưa có phê duyệt; phải giới hạn filter, duration, retention, IAM và tránh làm ảnh hưởng băng thông/CPU.

### 14.2. Packet capture trong VM vẫn rất hữu ích

~~~bash
# Linux VM trong lab được phép; địa chỉ tài liệu phải thay bằng remote thực.
sudo tcpdump -ni any 'host 203.0.113.80 and tcp port 443'

ss -tn
ip -4 route get 203.0.113.80
~~~

`tcpdump` chỉ cho thấy packet được quan sát tại interface/namespace đó. Với GKE CNI/eBPF/tunnel, NIC của node có thể thấy **outer NodeIP traffic** thay vì PodIP của request; cần ghép source namespace/PodIP→NodeIP SNAT và service proxy path.

### 14.3. Load balancing và proxy logs

GCP Cloud Load Balancing có nhiều loại L4/L7, proxy-based và passthrough behaviors; log formats và available fields khác nhau. Một frontend connection `ACCEPT` không đồng nghĩa backend health. Ghi:

- Frontend VIP/port/protocol và client source IP sau NAT nếu có.
- Chosen backend/service, instance group/NEG và health state.
- HTTP status, error reason, request ID/trace và upstream latency nếu được logging hỗ trợ.
- Kết nối từ proxy/data plane tới backend có phải một TCP leg mới không.
- Security policy/WAF/IAP/auth ở L7 có từ chối request sau TCP handshake không.

Nếu chỉ thấy 502/503 từ LB, nguồn sự cố có thể thuộc **backend path** hoặc app readiness. Đừng đổi VPC route của client trước khi biết selected backend và proxy→backend connectivity.

## 15. Ma trận ba nền tảng: công cụ nào trả lời câu hỏi nào?

| Mục tiêu chẩn đoán | AWS | Azure | Google Cloud |
| --- | --- | --- | --- |
| Đường theo cấu hình | VPC Reachability Analyzer | Network Watcher Next hop, effective routes, IP flow verify (theo phạm vi) | Connectivity Tests configuration analysis |
| Chủ động kiểm connectivity | Guest/application probe; tools được triển khai riêng | Connection troubleshoot, Connection Monitor theo nguồn hỗ trợ | Connectivity Tests live data-plane analysis khi hỗ trợ; guest probe |
| Metadata traffic | VPC Flow Logs | Virtual network flow logs, logging kế thừa nếu có | VPC Flow Logs sampled/aggregated |
| Policy verdict | SG/NACL config, Network Firewall logs, VPC Flow Logs action | IP flow verify NSG, Azure Firewall logs, effective security rules | Firewall rule logging/effective policies |
| Per-packet evidence | EC2 PCAP, VPC Traffic Mirroring theo scope | Guest/Network Watcher packet capture | Guest PCAP, Packet Mirroring |
| NAT/egress | NAT Gateway metrics/config/logs hỗ trợ | Azure NAT Gateway, Azure Firewall/NVA telemetry | Cloud NAT logs/metrics/config |
| LB → backend | ALB/NLB logs/health và target telemetry | Application Gateway/Load Balancer/Front Door logs theo loại | Cloud Load Balancing logs/health và backend telemetry |
| Business response | App/HTTP/TLS/gRPC logs | App/HTTP/TLS/gRPC logs | App/HTTP/TLS/gRPC logs |

Không xây một workflow cứng “bấm nút Reachable là network pass” áp cho mọi cloud. Ngay cả công cụ **cùng mục tiêu tên gọi** cũng có khác biệt về resource coverage, static vs active test, logging schema, RBAC, supported protocols, region và feature version. Khi sản phẩm mới xuất hiện hoặc thay đổi, giữ **nguyên tắc bằng chứng** và đọc capability thực tế trước khi triển khai.

## 16. Định vị sự mâu thuẫn có vẻ xảy ra

### 16.1. Sáu lý do phổ biến khiến hai công cụ cho kết quả khác

1. **Khác endpoint:** Analyzer tới IP A, app DNS chọn IP B; public vs private endpoint hoặc Service/Load Balancer chọn backend khác.
2. **Khác nguồn:** Analyzer từ NIC A, probe từ jumpbox B, app từ Pod có egress NAT/sidecar khác.
3. **Khác thời điểm:** Route/security đổi giữa outage, test, log ingestion; connection cũ giữ state qua config update.
4. **Khác protocol/port:** ICMP ping, TCP/443, UDP/443 QUIC, gRPC/8443 là các flows khác.
5. **Khác tầng:** Route reachable, flow allowed, TCP established nhưng TLS cert fail hoặc backend HTTP 503.
6. **Khác vùng quan sát/coverage:** Static model không thấy custom appliance internals; flow logs có sampling; PCAP thiếu interface/offload/tunnel; app qua proxy/LB có nhiều TCP legs.

Không giải quyết mâu thuẫn bằng cách chọn công cụ mình tin hơn; hãy **chuẩn hóa các biến** và xác định kết quả nào nói được điều gì.

### 16.2. Bảng kiểm tương đương phép đo

| Thuộc tính | Analyzer | Flow log/PCAP | Application | Có khớp? |
| --- | --- | --- | --- | --- |
| UTC window | Snapshot/analysis time | Record/capture timestamp | Request timestamp | Phải ghi |
| Source | Resource/NIC/source IP | Source IP sau/before NAT | Process/socket identity | Phải đối chiếu |
| Destination | Resource/IP trong test | IP/port quan sát | DNS-selected/proxy target | Phải đối chiếu |
| Port/protocol | Điều kiện input | 5-tuple thực | Protocol thực (h1/h2/gRPC/UDP) | Phải đối chiếu |
| Network path | Route domain, modeled hops | Actual capture/log vantage | Client→proxy→backend | Có thể khác |
| Policy | SG/NSG/firewall model | Matched verdict nếu có | Authorization outcome | Khác lớp |
| IP family | IPv4/IPv6 chọn trong input | A/AAAA và packet family | Resolver selection | Phải đối chiếu |

Chỉ khi các thuộc tính tương đương, kết quả khác nhau mới gợi ý **coverage gap hoặc runtime behavior** đáng điều tra sâu hơn.


## 17. Phát probe ứng dụng từ đúng nguồn

### 17.1. Tách DNS, TCP, TLS và HTTP thành từng mốc

Trên Linux VM/container có cURL và quyền gọi endpoint read-only:

~~~bash
getent ahosts api.example.com

curl --retry 0 --connect-timeout 3 --max-time 15 \
  --silent --show-error --output /dev/null \
  --write-out 'remote=%{remote_ip} port=%{remote_port} code=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  https://api.example.com/health

# Với nhiều A records, ép từng IP nhưng vẫn giữ Host/SNI/certificate.
curl --retry 0 --connect-timeout 3 --max-time 15 \
  --resolve api.example.com:443:203.0.113.80 \
  -v https://api.example.com/health
~~~

`time_namelookup`, `time_connect`, `time_appconnect` và `time_total` là **mốc thời gian tích lũy** của cURL, không cộng trực tiếp. `code=000` nghĩa là chưa lấy được HTTP status; cần đọc exit code và stderr để phân biệt DNS/TCP/TLS/timeout. Khi có `HTTPS_PROXY`, cURL có thể kết nối tới proxy trước và trường `remote_ip` có thể là proxy chứ không phải origin; phải đọc verbose/proxy settings.

### 17.2. Đọc guest source IP và route

~~~bash
ip -br addr
ip -4 route
ip -6 route
ip rule show

# Guest route lookup, không tự là cloud effective route.
ip -4 route get 203.0.113.80
ip -4 route get 203.0.113.80 from 10.42.10.25

ss -lnt
ss -tn
~~~

`ip route get` chỉ phản ánh OS/namespace routing, không bao gồm cloud fabric, NAT proxy hoặc firewall policy. Nếu app chạy trong container/Pod, source namespace của workload có thể khác host.

### 17.3. Windows VM

~~~powershell
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4
Test-NetConnection -ComputerName 'api.example.com' -Port 443 -InformationLevel Detailed
curl.exe --verbose --max-time 15 https://api.example.com/health
~~~

Trong Windows PowerShell 5.1, `curl` có thể là alias của `Invoke-WebRequest`; dùng `curl.exe` cho cURL. `Test-NetConnection -Port` đo TCP connect, không verify TLS/HTTP. Ghi `RemoteAddress`, `SourceAddress`, `InterfaceAlias` và đối chiếu cloud NIC.

### 17.4. Probe của jumpbox không thay application

Quản trị viên từ jumpbox có thể dùng SG/NSG, subnet, public NAT IP, DNS resolver, Service identity và proxy khác ứng dụng. Probe pass chỉ khẳng định **flow từ jumpbox** hoạt động; không chứng minh app VM/Pod khỏe. Khi không thể phát probe từ workload production, ghi rõ hạn chế và dùng telemetry thật của process kết hợp phép thử canary có điều kiện tương đương.

## 18. TCP SYN, SYN-ACK và RST: bằng chứng ở packet level

### 18.1. Ba dạng quan sát cơ bản

~~~text
A. TCP connect:
   Client -> Server: SYN
   Server -> Client: SYN-ACK
   Client -> Server: ACK

B. Từ chối chủ động:
   Client -> Server: SYN
   Server hoặc middlebox -> Client: RST/ACK

C. Không hoàn tất:
   Client -> Server: SYN
   Client -> Server: SYN retransmissions
   Chưa nhận SYN-ACK/RST trước deadline
~~~

- Trường hợp A: TCP handshake tiến triển, chưa chứng minh TLS/HTTP.
- Trường hợp B: active refusal/reset, không gọi silent packet drop; xác định nguồn RST.
- Trường hợp C: source không thấy phản hồi; có thể SYN bị drop **hoặc** SYN-ACK mất đường về, cần captures hai phía.

### 18.2. Capture đúng flow

Ở guest Linux đã có quyền:

~~~bash
sudo tcpdump -ni any 'host 203.0.113.80 and tcp port 443'
~~~

Capture tại guest thường thấy **pre-NAT private tuple** nếu managed NAT ở cloud fabric, không tự thấy public SNAT address. PCAP có thể chứa dữ liệu nhạy cảm; giới hạn interface/filter/duration và lưu theo policy. Không capture toàn production VPC khi không có approval.

### 18.3. Capture filter và Wireshark display filter khác cú pháp

~~~text
BPF capture filter:
host 203.0.113.80 and tcp port 443

Wireshark display filter:
ip.addr == 203.0.113.80 && tcp.port == 443

Useful display:
tcp.flags.syn == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
~~~

`tcp.stream == N` là trường display/stream được Wireshark gán, không phải BPF capture filter. TLS được mã hóa; không đọc HTTP payload nếu không có khóa giải mã và quyền phù hợp.

### 18.4. Ma trận điểm đo

| Vantage | Điều có thể xác minh |
| --- | --- |
| Client application/socket | Remote IP, protocol, deadline và source IP được chọn |
| Client guest NIC | SYN có rời nguồn, source/destination tuple nào |
| Cloud Flow Logs | Policy/metadata trong scope được thu |
| NAT/NVA/firewall | Packet có đi qua, translation/verdict/state |
| Destination guest NIC | SYN đến và peer gửi SYN-ACK/RST? |
| Return NAT/NVA path | SYN-ACK đi về đúng tuple/route không? |
| Client guest NIC inbound | SYN-ACK có tới nguồn không? |
| TLS/HTTP/application logs | Kết quả protocol và nghiệp vụ |

Một PCAP ở client không thể chứng minh server có nhận SYN. Một packet vắng mặt chỉ có ý nghĩa khi biết **interface/filter/time/capture drops và encapsulation**. Các flow logs có thể xuất hiện trễ hơn event time.

## 19. ICMP, UDP, DNS và QUIC: không so sai giao thức

### 19.1. Ping không xác minh TCP port

ICMP Echo có thể bị SG/NSG/NACL/firewall lọc độc lập. Ping `False` trong khi TCP/443 và HTTPS pass hoàn toàn có thể đúng chính sách. Analyzer được cấu hình TCP/443 không được đối chiếu chỉ bằng `ping`.

### 19.2. UDP không có TCP SYN/SYN-ACK

DNS có thể chạy qua UDP/53 hoặc TCP/53, DoT, DoH; HTTP/3 dùng QUIC UDP/443. Một phép TCP connect tới port 53 hoặc 443 **không kiểm thử** UDP path. Dùng client đúng protocol, packet/flow logs UDP và response/timing phù hợp. Không cấu hình Azure IP flow verify TCP nếu ứng dụng thực dùng UDP.

### 19.3. Traceroute không hiển thị toàn bộ virtual fabric

Virtual next hops có thể không phản hồi TTL/Hop Limit probes. Dấu `*` có thể do ICMP bị rate-limit/filter; không chứng minh TCP/443 bị drop ở hop đó. Đường traceroute ICMP/UDP có thể khác data path TCP do ECMP, proxy hoặc policies. Kết hợp effective route, matched flow logs và application probe.

### 19.4. Latency/packet loss phải theo endpoint

Một hop trung gian trả ít ICMP trong traceroute nhưng đích nhận đủ không chứng minh link mất packets. Muốn khẳng định end-to-end loss cần đo source/destination packet counters hoặc application TCP retransmissions và timing; không ngoại suy từ rate-limit ICMP tại thiết bị trung gian.

## 20. NAT, proxy và các 5-tuples đã dịch

### 20.1. SNAT thay peer source identity

~~~text
Guest before NAT:
  10.42.10.25:51834 -> 203.0.113.80:443

After SNAT:
  198.51.100.50:42019 -> 203.0.113.80:443

Remote server sees:
  peer = 198.51.100.50:42019
~~~

Nếu tìm `10.42.10.25` trong remote logs không thấy, **không** đủ kết luận traffic không tới đích. NAT có thể giữ/đổi port, chọn nhiều public IP và giới hạn capacity tùy provider. Ghép pre/post-NAT mapping khi telemetry hỗ trợ; không bịa mapping khi không có chứng cứ.

### 20.2. Proxy tạo kết nối thứ hai

~~~mermaid
flowchart LR
  C["Client 10.42.10.25"] -->|"TCP leg 1"| P["L7 proxy / Load Balancer"]
  P -->|"TCP leg 2"| B["Backend 10.99.20.40"]
  P -. "HTTP 502/503 nếu upstream fail" .-> C
~~~

~~~text
Leg 1: client:ephemeral -> proxyVIP:443 (TLS/HTTP)
Leg 2: proxyPrivateIP:ephemeral -> backendPrivateIP:8080 (TCP/HTTP)
~~~

Một analyzer từ client tới backend có thể cho unreachable **đúng security design** vì client chỉ dial proxy. Analyzer client→VIP reachable không chứng minh proxy→backend healthy. Dùng request ID, selected upstream và target health để nối hai legs; không cố ghép một TCP 5-tuple xuyên proxy terminate/re-originate.

### 20.3. Pod/mesh và cloud flow logs

Trong Kubernetes/Docker, application Pod có PodIP nhưng traffic đi qua node NAT, egress gateway hoặc sidecar có thể mang NodeIP/tunnel source khi nhìn từ cloud NIC. Probe từ node host không có cùng namespace/mesh identity với app. Ghi PodIP→NodeIP translations, source security identity và dataplane mode khi đối chiếu analyzer cấp VM với flow thật.

### 20.4. ECMP và lựa chọn path theo flow hash

Hai TCP connections cùng destination IP/port nhưng source port khác có thể chọn nhánh khác trong ECMP/transport-aware routing. Một analyzer hiển thị possible paths không nhất thiết cho biết **nhánh real-time** của mọi 5-tuple. Khi nghi một nhánh hỏng, cần route/flow telemetry có path identity và controlled samples với limits, không tuyên bố toàn gateway lỗi từ một flow.



## 21. Forward path và return path phải được kiểm riêng

### 21.1. Analyzer forward reachable nhưng TCP timeout

~~~mermaid
sequenceDiagram
  participant C as Client VM
  participant F as Stateful firewall/NVA
  participant S as Destination server
  C->>F: TCP SYN
  F->>S: Forward SYN
  S-->>F: SYN-ACK, hoặc trả theo route khác
  Note over F: State/return path không phù hợp
  C->>C: SYN retry và connection timeout
~~~

Đường đi A→B có route/allow hợp lệ không đảm bảo B→A đi lại **qua firewall/NAT state cần thiết**. Một VM đích có thể trả SYN-ACK về source prefix theo default route sai, hoặc stateful appliance nhìn một chiều nên reject. Kiểm effective routes của **cả nguồn và đích**, route tables ở transit attachments, firewall session logs và packet captures hai hướng.

### 21.2. Stateless ACL cần ephemeral return ports

Client source port 51834 gọi destination TCP/443; phản hồi có **source port 443, destination port 51834**. NACL stateless hoặc firewall return rule không phù hợp có thể chặn SYN-ACK dù outbound TCP/443 đã được allow. Statefulness không giống nhau giữa AWS SG, NACL, Azure NSG, cloud firewall và NVA. Không mở mọi ephemeral ports ở mọi zone nếu chưa xác định required flow và security policy.

### 21.3. Khi NAT tham gia đường về

Trong outbound SNAT, destination trả về public NAT IP và translated port; NAT cần còn mapping, route và capacity. Một long-lived gRPC stream có thể reset sau idle timeout trong khi TCP connect probe mới pass. Cần session age/keepalive, NAT metrics và app error timeline; không sửa route chỉ vì hai phép thử khác nhau về thời lượng.

### 21.4. Kết luận có mức độ tin cậy

Không nên viết “analyzer reachable ⇒ packet hai chiều chắc chắn được chuyển”. Nên viết: “Forward configuration path hợp lệ; client capture thấy SYN; destination capture thấy SYN và gửi SYN-ACK; client không thấy SYN-ACK. Bằng chứng nghi return route/NAT/firewall hoặc capture gap, cần matched logs ở chặng ngược.” Khi matched deny log xuất hiện đúng 5-tuple/time, lúc đó mới quy chính xác điểm chặn.

## 22. Timeline cấu hình và lưu lượng thực

### 22.1. Đổi route giữa outage và analyzer

~~~text
09:10:00 UTC  Route subnet app -> NAT-OLD, next hop invalid
09:11:00 UTC  App TCP timeout; PCAP có SYN retransmissions
09:25:00 UTC  Network team đổi next hop -> NAT-NEW
09:32:00 UTC  Analyzer chạy: Reachable
09:33:00 UTC  Flow log của sự kiện 09:11 vừa được ingest
09:35:00 UTC  cURL từ đúng VM tới API: TCP/TLS/HTTP pass
~~~

Một kết quả analyzer lúc 09:32 **không phủ định** outage lúc 09:11. Cloud flow logs thường có event time/aggregation khác log ingestion time; cần ghi rõ cả hai. Nếu chỉ xếp log theo ingestion time, có thể suy sai thứ tự “traffic fail sau fix”.

### 22.2. Đồng hồ, duration và sampling

Ghi UTC offset hoặc ISO timestamps ở source, destination, analyzer, flow logs và rule changes. Khi hai VM chưa đồng bộ NTP/PTP, không tính one-way delay bằng cách trừ timestamp của hai PCAP. Một Cloud Flow Log record gộp nhiều packets/flows trong interval không biểu diễn một sự kiện SYN duy nhất; số lượng packet/byte là metadata, không chứng minh thứ tự handshake.

### 22.3. Connection cũ sống qua thay đổi cấu hình

Một connection pool giữ socket established và routing/NAT state cũ; test TCP connect mới đi một đường khác sau route change. Vì vậy app hoạt động sau fix còn probe từ khác source fail, hoặc ngược lại. Ghi connection age, actual selected IP, LB affinity, NAT session state; không flush conntrack toàn cluster để “đồng bộ” khi chưa được phê duyệt.

### 22.4. DNS và control-plane convergence

DNS TTL, negative caching, BGP/route propagation, endpoint health, peering activation và policy map sync có thời gian hội tụ. Một analyzer dùng topology mới nhưng ứng dụng còn dial IP cũ. Dựa vào actual socket/PCAP/trace và config-change timeline để phân biệt cache path với route sai. Test lặp số lần nhỏ có giới hạn tại cửa sổ lỗi thay vì phát hàng nghìn probes.

## 23. Private endpoint, DNS split-horizon và IPv4/IPv6

### 23.1. FQDN giống nhau nhưng đường IP khác

~~~text
Ứng dụng trong VNet private:
  db.example.com -> 10.42.20.50
  Route: local/private endpoint

Laptop ngoài VPN:
  db.example.com -> 203.0.113.90
  Route: public internet path

Analyzer tạo từ laptop/đích public:
  Source/target không khớp ứng dụng trong VNet
~~~

Hai kết quả không mâu thuẫn; phải chọn **actual DNS answer từ source app** và resource/endpoint tương ứng. Với managed services, private endpoint approval, NIC/SG/NSG và service auth có thể chặn mặc dù private IP resolve được. Analyzer có thể chỉ mô hình một phần resource path; kết hợp endpoint config + app TLS/error logs.

### 23.2. IPv4 path pass, IPv6 path fail

Với DNS A và AAAA, app có thể chọn IPv6 `2001:db8:100::80`, trong khi analyzer chỉ kiểm IPv4 `203.0.113.80`. IPv4 route `0.0.0.0/0` không tự sinh IPv6 route `::/0` hay egress IPv6 security rules. Kiểm resolver selection, vNIC IPv6 assignments, IPv6 effective routes/ACL và PMTUD; dùng `curl -4`/`curl -6` (nếu công cụ hỗ trợ) từ đúng source. Không tắt IPv6 toàn hệ thống để làm một test thuận lợi.

### 23.3. Hybrid/VPN/Transit/Peering boundaries

Analyzer có thể mô hình tới peering, transit hoặc VPN attachment được hỗ trợ nhưng không thể tự nhìn thấy internal routes/firewalls của một on-prem edge hoặc third-party appliance ngoài coverage. Tunnel `UP` hay path tới gateway reachable chưa chứng minh BGP prefixes được nhận, return route từ mạng đối tác đúng hoặc backend TCP listener khỏe. Cần phối hợp hai đầu network, có 5-tuple và UTC, flow logs ở boundary.

### 23.4. DNS do proxy thực hiện

Một HTTP CONNECT proxy có thể nhận hostname từ client và tự resolve origin. Analyzer dùng public IP do laptop resolve được trong khi proxy dùng private DNS/other VPC. Trước khi nói Cloud VPC routing sai, xác nhận **process nào mở TCP** tới destination và resolver/identity tương ứng.

## 24. Load balancer và NVA: không gộp nhiều kết nối làm một

### 24.1. Frontend success, backend failure

~~~text
Client -> public VIP TCP/443: established
Client TLS verify: successful
GET /api/items: HTTP 503

Proxy/LB:
  Frontend request accepted
  Target pool: no healthy backends (hoặc connect timeout)

Backend:
  App not listening, route/policy thiếu hoặc dependency fail
~~~

Client→VIP analyzer reachable và VPC Flow Log ACCEPT có thể **đúng hoàn toàn**. Lỗi ở leg LB→backend hoặc backend app. Hãy lấy selected target, target health, backend IP/port, LB access logs, backend service logs và route/policy của leg 2.

### 24.2. Analyzer client→private backend có thể unreachable đúng thiết kế

Public client thường bị chặn đi trực tiếp tới private backend; giao dịch hợp lệ phải đi qua LB/proxy. Việc analyzer từ client tới private backend báo blocked **không** có nghĩa website public đang down. Mô hình hai legs thực, ghép request ID hoặc tracing, phân biệt source client public IP và proxy private IP.

### 24.3. NVA/Firewall áp rules động ngoài route analyzer

Một route có thể steer qua firewall appliance; analyzer có thể kết luận next hop reachable nhưng không thấy app-level hostname policy, TLS inspection, dynamic threat feeds hoặc guest IP forwarding/NAT state bên trong NVA. Phải xem matched firewall verdict, NVA guest route và packet capture. Không mở all outbound hoặc tắt inspection chỉ để làm one-off probe pass.

### 24.4. Đọc HTTP/gRPC result ở đúng tầng

| Status | Có nghĩa tối thiểu | Không đảm bảo |
| --- | --- | --- |
| TCP connect pass | Một TCP peer đáp handshake | TLS/HTTP/business |
| TLS verified | Certificate hostname/trust pass cho endpoint đã kiểm | Request route/backend/app healthy |
| HTTP 401/403 | Có HTTP responder và auth/policy outcome | User permission hoặc đúng backend |
| HTTP 404 | Có L7 server/proxy đáp request | Host/path/resource đúng |
| HTTP 429 | Rate limit áp dụng | Hạ tầng route/capacity tổng thể khỏe |
| HTTP 502/503/504 | L7/backend/proxy error hoặc upstream unavailable | Client route sai; cần trace leg 2 |
| gRPC status khác 0 | RPC có lỗi ứng dụng/protocol theo status | Business thành công dù HTTP/2 code có thể 200 |

Một health endpoint 200 không đủ bảo đảm API nghiệp vụ khác hoạt động. Chọn request read-only tương đương để kiểm đúng path mà không gây side effect.

## 25. Ma trận diễn giải khi công cụ “bất đồng”

| Configuration analyzer | Flow log/capture | App result | Hướng giải thích |
| --- | --- | --- | --- |
| Reachable | ACCEPT + TCP handshake | HTTP 200 | Flow cụ thể khỏe; vẫn giới hạn scope/time |
| Reachable | ACCEPT + SYN/RST | Connection refused | Route/policy cho phép, listener/active REJECT |
| Reachable | ACCEPT + SYN không reply | Timeout | Return path, NAT, capacity, peer/coverage; cần capture hai phía |
| Reachable | TCP/TLS pass | HTTP 503 | Backend/proxy/app leg khác |
| Unreachable | App đang hoạt động | HTTP 200 | Source/target/time khác, proxy path, unsupported feature hoặc config changed |
| NSG Allow | Firewall DENY | TCP timeout | NSG và next-hop firewall là hai enforcement points |
| Route next hop hợp lệ | Không có SYN ở destination | Timeout | Hop sau next hop, return route, capture coverage, app không gửi |
| Analyzer v4 reachable | App chọn IPv6 | IPv6 no route | Sai IP family giữa hai tests |
| Analysis pass trước incident | Cloud flow logs reject trong incident | Failure | Route/policy change/time drift |
| Config block modeled | Active probe bypass path | Success | Probe dùng alternative route/endpoint hoặc model coverage khác |
| Flow log thiếu record | PCAP thấy SYN | Timeout | Logging disabled/sampled/delayed/wrong interface hoặc cloud path khác |

**Quy tắc:** Khi kết quả trái nhau, ưu tiên kiểm **tương đương source, destination, 5-tuple, time, address family và path** trước khi kết luận bất kỳ công cụ nào sai.

## 26. Quy trình chẩn đoán tổng hợp 12 bước

1. **Chốt lỗi thực:** thông báo nguyên văn, URL/port/protocol, user impact, UTC, scope account/region/zone, changes gần nhất.
2. **Chốt source:** process, VM/Pod, virtual NIC, private IP, subnet/VPC/VNet, security identity, proxy/mesh và OS route.
3. **Chốt destination:** actual DNS A/AAAA answer, selected remote IP, public/private endpoint, LB/VIP/target, port/protocol.
4. **Chạy phân tích cấu hình phù hợp:** AWS Reachability Analyzer, Azure IP flow verify/Next hop/effective routes hoặc GCP Connectivity Tests. Ghi source/dest/version/time/coverage.
5. **Kiểm effective routes và policy:** đúng NIC/subnet/route domain, next hop, state, SG/NSG/NACL/firewall; xét chiều đi **và đường về**.
6. **Kiểm NAT/proxy mapping:** pre/post-NAT 5-tuple, selected backend, client leg và backend leg; không dùng IP source ban đầu cho mọi vantage.
7. **Đọc flow/policy logs:** đúng logging resource, aggregation/sampling, UTC event time, matched allow/deny với đúng tuple/direction.
8. **Thu packet khi cần:** nguồn → middle hop → đích và return; xác nhận SYN/SYN-ACK/RST, packet loss/retrans và capture gap.
9. **Probe thật từ đúng vantage:** TCP, TLS verify, HTTP/gRPC read-only request; tránh ping thay ứng dụng hoặc test từ jumpbox khác identity.
10. **Đối chiếu timeline:** route/firewall changes, ingestion lag, DNS cache, old connections, NAT session and app retries.
11. **Lập giả thuyết có thể bác bỏ:** nêu một phép đo tiếp theo chứng minh/loại trừ mỗi nguyên nhân; không chọn thay đổi có blast radius lớn theo đoán.
12. **Sửa hẹp và hậu kiểm:** owner/security approval, canary, rollback, request đúng, latency/error rate, negative controls và network segmentation.

### 26.1. Sơ đồ quyết định thực hành

~~~mermaid
flowchart TD
  A["App chọn đúng destination IP?"] -->|Không / chưa rõ| DNS["Kiểm DNS, proxy, IPv4/v6"]
  A -->|Đã có IP| C["Analyzer route/policy đúng source?"]
  C -->|Blocked| R["Xác minh rule/route/attachment và thay đổi có kiểm soát"]
  C -->|Reachable / chưa kết luận| F["Traffic log + source/dest PCAP"]
  F -->|SYN không tới| P["Underlay/next hop/firewall/return/NAT, coverage"]
  F -->|RST/refused| L["Listener/active reject"]
  F -->|TCP established| T["TLS identity/SNI/ALPN"]
  T -->|TLS pass| H["HTTP/gRPC/backend/business"]
~~~

Không nhầm arrow “Reachable” là một xác nhận data plane. Một matched block trong mô hình cần so config hiện tại và **actual flow** trước khi thay đổi.



## 27. Tình huống A — AWS analyzer reachable nhưng TCP bị refused

**Bối cảnh giả định:** Một EC2 VM app `10.42.10.25` kết nối tới backend EC2 `10.42.20.40:8443` qua VPC local route. AWS Reachability Analyzer kiểm path từ ENI nguồn tới destination trên TCP/8443 trả **reachable**. Ứng dụng báo connection refused.

**Dữ liệu đối chứng:**

~~~text
AWS Reachability Analyzer:
  source eni-app-a -> destination eni-backend-b, TCP/8443
  modeled route/policy: reachable

VPC Flow Logs tại ENI backend:
  matching flow metadata: ACCEPT

Client packet capture:
  10.42.10.25:51834 -> 10.42.20.40:8443 SYN
  10.42.20.40:8443 -> 10.42.10.25:51834 RST/ACK

Server inspection:
  Backend process chỉ listen 127.0.0.1:8443, không bind private NIC IP
~~~

**Phân tích:** analyzer nói đúng về **configuration path**, Flow Logs cho thấy traffic được cho phép tại vị trí quan sát, và RST cho thấy một điểm đã **chủ động từ chối** kết nối. Không có mâu thuẫn; lỗi có thể ở listener bind/host firewall REJECT, không phải VPC route.

**Điểm cần kiểm:** `ss -lnt`/server process logs, đúng listener IP/port, source của RST, host firewall, Pod/container port publishing nếu backend chạy container. Nếu packet RST đến từ middlebox thay vì server, cần sửa cách quy lỗi.

**Thay đổi hẹp:** sửa listener bind/address hoặc service configuration theo architecture và host firewall nếu có matched deny; không nới SG/VPC route vô tội vạ. **Nghiệm thu:** client TCP/8443 connect, TLS certificate/SNI hợp lệ, app endpoint đúng và negative controls ngoài quyền vẫn deny.

## 28. Tình huống B — Azure IP flow verify Allow nhưng NVA Deny

**Bối cảnh giả định:** VM nguồn ở subnet app cần gọi dịch vụ private `10.99.20.30:443`. Azure Network Watcher IP flow verify đánh giá egress TCP flow theo NSG và trả Allow. App vẫn timeout.

~~~text
VM source: 10.42.10.25:53000 -> 10.99.20.30:443
IP flow verify:
  NSG result Allow, matched effective rule
Next hop:
  VirtualAppliance 10.42.1.10
NIC effective route:
  10.99.0.0/16 -> 10.42.1.10
Guest capture:
  SYN rời VM
NVA firewall logs:
  matched DENY for 10.42.10.25 -> 10.99.20.30:443
Destination:
  không thấy SYN tương ứng
~~~

**Phân tích:** Azure NSG cho phép ở lớp NSG được kiểm; NVA có firewall độc lập sau route steering. Result `Allow` không bao gồm policy nội bộ của appliance, nên không bác bỏ matched Deny.

**Trước khi sửa:** xác nhận source/destination, protocol/port, UTC, subnet/route association, NVA capture và policy owner. Nếu app thực dùng mTLS proxy hoặc SNAT, flow NVA nhìn có thể khác; phải ghép tuple trước và sau translation.

**Sửa hẹp:** chỉ khi nghiệp vụ được phép, owner cập nhật đúng NVA firewall rule/zone/protocol và bảo đảm return route/connection state. **Nghiệm thu:** TCP/TLS/HTTP từ đúng VM pass; IP flow verify vẫn Allow, NVA logs có Allow cho flow đã duyệt và flows khác giữ deny.

## 29. Tình huống C — GCP configuration reachable, Cloud NAT lỗi dưới tải

**Bối cảnh giả định:** VM không có public external IP ở GCP gọi một public API. GCP Connectivity Tests configuration analysis cho biết route/firewall path hợp lệ. Một lệnh cURL đơn lẻ sáng sớm pass, nhưng giờ cao điểm nhiều short-lived connections timeout.

~~~text
GCP Connectivity Tests:
  Config path from app VM to public destination: reachable
  Live analysis: không chạy trong phép thử này (giả định)

VPC network:
  Default route / egress firewall phù hợp
  VM eligible for Cloud NAT config

Ứng dụng 09:00 UTC:
  Small volume: 99.9% connects pass

Ứng dụng 16:00 UTC:
  High connection churn: new TCP attempts timeout
  Existing connections ít bị ảnh hưởng

Cloud NAT metrics/logs:
  Port allocation / connection errors spike cùng 16:00 window
~~~

**Phân tích:** routing/policy có thể hoàn toàn đúng nhưng NAT **resource/state pressure** khiến không cấp đủ mappings cho new flows dưới tải. Config reachability không kiểm capacity tại thời điểm cao điểm. Tuy nhiên port exhaustion chưa thể kết luận từ một metric chung nếu không khớp source, destination và time.

**Kiểm chứng:** VM external IP status, NAT coverage, port utilization/error metrics, source IP range, destination IP/port distribution, guest ephemeral ports, app retry behavior và backend rate limiting. Nếu live probe pass trong giờ cao điểm, vẫn có thể do probe dùng source/port khác hoặc không đạt concurrency gây lỗi.

**Hướng xử lý:** tối ưu connection reuse/backoff, NAT port allocation/capacity hoặc thiết kế egress theo approval. **Không** mở NAT cho mọi subnet hay tăng bừa public IPs. **Hậu kiểm:** new connect failure rate giảm đúng giờ/tải, p95 ứng dụng tốt hơn, không tạo retry storm và outbound IP policy không đổi ngoài phạm vi.

## 30. Tình huống D — Analyzer direct private backend Unreachable nhưng website qua LB khỏe

**Bối cảnh giả định:** website public có backend VM private `10.42.20.40:8080`, frontend public LB `203.0.113.80:443`. Kỹ thuật viên cấu hình AWS Reachability Analyzer từ public client resource/IP tới private backend trực tiếp và nhận **unreachable** do security policy. Người dùng vẫn truy cập website thành công qua public VIP.

~~~text
Analyzer path:
  public client -> 10.42.20.40:8080
  Result: blocked / no direct authorized path

Actual application:
  public client -> 203.0.113.80:443 (LB frontend)
  LB/proxy -> 10.42.20.40:8080 (backend leg)

Observed:
  HTTPS GET /health on VIP -> 200
  LB selected backend -> healthy
  Private backend rejects unsolicited direct Internet traffic
~~~

**Phân tích:** Direct client→private backend bị chặn là **đúng security design**. Analyzer và website không kiểm cùng topology. Nếu sửa để mở direct route/SG chỉ nhằm biến analyzer reachable, sẽ có rủi ro mở public backend ngoài yêu cầu.

**Cách kiểm:** vẽ client→VIP và VIP→backend thành **hai flows**, chạy analyzer/route analysis tương ứng với source là LB/backend connector khi supported, xem frontend/backend logs và selected target. **Nghiệm thu:** client→VIP TLS/HTTP pass, LB→backend healthy và direct public→private vẫn bị deny.




## 31. Tình huống E — Azure Connection Monitor pass, application VM fail

**Bối cảnh giả định:** team chạy Connection Monitor từ jumpbox ở subnet management tới API `203.0.113.80:443`, probe liên tục pass. Ứng dụng ở VM `10.42.10.25` thuộc subnet app lại timeout, chỉ sau khi chuyển sang secondary NIC.

~~~text
Connection Monitor source:
  jumpbox 10.42.50.20, subnet management
  Probe TCP/443 to 203.0.113.80: pass

Application source:
  app-vm 10.42.10.25 (primary), 10.42.30.25 (secondary)
  Process bind source=10.42.30.25
  OS policy route -> NIC secondary / UDR khác

Effective routes:
  management subnet -> healthy egress
  secondary NIC subnet -> NVA attachment chưa reachable

App result:
  TCP/443 connect timeout
~~~

**Phân tích:** Connection Monitor có thể tạo **active traffic thật**, nhưng từ một **source resource khác**. Kết quả probe không phủ định sự cố VM app: NIC, subnet, source IP, route và firewall khác nhau.

**Phép đối chứng:** lấy source address thực từ `ss`/PCAP/app logs và `ip route get DEST from SOURCE`, Azure NIC effective routes của **secondary NIC**, NSG/UDR/NVA logs; nếu được phép, phát probe từ chính VM app với cùng source NIC/remote IP và thời điểm.

**Sửa hẹp:** điều chỉnh application binding, route policy, NIC/subnet UDR hoặc NVA connection theo source dự kiến, không tắt secondary NIC toàn fleet. **Nghiệm thu:** giao dịch app từ đúng VM/identity pass, probe cả hai subnet được ghi đúng phạm vi, management network vẫn giữ segmentation.

## 32. Tình huống F — Analyzer hiện Reachable sau khi route lỗi đã được sửa

**Bối cảnh giả định:** 09:10 UTC app ở private subnet AWS báo `Network is unreachable`/TCP timeout sau change route. 09:25 operator rollback, 09:30 chạy Reachability Analyzer thấy reachable; cùng lúc, VPC Flow Logs được ingest trễ hiển thị REJECT hoặc không có data cho traffic 09:10. Team cho rằng logs “không đáng tin”.

~~~text
09:05 UTC: Route change -> attachment old/invalid
09:10 UTC: App requests fail, packet capture/metrics alert
09:25 UTC: Route rollback -> valid attachment
09:30 UTC: Reachability Analyzer -> reachable
09:33 UTC: Flow log record event_time=09:10 reaches storage
09:35 UTC: App test TCP/TLS/HTTP -> success
~~~

**Phân tích:** analyser 09:30 mô hình **config mới**, flow logs mô tả traffic từ **config cũ**; ingestion time không phải event time. Một kết quả configuration pass sau change không chứng minh đường đi trước rollback tốt.

**Kiểm chứng:** cloud audit/config history, exact route table association, old/new target IDs, analyzer run timestamps, flow start/end/aggregation and log status, app request IDs/UTC, guest captures. Nếu VM error là `Network is unreachable` trước khi SYN rời client, có thể có **guest-side route**; không tự gán mọi lỗi cho cloud route.

**Sửa/khắc phục quy trình:** làm rõ change window, restore route/attachment đúng, có kiểm soát route propagation/canary trước production rollout và cảnh báo stale/invalid next hops. **Hậu kiểm:** analyzer và app probe cùng thời điểm, TCP/TLS/HTTP pass, traffic logs đúng path và negative controls không regression.

## 33. Tình huống G — Public VIP reachable nhưng LB→backend bị chặn

**Bối cảnh giả định:** Google Cloud external HTTP(S) LB phục vụ API. Connectivity Tests với source Internet và public VIP đánh giá frontend path reachable theo cấu hình; client TCP/TLS cũng thành công. Nhưng GET `/api/items` trả HTTP 503. Backend group có một service riêng trong private subnet, health check không qua được firewall.

~~~text
Client -> VIP:
  DNS A -> public VIP
  TCP/443 connected
  TLS SNI/cert valid
  HTTP 503

LB/proxy/access log:
  request-id=example-651
  upstream/backend service unhealthy / connect failed

Backend source/target telemetry:
  selected target private address 10.42.20.40:8080
  health check flow denied by applicable firewall policy
  backend app listener exists, but health probe does not reach it

Configuration analyzer for client->VIP:
  reachable
~~~

**Phân tích:** client→LB path và LB→backend/health probe path là **những flows khác nhau**, đôi khi còn có source ranges/protocol/ports riêng cho health checks. Frontend reachable không bao phủ backend policy. Tuy nhiên HTTP 503 cũng có thể do app service fail hoặc no healthy targets vì health endpoint sai; cần matched evidence.

**Kiểm chứng:** LB backend health reason, logs/request ID, firewall policy effective rule cho actual health checker/proxy source, backend VM capture/listener, backend service path và time. Không mở inbound toàn VPC, chỉ xem source/destination ranges/service tags mà provider yêu cầu cho LB/health checker theo tài liệu chính thức của deployment.

**Thay đổi:** sửa đúng rule, health check URL/port, backend binding hoặc route theo bằng chứng, rollout canary. **Hậu kiểm:** backend healthy, GET đúng business route HTTP 200 và response body hợp lệ, các nguồn không được phép tiếp tục bị deny.

## 34. Tình huống H — Analyzer dùng IPv4 public, ứng dụng đi IPv6 hoặc private endpoint

**Bối cảnh giả định:** app gọi `api.example.com`, nhà cung cấp cloud analyzer được tạo với destination IPv4 public `203.0.113.80:443` và cho kết quả reachable. Trong lúc đó, VM app ở dual-stack VNet nhận AAAA `2001:db8:100::80` từ resolver hoặc A private IP `10.42.20.50` trong private DNS zone. Ứng dụng fail chỉ ở một subset requests.

~~~text
Analyzer input:
  src=app-vm primary NIC
  dst=203.0.113.80:443, TCP/IPv4
  result=reachable

App log and socket:
  selected dst=2001:db8:100::80:443 (IPv6)
  hoặc dst=10.42.20.50:443 (private endpoint)
  error=connect timeout hoặc TLS alert

Guest routes:
  IPv4 default path healthy
  IPv6 ::/0 absent (scenario 1)
  hoặc private endpoint approval/security policy deny (scenario 2)
~~~

**Phân tích:** analyzer kiểm một **destination IP family/path khác** với kết nối đang lỗi. Reachable trên IPv4 public không bác bỏ IPv6 route missing hoặc private endpoint authorization. Ngược lại, private endpoint route pass nhưng TLS mismatch có thể do app dùng hostname/SNI không đúng.

**Đối chứng:** ghi A/AAAA/CNAME, resolver thực của VM và proxy, selected remote IP của app, route lookup IPv4/IPv6 và private DNS zone link; tạo analysis/probe riêng cho mỗi IP family/endpoint khi tool hỗ trợ. Với HTTPS giữ hostname/SNI khi ép một IP bằng `curl --resolve` hoặc công cụ tương đương; không dùng `-k` để che certificate mismatch.

**Thay đổi hẹp:** sửa đúng IPv6 route/security hoặc private endpoint DNS/approval/network rule, không xóa toàn AAAA/public DNS hoặc mở Internet vào managed database theo suy đoán. **Hậu kiểm:** mỗi family/private-public path được thiết kế đều có TCP/TLS/HTTP result phù hợp và security restrictions giữ nguyên.




## 35. Bài tập tự kiểm tra và đáp án

### Bài 1 — “Reachable” chứng minh điều gì?

AWS VPC Reachability Analyzer cho `Reachable` tới backend TCP/443. Kỹ thuật viên viết “backend đã trả HTTP 200”. Nhận định có đúng không?

**Đáp án:** Không. Analyzer dựa trên cấu hình AWS được hỗ trợ, không gửi HTTP request thật. Cần TCP probe/PCAP/TLS verify/HTTP response từ đúng source mới xác nhận nghiệp vụ.

### Bài 2 — Có ACCEPT, vì sao ứng dụng vẫn timeout?

VPC Flow Logs ghi `ACCEPT` cho flow TCP/443, ứng dụng báo timeout. Nêu ba khả năng.

**Đáp án:** Return path/SYN-ACK bị chặn; NAT/conntrack state/capacity fail; remote server không phản hồi/overload hoặc capture/log thiếu phần còn lại. ACCEPT tại logging point không chứng minh end-to-end TCP/TLS/HTTP.

### Bài 3 — Flow log có phải PCAP không?

Một record cloud flow log chứa source, destination, protocol, ports và bytes. Nó có chứng minh client đã nhận SYN-ACK trong packet cụ thể không?

**Đáp án:** Không. Flow log thường là metadata aggregated/sampled tùy provider, không cho từng TCP flag/sequence và thường không giữ payload. Cần packet capture hoặc TCP-level telemetry ở đúng nguồn/đích.

### Bài 4 — Azure IP flow verify Allow có nghĩa gì?

Azure Network Watcher IP flow verify trả Allow cho VM egress TCP/443. Có loại trừ Azure Firewall/NVA deny hoặc app listener bị lỗi không?

**Đáp án:** Không. Kết quả chủ yếu đánh giá NSG effective rule theo input; NVA/host firewall, route, return path và ứng dụng là các tầng khác.

### Bài 5 — Azure Next hop là phép HTTP test?

Next hop trả `VirtualAppliance 10.42.1.10` tới đích. Có nghĩa appliance đã forward một TCP SYN thật không?

**Đáp án:** Không. Đó là route analysis; phải kiểm NVA forwarding, firewall/session logs và captures để xác nhận packet thật đi qua.

### Bài 6 — Connection Troubleshoot có thể phát packet không?

Tất cả công cụ Azure Network Watcher đều chỉ chạy phân tích cấu hình tĩnh?

**Đáp án:** Không. Connection troubleshoot và Connection Monitor có thể thực hiện/giám sát các active connectivity probes theo endpoints và tính năng. Nhưng probe pass chỉ cho flow/vantage/protocol/time được đo, chưa tự xác nhận request ứng dụng.

### Bài 7 — GCP Connectivity Tests có live analysis không?

Có thể nói Google Cloud Connectivity Tests không bao giờ dùng data-plane probes?

**Đáp án:** Không. Công cụ có configuration analysis và **live data-plane analysis** trong một số trường hợp được hỗ trợ. Kiểm result xem live analysis thực sự được thực hiện chưa, source/target/protocol nào, rồi mới dùng làm bằng chứng traffic.

### Bài 8 — GCP NAT và route target

Trong Google Cloud, VM có default route tới default internet gateway và Cloud NAT. Tìm route `0.0.0.0/0 -> Cloud NAT resource ID` kiểu AWS mới chứng minh NAT dùng được?

**Đáp án:** Không. GCP Cloud NAT không phải AWS-style NAT gateway route target; kiểm NAT coverage/config, external IP eligibility, flow/error metrics, egress firewall và route thực.

### Bài 9 — AWS RA Unreachable nhưng app pass

Analyzer cấu hình public client→private backend trực tiếp báo blocked. Website vẫn hoạt động qua public LB. Có mâu thuẫn không?

**Đáp án:** Không. Client→private backend bị deny theo thiết kế; ứng dụng đi client→LB→backend. Phân tích hai TCP legs thay vì mở public backend.

### Bài 10 — SNAT làm đổi source

VM private `10.42.10.25:51834` gọi public API. Remote log thấy `198.51.100.50:42019`. Vì sao?

**Đáp án:** Outbound SNAT dịch IP/port nguồn; remote nhìn thấy NAT egress tuple. Ghép NAT translation/logs, không kỳ vọng private IP luôn xuất hiện ở remote logs.

### Bài 11 — Proxy tạo bao nhiêu kết nối?

Một HTTP reverse proxy terminate client TLS và mở TCP/8080 tới backend. Có thể gọi client→backend là một TCP 5-tuple xuyên proxy không?

**Đáp án:** Không. Ít nhất có client→proxy và proxy→backend là hai connections riêng, port/IP/protocol có thể khác. Ghép bằng request ID/trace/selected upstream.

### Bài 12 — Chọn nhầm source NIC

Analyzer từ VM primary NIC `10.42.10.25` pass, app bind secondary `10.42.30.25` fail. Nên kiểm gì?

**Đáp án:** Actual app source IP, OS policy routing, NIC/subnet effective routes và SG/NSG/firewall của secondary. Không coi hai test là cùng source/vantage.

### Bài 13 — IPv4 analyzer vs IPv6 app

Analyzer tới A record IPv4 reachable; app chọn AAAA và nhận `Network is unreachable`. Có thể gọi CNI/NAT IPv4 hỏng không?

**Đáp án:** Chưa. Đây là hai address families/routes; kiểm source v6, `::/0`, security IPv6, DNS selection và IPv6 listener. IPv4 path success không chứng minh IPv6.

### Bài 14 — Private endpoint đổi DNS destination

Cùng `db.example.com`, VM trong VNet nhận private IP còn laptop ngoài VPN nhận public IP. Analyzer trên public IP có kiểm đúng path app trong VNet không?

**Đáp án:** Không, trừ khi app thực cũng dùng public IP. Cần resolve từ app source, kiểm private zone association, endpoint approval và route/firewall private path.

### Bài 15 — Return traffic sai đường

Client SYN tới server, server gửi SYN-ACK nhưng client không thấy. Forward route analyzer pass. Điều tra gì đầu tiên?

**Đáp án:** Return route, NAT/firewall state, asymmetric routing, NACL return ports và packet capture/flow logs hai phía. Forward path pass chưa xác minh reverse.

### Bài 16 — Stateless NACL và ephemeral ports

Client TCP source port 51834 tới server TCP/443. Response có destination TCP port bao nhiêu?

**Đáp án:** 51834. Stateless NACL/ACL trên return path cần allow flow tương ứng; chỉ rule inbound destination 443 ở phía server không đủ mô tả toàn return path.

### Bài 17 — SYN rồi RST/ACK

Source PCAP thấy SYN sau đó RST/ACK từ peer. Có đúng khi gọi đó là silent drop tại route table không?

**Đáp án:** Không. Có active refusal/reset từ server hoặc middlebox. Kiểm listener bind/port, source của RST và firewall REJECT; route có thể đã chuyển packet đủ để có response.

### Bài 18 — SYN retransmissions

Source capture thấy SYN retransmit, không có SYN-ACK. Có thể chắc packet không tới server?

**Đáp án:** Không. SYN có thể đến server nhưng SYN-ACK mất trên đường về. Cần destination PCAP và reverse flow evidence.

### Bài 19 — Không có bản ghi Flow Logs

App PCAP thấy SYN nhưng flow log không có record cùng thời điểm. Có chứng minh packet không ra VPC/VNet không?

**Đáp án:** Không. Kiểm logging coverage, ENI/subnet/VPC scope, sampling/aggregation, publish delay, log status, translated tuple và query time.

### Bài 20 — Snapshot trước và sau incident

Route sửa lúc 09:25, analyzer reachable lúc 09:30, app fail 09:10. Có thể dùng analyzer để bác bỏ lỗi routing 09:10 không?

**Đáp án:** Không. Khác config snapshot và event time. Đọc audit/config history, flow logs theo event timestamp, guest captures trước/sau và route targets.

### Bài 21 — GCP Firewall Logging Deny vs configuration test

GCP Connectivity Tests config result Reachable, firewall log có DENY. Có thể quy chắc test sai không?

**Đáp án:** Chưa. Phải ghép exact 5-tuple, source identity, route/time, hierarchical policy, allowed/blocked flows và tool coverage. Log có thể thuộc flow khác hoặc config thay đổi; cũng có thể live runtime rule không được mô hình đúng.

### Bài 22 — HTTP 503 sau frontend reachable

Client TCP/TLS tới public VIP pass, HTTP 503 vì no healthy backend. Bước tiếp theo?

**Đáp án:** Tách LB/proxy→backend flow, xem selected target/healthcheck, backend listener, subnet route/SG/NSG/firewall và app logs. Không sửa public Internet Gateway chỉ vì 503.

### Bài 23 — TLS hostname mismatch

Route analyzer reachable, TCP handshake pass, TLS báo hostname không khớp certificate. Tại sao không mở firewall?

**Đáp án:** Lỗi ở TLS identity/SNI/cert hoặc chọn sai endpoint, không có bằng chứng firewall chặn TCP. Kiểm Host/SNI, SAN/trust, DNS selected IP và TLS listener. Không bypass `--insecure` để làm test xanh.

### Bài 24 — ICMP ping fail, HTTPS pass

Ping tới host fail, nhưng cURL HTTPS GET trả 200 với TLS verify. Analyzer TCP/443 Reachable. Điều này mâu thuẫn không?

**Đáp án:** Không. ICMP policy khác TCP/443; ping fail có thể hợp lệ. Phép kiểm ứng dụng TCP/TLS/HTTP đã pass cho request đó, không cần mở ICMP để đạt HTTPS.

### Bài 25 — UDP/443 vs TCP/443

Analyzer cấu hình TCP/443 reachable nhưng browser HTTP/3/QUIC qua UDP/443 fail. Kết luận sao?

**Đáp án:** Chưa kiểm đúng protocol. Cần UDP policy, QUIC-capable probe, packet/flow logs UDP và fallback behavior, không dùng TCP connect pass để chứng minh QUIC.

### Bài 26 — Azure NSG Allow, NVA matched Deny

Kết quả nào sai trong tình huống này?

**Đáp án:** Có thể **không cái nào sai**: NSG cho phép ở một điểm, NVA ở next hop từ chối theo rule độc lập. Điều tra matched flow/time và sửa đúng rule nếu traffic được phép.

### Bài 27 — Connection Monitor từ jumpbox

Monitor từ jumpbox pass, app chạy từ private subnet timeout. Có thể nói toàn vùng region không có network issue không?

**Đáp án:** Không. Đó là hai source routes/SG/NAT/proxy có thể khác. Cần test từ actual app vantage hoặc giải thích điểm không tương đương.

### Bài 28 — ECMP và source port

Hai connections cùng destIP:443, source port khác; một pass, một fail. Có thể có nguyên nhân gì ngoài app?

**Đáp án:** ECMP/hash/LB state chọn nhánh khác, NAT port mapping, per-flow firewall/conntrack, rate limiting hoặc intermittent backend. Cần flow-path telemetry/controlled sampling; một analyzer snapshot không chỉ ra tất cả real-time paths.

### Bài 29 — PCAP chỉ trên interface sai

Ứng dụng chạy trong Pod egress qua node overlay, bạn capture guest VM `eth0` nhưng không thấy PodIP TCP/8080. Có thể kết luận không có packet không?

**Đáp án:** Không. Có thể outer tunnel/NodeIP, eBPF redirection, SNAT, offload hoặc app nằm namespace khác. Phải xác minh CNI mode và vantage đúng.

### Bài 30 — Khi nào kết luận incident đã được khắc phục?

Một route table đã sửa, analyzer Reachable và Flow Logs ACCEPT. Có đủ đóng incident HTTP API không?

**Đáp án:** Chưa. Cần thử lại **từ source workload**, đúng DNS-selected IP/port/protocol, TCP/TLS/HTTP/gRPC business request, p95/error rate và return path. Kiểm các clients/regions trong phạm vi bị ảnh hưởng, negative controls/security policies và theo dõi đúng thời gian/tải gây sự cố.



## 36. Mẫu biên bản đối chiếu analyzer với lưu lượng thực

Sử dụng mẫu này khi kết quả **cấu hình mạng** và **application symptom** chưa khớp. Ghi một record cho mỗi flow/leg; nếu traffic qua NAT, NVA, proxy hoặc LB, phải nối các legs bằng evidence phù hợp thay vì ép mọi hop dùng cùng 5-tuple.

~~~text
INCIDENT:
Ticket, owner, mức nghiêm trọng, UTC bắt đầu và cửa sổ tái hiện:
Symptom nguyên văn: DNS / TCP refused / timeout / TLS / HTTP / gRPC:
Application request/host/path/method và business impact:
Tỷ lệ lỗi, p50/p95/p99 latency và client groups:
Thay đổi gần đây: DNS, route, firewall, NAT, LB, proxy, app deploy:
Cloud account/project/subscription, region/zone, VPC/VNet:
Workload chạy VM, container, Pod hay từ browser phía ngoài?

FLOW IDENTITY — ORIGINAL:
App source process/VM/Pod ID và namespace:
Virtual NIC, private IP, secondary IP/IPv6, subnet ID:
Application source IP/source port, direction, protocol:
App URL/hostname, resolver và A/AAAA/CNAME:
Selected destination IP, destination TCP/UDP port:
Proxy/sidecar/mesh có trong path không? Ai thực hiện DNS?
Start/end UTC và request/trace ID:
Expected outcome / observed exit code/error:

CONFIGURATION ANALYSIS:
Provider và tool/module:
AWS Reachability Analyzer / Azure IP flow verify/Next hop/
Connection troubleshoot / GCP Connectivity Tests hoặc tên khác:
Analysis ID/version/time/source/dest/protocol/port:
Static configuration analysis hay live data-plane probe?
Nếu live: actual probe source, duration, protocol, timestamp:
Reachable/blocked/unknown/unsupported và lý do cụ thể:
Các intermediate components mô hình hóa và coverage gaps:
Effective route table, longest prefix, next hop, state:
SG/NSG/NACL/firewall rules và source/dest identity:
Đã so config snapshot với thời gian outage chưa?
Return path được analyzer mô hình đầy đủ hay không?

ACTUAL DATA PLANE:
Client guest tcpdump/PCAP interface/filter/time:
SYN sent? SYN-ACK/RST received? Retransmissions?
Destination guest PCAP cùng tuple/time:
Next hop/NVA/firewall traffic log, matched verdict:
Cloud Flow Logs resource/aggregation/sampling/log status:
Forward tuple và translated NAT tuple:
Return tuple/NAT session/conntrack validity:
Mỗi leg qua LB/HTTP proxy/mesh có TCP tuple nào?
TCP/UDP/QUIC protocol and address family:
Cloud log ingestion time vs event time:
Packet capture gaps, offload/NIC/interface limitations:

APPLICATION EVIDENCE:
DNS lookup/actual selected remote IP:
TCP connect result/time:
TLS SNI, certificate/trust, ALPN:
HTTP status/path/body hoặc gRPC status/trailers:
LB selected backend and healthcheck path:
Application log/error trace and request ID:
Read-only business probe from same source as user:
L7 policy/auth/WAF/rate limiting nếu có:

CONTRADICTION RESOLUTION:
Tool A nói gì trong phạm vi nào:
Tool B nói gì ở interface/flow/time nào:
Ứng dụng đã thực hiện flow nào:
Source, destination, protocol, address family có cùng không?
Data của hai nguồn có cùng event time/config version không?
Có NAT/Proxy/Load Balancer làm đổi tuple và route không?
Có supported path gaps, missing capture, sampled logs không?
Giả thuyết 1, evidence ủng hộ/chống:
Giả thuyết 2, evidence ủng hộ/chống:
Điểm thất bại đầu tiên đã quan sát được:
Dữ liệu cần thêm và giới hạn còn tồn tại:

CHANGE & APPROVAL:
Root cause được chứng minh hay chỉ nghi vấn:
Thay đổi hẹp đề xuất: route/SG/NSG/NACL/NVA/NAT/LB/TLS/app:
Source/destination/port/protocol/zone của rule hoặc route:
Owner, approval, security review, cost/impact:
Canary, giới hạn lưu lượng và stop criteria:
Rollback, config backup, recovery target:
Không mở network access ngoài phạm vi:

POST-CHANGE VERIFICATION:
Analyzer config path cùng source/target hiện tại:
Live probe hoặc app request cùng flow/vantage/time:
Cloud flow/firewall/NAT/LB logs khớp:
TCP SYN/SYN-ACK/ACK và TLS/HTTP/gRPC business pass:
Positive controls ở source/subnet/region bị lỗi trước đó:
Negative controls và isolation vẫn đúng:
IPv4/IPv6, backend replicas và high-load tests nếu liên quan:
Error rate/latency và time window theo dõi:
UTC resolved, người xác nhận, vấn đề còn mở:
~~~

### 36.1. Mẫu kết luận sai vì đánh đồng các tầng

“Analyzer báo Reachable và Flow Logs ACCEPT nên hạ tầng mạng chắc chắn bình thường. HTTP 503 nhất định do client.”

**Vì sao chưa đủ:** Reachable mô tả cấu hình trong phạm vi tool, ACCEPT mô tả policy tại logging vantage, còn HTTP 503 có thể được LB trả khi chặng **LB→backend** thất bại vì route, firewall, port hoặc health check. Chưa có bằng chứng cho chặng backend.

### 36.2. Mẫu kết luận có căn cứ và có giới hạn

“09:00–09:12 UTC, app VM ở subnet `10.42.10.0/24` gọi `api.example.com`, DNS chọn `203.0.113.80:443`. AWS Reachability Analyzer lúc 09:05 cho path từ đúng source ENI tới public endpoint reachable theo cấu hình AWS. Guest PCAP cho thấy TCP SYN/SYN-ACK/ACK và TLS certificate verify thành công. LB access logs với cùng request ID ghi HTTP 503 vì không có healthy upstream; backend logs cho thấy TCP/8080 health check bị từ chối ở mạng riêng. Kết quả analyzer và frontend flow logs không mâu thuẫn: **client→LB hoạt động**, sự cố nằm ở **LB→backend**. Cần matched backend firewall/healthcheck evidence để quy chính xác rule; chỉ sửa backend policy/health path đã được phê duyệt. Hậu kiểm phải gồm đúng URL/Host, backend health, HTTP business 200 và negative controls.”

Đây là **minh họa giả định**. Trong incident thật, không phát biểu “đã xác nhận rule X” nếu chưa thu matched rule verdict; ghi “nghi vấn” và phép kiểm bổ sung.

### 36.3. Khi quan sát bị thiếu

Không có quyền packet capture, thiếu VPC Flow Logs hoặc analyzer không hỗ trợ hybrid next hop không khiến một kết luận suy đoán trở thành sự thật. Ghi chính xác **evidence gap**: “Đã xác minh route theo control plane; không có dữ liệu packet-level tại NVA hoặc backend; chưa quy được điểm drop.” Sau đó chọn một hoạt động chẩn đoán **an toàn, hẹp, được phê duyệt** thay vì đổi rule diện rộng.

## 37. Checklist nghiệm thu

- [ ] Chủ đề đúng: **đối chiếu công cụ phân tích đường đi của nhà cung cấp với lưu lượng thực**.
- [ ] Đã tách control-plane configuration, data-plane flow/capture và TLS/HTTP/business outcome.
- [ ] Hiểu AWS VPC Reachability Analyzer kiểm cấu hình, **không gửi application traffic**.
- [ ] Hiểu Azure IP flow verify kiểm NSG rules, không đảm bảo route/NVA/TCP listener.
- [ ] Hiểu Azure Next hop/effective routes là route analysis, không phải HTTP request.
- [ ] Phân biệt Azure Connection troubleshoot/Connection Monitor có thể **active probe** theo source được hỗ trợ.
- [ ] Biết GCP Connectivity Tests có configuration analysis và **live data-plane analysis khi supported**; kiểm result thực.
- [ ] Biết VPC/VNet Flow Logs là flow metadata/aggregation/sampling, không phải PCAP.
- [ ] Biết Packet Mirroring/guest PCAP là lưu lượng được thu **tại một vantage**, không toàn cloud fabric.
- [ ] Đã kiểm đúng cloud account/project/subscription, resource ID, region/zone, VPC/VNet.
- [ ] Có actual source VM/Pod/process, virtual NIC, private IP, source port, proxy/mesh identity.
- [ ] Có destination IP thật ứng dụng gọi, không chỉ hostname hoặc DNS ở laptop admin.
- [ ] Có phân biệt A/AAAA, IPv4/IPv6 routes, public/private endpoint và split-horizon DNS.
- [ ] Đã ghi actual protocol/port: TCP, UDP/DNS, QUIC, gRPC; không lấy ping thay TCP.
- [ ] Analyzer và app có cùng source, destination, port, protocol, time và IP family hoặc đã ghi khác biệt.
- [ ] Đã xác minh subnet/effective route/next hop/route state đúng resource, không chỉ một route table theo tên.
- [ ] Có kiểm SG/NSG/NACL, cloud firewall/NVA và host firewall **riêng**.
- [ ] Không coi route reachable/SG Allow/Flow Log ACCEPT là HTTP 200.
- [ ] Có phân biệt TCP SYN retransmission, RST active refusal và established.
- [ ] Khi TCP timeout, đã xét SYN đi và SYN-ACK về, không quy lỗi chỉ dựa client capture.
- [ ] Đã xem return route, NAT state, stateless ACL ephemeral ports và firewall symmetry.
- [ ] Với SNAT, đã ghép pre-NAT/post-NAT source/destination/ports và logging vantage.
- [ ] Với reverse proxy/LB, đã phân tách client→VIP và proxy→backend thành các legs riêng.
- [ ] Đã đọc selected LB/backend/healthcheck và app request ID khi có HTTP 502/503/504.
- [ ] Không dùng direct client→private backend test để phủ định website hợp lệ qua LB.
- [ ] Đã kiểm flow log enabled scope, schema, sampling, aggregation, ingestion delay và log status.
- [ ] Thiếu log record không tự được diễn giải là không có packet.
- [ ] Analyzer snapshot được so với event time, route/policy changes và connection/DNS caches.
- [ ] Với GCP Cloud NAT/Azure NAT/AWS NAT, đã đọc đúng provider semantics thay vì áp route model chéo.
- [ ] Đã nhận diện NVA/third-party/on-prem paths không thuộc analyzer coverage và evidence cần bổ sung.
- [ ] Kiểm packet captures ở đúng interface/namespace, biết tunnel/offload/flow filtering và capture gaps.
- [ ] Đã bảo vệ PCAP, flow logs, NAT mappings, hostname, token/credentials và nội bộ IP theo policy.
- [ ] Không bật Traffic Mirroring toàn VPC, tăng logging/capture không giới hạn khi chưa có approval.
- [ ] Không restart gateway/NAT/NVA, flush conntrack, tắt firewall hoặc mở any/any để đoán lỗi.
- [ ] Probe là read-only, có timeout/rate cap, đúng endpoint được cấp phép, không tạo side effects production.
- [ ] Mọi thay đổi có owner, security approval, canary, stop criteria, rollback và báo cáo blast radius.
- [ ] Hậu kiểm trên source thực, cùng URL/IP/port/protocol/time và đúng TLS/HTTP/gRPC business result.
- [ ] Đã kiểm latency, error rate, NAT/conntrack capacity vào đúng giờ/tải từng gây sự cố.
- [ ] Positive controls pass và negative controls ngoài quyền vẫn bị deny.
- [ ] Biên bản phân biệt rõ **bằng chứng quan sát**, **kết luận có điều kiện**, **phần chưa xác minh**.

**Nguyên tắc cốt lõi:** **Đừng coi kết quả phân tích cấu hình là gói tin đã đi, cũng đừng coi một flow log ACCEPT là ứng dụng đã thành công.** Muốn đối chiếu đúng, xác định cùng **source NIC/identity → destination IP/port/protocol → thời điểm → route/policy state**; sau đó dùng flow logs/PCAP/NAT/LB telemetry kiểm packet đi và về, rồi chứng minh TCP, TLS, HTTP/gRPC và nghiệp vụ thật. Khi hai công cụ cho kết quả khác nhau, hãy tìm **khác endpoint, vantage, time, IP family, NAT/proxy translation hoặc coverage** trước khi sửa route, firewall hay gateway theo phỏng đoán.

