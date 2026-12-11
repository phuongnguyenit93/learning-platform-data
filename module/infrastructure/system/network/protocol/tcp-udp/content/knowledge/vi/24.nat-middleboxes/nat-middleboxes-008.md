# Load Balancer lớp 4, duy trì phiên và thay đổi đường truyền

Load balancer lớp 4 (L4) phân phối lưu lượng dựa trên thông tin tầng vận chuyển như địa chỉ IP, cổng nguồn, cổng đích và protocol TCP/UDP. Nó có thể chọn backend cho một flow, ghi nhớ ánh xạ flow đó và chuyển tiếp các packet tiếp theo đến đúng backend. Cơ chế ghi nhớ này đặc biệt quan trọng với TCP: một kết nối đã được thiết lập phải tiếp tục đi đến endpoint giữ trạng thái của kết nối.

Khi route thay đổi, backend bị lỗi hoặc một node load balancer chuyển vai trò, mapping phiên có thể bị mất hoặc đường đi có thể trở nên bất đối xứng. TCP không tự chuyển một kết nối đang mở sang backend khác chỉ vì load balancer chọn đường mới. UDP cũng không tự có session ở tầng giao vận, nhưng load balancer thường tạo trạng thái flow tạm thời bằng tuple IP/port và timeout. QUIC có Connection ID và cơ chế path validation/migration, nhưng middlebox vẫn phải cho phép và xử lý được đường đi mới.

Sau bài học, bạn có thể:

- Giải thích cách L4 load balancer phân phối flow bằng 5-tuple hoặc hash.
- Phân biệt forwarding/NAT, Direct Server Return (DSR) và full-proxy L4.
- Mô tả connection tracking và vì sao packet của cùng một TCP connection phải đến đúng backend.
- Phân biệt TCP connection persistence với UDP pseudo-session và application session.
- Giải thích source NAT, destination NAT, client IP preservation và tác động đến đường phản hồi.
- Chọn chính sách session affinity, consistent hashing, timeout và backend draining.
- Phân tích failover, route change, asymmetric routing và state replication.
- Giải thích QUIC path migration và các giới hạn khi đi qua NAT/load balancer.
- Dùng packet capture, socket state, conntrack và log load balancer để chẩn đoán lỗi phiên.

## 1. L4 load balancer làm gì?

Load balancer nhận packet đến một địa chỉ dịch vụ (VIP — Virtual IP), chọn một backend trong pool và chuyển tiếp lưu lượng. Ở lớp 4, quyết định thường dựa trên IP header, TCP/UDP header và trạng thái flow. L4 load balancer không nhất thiết hiểu HTTP path, cookie hoặc nội dung ứng dụng.

Ví dụ, một dịch vụ TCP lắng nghe tại `203.0.113.10:443` có ba backend:

```text
                       +----------------+
Client A ------------>|                |----> Backend 1
Client B ------------>| L4 Load        |----> Backend 2
Client C ------------>| Balancer       |----> Backend 3
                       +----------------+
                        VIP :443 / TCP
```

Load balancer có thể phân phối các flow mới dựa trên round-robin, least-connections, hash hoặc thuật toán khác. Sau khi chọn backend, nó cần duy trì quyết định đó cho những packet tiếp theo thuộc cùng flow.

### L4 không đồng nghĩa với một kiểu triển khai duy nhất

Một L4 load balancer có thể hoạt động như:

- **NAT-based forwarding:** sửa địa chỉ IP và/hoặc port đích, đôi khi cả nguồn, rồi forward packet.
- **Direct Server Return (DSR):** request đi qua load balancer đến backend, nhưng response có thể đi trực tiếp từ backend về client.
- **Full proxy:** load balancer kết thúc kết nối transport từ client và tạo một kết nối riêng đến backend.

Ba kiểu này có semantics khác nhau về địa chỉ nguồn nhìn thấy, state, đường phản hồi, TCP handshake và khả năng kiểm soát kết nối.

## 2. Flow thường được nhận diện bằng 5-tuple

Một TCP/UDP flow thường được xác định bởi 5 thành phần:

1. Địa chỉ IP nguồn.
2. Port nguồn.
3. Địa chỉ IP đích.
4. Port đích.
5. Protocol (TCP hoặc UDP).

Ví dụ:

```text
TCP  198.51.100.25:51000 -> 203.0.113.10:443
UDP  198.51.100.25:51001 -> 203.0.113.20:50000
```

Hai packet có cùng địa chỉ IP nhưng khác port hoặc protocol là hai flow khác nhau. Nhiều load balancer dùng hash của tuple này để chọn backend. Nếu hash ổn định và danh sách backend không đổi, các packet của cùng flow thường có cùng kết quả.

### Vì sao không cân bằng từng packet độc lập?

Với TCP, các packet thuộc cùng một kết nối mang sequence number, ACK và trạng thái giao thức liên quan. Nếu packet đầu đi đến backend A nhưng packet tiếp theo đi đến backend B, backend B không có TCP state tương ứng và có thể gửi RST, bỏ packet hoặc xử lý sai.

Với UDP, mỗi datagram độc lập ở tầng giao vận, nhưng ứng dụng thường vẫn có trạng thái ở tầng trên. Nếu các datagram của một phiên game hoặc request/response bị gửi đến nhiều backend khác nhau, server có thể không tìm thấy session hoặc dữ liệu liên quan.

Vì vậy, L4 load balancer thường giữ **flow affinity**: các packet cùng flow được chuyển đến cùng backend trong suốt thời gian mapping còn hiệu lực.

## 3. Connection tracking và flow table

