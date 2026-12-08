# Đọc flow log để xác định luồng được ghi nhận cho phép hoặc từ chối

Một máy ứng dụng trên cloud gọi dịch vụ cơ sở dữ liệu qua TCP/5432 và liên tục bị timeout. Bảng định tuyến trông đúng, security group của database đã cho phép TCP/5432 từ subnet ứng dụng, nhưng hệ thống giám sát chỉ thấy **flow log action=ACCEPT**. Có phải mạng chắc chắn thông và ứng dụng database bị lỗi? Không nhất thiết: bản ghi ACCEPT mô tả **quyết định/quan sát tại một lớp và điểm thu thập cụ thể**, không chứng minh phản hồi quay về, TCP handshake hoàn tất hay ứng dụng chấp nhận kết nối.

Ngược lại, nếu một bản ghi có **REJECT/DENY**, ta cũng chưa thể chỉ đích danh security group, network ACL, firewall hay policy nào đã chặn nếu không biết **loại log, ý nghĩa trường action, vị trí quan sát, hướng, thời gian, địa chỉ trước/sau NAT và quy tắc tương ứng**. Một yêu cầu HTTP thành công từ nguồn khác không tự bác bỏ log REJECT của luồng đang lỗi.

Bài thuộc chương **Mạng đám mây** trong module **NETWORK_TROUBLESHOOTING**. Mục đích là rèn quy trình chẩn đoán từ triệu chứng và phạm vi ảnh hưởng qua DNS, IP/routing, TCP/UDP, TLS và HTTP. Người học sẽ dùng **flow log, cấu hình mạng chỉ đọc, counters, packet capture và ứng dụng log** để tìm điểm bất thường; **không thay route, security group, ACL, firewall hay NAT theo phỏng đoán**.

> **Giả lập và quyền truy cập:** Các IP `10.20.1.10`, `10.30.2.25`, `192.0.2.10`, `198.51.100.20`, `203.0.113.50` và tên `db.lab.test` là dữ liệu minh họa, không phải địa chỉ cần truy cập. Mẫu log/câu truy vấn trong bài là ví dụ học tập, không được nhận là kết quả đã thu từ hạ tầng thật. Chỉ đọc log/config của tài khoản, subscription, project, VPC/VNet, network interface và thời gian được phân quyền; flow logs có thể tiết lộ topology, IP nội bộ và metadata nhạy cảm. Tránh xuất bản log thô, thay policy hoặc chủ động tạo tải lưu lượng để test ngoài phạm vi được duyệt.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích **flow log** khác **packet capture (PCAP)**, **firewall rule log**, **load balancer access log** và **application access log** như thế nào.
2. Đọc một bản ghi theo **thời điểm, nguồn/đích, port, protocol, network interface/attachment, direction, action và trạng thái log**; không đảo chiều luồng.
3. Phân biệt ý nghĩa của **ACCEPT/ALLOW**, **REJECT/DENY**, **NODATA/SKIPDATA** hoặc **không có bản ghi** với kết quả end-to-end.
4. Dùng **5-tuple**, thời gian, mạng, IP family và hướng để ghép đúng flow, không coi source port tạm thời là service port.
5. Hiểu tác động của **stateful security group**, **stateless network ACL**, firewall, route, NAT gateway, load balancer, transit gateway, VPC peering/private endpoint và return path.
6. Đọc các trường phổ biến của **AWS VPC Flow Logs**, hiểu khác biệt với **Azure network flow logs** và **Google Cloud VPC Flow Logs / firewall rules logging** mà không ép chúng về cùng schema.
7. Tạo **bảng bằng chứng đa điểm**: client ENI/NIC, NAT/firewall/LB, server ENI/NIC, TCP probe, DNS, TLS/HTTP và log ứng dụng.
8. Sử dụng truy vấn log an toàn, có giới hạn phạm vi, phát hiện flow phù hợp với sự cố và tránh kết luận dựa vào một record tổng hợp.
9. Viết báo cáo phân biệt **đã ghi nhận được phép/bị từ chối**, **chưa xác định** và **đã chứng minh chặn ở policy cụ thể**.
10. Đề xuất bước khắc phục/hậu kiểm được phê duyệt, đồng thời bảo vệ quyền truy cập và dữ liệu log.

## 2. Flow log trả lời câu hỏi nào?

### 2.1. Bản chất của một flow record

Flow log thường mô tả metadata mạng **được ghi nhận tại một điểm thu thập** theo khoảng thời gian, nhóm các packet/connection có những thuộc tính chung. Một record có thể chứa source/destination IP, source/destination port, protocol, timestamps, packet/byte counts, ingress/egress direction và trường quyết định như ACCEPT/REJECT tùy nhà cung cấp.

```text
Client 10.20.1.10:49152                     Server 10.30.2.25:5432
         |                                                 |
         | TCP SYN  -------------------------------------> |
         |                                Cloud policy / dataplane
         | <--------------------------------- SYN-ACK ?    |
         |                                                 |
         +---------- Flow logs at selected interfaces -----+

Flow record != packet timeline != proof of TCP handshake
```

Không phải mọi sản phẩm được gọi “flow log” đều ghi **mọi packet** hay lưu quyết định ALLOW/DENY. Có dịch vụ **lấy mẫu**, **gộp**, **chỉ ghi những loại traffic nhất định**, hoặc chỉ ghi những luồng đã qua một giai đoạn nào đó. Cần xác định **nguồn log và phiên bản schema** trước khi đọc field.

### 2.2. Flow log khác các nguồn bằng chứng khác

| Nguồn | Cho biết tốt nhất | Không chứng minh trực tiếp |
|---|---|---|
| **Cloud VPC/VNet flow log** | 5-tuple hoặc metadata, hướng, lượng traffic, action khi schema hỗ trợ | Chính xác từng SYN/ACK, payload TLS/HTTP, tất cả packet |
| **Firewall / rule decision log** | Rule/policy matched, allow/deny tại firewall | Toàn bộ ứng dụng đã trả lời, policy khác có chặn tiếp hay không |
| **Packet capture** | Packet/flags/timing nhìn thấy tại một điểm, TCP handshake và retransmission | Policy nào đã quyết định chặn nếu không có rule trace |
| **Load balancer access/connection log** | Client→frontend, backend target, status/latency tùy sản phẩm | Đường client→LB phía trước và dữ liệu toàn cloud |
| **Proxy/gateway log** | TLS termination, HTTP route/status, upstream failure | Từng hop dưới IP nếu chưa quan sát |
| **DNS query log** | Tên được hỏi/trả, resolver/source theo cấu hình | DNS resolution tốt đồng nghĩa TCP được phép |
| **Application log** | Connection được accept, request ID, auth/DB failures | Packet bị chặn trước server process |
| **Route/policy config** | Những tuyến/rule *được cấu hình* | Rule đã thực thi trên đúng packet ở thời điểm lỗi |

Phương pháp hiệu quả là dùng flow log để **thu hẹp vị trí và hướng**, sau đó đối chiếu rule/firewall log, packet capture hoặc TCP/application log để chứng minh nguyên nhân.

### 2.3. Giới hạn của “không thấy log”

Không có record cho TCP/5432 trong thời gian cần xem **không tự nói rằng packet không tồn tại**. Có thể logging chưa được bật đúng subnet/NIC/VPC, log chưa đến đích, event bị sampling, filtering, skipped do năng lực thu thập, schema khác, lệch thời gian, route chọn interface khác hoặc packet bị chặn trước điểm quan sát. Vì vậy trước khi kết luận từ sự vắng mặt, kiểm **logging scope → ingestion status → query filter → sampling/aggregation → capture point**.

## 3. Ba mức kết luận khi đọc ACTION

### 3.1. ACCEPT/ALLOW: quyết định tại điểm ghi log

Một record ghi ACCEPT/ALLOW, theo semantics của chính loại log đó, thường nghĩa lưu lượng được hệ thống liên quan **chấp nhận cho đi qua chính điểm kiểm soát được ghi**. Nó **không bảo đảm**:

- Có route hợp lệ tới đích cuối hoặc reply quay về theo return path.
- TCP three-way handshake hoàn tất; server có thể không listen hoặc gửi RST.
- Backend nhận được packet sau NAT, LB, transit firewall hay policy ở chặng khác.
- TLS certificate/SNI/cipher hoặc mTLS identity hợp lệ.
- HTTP status là 200; HTTP 401/403/404/500 vẫn có thể xảy ra dù IP flow được cho phép.
- Ứng dụng backend không bị nghẽn, timeout, crash hoặc giới hạn kết nối.

**Câu viết chuẩn:** “Log tại ENI của client ghi nhận flow `10.20.1.10:49152 → 10.30.2.25:5432/TCP` là ACCEPT trong cửa sổ T.” Không viết “kết nối database thành công” nếu chưa có SYN-ACK/application evidence.

### 3.2. REJECT/DENY: bị từ chối tại lớp nào?

Một record ghi REJECT/DENY ở sản phẩm có hỗ trợ action thường nghĩa có lưu lượng **không được chính sách/tầng mạng đó chấp nhận**. Nhưng field đó **chưa đủ** để nói security group hay NACL nào là thủ phạm, nhất là khi một interface có nhiều cơ chế lọc hoặc cloud provider không ghi rule ID trong record.

- Nếu firewall rule log **có rule ID/priority và action DENY**, có thể khoanh rule cụ thể khi 5-tuple/time/interface thực sự khớp.
- Nếu AWS VPC Flow Logs action REJECT, cần đối chiếu **security groups và network ACLs** (và các cơ chế liên quan theo tài liệu triển khai) tại giao diện và thời điểm; bản ghi cơ bản **không đưa trực tiếp “rule SG-123 chặn”**.
- Nếu Google Cloud VPC Flow Logs ghi một flow và một log firewall **DENY** ở điểm khác, phải phân biệt **hai sản phẩm log**, không coi trường `action` là cùng schema.
- Nếu flow log báo DENY ở chiều reply hoặc ở middlebox, nguyên nhân có thể là return-path policy/state, không phải inbound rule ở server.

**Câu viết chuẩn:** “Firewall log tại boundary B ghi quyết định DENY cho đúng luồng và ghi rule R.” Nếu chỉ có VPC REJECT, viết “luồng bị ghi nhận từ chối ở điểm quan sát; rule cụ thể chưa được xác nhận”.

### 3.3. NODATA, SKIPDATA và khoảng trống dữ liệu

Một số định dạng, đặc biệt AWS VPC Flow Logs, có `log-status` như:

| Giá trị AWS điển hình | Ý nghĩa khái quát | Hành động hợp lý |
|---|---|---|
| `OK` | Record được tạo trong điều kiện có dữ liệu được capture | Đọc 5-tuple/action đúng schema |
| `NODATA` | Không có traffic network được capture trong cửa sổ đó | Không xem là DENY |
| `SKIPDATA` | Một số record không được ghi do giới hạn/điều kiện hệ thống | Xem là **thiếu quan sát**, không xem là ACCEPT |
| Không có dòng/log | Có thể là không traffic hoặc vấn đề logging/sampling/scope/ingestion | Kiểm pipeline và đối chứng |

Tên/trường/ý nghĩa của các status trên là **đặc thù AWS VPC Flow Logs**, không áp lên mọi loại log Azure/GCP. Khi thiếu dữ liệu hoặc sampling cao, báo mức tin cậy thấp và thu nguồn bằng chứng khác trước khi quyết định thay policy.

## 4. Dùng 5-tuple: tìm đúng luồng thay vì trùng một IP

### 4.1. Một flow thường được nhận diện bằng

```text
5-tuple = (source IP, destination IP, source port,
           destination port, IP protocol)

Ví dụ request:
  10.20.1.10 : 49152  -> 10.30.2.25 : 5432  TCP

Ví dụ reverse response:
  10.30.2.25 : 5432   -> 10.20.1.10 : 49152 TCP
```

Một client mở nhiều TCP connections sẽ có nhiều **ephemeral source ports**; retry có thể đổi source port, source NIC hoặc destination backend. Nếu chỉ tìm `dstaddr=10.30.2.25`, bạn có thể gom traffic của hàng chục ứng dụng, môi trường hoặc giao thức khác nhau.

### 4.2. Source port tạm thời khác service destination port

Trong phần lớn TCP client→server:

