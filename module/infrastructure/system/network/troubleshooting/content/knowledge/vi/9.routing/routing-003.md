# Xác định giao diện và địa chỉ nguồn được chọn cho một đích cụ thể

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Dự đoán đường ra của lưu lượng đến **một IP đích cụ thể** từ một máy có nhiều NIC, gateway, VLAN hoặc VPN.
- Phân biệt **giao diện đầu ra**, **next hop**, **địa chỉ IP nguồn được hệ điều hành chọn** và **IP nguồn mà máy đích quan sát được sau NAT hoặc proxy**.
- Dùng `ip route get`, `ip rule`, `ip route` trên Linux; `Find-NetRoute`, `Get-NetRoute`, `Get-NetIPInterface` và `Test-NetConnection` trên Windows để thu bằng chứng.
- Đọc đúng ảnh hưởng của **longest-prefix match**, metric, policy routing, IPv4/IPv6, VRF, network namespace, ECMP và tunnel.
- Kiểm chứng đường đi thực tế qua socket, packet capture và log, rồi phân biệt lỗi định tuyến với DNS, TCP, TLS, HTTP hoặc chính sách bảo mật.

Bài thuộc chương **Định tuyến** của mô-đun **NETWORK_TROUBLESHOOTING**. Mô-đun rèn quy trình chẩn đoán từ xác định triệu chứng và phạm vi ảnh hưởng đến DNS, IP, routing, TCP, TLS và HTTP. Khi một ứng dụng “không kết nối được”, đừng thay default gateway hoặc firewall theo phỏng đoán: trước hết cần xác định **hệ điều hành định gửi gói tới IP nào, qua interface nào, với địa chỉ nguồn nào, tại thời điểm nào**.

## 1. Một câu hỏi định tuyến có bốn đáp án khác nhau

Giả sử laptop có hai card mạng:

```text
                         +-- enp2s0: 10.20.8.17/24
                         |           gateway 10.20.8.1
Laptop / ứng dụng -------+
                         |-- wlan0: 10.30.6.17/24
                                     gateway 10.30.6.1

Đích ứng dụng: https://api.example.com/health
DNS tại thời điểm thử: api.example.com -> 203.0.113.20
Vận chuyển: TCP/443
```

Khi điều tra một lần kết nối, hãy ghi riêng:

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **IP đích (destination)** | `203.0.113.20` | Địa chỉ mà phép tra route đang xét, phải cùng IPv4/IPv6 với kết nối thật. |
| **Giao diện egress (output interface)** | `wlan0` | Interface mà bảng định tuyến dự kiến gửi lưu lượng ra. |
| **Next hop** | `10.30.6.1` | Router kế tiếp ở mạng trực tiếp, nếu đường đi cần gateway. |
| **IP nguồn (selected source)** | `10.30.6.17` | IP nội bộ được kernel đề xuất dùng làm nguồn cho kết nối từ máy này. |
| **IP nguồn quan sát ở phía xa** | Có thể là một IP NAT/proxy khác | Phụ thuộc các thiết bị trung gian và luồng thực tế. |

**Interface, gateway và source IP là ba trường khác nhau.** Gói ra `wlan0` không nhất thiết gửi trực tiếp tới MAC của máy đích: ở mạng khác subnet, frame thường hướng đến MAC của next hop `10.30.6.1`. Sau SNAT, server có thể không thấy `10.30.6.17`.

Đặc biệt, route lookup trả về **quyết định dự kiến ở một trạng thái và ngữ cảnh nhất định**, chưa chứng minh SYN đã ra dây, đi qua firewall hay tới máy đích. Cần đo thực tế ở bước sau.

> Các IP `203.0.113.0/24`, `192.0.2.0/24`, `198.51.100.0/24` và `2001:db8::/32` trong bài chỉ dùng để minh họa. Khi thực hành, thay bằng IP thật trong môi trường được phép kiểm tra.

## 2. Hệ điều hành chọn tuyến như thế nào?

Đối với traffic IP phát sinh tại một host, kết quả phụ thuộc nhiều dữ kiện: đích, nguồn nếu đã bị ràng buộc, bảng định tuyến, rule chính sách, địa chỉ interface, trạng thái link, route metric, VRF/namespace và đôi khi flow hash.

### 2.1. Longest-prefix match trước khi so metric

Giả sử Linux có các tuyến IPv4:

```text
default via 10.20.8.1 dev enp2s0 metric 100
default via 10.30.6.1 dev wlan0 metric 600
203.0.113.0/24 via 10.30.6.1 dev wlan0 metric 50
```

Tra đích `203.0.113.20`:

1. Tuyến `203.0.113.0/24` bao phủ địa chỉ đích, cụ thể hơn `0.0.0.0/0` (default).
2. Trong cùng quá trình tra bảng hợp lệ, **prefix cụ thể hơn được ưu tiên**, dù default route qua Ethernet có metric 100 nhỏ hơn metric 600 của default qua Wi-Fi.
3. Kết quả dự kiến là `wlan0`, next hop `10.30.6.1`, source IP phù hợp `10.30.6.17`.

