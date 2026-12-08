# Đối chiếu địa chỉ nguồn sau NAT với quy tắc firewall và nhật ký

Một máy ứng dụng trong mạng nội bộ kết nối được đến API qua HTTPS, nhưng API phía đối tác ghi nhận yêu cầu đến từ địa chỉ IP công cộng **khác** IP của máy ứng dụng. Trong một đợt đổi gateway, nhiều yêu cầu bắt đầu bị từ chối bởi allowlist. Đội kỹ thuật nhìn log firewall tại LAN thấy nguồn `10.20.4.18` “đã được ACCEPT”, rồi kết luận firewall không liên quan. Nhưng firewall đối tác lại ghi nguồn `198.51.100.10`, trong khi cấu hình allowlist chỉ có `198.51.100.9`.

Hai log không nhất thiết mâu thuẫn: **cùng một kết nối có thể được ghi bằng địa chỉ nguồn trước NAT ở điểm này và địa chỉ nguồn sau NAT ở điểm khác**. Để xác định nơi và lý do bị chặn, phải dựng được đường đi, vị trí biến đổi địa chỉ, mapping của conntrack, thứ tự policy và thời điểm các bản ghi được tạo.

Bài thuộc chương **NAT và conntrack** của module `NETWORK_TROUBLESHOOTING`. Bài rèn quy trình chẩn đoán lỗi mạng theo giả thuyết, phép thử và bằng chứng: từ triệu chứng, phạm vi ảnh hưởng đến DNS, IP, routing, TCP/UDP, TLS và HTTP; sử dụng cấu hình đọc-only, bộ đếm, packet capture và log để khoanh vùng nguyên nhân thay vì thay đổi firewall hoặc NAT theo phỏng đoán.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt địa chỉ nguồn **trước SNAT**, địa chỉ nguồn **sau SNAT**, cổng nguồn sau PAT và địa chỉ thấy tại từng điểm bắt gói.
2. Giải thích vai trò của SNAT, MASQUERADE, DNAT, connection tracking và ánh xạ ngược chiều trả lời.
3. Đọc một entry `conntrack` có **original tuple** và **reply tuple** mà không nhầm chúng với hai phiên độc lập.
4. Đối chiếu chính sách firewall theo đúng điểm xử lý: LAN/FORWARD, POSTROUTING/SNAT, WAN, firewall/cloud ACL và server.
5. Ghép log dựa trên protocol, nguồn/cổng trước-sau NAT, đích/cổng, timestamp, NAT session mapping và request ID.
6. Nhận biết lỗi allowlist IP công cộng, thiếu mapping, route bất đối xứng, state table hết hạn/đầy, reverse NAT và proxy.
7. Sử dụng `ip route get`, `nft`, `iptables`, `conntrack`, `ss`, `tcpdump` và log ứng dụng trong phạm vi được phép.
8. Đưa ra kết luận có giới hạn, đề xuất kiểm chứng ở đúng nguồn cấu hình và bảo vệ dữ liệu nhật ký.

> **Dữ liệu minh họa:** các IP `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` là dải dành cho tài liệu. Mạng private `10.20.0.0/16` và `10.30.0.0/16` ở đây cũng chỉ là ví dụ. Không chạy các phép thử vào địa chỉ minh họa ngoài môi trường lab. Các câu lệnh quan sát phải được dùng trên thiết bị có quyền; không xóa conntrack entry, nạp firewall rule, tắt state tracking hoặc tạo lưu lượng tải cao để “thử” trên production.

---

## 1. Một kết nối, nhiều địa chỉ nguồn

Xem luồng TCP/443 từ máy nội bộ đến API bên ngoài:

```text
Client                             Gateway NAT                       API đối tác
10.20.4.18:51514                   LAN: 10.20.0.1                     203.0.113.50:443
                                   WAN: 198.51.100.10
    |                                    |                                    |
    | SYN src=10.20.4.18:51514          |                                    |
    | dst=203.0.113.50:443 ------------>|                                    |
    |                                    | SNAT/PAT                           |
    |                                    | 10.20.4.18:51514                  |
    |                                    | -> 198.51.100.10:45001           |
    |                                    |                                    |
    |                                    | SYN src=198.51.100.10:45001       |
    |                                    | dst=203.0.113.50:443 ------------>|
    |                                    |                                    |
    |                                    |<--- SYN-ACK to 198.51.100.10:45001|
    |<---- SYN-ACK to 10.20.4.18:51514  | Reverse NAT                        |
    |                                    |                                    |
```

Mọi số cổng và IP trong sơ đồ chỉ để học; không bắt buộc SNAT **phải đổi cổng** từ `51514` sang `45001`. Khi cần tránh xung đột mapping hoặc theo chính sách, gateway có thể đổi source port (PAT/NAPT). Trong những trường hợp khác, cổng được giữ nguyên.

Bảng nhìn từ từng vị trí:

| Điểm đo | IP nguồn:port của gói đi | IP đích:port | Vì sao |
|---|---|---|---|
| Máy ứng dụng, socket local | `10.20.4.18:51514` | `203.0.113.50:443` | Chưa qua SNAT |
| Interface LAN của gateway | `10.20.4.18:51514` | `203.0.113.50:443` | Gói đến trước POSTROUTING SNAT |
| Interface WAN sau SNAT | `198.51.100.10:45001` | `203.0.113.50:443` | Gói đã được dịch nguồn và có thể dịch port |
| Firewall phía đối tác | `198.51.100.10:45001` | `203.0.113.50:443` | Chỉ biết nguồn sau NAT nếu không có log bổ sung |
| API/access log phía đối tác | Thường `198.51.100.10` hoặc IP proxy/LB | Virtual host/path | Tùy chặng kết thúc kết nối, proxy header và logging |

**Điểm then chốt:** Cùng một yêu cầu có thể được ghi là “ACCEPT nguồn `10.20.4.18`” ở firewall nội bộ, “DROP nguồn `198.51.100.10`” ở firewall đối tác. Cả hai đều có thể chính xác. Muốn so đúng phải biết **log được tạo trước hay sau phép dịch địa chỉ**.

### 1.1. Điều nào đã được chứng minh?

Nếu gateway LAN thấy SYN từ `10.20.4.18` và WAN thấy SYN đã đổi nguồn thành `198.51.100.10`, có bằng chứng SNAT đã xảy ra trên đường đo. Nếu API đối tác trả `HTTP 403` với log cho biết nguồn công cộng đó không nằm trong allowlist, nguyên nhân có thể là chính sách phía đích từ chối **nguồn sau NAT**, không phải lỗi IP stack của máy client.

Ngược lại, nếu không tìm thấy gói trên WAN, một câu `iptables ACCEPT` trong log chưa đủ chứng minh NAT/route thực tế. Cần xem packet, rule counter, state và interface egress đúng.

### 1.2. Các câu hỏi phải tách rời

- **Ai là client logic?** Ứng dụng/user/workload tạo request.
- **IP nguồn trước NAT là gì?** Địa chỉ socket tại phía client trên đường đo.
- **IP và port nguồn sau NAT là gì?** Địa chỉ thực xuất hiện sau ranh giới dịch.
- **Ai đang kiểm tra allowlist?** Gateway, remote firewall, load balancer hay ứng dụng?
- **Log ghi địa chỉ ở bước nào?** Trước dịch, sau dịch hay do proxy chuyển tiếp?
- **Vì sao request bị từ chối?** ACL, thiếu route, conntrack/NAT state, TLS/HTTP auth hay backend?

Không lấy một câu trả lời thay cho tất cả.

## 2. Phân biệt SNAT, MASQUERADE, DNAT và PAT

### 2.1. Source NAT (SNAT)

**SNAT** biến đổi trường IP nguồn (và đôi khi port nguồn) của packet đi qua gateway.

```text
Trước: 10.20.4.18:51514 -> 203.0.113.50:443
Sau:   198.51.100.10:45001 -> 203.0.113.50:443
```

Phía đích thường nhìn thấy địa chỉ `198.51.100.10`, không nhìn thấy private source `10.20.4.18`. Địa chỉ public đó có thể được dùng chung bởi nhiều client; vì vậy địa chỉ nguồn công cộng **không phải định danh duy nhất của một người hoặc một tiến trình**.

### 2.2. MASQUERADE

Trên Linux netfilter, `MASQUERADE` là một biến thể source NAT thường sử dụng địa chỉ của interface egress và hữu ích khi địa chỉ này có thể thay đổi. Khác biệt triển khai và việc thay địa chỉ/network event có thể ảnh hưởng state; không suy mọi rule MASQUERADE sử dụng cùng một IP tại mọi thời điểm.

Kiểm tra trong rule thực, route và packet WAN để biết source cụ thể. Nếu gateway có nhiều WAN IP, IP mà remote thấy có thể thay đổi theo đường/địa chỉ nguồn hiệu lực.

### 2.3. Port Address Translation (PAT/NAPT)

Nhiều client nội bộ cùng một public IP có thể kết nối cùng server:443:

