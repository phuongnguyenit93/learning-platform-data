# Xác định điểm áp dụng chính sách trên máy chủ, router và nền tảng đám mây

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Lập **bản đồ các điểm thực thi chính sách (enforcement points)** trên đường đi của một luồng mạng, từ máy nguồn đến ứng dụng đích và chiều phản hồi.
- Phân biệt chính sách **trên máy chủ**, **router/firewall vật lý hoặc ảo**, **lớp mạng đám mây**, **Kubernetes/CNI** và **proxy/service mesh ở tầng ứng dụng**.
- Xác định một gói có thể bị xử lý ở **interface, direction, zone/VRF, bảng NAT, state/connection tracking, subnet, NIC/ENI, workload** và **L7 route** nào.
- Thu bằng chứng đúng source/destination IP, protocol, port, timestamp và trạng thái NAT trước/sau, thay vì kết luận theo tên rule hoặc giao diện cấu hình.
- Đối chiếu route, listener, policy hiệu lực, counter/log và packet capture tại nhiều điểm để phân biệt **bị chặn**, **không có tuyến**, **không có dịch vụ lắng nghe** và **phản hồi bị mất chiều về**.
- Đề xuất thay đổi chính sách hẹp, có chủ sở hữu, kiểm chứng và rollback; không vô hiệu hóa firewall hàng loạt để thử.

Bài thuộc chương **Firewall và chính sách** của mô-đun **NETWORK_TROUBLESHOOTING**. Mô-đun hướng dẫn chẩn đoán lỗi mạng theo quy trình: xác định triệu chứng và phạm vi, kiểm tra DNS, IP, routing, TCP, TLS, HTTP rồi dùng phép đo, phân tích gói và log để khoanh vùng nguyên nhân. Nội dung ở đây tập trung trả lời câu hỏi: **tại điểm nào trên đường truyền, quy tắc nào có khả năng quyết định cho phép hay chặn đúng luồng đang lỗi?**

> **Nguyên tắc:** tìm thấy một rule `deny` hoặc không thấy rule `allow` **chưa đủ chứng minh** rule ấy đã chặn gói. Cần xác nhận gói có đi qua **điểm áp dụng chính sách**, có khớp **đúng ngữ cảnh trước/sau NAT**, và có quyết định/đếm gói hoặc dấu vết phù hợp tại cùng thời điểm.

## 1. “Điểm áp dụng chính sách” là gì?

Một **policy enforcement point (PEP)** là thành phần hoặc vị trí trong luồng xử lý nơi lưu lượng được kiểm tra theo điều kiện và có thể được **cho qua, từ chối, giới hạn hoặc định tuyến theo chính sách**. PEP không nhất thiết là hộp firewall riêng biệt; nó có thể nằm:

- Trong kernel của máy nguồn hoặc máy đích.
- Tại interface inbound/outbound của router hoặc firewall transit.
- Ở mạng ảo của nhà cung cấp cloud, gắn với NIC/ENI, subnet, workload, network endpoint hoặc luồng đi qua một firewall tập trung.
- Trong CNI của Kubernetes, sidecar service mesh, ingress/reverse proxy, WAF hoặc API gateway.
- Trong lớp identity/authorization của ứng dụng, nơi có thể trả HTTP `403`, `429` hoặc gRPC `PERMISSION_DENIED`.

Có nhiều loại quyết định không cùng lớp. **Network ACL** thường kiểm tra địa chỉ, giao thức, cổng và hướng. **TLS/mTLS** kiểm tra danh tính chứng thư. **WAF** hoặc gateway có thể kiểm tra HTTP method, path, header hoặc token. Không thể tìm nguyên nhân HTTP 403 do yêu cầu thiếu quyền chỉ bằng việc xem TCP firewall rule.

### 1.1. Sơ đồ đường đi hai chiều

```text
Client: 10.20.8.17                              Dịch vụ: 10.40.2.15:8443
        |
        | [A] Host egress firewall / local VPN policy
        v
   Router / VPN gateway
        | [B] ACL interface, VRF, stateful firewall, NAT
        v
   Cloud VPC/VNet network
        | [C] Subnet ACL / cloud firewall / security rule
        v
   Cloud LB / Ingress
        | [D] LB listener, L4/L7 policy, health, WAF
        v
   VM NIC / Pod CNI
        | [E] SG / NSG / network policy / host ingress
        v
   App listener (TCP 8443)
        | [F] TLS / HTTP / application authorization
        |
        +----------- Phản hồi trở về ---------------+
           (có thể khác tuyến, NAT/state và policy)
```

Sơ đồ là mô hình tổng quát; không phải mọi nền tảng đều có cả A–F. Chính sách L3/L4 có thể được áp dụng **trước hoặc sau NAT** tùy thiết bị và vị trí hook. Không giả định một thiết bị luôn nhìn thấy IP đích gốc hoặc IP đã dịch. Quan trọng hơn, **chiều phản hồi** có thể đi qua các điểm khác chiều đi do routing bất đối xứng, load balancing hoặc đường VPN.

**Một bản đồ policy hợp lệ phải mô tả đúng deployment đang chạy**, không chỉ liệt kê các loại firewall có thể tồn tại.

## 2. Bắt đầu từ flow thật, không bắt đầu từ danh sách rule

### 2.1. Thu 5-tuple và ngữ cảnh

Một TCP flow tại một điểm đo được nhận diện bởi:

```text
source IP : source port  ->  destination IP : destination port / protocol
10.20.8.17:52144        ->  198.51.100.40:443 / TCP
```

Giả sử dịch vụ được truy cập bằng `https://api.example.test/health`. Để tra rule chính xác cần thêm:

| Thuộc tính | Ví dụ | Tại sao quyết định policy phụ thuộc |
| --- | --- | --- |
| Nguồn | Host `client-vpn-07`, `10.20.8.17` | ACL/SG có thể theo subnet, identity, tag hoặc địa chỉ sau SNAT. |
| Đích thực | FQDN `api.example.test` → `198.51.100.40` | DNS/CDN có nhiều IP, route khác nhau, policy theo đích. |
| Giao thức/cổng | IPv4, TCP, source port `52144`, dest `443` | TCP/443 khác UDP/443 (QUIC); return dùng cổng nguồn động. |
| Timestamp | `2026-12-08T10:42:17+07:00` | Cấu hình và connection state có thể thay đổi khi incident diễn ra. |
| Môi trường | VPN A, VPC `app-vpc`, namespace/pod, subnet | Policy khác nhau theo vùng, mạng ảo, interface hoặc workload. |
| Entry point | Public LB, internal LB, proxy hoặc direct VM | Traffic tới LB không đồng nghĩa đi thẳng vào VM. |
| NAT mapping | Trước NAT và sau NAT, nếu có | Thiết bị phía sau có thể chỉ thấy IP/port mới. |
| Triệu chứng | SYN timeout, RST/refused, TLS error, HTTP 403/502 | Chỉ ra lớp và điểm đo ưu tiên. |
| Đối chứng | Cùng đích từ subnet khác hoặc cùng nguồn qua endpoint khác | Giúp cô lập policy theo nguồn, vùng, rule, IP family. |

Các địa chỉ `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` dùng trong bài là dải tài liệu, không phải endpoint công khai để thử. Tên `.test`, tên tài nguyên và số liệu đều minh họa. Thay bằng địa chỉ đã được phép kiểm tra.

### 2.2. Đừng trộn các giai đoạn khác nhau

```text
Tên miền → IP được chọn → route/source → TCP SYN/handshake
                → TLS handshake → HTTP/gRPC request → response
```

- Nếu **DNS không phân giải** thì chưa có flow TCP tới địa chỉ đó để đánh giá rule TCP/443.
- Nếu **SYN gửi và không nhận phản hồi**, nghi route/host/network policy hoặc đường về, nhưng chưa biết điểm chặn.
- Nếu **SYN bị RST ngay**, có thể không có listener hoặc firewall `REJECT` bằng TCP reset; không gán nguyên nhân chỉ từ một RST.
- Nếu **TLS đã bắt tay thành công và HTTP trả 403**, network path tới endpoint đầu tiên hoạt động ở thời điểm đó; cần kiểm tra WAF/gateway/app authorization. Một chặng upstream khác vẫn có thể bị chặn.
- Nếu **HTTP 502/504 do gateway** tạo, client → gateway có HTTP response; kiểm tra flow **gateway → upstream** với source IP/port của gateway, không chỉ flow client.

