# Chẩn đoán DNS khi kết nối hoặc ngắt VPN

Một nhân viên mở `https://portal.corp.example` khi đang kết nối VPN: trang chạy bình thường. Sau khi ngắt VPN, trang vẫn hiện địa chỉ nội bộ `10.80.12.45` trong một ứng dụng, nhưng trên trình duyệt khác lại báo `DNS_PROBE_FINISHED_NXDOMAIN`. Ngày hôm sau, khi VPN được bật lại, máy tính vẫn trả địa chỉ công khai cũ hoặc liên tục báo DNS timeout dù giao diện VPN đã hiển thị **Connected**. Người vận hành dễ đổi DNS thành `8.8.8.8` hoặc xóa cache ngay; cả hai đều có thể che nguyên nhân, làm rò rỉ tên miền nội bộ và không sửa được tuyến tới resolver của công ty.

Bài thuộc chương **VPN và kết nối lai**, module `NETWORK_TROUBLESHOOTING`. Mục tiêu là chẩn đoán lỗi bằng cách tách **DNS name → resolver/view → DNS answer → IP route → TCP/TLS/HTTP**, đo từ đúng máy và ứng dụng, ghi chứng cứ theo ba trạng thái **trước kết nối / đã kết nối / sau ngắt VPN**. Phần thực hành gồm Windows, Linux, macOS, VM/container và hybrid DNS; các ví dụ về tên/IP là giả định. Không thay DNS, VPN policy, firewall, route hay cache production để “thử” khi chưa được phép.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **VPN tunnel up** với **DNS hoạt động**, **IP đích reachable** và **ứng dụng hoàn thành TLS/HTTP**.
- Giải thích **split-tunnel/full-tunnel**, **split DNS/split-horizon**, **per-domain conditional forwarding**, DNS search suffix và resolver gắn interface.
- Hiểu cơ chế chọn DNS theo namespace/suffix/interface ở Windows (kể cả NRPT), Linux `systemd-resolved`/NetworkManager và macOS scoped/supplemental resolvers mà không giả định tất cả OS chọn “DNS server số 1”.
- So sánh DNS A/AAAA/CNAME, resolver thực, IP route, cache và câu trả lời **trước, trong, sau** VPN; nhận diện DNS leak hay fail-open.
- Phân biệt **DNS server unreachable**, **NXDOMAIN**, **SERVFAIL**, **REFUSED**, timeout, stale cache/negative cache, DNSSEC/time, TCP/UDP53 và DoH/DoT.
- Dùng Windows PowerShell, Linux và macOS để thu cấu hình chỉ đọc, so truy vấn mặc định với truy vấn chỉ định resolver mà vẫn hiểu khác biệt của hai phép thử.
- Tách VPN DNS khỏi **proxy/PAC, trình duyệt DoH, container/WSL2, Kubernetes CoreDNS/NodeLocal** và DNS forwarder hybrid.
- Chứng minh bằng **DNS query/response capture, route lookup, VPN logs và resolver logs** thay vì suy từ một phép `nslookup` hoặc `ping`.
- Viết runbook, ma trận test, đề xuất xử lý tối thiểu có change approval, rollback và negative security tests.

## 2. Lỗi VPN DNS là gì, và không phải gì?

**Lỗi DNS liên quan VPN** là sự sai khác ngoài thiết kế về **tên nào được hỏi qua resolver nào, nhận câu trả lời gì, và có sử dụng được câu trả lời đó hay không**, khi VPN kết nối hoặc ngắt. Các trường hợp điển hình:

| Tín hiệu | Khả năng liên quan DNS/VPN | Chưa được kết luận |
| --- | --- | --- |
| VPN Connected, `portal.corp.example` trả NXDOMAIN | Thiếu private DNS view/conditional forwarding, resolver không đúng | Server web bị down |
| VPN Connected, private A record đúng nhưng TCP timeout | DNS đã có answer; route/ACL/VPN/firewall/app có thể sai | DNS “hỏng” chỉ vì app timeout |
| VPN Connected, hỏi `@corporate-DNS` có answer, app không resolve | Resolver mặc định/NRPT/system cache/app DNS path khác | Corporate DNS server chắc chắn lỗi |
| VPN ngắt, private hostname vẫn trả private IP | DNS cache còn TTL, hosts file hoặc resolver vẫn reachable | VPN tunnel vẫn còn active |
| VPN ngắt, private name NXDOMAIN hoặc không resolve | Có thể là **kỳ vọng bảo mật** nếu nội bộ chỉ qua VPN | Nhất thiết phải sửa để public resolve |
| VPN ngắt, public hostname cũng timeout | Resolver/search/route/proxy còn sót, DNS lock-down, captive portal | Public DNS toàn Internet bị down |
| Chỉ browser lỗi, `getent`/`Resolve-DnsName` hoạt động | Browser DoH/cache/proxy khác OS | Toàn bộ DNS client đang sai |
| DNS được trả đúng, TLS verify fail | Host/SNI/certificate/clock/proxy inspection | DNS cần đổi sang public |

### 2.1. Bốn mốc trong một yêu cầu

~~~text
Ứng dụng cần https://portal.corp.example/
  (1) Ứng dụng có thực dùng OS resolver? DNS proxy / DoH / cache?
  (2) Resolver được chọn là 10.60.0.53 hay 192.168.1.1?
  (3) DNS answer thực là 10.80.12.45, public IP, hay NXDOMAIN?
  (4) Route đến IP nhận được có đi đúng VPN? TCP/TLS/HTTP có PASS?
~~~

**DNS resolve thành công không chứng minh dịch vụ reachable.** Ngược lại, một TCP request thành công qua **HTTP proxy** chưa chứng minh máy ứng dụng đã phân giải origin hostname, vì proxy có thể làm DNS resolution.

## 3. Mô hình VPN client, DNS resolvers và service nội bộ

~~~mermaid
flowchart LR
    A["Client laptop<br/>Wi-Fi/LAN + VPN virtual interface"] -->|"internal FQDN"| SPLIT{"DNS routing / policy<br/>suffix, interface, NRPT"}
    SPLIT -->|"corp.example"| VPN["VPN tunnel<br/>10.200.0.0/.."]
    VPN --> DNSIN["Corporate DNS<br/>10.60.0.53"]
    DNSIN --> PRIVATE["Private DNS view<br/>portal.corp.example=10.80.12.45"]
    SPLIT -->|"public names"| HOME["Home/ISP resolver<br/>192.168.1.1"]
    HOME --> PUBLIC["Public DNS view<br/>www.example.org"]
    A -->|"TCP to 10.80.12.45 nếu DNS đã trả IP"| DEST["VPN route/firewall<br/>internal service"]
    VPN --> DEST
~~~

Đây là sơ đồ **split DNS + split tunnel minh họa**. Với **full tunnel**, DNS public và Internet traffic cũng có thể đi tunnel tùy policy. Với **per-app VPN/Zero Trust Network Access (ZTNA)**, chỉ ứng dụng/hostname cụ thể có thể đi tunnel/proxy; network interface/routes trên host chưa thể hiện toàn bộ hành vi của app.

### 3.1. Ba trạng thái đo bắt buộc

| Trạng thái | Resolver kỳ vọng cho `portal.corp.example` | IP trả về / đường TCP | Ghi chú |
| --- | --- | --- | --- |
| **T0 — Chưa VPN** | Public/local resolver, hoặc policy chặn private query | Có thể NXDOMAIN/no private answer | Có thể là bảo mật đúng, không bắt buộc public fallback |
| **T1 — VPN đã kết nối** | Corporate resolver 10.60.0.53 qua tunnel hoặc trusted forwarding | Private IP 10.80.12.45, route qua VPN | DNS server phải reachable; A/AAAA và TCP đều kiểm |
| **T2 — VPN vừa ngắt** | Resolver/public policy trở về thiết kế ngoài VPN | Private answer có thể còn trong cache đến TTL | Chú ý stale route/DNS settings, kill switch, negative cache |

Một ca khác là **split tunnel chỉ chuyển DNS truy vấn theo suffix qua VPN**, còn default route Internet vẫn qua Wi-Fi. **Không** kết luận VPN sai vì `traceroute 1.1.1.1` không đi tunnel.

## 4. Ba khái niệm dễ bị đánh đồng

### 4.1. Split tunneling

**Split tunneling** định nghĩa **lưu lượng IP nào được đưa qua tunnel**, ví dụ routes đến `10.60.0.0/16` và `10.80.0.0/16` đi VPN, còn `0.0.0.0/0` đi gateway Wi-Fi. Nó không tự xác định domain nào phải query DNS server nào.

### 4.2. Split DNS và split-horizon DNS

- **Split DNS client-side**: OS/VPN agent chọn DNS server theo **domain suffix** (ví dụ `corp.example` đến `10.60.0.53`, tên public đến resolver ISP) hoặc policy tương đương.
- **Split-horizon DNS server-side**: cùng FQDN có **câu trả lời khác nhau** theo resolver/view/nguồn yêu cầu, ví dụ công ty trả `10.80.12.45`, public trả NXDOMAIN.
- **Conditional forwarding**: DNS forwarder nhận query cho suffix nhất định và chuyển đến resolver được chọn; thường dùng ở hybrid on-prem↔cloud.

Ba tính năng có thể kết hợp nhưng **không đồng nghĩa**. Một VPN bật split tunnel mà không phân phối đúng DNS suffix/resolver sẽ không tự resolve internal hostname.

### 4.3. Full-tunnel DNS và DNS leak

**Full tunnel** thường được thiết kế để đưa phần lớn lưu lượng Internet qua VPN, nhưng cách DNS được bắt buộc xử lý **phụ thuộc cấu hình VPN client, OS và doanh nghiệp**. DNS leak xảy ra khi query đáng lẽ phải dùng trusted corporate DNS lại đi trực tiếp tới local/public resolver, có thể lộ tên nội bộ. Không được xem `nslookup` qua public DNS là “mẹo sửa DNS công ty” nếu vi phạm chính sách.

## 5. Xác định một flow DNS hoàn chỉnh

Đừng bắt đầu bằng “DNS nào đang nhanh nhất”. Hãy ghi **5-tuple của yêu cầu DNS** và lớp resolution:

~~~text
Mốc UTC / network state: VPN connected at 2026-12-08T04:00:00Z
Client app/process: browser, curl, system resolver, proxy, SDK...
Query FQDN: portal.corp.example.
Query type: A hoặc AAAA (và CNAME chain nếu có)
Resolver của OS/client: 10.60.0.53
Server IP/port/protocol thực: 10.60.0.53:53 UDP/TCP
Source IP/interface: assigned VPN IP / vpn0, tun0, wgp0...
Response: RCODE=NOERROR, answer A=10.80.12.45, TTL=300 s
Application destination: 10.80.12.45:443, route via VPN
Outcome: TCP connect, TLS verify, HTTP status và request ID
~~~

Hostname `portal.corp.example` chỉ là ví dụ trong domain `example` dành cho tài liệu. Không quét hay truy vấn domain nội bộ khác phạm vi được ủy quyền. DNS có thể dùng **UDP/53, TCP/53, DoT/TCP853, DoH/HTTPS443** hoặc cơ chế proxy riêng; phải xác định transport thực trước khi diễn giải capture.

### 5.1. Thành phần “DNS server hiện tại” có thể nhiều giá trị

| Phạm vi | Có thể mang DNS config | Điều cần đọc |
| --- | --- | --- |
| OS global/network interfaces | DHCP, DHCPv6, RA/RDNSS, static, VPN pushed DNS | Server list, priority/metric, search suffix, per-link domains |
| OS resolver policy | Windows NRPT, systemd-resolved domains, macOS supplemental resolvers | Matching domain, scoped interface, default-route behavior |
| Application | Browser DoH, library resolver, application cache | Actual DNS route, DoH endpoint, cache TTL/negative TTL |
| Proxy/secure gateway | HTTP CONNECT proxy, SOCKS remote DNS, enterprise SWG | Ai resolve **origin** hostname? |
| Container/VM | /etc/resolv.conf, WSL2 stub, Kubernetes CoreDNS/NodeLocal | Cơ chế forward, namespace, VPN host integration |

**Thử `dig @10.60.0.53 portal.corp.example` thành công chỉ chứng minh server đó trả lời truy vấn test; không chứng minh ứng dụng hoặc OS mặc định đã chọn nó.**

## 6. DNS search suffix, tên ngắn và FQDN

