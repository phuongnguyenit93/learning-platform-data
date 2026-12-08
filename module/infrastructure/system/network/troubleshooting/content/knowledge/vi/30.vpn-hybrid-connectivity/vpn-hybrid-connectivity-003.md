# Nhận diện subnet chồng lấn giữa mạng nhà, doanh nghiệp và đám mây

Một kỹ sư làm việc từ nhà kết nối VPN thành công: client hiển thị `Connected`, phiên IKE/IPsec hoặc SSL VPN đang hoạt động, ứng dụng ở `10.40.10.20` vẫn truy cập được. Nhưng người đó không thể mở dịch vụ quản trị cloud tại `192.168.1.50`; khi bắt gói, máy lại phát ARP hỏi “ai giữ `192.168.1.50`?” trên Wi-Fi nhà. Cùng lúc, đồng nghiệp dùng mạng di động truy cập dịch vụ ấy bình thường. Có thể đây không phải lỗi TLS, firewall hay cloud instance: **mạng tại nhà và mạng đích cùng dùng `192.168.1.0/24`**, khiến hệ điều hành coi IP đích là host **nằm ngay trên LAN nhà**, không gửi packet vào VPN.

Bài thuộc chương **VPN và kết nối lai** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn tư duy xác định triệu chứng, so sánh nguồn/đích và dùng bảng route, DNS, VPN status, packet capture, log gateway và cloud route tables để **chứng minh có hay không subnet chồng lấn**. Từ đó chọn biện pháp thiết kế phù hợp, không thử thay route, tắt firewall, xóa IPsec Security Association hay đổi dải IP theo phỏng đoán.

> **Quy ước:** Các IP/private CIDR `192.168.1.0/24`, `10.40.0.0/16`, `10.40.20.0/24` và `172.20.5.0/24` là ví dụ. `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` chỉ dùng cho tài liệu, không phải public IP thật để kiểm. Lệnh quan sát trong bài áp dụng **chỉ ở thiết bị, VPN profile, cloud account, tenant, router và subnet được cấp quyền**. Đối với production, thay route, NAT, BGP advertisements, VPN split-tunnel policy hay firewall là thay đổi mạng ảnh hưởng nhiều người; chỉ thực hiện theo owner/phê duyệt và có rollback.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Tính và so sánh hai khối **CIDR IPv4/IPv6**, phân biệt trùng hoàn toàn, chồng một phần, bao hàm, không chồng và **trùng địa chỉ host**.
2. Giải thích tại sao một đích thuộc subnet “on-link” của Wi-Fi nhà có thể bị **ARP/Neighbor Discovery cục bộ** dù VPN đã lên.
3. Đọc **longest-prefix match**, route metric, interface metric, policy routing/VRF, route tables và VPN-pushed routes mà không nhầm đường đang có với đường đã dùng.
4. Tách **DNS resolution**, **route selection**, **IPsec traffic selectors**, **Security Association**, **BGP route advertisement**, **tunnel dataplane** và **TCP/TLS/HTTP** thành các phép kiểm độc lập.
5. So sánh **remote-access VPN**, **site-to-site IPsec**, **route-based VPN**, **policy-based VPN**, SD-WAN/hybrid và cloud peering/transit trong các trường hợp overlap.
6. Thu bằng chứng chỉ đọc trên **Windows, Linux, macOS, VPN gateways, cloud routing/firewall** để xác nhận packet rời interface nào.
7. Phân biệt overlap với DNS sai, split tunnel không push route, route missing, NAT không đúng, ACL/SG, tunnel down, MTU/MSS và asymmetric return path.
8. Đọc các cơ chế tránh hoặc xử lý overlap: **renumber, address planning, deterministic source/destination NAT, proxy/bastion, private service access, phân đoạn network và chuyển sang IPv6 có quy hoạch**.
9. Diễn đạt root cause có bằng chứng, rủi ro của các “fix” tạm, kế hoạch hậu kiểm cả **đường được phép và đường không được phép**.

## 2. Mô hình ba miền địa chỉ: nhà, công ty, cloud

### 2.1. Topology minh họa

```text
 Laptop từ nhà
 LAN Wi-Fi: 192.168.1.0/24
 Laptop IP: 192.168.1.23/24
 Home gateway: 192.168.1.1
        |
        | Internet -> VPN encrypted transport
        v
   Corporate VPN gateway
   Corp network: 10.40.0.0/16
   App: 10.40.10.20
        |
   Site-to-site VPN / cloud transit
        v
 Cloud VPC/VNet:
   App subnet: 192.168.1.0/24
   Admin service: 192.168.1.50
```

`192.168.1.50` nằm trong **hai miền mạng khác nhau**: một host ở LAN nhà (có thể tồn tại hoặc không) và một dịch vụ trong cloud. Nếu hai miền không có địa chỉ/tên phân biệt hoặc cơ chế dịch tách biệt, máy chỉ nhìn thấy cùng một đích IP; **IP không tự mang nhãn “ở nhà” hay “ở cloud”**.

### 2.2. Phải xác định tên miền định tuyến

| Miền | Prefix minh họa | Gateway/router | Mục đích |
|---|---|---|---|
| LAN tại nhà | `192.168.1.0/24` | `192.168.1.1` | Wi-Fi cục bộ, printer, thiết bị gia đình |
| Enterprise | `10.40.0.0/16` | VPN hub/company routers | Ứng dụng và hệ thống nội bộ |
| Cloud app subnet | `192.168.1.0/24` | Cloud VPC/VNet router | Workload phía cloud |
| VPN tunnel interface | IP/route do client/gateway quản lý | Tun/TAP/VTI/utun | Đưa traffic tới mạng doanh nghiệp |
| Internet WAN | Public IP/ISP/CGNAT | Home router / ISP | Chở gói VPN *outer*, không tự route private cloud subnet |

**Cùng dải địa chỉ** không đồng nghĩa mọi nơi đã nối chung L2. Hai subnet `192.168.1.0/24` ở nhà và cloud có thể là **hai broadcast domains độc lập**; vấn đề phát sinh khi định tuyến/đánh địa chỉ cố ghép hai miền ấy thành một đường kết nối mà không đủ phân biệt.

## 3. Kiến thức nền CIDR: xác định overlap bằng phép so sánh chính xác

### 3.1. Prefix/mask và tập địa chỉ

CIDR `A.B.C.D/n` biểu diễn các bit đầu cố định và một tập địa chỉ. Với IPv4, mask `/24` tương ứng `255.255.255.0` (256 địa chỉ), `/16` tương ứng `255.255.0.0` (65.536 địa chỉ). Địa chỉ đầu là network address; địa chỉ cuối là broadcast theo mô hình subnet IPv4 thông thường; **cloud thường dành thêm một số địa chỉ riêng**, nên không suy số host dùng được chỉ từ công thức 2^(32-n)-2 trong mọi nền tảng.

```text
192.168.1.0/24:
  Network:    192.168.1.0
  Mask:       255.255.255.0
  Range:      192.168.1.0 .. 192.168.1.255

192.168.0.0/16:
  Network:    192.168.0.0
  Mask:       255.255.0.0
  Range:      192.168.0.0 .. 192.168.255.255

10.40.20.0/24:
  Range:      10.40.20.0 .. 10.40.20.255
```

Hai prefixes IPv4 **overlap khi giao của hai tập địa chỉ không rỗng**. Một cách kiểm tổng quát: chuẩn hóa địa chỉ network theo prefix, rồi xét một network có nằm trong mạng kia hay không. Với CIDR hợp lệ, hai mạng có giao không rỗng thì một mạng được chứa trong mạng kia.

### 3.2. Bảng phân loại overlap

| Mạng A | Mạng B | Quan hệ | Hệ quả nếu cần kết nối |
|---|---|---|---|
| `192.168.1.0/24` | `192.168.1.0/24` | **Trùng toàn bộ** | Không thể phân biệt đích chỉ bằng địa chỉ IP trong cùng bảng route |
| `192.168.0.0/16` | `192.168.1.0/24` | **B bao trong A** | Route /24 có thể thắng /16 cho đích B, nhưng có thể “chiếm” host cục bộ thật |
| `10.40.0.0/16` | `10.40.20.0/24` | **B bao trong A** | Phải biết `10.40.20.0/24` thuộc doanh nghiệp hay cloud |
| `192.168.1.0/24` | `192.168.2.0/24` | **Không overlap** | Vẫn phải có route/firewall đúng; không overlap không có nghĩa truy cập được |
| `10.40.0.0/16` | `10.41.0.0/16` | **Không overlap** | Có thể ghép bằng VPN/transit nếu các điều kiện khác đúng |
| `172.16.0.0/12` | `172.20.5.0/24` | **B bao trong A** | Dải private `172.16.0.0–172.31.255.255` rộng hơn nhiều người tưởng |

**Dải địa chỉ riêng IPv4 (RFC 1918):** `10.0.0.0/8`, `172.16.0.0/12` và `192.168.0.0/16`. Không phải toàn bộ `172.0.0.0/8` là private. `100.64.0.0/10` là Shared Address Space (RFC 6598) thường gặp trong CGNAT/overlay, **không phải RFC1918**, nhưng vẫn có thể chồng dải cấp cho tunnel. `169.254.0.0/16` là link-local, không dùng như một subnet doanh nghiệp có thể route bình thường.

### 3.3. Ví dụ IPv6

Một số tổ chức dùng **ULA IPv6** trong `fc00::/7` (thực tế prefix local thường bắt đầu `fd..` và được sinh theo quy hoạch). Hai site **vẫn có thể overlap** nếu tái dùng cùng ULA prefix; IPv6 không tự miễn lỗi trùng dải. Dải `2001:db8::/32` chỉ cho tài liệu. Với IPv6, client lựa chọn giữa A/AAAA, route IPv6, Neighbor Discovery, VPN support và firewall phải được phân tích riêng; một test IPv4 tốt không chứng minh IPv6 qua VPN tốt.

### 3.4. “Hai hosts dùng cùng IP” khác “hai networks có phần giao”

- **Network overlap**: địa chỉ đích có thể có hai vị trí hợp lệ vì hai prefixes giao nhau.
- **Duplicate host IP**: hai interfaces trên **cùng L2/broadcast domain** dùng cùng IPv4 hoặc IPv6 (ARP/ND/DAD xung đột). Hai site độc lập có cùng host IP **không gây ARP conflict xuyên Internet** nếu không bridge L2; vấn đề nằm ở việc chọn route/translation khi cần kết nối chúng.
- **NAT alias**: cố ý cấp một địa chỉ **không overlap** ở phía người dùng để đại diện cho server thật phía đối tác; cần mapping bền vững, return path và DNS phù hợp.

## 4. Vì sao địa chỉ chồng lấn khiến gói không vào VPN?

### 4.1. Connected route của Wi-Fi nhà

Giả sử laptop nhận `192.168.1.23/24` từ DHCP. OS tự có một route dạng:

```text
Destination        Next hop/Interface
192.168.1.0/24     directly connected, Wi-Fi
0.0.0.0/0          192.168.1.1, Wi-Fi
10.40.0.0/16       VPN tunnel (pushed route)
```

Nếu DNS của `admin.cloud.internal` trả `192.168.1.50`, hệ điều hành chọn route `192.168.1.0/24`, thấy đích **on-link** và thực hiện ARP trên Wi-Fi (IPv4) hoặc Neighbor Discovery trên L2 IPv6. VPN đang Connected không khiến mọi packet vào tunnel.

### 4.2. Nhìn packet ở đâu để chứng minh?

```text
Laptop app:
  connect 192.168.1.50:443
         |
Routing lookup:
  matching 192.168.1.0/24 via Wi-Fi
         |
ARP who-has 192.168.1.50 on home LAN
         |
If no home host at .50: ARP unanswered -> TCP never reaches cloud

Other app:
  connect 10.40.10.20:443
         |
Routing lookup:
  matching 10.40.0.0/16 via VPN
         |
Encrypted tunnel egress -> corporate route
```

Nếu **LAN nhà có thật một thiết bị `192.168.1.50`**, client có thể kết nối nhầm host ấy. Đây là rủi ro bảo mật, không chỉ timeout: gửi credentials, HTTP Host/SNI hoặc dữ liệu nhạy cảm tới đích cục bộ sai. Phép thử phải dùng endpoint an toàn, không dùng tài khoản thực để “xem đang tới ai”.

