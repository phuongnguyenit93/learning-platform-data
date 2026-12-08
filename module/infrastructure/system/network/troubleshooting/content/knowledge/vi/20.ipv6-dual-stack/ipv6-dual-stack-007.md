# Nhận diện dịch vụ chỉ lắng nghe trên một họ địa chỉ

Một API nội bộ có tên `api.lab.test` được công bố với cả bản ghi A và AAAA. Máy người dùng A truy cập được, máy người dùng B kết nối chậm rồi báo timeout; kỹ sư mạng chạy `ping` qua IPv4 thấy tốt và kết luận “mạng không lỗi”. Trên server, một dòng `LISTEN [::]:443` lại khiến người khác khẳng định ứng dụng đang lắng nghe **cả hai họ địa chỉ**. Cả hai kết luận đều có thể sai: **DNS công bố một địa chỉ không tạo ra socket lắng nghe**, và một socket IPv6 bind vào `::` có thể hoặc không thể nhận kết nối IPv4 tùy tùy chọn socket và hệ điều hành.

Bài thuộc chương **IPv6 và dual-stack** trong module **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn cách chẩn đoán từ triệu chứng, phạm vi ảnh hưởng đến DNS, IP, routing, TCP, TLS và HTTP bằng phép thử có đối chứng, quan sát socket, gói tin và log; không thay binding, DNS hay firewall chỉ vì một lệnh báo thất bại.

> **Phạm vi ví dụ:** `api.lab.test`, `app.lab.test`, IPv4 `192.0.2.10`, `198.51.100.20` và IPv6 `2001:db8:100::10` là địa chỉ/tên dành cho tài liệu. `127.0.0.1` và `::1` là loopback thật của từng họ. Tất cả log/kết quả thử trong bài là **giả lập**; khi thực hành phải dùng host/port được cấp quyền. Lệnh cấu hình hoặc mã tạo listener chỉ dành cho lab, không chạy trên dịch vụ sản xuất khi chưa có phê duyệt.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa **IPv4-only**, **IPv6-only** và **dual-stack** ở từng tầng: host, DNS, route, socket, firewall, proxy, TLS và ứng dụng.
2. Nhận diện socket `AF_INET`, `AF_INET6`, các địa chỉ bind `0.0.0.0`, `127.0.0.1`, `::`, `::1` và địa chỉ cụ thể trên interface.
3. Hiểu chính xác vai trò của `IPV6_V6ONLY` và **IPv4-mapped IPv6 address** (`::ffff:192.0.2.10`); biết vì sao `[::]:443 LISTEN` **chưa đủ** để kết luận IPv4 có được nhận hay không.
4. Đối chiếu bản ghi **A/AAAA**, địa chỉ do ứng dụng thực chọn, thứ tự address selection và cơ chế **Happy Eyeballs** mà không nhầm DNS với khả năng lắng nghe.
5. Dùng `ss`, `netstat`, `lsof`, `Get-NetTCPConnection`, `Resolve-DnsName`, `curl -4/-6`, `Test-NetConnection`, tcpdump và log để kiểm từng giả thuyết.
6. Phân biệt **không có listener** với **firewall DROP/REJECT**, thiếu IPv6 route, sai IPv6 scope, TLS SNI/certificate hoặc HTTP virtual host.
7. Thiết kế ma trận nguồn × họ địa chỉ × endpoint, kết luận có giới hạn và kiểm hồi quy sau thay đổi được duyệt.

## 2. Dual-stack không tự đồng nghĩa “dịch vụ mở cả IPv4 và IPv6”

Một máy có thể có IPv4, IPv6, default route và DNS resolver cho cả hai, nhưng **tiến trình** chỉ bind socket vào một họ địa chỉ. Ngược lại, một dịch vụ có thể mở cả hai listener nhưng chỉ một họ địa chỉ được mạng/firewall cho phép đến được. Cần tách **từng lớp**:

| Lớp | Điều kiện hỗ trợ IPv4 | Điều kiện hỗ trợ IPv6 | Nếu chỉ nhìn một lớp thì sai ở đâu? |
|---|---|---|---|
| Interface/host | Có địa chỉ và route IPv4 | Có địa chỉ và route IPv6 phù hợp | Host có IPv6 không có nghĩa app đã bind IPv6 |
| DNS | A record cho FQDN | AAAA record cho FQDN | DNS công bố không kiểm service đang listen |
| Process/socket | Listener AF_INET hoặc dual-mode IPv6 phù hợp | Listener AF_INET6 | `LISTEN` không đảm bảo firewall cho kết nối tới |
| OS routing/firewall | Đường TCP v4 và policy cho v4 | Đường TCP v6, ND và policy cho v6 | TCP timeout có thể xảy ra dù listener đang mở |
| LB/reverse proxy | VIP/listener v4 công khai | VIP/listener v6 công khai | Proxy có thể dual-stack trong khi backend v4-only |
| TLS/HTTP | SNI, cert, Host/path hợp lệ | SNI, cert, Host/path hợp lệ | TCP connect thành công vẫn có thể TLS/HTTP lỗi |
| Client | Có thể chọn A và dùng IPv4 | Có thể chọn AAAA và dùng IPv6 | Một client có thể tự fallback sang họ khác |

### 2.1. Sơ đồ phân tách các chặng

```text
                         api.lab.test
                           /       \
                    A 192.0.2.10   AAAA 2001:db8:100::10
                         |             |
Client A -- chọn IPv4 -->+             |
Client B -- chọn IPv6 -----------------+
                         |             |
                    Routing/firewall cho từng family
                         |             |
              Server TCP/443:  [AF_INET?] [AF_INET6?]
                         \             /
                       TLS termination / HTTP app
```

**Triệu chứng “A được, B không” chưa chứng minh B dùng IPv6.** B có thể dùng proxy, DNS view khác, source VLAN khác, phiên TLS khác hoặc một địa chỉ đích khác. Phải ghi **remote IP thực tế, local/source IP, giao thức, timestamp** của phép thử.

### 2.2. “Dual-stack host”, “dual-stack listener” và “dual-stack service”

- **Dual-stack host:** host có thể sử dụng cả IPv4 và IPv6 ở mức network; không nói tiến trình cụ thể.
- **Dual-stack listener:** endpoint có thể nhận kết nối thuộc cả hai family, bằng **hai socket riêng** hoặc **một IPv6 socket dual-mode** trong điều kiện hệ điều hành hỗ trợ.
- **Dual-stack service end-to-end:** client ở hai họ địa chỉ thực sự đi qua toàn bộ đường đến ứng dụng (DNS, route, policy, listener, TLS, HTTP và dependency) với kết quả mong đợi.

Khi báo cáo, viết “`TCP/443 từ client C1 tới IPv4 192.0.2.10 hoàn tất`” thay vì “server dual-stack OK” nếu chưa kiểm IPv6 cùng điều kiện.

## 3. Bind address: lắng nghe ở interface nào và họ nào?

### 3.1. Địa chỉ wildcard khác địa chỉ cụ thể

| Địa chỉ local hiển thị | Họ | Ý nghĩa bind thường gặp | **Không được kết luận** |
|---|---|---|---|
| `0.0.0.0:443` | IPv4 | Wildcard IPv4, lắng nghe trên các địa chỉ IPv4 local thích hợp | IPv6 cũng mở |
| `127.0.0.1:443` | IPv4 | Chỉ loopback IPv4 trên máy đó | Máy khác sẽ truy cập được |
| `192.0.2.10:443` | IPv4 | Một địa chỉ IPv4 cụ thể trên host/namespace | Mọi interface IPv4 đều được phục vụ |
| `[::]:443` | IPv6 | Wildcard IPv6; **có thể** nhận IPv4-mapped nếu dual-mode được phép | Chắc chắn IPv6-only hoặc chắc chắn dual-stack |
| `[::1]:443` | IPv6 | Chỉ loopback IPv6 | IPv4 `127.0.0.1` hoặc external IPv6 cũng kết nối được |
| `[2001:db8:100::10]:443` | IPv6 | Địa chỉ IPv6 cụ thể | Các địa chỉ IPv6 khác trên host đều được nhận |
| `[fe80::...%iface]:443` | IPv6 link-local | Phạm vi link/interface (zone index khi cần) | Có thể được truy cập qua Internet |

`0.0.0.0` và `::` là **địa chỉ wildcard dùng trong bind**, không phải địa chỉ đích để máy khách ngoài mạng gõ vào. Bất kỳ wildcard nào cũng chịu ảnh hưởng bởi **network namespace/container, bind option, firewall, interface và route**.

### 3.2. Một IP literal và một FQDN không phải phép thử cùng điều kiện

```text
https://api.lab.test:443
https://192.0.2.10:443
https://[2001:db8:100::10]:443
```

Ba URL có thể khác **hostname validation, TLS SNI và HTTP Host**, không chỉ khác family. Với HTTPS, nên giữ nguyên FQDN và cố định IPv4/IPv6 bằng công cụ hỗ trợ `--resolve` để so đúng đường IP trong khi vẫn xác thực chứng thư cho tên dịch vụ.

Nếu ứng dụng dùng HTTP redirect sang hostname khác, connection đầu tiên thành công không chứng minh URL cuối cùng thành công. Theo dõi destination/hostname ở từng chặng, không chỉ status code đầu tiên.

### 3.3. Bind loopback và bind mọi địa chỉ là lỗi khác nhau