Tên ngắn `portal` có thể được tự thêm search suffix:

~~~text
VPN pushed DNS search suffixes:
  corp.example
  dept.corp.example

Client asks "portal" (tùy resolver/search policy):
  portal.corp.example
  portal.dept.corp.example
  hoặc tên khác / local LLMNR/mDNS theo cấu hình

Client asks "portal.corp.example." (FQDN có dấu chấm cuối):
  portal.corp.example. — truy vấn tên tuyệt đối
~~~

Nếu `portal` hoạt động trước VPN nhưng sai sau VPN, chưa chắc corporate A record thay đổi. Có thể thứ tự search suffix, `ndots` hoặc DNS client policy làm tên ngắn được mở rộng khác. Kiểm:

- FQDN đầy đủ (có thể thêm dấu chấm cuối cho công cụ cho phép) trước khi kết luận lỗi suffix.
- Search domain list trước/trong/sau VPN, domain routing-only vs search domain.
- Có local names trùng với private short names, mDNS/LLMNR/NetBIOS hoặc `/etc/hosts`?
- DNS suffix có bị đẩy từ VPN một chiều và **không gỡ sạch khi disconnect**?

**Khuyến nghị chẩn đoán:** Ưu tiên FQDN chính xác để tách DNS search khỏi response. Không chỉnh search order toàn máy trên production như một phép thử vô hại.

## 7. CNAME, A/AAAA và split-horizon answers

~~~text
Khi VPN Connected:
  portal.corp.example.  CNAME  portal-blue.services.corp.example.
  portal-blue.services.corp.example. A  10.80.12.45
  TTL 300

Khi VPN Disconnected:
  public resolver trả NXDOMAIN cho portal.corp.example.
  hoặc có public record theo chính sách (không mặc định).
~~~

Khi kiểm DNS, ghi **CNAME chain, A và AAAA riêng**, không chỉ dòng cuối `nslookup`. Lỗi có thể chỉ ở AAAA: ứng dụng thích IPv6 trước và kết nối IPv6 thất bại dù IPv4 A + VPN route tốt. Với dual-stack, cần kiểm:

1. FQDN trả `A` và/hoặc `AAAA` khi VPN bật?
2. VPN có **route IPv6** đến địa chỉ AAAA private không, hay chỉ IPv4?
3. Resolver policy có khác cho IPv4/IPv6 query không?
4. Ứng dụng dùng Happy Eyeballs/fallback hay cố định address family?
5. IPv6 có thể đi ra physical LAN/ISP trong khi policy yêu cầu vào tunnel không? Đây có thể là **DNS/IP leakage**.

Không dùng IPv4 success để khẳng định đường IPv6 hoạt động; cũng không kết luận DNS sai vì một ứng dụng IPv6-only không tới đích khi DNS trả AAAA hợp lệ.

## 8. DNS RCODE và lỗi mạng phải được diễn giải riêng

| Kết quả truy vấn | Ý nghĩa DNS thường gặp | Bước tiếp theo |
| --- | --- | --- |
| **NOERROR + A/AAAA** | Resolver trả record | So IP private/public với view và route đến IP |
| **NOERROR + answer rỗng (NODATA)** | Domain tồn tại nhưng không có record type yêu cầu | Thử A vs AAAA, owner zone, CNAME, DNS policy |
| **NXDOMAIN** | Resolver khẳng định tên không tồn tại trong view đã hỏi | Kiểm suffix/view/forwarding và negative cache; không tự sửa route |
| **SERVFAIL** | Resolver không hoàn thành, lỗi upstream/DNSSEC/forwarder/loop có thể | Resolver logs, forwarders, trust/time, recursion |
| **REFUSED** | Resolver từ chối query theo ACL/policy | Client/source IP, VPN assigned subnet, DNS server ACL |
| **Timeout** | Không thấy câu trả lời trong deadline | Route DNS server, UDP/TCP53, ACL, resolver health/capture |
| **Truncated response (TC)** | UDP response cần fallback/điều chỉnh transport | TCP/53, EDNS UDP size, firewall và MTU |
| **Trả public IP** | Có thể đúng public view hoặc sai private view | Kiểm DNS server thực, private record, conditional suffix |
| **Trả private IP cũ** | Cache/TTL/record không đồng bộ | So authoritative source, cache và current endpoint IP |

**NXDOMAIN không giống timeout:** NXDOMAIN là **phản hồi DNS có cấu trúc**, còn timeout cần xác định query được gửi đi đâu và có reply không. Một `SERVFAIL` sau VPN connect có thể do DNS forwarder loop hoặc DNSSEC/trust, không phải URL bị chặn ở HTTP.

### 8.1. DNS negative cache

NXDOMAIN/NODATA có thể được cache theo negative TTL/logic resolver (liên quan SOA và implementation), khiến query tiếp tục lỗi **ngay cả khi VPN đã kết nối và DNS record đúng trở lại**. Ngược lại, A record private được cache từ khi VPN hoạt động có thể còn trên client sau disconnect. Vì vậy cần ghi:

- **Lần đầu lỗi** và lần chuyển trạng thái VPN.
- Cache entry/TTL nếu OS cung cấp, query có đi tới DNS network không.
- Kết quả **truy vấn trực tiếp corporate resolver** (khi được phép) so với default application resolver.
- Cache riêng của browser/JVM/process và systemd-resolved/Windows DNS Client.

**Không coi flush cache là “sửa DNS”**. Nó là hành động làm thay đổi trạng thái, có thể gây query burst; xin phép khi cần và đo trước/sau.

## 9. Thứ tự chọn resolver không chỉ là một danh sách

**Một danh sách DNS servers trên interface không tự xác định thứ tự hỏi trong mọi OS.** Cơ chế có thể gồm:

- DNS suffix routing: match **domain cụ thể hơn** hoặc route-only domain.
- Windows NRPT/enterprise VPN DNS policy và interface DNS servers.
- Linux systemd-resolved per-link DNS, search domain, `~corp.example` và `~.`.
- macOS resolver scoping/supplemental resolvers.
- Trạng thái interface/link, metric, resolver reachability, cache, smarts và concurrency.
- App runtime/DoH/proxy có thể **không dùng** OS resolver path.

### 9.1. Lỗi “public DNS nhanh nên thắng”

Nếu `192.168.1.1` trả NXDOMAIN rất nhanh cho `portal.corp.example` còn corporate resolver `10.60.0.53` trả private A record nhưng không được chọn, vấn đề **chọn resolver theo policy/suffix**, không phải cứ tăng DNS timeout. Một số client có thể gửi truy vấn song song hoặc fallback tùy policy; không mô tả luật “DNS server #1 luôn thắng” vì sai với nhiều hệ thống.

### 9.2. Chọn resolver và IP route là hai quyết định riêng

~~~text
DNS routing:
  Query portal.corp.example → 10.60.0.53

IP routing:
  Packet to DNS 10.60.0.53 → tun0? route/ACL cho UDP/TCP53?

Result routing:
  DNS returns 10.80.12.45
  Packet HTTPS to 10.80.12.45 → tun0? route/firewall for TCP443?
~~~

Bạn phải kiểm **route đến DNS server** và **route đến service IP** riêng. Có thể truy vấn DNS qua VPN thành công nhưng HTTPS đến remote subnet bị split-tunnel route thiếu, hoặc DNS server IP không nằm trong các prefixes được VPN đẩy.

## 10. Windows: thu trạng thái DNS/route trước, trong và sau VPN

Các lệnh sau ưu tiên **read-only** trên Windows PowerShell/Terminal của **máy đang gặp sự cố**. Không bắt đầu bằng `ipconfig /flushdns`, sửa adapter DNS hoặc `route add/delete`.

~~~powershell
# Ghi mốc thời gian và tình trạng các interface.
Get-Date -Format o
Get-NetAdapter |
  Select-Object Name,InterfaceDescription,Status,InterfaceIndex
Get-NetIPInterface |
  Select-Object InterfaceAlias,InterfaceIndex,AddressFamily,Dhcp,InterfaceMetric,ConnectionState

# Danh sách DNS theo interface, không phải luôn thứ tự query thực.
Get-DnsClientServerAddress |
  Select-Object InterfaceAlias,InterfaceIndex,AddressFamily,ServerAddresses
Get-DnsClientGlobalSetting
Get-DnsClient

# Windows DNS Client policy như NRPT khi có cấu hình.
Get-DnsClientNrptPolicy

# Routes và IP interface settings.
Get-NetRoute -AddressFamily IPv4 |
  Select-Object DestinationPrefix,NextHop,InterfaceAlias,RouteMetric
Get-NetRoute -AddressFamily IPv6
ipconfig /all
~~~

Một số lệnh như `Get-DnsClientNrptPolicy` yêu cầu module/phiên bản và quyền tương ứng; **không có policy entries** không chứng minh VPN client bên thứ ba không dùng cách định tuyến DNS khác. Windows native VPN có thể hiển thị qua `Get-VpnConnection`, nhưng Cisco/GlobalProtect/FortiClient/Always On VPN/third-party clients có telemetry riêng; ghi **client product và version** chứ không phỏng đoán từ interface alias.

### 10.1. Windows NRPT — Name Resolution Policy Table

**NRPT** có thể định tuyến truy vấn DNS cho một namespace cụ thể đến DNS servers và áp yêu cầu liên quan DNSSEC hoặc các policy doanh nghiệp. Ví dụ **mô hình**, không phải kết quả mặc định:

~~~text
Namespace/policy: .corp.example
DNS servers:      10.60.0.53, 10.60.0.54

Query portal.corp.example:
  Windows DNS client dùng policy tương ứng nếu được cấu hình/áp dụng.

Query www.example.org:
  Có thể theo resolver bình thường (theo network/enterprise policy).
~~~

Nếu VPN báo Connected nhưng Windows NRPT chưa nhận suffix `.corp.example` hoặc DNS server trong policy không còn reachable, private name vẫn lỗi. **Ghi policy effective trước khi kết luận**; Windows multi-homed behavior, group policy và VPN client có thể phức tạp hơn “DNS adapter #1”.

### 10.2. Windows: truy vấn mặc định và chỉ định server

~~~powershell
# Lần 1: hỏi qua DNS Client resolution path đang được dùng.
Resolve-DnsName -Name portal.corp.example -Type A -DnsOnly
Resolve-DnsName -Name portal.corp.example -Type AAAA -DnsOnly

# Lần 2: chỉ hỏi server nội bộ nếu test được ủy quyền:
Resolve-DnsName -Name portal.corp.example -Server 10.60.0.53 -Type A

# Quan sát cache OS (không xóa):
Get-DnsClientCache |
  Where-Object { $_.Entry -like '*corp.example*' }

# Route tới server DNS và IP nội bộ được trả:
Test-NetConnection -ComputerName 10.60.0.53 -Port 53 -InformationLevel Detailed
Test-NetConnection -ComputerName 10.80.12.45 -Port 443 -InformationLevel Detailed
~~~

**Giới hạn quan trọng:** `Test-NetConnection -Port 53` kiểm **TCP/53** chứ không kiểm trực tiếp **UDP/53**, nên **TCP/53 PASS không bảo đảm UDP DNS queries PASS**. `Resolve-DnsName -Server` trực tiếp kiểm resolver đó, không chứng minh Windows NRPT/default app resolution đã chọn nó. Thử IP/port dịch vụ chỉ cho network reachability, không chứng minh TLS/HTTP.

## 11. Windows: các khác biệt quan trọng khi VPN kết nối/ngắt

### 11.1. Một tên có thể được hỏi qua nhiều interface

Máy Windows có thể đồng thời có Ethernet, Wi-Fi, VPN tunnel, virtual adapter của Hyper-V/WSL2/Docker, DNS server từ DHCP và DNS policies doanh nghiệp. Windows DNS Client behavior phụ thuộc **NRPT, interface state, suffix, cache, policy và phiên bản OS**. Vì thế:

- **Không suy** “DNS đầu tiên trên `ipconfig /all` là DNS duy nhất được hỏi”.
- Không suy “interface metric nhỏ hơn luôn quyết định DNS resolver” — routing IP và DNS client policy không cùng một thuật toán.
- Không suy `nslookup` sử dụng chính xác cùng policy như **mọi ứng dụng dùng Windows DNS Client**; nó là **công cụ truy vấn DNS**, có thể hỏi server khác.
- Không suy `Resolve-DnsName -Server` chứng minh NRPT khi bạn đang **ép server trực tiếp**.
- Nếu chỉ service chạy dưới Windows account khác lỗi, phải xem **proxy, per-process DNS cache, VPN client integration, security agent** của service đó.

