# Kiểm tra đường về và thiết bị giữ trạng thái khi định tuyến bất đối xứng

## Mục tiêu bài học

Trong chương **NAT và conntrack** của mô-đun **NETWORK_TROUBLESHOOTING**, bài học này rèn cách xác minh **gói phản hồi có trở về qua đúng đường và đúng thiết bị đang giữ trạng thái kết nối hay không**. Đây là bước thường bị bỏ qua khi người điều tra thấy SYN đến đích hoặc firewall báo `ALLOW` nhưng client vẫn timeout.

Một phiên TCP không chỉ có gói **chiều đi**. Khi mạng có nhiều router, ECMP, VPN, firewall stateful, NAT hoặc load balancer, **đường về** có thể khác đường đi. Sự bất đối xứng không phải lúc nào cũng là lỗi; nó trở thành vấn đề khi một thiết bị cần **state/mapping của hai chiều**, hoặc khi **source validation, policy hay route** không cho phép gói quay lại.

Sau khi học, bạn có thể:

- Vẽ **đường đi, đường về**, ranh giới NAT và thiết bị giữ state cho **một flow cụ thể** với IP/port trước–sau translation.
- Phân biệt **asymmetric routing hợp lệ**, **định tuyến bất đối xứng gây mất session** và **kiến trúc Direct Server Return (DSR) có chủ đích**.
- Giải thích vai trò của Linux **netfilter conntrack**, original/reply tuples, TCP state, các cờ `[UNREPLIED]`, `[ASSURED]` và NAT mappings ở mức khái niệm.
- Kiểm tra route chiều về theo **source IP mà đích thực sự nhìn thấy**, thay vì theo IP client ban đầu khi đã SNAT.
- Phân tích **SYN đến nhưng SYN-ACK không về**, response đi sai firewall, RST/ICMP reject và gói bị drop do thiếu state hoặc `rp_filter`.
- Dùng `ip route`, `ip rule`, `ip neigh`, `ss`, `conntrack`, `tcpdump`, Wireshark, firewall/NAT logs và bản ghi route change để kiểm định giả thuyết.
- Chọn phép thử ít gây gián đoạn, không flush conntrack, không đổi policy/route khi chưa có bằng chứng; kiểm tra lại DNS, TCP, TLS, HTTP/gRPC sau khắc phục.

> **Nguyên tắc xuyên suốt:** “Đích đã nhận SYN” không có nghĩa “client sẽ nhận SYN-ACK”. Hãy tìm **gói ở hai hướng**, xác định **ai giữ state**, **địa chỉ thực ở mỗi ranh giới** và **đường trả lời nào đã được quan sát**.

## 1. Một kết nối có hai chiều nhưng không nhất thiết cùng đường vật lý

Một kết nối TCP phổ biến:

```text
Client A                                         Server B
10.10.1.15:51500                                10.30.0.20:443

  | ---------------------- SYN --------------------> |
  | <------------------- SYN,ACK ------------------- |
  | ---------------------- ACK --------------------> |
  | ----------- request/application data ----------> |
  | <---------- response/application data ---------- |
```

Sơ đồ trên mới mô tả **hai TCP endpoints**. Trên mạng thực, mỗi gói được chuyển tiếp qua một số router/firewall dựa trên **route lookup tại từng chặng**, policy routing, ECMP, VRF, NAT, proxy và trạng thái của thiết bị. Không có quy tắc IP tổng quát nào bắt buộc mọi gói từ B về A phải đi qua đúng những router đã nhận gói từ A.

### 1.1. Ví dụ định tuyến bất đối xứng

```text
                       CHIỀU ĐI
       +---------- FW-A (giữ state) -------- R1 ----------+
       |                                                 |
Client A                                               Server B
       |                                                 |
       +---------- FW-B (không có state) ------ R2 --------+
                       CHIỀU VỀ
```

Nếu FW-A là firewall stateful và FW-B yêu cầu gói thuộc một session đã biết, gói SYN-ACK/response quay về qua FW-B có thể bị coi là không có trạng thái hợp lệ và bị drop. Nhưng nếu FW-B áp chính sách stateless phù hợp, hoặc hai firewall **đồng bộ session state thực sự**, đường bất đối xứng có thể vẫn hoạt động.

Vì vậy, **“asymmetric” là mô tả topology/forwarding**, chưa phải chẩn đoán nguyên nhân. Muốn kết luận phải xác minh thiết bị nào đòi state, gói đi vào interface nào, rule nào có hiệu lực, các state được tạo/đồng bộ hay không.

### 1.2. Ba lớp cần theo dõi riêng

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| **Forwarding/routing** | Packet có route đi/route về nào trên mỗi hop? | B về A qua FW-B thay vì FW-A |
| **Stateful inspection/translation** | Thiết bị nào ghi session, conntrack, NAT mapping; reply có khớp không? | FW-A có mapping SNAT, FW-B không có |
| **Ứng dụng/kết quả** | TCP/TLS/HTTP hay gRPC có hoàn tất không? | SYN-ACK bị drop nên không có TLS ClientHello |

Không được bỏ qua lớp route khi chỉ nhìn một dòng conntrack, hoặc quy lỗi firewall khi TCP/TLS đã tốt nhưng HTTP backend chậm.

## 2. Đường về khác đường đi khi nào?

Các nguyên nhân phổ biến:

- **ECMP:** router dùng nhiều next hop có chi phí tương đương; hash chiều đi và chiều về không nhất thiết chọn cùng nhánh.
- **BGP/OSPF thay đổi:** một route hoặc link thay đổi khiến return traffic chọn đường khác.
- **Policy-based routing:** route phụ thuộc source IP, interface đến, mark, VRF hoặc routing table.
- **Multi-homing:** server có nhiều NIC/gateway; return traffic đi qua interface khác.
- **VPN/tunnel/overlay:** route đến prefix từ vùng trong VPN có thể khác đường Internet công khai.
- **NAT và load balancer:** địa chỉ bị đổi tại một điểm, làm return destination là public/SNAT address hoặc VIP có tuyến riêng.
- **Failover/active-active firewall:** gói chiều đi và chiều về có thể tới các firewall khác, state chưa đồng bộ kịp.
- **Cloud/cluster networking:** service VIP, SNAT node, egress gateway, CNI/eBPF policy tạo những điểm quan sát không trùng với máy ứng dụng.

Không cần suy rằng bất đối xứng luôn gây sự cố. Câu hỏi chính là **đường đó có đi qua đúng nơi cần chuyển đổi địa chỉ và áp stateful policy hay không?**

### 2.1. Đường “dự kiến” chưa chắc là đường thực của flow

`ip route get` cho quyết định kernel dự kiến trong ngữ cảnh lệnh; traceroute cho các router **đã trả lời probe** chứ không chứng minh từng gói TCP ứng dụng đi như vậy. Khi ECMP hash theo flow, traceroute UDP với cổng thay đổi có thể mô tả nhánh khác TCP 443.

Để xác định flow thật, cần ghép:

1. IP nguồn/đích và port của **kết nối ứng dụng**.
2. Bảng route/rule/FIB **trên đúng router/namespace**.
3. Packet capture trên interface chiều đi **và chiều về**.
4. NAT/conntrack/session logs từ thiết bị stateful.
5. Timestamp khi có failover hoặc route change.

## 3. Sơ đồ cần vẽ: cả hai hướng và từng ranh giới NAT

Trước khi chạy lệnh, viết một sơ đồ mức logic:

```text
CLIENT                         STATEFUL EDGE                      SERVER
10.10.1.15                     FW-A/NAT                          203.0.113.80
    |                              |                                   |
    | SYN 10.10.1.15:51500         |                                   |
    | -> 203.0.113.80:443          |                                   |
    +----------------------------->|  SNAT thành                      |
    |                              | 198.51.100.25:62011              |
    |                              +---------------------------------->|
    |                              |                                   |
    |          chiều về dự kiến:   |<---- SYN,ACK tới 198.51.100.25 ---+
    |          reverse SNAT        |                                   |
    |<-----------------------------+                                   |
```

Sơ đồ **chưa đủ** nếu không ghi điểm trả về. Nếu SYN-ACK đi qua FW-B thay vì FW-A, nơi mapping `198.51.100.25:62011` có thể không tồn tại hoặc route/policy không cho quay về client.