Một server khởi động trong môi trường phát triển có thể mặc định bind `127.0.0.1` hoặc `::1`. `curl http://localhost:18080` trên máy đó hoạt động nhưng máy khác timeout/refused. Đây không tự động là lỗi IPv6 dual-stack; có thể chỉ là **scope local**. Xác định listener address trước khi đề xuất chuyển sang wildcard, bởi mở dịch vụ ra mọi interface có thể tạo **thay đổi bề mặt tấn công** và cần ACL/firewall phù hợp.

## 4. AF_INET6, IPV6_V6ONLY và IPv4-mapped: ngoại lệ quan trọng nhất

### 4.1. Hai chiến lược hỗ trợ cả IPv4 và IPv6

**Chiến lược A — hai socket độc lập:**

```text
Socket #1: AF_INET   bind 0.0.0.0:443   -> IPv4 clients
Socket #2: AF_INET6  bind [::]:443      -> IPv6 clients (IPV6_V6ONLY=1)
```

**Chiến lược B — một IPv6 socket dual-mode khi được OS hỗ trợ:**

```text
Socket #1: AF_INET6 bind [::]:443
           IPV6_V6ONLY=0
           -> IPv6 clients, và IPv4 được biểu diễn dạng ::ffff:a.b.c.d
```

Không phải mọi nền tảng, framework, container hoặc socket API có cùng mặc định. Nhiều ứng dụng đặt tùy chọn **theo từng socket**, bất kể giá trị sysctl mặc định của hệ điều hành; vì vậy dòng `tcp6 LISTEN :::443` trong `netstat` không tự nói IPv4 có được accept hay không.

### 4.2. IPv4-mapped IPv6 address là biểu diễn, không phải IPv6 Internet route mới

Ví dụ server nhận TCP kết nối từ IPv4 client `192.0.2.55` trên IPv6 dual-mode socket; một API có thể báo peer address:

```text
::ffff:192.0.2.55
```

Đây là **IPv4-mapped IPv6 address**: một cách biểu diễn địa chỉ IPv4 bên trong cấu trúc IPv6/socket API. Nó không có nghĩa gói IPv4 tự chuyển thành gói IPv6 trên đường mạng. Khi chẩn đoán/đặt ACL, cần biết middleware có chuẩn hóa `::ffff:192.0.2.55` và `192.0.2.55` nhất quán hay không.

### 4.3. Quy tắc kiểm thực tế

1. Xem **socket đang LISTEN** và local bind address.
2. Xem **giá trị `IPV6_V6ONLY` của socket** nếu công cụ/API cung cấp; hệ điều hành có thể chỉ cho xem default, không có bằng chứng cho mỗi socket.
3. Thử **kết nối IPv4 thật** và **kết nối IPv6 thật** từ cùng máy/cùng nguồn có route phù hợp.
4. So **server accept/log** với client TCP handshake và remote-address family.
5. Kiểm firewall/routing khi một phép thử thất bại, không vội sửa socket.

Một service có thể xuất hiện một dòng `tcp6 LISTEN` nhưng **vẫn nhận IPv4** nhờ dual-mode socket. Ngược lại, nó có thể có địa chỉ `[::]:443` nhưng `IPV6_V6ONLY=1`, khi đó **không nhận IPv4 trên chính socket ấy**.

### 4.4. Những giới hạn không được bỏ qua

- `IPV6_V6ONLY=1` trên socket AF_INET6 loại bỏ khả năng nhận IPv4-mapped trên socket đó; app có thể đồng thời có **AF_INET socket** riêng.
- `IPV6_V6ONLY=0` chỉ cho phép dual-mode trong môi trường hỗ trợ, **không** tự mở IPv4 firewall hoặc route.
- Hai socket độc lập và một socket dual-mode có thể **tranh chấp port/bind** tùy địa chỉ, thứ tự bind và tùy chọn OS; nếu startup báo `Address already in use`, cần xác định socket đang chiếm port trước khi chỉnh.
- Một hệ điều hành hỗ trợ dual-mode không đảm bảo mọi framework mặc định tạo đúng loại socket; phải kiểm runtime, app config và actual connections.
- Trên Linux, giá trị mặc định `net.ipv6.bindv6only` là **mặc định cấp hệ thống khi socket không đặt riêng**, không phải phép đo trạng thái mỗi socket.

## 5. DNS A/AAAA và lựa chọn địa chỉ của client

### 5.1. DNS công bố địa chỉ, không công bố trạng thái socket

```text
api.lab.test.   A     192.0.2.10
api.lab.test.   AAAA  2001:db8:100::10
```

Resolver trả về hai địa chỉ nhưng không biết `192.0.2.10:443` có socket AF_INET hay `2001:db8:100::10:443` có socket AF_INET6. A/AAAA và khả năng kết nối phải được kiểm **độc lập**.

| DNS theo client | Suy luận đúng | Suy luận chưa đủ |
|---|---|---|
| Chỉ A | View được hỏi chưa công bố IPv6 | Process không có IPv6 listener |
| Chỉ AAAA | View công bố IPv6 | Mọi mạng IPv6 đều tới được |
| Cả A và AAAA | Client có thể chọn một trong hai | Server chắc chắn nhận cả hai |
| Hai nguồn nhận DNS answer khác | Có thể là split DNS, CDN, resolver/cache/DoH | Cùng FQDN luôn là cùng IP |
| AAAA được tổng hợp bởi DNS64 | Có thể đang dùng NAT64 tới backend IPv4 | Backend chắc chắn bind AF_INET6 |

### 5.2. Address selection và Happy Eyeballs

Client có thể xếp hạng địa chỉ theo chính sách (ví dụ các nguyên tắc RFC 6724) và trình duyệt có thể thử IPv4/IPv6 so le theo cơ chế **Happy Eyeballs**. Do đó một kết nối HTTPS thành công bằng FQDN **không chứng minh IPv6 thông**; client có thể đã fallback sang IPv4. Một kết nối chậm chưa chắc do IPv6 vì DNS, proxy, TLS hoặc backend cũng gây chậm.

**Đối chứng cần làm:** từ cùng máy, thử cưỡng bức `-4` và `-6` đến cùng FQDN, giữ TLS verification và HTTP path. Sau đó thử FQDN không ép family và ghi remote IP thực tế. Một SDK không có fallback có thể lỗi trong khi browser hoàn toàn bình thường.

### 5.3. `localhost` và DNS64/NAT64

`localhost` có thể resolve tới `127.0.0.1` và `::1`; chỉ thử `curl http://localhost:18080` chưa biết family nào được chọn. Trong mạng IPv6-only sử dụng DNS64/NAT64, một AAAA được tổng hợp có thể dẫn tới **IPv4-only backend** thông qua gateway dịch địa chỉ: kết nối IPv6 thành công ở client không chứng minh backend có IPv6 listener. Luôn ghi nơi dịch/proxy và IP backend thật.

## 6. Quy trình chẩn đoán và ma trận đối chứng

1. **Chốt triệu chứng:** nguồn/VLAN/VPN, ứng dụng, FQDN, A/AAAA, IP thực chọn, TCP/UDP port, timestamp, lỗi kết nối/TLS/HTTP.
2. **Chọn phép thử tương đương:** cùng FQDN, cùng SNI, HTTP path, cert policy, thời điểm; ép IPv4 và IPv6 để tách hai family.
3. **Đọc listener trên đúng endpoint:** local bind address, family, PID/process, network namespace, frontend LB/proxy và `IPV6_V6ONLY` nếu biết.
4. **Kiểm reachability:** xem route/firewall IPv6, SYN có tới server không và có RST/SYN-ACK trở lại không. Timeout không tự chứng minh thiếu listener.
5. **Kiểm TLS/HTTP:** TCP có kết nối nhưng cert lỗi hay HTTP 404/503 thì ứng dụng đã tới một endpoint; không gọi đó là “không lắng nghe IPv6”.
6. **Lập kết luận và hậu kiểm:** chỉ sửa DNS/binding/firewall theo đúng chứng cứ và phê duyệt, kiểm cả họ trước và sau.

| Nguồn \ Endpoint | IPv4 `192.0.2.10:443` | IPv6 `[2001:db8:100::10]:443` | FQDN tự chọn |
|---|---|---|---|
| C1 dual-stack VLAN10 | HTTP 200 | TCP RST | HTTP 200 qua IPv4 |
| C2 dual-stack VLAN20 | HTTP 200 | TCP RST | HTTP 200 qua IPv4 |
| C3 IPv6-only không NAT64 | Không áp dụng | TCP RST | Thất bại |

**Bảng mô phỏng:** mẫu IPv4 tốt/IPv6 RST ở nhiều nguồn gợi ý **chưa có listener IPv6 hoặc active reject tại đích**. Nếu là TCP timeout, phải kiểm đường và firewall trước. Nếu C1 dùng proxy, “FQDN OK” có thể là proxy chứ không phải kết nối trực tiếp tới origin.

Một ô cần ghi chi tiết:

```text
Time:      2026-12-08T09:10:00+07:00
Source:    C1, VLAN10, direct (no proxy)
FQDN:      api.lab.test
Resolved:  A 192.0.2.10, AAAA 2001:db8:100::10
Test:      HTTPS GET /health, forced IPv6 TCP/443, SNI api.lab.test
Result:    3/3 connection refused
Capture:   SYN reaches server, server host sends RST (giả lập)
Listener:  AF_INET 0.0.0.0:443, no AF_INET6 :443 in target namespace
Conclusion:  For this process/port, IPv6 listener absent
Limit:     Other LB nodes, UDP/443, HTTP routes not checked
```