**Metric không được dùng để thắng một route có prefix dài hơn** trong bảng tra thông thường. Metric thường có vai trò phân xử giữa các đường có cùng mức cụ thể, dưới quy tắc của hệ điều hành và giao thức định tuyến. Tuy nhiên, trên host có **policy routing**, quá trình chọn bảng diễn ra trước hoặc cùng logic tra route; không nên chỉ nhìn một bảng main rồi kết luận mọi lưu lượng đều dùng nó.

Ví dụ đích `198.51.100.20` không khớp route riêng `203.0.113.0/24` nên sẽ dùng default route phù hợp. Đây là lý do hai server “cùng Internet” có thể đi ra hai NIC khác nhau.

### 2.2. Connected route và default route

Với `10.20.8.17/24` trên `enp2s0`, hệ thống thường có connected route tương tự:

```text
10.20.8.0/24 dev enp2s0 proto kernel scope link src 10.20.8.17
```

Nếu đích là `10.20.8.40`, host có thể gửi trực tiếp qua `enp2s0` và dùng ARP để tìm MAC đích, không cần default gateway. Khi đích ngoài subnet và không có route cụ thể, host dùng default route nếu tồn tại, resolve MAC của next hop và chuyển tiếp gói cho gateway.

Nếu bảng không có tuyến hợp lệ hoặc rule cấm, ứng dụng có thể nhận lỗi như `Network is unreachable` hoặc `No route to host` tùy nguyên nhân và nền tảng. Một lỗi TCP timeout không tự động có nghĩa “không có route”; nó cũng có thể là chặn hoặc mất gói ở các hop sau.

### 2.3. Lựa chọn địa chỉ nguồn không đồng nghĩa địa chỉ giao diện đầu tiên

Một interface có thể mang nhiều IPv4 hoặc nhiều IPv6. Khi ứng dụng không cố định source IP, hệ điều hành chọn địa chỉ thích hợp dựa trên route, cấu hình preferred source, scope, family và quy tắc lựa chọn địa chỉ.

Trên Linux, `src` được hiển thị trong `ip route get` là **địa chỉ nguồn dự kiến** cho phép tra cụ thể. Một route cấu hình `src` có thể đặt preferred source, nhưng **không đổi destination** và **không thực hiện NAT**.

Ứng dụng có thể tự `bind()` một IP nguồn hoặc interface; policy routing dựa trên IP nguồn có thể chuyển kết quả sang bảng khác. Với IPv6, các quy tắc chọn source address xét phạm vi, địa chỉ ưu tiên/tạm thời/deprecated và chính sách hệ điều hành; đừng lấy ngẫu nhiên một địa chỉ IPv6 trên NIC làm kết quả dự đoán.

### 2.4. Chính sách routing và các bảng riêng

Linux thường có các quy tắc trong Routing Policy Database (RPDB):

```text
0:      from all lookup local
32766:  from all lookup main
32767:  from all lookup default
```

Môi trường multi-homed/VPN có thể bổ sung rule theo địa chỉ nguồn, `fwmark`, interface đầu vào, UID, VRF hoặc các tiêu chí khác. Rule có **priority số nhỏ hơn được xem trước**, và có thể trỏ sang bảng định tuyến riêng.

Ví dụ giả định:

```text
100:    from 10.66.0.0/16 lookup 100
32766:  from all lookup main
```

Khi ứng dụng bind IP `10.66.1.23`, rule 100 có thể khiến kết quả khác với lookup không chỉ định source. Đọc thêm bảng 100 và trạng thái tunnel để biết nơi gói được gửi. **Không tự hiểu “metric thấp nhất toàn hệ thống” sẽ thắng tất cả policy rules.**

## 3. Quy trình Linux: tra đúng tuyến cho IP đích

### Bước 1 — Đặt câu hỏi thật cụ thể

Ghi: nguồn là host/pod nào, đích là FQDN hay IP, app dùng TCP/UDP cổng nào, muốn kiểm tra IPv4 hay IPv6, thời gian và có VPN/proxy không. Nếu app dùng tên miền, xác định **IP thực sự được sử dụng trong lần lỗi**, vì A/AAAA và CDN/load balancer có thể thay đổi theo lần thử.

Trên Linux:

```bash
date --iso-8601=seconds
ip -br link
ip -br -4 addr
ip -br -6 addr
getent ahosts api.example.com
```

`getent` đọc góc nhìn phân giải tên theo cấu hình hệ điều hành (có thể qua hosts/NSS/cache); ứng dụng với DNS client riêng hoặc proxy có thể cho kết quả khác. Đừng suy rằng mọi request đều tới IP đầu tiên in ra. Khi điều tra TLS/HTTP, ghi cả FQDN, IP socket thực, Host/SNI khi có và giao thức TCP/QUIC.

### Bước 2 — Xem route mà kernel dự kiến dùng

Với một IPv4 cụ thể:

```bash
ip -4 route get 203.0.113.20
```