### 2.3. Xác định chính sách gắn vào đâu

Một rule hữu hiệu cần được kiểm tra đủ ba câu:

1. **Được gắn ở đâu?** Interface/VLAN/VRF, host interface, process/user, subnet, cloud NIC/ENI, security group, pod label/namespace, LB listener hay HTTP route?
2. **Áp dụng hướng và dạng packet nào?** Ingress/egress, TCP/UDP/ICMP, IP trước/sau NAT, kết nối mới/đã established, port đích hay port phản hồi?
3. **Quyết định có thực sự xảy ra không?** Effective policy, rule priority/hit count, flow logs, packet capture, state table và timestamp có hỗ trợ không?

Nếu một trong ba câu chưa rõ, ghi **chưa xác minh**. Không dùng tên rule như `allow-web` để kết luận rule đó đang có hiệu lực cho đúng traffic.

## 3. Xác định enforcement point trên máy chủ Linux

Trên Linux, máy nguồn có thể lọc **OUTPUT/egress** còn máy đích lọc **INPUT/ingress**. Máy đóng vai router/gateway có thể lọc **FORWARD**. Trong môi trường nftables/iptables, việc xử lý còn liên quan hook, chain, priority, NAT, network namespace và conntrack.

### 3.1. Hiểu packet path trên host

```text
Ứng dụng local ------> OUTPUT / egress policy -----> NIC
                                                             |
                                                              v
NIC ------> ingress policy / INPUT -----> socket listener local

NIC ------> FORWARD policy (nếu host làm router) -----> NIC khác
```

Sơ đồ rút gọn, không phải mô tả đầy đủ các netfilter hooks (`prerouting`, `input`, `forward`, `output`, `postrouting`) hoặc thứ tự conntrack/NAT. Với nftables, **chain hook và priority** quyết định nhiều bước xử lý. Policy `accept` trong một base chain không đồng nghĩa gói không thể bị **base chain khác hoặc tầng sau drop**. Không đọc mỗi dòng `accept` mà bỏ qua toàn bộ path.

### 3.2. Các lệnh đọc-only ban đầu

Dùng lệnh phù hợp hệ điều hành và quyền được phép:

```bash
date --iso-8601=seconds
ip -br addr
ip -4 route get 198.51.100.40
ip rule show
ss -lntp
```

- `ip route get` cho source IP, interface và next hop **dự kiến** đối với đích; không chứng minh gói đã ra interface.
- `ip rule show` cần thiết nếu host dùng policy routing theo source/mark/table.
- `ss -lntp` quan sát socket **LISTEN ở đúng host/namespace**; listener tồn tại chưa bảo đảm firewall cho phép.
- Với IPv6 cần ghi đích IPv6 và dùng `ip -6 route get ...`; không suy từ phép đo IPv4 sang IPv6.
- Nếu process trong container/pod, kiểm tra **đúng network namespace và CNI path**; route/filter của host chưa chắc đại diện network stack bên trong container.

### 3.3. nftables: chain, hook, priority và counter

Trên hệ thống dùng nftables, đọc rule set đầy đủ:

```bash
sudo nft -a list ruleset
```

Đọc các yếu tố:

- `table`/`family` (`ip`, `ip6`, `inet`, `bridge`…), tránh bỏ sót IPv6 hoặc bridged traffic.
- `chain` có `type filter`, `hook input/output/forward`, `priority` và `policy`.
- Điều kiện khớp `iifname`, `oifname`, `ip saddr`, `ip daddr`, `tcp dport`, `udp dport`, `ct state`, sets/maps.
- Verdict `accept`, `drop`, `reject` và các nhánh jump/goto; cần xét **toàn bộ chain path và rule order**.
- `counter packets/bytes` **nếu rule có counter**; một rule không có counter không thể đo hit theo cách đó.

Ví dụ cấu hình **minh họa để đọc, không áp dụng**:

```nft
table inet example_filter {
  chain input {
    type filter hook input priority 0; policy drop;
    ct state established,related accept
    ip saddr 10.20.0.0/16 tcp dport 8443 accept
  }
}
```

Diễn giải: chain `input` mặc định drop nếu không khớp luật cho phép tại chain này; kết nối đã được tracking là established/related có luật cho qua; luồng TCP tới port 8443 được phép **chỉ khi source IP mà chain quan sát nằm trong `10.20.0.0/16`**. Nếu NAT phía trước đổi source thành `198.51.100.8`, luật `ip saddr 10.20.0.0/16` có thể không khớp.

Đây chỉ là ví dụ logic. Không suy rằng luật đơn lẻ trong nftables hoàn toàn quyết định nếu còn chain ở hook khác, policy ngoài kernel hoặc security group cloud. **Không thực thi** đoạn cấu hình ví dụ trên production.

### 3.4. iptables, firewalld và ufw

Nếu hệ thống còn dùng iptables (hoặc frontend tương thích nftables), có thể xem:

```bash
sudo iptables -S
sudo iptables -L -n -v --line-numbers
sudo iptables -t nat -S
sudo ip6tables -S
```

`iptables -L -v` có thể cho counters để so **delta trước/sau một phép thử được phép**; tổng packet counter kể từ lúc được tạo không có nghĩa một flow hiện tại đã khớp. Hệ thống có thể có cả frontend iptables-nft và rules nftables khác; cần xác minh backend. Không chạy lệnh `-Z` (zero counters), `-F` (flush rules) hoặc `-P ACCEPT` để “chẩn đoán nhanh”.

Nếu dùng firewalld:

```bash
sudo firewall-cmd --state
sudo firewall-cmd --get-active-zones
sudo firewall-cmd --zone=public --list-all
```

Tên `public` chỉ là ví dụ: lấy zone thực từ `--get-active-zones`, kiểm tra source/interface được gán, rich rules và policies liên quan. `firewall-cmd` cho phép cấu hình runtime/permanent; chỉ dùng các lệnh **xem** trong bài.

Nếu dùng UFW:

```bash
sudo ufw status verbose
sudo ufw status numbered
```

Trạng thái UFW hoặc firewalld không thay thế kiểm tra datapath và nftables/iptables rules thực nếu có nguồn quản trị khác, container runtime hay phần mềm bảo mật cài thêm.

### 3.5. Vì sao counter/log chưa đủ một mình?

- Counter cao có thể đến từ **traffic của nhiều nguồn khác**, health check hoặc phép thử trước đó.
- Counter không đổi có thể do **gói chưa đi qua hook/rule** hoặc do logging/counter chưa cấu hình, không tự chứng minh route đúng.
- Rule có `log` nhưng log thiếu không loại trừ drop: có thể rate-limit, sampling, sai interface hoặc rule không khớp.
- Một counter có tăng cần đối chiếu thời điểm, flow filter và điều kiện rule; nếu rule rộng, không tự gán cho riêng request đang điều tra.
- Một verdict `accept` ở host chỉ nói về **điểm host**, không chứng minh upstream đã nhận hoặc lớp cloud cho qua.

### 3.6. Firewall trên máy chủ Windows

Windows Defender Firewall có thể có rule theo **network profile, direction, local/remote address, protocol, port, program, service** và các điều kiện khác. Cần xem **effective policy** của hệ thống, không chỉ một GPO hoặc một rule thủ công.

Các lệnh PowerShell đọc-only:

```powershell
Get-Date -Format o
Get-NetIPConfiguration
Get-NetConnectionProfile
Get-NetFirewallProfile -PolicyStore ActiveStore
Get-NetFirewallRule -PolicyStore ActiveStore |
  Where-Object { $_.DisplayName -like "*API*" } |
  Select-Object DisplayName, Enabled, Direction, Action, Profile
```

`*API*` là filter minh họa; **không tìm thấy rule theo tên không chứng minh firewall không có rule khớp**, vì có thể rule chung, service/program rule hoặc default policy. Muốn phân tích một rule cụ thể có thể nối tới bộ lọc cổng và địa chỉ:

```powershell
Get-NetFirewallRule -PolicyStore ActiveStore |
  Where-Object { $_.DisplayName -like "*API*" } |
  Get-NetFirewallPortFilter
```