Load balancer stateful lưu mapping từ flow phía client đến backend được chọn. Với NAT-based load balancer, mapping còn chứa thông tin dịch địa chỉ/port để có thể xử lý packet chiều về.

Ví dụ một mapping DNAT/SNAT:

```text
Client tuple:
198.51.100.25:51000 -> 203.0.113.10:443
                         VIP

Mapping:
198.51.100.25:51000 -> 10.0.1.21:8443
                         Backend 1

Reverse mapping:
10.0.1.21:8443 -> 198.51.100.25:51000
được dịch lại thành:
203.0.113.10:443 -> 198.51.100.25:51000
```

Mapping thường lưu:

- Flow tuple ban đầu và tuple sau NAT.
- Backend được chọn.
- Protocol và trạng thái flow.
- Thời điểm packet gần nhất hoặc thời gian hết hạn.
- Thông tin cần thiết để dịch packet chiều về.
- Metadata như zone, interface hoặc node sở hữu mapping.

Tên gọi cụ thể có thể là connection table, conntrack table, NAT table, flow table hoặc session table tùy sản phẩm.

### Stateful khác stateless

Một thiết bị stateless có thể tính backend từ hash của mỗi packet mà không lưu mapping chi tiết. Cách này có thể phù hợp với một số kiến trúc hash ổn định hoặc DSR, nhưng thay đổi backend membership có thể làm nhiều flow bị remap.

Thiết bị stateful lưu mapping để duy trì backend đã chọn ngay cả khi thuật toán cân bằng thay đổi. Đổi lại, state table tiêu thụ bộ nhớ và cần xử lý timeout, đồng bộ state, failover và giới hạn dung lượng.

## 4. NAT-based L4 load balancing

Trong NAT-based forwarding, load balancer sửa một hoặc nhiều trường địa chỉ trong IP/TCP/UDP header rồi chuyển packet đến backend.

### 4.1. Destination NAT (DNAT)

DNAT thay địa chỉ đích VIP bằng địa chỉ backend. Port đích cũng có thể được thay đổi.

```text
Trước DNAT:
Client 198.51.100.25:51000
  -> VIP 203.0.113.10:443

Sau DNAT:
Client 198.51.100.25:51000
  -> Backend 10.0.1.21:8443
```

Backend nhận được địa chỉ nguồn thật của client nếu không có SNAT hoặc proxy protocol bổ sung. Nhưng nếu backend trả lời trực tiếp về client qua default gateway khác, response có thể đi vòng qua load balancer hoặc bỏ qua nó. Với NAT stateful, đường phản hồi phải phù hợp để thiết bị có thể áp dụng reverse translation.

### 4.2. Source NAT (SNAT)

SNAT thay địa chỉ nguồn client bằng địa chỉ của load balancer hoặc một địa chỉ pool. Backend nhìn thấy packet đến từ load balancer thay vì IP thật của client.

```text
Trước SNAT:
198.51.100.25:51000 -> 10.0.1.21:8443

Sau SNAT:
10.0.0.5:62000 -> 10.0.1.21:8443
Load balancer source IP/port
```

SNAT giúp đảm bảo response quay về load balancer trong nhiều topology vì backend xem load balancer là peer trực tiếp. Load balancer có thể dịch ngược response rồi gửi về client.

Đổi lại, backend không thấy IP client thật ở tầng IP. Nếu ứng dụng cần địa chỉ client, phải dùng một cơ chế truyền thông tin client có kiểm soát, ví dụ PROXY protocol trong kiến trúc hỗ trợ hoặc metadata đáng tin cậy khác. Không nên tin header do client tự gửi nếu proxy không xóa và ghi lại header đó.

### 4.3. DNAT và SNAT cùng lúc

Một số triển khai dùng cả DNAT và SNAT. Request được dịch VIP thành backend và source client thành địa chỉ load balancer. Response chắc chắn quay về load balancer theo đường mạng cục bộ, sau đó được reverse NAT để giữ góc nhìn VIP đối với client.

Ưu điểm là đường phản hồi dễ kiểm soát. Hạn chế là backend chỉ thấy địa chỉ SNAT và load balancer phải xử lý cả hai chiều lưu lượng.

## 5. Direct Server Return (DSR)

Trong DSR, request đi qua load balancer để chọn backend, nhưng response từ backend đi trực tiếp về client, không quay lại load balancer.

```text
Request:
Client ------> L4 LB ------> Backend

Response:
Client <-------------------- Backend
            direct return
```

DSR có thể giảm băng thông chiều ra phải đi qua load balancer, đặc biệt với dịch vụ response lớn. Tuy nhiên, backend phải trả response với source address phù hợp để client vẫn thấy VIP của dịch vụ. Các kỹ thuật triển khai có thể dùng IP alias/loopback VIP, MAC rewrite, tunneling hoặc cơ chế tương đương tùy hệ thống.

DSR yêu cầu thiết kế routing và ARP/neighbor advertisement cẩn thận để backend không tự quảng bá VIP theo cách gây xung đột. Vì response bỏ qua load balancer, một số chính sách quan sát, lọc hoặc NAT chiều về có thể không áp dụng.

DSR không phải full proxy. Load balancer không nhất thiết giữ hai kết nối TCP độc lập; backend có thể trực tiếp tham gia vào TCP connection của client, tùy cách triển khai.

## 6. Full-proxy L4 load balancer

Full proxy kết thúc transport connection từ client, sau đó tạo một connection khác đến backend. Với TCP, có hai kết nối độc lập:

```text
TCP connection A                     TCP connection B
Client <----------> L4 Proxy <----------> Backend
       handshake A         handshake B
       seq/ACK A           seq/ACK B
```