### 3.1. Mẫu bảng cho một flow

| Giai đoạn | Source IP:port | Destination IP:port | Điểm quan sát |
|---|---|---|---|
| Trước SNAT | `10.10.1.15:51500` | `203.0.113.80:443` | Client / FW-A inside |
| Sau SNAT | `198.51.100.25:62011` | `203.0.113.80:443` | FW-A outside |
| Reply trước reverse NAT | `203.0.113.80:443` | `198.51.100.25:62011` | Phía WAN trước FW-A |
| Reply sau reverse NAT | `203.0.113.80:443` | `10.10.1.15:51500` | FW-A inside / client |

Đây là **ví dụ SNAT**; source port có thể được NAT giữ nguyên hoặc thay đổi theo mapping. Không tự giả định mọi SNAT phải đổi port. Nếu dùng DNAT, proxy hoặc L4 load balancer, cần bảng khác.

### 3.2. Gắn nhãn cho các thành phần

Trên sơ đồ nên phân biệt:

- **Routing-only:** chuyển tiếp IP, không nhất thiết giữ session.
- **Stateful firewall:** kiểm tra session/conntrack theo policy.
- **NAT gateway:** chuyển đổi IP/port, phụ thuộc mapping ở đường về trong thiết kế thông thường.
- **L4 NAT load balancer:** đổi destination/source theo mode và cần reverse translation tùy cấu hình.
- **TCP/L7 proxy:** kết thúc một TCP connection và mở một connection **khác**, tạo state độc lập mỗi đoạn.
- **Stateless ACL:** không cần session nhưng có thể có rule hướng ngược khác.
- **HA firewall cluster:** có hoặc không có session sync; không mặc định “cùng cluster” là đồng bộ đầy đủ.

## 4. Conntrack giữ trạng thái gì?

**Connection tracking (conntrack)** trong netfilter Linux theo dõi trạng thái các flow ở tầng IP/transport để hỗ trợ stateful firewalling, NAT và một số tính năng khác. Một entry có thể chứa:

- Protocol: TCP/UDP/ICMP…
- **Original tuple:** hướng flow được conntrack thấy khi tạo entry, với source/destination IP, protocol, port hoặc định danh thích hợp.
- **Reply tuple:** tuple dự kiến/quan sát cho chiều trả lời.
- **State/protocol-specific state:** như SYN_SENT, SYN_RECV, ESTABLISHED, FIN_WAIT… cho TCP theo góc nhìn conntrack.
- **Timeout/expiry:** thời gian tồn tại còn lại theo trạng thái và hoạt động.
- **Status flags:** ví dụ đã thấy reply, đã assured; cờ NAT/offload tùy nền tảng.
- Zone, mark, counters hoặc metadata khác tùy cấu hình/kernel/tool.

Đừng nhầm **conntrack state** với **socket TCP state** của ứng dụng: `ss` có thể báo `ESTABLISHED` trên client trong khi conntrack entry ở NAT gateway đã hết hạn hoặc không nằm trên đường về. Ngược lại conntrack có thể còn entry khi ứng dụng đã đóng.

### 4.1. Original và reply tuples không luôn là hai chuỗi đảo ngược đơn giản

Không có NAT:

```text
Original: 10.10.1.15:51500 -> 203.0.113.80:443 TCP
Reply:    203.0.113.80:443 -> 10.10.1.15:51500 TCP
```

Khi có SNAT:

```text
Original theo hướng bắt đầu:
  10.10.1.15:51500 -> 203.0.113.80:443

Reply theo tuple mà NAT gateway có thể cần nhận:
  203.0.113.80:443 -> 198.51.100.25:62011

Reverse NAT:
  Đích reply 198.51.100.25:62011 -> 10.10.1.15:51500
```

Dạng output `conntrack -L` phụ thuộc kernel/tool và các trường được in; **không đọc hai tuple như hai kết nối riêng**. NAT state/mapping là một phần quan trọng để reply được sửa địa chỉ rồi chuyển về đúng client.

### 4.2. NEW, ESTABLISHED, RELATED, INVALID và UNTRACKED

Một số policy dùng `ct state` (nftables) hoặc `--ctstate` (iptables). Ý nghĩa tổng quát:

| Trạng thái | Ý nghĩa gần đúng | Cần lưu ý |
|---|---|---|
| `NEW` | Packet/flow bắt đầu hoặc chưa thấy reply theo conntrack | Không đồng nhất với TCP SYN trong mọi tình huống, tùy protocol và cấu hình |
| `ESTABLISHED` | Conntrack đã thấy traffic hai chiều trong flow | Không chứng minh HTTP/TLS đã hoàn tất |
| `RELATED` | Một kết nối hoặc thông điệp có quan hệ với flow đã biết | Ví dụ một số ICMP errors liên quan đến flow |
| `INVALID` | Packet không thể gắn vào state hợp lệ theo điều kiện xử lý | Có nhiều nguyên nhân: asymmetry, sequence, timeout, malformed, resource pressure… |
| `UNTRACKED` | Packet bị loại khỏi conntrack bằng policy hoặc cơ chế khác | Không suy là lỗi nếu hệ thống chủ ý dùng stateless/notrack |

**Quan trọng:** Với TCP, Linux conntrack có cơ chế theo dõi kết nối đang diễn ra, cấu hình như `nf_conntrack_tcp_loose` có thể ảnh hưởng khả năng “pickup” flow từ những packet không phải SYN. Vì vậy không thể khẳng định “SYN-ACK tới firewall không có state chắc chắn luôn INVALID và bị drop” trên **mọi kernel/config**. Phải xem **state thực, rule thực và drop counter/log thực**.

### 4.3. [UNREPLIED] và [ASSURED] nói điều gì?

Trong output `conntrack -L` Linux thường gặp:

- `[UNREPLIED]`: cho biết conntrack **chưa thấy traffic chiều reply** phù hợp với entry.
- `[ASSURED]`: trạng thái được đánh dấu đủ tin cậy theo cơ chế conntrack, thường sau một mức trao đổi phù hợp, ảnh hưởng ưu tiên retention/timeout trong một số điều kiện.

Không biến các flag thành mô tả ứng dụng: `[ASSURED]` không chứng minh HTTPS thành công hay backend đã nhận HTTP. `[UNREPLIED]` có thể do reply không tới thiết bị, do đường bất đối xứng hoặc do filter/điểm quan sát — không tự chỉ ra chặng nào rơi gói.

## 5. Source NAT: vì sao đường về phải khớp mapping?

### 5.1. SNAT khi client ra mạng ngoài

Giả định:

```text
Private client: 10.10.1.15:51500
SNAT gateway : 198.51.100.25:62011
Public server: 203.0.113.80:443
```

Server nhìn thấy peer `198.51.100.25:62011` và trả lời tới peer đó. Để client nhận được reply trên socket `10.10.1.15:51500`, thành phần sở hữu NAT state phải áp **reverse translation** và forward về client.

Khi có hai edge gateways:

```text
Client 10.10.1.15
       |
       +-- chiều đi -> FW-A/SNAT 198.51.100.25 -> Server
       |
       +<- chiều về <- FW-B ? <- reply tới 198.51.100.25
```

Cần xác minh liệu **địa chỉ SNAT** được route về FW-A hay FW-B, có state sharing/HA failover không và FW-B có biết mapping hay không. Trong thiết kế bình thường, reply cần tới nơi có khả năng reverse SNAT; nhưng **thiết kế distributed NAT hoặc synchronized state** có thể khác.

### 5.2. Nhầm địa chỉ nguồn làm sai phép đo

Nếu đích chỉ ghi nhận source `198.51.100.25` thì chạy route lookup trên server về `10.10.1.15` chưa trả lời đúng câu hỏi. Trong flow đã SNAT, đích thực sự gửi reply về `198.51.100.25`.

Để tìm đường về:

1. Xác định IP/port source **mà server hoặc LB thấy** sau SNAT.
2. Trên network namespace/router phía server, tra route tới **địa chỉ này**.
3. Trên firewall/NAT owner, xem mapping từ external source trở lại client private.
4. Theo dấu gói trở về client sau reverse NAT.
5. Nếu có proxy TCP/L7, vẽ **một flow khác**: server trả về proxy, rồi proxy gửi response trên downstream socket của client.