```text
10.20.4.18:51514 -> 203.0.113.50:443
    SNAT -> 198.51.100.10:45001 -> 203.0.113.50:443

10.20.4.19:51514 -> 203.0.113.50:443
    SNAT -> 198.51.100.10:45002 -> 203.0.113.50:443
```

Hai client dùng cùng source port private nhưng NAT chọn source port khác nhau để duy trì mapping riêng. Chỉ biết “public IP = `198.51.100.10`” không đủ để ghép chính xác một request với một client; cần **port, protocol, IP đích, thời gian và NAT mapping**.

### 2.4. Destination NAT (DNAT) và nguy cơ nhầm điểm đo

**DNAT** đổi địa chỉ/port **đích**; ví dụ public VIP `203.0.113.80:443` được chuyển đến backend `10.30.8.12:8443`.

```text
Trước DNAT: 198.51.100.25:45100 -> 203.0.113.80:443
Sau DNAT:   198.51.100.25:45100 -> 10.30.8.12:8443
```

Source có thể được giữ nguyên hoặc **bị SNAT thêm** tùy thiết kế (hairpin NAT, symmetric reply, proxy hoặc policy). Một DNAT thuần không bắt buộc thay source. Khi firewall log đích private nhưng client gọi VIP public, không mặc định hai log thuộc kết nối khác.

### 2.5. NAT không đồng nghĩa forward proxy

Một **SNAT router** có thể chuyển tiếp **cùng phiên transport** với địa chỉ/port được viết lại. Một **HTTP forward proxy** hoặc L7 reverse proxy có thể **kết thúc một kết nối và tạo kết nối thứ hai**. Trên backend, source IP thường là **IP của proxy**; đó không chỉ là source IP bị NAT.

```text
Client 10.20.4.18:51514 -> Proxy 10.30.0.8:3128  [Session A]
Proxy 10.30.0.8:47212 -> Origin 203.0.113.50:443 [Session B]
```

Nếu proxy còn đi qua NAT, backend có thể thấy **public egress IP của proxy**. Vì vậy cần xác định có bao nhiêu **sessions** và các request ID trước khi quy kết nguồn.

## 3. Connection tracking ghi nhớ những gì?

### 3.1. Conntrack theo dõi luồng, NAT gắn với mapping

Trên Linux netfilter, connection tracking (conntrack) giúp theo dõi các gói thuộc cùng luồng, trạng thái tương đối của TCP/UDP/ICMP và thông tin gốc/phản hồi. NAT thường dựa trên mapping được thiết lập để xử lý các packet tiếp theo và chiều về một cách nhất quán.

**NAT và conntrack liên quan chặt nhưng không đồng nghĩa**:

- **Conntrack:** theo dõi tuple, state, timeout, counters (nếu có), một số thông tin NAT.
- **NAT:** quyết định/áp phép biến đổi IP/port theo rule/policy và state.
- **Firewall filter:** quyết định ACCEPT/DROP/REJECT theo hook, priority, tuple, conntrack state và điều kiện khác.
- **Routing:** chọn egress/next hop, ảnh hưởng nơi gói qua và NAT rule nào có thể khớp.

Một kết nối có entry conntrack không tự chứng minh remote app đã nhận yêu cầu. Nó có thể chỉ phản ánh một chiều đã thấy hoặc một state chưa hoàn tất.

### 3.2. Original tuple và reply tuple của một SNAT flow

Một cách hiển thị entry kiểu `conntrack -L` phổ biến:

```text
tcp 6 431999 ESTABLISHED
src=10.20.4.18 dst=203.0.113.50 sport=51514 dport=443
src=203.0.113.50 dst=198.51.100.10 sport=443 dport=45001
[ASSURED] mark=0 use=1
```

Đây là dữ liệu giả định, và dòng thật có thể được in **trên một dòng**, thêm flags/counters, hoặc định dạng khác theo phiên bản conntrack.

Giải thích:

- **Tuple đầu (original direction):** nguồn nội bộ `10.20.4.18:51514` gửi tới `203.0.113.50:443`.
- **Tuple thứ hai (reply direction):** phía đối diện trả từ `203.0.113.50:443` về `198.51.100.10:45001` ở phía WAN. Nó cho biết địa chỉ public/port có liên quan mapping SNAT.
- Khi reply qua gateway, reverse NAT chuyển đích từ `198.51.100.10:45001` về `10.20.4.18:51514`.
- `ESTABLISHED`, `ASSURED` là trạng thái/flags tracker quan sát; chúng **không chứng minh giao dịch TLS/HTTP thành công**.

**Không coi hai tuple này là hai kết nối TCP độc lập.** Chúng mô tả hai hướng liên quan của **một conntrack entry**. Proxy ở tầng 7 lại có thể tạo entry khác, với handshake, source port và timeout khác.

### 3.3. NAT có thể đổi port hoặc giữ nguyên

Nếu reply tuple ghi `dst=198.51.100.10 dport=51514`, cổng sau NAT có thể được giữ nguyên. Nếu nó ghi `dport=45001`, gateway đã chọn port mapping khác. Không dựng tuple bằng suy đoán “SNAT luôn thay port”.

### 3.4. Conntrack state của TCP và UDP

| Trạng thái/khái niệm | Cách hiểu có ích | Không đồng nghĩa |
|---|---|---|
| `NEW` | Gói được xem là bắt đầu flow/connection tracking | Server app đã sẵn sàng |
| `ESTABLISHED` (ct state) | Tracker đã nhận diện flow có trả lời/đã thiết lập theo protocol | HTTP/TLS/DB success |
| `RELATED` | Gói/flow có liên hệ được tracker nhận diện, ví dụ một số ICMP errors | Mọi error đều tự được phép |
| `INVALID` | Tracker không gắn được gói hợp lệ với state mong đợi | Kết luận chắc chắn packet độc hại |
| `UNTRACKED` | Traffic được bypass tracking theo rule/config | Không có conntrack vì chắc chắn không đi mạng |
| `UNREPLIED` (hiển thị entry) | Chưa thấy reply tương ứng theo quan sát tracker | Server chắc chắn không gửi; có thể lệch điểm đo |
| `ASSURED` | Tracker đánh dấu flow theo logic triển khai | Request nghiệp vụ thành công |

Với **UDP**, không có TCP three-way handshake. Conntrack vẫn theo dõi tuple và thời hạn, có thể biết đã thấy packet reply, nhưng không khẳng định **ứng dụng UDP xử lý đúng**. Khi QUIC/HTTP/3 lỗi sau idle, state/timeout UDP là một giả thuyết, cần đối chiếu bằng QUIC logs và packet thật.

### 3.5. Thời hạn của conntrack thay đổi theo protocol/state

Các TCP states và UDP timeout có thể khác nhau theo kernel/thiết bị/firewall policy. Trên Linux, conntrack entry có thể hết hạn khi idle hoặc bị evict khi bảng thiếu tài nguyên. Đừng nhầm:

- **Connection reuse:** ứng dụng nghĩ phiên còn dùng được.
- **NAT/conntrack timeout:** gateway có thể đã quên mapping.
- **TCP keepalive hoặc QUIC keepalive:** có thể giữ/không giữ state theo điều kiện.
- **Firewall idle timer:** có thể độc lập với TCP app timeout hoặc Kubernetes/service mesh proxy timeout.

Muốn chẩn đoán cần **giá trị timer hiệu lực tại thiết bị**, thời gian rỗi thực và dấu vết sau khi state biến mất; không chọn một con số “mặc định của Linux” và suy rằng mọi gateway giống nhau.

## 4. Thứ tự xử lý: firewall thấy địa chỉ trước hay sau NAT?

Một nguồn nhầm lẫn phổ biến là đọc rule `FORWARD` rồi so source với log WAN. Trên **đường transit IPv4 thông thường qua Linux netfilter** (không xét các hook/priority đặc biệt, offload, bridge hoặc eBPF bổ sung), sơ đồ khái niệm:

```text
Ingress NIC (LAN)
   |
   v
PREROUTING
   - connection tracking (theo cấu hình/hook)
   - DNAT có thể diễn ra ở đây
   |
   v
Routing decision: FORWARD hay INPUT?
   |
   v
FORWARD filter
   - thường nhìn source TRƯỚC SNAT
   - nếu có DNAT ở PREROUTING, destination thường đã được dịch
   |
   v
POSTROUTING
   - SNAT/MASQUERADE thường diễn ra ở đây
   |
   v
Egress NIC (WAN)
   - packet thường đã mang source SAU SNAT
```

**Giới hạn cần nhớ:** đây là mô hình phổ biến của rule priority chuẩn. Với `nftables`, base chains có hooks và **priority** cụ thể; có thể có chain khác chạy trước/sau NAT, tc/XDP/eBPF, flowtable offload, bridge filtering hoặc chính sách firewall appliance/cloud theo mô hình khác. Đừng khẳng định “mọi rule firewall luôn thấy source trước NAT” mà chưa xem **hook/chain/priority và điểm log**.

### 4.1. Với outbound SNAT

Giả sử packet từ LAN `10.20.4.18` đi WAN:

- Một rule filter `FORWARD` ở mức tiêu chuẩn có thể match `ip saddr 10.20.4.18`.
- SNAT ở `POSTROUTING` đổi source sang `198.51.100.10`.
- ACL ở firewall **nằm sau gateway** hoặc máy đích thường match `198.51.100.10`.

Hai policy có thể hợp lệ nhưng áp lên **hai phiên bản khác nhau của packet**.

### 4.2. Với inbound DNAT

Giả sử packet tới VIP `203.0.113.80:443` được DNAT thành `10.30.8.12:8443`:

- Rule/filter ở một hook **trước DNAT** có thể match destination VIP.
- Rule `FORWARD` tiêu chuẩn ở Linux thường thấy destination **đã DNAT** thành IP backend.
- Nếu cần match **original destination** sau DNAT, phải dùng thông tin conntrack original tuple/metadata hoặc thiết kế rule đúng hook, thay vì match địa chỉ VIP trong mọi chain rồi giả định sẽ khớp.

### 4.3. Với local host (INPUT/OUTPUT) khác với transit

Một tiến trình chạy ngay trên gateway có thể phát packet qua `OUTPUT`, không đi qua `FORWARD` như client LAN. Một dịch vụ chạy **trên chính gateway** có thể nhận qua `INPUT`. Vì vậy khi một lệnh `curl` trên gateway hoạt động còn client LAN lỗi, hai phép thử có thể đi **đường hook và policy khác nhau**; không được dùng một phép thử làm đại diện hoàn toàn cho phép thử kia.

### 4.4. Rule priority, NAT và interface scope

Trên nftables, các base chain có thuộc tính như `type filter hook forward priority filter;` hoặc `type nat hook postrouting priority srcnat;`. Chính **hook/priority** và đường đi thật quyết định trường địa chỉ được thấy. Nếu nhiều rule NAT có điều kiện route/interface/source/destination, mapping có thể khác nhau tùy flow.

Đừng chỉ xem một rule SNAT và tự kết luận nó khớp: cần xem **counter/hit logs, điều kiện match và packet trước/sau ranh giới**.

## 5. Xây ma trận “địa chỉ mà mỗi thiết bị thấy”

Trước khi chạy lệnh, lập bảng cho flow thật:

| Điểm quan sát | Expected src:port | Expected dst:port | Log/rule cần xem |
|---|---|---|---|
| Client socket | `10.20.4.18:51514` | `203.0.113.50:443` | App log, `ss`, client capture |
| LAN gateway | `10.20.4.18:51514` | `203.0.113.50:443` | Ingress capture, filter FORWARD |
| Conntrack original tuple | `10.20.4.18:51514` | `203.0.113.50:443` | Entry NAT state |
| Conntrack reply tuple | `203.0.113.50:443` | `198.51.100.10:45001` | Mapping chiều về sau SNAT |
| WAN gateway | `198.51.100.10:45001` | `203.0.113.50:443` | Egress capture, NAT |
| Firewall đối tác | `198.51.100.10:45001` | `203.0.113.50:443` | Allowlist, DROP/ACCEPT counter |
| Server/API | `198.51.100.10` hoặc proxy/LB | API virtual host | Access log, WAF, upstream |
| WAN reply | `203.0.113.50:443` | `198.51.100.10:45001` | Capture WAN |
| LAN reply | `203.0.113.50:443` | `10.20.4.18:51514` | Capture LAN sau reverse NAT |

**Các giá trị là một ví dụ về mapping cụ thể.** Nếu gateway dùng hai WAN, policy routing, NAT pool hoặc kết nối bị retry, phải lập bảng riêng cho mỗi flow. Không suy một source IP public từ gateway interface nếu NAT pool có nhiều địa chỉ.

### 5.1. Khi log chỉ hiển thị một IP

Một access log HTTP thường chỉ in địa chỉ peer, bỏ source port. Nếu hàng trăm máy cùng SNAT, việc ghép request theo public IP + timestamp thô có thể không đủ. Tốt nhất có request ID và proxy/session ID; nếu không, cần port, destination, protocol, thời gian chính xác và NAT mapping, đồng thời ghi giới hạn quy kết.

### 5.2. Khi log hiện X-Forwarded-For

`X-Forwarded-For` hoặc `Forwarded` có thể mang địa chỉ client được một proxy thêm vào. Đây là **metadata HTTP**, không phải IP nguồn của TCP packet sau NAT.

- Header do client tự khai có thể bị giả mạo nếu proxy không làm sạch.
- Nhiều proxy hops có thể tạo chuỗi IP; phải biết trust boundary và rule parsing.
- Không dùng header đó làm bằng chứng quyết định cho NAT mapping trừ khi đã xác minh proxy tin cậy và pipeline log.

Nếu hệ thống dùng PROXY protocol, nguồn gốc cũng được chuyển qua một cơ chế riêng; vẫn cần chính sách trust giữa load balancer và backend.

## 6. Preflight khi chẩn đoán: xác định luồng trước khi xem firewall

Một lỗi NAT/ACL có thể bị nhầm với DNS/TLS. Quy trình chuẩn:

1. Ghi **client thực** (VM, pod, host), source IP/interface, VPN/namespace.
2. Ghi URL/hostname, DNS A/AAAA, remote IP thật của request.
3. Xác định protocol/cổng: TCP 443, UDP 443 (QUIC) hay UDP 53 (DNS).
4. Ghi timestamp ISO 8601 có timezone, số lượt, lỗi và request ID.
5. Xác định default route/policy route và thiết bị SNAT dự kiến.
6. Xác nhận client có đi qua forward proxy hoặc mesh egress không.
7. Chọn phép thử tối thiểu với timeout và **giữ hostname/SNI/certificate verification**.

Ví dụ client Linux:

```bash
# Xem địa chỉ và interface, chỉ đọc
ip -br address
ip rule show
ip route get 203.0.113.50

# Xem DNS được client dùng theo hệ thống
getent ahostsv4 api.internal.example

# Test HTTPS trực tiếp bằng hostname với timeout
curl -v --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health
```

Nếu `curl` qua proxy, `remote_ip` có thể là proxy; không so địa chỉ đó trực tiếp với NAT gateway của origin. Nếu DNS trả nhiều IP, xác nhận IP được chọn trước khi quyết định rule liên quan.

### 6.1. Không nhầm `ip route get` với NAT mapping

`ip route get 203.0.113.50` thường cho biết route và source IP mà **kernel client** sẽ chọn ở địa phương (có thể là `10.20.4.18`). Nó **không** cho biết địa chỉ public sau NAT trên gateway khác. Muốn biết source sau NAT, cần capture/conntrack/log tại ranh giới egress hoặc phía remote.

## 7. Kiểm tra luật NAT và firewall trên Linux theo hướng chỉ đọc

Các lệnh sau chỉ phù hợp khi có quyền tại **đúng gateway**. Trên hệ thống dùng nftables, legacy iptables, firewalld, container NAT hoặc cloud firewall, nguồn policy thực có thể khác.

### 7.1. nftables

```bash
# Xem toàn bộ ruleset và handle/counters hiện có; chỉ đọc
sudo nft -a list ruleset

# Nếu đã biết các bảng/chain tồn tại, có thể xem hẹp hơn
sudo nft list tables
```

Ghi rõ những thông tin:

- Base chain thuộc table/family `ip`, `ip6` hay `inet`; hook `prerouting`, `forward`, `postrouting` và priority.
- Điều kiện source/destination, protocol, port, interface, mark, routing domain và conntrack state.
- SNAT hay `masquerade`, có NAT pool/map nào.
- Rule `drop`/`reject`/`accept` và vị trí log/counter; kiểm tra counters có được bật không.
- Có nhiều chain với priorities khác nhau, rule bypass tracking/offload hoặc policy mặc định không?

**Lưu ý:** `nft -a list ruleset` có thể hiển thị cấu hình bảo mật nội bộ, sets, địa chỉ và comment. Không gửi nguyên output lên nơi công khai; trích đúng điều kiện cần thiết và che thông tin nhạy cảm.

### 7.2. iptables legacy/compatibility

```bash
# Xem rule NAT theo cú pháp, không sửa
sudo iptables -t nat -S

# Xem bộ lọc FORWARD và counter nếu hệ thống dùng iptables
sudo iptables -vnL FORWARD

# IPv6 nếu cần, trên hệ thống còn dùng ip6tables
sudo ip6tables -S
```

Một số distro có `iptables-nft`, nên output iptables có thể là view compatibility của nftables. Không suy từ việc một bảng trống rằng hệ thống không có policy: cloud security group, eBPF, ipset, firewalld, service mesh, NIC offload hoặc firewall phía khác có thể chặn.

### 7.3. Đọc rule và hiểu nguồn ở mỗi hook

Một ví dụ khái niệm theo cú pháp nftables:

```nft
table ip nat {
  chain postrouting {
    type nat hook postrouting priority srcnat; policy accept;
    ip saddr 10.20.0.0/16 oifname "wan0" snat to 198.51.100.10
  }
}
```

**Đây là ví dụ để đọc, không phải lệnh cần áp dụng.** Rule này có thể SNAT traffic từ prefix private đi qua `wan0`. Nó không khẳng định flow thực đã đi `wan0` hoặc không có rule ưu tiên khác; cần đối chiếu routing, counters và packet capture.