Ví dụ đầu ra minh họa:

```text
203.0.113.20 via 10.30.6.1 dev wlan0 src 10.30.6.17 uid 1000
    cache
```

Diễn giải:

- `203.0.113.20`: IP đích đang tra.
- `via 10.30.6.1`: next hop dự kiến (nếu route đi qua gateway); route on-link có thể không có `via`.
- `dev wlan0`: interface egress.
- `src 10.30.6.17`: preferred source IP dự kiến trong phép lookup.
- `uid 1000`: thông tin UID trong ngữ cảnh gọi nếu được hệ thống/công cụ cung cấp; policy theo UID có thể ảnh hưởng lựa chọn tuyến.
- `cache`: một dạng hiển thị của `ip route get` trên một số hệ thống, **không có nghĩa chắc đang có route cache IPv4 toàn cục theo cơ chế cũ**.

Trước khi đưa vào ticket, giữ nguyên output thực và thời điểm đo; các trường phụ thuộc kernel/iproute2 nên có thể khác ví dụ.

**Mẫu lệnh khi biết source IP thật của ứng dụng:**

```bash
ip -4 route get 203.0.113.20 from 10.20.8.17
```

Tra có `from` giúp kiểm tra ảnh hưởng policy theo source. Nó **không chứng minh** socket ứng dụng đã thực sự bind IP đó. Nếu địa chỉ nguồn chỉ định không phù hợp hoặc không tồn tại trong namespace, lookup có thể không áp dụng cho phiên thực; so kết quả với socket/capture.

**Đối với IPv6:**

```bash
ip -6 route get 2001:db8:100::20
ip -6 route show
```

Khi IPv6 có nhiều địa chỉ trên một interface, quan sát `src` trong lookup và `ip -6 addr show`. Các đường IPv4/IPv6 có thể dùng NIC khác nhau. Nếu DNS trả cả A lẫn AAAA, cần xác định ứng dụng đã chọn family nào trong lần lỗi; một lệnh tra IPv4 không thể giải thích timeout của IPv6.

### Bước 3 — Kiểm tra các tuyến và rule dẫn đến quyết định

```bash
ip -4 route show table main
ip -6 route show table main
ip rule show
ip route show table all
```

Nếu lookup bất ngờ đi qua VPN, có thể có route riêng/policy trong bảng khác. Đọc bảng tương ứng bằng `ip route show table <ID>` (thay `<ID>` bằng số bảng thực), kiểm tra source prefix, rule priority, route type, metric, tunnel và interface.

Hãy phân biệt:

| Phát hiện | Điều có thể giải thích |
| --- | --- |
| Đích khớp `/32` hoặc `/24` route cụ thể | Route cụ thể hơn default được chọn. |
| Đích không khớp route riêng, có hai default route | Giao diện/metric và policy quyết định default được chọn. |
| `ip rule` có lookup bảng riêng từ một source | Kết quả của ứng dụng bind source có thể khác lookup mặc định. |
| Interface tunnel có route tới subnet đích | Lưu lượng có thể đi vào VPN, sau đó được đóng gói trên đường vật lý khác. |
| Đích thuộc mạng on-link | Không có `via` ở route; kiểm tra neighbor ARP/ND của đích. |
| Route `blackhole`, `unreachable`, `prohibit` hoặc rule từ chối | Không coi là một tuyến forwarding thành công; phải xem loại route và lỗi hệ điều hành. |

Với VRF hoặc network namespace, cần chạy lookup **trong đúng ngữ cảnh mạng của ứng dụng**:

```bash
# Ví dụ chỉ khi hệ thống thực sự có namespace hoặc VRF tương ứng
ip netns exec ns-app ip -4 route get 203.0.113.20
ip -4 route get 203.0.113.20 vrf blue
```

Cú pháp VRF và quyền thực thi phụ thuộc phiên bản công cụ/cấu hình; hai lệnh là ví dụ, không phải chỉ dẫn tạo namespace/VRF. Trên Kubernetes, chạy `ip route get` trên node thường **không tương đương** với lookup trong network namespace của pod: routing policy, CNI, source IP và NAT/overlay có thể khác.

### Bước 4 — So với lưu lượng thực tế

Một route lookup chưa xác nhận có gói đã được gửi. Khi được phép thử từ đúng máy/client:

```bash
date --iso-8601=seconds
curl -sS -o /dev/null --connect-timeout 5 --max-time 15 \
  -w 'remote=%{remote_ip} local=%{local_ip} local_port=%{local_port} http=%{http_code} connect_s=%{time_connect} tls_s=%{time_appconnect} total_s=%{time_total}\n' \
  https://api.example.com/health
```

Lưu **exit code**, thông báo lỗi và timestamp cùng output. `local_ip` là IP local socket mà `curl` dùng khi kết nối; `remote_ip` là peer của kết nối mà `curl` nhìn thấy, có thể là **proxy** nếu dùng HTTP(S) proxy. Nếu kết nối không thành công, một số trường không được điền hoặc không có nghĩa; đừng mặc định mọi lần đã tới server.