- **Source port**: tạm thời do hệ điều hành client chọn, ví dụ 49152.
- **Destination port**: cổng listener dịch vụ, ví dụ 5432 cho PostgreSQL, 443 cho HTTPS.
- Response thường đảo ngược: source=5432, destination=49152.
- **NAT** có thể đổi source IP và/hoặc source port; **LB** có thể mở connection mới tới backend với một 5-tuple khác.

Không lọc `srcport=5432` rồi tưởng đó là connection request từ client; phần lớn nó là **response từ server** hoặc traffic đặc biệt, tùy vị trí log.

### 4.3. Protocol là số, không phải tên service

| IP protocol number | Giao thức | Ý nghĩa khi lọc |
|---:|---|---|
| 6 | TCP | Đọc src/dst ports, có thể có TCP flags |
| 17 | UDP | Có ports, không có SYN/ACK |
| 1 | ICMPv4 | Không có TCP/UDP port đúng nghĩa |
| 58 | ICMPv6 | Không có TCP/UDP port đúng nghĩa |

Schema log có thể dùng ký hiệu/protocol khác và không ghi meaningful port cho ICMP. `-`/null cho port trong mẫu AWS không tự là lỗi. Đừng áp “TCP handshake thất bại” cho UDP/QUIC hoặc ICMP. Khi traffic là IPv6, dùng source/destination address theo đúng family; lọc địa chỉ IPv4 sẽ bỏ các flow IPv6.

## 5. Thời gian và hướng: hai trường quyết định tính đúng của kết luận

### 5.1. Flow log có thể gộp trong một cửa sổ

AWS VPC Flow Logs điển hình có `start` và `end` dạng **Unix epoch seconds** cho thời điểm đầu/cuối trong khoảng capture; chúng không nhất thiết là thời gian chính xác của **một SYN**, và delivery/aggregation có độ trễ. Azure/GCP có window/aggregation/sampling riêng.

```text
App incident: 2026-12-08 10:01:23 +07
UTC:          2026-12-08 03:01:23 Z
Query range:  03:00:00Z .. 03:05:00Z (ví dụ có độ đệm)
Flow record start/end: có thể bao gồm cả trước/sau thời điểm incident
Ingestion timestamp: có thể muộn hơn event time
```

Khi ghép log, ghi **event time, query timezone, ingestion time, aggregation interval và clock skew**. Một bản ghi có `end` muộn hơn request timeout không chứng minh toàn bộ thời gian đó connection luôn thành công.

### 5.2. Ingress/egress phải gắn với chính điểm ghi log

`ingress` tại server NIC là packet **đi vào server NIC**; `egress` tại client NIC là packet **đi ra client NIC**. Nhưng với NAT gateway/firewall, direction tại đó có thể không trùng khái niệm “Internet upload/download” của ứng dụng. Hướng traffic còn bị đổi ở LB frontend/backend và SNAT/DNAT.

| Điểm đo | Chiều request client→server | Chiều reply server→client |
|---|---|---|
| Client NIC | Egress | Ingress |
| Server NIC | Ingress | Egress |
| NAT gateway/translated hop | Theo định nghĩa interface/attachment của sản phẩm | Theo definition tại đúng attachment |
| LB frontend | Client→LB | LB→client |
| LB backend | LB→target (tuple có thể khác) | Target→LB |

Không chỉ nhìn `flow-direction=egress` rồi nói đây là response; phải ghép **interface ID, source/destination IP và ứng dụng nào ở phía nào**.

## 6. AWS VPC Flow Logs: đọc một record chuẩn từng cột

### 6.1. Bản ghi theo định dạng mặc định version 2

Một record văn bản điển hình (toàn bộ giá trị giả lập):

```text
2 111122223333 eni-0abc1234 10.20.1.10 10.30.2.25 49152 5432 6 5 320 1765162800 1765162860 ACCEPT OK
```

Các field trong **default VPC Flow Logs format** có thứ tự:

```text
version account-id interface-id srcaddr dstaddr srcport dstport
protocol packets bytes start end action log-status
```

| Trường AWS | Giá trị ví dụ | Cách hiểu đúng |
|---|---|---|
| `version` | `2` | Version record format; custom format có thể có các field khác |
| `account-id` | `111122223333` | Tài khoản liên quan; không phải tenant ID của app |
| `interface-id` | `eni-0abc1234` | ENI được thu log; phải đối chiếu vai trò client/server/NAT |
| `srcaddr` | `10.20.1.10` | Địa chỉ nguồn quan sát theo semantics field |
| `dstaddr` | `10.30.2.25` | Địa chỉ đích quan sát theo semantics field |
| `srcport` | `49152` | TCP source port tạm thời trong ví dụ |
| `dstport` | `5432` | Cổng dịch vụ đích |
| `protocol` | `6` | TCP |
| `packets` | `5` | Packet count được gộp trong record |
| `bytes` | `320` | Byte count ở cấp record, không là HTTP payload size |
| `start`/`end` | Unix epoch seconds | Cửa sổ ghi nhận, không phải TCP SYN time chính xác |
| `action` | `ACCEPT` | Lưu lượng được ghi nhận chấp nhận tại điểm AWS capture |
| `log-status` | `OK` | Dữ liệu record hợp lệ theo log pipeline |

**Không** copy IP/cổng/tài khoản ví dụ làm bộ lọc chạy trên tài khoản thật. Đặc biệt, `bytes=320` không nói database đã thực thi query hay TCP handshake thành công; muốn biết ứng dụng nhận query cần DB connection/application logs.

### 6.2. Hai chiều là hai quan sát logic

Một request tới DB và response có thể tạo các record được quan sát ở các ENI khác nhau:

```text
Client ENI (egress):
  src=10.20.1.10:49152 -> dst=10.30.2.25:5432, TCP, ACCEPT

Server ENI (ingress):
  src=10.20.1.10:49152 -> dst=10.30.2.25:5432, TCP, ACCEPT

Server ENI (egress, response):
  src=10.30.2.25:5432 -> dst=10.20.1.10:49152, TCP, ACCEPT

Client ENI (ingress, response):
  src=10.30.2.25:5432 -> dst=10.20.1.10:49152, TCP, ACCEPT
```

Đây là **sơ đồ kỳ vọng khi log capture/đường đi có thể quan sát**, không bảo đảm AWS sẽ tạo đúng bốn record 1:1: flow aggregation, log scope, capture intervals, packet path/NAT và schema có thể thay đổi. Chỉ một ACCEPT trên client egress chưa nói server ingress đã thấy SYN hoặc SYN-ACK có về.

### 6.3. Các field mở rộng nên cân nhắc trong custom format

AWS VPC Flow Logs có thể cho phép trường bổ sung:

| Field | Dùng để làm gì | Giới hạn |
|---|---|---|
| `vpc-id`, `subnet-id`, `instance-id` | Xác định tài nguyên/owner của ENI | Một ENI có thể thuộc NAT/LB/thiết bị chứ không là app VM |
| `region`, `az-id` | Xác định vùng/zone | Cùng IP private có thể lặp ở môi trường khác |
| `flow-direction` | Ingress/egress theo ENI log source | Không phải chiều client request một cách tuyệt đối |
| `tcp-flags` | Bitmask các TCP flags thấy trong cửa sổ | Không chứng minh ordering hay handshake success |
| `pkt-srcaddr`, `pkt-dstaddr` | Địa chỉ packet-level trước/sau các lớp xử lý ở một số đường | Không dùng như “original IP” phổ quát nếu chưa hiểu NAT semantics |
| `traffic-path` | Gợi ý đường egress tương ứng trong AWS | Mã giá trị có semantics theo provider/version |
| `sublocation-type`/`sublocation-id` | Ngữ cảnh hạ tầng đặc biệt nếu áp dụng | Nhiều record có thể không có |
| `pkt-src-aws-service`/`pkt-dst-aws-service` | Nhận diện dải IP dịch vụ AWS theo phân loại | Không thay thế DNS/SNI/endpoint kiểm thật |

**Quan trọng:** `-` trong custom field có thể nghĩa field không áp dụng/không có dữ liệu, không phải giá trị “unknown action” hoặc packet loss. Nếu dùng custom log format, **đọc schema của log group/table đang truy vấn**, không áp parser mặc định 14 cột.

### 6.4. Field action không chứa ID quy tắc bị chặn

Default AWS VPC Flow Logs `REJECT` có thể phản ánh việc traffic không được security group hoặc network ACL chấp nhận (hoặc những trường hợp packet không được chấp nhận theo semantics dịch vụ). Bản ghi không trực tiếp ghi chính xác **SG rule ID hay NACL entry number gây reject**. Phải kiểm **resource mapping, SG attached to ENI, NACL gắn subnet, cả direction, cả port và rule order** tại thời điểm đó. Không kết luận “NACL số 120” chỉ dựa vào field action=REJECT.

## 7. AWS `tcp-flags`: điều thấy được và điều không thấy được

### 7.1. Bitmask TCP flags theo aggregate

Các giá trị bit phổ biến của TCP flags trong field AWS:

| Flag | Bit value | Gợi ý khi có |
|---|---:|---|
| FIN | 1 | Có ít nhất một packet mang FIN được thể hiện |
| SYN | 2 | Có ít nhất một packet mang SYN |
| RST | 4 | Có ít nhất một packet mang RST |
| PSH | 8 | Có ít nhất một packet mang PSH |
| ACK | 16 | Có ít nhất một packet mang ACK |
| URG | 32 | Có ít nhất một packet mang URG |

Ví dụ `tcp-flags=18` có thể biểu diễn sự kết hợp `SYN (2)` và `ACK (16)` trong cửa sổ aggregate. **Nó không chứng minh “SYN-ACK đơn lẻ” theo thứ tự hay xác nhận three-way handshake**: record có thể gộp flags từ nhiều packets và không ghi chính xác packet count mỗi flag. Tùy AWS schema có các hạn chế riêng với một số control flags; đừng viết parser tùy tiện cho tất cả bits nếu chưa đối chiếu tài liệu sản phẩm.

### 7.2. Đối chứng không được thay thế bởi flag

```text
Ví dụ giả lập:
  Flow action = ACCEPT
  TCP flags = 2
  packets = 3
  src = client:49152, dst = server:5432

Có thể phù hợp:
  client gửi/retransmit SYN được chấp nhận tại ENI log source

CHƯA CHỨNG MINH:
  server nhận SYN
  server trả SYN-ACK
  client nhận SYN-ACK
  database process accept socket
```

Để phân biệt TCP timeout, đọc **reply flow reverse tuple** và/hoặc tcpdump hai phía. TCP RST có thể xuất hiện khi app không listen, active firewall reject, stale NAT state, LB target hoặc service policy; log RST không tự nói thủ phạm.

### 7.3. UDP không có SYN, nên tìm bằng chứng khác

Với UDP DNS/53 hoặc QUIC/443, không có bắt tay TCP SYN/ACK. ACCEPT ở một chiều và không có reply có thể do server không trả, policy ở chiều ngược, NAT timeout, application behavior hoặc sampling. Cần đối chiếu DNS query/response logs, QUIC/UDP application metrics, firewall/NAT state và packet captures phù hợp.

## 8. Stateful security group vs stateless network ACL

### 8.1. Stateful security group

Trong AWS VPC thông dụng, **security group (SG)** là stateful: khi một connection được cho phép theo quy tắc inbound/outbound phù hợp, **response traffic tương ứng** thường được cho phép nhờ connection tracking, không cần mở một ingress rule riêng cho mọi ephemeral reply port như NACL stateless. Tuy nhiên connection tracking có giới hạn, untracked flows theo điều kiện đặc biệt và những cơ chế khác trong dataplane; không coi “SG stateful” là bảo đảm mọi reply sẽ tới.

Ví dụ client SG cho outbound TCP/5432 tới DB SG và DB SG cho inbound TCP/5432 từ client SG. Sau đó return traffic qua SG có thể được stateful xử lý, nhưng **NACL, route, firewall thiết bị hoặc host OS** vẫn có thể chặn.

### 8.2. Network ACL stateless

AWS network ACL (NACL) áp ở subnet boundary, có rule theo direction và đánh số thứ tự; nó **không theo dõi trạng thái TCP** như SG. Một rule inbound cho TCP/5432 tới DB subnet có thể chấp nhận request, nhưng **outbound từ DB subnet tới client ephemeral destination port** bị deny; kết quả request một chiều có ACCEPT, response bị REJECT.