### 4.3. Vì sao route `0.0.0.0/0` qua VPN có thể vẫn không cứu?

Trong **full tunnel**, VPN có thể đặt default route `0.0.0.0/0` về tunnel hoặc hai tuyến `0.0.0.0/1` và `128.0.0.0/1`. Route on-link `192.168.1.0/24` **cụ thể hơn** default route, nên thường vẫn thắng cho `192.168.1.50`, trừ khi VPN thêm route cụ thể, can thiệp policy routing hoặc endpoint security có cơ chế ép traffic khác. Không kết luận “full tunnel thì toàn bộ IP đều đi tunnel” nếu chưa kiểm route thực.

## 5. Longest-prefix match, metric, source và policy routing

### 5.1. Độ dài prefix thường được xét trước metric

Một host có route:

```text
192.168.0.0/16   via VPN
192.168.1.0/24   on-link Wi-Fi
0.0.0.0/0        via home router
```

Với đích `192.168.1.50`, route `/24` (Wi-Fi) **cụ thể hơn** `/16` (VPN), ngay cả khi route /16 có metric thấp hơn. Khi nhiều routes **cùng prefix** match, metric/priority, source, policy table và OS/network manager mới thường được dùng để phân định; không khẳng định metric là toàn bộ thuật toán.

### 5.2. Hai route cùng prefix vẫn chưa giải quyết hai đích cùng IP

Nếu VPN thêm `192.168.1.0/24 via tun0` và Wi-Fi đã có `192.168.1.0/24 on-link`, một route có thể được chọn theo metric/policy. Nhưng lựa chọn chỉ dẫn **toàn bộ traffic đến /24 qua một phía**. Nếu thực sự có cả printer nhà `192.168.1.50` và server cloud `192.168.1.50`, một bảng route đơn giản không thể làm cả hai địa chỉ cùng truy cập được chỉ bằng prefix đích. Cần **địa chỉ phân biệt, NAT, application-level proxy, VRF/namespaces với policy rõ ràng** hoặc đổi dải IP.

### 5.3. Host route /32: phép thử có thể gây nhiễu

Tuyến `192.168.1.50/32 via VPN` cụ thể hơn /24 và có thể ép **một IP đích** qua tunnel nếu thiết bị/gateway hỗ trợ và policy cho phép. Nhưng nó **chiếm IP đó** từ LAN nhà, không tạo khả năng gọi hai host khác nhau có cùng .50. Nó có thể gây mất printer, vòng lặp route, sai return path hoặc bỏ qua cấu hình an ninh. **Không chạy lệnh thêm route production** để “xác nhận” khi chưa có chủ sở hữu/rollback; ưu tiên `route get`, `ip route get` và capture ở chế độ quan sát.

### 5.4. Những yếu tố vượt ngoài routing table mặc định

- **Policy-based routing:** Linux `ip rule` và nhiều route tables, fwmark, source-based rules; VPN client hoặc endpoint security có thể chọn table khác.
- **VRF/network namespaces:** từng ứng dụng/container có bảng route riêng; test trên laptop host không đại diện cho container/VM trong máy.
- **Interface binding:** app/proxy có thể bind source address/interface hoặc dùng socket options làm thay đổi lookup.
- **VPN TUN/TAP, WFP/filter driver, per-app VPN:** packet có thể bị chuyển bởi policy ngoài route table thông thường; phải kiểm công cụ/implementation.
- **Local/on-link routes và neighbor cache:** một lookup kết luận on-link cần đối chiếu ARP/ND thực; proxy ARP hoặc L2 bridging có thể thay hành vi.
- **Route priority ở cloud:** không ép quy tắc lựa chọn đường của AWS, Azure và Google Cloud thành một metric OS duy nhất; local route, propagated routes, longest prefix và cloud-specific precedence đều cần tra hiệu lực.


## 6. Windows: xác minh Wi-Fi, VPN routes và source interface

Khi VPN báo Connected nhưng một dải bị lỗi, cần biết Windows **định gửi packet qua interface nào**. Lệnh dưới đây chỉ đọc cấu hình; `Test-NetConnection` có tạo một kết nối thử và phải được cho phép tới đích.

```powershell
Get-Date -Format o
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4 |
  Select-Object InterfaceAlias, IPAddress, PrefixLength
Get-NetIPInterface -AddressFamily IPv4 |
  Sort-Object InterfaceMetric
Get-NetRoute -AddressFamily IPv4 |
  Format-Table DestinationPrefix, InterfaceAlias, NextHop, RouteMetric
Find-NetRoute -RemoteIPAddress 192.168.1.50
route print -4
Resolve-DnsName admin.cloud.internal
Test-NetConnection -ComputerName 192.168.1.50 -Port 443 -InformationLevel Detailed
```

`Find-NetRoute` cần module NetTCPIP/phiên bản hỗ trợ; nếu thiếu, đọc `route print -4` và so prefixes. Kết quả ví dụ:

```text
Wi-Fi adapter: 192.168.1.23/24, gateway 192.168.1.1
VPN adapter:  100.90.10.22
Remote 192.168.1.50 -> on-link route 192.168.1.0/24, Wi-Fi
Remote 10.40.10.20  -> 10.40.0.0/16, VPN
```

`Get-NetNeighbor -AddressFamily IPv4` có thể hỗ trợ xem ARP/neighbor state. Nếu có ARP request cho `192.168.1.50` trên Wi-Fi, trong khi VPN interface không mang packet đích, đó là chứng cứ mạnh để khoanh **local route do overlap**. Nhưng một số VPN dùng WFP/per-app filters không thể hiện đầy đủ bằng bảng route; đối chiếu capture/VPN client logs trước khi khẳng định. Không tự chỉnh interface metric, xóa route, tắt Wi-Fi hoặc disable endpoint security để “thử”.

## 7. Linux: route lookup, policy tables và neighbor discovery

```bash
date -Is
ip -brief address
ip -4 route show table main
ip -4 route show table all
ip -4 rule show

# Hỏi kernel đường đi tới hai đích từ cùng host
ip -4 route get 192.168.1.50
ip -4 route get 10.40.10.20

# DNS và neighbor, nếu distro có systemd-resolved
resolvectl status
resolvectl query admin.cloud.internal
ip -4 neigh show
```

Ví dụ route result:

```text
192.168.1.50 dev wlp2s0 src 192.168.1.23 uid 1000
10.40.10.20 dev tun0 src 100.90.10.22 uid 1000
```

Kết quả cho thấy đích cloud trùng LAN đi ra Wi-Fi, còn đích công ty vào tunnel. Đừng mặc định VPN interface có tên `tun0`: có thể là `wg0`, VTI, XFRM device, `tap0` hoặc route-based IPsec khác.

Nếu ứng dụng chạy trong container/VRF, dùng source IP khác, có `ip rule`, fwmark, network namespace hay policy routing, `ip route get` từ shell host **chưa đại diện cho app**. Khi được cấp quyền, owner kiểm route trong namespace tương ứng, nguồn address thật và policy table. ARP `INCOMPLETE`/`FAILED` sau một connection hợp lệ hướng Wi-Fi là dấu hiệu đích bị tìm **on-link**, không chứng minh cloud server đã xuống.

## 8. macOS: scoped routes và Network Extension VPN

```bash
ifconfig
netstat -rn -f inet
route -n get 192.168.1.50
route -n get 10.40.10.20
scutil --dns
dscacheutil -q host -a name admin.cloud.internal
networksetup -listallhardwareports
```

`route -n get` có thể in `interface: en0` (Wi-Fi) hoặc `utun*` (VPN). Per-app VPN/Network Extension và scoped routing có thể làm từng process đi đường khác; không chỉ xem một route global rồi kết luận mọi ứng dụng như nhau. Ghi context của lệnh, VPN profile và DNS resolver. Trên cả ba OS, ICMP ping/traceroute thất bại chưa chắc TCP/HTTPS bị chặn: ICMP có thể bị policy chặn riêng.

## 9. Split DNS: tên được phân giải đúng chưa chắc IP đến đúng mạng

| DNS result | Route tới IP | Vấn đề đầu tiên |
|---|---|---|
| `NXDOMAIN`/timeout | Chưa thử | DNS suffix/resolver/policy |
| Trả `192.168.1.50` **cloud thực** | Wi-Fi on-link `192.168.1.0/24` | **CIDR overlap/routing ambiguity** |
| Trả IP public do resolver ngoài VPN | WAN thay vì private route | Split-horizon DNS/resolver view |
| Trả alias `172.20.200.50` theo thiết kế NAT | VPN → alias → cloud `192.168.1.50` | Cần đối chiếu NAT/return path |
| Có A và AAAA, `curl -6` chọn AAAA | VPN chỉ hỗ trợ IPv4 | IP family/IPv6 route/ACL |

```bash
# Chạy trên nguồn được phép, không chỉ máy quản trị
getent ahostsv4 admin.cloud.internal
getent ahostsv6 admin.cloud.internal
resolvectl query admin.cloud.internal
# Nếu dig sẵn có, kiểm câu trả lời chứ không đo reachability:
dig +short admin.cloud.internal A
dig +short admin.cloud.internal AAAA
```

Khi VPN bật/tắt, có thể resolver doanh nghiệp và public DNS trả **hai địa chỉ khác nhau** cho cùng tên. Ghi IP DNS server thực đã trả, search domain, TTL và thời gian; cache có thể giữ IP cũ sau khi route đổi. **Không tự đổi DNS sang một resolver khác để qua mặt split DNS**, vì có thể chuyển từ private endpoint sang public endpoint hoặc làm rò thông tin tên nội bộ.

Nếu DNS trả đúng cloud IP nhưng cloud IP trùng Wi-Fi, lỗi **không nhất thiết nằm ở DNS**. Một NAT-alias DNS khác giúp định danh đích một cách có chủ đích; phải giữ TLS hostname/SNI/Host và kiểm xác thực cert nếu ứng dụng dùng HTTPS.

## 10. Split tunnel, full tunnel và ngoại lệ mạng local

**Split tunnel:** VPN chỉ push các prefixes được chỉ định (ví dụ `10.40.0.0/16`), còn `0.0.0.0/0` và `192.168.1.0/24` ra Wi-Fi. Nếu cloud `192.168.1.0/24` chồng LAN, hai nguyên nhân có thể cùng tồn tại: VPN không push route đích **và** connected local route gây ambiguity.

**Full tunnel:** VPN định tuyến phần lớn traffic qua VPN (default route hoặc `0.0.0.0/1` + `128.0.0.0/1`), nhưng connected `192.168.1.0/24` cụ thể hơn default nên vẫn có thể thắng. VPN cũng cần ngoại lệ đường tới public VPN gateway để tránh outer-packet loop. Per-app/Zero Trust VPN có thể chỉ ép một số ứng dụng, không phải toàn bộ OS.

Một số clients có tùy chọn **Allow local LAN access**. Tắt nó có thể chặn LAN nhà nhưng **không tạo địa chỉ không-overlap** cho cloud server; có thể biến lỗi “đến nhầm local host” thành “bị drop”. Bật lại LAN access có thể vi phạm chính sách bảo mật doanh nghiệp. Trước khi đụng config phải hiểu threat model, client implementation và đường dự kiến.

**Tunnel Connected chưa chứng minh data path:** status thường chỉ chứng tỏ control channel/IKE/SSL session; có thể thiếu route push, IPsec selector/SA cho subnet đích, BGP advertisement, firewall, NAT mapping hoặc return route. Dùng **đích đã hoạt động** cùng nguồn/time làm đối chứng, không restart mọi tunnel để xóa bằng chứng.




## 11. Remote-access VPN và site-to-site VPN: khác điểm bắt đầu

### 11.1. Remote-access: laptop phải gửi inner packet vào tunnel

```text
Laptop: 192.168.1.23/24 (Wi-Fi nhà)
       |
       | Outer encrypted session qua ISP/router
       v
Corporate VPN concentrator
       |
       | Inner packet: VPN client pool -> cloud/private destination
       v
Enterprise routing / hybrid gateway -> cloud subnet
```

Nếu `route get` chọn Wi-Fi cho `192.168.1.50` và capture cho thấy ARP trên Wi-Fi, cloud chưa nhận được packet bất chấp VPN đã Connected. Đừng sửa cloud SG trước khi chứng minh packet đã vào tunnel.