**Đối chiếu socket ở Linux:**

```bash
ss -ntp state established
```

Lệnh chỉ chụp các TCP socket còn **established** ở thời điểm chạy; kết nối timeout, đã đóng hoặc quá ngắn có thể không thấy. Với UDP/QUIC, dùng công cụ phù hợp thay vì coi TCP socket là toàn bộ. Không lấy source port của một phiên để áp cho phiên khác vì cổng nguồn thường cấp động.

**Packet capture có filter nhỏ:**

```bash
sudo tcpdump -i wlan0 -nn -tttt -c 30 'host 203.0.113.20 and tcp port 443'
```

Ghi interface, filter, thời gian và múi giờ của máy capture. Nếu route get dự kiến `wlan0` nhưng **không thấy gói** tại interface đó, kiểm tra ứng dụng có thực sự gọi IP đó không, proxy/VPN, family, rule theo socket, network namespace hoặc khả năng capture không đúng điểm. Nếu thấy SYN đi ra mà không có SYN-ACK, không tự khẳng định firewall chặn: còn route chiều về, NAT, ACL và server/listener ở các hop khác.

Không xuất PCAP chứa token, dữ liệu cá nhân hoặc payload không cần thiết sang ticket; lưu bằng chứng theo quyền truy cập.

## 4. Quy trình Windows: route và địa chỉ nguồn được chọn

Windows có bảng định tuyến và nguồn IP trên từng interface. Khi nhiều adapter cùng bật, **route prefix, interface metric, route metric và chính sách mạng** ảnh hưởng quyết định; các thuộc tính như weak/strong host behavior, binding và VPN còn có thể tạo khác biệt. Các lệnh sau là read-only.

### Bước 1 — Xem interface, địa chỉ và tuyến

Mở PowerShell với quyền đủ để đọc thông tin mạng:

```powershell
Get-Date -Format o
Get-NetAdapter | Format-Table Name, Status, LinkSpeed, InterfaceDescription -AutoSize
Get-NetIPConfiguration
Get-NetIPInterface -AddressFamily IPv4
Get-NetIPAddress -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4
route print -4
```

`Get-NetIPInterface` có các trường như `InterfaceMetric`; `Get-NetRoute` có `DestinationPrefix`, `NextHop`, `InterfaceIndex` và `RouteMetric`. Hãy đọc **prefix khớp IP đích**, interface thực và trạng thái adapter. Không chọn route có metric thấp nhất bất kể prefix.

### Bước 2 — Tra đường dự kiến tới IP đích cụ thể

```powershell
Find-NetRoute -RemoteIPAddress 203.0.113.20
Test-NetConnection -ComputerName 203.0.113.20 -DiagnoseRouting -InformationLevel Detailed
```

`Find-NetRoute` giúp xem route và địa chỉ nguồn phù hợp theo cách Windows chọn cho đích. `Test-NetConnection -DiagnoseRouting` trình bày thêm thông tin chẩn đoán lựa chọn tuyến; thuộc tính hiển thị tùy phiên bản Windows/PowerShell. Một kết quả chọn route không đồng nghĩa TCP/TLS/HTTP đã được kiểm tra thành công.

Đối với IPv6, xem:

```powershell
Get-NetIPAddress -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv6
route print -6
```

Phải phân biệt link-local IPv6, địa chỉ global và temporary. Nếu ứng dụng sử dụng IPv6, kiểm tra route family IPv6; tra IPv4 riêng có thể cho kết quả tốt nhưng không liên quan tới lần lỗi thực tế.

### Bước 3 — Thử TCP và ghi endpoint

```powershell
Get-Date -Format o
Test-NetConnection api.example.com -Port 443 -InformationLevel Detailed
```

Dòng `TcpTestSucceeded : True` chỉ nói rằng phép thử **TCP connect** thành công trong bối cảnh đó; chưa xác nhận chứng chỉ TLS, HTTP hoặc đường UDP/443 của HTTP/3. Cần lưu `RemoteAddress`, `SourceAddress`, interface khi đầu ra có hỗ trợ, và so với đường dự kiến.

Nếu dùng proxy, `Test-NetConnection` có thể không đi cùng tuyến hoặc cùng cơ chế proxy của trình duyệt/ứng dụng. Kết quả hai công cụ chỉ so sánh được khi cùng destination và network context. Muốn kiểm tra ứng dụng, tiếp tục ghi client log, proxy logs và HTTP status.

## 5. Các tình huống làm phép tra route trở nên khó hiểu

### 5.1. Multi-homed host: hai default gateway

Một máy có Ethernet và Wi-Fi cùng bật thường có hai default route. Cần:

1. Xác nhận traffic thực sự đi IPv4 hay IPv6.
2. Kiểm tra **route cụ thể** tới IP đích trước khi nhìn default route.
3. So interface/route metric trong bảng và rule phù hợp, xác minh selected source.
4. Thử từ đúng interface hoặc chỉ đọc socket/capture, tránh tự tắt một NIC trong phiên quản trị từ xa.
5. Ghi cả lần thành công và thất bại trong thời gian gần nhau.