### 5.3. Hết NAT state sau idle

Giả sử TCP socket hai đầu vẫn `ESTABLISHED` nhưng firewall xóa mapping sau một thời gian rỗi. Packet mới trên cùng TCP flow có thể bị drop, reset, xử lý như flow mới hoặc gặp policy khác tùy thiết bị. Đây là trường hợp **state timeout** chứ chưa chắc do định tuyến bất đối xứng.

Muốn phân biệt:

- Nếu reply **đi qua cùng NAT owner** nhưng mapping đã hết, tìm session expiry/event và timer.
- Nếu reply **không đi qua NAT owner**, xem route/NAT ownership/HA path.
- Nếu cả hai diễn ra sau failover, có thể là **chuyển tuyến kèm thiếu state synchronization**.
- Nếu fresh TCP mới thành công còn TCP cũ thất bại sau idle, ưu tiên so sánh 5-tuple, timeout và packet capture.

Không tăng NAT timeout chỉ dựa trên một gói retransmit. Cần số liệu về session table capacity, connection churn và ảnh hưởng tài nguyên.

## 6. DNAT/VIP và đường về của backend

Một gateway hoặc LB có thể nhận kết nối tới **public VIP** rồi làm destination NAT:

```text
Client 192.0.2.10:51800
       |
       | TCP -> 203.0.113.80:443 (VIP)
       v
FW/LB thực hiện DNAT
       |
       | TCP -> 10.30.0.20:8443 (backend)
       v
Backend 10.30.0.20:8443
```

Trong mô hình NAT-based LB, reply của backend thường cần được **dịch ngược** để client thấy source thuộc VIP đã kết nối. Nếu backend gửi reply trực tiếp với source private `10.30.0.20:8443` ra client, TCP tuple có thể không khớp connection mong đợi và packet không tới được client.

### 6.1. DNAT không đồng nghĩa proxy

DNAT có thể đổi destination IP/port nhưng tiếp tục forward packet của **cùng kết nối TCP** theo mô hình NAT. Một L7 reverse proxy **kết thúc TCP/TLS client** và mở một upstream connection mới đến backend; ở đó việc “đường về từ backend” là tới **địa chỉ proxy**, không phải TCP client ban đầu.

Khi điều tra, hỏi **LB hoạt động ở mode NAT, DSR, TCP proxy hay HTTP reverse proxy**. Không áp dụng cùng giả định return path cho mọi LB.

### 6.2. Direct Server Return (DSR) có thể là bất đối xứng hợp lệ

Một số thiết kế **Direct Server Return** chủ động cho request đi qua load balancer, còn response từ server **trở trực tiếp tới client**, không quay lại LB. Để hoạt động, backend và routing phải được thiết kế để sử dụng VIP/source address phù hợp và nhận diện kết nối đúng. Trong DSR, việc response bypass LB **không nhất thiết là lỗi**.

```text
Client ----> Load balancer ----> Backend
   ^                              |
   +--------- direct reply -------+
```

Tuy nhiên, firewall/NAT khác trên đường vẫn có thể yêu cầu stateful inspection. Nếu một firewall stateful bắt buộc có flow state nhưng reply đi qua firewall khác, DSR có thể bị chặn ở ranh giới đó. Vì vậy, xác định thiết kế **được kỳ vọng** trước khi ép routing đi qua LB.

## 7. Stateful firewall: nơi nào có và nơi nào không có session state?

### 7.1. Hai firewall độc lập

```text
                  R1 ---> FW-A ---> Network B
Client A ---------+                         |
                  |                         Server B
                  +<--- FW-B <--- R2 --------+
```

Nếu FW-A lưu state khi thấy SYN và FW-B không thấy SYN, FW-B có thể coi SYN-ACK/ACK/data là traffic không thuộc session hợp lệ. Nhưng hành vi còn tùy **rule, policy, cơ chế pickup, sequence validation và session sync**. Đừng đặt tên `INVALID` cho một packet nếu chưa đo thực tế.

Cần kiểm tra:

- FW-B có nhận reply packet không?
- Nó phân loại traffic là state nào, match rule nào, drop reason nào?
- FW-A có entry cho flow không, tuple trước–sau NAT là gì?
- Có chế độ **asymmetric routing support** hoặc state sync đang bật không? Có thực sự đồng bộ entry kịp không?
- Route đối xứng có phải yêu cầu của thiết kế hay chỉ là một phương án xử lý?

### 7.2. Firewall HA active-passive và active-active

| Kiểu triển khai | Điều cần kiểm tra |
|---|---|
| **Active-passive** | Khi failover, state/NAT mappings có đồng bộ sang node mới không? Gói cũ có được tiếp tục không? |
| **Active-active** | Flow stickiness, session ownership, state synchronization, ECMP và return routing có nhất quán không? |
| **Hai firewall không cùng cụm** | Không giả định chia sẻ state hoặc NAT mapping |
| **Firewall stateless/ACL** | Có thể cho phép route bất đối xứng nếu rule hai chiều và routing đúng |
| **Cloud-managed stateful firewall** | Hành vi flow tracking và zone/attachment do nền tảng quyết định; tra logs và cấu hình hiệu lực |

Một cặp firewall có cùng hostname thương mại, cùng cluster hoặc cùng rule base **không tự bảo đảm stateful session đã được đồng bộ**. Chỉ xác nhận bằng session table/counters/log và kết quả packet sau failover.

### 7.3. Allow không đồng nghĩa forward thành công

Một log `ALLOW` có thể là quyết định policy tại một hook/point, chưa có bằng chứng packet đã ra interface bên kia hoặc reply đã được nhận. Một gói có thể bị drop bởi:

- Conntrack state check ở một hook/rule khác.
- Reverse-path filtering (`rp_filter`).
- Route lookup không tìm được next hop.
- NAT translation không có entry.
- Security policy ở router/LB khác.
- Interface/tunnel down hoặc MTU/PMTUD.
- Backend không nghe hoặc application từ chối.

Do đó khi log báo allow, vẫn phải **capture ingress/egress** tại thiết bị cùng timestamp và cùng tuple nếu được phép.

## 8. Linux conntrack: các lệnh quan sát an toàn

Các lệnh ở đây dành cho hệ thống Linux dùng netfilter conntrack; quyền và chương trình cài đặt tùy môi trường. **Chỉ đọc/giám sát**, không thực hiện flush, delete state hoặc thay đổi sysctl/rules trong lúc thu bằng chứng.

### 8.1. Liệt kê conntrack entries cho flow cụ thể

```bash
# Xem mẫu entry TCP trong network namespace nơi conntrack hoạt động.
sudo conntrack -L -p tcp

# Hạn chế theo source/destination của hướng ORIGINAL nếu tool hỗ trợ.
sudo conntrack -L -p tcp \
  --orig-src 10.10.1.15 \
  --orig-dst 203.0.113.80

# Có thể lọc thêm theo địa chỉ/port với tùy chọn tương ứng của phiên bản.
# Đọc help/conntrack --help trên máy nếu option không được hỗ trợ.
```

Ở production lưu lượng cao, `conntrack -L -p tcp` có thể tạo output rất lớn và tốn tài nguyên. Chỉ dùng trong cửa sổ được phép, ưu tiên bộ lọc và dữ liệu log có sẵn. Tool có thể yêu cầu quyền `CAP_NET_ADMIN`. Nếu conntrack được thực hiện trên **firewall hoặc node khác**, đọc trên client không cho state của thiết bị đó.

### 8.2. Ví dụ output conntrack có SNAT

Ví dụ khái niệm (cú pháp/flag có thể khác theo kernel và tool):

```text
tcp 6 431999 ESTABLISHED
  src=10.10.1.15 dst=203.0.113.80 sport=51500 dport=443
  src=203.0.113.80 dst=198.51.100.25 sport=443 dport=62011
  [ASSURED]
```

Hai phần `src/dst` không phải hai packet capture. Chúng mô tả **original và reply tuples** mà conntrack quản lý; reply tuple chứa địa chỉ/port public NAT mà server cần gửi tới. Để xác minh mapping, đối chiếu tool/output và NAT rule/session table cụ thể ở đúng thiết bị.