Nếu packet thật đã vào VPN, chuyển sang kiểm concentrator: **route đến cloud, source VPN client pool, NAT/translation nếu có, firewall và return path**. `10.40.10.20` trong enterprise hoạt động chỉ chứng minh một đích; không chứng minh toàn bộ prefixes cloud đều có đường.

### 11.2. Site-to-site: cùng subnet ở hai site

```text
Site A: 10.40.20.0/24          Site B cloud: 10.40.20.0/24
  host 10.40.20.50                host 10.40.20.50
        |                               |
    router A ======= IPsec ======= router B
```

IKE/IPsec giữa gateways có thể Up vì **public peer IPs** khác nhau, nhưng inner destination `10.40.20.50` vẫn mơ hồ. Hai host cùng IP ở các L2 domains độc lập không tự va chạm ARP; vấn đề xảy ra ở **định tuyến liên miền**. Một route dựa thuần IP đích không thể gửi packet tới cả hai site có cùng IP mà không có thêm namespace, NAT/proxy hoặc đổi địa chỉ.

## 12. IKE/Child SA, selectors và data plane

| Thành phần | Chứng minh điều gì | Chưa chứng minh |
|---|---|---|
| IKE SA established | Control-plane peers đã thương lượng/xác thực | Inner packet tới đúng cloud subnet |
| Child SA installed | Có IPsec SA cho selectors được thương lượng | Lưu lượng cụ thể match selectors |
| Encrypt/decrypt counters tăng | Có packet qua SA được đo | Application/TCP/TLS end-to-end tốt |
| Route-based VTI/XFRM interface | Có điểm định tuyến tunnel | Kernel/cloud có chọn interface đó cho đích overlap |
| Policy-based crypto ACL/selectors | Các inner prefixes nào được đưa vào IPsec | Source/destination sau NAT thực có khớp hay không |
| BGP session established | Trao đổi định tuyến có thể hoạt động | Remote prefix được chọn/cài forwarding route |

IKE thường dùng UDP/500 và NAT-T UDP/4500 trong các môi trường tương ứng; ESP mang encrypted inner traffic (IP protocol 50 hoặc encapsulation qua UDP/4500). Outer packet đến VPN public peer **không cùng 5-tuple với inner TCP/443**; capture tunnel traffic encrypted không tự chứng minh destination private đã đúng.

**Policy-based IPsec:** local/remote traffic selectors phải chứa flow cần đi; thứ tự NAT và selector lookup phụ thuộc vendor. **Route-based IPsec:** selectors có thể rộng nhưng packet vẫn cần đúng route/VRF/BGP. Nếu laptop chọn on-link Wi-Fi, Child SA counters có thể không tăng dù SA Up.

```text
IKE SA: ESTABLISHED
Child SA: INSTALLED
Crypto counter for intended flow: no increase
Effective route to 192.168.1.50: on-link Wi-Fi
Cloud server: 192.168.1.50
=> Phải xử lý routing/overlap trước, không reset SA.
```

Thu bằng chứng chỉ đọc: peer state, selectors (chỉ prefixes, **không lấy keys**), encrypt/decrypt counters, tunnel interface, route lookup, NAT mapping metadata và timestamps. Không clear SAs, rotate PSK hay bật full-debug secret trên production để “thử”.

## 13. BGP và route advertisement: biết route chưa chắc dùng route

Một BGP peer `ESTABLISHED` có thể nhận được prefix mà forwarding không dùng vì import filter, policy, route preference, VRF, local route hoặc blackhole. Sáu câu hỏi cần trả lời:

1. Prefix remote có được **advertise** không, có đúng CIDR?
2. Peer có **receive** prefix trong bảng BGP không?
3. Route có được **chọn best/active** và import vào RIB phù hợp không?
4. Route có được cài **FIB/effective route** của nguồn/attachment/subnet không?
5. Source IP thực có được return route chấp nhận ở chiều ngược?
6. Packet có bị NAT, cloud firewall, selector hoặc transit hub policy đổi đường không?

Ví dụ enterprise `10.40.0.0/16` và cloud `10.40.20.0/24`: quảng bá /24 có thể thắng /16 theo longest prefix nhưng cũng **hút traffic của các host thật trong enterprise `10.40.20.0/24`**. BGP “học route /24” không giải quyết việc cả hai site cần sở hữu cùng IP.

```text
Enterprise ---- IPsec/BGP ---- Hybrid hub / Transit ---- Cloud VPC/VNet
                         route table X     route table Y
                  learn route 10.40.20.0/24
                         !=
                all attachments can use it
```

Trong hub/transit thường có **association, propagation, import/export và route filters** theo attachments. VPN gateway có thể biết prefix nhưng app subnet dùng route table khác, hoặc destination cloud có local route cụ thể hơn. **Không tự quảng bá host /32, chuyển BGP local preference hay xóa route local** để test; có thể gây outage cho cả subnet.

## 14. Cloud specifics: AWS, Azure, Google Cloud

| Nền tảng | Chỗ cần kiểm | Bẫy phổ biến |
|---|---|---|
| AWS VPC / Transit Gateway / Site-to-Site VPN | VPC subnet route table, TGW route table association/propagation, VPN BGP, local/blackhole route, SG/NACL | VPC peering có hạn chế với CIDRs chồng lấn; TGW learned route không tự là VPC effective route |
| Azure VNet / VPN Gateway / Virtual WAN | Effective routes trên VM/NIC, VNet/peering address spaces, BGP, UDR/NVA, Azure Firewall | VNet peering thông thường yêu cầu address spaces không overlap; Gateway learned route khác VM effective route |
| Google Cloud VPC / Cloud Router / HA VPN | Cloud Router advertised/learned routes, VPC effective routes, peering address restrictions, hierarchical firewall, Cloud NAT | BGP Established không chứng minh local subnet collision đã giải quyết |

**Không lấy một quy tắc metric của OS áp lên route priority ở ba clouds.** Mỗi nhà cung cấp có route precedence, local/propagated route behavior và giới hạn product-specific. VPC peering giữa hai dải chồng lấn nói chung bị hạn chế/không hỗ trợ; cloud VPN kết nối vẫn có thể được thiết lập nhưng **forwarding đến overlapping address space** cần thiết kế renumber/translation/segmentation riêng.

### 14.1. Cloud return path cũng phải không nhập nhằng

Một packet từ enterprise VPN source `100.90.10.22` đến cloud alias `172.20.200.50` có thể được NAT thành đích thật `192.168.1.50`. Cloud backend sẽ trả lời tới **source nào mà nó nhìn thấy**, không phải địa chỉ người điều tra tưởng tượng. Return route/conntrack/firewall phải đưa response về đúng client qua gateway; nếu route quay vào local VPC vì source overlap, cả đường đi một chiều có thể hợp lệ nhưng TCP handshake timeout.

### 14.2. Security plane tách với route plane

Không có route hoặc route chọn on-link khác với **deny tại SG/NSG/NACL/firewall**. Khi packet chưa tới boundary, sửa policy ở boundary không giải quyết. Khi packet tới đúng boundary và log matched deny, route có thể tốt nhưng access policy đúng/không đúng theo thiết kế. Đọc log và config ở đúng resource/đúng thời gian, không mở `0.0.0.0/0` hoặc `::/0` theo phỏng đoán.


## 15. Chọn biện pháp xử lý overlap: không có một route chung giải quyết mọi tình huống

| Biện pháp | Dùng khi nào | Ưu điểm | Đổi lại / rủi ro |
|---|---|---|---|
| **Renumber subnet** | Có quyền đổi địa chỉ nhà/corp/cloud, cần kết nối lâu dài | Khôi phục tính duy nhất của prefix, routing đơn giản | DHCP, static IP, ACL, DNS, certificates, clients, downtime |
| **IPAM & quy hoạch dải mới** | Tổ chức có nhiều site/partner/cloud | Ngăn overlap mới, giảm NAT và xung đột tương lai | Cần governance, reserve và quản lý thay đổi |
| **Destination NAT (DNAT) alias** | Cloud/đối tác không thể đổi IP thật | Client dùng một đích **không overlap** | Phải dịch return flow, DNS alias, troubleshooting phức tạp |
| **Source NAT (SNAT)** | Địa chỉ source overlap hoặc remote không có return route | Peer thấy nguồn thuộc prefix không chồng | Giảm khả năng nhận diện original client, cần log translation |
| **Bidirectional NAT / twice NAT** | Cả source và đích có CIDR trùng hoặc hai bên khó thay IP | Phân biệt hai miền ở cả hai đầu | Stateful map, asymmetry, port constraints, policy visibility |
| **Application proxy / bastion** | Ít service, không cần full L3 reachability | Chỉ expose service được phép, TLS/auth trung tâm | Không hỗ trợ mọi protocol, có thêm hop/bottleneck |
| **Service publish qua private endpoint/gateway** | Có product/controller hỗ trợ | Giảm phải nối toàn subnet | DNS, identity, backend routing, provider-specific limits |
| **VRF/namespace/segmented routing** | Cần cô lập nhiều networks trùng địa chỉ | Chia routing domains độc lập | Vẫn cần cách nhận diện đích và crossing domains |
| **IPv6 có quy hoạch** | Tổ chức và ứng dụng hỗ trợ dual-stack/IPv6 | Không phải tái dùng những RFC1918 phổ biến | Không tự bảo đảm không overlap ULA hoặc VPN/LB IPv6 support |

### 15.1. Thứ tự ưu tiên theo tính bền vững

Với hệ thống dài hạn do mình kiểm soát, **quy hoạch subnet không chồng** thường đơn giản hơn phải vận hành translation mãi mãi. Với mạng nhà, đổi subnet DHCP từ `192.168.1.0/24` sang một prefix **được xác minh không chồng với tất cả routes cần dùng** có thể là giải pháp cục bộ, nhưng người dùng có thể không quản được router (hotel/coworking/ISP gateway), có static devices, printer, smart-home và VPN security policies. Không hướng dẫn mọi người tự đổi router công ty/quán cà phê.

Với đối tác hoặc cloud không thể renumber, alias NAT/proxy là biện pháp thiết kế có thể chấp nhận nếu rõ **mapping một-một, các bên sở hữu route và return path, auth/TLS và log attribution**. Một route /32 do helpdesk thêm cho một user chỉ là workaround hạn chế, có thể chiếm một địa chỉ LAN và không giải quyết hai host cùng IP.

## 16. NAT alias: biến một địa chỉ mơ hồ thành đích có thể định tuyến

### 16.1. DNAT cho cloud trùng subnet Wi-Fi

```text
Laptop Wi-Fi LAN:       192.168.1.0/24
Real cloud subnet:      192.168.1.0/24
Cloud server real IP:   192.168.1.50

Published alias via VPN: 172.20.200.50
DNS private for VPN:     admin-vpn.corp.internal -> 172.20.200.50

Client TCP:
  src=100.90.10.22:49152 dst=172.20.200.50:443
         |
   VPN -> corporate translation gateway
         |
DNAT destination:
  dst 172.20.200.50 -> 192.168.1.50
         |
   Cloud server sees packet addressed to real IP
         |
Reply:
  reverse translation -> client sees source=172.20.200.50
```

**Điều kiện tiên quyết:** alias `172.20.200.50` thật sự **không overlap** với Wi-Fi, VPN pool/corp routes/cloud prefixes đang dùng. VPN gateway phải route alias đúng, translation/stateful firewall phải xử lý **cả hai chiều**, và cloud biết trả lời đến source thực/translated. Ví dụ dùng VPN client pool `100.90.10.22` chỉ để minh họa; `100.64.0.0/10` thuộc shared address space và vẫn có thể xung đột với overlay/ISP.

### 16.2. Khi phải thêm SNAT

Nếu cloud không có route về `100.90.10.0/24` hoặc source client IP overlap với cloud local route, gateway có thể **SNAT client source** sang một IP/alias thuộc domain mà cloud biết return; đồng thời DNAT destination. Mọi translation cần được logging ở các điểm theo quyền để ghép original 5-tuple với translated 5-tuple. Không dùng SNAT nhằm vượt kiểm soát danh tính: DB audit có thể chỉ thấy NAT gateway IP, dẫn đến sai rate limit và phân quyền IP-based.