Nếu Wi-Fi có metric nhỏ hơn Ethernet nhưng ứng dụng vẫn đi Ethernet, có thể tồn tại tuyến cụ thể, policy, VPN, nguồn được bind hoặc khác biệt family. Không sửa metric khi chưa giải thích được quyết định hiện có.

### 5.2. VPN split tunnel và full tunnel

Trong **split tunnel**, chỉ một số prefix đi qua tunnel; các prefix khác dùng kết nối mặc định. Trong **full tunnel**, mặc định nhiều luồng tới Internet cũng đi qua VPN, nhưng còn phụ thuộc route/policy và ngoại lệ do VPN client quản lý.

Hai thành phần cần tách:

```text
Ứng dụng -> IP đích của dịch vụ -> route vào interface VPN
Tunnel VPN -> gateway VPN ở xa -> route ra NIC vật lý
```

`ip route get <service-IP>` có thể báo interface tunnel, trong khi gói UDP/TCP đã mã hóa của VPN đi qua Wi-Fi hoặc Ethernet tới VPN gateway. **Đường gói bên trong tunnel** và **đường vận chuyển tunnel** là hai lookup khác nhau. Ghi interface trong tunnel, IP nguồn bên trong VPN, peer tunnel và egress vật lý nếu cần.

Kiểm tra ở đúng namespace và theo các rule mà VPN đã cài; không xóa route VPN để “thử cho nhanh” trên môi trường đang sử dụng.

### 5.3. Policy routing dựa theo source, mark hoặc application

Hai process trên cùng máy có thể đi khác đường dù gọi **cùng IP đích** vì:

- Một process bind source `10.20.8.17`, process khác bind địa chỉ VPN `10.66.1.23`.
- Rule theo `fwmark` hoặc UID chọn bảng khác.
- Ứng dụng chạy trong container/VRF hoặc network namespace khác.
- VPN/endpoint security cài chính sách theo tiến trình.

Trong trường hợp đó, `ip route get 203.0.113.20` chạy từ shell thường **không đủ** đại diện cho ứng dụng. Cần xác minh nguồn của socket, rule và ngữ cảnh process; khi không thể mô phỏng rule bằng lệnh tra đơn giản, dùng capture/log ở điểm thích hợp.

### 5.4. ECMP (nhiều next hop cùng chi phí)

Một route có thể chứa nhiều next hop cân bằng tải. Kernel/router có thể chọn nhánh theo hàm băm flow hoặc quy tắc của nền tảng, có thể xét địa chỉ IP, protocol, cổng, chính sách và trạng thái next hop. Vì thế:

- Hai TCP connection đến cùng IP nhưng khác cổng nguồn có thể đi hai next hop khác nhau.
- Một lần `ip route get` không nhất thiết dự đoán hoàn toàn đường của mọi flow khi có ECMP và chính sách theo flow.
- Capture tại egress, telemetry router và 5-tuple của **chính phiên lỗi** có giá trị hơn việc suy đường từ một lookup chung.

Nếu traceroute thay đổi giữa các probe, cũng cần xét ECMP và các probe có protocol/cổng khác nhau; không tự kết luận tuyến “chập chờn”.

### 5.5. Source NAT, proxy và load balancer

Một ví dụ:

```text
Client                   NAT gateway                    Server
10.30.6.17:52640   ->   198.51.100.8:61042    ->     203.0.113.20:443
  wlan0                 nguồn đã SNAT                     đích thấy IP NAT
```

`ip route get` trên client có thể hiển thị `src 10.30.6.17`; đó là đúng ở **điểm tra trước NAT**. Không nên xem `198.51.100.8` như IP nguồn kernel chọn ở client. Muốn ghép log firewall/server, cần mapping NAT có thời điểm, protocol, IP và port nguồn/đích; cổng nguồn sau NAT cũng có thể đổi.

Với HTTP proxy, socket kết nối **proxy IP:port**, không trực tiếp tới `api.example.com:443`; route lookup cho server IP có thể hoàn toàn không phải route đang dùng. Trước khi tra route, cần xác định ứng dụng dùng proxy không và, nếu có, lấy IP/port của proxy làm đối tượng tra đường egress ở client. Khi đó TLS tới dịch vụ có thể được thực hiện qua HTTP CONNECT hoặc cơ chế khác, tùy cấu hình.

### 5.6. DNS đa địa chỉ, dual stack và Happy Eyeballs

Một FQDN có thể trả nhiều A/AAAA. Hệ điều hành và ứng dụng chọn địa chỉ theo chính sách, DNS cache và thuật toán thử kết nối, ví dụ Happy Eyeballs có thể thử IPv6 và IPv4 theo thứ tự/phối hợp thời gian.