```text
Client 10.20.1.10:49152 -> DB 10.30.2.25:5432
  request: accepted into DB subnet

DB 10.30.2.25:5432 -> Client 10.20.1.10:49152
  response: denied by subnet egress ACL (nếu policy như ví dụ)

Client sees:
  TCP SYN retransmissions / connection timeout
```

**Không mở toàn bộ ephemeral range theo thói quen** mà chưa xác minh nguồn/đích, return port, các rule hiện hành và yêu cầu policy. NACL stateless là một giả thuyết khi thấy một chiều được phép và chiều reply bị từ chối, nhưng **phải có rule evidence** mới kết luận NACL cụ thể.

### 8.3. Bảng kiểm quy tắc ở từng phía

| Chặng | Lưu lượng mẫu | Security group | NACL |
|---|---|---|---|
| Client outbound | client:49152 → DB:5432 | Egress policy client | Outbound ACL subnet client |
| DB inbound | client:49152 → DB:5432 | Ingress DB SG | Inbound ACL subnet DB |
| DB outbound reply | DB:5432 → client:49152 | Stateful return path có thể cho phép | Outbound ACL subnet DB |
| Client inbound reply | DB:5432 → client:49152 | Stateful return path có thể cho phép | Inbound ACL subnet client |

Nếu route qua firewall appliance hoặc Transit Gateway, còn có policy/state table **ở giữa**. Đọc ingress/egress ở đúng resource và timestamp, vì security group/NACL có thể đã đổi sau khi sự cố xảy ra.

## 9. NAT gateway: original tuple và translated tuple không giống nhau

### 9.1. Outbound Internet qua SNAT

```text
Private client:
  10.20.1.10:49152 -> 198.51.100.20:443

After NAT gateway public egress:
  203.0.113.50:62001 -> 198.51.100.20:443

Reverse response:
  198.51.100.20:443 -> 203.0.113.50:62001
  NAT maps back to 10.20.1.10:49152
```

Đây là sơ đồ **một lần SNAT giả lập**; địa chỉ/port có thể khác theo cấu hình NAT, số IP, provider và connection state. Nếu chỉ tìm `srcaddr=10.20.1.10` trên log ở **sau** NAT, có thể không thấy vì IP/port đã thay. Cần biết **ENI/attachment trước và sau NAT**, field tương ứng hoặc NAT connection translation telemetry.

### 9.2. Hai câu hỏi hay bị nhập làm một

- “Client ENI egress ACCEPT đến destination 443” → không chứng minh NAT gateway có còn translation capacity hay Internet return path hoạt động.
- “NAT gateway bytes tăng” → không chứng minh một flow cụ thể thành công; nhiều clients chia sẻ NAT.
- “Internet server log có source public IP của NAT” → không xác định client private IP duy nhất nếu không có mapping/timestamp/ports.
- “Destination 443 ACCEPT” → không chứng minh TLS handshake/certificate tốt.

Khi lượng kết nối lớn, còn phải xem **port allocation/SNAT exhaustion, NAT idle timeout, connection table, asymmetric routes và return packet**, không quy tất cả lỗi lúc tải cao thành SG deny.

### 9.3. Private endpoint, peering và transit

Một FQDN của dịch vụ cloud có thể phân giải thành **private endpoint IP** trong VPC/VNet thay vì IP public. Traffic đi qua peering, transit gateway, hybrid VPN/Direct Connect/ExpressRoute hoặc private link có thể tạo **nhiều điểm log** và dùng các policy khác nhau. Một ACCEPT tại source NIC không bảo đảm policy ở transit appliance hoặc destination VNet được phép.

Khi cùng hostname lúc được lúc lỗi, ghi DNS A/AAAA từ **đúng resolver/nguồn** để xem flow đang đi private hay public, chốt route table/next hop và interface log. Đừng mở 0.0.0.0/0 trên security group để “thử” một private endpoint đã có route riêng.

## 10. Load balancer và proxy: đừng ghép sai 5-tuple

### 10.1. Frontend khác backend connection

```text
Client 198.51.100.20:53000
   |
   | TCP to LB VIP 203.0.113.50:443
   v
L7 Load Balancer / reverse proxy
   |
   | New TCP (possibly TLS) from LB node/proxy IP:61023
   v
Backend 10.30.2.25:8080
```

Flow log trên backend ENI có thể thấy **IP của load balancer** là nguồn, không phải original client IP. Một LB L4, transparent appliance, DSR, proxy protocol hay TLS passthrough có hành vi source IP khác; xác định **loại LB, target mode, SNAT/DSR và TLS termination** trước khi viết giả thuyết. Đừng tìm client public IP trong backend flow logs và kết luận chưa có request khi LB đã thay source.

### 10.2. Ghép bằng request ID và timestamps

Nếu frontend flow được ACCEPT nhưng backend 502:

1. Kiểm LB listener/frontend source và quyết định WAF/firewall.
2. Xem LB target registration/health và **backend IP:port** tại thời điểm lỗi.
3. Tìm backend flow logs theo **LB/source proxy IP** và destination backend port.
4. Đọc TCP/TLS backend connection outcome, LB access log/response flag.
5. Ghép **request ID/trace ID** hoặc 5-tuple translation mapping/timestamps.

Một HTTP 502 có thể do backend refused/timeout, TLS upstream cert mismatch, protocol wrong port hoặc app bad response. **ACCEPT frontend** không loại trừ lỗi ở bất kỳ bước nào từ LB→backend.

## 11. Phân biệt route/blackhole và security-policy deny

| Tình huống | Bằng chứng phù hợp | Flow log có thể nói gì? |
|---|---|---|
| Source không có route tới destination CIDR | Route table/next hop không hợp lệ | Có thể không có record ở đích; không suy deny từ vắng record |
| ENI egress policy reject | Flow record REJECT tại ENI phù hợp | Cần gắn SG/NACL/host policy theo rules |
| Transit firewall deny | Firewall logs có action/rule ID | VPC log nguồn có thể vẫn ACCEPT |
| Asymmetric return path | Request thấy ở đích, reply đi route khác/bị stateful firewall drop | Cần hai chiều và multi-point logs |
| Destination host không listen | TCP SYN tới host, host trả RST | Flow có thể ACCEPT; chứng minh bằng TCP capture/socket |
| Pod/container app khác port | LB/NIC forward tới wrong targetPort | Flow có thể ACCEPT rồi RST/HTTP 502 |
| TLS verify error | TCP established, TLS alert/verify failed | Flow có thể ACCEPT cả hai chiều |
| WAF hoặc HTTP ACL deny | HTTP 403 với rule log | VPC flow vẫn có thể ACCEPT |
| DDoS guard/rate limit | Policy/device-specific telemetry | Không phải mọi deny đều hiện trong VPC log action |

**“Có ACCEPT phía source nhưng không có log phía đích”** là một manh mối, chưa phải bằng chứng đủ để đặt lỗi ở route: log đích có thể chưa bật, sampling khác hoặc record chưa ingested. Cần xác nhận cấu hình logging hai phía, cùng thời gian và packet capture/telemetry nếu có.


## 12. Azure: hiểu đúng Virtual Network flow logs, NSG và firewall logs

### 12.1. Không ép mọi dịch vụ Azure vào cùng một schema

Trong Azure cần phân biệt **Virtual Network flow logs**, định dạng **Network Security Group (NSG) flow logs legacy** và **Azure Firewall network/application/DNAT logs**. Chúng có phạm vi thu, cấu trúc và mức chỉ rõ rule khác nhau:

| Nguồn Azure | Thông tin hữu ích | Cảnh báo |
|---|---|---|
| Virtual Network flow logs | Flow metadata, resource/VNet, tuple, direction/decision và volume theo version | Phải đọc schema hiện tại, pipeline Storage/Traffic Analytics và scope |
| NSG flow logs legacy | Rule/flow tuple/allow-deny trong schema phiên bản cũ | Có lộ trình ngừng hỗ trợ/chuyển đổi; không mặc định subscription mới còn tạo được |
| Azure Firewall logs | Matched rule, action allow/deny, policy/collection và DNAT/network/application rule | Chỉ chứng minh quyết định của Azure Firewall tại chặng đó |
| Connection Monitor / effective routes | Chẩn đoán tuyến/đường đi và kết quả synthetic | Không là một flow log đầy đủ mọi packet |
| Load balancer/Private Endpoint logs/metrics | Frontend/backend health và target | Không thay log NIC hay application |

### 12.2. Các thuộc tính cần trích ở đúng bản ghi

| Nhóm trường | Cần ghi |
|---|---|
| Resource | Subscription, VNet/subnet, NIC/flow log target và region |
| Tuple | IP nguồn/đích, cổng, protocol, trước/sau NAT nếu có |
| Direction | Inbound/outbound **so với điểm log** |
| Decision | Allow/deny hoặc mã tương đương **nếu schema hỗ trợ** |
| Rule/ACL | Rule ID/priority khi log ghi trực tiếp, không đoán |
| Time | Event timestamp/cửa sổ, aggregation/ingestion delay |
| Flow state | Begin/continue/end trong một số định dạng, không phải TCP SYN/ACK |
| Volume | Bytes/packets; hiểu đúng sampling/aggregation |

Với **NSG flow logs version 2 legacy**, một số flow tuples dùng ký hiệu `I/O` cho chiều, `A/D` cho allow/deny, `B/C/E` cho trạng thái luồng theo định dạng ấy. Các ký hiệu đó **không được áp cho mọi virtual network flow log version**. Trước khi viết câu truy vấn phải xem **nguồn log cụ thể**, version và cách decode các flow tuples.

### 12.3. Một ví dụ diễn giải đúng phạm vi

```text
Cloud: Azure; log source: VNet flow log tại segment của VM ứng dụng
Observed time: 2026-12-08T03:02:15Z
Src: 10.20.1.10:49152
Dst: 10.30.2.25:5432
Protocol: TCP
Direction: outbound
Decision: allow (theo schema record được đọc)
Matched rule: chưa có thông tin
```

Kết luận: “Tại điểm log mạng phía ứng dụng, flow TCP trên được ghi nhận **allow**.” **Không** được chuyển ngay thành “DB đã accept TCP” hoặc “Azure Firewall đã allow”, vì đó là các điểm kiểm khác. Nếu Azure Firewall ghi DENY ở chặng tiếp theo, hai log có thể **đều chính xác**.

### 12.4. Effective NSG rules, Azure Firewall và route

NSG có rule priorities và associations tới subnet/NIC; Azure Firewall dùng network/application/DNAT policies và rules riêng. Một NSG allow không thay cho Azure Firewall allow; một Azure Firewall deny không tự cho biết NSG sai. Để tìm root cause cần **effective security rules/effective route của NIC** và matched firewall rule theo 5-tuple/time. Với các bản ghi ở subnet khác nhau, chú ý return path và private endpoint routing.

Không mở toàn bộ subnet hoặc thay đồng thời NSG lẫn firewall khi chưa xác minh cơ chế chặn; điều đó vừa rủi ro vừa làm mất khả năng đối chứng.

## 13. Google Cloud: VPC Flow Logs không đồng nghĩa Firewall Rules Logging

### 13.1. VPC Flow Logs là metadata có thể sampled/aggregated

Google Cloud VPC Flow Logs thường ghi thông tin connection và metadata về source/destination/project/VPC, có thể **lấy mẫu và tổng hợp** theo cấu hình. Các trường tiêu biểu theo version/pipeline có thể bao gồm:

```text
jsonPayload.connection.src_ip
jsonPayload.connection.dest_ip
jsonPayload.connection.src_port
jsonPayload.connection.dest_port
jsonPayload.connection.protocol
jsonPayload.reporter
jsonPayload.bytes_sent / packets_sent
```

**Không giả định** Google VPC Flow Logs có trường `action=REJECT` tương đương AWS. Một sampled flow record có thể cho biết có traffic được quan sát, nhưng **không thấy record không chứng minh bị deny**. Trước khi phân tích, đọc source log stream/version/sampling và áp dụng đúng parser.

### 13.2. Muốn biết firewall ALLOWED/DENIED, tìm log của firewall policy

**Google Cloud Firewall Rules Logging** khi được bật cho rule phù hợp có thể ghi `jsonPayload.disposition` như `ALLOWED` hoặc `DENIED`, cùng rule details/connection metadata. Đừng lấy VPC flow record rồi suy disposition nếu schema không chứa trường này.