### 16.3. Twice NAT và kiểm soát session

```text
Before:
  src=10.40.20.10   -> dst=10.40.20.50

Advertised aliases:
  src site A appears as 172.20.210.10
  dst site B appears as 172.20.220.50

Across translation boundary:
  172.20.210.10 -> 172.20.220.50

Actual backend after inbound translation:
  src=<mapped source as designed> -> dst=10.40.20.50
```

Sơ đồ chỉ là **khái niệm**, không phải CLI hay flow chính xác của mọi thiết bị. NAT policy có thể match trước/sau route/IPsec selector theo vendor; không mặc định dịch cả hai đầu theo thứ tự trên. Với 1:1 subnet NAT cần bảo đảm mapping không trùng, có state cho TCP/UDP/ICMP, không tạo blackhole, và policy chỉ cho phép service được duyệt.

### 16.4. Hậu kiểm NAT quan trọng hơn một TCP connect

- Tên DNS private trả đúng alias; TLS hostname/SNI/Host/certificate vẫn đúng tên, không buộc client gọi trực tiếp IP khi ứng dụng cần hostname.
- Packet từ nguồn có route đến alias **qua VPN**, không bị ARP tìm ở Wi-Fi.
- Translation gateway thấy original và translated tuple; packet đến backend real IP.
- Backend reply quay đúng gateway, reverse translation hợp lệ; TCP SYN/SYN-ACK/ACK đủ.
- HTTP/SQL app login và identity/auth logs đúng với thiết kế; source attribution/audit không bị mất vô ý.
- Sessions idle/long-lived chịu đúng NAT timeout; failover và multi-path không mất conntrack.
- Người dùng không được phép hoặc nguồn ngoài VPN **không** truy cập alias/real backend trái policy.

## 17. Thiết kế địa chỉ: làm sao tránh lặp lại overlap?

### 17.1. Xây IPAM inventory theo domain

Một bảng quy hoạch nên ghi:

| Trường | Ví dụ | Tác dụng |
|---|---|---|
| Site/owner | Branch A, partner B, Cloud Dev, Cloud Prod | Ai có quyền thay subnet |
| Network CIDR | `10.40.0.0/16` hoặc `192.168.1.0/24` | Chạy phép overlap |
| Route domain | VPC/VNet, VRF, SD-WAN segment, VPN pool | Biết hai prefix có thực sự cần nối |
| Access mode | Remote VPN, site-to-site, peering, proxy only | Chọn ranh giới route |
| DNS zone | `corp.internal`, `cloud.internal` | Split DNS và alias policy |
| NAT alias range | `172.20.200.0/24` | Kiểm tra trùng cả aliases |
| Security zone | User LAN, Corp trusted, Partner restricted | Least privilege |
| Business criticality | DB production, dev sandbox | Ưu tiên renumber và rollback |
| Change window | Có/không | Quản lý DHCP, DNS TTL, ACL và app config |

Kiểm overlap phải tính **tất cả connected routes, VPN pools, cloud CIDRs, container/overlay networks, NAT aliases và partner networks**, không chỉ “công ty dùng 10/8, cloud dùng 172/12”. Một prefix tưởng còn trống trong IPAM có thể đã được vendor VPN client dùng làm virtual adapter hoặc cloud service endpoint dùng.

### 17.2. IPv6 không tự sửa routing design

Một subnet IPv6 global hoặc ULA mới có thể tránh tái sử dụng RFC1918, nhưng cần thiết kế DNS AAAA, source address selection, firewall IPv6, VPN v6 routes, BGP, cloud IPv6 egress và application listeners. Hai sites sinh cùng ULA prefix hoặc sao chép cấu hình `fd00:1234:5678::/48` vẫn có thể **chồng lấn**. Nếu dịch vụ chỉ IPv4, IPv6 ở laptop không tự tạo đường tới backend v4.

### 17.3. Tránh workaround làm lệch bảo mật

Không đổi IP private của một load balancer, cấp public IP cho DB, mở service ra Internet, tắt VPN kill-switch hoặc bật split tunneling trái policy chỉ để vượt overlap. Các giải pháp này có thể khiến **traffic tránh cơ chế kiểm soát** mà không được owner phê duyệt. Với ứng dụng nhạy cảm, ưu tiên gateway/proxy có authentication/TLS và network segmentation, đồng thời ghi audit trail.



## 18. Packet capture: chứng minh gói rời Wi-Fi hay VPN tunnel

### 18.1. Quan sát từng đoạn của cùng flow

```text
Client app                     Laptop routing           Tunnel             Gateway/cloud
  connect 192.168.1.50:443
       |
       | route to Wi-Fi? -> ARP on home LAN
       |                    (cloud never sees SYN)
       |
       + route to VPN? --> inner packet -> encrypted outer packet
                                         |
                                  corporate VPN decrypt
                                         |
                                  transit/NAT -> cloud ingress
                                         |
                                  backend SYN-ACK -> reverse path
```

Một địa chỉ private trong flow log cloud không đủ chứng minh **source laptop** đã gửi đúng packet đó nếu nhiều users/NAT có chung IP pool. Cần gắn **timestamp, tuple trước/sau NAT, tunnel session ID (nếu có), client ID theo chính sách và capture points**.

### 18.2. Linux capture được cấp quyền

```bash
# Chỉ khi được cấp quyền capture trên đúng host/interface.
# Wi-Fi interface minh họa wlp2s0; kiểm tên thật trước khi dùng.
sudo tcpdump -ni wlp2s0 -tttt -c 80 \
  '(arp or (tcp and host 192.168.1.50 and port 443))'

# VPN virtual interface minh họa tun0
sudo tcpdump -ni tun0 -tttt -c 80 \
  'tcp and host 192.168.1.50 and port 443'

# Chỉ đọc TCP sockets nếu cần đồng bộ connection attempt
ss -nto
```

**Nếu Wi-Fi có ARP cho `192.168.1.50` mà VPN không thấy inner TCP SYN**, dữ kiện hỗ trợ kết luận route on-link chọn sai miền. Nhưng thiếu packet ở tun0 không đủ nếu VPN dùng WFP, IPsec XFRM không đặt inner flow trên tun0 hoặc filter/interface không đúng; xác minh implementation trước.

### 18.3. Captures đa điểm với IPsec

Ở gateway, capture WAN thường thấy **ESP hoặc UDP/4500** tới VPN peer, không thấy inner TCP đích do mã hóa. Muốn chứng minh inner route, cần tunnel/VTI interface hoặc dataplane counters/log có quyền. Capture sau SNAT có source/dest tuple khác trước; đối chiếu logs translation, không áp cùng một BPF filter cho mọi hop.

```text
Laptop Wi-Fi: ARP 192.168.1.50 -> không có cloud packet
Laptop tunnel: TCP to 10.40.10.20 -> có
VPN gateway: encrypt counters for enterprise route -> tăng
Cloud VPN SA to 192.168.1.0/24: không thấy traffic

=> Không đủ lý do đổ lỗi cloud firewall; phải sửa source path/overlap.
```

Packet capture có thể lộ endpoint IPs, TLS SNI, HTTP plaintext và user metadata; giữ scope/tần suất/retention được duyệt. Offload, duplicate capture trên `any`, clock skew và dropped capture frames có thể làm sai suy luận.

## 19. Phân biệt overlap với những lỗi thường có triệu chứng giống nhau

| Triệu chứng | Giả thuyết overlap | Đối chứng cần có |
|---|---|---|
| VPN Connected, chỉ `192.168.1.x` không được | Home LAN cũng là `192.168.1.0/24` | Local prefix, route lookup, ARP Wi-Fi |
| VPN Connected, `10.41.20.x` fail, không có subnet trùng | Có thể missing pushed route | Route effective, VPN policy, gateway |
| `traceroute` dừng sớm | Có thể overlap hoặc ICMP blocked | TCP packet captures / route lookups |
| Request đến cloud ENI, response không về | Return routing/source overlap, SG/NACL | Reverse route, firewall/NAT logs |
| SYN/SYN-ACK đủ, TLS verification fails | Không phải lỗi route ở chặng đã đo | SAN/SNI/trust chain, proxy |
| TCP connect OK, response lớn treo | MTU/PMTUD/MSS issue có thể | Fragmentation needed/Packet Too Big, TCP retrans |
| Chỉ app dùng IPv6 fail | IPv6 route/ACL/VPN family | AAAA response và IPv6 FIB |
| Laptop IP giống cloud server IP | IP overlap có thể làm on-link/duplicate semantics | Phân L2 vs routing domain |
| Chỉ VPN user A lỗi, VPN user B OK | Home CIDR hoặc per-user routes khác nhau | So hai sources, local LAN prefix và VPN policy |
| Cloud-to-corp request thấy, corp-to-cloud reply sai | Return path/bilateral overlap | FIB cả hai chiều, NAT translation |

**Trọng tâm:** overlap là quan hệ giữa **tập địa chỉ và đường routing được dùng**. Nếu không có overlap và packet đã vào đúng tunnel nhưng bị firewall deny, đó là lỗi policy có bằng chứng khác. Đừng sửa mạng nhà chỉ vì mọi lỗi VPN đều giống nhau trên UI.

### 19.1. MTU black hole không phải subnet overlap

IPsec/overlay thêm overhead; packet nhỏ có thể qua tunnel nhưng packet lớn bị drop nếu Path MTU Discovery không hoạt động hoặc MSS không phù hợp. Khi **TCP handshake và response nhỏ OK nhưng tải dữ liệu lớn treo**, ưu tiên MTU/MSS/ICMP fragmentation-needed hoặc IPv6 Packet Too Big trên đúng flow. Overlap thường được nhìn thấy ngay ở **route chọn sai interface hoặc đích IP**, không chỉ ở payload size. Không tự giảm MTU production khi chưa đo; ảnh hưởng SLO của toàn bộ traffic.

### 19.2. Asymmetric return path không phải luôn do overlap

Một chiều có thể qua VPN A, reply theo VPN B/NAT gateway khác làm stateful firewall mất connection state. Có thể xảy ra **ngay cả khi prefixes hoàn toàn không chồng**. So forward/reverse route, routing convergence/ECMP và NAT state. Nếu source IP nằm trong local CIDR của phía cloud, overlap làm khả năng return chọn sai route tăng; nhưng vẫn cần chứng minh quyết định FIB tại phía đó.

## 20. Quy trình điều tra từng bước có đối chứng

1. **Chốt một flow:** source user/device/site, hostname, resolved destination IP, port/protocol, thời gian UTC, VPN profile và ứng dụng thật.
2. **Xác định topology:** LAN tại nhà, corporate prefixes, VPN pool, cloud VPC/VNet CIDRs, transit, các NAT aliases, route domains và security zones.
3. **So prefixes CIDR:** đánh dấu giao nhau giữa local on-link, pushed VPN routes, corp routes, cloud CIDRs và NAT aliases.
4. **Đọc route tại nguồn:** longest prefix, selected interface/next hop, source address, policy tables/per-app VPN; không đoán từ VPN UI.
5. **Kiểm DNS:** resolver/view, A/AAAA, private endpoint, split DNS, TTL và IP đích thực ở thời điểm lỗi.
6. **Đối chứng đường hoạt động:** cùng user, cùng VPN, thử đích doanh nghiệp không-overlap `10.40.10.20`; so với đích `192.168.1.50`.
7. **Thu bằng chứng interface:** ARP/ND ở LAN, SYN trong tunnel hay route/no-route, có capture permissions và đúng filter.
8. **Nếu packet vào VPN:** kiểm client policies, concentrator route, selector/Child SA/counters, gateway NAT; không reset tunnel khi chỉ lỗi một prefix.
9. **Nếu qua hybrid gateway:** kiểm effective corp/hub/cloud route, BGP advertised/learned/installed, filters, VRFs/attachments, NAT mapping.
10. **Kiểm chiều trả:** backend thấy source nào, có route về source/alias không, SG/NSG/NACL/firewall đã allow cả hai chiều chưa.
11. **Chuyển sang TCP/TLS/HTTP:** nếu handshake TCP đủ, kiểm listener, TLS SNI/SAN, HTTP Host/status, app logs; dừng quy overlap nếu không phù hợp.
12. **Xác định mức chắc chắn:** phân biệt symptom, data-plane observation, chính sách hiệu lực và suy luận chưa chứng minh.
13. **Đề xuất thay đổi theo owner:** renumber, NAT alias, proxy, route policy sau security/impact review; có baseline và rollback.
14. **Hậu kiểm:** LAN nhà vẫn dùng được, corp/cloud paths đúng, client bị cấm vẫn không được phép, DNS/TLS/HTTP và return path tốt; test cả người dùng ở subnet nhà khác.