Kết quả cần ghi **IP thực sự của lần lỗi**, không chỉ một IP lấy từ `dig` sau sự cố. Nếu hai lần thử dùng IP khác hoặc khác family, chúng chưa phải một đối chứng tuyến duy nhất. Với hostname làm đích TLS/HTTP, còn phải giữ hostname/SNI khi thử một IP riêng (ví dụ `curl --resolve`) và ghi phép thử đang ghim IP có chủ đích.

## 6. Ví dụ phân tích từng bước: route cụ thể đưa API qua Wi-Fi

### 6.1. Triệu chứng và dữ kiện

Laptop có Ethernet và Wi-Fi cùng bật. Người dùng gọi `https://api.example.com/health` thỉnh thoảng bị TCP timeout. IP đích ở lần lỗi là `203.0.113.20`. Lúc `2026-12-08T14:22:10+07:00`, hệ thống báo:

```text
enp2s0: 10.20.8.17/24
wlan0 : 10.30.6.17/24

default via 10.20.8.1 dev enp2s0 metric 100
default via 10.30.6.1 dev wlan0 metric 600
203.0.113.0/24 via 10.30.6.1 dev wlan0 metric 50
```

Nhiều người sẽ chỉ thấy default Ethernet metric 100 và kết luận request phải đi `enp2s0`. Nhưng `203.0.113.0/24` là route cụ thể hơn.

### 6.2. Phép đo

```bash
date --iso-8601=seconds
ip -4 route get 203.0.113.20
ip rule show
ip -4 route show table main
```

Ví dụ `route get`:

```text
203.0.113.20 via 10.30.6.1 dev wlan0 src 10.30.6.17
    cache
```

Tiếp theo, gọi lại ứng dụng bằng một `curl` bình thường với timeout, lưu mã thoát và `local_ip/remote_ip` như ở mục 3. Nếu có quyền, bắt gói giới hạn `tcp port 443` trên `wlan0` và `enp2s0` trong cùng cửa sổ. Nếu thấy SYN từ `10.30.6.17` ra Wi-Fi, bằng chứng từ kernel và wire phù hợp: route cụ thể đang quyết định nhánh egress.

**Không kết luận:** “DNS hỏng” hoặc “Wi-Fi làm mất gói” chỉ vì interface là Wi-Fi. Cần xem SYN/SYN-ACK, tín hiệu Wi-Fi, gateway, firewall/NAT và log server theo cùng thời gian. Một tuyến mạng có thể đúng về mặt cấu hình nhưng ở đâu đó trên đường đang lỗi.

### 6.3. Phép kiểm chứng ít tác động tiếp theo

Vẫn không chỉnh route, so:

- IP `203.0.113.20` và một đích đối chứng ngoài `203.0.113.0/24`: route get có thay interface không?
- Cùng đích, phép đo TCP từ Wi-Fi và từ một nguồn đối chứng được phép: khác biệt ở bước TCP, TLS hay HTTP?
- Firewall egress ghi IP/port nguồn sau NAT nào? Có SYN đi ra và SYN-ACK quay lại không?
- Có policy rule, proxy hoặc socket bind khiến kết nối thực lệch kết quả lookup không?

Nếu chỉ một đường bị lỗi và cần thay cấu hình, lập thay đổi có kiểm soát với đường rollback và xác nhận owner, tránh đổi route trên máy production theo phỏng đoán.

## 7. Đọc dấu hiệu sai một cách có hệ thống

| Quan sát | Kết luận được phép | Bước đo kế tiếp |
| --- | --- | --- |
| `ip route get` chọn `tun0`, nhưng Wi-Fi vẫn có lưu lượng lớn. | Lưu lượng ứng dụng có thể nằm **bên trong VPN**, gói tunnel chạy qua Wi-Fi. | Kiểm tra tunnel endpoint và route ngoài tunnel; đối chiếu flow. |
| `route get` chọn source A, server log thấy source B. | Có thể qua NAT/proxy hoặc kết nối không cùng ngữ cảnh. | Xác minh 5-tuple và NAT mapping ở đúng thời điểm. |
| Có default route, `curl` báo `Network is unreachable`. | Default không nhất thiết áp dụng cho đúng family/table/namespace/source. | Xem `ip rule`, route IPv4/IPv6, VRF, interface và lỗi kernel. |
| `ping` gateway được, TCP/443 timeout. | Kết nối IP/ICMP tới gateway hoạt động tại thời điểm đo; chưa chứng minh TCP tới đích thông. | Capture SYN/SYN-ACK, route chiều về, ACL/NAT, port listener. |
| Route lookup đúng nhưng packet capture trên NIC không thấy gói. | Đường dự kiến và lưu lượng quan sát chưa khớp. | Kiểm tra IP đích thật, proxy, network namespace, interface, filter và thời điểm. |
| Linux thấy route qua Ethernet, container lại truy cập qua overlay. | Host và container có thể khác namespace/route/NAT. | Tra route từ đúng netns/pod, theo CNI và điểm egress. |
| DNS trả IPv6 và IPv4, chỉ tra route IPv4. | Chưa biết lần lỗi dùng IPv4 hay IPv6. | Lấy IP/socket thực và kiểm tra từng family. |
| Cả TCP và TLS thành công nhưng HTTP 503. | Đã vượt qua bước route và handshake trong lần đo; lỗi cần kiểm tra ở gateway/backend. | Lưu request ID, HTTP status, upstream log và thời điểm. |