Một rule filter forward minh họa:

```nft
table inet filter {
  chain forward {
    type filter hook forward priority filter; policy drop;
    ip saddr 10.20.0.0/16 ip daddr 203.0.113.50 tcp dport 443 accept
    ct state established,related accept
  }
}
```

Ở flow outbound tiêu chuẩn, rule đầu có thể match **source private trước SNAT**. Remote firewall sau gateway lại phải xét **source public sau NAT**. Không copy ví dụ vào production: policy default drop, return path và các chain khác phải do owner quyết định.

### 7.4. ACCEPT ở một chain chưa có nghĩa packet tới WAN

Một packet có thể match ACCEPT ở một điểm, nhưng:

- Một hook/chain khác vẫn có thể drop theo priority/policy.
- Route có thể chọn interface khác, next hop không tới được.
- NAT rule không khớp vì `oifname`/source khác.
- Một thiết bị giữa đường chặn hoặc remote firewall từ chối.
- Packet có thể bị stateful policy ở chặng trả lời hoặc conntrack state.
- Log ACCEPT có thể chỉ mô tả một rule của **packet khác** nếu thiếu 5-tuple.

Vì vậy **counter và packet WAN** mới cho biết packet thực đã đi qua vị trí cần đo.

## 8. Đọc conntrack entry để suy SNAT mapping

### 8.1. Quan sát bảng conntrack, không thay đổi state

Trên Linux có gói `conntrack-tools` và quyền phù hợp:

```bash
# Liệt kê flow TCP (có thể lớn; nên chạy trong cửa sổ chẩn đoán cho phép)
sudo conntrack -L -p tcp

# Ví dụ lọc nguyên tuple ở phía original (tùy phiên bản conntrack)
sudo conntrack -L -p tcp \
  --orig-src 10.20.4.18 \
  --orig-dst 203.0.113.50
```

Các flag lọc và định dạng phụ thuộc phiên bản công cụ. Trên gateway nhiều luồng, output có thể rất lớn, chứa thông tin nội bộ và gây overhead. Chọn cửa sổ thu ngắn, điều kiện hẹp và không chạy giám sát nặng liên tục.

**Tuyệt đối không dùng** `conntrack -D` hoặc `conntrack -F` để “reset lỗi” trong bước khảo sát: đó là thao tác xóa state, có thể cắt hàng loạt kết nối. Không dùng module reload hoặc restart firewall để lấy bằng chứng.

### 8.2. Những trường cần ghi từ một entry

- Protocol: TCP, UDP, ICMP…; với UDP không có TCP handshake.
- Original `src/dst/sport/dport`.
- Reply `src/dst/sport/dport`.
- State/time-to-expire, `UNREPLIED`/`ASSURED` nếu hiển thị.
- ID/zone/mark/counters nếu hạ tầng sử dụng; zone có thể quan trọng trong namespace hoặc NAT phức tạp.
- Timestamp đo, interface/VRF/network namespace của tracker đang được xem.

**Không suy chắc nguồn public** chỉ từ original tuple `src=10.20.4.18`. Trong SNAT flow, reply destination và capture WAN giúp xác định mapping. Với DNAT có thể là **reply source** và original destination thể hiện phép dịch đích; không dùng cách đọc SNAT áp cho mọi NAT entry.

### 8.3. Trạng thái UNREPLIED: chưa thấy chiều về, không phải “remote đã chết”

Entry UDP/TCP có thể xuất hiện với `UNREPLIED` sau khi packet đi. Những nguyên nhân có thể:

- Server chưa phản hồi.
- Packet outbound chưa tới server hoặc bị drop ở ngoài.
- Server đã phản hồi nhưng reply đi đường khác, tracker không thấy.
- NAT/ACL chặn reply, hoặc capture/conntrack ở sai namespace/zone.
- Protocol UDP không gửi response hợp lệ cho request đó.

Cần capture **hai chiều** và log remote; không suy remote host down từ một flag tracker.

### 8.4. Bảng conntrack đầy và hiện tượng gián đoạn

Ở gateway Linux, có thể đọc chỉ số kernel nếu được phép:

```bash
# Chỉ đọc giá trị số lượng entries hiện có và giới hạn cấu hình
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max

# Thống kê conntrack nếu công cụ hỗ trợ
sudo conntrack -S
```

**Không suy nguyên nhân chỉ từ count gần max.** Cần xem counters insert failures, drops, evictions, CPU/memory, protocol mix, state distribution, policy và thời điểm lỗi. Các file `/proc` có thể không có trong container/kernel không dùng module đó; thiết bị cloud/firewall appliance có telemetry khác.

Một hệ thống có thể log `nf_conntrack: table full, dropping packet`, nhưng phải chứng minh log liên quan **cùng khoảng thời gian và luồng**; không suy mọi timeout đều do conntrack table full.

## 9. Packet capture hai phía NAT: bằng chứng trực tiếp nhất

### 9.1. Chọn điểm bắt trước và sau NAT

Giả sử gateway có interface `lan0` và `wan0`. Chỉ chạy khi có quyền; thay interface/IP thật:

```bash
# Điểm A: trước SNAT, lọc client private và dịch vụ đích
sudo tcpdump -ni lan0 -tttt -s 128 -c 80 \
  'host 10.20.4.18 and host 203.0.113.50 and tcp port 443'

# Điểm B: sau SNAT, lọc public NAT và đích
sudo tcpdump -ni wan0 -tttt -s 128 -c 80 \
  'host 198.51.100.10 and host 203.0.113.50 and tcp port 443'
```

Giới hạn `-c` và `-s` chỉ để minh họa giảm phạm vi/khối lượng capture; nếu điều tra TCP options/encapsulation/phân mảnh, cần điều chỉnh có chủ đích. Không thu payload, token hoặc thông tin nhạy cảm khi không cần.

### 9.2. Cặp SYN cho biết NAT đúng hay chưa

Ví dụ:

```text
LAN 10:05:01.100
10.20.4.18.51514 > 203.0.113.50.443: Flags [S], seq ...

WAN 10:05:01.101
198.51.100.10.45001 > 203.0.113.50.443: Flags [S], seq ...
```

Nếu có timestamp/sequence tương ứng và conntrack mapping khớp, có cơ sở packet đã qua SNAT trên gateway. Một log remote tiếp nhận SYN từ public IP đó củng cố rằng flow tới được mạng đối tác.

**Không cần cổng private và public bằng nhau.** Dù source port thay, packet vẫn cùng flow logic qua NAT.

### 9.3. Theo dõi reply cùng cách

```text
WAN 10:05:01.140
203.0.113.50.443 > 198.51.100.10.45001: Flags [S.], ack ...

LAN 10:05:01.141
203.0.113.50.443 > 10.20.4.18.51514: Flags [S.], ack ...
```

Đây là bằng chứng reply đi qua gateway và reverse NAT. Nếu WAN thấy SYN-ACK nhưng LAN không có, điều tra state/reverse NAT/route/firewall chiều về. Nếu server phát SYN-ACK nhưng WAN không thấy, điều tra mạng trung gian/ACL chiều về/đường bất đối xứng, không tự chốt gateway bị lỗi.

### 9.4. Khi chỉ một chiều xuất hiện

| Quan sát | Hướng điều tra ưu tiên | Điều chưa thể khẳng định |
|---|---|---|
| LAN thấy SYN, WAN không thấy | FORWARD policy, route, SNAT, egress ACL, capture point | Một rule cụ thể đã DROP |
| WAN thấy SYN sau NAT, remote không thấy | Mạng trung gian, upstream ACL, routing, capture remote | SNAT gateway sai |
| Remote thấy SYN và gửi SYN-ACK, WAN không thấy | Chiều về, ACL/route, asymmetric path | Remote không phản hồi |
| WAN thấy SYN-ACK, LAN không thấy | Reverse NAT/conntrack, FORWARD reply, route private | Client OS bị lỗi |
| LAN nhận SYN-ACK, client vẫn timeout | Client firewall/socket mismatch, capture consistency, app | “WAN không thông” |
| TCP bắt tay xong, TLS lỗi | SNI, CA, mTLS, proxy, application | NAT chưa hoạt động |
| HTTP 403 với IP public trong remote log | Allowlist/authorization layer của remote | TCP/UDP bị chặn hoàn toàn |
| NAT mapping có, không thấy packet trên WAN | Routing/offload, điểm capture, chain khác | Mapping chứng minh packet đã tới đích |

Đây là **hướng kiểm tra**, không phải bảng kết luận tuyệt đối. Flow offloading, interface/tunnel và bắt gói trên `any` có thể làm thiếu hoặc trùng packet; khi thấy sự khác biệt phải xác minh điểm đo thực.

### 9.5. Offload, checksum và capture point

Trên máy có NIC offload, packet capture tại host có thể cho kích thước/giá trị checksum khác so với packet thực trên dây. Với tunnel, bridge, veth, VXLAN hoặc VPN, gói trên interface vật lý có thể đã được encapsulate. Không gọi packet lỗi chỉ vì tcpdump báo checksum “incorrect” ở chiều output khi checksum offloading đang bật. Nếu cần xác minh, đối chiếu ở thiết bị độc lập hoặc interface phù hợp theo thiết kế.