### 20.1. Bảng bằng chứng đa điểm

| Điểm | Câu hỏi | Tín hiệu chứng minh |
|---|---|---|
| Client DNS | Đang gọi IP nào? | Resolver answer đúng time/source |
| Client routing | Đích đi Wi-Fi hay VPN? | Effective route + interface |
| Client capture | ARP local hay inner SYN? | Wi-Fi/tunnel PCAP đúng điểm |
| VPN concentrator | Có receive/decrypt traffic đích? | Session/SA counters/flow log |
| Corp/transit router | Prefix được chọn ra đâu? | RIB/FIB, policy/VRF, interface counters |
| NAT boundary | Original/translated tuple là gì? | Translation map/log timestamp |
| Cloud subnet | Packet đến đúng server không? | Flow log + capture (khi đủ coverage) |
| Server | SYN-ACK có về đúng nguồn không? | Reverse FIB/capture/firewall |
| App/TLS/HTTP | Endpoint có phục vụ thật không? | Listener, cert, request ID/logs |

### 20.2. Test có âm tính để tránh tự mở đường sai

Không chỉ kiểm “cloud server đã vào được” sau change. Còn phải kiểm: LAN/printer nhà vốn tốt không bị “hút vào VPN”, các subnet công ty khác vẫn route đúng, nguồn không được phép không truy cập alias/NAT map, không phát sinh DNS leak hoặc TLS hostname mismatch. Một host route /32 làm cloud OK nhưng printer cùng IP ở LAN nhà mất là **một tradeoff cần ghi rõ**, không phải giải pháp tổng quát.



## 21. Sơ đồ quyết định khi VPN Up nhưng không vào được mạng cloud

```mermaid
flowchart TD
    A["VPN connected nhưng ứng dụng tới đích fail"] --> B["Chốt source, DNS IP, target port, UTC và VPN mode"]
    B --> C["Liệt kê LAN/VPN pool/corp/cloud/NAT prefixes"]
    C --> D{"Destination CIDR overlap local/other domain?"}
    D -->|"Không"| E["Kiểm pushed route, selectors, BGP, firewall, return path"]
    D -->|"Có"| F["Đọc effective source route / longest prefix"]
    F --> G{"Next hop chọn Wi-Fi/local?"}
    G -->|"Có"| H["Capture ARP/ND local, verify cloud SYN không vào VPN"]
    G -->|"Không"| I["Capture inner SYN/tunnel counters và VPN gateway policy"]
    H --> J["Địa chỉ mơ hồ: xét renumber, NAT alias hoặc proxy"]
    I --> K{"Gateway/hub/cloud chọn đúng translated prefix?"}
    K -->|"Không"| L["Kiểm VRF/BGP/route table/NAT selectors hai chiều"]
    K -->|"Có"| M["Kiểm cloud ingress ACL, reply route và NAT state"]
    E --> M
    M --> N{"TCP đã hoàn tất handshake?"}
    N -->|"Không"| O["SYN/SYN-ACK/RST, return path, firewall, MTU nếu phù hợp"]
    N -->|"Có"| P["TLS SNI/SAN và HTTP/app logs"]
    J --> Q["Ghi observation + uncertainty + owner/change"]
    L --> Q
    O --> Q
    P --> Q
    Q --> R["Hậu kiểm LAN + VPN + cloud + nguồn bị cấm"]
```

**Nhánh có overlap** không tự đồng nghĩa lỗi hiện tại do overlap: một giải pháp NAT alias hoặc VRF đúng có thể đã xử lý nó. Chỉ khi effective route và packet path đi sai miền hoặc return route bị mơ hồ mới có đủ bằng chứng để quy nguyên nhân. Ngược lại **không overlap** vẫn có thể thiếu route, selectors, SG hay ứng dụng.

## 22. Case study A — Wi-Fi nhà và cloud trùng `192.168.1.0/24`

**Bối cảnh giả lập:** Nhà: `192.168.1.0/24`; laptop `192.168.1.23`; cloud admin `192.168.1.50`; VPN Connected. Người khác dùng hotspot `192.168.43.0/24` truy cập được cùng cloud app.

```text
Source laptop:
  192.168.1.23/24 on Wi-Fi
  10.40.0.0/16 route via VPN
  192.168.1.0/24 route on-link Wi-Fi

DNS:
  admin.cloud.internal -> 192.168.1.50

Selected route:
  192.168.1.50 dev Wi-Fi, src 192.168.1.23

Packet:
  ARP who-has 192.168.1.50 on Wi-Fi
  no matching inner SYN at VPN gateway

Hotspot source:
  local network 192.168.43.0/24
  policy VPN has route to cloud via expected path
  HTTP 200 after TLS verification
```

**Kết luận trong flow đã đo:** cloud destination trùng connected Wi-Fi subnet; máy chọn local route nên packet không vào VPN. **Không** kết luận cloud firewall hay chứng thư hết hạn. Hotspot là đối chứng về subnet, nhưng cần chắc hotspot user/VPN policy và DNS view tương đương.

**Hướng xử lý:** owner đánh giá đổi subnet LAN nhà sang dải không chồng (nếu người dùng quản được và an toàn), hoặc cung cấp cloud **NAT alias/private app proxy** qua VPN. Không khuyên đổi route metric/bật public IP cloud để chữa tạm.

**Hậu kiểm:** cloud app đúng identity, không còn ARP local cho cloud alias, LAN nhà và printer vẫn hoạt động, nguồn không được phép bị chặn.

## 23. Case study B — Một thiết bị LAN nhà có cùng IP cloud, gây kết nối sai đích

**Bối cảnh giả lập:** Cloud DB admin UI là `192.168.1.50:443`, đồng thời router/printer/NAS nhà thật sự sở hữu `192.168.1.50` và cũng listen TCP/443.

```text
Client URL: https://admin.cloud.internal
DNS answer: 192.168.1.50 (cloud real IP)
Route: 192.168.1.0/24 on-link Wi-Fi
ARP: 192.168.1.50 -> MAC address of home NAS
TCP to :443: established with home NAS
TLS: cert hostname mismatch / unexpected response
```

**Nguy cơ:** đây không chỉ là timeout; client có thể gửi request tới thiết bị **không mong muốn**. TLS hostname verification đúng sẽ cảnh báo, nhưng người dùng bấm bỏ qua cảnh báo cert có thể vô tình cung cấp credentials cho service cục bộ sai. Không hướng dẫn bỏ verification để “cho trang mở”.

**Chẩn đoán:** ghép DNS result, route, ARP MAC/device local, TLS peer identity và VPN tunnel capture. Kết luận overlap đã **đi nhầm host local**. Khắc phục bằng alias không overlap/proxy/renumber theo owner, giữ HTTPS/TLS validation và authentication.

## 24. Case study C — Full tunnel nhưng đích cloud vẫn bị bắt vào connected /24

**Bối cảnh:** VPN client bật full tunnel, có routes `0.0.0.0/1` và `128.0.0.0/1` qua tunnel. Wi-Fi nhà vẫn có `192.168.1.0/24 on-link`; cloud target `192.168.1.50`.

| Route | Interface | Prefix length |
|---|---|---:|
| `0.0.0.0/1` | VPN | 1 |
| `128.0.0.0/1` | VPN | 1 |
| `192.168.1.0/24` | Wi-Fi | 24 |

**Kết quả:** on-link /24 cụ thể hơn /1 nên thường được chọn. Nếu VPN client áp WFP/per-app policy hoặc thêm /32 ở runtime, cần capture xác minh; không nói mọi full tunnel behavior đều y hệt.

**Điều không nên làm:** tắt Wi-Fi/adapter, đổi metric không duyệt, thêm route /32 production. Nếu /32 ép vào VPN thành công, LAN host cùng IP bị **che khuất**; điều đó không giải quyết bài toán đồng thời truy cập hai đích trùng IP.

## 25. Case study D — Corporate subnet `10.40.0.0/16` bao phủ cloud `10.40.20.0/24`

**Bối cảnh:** Enterprise dùng `10.40.0.0/16`, trong đó site A có VLAN thật `10.40.20.0/24`. Cloud VPC cũng dùng `10.40.20.0/24`. Transit BGP nhận advertisement `10.40.20.0/24` từ cloud; routes /24 bắt đầu thắng aggregate /16.

```text
Before:
  route 10.40.20.0/24 -> enterprise VLAN
  route 10.40.0.0/16  -> enterprise core

After a bad change:
  route 10.40.20.0/24 -> cloud VPN/tunnel
  enterprise hosts 10.40.20.x disappear from some sources
```

**Cơ chế:** route /24 cụ thể hơn /16, nhưng việc cloud route “đúng” cho một đích khiến enterprise host cùng IP thành **không truy cập được**. Đây là lỗi thiết kế overlap và quảng bá prefix, không phải BGP protocol “lỗi”. Dữ liệu cần gồm **RIB/FIB trước-sau, prefix advertised/import filters, per-VRF routes, impacted VLANs và packet path**.

**Khắc phục:** không sửa bằng cách tăng metric /16; cần owner tính renumber/NAT/VRF/service proxy, xem tác động toàn bộ route domain. Hậu kiểm cả enterprise VLAN và cloud app, không chỉ một host cloud.

## 26. Case study E — Cloud return path chọn local CIDR thay vì VPN

**Bối cảnh:** Doanh nghiệp site A và cloud đều có `10.40.20.0/24`. Một gateway dùng policy NAT/pinned route để đưa **request** đến cloud `10.40.20.50`, nhưng source IP ứng dụng còn là `10.40.20.10`. Cloud server nhìn thấy request và gửi reply tới `10.40.20.10`.

```text
Request arrives in cloud:
  src=10.40.20.10:52000  dst=10.40.20.50:443
  TCP SYN visible on backend NIC

Cloud reverse route:
  destination 10.40.20.10 matches local cloud subnet 10.40.20.0/24
  reply delivered/ARP locally, NOT back through VPN

Client:
  SYN retransmissions, connect timeout
```

**Kết luận:** một chiều request tới được backend **không** nghĩa return path đúng. Cloud coi original source ở local subnet; cần phân tích **SNAT/bidirectional translation/alias source** hoặc renumber để tạo source không overlap. Chỉ thêm cloud firewall inbound allow không làm SYN-ACK tới source thật.

**Hậu kiểm:** cloud return FIB chọn đường về translated source, NAT gateway reverse mapping còn state, client nhận SYN-ACK, HTTPS app hoạt động; cloud local workloads không bị chiếm route.



## 27. Case study F — VPN tunnel Up, selector không bao phủ subnet cloud

**Bối cảnh giả lập:** Hai sites có dải không chồng: enterprise `10.40.0.0/16` và cloud `172.20.5.0/24`. VPN IKE SA Up nhưng TCP cloud timeout. Một kỹ sư kết luận “overlap vì trước đây công ty dùng 172.x”.

```text
Local subnet:  10.40.0.0/16
Remote subnet: 172.20.5.0/24 (không overlap)
Effective route at site gateway:
  172.20.5.0/24 -> policy-based IPsec
Negotiated Child SA selector:
  local 10.40.0.0/16, remote 172.20.1.0/24 only
Packets for 172.20.5.0/24:
  no matching Child SA; no encrypt counter increase
```

**Kết luận:** không có bằng chứng CIDR overlap; nguyên nhân là **policy-based traffic selectors sai phạm vi** hoặc chưa negotiate đúng SA. Phải so selectors hai đầu, NAT order, routing và child SA counter. Owner sửa cấu hình selectors hẹp hợp lệ, không rotate PSK, không đổi địa chỉ cloud và không quảng bá `172.16.0.0/12` bừa. Hậu kiểm encrypted traffic cho /24 đúng và service TCP/TLS, trong khi prefixes không được phép không được gửi vào VPN.

## 28. Case study G — Overlay VPN pool và mạng ISP dùng trùng Shared Address Space