### 11.2. `Get-DnsClientNrptPolicy` và group policies

Sau khi thu NRPT:

1. Ghi namespace/suffix match **`portal.corp.example`** hay không.
2. Ghi DNS servers được chỉ định và **route/tunnel reachability** tới từng server.
3. So policy **khi VPN bật và sau disconnect**: có policy stale hoặc chưa gỡ?
4. Nếu Always On VPN có **device tunnel** và **user tunnel**, xem cả scope policy và network thực của tiến trình; không mặc định user-tunnel DNS tương đương system service.
5. Kiểm GPO/MDM/VPN profile và third-party endpoint agent trong phạm vi được giao. Không chỉnh group policy tại máy để “test nhanh”.

### 11.3. Windows VPN native và third-party clients

~~~powershell
# Nếu dùng Windows built-in VPN profile và có quyền xem:
Get-VpnConnection

# Một số profile thuộc all-user scope, phụ thuộc quyền/chính sách.
Get-VpnConnection -AllUserConnection

# Các adapter/tunnel thực còn hoạt động?
Get-NetAdapter | Sort-Object Name
route print -4
route print -6
~~~

Các lệnh `Get-VpnConnection` **không liệt kê chắc chắn mọi VPN do bên thứ ba điều khiển**. Với ZTNA/per-app VPN, một ứng dụng có thể được dịch vụ trung gian định tuyến dù không có default VPN route trên Windows; sử dụng logs/config của VPN/ZTNA client đã được tổ chức cấp quyền.

### 11.4. Khi disconnect mà mạng ngoài vẫn lỗi

~~~text
Trước VPN:
  Wi-Fi DNS 192.168.1.1 → www.example.org resolved

Khi VPN:
  corp.example → 10.60.0.53
  public queries → DNS theo enterprise policy

Ngay sau ngắt:
  NRPT còn stale entry "corp.example"
  hoặc Wi-Fi DNS bị thay thành 10.60.0.53
  nhưng route tới 10.60.0.53 đã mất.
  => public DNS có thể lỗi nếu toàn bộ query bị ép DNS không reachable.
~~~

Đừng vội thêm `8.8.8.8` trên interface. Nó có thể làm internal names rò rỉ ra public resolver hoặc vi phạm managed DNS protection. Thu trạng thái trước/trong/sau, xem VPN client cleanup logs và cấu hình DNS được phân phối, rồi mới đề xuất thay đổi ở profile/policy.

## 12. Linux: `systemd-resolved` và DNS theo từng link

Trong nhiều Linux desktop/server, **`systemd-resolved`** quản lý DNS theo interface và routing domain; một số distro dùng NetworkManager, `resolvconf` hoặc resolver khác. Luôn xác định hệ thống thực trước khi diễn giải `/etc/resolv.conf`.

### 12.1. Các lệnh ưu tiên chỉ đọc

~~~bash
# Xem network interfaces, VPN tunnel nếu có và routes thực.
ip -br address
ip -4 route
ip -6 route
ip -4 rule
ip -6 rule

# Nếu systemd-resolved được sử dụng.
resolvectl status
resolvectl dns
resolvectl domain
resolvectl query portal.corp.example

# Xem file cấu hình resolver: có thể chỉ tới stub.
cat /etc/resolv.conf
readlink -f /etc/resolv.conf
~~~

Nếu `/etc/resolv.conf` chứa `nameserver 127.0.0.53`, đó là **local stub của systemd-resolved** theo cấu hình phổ biến, **không phải địa chỉ DNS corporate thực**. Dùng `resolvectl status` để xem link nào có DNS `10.60.0.53`, domain routing-only `~corp.example` và default route DNS flag. Trên hệ thống không dùng resolved, công cụ có thể không tồn tại hoặc báo dịch vụ không chạy.

### 12.2. Search domain và route-only domain khác nhau

~~~text
Link Wi-Fi:
  DNS Servers: 192.168.1.1
  Domains: home
  DefaultRoute for DNS: yes

Link tun0 (VPN):
  DNS Servers: 10.60.0.53
  Domains: ~corp.example
  DefaultRoute for DNS: no (ví dụ)

Query portal.corp.example:
  Match domain route-only ~corp.example → VPN DNS.

Query www.example.org:
  Không match corp.example → resolver default theo policy.
~~~

Trong `systemd-resolved`, `~corp.example` là **routing-only domain**, định tuyến DNS queries có suffix này tới link tương ứng mà **không tự biến nó thành search suffix** cho tên ngắn. Domain `corp.example` không có dấu `~` có thể tham gia cả domain routing và search behavior. `~.` là một **route-only domain cho root** có thể làm link được ưu tiên cho các tên không match suffix cụ thể hơn — thường quan trọng trong full-tunnel DNS design. Nếu nhiều links match domain cùng độ cụ thể, queries có thể được gửi tới nhiều DNS servers tùy settings; không suy một thứ tự đơn giản.

### 12.3. Linux NetworkManager nếu được dùng

~~~bash
# Các connections đang active, quyền xem tùy hệ thống.
nmcli connection show --active
nmcli device status
nmcli device show

# Nếu đã biết interface VPN thực như tun0:
nmcli device show tun0
~~~

NetworkManager có thể quản lý `ipv4.dns`, `ipv4.dns-search`, priorities và link-specific settings, nhưng **đọc trực tiếp `nmcli` chưa chắc cho thấy policy effective cuối** nếu `systemd-resolved` hoặc VPN agent cập nhật DNS qua cơ chế khác. Đối chiếu `nmcli` với `resolvectl status` và app query.

### 12.4. Truy vấn OS và trực tiếp resolver

~~~bash
# Ứng dụng dùng libc/NSS phổ biến có thể đi theo system resolver path.
getent ahostsv4 portal.corp.example
getent ahostsv6 portal.corp.example

# Query qua systemd-resolved nếu có.
resolvectl query portal.corp.example

# Query trực tiếp corporate DNS, chỉ khi đã được cấp phép.
dig @10.60.0.53 portal.corp.example A
dig @10.60.0.53 portal.corp.example AAAA

# Query direct với flag TCP để kiểm fallback/ACL, chỉ trong incident scope.
dig +tcp @10.60.0.53 portal.corp.example A
~~~

`getent` có thể qua NSS `files`, mDNS và cache; `dig` trực tiếp theo DNS server chỉ định. Sự khác biệt giữa chúng **có thể là điều cần điều tra**, không đủ kết luận một bên sai. Khi mặc định `dig` hỏi stub `127.0.0.53`, nó cũng không tái hiện mọi app-specific DoH/proxy.

### 12.5. Route DNS server và route service khác nhau

~~~bash
# Route tới corporate DNS IP (đường query).
ip -4 route get 10.60.0.53

# Route tới IP nội bộ mà DNS trả (đường ứng dụng).
ip -4 route get 10.80.12.45

# Nếu DNS/đích có IPv6, thay địa chỉ đúng và dùng -6:
ip -6 route
~~~

Nếu route lookup của DNS server chọn `wlan0` thay vì `tun0`, hỏi DNS qua VPN có thể timeout ngay cả khi tun0 có IP. Nếu route server DNS đúng nhưng route `10.80.12.45` qua default Wi-Fi, DNS private trả đúng mà HTTP timeout — **đó là lỗi định tuyến/split-tunnel prefix**, không cần sửa A record.

## 13. macOS: scoped resolvers và DNS theo VPN interface

macOS có cấu trúc DNS resolver theo scope/supplemental domains. File `/etc/resolv.conf` **không phản ánh toàn bộ** DNS configuration khi có nhiều services/VPN. So sánh:

~~~bash
# Read-only trên Mac được ủy quyền:
scutil --dns
scutil --nwi

# Liệt kê network services trước, service name có thể có khoảng trắng.
networksetup -listallnetworkservices
networksetup -getdnsservers "Wi-Fi"

# Lookup qua system path (nếu lệnh có sẵn).
dscacheutil -q host -a name portal.corp.example

# Route IP đến DNS và service; chọn đúng địa chỉ theo sự cố.
route -n get 10.60.0.53
route -n get 10.80.12.45
~~~

Các lệnh phản ánh những lớp khác nhau: `scutil --dns` cho DNS scopes/domains/resolvers, `networksetup` đọc DNS của một network service, `dscacheutil` kiểm system lookup; `dig` hoặc `nslookup` có thể **không tuân theo cùng supplemental resolver selection** như ứng dụng dùng macOS system resolver. **Không đánh giá VPN DNS trên macOS chỉ từ `cat /etc/resolv.conf`.**

### 13.1. Cách đọc `scutil --dns`

Ghi:

- Resolver nào có `domain: corp.example` hoặc supplemental match domain thích hợp?
- Interface `if_index` tương ứng VPN `utunN` hay interface physical? VPN có tạo nhiều `utun` không?
- Resolver `nameserver` nào và reachable qua đường gì?
- Domain search order / scoped resolution có đổi khi VPN up/down?
- Có split DNS policy của profile/MDM/per-app VPN hoặc DoH/secure DNS của app không?

**Tránh kết luận “utun2 = VPN công ty”** chỉ vì interface tên `utun`; macOS có thể có nhiều tunnel từ các ứng dụng khác. Ghi identity, interface và VPN client logs.

## 14. DNS query path, IP tunnel path và ứng dụng: ba đường cần so

Một VPN client có thể cấu hình **private DNS** để hỏi qua tunnel nhưng route đến private service lại đi khác tunnel, hoặc ngược lại. Ví dụ:

~~~text
VPN pushed:
  DNS: 10.60.0.53
  Search/routing domain: corp.example
  Route: 10.60.0.0/16 via tun0

Service private IP: 10.80.12.45
Missing route: 10.80.0.0/16

Diagnosis:
  dig @10.60.0.53 portal.corp.example → 10.80.12.45 (PASS)
  ip route get 10.80.12.45 → via Wi-Fi gateway (SAI)
  curl portal.corp.example → timeout (có thể theo path sai)
~~~

**Hướng xử lý theo bằng chứng:** Network/VPN team xác minh remote prefixes/route advertisement/split tunnel policy; thêm/sửa prefix có change approval nếu thiết kế yêu cầu. **Không sửa DNS** để che route thiếu, không đổi default route toàn máy chỉ vì một prefix.

### 14.1. Full tunnel không mặc nhiên bảo đảm DNS corporate

~~~text
VPN route:
  0.0.0.0/0 via tun0 (có thể là routes phân tách /1 trong implementation)

Wi-Fi DNS:
  192.168.1.1

VPN DNS:
  10.60.0.53

Nếu DNS resolver thực vẫn 192.168.1.1 hoặc app DoH:
  Query private hostname có thể đi DNS public view,
  dù phần lớn TCP traffic được tunnel qua VPN.
~~~

Vì vậy phải kiểm **DNS selection**, không chỉ `route print`. Một số VPN clients có **DNS leak protection/kill switch** ngăn query ngoài tunnel; khi policy này không nhận diện đúng trạng thái VPN sau disconnect, public DNS có thể timeout **đúng theo cấu hình bảo mật** hoặc do bug cleanup. Không tắt kill switch để “lấy mạng lại” khi chưa có phê duyệt.

## 15. Kiểm VPN route tới resolver: UDP/TCP 53 và DNSSEC

DNS tiêu chuẩn thường thử **UDP/53 trước** đối với những query thông thường; TCP/53 được dùng cho một số trường hợp như response lớn/truncated (TC), DNSSEC data và các cơ chế transfer phù hợp. **Một phía DNS UDP PASS/TCP FAIL** có thể làm lỗi **gián đoạn theo tên, record type hoặc kích thước answer**, khó phát hiện bằng một query đơn giản.

### 15.1. Ma trận transport

| Phép thử | Điều xác định | Cần lưu ý |
| --- | --- | --- |
| `Resolve-DnsName`/`resolvectl query` mặc định | Resolution qua OS path phù hợp công cụ | Cache và resolver policy có thể tham gia |
| `dig @10.60.0.53 name A` | Query DNS trực tiếp (thường UDP) | Không chứng minh OS/app dùng server đó |
| `dig +tcp @10.60.0.53 name A` | DNS TCP/53 tới chỉ định server | Không chứng minh UDP/53 thành công |
| `Test-NetConnection 10.60.0.53 -Port 53` | TCP handshake/53 | Không phải phép kiểm UDP DNS |
| Packet capture UDP/53 | Có query/reply qua đúng interface không | Dữ liệu FQDN nhạy cảm, capture có thể drop |
| DNS response `TC=1` | Client có thể cần fallback TCP | Xem firewall TCP53, EDNS buffer, PMTU/tunnel |