## 7. Linux: đọc socket và thử từng family

### 7.1. Đọc socket thực thay vì đoán theo hostname

```bash
# Đọc LISTEN trên host/namespace có service
sudo ss -lntp
sudo ss -lntp -4
sudo ss -lntp -6

# Nếu có lsof
sudo lsof -nP -iTCP -sTCP:LISTEN

# Địa chỉ/route và default IPV6_V6ONLY (không sửa)
ip -br addr
ip -4 route
ip -6 route
sysctl -n net.ipv6.bindv6only
```

`ss` lọc socket theo family và hiện local address/PID; thiếu PID có thể do quyền. Dòng `tcp6 [::]:443 LISTEN` **không chứng minh** IPv4 bị loại hoặc đã mở, vì `IPV6_V6ONLY` có thể bị ứng dụng đặt riêng. Giá trị `net.ipv6.bindv6only` chỉ là **default** cho socket không override.

`ip -6 route` là route của host đang quan sát, không phải đường end-to-end của client. Một process có thể listen đúng AF_INET6 nhưng firewall IPv6/ngõ về tới client lỗi.

### 7.2. Thử local loopback riêng

```bash
# Trên máy lab có HTTP listener 18080
curl -v --connect-timeout 3 http://127.0.0.1:18080/
curl -g -v --connect-timeout 3 'http://[::1]:18080/'
```

Chỉ `localhost` thành công không chứng minh cả `::1` và `127.0.0.1` đều hoạt động. Lưu ý bind `::1`/`127.0.0.1` chỉ cho phép **loopback**, không chứng minh máy ngoài truy cập được.

### 7.3. Giữ tên và SNI khi ép IP, không tắt xác thực TLS

```bash
# Cùng FQDN/path, IP đích khác family
curl -4 -v --connect-timeout 5 --max-time 15 \
  --resolve api.lab.test:443:192.0.2.10 \
  https://api.lab.test/health

curl -6 -v --connect-timeout 5 --max-time 15 \
  --resolve 'api.lab.test:443:[2001:db8:100::10]' \
  https://api.lab.test/health

# Thử FQDN tự chọn family để so hành vi fallback thật
curl -v --connect-timeout 5 --max-time 15 \
  https://api.lab.test/health
```

Nếu có forward proxy, `--resolve` trên client có thể không quyết định origin IP; đọc `curl -v`, cấu hình proxy và capture. Một `curl -6` lỗi vì **không có IPv6 route tại client** khác hoàn toàn việc server không listen. Không dùng `--insecure` để biến lỗi TLS thành “thành công”.

### 7.4. Phân biệt process và network namespace

Host có thể xem `LISTEN` của reverse proxy, trong khi backend ở container/k8s chỉ bind IPv4 trên port khác. Mỗi namespace có bảng socket/routing riêng. Khi kiểm, xác định server thực tế chịu trách nhiệm cho endpoint, port mapping, ingress service và nơi TLS termination; không kết luận backend IPv6-only hay dual-stack chỉ từ socket trên host.

## 8. Windows: Get-NetTCPConnection và curl từng family

### 8.1. Kiểm listener/PID

```powershell
Get-NetTCPConnection -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess, State |
  Sort-Object LocalPort, LocalAddress

# PID có trong output và có quyền xem tiến trình
Get-Process -Id 2101

netstat -ano -p tcp
netstat -ano -p tcpv6
```

`0.0.0.0:443` biểu thị wildcard IPv4; `[::]:443` biểu thị IPv6 wildcard nhưng **không nói hết IPV6_V6ONLY/DualMode** của socket. Trên IIS/HTTP.sys, TCP listener có thể thuộc kernel/system process chứ không trực tiếp thuộc app; phải phân biệt frontend và backend.

### 8.2. DNS, địa chỉ và TCP connectivity

```powershell
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetIPAddress -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6

Resolve-DnsName -Name api.lab.test -Type A
Resolve-DnsName -Name api.lab.test -Type AAAA

# TCP connect: không kiểm TLS/HTTP
Test-NetConnection -ComputerName 192.0.2.10 -Port 443 -InformationLevel Detailed
Test-NetConnection -ComputerName '2001:db8:100::10' -Port 443 -InformationLevel Detailed

# Nếu curl.exe build hiện tại hỗ trợ --resolve
curl.exe -4 -v --resolve "api.lab.test:443:192.0.2.10" https://api.lab.test/health
curl.exe -6 -v --resolve "api.lab.test:443:[2001:db8:100::10]" https://api.lab.test/health
```

`TcpTestSucceeded=True` chỉ chứng minh TCP connect tới IP/port đã thành công; không bảo đảm app TLS/HTTP. `curl.exe` có thể có trust store và proxy config khác browser/.NET/Java. Nếu một họ lỗi khi client không có route, không được ghi “listener absent”; phải ghi loại lỗi đầu tiên.

Windows Socket/.NET có thể đặt **DualMode** cho IPv6 socket, tương ứng việc nhận IPv4-mapped address nếu được hỗ trợ. Không dự đoán bằng tên OS/version mà bỏ qua **actual socket, cấu hình ứng dụng và phép thử trực tiếp**.

## 9. Packet capture: SYN, SYN-ACK, RST và ICMPv6

### 9.1. Dấu hiệu network trước khi kết luận thiếu listener

```text
IPv6 client [2001:db8:200::55]:53124    Server [2001:db8:100::10]:443
SYN  ----------------------------------------------------->
     <---------------------------------------------- SYN-ACK
ACK  ----------------------------------------------------->
TLS ClientHello ------------------------------------------>
```

Nếu SYN tới host có IPv6 address nhưng không có listener trên port đích, host có thể phát **TCP RST** trong môi trường không lọc. Tuy nhiên firewall có thể chủ động `REJECT` bằng RST, hoặc LB/IPS có thể gửi RST thay server. **Không suy root cause chỉ từ RST của client**; ghép timestamp, IP/MAC, capture ở host và socket table.

| Client ghi nhận | Bước đã biết | Phép thử cần bổ sung |
|---|---|---|
| `ECONNREFUSED`, TCP RST | Có bên từ chối tích cực | Ai phát RST, listener, firewall REJECT |
| SYN lặp lại, không reply | TCP timeout | Route, ACL DROP, ND, đường về, capture |
| SYN/SYN-ACK/ACK đầy đủ | TCP có kết nối trên family đã thử | TLS, HTTP, backend |
| ICMPv6 Destination Unreachable | Network error có type/code cụ thể | Source, quoted flow, route/policy |
| TLS alert/cert error | Đã tới TLS endpoint | SNI, cert/SAN, trust, clock |
| HTTP 401/403/404/503 | Đã có HTTP responder | Identity, proxy, virtual host, upstream |

### 9.2. Packet capture trên Linux

```bash
# Capture ở interface thực; ví dụ eth0 và port 443 của lab
sudo tcpdump -ni eth0 -tttt -vv -c 150 \
  '(ip and tcp port 443) or (ip6 and tcp port 443)'

# IPv6 TCP và ICMPv6 (ND, unreachable, Packet Too Big nếu liên quan)
sudo tcpdump -ni eth0 -tttt -vv -c 150 \
  'ip6 and (tcp port 443 or icmp6)'
```

Packet capture trên `eth0` có thể sai nếu service nằm trong container, VRF, veth, VPN hoặc LB. Kiểm source/dest IP, TCP port/flags, thời gian và nơi bắt gói. Bên gửi không nhìn thấy SYN-ACK **chưa xác định** bên nhận có nhận SYN hay không; cần đo ở hai phía.

```text
09:00:01.100 Client: SYN IPv6 -> [2001:db8:100::10]:443
09:00:01.104 Server ingress: same SYN arrives
09:00:01.105 Server egress: RST,ACK
09:00:01.107 Client ingress: receives RST
09:00:01.200 Server ss -4: 0.0.0.0:443 LISTEN
09:00:01.200 Server ss -6: no TCP/443 listener
```

Dữ liệu giả lập này hỗ trợ kết luận **host không nhận TCP IPv6 tại port 443 trong cửa sổ đo**, nhưng cần loại trừ host firewall đang phát RST dù listener có tồn tại. Nếu capture thiếu gói do mirror/offload/interface sai hoặc clock lệch, mức kết luận phải giảm.

### 9.3. Khi IPv6 Neighbor Discovery hỏng

IPv6 Neighbor Solicitation/Advertisement (ICMPv6) giúp resolve neighbor trên link. Chặn ICMPv6 thiết yếu có thể khiến packet không tới server **dù đã có IPv6 listener**. Nếu thấy SYN không tới host, hãy kiểm IPv6 address/route, neighbor state, RA/ND, zone và firewall trước khi thay bind config.

## 10. IPv6 address scope và đường đi đến listener

| Address type | Ví dụ | Ý nghĩa |
|---|---|---|
| Loopback | `::1` | Chỉ trên host; không thể dùng như global endpoint |
| Link-local | `fe80::1%eth0` (minh họa) | Giới hạn trong link, có thể cần zone/index |
| Global unicast | `2001:db8:100::10` (dải tài liệu) | Cần địa chỉ thực, route và security policy |
| Unique local | `fd00:10::10` | IPv6 nội bộ, không tự routable công khai |
| IPv4-mapped | `::ffff:192.0.2.10` | Biểu diễn IPv4 trong API/socket dual-mode |

