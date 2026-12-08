# Phân biệt dữ liệu flow log với bản bắt gói và giới hạn quan sát

## Mục tiêu học tập

Trong chương **Mạng đám mây** của mô-đun **NETWORK_TROUBLESHOOTING**, kỹ sư thường nhận một yêu cầu như: “Ứng dụng kết nối tới database bị timeout; cloud flow log ghi ACCEPT, vậy tại sao TCP vẫn không chạy?” hoặc “Không có dòng flow log nào cho IP máy nguồn, có nghĩa packet chưa rời máy?”. Cùng lúc, một bản bắt gói ở máy khách có thể thấy TCP SYN được gửi đi nhưng không thấy SYN-ACK. Nếu diễn giải các nguồn bằng chứng như nhau, người điều tra dễ quy nhầm sự cố cho firewall, routing, DNS, TCP, TLS hoặc HTTP.

Bài này hướng dẫn **phân biệt dữ liệu flow log với bản bắt gói (packet capture/PCAP) và giới hạn quan sát của từng loại**, sau đó ghép chúng với cloud route tables, firewall rules, load balancer, NAT, endpoint health và application logs để khoanh vùng. Mục tiêu là đo đạc có kiểm soát, **không thay đổi cấu hình cloud theo phỏng đoán**.

Sau bài học, bạn có thể:

1. Giải thích **flow log là bản ghi/nhóm quan sát lưu lượng theo flow tại điểm thu được nhà cung cấp định nghĩa**, khác với bản ghi từng packet trong PCAP.
2. Đọc đúng 5-tuple, interface/vNIC, protocol, packet/byte counts, action/verdict, aggregation interval, timestamps và delivery/log status.
3. Phân biệt **ACCEPT/ALLOW là đánh giá tại một điểm** với **TCP handshake hoàn tất, gói được giao tới server hoặc HTTP thành công**.
4. Giải thích vì sao không có dòng flow log **không chứng minh không có packet**, do phạm vi bật log, sampling, aggregation, filter, drops và độ trễ xuất log.
5. Diễn giải một bản bắt gói qua TCP SYN/SYN-ACK/ACK, RST, FIN, retransmission, ICMP, TLS ClientHello và HTTP metadata khi nhìn thấy được.
6. Nhận ra giới hạn của PCAP: **interface/namespace/tap point sai, packet loss ở collector, offload, capture filter, snaplen, NAT, tunneling và encryption**.
7. Vẽ datapath qua source VM/vNIC, cloud router, SG/NSG/firewall, subnet ACL, NAT, L4/L7 load balancer, proxy và backend; gắn **điểm quan sát trước/sau translation**.
8. Phân biệt những khác biệt mang tính dịch vụ giữa AWS VPC Flow Logs, Azure virtual-network/NSG flow-log generations và Google Cloud VPC Flow Logs; không đồng nhất schema, sampling và verdict.
9. Thiết kế một phép điều tra theo **thời gian UTC + IP:port thực + interface + hướng + NAT mapping**, dùng truy vấn log giới hạn và capture ngắn được phép.
10. Viết báo cáo có **observed/configured/hypothesis**, nói rõ điều flow log/PCAP chứng minh và điều vẫn chưa biết.

> **Nguyên tắc:** Flow log và PCAP là **hai loại bằng chứng bổ sung**, không phải hai cách lưu cùng một sự thật ở cùng độ phân giải. Một dòng `ACCEPT` không phải ACK TCP; “không thấy trong PCAP” cũng không đồng nghĩa packet đã bị drop trên mạng.

## 1. Một đường mạng có nhiều điểm quan sát

Giả sử một ứng dụng ở máy ảo **client-vm** gọi `https://api.example.test:443`, đi qua NAT hoặc load balancer để tới **backend-vm**. Đường gói **minh họa**, không phải topology bắt buộc của mọi cloud:

~~~text
                       CLOUD CONTROL PLANE
       Route tables / SG-NSG / subnet ACL / firewall policy
        LB target state / NAT mapping / logging configuration
                              |
                              v
                         DATA PLANE
+---------------+    +----------------------+    +-------------------+
| Client VM     |    | Cloud network        |    | Backend VM        |
| app -> TCP    |    | route / ACL / SG     |    | NIC -> TCP -> app |
| 10.0.1.10     |    | NAT / LB / firewall  |    | 10.0.2.20:443     |
+-------+-------+    +----------+-----------+    +---------+---------+
        |                       |                          ^
        | A: host packet tap    | B: flow logs (vNIC/flow)  |
        +---------------------->| C: virtual tap / mirror  |
                                +--------------------------+
                                           D: backend host capture
~~~

Ở đây có tối thiểu bốn câu hỏi khác nhau:

- **A — Client host capture:** hệ điều hành máy nguồn đã tạo packet nào trên interface được đo?
- **B — Cloud flow logs:** logging service đã tổng hợp/ghi một flow có địa chỉ, cổng, giao thức và hành động nào ở **phạm vi được bật log**?
- **C — Network mirror/tap:** các packets nào đã được copy tại nguồn mirror được hỗ trợ, qua đường delivery riêng?
- **D — Backend capture:** packets nào thực sự xuất hiện tại interface/namespace được quan sát trên backend?

Nếu A có SYN nhưng D không có SYN, chặng lỗi có thể nằm ở route, ACL, firewall, NAT, LB target hoặc đường mạng giữa hai nơi — **nhưng phải loại trừ capture sai điểm và mất gói ở collector** trước.

### 1.1. Control-plane rules không tự là packet evidence

Route table và security policies cho biết **cấu hình**, không chứng minh rule nào đã match một packet cụ thể. Flow log là **telemetry từ dataplane/logging service** với semantics của nhà cung cấp, còn PCAP ghi **mẫu packets** tại một điểm mạng được phép. Application log là bằng chứng một request đã lên tới tầng ứng dụng, nhưng có thể không cung cấp đầy đủ đường L3/L4.

### 1.2. Cùng IP đích, khác datapath

- Client có thể kết nối **IP của load balancer**, không trực tiếp tới IP backend.
- HTTPS qua **L7 proxy** có thể tạo **hai kết nối TCP độc lập**, một client→proxy và một proxy→backend.
- NAT có thể sửa **source IP/source port hoặc destination IP/destination port**.
- Traffic giữa hai instances có thể đi **cùng subnet, liên subnet, qua peering, transit gateway, private endpoint hoặc NAT**.
- Một ứng dụng dual-stack có thể chọn IPv6 thay vì IPv4, khiến query chỉ lọc IPv4 không thấy flow thực.

Đừng dùng một 5-tuple giả định xuyên qua toàn bộ sơ đồ khi thực tế có NAT, proxy hoặc load balancer.

## 2. Flow log thực sự ghi những gì?

**Flow log** trong cloud thường là telemetry dựa trên lưu lượng IP được quan sát ở một tài nguyên/phạm vi (ví dụ VPC/VNet, subnet, NIC/vNIC hoặc một service cụ thể). Thay vì lưu mọi packet, nhà cung cấp có thể **tổng hợp nhiều packets cùng key trong một khoảng thời gian** rồi ghi thành record với byte/packet counters, source/destination, protocol, direction, action và metadata.

### 2.1. Những trường quan trọng

| Trường logic | Ý nghĩa | Cảnh báo khi diễn giải |
| --- | --- | --- |
| Source/destination IP | IP được thấy tại **điểm log** | Có thể trước/sau NAT hoặc LB |
| Source/destination port | Cổng L4 liên quan flow | Ephemeral source port thay theo connection |
| Protocol | TCP=6, UDP=17, ICMP... khi provider dùng số IP protocol | Không đồng nghĩa biết HTTP/2 hay TLS |
| Network interface ID | VNIC/ENI/NIC mà record gắn vào | Không tự đại diện cả path |
| Direction | Ingress/egress nếu schema cung cấp | Định nghĩa theo interface/tài nguyên |
| Packet/byte count | Lượng được record trong cửa sổ | Có thể sampled, aggregated hoặc bao gồm chỉ một phía |
| Start/end time | Khoảng/first-last theo hệ log | **Không phải thời điểm gửi từng packet** |
| Action/verdict | ACCEPT, REJECT, ALLOW, DENY tùy provider | Phạm vi policy và thời điểm áp khác nhau |
| Logging status | OK, NODATA, SKIPDATA hoặc status tương đương nếu có | Cần xem khả năng bỏ records |
| Connection state/flags | Có thể có ở provider/schema | Không thay TCP state-machine trace |
| Metadata | VPC/subnet/VM/region, labels | Có thể làm chậm ingest, không phải packet payload |

Một sản phẩm cloud có thể gọi đây là “VPC Flow Logs”, một sản phẩm khác là “virtual network flow logs”, “NSG flow logs” hoặc dùng log schema khác. **Không áp trực tiếp ý nghĩa của một trường trên AWS cho Azure/GCP** khi không xác minh phiên bản logging và cấu hình.

### 2.2. Một record đại diện nhiều packets

~~~text
Flow record minh họa:
  interface = nic-client
  source    = 10.0.1.10:51520
  dest      = 10.0.2.20:443
  protocol  = TCP
  packets   = 8
  bytes     = 630
  start/end = một cửa sổ 60 giây
  verdict   = ACCEPT
~~~

Record này **không nói rõ** packet số 1 là SYN hay retransmission, packet số 8 là FIN hay RST, packets đến theo thứ tự nào, hay TLS handshake thành công. Nó cũng không mặc định nói **cả 8 packets đã tới backend**: cần biết interface/direction/provider semantics.

### 2.3. Flow log không phải session log của ứng dụng

Một TCP connection có thể chứa hàng trăm HTTP requests, HTTP/2 streams hoặc gRPC calls. Một flow log record thường **không có URL, HTTP status, TLS SNI, gRPC method hoặc request ID**. Nhiều records có thể tương ứng một connection qua các aggregation windows; ngược lại một record có thể kết hợp packets của flow trong một window. Không lấy số dòng log làm số HTTP requests.

## 3. Bản bắt gói PCAP ghi những gì?