### 15.2. DNSSEC, đồng hồ và TLS-based DNS

Một resolver bật **DNSSEC validation** có thể trả SERVFAIL khi chain DS/DNSKEY/RRSIG sai, DNSSEC records không truy cập được hoặc đồng hồ/TTL invalid. Không mặc định mọi SERVFAIL là đường VPN drop. Nếu dùng **DoT/DoH** giữa client và DNS provider, TLS/HTTP certificate/time/proxy trở thành các lớp phụ; truy vấn có thể đi TCP/853 hoặc HTTPS/443 thay vì UDP53.

**Quan sát:** DNS-over-TLS/HTTPS được quản trị khác nhau theo OS/browser/VPN client. Không sửa DNSSEC hoặc tắt TLS validation chỉ để DNS “có câu trả lời”. Nếu DNS hijacking/enterprise filtering là chủ đích, phải xác minh policy approved và không thử bypass.

## 16. Browser DoH, app resolver và proxy khiến kết quả khác OS

Nhiều trình duyệt có **Secure DNS / DNS over HTTPS (DoH)** hoặc cache/process resolver riêng, tùy cấu hình quản trị. Một ứng dụng có thể dùng:

- OS DNS resolver (Windows DNS Client, macOS resolver, Linux glibc/systemd-resolved).
- Browser/embedded library **DoH** đi HTTPS tới resolver riêng, có thể bị VPN/enterprise policy kiểm soát.
- Runtime custom DNS (Go resolver, Java DNS caches, JVM TTL, Python async resolver, Node DNS functions).
- HTTP proxy / PAC / SOCKS cho phép **proxy tự phân giải hostname**.
- Service mesh egress gateway hoặc TLS inspection proxy resolve origin.

### 16.1. Ví dụ chênh lệch giữa app và OS

~~~text
Windows:
  Resolve-DnsName portal.corp.example → 10.80.12.45 (private)

Browser:
  Secure DNS configured to external DoH endpoint
  Query portal.corp.example through DoH → NXDOMAIN (public view)

Other browser with enterprise policy enforcing OS DNS:
  portal.corp.example → 10.80.12.45
~~~

Đây là **một giả thuyết**, không được suy chỉ từ kết quả khác nhau. Phải kiểm **browser managed policy, DoH mode, developer network logs**, process proxy settings và DNS request được gửi thực tế. **Không thử chuyển private FQDN sang external DoH resolver để đối chứng** nếu vi phạm chính sách bảo mật; sử dụng test corp-approved và telemetry của resolver.

### 16.2. HTTP proxy và remote DNS

~~~text
Client app → proxy.corp.example:8080
  HTTP CONNECT portal.corp.example:443
  Proxy resolves portal.corp.example → 10.80.12.45
  Proxy uses its own VPN/enterprise route

Client OS resolver:
  may never query portal.corp.example
  only needs proxy.corp.example reachable.
~~~

Khi đó query DNS của laptop không đại diện đường request app. Một HTTP 200 qua proxy khi VPN ngắt **không chứng minh** laptop có private DNS hay VPN route; proxy có thể ở corporate network. Ngược lại proxy `407 Proxy Authentication Required` không phải DNS error. Ghi rõ **DIRECT vs PROXY** và nơi hostname được resolved.

### 16.3. Đọc proxy settings mà không lộ bí mật

~~~powershell
# Windows: hệ thống WinHTTP (read-only), không mặc định là proxy của app.
netsh winhttp show proxy

# Đọc tên biến môi trường có cấu hình proxy, tránh in giá trị chứa mật khẩu.
Get-ChildItem Env: |
  Where-Object { $_.Name -match '^(HTTP_PROXY|HTTPS_PROXY|ALL_PROXY|NO_PROXY)$' } |
  Select-Object -ExpandProperty Name
~~~

~~~bash
# Linux/macOS: chỉ in tên biến, không in username/password trong proxy URL.
env | cut -d= -f1 | grep -Ei '^(http_proxy|https_proxy|all_proxy|no_proxy)$'
~~~

Với Windows WinINet (user proxy), WinHTTP (service/system proxy), PAC và app-specific proxy có thể không đồng bộ. `NO_PROXY`/bypass rules thay đổi theo runtime; không mặc định mọi ứng dụng hiểu wildcard/suffix giống nhau.

## 17. Cache ở nhiều lớp: DNS thay đổi không có nghĩa ứng dụng đổi ngay

### 17.1. Chuỗi cache khi VPN thay đổi

~~~mermaid
flowchart LR
  APP["App/SDK/JVM cache"] --> OS["OS resolver cache"]
  OS --> LOCAL["Local stub/forwarder<br/>resolved, NRPT, CoreDNS"]
  LOCAL --> VPN["VPN corporate resolver"]
  VPN --> AUTH["Authoritative private zone"]
~~~

Có thể **có hoặc không** đủ cả 5 lớp trên. Mỗi lớp có TTL/negative cache và invalidation riêng, nên sau VPN connect:

- DNS server corporate đã trả record mới nhưng app vẫn dùng A record cũ.
- OS cache giữ NXDOMAIN từ trước VPN, dù corporate resolver hiện có private record.
- Browser cache và OS cache không cùng TTL; app restart có thể thay kết quả do cache, **không phải cách khắc phục căn bản**.
- Giữ TCP/TLS connection pool cũ có thể làm request đi IP cũ mặc dù DNS query mới đã đúng.

### 17.2. Đọc cache trước khi xóa

~~~powershell
# Windows OS DNS cache, read-only:
Get-DnsClientCache |
  Where-Object { $_.Entry -like '*corp.example*' } |
  Select-Object Entry,RecordType,TimeToLive,Data
~~~

~~~bash
# systemd-resolved không có lệnh chung luôn liệt kê đầy đủ
# tất cả cache entries dưới dạng đơn giản trong mọi phiên bản.
# Thu trạng thái/config/query trước:
resolvectl status
resolvectl query portal.corp.example
~~~

Các thao tác **xóa cache/đổi TTL**, như `Clear-DnsClientCache` hay `resolvectl flush-caches`, **không nằm trong quy trình read-only mặc định**: chỉ thực hiện khi được cho phép, sau khi lưu TTL/query evidence. Flush DNS có thể gây lượng query đột biến đến resolver doanh nghiệp.

## 18. Khi ngắt VPN: expected failure, stale config và DNS leak

Một dịch vụ **chỉ dành cho nhân viên có VPN** có thể được thiết kế để:

~~~text
VPN ON:
  portal.corp.example → 10.80.12.45
  10.80.12.45 reachable over VPN

VPN OFF:
  portal.corp.example → không phân giải qua public view / NXDOMAIN
  và IP private không reachable.
  Đây có thể là yêu cầu bảo mật, không phải sự cố.
~~~

Sự cố khi disconnect thường nằm ở **một trong bốn nhóm**:

1. **Stale resolver configuration:** VPN disconnect nhưng DNS servers/NRPT/suffix vẫn trỏ tới corporate DNS không reachable, làm public names cũng timeout.
2. **Stale route/firewall/kill switch:** DNS server Wi-Fi đúng nhưng UDP/TCP53 bị chặn hoặc route vào interface VPN đã down.
3. **Stale DNS/application cache:** internal IP được giữ lại hoặc public IP trước VPN còn cache; có thể thay theo TTL.
4. **Security architecture mismatch:** app cần internal name khi VPN off nhưng chính sách không cho phép; đây là **yêu cầu truy cập chưa được thỏa**, không nhất thiết DNS misconfiguration.

### 18.1. Kiểm tra thay vì xóa cache ngay

| Quan sát sau disconnect | Cách đọc |
| --- | --- |
| `www.example.org` trả public A/AAAA đúng | Public DNS cơ bản đã phục hồi |
| `portal.corp.example` trả NXDOMAIN | Có thể đúng private-only policy |
| `portal.corp.example` vẫn A=10.80.12.45 | Cache/hosts/forwarding vẫn còn; kiểm TTL và actual query |
| Cả public và private names đều timeout | DNS resolver vẫn qua unreachable VPN, route/firewall/kill switch |
| Private hostname vẫn chạy qua proxy | Proxy có enterprise DNS/path; không chứng minh laptop VPN còn lên |
| DNS OK nhưng HTTP internal timeout | Đúng vì không có private route sau VPN; không sửa DNS |

### 18.2. Tiêu chí “disconnect sạch” không phải “mọi tên đều resolve”

Một phiên VPN ngắt đúng thiết kế có thể phải:

- Hoàn trả DNS resolver/suffix/policy cho mạng không VPN.
- Gỡ hoặc vô hiệu các routes chỉ dành cho VPN, không tạo black hole cho public traffic.
- Bảo đảm private domains **không rò rỉ** sang public DNS nếu enterprise policy cấm query ngoài VPN.
- Chặn private services khi VPN off (đúng zero trust stance), trừ khi ứng dụng được ủy quyền đi qua ZTNA/proxy riêng.
- Không để DNS caches cũ khiến ứng dụng duy trì kết nối private ngoài policy.

Nếu tổ chức yêu cầu DNS query nội bộ tuyệt đối không rời VPN, đừng dùng `dig @8.8.8.8 portal.corp.example` để “xem có NXDOMAIN không”; hành động đó **có thể tiết lộ tên internal**. Hãy dùng các nguồn test được cấp phép hoặc DNS logs hiện có.

## 19. DNS leak protection, kill switch và tránh fail-open

Một số VPN agents/endpoint security suites buộc DNS của domain nội bộ chỉ tới trusted corporate resolvers, có thể dùng firewall rules, DNS proxy, NRPT/suffix, interface restrictions. Cơ chế đó có thể **cố ý từ chối query** khi VPN disconnected, nhằm tránh DNS leak hoặc public fallback.

### 19.1. Điều gì là hành vi tốt về bảo mật?

- Corporate suffix chỉ được hỏi corporate DNS hoặc trusted private forwarding path.
- Public FQDN ngoài phạm vi enterprise vẫn hoạt động theo policy, dù VPN off nếu thiết kế cho phép.
- Khi DNS tunnel chưa sẵn sàng, private query **fail closed** thay vì tự gửi lên untrusted public DNS.
- App không tự vô hiệu certificate verification, private endpoint ACL hoặc proxy.
- Logs ghi domain/query metadata đúng phân quyền và retention; không thu toàn bộ DNS payload cho tất cả nhân viên.

### 19.2. Không làm những điều sau để “chẩn đoán”

- Không bỏ domain VPN khỏi NRPT, sửa `/etc/resolv.conf`, thêm DNS public fallback hoặc đổi DNS priority trên production client mà không được phép.
- Không tắt VPN kill switch hoặc endpoint protection để thử sự khác nhau.
- Không gửi corporate FQDN tới public recursive DNS/DoH ngoài policy để đối chứng.
- Không xóa route/firewall rules do VPN client quản lý hoặc khởi động lại adapter trên máy đang chạy giao dịch quan trọng khi chưa có change plan.
- Không chụp packet chứa internal FQDN, user identifiers, DNS queries nhạy cảm và đăng lên nơi công khai.

## 20. DNS riêng trong hybrid cloud và route đến corporate resolver

VPN client có thể không hỏi DNS server trực tiếp tại headquarters; DNS có thể đi qua:

~~~mermaid
flowchart LR
  C["Remote user VPN client"] --> T["VPN gateway / SASE tunnel"]
  T --> D["Corporate DNS forwarder"]
  D --> CH{"Suffix routing"}
  CH --> ON["On-prem authoritative/private DNS"]
  CH --> IN["Cloud inbound Resolver<br/>AWS/Azure/GCP"]
  IN --> Z["Private hosted zone / Private DNS zone"]
  Z --> PE["Private endpoint FQDN → private IP"]
~~~

Đường chuyển tiếp này có nhiều điểm lỗi:

| Ranh giới | Dấu hiệu điển hình | Bằng chứng cần |
| --- | --- | --- |
| Client→VPN DNS | DNS timeout ngay sau connect | VPN interface/routes, UDP/TCP53, capture/loss |
| VPN gateway→forwarder | Chỉ remote users lỗi, office users PASS | DNS server ACL cho VPN address pool, gateway logs |
| Forwarder→cloud resolver | Cloud-only hostnames SERVFAIL | Conditional forwarding suffix, inbound resolver IP, VPN/ER/DX/Interconnect |
| Private zone association | VPC A resolve private, VPC B public | Zone links/VPC association, resolver view |
| Zone record→endpoint | DNS trả private IP cũ | Record/IPAM/resource lifecycle, TTL |
| DNS private success→TCP private | App timeout đến IP endpoint | Cloud routing/security policies, NAT, return path |

**Một private DNS resolver trả đúng record chưa chứng minh TCP tới private endpoint đi đúng đường.** Cần hai route lookups riêng: **client→DNS server** và **client→IP được DNS trả**.

### 20.1. Avoiding resolver loops

Ví dụ forwarder on-prem có rule `privatelink.example` sang cloud resolver; cloud resolver lại forward cùng suffix về on-prem theo rule khác. Hệ quả là query **lặp**, timeout hoặc SERVFAIL, có thể làm CPU/QPS tăng. Kiểm:

- Suffix forwarding order, phạm vi zone authoritative vs conditional forwarder.
- Query logs/resolver metrics; repeated transaction patterns, TTL/timeouts.
- DNSSEC/EDNS TCP fallback nếu không phải loop.
- Tunnel routes cả hai chiều đến inbound resolver IPs.

Không xóa forwarding rules hàng loạt; sửa **một mối quan hệ sai** theo thiết kế sau khi xác nhận owner/cross-team.

## 21. Thiết kế phép thử T0/T1/T2/T3 nhất quán

Tránh “Tôi thử hôm qua chạy, hôm nay lỗi” mà thiếu điều kiện đo. Dùng **cùng một máy, cùng user/process, cùng FQDN/record type**, ghi chính xác mốc VPN connect/disconnect và một phép đo public đối chứng. Với máy có khả năng làm việc quan trọng, không tự ngắt VPN để thử; dùng baseline/log có sẵn hoặc môi trường lab được cấp phép.

### 21.1. Ma trận bắt buộc cho một ca VPN DNS

| Trạng thái | `portal.corp.example` qua OS resolver | Query chỉ định corporate DNS | Public `www.example.org` | Route đến DNS và private service |
| --- | --- | --- | --- | --- |
| **T0 — trước VPN** | Theo thiết kế: thường không có private answer | Có thể không reachable/không được phép | Thành công nếu Internet available | Không có VPN route |
| **T1 — VPN Connected** | Private A/AAAA đúng | Nên có answer phù hợp nếu đường DNS được phép | Theo split/full-tunnel policy | DNS IP và private service IP qua tuyến phù hợp |
| **T2 — vừa disconnect** | Theo thiết kế: fail closed hoặc public view | Thường unreachable từ client | Nên phục hồi nếu policy cho phép | VPN-specific routes được gỡ/vô hiệu |
| **T3 — reconnect** | Private A/AAAA đúng sau propagation/cache | Trả lời đúng view | Theo policy VPN active | DNS và service route hồi phục |

**Không thay ma trận bằng một phép thử `ping`**, vì ICMP có thể bị chặn; cũng không dùng truy vấn chỉ định corporate DNS khi VPN off nếu chính sách không cho phép. Mọi dấu **PASS/FAIL** phải ghi thời gian, error code, actual resolver/IP, không chỉ kết luận gộp.

### 21.2. Bộ dữ liệu tối thiểu

~~~text
Incident ID / UTC timestamps:
Hostname private FQDN (được phép):
Hostname public control FQDN:
Record type A/AAAA/CNAME:
Client OS/version, VPN client/vendor/version/profile:
Source process/user and machine/network context:
VPN state ON/OFF/roaming/reconnect:
VPN assigned IP/interface, physical source IP/interface:
DNS servers / suffix routing / NRPT/resolved/scutil effective:
DNS lookup default result: RCODE, answer, TTL, elapsed time:
DNS lookup explicit server result: RCODE, answer, TTL, elapsed:
Route to corporate DNS IP and returned service IP:
Query/reply observed on correct interface (if captured):
Proxy/DoH/DoT/SWG path and DNS-resolving actor:
TCP/TLS/HTTP status after DNS resolution:
Hypothesis, evidence for/against, uncertainty:
~~~

### 21.3. Đừng làm test T2 trên luồng production đang sống

Disconnect VPN có thể làm rớt SSH/RDP, database connections, VDI, conference calls và các công việc bảo mật. Nếu phép thử yêu cầu toggle VPN, phải dùng **lab hoặc cửa sổ được phép**, thông báo các bên liên quan và có đường quản trị out-of-band nếu cần. Kết nối lại phải xác minh DNS và routes của ứng dụng, không chỉ VPN client nói “Connected”.

## 22. Packet capture: chứng minh resolver nào đã nhận truy vấn

Khi query mặc định khác query chỉ định DNS server, hoặc DNS timeout mà `ping` vẫn chạy, packet capture có thể làm rõ: **gói DNS có rời client không, trên interface nào, tới DNS server nào, response/RCODE là gì?**

### 22.1. Ví dụ Linux capture có giới hạn

~~~bash
# Chỉ khi được cấp phép, trên interface VPN thật (ví dụ tun0).
# -c và -s giới hạn số bản tin và bytes; FQDN vẫn là thông tin nhạy cảm.
sudo tcpdump -i tun0 -nn -tttt -s 160 -c 80 \
  'host 10.60.0.53 and (udp port 53 or tcp port 53)'

# Trên physical interface, chỉ nếu cần đối chiếu DNS leak policy:
sudo tcpdump -i wlan0 -nn -tttt -s 160 -c 80 \
  '(udp port 53 or tcp port 53)'
~~~

Đây là cú pháp **minh họa**: interface có thể là `wg0`, `tun1`, `ppp0` hoặc device ảo khác; máy dùng full tunnel có thể thấy **packet inner DNS trên tunnel** và **outer encrypted VPN traffic trên Wi-Fi**, không phải DNS plaintext ra ISP. Capturing `wlan0` không thấy plaintext DNS **chưa chứng minh DoH/DoT không đi ra ngoài**; DoH có thể đi HTTPS/443, DoT đi TCP/853 và app dùng proxy.

### 22.2. Đọc kết quả capture cùng query

~~~text
2026-12-08 04:00:01.100 10.200.4.22.52174 > 10.60.0.53.53:
  DNS query id 51520 A portal.corp.example
2026-12-08 04:00:01.143 10.60.0.53.53 > 10.200.4.22.52174:
  DNS response id 51520 NOERROR A 10.80.12.45
~~~

Nếu query/reply cùng transaction ID và đúng source/port/interface, ta có **bằng chứng DNS transport và answer** của giao dịch. Nhưng:

- Client có thể **không sử dụng answer** do application cache/response validation/other resolver race.
- Một packet ở VPN interface chưa chứng minh app connection đến `10.80.12.45` đi VPN; phải route/capture TCP riêng.
- Nếu capture không thấy packet, có thể query được **cache**, filter/interface sai, DoH/DoT, app proxy, dropped by capture hoặc DNS traffic encapsulated.
- DNS query/reply chứa hostname nội bộ và có thể chứa thông tin tổ chức; chỉ giữ phần nhỏ cần thiết, che nội dung và tuân thủ retention.

### 22.3. Truy vấn DNS mặc định không xuất hiện trên tun0

~~~text
Client OS lookup: NXDOMAIN
Capture tun0: 0 query A portal.corp.example trong cửa sổ thử
Capture Wi-Fi: query A portal.corp.example → 192.168.1.1, NXDOMAIN
VPN DNS metadata: ~corp.example không được cấu hình trong resolved
Query direct @10.60.0.53 qua VPN: private A 10.80.12.45
~~~

**Kết luận được ủng hộ:** lỗi **DNS resolver selection/suffix routing**; corporate DNS có record, tunnel có thể truy cập server nhưng OS query đi Wi-Fi. Không cần sửa private zone record nếu không có bằng chứng authoritative record sai. Với bảo mật, trường hợp này là **DNS leak** nếu policy quy định corporate names không được hỏi public resolver.

### 22.4. Windows và macOS capture

Trên Windows, công cụ như `pktmon`, `netsh trace` hoặc network monitor có thể **bắt gói nhưng cần bật session/cấu hình**, có thể tạo file ETL lớn và ảnh hưởng hệ thống — **không coi là lệnh read-only**. Chỉ chạy theo quy trình đã cấp phép, với capture filter, stop/cleanup và redaction. Trên macOS có thể dùng `tcpdump` tại đúng `utunN`/Wi-Fi khi được cấp quyền; không tự suy tên tunnel.

Trong môi trường bị quản lý chặt, ưu tiên **VPN/DNS resolver logs đang được thu**, endpoint-security flow logs hoặc diagnostics bundle do đội vận hành kiểm soát thay vì tự bật packet capture.

## 23. DNS troubleshooting theo lớp ứng dụng: TCP/TLS/HTTP

Giả sử DNS qua VPN trả private A đúng:

~~~text
portal.corp.example → 10.80.12.45
DNS UDP/53 response → PASS
Route to 10.80.12.45 → tun0
TCP SYN to 10.80.12.45:443 → SYN/ACK
TLS verify hostname portal.corp.example → PASS
GET /health → HTTP 503
~~~

**Không gọi đây là lỗi DNS.** DNS, route, TCP và TLS đã qua các bước đo; HTTP 503 cần điều tra gateway/backend/service health, theo request ID. Một ca khác có DNS PASS nhưng TCP SYN không có SYN/ACK vì VPN route/ACL/return path — đó là lỗi **sau DNS**.

### 23.1. Kiểm HTTPS giữ hostname/SNI

~~~bash
# Chỉ tới endpoint được quản trị và cho phép test, timeout nhỏ.
# Nếu service là HTTPS, giữ hostname để kiểm certificate/SNI.
curl --connect-timeout 5 --max-time 15 \
  -sS -o /dev/null \
  -w 'remote=%{remote_ip} tcp=%{time_connect}s tls=%{time_appconnect}s http=%{http_code}\n' \
  https://portal.corp.example/health
~~~

Nếu app dùng proxy, `curl` có thể đọc `HTTPS_PROXY/NO_PROXY`; output `remote_ip` có thể là **proxy IP**, không phải origin. Chỉ dùng `--noproxy '*'` khi direct traffic được policy cho phép và đang cố tái hiện app đi direct. Không tắt TLS verification bằng `-k` để “chữa” lỗi SNI/trust.

### 23.2. Ép IP để tách DNS — trong lab được phép

~~~bash
# Dùng IP 10.80.12.45 do corporate DNS đã trả;
# giữ Host và SNI từ URL, không thay thành https://10.80.12.45.
curl --noproxy '*' \
  --resolve portal.corp.example:443:10.80.12.45 \
  --connect-timeout 5 --max-time 15 \
  https://portal.corp.example/health
~~~

Nếu lệnh ép IP PASS nhưng app mặc định FAIL và app được xác nhận đi direct, nghi **resolver selection/cache/answer** hơn routing. Nếu cả hai FAIL ở TCP, nghi **route/firewall/server listener** hơn DNS. Nếu ép IP PASS nhưng browser FAIL qua proxy, so proxy route/DoH trước khi quy lỗi DNS hệ thống.

### 23.3. Đo gRPC, WebSocket và UDP riêng

Một dịch vụ có thể hoạt động TCP/443 nhưng gRPC báo `UNAVAILABLE`, WebSocket upgrade bị proxy chặn, hoặc QUIC/HTTP3 dùng UDP/443 không đi VPN. **DNS giống nhau không đảm bảo protocol path giống nhau**. Ghi HTTP version, ALPN, proxy, source process, flow state và actual destination. Không mở mọi UDP chỉ vì browser dùng HTTPS.

## 24. Mười tình huống chẩn đoán có chứng cứ

### Tình huống A — VPN Connected, DNS corporate reachable nhưng OS hỏi Wi-Fi DNS

**Bối cảnh:** Laptop Linux dùng `systemd-resolved`. VPN tun0 có DNS `10.60.0.53` nhưng route-only domain `~corp.example` không được push/áp. DNS Wi-Fi `192.168.1.1` là default.

**Quan sát:** `resolvectl query portal.corp.example` trả NXDOMAIN; `dig @10.60.0.53 portal.corp.example A` trả `10.80.12.45`; capture thấy default query trên Wi-Fi. `ip route get 10.60.0.53` vẫn chọn tun0.