### Những lỗi diễn giải phổ biến

**Chỉ nhìn `ip route` mà không tra đích cụ thể.** Một host có nhiều default route và prefix riêng. Luôn đưa IP đích vào lookup.

**Coi giao diện được chọn là vị trí gói mất.** Kernel có thể gửi đúng NIC; gói mất sau đó do NAT, ACL, route hai chiều, server hoặc policy trung gian. Cần capture ở nhiều điểm.

**Coi IP nguồn của máy là IP server luôn nhìn thấy.** SNAT và proxy có thể đổi IP/cổng; ghi điểm quan sát.

**Cố so DNS hostname thay vì địa chỉ phiên thực.** Tên có nhiều A/AAAA và CDN; phải xác định IP đã dùng, family, thời gian và Host/SNI nếu liên quan.

**Thử từ host nhưng kết luận cho pod/container.** Network namespace, VRF và CNI có thể đổi route. Đo ở đúng nguồn.

**Đổi default gateway để “test nhanh” trên máy đang điều khiển từ xa.** Có thể mất phiên quản trị hoặc ảnh hưởng nhiều dịch vụ. Tận dụng lookup, socket và capture read-only trước; chỉ can thiệp theo quy trình có rollback.

## 8. Mẫu biên bản tra route và source IP

Ví dụ dưới đây là **dữ liệu giả định** để trình bày cách ghi bằng chứng, không phải kết quả đo trong môi trường thật:

```yaml
incident_id: NET-20261208-053
topic: "Xác định egress interface và source IP cho một đích"
reported_symptom: "TCP connect timeout ngắt quãng tới API"
impact: "Một laptop có Ethernet và Wi-Fi; phạm vi khác chưa xác minh"
observation_time: "2026-12-08T14:22:10+07:00"
source_context:
  host: "laptop-net-07"
  namespace: "host"
  application: "curl trực tiếp, chưa dùng proxy trong phép thử"
  ip_family: "IPv4"
  adapter_addresses:
    enp2s0: "10.20.8.17/24"
    wlan0: "10.30.6.17/24"
destination:
  fqdn: "api.example.com"
  selected_remote_ip: "203.0.113.20"
  transport: "TCP"
  port: 443
observed_routing:
  command: "ip -4 route get 203.0.113.20"
  output_interface: "wlan0"
  next_hop: "10.30.6.1"
  selected_source_ip: "10.30.6.17"
  matched_route: "203.0.113.0/24 via 10.30.6.1 dev wlan0"
  main_default: "default via 10.20.8.1 dev enp2s0 metric 100"
  policy_rules_checked: "đã xem; không thấy rule liên quan trong lần đo"
observed_flow:
  client_socket_local_ip: "10.30.6.17"
  local_port: "chưa xác minh"
  remote_ip: "203.0.113.20"
  packet_capture: "SYN có xuất hiện trên wlan0 trong lúc thử"
  nat_egress_ip: "chưa xác minh"
  server_observed_source: "chưa xác minh"
hypothesis: "Tuyến cụ thể đưa flow qua Wi-Fi; cần kiểm tra nhánh Wi-Fi và đường về"
proven:
  - "Linux route lookup dự kiến wlan0 và src 10.30.6.17"
  - "Capture phía client thấy SYN ở wlan0"
not_proven:
  - "Vị trí gói bị mất"
  - "Có hay không ACL/NAT ảnh hưởng trên đường"
  - "Phía server có nhận SYN hay không"
changes_made: "Không thay đổi route/firewall/DNS"
next_action: >-
  Đối chiếu 5-tuple và timestamp tại egress gateway, firewall/NAT,
  rồi phía đích; kiểm tra SYN/SYN-ACK trên cả hai chiều.
owner: "đội endpoint phối hợp đội routing/egress"
```

Nếu ứng dụng đi qua proxy, sửa lại trường `destination` cho **socket tới proxy** và ghi riêng đích HTTP logic; không giữ bản ghi trên như thể socket đi trực tiếp. Chỉ chia sẻ log/capture đã lọc thông tin nhạy cảm, không đưa token, cookie hoặc payload người dùng lên ticket.

## 9. Bài tập thực hành và đáp án định hướng

### Bài A — Route cụ thể hơn default

**Đề bài:** Máy Linux có:

```text
default via 10.1.1.1 dev eth0 metric 10
default via 10.2.2.1 dev wlan0 metric 200
198.51.100.0/24 via 10.2.2.1 dev wlan0 metric 100
```

Ứng dụng kết nối tới `198.51.100.40`. Một người nói “eth0 metric 10 thấp hơn nên chắc chắn dùng eth0”.