Nếu thấy `[UNREPLIED]` trong entry của flow vừa gửi SYN, conntrack chưa nhận reply phù hợp. **Không kết luận chắc chắn server không gửi SYN-ACK**; nó có thể đi đường khác.

### 8.3. Xem số lượng và counter

```bash
# Trạng thái table theo namespace/kernel đang dùng.
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max

# Bộ đếm conntrack theo CPU hoặc tổng hợp tùy tool/kernel.
sudo conntrack -S

# Các timeout và option TCP tracking được cấu hình.
sysctl net.netfilter.nf_conntrack_tcp_timeout_established
sysctl net.netfilter.nf_conntrack_tcp_loose
```

`nf_conntrack_count` gần `nf_conntrack_max` có thể gợi ý áp lực bảng state; tuy nhiên tỷ lệ cao **chưa đủ chứng minh** connection nào bị drop. Cần kết hợp counter lỗi insert/drop, kernel logs, firewall logs và tình trạng thật của flow.

`nf_conntrack_tcp_timeout_established` là timer state của **conntrack trên Linux**, không phải timeout của application socket hoặc HTTP proxy. Giá trị mặc định thay đổi theo môi trường và có thể bị override theo zone/thiết bị. Không tự chỉnh để “giữ TCP sống” khi nguyên nhân thực là asymmetric return path.

### 8.4. Event monitoring có phạm vi

```bash
# Theo dõi thay đổi conntrack nếu được phép; có thể nhiều sự kiện.
sudo conntrack -E -p tcp
```

`conntrack -E` là giám sát sự kiện, có thể tạo rất nhiều output và chịu giới hạn event delivery/buffer. Chỉ chạy ngắn trong môi trường được cấp phép hoặc dùng cơ chế log chọn lọc của firewall. **Không chạy `conntrack -F`, `conntrack -D` để thử sửa lỗi**: flush/delete sẽ phá state của các flow khác và có thể gây gián đoạn hệ thống.

### 8.5. Network namespace, zone và đường dữ liệu thay thế

Conntrack state phụ thuộc **network namespace**, zone và datapath đang sử dụng. Trên host Kubernetes, proxy/CNI eBPF hoặc thiết bị offload có thể dùng state tracking không hiển thị đầy đủ qua `conntrack -L` mặc định. Một số flow có thể offload hoặc bypass netfilter theo kiến trúc.

Nếu không thấy entry:

1. Đang đọc **đúng router/firewall/node/namespace** chưa?
2. Flow có đi qua datapath conntrack này không?
3. Có zone riêng, NOTRACK hoặc eBPF/service mesh thay thế không?
4. Entry đã hết hạn trước khi bạn đọc chưa?
5. Packet có tới thiết bị này theo route thực không?

**Không có entry tại một host ngẫu nhiên** không chứng minh toàn hệ thống không tracking.

## 9. Xác minh route chiều về theo source IP thực

### 9.1. Trên Linux server

```bash
# Địa chỉ/interface và các route/rule hiệu lực.
ip -br -4 address
ip -4 rule show
ip -4 route show table all

# Server kết nối trực tiếp, trả về client private (không SNAT).
ip -4 route get 10.10.1.15

# Với SNAT, server thực sự trả về public IP nguồn.
ip -4 route get 198.51.100.25

# Nếu có nhiều địa chỉ nguồn, kiểm tra route theo source.
ip -4 route get 198.51.100.25 from 203.0.113.80

# Khi dùng VRF/table, phải chạy trong đúng ngữ cảnh, theo hệ thống.
```

Route lookup từ server có thể cho:

```text
198.51.100.25 via 10.30.0.1 dev eth1 src 10.30.0.20
```

Đây là **route dự kiến**, không chứng minh gói đã tới FW-A. Để biết packet thật, capture trên `eth1` và router next hop, đối chiếu tuple. Trên server có `iptables/nftables`, egress routing/marking, container hoặc reverse proxy, kết quả của một lệnh không kèm context có thể khác traffic thực.

### 9.2. VRF, policy routing và ECMP

Nếu route phụ thuộc source/mark/VRF:

```bash
ip rule show
ip route show table all
ip -d link show
```

Đọc policy theo source address, incoming interface, fwmark hoặc VRF. Ví dụ một server có `eth0` cho quản trị và `eth1` cho data; một route theo source có thể đẩy SYN-ACK qua `eth0` trong khi SYN đến `eth1`. Phải xác minh **source IP mà kernel chọn cho reply** theo socket và policy, không dùng lệnh từ shell khác namespace để kết luận.

ECMP cũng có thể cho đường về khác vì hash cho 5-tuple đảo chiều. Đường bất đối xứng theo ECMP có thể ổn định theo flow; khác với việc route thay đổi theo thời gian. Khi nghi failover, ghép router/BGP/OSPF/interface logs với timestamp của packet.

### 9.3. Không quên IPv6

IPv6 không cần NAT để có asymmetric routing. Firewall stateful, policy routing và `rp_filter` kiểu IPv4 tương ứng không áp nguyên xi. Hãy đo route IPv6 và ICMPv6/NDP/Packet Too Big trong flow IPv6; đừng lấy kết quả IPv4 làm lời giải cho kết nối `AAAA`.

```bash
ip -6 route get 2001:db8:20::20
ip -6 rule show
ip -6 neigh show
```

Một số thiết bị có stateful firewall IPv6 và không dùng NAT; thiếu NAT không có nghĩa không có yêu cầu return path qua state owner.

## 10. Reverse-path filtering (rp_filter): nguồn bị loại trước khi tới ứng dụng

Trên Linux IPv4, **reverse path filtering (RPF)** có thể kiểm tra địa chỉ nguồn của packet đến có hợp lệ theo định tuyến ngược hay không. Đây là cơ chế bảo vệ chống spoofing, có thể ảnh hưởng hệ thống nhiều interface/policy routing.

Các chế độ phổ biến của `rp_filter`:

| Giá trị | Ý nghĩa khái quát | Khả năng ảnh hưởng asymmetry |
|---|---|---|
| `0` | Tắt source validation theo cơ chế rp_filter | Không bị kiểm tra này loại, nhưng firewall khác vẫn có thể drop |
| `1` | **Strict** reverse-path check: incoming interface cần phù hợp reverse path tốt nhất theo tiêu chí kernel | Dễ xung đột với đường bất đối xứng hợp lệ |
| `2` | **Loose** reverse-path check: source phải reachable qua một interface | Dễ chấp nhận bất đối xứng hơn nhưng vẫn có kiểm tra |

**Lưu ý:** Chính sách hiệu lực trên Linux thường xét `conf/all/rp_filter` và `conf/<iface>/rp_filter` theo cơ chế kết hợp (giá trị số tối đa được dùng trong logic này). Vì vậy chỉ đọc một interface có thể chưa phản ánh cấu hình thực. Policy routing, marks và tùy chọn như `src_valid_mark` cũng có thể ảnh hưởng kiểm tra.

### 10.1. Lệnh chỉ đọc

```bash
# Xem mode tổng quát và mode của interface liên quan.
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.default.rp_filter
sysctl net.ipv4.conf.eth0.rp_filter
sysctl net.ipv4.conf.eth1.rp_filter

# Nếu hệ thống dùng fwmark để quyết định route:
sysctl net.ipv4.conf.all.src_valid_mark
sysctl net.ipv4.conf.eth0.src_valid_mark
```

Khi một SYN đến `eth1` nhưng route ngược tốt nhất tới source được kernel chọn qua `eth0`, strict RPF có thể bỏ packet **trước khi ứng dụng thấy**. Không đồng nhất với conntrack invalid/drop. Cần xác minh packet tại ingress interface, route reverse, counters/log phù hợp và cấu hình thực.

**Không khuyến nghị tắt rp_filter toàn hệ thống** như bước thử đầu tiên: điều đó thay đổi chính sách anti-spoofing và có thể che một thiết kế định tuyến sai. Nếu kiến trúc chủ ý asymmetry, thay đổi cần được nhóm mạng/bảo mật phê duyệt và có cách bảo vệ nguồn thay thế phù hợp.

## 11. Packet capture hai chiều: phương pháp xác định điểm mất gói