Đồng thời kiểm tra `Get-NetFirewallAddressFilter` và những ràng buộc chương trình/dịch vụ theo rule phù hợp, nếu có quyền. Một rule `Allow TCP 8443` không đủ nếu rule khác có precedence chặn, profile không khớp hoặc listener không tồn tại.

Đọc listener thực ở máy đích:

```powershell
Get-NetTCPConnection -State Listen |
  Where-Object { $_.LocalPort -eq 8443 } |
  Select-Object LocalAddress, LocalPort, State, OwningProcess
```

`Test-NetConnection -Port` kiểm tra **TCP** tới địa chỉ/port từ đúng máy chạy lệnh, không xác minh UDP, TLS, HTTP hay mọi chính sách trên đường. Để xác định điểm rơi gói có thể cần Windows packet trace và Windows Filtering Platform logs theo quy trình của đội vận hành; không tự bật ghi log payload diện rộng.

## 4. Router, firewall transit và VPN: đúng interface, chiều và state

### 4.1. ACL trên router không phải host firewall

Một ACL có thể được gắn **inbound** hoặc **outbound** tại interface/subinterface/VLAN/zone khác nhau:

```text
LAN client --> [Router interface A: ACL IN]
                [route lookup / forwarding]
                [Router interface B: ACL OUT] --> Cloud/VPN

Phản hồi từ cloud --> [Interface B: ACL IN]
                       [route lookup]
                       [Interface A: ACL OUT] --> Client
```

Tên `IN`/`OUT` được xác định **theo hướng đi qua interface của thiết bị**, không theo “người dùng gửi request” hay “Internet đi vào”. Nếu rule chỉ nằm trên interface A outbound, nó không nhất thiết kiểm tra SYN đang đi từ LAN vào interface A.

Một thiết bị có VRF, zone-based firewall, VLAN SVI, port-channel, tunnel hoặc logical interface. Cần xác định flow đang đi qua **đúng bảng định tuyến/VRF và interface vật lý/ảo** nào. Không chỉ xem ACL ở default gateway khi route có thể chuyển qua tunnel hoặc policy routing.

### 4.2. Stateful và stateless: sự khác biệt quyết định chiều trả về

| Loại | Cách xử lý kết nối | Điều cần kiểm tra |
| --- | --- | --- |
| **Stateless ACL** | So từng packet độc lập với rule và direction; không mặc nhiên cho qua phản hồi. | Phải kiểm tra luật chiều đi **và chiều về**, gồm cổng nguồn động/ephemeral. |
| **Stateful firewall** | Duy trì trạng thái flow/connection để nhận biết phản hồi của kết nối được theo dõi. | Connection state, timeout, NAT mapping, route bất đối xứng và trường hợp luồng không được tracking. |
| **Application proxy/WAF** | Tạo phiên/response riêng, quyết định theo nội dung HTTP/gRPC, token, header hoặc rate limit. | Request IDs, route, WAF/rule action, upstream policy, HTTP status và log gateway. |

Với TCP:

```text
Client: 10.20.8.17:52144  --> Server: 10.40.2.15:8443
SYN đi   : source port 52144 -> destination port 8443
SYN-ACK về: source port 8443 -> destination port 52144
```

Một stateless ACL lọc chiều về có thể phải cho phép **destination port 52144** hoặc một khoảng ephemeral phù hợp với client; không chỉ mở port 8443 cả hai chiều rồi kết luận phản hồi thông. **Khoảng ephemeral thực** phụ thuộc OS, NAT và cấu hình hệ thống; không ghi cứng một dải rộng khi chưa thu dữ liệu thực.

Trên stateful firewall, phản hồi thường được phép theo state của kết nối đã qua; nhưng nếu SYN đi qua firewall A còn SYN-ACK về qua firewall B **không chia sẻ state**, B có thể drop. Với UDP, nhiều thiết bị tạo trạng thái tạm theo 5-tuple và timeout ngắn hơn TCP; cần đọc chính sách và log thật.

### 4.3. NAT làm thay đổi rule match

Ví dụ SNAT:

```text
Trước SNAT:
  10.20.8.17:52144 -> 198.51.100.40:443/TCP
Sau SNAT:
  203.0.113.5:61042 -> 198.51.100.40:443/TCP
```

Firewall ở phía **sau SNAT** có thể nhìn thấy source `203.0.113.5:61042`, không thấy `10.20.8.17:52144`. Với DNAT/load balancer, IP/port đích thay đổi trước khi tới backend. Cần lấy:

- NAT translation table hoặc connection tracking record theo timestamp.
- 5-tuple tại **trước và sau** điểm dịch địa chỉ.
- Interface ingress/egress, zone/VRF và rule/route được áp dụng.
- Những exception của platform (ví dụ policy đánh giá trên original IP hay translated IP).

Không áp quy tắc “ACL luôn xét IP trước NAT” hoặc “luôn xét IP sau NAT”: **thứ tự xử lý và ngữ nghĩa matching phụ thuộc nền tảng/hook**. Xác minh ở đúng thiết bị và phiên bản.

### 4.4. Tách ACL drop khỏi mất tuyến

Nếu router không có tuyến hợp lệ hoặc adjacency ARP/ND tới next hop lỗi, gói có thể **không qua được chặng tiếp theo** dù ACL cho phép. Ngược lại, route đúng không đảm bảo ACL cho qua.

Bảng phân biệt:

| Quan sát | Hỗ trợ giả thuyết nào | Chưa thể kết luận |
| --- | --- | --- |
| FIB có next hop, packet capture trước ACL thấy SYN, drop log theo đúng tuple | Policy có khả năng chặn tại điểm đo. | Tất cả lỗi ứng dụng đều do rule này nếu không cùng timestamp/flow. |
| Route lookup chỉ sang tunnel khác dự kiến | Sai ngữ cảnh đường đi/policy routing. | Firewall trên đường cũ đã chặn. |
| SYN qua egress firewall, server không nhận | Có điểm mất gói sau egress. | Server host firewall chắc chắn chặn; còn transit/cloud. |
| Server nhận SYN, phát SYN-ACK; client không thấy | Nghi chiều về, state/NAT/ACL. | TCP listener của server không chạy. |
| Host/firewall `ACCEPT`, app trả HTTP 403 | L3/L4 qua điểm này trong lần đo. | HTTP authorization đúng; WAF/L7 có thể từ chối. |

## 5. Điểm áp dụng chính sách trên AWS

**Ví dụ về các lớp thường gặp:** Security Group (SG), Network ACL (NACL), AWS Network Firewall hoặc firewall appliance theo route, các policy gắn với load balancer/WAF, host firewall, và các chính sách của workload/container. Chỉ liệt kê **lớp có thật trong đường đi đang chẩn đoán**.

### 5.1. Security Group gắn với network interface

Trong Amazon VPC, **Security Group** là bộ luật *allow* stateful liên quan tới tài nguyên/elastic network interface (ENI) phù hợp. Đối với một kết nối được tracking, lưu lượng phản hồi thường được phép dựa trên state và không đòi một outbound rule tương ứng với cổng ephemeral như stateless NACL. Vẫn phải xét ngoại lệ/chi tiết connection tracking theo tài liệu và triển khai thực, đặc biệt khi có đường bất đối xứng hoặc middlebox.

Để xác định SG nào liên quan:

1. Từ IP backend hoặc VPC endpoint, truy ra **ENI/resource thực**, subnet, VPC và các SG gắn vào **đúng ENI**.
2. So inbound rules cho source mà ENI thực thấy, protocol và destination port.
3. So outbound rules cho luồng **mở kết nối mới từ tài nguyên ấy** (ví dụ app → DB). Đừng nhầm với response của inbound flow stateful đã tracking.
4. Nếu có nhiều SG, hiểu rằng **allow rules được hợp nhất** cho ENI; một SG không có allow phù hợp không chứng minh bị chặn nếu SG khác cho phép.
5. Kiểm tra LB có **SG riêng** và chặng LB → target có source/port khác; không dùng inbound SG của target để phán rule của listener.
6. Đối chiếu VPC Flow Logs/telemetry và đường đi; `ACCEPT` tại ENI không chứng minh process nhận/đáp TCP hay TLS thành công.