Proxy quản lý TCP state ở cả hai phía. Sequence number, ACK, retransmission và congestion control của hai kết nối không phải cùng một state machine đầu cuối. Proxy đọc byte từ connection A rồi chuyển tiếp qua connection B.

Ưu điểm:

- Có thể ẩn topology backend và kiểm soát hai phía kết nối.
- Có thể áp timeout, giới hạn connection, rate limit và policy theo flow.
- Có thể drain backend bằng cách ngừng nhận connection mới nhưng giữ connection cũ.
- Có thể ghi log, đo latency và áp dụng health/policy ở proxy.

Đổi lại:

- Proxy tiêu thụ socket và state cho cả hai phía mỗi client.
- Tăng một điểm xử lý trong đường dữ liệu và có thể thêm latency.
- Proxy phải xử lý backpressure giữa hai connection.
- Khi proxy restart hoặc mất state, các connection đang mở có thể bị ngắt.

Full proxy L4 không nhất thiết hiểu HTTP. Nó có thể chỉ chuyển byte stream TCP sau khi kết thúc transport ở mỗi phía.

## 7. So sánh NAT forwarding, DSR và full proxy

| Đặc điểm | NAT forwarding | DSR | Full proxy |
|---|---|---|---|
| TCP connection | Thường là một kết nối client-backend, LB theo dõi/biến đổi packet | Thường là kết nối client-backend, response đi thẳng | Hai kết nối riêng: client-proxy và proxy-backend |
| Địa chỉ đích backend | DNAT hoặc mapping tương đương | LB chọn backend qua cơ chế chuyển tiếp/encapsulation | Proxy tự mở connection đến backend |
| Đường response | Thường phải qua LB để reverse NAT | Backend trả trực tiếp về client | Response đi qua proxy |
| Client IP ở backend | Có thể giữ nếu không SNAT | Thường giữ được theo thiết kế | Backend thường thấy proxy; có thể truyền metadata riêng |
| State tại LB | NAT/flow state | Có thể cần selection/flow state tùy triển khai | TCP state cho cả hai phía |
| Điểm mạnh | Phổ biến, ít xử lý payload hơn proxy | Giảm tải chiều response qua LB | Kiểm soát phiên và policy tốt |
| Đánh đổi | Đường phản hồi phải đối xứng qua NAT node | Routing phức tạp, response bỏ qua LB | Tốn socket/state và tài nguyên proxy |

Tên gọi và chi tiết triển khai khác nhau giữa appliance, cloud load balancer, Linux IPVS, eBPF và proxy software. Luôn xác định packet path thực tế thay vì suy ra chỉ từ nhãn “L4 LB”.

## 8. TCP connection persistence

Khi TCP handshake hoàn tất, hai endpoint duy trì trạng thái connection: sequence number, ACK, cửa sổ nhận, congestion state, retransmission timer và các trạng thái đóng/mở. NAT-based load balancer hoặc stateful forwarding LB cần giữ mapping để mọi packet của connection tiếp tục đến backend đã chọn.

Ví dụ flow:

```text
Client -> VIP: SYN
LB     -> Backend A: chuyển SYN theo mapping
Backend A -> Client: SYN-ACK (qua đường LB hoặc theo topology)
Client -> Backend A: ACK

Sau đó:
Client <========== TCP data ==========> Backend A
mọi packet thuộc connection này phải duy trì mapping tương ứng.
```

Nếu packet data tiếp theo bị chuyển sang Backend B, Backend B không có state của connection A. Nó không thể tự tiếp tục byte stream TCP đó chỉ vì cùng port dịch vụ. Thông thường client sẽ thấy timeout, RST hoặc connection reset.

### Persistence khác nhau giữa connection affinity và application session

- **Connection affinity:** cùng một TCP connection tiếp tục đến cùng backend.
- **Client/IP affinity:** các connection mới từ cùng một IP được cố gắng đưa đến cùng backend trong một khoảng thời gian.
- **Cookie/session affinity:** thường là tính năng L7, dựa trên cookie hoặc session token ứng dụng; L4 thuần không đọc cookie HTTP.
- **Application session:** trạng thái đăng nhập/giỏ hàng/phiên nghiệp vụ. Nó cần được chia sẻ hoặc lưu bền vững nếu client có thể chuyển backend.

Một TCP connection được pin vào backend không bảo đảm connection tiếp theo của cùng client cũng đến backend đó. Nếu ứng dụng cần session tồn tại qua nhiều connection, hãy dùng shared session store, token stateless hoặc một cơ chế affinity có chủ đích.

## 9. UDP pseudo-session và timeout

UDP không có handshake hoặc connection state trong giao thức. Tuy nhiên, load balancer thường tạo một pseudo-session dựa trên 5-tuple sau khi thấy datagram đầu tiên.

Ví dụ:

```text
UDP 198.51.100.25:51001 -> 203.0.113.20:50000
                   |
                   v
          LB chọn Backend B
                   |
          lưu flow mapping B
                   |
       datagram tiếp theo cùng flow
                   |
                   v
             Backend B
```

Mapping UDP thường hết hạn sau một khoảng idle timeout nếu không có datagram mới. Nếu ứng dụng gửi datagram thưa hơn timeout, mapping có thể bị xóa; datagram tiếp theo có thể được phân phối sang backend khác.

Đây là lý do UDP application có session dài cần hiểu timeout của NAT/LB/firewall. Có thể cần heartbeat/keepalive có tần suất hợp lý hoặc thiết kế session có thể khôi phục trên backend khác. Heartbeat quá thường xuyên tạo tải; quá thưa có thể không giữ mapping sống.