### 11.1. Chọn điểm bắt theo sơ đồ

Ví dụ source NAT qua FW-A:

```text
A = Client capture
B = FW-A inside
C = FW-A outside
D = Server ingress
E = Server egress/reply
F = FW-A outside reply
G = FW-A inside reply
H = Client receive
```

Không phải lúc nào cũng bắt được cả tám điểm. Chọn ít nhất **hai điểm có ý nghĩa** để chia đôi giả thuyết: client và server; hoặc FW-A outside và server; hoặc FW-A outside và FW-B outside.

### 11.2. Bắt TCP cho đúng endpoint và ICMP liên quan

Trên Linux với quyền thích hợp:

```bash
# Ở client: đúng IP đích và TCP port.
sudo tcpdump -ni eth0 -tttt -s 0 -w client-tcp.pcap \
  'host 203.0.113.80 and tcp port 443'

# Ở firewall outside: quan sát public SNAT IP và server IP.
sudo tcpdump -ni wan0 -tttt -s 0 -w firewall-outside.pcap \
  '((host 198.51.100.25 or host 203.0.113.80) and tcp port 443) or icmp'

# Ở server: client sau SNAT là public IP thực server thấy.
sudo tcpdump -ni eth1 -tttt -s 0 -w server-reply.pcap \
  'host 198.51.100.25 and tcp port 443'
```

Các tên interface và địa chỉ ở đây là ví dụ. Nếu đích 443 được DNAT thành port 8443 hoặc proxy/LB terminate TCP, phải dùng **IP/port thực từng phía**. Bộ lọc quá hẹp có thể bỏ qua ICMP từ router, reply đi interface khác hoặc translation khác dự kiến.

**Chi tiết vị trí bắt gói:** `tcpdump` trên interface Linux có thể nhìn packet ở thời điểm tương đối so với netfilter hooks/NAT và có thể bị ảnh hưởng offloading. Không tự giả định tất cả packet capture trên firewall đều luôn thấy tuple “trước NAT” ở inside và “sau NAT” ở outside; xác minh bằng so tuple/log.

### 11.3. Bảng phân tích packet theo hành trình

| Quan sát | Điều có thể suy ra | Phép kiểm tra kế tiếp |
|---|---|---|
| Client gửi SYN, server không thấy | Mất trước server hoặc capture sai | FW ingress/egress, route, NAT, LB |
| Server thấy SYN, gửi SYN-ACK, client không thấy | Lỗi trên **đường về** hoặc translation/capture | Route server→source seen, FW state, NAT mapping |
| FW-A ngoài thấy SYN đi, không thấy SYN-ACK về | Reply không đến FW-A | Route phía server, FW-B, upstream router, ECMP |
| FW-B thấy SYN-ACK nhưng drop theo state policy | Có bằng chứng stateful asymmetry tại FW-B | Session owner, routing symmetry, sync |
| FW-A ngoài thấy SYN-ACK, FW-A trong không thấy | Có khả năng drop/translation/policy ở FW-A | NAT/session log, hook/filter, egress |
| FW-A trong thấy SYN-ACK, client không thấy | Chặng FW-A→client | Route/ARP/VLAN/host firewall/capture |
| Client nhận SYN-ACK, gửi ACK; TLS không hoàn tất | TCP đã tiến triển; lỗi có thể ở TLS hoặc data path sau connect | ClientHello/ServerHello và TLS endpoint logs |
| Client nhận HTTP 504 | Một HTTP endpoint đã trả 504; không chứng minh TCP client connect lỗi | Gateway upstream timeout, backend trace |

Đừng suy kết luận từ một capture bị mất packet hoặc không đồng bộ giờ. Nếu server capture chỉ thấy một packet nhưng client không, cần xác minh interface và offload trước khi quy lỗi ở một hop.

### 11.4. Theo dõi TCP flags, retransmissions và TTL

```bash
# Xem SYN/SYN-ACK/FIN/RST trong file đã thu.
tcpdump -nn -tttt -r client-tcp.pcap \
  'tcp[tcpflags] & (tcp-syn|tcp-fin|tcp-rst) != 0'

# Trong Wireshark: các display filters phổ biến.
```

```text
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
icmp
icmpv6
tcp.stream == 1
```

TCP retransmission cho thấy data/SYN chưa được xác nhận kịp ở **đầu gửi**, nhưng không tự chỉ ra hop rơi. So sequence/ack number, timestamp, 5-tuple ở các điểm quan sát (sau NAT đối chiếu mapping), và đọc log của thiết bị giữ state.

### 11.5. Đồng bộ thời gian và nhận diện flow xuyên NAT

Một vấn đề thường gặp: capture phía client có source `10.10.1.15:51500`; capture phía server thấy `198.51.100.25:62011`. Không thể match bằng source port nếu NAT đã đổi port.

Cần:

1. NAT mapping hoặc conntrack entry có timestamp.
2. Destination IP/port và protocol.
3. TCP sequence/ack numbers và thời điểm packet gần nhau (sau khi đồng bộ clock).
4. Source/translated port, interface/zone.
5. Request ID/log nếu có proxy termination (vì TCP sequence không còn liên tục qua proxy).

Nếu thiếu NAT mapping, ghi “flow tương ứng **nghi ngờ**” thay vì tuyên bố đã ghép chính xác.

## 12. Phân biệt asymmetry với lỗi MTU, firewall policy và ứng dụng

Một kết nối có thể có route bất đối xứng mà vẫn hoạt động. Ngược lại, TCP handshake có thể thành công rồi TLS bị treo do gói lớn không qua tunnel.

| Triệu chứng | Asymmetric routing/conntrack? | Đối chứng cần thiết |
|---|---|---|
| SYN tới server, SYN-ACK đi hướng khác và bị FW-B drop | Mạnh nếu log có drop do missing state | Capture FW-B và session FW-A |
| SYN-ACK trả về cùng FW-A nhưng không qua reverse NAT | NAT state/rule/hook có thể sai | FW-A inside/outside tuples và mapping |
| TCP handshake hoàn tất, ClientHello đến, ServerHello/certificate bị retransmit | Có thể path/MTU/inspection hơn là SYN-state asymmetry | Capture TCP segments hai chiều, ICMP Packet Too Big |
| Client nhận TCP RST ngay khi connect | Có thể listener reject/firewall hoặc LB | Ai tạo RST, capture ở server và thiết bị |
| TCP/TLS và HTTP đều thành công, HTTP 503 | Không nên quy lỗi TCP return path trực tiếp | Gateway/backend health, app logs |
| Chỉ lỗi sau failover, connection cũ lỗi, connection mới OK | State sync/conntrack/NAT mapping là giả thuyết mạnh | HA session replication log, old/new flow mapping |
| Tất cả host trên một VLAN lỗi | Có thể route/NAT/ACL theo subnet | Source/prefix-based route, FW policies |
| Chỉ IPv6 lỗi | Có thể IPv6 routing/stateful firewall riêng | IPv6 route, NDP, ICMPv6, policy |

**Mục tiêu là bác bỏ giả thuyết sai trước khi sửa cấu hình**. Nếu TCP/TLS client đã hoàn tất và nhận HTTP 502 từ proxy, cần phân tích TCP/TLS đoạn **proxy→backend** riêng thay vì tiếp tục nhìn cùng SYN của client.

## 13. Kubernetes, egress NAT và service VIP

Trên Kubernetes, đường thật có thể gồm Pod namespace, veth, node network, CNI overlay/eBPF, Service VIP, kube-proxy hoặc datapath thay thế, egress gateway và các lớp NAT.

### 13.1. Một đường minh họa

```text
Pod A 10.42.5.17:51500
   |
   | policy / veth / CNI
   v
Node A / service translation / SNAT?
   |
   | node IP hoặc egress IP
   v
External firewall/NAT / VPN
   |
   v
Destination LB / Service
   |
   v
Backend
```

Tùy mode CNI, `kube-proxy`, eBPF, routing underlay và Service policy, không có một sơ đồ duy nhất áp cho mọi cluster.

### 13.2. Những điều cần đo trong Pod và node