Ví dụ **pseudo JSON đã giản lược, không phải exact Google Logging schema**:

```json
{
  "source_product": "VPC Flow Logs",
  "connection": {"src_ip": "10.20.1.10", "dest_ip": "10.30.2.25",
                 "src_port": 49152, "dest_port": 5432, "protocol": 6},
  "reporter": "SRC", "bytes_sent": 320
}
```

```json
{
  "source_product": "Firewall Rules Logging",
  "connection": {"src_ip": "10.20.1.10", "dest_ip": "10.30.2.25",
                 "src_port": 49152, "dest_port": 5432, "protocol": 6},
  "disposition": "DENIED",
  "rule_details": {"rule": "deny-db-cross-zone"}
}
```

Chỉ khi **flow, timestamp, resource, policy scope và matched rule** khớp mới nói rule đã deny traffic. VPC log và firewall deny có thể diễn tả **hai pha/điểm khác nhau** của đường đi; không phải cứ thấy một record là phải thấy record kia.

### 13.3. Sampling và hierarchical firewall policy

Một firewall deny record có thể tồn tại khi VPC Flow Logs không có sample tương ứng. Ngược lại VPC source flow có thể xuất hiện mà destination firewall logging trống vì rule không bật logging, policy khác được match hoặc packet đi đường khác. Google Cloud có hierarchy policies, VPC rules, Cloud NAT, LB, hybrid VPN/peering và routing riêng; cần đối chiếu **effective rules ở đúng project/network/interface**, không chỉ một VM tag.

**Không tổng hợp** “AWS ACCEPT = Google VPC Flow Logs record = Azure NSG A” thành một giá trị allowed chung. Cần lưu ý **source product** và semantics từng decision trước khi chuẩn hóa.


## 14. Chuẩn hóa đa-cloud nhưng giữ nguyên dữ liệu gốc

Một record đã được chuẩn hóa để ghép nhiều cloud **phải lưu source product và raw action**, không chuyển mọi record thành “success/fail”:

| Field chung | Giá trị ví dụ | Lưu ý |
|---|---|---|
| `provider` / `source_product` | AWS VPC / Azure VNet / GCP Firewall Logging | Không giả định cùng ý nghĩa action |
| `schema_version` | v2, v4, version-defined | Parser đúng nguồn và version |
| `resource_scope` | Account/subscription/project + VPC/VNet + NIC | IP private có thể trùng giữa môi trường |
| `observation_point` | Client ENI / server NIC / firewall / LB | Quyết định tại điểm nào? |
| `event_window_utc` | Event time, start/end, ingestion time | Tránh gộp sai cửa sổ |
| `direction_raw` | ingress/egress, I/O, reporter | Theo interface/attachment |
| `src_ip:port` / `dst_ip:port` | `10.20.1.10:49152 → 10.30.2.25:5432` | Before/after NAT |
| `protocol` | TCP=6 / UDP=17 | Ghi đúng IP family |
| `action_raw` | ACCEPT / REJECT / ALLOWED / DENIED / null | Giữ nguyên, không bịa field chưa có |
| `action_meaning` | Allowed/denied/unknown **tại điểm đó** | Không là end-to-end status |
| `matched_rule` | Rule ID/priority nếu sản phẩm log ghi | Trống không có nghĩa không có rule |
| `quality` | OK/skipped/sampled/delayed | Nêu độ tin cậy |
| `evidence_ref` | Query/record link theo quyền | Truy ngược raw record |

Khi báo cáo, viết “`action_raw=ACCEPT` trong AWS VPC Flow Logs tại `eni-...`” thay vì chỉ ghi “network success”. Data lake/SIEM nên giữ raw record link và version của transformation để tái đánh giá nếu parser thay đổi.

## 15. Thiếu log: kiểm coverage, sampling và retention trước

### 15.1. Mười câu hỏi về nguồn dữ liệu

1. Log được bật đúng **VPC/VNet/subnet/NIC, interface, firewall rule** và thời gian không?
2. Collector đang thu `ACCEPT`, `REJECT` hay `ALL`; có loại traffic bị filter?
3. Pipeline tới CloudWatch/S3, Azure Storage/Log Analytics hoặc Cloud Logging có lỗi permission/quota/delivery không?
4. Aggregation window/sampling là gì, có `SKIPDATA` hoặc telemetry quality warning không?
5. Query đang dùng event time hay ingestion time; UTC hay local; có ingestion delay?
6. Dùng parser của default 14-field AWS hay custom/JSON; schema có thay version?
7. Đúng account/project/subscription, region, VPC, interface và IP family chưa?
8. Retention/partition/day/hour có làm mất log hoặc lệch UTC?
9. Quyền IAM/RBAC có ẩn log với người xem không?
10. Có **known-good flow** hợp lệ trong cùng scope/time để xác minh pipeline đang thu không?

**Không có record REJECT không có nghĩa tất cả flow được cho phép**, đặc biệt khi logs chỉ thu accepted traffic, sampling, aggregation hoặc retention không đáp ứng. Trước khi diễn giải khoảng trống, xác nhận hệ thống **có khả năng nhìn thấy đúng loại flow ấy**.

### 15.2. Cẩn trọng với byte counts và record counts

Flow có thể đi qua client ENI, NAT, firewall và server NIC, bị đếm nhiều nơi. Dữ liệu sampled/aggregated có quy tắc gộp riêng. Không cộng bốn bản ghi của cùng traffic rồi gọi là ứng dụng truyền dữ liệu gấp bốn lần; không dùng “1000 REJECT records” làm “1000 users bị chặn” nếu chỉ một client retry liên tục. Báo **distinct tuples, unique sources, time windows, provider sampling và confidence**.


## 16. Quy trình điều tra từ một timeout tới kết luận

### 16.1. Khóa đúng connection/request

```text
Triệu chứng:    App không kết nối được DB
Thời điểm:      2026-12-08 10:01:23 +07 = 03:01:23Z
Source:         VM/Pod app1, 10.20.1.10
DNS:            db.lab.test -> 10.30.2.25 từ client lúc lỗi
5-tuple:        10.20.1.10:49152 -> 10.30.2.25:5432 TCP
Topology:       VPC A -> transit firewall -> VPC B
Đối chứng:      App2 cùng thời điểm TCP DB bình thường
```

Nếu chưa có `srcport=49152` trong log/capture, **không bịa**; tìm các flow trùng source/destination/port/protocol trong một khoảng nhỏ rồi xem ephemeral ports và connection attempts. DNS có thể đổi giữa thời điểm incident và lúc `nslookup` sau đó; cần resolved IP thật trong thời điểm lỗi.

### 16.2. Lập bản đồ observation points và NAT

```text
Client ENI egress
    |
Source subnet ACL / security group
    |
Transit / NAT / cloud firewall
    |
Destination subnet ACL / security group
    |
DB ENI ingress -> DB TCP listener
    |
DB ENI egress -> reverse path -> Client ENI ingress
```

Ở mỗi điểm ghi **log product, resource ID, filter, direction, before/after NAT tuple, aggregation và ingestion delay**. Một record `ACCEPT` ở client là một đoạn của đường đi, chưa phải “hết lỗi mạng”.

### 16.3. Tìm request và reply

```text
Request: 10.20.1.10:49152 -> 10.30.2.25:5432, proto 6
Reply:   10.30.2.25:5432 -> 10.20.1.10:49152, proto 6
```

Với NAT, thiết lập tuple A′/B′ tương ứng tại mỗi phía. So cả **source egress, destination ingress, destination egress reply và source ingress reply** khi log coverage cho phép.

- Request REJECT ở một boundary có log: điều tra rule hiệu lực tại đó.
- Request ACCEPT ở source, REJECT ở transit firewall: cả hai bản ghi có thể đúng, chặng transit là nơi ghi nhận deny.
- Request ACCEPT đến server, reply bị REJECT ở ACL stateless: xem return port/direction và matched rule.
- Request/reply ACCEPT cả hai phía nhưng TCP timeout: kiểm SYN/SYN-ACK/RST bằng capture, NAT state, OS firewall, listener, TCP backlog.
- Không thấy record ở destination: xác nhận destination logging đã bật và coverage đủ trước khi quy packet mất trên đường.

### 16.4. Khi IP flow tốt, chuyển tầng

**TCP handshake đã chứng minh hoàn tất:** nếu TLS lỗi, kiểm SNI/SAN/trust/certificate, mTLS peer identity; nếu HTTP 403/502, kiểm proxy/WAF/target/backend và app logs. Flow logs metadata không thể chứng minh HTTP response body hoặc xác thực database thành công.

**TCP chưa xong:** capture đúng điểm và log stateful firewall/NAT, chặn trước/sau NAT theo 5-tuple. Một TCP RST có thể là host không listen hoặc firewall active reject; xác định nơi sinh.

### 16.5. Ngôn ngữ kết luận tốt

- **Quan sát:** “AWS flow record tại eni-X vào T có action_raw=ACCEPT cho 5-tuple A”.
- **Suy luận:** “Không ghi nhận deny tại chính điểm X; cần đối chiếu transit và server”.
- **Giới hạn:** “Destination log chưa bật; không có record không chứng minh packet mất”.
- **Đã xác minh:** “Firewall rule R ghi DENIED đúng tuple/time; capture ingress có SYN, egress không có; matched policy chặn”.
- **Hành động:** “Owner xét least privilege, change/rollback; hậu kiểm cả nguồn allow và nguồn deny”.

## 17. Truy vấn flow logs đúng trường và đúng khoảng thời gian

### 17.1. AWS CloudWatch Logs Insights với default plaintext 14-field

Đây là **truy vấn mẫu** chỉ phù hợp khi log group chứa AWS VPC Flow Logs theo đúng default format. Với custom format/JSON/Parquet cần dùng schema và query khác:

```text
parse @message "* * * * * * * * * * * * * *" as
  version, account_id, interface_id, srcaddr, dstaddr,
  srcport, dstport, protocol, packets, bytes,
  start_ts, end_ts, action, log_status
| filter srcaddr = "10.20.1.10"
    and dstaddr = "10.30.2.25"
    and dstport = "5432"
    and protocol = "6"
| fields @timestamp, interface_id, srcport, dstport,
         action, log_status, packets, bytes, start_ts, end_ts
| sort @timestamp desc
| limit 100
```

Trong giao diện Logs Insights, đặt time range gần incident và chọn **đúng log group/account/region**. `@timestamp` là event timestamp do pipeline sử dụng; để đối chiếu với app log cần xem `start_ts`/`end_ts` và ingestion delay. Parser `parse` cần được điều chỉnh theo syntax/version của dịch vụ đang sử dụng; kiểm vài record parse thành công trước khi quyết định.

### 17.2. Truy vấn chiều reply và nguồn đúng ENI

```text
parse @message "* * * * * * * * * * * * * *" as
  version, account_id, interface_id, srcaddr, dstaddr,
  srcport, dstport, protocol, packets, bytes,
  start_ts, end_ts, action, log_status
| filter srcaddr = "10.30.2.25"
    and dstaddr = "10.20.1.10"
    and srcport = "5432"
    and dstport = "49152"
    and protocol = "6"
| fields @timestamp, interface_id, srcport, dstport,
         action, log_status, packets, bytes
| sort @timestamp desc
| limit 100
```

Chỉ cố định `dstport=49152` nếu đã biết ephemeral port của chính connection; nếu không, bỏ điều kiện đó, nhóm các port rồi ghép timeline/flags. Với NAT, thay original tuple bằng translated tuple **ở capture point tương ứng**, không tìm sai IP.

### 17.3. Truy vấn Azure và Google Cloud phải phù hợp schema

- **Azure:** dùng filter của đúng Virtual Network flow logs hoặc Traffic Analytics table mà subscription đang ingest; field names trong Storage JSON và Log Analytics **không nhất thiết giống nhau**. Trước tiên trích `time, resource, tuple, direction, action, rule` từ một record thật; rồi dùng KQL `where` trên các trường đó. Không tự lấy một KQL cho NSG legacy áp lên VNet flow logs.
- **Google Cloud:** trong Cloud Logging, phân biệt log stream `vpc_flows` với `firewall`. Với firewall rule logs, lọc `jsonPayload.disposition` khi field hiện diện; với VPC flow records, lọc `jsonPayload.connection.src_ip`/`dest_ip`/`dest_port` theo schema thực, **không lọc action=REJECT chưa tồn tại**.
- **SIEM đa-cloud:** chỉ truy vấn normalised table khi có mapping raw schema/action source. Ghi query time range, query text/version và bản ghi gốc hỗ trợ kết luận.