Một app bind `::1` và phục vụ local IPv6 thành công không có nghĩa client ngoài host kết nối được. Một app bind `[::]:443` trên host có global IPv6 cũng chưa chắc client bên ngoài tới được nếu IPv6 default route, firewall hoặc đường về sai.

### 10.1. Phân biệt từ các điểm đo

1. Trên server: kiểm IPv6 address phù hợp, DAD/tentative state, local socket và địa chỉ bind.
2. Từ client cùng subnet: thử IPv6 của server, ghi source IP và SYN.
3. Từ client khác subnet: thử cùng IP/port/SNI để phân biệt route/ACL và listener.
4. Kiểm IPv6 route chiều về từ server; không lấy route IPv4 làm bằng chứng cho v6.
5. Kiểm ICMPv6 Neighbor Discovery/Packet Too Big theo nhu cầu, không chặn toàn bộ ICMPv6 để “an toàn”.

**RST khác timeout:** không có listener thường có thể tạo RST, trong khi firewall DROP thường tạo timeout; firewall REJECT có thể mô phỏng RST. Các ngoại lệ luôn tồn tại, nên xác nhận **đúng thiết bị đã phát reply**.

## 11. Reverse proxy, load balancer và container: chỉ rõ chặng đang lắng nghe

### 11.1. Frontend dual-stack, backend IPv4-only

```text
Public DNS:
  A    192.0.2.10
  AAAA 2001:db8:100::10
            |
       Load balancer
  Frontend: IPv4 + IPv6
            |
        IPv4 TCP/8080
            |
       Backend 10.20.0.20
       Listener: 0.0.0.0:8080
```

Dịch vụ public có thể **dual-stack**, dù process backend chỉ bind IPv4. Nếu `curl -6` tới VIP nhận HTTP 502/503, đây không phải bằng chứng frontend thiếu IPv6 listener; cần kiểm log proxy→backend. Ngược lại, backend listen hai họ nhưng LB chỉ công bố A và IPv4 listener thì client IPv6 vẫn không kết nối trực tiếp được.

### 11.2. Container/namespace và port publishing

Process trong container có thể bind `0.0.0.0:8080`, host lại publish `[::]:443` qua userland proxy/NAT; hoặc host chỉ publish IPv4 dù container có AF_INET6. Docker, Kubernetes, service mesh và cloud LB có thể có **nhiều bảng socket và NAT/forwarding khác nhau**.

Quy trình chẩn đoán mỗi chặng:

1. Ghi client kết nối **host/VIP IP:port** nào.
2. Xem listener/frontend trên đúng host và namespace.
3. Xem mapping/policy từ frontend tới upstream IP:port.
4. Đo connection và log trên chặng upstream theo family thực.
5. So IPv4/IPv6 end-to-end, cùng TLS SNI và HTTP request/path.

Không sửa bind từ loopback thành wildcard hoặc public port mapping chỉ vì container chạy local được: mở listener mới có thể phơi dịch vụ ra mạng ngoài dự kiến.

### 11.3. TLS/HTTP virtual host khác listener

Một LB có thể nghe cả IPv4 và IPv6, nhưng ánh xạ mỗi frontend tới pool khác. Nếu IPv4 HTTP 200 còn IPv6 HTTP 503 thì kiểm request ID, VIP listener, upstream pool và deployment. Nếu TCP cả hai tốt nhưng IPv6 certificate hostname mismatch thì kiểm cert/SNI/ALPN và TLS terminator; **không ghi “IPv6 port đóng”**.

## 12. Triệu chứng trông giống listener một family nhưng thực tế khác

| Triệu chứng | Giả thuyết có cơ sở | Bước cần kiểm |
|---|---|---|
| Có AAAA, kết nối v6 timeout, host `ss -6` có LISTEN | Routing/firewall/ND/return path v6 | SYN hai phía, policy, route, ND |
| Không có AAAA, host có IPv6 listener | DNS chưa quảng bá IPv6 | DNS view và yêu cầu công bố |
| v6 SYN đến server, RST do host, không có v6 LISTEN | App chưa bind AF_INET6 | Process/PID/bind options, host firewall |
| v6 SYN đến server, firewall log REJECT | Filter từ chối | IPv6 ACL/zone, không đổi app trước |
| IPv4 OK, v6 TCP OK nhưng TLS error | TLS policy/cert/SNI | Verify error, SAN, chain, clock |
| IPv4 OK, v6 TCP+TLS OK nhưng HTTP 404 | Virtual host/route | HTTP Host, path, app logs |
| Cả hai family có socket, FQDN chậm | Client selection/fallback/proxy | Remote IP và timeline |
| IPv6 `::1` OK, global IPv6 không tới được | Bind loopback hoặc route/filter | Bind address và capture |
| Windows Get-NetTCPConnection `::` nhưng v4 lỗi | `IPV6_V6ONLY` hoặc firewall v4 | v4 TCP test và socket config |
| TCP/443 IPv6 OK, UDP/443 không reply | UDP/QUIC service/policy khác | UDP listener và request hợp lệ |
| IPv6-only client qua NAT64 vào backend IPv4 | Translation/proxy, không phải backend v6 | DNS64 AAAA, NAT64 log |
| IPv6 v6 address chỉ có link-local | Không đủ global address/route | IPv6 scope, RA, ULA/global |

Dùng nhãn kết quả **FAIL-DNS**, **FAIL-ROUTE**, **FAIL-TCP**, **FAIL-TLS**, **FAIL-HTTP**, **UNKNOWN** theo bước đầu tiên hỏng. Một HTTP `403` là phản hồi ứng dụng/policy, không phải bằng chứng socket đóng.

## 13. TCP và UDP phải kiểm độc lập

`ss -lntp` kiểm **TCP LISTEN**, còn `ss -lnup` liệt kê UDP sockets đang bind. UDP **không có TCP SYN/SYN-ACK**; datagram gửi đi không nhận phản hồi có thể vì ứng dụng im lặng, firewall drop, protocol payload không hợp lệ hoặc không có UDP socket.

```bash
sudo ss -lnup -4
sudo ss -lnup -6

# Có HTTP/3 hay không phụ thuộc build curl và dịch vụ đích
curl -V

# Khi endpoint lab hỗ trợ HTTP/2/TCP và HTTP/3/QUIC
curl --http2 -4 -v https://api.lab.test/health
curl --http3-only -6 -v https://api.lab.test/health
```

`--http3-only` không tự fallback sang TCP khi build hỗ trợ; nếu endpoint không có HTTP3, phép thử không áp dụng. Không dùng Windows `Test-NetConnection -Port 443` để kết luận QUIC/UDP443 lắng nghe. Dùng client giao thức thật, đọc server logs và xác định IP family/UDP port.

Tương tự, socket UDP AF_INET6 bind `::` có thể liên quan IPv4-mapped trong một số triển khai, nhưng phải kiểm `IPV6_V6ONLY`/dual-mode và traffic thực, không suy từ tên output.

## 14. Lab an toàn: chứng minh `IPV6_V6ONLY` trong một server nhỏ

**Mục tiêu:** phân biệt IPv6-only socket với IPv6 dual-mode, không cần sửa sysctl hoặc firewall production. Chạy trên **máy lab cô lập** có Python 3 và hỗ trợ IPv6. Dùng port cao `18080` chưa có process nào chiếm.

### 14.1. Mã Python minh họa (không chạy trong bài)

```python
import socket

PORT = 18080
V6_ONLY = True  # True: IPv6 only; False: request dual-mode if OS supports it

with socket.socket(socket.AF_INET6, socket.SOCK_STREAM) as srv:
    srv.setsockopt(
        socket.IPPROTO_IPV6,
        socket.IPV6_V6ONLY,
        1 if V6_ONLY else 0,
    )
    srv.bind(("::", PORT))
    srv.listen(5)
    print("Listening on [::]:", PORT, "V6_ONLY=", V6_ONLY)
    while True:
        conn, addr = srv.accept()
        with conn:
            _ = conn.recv(4096)
            conn.sendall(
                b"HTTP/1.1 200 OK\r\n"
                b"Content-Length: 2\r\n"
                b"Connection: close\r\n\r\nOK"
            )
            print("Accepted from", addr)
```

Mã đơn giản **chỉ phục vụ lab**, không có TLS/auth/rate limit và sẽ bind mọi địa chỉ IPv6 local của máy. Chạy khi mạng lab được cô lập, dừng bằng Ctrl+C; không public port ra Internet. Nếu `setsockopt(IPV6_V6ONLY,0)` không được hỗ trợ, đó là giới hạn hệ điều hành/cấu hình, **không phải lỗi mạng**.

### 14.2. Phép thử trong terminal khác của cùng máy

```bash
curl --noproxy '*' -4 -v http://127.0.0.1:18080/
curl --noproxy '*' -6 -g -v 'http://[::1]:18080/'
```

Kỳ vọng trên stack hỗ trợ: khi `V6_ONLY=True`, `::1` vào được, `127.0.0.1` bị từ chối nếu không có IPv4 listener khác. Với `V6_ONLY=False` và bind `::`, hai phép thử **có thể** thành công, và địa chỉ IPv4 có thể hiện trong log dạng `::ffff:127.0.0.1`. Kiểm `ss -4/-6`, nhưng tin **kết quả connect thực** hơn nhãn `tcp6`.

Nếu `curl` dùng proxy, đã có `--noproxy '*'` để giữ loopback trực tiếp. Đây chỉ là phép thử socket local, **không** chứng minh từ mạng khác sẽ tới được vì còn route và firewall.