**Packet capture (PCAP)** là những frames/packets được sao chép từ một interface, virtual tap, host stack hoặc mirror source tại **điểm đo cụ thể**. Khi capture đầy đủ và không mất bản ghi, người phân tích có thể quan sát:

- Timestamps của từng packet được ghi, độ dài captured/original.
- Layer 2 Ethernet/VLAN khi điểm thu có L2, IP addresses, TTL/hop limit.
- TCP source/dest ports, flags SYN/ACK/FIN/RST, sequence/ack numbers, window/flags/options.
- TCP retransmission/duplicate ACK/out-of-order **theo bằng chứng tại capture point**, không phải luôn packet loss thực của mạng.
- UDP datagrams, ICMP/ICMPv6 errors, fragmentation hoặc IPv6 extension headers khi có.
- TLS ClientHello/SNI/ALPN trong trường hợp có thể nhìn thấy; nhiều trường TLS về sau bị mã hóa.
- HTTP/1.1 plaintext hoặc HTTP/2 cleartext khi hợp pháp và không bị mã hóa; với HTTPS thường **không đọc được HTTP payload** nếu không có khả năng giải mã được phép.

### 3.1. Ví dụ TCP handshake lý tưởng

~~~text
T0 client 10.0.1.10:51520 -> api 10.0.2.20:443  SYN
T1 api    10.0.2.20:443   -> client :51520      SYN,ACK
T2 client 10.0.1.10:51520 -> api :443           ACK
T3 client TLS ClientHello --> api
T4 api TLS handshake continues --> client
T5 encrypted application records...
~~~

Nếu capture ở client thấy SYN lặp lại nhưng không có SYN-ACK, kết luận đúng là: **“Tại điểm capture ở client, trong cửa sổ đo, chưa quan sát được SYN-ACK trả về”**. Điều đó chưa chỉ ra packet bị mất **ở đâu**. Cần đối chiếu phía backend/route/firewall và kiểm tra capture quality.

### 3.2. PCAP chưa chắc thấy “gói trên dây”

Capture tại Linux host có thể đặt trước/sau một số offloads, NAT, bridge, veth hoặc tunnel decapsulation. **TSO/GSO/GRO/LRO/checksum offload** có thể làm packets/segment sizes hoặc checksum hiển thị khác traffic thật trên physical wire. Một “TCP checksum incorrect” trong host capture có thể là do NIC chưa tính checksum lúc điểm thu, **không tự là gói lỗi**.

### 3.3. Snaplen, filters và collector drop

- **BPF filter** có thể bỏ đúng packet cần điều tra do NAT đổi 5-tuple.
- **Snaplen** nhỏ chỉ ghi phần đầu packet; có thể thiếu H2/TLS application data.
- **Capture buffer** có thể overflow, tạo pcap thiếu packets.
- **Mirror delivery path** có thể mất bản sao trong khi original production traffic vẫn thành công.
- **Timestamp** phụ thuộc clock/hardware/collector, có thể lệch so cloud logs.

Do đó **PCAP là mẫu quan sát tại một điểm**, không phải chân lý đầy đủ cho mọi interface và thời điểm.

## 4. So sánh flow log và PCAP: dùng đúng câu hỏi

| Tiêu chí | Cloud flow log | PCAP/packet capture |
| --- | --- | --- |
| Đơn vị | Flow record/aggregation | Từng packet được bắt |
| Thời gian | Window start/end và delivery delay | Packet timestamp tại capture point |
| 5-tuple | Thường có, có thể biến đổi do NAT | Có trong headers nếu captured |
| TCP SYN/RST/ACK sequence | Thường không chi tiết; vài schema có tcp-flags aggregate | Có từng flags/sequence theo capture |
| TCP handshake proof | Không đủ từ ACCEPT/count | Có thể thấy SYN/SYN-ACK/ACK ở điểm capture |
| L3/L4 verdict | Có thể có policy action | Thấy packet/response, không tự biết cloud rule |
| Payload/TLS | Thường không có payload | Có packet bytes nhưng TLS/QUIC vẫn mã hóa |
| Sampling/aggregation | Có thể sampled/aggregated, theo provider | Có thể drop/snaplen/filter/offload |
| Bề rộng giám sát | Phù hợp nhìn nhiều NIC/flows khi bật | Sâu ở một/vài điểm capture |
| Resource impact | Chi phí ingest/storage/queries | CPU/memory/disk/mirror bandwidth |
| Retention | Theo hệ thống log và policy | Theo pcap storage/privacy policy |
| False negative | Không bật đúng scope, sampling, delivery lag, excluded traffic | Sai interface/namespace/filter, collector drop |
| Câu hỏi mạnh | “Flow nào được ghi, hành động gì, ở NIC nào?” | “Packet nào xuất hiện, thứ tự/timing/flags ra sao?” |
| Câu hỏi yếu | “SYN-ACK nào đã tới socket client?” | “Firewall cloud rule nào match tại control plane?” |

**Cách dùng phối hợp:** Flow log giúp **khoanh scope, interface, direction, time và những tuples đáng điều tra**. PCAP giúp **kiểm tra trình tự và trạng thái packet** tại điểm đo. Route/ACL/LB/application logs giúp giải thích nguyên nhân.

## 5. Đọc một ví dụ flow log AWS mà không gán nghĩa quá mức

Một format phổ biến của **AWS VPC Flow Logs** có các trường như `version account-id interface-id srcaddr dstaddr srcport dstport protocol packets bytes start end action log-status`. Ví dụ **giả định**:

~~~text
2 123456789012 eni-0abc0123456789abc 10.0.1.10 10.0.2.20 51520 443 6 8 630 1796619000 1796619060 ACCEPT OK
~~~

Giải thích các cột:

| Cột | Giá trị ví dụ | Diễn giải đúng |
| --- | --- | --- |
| version | `2` | Record format |
| account-id | `123456789012` | Tài khoản giả định |
| interface-id | `eni-0abc...` | ENI gắn với record |
| srcaddr/dstaddr | `10.0.1.10` → `10.0.2.20` | Địa chỉ được thấy theo schema |
| srcport/dstport | `51520` → `443` | Port tuple |
| protocol | `6` | TCP |
| packets/bytes | `8` / `630` | Counts trong record, không phải 8 requests |
| start/end | Epoch seconds | Thời điểm/cửa sổ log, không phải từng packet |
| action | `ACCEPT` | Traffic được phân loại accepted theo AWS VPC Flow Logs semantics |
| log-status | `OK` | Trạng thái bản ghi |

**Điều có thể nói:** có một record đã được logging service ghi nhận cho tuple trên interface đó, với action `ACCEPT` trong cửa sổ liên quan.

**Điều chưa thể nói:** backend đã nhận toàn bộ packets; TCP handshake completed; HTTP 200; cổng 443 thuộc tiến trình nào; TLS certificate hợp lệ; không có packet loss; firewall ở mọi hop đều allow.

### 5.1. ACCEPT không phải TCP ACK

`ACCEPT` trong flow log là **trạng thái xử lý/đánh giá lưu lượng tại phạm vi log**, khác flag TCP `ACK` trong packet. Một SYN được ghi ACCEPT vẫn có thể không có SYN-ACK do server không listen, route chiều về sai, downstream firewall, LB health hoặc endpoint không hoạt động.

### 5.2. REJECT không luôn nêu chính xác rule

Một record `REJECT` có thể liên quan policy/ACL ở điểm cloud provider quan sát. Nó **không tự ghi tên rule cụ thể hay chứng minh Security Group nào đã deny** trừ khi log service/schema cung cấp thông tin phù hợp. Cần so SG/NSG, subnet ACL, firewall policies, thứ tự/rule counters/flow telemetry và đúng direction.

### 5.3. NODATA, SKIPDATA và trường thiếu

Trong hệ log có `log-status` kiểu AWS, `NODATA` và `SKIPDATA` có semantics khác “traffic bị deny”. `NODATA` không có traffic phù hợp để ghi theo điều kiện đó; `SKIPDATA` báo có records bị bỏ qua do khả năng log/throttle/nội tại. Không đối xử chúng như `REJECT`. Một số fields có thể là `-` khi không có dữ liệu; **không tự điền giá trị đoán**.

### 5.4. TCP flags tổng hợp không thay trace

Một số custom flow-log formats có `tcp-flags` hoặc thông tin phụ. Nếu là **bitmask tổng hợp** của flags trong window, nó không thể cho thứ tự SYN, SYN-ACK, FIN, RST theo từng packet hay xác định RTT. Muốn điều tra TCP retransmission/handshake timing, vẫn cần PCAP hoặc TCP stack telemetry.

### 5.5. Các bản ghi có thể không xuất hiện ngay lập tức

Cloud flow logging thường có **aggregation interval và delivery/ingestion latency**. Không thấy record vài giây sau phép test chưa chứng minh không có traffic. Cần biết thời gian log start/end, độ trễ phát hành, log group/bucket/project, retention và query window.

## 6. Sampling và aggregation: bài toán thống kê không phải packet trace

Không phải mọi provider hoặc cấu hình ghi mọi flow theo cách giống nhau. **Sampling**, **aggregation** và **metadata enrichment** là ba khái niệm khác nhau:

- **Sampling:** chỉ một phần flows/packets được chọn để ghi theo chính sách của dịch vụ; có thể dẫn tới flow thật không xuất hiện.
- **Aggregation:** nhiều packets của flow được tóm tắt theo cửa sổ, làm mất thứ tự packet và timing chi tiết.
- **Enrichment:** thêm thông tin như VM/VPC/project/zone/labels hoặc endpoint identity từ metadata, đôi khi không phản ánh thời điểm packet chính xác nếu metadata đổi.

### 6.1. Không tính packet loss trực tiếp từ packet counters ở hai điểm

Ví dụ source vNIC flow log báo 100 packets, destination vNIC flow log báo 82 packets. **Không tự kết luận mạng mất 18%** vì:

1. Hai records có thể có windows không trùng chính xác.
2. Phạm vi ingress/egress và tuple sau NAT không giống.
3. Một nhà cung cấp có thể sampling/aggregate khác ở hai scopes.
4. Retransmissions/ACKs hoặc extra packets xuất hiện ở một phía.
5. Exporter có thể skip records; không phải mỗi packet đều được counted theo cùng tiêu chí.
6. TCP segments có thể thay do tunneling, fragmentation/offload/proxy.
7. Một connection qua L7 proxy thực chất là **hai flows**, không thể so trực tiếp packet counts.

Muốn đo packet loss, cần định nghĩa **đơn vị, direction, time range, 5-tuple sau transformation** và data source có độ tin cậy phù hợp; TCP sequence analysis/counters cùng điểm capture thường hữu ích hơn.

### 6.2. Một flow có thể sinh nhiều log records

Kết nối TCP dài 20 phút có thể có record mỗi interval hoặc nhiều records do aggregation key/metadata. Không lấy **số dòng** bằng số connections; phải xem keys, timestamps, direction, connection lifecycle và provider schema.

### 6.3. Một flow không xuất hiện không đồng nghĩa “không có SYN”

Các khả năng cạnh tranh gồm: logging chưa bật đúng scope; traffic nằm ở NIC khác; NAT đổi tuple; IPv6 thay vì IPv4; direction/filter sai; capture nằm sau điểm drop; sampling; delivery delay; status skip; traffic thuộc loại provider không ghi; exporter/log destination bị lỗi. **Chỉ khi biết log coverage mới cân nhắc kết luận âm tính.**

## 7. Thời gian: ghép flow log với PCAP và application log

Giả sử ứng dụng lỗi lúc `10:00:05.250Z`, flow log record có `start=10:00:00Z`, `end=10:01:00Z`, còn PCAP thấy SYN lúc `10:00:05.240Z`.

~~~text
UTC
10:00:00 +---------------- FLOW LOG AGGREGATION WINDOW ---------------+
10:00:05 | PCAP SYN @ client                                        |
10:00:06 | PCAP SYN retransmission                                  |
10:00:10 | App connect timeout                                      |
10:01:00 +----------------------------------------------------------+
10:01:xx ... exporter/delivery/ingestion completes later ...
~~~

Flow log window có thể bao trùm cả lỗi và các hoạt động khác. **Thời điểm ingest** vào CloudWatch/Log Analytics/Cloud Logging không phải thời gian packet được gửi.

### 7.1. Ghi bốn loại thời gian riêng

| Thời gian | Nguồn | Dùng để làm gì |
| --- | --- | --- |
| Request start/end | Application | Triệu chứng người dùng, deadline |
| Packet timestamp | PCAP | Thứ tự SYN/SYN-ACK/RST/FIN tại capture point |
| Flow start/end | Flow log record | Cửa sổ traffic được tóm tắt |
| Log ingestion/delivery | Logging system | Độ trễ xuất log, tính sẵn có dữ liệu |

Cloud logs có thể lấy thời gian theo nhà cung cấp, host PCAP có clock lệch, app node có NTP drift. Ghép **UTC và uncertainty window**, thêm offset ước lượng nếu có, tránh suy chính xác mili giây giữa các hosts chưa đồng bộ.

### 7.2. Một lỗi xảy ra ngoài query window sẽ vô hình

Nếu chỉ query `10:00:05–10:00:10` theo timestamp của **record start** mà record tổng hợp bắt đầu 10:00:00, bạn có thể lọc mất record liên quan. Mở rộng query đủ bao cả **aggregation window + delivery delay** theo tài liệu dịch vụ; báo rõ giới hạn thời gian đã kiểm tra.

## 8. Vantage point: một cloud flow log chỉ biết đoạn nào?

Khi nhìn một record, phải ghi **tài nguyên phát log, network interface, direction và phía NAT/LB**:

~~~text
A. Client VM vNIC          10.0.1.10:51520 -> 198.51.100.10:443
         |
B. Cloud NAT/proxy/LB      source/destination may be translated
         |
C. Backend VM vNIC         10.0.3.15:ephemeral -> 10.0.2.20:8443
         |
D. Backend process         server receives socket at :8443
~~~

Một flow log ở **A** có thể ghi destination VIP `198.51.100.10:443`. Flow log ở **C** có thể ghi **một tuple khác** (backend source/destination/port). Cả hai vẫn có thể thuộc cùng application request.

### 8.1. Cùng subnet khác cross-subnet và WAN

- VPC/VNet local routing có thể giữ source/destination private IP.
- Peering/transit/Hub-Spoke có thể thay **route path**, policy và log collection scope.
- NAT Gateway/SNAT có thể đổi source IP/port; DNAT/LB có thể đổi destination.
- L7 reverse proxy tạo backend connection mới, nên **TCP sequence numbers/4-tuples không liên tục** qua proxy.
- Private endpoint/PrivateLink/private service access có nhà cung cấp/semantics đặc thù; không đồng nhất nó với internet gateway.

### 8.2. “Log ACCEPT ở source” chỉ nói đến source view

Ví dụ source-side egress policy allow SYN, nhưng **backend ingress policy deny** hoặc backend listener không tồn tại. Flow log ACCEPT ở source không bảo đảm response. Cần ít nhất **backend/điểm chặn kế tiếp** và client socket logs/capture để phân biệt.

### 8.3. Packet capture chỉ quan sát tại địa chỉ/namespace đã chọn

Một PCAP trong VM guest có thể không thấy packets bị cloud hypervisor drop **trước khi giao cho guest**. Ngược lại, cloud traffic mirror tại vNIC có thể lấy bản sao tại vị trí khác host capture, với khác biệt về offload và encapsulation. Nêu rõ **điểm thu** trong báo cáo.

## 9. NAT, load balancer và proxy: ghép đúng tuples

Ví dụ lưu lượng Internet tới application qua L7 LB:

~~~text
Client 203.0.113.14:50220
       |
       | TCP/TLS A to public VIP 198.51.100.10:443
       v
Public L7 load balancer
       |
       | NEW TCP connection B:
       | LB/private source 10.0.3.15:39010 -> Backend 10.0.2.20:8443
       v
Backend application
~~~

**Không nối A và B chỉ bằng source port, TCP flags hay sequence numbers**: LB mở kết nối mới nên các tuple, TCP handshake và TLS sessions khác nhau. Để ghép requests cần LB access logs, request ID/trace ID, backend logs và timestamps.

### 9.1. L4 LB cũng không có một mẫu NAT cố định

Một L4 LB có thể giữ source IP ở một số đường, SNAT ở đường khác hoặc dùng cơ chế forwarding/tunneling tùy sản phẩm, topology và cấu hình. Không mặc định backend luôn thấy client public IP hoặc luôn thấy LB IP. **Kiểm chứng source IP tại backend log/PCAP và product dataplane.**

### 9.2. SNAT port là dữ kiện đáng giá

Nếu nhiều clients được SNAT ra một public IP và nhiều ephemeral ports, một địa chỉ public source đơn lẻ không đủ ghép flow. Ghi **source IP:source port trước NAT**, **translated IP:port sau NAT**, destination, protocol, UTC và nếu có **NAT translation logs**; không suy từ port hiện tại rằng nó chưa từng được tái sử dụng.

### 9.3. Kết nối trả lời và bất đối xứng routing

Outbound flow có thể được log ACCEPT, server nhận SYN, nhưng SYN-ACK bị chặn trên **return path** vì route table, stateful firewall, stateless subnet ACL, asymmetric routing hoặc NAT state. Phải vẽ **hai chiều**.

### 9.4. L3/L4 pass khác L7 application success

- L3/L4 allow/accept có thể xảy ra trước khi backend TCP handshake hoàn tất.
- L4 TCP handshake có thể thành công nhưng TLS SAN/SNI/certificate thất bại.
- TLS handshake có thể thành công nhưng HTTP 503/504 hoặc gRPC deadline vì upstream application.
- QUIC/HTTP3 qua UDP có connection/security state riêng, không xuất hiện dưới dạng TCP SYN/ACK.

**Từng nguồn bằng chứng chỉ hỗ trợ kết luận ở lớp mà nó quan sát được.**

## 10. AWS, Azure và Google Cloud: tên giống nhưng semantics không đồng nhất

Cả ba nền tảng đều có dịch vụ quan sát luồng và cơ chế lấy packet-level evidence, nhưng **phạm vi, trường dữ liệu, sampling, cách đánh giá policy và vị trí capture không phải một chuẩn chung**. Khi điều tra, ưu tiên xác định đúng **sản phẩm logging, thế hệ schema, vùng triển khai, tài nguyên nguồn, bộ lọc và thời điểm bật**.

| Nền tảng | Flow telemetry điển hình | Cơ chế quan sát packets khi hỗ trợ | Giới hạn cần ghi |
| --- | --- | --- | --- |
| AWS | **VPC Flow Logs** theo VPC, subnet, network interface hoặc phạm vi hỗ trợ | EC2 Traffic Mirroring trên các ENI/instance types được hỗ trợ, hoặc capture trong guest | Interface-scope, aggregation, delivery, một số traffic excluded/metadata fields |
| Azure | **Virtual network flow logs** và các triển khai/định dạng **NSG flow logs đời cũ** | Network Watcher packet capture / VM agent và cơ chế quan sát khác theo SKU | Schema, hướng và rule semantics đổi theo loại log; không áp query đời cũ cho dữ liệu mới |
| Google Cloud | **VPC Flow Logs** tại phạm vi cấu hình thích hợp | Packet Mirroring / guest capture khi hỗ trợ | Sampling/aggregation/filter và metadata enrichment ảnh hưởng coverage |

**Tên trong bảng là mô hình kiến thức**, không bảo đảm tất cả tính năng có ở mọi region, SKU, machine type hoặc phiên bản. Sản phẩm logging/retirement/migration của cloud thay đổi theo thời gian; khi vận hành phải kiểm tra phiên bản và tài liệu chính thức của provider được sử dụng tại chính môi trường đó.

### 10.1. AWS: cần phân biệt ENI-level record với end-to-end path