### 17.4. Giới hạn truy vấn để giảm chi phí và sai lệch

Ưu tiên truy vấn **một region/resource, cửa sổ ngắn, interface cụ thể, protocol/port và 5-tuple**, `limit` số bản ghi; đừng quét nhiều tháng log production khi chưa cần. Query rộng không chỉ tốn chi phí mà còn tạo nguy cơ trộn flow của các workload có IP giống nhau trong các VPC tách biệt.









## 18. Phép thử bổ sung: TCP, DNS và packet capture theo đúng flow

### 18.1. Linux: lệnh có giới hạn và đúng nguồn

```bash
# Chỉ chạy trên source đã được cấp quyền
getent ahostsv4 db.lab.test
getent ahostsv6 db.lab.test
ip route get 10.30.2.25

# Probe TCP hạn chế; tạo một connection mới tới endpoint được cho phép
nc -vz -w 3 10.30.2.25 5432

# HTTP/TLS nếu đích thật là HTTPS và được phép kiểm
curl -v --connect-timeout 3 --max-time 10 \
  https://api.lab.test/health

# Quan sát sockets hiện có (read-only)
ss -nto
```

`nc`/`curl` **tạo traffic mới**, không phải chỉ quan sát; không thử port DB/production ngoài quyền. Một TCP connect thành công không chứng minh DB login hoặc SQL query thành công. `curl` trả HTTP 403 nghĩa đã có HTTP responder, không đồng nghĩa VPC action REJECT.

### 18.2. Packet capture tại source/destination

```bash
# Chỉ host/interface được phép; thay eth0 đúng NIC thực
sudo tcpdump -ni eth0 -tttt -c 100 \
  'tcp and host 10.30.2.25 and port 5432'

# Tại server, đối chiếu request và reply
sudo tcpdump -ni eth0 -tttt -c 100 \
  'tcp and host 10.20.1.10 and port 5432'
```

Với NAT/LB, server thấy source IP **sau dịch**, nên filter gốc có thể bỏ sót; xác minh tuple theo điểm quan sát. Với cloud overlay/eBPF/hypervisor, traffic có thể đi qua interface khác. PCAP có thể chứa dữ liệu nhạy cảm; giới hạn thời gian/packets và lưu đúng chính sách. NIC offload/`tcpdump -i any` có thể làm trùng frame hoặc thay cách hiển thị checksum/segment; đừng gọi mỗi bản trùng là TCP retransmission.

### 18.3. Kết hợp TCP flags với flow logs

| PCAP từ đúng điểm | Flow log có thể ghi | Ý nghĩa |
|---|---|---|
| Client gửi SYN, không có response | Client egress ACCEPT | Chưa biết packet bị mất ở đâu |
| Server nhận SYN, gửi SYN-ACK | Server ingress/egress ACCEPT | Cần xem SYN-ACK có về client không |
| Server nhận SYN, gửi RST | ACCEPT vẫn có thể xuất hiện | Không listener/active REJECT ở điểm sau |
| TCP ba bước hoàn tất | Nhiều ACCEPT records | TLS và HTTP vẫn có thể lỗi |
| TLS alert sau TCP | IP flow ACCEPT | Chuyển sang cert/SNI/trust/protocol |
| HTTP 403 | IP flow ACCEPT | WAF/auth/app policy, không tự là network deny |

### 18.4. Windows: phân biệt TCP và ICMP

```powershell
Resolve-DnsName db.lab.test
Get-NetRoute
Test-NetConnection -ComputerName 10.30.2.25 -Port 5432 -InformationLevel Detailed
Get-NetTCPConnection -RemoteAddress 10.30.2.25 -ErrorAction SilentlyContinue
```

`Test-NetConnection` kiểm TCP trong một lần thử, không xác nhận SQL/TLS. `ping` thất bại có thể do ICMP policy, trong khi TCP/5432 tốt. Ghi **nơi thực thi**: laptop/bastion/VM ứng dụng có routes/security groups khác nhau.

## 19. Đọc một record theo tám câu hỏi

1. **Source product:** AWS VPC Flow Logs, Azure VNet/legacy NSG, GCP VPC flow hay firewall decision log?
2. **Điểm quan sát:** ENI/NIC, subnet, NAT, LB, firewall, region/account?
3. **Thời gian:** event UTC, start/end, ingestion delay và aggregation?
4. **Tuple:** đúng src/dst IP/ports/protocol, IP family, trước/sau NAT?
5. **Direction:** request hay reply theo interface ở đây?
6. **Decision:** action raw có trong schema này không, được hiểu ở lớp nào, rule ID có thật không?
7. **Quality:** sampling, filter, SKIPDATA/NODATA, quyền đọc và retention?
8. **End-to-end:** TCP handshake, TLS, HTTP/DB response và log ứng dụng ra sao?

| Action tại một điểm | Kết quả từ client | Không được suy vội |
|---|---|---|
| ACCEPT | TCP timeout | Mạng toàn tuyến chắc tốt |
| ACCEPT | TCP RST | Firewall chắc chắn đang cho port listener tồn tại |
| ACCEPT | TLS verify fail | Chứng thư đã hợp lệ |
| ACCEPT | HTTP 403 | L3 policy là nơi deny |
| REJECT/DENY | Client timeout | Chính xác rule SG/NACL nào chặn khi chưa có rule |
| REJECT/DENY | Client khác HTTP 200 | Hai flow khác nhau mâu thuẫn |
| NODATA/SKIPDATA | Không rõ | Mọi lưu lượng đều bị deny |
| Không log | App lỗi | Packet chắc không tới ENI |
| Không log | App tốt | Log pipeline chắc đầy đủ |

## 20. Case study A — Source ACCEPT, transit firewall DENY

**Bối cảnh giả lập:** App ở `10.20.1.10` kết nối DB `10.30.2.25:5432` qua firewall transit; client TCP timeout, log source ENI ghi ACCEPT.

```text
Time: 03:01Z, TCP 10.20.1.10:49152 -> 10.30.2.25:5432
Source ENI egress: ACCEPT, packets > 0
Transit firewall: DENIED, matched rule deny-db-cross-zone
Destination ENI: không thấy flow, coverage đã xác minh
DB host capture: không thấy SYN cùng tuple/translated tuple
```

**Nhận định:** Source ACCEPT là đúng tại ENI nguồn; firewall giữa đường DENY là đúng tại boundary sau. Các quyết định **không mâu thuẫn**. Chỉ khi firewall matched rule/log và packet trace khớp tuple/time mới đủ chứng minh transit policy chặn; **không có log đích một mình chưa đủ**, nhất là khi chưa xác nhận ingestion/sampling.

**Hướng xử lý:** Network security owner quyết định app có được phép DB cross-zone không. Nếu có, đánh giá rule hẹp, có change/rollback và xác nhận request SQL thật thành công; thử thêm một client không được phép để bảo đảm policy vẫn chặn. Không mở global SG 0.0.0.0/0.

## 21. Case study B — Request ACCEPT, response bị NACL stateless từ chối

**Bối cảnh giả lập:** Client tới DB/5432 gửi SYN; phía server thấy request được phép, nhưng client không nhận SYN-ACK và TCP connect timeout.

| Quan sát giả lập | Kết quả |
|---|---|
| Client ENI egress `10.20.1.10:49152→10.30.2.25:5432` | ACCEPT |
| DB ENI ingress request | ACCEPT |
| DB host capture | Nhận SYN, gửi SYN-ACK |
| DB subnet NACL outbound reply `10.30.2.25:5432→10.20.1.10:49152` | REJECT, rule deny theo port/range đã xác minh |
| Client ENI ingress reply | Không thấy SYN-ACK |
| TCP client | SYN retransmissions/timeout |

**Cơ chế:** SG là stateful theo cách phổ biến nhưng subnet NACL stateless **không tự cấp phép reply**. Quy tắc outbound return ephemeral destination port có thể chặn SYN-ACK. Một `REJECT` đúng chiều ở DB subnet và matched NACL rule là bằng chứng mạnh hơn nhận định “DB inbound SG đã mở”.

**Hậu kiểm:** Owner chỉnh đúng rule/range/source theo least privilege (nếu kết nối được phép), xác minh SYN-ACK về client và SQL negotiation, đồng thời không mở hàng loạt ephemeral ports cho các nguồn không liên quan. Đọc rule order/priority và policy gắn đúng subnet trước khi thay.


## 22. Case study C — Flow ACCEPT, server không listen TCP

**Bối cảnh:** VM client `10.20.1.10` gọi backend `10.30.2.25:8443` nhưng nhận `Connection refused`. Cả source và server ENI AWS flow logs đều ghi ACCEPT.

```text
Client -> backend TCP/8443:
  source ENI egress: ACCEPT
  destination ENI ingress: ACCEPT

Backend packet capture:
  receives SYN
  sends TCP RST immediately

Backend socket table:
  ss -lntp: service actually listening on 0.0.0.0:8080
  no TCP/8443 listener
```

**Kết luận:** Network policy ở ENIs có thể đã cho packet đi qua; **RST đến từ host/backend** khi không có socket trên đúng port (trừ khi OS firewall có active REJECT, phải đối chiếu). Đây là vấn đề **app listener/target port**, không phải bảo đảm SG/NACL sai. Nếu một load balancer chuyển tới backend TCP/8443 thay vì 8080, nguyên nhân có thể ở target group/backend config.

**Hậu kiểm:** Owner chỉnh port/application listener/target group theo design, kiểm TCP, TLS và HTTP nghiệp vụ; không mở thêm security group khi TCP request đã tới đúng VM.

## 23. Case study D — Cloud NAT làm không tìm thấy source IP gốc

**Bối cảnh:** Một VM private `10.20.1.10` gọi dịch vụ external `198.51.100.20:443`. App log upstream ghi source public `203.0.113.50`; SIEM filter theo `10.20.1.10` ở log Internet-facing không thấy gì, rồi kết luận app không gửi traffic.

### 23.1. Cặp tuple giả lập trước và sau NAT

```text
Private:
  10.20.1.10:49152 -> 198.51.100.20:443 TCP

Public egress after SNAT:
  203.0.113.50:62001 -> 198.51.100.20:443 TCP

External reply:
  198.51.100.20:443 -> 203.0.113.50:62001

After reverse translation:
  198.51.100.20:443 -> 10.20.1.10:49152
```

Cần **NAT mapping/timing/port** ở đúng appliance/log source mới ghép được hai phía. Field AWS `pkt-srcaddr`/`pkt-dstaddr` có thể giúp một số trường hợp, nhưng phải đọc semantics của field và điểm log; không coi luôn là IP trước NAT trong mọi đường.

### 23.2. Sự cố thật có thể là SNAT port exhaustion

Nếu nhiều clients chia sẻ NAT IP và tỷ lệ lỗi tăng lúc connection burst, xem NAT gateway **port allocation/errors, connection state, idle timeout, retransmissions**. Source ENI ACCEPT không bảo đảm NAT còn port mapping. Không chỉnh NAT idle timeout/rate limit hoặc thêm NAT IP chỉ từ một record; cần counters cùng thời điểm và owner phê duyệt.

**Hậu kiểm:** xác nhận từ client private tới đúng hostname/443 và TLS/HTTP thành công, các luồng khác trên NAT vẫn tốt, accounting không double-count.

## 24. Case study E — LB frontend ACCEPT nhưng backend 502

**Bối cảnh:** Client Internet `198.51.100.20` vào HTTPS `203.0.113.50:443` qua LB, thấy HTTP 502. Flow log LB-facing network có record ACCEPT; application team nghĩ server cert hỏng.

```text
Client -> LB frontend:
  TCP established, HTTPS TLS to LB OK
  HTTP response 502 generated by L7 LB

LB -> backend:
  new connection from LB private IP:61023 -> 10.30.2.25:8080
  backend ENI ACCEPT
  backend responds TCP RST because app listens on :8000, not :8080
```