**SG không cung cấp luật `deny` tùy ý giống NACL.** Không có allow phù hợp nghĩa traffic không được cho phép trong scope của SG, nhưng để chứng minh nguyên nhân incident vẫn cần đúng ENI, tuple, source sau NAT và các lớp ngoài SG.

### 5.2. Network ACL gắn với subnet

NACL hoạt động **stateless** ở mức subnet; rule được đánh giá theo thứ tự số rule/ưu tiên được nền tảng quy định, có thể **allow hoặc deny**. Cần xem cả ingress và egress của **subnet nguồn và subnet đích** trong đường đi, không chỉ NACL gắn subnet đích.

Ví dụ đối với SYN từ `10.20.8.17:52144` tới `10.40.2.15:8443`:

- Chiều vào subnet server: đích TCP/8443 phải phù hợp allow theo source/direction.
- Chiều ra subnet server: SYN-ACK có **destination port 52144** ở phía client, cần cho phép return theo stateless NACL.
- Chiều về phía subnet client (nếu thuộc VPC với NACL): phải xét các rule ingress tương ứng.
- Port thực sau NAT có thể là cổng khác: kiểm tra bản dịch trước khi đối chiếu rule.

Một server SG inbound allow 8443 không bù được NACL deny. Ngược lại, NACL allow không bù được SG/host firewall deny.

### 5.3. Network Firewall, routing và flow logs

Nếu traffic được định tuyến qua AWS Network Firewall, Gateway Load Balancer hoặc firewall appliance:

- Kiểm tra route table có thật sự **đưa flow qua endpoint firewall** không.
- Kiểm tra policy/zone/rules, state tracking, NAT và đường về tương ứng.
- Lưu ý tuyến bất đối xứng có thể làm stateful inspection thất bại.
- Phân biệt SG/NACL tại ENI với rule của firewall tập trung; một log `ACCEPT` ở lớp này **không thay** chứng cứ ở lớp khác.

**VPC Flow Logs** có thể cho biết quyết định `ACCEPT`/`REJECT` trong ngữ cảnh giao diện quan sát, nhưng là dữ liệu tổng hợp/có độ trễ, cấu hình và phạm vi thu khác nhau. Đừng xem một dòng `ACCEPT` là bằng chứng packet đã được ứng dụng xử lý; đừng xem thiếu record là bằng chứng không có traffic.

**Reachability Analyzer** hỗ trợ phân tích đường kết nối dựa trên cấu hình mạng hỗ trợ; không phải phép gửi gói end-to-end từ ứng dụng và không kiểm chứng tất cả host firewall/TLS/HTTP runtime. Dùng kết quả để ưu tiên điểm đo, không thay capture/log thực.

## 6. Điểm áp dụng chính sách trên Azure

### 6.1. NSG ở subnet và NIC

Azure **Network Security Group (NSG)** có thể được liên kết với **subnet** hoặc **network interface (NIC)**, với quy tắc inbound/outbound. Trong trường hợp cả hai đều áp dụng, traffic cần được chấp nhận qua các NSG liên quan; một tầng chặn đủ khiến gói không đi tiếp. NSG có stateful flow handling và các rule mặc định, nhưng vẫn phải kiểm tra luồng mới, chiều đi/về, routes và proxy/firewall thêm.

Để khoanh vùng:

1. Xác định **NIC thực của VM/endpoint**, IP private/public và subnet.
2. Ghi các NSG gắn vào **NIC và subnet**, bao gồm policy hiệu lực tại thời điểm lỗi.
3. So source/destination mà NSG đánh giá, protocol/cổng, hướng, service tags, Application Security Groups (ASG) nếu có.
4. Trong một NSG, đọc rule theo priority (số priority nhỏ hơn có ưu tiên trước), kể cả default rules.
5. Sử dụng **Effective security rules** để kiểm tra tổng hợp chính sách có hiệu lực với NIC, thay vì chỉ xem một NSG tùy chọn.
6. Nếu có Azure Firewall/NVA, UDR, VPN/ExpressRoute hoặc Application Gateway/WAF, lập bản đồ những điểm đó riêng theo route và chặng thực.

**Azure Network Watcher IP flow verify** có thể hỗ trợ kiểm tra một tuple dự kiến được allow/deny ở quy tắc NSG của một VM NIC trong phạm vi hỗ trợ. Đó là phân tích chính sách, **không thay thế** việc chứng minh packet đến ứng dụng; cần kết hợp log và capture nếu hiện tượng runtime khác kết quả mô hình.

### 6.2. Azure Firewall và network appliance

Khi VNet route table hoặc UDR đưa traffic qua Azure Firewall/NVA:

- Xác định hướng đi và return path qua firewall có đối xứng hay không.
- Xem đúng loại rule collection (network, application, NAT tùy cấu hình) và thứ tự/chính sách áp dụng.
- Phân biệt DNAT public IP → private target với traffic nội bộ VM → VM.
- Xác minh flow logs, firewall diagnostics, backend listener và NSG ở NIC/subnet tiếp theo.

Không xem `allow` tại Azure Firewall là kết luận traffic đã qua NSG hoặc host firewall. Mỗi quyết định chỉ có ý nghĩa tại **đúng PEP**.

## 7. Điểm áp dụng chính sách trên Google Cloud

Trong Google Cloud, VPC firewall rules và các chính sách firewall cấp cao hơn có thể áp dụng theo **VPC, target VM/NIC, direction, source/destination, protocol/port, tag hoặc service account**, tùy loại policy và cấu hình. Việc đánh giá thứ tự giữa các lớp policy cần dựa trên **effective rules và hierarchy thực** của dự án/tổ chức, không coi một rule đơn lẻ là toàn bộ quyết định.

### 7.1. Các câu hỏi quan trọng

- VM/instance **thực nhận packet** nằm trong VPC/network/interface nào?
- Rule nhắm đúng instance theo target tag/service account hay loại selector khác không?
- Flow đang là ingress vào VM hay egress từ VM? Có cloud load balancer, proxy và chặng backend riêng không?
- Có hierarchical firewall policy/global/regional policy phù hợp, rule priority, deny/allow/go-to-next hoặc ngoại lệ áp dụng không?
- Có route đến VPN/Interconnect, Cloud NAT, appliance hoặc load balancer làm thay đổi đường/source IP không?
- VM có host firewall, Kubernetes NetworkPolicy hoặc service mesh chặn tiếp không?

Ở VPC firewall thông thường có **quy tắc ngầm định** trong những trường hợp nhất định, thường được mô tả như ingress deny và egress allow nếu không có quy tắc khác ưu tiên hơn; nhưng chính sách tổ chức/hierarchical hoặc cấu hình riêng có thể thay đổi kết quả hiệu lực. **Không dùng implicit rule như kết luận nếu chưa xem effective policy ở môi trường thật.**

### 7.2. Công cụ hỗ trợ chẩn đoán

- **VPC Flow Logs** và **Firewall Rules Logging** cung cấp thông tin flow và decision trong phạm vi được cấu hình, có thể sampling, aggregation và độ trễ.
- **Network Intelligence Center Connectivity Tests** giúp phân tích đường kết nối theo cấu hình/tính năng hỗ trợ; không thay packet capture hay application logs.
- Phải đối chiếu effective VPC/firewall policies, target instances, route, load balancer backend và OS firewall.
- Nếu VM ở GKE cluster, rule VPC dành cho node không nhất thiết biểu diễn đầy đủ policy giữa pod; cần kiểm tra CNI/NetworkPolicy và NAT.

Cloud firewall “đang allow” ở một vị trí **không** chứng minh ingress tới pod hoặc TLS/HTTP thành công. Đó là bằng chứng hữu ích để tiếp tục đi xuống các PEP phía sau.

## 8. Kubernetes, CNI, service mesh và proxy: policy nào thuộc lớp nào?

### 8.1. Kubernetes NetworkPolicy

Một **Kubernetes NetworkPolicy** thông thường chọn pod bằng `podSelector` trong namespace và có thể áp ingress/egress. Với loại traffic mà pod đã bị cô lập theo direction, các policy cho phép được **cộng hợp** theo ngữ nghĩa Kubernetes; không phải rule đầu tiên khớp giống mọi router ACL. Việc **thực thi** phụ thuộc CNI/network policy implementation đang hỗ trợ feature đó.