### UDP datagram không phải lúc nào cũng là một session

Một DNS query/response có thể chỉ là một giao dịch UDP ngắn. Một game session hoặc media flow có thể tồn tại lâu và dùng nhiều datagram. Load balancer chỉ nhìn thấy tuple và timeout nếu không có protocol awareness sâu hơn. Không nên mặc định mọi UDP traffic cần affinity dài hạn.

## 10. Hashing, affinity và phân phối backend

Các thuật toán phổ biến:

- **Round robin:** chọn backend lần lượt cho mỗi flow mới.
- **Least connections:** ưu tiên backend có ít connection đang được theo dõi hơn.
- **5-tuple hash:** hash tuple để chọn backend ổn định cho flow.
- **Source IP hash:** dùng IP client để giữ các connection từ cùng địa chỉ gần cùng backend.
- **Consistent hashing:** giảm số key bị remap khi tập backend thay đổi.
- **Weighted balancing:** backend có năng lực lớn hơn nhận tỷ trọng flow cao hơn.

### 10.1. 5-tuple hash

Hash 5-tuple thường phân phối nhiều flow tốt khi client có nhiều source port. Một client mở nhiều connection có thể được đưa đến nhiều backend vì source port khác nhau.

Nhược điểm: nếu client NAT nhiều người dùng phía sau một IP và thuật toán chỉ hash source IP, tất cả có thể dồn vào một backend. Hash 5-tuple tránh một phần vấn đề này nhưng cần state/affinity đúng với flow.

### 10.2. Source IP affinity

Source IP affinity giữ các connection từ cùng địa chỉ IP ở cùng backend. Nó hữu ích khi ứng dụng có session state cục bộ nhưng không có cơ chế chia sẻ session.

Nhược điểm:

- Nhiều người dùng sau cùng một NAT/proxy có thể dồn vào một backend.
- Người dùng di chuyển mạng hoặc đổi địa chỉ có thể sang backend khác.
- Một client có thể mở quá nhiều kết nối làm backend mất cân bằng.
- Không giải quyết persistence của UDP nếu mapping hết hạn hoặc source tuple thay đổi.

### 10.3. Consistent hashing

Consistent hashing sắp key và backend trên một vòng hash hoặc cấu trúc tương tự. Khi thêm/bớt backend, chỉ một phần key cần đổi backend thay vì toàn bộ key như một số phép modulo đơn giản.

Consistent hashing giảm remapping nhưng không loại bỏ nó. Nếu backend bị xóa, các flow/key gắn với backend đó vẫn cần được chuyển hoặc chờ hết hạn. Với TCP connection đang mở, remap sang backend khác thường không thể giữ nguyên TCP state nếu backend mới không nhận được state tương ứng.

## 11. Backend health check và draining

Load balancer thường kiểm tra backend bằng TCP connect, UDP probe hoặc health endpoint theo cấu hình. Khi backend không khỏe, nó có thể ngừng chọn backend đó cho flow mới.

**Backend draining** là quá trình ngừng đưa connection mới đến backend nhưng cho connection hiện tại tiếp tục hoàn tất trong một khoảng grace period.

Quy trình thường gặp:

1. Đánh dấu backend là draining/disabled for new flows.
2. Không phân phối flow mới đến backend.
3. Cho connection hiện có tiếp tục trong thời gian drain.
4. Theo dõi số connection còn lại.
5. Khi đã hết connection hoặc đến deadline, đóng backend hoặc force terminate theo chính sách.

Với TCP, draining giúp tránh cắt ngang download, WebSocket hoặc request đang xử lý. Với UDP pseudo-session, cần giữ mapping đủ lâu hoặc thông báo ứng dụng chuyển session theo protocol; UDP không có FIN để báo kết thúc flow.

Health check thành công chỉ chứng minh một probe đã nhận phản hồi theo điều kiện probe. Nó không bảo đảm mọi request nghiệp vụ trên backend đều khỏe. Cần kết hợp health check với metric ứng dụng và giới hạn thời gian failover.

## 12. Điều gì xảy ra khi backend bị lỗi?

Nếu backend chết giữa TCP connection, load balancer không thể tự chuyển byte stream đang mở sang backend khác trừ khi kiến trúc có cơ chế đồng bộ TCP/application state đặc biệt. Thông thường connection hiện tại thất bại; client hoặc application layer phải kết nối lại và retry theo semantics an toàn.

Flow mới có thể được phân phối sang backend khỏe khác. Nhưng request đang thực hiện có thể đã được backend cũ xử lý một phần. Nếu client retry một thao tác không idempotent, giao dịch có thể bị thực hiện hai lần.

Thiết kế phục hồi nên có:

- Request ID hoặc transaction ID.
- Idempotency key cho thao tác có thể retry.
- Timeout và retry budget.
- Backoff có jitter để tránh retry storm.
- Shared session/state store nếu session phải tồn tại qua backend change.
- Phân biệt lỗi kết nối trước khi gửi request với lỗi sau khi request có thể đã được xử lý.

Với UDP, ứng dụng thường cần timeout và query lại state hoặc gửi lại request. Nếu datagram mới được map sang backend khác, backend mới phải có thể khôi phục session hoặc yêu cầu client thiết lập session lại.

## 13. Route change và asymmetric routing

**Asymmetric routing** xảy ra khi chiều đi và chiều về của flow đi qua các đường hoặc thiết bị khác nhau. Nó không luôn là lỗi trong mạng IP, nhưng có thể phá vỡ middlebox stateful.

Ví dụ NAT-based load balancer:

```text
Request:
Client -> LB-A -> Backend

Response:
Client <- Router khác <- Backend
          (bỏ qua LB-A)
```

Nếu response bỏ qua LB-A, reverse NAT có thể không được áp dụng. Client đã gửi đến VIP nhưng nhận response từ địa chỉ backend; TCP tuple không còn khớp với connection mà client mở. Client có thể bỏ packet hoặc connection thất bại.

Với full proxy, backend connection kết thúc tại proxy nên response phải quay về proxy để được chuyển sang client connection. Với DSR, response đi trực tiếp là một phần thiết kế và backend phải tạo source address phù hợp. Không thể áp một quy tắc đối xứng cho mọi kiến trúc.

### Những nguyên nhân gây đổi đường

- Routing protocol hội tụ sau khi link/router lỗi.
- ECMP hash hoặc next-hop thay đổi.
- Load balancer node failover.
- Backend subnet hoặc gateway thay đổi.
- NAT state bị xóa hoặc không được đồng bộ.
- Client đổi mạng, địa chỉ IP hoặc NAT mapping.
- Cloud route table, security group hoặc overlay network thay đổi.

Khi điều tra, phải xác định packet path thực tế ở cả hai chiều và xem thiết bị nào đang giữ state cần thiết.

## 14. Load balancer HA và đồng bộ state

Một dịch vụ load balancer có thể chạy nhiều node active/standby hoặc active/active. Khi node đang xử lý flow bị lỗi, node thay thế cần biết mapping để tiếp tục xử lý packet chiều về hoặc flow đang mở.

Một số hệ thống đồng bộ connection/NAT state giữa các node. State replication có thể giảm gián đoạn khi failover, nhưng cần xem xét:

- State được đồng bộ đồng bộ hay bất đồng bộ.
- Độ trễ replication có thể làm node standby thiếu mapping mới nhất.
- Node standby có cùng backend reachability và routing không.
- VIP được chuyển sang node mới bằng cơ chế nào.
- MAC/ARP/neighbor cache và route hội tụ mất bao lâu.
- TCP state nào được đồng bộ: mapping NAT hay cả TCP proxy state.

Đồng bộ NAT mapping không giống đồng bộ toàn bộ TCP state của full proxy. Một proxy TCP có sequence number, buffer, congestion state và hai socket riêng. Chỉ chuyển mapping 5-tuple chưa đủ để một node proxy khác tiếp tục chính xác hai kết nối đang mở.

Với nhiều ứng dụng, failover sẽ làm mất connection đang mở và client reconnect. Mục tiêu thực tế có thể là giảm thời gian phục hồi và đảm bảo retry an toàn thay vì hứa giữ mọi connection qua mọi lỗi.

## 15. NAT rebinding và thay đổi địa chỉ nguồn

Client có thể đổi source IP hoặc source port khi:

- Chuyển từ Wi-Fi sang mạng di động.
- NAT mapping hết hạn rồi được tạo lại.
- Router gia đình hoặc carrier-grade NAT cấp port khác.
- Client reconnect từ interface khác.
- Một thiết bị VPN thay đổi đường đi.

Với load balancer hash 5-tuple, thay đổi source tuple thường tạo flow mới và có thể chọn backend khác. Nếu ứng dụng gắn session với source IP/port, session cũ có thể không được nhận diện.

Không nên dùng source IP/port làm danh tính lâu dài của người dùng. Dùng session token hoặc cơ chế xác thực ở tầng ứng dụng. Với UDP, protocol cần có cách re-establish hoặc resume session khi tuple thay đổi.

## 16. QUIC path migration qua NAT và load balancer

QUIC chạy trên UDP nhưng có Connection ID (CID) để nhận diện connection ở tầng QUIC, không chỉ dựa vào 5-tuple. Điều này cho phép một QUIC endpoint có thể di chuyển connection sang địa chỉ IP/port mới trong một số điều kiện, chẳng hạn client chuyển network interface.

Khi path thay đổi, QUIC endpoint có thể xác thực path mới bằng PATH_CHALLENGE/PATH_RESPONSE trước khi dùng nó cho dữ liệu theo cách được quy định. Connection ID giúp peer tiếp tục nhận diện connection dù tuple thay đổi.

Tuy nhiên, QUIC path migration không bảo đảm mọi NAT hoặc load balancer tự hiểu CID:

- Một L4 LB hash thuần theo 5-tuple có thể đưa tuple mới đến backend khác.
- Backend mới có thể không có QUIC connection state và không thể tiếp tục connection.
- Một số triển khai dùng CID-aware routing hoặc shared/portable connection state để giữ connection ở đúng node.
- Firewall/NAT có thể có timeout UDP ngắn hoặc policy chặn tuple mới.
- Server có thể chọn không hỗ trợ migration hoặc dùng CID policy để tránh chuyển path không mong muốn.

Do đó, khi triển khai QUIC sau L4 LB, cần xác nhận cách chọn backend khi CID/tuple thay đổi, cách bảo vệ CID, UDP idle timeout và hỗ trợ path validation. Đừng suy ra rằng QUIC luôn vượt qua được mọi thay đổi mạng chỉ vì có Connection ID.

## 17. Timeout của NAT và load balancer

NAT/LB cần giải phóng flow mapping sau khi flow không còn hoạt động. Timeout quá ngắn có thể làm connection/session bị mất dù ứng dụng vẫn nghĩ nó đang mở. Timeout quá dài làm state table tăng và chiếm bộ nhớ.

Các loại timeout có thể khác nhau:

- TCP embryonic/SYN timeout cho flow chưa hoàn tất handshake.
- TCP established idle timeout cho connection đã thiết lập nhưng ít/không có traffic.
- TCP closing timeout cho FIN/RST và trạng thái kết thúc.
- UDP idle timeout cho pseudo-session không có datagram mới.
- QUIC/UDP timeout theo chính sách middlebox và trạng thái connection được nhận diện.

Giá trị cụ thể phụ thuộc sản phẩm, cloud provider, firewall và cấu hình. Không dùng một giá trị timeout chung cho mọi môi trường.

### Keepalive và heartbeat

TCP keepalive có thể giúp phát hiện peer không còn phản hồi sau một khoảng idle theo cấu hình hệ điều hành. Application heartbeat có thể phát hiện session ở tầng nghiệp vụ còn hoạt động hay không. UDP heartbeat có thể giữ NAT mapping sống nếu được gửi trước idle timeout.

Heartbeat không miễn phí: nó tiêu thụ băng thông, CPU và state. Đặt interval dựa trên timeout middlebox, quy mô client và yêu cầu phát hiện lỗi. Cần có jitter để nhiều client không đồng loạt gửi heartbeat cùng thời điểm.

## 18. Client IP preservation và PROXY protocol

Khi load balancer dùng SNAT hoặc full proxy, backend có thể chỉ thấy IP của load balancer. Nếu ứng dụng cần địa chỉ client để log hoặc áp policy, có một số lựa chọn:

- Không SNAT nếu topology cho phép response quay lại đúng LB.
- Dùng DSR nếu kiến trúc đáp ứng yêu cầu routing và source address.
- Dùng PROXY protocol giữa load balancer và backend nếu cả hai phía hỗ trợ.
- Dùng metadata riêng được proxy xác thực và ghi lại.

PROXY protocol truyền thông tin địa chỉ client ở đầu stream/connection trước dữ liệu ứng dụng theo định dạng đã thỏa thuận. Nó không phải HTTP header và không tự mã hóa hoặc xác thực nội dung. Backend chỉ nên chấp nhận PROXY protocol từ các proxy tin cậy; nếu mở trực tiếp cho client không tin cậy, client có thể giả mạo thông tin địa chỉ.

Không được đọc PROXY protocol nếu load balancer không gửi nó. Ngược lại, nếu backend chờ PROXY header nhưng LB không gửi, ứng dụng có thể hiểu nhầm byte đầu tiên của request hoặc treo chờ dữ liệu.

## 19. Chẩn đoán một TCP connection bị reset sau route change

Giả sử client kết nối VIP và truyền dữ liệu bình thường. Sau khi một router hoặc LB node failover, client nhận RST hoặc timeout.

Quy trình điều tra:

1. Ghi lại client tuple, VIP, backend trước/sau sự cố và thời điểm route change.
2. Capture SYN/ACK/data tại client, LB ingress/egress và backend nếu có thể.
3. Kiểm tra flow/conntrack mapping trước và sau failover.
4. Xác định packet sau failover đến backend cũ hay backend mới.
5. Kiểm tra node mới có mapping NAT/TCP proxy state tương ứng không.
6. Kiểm tra response có quay lại qua đúng node cần reverse NAT không.
7. So sánh sequence number/ACK để biết RST đến từ backend, LB hay middlebox.
8. Kiểm tra health check và backend draining có loại backend quá sớm không.
9. Kiểm tra TCP idle timeout và trạng thái socket ở hai endpoint.
10. Xác minh client reconnect/retry có an toàn và không thực hiện giao dịch hai lần.

RST có thể do backend không nhận diện connection, LB từ chối flow, firewall policy hoặc ứng dụng chủ động đóng. Phải xác định thiết bị tạo RST bằng MAC/IP, TTL/Hop Limit, capture tại nhiều điểm và log thiết bị; không suy ra nguồn chỉ từ nội dung RST.

## 20. Chẩn đoán UDP session bị chuyển backend

Giả sử một game client gửi UDP datagram đều đặn đến VIP. Sau một thời gian idle, datagram tiếp theo được chuyển đến backend khác và server báo không có session.

Kiểm tra:

1. Xác định 5-tuple trước và sau idle.
2. Kiểm tra UDP idle timeout trên NAT/LB/firewall.
3. Xem flow table mapping có hết hạn hay bị evict do table pressure không.
4. Xác định thuật toán affinity: 5-tuple, source IP hash hay policy khác.
5. Kiểm tra client có đổi source port/IP do NAT rebinding không.
6. Kiểm tra backend mới có thể đọc shared session store hoặc resume token không.
7. Kiểm tra heartbeat interval có ngắn hơn idle timeout đủ margin không.
8. Xem datagram có bị drop do rate limit, firewall hoặc receive buffer không.

Giải pháp có thể là điều chỉnh idle timeout, heartbeat có jitter, dùng session token để resume hoặc lưu trạng thái ở shared store. Chỉ tăng timeout không phải luôn đúng nếu state table đang chịu áp lực.

## 21. Công cụ quan sát

### Linux: socket và connection state

```bash
ss -tanp
ss -uanp
ss -tn state established
```

`ss` giúp xem socket TCP/UDP trên host và process sở hữu nếu đủ quyền. Nó không nhất thiết hiển thị toàn bộ mapping NAT của load balancer bên ngoài host.

### Linux: conntrack

Trên hệ thống dùng netfilter conntrack, có thể xem flow table bằng công cụ `conntrack` nếu đã cài và có quyền:

```bash
sudo conntrack -L
sudo conntrack -L -p tcp
sudo conntrack -L -p udp
```

Output thường chứa tuple original/reply và trạng thái/timeout. Cú pháp và trường hiển thị phụ thuộc phiên bản conntrack-tools và kernel. Trên hệ thống dùng IPVS, nftables, eBPF hoặc appliance khác, dùng công cụ tương ứng của data plane đó.