Có hai TCP connections với **hai source IP/ports khác nhau**; không tìm client public IP tại backend ENI rồi suy “không có request”. Nếu LB là L4 transparent/DSR hoặc có PROXY protocol, source preservation khác, phải đối chiếu implementation.

**Kết luận theo bằng chứng:** LB→backend TCP port mismatch/refused gây 502, không phải frontend security group deny hay TLS cert public. Nếu backend port thực đúng mà L7 502 còn xảy ra, kiểm upstream TLS SAN/SNI, app response, timeout/target health. Hậu kiểm LB/target request ID, HTTP/TLS nghiệp vụ và nguồn bị firewall chặn vẫn không vào.

## 25. Case study F — Cloud security group REJECT vì source không thuộc allowlist

**Bối cảnh:** Một client `10.20.8.10` ở subnet mới kết nối DB TCP/5432 bị timeout. Trước đó client `10.20.1.10` bình thường. DB NIC log ghi REJECT cho client mới.

### 25.1. Không kết luận chỉ từ REJECT

Đọc DB SG attached, inbound rule source SG/CIDR, client SG outbound, DB subnet NACL ingress và route. Nếu SG inbound chỉ chấp nhận **client application SG A** còn client mới ở SG B, có thể giải thích REJECT; nhưng cần **rule/effective policy và matched source** để loại NACL/reject khác.

| Nguồn | DB ENI action | Policy thực theo ví dụ |
|---|---|---|
| App cũ `10.20.1.10` (SG A) | ACCEPT | Inbound allows source SG A TCP/5432 |
| App mới `10.20.8.10` (SG B) | REJECT | SG B không nằm tập inbound allow, NACL không chặn |
| Client Internet `198.51.100.20` | REJECT/không vào route | Không mặc định vào private DB |

**Kết luận có điều kiện:** Nếu DB ENI capture/config chứng minh inbound policy chỉ cho SG A và client SG B bị loại, SG source match là nguyên nhân phù hợp. **Không** đổi DB allowlist thành `0.0.0.0/0`; owner phải xác minh app B có quyền và dùng SG reference/CIDR hẹp đúng design.

### 25.2. Trạng thái rule phải đúng thời điểm

Nếu SG đã được sửa sau incident, `describe-security-groups` hiện tại không tự chứng minh nguyên nhân lịch sử. Cần audit/change events/config snapshots và timestamp log. Một source IP có thể đã được gán cho VM khác sau recycle; giữ resource ID/ENI theo cửa sổ incident.

## 26. Case study G — Google VPC Flow Logs vắng record, firewall log có DENIED

**Bối cảnh:** VM ở project A gọi VM ở project B, TCP timeout. Đội vận hành tìm trong Google VPC Flow Logs (sampled/aggregated) không thấy tuple; nhưng Google Firewall Rules Logging có `disposition=DENIED` đúng protocol/port/source/destination/time và rule policy.

### 26.1. Bằng chứng và giới hạn

- VPC flow record **có thể thiếu do sampling/aggregation/scope**, nên vắng record chưa đủ chứng minh packet chưa đi.
- Firewall Rules Logging ghi matched rule/decision DENIED tại firewall boundary, có phạm vi mạnh hơn để kết luận một policy đã từ chối packet thuộc tuple đó.
- Cần xác nhận log thuộc đúng project/network/VPC, resource, policy precedence (hierarchical vs VPC), direction và event time, không chỉ so IP private có thể trùng.

**Kết luận:** Deny tại firewall rule phù hợp với timeout, và việc không thấy sampled VPC flow không mâu thuẫn. Nếu policy bị cố ý hạn chế east-west traffic, deny là hành vi đúng; chỉ owner sửa hẹp khi workload thật được cho phép. Hậu kiểm firewall disposition và TCP connection từ nguồn đã cấp quyền, nguồn bị hạn chế vẫn bị chặn.


## 27. Case study H — Azure NSG cho phép, Azure Firewall từ chối

**Bối cảnh giả lập:** VM ứng dụng trong Azure VNet gọi một private endpoint qua hub-and-spoke; network flow logs ở spoke cho thấy flow được ghi nhận allow, nhưng ứng dụng timeout. Azure Firewall ở hub ghi network rule DENY.

```text
Source VM 10.20.1.10:49152 -> target 10.30.2.25:443 TCP
Spoke VNet/NSG flow decision: ALLOW tại điểm quan sát
Hub Azure Firewall log: DENY by rule collection/policy
Target NIC: không nhận SYN cùng flow theo phép capture được phép
```

**Nhận định:** Flow đã qua lớp NSG/spoke nhưng bị chặn ở firewall hub. Azure NSG rule, subnet association và Azure Firewall policy khác nhau; hai action **không mâu thuẫn**. Cần match tuple sau NAT/DNAT nếu firewall có translation, source subnet effective routes/next hop và rule collection thực.

**Lưu ý format:** Nếu log là NSG flow logs legacy với mã `A/D`, không ép parser đó lên Virtual Network flow logs hiện hành. Nếu Azure Firewall có L7 application rule và FQDN filtering, log decision có thể dựa vào hostname/SNI khác với IP tuple đơn thuần; phải ghi policy và layer đúng.

**Hậu kiểm:** Owner xác nhận private endpoint source scope hợp lệ, chỉ cho phép flow được duyệt; thử TLS/HTTPS qua hub và nguồn không được cấp quyền. Không bỏ Azure Firewall khỏi route chỉ để làm network test đẹp.

## 28. Case study I — IPv4 ACCEPT nhưng client thật đang đi IPv6

**Bối cảnh:** App tên `api.lab.test` có A và AAAA. Một kỹ sư truy vấn VPC flow logs cho `10.30.2.25:443/TCP` thấy ACCEPT và kết luận “API không lỗi mạng”; nhưng client thực ưu tiên AAAA và kết nối IPv6 bị timeout.

### 28.1. Ma trận theo family

| Phép kiểm | Kết quả giả lập |
|---|---|
| DNS A | `10.30.2.25` |
| DNS AAAA | IPv6 address trong VPC dual-stack |
| `curl -4` với hostname | TCP/TLS/HTTP 200 |
| `curl -6` với cùng hostname | Timeout |
| Flow logs IPv4 endpoint | ACCEPT |
| IPv6 path/NIC policy | Chưa có egress allow hoặc return route phù hợp |

Hai phép thử là **hai flows khác nhau**, không được lấy ACCEPT của IPv4 để chứng minh IPv6. Có thể IPv6 firewall, route/egress-only gateway, dual-stack LB, TLS/SNI hoặc backend IPv6 listener khác.

**Cách điều tra:** kiểm resolver view, preferred address family, v6 route và flow/log coverage riêng; packet capture v6 phù hợp. Giữ **cùng hostname/SNI** và không bật `--insecure` chỉ để so. Nếu IPv6 không được thiết kế cho dịch vụ, sửa DNS/publication qua owner thay vì mở 0.0.0.0/0 hoặc ::/0 theo cảm tính.

## 29. Case study J — Sai múi giờ và cửa sổ gộp làm kết luận ngược

**Bối cảnh:** Client báo timeout lúc 10:01:23 theo Asia/Ho_Chi_Minh. Investigator lọc log `10:01Z` (lệch 7 giờ), tìm thấy ACCEPT của một kết nối khác và tuyên bố network cho phép.

```text
Incident local: 2026-12-08 10:01:23 +07
Incident UTC:   2026-12-08 03:01:23 Z

Sai query: 10:01Z -> đọc flow của thời điểm khác
Đúng query: 03:01Z ± aggregation / ingestion delay

Log record:
  start/end = epoch seconds (cửa sổ quan sát)
  ingest time có thể muộn hơn event time
```

**Kết luận:** Không có lý do suy causal từ record sai thời điểm/tuple. Chỉ khi normalize UTC và ghép đúng source/port/destination/ENI, so request/reply mới có ý nghĩa. Một record `start=03:00,end=03:05` có thể bao gồm nhiều packets, không chứng minh request được gửi **đúng giây 03:01:23** hay một TCP connection bền vững suốt 5 phút.

**Hậu kiểm:** Lưu cả local/UTC trong ticket, query time filter, aggregation window và ảnh hưởng clock skew của host/collector; nếu cần packet-level timing dùng PCAP/endpoint app logs đồng bộ.

## 30. Case study K — Flow ACCEPT nhưng TLS chứng thư sai

**Bối cảnh:** Client gọi HTTPS qua private endpoint. Flow logs của client và server/NAT đều ghi ACCEPT; packet capture xác nhận TCP three-way handshake. Sau đó `curl` báo certificate verification failed.

```text
DNS: api.lab.test -> private endpoint 10.30.2.25
TCP client:49152 -> 10.30.2.25:443: SYN, SYN-ACK, ACK
Flow logs: ACCEPT at observed policy boundaries
TLS: server certificate SAN does not match api.lab.test
HTTP request: chưa được gửi do client từ chối TLS
```

**Kết luận:** Network L3/L4 ở các điểm đã kiểm cho phép và TCP kết nối hoàn tất; sự cố thuộc **TLS hostname/certificate binding**, không phải SG/NACL DENY. Sửa chứng thư/SNI hoặc route TLS terminator đúng theo owner; không dùng `curl -k` để xem lỗi đã khắc phục.

**Giới hạn:** TLS lỗi ở client trực tiếp có thể xảy ra khác với traffic đi qua L7 proxy; ghi rõ proxy và TLS hop. Hậu kiểm cert SAN/chain/trust store, HTTP nghiệp vụ và đường vốn tốt.

## 31. Case study L — REJECT record của một retry cũ, request mới đã thành công

**Bối cảnh:** App có retry/backoff. Một request lúc 03:01Z bị từ chối theo rule cũ; security rule được owner thay theo change lúc 03:02Z; request tiếp theo dùng ephemeral port mới và trả HTTP 200 lúc 03:03Z. Dashboard thấy cả ACCEPT và REJECT tới cùng IP:443 rồi báo “cloud policy flapping”.

```text
Attempt 1, 03:01Z:
  10.20.1.10:49152 -> 10.30.2.25:443, TCP, REJECT

Approved change 03:02Z:
  rule scope updated

Attempt 2, 03:03Z:
  10.20.1.10:50241 -> 10.30.2.25:443, TCP, ACCEPT
  TCP and HTTPS business request succeeded
```

**Không có mâu thuẫn:** hai record có **khác source port, thời gian và policy version**. Cần nhóm theo attempt/time, 5-tuple, flow start/end, change audit và request ID. Một record cũ có thể đến pipeline chậm và xuất hiện trên UI sau record mới; **ingestion order không phải event order**.

**Hậu kiểm:** xác nhận request mới thực sự thành công, những nguồn cấm vẫn bị chặn, giám sát thêm sau policy rollout. Không suy lỗi intermittent từ một bảng gộp chỉ nhìn dstIP/dstPort.


## 32. Cây quyết định: có flow log rồi nên kiểm gì tiếp?

### 32.1. Từ action raw tới lớp gây lỗi

```mermaid
flowchart TD
    A["Client báo timeout/refused/HTTP lỗi"] --> B["Chốt source IP, dst IP/port, protocol, UTC và cloud resource"]
    B --> C["Xác minh logging product, schema, ENI/NIC, direction, sampling"]
    C --> D{"Có record đúng 5-tuple/time?"}
    D -->|"Không"| E["Kiểm log scope/filter/ingest/sampling; probe/capture theo quyền"]
    D -->|"Có"| F{"Record có action decision?"}
    F -->|"Không"| G["Metadata only: tìm firewall rule log/packet trace"]
    F -->|"REJECT/DENIED"| H["Xác định policy boundary và rule match; so SG/NACL/firewall"]
    F -->|"ACCEPT/ALLOWED"| I["Tìm record ở chặng tiếp và chiều reply"]
    H --> J{"Matched rule và path đúng?"}
    J -->|"Chưa"| K["Giới hạn kết luận: chỉ biết deny tại điểm quan sát"]
    J -->|"Có"| L["Owner đánh giá rule và least-privilege change"]
    I --> M{"TCP handshake được chứng minh?"}
    M -->|"Không"| N["Đối chiếu SYN/SYN-ACK/RST, return path/NAT/host listener"]
    M -->|"Có"| O{"TLS/HTTP/app kết quả?"}
    O -->|"TLS lỗi"| P["Trust/SNI/SAN/mTLS peer; không sửa SG"]
    O -->|"HTTP 4xx/5xx"| Q["WAF/proxy/backend/auth/request ID"]
    O -->|"Business success"| R["Ghi ACCEPT tại điểm đo và app outcome"]
    E --> S["Báo chưa đủ evidence"]
    G --> S
    K --> S
    N --> S
    L --> T["Hậu kiểm allowed + denied sources và kết nối thật"]
    P --> T
    Q --> T
    R --> T
    S --> U["Chọn phép đo tiếp theo; không sửa config theo phỏng đoán"]
```