Ví dụ YAML **để học cách đọc, không triển khai**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-api-from-gateway
  namespace: app
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              team: gateway
      ports:
        - protocol: TCP
          port: 8443
```

Nếu policy này được áp dụng và CNI hỗ trợ, nó chọn pod có nhãn `app=api` trong namespace `app`, cho phép traffic TCP/8443 từ pod thuộc namespace có nhãn `team=gateway` theo điều kiện nêu trên. **Không có nghĩa** tất cả traffic khác đều bị chặn nếu còn những NetworkPolicy khác cùng chọn pod và mở thêm ingress; các cho phép được hợp nhất. Cũng phải xem **egress isolation của pod nguồn** nếu có.

Một số điều kiện gây nhầm lẫn:

- **Service ClusterIP hoặc LB VIP khác pod IP**: NAT/LB có thể chuyển đích trước khi policy kiểm tra; điểm chính xác phụ thuộc CNI.
- **NetworkPolicy chỉ áp dụng khi CNI thực thi**; resource có mặt trên API server không tự bảo đảm datapath thực thi.
- **Không có policy** không có nghĩa không có cloud/host firewall, service mesh authorization hoặc admission policy.
- **DNS egress** có thể cần được cho phép riêng khi pod bị egress-isolated; đừng nhầm lỗi phân giải với deny TCP/8443.
- **Policy target theo labels/namespaces**: sai nhãn hoặc namespace dẫn tới rule không áp vào pod dự kiến, dù YAML trông đúng.
- CNI như eBPF-based có thể có chính sách mở rộng riêng, precedence và log riêng; không gộp chúng vào core NetworkPolicy khi chưa xem deployment.

### 8.2. Service mesh và L7 authorization

Proxy sidecar/ambient gateway có thể thực thi:

- mTLS client/server identity và trust policy.
- Authorization theo principal/service account, namespace hoặc HTTP method/path.
- Destination routing, retries, circuit breaker và rate limit.
- gRPC/HTTP response có nội dung phân biệt `403`, `429`, `503` hoặc `grpc-status`.

Nếu trace cho thấy kết nối tới sidecar đã được thiết lập rồi sidecar trả `HTTP 403`, **không kết luận VPC firewall chặn TCP**. Đó có thể là L7 authorization. Ngược lại, service mesh logs không có request có thể do traffic chưa đến pod, hoặc tracing/logging bị sampling; phải dùng capture và network counters để định vị.

### 8.3. Lộ trình nhiều PEP đối với pod

```text
Client --> Cloud LB/WAF --> Ingress gateway pod
                                  |
                                  | CNI egress policy của gateway pod
                                  v
                         Service/Pod routing
                                  |
                                  | CNI ingress policy của app pod
                                  v
                          Sidecar / mesh authz
                                  |
                                  v
                            App port 8443
```

Từng điểm cần một câu hỏi riêng:

- Cloud LB có forward tới **đúng target** và port không?
- Cloud firewall/SG/NSG của node/NIC cho chặng ấy không?
- Egress NetworkPolicy của gateway pod có cho đi không?
- Ingress NetworkPolicy của app pod có cho source/port đó không?
- Mesh mTLS/AuthorizationPolicy có chấp nhận danh tính và method không?
- App có listener, TLS/SNI và route phù hợp không?

Không mở host firewall để “khắc phục” một deny L7 do token không hợp lệ. Không tắt mesh authorization để thử trên production khi chưa có quyền và đánh giá tác động bảo mật.

## 9. Lập bản đồ policy thực theo một flow end-to-end

### 9.1. Kịch bản minh họa

Một client `10.20.8.17` trên VPN A gọi `https://api.example.test/health`. DNS chọn VIP `198.51.100.40:443`. LB chuyển vào ingress rồi tới VM/pod API `10.40.2.15:8443`. Client báo **TCP connect tới VIP thành công nhưng HTTP 502**.

Sơ đồ:

```text
Client 10.20.8.17:52144
  |
  | (1) host egress policy; VPN route
  v
VPN Gateway / Firewall
  |
  | (2) ACL, NAT, connection tracking
  v
Cloud ingress / LB VIP 198.51.100.40:443
  |
  | (3) cloud network and LB listener policy
  v
Ingress proxy
  |
  | (4) NEW TCP 10.40.1.10:44000 -> 10.40.2.15:8443
  |     network policy, cloud SG/NSG, firewall, routing
  v
Backend 10.40.2.15:8443
  |
  | (5) host firewall, socket listener, TLS/mTLS, application
  v
HTTP response / gRPC status
```

Ở chặng (4), **source** là ingress proxy, không nhất thiết còn `10.20.8.17`. Header `X-Forwarded-For` hoặc `Forwarded` có thể chuyển danh tính client đến ứng dụng, nhưng **đó là dữ liệu HTTP**, không tự thay đổi source IP của network ACL. Chỉ một proxy tin cậy mới nên được phép cung cấp các header này; không dùng header client tự gửi để chứng minh nguồn ở lớp mạng.

### 9.2. Ma trận enforcement point

| Thứ tự | Điểm đo | Flow mà điểm đó thấy | Chính sách/đối tượng | Bằng chứng tối thiểu |
| --- | --- | --- | --- | --- |
| 1 | Client egress | `10.20.8.17:52144 → 198.51.100.40:443` | Host outbound, local VPN policy | Source/interface, capture SYN và OS policy. |
| 2 | VPN gateway | Có thể trước/sau SNAT | Interface ACL, stateful firewall, NAT, VRF | Translation mapping, allow/drop log, ingress/egress capture. |
| 3 | Cloud LB / VIP | TCP tới `198.51.100.40:443` | LB listener, cloud SG/NSG/firewall, WAF nếu HTTP | LB listener/target status, logs, flow telemetry. |
| 4 | Ingress upstream egress | `10.40.1.10:44000 → 10.40.2.15:8443` | Proxy egress, CNI, cloud network policy | Upstream host, error reason, source port/route. |
| 5 | Backend NIC/host | Flow từ ingress (hoặc sau NAT) tới `8443` | Cloud ingress, host INPUT, CNI ingress | Packet capture, effective policy, listener. |
| 6 | Ứng dụng | HTTP request sau TCP/TLS | mTLS, WAF, authz, route | Request ID, TLS/app logs, response status. |
| 7 | Chiều về | `8443 → 44000` và các phiên khác | Stateful return hoặc stateless reverse rules | SYN-ACK/response capture, NAT state, return route. |

**Phân tích triệu chứng:** client đã nhận **HTTP 502 từ LB/ingress**, nghĩa là kết nối tới **tầng trả 502** đã hoạt động ở mức HTTP. Không mở ngay firewall client → VIP. Trước tiên đọc ingress upstream error: có thể ingress không nối được `10.40.2.15:8443`, bị host firewall hoặc cloud policy ở chặng (4)–(5) chặn; cũng có thể backend TLS lỗi hay trả response không hợp lệ. Chỉ log/capture tại chặng upstream mới phân biệt được.

### 9.3. Ví dụ một rule “allow 443” nhưng không liên quan

Đội vận hành tìm thấy cloud SG cho VM:

```text
Inbound:
  allow TCP 443 from 10.20.0.0/16
```

Họ kết luận “VM đã mở 443 cho VPN A”. Nhưng ingress thực kết nối tới **VM port 8443** từ IP `10.40.1.10`. Rule trên **không khớp destination port hoặc source của flow upstream**; không có căn cứ coi nó là bằng chứng allow. Phải xác minh effective policy của ENI/backend cho **TCP/8443 từ source thực**, đồng thời kiểm tra host firewall, namespace và listener.

## 10. Thu bằng chứng từ nhiều điểm trước khi quy lỗi firewall

### 10.1. Phép thử tối thiểu và capture

Với URL đọc an toàn được phép, trên client:

```bash
date --iso-8601=seconds
curl -sS --connect-timeout 3 --max-time 12 \
  -o /dev/null \
  -w 'remote=%{remote_ip} local=%{local_ip} code=%{http_code} connect_s=%{time_connect} tls_s=%{time_appconnect} total_s=%{time_total}\n' \
  https://api.example.test/health
echo "curl_exit=$?"
```