**Kết luận:** **Thiếu DNS split-domain routing**, không phải private record hay IP tunnel bị mất. Giải pháp là team VPN/NetworkManager kiểm profile push/domain selection và nghiệm thu không rò rỉ query.

### Tình huống B — DNS đúng, route tới service private thiếu

**Bối cảnh:** VPN push DNS `10.60.0.53` và route `10.60.0.0/16` nhưng không có `10.80.0.0/16`.

**Quan sát:** Corporate DNS trả `10.80.12.45`; route lookup đến DNS đi tun0, nhưng lookup đến service IP đi default Wi-Fi; TCP/443 timeout.

**Kết luận:** **Split tunnel route prefix thiếu**, không phải DNS sai. Team VPN/network kiểm route advertisement và ACL; không đổi A record hoặc DNS priority.

### Tình huống C — Windows NRPT vẫn trỏ VPN DNS sau disconnect

**Bối cảnh:** Windows VPN client có policy cho `.corp.example` qua `10.60.0.53`. Sau khi disconnect, app gọi public names cũng timeout theo chính sách resolver cụ thể.

**Quan sát:** `Get-DnsClientNrptPolicy`/interface DNS và route được ghi trước/trong/sau; DNS server còn trỏ tới địa chỉ private không reachable hoặc firewall kill switch giữ blocking rule; public control `www.example.org` FAIL.

**Kết luận tạm:** **Cleanup của DNS policy/route/security agent sau disconnect** là nghi vấn. Không gỡ NRPT hay tắt protection ngay; cần log VPN client và policy owner xác nhận expected state.

### Tình huống D — DNS NXDOMAIN được cache trước khi bật VPN

**Bối cảnh:** Nhân viên mở `portal.corp.example` khi VPN off; resolver public trả NXDOMAIN. Ngay sau khi VPN on, browser vẫn báo NXDOMAIN, nhưng hỏi trực tiếp corporate DNS được private record.

**Quan sát:** `Get-DnsClientCache`/browser diagnostics có negative cache; lookup mặc định không tạo DNS packet mới hoặc query rơi vào cache. Sau TTL/cache expiration theo cơ chế được phép, truy vấn đúng corporate view.

**Kết luận:** **Negative DNS cache stale** theo thời điểm chuyển VPN, có thể cộng với app cache. Không cần sửa authoritative zone nếu record trên corporate server đang đúng; thiết kế client VPN có thể cần xử lý cache transition theo chính sách.

### Tình huống E — Browser DoH khác hệ thống

**Bối cảnh:** Windows OS resolver dùng corporate DNS và NRPT đúng; browser A dùng managed DoH cấu hình khác; browser B dùng OS resolver.

**Quan sát:** `Resolve-DnsName` trả private IP, browser B PASS, browser A NXDOMAIN hoặc public IP; browser policy/log thể hiện DNS resolution qua DoH không được quản lý cho private suffix.

**Kết luận:** **Application DNS path** khác OS, có nguy cơ private name leak. Không ép public DoH hỏi internal FQDN để thử; team browser/endpoint policy sửa trust/split DNS integration.

### Tình huống F — Chỉ một số DNS responses lỗi vì TCP/53 bị chặn

**Bối cảnh:** DNS UDP/53 qua tunnel hoạt động với A record nhỏ; queries lớn/EDNS/DNSSEC bị truncation, cần TCP fallback.

**Quan sát:** Truy vấn nhỏ `A` PASS, truy vấn lớn SERVFAIL/timeout; capture DNS response `TC=1`; `dig +tcp @10.60.0.53` thất bại, firewall/VPN DNS ACL chỉ cho UDP53.

**Kết luận:** **DNS TCP/53 path/fallback bị chặn**, không phải tất cả DNS unreachable. Kiểm ACL đúng phạm vi, MTU/EDNS và resolver logs trước khi sửa rule.

### Tình huống G — On-prem DNS forwarder đến cloud resolver bị loop

**Bối cảnh:** VPN remote users query `service.privatelink.example` qua corporate DNS. On-prem forwarder gửi tới cloud inbound resolver, nhưng cloud rule cho suffix đó forward ngược về on-prem.

**Quan sát:** Tăng SERVFAIL/timeout, forwarder logs lặp suffix, query direct vào authoritative private view đúng; route tunnel/VPN DNS reachable.

**Kết luận:** **Conditional forwarding loop** ở hybrid DNS. Không tăng timeout hay mở tất cả DNS; sửa forwarding ownership và authoritative zone boundary với cloud/DNS teams.

### Tình huống H — VPN Off nhưng trang nội bộ vẫn hoạt động qua proxy

**Bối cảnh:** Laptop VPN off, corporate private IP không route được, nhưng browser truy cập portal vẫn HTTP 200.

**Quan sát:** Browser kết nối tới enterprise secure web gateway/HTTP proxy, proxy mới resolve và truy cập origin qua corporate network; `route get private IP` trên laptop không có VPN path.

**Kết luận:** **Truy cập thông qua proxy/ZTNA được ủy quyền**, không chứng minh VPN tunnel vẫn active hay DNS host đã private. Khi nghiệm thu VPN off, phân biệt access policy dự kiến với bypass không mong muốn.

### Tình huống I — IPv6 AAAA chọn đường ngoài VPN

**Bối cảnh:** Corporate resolver trả A private `10.80.12.45` và AAAA ULA `fd20:80::45`; VPN chỉ có IPv4 routes, laptop có IPv6 default qua ISP.

**Quan sát:** IPv4 test PASS, app chọn IPv6 và TCP/443 timeout; route IPv6 đến `fd20:80::45` không có VPN path hoặc bị blackhole. DNS A/AAAA đều đúng về record, nhưng IPv6 reachability sai.

**Kết luận:** **IPv6 tunnel routing/dual-stack policy mismatch**, không phải DNS A record sai. Đánh giá dual-stack design, không tắt IPv6 hay xóa AAAA công ty theo phỏng đoán.

### Tình huống J — DNS server ACL không nhận VPN address pool mới

**Bối cảnh:** VPN client upgrade phát dải client `10.201.0.0/16` thay vì `10.200.0.0/16`; DNS server corporate có ACL recursion theo source CIDR.

**Quan sát:** Network route/UDP53 tới `10.60.0.53` có request/reply, nhưng DNS trả `REFUSED` hoặc forwarder logs ghi unauthorized client; máy on-prem vẫn resolve PASS.

**Kết luận:** **Resolver access policy chưa cập nhật cho pool IP VPN mới**, không phải route/tunnel không có; sửa ACL theo CIDR chính xác và bảo đảm không mở recursion công khai.

## 25. Lab mô phỏng: DNS private trước, trong và sau VPN

Bài lab sử dụng **output giả định**, không yêu cầu thay DNS/VPN thật. Mạng mô phỏng:

~~~text
Client laptop:
  Wi-Fi: 192.168.1.24/24
  Wi-Fi gateway/DNS: 192.168.1.1

Corporate VPN khi bật:
  tun0: 10.200.4.22/32
  Corporate DNS: 10.60.0.53
  Split DNS routing-only domain: ~corp.example
  VPN routes: 10.60.0.0/16, 10.80.0.0/16

Private service:
  FQDN: portal.corp.example
  A record: 10.80.12.45, TTL=300
  HTTPS: TCP 443, TLS SNI=portal.corp.example

Public control:
  FQDN: www.example.org
  DNS view: public record (địa chỉ không quan trọng trong lab)

T0 VPN OFF:
  corp.example query trên home DNS -> NXDOMAIN
  www.example.org -> public A / hoạt động
  no VPN routes to 10.60.0.53 or 10.80.12.45

T1 VPN ON:
  resolved: tun0 DNS 10.60.0.53; domain ~corp.example
  portal.corp.example -> 10.80.12.45
  ip route get 10.60.0.53 -> tun0
  ip route get 10.80.12.45 -> tun0
  HTTPS /health -> 200

T2 VPN OFF:
  NRPT/resolved/adapter DNS restored to public design
  home DNS responds for public names
  corporate FQDN may still be cached for residual TTL

T3 VPN ON again:
  expected private DNS view and routes restored
~~~

### 25.1. Câu hỏi và đáp án nền tảng

**Câu 1.** Tại T1, điều gì chứng minh split DNS đang được áp cho suffix `corp.example`?

*Đáp án:* Resolver policy `~corp.example` trên tun0 và truy vấn mặc định `portal.corp.example` dùng corporate DNS `10.60.0.53`, nhận private A; khi cần có capture/query log xác nhận thực. Chỉ đọc danh sách DNS servers trên tun0 chưa đủ.

**Câu 2.** Nếu T1 `dig @10.60.0.53 portal.corp.example` PASS nhưng `resolvectl query` trả NXDOMAIN, giả thuyết mạnh nhất?

*Đáp án:* **Resolver selection/suffix routing, cache hoặc khác view**. Trước hết so `resolvectl status`, query logs, cache và source interface; corporate server có record nhưng OS/app có thể không dùng nó.

**Câu 3.** Nếu T1 default DNS trả `10.80.12.45` nhưng HTTPS timeout, nên đổi DNS không?

*Đáp án:* Không theo chứng cứ hiện tại. Kiểm route đến `10.80.12.45`, VPN ACL, firewall, TCP SYN/SYN-ACK, server listener, MTU, proxy và return path.

**Câu 4.** Vì sao route đến DNS IP `10.60.0.53` và đến portal IP `10.80.12.45` phải được xem riêng?

*Đáp án:* Một prefix VPN có thể được push nhưng prefix kia không. DNS query có thể PASS còn HTTPS đi Wi-Fi và fail.

**Câu 5.** T0 private name trả NXDOMAIN, có nhất thiết là sự cố không?

*Đáp án:* Không. Có thể **đúng private-only policy**, tránh lộ địa chỉ nội bộ cho client không dùng VPN.

**Câu 6.** T2 private A `10.80.12.45` còn xuất hiện trong cache có nghĩa tunnel vẫn hoạt động?

*Đáp án:* Không. Cache giữ record đến TTL/lifecycle; route tới IP private có thể đã được gỡ. Cần phân biệt **cache answer** và **live DNS query/route**.

**Câu 7.** T3 VPN Connected nhưng chỉ browser vẫn báo NXDOMAIN, OS resolver đã trả private A. Điều tra gì?

*Đáp án:* Browser DoH/secure DNS, browser cache, DNS prefetch, HTTP proxy/PAC và process-specific resolution, trước khi sửa DNS authoritative zone.

**Câu 8.** Khi VPN ngắt, public `www.example.org` cũng timeout, những dữ liệu nào cần thu?

*Đáp án:* Adapter DNS servers, NRPT/resolved/scutil policy, route đến resolver public/corporate, kill switch/firewall, DNS query capture và VPN client cleanup logs. Không ngay lập tức thêm `8.8.8.8`.

### 25.2. Câu hỏi nâng cao về DNS transport và route

**Câu 9.** Windows `Test-NetConnection 10.60.0.53 -Port 53` PASS chứng minh UDP DNS PASS?

*Đáp án:* Không. Lệnh kiểm **TCP/53**; phải dùng DNS query tương ứng/capture UDP hoặc resolver logs.

**Câu 10.** Nếu UDP DNS response có `TC=1` nhưng `dig +tcp` timeout, nguyên nhân nào đáng xét?

*Đáp án:* DNS TCP/53 bị firewall/route/ACL block, hoặc resolver TCP service lỗi; kiểm EDNS/MTU và logs, không kết luận record không tồn tại.

**Câu 11.** `resolvectl status` chỉ có `nameserver 127.0.0.53` trong `/etc/resolv.conf`. Đó là corporate resolver?

*Đáp án:* Không. `127.0.0.53` thường là systemd-resolved **local stub**, cần xem link DNS servers/domains thật bằng `resolvectl status`.

**Câu 12.** Với `~corp.example` và `~.` trên tun0, khác biệt chính là gì?

*Đáp án:* `~corp.example` route DNS cho domain/suffix cụ thể; `~.` là root route-only domain, có thể làm nhiều truy vấn tên khác đi link VPN nếu không có match cụ thể hơn, tùy policy.

**Câu 13.** Mac `cat /etc/resolv.conf` không thấy corporate DNS nhưng `scutil --dns` có supplemental resolver. Có thể gọi DNS VPN sai ngay không?