**Bối cảnh:** Một client remote-access được gán tunnel IP `100.90.10.22`, trong khi local ISP/CGNAT/overlay cũng đang dùng các routes thuộc `100.64.0.0/10`. VPN helpdesk cho rằng `100.64.x` là private RFC1918 nên chắc luôn an toàn.

**Sự thật:** `100.64.0.0/10` là **Shared Address Space**, không thuộc các ba dải RFC1918; nó xuất hiện trong CGNAT, mạng overlay, vendor-managed virtual networks và một số VPN clients. Không thể chọn tùy tiện `100.90.0.0/16` cho tunnel pool mà không kiểm toàn bộ client networks và overlay dependencies.

**Bằng chứng:** client route table có các entries chồng prefix/giành route theo metric/policy, source IP selection bất thường; gateway log thấy một số clients không có inner packet dù session Connected. **Không** dùng tiêu chí “địa chỉ bắt đầu 100” để kết luận; làm CIDR intersection chính xác rồi đối chiếu route/capture.

**Hậu kiểm:** pool/aliases mới phải được IPAM phê duyệt, không chồng LAN/ISP overlay/corp/cloud, có return route và source identity/audit logs chính xác.

## 29. Case study H — Split DNS trả IP public thay vì private cloud alias

**Bối cảnh:** Dịch vụ cloud đã được triển khai với NAT alias `172.20.200.50` dành cho VPN. DNS nội bộ `admin-vpn.corp.internal` cần trả alias; nhưng laptop dùng resolver public và nhận public IP, dẫn đến đường WAN khác.

```text
Expected VPN DNS view:
  admin-vpn.corp.internal -> 172.20.200.50
  route 172.20.200.50 via VPN -> DNAT cloud 192.168.1.50

Actual client:
  DNS resolver outside VPN
  answer: unexpected public/external IP or NXDOMAIN
  route: WAN via 192.168.1.1
```

**Kết luận:** tình huống này có thể là **split DNS/resolver selection** trước khi là overlapping route; không tự nói NAT alias hỏng khi client chưa hề gọi alias. Kiểm `resolvectl`/`scutil --dns`/`Resolve-DnsName`, resolver thực, DNS response theo nguồn, NRPT/split tunnel DNS policy và cache. Nếu có TLS/HTTPS, không ép IP direct làm mất hostname/SNI/cert.

**Biện pháp:** Owner sửa VPN DNS policy/conditional forwarding/record trong đúng zone; giữ alias không-overlap và client auth. Hậu kiểm cả VPN-on và VPN-off behavior theo chính sách, không làm lộ zone nội bộ ra public DNS.

## 30. Case study I — NAT alias hoạt động một chiều, reply mất vì route bất đối xứng

**Bối cảnh:** Client laptop `100.90.10.22` gọi `172.20.200.50:443`; gateway DNAT thành `192.168.1.50:443` trong cloud. TCP SYN tới server, nhưng server reply theo cloud default path không quay về gateway translation.

| Điểm đo | Quan sát |
|---|---|
| Laptop effective route | `172.20.200.50` qua VPN |
| VPN concentrator | Nhận client inner SYN |
| DNAT gateway | Alias → real destination mapping đúng |
| Cloud server | Nhận SYN tới `192.168.1.50:443` |
| Cloud route về client | Next hop khác gateway NAT |
| NAT gateway reverse counter | Không thấy SYN-ACK để reverse-translate |
| Laptop | Retransmit SYN và timeout |

**Kết luận:** alias đã giải quyết **đích mơ hồ**, nhưng **return path vẫn sai**; không nên bỏ alias và mở firewall diện rộng. Cần sửa theo thiết kế route quay về gateway/NAT state, SNAT phù hợp hoặc symmetric routing, với owner cloud/network. TCP handshake sau thay đổi và logs translation cả hai chiều mới là PASS.

## 31. Case study J — Không overlap, lỗi thực là MTU/PMTUD qua IPsec

**Bối cảnh:** Nhà `192.168.55.0/24`, cloud `10.70.20.0/24`, không chồng với enterprise/VPN pool. Truy cập `10.70.20.50` qua VPN hoạt động ở TCP SYN, TLS handshake nhỏ và HTTP GET /health, nhưng tải tệp lớn treo.

```text
Client route:
  10.70.20.0/24 via VPN
Packet trace:
  TCP handshake OK
  Small HTTP request OK
  Large TLS records experience retransmission/blackhole
Path:
  IPsec/overlay adds overhead; MTU/MSS or PMTUD issue suspected
```

**Chưa đủ** để kết luận đúng MTU chỉ từ size correlation; kiểm ICMPv4 fragmentation-needed/IPv6 Packet Too Big, path MTU, DF/packet size và tunnel MSS clamp **ở đúng flow**. Đây là bài học phản ví dụ: không được gọi mọi lỗi VPN là CIDR overlap.

Không tự giảm MTU cả mạng hay tắt ICMP để thử. Hậu kiểm nhiều payload sizes/TLS, MSS/PMTU và đường vốn tốt sau change có phê duyệt.

## 32. Case study K — BGP quảng bá /24 chồng làm mất ứng dụng nội bộ

**Bối cảnh:** Cloud được triển khai với `10.40.20.0/24` trùng enterprise VLAN hiện có. BGP từ cloud hub quảng bá /24, trong khi enterprise core có aggregate `10.40.0.0/16`; sau change, một số máy công ty không còn truy cập máy nội bộ `10.40.20.10`.

```text
Route before:
  10.40.20.0/24 -> enterprise local VLAN

Route after:
  10.40.20.0/24 -> cloud tunnel
  10.40.0.0/16  -> enterprise aggregate

Test:
  Enterprise host .10 unreachable from affected router
  Cloud host .10 receives unintended traffic or no valid reply
```

**Điểm then chốt:** /24 thắng /16 không có nghĩa nó “đúng”. Nếu enterprise có connected /24 ở một số routers, kết quả có thể **khác nhau theo nguồn router/VRF**, tạo failure có vẻ ngẫu nhiên. Đọc RIB/FIB từng node, route import/export, prefix filters và route propagation; không chỉ `show bgp summary`.

Owner cần kiểm quy hoạch/renumber/NAT/segmentation, rollback quảng bá sai theo change có điều phối. Hậu kiểm cả site nội bộ và cloud path, tránh chỉ sửa ping cloud rồi để enterprise VLAN mất.

## 33. Case study L — VPN cloud đã tới backend, lỗi cuối ở TLS hostname

**Bối cảnh:** Client `10.90.2.10` gọi HTTPS cloud proxy `172.20.200.50:443` qua VPN; alias không overlap, logs cho thấy DNAT đến backend và TCP handshake đủ. Nhưng khi user gọi URL theo IP alias, TLS certificate mang DNS SAN `admin.cloud.internal` nên client báo hostname mismatch.

```text
Route: client -> VPN alias 172.20.200.50, OK
DNAT: alias -> 192.168.1.50, OK
TCP: SYN, SYN-ACK, ACK observed both sides
TLS:
  Client URL = https://172.20.200.50/
  Server cert DNS SAN = admin.cloud.internal
  Verify error = hostname mismatch
```

**Kết luận:** overlap/NAT/route đã qua được cho flow đó; vấn đề hiện tại là **TLS hostname validation**, không nên tắt cert verification. Dùng URL/FQDN thiết kế (`admin.cloud.internal`) trả alias trong DNS VPN, giữ SNI/Host và certificate hợp lệ. Nếu vẫn fail khi dùng đúng tên, kiểm trust chain, proxy TLS termination và DNS view; không sửa IPsec selectors hay public cloud firewall.



## 34. Ba mươi kết luận sai thường gặp

1. **“VPN Connected nghĩa mọi subnet trong công ty và cloud đều truy cập được.”** Tunnel/control channel không chứng minh data-plane routes/selectors/return path.
2. **“Hai subnet khác nhau vì nằm ở hai tổ chức khác nhau.”** `192.168.1.0/24` vẫn chồng 100% dù không chung L2.
3. **“Hai host trùng IP luôn gây ARP conflict xuyên VPN.”** ARP conflict cần chung broadcast/L2 domain; site-to-site overlap thường là ambiguity routing/NAT.
4. **“Full tunnel bắt mọi IP vào VPN.”** Connected/local routes cụ thể hơn default có thể thắng.
5. **“Metric thấp sẽ thắng mọi route khác.”** Longest prefix và policy/VRF là những yếu tố quyết định trước trong nhiều ngữ cảnh.
6. **“Thêm /32 route giải quyết hoàn toàn hai host trùng IP.”** Nó chọn một destination, không tạo hai địa chỉ phân biệt.
7. **“Route /24 cloud thắng /16 corp là tốt.”** Có thể hút mất /24 của corp đang tồn tại.
8. **“DNS trả đúng cloud IP thì mạng chắc chắn sẽ đi cloud.”** IP có thể match connected LAN nhà.
9. **“Tên DNS khác nhau luôn phân biệt hai IP trùng.”** DNS names khác mà cùng A record thì routing vẫn nhìn cùng IP.
10. **“Đổi DNS sang public resolver là cách chữa.”** Có thể leak tên nội bộ hoặc chuyển traffic ra Internet.
11. **“Tắt local LAN access tạo route đúng.”** Có thể chỉ chặn LAN mà không tạo alias cho cloud.
12. **“Trên Linux chỉ cần `ip route show main`.”** Policy rules, VRF/netns/marks có thể đổi forwarding.
13. **“VPN luôn dùng tun0.”** Có VTI/XFRM/WireGuard/utun/WFP/agent policy.
14. **“Một lệnh route lookup shell chứng minh mọi app dùng cùng route.”** Per-app VPN, binding và container namespace có thể khác.
15. **“Ping fail nghĩa IPsec fail.”** ICMP có thể không được phép, TCP có thể vẫn tốt.
16. **“IKE established chứng minh cloud subnet reachable.”** Còn Child SA/selectors, route, firewall, return path.
17. **“Child SA installed chắc chắn đang encrypt đúng flow.”** Counter và match selectors có thể bằng 0.
18. **“UDP/4500 có packets nghĩa app TCP đã đến cloud.”** Outer encrypted transport khác inner flow.
19. **“BGP Established nghĩa peer prefix được cài FIB.”** Route có thể bị filter/suppress hoặc không được chọn.
20. **“Advertise /24 cloud sẽ sửa overlap.”** Có thể phá routes site nội bộ.
21. **“VPC peering là cách nhanh để nối hai CIDR giống nhau.”** Peering providers có hạn chế overlap; không phải một route workaround.
22. **“Cloud SG allow inbound đủ cho TCP handshake.”** Return route/stateful firewall/NACL/NAT có thể chặn SYN-ACK.
23. **“Packet tới server chứng minh client nhận được reply.”** Reverse path có thể chọn local overlap.
24. **“DNAT chỉ cần đổi destination.”** Reply path/state/SNAT/aliases có thể không đúng.
25. **“NAT alias không cần DNS/TLS.”** Tên, SNI, cert SAN và app Host vẫn phải hợp lệ.
26. **“SNAT an toàn vì chỉ ẩn nguồn.”** Có thể phá audit, client IP policy và rate limiting.
27. **“Dải 100.64/10 là RFC1918, dùng đâu cũng được.”** Shared Address Space có thể được ISP/overlay/VPN dùng.
28. **“Có IPv6 thì không thể overlap.”** ULA prefix sao chép và VPN IPv6 routes vẫn có thể trùng.
29. **“TCP handshake đủ nhưng tải lớn treo là overlap.”** Xem MTU/MSS/PMTUD khi ảnh hưởng theo kích thước.
30. **“Sửa ngay route/firewall rồi mới thu log.”** Có thể làm mất baseline, phá bảo mật và gây outage rộng.

**Phương pháp đúng:** ghi lại **địa chỉ/IP family → prefix intersection → effective route → capture interface → VPN selector/counter → cloud/hub FIB → NAT translation/return path → TCP/TLS/app**. Mỗi bước chỉ loại trừ hoặc hỗ trợ một nhóm giả thuyết; đừng coi một phép thử là kết luận cho mọi nguồn/destination.

## 35. Hai mươi lăm bài luyện tập có đáp án

**Bài 1.** Home LAN là `192.168.1.0/24`, cloud là `192.168.1.0/24`. Có overlap không và thuộc loại nào?