`http_code=000` khi không có response không phải HTTP status. `time_connect`/`time_appconnect` là **mốc tích lũy**, không dùng một con số để kết luận riêng thời gian TLS. Với proxy hoặc VPN, `remote_ip` có thể là peer khác origin. `curl` cũng có thể dùng HTTP/2 hoặc HTTP/3 tùy cấu hình; ghi transport thực trước khi lọc TCP/443.

Nếu nghi TCP SYN không qua được interface egress:

```bash
sudo tcpdump -i enp2s0 -nn -tttt -c 40 \
  'host 198.51.100.40 and tcp port 443'
```

Nếu đang kiểm tra flow proxy → backend trên **ingress host**:

```bash
sudo tcpdump -i eth0 -nn -tttt -c 40 \
  'host 10.40.2.15 and tcp port 8443'
```

Đây là lệnh minh họa; thay interface, host, filter, namespace và quyền phù hợp. Capture tại client không tự chứng minh gói tới cloud/LB. Capture tại ingress có thể không quan sát được traffic qua interface khác, veth, overlay hoặc tunnel; cần xác định datapath trước khi diễn giải “không thấy gói”.

**An toàn:** PCAP có thể chứa IP nội bộ, tên DNS, payload chưa mã hóa, cookie hoặc token. Thu số gói nhỏ đúng mục tiêu, lưu vào kho được phân quyền, hạn chế thời gian và chia sẻ bản đã lọc. Tránh bật logging hoặc packet trace tốc độ cao làm tăng CPU/chi phí production khi chưa được phép.

### 10.2. Bảng đối chiếu theo vị trí

| Quan sát | Diễn giải có căn cứ | Phép kiểm chứng tiếp theo |
| --- | --- | --- |
| Client không phát SYN trong capture tại interface dự kiến | Có thể app không gọi TCP, dùng IP/IPv6/proxy khác, route/namespace khác hoặc filter sai. | Xem socket, DNS/IP được chọn, route, proxy và app logs. |
| Client phát SYN, firewall ingress không thấy | Gói có thể mất trước firewall hoặc không đi interface đó. | Kiểm tra gateway route/NAT và capture trung gian. |
| Firewall ingress thấy SYN, egress không thấy, có drop log đúng tuple | Hỗ trợ mạnh việc chặn tại firewall. | Kiểm tra effective rule, NAT stage và state/counter cùng timestamp. |
| Firewall egress thấy SYN, server ingress không thấy | Có điểm mất gói giữa hai điểm. | Cloud subnet/NIC ACL/SG/NSG/VPC firewall và đường định tuyến. |
| Server ingress thấy SYN, có RST về | Có thể không có listener hoặc chủ động reject. | Listener, host firewall, source RST và log server. |
| Server ingress thấy SYN, SYN-ACK ra; client vẫn timeout | Nghi return path/NAT/stateful/stateless ACL chiều về. | Capture gateway return, NAT mapping và rule egress/ingress liên quan. |
| TCP/TLS tới gateway xong, HTTP 403 | Lớp L7/WAF/authz có thể từ chối. | HTTP request ID, gateway/WAF/rule logs; không mặc định L3 firewall. |
| TCP/TLS tới gateway xong, HTTP 502 | Gateway có thể lỗi ở kết nối upstream. | Upstream host/port, policy tại proxy → backend, TLS/log. |
| Cloud log `ACCEPT`, host không thấy packet | Cloud PEP quan sát accept tại scope đó; còn datapath/host hoặc điểm đo sai. | Route, ENI, capture và host filter; không coi ACCEPT là app OK. |
| Rule counter không tăng | Có thể rule không khớp hoặc traffic không đi qua rule; cũng có thể counter không bật. | Xác minh hook/interface/direction/flow và nguồn telemetry. |

### 10.3. Khi ICMP bị chặn nhưng TCP vẫn chạy

Ping/ICMP không thay thế phép thử TCP/443, UDP/53 hoặc QUIC/UDP/443. Một policy có thể cho phép TCP theo dịch vụ nhưng drop ICMP Echo; thiết bị trung gian có thể giới hạn ICMP Time Exceeded. Không kết luận “không có network” chỉ vì ping thất bại. Cũng không dùng ping thành công để khẳng định TCP/8443 được phép.

## 11. Một số tình huống thường gặp

### Tình huống A — Linux host INPUT chặn dù cloud policy đã allow

**Triệu chứng:** Cloud flow log của backend VM ghi traffic TCP/8443 từ ingress là `ACCEPT`, nhưng ingress báo TCP connect timeout. Backend host có nftables policy drop ở input.

**Chuỗi chứng cứ cần thu:**

1. Cloud NIC/ENI, subnet và flow log phải khớp **IP ingress thật → backend:8443** cùng timestamp.
2. Capture tại backend ingress interface có thấy SYN không?
3. `nft -a list ruleset` hiển thị chain input, policy, matching rule và các hook liên quan; nếu có counter/log đúng SYN, tăng độ tin cậy về host drop.
4. Kiểm tra `ss -lntp` để biết backend thực có listener đúng IP:8443 không.
5. Nếu backend không thấy SYN, cần điều tra điểm giữa cloud PEP và capture, không vội kết luận nftables drop.

**Kết luận hợp lệ:** Cloud `ACCEPT` không loại trừ drop ở Linux host. Chỉ sau khi có bằng chứng tại host mới đề xuất luật allow hẹp theo source ingress/port 8443 và quy trình phê duyệt. Không flush nftables hoặc mở mọi cổng để thử.

### Tình huống B — AWS SG allow nhưng NACL chiều về chặn cổng động

**Triệu chứng:** SYN tới VM TCP/8443 có thể được phép bởi SG và NACL ingress, nhưng client không nhận SYN-ACK. NACL egress subnet server thiếu allow return tới cổng nguồn `52144`.

**Phân tích:** NACL stateless nên phải kiểm tra chiều outbound của subnet server với **destination port 52144** ở SYN-ACK, trong khi SG stateful thường cho phản hồi kết nối được tracking. Nếu có NAT, port sau dịch mới là port cần đối chiếu ở điểm NACL tương ứng. Đọc rule priority/implicit deny và flow logs, xem server thực đã gửi SYN-ACK chưa.

**Không sửa vội:** Mở rộng dải ephemeral cần bám cấu hình hệ thống, phạm vi mạng và yêu cầu security. Trước thay đổi, ghi rõ NACL nào, subnet nào, rule nào, source/dest thực và phép đo xác minh chiều về.

### Tình huống C — Azure NSG ở subnet allow, NIC NSG deny

**Triệu chứng:** Người trực nhìn một NSG ở subnet thấy `allow TCP/443`, nhưng VM vẫn không nhận kết nối từ subnet dịch vụ. NIC của VM còn gắn NSG khác với rule deny có hiệu lực.

**Phân tích:** Cần kiểm tra **effective security rules** tại NIC và luồng cụ thể; chỉ xem subnet NSG không đủ. Xem priority của rule, source thực sau NAT, protocol, port và route. Nếu cần, dùng IP flow verify như phép phân tích chính sách được phép, sau đó đối chiếu logs/capture thực.

**Bài học:** Lớp allow này không vô hiệu hóa deny ở PEP khác.

### Tình huống D — Kubernetes policy theo label sai

**Triệu chứng:** Một gateway pod gọi API pod TCP/8443 bị timeout. NetworkPolicy cho `namespaceSelector team=gateway`, nhưng namespace nguồn thực mang nhãn `team=edge`. Pod đích được ingress-isolated và không có policy cho phép khác.

**Phân tích:** Rule không khớp namespace nguồn. Cần xác nhận labels **hiệu lực của namespace/pod** tại thời điểm lỗi, podSelector, policyTypes, các policy khác chọn pod và CNI có thực thi không. Ngoài ra kiểm tra egress policy của gateway, cloud/host policy và service NAT. Không đổi namespace labels theo phỏng đoán vì có thể ảnh hưởng nhiều workload.

### Tình huống E — HTTP 403 ở WAF bị nhầm là firewall L3/L4

**Triệu chứng:** Client nhận HTTP 403 kèm request ID từ gateway/WAF; TCP và TLS đã hoàn tất. Security Group, NACL và host firewall đều không ghi drop tương ứng.

**Phân tích:** Ưu tiên kiểm tra WAF rule/action, HTTP method/path/headers, authentication, token và source identity đã được gateway tin cậy. Một WAF có thể từ chối request vì nội dung/chính sách L7 **dù TCP 443 đang được phép**. Không mở thêm security group để sửa HTTP 403.