### 14.3. Tránh thay đổi nhiều biến

Lần 1 và 2 chỉ thay `V6_ONLY`; giữ port, host, client và network namespace như nhau. Nếu dịch vụ không bind được vì `Address already in use`, kiểm socket đang dùng port rồi dừng thử, không kill process không thuộc lab. Nếu Windows/Linux khác kết quả, ghi phiên bản OS, Python, policy và error; **không khẳng định mọi OS dual-mode đều cùng default**.

## 15. Bảo mật: IPv4-mapped, wildcard bind và kiểm soát truy cập

### 15.1. Chặn/cho phép cùng nguồn IPv4 qua hai dạng biểu diễn

Một middleware xem `192.0.2.55` và `::ffff:192.0.2.55` là hai chuỗi khác nhau có thể **đánh giá ACL hoặc rate limit sai** nếu so text đơn thuần. Trong IPv6 dual-mode socket, peer IPv4 có thể được báo dạng mapped; ứng dụng cần canonicalize bằng API địa chỉ IP có hiểu family, và áp policy thống nhất trước khi xác thực/ghi log.

**Không** dùng cắt chuỗi `::ffff:` bừa bãi nếu chưa phân biệt IPv4-mapped với các dạng IPv6 khác và tránh ambiguity. Log nên ghi **network family thực**, peer IP normalized, socket local address, forwarded-header chain nếu có proxy và request ID.

### 15.2. Wildcard bind mở rộng bề mặt truy cập

Đổi `127.0.0.1` thành `0.0.0.0` hoặc `::1` thành `::` có thể mở service cho các interface khác. Thêm AAAA vào DNS công khai có thể phơi đường IPv6 vốn chưa được kiểm firewall/WAF. Các thay đổi này cần yêu cầu, owner, ACL/TLS/auth, kiểm thử và rollback. Không dùng “nghe cả hai family” làm mục tiêu nếu ứng dụng chỉ được phép truy cập trong một vùng mạng.

### 15.3. Firewall theo family phải được kiểm riêng

Một rule IPv4 `allow TCP/443` không mặc nhiên cho phép IPv6 `TCP/443`; ở chiều ngược, IPv6 có thể không được NAT như IPv4 nhưng vẫn phải có firewall policy. Khi tạo dual-stack listener, kiểm các nguồn **được phép và không được phép** qua cả hai family, không chỉ một curl thành công từ máy quản trị.

**IPv6 ICMP thiết yếu** như Neighbor Discovery và Packet Too Big phải được xử lý theo chuẩn và chính sách; không tắt toàn bộ ICMPv6 vì sợ mở thêm attack surface. Phân biệt mức IP routing/liveness với application authorization.


## 16. Case study A — DNS có AAAA nhưng ứng dụng chỉ lắng nghe IPv4

**Bối cảnh giả lập:** `api.lab.test` có A `192.0.2.10` và AAAA `2001:db8:100::10`. Client dual-stack tải web thành công nhờ IPv4 fallback; client IPv6-only không kết nối được.

### 16.1. Ba nguồn bằng chứng

```text
09:10:00Z client curl -4 api.lab.test:
  TCP to 192.0.2.10:443 -> TLS OK -> HTTP 200

09:10:10Z client curl -6 api.lab.test:
  SYN to [2001:db8:100::10]:443
  server receives SYN, sends RST (verified in server capture)

09:10:12Z server listener table (same host and namespace):
  tcp 0.0.0.0:443 LISTEN pid=2101
  no tcp6 :443 listener for service
```

Nếu host firewall không phát REJECT và capture xác nhận RST từ TCP stack không có listener, có thể kết luận **ứng dụng không đang phục vụ TCP/443 qua IPv6 trên endpoint đó**, dù máy chủ có IPv6 address và DNS có AAAA.

### 16.2. Hướng xử lý có kiểm soát

Cần xác minh dịch vụ **có được yêu cầu hỗ trợ IPv6 không**:

- Nếu có: chủ ứng dụng cấu hình/triển khai AF_INET6 listener hoặc dual-mode đúng mục đích; kiểm firewall, TLS, health checks và các nguồn IPv6 được phép.
- Nếu chưa hỗ trợ: chủ DNS cân nhắc **không quảng bá AAAA tới endpoint không hoạt động**, theo quy trình, tính tới TTL/cache và những client đang dùng IPv6.
- Nếu AAAA trỏ **LB khác**: kiểm listener ở LB thay vì chỉ chỉnh backend.

**Hậu kiểm:** `curl -4` và `curl -6` cùng FQDN/path không bỏ TLS verify; client IPv6-only thực, client dual-stack và nguồn bị ảnh hưởng đều hoàn thành nghiệp vụ. Không đổi DNS sang một IP chưa có route rồi coi lỗi listener đã sửa.

## 17. Case study B — `[::]:443 LISTEN` nhưng IPv4 bị từ chối

**Bối cảnh giả lập:** server chỉ có một socket AF_INET6 bind `::`, app đặt `IPV6_V6ONLY=1`. DNS có cả A và AAAA; IPv6 hoạt động, IPv4 nhận connection refused.

| Kiểm tra | Kết quả mô phỏng |
|---|---|
| `ss -6 -lntp` | `[::]:443 LISTEN`, PID API |
| `ss -4 -lntp` | Không có AF_INET :443 |
| Socket option của API | `IPV6_V6ONLY=1` |
| `curl -6` đúng IPv6 IP/SNI | TLS OK, HTTP 200 |
| `curl -4` đúng IPv4 IP/SNI | SYN tới host, RST |
| DNS A và AAAA | Đều tồn tại |

Điều này **không mâu thuẫn**: IPv6 wildcard chỉ nhận IPv6 nếu v6only bật. IPv4-mapped không được accept trên socket ấy; chỉ riêng việc thấy `tcp6 LISTEN :::443` không nói app dual-stack.

Nếu chính sách yêu cầu IPv4/IPv6, nhóm ứng dụng có thể tạo **socket AF_INET riêng** hoặc cân nhắc dual-mode socket nếu platform/framework và bảo mật cho phép. Phải đánh giá tranh chấp port, ACL, IP normalization và tính năng framework. Không tự thay sysctl `net.ipv6.bindv6only` cấp hệ thống để giải quyết một ứng dụng nếu chưa biết socket override và ảnh hưởng dịch vụ khác.

**Đối chứng:** sau thay đổi có phê duyệt, kiểm cả client IPv4-only lẫn IPv6-only, TLS/HTTP end-to-end, log nguồn và các IP/interface không được phép.

## 18. Case study C — Một socket `tcp6` nhưng nhận cả IPv4 lẫn IPv6

**Bối cảnh:** tool `netstat` hiển thị một dòng `tcp6 :::443 LISTEN`, không thấy `tcp 0.0.0.0:443`. Kỹ sư đề xuất thêm IPv4 listener để “sửa thiếu IPv4”. Nhưng kết quả thực cho thấy:

```text
Socket AF_INET6 bind "::" port 443
IPV6_V6ONLY = 0 (per-socket, app config)

curl -4 --resolve api.lab.test:443:192.0.2.10 ...
  -> TCP established, TLS verified, HTTP 200

curl -6 --resolve api.lab.test:443:[2001:db8:100::10] ...
  -> TCP established, TLS verified, HTTP 200

Server peer log:
  IPv4 source 192.0.2.55 reported as ::ffff:192.0.2.55
  IPv6 source 2001:db8:200::55 reported as 2001:db8:200::55
```

Kết luận: socket đang **dual-mode trên nền tảng này**. Dòng `tcp6` phản ánh socket thuộc AF_INET6, **không** có nghĩa chỉ IPv6. Thêm AF_INET bind cùng wildcard port một cách mù quáng có thể gây `Address already in use` hoặc thay đổi security policy.

**Điều cần kiểm thêm:** lớp authorization/rate limiting có xử lý IPv4-mapped nhất quán, access logs có lưu family/peer chính xác, firewall IPv4 và IPv6 cho phép đúng nguồn. Nếu app cố tình không hỗ trợ IPv4, phải đánh giá tại sao v4 đang được nhận và chuẩn hóa chính sách theo nhu cầu bảo mật.

## 19. Case study D — `localhost` hoạt động nhưng mạng ngoài không truy cập được

**Bối cảnh giả lập:** một service quản trị báo đã khởi động thành công, `curl http://localhost:18080` nhận 200, nhưng kết nối từ máy khác thất bại.

### 19.1. Đọc đúng địa chỉ bind

```text
Server:
  TCP 127.0.0.1:18080 LISTEN
  không có 0.0.0.0:18080 / [::]:18080

Local:
  curl http://127.0.0.1:18080 -> HTTP 200
  curl http://[::1]:18080 -> connection refused

Remote:
  client to 192.0.2.10:18080 -> no app access
```

Đây là một **IPv4 loopback-only listener**, không chỉ là vấn đề IPv6. Phải phân biệt không bind IPv6 với việc **không bind external IPv4**. Nếu TCP SYN remote tới host và RST do host, có thể vì chỉ local bind; nếu timeout, kiểm firewall/route trước.

### 19.2. Không biến loopback thành public listener tùy tiện

Service quản trị có thể được thiết kế chỉ cho localhost để bảo vệ bằng SSH tunnel, reverse proxy có auth hoặc agent local. Mở `0.0.0.0`/`::` cho tiện có thể làm lộ chức năng quản trị. Chủ dịch vụ cần xác nhận mô hình truy cập mong đợi và bố trí proxy/firewall/TLS/auth đúng thiết kế thay vì thay bind trước.