Trong AWS, VPC Flow Logs thường gắn với VPC/subnet/network interface. Với một connection đi qua nhiều ENIs, **các flow records trên từng ENI là những quan sát khác nhau**, không phải một request log xuyên suốt. `ACCEPT` và `REJECT` có semantics của AWS flow logging; không suy từ đó backend HTTP đã trả lời.

Một số custom log formats có các trường bổ sung về `pkt-srcaddr`, `pkt-dstaddr`, direction, TCP flags hoặc resource metadata. **Chỉ dùng chúng nếu log format thực khai báo**, và hiểu các trường packet-origin có thể hữu ích khi NAT/middlebox khiến `srcaddr/dstaddr` thông thường không trùng IP application log.

### 10.2. Azure: không trộn NSG rule hit với packet-level capture

Một flow-log implementation gắn với virtual network hoặc NSG có thể cho biết direction, allow/deny, rule/traffic metadata theo định dạng riêng. Không phải mọi bản ghi đều chứa đủ 5-tuple/bytes/packets với cách nhóm giống AWS.

Khi làm việc với dữ liệu cũ của **NSG flow logs**, cần xác định version và liệu trường/rule semantics đã được chuyển đổi khi ingest hay chưa. Với **virtual network flow logs**, dùng đúng schema và công cụ phân tích đang được hỗ trợ; một truy vấn Kusto cho bảng cũ có thể **trả zero records vì query sai table**, chứ không phải không có traffic.

### 10.3. Google Cloud: sampling đặc biệt dễ tạo false negative

Google Cloud VPC Flow Logs có thể dùng **sampling và aggregation** theo cấu hình của hệ thống. Một flow không có trong kết quả lọc có thể đơn giản là không được sampled/ingest hoặc nằm ngoài logging scope. Metadata gắn với VM/VPC/region còn có thể được enrich sau đó. **Không dùng thiếu record sampled để chứng minh một TCP SYN chưa từng rời VM**.

### 10.4. Packet mirroring có delivery path riêng

Mirror traffic được copy đến một collector/target qua đường mạng riêng, đôi khi được đóng gói trong overlay. Nếu mirror collector drop packets, **bản sao thiếu không chứng minh production packet bị drop**. Vị trí mirroring có thể là vNIC/hypervisor, khác `tcpdump` trong guest; vì vậy hai bản capture có thể khác segment sizes, timestamps hoặc visible headers.

### 10.5. Thiết kế bằng chứng độc lập sản phẩm

Cho dù provider nào, báo cáo tối thiểu gồm: product/schema version, tài nguyên bật flow logs, scope/filters, aggregation/sampling, log destination/latency, interface/direction, 5-tuple, NAT translation state, capture point và health. Các trường đó giúp tránh “dịch” nhầm ACCEPT/REJECT giữa vendors.

## 11. ACCEPT, REJECT và trạng thái policy: đừng gọi là đã tới nơi

Một flow log action là **nhận xét của logging service về hành động tại một điểm/phạm vi cụ thể**.

~~~text
Client VM vNIC       SG/NSG          Subnet ACL       NAT/LB       Backend SG
    SYN ---- ACCEPT ---> ? ----------> ? ------------> ? ----------> ?
            source log
~~~

Nếu chỉ có dòng source log ACCEPT, dấu hỏi ở các chặng sau vẫn là **chưa quan sát**. Hệ thống có thể xử lý policies ở vNIC, subnet boundary, virtual firewall, LB hoặc guest OS theo cách riêng; không mặc định một record bao phủ tất cả.

### 11.1. Stateful và stateless rules có ảnh hưởng chiều reply

Trong các mô hình cloud phổ biến:

- **Security Group / tương đương stateful policy:** thường theo dõi kết nối và cho phép traffic trả lời theo state, theo provider semantics.
- **Subnet network ACL / tương đương stateless policy:** có thể yêu cầu rule rõ ràng cho **cả hướng đi và chiều về**, bao gồm ephemeral ports.
- **Guest firewall:** iptables/nftables/Windows Defender Firewall có thể chặn sau khi cloud policy cho traffic qua.
- **Application listener:** ngay cả khi mọi policy allow, port 443 không có process listen vẫn có thể trả RST hoặc timeout.

Không gán định nghĩa của AWS SG/NACL cho Azure/GCP một cách máy móc; sản phẩm và thứ tự xử lý policy khác nhau.

### 11.2. Ví dụ chiều về bị chặn

~~~text
Client 10.0.1.10:51520 -> Backend 10.0.2.20:443  SYN  (được allow)
Backend 10.0.2.20:443 -> Client 10.0.1.10:51520 SYN,ACK
                                             ^
                  subnet ACL egress/ingress reply thiếu rule ephemeral
~~~

Ở đây **request egress có thể ghi ACCEPT**, nhưng client tiếp tục retransmit SYN vì không nhận SYN-ACK. Để kiểm chứng, xem flow logs ở backend **reply direction** và captures hai phía; không chỉ đọc outbound record ở client.

### 11.3. REJECT không phải bằng chứng “máy chủ cố từ chối kết nối”

`REJECT` trên flow log là kết quả của một cơ chế network policy/logging. TCP `RST` từ server là packet điều khiển connection. Cả hai có thể gây `Connection refused` hoặc timeout tùy implementation, nhưng **không đồng nghĩa**. Cần packet trace, rule-level telemetry và actual listener logs để phân biệt.

### 11.4. ACCEPT không có nghĩa luồng đối xứng

Một chiều có thể đi qua Internet/NAT gateway A, chiều về qua route B do asymmetric routing. Stateful firewall/NAT có thể không có state ở đường về. Log ACCEPT trên nhánh đi không đủ; phải kiểm tra reverse route và conntrack/NAT mappings.

## 12. Quy trình truy vấn flow log ít tác động và có giới hạn

Trước khi truy vấn, **khóa bốn thứ**: cloud account/project/subscription, region, logging scope và **UTC window**. Đừng query toàn bộ VPC/VNet nhiều tháng vì vừa tốn chi phí, vừa làm chìm flow cần điều tra.

### 12.1. Mẫu query logic độc lập provider

~~~text
INPUT:
  time_window = [2026-12-08T02:10:00Z, 2026-12-08T02:13:00Z]
  source_ip   = 10.0.1.10
  dest_ip     = 10.0.2.20
  dest_port   = 443
  protocol    = TCP(6)
  interface   = NIC-ID thật, nếu đã xác minh

SELECT:
  event_start/event_end, interface, direction,
  srcaddr, dstaddr, srcport, dstport, protocol,
  packets, bytes, action, log_status, metadata

GROUP:
  theo interface/direction/time window/tuple,
  không xóa dấu vết srcport hoặc NAT nếu cần ghép flow
~~~

Mẫu trên là **pseudocode điều tra**, không phải câu lệnh SQL chạy trực tiếp. Mở rộng query time range theo aggregation/delivery semantics của provider, và thử **source NAT/public IP, backend IP, IPv6 và chiều reply** nếu tuple nguồn không xuất hiện.

### 12.2. AWS: mô tả Flow Log resource và interface (chỉ đọc)

~~~bash
# Các IDs là placeholder, chỉ chạy trong account/region được phép.
aws ec2 describe-flow-logs \
  --flow-log-ids fl-0123456789abcdef0 \
  --region ap-southeast-1

aws ec2 describe-network-interfaces \
  --network-interface-ids eni-0123456789abcdef0 \
  --region ap-southeast-1
~~~

Đây là các lệnh đọc metadata, không chứng minh đang có packet. **Không xuất credentials, account IDs hay full ENI inventory** vào báo cáo công khai. Nếu không biết flow-log-id, dùng giao diện cloud inventory hoặc truy vấn scoped đã được phê duyệt thay vì quét rộng.

### 12.3. AWS CloudWatch Logs Insights: query có giới hạn

Nếu Flow Logs được gửi tới CloudWatch Logs và logs đã được parse với các trường tương ứng, một query mẫu:

~~~sql
fields @timestamp, interfaceId, srcAddr, dstAddr, srcPort, dstPort,
       protocol, packets, bytes, action, logStatus
| filter srcAddr = "10.0.1.10" and dstAddr = "10.0.2.20"
| filter dstPort = 443 and protocol = 6
| sort @timestamp desc
| limit 100
~~~

**Cảnh báo:** Tên fields đã auto-discover và casing phụ thuộc log format/integration. Nếu logs đang ở dạng raw `@message`, phải parse theo schema thực trước khi lọc. CloudWatch query time range được chọn **ở công cụ gọi query**, không nằm trong đoạn ví dụ. Thêm chiều reply bằng một query riêng hoặc điều kiện OR đối xứng, đặc biệt khi NAT làm thay 5-tuple.

### 12.4. Azure: query KQL phải khớp bảng/schema thực

Một mẫu **pseudocode KQL**, cần thay `FlowLogTable` và tên cột bằng bảng dữ liệu đã được triển khai:

~~~kusto
FlowLogTable
| where TimeGenerated between (datetime(2026-12-08T02:09:00Z) .. datetime(2026-12-08T02:14:00Z))
| where SourceIp == "10.0.1.10" and DestinationIp == "10.0.2.20"
| where DestinationPort == 443
| project TimeGenerated, SourceIp, DestinationIp, DestinationPort,
          Direction, Action, Packets, Bytes, InterfaceId
| take 100
~~~

Không chạy nguyên query này khi bảng/columns chưa được xác minh. Azure logs có thể ở storage/analytics với schema khác, đặc biệt giữa thế hệ NSG và virtual network flow logs. **Zero rows do sai table/fields không phải evidence không có traffic**.

### 12.5. Google Cloud: tránh bỏ quên sampling/filter

Trong Cloud Logging hoặc export sink, lọc theo **đúng VPC, subnet, instance/interface identity, traffic direction, thời gian và source/dest IP** mà schema hiện hành hỗ trợ. Xác minh **sampling rate, aggregation interval, metadata fields, exclusion filters và sink delivery** trước khi diễn giải thiếu record. Không giả định mọi project ghi toàn bộ mọi flow.