- Pod dùng DNS nào và IP đích ứng dụng đã chọn?
- Pod source IP/port thực, route và network namespace.
- Gói từ Pod khi ra node có đổi source IP không?
- CNI/NetworkPolicy có thể drop chiều đi hoặc chiều về ở chặng nào?
- Conntrack table nào đang giữ state: Pod netns, node, egress gateway, firewall hoặc eBPF datapath?
- Service `externalTrafficPolicy`, routing DSR hoặc source preservation có thay đường về không theo thiết kế?
- Nếu Pod ở node A lỗi, Pod ở node B tốt, có khác biệt route/NAT state/conntrack pressure ở các node không?

### 13.3. Không mặc định conntrack -L trên Pod có toàn bộ state

`conntrack -L` trong Pod có thể không nhìn được state của **node hoặc firewall**; thậm chí Pod không có quyền `CAP_NET_ADMIN`. Trên một số CNI eBPF, state/translation có thể quản lý bằng BPF maps hoặc thiết bị ngoài netfilter.

Cần nhờ nhóm có quyền đọc trạng thái **đúng datapath**; không thay NodePort, NetworkPolicy hay restart node chỉ vì không thấy entry trong Pod.

## 14. Cloud network, security groups và VPN

Trong cloud, một đường có thể đi qua virtual network route table, internet/NAT gateway, security group, network ACL, peering/transit gateway, load balancer và firewall appliance.

Phân biệt:

- **Stateful security group / firewall:** có connection tracking hoặc stateful policy theo nền tảng.
- **Stateless network ACL:** phải cho phép traffic theo hướng đi và về phù hợp, không dựa vào state như firewall.
- **Managed NAT gateway:** translation state do dịch vụ quản lý; có thể không truy cập trực tiếp Linux `conntrack`.
- **Firewall appliance:** state session có thể nằm ở VM/appliance và cần route symmetry hoặc state sync.
- **VPN/Transit:** có thể thay route tới public SNAT IP hoặc prefix private; kiểm tra bảng route ở cả đầu tunnel.

Không giả định mọi nền tảng cloud có cùng default state behavior; đọc **flow logs, route attachment, effective policy, NAT/LB metrics** tại provider được triển khai. Một flow log `ACCEPT` không chứng minh reply đã được dịch ngược và đến client.

## 15. Quy trình chẩn đoán đường về và stateful device

### Bước 1 — Chọn một flow lỗi cụ thể

Ghi thời gian có múi giờ, client process/namespace, source IP/port, destination hostname/IP/port, protocol, timeout/error cụ thể, VPN/proxy và request ID nếu có. Nếu client dùng proxy, **đích TCP thật** có thể là proxy, không phải backend.

### Bước 2 — Vẽ hai hướng và đánh dấu NAT

Sơ đồ client→FW/router→server và server→FW/router→client. Ghi source/destination **trước và sau SNAT/DNAT**, điểm TLS/TCP termination và NAT owner.

### Bước 3 — Xác minh chiều đi

Tại client có SYN ra không? FW ingress/egress thấy SYN không? Server/LB/backend nhận SYN không? Nếu server chưa thấy SYN, chưa nên điều tra đường về; cần chia đường chiều đi và kiểm tra route/firewall.

### Bước 4 — Xác minh chiều trả lời

Server có tạo SYN-ACK, ACK hoặc application response không? Gói reply đi ra interface nào, tới địa chỉ **mà server nhìn thấy** là gì? Router next hop nhận/gửi ở đâu? Có tới **state/NAT owner** không?

### Bước 5 — Kiểm tra conntrack/session tại đúng thiết bị

Trên FW/NAT/LB chủ sở hữu state:

- Original/reply tuples, NAT mapping, zone/VRF.
- Entry đã tạo chưa, đã thấy reply chưa, đã assured chưa?
- Drop/reject reason, interface/rule/counter/timeout.
- HA state sync và failover events nếu có.
- Có entry tương ứng ở firewall khác mà gói reply đi qua không?

### Bước 6 — Kiểm tra route và source validation

Tra route server về source IP sau NAT; tra policy routing/VRF, ECMP và source address selection. Nếu Linux multi-homed có thể bật strict `rp_filter`, kiểm tra chế độ thực và dấu hiệu drop. Với IPv6, dùng công cụ/kiến trúc tương ứng.

### Bước 7 — Phân biệt thay đổi đường với hết state

Lỗi xảy ra sau route failover, sau khoảng idle hay mọi lúc? Nếu sau failover, kiểm tra session sync và old flows. Nếu sau idle, kiểm tra conntrack/NAT timeout. Nếu khi TCP mới cũng lỗi, ưu tiên route/listener/firewall hơn reuse stale.

### Bước 8 — Kiểm tra lớp trên nếu TCP hoàn tất

Nếu TCP đã có SYN/SYN-ACK/ACK, thử TLS ClientHello/ServerHello và certificate; nếu TLS tốt, đọc HTTP/gRPC status và backend logs. Đừng gán một HTTP 504 cho thiếu SYN-ACK nếu có bằng chứng ngược lại.

### Bước 9 — Đề xuất một thay đổi có phạm vi và rollback

Ví dụ route đối xứng cho prefix cần đi qua FW-A, hoặc thiết kế session sync/HA, hoặc policy cho DSR nếu đó là kiến trúc chủ ý. Nhưng chỉ thay khi chủ hệ thống xác nhận tác động lên **an ninh, NAT state, các flow đang tồn tại và failover**.

### Bước 10 — Đo lại cả hai hướng

Lặp cùng source, IP, port, path và protocol; kiểm tra SYN, SYN-ACK, TCP/TLS/HTTP, NAT tuples, session entries, thời gian/packet loss. Đồng thời giám sát các flow khác, resource pressure và error rate sau thay đổi.

## 16. Sáu tình huống thực tế

### Tình huống A — SYN tới backend, SYN-ACK qua firewall khác

**Triệu chứng:** Client timeout TCP 443. Capture tại server thấy SYN từ client, server gửi SYN-ACK qua `eth1` tới FW-B. FW-A có conntrack entry original SYN nhưng `[UNREPLIED]`. FW-B log ghi drop vì session không tồn tại.

**Giải thích:** Có bằng chứng định tuyến bất đối xứng **gây ảnh hưởng đến thiết bị stateful**. FW-A giữ state chiều đi; FW-B xử lý reply không có state phù hợp. Cần xác minh route selection và policy tại FW-B.

**Phép kiểm tra:** server `ip route get <source-seen>`, route/VRF/ECMP, firewall logs và session tables tại cả FW; capture thời điểm SYN-ACK. Sau đó chủ hệ thống quyết định sửa route symmetry hoặc đồng bộ state/cho phép asymmetry **theo kiến trúc**, không mở toàn bộ firewall.

**Kết luận đúng mức:** “TCP SYN tới server và SYN-ACK bị drop tại FW-B theo log thiếu session; nguyên nhân là return path không qua state owner hoặc thiếu state sync”, nếu các bằng chứng trên khớp cùng flow.

### Tình huống B — SNAT flow đi qua FW-A nhưng reply về FW-B

**Triệu chứng:** Server thấy source `198.51.100.25:62011`, gửi reply về đó; bên trong FW-A có mapping tới `10.10.1.15:51500`. Route quảng bá public SNAT IP sau failover chuyển sang FW-B, nơi không có mapping.

**Giải thích:** Ngay cả nếu FW-B cho phép traffic, nó có thể **không biết reverse translation** để trả về client private. Việc nhìn route tới `10.10.1.15` từ server là sai điểm đo; server đang gửi tới `198.51.100.25`.

**Phép thử:** tra route từ server về public source, bảng NAT/session trên FW-A/B, timestamp thay route/BGP và capture hai hướng. Xác minh khả năng migrate/sync mapping khi failover. Không cố buộc server reply trực tiếp tới private source nếu không có thiết kế tương ứng.

### Tình huống C — rp_filter strict trên Linux multi-homed

**Triệu chứng:** Server có `eth0` và `eth1`. Packet TCP từ client tới server trên `eth1` xuất hiện trong tcpdump nhưng process không nhận hoặc không có SYN-ACK; reverse route tốt nhất đến source đi qua `eth0`.

**Giả thuyết:** IPv4 strict RPF trên `eth1` có thể loại source packet, không cần đợi conntrack policy.