### Linux: route và packet capture

```bash
ip route get 10.0.1.21
ip route show
sudo tcpdump -ni any host 198.51.100.25
```

`ip route get` cho biết route được chọn cho một đích từ host hiện tại; nó không mô tả toàn bộ đường đi qua mạng. Capture ở cả hai interface/điểm mạng cần thiết để thấy NAT và asymmetric routing.

### Wireshark filters

| Display filter | Mục đích |
|---|---|
| `tcp.flags.syn == 1` | Tìm TCP SYN để quan sát kết nối mới |
| `tcp.flags.reset == 1` | Tìm TCP RST |
| `tcp.stream == 0` | Theo dõi một TCP stream cụ thể |
| `udp` | Hiển thị UDP datagram |
| `ip.addr == 198.51.100.25` | Lọc IPv4 packet có source hoặc destination là client ví dụ |
| `tcp.analysis.retransmission` | Tìm retransmission TCP được Wireshark nhận diện |
| `icmp` | Kiểm tra ICMP IPv4 liên quan lỗi đường đi/port unreachable |
| `icmpv6` | Kiểm tra ICMPv6, gồm thông báo Packet Too Big và lỗi IPv6 khác |

Nếu NAT thay địa chỉ ở giữa đường, cùng một flow sẽ có tuple khác nhau ở hai phía. Khi đối chiếu capture, ghi rõ điểm capture và dùng timestamp/sequence để ghép packet.

### Load balancer và cloud control plane

Tùy sản phẩm, kiểm tra:

- Backend health và trạng thái draining.
- Connection/flow count theo backend.
- New flow rate và active flow count.
- NAT/conntrack table occupancy và allocation failure.
- UDP/TCP idle timeout.
- Drop/reset reason và policy counter.
- HA role, state replication lag và failover event.
- Route table, ECMP next hop và security policy.

Không có một lệnh chung cho mọi load balancer. Dùng dashboard, API, CLI hoặc log của sản phẩm đang triển khai và đối chiếu với capture tại data plane.

## 22. Ví dụ kiến trúc và lựa chọn

### Dịch vụ HTTPS nội bộ

Một TCP L4 LB DNAT VIP port 443 đến các backend. Nếu backend cần thấy IP client, có thể không SNAT nhưng phải thiết kế route phản hồi quay qua LB. Nếu chọn full proxy, backend thấy proxy IP; có thể dùng PROXY protocol để truyền client address trong mạng tin cậy.

### Dịch vụ game UDP

L4 LB dùng 5-tuple affinity để giữ datagram của một client flow ở cùng backend. UDP idle timeout phải phù hợp với heartbeat/game traffic. Nếu client đổi NAT mapping, session layer cần cho phép resume hoặc backend mới phải truy cập shared state.

### Dịch vụ media QUIC

QUIC endpoint có thể thay đổi path và tuple. Nếu L4 LB chỉ hash 5-tuple, tuple mới có thể chọn backend khác. Có thể cần CID-aware routing, shared connection state hoặc policy giới hạn migration; cần kiểm tra hỗ trợ cụ thể của LB và QUIC stack.

### Triển khai backend mới

Đưa backend mới vào pool sau khi health check đạt. Để backend cũ ở trạng thái draining, không nhận flow mới, đợi connection cũ kết thúc hoặc đến drain deadline. Sau đó loại backend. Với UDP session dài, phải có cách xử lý pseudo-session không có FIN.

## 23. Những nhầm lẫn thường gặp

- **“L4 load balancer luôn đọc HTTP.”** Không. L4 chủ yếu dùng IP, port và protocol; đọc URL/cookie là chức năng L7.
- **“Cùng một client IP luôn đến cùng backend.”** Không. Điều này chỉ đúng nếu policy source-IP affinity được bật và mapping còn hiệu lực.
- **“Cùng TCP port nghĩa là cùng connection.”** Không. Connection được phân biệt bởi tuple và protocol state; source port cũng quan trọng.
- **“Có thể chuyển TCP connection đang mở sang backend khác bằng cách đổi NAT mapping.”** Thông thường không. Backend mới không có TCP state của connection cũ.
- **“UDP không có connection nên LB không cần state.”** Không. LB thường tạo pseudo-session/flow mapping với timeout để giữ datagram cùng flow ở một backend.
- **“UDP pseudo-session có FIN để báo kết thúc.”** Không. Mapping thường hết hạn theo idle timeout hoặc chính sách LB.
- **“SNAT và DNAT giống nhau.”** Không. DNAT thay đích; SNAT thay nguồn và ảnh hưởng đường response/client IP visibility.
- **“DSR và full proxy cùng cách xử lý response.”** Không. DSR thường cho response đi trực tiếp; full proxy chuyển response qua proxy trên connection riêng.
- **“Health check failover bảo toàn request đang chạy.”** Không. Backend chết giữa request thường làm connection hiện tại thất bại; ứng dụng cần retry an toàn.
- **“State replication NAT đồng nghĩa proxy có thể tiếp tục mọi TCP connection.”** Không. Full proxy còn có hai TCP state machine, buffer và sequence state.
- **“QUIC Connection ID khiến mọi L4 LB tự xử lý migration.”** Không. LB phải hỗ trợ routing theo CID hoặc kiến trúc state tương ứng; hash 5-tuple thuần có thể remap.
- **“Asymmetric routing luôn sai.”** Không. Nó có thể hợp lệ ở mạng stateless hoặc DSR, nhưng gây lỗi khi bỏ qua middlebox cần state/reverse NAT.
- **“TIME_WAIT là flow mapping NAT.”** Không. TIME_WAIT là TCP state ở endpoint; NAT/LB flow mapping là state riêng của middlebox.