### 12.6. Chi phí, quyền và dữ liệu nhạy cảm

Flow log queries có thể tính tiền theo data scanned/ingested/storage. Giới hạn time window, projection và result count. Logs chứa private IPs, principals/resource metadata và topology; chỉ truy cập qua quyền IAM/RBAC tối thiểu, không đưa raw records/credentials lên chat hoặc ticket công khai.

## 13. Bắt gói trên VM/instance: lệnh đúng nhưng phải đúng interface

Một packet capture trong Linux VM thường hữu ích khi flow log chỉ cho biết activity aggregate.

~~~bash
# Trên đúng VM/NIC được cấp phép. Quan sát 12 giây hoặc tối đa 120 packets.
# Không ghi payload dài, tránh dùng -i any theo mặc định.
sudo timeout -s INT 12 tcpdump -ni eth0 -nn \
  -c 120 -s 128 \
  'tcp and host 10.0.2.20 and port 443'
~~~

Đây là phép quan sát thực, cần quyền và có thể gây CPU overhead; trong lab chọn endpoint được cấp phép. **Không chạy capture full payload vô hạn** trên production. IP/interface trong ví dụ chỉ minh họa; nếu host có nhiều interfaces, source route qua NIC khác, đặt filter trên eth0 có thể trả zero dù packet đã đi trên NIC khác.

### 13.1. TCP flags có thể tách connect và established

~~~bash
# Quan sát gói SYN/SYN-ACK/RST/FIN, giữ filter hẹp.
sudo timeout -s INT 10 tcpdump -ni eth0 -nn \
  -c 100 -s 96 \
  'tcp and host 10.0.2.20 and port 443 and
   (tcp[tcpflags] & (tcp-syn|tcp-fin|tcp-rst) != 0)'
~~~

Filter này **không thu toàn bộ ACK/data**, nên không dùng nó để kết luận đầy đủ trạng thái TCP handshake/throughput. Khi cần phân tích sequence/ACK/retransmission, phải capture đầy đủ TCP header packets (có thể vẫn giới hạn snaplen/time) ở điểm phù hợp.

### 13.2. Kiểm tra đường đi trước khi chọn interface

~~~bash
# Chỉ đọc địa chỉ và route trên Linux VM.
ip -br addr
ip route
ip route get 10.0.2.20

# TCP socket đang tồn tại (nếu có).
ss -tn state established
ss -lnt
~~~

`ip route get` cho route decision trong host namespace và có thể khác traffic ứng dụng bind source, container netns, policy routing, proxy hoặc NAT. `ss` chỉ thấy sockets trong namespace phù hợp; nếu process chạy trong container/Kubernetes Pod, capture/ss trên host không tự đại diện mọi namespace.

### 13.3. Pcap ghi ra file: chỉ khi được phê duyệt

Nếu cần giữ PCAP cho đối chiếu tại hai đầu, thường dùng `tcpdump -w` với đường dẫn bảo vệ, giới hạn thời gian/số packets/dung lượng và retention theo quy định. PCAP có thể chứa credentials/PII/API payload chưa mã hóa; **không đính kèm pcap thô vào ticket công khai**. Với HTTPS payload được mã hóa vẫn có thể lộ IP, port, SNI (khi hiển thị), timing và kích thước.

### 13.4. Không vô hiệu hóa offload chỉ để “làm pcap đẹp”

Thấy `bad TCP checksum` ở egress capture có thể do checksum offload. Tắt TSO/GRO/LRO/checksum offload là **thay đổi cấu hình có thể ảnh hưởng hiệu năng**; không làm trên production chỉ để xác nhận lỗi nếu có cách giải thích bằng điểm capture/đo đạc khác.

## 14. Mirrored traffic: bản sao có thể thất lạc dù packet gốc đi bình thường

Cloud traffic mirroring khác capture trong guest:

~~~text
Production packet on source VM vNIC
          |
          +-------> normal production datapath to destination
          |
          +-- copy --> mirror encapsulation/delivery --> collector
                                        |
                                        v
                                  capture PCAP
~~~

Nếu collector thấy một SYN nhưng không thấy SYN-ACK, các nguyên nhân cạnh tranh gồm:

- SYN-ACK không đi qua **mirror source/interface được cấu hình**.
- Mirror filter/direction không bao gồm return traffic.
- Collector/mirror network bị drop, oversubscribed hoặc sampling/truncation.
- Traffic đi đường khác/symmetric assumption sai do NAT/LB.
- SYN-ACK thực sự không tới điểm mirror.
- Các cấu hình/instance types/regions không hỗ trợ capture tương ứng.

Chỉ khi xác minh **mirror health, traffic direction, filter, collector drops và packet timestamps** mới dùng thiếu packet làm bằng chứng chắc hơn.

### 14.1. Tunneling thay format gói ở collector

Mirroring có thể encapsulate packets trong UDP/GRE/khung khác. Collector PCAP có **outer mirror headers** và **inner original packet**. Filter chỉ theo outer NodeIP hoặc inner application IP có thể trả kết quả khác, tùy nơi decode. Ghi cả điểm mirror source và packet decode mode.

### 14.2. Có thể có duplicate packets trong mirror stream

Collector có thể nhận bản sao từ nhiều sources/session mirror, tạo duplicates không xảy ra ở production. Không đếm duplicates ở collector làm TCP retransmission của client nếu chưa đối chiếu sequence, timestamps và mirror session identities.

### 14.3. Một gói đã mirrored không chứng minh backend đã nhận

Gói được copy từ ENI nguồn rồi gửi sang collector cho biết **nó tồn tại tại nguồn mirror**, không có nghĩa đã qua toàn bộ firewall/LB/route tới backend. Cần capture/flow log ở chặng tiếp theo và application logs.

## 15. TCP: ghép flow log aggregate và PCAP handshake

Tình huống ứng dụng báo TCP connect timeout, flow log ở client ghi ACCEPT:

~~~text
Flow record:
  src 10.0.1.10:51520 -> dst 10.0.2.20:443
  protocol TCP, packets=4, ACCEPT, time 02:10:00..02:11:00

Client PCAP:
  02:10:05.100 SYN
  02:10:06.120 SYN retransmission
  02:10:08.180 SYN retransmission
  02:10:12.200 SYN retransmission
  no SYN-ACK observed at client capture point
~~~

Cách diễn giải:

1. Flow log xác nhận **record được log tại interface/phạm vi nguồn** cho flow đó.
2. Client capture cho thấy **TCP SYN attempts** và chưa quan sát SYN-ACK.
3. Không thể xác định từ hai dữ kiện này rằng **backend firewall** hay **CNI/virtual switch** đã drop.
4. Cần đo **backend ingress** hoặc firewall/LB path, xem listener và return route, đồng thời kiểm tra source capture health.
5. Nếu backend capture thấy SYN nhưng không gửi SYN-ACK, nghi listener/guest firewall/kernel/backlog.
6. Nếu backend capture thấy SYN và gửi SYN-ACK nhưng client không nhận, nghi **return path/state/firewall/NAT**; xem capture của trung gian.

### 15.1. Một bản ghi flow log cũng có thể chỉ thấy ACK/data

Nếu một flow log record có packet count nhưng không ghi TCP flags, nó không chứng minh connection mới đã được thiết lập trong window. Có thể flow là **connection đang tồn tại từ trước** hoặc một mảnh lưu lượng khác. Không gọi đó là “new successful TCP connect” khi thiếu client socket/PCAP evidence.

### 15.2. RST sau SYN

~~~text
Client -> Backend  SYN
Backend -> Client  RST,ACK
~~~

Đây là dấu hiệu **active refusal/reset** ở transport; có thể vì backend không listen đúng IP:port hoặc firewall reject/middlebox phát RST. Flow log vẫn có thể ghi ACCEPT ở source. Cần kiểm tra **RST origin, listener, policy và cả hai điểm capture**.

### 15.3. Connection established nhưng TLS không chạy

~~~text
SYN, SYN-ACK, ACK  (TCP established)
TLS ClientHello
TLS fatal alert hoặc connection close
~~~

Flow log ACCEPT và PCAP TCP handshake success chưa đủ chứng minh HTTPS success. Xem TLS SNI, ALPN, cipher, cert trust, peer identity và backend logs; không tăng TCP timeout để chữa lỗi certificate mismatch.

### 15.4. Pcap có retransmission chưa tự chứng minh packet loss trên WAN

Wireshark/tcpdump có thể nhìn retransmission do chưa thấy ACK tại capture point. Nguyên nhân có thể là **ACK bị mất, sender RTO, duplication, packet capture drop, reordering hoặc application/kernel behavior**. Tránh kết luận một tuyến cụ thể gây packet loss khi chỉ có một phía.

## 16. UDP/QUIC, ICMP và PMTU: flow logs dễ gây hiểu nhầm

### 16.1. UDP không có SYN/SYN-ACK

Flow logs cho UDP protocol 17 có thể ghi packets/bytes, nhưng **không có TCP handshake**. QUIC/HTTP/3 chạy trên UDP, thực hiện handshake và retransmission logic riêng ở user space/protocol; QUIC payload được mã hóa nên PCAP ngoài app thường không đọc HTTP headers/method.

Nếu UDP/443 ghi ACCEPT nhưng HTTP/3 thất bại, xem UDP return traffic, QUIC handshake/version/connection IDs, congestion/path validation và application logs; không tìm SYN/ACK ở UDP.

### 16.2. ICMP unreachable/fragmentation needed có giá trị chẩn đoán

MTU/PMTU black hole có thể khiến **TCP handshake nhỏ thành công**, nhưng TLS handshake hoặc HTTP payload lớn bị treo. Flow logs thường không hiển thị đủ ICMP details hoặc size/timing của từng gói; PCAP tại đúng điểm có thể thấy:

- ICMP IPv4 Fragmentation Needed hoặc IPv6 Packet Too Big.
- TCP retransmissions khi payload vượt effective PMTU.
- IPv4 DF flag, IP fragmentation, IPv6 PMTUD/extension header behavior.
- Chỉ một direction/size bị lỗi.