**Đáp án:** Trong bảng route thông thường, prefix `198.51.100.0/24` cụ thể hơn default `0.0.0.0/0`, nên dự kiến dùng `wlan0` qua `10.2.2.1`. Cần chạy `ip -4 route get 198.51.100.40` từ đúng ngữ cảnh để xác nhận giao diện và source IP, sau đó quan sát socket/capture nếu cần. Policy routing có thể ảnh hưởng nên không chỉ suy từ một phần bảng.

### Bài B — Source IP khác khi ứng dụng bind

**Đề bài:** Shell thường tra `ip -4 route get 203.0.113.20` thấy `src 10.1.1.50`, nhưng một daemon bind `10.66.1.23` và lưu lượng đi VPN.

**Đáp án:** Đọc `ip rule show`, bảng route riêng và `ip -4 route get 203.0.113.20 from 10.66.1.23` trong đúng namespace. So source socket và route thực tế; không mặc định lookup từ shell đại diện daemon. Nếu có policy mark/UID, route get đơn giản có thể vẫn chưa đủ và cần quan sát flow.

### Bài C — Địa chỉ nguồn nhìn thấy từ phía server khác

**Đề bài:** `ip route get` cho `src 10.30.6.17`; server log thấy `198.51.100.8` với cổng nguồn khác.

**Đáp án:** Đây có thể là SNAT tại egress; cũng có thể flow đi qua proxy. Cần thu mapping NAT theo đúng protocol, thời điểm và 5-tuple ở hai điểm; phân biệt IP nguồn client đã chọn với IP do server quan sát. Không sửa source IP của client để ép log server khớp.

### Bài D — Truy vấn route tốt nhưng ứng dụng lỗi HTTP

**Đề bài:** Route get chọn đúng Ethernet, capture cho thấy TCP 3-way handshake và TLS hoàn tất, sau đó server trả `HTTP 503`. Có nên đổi gateway?

**Đáp án:** Chưa có bằng chứng cho lỗi route trong phiên đó. Đối chiếu HTTP request ID, proxy/gateway, health và backend logs. HTTP 503 không tự động là lỗi định tuyến; chỉ điều tra thêm routing nếu xuất hiện bằng chứng upstream connect timeout, route bất thường hoặc lỗi chiều đi/về.

### Bài E — IPv6 và IPv4 khác đường

**Đề bài:** FQDN có A và AAAA. Route IPv4 đi Ethernet ổn; ứng dụng lại timeout lúc thử IPv6 qua VPN.

**Đáp án:** Lấy IP thực từ client log/socket; tra `ip -6 route get <IPv6-thực>` và kiểm tra source IPv6, policy, tunnel, firewall IPv6. Một route IPv4 tốt không loại trừ lỗi IPv6. Có thể đo riêng từng family với cùng dịch vụ, ghi rõ đây là hai phép thử có điều kiện khác nhau.

## 10. Checklist khi xử lý sự cố thật

1. Xác định **đúng host/container, IP đích và protocol/family của phiên bị lỗi**, thay vì chỉ dùng tên miền.
2. Ghi ngày giờ và source network context: NIC, IP, subnet, VPN/proxy, namespace/VRF, đường quản trị từ xa.
3. Dùng `ip route get <IP>` hoặc `Find-NetRoute -RemoteIPAddress <IP>` để lấy **egress/next hop/selected source** dự kiến.
4. Kiểm tra route cụ thể, default, metric, policy rules và bảng phù hợp; không so metric giữa những bảng không cùng điều kiện.
5. Đối chiếu với socket ứng dụng và capture trên đúng interface trong cùng cửa sổ.
6. Nếu qua VPN, NAT hoặc proxy, tách **địa chỉ nguồn trước/sau biến đổi** và vị trí quan sát.
7. Nếu thấy SYN ra nhưng không có phản hồi, kiểm tra chiều đi/về tại các điểm trung gian; không quy trách nhiệm cho một firewall từ một đầu capture.
8. Nếu TCP/TLS/HTTP đã hoàn tất một số bước, tiếp tục khoanh vùng đúng lớp tương ứng.
9. Ghi rõ bằng chứng đã xác minh, giả thuyết, phần chưa biết và phép đo tiếp theo trước khi chuyển nhóm.
10. Chỉ thay routing/NAT/firewall có kiểm soát khi bằng chứng chỉ ra nhu cầu, có owner và cách khôi phục.

## Ghi nhớ

Để biết lưu lượng tới **một IP đích cụ thể** sẽ đi đâu, hãy tra quyết định định tuyến trong **đúng nguồn và đúng ngữ cảnh ứng dụng**. Phân biệt `dev`, `via`, `src` và IP nguồn phía server thấy. Prefix dài nhất, rule chính sách, nguồn đã bind, VRF/namespace, VPN và IPv4/IPv6 đều có thể thay kết quả. Route lookup là điểm khởi đầu có thể kiểm chứng; socket, packet capture và log trên đường đi mới cho biết điều gì thực sự xảy ra. Đó là cách khoanh vùng sự cố mạng dựa trên bằng chứng thay vì sửa cấu hình theo phỏng đoán.