## 24. Bài thực hành

1. **Đọc 5-tuple:** bắt một TCP connection đến VIP trong lab. Ghi source/destination IP, port và protocol trước/sau load balancer nếu có capture ở hai phía.
2. **Quan sát DNAT/SNAT:** triển khai NAT lab hoặc dùng môi trường mô phỏng được cấp phép. So sánh tuple ở client side và backend side; xác định trường nào thay đổi.
3. **Kiểm tra response path:** dùng route table và capture để xác nhận response quay qua NAT node khi kiến trúc yêu cầu reverse translation.
4. **So sánh TCP và UDP affinity:** tạo nhiều flow TCP và UDP, xem thuật toán chọn backend. Dừng một UDP sender lâu hơn idle timeout rồi gửi lại và quan sát mapping mới.
5. **Thử backend drain:** đánh dấu backend không nhận flow mới nhưng giữ connection hiện tại. Quan sát active connection giảm trước khi loại backend.
6. **Mô phỏng backend failure:** trong lab, ngắt backend đang phục vụ một TCP connection. Ghi nhận connection hiện tại thất bại và client cần reconnect; kiểm tra retry có tránh xử lý giao dịch hai lần không.
7. **Kiểm tra asymmetric route:** thay đổi route trong lab hoặc mô phỏng hai gateway. Capture hai chiều để xác định packet response có bỏ qua middlebox stateful không.
8. **QUIC path change:** dùng công cụ/ứng dụng QUIC trong môi trường thử nghiệm để quan sát CID và tuple khi đổi interface. Xác minh LB có giữ connection ở đúng backend hay không.
9. **Theo dõi timeout:** đo thời gian flow UDP idle trước khi mapping hết hạn. So sánh với heartbeat interval và ghi lại tác động đến session.

Chỉ thử nghiệm trên mạng và load balancer bạn được phép quản trị. Không thay đổi route, NAT, health check hoặc backend của dịch vụ production chỉ để tái hiện lỗi. Ghi lại topology, tuple, timeout, backend selection và điểm capture cho mỗi thử nghiệm.

## 25. Kiểm tra mức độ nắm vững

Trước khi chuyển sang nội dung NAT/middlebox tiếp theo, hãy tự trả lời:

- [ ] L4 load balancer thường dựa trên thông tin nào để chọn backend?
- [ ] 5-tuple gồm những trường nào?
- [ ] Vì sao các packet của một TCP connection phải đến backend có đúng state?
- [ ] Connection tracking lưu những thông tin gì?
- [ ] DNAT và SNAT khác nhau ra sao?
- [ ] DSR và full proxy khác nhau ở đường response và TCP state như thế nào?
- [ ] TCP connection persistence khác application session persistence ra sao?
- [ ] Vì sao UDP cần pseudo-session/idle timeout ở nhiều load balancer?
- [ ] Source IP affinity có thể làm mất cân bằng khi client nằm sau NAT như thế nào?
- [ ] Backend draining bảo vệ connection hiện tại ra sao?
- [ ] Vì sao backend failure thường làm TCP connection hiện tại thất bại?
- [ ] Asymmetric routing có thể phá reverse NAT như thế nào?
- [ ] State replication NAT khác đồng bộ full-proxy TCP state ra sao?
- [ ] QUIC Connection ID giúp path migration thế nào và vì sao LB vẫn cần hỗ trợ?
- [ ] Dùng conntrack, `ss`, Wireshark và log LB để tìm lỗi mapping ra sao?

Bạn đã nắm vững chủ đề khi có thể lần theo một flow từ client qua VIP đến backend và chiều về, giải thích mapping được giữ ra sao, dự đoán tác động của route/backend change và xác định được vì sao TCP connection hoặc UDP session bị gián đoạn.

## Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| L4 load balancer | Thiết bị phân phối flow dựa trên thông tin IP và transport như TCP/UDP |
| VIP | Virtual IP đại diện cho dịch vụ load-balanced |
| 5-tuple | Source IP, source port, destination IP, destination port và protocol |
| Flow affinity | Duy trì mapping để packet cùng flow đến cùng backend |
| Connection tracking | Theo dõi trạng thái flow/connection và mapping NAT |
| DNAT | Destination NAT; thay địa chỉ/port đích |
| SNAT | Source NAT; thay địa chỉ/port nguồn |
| DSR | Direct Server Return; backend trả response trực tiếp về client |
| Full proxy | Proxy kết thúc connection phía client và tạo connection riêng đến backend |
| Persistence | Chính sách giữ client/flow ở backend theo một tiêu chí và thời gian nhất định |
| Consistent hashing | Hash giảm số key bị remap khi tập backend thay đổi |
| Backend draining | Ngừng nhận flow mới nhưng cho flow hiện tại hoàn tất trong thời gian cho phép |
| Asymmetric routing | Hai chiều của flow đi qua các đường/thiết bị khác nhau |
| UDP pseudo-session | Mapping flow UDP do middlebox tạo và duy trì theo timeout |
| NAT rebinding | Tuple NAT của client thay đổi, thường là source port hoặc địa chỉ |
| QUIC Connection ID | Định danh connection QUIC độc lập với 5-tuple mạng hiện tại |
| Path migration | Chuyển connection QUIC sang path/tuple mới sau khi xác thực path |
| PROXY protocol | Cách proxy truyền metadata địa chỉ client đến backend trong môi trường tin cậy |