*Đáp án:* Trùng toàn bộ. Cùng tập 256 địa chỉ IPv4; route theo destination IP duy nhất không phân biệt hai sites nếu không có NAT/segmentation/renumber.

**Bài 2.** Home là `192.168.0.0/16`, cloud `192.168.55.0/24`. Quan hệ CIDR?

*Đáp án:* Cloud /24 nằm trong home /16; hai mạng overlap theo quan hệ **bao hàm**. Route /24 có thể cụ thể hơn route /16 nhưng vẫn có thể chiếm host local của home trong /24.

**Bài 3.** Home là `192.168.1.0/24`, cloud `192.168.2.0/24`. Có overlap không?

*Đáp án:* Không. Hai sets khác nhau; vẫn phải kiểm VPN route, return path, policy và ứng dụng trước khi tuyên bố reachable.

**Bài 4.** Corp `10.40.0.0/16`, cloud `10.40.20.0/24`. Prefix nào cụ thể hơn?

*Đáp án:* `/24`; với cùng route table/selection model thông thường, /24 là longest-prefix match cho đích `10.40.20.x`. Điều đó không chứng minh route /24 đúng về mặt kinh doanh nếu corp cũng có host trong /24.

**Bài 5.** Laptop Wi-Fi `192.168.1.23/24`, VPN đẩy `0.0.0.0/1` và `128.0.0.0/1`. Đích `192.168.1.50` thường đi đâu?

*Đáp án:* Connected on-link `192.168.1.0/24` thường cụ thể hơn /1, nên đi Wi-Fi nếu không có policy route/host route khác. Phải xác minh effective route/capture.

**Bài 6.** Windows báo VPN Connected nhưng `Find-NetRoute` tới cloud IP chọn Wi-Fi. Bước kế tiếp nên là gì?

*Đáp án:* Đối chiếu Wi-Fi CIDR và cloud CIDR, xem ARP/packet capture đúng source và DNS answer; không lập tức chỉnh cloud SG.

**Bài 7.** Linux `ip -4 route get 192.168.1.50` trả `dev wlp2s0 src 192.168.1.23`. Kết luận hẹp nào hợp lý?

*Đáp án:* Kernel lookup từ shell/source đó chọn Wi-Fi, phù hợp local/overlap nếu cloud dùng IP ấy. Chưa đủ cho per-app routing khác hoặc VPN interception driver.

**Bài 8.** Máy có `ip rule` chọn bảng khác theo fwmark. Lệnh `ip route show main` có đủ để kết luận mọi traffic đi Wi-Fi không?

*Đáp án:* Không. Cần policy rules, tables, source address/mark, VRF/netns và capture từ app thực khi được phép.

**Bài 9.** DNS trả `192.168.1.50` đúng là IP cloud, còn route chọn Wi-Fi. Root cause đang nghi là DNS hay routing?

*Đáp án:* Routing/address overlap; DNS có thể đúng về danh tính logical. Tách DNS resolution khỏi delivery.

**Bài 10.** VPN được cấu hình split tunnel và không push route cho subnet cloud không-overlap `10.70.20.0/24`. Có thể gọi là CIDR overlap không?

*Đáp án:* Không có bằng chứng overlap. Đó có thể là **missing route/policy**; kiểm VPN profile, allowed prefixes và gateway route.

**Bài 11.** IKE SA Established nhưng Child SA counters không tăng khi truy cập cloud. Có thể do overlap không?

*Đáp án:* Có thể, nếu client/gateway route chọn local trước tunnel; cũng có thể do selector mismatch/route missing. Cần route lookup và selectors/counters cùng flow.

**Bài 12.** Child SA Installed nhưng remote traffic selector chỉ `172.20.1.0/24`; cloud đích `172.20.5.0/24`. Cần kiểm gì?

*Đáp án:* IPsec selectors/crypto ACL và route, không tự nói cert/PSK sai. Owner kiểm và sửa selectors theo thiết kế, có rollback.

**Bài 13.** BGP neighbor ESTABLISHED và route `10.40.20.0/24` learned, nhưng không active trong FIB. Có thể dịch vụ reachable qua nó chưa?

*Đáp án:* Chưa chứng minh. Kiểm import filters, best path, VRF, effective route/next hop, policy và chiều return; BGP session chỉ là control-plane.




**Bài 14.** Có hai hosts `10.40.20.50`, một ở corp và một ở cloud. Đẩy route /32 tới cloud có giúp gọi cả hai bằng cùng IP không?

*Đáp án:* Không. /32 có thể chọn một đích theo table/policy, nhưng làm host bên còn lại cùng IP không còn reachable qua route ấy. Cần unique aliases/NAT, VRF/app proxy hoặc đổi IP.

**Bài 15.** Mạng nhà `192.168.1.0/24` và cloud cùng prefix, thiết bị nhà thật `192.168.1.50` đang chạy HTTPS. Ứng dụng muốn gọi cloud .50 thấy cert mismatch. Cần xử lý thế nào?

*Đáp án:* Xác định route/ARP/MAC, đây có thể là kết nối **nhầm host local**. Không bỏ qua certificate validation; dùng alias không overlap/renumber/proxy được duyệt, giữ hostname/SNI đúng.

**Bài 16.** Cloud alias `172.20.200.50` được DNAT thành `192.168.1.50`. Client laptop gọi alias qua VPN, server nhận SYN nhưng reply không về. Nhánh nào nên kiểm?

*Đáp án:* Return route/source overlap, SNAT nếu cần, NAT state/reverse mapping, asymmetric routing và firewall. DNAT ingress tốt chưa đủ end-to-end.

**Bài 17.** Source client nằm trong `10.40.20.0/24` cũng là local subnet tại cloud; cloud nhận packet rồi ARP cho source IP trên subnet local. Vấn đề ở đâu?

*Đáp án:* **Source-prefix overlap gây sai return path.** Cần thiết kế translated source/NAT alias hoặc renumber và route cloud về source translated, không chỉ thêm inbound SG allow.

**Bài 18.** Site A và site B cùng dùng `10.40.0.0/16`, VPN IKE Up. Có thể chỉ sửa BGP metric là xong?

*Đáp án:* Không có bảo đảm. Cùng destination IP không phân biệt hai sites; metric chỉ ưu tiên một route, có thể làm mất reachable host phía kia. Cần IPAM/NAT/segmentation/proxy.

**Bài 19.** Corp dùng `172.16.0.0/12`, cloud `172.31.250.0/24`. Có overlap không?

*Đáp án:* Có. `172.16.0.0/12` bao gồm `172.16.0.0` đến `172.31.255.255`, bao cả cloud prefix.

**Bài 20.** Tunnel pool `100.90.0.0/16` và ISP/overlay dùng `100.64.0.0/10`. Đây có phải RFC1918 overlap?

*Đáp án:* Đây là **overlap** vì `100.90.0.0/16` nằm trong Shared Address Space `100.64.0.0/10` (RFC6598), **không phải RFC1918**. Phải xét route/pool/overlay thực; không tự đổi pool khi chưa có owner.

**Bài 21.** Một VPN client gọi IP cloud qua TCP SYN/SYN-ACK/ACK thành công, nhưng request lớn bị treo. Có đủ nói subnet overlap?

*Đáp án:* Không. Kiểm MTU/MSS, PMTUD/ICMP Packet Too Big, TCP retransmission và app; route đã hoạt động cho flow nhỏ ở thời điểm đó.

**Bài 22.** Client nhận DNS AAAA và thử IPv6 qua VPN không được, trong khi IPv4 đi NAT alias OK. Nên sửa gì đầu tiên?

*Đáp án:* Xác định intended IPv6 support, route IPv6, VPN family, ULA/global prefix/overlap, IPv6 firewall và DNS view; không lấy thành công IPv4 làm bằng chứng IPv6 tốt.

**Bài 23.** Một VPC flow log ACCEPT ở source ENI nhưng gateway route chọn local subnet chồng với destination remote. Đã chứng minh traffic tới cloud chưa?

*Đáp án:* Chưa. ACCEPT tại một điểm không phải chứng nhận full path; kiểm forwarding/effective route, gateway counters, cloud ingress và return.

**Bài 24.** DNS VPN trả một NAT alias không overlap, TCP connect OK nhưng HTTPS cert SAN khác tên trong URL. Có nên dùng `curl -k` để “pass” bài kiểm?

*Đáp án:* Không. Phải dùng FQDN thiết kế, giữ SNI/Host, bảo đảm certificate SAN/trust đúng; bỏ verification chỉ che TLS lỗi và tạo rủi ro bảo mật.

**Bài 25.** Đã xác định laptop Wi-Fi /24 trùng cloud /24. Người dùng đề xuất sửa Wi-Fi gateway/DHCP nhà ngay trong giờ làm; cách xử lý chuyên nghiệp?

*Đáp án:* Đầu tiên lưu bằng chứng route/DNS/ARP, xác minh máy có quyền quản router và đánh giá ảnh hưởng static IP, thiết bị IoT, printer, VPN policy. Đề xuất subnet không overlap được IPAM xác nhận hoặc NAT alias/proxy do IT quản, có owner/rollback và hậu kiểm cả cloud lẫn LAN; không đổi tùy tiện để chứng minh suy đoán.

### 35.1. Bài tổng hợp: ba nguồn, cùng một đích cloud

```text
Cloud service real IP: 192.168.1.50/24

Client A:
  Home LAN 192.168.1.0/24
  Route lookup -> Wi-Fi, ARP .50
  HTTP timeout

Client B:
  Home LAN 192.168.43.0/24
  VPN route -> 192.168.1.0/24 via tunnel
  TCP/TLS OK

Client C:
  Home LAN 192.168.1.0/24
  DNS VPN alias 172.20.200.50
  VPN route for alias -> NAT gateway -> real .50
  TCP/TLS OK
```

**Câu hỏi:** Từ dữ kiện trên, root cause ưu tiên của client A là gì, và tại sao client C không nhất thiết cần đổi subnet nhà?

*Đáp án:* A chọn **on-link local route do CIDR overlap**, chứng minh bởi route lookup/ARP thay vì packet vào VPN. C dùng **địa chỉ alias không chồng** làm đích logic rồi DNAT đến real cloud IP, nên routing trên laptop không bị nhập nhằng; cần kiểm return NAT, TLS hostname và access policy. B làm đối chứng local subnet khác, nhưng vẫn phải xác nhận VPN profile và DNS view tương đương.

### 35.2. Bài tổng hợp: đường đi đã sửa nhưng chiều về còn lỗi

Một site-to-site VPN có Source NAT thành `172.20.210.10` và Destination NAT alias `172.20.220.50` để nối hai sites cùng `10.40.20.0/24`. Tunnel counters tăng; backend nhận SYN nhưng client vẫn timeout.

*Gợi ý đáp án:* Đọc **tuple ở từng giai đoạn** trước NAT/giữa tunnel/sau NAT, route ở backend về **source translated**, stateful translation và gateway symmetry, firewall, PCAP SYN/SYN-ACK. Không thay thêm BGP prefix quảng bá khi chưa biết reply đi đâu. Hậu kiểm không chỉ TCP mà cả TLS/app và các source khác.



## 36. Mẫu báo cáo sự cố subnet chồng lấn có đủ bằng chứng

Mẫu dưới đây là **giả lập** để minh họa cách báo cáo; không phải kết quả thực tế của mạng nhà, công ty hay cloud nào. Ghi cả **chứng cứ, giới hạn và owner**. Không sao chép thông tin nội bộ nhạy cảm, VPN token, private key hoặc cấu hình public IP/identity thật lên kênh không được phân quyền.