## 10. Đọc log firewall và bộ đếm đúng trường

Một log firewall có thể chứa:

```text
2026-12-08T10:05:01+07:00
action=DROP rule=partner-allowlist-21
src=198.51.100.10 spt=45001
dst=203.0.113.50 dpt=443
protocol=TCP ingress=outside
reason=source_not_allowed
```

Log gateway LAN:

```text
2026-12-08T10:05:01+07:00
action=ACCEPT chain=FORWARD
src=10.20.4.18 spt=51514
dst=203.0.113.50 dpt=443
protocol=TCP ingress=lan0
```

Hai log được ghép bởi timestamp, cổng/đích/protocol và mapping:

```text
10.20.4.18:51514 -> 198.51.100.10:45001
dest=203.0.113.50:443, protocol=TCP
```

**Kết luận có cơ sở nếu mọi chứng cứ khớp:** local FORWARD policy cho đi, gateway đã SNAT, nhưng firewall đối tác từ chối IP public theo allowlist. Không sửa local FORWARD rule hoặc ứng dụng trên client trước khi làm việc với owner allowlist/egress policy.

### 10.1. Không chỉ nhìn trường action

- `ACCEPT` ở một chain không đảm bảo packet đi hết mọi chain/chặng.
- `DROP` cần biết thuộc **thiết bị nào**, interface, rule ID, priority, pre/post NAT view.
- `REJECT` có thể tạo TCP RST/ICMP error; nguồn gói reset có thể là middlebox.
- `COUNT` tăng chưa chắc là packet của flow đang điều tra nếu rule rộng.
- NAT rule counter hoặc state entry không tự chứng minh remote nhận packet.
- Một log “established” có thể thuộc tracker, không có nghĩa TLS hoặc HTTP đã thành công.

### 10.2. Đồng bộ thời gian và NAT mapping

Nhiều request có thể sử dụng cùng 5-tuple theo thời gian khác nhau; NAT mapping có thể tái sử dụng source port sau timeout. Để ghép log chính xác:

1. Ghi timestamp chi tiết tới millisecond nếu hệ thống hỗ trợ và timezone.
2. Kiểm tra lệch đồng hồ client, gateway, firewall, server.
3. Ghép protocol + private tuple + public tuple + destination tuple.
4. Đối chiếu thời gian mapping được tạo/hết hạn.
5. Sử dụng request ID/connection ID nếu đi qua proxy/L7.
6. Tránh quy người dùng bằng public IP duy nhất khi dùng CGNAT hoặc NAT pool.

**Quy tắc:** “cùng IP và cùng phút” không nhất thiết là cùng kết nối.

### 10.3. Cloud flow logs có thể ghi góc nhìn khác

Security groups, network ACLs, virtual appliance, cloud NAT gateway và cloud flow logs có cách ghi riêng. Một log có thể hiển thị địa chỉ trước dịch, sau dịch hoặc thuộc ENI/vNIC khác. Không áp thẳng quy tắc Linux `FORWARD trước SNAT` vào mọi dịch vụ cloud. Phải xem **vị trí telemetry** và tài liệu của nền tảng/thiết bị, rồi đối chiếu với packet ở điểm độc lập khi có thể.

## 11. Phân biệt lỗi nguồn sau NAT và lỗi phản hồi tầng ứng dụng

### 11.1. Một HTTP 403 không phải lỗi TCP connect

Nếu client nhận:

```text
TCP connected to 203.0.113.50:443
TLS certificate verified for api.internal.example
HTTP/1.1 403 Forbidden
X-Request-ID: req-938
```

thì client đã trao đổi đủ để nhận HTTP response; không nên nói “TCP/443 bị firewall chặn hoàn toàn”. Có thể WAF/API gateway hoặc ứng dụng từ chối IP public, token, tenant hay chính sách. Kiểm tra `req-938` ở đúng điểm phát 403 và điều kiện allowlist.

### 11.2. Nếu chỉ có SYN retransmissions

Nếu client gửi SYN và không nhận SYN-ACK, chưa có HTTP request hoàn tất. Ưu tiên route/ACL/state/TCP listener/return path. Nếu remote firewall có DROP cùng mapping public thì căn cứ khác với một HTTP 403 của API.

### 11.3. Nếu TLS/mTLS thất bại

Một proxy có thể chấp nhận TCP sau NAT nhưng từ chối client certificate; hoặc backend không tin gateway identity. Source IP public chỉ là một đầu vào, **không thay thế chính sách danh tính TLS**. Giữ URL/SNI/CA/cert đúng khi thử, tránh dùng `curl -k` để “loại trừ NAT”.

### 11.4. Nếu HTTP/3/QUIC lỗi còn HTTP/2/TCP khỏe

QUIC thường dùng UDP/443 và conntrack timeout/policy UDP có thể khác TCP/443. Phải thử **HTTP/3 bắt buộc** bằng client hỗ trợ, kiểm tra UDP capture và NAT state; không dùng TCP connect để kết luận UDP cũng được phép. Một mapping TCP thành công không chứng minh QUIC NAT mapping phù hợp.

## 12. Mạng nhiều lớp NAT: đừng dừng ở gateway đầu tiên

Một doanh nghiệp có thể đi qua:

```text
Pod: 10.244.2.17:53001
   |
   | NAT CNI / node egress
   v
Node: 10.20.4.18:48320
   |
   | NAT firewall doanh nghiệp
   v
Public: 198.51.100.10:45001
   |
   | NAT ISP / CGNAT (nếu có)
   v
Public khác: 203.0.113.9:61002
   |
   v
Remote API: 192.0.2.50:443
```

Đó là **ví dụ khái niệm**, không phải mọi cluster đi qua bốn bước NAT. Nếu remote firewall ghi `203.0.113.9`, còn bạn chỉ kiểm tra gateway WAN `198.51.100.10`, có thể tồn tại **NAT lớp sau**. Cần phối hợp với owner upstream/ISP/cloud và mapping tại mỗi hop.

### 12.1. Kubernetes và container

Pod có thể được SNAT sang node IP, egress gateway IP hoặc NAT gateway cloud tùy CNI/chính sách. Một `curl` chạy trên node có source khác pod, không chứng minh flow pod. Với service mesh, egress proxy còn có thể tạo connection riêng.

Trong phạm vi có quyền, xác định:

- Pod IP, node IP, egress gateway, route và network namespace.
- Chính sách egress và NAT rule có áp đúng source selector không.
- Conntrack table nằm ở node/gateway nào; có network namespaces/conntrack zones khác nhau không.
- Cloud NAT/IGW/proxy sau node có dịch thêm không.
- Remote log ghi IP public cuối cùng nào.

Không đọc nội dung secret/sidecar token khi chỉ cần xác minh source IP.

### 12.2. VPN và policy-based routing

Client qua VPN có thể dùng egress NAT IP của VPN, trong khi cùng client ra Internet trực tiếp dùng một IP khác. Rule theo routing table, source prefix, interface hoặc mark có thể chọn một NAT pool khác.

**Không chỉ dựa vào default route.** Đọc `ip rule`, route tới đúng đích và gateway policy; so trường hợp VPN bật/tắt trong điều kiện được phép.

## 13. Ca A — allowlist đối tác vẫn giữ IP cũ sau đổi SNAT pool

### 13.1. Bối cảnh

Trước bảo trì, outbound SNAT là `198.51.100.9`. Sau chuyển egress gateway, các request mới ra từ `198.51.100.10`. Phía đối tác chỉ cho phép nguồn cũ.

Dữ liệu giả định:

```text
Client: 10.20.4.18:51514 -> 203.0.113.50:443
Conntrack: original src 10.20.4.18:51514
           reply dst 198.51.100.10:45001
Gateway WAN: SYN from 198.51.100.10:45001
Partner firewall: DROP src 198.51.100.10, rule source_not_allowed
Old allowlist: 198.51.100.9 only
```

### 13.2. Kết luận

Bằng chứng cho thấy source **sau SNAT** đã thay đổi và remote allowlist không bao gồm source mới. Gateway có thể hoạt động đúng theo NAT pool mới; nguyên nhân là **sự không đồng bộ giữa cấu hình egress và chính sách phía đối tác**.

### 13.3. Hành động có kiểm soát

- Xác định egress IP được phê duyệt bởi owner/network/security.
- Nếu dự kiến dùng IP mới, phối hợp cập nhật allowlist phía đối tác theo change process.
- Nếu IP mới không đúng thiết kế, sửa tại nguồn quản lý NAT/policy routing.
- Sau thay đổi, đo từ đúng client, xác minh source public, response TCP/TLS/HTTP và log đối tác.

Không tự thêm cả dải public rộng để “hết lỗi”.

## 14. Ca B — LAN ACCEPT nhưng packet không xuất hiện trên WAN

### 14.1. Bằng chứng