Không tự giảm MTU toàn subnet hoặc tắt ICMP; cần xác minh pcap và policy. Trong IPv6, ICMPv6 Packet Too Big quan trọng cho PMTUD.

### 16.3. TLS ClientHello có thể phân mảnh thành nhiều TCP segments

Một kết nối TLS có cert chain/ClientHello lớn có thể tạo nhiều segments/packets. Flow log tổng packet/bytes không chỉ ra segment nào mất hoặc TLS alert nào xảy ra. Khi chẩn đoán handshake treo ở MTU, cần capture TCP sequence/packet lengths và ICMP ở cả hai phía nếu có thể.

## 17. Khi flow log và PCAP bất đồng: khung giải thích theo giả thuyết

| Flow log | PCAP/ứng dụng | Những giả thuyết hợp lý | Phép xác minh tiếp |
| --- | --- | --- | --- |
| ACCEPT tại source | Client SYN, không có SYN-ACK | Drop downstream, return path, backend không listen, collector thiếu gói | Backend ingress capture, listener, reply logs |
| REJECT tại interface | Client SYN retries | Policy deny trước guest; hoặc khác direction/tuple | Rule/ACL/firewall counters tại đúng scope |
| Không có record | Client PCAP thấy SYN | Log chưa bật scope, sampled, filter, delay, NAT tuple | Config/coverage/status, log query rộng time/scope vừa đủ |
| ACCEPT 2 chiều | HTTPS certificate error | TCP path có thể OK, TLS trust/SNI lỗi | TLS/proxy/app logs và cert |
| ACCEPT | Backend app HTTP 503 | Backend hoặc proxy trả application status | HTTP request ID, LB/backend logs |
| ACCEPT | Backend không thấy HTTP request | Connect/TLS/proxy local error hoặc app log thiếu | TCP/TLS traces, LB/proxy logs |
| NODATA/SKIPDATA | PCAP có packets | Coverage/status semantics khác nhau | Product status/ingestion/filters |
| Nhiều packets | Pcap chỉ thấy một packet | Sampling, mirror drop, wrong interface/filter/window, aggregation | Collector health và capture point |
| ACCEPT | RST ngay sau SYN | Port closed/reject/middlebox | RST origin, backend listener, guest firewall |
| Không có logged IPv4 flow | App log AAAA connection | Client thực dùng IPv6 | IPv6 route/source/logs |
| Action allow tại NAT/LB scope | Backend không thấy traffic | Backend target/routing, LB health, firewall | Backend ENI logs, target metrics |

**Bài học quan trọng:** hai nguồn không thực sự mâu thuẫn nếu **chúng quan sát hai chặng, hai thời gian, hai tuple hoặc hai cấp trừu tượng khác nhau**. Trước khi kết luận sensor sai, căn chỉnh context.

## 18. Quy trình chẩn đoán tám bước từ triệu chứng tới bằng chứng

### Bước 1 — Khoá triệu chứng và flow thực tế

Ghi hostname/URL, giao thức (TCP/UDP, HTTP/1.1/H2/H3), source app/VM/container, IP:port nguồn, IP:port đích, lỗi nguyên văn và thời điểm UTC. Hãy tìm **remote IP thật của socket** từ application/proxy/logs: DNS có thể trả nhiều A/AAAA, client dùng proxy hoặc LB.

**Ví dụ câu hỏi tốt:** “TCP SYN từ NIC client-vm `10.0.1.10:51520` tới backend `10.0.2.20:443` có đến NIC backend lúc 02:10 UTC không?” Khác với “cloud network có bị lỗi không?”.

### Bước 2 — Vẽ route và các điểm thay đổi tuple

Vẽ source vNIC → subnet route table → SG/NSG/ACL → NAT/firewall/transit → LB/proxy → destination vNIC → guest firewall/app. Gắn direction và các vị trí có **SNAT/DNAT/L7 connection termination**. Nếu chưa biết chính xác điểm translation, ghi “chưa xác minh”.

### Bước 3 — Kiểm tra logging scope và chất lượng

Trước khi đọc các dòng ACCEPT/REJECT, xác minh **flow log đang được bật ở tài nguyên nào**, log schema/version, accepted/rejected/all filter, sampling/aggregation, status/delivery/retention, log destination và quyền đọc. Không suy thiếu record nếu telemetry không bao phủ flow.

### Bước 4 — Truy vấn log có thời gian và filters vừa đủ

Dùng 5-tuple khi biết, nhưng phải mở rộng hợp lý theo **aggregation window, NAT tuple, IPv6 family, interface/direction và chiều reply**. Không dựa trên một chiều duy nhất hoặc số dòng tổng. Lưu cả query/time range để incident review tái hiện được.

### Bước 5 — Đọc application và socket evidence

Ở client VM/container đọc `ss`/`Get-NetTCPConnection` nếu phù hợp và logs TCP/TLS/HTTP. Ở backend đọc listener address/port, process status, reverse route và app access logs. Nếu TCP established nhưng HTTP 503, chuyển sang proxy/backend thay vì tiếp tục tìm ICMP loss.

### Bước 6 — Chọn capture point có khả năng phân biệt

Nếu nguồn có SYN nhưng log source ACCEPT mà backend không phản hồi, ưu tiên capture client/đích cùng cửa sổ và quyền hợp lệ. Chọn đúng vNIC/namespace, filter gồm **tuple sau NAT** và capture hai chiều. Giới hạn duration/packets/snaplen, ghi capture dropped stats.

### Bước 7 — Tạo timeline và đối chiếu những nguồn độc lập

Ghép application request UTC, flow log interval, PCAP packet timestamps, LB/proxy logs và firewall counters. Nếu timestamps không khớp, xét clock skew/ingestion delay. Nếu packet counts khác, xét aggregation/sampling/NAT trước khi tính loss.

### Bước 8 — Kết luận và đề xuất thay đổi có kiểm soát

Tách **Observed (O)**: record/packet/log thật; **Configured (C)**: route/policy/LB status; **Hypothesis (H)**: đoạn/drop/root cause chưa chứng minh. Đề xuất thay đổi phải có owner, phê duyệt, baseline, canary và rollback; **không mở firewall, reset NAT, chỉnh route hay tắt encryption chỉ để thử**.

## 19. Mười sáu tình huống điều tra có lời giải

### Tình huống A — ACCEPT ở source, TCP vẫn timeout

**Dữ kiện:** Flow log source ENI ghi TCP `10.0.1.10:51520→10.0.2.20:443 ACCEPT`. Client pcap thấy SYN retransmissions, không thấy SYN-ACK.

**Lời giải:** ACCEPT nghĩa logging/policy ở source cho phép flow theo semantics tại scope, **không chứng minh backend nhận SYN hoặc trả lời**. Kiểm tra backend ingress, guest listener/firewall, route chiều về, ACL/NAT state và source capture loss. Chưa đủ bằng chứng để nói “cloud SG không có lỗi” ở mọi chặng.

### Tình huống B — Backend pcap thấy SYN nhưng không thấy ứng dụng log

**Dữ kiện:** Backend NIC capture có TCP SYN tới `10.0.2.20:443`, không thấy HTTP request log; source flow log ACCEPT.

**Lời giải:** packet đã tới điểm capture, nhưng có thể **chưa thành công TCP handshake, TLS hoặc HTTP parsing**. Xem backend listener, SYN-ACK/RST, guest firewall và TLS handshake; đừng coi thiếu HTTP log là packet chưa đến NIC.

### Tình huống C — TCP handshake đủ, TLS certificate error

**Dữ kiện:** PCAP có SYN/SYN-ACK/ACK, TLS ClientHello và close; cloud flow logs hai chiều đều ACCEPT; cURL báo hostname mismatch.

**Lời giải:** đường TCP đã thiết lập tại chặng đo. Nghi **SNI/certificate SAN/chain/trust hoặc backend virtual host**, không phải flow log sai. Không tắt TLS verification hoặc mở thêm SG rule.

### Tình huống D — Không có flow log nhưng host capture thấy SYN

**Dữ kiện:** `tcpdump` trên client-vm có SYN thật; dashboard cloud không hiện flow record cho tuple đó sau vài phút.

**Lời giải:** kiểm tra log scope có bao NIC đó không, logging filters, sampling, aggregation, export lag, SKIPDATA/delivery, NAT, IPv6 và query time window. “Chưa quan sát record” khác “không có traffic”.

### Tình huống E — Flow log ghi REJECT, nhưng đội ứng dụng nói server down

**Dữ kiện:** Log ở subnet/ENI đích có REJECT trong cùng direction/tuple, application backend không thấy request.

**Lời giải:** ưu tiên policy/logging semantics, SG/NSG/ACL/firewall rules tại **điểm ghi REJECT**. Không thay backend code khi có bằng chứng policy deny phù hợp; vẫn cần xác minh rule/cause chính xác và có phê duyệt mới sửa.

### Tình huống F — NAT làm source IP không giống client

**Dữ kiện:** Client socket `10.0.1.10:51520`; backend flow log thấy source `10.0.3.15:39010` từ NAT/proxy. Nhóm điều tra tìm `10.0.1.10` ở backend log và không thấy.

**Lời giải:** phải ghép **pre/post NAT tuples**, NAT translation logs và UTC. Nếu L7 proxy, có thể là connection mới hoàn toàn. Không gán mất packet do tìm sai source IP.

### Tình huống G — LB gửi backend sang port khác

**Dữ kiện:** Client gọi public VIP TCP/443, backend logs thấy `10.0.2.20:8443`, backend capture filter port 443 không có packets.

**Lời giải:** backend target port khác public listener port. Điều tra bằng **LB target group/backend port mapping**, capture/filter theo `8443`. Không kết luận backend không có traffic chỉ từ filter sai port.

### Tình huống H — REJECT/ACCEPT lệch nhau giữa hai NICs

**Dữ kiện:** Client-side egress log ACCEPT; backend-side ingress log REJECT trong cùng time range, đúng translated tuple.