| Trường | Ví dụ giả lập |
|---|---|
| Incident | `INC-VPN-OVERLAP-003` |
| Tác động | Một người dùng remote không mở cloud admin HTTPS, enterprise apps khác vẫn OK |
| Thời gian | `2026-12-08T10:15:00+07:00` = `2026-12-08T03:15:00Z` |
| Source | Laptop người dùng A, Wi-Fi nhà |
| LAN IP/prefix/gateway | `192.168.1.23/24`, gateway `192.168.1.1` |
| VPN trạng thái | Connected; remote-access profile X; source tunnel pool ghi riêng |
| Corp route tốt | `10.40.0.0/16` via VPN, kiểm TCP `10.40.10.20:443` thành công |
| Cloud CIDR | `192.168.1.0/24`, đích thật `192.168.1.50` |
| DNS | `admin.cloud.internal` trả `192.168.1.50` từ resolver doanh nghiệp |
| Cặp prefix | Home `192.168.1.0/24` và cloud `192.168.1.0/24`, **trùng toàn bộ** |
| Client effective route | `192.168.1.50` → on-link Wi-Fi `192.168.1.0/24` |
| Source address selected | `192.168.1.23` (Wi-Fi) |
| Capture Wi-Fi | ARP who-has `192.168.1.50` trong thời gian thử được phép |
| Capture VPN/tunnel | Không thấy inner SYN tới cloud IP; coverage/interface đã xác minh |
| VPN gateway | Không ghi nhận inner flow này; kiểm log window/filters |
| Cloud ingress | Không có SYN cho flow này; coverage/logging được xác nhận |
| TLS/HTTP | Không tới cloud backend, chưa có lý do kiểm cert của cloud |
| Đối chứng | User B ở mạng `192.168.43.0/24` và cùng VPN policy dùng cloud app tốt |
| Quan sát chắc chắn | OS chọn Wi-Fi thay vì tunnel cho cloud IP tại thời điểm đo |
| Giả thuyết phù hợp | Local connected route do duplicate CIDR khiến traffic không vào VPN |
| Nguyên nhân đã chứng minh | Address overlap và lựa chọn on-link ở source cho flow này |
| Giới hạn | Chưa thử mọi subnet, app per-VPN, IPv6; không khẳng định tất cả remote users ảnh hưởng |
| Change owner | IT network/VPN + cloud networking + security |
| Biện pháp đề xuất | NAT alias `172.20.200.50` với split DNS và return route hoặc renumber có kiểm soát |
| Change/rollback | Ghi ID, phạm vi ảnh hưởng, baseline, quay lại config cũ khi lỗi |
| Hậu kiểm | Cloud app với FQDN/TLS OK, LAN printer OK, corp path tốt, nguồn không phép bị chặn |

### 36.1. Một câu kết luận có chứng cứ vững

> Trong cửa sổ 03:15–03:20Z, VPN client A đã Connected và truy cập dịch vụ `10.40.10.20` qua route công ty. Tuy nhiên, DNS của `admin.cloud.internal` trả `192.168.1.50`, thuộc cloud `192.168.1.0/24` **trùng** với connected LAN `192.168.1.0/24` của laptop. Effective route tới `192.168.1.50` chọn Wi-Fi và packet capture ghi ARP trên LAN nhà; ở luồng kiểm tra đã được phép, không có inner SYN tới VPN gateway theo điểm đo đã xác minh. **Nguyên nhân của flow này là destination-CIDR overlap dẫn tới on-link route chọn sai miền**, không có bằng chứng cloud firewall/TLS là điểm lỗi. Đề nghị owner đánh giá subnet renumber hoặc alias NAT/private proxy, có hậu kiểm LAN, VPN, cloud và security policy.

### 36.2. Khi chưa có đủ packet evidence

> User A báo HTTPS timeout tới `admin.cloud.internal`, VPN status Connected. Bảng route tại source có `192.168.1.0/24 on-link` trùng cloud CIDR, nhưng chưa có kết quả DNS tại thời điểm lỗi, chưa biết route của ứng dụng có dùng per-app VPN hay không, và chưa có packet capture. **Giả thuyết ưu tiên:** CIDR overlap khiến packet chọn local Wi-Fi. **Còn cần kiểm:** resolved destination IP thực, effective route/selected source, VPN policy, capture Wi-Fi/tunnel và return path nếu packet thực đã vào VPN. Chưa đủ cơ sở thay route production.

**Ngôn ngữ trong hai đoạn khác nhau về mức chắc chắn là có chủ đích.** Việc bắt gặp hai prefix bằng nhau chỉ tạo **nguy cơ overlap**; phải đo flow thực trước khi tuyên bố sự cố do overlap.

### 36.3. Mẫu thu thập trung lập để chuyển cho owner

```text
INCIDENT_ID:            <id>
LOCAL_TIME / UTC:       <timestamp + timezone>
DEVICE / VPN_PROFILE:   <client, version, mode, allowed scope>
SOURCE:                 <source interface, IP/prefix, VRF/namespace>
SOURCE_LAN:             <CIDR, gateway, on-link routes>
SOURCE_VPN:             <tunnel IP/pool, pushed routes, DNS policy>
DEST_FQDN / IP:         <resolved address at failure time>
DEST_CLOUD_NETWORK:     <VPC/VNet/project, CIDR, route domain>
OVERLAP_TEST:           <exact prefixes, containment/exact/no overlap>
EFFECTIVE_SOURCE_ROUTE: <prefix, next hop, interface, selected source>
DNS_VIEW:               <resolver, A/AAAA, private alias, TTL>
CLIENT_PACKET:          <ARP/ND or inner SYN, interface and timestamp>
IPSEC_SELECTOR / COUNTER:<if relevant, metadata only>
BGP / RIB / FIB:         <advertised, learned, installed effective route>
NAT_TRANSLATION:        <original and translated tuples, reverse state>
CLOUD_INGRESS / REPLY:  <flow record, packet capture, return next hop>
APPLICATION:            <TCP/TLS/HTTP and request ID>
OBSERVED:               <facts from tools>
HYPOTHESES:             <supported, eliminated, unknown>
SECURITY_CONSTRAINT:    <allowed and denied sources, TLS requirements>
RECOMMENDED_CHANGE:     <owner, approval, rollback>
REGRESSION_MATRIX:      <LAN, corp, cloud, client A/B, source deny>
```

Nếu báo cáo cho đối tác, có thể thay IP private/internal names bằng ký hiệu nhưng phải giữ **quan hệ prefix và flow mapping** để lập luận kiểm chứng được. Không lưu PSK, private key, credential hoặc ticket/tunnel secrets.

### 36.4. Ma trận kiểm sau thay đổi

| Nguồn/đích | Trước | Sau theo thiết kế |
|---|---|---|
| Laptop A → cloud alias qua VPN | Timeout/nhầm LAN | TCP, TLS và HTTP nghiệp vụ OK |
| Laptop A → LAN printer/NAS nhà | Đang hoạt động | Vẫn hoạt động, không gửi nhầm vào VPN |
| Laptop A → enterprise `10.40.10.20` | OK | Vẫn OK |
| Laptop B (home CIDR khác) → cloud | OK | Vẫn OK |
| VPN user không được phép → cloud service | Bị chặn | **Vẫn bị chặn** |
| Cloud → client/NAT reverse flow | Thiếu/không đúng | Đi đúng stateful return route |
| IPv4/IPv6 khi được hỗ trợ | Tách từng family | Không phá family vốn tốt |
| DNS alias/FQDN → TLS certificate | Theo baseline | SAN/SNI/Host và trust vẫn hợp lệ |
| Long-lived sessions/failover | Theo baseline | Không mất state khi NAT/gateway đổi node |
| BGP/route domain khác | Không bị ảnh hưởng | Không bị hút /24 hoặc blackhole mới |

Một phép TCP connect OK nhưng khiến cloud-admin certificate bị bỏ qua, LAN nhà mất hoặc private service mở ra Internet là **thất bại hậu kiểm**, không phải sửa lỗi hoàn tất.

## 37. Checklist cuối bài và tổng kết

- [ ] Đã xác minh đúng **người dùng/source, VPN profile, enterprise/cloud destination, thời gian và IP family**.
- [ ] Đã ghi source home LAN IP/prefix, connected on-link route, Wi-Fi gateway và local network segment.
- [ ] Đã kiểm prefix corp, cloud, partner, VPN pools, SD-WAN overlays, NAT aliases bằng phép CIDR intersection.
- [ ] Đã phân biệt **overlap hoàn toàn, prefix bao nhau, không overlap** và duplicate host IP trong L2.
- [ ] Đã đọc **effective route/selected interface và source IP** đến đúng destination, không chỉ nhìn bảng route tổng quát.
- [ ] Đã xét **longest prefix, policy routing, VRF, netns, WFP/per-app VPN, route metric** đúng hệ điều hành.
- [ ] Nếu đích trùng Wi-Fi subnet, đã kiểm **ARP/ND local** và tunnel inner packet capture được phép.
- [ ] Đã kiểm DNS theo resolver/view, A/AAAA, private/public endpoint, TTL và alias record; không nhầm DNS đúng với reachability.
- [ ] Đã phân biệt split tunnel, full tunnel và local LAN exceptions; không nghĩ full-tunnel default route thắng mọi connected prefix.
- [ ] Đã ghi VPN IKE/SSL session Up là **control-plane**, không tự chứng minh mọi private routes.
- [ ] Đã kiểm IPsec **Child SA selectors, tunnel encrypt/decrypt counters, NAT order** theo đường flow.
- [ ] Đã kiểm BGP **advertised, received, best/installed, effective forwarding** thay vì chỉ peer Established.
- [ ] Đã đối chiếu hub/transit associations/propagations, cloud subnet effective routes và route về source.
- [ ] Đã kiểm AWS/Azure/GCP routing theo product thực, không giả định metric OS chung.
- [ ] Với NAT alias, đã kiểm **original/translated tuple, policy route, reverse translation, state timeout và audit identity**.
- [ ] Với twice NAT, đã đối chiếu cả source/destination translation và selectors trước/sau NAT theo thiết bị.
- [ ] Đã kiểm chính sách firewall/SG/NSG/NACL chỉ khi packet tới đúng boundary, không mở dải rộng theo phỏng đoán.
- [ ] Nếu TCP bắt tay xong, đã chuyển sang TLS SAN/SNI, HTTP/DB/app logs; không tiếp tục quy lỗi overlap khi chứng cứ không khớp.
- [ ] Nếu chỉ payload lớn fail, đã xét MTU/MSS/PMTUD thay vì sửa địa chỉ ngay.
- [ ] Nếu IPv6 fail, đã kiểm riêng prefix ULA/global, AAAA, route, VPN support, ICMPv6 và firewall.
- [ ] Đã thử một **đích tốt** và một **đích lỗi** từ cùng source, và nguồn khác với CIDR nhà khác nếu có.
- [ ] Không tự thêm /32 route, quảng bá /24 BGP, đổi tunnel pool, clear SAs, xóa NAT, bỏ firewall hoặc sửa router nhà người khác.
- [ ] Không chuyển private DB ra Internet hoặc bỏ TLS verification để che lỗi routing.
- [ ] Biên bản có **bằng chứng packet/route/log, thời điểm, giới hạn, owner, change ID và rollback**.
- [ ] Đã kiểm **LAN nhà, network công ty, cloud, return path, DNS, TLS/HTTP, nguồn được phép và nguồn bị cấm** sau thay đổi.
- [ ] Có kế hoạch IPAM/renumber hoặc alias/proxy lâu dài để giảm tái diễn, không giữ workaround khó quản lý vô thời hạn.

### Ghi nhớ

**Subnet chồng lấn là một bài toán về định danh địa chỉ giữa các miền định tuyến.** VPN Connected không tạo thêm thông tin để hệ điều hành biết `192.168.1.50` là thiết bị ở nhà hay server cloud, khi cả hai đều thuộc `192.168.1.0/24`. Longest-prefix match và connected routes có thể khiến máy **ARP trên Wi-Fi** thay vì đưa packet vào VPN; route /32 hoặc metric có thể ép một phía nhưng không biến **hai đích cùng IP** thành hai đích truy cập đồng thời. Trên site-to-site, IKE/Child SA/BGP Up cũng không chứng minh prefix đã được cài đúng hoặc response quay về được.

Chẩn đoán đáng tin là **đọc CIDR và DNS → kiểm effective route tại nguồn → thu packet đúng interface → đối chiếu selector/tunnel counters và BGP/hub/cloud FIB → kiểm NAT, firewall và return path → xác minh TCP/TLS/HTTP**. Với overlap thật, giải pháp bền vững là **quy hoạch lại địa chỉ hoặc cung cấp không gian địa chỉ/điểm truy cập phân biệt qua NAT/proxy/segmentation**, theo phê duyệt và bảo đảm cả đường nghiệp vụ lẫn chính sách bảo mật.