```text
LAN capture: SYN 10.20.4.18:51514 -> 203.0.113.50:443
Forward filter rule: ACCEPT counter incremented
WAN capture on wan0: no matching SYN
ip route: traffic to destination selects wan1
NAT rule: only matches oifname "wan0"
```

### 14.2. Phân tích

Rule filter ACCEPT không đồng nghĩa flow đã dùng interface `wan0`. Route thực chọn `wan1`; NAT rule giới hạn `wan0` không khớp. Nếu chỉ bắt trên `wan0` thì **điểm bắt gói sai** cũng có thể giải thích sự vắng packet.

Bước tiếp:

1. Kiểm tra `ip rule`/`ip route get` với đúng source/mark nếu có.
2. Xem capture trên **egress thực** và các rule NAT của interface đó.
3. Ghép conntrack mapping với WAN address thực.
4. Kiểm tra downstream ACL trước khi kết luận.

**Kết luận có giới hạn:** đường egress và NAT rule cần đối chiếu; không thể gán lỗi cho `FORWARD` nếu packet đã được ACCEPT ở đó.

## 15. Ca C — server trả SYN-ACK nhưng client không thấy

### 15.1. Bối cảnh

Sau SNAT, SYN tới server thành công. Server log và capture cho thấy SYN-ACK đã phát; client vẫn retransmit SYN.

```text
WAN gateway outbound:
198.51.100.10:45001 -> 203.0.113.50:443 SYN

Server:
203.0.113.50:443 -> 198.51.100.10:45001 SYN-ACK

Gateway WAN:
SYN-ACK seen

Gateway LAN:
No matching SYN-ACK to 10.20.4.18:51514
```

### 15.2. Giả thuyết

- Conntrack mapping không còn hoặc flow bị evict.
- Reply đi vào zone/namespace khác, không khớp tracker.
- Firewall chiều về DROP `INVALID` hoặc policy khác.
- Route về private client sai hoặc bị policy routing tác động.
- Capture LAN sai interface/bộ lọc, packet bị offload/tunnel.

### 15.3. Phép thử phân biệt

Đọc entry original/reply ngay khi lỗi xảy ra, log policy reply, counters, route tới private IP, NAT mapping và capture hai phía. Nếu thấy conntrack entry vẫn đúng, WAN nhận SYN-ACK và một rule reply DROP tăng đúng tuple/time, có cơ sở kết luận policy chiều về. Nếu state đã biến mất, điều tra timeout/eviction và lý do mất state.

Không thay SNAT IP của outbound trước khi biết tại sao **reverse NAT/return** thất bại.

## 16. Ca D — firewall remote ghi source là IP proxy, không phải SNAT client

### 16.1. Tình huống

Client `10.20.4.18` gọi API qua HTTP CONNECT proxy `10.30.0.8`. Proxy tạo session ra Internet, đi qua NAT gateway và xuất hiện ở remote dưới public IP `198.51.100.20`. Kỹ thuật viên dự đoán remote phải thấy `198.51.100.10`, là egress SNAT cho các client direct.

**Hai luồng khác nhau:**

```text
Client: 10.20.4.18:51514 -> Proxy: 10.30.0.8:3128
Proxy:  10.30.0.8:47001 -> Remote: 203.0.113.50:443
                SNAT -> 198.51.100.20:45001 -> Remote
```

### 16.2. Cách nhận diện

- Xem `HTTPS_PROXY`/proxy policy của app.
- Client capture chỉ thấy TCP tới proxy.
- Proxy CONNECT/access logs có hostname và transaction ID.
- Conntrack ở gateway ghi **proxy source** ở original tuple cho session ra ngoài.
- Remote log ghi IP của proxy egress, **không phải** client IP công cộng giả định.

Nếu allowlist cần cho dịch vụ qua proxy, làm việc với owner egress của proxy và bảo mật. Không đề xuất bypass proxy khi nó được tổ chức yêu cầu.

## 17. Ca E — Kubernetes pod ra Internet bằng egress NAT không như dự kiến

### 17.1. Bối cảnh

Pod `10.244.2.17` gọi `203.0.113.50:443`, nhưng remote nhận source `198.51.100.30`. Một lệnh curl trên node lại ra `198.51.100.10`.

Khả năng:

- CNI đã SNAT pod thành node IP/egress gateway.
- Pod được route qua NAT gateway/policy riêng.
- Node chạy curl trong namespace khác pod.
- Service mesh egress proxy tạo session mới.
- NAT pool cloud ánh xạ khác theo subnet hoặc route table.

### 17.2. Phép thử

Ghi pod/source IP, node, namespace, egress policy, route và packet tại node/gateway; ghép remote public tuple và timestamp. Không kết luận “NAT ngẫu nhiên” từ hai lệnh chạy ở **hai nguồn khác nhau**.

### 17.3. Kết luận có thể đưa ra

Nếu theo đường pod, entry conntrack và capture WAN đều cho source `198.51.100.30` trong khi node direct dùng `198.51.100.10`, có bằng chứng hai chính sách egress khác nhau. Cần xác định owner CNI/cloud NAT và allowlist của dịch vụ, không sửa token/API.

## 18. Ca F — UDP/QUIC lỗi sau khi kết nối để rỗi

### 18.1. Triệu chứng

HTTP/2/TCP ổn, HTTP/3/QUIC qua UDP/443 thành công ban đầu nhưng request sau một khoảng idle bị timeout.

```text
12:00:00 QUIC UDP mapping created:
  10.20.4.18:53001 -> 198.51.100.10:45077 -> 203.0.113.50:443
12:00:45 NAT UDP mapping expired (hypothetical)
12:01:00 client sends QUIC data on perceived same connection
12:01:00 gateway creates new mapping or drops datagram
12:01:05 client reports timeout; new QUIC handshake may succeed
```

QUIC Connection ID có thể giúp một số kết nối tiếp tục sau NAT rebinding, nhưng cần server/client path validation và mạng cho phép.

### 18.2. Phân tích

Đây là giả thuyết liên quan **UDP conntrack/NAT idle**, không thể xác minh bằng TCP/443 test. Thu UDP mapping trước/sau idle, public source port, packet tại client/gateway/server, QUIC logs/connection ID và counter. Một vài timeout không đủ kết luận UDP table full.

### 18.3. Xác minh

Trong môi trường được phép, so idle 10/30/60/90 giây, connection mới so với reused, cùng endpoint và tải. Nếu mapping hết hạn gần đúng policy và lỗi xuất hiện khi tái sử dụng flow, có căn cứ đề xuất điều chỉnh cơ chế keepalive/timeout theo thiết kế. Không kéo dài mọi NAT timeout tùy tiện vì ảnh hưởng state capacity và security.

## 19. Ca G — DNAT vào backend làm nhầm source allowlist

### 19.1. Bối cảnh

Một ingress public `203.0.113.80:443` DNAT tới backend `10.30.8.12:8443`. Backend firewall ghi packet từ `198.51.100.25` đến private IP backend. Người vận hành mong firewall nhìn destination public VIP nên rule không khớp.

### 19.2. Phân tích

Trên Linux transit thông thường, DNAT trong PREROUTING đã đổi **đích** trước FORWARD. Một rule tại FORWARD sẽ thấy destination private backend trừ khi dùng metadata original tuple hoặc hook khác. Source thường giữ nguyên nếu không có SNAT bổ sung.

**Không nhầm DNAT với SNAT.** Chủ đề source sau NAT vẫn áp dụng: nếu có hairpin/SNAT sau đó, backend có thể thấy source gateway private thay vì nguồn client gốc. Xác định ranh giới NAT thực trước khi điều chỉnh allowlist trên backend.

## 20. Ca H — NAT pool có nhiều địa chỉ và lỗi chỉ một phần lượt

### 20.1. Triệu chứng

Ứng dụng có 30% request timeout hoặc 403. Source private cố định, đích cố định, nhưng remote thấy ba public egress IP:

```text
198.51.100.10 -> allowlisted -> success
198.51.100.11 -> allowlisted -> success
198.51.100.12 -> not allowed -> denied
```

Đó là mẫu giả định.

### 20.2. Phép thử

Ghi NAT pool/rule selection và source public cho từng request; so firewall log remote theo tuple/time. Không giả định một public IP được chọn vì lần đầu `curl` thấy nó. Khi có LB/ECMP, các kết nối mới có thể chọn khác nhau theo thuật toán hoặc tuyến.

### 20.3. Kết luận

Nếu deny chỉ khớp `198.51.100.12` và đó là địa chỉ thuộc pool egress hợp lệ nhưng chưa nằm trong allowlist, nguyên nhân là **không đồng bộ danh sách IP được phép**. Cần cập nhật theo owner/policy, hoặc chỉnh NAT pool về tập được phê duyệt và đo lại.

## 21. Ca I — Remote ghi HTTP 403 nhưng firewall không DROP TCP

### 21.1. Dữ liệu

```text
Client: TCP connect success, TLS verified
HTTP response: 403, request ID req-411
Remote firewall: ACCEPT TCP/443 from 198.51.100.10
Remote API gateway: DENY source IP according to application allowlist
```

### 21.2. Diễn giải

Có hai lớp policy:

1. Network firewall cho TCP/443 đi qua.
2. API gateway/application từ chối request theo allowlist/danh tính ứng dụng.

Không gọi đây là “firewall mạng chặn kết nối” khi gói đã tới được HTTP. Cần request ID, log của thành phần **phát 403**, public source IP và quy tắc ứng dụng. Nếu client thiếu token/scope, 403 có thể không liên quan NAT; log reason cụ thể mới phân biệt.

## 22. Ca J — Conntrack đầy, thất bại kết nối mới nhưng phiên cũ còn chạy

### 22.1. Triệu chứng

Trong khung giờ cao điểm, connection mới TCP/443 timeout, nhưng kết nối đang có trong pool vẫn trao đổi được dữ liệu. Gateway log `nf_conntrack: table full, dropping packet` cùng thời gian; counters insert_failed tăng.

### 22.2. Điều tra

- Xem `nf_conntrack_count/max`, `conntrack -S` và giám sát thiết bị.
- Đối chiếu thời điểm lỗi với số connection mới, UDP sessions, retransmissions.
- Bắt gói ở LAN/WAN và kiểm tra lúc flow mới có được state không.
- Xem flow cleanup, timeout policy, resource constraints, DDoS/protocol mix nếu có.
- Đối chiếu lý do packet bị drop ở gateway thay vì tự thêm IP allowlist.

**Không xóa conntrack table** để “giải phóng nhanh”: thao tác này có thể phá hàng loạt phiên đang hoạt động. Cần owner/hệ thống phê duyệt biện pháp quản lý state capacity và xác minh SLO sau xử lý.

## 23. Một quy trình chẩn đoán mười bước

### Bước 1 — Xác định giao dịch lỗi thật

Nêu: “Từ client `10.20.4.18`, URL `https://api.internal.example/health`, 12/20 yêu cầu trong 10:05–10:10 ICT bị timeout; giao thức TCP/443; gateway NAT A; remote IP `203.0.113.50`”.

Ghi source host/namespace, destination và số lượt; không gọi chung “Internet lỗi”.

### Bước 2 — Chốt source IP trước NAT và điểm phát

Dùng socket/client capture và thông tin routing. Nếu app ở pod, ghi pod IP/node/egress proxy. Nếu request qua proxy, tách session proxy→origin.

### Bước 3 — Xác minh DNS, đích và route

Ghi hostname, A/AAAA, remote IP mà app dùng, routing table, source policy, egress interface. Nếu DNS chọn IP khác, firewall rule có thể match khác; đừng suy NAT sai trước khi chốt đích.

### Bước 4 — Kiểm tra rule ở đúng hook

Trên gateway, đọc nftables/iptables/cloud policy với hook, priority, interface, state. Ghi **địa chỉ mà rule nhìn thấy** ở điểm đó. Với outbound FORWARD, source thường private trước POSTROUTING SNAT.

### Bước 5 — Tìm conntrack entry tương ứng

So original/reply tuple và mapping private↔public, port translation, state/timeout; không lấy entry gần giống của flow khác.

### Bước 6 — Bắt packet ở LAN và WAN

Xác nhận có SYN/request trước và sau SNAT; nếu mất, khoanh ranh giới. Trên return path, so SYN-ACK/UDP response trước/sau reverse NAT.

### Bước 7 — Đối chiếu firewall/log remote

Xem source public thực, source port, destination, protocol, action/rule, request ID, timestamp. Nếu remote chỉ có X-Forwarded-For, phân biệt nó với IP transport.

### Bước 8 — Chọn giả thuyết có phép thử phản bác

Ví dụ H1: allowlist thiếu public IP mới. Dự đoán remote DROP/403 source public mới nhưng accept nguồn cũ. H2: NAT mapping không được tạo. Dự đoán LAN packet có nhưng WAN packet thiếu/không có reply tuple. H3: reply bị mất. Dự đoán WAN nhận reply nhưng LAN không có. Không sửa đồng thời route/NAT/firewall.

### Bước 9 — Đề xuất xử lý tại nguồn sở hữu

Có thể là gateway SNAT pool, remote allowlist, proxy route, conntrack capacity, CNI/cloud NAT hoặc ứng dụng. Cần đánh giá phạm vi ảnh hưởng, bảo mật, kế hoạch rollback và phê duyệt.

### Bước 10 — Xác minh phục hồi đủ các tầng

Sau thay đổi, đo từ đúng client: private source, public source, mapping, TCP/UDP return, TLS verification, HTTP/gRPC status và request ID. Lặp nhiều lượt qua các edge/pool, giám sát tỷ lệ lỗi và log. Không dừng ở một packet ACCEPT.

## 24. Các sai lầm thường gặp

| Nhận định vội | Vì sao sai | Thao tác đúng |
|---|---|---|
| “Client IP là 10.20.4.18 nên remote phải allowlist IP đó” | Remote sau SNAT thấy public IP | Đo WAN/remote source và mapping |
| “FORWARD ACCEPT nên packet chắc chắn tới remote” | Còn routing/NAT/egress/remote ACL | Capture hai phía gateway và remote log |
| “Conntrack có ESTABLISHED nên HTTP khỏe” | Tracker không biết HTTP/TLS nghiệp vụ | Kiểm tra TLS/HTTP/gRPC và logs |
| “Public IP trong HTTP log chính là máy client” | Có NAT nhiều client hoặc proxy | Ghép NAT tuple/port/time/request ID |
| “Hai tuple conntrack là hai kết nối” | Là original/reply của một entry | Đọc direction/mapping đúng |
| “SNAT luôn đổi source port” | Port có thể giữ nguyên | Quan sát tuple/capture thực |
| “Chỉ xem interface wan0 là đủ” | Routing policy có thể chọn wan1 | Xác định egress thực và capture phù hợp |
| “Không thấy packet là firewall đã DROP” | Có thể sai interface, offload, capture loss | Kết hợp counters/log hai phía |
| “remote 403 nghĩa TCP bị chặn” | Đã có HTTP response từ một thành phần | Tìm source của 403 và auth/allowlist |
| “X-Forwarded-For luôn là IP client thật” | Header có thể bị giả mạo/qua proxy nhiều hop | Xác minh trust boundary |
| “Đổi NAT pool nhưng không cần báo đối tác” | Allowlist của đối tác có thể ràng buộc public IP | Đồng bộ egress và allowlist theo change |
| “Conntrack đầy thì cứ flush table” | Cắt nhiều phiên đang chạy | Thu bằng chứng và xử lý capacity có kiểm soát |
| “TCP/443 được nên QUIC UDP/443 cũng được” | Protocol/state timeout khác | Test HTTP/3/QUIC đúng giao thức |
| “NAT và forward proxy là cùng thứ” | Proxy tạo phiên transport mới | Tách session, proxy log và egress SNAT |
| “Linux FORWARD luôn thấy IP sau NAT” | SNAT thường ở POSTROUTING | Xem hook/priority và điểm log |
| “Một rule counter tăng chứng minh flow này khớp” | Rule có thể rất rộng | Dùng tuple/time/pcap cùng log |

## 25. Mẫu biên bản đối chiếu NAT, firewall, log

```text
Incident: partner API rejects traffic after egress gateway change
Window: 2026-12-08T10:05:00+07:00 - 10:10:00+07:00
Source app: client-17, private IP 10.20.4.18
Target: api.internal.example -> 203.0.113.50:443
Transport: TCP/443, direct connection (proxy checked)
Client original tuple:
  10.20.4.18:51514 -> 203.0.113.50:443
Gateway:
  LAN=lan0; WAN=wan0; conntrack enabled
Conntrack original tuple:
  10.20.4.18:51514 -> 203.0.113.50:443
Conntrack reply tuple:
  203.0.113.50:443 -> 198.51.100.10:45001
WAN packet:
  198.51.100.10:45001 -> 203.0.113.50:443 SYN
Local FORWARD:
  ACCEPT, matched private source, timestamp correlated
Remote firewall:
  DROP, src=198.51.100.10:45001, reason=source_not_allowed
Remote allowlist:
  198.51.100.9 only
Assessment:
  Source translated as expected by current egress NAT;
  remote allowlist denies the translated public source.
Not yet established:
  Whether other NAT pool addresses or all services are affected.
Next owner:
  Network security / partner firewall owner to reconcile approved egress IP.
Validation:
  Confirm remote allowlist and gateway SNAT design, retest TCP/TLS/HTTP,
  private/public tuple, both paths, multiple requests and failure rate.
Sensitive data:
  No credentials/PII; access controlled to NAT mapping and client identifiers.
```

Đây là dữ liệu giả định. Với sự cố thật, ghi công cụ/phiên bản, thiết bị, interface, timezone và độ lệch đồng hồ, counters, vị trí log, thời hạn conntrack mapping và cả thành phần proxy nếu có. NAT logs có thể liên kết public IP tới người dùng; cần hạn chế truy cập, thời gian giữ và tránh chia sẻ raw log không cần thiết.

## 26. Bài tập có đáp án

### Bài 1 — IP nguồn nào remote firewall nhìn thấy?