Sơ đồ **không tự tìm root cause** chỉ từ action: một flow có thể qua ENI ACCEPT, firewall REJECT, rồi client retry bằng port khác sau change ACCEPT. Phải giữ **từng connection attempt, từng điểm, từng thời gian và từng product semantics**.

### 32.2. Ma trận evidence tối thiểu cho mỗi incident

| Evidence | Cần lưu | Mức chắc chắn |
|---|---|---|
| Client error | Exact time, source host, resolved destination IP, error text | Triệu chứng |
| Flow log ở client side | Raw action, observation point, direction, 5-tuple, quality | Quyết định/quan sát ở chặng đầu |
| Flow log ở destination side | Direction/tuple trước-sau NAT, action, capture status | Chặng đích nếu logging đủ |
| Firewall rule log | Matched policy/rule ID/priority, action và thời gian | Cơ sở quy rule cụ thể |
| Route/NAT/LB config | Route next hop, translation, target/health | Giải thích hướng đường đi |
| Packet trace | SYN/SYN-ACK/RST hoặc UDP exchange tại hai điểm | Xác nhận packet ở đâu |
| TLS/HTTP/app | Handshake, cert, status, request ID, DB log | Kết quả nghiệp vụ |

**Một flow ACCEPT được đọc chính xác là một quan sát có giá trị**, không phải thất bại điều tra. Giá trị của nó là **loại bớt một nguyên nhân tại điểm cụ thể** và chuyển sang tìm reply/điểm sau; nó không phải bảo đảm mọi traffic downstream tốt.

### 32.3. Các tình huống không nên chủ động tạo traffic

Khi incident liên quan hạ tầng nhạy cảm, production database, backup link bão hòa hoặc nguồn mạng không do bạn sở hữu, **không chạy port scan, SYN flood, iperf full-rate hay request lặp vô hạn** để tạo thêm flow log. Dùng request hợp lệ đang có, telemetry passive hoặc một synthetic transaction đã được duyệt với rate/time limit. Nếu cần bật flow logging hoặc đổi filter để quan sát, đó cũng là **change có chi phí/bảo mật**, không giả định là thao tác miễn tác động.



## 33. Hai mươi lăm bài luyện tập kèm đáp án

**Bài 1.** AWS default VPC Flow Log record có `action=ACCEPT` cho client→server TCP/443. Điều chắc chắn nhất bạn có thể khẳng định?

*Đáp án:* Lưu lượng tương ứng được ghi nhận ACCEPT **theo semantics VPC Flow Logs tại observation point và thời gian đó**. Không tự suy TCP handshake hoàn tất, TLS cert đúng hoặc HTTP 200.

**Bài 2.** Record có `REJECT` nhưng không có matched rule ID. Có được nói “SG sg-123 chặn”?

*Đáp án:* Chưa. Phải xác định đúng ENI/subnet và đối chiếu SG/NACL/effective policy/rule audit cùng thời gian; default AWS VPC Flow Logs không ghi rule ID gây reject.

**Bài 3.** TCP request là `10.20.1.10:49152 → 10.30.2.25:5432`. Viết reverse tuple.

*Đáp án:* `10.30.2.25:5432 → 10.20.1.10:49152`, protocol TCP (6), khi không có NAT/proxy đổi tuple.

**Bài 4.** `srcport=5432` trong flow log về DB có nhất thiết là request client đến DB không?

*Đáp án:* Không. Nó thường là **response từ DB** nếu destination port là ephemeral port client. Phải xem src/dst IP, ENI, direction và đối chiếu request tuple.

**Bài 5.** AWS record protocol `6`, `17` và `58` lần lượt là gì?

*Đáp án:* TCP, UDP, ICMPv6. Không dùng TCP SYN/ACK để xác nhận UDP/QUIC hoặc ICMPv6.

**Bài 6.** Record AWS `tcp-flags=18` có cho biết chính xác một SYN-ACK packet duy nhất không?

*Đáp án:* Không. Đây có thể là bitwise OR của SYN (2) và ACK (16) trong **aggregate window**; không có packet ordering hay đầy đủ TCP handshake timeline.

**Bài 7.** AWS `log-status=SKIPDATA` trong khung thời gian incident nghĩa là mọi packet đều bị reject?

*Đáp án:* Không. Có dữ liệu bị bỏ qua/không được thu đầy đủ; đây là **mất khả năng quan sát**, phải kiểm coverage và telemetry khác.

**Bài 8.** AWS `NODATA` và không có TCP capture tại source, có được nói firewall deny không?

*Đáp án:* Chưa. Có thể không có traffic được capture, app chưa tạo connection hoặc scope/filter khác. Cần app logs/socket, query settings và xác minh nguồn trước.

**Bài 9.** Client SG cho egress TCP/5432, DB SG cho ingress từ client SG, nhưng DB subnet NACL outbound deny ephemeral reply. Có thể TCP timeout không?

*Đáp án:* Có. SG stateful không thay NACL stateless. Reply DB:5432→client:ephemeral có thể bị deny tại subnet boundary, cần xác nhận matched rule và packet evidence.

**Bài 10.** Source ENI ACCEPT, transit firewall DENIED, server không nhận SYN. Hai log mâu thuẫn không?

*Đáp án:* Không. Chúng mô tả **hai điểm khác nhau**; source cho phép nhưng transit chặn. Rule/capture xác nhận sẽ định vị chặng lỗi.

**Bài 11.** Một connection private sau SNAT từ `10.20.1.10:49152` thành `203.0.113.50:62001`. Tìm original client IP trong external server log có chắc được không?

*Đáp án:* Không. Server thấy public NAT IP/port, cần NAT translation mapping/time và metadata phù hợp để suy original client; nhiều clients có thể chung NAT IP.

**Bài 12.** LB public 443 trả HTTP 502, backend flow log ghi source IP của LB tới port 8080. Client public IP không xuất hiện ở backend log. Có nhất thiết lỗi logging?

*Đáp án:* Không. L7 LB thường mở **backend connection riêng**. Kiểm LB source/IP, target group/port, health, proxy logs và request ID.

**Bài 13.** Google VPC Flow Logs không có record tương ứng, nhưng Google Firewall Rules Logging có `disposition=DENIED` đúng flow. Kết luận phù hợp?

*Đáp án:* Firewall đã ghi quyết định DENIED tại policy boundary được log, nếu rule/resource/time khớp; sự vắng mặt VPC sampled flow có thể do sampling/scope, không phủ định firewall log.

**Bài 14.** Có nên lọc `action=REJECT` trực tiếp trên mọi Google VPC Flow Logs?

*Đáp án:* Không. VPC Flow Logs và Firewall Rules Logging là **hai products/schemas**. Kiểm record thực; trường disposition trong firewall logs khác AWS VPC action.

**Bài 15.** Một Azure NSG legacy v2 tuple có mã `A`, nhưng một Virtual Network flow log mới dùng schema khác. Có thể copy parser legacy để kết luận allow?

*Đáp án:* Không. Phải nhận diện product, schema version và hướng giải mã chính thức. Không dùng `A/D` như field chung của mọi Azure network log.

**Bài 16.** Azure source NSG ALLOW, Azure Firewall hub DENY. Muốn chứng minh rule chặn cần thêm gì?

*Đáp án:* Firewall matched rule ID/collection, 5-tuple sau NAT đúng, time/direction, source effective route và policy hiện hành/at incident. Source NSG allow không phủ định firewall deny.

**Bài 17.** Incident 10:01:23 giờ Việt Nam (UTC+7). Khung UTC tương ứng?

*Đáp án:* 03:01:23Z cùng ngày (nếu là Asia/Ho_Chi_Minh không đổi DST); khi truy vấn phải xét aggregation/ingestion margin.

**Bài 18.** Một record `start=03:00Z, end=03:05Z`, action ACCEPT. Nó chứng minh request đã bắt tay TCP đúng 03:01:23Z?

*Đáp án:* Không. Cửa sổ aggregate có thể chứa nhiều packets/flows theo product. Cần 5-tuple, logs/capture có độ phân giải phù hợp và connection attempt ID.

**Bài 19.** Client DNS trả A và AAAA; `curl -4` thành công, `curl -6` timeout. Có thể dùng IPv4 ACCEPT để chứng minh IPv6 tốt?

*Đáp án:* Không. Hai address families có thể dùng khác routes, firewalls, ENIs, LB listeners và backend. Lọc IPv6 flow riêng và giữ cùng hostname/SNI.

**Bài 20.** App error là TLS `certificate verify failed` nhưng cả hai ENI ghi ACCEPT và capture có SYN/SYN-ACK/ACK. Cần tiếp tục sửa SG không?

*Đáp án:* Không có căn cứ từ dữ liệu này. Chuyển sang TLS trust chain, hostname/SNI/SAN, mTLS identity, cert validity và terminator path; không tắt verification.

**Bài 21.** App nhận HTTP 403, VPC Flow Logs action ACCEPT. Điều đó mâu thuẫn không?

*Đáp án:* Không. Flow được phép ở L3/L4; HTTP 403 có thể do WAF/auth/authorization/app ở L7. Xác định component tạo 403 và request ID.

**Bài 22.** Query SIEM cho destination IP/443 nhưng có 5000 REJECT records; có nghĩa 5000 users độc lập bị chặn?

*Đáp án:* Không. Một client có thể retry nhiều lần, source IP có thể là NAT, record có aggregation. Tính distinct tuples/source IDs/time windows và nhớ log quality.

**Bài 23.** Không thấy destination ENI record. Cần kiểm tối thiểu gì trước khi khẳng định packet bị route blackhole?

*Đáp án:* Destination logging enabled và filter action, đúng account/region/interface, time UTC, ingestion/retention/sampling, NAT translated tuple, route/capture. Nếu chưa đạt, nói “không có quan sát” chứ không phải “drop”.

**Bài 24.** Cloud network policy được thay từ deny sang allow lúc 03:02Z; retry request mới dùng source port khác lúc 03:03Z và HTTP 200. Dashboard có ACCEPT và REJECT cùng dstIP/443. Có phải policy flapping?

*Đáp án:* Chưa. Hai connection attempts có time/source port/policy version khác nhau; record cũ có thể ingested sau record mới. Nhóm theo 5-tuple/time và audit changes.

**Bài 25.** Có quyền chỉ xem log, không được sửa rule hay tạo traffic production. Bạn vẫn làm gì để kết luận tốt?

*Đáp án:* Lấy incident sample, log 5-tuple/time và source product, đối chiếu request/reply trên các capture points đã bật, effective route/policy snapshots, known-good traffic và app/LB/firewall logs có sẵn. Ghi giới hạn nếu chưa đủ; chỉ đề xuất test bổ sung/patch qua owner và phê duyệt.

### 33.1. Bài tổng hợp: ba bản ghi giống nhau về IP nhưng khác bản chất

```text
R1: 03:01Z, Client ENI, egress:
    10.20.1.10:49152 -> 10.30.2.25:5432, TCP, ACCEPT

R2: 03:01Z, Transit firewall, ingress:
    10.20.1.10:49152 -> 10.30.2.25:5432, TCP, DENIED, rule R

R3: 03:04Z, Client ENI, egress:
    10.20.1.10:50500 -> 10.30.2.25:5432, TCP, ACCEPT
```

**Câu hỏi:** R3 có phủ định R2 không? Điều gì cần kiểm tiếp?

*Đáp án:* Không. R1 và R2 là **hai observation points** cùng một tuple/time; R3 là **retry khác source port/thời gian**. Để đánh giá R3, phải tìm firewall rule event/decision ở 03:04Z, backend flow và TCP/DB logs tương ứng; không suy R3 là “đã kết nối” chỉ nhờ ACCEPT.

### 33.2. Bài tính nhỏ: tại sao không cộng packets qua bốn interface?