**Phép kiểm tra:** đọc `rp_filter` trên `all` và `eth1`, route/rule/table theo source, counters/log phù hợp, interface packet và local socket. Đối chứng cùng packet đến qua interface có đường ngược phù hợp trong lab.

**Không làm:** tắt `rp_filter` production ngay để “thử” mà không có quyền và kế hoạch thay thế anti-spoofing. Có thể thiết kế source policy/VRF hoặc mode kiểm tra phù hợp sau khi nhóm bảo mật xem xét.

### Tình huống D — Kubernetes Pod ở node A lỗi, node B tốt

**Triệu chứng:** Hai Pod cùng Service/deployment gọi API ngoài. Pod node A timeout chập chờn; Pod node B tốt. DNS và IP đích cùng nhau, source sau SNAT khác theo node.

**Giả thuyết:** Route/NAT state/conntrack table, egress policy hoặc CNI datapath khác ở node A; không nhất thiết API backend lỗi.

**Phép thử:** capture tại Pod/node A và B, ghi source after SNAT, conntrack count/max/stats ở đúng state owner, route/NetworkPolicy/egress GW và flow logs bên ngoài. Nếu node A gần đầy conntrack table, cần bằng chứng drop/insert_fail và tài nguyên; không suy đầy bảng chỉ vì giá trị count cao.

**Kết luận:** Phân loại theo **node/egress path**, không chỉnh DNS của toàn cluster khi DNS trả cùng đích.

### Tình huống E — Firewall failover làm connection cũ chết, connection mới OK

**Triệu chứng:** Sau 09:07, các TCP connections đang mở trước failover bị reset/timeout; kết nối mới tới cùng backend thành công.

**Giả thuyết:** Session state/NAT mapping của firewall cũ chưa được đồng bộ sang firewall mới, hoặc old flow pinning thay đổi; cũng có thể connection đã bị đóng có chủ đích trong lúc chuyển thiết bị.

**Phép kiểm tra:** event failover, session sync success/failure, NAT mapping theo old/new device, capture các flow cũ và TCP mới, FIN/RST/ACK và thời gian route change. Phân biệt **state loss của connection cũ** với **lỗi route chung**.

**Hướng khắc phục:** xác nhận khả năng stateful failover của hệ thống và các giới hạn NAT, đảm bảo traffic đi qua owner tương ứng hoặc ứng dụng chịu được reconnect/retry an toàn. Không flush conntrack để “làm sạch”.

### Tình huống F — DNAT VIP, backend có đường trả trực tiếp không phù hợp

**Triệu chứng:** Client SYN tới `203.0.113.80:443`, LB DNAT vào `10.30.0.20:8443`; backend gửi reply trực tiếp bằng source `10.30.0.20:8443` qua gateway khác, không qua nơi reverse DNAT. Client không hoàn tất TCP.

**Giả thuyết:** Thiết kế NAT-based LB đòi reverse translation, nhưng return route bypass LB. Cũng cần loại trừ hệ thống **DSR có chủ đích**.

**Phép thử:** xác định LB mode NAT/DSR/TCP proxy, capture LB inbound/outbound, backend egress, route backend về client và địa chỉ nguồn reply. Nếu thiết kế NAT, cần route để reply qua NAT owner hoặc thay đổi kiến trúc đã được phê duyệt. Nếu DSR, cần xác minh VIP/source address và policy stateful phù hợp, không ép traffic vô cớ về LB.

## 17. Sơ đồ quyết định nhanh

```text
Client gặp TCP timeout/reset hoặc HTTPS không thành công
      |
      v
Xác định IP/port/flow thật, proxy/NAT và thời gian
      |
      v
Có SYN đi khỏi client?
      |
    Không --> app/socket/route/policy tại client
      |
     Có
      v
Server hoặc TLS endpoint có nhận SYN?
      |
    Không --> chia chiều đi: gateway, FW, NAT, LB, route
      |
     Có
      v
Server có gửi SYN-ACK?
      |
    Không --> listener, host firewall/rp_filter, TCP stack, policy
      |
     Có
      v
SYN-ACK đi interface nào và tới IP nào (sau SNAT)?
      |
      v
Có quay về đúng NAT/state owner không?
      |
    Không --> asymmetric route/ECMP/failover/DSR design
      |         kiểm tra FW-B state và mapping
      |
     Có
      v
Có reverse NAT/forward về client?
      |
    Không --> state timeout, policy/rp_filter, NAT mapping,
      |         conntrack invalid/drop, route egress
      |
     Có
      v
Client nhận SYN-ACK, hoàn tất TCP?
      |
    Không --> chặng cuối, client firewall, capture/ACK
      |
     Có
      v
Kiểm tra TLS -> HTTP/gRPC -> nghiệp vụ
```

**Chú ý:** Sơ đồ là chuỗi câu hỏi, không phải thuật toán tự suy nguyên nhân. Một TCP proxy có thể nhận SYN rồi mở một connection mới; khi đó cần chạy sơ đồ **riêng cho từng leg**. Một flow đã established bị lỗi sau idle cần theo dấu **data/ACK/FIN/RST**, không nhất thiết có SYN mới.

## 18. Mẫu báo cáo sự cố

Ví dụ dưới đây hoàn toàn giả định; timestamp, IP, số liệu phục vụ đào tạo:

```text
Incident              : TCP 443 timeout từ subnet A sau firewall failover
Thời gian             : 2026-12-08 09:05–09:20 ICT (UTC+07:00)
Nguồn thực            : 10.10.1.15:51500, host A, VLAN 20
Đích ứng dụng         : api.example.com -> 203.0.113.80:443
IP family/protocol    : IPv4 / TCP 443 / HTTPS
SNAT mapping          : 10.10.1.15:51500 -> 198.51.100.25:62011
State owner kỳ vọng   : FW-A, interface inside/outside đã xác nhận
Route chiều đi        : A -> GW-A -> FW-A -> Internet -> server
Route chiều về thực   : Server -> R2 -> FW-B -> ... (theo capture/log)
Conntrack FW-A        : Original SYN entry, [UNREPLIED] tại thời điểm đo
FW-B state/log        : Reply SYN-ACK bị drop, missing session state
Capture phía server  : Nhận SYN, gửi SYN-ACK đến 198.51.100.25:62011
Capture client       : SYN retransmissions, không nhận SYN-ACK
Failover/routing log : Route tới 198.51.100.25 chuyển qua FW-B lúc 09:07
Kết luận             : Return path qua FW-B không sở hữu mapping/session
Chưa xác minh        : State sync có lỗi hay không; phạm vi flow ảnh hưởng
Phép thử kế tiếp     : Xem HA sync và NAT session mapping giữa FW-A/FW-B
Khắc phục đề xuất    : Chủ mạng/bảo mật xem route ownership/stateful failover
Yêu cầu an toàn      : Không flush conntrack; không mở rule bừa bãi
Sau xử lý            : Bắt SYN/SYN-ACK/ACK hai phía, kiểm tra NAT translation,
                       TCP/TLS/HTTP success, error rate và các flow khác
```

### 18.1. Checklist bàn giao cho nhóm mạng/bảo mật

- **Flow identity:** 5-tuple gốc, tuple sau NAT, timezone và timestamp.
- **Path:** nguồn, gateway, VRF, route chiều đi, route chiều về, các thiết bị stateful.
- **Conntrack:** original/reply tuple, NAT owner, state, timeout, drop reason nếu có.
- **Captures:** trên interface/cạnh nào, filter, đồng bộ giờ, giới hạn của điểm đo.
- **Ứng dụng:** đã qua DNS/TCP/TLS/HTTP giai đoạn nào, request ID/transaction ID.
- **Cần hỗ trợ:** xác minh session sync, return route, NAT ownership, `rp_filter` hoặc policy cụ thể.
- **Rủi ro:** flow khác có thể bị tác động nếu đổi route, NAT, firewall, state timeout.
- **Kết quả mong đợi:** sau khắc phục thấy reply đi đúng state owner và client hoàn tất TCP/TLS/HTTP, không chỉ thấy một lệnh ping thành công.

## 19. Những sai lầm thường gặp