### Tình huống F — Router ACL đúng nhưng return đi VRF khác

**Triệu chứng:** Ở chiều đi, router A forward SYN và firewall stateful tạo session. Server gửi SYN-ACK theo tuyến khác qua router/firewall B không có state; client timeout.

**Phân tích:** So route/FIB chiều đi và chiều về, NAT mapping, VRF, ECMP/VPN policy và state table ở mỗi thiết bị. Đừng kết luận ACL inbound của A đã chặn phản hồi nếu phản hồi không qua A. Hướng thay đổi cần dựa trên thiết kế routing và state sharing, không bật allow-any trên B để che đường đi bất đối xứng.

## 12. Quy trình xử lý từng bước

### Bước 1 — Định nghĩa lỗi bằng một flow có thể đo

Viết: “Tại `2026-12-08T10:42:17+07:00`, từ `10.20.8.17` trong VPN A, TCP tới `198.51.100.40:443` [timeout/refused/success]; nếu request tới LB thì upstream tới `10.40.2.15:8443` có trạng thái nào?” Ghi client, port nguồn thực nếu biết, FQDN, IP family và loại lỗi.

### Bước 2 — Vẽ đường đi thực

Tìm entry point và các chặng kết nối: host egress, VPN/router, cloud subnet/NIC, LB/ingress, pod/VM, host ingress và app. Với từng chặng, ghi **source/dest mà nó quan sát** sau NAT/proxy. Nếu không chắc đường, dùng route table, LB target map, service discovery và logs để xác minh; không dùng tên DNS làm bằng chứng đủ.

### Bước 3 — Liệt kê chỉ những PEP nằm trên đường đó

Tạo bảng với các cột `PEP`, `scope`, `interface/subnet/NIC/pod`, `direction`, `protocol/port`, `effective decision`, `evidence`. Đừng đọc cả tập rule của mọi VPC khi flow chỉ đi qua một subnet/ENI; giới hạn scope giúp giảm sai sót và tránh lộ thông tin.

### Bước 4 — So hiệu lực rule, không chỉ rule khai báo

- Host: chain/hook/priority, network profile, source, port, connection state.
- Router/firewall: interface, zone, VRF, NAT stage, rule order và flow state.
- AWS: ENI SG, subnet NACL, firewall appliance và route qua các lớp.
- Azure: NSG subnet/NIC và effective rules, Azure Firewall/NVA, UDR.
- GCP: effective VPC/hierarchical firewall policies và target VM, load balancer.
- Kubernetes: source/dest pod/namespace labels, isolation, union of allowed policies, CNI.
- L7: WAF/API gateway/service mesh policy theo request/identity.

### Bước 5 — Thu dấu vết từ trước và sau PEP nghi vấn

Dùng access logs/flow logs, packet captures giới hạn, counter delta, NAT/conntrack records cùng timestamp. Để xác định chỗ gói dừng, tối thiểu cần thấy gói vào **một điểm** và không thấy đi ra qua các đường khả dĩ sau khi đã xác minh filter/interface, đồng thời ưu tiên có **drop reason** ở PEP. Với flow TCP, so SYN/SYN-ACK/RST; với UDP, gửi request đúng giao thức và kiểm tra reply/ICMP.

### Bước 6 — Kiểm tra đường phản hồi và state

Nếu SYN vào server nhưng SYN-ACK không về client, kiểm tra stateless NACL/ACL chiều về, NAT translation, firewall state/timeout và asymmetric route. Không tăng timeout hay thay default route vì chỉ thấy client retransmit SYN.

### Bước 7 — Loại trừ nguyên nhân ngoài firewall

Đọc listener (`ss`/`Get-NetTCPConnection`), DNS actual IP, route/FIB, TLS certificate/SNI, HTTP/WAF request ID, load balancer health, backend error. Khi có HTTP 502/504, cần chẩn đoán **đúng upstream flow**, không áp policy ở chặng client → LB theo phản xạ.

### Bước 8 — Đề xuất thay đổi hẹp và đo lại

Nếu có evidence rule chặn sai:

1. Xác nhận owner/approval và ảnh hưởng.
2. Lưu rule/route/policy hiện tại và cách rollback.
3. Chỉ thay phạm vi cần thiết: **đúng nguồn, đích, protocol, port, direction, endpoint**.
4. Dự đoán chỉ số cần đổi: drop counter, flow logs, SYN/SYN-ACK, TCP connect, TLS/HTTP.
5. Thử lại **cùng nguồn và flow**; theo dõi thêm workloads khác, log bảo mật và hồi quy.
6. Nếu kết quả không phù hợp, rollback theo quy trình và cập nhật giả thuyết.

Không tắt firewall toàn máy, đặt SG `0.0.0.0/0` không kiểm soát, mở tất cả NACL ephemeral ở mọi subnet hoặc bỏ WAF/mTLS chỉ để xác định “có phải policy không”.

## 13. Mẫu biên bản điều tra điểm áp dụng chính sách

Ví dụ YAML sau chỉ minh họa cấu trúc bằng chứng, **không phải record sự cố thật**:

```yaml
incident_id: NET-FW-20261208-001
topic: "Xác định PEP trên host, router và cloud"
status: "investigating"
impact: "API từ VPN A bị timeout tại chặng ingress -> backend"
time_window:
  start: "2026-12-08T10:42:17+07:00"
  end: "2026-12-08T10:45:00+07:00"
  clock_sync: "chưa xác minh giữa các điểm đo"
client_flow:
  client_host: "client-vpn-07"
  source_ip: "10.20.8.17"
  source_port: 52144
  destination_fqdn: "api.example.test"
  destination_ip: "198.51.100.40"
  destination_port: 443
  protocol: "TCP"
  ip_family: "IPv4"
  observed_result: "Client TCP/TLS đến gateway thành công, HTTP 502"
upstream_flow:
  source_component: "ingress proxy"
  source_ip: "10.40.1.10"
  source_port: 44000
  destination_ip: "10.40.2.15"
  destination_port: 8443
  protocol: "TCP"
  result: "SYN không thấy SYN-ACK tại ingress, cần đối chiếu server"
enforcement_points:
  - name: "VPN gateway"
    scope: "chặng client -> LB"
    policy: "stateful firewall và NAT"
    effective_decision: "chưa xác minh từ log"
  - name: "Cloud LB/ingress"
    scope: "LB listener/forwarding"
    policy: "L4/L7 listener và routing"
    effective_decision: "đã quan sát HTTP 502 tại tầng này"
  - name: "Cloud VM NIC"
    scope: "chặng ingress -> backend"
    policy: "SG/NSG/VPC firewall tùy nền tảng"
    effective_decision: "chưa xác minh"
  - name: "Backend host input"
    scope: "TCP/8443 tại backend"
    policy: "host firewall và listener"
    effective_decision: "chưa xác minh"
  - name: "Container/CNI"
    scope: "nếu backend chạy pod"
    policy: "NetworkPolicy/CNI nếu áp dụng"
    effective_decision: "chưa xác minh"
nat:
  pre_nat_tuple: "chưa xác minh"
  post_nat_tuple: "chưa xác minh"
  return_state: "chưa xác minh"
evidence_collected:
  - "Client nhận HTTP 502 tại thời điểm lỗi"
  - "Ingress log chọn backend 10.40.2.15:8443"
  - "Ingress capture thấy SYN đi ra, chưa thấy phản hồi"
not_proven:
  - "Chưa đủ dữ liệu để nói SG/NACL/host firewall đã drop SYN"
  - "Chưa biết SYN có đến backend hay đường phản hồi bị mất"
  - "Chưa xác minh mọi interface và NAT mapping liên quan"
next_actions:
  - "Thu effective policy tại đúng NIC/subnet và host firewall"
  - "Capture ingress backend trong cùng cửa sổ; tìm drop reason"
  - "Kiểm tra listener, route chiều về và NAT/connection state"
changes_made: "Không"
owner: "đội network/cloud phối hợp ingress và backend"
```