Giả sử cùng một flow có `packets=10` tại client ENI, `10` tại NAT gateway, `10` tại firewall và `10` tại server ENI trong bốn records. Có được báo ứng dụng truyền 40 packets end-to-end không?

*Đáp án:* Không. Có thể cùng 10 packets được quan sát **ở bốn điểm**. Để xác định count duy nhất cần packet-level trace hoặc một điểm đo không trùng, hiểu aggregation/sampling/NAT/return traffic. Cộng records đa chặng là double counting.


## 34. Mẫu báo cáo sự cố dựa trên flow log

Bảng sau là **tình huống giả lập**, không phải dữ liệu thật từ tài khoản cloud. Một báo cáo tốt phải cho người khác **tái thực hiện truy vấn theo quyền** và phân biệt kết quả ở từng chặng với kết quả ứng dụng.

| Trường | Ví dụ điều tra |
|---|---|
| Incident / chủ sở hữu | `INC-CLOUD-FLOW-007`, Network + Cloud Security + DB team |
| Thời gian local | 2026-12-08 10:01:23 Asia/Ho_Chi_Minh |
| Thời gian UTC | 2026-12-08T03:01:23Z |
| Triệu chứng nghiệp vụ | App checkout không mở được kết nối PostgreSQL, timeout 3s |
| Source | VM app1, VPC A, ENI `eni-0abc1234`, `10.20.1.10` |
| Destination | `db.lab.test`, resolved `10.30.2.25` từ chính client |
| Tuple request | `10.20.1.10:49152 → 10.30.2.25:5432/TCP` |
| Tuple reply kỳ vọng | `10.30.2.25:5432 → 10.20.1.10:49152/TCP` |
| Cloud/resources | Account/region/VPC/subnet ENI IDs đã xác minh theo quyền |
| Route | VPC A → inspection firewall attachment → VPC B |
| Nguồn flow log 1 | AWS VPC Flow Logs default v2 trên app ENI |
| Record 1 / action | `egress; ACCEPT; log-status=OK`, event window bao quanh lỗi |
| Nguồn log 2 | Firewall decision log tại transit inspection |
| Record 2 / action | `DENIED`, matched rule `deny-db-cross-zone`, đúng tuple/time |
| Capture client | SYN được gửi từ app1 |
| Capture firewall | SYN vào boundary, không forward ra theo rule/counter |
| Capture DB | Chưa thấy SYN trong incident window; coverage/interface được kiểm |
| TCP/application | Client TCP timeout, DB app không thấy connection tương ứng |
| DNS | Resolved đúng private endpoint IP, không đổi backend trong cửa sổ |
| SG/NACL | Đã so hiệu lực rule, chưa thấy deny độc lập trước firewall |
| Log quality | Nguồn 1 OK; firewall logging đã bật; không có SKIPDATA trong window |
| Giả thuyết bị loại | “App không gửi SYN”; “DB certificate expired” vì chưa tới TLS |
| Kết luận trong phạm vi | Deny tại transit firewall rule R gây chặn flow đo được |
| Giới hạn | Chưa kiểm tất cả clients/IPv6; chỉ đúng tuple/thời điểm incident |
| Thay đổi đề xuất | Owner xét allow hẹp theo approved app→DB TCP/5432 |
| Change ID/rollback | Ghi phê duyệt, thời điểm, điều kiện rollback và audit |
| Hậu kiểm | DB connect/SQL nghiệp vụ OK cho nguồn được phép; nguồn cấm vẫn deny |

### 34.1. Kết luận chuẩn khi có bằng chứng đủ mạnh

> Trong cửa sổ 03:01–03:03Z ngày 08/12/2026, app1 `10.20.1.10:49152` gửi SYN tới DB `10.30.2.25:5432/TCP`. AWS VPC Flow Logs tại ENI app ghi nhận ACCEPT với `log-status=OK`, nghĩa traffic được phép tại điểm thu này. Transit firewall ở chặng sau ghi đúng 5-tuple và thời điểm với action DENIED, matched rule R; capture và firewall counters cho thấy SYN không được chuyển tiếp tới DB. **Kết luận:** connection attempt này bị từ chối tại policy R của transit firewall, không phải tại ENI nguồn. Đề nghị owner xác nhận yêu cầu truy cập và đánh giá rule hẹp theo change; không thay SG rộng hoặc xử lý chứng thư khi TCP chưa tới server.

Đây là kết luận **đúng theo flow đang đo**, không tự nói mọi database connections đều bị rule R chặn. Nếu có hai tuyến do ECMP/peering, cần xem flow của từng source/attachment.

### 34.2. Kết luận khi chỉ có một flow ACCEPT

> Client app1 báo TCP timeout tới DB:5432. AWS VPC Flow Logs tại source ENI có một record ACCEPT theo tuple/time tương ứng; chưa có log/capture từ transit và destination ENI, trạng thái logging bên đích chưa được xác minh. **Chưa đủ dữ liệu** để kết luận chặng nào bị drop hay backend không listen. Cần kiểm route/next hop và flow logs ở chặng transit/DB, matched firewall rule và TCP SYN/SYN-ACK ở hai đầu. Không sửa security group/NACL theo suy đoán.

Câu này **không yếu hơn về chuyên môn**; nó phản ánh chính xác giới hạn của bằng chứng. Một trạng thái ACCEPT với data quality chưa biết càng phải được diễn giải có điều kiện.

### 34.3. Mẫu dữ liệu giao cho owner policy

```text
Incident ID:        <id>
Source resource:    <account/project, region, subnet, ENI/NIC>
Source IP/port:     <ip:port>
Destination:        <dns-at-incident, resolved-ip:port>
IP family/protocol: <IPv4/IPv6, 6/17/1/58>
Time UTC:          <start/end + log ingest delay>
Flow log type:      <provider/product/schema-version>
Observation point:  <interface/firewall/LB>
Direction:          <raw + semantics>
Action:             <raw, allow/deny/unknown at this point>
Log quality:        <OK/sampled/skipped/unknown>
Matched rule:       <id if real, otherwise "not established">
NAT translation:    <original tuple -> observed tuple, if any>
Transport evidence: <SYN/SYN-ACK/RST or application timing>
Other-hop evidence: <record links/counters/log IDs>
Hypothesis:         <claim and evidence, with uncertainty>
Requested action:   <owner, approval, least privilege, rollback>
Regression test:    <allowed source, denied source, app response, IPv6>
```

Không dán account IDs, private IP maps, credential headers hoặc log thô vào kênh công khai. Có thể redacted và lưu **tham chiếu raw record trong hệ thống được phân quyền** để owner tự truy hồi. Audit dữ liệu network có thể chịu chính sách retention, khu vực lưu trữ và hạn chế truy cập đặc thù.

### 34.4. Kiểm chứng sau policy change

| Phép kiểm | Yêu cầu |
|---|---|
| Connection ban đầu | Đúng source→destination/port/protocol không còn bị policy chặn |
| Firewall rule log | Ghi action theo rule/decision mong đợi, không tăng allow vượt scope |
| Destination NIC/PCAP | TCP request thực đến được đúng server/target |
| Return path | SYN-ACK/reply về source, NAT/conntrack state ổn |
| Application | TLS/DB login/HTTP nghiệp vụ đạt SLO, không chỉ TCP connect |
| Sources không được phép | Vẫn được deny theo thiết kế, không nới toàn VPC |
| Existing good flows | Không suy giảm availability/latency, IPv4/IPv6 theo yêu cầu |
| Monitoring | Query/alerts theo tuple/resource/action và status pipeline |
| Rollback | Có change owner, thời gian và điều kiện khôi phục khi tác động xấu |

**Flow log allow sau thay đổi chỉ là một tiêu chí**, không đủ để đóng incident. Phải xác nhận user journey/server log và controls bảo mật.

## 35. Checklist cuối bài và kết luận

- [ ] Đã xác định **triệu chứng nghiệp vụ**, source/đích, IP family, port/protocol, thời gian local và UTC.
- [ ] Đã chốt **nguồn log chính xác**: AWS VPC, Azure VNet/NSG legacy/Firewall, Google VPC flow hay Firewall Rules Logging.
- [ ] Đã kiểm **version/schema/raw fields** trước khi áp parser; không gán AWS action cho GCP VPC log.
- [ ] Đã ghi đúng **resource scope/ENI/NIC/subnet/VPC, account/project/region** và vị trí observation point.
- [ ] Đã đọc `srcaddr`, `dstaddr`, `srcport`, `dstport` và `protocol` thành 5-tuple chính xác.
- [ ] Đã phân biệt **ephemeral source port** với **service destination port**, request với reply tuple.
- [ ] Đã ghi **direction** theo ENI/attachment, không mặc định egress là reply.
- [ ] Đã kiểm **NAT/SNAT/DNAT/LB** và translated tuple trước khi truy vấn đúng point.
- [ ] Đã xác định log **action ACCEPT/REJECT/ALLOW/DENY ở lớp nào**, không gọi đó là app success/failure.
- [ ] Khi `REJECT`, đã tìm matched rule/effective SG/NACL/firewall policy, không bịa rule ID.
- [ ] Khi `ACCEPT`, đã kiểm điểm sau và reply path, không tuyên bố TCP/TLS/HTTP đã thành công.
- [ ] Đã phân biệt SG stateful với NACL stateless và kiểm **reply ephemeral port** nếu chặn chiều về.
- [ ] Đã biết AWS `tcp-flags` là bitmask trong record gộp, không tái dựng TCP timeline chỉ từ field ấy.
- [ ] Không coi `NODATA`/`SKIPDATA`/missing record là packet DENY.
- [ ] Đã kiểm log coverage, filter ACCEPT/REJECT, sampling, aggregation, ingestion delay, retention và IAM/RBAC.
- [ ] Đã đọc raw event time và chuyển về **UTC**, không lấy UI ingestion order làm thứ tự sự kiện.
- [ ] Đã đối chiếu DNS từ đúng source, route/next hop, private/public endpoint và address family.
- [ ] Đã dùng TCP probe/PCAP **có phép** để kiểm SYN/SYN-ACK/RST/return path khi flow log chưa đủ.
- [ ] Nếu TCP tốt nhưng TLS/HTTP lỗi, đã chuyển sang cert/SNI/trust/WAF/backend thay vì đổi SG.
- [ ] Đã tách LB frontend và backend connections, không tìm nhầm source public IP ở backend proxy.
- [ ] Đã phân biệt Google VPC Flow Logs sampled với firewall `disposition`; Azure NSG legacy với Virtual Network flow logs.
- [ ] Đã giữ raw log source/schema/query reference và dữ liệu normalized, nêu những phần chưa có.
- [ ] Không chạy port scan, đổi allowlist, tắt firewall, xóa NAT state hoặc bật logging rộng mà chưa duyệt.
- [ ] Kết luận ghi rõ **quan sát → suy luận → bằng chứng bổ sung → nguyên nhân có điều kiện/đã chứng minh → giới hạn**.
- [ ] Thay đổi có owner, least privilege, kế hoạch rollback và kiểm cả nguồn **được phép/không được phép**.
- [ ] Hậu kiểm **ứng dụng thật**, TCP/TLS/HTTP/SQL, return path, monitoring và đường trước đó đã tốt.

### Ghi nhớ

Flow log là **bằng chứng về traffic tại một observation point**, không phải “biên bản thành công của một request”. **ACCEPT/ALLOW** chỉ nên được diễn giải trong phạm vi lớp/cơ chế mà nguồn log mô tả; **REJECT/DENY** cần được đối chiếu matched rule và đúng flow nếu muốn quy nguyên nhân cho policy. Bản ghi không xuất hiện có thể là khoảng trống **sampling, filter, ingress coverage hoặc ingestion**, không tự là packet drop.

Để khoanh vùng lỗi một cách có chứng cứ, hãy **chốt 5-tuple và UTC → xác định log product/interface và action semantics → xem cả request lẫn reply và địa chỉ NAT → nối các quyết định theo từng chặng → xác minh TCP SYN/SYN-ACK, TLS và HTTP/app → thay đổi có phê duyệt → hậu kiểm availability lẫn security**. Không sửa route, security group, NACL, firewall, NAT hoặc load balancer chỉ vì một dòng ACCEPT/REJECT; luôn ghi rõ **đã chứng minh điều gì và điều gì vẫn chưa biết**.