Kết luận nên là “process chỉ lắng nghe trên IPv4 loopback địa phương”, không ghi “IPv6 network hỏng” chỉ vì IPv6 remote không hoạt động.

## 20. Case study E — IPv6 listener đã có, nhưng firewall IPv6 làm timeout

**Bối cảnh giả lập:** máy chủ có AF_INET `0.0.0.0:443` và AF_INET6 `[::]:443` với v6only bật. IPv4 HTTP 200; client ở VLAN20 dùng IPv6 timeout.

```text
Server socket:
  0.0.0.0:443 LISTEN
  [::]:443 LISTEN (IPV6_V6ONLY=1)
Client VLAN10:
  curl -6 ... -> HTTP 200
Client VLAN20:
  curl -6 ... -> TCP connect timeout
Edge firewall:
  src=2001:db8:200:20::55 dst=2001:db8:100::10 dport=443
  action=deny ip_family=6 policy=VLAN20-TO-APP
Server capture:
  No VLAN20 SYN in test interval
```

Socket IPv6 đang tồn tại và client VLAN10 đã chứng minh đường IPv6 tới service hoạt động. Vấn đề **không phải service chỉ listen IPv4**; firewall IPv6 đang deny flow từ VLAN20 (khi log/capture khớp thời gian và tuple). Kiểm chính sách mong đợi: deny có thể là **đúng thiết kế** chứ không phải lỗi cấu hình.

Chủ sở hữu xác minh quyền truy cập VLAN20, route/zone và thay policy có phê duyệt nếu cần. Sau thay đổi, test cả các nguồn được phép/không được phép, IPv4 vốn tốt, TLS/HTTP và log audit. Không thay listener thành wildcard khác để vượt ACL.

## 21. Case study F — IPv6 frontend hoạt động, backend vẫn IPv4-only

**Bối cảnh giả lập:** public DNS có A và AAAA. VIP của reverse proxy lắng nghe cả hai family, TLS qua IPv6 tốt nhưng request API trả HTTP 502.

```text
Client IPv6 -> [2001:db8:100::10]:443
  TCP SYN/SYN-ACK/ACK OK
  TLS cert api.lab.test verified
  GET /orders -> HTTP 502 from proxy

Proxy upstream:
  target=10.20.0.20:8080/IPv4
  connect timeout or backend unavailable
Backend:
  0.0.0.0:8080 LISTEN (only IPv4)
```

Không có xung đột: frontend dual-stack có thể chuyển tiếp IPv4. Kết nối từ client đã qua **IPv6 listener**, do đó chẩn đoán “IPv6 API không mở cổng” là sai. Cần kiểm proxy→backend: DNS upstream, route, firewall, app health, timeout và log; nếu proxy chọn upstream khác nhau giữa v4/v6 frontend, so cấu hình hai listener.

Nếu backend **được yêu cầu** hỗ trợ IPv6 native, đây là câu chuyện thiết kế riêng. Đừng ép backend mở IPv6 chỉ để sửa HTTP 502 khi upstream còn đang được thiết kế dùng IPv4.

## 22. Case study G — IPv6-only client tới IPv4-only backend qua NAT64

**Bối cảnh giả lập:** một mạng truy cập chỉ có IPv6, dùng DNS64/NAT64 tới dịch vụ legacy chỉ có A record.

```text
Original service DNS:
  legacy.lab.test A 192.0.2.10
  no native AAAA

DNS64 resolver:
  synthesizes AAAA in configured NAT64 prefix

IPv6-only client:
  opens IPv6 TCP to synthesized AAAA

NAT64 gateway:
  translates to IPv4 TCP -> 192.0.2.10:443

Backend:
  0.0.0.0:443 LISTEN, no AF_INET6 listener
```

Client đã **kết nối bằng IPv6** nhưng backend thực tế có thể **chỉ lắng nghe IPv4**. Một lệnh `curl -6` thành công trong mạng có DNS64/NAT64 không chứng minh server có socket AF_INET6. Cần xác định AAAA có native hay tổng hợp, NAT64 gateway, original/translated tuple và server listener.

Nếu client không dùng DNS64 có thể không thấy AAAA, nhưng đây không phải lỗi port IPv6 của server theo kiến trúc legacy. Tránh thêm AAAA trỏ thẳng vào một IPv6 backend chưa tồn tại hoặc thay NAT64 policy khi chưa rõ yêu cầu.

## 23. Case study H — Happy Eyeballs che lỗi IPv6

**Bối cảnh giả lập:** client trình duyệt vào `https://api.lab.test` bình thường. Nhóm vận hành tuyên bố dual-stack tốt, nhưng máy kiểm IPv6-only không kết nối được.

| Thao tác | Kết quả mô phỏng |
|---|---|
| Browser FQDN bình thường | HTTP 200 |
| Browser network log | Kết nối thành công qua IPv4 A |
| `curl -4`, cùng FQDN/SNI/IP | HTTP 200 |
| `curl -6`, cùng FQDN/SNI/IP | TCP timeout |
| Server IPv6 socket | `[::]:443 LISTEN` |
| Edge firewall IPv6 | DROP SYN từ Internet tới VIP |

Trình duyệt có thể thử IPv6 không thành rồi fallback sang IPv4 nhờ Happy Eyeballs. **Việc web hoạt động không chứng minh IPv6 hoạt động**; đồng thời v6 timeout trong ví dụ là **firewall/đường**, không phải app thiếu listener.

### Xác định ảnh hưởng thật

Nếu có người dùng IPv6-only, NAT64 không khả dụng hoặc app không có fallback, họ có thể hoàn toàn không truy cập được. Đo từ ít nhất một nguồn IPv6-only được phép, các VPN/ISP có vấn đề và thử FQDN tự chọn. Ghi thứ tự thử/racing, destination IP và thời gian; **không suy một độ trễ cố định** cho mọi implementation Happy Eyeballs.

Hướng khắc phục thuộc DNS/publication và firewall IPv6 hoặc listener theo chứng cứ. Nếu IPv6 chưa sẵn sàng, phát hành AAAA có thể gây lỗi cho một nhóm client; xóa AAAA cũng là thay đổi có ảnh hưởng cần được duyệt và kiểm TTL/cache.

## 24. Case study I — Process bind IPv6 cụ thể, AAAA trỏ vào địa chỉ khác

**Bối cảnh:** server có hai IPv6 global addresses trong lab. API bind một địa chỉ `2001:db8:100::11`, nhưng DNS AAAA công bố `2001:db8:100::10`. IPv4 hoạt động trên `192.0.2.10`.

```text
Server addresses:
  2001:db8:100::10
  2001:db8:100::11

Listener:
  [2001:db8:100::11]:443 LISTEN
  192.0.2.10:443 LISTEN
  no wildcard [::]:443

DNS:
  api.lab.test AAAA 2001:db8:100::10
  api.lab.test A    192.0.2.10
```

Nếu SYN đến `::10` mà server trả RST, điều đó không có nghĩa **dịch vụ hoàn toàn IPv4-only**: nó đang listen IPv6 trên **`::11`**, một đích khác. Phân biệt “không có listener IPv6” với “không có listener trên **địa chỉ IPv6 được công bố**”. Đây cũng có thể xảy ra sau đổi prefix, DAD failure hoặc triển khai LB sai.

**Phép phân biệt:** dùng kết nối IPv6 tới cả `::10` và `::11` với cùng SNI/hostname, kiểm bind/route/listener trên host và yêu cầu exposure. Chủ sở hữu chỉ sửa DNS hoặc cấu hình bind sau khi xác nhận địa chỉ nào đúng thiết kế, kiểm firewall/TLS và làm regression ở IPv4.


## 25. Sơ đồ quyết định: dịch vụ thực sự chỉ lắng nghe một họ?

```mermaid
flowchart TD
    A["Người dùng báo một phần nguồn không truy cập dịch vụ"] --> B["Chốt FQDN, A/AAAA, IP thực, port, proxy, thời gian"]
    B --> C["Thử cùng HTTPS/SNI/path qua IPv4 và IPv6 riêng"]
    C --> D{"Lỗi xảy ra ở đâu?"}
    D -->|"DNS không có A/AAAA"| E["Kiểm DNS view, DNS64, công bố tên"]
    D -->|"TCP timeout/no route"| F["Kiểm source route, firewall, ND, packet capture"]
    D -->|"RST/refused"| G["Xác định bên phát RST, server socket/host firewall"]
    D -->|"TCP OK, TLS/HTTP lỗi"| H["Kiểm cert/SNI, proxy pool, HTTP app"]
    G --> I{"Có listener đúng family và IP:port?"}
    I -->|"Không"| J["Xác minh AF_INET/AF_INET6, bind, IPV6_V6ONLY, container"]
    I -->|"Có"| K["Kiểm REJECT, namespace, policy và process accept"]
    J --> L{"Nền tảng có dual-mode IPv6 socket?"}
    L -->|"Chưa biết"| M["Thử IPv4 thật, IPv6 thật và đọc socket option"]
    L -->|"Đã xác nhận"| N["Đối chiếu yêu cầu v4/v6 và cấu hình app"]
    M --> N
    E --> O["Giữ bằng chứng và đưa thay đổi có phê duyệt"]
    F --> O
    H --> O
    K --> O
    N --> O
    O --> P["Hậu kiểm IPv4, IPv6, FQDN fallback, TLS và ứng dụng"]
```