*Đáp án:* Không. macOS có **scoped/supplemental resolvers**; `/etc/resolv.conf` không phản ánh đầy đủ. Cần test system resolution và đúng interface.

**Câu 14.** Chỉ một hostname short `portal` lỗi, FQDN `portal.corp.example` PASS. Nên xem gì?

*Đáp án:* DNS search suffix, `ndots`, domain order, mDNS/LLMNR/hosts/NetBIOS và app resolver, không tự đổi authoritative A record.

**Câu 15.** Một FQDN trả A private đúng, AAAA ULA đúng nhưng app chọn IPv6 và timeout. Đây là DNS answer sai?

*Đáp án:* Chưa chắc. AAAA có thể đúng về mặt DNS; kiểm **IPv6 VPN route/policy/return path**, Happy Eyeballs và client address-family handling.

**Câu 16.** Trên Windows, DNS server thứ nhất của Wi-Fi có bị bắt buộc là resolver cho mọi hostname không?

*Đáp án:* Không. NRPT, interface/suffix policies, client cache, multihomed behavior và VPN/security agent có thể quyết định theo domain/context.

**Câu 17.** Query public DNS server trực tiếp cho `portal.corp.example` có phải cách đối chứng tốt trong môi trường corporate private-only?

*Đáp án:* Không nếu không được cho phép; có thể tạo **DNS leak**. Dùng corporate-approved lab/logs/policies để xác định split DNS.

**Câu 18.** Tại sao một HTTPS request qua HTTP proxy PASS khi VPN off không chứng minh laptop có private route?

*Đáp án:* TCP peer laptop là proxy; **proxy** có thể resolve và kết nối portal qua corporate network bằng đường riêng.

### 25.3. Câu hỏi tổng hợp

**Câu 19.** Corporate DNS trả `REFUSED` cho VPN clients mới trong dải `10.201.0.0/16`, nhưng on-prem vẫn PASS. Điều tra gì?

*Đáp án:* Resolver ACL/recursion policy theo **source VPN address pool**, VPN gateway SNAT, authentication và policy logs. `REFUSED` là response khác timeout.

**Câu 20.** DNS forwarder on-prem và cloud liên tục trả `SERVFAIL` khi hỏi private zone, packet đến nhau bình thường. Dữ kiện nào cần để chứng minh loop?

*Đáp án:* Conditional forwarding rules hai chiều, authoritative zone ownership, resolver query logs lặp, transaction patterns/TTL và timeout. Không tăng retry vô hạn.

**Câu 21.** Sau khi VPN bật, A record cũ trong JVM vẫn được ứng dụng sử dụng dù OS `resolvectl query` đúng. Kết luận?

*Đáp án:* Có thể là **application/runtime DNS cache** hoặc connection pooling, không phải resolver corporate sai; đọc TTL/cache/process lifecycle theo quyền.

**Câu 22.** Khi VPN kết nối lại, public names hoạt động nhưng private names chỉ từ một user profile lỗi. Điều tra đâu?

*Đáp án:* Per-user VPN profile, NRPT/GPO/MDM scope, app proxy/DoH/cache, identity/per-app policy; so cùng máy với user profile được phép và log tương ứng.

**Câu 23.** Corporate DNS trả private IP nhưng lệnh `curl` dùng `HTTPS_PROXY`. `curl -w remote_ip` trả IP proxy. Bạn có thể suy gì?

*Đáp án:* Client kết nối **proxy**. Chưa biết origin DNS/path phía proxy; thu proxy logs và actual request correlation.

**Câu 24.** Vì sao kết quả `ping portal.corp.example` “Request timed out” không chứng minh DNS VPN hỏng?

*Đáp án:* Nếu hostname đã resolve ra IP, DNS có thể tốt; ICMP echo có thể bị chặn, route/firewall/server có thể không trả, hoặc ping chọn IPv6 family không reachable.

**Câu 25.** Sau khi chỉnh split DNS routing, positive test PASS nhưng private hostname vẫn được hỏi public DNS song song. Có hoàn thành không?

*Đáp án:* Chưa. Phải kiểm **negative security test**: corporate domains chỉ tới trusted DNS theo chính sách, không leak/fail-open; đồng thời public DNS và IPv4/IPv6 hoạt động như thiết kế.

**Câu 26.** Khi nào mới được thay DNS, VPN routes hoặc firewall production?

*Đáp án:* Khi đã xác định ranh giới bằng config/query/route/log cùng thời điểm, có owner, change approval, backup/rollback và ma trận positive/negative tests; không chỉ dựa một `nslookup` hoặc browser error.

## 26. Các sai lầm phổ biến khi chẩn đoán DNS VPN

| Suy luận sai | Vì sao không đủ | Bằng chứng thay thế |
| --- | --- | --- |
| VPN báo Connected nghĩa DNS nội bộ chắc chắn hoạt động | Tunnel/session ≠ resolver policy/reachability | DNS policy + route tới DNS IP + query/reply |
| `dig @corp-DNS` PASS ⇒ OS DNS đúng | Chỉ kiểm **một server**, không kiểm resolver selection | OS lookup + policy + packet path |
| `nslookup` FAIL ⇒ server nội bộ down | Có thể query sai server, cache/suffix, ACL | Chỉ định đúng server khi được phép + route/log |
| DNS A private đúng ⇒ HTTP phải chạy | Route đến service IP/firewall/TLS/app độc lập | TCP handshake + TLS verify + HTTP |
| Wi-Fi adapter DNS #1 luôn thắng VPN DNS | NRPT/scoped/suffix policies phức tạp | Effective policy/actual DNS packets |
| Public DNS fallback luôn là cách sửa an toàn | Có thể rò rỉ private FQDN và bypass security | Split DNS chính xác, fail closed |
| NXDOMAIN khi VPN off luôn là lỗi | Có thể đúng private-only policy | Expected access/security matrix |
| A record còn sau disconnect ⇒ VPN vẫn hoạt động | Cache/TTL còn đến khi expire | Route/link state + live packet |
| Clear DNS cache là sửa nguyên nhân | Thay state tạm, mất chứng cứ | Cache/TTL và root cause ở policy/forwarder |
| TCP/53 PASS nghĩa UDP/53 cũng PASS | Transport khác | DNS UDP probe/log và TCP fallback test |
| Traceroute VPN không đầy hop nghĩa DNS lỗi | Tunnel/firewall có thể không trả ICMP | Route tables + traffic counters + resolver logs |
| Browser lỗi nên hệ điều hành DNS lỗi | Browser có DoH/cache/proxy | Browser policy/netlog + OS DNS results |
| Đổi hosts file giúp sửa DNS triệt để | Chỉ override 1 máy, có thể sai TLS/TTL và bảo mật | Source authoritative record/forwarding |
| Full tunnel chắc chắn không DNS leak | App DoH/secure DNS hoặc endpoint agent có thể khác | Actual DNS/proxy flow và security policy |
| Một DNS server khỏe nghĩa cả resolver pool khỏe | Nhiều IP/servers/AZ, chọn khác theo client | Thử các servers được phép, query logs |





## 27. Cây quyết định DNS khi VPN kết nối hoặc ngắt

~~~mermaid
flowchart TD
    A["App không truy cập được hostname"] --> B["Ghi VPN state, UTC, source process, FQDN, query type"]
    B --> C{"Ứng dụng dùng OS DNS<br/>hay proxy/DoH/custom resolver?"}
    C -->|"Proxy / DoH / custom"| D["Kiểm actual resolving actor và chính sách"]
    C -->|"OS DNS"| E["Thu NRPT / resolved / scutil và DNS server/interface"]
    D --> F{"DNS answer đúng private/public view?"}
    E --> F
    F -->|"NXDOMAIN / NODATA"| G["Kiểm suffix, authoritative zone, negative cache, resolver view"]
    F -->|"SERVFAIL / REFUSED"| H["Forwarding/DNSSEC, resolver ACL, client pool"]
    F -->|"Timeout"| I["Route tới DNS server, UDP/TCP53, tunnel, firewall, capture"]
    F -->|"IP khác kỳ vọng"| J["Split view, CNAME/AAAA, DoH/proxy, cache/TTL"]
    F -->|"IP đúng"| K{"Route tới service IP<br/>đúng VPN path?"}
    K -->|"Không"| L["VPN route/prefix, PBR, IPv6, CIDR overlap, ACL"]
    K -->|"Có"| M{"TCP/TLS/HTTP outcome?"}
    M -->|"TCP lỗi"| N["Firewall, VPN data path, server/return route, MTU"]
    M -->|"TLS lỗi"| O["SNI/SAN/CA, clock, proxy inspection"]
    M -->|"HTTP lỗi"| P["App/auth/upstream status và request ID"]
    M -->|"PASS"| Q["Nghiệm thu T0/T1/T2/T3 và negative tests"]
    G --> R["Ghép query logs + route/flow evidence"]
    H --> R
    I --> R
    J --> R
    L --> R
    N --> R
    O --> R
    P --> R
    R --> S["Chỉ thay đổi scope hẹp, có owner và rollback"]
    S --> Q
~~~

**Luôn hỏi: “Query thật đã được gửi tới DNS server nào?”** Nếu chưa biết, sửa A record, route hoặc xóa DNS cache đều có thể không tác động tới query của ứng dụng.

### 27.1. Ranh giới quyết định của từng công cụ

| Công cụ/nguồn | Có thể chứng minh | Không tự chứng minh |
| --- | --- | --- |
| `Get-DnsClientServerAddress` | DNS servers gán theo Windows interface | App thực dùng một server trong đó |
| `Get-DnsClientNrptPolicy` | NRPT rules đang được báo | DNS query đã đi qua VPN |
| `resolvectl status` | systemd-resolved DNS servers/domains theo link | Browser DoH/proxy dùng nó |
| `scutil --dns` | macOS resolver scopes/supplemental domains | Một DNS packet đến đúng server |
| `dig @resolver` | Resolver được hỏi trả answer/RCODE | OS/app mặc định chọn resolver đó |
| `ip route get DNS-IP` | Route lookup trong namespace/context hiện tại | Remote VPN gateway/firewall chắc chắn allow |
| `Test-NetConnection DNS-IP -Port 53` | TCP/53 connect có thể hoàn thành | UDP/53 hoặc private record tồn tại |
| `tcpdump` | Packet xuất hiện ở interface/filter/time window đã chọn | Không thấy packet = packet chưa hề được gửi |
| VPN/DNS logs | Một transaction hoặc rule theo log scope | HTTP app request đã thành công |
| `curl https://FQDN` | HTTP outcome theo client/proxy settings | Direct private path khi app dùng proxy |

### 27.2. Cách viết kết luận có giới hạn

- “Corporate DNS `10.60.0.53` trả `10.80.12.45` **khi hỏi trực tiếp qua VPN**”: chưa chứng minh OS đã chọn server này.
- “OS query tại T1 đi qua tun0, nhận private A trong capture cùng transaction”: bằng chứng mạnh cho DNS path, chưa chứng minh HTTPS path.
- “Route đến service IP chọn tun0, TCP SYN/SYN-ACK/ACK được ghi”: hỗ trợ transport, chưa chứng minh TLS/HTTP.
- “TLS verify và HTTP 200 từ đúng identity”: chứng minh operation đã thử, không chứng minh tất cả users/regions/IPv6.
- “T2 private name fail closed, public names hoạt động”: phù hợp thiết kế khi policy yêu cầu như vậy.

## 28. Runbook thực địa 16 bước