Client `10.20.4.18:51514` gửi tới server `203.0.113.50:443`. Gateway SNAT thành `198.51.100.10:45001`.

**Đáp án:** Với đường trực tiếp qua gateway, remote firewall thường thấy `198.51.100.10:45001`. Local FORWARD tiêu chuẩn có thể thấy `10.20.4.18:51514` trước SNAT. Cần xác minh đúng hook/điểm đo.

### Bài 2 — Đọc reply tuple

`conntrack` in original `src=10.20.4.18 dst=203.0.113.50 sport=51514 dport=443` và reply `src=203.0.113.50 dst=198.51.100.10 sport=443 dport=45001`.

**Đáp án:** Đây là một entry có mapping SNAT private→public. Reply từ server trả về public IP/port; gateway reverse NAT về client. Không phải hai kết nối riêng.

### Bài 3 — Conntrack ESTABLISHED nhưng HTTP 403

**Đáp án:** Conntrack state không chứng minh HTTP được phép. 403 có thể do WAF/API allowlist, auth, tenant hoặc gateway. Phải xem request ID và lý do từ chối ở tầng phát response.

### Bài 4 — Public IP thay sau deploy

Remote allowlist chỉ có `198.51.100.9`, WAN capture sau deploy thấy `198.51.100.10`, remote firewall DROP source_not_allowed.

**Đáp án:** Kiểm tra source sau NAT đã thay theo thiết kế hay chưa, phối hợp owner egress/allowlist; không sửa firewall FORWARD nội bộ đã ACCEPT hoặc thêm CIDR rộng thiếu kiểm soát.

### Bài 5 — Hai client dùng cùng public IP

Hai private clients có cùng source port 51514 và cùng destination TCP/443, remote chỉ thấy public `198.51.100.10`.

**Đáp án:** Không thể phân biệt client chỉ bằng public IP. Cần source port sau NAT, dest/protocol, timestamp và NAT mapping; nếu có proxy, ghép thêm proxy log/request ID.

### Bài 6 — LAN thấy SYN nhưng WAN0 không có

Route thực chọn WAN1.

**Đáp án:** Xem WAN1 và rule NAT theo egress thực; vắng packet trên WAN0 không chứng minh firewall DROP. Dùng route/policy, counters, conntrack và capture điểm đúng.

### Bài 7 — WAN thấy SYN-ACK nhưng LAN không thấy

**Đáp án:** Điều tra reverse NAT/conntrack state, reply filter, route về client, conntrack zone hoặc capture point. Không quy lỗi cho server khi WAN đã thấy reply.

### Bài 8 — Proxy làm thay nguồn

App gửi qua proxy `10.30.0.8`, proxy tạo phiên mới tới origin.

**Đáp án:** Origin thấy egress IP của proxy (có thể sau SNAT), không tự thấy private app IP. Phân biệt session client→proxy và proxy→server; không xem X-Forwarded-For là IP transport nếu thiếu trust boundary.

### Bài 9 — Connection tracking nhiều entries

`nf_conntrack_count` gần `nf_conntrack_max` và có một request timeout.

**Đáp án:** Chưa đủ chứng minh table full gây timeout. Cần insert_failed/drop counters, log, timestamp/flow, resource và capture. Không flush state tùy tiện.

### Bài 10 — UDP/443 lỗi sau idle, TCP/443 khỏe

**Đáp án:** Có thể do UDP NAT timeout, path migration, firewall state hoặc QUIC server. Dùng strict HTTP/3 test, capture UDP/CID, mapping trước/sau idle và log; TCP success không kiểm tra QUIC.

### Bài 11 — DNAT và FORWARD nhìn đích nào?

Public VIP DNAT sang private backend trước FORWARD trong luồng transit netfilter thông thường.

**Đáp án:** FORWARD thường thấy destination đã DNAT thành private backend; nếu cần match original VIP phải dùng original conntrack tuple/hook thích hợp. Không nhầm với nguồn sau SNAT.

### Bài 12 — Chỉ có firewall log ACCEPT

**Đáp án:** ACCEPT ở một chain chưa chứng minh packet ra WAN, tới server hoặc được HTTP cho phép. Cần route, NAT, capture, remote ACL và app status.

### Bài 13 — Hairpin NAT

Client nội bộ gọi IP public của service rồi được DNAT về server nội bộ; server ghi nguồn là IP gateway private thay vì IP client.

**Đáp án:** Một hairpin SNAT bổ sung có thể giúp symmetric reply; cần xem DNAT/SNAT rules và capture trước/sau. Không mặc định DNAT luôn giữ source trong mọi thiết kế.

### Bài 14 — Firewall log ghi X-Forwarded-For

API log có `X-Forwarded-For: 10.20.4.18`, TCP peer là `198.51.100.10`.

**Đáp án:** XFF là HTTP metadata, có thể do proxy thêm và có thể bị giả nếu không làm sạch. TCP peer là public source trong network log; muốn quy nguồn client cần proxy trust chain và NAT/proxy mapping.

### Bài 15 — Double NAT

WAN gateway ghi source `198.51.100.10`, remote ghi `203.0.113.9`.

**Đáp án:** Có thể có lớp NAT khác phía ISP/cloud hoặc một proxy/egress path khác. Cần chứng minh bằng capture/mapping ở ranh giới kế tiếp, không tự kết luận log nào sai.

### Bài 16 — Vì sao không retry POST bừa bãi?

Client POST trả timeout sau NAT; không có HTTP response.

**Đáp án:** Timeout không chứng minh server chưa xử lý. Trước khi retry nghiệp vụ không idempotent, cần idempotency key, request ID và transaction/server logs. NAT debugging không được tạo giao dịch trùng.

### Bài 17 — ACCEPT private source và DROP public source

Local FORWARD rule ACCEPT `10.20.4.18`, remote firewall DROP `198.51.100.10`.

**Đáp án:** Hai log có thể đúng cho cùng flow nếu SNAT ở giữa. Ghép tuple, cổng, đích, timestamp và rule stage; sau đó xác định allowlist/egress policy cần đồng bộ.

### Bài 18 — Vì sao TIME-WAIT không phải NAT root cause ngay?

Client có nhiều TCP sockets TIME-WAIT cùng lúc remote API lỗi.

**Đáp án:** TIME-WAIT thường là trạng thái TCP bình thường sau đóng; chưa chứng minh NAT table full hoặc port exhaustion. Cần số liệu ephemeral port, connection rate, conntrack count/fail counters và packet/log tương ứng.

## 27. Checklist trước khi báo cáo nguyên nhân

- [ ] Đã xác định **đúng flow**, client source IP/port, đích IP/port, protocol và thời gian.
- [ ] Đã xác minh ứng dụng có dùng proxy, service mesh, egress gateway, CNI hoặc VPN không.
- [ ] Biết **source IP trước NAT** và **sau NAT**, kể cả source port được đổi hay giữ.
- [ ] Đọc được **original/reply tuples** trong conntrack, phân biệt một flow với hai phiên proxy.
- [ ] Biết điểm tạo log và rule đang match địa chỉ **trước hay sau NAT**.
- [ ] Trên Linux đã xét PREROUTING/DNAT, FORWARD, POSTROUTING/SNAT và hook/priority thực.
- [ ] Đã kiểm tra route thực, policy routing/interface egress và NAT pool.
- [ ] Có packet capture hoặc bằng chứng tương đương ở hai phía ranh giới nghi lỗi.
- [ ] Nếu mất reply, đã xét reverse NAT, state expiry, conntrack zone, firewall chiều về và route bất đối xứng.
- [ ] Nếu remote deny, đã đối chiếu allowlist với **public source IP thực** và log rule/request ID.
- [ ] Phân biệt HTTP 403/WAF/auth với TCP timeout, TLS failure và UDP/QUIC state.
- [ ] Với NAT nhiều lớp hoặc cloud, biết mỗi lớp có thể tạo source IP mới và log field khác nhau.
- [ ] Không xóa conntrack, mở allowlist rộng, đổi SNAT pool hoặc restart gateway trước khi thu bằng chứng và có phê duyệt.
- [ ] Báo cáo phân biệt **điều đã chứng minh**, giả thuyết còn lại, owner và kế hoạch kiểm chứng.
- [ ] Sau sửa, đo lại private/public mapping, rule counters, TCP/UDP reply, TLS/HTTP và tỷ lệ lỗi của ứng dụng thật.

**Kết luận:** Địa chỉ nguồn của client **không bất biến** khi gói đi qua NAT, proxy hoặc nhiều lớp egress. Một rule firewall có thể match private source trước SNAT, trong khi log của đối tác chỉ thấy public source sau SNAT; việc hai địa chỉ khác nhau chưa phải mâu thuẫn. Chẩn đoán chính xác đòi hỏi ghép **original/reply conntrack tuples, source port sau dịch, hook/priority của rule, packet trước/sau NAT, nhật ký có timestamp và kết quả TCP/TLS/HTTP**. Khi xác định đúng ranh giới biến đổi và nơi thực sự từ chối traffic, ta có thể xử lý tại đúng nguồn có thẩm quyền mà không sửa cấu hình theo phỏng đoán.