### 25.1. Cách sử dụng

Sơ đồ phải đi từ **network endpoint đang phục vụ** tới đúng process: nếu DNS AAAA trỏ LB mà bạn đang xem socket trên backend IPv4-only, kết luận “public IPv6 không listen” không hợp lệ. Nếu `ss -6` có listener nhưng client timeout, hãy kiểm route/firewall/capture trước khi đổi bind.

Khi một bước ghi `UNKNOWN`, cần nói rõ cần capture ở đâu, ai có quyền đo và khoảng thời gian nào. Không tự động suy “cổng đóng” từ TCP timeout; kết quả `ECONNREFUSED` cũng có thể do active firewall REJECT.

### 25.2. Phân biệt ba lớp quyết định

| Câu hỏi | Phép đo tốt nhất | Phép đo chưa đủ |
|---|---|---|
| Process có socket IPv6 không? | Listener trên đúng host/namespace, PID và bind IP | DNS AAAA tồn tại |
| Socket `[::]` có nhận IPv4 không? | Socket option/per-family connection thực | Dòng `tcp6 LISTEN` |
| Client IPv6 Internet đến được service không? | IPv6 route/ACL/capture, TCP, TLS, HTTP từ source thật | `curl ::1` trên server |
| Public FQDN có dual-stack thực không? | A/AAAA, LB/proxy listeners, client v4/v6 end-to-end | App backend có AF_INET6 |
| Lỗi có phải do không listen không? | SYN tới host, listener absent, RST source, filter excluded | Browser chỉ báo timeout |

## 26. Hai mươi sai lầm cần tránh

1. **Có AAAA là có IPv6 listener.** DNS có thể stale hoặc chỉ trỏ LB/CDN.
2. **Có IPv6 trên NIC là app dual-stack.** Interface và socket là hai tầng riêng.
3. **`tcp6 LISTEN` nghĩa là IPv6-only.** AF_INET6 dual-mode có thể nhận IPv4-mapped.
4. **`[::]:443` chắc chắn nhận IPv4.** `IPV6_V6ONLY=1` có thể chặn IPv4 trên socket.
5. **`net.ipv6.bindv6only=0` chứng minh mọi app dual-mode.** App có thể override per socket.
6. **`0.0.0.0:443` nhận cả IPv6.** Đó là IPv4 wildcard; cần IPv6 socket/dual-mode khác.
7. **`::1` hoạt động nên global IPv6 cũng hoạt động.** Loopback không kiểm route/firewall.
8. **`localhost` hoạt động nghĩa cả 127.0.0.1 và ::1 đều hoạt động.** Resolver/client có thể chọn một.
9. **`curl -6` timeout nghĩa process không listen IPv6.** Còn DNS/route/ND/ACL/return path.
10. **`curl -4` thành công nghĩa IPv6 đã được kiểm.** Không có gói IPv6 trong phép thử.
11. **Browser vào được nghĩa cả A/AAAA tốt.** Happy Eyeballs có thể fallback sang IPv4.
12. **RST chắc chắn là do không có listener.** Firewall, LB hoặc IPS có thể active reject.
13. **SYN không có ở server là app không listen.** Gói có thể chưa tới host do route/ACL/ND.
14. **TCP connect thành công là HTTPS thành công.** TLS certificate, SNI và HTTP app còn phía sau.
15. **Dùng HTTPS IP literal là cùng phép thử với FQDN.** TLS hostname/Host có thể khác.
16. **Backend IPv4-only nghĩa public service IPv4-only.** Proxy có thể IPv6→IPv4.
17. **Client IPv6-only vào backend legacy được nghĩa backend có AF_INET6.** Có thể qua DNS64/NAT64.
18. **Một IPv6 global address bất kỳ đủ để phục vụ AAAA.** Process có thể bind địa chỉ khác.
19. **Bật wildcard v6/v4 luôn là cách sửa.** Có thể phơi management app ngoài phạm vi bảo mật.
20. **Hai chuỗi peer IP mapped/unmapped chắc chắn khác người dùng.** Cần chuẩn hóa địa chỉ trong ACL/log.

**Sai lầm bao quát:** đổi DNS, socket bind hoặc firewall trước khi biết **địa chỉ nào đã được chọn, TCP packet có tới đúng host, socket đang lắng nghe family nào, và lỗi thật xuất hiện ở TCP/TLS/HTTP**. Chẩn đoán cần giữ các phép thử có đối chứng làm đường chuẩn để đo ảnh hưởng của change.

## 27. Câu hỏi luyện tập và đáp án

**Bài 1.** Server có `0.0.0.0:443 LISTEN`, DNS có A/AAAA, `curl -4` OK và `curl -6` bị từ chối. Kết luận tối đa từ listener?

*Đáp án:* Đã có IPv4 listener. Chưa thấy bằng chứng IPv6 listener; cần `ss -6`/socket option, route/capture và ai phát RST trước khi kết luận nguyên nhân.

**Bài 2.** `ss -6` báo `[::]:443 LISTEN`, `ss -4` không có port443, nhưng client IPv4 vẫn TLS/HTTP OK. Có mâu thuẫn không?

*Đáp án:* Không. AF_INET6 socket có thể `IPV6_V6ONLY=0` và nhận IPv4-mapped. Kiểm per-socket mode/actual peer; không bắt buộc tạo thêm AF_INET socket.

**Bài 3.** `IPV6_V6ONLY=1` trên socket AF_INET6 bind `::` có ảnh hưởng gì?

*Đáp án:* Socket đó chỉ nhận IPv6, không chấp nhận IPv4-mapped; ứng dụng vẫn có thể nhận IPv4 qua **socket AF_INET riêng**.

**Bài 4.** Client dual-stack dùng browser truy cập FQDN tốt. Có đủ chứng minh IPv6 TCP/443 tốt không?

*Đáp án:* Không. Happy Eyeballs có thể chọn/fallback IPv4. Thử riêng `curl -6`, ghi IP/5-tuple thực.

**Bài 5.** Service listen `127.0.0.1:18080`, `curl localhost` OK nhưng máy khác không tới. Có phải IPv6 firewall lỗi?

*Đáp án:* Chưa. Listener chỉ loopback IPv4; remote không tới địa chỉ ấy. Kiểm kiến trúc access đã được phép trước khi thay bind.

**Bài 6.** Client v6 SYN tới server, server host trả RST và không có listener IPv6 port443. Root cause khả dĩ?

*Đáp án:* Process không nghe trên IP/port IPv6 ở thời điểm thử nếu loại trừ host firewall active reject; cần so PID/bind và log khởi động.

**Bài 7.** Client IPv6 timeout nhưng host `ss -6` có `[::]:443 LISTEN`. Kiểm điều gì trước?

*Đáp án:* Route/source IPv6, ND, firewall IPv6, capture SYN ở client/server, chiều về; đừng sửa bind nếu listener có thể đang tốt.

**Bài 8.** DNS AAAA trỏ `2001:db8:100::10` nhưng app chỉ bind `2001:db8:100::11`. Kết luận gì?

*Đáp án:* App có IPv6 listener nhưng không ở **địa chỉ DNS công bố**. Cần xác định đúng địa chỉ/vip theo thiết kế và sửa DNS/bind có phê duyệt.

**Bài 9.** IPv6 frontend trả HTTP 502, backend IPv4-only. Có phải thiếu IPv6 listener public?

*Đáp án:* Không, đã có HTTP response qua IPv6 frontend. Cần kiểm chặng proxy→backend và upstream logs.

**Bài 10.** Client IPv6-only qua DNS64/NAT64 tới IPv4 backend thành công. Backend có cần AF_INET6 không?

*Đáp án:* Không bắt buộc; NAT64 dịch giữa IPv6 client và IPv4 backend. Phải phân biệt IPv6 public experience với family của backend socket.

**Bài 11.** `Test-NetConnection -ComputerName '2001:db8:100::10' -Port 443` thành công. Đã chứng minh API IPv6 hoạt động?

*Đáp án:* Chỉ chứng minh TCP connect tới endpoint trong lần thử, chưa có TLS/cert/HTTP hoặc đúng virtual host/ứng dụng.

**Bài 12.** Server nhận IPv4 từ `192.0.2.55` và log API ghi `::ffff:192.0.2.55`. Điều này cho thấy gì?

*Đáp án:* Có thể là IPv4-mapped peer trên IPv6 dual-mode socket, không có nghĩa gói Internet đã trở thành native IPv6. ACL/log cần chuẩn hóa IP đúng loại.

**Bài 13.** `ss -lnup -6` có UDP/443 socket, nhưng `Test-NetConnection -Port 443` thất bại. Có xác định UDP/443 đóng không?

*Đáp án:* Không. `Test-NetConnection -Port` thử TCP; cần giao thức UDP/QUIC client hợp lệ và log UDP endpoint.

**Bài 14.** IPv6 TCP SYN không đến server, trong khi app có `[::]:443 LISTEN`. Tại sao không được đổi `IPV6_V6ONLY` ngay?

*Đáp án:* Socket có thể đúng; SYN mất trước host vì route, Neighbor Discovery hoặc firewall. `IPV6_V6ONLY` còn chủ yếu quyết định IPv4-mapped, không sửa đường IPv6 thiếu reachability.

**Bài 15.** Sau khi bổ sung listener IPv6, `curl -6` HTTP 200 nhưng IPv4 vốn tốt giờ trả connection refused. Đã hoàn tất change chưa?