- **“Server nhận SYN nên mạng chiều đi/về đều tốt.”** Chỉ có bằng chứng chiều đi tới server.
- **“Traceroute từ A tới B giống thiết kế thì đường B→A cũng vậy.”** IP routing có thể bất đối xứng; probe traceroute còn có ECMP/ICMP khác.
- **“Asymmetry luôn là lỗi.”** Nó có thể hợp lệ nếu stateful policy, NAT và DSR được thiết kế phù hợp.
- **“FW-B không thấy SYN nên chắc drop tất cả SYN-ACK.”** Tùy rule, conntrack loose mode và state sync; cần log/capture thực.
- **“Conntrack [UNREPLIED] chứng minh server chưa trả lời.”** Reply có thể đi qua thiết bị khác.
- **“Socket ESTABLISHED chứng minh NAT state còn.”** Kernel endpoint không biết middlebox xóa entry âm thầm.
- **“NAT luôn giữ nguyên source port.”** Nhiều trường hợp port có thể được đổi.
- **“Server phải route về IP client private ban đầu.”** Nếu đã SNAT, server trả tới IP source sau NAT.
- **“DNAT giống TCP proxy.”** NAT và proxy có ranh giới connection khác nhau.
- **“DSR bỏ qua LB là lỗi.”** Đường direct return có thể chính là thiết kế.
- **“Firewall ALLOW nghĩa client nhận được response.”** Cần capture egress và return path.
- **“Không có conntrack entry trên Pod nghĩa không có conntrack ở node.”** Sai điểm đo/namespace/datapath.
- **“Cứ INVALID là asymmetry.”** INVALID có nhiều nguyên nhân, gồm timeout, sequence, packet bất thường và resource.
- **“Cứ nhìn Count/Max cao là chắc drop.”** Cần counters, log và flow evidence.
- **“Tắt rp_filter để chữa mọi bất đối xứng.”** Có thể làm suy yếu bảo vệ anti-spoofing.
- **“Flush conntrack để thử.”** Có thể phá kết nối của toàn hệ thống; không phù hợp quy trình chẩn đoán.
- **“Bắt ở một interface đã chỉ ra điểm rơi.”** Cần đối chứng hai phía, NAT tuple, thời gian và capture filter.
- **“Chỉ IPv4 mới có stateful return path issue.”** IPv6 vẫn có firewall state và routing bất đối xứng.
- **“TCP connect tốt nghĩa TLS/HTTP tốt.”** Kết nối có thể thất bại ở các lớp sau.
- **“Đổi cùng lúc route, firewall và NAT.”** Làm mất khả năng quy nguyên nhân và tăng nguy cơ downtime.

## 20. Bài tập tự đánh giá

### Bài tập 1 — SYN tới server nhưng client timeout

Server capture thấy SYN và SYN-ACK rời `eth1`; client capture chỉ thấy SYN retransmission. Có thể kết luận lỗi DNS không?

**Đáp án:** Chưa có bằng chứng DNS lỗi; client đã có IP và gửi SYN tới đúng endpoint trong phép thử. Ưu tiên đường về: route từ server tới source mà server thấy, firewall/NAT owner, capture giữa các hop và client ingress.

### Bài tập 2 — [UNREPLIED] là gì?

FW-A có conntrack entry `[UNREPLIED]`, còn server log/capture chứng minh đã gửi SYN-ACK. Dữ liệu này có mâu thuẫn không?

**Đáp án:** Không. FW-A chưa thấy reply khớp state; reply có thể đi qua FW-B hoặc bị drop trước khi tới FW-A. Cần so route về, thiết bị state owner và capture.

### Bài tập 3 — SNAT làm thay đổi phép tra route

Client gốc `10.10.1.15` qua SNAT thành `198.51.100.25`. Ở server, địa chỉ nào phải dùng để kiểm tra route reply?

**Đáp án:** Trước hết tra đường tới **`198.51.100.25`**, source mà server nhìn thấy. Sau đó đối chiếu mapping tại NAT owner về `10.10.1.15` và route nội bộ tới client.

### Bài tập 4 — Stateful firewall hay stateless ACL?

Chiều đi qua FW-A, chiều về qua FW-B. FW-B có ACL cho phép reply và không yêu cầu conntrack state; routing đúng. Có bắt buộc sửa để hai chiều đi qua FW-A không?

**Đáp án:** Không bắt buộc. Asymmetry có thể hợp lệ khi policy và translation không phụ thuộc state tập trung ở FW-A. Phải xác minh kiến trúc, yêu cầu anti-spoofing/observability và NAT trước khi thay route.

### Bài tập 5 — Linux rp_filter strict

Server multi-homed nhận SYN trên `eth1`, reverse route tốt nhất tới source qua `eth0`, `rp_filter` effective strict. Giả thuyết nào cần kiểm tra?

**Đáp án:** Source validation có thể drop SYN trước socket; kiểm tra cấu hình `all` và `eth1`, route/policy và counters/log. Không tắt rp_filter production khi chưa có phê duyệt và biện pháp thay thế bảo vệ nguồn.

### Bài tập 6 — SNAT state hết hạn sau idle

Kết nối TCP được dùng lại sau 10 phút. Client/server kernel đều `ESTABLISHED` nhưng không có ACK, NAT gateway đã xóa state theo log. Có nhất thiết lỗi do asymmetric route không?

**Đáp án:** Không. Đây có thể là **NAT session expiry dù đường về không đổi**. Xác minh cùng flow cũ, expiry event, retransmissions và fresh TCP đối chứng. Giải pháp có thể liên quan pool/keepalive/timer theo thiết kế, không nhất thiết thay route.

### Bài tập 7 — DNAT hay DSR?

LB nhận request vào VIP, backend trả response trực tiếp cho client và service vẫn hoạt động. Có nên bắt backend trả qua LB để “đúng chiều” không?

**Đáp án:** Chưa. Nếu LB vận hành DSR được thiết kế đúng, đường trực tiếp là dự kiến. Chỉ nếu LB ở mode NAT cần reverse translation mà reply bypass NAT owner mới nghi lỗi. Phải xác nhận mode và source IP reply.

### Bài tập 8 — Vì sao conntrack trong Pod trống?

Một Pod không có quyền đọc conntrack và hệ thống dùng CNI eBPF. Có thể kết luận node không giữ NAT state?

**Đáp án:** Không. State có thể ở node namespace, egress gateway, firewall hoặc BPF datapath, không hiển thị qua `conntrack -L` trong Pod. Cần xác định đúng nơi giữ state trước khi đọc.

### Bài tập 9 — Failover và session sync

Sau failover, kết nối đã mở bị reset nhưng kết nối mới OK. Hai nguyên nhân liên quan state nào nên điều tra trước?

**Đáp án:** Session/conntrack/NAT mapping không được đồng bộ sang thiết bị mới, hoặc route/flow ownership thay đổi khiến old flows đến owner không có state. Ghép failover logs, original/reply tuples và capture old/new flows; cũng kiểm tra thiết bị có chủ động reset khi drain không.

### Bài tập 10 — Đọc status HTTP trong sự cố đường về

Client có HTTP 504 trả từ gateway, TLS frontend thành công. Có chắc client→gateway SYN-ACK bị mất không?

**Đáp án:** Không. Client đã nhận HTTP 504 qua một connection đủ hoạt động. Nếu nghi return path/conntrack, cần kiểm tra trên **đoạn gateway→backend**, bao gồm TCP upstream, NAT/route và backend reply, không quy lỗi frontend bằng suy luận.

---

**Điểm cần ghi nhớ:** Với NAT/conntrack và định tuyến bất đối xứng, hãy hỏi theo thứ tự: **(1) Gói đi và gói về đi qua các interface, router, firewall nào? (2) Source/destination thực trước và sau SNAT/DNAT là gì? (3) Thiết bị nào sở hữu session/NAT mapping? (4) Reply có trở về đúng state owner hoặc qua cơ chế sync/DSR hợp lệ không? (5) Packet bị drop/reset ở đâu theo capture và log, hay chỉ chưa được quan sát? (6) Sau khi TCP thông, TLS/HTTP/gRPC có thành công không?**. Từ câu trả lời có chứng cứ đó mới chọn biện pháp khắc phục an toàn, thay vì chỉnh route, firewall hoặc flush conntrack theo phỏng đoán.