**Lời giải:** hai logs quan sát **hai policy stages khác nhau**, không mâu thuẫn. Xem destination-side SG/ACL/firewall log scope và rules. Cần xác minh direction/NAT để chắc hai records thuộc cùng flow.

### Tình huống I — Sampled GCP flow logs thiếu một connection

**Dữ kiện:** App log xác nhận TCP connection, nhưng GCP flow query theo tuple không thấy record; logging config có sampling và filter.

**Lời giải:** thiếu sampled record là **false negative có thể xảy ra**, không chứng minh gói chưa tới. Xem sampling rate/logging scope/aggregation, app and PCAP evidence; tránh tính packet-loss rate từ những records sampled.

### Tình huống J — Azure flow log query sai bảng

**Dữ kiện:** Operator áp một truy vấn Kusto dùng bảng của thế hệ NSG flow logs cũ vào deployment virtual network flow logs mới; query trả zero rows.

**Lời giải:** cần xem **loại flow log, schema, ingest table và field names thực**. Zero rows có thể do sai query, không phải no traffic. Không cấu hình lại NSG hoặc mở inbound vì query cũ không chạy.

### Tình huống K — PCAP thiếu packets do collector overload

**Dữ kiện:** Mirror collector báo dropped packets, chỉ lưu một SYN nhưng backend app log cùng request ID có HTTP 200.

**Lời giải:** mirror copy có thể bị mất trong delivery/collector path dù production flow thành công. Kiểm tra mirror health, BPF filter, snaplen, CPU/memory/bandwidth; không coi gap trong pcap là WAN packet loss.

### Tình huống L — Bad checksum trong host capture

**Dữ kiện:** `tcpdump` trên client vNIC thấy vài outbound packets “incorrect checksum”, nhưng backend đã nhận và trả HTTP 200.

**Lời giải:** nghi checksum offload ở NIC/virtual interface; chưa chứng minh gói trên dây bị hỏng. Không tắt offload trong production chỉ để làm capture hiển thị hợp ý.

### Tình huống M — Cùng một request tạo hai TCP flows qua proxy

**Dữ kiện:** Client→L7 LB:443 thành công; LB→backend:8443 timeout. Backend flow log source là LB private IP, không có client public IP.

**Lời giải:** đó là **hai TCP connections độc lập**. Phải ghép LB request/trace ID, target health, backend route/ACL/listener, không dùng source port của client để tìm backend connection.

### Tình huống N — IPv4 không có log nhưng IPv6 timeout

**Dữ kiện:** Hostname có A và AAAA. Flow query chỉ lọc IPv4 `10.0.2.20`; app đã chọn IPv6 remote address và timeout.

**Lời giải:** xác định **actual remote IP/address family** từ app/TCP socket, query IPv6 logging và IPv6 routes/ACL. Không kết luận “không có traffic” khi chỉ nhìn một address family.

### Tình huống O — HTTP/3/QUIC dùng UDP, không có SYN

**Dữ kiện:** Browser dùng HTTP/3 QUIC UDP/443, flow log protocol 17 ACCEPT; operator lọc TCP SYN trong pcap và không thấy.

**Lời giải:** QUIC không dùng TCP SYN/SYN-ACK. Cần kiểm tra UDP request/reply, QUIC transport logs/version/path validation và TLS-over-QUIC, thay vì tăng TCP timeout.

### Tình huống P — MTU black hole sau TLS ClientHello

**Dữ kiện:** TCP connect thành công; vài packets TLS lớn bị retransmit, client timeout. Flow logs có ACCEPT/bytes cả hai phía, không thấy HTTP response.

**Lời giải:** nghi PMTU/fragmentation/ICMP Packet Too Big bị chặn ở một đường, nhưng chưa chứng minh. Cần capture packet sizes, IPv4 DF/IPv6 PMTUD, ICMP và tunnel MTU ở hai đầu; không tự giảm toàn VPC MTU hoặc tắt PMTUD.


## 20. Hai mươi bài tập tự đánh giá có đáp án

### Bài 1 — ACCEPT có nghĩa TCP đã connect?

Flow log có `ACCEPT` cho TCP/443 nhưng client connect timeout. Handshake đã hoàn tất chưa?

**Đáp án:** chưa thể kết luận. ACCEPT là kết quả logging/policy ở một phạm vi, không phải TCP ACK; cần SYN/SYN-ACK/ACK trong PCAP hoặc socket evidence.

### Bài 2 — Packet counts và HTTP requests

Flow record có `packets=20`. Có đúng 20 HTTP requests không?

**Đáp án:** không. Counts là packets được record/aggregate; một HTTP request có nhiều packets, một TCP connection có thể chứa nhiều requests.

### Bài 3 — Start/end trong record

Flow record bắt đầu 02:10:00 và kết thúc 02:11:00. Có chắc packet đầu đã đi đúng 02:10:00 không?

**Đáp án:** không. Đó là timestamp/window theo semantics provider, không phải timeline từng packet. Cần PCAP để xem packet timestamps.

### Bài 4 — REJECT có phải TCP RST?

Flow log ghi REJECT, client pcap có RST. Đây là cùng một mã giao thức?

**Đáp án:** không. REJECT là disposition theo cloud logging; TCP RST là packet flag. Phải đối chiếu point, tuple, NAT, hướng và RST origin.

### Bài 5 — Không có flow record

Client PCAP thấy SYN nhưng cloud query không thấy flow record. Có bằng chứng SYN chưa rời máy không?

**Đáp án:** không. Logging có thể sai scope, sampled, filtered, delayed, skipped, hoặc query sai tuple/IP family/time.

### Bài 6 — Chưa thấy SYN-ACK tại client

Client capture có SYN retransmissions nhưng không thấy SYN-ACK. Đã chứng minh router cloud drop chưa?

**Đáp án:** chưa. Cần backend ingress/reply evidence, route/ACL/NAT mapping và capture quality, không chỉ một phía.

### Bài 7 — Packet mirror bị drop

Mirror collector báo dropped packets, backend app log có HTTP 200. Có thể gọi mirror loss là WAN loss?

**Đáp án:** không. Mirror delivery/capture copy có thể mất mà production traffic vẫn thông; kiểm tra collector health.

### Bài 8 — Chênh lệch packet counts

Source record ghi 100 packets, destination ghi 85. Packet loss 15%?

**Đáp án:** chưa thể nói. Aggregation windows, sampling, directions, NAT, ACK/retransmission và log coverage chưa đồng nhất.

### Bài 9 — tcp-flags bitmask

Một flow record có bitmask tổng SYN/FIN. Có biết packet nào đến trước và ACK đã nhận không?

**Đáp án:** không. Bitmask tổng hợp không cho thứ tự, RTT hoặc kết quả handshake; cần packet-level trace.

### Bài 10 — NAT thay source

Client dùng `10.0.1.10:51520`, backend thấy `10.0.3.15:39010`. Ghép flow thế nào?

**Đáp án:** cần pre/post NAT tuples, translation mapping, protocol, timestamp và proxy/LB/backend logs.

### Bài 11 — L7 proxy tạo mấy TCP connections?

Client→LB:443 thành công, LB→backend:8443 fail. Có thể so cùng TCP sequence numbers qua LB?

**Đáp án:** thường không. L7 LB/proxy mở hai connections độc lập; ghép request/trace IDs và timeline.

### Bài 12 — Packet bị chặn trước guest NIC

Cloud ingress policy drop trước khi VM guest nhận. `tcpdump` trong guest có bắt buộc thấy packet đó?

**Đáp án:** không. Capture chỉ thấy traffic tại điểm đo; dùng flow policy/telemetry ở upstream.

### Bài 13 — Bad checksum

Host capture báo bad checksum outbound nhưng server trả 200. Đã chứng minh gói lỗi trên wire?

**Đáp án:** chưa. NIC checksum offload có thể tạo artifact; đối chiếu receiver/capture point, không tắt offload tùy tiện.

### Bài 14 — QUIC UDP/443

Browser dùng HTTP/3 nhưng operator lọc TCP SYN, không thấy packet. Bằng chứng mạng chết?

**Đáp án:** không. QUIC dùng UDP; lọc đúng UDP/443, xem QUIC/app logs và return traffic.

### Bài 15 — HTTPS certificate mismatch

PCAP cho TCP handshake thành công, cURL báo certificate mismatch. Layer nào cần điều tra?

**Đáp án:** TLS SNI/certificate SAN/chain/trust, endpoint virtual host; không tự sửa routing/firewall.

### Bài 16 — MTU black hole

SYN/SYN-ACK tốt nhưng TLS payload lớn treo. Hướng đo?

**Đáp án:** TCP retransmission/packet lengths, IPv4 DF, ICMP Fragmentation Needed hoặc IPv6 Packet Too Big, tunnel MTU và capture hai đầu.

### Bài 17 — Query Azure sai generation

Một query NSG-flow-log cũ chạy trên virtual network flow-log schema mới trả zero rows. Có chứng minh no traffic?

**Đáp án:** không. Kiểm tra đúng loại log, table, fields và ingestion pipeline của deployment.

### Bài 18 — GCP sampled logs

App backend thấy request nhưng sampled VPC Flow Logs không có flow tương ứng. Mâu thuẫn?

**Đáp án:** không. Sampling/filter/aggregation và delivery coverage có thể khiến flow không xuất hiện.

### Bài 19 — Source ACCEPT, backend REJECT

Source egress flow ACCEPT, backend ingress flow REJECT sau khi ghép NAT. Có trái logic?

**Đáp án:** không. Hai policies ở hai chặng có thể cho phép tại nguồn nhưng chặn ở đích.

### Bài 20 — Bước ít tác động

Đồng nghiệp muốn mở tất cả SG ingress để thử vì flow log ACCEPT nhưng app timeout. Nên làm gì trước?

**Đáp án:** kiểm tra 5-tuple thật, flow scope, backend listener/policy/route chiều về và capture ngắn có quyền. Thay SG chỉ sau bằng chứng, phê duyệt, canary và rollback.


## 21. Bài thực hành tổng hợp: ghép ba lớp bằng chứng