*Đáp án:* Chưa. Có thể tranh chấp port/bind hoặc thay socket mode; cần kiểm AF_INET/AF_INET6, startup log, firewall và khôi phục cả hai family theo yêu cầu trước khi đóng incident.


## 28. Mẫu biên bản và tiêu chí kiểm chứng sau thay đổi

### 28.1. Biên bản điều tra một họ địa chỉ không hoạt động

| Trường | Ví dụ giả lập |
|---|---|
| Ticket/thời gian | INC-IPv6-007, 2026-12-08T09:10:00+07:00 |
| Tác động | Client IPv6-only không vào API, dual-stack browser fallback IPv4 |
| FQDN và URL | `https://api.lab.test/health` |
| DNS view/resolver | Resolver C1; A `192.0.2.10`, AAAA `2001:db8:100::10` |
| Source IPv4/IPv6 | `192.0.2.55` / `2001:db8:200::55` |
| Proxy/VPN | Không dùng proxy/VPN trong phép thử |
| Endpoint | IPv4 `192.0.2.10:443`, IPv6 `[2001:db8:100::10]:443` |
| Kết quả IPv4 | TCP/TLS/HTTP 200, 5/5 |
| Kết quả IPv6 | TCP refused, 0/5 |
| Client capture | SYN v6; nhận RST/ACK khớp flow |
| Server capture | Nhận SYN v6, host trả RST (xác minh ở NIC) |
| Listener AF_INET | `0.0.0.0:443 LISTEN`, PID 2101 |
| Listener AF_INET6 | Không có port443 trong namespace process (tại giờ đo) |
| Socket options | Không áp dụng: app đang chỉ mở AF_INET |
| Host firewall | Không có rule REJECT/DROP khớp flow trong log/đối chiếu |
| TLS/HTTP ở v6 | Chưa tới; lỗi tại TCP connect |
| Giả thuyết A | Process chưa bind IPv6 |
| Giả thuyết B | IPv6 edge policy REJECT (đã loại trừ theo log/capture) |
| Kết luận | Process hiện chỉ lắng nghe TCP/443 IPv4 trên endpoint được công bố |
| Giới hạn | Chưa kiểm các LB node/địa điểm khác, UDP/443 không thuộc phạm vi |
| Change được đề xuất | Owner triển khai listener IPv6 theo policy hoặc điều chỉnh công bố AAAA |
| Phương án rollback | Khôi phục cấu hình/lộ trình đã duyệt nếu IPv4/TLS bị ảnh hưởng |
| Hậu kiểm | C1 IPv4/IPv6 và IPv6-only đều HTTP 200; security policy không mở rộng sai |

**Bảng là ví dụ, không phải kết quả đo trong môi trường thật.** Đừng ghi “socket không có” nếu chỉ thiếu quyền xem PID/namespace hoặc chỉ kiểm host khác với endpoint. Khi firewall log chưa đủ, ghi giả thuyết còn mở thay vì kết luận đã loại trừ.

### 28.2. Mẫu kết luận có điều kiện

> Trong cửa sổ 09:10–09:15, cùng FQDN `api.lab.test` được thử với IPv4 `192.0.2.10` và IPv6 `2001:db8:100::10`. IPv4 hoàn tất TCP/TLS và trả HTTP 200, còn IPv6 SYN đến đúng host nhưng host phát RST. Tại thời điểm đo, process PID 2101 chỉ có socket AF_INET listen port443, không có AF_INET6 listener tương ứng trong namespace ấy; không tìm thấy firewall REJECT khớp flow. Bằng chứng hỗ trợ kết luận **process không phục vụ TCP/443 ở IPv6 endpoint đang được DNS công bố**. Cần xác nhận yêu cầu IPv6 trước khi bổ sung socket hoặc thay AAAA, rồi thử lại cả hai family và luồng nghiệp vụ.

Nếu **SYN không đến host**, cách viết trung thực hơn: “Kết nối IPv6 tới endpoint timeout; chưa có bằng chứng process thiếu listener. Cần capture tại gateway/server và kiểm route, ND, firewall IPv6.” Nêu được **điều chưa biết** là một phần của điều tra có chất lượng.

### 28.3. Hậu kiểm bốn góc sau change

| Đường truy cập | Mục tiêu |
|---|---|
| IPv4-only client → FQDN | Không làm hỏng luồng v4 vốn tốt |
| IPv6-only client → FQDN | Đi tới đúng native v6 VIP/listener hoặc NAT64 theo thiết kế |
| Dual-stack client → FQDN | Không bị timeout/fallback chậm không mong muốn; ghi IP thực được chọn |
| Mạng/nguồn không được phép → service | Firewall và auth vẫn từ chối đúng thiết kế |

Trên cả các đường được phép: kiểm **TCP, TLS hostname/certificate, HTTP path và nghiệp vụ thật**, không chỉ ping hoặc port connect. Khi có reverse proxy/backend, kiểm upstream riêng và request ID. Khi thay DNS, kiểm TTL/cache, DNS64/split DNS, cả A/AAAA ở các view liên quan và rollback path. Khi thay socket, kiểm startup failures/port conflicts, IPv4-mapped logging và giới hạn quyền truy cập.

### 28.4. Các thay đổi không nên dùng làm thử nghiệm đầu tiên

Không tắt firewall toàn host, không xóa AAAA trên public DNS mà chưa xác định tác động, không bật IPv6 wildcard cho port quản trị, không đổi sysctl `net.ipv6.bindv6only` trên cả server chỉ vì một process lỗi, không tắt TLS verify hoặc thêm proxy không được duyệt. Mỗi biện pháp thay đổi một ranh giới truy cập hoặc hành vi chung của hệ thống. Ưu tiên phép thử đọc/capture để tìm **lớp sai trước**, rồi thay đổi có chủ sở hữu và kế hoạch kiểm lại.

## 29. Checklist chẩn đoán và tổng kết

- [ ] Đã ghi URL/FQDN, client, source IP/v4-v6, VLAN/VPN/proxy, port, thời điểm và triệu chứng ứng dụng.
- [ ] Đã phân giải **A và AAAA** đúng resolver/view, kiểm split DNS/DoH/DNS64 khi liên quan.
- [ ] Đã chốt **IP thực client kết nối**, không chỉ địa chỉ được DNS trả.
- [ ] Đã thử IPv4 và IPv6 riêng với **cùng FQDN/SNI, port, TLS policy, HTTP path**.
- [ ] Đã phân biệt fallback Happy Eyeballs với IPv6 hoạt động thật.
- [ ] Đã kiểm **AF_INET và AF_INET6 socket**, port, local bind address, PID/process và namespace.
- [ ] Với `[::]`, đã xác minh **IPV6_V6ONLY/dual-mode bằng connection thật**, không chỉ `tcp6`/sysctl default.
- [ ] Không nhầm `::1`/`127.0.0.1` với địa chỉ phục vụ client từ xa.
- [ ] Đã phân biệt wildcard `0.0.0.0`, wildcard `::` và bind một IPv4/IPv6 interface cụ thể.
- [ ] Đã kiểm IPv6 address scope, route, ND/ICMPv6 thiết yếu, firewall ingress và route chiều về.
- [ ] Nếu TCP timeout, chưa quy lỗi listener khi chưa biết SYN tới host hay chưa.
- [ ] Nếu TCP RST, đã xác định **ai phát RST** và host firewall có REJECT không.
- [ ] Nếu TCP OK nhưng TLS/HTTP lỗi, đã chuyển sang đúng tầng SNI/cert/virtual host/upstream.
- [ ] Đã phân biệt frontend dual-stack với backend IPv4-only và dịch vụ qua NAT64/DNS64.
- [ ] Đã kiểm riêng TCP/443 và UDP/443 khi ứng dụng thực dùng QUIC/HTTP3.
- [ ] Đã đánh giá IP-mapped normalization, logging, ACL/rate limit và security exposure khi đổi bind.
- [ ] Các phép thử tạo tải và thay đổi cấu hình đều ở phạm vi được phép; không sửa DNS/firewall/sysctl theo suy đoán.
- [ ] Sau thay đổi được duyệt, đã kiểm cả IPv4-only, IPv6-only, dual-stack và nguồn không được phép, cùng nghiệp vụ thật.
- [ ] Biên bản phân biệt quan sát, giả thuyết, root cause đã chứng minh và các phần chưa kiểm được.

### Ghi nhớ

**“Server có IPv6” không đồng nghĩa “ứng dụng lắng nghe IPv6”; “`tcp6 LISTEN`” cũng không tự đồng nghĩa “chỉ IPv6”.** Dịch vụ có thể chỉ mở AF_INET, chỉ mở AF_INET6 với `IPV6_V6ONLY=1`, hoặc dùng IPv6 dual-mode socket để nhận cả IPv4-mapped. Bên ngoài socket còn có DNS A/AAAA, address selection, routing, ND, firewall, proxy và TLS/HTTP.

Muốn chứng minh một dịch vụ **chỉ lắng nghe trên một họ địa chỉ**, hãy ghép **listener thực trên đúng endpoint/namespace** với **phép thử kết nối IPv4 và IPv6**, **packet trace** và **log ứng dụng** trong cùng cửa sổ. Chỉ khi loại trừ route, firewall, proxy, DNS và xác thực TLS mới kết luận lỗi binding; khắc phục đúng chỗ, rồi kiểm cả hai họ địa chỉ để tránh biến một đường đang tốt thành đường lỗi.