Lưu ý: trong ticket thật, chỉ định **nền tảng cloud thực**; không dùng đồng thời tên SG/NSG/VPC firewall như thể cùng một tài nguyên. Đính kèm lệnh/output, IP/port đã ẩn danh khi cần, timestamps, rule ID, action log và giới hạn quan sát. Không công khai cấu hình mạng nội bộ, token IAM, khóa hoặc PCAP chứa dữ liệu người dùng.

## 14. Bài tập thực hành và đáp án định hướng

### Bài A — Port có listener nhưng client timeout

**Đề bài:** Linux backend có `ss -lntp` cho thấy TCP/8443 LISTEN; client gửi SYN nhiều lần không thấy SYN-ACK. Có thể khẳng định host firewall chặn không?

**Đáp án định hướng:** Không. Listener chỉ xác nhận socket ở điểm đo, còn SYN có thể chưa đến host do route, cloud firewall/NACL/NSG, VPN hoặc NAT. Thu client capture, gateway/ENI flow logs, server ingress capture, nftables/iptables effective rules và đường trả về. Chỉ kết luận host drop khi có bằng chứng đúng flow ở host.

### Bài B — SG inbound allow 8443 nhưng SYN-ACK mất

**Đề bài:** AWS SG gắn ENI backend allow TCP/8443 từ source tương ứng, server thấy SYN và phát SYN-ACK, client không thấy phản hồi. Subnet dùng NACL stateless.

**Đáp án định hướng:** Kiểm tra **NACL egress subnet server** cho destination port ephemeral của client (theo tuple thật, sau NAT nếu có), và các NACL/ACL chiều về khác. SG stateful cho phép tracked return traffic trong trường hợp thông thường, nhưng NACL là stateless và vẫn có thể chặn.

### Bài C — Azure subnet NSG allow, NIC NSG deny

**Đề bài:** Người trực xem NSG gắn subnet thấy allow 443, kết luận VM chắc nhận TCP. NIC gắn NSG khác có deny theo source.

**Đáp án định hướng:** Cần xem **effective security rules** tại NIC, priority và source/port thực. Allow ở một NSG không bù deny ở NSG khác trong đường áp dụng. Dùng IP flow verify/flow log phù hợp rồi đối chiếu traffic tại host; không mở mọi source.

### Bài D — Kubernetes ingress policy có mặt nhưng không hoạt động như mong đợi

**Đề bài:** Một pod `app=api` bị ingress-isolated; NetworkPolicy chỉ cho namespace nhãn `team=gateway`, song gateway chạy ở namespace nhãn `team=edge`. Tại sao TCP timeout?

**Đáp án định hướng:** Có thể vì namespaceSelector không khớp. Kiểm tra nhãn thực, các policy khác cùng chọn pod, egress policy của source và CNI enforcement. Nếu đúng policy chặn, điều chỉnh selector sau phê duyệt; không tắt toàn bộ NetworkPolicy.

### Bài E — Cloud flow log ghi ACCEPT, HTTP 502 vẫn xuất hiện

**Đề bài:** Cloud log cho thấy inbound tới VM được ACCEPT, nhưng ingress trả 502 khi kết nối backend.

**Đáp án định hướng:** ACCEPT tại PEP cloud không chứng minh host firewall, listener, TLS hoặc response backend đã thành công. Xác định upstream IP/port, packet capture server, effective host policy, socket và logs, phân biệt timeout/refused/TLS. Đừng thay SG khi log và flow chưa chỉ ra SG là nơi chặn.

### Bài F — Source IP ở rule không phải source IP thực

**Đề bài:** Host firewall chỉ allow `10.20.8.0/24`, nhưng traffic đi qua SNAT gateway đổi IP thành `203.0.113.5`. Host capture thấy SYN từ `203.0.113.5`.

**Đáp án định hướng:** Host firewall đối chiếu source **mà nó thực thấy**, nên rule cho `10.20.8.0/24` có thể không khớp sau SNAT. Xác minh NAT table/log, rule chain/hook và nguồn phù hợp. Thiết kế allow hẹp theo địa chỉ được phê duyệt; không mở `0.0.0.0/0` để “sửa nhanh”.

### Bài G — HTTP 403 được WAF tạo

**Đề bài:** TLS hoàn tất, WAF trả HTTP 403 có rule ID, ingress backend không nhận request. Người trực định mở TCP/443 ở router.

**Đáp án định hướng:** HTTP 403 ở WAF là quyết định L7, không phải bằng chứng router đang chặn TCP. Xem rule/action, request ID, đường đi và chính sách HTTP/auth; chỉ sửa WAF rule khi có bằng chứng false positive và owner phê duyệt. Mở router TCP không giải quyết quyết định WAF.

### Bài H — Trả về qua firewall khác

**Đề bài:** SYN từ client qua firewall A tới server; SYN-ACK trở về qua firewall B, B không có session state. Client timeout dù ACL chiều đi trên A cho phép.

**Đáp án định hướng:** Kiểm tra route/FIB chiều về, NAT/conntrack, zone/VRF và thiết kế state sharing. Policy stateful trên B có thể drop do flow chưa được tracking. Không kết luận firewall A chặn khi packet không quay qua A; xử lý theo thiết kế routing có rollback.

### Bài I — Rule counter tăng sau phép thử

**Đề bài:** Một rule deny ở router có counter tăng 500 packets trong 1 phút, trùng lúc client báo lỗi. Có đủ chứng minh rule chặn flow của client không?

**Đáp án định hướng:** Chưa đủ, đặc biệt nếu rule rộng. Phải có tuple/source/destination/port, interface/direction và timestamp; có thể dùng flow logs/drop log hoặc counter trên rule hẹp, so delta trước/sau phép thử được phép. Counter tăng từ traffic khác cũng có thể trùng thời gian.

## Checklist xác định đúng điểm áp dụng chính sách

1. Đã xác định **flow thực**: nguồn, đích, IP family, protocol, port, thời gian, route và ứng dụng chưa?
2. Có phân biệt client → LB với LB/proxy → backend thành **hai kết nối riêng** không?
3. Đã vẽ **đường đi và chiều về**, kể cả VPN, route/VRF, NAT, subnet/NIC/ENI, CNI và proxy chưa?
4. Ở mỗi PEP có biết **scope gắn rule**, hướng ingress/egress và source/dest **mà nó thực nhìn thấy** không?
5. Đã xét stateless return port, stateful session, conntrack timeout và asymmetric routing chưa?
6. Linux: đúng nftables/iptables hook, priority, chain, default policy, counter và network namespace chưa?
7. Windows: effective firewall rules, profile, program/service/port/address và listener thực chưa?
8. AWS: ENI SG, subnet NACL, route qua firewall appliance và flow logs có được ghép đúng không?
9. Azure: NIC/subnet NSG effective rules, UDR và Azure Firewall/NVA nếu có đã đối chiếu chưa?
10. GCP: effective VPC/hierarchical firewall policy, target instance/network và logging đã kiểm tra chưa?
11. Kubernetes: pod/namespace selectors, ingress/egress isolation, union of policies và CNI implementation chưa?
12. L7: HTTP 403/429, mTLS hoặc gRPC status có bị nhầm thành L3/L4 deny không?
13. Có **capture/log tại ít nhất hai điểm phù hợp** hoặc drop reason rõ để xác định vị trí mất gói không?
14. Mọi log/counter có timestamp, phạm vi thu, độ trễ/sampling, giới hạn quan sát và phân biệt fact/hypothesis không?
15. Trước thay đổi policy, đã có owner, approval, scope hẹp, baseline, rollback và kế hoạch kiểm chứng từ **nguồn đang lỗi** chưa?

## Ghi nhớ

**Một luồng có thể đi qua nhiều điểm thực thi chính sách, và một rule `allow` ở một tầng không phủ định rule `deny` ở tầng khác.** Hãy lần theo **chính flow đang lỗi**: xác định route và NAT, host egress, router/firewall, cloud subnet/NIC, LB/ingress, CNI/host ingress rồi đến L7. Với mỗi điểm, kiểm tra đúng interface, direction, tuple và state, sau đó ghép packet capture, effective policy, drop log và thời điểm. Khi không thấy phản hồi, luôn kiểm tra **đường trở về**; khi đã nhận HTTP/gRPC response, xác định tầng ứng dụng sinh lỗi trước khi chỉnh firewall. Chỉ thay chính sách sau khi có bằng chứng chặn thực, thay đổi hẹp và phép đo xác nhận/rollback.