1. **Chốt triệu chứng:** process/app, private FQDN, record type A/AAAA, URL/port, timestamp UTC, DNS/TCP/TLS/HTTP error và request ID.
2. **Phân loại VPN:** client/vendor/profile/version, split/full tunnel, per-app/ZTNA, DNS security/kill switch, Wi-Fi/LAN/cellular, dual-stack.
3. **Thu trạng thái T0/T1/T2/T3** từ logs hoặc lab có phép; không tự ngắt VPN production để kiểm chứng.
4. **Thu interface/resolver config:** Windows DNS servers/suffix/NRPT, Linux resolvectl/NetworkManager, macOS scutil và app-specific proxy/DoH.
5. **Xác định resolving actor:** OS resolver, DoH của browser, runtime cache, HTTP proxy, container/WSL2/CoreDNS; không mặc định nslookup đại diện ứng dụng.
6. **Kiểm private FQDN:** A/AAAA/CNAME, TTL, RCODE, public/private answer; so với record corporate authoritative và expected split view.
7. **Kiểm public control hostname:** cùng source/time, phân biệt lỗi DNS chung với lỗi riêng suffix nội bộ; dùng tên test hợp lệ.
8. **Nếu DNS lỗi:** route/ACL tới resolver, UDP/TCP53 hoặc DoH/DoT, server ACL, forwarder/suffix, DNSSEC, cache/negative TTL.
9. **Nếu DNS trả IP đúng:** route lookup tới **service IP**, VPN prefix, source/PBR, IPv4/IPv6, CIDR overlap.
10. **Kiểm TCP đúng flow:** SYN/SYN-ACK/RST/timeout, VPN gateway/firewall, NAT/return path; không chỉ ping.
11. **Kiểm TLS/HTTP:** giữ hostname/SNI và verify; đọc app/proxy/gateway HTTP status và request ID, loại trừ lỗi sau DNS.
12. **Thu chứng cứ đồng bộ thời gian:** DNS queries/capture đúng interface, VPN client/gateway logs, forwarder/resolver logs, host security events.
13. **Đánh giá transition:** policy sạch sau disconnect, cache, DNS leak protection, public DNS phục hồi, ZTNA exceptions có chủ đích.
14. **Khoanh nguyên nhân:** nêu boundary **đầu tiên** khác expected, mức chắc chắn và các giả thuyết chưa kiểm.
15. **Đề xuất sửa tối thiểu:** VPN DNS suffix/NRPT, route tới DNS/service IP, resolver ACL/forwarding, cache policy hoặc app proxy; change approval và rollback.
16. **Nghiệm thu:** same process/FQDN T1/T2/T3, A/AAAA, DNS flow, TCP/TLS/HTTP, public control, negative leak/fail-open tests và theo dõi.

### 28.1. Checklist trước khi thay cấu hình

~~~text
App thực dùng OS DNS, DoH hay proxy?
Actual DNS server và interface ở T1 đã xác nhận?
Corporate DNS trả record đúng qua trusted path?
VPN pushed suffix/domain match FQDN?
Route tới DNS IP và UDP/TCP53 query/reply có đúng tunnel?
Route riêng tới private service IP có đúng tunnel?
Có IPv6/AAAA, search suffix, PBR hoặc CIDR overlap tác động?
Có browser/JVM/system negative cache hoặc TCP connection pool?
T2 failure nào là expected security posture, failure nào là cleanup bug?
Có DNS leak/public fallback trái policy?
Thay đổi ảnh hưởng những users/profiles/regions/tenants nào?
Có owner, baseline, change approval, rollback, negative tests?
~~~

### 28.2. Thứ tự ưu tiên chứng cứ

1. **Actual app error** tại DNS/TCP/TLS/HTTP phase, đúng request/time.
2. **Effective resolver policy** của user/process/interface.
3. **Live query/response** đúng server, interface và time window.
4. **Route/ACL** tới corporate DNS IP và destination private service IP.
5. **Authoritative/forwarder/VPN gateway logs** và endpoint security telemetry.
6. **Controlled differential test** giữa T0/T1/T2/T3.

Một kết luận đáng tin phải khớp các điểm liên quan, **không nhất thiết có packet capture mọi nơi**. Nếu không có quyền capture, ghi rõ giới hạn bằng chứng và nhờ đội DNS/network lấy telemetry đã được phép.

## 29. Biện pháp xử lý an toàn và nghiệm thu bảo mật

Những lựa chọn dưới đây là **nhóm thay đổi thiết kế**, không phải lệnh cần thực thi ngay trên production:

| Nguyên nhân đã có bằng chứng | Biện pháp xem xét sau phê duyệt | Nghiệm thu |
| --- | --- | --- |
| VPN không push suffix routing private | Sửa VPN profile/NRPT/route-only domain đúng domain | OS query trusted corporate DNS, không leak Wi-Fi |
| Corporate resolver trả REFUSED cho VPN pool mới | Sửa recursion ACL theo VPN assigned pool/subnet | Pool hợp lệ NOERROR, nguồn trái phép vẫn denied |
| VPN route tới corporate DNS bị thiếu | Sửa prefix/route policy đến DNS IP | UDP/TCP53 query/reply qua tunnel |
| DNS đúng nhưng service private route thiếu | Sửa route/allowed prefixes theo thiết kế | TCP/TLS/HTTP đi đúng đường, public route không bị phá |
| DNS forwarder loop/SERVFAIL | Sửa conditional forwarding và authoritative zone ownership | Query không còn loop, SERVFAIL giảm, zones khác vẫn tốt |
| Public DNS được chọn cho internal suffix | Sửa NRPT/resolved/scutil/browser DoH managed policy | Private FQDN không đi public resolver |
| T2 còn VPN DNS/route stale | Sửa VPN client cleanup/profile lifecycle | Public DNS phục hồi sau disconnect |
| Negative cache quá lâu sau VPN transition | Thiết kế cache invalidation/TTL theo owner, có giới hạn | Reconnect đúng sau propagation, không gây DNS storm |
| App qua HTTP proxy với DNS view sai | Sửa proxy DNS/egress policy hoặc exception được phép | Actual app peer và origin resolution đúng |
| Chỉ AAAA route lỗi | Hoàn thiện IPv6 VPN routing/ACL hoặc DNS design | A/AAAA và IPv4/IPv6 đúng theo supported topology |

### 29.1. Positive tests

- **VPN ON:** private FQDN qua corporate resolver hợp lệ, nhận đúng A/AAAA/CNAME, không phát query qua public resolver trái policy.
- Route đến **DNS server** và **service IP** chọn đúng tunnel/next hop; UDP/TCP DNS và TCP/TLS/HTTP app PASS.
- Public control names hoạt động theo full/split-tunnel DNS design, không gây captive portal/resolver loops.
- **VPN OFF:** DNS public phục hồi theo chính sách; các service private-only không bị truy cập ngoài VPN trừ approved ZTNA/proxy path.
- **VPN reconnect:** DNS policy/routes tái lập, app không dùng cache/connection pool sai ngoài TTL/expected behavior.
- Trường hợp HA: các DNS servers/VPN gateways/source device cohorts/OS variants hợp lệ đều được quan sát, không chỉ một laptop PASS.

### 29.2. Negative security tests

- Internal FQDN **không bị gửi public resolver/DoH** ngoài quy định; sử dụng trusted DNS telemetry hoặc lab được cấp phép, không cố tình query ra public.
- Khi VPN OFF, private-only services **không được truy cập trực tiếp**; exceptions qua proxy/ZTNA cần có policy và audit.
- User/device không được cấp quyền **không được dùng corporate DNS recursion/private zone** ngoài phạm vi.
- Khi corporate resolver unavailable, policy phải **fail closed** đối với suffix yêu cầu bảo vệ, không fallback public nếu bị cấm.
- Không tắt kill switch, endpoint security, TLS verification hay VPN access controls trong lúc chẩn đoán.

### 29.3. Backup, rollback và giám sát

1. Xác định nguồn cấu hình: VPN profile, GPO/MDM, per-link DNS, DNS forwarder, cloud private zone/Resolver rules, host security policy.
2. Chụp baseline cấu hình effective và monitoring theo đúng quyền; xác định owners và blast radius theo OS/profiles/sites.
3. Ghi tiêu chí rollback: public DNS timeouts tăng, internal name leak, SERVFAIL/NXDOMAIN ngoài kỳ vọng, resolver QPS quá tải, reconnect thất bại.
4. Sau thay đổi, theo dõi DNS latency/RCODE distribution, VPN connection/reconnect error, TCP/TLS/HTTP SLO, packet/flow security telemetry.
5. Đối chiếu với nhóm máy unaffected; không để tỷ lệ success chung che nhóm IPv6, Windows/macOS hoặc remote-site bị lỗi.

## 30. Mẫu biên bản sự cố DNS VPN

~~~text
Incident ID, owner, UTC window, timezone/clock offset:
Client OS/version, VPN vendor/client/version/profile:
Source device/user/process identity (redacted), hostname FQDN:
Wi-Fi/LAN/cellular interface, local address/gateway, VPN interface/IP:
VPN T0/T1/T2/T3 states and connect/disconnect timestamps:
DNS servers per interface, search suffix and domain-routing/NRPT policy:
Windows Get-DnsClientNrptPolicy / Linux resolvectl / macOS scutil:
DNS resolving actor: OS, browser DoH, SDK, HTTP proxy, container/WSL2:
DNS query A/AAAA/CNAME, default resolver result/RCODE/TTL:
Explicit authorized corporate resolver result/RCODE/TTL:
DNS authoritative/private view, forwarder, conditional zone:
Negative/positive caches and connection pooling context:
DNS query source IP:port, server IP:port, UDP/TCP/DoH/DoT transport:
Route to DNS IP and route to service IP, IPv4/IPv6:
VPN gateway/policy ACL/forwarder logs, source address after NAT:
Packet capture interface/filter/snaplen/time/packet drops (if allowed):
Evidence of DNS leak or fail-closed handling after disconnect:
Application proxy/PAC/SOCKS/HTTPS_PROXY/NO_PROXY actual peer:
TCP SYN/SYN-ACK/RST, TLS validation/SNI, HTTP status/request ID:
Hypotheses supported/refuted, evidence gaps and confidence:
First failure boundary, root cause and contributing factors:
Minimum change proposal, owner, affected users/sites/security impact:
Change approval, baseline/backup, rollback plan:
T0/T1/T2/T3 positive tests, negative security tests, monitoring:
~~~

### 30.1. Ví dụ kết luận dựa trên chứng cứ

> **Triệu chứng:** Laptop Linux dùng VPN `tun0` không mở được `https://portal.corp.example` sau khi kết nối; trình duyệt báo không tìm thấy tên, trong khi máy văn phòng truy cập bình thường.
>
> **Bằng chứng DNS:** Corporate resolver `10.60.0.53` trả `A=10.80.12.45` khi hỏi trực tiếp qua tunnel; source route đến resolver chọn `tun0`. `resolvectl status` cho thấy tun0 có DNS `10.60.0.53` nhưng **không có `~corp.example`**; mặc định OS gửi query tới Wi-Fi DNS `192.168.1.1` và nhận NXDOMAIN. DNS resolver/packet logs cùng thời điểm xác nhận query path.
>
> **Bằng chứng route:** Route tới private service `10.80.12.45` đã chọn tun0. Chưa có phép thử HTTP thành công từ ứng dụng vì OS lookup mặc định chưa trả IP đúng; không có bằng chứng backend service lỗi.
>
> **Kết luận:** **Thiếu DNS route-only domain của VPN profile** khiến corporate FQDN bị hỏi qua local resolver; private authoritative record và tunnel route tới DNS server có bằng chứng hoạt động. Đây còn có thể là **DNS leak** theo enterprise policy.
>
> **Hướng xử lý:** VPN/profile team cấu hình suffix `corp.example` tới DNS tin cậy cho đúng client cohort qua change approval; giữ security policy và không thêm public fallback. Nghiệm thu OS query, DNS leak negative test, TCP/TLS/HTTP, public control và VPN disconnect/reconnect cleanup.

## 31. Ghi nhớ

**DNS khi VPN kết nối/ngắt là bài toán chọn đúng resolver trong đúng trạng thái, không chỉ “máy có DNS server nào”.** Split tunneling quyết định IP routes; split DNS/NRPT/`systemd-resolved`/macOS scoped resolvers quyết định hostname hỏi server nào; split-horizon/conditional forwarding quyết định private hay public answer. **DoH/proxy, caches nhiều lớp và IPv6** khiến ứng dụng có thể khác kết quả `dig` hoặc `nslookup`.

Trình tự chẩn đoán hiệu quả: **chốt T0/T1/T2/T3 và actual app resolver → đọc DNS servers/suffix/NRPT/link policies → so default lookup với trusted corporate resolver → đối chiếu RCODE/A/AAAA/CNAME/TTL → kiểm route, UDP/TCP53 tới DNS server → kiểm route riêng đến service IP → xác minh TCP/TLS/HTTP/proxy path → thu logs/capture đúng chặng → xác định ranh giới đầu tiên lệch thiết kế → sửa tối thiểu có phê duyệt/rollback → nghiệm thu truy cập hợp lệ lẫn việc không rò rỉ DNS khi VPN off**. Không “sửa nhanh” bằng public DNS, xóa cache hàng loạt, tắt kill switch hay nới firewall theo phỏng đoán.