Giả sử incident trên cloud có các thông tin:

~~~text
App: client-vm -> api.example.test:443
Source: 10.0.1.10
Target backend theo cấu hình: 10.0.2.20:443
Client symptom: connect timeout sau 7 giây
Flow log source: ACCEPT cho 10.0.1.10:51520 -> 10.0.2.20:443
Client PCAP: SYN 02:10:01Z, retransmissions 02:10:02Z và 02:10:04Z
Backend capture: chưa thu
Backend flow logging: chưa xác minh
Route/ACL: có policy cấu hình, chưa biết rule match thật
~~~

### 21.1. Bảng quan sát và suy luận

| ID | Loại | Dữ kiện | Chứng minh gì? | Chưa chứng minh |
| --- | --- | --- | --- | --- |
| O1 | Application | Timeout sau ~7 giây | Client không hoàn thành connect trong budget | Hop drop |
| O2 | Flow record | ACCEPT tại interface nguồn | Logging service ghi accepted flow ở scope đó | Backend nhận SYN |
| O3 | PCAP | SYN và retransmissions tại source | TCP connection được thử ở điểm capture | SYN-ACK không tồn tại trên mọi đường |
| C1 | Config | Route tới subnet backend tồn tại | Route được cấu hình | Packet đã forward thành công |
| H1 | Giả thuyết | Guest firewall ở backend chặn | Cần kiểm tra | Chưa có backend evidence |
| H2 | Giả thuyết | Return ACL/NAT state sai | Cần kiểm tra | Chưa có reply capture |

### 21.2. Phép đo phân biệt quan trọng tiếp theo

Một **capture ingress ngắn tại đúng backend** trong cùng cửa sổ với TCP probe an toàn có thể chia nhỏ nguyên nhân:

- **Không có SYN, capture khỏe:** điều tra route/NAT/LB/firewall trước backend, nhưng phải chắc endpoint/backend IP đã chọn.
- **Có SYN, không có SYN-ACK:** kiểm tra listener, guest firewall, kernel TCP behavior hoặc capture chiều egress.
- **Có SYN rồi RST:** kiểm tra nơi phát RST, port/process và active rejection.
- **Có SYN và SYN-ACK rời backend:** kiểm tra reply route, stateful firewall/NAT, subnet ACL và client capture.
- **Có đủ handshake nhưng app vẫn báo lỗi:** xác minh đúng attempt/4-tuple; nếu cùng flow đã established thì chuyển sang TLS/HTTP hoặc timeout ở giai đoạn khác.

**Lưu ý:** một điểm capture thiếu gói hoặc có sai NAT filter không đủ để xác định “backend không nhận SYN”.

### 21.3. Ví dụ báo cáo đạt yêu cầu

> Lúc 02:10:00–02:10:10 UTC, client-vm không hoàn tất TCP connect tới `10.0.2.20:443`. Flow log tại interface nguồn ghi ACCEPT theo 5-tuple liên quan; PCAP tại client thấy SYN và retransmissions, chưa quan sát SYN-ACK. Hiện có bằng chứng client đã thử kết nối và nguồn được ghi accepted trong scope logging; **chưa chứng minh packet đã đến backend hay chặng nào bị drop**. Phép kiểm kế tiếp là xác minh backend thực và ghi ingress/reply packet evidence, đồng thời đọc policy/route chiều về. Chưa thay SG/NACL hoặc NAT configuration.

## 22. Mẫu biên bản điều tra flow log và packet capture

~~~text
Incident ID / owner / người quan sát:
Thời gian UTC, cửa sổ lỗi và request ID:
Ứng dụng, URL/hostname, TCP/UDP, port, lỗi nguyên văn:
DNS A/AAAA, actual remote IP từ socket/app:
Source instance/VM/Pod, PodIP/NIC/source ephemeral port:
Destination VIP/NAT/LB/proxy/backend IP:port:
Sơ đồ chiều đi và chiều reply, routes và policy boundaries:
Cloud provider, account/project/subscription và region:
Flow log product/version/schema và logging scope:
Log destination/table, retention, query filter/time window:
Aggregation interval, sampling, status/delivery latency:
Interface ID, direction, action/verdict, packets, bytes:
Flow start/end time và ingestion timestamp:
Flow 5-tuple trước/sau NAT, translation log nếu có:
Flow chiều reply và các tài nguyên chưa có telemetry:
Capture tại guest/vNIC/mirror/collector, đúng interface/namespace:
Capture duration, snaplen, BPF filter, tcpdump version:
Capture dropped counters, mirror delivery/encapsulation:
TCP SYN/SYN-ACK/ACK/RST/FIN, sequence/timestamps:
TLS/QUIC/HTTP/gRPC outcome, app/LB/backend logs:
Guest firewall, listener, cloud policy/rule evidence:
Clock skew giữa app, cloud logs và pcap:
Observed O1/O2/O3, Configured C1/C2, Hypothesis H1/H2:
Phép đo nhỏ kế tiếp có thể bác bỏ H1/H2:
Phạm vi và tác động bảo mật/chi phí của việc thu log/capture:
Nếu thay đổi: owner, approval, baseline, canary, rollback:
Kết luận có điều kiện và điều chưa chứng minh:
~~~

### 22.1. Evidence of absence cần coverage đáng tin

Nói “không có record” chỉ có ý nghĩa mạnh hơn khi xác minh logging đúng scope, direction, address family, aggregation, sampling, filtering, exporter, delivery và retained time. Nói “không có packet” chỉ có ý nghĩa mạnh hơn khi capture đúng interface/namespace, filter, duration và collector khỏe. **Không tự biến absence ở sensor thành absence trên toàn network.**

## 23. Checklist an toàn trước khi đo và kết luận

- [ ] Đã ghi triệu chứng nguyên văn, UTC, ứng dụng, hostname, actual 5-tuple.
- [ ] Đã phân biệt DNS A/AAAA với socket destination thực.
- [ ] Đã xác định IPv4/IPv6 và TCP/UDP/QUIC.
- [ ] Đã vẽ nguồn, vNIC, routes, SG/NSG/ACL, NAT, LB, proxy, backend.
- [ ] Đã vẽ cả **chiều đi và chiều reply** và các điểm translation.
- [ ] Đã biết product/schema/region và phạm vi bật flow logs.
- [ ] Đã kiểm tra sampling, aggregation, action filter, exporter status và latency.
- [ ] Không coi ACCEPT/ALLOW là TCP ACK, TCP established hay HTTP 200.
- [ ] Không coi REJECT là TCP RST hoặc tên rule chính xác.
- [ ] Đã ghép pre/post NAT tuple và public/private LB ports.
- [ ] Không so sequence numbers qua hai L7 proxy connections độc lập.
- [ ] Đã query cả chiều reply và đủ time window cho aggregation/delivery.
- [ ] Không coi zero rows từ sai table/filters là no traffic.
- [ ] Không tính packet loss trực tiếp từ two unaligned flow-log counters.
- [ ] Đã chọn đúng PCAP interface/namespace/tap point và protocol.
- [ ] Đã giới hạn duration, packets, snaplen, BPF; không capture rộng vô hạn.
- [ ] Đã kiểm tra packet capture/mirror drops và tunnel encapsulation.
- [ ] Đã xét NIC checksum/segmentation offload khi đọc capture.
- [ ] Đã phân biệt TCP SYN/SYN-ACK/RST/FIN với TLS/HTTP error.
- [ ] Đã xét ICMP/PMTU khi handshake nhỏ OK nhưng payload lớn fail.
- [ ] Không dùng TCP SYN filter để debug QUIC UDP/443.
- [ ] Không suy network packet drop khi collector/mirror có mất gói.
- [ ] Đã kiểm tra backend listener, LB target health và guest firewall khi cần.
- [ ] Đã giữ bí mật IP topology, flow logs, PCAP payload, credentials.
- [ ] Đã cân nhắc chi phí logging, retention và overhead capture.
- [ ] Không tự mở mọi firewall ports, reset NAT/conntrack hoặc chỉnh routes.
- [ ] Báo cáo tách **observed/configured/hypothesis** và giới hạn sensor.
- [ ] Nếu cần thay đổi, có owner, approval, baseline, canary và rollback.

## 24. Nhận diện false negative, false positive và kết luận

Phân tích đúng không đòi mọi nguồn dữ liệu phải “nói cùng một câu”: flow log, PCAP, cloud policy configuration và application log có **đơn vị, thời gian và vị trí quan sát khác nhau**. Hai ví dụ sau là lời nhắc cuối trước khi đưa ra nhận định chắc chắn.


### 24.1. Một false negative tại từng nguồn

- Flow log false negative: **không bật log trên backend ENI hoặc filter chỉ lấy REJECT**.
- PCAP false negative: **capture eth0 trong VM nhưng traffic ứng dụng ra eth1**.

Cả hai có thể khiến người điều tra viết sai “không có packet”. Kết luận chuẩn là “không có **record/packet được quan sát tại phạm vi và khoảng thời gian đã định**, với các giới hạn hiện có”.

### 24.2. Một false positive về “TCP đã khỏe”

- Flow log ACCEPT + packet counts.
- PCAP client SYN/SYN-ACK/ACK.
- Proxy log HTTP 503.

**Kết luận bài học:** Flow log cho biết các flow được nhà cung cấp ghi nhận theo logging scope, aggregation, sampling, thời gian, 5-tuple và action; nó không chứng minh từng packet đã tới backend hoặc HTTP thành công. PCAP có thể xác nhận TCP SYN/SYN-ACK/ACK, RST, retransmission và timing tại đúng capture point, nhưng thiếu packet còn có thể do filter, interface, mirroring hoặc collector drops. Ngay cả khi TCP handshake đã hoàn tất tại điểm đo, HTTP 503 vẫn có thể do proxy hoặc ứng dụng. Cần ghép pre/post NAT tuples, flow log và PCAP hai chiều, UTC, route/ACL/LB và application logs để khoanh vùng lỗi có kiểm chứng, không thay đổi cloud networking theo phỏng đoán.


